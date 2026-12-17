# Forward pass và kiểm tra kích thước qua từng layer

Trong module **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Để làm những việc đó, trước hết cần kiểm soát **forward pass**: hành trình một batch dữ liệu đi qua từng layer để tạo đầu ra.

Với mạng truyền thẳng (*feedforward neural network*), các phép biến đổi được áp dụng lần lượt, từ đầu vào đến đầu ra. Chỉ cần hiểu sai một trục của tensor hoặc chọn nhầm `in_features` là mô hình có thể báo lỗi; nguy hiểm hơn, một số phép `reshape` hoặc broadcasting sai vẫn chạy mà làm hỏng ý nghĩa dữ liệu. Vì vậy, **kiểm tra kích thước qua từng layer** là một phần của thiết kế mô hình, không chỉ là mẹo sửa lỗi khi chạy chương trình.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích forward pass, activation, logits, output và mối liên hệ với loss/backpropagation.
2. Suy ra shape sau `Linear`, activation, normalization, dropout, flatten, pooling, nối nhánh và residual.
3. Tính số tham số của một MLP từ kích thước layer; phát hiện kiến trúc có số tham số quá lớn.
4. Đọc và ghi lại shape theo batch và theo trục đặc trưng cho ảnh, âm thanh, văn bản, chuỗi thời gian, đồ thị.
5. Viết PyTorch chạy được để kiểm tra shape tự động và truy vết đầu vào/đầu ra từng layer.
6. Thiết kế bài kiểm tra forward pass trước khi huấn luyện, bao gồm batch size 1 và nhiều batch size khác nhau.

## 1. Forward pass là gì?

Một layer nhận tensor đầu vào và trả một tensor đầu ra. Trong mạng truyền thẳng, đầu ra layer trước là đầu vào layer sau. Ví dụ mạng gồm hai tầng tuyến tính và một hàm kích hoạt:

\[
\begin{aligned}
z_1 &= xW_1^{\mathsf T}+b_1,\\
h_1 &= \operatorname{ReLU}(z_1),\\
z_2 &= h_1W_2^{\mathsf T}+b_2.
\end{aligned}
\]

Ở đây \(x\) là dữ liệu đầu vào, \(W_1,W_2\) là các ma trận trọng số, \(b_1,b_2\) là bias, \(z_1,z_2\) là đầu ra tuyến tính và \(h_1\) là biểu diễn ẩn sau activation.

Trong bài toán phân loại nhiều lớp, \(z_2\) thường là **logits** — điểm số chưa chuẩn hóa cho từng lớp. Một hàm loss, chẳng hạn cross-entropy, so sánh logits với nhãn. **Forward pass** tính đầu ra và loss; **backpropagation** dùng gradient để tìm thay đổi trọng số; **optimizer** thực sự cập nhật trọng số. Forward pass tự nó không cập nhật tham số.

```mermaid
flowchart LR
    X["Input x: (B, D)"] --> L1["Linear D → H"]
    L1 --> Z1["z₁: (B, H)"]
    Z1 --> ACT["Activation"]
    ACT --> H1["h₁: (B, H)"]
    H1 --> L2["Linear H → C"]
    L2 --> OUT["Logits: (B, C)"]
    OUT --> LOSS["Loss(logits, target)"]
```

Các ký hiệu xuyên suốt bài:

| Ký hiệu | Ý nghĩa |
|---|---|
| \(B\) | Batch size: số mẫu được xử lý cùng một lần forward |
| \(D\) hoặc \(D_{\mathrm{in}}\) | Số đặc trưng của mỗi mẫu ở đầu vào một layer |
| \(H\) | Số đặc trưng/kích thước tầng ẩn |
| \(C\) | Số lớp hoặc số chiều đầu ra cho bài toán cụ thể |
| \(T,L\) | Số bước thời gian hoặc chiều dài chuỗi |
| \(N\) | Có thể là số mẫu hoặc số nút tùy ngữ cảnh; phải định nghĩa rõ |

**Shape luôn đi cùng ý nghĩa trục.** Tensor `(32, 128)` có thể đại diện 32 ảnh đã trích đặc trưng 128 chiều, hoặc 32 nút với 128 đặc trưng/nút. Hai tensor có cùng shape có thể yêu cầu cách huấn luyện khác nhau.

## 2. Quy tắc kích thước của Linear layer

Trong PyTorch, `nn.Linear(in_features, out_features)` tính biến đổi affine trên **trục cuối**:

\[
y=xW^{\mathsf T}+b.
\]

Với input shape \((B,D_{\mathrm{in}})\):

\[
\begin{aligned}
x&\in\mathbb R^{B\times D_{\mathrm{in}}},\\
W&\in\mathbb R^{D_{\mathrm{out}}\times D_{\mathrm{in}}},\\
b&\in\mathbb R^{D_{\mathrm{out}}},\\
y&\in\mathbb R^{B\times D_{\mathrm{out}}}.
\end{aligned}
\]

Bias được broadcast qua trục batch. Nếu input là \((B,T,D_{\mathrm{in}})\), `nn.Linear` vẫn biến đổi **trục cuối**, nên output có shape \((B,T,D_{\mathrm{out}})\); \(B\) và \(T\) không đổi.

