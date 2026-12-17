# Chuyển dữ liệu giữa CPU, GPU và thư viện số học

## 1. Bài toán: dữ liệu ở đâu và phép tính chạy ở đâu?

Trong một hệ thống học sâu, **dữ liệu** có thể được đọc và xử lý ban đầu bằng NumPy, pandas hoặc thư viện âm thanh/ảnh trên **CPU**, trong khi **mạng nơ-ron** được huấn luyện trên **GPU**. Kết quả lại thường phải quay về CPU để trực quan hóa, ghi tệp hoặc đánh giá bằng công cụ thống kê. Mỗi lần đổi nơi lưu trữ, kiểu dữ liệu hoặc thư viện đều có thể ảnh hưởng đến **thời gian chạy, bộ nhớ, độ chính xác số và đồ thị đạo hàm tự động**.

Trong module **AI_DEEP_LEARNING**, nội dung này hỗ trợ trực tiếp việc *thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị*. Muốn so sánh công bằng các kiến trúc và phương pháp tối ưu bằng kết quả thực nghiệm, cần chắc chắn mô hình, dữ liệu và phép tính được đặt đúng thiết bị, không âm thầm thay đổi kiểu số và không vô tình làm đứt luồng gradient.

Một luồng xử lý điển hình:

```mermaid
flowchart LR
    A["Tệp / nguồn dữ liệu"] --> B["Tiền xử lý trên CPU\nNumPy, pandas, thư viện dữ liệu"]
    B --> C["Tensor CPU\nPyTorch"]
    C -->|"to(device)"| D["Tensor GPU\nPyTorch"]
    D --> E["Forward + loss + backward\nGPU"]
    E --> F["Dự đoán / embedding GPU"]
    F -->|"detach + cpu"| G["Tensor CPU"]
    G -->|"numpy"| H["NumPy / scikit-learn\nbiểu đồ, báo cáo"]
```

Sơ đồ minh họa luồng dùng GPU. Nếu không có GPU tương thích, toàn bộ các phép tính PyTorch có thể chạy trên CPU; khi đó nhiều lệnh `to(device)` không thực hiện sao chép thực tế.

### 1.1. Phân biệt ba thuộc tính độc lập

Một tensor PyTorch có ít nhất ba thuộc tính cần theo dõi:

| Thuộc tính | Ví dụ | Vì sao quan trọng? |
| --- | --- | --- |
| **Device** | `cpu`, `cuda:0`, `mps` | Xác định nơi dữ liệu nằm và nơi phép toán thực thi |
| **Dtype** | `torch.float32`, `torch.float64`, `torch.int64` | Quyết định độ chính xác số, bộ nhớ và tính tương thích với phép toán |
| **Shape/layout** | `[B, C, H, W]`, `[B, T, F]`, contiguous/strided | Quyết định cách diễn giải các chiều và khả năng trao đổi bộ nhớ |

Thuộc tính thứ tư, **`requires_grad`**, cho biết tensor có tham gia theo dõi đạo hàm tự động (*autograd*) hay không. **Chuyển tensor sang GPU không đồng nghĩa bật autograd**, và **chuyển dtype không đồng nghĩa đổi thiết bị**.

```python
import torch

x = torch.ones((2, 3), dtype=torch.float32)
print(x.shape)          # torch.Size([2, 3])
print(x.dtype)          # torch.float32
print(x.device)         # cpu
print(x.requires_grad)  # False
```

Các thao tác chuyển nơi lưu trữ giữ nguyên ý nghĩa dữ liệu *khi không đổi dtype hoặc cách sắp xếp*, nhưng có thể cần bản sao. Không nên giả định NumPy và PyTorch luôn chia sẻ cùng một vùng nhớ.

## 2. Chọn thiết bị tính toán

### 2.1. CPU và GPU khác nhau thế nào?

- **CPU** phù hợp xử lý điều khiển, đọc tệp, tiền xử lý, các tác vụ nhỏ hoặc nhiều thao tác tuần tự. RAM của hệ thống thường là nơi NumPy lưu dữ liệu.
- **GPU** thường có lợi cho các phép toán tensor lớn và song song như nhân ma trận, tích chập hay attention, miễn là phần cứng và bản cài thư viện hỗ trợ.
- **Chuyển CPU ↔ GPU** có thể tốn thời gian truyền dữ liệu và đồng bộ. Với mô hình nhỏ, chi phí này có khi lớn hơn phần tăng tốc của phép toán GPU.

Trong PyTorch, tên thiết bị `cuda` là giao diện thường dùng cho GPU tương thích với bản cài PyTorch (bao gồm một số môi trường có backend ROCm). Trên máy Apple có thể dùng backend `mps` khi khả dụng. **Sự tồn tại của GPU trong máy không bảo đảm môi trường PyTorch hiện tại sử dụng được nó.**

### 2.2. Phát hiện thiết bị và tạo tensor đúng nơi

Đoạn mã dưới đây chạy được trên máy **có hoặc không có CUDA**, chọn CPU làm phương án dự phòng:

```python
import torch

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print("Thiết bị:", device)

# Tạo trực tiếp ở thiết bị đích:
a = torch.randn((4, 8), device=device, dtype=torch.float32)
print(a.device, a.dtype, a.shape)
```

Nếu môi trường hỗ trợ MPS, có thể chọn thêm:

```python
import torch

if torch.cuda.is_available():
    device = torch.device("cuda")
elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
    device = torch.device("mps")
else:
    device = torch.device("cpu")
```

Hầu hết ví dụ trong bài dùng CPU hoặc CUDA cho dễ kiểm chứng. Khi chọn MPS, cần kiểm tra khả năng hỗ trợ phép toán và dtype trong phiên bản PyTorch đang chạy.

