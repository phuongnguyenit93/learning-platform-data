# Quản lý phiên bản mã, cấu hình và môi trường chạy thực nghiệm

Trong học sâu, một kết quả như “accuracy = 91%” chỉ có ý nghĩa khoa học và kỹ thuật khi biết **kết quả đó được tạo ra từ mã nguồn nào, dữ liệu nào, cấu hình nào và môi trường nào**. Hai người có thể chạy “cùng một mô hình” nhưng nhận kết quả khác nhau vì cách chia dữ liệu, phiên bản thư viện, thứ tự mini-batch, GPU, độ chính xác số hoặc một siêu tham số bị thay đổi mà không ghi lại.

Bài học thuộc chương **Công cụ thực hành** của mô-đun **AI_DEEP_LEARNING**. Khả năng quản lý thí nghiệm giúp thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu dựa trên kết quả có thể kiểm chứng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một lần chạy mô hình cần gắn mã nguồn, dữ liệu, cấu hình, môi trường, seed và artifact.
2. Dùng Git ghi nhận một phiên bản mã có thể truy xuất, phân biệt mã đã commit với thay đổi chưa commit.
3. Tách **cấu hình thí nghiệm** khỏi mã huấn luyện, lưu cấu hình hiệu lực cho từng lần chạy và kiểm soát việc ghi đè tham số.
4. Ghi nhận và tái tạo môi trường Python/PyTorch, xử lý khác biệt CPU/GPU, CUDA và thư viện liên quan.
5. Lập quy ước tên run, cấu trúc lưu metric, checkpoint, metadata và liên kết đến phiên bản dữ liệu.
6. Thiết kế so sánh thực nghiệm công bằng, giải thích mức độ tái lập và các nguồn sai khác còn lại.

## 2. Một kết quả thí nghiệm được xác định bởi những gì?

Hãy xem một thí nghiệm như một bộ thông tin:

\[
\mathcal R
=
(\text{code},\text{data},\text{config},\text{environment},
\text{randomness},\text{compute},\text{outputs}).
\]

Trong đó:

| Thành phần | Cần ghi lại | Ví dụ |
|---|---|---|
| **Mã nguồn** | Git commit, nhánh tham khảo, tình trạng thay đổi chưa commit | `commit=7bc4...`, `dirty=false` |
| **Dữ liệu** | Tên/version, checksum, tiền xử lý, quy tắc chia train/validation/test | `dataset=v2`, `split_seed=2026` |
| **Cấu hình** | Kiến trúc, loss, optimizer, learning rate, batch size, số epoch, augment | `optimizer=AdamW`, `lr=0.0003` |
| **Môi trường** | Python, thư viện và bản build, hệ điều hành, CUDA/cuDNN nếu có | `torch` và driver GPU tương thích |
| **Ngẫu nhiên** | Seed, worker của data loader, chính sách tính xác định | `train_seed=42` |
| **Tài nguyên tính toán** | CPU/GPU, số GPU, precision, phân tán, RAM/VRAM khi cần | Một GPU, `bf16` hoặc `fp32` |
| **Đầu ra** | Run ID, metric, biểu đồ, checkpoint, log, lỗi, thời điểm | `metrics.jsonl`, `best.pt` |

Một **run** là **một lần thực thi** với bộ điều kiện cụ thể. Nhiều run có thể dùng cùng một cấu hình nhưng khác seed; chúng không nên ghi đè artifact lên nhau.

### 2.1. Ba cấp độ tái lập

- **Tái chạy quy trình:** có đủ mã, dữ liệu, cấu hình và môi trường để thực hiện lại quá trình.
- **Tái lập số học sát nhau:** giá trị metric và trọng số gần nhau trong một dung sai hợp lý, khi phần cứng và thuật toán số có thể khác.
- **Tái lập bit-for-bit:** mọi giá trị số và tệp kết quả giống hệt, yêu cầu kiểm soát rất chặt phần mềm, phần cứng và các phép toán có tính bất định.

**Cùng seed không bảo đảm cùng kết quả bit-for-bit** giữa GPU/driver/thư viện khác nhau. Trong thực hành, mục tiêu thường là tái lập được quy trình, kết quả so sánh và mức dao động theo nhiều seed; mức tái lập số học cần được nêu rõ.

## 3. Git quản lý phiên bản mã nguồn

### 3.1. Điều gì nên đưa vào Git?

Git phù hợp cho mã nguồn, script chạy, cấu hình mẫu, tài liệu, phép chia dữ liệu dạng danh sách ID nhỏ và kiểm thử. Mỗi **commit** là ảnh chụp của những tệp đã được theo dõi tại thời điểm commit, có mã nhận diện giúp truy xuất.

Một cấu trúc dự án minh họa:

```text
deep-learning-experiments/
├── src/
│   ├── train.py
│   ├── models.py
│   └── data.py
├── configs/
│   ├── baseline.yaml
│   └── larger_model.yaml
├── tests/
├── requirements.txt
├── README.md
├── .gitignore
└── runs/                 # Artifacts thí nghiệm, không commit vào Git.
```

Có thể dùng những lệnh Git cơ bản:

```bash
git status --short                 # Tệp thay đổi và tệp chưa được theo dõi.
git diff                           # Xem thay đổi chưa stage.
git diff --check                   # Kiểm tra lỗi khoảng trắng trong patch.
git add src/train.py configs/baseline.yaml
git commit -m "Add baseline training experiment"
git rev-parse HEAD                 # Hash commit hiện tại.
git status --porcelain             # Rỗng khi worktree không có thay đổi được báo.
```

Sau khi commit, lưu **hash commit đầy đủ** vào metadata của run. Tên nhánh có thể di chuyển; hash commit chỉ rõ phiên bản nội dung đã commit. Để tái chạy một run, cần có quyền truy cập commit đó và các phụ thuộc ngoài Git như dữ liệu, môi trường.

**Cảnh báo quan trọng:** `git rev-parse HEAD` chỉ chỉ ra commit mới nhất; **không mô tả các thay đổi chưa commit**. Một run có `git_dirty=true` mà không lưu được thay đổi thực tế có thể không tái tạo đúng. Quy trình nghiêm ngặt nên yêu cầu worktree sạch trước khi chạy thí nghiệm chính thức hoặc chụp bản mã thay đổi có kiểm soát.

### 3.2. Không dùng Git để chứa mọi tệp

Các đối tượng như ảnh gốc, âm thanh, checkpoint nhiều GB hoặc log liên tục có thể làm repository Git phình to. Có thể quản lý theo vai trò:

| Loại nội dung | Cách quản lý thông dụng | Điều cần bảo đảm |
|---|---|---|
| Mã, cấu hình mẫu, tài liệu | Git | Commit nhận diện được |
| Tệp dữ liệu lớn, checkpoint cần giữ lâu dài | Git LFS, DVC hoặc object storage | Phiên bản, đường dẫn/URI và checksum |
| Thống kê và artifact của run | MLflow, Weights & Biases, hệ thống quản lý run hoặc kho lưu artifact | Run ID, nguồn gốc, quyền truy cập |
| Bí mật truy cập dịch vụ | Secret manager hoặc biến môi trường an toàn | Không commit, không đưa vào log |
| Dữ liệu tạm, cache, log cục bộ | Thư mục được bỏ qua bởi Git | Không ghi đè artifact cần đối chiếu |

**Git LFS** lưu đối tượng lớn ngoài kho đối tượng Git thông thường và quản lý tệp con trỏ trong Git. **DVC** có thể liên kết phiên bản dữ liệu/pipeline với Git, nhưng phải cấu hình nơi lưu dữ liệu thực tế. Công cụ theo dõi thí nghiệm như **MLflow** hoặc **Weights & Biases** giúp tìm và so sánh run; chúng **không tự động thay thế việc phiên bản hóa dữ liệu hoặc đóng băng môi trường**.

Ví dụ `.gitignore`:

```gitignore
.venv/
__pycache__/
.pytest_cache/
runs/
checkpoints/
data/raw/
data/cache/
.env
*.pyc
```

Nếu một artifact cần được chia sẻ lâu dài, phải tải nó lên kho quản lý phù hợp và ghi đường dẫn/version. **Bị Git bỏ qua không có nghĩa tệp đã được sao lưu.**

### 3.3. Nhánh thí nghiệm và review

Có thể dùng nhánh Git cho thay đổi kiến trúc hoặc tiền xử lý, ví dụ `experiment/attention-mask`, nhưng mỗi run vẫn nên gắn **commit** cụ thể. Trước khi hợp nhất kết quả hoặc tạo báo cáo, ghi lại khác biệt giữa phiên bản baseline và phiên bản thử nghiệm: thay đổi mã, cấu hình, dữ liệu, metric và ngân sách tính toán.

## 4. Tách cấu hình khỏi mã

### 4.1. Cấu hình là một phần của định nghĩa thí nghiệm

Không nên sửa trực tiếp một dòng như `learning_rate = 0.001` trong script, chạy thử, rồi thay bằng `0.0001` mà không ghi nhận lần nào dùng giá trị nào. Thay vào đó, đưa siêu tham số vào tệp cấu hình và **lưu bản cấu hình hiệu lực của từng run**.

Ví dụ `configs/baseline.yaml`:

```yaml
experiment:
  name: baseline-mlp
  seed: 42
  device: cpu

data:
  id: synthetic-binary-v1
  seed: 2026
  n_samples: 600
  n_features: 20
  train_fraction: 0.70
  validation_fraction: 0.15

model:
  hidden_dim: 32

training:
  epochs: 25
  batch_size: 32
  learning_rate: 0.01

output:
  directory: runs
```

Ở đây `data.seed` kiểm soát cách sinh và chia bộ dữ liệu minh họa; `experiment.seed` kiểm soát khởi tạo tham số và thứ tự mini-batch. Việc tách hai seed giúp thay thuật toán mà vẫn giữ nguyên dữ liệu so sánh.

Cấu hình nên được **kiểm tra kiểu và miền giá trị** trước khi chạy:

- `learning_rate > 0`; `epochs > 0`; `batch_size > 0`.
- `0 < train_fraction < 1` và `0 < validation_fraction < 1`; tổng hai tỷ lệ phải **nhỏ hơn 1** để còn tập test.
- `device` thuộc những giá trị hệ thống hỗ trợ; nếu chọn CUDA nhưng không có GPU phù hợp, **báo lỗi rõ ràng**.
- Các trường bắt buộc như đường dẫn dữ liệu, phiên bản nhãn, mục tiêu bài toán phải tồn tại hoặc được kiểm tra theo loại dữ liệu.
- Không lặng lẽ bỏ qua khóa cấu hình gõ sai, ví dụ `learning_rtae`.

### 4.2. Cấu hình mặc định, override và cấu hình hiệu lực

Một ứng dụng có thể kết hợp nhiều lớp tham số:

```text
Giá trị mặc định trong code
         ↓
Cấu hình YAML đã phiên bản hóa
         ↓
Ghi đè từ dòng lệnh / hệ thống điều phối
         ↓
CẤU HÌNH HIỆU LỰC CỦA RUN
         ↓
Lưu snapshot trước khi huấn luyện
```

Ví dụ, nếu dòng lệnh ghi đè `training.learning_rate=0.0003`, snapshot phải chứa **0.0003**, không chỉ bản YAML ban đầu chứa `0.01`. Luôn làm rõ thứ tự ưu tiên và ghi nhận toàn bộ override. Có thể dùng `argparse`, Hydra, OmegaConf hoặc một hệ thống cấu hình khác, nhưng nguyên tắc lưu **cấu hình cuối cùng được thực thi** vẫn như nhau.

Cấu hình còn bao gồm những thay đổi ảnh hưởng đến so sánh: seed, chia dữ liệu, augment, độ dài chuỗi, tokenization, chuẩn hóa, kích thước ảnh, lớp và số tầng, scheduler, precision, gradient accumulation và tiêu chí chọn checkpoint.

### 4.3. Cấu hình môi trường khác bí mật

Thông số như `DATA_ROOT` hoặc `ARTIFACT_BUCKET` có thể lấy từ biến môi trường để chạy trên máy khác. Tuy nhiên, **API key, token, mật khẩu** không nên được ghi trong YAML commit vào Git, file log, command line hoặc metadata run. Nếu cần chụp cấu hình, phải **loại bỏ hoặc che giá trị bí mật** trước khi lưu.

## 5. Quản lý môi trường chạy

### 5.1. Môi trường Python và thư viện phụ thuộc

Hai máy cùng chạy `python train.py` chưa chắc dùng cùng phiên bản thư viện. Với Python, nên tạo môi trường ảo riêng cho dự án:

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
python -m pip freeze > requirements-resolved.txt
python --version
python -m pip --version
```

**`requirements.txt`** có thể mô tả những gói dự án cần; nếu chỉ ghi khoảng phiên bản, bộ giải phụ thuộc có thể cài các phiên bản khác nhau vào các ngày khác nhau. **`requirements-resolved.txt`** ghi lại danh sách gói đã cài trên một môi trường cụ thể nhưng không bảo đảm tệp đó cài được trên mọi hệ điều hành/kiến trúc; nó cũng không ghi đủ driver hoặc thư viện hệ thống.

Với dự án cần tái lập nghiêm ngặt, sử dụng lockfile hoặc công cụ khóa phụ thuộc phù hợp với nền tảng và hệ thống build, kiểm tra bản build thực tế được cài. Ví dụ, PyTorch bản CPU và bản có hỗ trợ CUDA có thể cần nguồn phân phối/bản build khác nhau dù tên thư viện giống nhau.

**Khuyến nghị:** ghi cả phiên bản runtime (`python --version`), phiên bản thư viện và, khi có thể, checksum của gói build hoặc container image. Việc chỉ ghi “PyTorch” hoặc “Python 3” chưa đủ.

### 5.2. CPU, GPU, CUDA và driver

Khi chạy trên GPU NVIDIA, cần phân biệt:

- **GPU và driver:** phần cứng cùng driver cài trên máy chủ.
- **CUDA runtime/thư viện đi kèm framework:** thành phần thư viện số mà bản build PyTorch sử dụng.
- **CUDA Toolkit cài thêm trên máy:** không phải lúc nào cũng là phiên bản runtime thực sự được PyTorch dùng.
- **cuDNN/thuật toán kernel:** có thể thay đổi phép tính, tốc độ và tính xác định.

Lệnh kiểm tra minh họa:

```bash
nvidia-smi
python -c "import torch; print(torch.__version__); print(torch.version.cuda); print(torch.cuda.is_available())"
```

`nvidia-smi` mô tả driver/GPU và khả năng hỗ trợ CUDA của driver; trường CUDA Version trong lệnh này **không tự động bằng** phiên bản CUDA runtime mà PyTorch đang dùng. Phải kiểm tra tính tương thích **driver — runtime — build framework** với môi trường thực tế.

Với máy có nhiều GPU, ghi lại số thiết bị, tên thiết bị, cách chọn GPU, số worker và kiểu chạy phân tán. Kết quả có thể khác vì số GPU, thứ tự xử lý, precision (`fp32`, `fp16`, `bf16`) hoặc thuật toán giảm tổng gradient.

### 5.3. Container có giúp tái lập không?

Container có thể đóng gói hệ điều hành người dùng, Python và thư viện để giảm khác biệt môi trường. Ví dụ khái niệm:

```dockerfile
FROM python:3.11-slim
WORKDIR /workspace
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY configs ./configs
CMD ["python", "src/train.py", "--config", "configs/baseline.yaml"]
```

Để tái lập tốt hơn, nên **pin image theo digest**, pin phụ thuộc (bao gồm checksum khi phù hợp), ghi image digest lúc chạy và bảo đảm dữ liệu đầu vào được phiên bản hóa. Dockerfile ở trên minh họa quy trình; bản build Python/PyTorch cần điều chỉnh theo nền tảng. Nếu sử dụng GPU container, driver của **máy chủ** và hạ tầng GPU runtime vẫn có vai trò; đóng gói container không tự biến tất cả phần cứng thành giống nhau.

## 6. Quản lý phiên bản dữ liệu và phép chia

**Mã và cấu hình giống nhau vẫn có thể cho kết quả khác nếu dữ liệu thay đổi.** Trong học sâu, “phiên bản dữ liệu” phải bao gồm các quyết định có thể thay đổi đầu vào thực sự của mô hình.

### 6.1. Tối thiểu cần ghi nhận

1. **Nguồn dữ liệu**: tên bộ dữ liệu, phiên bản phát hành, nơi lưu, thời điểm xuất dữ liệu nếu là nguồn động.
2. **Checksum**: ví dụ SHA-256 của tệp hoặc manifest để phát hiện nội dung thay đổi. Một tên tệp giống nhau không bảo đảm byte giống nhau.
3. **Schema và nhãn**: thứ tự lớp, mapping nhãn, độ phân giải/kênh ảnh, sample rate âm thanh, từ vựng/tokenizer, đơn vị đo, hướng cạnh hoặc thuộc tính đồ thị.
4. **Tiền xử lý**: chuyển đổi, lọc, chuẩn hóa, tạo đặc trưng, xử lý giá trị thiếu; ghi phiên bản mã và tham số của các bước này.
5. **Tập train/validation/test**: quy tắc chia, seed và tốt nhất là danh sách ID hoặc manifest cố định.
6. **Quyền truy cập**: quyền sử dụng dữ liệu và khả năng truy xuất lại đúng bản dữ liệu khi tái chạy.

Mã băm một tệp có thể được tính bằng:

```bash
# Linux/macOS:
sha256sum data/dataset-manifest.json

