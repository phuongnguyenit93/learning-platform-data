# Xây dựng mô hình, Dataset và DataLoader trong PyTorch

Trong module **AI_DEEP_LEARNING**, việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị bắt đầu từ một luồng dữ liệu đúng: **đọc dữ liệu → tổ chức mẫu → tạo mini-batch → chạy mô hình → tính loss → cập nhật tham số → đánh giá**. PyTorch tách các trách nhiệm này thành những thành phần rõ ràng: `torch.utils.data.Dataset` biểu diễn cách truy cập mẫu; `torch.utils.data.DataLoader` tổ chức việc lấy và ghép mẫu thành batch; `torch.nn.Module` định nghĩa phép tính và tham số của mô hình.

Bài này xây dựng một hệ thống phân loại nhỏ chạy được bằng PyTorch thuần, sau đó mở rộng sang dữ liệu ảnh, chuỗi thời gian, âm thanh, văn bản và đồ thị. Trọng tâm là **hợp đồng về shape, dtype, thiết bị và nhãn**, vì lỗi ở các hợp đồng đó thường làm thí nghiệm sai dù mã vẫn chạy.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò và ranh giới giữa `Dataset`, `DataLoader` và `nn.Module`.
2. Cài đặt `Dataset` dạng truy cập theo chỉ số qua `__len__` và `__getitem__`; biết khi nào cần `IterableDataset`.
3. Dùng `DataLoader` để tạo mini-batch có shuffle cho tập train và batch ổn định cho validation/test.
4. Định nghĩa mô hình bằng cách kế thừa `nn.Module`, khai báo lớp trong `__init__` và phép tính trong `forward`.
5. Viết vòng huấn luyện với `zero_grad()`, `forward`, loss, `backward()` và `optimizer.step()`; viết vòng đánh giá với `eval()` và `inference_mode()`.
6. Phân biệt logits, xác suất, nhãn nguyên lớp và nhãn one-hot trong các hàm loss phổ biến.
7. Xử lý batch có chiều dài khác nhau bằng `collate_fn` và tránh những lỗi thường gặp liên quan đến rò rỉ dữ liệu, seed, thiết bị và worker.
8. Tạo được một thí nghiệm có chia train/validation/test, chọn mô hình dựa trên validation và báo cáo metric trên test.

## 2. Ba thành phần và luồng xử lý

| Thành phần | Trách nhiệm | Phương thức hoặc đối tượng chính | Không nên làm |
|---|---|---|---|
| `Dataset` | Xác định một mẫu đầu vào và nhãn, có thể đọc/biến đổi dữ liệu khi được yêu cầu | `__len__`, `__getitem__` | Tự cập nhật trọng số mạng |
| `DataLoader` | Lấy các chỉ số/mẫu, ghép batch, tùy chọn shuffle và nạp dữ liệu song song | `batch_size`, `shuffle`, `num_workers`, `collate_fn` | Tự định nghĩa mô hình hoặc mục tiêu học |
| `nn.Module` | Quản lý lớp, tham số và phép tính forward | `__init__`, `forward`, `parameters()` | Quyết định cách chia train/test |
| Hàm loss và optimizer | Đo sai số và cập nhật tham số dựa trên gradient | `nn.CrossEntropyLoss`, `torch.optim.Adam` | Đọc sai shape/kiểu nhãn |
| Vòng train/eval | Kết nối các thành phần, theo dõi kết quả | `train()`, `eval()`, `backward()` | Dùng test để điều chỉnh mô hình nhiều lần |

```mermaid
flowchart LR
    A["Dữ liệu gốc"] --> B["Dataset"]
    B --> C["DataLoader"]
    C --> D["Mini-batch (X, y)"]
    D --> E["nn.Module: logits"]
    E --> F["Loss(logits, y)"]
    F --> G["backward()"]
    G --> H["optimizer.step()"]
    H --> E
    E --> I["Validation: eval + inference_mode"]
```

Sơ đồ trên mô tả các bước trong một lần huấn luyện: với mỗi batch, ta chạy mô hình, tính loss và cập nhật tham số; sau một số bước hoặc mỗi epoch, đánh giá trên tập validation. Trong bước đánh giá **không** gọi `backward` hay `optimizer.step`.

### 2.1. Tensor và hợp đồng shape

Với tác vụ phân loại `C` lớp từ `D` đặc trưng số, một batch kích thước `B` thường có:

\[
X\in\mathbb R^{B\times D},
\qquad
y\in\{0,\ldots,C-1\}^{B},
\qquad
\mathrm{logits}=f_\theta(X)\in\mathbb R^{B\times C}.
\]

Ví dụ một batch gồm 64 điểm 2 chiều, cần phân loại thành 2 lớp:

| Tensor | Shape | Dtype điển hình | Ý nghĩa |
|---|---|---|---|
| `features` | `(64, 2)` | `torch.float32` | Mỗi hàng là một mẫu có 2 đặc trưng |
| `labels` | `(64,)` | `torch.int64` / `torch.long` | Một mã lớp 0 hoặc 1 cho mỗi mẫu |
| `logits` | `(64, 2)` | `torch.float32` | Hai điểm số chưa chuẩn hóa cho mỗi mẫu |
| `loss` với reduction mặc định | `()` | Số thực tensor | Trung bình loss các mẫu trong batch |

`nn.CrossEntropyLoss` trong trường hợp **class indices** mong đợi logits chưa qua softmax, có shape `(B,C)`, và nhãn nguyên `(B,)` với giá trị từ `0` đến `C-1`. Gọi `softmax` trước `CrossEntropyLoss` thường không đúng với cách dùng tiêu chuẩn vì loss này đã xử lý phép chuẩn hóa log-softmax ổn định số bên trong.

