# Phân loại ảnh bằng CNN, backbone tiền huấn luyện và Vision Transformer

Dự án này xây dựng và so sánh ba hướng tiếp cận cho bài toán phân loại ảnh nhiều lớp: một CNN nhỏ huấn luyện từ đầu, một CNN dùng backbone tiền huấn luyện và một Vision Transformer (ViT) tiền huấn luyện. Cả ba được đánh giá trên cùng tập dữ liệu đích để trả lời ba câu hỏi: kiến trúc nào học được đặc trưng hữu ích, pretrained representations giúp ích bao nhiêu khi dữ liệu gán nhãn hạn chế, và mức cải thiện có xứng đáng với chi phí tính toán hay không?

Ba nhánh thí nghiệm có vai trò khác nhau. CNN từ đầu là baseline cho khả năng học trực tiếp từ dữ liệu đích. ResNet18 pretrained đại diện cho transfer learning bằng convolutional features. ViT-B/16 pretrained cho phép so sánh một kiến trúc attention-based có khả năng mô hình hóa quan hệ giữa các patches. Để diễn giải kết quả đúng, cần ghi rõ nguồn pretraining, số lượng dữ liệu, input resolution, cách fine-tune và ngân sách tuning.

Dự án dùng PyTorch và torchvision, với cấu trúc thư mục ảnh theo lớp. Người học sẽ kiểm tra dữ liệu, tạo split không rò rỉ, xây dựng dataloaders, huấn luyện ba mô hình, đánh giá bằng nhiều metric, phân tích lỗi và viết báo cáo thực nghiệm. Có thể thay bộ dữ liệu minh họa bằng ảnh sản phẩm, thực vật, động vật, linh kiện hoặc loại ảnh khác, miễn là quyền sử dụng và cách chia dữ liệu phù hợp.

Bài học thuộc chương **Dự án thực hành** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu dự án

Sau khi hoàn thành, người học có thể:

1. Xây dựng pipeline phân loại ảnh nhiều lớp bằng PyTorch.
2. Kiểm tra chất lượng dữ liệu, phân bố lớp, ảnh trùng và nhãn sai.
3. Chia train/validation/test theo đơn vị độc lập phù hợp để tránh leakage.
4. Xây dựng CNN nhỏ và huấn luyện từ random initialization.
5. Dùng ResNet18 pretrained làm feature extractor rồi fine-tune.
6. Dùng Vision Transformer pretrained và thay classification head cho số lớp đích.
7. So sánh frozen linear head với fine-tuning.
8. Đánh giá bằng accuracy, macro-F1, per-class recall và confusion matrix.
9. Phân tích các trường hợp dự đoán sai và độ tin cậy của mô hình.
10. So sánh label efficiency, compute cost và khả năng tổng quát hóa.
11. Lưu checkpoint, cấu hình và thông tin môi trường để tái lập.
12. Viết báo cáo có bằng chứng, giới hạn và đề xuất cải tiến.

## 1. Đề bài và câu hỏi nghiên cứu

### 1.1. Bài toán

Cho tập ảnh thuộc K lớp. Xây dựng bộ phân loại nhận ảnh đầu vào và dự đoán một trong K nhãn. Mỗi ảnh có một nhãn chính; nếu bài toán thực tế có nhiều nhãn đồng thời, cần chuyển sang multi-label classification và thay loss/metric tương ứng.

Đầu vào chuẩn hóa về kích thước 224 × 224 RGB cho ba mô hình trong thí nghiệm cơ sở. Đầu ra là vector logits có K phần tử. Nhãn được mã hóa thành số nguyên từ 0 đến K-1 theo cùng một class mapping.

### 1.2. Ba mô hình cần so sánh

| Mã | Mô hình | Khởi tạo | Cách huấn luyện |
|---|---|---|---|
| A | SmallCNN | Random initialization | Train toàn bộ mạng từ đầu |
| B | ResNet18 | ImageNet pretrained | Huấn luyện head, sau đó fine-tune |
| C | ViT-B/16 | ImageNet pretrained | Huấn luyện head, sau đó fine-tune |

SmallCNN là baseline nhẹ và dễ kiểm soát. ResNet18 cho thấy lợi ích của convolutional features pretrained. ViT-B/16 dùng patch embedding và Transformer encoder; nó thường đòi hỏi nhiều tài nguyên hơn CNN nhỏ và cần được đánh giá theo ngân sách triển khai.

### 1.3. Câu hỏi nghiên cứu

- RQ1: ResNet18 pretrained và ViT pretrained có vượt SmallCNN train-from-scratch trên tập test không?
- RQ2: Khi chỉ dùng một phần nhãn train, mô hình pretrained có giữ lợi thế không?
- RQ3: Frozen feature extraction khác full fine-tuning như thế nào?
- RQ4: Mô hình nào có trade-off tốt giữa macro-F1, p95 latency, peak memory và model size?
- RQ5: Các mô hình thất bại trên cùng nhóm ảnh nào, và lỗi có liên quan đến lớp hiếm, chất lượng ảnh hoặc domain shift không?

Không cần ép mọi câu hỏi vào một thí nghiệm duy nhất. RQ1 có thể dùng đầy đủ train labels; RQ2 cần thêm label-fraction protocol; RQ4 cần benchmark thiết bị/runtime đích.

## 2. Dữ liệu và cấu trúc thư mục

### 2.1. Yêu cầu dữ liệu

Chọn bộ dữ liệu có:
- Ít nhất 3 lớp để có thể phân tích nhầm lẫn giữa lớp.
- Đủ ảnh cho train, validation và test.
- Nhãn có định nghĩa rõ ràng.
- Quyền sử dụng phù hợp.
- Ảnh đại diện cho điều kiện triển khai.
- Không có ảnh riêng tư hoặc dữ liệu nhận dạng chưa được phép xử lý.

Nếu lớp mất cân bằng, không chỉ báo accuracy; cần dùng macro-F1, per-class recall và confusion matrix.

### 2.2. Cấu trúc thư mục

