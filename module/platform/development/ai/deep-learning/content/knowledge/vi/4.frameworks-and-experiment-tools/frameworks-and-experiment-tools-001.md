# Chuẩn bị môi trường Python, thư viện và quản lý phụ thuộc

> **Chương:** Công cụ thực hành  
> **Module:** `AI_DEEP_LEARNING` — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của trình thông dịch Python, môi trường ảo, thư viện, trình quản lý gói, phụ thuộc trực tiếp và phụ thuộc bắc cầu.
2. Tạo và sử dụng môi trường Python riêng cho một dự án học sâu trên Windows, Linux hoặc macOS.
3. Chọn, cài đặt và kiểm tra thư viện cho xử lý dữ liệu, huấn luyện, đánh giá, ghi log và sử dụng CPU/GPU.
4. Phân biệt danh sách phụ thuộc, ràng buộc phiên bản và tệp khóa phiên bản; tái tạo môi trường cho người khác hoặc trên máy tính khác.
5. Chẩn đoán lỗi do phiên bản không tương thích, chọn sai trình thông dịch, cài nhầm biến thể CPU/GPU hoặc thay đổi môi trường giữa hai lần thí nghiệm.

## 1. Vì sao môi trường là một phần của thí nghiệm học sâu?

Một thí nghiệm học sâu không chỉ gồm kiến trúc mạng và dữ liệu. Kết quả cũng phụ thuộc vào phiên bản Python, thư viện, trình điều khiển thiết bị, cách tính toán trên phần cứng và các thiết lập thực thi.

Ví dụ, hai thành viên cùng chạy một mô hình phân loại ảnh với cùng mã nguồn có thể gặp kết quả khác nhau vì:

- Một người chạy `torch` trong môi trường ảo của dự án, người kia dùng bản đã cài toàn hệ thống.
- Cả hai đều viết `import torch`, nhưng phiên bản gói hoặc cấu hình tăng tốc GPU khác nhau.
- Bộ nạp dữ liệu và thư viện xử lý ảnh thay đổi hành vi giữa các phiên bản.
- Một máy chạy CPU, máy khác chạy GPU với kiểu số học và thuật toán kernel khác.
- Notebook trỏ vào kernel cũ dù terminal đã được cài thư viện mới.

**Quản lý môi trường** giúp biết chính xác mã đang chạy bằng phần mềm nào, giảm lỗi cài đặt và làm cho việc so sánh thực nghiệm có ý nghĩa. Tuy nhiên, khôi phục đúng gói phần mềm mới là một phần của **tái lập môi trường**; để tái lập kết quả còn cần kiểm soát dữ liệu, seed, cấu hình huấn luyện, phần cứng và các phép tính không xác định.

### 1.1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Trình thông dịch | Chương trình thực thi mã Python | Một bản Python 3.x đã cài |
| Package/module | Mã có thể cài đặt hoặc import | Gói cài `scikit-learn`, module import `sklearn` |
| Trình quản lý gói | Công cụ cài, nâng cấp và giải quyết phụ thuộc | `pip`, `uv`, `conda` |
| Môi trường ảo | Vùng cài gói tách biệt theo dự án | Thư mục `.venv` do `venv` tạo |
| Phụ thuộc trực tiếp | Gói dự án chủ động sử dụng | `torch`, `numpy` |
| Phụ thuộc bắc cầu | Gói được phụ thuộc trực tiếp yêu cầu | Một thư viện nhỏ được `torch` hoặc `pandas` kéo theo |
| Ràng buộc phiên bản | Điều kiện cho phép bộ giải chọn phiên bản | `package>=a,<b` |
| Lockfile / snapshot | Bản ghi bộ phiên bản thực tế đã giải quyết | `uv.lock`, bản `requirements.txt` được khóa bởi công cụ |
| Backend tăng tốc | Hệ thống thực thi phép tính trên phần cứng | CUDA, ROCm, MPS, CPU |

Tên gói dùng khi **cài đặt** không phải lúc nào cũng trùng tên dùng khi **import**: `pip install Pillow` nhưng `from PIL import Image`; `pip install scikit-learn` nhưng `import sklearn`.

### 1.2. Mối liên hệ giữa môi trường và vòng đời thí nghiệm

~~~mermaid
flowchart TD
    A["Xác định bài toán và phần cứng"] --> B["Chọn phiên bản Python phù hợp"]
    B --> C["Tạo môi trường ảo riêng"]
    C --> D["Khai báo các thư viện cần thiết"]
    D --> E["Giải và khóa phụ thuộc"]
    E --> F["Cài đặt theo bản khóa"]
    F --> G["Kiểm tra import, forward, backward, thiết bị"]
    G --> H["Huấn luyện và lưu cấu hình/phiên bản"]
    H --> I["Chạy lại hoặc so sánh trên môi trường tái tạo"]
~~~

Các bước dưới đây dùng **Python + `venv` + `pip`** làm lộ trình mặc định vì ít thành phần và có sẵn trên nhiều hệ thống. Các công cụ như `uv`, `pip-tools`, `conda`, `mamba` hay Poetry có thể thay thế một số khâu; nên chọn một quy trình chính, tài liệu hóa nó và tránh cập nhật gói bằng nhiều trình quản lý khác nhau trong cùng môi trường mà không kiểm soát trạng thái.