## 3. Xây dựng Dataset

### 3.1. Map-style Dataset

Một `Dataset` dạng truy cập theo chỉ số (map-style) trả về một mẫu tại vị trí `index` và báo số mẫu. Ví dụ dưới đây sinh **1.200 điểm hai chiều** để học một ranh giới phân loại phi tuyến: các điểm có khoảng cách bình phương đến gốc tọa độ lớn hơn 2 được gán nhãn 1, các điểm còn lại nhãn 0.

```python
import torch
from torch.utils.data import Dataset

class CircleDataset(Dataset):
    def __init__(self, n_samples=1200, seed=42):
        if n_samples <= 0:
            raise ValueError("n_samples phải dương")

        generator = torch.Generator().manual_seed(seed)
        self.features = torch.randn(
            n_samples, 2, generator=generator, dtype=torch.float32
        )
        squared_radius = self.features.square().sum(dim=1)
        self.labels = (squared_radius > 2.0).long()

    def __len__(self):
        return self.features.shape[0]

    def __getitem__(self, index):
        return self.features[index], self.labels[index]

dataset = CircleDataset()
print(len(dataset))                # 1200
x0, y0 = dataset[0]
print(x0.shape, x0.dtype)          # torch.Size([2]), torch.float32
print(y0.shape, y0.dtype)          # torch.Size([]), torch.int64
```

Các đặc trưng và nhãn được tạo một lần trong `__init__`. Mỗi lần gọi `dataset[i]` trả về đúng một mẫu `(2,)` và nhãn scalar kiểu `long`. Khi `DataLoader` ghép 64 mẫu bằng cơ chế mặc định, ta sẽ nhận được `features` có shape `(64,2)` và `labels` có shape `(64,)`.

**Tại sao không chia batch ngay trong Dataset?** Một `Dataset` map-style nên mô tả một mẫu; `DataLoader` mới là nơi quyết định batch size, shuffle, thứ tự lấy mẫu và cách ghép batch. Nhờ đó, cùng một Dataset có thể dùng cho train, validation, test hoặc debug với các cấu hình loader khác nhau.

### 3.2. Dataset cho dữ liệu lưu trên đĩa

Khi ảnh, âm thanh hoặc văn bản rất lớn, không nhất thiết đọc toàn bộ dữ liệu vào RAM trong `__init__`. Có thể chỉ lưu **đường dẫn tệp hoặc chỉ mục** và đọc mẫu trong `__getitem__`:

```python
from torch.utils.data import Dataset

class IndexedFileDataset(Dataset):
    def __init__(self, records, load_feature, transform=None):
        # records: [(path_0, label_0), (path_1, label_1), ...]
        self.records = records
        self.load_feature = load_feature
        self.transform = transform

    def __len__(self):
        return len(self.records)

    def __getitem__(self, index):
        path, label = self.records[index]
        feature = self.load_feature(path)  # Hàm đọc ảnh/âm thanh/tensor do dự án cung cấp
        if self.transform is not None:
            feature = self.transform(feature)
        return feature, torch.tensor(label, dtype=torch.long)
```

Đây là **khung giao diện**; `load_feature` phải được cài đặt theo định dạng dữ liệu thực tế và trả về tensor hoặc dữ liệu thích hợp cho `transform`. Một số nguyên tắc:

- Chỉ giữ metadata cần thiết trong bộ nhớ khi dữ liệu lớn; đọc/giải mã mẫu theo yêu cầu.
- Bảo đảm một chỉ số luôn tương ứng đúng nhãn của nó.
- Các biến đổi ngẫu nhiên như crop, jitter, augmentation thường áp dụng cho **train**; validation/test dùng tiền xử lý xác định.
- Tính các thống kê chuẩn hóa (mean, standard deviation, vocab, ngưỡng phân vị) **chỉ từ train**, rồi dùng lại cho validation/test, tránh rò rỉ dữ liệu.
- Không giả định một mẫu sau biến đổi vẫn có shape cũ; kiểm tra shape và dtype tại ranh giới Dataset.

### 3.3. Khi nào dùng IterableDataset?

`torch.utils.data.IterableDataset` phù hợp với nguồn dữ liệu dạng luồng, tệp khổng lồ đọc tuần tự hoặc nguồn không có phép truy cập ngẫu nhiên rẻ. Loại này triển khai `__iter__`, ví dụ ý tưởng:

```python
from torch.utils.data import IterableDataset

class SequenceStream(IterableDataset):
    def __init__(self, source_factory):
        self.source_factory = source_factory

    def __iter__(self):
        # source_factory() phải tạo một iterator mới mỗi lần.
        yield from self.source_factory()
```

Với `IterableDataset`, phân vùng dữ liệu theo nhiều worker phải được xử lý phù hợp (thường dùng `get_worker_info()`) để tránh **nhân bản cùng mẫu ở nhiều worker**. Ngoài ra, các thiết lập sampler và shuffle của map-style Dataset không có cùng ý nghĩa cho iterable data. Nếu dữ liệu có chỉ số và cần chia train/validation/test rõ ràng, map-style thường dễ kiểm soát hơn.

## 4. Xây dựng DataLoader và chia tập dữ liệu

### 4.1. Chia train/validation/test

`torch.utils.data.random_split` tạo các `Subset` tham chiếu đến Dataset gốc. Để ví dụ có thể tái hiện, sử dụng `torch.Generator` với seed cố định:

