# Học biểu diễn tự giám sát và đánh giá theo ngân sách nhãn

Dự án này xây dựng pipeline học biểu diễn ảnh bằng self-supervised contrastive learning, sau đó đo mức hữu ích của biểu diễn khi downstream task chỉ có một phần nhãn. Phương pháp chính là SimCLR với backbone ResNet18: từ mỗi ảnh tạo hai views độc lập, đưa qua encoder và projection head, rồi tối ưu để hai views cùng ảnh gần nhau trong embedding space trong khi các ảnh khác trong batch đóng vai trò negatives.

Sau pretraining, bỏ projection head và đánh giá encoder theo ba cách: k-nearest neighbors (kNN), linear probing với encoder đóng băng, và fine-tuning trên các tập nhãn con. Một ResNet18 khởi tạo ngẫu nhiên được huấn luyện có giám sát trên cùng các tập nhãn con làm baseline. Nhờ vậy, thí nghiệm trả lời được liệu self-supervised pretraining có giúp giảm nhu cầu nhãn hay không, và lợi ích có còn khi tính cả chi phí pretraining.

Dự án sử dụng PyTorch và torchvision, với dữ liệu ảnh nhiều lớp. Trong giai đoạn pretraining, pipeline chỉ đọc ảnh và tạo views; nhãn không được đưa vào loss. Nhãn chỉ được sử dụng ở downstream evaluation. Người học sẽ kiểm tra dữ liệu, chia split theo entity khi cần, huấn luyện SimCLR, tạo label subsets, đánh giá biểu diễn, phân tích lỗi và lập báo cáo compute/quality.

Bài học thuộc chương **Dự án thực hành** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu dự án

Sau khi hoàn thành, người học có thể:

1. Xây dựng pipeline self-supervised contrastive learning bằng PyTorch.
2. Tạo hai augmentation views độc lập từ cùng một ảnh.
3. Huấn luyện encoder và projection head bằng InfoNCE/NT-Xent.
4. Giữ nhãn tách khỏi pretraining objective.
5. Tạo các label subsets có phân tầng và dùng chung giữa các phương pháp.
6. Đánh giá frozen representations bằng kNN và linear probe.
7. Fine-tune pretrained encoder trên từng label budget.
8. So sánh với baseline cùng kiến trúc khởi tạo ngẫu nhiên.
9. Báo cáo accuracy, macro-F1, per-class recall và learning curves.
10. Phát hiện data leakage, false negatives và augmentation không phù hợp.
11. Tính riêng pretraining cost, downstream cost và total campaign cost.
12. Lưu checkpoint, config, seed và môi trường để tái lập.

## 1. Đề bài và câu hỏi nghiên cứu

### 1.1. Bài toán

Cho tập ảnh thuộc K lớp. Xây dựng một encoder \(f_\theta\) ánh xạ ảnh sang embedding. Giai đoạn đầu học embedding từ ảnh không dùng nhãn; giai đoạn sau sử dụng một phần nhãn để đánh giá khả năng phân tách và thích nghi với classification task.

Đầu vào chuẩn hóa về 224 × 224 RGB. Backbone ResNet18 tạo vector đặc trưng 512 chiều. Projection head ánh xạ vector này sang embedding 128 chiều dùng trong contrastive loss. Ở downstream stage, projection head được bỏ đi và encoder 512 chiều được sử dụng.

### 1.2. Câu hỏi nghiên cứu

- RQ1: SimCLR pretraining có cải thiện linear-probe macro-F1 so với encoder ResNet18 khởi tạo ngẫu nhiên không?
- RQ2: Lợi ích thay đổi thế nào khi downstream labels chỉ còn 1%, 5%, 10%, 25% hoặc 100%?
- RQ3: Linear probe và full fine-tuning cho kết luận giống nhau hay khác nhau?
- RQ4: kNN có phản ánh được cấu trúc lân cận trong embedding space không?
- RQ5: Lợi ích downstream có xứng đáng với compute cost của pretraining không?
- RQ6: Các lỗi còn lại tập trung ở lớp hiếm, nhóm entity, điều kiện chụp hay domain cụ thể nào?

### 1.3. Phạm vi so sánh

| Nhánh | Encoder | Nhãn trong training | Cách đánh giá |
|---|---|---|---|
| SSL pretraining | ResNet18 + projection head | Không dùng | Train trên ảnh train không nhãn |
| SSL linear probe | ResNet18 SSL | Dùng label subset | Encoder frozen, train linear head |
| SSL fine-tuning | ResNet18 SSL | Dùng label subset | Cập nhật encoder và head |
| Scratch baseline | ResNet18 random init | Cùng label subset | Train có giám sát từ đầu |

Tất cả nhánh downstream dùng cùng train/validation/test split, label subsets, metric và checkpoint selection rule. SSL pretraining được phép đọc ảnh thuộc train partition mà không đọc nhãn của chúng; validation/test images không được đưa vào pretraining trong protocol inductive của dự án.

## 2. Dữ liệu và split protocol

### 2.1. Yêu cầu dữ liệu

Chọn bộ dữ liệu:
- Có ít nhất 3 lớp.
- Có đủ mẫu cho train, validation và test.
- Có nhãn với định nghĩa rõ ràng.
- Phản ánh điều kiện ảnh trong downstream use case.
- Có quyền sử dụng phù hợp.
- Không chứa dữ liệu cá nhân/nhạy cảm chưa được phép xử lý.

Nên có đủ ảnh trong mỗi lớp để tạo label subsets nhỏ. Nếu lớp hiếm chỉ có vài ảnh, tỷ lệ 1% có thể không chứa lớp đó; cần tăng minimum samples per class hoặc bỏ fraction không khả thi và ghi rõ.

### 2.2. Tổ chức dữ liệu

Một cấu trúc tách vùng ảnh không nhãn khỏi nhãn downstream:

~~~text
dataset/
  unlabeled_train/
    opaque_000001.jpg
    opaque_000002.jpg
    opaque_000003.jpg
  train/
    class_a/
      image_001.jpg
    class_b/
      image_101.jpg
  val/
    class_a/
    class_b/
  test/
    class_a/
    class_b/
~~~

unlabeled_train chứa ảnh thuộc train partition, dùng cho self-supervised pretraining. Tên file và đường dẫn nên là opaque IDs để không vô tình đưa tên lớp vào pipeline pretraining. Thư mục train có nhãn downstream; các file có thể là bản sao hoặc symbolic links của ảnh tương ứng trong vùng không nhãn.

Không đưa validation/test ảnh vào unlabeled_train trong protocol inductive. Nếu nghiên cứu cố ý dùng cả target test inputs không nhãn, đó là transductive setting và phải khai báo riêng.

### 2.3. Group-aware split và deduplication

Nếu nhiều ảnh đến từ cùng người, sản phẩm, video, phiên chụp, camera hoặc địa điểm, chia theo group ID trước khi tạo các thư mục. Toàn bộ ảnh của một entity phải nằm trong một split nếu mục tiêu là generalization sang entity mới.