Để dùng **nhiều GPU CUDA**, `cuda:0` và `cuda:1` là những thiết bị riêng. Mọi phép toán có nhiều toán hạng phải đặt các tensor ở thiết bị tương thích; PyTorch không tự chuyển một tensor CPU sang GPU chỉ vì toán hạng còn lại nằm trên GPU.

## 3. Chuyển tensor giữa CPU và GPU bằng `to()`

### 3.1. API cơ bản

Các cách gọi thông dụng:

```python
import torch

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
x_cpu = torch.arange(6, dtype=torch.float32).reshape(2, 3)

x_device = x_cpu.to(device)              # CPU -> CUDA nếu CUDA có sẵn
x_cpu_again = x_device.to("cpu")          # Thiết bị hiện tại -> CPU
x_float64 = x_device.to(dtype=torch.float64)
x_both = x_cpu.to(device=device, dtype=torch.float32)

print(x_cpu.device, x_device.device, x_cpu_again.device)
print(x_device.dtype, x_float64.dtype)
```

- `tensor.to(device)` tạo tensor trên thiết bị mong muốn. Nếu tensor đã đúng device và dtype và không ép sao chép, `to()` có thể **trả lại chính tensor đó**.
- `tensor.cpu()` và `tensor.cuda()` là các cách gọi tiện lợi; **`cuda()` sẽ lỗi nếu backend hoặc thiết bị CUDA không khả dụng**.
- `tensor.to(dtype=...)` đổi kiểu dữ liệu; **không tự đổi thiết bị**.
- `tensor.to(device, copy=True)` yêu cầu sao chép kể cả khi đã đúng device và dtype.
- `to()` thông thường **không biến đổi tensor nguồn tại chỗ**; cần gán kết quả, ví dụ `x = x.to(device)`.

Ví dụ nhầm lẫn thường gặp:

```python
x = torch.ones(2)
x.to(device)         # Bỏ mất kết quả; x vẫn ở thiết bị cũ
x = x.to(device)     # Đúng: biến x tham chiếu tensor được chuyển
```

**Ngoại lệ cần nhớ:** `model.to(device)` của `torch.nn.Module` **cập nhật các tham số/buffer của module tại chỗ** và trả về module. Khác biệt này rất quan trọng khi chuyển cả mô hình.

### 3.2. Đưa dữ liệu và mô hình về cùng thiết bị

```python
import torch
from torch import nn

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

model = nn.Linear(3, 2).to(device)
features = torch.randn(5, 3).to(device)
outputs = model(features)

assert outputs.shape == (5, 2)
assert outputs.device == next(model.parameters()).device
```

Nếu `model` ở CUDA nhưng `features` ở CPU, phép nhân ma trận trong mô hình thường báo lỗi không khớp thiết bị. Không nên khắc phục bằng cách luôn chuyển mô hình qua lại trong mỗi batch; cách đúng là đặt mô hình lên thiết bị đích một lần và **chuyển từng batch dữ liệu**.

Khi huấn luyện, nên đặt mô hình lên thiết bị đích **trước khi tạo optimizer**, để optimizer nắm đúng các tham số đang được tối ưu.

### 3.3. Đổi dtype có thể làm mất thông tin

```python
import torch

ids = torch.tensor([1, 2, 3], dtype=torch.int64)
ids_as_float = ids.to(torch.float32)
assert ids_as_float.dtype == torch.float32

values = torch.tensor([1.9, -2.4], dtype=torch.float32)
as_int = values.to(torch.int64)
print(as_int.tolist())  # [1, -2]: phần lẻ bị cắt bỏ
```

Đổi `float64` sang `float32` có thể làm tròn số; đổi số thực sang số nguyên làm mất phần thập phân. Khi dùng float16/bfloat16 trên GPU, độ chính xác và dải giá trị thay đổi. Nếu cần đạo hàm, đổi tensor từ kiểu số thực sang số nguyên cũng làm mất khả năng theo dõi gradient ở kết quả vì kiểu nguyên không hỗ trợ `requires_grad`.

## 4. Từ NumPy sang PyTorch: sao chép hay chia sẻ bộ nhớ?

NumPy thường quản lý **mảng trong bộ nhớ CPU**. Có ba cách quen thuộc để tạo tensor PyTorch:

| Cách tạo | Nguồn | Bộ nhớ CPU | Ghi chú |
| --- | --- | --- | --- |
| `torch.from_numpy(a)` | `numpy.ndarray` | **Chia sẻ** dữ liệu gốc khi được hỗ trợ | Tạo tensor CPU, dtype theo mảng NumPy |
| `torch.as_tensor(a)` | Mảng, tensor hoặc dữ liệu phù hợp | **Có thể chia sẻ** nếu điều kiện cho phép | Tránh sao chép khi dtype/device tương thích |
| `torch.tensor(a)` | Mảng, list, tensor | **Tạo bản sao** | Tách khỏi bộ nhớ nguồn; khi nguồn là tensor, không giữ lịch sử autograd cũ |

### 4.1. `torch.from_numpy()`: cùng một vùng nhớ

```python
import numpy as np
import torch

array = np.array([10, 20, 30], dtype=np.float32)
tensor = torch.from_numpy(array)

array[0] = 99
print(tensor.tolist())  # [99.0, 20.0, 30.0]

tensor[1] = -5
print(array.tolist())   # [99.0, -5.0, 30.0]
```

Hai đối tượng có thể cùng truy cập **một khối dữ liệu CPU**; thay đổi giá trị qua bên này xuất hiện ở bên kia. Đây là ưu thế về hiệu năng khi không cần sao chép, nhưng cũng là nguồn gây lỗi khó tìm nếu một thư viện sửa dữ liệu mà thư viện khác đang dùng.

Nếu muốn dữ liệu độc lập:

```python
tensor_independent = torch.from_numpy(array.copy())
# Hoặc:
tensor_independent = torch.tensor(array)
```