```python
import torch
from torch.utils.data import DataLoader, random_split

dataset = CircleDataset(n_samples=1200, seed=42)
split_generator = torch.Generator().manual_seed(123)

train_ds, valid_ds, test_ds = random_split(
    dataset,
    [840, 180, 180],
    generator=split_generator,
)

train_loader = DataLoader(
    train_ds,
    batch_size=64,
    shuffle=True,
    num_workers=0,
    generator=torch.Generator().manual_seed(456),
)

valid_loader = DataLoader(
    valid_ds,
    batch_size=64,
    shuffle=False,
    num_workers=0,
)

test_loader = DataLoader(
    test_ds,
    batch_size=64,
    shuffle=False,
    num_workers=0,
)

features, labels = next(iter(train_loader))
assert features.shape == (64, 2)
assert labels.shape == (64,)
assert features.dtype == torch.float32
assert labels.dtype == torch.long

print(len(train_ds), len(valid_ds), len(test_ds))  # 840 180 180
print(len(train_loader))                          # 14 batch
```

`random_split` chỉ là cách minh họa với dữ liệu tổng hợp độc lập. Với dữ liệu theo **người dùng, bệnh nhân, phiên ghi âm, thời gian hoặc đồ thị có liên kết**, chia ngẫu nhiên từng dòng có thể làm rò rỉ thông tin giữa train và validation/test. Khi đó cần chia theo **nhóm**, theo thời gian hoặc theo các đối tượng độc lập thích hợp trước khi tạo Dataset.

### 4.2. Các tham số DataLoader quan trọng

| Tham số | Tác dụng | Lựa chọn thông thường và lưu ý |
|---|---|---|
| `batch_size` | Số mẫu ghép trong một batch | 32, 64… tùy dữ liệu và bộ nhớ; batch cuối có thể nhỏ hơn |
| `shuffle` | Xáo trộn thứ tự mẫu cho map-style Dataset | Thường `True` cho train, `False` cho validation/test |
| `num_workers` | Số process phụ để nạp dữ liệu | `0` chạy trong process chính, dễ debug và tương thích |
| `collate_fn` | Ghép danh sách mẫu thành batch | Mặc định tự stack tensor có cùng shape; cần custom cho độ dài biến đổi |
| `pin_memory` | Cấp phát bộ nhớ host dạng pinned | Có thể tăng tốc chuyển CPU→CUDA; cần đo trên hệ thống thực |
| `drop_last` | Bỏ batch cuối nếu không đủ `batch_size` | `False` mặc định; `True` khi thuật toán yêu cầu batch cố định |
| `generator` | Bộ sinh số ngẫu nhiên dùng cho sampler và seed worker | Hữu ích khi muốn tái lập thứ tự train |
| `persistent_workers` | Duy trì worker giữa các lần tạo iterator | Chỉ dùng với `num_workers>0`; đổi lại sử dụng tài nguyên lâu hơn |
| `prefetch_factor` | Số batch mỗi worker chuẩn bị trước | Chỉ có ý nghĩa khi bật multi-worker; cân bằng tốc độ và RAM |

**Batch cuối:** Với `840` mẫu và `batch_size=64`, có `13` batch đủ 64 mẫu và 1 batch 8 mẫu, tổng `14` batch. Nếu bật `drop_last=True`, 8 mẫu cuối mỗi epoch sẽ bị bỏ; trong validation/test thường giữ `drop_last=False` để đo đủ dữ liệu.

**Shuffle và sampler:** Nếu cần chiến lược lấy mẫu đặc biệt, có thể dùng `sampler` hoặc `batch_sampler`. Không bật `shuffle=True` đồng thời với `sampler`; hai cách quy định thứ tự lấy mẫu cần phối hợp đúng theo API.

### 4.3. Trên Windows và khi dùng nhiều worker

Để ví dụ dễ chạy đa nền tảng, trước tiên đặt `num_workers=0`. Khi tăng `num_workers>0`, Windows thường dùng cơ chế tạo process kiểu `spawn`; mã chạy chính nên nằm trong:

```python
def main():
    # Tạo Dataset, DataLoader, model và chạy huấn luyện.
    ...

if __name__ == "__main__":
    main()
```

Class Dataset, `collate_fn` và các hàm mà worker cần gọi nên được định nghĩa ở phạm vi module (cấp tệp Python), dễ tuần tự hóa hơn các hàm lồng hoặc lambda. Với biến đổi sử dụng `random` hoặc NumPy, cần quản lý seed ở worker nếu muốn kết quả tái lập; seed của PyTorch trong worker có thể lấy qua `torch.initial_seed()`. Dù đã đặt seed, tính tái lập tuyệt đối còn phụ thuộc phần cứng, phiên bản thư viện, thuật toán trên GPU và cách chạy song song.

## 5. Định nghĩa mô hình bằng nn.Module

Mọi mô hình PyTorch tùy biến thường kế thừa `torch.nn.Module`. Khai báo các lớp là thuộc tính trong `__init__` giúp PyTorch **đăng ký tham số** để `model.parameters()` và `model.state_dict()` tìm thấy chúng. Định nghĩa phép tính trong `forward`; khi sử dụng mô hình, gọi `model(features)` để PyTorch thực hiện các cơ chế nội bộ như hook.

Đối với bài toán CircleDataset, một MLP nhỏ phù hợp hơn bộ phân loại tuyến tính đơn giản vì nhãn phụ thuộc vào bán kính:

```python
from torch import nn

class CircleClassifier(nn.Module):
    def __init__(self):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(2, 32),
            nn.ReLU(),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 2),
        )

    def forward(self, features):
        return self.network(features)  # Trả logits, không gọi softmax

model = CircleClassifier()
example = torch.randn(5, 2)
logits = model(example)

assert logits.shape == (5, 2)
print("Số tham số:", sum(p.numel() for p in model.parameters()))
```

Số tham số của mạng là:

\[
(2\cdot32+32)+(32\cdot16+16)+(16\cdot2+2)
=96+528+34=658.
\]