Trước split:
1. Kiểm tra file hỏng và ảnh không đọc được.
2. Deduplicate exact duplicates.
3. Kiểm tra near-duplicates/crops/frames liên quan.
4. Xác định group ID phù hợp.
5. Chia groups thành train/validation/test.
6. Lưu split manifest bất biến.

Không chia ngẫu nhiên theo file ảnh khi các ảnh liên quan có thể xuất hiện ở nhiều split. SSL pretraining không dùng nhãn nhưng vẫn có thể gây leakage nếu model đã thấy test images.

### 2.4. Phân tích phân bố lớp

Báo số ảnh và số entity cho mỗi lớp ở từng split. Với label subset, giữ sampling stratified và group-aware. Nếu một group chứa nhiều lớp hoặc một subject có nhiều nhãn, cần xác định quy tắc sampling phù hợp thay vì giả định mỗi file độc lập.

## 3. Thiết lập môi trường và tái lập

Cài đặt các thư viện cần thiết:

~~~text
torch
torchvision
numpy
scikit-learn
pillow
matplotlib
~~~

Kiểm tra runtime:

~~~python
import torch
import torchvision

print("PyTorch:", torch.__version__)
print("Torchvision:", torchvision.__version__)
print("CUDA:", torch.cuda.is_available())

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))
~~~

Đặt seed cơ bản:

~~~python
import random
import numpy as np
import torch

def seed_everything(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
~~~

Seed không bảo đảm mọi CUDA operation deterministic. Ghi version PyTorch/torchvision, driver, GPU, seed, DataLoader workers và deterministic settings. Chạy nhiều seeds cho kết quả cuối nếu ngân sách cho phép.

## 4. Augmentation cho hai views

### 4.1. Tại sao cần hai views?

Với mỗi ảnh gốc x, tạo hai views độc lập \(t_1(x)\) và \(t_2(x)\). Chúng khác nhau về crop, màu sắc hoặc biến đổi hình học nhưng vẫn nên giữ ngữ nghĩa của ảnh. SimCLR học để embeddings của hai views cùng ảnh gần nhau.

Augmentation định nghĩa invariances mà model được khuyến khích học. Nếu biến đổi làm mất vật thể hoặc thay đổi nhãn, positive pair sẽ tạo tín hiệu sai.

### 4.2. Hai-crop transform

~~~python
from torchvision import transforms

class TwoCropsTransform:
    def __init__(self, base_transform):
        self.base_transform = base_transform

    def __call__(self, image):
        view1 = self.base_transform(image)
        view2 = self.base_transform(image)
        return view1, view2

pretrain_transform = transforms.Compose([
    transforms.RandomResizedCrop(
        224,
        scale=(0.2, 1.0),
    ),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.RandomApply(
        [
            transforms.ColorJitter(
                brightness=0.4,
                contrast=0.4,
                saturation=0.4,
                hue=0.1,
            )
        ],
        p=0.8,
    ),
    transforms.RandomGrayscale(p=0.2),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
    ),
])

two_view_transform = TwoCropsTransform(pretrain_transform)
~~~

Đây là augmentation recipe minh họa theo SimCLR. Cần điều chỉnh theo miền dữ liệu:
- Nếu hướng trái/phải có ý nghĩa, bỏ horizontal flip.
- Nếu màu sắc là tín hiệu phân lớp, giảm ColorJitter.
- Nếu vật thể nhỏ, crop scale quá thấp có thể xóa vật thể.
- Với ảnh y tế/ảnh công nghiệp, cần chuyên gia miền kiểm tra biến đổi.
- Không dùng augmentation làm thay đổi nhãn chỉ để tăng độ đa dạng.

### 4.3. Evaluation transform

Downstream evaluation dùng transform xác định, không augmentation ngẫu nhiên:

~~~python
eval_transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
    ),
])
~~~

Giữ evaluation transform giống nhau giữa các phương pháp. Nếu chọn normalization/preprocessing khác, ghi rõ và áp dụng protocol tương đương.

## 5. Dataset không nhãn và dataset downstream có nhãn

### 5.1. Flat image dataset cho pretraining

Dataset này chỉ quét ảnh trong một thư mục phẳng và trả về hai views; nó không đọc class labels:

~~~python
from pathlib import Path
from PIL import Image
from torch.utils.data import Dataset

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

class UnlabeledImageDataset(Dataset):
    def __init__(self, root, transform):
        root = Path(root)
        self.paths = sorted(
            path for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
        )
        self.transform = transform

        if not self.paths:
            raise ValueError(f"No images found under {root}")

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, index):
        with Image.open(self.paths[index]) as image:
            image = image.convert("RGB")
            view1, view2 = self.transform(image)
        return view1, view2
~~~

Không truyền labels vào dataset này. Nếu tên thư mục cha hoặc filename có thể tiết lộ class, nên tạo vùng pretraining với opaque paths.

### 5.2. ImageFolder cho downstream task

~~~python
from pathlib import Path
from torchvision.datasets import ImageFolder

data_root = Path("dataset")

train_eval_dataset = ImageFolder(
    data_root / "train",
    transform=eval_transform,
)
val_dataset = ImageFolder(
    data_root / "val",
    transform=eval_transform,
)
test_dataset = ImageFolder(
    data_root / "test",
    transform=eval_transform,
)

if train_eval_dataset.class_to_idx != val_dataset.class_to_idx:
    raise ValueError("Train/validation class mapping differs")
if train_eval_dataset.class_to_idx != test_dataset.class_to_idx:
    raise ValueError("Train/test class mapping differs")

class_names = train_eval_dataset.classes
num_classes = len(class_names)
targets = np.asarray(train_eval_dataset.targets)

print("Classes:", class_names)
print("Class mapping:", train_eval_dataset.class_to_idx)
print("Train/val/test:", len(train_eval_dataset), len(val_dataset), len(test_dataset))
~~~

Tạo dataset train có augmentation cho fine-tuning/scratch:

~~~python
train_aug_transform = transforms.Compose([
    transforms.RandomResizedCrop(224, scale=(0.75, 1.0)),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
    ),
])

train_aug_dataset = ImageFolder(
    data_root / "train",
    transform=train_aug_transform,
)

if train_aug_dataset.class_to_idx != train_eval_dataset.class_to_idx:
    raise ValueError("Train augmentation dataset mapping differs")
~~~

Dùng cùng thứ tự file của ImageFolder để indices trong label subset trỏ đúng ảnh ở cả hai dataset.

### 5.3. DataLoaders

~~~python
from torch.utils.data import DataLoader

def seed_worker(worker_id):
    worker_seed = torch.initial_seed() % (2 ** 32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)

def make_loader(dataset, batch_size, shuffle, seed=42, drop_last=False):
    generator = torch.Generator()
    generator.manual_seed(seed)

    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=shuffle,
        num_workers=4,
        pin_memory=(device.type == "cuda"),
        worker_init_fn=seed_worker,
        generator=generator,
        drop_last=drop_last,
    )