```python
import torch
from torch import nn

layer = nn.Linear(in_features=5, out_features=12)
x = torch.randn(32, 5)
y = layer(x)

print(tuple(x.shape))             # (32, 5)
print(tuple(layer.weight.shape))  # (12, 5)
print(tuple(layer.bias.shape))    # (12,)
print(tuple(y.shape))             # (32, 12)

seq = torch.randn(8, 100, 5)
seq_out = layer(seq)
print(tuple(seq_out.shape))       # (8, 100, 12)
```

**Số tham số** của Linear có bias:

\[
P_{\mathrm{linear}}=D_{\mathrm{in}}D_{\mathrm{out}}+D_{\mathrm{out}}
=(D_{\mathrm{in}}+1)D_{\mathrm{out}}.
\]

Ví dụ `Linear(5, 12)` có \(5\times12+12=72\) tham số. Nếu `bias=False`, nó chỉ có \(5\times12=60\) tham số. **Batch size không làm thay đổi số tham số**; batch size chỉ ảnh hưởng số mẫu và kích thước tensor trung gian.

### 2.1. Vì sao trọng số trong PyTorch có shape ngược với sơ đồ đại số quen thuộc?

Một số tài liệu dùng vector cột và viết \(z=Wx+b\), trong đó \(W\) có shape \((D_{\mathrm{out}},D_{\mathrm{in}})\). Khi biểu diễn batch thành **các hàng**, PyTorch tính \(XW^{\mathsf T}+b\). Hai cách viết tương đương nếu thống nhất quy ước vector/hàng. Không chuyển vị trọng số thủ công khi gọi `nn.Linear` — module đã thực hiện phép tính phù hợp.

## 3. Tính forward pass bằng tay với mạng nhỏ

Xét **một mẫu** có hai đặc trưng:

\[
x=\begin{bmatrix}1 & 2\end{bmatrix}
\quad\text{(shape }1\times2\text{).}
\]

Layer 1 có hai neuron, dùng:

\[
W_1=\begin{bmatrix}1&-1\\2&1\end{bmatrix},
\qquad
b_1=\begin{bmatrix}0&-1\end{bmatrix}.
\]

Vì \(W_1\) có shape \((2,2)\):

\[
\begin{aligned}
z_1&=xW_1^{\mathsf T}+b_1\\
   &=\begin{bmatrix}1&2\end{bmatrix}
     \begin{bmatrix}1&2\\-1&1\end{bmatrix}
     +\begin{bmatrix}0&-1\end{bmatrix}\\
   &=\begin{bmatrix}-1&3\end{bmatrix},\\
h_1&=\operatorname{ReLU}(z_1)=\begin{bmatrix}0&3\end{bmatrix}.
\end{aligned}
\]

Layer 2 có ba đầu ra:

\[
W_2=\begin{bmatrix}1&2\\-1&1\\0&1\end{bmatrix},
\qquad b_2=\begin{bmatrix}0&0&0\end{bmatrix}.
\]

Do đó:

\[
z_2=h_1W_2^{\mathsf T}+b_2
=\begin{bmatrix}6&3&3\end{bmatrix},
\]

có shape \((1,3)\). Nếu đây là ba lớp loại trừ nhau, dự đoán theo logits là lớp có chỉ số 0. Xác suất softmax của lớp đó là:

\[
\frac{e^6}{e^6+e^3+e^3}
=\frac{1}{1+2e^{-3}}\approx0{,}9094.
\]

Nếu nhãn đúng là lớp 0, cross-entropy là \(-\log(0{,}9094)\approx0{,}0949\). Với PyTorch, **đưa logits trực tiếp vào `F.cross_entropy`**; không áp dụng softmax trước vì loss đã xử lý phép này ổn định số.

```python
import torch
from torch import nn
from torch.nn import functional as F

linear1 = nn.Linear(2, 2)
linear2 = nn.Linear(2, 3)

# Gán trọng số minh họa, không theo dõi thao tác copy trong autograd.
with torch.no_grad():
    linear1.weight.copy_(torch.tensor([[1., -1.], [2., 1.]]))
    linear1.bias.copy_(torch.tensor([0., -1.]))
    linear2.weight.copy_(torch.tensor([[1., 2.], [-1., 1.], [0., 1.]]))
    linear2.bias.zero_()

x = torch.tensor([[1., 2.]])       # (1, 2)
z1 = linear1(x)                   # (1, 2)
h1 = F.relu(z1)                   # (1, 2)
logits = linear2(h1)              # (1, 3)
target = torch.tensor([0])        # (1,), dtype int64
loss = F.cross_entropy(logits, target)

print("z1:", z1)                  # [[-1., 3.]]
print("h1:", h1)                  # [[0., 3.]]
print("logits:", logits)          # [[6., 3., 3.]]
print("loss:", loss.item())       # xấp xỉ 0.0949
```

Ví dụ này làm rõ: mỗi neuron lớp mới kết hợp **toàn bộ đặc trưng ở trục cuối** của layer trước, rồi activation đưa phi tuyến vào mạng. Chỉ xếp nhiều `Linear` liên tiếp **mà không có activation phi tuyến ở giữa** vẫn tương đương một phép affine duy nhất, dù cách tham số hóa và cách huấn luyện có thể khác.

