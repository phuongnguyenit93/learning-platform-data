# Viết training loop với forward, backward và optimizer step

> **Chương:** Quy trình huấn luyện  
> **Mô-đun:** AI_DEEP_LEARNING

Một mạng nơ-ron không tự học chỉ vì đã được định nghĩa bằng các tầng `Linear`, `Conv2d` hay `Transformer`. Để học từ dữ liệu, chương trình phải liên tục **lấy mini-batch, tính dự đoán (forward), tính hàm mất mát (loss), tính gradient (backward) và cập nhật tham số (optimizer step)**. Các bước này liên quan chặt chẽ: đảo thứ tự hoặc bỏ qua một bước có thể khiến mô hình không học, tích lũy gradient sai, hoặc báo cáo metric không đáng tin.

Trong **AI_DEEP_LEARNING**, quy trình này là nền tảng để thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**. Thay đổi kiến trúc hoặc optimizer chỉ có ý nghĩa khi training loop giữ nguyên những điều kiện cần so sánh và có thể kiểm chứng kết quả thực nghiệm.

Bài học sử dụng **PyTorch** và đi từ vòng lặp tối thiểu đến một chương trình phân loại chạy độc lập, sau đó mở rộng sang validation, checkpoint, gradient clipping, accumulation và mixed precision. Các đoạn có ghi **minh họa** là phần mã cần đặt trong chương trình có sẵn biến tương ứng, không phải chương trình độc lập.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác **forward, loss, backward, optimizer step, zero_grad** và vai trò của autograd.
2. Viết vòng lặp huấn luyện PyTorch có đủ các bước và đúng thứ tự.
3. Tách **training** khỏi **validation/test** bằng `model.train()`, `model.eval()` và `torch.inference_mode()`.
4. Tổng hợp loss và metric đúng khi batch cuối nhỏ hơn hoặc kích thước batch thay đổi.
5. Kiểm tra gradient, xác nhận trọng số thay đổi và xử lý lỗi thường gặp.
6. Mở rộng training loop có kiểm soát để dùng clipping, scheduler, accumulation, AMP và checkpoint.

## 1. Một bước huấn luyện thực sự làm gì?

Cho mô hình $f_\theta(x)$ có tập tham số học được $\theta$, dữ liệu `(x,y)` và hàm mất mát $\ell$. Với một mini-batch `B` gồm `m` mẫu, ta thường tối ưu:

$$
\mathcal L_B(\theta)=\frac{1}{m}
\sum_{i\in B}\ell(f_\theta(x_i),y_i).
$$

Các bước logic:

```mermaid
flowchart TD
    A[DataLoader trả mini-batch] --> B[Chuyển tensor lên thiết bị]
    B --> C[Reset gradient của bước mới]
    C --> D[Forward: logits = model(inputs)]
    D --> E[Loss: criterion(logits, targets)]
    E --> F[Backward: loss.backward]
    F --> G[Kiểm tra hoặc clip gradient nếu cần]
    G --> H[optimizer.step: cập nhật trọng số]
    H --> I{Còn batch?}
    I -- Có --> A
    I -- Không --> J[Đánh giá validation và ghi log]
```

Với **SGD thuần**, không momentum hay weight decay, phép cập nhật có dạng:

$$
\theta_{t+1}
=\theta_t-\eta\,\nabla_\theta\mathcal L_B(\theta_t),
$$

trong đó $\eta$ là learning rate. Với AdamW, SGD momentum hoặc các optimizer khác, cách biến gradient thành bước cập nhật khác nhau, nhưng **thứ tự lấy gradient rồi gọi optimizer** vẫn là nguyên tắc chung.

| Bước | API PyTorch điển hình | Kết quả | Điều cần nhớ |
| --- | --- | --- | --- |
| Chuẩn bị | `model.train()` | Bật chế độ train cho module | Tác động tới Dropout, BatchNorm; không phải lệnh bật autograd |
| Reset gradient | `optimizer.zero_grad(set_to_none=True)` | Xóa gradient của các tham số optimizer quản lý | Tránh cộng dồn ngoài ý muốn |
| Forward | `logits = model(x)` | Tensor dự đoán cùng đồ thị autograd | Không gọi `detach()` hoặc `no_grad()` quanh forward cần học |
| Tính loss | `loss = criterion(logits, y)` | Scalar loss liên hệ đến tham số | Chọn hàm loss đúng loại bài toán |
| Backward | `loss.backward()` | Tích lũy gradient vào `Parameter.grad` | Mặc định gradient **cộng dồn** |
| Tùy chọn | `clip_grad_norm_(...)` | Giới hạn gradient nếu cần | Thực hiện trước optimizer step |
| Cập nhật | `optimizer.step()` | Thay đổi tham số theo optimizer | Không tự gọi `backward()` thay cho step |

### 1.1. Đổi chỗ các bước gây chuyện gì?

- `optimizer.step()` **trước** `loss.backward()`: optimizer chưa có gradient của batch mới để cập nhật.
- `optimizer.zero_grad()` **sau backward nhưng trước step**: gradient vừa tính có thể bị xóa.
- Bỏ `zero_grad()` khi không chủ định accumulation: gradient từ các batch tiếp tục cộng vào nhau.
- Forward trong `torch.no_grad()`: thường không xây dựng graph cần thiết để train các tham số.
- Quên `optimizer.step()`: có thể thấy `loss.backward()` hoạt động, nhưng không cập nhật trọng số.
- Gọi `softmax` rồi đưa xác suất vào `CrossEntropyLoss` như logits: thay đổi objective và thường làm training sai.

**Thứ tự reset trước hay sau bước cập nhật?** Có thể reset **ở đầu** mỗi vòng hoặc **sau** mỗi `step`, miễn là nhất quán và không xóa gradient trước lúc optimizer dùng. Trong bài này ta reset ở đầu vòng để dễ theo dõi.

## 2. Ví dụ bằng tay: vì sao backward và step là hai việc khác nhau?

Xét mô hình một tham số $\hat y=wx$ với:

- `x=3`,
- mục tiêu `y=5`,
- trọng số ban đầu `w=2`,
- loss bình phương $L=\frac12(wx-y)^2$,
- learning rate $\eta=0.1$.