Những lưu ý quan trọng:

- `torch.from_numpy()` tạo tensor **trên CPU**, không đưa mảng NumPy lên GPU.
- NumPy thường mặc định `float64` khi tạo mảng số thực bằng nhiều API; PyTorch thường huấn luyện với `float32`. Phải kiểm tra `dtype` thay vì đoán.
- Mảng có **stride âm** (ví dụ `array[::-1]`) không được `torch.from_numpy` hỗ trợ trực tiếp trong các tình huống thường gặp; sử dụng `array[::-1].copy()` trước khi chuyển.
- Mảng NumPy **chỉ đọc** không phải vùng nhớ an toàn để sửa thông qua tensor. Nếu cần ghi, hãy tạo bản sao có thể ghi trước.
- Chia sẻ bộ nhớ chỉ diễn ra khi điều kiện loại dữ liệu, layout và thiết bị cho phép. Nếu yêu cầu chuyển lên GPU, cần bước truyền dữ liệu riêng.

### 4.2. `torch.as_tensor()` và `torch.tensor()`

```python
import numpy as np
import torch

a = np.array([[1, 2], [3, 4]], dtype=np.float32)
shared = torch.as_tensor(a)
copied = torch.tensor(a)

a[0, 0] = 100
print(shared[0, 0].item())  # 100.0
print(copied[0, 0].item())  # 1.0
```

`torch.as_tensor` thích hợp khi muốn tránh bản sao không cần thiết; `torch.tensor` hợp lý khi cần vùng nhớ tách biệt. Nếu đầu vào đã là **tensor có gradient**, không dùng `torch.tensor(existing_tensor)` để “sao chép mà vẫn giữ đồ thị”: thao tác đó tạo tensor mới và **ngắt lịch sử autograd**. Khi cần bản sao có gradient, hãy dùng `existing_tensor.clone()`.

### 4.3. Chuẩn hóa dtype trước khi lên GPU

```python
import numpy as np
import torch

raw = np.array([[0.1, 0.2], [0.3, 0.4]])  # thường là float64
features_np = raw.astype(np.float32, copy=False)
features_cpu = torch.from_numpy(features_np)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
features_device = features_cpu.to(device)

assert features_device.dtype == torch.float32
assert features_device.shape == (2, 2)
```

Trong bộ dữ liệu phân loại, đặc trưng đầu vào thường là `float32`, còn nhãn lớp cho `torch.nn.CrossEntropyLoss` thường phải là số nguyên `torch.long` (`int64`). Nếu tự ý đổi nhãn lớp sang float hoặc để đặc trưng ở float64 trong khi trọng số là float32, phép tính có thể lỗi hoặc không đúng mục tiêu.

## 5. Từ PyTorch sang NumPy: `detach().cpu().numpy()`

### 5.1. Quy trình an toàn cho kết quả dự đoán

Với tensor dùng trong autograd, công thức thông dụng để xuất mảng NumPy là:

```python
import torch

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
x = torch.tensor([1.0, 2.0, 3.0], device=device, requires_grad=True)
y = 2 * x + 1

y_numpy = y.detach().cpu().numpy()
print(y_numpy)  # [3. 5. 7.]
```

Ý nghĩa từng bước:

1. **`detach()`** tạo một tensor không tiếp tục theo dõi gradient từ đồ thị hiện tại. Tensor kết quả vẫn có thể **chia sẻ bộ nhớ** với tensor ban đầu.
2. **`cpu()`** chuyển dữ liệu về bộ nhớ CPU nếu tensor đang ở GPU; bước này có thể cần sao chép và đồng bộ.
3. **`numpy()`** tạo mảng NumPy từ tensor CPU có dtype/layout phù hợp; trong những trường hợp thông dụng, mảng và tensor CPU **chia sẻ vùng nhớ**.

Nếu muốn mảng NumPy **hoàn toàn độc lập để sửa đổi**:

```python
y_numpy_independent = y.detach().cpu().numpy().copy()
```

Đừng bỏ qua `detach()` chỉ vì tensor đang ở CPU. `y.cpu().numpy()` có thể lỗi nếu `y.requires_grad=True`. Ngược lại, `y.numpy()` có thể lỗi nếu `y` vẫn nằm trên GPU. Một số dtype hoặc layout đặc biệt, ví dụ `bfloat16`, cũng có thể cần chuyển về dtype NumPy hỗ trợ trước khi gọi `numpy()`:

```python
# Hợp lý với đầu ra bfloat16 cần phân tích trên NumPy:
values_np = y.detach().to(device="cpu", dtype=torch.float32).numpy()
```

### 5.2. `detach()` không phải `clone()`

Chạy trên CPU:

```python
import torch

x = torch.tensor([1.0, 2.0], requires_grad=True)
view = x.detach()                  # Ngắt gradient nhưng có thể dùng chung storage
copy = x.detach().clone()          # Ngắt gradient và sao chép storage

# Không thay đổi x qua view khi x còn dùng để tính backward.
print(view.data_ptr() == x.data_ptr())  # True trong ví dụ này
print(copy.data_ptr() == x.data_ptr())  # False
```

Sửa mảng NumPy chia sẻ bộ nhớ với một tensor còn dùng trong autograd có thể khiến tính đạo hàm sai hoặc tạo hành vi không mong muốn. Tránh thao tác ghi ngoài PyTorch lên những tensor đang tham gia tính loss; dùng bản sao độc lập cho phân tích.

### 5.3. Một số cách xuất dữ liệu khác