unlabeled_dataset = UnlabeledImageDataset(
    data_root / "unlabeled_train",
    transform=two_view_transform,
)

pretrain_loader = make_loader(
    unlabeled_dataset,
    batch_size=256,
    shuffle=True,
    seed=42,
    drop_last=True,
)

val_loader = make_loader(
    val_dataset,
    batch_size=128,
    shuffle=False,
)

test_loader = make_loader(
    test_dataset,
    batch_size=128,
    shuffle=False,
)
~~~

Contrastive loss cần batch có ít nhất hai ảnh gốc để có negatives. drop_last=True giữ batch size ổn định; nếu dataset nhỏ, giảm batch size nhưng không xuống dưới 2. Trên môi trường hạn chế multiprocessing, đặt num_workers=0.

## 6. Xây dựng SimCLR encoder và projection head

### 6.1. Encoder

Dùng ResNet18 không có classification head. Backbone trả embedding 512 chiều:

~~~python
import torch
import torch.nn as nn
from torchvision.models import resnet18

class ResNet18Encoder(nn.Module):
    def __init__(self, backbone=None):
        super().__init__()
        if backbone is None:
            backbone = resnet18(weights=None)
        feature_dim = backbone.fc.in_features
        backbone.fc = nn.Identity()
        self.backbone = backbone
        self.feature_dim = feature_dim

    def forward(self, images):
        return self.backbone(images)
~~~

Weights được khởi tạo ngẫu nhiên để dự án đo tác động của self-supervised pretraining. Nếu dùng checkpoint pretrained có sẵn, phải khai báo nguồn và tách thành một nhánh thí nghiệm khác.

### 6.2. Projection head

SimCLR tối ưu contrastive objective trên projection space z, không trực tiếp trên feature h:

\[
h=f_\theta(x), \qquad z=g_\phi(h).
\]

Projection head MLP:

~~~python
class ProjectionHead(nn.Module):
    def __init__(self, input_dim=512, hidden_dim=512, output_dim=128):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(input_dim, hidden_dim, bias=False),
            nn.BatchNorm1d(hidden_dim),
            nn.ReLU(inplace=True),
            nn.Linear(hidden_dim, output_dim),
        )

    def forward(self, features):
        return self.layers(features)

class SimCLRModel(nn.Module):
    def __init__(self, projection_dim=128):
        super().__init__()
        self.encoder = ResNet18Encoder()
        self.projector = ProjectionHead(
            input_dim=self.encoder.feature_dim,
            output_dim=projection_dim,
        )

    def forward(self, images):
        features = self.encoder(images)
        projections = self.projector(features)
        return features, projections
~~~

Sau pretraining, dùng encoder làm representation network và bỏ projector khi downstream evaluation. Không đánh giá linear probe trên projection output nếu protocol yêu cầu backbone representation; nếu muốn so sánh cả hai, báo thành hai feature spaces riêng.

## 7. Contrastive loss: NT-Xent / InfoNCE

### 7.1. Ý tưởng

Với batch B ảnh gốc, tạo 2B views. Mỗi view có đúng một positive tương ứng là view còn lại của cùng ảnh. Các views khác trong batch là negatives.

Similarity dùng cosine similarity sau L2 normalization. Temperature \(\tau\) điều khiển độ sắc của phân phối logits.

### 7.2. Cài đặt loss

~~~python
import torch
import torch.nn.functional as F

def nt_xent_loss(z1, z2, temperature=0.1):
    batch_size = z1.size(0)

    if batch_size < 2:
        raise ValueError("Contrastive batch must contain at least 2 images")

    z1 = F.normalize(z1, dim=1)
    z2 = F.normalize(z2, dim=1)

    embeddings = torch.cat([z1, z2], dim=0)
    similarity = embeddings @ embeddings.T
    logits = similarity / temperature

    total = 2 * batch_size
    self_mask = torch.eye(
        total,
        device=logits.device,
        dtype=torch.bool,
    )
    logits = logits.masked_fill(self_mask, float("-inf"))

    positive_targets = (
        torch.arange(total, device=logits.device) + batch_size
    ) % total

    return F.cross_entropy(logits, positive_targets)
~~~

Mỗi hàng trong logits dự đoán index của positive view. Đường chéo self-similarity bị loại khỏi denominator. Hàm trên dùng negatives trong cùng process/batch; distributed SimCLR có thể dùng cross-device gather để tăng số negatives, nhưng phải xử lý gradient synchronization và ghi global batch size.

### 7.3. False negatives

Nếu hai ảnh khác nhau nhưng cùng lớp/ngữ nghĩa, chúng vẫn có thể bị xem là negatives. Điều này có thể làm representation tách các mẫu tương tự. Trong dự án, hãy:
- Kiểm tra class collisions nếu labels được phép dùng cho phân tích sau pretraining.
- Không đưa labels vào loss của nhánh self-supervised.
- Thử batch size/temperature khác nhau.
- Cân nhắc debiased contrastive hoặc supervised contrastive như ablation riêng, không gọi chúng là cùng một objective.

## 8. Huấn luyện SimCLR

### 8.1. Training loop

~~~python
import time
import torch

def pretrain_simclr(
    model,
    loader,
    optimizer,
    device,
    epochs=100,
    temperature=0.1,
    checkpoint_path="simclr_encoder.pt",
):
    model.to(device)
    history = []

    for epoch in range(epochs):
        model.train()
        total_loss = 0.0
        total_images = 0
        start_time = time.perf_counter()

        for view1, view2 in loader:
            view1 = view1.to(device, non_blocking=True)
            view2 = view2.to(device, non_blocking=True)

            optimizer.zero_grad(set_to_none=True)

            _, z1 = model(view1)
            _, z2 = model(view2)
            loss = nt_xent_loss(z1, z2, temperature)

            loss.backward()
            optimizer.step()

            batch_size = view1.size(0)
            total_loss += loss.item() * batch_size
            total_images += batch_size

        elapsed = time.perf_counter() - start_time
        epoch_loss = total_loss / max(total_images, 1)

        history.append({
            "epoch": epoch + 1,
            "loss": epoch_loss,
            "wall_clock_seconds": elapsed,
        })

        print(
            f"Epoch {epoch + 1:03d} | "
            f"loss={epoch_loss:.4f} | "
            f"seconds={elapsed:.1f}"
        )

        torch.save(
            {
                "encoder_state_dict": model.encoder.state_dict(),
                "projector_state_dict": model.projector.state_dict(),
                "optimizer_state_dict": optimizer.state_dict(),
                "epoch": epoch + 1,
                "history": history,
                "config": {
                    "encoder": "resnet18",
                    "projection_dim": model.projector.layers[-1].out_features,
                    "temperature": temperature,
                    "epochs": epochs,
                    "batch_size": loader.batch_size,
                },
                "torch_rng_state": torch.get_rng_state(),
                "cuda_rng_state": (
                    torch.cuda.get_rng_state_all()
                    if torch.cuda.is_available()
                    else None
                ),
            },
            checkpoint_path,
        )

    return history