**Forward:**

$$
\hat y=2\cdot3=6,\qquad
L=\frac12(6-5)^2=0.5.
$$

**Backward theo quy tắc dây chuyền:**

$$
\frac{\partial L}{\partial w}
=(wx-y)x=(6-5)\cdot3=3.
$$

**Optimizer step với SGD:**

$$
w_{\mathrm{new}}=2-0.1\cdot3=1.7.
$$

Sau cập nhật, dự đoán tại cùng `x` là $1.7\times3=5.1$ và loss còn:

$$
L_{\mathrm{new}}=\frac12(5.1-5)^2=0.005.
$$

Đây là bài toán một bước đơn giản minh họa. Trong mạng thực, optimizer step không bảo đảm loss của **mọi** batch tiếp theo đều giảm; gradient được tính trên một mini-batch, mô hình có thể phi tuyến và optimizer có trạng thái.

Thử đối chiếu với PyTorch:

```python
import torch

w = torch.nn.Parameter(torch.tensor(2.0))
optimizer = torch.optim.SGD([w], lr=0.1)
x = torch.tensor(3.0)
y = torch.tensor(5.0)

optimizer.zero_grad(set_to_none=True)
prediction = w * x                     # forward
loss = 0.5 * (prediction - y).square()  # scalar loss
loss.backward()                        # tính dL/dw
print("gradient:", w.grad.item())      # 3.0
optimizer.step()                       # cập nhật tham số
print("w mới:", w.item())             # xấp xỉ 1.7
```

**Backward không trực tiếp sửa `w`:** nó tính và cộng gradient vào `w.grad`. **Optimizer step mới áp dụng quy tắc tối ưu hóa lên `w`.**

## 3. Các thành phần phải chuẩn bị trước vòng lặp

Một training loop có năm nhóm đầu vào chính:

1. **Dataset/DataLoader:** biến dữ liệu và nhãn thành các mini-batch.
2. **Model:** định nghĩa `forward` và giữ các `nn.Parameter`.
3. **Loss function:** so sánh dự đoán với nhãn theo mục tiêu.
4. **Optimizer:** giữ tham chiếu tới các tham số cần tối ưu, cấu hình learning rate và trạng thái.
5. **Device và cấu hình thực nghiệm:** CPU/GPU, seed, số epoch, batch size, tiền xử lý, lịch learning rate và nơi lưu kết quả.

Không nên trộn toàn bộ thành một hàm khó kiểm thử. Tối thiểu, tách **khởi tạo dữ liệu**, **khởi tạo model/optimizer**, **huấn luyện một epoch** và **đánh giá một epoch**.

### 3.1. Shape của input, output và target

Đối với phân loại nhiều lớp loại trừ nhau:

| Tensor | Shape | Dtype thường dùng | Ý nghĩa |
| --- | --- | --- | --- |
| `inputs` | `[B,F]` hoặc `[B,C,H,W]` | Float | Feature hoặc ảnh |
| `logits` | `[B,K]` | Float | Điểm số chưa qua softmax |
| `targets` | `[B]` | `torch.long` | Chỉ số lớp từ 0 tới `K-1` |
| `loss` | Scalar | Float | Giá trị mất mát trên batch |

Ví dụ:

```python
logits = torch.tensor([
    [2.0, 0.0, -1.0],
    [0.2, 0.5, 1.4],
])
targets = torch.tensor([0, 2], dtype=torch.long)
loss = torch.nn.functional.cross_entropy(logits, targets)
```

**Không gọi `softmax` trước `CrossEntropyLoss`**: hàm này đã tích hợp `log_softmax` và negative log-likelihood một cách ổn định số học. Nếu là **multi-label**, thường dùng nhiều logit độc lập cùng `BCEWithLogitsLoss`; nếu dự báo giá trị liên tục, thường dùng loss hồi quy như MSE/MAE/Huber.

### 3.2. Chọn device và chuyển tensor nhất quán

```python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device)
inputs = inputs.to(device)
targets = targets.to(device)
```

Model, inputs và targets dùng trong cùng phép tính phải ở device tương thích. `torch.cuda.is_available()` chỉ kiểm tra CUDA; nếu có thiết bị tăng tốc khác (ví dụ Apple Silicon/MPS), cần thêm nhánh lựa chọn thiết bị phù hợp với hệ thống.

Hoàn thiện kiến trúc và chuyển model lên thiết bị mong muốn **trước khi tạo optimizer** là cách tổ chức dễ kiểm soát tham số và trạng thái optimizer.

## 4. Chương trình PyTorch tự chứa: phân loại ba lớp

Ví dụ dưới đây tạo dữ liệu tổng hợp sáu đặc trưng, ba lớp; chia train/validation cố định, dùng mạng MLP nhỏ, AdamW và cross-entropy. Dữ liệu được tạo theo một “quy tắc” tuyến tính có nhiễu, vì vậy model có tín hiệu để học. Đây là **ví dụ kỹ thuật**, không phải đánh giá trên bộ dữ liệu thực và không có ý nghĩa suy luận về chất lượng triển khai.

### 4.1. Tạo DataLoader và mô hình

```python
import random
import numpy as np
import torch
from torch import nn
from torch.utils.data import TensorDataset, DataLoader
import torch.nn.functional as F

SEED = 42
random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

# Tạo dữ liệu tổng hợp độc lập với mô hình đang huấn luyện.
generator = torch.Generator().manual_seed(SEED)
n_samples, n_features, n_classes = 240, 6, 3
features = torch.randn(n_samples, n_features, generator=generator)
teacher = torch.randn(n_features, n_classes, generator=generator)
noise = 0.1 * torch.randn(n_samples, n_classes, generator=generator)
labels = (features @ teacher + noise).argmax(dim=1).long()

# Chỉ một lần chia cố định cho ví dụ: 192 train, 48 validation.
permutation = torch.randperm(n_samples, generator=generator)
train_ids, val_ids = permutation[:192], permutation[192:]

train_dataset = TensorDataset(features[train_ids], labels[train_ids])
val_dataset = TensorDataset(features[val_ids], labels[val_ids])

train_loader = DataLoader(
    train_dataset,
    batch_size=32,
    shuffle=True,
    num_workers=0,  # Dễ chạy/gỡ lỗi trên CPU và Windows.
    generator=torch.Generator().manual_seed(SEED),
)
val_loader = DataLoader(
    val_dataset,
    batch_size=32,
    shuffle=False,
    num_workers=0,
)

class SmallMLP(nn.Module):
    def __init__(self):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(n_features, 32),
            nn.ReLU(),
            nn.Linear(32, n_classes),
        )

    def forward(self, x):
        return self.layers(x)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = SmallMLP().to(device)
optimizer = torch.optim.AdamW(model.parameters(), lr=0.01, weight_decay=0.01)
```

