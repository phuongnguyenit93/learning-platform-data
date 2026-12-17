# Xây dựng pipeline huấn luyện có checkpoint và kết quả tái lập

Một thí nghiệm huấn luyện chỉ có giá trị khi ta có thể biết chính xác mô hình đã được huấn luyện như thế nào, khôi phục được quá trình sau gián đoạn và tái tạo được kết quả trong cùng điều kiện. Lưu riêng trọng số của model là chưa đủ: muốn resume đúng, pipeline còn phải lưu optimizer, scheduler, epoch/step, trạng thái bộ sinh số ngẫu nhiên và cấu hình thí nghiệm. Dữ liệu, preprocessing, thứ tự batches, phần cứng và phiên bản thư viện cũng phải được ghi nhận.

Bài thực hành này xây dựng một pipeline PyTorch cho bài toán phân loại ảnh CIFAR-10. Pipeline có train/validation/test split cố định, seed và deterministic settings, DataLoader có thứ tự tái lập theo epoch, checkpoint ghi nguyên tử, khôi phục optimizer/scheduler/RNG, lịch sử metrics và quy trình kiểm chứng chạy liên tục so với chạy ngắt quãng rồi resume.

Bài học thuộc chương **Dự án thực hành** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Pipeline trong bài dùng ảnh để minh họa, nhưng các nguyên tắc checkpoint, quản lý RNG, version hóa cấu hình và ghi nhận kết quả có thể áp dụng cho các modality khác.

Sau bài học, người học có thể:

1. Thiết kế cấu trúc thư mục cho một training run có thể tái lập.
2. Phân biệt model weights, training checkpoint và inference artifact.
3. Thiết lập seed cho Python, NumPy, PyTorch CPU/GPU và DataLoader workers.
4. Tạo train/validation/test split ổn định và tránh data leakage.
5. Lưu đầy đủ model, optimizer, scheduler, epoch, global step, best metric và RNG states.
6. Ghi checkpoint an toàn bằng temporary file và atomic replace.
7. Resume đúng thứ tự để tiếp tục từ epoch đã hoàn tất.
8. Phân biệt resume ở ranh giới epoch với resume chính xác giữa epoch.
9. Ghi config, environment, history và kết quả đánh giá.
10. Kiểm tra tính tái lập bằng cách so sánh một run liên tục với một run bị ngắt rồi tiếp tục.

## 1. Kết quả cần bàn giao của dự án

Sau khi chạy xong, một experiment directory cần có ít nhất:

| Artifact | Vai trò |
|---|---|
| run_config.json | Cấu hình đã dùng cho run |
| environment.json | Phiên bản Python/PyTorch/torchvision, CUDA và device |
| last.pt | Checkpoint gần nhất để resume |
| best_model.pt | Trọng số của epoch có validation metric tốt nhất |
| history.json | Training/validation metrics theo epoch |
| results.json | Metrics cuối cùng trên test set |

Pipeline phải bảo đảm các điều kiện:

- Chạy mới tạo run từ đầu với seed và config xác định.
- Sau mỗi epoch hoàn tất, checkpoint được ghi ra đĩa.
- Nếu process bị dừng giữa epoch, resume từ checkpoint gần nhất và chạy lại epoch chưa hoàn tất.
- Khi resume, optimizer momentum/state, scheduler position, global step, best validation metric và RNG states được phục hồi.
- Test set chỉ được đánh giá sau khi chọn best checkpoint bằng validation set.
- Không ghi đè run cũ một cách vô tình.

## 2. Cấu trúc thư mục

Một project gọn có thể tổ chức như sau:

~~~text
reproducible-training/
├── train.py
├── requirements.txt
├── README.md
└── runs/
    ├── cifar10-full/
    │   ├── run_config.json
    │   ├── environment.json
    │   ├── last.pt
    │   ├── best_model.pt
    │   ├── history.json
    │   └── results.json
    └── cifar10-resume/
        ├── run_config.json
        ├── environment.json
        ├── last.pt
        ├── best_model.pt
        ├── history.json
        └── results.json
~~~

Mỗi thư mục trong runs đại diện cho một run độc lập. Không đặt checkpoint của nhiều thí nghiệm vào cùng một đường dẫn last.pt vì có thể khôi phục nhầm model hoặc optimizer state.

## 3. Chuẩn bị môi trường

Ví dụ sử dụng Python, PyTorch, torchvision và NumPy:

~~~text
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install torch torchvision numpy
~~~

Trong project thật, nên khóa phiên bản package đã dùng thành requirements file hoặc lock file. Cần ghi lại Python version, PyTorch, torchvision, CUDA runtime, driver, GPU model, OS và commit mã nguồn. Chỉ ghi tên package chung chung không đủ để giải thích vì sao kết quả khác giữa hai máy.

Trên PowerShell, đặt hash seed trước khi khởi chạy Python:

~~~powershell
$env:PYTHONHASHSEED="42"
python train.py --run-dir runs/cifar10-full
~~~

Trên Linux/macOS:

~~~bash
PYTHONHASHSEED=42 python train.py --run-dir runs/cifar10-full
~~~

PYTHONHASHSEED cần được đặt trước khi Python khởi động. Gán biến này bên trong script không thể thay đổi hash randomization đã được khởi tạo cho process hiện tại.

## 4. Cố định cấu hình thí nghiệm

Các tham số ảnh hưởng kết quả phải tập trung trong một config duy nhất. Ví dụ:

~~~python
CONFIG = {
    "seed": 42,
    "epochs": 10,
    "batch_size": 128,
    "learning_rate": 0.05,
    "momentum": 0.9,
    "weight_decay": 0.0005,
    "val_size": 5000,
    "num_workers": 2,
    "cpu_threads": 4,
    "deterministic": True,
    "data_name": "CIFAR10",
    "model_name": "SmallCNN",
}
~~~

Khi resume, config trong checkpoint phải khớp config hiện tại. Nếu thay batch size, optimizer, scheduler, model architecture hoặc preprocessing, đó là một experiment mới hoặc một nhánh fine-tuning có chủ đích, không phải tiếp tục chính xác run cũ.

Có thể cho phép thay đổi số epochs để kéo dài training, nhưng phải định nghĩa rõ scheduler có được kéo dài theo không. Trong project này, config được giữ nguyên để việc so sánh liên tục/resume đơn giản và chặt chẽ.

## 5. Phân biệt model weights và training checkpoint

**Model weights** thường chỉ chứa state_dict của model: trainable parameters và persistent buffers như BatchNorm running statistics. Chúng đủ để dựng model phục vụ inference nếu có architecture/config tương ứng.

**Training checkpoint** cần nhiều thông tin hơn:

| Thành phần | Vì sao cần |
|---|---|
| model_state | Khôi phục parameters và buffers |
| optimizer_state | Khôi phục momentum, Adam moments và step counters |
| scheduler_state | Khôi phục learning-rate schedule |
| epoch_completed | Biết epoch cuối cùng đã hoàn tất |
| global_step | Theo dõi số optimizer updates |
| best_metric | Giữ tiêu chí chọn checkpoint tốt nhất |
| best_model_state | Khôi phục best model đã thấy trước đó |
| rng_state | Tiếp tục chuỗi random draws |
| config | Xác nhận điều kiện run |
| history | Giữ metrics của các epoch đã hoàn tất |

Nếu chỉ lưu model_state rồi tạo optimizer mới, training không còn tương đương. Ví dụ SGD momentum sẽ mất velocity buffers; Adam sẽ mất first/second moments. Scheduler tạo lại từ đầu cũng có thể đưa learning rate về sai vị trí.

## 6. Thiết lập tính tái lập và deterministic behavior

Một seed duy nhất không bảo đảm mọi phép tính đều tái lập. Cần kiểm soát nhiều nguồn randomness:
- Python random.
- NumPy random.
- PyTorch CPU RNG.
- PyTorch CUDA RNG trên từng device.
- DataLoader sampling và worker seeds.
- Random data augmentation.
- Dropout và stochastic layers.
- Các phép toán GPU có implementation nondeterministic.

PyTorch có thể yêu cầu deterministic algorithms. Một số operations không có implementation deterministic trên device/version cụ thể; khi bật strict mode, framework có thể báo lỗi thay vì âm thầm chạy nondeterministic kernel.

CUBLAS_WORKSPACE_CONFIG phải được đặt trước khi CUDA context được khởi tạo nếu operation yêu cầu cấu hình này. Vì vậy, đặt biến môi trường ở đầu script trước khi import và sử dụng CUDA.

## 7. Seed cho Python, NumPy, CPU và GPU

~~~python
import os

# Đặt trước khi import torch và trước khi khởi tạo CUDA context.
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import random
import numpy as np
import torch

def seed_everything(seed: int, deterministic: bool = True) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = deterministic
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.use_deterministic_algorithms(deterministic)
~~~

Tắt cuDNN benchmark giúp tránh chọn kernel khác nhau dựa trên timing trong các lần chạy. Deterministic mode có thể chậm hơn và không phải operation nào cũng hỗ trợ. Nếu project cần chạy trên một operation không deterministic, cần ghi rõ ngoại lệ và không tuyên bố bitwise reproducibility.

## 8. Seed cho DataLoader workers

Khi num_workers lớn hơn 0, mỗi worker là process riêng. Nếu transform dùng Python random hoặc NumPy, chỉ gọi seed ở process chính chưa đủ. Worker cần được seed từ initial seed do DataLoader cấp:

~~~python
def seed_worker(worker_id: int) -> None:
    worker_seed = torch.initial_seed() % (2 ** 32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)
~~~

Không dùng cùng một seed cứng cho tất cả workers. Mỗi worker cần seed riêng nhưng có thể tái tạo được từ generator của DataLoader.

Để đơn giản hóa việc resume, project này không dùng persistent_workers. Worker được tạo lại khi bắt đầu mỗi epoch và nhận seed xác định. Khi số workers, phiên bản PyTorch hoặc cách tạo iterator thay đổi, thứ tự random draws/augmentation có thể thay đổi; vì vậy các yếu tố đó thuộc environment của experiment.

## 9. Tạo train/validation/test split cố định

CIFAR-10 có 50.000 ảnh training và 10.000 ảnh test. Project lấy 5.000 ảnh từ training split làm validation; 45.000 ảnh còn lại dùng để train. Test split giữ riêng và chỉ đánh giá sau khi chọn checkpoint.

~~~python
from torch.utils.data import Subset
from torchvision import datasets, transforms

def build_datasets(root, seed, val_size):
    mean = (0.4914, 0.4822, 0.4465)
    std = (0.2470, 0.2435, 0.2616)

    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(mean, std),
    ])
    eval_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(mean, std),
    ])

    train_base = datasets.CIFAR10(
        root=root, train=True, download=True,
        transform=train_transform
    )
    val_base = datasets.CIFAR10(
        root=root, train=True, download=True,
        transform=eval_transform
    )
    test_set = datasets.CIFAR10(
        root=root, train=False, download=True,
        transform=eval_transform
    )

    generator = torch.Generator().manual_seed(seed)
    indices = torch.randperm(
        len(train_base), generator=generator
    ).tolist()

    val_indices = indices[:val_size]
    train_indices = indices[val_size:]

    train_set = Subset(train_base, train_indices)
    val_set = Subset(val_base, val_indices)
    return train_set, val_set, test_set
~~~

Hai dataset instances dùng cùng dữ liệu gốc nhưng transform khác nhau. Validation/test không dùng RandomCrop hoặc RandomHorizontalFlip, do đó mỗi lần đánh giá nhận cùng ảnh đã preprocess. Việc tạo indices bằng generator riêng giúp split không phụ thuộc RNG state của model initialization.

Không dùng test set để chọn epoch, learning rate hoặc hyperparameters. Chọn best checkpoint bằng validation metric, sau đó đánh giá test một lần ở cuối quy trình.

## 10. Tạo DataLoader với thứ tự tái lập theo epoch

Nếu chỉ đặt seed một lần cho DataLoader rồi resume giữa chừng, trạng thái sampler và generator có thể không còn ở cùng vị trí. Một chiến lược đơn giản, phù hợp với checkpoint ở ranh giới epoch, là tạo generator xác định từ base seed và epoch:

~~~python
from torch.utils.data import DataLoader

def make_train_loader(dataset, config, epoch, device):
    generator = torch.Generator()
    generator.manual_seed(config["seed"] + 10_000 + epoch)

    return DataLoader(
        dataset,
        batch_size=config["batch_size"],
        shuffle=True,
        num_workers=config["num_workers"],
        worker_init_fn=seed_worker,
        generator=generator,
        pin_memory=(device.type == "cuda"),
        persistent_workers=False,
        drop_last=False,
    )

def make_eval_loader(dataset, config, device, seed_offset):
    generator = torch.Generator()
    generator.manual_seed(config["seed"] + seed_offset)

    return DataLoader(
        dataset,
        batch_size=config["batch_size"],
        shuffle=False,
        num_workers=config["num_workers"],
        worker_init_fn=seed_worker,
        generator=generator,
        pin_memory=(device.type == "cuda"),
        persistent_workers=False,
        drop_last=False,
    )
~~~

Mỗi epoch có sample order và worker seed tái tạo được. Nếu run bị ngắt giữa epoch, checkpoint gần nhất là epoch trước; khi resume, epoch chưa hoàn tất được chạy lại từ đầu với cùng generator seed.

## 11. Model minh họa: SmallCNN

Dùng CNN nhỏ để thời gian chạy phù hợp với máy học tập:

~~~python
import torch.nn as nn

class SmallCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=False),
            nn.MaxPool2d(2),

            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=False),
            nn.MaxPool2d(2),

            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.BatchNorm2d(128),
            nn.ReLU(inplace=False),
            nn.AdaptiveAvgPool2d(1),
        )
        self.classifier = nn.Linear(128, num_classes)

    def forward(self, x):
        x = self.features(x)
        x = torch.flatten(x, 1)
        return self.classifier(x)