~~~

Đây là loop minh họa lưu checkpoint cuối mỗi epoch. Thực nghiệm dài nên lưu optimizer state, scheduler, RNG states và config để resume chính xác hơn. Checkpoint production nên lưu best/last rõ ràng; self-supervised loss không nhất thiết phản ánh downstream quality, vì vậy không chọn epoch bằng test labels. Có thể chọn theo validation proxy được định nghĩa trước hoặc báo các checkpoints theo training schedule.

### 8.2. Khởi tạo và chạy pretraining

~~~python
seed_everything(42)

simclr_model = SimCLRModel(projection_dim=128).to(device)
optimizer = torch.optim.AdamW(
    simclr_model.parameters(),
    lr=3e-4,
    weight_decay=1e-4,
)

pretrain_history = pretrain_simclr(
    simclr_model,
    pretrain_loader,
    optimizer,
    device,
    epochs=100,
    temperature=0.1,
    checkpoint_path="simclr_encoder.pt",
)
~~~

Các hyperparameters là điểm bắt đầu. SimCLR thường nhạy với batch size, augmentation, optimizer, temperature và learning-rate schedule. Ghi rõ effective global batch size, số images/views đã thấy và tổng accelerator-hours.

### 8.3. Kiểm tra pretraining

Theo dõi:
- Contrastive loss theo epoch.
- Throughput images/second.
- GPU utilization và peak memory.
- Positive similarity và negative similarity distributions.
- Embedding norm và feature variance.
- Collapse indicators.
- Số images đã được xử lý.

Loss giảm không đủ chứng minh representation tốt. Downstream probe/fine-tuning mới là đánh giá chính cho dự án này.

## 9. Nạp encoder đã học

~~~python
def load_ssl_encoder(checkpoint_path, device):
    encoder = ResNet18Encoder()
    checkpoint = torch.load(
        checkpoint_path,
        map_location=device,
        weights_only=True,
    )
    encoder.load_state_dict(checkpoint["encoder_state_dict"])
    return encoder.to(device)
~~~

Dùng state_dict và checkpoint từ nguồn tin cậy. Ghi model architecture, checkpoint hash/version và preprocessing. Projection head không cần cho downstream classification trừ khi có thí nghiệm riêng.

## 10. Tạo label subsets theo ngân sách nhãn

### 10.1. Các label fractions

Thử các tỷ lệ:
- 1%.
- 5%.
- 10%.
- 25%.
- 100%.

Giữ validation và test cố định. Mỗi fraction được lấy từ train split bằng stratified sampling. Nếu dữ liệu có groups, subset phải được tạo group-aware để tránh một entity đóng góp quá nhiều ảnh.

Trong protocol này, SSL pretraining được đọc toàn bộ ảnh của train partition dưới dạng không nhãn ở mọi label fraction; fraction chỉ giới hạn số nhãn downstream được dùng cho probe/fine-tuning. Scratch baseline chỉ được train trên ảnh có nhãn trong subset. Đây là cách đo lợi ích của unlabeled data khi ngân sách nhãn thay đổi; hãy báo cả số ảnh không nhãn và số nhãn để người đọc hiểu hai nguồn dữ liệu.

### 10.2. Hàm tạo subset

~~~python
import numpy as np
from sklearn.model_selection import train_test_split

def make_label_subset_indices(targets, fraction, seed=42):
    targets = np.asarray(targets)
    all_indices = np.arange(len(targets))

    if fraction >= 1.0:
        return all_indices

    n_selected = max(
        len(np.unique(targets)),
        int(round(len(targets) * fraction)),
    )

    selected, _ = train_test_split(
        all_indices,
        train_size=n_selected,
        stratify=targets,
        random_state=seed,
    )
    return np.sort(selected)
~~~

train_test_split yêu cầu mỗi lớp có đủ mẫu cho stratification và cả subset lẫn phần còn lại. Với lớp rất hiếm hoặc fraction quá nhỏ, hàm có thể báo lỗi; hãy tăng minimum labeled examples per class, chọn fraction lớn hơn hoặc dùng group-aware sampler. Không âm thầm chuyển sang random sampling không phân tầng.

Hàm trên là ví dụ cho các ảnh độc lập. Nếu nhiều ảnh thuộc cùng một subject/product/session, không dùng sample-level stratification này; hãy chia groups trước, rồi lấy labeled groups theo lớp hoặc dùng group-stratified sampler để tránh một entity xuất hiện quá nhiều trong label subset.

### 10.3. Dùng cùng indices cho mọi phương pháp

~~~python
from torch.utils.data import Subset

label_fractions = [0.01, 0.05, 0.10, 0.25, 1.0]

label_subsets = {}
for fraction in label_fractions:
    indices = make_label_subset_indices(
        train_eval_dataset.targets,
        fraction=fraction,
        seed=42,
    )
    label_subsets[fraction] = {
        "indices": indices,
        "eval": Subset(train_eval_dataset, indices),
        "aug": Subset(train_aug_dataset, indices),
    }
~~~

Cùng indices được dùng cho SSL linear probe, SSL fine-tuning và scratch baseline tại cùng fraction. Nhờ đó, khác biệt không đến từ việc mỗi model được chọn một tập nhãn dễ/khó khác nhau.

## 11. Trích xuất features cho linear probe

### 11.1. Feature extraction

~~~python
import torch

@torch.inference_mode()
def extract_features(encoder, loader, device):
    encoder.eval()
    features_all = []
    labels_all = []

    for images, labels in loader:
        images = images.to(device, non_blocking=True)
        features = encoder(images)

        features_all.append(features.cpu())
        labels_all.append(labels.cpu())

    return torch.cat(features_all), torch.cat(labels_all)
~~~

Dùng evaluation transform và shuffle=False cho train subset, validation và test. Không cập nhật encoder weights. Nếu dataset quá lớn, lưu embeddings ra file theo sample ID thay vì giữ toàn bộ trong RAM.

### 11.2. Feature loaders

Với mỗi label fraction, tạo một loader không shuffle từ đúng subset indices để trích xuất training embeddings. Validation/test loaders luôn giữ nguyên và dùng evaluation transform. Chỉ dùng validation features để chọn probe hyperparameters; test features chỉ dùng sau khi model đã được chốt.

### 11.3. Tạo feature bank cố định

Vì encoder frozen không thay đổi trong linear probing, có thể trích xuất validation/test features một lần:

~~~python
ssl_encoder = load_ssl_encoder("simclr_encoder.pt", device)

feature_val_loader = make_loader(
    val_dataset, batch_size=128, shuffle=False,
)
feature_test_loader = make_loader(
    test_dataset, batch_size=128, shuffle=False,
)

val_features, val_labels = extract_features(
    ssl_encoder, feature_val_loader, device,
)
test_features, test_labels = extract_features(
    ssl_encoder, feature_test_loader, device,
)
~~~

