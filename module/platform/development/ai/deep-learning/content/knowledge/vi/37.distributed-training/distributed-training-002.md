# Huấn luyện nhiều GPU với đồng bộ gradient

> **Chương:** Huấn luyện phân tán  
> **Mô-đun:** AI_DEEP_LEARNING

Khi mô hình và dữ liệu lớn, một GPU có thể không đủ bộ nhớ hoặc thời gian huấn luyện quá dài. Data parallelism cho phép nhiều GPU cùng huấn luyện các bản sao của một mô hình: mỗi GPU xử lý một phần mini-batch, tính gradient cục bộ, sau đó các tiến trình đồng bộ gradient để cập nhật cùng một bộ tham số. Với PyTorch, cách triển khai phổ biến cho một GPU trên mỗi tiến trình là **DistributedDataParallel (DDP)**.

Trong DDP, mỗi tiến trình (rank) giữ một bản sao mô hình và optimizer riêng. Các rank đọc những phần dữ liệu khác nhau, chạy forward/backward độc lập, rồi DDP tự động đồng bộ gradient bằng collective communication như All-Reduce. Khi các rank bắt đầu từ cùng weights và thực hiện cùng optimizer steps với gradient đã đồng bộ, các bản sao mô hình tiếp tục giữ tham số nhất quán.

Bài học này giải thích data parallelism, gradient synchronization, global batch size, DistributedSampler và quy trình huấn luyện nhiều GPU bằng PyTorch DDP. Ví dụ dùng **torchrun**, một GPU trên mỗi process, CIFAR-10 và CNN nhỏ. Bài cũng trình bày checkpoint, validation, mixed precision, gradient accumulation, BatchNorm, hiệu năng mở rộng và các lỗi thường gặp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích data parallelism và lý do cần đồng bộ gradient giữa các GPU.
2. Phân biệt process, rank, local rank, world size và GPU device.
3. Mô tả cơ chế All-Reduce và cách DDP đồng bộ gradient.
4. Tính local batch size, global batch size và tác động của gradient accumulation.
5. Chia dữ liệu đúng cách bằng DistributedSampler.
6. Viết training loop PyTorch DDP với torchrun.
7. Đồng bộ metric, lưu checkpoint và thực hiện validation an toàn.
8. Kết hợp DDP với Automatic Mixed Precision và gradient clipping.
9. Nhận biết tác động của BatchNorm, communication overhead và straggler.
10. Đánh giá speedup, throughput, scaling efficiency và tính đúng đắn của huấn luyện phân tán.

## 1. Data parallelism và mô hình nhiều GPU

### 1.1. Ý tưởng data parallelism

Trong data parallelism, mỗi GPU giữ một bản sao đầy đủ của mô hình. Một mini-batch toàn cục được chia thành các mini-batch cục bộ; mỗi rank xử lý phần dữ liệu được giao.

Ví dụ có 4 GPU và global batch size 256:
- Rank 0 xử lý 64 mẫu.
- Rank 1 xử lý 64 mẫu.
- Rank 2 xử lý 64 mẫu.
- Rank 3 xử lý 64 mẫu.

Mỗi rank chạy forward/backward trên local batch, tạo gradient cho các tham số. Sau khi gradient được đồng bộ, mỗi rank thực hiện optimizer step tương ứng.

```text
                 Global mini-batch (256 samples)
                              |
              +---------------+---------------+
              |               |               |
          Split data      Split data      Split data ...
              |               |               |
           Rank 0           Rank 1           Rank 2          Rank 3
            GPU 0            GPU 1            GPU 2           GPU 3
              |               |                |               |
          Forward         Forward          Forward         Forward
              |               |                |               |
          Backward        Backward         Backward        Backward
              |               |                |               |
              +---------------+----------------+---------------+
                              |
                     Gradient All-Reduce
                              |
                Identical averaged gradients
                              |
                    Optimizer step on each rank
                              |
                    Synchronized model weights
```

Các bản sao mô hình không chia nhau từng layer trong cách data parallelism này. Mỗi GPU cần đủ bộ nhớ để chứa mô hình, gradient và optimizer states của bản sao tương ứng.

### 1.2. Data parallelism khác model parallelism

| Phương pháp | Cách chia | Khi phù hợp |
| --- | --- | --- |
| Data parallelism | Mỗi GPU giữ toàn bộ model, chia dữ liệu | Model vừa bộ nhớ một GPU, muốn tăng throughput |
| PyTorch DataParallel | Một process điều phối nhiều GPU, scatter/gather batch và outputs | Cách bọc đơn giản trên một máy; thường kém linh hoạt và hiệu quả hơn DDP |
| DistributedDataParallel | Nhiều process, thường một GPU mỗi process; đồng bộ gradients | Lựa chọn phổ biến cho multi-GPU và multi-node training |
| Tensor parallelism | Chia phép toán tensor/layer qua nhiều GPU | Layer hoặc matrix quá lớn cho một GPU |
| Pipeline parallelism | Chia các nhóm layer thành stages | Model sâu/lớn, có thể chạy pipeline micro-batches |
| Hybrid parallelism | Kết hợp nhiều cách chia | Mô hình rất lớn hoặc cụm GPU lớn |

DDP chủ yếu giải quyết data parallelism. Nếu mô hình không thể chứa trên một GPU, chỉ tăng số bản sao DDP không giải quyết được giới hạn bộ nhớ của từng GPU; cần model/tensor/pipeline parallelism hoặc kỹ thuật sharding phù hợp.

### 1.3. Vì sao mỗi GPU cần bản sao mô hình?

Mỗi rank cần:
- Weights để chạy forward.
- Gradient để cập nhật tham số.
- Optimizer states như momentum hoặc Adam moments.
- Activation cần lưu cho backward.
- Bộ nhớ cho input batch và temporary tensors.

DDP đồng bộ gradients chứ không tự chia model weights giữa các GPU. Vì vậy, bộ nhớ model/optimizer trên mỗi GPU gần tương tự huấn luyện một bản sao với local batch size, cộng thêm buffer và communication overhead.