## 2. Khảo sát hệ thống trước khi cài gói

### 2.1. Kiểm tra Python và `pip`

Mở terminal tại thư mục làm việc. Tùy hệ điều hành, chạy lệnh thích hợp:

**Windows (PowerShell):**

~~~powershell
py -0p
py -3 --version
~~~

Lệnh `py -0p` cho biết các bản Python mà Python Launcher tìm thấy, nếu launcher được cài. `py -3` gọi một bản Python 3 đang được launcher quản lý. Nếu không có `py`, kiểm tra `python --version` và đường dẫn cài đặt Python.

**Linux/macOS:**

~~~bash
python3 --version
python3 -m pip --version
~~~

Nhiều hệ thống gọi Python 3 bằng `python3`; một số chỉ có `python`. Hãy dùng đúng lệnh có mặt trên máy. Nếu chưa có Python, cài bản tương thích theo tài liệu chính thức của hệ điều hành hoặc trình phân phối Python được tổ chức sử dụng.

**Quy tắc chọn phiên bản:** ưu tiên bản Python ổn định mà **tất cả thư viện trọng yếu của dự án** công bố hỗ trợ. Đừng mặc định bản Python vừa ra mắt sẽ có ngay wheel cho PyTorch, TensorFlow và các thư viện chuyên dụng. Ghi lại chính xác phiên bản `major.minor.patch` đã thử nghiệm; khi đổi phiên bản Python phải kiểm tra tương thích và thực nghiệm lại.

Có thể hiểu ràng buộc:

\[
\text{Phiên bản Python hợp lệ}
=
\bigcap_{\text{gói cần dùng}}
\text{Tập phiên bản Python được hỗ trợ}.
\]

Nếu tập giao rỗng, cần thay đổi phiên bản hoặc lựa chọn thư viện; chỉ ép `pip` cài không giải quyết được sự không tương thích.

### 2.2. Kiểm tra hệ điều hành và phần cứng

Trước khi chọn bản framework, xác định:

- Hệ điều hành, kiến trúc CPU (ví dụ x86-64 hay ARM64) và bộ nhớ khả dụng.
- Có GPU NVIDIA, AMD hoặc Apple Silicon hay không; có yêu cầu chạy CPU thuần không?
- Mục tiêu là máy cá nhân, máy chủ, container hay hệ thống suy luận trên thiết bị biên?
- Giới hạn dung lượng đĩa, quyền cài đặt và kết nối internet của môi trường.

Máy có GPU NVIDIA có thể dùng:

~~~text
nvidia-smi
~~~

nếu driver và tiện ích NVIDIA đã cài. Lệnh hiển thị thông tin driver/GPU và có thể một mức phiên bản CUDA mà driver hỗ trợ; **không chứng minh** rằng Python đang có bản framework được build cho CUDA, hay môi trường ảo đã dùng GPU thành công. Cần kiểm tra bằng mã Python sau khi cài thư viện.

Với GPU AMD, khả năng hỗ trợ ROCm phụ thuộc dòng GPU, hệ điều hành, driver và bản framework. Với Apple Silicon, PyTorch có thể sử dụng backend MPS khi cấu hình được hỗ trợ. Không áp dụng nguyên xi lệnh cài bản CUDA cho những hệ thống này.

### 2.3. Chọn môi trường phù hợp với tài nguyên

Nếu mục tiêu đang là học API mạng nơ-ron, lập trình vòng huấn luyện và chạy ví dụ nhỏ, **CPU thường đủ để kiểm tra tính đúng đắn**. GPU hữu ích khi dữ liệu và mô hình lớn, nhưng tạo thêm phụ thuộc về driver, backend và khả năng tương thích binary.

Một lộ trình thực tế là: kiểm tra import và mô hình nhỏ trên CPU, xác nhận bài toán và dữ liệu, rồi mới chuyển sang cấu hình GPU thích hợp cho thử nghiệm nặng. Điều này làm cho lỗi thư viện và lỗi phần cứng dễ tách biệt hơn.

## 3. Tạo môi trường ảo riêng cho dự án

Ví dụ dự án minh họa có tên `deep-learning-lab`; các tên và đường dẫn sau chỉ dùng để giải thích, không phụ thuộc vào cấu trúc của module đang học.

~~~text
deep-learning-lab/
├── .venv/                # môi trường ảo, không đưa vào Git
├── src/                  # mã huấn luyện và đánh giá
├── configs/              # cấu hình kiến trúc/thí nghiệm
├── requirements.in       # các phụ thuộc trực tiếp cần quản lý
├── requirements.txt      # bộ phiên bản giải quyết được, khi sử dụng pip-tools
├── README.md             # cách tái tạo môi trường
└── .gitignore
~~~

### 3.1. Tạo `.venv` bằng `venv`

Từ thư mục gốc của dự án, chọn **một** nhóm lệnh theo hệ điều hành.

**Windows PowerShell:**

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version
~~~

**Linux/macOS:**

