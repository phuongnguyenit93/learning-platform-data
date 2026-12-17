# Huấn luyện autoencoder, GAN hoặc diffusion trên bộ dữ liệu vừa sức

> **Chương:** Dự án thực hành  
> **Mô-đun:** AI_DEEP_LEARNING

Một dự án sinh dữ liệu nhỏ giúp nối kiến thức về kiến trúc, loss function, tối ưu hóa và đánh giá thành một quy trình hoàn chỉnh. Bạn có thể bắt đầu với autoencoder để học biểu diễn và tái tạo ảnh, dùng GAN để học cách sinh ảnh qua trò chơi giữa Generator và Discriminator, hoặc dùng diffusion để học khử nhiễu theo từng bước.

Bài thực hành này dùng **FashionMNIST** làm bộ dữ liệu mặc định. Dataset gồm ảnh quần áo grayscale kích thước 28×28, có sẵn trong torchvision và đủ nhỏ để thử nghiệm trên máy cá nhân. Ba nhánh dự án dùng chung quy trình chuẩn bị dữ liệu, lưu checkpoint, theo dõi loss và tạo ảnh mẫu, nhưng có mục tiêu học và cách đánh giá khác nhau.

- **Autoencoder (AE):** nén ảnh thành latent representation rồi tái tạo ảnh đầu vào.
- **GAN:** Generator tạo ảnh giả; Discriminator học phân biệt ảnh thật và ảnh giả.
- **Diffusion:** thêm nhiễu dần vào ảnh rồi huấn luyện mạng dự đoán nhiễu để khôi phục ảnh trong quá trình sampling.

Bạn chỉ cần hoàn thành một nhánh để có sản phẩm thực hành. Nếu còn thời gian, có thể chạy thêm nhánh khác trên cùng dataset để so sánh chất lượng, chi phí huấn luyện, tốc độ sinh và failure modes.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn dataset, batch size và mô hình phù hợp với tài nguyên phần cứng.
2. Chuẩn bị train/validation/test splits và chuẩn hóa dữ liệu đúng với loss/model.
3. Xây dựng và huấn luyện convolutional autoencoder.
4. Xây dựng GAN nhỏ với Generator, Discriminator và vòng lặp cập nhật đúng thứ tự.
5. Mô tả forward diffusion, noise prediction và reverse sampling của DDPM.
6. Theo dõi loss, lưu checkpoint và tái tạo kết quả bằng seed/config đã ghi.
7. Đánh giá mô hình theo đúng mục tiêu reconstruction hoặc generation.
8. Chẩn đoán các lỗi thường gặp như reconstruction mờ, GAN collapse và diffusion sinh nhiễu.
9. So sánh các nhánh bằng cùng dataset split, ngân sách và điều kiện đo.
10. Hoàn thiện báo cáo dự án có ảnh mẫu, metric, chi phí và giới hạn.

## 1. Chọn phạm vi dự án và phần cứng

### 1.1. Dataset mặc định

FashionMNIST phù hợp cho bài thực hành đầu tiên vì:
- Ảnh grayscale 28×28, tensor nhỏ.
- Có 10 lớp quần áo.
- Có sẵn train/test splits.
- Không cần tải dữ liệu hoặc annotation từ nguồn bên ngoài.
- Dễ trực quan hóa ảnh gốc và ảnh sinh.

Có thể dùng MNIST nếu muốn baseline đơn giản hơn. CIFAR-10 có màu và nội dung phức tạp hơn, nhưng cần nhiều compute hơn; nên chuyển sang CIFAR-10 sau khi pipeline 28×28 hoạt động ổn định.

### 1.2. Chọn nhánh theo mục tiêu

| Nhánh | Mục tiêu | Độ khó tương đối | Phù hợp khi |
| --- | --- | --- | --- |
| Autoencoder | Reconstruction và latent representation | Thấp | Muốn hoàn thành pipeline nhanh, học encoder/decoder |
| GAN | Sinh mẫu mới từ latent noise | Trung bình đến cao | Muốn nghiên cứu adversarial training và mode collapse |
| Diffusion/DDPM | Sinh mẫu mới qua denoising | Cao hơn | Muốn hiểu noise schedule, denoising objective và sampling |

Autoencoder thông thường không tự động là generative model tốt. Nếu lấy latent vector từ phân phối tùy ý rồi decode, ảnh có thể không giống dữ liệu huấn luyện vì latent space chưa được regularize để tuân theo phân phối lấy mẫu. GAN và diffusion được huấn luyện trực tiếp cho mục tiêu generation.

### 1.3. Ước lượng tài nguyên

FashionMNIST có thể chạy trên CPU cho AE nhỏ. GAN và diffusion thường thuận tiện hơn trên GPU, đặc biệt khi sampling nhiều ảnh hoặc tăng số epochs.

Gợi ý khởi đầu, không phải cấu hình tối ưu cho mọi máy:

| Thành phần | AE | GAN | Diffusion |
| --- | ---: | ---: | ---: |
| Batch size | 128 | 128 | 64–128 |
| Epochs thử pipeline | 5–10 | 10–20 | 5–10 |
| Latent/noise dimension | 32–64 | 64–128 | — |
| Diffusion steps | — | — | 100–200 |
| Precision | FP32 | FP32 | FP32 trước, AMP sau |
| Thiết bị | CPU/GPU | Ưu tiên GPU | Ưu tiên GPU |

Số epochs trên chỉ dùng để chạy thử. Chất lượng sinh ảnh có thể cần nhiều compute hơn đáng kể. Hãy bắt đầu bằng một run ngắn để xác nhận pipeline, sau đó tăng ngân sách dựa trên loss, sample grids và thời gian thực tế.

### 1.4. Cài đặt môi trường

Ví dụ môi trường Python:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

pip install torch torchvision matplotlib
```

Nếu cần tính FID hoặc metric generation khác, cài thêm thư viện đánh giá phù hợp sau khi pipeline cơ bản đã chạy. Không cần cài thêm thư viện nặng để hoàn thành nhánh AE.

## 2. Chuẩn bị dữ liệu và khả năng tái lập

### 2.1. Chia train, validation và test

FashionMNIST cung cấp train split và test split. Tách một phần train thành validation; giữ nguyên test để đánh giá cuối cùng. Không dùng test để chọn epochs, latent dimension, GAN hyperparameters hoặc diffusion schedule.

Ví dụ:

```python
import random
import numpy as np
import torch
from torch.utils.data import DataLoader, random_split
from torchvision import datasets, transforms


