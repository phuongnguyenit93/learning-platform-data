# Tạo bộ hướng dẫn tái chạy thực nghiệm từ môi trường sạch

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Một kết quả thực nghiệm chỉ hữu ích lâu dài khi người khác có thể hiểu chính xác điều kiện tạo ra nó và chạy lại quy trình trong một môi trường độc lập.

“Chạy lại được trên máy của tác giả” chưa đủ để gọi là tái lập. Máy đó có thể chứa thư viện cài từ nhiều tháng trước, biến môi trường không được ghi lại, file dữ liệu đã thay đổi hoặc cache vô tình che giấu một bước cần thiết. Một bộ hướng dẫn tái chạy (reproduction runbook) phải bắt đầu từ môi trường sạch, nêu rõ mã nguồn, dữ liệu, phần mềm, cấu hình, lệnh thực thi, đầu ra mong đợi và cách kiểm tra kết quả.

Bài học này xây dựng runbook cho một thực nghiệm học máy từ đầu đến cuối. Ta phân biệt các mức tái lập, khóa phiên bản mã nguồn và dữ liệu, tạo môi trường có thể dựng lại, lưu seed và split, tổ chức lệnh chạy, kiểm tra checksum và metric, đồng thời ghi rõ giới hạn khi phần cứng hoặc thuật toán có tính không xác định.

Sau bài học, bạn có thể:

1. Xác định thông tin cần thiết để một người khác tái chạy thực nghiệm.
2. Phân biệt tái lập bitwise, tái lập số học trong tolerance và tái lập xu hướng thống kê.
3. Khóa commit, dataset version, split, cấu hình và dependency.
4. Tạo môi trường sạch bằng lockfile hoặc container.
5. Ghi lại seed, thuật toán lấy mẫu, thứ tự dữ liệu và các thiết lập ảnh hưởng kết quả.
6. Viết runbook theo thứ tự lệnh có thể sao chép và kiểm tra.
7. Dùng manifest và checksum để xác minh đầu vào, đầu ra.
8. Định nghĩa expected outputs, tolerance và điều kiện PASS/FAIL.
9. Chẩn đoán sai khác giữa lần chạy gốc và lần tái chạy.
10. Bàn giao một gói thực nghiệm đủ thông tin cho người độc lập kiểm chứng.

## 1. Tái chạy thực nghiệm là gì?

### 1.1. Kết quả cần gắn với điều kiện tạo ra nó

Một con số như MAE = 4,27 hoặc accuracy = 0,93 không tự mô tả thực nghiệm. Để hiểu con số đó, cần biết:

- Mã nguồn và phiên bản nào đã chạy.
- Dữ liệu nào được dùng, dữ liệu có thay đổi không.
- Cách tạo train/validation/test split.
- Feature và preprocessing nào được áp dụng.
- Mô hình, siêu tham số và seed.
- Phiên bản Python, thư viện, hệ điều hành và backend.
- Lệnh thực thi, tham số và biến môi trường.
- Metric được tính trên tập nào và theo quy ước nào.

Runbook ghi lại các điều kiện đó thành một quy trình có thể thực hiện từ đầu.

### 1.2. Ba mức tái lập

Không phải mọi thực nghiệm đều có thể cho ra từng bit giống hệt nhau trên mọi máy. Cần xác định mức cam kết:

| Mức | Ý nghĩa | Ví dụ tiêu chí |
|---|---|---|
| Bitwise reproducibility | File đầu ra hoặc trọng số giống từng bit | SHA-256 giống hệt |
| Numerical reproducibility | Kết quả số gần như giống nhau trong sai số cho phép | MAE chênh không quá tolerance |
| Statistical reproducibility | Kết luận hoặc phân phối kết quả tương đương qua nhiều lần chạy | Trung bình, độ lệch chuẩn hoặc khoảng tin cậy tương tự |

Mức nào phù hợp phụ thuộc thuật toán, phần cứng, backend số học và mục đích. Runbook phải nói rõ đang cam kết mức nào, không dùng từ “reproducible” một cách mơ hồ.

### 1.3. Reproduction khác replication

Trong thực hành, hai thuật ngữ đôi khi được dùng không thống nhất. Có thể phân biệt theo cách làm việc:

- **Reproduction:** chạy lại cùng phương pháp, dữ liệu và điều kiện đã mô tả để kiểm tra kết quả có thể được tái tạo không.
- **Replication:** thực hiện một nghiên cứu tương tự bằng dữ liệu hoặc mẫu độc lập để kiểm tra kết luận có lặp lại không.

Runbook trong bài này tập trung vào reproduction từ môi trường sạch. Một lần chạy trên dữ liệu độc lập là một thực nghiệm xác nhận khác, không nên ghi đè kết quả reproduction.

### 1.4. Môi trường sạch có nghĩa gì?

Môi trường sạch là môi trường được dựng mới theo hướng dẫn, không phụ thuộc vào trạng thái ẩn của máy tác giả:

- Không dựa vào package cài toàn cục.
- Không dựa vào file cấu hình cá nhân chưa ghi lại.
- Không dùng dữ liệu cache không rõ nguồn.
- Không cần thao tác thủ công không được mô tả.
- Không lấy credential từ file bí mật được đưa vào repository.
- Có thể dựng lại từ phiên bản mã nguồn, dependency và dữ liệu đã khóa.

Môi trường sạch có thể là virtual environment mới, container mới hoặc máy ảo mới. Điều quan trọng là các bước dựng môi trường được mô tả và kiểm chứng.

## 2. Kiến trúc của một reproduction runbook

### 2.1. Các thành phần bắt buộc

Một gói hướng dẫn tái chạy nên có:

| Thành phần | Câu hỏi được trả lời |
|---|---|
| Experiment overview | Thực nghiệm kiểm tra giả thuyết nào? |
| Source revision | Mã nguồn chính xác là phiên bản nào? |
| Data manifest | Dữ liệu lấy từ đâu, phiên bản nào, checksum gì? |
| Environment lock | Cần Python, thư viện và hệ thống nào? |
| Configuration | Model, feature, split, seed và siêu tham số nào? |
| Run commands | Cần chạy lệnh nào và theo thứ tự nào? |
| Expected outputs | File và metric nào phải xuất hiện? |
| Validation checks | Làm sao biết kết quả đạt? |
| Troubleshooting | Xử lý sai khác và lỗi thường gặp ra sao? |
| Limitations | Điều gì có thể không giống hệt giữa các máy? |

### 2.2. Cấu trúc thư mục tham khảo

Một dự án nhỏ có thể tổ chức như sau:

```text
experiment/
├── README-reproduce.md
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── configs/
│   └── baseline.yaml
├── manifests/
│   ├── data-manifest.json
│   └── expected-results.json
├── data/
│   └── README.md
├── src/
│   └── train.py
├── scripts/
│   ├── prepare_data.py
│   ├── make_splits.py
│   └── verify_run.py
└── outputs/
    └── .gitkeep
```

Đây là ví dụ bố cục, không phải yêu cầu phải dùng đúng công cụ hoặc tên file này. Dữ liệu lớn hoặc bị hạn chế quyền truy cập có thể được lưu ngoài Git; README cần chỉ rõ cách lấy đúng phiên bản dữ liệu.

### 2.3. Phân biệt input, intermediate và output

- **Input:** mã nguồn, dữ liệu, cấu hình và dependency.
- **Intermediate:** dữ liệu đã biến đổi, split indices, feature matrix, checkpoint.
- **Output:** model artifact, metric, prediction, log và báo cáo.

Mỗi file quan trọng cần biết ai tạo, từ input nào, bằng lệnh nào và phiên bản nào. Nếu một file intermediate có thể được tái tạo đáng tin cậy, có thể không cần lưu lâu dài; nhưng phải lưu quy trình tạo ra nó.

### 2.4. Run ID và manifest

Mỗi lần chạy nên có một run_id duy nhất. Manifest gắn run ID với:

- Git commit.
- Dataset version và checksum.
- Environment/lockfile digest.
- Config digest.
- Seed và split definition.
- Command line.
- Thời điểm chạy.
- Metric và artifact paths.

Không dùng tên thư mục hoặc timestamp đơn lẻ làm định danh duy nhất nếu có thể có nhiều run trong cùng thời điểm.

## 3. Khóa mã nguồn

### 3.1. Commit là điểm xuất phát

Runbook nên chỉ rõ repository và commit:

```bash
git clone https://example.org/team/ml-experiment.git
cd ml-experiment
git checkout 8f3a2c1d4e5f67890123456789abcdef01234567
git status --short
```

URL ở đây là ví dụ. Runbook thực tế phải dùng địa chỉ repository và commit đã được nhóm phê duyệt.

Lệnh git status --short nên không có thay đổi ngoài dự kiến. Nếu commit không tồn tại hoặc checkout bị sửa cục bộ, không tiếp tục và ghi rõ blocker.

### 3.2. Không dùng nhánh di động làm phiên bản thực nghiệm

Các tham chiếu như main, latest hoặc develop có thể trỏ đến commit khác vào ngày mai. Dùng commit hash hoặc tag bất biến đã được kiểm tra.

Nếu thực nghiệm dùng submodule, Git LFS hoặc dependency lấy từ repository khác, phải ghi cả revision của chúng. Chỉ khóa commit của repository chính chưa chắc đã khóa toàn bộ mã nguồn.

### 3.3. Ghi trạng thái repository

Manifest nên lưu:

- Repository URL.
- Commit hash.
- Tag nếu có.
- Submodule revisions.
- Trạng thái working tree.
- Phiên bản của script hoặc pipeline.

Không đưa secret, token hoặc file dữ liệu riêng tư vào commit chỉ để người khác tái chạy dễ hơn.

## 4. Khóa dữ liệu và xác minh đầu vào

### 4.1. Dataset version

Một đường dẫn như data/train.csv không chứng minh nội dung file bất biến. File có thể bị thay thế mà tên vẫn giữ nguyên.

Ghi lại:

- Dataset ID và version.
- Nguồn và ngày trích xuất.
- Điều kiện lọc.
- Số dòng, số cột và schema.
- Kích thước file.
- Checksum.
- Quyền và quy trình lấy dữ liệu.

Nếu dữ liệu được cung cấp qua object storage hoặc registry, lưu version ID bất biến và checksum của object.

### 4.2. SHA-256 checksum

Checksum giúp xác minh file nhận được có đúng nội dung đã công bố:

```bash
sha256sum data/train.csv
sha256sum data/test.csv
```

Trên PowerShell:

```powershell
Get-FileHash .\data\train.csv -Algorithm SHA256
Get-FileHash .\data\test.csv -Algorithm SHA256
```

Giá trị checksum mong đợi phải được cung cấp trong manifest đáng tin cậy. Tính checksum mới mà không có giá trị tham chiếu chỉ tạo ra một fingerprint, chưa chứng minh file đúng phiên bản.

### 4.3. Manifest dữ liệu

Ví dụ manifest JSON:

```json
{
  "dataset_id": "customer-risk-v3",
  "source_revision": "snapshot-2025-02-01",
  "created_at_utc": "2025-02-01T00:00:00Z",
  "files": [
    {
      "path": "data/train.csv",
      "rows": 12000,
      "columns": 24,
      "bytes": 1843200,
      "sha256": "c752c08bd7bf49e5a0520f3922e3b6b1a95b56306789ba53ae1dd3c8cb7dbd4e"
    },
    {
      "path": "data/test.csv",
      "rows": 3000,
      "columns": 24,
      "bytes": 460800,
      "sha256": "ac6a248776ec2eb29c76d8008983b9799215134324ef7d5f0907bb6476a52e84"
    }
  ]
}
```

### 4.4. Dữ liệu không thể công bố

Nếu dữ liệu bị hạn chế:

- Không đưa dữ liệu thô vào repository công khai.
- Ghi rõ owner, quyền yêu cầu và nơi lấy snapshot.
- Dùng snapshot ID hoặc query version đã được phê duyệt.
- Cung cấp schema, số lượng mẫu và checksum trong phạm vi được phép.
- Nếu không thể chia sẻ checksum, mô tả cách người có quyền xác minh version.
- Có thể cung cấp dữ liệu tổng hợp hoặc dữ liệu giả lập để kiểm tra pipeline, nhưng phải nói rõ chúng không tái tạo kết quả thực nghiệm gốc.

Không thay dữ liệu gốc bằng dữ liệu tổng hợp mà vẫn giữ nguyên tuyên bố kết quả đã được tái lập.

### 4.5. Kiểm tra schema và chất lượng trước khi chạy

Runbook cần có kiểm tra:

- Số dòng và số cột.
- Tên cột và kiểu dữ liệu.
- Miền giá trị và đơn vị.
- Missing values.
- Nhãn và phân bố lớp.
- Khóa duy nhất và duplicate.
- Thứ tự thời gian hoặc nhóm nếu có.

Nếu schema không khớp, dừng sớm. Không tự động đổi tên cột hoặc ép kiểu chỉ để script chạy qua vì có thể làm thay đổi ý nghĩa thực nghiệm.

## 5. Khóa môi trường phần mềm

### 5.1. Vì sao requirements không khóa có thể gây sai khác?

Một file chỉ ghi scikit-learn>=1.4 cho phép cài nhiều phiên bản khác nhau. Một dependency mới có thể thay đổi:

- Mặc định của estimator.
- Cách tính metric.
- Kiểu dữ liệu hoặc serialization.
- Hành vi preprocessing.
- Kết quả thuật toán.

Runbook nên dùng lockfile có phiên bản cụ thể và hash khi công cụ hỗ trợ.

### 5.2. Virtual environment

Với Python, có thể tạo môi trường riêng:

```bash
python -m venv .venv

# Linux/macOS
source .venv/bin/activate

# Windows PowerShell
# .\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
```

Không dùng package cài toàn cục. Ghi phiên bản Python cần thiết và xác minh interpreter đang được gọi:

```bash
python --version
python -c "import sys; print(sys.executable)"
```

### 5.3. Cài từ lockfile

Ví dụ với requirements đã pin:

```bash
python -m pip install --require-hashes -r requirements.lock
python -m pip check
```

--require-hashes yêu cầu các dependency được khóa bằng hash theo định dạng pip hỗ trợ. Nếu dùng uv, Poetry, Conda hoặc công cụ khác, hãy ghi phiên bản công cụ và đúng lệnh sync từ lockfile tương ứng.

Không trộn nhiều công cụ quản lý dependency trong cùng runbook nếu không giải thích rõ vai trò của từng công cụ.

### 5.4. Ghi phiên bản thư viện

Sau khi cài, ghi lại phiên bản thực tế:

```bash
python -m pip freeze > environment-observed.txt
```

Đây là snapshot môi trường quan sát được, không thay thế lockfile đã được kiểm tra. Có thể ghi thêm:

```python
import platform
import sys
import numpy
import pandas
import sklearn

print("python:", sys.version)
print("executable:", sys.executable)
print("platform:", platform.platform())
print("numpy:", numpy.__version__)
print("pandas:", pandas.__version__)
print("scikit-learn:", sklearn.__version__)
```

### 5.5. Container

Container giúp đóng gói user-space dependencies và lệnh chạy. Ví dụ Dockerfile tối giản:

```dockerfile
FROM python:3.11.9-slim

WORKDIR /app

COPY requirements.lock .
RUN python -m pip install --no-cache-dir --require-hashes -r requirements.lock

COPY src ./src
COPY configs ./configs
COPY scripts ./scripts

ENTRYPOINT ["python", "-m", "src.train"]
```

Để tái lập chặt hơn, cần pin image theo digest thay vì chỉ tag, ghi kiến trúc CPU/GPU và kiểm soát base image. Container không tự khóa kernel, driver, GPU runtime hoặc các nguồn dữ liệu bên ngoài.

### 5.6. Hệ điều hành và phần cứng

Ghi những thành phần có thể ảnh hưởng kết quả:

- OS và phiên bản.
- CPU architecture.
- GPU model, driver và CUDA/cuDNN nếu dùng.
- BLAS/OpenMP implementation.
- Số thread.
- Container image digest.
- Locale, timezone nếu ảnh hưởng parsing hoặc timestamp.

Không phải mọi bài toán đều cần khóa toàn bộ phần cứng. Nhưng nếu kết quả nhạy với backend số học hoặc GPU, runbook phải nói rõ.

## 6. Khóa cấu hình, seed và cách chia dữ liệu

### 6.1. Lưu cấu hình thành file

Không để các tham số quan trọng chỉ tồn tại trong notebook hoặc lệnh đã chạy một lần. Ví dụ:

```yaml
experiment:
  name: customer-risk-baseline
  run_id: reproduce-001

data:
  train_path: data/train.csv
  target: outcome
  id_column: sample_id

split:
  strategy: stratified
  test_size: 0.2
  random_state: 2025

model:
  type: random_forest
  n_estimators: 300
  max_depth: 12
  min_samples_leaf: 3
  random_state: 2025

evaluation:
  primary_metric: f1
  positive_label: 1
  threshold: 0.5
```

Đây là cấu hình minh họa. Runbook thực tế phải dùng đúng tên feature, target, split và tham số của thực nghiệm gốc.

### 6.2. Một seed không khóa toàn bộ ngẫu nhiên

Có thể có nhiều nguồn randomness:

- Chia train/test.
- Shuffle dữ liệu.
- Khởi tạo estimator.
- Lấy mẫu mini-batch.
- Data augmentation.
- Hyperparameter search.
- Cross-validation splitter.
- Thư viện xử lý số hoặc GPU.

Ghi seed riêng cho từng thành phần nếu API có hỗ trợ. Đừng giả định đặt một biến SEED là mọi thư viện tự động dùng nó.

### 6.3. Lưu split indices

