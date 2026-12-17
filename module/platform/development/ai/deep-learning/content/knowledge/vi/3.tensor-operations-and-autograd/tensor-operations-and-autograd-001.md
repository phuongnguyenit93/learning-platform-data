# Shape, dtype, device, stride và bố trí bộ nhớ tensor

Trong **AI_DEEP_LEARNING**, mạng nơ-ron được **thiết kế, huấn luyện và đánh giá** trên dữ liệu ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Phần lớn dữ liệu, đặc trưng trung gian, trọng số và gradient trong mạng được biểu diễn bằng **tensor**. Năm thuộc tính cần hiểu trước khi xây mạng là **shape**, **dtype**, **device**, **stride** và **bố trí bộ nhớ** (*memory layout*). Chúng quyết định mô hình có nhận đúng dữ liệu, phép toán có hợp lệ, gradient có truyền đúng và tài nguyên tính toán có được sử dụng hiệu quả hay không.

| Thuộc tính | Câu hỏi nó trả lời | Ví dụ PyTorch |
|---|---|---|
| **Shape** | Có bao nhiêu trục và mỗi trục dài bao nhiêu? | `x.shape == (8, 3, 32, 32)` |
| **Dtype** | Phần tử được biểu diễn bằng kiểu số gì? | `x.dtype == torch.float32` |
| **Device** | Tensor nằm trên CPU, GPU hay thiết bị nào? | `x.device == torch.device("cpu")` |
| **Stride** | Khi tăng một chỉ số trục, vị trí trong storage nhảy bao nhiêu phần tử? | `x.stride() == (3072, 1024, 32, 1)` |
| **Memory layout** | Các giá trị logic được sắp xếp/truy cập trong vùng nhớ như thế nào? | `x.is_contiguous()` |

**Lưu ý:** Hai tensor có cùng shape và giá trị vẫn có thể có stride, dtype, device và cách lưu khác nhau. Bài viết chủ yếu xét **tensor dense strided** trong PyTorch; tensor sparse, quantized hoặc các layout đặc biệt có quy tắc lưu trữ riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Đọc và chuyển đổi đúng shape theo ý nghĩa các trục của ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
2. Chọn dtype phù hợp cho đặc trưng, trọng số, nhãn và mask; ước lượng dung lượng phần tử.
3. Chuyển model và tensor tới device tương thích; nhận diện chi phí truyền dữ liệu.
4. Giải thích stride và storage offset; phân biệt các thao tác tạo view với thao tác có thể copy.
5. Phân biệt **NCHW/NHWC** với **channels-last memory format** và nhận biết ảnh hưởng đến autograd.
6. Kiểm tra metadata của tensor khi thiết kế thí nghiệm so sánh kiến trúc, biểu diễn hoặc phương pháp tối ưu.

## 1. Shape: hình dạng và ý nghĩa các trục

**Rank** hay `ndim` là số trục; **shape** là độ dài mỗi trục; **numel** là tích các độ dài trục, tức tổng số phần tử logic. Tensor không có trục có shape `()` và là một số vô hướng (*scalar*). Hai tensor cùng shape chưa chắc cùng ý nghĩa: dạng `(2, 3, 4)` có thể là hai mẫu chuỗi, ba bước thời gian, bốn đặc trưng; cũng có thể là hai ma trận kích thước ba nhân bốn.

```python
import torch

x = torch.arange(24, dtype=torch.float32).reshape(2, 3, 4)
print(x.shape)           # torch.Size([2, 3, 4])
print(x.ndim)            # 3
print(x.numel())         # 24
print(x.dtype)           # torch.float32
print(x.device)          # cpu trong cấu hình mặc định
print(x.stride())        # (12, 4, 1)
print(x.storage_offset())  # 0
print(x.is_contiguous())   # True
```

### 1.1. Shape trong các bài toán học sâu

| Loại dữ liệu | Shape thường gặp | Ý nghĩa trục |
|---|---|---|
| Ảnh RGB | `(N, C, H, W) = (16, 3, 128, 128)` | Batch, channel, height, width; `nn.Conv2d` nhận NCHW |
| Âm thanh dạng sóng | `(N, C, T) = (16, 1, 16000)` | Batch, kênh âm thanh, mẫu thời gian |
| Phổ âm thanh | `(N, C, F, T)` | Batch, kênh, bin tần số, khung thời gian |
| Văn bản dạng token ID | `(N, L) = (16, 128)` | Batch và chiều dài chuỗi |
| Văn bản dạng embedding | `(N, L, D) = (16, 128, 768)` | Batch, độ dài chuỗi, kích thước embedding |
| Chuỗi thời gian | `(N, T, F) = (16, 96, 12)` | Batch, bước thời gian, số đặc trưng; một số model yêu cầu `(N, F, T)` |
| Đồ thị | `node_x: (V, F)`; `edge_index: (2, E)` | Số nút, số đặc trưng/nút; chỉ số hai đầu cạnh (phụ thuộc API) |