### 11.4. Linear probe cho từng label fraction

~~~python
linear_probe_results = []

for fraction, subset_info in label_subsets.items():
    train_feature_loader = make_loader(
        subset_info["eval"],
        batch_size=128,
        shuffle=False,
    )
    train_features, train_labels = extract_features(
        ssl_encoder, train_feature_loader, device,
    )

    probe, best_val_f1 = fit_linear_probe(
        train_features,
        train_labels,
        val_features,
        val_labels,
        num_classes,
        device,
    )
    test_metrics = evaluate_linear_probe(
        probe,
        test_features,
        test_labels,
        device,
        class_names,
    )

    linear_probe_results.append({
        "label_fraction": fraction,
        "best_validation_macro_f1": best_val_f1,
        "test": test_metrics,
    })
~~~

Đây là protocol frozen linear probe: chỉ tập nhãn subset được dùng để train head. Validation dùng chọn epoch; test chỉ dùng để báo cáo sau khi chọn xong.

Để chạy tuần tự trong notebook/script, khai báo các hàm fit/evaluate ở Mục 12 trước khi thực thi cell vòng lặp này.

## 12. Huấn luyện linear probe

### 12.1. Linear classifier

~~~python
import copy
import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
from sklearn.metrics import f1_score

def fit_linear_probe(
    train_features,
    train_labels,
    val_features,
    val_labels,
    num_classes,
    device,
    epochs=100,
    learning_rate=1e-2,
):
    head = nn.Linear(
        train_features.shape[1],
        num_classes,
    ).to(device)

    optimizer = torch.optim.AdamW(
        head.parameters(),
        lr=learning_rate,
        weight_decay=1e-4,
    )
    criterion = nn.CrossEntropyLoss()

    train_ds = TensorDataset(train_features, train_labels)
    train_loader = DataLoader(
        train_ds,
        batch_size=256,
        shuffle=True,
    )

    best_f1 = -1.0
    best_state = None

    for epoch in range(epochs):
        head.train()
        for features, labels in train_loader:
            features = features.to(device)
            labels = labels.to(device)

            optimizer.zero_grad(set_to_none=True)
            logits = head(features)
            loss = criterion(logits, labels)
            loss.backward()
            optimizer.step()

        head.eval()
        with torch.no_grad():
            val_logits = head(val_features.to(device))
            val_predictions = val_logits.argmax(dim=1).cpu().numpy()

        current_f1 = f1_score(
            val_labels.numpy(),
            val_predictions,
            average="macro",
            zero_division=0,
        )

        if current_f1 > best_f1:
            best_f1 = current_f1
            best_state = copy.deepcopy(head.state_dict())

    head.load_state_dict(best_state)
    return head, best_f1
~~~

Encoder được đóng băng vì features đã trích xuất trước training head. Linear probe trả lời liệu embedding có phân tách target labels bằng một decision boundary tuyến tính hay không; nó không đo toàn bộ khả năng fine-tuning.

### 12.2. Đánh giá linear probe trên test

~~~python
from sklearn.metrics import accuracy_score, classification_report

@torch.inference_mode()
def evaluate_linear_probe(head, test_features, test_labels, device, class_names):
    head.eval()
    logits = head(test_features.to(device))
    predictions = logits.argmax(dim=1).cpu().numpy()
    labels = test_labels.numpy()

    return {
        "accuracy": accuracy_score(labels, predictions),
        "macro_f1": f1_score(
            labels,
            predictions,
            average="macro",
            zero_division=0,
        ),
        "report": classification_report(
            labels,
            predictions,
            labels=list(range(len(class_names))),
            target_names=class_names,
            zero_division=0,
        ),
    }
~~~

Không chọn epoch hoặc learning rate dựa trên test result. Với nhiều fractions và seeds, ghi lại validation selection cho từng run rồi chỉ test các checkpoints đã chốt.

## 13. kNN evaluation trên embedding

kNN kiểm tra cấu trúc local neighborhoods mà không huấn luyện neural head:

~~~python
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import accuracy_score, f1_score

def evaluate_knn(
    train_features,
    train_labels,
    eval_features,
    eval_labels,
    k=20,
):
    classifier = KNeighborsClassifier(
        n_neighbors=k,
        metric="cosine",
        weights="distance",
    )
    classifier.fit(train_features.numpy(), train_labels.numpy())
    predictions = classifier.predict(eval_features.numpy())

    return {
        "accuracy": accuracy_score(eval_labels.numpy(), predictions),
        "macro_f1": f1_score(
            eval_labels.numpy(),
            predictions,
            average="macro",
            zero_division=0,
        ),
    }
~~~

Chọn k và các tùy chọn similarity trên validation, không trên test. Với dữ liệu lớn, exact kNN có thể tốn RAM/thời gian; có thể dùng approximate nearest-neighbor index nhưng phải ghi rõ implementation và recall của index.

Ví dụ chọn k trên validation rồi đánh giá test:

~~~python
knn_fraction = 0.10
knn_subset = label_subsets[knn_fraction]
knn_train_loader = make_loader(
    knn_subset["eval"], batch_size=128, shuffle=False,
)
knn_train_features, knn_train_labels = extract_features(
    ssl_encoder, knn_train_loader, device,
)

k_candidates = [5, 10, 20, 50]
knn_validation = {
    k: evaluate_knn(
        knn_train_features, knn_train_labels,
        val_features, val_labels, k=k,
    )["macro_f1"]
    for k in k_candidates
}
best_k = max(knn_validation, key=knn_validation.get)

knn_test_metrics = evaluate_knn(
    knn_train_features, knn_train_labels,
    test_features, test_labels, k=best_k,
)
print("Selected k:", best_k)
print("kNN test:", knn_test_metrics)
~~~

Đoạn chọn k minh họa cho một label fraction; lặp lại theo từng fraction nếu mục tiêu là so sánh kNN ở mọi ngân sách nhãn. Bảo đảm k không lớn hơn số training embeddings.

## 14. Fine-tuning encoder với label subset

### 14.1. Downstream classifier

~~~python
import torch.nn as nn

class ImageClassifier(nn.Module):
    def __init__(self, encoder, num_classes):
        super().__init__()
        self.encoder = encoder
        self.head = nn.Linear(encoder.feature_dim, num_classes)

    def forward(self, images):
        features = self.encoder(images)
        return self.head(features)
~~~

### 14.2. Khởi tạo từ SSL checkpoint

~~~python
def build_ssl_classifier(checkpoint_path, num_classes, device):
    encoder = load_ssl_encoder(checkpoint_path, device)
    return ImageClassifier(encoder, num_classes).to(device)

ssl_classifier = build_ssl_classifier(
    "simclr_encoder.pt",
    num_classes,
    device,
)

optimizer = torch.optim.AdamW(
    [
        {"params": ssl_classifier.encoder.parameters(), "lr": 1e-4},
        {"params": ssl_classifier.head.parameters(), "lr": 1e-3},
    ],
    weight_decay=1e-4,
)
~~~