## 4. Quy tắc shape qua các layer truyền thẳng thường gặp

| Layer / phép biến đổi | Ví dụ input | Ví dụ output | Quy tắc cần nhớ |
|---|---|---|---|
| `nn.Linear(D,H)` | `(B,D)` | `(B,H)` | Đổi trục cuối \(D\to H\) |
| `nn.Linear(D,H)` trên chuỗi | `(B,T,D)` | `(B,T,H)` | Giữ mọi trục trước trục feature |
| `ReLU`, `GELU`, `Sigmoid`, `Tanh` | `(B,H)` | `(B,H)` | Hàm activation theo từng phần tử, không đổi shape |
| `nn.Dropout(p)` | `(B,H)` | `(B,H)` | Không đổi shape; hành vi khác train/eval |
| `nn.LayerNorm(H)` | `(B,H)` hoặc `(B,T,H)` | Cùng shape | Chuẩn hóa trên chiều đã khai báo |
| `nn.BatchNorm1d(H)` | `(B,H)` | `(B,H)` | Chú ý chiều channel và trạng thái train/eval |
| `nn.Flatten(start_dim=1)` | `(B,C,H,W)` | `(B,C H W)` | Gộp các chiều sau batch thành một trục |
| `torch.mean(x, dim=1)` | `(B,T,H)` | `(B,H)` | Gộp trục thời gian; có thể cần mask |
| `torch.cat([a,b],dim=-1)` | `(B,H_1)` và `(B,H_2)` | `(B,H_1+H_2)` | Các trục khác trục nối phải bằng nhau |
| `a+b` (residual) | `(B,H)` và `(B,H)` | `(B,H)` | Hai nhánh phải tương thích; tránh broadcasting không mong muốn |

**Không suy ra số tham số từ kích thước output đơn thuần.** Activation, dropout và flatten không có tham số học được; Linear có trọng số và thường có bias; LayerNorm thường có các tham số affine nhưng có thể cấu hình tắt. BatchNorm thường có các tham số affine và buffer thống kê, cần phân biệt **tham số học được** với **buffer không cập nhật bằng optimizer**.

### 4.1. Activation giữ shape nhưng thay đổi giá trị

Ví dụ ReLU trả \(\max(0,z)\), GELU là một kích hoạt trơn phổ biến, sigmoid đưa giá trị về khoảng \((0,1)\), tanh về \((-1,1)\). Với tensor \((B,H)\), chúng thường giữ nguyên shape. Tuy nhiên, chọn activation còn ảnh hưởng gradient, khả năng mô hình hóa và độ ổn định; shape đúng chưa đảm bảo mô hình sẽ học tốt.

### 4.2. Dropout và normalization giữ shape

`nn.Dropout(p=0.2)` trong training đặt ngẫu nhiên một tỷ lệ phần tử về 0 và điều chỉnh tỉ lệ phần tử còn lại để giữ kỳ vọng, còn trong evaluation nó hoạt động như phép đồng nhất. Shape không đổi. `BatchNorm1d` có hành vi train/eval khác nhau và có thể không phù hợp với batch size 1 ở training trên tensor chỉ có một giá trị cho mỗi channel; `LayerNorm` thường thuận tiện hơn cho một số bài toán chuỗi hoặc batch nhỏ. Việc thay normalization **không làm đổi shape** nhưng có thể làm đổi rõ rệt kết quả huấn luyện.

```python
import torch
from torch import nn

x = torch.randn(8, 32)
layers = [
    nn.ReLU(),
    nn.GELU(),
    nn.LayerNorm(32),
    nn.Dropout(p=0.2),
]
for layer in layers:
    y = layer(x)
    assert y.shape == x.shape
```

### 4.3. Nối nhánh và residual connection

Trong một mạng có hai nguồn đặc trưng:

```python
image_features = torch.randn(16, 128)
tabular_features = torch.randn(16, 12)
combined = torch.cat([image_features, tabular_features], dim=-1)
assert combined.shape == (16, 140)
fusion = nn.Linear(140, 64)
assert fusion(combined).shape == (16, 64)
```

Với **residual connection**, nếu cộng trực tiếp \(y=f(x)+x\), hai tensor cần có shape tương thích; để tránh broadcast sai ngầm, thường muốn **trùng hoàn toàn**. Nếu nhánh \(f(x)\) có 128 đặc trưng còn \(x\) có 64, có thể dùng một projection `Linear(64,128)` cho skip connection:

```python
x = torch.randn(16, 64)
main = nn.Sequential(nn.Linear(64, 128), nn.ReLU())(x)
skip = nn.Linear(64, 128)(x)
assert main.shape == skip.shape == (16, 128)
y = main + skip
```

## 5. Thiết kế và kiểm tra một MLP nhiều layer

Xét bài toán phân loại có **16 đặc trưng đầu vào**, **3 lớp** và một batch \(B=32\). Thiết kế:

```text
x: (32, 16)
 └─ Linear(16, 32)  ──────────────> (32, 32)
     └─ ReLU        ──────────────> (32, 32)
         └─ LayerNorm(32) ────────> (32, 32)
             └─ Dropout(0.2) ─────> (32, 32)
                 └─ Linear(32, 8)  > (32, 8)
                     └─ ReLU      > (32, 8)
                         └─ Linear(8, 3) > (32, 3) logits
                             └─ CrossEntropy với target (32,) -> scalar loss
```