**Tại sao có tập validation riêng?** Để đo hiệu năng trên các mẫu không dùng cập nhật trọng số. Trong quy trình nghiên cứu đầy đủ cần thêm tập test độc lập để báo cáo kết quả cuối sau khi chọn kiến trúc và siêu tham số trên validation.

### 4.2. Huấn luyện đúng một epoch

```python
def train_one_epoch(model, loader, optimizer, device):
    model.train()
    total_loss = 0.0
    total_correct = 0
    total_examples = 0

    for inputs, targets in loader:
        inputs = inputs.to(device)
        targets = targets.to(device)

        # 1. Reset gradient của optimizer trước batch mới.
        optimizer.zero_grad(set_to_none=True)

        # 2. Forward + loss: KHÔNG no_grad / detach tại đây.
        logits = model(inputs)
        loss = F.cross_entropy(logits, targets)

        # 3. Backward: tính gradient tham số.
        loss.backward()

        # 4. Optimizer step: cập nhật trọng số.
        optimizer.step()

        # 5. Ghi thống kê. Không tạo thêm graph cho metric.
        batch_size = targets.size(0)
        total_loss += loss.detach().item() * batch_size
        with torch.no_grad():
            predicted = logits.argmax(dim=1)
            total_correct += (predicted == targets).sum().item()
        total_examples += batch_size

    if total_examples == 0:
        raise ValueError("Train loader không có mẫu")

    return {
        "loss": total_loss / total_examples,
        "accuracy": total_correct / total_examples,
    }
```

Mỗi `epoch` ở đây là một lần duyệt hết dữ liệu mà `train_loader` cung cấp trong epoch đó. Vì `shuffle=True`, thứ tự mẫu thay đổi giữa các lần duyệt, nhưng bản thân `shuffle` không thay đổi thành phần tập train.

Tại sao thống kê `loss` nhân với `batch_size`? `F.cross_entropy` mặc định trả **mean theo mẫu** trong thiết lập phân loại không có trọng số/ignore index này. Nhân với số mẫu rồi chia tổng số mẫu cho ta **mean có trọng số đúng** khi batch cuối nhỏ hơn. Lấy trung bình đơn giản các giá trị loss theo batch sẽ làm batch cuối ít mẫu có trọng số bằng batch đầy.

Lưu ý `accuracy` được tính từ logits **trước `optimizer.step()`** của batch hiện tại. Đó là metric mô tả dự đoán của các trạng thái mô hình trong khi train, **không phải accuracy của đúng một checkpoint duy nhất**. Để so sánh checkpoint ổn định, dùng đánh giá riêng sau epoch.

### 4.3. Đánh giá validation, không cập nhật tham số

```python
@torch.inference_mode()
def evaluate(model, loader, device):
    model.eval()
    total_loss = 0.0
    total_correct = 0
    total_examples = 0

    for inputs, targets in loader:
        inputs = inputs.to(device)
        targets = targets.to(device)

        logits = model(inputs)
        loss = F.cross_entropy(logits, targets)

        batch_size = targets.size(0)
        total_loss += loss.item() * batch_size
        total_correct += (logits.argmax(1) == targets).sum().item()
        total_examples += batch_size

    if total_examples == 0:
        raise ValueError("Validation loader không có mẫu")

    return {
        "loss": total_loss / total_examples,
        "accuracy": total_correct / total_examples,
    }
```

**`model.eval()` và `torch.inference_mode()` không giống nhau**:

- `eval()` đổi hành vi của các module phụ thuộc train/eval (ví dụ Dropout ngừng ngẫu nhiên, BatchNorm dùng running statistics), nhưng **không tự tắt autograd**.
- `inference_mode()` tắt theo dõi gradient và các overhead autograd tương ứng khi suy luận; không tự chuyển model sang eval.
- Với validation thông thường, dùng **cả hai**. `torch.no_grad()` cũng phù hợp khi cần tắt gradient; `inference_mode()` có hạn chế hơn nếu định tái sử dụng tensor sinh ra trong vùng này cho phép tính cần autograd về sau.

### 4.4. Chạy nhiều epoch

```python
epochs = 12
history = []

for epoch in range(1, epochs + 1):
    train_stats = train_one_epoch(model, train_loader, optimizer, device)
    val_stats = evaluate(model, val_loader, device)

    row = {
        "epoch": epoch,
        "train_loss": train_stats["loss"],
        "train_accuracy": train_stats["accuracy"],
        "val_loss": val_stats["loss"],
        "val_accuracy": val_stats["accuracy"],
    }
    history.append(row)
    print(
        f"epoch={epoch:02d} "
        f"train_loss={row['train_loss']:.4f} "
        f"train_acc={row['train_accuracy']:.3f} "
        f"val_loss={row['val_loss']:.4f} "
        f"val_acc={row['val_accuracy']:.3f}"
    )
```

Các đoạn từ mục **4.1 đến 4.4**, chạy nối tiếp trong cùng phiên Python sau khi cài PyTorch và NumPy tương thích, tạo thành **một ví dụ thực hành hoàn chỉnh**. Chương trình không mặc định lưu checkpoint hay đọc dữ liệu ngoài; đó là những chức năng mở rộng bên dưới.

**Kỳ vọng:** Với dữ liệu tổng hợp có quy luật, train loss nhìn chung có cơ hội giảm qua nhiều epoch. Không cam kết một bộ số cuối cụ thể: kết quả còn tùy phiên bản, thiết bị và tính ngẫu nhiên của các phép toán.

## 5. Gradient trong autograd được quản lý như thế nào?

### 5.1. `backward()` cộng vào `.grad`