## 2. Process, rank và world size

### 2.1. Một process cho mỗi GPU

Thiết lập DDP phổ biến là một process riêng cho mỗi GPU. Mỗi process có:
- **RANK:** ID duy nhất của process trong toàn distributed job.
- **LOCAL_RANK:** ID GPU cục bộ trên node hiện tại.
- **WORLD_SIZE:** tổng số processes trong toàn job.
- **LOCAL_WORLD_SIZE:** số processes trên node hiện tại (thường bằng số GPU dùng trên node).

Ví dụ 2 máy, mỗi máy 4 GPU:
- WORLD_SIZE = 8.
- Node đầu có local ranks 0–3 và global ranks 0–3.
- Node thứ hai có local ranks 0–3 và global ranks 4–7.

LOCAL_RANK=0 xuất hiện trên mỗi node, còn RANK là duy nhất trên toàn cụm.

### 2.2. Global rank và local rank

Không dùng RANK làm CUDA device index trên multi-node. Mỗi node có GPU index cục bộ riêng:
- Chọn GPU bằng LOCAL_RANK.
- Dùng RANK để xác định process nào được ghi log/checkpoint chính.
- Dùng WORLD_SIZE để biết số processes tham gia collective operations.

### 2.3. Process group

Các rank cần tham gia cùng một process group để thực hiện collective communication. PyTorch thường khởi tạo group qua:

```python
import torch.distributed as dist

dist.init_process_group(
    backend="nccl",
    init_method="env://",
)
```

env:// đọc các biến môi trường rendezvous do torchrun thiết lập, chẳng hạn RANK, WORLD_SIZE, MASTER_ADDR và MASTER_PORT.

Backend thường dùng:
- **NCCL:** lựa chọn phổ biến cho GPU NVIDIA.
- **Gloo:** thường dùng cho CPU và một số môi trường kiểm thử.
- Backend khác tùy thiết bị/hệ sinh thái và phiên bản PyTorch.

Tất cả ranks phải khởi tạo process group với cấu hình tương thích và tham gia các collective operations theo cùng thứ tự. Nếu một rank thoát sớm hoặc bỏ qua collective, các rank còn lại có thể bị treo.

## 3. Gradient synchronization và All-Reduce

### 3.1. Gradient cục bộ

Giả sử có $W$ ranks, mỗi rank xử lý local batch $B_r$. Loss trung bình trên rank $r$:

$$
L_r(\theta)
=
\frac{1}{B_r}
\sum_{i=1}^{B_r}
\ell(f_\theta(x_i),y_i).
$$

Gradient cục bộ:

$$
g_r=\nabla_\theta L_r(\theta).
$$

Nếu mọi rank có cùng local batch size $B$, gradient trung bình toàn cục là:

$$
g
=
\frac{1}{W}\sum_{r=1}^{W}g_r.
$$

Với các local means có cùng kích thước batch, phép lấy trung bình gradient theo rank tương đương gradient của mean loss trên global batch gồm $WB$ mẫu.

### 3.2. All-Reduce

All-Reduce là collective operation:
1. Tổng hợp tensor từ mọi rank.
2. Thực hiện phép reduction như SUM hoặc AVG.
3. Phân phối kết quả đã reduce trở lại cho tất cả ranks.

Với gradient, DDP dùng các bucket để gom nhiều tensors và đồng bộ trong quá trình backward. Với phép SUM rồi chia theo world size, mọi rank nhận cùng averaged gradient:

$$
g_{\mathrm{DDP}}
=
\frac{1}{W}
\sum_{r=1}^{W}g_r.
$$

DDP xử lý việc đồng bộ này tự động; người viết training loop thông thường không cần gọi All-Reduce thủ công cho từng parameter gradient.

### 3.3. Một optimizer step toàn cục

Nếu:
- Mọi rank bắt đầu cùng weights.
- Cùng cấu hình optimizer và optimizer states.
- Cùng thực hiện số optimizer steps.
- Gradient được đồng bộ đúng.
- Không có cập nhật tham số riêng khác nhau.

thì sau optimizer step, các model replicas giữ cùng weights (ngoại trừ sai khác số học rất nhỏ tùy kernel/phần cứng).

Mỗi rank chạy optimizer.step() trên gradient đã đồng bộ. Không chỉ rank 0 cập nhật model trong DDP thông thường.

### 3.4. Local batch không bằng nhau

DDP thường lấy trung bình gradient theo rank. Nếu local batch sizes khác nhau nhưng mỗi rank dùng mean loss, phép trung bình theo rank không còn bằng mean gradient theo từng sample trên toàn global batch.

Để đơn giản và đúng semantics:
- Dùng cùng local batch size trên mọi rank.
- Đảm bảo mỗi rank có cùng số training steps.
- Dùng DistributedSampler với chính sách chia dữ liệu rõ ràng.
- Có thể dùng drop_last=True để loại phần dư.

Nếu bắt buộc xử lý batch không đều, cần thiết kế loss scaling/reduction theo số sample và đồng bộ số bước cẩn thận; không giả định DDP tự sample-weight các rank.

### 3.5. Gradient bucket và overlap communication

DDP chia gradient thành các buckets. Khi một bucket sẵn sàng trong backward, DDP có thể bắt đầu all-reduce bucket đó trong lúc các layer trước tiếp tục tính gradient. Điều này tạo cơ hội overlap computation và communication.

Hiệu quả phụ thuộc:
- Kích thước model và bucket.
- Thứ tự backward.
- Băng thông/interconnect giữa GPU.
- Số GPU.
- Kích thước local batch.
- Mức độ đồng đều tốc độ giữa các ranks.

Communication không miễn phí. Khi tăng GPU count, thời gian đồng bộ có thể chiếm phần lớn step time nếu local compute quá nhỏ.

## 4. Global batch size và learning rate

### 4.1. Global batch size