Learning rate nhỏ hơn cho encoder pretrained giúp tránh phá hủy representation quá nhanh. Cần tune LR và schedule bằng validation budget giống nhau giữa các fractions.

### 14.3. Baseline ResNet18 từ random initialization

~~~python
from torchvision.models import resnet18

def build_scratch_classifier(num_classes):
    backbone = resnet18(weights=None)
    encoder = ResNet18Encoder(backbone=backbone)
    return ImageClassifier(encoder, num_classes).to(device)
~~~

Scratch baseline dùng cùng kiến trúc ResNet18 nhưng không có SSL pretraining. Tại mỗi label fraction, train scratch model trên đúng subset labels đã chọn. Đây là baseline cần thiết để đo lợi ích của unlabeled pretraining.

### 14.4. Training loop cho downstream classifier

~~~python
import copy
import torch
import torch.nn as nn
from sklearn.metrics import accuracy_score, f1_score

def train_classifier_epoch(model, loader, optimizer, device):
    model.train()
    criterion = nn.CrossEntropyLoss()
    total_loss = 0.0
    total_count = 0

    for images, labels in loader:
        images = images.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        loss = criterion(logits, labels)
        loss.backward()
        optimizer.step()

        count = labels.size(0)
        total_loss += loss.item() * count
        total_count += count

    return total_loss / max(total_count, 1)

@torch.inference_mode()
def evaluate_classifier(model, loader, device):
    model.eval()
    all_labels = []
    all_predictions = []

    for images, labels in loader:
        logits = model(images.to(device, non_blocking=True))
        predictions = logits.argmax(dim=1).cpu().tolist()
        all_predictions.extend(predictions)
        all_labels.extend(labels.tolist())

    return {
        "accuracy": accuracy_score(all_labels, all_predictions),
        "macro_f1": f1_score(
            all_labels,
            all_predictions,
            average="macro",
            zero_division=0,
        ),
    }

@torch.inference_mode()
def collect_classifier_predictions(model, loader, device):
    model.eval()
    labels_all = []
    predictions_all = []

    for images, labels in loader:
        logits = model(images.to(device, non_blocking=True))
        predictions_all.extend(logits.argmax(dim=1).cpu().tolist())
        labels_all.extend(labels.tolist())

    return np.asarray(labels_all), np.asarray(predictions_all)

def fit_classifier(
    model,
    train_loader,
    val_loader,
    optimizer,
    device,
    epochs=30,
):
    best_f1 = -1.0
    best_state = None
    history = []

    for epoch in range(epochs):
        train_loss = train_classifier_epoch(
            model, train_loader, optimizer, device
        )
        val_metrics = evaluate_classifier(model, val_loader, device)

        history.append({
            "epoch": epoch + 1,
            "train_loss": train_loss,
            "val_accuracy": val_metrics["accuracy"],
            "val_macro_f1": val_metrics["macro_f1"],
        })

        if val_metrics["macro_f1"] > best_f1:
            best_f1 = val_metrics["macro_f1"]
            best_state = copy.deepcopy(model.state_dict())

    if best_state is None:
        raise RuntimeError("No validation checkpoint was selected")

    model.load_state_dict(best_state)
    return model, history, best_f1
~~~

### 14.5. Chạy từng label budget

~~~python
results = []

for fraction, subset_info in label_subsets.items():
    seed = 42
    seed_everything(seed)

    ssl_model = build_ssl_classifier(
        "simclr_encoder.pt",
        num_classes,
        device,
    )
    ssl_optimizer = torch.optim.AdamW(
        [
            {"params": ssl_model.encoder.parameters(), "lr": 1e-4},
            {"params": ssl_model.head.parameters(), "lr": 1e-3},
        ],
        weight_decay=1e-4,
    )

    ssl_train_loader_fraction = make_loader(
        subset_info["aug"],
        batch_size=32,
        shuffle=True,
        seed=seed,
    )

    ssl_model, ssl_history, ssl_best = fit_classifier(
        ssl_model,
        ssl_train_loader_fraction,
        val_loader,
        ssl_optimizer,
        device,
        epochs=30,
    )
    ssl_test_metrics = evaluate_classifier(ssl_model, test_loader, device)
    torch.save(
        {
            "model_state_dict": ssl_model.state_dict(),
            "label_fraction": fraction,
            "seed": seed,
            "best_validation_macro_f1": ssl_best,
            "test_metrics": ssl_test_metrics,
        },
        f"ssl_finetune_{fraction:.2f}_seed_{seed}.pt",
    )

    seed_everything(seed)
    scratch_model = build_scratch_classifier(num_classes)
    scratch_optimizer = torch.optim.AdamW(
        scratch_model.parameters(),
        lr=3e-4,
        weight_decay=1e-4,
    )

    scratch_train_loader_fraction = make_loader(
        subset_info["aug"],
        batch_size=32,
        shuffle=True,
        seed=seed,
    )

    scratch_model, scratch_history, scratch_best = fit_classifier(
        scratch_model,
        scratch_train_loader_fraction,
        val_loader,
        scratch_optimizer,
        device,
        epochs=30,
    )
    scratch_test_metrics = evaluate_classifier(scratch_model, test_loader, device)
    torch.save(
        {
            "model_state_dict": scratch_model.state_dict(),
            "label_fraction": fraction,
            "seed": seed,
            "best_validation_macro_f1": scratch_best,
            "test_metrics": scratch_test_metrics,
        },
        f"scratch_{fraction:.2f}_seed_{seed}.pt",
    )

    results.append({
        "label_fraction": fraction,
        "ssl_val_macro_f1": ssl_best,
        "scratch_val_macro_f1": scratch_best,
        "ssl_test": ssl_test_metrics,
        "scratch_test": scratch_test_metrics,
        "ssl_history": ssl_history,
        "scratch_history": scratch_history,
    })
~~~

Đoạn code là khung cho một seed và validation metrics. Trong thí nghiệm cuối, chạy nhiều seeds, lưu checkpoints riêng cho từng fraction/method/seed, rồi đánh giá test sau khi đã chốt protocol. Không dùng cùng một mutable model/optimizer giữa các fractions.

Test metrics ở ví dụ trên chỉ dùng để báo cáo sau khi checkpoint đã được chọn bằng validation. Nếu còn điều chỉnh augmentation, learning rate, epochs hoặc model theo các test metrics này, test set sẽ không còn là holdout độc lập.

Sau khi chốt checkpoint cho mỗi phương pháp/fraction, lấy per-class report và confusion matrix:

~~~python
from sklearn.metrics import classification_report, confusion_matrix

test_labels, test_predictions = collect_classifier_predictions(
    ssl_model, test_loader, device,
)
print(classification_report(
    test_labels,
    test_predictions,
    labels=list(range(num_classes)),
    target_names=class_names,
    zero_division=0,
))
print(confusion_matrix(
    test_labels,
    test_predictions,
    labels=list(range(num_classes)),
))
~~~