| Cách | Khi dùng | Điều cần cân nhắc |
| --- | --- | --- |
| `x.item()` | Đọc **một** giá trị scalar | Có thể gây đồng bộ GPU; lỗi nếu tensor có nhiều phần tử |
| `x.tolist()` | Đọc danh sách Python nhỏ | Tạo nhiều đối tượng Python, tốn chi phí cho mảng lớn |
| `x.detach().cpu().numpy()` | Đánh giá bằng NumPy, scikit-learn hoặc vẽ đồ thị | Cắt đồ thị gradient; có thể chia sẻ storage CPU |
| `x.detach().cpu().numpy().copy()` | Cần chỉnh sửa kết quả độc lập | Tốn thêm bộ nhớ do sao chép |
| `x.to(device="cpu", dtype=torch.float32)` | Cần vừa đổi device vừa đổi dtype | Việc giảm độ chính xác vẫn có thể xảy ra |

Khi cần xuất **hàng nghìn giá trị**, nên gom kết quả thành một tensor rồi chuyển một lần. Gọi `.item()` cho từng phần tử trên GPU có thể làm chương trình chậm do liên tục chờ kết quả từ thiết bị.

## 6. Chuyển device có ảnh hưởng thế nào đến autograd?

### 6.1. Đồ thị tính toán có thể đi qua lệnh `to()`

Trong PyTorch, autograd xây đồ thị theo các phép toán khả vi trên tensor có `requires_grad=True`. **Chuyển một tensor số thực giữa CPU và GPU bằng `to()` không mặc định cắt đồ thị.** Gradient có thể đi ngược qua phép sao chép sang thiết bị trước đó.

```python
import torch

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
x_cpu = torch.tensor([1.0, 2.0, 3.0], requires_grad=True)
x_device = x_cpu.to(device)

loss = (x_device ** 2).sum()
loss.backward()

print(x_cpu.grad)  # tensor([2., 4., 6.]) trên CPU
assert torch.allclose(x_cpu.grad, torch.tensor([2., 4., 6.]))
```

Đạo hàm xuất phát từ \(L=\sum_i x_i^2\), vì vậy:

\[
\frac{\partial L}{\partial x_i}=2x_i.
\]

Nếu `device` là CUDA, autograd đưa gradient trở lại tensor lá `x_cpu`. Nếu `device` là CPU, `to()` không cần tạo bản sao mới nhưng kết quả toán học vẫn đúng. Trong quá trình huấn luyện thông thường, tạo dữ liệu và tham số đúng nơi sẽ hiệu quả hơn việc liên tục di chuyển các tensor trong đồ thị.

### 6.2. Ba thao tác dễ nhầm

| Thao tác | Dữ liệu được sao chép? | Còn đường gradient về tensor gốc? |
| --- | --- | --- |
| `x.to(device)` với dtype khả vi | Khi cần chuyển device/dtype | **Có**, nếu thao tác phù hợp autograd |
| `x.clone()` | **Có** | **Có**, nếu `x` có gradient |
| `x.detach()` | Không nhất thiết | **Không** đi về lịch sử trước đó |

Đổi sang kiểu nguyên, chuyển qua NumPy hoặc dùng `torch.tensor(x)` để bọc lại tensor đều không phải cách chuyển dữ liệu giữ nguyên dòng gradient. Nếu một lớp mạng cần tối ưu đầu vào qua NumPy, phép biến đổi NumPy thông thường không được autograd của PyTorch theo dõi; cần cài phép toán trong PyTorch hoặc định nghĩa hàm autograd tùy chỉnh có backward chính xác.

### 6.3. `no_grad()` và `inference_mode()`

Khi chỉ dự đoán, không cần lưu đồ thị gradient:

```python
import torch

model.eval()
with torch.inference_mode():
    prediction = model(features_device)
    prediction_np = prediction.cpu().numpy()
```

`model.eval()` đặt các lớp như Dropout/BatchNorm vào chế độ đánh giá, **không tự tắt gradient**. `torch.no_grad()` và `torch.inference_mode()` kiểm soát việc ghi đồ thị autograd; `inference_mode()` có thêm tối ưu cho trường hợp dự đoán và hạn chế một số thao tác sau đó với tensor được tạo trong chế độ này. Với code dự đoán thông thường, hai cách này tránh giữ đồ thị không cần thiết.

Nếu cần đo gradient hoặc thực hiện phép tính tiếp trong một đồ thị huấn luyện, **không sử dụng `detach()` hay `inference_mode()`** ở đoạn cần đạo hàm.

## 7. Ví dụ hoàn chỉnh: NumPy → DataLoader → GPU → NumPy

Ví dụ sau xây bộ dữ liệu phân loại giả lập trên CPU, chuyển từng batch lên thiết bị, huấn luyện mô hình tuyến tính bằng cross-entropy, rồi đưa xác suất dự đoán về NumPy để đánh giá. **Dữ liệu được tạo giả lập cho mục đích minh họa đường đi của tensor; các con số không chứng minh chất lượng mô hình trên dữ liệu thật.**

```python
import numpy as np
import torch
import torch.nn.functional as F
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

# 1. Chọn thiết bị huấn luyện.
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# 2. Dữ liệu NumPy được tạo và chuẩn hóa dtype trên CPU.
rng = np.random.default_rng(42)
features_np = rng.normal(size=(512, 4)).astype(np.float32)
labels_np = (features_np[:, 0] + features_np[:, 1] > 0).astype(np.int64)

# 3. Bọc mảng bằng tensor CPU, không cần sao chép nếu phù hợp.
features_cpu = torch.from_numpy(features_np)
labels_cpu = torch.from_numpy(labels_np)
dataset = TensorDataset(features_cpu, labels_cpu)

# pin_memory chỉ hữu ích trong kịch bản chuyển batch CPU -> CUDA thích hợp.
loader = DataLoader(
    dataset,
    batch_size=64,
    shuffle=True,
    num_workers=0,
    pin_memory=(device.type == "cuda"),
)

# 4. Đưa mô hình lên thiết bị trước khi tạo optimizer.
model = nn.Linear(in_features=4, out_features=2).to(device)
optimizer = torch.optim.AdamW(model.parameters(), lr=0.01)

# 5. Huấn luyện: mỗi batch được chuyển lên đúng thiết bị.
model.train()
for features_batch_cpu, labels_batch_cpu in loader:
    features_batch = features_batch_cpu.to(
        device, non_blocking=(device.type == "cuda")
    )
    labels_batch = labels_batch_cpu.to(
        device, non_blocking=(device.type == "cuda")
    )

    logits = model(features_batch)
    loss = F.cross_entropy(logits, labels_batch)

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()

# 6. Đánh giá: không theo dõi gradient; xuất NumPy đúng cách.
model.eval()
with torch.inference_mode():
    first_five = features_cpu[:5].to(device)
    probabilities = torch.softmax(model(first_five), dim=1)
    probabilities_np = probabilities.cpu().numpy()

assert probabilities_np.shape == (5, 2)
assert np.allclose(probabilities_np.sum(axis=1), 1.0, atol=1e-5)
print("device:", device)
print("shape:", probabilities_np.shape)
print("Ví dụ xác suất:", probabilities_np[0])
```