def set_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


set_seed(42)
transform = transforms.ToTensor()

full_train = datasets.FashionMNIST(
    root="data", train=True, download=True, transform=transform
)
test_dataset = datasets.FashionMNIST(
    root="data", train=False, download=True, transform=transform
)

train_size = 55_000
val_size = len(full_train) - train_size
split_generator = torch.Generator().manual_seed(42)

train_dataset, val_dataset = random_split(
    full_train,
    [train_size, val_size],
    generator=split_generator,
)

batch_size = 128
train_loader = DataLoader(
    train_dataset, batch_size=batch_size, shuffle=True,
    num_workers=0, pin_memory=torch.cuda.is_available(),
)
val_loader = DataLoader(
    val_dataset, batch_size=batch_size, shuffle=False, num_workers=0
)
test_loader = DataLoader(
    test_dataset, batch_size=batch_size, shuffle=False, num_workers=0
)
```

Với Windows hoặc notebook, num_workers=0 là lựa chọn đơn giản để tránh vấn đề multiprocessing khi mới bắt đầu. Khi pipeline ổn định, có thể tăng workers và đo lại throughput. Nếu chạy nhiều lần, giữ split seed cố định và lưu split/config cùng kết quả.

### 2.2. Dải giá trị ảnh

ToTensor() chuyển ảnh grayscale sang tensor có shape [B, 1, 28, 28] và giá trị trong [0, 1].

- AE dùng sigmoid ở decoder nếu reconstruction target nằm trong [0, 1], thường kết hợp BCE hoặc MSE.
- GAN dùng Tanh() ở Generator output và đưa ảnh thật về [-1, 1].
- Diffusion thường dùng ảnh trong [-1, 1] để phù hợp noise prediction objective.

Không trộn input [0, 1] với generated images [-1, 1] trong cùng phép so sánh trực quan mà không chuyển chúng về cùng dải.

### 2.3. Thiết lập thiết bị

```python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print("Device:", device)
```

Nếu GPU không có đủ bộ nhớ, giảm batch size trước khi thay đổi kiến trúc. Ghi lại GPU/CPU, framework version, batch size, precision và thời gian chạy để người khác hiểu điều kiện thực nghiệm.

## 3. Nhánh A — Convolutional Autoencoder

### 3.1. Ý tưởng

Autoencoder gồm hai phần:
- **Encoder:** ánh xạ ảnh đầu vào thành latent representation có kích thước nhỏ hơn.
- **Decoder:** dùng latent representation để tái tạo ảnh.

Với ảnh đầu vào $x$:

$$
z=f_{\theta}(x),\qquad \hat{x}=g_{\phi}(z).
$$

Mục tiêu reconstruction:

$$
\mathcal{L}_{AE}
=
\frac{1}{N}\sum_{i=1}^{N}
\ell(x_i,\hat{x}_i).
$$

Nếu dùng MSE, loss phạt bình phương sai khác pixel. Nếu dùng BCE, target và output phải được diễn giải như xác suất pixel trong [0,1]. Với ảnh grayscale liên tục, MSE là baseline đơn giản.

### 3.2. Kiến trúc convolutional AE

Ví dụ mạng nhỏ:
- Encoder: 28×28 → 14×14 → 7×7 → latent vector.
- Decoder: latent vector → 7×7 → 14×14 → 28×28.

```python
import torch
import torch.nn as nn