~~~bash
python3 -m venv .venv
./.venv/bin/python --version
./.venv/bin/python -m pip --version
~~~

Mỗi lệnh sau đây dùng **trình thông dịch nằm trong `.venv`**. Cách gọi theo đường dẫn cụ thể tránh phụ thuộc việc terminal đã kích hoạt môi trường hay chưa và tránh trường hợp lệnh `pip` độc lập trỏ đến Python khác.

Nếu muốn kích hoạt để dùng `python` ngắn gọn:

~~~powershell
# Windows PowerShell, khi chính sách thực thi script cho phép
.\.venv\Scripts\Activate.ps1
python -m pip --version
~~~

~~~bash
# Linux/macOS, trong bash hoặc zsh
source .venv/bin/activate
python -m pip --version
~~~

Sau kích hoạt, có thể dùng `deactivate` để thoát môi trường. Nếu PowerShell chặn script kích hoạt theo chính sách của máy, **không cần thay đổi chính sách bảo mật** để làm tiếp: dùng trực tiếp `.\.venv\Scripts\python.exe`.

### 3.2. Nâng cấp công cụ cài gói trong đúng môi trường

**Windows:**

~~~powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
~~~

**Linux/macOS:**

~~~bash
./.venv/bin/python -m pip install --upgrade pip
~~~

Cú pháp `python -m pip` bảo đảm lệnh `pip` được gọi từ chính trình thông dịch đã chỉ định.

Có thể xác minh nơi mã sẽ chạy:

~~~python
import sys
print(sys.version)
print(sys.executable)
print(sys.prefix)
print(sys.base_prefix)
print("Đang ở venv:", sys.prefix != sys.base_prefix)
~~~

Trong `venv` tiêu chuẩn, `sys.prefix` thường trỏ tới thư mục môi trường ảo, còn `sys.base_prefix` trỏ tới Python gốc. Với các hệ thống quản lý môi trường khác, cách nhận diện có thể khác.

**Không đưa `.venv` lên Git.** Thư mục này chứa các binary, đường dẫn và gói phụ thuộc hệ điều hành, thường không thể sao chép nguyên vẹn sang máy khác. Phiên bản phần mềm phải được mô tả bằng metadata hoặc lockfile, sau đó dựng môi trường mới.

## 4. Chọn và cài thư viện cho học sâu

### 4.1. Xác định gói theo vai trò

Bắt đầu bằng **bộ gói nhỏ nhất** phục vụ bài thực hành. Cài mọi thư viện cùng lúc làm bộ giải phụ thuộc phức tạp hơn, tốn dung lượng và có thể phát sinh xung đột không cần thiết.

| Vai trò | Một số gói thường gặp | Lưu ý |
|---|---|---|
| Tính toán mảng, thao tác dữ liệu | `numpy`, `pandas`, `scipy` | Dùng cho tiền xử lý và thống kê |
| Huấn luyện mạng nơ-ron | `torch` hoặc `tensorflow` | Chọn theo mục tiêu bài học và thiết bị |
| Đánh giá, baseline truyền thống | `scikit-learn` | Hữu ích để so sánh mô hình học sâu và thuật toán truyền thống |
| Trực quan hóa | `matplotlib` | Vẽ loss, metric, ma trận nhầm lẫn |
| Ảnh | `Pillow`, `torchvision` | Kiểm tra tương thích giữa `torchvision` và `torch` |
| Âm thanh | `torchaudio`, gói đọc tín hiệu phù hợp | Kiểm tra codec và backend hệ điều hành |
| Văn bản | `transformers`, `tokenizers`, `datasets` | Mô hình có thể cần tải trọng số hoặc tokenizer riêng |
| Chuỗi thời gian | `pandas`, `statsmodels` và framework đã chọn | Baseline thống kê cũng cần được đánh giá |
| Đồ thị | `torch-geometric` và phần mở rộng tương thích nếu cần | Cần kiểm tra wheel với framework/backend cụ thể |
| Theo dõi thí nghiệm | `tensorboard` hoặc công cụ tracking của nhóm | Kết quả phải gắn với mã, dữ liệu và cấu hình |
| Notebook | `jupyterlab`, `ipykernel` | Kernel phải trỏ đúng môi trường dự án |

Bảng là gợi ý về phạm vi, **không phải danh sách bắt buộc cài toàn bộ**. Một bài phân loại bảng nhỏ có thể chỉ cần NumPy, scikit-learn và matplotlib; bài fine-tune mô hình ngôn ngữ có các yêu cầu khác về tokenizer, bộ nhớ và backend.

### 4.2. Ví dụ cài bộ công cụ tối thiểu

Nếu đang ở môi trường đã kích hoạt, một ví dụ cho giai đoạn nghiên cứu trên CPU là:

~~~bash
python -m pip install numpy pandas matplotlib scikit-learn
python -m pip install torch
python -m pip check
~~~

Cài `torch` bằng lệnh đơn giản có thể lấy biến thể khác nhau tùy nền tảng và nguồn gói. Khi cần một backend GPU cụ thể, **dùng lệnh cài do hướng dẫn chính thức của phiên bản framework cung cấp**, không tự suy diễn từ tên GPU. Các nguồn nên đối chiếu:

- PyTorch: https://pytorch.org/get-started/locally/
- TensorFlow: https://www.tensorflow.org/install/pip
- Python Packaging User Guide: https://packaging.python.org/

Trên Windows hoặc Linux khi chưa kích hoạt môi trường, thay `python` bằng đường dẫn Python trong `.venv` như mục 3. Các lệnh trên là quy trình khởi tạo; bản triển khai nhóm phải khóa phiên bản theo mục 6.

**Lưu ý tương thích:** `torch`, `torchvision`, `torchaudio`, CUDA/ROCm và phiên bản Python cần là một tổ hợp được hỗ trợ. Đổi một gói trong nhóm này có thể đòi hỏi đổi gói khác; không nên nâng từng gói ngẫu nhiên rồi dùng ngay kết quả so sánh thực nghiệm.

### 4.3. Kiểm tra framework thật sự dùng thiết bị nào

Đoạn mã sau chạy được khi đã cài PyTorch, không yêu cầu có GPU:

~~~python
import sys
import torch

print("Python executable:", sys.executable)
print("PyTorch:", torch.__version__)
print("CUDA runtime in build:", torch.version.cuda)
print("ROCm/HIP in build:", torch.version.hip)
print("CUDA-style device available:", torch.cuda.is_available())

mps_available = (
    hasattr(torch.backends, "mps")
    and torch.backends.mps.is_available()
)
print("MPS available:", mps_available)

if torch.cuda.is_available():
    device = torch.device("cuda")
elif mps_available:
    device = torch.device("mps")
else:
    device = torch.device("cpu")

x = torch.randn(4, 3, device=device)
y = x @ x.T

print("Selected device:", device)
print("Tensor device:", y.device)
print("Result shape:", tuple(y.shape))
~~~

Trong PyTorch, API `torch.cuda` cũng được sử dụng ở một số bản dựng hỗ trợ ROCm/HIP; để nhận diện backend thực tế, hãy xem thêm `torch.version.hip` và thông tin build. `torch.cuda.is_available() == False` chưa đủ kết luận GPU hỏng: có thể đang dùng bản CPU, thiếu driver, thiết bị không được hỗ trợ hoặc môi trường khác đang chạy mã.

Nếu mục tiêu là đối chiếu kiến trúc trên CPU, âm tính với CUDA/MPS là bình thường. Nếu mục tiêu là huấn luyện GPU, cần xác minh thêm rằng phép toán thực sự chạy trên thiết bị, không chỉ kiểm tra có card đồ họa.

## 5. Smoke test trước khi viết thí nghiệm lớn

Một **smoke test** là phép kiểm tra ngắn để xác nhận môi trường có thể import thư viện, tạo tensor, chạy forward, tính loss và lan truyền gradient. Nó phát hiện nhiều lỗi môi trường sớm hơn việc khởi chạy ngay một mô hình lớn.

Lưu nội dung minh họa dưới tên `smoke_test.py` trong dự án thử nghiệm của riêng bạn:

~~~python
import sys

import numpy as np
import torch
from torch import nn

torch.manual_seed(42)

model = nn.Sequential(
    nn.Linear(8, 16),
    nn.ReLU(),
    nn.Linear(16, 2),
)
inputs = torch.randn(5, 8)
targets = torch.tensor([0, 1, 0, 1, 0], dtype=torch.long)

logits = model(inputs)
loss = nn.CrossEntropyLoss()(logits, targets)
loss.backward()

assert logits.shape == (5, 2)
assert torch.isfinite(logits).all()
assert torch.isfinite(loss).item()
assert all(
    param.grad is not None and torch.isfinite(param.grad).all().item()
    for param in model.parameters()
)

print("Python:", sys.version.split()[0])
print("NumPy:", np.__version__)
print("PyTorch:", torch.__version__)
print("Device: CPU")
print("Loss:", float(loss.detach()))
print("Smoke test: PASS")
~~~

Chạy bằng trình thông dịch của môi trường, chẳng hạn sau kích hoạt:

~~~bash
python smoke_test.py
~~~

Kiểm thử này cố ý chạy trên **CPU** để không phụ thuộc GPU. Sau khi PASS, nên kiểm tra tương tự trên thiết bị GPU dự kiến bằng cách đưa **cả mô hình, input và target** sang cùng thiết bị. Một dòng `import torch` chạy được chưa chứng minh `backward()` hoặc mọi kernel của mô hình thực tế sẽ hoạt động.

Thử nghiệm trên không kiểm tra độ chính xác mô hình học được, sự tương thích của dữ liệu thật hay khả năng tái lập kết quả. Các bước đó thuộc thiết kế và đánh giá thí nghiệm.

## 6. Quản lý phụ thuộc theo cấp độ tái lập

### 6.1. Vì sao `pip install` tự do không đủ?

Giả sử hôm nay hai người cùng chạy:

~~~bash
python -m pip install numpy torch scikit-learn
~~~

Lệnh không có ràng buộc phiên bản, nên bộ giải gói có thể chọn phiên bản mới tại thời điểm cài. Khi một thư viện phát hành phiên bản mới hoặc thay đổi hỗ trợ Python, kết quả cài đặt của ngày mai có thể khác.