**Điểm cần quan sát:**

1. NumPy nhận `float32` cho đặc trưng, `int64` cho nhãn.
2. `torch.from_numpy` tạo tensor CPU và có thể chia sẻ bộ nhớ với mảng nguồn.
3. Mô hình và batch nằm cùng `device`; lệnh `loss.backward()` cập nhật gradient của tham số mô hình.
4. `DataLoader(pin_memory=True)` được bật khi thiết bị là CUDA, hỗ trợ đường truyền phù hợp từ RAM khóa trang.
5. Kết quả được lấy về CPU trong `inference_mode`, rồi đưa sang NumPy để phân tích.

Trong dự án thật, cần **chia train/validation/test độc lập**, xử lý dữ liệu thiếu, cân nhắc phân bố lớp, ghi seed và cấu hình. Không dùng kết quả huấn luyện trên dữ liệu giả lập làm bằng chứng cho chất lượng mô hình ngoài thực tế.

## 8. Tối ưu thời gian chuyển dữ liệu và bộ nhớ

### 8.1. Tránh chuyển dữ liệu lặp đi lặp lại

Ví dụ kém hiệu quả:

```python
# Bị lặp ở từng bước và trả dữ liệu về CPU không cần thiết:
for batch_cpu in batches:
    batch_gpu = batch_cpu.to("cuda")
    result_gpu = model(batch_gpu)
    result_cpu = result_gpu.cpu()  # Có thể buộc đồng bộ mỗi batch
```

Trong huấn luyện, hãy giữ **mô hình, activation và loss** ở cùng thiết bị; chỉ chuyển input/target cần thiết. Khi cần thống kê, có thể gom kết quả và chuyển về CPU theo lô hoặc sau một vòng đánh giá. Với hệ thống streaming, cân bằng độ trễ và dung lượng bộ nhớ là việc cần đo thực tế.

Không nên đưa **toàn bộ** dataset lên GPU nếu không đủ VRAM; thường chỉ đưa từng batch lên. Cũng không nên truyền từng mẫu nhỏ qua GPU riêng biệt nếu có thể gom batch.

### 8.2. `pin_memory=True` và `non_blocking=True`

Trên hệ thống CUDA, bộ nhớ CPU *pinned/page-locked* có thể hỗ trợ truyền **host → device** hiệu quả, nhất là khi cần chồng lấp truyền dữ liệu với phép tính. Thông dụng:

```python
loader = DataLoader(dataset, batch_size=64, pin_memory=True)

for x_cpu, y_cpu in loader:
    x_gpu = x_cpu.to("cuda", non_blocking=True)
    y_gpu = y_cpu.to("cuda", non_blocking=True)
    # Forward, loss và backward ở CUDA ...
```

`non_blocking=True` là **yêu cầu cho phép truyền bất đồng bộ khi điều kiện thực thi cho phép**, chứ không phải bảo đảm mọi lệnh đều không chờ. Lợi ích thực tế phụ thuộc bộ nhớ pinned, kích thước truyền, backend, luồng CUDA và nhu cầu sử dụng dữ liệu ngay sau đó. `pin_memory=True` cũng có chi phí RAM/CPU; không mặc định có lợi trên tập nhỏ hoặc khi chạy CPU.

Đặc biệt, không nên suy ra bản sao **GPU → CPU** đã sẵn sàng chỉ vì dùng `non_blocking=True`. Nếu chuyển bất đồng bộ về CPU và đọc lập tức trước khi đồng bộ đúng cách, dữ liệu có thể chưa hoàn tất truyền.

### 8.3. Đồng bộ khi đo thời gian GPU

Nhiều phép toán CUDA được xếp hàng **bất đồng bộ** so với luồng CPU. Đo thời gian bao quanh lệnh kernel nhưng không đợi GPU hoàn tất dễ cho kết quả quá thấp. Ví dụ minh họa cách đo thời gian thực hiện một phép nhân ma trận đã tạo sẵn dữ liệu:

```python
import time
import torch

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
a = torch.randn(1024, 1024, device=device)
b = torch.randn(1024, 1024, device=device)

_ = a @ b  # warm-up tối thiểu
if device.type == "cuda":
    torch.cuda.synchronize()

start = time.perf_counter()
result = a @ b
if device.type == "cuda":
    torch.cuda.synchronize()
elapsed_ms = (time.perf_counter() - start) * 1000

print(f"Thời gian phép nhân: {elapsed_ms:.3f} ms")
```

Đây chỉ là **một phép đo minh họa**, chưa đủ làm benchmark. Khi so sánh CPU/GPU, cần làm ấm thiết bị, lặp nhiều lần, theo dõi phương sai, ghi thông số máy, PyTorch/backend, dtype, kích thước tensor, và xác định rõ **có tính thời gian CPU → GPU → CPU hay không**.

