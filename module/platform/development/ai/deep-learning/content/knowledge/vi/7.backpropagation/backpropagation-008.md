# Phát hiện tham số không được cập nhật hoặc không có gradient

> **Chương:** Lan truyền ngược  
> **Mô-đun:** AI_DEEP_LEARNING

Khi huấn luyện mạng nơ-ron, việc chương trình chạy xong một epoch và in ra giá trị loss **không đủ để khẳng định mọi tham số cần học đã được cập nhật**. Một tầng có thể không tham gia đường tính toán dẫn tới loss; một phần mô hình có thể đang bị đóng băng; một tham số nhận gradient nhưng không thuộc optimizer; hoặc optimizer được gọi mà độ thay đổi trọng số quá nhỏ để quan sát. Những trường hợp này có triệu chứng giống nhau, nhưng nguyên nhân và cách sửa rất khác.

Trong mô-đun **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm. Bài này trình bày một quy trình **chẩn đoán lan truyền ngược và cập nhật tham số** có thể áp dụng cho nhiều kiến trúc. Các ví dụ dùng PyTorch và tensor/gradient dạng đặc thông thường, trừ khi ghi rõ khác.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **tham số không có gradient**, **gradient bằng 0** và **có gradient nhưng không được cập nhật**.
2. Kiểm tra đường nối từ tham số qua phép tính forward, loss và backward đến optimizer.
3. Nhận diện lỗi do `requires_grad`, `detach`, `no_grad`, phép toán không khả vi, nhánh không được dùng, đăng ký tham số và param group.
4. Xây dựng phép đo gradient và độ dịch chuyển trọng số trước/sau `optimizer.step()` mà không làm thay đổi logic tối ưu.
5. Phân tích các trường hợp đặc biệt của gradient accumulation, clipping, mixed precision, huấn luyện phân tán và fine-tuning.
6. Chẩn đoán một ví dụ nhỏ, diễn giải bằng chứng và chọn biện pháp sửa đúng nguyên nhân.

## 1. Hiểu đúng chuỗi tính toán từ loss đến tham số

Một bước huấn luyện thông thường gồm các thao tác:

```mermaid
flowchart LR
    X[Input x] --> F[Forward]
    P[Parameters theta] --> F
    F --> Y[Prediction]
    T[Targets] --> L[Loss]
    Y --> L
    L --> B[Backward]
    B --> G[Gradients]
    G --> O[Optimizer step]
    P --> O
    O --> U[Parameters mới]
```

Với hàm mất mát vô hướng $L(\theta)$, lan truyền ngược sử dụng quy tắc dây chuyền để tính các đạo hàm $\partial L/\partial\theta_i$. Một trường hợp đơn giản, **SGD không momentum/weight decay**, cập nhật:

$$
\theta_i^{(t+1)}
= \theta_i^{(t)} - \eta\,\frac{\partial L}{\partial\theta_i},
$$

trong đó $\eta$ là learning rate. Với AdamW, SGD có momentum, gradient clipping hay weight decay, công thức cập nhật khác. Vì vậy **giá trị `p.grad` không phải lúc nào cũng bằng độ thay đổi tham số chia cho learning rate**.

Để một tham số được huấn luyện theo dự kiến, cần kiểm tra nhiều điều kiện:

- Tham số tồn tại và được đăng ký trong mô hình.
- `requires_grad=True` nếu dự kiến tính gradient tự động.
- Forward thực sự sử dụng tham số theo một đường **còn khả vi** đến loss đang gọi `backward()`.
- Gradient được tính, có giá trị phù hợp và không bị xóa trước khi optimizer sử dụng.
- Optimizer đang giữ đúng **đối tượng Parameter** và được thực hiện ở thời điểm thích hợp.
- Learning rate, clipping, precision, lịch cập nhật và trạng thái optimizer cho phép tạo ra thay đổi quan sát được.

Không phải **mọi** tham số đều cần gradient ở **mọi** batch. Ví dụ, mô hình mixture-of-experts chỉ kích hoạt một số expert; đầu phân loại phụ không dùng trong tác vụ hiện tại; hoặc phần encoder được chủ động freeze. Chẩn đoán phải xuất phát từ **kiến trúc và mục tiêu huấn luyện mong đợi**.

## 2. Ba triệu chứng phải tách riêng

| Quan sát | Ý nghĩa có thể có | Điều không nên kết luận |
| --- | --- | --- |
| `p.grad is None` sau backward | Gradient chưa được tạo/lưu cho `p`; tham số không tham gia đường loss, bị freeze, hoặc gradient đã bị reset về `None` | “Gradient bằng 0” |
| `p.grad` là tensor toàn 0 | Có tensor gradient, nhưng các đạo hàm quan sát ở bước này bằng 0; hoặc tensor gradient bằng 0 từ lần reset trước | “Tham số chắc chắn không bao giờ học” |
| `p.grad` khác 0, nhưng `p` không đổi sau step | Có thể thiếu trong optimizer, learning rate 0, không gọi/skip step, clipping, cập nhật quá nhỏ, v.v. | “Autograd bị hỏng” |
| `p` đổi dù gradient bằng 0 | Một số optimizer vẫn áp dụng weight decay hoặc trạng thái momentum khi tensor gradient hiện hữu | “Độ thay đổi hoàn toàn do gradient batch hiện tại” |

### 2.1. Vì sao `None` khác tensor 0?

`None` là **không có tensor gradient được lưu ở `.grad` tại thời điểm quan sát**. Tensor gồm toàn số 0 là **một tensor gradient thực sự tồn tại** nhưng mang các phần tử 0. Chúng có thể dẫn tới xử lý khác nhau trong optimizer.

Ví dụ, `optimizer.zero_grad(set_to_none=True)` xóa giá trị `.grad` bằng cách đặt `None`. Khi gọi `set_to_none=False`, các tham số **đã có tensor grad** có thể được đặt về 0. Nếu một tham số không được dùng trong forward hiện tại nhưng `.grad` từng tồn tại, sau khi reset về 0 nó vẫn có thể có tensor gradient bằng 0; điều đó không chứng minh tham số đã tham gia graph của batch mới.