Dùng cấu trúc ImageFolder:

~~~text
dataset/
  train/
    class_a/
      image_001.jpg
      image_002.jpg
    class_b/
      image_101.jpg
  val/
    class_a/
    class_b/
  test/
    class_a/
    class_b/
~~~

Tên thư mục lớp trong cả ba split phải giống nhau. ImageFolder tạo class_to_idx theo tên lớp; nếu thứ tự hoặc tập lớp không đồng nhất, nhãn số có thể bị lệch.

### 2.3. Chia dữ liệu đúng đơn vị

Không chia ngẫu nhiên từng file ảnh nếu nhiều ảnh đến từ cùng một người, vật thể, video, phiên chụp hoặc địa điểm. Khi đó, ảnh của cùng entity có thể xuất hiện trong cả train và test, khiến model ghi nhớ background hoặc identity.

Quy trình nên là:
1. Xác định group ID như subject, product ID, video ID, camera session hoặc acquisition site.
2. Deduplicate ảnh trùng và near-duplicate.
3. Chia group thành train/validation/test.
4. Sau đó mới áp dụng augmentation cho train.
5. Lưu split manifest để tái lập.

Tỷ lệ 70/15/15 hoặc 80/10/10 chỉ là điểm khởi đầu. Với dữ liệu nhỏ, phân chia phải cân bằng theo lớp và group; nếu có yếu tố thời gian hoặc site, cần giữ test phản ánh đúng tình huống generalization.

### 2.4. Kiểm tra dữ liệu

Kiểm tra:
- File ảnh đọc được.
- Kích thước, mode màu và tỷ lệ ảnh.
- Số lượng ảnh từng lớp.
- Ảnh trùng exact/near-duplicate.
- Nhãn sai hoặc mơ hồ.
- Ảnh hỏng, quá tối, mờ hoặc chứa watermark.
- Train/test có cùng nguồn ảnh hoặc crop gần giống nhau hay không.

Không xóa outliers chỉ vì model dự đoán sai; một số outliers có thể là trường hợp triển khai quan trọng.

## 3. Thiết lập môi trường

Cài đặt PyTorch và torchvision phù hợp với hệ điều hành, driver và accelerator. Ví dụ package cần có:

~~~text
torch
torchvision
numpy
scikit-learn
matplotlib
pillow
~~~

Kiểm tra phiên bản và thiết bị:

~~~python
import torch
import torchvision

print("PyTorch:", torch.__version__)
print("Torchvision:", torchvision.__version__)
print("CUDA available:", torch.cuda.is_available())

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
print("Device:", device)

if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))
~~~

Các enum weights và model APIs có thể thay đổi theo torchvision version. Pin phiên bản trong environment file và lưu thông tin đó cùng kết quả. Nếu môi trường không có mạng, tải weights qua quy trình artifact được phê duyệt rồi chỉ định checkpoint cục bộ.

### 3.1. Seed và tái lập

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

seed_everything(42)
~~~

Seed giúp kiểm soát một số nguồn randomness, nhưng không bảo đảm bitwise reproducibility trên mọi thiết bị/kernel. Ghi seed, PyTorch/CUDA/driver, GPU model và các deterministic settings đã bật.

## 4. Tiền xử lý và DataLoader

### 4.1. Image transforms

Dùng cùng input size và một chính sách augmentation hợp lý cho cả ba mô hình để so sánh có ý nghĩa. Ví dụ cơ sở dùng resize/crop, flip ngang và normalization theo ImageNet:

~~~python
from torchvision import transforms

IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)

train_transform = transforms.Compose([
    transforms.RandomResizedCrop(224, scale=(0.75, 1.0)),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.ColorJitter(
        brightness=0.15,
        contrast=0.15,
        saturation=0.10,
    ),
    transforms.ToTensor(),
    transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
])

eval_transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
])
~~~

Augmentation phải phù hợp ngữ nghĩa. Nếu hướng trái/phải có ý nghĩa, không dùng horizontal flip. Nếu màu sắc quyết định lớp, ColorJitter mạnh có thể làm biến đổi nhãn. Với ảnh y tế hoặc ảnh công nghiệp, cần chuyên gia miền kiểm tra các phép biến đổi.

ImageNet mean/std được dùng chung để giữ preprocessing nhất quán giữa ba nhánh và tương thích với các weights pretrained đang chọn. Đây là một quyết định của protocol, không phải normalization tối ưu cho mọi dataset. Nếu muốn dùng transforms chính thức riêng của từng weights enum, hãy tạo một protocol so sánh riêng và ghi rõ preprocessing đã thay đổi.

### 4.2. Tạo dataset và xác minh class mapping

~~~python
from pathlib import Path
from torchvision.datasets import ImageFolder

data_root = Path("dataset")

train_dataset = ImageFolder(
    data_root / "train",
    transform=train_transform,
)
val_dataset = ImageFolder(
    data_root / "val",
    transform=eval_transform,
)
test_dataset = ImageFolder(
    data_root / "test",
    transform=eval_transform,
)

if train_dataset.class_to_idx != val_dataset.class_to_idx:
    raise ValueError("Train/validation class mapping differs")

if train_dataset.class_to_idx != test_dataset.class_to_idx:
    raise ValueError("Train/test class mapping differs")

class_names = train_dataset.classes
num_classes = len(class_names)

print("Classes:", class_names)
print("Class mapping:", train_dataset.class_to_idx)
print("Train/val/test:", len(train_dataset), len(val_dataset), len(test_dataset))
~~~

Nếu một lớp không có ảnh ở một split, ImageFolder có thể tạo mapping khác. Hãy xác minh và sửa cấu trúc dữ liệu trước khi train; không tự gán lại nhãn số độc lập cho từng split.

### 4.3. DataLoader

~~~python
from torch.utils.data import DataLoader

def seed_worker(worker_id):
    worker_seed = torch.initial_seed() % (2 ** 32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)