Một batch gồm nhiều đồ thị có thể được gom bằng cách nối các nút và dùng vector ánh xạ nút → đồ thị, thay vì thêm trục batch đặc. **Không suy luận quy tắc batching GNN từ shape của ảnh**. Trước khi gọi mô hình, cần ghi rõ thứ tự trục của **input**, **label**, **output** và xác nhận API sử dụng chính thứ tự đó.

### 1.2. Chỉ mục và đổi shape

```python
a = torch.arange(24).reshape(2, 3, 4)

print(a[1, 2, 3].item())         # 23
print(a[0].shape)                # (3, 4)
print(a[:, 1, :].shape)          # (2, 4)
print(a[..., -1].shape)          # (2, 3)
print(a.unsqueeze(1).shape)      # (2, 1, 3, 4)
print(a.flatten(start_dim=1).shape)  # (2, 12)

feature = torch.randn(8, 120, 16)   # (batch, time, feature)
swapped = feature.transpose(1, 2)   # (8, 16, 120)
same = feature.permute(0, 2, 1)      # (8, 16, 120)
assert torch.equal(swapped, same)
```

- `unsqueeze(dim)` thêm trục kích thước 1; `squeeze(dim)` loại trục có kích thước 1 ở vị trí chọn. `squeeze()` không chỉ định trục có thể vô tình bỏ batch dimension nếu batch size bằng 1.
- `flatten(start_dim=1)` gộp các trục từ 1 trở đi, giữ nguyên trục batch ở vị trí 0.
- `transpose(i, j)` hoán vị hai trục; `permute(order)` thay đổi thứ tự của nhiều trục.
- `reshape(new_shape)` tổ chức lại thứ tự phần tử logic thành shape mới; **không thay thế cho hoán vị trục**.

So sánh:

```python
z = torch.tensor([[1, 2, 3],
                  [4, 5, 6]])
print(z.reshape(3, 2))
# [[1, 2],
#  [3, 4],
#  [5, 6]]

print(z.transpose(0, 1))
# [[1, 4],
#  [2, 5],
#  [3, 6]]
```

Nếu model `nn.Conv1d` yêu cầu `(N, C, L)`, còn dữ liệu chuỗi là `(N, T, F)`, cần dùng `transpose(1, 2)` để biến `F` thành kênh, `T` thành chiều dài. `reshape(N, F, T)` có thể giữ đúng số phần tử nhưng trộn sai ý nghĩa của thời gian và đặc trưng.

### 1.3. Broadcasting: tương thích shape và rủi ro sai ngầm

Hai shape có thể **broadcast** khi xét các trục từ phải sang trái: các kích thước tương ứng bằng nhau, hoặc một kích thước bằng 1, hoặc một phía thiếu trục. Ví dụ:

```python
signal = torch.zeros(32, 100, 64)  # (batch, time, feature)
bias = torch.randn(64)             # (feature,)
result = signal + bias             # (32, 100, 64)

time_bias = torch.randn(1, 100, 1)
result2 = signal + time_bias       # (32, 100, 64)
```

Broadcasting **không phải lúc nào cũng đúng với ý định bài toán**. Lỗi phổ biến trong bài toán hồi quy:

```python
pred = torch.randn(4, 1)    # (N, 1)
target = torch.randn(4)     # (N,)
print((pred - target).shape)  # (4, 4): lỗi logic có thể bị bỏ qua

target = target.unsqueeze(1)
print((pred - target).shape)  # (4, 1): mỗi mẫu một giá trị đích
```

**Cần assert shape của dự đoán và nhãn trước khi tính loss**, kể cả khi phép toán đã chạy mà không báo exception.

## 2. Dtype: kiểu số và độ chính xác tính toán

**Dtype** quyết định số byte/phần tử, miền giá trị, độ chính xác biểu diễn và phép toán hợp lệ.

| Dtype | Byte/phần tử | Vai trò điển hình | Lưu ý |
|---|---:|---|---|
| `torch.float32` | 4 | Trọng số, đầu vào số thực, huấn luyện thông thường | Cân bằng độ chính xác và chi phí |
| `torch.float64` | 8 | Tính toán cần độ chính xác cao/kiểm chứng số | Tốn bộ nhớ và có thể chậm trên nhiều GPU |
| `torch.float16` | 2 | Một số phép toán mixed precision | Miền mũ hẹp; có thể overflow/underflow |
| `torch.bfloat16` | 2 | Mixed precision trên phần cứng hỗ trợ | Miền mũ rộng gần float32, phần trị ít bit hơn |
| `torch.int64` / `torch.long` | 8 | Token ID, nhãn lớp dạng chỉ số, chỉ số đồ thị | Không dùng làm tham số số thực cần gradient |
| `torch.int32` | 4 | Một số loại chỉ số/bộ đếm | Không thay được `long` nếu operator yêu cầu int64 |
| `torch.bool` | 1 | Mask điều kiện/padding | Kiểm tra ý nghĩa True/False của từng API |