**Thời điểm kiểm tra quan trọng:** hãy quan sát gradient **ngay sau `loss.backward()`, trước `optimizer.step()` và trước lần `zero_grad()` tiếp theo**. Khi debug độ hiện diện gradient, nên dùng `model.zero_grad(set_to_none=True)` trước backward để xóa gradient của *tất cả tham số model*, kể cả tham số không thuộc optimizer.

### 2.2. `requires_grad`, `is_leaf` và `grad_fn`

```python
import torch

w = torch.tensor([2.0], requires_grad=True)  # leaf tensor
y = w * 3.0                                 # non-leaf
loss = (y - 1.0).square().sum()

print(w.is_leaf)              # True
print(y.is_leaf)              # False
print(y.grad_fn is not None)  # True

loss.backward()
print(w.grad)                 # tensor([30.])
print(y.grad)                 # Thường là None; non-leaf không tự lưu .grad
```

Vì $L=(3w-1)^2$, tại $w=2$ ta có $\mathrm{d}L/\mathrm{d}w=2(3w-1)\cdot3=30$. Nếu cần kiểm tra gradient của tensor trung gian `y`, gọi `y.retain_grad()` **trước backward**. Điều này bổ sung lưu trữ gradient ở tensor trung gian, không biến nó thành tham số optimizer.

`grad_fn` hữu ích để phát hiện một kết quả có liên hệ autograd hay không, nhưng không thay thế kiểm tra **đường phụ thuộc thực sự tới từng tham số**: một loss có `grad_fn` vẫn có thể không phụ thuộc vào một tầng cụ thể.

## 3. Quy trình đo một bước huấn luyện chuẩn

Hãy ghi lại trạng thái ở các điểm cố định:

```text
1. Lấy batch và xác nhận shape/dtype/nhãn
2. Reset gradient của model để quan sát batch mới
3. Snapshot các tham số trước bước cập nhật
4. Forward -> tính loss
5. Backward -> đo gradient hiện diện, norm và giá trị hữu hạn
6. Kiểm tra parameter thuộc optimizer nào
7. optimizer.step() -> đo độ thay đổi tham số
8. Ghi kết quả theo tên tham số và điều kiện huấn luyện
```

### 3.1. Ví dụ tái hiện ba trạng thái

Mạng dưới đây có ba bộ phận:

1. `encoder` được sử dụng trong forward **và** có trong optimizer.
2. `classifier` được sử dụng và nhận gradient, nhưng **cố ý bị bỏ khỏi optimizer**.
3. `unused_head` có trong optimizer nhưng **không được gọi trong forward**.

```python
import torch
from torch import nn
import torch.nn.functional as F

torch.manual_seed(7)


class ToyNetwork(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Linear(3, 4)
        self.classifier = nn.Linear(4, 2)
        self.unused_head = nn.Linear(4, 2)

    def forward(self, x):
        hidden = torch.tanh(self.encoder(x))
        return self.classifier(hidden)


model = ToyNetwork()
features = torch.tensor(
    [[1.0, 0.0, 0.5],
     [0.0, 1.0, 1.0],
     [1.0, 1.0, 0.0],
     [0.5, -1.0, 0.5]],
    dtype=torch.float32,
)
targets = torch.tensor([0, 1, 1, 0], dtype=torch.long)

# CỐ Ý tạo lỗi: classifier bị bỏ khỏi optimizer;
# unused_head nằm trong optimizer nhưng không đi tới loss.
optimizer = torch.optim.SGD(
    list(model.encoder.parameters())
    + list(model.unused_head.parameters()),
    lr=0.1,
)

# Xóa .grad cho TẤT CẢ tham số của model, không chỉ optimizer.
model.zero_grad(set_to_none=True)
before = {
    name: p.detach().clone()
    for name, p in model.named_parameters()
}

logits = model(features)
loss = F.cross_entropy(logits, targets)
loss.backward()

optimizer_ids = {
    id(p)
    for group in optimizer.param_groups
    for p in group["params"]
}

gradient_report = {}
for name, p in model.named_parameters():
    grad = p.grad
    gradient_report[name] = {
        "in_optimizer": id(p) in optimizer_ids,
        "requires_grad": p.requires_grad,
        "grad_is_none": grad is None,
        "grad_norm": None if grad is None
        else grad.detach().float().norm().item(),
    }

optimizer.step()

for name, p in model.named_parameters():
    delta_norm = (p.detach() - before[name]).float().norm().item()
    info = gradient_report[name]
    print(
        f"{name:24s} "
        f"in_optimizer={info['in_optimizer']} "
        f"grad_none={info['grad_is_none']} "
        f"grad_norm={info['grad_norm']} "
        f"update_norm={delta_norm:.6g}"
    )
```

**Dự kiến khi quan sát** (không cần dựa vào một giá trị norm cụ thể):

| Nhóm tham số | Gradient sau backward | Có trong optimizer? | Sau `step()` |
| --- | --- | --- | --- |
| `encoder.weight`, `encoder.bias` | Có, thường khác 0 với dữ liệu trên | Có | Thay đổi |
| `classifier.weight`, `classifier.bias` | Có, thường khác 0 | **Không** | Không thay đổi |
| `unused_head.weight`, `unused_head.bias` | **None** | Có | Không thay đổi trong thiết lập này |

Ở đây sử dụng SGD không momentum/weight decay nên các kết luận về cập nhật đơn giản hơn. Việc `unused_head` không có grad trong ví dụ **không phải lỗi của autograd**: nó không tham gia forward được dùng để tạo loss.

### 3.2. Cách sửa cần dựa vào mục tiêu kiến trúc

Nếu cả `encoder` và `classifier` cần học:

```python
# Sau khi đã cố định mô hình/thiết bị, khởi tạo optimizer mới.
optimizer = torch.optim.SGD(
    list(model.encoder.parameters())
    + list(model.classifier.parameters()),
    lr=0.1,
)
```