Nếu split là một phần quan trọng của kết quả, hãy lưu index hoặc ID của từng tập:

```python
import numpy as np
from sklearn.model_selection import train_test_split

indices = np.arange(len(y))
train_idx, test_idx = train_test_split(
    indices,
    test_size=0.2,
    stratify=y,
    random_state=2025,
)

np.savez(
    "artifacts/split-indices.npz",
    train_idx=train_idx,
    test_idx=test_idx,
)
```

Trong lần tái chạy, xác minh ID và thứ tự dữ liệu trước khi áp dụng index. Nếu dữ liệu đã được sắp xếp khác, index số nguyên có thể trỏ sang mẫu khác dù seed không đổi.

Với dữ liệu nhóm hoặc thời gian, dùng splitter phù hợp như group-based hoặc time-ordered split. Lưu group IDs hoặc cutoff timestamps; không thay bằng random split chỉ để tiện minh họa.

### 6.4. Deterministic algorithms

Một số framework có chế độ deterministic. Chúng có thể:

- Làm kết quả ổn định hơn trong cùng môi trường.
- Giảm hiệu năng.
- Không hỗ trợ một số phép toán.
- Vẫn không bảo đảm bitwise equality giữa các phiên bản hoặc phần cứng.

Ghi rõ các cờ deterministic và cảnh báo. Không tuyên bố tái lập bitwise nếu chưa kiểm chứng trên đúng stack mục tiêu.

### 6.5. Random seed không thay thế repeated runs

Một lần chạy với seed cố định tái tạo một hiện thực ngẫu nhiên cụ thể. Nếu cần đánh giá độ biến động của thuật toán, phải chạy nhiều seed được định trước và báo cáo phân phối kết quả.

Không chọn seed có điểm đẹp nhất rồi chỉ báo seed đó. Seed là một phần của giao thức, không phải siêu tham số được tùy ý tối ưu sau khi xem test.

## 7. Thiết kế lệnh chạy có thể sao chép

### 7.1. Một entry point rõ ràng

Nên có một lệnh chính để người tái chạy không phải tự tìm file notebook nào cần mở:

```bash
python -m src.train \
  --config configs/baseline.yaml \
  --output-dir outputs/reproduce-001
```

Entry point nên:

- Đọc config từ một đường dẫn rõ ràng.
- Kiểm tra input trước khi fit.
- Ghi config thực tế đã dùng.
- Ghi run metadata.
- Tạo output directory nếu hợp lệ.
- Trả exit code khác 0 khi thất bại.
- Không âm thầm dùng default chưa được ghi.

### 7.2. Tách các bước có thể kiểm tra

Với pipeline nhiều bước, cung cấp lệnh riêng:

1. Verify input data.
2. Prepare features.
3. Create or load splits.
4. Train model.
5. Evaluate model.
6. Verify outputs.

Mỗi bước nên có input/output rõ. Nếu một bước tốn nhiều thời gian, người tái chạy có thể biết chính xác đang ở đâu và kiểm tra intermediate artifact.

### 7.3. Ghi lệnh chính xác

Runbook cần ghi:

- Thư mục làm việc (repository root).
- Lệnh và tham số đầy đủ.
- Thứ tự thực hiện.
- Thời gian ước tính nếu có cơ sở.
- Tài nguyên tối thiểu.
- File được tạo.
- Điều kiện dừng.

Không ghi “chạy script training” mà không nêu script, working directory và tham số.

### 7.4. Tránh phụ thuộc trạng thái ẩn

Lệnh không nên phụ thuộc:

- Current working directory tùy ý.
- File config trong home directory.
- Biến môi trường chưa liệt kê.
- Cache không version.
- Dữ liệu mới nhất tự tải về.
- Credential cá nhân.

Nếu cần biến môi trường, ghi tên biến, ý nghĩa, cách cấp an toàn và liệu nó có ảnh hưởng kết quả hay không. Không ghi giá trị secret vào runbook.

## 8. Ghi nhận đầu ra và artifact

### 8.1. Expected output

Nêu rõ file nào phải xuất hiện:

| Đầu ra | Nội dung |
|---|---|
| metrics.json | Metric trên tập đánh giá |
| predictions.csv | ID, nhãn thật, dự đoán và score |
| model.joblib | Model hoặc pipeline đã fit |
| run-manifest.json | Phiên bản input, config, environment và command |
| training.log | Log không chứa dữ liệu nhạy cảm |

Danh sách thực tế phải khớp chương trình. Không yêu cầu người tái chạy tạo file mà script không tạo.

### 8.2. Artifact phải gắn với run

Không để model artifact nằm rời rạc không rõ nguồn. Ghi:

- Run ID.
- Model class và tham số.
- Dataset/split IDs.
- Commit hash.
- Dependency lock digest.
- Metric.
- Timestamp.
- Checksum.

### 8.3. Checksum đầu ra

Sau khi tạo artifact, có thể tính SHA-256:

```bash
sha256sum outputs/reproduce-001/model.joblib
sha256sum outputs/reproduce-001/metrics.json
```

Nếu artifact có tính không xác định hoặc serialize chứa timestamp, checksum có thể khác dù dự đoán tương đương. Khi đó xác minh cấu trúc, metric và prediction tolerance; chỉ dùng checksum để khẳng định bitwise identity khi điều kiện thực sự cho phép.

### 8.4. Log không được làm lộ dữ liệu

Log nên ghi tiến độ, số lượng, version, warning và metric cần thiết. Không ghi:

- Credential hoặc access token.
- Raw record chứa thông tin cá nhân.
- Toàn bộ payload đầu vào nếu không cần.
- Secret trong command line hoặc exception.

Runbook cần nêu nơi lưu log, retention và cách chia sẻ an toàn.

## 9. Định nghĩa kết quả mong đợi và tolerance

### 9.1. Không chỉ ghi một con số

Một kết quả kỳ vọng cần kèm:

- Metric và định nghĩa.
- Tập dữ liệu đánh giá.
- Số mẫu.
- Đơn vị và chiều tốt hơn/xấu hơn.
- Giá trị tham chiếu.
- Tolerance.
- Mức tái lập được cam kết.

Ví dụ: “F1 trên test snapshot v3 phải nằm trong [0,812; 0,818]” hữu ích hơn “F1 khoảng 0,815”, nếu khoảng đó được xác định từ biến động thực tế và độ chính xác cần thiết.

### 9.2. Absolute và relative tolerance

Absolute tolerance:

\[
|m_{\text{new}}-m_{\text{ref}}|\leq\epsilon.
\]

Relative tolerance:

\[
\frac{|m_{\text{new}}-m_{\text{ref}}|}
{\max(|m_{\text{ref}}|,\delta)}
\leq r.
\]

Trong đó \(\epsilon\) là sai số tuyệt đối cho phép, r là tỷ lệ sai số tương đối và \(\delta\) tránh chia cho giá trị gần 0.

Chọn tolerance dựa trên độ chính xác số học, biến động thuật toán và ý nghĩa nghiệp vụ. Không nới tolerance sau khi thấy kết quả thất bại chỉ để đánh dấu PASS.

### 9.3. So sánh prediction theo mẫu

Metric tổng có thể giống nhau trong khi dự đoán từng mẫu khác nhiều. Khi phù hợp, so sánh:

- Prediction theo sample ID.
- Probability hoặc score.
- Sai số tuyệt đối.
- Tỷ lệ mẫu đổi quyết định tại threshold.
- Metric theo slice.

Với đầu ra số, có thể dùng allclose với absolute/relative tolerance đã định. Với phân loại, so sánh cả score và nhãn sau threshold.

### 9.4. Kiểm tra tính thống kê

Nếu thuật toán ngẫu nhiên hoặc dữ liệu nhỏ, một lần chạy không đủ để đánh giá ổn định. Có thể chạy nhiều seed được định trước, báo:

- Mean.
- Standard deviation.
- Median và quantiles.
- Confidence interval nếu phương pháp phù hợp.
- Số lần chạy hợp lệ và lần thất bại.

Không coi các lần chạy cùng dữ liệu/split là các mẫu độc lập của quần thể; mô tả rõ thiết kế khi tính khoảng tin cậy.

### 9.5. Expected output có thể là điều kiện chứ không chỉ metric

Ví dụ:

- Không có cột ngoài schema.
- Số mẫu prediction bằng số mẫu test.
- Không có sample ID trùng.
- Tất cả xác suất nằm trong [0,1].
- Model artifact load lại được trong môi trường sạch.
- Metric khớp tolerance.
- Không có warning hoặc exception chưa được giải thích.

## 10. Manifest của một lần chạy

### 10.1. Ví dụ run manifest

Manifest có thể là JSON:

```json
{
  "run_id": "reproduce-001",
  "experiment": "customer-risk-baseline",
  "source": {
    "repository": "https://example.org/team/ml-experiment.git",
    "commit": "8f3a2c1d4e5f67890123456789abcdef01234567",
    "working_tree_clean": true
  },
  "data": {
    "dataset_id": "customer-risk-v3",
    "snapshot": "snapshot-2025-02-01",
    "manifest": "manifests/data-manifest.json"
  },
  "environment": {
    "python": "3.11.9",
    "lockfile": "uv.lock",
    "container_digest": "sha256:a89d008903c95f496dcd7787f0c7b20d67ebbd0c9f0c4ad7cc05dfb8c08491e2"
  },
  "configuration": {
    "path": "configs/baseline.yaml",
    "sha256": "3d7d09d7101533200dcec5cf1576805054edc6722bc459c052cbbd5dcea80196"
  },
  "randomness": {
    "split_seed": 2025,
    "model_seed": 2025
  },
  "command": "python -m src.train --config configs/baseline.yaml --output-dir outputs/reproduce-001",
  "expected_metric": {
    "name": "f1",
    "reference": 0.815,
    "absolute_tolerance": 0.003
  }
}
```

**Ghi chú về digest minh họa:** Bốn giá trị SHA-256 trong hai manifest trên được tính từ chính xác các chuỗi ví dụ UTF-8: 'illustrative customer-risk-v3 train.csv snapshot 2025-02-01', 'illustrative customer-risk-v3 test.csv snapshot 2025-02-01', 'illustrative container image manifest customer-risk-reproducer v1' và 'illustrative baseline.yaml for customer-risk-v3'. Đây là digest minh họa, không phải hash của byte dữ liệu, cấu hình hoặc image thực; trong runbook thực tế, hãy tính SHA-256 từ đúng byte của từng file và dùng OCI image digest do registry cung cấp.

### 10.2. Manifest là bản ghi của thực tế đã chạy

Nên lưu hai loại:

- **Run specification:** những gì dự định chạy trước khi thực thi.
- **Run manifest:** những gì thực sự đã chạy, gồm phiên bản được resolve, command, timestamp, exit status và artifact.

Nếu lệnh chạy có override config, manifest phải ghi giá trị sau override, không chỉ ghi đường dẫn file config ban đầu.

## 11. Ví dụ xây dựng entry point

### 11.1. Script nhận cấu hình và output directory

Ví dụ minh họa một chương trình huấn luyện đơn giản. Tên cột và split phải thay bằng schema thực tế của experiment:

```python
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--output-dir", required=True)
    return parser.parse_args()


def main():
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    data = pd.read_csv("data/train.csv")
    target = "outcome"
    sample_id = data["sample_id"].copy()
    y = data[target]
    X = data.drop(columns=["sample_id", target])

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        stratify=y,
        random_state=2025,
    )

    model = RandomForestClassifier(
        n_estimators=300,
        max_depth=12,
        min_samples_leaf=3,
        random_state=2025,
        n_jobs=1,
    )
    model.fit(X_train, y_train)
    prediction = model.predict(X_test)
    score = f1_score(y_test, prediction, pos_label=1)

    joblib.dump(model, output_dir / "model.joblib")
    metrics = {
        "f1": float(score),
        "test_rows": int(len(y_test)),
        "sklearn_version": sklearn.__version__,
    }
    (output_dir / "metrics.json").write_text(
        json.dumps(metrics, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
```