def make_train_loader(dataset, seed=42, batch_size=32):
    generator = torch.Generator()
    generator.manual_seed(seed)
    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=True,
        num_workers=4,
        pin_memory=(device.type == "cuda"),
        worker_init_fn=seed_worker,
        generator=generator,
    )

train_loader = make_train_loader(train_dataset, seed=42)

val_loader = DataLoader(
    val_dataset,
    batch_size=64,
    shuffle=False,
    num_workers=4,
    pin_memory=(device.type == "cuda"),
)

test_loader = DataLoader(
    test_dataset,
    batch_size=64,
    shuffle=False,
    num_workers=4,
    pin_memory=(device.type == "cuda"),
)
~~~

Nếu chạy trên Windows, notebook hoặc môi trường có giới hạn multiprocessing, có thể cần đặt num_workers=0. Điều chỉnh batch size theo memory nhưng phải ghi lại; không âm thầm dùng batch khác nhau khi so sánh throughput.

## 5. Mô hình A: SmallCNN train from scratch

### 5.1. Thiết kế kiến trúc

SmallCNN gồm các block convolution, BatchNorm, ReLU và MaxPool, sau đó dùng global average pooling và linear classifier. Kiến trúc đủ nhỏ để chạy trên GPU phổ thông hoặc CPU, đồng thời tạo baseline rõ ràng.

~~~python
import torch
import torch.nn as nn

class ConvBlock(nn.Sequential):
    def __init__(self, in_channels, out_channels):
        super().__init__(
            nn.Conv2d(
                in_channels,
                out_channels,
                kernel_size=3,
                padding=1,
                bias=False,
            ),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=2),
        )

class SmallCNN(nn.Module):
    def __init__(self, num_classes):
        super().__init__()
        self.features = nn.Sequential(
            ConvBlock(3, 32),
            ConvBlock(32, 64),
            ConvBlock(64, 128),
            ConvBlock(128, 256),
        )
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(256, num_classes)

    def forward(self, x):
        x = self.features(x)
        x = self.pool(x).flatten(1)
        return self.classifier(x)
~~~

### 5.2. Huấn luyện từ đầu

Tất cả parameters của SmallCNN được cập nhật. Đây là baseline quan trọng để biết target dataset tự nó có đủ thông tin huấn luyện hay không.

Các lựa chọn ban đầu:
- Loss: CrossEntropyLoss.
- Optimizer: AdamW.
- Learning rate: 3e-4.
- Weight decay: 1e-4.
- Batch size: 32.
- Epochs: 30–50, tùy kích thước dữ liệu.
- Early stopping theo validation macro-F1 hoặc loss.

Các giá trị này là cấu hình khởi đầu, không phải hyperparameters tối ưu cho mọi dataset.

## 6. Mô hình B: ResNet18 pretrained

### 6.1. Load backbone và thay head

~~~python
import torch.nn as nn
from torchvision.models import resnet18, ResNet18_Weights

def build_resnet18(num_classes, pretrained=True):
    weights = ResNet18_Weights.DEFAULT if pretrained else None
    model = resnet18(weights=weights)

    in_features = model.fc.in_features
    model.fc = nn.Linear(in_features, num_classes)
    return model
~~~

Weights pretrained chứa kiến thức từ source dataset. Classification head cuối được thay mới vì số lớp đích có thể khác số lớp source.

### 6.2. Giai đoạn 1: frozen feature extractor

Đóng băng backbone và chỉ train head:

~~~python
resnet_model = build_resnet18(num_classes, pretrained=True)

for parameter in resnet_model.parameters():
    parameter.requires_grad = False

for parameter in resnet_model.fc.parameters():
    parameter.requires_grad = True

resnet_model = resnet_model.to(device)
optimizer = torch.optim.AdamW(
    resnet_model.fc.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)
~~~

Trong lúc train, BatchNorm buffers của backbone có thể thay đổi nếu model ở train mode. Nếu muốn giữ backbone thực sự frozen, cần đặt các BatchNorm modules có parameters frozen về eval mode sau mỗi lần gọi model.train(). Có thể dùng helper:

~~~python
def keep_frozen_modules_eval(model):
    # Vision Transformer: keep the fully frozen encoder's dropout disabled.
    if hasattr(model, "encoder"):
        encoder_parameters = list(model.encoder.parameters())
        if encoder_parameters and not any(
            parameter.requires_grad for parameter in encoder_parameters
        ):
            model.encoder.eval()

    # ResNet: preserve running statistics in frozen BatchNorm layers.
    for module in model.modules():
        if isinstance(module, nn.modules.batchnorm._BatchNorm):
            if not any(p.requires_grad for p in module.parameters()):
                module.eval()
~~~

Gọi helper sau model.train() trong training loop. Khi encoder ViT còn frozen, helper giữ encoder ở eval mode để dropout không tạo biến thiên trong feature extraction; với ResNet, helper giữ running mean/variance của các BatchNorm frozen không bị cập nhật.

### 6.3. Giai đoạn 2: fine-tune

Sau khi head ổn định, có thể mở layer4 và fc trước:

~~~python
for parameter in resnet_model.layer4.parameters():
    parameter.requires_grad = True

optimizer = torch.optim.AdamW(
    [
        {"params": resnet_model.layer4.parameters(), "lr": 1e-4},
        {"params": resnet_model.fc.parameters(), "lr": 5e-4},
    ],
    weight_decay=1e-4,
)
~~~

Có thể fine-tune toàn bộ backbone nếu dataset đủ lớn và compute cho phép. Dùng learning rate thấp hơn cho pretrained layers để hạn chế phá hủy features đã học.

## 7. Mô hình C: Vision Transformer pretrained

### 7.1. ViT-B/16

ViT chia ảnh thành patches, biến mỗi patch thành token embedding rồi xử lý chuỗi token bằng Transformer encoder. Với ảnh 224 × 224 và patch 16 × 16, số patches không tính token đặc biệt là:

\[
N=\left(\frac{224}{16}\right)^2=196.
\]