Ví dụ, nếu phép nhân GPU mất ít thời gian nhưng chuyển dữ liệu qua lại tốn nhiều hơn, tổng thời gian end-to-end vẫn có thể kém CPU. Dùng benchmark theo luồng xử lý thực để quyết định triển khai.

### 8.4. Quản lý bộ nhớ GPU

- Tensor trên GPU chiếm VRAM; tránh giữ tham chiếu không cần thiết đến activation hoặc loss có đồ thị gradient.
- Lưu `loss.item()` để ghi log một scalar thay vì giữ tensor `loss` của mọi batch; nhưng ghi từng bước có thể tạo điểm đồng bộ GPU, nên chọn tần suất hợp lý.
- Dùng `with torch.inference_mode():` trong dự đoán để tránh lưu dữ liệu phục vụ backward.
- Nếu gặp lỗi hết bộ nhớ, cân nhắc giảm batch size, độ phân giải/độ dài chuỗi, dùng gradient accumulation hoặc mixed precision phù hợp.
- `torch.cuda.empty_cache()` chỉ giải phóng một phần vùng nhớ **cache không được tensor hiện có sử dụng** của bộ cấp phát; không giải phóng tensor còn tham chiếu và không thay thế việc sửa lỗi giữ đồ thị quá lâu.

## 9. Trao đổi dữ liệu với các thư viện số học khác

### 9.1. NumPy, pandas và scikit-learn thường dùng CPU

Đa số phép toán NumPy chuẩn, DataFrame pandas và nhiều bộ ước lượng scikit-learn sử dụng **dữ liệu CPU**. Một tensor CUDA không thể đưa trực tiếp cho các API này rồi mặc định phần mềm tự chuyển cho đúng.

Ví dụ, dùng scikit-learn để đánh giá dự đoán của mô hình PyTorch:

```python
import torch
from sklearn.metrics import classification_report

model.eval()
with torch.inference_mode():
    pred_logits = model(features_device)
    predicted_labels = pred_logits.argmax(dim=1)

y_pred_np = predicted_labels.cpu().numpy()
y_true_np = labels_device.cpu().numpy()
print(classification_report(y_true_np, y_pred_np, zero_division=0))
```

Trong đoạn minh họa, `features_device` và `labels_device` phải được chuẩn bị trước, nằm cùng thiết bị với `model` và cùng số mẫu. Khi đánh giá tập lớn, nên thu thập nhiều batch, gom kết quả rồi chuyển/đánh giá thay vì giả định tất cả dữ liệu vừa VRAM.

Đối với pandas, cách phổ biến là `df.to_numpy()` để lấy mảng, kiểm tra dtype/giá trị thiếu, sau đó chuyển sang tensor. Dữ liệu cột dạng chuỗi, category hoặc chứa `NaN` cần được xử lý rõ ràng trước khi vào mô hình.

### 9.2. DLPack: trao đổi tensor giữa thư viện hỗ trợ

**DLPack** là một giao thức giúp trao đổi bộ nhớ tensor giữa các thư viện hỗ trợ, có thể tránh sao chép khi dtype, device, layout và cơ chế sở hữu bộ nhớ tương thích. Ví dụ, trong những phiên bản PyTorch và NumPy hỗ trợ giao thức:

```python
import numpy as np
import torch

x_cpu = torch.arange(6, dtype=torch.float32).reshape(2, 3)
numpy_view = np.from_dlpack(x_cpu)   # NumPy nhận tensor CPU qua __dlpack__
print(numpy_view.shape)             # (2, 3)

# Mảng NumPy dùng làm nguồn ở chiều ngược lại cần hỗ trợ xuất DLPack.
numpy_writable = np.arange(6, dtype=np.float32).reshape(2, 3)
torch_view = torch.from_dlpack(numpy_writable)
print(torch_view.shape)             # torch.Size([2, 3])
```

Mảng nhận bởi `np.from_dlpack(x_cpu)` thường ở trạng thái **chỉ đọc**; không dùng ngay mảng đó làm nguồn xuất DLPack chiều ngược lại nếu thư viện từ chối xuất buffer chỉ đọc. DLPack không phải lời hứa mọi cặp thư viện sẽ cùng chia sẻ bộ nhớ; hỗ trợ và quy tắc sở hữu bộ nhớ khác nhau theo phiên bản. Với thư viện GPU như CuPy hoặc JAX, cần kiểm tra khả năng tương thích device/backend, việc đồng bộ luồng và quyền truy cập vào vùng nhớ trước khi trao đổi.

**DLPack không khôi phục được autograd xuyên thư viện.** Kể cả khi hai thư viện cùng dùng một vùng nhớ, phép toán bên ngoài PyTorch thường **không được ghi vào đồ thị gradient PyTorch**. Nếu cần đạo hàm qua ranh giới thư viện, phải có cơ chế tích hợp riêng, không thể dựa vào việc chia sẻ con trỏ.

### 9.3. Layout, strides và contiguous

NumPy và PyTorch đều có khái niệm *strides* để xác định cách đi qua phần tử trong bộ nhớ. Một tensor chuyển vị có thể **không contiguous**:

```python
import torch

x = torch.arange(12, dtype=torch.float32).reshape(3, 4)
y = x.transpose(0, 1)

print(x.shape, x.is_contiguous())  # torch.Size([3, 4]) True
print(y.shape, y.is_contiguous())  # torch.Size([4, 3]) False

z = y.contiguous()
print(z.is_contiguous())          # True
```