Các dtype khác tồn tại trong PyTorch; hỗ trợ phép toán, thiết bị và các kiểu số mới thay đổi theo backend. Cần chọn dtype theo **vai trò tensor**, không ép toàn bộ dữ liệu về cùng kiểu chỉ vì đơn giản.

### 2.1. Dữ liệu, nhãn và mask thường khác dtype

```python
import torch

image = torch.rand(4, 3, 32, 32, dtype=torch.float32)
class_ids = torch.tensor([2, 0, 1, 2], dtype=torch.long)
token_ids = torch.tensor([[101, 102], [101, 103]], dtype=torch.long)
padding_mask = torch.tensor([[True, False], [True, True]])

raw = torch.tensor([0, 128, 255], dtype=torch.uint8)
normalized = raw.to(dtype=torch.float32) / 255.0
# xấp xỉ tensor([0.0000, 0.5020, 1.0000])
```

Ảnh `uint8` có miền 0–255: **đổi sang float32 chưa tự động chuẩn hóa**. Với `nn.Embedding`, token ID thường là tensor nguyên. Với bài toán **cross-entropy dùng nhãn chỉ số lớp**, logits phải là số thực shape `(N, C)`, nhãn thường là `long` shape `(N,)`. Cross-entropy cũng hỗ trợ nhãn xác suất ở giao diện khác, nhưng không thể tự tráo đổi hai dạng target mà không kiểm tra shape và dtype.

Mask có thể mang ý nghĩa trái ngược giữa các API attention: một API dùng True là “giữ”, API khác dùng True là “che”. **Kiểm tra hợp đồng operator** trước khi dùng mask để tránh kết quả sai ngầm.

### 2.2. Dtype, phép toán và autograd

```python
x = torch.tensor([1.0, 2.0], dtype=torch.float32, requires_grad=True)
loss = x.square().sum()
loss.backward()
print(x.grad)                 # tensor([2., 4.])

idx = torch.tensor([1, 2], dtype=torch.long)
# idx.requires_grad_(True)  # Không hợp lệ: integer không hỗ trợ autograd
```

Chỉ tensor floating-point hoặc complex mới có thể yêu cầu gradient. Không phải toán tử nào cũng trả về dtype giống đầu vào: phép chia, giảm chiều và phép toán với dtype hỗn hợp tuân theo các quy tắc chuyển kiểu riêng. Chuyển từ số thực sang số nguyên có thể làm mất phần thập phân; vì vậy phải xem cả **dtype của kết quả** và **dtype của loss**.

**Mixed precision** sử dụng tính toán `float16`/`bfloat16` cho các toán tử phù hợp, duy trì độ chính xác cao hơn ở những nơi cần thiết. PyTorch có cơ chế `torch.autocast` trên các backend được hỗ trợ; một số quy trình `float16` cần `GradScaler` để giảm nguy cơ gradient bị quá nhỏ. Không nên chuyển toàn bộ model, input và loss sang `float16` một cách máy móc. Khi so sánh thuật toán, cần ghi rõ dtype và chế độ mixed precision vì chúng ảnh hưởng tốc độ, bộ nhớ và tính ổn định.

### 2.3. Ước lượng bộ nhớ logic

Tensor ảnh shape \((16,3,128,128)\) có:

\[
16\times3\times128\times128=786\,432\text{ phần tử}.
\]

- Với `float32`: \(786\,432\times4=3\,145\,728\) byte = **3 MiB**.
- Với `float16` hoặc `bfloat16`: \(786\,432\times2=1\,572\,864\) byte = **1,5 MiB**.

```python
x = torch.empty(16, 3, 128, 128, dtype=torch.float32)
print(x.numel() * x.element_size())  # 3145728 byte
```

Đây là dung lượng **logic của các phần tử**, không bằng tổng RAM/VRAM cho training: còn activation phục vụ backward, gradient, trạng thái optimizer, buffer, bản sao trung gian và bộ cấp phát của backend. Với **view chia sẻ storage**, phép nhân `numel() * element_size()` cũng không đại diện cho lượng bộ nhớ được cấp riêng cho view.

## 3. Device: nơi lưu tensor và thực thi phép toán

Thiết bị thường gặp là `cpu`, `cuda` (GPU hỗ trợ CUDA), `mps` (Apple Metal ở môi trường phù hợp) và các backend khác. **Model và dữ liệu phải ở device tương thích để tham gia một phép toán**; tensor không tự chuyển thiết bị chỉ vì model đã chuyển.