Self-attention cho phép token trao đổi thông tin toàn cục, nhưng chi phí attention tăng theo bình phương số token. ViT-B/16 thường lớn hơn SmallCNN và cần benchmark memory/latency trên thiết bị mục tiêu.

### 7.2. Load weights và thay classification head

~~~python
import torch.nn as nn
from torchvision.models import vit_b_16, ViT_B_16_Weights

def build_vit(num_classes, pretrained=True):
    weights = ViT_B_16_Weights.DEFAULT if pretrained else None
    model = vit_b_16(weights=weights)

    in_features = model.heads.head.in_features
    model.heads.head = nn.Linear(in_features, num_classes)
    return model
~~~

Nếu dùng weights pretrained, ghi rõ weights enum/version và nguồn checkpoint. Không giả định mọi bản torchvision đều có cùng weights hoặc cùng preprocessing defaults.

### 7.3. Frozen encoder và fine-tuning

Có thể đóng băng encoder và chỉ train head:

~~~python
vit_model = build_vit(num_classes, pretrained=True)

for parameter in vit_model.parameters():
    parameter.requires_grad = False

for parameter in vit_model.heads.parameters():
    parameter.requires_grad = True

vit_model = vit_model.to(device)
optimizer = torch.optim.AdamW(
    vit_model.heads.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)
~~~

Sau đó mở toàn bộ hoặc một phần encoder để fine-tune với learning rate nhỏ hơn. ViT-B/16 có thể tiêu thụ nhiều GPU memory; giảm batch size hoặc dùng gradient accumulation nếu cần, đồng thời báo effective batch size.

## 8. Training và validation loop dùng chung

Để so sánh công bằng, dùng cùng training/evaluation functions, cùng split, metric và checkpoint rule. Model-specific learning rates có thể khác nhau, nhưng tuning budget phải được ghi và cân bằng.

### 8.1. Một epoch training

~~~python
import torch

def train_one_epoch(model, loader, optimizer, criterion, device):
    model.train()
    keep_frozen_modules_eval(model)

    total_loss = 0.0
    total_correct = 0
    total_samples = 0

    for images, labels in loader:
        images = images.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        loss = criterion(logits, labels)
        loss.backward()
        optimizer.step()

        batch_size = labels.size(0)
        total_loss += loss.item() * batch_size
        total_correct += (logits.argmax(dim=1) == labels).sum().item()
        total_samples += batch_size

    return {
        "loss": total_loss / total_samples,
        "accuracy": total_correct / total_samples,
    }
~~~

Helper keep_frozen_modules_eval giữ dropout trong ViT encoder frozen ở trạng thái eval và bảo toàn BatchNorm statistics của ResNet backbone frozen. Với SmallCNN không có parameters frozen, helper không thay đổi behavior.

### 8.2. Evaluation

~~~python
import numpy as np
import torch
from sklearn.metrics import accuracy_score, f1_score

@torch.inference_mode()
def evaluate(model, loader, criterion, device):
    model.eval()
    all_labels = []
    all_predictions = []
    total_loss = 0.0
    total_samples = 0

    for images, labels in loader:
        images = images.to(device, non_blocking=True)
        labels_device = labels.to(device, non_blocking=True)

        logits = model(images)
        loss = criterion(logits, labels_device)

        batch_size = labels.size(0)
        total_loss += loss.item() * batch_size
        total_samples += batch_size

        predictions = logits.argmax(dim=1).cpu().numpy()
        all_predictions.extend(predictions.tolist())
        all_labels.extend(labels.cpu().numpy().tolist())

    return {
        "loss": total_loss / total_samples,
        "accuracy": accuracy_score(all_labels, all_predictions),
        "macro_f1": f1_score(
            all_labels,
            all_predictions,
            average="macro",
            zero_division=0,
        ),
        "labels": np.asarray(all_labels),
        "predictions": np.asarray(all_predictions),
    }
~~~

Macro-F1 cho mỗi lớp trọng số như nhau, phù hợp khi lớp mất cân bằng. Accuracy vẫn nên được báo để người đọc hiểu tỷ lệ dự đoán đúng tổng thể.

### 8.3. Training loop và checkpoint

~~~python
from pathlib import Path
import torch.nn as nn

def fit_model(
    model,
    train_loader,
    val_loader,
    optimizer,
    device,
    epochs=30,
    checkpoint_path="best_model.pt",
):
    criterion = nn.CrossEntropyLoss()
    best_macro_f1 = -1.0
    history = []

    for epoch in range(epochs):
        train_metrics = train_one_epoch(
            model, train_loader, optimizer, criterion, device
        )
        val_metrics = evaluate(
            model, val_loader, criterion, device
        )

        history.append({
            "epoch": epoch + 1,
            "train": train_metrics,
            "validation": {
                "loss": val_metrics["loss"],
                "accuracy": val_metrics["accuracy"],
                "macro_f1": val_metrics["macro_f1"],
            },
        })

        print(
            f"Epoch {epoch + 1:03d} | "
            f"train loss={train_metrics['loss']:.4f} | "
            f"val macro-F1={val_metrics['macro_f1']:.4f}"
        )

        if val_metrics["macro_f1"] > best_macro_f1:
            best_macro_f1 = val_metrics["macro_f1"]
            torch.save(
                {
                    "model_state_dict": model.state_dict(),
                    "best_validation_macro_f1": best_macro_f1,
                    "class_to_idx": train_loader.dataset.class_to_idx,
                    "epoch": epoch + 1,
                },
                checkpoint_path,
            )

    return history
~~~

Trong thực nghiệm nghiêm túc, nên bổ sung early stopping, scheduler và resume state cho optimizer/RNG. Không dùng test set để chọn epoch hoặc hyperparameters. Chỉ mở test sau khi đã chốt model/checkpoint rule.

## 9. Chạy ba nhánh thí nghiệm

Ví dụ khung tạo và huấn luyện model:

~~~python
import torch.nn as nn