Cách đọc shape qua từng tầng:

\[
(B,2)\xrightarrow{\text{Linear}(2,32)}(B,32)
\xrightarrow{\text{ReLU}}(B,32)
\xrightarrow{\text{Linear}(32,16)}(B,16)
\xrightarrow{\text{Linear}(16,2)}(B,2).
\]

**Tầng có tham số phải được định nghĩa trong `__init__`.** Nếu tự tạo `nn.Linear` mới bên trong `forward` mỗi lần gọi, mô hình sẽ liên tục khởi tạo trọng số mới và optimizer có thể không theo dõi đúng những tham số ấy.

Cũng cần phân biệt `nn.Parameter` với tensor bình thường. Tensor gán trực tiếp làm thuộc tính không tự động trở thành tham số được optimizer cập nhật; khi muốn một tensor học được độc lập, dùng `nn.Parameter`. Dữ liệu cố định cần đi theo thiết bị mô hình có thể được đăng ký bằng `register_buffer`.

## 6. Vòng huấn luyện và đánh giá

### 6.1. Năm bước trong một mini-batch huấn luyện

Giả sử `features` và `labels` cùng nằm trên thiết bị phù hợp, mô hình đã được đưa lên thiết bị đó:

```python
model.train()                             # Bật chế độ huấn luyện
optimizer.zero_grad(set_to_none=True)     # Xóa gradient từ bước trước
logits = model(features)                  # Forward
loss = criterion(logits, labels)          # Loss scalar
loss.backward()                           # Tính gradient cho tham số
optimizer.step()                          # Cập nhật tham số
```

Dòng `model.train()` **không** tự chạy tối ưu hay bật/tắt gradient; nó đặt các module như `Dropout` và `BatchNorm` vào hành vi huấn luyện. PyTorch mặc định tích lũy gradient vào `parameter.grad` qua các lần `backward()`, vì vậy phải xóa gradient ở thời điểm phù hợp nếu không chủ đích gradient accumulation.

### 6.2. Hàm đánh giá không cập nhật tham số

`model.eval()` đặt các lớp như Dropout và BatchNorm vào chế độ đánh giá. `torch.inference_mode()` tắt việc theo dõi autograd để suy luận hiệu quả. Cần dùng **cả hai**, vì chúng giải quyết hai vấn đề khác nhau:

```python
def evaluate(model, loader, criterion, device):
    model.eval()
    loss_sum = 0.0
    correct = 0
    n_samples = 0

    with torch.inference_mode():
        for features, labels in loader:
            features = features.to(device)
            labels = labels.to(device)

            logits = model(features)
            loss = criterion(logits, labels)
            batch_size = labels.size(0)

            loss_sum += loss.item() * batch_size
            correct += (logits.argmax(dim=1) == labels).sum().item()
            n_samples += batch_size

    if n_samples == 0:
        raise ValueError("Loader đánh giá không có mẫu")

    return loss_sum / n_samples, correct / n_samples
```

Mã sử dụng `CrossEntropyLoss` với `reduction='mean'` mặc định, tức `loss.item()` là loss trung bình **trong batch hiện tại**. Nhân với `batch_size` rồi chia tổng số mẫu để lấy trung bình đúng theo mẫu, kể cả khi batch cuối nhỏ hơn. Lấy trung bình đơn giản của `loss.item()` giữa các batch có kích thước khác nhau có thể làm sai lệch kết quả.

Accuracy được tính bằng `argmax` trên logits. Nếu cần xác suất dự đoán, có thể gọi `torch.softmax(logits, dim=1)` **khi diễn giải đầu ra**, không cần gọi trước `CrossEntropyLoss`.

## 7. Ví dụ hoàn chỉnh có thể chạy

Đoạn mã bên dưới tập hợp Dataset, DataLoader, model, train, validation và test thành một chương trình độc lập. Nó chỉ cần thư viện `torch`. Chạy trên CPU hoặc CUDA nếu có; dùng `num_workers=0` để tránh phụ thuộc cấu hình multiprocessing.