Với `unused_head`, cần quyết định: **nếu head được dự kiến để học từ tác vụ hiện tại**, gọi nó trong forward và thêm loss tương ứng có ý nghĩa; **nếu head dành cho tác vụ khác**, gradient `None` ở batch này có thể đúng kỳ vọng. Không nên thêm một nhánh vào loss tùy tiện chỉ để nhìn thấy gradient.

### 3.3. Kiểm tra optimizer có giữ đúng đối tượng không

Optimizer không tự tra cứu model theo **tên** ở mỗi bước; nó giữ các tham chiếu `Parameter` đã được truyền khi khởi tạo. Nếu thay một layer bằng layer mới *sau khi* tạo optimizer, tham số mới có thể không nằm trong optimizer:

```python
model = nn.Sequential(nn.Linear(3, 4), nn.ReLU(), nn.Linear(4, 2))
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

model[2] = nn.Linear(4, 2)  # Tham số mới được đăng ký trên model
# optimizer vẫn giữ tham chiếu tới các tham số cũ của layer [2].

optimizer_ids = {
    id(p) for group in optimizer.param_groups for p in group["params"]
}
for name, p in model.named_parameters():
    if p.requires_grad and id(p) not in optimizer_ids:
        print("Thiếu trong optimizer:", name)
```

Giải pháp là tạo lại optimizer hoặc cập nhật param group có chủ đích sau thay đổi kiến trúc. Nếu cần giữ state của optimizer cũ, phải thiết kế bước chuyển state cẩn thận; không giả định state tương ứng theo tên khi hình dạng/đối tượng tham số thay đổi.

## 4. Vì sao một tham số không có gradient?

### 4.1. `requires_grad=False` hoặc toàn bộ mô hình bị freeze

```python
for p in model.encoder.parameters():
    p.requires_grad_(False)

# Những tham số này sẽ không được autograd tích lũy grad.
```

Freeze encoder thường là **chủ ý** trong transfer learning hoặc fine-tuning chỉ lớp cuối. Lỗi phát sinh khi một nhóm cần fine-tune nhưng `requires_grad` vẫn False, hoặc optimizer được xây dựng trước khi nhóm tham số được thay thế và không được cập nhật lại.

Khi mở khóa:

```python
for p in model.encoder.parameters():
    p.requires_grad_(True)
```

Sau đó, xác nhận tham số này **nằm trong optimizer** và có learning rate đúng. Chỉ đổi `requires_grad_(True)` không bảo đảm nó đã được thêm vào optimizer nếu optimizer trước đó chỉ nhận các tham số đang trainable.

### 4.2. Nhánh forward không được sử dụng để tạo loss

```python
class TwoHeadModel(nn.Module):
    def __init__(self):
        super().__init__()
        self.body = nn.Linear(3, 4)
        self.head_a = nn.Linear(4, 2)
        self.head_b = nn.Linear(4, 2)

    def forward(self, x):
        features = torch.tanh(self.body(x))
        return self.head_a(features), self.head_b(features)


task_model = TwoHeadModel()
# Dùng features và targets có shape [4,3], [4] từ ví dụ ở mục 3.
outputs_a, outputs_b = task_model(features)
task_model.zero_grad(set_to_none=True)
loss = F.cross_entropy(outputs_a, targets)
loss.backward()
print(task_model.head_b.weight.grad)  # None
```

Đoạn trên sử dụng batch `features` và `targets` của mục 3. Nếu loss chỉ dùng `outputs_a`, `head_b` không đóng góp vào loss nên `grad=None`. Nếu cả hai head cần học, phải định nghĩa **hai nhiệm vụ và các loss hợp lệ**, ví dụ $L=L_a+\lambda L_b$.

Tương tự, lớp bỏ qua bằng đường tắt (skip connection), expert không được routing vào batch, tầng dự phòng hoặc một tham số chưa dùng sau thay đổi kiến trúc có thể không nhận gradient.

### 4.3. Vô tình cắt đồ thị bằng `detach()`, `no_grad()` và `inference_mode()`

```python
x = torch.tensor([2.0], requires_grad=True)
y = x * 3

loss_good = y.square().sum()
loss_good.backward()                # x.grad nhận gradient

x.grad = None
loss_bad = y.detach().square().sum()
# loss_bad.backward()               # RuntimeError: tensor không có grad_fn
```

`detach()` cho tensor chia sẻ dữ liệu với nguồn nhưng không giữ liên kết gradient tới nguồn. `torch.no_grad()` và `torch.inference_mode()` dùng cho tính toán không cần autograd, thường phù hợp ở validation/inference nhưng **không nên bao toàn bộ forward train**.

```python
model.train()

# Sai nếu dự kiến tính gradient cho model từ logits:
with torch.no_grad():
    logits = model(inputs)

# Nếu logits không nối tới graph có tham số trainable,
# loss.backward() sẽ không thể tính gradient cho model.
```

**Lưu ý:** `model.eval()` *tự nó không tắt autograd*. Nó chuyển hành vi các module như Dropout và BatchNorm sang chế độ đánh giá. Ngược lại, `torch.no_grad()` điều khiển theo dõi gradient, không tự chuyển `model` sang eval. Hai cơ chế phải được hiểu tách biệt.

### 4.4. Tạo tensor mới từ kết quả rồi mất liên kết

Một nguồn lỗi thường gặp là chuyển giá trị tensor thành số Python hoặc NumPy, sau đó tạo một tensor mới để tính loss:

```python
x = torch.tensor([2.0], requires_grad=True)
intermediate = x * 3

python_value = intermediate.item()  # Giá trị Python; mất graph
detached_new = torch.tensor(python_value, requires_grad=True)
detached_new.square().backward()

print(detached_new.grad is not None)  # True
print(x.grad)                         # None: gradient không về x
```

Ở đây `detached_new` **có gradient của chính nó**, nhưng không liên hệ tới `x`. Trong code huấn luyện, giữ phép tính loss bằng các phép toán PyTorch hỗ trợ gradient:

```python
x = torch.tensor([2.0], requires_grad=True)
intermediate = x * 3
loss = intermediate.square().sum()
loss.backward()
print(x.grad)  # tensor([36.])
```

Tránh dùng `torch.tensor(existing_tensor)` để “bọc lại” tensor trung gian với hy vọng giữ đồ thị: thao tác tạo tensor mới có thể ngắt quan hệ gradient. Với danh sách tensor cần ghép, dùng `torch.stack` hoặc `torch.cat` phù hợp thay vì ép các phần tử thành số Python.

Các thao tác biến thành index hoặc giá trị rời rạc, như `argmax` rồi đưa index vào loss, cũng không cung cấp gradient cho phép chọn rời rạc theo cách thông thường. Nếu mục tiêu cần học qua một quyết định rời rạc, phải chọn hàm loss/cơ chế tối ưu phù hợp; không thể sửa bằng `requires_grad=True` trên index.

### 4.5. Module hoặc Parameter không được đăng ký

Một danh sách Python thuần chứa các `nn.Module` có thể khiến PyTorch không phát hiện tham số của các module bên trong:

```python
class BrokenBlocks(nn.Module):
    def __init__(self):
        super().__init__()
        self.blocks = [nn.Linear(4, 4), nn.Linear(4, 4)]  # Không đăng ký

    def forward(self, x):
        for block in self.blocks:
            x = torch.relu(block(x))
        return x


class RegisteredBlocks(nn.Module):
    def __init__(self):
        super().__init__()
        self.blocks = nn.ModuleList([
            nn.Linear(4, 4),
            nn.Linear(4, 4),
        ])

    def forward(self, x):
        for block in self.blocks:
            x = torch.relu(block(x))
        return x
```

Các tầng trong list Python **vẫn có thể tham gia autograd và tạo gradient** nếu forward gọi đến chúng; vấn đề là `model.parameters()`, `model.to(device)` và `state_dict()` có thể **không nhận diện** chúng. Hãy dùng `nn.ModuleList` hoặc `nn.ModuleDict` khi cần chứa các module, và `nn.ParameterList` hoặc `nn.ParameterDict` khi chứa tập tham số.

Tương tự, tensor thường với `requires_grad=True` được gán lên `self.some_weight` không tự được đăng ký như `nn.Parameter`:

```python
class RegisteredScale(nn.Module):
    def __init__(self):
        super().__init__()
        self.scale = nn.Parameter(torch.ones(1))
```

Đừng chỉ xem `p.grad` trên các tham số hiện ra từ `named_parameters()`. Trước tiên cần chắc chắn các trọng số dự kiến học đều **có mặt trong danh sách đó**.

## 5. Gradient tồn tại nhưng bằng 0 hoặc quá nhỏ

Một tensor gradient toàn 0 không nhất thiết là lỗi. Nó có thể là kết quả toán học đúng ở batch đang xét.

### 5.1. Hàm kích hoạt và vùng bão hòa

Với ReLU:

$$
\operatorname{ReLU}(z)=\max(0,z),
\qquad
\frac{\mathrm{d}\operatorname{ReLU}}{\mathrm{d}z}
=0 \quad\text{khi }z<0.
$$

Nếu neuron thường xuyên nhận giá trị âm trước ReLU, gradient truyền qua nhánh đó bằng 0; hiện tượng này thường được gọi là **dead ReLU** nếu neuron duy trì trạng thái không hoạt động trên dữ liệu đáng kể.

Với sigmoid/tanh, đạo hàm có thể rất nhỏ ở vùng bão hòa. Khi mạng sâu, nhiều đạo hàm nhỏ nhân với nhau dễ tạo **vanishing gradients**; nhiều độ khuếch đại lớn có thể tạo **exploding gradients**.

Các biện pháp cần thử có đối chứng: khởi tạo trọng số phù hợp, chuẩn hóa, residual connection, thay activation (ví dụ LeakyReLU trong trường hợp thích hợp), điều chỉnh learning rate và kiểm tra phân phối activation. Không khẳng định chỉ một thay đổi chắc chắn sửa được mọi tình huống.

### 5.2. Loss và mask loại hết tín hiệu học

Nếu tất cả vị trí target đều bị mask, gradient của tham số có thể không có đóng góp hữu ích. Ví dụ trong xử lý văn bản, sử dụng `ignore_index` cho mọi token của batch có thể khiến không còn mẫu hợp lệ để tính loss trung bình; một số triển khai sinh giá trị không hữu hạn. Cần kiểm tra **số token/số mẫu hợp lệ** trước khi tính loss.

Với bài toán ảnh segmentation, âm thanh hay chuỗi thời gian, hãy bảo đảm:

- Mask đúng quy ước của API: `True` là hợp lệ hay phải bỏ qua?
- Số phần tử tham gia loss lớn hơn 0.
- Loss có giá trị hữu hạn (`torch.isfinite(loss)`).
- Mục tiêu và dự đoán tương ứng đúng mẫu, đúng thời điểm, đúng lớp.

Nếu loss nhân với trọng số 0 vì nhầm cấu hình, cả một nhánh mô hình có thể nhận gradient bằng 0 mặc dù graph vẫn kết nối.

### 5.3. Gradient có thể triệt tiêu nhau trong batch

Một số thành phần gradient dương/âm có thể cộng lại thành 0 khi lấy trung bình trên batch. Điều này khác với việc graph bị ngắt. Cần quan sát gradient trên **nhiều batch**, kiểm tra thống kê theo layer và so sánh với loss trên từng mẫu hoặc một batch nhỏ có kiểm soát.

Gradient rất nhỏ cũng có thể do cách scale loss. Ví dụ, chia loss hai lần cho batch size có thể làm gradient thấp hơn mong đợi; cộng dồn gradient sai cách có thể khiến cập nhật lớn hoặc nhỏ hơn mục tiêu.

### 5.4. Theo dõi norm, phần tử 0 và giá trị không hữu hạn