# A: CNN train from scratch
seed_everything(42)
cnn_model = SmallCNN(num_classes).to(device)
cnn_optimizer = torch.optim.AdamW(
    cnn_model.parameters(),
    lr=3e-4,
    weight_decay=1e-4,
)

# B: ResNet18 pretrained, train head first
seed_everything(42)
resnet_model = build_resnet18(num_classes, pretrained=True)
for parameter in resnet_model.parameters():
    parameter.requires_grad = False
for parameter in resnet_model.fc.parameters():
    parameter.requires_grad = True
resnet_model = resnet_model.to(device)
resnet_optimizer = torch.optim.AdamW(
    resnet_model.fc.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)

# C: ViT pretrained, train head first
seed_everything(42)
vit_model = build_vit(num_classes, pretrained=True)
for parameter in vit_model.parameters():
    parameter.requires_grad = False
for parameter in vit_model.heads.parameters():
    parameter.requires_grad = True
vit_model = vit_model.to(device)
vit_optimizer = torch.optim.AdamW(
    vit_model.heads.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)
~~~

Chạy head training với cùng validation/checkpoint protocol:

~~~python
seed_everything(42)
cnn_history = fit_model(
    cnn_model, make_train_loader(train_dataset, seed=42),
    val_loader, cnn_optimizer, device,
    epochs=40, checkpoint_path="small_cnn_best.pt",
)
seed_everything(42)
resnet_head_history = fit_model(
    resnet_model, make_train_loader(train_dataset, seed=42),
    val_loader, resnet_optimizer, device,
    epochs=10, checkpoint_path="resnet18_head_best.pt",
)
seed_everything(42)
vit_head_history = fit_model(
    vit_model, make_train_loader(train_dataset, seed=42),
    val_loader, vit_optimizer, device,
    epochs=10, checkpoint_path="vit_b16_head_best.pt",
)
~~~

Sau giai đoạn head training, thực hiện fine-tuning theo cấu hình đã định trước. Với ResNet18, có thể mở layer4; với ViT, có thể mở encoder blocks cuối hoặc toàn bộ encoder. Ví dụ mở toàn bộ ViT với learning rate nhỏ hơn cho encoder:

~~~python
# Bắt đầu fine-tuning từ checkpoint head tốt nhất đã chọn bằng validation.
vit_head_checkpoint = torch.load(
    "vit_b16_head_best.pt",
    map_location=device,
    weights_only=True,
)
vit_model.load_state_dict(vit_head_checkpoint["model_state_dict"])

for parameter in vit_model.parameters():
    parameter.requires_grad = True

vit_finetune_optimizer = torch.optim.AdamW(
    [
        {"params": vit_model.encoder.parameters(), "lr": 1e-5},
        {"params": vit_model.heads.parameters(), "lr": 1e-4},
    ],
    weight_decay=1e-4,
)

seed_everything(42)
vit_finetune_history = fit_model(
    vit_model, make_train_loader(train_dataset, seed=42), val_loader,
    vit_finetune_optimizer, device,
    epochs=15, checkpoint_path="vit_b16_finetuned_best.pt",
)
~~~

Với ResNet18, khôi phục head checkpoint trước khi mở layer4:

~~~python
resnet_head_checkpoint = torch.load(
    "resnet18_head_best.pt",
    map_location=device,
    weights_only=True,
)
resnet_model.load_state_dict(resnet_head_checkpoint["model_state_dict"])

for parameter in resnet_model.layer4.parameters():
    parameter.requires_grad = True

resnet_finetune_optimizer = torch.optim.AdamW(
    [
        {"params": resnet_model.layer4.parameters(), "lr": 1e-4},
        {"params": resnet_model.fc.parameters(), "lr": 5e-4},
    ],
    weight_decay=1e-4,
)

seed_everything(42)
resnet_finetune_history = fit_model(
    resnet_model, make_train_loader(train_dataset, seed=42), val_loader,
    resnet_finetune_optimizer, device,
    epochs=15, checkpoint_path="resnet18_finetuned_best.pt",
)
~~~

Với CNN scratch, toàn bộ model được train từ đầu. Số epoch khác nhau giữa head training và fine-tuning là ví dụ khởi đầu; phải ghi ngân sách và tuning policy khi so sánh.

Không nên chỉ chạy một cấu hình mặc định cho CNN rồi tuning nhiều lần cho ViT. Hãy quy định search budget, số seeds và tiêu chí chọn checkpoint trước khi so sánh.

## 10. Đánh giá trên test set

### 10.1. Classification report

Sau khi chọn checkpoint bằng validation, load checkpoint và chạy test đúng một protocol:

~~~python
import torch
from sklearn.metrics import classification_report, confusion_matrix

def load_checkpoint(model, checkpoint_path, device):
    checkpoint = torch.load(
        checkpoint_path,
        map_location=device,
        weights_only=True,
    )
    model.load_state_dict(checkpoint["model_state_dict"])
    return checkpoint

selected_model = build_resnet18(num_classes, pretrained=False).to(device)
checkpoint = load_checkpoint(
    selected_model,
    "resnet18_head_best.pt",
    device,
)
if checkpoint["class_to_idx"] != train_dataset.class_to_idx:
    raise ValueError("Checkpoint class mapping differs from current dataset")

test_metrics = evaluate(
    selected_model,
    test_loader,
    nn.CrossEntropyLoss(),
    device,
)

print("Accuracy:", test_metrics["accuracy"])
print("Macro-F1:", test_metrics["macro_f1"])

print(classification_report(
    test_metrics["labels"],
    test_metrics["predictions"],
    labels=list(range(num_classes)),
    target_names=class_names,
    zero_division=0,
))

print(confusion_matrix(
    test_metrics["labels"],
    test_metrics["predictions"],
    labels=list(range(num_classes)),
))
~~~

Đoạn trên minh họa test ResNet18 frozen-head checkpoint. Với SmallCNN hoặc ViT, khởi tạo đúng kiến trúc tương ứng, load checkpoint đã được chọn trên validation, kiểm tra class mapping rồi gọi cùng hàm evaluate. Không chọn giữa các checkpoint dựa trên test metric.