class ConvAutoencoder(nn.Module):
    def __init__(self, latent_dim=64):
        super().__init__()
        self.encoder_conv = nn.Sequential(
            nn.Conv2d(1, 32, kernel_size=3, stride=2, padding=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(32, 64, kernel_size=3, stride=2, padding=1),
            nn.ReLU(inplace=True),
            nn.Flatten(),
        )
        self.to_latent = nn.Linear(64 * 7 * 7, latent_dim)
        self.from_latent = nn.Linear(latent_dim, 64 * 7 * 7)
        self.decoder_conv = nn.Sequential(
            nn.Unflatten(1, (64, 7, 7)),
            nn.ConvTranspose2d(
                64, 32, kernel_size=4, stride=2, padding=1
            ),
            nn.ReLU(inplace=True),
            nn.ConvTranspose2d(
                32, 1, kernel_size=4, stride=2, padding=1
            ),
            nn.Sigmoid(),
        )

    def encode(self, x):
        return self.to_latent(self.encoder_conv(x))

    def decode(self, z):
        return self.decoder_conv(self.from_latent(z))

    def forward(self, x):
        z = self.encode(x)
        return self.decode(z), z
```

Shape kiểm tra:
- Input: [B, 1, 28, 28].
- Sau conv thứ nhất: [B, 32, 14, 14].
- Sau conv thứ hai: [B, 64, 7, 7].
- Latent: [B, latent_dim].
- Output: [B, 1, 28, 28].

### 3.3. Huấn luyện AE

```python
import torch.nn.functional as F


def train_autoencoder(model, train_loader, val_loader, device, epochs=10):
    model.to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    history = {"train_loss": [], "val_loss": []}

    for epoch in range(epochs):
        model.train()
        train_total = 0.0
        train_count = 0

        for images, _ in train_loader:
            images = images.to(device)
            optimizer.zero_grad(set_to_none=True)
            reconstruction, _ = model(images)
            loss = F.mse_loss(reconstruction, images)
            loss.backward()
            optimizer.step()
            train_total += loss.item() * images.size(0)
            train_count += images.size(0)

        model.eval()
        val_total = 0.0
        val_count = 0
        with torch.inference_mode():
            for images, _ in val_loader:
                images = images.to(device)
                reconstruction, _ = model(images)
                loss = F.mse_loss(reconstruction, images)
                val_total += loss.item() * images.size(0)
                val_count += images.size(0)

        train_loss = train_total / train_count
        val_loss = val_total / val_count
        history["train_loss"].append(train_loss)
        history["val_loss"].append(val_loss)
        print(
            f"Epoch {epoch + 1:02d}/{epochs}: "
            f"train={train_loss:.5f}, val={val_loss:.5f}"
        )

    return history


autoencoder = ConvAutoencoder(latent_dim=64)
ae_history = train_autoencoder(
    autoencoder, train_loader, val_loader, device, epochs=10
)
```

Loss được tính trung bình theo số ảnh, tránh phụ thuộc batch cuối có ít mẫu hơn. Validation chạy ở eval() và inference_mode() để không cập nhật weights hoặc xây autograd graph.

### 3.4. Xem ảnh gốc và reconstruction

```python
import matplotlib.pyplot as plt


def show_reconstructions(model, loader, device, count=8):
    model.eval()
    images, _ = next(iter(loader))
    images = images[:count].to(device)

    with torch.inference_mode():
        reconstructions, _ = model(images)

    original = images.cpu()
    reconstructed = reconstructions.cpu()
    figure, axes = plt.subplots(2, count, figsize=(count * 1.5, 3))

    for index in range(count):
        axes[0, index].imshow(original[index, 0], cmap="gray")
        axes[0, index].axis("off")
        axes[1, index].imshow(reconstructed[index, 0], cmap="gray")
        axes[1, index].axis("off")

    axes[0, 0].set_title("Input")
    axes[1, 0].set_title("Reconstruction")
    plt.tight_layout()
    plt.show()


show_reconstructions(autoencoder, test_loader, device)
```

Kết quả mong đợi là hình dáng tổng thể được giữ lại. Latent dimension nhỏ thường nén mạnh hơn nhưng có thể làm mất chi tiết; latent dimension lớn dễ tái tạo tốt hơn nhưng biểu diễn có thể ít compact hơn.

### 3.5. Đánh giá AE

Các chỉ số phù hợp:
- MSE/MAE trên test images.
- Reconstruction grid trực quan.
- Latent dimension và số parameters.
- Thời gian inference cho reconstruction.

Không dùng FID làm metric chính cho AE reconstruction nếu mục tiêu là tái tạo đúng từng ảnh đầu vào. Nếu mục tiêu là học representation, có thể kiểm tra latent space bằng linear probe hoặc clustering, nhưng đó là thí nghiệm bổ sung.

## 4. Nhánh B — DCGAN nhỏ

### 4.1. Ý tưởng GAN

GAN gồm Generator $G$ và Discriminator $D$:
- Generator nhận latent noise $z\sim p(z)$ và tạo ảnh giả $G(z)$.
- Discriminator nhận ảnh và xuất logit cho biết ảnh thật hay giả.

Objective minimax ban đầu:

$$
\min_G\max_D
\mathbb{E}_{x\sim p_{data}}[\log D(x)]
+
\mathbb{E}_{z\sim p(z)}[\log(1-D(G(z)))].
$$

Trong thực hành, thường dùng non-saturating generator loss:

$$
\mathcal{L}_D
=
BCE(D(x),1)+BCE(D(G(z)),0),
$$

$$
\mathcal{L}_G
=
BCE(D(G(z)),1).
$$

Discriminator xuất logits, vì vậy dùng BCEWithLogitsLoss thay vì sigmoid trong model cộng với BCELoss.

### 4.2. Generator và Discriminator

Generator chuyển latent vector thành ảnh 28×28. Discriminator chuyển ảnh thành một logit.

```python
import torch
import torch.nn as nn


LATENT_DIM = 100


class Generator(nn.Module):
    def __init__(self, latent_dim=LATENT_DIM):
        super().__init__()
        self.network = nn.Sequential(
            nn.ConvTranspose2d(
                latent_dim, 128, kernel_size=7, stride=1, padding=0,
                bias=False,
            ),
            nn.BatchNorm2d(128),
            nn.ReLU(True),
            nn.ConvTranspose2d(
                128, 64, kernel_size=4, stride=2, padding=1,
                bias=False,
            ),
            nn.BatchNorm2d(64),
            nn.ReLU(True),
            nn.ConvTranspose2d(
                64, 1, kernel_size=4, stride=2, padding=1,
            ),
            nn.Tanh(),
        )

    def forward(self, z):
        return self.network(z)


class Discriminator(nn.Module):
    def __init__(self):
        super().__init__()
        self.network = nn.Sequential(
            nn.Conv2d(1, 64, kernel_size=4, stride=2, padding=1),
            nn.LeakyReLU(0.2, inplace=True),
            nn.Conv2d(
                64, 128, kernel_size=4, stride=2, padding=1,
                bias=False,
            ),
            nn.BatchNorm2d(128),
            nn.LeakyReLU(0.2, inplace=True),
            nn.Conv2d(128, 1, kernel_size=7, stride=1, padding=0),
        )

    def forward(self, images):
        return self.network(images).view(-1)
```

Generator nhận noise có shape [B, 100, 1, 1]. Output có shape [B, 1, 28, 28] và dải [-1,1]. Discriminator trả một logit cho mỗi ảnh, không dùng sigmoid ở cuối.

### 4.3. Chuẩn hóa ảnh thật cho GAN

```python
import torch
from torch.utils.data import DataLoader, random_split
from torchvision import datasets, transforms


gan_transform = transforms.Compose([
    transforms.ToTensor(),
    transforms.Normalize((0.5,), (0.5,)),
])

gan_full_train = datasets.FashionMNIST(
    root="data",
    train=True,
    download=True,
    transform=gan_transform,
)

gan_train_dataset, gan_val_dataset = random_split(
    gan_full_train,
    [55_000, 5_000],
    generator=torch.Generator().manual_seed(42),
)

gan_train_loader = DataLoader(
    gan_train_dataset,
    batch_size=128,
    shuffle=True,
    drop_last=True,
    num_workers=0,
)
gan_val_loader = DataLoader(
    gan_val_dataset,
    batch_size=128,
    shuffle=False,
    num_workers=0,
)
gan_test_dataset = datasets.FashionMNIST(
    root="data",
    train=False,
    download=True,
    transform=gan_transform,
)
gan_test_loader = DataLoader(
    gan_test_dataset,
    batch_size=128,
    shuffle=False,
    num_workers=0,
)
```

Normalize((0.5,), (0.5,)) ánh xạ [0,1] thành [-1,1], khớp với Tanh() ở Generator. Validation split được giữ riêng để theo dõi sample quality hoặc metric đã chọn; không đưa validation examples vào optimizer updates. Test dataset cũng dùng cùng transform nhưng chỉ mở ở bước đánh giá cuối.

### 4.4. Vòng lặp huấn luyện GAN

```python
import torch
import torch.nn as nn


def train_dcgan(
    generator,
    discriminator,
    train_loader,
    device,
    epochs=20,
    latent_dim=LATENT_DIM,
):
    generator.to(device)
    discriminator.to(device)
    criterion = nn.BCEWithLogitsLoss()
    optimizer_g = torch.optim.Adam(
        generator.parameters(), lr=2e-4, betas=(0.5, 0.999)
    )
    optimizer_d = torch.optim.Adam(
        discriminator.parameters(), lr=2e-4, betas=(0.5, 0.999)
    )
    fixed_noise = torch.randn(64, latent_dim, 1, 1, device=device)
    history = {"g_loss": [], "d_loss": []}

    for epoch in range(epochs):
        generator.train()
        discriminator.train()
        g_total = 0.0
        d_total = 0.0
        batches = 0

        for real_images, _ in train_loader:
            real_images = real_images.to(device)
            batch = real_images.size(0)

            optimizer_d.zero_grad(set_to_none=True)
            real_logits = discriminator(real_images)
            loss_real = criterion(
                real_logits, torch.ones_like(real_logits)
            )

            noise = torch.randn(batch, latent_dim, 1, 1, device=device)
            fake_images = generator(noise)
            fake_logits = discriminator(fake_images.detach())
            loss_fake = criterion(
                fake_logits, torch.zeros_like(fake_logits)
            )

            d_loss = 0.5 * (loss_real + loss_fake)
            d_loss.backward()
            optimizer_d.step()

            optimizer_g.zero_grad(set_to_none=True)
            discriminator.eval()
            for parameter in discriminator.parameters():
                parameter.requires_grad_(False)

            noise = torch.randn(batch, latent_dim, 1, 1, device=device)
            generated = generator(noise)
            generated_logits = discriminator(generated)
            g_loss = criterion(
                generated_logits, torch.ones_like(generated_logits)
            )
            g_loss.backward()
            optimizer_g.step()

            for parameter in discriminator.parameters():
                parameter.requires_grad_(True)
            discriminator.train()

            d_total += d_loss.item()
            g_total += g_loss.item()
            batches += 1

        d_mean = d_total / max(batches, 1)
        g_mean = g_total / max(batches, 1)
        history["d_loss"].append(d_mean)
        history["g_loss"].append(g_mean)

        generator.eval()
        with torch.inference_mode():
            samples = generator(fixed_noise).cpu()

        print(
            f"Epoch {epoch + 1:02d}/{epochs}: "
            f"D={d_mean:.4f}, G={g_mean:.4f}, "
            f"sample_range=({samples.min():.2f}, {samples.max():.2f})"
        )

    return history, fixed_noise


generator = Generator()
discriminator = Discriminator()
gan_history, gan_fixed_noise = train_dcgan(
    generator, discriminator, gan_train_loader, device, epochs=20
)
```

Trong bước cập nhật Discriminator, fake_images.detach() ngăn gradient đi ngược vào Generator. Trong bước cập nhật Generator, không detach generated images vì cần gradient từ Discriminator truyền về Generator. Đoạn code tạm tắt gradient của tham số Discriminator trong bước G nhưng vẫn cho phép gradient truyền qua phép tính của D tới ảnh đầu vào.

### 4.5. Sinh ảnh bằng Generator

```python
import matplotlib.pyplot as plt
from torchvision.utils import make_grid


def show_gan_samples(generator, fixed_noise):
    generator.eval()
    device = next(generator.parameters()).device

    with torch.inference_mode():
        samples = generator(fixed_noise.to(device)).cpu()

    samples = (samples + 1.0) / 2.0
    grid = make_grid(samples, nrow=8, normalize=False)
    plt.figure(figsize=(7, 7))
    plt.imshow(grid.permute(1, 2, 0).squeeze(), cmap="gray")
    plt.axis("off")
    plt.show()


show_gan_samples(generator, gan_fixed_noise)
```

Để so sánh qua epochs, dùng cùng một fixed noise tensor và lưu sample grid ở mỗi checkpoint. Nếu mỗi lần lại lấy noise mới, khó phân biệt model cải thiện hay chỉ do latent samples khác nhau.

### 4.6. Đánh giá GAN

GAN không tái tạo một ảnh test cụ thể, vì vậy MSE giữa ảnh sinh và một ảnh thật bất kỳ không phải metric generation phù hợp.

Có thể đánh giá:
- Sample grids cố định qua checkpoints.
- Độ đa dạng của samples và dấu hiệu mode collapse.
- FID hoặc metric distributional phù hợp, nếu có đủ samples và feature extractor thích hợp.
- Precision/recall cho generative models nếu pipeline đánh giá đáng tin cậy.
- Sampling throughput và memory.

Loss của Generator và Discriminator không nhất thiết giảm đều. Discriminator quá mạnh có thể khiến Generator khó học; hai loss dao động không tự động có nghĩa mô hình lỗi. Cần kết hợp loss curves với ảnh sinh và metric độc lập.

## 5. Nhánh C — Diffusion model nhỏ kiểu DDPM

### 5.1. Ý tưởng forward diffusion

Diffusion model định nghĩa một quá trình thêm Gaussian noise vào ảnh qua $T$ bước. Ở bước $t$:

$$
q(x_t|x_{t-1})
=
\mathcal{N}
\left(
\sqrt{1-\beta_t}x_{t-1},
\beta_t I
\right),
$$

trong đó $\beta_t$ là noise schedule. Đặt $\alpha_t=1-\beta_t$ và $\bar\alpha_t=\prod_{s=1}^{t}\alpha_s$. Có thể lấy trực tiếp $x_t$ từ $x_0$:

$$
x_t=
\sqrt{\bar\alpha_t}x_0+
\sqrt{1-\bar\alpha_t}\epsilon,
\qquad
\epsilon\sim\mathcal{N}(0,I).
$$

Training objective phổ biến dự đoán noise:

$$
\mathcal{L}_{simple}
=
\mathbb{E}_{x_0,t,\epsilon}
\left[
\|\epsilon-\epsilon_\theta(x_t,t)\|_2^2
\right].
$$

Model nhận noisy image $x_t$ và timestep $t$, rồi dự đoán noise đã thêm.

### 5.2. Time embedding và residual block

Mạng phải biết đang khử nhiễu ở timestep nào. Dùng sinusoidal embedding cho $t$, sau đó chiếu embedding vào feature channels trong residual blocks.

```python
import math
import torch
import torch.nn as nn
import torch.nn.functional as F


class SinusoidalTimeEmbedding(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.dim = dim

    def forward(self, timesteps):
        half = self.dim // 2
        frequencies = torch.exp(
            -math.log(10_000)
            * torch.arange(
                half,
                device=timesteps.device,
                dtype=torch.float32,
            )
            / max(half - 1, 1)
        )
        angles = timesteps.float()[:, None] * frequencies[None, :]
        return torch.cat(
            [torch.sin(angles), torch.cos(angles)], dim=1
        )


class TimeResidualBlock(nn.Module):
    def __init__(self, in_channels, out_channels, time_dim):
        super().__init__()
        self.norm1 = nn.GroupNorm(8, in_channels)
        self.conv1 = nn.Conv2d(
            in_channels, out_channels, kernel_size=3, padding=1
        )
        self.time_projection = nn.Linear(time_dim, out_channels)
        self.norm2 = nn.GroupNorm(8, out_channels)
        self.conv2 = nn.Conv2d(
            out_channels, out_channels, kernel_size=3, padding=1
        )
        self.skip = (
            nn.Identity()
            if in_channels == out_channels
            else nn.Conv2d(in_channels, out_channels, kernel_size=1)
        )

    def forward(self, x, time_embedding):
        h = self.conv1(F.silu(self.norm1(x)))
        time_features = self.time_projection(
            F.silu(time_embedding)
        )[:, :, None, None]
        h = h + time_features
        h = self.conv2(F.silu(self.norm2(h)))
        return h + self.skip(x)


class SmallUNet(nn.Module):
    def __init__(self, base_channels=64, time_dim=128):
        super().__init__()
        self.time_mlp = nn.Sequential(
            SinusoidalTimeEmbedding(time_dim),
            nn.Linear(time_dim, time_dim),
            nn.SiLU(),
            nn.Linear(time_dim, time_dim),
        )
        self.stem = nn.Conv2d(
            1, base_channels, kernel_size=3, padding=1
        )
        self.block1 = TimeResidualBlock(
            base_channels, base_channels, time_dim
        )
        self.downsample = nn.Conv2d(
            base_channels, base_channels * 2,
            kernel_size=4, stride=2, padding=1,
        )
        self.middle = TimeResidualBlock(
            base_channels * 2, base_channels * 2, time_dim
        )
        self.upsample = nn.ConvTranspose2d(
            base_channels * 2, base_channels,
            kernel_size=4, stride=2, padding=1,
        )
        self.block2 = TimeResidualBlock(
            base_channels * 2, base_channels, time_dim
        )
        self.output = nn.Sequential(
            nn.GroupNorm(8, base_channels),
            nn.SiLU(),
            nn.Conv2d(
                base_channels, 1, kernel_size=3, padding=1
            ),
        )

    def forward(self, x, timesteps):
        time_embedding = self.time_mlp(timesteps)
        h1 = self.block1(self.stem(x), time_embedding)
        h2 = self.middle(self.downsample(h1), time_embedding)
        h3 = self.upsample(h2)
        h = torch.cat([h3, h1], dim=1)
        h = self.block2(h, time_embedding)
        return self.output(h)
```

Đây là U-Net nhỏ để minh họa timestep conditioning và skip connection. Nó không có đầy đủ attention, nhiều resolution levels hay các tối ưu trong U-Net dùng ở diffusion hiện đại. Với ảnh 28×28, kiến trúc nhỏ giúp thử nghiệm trước khi tăng độ phức tạp.

### 5.3. Noise schedule và q-sampling

```python
class DDPM:
    def __init__(self, timesteps=200, beta_start=1e-4, beta_end=0.05):
        self.timesteps = timesteps
        self.betas = torch.linspace(beta_start, beta_end, timesteps)
        self.alphas = 1.0 - self.betas
        self.alpha_bars = torch.cumprod(self.alphas, dim=0)
        self.alpha_bars_prev = F.pad(
            self.alpha_bars[:-1], (1, 0), value=1.0
        )

    @staticmethod
    def extract(values, timesteps, reference):
        values = values.to(reference.device)
        selected = values.gather(0, timesteps)
        return selected.view(-1, 1, 1, 1)

    def q_sample(self, x_start, timesteps, noise=None):
        if noise is None:
            noise = torch.randn_like(x_start)
        alpha_bar = self.extract(
            self.alpha_bars, timesteps, x_start
        )
        noisy = (
            torch.sqrt(alpha_bar) * x_start
            + torch.sqrt(1.0 - alpha_bar) * noise
        )
        return noisy, noise

    @torch.inference_mode()
    def sample(self, model, count, device):
        model.eval()
        betas = self.betas.to(device)
        alphas = self.alphas.to(device)
        alpha_bars = self.alpha_bars.to(device)
        alpha_bars_prev = self.alpha_bars_prev.to(device)
        x = torch.randn(count, 1, 28, 28, device=device)

        for step in reversed(range(self.timesteps)):
            timesteps = torch.full(
                (count,), step, device=device, dtype=torch.long
            )
            predicted_noise = model(x, timesteps)
            beta_t = betas[step]
            alpha_t = alphas[step]
            alpha_bar_t = alpha_bars[step]

            mean = (
                x
                - beta_t / torch.sqrt(1.0 - alpha_bar_t)
                * predicted_noise
            ) / torch.sqrt(alpha_t)

            if step > 0:
                alpha_bar_prev = alpha_bars_prev[step]
                posterior_variance = (
                    beta_t * (1.0 - alpha_bar_prev)
                    / (1.0 - alpha_bar_t)
                )
                x = mean + torch.sqrt(posterior_variance) * torch.randn_like(x)
            else:
                x = mean

        return x.clamp(-1.0, 1.0)
```

Với cấu hình demo 200 bước, beta_end=0.05 làm tổng mức nhiễu tích lũy đủ lớn để phân phối cuối gần Gaussian noise hơn so với giữ nguyên schedule 1.000 bước nhưng cắt ngắn số timestep. Đây là schedule khởi đầu cần được kiểm tra qua alpha_bars[-1] và sample grids; không xem nó là cấu hình tối ưu cho mọi dữ liệu. Class giữ schedule trên CPU rồi chuyển các vectors cần dùng sang device trong sampling. Với dự án lớn, nên đăng ký schedule tensors thành buffers trong một nn.Module để quản lý device/checkpoint nhất quán.

### 5.4. Huấn luyện noise prediction

```python
def train_diffusion(
    model,
    diffusion,
    train_loader,
    val_loader,
    device,
    epochs=10,
):
    model.to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=2e-4, weight_decay=1e-4
    )
    history = {"train_loss": [], "val_loss": []}

    for epoch in range(epochs):
        model.train()
        train_total = 0.0
        train_count = 0

        for images, _ in train_loader:
            x_start = images.to(device) * 2.0 - 1.0
            batch = x_start.size(0)
            timesteps = torch.randint(
                0, diffusion.timesteps, (batch,), device=device
            )
            noisy_images, noise = diffusion.q_sample(x_start, timesteps)
            predicted_noise = model(noisy_images, timesteps)
            loss = F.mse_loss(predicted_noise, noise)

            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            train_total += loss.item() * batch
            train_count += batch

        model.eval()
        val_total = 0.0
        val_count = 0
        with torch.inference_mode():
            for images, _ in val_loader:
                x_start = images.to(device) * 2.0 - 1.0
                batch = x_start.size(0)
                timesteps = torch.randint(
                    0, diffusion.timesteps, (batch,), device=device
                )
                noisy_images, noise = diffusion.q_sample(x_start, timesteps)
                predicted_noise = model(noisy_images, timesteps)
                loss = F.mse_loss(predicted_noise, noise)
                val_total += loss.item() * batch
                val_count += batch

        train_loss = train_total / train_count
        val_loss = val_total / val_count
        history["train_loss"].append(train_loss)
        history["val_loss"].append(val_loss)
        print(
            f"Epoch {epoch + 1:02d}/{epochs}: "
            f"train={train_loss:.5f}, val={val_loss:.5f}"
        )

    return history


diffusion = DDPM(timesteps=200)
diffusion_model = SmallUNet()
diffusion_history = train_diffusion(
    diffusion_model, diffusion, train_loader, val_loader, device, epochs=10
)
```

Validation loss lấy timestep ngẫu nhiên nên có thể dao động giữa epochs. Để so sánh ổn định hơn, có thể cố định validation noise/timestep set hoặc đánh giá trên nhiều draws rồi lấy trung bình. Không chọn checkpoint chỉ theo một validation batch ngẫu nhiên.

### 5.5. Sinh ảnh bằng reverse process

```python
import matplotlib.pyplot as plt
from torchvision.utils import make_grid


def show_diffusion_samples(model, diffusion, device, count=64):
    samples = diffusion.sample(model, count, device)
    samples = (samples + 1.0) / 2.0
    grid = make_grid(samples.cpu(), nrow=8)
    plt.figure(figsize=(7, 7))
    plt.imshow(grid.permute(1, 2, 0).squeeze(), cmap="gray")
    plt.axis("off")
    plt.show()


show_diffusion_samples(diffusion_model, diffusion, device)
```

Với 200 reverse steps, sampling chậm hơn một forward pass đơn lẻ. Đây là đặc tính quan trọng khi so sánh với GAN: GAN thường sinh ảnh bằng một lần forward của Generator, còn DDPM cơ bản cần nhiều lần gọi denoising network.

## 6. Lưu checkpoint và theo dõi thí nghiệm

### 6.1. Lưu đủ thông tin để tái lập

Không chỉ lưu weights. Hãy lưu:
- Model state_dict.
- Optimizer state nếu muốn tiếp tục training.
- Epoch/step.
- Dataset/split seed.
- Training seed.
- Model hyperparameters.
- Noise schedule/latent dimension.
- Framework/device/precision.
- History của loss.

Ví dụ:

```python
from pathlib import Path


def save_checkpoint(
    path,
    model,
    optimizer,
    epoch,
    config,
    history,
):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "epoch": epoch,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "config": config,
            "history": history,
        },
        path,
    )