```python
import torch
from torch import nn
from torch.utils.data import Dataset, DataLoader, random_split


class CircleDataset(Dataset):
    def __init__(self, n_samples=1200, seed=42):
        generator = torch.Generator().manual_seed(seed)
        self.features = torch.randn(
            n_samples, 2, generator=generator, dtype=torch.float32
        )
        radius_squared = self.features.square().sum(dim=1)
        self.labels = (radius_squared > 2.0).long()

    def __len__(self):
        return len(self.features)

    def __getitem__(self, index):
        return self.features[index], self.labels[index]


class CircleClassifier(nn.Module):
    def __init__(self):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(2, 32),
            nn.ReLU(),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 2),
        )

    def forward(self, x):
        return self.network(x)  # (B, 2)


def evaluate(model, loader, criterion, device):
    model.eval()
    total_loss, n_correct, n_samples = 0.0, 0, 0

    with torch.inference_mode():
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            logits = model(x)
            loss = criterion(logits, y)
            n = y.size(0)

            total_loss += loss.item() * n
            n_correct += (logits.argmax(1) == y).sum().item()
            n_samples += n

    return total_loss / n_samples, n_correct / n_samples


def main():
    torch.manual_seed(2026)

    dataset = CircleDataset(n_samples=1200, seed=42)
    train_ds, valid_ds, test_ds = random_split(
        dataset, [840, 180, 180],
        generator=torch.Generator().manual_seed(123)
    )

    train_loader = DataLoader(
        train_ds, batch_size=64, shuffle=True, num_workers=0,
        generator=torch.Generator().manual_seed(456)
    )
    valid_loader = DataLoader(
        valid_ds, batch_size=64, shuffle=False, num_workers=0
    )
    test_loader = DataLoader(
        test_ds, batch_size=64, shuffle=False, num_workers=0
    )

    first_x, first_y = next(iter(train_loader))
    assert first_x.ndim == 2 and first_x.shape[1] == 2
    assert first_y.ndim == 1 and first_y.dtype == torch.long

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = CircleClassifier().to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

    best_valid_loss = float("inf")
    best_state = None

    for epoch in range(1, 21):
        model.train()
        total_loss, n_correct, n_samples = 0.0, 0, 0

        for x, y in train_loader:
            x, y = x.to(device), y.to(device)

            optimizer.zero_grad(set_to_none=True)
            logits = model(x)
            loss = criterion(logits, y)
            loss.backward()
            optimizer.step()

            n = y.size(0)
            total_loss += loss.item() * n
            n_correct += (logits.argmax(1) == y).sum().item()
            n_samples += n

        train_loss = total_loss / n_samples
        train_acc = n_correct / n_samples
        valid_loss, valid_acc = evaluate(
            model, valid_loader, criterion, device
        )

        # Giữ tham số có validation loss tốt nhất.
        if valid_loss < best_valid_loss:
            best_valid_loss = valid_loss
            best_state = {
                name: tensor.detach().clone()
                for name, tensor in model.state_dict().items()
            }

        if epoch == 1 or epoch % 5 == 0:
            print(
                f"epoch={epoch:2d} "
                f"train_loss={train_loss:.4f} train_acc={train_acc:.3f} "
                f"valid_loss={valid_loss:.4f} valid_acc={valid_acc:.3f}"
            )

    if best_state is None:
        raise RuntimeError("Chưa có kết quả validation hợp lệ")

    model.load_state_dict(best_state)
    test_loss, test_acc = evaluate(model, test_loader, criterion, device)
    print(
        f"Best validation loss={best_valid_loss:.4f} | "
        f"test_loss={test_loss:.4f}, test_acc={test_acc:.3f}"
    )


if __name__ == "__main__":
    main()
```

**Cách đọc kết quả:**

- Mỗi epoch duyệt tất cả batch của tập train; với cấu hình trên có 14 batch mỗi epoch.
- `train_loss` được tính từ các batch **trong lúc mô hình liên tục thay đổi tham số**. `valid_loss` được tính sau epoch với một trạng thái tham số cố định, nên không nên hiểu hai giá trị là phép đo trên cùng một trạng thái.
- Khi validation loss tốt hơn, mã giữ bản sao `state_dict()` trong bộ nhớ bằng `detach().clone()`. Nếu chỉ gán tham chiếu mà không clone, các tensor tham số có thể tiếp tục thay đổi khi optimizer cập nhật.
- Tập test chỉ dùng sau khi chọn trạng thái tốt nhất bằng validation. Không nên dùng test để liên tục điều chỉnh kiến trúc, learning rate hay số epoch.
- Số liệu loss/accuracy cụ thể phụ thuộc phần cứng, cài đặt và nguồn ngẫu nhiên; không nên ghi trước một mức accuracy “bắt buộc” phải đạt. Thay vào đó, kiểm tra shape, xu hướng loss và tính hợp lý của dự đoán.

## 8. Dataset thực tế: ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị

Mẫu trong mỗi lĩnh vực có shape và cấu trúc khác nhau, nhưng cùng nguyên tắc: `Dataset[i]` đưa ra một mẫu kèm mục tiêu; `DataLoader` ghép mẫu; mô hình xử lý trục và kiểu dữ liệu thích hợp.

| Loại dữ liệu | Một mẫu (`Dataset[i]`) | Mini-batch phổ biến | Lưu ý khi làm Dataset/Loader |
|---|---|---|---|
| Ảnh RGB | Ảnh `(3,H,W)`, nhãn scalar | `(B,3,H,W)` và `(B,)` | Resize/crop phù hợp; augmentation chỉ train |
| Âm thanh đã trích xuất đặc trưng | Phổ `(T,F)`, nhãn | `(B,T,F)` nếu `T` cố định | Nếu `T` thay đổi, pad và lưu độ dài hoặc mask |
| Văn bản token IDs | `(T,)` số nguyên, nhãn hoặc target | `(B,T)` | Giữ dtype `long` cho embedding; pad/mask đúng |
| Chuỗi thời gian đa biến | `(T,D)` và target | `(B,T,D)` | Chia theo thời gian để tránh nhìn tương lai |
| Đồ thị | Đặc trưng nút, cạnh, nhãn | Tùy loại batch đồ thị | Số nút/cạnh thay đổi; cần collate thích hợp hoặc thư viện chuyên biệt |

### 8.1. Ảnh với ImageFolder

Nếu cấu trúc thư mục gồm các thư mục con theo tên lớp, `torchvision.datasets.ImageFolder` có thể tạo Dataset cho bài toán phân loại ảnh. Ví dụ minh họa (cần cài thêm `torchvision` và dữ liệu tại các đường dẫn được chỉ định):

```python
from torchvision import datasets, transforms
from torch.utils.data import DataLoader

train_transform = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.ToTensor(),
])

valid_transform = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.ToTensor(),
])

train_images = datasets.ImageFolder(
    root="data/train", transform=train_transform
)
valid_images = datasets.ImageFolder(
    root="data/valid", transform=valid_transform
)

train_loader = DataLoader(train_images, batch_size=32, shuffle=True)
valid_loader = DataLoader(valid_images, batch_size=32, shuffle=False)
```