API weights_only phụ thuộc PyTorch version. Checkpoint của dự án nên chứa các kiểu dữ liệu cơ bản và state_dict; chỉ load artifact từ nguồn tin cậy.

### 10.2. Metric cần báo

- Accuracy: tỷ lệ dự đoán đúng trên toàn bộ test.
- Macro-F1: F1 trung bình không trọng số theo lớp.
- Per-class precision/recall/F1.
- Confusion matrix.
- Top-k accuracy nếu task có ý nghĩa xếp hạng.
- Calibration metric như ECE hoặc Brier score nếu confidence được sử dụng để ra quyết định.
- Latency và memory nếu có mục tiêu triển khai.

Với lớp hiếm, macro-F1 và per-class recall thường cho thấy vấn đề mà accuracy che khuất.

### 10.3. Confusion matrix

Hàng biểu diễn nhãn thật, cột biểu diễn nhãn dự đoán (theo quy ước sklearn). Các phần tử ngoài đường chéo cho biết cặp lớp thường bị nhầm.

Khi so sánh nhiều model, giữ cùng class order và cùng cách chuẩn hóa confusion matrix. Có thể báo số đếm và row-normalized matrix để phân biệt số mẫu với tỷ lệ lỗi.

## 11. Phân tích lỗi

Không dừng ở metric tổng hợp. Chọn các nhóm lỗi:
- False positives và false negatives của từng lớp.
- Ảnh mờ, thiếu sáng, lệch góc hoặc che khuất.
- Background khác với training data.
- Vật thể nhỏ hoặc nhiều vật thể.
- Lớp có ít dữ liệu.
- Ảnh ngoài nguồn thu thập.
- Các mẫu mà CNN và ViT bất đồng dự đoán.

Tạo bảng error review:

| Sample ID | True class | CNN prediction | ResNet prediction | ViT prediction | Nhóm lỗi |
|---|---|---|---|---|---|
| sample-01 | class_a | class_b | class_a | class_a | CNN nhầm nền |
| sample-02 | class_c | class_c | class_b | class_b | lớp c gần class b |
| sample-03 | class_b | class_a | class_a | class_c | ảnh mờ/thiếu sáng |

Các dòng trên là ví dụ định dạng, không phải kết quả dữ liệu thực tế. Trong báo cáo, dùng sample IDs đã khử định danh; không đưa ảnh hoặc metadata nhạy cảm vào artifact chia sẻ khi chưa được phép.

### 11.1. Confidence và calibration

Softmax confidence cao không đồng nghĩa xác suất đúng đã được calibration. Nếu ứng dụng dùng threshold, referral hoặc human review, đánh giá calibration trên validation/test bằng protocol phù hợp.

Không điều chỉnh threshold theo test set. Nếu cần temperature scaling, fit temperature trên validation rồi đánh giá test một lần.

## 12. Thí nghiệm label efficiency

Để kiểm tra lợi ích của pretrained representations khi nhãn ít, tạo các subset từ train split:
- 10% labels.
- 25% labels.
- 50% labels.
- 100% labels.

Validation và test giữ nguyên. Sampling phải stratified và group-aware nếu dữ liệu có nhiều ảnh cùng entity. Dùng cùng các subset seeds cho ba phương pháp khi có thể.

| Label fraction | SmallCNN | ResNet18 frozen | ResNet18 fine-tuned | ViT frozen | ViT fine-tuned |
|---|---|---|---|---|---|
| 10% | Đo | Đo | Đo | Đo | Đo |
| 25% | Đo | Đo | Đo | Đo | Đo |
| 50% | Đo | Đo | Đo | Đo | Đo |
| 100% | Đo | Đo | Đo | Đo | Đo |

Báo macro-F1 theo label fraction và số seeds. Learning curve cho biết phương pháp nào tận dụng nhãn hiệu quả hơn; một điểm ở 100% không đủ trả lời câu hỏi này.

## 13. Ablation studies

Ablation giúp hiểu thành phần nào tạo ra cải thiện. Có thể thực hiện:

| Ablation | Thay đổi | Câu hỏi |
|---|---|---|
| Frozen vs fine-tuned | Chỉ train head so với mở backbone | Lợi ích đến từ representation hay adaptation? |
| Pretrained vs random | Cùng kiến trúc, đổi initialization | Pretraining có giúp không? |
| Augmentation | Bỏ ColorJitter hoặc flip | Augmentation nào hữu ích? |
| Input resolution | 160, 192, 224 | Chất lượng đổi ra sao khi giảm compute? |
| Learning rate | Sweep một dải nhỏ | Kết quả có nhạy LR không? |
| Label fraction | Giảm nhãn train | Khả năng label efficiency |
| Model size | CNN nhỏ hơn/lớn hơn | Trade-off capacity và cost |

Không chạy tất cả ablations nếu ngân sách hạn chế. Chọn theo giả thuyết, ghi số trials và tránh thay nhiều yếu tố cùng lúc.

## 14. So sánh compute và hiệu năng triển khai

### 14.1. Các chỉ số tài nguyên

Với mỗi model, ghi:
- Parameter count.
- Artifact size sau lưu/export.
- Training wall-clock.
- GPU-hours/accelerator-hours.
- Peak GPU memory.
- Inference latency p50/p95.
- Throughput ở batch size triển khai.
- Energy nếu đo được.
- Số tuning trials và seeds.

### 14.2. Đo latency

~~~python
import time
import torch
import numpy as np

@torch.inference_mode()
def measure_latency(model, sample_batch, device,
                    warmup=20, iterations=100):
    model.eval()
    sample_batch = sample_batch.to(device)

    for _ in range(warmup):
        _ = model(sample_batch)

    if device.type == "cuda":
        torch.cuda.synchronize()

    timings = []
    for _ in range(iterations):
        if device.type == "cuda":
            torch.cuda.synchronize()

        start = time.perf_counter()
        _ = model(sample_batch)

        if device.type == "cuda":
            torch.cuda.synchronize()

        timings.append((time.perf_counter() - start) * 1000)

    return {
        "p50_ms": float(np.percentile(timings, 50)),
        "p95_ms": float(np.percentile(timings, 95)),
        "mean_ms": float(np.mean(timings)),
    }
