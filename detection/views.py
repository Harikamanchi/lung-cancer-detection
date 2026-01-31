import os
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.conf import settings
from django.http import HttpResponse
from django.template import loader
import matplotlib.pyplot as plt
import numpy as np
import io
from django.shortcuts import render
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import base64
from io import BytesIO
from PIL import Image
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import UserCreationForm
from django.contrib import messages
from .forms import CustomUserCreationForm
from django.contrib.auth.decorators import login_required
import urllib, base64
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Dense, Conv2D, MaxPooling2D, Flatten
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing import image

def base(request):
    template = loader.get_template('base.html')
    return HttpResponse(template.render())

@login_required
def home(request):
    return render(request, 'home.html', {'username': request.user.username})

from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login
from django.contrib import messages
from .forms import CustomUserCreationForm

def signup_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            # Save the new user
            user = form.save()

            # Log the user in after they are created
            login(request, user)

            # Redirect to the home page after successful signup
            return redirect('home')  # Change 'home' to your desired redirect URL
        else:
            # Show form errors if any
            messages.error(request, 'There were errors in the form. Please check the details and try again.')
    else:
        form = CustomUserCreationForm()

    return render(request, 'signup.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('home')
        else:
            messages.error(request, 'Invalid username or password.')
    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    return redirect('login')


def test_view(request):
    context = {}
    if request.method == 'POST':
        uploaded_file = request.FILES.get('image')
        if uploaded_file:
            # Save uploaded file
            file_path = default_storage.save('tmp/' + uploaded_file.name, ContentFile(uploaded_file.read()))
            context['uploaded'] = default_storage.url(file_path)
            
            # Example prediction logic (replace with actual model prediction)
            prediction = "Positive"  # Placeholder for actual prediction
            context['prediction'] = prediction

    return render(request, 'test.html', context)



def handle_uploaded_file(f, path):
    with open(path, 'wb+') as destination:
        for chunk in f.chunks():
            destination.write(chunk)

@login_required
def train(request):
    if request.method == 'POST' and request.FILES.getlist('dataset'):
        dataset_files = request.FILES.getlist('dataset')
        
        cancer_path = os.path.join(settings.MEDIA_ROOT, 'dataset/cancer')
        normal_path = os.path.join(settings.MEDIA_ROOT, 'dataset/normal')
        os.makedirs(cancer_path, exist_ok=True)
        os.makedirs(normal_path, exist_ok=True)

        for file in dataset_files:
            if 'cancer' in file.name.lower():
                handle_uploaded_file(file, os.path.join(cancer_path, file.name))
            elif 'normal' in file.name.lower():
                handle_uploaded_file(file, os.path.join(normal_path, file.name))

        # Training the model
        datagen = ImageDataGenerator(rescale=1./255, validation_split=0.2)
        train_gen = datagen.flow_from_directory(
            os.path.join(settings.MEDIA_ROOT, 'dataset'),
            target_size=(150, 150),
            batch_size=20,
            class_mode='binary',
            subset='training'
        )
        val_gen = datagen.flow_from_directory(
            os.path.join(settings.MEDIA_ROOT, 'dataset'),
            target_size=(150, 150),
            batch_size=20,
            class_mode='binary',
            subset='validation'
        )

        model = Sequential([
            Conv2D(32, (3, 3), activation='relu', input_shape=(150, 150, 3)),
            MaxPooling2D(2, 2),
            Conv2D(64, (3, 3), activation='relu'),
            MaxPooling2D(2, 2),
            Flatten(),
            Dense(512, activation='relu'),
            Dense(1, activation='sigmoid')
        ])

        model.compile(loss='binary_crossentropy', optimizer='adam', metrics=['accuracy'])

        history = model.fit(train_gen, epochs=10, validation_data=val_gen)
        model.save(os.path.join(settings.MEDIA_ROOT, 'model.h5'))

        # Plot the accuracy
        plt.figure(figsize=(10, 6))
        plt.plot(history.history['accuracy'], label='training_accuracy')
        plt.plot(history.history['val_accuracy'], label='validation_accuracy')
        plt.xlabel('Epoch')
        plt.ylabel('Accuracy')
        plt.legend()
        plt.grid(True)

        # Save accuracy plot as base64 string
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        buf.seek(0)
        string = base64.b64encode(buf.read())
        uri = urllib.parse.quote(string)

        # Bar graph for accuracies
        algorithms = ['Training', 'Validation']
        accuracies = [history.history['accuracy'][-1], history.history['val_accuracy'][-1]]

        plt.figure(figsize=(10, 6))
        plt.bar(algorithms, accuracies, color=['blue', 'green'])
        plt.xlabel('Dataset')
        plt.ylabel('Accuracy')
        plt.title('Training vs Validation Accuracy')
        plt.ylim(0, 1)

        buf_bar = io.BytesIO()
        plt.savefig(buf_bar, format='png')
        buf_bar.seek(0)
        string_bar = base64.b64encode(buf_bar.read())
        uri_bar = urllib.parse.quote(string_bar)

        return render(request, 'train.html', {'data': uri, 'bar_data': uri_bar})

    return render(request, 'train.html')

@login_required
def test(request):
    if request.method == 'POST' and request.FILES.get('image'):
        image_file = request.FILES['image']
        img_path = default_storage.save('tmp/' + image_file.name, ContentFile(image_file.read()))
        img_path = os.path.join(settings.MEDIA_ROOT, img_path)

        model = load_model(os.path.join(settings.MEDIA_ROOT, 'model.h5'))

        img = image.load_img(img_path, target_size=(150, 150))
        img_array = image.img_to_array(img)
        img_array = np.expand_dims(img_array, axis=0) / 255.0

        prediction = model.predict(img_array)[0][0]
        prediction_text = "No Cancer" if prediction >= 0.5 else "Cancer"

        return render(request, 'test.html', {'prediction': prediction_text, 'uploaded': True})

    return render(request, 'test.html', {'uploaded': False})