Đoạn code là khung minh họa, chưa phải một script production hoàn chỉnh: tham số config đang được nhận nhưng chưa được parse; sample_id chưa được ghi cùng prediction; và ví dụ chia split trong script cần được thay bằng split đã khóa nếu run gốc dùng split khác. Khi phát hành runbook thực tế, phải nối config vào mọi tham số và lưu đúng test IDs/predictions để người tái chạy có thể xác minh.

### 11.2. Tạo predictions kèm sample ID

Đầu ra dự đoán nên giữ định danh giả danh của mẫu để đối chiếu:

```python
test_ids = sample_id.loc[X_test.index]

predictions = pd.DataFrame({
    "sample_id": test_ids.to_numpy(),
    "y_true": y_test.to_numpy(),
    "y_pred": prediction,
})

predictions.to_csv(
    output_dir / "predictions.csv",
    index=False,
)
```

Nếu dữ liệu đã reset index hoặc được sắp xếp lại, cách căn chỉnh ID phải dựa trên khóa ổn định chứ không dựa vào vị trí hàng.

### 11.3. Kiểm tra output

Một script kiểm tra có thể xác minh file, schema và metric:

```python
import json
from pathlib import Path
import pandas as pd

output_dir = Path("outputs/reproduce-001")
required = [
    output_dir / "model.joblib",
    output_dir / "metrics.json",
    output_dir / "predictions.csv",
]

missing = [path for path in required if not path.is_file()]
if missing:
    raise SystemExit(f"Missing outputs: {missing}")

metrics = json.loads(
    (output_dir / "metrics.json").read_text(encoding="utf-8")
)
predictions = pd.read_csv(output_dir / "predictions.csv")

assert {"sample_id", "y_true", "y_pred"} <= set(predictions.columns)
assert predictions["sample_id"].is_unique
assert len(predictions) == metrics["test_rows"]

print("Output structure: PASS")
print("F1:", metrics["f1"])
```

Để xác minh metric thực sự, cần tính lại metric từ y_true/y_pred hoặc score đã lưu và so với metrics.json. Chỉ kiểm tra file tồn tại không chứng minh nội dung đúng.

## 12. Quy trình tái chạy từ đầu

### 12.1. Trước khi bắt đầu

Người tái chạy cần:

1. Quyền truy cập repository và dataset đúng phiên bản.
2. Hệ điều hành/phần cứng phù hợp với mức tái lập đã cam kết.
3. Công cụ tạo môi trường được chỉ định.
4. Đủ dung lượng lưu trữ và bộ nhớ.
5. Không có file hoặc secret cá nhân bắt buộc nhưng chưa được mô tả.

Nếu không có quyền truy cập dữ liệu, dừng và yêu cầu owner cấp quyền theo quy trình. Không thay bằng một dataset khác rồi báo đã tái lập.

### 12.2. Dựng môi trường mới

Runbook phải ghi lệnh cụ thể theo công cụ đã chọn. Ví dụ dùng venv:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock
python -m pip check
```

Trên Windows PowerShell, kích hoạt bằng:

```powershell
.\.venv\Scripts\Activate.ps1
```

Nếu dùng container, ghi lệnh build và run cùng image digest, volume mounts và working directory. Không trộn lệnh của hai phương án mà không nói rõ người tái chạy chọn phương án nào.

### 12.3. Lấy và xác minh dữ liệu

1. Lấy snapshot theo dataset ID.
2. Đặt file vào đúng đường dẫn.
3. Tính checksum.
4. So sánh với manifest.
5. Chạy schema validation.
6. Xác minh row count, target distribution và split IDs.

Chỉ tiếp tục khi các kiểm tra bắt buộc PASS.

### 12.4. Chạy thực nghiệm

Ví dụ:

```bash
python -m src.train \
  --config configs/baseline.yaml \
  --output-dir outputs/reproduce-001