```python
def describe_dense_grad(name, p):
    if p.grad is None:
        return {
            "name": name,
            "status": "None",
            "norm": None,
        }

    g = p.grad.detach().float()
    return {
        "name": name,
        "status": "tensor",
        "norm": g.norm().item(),
        "zero_fraction": (g == 0).float().mean().item(),
        "all_finite": bool(torch.isfinite(g).all().item()),
    }


for name, parameter in model.named_parameters():
    print(describe_dense_grad(name, parameter))
```

Hàm này dành cho **gradient đặc**. Một số embedding hoặc thao tác có `sparse=True` sinh gradient sparse; khi đó cần kiểm tra các giá trị được lưu (`coalesce().values()` khi phù hợp) và tránh chuyển một gradient sparse rất lớn thành dense chỉ để debug. Với mixed precision, norm và scale cần được diễn giải ở đúng thời điểm sau unscale.

## 6. Có gradient nhưng tham số không thay đổi

### 6.1. Chưa gọi `optimizer.step()` hoặc gọi sai thứ tự

Trình tự huấn luyện phổ biến:

```python
model.train()
optimizer.zero_grad(set_to_none=True)

predictions = model(inputs)
loss = criterion(predictions, targets)
loss.backward()

# Kiểm tra gradient / clipping (nếu có) tại đây
optimizer.step()
```

Nếu quên `step()`, gradient có thể tồn tại nhưng trọng số chưa đổi. Nếu `zero_grad` được gọi **sau backward và trước step**, gradient có thể bị xóa khiến cập nhật không xảy ra hoặc hành vi optimizer khác mong đợi.

### 6.2. Param group thiếu tham số, learning rate bằng 0

Kiểm tra toàn bộ `optimizer.param_groups`, không chỉ `optimizer.defaults["lr"]`:

```python
for group_idx, group in enumerate(optimizer.param_groups):
    lr = group.get("lr")
    print(group_idx, "lr=", lr, "num_params=", len(group["params"]))
```

Fine-tuning thường dùng learning rate khác nhau giữa backbone và head. Nhóm có `lr=0` sẽ không đổi trọng số từ bước gradient thông thường, dù vẫn nhận grad. Khi dùng scheduler, giá trị learning rate **hiện tại** có thể khác giá trị khởi tạo.

### 6.3. Clipping, optimizer state và độ chính xác số học

Một số nguyên nhân khiến `update_norm` rất nhỏ hoặc bằng 0:

- Gradient đã được **clip** mạnh, ví dụ ngưỡng norm đặt quá sát 0.
- Learning rate rất nhỏ hoặc scheduler đã giảm gần 0.
- Cập nhật quá nhỏ so với độ phân giải số học của dtype tham số, nhất là trong một số thiết lập precision thấp.
- Optimizer sử dụng momentum hoặc trạng thái tích lũy nên cập nhật **không tỷ lệ trực tiếp** với gradient batch.
- Chương trình đánh giá tham số **trước** khi gọi step, hoặc đo trên bản sao không cùng đối tượng đang dùng để dự đoán.
- Một nhánh điều kiện trong vòng train đã bỏ qua step ở batch cụ thể.

**Chú ý về weight decay:** với một số optimizer, tham số có tensor grad toàn 0 vẫn có thể thay đổi vì weight decay hoặc momentum. Ngược lại, tham số có `grad=None` thường bị bỏ qua hoàn toàn bởi nhiều optimizer PyTorch thông dụng. Vì thế, **`update_norm > 0` không chứng minh batch hiện tại tạo gradient khác 0**.

### 6.4. Mixed precision và bước cập nhật bị bỏ qua

Trong huấn luyện AMP với gradient scaling, một batch có gradient tràn số hoặc không hữu hạn có thể khiến `GradScaler` bỏ qua bước optimizer để tránh làm hỏng trọng số. Nếu chỉ thấy gradient xuất hiện mà không kiểm tra cơ chế skip, rất dễ chẩn đoán sai.

Luồng điển hình khi có gradient clipping:

```python
# Pseudocode AMP: giả định scaler, optimizer, model, loss đã được tạo.
scaler.scale(loss).backward()
scaler.unscale_(optimizer)  # Unscale trước khi kiểm tra/clip gradient
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
scaler.step(optimizer)      # Có thể bỏ qua optimizer.step nếu phát hiện inf/NaN
scaler.update()
```

Đây là **trích đoạn quy trình**, không phải ví dụ huấn luyện độc lập. API khởi tạo `GradScaler` tùy phiên bản PyTorch/thiết bị. Kiểm tra finite loss/grad và hành vi scaler khi debug. Không tự gọi `optimizer.step()` bổ sung sau khi scaler đã quyết định skip, vì sẽ phá cơ chế bảo vệ.

## 7. Đặt checkpoint quan sát đúng thời điểm

### 7.1. Đo `grad_norm` và `update_norm` có kiểm soát

Một phép kiểm tra hữu ích phải phân biệt **đã nhận gradient** với **đã thay đổi**:

$$
G_i = \left\|\nabla_{\theta_i}L\right\|_2,
\qquad
\Delta_i = \left\|\theta_i^{\mathrm{after}} -
\theta_i^{\mathrm{before}}\right\|_2.
$$

Có thể thêm độ dịch chuyển tương đối:

$$
R_i =
\frac{\Delta_i}{\left\|\theta_i^{\mathrm{before}}\right\|_2+\varepsilon},
\qquad \varepsilon > 0.
$$

```python
# Áp dụng cho tham số đặc, sau khi chắc chắn phép train step là hợp lệ.
# model, optimizer, loss đã được xác định ở phần code của ứng dụng.
before = {
    name: param.detach().clone()
    for name, param in model.named_parameters()
}

loss.backward()
grad_norms = {
    name: None if param.grad is None
    else param.grad.detach().float().norm().item()
    for name, param in model.named_parameters()
}

optimizer.step()

for name, param in model.named_parameters():
    distance = (
        param.detach().float() - before[name].float()
    ).norm().item()
    base = before[name].float().norm().item()
    relative = distance / (base + 1e-12)
    print(name, "grad_norm=", grad_norms[name],
          "update_norm=", distance, "relative=", relative)
```

