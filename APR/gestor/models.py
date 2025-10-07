from django.db import models
from django.core.validators import RegexValidator
from django.core.exceptions import ValidationError
from django.utils import timezone


class EstadoMedidor(models.TextChoices):
    """Estados posibles para un medidor"""
    ACTIVO = 'activo', 'Activo'
    INACTIVO = 'inactivo', 'Inactivo'


class Usuario(models.Model):
    """
    Modelo que representa a un usuario del sistema
    """
    # No es necesario definir usuario_id explícitamente, Django crea 'id' automáticamente
    nombres = models.CharField(
        max_length=100,
        verbose_name='Nombres',
        help_text='Ingrese los nombres del usuario'
    )
    apellidos = models.CharField(
        max_length=100,
        verbose_name='Apellidos',
        help_text='Ingrese los apellidos del usuario'
    )
    sector = models.CharField(
        max_length=100,
        verbose_name='Sector',
        help_text='Sector o área donde se encuentra el usuario'
    )
    correo = models.EmailField(
        unique=True,
        verbose_name='Correo electrónico',
        help_text='Correo electrónico único del usuario'
    )
    telefono = models.CharField(
        max_length=15,
        verbose_name='Teléfono',
        validators=[
            RegexValidator(
                regex=r'^\+?1?\d{9,15}$',
                message='El número de teléfono debe tener entre 9 y 15 dígitos'
            )
        ],
        help_text='Número de teléfono del usuario'
    )
    coordenadas_gps = models.CharField(
        max_length=100,
        verbose_name='Coordenadas GPS',
        help_text='Coordenadas GPS en formato latitud,longitud'
    )
    fecha_creacion = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Fecha de creación'
    )
    fecha_actualizacion = models.DateTimeField(
        auto_now=True,
        verbose_name='Fecha de actualización'
    )

    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'
        ordering = ['apellidos', 'nombres']

    def __str__(self):
        return f"{self.nombres} {self.apellidos}"

    @property
    def nombre_completo(self):
        """Devuelve el nombre completo del usuario"""
        return f"{self.nombres} {self.apellidos}"

    def clean(self):
        """Validación personalizada del modelo"""
        super().clean()
        # Validar que las coordenadas GPS tengan formato básico
        if self.coordenadas_gps and ',' not in self.coordenadas_gps:
            raise ValidationError({
                'coordenadas_gps': 'Las coordenadas GPS deben estar en formato: latitud,longitud'
            })


class Medidor(models.Model):
    """
    Modelo que representa un medidor de consumo
    """
    fecha_instalacion = models.DateField(
        verbose_name='Fecha de instalación',
        help_text='Fecha en que se instaló el medidor'
    )
    tipo = models.CharField(
        max_length=50,
        verbose_name='Tipo de medidor',
        help_text='Tipo específico del medidor'
    )
    marca = models.CharField(
        max_length=50,
        verbose_name='Marca',
        help_text='Marca del medidor'
    )
    modelo = models.CharField(
        max_length=50,
        verbose_name='Modelo',
        help_text='Modelo específico del medidor'
    )
    numero_serie = models.CharField(
        max_length=50,
        unique=True,
        verbose_name='Número de serie',
        help_text='Número de serie único del medidor'
    )
    ubicacion = models.CharField(
        max_length=100,
        verbose_name='Ubicación',
        help_text='Ubicación física del medidor'
    )
    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='medidores',
        verbose_name='Usuario asociado',
        help_text='Usuario al que pertenece este medidor'
    )
    estado = models.CharField(
        max_length=20,
        choices=EstadoMedidor.choices,
        default=EstadoMedidor.ACTIVO,
        verbose_name='Estado',
        help_text='Estado actual del medidor'
    )
    retirado = models.BooleanField(
        default=False,
        verbose_name='Retirado',
        help_text='Indica si el medidor ha sido retirado'
    )
    fecha_retiro = models.DateField(
        null=True,
        blank=True,
        verbose_name='Fecha de retiro',
        help_text='Fecha en que se retiró el medidor (si aplica)'
    )
    fecha_creacion = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Fecha de creación'
    )
    fecha_actualizacion = models.DateTimeField(
        auto_now=True,
        verbose_name='Fecha de actualización'
    )

    class Meta:
        verbose_name = 'Medidor'
        verbose_name_plural = 'Medidores'
        ordering = ['-fecha_instalacion']
        indexes = [
            models.Index(fields=['numero_serie']),
            models.Index(fields=['estado']),
            models.Index(fields=['retirado']),
        ]

    def __str__(self):
        return f"{self.numero_serie} - {self.usuario.nombre_completo}"

    @property
    def esta_activo(self):
        """Indica si el medidor está activo"""
        return self.estado == EstadoMedidor.ACTIVO and not self.retirado

    @property
    def tiempo_instalado(self):
        """Calcula el tiempo que lleva instalado el medidor"""
        if self.fecha_instalacion:
            return (timezone.now().date() - self.fecha_instalacion).days
        return 0

    def retirar(self, fecha_retiro=None):
        """Método para retirar un medidor"""
        self.retirado = True
        self.estado = EstadoMedidor.INACTIVO
        self.fecha_retiro = fecha_retiro or timezone.now().date()
        self.save()

    def reactivar(self):
        """Método para reactivar un medidor retirado"""
        self.retirado = False
        self.estado = EstadoMedidor.ACTIVO
        self.fecha_retiro = None
        self.save()

    def clean(self):
        """Validación personalizada del modelo"""
        super().clean()
        
        # Validar que si está retirado, tenga fecha de retiro
        if self.retirado and not self.fecha_retiro:
            raise ValidationError({
                'fecha_retiro': 'Debe especificar la fecha de retiro cuando el medidor está retirado'
            })
        
        # Validar que la fecha de retiro no sea anterior a la fecha de instalación
        if self.fecha_retiro and self.fecha_instalacion and self.fecha_retiro < self.fecha_instalacion:
            raise ValidationError({
                'fecha_retiro': 'La fecha de retiro no puede ser anterior a la fecha de instalación'
            })