Không contiguous **không đồng nghĩa dữ liệu sai**; nhiều phép toán hỗ trợ stride khác nhau. Tuy nhiên, một số phép toán, backend hoặc giao thức trao đổi có yêu cầu layout cụ thể và có thể cần bản sao contiguous. Dùng `contiguous()` khi thực sự cần, vì nó có thể phát sinh sao chép lớn. Với tensor `[B,C,H,W]`, phải phân biệt rõ thứ tự chiều với `[B,H,W,C]`; chuyển thiết bị **không tự hoán vị trục**.

## 10. Áp dụng cho năm nhóm dữ liệu học sâu

| Nhóm dữ liệu | Dạng đầu vào thường gặp | Quy tắc chuyển đổi quan trọng |
| --- | --- | --- |
| **Ảnh** | NumPy `[H,W,C]` → PyTorch `[B,C,H,W]` | Đổi trục có chủ đích, chuyển sang float và chuẩn hóa đúng mô hình; tránh nhầm kênh màu hoặc thang `[0,255]`/`[0,1]` |
| **Âm thanh** | Waveform `[T]`/`[C,T]`, log-mel `[F,T]` | Nhất quán sample rate, chiều kênh, độ dài và dtype; không vô tình tính đặc trưng trên CPU cho từng frame rồi truyền GPU liên tục |
| **Văn bản** | Token ID `[B,L]` và attention mask | Token ID của embedding thường cần `int64`; không đổi ID sang `float32` khi đưa lên GPU |
| **Chuỗi thời gian** | Cửa sổ `[B,T,F]` | Chuẩn hóa dùng thống kê train; bảo toàn thứ tự thời gian và không lấy thông tin tương lai khi xây batch |
| **Đồ thị** | Đặc trưng đỉnh/cạnh, chỉ số kết nối | Đưa dữ liệu đặc trưng và chỉ số cạnh về device phù hợp với toán tử GNN; chỉ số thường dùng dtype nguyên phù hợp |

### 10.1. Ví dụ ảnh: chuyển từ HWC sang NCHW

```python
import numpy as np
import torch

image_hwc = np.zeros((64, 64, 3), dtype=np.uint8)  # H, W, C
image_chw = np.transpose(image_hwc, (2, 0, 1)).copy()
image_float = image_chw.astype(np.float32) / 255.0

image_tensor = torch.from_numpy(image_float).unsqueeze(0)  # [1, C, H, W]
assert image_tensor.shape == (1, 3, 64, 64)
```

Đối với mô hình tiền huấn luyện, chuẩn hóa bằng mean/std đúng với cách mô hình được huấn luyện (nếu được yêu cầu). Việc chuyển device không xử lý giúp các khác biệt preprocessing.

### 10.2. Ví dụ văn bản: token và mask

```python
import torch

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
token_ids_cpu = torch.tensor([[12, 34, 56, 0]], dtype=torch.long)
attention_mask_cpu = torch.tensor([[1, 1, 1, 0]], dtype=torch.long)

token_ids = token_ids_cpu.to(device)
attention_mask = attention_mask_cpu.to(device)

assert token_ids.dtype == torch.int64
assert token_ids.device == attention_mask.device
```

Không thể “tiết kiệm bộ nhớ” bằng cách đổi token ID sang `float16` rồi giả định mô hình embedding vẫn dùng được như cũ. Chỉ số token mang **ý nghĩa nguyên rời rạc**, khác với embedding số thực sau bước lookup.

### 10.3. Ví dụ đồ thị: tránh sai device của chỉ số cạnh

Trong một GNN, đặc trưng đỉnh có thể là tensor float32 nhưng `edge_index` thường gồm các chỉ số nguyên. Khi toán tử nhận cả hai tensor trên một thiết bị, cần chuyển **cả `x` và `edge_index`**, giữ kiểu nguyên cho chỉ số:

```python
import torch

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
x_cpu = torch.randn(4, 8)
edge_index_cpu = torch.tensor(
    [[0, 1, 2],
     [1, 2, 3]],
    dtype=torch.long,
)

x_device = x_cpu.to(device)
edge_index_device = edge_index_cpu.to(device)
assert x_device.device == edge_index_device.device
assert edge_index_device.dtype == torch.int64
```

Các thư viện GNN có thể yêu cầu định dạng cạnh và kiểu số cụ thể. Phải theo hợp đồng dữ liệu của toán tử được sử dụng, thay vì dựa vào hình dạng chung.

## 11. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Lỗi “tensors on different devices” | Input CPU nhưng trọng số GPU, hoặc hai tensor khác GPU | In `.device` của các toán hạng; chuyển về cùng device |
| `Can't call numpy() on Tensor that requires grad` | Tensor còn theo dõi gradient | Dùng `x.detach().cpu().numpy()` cho kết quả đánh giá |
| Không thể gọi `.numpy()` trên CUDA | NumPy chuẩn không đọc trực tiếp vùng nhớ GPU | Gọi `.cpu()` trước |
| Lỗi `mat1 and mat2 must have the same dtype` | Ví dụ input float64, weight float32 | Chuẩn hóa dtype trước khi gọi mô hình |
| Lỗi ở embedding/indexing | Token ID hoặc chỉ số cạnh bị đổi thành kiểu thực | Giữ kiểu số nguyên mà toán tử yêu cầu |
| `CUDA out of memory` | Batch lớn, tensor lưu trên GPU, giữ đồ thị quá lâu | Kiểm tra VRAM, batch, tham chiếu tensor, inference/no_grad |
| Tốc độ GPU thấp hơn CPU | Tác vụ nhỏ, chuyển dữ liệu/đồng bộ quá nhiều | Đo end-to-end, gom batch, giảm transfer và `.item()` |
| Sửa NumPy làm tensor thay đổi | Chia sẻ storage qua `from_numpy`/`numpy` | Tạo bản sao bằng `.copy()` hoặc `.clone()` |
| `from_numpy` lỗi với mảng đảo chiều | Stride âm không tương thích | Dùng mảng `copy()` contiguous |
| Gradient `None` hoặc bị mất | Dùng `detach()`, NumPy, `torch.tensor(t)` hoặc `no_grad` sai nơi | Kiểm tra `requires_grad`, `grad_fn` và các ranh giới chuyển đổi |