Các đường dẫn trên chỉ là ví dụ, phải thay bằng bộ dữ liệu thật. Khi có hai Dataset `ImageFolder` độc lập, cần **đối chiếu `class_to_idx`** để chắc chắn cùng tên lớp có cùng mã nhãn trên train và validation. Một thư mục lớp bị thiếu ở một tập có thể gây ánh xạ nhãn khác nhau; cách an toàn là xây dựng hoặc xác minh ánh xạ nhãn chung.

### 8.2. Các chuỗi có độ dài khác nhau và collate_fn

Cơ chế ghép mặc định thường stack tensor có cùng shape. Nếu một mẫu văn bản dài 7 token và mẫu khác dài 12 token, `torch.stack` thông thường không tạo batch trực tiếp được. Ta có thể định nghĩa `collate_fn` để padding đến độ dài lớn nhất **trong batch**:

```python
import torch
from torch.nn.utils.rnn import pad_sequence

def pad_collate(batch):
    # Mỗi phần tử batch = (token_ids: tensor 1D long, label: scalar long)
    sequences, labels = zip(*batch)

    lengths = torch.tensor(
        [sequence.size(0) for sequence in sequences],
        dtype=torch.long
    )
    padded = pad_sequence(
        sequences,
        batch_first=True,
        padding_value=0
    )  # shape (B, T_max); quy ước token ID 0 là PAD

    labels = torch.stack(labels)  # shape (B,)
    valid_mask = (
        torch.arange(padded.size(1)).unsqueeze(0)
        < lengths.unsqueeze(1)
    )  # True ở vị trí token thật

    return padded, lengths, valid_mask, labels
```

Khi sử dụng:

```python
loader = DataLoader(
    token_dataset, batch_size=32, shuffle=True,
    collate_fn=pad_collate, num_workers=0
)

for token_ids, lengths, valid_mask, labels in loader:
    # token_ids: (B, T_max)
    # lengths: (B,)
    # valid_mask: (B, T_max)
    # labels: (B,)
    ...
```

Ở đây `token_dataset` là Dataset văn bản người học cần chuẩn bị, mỗi mẫu trả về tensor ID kiểu `long` và nhãn scalar tensor kiểu `long`. Nếu quy ước padding token khác 0, phải đổi `padding_value` tương ứng. `valid_mask=True` nghĩa là vị trí hợp lệ trong ví dụ này; một số API attention định nghĩa ý nghĩa mask ngược lại, vì vậy phải đọc hợp đồng mask của lớp đang dùng.

Với âm thanh có dạng `(T,F)`, `pad_sequence` cũng có thể ghép thành `(B,T_{\max},F)` khi số đặc trưng `F` giống nhau. Với đồ thị có số nút khác nhau, batch thường cần gộp chỉ số cạnh và theo dõi node thuộc đồ thị nào; một `collate_fn` tùy biến hoặc thư viện đồ thị sẽ xử lý việc này.

## 9. Kiểm thử pipeline dữ liệu trước khi huấn luyện lâu

Trước khi chạy nhiều epoch, kiểm tra một batch rồi một bước forward/backward. Có thể áp dụng những câu lệnh sau ngay trong chương trình huấn luyện:

```python
features, labels = next(iter(train_loader))

assert features.ndim == 2
assert features.shape[1] == 2
assert labels.shape == (features.shape[0],)
assert features.dtype == torch.float32
assert labels.dtype == torch.long
assert torch.isfinite(features).all()
assert labels.min().item() >= 0
assert labels.max().item() < 2

with torch.no_grad():
    output = model(features.to(device))
assert output.shape == (features.shape[0], 2)
assert torch.isfinite(output).all()
```

Đoạn kiểm thử giả định mô hình đã tồn tại và đang ở thiết bị `device`; `train_loader` là loader của bài toán CircleDataset. Với bộ dữ liệu thực tế, điều chỉnh shape/dtype kỳ vọng theo mô hình. Những kiểm tra đơn giản này thường phát hiện lỗi sớm hơn việc để GPU chạy hàng giờ.

Đối với tác vụ nhiều lớp, xác minh đủ bốn điều kiện trước `CrossEntropyLoss`: logits có đúng trục lớp, nhãn hợp lệ về miền giá trị, nhãn có dtype thích hợp và cả hai tensor ở đúng thiết bị. Nếu nhãn bắt đầu từ 1 thay vì 0, phải ánh xạ về chỉ số `0...C-1` cho cách dùng class-index thông thường.

### 9.1. Loss và nhãn thường bị dùng sai

| Tác vụ | Đầu ra mô hình | Target | Loss thường dùng | Lỗi thường gặp |
|---|---|---|---|---|
| Phân loại một trong `C` lớp | Logits `(B,C)` | Chỉ số lớp `long` `(B,)` | `nn.CrossEntropyLoss` | Softmax trước loss hoặc nhãn sai chỉ số |
| Phân loại nhị phân với một logit | Logits `(B,)` hoặc `(B,1)` | Giá trị float `0/1` cùng shape | `nn.BCEWithLogitsLoss` | Sigmoid trước loss |
| Phân loại đa nhãn | Logits `(B,C)` | Float `0/1` `(B,C)` | `nn.BCEWithLogitsLoss` | Dùng CrossEntropyLoss cho nhiều nhãn độc lập |
| Hồi quy | Dự đoán float `(B,D)` | Float `(B,D)` | `nn.MSELoss` / `nn.L1Loss` | Broadcasting ngoài ý muốn do target thiếu trục |

**Phân loại nhị phân có hai cách hợp lệ khác nhau:** hai logits `(B,2)` với `CrossEntropyLoss` và target `long` `(B,)`; hoặc một logit `(B,)` với `BCEWithLogitsLoss` và target float cùng shape. Không trộn hai hợp đồng này tùy tiện.

## 10. Hiệu năng, khả năng tái lập và nguyên tắc thực nghiệm

### 10.1. Chuyển dữ liệu sang CPU/GPU