```

Khi load checkpoint, khởi tạo đúng kiến trúc/config trước rồi nạp weights. Với GAN, cần lưu cả Generator và Discriminator; với diffusion, lưu timestep count và beta schedule để sampling khớp training.

### 6.2. Theo dõi loss và samples

Mỗi epoch hoặc một số steps cố định, lưu:
- Train/validation loss.
- Learning rate.
- Elapsed time và peak memory nếu đo được.
- Reconstruction grid (AE).
- Fixed-noise sample grid (GAN).
- Fixed-seed sample grid (diffusion).
- Checkpoint ID và config.

Loss là tín hiệu chẩn đoán, không phải thước đo chất lượng duy nhất. Đặc biệt với GAN, loss có thể dao động trong khi sample quality thay đổi theo cách không đơn điệu.

### 6.3. Lưu history thành CSV

```python
import csv


def save_history(path, history):
    keys = list(history.keys())
    rows = zip(*(history[key] for key in keys))
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(keys)
        writer.writerows(rows)
```

Ghi thêm config hoặc metadata đi kèm history để biết kết quả thuộc dataset split, seed và model version nào.

## 7. Đánh giá và so sánh ba nhánh

### 7.1. Không dùng một metric cho mọi mục tiêu

| Tiêu chí | Autoencoder | GAN | Diffusion |
| --- | --- | --- | --- |
| Mục tiêu chính | Tái tạo input | Sinh mẫu mới | Sinh mẫu mới qua denoising |
| Loss training | Reconstruction loss | Adversarial losses | Noise-prediction MSE |
| Metric cơ bản | Test MSE/MAE | FID/precision-recall nếu đủ mẫu | FID/precision-recall nếu đủ mẫu |
| Kiểm tra trực quan | Input vs reconstruction | Fixed-noise sample grids | Fixed-seed sample grids |
| Tốc độ sinh | Một lần encoder/decoder | Thường một Generator forward | Nhiều denoising steps |
| Failure mode | Blur, mất chi tiết, overfitting | Mode collapse, mất cân bằng G/D | Sample nhiễu, shape không ổn, sampling chậm |

### 7.2. Reconstruction metrics

Với AE, tính MSE trên test set:

```python
def evaluate_autoencoder(model, test_loader, device):
    model.eval()
    squared_error = 0.0
    absolute_error = 0.0
    element_count = 0

    with torch.inference_mode():
        for images, _ in test_loader:
            images = images.to(device)
            reconstructions, _ = model(images)
            squared_error += F.mse_loss(
                reconstructions, images, reduction="sum"
            ).item()
            absolute_error += F.l1_loss(
                reconstructions, images, reduction="sum"
            ).item()
            element_count += images.numel()

    return {
        "mse": squared_error / element_count,
        "mae": absolute_error / element_count,
    }