Trích đoạn giả định **gradient đã được reset trước forward**, `loss` nối với đúng graph, và không có bước cập nhật ngầm khác xen vào. Khi dùng AMP, cần chỉnh vị trí đo để gradient được **unscale** trước khi đo/clipping; khi dùng gradient accumulation, chỉ đo cập nhật tại **bước thực sự gọi optimizer**.

Độ thay đổi 0 trong một bước không đủ kết luận mô hình vĩnh viễn không học. Kiểm tra thêm vài bước có dữ liệu khác, độ lớn tham số, dtype và learning rate.

### 7.2. Kiểm tra tham số ngoài optimizer bằng danh tính đối tượng

```python
def parameter_coverage(model, optimizer):
    tracked = {
        id(p)
        for group in optimizer.param_groups
        for p in group["params"]
    }
    for name, p in model.named_parameters():
        print(
            name,
            "requires_grad=", p.requires_grad,
            "in_optimizer=", id(p) in tracked,
        )


parameter_coverage(model, optimizer)
```

Kiểm tra này hữu ích sau khi:

- Thay một layer/adapter bằng đối tượng mới.
- Mở khóa backbone trong fine-tuning.
- Tạo các param group có learning rate khác nhau.
- Chuyển dtype/device hoặc thay đổi cách wrap model rồi xây dựng lại optimizer.

Để tránh tham chiếu cũ, cách an toàn thường là **hoàn thiện cấu trúc và chuyển model sang thiết bị/kiểu dữ liệu mong muốn trước khi khởi tạo optimizer**. Một số API/wrapper có quy tắc riêng nên cần làm theo quy trình của framework đang sử dụng.

### 7.3. Theo dõi gradient bằng hook khi cần

Nếu muốn phát hiện thời điểm một tensor thực sự nhận gradient trong backward, có thể đăng ký hook trên `Parameter`:

```python
handles = []

def make_log_hook(name):
    def log_hook(gradient):
        print(name, "backward_grad_norm=", gradient.detach().float().norm().item())
        return None  # Không thay đổi gradient
    return log_hook


for name, p in model.named_parameters():
    if p.requires_grad:
        handles.append(p.register_hook(make_log_hook(name)))

# Gọi forward, loss.backward() bình thường trong đoạn kiểm tra.

for handle in handles:
    handle.remove()
```

Hook chỉ chạy khi đường backward tạo gradient cho tensor được theo dõi. Nếu một nhánh không được sử dụng, hook của nó có thể không chạy. Hook cũng có chi phí và có thể tương tác với cơ chế tối ưu hóa/biên dịch; chỉ bật khi chẩn đoán, tháo hook sau khi dùng.

## 8. Gradient accumulation, freeze và huấn luyện phân tán

### 8.1. Gradient accumulation không step mỗi mini-batch

Khi mô phỏng batch hiệu dụng bằng nhiều micro-batch:

```python
accumulation_steps = 4
optimizer.zero_grad(set_to_none=True)

for step, (inputs, targets) in enumerate(train_loader):
    logits = model(inputs)
    loss = criterion(logits, targets) / accumulation_steps
    loss.backward()

    if (step + 1) % accumulation_steps == 0:
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
```

Đây là skeleton minh họa; phải xử lý **nhóm micro-batch cuối** nếu không đủ `accumulation_steps`, đặc biệt khi muốn chuẩn hóa loss chính xác theo số mẫu/token. Việc không thấy tham số đổi ở ba micro-batch đầu là **đúng thiết kế** nếu chỉ step ở micro-batch thứ tư.

Đo gradient sau từng micro-batch sẽ thấy gradient tích lũy. Nếu gọi `zero_grad` trong mỗi vòng, quá trình tích lũy bị xóa. Khi các micro-batch có kích thước khác nhau, chia loss đều theo số micro-batch không nhất thiết bằng gradient của trung bình trên toàn bộ mẫu/token.

### 8.2. Fine-tuning nhiều giai đoạn

Ví dụ huấn luyện head trước, sau đó mở khóa encoder:

```python
# Giai đoạn 1: chỉ học head
for p in model.encoder.parameters():
    p.requires_grad_(False)

optimizer = torch.optim.AdamW(
    model.classifier.parameters(), lr=1e-3
)

# ... train head ...

# Giai đoạn 2: mở khóa encoder
for p in model.encoder.parameters():
    p.requires_grad_(True)

# Tạo optimizer cho giai đoạn mới sau khi đã thiết kế param groups:
optimizer = torch.optim.AdamW(
    [
        {"params": model.encoder.parameters(), "lr": 1e-4},
        {"params": model.classifier.parameters(), "lr": 1e-3},
    ]
)
```

Đoạn này giả định mô hình có hai thuộc tính `encoder` và `classifier`. Khởi tạo optimizer mới sẽ reset trạng thái optimizer, vì vậy cần xem xét lịch huấn luyện và mục tiêu tiếp tục train nếu muốn giữ state. Việc mở khóa encoder nhưng quên đưa nó vào optimizer là lỗi rất phổ biến.

### 8.3. Gradient trong DDP hoặc graph có nhánh điều kiện

Với `DistributedDataParallel` (DDP), một số tham số có thể không được dùng ở các rank hoặc batch nhất định. Điều này quan trọng với mạng nhiều head, mixture-of-experts, graph có routing hoặc pipeline theo điều kiện. Khi có tham số không dùng, cần:

- Xác minh đó là **đúng kiến trúc** hay do nhánh forward không được gọi.
- Kiểm tra các rank có cùng chính sách bước train và loss không.
- Thiết lập tùy chọn xử lý unused parameters nếu framework/kiến trúc yêu cầu, sau khi hiểu chi phí và giới hạn của tùy chọn đó.
- Ghi lại thống kê gradient theo thời gian và rank khi có sự khác biệt.