### 5.1. Bảng tính shape và tham số

| Bước | Input shape | Output shape | Số tham số học được |
|---|---|---|---:|
| Input | — | `(32,16)` | 0 |
| `Linear(16,32)` | `(32,16)` | `(32,32)` | \(16\times32+32=544\) |
| `ReLU` | `(32,32)` | `(32,32)` | 0 |
| `LayerNorm(32)` mặc định | `(32,32)` | `(32,32)` | \(32+32=64\) |
| `Dropout(0.2)` | `(32,32)` | `(32,32)` | 0 |
| `Linear(32,8)` | `(32,32)` | `(32,8)` | \(32\times8+8=264\) |
| `ReLU` | `(32,8)` | `(32,8)` | 0 |
| `Linear(8,3)` | `(32,8)` | `(32,3)` | \(8\times3+3=27\) |
| **Tổng** | | | **899** |

Con số 899 là số **tham số học được** khi giữ cấu hình mặc định của các layer trên; không tính activation tạm và trạng thái của optimizer.

### 5.2. PyTorch: forward, loss, backward và một bước optimizer

```python
import torch
from torch import nn
from torch.nn import functional as F

torch.manual_seed(42)
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

model = nn.Sequential(
    nn.Linear(16, 32),
    nn.ReLU(),
    nn.LayerNorm(32),
    nn.Dropout(p=0.2),
    nn.Linear(32, 8),
    nn.ReLU(),
    nn.Linear(8, 3),
).to(device)

x = torch.randn(32, 16, dtype=torch.float32, device=device)
y = torch.randint(0, 3, (32,), dtype=torch.long, device=device)

assert sum(p.numel() for p in model.parameters()) == 899
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

model.train()
optimizer.zero_grad()
logits = model(x)                  # Forward pass: (32, 3)
assert logits.shape == (32, 3)
assert y.shape == (32,)
loss = F.cross_entropy(logits, y)
loss.backward()                    # Tính gradient
optimizer.step()                   # Cập nhật trọng số

print("Input:", tuple(x.shape))
print("Logits:", tuple(logits.shape))
print("Loss:", float(loss.detach().cpu()))
print("Số tham số:", sum(p.numel() for p in model.parameters()))
```

Dữ liệu ngẫu nhiên chỉ để xác minh shape và đường chạy của mô hình; nó **không chứng minh mô hình phân loại tốt**. Trong thí nghiệm thật, dữ liệu train/validation/test, nhãn, preprocessing và metric phải được thiết kế theo mục tiêu dự đoán.

**Tại sao không có `Softmax` ở cuối?** `F.cross_entropy` dành cho logits và nhãn chỉ số lớp, thực hiện phép chuẩn hóa thích hợp bên trong. Khi cần hiển thị xác suất ở inference, mới áp dụng `torch.softmax(logits, dim=-1)`. Dự đoán lớp đơn giản có thể dùng `logits.argmax(dim=-1)`.

## 6. Truy vết kích thước tự động qua từng layer

Một phương pháp đơn giản là đi từng module trong `nn.Sequential` và in shape. Phương pháp này dễ hiểu, hữu ích khi mới học MLP, nhưng không biểu diễn đầy đủ các mô hình có nhánh, phép cộng skip, thao tác tensor thủ công trong `forward`.

### 6.1. Trace từng bước trong Sequential

```python
sample = torch.randn(4, 16, device=device)
model.eval()  # Dropout tắt chế độ ngẫu nhiên khi đánh giá

with torch.inference_mode():
    activation = sample
    print("Input:", tuple(activation.shape))
    for index, layer in enumerate(model):
        before = tuple(activation.shape)
        activation = layer(activation)
        after = tuple(activation.shape)
        print(f"{index:02d} {layer.__class__.__name__:12s}: {before} -> {after}")

assert activation.shape == (4, 3)
```

Kết quả shape mong đợi: `(4,16) → (4,32) → (4,32) → (4,32) → (4,32) → (4,8) → (4,8) → (4,3)`. Batch size từ 32 đổi thành 4 nhưng số đặc trưng ở từng layer **giữ nguyên**.

### 6.2. Dùng forward hooks cho model có nhiều module

`register_forward_hook` cho phép ghi lại đầu vào/đầu ra của module khi forward thực sự chạy. Hook không tự ghi được mọi thao tác hàm/tensor như `torch.cat`, `reshape` hoặc `+` nếu các phép đó không nằm trong một module riêng; cần kết hợp `assert` trong `forward` hoặc cơ chế tracing phù hợp.

```python
def trace_leaf_modules(model, x):
    rows = []
    handles = []

    def make_hook(name):
        def hook(module, inputs, output):
            if (
                len(inputs) > 0
                and isinstance(inputs[0], torch.Tensor)
                and isinstance(output, torch.Tensor)
            ):
                rows.append((
                    name,
                    tuple(inputs[0].shape),
                    tuple(output.shape),
                ))
        return hook

    try:
        for name, layer in model.named_modules():
            # Chỉ hook các module lá để tránh ghi trùng Sequential cha.
            if name and not list(layer.children()):
                handles.append(layer.register_forward_hook(make_hook(name)))

        model.eval()
        with torch.inference_mode():
            output = model(x)
    finally:
        for handle in handles:
            handle.remove()  # Không để lại hook sau khi kiểm tra.

    return output, rows

probe = torch.randn(2, 16, device=device)
output, rows = trace_leaf_modules(model, probe)
for name, shape_in, shape_out in rows:
    print(name, shape_in, "->", shape_out)
assert output.shape == (2, 3)
```