```python
import torch

w = nn.Parameter(torch.tensor([2.0]))
x = torch.tensor([3.0])

loss = (w * x).square().sum()  # 9*w^2
loss.backward()
print(w.grad)                 # tensor([36.]) tại w=2

loss2 = (w * x).square().sum()
loss2.backward()
print(w.grad)                 # tensor([72.]) vì CỘNG thêm 36

w.grad = None                 # Reset để minh họa; với model thường dùng zero_grad
```

Vì mỗi lần backward tính đạo hàm của `9w^2` là `18w=36` tại `w=2`, hai lần backward từ hai graph độc lập sẽ cộng hai gradient lại thành 72. Đây là cơ chế cần cho **gradient accumulation**, nhưng là lỗi nếu bạn không chủ định.

### 5.2. `None` không đồng nghĩa gradient bằng 0

`optimizer.zero_grad(set_to_none=True)` đặt gradient về `None` trước bước mới. Sau `backward()`:

- `p.grad is None`: không có tensor gradient được tích lũy cho `p` ở bước này; có thể do tham số không được dùng, freeze, detach hoặc sai đường graph.
- `p.grad` là tensor toàn 0: có tensor gradient nhưng giá trị hiện tại bằng 0.
- `p.grad` khác 0 nhưng trọng số không đổi: có thể tham số thiếu trong optimizer, learning rate bằng 0, chưa gọi step, AMP skip hoặc thay đổi quá nhỏ.

Vì optimizer chỉ quản lý các tham số được đưa vào param groups, `optimizer.zero_grad()` **không nhất thiết xóa gradient của một tham số model bị bỏ sót**. Khi chẩn đoán toàn bộ mô hình, có thể dùng `model.zero_grad(set_to_none=True)` trước forward để quan sát trạng thái sạch của mọi tham số được đăng ký.

### 5.3. Đồ thị động và loss có liên hệ gradient

Trong PyTorch, autograd ghi lại các phép toán trên tensor cần gradient trong forward rồi tính đạo hàm ngược qua graph tương ứng. Sau `loss.backward()`, graph trung gian thông thường được giải phóng khi không cần giữ lại. Để huấn luyện batch mới, hãy tạo **forward mới**, thay vì cố backward nhiều lần trên cùng graph mà không hiểu chi phí.

Một số lỗi gây ngắt graph:

```python
# Tránh kiểu tính loss này nếu cần gradient về model:
logits = model(inputs)
value = logits.detach().mean()
# loss = (value - 1.0).square()
# loss.backward()  # Nếu loss hoàn toàn tách graph, sẽ lỗi.

# Cách đúng nếu muốn tối ưu trực tiếp đại lượng đó:
logits = model(inputs)
loss = (logits.mean() - 1.0).square()
loss.backward()
```

Ví dụ loss ở đây chỉ minh họa **đường gradient**; trong phân loại thực tế hãy dùng mục tiêu phù hợp với nhãn, không tùy ý tối ưu trung bình logits. Tránh chuyển tensor sang `.item()` hoặc NumPy rồi tạo tensor mới cho loss nếu muốn giữ gradient.

## 6. Kiểm tra training loop trước khi chạy lâu

### 6.1. Assertions về shape, dtype và loss

Với phân loại nhiều lớp:

```python
def check_batch(inputs, targets, model):
    logits = model(inputs)
    assert logits.ndim == 2                 # [B, K]
    assert targets.ndim == 1                # [B]
    assert logits.shape[0] == targets.shape[0]
    assert targets.dtype == torch.long
    assert logits.shape[1] >= 2
    assert bool(torch.isfinite(logits).all().item())
    assert bool(((targets >= 0) & (targets < logits.shape[1])).all().item())
    loss = F.cross_entropy(logits, targets)
    assert bool(torch.isfinite(loss).item())
    return loss
```

Hàm trên giả định input, target, model đã ở cùng device và batch có ít nhất một mẫu. Nó phục vụ gỡ lỗi trên batch nhỏ; không nên giữ mọi phép đồng bộ GPU từ `.item()` trong đường chạy production nếu ảnh hưởng throughput.

### 6.2. Đo norm gradient và cập nhật trọng số

Đừng chỉ nhìn loss. Một tham số có thể được dùng trong forward nhưng **không nằm trong optimizer**; hoặc gradient có thể là `None`.

```python
model.train()
inputs, targets = next(iter(train_loader))
inputs, targets = inputs.to(device), targets.to(device)

before = {
    name: p.detach().clone()
    for name, p in model.named_parameters()
}
optimizer.zero_grad(set_to_none=True)
loss = F.cross_entropy(model(inputs), targets)
loss.backward()

for name, p in model.named_parameters():
    grad_norm = None if p.grad is None else p.grad.detach().norm().item()
    print("trước step:", name, "grad_norm:", grad_norm)

optimizer.step()

for name, p in model.named_parameters():
    delta = (p.detach() - before[name]).norm().item()
    print("sau step:", name, "update_norm:", delta)
```

Đoạn trên dùng lại `model`, `optimizer`, `train_loader` và `device` của mục 4 và **thực hiện thêm một bước cập nhật**, không chỉ đọc trạng thái. Hãy đặt nó tại một bước debug có chủ đích, tránh làm thay đổi run đang so sánh. Không kỳ vọng mọi tham số đều có update norm khác 0 trên mọi batch: có thể có freeze, nhánh không dùng hoặc gradient triệt tiêu.

Để phát hiện tham số không nằm trong optimizer:

```python
optimizer_ids = {
    id(p)
    for group in optimizer.param_groups
    for p in group["params"]
}

for name, p in model.named_parameters():
    if p.requires_grad and id(p) not in optimizer_ids:
        print("Thiếu trong optimizer:", name)
```

### 6.3. Kiểm tra mô hình có thể overfit một batch nhỏ

Một bài kiểm tra phổ biến là dùng **một batch ít mẫu, nhãn đã xác minh**, huấn luyện lặp lại và xem loss có giảm không. Nếu không, hãy kiểm tra learning rate, gradient, loss, mask, nhãn và năng lực mô hình. Đây là phép debug, **không đo khả năng tổng quát hóa**; mô hình quá khớp batch nhỏ thành công vẫn có thể thất bại trên validation/test.