Một Dataset thường đọc dữ liệu trên CPU. Trong vòng train, chuyển **mini-batch** và mô hình về cùng thiết bị:

```python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device)

for features, labels in train_loader:
    features = features.to(device)
    labels = labels.to(device)
    logits = model(features)
    ...
```

Không nên chuyển cả bộ dữ liệu khổng lồ lên GPU trong `__getitem__` khi dùng multi-worker; điều này dễ gây xung đột multiprocessing và tốn bộ nhớ. Với CUDA, có thể thử `pin_memory=True` trong DataLoader và `features.to(device, non_blocking=True)`, nhưng hiệu quả cần đo trong hệ thống thực. `pin_memory` không đồng nghĩa dữ liệu đã nằm trên GPU.

### 10.2. Seed và giới hạn tính tái lập

Các nguồn ngẫu nhiên có thể nằm ở khởi tạo mô hình, sinh dữ liệu, trộn thứ tự, augmentation, dropout và kernel GPU. Đặt `torch.manual_seed` và truyền `torch.Generator` cho các thao tác cần cố định thứ tự giúp kiểm soát thí nghiệm, nhưng không bảo đảm kết quả bit-for-bit trên mọi hệ điều hành và thiết bị.

Khi tối ưu tốc độ nạp dữ liệu, tăng `num_workers` từng bước (ví dụ 0 → 2 → 4) và đo **thông lượng thực**; quá nhiều worker có thể tăng overhead hoặc dùng quá nhiều RAM. Với dữ liệu nhỏ đã nằm trong RAM như CircleDataset, `num_workers=0` có thể nhanh hơn.

### 10.3. So sánh kiến trúc và phương pháp tối ưu

Để so sánh MLP, CNN, RNN, Transformer, mạng âm thanh hoặc GNN có ý nghĩa:

1. Giữ cách chia tập dữ liệu và định nghĩa metric nhất quán.
2. Kiểm tra số tham số, kích thước batch hiệu dụng, tổng số bước và ngân sách tính toán.
3. Chỉ fit các thống kê tiền xử lý trên train; áp dụng cùng quy tắc đánh giá lên validation/test.
4. Báo cáo loss và metric trên validation, lựa chọn checkpoint có căn cứ; đánh giá test ở bước cuối.
5. Lặp qua nhiều seed khi so sánh có thể chịu ảnh hưởng lớn từ khởi tạo, thứ tự batch và ngẫu nhiên.
6. Ghi nhận phiên bản thư viện, môi trường chạy và cấu hình model/optimizer để kết quả tái hiện tốt hơn.

Không thể suy ra một kiến trúc “tốt hơn” chỉ vì một lần chạy cho train accuracy cao hơn. Cần phân biệt chất lượng biểu diễn, khả năng tổng quát hóa và chi phí huấn luyện.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách chẩn đoán |
|---|---|---|
| `mat1 and mat2 shapes cannot be multiplied` | Trục đặc trưng đưa vào Linear sai | In `features.shape` và `in_features` của `nn.Linear` |
| `Expected target ... Long` hoặc lỗi chỉ số lớp | Nhãn sai dtype/shape/miền giá trị | Kiểm tra `labels.dtype`, `labels.shape` và min/max |
| `Expected all tensors to be on the same device` | Model ở CUDA còn batch ở CPU, hoặc ngược lại | Kiểm tra `next(model.parameters()).device` và `features.device` |
| Train loss không đổi | Không gọi `backward()`, optimizer không nhận tham số, LR quá nhỏ, lớp tạo trong `forward` | Kiểm tra gradient, `model.parameters()` và pipeline một batch |
| Validation dao động hoặc kém bất thường | Đang bật Dropout khi đánh giá, augmentation dùng cho validation, chia dữ liệu rò rỉ | `model.eval()`, transform riêng, kiểm tra cách chia |
| Dataloader không ghép được batch | Các mẫu có shape khác nhau | Viết `collate_fn` padding hoặc cách batch chuyên biệt |
| Worker bị treo/lỗi trên Windows | Thiếu `if __name__ == "__main__"` hoặc hàm khó serialize | Thử `num_workers=0`, đưa class/hàm về cấp module |
| Accuracy bất thường cao | Trùng bản ghi giữa train/test, nhãn lọt vào đặc trưng, thống kê dùng cả test | Kiểm tra phân nhóm, ngày thu thập và tiền xử lý |
| CUDA out of memory | Batch quá lớn, dữ liệu giữ gradient ngoài ý muốn | Giảm batch size, dùng `inference_mode()` khi eval, tránh giữ tensor có graph |
| Metrics bị lệch theo batch | Lấy trung bình các batch không cân trọng số | Tích lũy theo số mẫu như hàm `evaluate` |

Khi debug, hãy bắt đầu từ **một mẫu**, **một batch**, rồi **một bước train**. Kiểm tra shape, dtype, device và giá trị hữu hạn trước khi chỉnh optimizer. Nếu mô hình không thể học thuộc một tập cực nhỏ, có thể có lỗi trong dữ liệu, nhãn, loss hoặc đường lan truyền gradient.

## 12. Bài tập thực hành và đáp án đối chiếu

### Bài 1 — Dự đoán shape qua pipeline

`CircleDataset[0]` trả về `features` có shape `(2,)` và `labels` là scalar tensor. Nếu `DataLoader` lấy batch kích thước `32` và mô hình có `nn.Linear(2,32)` rồi `nn.Linear(32,2)`, hãy xác định shape của `features`, `labels`, đầu ra tầng ẩn và logits.

<details>
<summary>Đáp án bài 1</summary>

