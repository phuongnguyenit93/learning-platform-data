# Ghi nhận cấu hình, mã nguồn, dữ liệu và phần cứng cho từng lần chạy

Một kết quả huấn luyện chỉ có giá trị khoa học khi ta biết **chính xác mô hình nào đã chạy, dùng cấu hình nào, đọc phiên bản dữ liệu nào và được thực thi trên môi trường phần cứng/phần mềm nào**. Nếu chỉ lưu một dòng “validation accuracy = 92%” mà không biết mã nguồn, seed, cách chia dữ liệu hay phiên bản thư viện, rất khó giải thích kết quả, so sánh các lần chạy hoặc tái lập thí nghiệm.

Trong học sâu, một lần huấn luyện (*run*) thường kéo dài từ vài phút đến nhiều ngày và tạo ra nhiều artifact: checkpoint, log, biểu đồ, dự đoán, cấu hình và metric. Ghi nhận nguồn gốc (*provenance*) ngay khi bắt đầu run giúp mỗi kết quả có thể truy ngược về các điều kiện đã tạo ra nó.

Bài học thuộc chương **Thiết kế thực nghiệm** của mô-đun **AI_DEEP_LEARNING**. Quy trình này hỗ trợ thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời tạo nền tảng để so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao mỗi lần chạy cần một định danh và một hồ sơ cấu hình bất biến.
2. Ghi lại siêu tham số, kiến trúc, loss, optimizer, scheduler, seed và các thiết lập ảnh hưởng đến kết quả.
3. Liên kết kết quả với commit Git, trạng thái working tree và những thay đổi mã nguồn chưa commit.
4. Ghi phiên bản dữ liệu, split, preprocessing, mapping nhãn và dấu vân tay dữ liệu.
5. Thu thập thông tin phần cứng, hệ điều hành, CUDA, framework và thư viện.
6. Thiết kế manifest cho run, log metric, checkpoint và artifact có thể kiểm chứng bằng checksum.
7. Phân biệt khả năng tái lập trong cùng môi trường với khả năng tái lập giữa các môi trường khác nhau.
8. Tránh làm lộ thông tin nhạy cảm khi lưu cấu hình, biến môi trường và đường dẫn dữ liệu.

## 2. Một lần chạy cần được nhận diện như thế nào?

### 2.1. Run là đơn vị thực nghiệm

Một **run** là một lần thực thi một cấu hình huấn luyện cụ thể trên một phiên bản dữ liệu và môi trường cụ thể. Run thường có:

- **Run ID:** mã định danh duy nhất, không tái sử dụng cho lần chạy khác.
- **Resolved config:** toàn bộ cấu hình hiệu lực sau khi hợp nhất giá trị mặc định, tệp cấu hình và tham số dòng lệnh.
- **Source revision:** commit mã nguồn và trạng thái thay đổi chưa commit.
- **Data provenance:** dataset version, split và preprocessing.
- **Environment:** Python, framework, thư viện, hệ điều hành và driver/runtime liên quan.
- **Hardware:** CPU, GPU, bộ nhớ, số thiết bị và cấu hình phân tán.
- **Execution record:** thời gian bắt đầu/kết thúc, seed, số bước, epoch, trạng thái hoàn thành.
- **Results:** metric train/validation/test, checkpoint và các artifact đầu ra.

Hai run chỉ khác learning rate vẫn cần **hai Run ID riêng**. Nếu dùng lại thư mục và ghi đè checkpoint/log, lịch sử thực nghiệm sẽ bị mất.

### 2.2. Tách ba lớp thông tin

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Ý định thí nghiệm** | Ta muốn kiểm tra điều gì? | So sánh AdamW và SGD trên cùng kiến trúc |
| **Cấu hình thực thi** | Run cụ thể đã dùng gì? | AdamW, lr=0.001, batch=64, seed=42 |
| **Kết quả quan sát** | Điều gì đã xảy ra? | Best validation F1=0.91 tại epoch 18 |

Cấu hình là **đầu vào** của run; kết quả là **đầu ra**. Không ghi đè cấu hình gốc bằng những giá trị được suy ra sau khi huấn luyện. Ví dụ, nếu learning rate scheduler thay đổi learning rate theo epoch, cần lưu cả cấu hình scheduler lẫn **learning rate thực tế theo thời gian** trong log.

### 2.3. Run ID và tên thư mục

Run ID nên duy nhất, ngắn gọn và có thể đọc được. Có thể kết hợp thời điểm bắt đầu theo UTC, tên thí nghiệm, short Git commit và seed hoặc một phần config hash.

Ví dụ:

~~~text
20261215T103000Z-resnet18-adamw-a1b2c3d-seed42
~~~

Không nên chỉ dùng timestamp đến giây nếu có khả năng chạy nhiều job đồng thời. Có thể thêm UUID ngắn để tránh trùng. **Run ID không phải nơi chứa toàn bộ cấu hình**; thông tin đầy đủ nằm trong manifest.

## 3. Ghi lại cấu hình huấn luyện hiệu lực

Một tệp cấu hình ban đầu có thể chứa các giá trị mặc định, nhưng khi chạy thực tế, một số giá trị có thể bị ghi đè bằng command line, environment hoặc code. Cần lưu **resolved config** sau khi mọi ghi đè đã được áp dụng.

### 3.1. Những nhóm cấu hình cần ghi