Lưu ý: hook là công cụ **debug**, không phải một phần bắt buộc của training loop. Nếu module được gọi nhiều lần, hook có thể ghi nhiều lần; với module nhận hoặc trả tuple/dict cần xử lý cấu trúc đầu vào/đầu ra thay vì giả định luôn là một tensor. Sau khi lấy thông tin, **remove hook** để tránh chi phí và thay đổi hành vi không cần thiết.

### 6.3. Assert tại ranh giới kiến trúc

Với mô hình tự viết nhiều nhánh, nên đặt kiểm tra ở nơi kết hợp đầu vào:

```python
class TwoBranchMLP(nn.Module):
    def __init__(self):
        super().__init__()
        self.image_head = nn.Linear(128, 32)
        self.meta_head = nn.Linear(12, 8)
        self.classifier = nn.Linear(40, 3)

    def forward(self, image_features, metadata):
        assert image_features.ndim == 2 and image_features.shape[-1] == 128
        assert metadata.ndim == 2 and metadata.shape[-1] == 12
        assert image_features.shape[0] == metadata.shape[0]
        a = torch.relu(self.image_head(image_features))  # (B, 32)
        b = torch.relu(self.meta_head(metadata))          # (B, 8)
        x = torch.cat([a, b], dim=-1)                     # (B, 40)
        assert x.shape[-1] == 40
        return self.classifier(x)                         # (B, 3)

branch = TwoBranchMLP()
logits = branch(torch.randn(5, 128), torch.randn(5, 12))
assert logits.shape == (5, 3)
```

Ở đây `assert` bảo vệ ý nghĩa trục batch và feature. Nếu metadata của 5 người bị sắp sai thứ tự tương ứng với ảnh của họ, **shape vẫn hợp lệ**: cần thêm `sample_id` và kiểm tra đồng bộ dữ liệu ngay trong pipeline. Kiểm tra shape là điều kiện cần nhưng không đủ cho dữ liệu đúng.

## 7. Tránh các lỗi shape thường gặp

| Triệu chứng | Nguyên nhân điển hình | Cách kiểm tra/sửa |
|---|---|---|
| `mat1 and mat2 shapes cannot be multiplied` | Trục cuối input không bằng `in_features` | In `x.shape` và `layer.weight.shape`; chỉnh kiến trúc/đầu vào đúng ý nghĩa |
| Dùng `reshape` nhưng mô hình chạy sai | Đã nhóm lại các phần tử, không hoán đổi trục | Dùng `transpose`/`permute` khi chuyển giữa `(B,T,F)` và `(B,F,T)` |
| Mất batch dimension khi \(B=1\) | Gọi `squeeze()` không chỉ định trục | Dùng `squeeze(dim=...)` hoặc giữ nguyên batch |
| Logits `(B,C)`, target `(B,1)` với cross-entropy chỉ số | Nhãn còn một trục thừa | Chỉ bỏ **trục nhãn thừa**: `target.squeeze(-1)`; không bỏ batch |
| Target `(B,)` nhưng output hồi quy `(B,1)` | Broadcasting có thể tạo `(B,B)` trong loss | Cho target shape `(B,1)` hoặc output `(B,)` theo hợp đồng |
| `torch.cat` báo kích thước khác nhau | Các trục ngoài chiều nối không khớp | So sánh batch, time và feature ở cả hai nhánh |
| Cộng residual báo lỗi hoặc kết quả shape lạ | Feature của nhánh skip và main khác nhau | Dùng projection nếu cần và kiểm tra shape chính xác |
| `expected all tensors to be on the same device` | Model và dữ liệu ở CPU/GPU khác nhau | Kiểm tra `.device` và chuyển cùng device |
| `expected scalar type Long`/lỗi target | Dtype nhãn không phù hợp với loss | Với class-index CE: target nguyên `long`, logits số thực |
| MLP trên ảnh quá nhiều tham số | Flatten ảnh lớn rồi nối một Linear rộng | Tính tham số; cân nhắc CNN/pooling/feature extractor |
| Tưởng BatchNorm/Dropout giữ cùng giá trị khi eval | Chế độ train/eval khác nhau | Dùng `model.train()` khi huấn luyện, `model.eval()` khi đánh giá |

### 7.1. Broadcasting có thể gây lỗi không báo exception

```python
pred = torch.randn(8, 1)    # Dự đoán một số/mẫu
target = torch.randn(8)     # Giá trị đích chưa đúng shape
print((pred - target).shape)  # (8, 8), không phải (8, 1)

target = target.unsqueeze(-1)
assert (pred - target).shape == (8, 1)
```

Khi dùng loss hồi quy như MSE, đôi khi thư viện phát cảnh báo về shape sai nhưng không thể dựa vào cảnh báo để ngăn mọi lỗi. Hãy chủ động kiểm tra `pred.shape == target.shape` nếu bài toán yêu cầu khớp từng phần tử.