```

MSE/MAE thấp cho biết pixel reconstruction gần input hơn, nhưng không luôn đồng nghĩa ảnh nhìn tự nhiên hơn. Perceptual quality có thể cần metric khác nếu đó là mục tiêu chính.

### 7.3. Generative metrics

FID so sánh phân phối feature của ảnh thật và ảnh sinh. FID cần đủ số lượng samples và feature extractor phù hợp. FashionMNIST là ảnh grayscale nhỏ, trong khi một số implementation FID mặc định dùng Inception feature extractor huấn luyện trên ảnh màu tự nhiên; nếu dùng, phải giải thích preprocessing và giới hạn diễn giải. Không so trực tiếp FID từ pipeline khác nhau.

Với dự án đầu tiên:
- Ưu tiên sample grids cố định và kiểm tra diversity.
- Nếu tính FID, dùng cùng số ảnh, cùng preprocessing và cùng extractor cho mọi model.
- Ghi rõ metric implementation/version.
- Không dùng test images để tuning model sau khi xem metric.

### 7.4. So sánh compute và tốc độ

Ghi:
- Training wall-clock và GPU-hours.
- Số parameters.
- Peak GPU memory.
- Sampling latency cho cùng số ảnh.
- Batch size và device.
- Số denoising steps của diffusion.
- Thời gian warmup và runtime.

Để so tốc độ sinh, đo end-to-end sampling time sau warmup trên cùng phần cứng. GAN thường có lợi thế về số bước inference; diffusion có thể tạo chất lượng/đa dạng tốt hơn trong một số setting nhưng phải trả chi phí nhiều denoising steps.

## 8. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| AE output gần như một màu | Decoder chưa học, learning rate hoặc normalization sai | Kiểm tra output range, loss và gradient |
| AE reconstruction quá mờ | MSE khuyến khích trung bình hóa chi tiết | Tăng latent capacity hoặc thử loss/perceptual objective phù hợp |
| GAN sinh cùng một kiểu ảnh | Mode collapse | Theo dõi diversity, điều chỉnh G/D, thử regularization |
| GAN loss dao động mạnh | G/D mất cân bằng hoặc learning rate cao | Giảm LR, kiểm tra update ratio và sample grids |
| Discriminator luôn thắng | Generator yếu hoặc D quá mạnh | Giảm D capacity/LR, kiểm tra gradient của G |
| GAN output ngoài dải mong muốn | Real images không normalize giống Tanh output | Chuẩn hóa real images về [-1,1] |
| Diffusion chỉ sinh noise | Timestep/noise schedule hoặc target normalization sai | Kiểm tra q-sampling, time embedding và reverse formula |
| Diffusion training loss giảm nhưng samples xấu | Reverse sampler hoặc checkpoint chưa phù hợp | Kiểm tra alpha/beta indexing và sample grid qua epochs |
| CUDA out of memory | Batch/model quá lớn | Giảm batch size, base channels hoặc sample count |
| Validation loss thấp nhưng test xấu | Overfitting hoặc split/preprocessing mismatch | Kiểm tra split, normalization và checkpoint selection |
| Kết quả khác giữa các lần chạy | Seed/config không được cố định hoặc kernels nondeterministic | Ghi seed và môi trường, chạy nhiều seeds |
| Ảnh sinh bị cắt/range sai khi hiển thị | Quên đổi [-1,1] về [0,1] | Chuyển scale trước khi vẽ |

## 9. Quy trình thực hiện dự án

### Bước 1 — Chọn một nhánh

Chọn AE nếu mục tiêu là representation/reconstruction; chọn GAN nếu muốn học adversarial generation; chọn diffusion nếu muốn học denoising process và có compute phù hợp.

### Bước 2 — Khóa dataset và preprocessing

Tải FashionMNIST, tạo train/validation split cố định và giữ test độc lập. Ghi input shape và value range cho nhánh đã chọn.

### Bước 3 — Chạy baseline ngắn

Chạy 1–2 epochs để xác nhận:
- Tensor shapes đúng.
- Loss hữu hạn, không phải NaN.
- Gradient có tồn tại.
- Model output đúng shape/range.
- Checkpoint và sample images được lưu.

### Bước 4 — Huấn luyện đầy đủ trong budget

Tăng epochs theo thời gian/VRAM cho phép. Không thay đổi nhiều hyperparameters cùng lúc; lưu mỗi lần thử thành config/run riêng.

### Bước 5 — Đánh giá validation và chọn checkpoint

AE chọn theo validation reconstruction metric. GAN/diffusion cần kết hợp loss, sample grids và metric generation nếu có. Không xem test để chọn checkpoint.

### Bước 6 — Đánh giá test một lần theo protocol

Chạy metric đã định trước trên test set. Lưu predictions/samples, config, seed, runtime và giới hạn.

### Bước 7 — Viết báo cáo

Nêu câu hỏi, kiến trúc, dataset/split, hyperparameters, compute budget, kết quả, ảnh mẫu, failure modes và hướng cải thiện.

## 10. Checklist bàn giao dự án

### Dữ liệu và môi trường
- [ ] Dataset/version được ghi.
- [ ] Train/validation/test splits rõ ràng.
- [ ] Preprocessing và input value range đúng.
- [ ] Seed và device được ghi.
- [ ] Batch size phù hợp VRAM.

### Model và training
- [ ] Chọn rõ AE, GAN hoặc diffusion.
- [ ] Tensor shapes được kiểm tra.
- [ ] Loss đúng với output activation và target range.
- [ ] Training/validation loops tách biệt.
- [ ] Checkpoint lưu weights, config và optimizer state.
- [ ] Loss history và sample grids được lưu.

### Evaluation
- [ ] AE báo MSE/MAE trên test.
- [ ] GAN/diffusion có sample grids và diversity review.
- [ ] FID chỉ dùng khi preprocessing/extractor/số samples phù hợp.
- [ ] Sampling latency đo trên cùng device.
- [ ] Kết luận nêu giới hạn và failure modes.

### Báo cáo
- [ ] Có mô tả mục tiêu và lựa chọn nhánh.
- [ ] Có bảng hyperparameters.
- [ ] Có ảnh mẫu thật/reconstruction/generated.
- [ ] Có loss curves hoặc log.
- [ ] Có chi phí training/sampling.
- [ ] Không trình bày số liệu minh họa như kết quả thực nghiệm.

## 11. Bài tập tự kiểm tra

### Bài 1 — Chọn nhánh dự án

Bạn có laptop CPU, muốn hoàn thành dự án trong một buổi và mục tiêu là học latent representation. Nên chọn nhánh nào? Vì sao?

### Bài 2 — Value range

AE dùng sigmoid output với target trong [0,1]. Nếu chuyển sang GAN dùng Tanh nhưng quên normalize ảnh thật về [-1,1], vấn đề nào có thể xuất hiện?

### Bài 3 — GAN update

Vì sao cần dùng fake_images.detach() khi cập nhật Discriminator nhưng không detach generated images khi cập nhật Generator?

### Bài 4 — Diffusion objective

Trong DDPM, model dự đoán noise $\epsilon$. Input và target của model trong training loop là gì? Timestep được dùng để làm gì?

### Bài 5 — Đọc loss

GAN có Generator loss giảm nhưng ảnh sinh ngày càng giống nhau. Đây có thể là hiện tượng gì? Cần quan sát thêm chỉ số/hình ảnh nào?

### Bài 6 — Đánh giá đúng mục tiêu

Vì sao không nên dùng MSE giữa ảnh GAN sinh và một ảnh test ngẫu nhiên làm metric chính? Nêu metric hoặc cách đánh giá phù hợp hơn.

### Bài 7 — Chi phí sampling

GAN sinh 64 ảnh bằng một forward, diffusion sinh 64 ảnh qua 200 denoising steps. Những yếu tố nào cần giữ cố định để so sampling latency công bằng?

### Bài 8 — Báo cáo tái lập

Liệt kê thông tin tối thiểu cần lưu cùng checkpoint để người khác tiếp tục training hoặc tái tạo sample images.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Chọn convolutional AE. Mô hình nhỏ, training objective đơn giản và có thể chạy trên CPU; latent vector trực tiếp phục vụ mục tiêu representation.

**Bài 2:** Discriminator có thể phân biệt ảnh thật/giả dựa trên value range thay vì nội dung. Điều này làm adversarial training mất ý nghĩa. Normalize ảnh thật về [-1,1] để khớp Tanh output.

**Bài 3:** Khi update D, detach ngăn gradient đi vào G và tránh giữ graph không cần thiết. Khi update G, cần gradient qua D để cập nhật G nên không detach generated images.

**Bài 4:** Input là noisy image $x_t$ và timestep $t$; target là Gaussian noise $\epsilon$ đã thêm vào $x_0$. Timestep cho mạng biết mức nhiễu hiện tại để dự đoán đúng noise ở mỗi mức.

**Bài 5:** Có thể là mode collapse. Kiểm tra diversity trong fixed/random sample grids, precision/recall hoặc metric coverage phù hợp; không kết luận từ Generator loss đơn lẻ.

**Bài 6:** GAN không được huấn luyện để tái tạo từng ảnh test tương ứng. Dùng sample grids, diversity checks và FID/precision-recall nếu số lượng mẫu, feature extractor và preprocessing hợp lệ.

**Bài 7:** Cùng phần cứng, precision, batch size, số ảnh, warmup, runtime và cách đồng bộ GPU. Cần báo rõ diffusion steps; không che chi phí 200 forward passes.

**Bài 8:** Model/optimizer state, epoch/step, seed, dataset/split version, preprocessing, architecture hyperparameters, latent dimension hoặc beta schedule/timestep count, optimizer/LR, batch size, device/precision và training history.

</details>

## 12. Tài liệu tham khảo

- [PyTorch Tutorials](https://pytorch.org/tutorials/): dataset, model, training loop và checkpoint.
- [torchvision Datasets — FashionMNIST](https://pytorch.org/vision/stable/generated/torchvision.datasets.FashionMNIST.html): tải và sử dụng FashionMNIST.
- [Auto-Encoding Variational Bayes](https://arxiv.org/abs/1312.6114): nền tảng về latent-variable generative models; VAE mở rộng autoencoder bằng latent distribution và regularization.
- [Generative Adversarial Networks](https://arxiv.org/abs/1406.2661): bài báo GAN gốc.
- [Unsupervised Representation Learning with Deep Convolutional GANs](https://arxiv.org/abs/1511.06434): kiến trúc DCGAN và thực hành convolutional GAN.
- [Denoising Diffusion Probabilistic Models](https://arxiv.org/abs/2006.11239): cơ sở DDPM và noise prediction.
- [Improved Denoising Diffusion Probabilistic Models](https://arxiv.org/abs/2102.09672): cải tiến noise schedule và sampling.

## Tổng kết

Một dự án sinh dữ liệu vừa sức nên bắt đầu bằng dataset nhỏ, preprocessing rõ ràng và một baseline có thể chạy lại. Autoencoder phù hợp để học reconstruction và latent representation; GAN phù hợp để thực hành adversarial optimization và đánh giá diversity; diffusion phù hợp để hiểu noise schedule, timestep conditioning và reverse denoising.

Hãy chọn metric theo đúng mục tiêu, giữ test set độc lập, lưu seed/config/checkpoint và so sánh compute cùng điều kiện. Ảnh mẫu và loss curves cần được đọc cùng nhau: loss thấp không tự bảo đảm generation tốt, còn một sample đẹp không chứng minh model tạo được phân phối đa dạng. Một báo cáo tốt thể hiện cả kết quả, chi phí, độ ổn định và những gì mô hình chưa làm được.