```python
import torch
from torch import nn

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = nn.Linear(32, 4).to(device)
batch = torch.randn(8, 32, dtype=torch.float32).to(device)
labels = torch.randint(0, 4, (8,), dtype=torch.long).to(device)

logits = model(batch)
loss = nn.functional.cross_entropy(logits, labels)

assert batch.device == next(model.parameters()).device
assert logits.device == labels.device
```

Đoạn mã chạy được trên CPU khi không có GPU phù hợp. Muốn dùng MPS hoặc backend khác cần kiểm tra backend có khả dụng và phép toán được hỗ trợ hay không.

### 3.1. Quy tắc dùng `.to()`

```python
x = torch.randn(2, 3)           # CPU theo cách tạo mặc định
y = x.to(device=device, dtype=torch.float32)
print(y.device, y.dtype)
print(next(model.parameters()).device)
```

1. `tensor.to(...)` **trả về tensor kết quả**; cần gán kết quả nếu muốn sử dụng phiên bản trên thiết bị mới. Nếu device và dtype đã khớp, nó có thể trả lại tensor ban đầu.
2. `model.to(device)` chuyển tham số và **buffer được đăng ký** của module. Tensor mới tạo bên trong `forward` cần dùng đúng thiết bị, ví dụ `torch.zeros_like(x)` hoặc `torch.zeros(..., device=x.device)`.
3. Hạn chế chuyển tensor qua lại CPU/GPU trong từng bước forward vì chi phí truyền dữ liệu có thể lớn. Các lệnh `tensor.cpu()` và `tensor.cuda()` là cách chuyên biệt; `.to(device)` linh hoạt hơn.
4. Chuyển tensor còn kết nối autograd sang NumPy phục vụ kiểm tra thường cần `pred.detach().cpu().numpy()`; không áp dụng trực tiếp `numpy()` cho tensor CUDA.
5. Trên CUDA, nhiều phép toán được lên lịch **bất đồng bộ**. Để đo latency thực tế, cần warm-up và đồng bộ đúng chỗ hoặc dùng CUDA events; chỉ đo thời gian Python gọi hàm có thể gây kết luận sai.

Khi huấn luyện với DataLoader, `pin_memory=True` và `non_blocking=True` đôi khi giúp chuyển batch CPU → CUDA hiệu quả hơn, tùy phần cứng và cấu hình. Đây là **lựa chọn đo hiệu năng**, không phải điều kiện để kết quả đúng.

```python
# Giả sử DataLoader 'loader' đã được tạo:
for images, target in loader:
    images = images.to(device, non_blocking=(device.type == "cuda"))
    target = target.to(device, non_blocking=(device.type == "cuda"))
    # logits = model(images)
```

## 4. Stride và storage offset

Ở tensor dense strided, **stride đo bằng số phần tử, không phải byte**. Với chỉ số \((i_0,\ldots,i_{k-1})\), vị trí phần tử tương ứng trong storage về mặt logic là:

\[
\operatorname{offset}(i_0,\ldots,i_{k-1})
=\operatorname{storage\_offset}
+\sum_{d=0}^{k-1}i_d\cdot\operatorname{stride}_d.
\]

Storage offset chỉ nơi view bắt đầu trong storage; stride cho biết tăng một đơn vị ở mỗi trục sẽ dịch bao nhiêu phần tử. Để quy đổi thành địa chỉ byte cần tính thêm kích thước phần tử và quy tắc backend.

### 4.1. Một ma trận, hai cách nhìn

```python
a = torch.arange(6, dtype=torch.float32).reshape(2, 3)
# tensor([[0., 1., 2.],
#         [3., 4., 5.]])
print(a.shape, a.stride(), a.storage_offset())
# (2, 3) (3, 1) 0
print(a.is_contiguous())  # True

b = a.transpose(0, 1)
# tensor([[0., 3.],
#         [1., 4.],
#         [2., 5.]])
print(b.shape, b.stride(), b.storage_offset())
# (3, 2) (1, 3) 0
print(b.is_contiguous())  # False
```

Với `a[1, 2]`, offset \(1\times3+2\times1=5\), giá trị bằng 5. Với `b[2, 1]`, offset \(2\times1+1\times3=5\); hai chỉ số tham chiếu **cùng vị trí storage**.

```text
Storage a:
  offset:    0   1   2   3   4   5
  giá trị:   0   1   2   3   4   5

a: shape (2,3), stride (3,1)    b = a.T: shape (3,2), stride (1,3)
  [[0, 1, 2],                      [[0, 3],
   [3, 4, 5]]                       [1, 4],
                                    [2, 5]]
```