### 7.2. `view`, `reshape` và `flatten`: shape đúng chưa chắc dữ liệu đúng

```python
x = torch.tensor([[[1., 2., 3.], [4., 5., 6.]]])  # (1, 2, 3)
as_features = x.reshape(1, 3, 2)
permuted = x.permute(0, 2, 1)
print(as_features[0])   # [[1, 2], [3, 4], [5, 6]]
print(permuted[0])      # [[1, 4], [2, 5], [3, 6]]
```

Cả hai có shape `(1,3,2)` nhưng ý nghĩa hoàn toàn khác nhau. Chỉ dùng `flatten(start_dim=1)` khi muốn gộp các chiều theo **thứ tự phần tử hiện tại**, ví dụ ảnh `(B,C,H,W)` đưa vào MLP. Nếu muốn đổi trục, cần hoán vị trước.

## 8. Forward pass theo đặc điểm của từng loại dữ liệu

MLP xử lý đặc trưng dạng vector; trong nhiều bài toán thực, một encoder chuyên biệt tạo embedding trước khi đưa qua các dense layers. Luôn ghi shape **ngay tại giao diện giữa encoder và head**.

| Dữ liệu | Input minh họa | Đưa vào MLP/head | Output minh họa |
|---|---|---|---|
| **Ảnh** | `(B,3,32,32)` | Flatten `(B,3072)`, hoặc CNN tạo `(B,D)` | Phân loại `(B,C)` |
| **Âm thanh** | Waveform `(B,1,T)` | Encoder hoặc thống kê biến thành `(B,D)` | Nhận dạng sự kiện `(B,C)` |
| **Văn bản** | Token IDs `(B,L)` | Embedding `(B,L,D)`, pooling/masked pooling → `(B,D)` | Phân loại đoạn văn `(B,C)` |
| **Chuỗi thời gian** | `(B,T,F)` | Linear từng thời điểm `(B,T,H)`, hoặc pooling → `(B,H)` | Dự báo `(B,K)` hoặc `(B,T,K)` tùy mục tiêu |
| **Đồ thị** | Nút `(V,F)`, cạnh `(2,E)` | GNN encoder `(V,H)`, sau đó MLP phân loại nút | `(V,C)`; graph pooling để ra `(G,C)` |

### 8.1. Dự đoán cho từng bước so với toàn chuỗi

Ví dụ \(\text{input}\in\mathbb R^{B\times T\times F}\) và `nn.Linear(F, H)`:

```python
series = torch.randn(16, 20, 12)  # 16 chuỗi × 20 bước × 12 đặc trưng
project = nn.Linear(12, 32)
hidden = torch.relu(project(series))
assert hidden.shape == (16, 20, 32)

per_step = nn.Linear(32, 5)(hidden)
assert per_step.shape == (16, 20, 5)  # 5 giá trị tại mỗi thời điểm

pooled = hidden.mean(dim=1)
assert pooled.shape == (16, 32)
per_sequence = nn.Linear(32, 5)(pooled)
assert per_sequence.shape == (16, 5)  # 5 giá trị cho cả chuỗi
```

Hai đầu ra đo **hai mục tiêu khác nhau**. Nếu chuỗi được padding đến cùng độ dài, `mean(dim=1)` tính cả padding và có thể làm sai embedding; cần masked pooling theo độ dài hợp lệ. Nếu mục tiêu yêu cầu quan hệ thời gian, việc chỉ dùng Linear độc lập từng bước **chưa tự trộn thông tin giữa các bước**, cần encoder có tương tác theo thời gian hoặc cấu trúc phù hợp.

### 8.2. Ảnh lớn và chi phí của Flatten + Linear

Với ảnh RGB `(B,3,224,224)`, flatten tạo mỗi mẫu \(3\times224\times224=150\,528\) đặc trưng. Một `Linear(150528, 1024)` có:

\[
150\,528\times1\,024+1\,024=154\,141\,696
\]

tham số, chỉ tính **một layer**. Riêng trọng số và bias theo float32 cần xấp xỉ **588 MiB**, chưa tính gradient, trạng thái optimizer và activation. Vì thế, dùng CNN, pooling hoặc encoder trích đặc trưng trước MLP thường tiết kiệm hơn trên ảnh lớn.

```python
in_features = 3 * 224 * 224
out_features = 1024
count = (in_features + 1) * out_features
print(count)                       # 154141696
print(count * 4 / (1024**2))      # ~588.0 MiB chỉ cho tham số float32
```

Không nên kết luận MLP “không dùng được cho ảnh”: nó có thể là baseline hoặc thành phần của kiến trúc khác. Tuy nhiên, cần đánh giá tổng số tham số và bộ nhớ khi so sánh MLP với CNN hoặc Transformer.

## 9. Thiết kế phép kiểm tra forward pass trước training

Trước khi chạy hàng nghìn bước optimizer, một kiểm tra nhỏ với dữ liệu **giả lập nhưng đúng định dạng** có thể phát hiện nhiều lỗi:

1. Định nghĩa hợp đồng đầu vào: shape, dtype, device, ý nghĩa mỗi trục, phạm vi giá trị.
2. Tạo một batch có size thường dùng và gọi forward; kiểm tra shape và tính hữu hạn của output.
3. Tạo batch size 1 để phát hiện `squeeze()` và normalization phụ thuộc batch; nếu BatchNorm trong training không đủ số phần tử/kênh, kiểm tra ở eval hoặc thiết kế batch phù hợp, không che lỗi.
4. Với bài toán phân loại, so output `(B,C)` với nhãn `(B,)`; hồi quy kiểm tra đúng shape mục tiêu; với nhiều nhãn hay nhiều đầu ra, xác định loss tương ứng.
5. Tính một lần loss và backward trên model có thể huấn luyện; kiểm tra gradient hiện hữu, hữu hạn cho các tham số cần học.
6. Chạy ở chế độ eval và kiểm tra đầu ra; đặc biệt với dropout, batch normalization và các layer có hành vi theo chế độ.

### 9.1. Hàm kiểm tra MLP tối thiểu

```python
def check_mlp_contract(model, *, batch_size, features, classes, device):
    # Dành cho phân loại nhiều lớp bằng nn.CrossEntropyLoss.
    inputs = torch.randn(batch_size, features, device=device)
    labels = torch.randint(classes, (batch_size,), device=device)
    labels = labels.long()

    model.eval()
    with torch.no_grad():
        logits = model(inputs)
        assert tuple(logits.shape) == (batch_size, classes)
        assert logits.dtype.is_floating_point
        assert logits.device == inputs.device
        assert torch.isfinite(logits).all()
        loss = torch.nn.functional.cross_entropy(logits, labels)
        assert torch.isfinite(loss)

    return float(loss.cpu())

# MLP được tạo ở phần 5 và đã đặt lên 'device'.
print(check_mlp_contract(
    model, batch_size=1, features=16, classes=3, device=device
))
print(check_mlp_contract(
    model, batch_size=32, features=16, classes=3, device=device
))
```

Hàm trên kiểm tra **forward và loss trong eval**, không thay cho phép thử backward và cập nhật tham số. Nó cũng không chứng minh dữ liệu thực đã được gán nhãn đúng hoặc mô hình có độ chính xác tốt.

### 9.2. Kiểm tra backward khi cần huấn luyện

```python
model.train()
inputs = torch.randn(4, 16, device=device)
labels = torch.randint(0, 3, (4,), device=device)
model.zero_grad(set_to_none=True)
logits = model(inputs)
loss = F.cross_entropy(logits, labels)
loss.backward()

for name, parameter in model.named_parameters():
    assert parameter.grad is not None, name
    assert torch.isfinite(parameter.grad).all(), name
```

Trong kiến trúc nhiều nhánh hoặc có tham số chỉ dùng theo điều kiện, **không phải mọi tham số đều có gradient trong một batch**; khi đó cần kiểm tra theo tập tham số dự kiến được sử dụng thay vì ép tất cả có gradient. Giá trị gradient bằng 0 cũng có thể hợp lệ ở một bước; không đồng nhất “gradient bằng 0” với lỗi shape.

## 10. Forward pass đúng shape chưa phải thực nghiệm đúng

Khi huấn luyện và đánh giá MLP hoặc feedforward head trên ảnh, âm thanh, văn bản, chuỗi thời gian, đồ thị, cần kiểm tra đồng thời:

| Cấp độ | Câu hỏi kiểm chứng | Công cụ/ví dụ |
|---|---|---|
| **Cấu trúc** | Mỗi layer nhận đúng trục và trả shape dự kiến? | `assert`, in `shape`, forward hooks |
| **Kiểu số và thiết bị** | Input, trọng số, nhãn, loss có dtype/device hợp lệ? | `dtype`, `device`, một batch chạy thử |
| **Số học** | Output/loss/gradient hữu hạn và không bùng nổ? | `torch.isfinite`, theo dõi norm và loss |
| **Dữ liệu** | Sample, target, mask có đồng bộ và không rò rỉ tập test? | ID mẫu, kiểm tra pipeline, split theo nhóm/thời gian |
| **Đánh giá** | Metric phản ánh đúng bài toán? | Macro-F1, MAE, WER, IoU, metric nút/cạnh theo nhiệm vụ |
| **So sánh** | Các kiến trúc có cùng split, ngân sách và cách tính metric? | Bảng thiết lập/seed, số tham số, thời gian và tài nguyên |

Ví dụ, một mô hình phân loại 3 lớp có thể luôn trả logits shape `(B,3)` và loss hữu hạn nhưng học nhầm nhãn vì thứ tự các hàng dữ liệu và target đã lệch khi ghép batch. Trong bài toán chuỗi, mean pooling có thể nhầm padding thành tín hiệu thật. Với GNN, head `Linear(H,C)` chạy đúng nhưng embedding nút có thể chứa thông tin cạnh hoặc nhãn không được phép ở test. **Shape tracing giúp phát hiện lỗi cấu trúc; thực nghiệm đúng còn cần hợp đồng dữ liệu và giao thức đánh giá.**

## 11. Bài tập thực hành

### Bài 1 — Tính kích thước và tham số

Một MLP nhận tensor shape `(64,20)` rồi đi qua:

```text
Linear(20, 40) → ReLU → Linear(40, 10) → GELU → Linear(10, 5)
```