~~~

BatchNorm running means/variances là buffers trong model state_dict và phải được lưu cùng weights. Nếu dùng dropout, RNG state cũng cần được phục hồi để stochastic masks tiếp tục từ đúng trạng thái.

## 12. Định nghĩa training và evaluation epoch

Một epoch function có thể dùng chung cho train và validation. Khi training, truyền optimizer; khi evaluation, không truyền optimizer và tắt gradient:

~~~python
def run_epoch(model, loader, criterion, device,
              optimizer=None, global_step=0):
    is_train = optimizer is not None
    model.train(is_train)

    loss_sum = 0.0
    correct = 0
    sample_count = 0

    for images, labels in loader:
        images = images.to(
            device, non_blocking=(device.type == "cuda")
        )
        labels = labels.to(
            device, non_blocking=(device.type == "cuda")
        )

        if is_train:
            optimizer.zero_grad(set_to_none=True)

        with torch.set_grad_enabled(is_train):
            logits = model(images)
            loss = criterion(logits, labels)

        if is_train:
            loss.backward()
            optimizer.step()
            global_step += 1

        batch_size = labels.size(0)
        loss_sum += loss.item() * batch_size
        correct += (logits.argmax(dim=1) == labels).sum().item()
        sample_count += batch_size

    metrics = {
        "loss": loss_sum / sample_count,
        "accuracy": correct / sample_count,
        "samples": sample_count,
    }
    return metrics, global_step
~~~

Loss được nhân với batch size trước khi cộng để epoch loss là trung bình theo số samples, kể cả batch cuối nhỏ hơn. Với bài toán token-level có padding, cần tính theo số tokens hợp lệ thay vì số sequences.

## 13. Lưu và phục hồi RNG state

Checkpoint cần lưu trạng thái random generators sau khi epoch đã hoàn tất:

~~~python
def capture_rng_state():
    state = {
        "python": random.getstate(),
        "numpy": np.random.get_state(),
        "torch_cpu": torch.get_rng_state(),
    }
    if torch.cuda.is_available():
        state["torch_cuda"] = torch.cuda.get_rng_state_all()
    return state

def restore_rng_state(state):
    random.setstate(state["python"])
    np.random.set_state(state["numpy"])
    torch.set_rng_state(state["torch_cpu"])

    if torch.cuda.is_available() and "torch_cuda" in state:
        torch.cuda.set_rng_state_all(state["torch_cuda"])
~~~

RNG states trên CUDA gắn với các devices hiện có. Muốn tái lập chặt chẽ khi resume, dùng cùng số GPU và cùng mapping devices. Nếu chuyển sang hardware khác, có thể khôi phục gần đúng về mặt quy trình nhưng không nên cam kết bitwise identical.

## 14. Ghi checkpoint nguyên tử

Nếu process bị dừng khi đang ghi file, checkpoint có thể bị hỏng. Cách cơ bản là ghi vào temporary file trong cùng thư mục, rồi thay thế tên đích bằng atomic replace:

~~~python
import os
from pathlib import Path
import torch

def atomic_torch_save(payload, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")

    torch.save(payload, temp_path)

    with open(temp_path, "rb+") as handle:
        os.fsync(handle.fileno())

    os.replace(temp_path, path)
~~~

Temporary file cần nằm trên cùng filesystem/volume với đích để thao tác rename/replace có tính nguyên tử theo filesystem. Nếu process crash trước replace, checkpoint cũ vẫn còn; file .tmp có thể còn sót và có thể xóa sau khi xác nhận checkpoint chính vẫn hợp lệ.

Atomic replace bảo vệ tính toàn vẹn của file đích trong một process ghi đơn. Với nhiều training processes cùng ghi một run directory, cần thêm file lock hoặc chỉ định một process chịu trách nhiệm ghi checkpoint.

## 15. Nội dung checkpoint

Checkpoint của project có cấu trúc:

~~~python
checkpoint = {
    "schema_version": 1,
    "epoch_completed": epoch + 1,
    "global_step": global_step,
    "model_state": model.state_dict(),
    "optimizer_state": optimizer.state_dict(),
    "scheduler_state": scheduler.state_dict(),
    "best_val_accuracy": best_val_accuracy,
    "best_model_state": best_model_state,
    "rng_state": capture_rng_state(),
    "config": config,
    "history": history,
}
~~~

epoch_completed dùng số đếm bắt đầu từ 1 để dễ đọc trong logs. Khi resume, epoch tiếp theo có chỉ số zero-based bằng epoch_completed. best_model_state là bản sao weights có validation accuracy cao nhất đến thời điểm checkpoint; nhờ đó last.pt vẫn là nguồn sự thật duy nhất kể cả khi process dừng giữa lúc ghi một artifact phụ.

Không cần lưu test metrics trong từng checkpoint vì test set chỉ dùng sau khi training và model selection hoàn tất.

## 16. Khôi phục checkpoint an toàn

~~~python
def load_checkpoint(path, device):
    # Chỉ load checkpoint do project tin cậy tạo ra.
    try:
        return torch.load(
            path, map_location=device, weights_only=False
        )
    except TypeError:
        # Tương thích với phiên bản PyTorch chưa có weights_only.
        return torch.load(path, map_location=device)

def restore_training_state(checkpoint, model, optimizer, scheduler):
    model.load_state_dict(checkpoint["model_state"])
    optimizer.load_state_dict(checkpoint["optimizer_state"])
    scheduler.load_state_dict(checkpoint["scheduler_state"])
    restore_rng_state(checkpoint["rng_state"])

    start_epoch = checkpoint["epoch_completed"]
    global_step = checkpoint["global_step"]
    best_val_accuracy = checkpoint["best_val_accuracy"]
    best_model_state = checkpoint["best_model_state"]
    history = checkpoint["history"]

    return (
        start_epoch, global_step, best_val_accuracy,
        best_model_state, history
    )
~~~

Checkpoint có RNG state Python/NumPy nên cần được load như một file dữ liệu tin cậy do chính project tạo. Không load checkpoint không rõ nguồn gốc. Nếu chia sẻ inference weights cho người dùng khác, nên tạo một artifact riêng chỉ chứa model state_dict và config cần cho inference.

## 17. Thứ tự khởi tạo và resume

Một trình tự nhất quán:

1. Đọc config và thiết lập deterministic settings.
2. Seed Python/NumPy/PyTorch.
3. Chọn device.
4. Tạo datasets/splits.
5. Khởi tạo model, optimizer và scheduler.
6. Nếu resume, load checkpoint và restore model/optimizer/scheduler.
7. Restore RNG state sau các bước khởi tạo.
8. Tạo DataLoader cho epoch tiếp theo bằng epoch seed.
9. Tiếp tục training.

Vì khởi tạo model tiêu thụ random numbers, cần restore RNG sau khi dựng model và load checkpoint. Nếu restore RNG trước khi tạo model, quá trình khởi tạo sẽ làm RNG state lệch so với thời điểm checkpoint.

## 18. Scheduler và optimizer state

Trong project, dùng SGD với momentum và CosineAnnealingLR:

~~~python
model = SmallCNN(num_classes=10).to(device)
optimizer = torch.optim.SGD(
    model.parameters(),
    lr=CONFIG["learning_rate"],
    momentum=CONFIG["momentum"],
    weight_decay=CONFIG["weight_decay"],
)
scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
    optimizer, T_max=CONFIG["epochs"]
)
criterion = torch.nn.CrossEntropyLoss()
~~~