| Nhóm | Trường nên lưu |
|---|---|
| Định danh | run_id, experiment_name, task, owner/team nếu phù hợp |
| Mô hình | architecture, model variant, số tham số, pretrained checkpoint và revision |
| Dữ liệu | dataset ID/version, split, số mẫu, preprocessing, label mapping |
| Loss | tên hàm, reduction, class weights, ignore index, hệ số loss phụ |
| Optimizer | loại, learning rate, momentum/betas, epsilon, weight decay |
| Scheduler | loại, warm-up, milestones, gamma, tổng step hoặc epoch |
| Batch | batch size, gradient accumulation, effective batch size, drop_last |
| Huấn luyện | epoch, max_steps, early stopping, gradient clipping, EMA |
| Precision | FP32, FP16, BF16, autocast, GradScaler |
| Ngẫu nhiên | seed Python/NumPy/PyTorch, worker seed, sampler |
| Phân tán | world size, rank, backend, device mapping |
| Đánh giá | validation frequency, metric, threshold, checkpoint selection rule |
| Phiên bản | schema version, config hash |

Không phải mọi bài toán đều có mọi trường. Hãy ghi trường **có ảnh hưởng thực tế** và biểu diễn rõ trường không áp dụng thay vì điền một giá trị giả.

### 3.2. Lưu giá trị hiệu lực, không chỉ tệp cấu hình gốc

Giả sử `config.yaml` đặt:

~~~yaml
training:
  batch_size: 64
  learning_rate: 0.001
  epochs: 50
~~~

Nhưng lệnh chạy dùng `--training.learning_rate 0.0003`. Manifest cần ghi **0.0003** là giá trị hiệu lực và có thể giữ thêm thông tin nguồn ghi đè để truy vết. Nếu chỉ lưu tệp YAML gốc, người đọc sẽ không thể biết run đã dùng giá trị nào.

Nên lưu:

1. Tệp cấu hình nguyên gốc hoặc revision của nó.
2. Bản cấu hình đã resolve.
3. Các tham số dòng lệnh thực tế.
4. Một bản hash của cấu hình đã resolve để xác nhận nội dung không bị thay đổi.

Hash cấu hình giúp phát hiện khác biệt; nó **không thay thế nội dung cấu hình**.

### 3.3. Đơn vị và quy ước phải rõ ràng

Các trường như learning rate, thời gian, kích thước batch hoặc kích thước ảnh cần có đơn vị/quy ước:

- `learning_rate`: số thực, không có đơn vị vật lý; ghi giá trị thực được optimizer dùng.
- `batch_size`: số mẫu mỗi lần forward; nếu batch theo token, ghi cả `max_tokens` hoặc quy tắc tạo batch.
- `effective_batch_size`: batch vật lý nhân gradient accumulation và số rank khi dữ liệu được chia phù hợp.
- `max_steps`: số lần optimizer cập nhật; không đồng nhất với số micro-batch.
- `image_size`: thứ tự (height, width) hoặc một giá trị cạnh, cần ghi rõ.
- `sequence_length`: số token sau tokenizer/truncation, không phải số ký tự.
- `time_limit_seconds`: thời gian theo đồng hồ thực, nêu rõ có tính validation/checkpoint không.

## 4. Ghi nhận mã nguồn và Git

### 4.1. Commit là điểm neo quan trọng

Với mỗi run, nên ghi Git commit SHA đầy đủ, branch name, repository URL hoặc định danh repository nội bộ, phiên bản submodule nếu có, trạng thái working tree và danh sách file thay đổi chưa commit. Nếu có thay đổi cục bộ, lưu thêm hash của diff.

Một commit SHA xác định một trạng thái mã nguồn đã commit. Nếu working tree dirty, **commit SHA một mình không đủ** để mô tả code thực sự chạy.

### 4.2. Vì sao trạng thái dirty phải được ghi?

Giả sử commit là `a1b2c3d`, nhưng một file model đã sửa cục bộ và chưa commit. Run dùng file đã sửa đó, trong khi báo cáo chỉ ghi commit SHA. Một người khác checkout commit sẽ không thể tái tạo chính xác run.

Có ba lựa chọn tốt:

1. Commit thay đổi trước khi chạy, dùng commit SHA làm nguồn gốc.
2. Lưu patch/diff và mọi file mới chưa theo dõi như một artifact có kiểm soát.
3. Ghi rõ run dùng working tree dirty, danh sách file thay đổi và hash diff; không tuyên bố có thể tái tạo hoàn toàn nếu không lưu được nội dung thay đổi.

**Không nên âm thầm bỏ qua file untracked**: một script mới hoặc config chưa được Git theo dõi có thể quyết định kết quả. Git diff thông thường không bao gồm nội dung file untracked; cần ghi danh sách hoặc lưu chúng theo quy trình riêng.

### 4.3. Thông tin cần thiết trong manifest

~~~json
{
  "source": {
    "repository": "team/vision-models",
    "commit": "a1b2c3d4e5f6...",
    "branch": "experiment/multitask",
    "working_tree_clean": false,
    "changed_files": [
      "src/model.py",
      "configs/run.yaml"
    ],
    "tracked_diff_sha256": "..."
  }
}
~~~

Các giá trị trên là **ví dụ minh họa**. Không sao chép commit, repository hoặc hash giả vào run thực tế.

### 4.4. Mã nguồn bên ngoài và pretrained weights

Nếu dùng pretrained model hoặc thư viện tải từ Hub, hãy ghi model ID và revision/commit cụ thể, hash checkpoint đã tải nếu có thể, nguồn tải và thời điểm tải, phiên bản tokenizer hoặc vocabulary, phiên bản kiến trúc/implementation và cách xử lý nếu artifact không còn sẵn hoặc remote alias thay đổi.