Với $W$ workers, local batch size $B$ trên mỗi rank và gradient accumulation factor $A$:

$$
\boxed{
B_{\mathrm{global}}=W\times B\times A
}
$$

Ví dụ:
- 4 GPU.
- Mỗi GPU batch 32.
- Accumulation 2 micro-batches.

Global effective batch size là $4\times32\times2=256$ mẫu cho một optimizer step.

Không nhầm:
- Local batch: số mẫu mỗi rank trong một forward/backward.
- Global batch: tổng số mẫu đóng góp vào optimizer update.
- Micro-batch: một phần batch khi dùng gradient accumulation.

### 4.2. Tăng batch size có thay đổi optimization không?

Khi tăng số GPU và giữ local batch cố định, global batch tăng. Điều này thay đổi noise của gradient và số optimizer steps trên cùng số training examples.

Có hai chiến lược:
- Giữ global batch cố định bằng cách giảm local batch hoặc accumulation.
- Tăng global batch để tận dụng throughput và điều chỉnh optimizer/LR.

Không phải cứ tăng batch size thì learning rate phải tăng tuyến tính. Linear scaling rule là một heuristic trong một số thiết lập; cần warm-up và validation. Batch lớn hơn cũng có thể làm generalization hoặc convergence behavior thay đổi.

### 4.3. So sánh công bằng

Khi so single-GPU và multi-GPU, ghi rõ:
- Global batch size.
- Số optimizer updates.
- Số training examples đã xử lý.
- Learning rate schedule.
- Warm-up steps.
- Tổng environment/epoch/step budget.
- Wall-clock time.

Nếu multi-GPU dùng global batch lớn hơn, tốc độ epoch không phải phép so sánh duy nhất vì số optimizer updates có thể ít hơn.

## 5. Chia dữ liệu bằng DistributedSampler

### 5.1. Vì sao cần sampler phân tán?

Nếu mọi rank dùng cùng DataLoader với shuffle=True mà không có sampler phân tán, các ranks có thể đọc trùng phần lớn hoặc toàn bộ mẫu. Khi đó GPU không làm việc trên các shard độc lập như dự kiến.

DistributedSampler chia index dataset giữa các ranks:
- Mỗi rank nhận một shard.
- Các ranks cùng có số lượng samples/steps phù hợp.
- Shuffle được phối hợp để các rank không nhận cùng thứ tự toàn bộ dataset.

### 5.2. Gọi set_epoch mỗi epoch

Khi dùng DistributedSampler(shuffle=True), phải gọi:

```python
train_sampler.set_epoch(epoch)
```

ở đầu mỗi epoch. Nếu không, sampler có thể lặp cùng một thứ tự shuffle qua các epoch, làm giảm tính ngẫu nhiên mong muốn.

### 5.3. drop_last và padding

DistributedSampler cần chia dataset thành các phần có kích thước tương thích với world size:
- drop_last=True: bỏ một số indices ở cuối để các rank có shard bằng nhau.
- drop_last=False: có thể thêm indices lặp lại để chia đều số mẫu giữa ranks.

DataLoader(drop_last=True) là một tùy chọn khác: bỏ batch cuối không đủ kích thước trên từng rank. Hai tham số này tác động ở hai cấp khác nhau.

Ví dụ thực hành bên dưới dùng cả sampler và loader drop_last=True để các ranks có số batch và batch size đồng nhất. Cách này bỏ một phần nhỏ dữ liệu mỗi epoch; với dataset nhỏ, cần cân nhắc ảnh hưởng đó.

### 5.4. Validation và test

Có thể dùng DistributedSampler cho validation để chia việc đánh giá giữa các ranks, sau đó All-Reduce số lượng đúng/tổng số mẫu. Nhưng nếu sampler padding indices, một số mẫu có thể được đánh giá lặp và làm metric lệch.

Các lựa chọn:
- Rank 0 đánh giá toàn bộ validation/test bằng model đã đồng bộ, các rank khác chờ barrier.
- Dùng sampler không padding hoặc sampler tùy chỉnh để mỗi sample được đánh giá đúng một lần.
- Nếu đánh giá phân tán, reduce numerator/denominator hoặc confusion matrix, không lấy trung bình đơn giản các rank metrics khi sample counts khác nhau.

Ví dụ chính dùng cách rank 0 đánh giá toàn bộ validation để dễ thấy semantics.

## 6. Khởi chạy DDP bằng torchrun

### 6.1. torchrun tạo các processes

Với một máy có 4 GPU:

```bash
torchrun --standalone --nproc_per_node=4 train_ddp.py
```

torchrun khởi chạy 4 processes và thiết lập các biến môi trường cần cho rendezvous. Mỗi process đọc LOCAL_RANK để chọn GPU tương ứng.

Với nhiều máy, cần chỉ định số nodes, node rank, địa chỉ rendezvous và port theo cấu hình cụm; mọi node phải dùng cùng rendezvous endpoint và world size nhất quán.

### 6.2. Khởi tạo process và device

```python
import os
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP


def setup_distributed():
    local_rank = int(os.environ["LOCAL_RANK"])
    rank = int(os.environ["RANK"])
    world_size = int(os.environ["WORLD_SIZE"])

    torch.cuda.set_device(local_rank)
    device = torch.device("cuda", local_rank)

    dist.init_process_group(
        backend="nccl",
        init_method="env://",
    )

    return local_rank, rank, world_size, device
```

Thiết lập này giả định CUDA/NVIDIA và một process cho mỗi GPU. Nếu chạy CPU hoặc backend khác, cần thay device và backend tương ứng. Không hard-code rank hoặc world_size; đọc từ môi trường do launcher cung cấp.

### 6.3. Bọc model bằng DDP

```python
model = MyModel().to(device)

ddp_model = DDP(
    model,
    device_ids=[local_rank],
    output_device=local_rank,
)
```