`transpose` đổi **shape và stride**, thường không sao chép phần tử. Nó tạo một **view**, tức cách lập chỉ mục khác tới cùng storage. Không contiguous không có nghĩa phép toán sai, nhưng một số kernel có thể truy cập bộ nhớ kém hiệu quả hoặc phải tạo copy trung gian.

### 4.2. Slicing và view

```python
part = a[1:, 1:]             # tensor([[4., 5.]])
print(part.shape)            # (1, 2)
print(part.stride())         # (3, 1)
print(part.storage_offset()) # 4

step = a[:, ::2]             # Lấy cột 0 và 2
print(step.shape)            # (2, 2)
print(step.stride())         # (3, 2)
print(step.is_contiguous())  # False
```

`part` có storage offset 4 và vẫn chia sẻ dữ liệu với `a`. Ngay cả khi một view được xem là contiguous trong một trường hợp cụ thể, **contiguous không đồng nghĩa “sở hữu storage riêng”**.

```python
base = torch.arange(6).reshape(2, 3)
alias = base.transpose(0, 1)
alias[0, 1] = 99
print(base)
# tensor([[ 0,  1,  2],
#         [99,  4,  5]])
```

Nhiều phép `transpose`, `permute`, basic slicing, `narrow`, `unsqueeze` có thể tạo view; sửa một view có thể đổi dữ liệu gốc. Không tự dùng `as_strided` để đặt stride thủ công nếu chưa hiểu vùng nhớ chồng lấn và giới hạn truy cập. View có stride 0 do `expand` còn có thể khiến nhiều chỉ số logic cùng trỏ vào một phần tử.

## 5. Contiguous, view, reshape và bản sao

Tensor dense theo **contiguous format chuẩn** sắp xếp phần tử của trục cuối liền kề nhau. Với shape \((d_0,d_1,\ldots,d_{k-1})\), stride điển hình là:

\[
(d_1d_2\cdots d_{k-1},\ d_2\cdots d_{k-1},\ldots,1).
\]

Ví dụ shape `(2, 3, 4)` có stride `(12, 4, 1)`. Nếu một trục có kích thước 1, nhiều cấu hình stride có thể được xem là contiguous; không có công thức stride duy nhất cho mọi trường hợp suy biến.

### 5.1. So sánh các thao tác

| Thao tác | Mục đích | Bản sao dữ liệu? |
|---|---|---|
| `x.view(new_shape)` | Đổi shape khi stride tương thích | **Không**: chỉ thành công nếu tạo view được |
| `x.reshape(new_shape)` | Đổi shape thuận tiện | **Có thể** copy nếu không biểu diễn được bằng view |
| `x.contiguous()` | Đưa về contiguous format chuẩn | **Có thể** copy; nếu đã đúng format có thể trả tensor cũ |
| `x.permute(...)` | Hoán vị trục | Thường tạo view, không copy |
| `x.clone()` | Tạo bản sao phần tử | **Có** copy; phép copy vẫn có thể mang gradient |
| `x.detach()` | Tách khỏi lịch sử gradient | Thường **chia sẻ storage** |

```python
a = torch.arange(6).reshape(2, 3)
b = a.transpose(0, 1)

# b.view(-1)             # RuntimeError do stride không tương thích
r = b.reshape(-1)        # tensor([0, 3, 1, 4, 2, 5])
c = b.contiguous().view(-1)
assert torch.equal(r, c)
assert not b.is_contiguous()
assert c.is_contiguous()
```

`reshape` có thể tạo view hoặc copy, **không nên phụ thuộc vào việc nó có chia sẻ storage hay không**. Nếu thực sự cần bản sao riêng, dùng `clone()`. Nếu cần layout chuẩn để phục vụ operator cụ thể, `contiguous()` là lựa chọn rõ ràng nhưng có thể tốn RAM/VRAM. Không thêm `contiguous()` vào mọi chỗ một cách cơ học.

### 5.2. `expand` khác `repeat`

```python
bias = torch.tensor([[10.0, 20.0, 30.0]])  # (1,3)
expanded = bias.expand(4, 3)
repeated = bias.repeat(4, 1)

print(expanded.stride())  # (0, 1): không tạo bốn bản sao hàng
print(repeated.stride())  # (3, 1): lưu dữ liệu được lặp
```

`expand` dùng stride 0 khi mở rộng trục kích thước 1: nhiều vị trí cùng tham chiếu phần tử nguồn. Nó hữu ích khi **chỉ đọc hoặc broadcasting**, nhưng sửa in-place theo từng vị trí có thể không hợp lệ hoặc cho kết quả ngoài ý muốn. `repeat` tạo dữ liệu lặp thực sự. Nếu cần một bản mở rộng có thể sửa từng phần tử độc lập, cân nhắc `expand(...).clone()`.

## 6. Bố trí bộ nhớ cho CNN: NCHW, NHWC và channels-last