## 7. Training và validation không dùng chung hành vi

Hai giai đoạn có mục tiêu khác nhau:

| Khía cạnh | Training | Validation |
| --- | --- | --- |
| Model mode | `model.train()` | `model.eval()` |
| Theo dõi gradient | Bật mặc định ở vùng train | Tắt bằng `inference_mode()` hoặc `no_grad()` |
| Tính loss | Có | Có, chỉ để đo |
| `loss.backward()` | Có | Không |
| `optimizer.step()` | Có | Không |
| Augmentation ngẫu nhiên | Có nếu giữ nguyên nhãn | Thường không; preprocessing xác định |
| Chức năng | Tối ưu tham số | Chọn mô hình, phát hiện quá khớp |

Không dùng tập validation để tính gradient cập nhật trọng số. Nếu thường xuyên điều chỉnh siêu tham số theo validation, tập này tham gia **quá trình lựa chọn mô hình**; cần một tập test cuối độc lập để ước lượng hiệu năng tổng quát hóa.

### 7.1. Tổng hợp metric theo đúng mẫu số

Trong ví dụ mục 4, loss là **mean trên các mẫu không có trọng số**, nên:

$$
\overline{\mathcal L}
=\frac{\sum_b m_b \mathcal L_b}{\sum_b m_b},
\qquad
\mathrm{accuracy}
=\frac{\sum_b n_b^{\mathrm{correct}}}{\sum_b m_b}.
$$

`m_b` là số mẫu batch `b`; $\mathcal L_b$ là mean loss batch. Cách tính này tránh cho batch cuối nhỏ hơn trọng số ngang batch đầy. Khi bài toán dùng **mask cho token/pixel**, `reduction="mean"` hoặc class weights, đơn vị mẫu số có thể là số **token/pixel hợp lệ** hoặc tổng trọng số; cần lấy đúng **tổng tử số/tổng mẫu số** theo định nghĩa loss, không áp công thức số mẫu một cách máy móc.

### 7.2. Đừng so loss của hai định nghĩa khác nhau

Ví dụ, train với label smoothing có loss trên **nhãn mềm**, còn validation với nhãn cứng có cross-entropy khác. Hai giá trị này đo những mục tiêu khác nhau. Cũng không thể so trực tiếp một run dùng MSE với run dùng Huber mà chỉ dựa vào con số loss. Hãy chọn metric đánh giá thống nhất để so sánh thực nghiệm.

## 8. Lưu checkpoint và chọn mô hình theo validation

Mục tiêu checkpoint là lưu mô hình có thể được nạp lại và giải thích bằng config, dữ liệu, epoch và optimizer. Có ít nhất hai nhu cầu:

- **Best model cho suy luận/đánh giá:** lưu `model.state_dict()` của epoch có validation metric tốt nhất.
- **Resume training:** ngoài model state, còn cần optimizer state, scheduler state nếu có, epoch/global step, trạng thái AMP scaler và RNG/sampler khi yêu cầu tái lập sát.

Ví dụ chọn checkpoint tốt nhất theo **validation loss thấp nhất**:

```python
from pathlib import Path

checkpoint_dir = Path("runs/toy_mlp")
checkpoint_dir.mkdir(parents=True, exist_ok=True)
best_path = checkpoint_dir / "best_model.pt"

best_val_loss = float("inf")

for epoch in range(1, 13):
    train_stats = train_one_epoch(model, train_loader, optimizer, device)
    val_stats = evaluate(model, val_loader, device)

    if val_stats["loss"] < best_val_loss:
        best_val_loss = val_stats["loss"]
        torch.save(
            {
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "optimizer_state_dict": optimizer.state_dict(),
                "val_loss": best_val_loss,
                "seed": SEED,
            },
            best_path,
        )
```

**Lưu ý:** Đây là **ví dụ thứ hai về vòng epoch**. Nếu chạy nối tiếp ngay sau mục 4.4, nó tiếp tục train model đã qua 12 epoch; để thử từ đầu, tạo lại model và optimizer từ seed/khởi tạo đã chốt rồi chạy **một trong hai** vòng. Tránh chạy cả hai mà tưởng rằng chúng cùng mô tả một run ban đầu.

Để nạp model cho suy luận, cần xây đúng kiến trúc trước và chỉ nạp tệp checkpoint đáng tin cậy:

```python
# Ví dụ khi đã khởi tạo model tương thích và chọn đúng device.
checkpoint = torch.load(
    best_path, map_location=device, weights_only=True
)
model.load_state_dict(checkpoint["model_state_dict"])
model.eval()
```

API `weights_only` và hành vi serialization thay đổi theo phiên bản PyTorch; cần kiểm tra phiên bản triển khai. Chỉ nạp checkpoint từ nguồn đáng tin cậy. Trong môi trường chạy thật, checkpoint nên ghi an toàn để tránh tệp dở dang, đặt trong **run ID riêng** và lưu thêm phiên bản dataset, commit, cấu hình và cách preprocessing.

## 9. Mở rộng vòng train: gradient clipping

Gradient có norm quá lớn có thể khiến bước cập nhật bất ổn ở một số kiến trúc (như RNN sâu/chuỗi dài). Có thể thử clipping:

```python
optimizer.zero_grad(set_to_none=True)
logits = model(inputs)
loss = F.cross_entropy(logits, targets)
loss.backward()

total_norm_before_clip = torch.nn.utils.clip_grad_norm_(
    model.parameters(),
    max_norm=1.0,
)
optimizer.step()
```

`clip_grad_norm_` hoạt động trên gradient hiện có và trả norm trước khi clip (theo API thông thường). Nó không **bảo đảm** mô hình tốt hơn; chọn `max_norm` là một siêu tham số cần thử nghiệm. Nếu số tham số rất lớn hoặc chia nhiều optimizer, hãy xác định tập tham số được clip đúng theo mục tiêu.

Không gọi clipping **trước backward** vì chưa có gradient của batch. Khi dùng AMP với gradient scaling, phải **unscale gradient trước khi clip**.

## 10. Gradient accumulation và batch hiệu dụng