Mỗi process tạo model cùng kiến trúc. DDP đồng bộ initial parameters/buffers khi khởi tạo theo mặc định, sau đó đồng bộ gradient trong backward. Nếu tắt broadcast hoặc dùng custom initialization, cần bảo đảm mọi replicas có trạng thái khởi tạo tương thích.

## 7. Ví dụ đầy đủ: huấn luyện CNN trên CIFAR-10 với DDP

Ví dụ dưới đây dùng một máy có nhiều GPU NVIDIA, PyTorch và torchvision. Mỗi process dùng một GPU. Rank 0 tải dataset trước, các rank chờ barrier rồi mới đọc dữ liệu để tránh nhiều process tải cùng lúc.

### 7.1. Imports và model

```python
import os
import random

import numpy as np
import torch
import torch.distributed as dist
import torch.nn as nn
import torch.nn.functional as F
from torch.nn.parallel import DistributedDataParallel as DDP
from torch.utils.data import DataLoader, DistributedSampler, Subset
from torchvision import datasets, transforms


class SmallCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),

            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),

            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.BatchNorm2d(128),
            nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool2d(1),
        )
        self.classifier = nn.Linear(128, num_classes)

    def forward(self, x):
        features = self.features(x).flatten(1)
        return self.classifier(features)
```

### 7.2. Khởi tạo dataset và samplers

```python
def build_loaders(rank, world_size, batch_size, num_workers=2):
    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(
            (0.4914, 0.4822, 0.4465),
            (0.2470, 0.2435, 0.2616),
        ),
    ])
    eval_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(
            (0.4914, 0.4822, 0.4465),
            (0.2470, 0.2435, 0.2616),
        ),
    ])

    root = "./data"

    if rank == 0:
        datasets.CIFAR10(root=root, train=True, download=True)
        datasets.CIFAR10(root=root, train=False, download=True)

    # Đảm bảo rank 0 tải và giải nén xong trước khi các rank khác đọc.
    dist.barrier()

    train_dataset = datasets.CIFAR10(
        root=root,
        train=True,
        transform=train_transform,
        download=False,
    )
    # Tạo validation split cố định từ training set; giữ CIFAR-10 test riêng.
    indices = np.arange(len(train_dataset))
    np.random.default_rng(42).shuffle(indices)
    validation_indices = indices[:5_000].tolist()
    training_indices = indices[5_000:].tolist()
    train_subset = Subset(train_dataset, training_indices)

    train_sampler = DistributedSampler(
        train_subset,
        num_replicas=world_size,
        rank=rank,
        shuffle=True,
        seed=42,
        drop_last=True,
    )

    train_loader = DataLoader(
        train_subset,
        batch_size=batch_size,
        sampler=train_sampler,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True,
        drop_last=True,
        persistent_workers=(num_workers > 0),
    )

    val_loader = None
    test_loader = None
    if rank == 0:
        eval_train_dataset = datasets.CIFAR10(
            root=root,
            train=True,
            transform=eval_transform,
            download=False,
        )
        val_subset = Subset(eval_train_dataset, validation_indices)
        val_loader = DataLoader(
            val_subset,
            batch_size=256,
            shuffle=False,
            num_workers=num_workers,
            pin_memory=True,
            drop_last=False,
        )
        test_dataset = datasets.CIFAR10(
            root=root,
            train=False,
            transform=eval_transform,
            download=False,
        )
        test_loader = DataLoader(
            test_dataset,
            batch_size=256,
            shuffle=False,
            num_workers=num_workers,
            pin_memory=True,
            drop_last=False,
        )

    return train_loader, train_sampler, val_loader, test_loader
```

train_sampler chia training indices giữa ranks. Validation được lấy từ 5.000 mẫu trong training split và chỉ rank 0 đánh giá; CIFAR-10 test được giữ riêng cho đánh giá cuối sau khi đã chọn checkpoint. Các rank khác không cần tạo validation hoặc test loader.

### 7.3. Training một epoch và đồng bộ loss

```python
def train_one_epoch(
    ddp_model,
    loader,
    sampler,
    optimizer,
    criterion,
    device,
    epoch,
):
    ddp_model.train()
    sampler.set_epoch(epoch)

    local_loss_sum = 0.0
    local_sample_count = 0

    for images, labels in loader:
        images = images.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)

        logits = ddp_model(images)
        loss = criterion(logits, labels)

        loss.backward()
        optimizer.step()

        batch_size = labels.size(0)
        local_loss_sum += loss.detach().item() * batch_size
        local_sample_count += batch_size

    # Reduce tổng loss và số mẫu, không lấy mean của các rank means.
    stats = torch.tensor(
        [local_loss_sum, local_sample_count],
        dtype=torch.float64,
        device=device,
    )
    dist.all_reduce(stats, op=dist.ReduceOp.SUM)

    global_mean_loss = (stats[0] / stats[1]).item()
    return global_mean_loss
```

Mỗi rank tính mean loss trên local batch; DDP đồng bộ gradient của loss đó. Để log global mean loss chính xác, code cộng loss đã nhân batch size và sample count rồi All-Reduce hai đại lượng. Không nên lấy trung bình đơn giản các local mean nếu số mẫu mỗi rank khác nhau.

### 7.4. Validation trên rank 0

```python
@torch.no_grad()
def evaluate_on_rank_zero(model, loader, device):
    model.eval()

    correct = 0
    total = 0

    for images, labels in loader:
        images = images.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)

        logits = model(images)
        predictions = logits.argmax(dim=1)

        correct += (predictions == labels).sum().item()
        total += labels.size(0)

    return correct / max(total, 1)
```

Hàm nhận model.module (module gốc) thay vì gọi wrapper DDP. Điều này cho phép chỉ rank 0 thực hiện validation mà không gọi DDP forward collectives; các ranks còn lại sẽ chờ ở barrier. Nếu dùng mô hình/layer có collective operations riêng trong forward, cần để tất cả ranks tham gia evaluation hoặc thiết kế evaluation path không yêu cầu collective.

### 7.5. Training script