Ba khái niệm dễ bị nhầm:

- **NCHW** mô tả **ý nghĩa trục** \`(batch, channels, height, width)\`; đây là giao diện thông thường của `nn.Conv2d`.
- **NHWC** mô tả **ý nghĩa trục** \`(batch, height, width, channels)\`, tức trục channel ở cuối.
- **`torch.channels_last`** là một **memory format** cho tensor ảnh 4 chiều trong PyTorch. Tensor vẫn có **shape NCHW**, nhưng stride sắp xếp phần tử kênh gần nhau trong storage.

```python
img = torch.randn(2, 3, 4, 5)  # NCHW
print(img.shape)               # (2, 3, 4, 5)
print(img.stride())            # (60, 20, 5, 1)

nhwc = img.permute(0, 2, 3, 1)
print(nhwc.shape)              # (2, 4, 5, 3): thứ tự trục NHWC

cl = img.contiguous(memory_format=torch.channels_last)
print(cl.shape)                # (2, 3, 4, 5): VẪN là NCHW
print(cl.stride())             # (60, 1, 15, 3)
print(cl.is_contiguous(memory_format=torch.channels_last))  # True
```

**Không** đổi shape thành NHWC rồi đưa ngay vào `nn.Conv2d` chỉ vì muốn lưu theo channels-last: `Conv2d` vẫn diễn giải trục 1 là channels. Khi dữ liệu đầu vào thực sự là NHWC, cần `permute(0, 3, 1, 2)` để nhận NCHW, sau đó mới quyết định có dùng channels-last memory format hay không.

Có thể chuyển một mô hình CNN bằng `model.to(memory_format=torch.channels_last)` và đầu vào bằng `images.to(memory_format=torch.channels_last)` nếu các operator hỗ trợ. Một số backend tăng hiệu năng, backend khác không; phải **đo trên cùng batch size, dtype, thiết bị và mô hình**. Ở trường hợp các chiều có kích thước 1, một tensor có thể thỏa mãn nhiều kiểm tra contiguous; cần nhìn thêm shape và ngữ nghĩa trục.

## 7. Tensor view và autograd

Autograd ghi nhận phép toán trên các tensor yêu cầu gradient và áp dụng quy tắc đạo hàm qua các thao tác đổi shape/stride khi chúng hỗ trợ gradient. View không làm mất liên hệ toán học giữa phần tử nguồn và gradient.

```python
x = torch.tensor([[1.0, 2.0],
                  [3.0, 4.0]], requires_grad=True)
y = x.transpose(0, 1)  # View: shape (2,2), stride (1,2)
loss = y.square().sum()
loss.backward()
print(x.grad)
# tensor([[2., 4.],
#         [6., 8.]])
```

Vì \(\mathcal L=\sum_{i,j}x_{ij}^{2}\) nên:

\[
\frac{\partial\mathcal L}{\partial x_{ij}}=2x_{ij}.
\]

`transpose` chỉ thay cách lập chỉ mục, gradient vẫn về đúng phần tử gốc.

### 7.1. Gradient, copy và in-place

| Thao tác | Quan hệ với gradient | Quan hệ storage |
|---|---|---|
| `transpose`, `permute` | Gradient truyền về nguồn khi cần | View, thường chia sẻ storage |
| `reshape` | Gradient vẫn đi qua phép đổi shape | Có thể view hoặc copy |
| `contiguous` | Có thể truyền gradient | Có thể không copy nếu đã contiguous |
| `clone` | Gradient vẫn có thể truyền về nguồn | Bản sao dữ liệu mới |
| `detach` | Kết quả tách khỏi graph nguồn | Thông thường chia sẻ storage |
| `detach().clone()` | Không còn liên hệ gradient với nguồn | Bản sao độc lập |

```python
base = torch.tensor([1.0, 2.0, 3.0])
alias = base.detach()
copy = base.clone()
alias[0] = 99.0
print(base[0].item())  # 99.0: alias chia sẻ storage
print(copy[0].item())  # 1.0: copy độc lập
```

Khi huấn luyện:

1. Chỉ tensor số thực/phức mới hỗ trợ `requires_grad=True`; nhãn `long` và mask `bool` thường không có gradient.
2. `loss.backward()` tích lũy gradient vào `.grad` của **leaf tensor** như `nn.Parameter`. Gradient của tensor trung gian thường không được giữ tại `.grad` trừ khi dùng `retain_grad()`. Trước bước huấn luyện mới, thường gọi `optimizer.zero_grad()`.
3. Sửa in-place tensor hoặc view còn cần cho backward có thể gây lỗi kiểm tra phiên bản hoặc khiến graph khó kiểm soát. Ưu tiên phép toán tạo kết quả mới khi chưa hiểu rõ alias.
4. `torch.no_grad()` tạm ngừng ghi graph của phép toán, hữu ích khi đánh giá. `detach()` chỉ tách lịch sử gradient của kết quả; **không cấp riêng storage**.
5. Không dùng `.data` để né autograd vì cách đó bỏ qua các bảo vệ phát hiện thay đổi dữ liệu.

## 8. Thực hành: một bước huấn luyện CNN với kiểm tra metadata

Giả sử có **8 ảnh RGB** kích thước **32 × 32** và **4 lớp**. Ví dụ dưới đây sinh dữ liệu ngẫu nhiên nhằm kiểm tra pipeline; nó **không thể hiện độ chính xác thực tế của một bộ phân loại**. Chạy trên CPU hoặc CUDA nếu có.

```python
import torch
from torch import nn
from torch.nn import functional as F

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