Không chỉ ghi `latest`, `main` hoặc một tên model chung nếu phiên bản thực tế có thể thay đổi.

## 5. Ghi nhận dữ liệu và quá trình tiền xử lý

Kết quả học sâu phụ thuộc mạnh vào dữ liệu. Cùng một kiến trúc và seed nhưng thay dataset version, cách chia train/validation hoặc preprocessing có thể tạo kết quả khác đáng kể.

### 5.1. Dataset ID và version

Mỗi nguồn dữ liệu nên có định danh ổn định:

- Tên dataset và version/snapshot.
- Nguồn lưu trữ hoặc logical URI.
- Ngày tạo snapshot hoặc thời điểm export.
- Số lượng mẫu, số lớp, schema.
- Các điều kiện lọc dữ liệu.
- Quy tắc loại mẫu lỗi/trùng lặp.
- Hash của manifest danh sách mẫu hoặc metadata split.

Không cần hash lại toàn bộ dữ liệu hàng terabyte ở mỗi lần chạy nếu đã có snapshot bất biến và checksum được quản lý. Có thể dùng **dataset manifest** chứa ID mẫu, phiên bản shard và checksum từng shard; sau đó lưu hash của manifest trong run.

### 5.2. Ghi chính xác split

Cần biết run đã dùng những mẫu nào trong train, validation, test và holdout/external test nếu có.

Nên lưu `split_version`, seed chia dữ liệu, tỷ lệ split và hash của danh sách ID. Với time series, phải lưu quy tắc chia theo thời gian và cutoff; với đồ thị, ghi cách tách node/edge/subgraph; với dữ liệu người dùng, tránh lưu thông tin nhận dạng cá nhân trong manifest công khai.

**Không chỉ ghi “80/10/10”** nếu danh sách mẫu có thể thay đổi giữa các lần export. Tỷ lệ giống nhau không có nghĩa split giống nhau.

### 5.3. Preprocessing phải đủ để tái lập

| Loại dữ liệu | Thông tin preprocessing nên lưu |
|---|---|
| Ảnh | Resize/crop, interpolation, normalization mean/std, color space, augmentation, xử lý alpha |
| Âm thanh | Sample rate, channel mixing, bit depth, normalization, window/hop length, mel bins, crop/pad |
| Văn bản | Tokenizer ID/revision, vocabulary, special tokens, max length, truncation, padding, normalization |
| Chuỗi thời gian | Time zone, sampling interval, resampling, missing-value policy, window length, forecast horizon, scaler |
| Đồ thị | Node/edge feature schema, self-loop, edge direction, normalization, neighbor sampling, subgraph policy |

Với các thống kê như mean/std, vocabulary hoặc scaler, cần ghi **fit trên split nào**. Chẳng hạn, scaler chuỗi thời gian chỉ được fit trên train để tránh rò rỉ thông tin từ tương lai hoặc validation/test.

### 5.4. Dấu vân tay dữ liệu

Một cách thực tế là hash tệp manifest:

~~~python
import hashlib
from pathlib import Path