Khi GPU không đủ bộ nhớ cho một batch lớn, có thể cộng dồn gradient qua nhiều **micro-batch** và chỉ gọi `optimizer.step()` sau một nhóm.

Nếu có `M` micro-batch mỗi nhóm, cùng số mẫu và loss đã là mean mỗi micro-batch, có thể dùng:

```python
accumulation_steps = 4
optimizer.zero_grad(set_to_none=True)

for micro_step, (inputs, targets) in enumerate(train_loader, start=1):
    inputs, targets = inputs.to(device), targets.to(device)
    loss = F.cross_entropy(model(inputs), targets)
    (loss / accumulation_steps).backward()

    if micro_step % accumulation_steps == 0:
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
```

**Đoạn trên chỉ minh họa cơ chế**; nó chưa xử lý nhóm micro-batch cuối nếu số batch không chia hết cho 4 và chỉ tương đương lấy trung bình trên batch gộp khi quy ước chia loss phù hợp. Nếu batch cuối hoặc số token hợp lệ khác nhau, chia đều cho `accumulation_steps` có thể làm sai trọng số mẫu/token.

Một biến thể **chuẩn hóa theo số mẫu đúng cả ở nhóm cuối** dùng gom từng nhóm micro-batch:

```python
from itertools import islice

model.train()
accumulation_steps = 4
batch_iterator = iter(train_loader)

while True:
    microbatches = list(islice(batch_iterator, accumulation_steps))
    if not microbatches:
        break

    total_examples = sum(y.numel() for _, y in microbatches)
    optimizer.zero_grad(set_to_none=True)

    for x, y in microbatches:
        x, y = x.to(device), y.to(device)
        loss_sum = F.cross_entropy(model(x), y, reduction="sum")
        (loss_sum / total_examples).backward()

    optimizer.step()
```

Với **loss tổng qua mẫu độc lập**, gradient được cộng theo tổng loss chia tổng mẫu; đây là cách duy trì hệ số đúng dù micro-batch có kích thước khác nhau. Nó **không nhất thiết tương đương toán học** với chạy một batch lớn nếu mô hình có BatchNorm, dropout ngẫu nhiên hoặc phép tính liên mẫu; đồng thời gom trước micro-batch làm tăng RAM CPU.

Nếu dùng batch biến độ dài cho văn bản/âm thanh hoặc segmentation, mẫu số thường là **số token/pixel hợp lệ**, không phải mặc định số câu/ảnh. Hãy xác định rõ đơn vị loss và quy tắc reduction.

## 11. Mixed precision (AMP) trong training loop

Mixed precision có thể tăng throughput và giảm bộ nhớ trên một số GPU, nhưng việc tính toán FP16 có thể bị tràn số hoặc underflow. Khi dùng **gradient scaling** cho FP16, thứ tự thông dụng là:

```text
optimizer.zero_grad()
with autocast:
    logits = model(inputs)
    loss = criterion(logits, targets)
scaler.scale(loss).backward()
scaler.unscale_(optimizer)      # Nếu cần clipping/kiểm tra unscaled grad
clip_grad_norm_(...)           # Tùy chọn
scaler.step(optimizer)         # Có thể skip step khi thấy inf/nan
scaler.update()
```

Ví dụ PyTorch cho thiết bị CUDA và FP16 (đặt trong vòng train có `model`, `optimizer`, `inputs`, `targets` ở CUDA):

```python
scaler = torch.amp.GradScaler("cuda")

optimizer.zero_grad(set_to_none=True)
with torch.autocast(device_type="cuda", dtype=torch.float16):
    logits = model(inputs)
    loss = F.cross_entropy(logits, targets)

scaler.scale(loss).backward()
scaler.unscale_(optimizer)
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
scaler.step(optimizer)
scaler.update()
```

Ví dụ này **không chạy trên CPU nếu không thay thiết lập thiết bị**. API `torch.amp.GradScaler` và hỗ trợ kiểu dữ liệu phụ thuộc phiên bản PyTorch/thiết bị. Với **BF16**, nhiều môi trường không cần gradient scaling như FP16. Nếu `GradScaler` phát hiện gradient không hữu hạn, `scaler.step(optimizer)` có thể **không thực hiện optimizer step**; đây là hành vi bảo vệ, không tự động là lỗi thiếu optimizer.

Khi kết hợp AMP với **gradient accumulation**, không được unscale/update scaler ở mỗi micro-batch nếu đang gom cùng một bước optimizer; cần tổ chức unscale, clip, step và update ở ranh giới **bước cập nhật thực sự**.

## 12. Learning-rate scheduler nằm ở đâu?

Scheduler thay đổi learning rate trong quá trình train. Có loại theo **epoch** và loại theo **optimizer step**; phải tuân theo hợp đồng của lịch dùng.

Ví dụ lịch giảm learning rate mỗi epoch:

```python
optimizer = torch.optim.AdamW(model.parameters(), lr=0.01)
scheduler = torch.optim.lr_scheduler.StepLR(
    optimizer, step_size=5, gamma=0.5
)

for epoch in range(1, 11):
    train_stats = train_one_epoch(model, train_loader, optimizer, device)
    val_stats = evaluate(model, val_loader, device)
    scheduler.step()  # Sau epoch theo lịch StepLR này
    print(epoch, optimizer.param_groups[0]["lr"])
```

Trích đoạn này là **một vòng huấn luyện thay thế**, không chạy tiếp một cách vô tình nếu đang so sánh với run khác. Với warmup/cosine theo optimizer step hoặc `OneCycleLR`, scheduler thường được gọi ở **mỗi bước optimizer**, không phải mỗi epoch. Khi gradient accumulation hay AMP skip xảy ra, cần tính số bước thực sự để tránh lịch bị lệch.

Nếu optimizer có nhiều `param_groups`, phải ghi **learning rate hiện tại của từng group**. `optimizer.defaults["lr"]` không phản ánh các giá trị được override và thay đổi bởi scheduler.

## 13. Huấn luyện trên nhiều thiết bị và các vòng lặp phức tạp

Với **DistributedDataParallel (DDP)**, mỗi rank chạy forward/backward trên phần dữ liệu riêng và đồng bộ gradient theo cơ chế của framework. Training loop vẫn gồm forward → loss → backward → step, nhưng cần:

- Shard dữ liệu đúng theo rank; với `DistributedSampler`, thường gọi `set_epoch(epoch)` để thay shuffle giữa các epoch.
- Bảo đảm các rank đồng bộ số bước khi kiến trúc/gradient reduction yêu cầu.
- Tổng hợp metric bằng **tổng tử số và mẫu số** trên các rank, không trung bình accuracy/loss của các rank bất kể kích thước.
- Xem xét sampler có thể thêm index lặp để chia đều và xử lý chúng khi báo cáo metric validation/test.
- Khi gradient accumulation, dùng cơ chế đồng bộ phù hợp (ví dụ `no_sync` khi thích hợp), không tùy ý bỏ đồng bộ.

Với mô hình nhiều đầu ra hoặc graph có nhánh điều kiện, không phải tham số nào cũng được dùng ở mọi batch. `p.grad is None` ở một nhánh không tham gia loss có thể là chủ ý. Phân biệt **tham số không có gradient**, **gradient bằng 0**, và **có gradient nhưng thiếu trong optimizer** trước khi sửa.

## 14. Những lỗi thường gặp khi viết training loop

| Hiện tượng | Nguyên nhân thường gặp | Cách xác minh / sửa |
| --- | --- | --- |
| Loss in ra nhưng trọng số không đổi | Quên `optimizer.step()` hoặc không có gradient | Đo `p.grad` và snapshot tham số trước/sau step |
| Loss tăng mạnh/NaN | Learning rate quá lớn, dữ liệu không hữu hạn, gradient explode, AMP | Kiểm tra `torch.isfinite`, norm và thang loss |
| Gradient tích lũy không chủ đích | Quên `zero_grad()` giữa các bước optimizer | Đọc lại thứ tự reset → forward → backward → step |
| Lỗi “does not require grad” | Forward/loss chạy trong `no_grad`, `detach` hoặc tạo tensor mới ngắt graph | Kiểm tra `loss.requires_grad` và `grad_fn` |
| Accuracy train cao, validation thấp | Quá khớp, leakage, chế độ eval sai hoặc phân phối khác | Kiểm tra split, augmentation, `train()/eval()` |
| Validation metric dao động lạ | Quên `eval()`, dropout/BatchNorm còn ở train | Chuyển `model.eval()`, dùng `inference_mode()` |
| GPU báo tensors on different devices | Model/input/target ở các device khác nhau | Kiểm tra `.device` trước forward |
| CrossEntropyLoss không hội tụ | Truyền xác suất sau softmax, target sai shape/dtype | Dùng logits `[B,K]` và labels `long` `[B]` |
| Metric lệch ở batch cuối | Lấy trung bình các mean batch không trọng số | Gộp tử số và mẫu số theo số mẫu/token |
| Head mới không học | Head được thay sau khi tạo optimizer | So `id(p)` trong `param_groups` |
| Lặp backward lỗi graph freed | Dùng lại cùng loss/graph thay vì forward mới | Forward mới cho mỗi batch; không giữ graph vô cớ |
| Accumulation thiếu update cuối epoch | Số micro-batch không chia hết bước tích lũy | Xử lý phần dư, chuẩn hóa loss đúng |
| Scheduler giảm LR sai thời điểm | Gọi `scheduler.step()` ở sai ranh giới | Chốt lịch theo epoch/optimizer step, log LR |
| AMP có gradient nhưng không update | Scaler skip khi overflow | Kiểm tra finite gradient và trạng thái scaler |
| Resume train không giống ban đầu | Chỉ lưu model, thiếu optimizer/scheduler/RNG | Lưu trạng thái đầy đủ và metadata |

### 14.1. Checklist trước một run dài

1. **Dữ liệu:** train/validation/test tách đúng; nhãn, shape, dtype, chuẩn hóa và mask hợp lệ.
2. **Model:** số lớp/output đúng, model ở device chính xác, tất cả tham số dự kiến học có `requires_grad=True`.
3. **Optimizer:** mọi tham số trainable có chủ đích đều thuộc optimizer một lần, learning rate/weight decay phù hợp.
4. **Forward/loss:** batch nhỏ cho output và loss hữu hạn, loss còn liên hệ autograd.
5. **Backward:** `.grad` xuất hiện ở những tầng dự kiến, norm hữu hạn.
6. **Step:** snapshot chứng minh tham số có thay đổi sau cập nhật phù hợp.
7. **Validation:** không backward/step; `model.eval()` và tắt autograd.
8. **Metric:** tổng hợp đúng đơn vị mẫu/token, không trộn train metric với checkpoint metric.
9. **Logging:** lưu epoch/step, loss, metric, learning rate hiện tại và thời điểm.
10. **Reproducibility:** ghi seed, code commit, config, phiên bản dữ liệu, môi trường và checkpoint/run ID.

## 15. Bài tập thực hành

### Bài 1 — Sắp xếp lệnh train

Cho các thao tác bị xáo:

```python
A = "optimizer.step()"
B = "loss = criterion(model(inputs), targets)"
C = "optimizer.zero_grad(set_to_none=True)"
D = "loss.backward()"
```

Hãy sắp thứ tự thành một bước train bình thường, giải thích ngắn gọn tác dụng từng bước và dự đoán điều gì xảy ra nếu thực hiện `zero_grad` sau `backward` nhưng trước `step`.

### Bài 2 — Tính gradient thủ công

Với $\hat y=wx$, `w=1`, `x=2`, `y=4`, $L=\frac12(wx-y)^2$ và `lr=0.25`, hãy tính dự đoán, loss, gradient `dL/dw` và trọng số sau SGD step. Kiểm tra loss mới trên cùng mẫu.

### Bài 3 — Vì sao metric tổng hợp bị sai?

Hai batch validation:

| Batch | Số mẫu | Số dự đoán đúng | Mean loss |
| --- | ---: | ---: | ---: |
| 1 | 32 | 24 | 0,50 |
| 2 | 8 | 8 | 0,25 |

Hãy tính accuracy chung và mean loss chung theo số mẫu. So với cách lấy trung bình hai giá trị accuracy/loss theo batch không trọng số.

### Bài 4 — Phân tích lỗi không học

Đoạn code:

```python
optimizer.zero_grad()
with torch.no_grad():
    logits = model(inputs)
loss = criterion(logits, targets)
loss.backward()
optimizer.step()
```

Vì sao backward không thể cập nhật gradient model theo dự kiến? Cách sửa là gì? `model.train()` có thay thế được `torch.no_grad()` không?

### Bài 5 — Gradient accumulation có phần dư

Có 10 micro-batch, muốn tích lũy tối đa 4 micro-batch trước mỗi optimizer step. Hãy cho biết số lần optimizer step, cách xử lý nhóm cuối và vì sao chia loss cho 4 ở mọi nhóm có thể làm nhóm cuối bị giảm trọng số. Nếu micro-batch có số mẫu khác nhau, nên chuẩn hóa theo đơn vị nào?

### Bài 6 — Tách huấn luyện và đánh giá

Với mạng có Dropout và BatchNorm, hãy nêu sự khác nhau giữa `model.train()`, `model.eval()`, `torch.no_grad()` và `torch.inference_mode()`. Trong validation cần gọi backward hoặc optimizer step không? Tại sao vẫn tính loss validation?

### Bài 7 — Thiết kế thí nghiệm optimizer

Muốn so AdamW và SGD momentum cho cùng CNN phân loại ảnh, hãy xác định các thành phần phải giữ cố định (dữ liệu, kiến trúc, batch, số step, metric) và những cấu hình cần ghi rõ. Nêu cách chọn checkpoint và cách báo cáo kết quả để không quy sai hiệu ứng optimizer cho một thay đổi khác.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** `C → B → D → A`: reset grad, forward/loss, backward, step. Nếu reset giữa backward và step, gradient của batch hiện tại bị xóa, optimizer không còn tín hiệu cập nhật tương ứng.

**Bài 2:** Dự đoán ban đầu `2`, sai số `-2`, loss `2`. Gradient $(wx-y)x=(-2)\cdot2=-4$; $w_{\mathrm{new}}=1-0.25(-4)=2$. Dự đoán mới `4` và loss mới `0`.

**Bài 3:** Tổng đúng `24+8=32` trên `40` mẫu, accuracy `0.8=80%`. Mean loss $(32\cdot0.50+8\cdot0.25)/40=18/40=0.45$. Trung bình accuracy batch không trọng số là `(0.75+1)/2=0.875`; mean loss batch không trọng số là `(0.50+0.25)/2=0.375` — đều không phản ánh đúng toàn tập.

**Bài 4:** `no_grad` tắt theo dõi graph cho forward nên loss có thể không nối tới tham số và backward thường lỗi. Xóa `with torch.no_grad()` quanh forward train. `model.train()` đổi hành vi Dropout/BatchNorm, không tự bật lại autograd đã bị context manager tắt.

**Bài 5:** Có **3** optimizer step tương ứng nhóm `4 + 4 + 2` micro-batch. Phải xử lý nhóm cuối và chuẩn hóa tổng loss theo tổng số mẫu/token hợp lệ của **từng nhóm**; chia cứng cho 4 khiến gradient nhóm 2 micro-batch nhỏ hơn mong đợi. Với token-level loss, nên dùng tổng token hợp lệ thay vì số câu nếu mục tiêu là mean theo token.

**Bài 6:** `train()/eval()` điều khiển hành vi module; `no_grad()/inference_mode()` điều khiển ghi graph (inference mode có hạn chế cao hơn đối với tensor tái dùng trong autograd). Validation dùng eval + tắt gradient, không step; tính loss để đo và chọn checkpoint hoặc phát hiện quá khớp.

**Bài 7:** Giữ cùng dataset/split, preprocessing, kiến trúc, ngân sách optimizer step hoặc epoch được giải thích rõ, điều kiện đánh giá và phần cứng. Ghi riêng LR, momentum/betas, weight decay, scheduler, seed, checkpoint selection và validation metrics. Chọn checkpoint theo validation, test cuối độc lập, so qua nhiều seed nếu có thể.

</details>

## 16. Tài liệu tham khảo

- [PyTorch — A Gentle Introduction to torch.autograd](https://docs.pytorch.org/tutorials/beginner/blitz/autograd_tutorial.html): đồ thị autograd và tính gradient.
- [PyTorch — Optimizing Model Parameters](https://docs.pytorch.org/tutorials/beginner/basics/optimization_tutorial.html): tổng quan training loop, optimizer và scheduler.
- [PyTorch — Module.train / Module.eval](https://docs.pytorch.org/docs/stable/generated/torch.nn.Module.html): các chế độ train/eval của module.
- [PyTorch — inference_mode](https://docs.pytorch.org/docs/stable/generated/torch.autograd.grad_mode.inference_mode.html): tắt tính toán autograd trong suy luận.
- [PyTorch — AMP examples](https://docs.pytorch.org/docs/stable/notes/amp_examples.html): gradient scaling và trình tự AMP.
- [PyTorch — Saving and Loading Models](https://docs.pytorch.org/tutorials/beginner/saving_loading_models.html): checkpoint model và optimizer.

Khi triển khai, tham khảo phiên bản PyTorch đang sử dụng vì giao diện AMP, scheduler và serialization có thể thay đổi. Các ví dụ số học ở đây minh họa nguyên lý, không thay thế benchmark trên tập dữ liệu/thiết bị mục tiêu.

## Tổng kết

Một training loop tin cậy cần thực hiện **reset gradient → forward → loss → backward → optimizer step** đúng thời điểm, rồi **validation trong chế độ eval không cập nhật tham số**. `backward()` tính và tích lũy gradient; `optimizer.step()` mới thay trọng số. `train()/eval()` điều khiển hành vi module, trong khi `no_grad()/inference_mode()` điều khiển autograd — không nên nhầm hai khái niệm.

Khi mở rộng sang gradient clipping, accumulation, AMP hay scheduler, các bước cơ bản không biến mất mà cần được đặt vào đúng ranh giới **optimizer update**. Cuối cùng, hãy kiểm tra batch nhỏ, gradient, thay đổi tham số, cách tổng hợp metric, cấu hình và checkpoint để việc so sánh kiến trúc/hàm tối ưu có cơ sở thực nghiệm và có thể tái lập.