Hãy ghi shape đầu ra sau từng layer và **tổng số tham số học được** (các Linear đều có bias).

### Bài 2 — Tìm lỗi trục

Dữ liệu chuỗi có shape `(8,30,12)`, lần lượt là batch, thời gian và đặc trưng. Một bạn viết:

```python
x = torch.randn(8, 30, 12)
layer = nn.Linear(30, 16)
out = layer(x)
```

Vì sao phát sinh lỗi kích thước? Nếu muốn chiếu **12 đặc trưng của mỗi bước** lên 16 chiều, hãy sửa đúng một dòng.

### Bài 3 — Phân loại toàn chuỗi hay từng bước?

Sau một encoder, tensor có shape `(4,50,128)`. Cần hai đầu ra khác nhau:

- Nhiệm vụ A: mỗi bước thời gian có 6 logits.
- Nhiệm vụ B: toàn chuỗi có 6 logits.

Hãy đề xuất cách dùng `nn.Linear` và pooling cùng shape cuối của từng nhiệm vụ. Nếu có padding, cần bổ sung điều gì?

### Bài 4 — Residual và fusion

Nhánh chính trả `(16,64)`, nhánh skip ban đầu là `(16,32)`. Có thể cộng trực tiếp hai tensor không? Nếu không, dùng layer gì để có kết quả hợp lệ? Khi nối thay vì cộng, output shape là bao nhiêu?

### Bài 5 — Chạy một batch size 1

Một CNN encoder trả embedding `(1,256)`, MLP head là `Linear(256,10)`. Một đoạn code gọi `embedding.squeeze()` rồi mới đưa vào head. Shape sẽ thay đổi thế nào? MLP có thể vẫn tính được output không? Vì sao cần giữ batch dimension dù có thể chưa có lỗi?

### Bài 6 — Tính chi phí mạng rộng

Ảnh đã flatten có 3.072 đặc trưng. Một MLP gồm `Linear(3072, 512)` và `Linear(512, 4)`. Tính tổng số tham số và dung lượng lưu **chỉ các tham số float32** theo MiB. Tại sao tổng VRAM huấn luyện sẽ lớn hơn con số đó?

### Đáp án và tự đối chiếu

1. `(64,20) → (64,40) → (64,40) → (64,10) → (64,10) → (64,5)`. Tham số \(20\times40+40=840\); \(40\times10+10=410\); \(10\times5+5=55\); tổng **1.305**.
2. `Linear(30,16)` đòi input có **trục cuối dài 30**, trong khi `x` có trục cuối dài 12. Sửa thành `layer = nn.Linear(12,16)`, output shape `(8,30,16)`.
3. A: `nn.Linear(128,6)` trực tiếp trên `(4,50,128)`, được `(4,50,6)`. B: pooling theo trục thời gian thành `(4,128)` rồi `nn.Linear(128,6)` được `(4,6)`. Nếu có padding, dùng **masked pooling** hoặc cách lấy biểu diễn hợp lệ.
4. Không cộng trực tiếp nếu muốn cùng số feature; có thể dùng `nn.Linear(32,64)` projection cho skip để ra `(16,64)` rồi cộng. Nếu **concat** hai nhánh ban đầu dọc feature, output là `(16,96)`.
5. `embedding.squeeze()` biến `(1,256)` thành `(256,)`. `nn.Linear` có thể nhận vector 1 chiều và trả `(10,)` nên **không nhất thiết báo lỗi**, nhưng mất trục batch và có thể khiến loss, dự đoán hoặc ghép batch sai. Giữ `(1,256)` hoặc chỉ squeeze trục được chỉ định rõ.
6. `Linear(3072,512)` có \(3072\times512+512=1\,573\,376\) tham số; `Linear(512,4)` có \(512\times4+4=2\,052\); tổng **1.575.428**. Float32 cần \(1\,575\,428\times4/1\,048\,576\approx6{,}01\) MiB cho tham số. Huấn luyện còn cần gradient, activation, trạng thái optimizer và bộ nhớ tạm.

## Ghi nhớ

- **Forward pass** lần lượt biến đổi tensor để sinh đầu ra; bản thân nó không cập nhật trọng số.
- **Linear** tác động lên trục cuối: \((*,D_{\mathrm{in}})\to(*,D_{\mathrm{out}})\). Weight có shape \((D_{\mathrm{out}},D_{\mathrm{in}})\).
- **Activation, dropout và nhiều normalization** giữ nguyên shape; flatten, pooling, concat và residual có quy tắc riêng.
- **Batch size thay đổi** không đổi số tham số của layer và không nên làm biến mất trục batch.
- **Kiểm tra shape, dtype, device, số tham số, tính hữu hạn và forward trong train/eval** trước khi bắt đầu huấn luyện dài.
- **Shape đúng là điều kiện cần, chưa đủ**: còn phải kiểm tra ý nghĩa dữ liệu, target, masking, thời điểm quan sát, cách chia tập và metric.

Khi xây dựng mạng truyền thẳng, hãy ghi một **bảng shape theo từng layer** trước khi viết mã, sau đó đối chiếu bảng với forward pass thực tế. Đây là nền tảng để thay đổi kiến trúc một cách có kiểm soát và đánh giá trung thực các thí nghiệm của **AI_DEEP_LEARNING**.