~~~

Đây là thời gian forward của PyTorch trong process hiện tại. Benchmark production phải đo trên thiết bị/runtime thực tế, bao gồm preprocessing, transfer, postprocessing và concurrency nếu chúng thuộc SLA.

### 14.3. Parameter count và peak memory

~~~python
def count_parameters(model):
    return sum(p.numel() for p in model.parameters())

def measure_peak_cuda_memory(model, sample_batch):
    if not torch.cuda.is_available():
        return None

    torch.cuda.reset_peak_memory_stats()
    model.eval()

    with torch.inference_mode():
        _ = model(sample_batch.to("cuda"))

    torch.cuda.synchronize()
    return {
        "peak_allocated_mb": (
            torch.cuda.max_memory_allocated() / (1024 ** 2)
        ),
        "peak_reserved_mb": (
            torch.cuda.max_memory_reserved() / (1024 ** 2)
        ),
    }
~~~

Đo memory trong process sạch, với batch và input shape đại diện. Parameter count không thay thế peak memory vì activation và workspace cũng tiêu thụ RAM.

### 14.4. Compute budget công bằng

Cần báo hai loại so sánh riêng:
- **Quality protocol:** cùng dữ liệu, split và evaluation; cho mỗi model ngân sách tuning hợp lý và ghi rõ tổng compute.
- **Budget protocol:** giới hạn GPU-hours hoặc wall-clock tương đương để xem mô hình nào đạt chất lượng cao hơn trong cùng ngân sách.

Pretrained models đã mang theo chi phí pretraining từ trước. Hãy báo upfront pretraining cost nếu biết, marginal fine-tuning cost và giả định amortize khi reuse. Không so chỉ fine-tuning hours với toàn bộ training hours của CNN scratch mà không giải thích.

## 15. Bảng kết quả tổng hợp

Điền số liệu đo thực tế, không tự tạo kết quả:

| Model | Initialization | Train protocol | Accuracy | Macro-F1 | Params | Peak RAM | p95 latency |
|---|---|---|---:|---:|---:|---:|---:|
| SmallCNN | Random | Full training | — | — | — | — | — |
| ResNet18 | ImageNet | Frozen head | — | — | — | — | — |
| ResNet18 | ImageNet | Fine-tuned | — | — | — | — | — |
| ViT-B/16 | ImageNet | Frozen head | — | — | — | — | — |
| ViT-B/16 | ImageNet | Fine-tuned | — | — | — | — | — |

Thêm bảng campaign cost gồm pretraining (nếu biết), tuning, training, evaluation, failed runs và số seeds. Nếu không biết chi phí pretraining của checkpoint công khai, ghi rõ “không có dữ liệu chi phí nguồn” thay vì coi bằng 0.

## 16. Tiêu chí kết luận

Một mô hình được xem là phù hợp khi:
- Đạt ngưỡng macro-F1/recall cần thiết.
- Không có lớp quan trọng bị bỏ sót nghiêm trọng.
- Kết quả ổn định qua seeds.
- Không có leakage hoặc contamination chưa được giải thích.
- Latency và peak memory nằm trong giới hạn.
- Compute cost hợp lý với mục tiêu nghiên cứu/sản phẩm.
- Có thể tái lập từ config, checkpoint và environment manifest.

Nếu ViT đạt accuracy cao nhất nhưng p95 latency và RAM vượt ngân sách, ResNet18 hoặc SmallCNN có thể là lựa chọn triển khai tốt hơn. Nếu pretrained model chỉ thắng khi dùng toàn bộ labels, cần xem learning curve trước khi khẳng định label efficiency.

## 17. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Class mapping khác giữa splits | Metric sai dù code chạy | So sánh class_to_idx |
| Split theo file ảnh khi có cùng subject/session | Data leakage | Group split trước augmentation |
| Augmentation làm đổi ngữ nghĩa | Model học tín hiệu sai | Review transforms theo domain |
| Dùng test để chọn epoch | Test leakage | Chọn checkpoint bằng validation |
| Chỉ báo accuracy | Che giấu lớp hiếm | Macro-F1/per-class recall |
| Quên thay classification head | Sai số output classes | Thay head theo K lớp |
| Fine-tune backbone với LR quá cao | Catastrophic forgetting | LR nhỏ hơn cho pretrained layers |
| BatchNorm frozen vẫn cập nhật buffers | Feature extractor thay đổi ngoài ý muốn | Giữ frozen BN ở eval |
| ViT hết GPU memory | Training không chạy | Giảm batch hoặc gradient accumulation |
| So compute không tính pretraining | Chi phí bị đánh giá thấp | Báo upfront và marginal cost |
| Benchmark không warmup/synchronize | Latency không đáng tin | Warmup và đồng bộ accelerator |
| Chỉ chạy một seed | Kết luận thiếu ổn định | Lặp nhiều seeds khi ngân sách cho phép |
| Không lưu weights/version | Khó tái lập | Pin version và ghi checkpoint provenance |

## 18. Sản phẩm bàn giao

Hoàn thành dự án cần có:

1. Data manifest: nguồn, quyền sử dụng, class mapping, số ảnh và split rule.
2. Data quality report: ảnh hỏng, duplicate, imbalance và các vấn đề nhãn.
3. Training code cho SmallCNN, ResNet18 và ViT.
4. Resolved configs cho từng run.
5. Checkpoints tốt nhất được chọn bằng validation.
6. Evaluation report: accuracy, macro-F1, per-class metrics và confusion matrices.
7. Label-efficiency learning curves.
8. Compute/latency/memory table.
9. Error analysis với sample IDs phù hợp chính sách dữ liệu.
10. README hoặc experiment report mô tả cách tái lập.