```python
def main():
    local_rank = int(os.environ["LOCAL_RANK"])
    rank = int(os.environ["RANK"])
    world_size = int(os.environ["WORLD_SIZE"])

    torch.cuda.set_device(local_rank)
    device = torch.device("cuda", local_rank)

    base_seed = 42
    random.seed(base_seed + rank)
    np.random.seed(base_seed + rank)
    torch.manual_seed(base_seed + rank)
    torch.cuda.manual_seed_all(base_seed + rank)

    dist.init_process_group(
        backend="nccl",
        init_method="env://",
    )

    try:
        batch_size_per_gpu = 128

        train_loader, train_sampler, val_loader, test_loader = build_loaders(
            rank=rank,
            world_size=world_size,
            batch_size=batch_size_per_gpu,
        )

        model = SmallCNN().to(device)
        ddp_model = DDP(
            model,
            device_ids=[local_rank],
            output_device=local_rank,
        )

        optimizer = torch.optim.SGD(
            ddp_model.parameters(),
            lr=0.1,
            momentum=0.9,
            weight_decay=5e-4,
        )
        criterion = nn.CrossEntropyLoss()

        best_accuracy = -1.0
        num_epochs = 20

        for epoch in range(num_epochs):
            train_loss = train_one_epoch(
                ddp_model,
                train_loader,
                train_sampler,
                optimizer,
                criterion,
                device,
                epoch,
            )

            # Các ranks đồng bộ trước khi rank 0 validation.
            dist.barrier()

            if rank == 0:
                val_accuracy = evaluate_on_rank_zero(
                    ddp_model.module,
                    val_loader,
                    device,
                )

                print(
                    f"epoch={epoch + 1} "
                    f"train_loss={train_loss:.4f} "
                    f"val_accuracy={val_accuracy:.4f}"
                )

                if val_accuracy > best_accuracy:
                    best_accuracy = val_accuracy
                    torch.save(
                        {
                            "epoch": epoch + 1,
                            "model_state_dict": ddp_model.module.state_dict(),
                            "optimizer_state_dict": optimizer.state_dict(),
                            "best_val_accuracy": best_accuracy,
                        },
                        "best_ddp_checkpoint.pt",
                    )

            # Không để rank khác bước sang epoch tiếp theo trước khi rank 0 xong.
            dist.barrier()

        # Test chỉ được dùng một lần sau khi đã chọn checkpoint bằng validation.
        if rank == 0:
            best_checkpoint = torch.load(
                "best_ddp_checkpoint.pt",
                map_location=device,
            )
            ddp_model.module.load_state_dict(
                best_checkpoint["model_state_dict"]
            )
            test_accuracy = evaluate_on_rank_zero(
                ddp_model.module,
                test_loader,
                device,
            )
            print(f"final_test_accuracy={test_accuracy:.4f}")

        dist.barrier()

    finally:
        dist.destroy_process_group()


if __name__ == "__main__":
    main()
```

Khởi chạy từ thư mục chứa train_ddp.py:

```bash
torchrun --standalone --nproc_per_node=4 train_ddp.py
```

Mỗi process chạy cùng script nhưng có LOCAL_RANK và RANK khác nhau. Chỉ rank 0 in log, đánh giá validation và lưu checkpoint. Tất cả ranks tham gia training và collective operations.

### 7.6. Khôi phục checkpoint

Checkpoint được lưu bằng ddp_model.module.state_dict() để tên keys không có tiền tố module. Khi resume, mỗi rank đọc cùng checkpoint và khôi phục model/optimizer tương ứng:

```python
checkpoint = torch.load(
    "best_ddp_checkpoint.pt",
    map_location=device,
)

ddp_model.module.load_state_dict(
    checkpoint["model_state_dict"]
)
optimizer.load_state_dict(
    checkpoint["optimizer_state_dict"]
)
start_epoch = checkpoint["epoch"]
```

Trong một job thực tế, cần đồng bộ việc checkpoint file sẵn sàng trước khi các ranks đọc. Với checkpoint lớn hoặc nhiều nodes, có thể dùng distributed checkpointing/sharded state phù hợp. Nếu cần resume chính xác trajectory, lưu thêm scheduler, AMP scaler, RNG states, sampler/epoch state và các metadata liên quan.

## 8. Gradient accumulation và no_sync

### 8.1. Khi local batch bị giới hạn bởi VRAM

Nếu một GPU không đủ bộ nhớ cho local batch mong muốn, có thể chia batch thành nhiều micro-batches và tích lũy gradients trước optimizer step.

Với accumulation factor $A$:

$$
g_{\mathrm{acc}}
=
\frac1A
\sum_{a=1}^{A}g_a.
$$

Để giữ mean gradient tương đương, thường chia loss mỗi micro-batch cho $A$ trước backward().

### 8.2. Tránh All-Reduce ở mọi micro-batch

DDP cung cấp no_sync() để tạm bỏ gradient synchronization ở các micro-batches trung gian. Chỉ micro-batch cuối cùng trong accumulation group thực hiện synchronization.

```python
from contextlib import nullcontext


def train_accumulation_group(
    ddp_model,
    micro_batches,
    optimizer,
    criterion,
    device,
):
    optimizer.zero_grad(set_to_none=True)
    accumulation_steps = len(micro_batches)

    for index, (images, labels) in enumerate(micro_batches):
        should_sync = index == accumulation_steps - 1
        sync_context = (
            nullcontext()
            if should_sync
            else ddp_model.no_sync()
        )

        # Forward phải nằm bên trong no_sync cùng backward.
        with sync_context:
            images = images.to(device, non_blocking=True)
            labels = labels.to(device, non_blocking=True)

            logits = ddp_model(images)
            loss = criterion(logits, labels) / accumulation_steps
            loss.backward()

    optimizer.step()
```

Ví dụ giả định mọi micro-batch có cùng số mẫu và accumulation group đầy đủ. Nếu group cuối chỉ có ít micro-batches hơn, chia loss theo số micro-batches thực tế trong group đó. Nếu kích thước micro-batch không bằng nhau, cần chuẩn hóa theo tổng số samples thay vì chia đều theo số micro-batches.