images = torch.randn(8, 3, 32, 32, dtype=torch.float32)
labels = torch.randint(0, 4, (8,), dtype=torch.long)

model = nn.Sequential(
    nn.Conv2d(3, 16, kernel_size=3, padding=1),
    nn.ReLU(),
    nn.AdaptiveAvgPool2d((1, 1)),
    nn.Flatten(),
    nn.Linear(16, 4),
).to(device)

images = images.to(device)
labels = labels.to(device)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

print("input", images.shape, images.dtype, images.device)
print("stride", images.stride(), "contiguous", images.is_contiguous())
print("labels", labels.shape, labels.dtype, labels.device)

model.train()
optimizer.zero_grad()
logits = model(images)
assert logits.shape == (8, 4)
assert logits.dtype == torch.float32
assert logits.device == labels.device
loss = F.cross_entropy(logits, labels)
loss.backward()
optimizer.step()

print("loss", float(loss.detach().cpu()))
print("conv gradient", model[0].weight.grad.shape)
```

### 8.1. Diễn biến shape

| Công đoạn | Shape | Dtype | Giải thích |
|---|---|---|---|
| Ảnh đầu vào | `(8, 3, 32, 32)` | float32 | NCHW |
| `Conv2d(3, 16, 3, padding=1)` | `(8, 16, 32, 32)` | float32 | 16 kênh, giữ H/W với stride mặc định 1 |
| `ReLU` | `(8, 16, 32, 32)` | float32 | Không đổi shape |
| `AdaptiveAvgPool2d((1,1))` | `(8, 16, 1, 1)` | float32 | Gom chiều không gian |
| `Flatten` | `(8, 16)` | float32 | Giữ batch, gộp đặc trưng |
| `Linear(16,4)` | `(8, 4)` | float32 | Logits của bốn lớp |
| Nhãn | `(8,)` | int64 | Chỉ số lớp từ 0 đến 3 |
| `cross_entropy` | `()` | float32 | Scalar loss cho backward |

Hàm mô tả tensor:

```python
def describe(name, t):
    print(
        name,
        "shape=", tuple(t.shape),
        "dtype=", t.dtype,
        "device=", t.device,
        "stride=", t.stride(),
        "contiguous=", t.is_contiguous(),
    )