Có ba lớp thông tin nên được quản lý riêng:

1. **Ý định:** dự án cần gói nào, để làm gì, trong khoảng phiên bản nào.
2. **Bộ phiên bản đã giải:** chính xác mỗi gói được chọn phiên bản nào, gồm phụ thuộc bắc cầu.
3. **Nền tảng thực thi:** Python, hệ điều hành, kiến trúc, driver và biến thể build của framework.

Một lockfile có thể ghi (1) và (2) tùy công cụ, nhưng không tự giải quyết hoàn toàn (3).

### 6.2. `requirements.in` và `requirements.txt`

Một quy trình phổ biến là dùng `pip-tools`: tệp `requirements.in` mô tả phụ thuộc trực tiếp; `pip-compile` giải ra `requirements.txt` với các phiên bản đã chốt.

**Ví dụ `requirements.in` minh họa:**

~~~text
numpy
pandas
scikit-learn
matplotlib
torch
~~~

Trong dự án thực tế, nên thêm **ràng buộc tương thích đã kiểm tra** theo mẫu như `package>=MIN,<NEXT_BREAKING` hoặc cố định phiên bản khi cần. `MIN` và `NEXT_BREAKING` ở đây là ký hiệu minh họa, không phải phiên bản để sao chép nguyên văn.

Cài `pip-tools` trong môi trường đang quản lý:

~~~bash
python -m pip install pip-tools
pip-compile --output-file=requirements.txt requirements.in
~~~

Lệnh `pip-compile` sinh bộ phiên bản cụ thể gồm cả gói bắc cầu. Kiểm tra nội dung diff và thông tin môi trường trước khi commit. Để cài theo danh sách đã khóa:

~~~bash
python -m pip install -r requirements.txt
python -m pip check
~~~

Đối với môi trường cần đồng bộ chính xác hơn và đã kiểm soát nguồn gói, `pip-sync requirements.txt` (thuộc `pip-tools`) có thể đồng bộ các gói trong môi trường, bao gồm gỡ bớt gói không được khai báo. **Chỉ dùng `pip-sync` trên môi trường ảo chuyên biệt đã xác định**, vì thao tác đồng bộ có thể loại bỏ gói đang dùng cho mục đích khác.

**Giới hạn quan trọng:** kết quả khóa của `pip-tools` chịu ảnh hưởng bởi phiên bản Python, hệ điều hành, kiến trúc và nguồn index. Bộ khóa có thể cần được tạo/kiểm thử riêng cho các nền tảng hoặc biến thể GPU. Không được coi một `requirements.txt` chứa chính xác phiên bản là bảo đảm tất cả wheel tương thích mọi máy.

### 6.3. `pip freeze` dùng để làm gì?

~~~bash
python -m pip freeze > installed-packages.txt
~~~

Lệnh này xuất danh sách gói **hiện đang cài** trong môi trường và hữu ích khi lưu dấu vết thí nghiệm hoặc điều tra lỗi. Nó khác với danh sách phụ thuộc trực tiếp: bao gồm gói bắc cầu, có thể bao gồm nguồn cài đặc biệt hoặc đường dẫn cục bộ, và không ghi lại đầy đủ driver, phiên bản CUDA được hỗ trợ hay cấu hình GPU.

Do đó:

- Dùng tệp khai báo trực tiếp để nêu **dự án thật sự phụ thuộc vào gì**.
- Dùng tệp khóa để nêu **dự án đã cài được tập phiên bản nào**.
- Dùng `pip freeze` để ghi lại **trạng thái đã cài tại thời điểm thí nghiệm**.

Không nên tự sửa bằng tay các dòng phụ thuộc bắc cầu trong tệp khóa rồi giả định môi trường vẫn nhất quán; hãy thay khai báo nguồn, giải lại và chạy kiểm tra.

### 6.4. `pyproject.toml` và công cụ khác

Với dự án Python được đóng gói, `pyproject.toml` là nơi phổ biến để khai báo metadata, phiên bản Python được hỗ trợ và phụ thuộc, đồng thời cấu hình công cụ phát triển. Ví dụ mang tính minh họa:

~~~toml
[project]
name = "deep-learning-lab"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "numpy",
    "torch",
    "scikit-learn",
]

[project.optional-dependencies]
dev = ["pytest", "jupyterlab"]
~~~

Một số công cụ như `uv` hoặc Poetry sử dụng cấu hình dự án và lockfile của riêng chúng. `conda`/mamba còn có thể quản lý các gói binary và thành phần không chỉ thuộc Python, hữu ích khi dự án đòi hỏi thư viện hệ thống phức tạp. Chọn công cụ theo hạ tầng, khả năng hỗ trợ platform, yêu cầu quản lý phiên bản và quy trình nhóm.

**Không trộn bừa các nguồn quản lý.** Nếu dùng conda để quản lý các thư viện binary, hãy định nghĩa rõ thứ tự và phạm vi dùng `pip`. Nếu dùng công cụ có lockfile riêng, nên đưa đúng lockfile và lệnh đồng bộ của công cụ đó vào tài liệu, thay vì đồng thời duy trì nhiều nguồn phiên bản mâu thuẫn.