### 8.3. Effective batch size

Với 8 GPU, local micro-batch 16 và accumulation 4:

$$
B_{\mathrm{global}}=8\times16\times4=512.
$$

Tuy nhiên accumulation không làm tăng số mẫu xử lý song song trong một thời điểm; nó tăng effective batch cho optimizer step và có thể làm tăng thời gian giữa các optimizer updates.

## 9. Mixed precision, gradient clipping và optimizer

### 9.1. Automatic Mixed Precision (AMP)

AMP dùng kiểu số thấp hơn như FP16 hoặc BF16 cho một số phép toán để giảm memory bandwidth và tăng throughput. DDP có thể kết hợp với AMP:
- Mỗi rank thực hiện forward trong autocast.
- Loss được tính và backward.
- Gradient được đồng bộ giữa các ranks.
- Optimizer cập nhật weights.

Ví dụ với API AMP hiện đại của PyTorch:

```python
scaler = torch.amp.GradScaler("cuda")

for images, labels in loader:
    images = images.to(device, non_blocking=True)
    labels = labels.to(device, non_blocking=True)

    optimizer.zero_grad(set_to_none=True)

    with torch.autocast(
        device_type="cuda",
        dtype=torch.float16,
    ):
        logits = ddp_model(images)
        loss = criterion(logits, labels)

    scaler.scale(loss).backward()
    scaler.step(optimizer)
    scaler.update()
```

Với BF16 trên GPU hỗ trợ, có thể dùng dtype=torch.bfloat16; BF16 thường không cần gradient scaling trong nhiều thiết lập. API AMP có thể khác giữa các phiên bản PyTorch; cần kiểm tra version đang dùng.

### 9.2. Gradient clipping

Nếu cần clipping, thực hiện sau backward và trước optimizer step:

```python
loss.backward()

torch.nn.utils.clip_grad_norm_(
    ddp_model.parameters(),
    max_norm=1.0,
)

optimizer.step()
```

Vì gradients đã được DDP đồng bộ khi backward hoàn tất, clipping ở mỗi rank áp dụng lên cùng gradient tổng hợp. Khi dùng AMP GradScaler, cần scaler.unscale_(optimizer) trước clipping.

### 9.3. Learning rate schedule

Mọi ranks phải thực hiện scheduler steps nhất quán. Nếu scheduler dựa trên epoch, mọi rank gọi scheduler.step() ở cùng vị trí. Nếu dựa trên validation metric chỉ rank 0 tính, broadcast metric hoặc scheduler state cần thiết để mọi ranks duy trì cấu hình giống nhau.

Tránh để rank 0 tự thay đổi learning rate trong khi các rank khác tiếp tục optimizer steps với LR cũ.

## 10. BatchNorm và trạng thái buffers

### 10.1. BatchNorm theo local batch

Trong DDP, BatchNorm thông thường tính batch statistics trên local mini-batch của mỗi rank. Nó không tự động tính mean/variance trên toàn global batch.

Điều này có nghĩa:
- Mỗi rank thấy local batch khác nhau.
- BatchNorm running statistics có thể khác nhau sau forward.
- DDP đồng bộ gradients của parameters, nhưng không biến BatchNorm thành global-batch normalization.

DDP mặc định có cơ chế broadcast buffers từ rank 0 ở đầu forward; điều đó không tương đương với tính BatchNorm statistics chung trên toàn bộ GPUs.

### 10.2. SyncBatchNorm

Nếu cần BatchNorm statistics đồng bộ giữa các GPUs, có thể chuyển model trước khi bọc DDP:

```python
model = SmallCNN()
model = nn.SyncBatchNorm.convert_sync_batchnorm(model)
model = model.to(device)

ddp_model = DDP(
    model,
    device_ids=[local_rank],
    output_device=local_rank,
)
```

SyncBatchNorm bổ sung communication để đồng bộ statistics và có thể tăng chi phí. Chỉ dùng khi lợi ích vượt chi phí và thiết lập được hỗ trợ. GroupNorm hoặc LayerNorm là lựa chọn khác ít phụ thuộc batch statistics hơn.

## 11. Đánh giá hiệu năng mở rộng

### 11.1. Throughput và speedup

Throughput:

$$
\text{Throughput}
=
\frac{\text{number of samples processed}}
{\text{elapsed time}}.
$$

Speedup khi tăng từ 1 GPU lên $W$ GPUs:

$$
S(W)=\frac{T(1)}{T(W)},
$$

trong đó $T(W)$ là thời gian hoàn thành cùng một workload trên $W$ GPUs.

Scaling efficiency:

$$
E(W)=\frac{S(W)}{W}.
$$

Nếu 4 GPU nhanh gấp 3 lần một GPU, efficiency là $3/4=75\%$.

### 11.2. Strong scaling và weak scaling

- **Strong scaling:** giữ tổng lượng dữ liệu/workload cố định, tăng GPU count và đo thời gian giảm bao nhiêu.
- **Weak scaling:** giữ workload trên mỗi GPU cố định, tăng GPU count và đo tổng throughput/step time.

Hai phép đo trả lời câu hỏi khác nhau. Khi local batch cố định, global batch tăng theo GPU count, đó gần với weak scaling hơn.

### 11.3. Communication overhead

Thời gian một step có thể mô tả gần đúng:

$$
T_{\mathrm{step}}
\approx
T_{\mathrm{compute}}
+
T_{\mathrm{communication}}
-
T_{\mathrm{overlap}}.
$$

Nếu model nhỏ hoặc local batch quá nhỏ, communication có thể chiếm tỷ lệ lớn. Khi đó thêm GPU không giúp tăng tốc tuyến tính.

### 11.4. Stragglers