describe("images", images)
describe("logits", logits)
```

Khi so sánh kiến trúc hay cách tối ưu, có thể chạy một thí nghiệm giữ nguyên tập dữ liệu, seed, model, batch size và thiết bị, chỉ thay memory format NCHW contiguous ↔ NCHW channels-last. Trong thí nghiệm khác, chỉ thay cơ chế precision theo khả năng backend. Ghi lại **thời gian, mức bộ nhớ, metric tác vụ và độ ổn định giữa nhiều lần chạy**; không được kết luận layout nhanh hơn nếu đồng thời tăng batch size hoặc giảm precision.

## 9. Gỡ lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Kiểm chứng và cách sửa |
|---|---|---|
| `mat1 and mat2 shapes cannot be multiplied` | Feature của `Linear` không khớp `in_features` | In shape trước Linear; xác định trục cần flatten |
| `Expected all tensors to be on the same device` | Input, label, buffer hoặc model không cùng device | In `.device` rồi chuyển bằng `.to(device)` |
| Lỗi target của cross-entropy | Nhãn lớp sai shape/dtype | Với class indices: logits `(N,C)` thực, target `(N,)` long |
| `view size is not compatible...` | Stride không biểu diễn được view mới | Thử `reshape` hoặc `contiguous().view(...)`; lưu ý copy |
| Output có shape `(N,N)` ngoài ý muốn | Broadcasting sai | Kiểm tra trục từ phải sang trái và `unsqueeze` phù hợp |
| Convolution báo số kênh sai | NHWC đưa vào API đòi NCHW | Kiểm tra kênh ở trục 1; `permute(0,3,1,2)` nếu đầu vào thực là NHWC |
| Sửa một tensor làm tensor khác thay đổi | Hai view chia sẻ storage | Kiểm tra alias; tạo bản sao riêng bằng `clone` nếu cần |
| Backward lỗi vì sửa in-place | Tensor/view còn cần cho graph đã bị đổi giá trị | Bỏ sửa in-place; tạo tensor kết quả mới |
| Tensor nhỏ nhưng VRAM cao | Activation, gradient, optimizer, bản sao, allocator | Đo peak memory, rà các copy và graph tồn đọng |
| `channels_last` vẫn có shape NCHW | Memory format khác ý nghĩa trục | Kiểm tra `stride()` và `is_contiguous(memory_format=...)` |

### 9.1. Kiểm tra nhanh trước khi gọi loss

```python
# Chỉ áp dụng cho ví dụ CNN 4 lớp trong phần 8:
assert images.ndim == 4 and images.shape[1] == 3
assert images.dtype.is_floating_point
assert images.device == next(model.parameters()).device
assert labels.ndim == 1 and labels.shape[0] == images.shape[0]
assert labels.dtype == torch.long and labels.device == images.device
assert logits.shape == (images.shape[0], 4)
```

Một mạng phân đoạn ảnh, hồi quy, xử lý âm thanh, chuỗi hoặc GNN cần bộ assert riêng theo hợp đồng dữ liệu. Hãy tìm **nguyên nhân từ shape, dtype, device hay layout** trước khi sửa bằng các phép ép kiểu/đổi chiều tùy tiện.

## 10. Bài tập tự luyện và đáp án

**Bài 1.** Tensor âm thanh có shape `(N,C,T)=(12,2,48000)`. Có bao nhiêu phần tử? Chiếm bao nhiêu MiB nếu dùng float32? `nn.Conv1d` cần `in_channels` bằng bao nhiêu?

**Bài 2.** Cho `a = torch.arange(12).reshape(3,4)`, `b = a.transpose(0,1)`, `c = a[1:,1:3]`. Hãy tính shape và stride của ba tensor; storage offset của `c`; giá trị `b[2,1]`.

**Bài 3.** Chuỗi thời gian shape `(32,120,16)` nhưng `Conv1d` cần `(N,C,L)` với `C=16`. Viết phép đổi trục đúng và giải thích vì sao `reshape(32,16,120)` dễ sai.

**Bài 4.** Vì sao phải dùng long cho nhãn chỉ số lớp nhưng float32 cho logits của cross-entropy? Khi có GPU, model, images và labels cần ở đâu?

**Bài 5.** Với `x = torch.randn(3, requires_grad=True)`, phân biệt `x.clone()`, `x.detach()` và `x.detach().clone()`. Phương án nào vừa tách khỏi graph vừa có storage độc lập?

### Tự đối chiếu

1. \(12\times2\times48\,000=1\,152\,000\) phần tử; \(1\,152\,000\times4 /1\,048\,576\approx4{,}3945\) MiB; `in_channels=2`.
2. `a` shape `(3,4)`, stride `(4,1)`; `b` shape `(4,3)`, stride `(1,4)`; `c` shape `(2,2)`, stride `(4,1)`, offset 5. `b[2,1]=a[1,2]=6`.
3. Dùng `features.transpose(1,2)` hoặc `features.permute(0,2,1)`. `reshape` chỉ tái nhóm thứ tự phần tử logic, không chuyển ý nghĩa hai trục.
4. Nhãn chỉ số dùng dtype nguyên tương thích API, logits dùng số thực để tính xác suất và gradient; toàn bộ tensor tham gia operator phải ở device tương thích với tham số model.
5. `clone` sao chép nhưng gradient có thể truyền về nguồn; `detach` tách graph nhưng thường chia sẻ storage; **`detach().clone()`** tạo bản sao độc lập không kết nối graph.

## Ghi nhớ

- **Shape:** đặt tên trục, giữ đúng thứ tự và kiểm tra shape nhãn/đầu ra trước loss.
- **Dtype:** chọn theo loại dữ liệu; độ chính xác và dung lượng luôn có đánh đổi.
- **Device:** chuyển mô hình, input và nhãn có chủ đích để tránh lỗi và truyền dữ liệu dư.
- **Stride:** quy định cách tính vị trí storage; nhiều phép đổi trục tạo view mà không copy.
- **Memory layout:** contiguous, channels-last, view, reshape và clone có ý nghĩa khác nhau, đặc biệt khi tối ưu hiệu năng.
- **Autograd:** gradient theo được thao tác view/copy thích hợp; tránh sửa in-place hoặc vô tình chia sẻ storage khi không mong muốn.

Nắm vững năm thuộc tính này là nền tảng để **thiết kế, huấn luyện, đánh giá và so sánh** mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị một cách chính xác, lặp lại được và có ý nghĩa thực nghiệm.