### 6.5. Gói phụ thuộc phát triển và gói chạy mô hình

Có thể chia theo vai trò:

- **Runtime/training:** framework, thư viện dữ liệu, tokenizer, công cụ xử lý ảnh/âm thanh.
- **Development:** `pytest`, formatter/linter, notebook, bộ kiểm tra kiểu.
- **Deployment:** thư viện phục vụ suy luận, triển khai API, giám sát.

Một hệ thống suy luận không nhất thiết cần Jupyter, toàn bộ công cụ tạo báo cáo hoặc thư viện huấn luyện phụ trợ. Tách phạm vi này giúp giảm môi trường triển khai và rủi ro xung đột phiên bản.

## 7. Cài lại môi trường trên máy khác

Giả sử một thành viên nhận được mã nguồn, tệp `requirements.txt` đã khóa và hướng dẫn Python/backend được kiểm thử. Quy trình khởi tạo lại nên theo thứ tự sau:

1. Xác nhận hệ điều hành, Python và backend nằm trong phạm vi tương thích đã tài liệu hóa.
2. Tạo `.venv` **mới**, không sao chép thư mục môi trường của máy cũ.
3. Cài các gói từ lockfile và nguồn package/index đã được nhóm duyệt.
4. Chạy `pip check`, smoke test và thử phép toán có sử dụng thiết bị mục tiêu.
5. Ghi lại phiên bản chính xác, môi trường phần cứng và kết quả kiểm thử.

**Ví dụ Linux/macOS:**

~~~bash
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m pip check
./.venv/bin/python smoke_test.py
~~~

**Ví dụ Windows PowerShell:**

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe smoke_test.py
~~~

Trong dự án cần tái lập chặt, lệnh tạo môi trường phải chỉ định đúng bản Python được kiểm thử, thay vì dựa vào bản mặc định của `py -3` hoặc `python3`. Với các thư viện yêu cầu chỉ số gói riêng như một số biến thể PyTorch GPU, nhóm phải tài liệu hóa nguồn cài đó theo từng platform và xác minh khi đồng bộ.

### 7.1. Tránh “cài thành công nhưng chạy sai môi trường”

Ba bước kiểm tra đáng làm khi gặp `ModuleNotFoundError` dù vừa cài:

~~~bash
python -c "import sys; print(sys.executable)"
python -m pip --version
python -m pip show torch
~~~

Đường dẫn Python và vị trí thư viện phải thuộc **cùng môi trường**. Nếu lệnh đầu cho Python hệ thống còn gói đã cài trong `.venv`, cần chọn lại interpreter. Đừng chữa bằng cách cài thêm cùng gói vào mọi môi trường.

Trong IDE, kiểm tra mục **Python Interpreter**. Với VS Code hoặc Jupyter, chọn đúng interpreter/kernel cho workspace; thay đổi terminal activation không nhất thiết làm notebook đang mở đổi kernel.

### 7.2. Notebook và kernel Jupyter

Nếu dự án dùng notebook, cài `ipykernel` trong môi trường ảo, rồi đăng ký một kernel rõ tên:

~~~bash
python -m pip install ipykernel
python -m ipykernel install --user --name deep-learning-lab --display-name "Python (deep-learning-lab)"
~~~

Sau đó chọn kernel **Python (deep-learning-lab)** từ giao diện notebook và kiểm tra:

~~~python
import sys
print(sys.executable)
~~~

Kernel spec thường lưu một đường dẫn đến trình thông dịch. Khi xóa/tạo lại `.venv` tại vị trí khác, kernel cũ có thể không còn hợp lệ; cần cập nhật hoặc đăng ký lại kernel. Đăng ký kernel là một thao tác thay đổi cấu hình người dùng, nên chỉ thực hiện khi muốn sử dụng notebook với môi trường này.

## 8. Môi trường, dữ liệu và tái lập kết quả thí nghiệm

Đối với module `AI_DEEP_LEARNING`, người học sẽ huấn luyện và so sánh mạng nơ-ron trên nhiều dạng dữ liệu. Việc khóa thư viện có mục đích thực tế: khi CNN cho kết quả khác transformer hoặc khi hai phương pháp tối ưu cho loss khác nhau, cần loại trừ thay đổi môi trường khỏi nguyên nhân gây sai khác.

Với mỗi lần chạy có ý nghĩa so sánh, nên lưu:

| Nhóm thông tin | Ví dụ cần ghi |
|---|---|
| Mã | Commit Git của mã huấn luyện, phiên bản cấu hình mô hình |
| Dữ liệu | Nguồn, phiên bản, cách chia train/validation/test, biến đổi dữ liệu |
| Phần mềm | Python, framework, thư viện quan trọng, lockfile hoặc manifest |
| Phần cứng | CPU/GPU, bộ nhớ, driver/backend, số thiết bị sử dụng |
| Thực nghiệm | Seed, batch size, learning rate, optimizer, scheduler, số epoch |
| Đánh giá | Metric, tập đánh giá, thời gian chạy, điều kiện đo thông lượng/độ trễ |
| Đầu ra | Checkpoint, log, biểu đồ, lỗi và quyết định chọn mô hình |