Scheduler được step một lần sau mỗi epoch training và validation. Vì checkpoint được ghi sau scheduler.step(), state lưu trong checkpoint tương ứng với learning rate sẽ dùng ở epoch tiếp theo. Nếu scheduler của dự án được step mỗi batch, phải lưu checkpoint với quy ước tương ứng và bảo đảm global_step/scheduler step count đồng bộ.

## 19. Ghi config và environment metadata

Config mô tả lựa chọn của người thực hiện; environment mô tả nơi lựa chọn đó được chạy. Hai nhóm thông tin này bổ sung cho nhau:

~~~python
import json
import platform
import torchvision

def write_json_atomic(path, value):
    path = Path(path)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    with open(temp_path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp_path, path)

def environment_report(device):
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "cuda_runtime": torch.version.cuda,
        "device": str(device),
        "python_hash_seed": os.environ.get("PYTHONHASHSEED"),
        "cublas_workspace_config": os.environ.get("CUBLAS_WORKSPACE_CONFIG"),
        "torch_num_threads": torch.get_num_threads(),
        "gpu_name": (
            torch.cuda.get_device_name(0)
            if torch.cuda.is_available() else None
        ),
        "deterministic_algorithms": (
            torch.are_deterministic_algorithms_enabled()
        ),
    }
~~~

Có thể bổ sung driver version, package lock hash, Git commit, hostname, số GPU và biến môi trường quan trọng. Không ghi secret/token hoặc thông tin đăng nhập vào run metadata.

## 20. Training loop tổng thể

Vòng lặp chính thực hiện train, validation, scheduler step, cập nhật best model và checkpoint. Pseudocode:

~~~python
start_epoch = 0
global_step = 0
best_val_accuracy = -1.0
best_model_state = copy.deepcopy(model.state_dict())
history = []

if resume:
    checkpoint = load_checkpoint(run_dir / "last.pt", device)
    assert checkpoint["config"] == CONFIG
    (
        start_epoch, global_step, best_val_accuracy,
        best_model_state, history
    ) = restore_training_state(
        checkpoint, model, optimizer, scheduler
    )

for epoch in range(start_epoch, CONFIG["epochs"]):
    epoch_learning_rate = optimizer.param_groups[0]["lr"]
    train_loader = make_train_loader(
        train_set, CONFIG, epoch, device
    )
    train_metrics, global_step = run_epoch(
        model, train_loader, criterion, device,
        optimizer=optimizer, global_step=global_step
    )

    val_loader = make_eval_loader(
        val_set, CONFIG, device, seed_offset=20_000 + epoch
    )
    val_metrics, _ = run_epoch(
        model, val_loader, criterion, device
    )

    scheduler.step()

    improved = val_metrics["accuracy"] > best_val_accuracy
    if improved:
        best_val_accuracy = val_metrics["accuracy"]
        best_model_state = copy.deepcopy(model.state_dict())

    history.append({
        "epoch": epoch + 1,
        "global_step": global_step,
        "learning_rate": epoch_learning_rate,
        "train": train_metrics,
        "validation": val_metrics,
    })

    checkpoint = {
        "schema_version": 1,
        "epoch_completed": epoch + 1,
        "global_step": global_step,
        "model_state": model.state_dict(),
        "optimizer_state": optimizer.state_dict(),
        "scheduler_state": scheduler.state_dict(),
        "best_val_accuracy": best_val_accuracy,
        "best_model_state": best_model_state,
        "rng_state": capture_rng_state(),
        "config": CONFIG,
        "history": history,
    }
    atomic_torch_save(checkpoint, run_dir / "last.pt")
    write_json_atomic(run_dir / "history.json", history)
~~~

Pseudocode này minh họa thứ tự các bước. Phần tiếp theo ghép chúng thành một script chạy được và bổ sung tham số dòng lệnh cho run mới, resume và dừng có chủ đích để kiểm chứng.

## 21. Script chạy được: train.py

Đặt nội dung dưới đây trong train.py. Script sử dụng CIFAR-10, lưu checkpoint ở cuối mỗi epoch và không ghi đè run đã có nếu thiếu cờ resume.

~~~python
import os
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import argparse
import copy
import json
import platform
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torchvision
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, transforms


CONFIG = {
    "seed": 42,
    "epochs": 10,
    "batch_size": 128,
    "learning_rate": 0.05,
    "momentum": 0.9,
    "weight_decay": 0.0005,
    "val_size": 5000,
    "num_workers": 2,
    "cpu_threads": 4,
    "deterministic": True,
    "data_name": "CIFAR10",
    "model_name": "SmallCNN",
}


def seed_everything(seed, deterministic=True):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = deterministic
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.use_deterministic_algorithms(deterministic)


def seed_worker(worker_id):
    worker_seed = torch.initial_seed() % (2 ** 32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)


def capture_rng_state():
    state = {
        "python": random.getstate(),
        "numpy": np.random.get_state(),
        "torch_cpu": torch.get_rng_state(),
    }
    if torch.cuda.is_available():
        state["torch_cuda"] = torch.cuda.get_rng_state_all()
    return state


def restore_rng_state(state):
    random.setstate(state["python"])
    np.random.set_state(state["numpy"])
    torch.set_rng_state(state["torch_cpu"])
    if torch.cuda.is_available() and "torch_cuda" in state:
        torch.cuda.set_rng_state_all(state["torch_cuda"])


def atomic_torch_save(payload, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    torch.save(payload, temp_path)
    with open(temp_path, "rb+") as handle:
        os.fsync(handle.fileno())
    os.replace(temp_path, path)


def write_json_atomic(path, value):
    path = Path(path)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    with open(temp_path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp_path, path)


def load_checkpoint(path, device):
    try:
        return torch.load(
            path, map_location=device, weights_only=False
        )
    except TypeError:
        return torch.load(path, map_location=device)


def seed_worker_for_loader(worker_id):
    seed_worker(worker_id)


def build_datasets(root, seed, val_size):
    mean = (0.4914, 0.4822, 0.4465)
    std = (0.2470, 0.2435, 0.2616)

    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(mean, std),
    ])
    eval_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(mean, std),
    ])

    train_base = datasets.CIFAR10(
        root=root, train=True, download=True,
        transform=train_transform
    )
    val_base = datasets.CIFAR10(
        root=root, train=True, download=True,
        transform=eval_transform
    )
    test_set = datasets.CIFAR10(
        root=root, train=False, download=True,
        transform=eval_transform
    )

    split_generator = torch.Generator().manual_seed(seed)
    indices = torch.randperm(
        len(train_base), generator=split_generator
    ).tolist()
    val_indices = indices[:val_size]
    train_indices = indices[val_size:]

    return (
        Subset(train_base, train_indices),
        Subset(val_base, val_indices),
        test_set,
    )