Không nên bật `find_unused_parameters=True` chỉ để che một lỗi mất kết nối graph; tùy chọn này phục vụ cơ chế đồng bộ của DDP trong các điều kiện thích hợp, không tự tạo gradient cho tham số không dùng.

Trong tensor-parallel, gradient checkpointing, parameter sharding hoặc các wrapper cao cấp, tham số và gradient có thể được phân mảnh/biến đổi. Khi đó các phép kiểm tra `.grad`, snapshot và `named_parameters()` phải thích ứng với API của framework, không mặc định mọi rank có đầy đủ trọng số.

## 9. Các lỗi liên quan đến từng miền dữ liệu

| Miền | Ví dụ triệu chứng | Nguồn lỗi hay gặp | Cách kiểm tra |
| --- | --- | --- | --- |
| **Ảnh/CNN** | Tầng convolution đầu không đổi | Backbone bị freeze; ReLU không hoạt động; tham số không có trong optimizer | `requires_grad`, activation, gradient từng block và coverage optimizer |
| **Âm thanh** | Frontend học được rất chậm hoặc không có grad | Spectrogram được tính ngoài graph khi kỳ vọng học frontend; cắt graph giữa xử lý waveform và model | Kiểm tra frontend có thực sự cần train; theo dõi `grad_fn` và gradient của tham số frontend |
| **Văn bản/Transformer** | Embedding không đổi | Embedding bị freeze, token ID không xuất hiện, weight tying hoặc nhầm param group | Kiểm tra token xuất hiện, gradient embedding và tham số chia sẻ |
| **Chuỗi thời gian/RNN** | Gradient tầng đầu nhỏ dần | Chuỗi quá dài, đạo hàm tích lũy nhỏ, mask sai hoặc `detach` hidden state | Theo dõi gradient theo thời gian/tầng; xem ranh giới truncated BPTT |
| **Đồ thị/GNN** | Một số nhánh message passing không học | Sampling không tạo cạnh liên quan; node/edge mask sai; nhánh không được sử dụng | Kiểm tra batch graph, edge index, mask và gradient theo block |

**Gradient của embedding có thể thưa một cách hợp lệ:** nếu một token ID không xuất hiện trong batch, hàng embedding tương ứng có thể không nhận tín hiệu từ batch đó. Ngoài ra, một số ứng dụng dùng embedding sparse nên `.grad` có kiểu sparse, không tương đương “không có grad”.

**Truncated backpropagation through time (TBPTT)** thường chủ động `detach` hidden state giữa các đoạn chuỗi để giới hạn vùng lan truyền ngược. Điều đó có nghĩa gradient không chạy xuyên qua ranh giới đã detach, nhưng các tham số được dùng trong từng đoạn vẫn có thể nhận gradient. Cần phân biệt **rút ngắn đường lan truyền** với **làm mất gradient tham số**.

## 10. Quy trình chẩn đoán theo triệu chứng

```mermaid
flowchart TD
    A[Tham số dự kiến cần học không đổi] --> B{Có trong named_parameters?}
    B -- Không --> C[Kiểm tra ModuleList và nn.Parameter]
    B -- Có --> D{requires_grad?}
    D -- Không --> E[Kiểm tra freeze và fine-tuning]
    D -- Có --> F{grad sau backward?}
    F -- None --> G[Kiểm tra nhánh forward, detach và no_grad]
    F -- Tensor 0 --> H[Kiểm tra activation, mask, loss, batch]
    F -- Khác 0 --> I{Có trong optimizer?}
    I -- Không --> J[Kiểm tra tham chiếu và param groups]
    I -- Có --> K[Kiểm tra step, lr, scaler, clipping và dtype]
```

Để không mất thời gian vào các giả thuyết khó kiểm chứng, hãy tiến hành từ bằng chứng trực tiếp:

1. **Chọn đúng tham số kỳ vọng học.** In tên, shape, dtype, device và `requires_grad`. Nếu tham số vắng mặt trong `named_parameters()`, xem lại đăng ký module.
2. **Xác nhận một batch hợp lệ.** Kiểm tra shape, nhãn, mask, số mẫu hợp lệ, loss hữu hạn; dùng batch nhỏ với dữ liệu rõ ràng để tách lỗi.
3. **Reset và chạy đúng một forward/backward.** Dùng `model.zero_grad(set_to_none=True)` trước forward, rồi quan sát `loss.requires_grad`, `loss.grad_fn` và `p.grad` sau backward.
4. **Nếu gradient là None:** lần ngược từ loss qua các nhánh, các phép detach/no_grad, phép toán không khả vi, các tầng không được gọi; xem đó có phải hành vi dự kiến không.
5. **Nếu gradient bằng 0 hoặc rất nhỏ:** xem activation, mask, tỷ lệ loss, độ dài chuỗi, độ lớn gradient theo layer và nhiều batch khác nhau; kiểm tra finite.
6. **Nếu gradient khác 0:** xem optimizer có đúng đối tượng `Parameter`, learning rate thực tế, lịch gọi step, gradient clipping, mixed precision và nhánh skip.
7. **Đo thay đổi tham số sau step.** So snapshot trước/sau bằng `update_norm` và `relative_update_norm`; kiểm tra optimizer state, dtype và độ phân giải.
8. **Kiểm tra lại sau khi sửa.** Chạy trên một batch cố định, so sánh đường loss/gradient/trọng số, sau đó xác nhận trên nhiều batch và tập validation để tránh sửa lỗi kỹ thuật nhưng làm sai mục tiêu học.

### 10.1. Kiểm tra overfit một batch nhỏ

Một phép thử hữu ích là cho mô hình đủ năng lực học đi học lại **một batch nhỏ đã xác nhận nhãn đúng**, kiểm tra xem loss có giảm đáng kể không. Nếu không, cần điều tra gradient, learning rate, normalization, mục tiêu loss và data pipeline.

Phép thử này **không chứng minh mô hình tổng quát hóa** và cũng không luôn thành công khi có regularization mạnh, mô hình bị giới hạn năng lực, nhãn nhiễu hoặc đặc thù huấn luyện. Nó chỉ là một công cụ debug nhằm thu hẹp nguyên nhân.