Ví dụ mã ghi phiên bản phần mềm:

~~~python
import json
import platform
import sys

import numpy as np
import torch

manifest = {
    "python": sys.version.split()[0],
    "python_executable": sys.executable,
    "platform": platform.platform(),
    "numpy": np.__version__,
    "torch": torch.__version__,
    "torch_cuda_build": torch.version.cuda,
    "torch_hip_build": torch.version.hip,
    "cuda_available": torch.cuda.is_available(),
    "gpu_name": (
        torch.cuda.get_device_name(0)
        if torch.cuda.is_available()
        else None
    ),
}
print(json.dumps(manifest, ensure_ascii=False, indent=2))
~~~

Thông tin trên giúp kiểm tra provenance, nhưng chưa bao gồm dữ liệu, seed, các thư viện khác và driver ngoài Python. Nếu nhóm cần tái lập toàn bộ vòng đời, nên kết hợp manifest với lockfile, versioning dữ liệu và cơ chế tracking thí nghiệm.

### 8.1. Seed không đồng nghĩa kết quả luôn giống từng bit

Có thể cố định seed:

~~~python
import random
import numpy as np
import torch

seed = 2026
random.seed(seed)
np.random.seed(seed)
torch.manual_seed(seed)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(seed)
~~~

Tuy nhiên, một số toán tử GPU không xác định hoàn toàn, thuật toán phân phối có thứ tự cộng khác nhau và thay đổi phiên bản framework có thể làm thay đổi kết quả. Khi yêu cầu tái lập cao, cần tham khảo cơ chế thuật toán xác định của framework, kiểm tra các phép toán đang dùng, seed worker tải dữ liệu và ghi rõ giới hạn hiệu năng. Không tuyên bố thí nghiệm “đã reproducible” chỉ vì gọi `manual_seed`.

### 8.2. Thư viện và trọng số mô hình là hai loại phụ thuộc

Một gói như `transformers` cung cấp mã nguồn và API; mô hình cụ thể có thể còn yêu cầu **checkpoint, tokenizer, cấu hình và phiên bản tài nguyên đã tải**. Cài đúng thư viện nhưng tải checkpoint mới nhất ở mỗi lần chạy có thể làm thay đổi kết quả.

Tương tự, bài toán ảnh có thể lệ thuộc bộ dữ liệu và tiền xử lý, bài toán âm thanh có codec, bài toán đồ thị có sơ đồ cạnh; các yếu tố này phải được lưu phiên bản cùng thí nghiệm.

## 9. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Kiểm tra và hướng giải quyết |
|---|---|---|
| `pip install` thành công nhưng `import` lỗi | Cài sai interpreter; notebook dùng kernel khác | In `sys.executable`; chạy `python -m pip --version`, chọn lại interpreter |
| `No matching distribution found` | Python hoặc OS/CPU architecture không được wheel hỗ trợ, index thiếu gói | Kiểm tra ma trận hỗ trợ và phiên bản Python; chọn bản build hợp lệ |
| `ResolutionImpossible` hoặc xung đột phiên bản | Hai phụ thuộc yêu cầu các khoảng phiên bản không giao nhau | Xem thông báo resolver, điều chỉnh khai báo nguồn; khóa lại tập gói |
| `torch.cuda.is_available() == False` | Bản build CPU, driver/backend không hợp lệ, thiết bị không hỗ trợ | Kiểm tra phiên bản build, driver, cách cài framework và chạy phép toán thực |
| Chạy được import nhưng lỗi binary/ABI | Phụ thuộc biên dịch không tương thích phiên bản framework hoặc NumPy | Cài lại tổ hợp phiên bản được hỗ trợ, tránh trộn wheel không tương thích |
| `CUDA out of memory` | Batch/mô hình lớn, bộ nhớ GPU không đủ hoặc có tiến trình khác chiếm | Kiểm tra bộ nhớ, giảm batch size, dùng accumulation/mixed precision phù hợp |
| Notebook không thấy gói vừa cài | Kernel chưa trỏ đến `.venv` hoặc chưa khởi động lại tiến trình | Xác minh `sys.executable`, chọn kernel đúng và khởi động lại kernel |
| Hai máy cho metric lệch nhau | Dữ liệu, seed, backend, phép toán không xác định hoặc versions khác | So sánh manifest, split dữ liệu, log và thử nghiệm trên cấu hình tương đương |
| Cài gói quá chậm hoặc hết đĩa | Gói framework/wheel lớn, cache nhiều, nguồn gói chậm | Kiểm tra đĩa, mạng, phiên bản cần thiết; chỉ cài nhóm gói đang dùng |

### 9.1. Khi nào nên tạo lại `.venv`?

Nếu đã thử nhiều phiên bản hoặc trộn cách cài khiến trạng thái khó xác định, thường an toàn hơn khi tạo môi trường mới từ bộ khai báo đã kiểm thử, thay vì tiếp tục sửa thủ công hàng loạt. Trước khi xóa môi trường, xác nhận không có notebook hoặc tiến trình đang sử dụng nó và đã lưu các thông tin cần thiết. **Không xóa môi trường dùng chung hoặc file dữ liệu huấn luyện** chỉ để giải quyết xung đột gói.