Không đưa raw private images, personal identifiers, credentials hoặc dataset không được phép chia sẻ vào gói bàn giao.

## 19. Khung báo cáo thực nghiệm

Báo cáo nên trả lời:

- **Mục tiêu:** task và câu hỏi nghiên cứu.
- **Dữ liệu:** nguồn, lớp, số lượng, quyền sử dụng, split và leakage checks.
- **Phương pháp:** SmallCNN, ResNet18 pretrained, ViT pretrained.
- **Huấn luyện:** optimizer, learning rate, batch, epochs, augmentation, seeds.
- **Transfer protocol:** frozen, partial hoặc full fine-tuning; nguồn weights.
- **Kết quả:** accuracy, macro-F1, per-class metrics, uncertainty.
- **Hiệu quả:** parameters, artifact size, GPU-hours, latency, memory.
- **Phân tích lỗi:** confusion pairs, rare classes, domain shift.
- **Giới hạn:** dữ liệu, compute, contamination và khả năng tổng quát hóa.
- **Kết luận:** mô hình được chọn theo yêu cầu nào và bằng chứng nào.

## 20. Bài tập tự luyện

**Bài 1 — Data split.** Một dataset có 5.000 ảnh, mỗi sản phẩm được chụp từ 10 góc khác nhau. Vì sao random split theo ảnh có thể làm test score quá lạc quan? Hãy đề xuất cách chia theo product ID.

**Bài 2 — Model design.** So sánh SmallCNN, ResNet18 pretrained và ViT-B/16 về inductive bias, số lượng dữ liệu cần thiết, khả năng transfer và chi phí tính toán.

**Bài 3 — Frozen vs fine-tune.** ResNet18 frozen đạt macro-F1 0,78, fine-tuned đạt 0,84 nhưng chỉ trên một seed. Bạn cần thêm những kiểm tra nào trước khi kết luận?

**Bài 4 — Imbalanced classes.** Dataset có một lớp chiếm 70% ảnh. Vì sao accuracy có thể gây hiểu nhầm? Chọn metric và cách phân tích phù hợp.

**Bài 5 — Label efficiency.** Thiết kế thí nghiệm 10%, 25%, 50% và 100% labels để so CNN scratch với pretrained ResNet/ViT. Những yếu tố nào phải giữ cố định?

**Bài 6 — ViT compute.** Vì sao tăng input resolution có thể làm ViT tốn attention compute và memory đáng kể? Nêu hai cách giảm chi phí và trade-off.

**Bài 7 — Error analysis.** CNN và ViT cùng nhầm một nhóm ảnh thiếu sáng. Hãy đưa ra giả thuyết về dữ liệu và thiết kế một ablation để kiểm tra.

**Bài 8 — Model selection.** SmallCNN có macro-F1 0,82, p95 latency 8 ms, peak RAM 40 MB; ResNet18 có macro-F1 0,86, latency 18 ms, RAM 110 MB; ViT có macro-F1 0,88, latency 45 ms, RAM 260 MB. Nếu ngân sách sản phẩm là p95 dưới 25 ms và RAM dưới 128 MB, chọn mô hình nào và cần kiểm tra gì thêm?

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Ảnh cùng product xuất hiện ở train và test khiến model nhận ra sản phẩm/background thay vì tổng quát hóa sang sản phẩm mới. Group toàn bộ ảnh theo product ID rồi chia groups; kiểm tra class balance sau split.
2. SmallCNN có inductive bias convolution mạnh và capacity nhỏ; ResNet18 tận dụng pretrained convolutional features; ViT học quan hệ giữa patches bằng attention và thường có compute/memory lớn hơn. Kết luận phụ thuộc data scale, source pretraining và target domain.
3. Chạy nhiều seeds, báo mean/std hoặc interval; cố định split; kiểm tra validation selection, LR tuning, per-class recall và compute; xác minh không có leakage.
4. Accuracy có thể cao do dự đoán lớp đa số. Dùng macro-F1, per-class precision/recall, confusion matrix và có thể balanced accuracy; xem threshold/cost theo lớp.
5. Giữ validation/test, preprocessing, architecture, metric, sampling protocol và tuning budget; subsets chỉ lấy từ train, stratified/group-aware; dùng cùng subset seeds và nhiều training seeds.
6. Với ViT, số patches tăng theo diện tích ảnh và attention matrix tăng gần bình phương số token. Có thể tăng patch size hoặc giảm resolution; trade-off là mất chi tiết nhỏ và localization.
7. Kiểm tra phân bố ánh sáng theo lớp/source; tạo controlled brightness augmentation hoặc low-light validation slice; chỉ thay một yếu tố và so macro-F1/per-class metrics.
8. ResNet18 thỏa cả p95 và RAM budgets trong ví dụ; cần kiểm tra macro-F1 theo lớp, uncertainty qua seeds, benchmark trên thiết bị/runtime thật, preprocessing latency, thermal behavior và data representativeness. SmallCNN có latency/RAM tốt hơn nhưng quality thấp hơn; ViT vượt ngân sách.

</details>

## Ghi nhớ khi áp dụng

- Supervised CNN, pretrained CNN và pretrained ViT cần được so sánh trên cùng target split và metric.
- Chia dữ liệu theo subject/product/session/site khi nhiều ảnh có chung nguồn; deduplicate trước split.
- Giữ class mapping giống nhau giữa train, validation và test.
- Augmentation phải bảo toàn ngữ nghĩa của nhãn.
- Frozen feature extraction đo chất lượng biểu diễn có sẵn; fine-tuning đo khả năng thích nghi.
- Dùng accuracy cùng macro-F1, per-class recall và confusion matrix.
- Test set chỉ dùng sau khi đã chốt checkpoint và protocol.
- Báo label fractions, multiple seeds, tuning budget và cả pretraining cost khi có thể.
- Parameter count không thay thế peak memory; FLOPs không thay thế latency thực tế.
- Chọn mô hình theo quality, latency, RAM, energy và yêu cầu sản phẩm; lưu code, config, weights provenance và environment để tái lập.