def sha256_file(path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()

print(sha256_file("dataset_manifest.json"))
~~~

Hash giống nhau cho biết **byte của manifest giống nhau**, không tự chứng minh nội dung dữ liệu đằng sau URI vẫn bất biến. Cần quy định snapshot hoặc kiểm tra checksum các shard nếu nguồn dữ liệu có thể bị thay đổi.

## 6. Ghi nhận phần cứng và môi trường phần mềm

### 6.1. Phần cứng

| Thành phần | Ví dụ trường |
|---|---|
| CPU | model name, số core logic, số socket nếu có |
| RAM | tổng dung lượng, giới hạn container nếu áp dụng |
| GPU | model, số GPU, VRAM, compute capability |
| Interconnect | PCIe/NVLink hoặc topology khi có ý nghĩa |
| Accelerator khác | TPU/NPU model và số thiết bị |
| Storage | loại ổ, dung lượng trống hoặc filesystem nếu I/O là nút nghẽn |
| Cluster | node count, world size, rank mapping |
| Container | image name và digest, runtime, resource limits |

Không phải mọi dự án đều cần ghi topology chi tiết. Nhưng khi so tốc độ huấn luyện, **loại GPU, VRAM, số thiết bị và môi trường thực thi** là thông tin thiết yếu.

### 6.2. Môi trường phần mềm

Nên lưu hệ điều hành và phiên bản kernel, Python version, PyTorch/TensorFlow/JAX version, CUDA runtime, cuDNN và driver tương ứng, phiên bản thư viện tiền xử lý/tokenizer/augmentation/metric, compiler hoặc extension tùy chỉnh và container image digest hoặc lockfile/environment file.

Một tệp `requirements.txt` chỉ ghi tên package mà không pin phiên bản thường chưa đủ. Có thể dùng lockfile như `uv.lock`, `poetry.lock`, Conda explicit spec hoặc container image digest để tăng khả năng tái lập.

### 6.3. Phân biệt CUDA runtime và driver

CUDA runtime đi cùng môi trường framework không đồng nhất với NVIDIA driver cài trên máy. Hai máy cùng báo một CUDA runtime vẫn có thể dùng driver khác nhau. Khi hiệu năng hoặc lỗi kernel phụ thuộc driver, hãy ghi cả:

- `torch.version.cuda` (runtime mà bản PyTorch được build/đóng gói hỗ trợ).
- cuDNN version nếu có.
- Driver version lấy từ công cụ hệ thống phù hợp.
- GPU model và compute capability.

Không suy ra driver version chỉ từ `torch.version.cuda`.

### 6.4. Phần cứng và phần mềm có thể thay đổi kết quả

Một số phép toán song song không xác định bit-for-bit; kernel, driver, compiler và kiến trúc GPU có thể thay đổi thứ tự phép cộng dấu phẩy động. Do đó, cùng seed và cùng commit không luôn bảo đảm cùng một chuỗi bit trên mọi thiết bị.

Mức tái lập cần được mô tả thực tế:

- **Cùng môi trường:** cố gắng chạy lại trên cùng thiết bị, framework và cấu hình.
- **Môi trường tương đương:** chạy trên phần cứng/phần mềm gần tương đương, chấp nhận sai số số học.
- **Khác môi trường:** kiểm tra kết quả có giữ xu hướng/metric trong dung sai chấp nhận được hay không.

Không tuyên bố “tái lập tuyệt đối” nếu chưa kiểm tra các phép toán, driver và thư viện liên quan.

## 7. Seed và tính xác định

### 7.1. Một seed chưa bao phủ mọi nguồn ngẫu nhiên

Trong pipeline PyTorch, nguồn ngẫu nhiên có thể đến từ Python `random`, NumPy, PyTorch CPU RNG, CUDA RNG trên từng GPU, DataLoader worker, sampler, augmentation, dropout và thư viện bên ngoài, distributed sampler cùng cách chia dữ liệu giữa rank.

Nên lưu một **base seed** và cách sinh seed con cho từng worker/rank. Nếu chỉ ghi `seed=42` nhưng không biết worker/sampler được seed thế nào, việc tái lập thứ tự dữ liệu có thể không thành công.

### 7.2. Thiết lập seed trong PyTorch

~~~python
import random
import numpy as np
import torch

def set_seed(seed: int):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

set_seed(42)
~~~

Nếu dùng DataLoader nhiều worker, nên truyền generator và hàm khởi tạo worker:

~~~python
import random
import numpy as np
import torch
from torch.utils.data import DataLoader

def seed_worker(worker_id):
    worker_seed = torch.initial_seed() % (2**32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)

generator = torch.Generator()
generator.manual_seed(42)

loader = DataLoader(
    dataset,
    batch_size=64,
    shuffle=True,
    num_workers=4,
    worker_init_fn=seed_worker,
    generator=generator,
)
~~~

Với `DistributedSampler`, cần lưu `num_replicas`, `rank`, seed và quy tắc gọi `sampler.set_epoch(epoch)`; mỗi epoch thường có thứ tự shuffle khác nhau theo thiết kế.

### 7.3. Deterministic algorithms

Có thể bật các tùy chọn kiểm soát tính xác định:

~~~python
import torch

torch.backends.cudnn.deterministic = True
torch.backends.cudnn.benchmark = False
torch.use_deterministic_algorithms(True)
~~~

Lựa chọn này có thể giảm tốc độ, tăng chi phí hoặc báo lỗi nếu một phép toán không có triển khai deterministic phù hợp. Với một số CUDA operation, biến môi trường như `CUBLAS_WORKSPACE_CONFIG` phải được đặt **trước khi khởi tạo CUDA context** theo hướng dẫn của phiên bản đang dùng.

Ngay cả khi bật các cờ deterministic, không nên mặc định rằng mọi thao tác của thư viện bên ngoài đều deterministic hoặc kết quả sẽ giống hệt giữa các phiên bản framework/phần cứng.

### 7.4. Seed là một biến thực nghiệm

Không nên chỉ chạy một seed rồi xem đó là kết quả đại diện. Với nghiên cứu so sánh, chạy nhiều seed độc lập và báo trung bình, độ lệch chuẩn hoặc khoảng tin cậy phù hợp. Đồng thời lưu seed của từng run để có thể truy lại kết quả bất thường.

## 8. Ghi log metric, checkpoint và artifact

### 8.1. Log theo step và epoch

Một bản ghi metric nên có tối thiểu:

- `run_id`.
- `timestamp_utc`.
- `epoch`, `global_step`.
- `split` (train/validation/test).
- Tên metric và giá trị.
- Learning rate hiện tại.
- Số mẫu/token đã xử lý.
- Thời gian elapsed.
- Các loss thành phần nếu mô hình đa nhiệm.

Ví dụ một dòng JSONL:

~~~json
{
  "run_id": "20261215T103000Z-model-a-seed42",
  "epoch": 4,
  "global_step": 800,
  "split": "validation",
  "metric": {
    "loss": 0.284,
    "accuracy": 0.913,
    "f1_macro": 0.907
  },
  "learning_rate": 0.0003,
  "elapsed_seconds": 512.4
}
~~~

Đây là dữ liệu giả lập để minh họa schema. Trong run thực, không ghi một metric duy nhất nếu cần phân tích trade-off; hãy lưu riêng loss và metric cho từng nhiệm vụ.

### 8.2. Checkpoint cần chứa gì?

Một checkpoint phục vụ inference có thể chỉ cần `model.state_dict()`. Nhưng để **resume huấn luyện** hoặc tái lập quá trình tối ưu, nên lưu model state, optimizer state, scheduler state, GradScaler state nếu dùng mixed precision, epoch/global step, RNG state nếu cần khôi phục luồng ngẫu nhiên, resolved config hoặc đường dẫn tới manifest/config bất biến, best metric và tiêu chí chọn checkpoint.

Lưu ý checkpoint có thể chứa optimizer state và thông tin nội bộ; bảo vệ quyền truy cập tương ứng. Khi chia sẻ checkpoint từ nguồn không tin cậy, không tải hoặc giải tuần tự tùy tiện các định dạng có khả năng thực thi đối tượng; ưu tiên định dạng an toàn và quy trình kiểm tra nguồn.

### 8.3. Hash artifact

Sau khi tạo checkpoint hoặc manifest, có thể tính SHA-256 để phát hiện file bị thay đổi hoặc hỏng khi truyền. Hash không chứng minh mô hình tốt hay checkpoint đáng tin về mặt học thuật; nó chỉ xác nhận tính toàn vẹn byte.

Nên ghi tên artifact, đường dẫn tương đối bên trong thư mục run, kích thước byte, SHA-256, vai trò như `last`, `best_validation`, `final`, `predictions`, `plot` và tiêu chí chọn nếu là checkpoint best.

### 8.4. Cấu trúc thư mục run

Một cấu trúc đơn giản:

~~~text
runs/
└── 20261215T103000Z-resnet18-adamw-seed42/
    ├── manifest.json
    ├── config.resolved.json
    ├── metrics.jsonl
    ├── console.log
    ├── checkpoints/
    │   ├── last.pt
    │   └── best_validation.pt
    ├── artifacts/
    │   ├── confusion_matrix.png
    │   └── predictions.parquet
    └── checksums.sha256
~~~

Không bắt buộc mọi run đều có đủ các tệp. Quan trọng là cấu trúc ổn định, đường dẫn tương đối rõ ràng và không ghi đè kết quả cũ.

## 9. Manifest: hồ sơ mô tả một run

### 9.1. Ví dụ manifest rút gọn

~~~json
{
  "schema_version": 1,
  "run_id": "20261215T103000Z-resnet18-adamw-seed42",
  "created_at_utc": "2026-12-15T10:30:00Z",
  "status": "running",
  "service": "AI_DEEP_LEARNING",
  "task": "image_classification",
  "config": {
    "model": {
      "name": "resnet18",
      "num_classes": 10
    },
    "training": {
      "seed": 42,
      "batch_size": 64,
      "epochs": 30,
      "precision": "fp32"
    },
    "optimizer": {
      "name": "AdamW",
      "learning_rate": 0.0003,
      "weight_decay": 0.01
    }
  },
  "data": {
    "dataset_id": "image-set-a",
    "version": "snapshot-2026-12",
    "split_manifest_sha256": "..."
  },
  "source": {
    "commit": "a1b2c3d4...",
    "working_tree_clean": true
  },
  "environment": {
    "python": "3.x",
    "pytorch": "2.x",
    "cuda_runtime": "..."
  },
  "hardware": {
    "cpu": "...",
    "gpu": ["..."],
    "gpu_count": 1
  },
  "results": {
    "best_epoch": null,
    "best_validation_metric": null
  },
  "artifacts": []
}
~~~

Đây là **schema minh họa**, không phải kết quả chạy thật. Các giá trị version, commit và metric cần được điền từ môi trường thực tế; không dùng chuỗi giả như `...` làm dữ liệu của run đã hoàn tất.

### 9.2. Trạng thái vòng đời run

Có thể dùng trạng thái `created` (đã tạo hồ sơ, chưa bắt đầu huấn luyện), `running` (đang thực thi), `completed` (hoàn thành đúng điều kiện), `failed` (dừng do lỗi), `interrupted` (dừng có chủ đích hoặc do hạ tầng), `cancelled` (bị hủy).

Khi job dừng, cập nhật trạng thái và ghi nguyên nhân. Không đánh dấu `completed` chỉ vì có checkpoint; cần xác định run đã thực hiện đủ số bước hoặc tiêu chí dừng dự kiến chưa.

## 10. Ví dụ PyTorch: tạo run manifest và ghi nhận môi trường

Đoạn mã sau minh họa cách tạo một thư mục run mới, lưu cấu hình đã resolve và thu thập metadata cơ bản. Nó **không thay thế** hệ thống tracking chuyên dụng, nhưng cho thấy những thông tin nên được chụp lại tại thời điểm bắt đầu.

### 10.1. Thu thập source, environment và hardware

~~~python
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import torch


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_info(repo_dir: Path) -> dict:
    def git(*args):
        result = subprocess.run(
            ["git", "-C", str(repo_dir), *args],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            return None
        return result.stdout.strip()

    commit = git("rev-parse", "HEAD")
    branch = git("branch", "--show-current")
    status = git("status", "--porcelain=v1", "--untracked-files=all")
    diff = subprocess.run(
        ["git", "-C", str(repo_dir), "diff", "HEAD", "--binary"],
        capture_output=True,
        check=False,
    )

    return {
        "commit": commit,
        "branch": branch,
        "working_tree_clean": status == "" if status is not None else None,
        "changed_files_status": status.splitlines() if status else [],
        "tracked_diff_sha256": (
            sha256_bytes(diff.stdout)
            if diff.returncode == 0 and diff.stdout
            else None
        ),
        "note": (
            "Git diff hash excludes file contents of untracked files; "
            "their paths are listed in changed_files_status."
        ),
    }


def package_version(name: str):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def hardware_info() -> dict:
    gpus = []
    if torch.cuda.is_available():
        for index in range(torch.cuda.device_count()):
            props = torch.cuda.get_device_properties(index)
            gpus.append({
                "index": index,
                "name": props.name,
                "total_memory_bytes": props.total_memory,
                "compute_capability": [
                    props.major, props.minor
                ],
            })

    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_cpu_count": os.cpu_count(),
        "gpu_count": len(gpus),
        "gpus": gpus,
        "cuda_available": torch.cuda.is_available(),
        "cuda_runtime": torch.version.cuda,
        "cudnn_version": (
            torch.backends.cudnn.version()
            if torch.backends.cudnn.is_available()
            else None
        ),
    }


def environment_info() -> dict:
    # Chỉ thu thập biến môi trường được chọn; không dump toàn bộ env.
    safe_env_names = (
        "CUDA_VISIBLE_DEVICES",
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "WORLD_SIZE",
        "RANK",
        "LOCAL_RANK",
    )
    return {
        "python": sys.version,
        "executable": sys.executable,
        "pytorch": torch.__version__,
        "numpy": package_version("numpy"),
        "torchvision": package_version("torchvision"),
        "transformers": package_version("transformers"),
        "selected_environment": {
            key: os.environ[key]
            for key in safe_env_names
            if key in os.environ
        },
        "deterministic_algorithms": (
            torch.are_deterministic_algorithms_enabled()
        ),
        "cudnn_deterministic": torch.backends.cudnn.deterministic,
        "cudnn_benchmark": torch.backends.cudnn.benchmark,
    }


def write_json_atomic(path: Path, value: dict):
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    temp_path.replace(path)


def create_run(
    runs_root: Path,
    repo_dir: Path,
    resolved_config: dict,
    data_info: dict,
):
    created = datetime.now(timezone.utc)
    config_bytes = json.dumps(
        resolved_config,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    config_hash = sha256_bytes(config_bytes)

    source_before = git_info(repo_dir)
    commit = source_before.get("commit") or "no-git"
    short_commit = commit[:8] if commit != "no-git" else "no-git"
    timestamp = created.strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{timestamp}-{short_commit}-{uuid.uuid4().hex[:8]}"

    run_dir = runs_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    (run_dir / "checkpoints").mkdir()
    (run_dir / "artifacts").mkdir()

    config_path = run_dir / "config.resolved.json"
    write_json_atomic(config_path, resolved_config)

    manifest = {
        "schema_version": 1,
        "run_id": run_id,
        "created_at_utc": created.isoformat(),
        "status": "created",
        "config_sha256": config_hash,
        "config_file": "config.resolved.json",
        "source": source_before,
        "data": data_info,
        "environment": environment_info(),
        "hardware": hardware_info(),
        "artifacts": [],
        "results": {},
    }
    write_json_atomic(run_dir / "manifest.json", manifest)
    return run_dir, manifest


# Ví dụ cấu hình đã resolve; trong dự án thật, lấy từ config hiệu lực.
resolved_config = {
    "model": {"name": "resnet18", "num_classes": 10},
    "training": {
        "seed": 42,
        "batch_size": 64,
        "epochs": 30,
        "precision": "fp32",
    },
    "optimizer": {
        "name": "AdamW",
        "learning_rate": 3e-4,
        "weight_decay": 0.01,
    },
}

data_info = {
    "dataset_id": "image-set-a",
    "dataset_version": "snapshot-2026-12",
    "split_manifest_sha256": "REPLACE_WITH_REAL_HASH",
    "preprocessing": {
        "resize": [224, 224],
        "normalization": "train_mean_std",
        "random_augmentation": ["horizontal_flip"],
    },
}

# repo_dir và runs_root cần trỏ đến đường dẫn thật trong dự án.
# run_dir, manifest = create_run(
#     Path("runs"), Path("."), resolved_config, data_info
# )
# print("Created run:", run_dir)
~~~

**Điểm cần hiểu trong ví dụ:**

- `config.resolved.json` lưu cấu hình thực thi; hash được tính trên JSON chuẩn hóa theo key order.
- `git_info` ghi commit, branch, trạng thái thay đổi và hash diff tracked. Nội dung file untracked **không nằm trong diff hash**, dù đường dẫn xuất hiện trong status; phải lưu nội dung hoặc commit chúng nếu cần tái lập.
- `hardware_info` lấy GPU, VRAM, compute capability và runtime mà PyTorch báo cáo. Nếu cần driver version, bổ sung truy vấn công cụ hệ thống và ghi kết quả rõ ràng.
- `environment_info` chỉ lấy một danh sách biến môi trường cho phép; không ghi toàn bộ environment vì có thể chứa token, password hoặc thông tin nội bộ.
- `data_info` phải dùng version và checksum **thật**. Chuỗi `REPLACE_WITH_REAL_HASH` chỉ là chỗ giữ chỗ trong ví dụ, không được để nguyên trong manifest hoàn chỉnh.

### 10.2. Ghi metric và checkpoint

Một cách tổ chức đơn giản:

~~~python
import json
import time
import torch


def append_metric(path, record):
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")
        file.flush()


def save_training_checkpoint(
    path,
    model,
    optimizer,
    scheduler,
    epoch,
    global_step,
    config,
):
    checkpoint = {
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict(),
        "scheduler": (
            scheduler.state_dict() if scheduler is not None else None
        ),
        "epoch": epoch,
        "global_step": global_step,
        "config": config,
    }
    torch.save(checkpoint, path)


# Ví dụ tích hợp bên trong vòng lặp train:
#
# started = time.perf_counter()
# metrics_path = run_dir / "metrics.jsonl"
# for epoch in range(num_epochs):
#     train_loss = train_one_epoch(...)
#     val_loss, val_metric = evaluate(...)
#     record = {
#         "run_id": manifest["run_id"],
#         "timestamp_utc": datetime.now(timezone.utc).isoformat(),
#         "epoch": epoch + 1,
#         "global_step": global_step,
#         "split": "validation",
#         "train_loss": train_loss,
#         "val_loss": val_loss,
#         "val_metric": val_metric,
#         "learning_rate": optimizer.param_groups[0]["lr"],
#         "elapsed_seconds": time.perf_counter() - started,
#     }
#     append_metric(metrics_path, record)
#
#     save_training_checkpoint(
#         run_dir / "checkpoints" / "last.pt",
#         model, optimizer, scheduler, epoch + 1,
#         global_step, resolved_config,
#     )
~~~

Đoạn trên minh họa nơi tích hợp vào vòng lặp, không phải một hàm train hoàn chỉnh vì `train_one_epoch`, `evaluate` và các biến dữ liệu phụ thuộc bài toán. Nếu cần resume chính xác, bổ sung RNG states và GradScaler state theo môi trường đang dùng.

## 11. Công cụ tracking và quy ước lưu trữ

Có thể quản lý run bằng thư mục/file nội bộ hoặc công cụ tracking. Một số lựa chọn phổ biến:

| Cách quản lý | Điểm mạnh | Điều cần lưu ý |
|---|---|---|
| JSON/YAML + thư mục run | Đơn giản, portable, dễ kiểm tra | Phải tự quản lý schema, truy vấn và đồng bộ |
| TensorBoard | Theo dõi scalar, histogram, graph và hình ảnh | Cần liên kết event log với run ID và manifest |
| MLflow | Tracking parameters, metrics, artifacts và model registry | Quản lý server, quyền truy cập và backend storage |
| Weights & Biases | Dashboard, so sánh run, artifact lineage | Cần xem chính sách dữ liệu, kết nối và quyền riêng tư |
| DVC hoặc hệ thống versioning dữ liệu | Quản lý dataset/model artifact theo version | Cần liên kết đúng revision với run |
| Hệ thống orchestration nội bộ | Tích hợp job, resource và tracking | Phải giữ schema provenance nhất quán |

Công cụ không thay thế thiết kế thực nghiệm. Dù dùng nền tảng nào, vẫn cần bảo đảm **mỗi metric, checkpoint và artifact có thể liên kết về đúng run ID**.

### 11.1. Schema và khả năng tương thích lâu dài

Manifest nên có `schema_version`. Khi đổi tên field hoặc thêm cấu trúc lồng nhau, tăng schema version và cung cấp quy tắc chuyển đổi nếu cần. Tránh để script phân tích phụ thuộc vào một cấu trúc không được ghi phiên bản.

Nên dùng tên field ổn định và rõ đơn vị, timestamp ISO 8601 theo UTC, số thực ở dạng số, đường dẫn tương đối bên trong thư mục run, trường null khi giá trị không có và danh sách artifact có role/size/checksum.

### 11.2. Run bất biến và cập nhật trạng thái

Khi run bắt đầu, cấu hình và provenance cơ bản nên được chụp lại. Trong quá trình chạy, có thể cập nhật trạng thái, metric và danh sách artifact. Sau khi hoàn thành, **không sửa lại config lịch sử** để làm nó trông giống cấu hình mong muốn; nếu cần sửa, tạo run mới hoặc ghi một annotation có thời gian/người thay đổi.

Một run bị lỗi vẫn là một record có giá trị. Lưu trạng thái `failed`, lỗi, bước dừng và artifact đã có thay vì xóa run thất bại khỏi lịch sử.

## 12. Bảo vệ thông tin nhạy cảm và dữ liệu riêng tư

Manifest là artifact có thể được chia sẻ cùng báo cáo, nên không ghi tùy tiện:

- API key, access token, password, cookie hoặc credential.
- Nội dung `.env` hoặc toàn bộ environment variables.
- Đường dẫn có chứa tên người dùng hoặc cấu trúc nội bộ nhạy cảm nếu không cần thiết.
- ID cá nhân, thông tin nhận dạng hoặc dữ liệu gốc của người tham gia.
- URL có query string chứa token.
- Dữ liệu thô hoặc ví dụ có thể nhận dạng người dùng.

Chỉ lưu **whitelist** các biến môi trường cần cho tái lập. Với dữ liệu nhạy cảm, dùng logical dataset ID, version và hash manifest; kiểm soát quyền truy cập artifact theo chính sách tổ chức. Hash không làm dữ liệu nhạy cảm trở thành dữ liệu vô danh nếu hash có thể được đối chiếu hoặc liên kết lại.

## 13. Checklist trước, trong và sau mỗi run

### Trước khi chạy

- [ ] Tạo Run ID mới, không ghi đè thư mục cũ.
- [ ] Lưu resolved config và config hash.
- [ ] Ghi commit SHA, branch, trạng thái working tree và file chưa commit.
- [ ] Ghi dataset version, split manifest, preprocessing và checksum.
- [ ] Ghi Python/framework/library, OS, CUDA/driver và hardware.
- [ ] Ghi seed, sampler, worker init và thiết lập deterministic.
- [ ] Xác định metric, split đánh giá và tiêu chí chọn checkpoint.
- [ ] Kiểm tra manifest không chứa credential hoặc dữ liệu nhạy cảm.

### Trong khi chạy

- [ ] Ghi train/validation loss và metric riêng theo step/epoch.
- [ ] Ghi learning rate thực tế, global step, số mẫu/token đã xử lý.
- [ ] Ghi elapsed time và tài nguyên khi cần so sánh hiệu năng.
- [ ] Lưu checkpoint `last` và `best` theo quy tắc rõ ràng.
- [ ] Ghi lỗi, cảnh báo, NaN/Inf, OOM và trạng thái gián đoạn.

### Sau khi chạy

- [ ] Cập nhật trạng thái `completed`, `failed` hoặc `interrupted`.
- [ ] Lưu best epoch/step và tiêu chí chọn.
- [ ] Tính checksum cho checkpoint và artifact quan trọng.
- [ ] Ghi metric cuối trên validation; test chỉ sau khi đã khóa lựa chọn.
- [ ] Xác nhận artifact có thể mở và manifest tham chiếu đúng đường dẫn.
- [ ] Ghi thời gian, số bước, seed và tổng tài nguyên thực tế.
- [ ] Không xóa run thất bại; giữ lại lý do để phân tích.

## 14. Bài tập thực hành

### Bài 1. Tìm thiếu sót trong hồ sơ run

Một báo cáo chỉ ghi:

~~~text
Model: ResNet
Accuracy: 92%
Epochs: 30
Optimizer: AdamW
~~~

Hãy liệt kê ít nhất 10 thông tin còn thiếu để người khác có thể tái lập và giải thích kết quả.

### Bài 2. Dirty working tree

Một run ghi commit `abc1234`, nhưng working tree có hai file đã sửa và một file config mới chưa được Git theo dõi. Vì sao commit SHA chưa đủ? Cần lưu những thông tin gì?

### Bài 3. Phiên bản dữ liệu

Hai run cùng ghi “dataset v2”, nhưng một run dùng split seed 10 và một run dùng split seed 20. Có thể xem hai run dùng cùng dữ liệu không? Hãy xác định các trường provenance cần ghi để phân biệt.

### Bài 4. Phần cứng và phần mềm

Run A dùng GPU model X, PyTorch version 2.x, CUDA runtime 12.x; run B dùng GPU model Y, cùng PyTorch và runtime. Khi so wall-clock, cần bổ sung thông tin gì? Có thể quy mọi chênh lệch thời gian cho optimizer không?

### Bài 5. Seed và DataLoader

Một người ghi `seed=42` nhưng DataLoader dùng 8 worker và không đặt `worker_init_fn` hoặc generator. Những nguồn ngẫu nhiên nào vẫn có thể làm thứ tự dữ liệu/augmentation thay đổi? Đề xuất cách kiểm soát.

### Bài 6. Thiết kế manifest

Hãy thiết kế một manifest tối thiểu cho bài toán phân loại ảnh gồm model, dataset/split, preprocessing, optimizer, seed, hardware, software, metric và checkpoint. Chỉ rõ trường nào bất biến khi run bắt đầu và trường nào được cập nhật trong quá trình chạy.

### Gợi ý tự đối chiếu

1. Thiếu model architecture/version, commit, dirty state, dataset version, split IDs/hash, preprocessing, class mapping, batch size, learning rate, weight decay, scheduler, seed, precision, hardware, framework versions, metric definition, validation/test split, checkpoint selection và thời gian chạy.
2. Commit SHA chỉ mô tả trạng thái đã commit. Cần ghi dirty state, danh sách file tracked/untracked, hash diff và lưu patch/nội dung file mới hoặc commit chúng trước lần chạy sau.
3. Chưa thể xem là cùng split. Ghi dataset snapshot/version, split seed, danh sách ID hoặc hash manifest, số mẫu mỗi split và chính sách lọc.
4. Cần GPU model/VRAM/compute capability, driver, CPU/RAM, batch, precision, data loading, đồng bộ đo thời gian, số step và peak memory. Không thể quy chênh lệch chỉ cho optimizer nếu phần cứng khác.
5. RNG của Python/NumPy/PyTorch, worker, sampler và augmentation có thể khác. Seed các nguồn RNG, truyền generator, đặt `worker_init_fn`, ghi seed/rank và cấu hình deterministic.
6. Bất biến: config hiệu lực, source revision, data version/split, preprocessing, seed, môi trường/phần cứng lúc bắt đầu. Cập nhật: status, epoch/step, metric, thời gian, checkpoint và danh sách artifact/checksum. Cần schema version và Run ID.

## 15. Ghi nhớ

- Mỗi lần chạy cần một **Run ID duy nhất** và một manifest mô tả điều kiện thực thi.
- Lưu **resolved config**, không chỉ bản cấu hình mặc định.
- Commit SHA cần đi cùng trạng thái working tree; file chưa commit có thể làm run không tái lập.
- Dataset version phải gắn với split, preprocessing và manifest mẫu.
- Phần cứng, framework, CUDA runtime và driver có thể ảnh hưởng kết quả lẫn tốc độ.
- Seed cần bao phủ Python, NumPy, PyTorch, CUDA, DataLoader worker và sampler; deterministic không bảo đảm bit-for-bit trên mọi môi trường.
- Metric, checkpoint và artifact phải liên kết về đúng Run ID và có thể kiểm tra tính toàn vẹn.
- Chỉ lưu biến môi trường cần thiết; không đưa credential hoặc dữ liệu cá nhân vào manifest.
- Giữ lại cả run lỗi và ghi rõ trạng thái để lịch sử thực nghiệm trung thực.

Một kết quả học sâu đáng tin cậy phải trả lời được: **mã nào đã chạy, cấu hình hiệu lực là gì, dữ liệu và split nào đã được dùng, môi trường phần cứng/phần mềm ra sao, và artifact nào chứng minh kết quả?** Khi những thông tin này được ghi ngay từ đầu, việc so sánh kiến trúc, optimizer và cách học biểu diễn trở nên minh bạch, có thể kiểm tra và tái lập trong phạm vi điều kiện đã công bố.