### 10.2. Khi nào nên dùng `torch.autograd.grad`?

`torch.autograd.grad` cho phép yêu cầu gradient đối với các tensor cụ thể mà không nhất thiết tích lũy vào `.grad`:

```python
trainable = [
    p for p in model.parameters()
    if p.requires_grad
]

# Chỉ dùng cho loss thực sự tham gia autograd.
grads = torch.autograd.grad(
    loss,
    trainable,
    allow_unused=True,
    retain_graph=True,
)
print([g is None for g in grads])
```

Với `allow_unused=True` và cấu hình thích hợp, các tensor không được dùng trong graph có thể trả `None`, giúp phân biệt nhánh không được nối với loss. `retain_graph=True` cần thiết ở đây **nếu còn muốn gọi backward lại trên cùng graph**; việc giữ graph không cần thiết lâu sẽ làm tăng tiêu thụ bộ nhớ. Nếu loss hoàn toàn không có đường autograd, phải sửa nguồn vấn đề trước khi gọi hàm này.

## 11. Bài tập thực hành

### Bài 1 — Đọc kết quả chẩn đoán

Một mô hình có ba nhóm tham số:

| Nhóm | `requires_grad` | `grad` ngay sau backward | Trong optimizer | `update_norm` sau step |
| --- | --- | --- | --- | --- |
| Backbone | True | Norm = 0,12 | Có, lr = 0,001 | Lớn hơn 0 |
| Head A | True | Norm = 0,35 | Không | 0 |
| Head B | True | None | Có, lr = 0,001 | 0 |

Hãy nêu nguyên nhân **có cơ sở nhất** cho mỗi nhóm và bước kiểm tra tiếp theo. Có được kết luận Head B đã hỏng không?

### Bài 2 — Phát hiện tensor bị ngắt graph

Xét:

```python
x = torch.tensor([2.0], requires_grad=True)
y = 4 * x
z = torch.tensor(y.item(), requires_grad=True)
loss = z.square()
loss.backward()
```

`x.grad` và `z.grad` sẽ ra sao? Sửa code để đạo hàm về `x`. Tính đạo hàm mong đợi bằng tay.

### Bài 3 — Tìm lỗi optimizer

```python
model = nn.Sequential(nn.Linear(10, 8), nn.ReLU(), nn.Linear(8, 2))
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
model[2] = nn.Linear(8, 2)
```

Vì sao layer cuối mới có thể nhận gradient nhưng không được cập nhật? Làm thế nào kiểm tra chính xác bằng danh tính đối tượng?

### Bài 4 — Giải thích gradient bằng 0

Một lớp ReLU có hầu hết giá trị đầu vào trước activation âm, và gradient một số tham số gần 0 trong nhiều batch. Hãy nêu cách quan sát để phân biệt dead ReLU, loss/mask sai, học chậm do learning rate và lỗi không có gradient.

### Bài 5 — Mixed precision và accumulation

Vòng train dùng 4 micro-batch cho một optimizer step và có AMP/GradScaler. Bạn thấy `p.grad` tồn tại sau micro-batch đầu, nhưng trọng số không đổi; ở một số bước đầy đủ, scaler bỏ qua cập nhật. Hai hiện tượng này có nguyên nhân nào và khi nào cần sửa?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Backbone có gradient và được cập nhật như mong đợi. Head A nhận gradient nhưng không nằm trong optimizer; kiểm tra param group và thêm nó nếu cần học. Head B không có gradient ở bước này; kiểm tra có tham gia loss, bị detach hoặc là nhánh không sử dụng theo chủ đích. Chưa đủ dữ kiện để kết luận Head B hỏng.

**Bài 2:** `z.grad` có giá trị; `x.grad` là `None` do `item()` cắt graph. Sửa thành `loss = y.square()` rồi `backward()`. Khi $y=4x$, $L=16x^2$, nên $\mathrm{d}L/\mathrm{d}x=32x=64$ tại $x=2$.

**Bài 3:** Optimizer giữ tham chiếu `Parameter` cũ của layer `model[2]`. Dùng tập hợp `id(p)` từ param groups so với `id(p)` của `model.named_parameters()`; tạo lại optimizer hoặc cập nhật param group có chủ đích sau khi thay layer.

**Bài 4:** In phân phối activation trước/sau ReLU, tỷ lệ 0, norm và `zero_fraction` của gradient; xác nhận số phần tử loss hợp lệ; kiểm tra loss hữu hạn và sự thay đổi trên nhiều batch. Lỗi graph sẽ thường biểu hiện `grad=None` khi reset bằng `set_to_none=True`, còn vùng ReLU không hoạt động có thể tạo tensor grad bằng 0.

**Bài 5:** Không update ở micro-batch đầu là đúng nếu chỉ step sau mỗi 4 micro-batch. Trong AMP, overflow/gradient không hữu hạn có thể khiến GradScaler bỏ qua optimizer step; cần xem giá trị hữu hạn, scale, cấu hình AMP và diễn biến loss trước khi thay đổi logic.

</details>

## Tổng kết

Để phát hiện tham số không được cập nhật, đừng chỉ xem loss và đừng quy mọi trường hợp về “mất gradient”. **`grad=None`**, **gradient tensor bằng 0**, **gradient khác 0 nhưng không có update** và **update xảy ra do optimizer state/weight decay** là các tình huống khác nhau. Quy trình chẩn đoán tốt kiểm tra theo thứ tự: *đăng ký tham số → kết nối graph → backward → param group → step → độ thay đổi trọng số*.

Trong thực nghiệm học sâu, một lớp không đổi có thể là lỗi hoặc lựa chọn có chủ đích (freeze, expert không được kích hoạt, head phụ). Hãy nêu rõ kỳ vọng, đo trên một batch đủ kiểm soát, lưu lại cấu hình optimizer và so sánh trên nhiều batch. Chỉ khi đó mới có bằng chứng vững chắc để sửa pipeline và đánh giá tác động của thay đổi tới kết quả huấn luyện.