# Windows PowerShell:
# Get-FileHash -Algorithm SHA256 data\dataset-manifest.json
```

Mã băm được dùng để **kiểm tra tính đồng nhất nội dung**, không tự mô tả ý nghĩa khoa học hoặc tính hợp pháp của tập dữ liệu.

### 6.2. Tránh rò rỉ dữ liệu

Các quy tắc chia phải phù hợp với bài toán:

| Dữ liệu | Nguy cơ khi chia ngẫu nhiên theo từng bản ghi | Cách suy nghĩ về chia dữ liệu |
|---|---|---|
| Ảnh | Ảnh gần trùng lặp cùng đối tượng rơi vào train và test | Chia theo người, đối tượng, phiên chụp hoặc nhóm liên quan |
| Âm thanh | Đoạn cùng người nói/phiên ghi bị tách qua các tập | Chia theo speaker, phiên ghi hoặc thiết bị tùy mục tiêu |
| Văn bản | Văn bản sao chép/gần trùng lặp giữa các tập | Dedupe, chia theo tài liệu hoặc nguồn; xét leakage theo thời gian |
| Chuỗi thời gian | Dùng dữ liệu tương lai để dự đoán quá khứ | Chia theo thời gian, chú ý cửa sổ chồng nhau và ranh giới |
| Đồ thị | Cạnh hoặc nhãn liên quan xuất hiện ở cả train và test theo cách không được giả định | Xác định đúng giao thức transductive/inductive và phạm vi quan sát cạnh |

Các phép biến đổi **học tham số từ dữ liệu** như chuẩn hóa theo trung bình/phương sai, PCA hoặc xây vocabulary từ corpus có giám sát phải được `fit` đúng tập được cho phép; tránh tính các tham số đó từ test. Seed chỉ giúp lặp lại cách chia, **không tự đảm bảo cách chia phù hợp**.

## 7. Seed và nguồn bất định

Các nguồn ngẫu nhiên thường có trong một pipeline PyTorch:

- Khởi tạo trọng số mạng.
- Xáo trộn dữ liệu và thứ tự mini-batch.
- Augmentation ảnh/âm thanh/văn bản/chuỗi.
- Dropout, sampling trong mô hình sinh hoặc mô hình ngẫu nhiên.
- DataLoader với nhiều worker.
- Một số thuật toán GPU hoặc phép giảm tổng song song có thể không xác định giữa các lần chạy.

Ví dụ đặt seed và yêu cầu dùng thuật toán xác định khi được hỗ trợ:

```python
import random
import numpy as np
import torch

seed = 42
random.seed(seed)
np.random.seed(seed)
torch.manual_seed(seed)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(seed)