```

Ghi lại stdout/stderr, exit code, thời gian chạy và command đầy đủ. Nếu dùng nhiều bước, ghi kết quả của từng bước.

### 12.5. Kiểm tra kết quả

1. Xác minh tất cả output files.
2. Xác minh artifact có thể load trong môi trường đã dựng.
3. Xác minh số mẫu và schema predictions.
4. Tính lại metric từ prediction records.
5. So sánh với expected results theo tolerance.
6. So sánh checksum khi yêu cầu bitwise identity.
7. Ghi kết quả PASS/FAIL và mọi sai khác.

### 12.6. Lưu báo cáo reproduction

Báo cáo cần ghi:

- Người hoặc service thực hiện.
- Thời gian và môi trường.
- Commit và dataset version.
- Command.
- Exit code.
- Metric thực tế và metric tham chiếu.
- Tolerance.
- Artifact checksums.
- Cảnh báo, lỗi và sai khác.
- Kết luận mức tái lập đạt được.

## 13. Chẩn đoán khi kết quả khác

### 13.1. Kiểm tra theo thứ tự

Khi metric không khớp, kiểm tra:

1. Dataset version và checksum.
2. Git commit và working tree.
3. Config đã resolved và command line.
4. Split IDs, thứ tự hàng và preprocessing.
5. Dependency lock và phiên bản thực tế.
6. Seed của mọi nguồn randomness.
7. CPU/GPU, driver, BLAS và số thread.
8. Metric, positive label, threshold và averaging.
9. Artifact cũ/cache có bị dùng nhầm không.

Không thay đổi nhiều yếu tố cùng lúc. Tìm khác biệt nhỏ nhất có thể giải thích kết quả.

### 13.2. Sai khác do dữ liệu

Dấu hiệu:

- Checksum không khớp.
- Row count hoặc schema khác.
- Nhãn hoặc phân bố lớp thay đổi.
- Timestamp/cutoff khác.
- Split IDs không còn trùng.

Hướng xử lý: lấy lại đúng snapshot, xác minh query version và kiểm tra thứ tự mẫu. Không sửa dữ liệu tại chỗ mà không tạo version mới.

### 13.3. Sai khác do môi trường

Dấu hiệu:

- Package version khác.
- Model serialization không tương thích.
- Khác CPU/GPU backend.
- Kết quả thay đổi khi chạy song song.
- Locale hoặc timezone ảnh hưởng parsing.

Hướng xử lý: dựng lại từ lockfile/container digest, ghi phần cứng và thử cấu hình deterministic nếu hỗ trợ.

### 13.4. Sai khác do randomness

Dấu hiệu:

- Cùng code nhưng kết quả thay đổi giữa các lần chạy.
- Một số estimator hoặc augmentation có randomness chưa được khóa.
- Backend GPU có phép toán không deterministic.

Hướng xử lý: tìm tất cả random state, lưu split, khóa sampler và xem xét nhiều lần chạy. Nếu bitwise reproducibility không khả thi, định nghĩa numerical hoặc statistical tolerance phù hợp.

### 13.5. Sai khác do đánh giá

Dấu hiệu:

- Metric khác dù prediction gần giống.
- Positive label hoặc averaging khác.
- Threshold khác.
- Test set có số mẫu khác.
- Inverse transform target không nhất quán.

Hướng xử lý: lưu prediction theo sample ID, tính metric lại bằng một implementation đã khóa và ghi rõ quy ước.

### 13.6. Khi nào phải báo FAIL?

Báo FAIL nếu:

- Không xác minh được dữ liệu hoặc commit đúng.
- Có bước bắt buộc không thể thực hiện.
- Output thiếu hoặc sai schema.
- Metric vượt tolerance đã định.
- Có lỗi chưa giải thích ảnh hưởng kết quả.
- Môi trường không đáp ứng mức tái lập đã cam kết.

Có thể báo PARTIAL nếu một số bước đạt nhưng phần cứng hoặc dữ liệu bị giới hạn, với điều kiện nói rõ phần nào đã kiểm chứng và phần nào chưa.

## 14. An toàn và quản lý secret trong runbook

### 14.1. Không đưa secret vào tài liệu

Không ghi password, token, private key, connection string hoặc credential thật trong:

- README/runbook.
- YAML/JSON config.
- Command line được lưu vào log.
- Notebook output.
- Manifest hoặc artifact metadata.

Chỉ ghi tên biến môi trường và cách lấy secret từ secret manager được phê duyệt. Không dùng file .env thật trong repository.

### 14.2. Phân biệt tham số tái lập và secret

Seed, threshold, model parameters và dataset version thường cần ghi rõ. Credential không cần được công bố; người tái chạy phải được cấp quyền qua quy trình riêng.

Nếu secret ảnh hưởng kết quả (ví dụ quyền truy vấn một snapshot), ghi identity/purpose và version của resource, không ghi secret.

### 14.3. Không tải dữ liệu tùy tiện

Script tải dữ liệu phải:

- Dùng nguồn đã được chỉ định.
- Xác minh TLS và checksum/version.
- Không chạy mã tùy ý lấy từ nguồn không tin cậy.
- Không ghi credential trong URL hoặc log.
- Tuân thủ quyền truy cập và retention.

## 15. Checklist bàn giao runbook

### 15.1. Trước khi phát hành

- [ ] Có mục tiêu và mô tả thực nghiệm.
- [ ] Có repository URL và commit hash.
- [ ] Working tree sạch hoặc mọi thay đổi đã được ghi nhận.
- [ ] Có dataset ID/version và checksum hoặc quy trình xác minh thay thế.
- [ ] Có schema và kiểm tra chất lượng đầu vào.
- [ ] Có lockfile hoặc container image digest.
- [ ] Có phiên bản Python, OS và backend cần thiết.
- [ ] Có config đầy đủ và không có secret.
- [ ] Có seed, split IDs và quy tắc randomness.
- [ ] Có lệnh chạy theo thứ tự.
- [ ] Có expected outputs và tolerance.
- [ ] Có script hoặc lệnh kiểm tra output.
- [ ] Có troubleshooting và giới hạn tái lập.
- [ ] Có retention và quyền truy cập cho artifact/log.

### 15.2. Người độc lập tái chạy

- [ ] Bắt đầu từ clone mới hoặc workspace mới.
- [ ] Dựng môi trường chỉ từ hướng dẫn.
- [ ] Xác minh commit và checksum dữ liệu.
- [ ] Chạy đúng lệnh, không dùng cache cũ.
- [ ] Ghi log và exit code.
- [ ] Xác minh artifact và metric.
- [ ] So sánh theo tolerance đã định trước.
- [ ] Ghi sai khác và kết luận mức tái lập.

### 15.3. Tiêu chí hoàn tất

Một runbook được xem là sẵn sàng bàn giao khi người độc lập có thể:

1. Bắt đầu từ môi trường sạch.
2. Lấy đúng mã nguồn và dữ liệu.
3. Cài đúng dependency.
4. Chạy được quy trình theo lệnh đã nêu.
5. Tạo đúng loại artifact.
6. Kiểm tra được kết quả theo tiêu chí đã định.
7. Hiểu rõ giới hạn nếu kết quả không giống từng bit.

Tác giả không nên tự đánh dấu runbook đã được xác nhận độc lập chỉ vì đã chạy thành công trên máy của mình.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ ghi tên package, không khóa version | Môi trường mới cài dependency khác | Dùng lockfile hoặc image digest |
| Dùng nhánh main thay commit | Mã nguồn thay đổi theo thời gian | Khóa commit/tag bất biến |
| Chỉ ghi tên file dữ liệu | Nội dung file có thể đã đổi | Dataset version và checksum |
| Chỉ đặt một random seed | Các nguồn randomness khác vẫn thay đổi | Seed từng thành phần và lưu split |
| Không lưu thứ tự mẫu | Index cũ có thể trỏ sang mẫu khác | Lưu stable IDs và split mapping |
| Dùng cache không rõ nguồn | Bỏ qua bước xử lý cần tái tạo | Tắt cache hoặc version cache rõ |
| Hướng dẫn thiếu working directory | Lệnh chạy khác nhau theo vị trí | Ghi repository root và command |
| Ghi expected score nhưng không tolerance | Không biết sai khác nào chấp nhận được | Định nghĩa tolerance trước |
| Chỉ so metric tổng | Bỏ qua prediction khác theo mẫu | So ID, score và slice khi cần |
| Khẳng định bitwise trên mọi GPU | Cam kết vượt khả năng backend | Chọn mức numerical/statistical |
| Không lưu config đã resolved | Không biết override thực tế | Ghi config sau khi merge |
| Ghi secret vào runbook | Rò rỉ credential | Secret manager và identity riêng |
| Chạy lại trên dữ liệu thay thế | Không tái tạo thực nghiệm gốc | Báo partial hoặc experiment mới |
| Tác giả tự xác nhận độc lập | Thiếu kiểm chứng môi trường mới | Nhờ người khác chạy từ workspace sạch |

## 17. Bài tập tự luyện

**Bài 1 — Mức tái lập.** Một lần chạy mới có metric chênh 0,0002 so với lần gốc nhưng model file có checksum khác. Có thể kết luận thất bại không? Cần thêm thông tin gì?

**Bài 2 — Mã nguồn.** Vì sao checkout nhánh main không đủ để ghi nhận phiên bản thực nghiệm?

**Bài 3 — Dữ liệu.** Một file CSV có cùng tên và số dòng nhưng checksum khác. Những kiểm tra nào cần làm trước khi tiếp tục?

**Bài 4 — Dependency.** Phân biệt requirements có range version với lockfile có phiên bản và hash cụ thể.

**Bài 5 — Randomness.** Nêu ít nhất năm nguồn ngẫu nhiên có thể ảnh hưởng một pipeline ML.

**Bài 6 — Split.** Vì sao lưu random seed chưa đủ để bảo đảm cùng mẫu nằm trong train/test khi thứ tự dữ liệu thay đổi?

**Bài 7 — Tolerance.** Khi nào nên dùng absolute tolerance, khi nào relative tolerance? Vì sao không nên thay tolerance sau khi xem kết quả?

**Bài 8 — Manifest.** Nêu những trường phải có trong run manifest để liên kết output với input và môi trường.

**Bài 9 — Clean environment.** Một notebook chạy được trên máy tác giả nhưng thiếu lệnh cài một thư viện đã có sẵn toàn cục. Runbook cần bổ sung gì?

**Bài 10 — Kết luận reproduction.** Người tái chạy dùng đúng commit và dependency nhưng không có quyền lấy dataset gốc, nên dùng dữ liệu tổng hợp. Có thể báo reproduction PASS không? Hãy giải thích.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Chưa thể kết luận chỉ từ checksum model. Nếu serialization không deterministic, artifact có thể khác trong khi prediction tương đương. Cần xác định mức tái lập, so prediction theo ID, metric, cấu trúc artifact và tolerance đã định.
2. Nhánh main là tham chiếu di động; commit có thể thay đổi. Cần commit hash và revision của submodule/dependency mã nguồn.
3. So checksum với manifest; xác minh snapshot/version, nguồn trích xuất, schema, row count, nhãn, thứ tự và thời điểm. Không tiếp tục nếu chưa xác định nguyên nhân.
4. Version range cho phép resolver chọn nhiều phiên bản. Lockfile ghi phiên bản đã resolve và thường kèm hash, giúp dựng lại môi trường nhất quán hơn.
5. Split, shuffle, estimator initialization, mini-batch, augmentation, sampler/search, cross-validation và GPU kernels.
6. Seed tạo chuỗi ngẫu nhiên dựa trên thứ tự đầu vào. Nếu thứ tự hàng thay đổi, cùng seed có thể chọn các sample khác; lưu stable IDs hoặc split mapping.
7. Absolute tolerance phù hợp sai số theo đơn vị cố định; relative tolerance phù hợp khi độ lớn metric thay đổi. Chọn trước để tránh nới tiêu chí theo kết quả mong muốn.
8. Run ID, commit, dataset version/checksum, lockfile/image digest, config đã resolve, seeds, split IDs, command, timestamp, exit status, metrics và artifact checksums.
9. Khóa dependency, ghi phiên bản Python, tạo venv/container mới, thêm lệnh cài đặt và kiểm tra import/version từ môi trường sạch.
10. Không. Đó là kiểm tra pipeline với dữ liệu tổng hợp, không phải reproduction của thực nghiệm gốc. Có thể báo partial hoặc synthetic smoke test, nêu rõ dataset gốc chưa được xác minh.

</details>

## 18. Tổng kết

Một reproduction runbook tốt biến kết quả thực nghiệm thành quy trình có thể kiểm tra độc lập. Nó phải khóa mã nguồn bằng commit, khóa dữ liệu bằng version và checksum, khóa môi trường bằng lockfile hoặc container, lưu cấu hình/seed/split, cung cấp lệnh chạy theo thứ tự và mô tả đầu ra mong đợi.

Người tái chạy cần bắt đầu từ môi trường sạch, xác minh input trước khi huấn luyện, chạy đúng entry point, kiểm tra artifact và tính lại metric. Expected results phải có định nghĩa, tập đánh giá và tolerance được chọn trước. Khi kết quả khác, điều tra dữ liệu, mã nguồn, môi trường, randomness và metric theo từng bước thay vì thay đổi nhiều yếu tố cùng lúc.

Không phải mọi thuật toán đều cho kết quả bitwise giống nhau trên mọi phần cứng. Hãy nêu rõ mức tái lập cam kết, giới hạn backend và bằng chứng đã kiểm tra. Chỉ gọi là reproduction thành công khi đúng dữ liệu, mã nguồn, môi trường và tiêu chí đã định được xác minh; một lần chạy trên máy tác giả hoặc với dữ liệu thay thế chưa đủ để chứng minh điều đó.