class Lectura(models.Model):
    """
    Modelo que representa una lectura de consumo de un medidor
    """
    medidor = models.ForeignKey(
        Medidor,
        on_delete=models.CASCADE,
        related_name='lecturas',
        verbose_name='Medidor',
        help_text='Medidor al que pertenece esta lectura'
    )
    fecha_lectura = models.DateField(
        verbose_name='Fecha de lectura',
        help_text='Fecha en que se tomó la lectura'
    )
    lectura_anterior = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name='Lectura anterior',
        help_text='Valor de la lectura anterior en kWh'
    )
    lectura_actual = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name='Lectura actual',
        help_text='Valor de la lectura actual en kWh'
    )
    consumo = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name='Consumo',
        help_text='Consumo calculado (lectura actual - lectura anterior) en kWh'
    )
    fecha_creacion = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Fecha de creación'
    )
    fecha_actualizacion = models.DateTimeField(
        auto_now=True,
        verbose_name='Fecha de actualización'
    )

    class Meta:
        verbose_name = 'Lectura'
        verbose_name_plural = 'Lecturas'
        ordering = ['-fecha_lectura', 'medidor']
        unique_together = ['medidor', 'fecha_lectura']
        indexes = [
            models.Index(fields=['fecha_lectura']),
            models.Index(fields=['medidor', 'fecha_lectura']),
        ]

    def __str__(self):
        return f"{self.medidor.numero_serie} - {self.fecha_lectura} - {self.consumo} kWh"

    def save(self, *args, **kwargs):
        """Calcula automáticamente el consumo antes de guardar"""
        if self.lectura_actual is not None and self.lectura_anterior is not None:
            self.consumo = self.lectura_actual - self.lectura_anterior
        super().save(*args, **kwargs)

    @property
    def consumo_diario_promedio(self):
        """Calcula el consumo diario promedio desde la última lectura"""
        try:
            # Obtener la lectura anterior
            lectura_anterior = Lectura.objects.filter(
                medidor=self.medidor,
                fecha_lectura__lt=self.fecha_lectura
            ).order_by('-fecha_lectura').first()
            
            if lectura_anterior:
                dias = (self.fecha_lectura - lectura_anterior.fecha_lectura).days
                if dias > 0:
                    return self.consumo / dias
        except (AttributeError, ZeroDivisionError):
            pass
        return None

    def clean(self):
        """Validación personalizada del modelo"""
        super().clean()
        
        # Validar que la lectura actual sea mayor o igual a la anterior
        if self.lectura_actual < self.lectura_anterior:
            raise ValidationError({
                'lectura_actual': 'La lectura actual no puede ser menor que la lectura anterior'
            })
        
        # Validar que no exista otra lectura para el mismo medidor en la misma fecha
        if Lectura.objects.filter(
            medidor=self.medidor, 
            fecha_lectura=self.fecha_lectura
        ).exclude(pk=self.pk).exists():
            raise ValidationError({
                'fecha_lectura': 'Ya existe una lectura para este medidor en esta fecha'
            })