### 9.2. Tránh những cách khắc phục gây rủi ro

- Không dùng `sudo pip install` vào Python hệ thống của máy làm việc khi mục tiêu chỉ là dự án; ưu tiên `.venv` hoặc môi trường do tổ chức quản lý.
- Không dùng `pip install --no-deps` như cách “vượt qua” xung đột khi chưa hiểu các yêu cầu của gói.
- Không cài từ nguồn không xác thực hoặc chạy script cài đặt tải từ internet mà chưa biết nguồn gốc.
- Không tự động nâng mọi package trước một buổi benchmark; thay đổi phiên bản phải được ghi nhận và kiểm tra lại.
- Không đưa token, khóa truy cập kho gói hoặc mật khẩu vào `requirements.txt`, notebook hay log được chia sẻ.
- Khi sử dụng kho gói riêng, cấu hình credentials qua cơ chế bảo mật phù hợp thay vì ghi trực tiếp vào URL trong tài liệu công khai.

## 10. Tình huống thực hành: dựng môi trường cho bài phân loại ảnh

Một nhóm muốn so sánh **mạng CNN nhỏ** với **mô hình thị giác tiền huấn luyện** trên cùng tập ảnh. Nhóm có máy Windows để viết mã và máy chủ Linux có GPU để chạy thí nghiệm lớn.

Hãy đề xuất quy trình chuẩn bị sao cho người A có thể xây dựng và thử pipeline trên Windows, còn người B huấn luyện trên máy chủ Linux mà vẫn kiểm tra được các điểm khác biệt môi trường.

**Hướng giải quyết gợi ý:**

1. Chốt phiên bản Python được cả hai môi trường và framework hỗ trợ.
2. Tạo `.venv` riêng trên từng máy; ghi rõ rằng không sao chép cả thư mục môi trường từ Windows sang Linux.
3. Khai báo gói trực tiếp cần thiết: framework, bộ xử lý ảnh, công cụ metric, trực quan hóa và ghi log; chọn nguồn cài backend GPU riêng cho máy chủ theo hướng dẫn tương thích.
4. Khóa và kiểm tra tập phiên bản cho nền tảng tương ứng; phân biệt phụ thuộc dùng chung và biến thể binary dành cho GPU.
5. Chạy smoke test CPU, sau đó smoke test GPU trên máy chủ; kiểm tra cả forward và backward.
6. Ghi lại phiên bản mã, dữ liệu, checkpoint khởi tạo, cấu hình train, seed, backend, driver và số liệu latency/throughput.
7. Chỉ so sánh kết quả mô hình trên cùng tiêu chí đánh giá và chia tập dữ liệu; khi phiên bản thư viện hoặc môi trường thay đổi, ghi thành một biến của thí nghiệm.

**Tự kiểm tra:** Có thể chỉ commit `.venv` để bảo đảm hai máy giống nhau không? **Không.** Binary, đường dẫn và thư viện nền tảng khác nhau. Cần tái tạo môi trường từ khai báo phụ thuộc, lockfile/manifest và bản hướng dẫn cấu hình thiết bị.

## 11. Checklist trước khi bắt đầu huấn luyện

- [ ] Xác định bản Python và hệ điều hành/kiến trúc được thư viện chính hỗ trợ.
- [ ] Môi trường ảo riêng đã được tạo; `sys.executable` trỏ đúng môi trường.
- [ ] Chỉ cài những gói cần dùng; tên package và module import được xác minh.
- [ ] Bản framework tương thích backend CPU/GPU; chạy được phép toán trên thiết bị mục tiêu.
- [ ] `python -m pip check` không báo xung đột phụ thuộc được phát hiện.
- [ ] Smoke test tạo tensor, chạy forward, tính loss và backward thành công.
- [ ] Phụ thuộc trực tiếp và bộ phiên bản được khóa có chủ đích, kèm hướng dẫn tái tạo môi trường.
- [ ] `.venv` không nằm trong Git; dữ liệu, model weights và secrets có cơ chế quản lý riêng.
- [ ] Thí nghiệm có cấu hình, seed, phiên bản dữ liệu, mã và manifest phần cứng/phần mềm.
- [ ] Việc thay đổi gói quan trọng sẽ dẫn tới chạy lại kiểm thử và ghi nhận phiên bản mới.

## Kết luận

Chuẩn bị môi trường Python cho học sâu là xây dựng **nền tảng thực thi có thể kiểm tra và tái tạo**. `venv` giúp cách ly dự án; `pip` và các công cụ khóa phiên bản quản lý phụ thuộc; smoke test xác nhận phép toán hoạt động; bản ghi môi trường giúp giải thích khác biệt khi so sánh kiến trúc, biểu diễn và phương pháp tối ưu.

Hãy bắt đầu bằng môi trường nhỏ, xác minh từng tầng từ trình thông dịch đến phép tính trên thiết bị, rồi mới mở rộng bộ thư viện và quy mô huấn luyện. Khi nền tảng này được quản lý đúng, việc đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị sẽ có tính tin cậy và khả năng kiểm chứng cao hơn.