# Có thể giảm một số nguồn thay đổi của cuDNN:
torch.backends.cudnn.benchmark = False
torch.backends.cudnn.deterministic = True

# Phát hiện phép toán không có biến thể xác định (có thể ném lỗi):
torch.use_deterministic_algorithms(True)
```

**Giới hạn:** một số phép toán có thể không hỗ trợ chế độ xác định trên môi trường đang dùng; khi đó lời gọi tương ứng có thể báo lỗi. Trên một số cấu hình CUDA, tính xác định còn phụ thuộc thiết lập biến môi trường trước khi khởi chạy tiến trình. Vì vậy phải theo dõi tài liệu của phiên bản PyTorch/CUDA thực tế và ghi lại hạn chế. **Không tuyên bố bit-for-bit chỉ từ việc đặt seed.**

Khi dùng `DataLoader(num_workers>0)`, cần cấu hình trình sinh số ngẫu nhiên của loader và cách seed trong worker, đồng thời bảo đảm augmentation dùng nguồn ngẫu nhiên được kiểm soát. Trong so sánh mô hình, giữ **split giống nhau** và thực hiện nhiều seed huấn luyện để ước lượng độ dao động.

## 8. Cấu trúc artifact và metadata của một lần chạy

Mỗi lần chạy nên có **ID duy nhất** và thư mục riêng:

```text
runs/
└── 20261215T110000Z_baseline-mlp_a1b2c3d4/
    ├── config.snapshot.yaml       # Cấu hình hiệu lực.
    ├── metadata.json               # Git, dữ liệu, môi trường, seed, thiết bị.
    ├── metrics.jsonl               # Một bản ghi/epoch.
    ├── best.pt                     # Checkpoint được chọn từ validation.
    ├── result.json                 # Chỉ số cuối và quy tắc chọn mô hình.
    └── plots/                      # Biểu đồ loss, calibration, ví dụ lỗi.
```

Có thể dùng UTC và một chuỗi duy nhất để tránh trùng tên run trên nhiều máy. **Tên thư mục chỉ là nhãn; metadata mới là nguồn thông tin để tái lập.** Với mỗi lần chạy, ghi lại ít nhất:

```json
{
  "run_id": "20261215T110000Z_baseline-mlp_a1b2c3d4",
  "git_commit": "7bc4...<full hash in actual run>",
  "git_dirty": false,
  "config_path": "config.snapshot.yaml",
  "dataset_id": "synthetic-binary-v1",
  "dataset_sha256": "<sha256 of actual data or manifest>",
  "seed": 42,
  "device": "cpu",
  "precision": "float32",
  "python_version": "<actual version>",
  "torch_version": "<actual version>"
}
```

Các chuỗi `<...>` trong bảng ví dụ là **giá trị minh họa**, phải thay bằng giá trị thu được từ run thực tế. Khi dùng dịch vụ tracking, các trường trên nên được ghi đồng nhất vào run metadata của dịch vụ và/hoặc snapshot artifact.

### 8.1. Lưu checkpoint đúng mục đích

Checkpoint để **suy luận** cần trọng số mô hình, cấu hình kiến trúc và thông tin xử lý đầu vào. Checkpoint để **tiếp tục huấn luyện** thường cần thêm:

- Trạng thái optimizer và scheduler, bộ đếm epoch/step.
- Trạng thái của mixed precision scaler nếu có.
- Trạng thái bộ sinh số ngẫu nhiên và sampler (nếu muốn tiếp tục sát tiến trình cũ).
- Tiêu chí chọn checkpoint và metric validation tốt nhất.
- Phiên bản dữ liệu, mô hình, thư viện và cấu hình khi lưu.

Một tệp `best.pt` chỉ chứa `model.state_dict()` đủ để nạp trọng số cho mô hình tương ứng, nhưng **không đủ** để tiếp tục chính xác quá trình huấn luyện đang dang dở. Không nhầm mục tiêu **best checkpoint** (dùng cho đánh giá cuối) với **last checkpoint** (dùng cho resume).

Khi nạp checkpoint từ nguồn không tin cậy, tránh chế độ deserialization cho phép thực thi đối tượng tùy ý; chỉ dùng dạng dữ liệu tensor/state dict và cơ chế nạp an toàn phù hợp với phiên bản framework.

## 9. Ví dụ tự chứa: một run PyTorch có ghi cấu hình, Git, metric và checkpoint

Ví dụ sau dùng dữ liệu phân loại nhị phân **tổng hợp**, không cần tải dữ liệu mạng. Mục đích là minh họa **hệ thống quản lý một lần chạy**, không phải xây dựng mô hình mạnh nhất. Cần cài `torch`, `numpy`, `PyYAML` theo bản build thích hợp, sử dụng đúng YAML ở mục 4.1, và chạy từ thư mục gốc dự án.

Lưu mã dưới đây thành `src/train.py` trong một dự án thực hành; thư mục và tên tệp trong ví dụ là **mẫu để người học áp dụng**, không phải tệp cần tạo khi viết bài học này.

### 9.1. Chương trình huấn luyện

```python
import argparse
import copy
import hashlib
import json
import platform
import random
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from torch import nn
import yaml