def make_train_loader(dataset, epoch, config, device):
    generator = torch.Generator()
    generator.manual_seed(config["seed"] + 10_000 + epoch)
    return DataLoader(
        dataset,
        batch_size=config["batch_size"],
        shuffle=True,
        num_workers=config["num_workers"],
        worker_init_fn=seed_worker_for_loader,
        generator=generator,
        pin_memory=(device.type == "cuda"),
        persistent_workers=False,
        drop_last=False,
    )


def make_eval_loader(dataset, config, device, seed_offset):
    generator = torch.Generator()
    generator.manual_seed(config["seed"] + seed_offset)
    return DataLoader(
        dataset,
        batch_size=config["batch_size"],
        shuffle=False,
        num_workers=config["num_workers"],
        worker_init_fn=seed_worker_for_loader,
        generator=generator,
        pin_memory=(device.type == "cuda"),
        persistent_workers=False,
        drop_last=False,
    )


class SmallCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, 3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=False),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, 3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=False),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, 3, padding=1),
            nn.BatchNorm2d(128),
            nn.ReLU(inplace=False),
            nn.AdaptiveAvgPool2d(1),
        )
        self.classifier = nn.Linear(128, num_classes)

    def forward(self, x):
        x = self.features(x)
        x = torch.flatten(x, 1)
        return self.classifier(x)


def run_epoch(model, loader, criterion, device,
              optimizer=None, global_step=0):
    is_train = optimizer is not None
    model.train(is_train)
    loss_sum = 0.0
    correct = 0
    sample_count = 0

    for images, labels in loader:
        images = images.to(
            device, non_blocking=(device.type == "cuda")
        )
        labels = labels.to(
            device, non_blocking=(device.type == "cuda")
        )

        if is_train:
            optimizer.zero_grad(set_to_none=True)

        with torch.set_grad_enabled(is_train):
            logits = model(images)
            loss = criterion(logits, labels)

        if is_train:
            loss.backward()
            optimizer.step()
            global_step += 1

        batch_size = labels.size(0)
        loss_sum += loss.item() * batch_size
        correct += (logits.argmax(dim=1) == labels).sum().item()
        sample_count += batch_size

    return {
        "loss": loss_sum / sample_count,
        "accuracy": correct / sample_count,
        "samples": sample_count,
    }, global_step