Lặp lại cho scratch model và lưu cùng class order. Chỉ dùng các báo cáo test để mô tả kết quả cuối, không quay lại chọn hyperparameters.

## 15. Tạo bảng learning curve

Báo kết quả riêng cho:
- SSL linear probe.
- SSL kNN.
- SSL fine-tuning.
- ResNet18 scratch supervised.

| Label fraction | SSL kNN | SSL linear probe | SSL fine-tune | Scratch supervised |
|---|---:|---:|---:|---:|
| 1% | Đo | Đo | Đo | Đo |
| 5% | Đo | Đo | Đo | Đo |
| 10% | Đo | Đo | Đo | Đo |
| 25% | Đo | Đo | Đo | Đo |
| 100% | Đo | Đo | Đo | Đo |

Vẽ macro-F1 theo label fraction trên trục x dạng log nếu cần. Dùng cùng validation/test splits; báo mean và standard deviation qua seeds. Không điền số minh họa như thể là kết quả đã đo.

## 16. Phân tích embedding và lỗi

### 16.1. Kiểm tra embedding

Có thể dùng:
- kNN accuracy/macro-F1.
- Linear probe.
- Cosine similarity distributions.
- PCA/UMAP visualization.
- Within-class và between-class distances.
- Feature norm/variance.

PCA/UMAP là công cụ trực quan, không phải bằng chứng độc lập về chất lượng representation. Không kết luận cluster tốt chỉ từ hình 2D.

### 16.2. Error analysis

Phân tích:
- Lớp có recall thấp.
- False positive/false negative.
- Nhóm ảnh mờ, thiếu sáng, crop khó.
- Domain/source khác nhau.
- Entity hoặc camera có lỗi tập trung.
- Các mẫu mà SSL fine-tune và scratch dự đoán khác nhau.

Dùng sample IDs phù hợp chính sách dữ liệu; không chia sẻ ảnh riêng tư hoặc metadata nhận dạng khi chưa được phép.

### 16.3. False negatives trong contrastive training

Nếu có labels dành cho phân tích sau training, kiểm tra tỷ lệ negative pairs cùng lớp hoặc cùng semantic group. Không dùng thông tin này để sửa loss trong baseline SimCLR; nếu thử supervised contrastive hoặc debiased contrastive, đặt thành ablation có nhãn riêng.

## 17. Ablation studies

| Ablation | Thay đổi | Câu hỏi |
|---|---|---|
| Augmentation strength | Crop/color jitter mạnh và nhẹ | Invariance nào hữu ích? |
| Temperature | 0.05, 0.1, 0.2 | Loss nhạy temperature ra sao? |
| Projection dimension | 64, 128, 256 | Kích thước projection ảnh hưởng thế nào? |
| Batch size | 64, 128, 256 | Số negatives ảnh hưởng representation? |
| Pretraining duration | 25, 50, 100 epochs | Lợi ích tăng theo thời gian? |
| Linear vs fine-tune | Frozen encoder so với cập nhật encoder | Representation sẵn có hay adaptation? |
| Label fraction | 1–100% | Label efficiency |
| Random init vs SSL | Cùng backbone | Pretraining tạo cải thiện bao nhiêu? |

Thay từng yếu tố một khi muốn diễn giải nguyên nhân. Ghi tổng trials và compute cost; không chỉ báo ablation có kết quả tốt nhất.

## 18. Compute budget và hiệu quả

### 18.1. Chi phí cần báo

Tách:
- SSL pretraining accelerator-hours.
- Downstream linear probe cost.
- Fine-tuning cost theo fraction.
- Scratch baseline training cost.
- Hyperparameter search.
- Evaluation và feature extraction.
- Failed runs/retries.
- Inference latency và memory nếu cần.

Pretraining cost là upfront cost. Nếu encoder được reuse cho nhiều downstream tasks, báo marginal cost cho mỗi task và giả định amortization. Không bỏ pretraining cost khi kết luận SSL rẻ hơn.

### 18.2. Các metric tài nguyên

| Metric | Ý nghĩa |
|---|---|
| Wall-clock | Thời gian thực tế |
| GPU-hours | Tổng tài nguyên GPU đã dùng |
| Images/second | Throughput pretraining |
| Peak memory | Giới hạn batch/model |
| Linear probe time | Chi phí đánh giá representation |
| Fine-tuning GPU-hours | Chi phí thích nghi target |
| p50/p95 latency | Hiệu năng inference |
| Model size | Kích thước artifact |

So sánh hai protocol:
- **Label budget:** cùng số nhãn, đo chất lượng đạt được.
- **Compute budget:** cùng ngân sách tài nguyên, đo chất lượng đạt được.

Một SSL model có thể thắng rõ khi chỉ tính downstream fine-tuning nhưng không còn lợi thế khi tính cả pretraining; hai kết luận cần được báo riêng.

## 19. Reproducibility và checkpoint

Mỗi run cần lưu:
- Dataset version và split manifest.
- Label fraction và exact subset indices.
- Augmentation config.
- Encoder/projection dimensions.
- Temperature, batch size và epochs.
- Optimizer/LR/scheduler.
- Seed và DataLoader settings.
- Git revision và package versions.
- GPU model/count, wall-clock và GPU-hours.
- Checkpoint ID và metrics.

Checkpoint pretraining nên chứa encoder, projector, optimizer, epoch và config; downstream checkpoint nên chứa encoder/head, optimizer state, label fraction, subset seed và best validation metric. Không đưa raw private images hoặc identifiers vào artifacts công khai.

## 20. Tiêu chí kết luận

Một kết luận thuyết phục cần trả lời:
1. SSL có vượt random initialization trên cùng label budget không?
2. Lợi ích xuất hiện ở linear probe, fine-tuning hay cả hai?
3. Lợi ích có ổn định qua seeds và classes không?
4. Label fraction nào tạo khác biệt rõ nhất?
5. Pretraining cost có hợp lý khi xét reuse và compute budget không?
6. Có leakage, contamination hoặc false-negative effects nào chưa được xử lý?
7. Encoder có phù hợp target domain và triển khai không?

Không mặc định SSL luôn tốt hơn supervised learning. Kết quả phụ thuộc lượng dữ liệu không nhãn, augmentation, objective, target labels, domain match và ngân sách tính toán.

## 21. Sản phẩm bàn giao

1. Data manifest và split manifest.
2. Báo cáo data quality, class balance và deduplication.
3. Code tạo hai views và dataset không nhãn.
4. SimCLR encoder/projection head và NT-Xent loss.
5. Pretraining config, log và checkpoint.
6. Label subsets với exact indices.
7. kNN và linear-probe evaluation.
8. Fine-tuning và scratch baseline runs.
9. Learning curves theo label fraction.
10. Metrics, confusion matrix và error analysis.
11. Compute/latency/memory report.
12. README mô tả environment và lệnh tái lập.

## 22. Khung báo cáo