def git_value(*args):
    """Trả stdout của một lệnh Git; None nếu không chạy được."""
    try:
        result = subprocess.run(
            ["git", *args], capture_output=True, text=True, check=False
        )
        return result.stdout.strip() if result.returncode == 0 else None
    except OSError:
        return None


def seed_everything(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.use_deterministic_algorithms(True)


def make_data(cfg):
    """Dữ liệu và split phụ thuộc riêng vào data.seed."""
    n = int(cfg["n_samples"])
    d = int(cfg["n_features"])
    train_frac = float(cfg["train_fraction"])
    val_frac = float(cfg["validation_fraction"])
    if n < 10 or d < 1 or not (0 < train_frac < 1):
        raise ValueError("n_samples, n_features hoặc train_fraction không hợp lệ")
    if not (0 < val_frac < 1) or train_frac + val_frac >= 1:
        raise ValueError("train_fraction + validation_fraction phải < 1")

    gen = torch.Generator(device="cpu").manual_seed(int(cfg["seed"]))
    features = torch.randn(n, d, generator=gen)
    true_w = torch.linspace(-1.0, 1.0, steps=d)
    logits = features @ true_w + 0.5 * torch.randn(n, generator=gen)
    labels = (logits > 0).long()
    order = torch.randperm(n, generator=gen)

    n_train = int(n * train_frac)
    n_val = int(n * val_frac)
    if min(n_train, n_val, n - n_train - n_val) < 1:
        raise ValueError("Mỗi tập train/validation/test phải có ít nhất 1 mẫu")

    split = {
        "train": order[:n_train],
        "val": order[n_train:n_train + n_val],
        "test": order[n_train + n_val:],
    }
    # Dữ liệu được sinh và lưu ở CPU; checksum để kiểm chứng nội dung.
    data_sha256 = hashlib.sha256(
        features.numpy().tobytes() + labels.numpy().tobytes()
    ).hexdigest()
    return features, labels, split, data_sha256


def evaluate(model, x, y, indices, device, criterion):
    model.eval()
    with torch.inference_mode():
        scores = model(x[indices].to(device))
        targets = y[indices].to(device)
        loss = criterion(scores, targets).item()
        acc = (scores.argmax(dim=1) == targets).float().mean().item()
    return {"loss": loss, "accuracy": acc}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()

    config_file = Path(args.config).resolve()
    cfg = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise ValueError("Cấu hình phải là mapping YAML")

    exp, data_cfg = cfg["experiment"], cfg["data"]
    model_cfg, train_cfg = cfg["model"], cfg["training"]
    if int(train_cfg["epochs"]) <= 0 or int(train_cfg["batch_size"]) <= 0:
        raise ValueError("epochs và batch_size phải > 0")
    if float(train_cfg["learning_rate"]) <= 0:
        raise ValueError("learning_rate phải > 0")

    device = torch.device(exp["device"])
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("Không có GPU CUDA phù hợp với cấu hình")
    seed_everything(int(exp["seed"]))

    features, labels, split, data_sha256 = make_data(data_cfg)
    d = features.shape[1]
    model = nn.Sequential(
        nn.Linear(d, int(model_cfg["hidden_dim"])),
        nn.ReLU(),
        nn.Linear(int(model_cfg["hidden_dim"]), 2),
    ).to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=float(train_cfg["learning_rate"])
    )
    criterion = nn.CrossEntropyLoss()

    safe_name = re.sub(r"[^A-Za-z0-9_-]+", "-", str(exp["name"]))
    run_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "_" + safe_name + "_" + uuid.uuid4().hex[:8]
    )
    out_dir = Path(cfg["output"]["directory"]).resolve() / run_id
    out_dir.mkdir(parents=True, exist_ok=False)
    # Không ghi đè: một run một thư mục riêng.
    (out_dir / "config.snapshot.yaml").write_text(
        yaml.safe_dump(cfg, sort_keys=True, allow_unicode=True),
        encoding="utf-8",
    )

    status = git_value("status", "--porcelain")
    metadata = {
        "run_id": run_id,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": git_value("rev-parse", "HEAD"),
        "git_dirty": None if status is None else bool(status),
        "dataset_id": data_cfg["id"],
        "dataset_sha256": data_sha256,
        "split_indices_sha256": hashlib.sha256(
            torch.cat([split["train"], split["val"], split["test"]])
            .numpy().tobytes()
        ).hexdigest(),
        "train_seed": exp["seed"],
        "data_seed": data_cfg["seed"],
        "device": str(device),
        "gpu_name": (
            torch.cuda.get_device_name(device)
            if device.type == "cuda" else None
        ),
        "python_version": sys.version,
        "platform": platform.platform(),
        "torch_version": torch.__version__,
        "numpy_version": np.__version__,
        "torch_cuda_runtime": torch.version.cuda,
    }
    (out_dir / "metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    best_val_loss = float("inf")
    best_state = None
    best_epoch = None
    with (out_dir / "metrics.jsonl").open("w", encoding="utf-8") as log:
        for epoch in range(1, int(train_cfg["epochs"]) + 1):
            model.train()
            # Thứ tự mini-batch phụ thuộc train_seed, không đổi split.
            shuffled = split["train"][
                torch.randperm(split["train"].numel())
            ]
            total_loss = 0.0
            for ids in shuffled.split(int(train_cfg["batch_size"])):
                optimizer.zero_grad(set_to_none=True)
                scores = model(features[ids].to(device))
                targets = labels[ids].to(device)
                loss = criterion(scores, targets)
                loss.backward()
                optimizer.step()
                total_loss += loss.item() * ids.numel()

            val = evaluate(model, features, labels, split["val"], device, criterion)
            record = {
                "epoch": epoch,
                "train_loss": total_loss / shuffled.numel(),
                "validation_loss": val["loss"],
                "validation_accuracy": val["accuracy"],
            }
            log.write(json.dumps(record) + "\n")
            log.flush()
            if val["loss"] < best_val_loss:
                best_val_loss = val["loss"]
                best_epoch = epoch
                best_state = copy.deepcopy(model.state_dict())

    # Chọn checkpoint theo validation; chỉ sau đó mới báo metric test.
    model.load_state_dict(best_state)
    torch.save(
        {"model_state_dict": best_state, "config": cfg, "epoch": best_epoch},
        out_dir / "best.pt",
    )
    test = evaluate(model, features, labels, split["test"], device, criterion)
    result = {
        "selected_by": "minimum_validation_loss",
        "best_epoch": best_epoch,
        "best_validation_loss": best_val_loss,
        "test": test,
    }
    (out_dir / "result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("Run:", run_id)
    print("Test:", test)


if __name__ == "__main__":
    main()
```

Chạy từ **thư mục gốc dự án**, sau khi đã commit mã/cấu hình và thêm `runs/` vào `.gitignore`:

```bash
python src/train.py --config configs/baseline.yaml
```

Mỗi lần chạy tạo thư mục riêng chứa `config.snapshot.yaml`, `metadata.json`, `metrics.jsonl`, `best.pt` và `result.json`. Mã ví dụ dùng tập dữ liệu tổng hợp cố định qua `data.seed`; khi thay bằng dữ liệu thực, cần phiên bản dữ liệu và manifest/checksum thực sự.

**Phạm vi mã minh họa:** đây là thí nghiệm CPU nhỏ (có tùy chọn CUDA), chưa bao gồm cơ chế resume giữa chừng, tracking từ xa, lockfile, checkpoint có trạng thái optimizer hoặc xử lý phân tán. Chế độ xác định có thể gây lỗi nếu thư viện/phần cứng sử dụng phép toán không hỗ trợ. Những tính năng đó phải được thêm khi nghiên cứu cần đến.

### 9.2. Trường hợp thay cấu hình để so sánh

Giả sử cần so sánh mô hình nhỏ `hidden_dim=32` với mô hình lớn `hidden_dim=128`. Hãy tạo `configs/larger_model.yaml` bằng cách giữ nguyên toàn bộ trường khác và chỉ thay:

```yaml
experiment:
  name: larger-mlp
  seed: 42

model:
  hidden_dim: 128
```

Đây là **đoạn thay đổi**, không phải tệp YAML đầy đủ để chạy trực tiếp với script minh họa. Tệp thực tế phải chứa các khóa `data`, `training`, `output` và `experiment.device` như cấu hình mẫu.

Quy trình so sánh:

1. Chạy baseline và larger model với **cùng bộ dữ liệu/split**, cùng seed và ngân sách huấn luyện hợp lý.
2. Chọn mô hình theo **validation**; không điều chỉnh siêu tham số dựa trên test.
3. So sánh metric, số tham số, thời gian huấn luyện và bộ nhớ nếu các ràng buộc tài nguyên có ý nghĩa.
4. Lặp lại với nhiều `experiment.seed` (chẳng hạn 42, 43, 44), giữ `data.seed` cố định; báo cáo trung bình và độ phân tán thay vì công bố duy nhất run tốt nhất.
5. Lưu Git commit, cấu hình hiệu lực và artifact của **mỗi lần chạy**, tránh ghi đè tệp `best.pt` của baseline.

Nếu mục tiêu là đánh giá tác động **duy nhất của kích thước mô hình**, không nên đồng thời thay kiến trúc, quy tắc chia dữ liệu, augment và scheduler; nếu cần thay nhiều yếu tố, thiết kế bảng thí nghiệm có thể phân biệt vai trò của từng yếu tố.

## 10. Những sai lầm thường gặp

**“Có Git commit là đủ để tái lập.”** Chưa đủ: dữ liệu, cấu hình cuối, môi trường, seed và artifact cũng có thể thay đổi. Với worktree chưa commit, hash HEAD không phản ánh đầy đủ code đã chạy.

**“Cùng seed chắc chắn có cùng metric.”** Không luôn đúng. Phần cứng, phiên bản thư viện, thực thi song song và phép toán không xác định có thể làm kết quả khác. Khi cần, chạy nhiều seed và báo cáo độ phân tán.

**“Đổi tên tệp dữ liệu là đã version hóa.”** Tên `train_v2.csv` có thể giữ nguyên khi nội dung thay đổi. Cần manifest/checksum, nguồn dữ liệu và quy tắc tiền xử lý.

**“Chỉ lưu checkpoint tốt nhất là có thể resume chính xác.”** Checkpoint chỉ có trọng số thường không chứa optimizer, scheduler, RNG và vị trí sampler. Resume nghiêm ngặt cần thêm các trạng thái này.

**“Cấu hình có trong Git thì không cần lưu vào run.”** Khi có override hoặc code có giá trị mặc định khác, Git có thể chứa cấu hình *không trùng* với tham số đã chạy. Mỗi run cần snapshot cấu hình hiệu lực.

**“Docker giải quyết toàn bộ khác biệt GPU.”** Driver máy chủ, GPU, kernel và lựa chọn độ chính xác số vẫn ảnh hưởng.

**“Tập test chỉ là một validation khác.”** Dùng test liên tục để chọn mô hình là **rò rỉ thông tin đánh giá** và làm kết quả cuối lạc quan quá mức. Phải tách vai trò rõ ràng.

**“Tệp bị bỏ qua bởi .gitignore đã được lưu an toàn.”** Không. Artifact cần được đưa đến kho lưu phù hợp, có quyền truy cập và chính sách duy trì.

## 11. Bài tập thực hành

### Bài 1. Phân tích khả năng tái lập

Một báo cáo ghi “CNN đạt accuracy 95%”, kèm link đến nhánh `main` và tập ảnh mang tên `dataset_latest`. Báo cáo không ghi commit, manifest, seed, phép chia hay phiên bản framework. Hãy nêu **ít nhất sáu thông tin** còn thiếu để người khác tái lập và kiểm tra kết quả.

### Bài 2. Thiết kế thay đổi có kiểm soát

Bạn cần kiểm tra liệu tăng số tầng Transformer từ 4 lên 8 có cải thiện F1 cho phân loại văn bản hay không. Hãy nêu những biến cần giữ nguyên, cách lưu cấu hình và cách báo cáo dao động kết quả. Có nên chọn số tầng dựa trên F1 của test không?

### Bài 3. Điều tra hai run có kết quả khác nhau

Run A và B dùng cùng commit, cùng cấu hình YAML và cùng seed. Tuy nhiên A chạy trên CPU, B chạy trên GPU với mixed precision. Loss cuối chênh nhỏ và accuracy chênh 0.5 điểm phần trăm. Có thể khẳng định code sai không? Hãy thiết kế bước kiểm tra tiếp theo.

### Bài 4. Kiểm tra metadata và phục hồi

Thư mục run chỉ có `best.pt`, `result.json` và tên mô hình. Người dùng muốn tiếp tục huấn luyện từ epoch 11. Hãy chỉ ra thông tin còn thiếu, phân biệt **nạp để suy luận** với **khôi phục trạng thái học**.

### Gợi ý tự đối chiếu

1. Cần hash commit và trạng thái dirty; phiên bản/checksum dữ liệu; manifest chia train/validation/test; cấu hình hiệu lực; Python/PyTorch/CUDA/driver; seed; phần cứng/precision; quy tắc chọn checkpoint; mã tiền xử lý và metric.
2. Giữ split, dữ liệu, preprocessing/tokenizer, loss, quy tắc đánh giá và ngân sách so sánh minh bạch; thay số tầng theo cấu hình có phiên bản; lặp nhiều seed và tổng hợp F1 validation. Test dành cho đánh giá cuối.
3. Chưa đủ cơ sở kết luận code sai. So lại precision, biến thể thuật toán, môi trường, phiên bản thư viện, trạng thái determinism; chạy nhiều seed hoặc phép đối chiếu trên cùng thiết bị/precision.
4. Thiếu optimizer/scheduler state, RNG/sampler state, epoch/step, cấu hình đầy đủ, code/data version và có thể trạng thái mixed-precision scaler. Trọng số tốt nhất có thể phục vụ suy luận nếu có định nghĩa mô hình tương ứng, nhưng chưa đủ để resume đúng quá trình.

## 12. Ghi nhớ và quy trình tối thiểu

Trước khi chạy một thí nghiệm có giá trị đối chiếu, hãy bảo đảm:

- **Mã có phiên bản**: Git commit xác định và trạng thái worktree được ghi nhận.
- **Dữ liệu có định danh**: version/checksum, tiền xử lý và split cố định.
- **Cấu hình có snapshot**: tất cả siêu tham số hiệu lực, bao gồm override.
- **Môi trường được mô tả**: Python/framework/bản build, phần cứng, CUDA/driver và precision khi có.
- **Ngẫu nhiên được kiểm soát**: seed và nguồn bất định còn lại được ghi rõ.
- **Kết quả có nguồn gốc**: run ID, metric theo epoch, checkpoint, cách chọn mô hình và metric cuối trên tập test đúng vai trò.

Một hệ thống thí nghiệm tốt trả lời được câu hỏi: **“Tôi cần chạy chính xác phiên bản mã, dữ liệu và cấu hình nào để kiểm tra lại kết quả này?”**. Đó là điều kiện để so sánh mô hình học sâu cho ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị một cách có cơ sở.