def environment_report(device):
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "cuda_runtime": torch.version.cuda,
        "device": str(device),
        "python_hash_seed": os.environ.get("PYTHONHASHSEED"),
        "cublas_workspace_config": os.environ.get("CUBLAS_WORKSPACE_CONFIG"),
        "torch_num_threads": torch.get_num_threads(),
        "gpu_name": (
            torch.cuda.get_device_name(0)
            if torch.cuda.is_available() else None
        ),
        "deterministic_algorithms": (
            torch.are_deterministic_algorithms_enabled()
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--stop-after-epoch", type=int, default=None)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    last_path = run_dir / "last.pt"

    if not args.resume and last_path.exists():
        raise FileExistsError(
            "Run already has last.pt; choose a new directory or use --resume"
        )
    if args.resume and not last_path.exists():
        raise FileNotFoundError("Cannot resume: last.pt does not exist")

    seed_everything(CONFIG["seed"], CONFIG["deterministic"])
    torch.set_num_threads(CONFIG["cpu_threads"])
    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    train_set, val_set, test_set = build_datasets(
        root="data",
        seed=CONFIG["seed"],
        val_size=CONFIG["val_size"],
    )

    model = SmallCNN().to(device)
    optimizer = torch.optim.SGD(
        model.parameters(),
        lr=CONFIG["learning_rate"],
        momentum=CONFIG["momentum"],
        weight_decay=CONFIG["weight_decay"],
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=CONFIG["epochs"]
    )
    criterion = nn.CrossEntropyLoss()

    start_epoch = 0
    global_step = 0
    best_val_accuracy = -1.0
    best_model_state = copy.deepcopy(model.state_dict())
    history = []

    if args.resume:
        environment_path = run_dir / "environment.json"
        if not environment_path.exists():
            raise FileNotFoundError("Missing environment.json for this run")
        with open(environment_path, "r", encoding="utf-8") as handle:
            saved_environment = json.load(handle)
        if saved_environment != environment_report(device):
            raise ValueError("Environment differs from the saved run")

        checkpoint = load_checkpoint(last_path, device)
        if checkpoint.get("schema_version") != 1:
            raise ValueError("Unsupported checkpoint schema")
        if checkpoint["config"] != CONFIG:
            raise ValueError("Config differs from the saved checkpoint")
        if checkpoint["epoch_completed"] > CONFIG["epochs"]:
            raise ValueError("Checkpoint epoch exceeds configured epochs")
        if len(checkpoint["history"]) != checkpoint["epoch_completed"]:
            raise ValueError("Checkpoint history is inconsistent")

        model.load_state_dict(checkpoint["model_state"])
        optimizer.load_state_dict(checkpoint["optimizer_state"])
        scheduler.load_state_dict(checkpoint["scheduler_state"])

        start_epoch = checkpoint["epoch_completed"]
        global_step = checkpoint["global_step"]
        best_val_accuracy = checkpoint["best_val_accuracy"]
        best_model_state = checkpoint["best_model_state"]
        history = checkpoint["history"]

        # Restore RNG after model/optimizer/scheduler construction.
        restore_rng_state(checkpoint["rng_state"])
    else:
        write_json_atomic(run_dir / "run_config.json", CONFIG)
        write_json_atomic(
            run_dir / "environment.json",
            environment_report(device),
        )

    last_completed = start_epoch

    for epoch in range(start_epoch, CONFIG["epochs"]):
        epoch_learning_rate = optimizer.param_groups[0]["lr"]
        train_loader = make_train_loader(
            train_set, epoch, CONFIG, device
        )
        train_metrics, global_step = run_epoch(
            model, train_loader, criterion, device,
            optimizer=optimizer, global_step=global_step,
        )

        val_loader = make_eval_loader(
            val_set, CONFIG, device, seed_offset=20_000 + epoch
        )
        val_metrics, _ = run_epoch(
            model, val_loader, criterion, device
        )

        scheduler.step()

        if val_metrics["accuracy"] > best_val_accuracy:
            best_val_accuracy = val_metrics["accuracy"]
            best_model_state = copy.deepcopy(model.state_dict())

        history.append({
            "epoch": epoch + 1,
            "global_step": global_step,
            "learning_rate": epoch_learning_rate,
            "train": train_metrics,
            "validation": val_metrics,
        })

        checkpoint = {
            "schema_version": 1,
            "epoch_completed": epoch + 1,
            "global_step": global_step,
            "model_state": model.state_dict(),
            "optimizer_state": optimizer.state_dict(),
            "scheduler_state": scheduler.state_dict(),
            "best_val_accuracy": best_val_accuracy,
            "best_model_state": best_model_state,
            "rng_state": capture_rng_state(),
            "config": CONFIG,
            "history": history,
        }
        atomic_torch_save(checkpoint, last_path)
        write_json_atomic(run_dir / "history.json", history)
        last_completed = epoch + 1

        print(
            f"epoch={epoch + 1}/{CONFIG['epochs']} "
            f"train_loss={train_metrics['loss']:.4f} "
            f"val_acc={val_metrics['accuracy']:.4f} "
            f"best={best_val_accuracy:.4f} "
            f"step={global_step}"
        )

        if (
            args.stop_after_epoch is not None
            and epoch + 1 >= args.stop_after_epoch
        ):
            print("Intentional stop after a completed epoch.")
            break

    if last_completed < CONFIG["epochs"]:
        print("Checkpoint saved. Resume this run to finish training.")
        return

    model.load_state_dict(best_model_state)
    test_loader = make_eval_loader(
        test_set, CONFIG, device, seed_offset=30_000
    )
    test_metrics, _ = run_epoch(
        model, test_loader, criterion, device
    )

    atomic_torch_save(
        {"model_state": best_model_state, "config": CONFIG},
        run_dir / "best_model.pt",
    )
    write_json_atomic(run_dir / "results.json", {
        "best_validation_accuracy": best_val_accuracy,
        "test": test_metrics,
        "epochs_completed": last_completed,
        "global_step": global_step,
    })
    print("Final test:", test_metrics)


if __name__ == "__main__":
    main()
~~~

Trong script, checkpoint được ghi ở cuối epoch sau khi scheduler đã step. last.pt giữ cả trạng thái model hiện tại và best_model_state. best_model.pt chỉ được xuất khi toàn bộ epochs hoàn tất; nếu process dừng có chủ đích hoặc crash giữa run, resume vẫn có đủ best weights trong last.pt.

Khi resume, script so sánh environment hiện tại với environment.json và từ chối tiếp tục nếu các trường đã ghi khác nhau. Đây là kiểm tra bảo thủ để tránh vô tình so một run qua hai runtime khác nhau; nếu chủ động chuyển hardware/software, hãy tạo experiment mới hoặc ghi nhận đó là một lần resume không còn bảo đảm bitwise reproducibility.

## 22. Chạy mới, dừng có chủ đích và resume

Chạy toàn bộ 10 epochs:

~~~powershell
$env:PYTHONHASHSEED="42"
python train.py --run-dir runs/cifar10-full
~~~

Tạo một run khác, chủ động dừng sau epoch thứ tư:

~~~powershell
$env:PYTHONHASHSEED="42"
python train.py --run-dir runs/cifar10-resume --stop-after-epoch 4
~~~

Tiếp tục run đó đến hết 10 epochs:

~~~powershell
$env:PYTHONHASHSEED="42"
python train.py --run-dir runs/cifar10-resume --resume
~~~

Lệnh dừng có chủ đích chỉ thoát sau khi epoch đã hoàn tất và last.pt được ghi. Nếu process bị kill giữa epoch, checkpoint cuối cùng vẫn đại diện cho epoch trước; resume sẽ chạy lại toàn bộ epoch đang dở.

## 23. Tại sao phải lưu best model trong last.pt?

Có thể muốn ghi hai files: last.pt cho resume và best.pt cho inference. Tuy nhiên, hai file riêng không thể được cập nhật như một transaction nguyên tử chung. Nếu process crash giữa hai lần ghi, best.pt có thể không đồng bộ với last.pt.

Trong project này, last.pt là nguồn sự thật và chứa best_model_state cùng best_val_accuracy. Khi training hoàn tất, script xuất best_model.pt từ state đã được lưu trong last.pt. Nếu cần export best model trong khi run còn đang chạy, hãy xem đó là artifact phụ có thể tái tạo, không dùng nó làm nguồn duy nhất để resume.

## 24. Resume ở ranh giới epoch và giữa epoch

Đây là một phân biệt quan trọng:

**Epoch-boundary checkpoint** lưu sau khi đã xử lý hết batches của một epoch, chạy validation, cập nhật scheduler và ghi checkpoint. Khi resume, bắt đầu từ epoch kế tiếp. Project này dùng chế độ đó vì đơn giản và có thể tái lập với DataLoader generator seed theo epoch.

**Mid-epoch checkpoint** cần lưu thêm:
- Permutation hoặc state của sampler.
- Vị trí batch/cursor đã xử lý.
- Generator state của sampler/DataLoader.
- RNG state của từng worker nếu transform dùng random.
- Tình trạng prefetch queues và các batches đã được worker tạo trước.
- Gradient accumulation state nếu checkpoint giữa các microbatches.
- AMP GradScaler state nếu dùng mixed precision.

DataLoader workers có prefetch có thể đã tiêu thụ RNG cho các batches chưa được model xử lý. Chỉ lưu batch index là chưa đủ để khôi phục chính xác trong trường hợp đó.

Nếu yêu cầu mid-epoch exact resume, một cách đơn giản hóa là num_workers=0, sampler có state_dict/load_state_dict, augmentations stateless dựa trên (seed, epoch, sample_id), và checkpoint ở ranh giới optimizer step. Pipeline phân tán hoặc có prefetch phức tạp cần thiết kế sampler/worker state rõ ràng hơn.

## 25. Kiểm tra tính tái lập: continuous run và resumed run

Thực hiện hai runs với cùng config và seed:

| Run | Quy trình |
|---|---|
| Full | Train liên tục từ epoch 1 đến epoch 10 |
| Resume | Train epoch 1–4, dừng sau checkpoint, sau đó resume epoch 5–10 |

So sánh:
- Training/validation loss từng epoch.
- Validation accuracy từng epoch.
- Learning rate từng epoch.
- Global step cuối.
- Best validation accuracy và epoch được chọn.
- State dict của best model.
- Test metrics sau khi chọn best checkpoint.

Trong cùng môi trường, deterministic operations và cùng DataLoader settings, hai runs nên cho kết quả giống nhau hoặc rất gần theo mức đảm bảo của hardware/operations. Nếu tất cả operations deterministic và software stack giống hệt, có thể kiểm tra tensor equality; nếu có nondeterministic kernels, dùng tolerance và báo rõ.

## 26. So sánh weights của hai runs

Đoạn mã sau load best_model.pt trên CPU và so sánh tensors:

~~~python
import torch

def compare_model_files(path_a, path_b):
    a = torch.load(path_a, map_location="cpu", weights_only=False)
    b = torch.load(path_b, map_location="cpu", weights_only=False)

    state_a = a["model_state"]
    state_b = b["model_state"]

    if state_a.keys() != state_b.keys():
        return False, "State dict keys differ"

    for name in state_a:
        if not torch.equal(state_a[name], state_b[name]):
            max_diff = (
                state_a[name] - state_b[name]
            ).abs().max().item()
            return False, f"{name}: max_abs_diff={max_diff}"

    return True, "All tensors are exactly equal"
~~~

Nếu phiên bản PyTorch cũ chưa hỗ trợ weights_only, có thể bỏ tham số này khi load các checkpoint nội bộ đáng tin cậy. Không dùng chế độ pickle load cho files từ nguồn không tin cậy.

Nếu exact equality không đạt, kiểm tra config, model initialization, RNG restore order, worker count, DataLoader generator, scheduler step order, precision policy, CUDA/cuDNN versions và nondeterministic operations.

## 27. Đoạn kiểm tra history và global step

History cần có một record cho mỗi epoch đã hoàn tất. Kiểm tra:
- Epoch numbers tăng liên tục, không bị lặp.
- Global step tăng theo số batches training.
- Learning rate đi theo scheduler.
- Train/validation metrics không bị trộn.
- Số samples khớp kích thước split.
- Best metric trong checkpoint bằng maximum validation accuracy trong history.

Với CIFAR-10 và batch size 128, số optimizer steps mỗi epoch là ceiling của 45.000/128. Bởi vậy, tổng global_step sau 10 epochs phải bằng 10 lần số steps mỗi epoch nếu không bỏ batches.

## 28. Kiểm tra tính toàn vẹn của checkpoint

Khi load checkpoint, xác minh:
- File tồn tại và kích thước lớn hơn 0.
- torch.load đọc được file.
- schema_version được hỗ trợ.
- Config khớp run.
- Các keys model/optimizer/scheduler/RNG có mặt.
- epoch_completed nằm trong khoảng hợp lệ.
- History kết thúc ở epoch_completed.
- Model state có keys và tensor shapes tương thích với architecture.

Có thể lưu SHA-256 của checkpoint sau khi ghi để phát hiện file thay đổi ngoài ý muốn. Hash xác minh tính toàn vẹn byte-level, không chứng minh checkpoint đúng về mặt học thuật hoặc cùng kết quả giữa hardware khác nhau.

## 29. AMP và GradScaler

Nếu bật automatic mixed precision, checkpoint phải lưu thêm GradScaler state. Ví dụ:
- scaler_state = scaler.state_dict() khi lưu.
- scaler.load_state_dict(checkpoint["scaler_state"]) khi resume.
- Dùng cùng autocast dtype và enabled flag.
- Giữ cùng thứ tự scale(loss), backward, unscale, gradient clipping, scaler.step và scaler.update.

Nếu bỏ scaler state, scale có thể quay về giá trị khởi tạo và làm thay đổi quá trình overflow/underflow handling. Vì vậy, code baseline ở bài này cố ý dùng FP32; khi mở rộng AMP, phải thêm scaler vào checkpoint và environment metadata.

## 30. Distributed Data Parallel

Với Distributed Data Parallel (DDP), mỗi rank có RNG state và sampler state riêng. Checkpoint cần lưu hoặc khôi phục các trạng thái theo rank, hoặc dùng một quy trình checkpoint tập trung được thiết kế rõ. DistributedSampler cần gọi set_epoch(epoch) trước mỗi epoch để thay đổi shuffle theo epoch một cách tái lập.

Thường chỉ rank 0 ghi checkpoint chung để tránh nhiều processes cùng ghi một file. Tuy nhiên, rank 0 phải lưu đủ thông tin cần thiết để tái lập các ranks hoặc pipeline phải tái tạo RNG/sampler state theo quy tắc xác định. Khi resume, giữ world size, rank mapping, batch semantics và gradient accumulation tương thích.

## 31. Các nguyên nhân thường làm kết quả không tái lập

| Nguyên nhân | Triệu chứng | Cách kiểm tra |
|---|---|---|
| Chỉ lưu model weights | Resume loss/trajectory khác | Kiểm tra optimizer/scheduler state |
| Không lưu RNG state | Dropout/augmentation khác | So RNG states và worker seeding |
| Random split không cố định | Validation score thay đổi | Lưu indices hoặc seed split |
| DataLoader generator không cố định | Sample order khác | Seed theo epoch và ghi num_workers |
| persistent_workers giữ RNG qua epoch | Resume worker stream không khớp | Tắt persistent_workers hoặc lưu worker states |
| Scheduler step sai vị trí | Learning rate lệch | Ghi LR và scheduler state |
| Test set dùng để chọn checkpoint | Test score lạc quan | Chọn bằng validation |
| CUDA nondeterministic ops | Tensor khác dù seed giống | Deterministic algorithms/profiler |
| Thay package/hardware | Kết quả khác | So environment metadata |
| Checkpoint ghi trực tiếp đè file | File có thể hỏng khi crash | Temporary file + atomic replace |
| Resume config không khớp | Training semantics thay đổi | Assert config trước khi load |
| Dừng giữa epoch nhưng chỉ lưu epoch number | Mất sampler/worker progress | Dùng epoch-boundary hoặc sampler stateful |

## 32. Bài tập thực hành

### Bài A — Phân biệt artifacts

Một run lưu model_state, optimizer_state, scheduler_state, RNG state và history.

1. Thành phần nào cần thiết để inference?
2. Thành phần nào cần để resume gần như đúng trajectory?
3. Vì sao chỉ lưu model_state không đủ?

### Bài B — Tính số optimizer steps

Dataset train có 45.000 samples, batch size 128, drop_last=False, train 10 epochs.

1. Có bao nhiêu batches mỗi epoch?
2. Global step sau 10 epochs là bao nhiêu?
3. Nếu drop_last=True, kết quả thay đổi thế nào?

### Bài C — Resume ở epoch boundary

Một checkpoint ghi epoch_completed = 4, global_step = 1408.

1. Epoch tiếp theo có chỉ số hiển thị là bao nhiêu?
2. Nếu mỗi epoch có 352 batches, global step sau epoch tiếp theo là bao nhiêu?
3. Vì sao không được chạy lại epoch 4 nếu checkpoint đã lưu sau khi epoch 4 hoàn tất?

### Bài D — Checkpoint contents

Một model dùng AdamW, CosineAnnealingLR và dropout.

1. Ngoài model state, cần lưu những state nào?
2. RNG state nào nên được lưu?
3. Nếu bỏ optimizer state, điều gì xảy ra với Adam moments?

### Bài E — Mid-epoch recovery

DataLoader dùng num_workers=4, persistent_workers=True và prefetch_factor mặc định. Checkpoint được ghi sau batch 50.

1. Vì sao lưu batch index 50 và global RNG state có thể chưa đủ?
2. Nêu hai cách làm pipeline đơn giản hơn để resume chính xác.
3. Khi nào cần stateful sampler/worker state?

### Bài F — Kiểm tra tái lập

Một full run và một resumed run có cùng final validation accuracy nhưng best_model tensors khác nhau.

1. Vì sao metric cuối giống nhau không chứng minh weights giống nhau?
2. Nêu ít nhất bốn nguyên nhân có thể gây khác biệt.
3. Cần so sánh những logs nào để tìm nguyên nhân?

### Bài G — Data leakage

Bạn dùng 5.000 samples validation để chọn epoch và sau đó báo accuracy trên cùng validation như test score.

1. Sai lệch nằm ở đâu?
2. Cần giữ test set như thế nào?
3. Khi nào được phép đánh giá test set?

### Bài H — Thiết kế project

Thiết kế pipeline cho time-series forecasting có checkpoint mỗi epoch.

1. Ngoài model/optimizer/scheduler/RNG, cần lưu thông tin nào về data windows?
2. Vì sao normalization statistics chỉ được fit trên training split?
3. Nêu metrics cần ghi theo forecast horizon và cách xác nhận resume tái lập.

## 33. Tự đối chiếu

**Bài A:** Model state đủ để dựng inference model nếu có kiến trúc/config. Resume cần thêm optimizer state, scheduler state, epoch/global step, RNG states, config và thông tin sampler/data order cần thiết. Chỉ lưu weights làm mất optimizer moments, learning-rate position và random sequence.

**Bài B:** Số batches mỗi epoch là ceiling(45.000/128) = 352. Sau 10 epochs có 3.520 optimizer steps. Nếu drop_last=True, mỗi epoch có floor(45.000/128) = 351 batches, tổng 3.510 steps và 72 samples bị bỏ mỗi epoch.

**Bài C:** Epoch tiếp theo hiển thị là epoch 5. Global step sau epoch kế tiếp là 1.408 + 352 = 1.760. Checkpoint đã chứa model sau epoch 4, nên chạy lại epoch 4 sẽ lặp dữ liệu và cập nhật weights lần nữa.

**Bài D:** Lưu optimizer state, scheduler state, epoch/global step, config, best metric/state và RNG. RNG nên gồm Python, NumPy, PyTorch CPU và tất cả CUDA devices; nếu DataLoader workers có stochastic transforms, phải kiểm soát worker/sampler randomness. Bỏ Adam moments làm optimizer khởi động lại như mới và thay đổi trajectory.

**Bài E:** Workers có thể đã prefetch các batches sau batch 50 và đã tiêu thụ random draws cho augmentations; worker RNG states và queue contents không nằm trong global RNG state của main process. Cách đơn giản là checkpoint ở epoch boundary với workers được tạo lại theo seed mỗi epoch, hoặc dùng num_workers=0. Nếu cần mid-epoch exact resume với workers, cần sampler có state/cursor và thiết kế stateless augmentation hoặc lưu worker/prefetch state tương ứng.

**Bài F:** Accuracy là một scalar tổng hợp; nhiều bộ weights khác nhau có thể đạt cùng accuracy. Nguyên nhân gồm nondeterministic kernels, RNG restore sai thứ tự, worker seed/sample order khác, optimizer/scheduler state không được load, config/environment khác. So per-epoch train/validation loss, learning rate, global step, sample order, best epoch, environment và tensor-level differences.

**Bài G:** Validation đã được dùng để chọn epoch nên đánh giá lặp lại trên validation tạo selection bias. Test set phải tách biệt, không dùng để tune hyperparameters hoặc chọn checkpoint. Chỉ đánh giá test sau khi quyết định model bằng validation và đóng băng lựa chọn.

**Bài H:** Lưu split indices, window length/stride, forecast horizon, feature order, timestamp range, missing-value policy, normalization statistics, sampling frequency và data version/hash. Fit normalization chỉ trên train để không rò rỉ phân phối validation/test vào training. Ghi MAE/RMSE/MASE hoặc sMAPE theo từng horizon, tổng hợp theo mục tiêu, step time, windows/s, peak memory và checkpoint metadata; so full run với interrupted/resumed run dưới cùng environment/config.

## 34. Checklist vận hành một training run

Trước khi chạy:
- Chọn run directory mới và seed.
- Khóa config, data split và preprocessing.
- Ghi environment/package versions.
- Bật deterministic settings nếu yêu cầu.
- Kiểm tra disk space và checkpoint destination.

Trong khi chạy:
- Ghi train/validation metrics mỗi epoch.
- Ghi learning rate và global step.
- Checkpoint sau epoch hoàn tất.
- Giữ last checkpoint hợp lệ bằng atomic replace.
- Theo dõi disk usage và lỗi DataLoader/OOM.

Khi resume:
- Xác nhận run directory và checkpoint đúng.
- Kiểm tra schema/config.
- Load model, optimizer, scheduler.
- Restore RNG sau khi khởi tạo objects.
- Tiếp tục từ epoch_completed.
- Không thay data split hoặc preprocessing.

Khi kết thúc:
- Chọn best model bằng validation.
- Export inference weights/config.
- Đánh giá test set.
- Ghi results.json và environment metadata.
- So sánh full/resumed run nếu mục tiêu là xác minh reproducibility.
- Lưu mã nguồn, config, checkpoint và logs cùng một run identifier.

## 35. Ghi nhớ

- Model weights phục vụ inference; training checkpoint phục vụ tiếp tục quá trình tối ưu.
- Resume đúng cần model, optimizer, scheduler, epoch/global step, best metric, RNG và config.
- Seed phải bao gồm Python, NumPy, PyTorch CPU/GPU và DataLoader workers.
- Deterministic algorithms giảm nondeterminism nhưng có thể chậm hoặc không hỗ trợ một số operations.
- Train/validation/test split phải cố định; test không tham gia chọn checkpoint.
- DataLoader generator seed theo epoch giúp tái tạo sample order khi checkpoint ở ranh giới epoch.
- Checkpoint nên được ghi vào temporary file rồi atomic replace.
- Restore RNG sau khi dựng model/optimizer/scheduler để tránh tiêu thụ random numbers ngoài dự kiến.
- Epoch-boundary resume dễ kiểm soát; mid-epoch resume cần sampler cursor và worker/prefetch state.
- AMP cần lưu GradScaler; DDP cần quản lý RNG/sampler state theo rank.
- Tái lập phải được kiểm tra bằng full run so với interrupted/resumed run, không chỉ bằng một metric cuối.
- Kết quả chỉ được xem là tái lập trong phạm vi environment, hardware, software và operations đã kiểm soát.

Pipeline có checkpoint không chỉ giúp tiếp tục training sau sự cố. Nó còn biến một kết quả thực nghiệm thành một quy trình có thể kiểm tra: người khác biết model được tạo từ config, data, seed và environment nào; có thể phục hồi optimizer/scheduler; và có thể xác nhận run liên tục với run resume tạo ra cùng trajectory trong phạm vi deterministic guarantees của hệ thống.