Một đoạn chẩn đoán ngắn:

```python
def inspect_tensor(name, x):
    print(
        name,
        "shape=", tuple(x.shape),
        "dtype=", x.dtype,
        "device=", x.device,
        "requires_grad=", x.requires_grad,
        "contiguous=", x.is_contiguous(),
    )
```

Chạy hàm này trên đầu vào, nhãn, đầu ra và một tham số mô hình giúp xác định nhanh lỗi về hình dạng, dtype và device. Không in toàn bộ tensor nếu dữ liệu lớn hoặc nhạy cảm.

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1. Khi nào có chia sẻ bộ nhớ?

Cho:

```python
import numpy as np
import torch

a = np.array([1.0, 2.0], dtype=np.float32)
b = torch.from_numpy(a)
c = torch.tensor(a)
a[0] = 10.0
```

Hãy dự đoán `b[0]` và `c[0]` khi đọc bằng `.item()`, rồi giải thích.

### Bài 2. Tìm lỗi chuyển GPU

```python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = torch.nn.Linear(4, 2).to(device)
x = torch.randn(8, 4)
x.to(device)
y = model(x)
```

Lệnh nào không có tác dụng như mong muốn? Sửa code để chạy trên cả máy CPU và máy CUDA.

### Bài 3. Đồ thị gradient

Cho `x = torch.tensor([2.0, -3.0], requires_grad=True)`, chuyển bằng `y = x.to(device)` với `device` chọn CPU/CUDA phù hợp, rồi tính `loss = (3 * y ** 2).sum()`. Hãy tính đạo hàm kỳ vọng của `x`. Có nên dùng `y.detach().cpu().numpy()` làm đầu vào để tính loss rồi mong `x.grad` được cập nhật không?

### Bài 4. So sánh tốc độ CPU và GPU

Thiết kế hai thí nghiệm cho phép nhân ma trận cùng kích thước: (a) chỉ tính thời gian kernel/phép tính trên device sau khi dữ liệu đã sẵn sàng, (b) tính tổng thời gian tạo hoặc nhận dữ liệu CPU, chuyển lên GPU, phép tính, chuyển kết quả về CPU. Vì sao kết luận có thể khác nhau?

### Bài 5. Pipeline đa phương thức

Một hệ thống có ảnh `uint8 [B,H,W,3]`, mã token `int64 [B,L]` và chuỗi cảm biến `float64 [B,T,F]` từ NumPy. Hãy nêu quy trình chuyển đổi đủ để ba nhánh mạng có thể chạy cùng một GPU, chú ý trục ảnh, dtype, chuẩn hóa và phân chia dữ liệu theo thời gian.

### Đáp án và gợi ý đối chiếu

**Bài 1.** `b[0].item() == 10.0` vì `from_numpy` chia sẻ bộ nhớ với `a` trong trường hợp này. `c[0].item() == 1.0` vì `torch.tensor(a)` đã sao chép giá trị tại thời điểm tạo.

**Bài 2.** Lệnh `x.to(device)` bỏ kết quả nên `x` vẫn ở CPU. Sửa thành:

```python
x = torch.randn(8, 4, device=device)
# Hoặc: x = x.to(device)
y = model(x)
```

**Bài 3.** Với \(L=3(2^2+(-3)^2)\), đạo hàm \(dL/dx_i=6x_i\), nên `x.grad == tensor([12., -18.])`. Chuyển qua NumPy làm mất đường gradient PyTorch; nếu cần backward, tiếp tục tính các phép toán khả vi trong PyTorch.

**Bài 4.** Cần lặp phép đo, làm ấm và đồng bộ CUDA đúng điểm đo; cố định shape, dtype và cấu hình máy. Trường hợp (a) phản ánh lợi thế tính toán khi dữ liệu nằm sẵn trên GPU, còn (b) phản ánh độ trễ end-to-end bao gồm transfer. Mô hình nhỏ có thể nhanh hơn trên CPU trong (b) dù GPU nhanh hơn trong (a).

**Bài 5.** Chuyển ảnh sang `[B,3,H,W]`, `float32` và chuẩn hóa theo yêu cầu encoder; giữ token ID `int64`; chuyển cảm biến từ float64 sang float32 nếu mô hình dùng float32 và đảm bảo không dùng thống kê tương lai để chuẩn hóa. Chuyển từng batch của cả ba đầu vào lên cùng `device`, đưa ba nhánh và head kết hợp lên device đó, kiểm tra nhãn/attention mask/mask cảm biến tương ứng. Chia train/validation/test trước khi tính thống kê tiền xử lý.

## 13. Ghi nhớ khi triển khai

Một pipeline chuyển dữ liệu đúng cần trả lời được **năm câu hỏi**: (1) tensor hiện đang ở thiết bị nào, (2) có dtype và shape nào, (3) thao tác vừa làm là sao chép hay chia sẻ storage, (4) cần giữ gradient hay xuất dữ liệu để đánh giá, và (5) chi phí chuyển dữ liệu có nằm trong phép đo hiệu năng hay không?

Các lệnh trọng tâm là `tensor.to(device)` để chuyển device, `torch.from_numpy` và `torch.as_tensor` để nhận dữ liệu CPU khi thích hợp, `tensor.detach().cpu().numpy()` để đưa kết quả ra thư viện số học, và `model.to(device)` để đặt mô hình. Hiểu rõ khác biệt giữa **device, dtype, storage và autograd** giúp giảm lỗi khi huấn luyện mạng nơ-ron, bảo toàn giá trị đánh giá và so sánh tốc độ các kiến trúc trên cơ sở thực nghiệm có thể kiểm chứng.