Một rank chậm hơn có thể khiến các rank khác phải chờ tại collective. Nguyên nhân:
- GPU khác hiệu năng.
- DataLoader bottleneck.
- CPU contention.
- I/O chậm.
- Batch có độ dài biến thiên.
- Một node có network bandwidth thấp.

Cần đo step time theo rank và xác định bottleneck trước khi tăng GPU count.

### 11.5. Cải thiện hiệu năng

- Tăng local batch nếu VRAM cho phép.
- Dùng pin_memory=True và non_blocking=True khi phù hợp.
- Tăng num_workers vừa đủ để DataLoader không làm nghẽn GPU.
- Dùng AMP.
- Tận dụng overlap communication/computation.
- Tránh log và checkpoint từ mọi rank.
- Kiểm tra interconnect và NCCL configuration.
- Profile compute, data loading và collective operations.

Không nên tăng num_workers vô hạn; mỗi rank có DataLoader workers riêng, nên tổng worker processes tăng theo world size.

## 12. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Mọi GPU đọc gần như cùng dữ liệu | Không dùng DistributedSampler đúng cách | Tạo sampler theo rank và world size |
| Các rank bị treo | Một rank lỗi hoặc bỏ collective | Kiểm tra log mọi rank, thứ tự collective và exceptions |
| Loss/weights khác nhau giữa ranks | Optimizer step không đồng bộ hoặc custom update riêng | Đồng bộ control flow và kiểm tra parameter states |
| Metric validation bị cao giả | Sampler padding làm lặp samples | Rank 0 đánh giá toàn tập hoặc dùng sampler không padding |
| Training step không tăng tốc | Communication/DataLoader overhead lớn | Profile, tăng local batch, AMP và kiểm tra network |
| Một GPU sử dụng thấp | DataLoader chậm hoặc rank đang chờ collective | Đo per-rank step time và input pipeline |
| BatchNorm metrics khác nhau | Local batch statistics khác | SyncBatchNorm hoặc GroupNorm/LayerNorm |
| Checkpoint có prefix module. | Lưu ddp_model.state_dict() | Lưu ddp_model.module.state_dict() |
| Chỉ rank 0 chạy optimizer | Hiểu sai DDP update flow | Mọi rank đều gọi optimizer.step() |
| Global batch tính sai | Nhầm local batch với global batch | Dùng $W\times B\times A$ |
| Epoch shuffle lặp lại | Không gọi sampler.set_epoch(epoch) | Gọi ở đầu mỗi epoch |
| NCCL initialization thất bại | CUDA/NCCL/network hoặc rendezvous config | Kiểm tra GPU visibility, rank, address/port và NCCL logs |
| OOM khi tăng GPU | Local batch/model vẫn quá lớn trên mỗi GPU | Giảm local batch, AMP hoặc sharding model |
| Chạy xong nhưng checkpoint không cập nhật | Rank 0 save condition không thỏa | Log validation metric và best checkpoint condition |

## 13. Thiết kế thí nghiệm DDP

### 13.1. Kiểm tra correctness trước speed

Trước khi đo tốc độ:
1. Chạy một GPU baseline.
2. Chạy DDP với 2 GPU và local batch tương ứng.
3. Kiểm tra global batch, sampler và số optimizer steps.
4. So sánh loss/metric theo cùng protocol.
5. Xác nhận weights replicas đồng nhất sau optimizer steps nếu cần.
6. Kiểm tra checkpoint có thể load lại.
7. Sau đó mới tăng GPU count và đo throughput.

Kết quả số học giữa 1 GPU và DDP có thể khác nhẹ do thứ tự phép cộng floating point, kernel hoặc batch size. Cần so sánh trong tolerance hợp lý.

### 13.2. Bảng benchmark mẫu

| GPUs | Local batch/GPU | Accumulation | Global batch | Samples/sec | Step time | Scaling efficiency |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 128 | 1 | 128 | ... | ... | 100% |
| 2 | 128 | 1 | 256 | ... | ... | ... |
| 4 | 128 | 1 | 512 | ... | ... | ... |
| 8 | 128 | 1 | 1024 | ... | ... | ... |

Đây là template để điền kết quả đo thực tế, không phải benchmark giả định. Nếu global batch thay đổi, cần báo rõ vì optimization regime cũng thay đổi.

### 13.3. Metrics cần ghi

- Training/validation loss.
- Task metric như accuracy, F1 hoặc regression error.
- Samples per second.
- Step time và epoch time.
- GPU utilization và peak memory.
- Communication time/overlap nếu profiler hỗ trợ.
- Scaling efficiency.
- Số optimizer updates và global batch.
- Model/data/config versions.

### 13.4. Reproducibility

Lưu:
- PyTorch/CUDA/NCCL versions.
- GPU model và interconnect.
- WORLD_SIZE, batch sizes và accumulation.
- Seed và sampler configuration.
- Model/optimizer/scheduler/AMP states.
- Dataset version và split IDs.
- Launcher command và environment variables quan trọng.

## 14. Checklist triển khai

### Distributed setup
- [ ] Một process được gán đúng một GPU.
- [ ] Dùng LOCAL_RANK để chọn device.
- [ ] Dùng RANK cho logging/checkpoint ownership.
- [ ] Khởi tạo process group đúng backend/rendezvous.
- [ ] Mọi ranks tham gia collective theo cùng thứ tự.

### Data và optimization
- [ ] Dùng DistributedSampler cho training data.
- [ ] Gọi sampler.set_epoch(epoch).
- [ ] Tính đúng global batch size.
- [ ] Bảo đảm local batches và optimizer steps tương thích giữa ranks.
- [ ] Dùng loss scaling đúng khi accumulation hoặc batch không đều.
- [ ] Kiểm tra BatchNorm semantics.

### Checkpoint và evaluation
- [ ] Chỉ rank 0 ghi checkpoint/log thông thường.
- [ ] Lưu ddp_model.module.state_dict().
- [ ] Validation không đếm trùng mẫu.
- [ ] Dùng barrier đúng chỗ nếu rank 0 làm việc riêng.
- [ ] Khôi phục optimizer/scheduler/scaler khi resume cần thiết.
- [ ] Destroy process group khi kết thúc.