`features: (32,2)`, `labels: (32,)`, tầng ẩn `(32,32)`, logits `(32,2)`. Với `CrossEntropyLoss` mặc định, loss là scalar tensor `()`.

</details>

### Bài 2 — Tính số batch

Tập train có 1.000 mẫu và `batch_size=128`. Hỏi `len(train_loader)` khi `drop_last=False` và khi `drop_last=True`. Bao nhiêu mẫu bị bỏ khi `drop_last=True`?

<details>
<summary>Đáp án bài 2</summary>

`1000=7\cdot128+104`. Với `drop_last=False` có 8 batch; với `drop_last=True` có 7 batch và bỏ 104 mẫu trong lượt duyệt đó.

</details>

### Bài 3 — Chọn loss và nhãn

Một mô hình nhị phân xuất một logit `(B,1)`. Người học muốn dùng `CrossEntropyLoss` cùng nhãn float `(B,1)` chứa các giá trị 0 hoặc 1. Nêu vấn đề và hai phương án đúng.

<details>
<summary>Đáp án bài 3</summary>

Với `CrossEntropyLoss` dạng class indices, cách dùng một logit và nhãn float `(B,1)` không khớp hợp đồng. Phương án 1: cho mô hình xuất **hai** logits `(B,2)`, dùng nhãn `long` `(B,)` và `CrossEntropyLoss`. Phương án 2: giữ **một** logit `(B,1)`, dùng nhãn float cùng shape và `BCEWithLogitsLoss`.

</details>

### Bài 4 — Tìm lỗi vòng đánh giá

Xét mã:

```python
model.train()
for features, labels in valid_loader:
    logits = model(features)
    loss = criterion(logits, labels)
    loss.backward()
    optimizer.step()
```

Hãy chỉ ra ít nhất ba vấn đề trong việc dùng mã này cho validation.

<details>
<summary>Đáp án bài 4</summary>

`model.train()` khiến Dropout/BatchNorm hành xử như khi train; `backward()` và `optimizer.step()` làm thay đổi tham số bằng dữ liệu validation, gây rò rỉ dữ liệu đánh giá; không tắt theo dõi gradient nên tốn bộ nhớ/tính toán. Cần chuyển sang `model.eval()`, dùng `with torch.inference_mode():`, chuyển batch và mô hình về đúng device, chỉ cộng loss/metric, không cập nhật tham số.

</details>

### Bài 5 — Chuỗi token có độ dài khác nhau

Ba câu có độ dài token lần lượt 4, 7 và 5; mỗi token là số nguyên mã hóa. Với padding đến độ dài lớn nhất trong batch và `batch_first=True`, hãy xác định shape của `padded`, `lengths` và `valid_mask`.

<details>
<summary>Đáp án bài 5</summary>

`padded: (3,7)`; `lengths: (3,)` chứa `[4,7,5]`; `valid_mask: (3,7)`. Nếu mask quy ước True cho token thật, tổng phần tử True là `4+7+5=16`.

</details>

### Bài 6 — Bài thực nghiệm mở rộng

Sửa `CircleClassifier` để dùng `nn.Tanh` thay cho `nn.ReLU`, đồng thời so sánh Adam với SGD có momentum. Hãy mô tả thiết kế thí nghiệm để có thể kết luận công bằng về kết quả mà không sử dụng test để chọn cấu hình.

<details>
<summary>Gợi ý đối chiếu bài 6</summary>

Giữ một tập chia train/validation/test cố định và cùng cách tạo dữ liệu; đặt các seed rõ ràng. Chạy các tổ hợp kích hoạt/optimizer với learning rate phù hợp được chọn bằng validation, cùng ngân sách epoch hoặc số bước và theo dõi train/validation loss, accuracy, thời gian. Lặp seed để đo biến thiên. Chọn cấu hình bằng validation, sau đó đánh giá test một lần cho cấu hình đã chọn; báo cáo cả hiệu quả và chi phí.

</details>

## 13. Checklist khi tự xây một bài toán mới

Trước khi gửi kết quả thực nghiệm của module AI_DEEP_LEARNING, hãy kiểm tra:

- [ ] Mỗi mẫu trả về dữ liệu và nhãn đúng cặp, đúng shape, dtype và ý nghĩa.
- [ ] Train, validation và test được chia phù hợp với cấu trúc dữ liệu; tránh trùng lặp và rò rỉ.
- [ ] Chỉ dùng augmentation và thống kê tiền xử lý theo đúng phạm vi tập dữ liệu.
- [ ] DataLoader tạo batch đúng; các chuỗi khác độ dài có padding/mask thích hợp.
- [ ] Mô hình đăng ký tham số qua `nn.Module`, nhận đúng trục đầu vào và trả đúng logits/đầu ra.
- [ ] Loss nhận đúng định dạng nhãn; tensor đầu vào, nhãn và mô hình ở đúng device.
- [ ] Vòng train xóa gradient, tính backward, cập nhật optimizer; vòng eval dùng `eval` và `inference_mode`.
- [ ] Metric được tổng hợp đúng trên toàn bộ số mẫu, kể cả batch cuối.
- [ ] Chọn mô hình qua validation; dùng test sau khi hoàn tất các quyết định về mô hình.
- [ ] Lưu cấu hình, seed, số epoch/bước và kết quả để có thể so sánh thí nghiệm.

**Kết luận học tập:** `Dataset` xác định mẫu dữ liệu, `DataLoader` quyết định cách cấp mini-batch, còn `nn.Module` xác định phép tính và tham số học được. Khi ba phần có hợp đồng nhất quán về shape, dtype, nhãn và thiết bị, người học có thể đổi từ điểm dữ liệu tổng hợp sang ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị mà vẫn giữ được một quy trình huấn luyện và đánh giá có thể kiểm chứng.