- **Mục tiêu:** RQ1–RQ6 và downstream task.
- **Dữ liệu:** nguồn, classes, entities, splits, unlabeled pool, rights.
- **Pretraining:** SimCLR, ResNet18, augmentations, batch, temperature, epochs.
- **Label protocol:** fractions, subset seeds, stratification/grouping.
- **Evaluation:** kNN, linear probe, fine-tuning, scratch baseline.
- **Kết quả:** macro-F1, accuracy, per-class metrics, learning curves, uncertainty.
- **Compute:** pretraining, tuning, downstream, total campaign.
- **Phân tích:** false negatives, domain shift, error examples.
- **Giới hạn:** data scale, augmentation assumptions, compute và contamination.
- **Kết luận:** mức label saving, representation quality và trade-off.

## 23. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Đưa labels vào pretraining loss | Không còn là baseline self-supervised thuần | Dataset pretraining chỉ trả views |
| Dùng validation/test images trong inductive pretraining | Leakage/transductive contamination | Chỉ dùng train partition |
| Hai views giống hệt nhau | Contrastive task quá dễ/thiếu tín hiệu | Dùng stochastic independent transforms |
| Augmentation phá nhãn | Positive pairs không còn cùng semantics | Review transform theo domain |
| Batch size bằng 1 | Không có negatives trong NT-Xent | Batch ít nhất 2 |
| Không mask diagonal similarity | Model có thể chọn chính nó làm positive | Mask self-similarity |
| Positive index sai | Loss học cặp không đúng | Kiểm tra mapping hai views |
| Quên normalize embeddings | Similarity bị chi phối bởi norm | L2 normalize trước dot product |
| Đánh giá projection head thay encoder mà không ghi | Kết luận sai về representation | Nêu rõ feature layer |
| Label subsets khác nhau giữa methods | So sánh không công bằng | Dùng chung indices |
| Chỉ chạy một seed | Không thấy variance | Nhiều seeds |
| Chỉ báo downstream cost | Bỏ qua pretraining compute | Báo upfront và marginal cost |
| Fit chọn hyperparameters bằng test | Test leakage | Dùng validation |
| Random split theo ảnh có cùng entity | Test score lạc quan | Group-aware split |
| Chỉ báo accuracy | Che giấu lớp hiếm | Macro-F1/per-class recall |

## 24. Bài tập tự luyện

**Bài 1 — Two views.** Vì sao SimCLR cần hai views độc lập của cùng ảnh? Nếu dùng cùng một transform deterministic cho cả hai views, điều gì có thể xảy ra?

**Bài 2 — NT-Xent.** Với batch B ảnh gốc, có bao nhiêu views? Mỗi anchor có bao nhiêu positive và bao nhiêu negatives trong loss đơn-process ở trên?

**Bài 3 — Augmentation.** Dataset phân loại loài chim có màu lông quan trọng. Hãy phân tích rủi ro của ColorJitter mạnh và đề xuất ablation.

**Bài 4 — Label budget.** Thiết kế subsets 1%, 5%, 10%, 25%, 100% sao cho so sánh SSL và scratch công bằng. Vì sao phải dùng chung indices?

**Bài 5 — Probe vs fine-tune.** SSL linear probe thấp nhưng fine-tuning cao. Nêu hai giả thuyết giải thích kết quả và các kiểm tra cần làm.

**Bài 6 — False negatives.** Hai ảnh khác nhau cùng một semantic class bị xem là negatives. Điều này ảnh hưởng embedding thế nào? Làm sao đánh giá mà không đưa labels vào baseline SSL loss?

**Bài 7 — Compute accounting.** SSL pretraining dùng 120 GPU-hours; linear probe dùng 0,5 GPU-hour; fine-tuning dùng 4 GPU-hours. Scratch baseline dùng 20 GPU-hours. Hãy báo upfront cost, marginal cost và total campaign cost.

**Bài 8 — Đọc kết quả.** SSL đạt macro-F1 cao hơn scratch ở 1% và 5% labels, nhưng hai phương pháp gần bằng nhau ở 100%. Hãy giải thích điều này và đề xuất cách trình bày learning curve, uncertainty và compute.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Hai views tạo positive pair buộc encoder giữ thông tin ổn định qua augmentation. Nếu transform deterministic và input giống nhau, hai views có thể gần như trùng hệt, làm nhiệm vụ dễ và giảm tín hiệu học invariance.
2. Có 2B views. Mỗi anchor có 1 positive và 2B-2 negatives trong formulation dùng các views còn lại cùng batch.
3. ColorJitter mạnh có thể thay đổi màu lông vốn là feature phân biệt loài. So sánh không jitter, jitter nhẹ và jitter mạnh; giữ các yếu tố khác cố định và đánh giá per-class recall.
4. Lấy subset stratified/group-aware từ train, giữ val/test cố định và dùng exact indices cho mọi method. Như vậy khác biệt không do subsets dễ/khó khác nhau.
5. Biểu diễn có thể cần adaptation phi tuyến; hoặc linear head/tuning chưa tối ưu. Kiểm tra LR, feature layer, normalization, seeds, head capacity và validation budget.
6. Contrastive loss đẩy hai mẫu cùng ngữ nghĩa ra xa, làm neighborhood structure kém phù hợp. Sau pretraining, dùng labels chỉ để phân tích false-negative rate và per-class retrieval; nếu thay loss bằng supervised contrastive, ghi thành nhánh có giám sát riêng.
7. Upfront pretraining 120 GPU-hours; marginal probe + fine-tune cho task là 4,5 GPU-hours; nếu chỉ tính một task, SSL total là 124,5 GPU-hours chưa kể tuning/evaluation khác. Scratch total là 20 GPU-hours. Nếu reuse encoder, báo upfront riêng và marginal cost theo từng task.
8. SSL có lợi khi nhãn ít vì tận dụng unlabeled train images để học features; khi đủ labels, scratch có thể bắt kịp. Vẽ macro-F1 theo label fraction, báo mean/std qua seeds và tách pretraining cost khỏi downstream cost.

</details>

## Ghi nhớ khi áp dụng

- Self-supervised pretraining tạo tín hiệu từ dữ liệu; labels chỉ được dùng trong downstream evaluation của baseline SimCLR.
- Dùng hai views độc lập nhưng vẫn bảo toàn semantics của ảnh.
- NT-Xent cần positive mapping đúng, mask self-similarity và L2-normalized embeddings.
- Chỉ dùng train partition cho inductive pretraining; validation/test không đi vào unlabeled pool.
- Tạo label subsets stratified/group-aware và dùng cùng indices cho mọi phương pháp.
- Linear probe đo separability có sẵn; kNN đo local neighborhoods; fine-tuning đo adaptation.
- So sánh với scratch baseline cùng backbone và cùng label budget.
- Báo learning curves, macro-F1, per-class recall và uncertainty qua seeds.
- Tính cả pretraining, tuning, downstream và failed-run compute.
- Lưu data lineage, subset indices, augmentation config, checkpoints và environment để tái lập.