### Performance
- [ ] Đo throughput và step time.
- [ ] So strong/weak scaling theo mục tiêu.
- [ ] Profile communication và DataLoader.
- [ ] Thử AMP khi phần cứng hỗ trợ.
- [ ] Báo global batch và compute budget khi so sánh.

## 15. Bài tập tự kiểm tra

### Bài 1 — Tính global batch

Một job có 4 GPU, mỗi GPU xử lý local batch 48 và accumulation factor 2. Tính effective global batch size. Nếu tăng lên 8 GPU và giữ hai thông số còn lại, global batch thay đổi thế nào?

### Bài 2 — Gradient All-Reduce

Có 2 ranks với gradient cục bộ $g_0=[2,4]$ và $g_1=[6,0]$. Nếu DDP lấy trung bình, gradient mỗi rank nhận sau đồng bộ là bao nhiêu?

### Bài 3 — Process identifiers

Trong job 2 nodes × 4 GPUs/node, WORLD_SIZE, LOCAL_RANK và RANK khác nhau như thế nào? Vì sao không dùng global rank trực tiếp làm CUDA device index?

### Bài 4 — DistributedSampler

Một dataset có 1.003 mẫu và world size bằng 4. Nếu sampler dùng drop_last=True, mỗi rank nhận bao nhiêu indices? Nếu drop_last=False, sampler có thể xử lý phần dư ra sao?

### Bài 5 — BatchNorm

Vì sao BatchNorm thông thường trong DDP không tự động dùng statistics của global batch? Nêu hai cách xử lý khi local batch quá nhỏ.

### Bài 6 — Gradient accumulation

Một GPU chỉ đủ local micro-batch 16, muốn effective batch 128 trên 4 GPUs. Cần accumulation factor bao nhiêu? DDP no_sync() nên dùng ở những micro-batches nào?

### Bài 7 — Validation không trùng mẫu

Validation set có 1.001 mẫu, 4 ranks. Vì sao dùng DistributedSampler với padding rồi cộng số đúng/tổng mẫu có thể đếm trùng? Nêu hai cách tránh.

### Bài 8 — Đọc benchmark

Một mô hình chạy 1 GPU đạt 1.000 samples/sec; 4 GPUs đạt 3.000 samples/sec. Tính speedup và scaling efficiency. Nêu hai nguyên nhân khiến efficiency thấp hơn 100%.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** $4\times48\times2=384$. Với 8 GPU, effective batch là $8\times48\times2=768$.

**Bài 2:** Trung bình là $([2,4]+[6,0])/2=[4,2]$. Mọi rank nhận cùng averaged gradient.

**Bài 3:** WORLD_SIZE=8; LOCAL_RANK chạy 0–3 lặp lại trên mỗi node; RANK chạy 0–7 duy nhất toàn job. CUDA device index là cục bộ trên node nên phải dùng local rank.

**Bài 4:** drop_last=True ở sampler bỏ 3 indices để còn 1.000 mẫu, mỗi rank 250. drop_last=False có thể lặp một số indices để đủ 1.004 vị trí, mỗi rank 251.

**Bài 5:** BatchNorm tính statistics từ local mini-batch của từng process; DDP đồng bộ gradients chứ không gộp batch statistics. Có thể dùng SyncBatchNorm hoặc GroupNorm/LayerNorm.

**Bài 6:** $128/(4\times16)=2$, cần accumulation factor 2. Dùng no_sync() ở micro-batch đầu và đồng bộ ở micro-batch cuối của mỗi accumulation group.

**Bài 7:** Padding thêm indices lặp lại để các ranks có shard bằng nhau, nên một số validation samples có thể bị tính nhiều lần. Có thể rank 0 đánh giá toàn bộ set hoặc dùng sampler không padding và reduce đúng counts.

**Bài 8:** Speedup $=3000/1000=3$. Efficiency $=3/4=75\%$. Nguyên nhân có thể là communication overhead, DataLoader bottleneck, GPU imbalance/stragglers hoặc local batch quá nhỏ.

</details>

## 16. Tài liệu tham khảo

- [PyTorch Distributed Overview](https://pytorch.org/docs/stable/distributed.html): process groups, collective communication và distributed training.
- [DistributedDataParallel API](https://pytorch.org/docs/stable/generated/torch.nn.parallel.DistributedDataParallel.html): cách dùng DDP và các tùy chọn đồng bộ.
- [torchrun Elastic Launch](https://pytorch.org/docs/stable/elastic/run.html): khởi chạy processes trên một hoặc nhiều nodes.
- [DistributedSampler API](https://pytorch.org/docs/stable/data.html#torch.utils.data.distributed.DistributedSampler): chia indices giữa các replicas.
- [PyTorch Automatic Mixed Precision](https://pytorch.org/docs/stable/amp.html): autocast và gradient scaling.
- [PyTorch Tuning Guide](https://pytorch.org/tutorials/recipes/recipes/tuning_guide.html): các kỹ thuật cải thiện hiệu năng training.

## Tổng kết

Huấn luyện nhiều GPU với DDP là data parallelism: mỗi rank giữ một bản sao mô hình, xử lý local mini-batch và đồng bộ gradients bằng All-Reduce trước optimizer update. Global batch size phụ thuộc số GPUs, local batch và accumulation factor; việc chia dữ liệu phải dùng sampler phân tán để tránh các ranks xử lý trùng dữ liệu không chủ ý.

Một pipeline DDP đúng cần quản lý process ranks, device assignment, sampler epochs, collective synchronization, checkpoint và validation. Hiệu năng không tăng tuyến tính vô điều kiện vì communication, DataLoader và stragglers có thể trở thành bottleneck. Hãy kiểm tra correctness trước, đo throughput/scaling efficiency trên cùng workload và ghi rõ global batch cùng ngân sách tối ưu khi báo cáo kết quả.

