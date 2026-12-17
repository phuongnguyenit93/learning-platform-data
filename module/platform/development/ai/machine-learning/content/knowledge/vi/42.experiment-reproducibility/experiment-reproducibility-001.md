# Quản lý phiên bản dữ liệu, nhãn, mã nguồn và cấu hình

Trong chương **Tái lập thực nghiệm** của học phần **AI_MACHINE_LEARNING**, một kết quả học máy chỉ có giá trị khoa học và vận hành khi có thể truy lại chính xác dữ liệu, nhãn, mã nguồn, cấu hình và môi trường đã tạo ra kết quả đó. Một mô hình đạt F1 cao nhưng không biết nó được huấn luyện từ phiên bản dữ liệu nào, nhãn được gán theo hướng dẫn nào hoặc dùng commit code nào thì rất khó kiểm chứng, so sánh, sửa lỗi hay triển khai lại.

**Quản lý phiên bản thực nghiệm** ghi nhận mỗi thành phần có thay đổi theo thời gian và liên kết chúng thành một bản ghi có thể truy xuất. Mã nguồn thường được quản lý bằng Git; dữ liệu lớn có thể được quản lý bằng DVC, lakeFS hoặc object storage có versioning; nhãn cần phiên bản của dữ liệu gán nhãn và hướng dẫn/ontology; cấu hình cần được lưu như một artifact có schema; môi trường cần khóa phiên bản thư viện và runtime. Một experiment run phải chỉ ra đúng các phiên bản đó cùng với kết quả, metric và artifact được tạo ra.

Bài học này trình bày cách quản lý phiên bản dữ liệu, nhãn, mã nguồn và cấu hình; cách tạo manifest để liên kết chúng; cách ghi lại split và môi trường; cách sử dụng hash để kiểm tra tính toàn vẹn; và cách tổ chức workflow có thể tái lập. Các ví dụ sử dụng Git, Python và định dạng manifest đơn giản, có thể mở rộng sang hệ thống experiment tracking hoặc data version control.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Tái lập thực nghiệm giúp bảo đảm các so sánh mô hình có cơ sở và các quyết định kỹ thuật có thể kiểm tra về sau.

Sau bài học, bạn có thể:

1. Giải thích vì sao cần quản lý phiên bản cho dữ liệu, nhãn, mã nguồn và cấu hình.
2. Phân biệt version, snapshot, lineage, checksum và artifact.
3. Xây dựng một manifest liên kết dataset, label set, code commit, config và environment.
4. Dùng Git để quản lý mã nguồn và cấu hình văn bản.
5. Chọn phương pháp quản lý dữ liệu lớn và artifact.
6. Quản lý phiên bản nhãn, hướng dẫn gán nhãn và thay đổi ontology.
7. Lưu split indices, random seeds và preprocessing để tái lập đánh giá.
8. Kiểm tra tính toàn vẹn bằng checksum và nhận diện giới hạn của hash.
9. Tổ chức experiment tracking và workflow tái lập từ dữ liệu đến mô hình.

## 1. Tái lập thực nghiệm là gì?

### 1.1. Một kết quả cần những thành phần nào?

Một kết quả mô hình không chỉ được xác định bởi file model. Nó phụ thuộc vào:

- Dữ liệu thô và snapshot dữ liệu.
- Quy tắc làm sạch, biến đổi và feature engineering.
- Nhãn và hướng dẫn gán nhãn.
- Cách chia train/validation/test.
- Mã nguồn và dependency.
- Cấu hình mô hình, siêu tham số và metric.
- Random seed, phần cứng và runtime.
- Quy trình huấn luyện, đánh giá và hậu xử lý.

Nếu một thành phần thay đổi, kết quả có thể thay đổi. Do đó, cần ghi lại toàn bộ đầu vào và các bước có ảnh hưởng.

### 1.2. Reproducibility và repeatability

Trong thực hành, hai thuật ngữ có thể được dùng khác nhau giữa các lĩnh vực. Một cách phân biệt hữu ích:

- **Repeatability:** cùng nhóm, cùng môi trường và cùng quy trình chạy lại có thể thu được kết quả nhất quán.
- **Reproducibility:** người khác hoặc môi trường khác có thể dựng lại quy trình từ các artifact, dữ liệu và mô tả đã lưu.

Không nên chỉ dựa vào tên thuật ngữ; báo cáo phải mô tả chính xác điều kiện nào được giữ cố định và mức độ kết quả cần giống nhau.

### 1.3. Các mức tái lập

| Mức | Mục tiêu | Ví dụ kiểm tra |
| --- | --- | --- |
| Byte-level | Tệp hoặc artifact giống từng byte | SHA-256 trùng |
| Data-level | Cùng bản ghi, schema và nhãn | Dataset version và label version trùng |
| Pipeline-level | Cùng các bước biến đổi | Code/config/transform lineage trùng |
| Metric-level | Kết quả đánh giá nằm trong sai số chấp nhận | Metric và split giống, sai khác số học nhỏ |
| Operational | Có thể dựng và triển khai cùng mô hình | Environment, model artifact và deployment config được lưu |

Không phải mọi môi trường đều bảo đảm bit-for-bit deterministic. GPU kernels, đa luồng, phiên bản thư viện hoặc thứ tự phép tính có thể tạo sai khác nhỏ. Cần xác định tiêu chí tái lập phù hợp với ứng dụng.

### 1.4. Reproducibility không chỉ là đặt random seed

Random seed giúp kiểm soát một phần nguồn ngẫu nhiên, nhưng không khôi phục dataset đã thay đổi, nhãn đã sửa, split khác hoặc thư viện mới. Tái lập cần quản lý toàn bộ dependency và lineage của experiment.

## 2. Bốn trụ cột versioning

### 2.1. Data version

Phiên bản dữ liệu xác định tập bản ghi và schema dùng trong một experiment. Nó cần chỉ ra:

- Nguồn dữ liệu và thời điểm snapshot.
- File/partition hoặc query tạo dữ liệu.
- Bộ lọc và điều kiện bao gồm/loại bỏ.
- Schema, kiểu dữ liệu và đơn vị.
- Số hàng, số cột và thống kê kiểm tra.
- Checksum hoặc định danh bất biến.

Tên file như train_latest.csv không phải version bền vững vì nội dung có thể bị ghi đè.

### 2.2. Label version

Phiên bản nhãn xác định nhãn nào được gán cho từng mẫu theo quy tắc nào:

- Label values và mapping class.
- Hướng dẫn gán nhãn, định nghĩa lớp và ontology.
- Annotator hoặc quy trình tạo nhãn (theo chính sách quyền riêng tư).
- Trạng thái adjudication/quality review.
- Thời điểm gán, sửa và chốt nhãn.
- Liên kết tới ID mẫu và dataset snapshot.

Một dataset feature không đổi nhưng nhãn được sửa vẫn là một bộ dữ liệu huấn luyện khác.

### 2.3. Code version

Phiên bản mã nguồn thường được xác định bằng Git commit hash. Cần lưu:

- Repository và commit ID.
- Branch/tag để tham chiếu thuận tiện.
- Trạng thái working tree sạch hay có thay đổi chưa commit.
- Patch hoặc diff nếu có thay đổi chưa commit được phép dùng.
- Submodule hoặc dependency nội bộ.

Branch có thể tiếp tục di chuyển; commit hash mới là định danh cụ thể của snapshot code.

### 2.4. Config version

Cấu hình mô tả các lựa chọn có ảnh hưởng đến experiment:

- Tên estimator và hyperparameters.
- Feature list và target column.
- Sampling, preprocessing và split strategy.
- Metric, threshold và calibration.
- Batch size, epoch, early stopping.
- Random seeds và số worker.
- Đường dẫn hoặc ID artifact đầu vào/đầu ra.

Lưu config thực tế đã chạy, không chỉ lưu file cấu hình mẫu hoặc giá trị mặc định.

## 3. Version, snapshot, lineage và artifact

### 3.1. Version

Version là định danh của một trạng thái nội dung hoặc quy tắc tại một thời điểm. Version có thể là commit hash, DVC revision, object version ID hoặc ID do hệ thống quản lý dữ liệu cấp.

Version cần bất biến: nếu nội dung thay đổi, phải tạo version mới. Không tái sử dụng cùng một ID cho hai nội dung khác nhau.

### 3.2. Snapshot

Snapshot là ảnh chụp trạng thái dữ liệu tại một thời điểm hoặc theo một transaction boundary. Snapshot có thể bao gồm nhiều file/partition và metadata đi kèm.

Một snapshot đáng tin cần chỉ ra cách tạo và phạm vi dữ liệu. Timestamp đơn thuần chưa đủ nếu nguồn dữ liệu có thể cập nhật hồi tố.

### 3.3. Lineage

Lineage mô tả dữ liệu và artifact được tạo từ đâu, qua bước nào:

~~~text
Raw data snapshot
      |
      v
Validated dataset
      |
      +------ Label version
      |
      v
Feature pipeline + config
      |
      v
Train/validation/test split
      |
      v
Model training run
      |
      +------ Metrics
      +------ Model artifact
      +------ Evaluation report
~~~

Lineage trả lời câu hỏi: artifact này được tạo từ dữ liệu, nhãn, code và cấu hình nào?

### 3.4. Artifact

Artifact là tệp hoặc đối tượng được tạo/tiêu thụ trong workflow:

- Model weights hoặc serialized estimator.
- Dataset snapshot hoặc feature matrix.
- Prediction file và evaluation report.
- Plot, confusion matrix, calibration curve.
- Config, manifest và environment lockfile.
- Log và metadata của run.

Không phải mọi artifact cần đưa vào Git. File lớn thường được lưu ở object storage hoặc data artifact store, còn Git/manifest lưu định danh và tham chiếu.

### 3.5. Vì sao cần phân biệt?

Một commit code không định danh được dữ liệu; checksum của file không giải thích file được tạo từ nguồn nào; timestamp không bảo đảm nội dung bất biến; một model artifact không cho biết config đã dùng. Cần liên kết các lớp định danh trong cùng một experiment record.

## 4. Quản lý phiên bản dữ liệu

### 4.1. Không ghi đè dữ liệu đã dùng

Khi dữ liệu nguồn có thay đổi, tạo snapshot/version mới. Không sửa trực tiếp file cũ đã được experiment tham chiếu.

Ví dụ:

- transactions_snapshot_2026_10_01
- transactions_snapshot_2026_10_15

Tên có timestamp dễ đọc nhưng nên đi kèm ID bất biến hoặc checksum để phát hiện nội dung bị thay đổi.

### 4.2. Git không phù hợp cho mọi dữ liệu lớn

Git phù hợp với:

- Script tạo dataset.
- Schema và data contracts.
- File CSV/JSON nhỏ, ít thay đổi và không nhạy cảm.
- Metadata, manifests và cấu hình.

Git thường không phù hợp để lưu liên tục file dữ liệu lớn, model weights hoặc hàng nghìn file ảnh/video. Repository sẽ phình to và clone/history chậm.

### 4.3. Các lựa chọn quản lý dữ liệu

| Công cụ/cách làm | Phù hợp | Đặc điểm |
| --- | --- | --- |
| Git | Code, config, schema, manifest nhỏ | Version theo commit |
| DVC | Dataset/model lớn gắn với Git | Git lưu metadata pointer; nội dung ở remote storage |
| lakeFS | Data lake/object storage | Branch, commit và merge cho dữ liệu |
| Object storage versioning | File/artifact trong bucket | Giữ nhiều object versions |
| Warehouse time travel/snapshot | Bảng dữ liệu phân tích | Truy vấn lại trạng thái theo transaction/time |
| Immutable dataset registry | Dataset đã kiểm định | Version, metadata và lineage tập trung |

Chọn theo quy mô, yêu cầu audit, quyền truy cập, chi phí và hạ tầng sẵn có. Một nhóm nhỏ có thể bắt đầu bằng snapshot bất biến và manifest; hệ thống lớn nên có data version control hoặc registry.

### 4.4. Định danh snapshot dữ liệu

Một dataset record nên có:

- dataset_id: tên logic ổn định.
- dataset_version: ID bất biến.
- source_uri: nguồn hoặc vị trí lưu.
- created_at: thời điểm snapshot.
- schema_version: phiên bản schema.
- row_count và column_count.
- content_hash hoặc object version ID.
- query_or_build_revision: mã nguồn tạo snapshot.

Không nên dùng riêng tên file hoặc đường dẫn mutable làm định danh version.

### 4.5. Data contract và schema version

Schema version ghi lại tên cột, kiểu dữ liệu, đơn vị, nullable, khóa và ràng buộc. Thay đổi kiểu cột, định nghĩa timestamp hoặc đơn vị có thể thay đổi ý nghĩa dữ liệu dù số hàng không đổi.

Ví dụ amount đổi từ VND sang USD mà không đổi tên cột là thay đổi ngữ nghĩa quan trọng. Cần cập nhật schema/metadata và tạo version mới.

## 5. Quản lý phiên bản nhãn

Nhãn có thể thay đổi khi hướng dẫn gán nhãn được làm rõ, chuyên gia phân xử bất đồng hoặc lỗi labeling được phát hiện. Những thay đổi này cần được quản lý như dữ liệu có version.

### 5.1. Label set là một artifact riêng

Mỗi label set cần có:

- Dataset/sample IDs mà nhãn tham chiếu.
- Label values theo từng sample ID.
- Label schema và class mapping.
- Phiên bản guideline/annotation handbook.
- Trạng thái review và adjudication.
- Thời điểm tạo/chốt.
- Phiên bản công cụ hoặc quy trình tạo nhãn nếu ảnh hưởng kết quả.

Không gắn nhãn chỉ theo row position. Dùng sample ID ổn định để tránh nhãn bị lệch khi thứ tự hàng thay đổi.

### 5.2. Guideline và ontology version

Thay đổi định nghĩa lớp có thể làm thay đổi ý nghĩa của nhãn ngay cả khi nhãn văn bản giữ nguyên.

Ví dụ, guideline v1 định nghĩa "gian lận" là giao dịch đã được xác nhận chargeback; guideline v2 mở rộng thêm trường hợp nghi ngờ có bằng chứng. Hai label sets không thể coi là tương đương nếu không có mapping và phân tích thay đổi.

Lưu guideline/ontology version cùng label set. Nếu class mapping thay đổi, ghi rõ migration rule và những mẫu cần gán lại.

### 5.3. Sửa nhãn và lịch sử thay đổi

Không ghi đè nhãn cũ mà không lưu lịch sử. Có thể lưu:

- Label value trước và sau.
- Thời điểm thay đổi.
- Lý do và loại thay đổi.
- Trạng thái review.
- Người hoặc quy trình phê duyệt theo quyền truy cập phù hợp.

Đối với dữ liệu nhạy cảm, manifest chỉ lưu ID giả danh và metadata cần thiết; không đưa thông tin định danh cá nhân vào Git hoặc log không được bảo vệ.

### 5.4. Inter-annotator agreement

Nếu nhiều annotator gán nhãn, cần lưu kết quả gán riêng trước adjudication và cách tạo nhãn cuối. Các thống kê như Cohen's kappa hoặc Krippendorff's alpha có thể giúp theo dõi độ đồng thuận tùy thiết kế dữ liệu.

Không chỉ lưu nhãn cuối nếu mục tiêu thực nghiệm cần phân tích độ bất đồng hoặc chất lượng nhãn.

### 5.5. Label leakage và label delay

Label version cần ghi rõ thời điểm nhãn trở nên khả dụng. Trong dự báo thời gian, không dùng nhãn được xác nhận sau thời điểm dự đoán làm feature hoặc thông tin huấn luyện tại thời điểm quá khứ.

Nếu nhãn được cập nhật hồi tố, phải tạo label snapshot mới và đánh giá ảnh hưởng tới experiment đã chạy. Không âm thầm thay label file của một run cũ.

## 6. Quản lý phiên bản mã nguồn

### 6.1. Git commit là định danh code snapshot

Mỗi experiment cần ghi commit ID đầy đủ. Branch và tag giúp con người tìm kiếm, nhưng branch có thể dịch chuyển khi có commit mới.

Các lệnh cơ bản:

~~~bash
git status --short
git rev-parse HEAD
git log -1 --oneline
git diff --stat
git diff
~~~

- git status cho biết working tree có thay đổi chưa commit.
- git rev-parse HEAD lấy commit hiện tại.
- git log -1 hiển thị commit gần nhất.
- git diff cho thấy thay đổi chưa commit.

### 6.2. Không chạy thực nghiệm với code chưa được ghi nhận

Tốt nhất chạy experiment từ commit đã commit và working tree sạch. Nếu buộc phải chạy với thay đổi chưa commit, lưu patch/diff cùng run và ghi rõ trạng thái dirty.

Không chỉ ghi tên branch như main hoặc experiment-v2; sau này branch có thể trỏ tới commit khác.

### 6.3. Git LFS và data version control

Git LFS có thể quản lý file nhị phân lớn bằng pointer trong Git và lưu nội dung ở LFS server. DVC thường lưu metadata pointer trong Git và quản lý file dữ liệu/model trong remote storage. Cần bảo đảm remote và quyền truy cập tồn tại để người khác tải đúng artifact.

Không commit token, password, private key hoặc thông tin bí mật trong config. Dùng secret manager hoặc biến môi trường; manifest chỉ lưu tên secret reference nếu cần.

### 6.4. Submodule và repository dependency

Nếu project dùng code từ repository khác, ghi commit của submodule hoặc package version. Một URL trỏ tới branch không đủ để tái lập.

### 6.5. Thay đổi code ảnh hưởng kết quả

Một thay đổi nhỏ trong feature transformation, xử lý missing, metric hoặc thứ tự dữ liệu có thể thay đổi kết quả. Nên tách commit theo thay đổi logic có ý nghĩa và liên kết run với commit cụ thể.

## 7. Quản lý phiên bản cấu hình

### 7.1. Cấu hình là một phần của thực nghiệm

Config phải lưu giá trị thực tế đã dùng, bao gồm cả giá trị mặc định nếu chúng ảnh hưởng đến kết quả. Không giả định người khác sẽ biết default của phiên bản thư viện khác.

Ví dụ cấu hình:

~~~yaml
experiment:
  name: fraud_logistic_baseline
  seed: 42
  target: is_fraud
  positive_class: 1

data:
  dataset_id: transactions
  dataset_version: ds_2026_10_15_a81f
  label_version: labels_v3
  split_id: split_2026_10_16_01

preprocessing:
  imputer: median
  scaler: standard
  sampler: "none"

model:
  estimator: LogisticRegression
  C: 1.0
  class_weight: balanced
  max_iter: 2000

evaluation:
  metric: average_precision
  threshold: 0.35
~~~

Đây là ví dụ cấu trúc. Giá trị trong config phải được điều chỉnh theo bài toán, estimator và phiên bản thư viện thực tế.

### 7.2. Tách config theo vai trò

Có thể tách:

- Data config: nguồn, snapshot, query, schema.
- Feature config: danh sách feature, phép biến đổi và thứ tự.
- Model config: estimator và hyperparameters.
- Training config: seed, batch, epoch, early stopping.
- Evaluation config: split, metric, threshold, calibration.
- Runtime config: worker, device, precision và giới hạn tài nguyên.

Tách config giúp thay đổi có chủ đích và giảm việc ghi đè thông tin không liên quan.

### 7.3. Validate config

Config nên có schema hoặc validation:

- Trường bắt buộc có mặt.
- Kiểu dữ liệu đúng.
- Giá trị trong miền hợp lệ.
- Tên estimator và tham số tồn tại.
- Tương thích giữa các tùy chọn.
- Phiên bản schema config.

Lỗi config nên được phát hiện trước khi chạy fit, không để đến lúc đọc kết quả mới nhận ra thiếu trường.

### 7.4. Config resolved

Lưu cả config người dùng khai báo và config đã resolve sau khi điền default, biến môi trường và giá trị suy ra. Điều này giúp tái lập chính xác hơn vì giá trị chạy thực tế có thể khác file YAML ban đầu.

### 7.5. Không trộn secret vào config

Config có thể chứa endpoint hoặc tên credential reference, nhưng không nên chứa secret trực tiếp. Nếu cần ghi nhận môi trường, chỉ lưu tên biến hoặc ID tham chiếu an toàn, không lưu giá trị bí mật.

## 8. Phiên bản môi trường và dependency

### 8.1. Vì sao environment quan trọng?

Kết quả có thể thay đổi theo:

- Python version.
- scikit-learn, NumPy, pandas và các package.
- CUDA, cuDNN, driver và GPU.
- OS, kiến trúc CPU và BLAS implementation.
- Compiler hoặc native libraries.
- Locale, timezone và biến môi trường.

Chỉ lưu requirements không có version pin có thể khiến lần cài sau dùng dependency mới và thay đổi kết quả.

### 8.2. Lockfile

Dùng lockfile hoặc environment specification đã khóa phiên bản:

- requirements lock có version và hash khi phù hợp.
- conda explicit specification.
- uv.lock, poetry.lock hoặc công cụ tương đương.
- Container image digest.

Lockfile giúp dựng lại dependency graph. Với package có binary wheels, OS và kiến trúc vẫn có thể ảnh hưởng tính tương thích.

### 8.3. Container image

Container ghi lại phần lớn runtime dependency trong một image. Nên lưu image digest, không chỉ tag mutable như latest.

Container không tự chứa dữ liệu, secret hoặc mọi đặc tính phần cứng. Cần ghi thêm mount, device, driver và environment variables quan trọng.

### 8.4. Lưu runtime metadata

Một run nên ghi:

- Python và package versions.
- OS/architecture.
- CPU/GPU model nếu liên quan.
- CUDA/driver.
- Container digest.
- Locale/timezone.
- Command line và environment variables không nhạy cảm.

### 8.5. Determinism và random seed

Đặt seed cho các nguồn ngẫu nhiên liên quan:

- Python random.
- NumPy generator.
- Framework ML.
- Data split và sampler.
- Estimator có random_state.

Tuy nhiên, seed không bảo đảm deterministic tuyệt đối trong mọi GPU operation, parallel reduction hoặc phiên bản thư viện. Cần ghi cả seed lẫn môi trường và mô tả mức sai khác được chấp nhận.

### 8.6. Dependency drift

Nếu cần nâng package, tạo environment version mới và chạy lại test/benchmark. Không thay đổi môi trường của một run cũ rồi tiếp tục ghi kết quả vào cùng run ID.

## 9. Quản lý phiên bản train/validation/test split

Ngay cả khi dataset không đổi, split khác nhau có thể làm metric thay đổi. Vì vậy, split là một artifact cần version.

### 9.1. Lưu chiến lược split

Ghi:

- Splitter type: random, stratified, group-aware hoặc time-aware.
- Tỷ lệ train/validation/test.
- Random seed.
- Group/time key.
- Quy tắc loại bỏ hoặc purge/embargo.
- Thời điểm và snapshot dữ liệu được chia.

Chỉ lưu seed có thể chưa đủ nếu thứ tự dữ liệu, thư viện hoặc thuật toán split thay đổi.

### 9.2. Lưu sample IDs hoặc indices

Để tái tạo chính xác split, lưu danh sách sample IDs của từng tập hoặc file split manifest. Sample IDs ổn định thường bền vững hơn row indices vì thứ tự hàng có thể thay đổi.

Nếu dùng row indices, phải gắn chúng với đúng dataset snapshot và thứ tự dữ liệu đã tạo indices.

### 9.3. Group split

Nếu một khách hàng/bệnh nhân/thiết bị có nhiều hàng, lưu group IDs trong từng split và xác minh không giao nhau:

$$
G_{\mathrm{train}}\cap G_{\mathrm{test}}=\varnothing.
$$

### 9.4. Time split

Với dự báo thời gian, lưu cutoff timestamps, window, horizon và gap. Cần bảo đảm feature chỉ dùng thông tin có sẵn tại thời điểm dự đoán.

### 9.5. Split version và data version gắn với nhau

Split ID phải tham chiếu dataset version cụ thể. Không dùng split indices của dataset v1 trên dataset v2 nếu số hàng/thứ tự hoặc sample IDs đã thay đổi mà chưa có mapping xác nhận.

## 10. Hash và kiểm tra tính toàn vẹn

### 10.1. Checksum

Checksum là giá trị được tính từ nội dung byte của tệp. SHA-256 thường được dùng để phát hiện file bị thay đổi:

$$
h=\operatorname{SHA256}(\text{file bytes}).
$$

Nếu file có cùng byte content, hash sẽ trùng với xác suất rất cao. Nếu byte thay đổi, hash thường thay đổi.

### 10.2. Hash không mô tả ý nghĩa dữ liệu

Hash của hai CSV khác nhau về thứ tự dòng sẽ khác dù tập bản ghi có thể giống nhau. Ngược lại, hash trùng chỉ xác nhận byte content, không chứng minh nhãn đúng, schema hợp lý hay dữ liệu không có bias.

Nếu cần so sánh nội dung logic, phải định nghĩa canonicalization:

- Chuẩn hóa encoding và newline.
- Cố định thứ tự cột.
- Sắp xếp bản ghi theo khóa ổn định.
- Chuẩn hóa biểu diễn missing và timestamp.
- Xác định cách xử lý duplicate.

Canonicalization phải phù hợp ngữ nghĩa và được version hóa; không tùy tiện sắp xếp nếu thứ tự có ý nghĩa thời gian.

### 10.3. Hash theo file và manifest

Với dataset nhiều file/partition, tính hash từng file rồi lưu trong manifest. Có thể tạo root hash/Merkle tree nếu cần xác minh một phần lớn dữ liệu, nhưng cấu trúc và cách tính phải được định nghĩa rõ.

### 10.4. Không dùng hash thay cho access control

Hash không mã hóa nội dung và không bảo vệ dữ liệu nhạy cảm. Không đưa dữ liệu riêng tư vào nơi công khai chỉ vì manifest chỉ chứa checksum. Cần phân quyền storage, encryption, retention và audit.

### 10.5. Kiểm tra trước khi chạy

Trước khi train:

1. Tải đúng dataset version.
2. Xác minh object version hoặc checksum.
3. Kiểm tra schema và row count.
4. Xác minh label version và sample ID coverage.
5. Xác minh code commit và config.
6. Dừng run nếu bất kỳ định danh bắt buộc nào không khớp.

## 11. Experiment manifest

Manifest là bản ghi có cấu trúc liên kết mọi thành phần của một lần chạy. Có thể dùng YAML, JSON hoặc database record.

### 11.1. Trường tối thiểu

Một manifest nên có:

- experiment_id và run_id.
- thời điểm chạy và người/quy trình khởi tạo.
- dataset ID/version/hash.
- label version/guideline version.
- split ID và splitter parameters.
- Git commit/repository/dirty state.
- config version và resolved config.
- environment/lockfile/container digest.
- random seeds.
- metric và evaluation protocol.
- model artifact URI/hash.
- logs và report URI.

### 11.2. Ví dụ manifest YAML

~~~yaml
experiment_id: fraud-detection
run_id: run-2026-10-18-001
created_at: "2026-10-18T09:30:00Z"

data:
  dataset_id: transactions
  dataset_version: ds_2026_10_15_a81f
  content_hash: sha256:8c1f...
  schema_version: schema_v4
  row_count: 125000

labels:
  label_version: labels_v3
  guideline_version: fraud-guideline-v2
  positive_class: is_fraud

split:
  split_id: split_2026_10_16_01
  strategy: stratified
  seed: 42
  train_ids_uri: artifacts/split/train_ids.parquet
  test_ids_uri: artifacts/split/test_ids.parquet

code:
  repository: org/fraud-model
  commit: 8a4f...full-commit-id
  working_tree: clean

config:
  config_version: config_v7
  resolved_config_uri: artifacts/config/resolved.yaml

environment:
  python: "3.x"
  lockfile_hash: sha256:ab91...
  container_digest: sha256:de33...

training:
  model: LogisticRegression
  random_state: 42

evaluation:
  metric: average_precision
  value: 0.73
  protocol: untouched-test

artifacts:
  model_uri: models/run-2026-10-18-001/model.pkl
  report_uri: reports/run-2026-10-18-001.html
~~~

Các ID và hash trong ví dụ là minh họa. Manifest thực tế phải lưu định danh đầy đủ, URI có thể truy cập và giá trị đo từ run, không sao chép placeholder.

### 11.3. Manifest bất biến

Sau khi run hoàn tất, không sửa manifest cũ để phản ánh kết quả mới. Nếu phát hiện metadata sai, tạo correction record hoặc manifest revision có liên kết tới bản gốc, giữ lịch sử.

### 11.4. Run ID và experiment ID

- experiment_id nhóm các lần chạy cùng một câu hỏi hoặc mục tiêu.
- run_id xác định một lần chạy cụ thể với config, seed và artifacts cụ thể.

Hai run có thể cùng experiment_id nhưng phải có run_id khác nhau nếu candidate/config hoặc dữ liệu khác nhau.

### 11.5. Liên kết bằng định danh, không chỉ tên

Tên model như "best_model" hoặc "final" không đủ để truy xuất. Dùng run ID, artifact URI có version và hash để phân biệt các phiên bản.

## 12. Experiment tracking

Experiment tracking lưu metadata, metric, parameters và artifacts cho từng run. Các hệ thống phổ biến có thể gồm MLflow Tracking, Weights & Biases hoặc nền tảng nội bộ.

### 12.1. Log parameters và metrics

Log:

- Model parameters/hyperparameters.
- Data/label/split versions.
- Training parameters và seed.
- Metric train/validation/test theo đúng vai trò.
- Thời gian fit và tài nguyên.
- Warning, failed fits và trạng thái hoàn thành.

Không log test metric trong giai đoạn tuning như thể test là validation. Phải ghi rõ metric thuộc split nào.

### 12.2. Log artifacts

Lưu:

- Resolved config.
- Experiment manifest.
- Model artifact.
- Evaluation report và prediction outputs.
- Feature schema và preprocessing object.
- Environment lockfile/container reference.
- Split manifest hoặc sample IDs nếu được phép.

### 12.3. Tags và metadata

Tags hỗ trợ lọc run như model family, dataset version, owner, project hoặc stage. Tags không thay thế trường định danh có cấu trúc và validation.

### 12.4. Tracking server không thay thế data versioning

Tracking server có thể lưu URI và metadata, nhưng không tự bảo đảm dataset bên ngoài bất biến hoặc còn tồn tại. Cần storage/versioning phù hợp và kiểm tra quyền truy cập.

### 12.5. Registry và model lineage

Model registry có thể quản lý model version, stage, approval và lineage. Mỗi model version cần tham chiếu run tạo ra nó và các artifact đầu vào.

Không promote model chỉ vì version mới nhất; cần đánh giá, kiểm duyệt và ghi nhận tiêu chí.

## 13. Thực hành Python: checksum và experiment manifest

Ví dụ sau tạo SHA-256 cho dataset, config và lockfile; lấy Git commit; ghi metadata runtime; rồi lưu manifest JSON. Đường dẫn và giá trị cần thay bằng artifact thực tế của dự án.

~~~python
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import platform
import subprocess
import sys


def sha256_file(path, chunk_size=1024 * 1024):
    """Tinh SHA-256 theo tung chunk de khong doc ca file vao RAM."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while True:
            chunk = file.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def git_value(*args):
    """Tra ve None neu khong co Git/repository hoac lenh that bai."""
    try:
        result = subprocess.run(
            ["git", *args],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None


dataset_path = Path("data/snapshots/train.parquet")
config_path = Path("configs/train.json")
lock_path = Path("requirements-lock.txt")

if not dataset_path.is_file():
    raise FileNotFoundError(dataset_path)
if not config_path.is_file():
    raise FileNotFoundError(config_path)
if not lock_path.is_file():
    raise FileNotFoundError(lock_path)

config = json.loads(config_path.read_text(encoding="utf-8"))
working_tree = git_value("status", "--porcelain")
commit_id = git_value("rev-parse", "HEAD")

if working_tree is None or commit_id is None:
    raise RuntimeError("Run this script inside a valid Git repository.")
if working_tree:
    raise RuntimeError(
        "Commit all changes before creating a clean experiment manifest."
    )

manifest = {
    "experiment_id": "fraud-detection",
    "run_id": "run-2026-10-18-001",
    "created_at": datetime.now(timezone.utc).isoformat(),
    "data": {
        "dataset_id": "transactions",
        "dataset_version": "ds_2026_10_15_a81f",
        "uri": str(dataset_path),
        "sha256": sha256_file(dataset_path),
    },
    "labels": {
        "label_version": "labels_v3",
        "guideline_version": "fraud-guideline-v2",
    },
    "code": {
        "commit": commit_id,
        "working_tree_dirty": False,
        "diff_stat": git_value("diff", "--stat"),
    },
    "config": {
        "sha256": sha256_file(config_path),
        "resolved": config,
    },
    "environment": {
        "python": sys.version,
        "platform": platform.platform(),
        "lockfile_sha256": sha256_file(lock_path),
    },
}

manifest_path = Path("artifacts/experiment-manifest.json")
manifest_path.parent.mkdir(parents=True, exist_ok=True)
manifest_path.write_text(
    json.dumps(
        manifest,
        ensure_ascii=False,
        sort_keys=True,
        indent=2,
    ),
    encoding="utf-8",
)

print("Manifest written:", manifest_path)
print("Dataset SHA-256:", manifest["data"]["sha256"])
print("Git commit:", manifest["code"]["commit"])
print("Working tree dirty:", manifest["code"]["working_tree_dirty"])
~~~

### 13.1. Cách đọc manifest

- SHA-256 xác nhận byte content của file tại thời điểm tạo manifest.
- Git commit định danh snapshot code; dirty flag cảnh báo còn thay đổi chưa commit.
- Config resolved lưu các giá trị đã dùng thay vì chỉ tham chiếu file gốc.
- Lockfile hash giúp phát hiện dependency specification thay đổi.
- Dataset version và label version vẫn cần được quản lý trong registry hoặc storage có định danh ổn định.

Đoạn code minh họa một quy trình nhỏ. Hệ thống thật cần bổ sung quyền truy cập, ID run duy nhất, validation schema manifest, log lỗi và cơ chế ghi bất biến.

### 13.2. Không ghi dữ liệu nhạy cảm vào manifest

Manifest nên lưu ID, URI được bảo vệ, checksum và metadata cần thiết. Không nhúng raw records, credentials, access tokens, thông tin cá nhân hoặc nội dung nhãn nhạy cảm vào file JSON có thể được chia sẻ rộng.

## 14. Thực hành Git: đóng băng phiên bản code và config

Một quy trình tối thiểu trước khi chạy:

~~~bash
# Kiem tra thay doi
git status --short
git diff --stat
git diff

# Sau khi review va commit thay doi
git add src/ configs/
git commit -m "Add reproducible training configuration"

# Ghi lai dinh danh code
git rev-parse HEAD
git show --no-patch --format=fuller HEAD
git status --short
~~~

Nếu working tree sạch, experiment có thể tham chiếu commit. Nếu có thay đổi chưa commit, cần commit chúng hoặc lưu patch cùng run và đánh dấu dirty. Không xóa diff để làm cho báo cáo trông sạch hơn.

### 14.1. Dùng tag cho mốc phát hành

Tag có thể đặt tên dễ nhớ cho một mốc đã kiểm tra:

~~~bash
git tag -a ml-experiment-v1 -m "Reproducible experiment baseline"
git show ml-experiment-v1
~~~

Tag là nhãn tham chiếu hữu ích nhưng vẫn nên lưu commit hash đầy đủ trong manifest.

### 14.2. Lưu dữ liệu lớn bằng DVC (minh họa)

~~~bash
dvc add data/snapshots/train.parquet
git add data/snapshots/train.parquet.dvc .gitignore
git commit -m "Version training dataset pointer"

# Cau hinh remote theo ha tang cua du an truoc khi push
dvc push
~~~

Git lưu metadata của DVC; nội dung dữ liệu được đẩy tới remote đã cấu hình. Người khác cần có quyền truy cập remote và tải đúng object để tái lập. Không chạy các lệnh push tới remote chưa được cấu hình/ủy quyền.

### 14.3. Khôi phục đúng phiên bản

Khi checkout commit cũ, lấy đúng data version mà manifest tham chiếu. Không tự động dùng file hiện tại ở cùng đường dẫn nếu nó đã được cập nhật.

## 15. Workflow tái lập từ đầu đến cuối

Một workflow có thể chia thành các bước rõ ràng:

1. **Freeze data:** tạo dataset snapshot và ghi ID/hash/schema.
2. **Freeze labels:** chốt label set, guideline và class mapping.
3. **Freeze code:** commit source code và kiểm tra working tree.
4. **Freeze config:** lưu config đã resolve và validate.
5. **Freeze environment:** khóa dependency, runtime và container digest.
6. **Create split:** lưu split ID, sample IDs, seed và strategy.
7. **Run training:** ghi parameters, logs, resource usage và model artifact.
8. **Evaluate:** ghi metric theo đúng split và protocol.
9. **Create manifest:** liên kết toàn bộ đầu vào và output.
10. **Verify:** kiểm tra hash, schema, lineage và khả năng truy cập artifact.
11. **Review:** người khác có thể dựng lại hoặc xác minh run.
12. **Archive:** lưu trữ manifest và artifact theo retention policy.

### 15.1. Trước khi chạy

- Kiểm tra dataset và label version có tồn tại.
- Kiểm tra code commit đúng.
- Xác minh working tree.
- Validate resolved config.
- Xác minh environment lockfile.
- Xác minh split ID tham chiếu đúng dataset.
- Tạo run ID mới.

### 15.2. Trong khi chạy

- Ghi log theo run ID.
- Log config và metric có timestamp.
- Lưu checkpoint theo quy tắc rõ ràng.
- Ghi lỗi/warning và lần retry.
- Không ghi đè artifact của run khác.
- Lưu thông tin runtime cần thiết.

### 15.3. Sau khi chạy

- Lưu model và evaluation report.
- Tạo manifest hoàn chỉnh.
- Tính checksum cho artifact.
- Xác minh model có thể load trong environment đã ghi.
- Kiểm tra metric được gắn đúng split.
- Đánh dấu run thành công/thất bại/đã hủy.
- Không sửa metadata lịch sử mà không tạo revision.

### 15.4. Re-run và compare

Khi chạy lại, giữ các version đầu vào giống nhau nếu mục tiêu là kiểm tra repeatability. Nếu cố ý thay data, labels, code hoặc config, tạo run mới và chỉ ra thành phần đã thay đổi.

So sánh hai run nên hiển thị:

- Data/label/split versions.
- Code commit và config diff.
- Environment diff.
- Random seeds.
- Metrics và sai khác.
- Thời gian, tài nguyên và artifacts.

Không kết luận model mới tốt hơn nếu dữ liệu hoặc test split đã thay đổi mà chưa có thiết kế so sánh phù hợp.

## 16. Quản lý thay đổi và lineage khi dữ liệu được cập nhật

### 16.1. Dữ liệu tăng theo thời gian

Với dữ liệu streaming hoặc cập nhật hàng ngày, có thể tạo snapshot theo partition/time window. Mỗi run cần chỉ ra partition nào được dùng và watermark/cutoff tại thời điểm tạo snapshot.

### 16.2. Backfill và late-arriving data

Khi nguồn cập nhật hồi tố, snapshot mới có thể khác snapshot cũ dù cùng khoảng ngày. Ghi rõ backfill time, source revision và logic deduplication.

### 16.3. Feature pipeline version

Version hóa code tạo feature và metadata của feature:

- Tên và định nghĩa.
- Đơn vị.
- Nguồn.
- Cửa sổ thời gian.
- Quy tắc missing.
- Point-in-time availability.
- Version transform.

Thay đổi định nghĩa feature cần version mới, ngay cả khi tên cột không đổi.

### 16.4. Label correction

Khi nhãn được sửa, tạo label version mới và xác định run nào bị ảnh hưởng. Không cập nhật model report cũ để giả vờ nó đã được train trên nhãn mới.

### 16.5. Deprecation và retention

Không xóa version dữ liệu đang được model hoặc báo cáo tham chiếu. Nếu cần xóa theo chính sách retention/privacy, giữ metadata audit được phép và đánh dấu artifact không còn khả dụng; ghi rõ giới hạn tái lập.

## 17. Bảo mật, quyền truy cập và quản trị dữ liệu

Tái lập không có nghĩa mọi người phải được truy cập mọi dữ liệu. Quản lý version phải đi cùng chính sách bảo mật.

### 17.1. Phân quyền

- Giới hạn quyền đọc raw data theo vai trò.
- Giới hạn quyền ghi/xóa snapshot.
- Dùng service identity cho pipeline.
- Tách quyền tạo version và quyền phê duyệt.
- Audit truy cập và thay đổi.

### 17.2. PII và dữ liệu nhạy cảm

Không commit PII, secret hoặc bản ghi nhạy cảm vào Git. Manifest nên dùng sample ID giả danh và URI có kiểm soát. Hash của dữ liệu nhạy cảm cũng có thể tiết lộ thông tin trong một số trường hợp, nhất là khi không gian giá trị nhỏ; không công khai checksum thay cho chính sách bảo vệ dữ liệu.

### 17.3. Encryption và retention

Lưu artifact trong storage có encryption phù hợp, kiểm soát key và retention. Backup cũng cần được quản lý version và quyền truy cập.

### 17.4. Reproducibility có giới hạn

Nếu dữ liệu bị xóa theo yêu cầu pháp lý hoặc quyền riêng tư, có thể không thể tái tạo chính xác một run cũ. Cần ghi rõ dữ liệu đã bị xóa, phạm vi còn lại và lý do; không giữ lại bản sao trái chính sách chỉ để bảo đảm reproducibility.

## 18. Kiểm tra và khôi phục một experiment

### 18.1. Checklist xác minh run

Khi nhận một model artifact cần kiểm chứng:

1. Đọc manifest và kiểm tra schema/version của manifest.
2. Xác minh dataset/label/split versions còn tồn tại.
3. Tải đúng snapshot và kiểm tra hash.
4. Checkout đúng code commit.
5. Dựng environment từ lockfile hoặc image digest.
6. Nạp resolved config.
7. Kiểm tra split sample IDs và schema.
8. Chạy pipeline theo command đã ghi.
9. So sánh metric, prediction và model artifact theo tiêu chí đã định.

Nếu thiếu một dependency quan trọng, đánh dấu run là không thể tái lập đầy đủ; không tự suy đoán version từ tên file.

### 18.2. Phân loại sai khác

| Quan sát | Nguyên nhân có thể | Việc cần kiểm tra |
| --- | --- | --- |
| Dataset hash khác | File bị cập nhật hoặc serialize khác | Dataset version, byte content, canonicalization |
| Row count khác | Filter/query/schema hoặc source snapshot đổi | Query revision, partition, dedup |
| Label distribution khác | Guideline hoặc label corrections | Label version, class mapping |
| Split IDs khác | Seed, order, splitter hoặc dataset đổi | Split manifest và sample IDs |
| Metric khác lớn | Code/config/data/environment thay đổi | Diff toàn bộ manifest |
| Metric khác nhỏ | Nondeterminism hoặc sai khác số học | Seed, threads, hardware, tolerance |
| Model không load | Dependency/serialization mismatch | Python/package versions và artifact |
| URI không truy cập | Remote storage/permission/retention | Credential reference và object version |

### 18.3. Exact reproduction và tolerance

Định nghĩa trước:

- Có yêu cầu hash model giống tuyệt đối không?
- Metric có thể sai khác tối đa bao nhiêu?
- Dự đoán xác suất có cần gần nhau theo tolerance?
- Có chấp nhận cùng xu hướng và kết luận dù artifact byte khác?

Với GPU/parallel computation, metric-level reproducibility thường thực tế hơn byte-level. Tuy nhiên, trong một số ứng dụng kiểm soát nghiêm ngặt, yêu cầu bitwise deterministic có thể cần thiết.

### 18.4. Lưu log lỗi và retry

Retry phải tạo attempt ID hoặc log riêng. Không ghi đè log của lần chạy lỗi; nếu lần chạy sau thành công, liên kết attempt thành công với các attempt trước và ghi lý do retry.

### 18.5. Không sửa lịch sử để khớp kết quả

Nếu phát hiện config đã lưu không khớp command thực tế, tạo correction record và đánh dấu run metadata có sai lệch. Không chỉnh manifest cũ để làm cho kết quả có vẻ tái lập được.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ lưu model file | Không biết model được tạo từ dữ liệu/code/config nào | Lưu manifest và lineage |
| Dùng tên file latest | Nội dung có thể bị ghi đè | Dùng version ID bất biến và hash |
| Chỉ lưu random seed | Không tái tạo được dữ liệu, split hoặc môi trường đã thay đổi | Version hóa toàn bộ đầu vào |
| Dùng branch name thay commit | Branch có thể trỏ tới commit mới | Lưu commit hash đầy đủ |
| Không ghi working tree dirty | Code chạy thực tế khác commit tham chiếu | Commit trước khi chạy hoặc lưu patch |
| Lưu config mẫu thay config resolved | Default/biến môi trường có thể khác | Lưu config resolved đã dùng |
| Sửa nhãn mà không tạo label version | Không biết run cũ dùng nhãn nào | Lưu label snapshot, guideline và lịch sử |
| Gắn nhãn theo row position | Thứ tự dữ liệu đổi làm lệch nhãn | Dùng sample ID ổn định |
| Chỉ lưu timestamp cho snapshot | Nguồn có thể backfill và thay nội dung | Dùng snapshot/object version và checksum |
| Đưa dữ liệu lớn vào Git | Repository nặng và khó clone | Dùng DVC, LFS hoặc object storage phù hợp |
| Chỉ hash file nhưng không lưu lineage | Biết file có đổi nhưng không biết nguồn gốc | Kết hợp hash với source/query/build revision |
| Coi hash là chứng minh dữ liệu đúng | Hash không kiểm tra semantics hoặc bias | Kiểm tra schema, nhãn, quality và lineage |
| Không version schema/feature definition | Cùng tên cột nhưng ý nghĩa khác | Version data contract và feature pipeline |
| Chỉ lưu seed mà không lưu split IDs | Thư viện/order đổi có thể tạo split khác | Lưu sample IDs hoặc split artifact |
| Dùng test metric như validation | Test bị rò rỉ vào model selection | Ghi rõ split role và khóa test |
| Không pin dependency | Lần chạy sau dùng package khác | Lockfile/container digest |
| Nghĩ container bảo đảm mọi thứ | Data, secret, GPU driver vẫn có thể khác | Ghi runtime, mounts, hardware và permissions |
| Không lưu failed attempts | Khó audit và hiểu retry | Lưu attempt ID, log và trạng thái |
| Chia sẻ manifest chứa PII/secret | Rò rỉ thông tin | Dùng ID giả danh, secret references và access control |
| Giữ dữ liệu trái retention để tái lập | Vi phạm chính sách/quyền riêng tư | Tuân thủ retention và ghi rõ giới hạn |

## 20. Bài tập tự luyện

### Bài 1 — Thành phần của một experiment

Một nhóm lưu model.pkl, metric F1 và random seed. Sau sáu tháng, họ không thể dựng lại kết quả.

a. Liệt kê ít nhất sáu thành phần còn thiếu.

b. Vì sao seed không đủ?

c. Đề xuất manifest tối thiểu.

### Bài 2 — Data version và hash

Một CSV được sắp xếp lại thứ tự hàng nhưng giá trị từng hàng không đổi.

a. SHA-256 byte-level có thể thay đổi không?

b. Nếu muốn so sánh tập bản ghi logic, cần định nghĩa những gì?

c. Vì sao canonicalization cũng cần version?

### Bài 3 — Label version

Guideline gán nhãn được sửa từ v1 sang v2, mở rộng định nghĩa lớp dương. Dataset feature không đổi.

a. Vì sao đây vẫn là dataset/label version mới?

b. Cần lưu những metadata nào?

c. Có thể so sánh metric của hai model trực tiếp không?

### Bài 4 — Code version

Một run ghi branch main nhưng không ghi commit ID. Branch đã nhận thêm 20 commit.

a. Vì sao không thể xác định code snapshot ban đầu?

b. Cần ghi những Git metadata nào?

c. Xử lý thế nào nếu working tree dirty?

### Bài 5 — Config resolved

Một config chỉ ghi solver và C cho logistic regression. max_iter và class_weight dùng default.

a. Vì sao lần chạy sau có thể khác?

b. Nên lưu config nào?

c. Cần version hóa schema config không?

### Bài 6 — Split reproducibility

Dataset có nhiều giao dịch của cùng khách hàng. Nhóm chỉ lưu random seed và dùng random row split.

a. Có rủi ro gì?

b. Cần dùng split strategy nào nếu mục tiêu là khách hàng mới?

c. Nên lưu sample IDs hay row indices?

### Bài 7 — Environment

Một experiment được chạy với scikit-learn version A. Người khác cài package mới nhất và metric khác.

a. Những yếu tố môi trường nào cần lưu?

b. Lockfile/container giúp gì?

c. Vì sao container chưa chắc bảo đảm bitwise deterministic?

### Bài 8 — Manifest và lineage

Một model registry có model version 12 nhưng không liên kết dataset hoặc label version.

a. Những câu hỏi nào không thể trả lời?

b. Bổ sung lineage nào?

c. Vì sao model version không thay thế experiment run ID?

### Bài 9 — Tái lập có giới hạn

Một dataset snapshot cũ phải bị xóa theo chính sách retention, nhưng model artifact vẫn còn.

a. Có nên giữ bản sao dữ liệu trái chính sách để tái lập không?

b. Cần ghi lại gì trong manifest/audit?

c. Có thể tái lập ở mức nào nếu dữ liệu không còn?

### Gợi ý tự đối chiếu

1. (a) Dataset/label/split versions, code commit, config resolved, environment, preprocessing, metric protocol, artifacts. (b) Seed không khôi phục nội dung và thứ tự dữ liệu, dependency hay nhãn. (c) Tạo run manifest liên kết tất cả ID/hash/URI.
2. (a) Có, vì byte order thay đổi. (b) Định nghĩa encoding, cột, sort key ổn định, missing, duplicate và timestamp. (c) Vì thay đổi quy tắc canonicalization làm thay đổi hash logic.
3. (a) Target semantics thay đổi. (b) Label version, guideline, mapping, timestamp, adjudication và sample IDs. (c) Chỉ khi đánh giá cùng label definition hoặc có mapping/analysis tương đương.
4. (a) Branch là tham chiếu di động. (b) Repository, commit hash, branch/tag, dirty state và patch/submodule. (c) Commit thay đổi hoặc lưu patch/diff cùng run và đánh dấu dirty.
5. (a) Default và hành vi package có thể đổi. (b) Lưu config resolved đầy đủ cùng raw config. (c) Có; validate schema version để diễn giải trường và default.
6. (a) Cùng khách hàng có thể xuất hiện cả train và validation/test. (b) Group split theo customer ID. (c) Sample IDs ổn định, gắn với dataset version; row indices chỉ dùng khi thứ tự snapshot được cố định.
7. (a) Python, package, OS, CPU/GPU, CUDA/driver, container, locale. (b) Khóa dependency graph và runtime image. (c) GPU kernels, đa luồng và phần cứng có thể tạo khác biệt số học.
8. (a) Không biết model dùng dữ liệu/nhãn/code/config nào. (b) Liên kết run ID, dataset/label/split versions, commit, config, environment và artifacts. (c) Model version là output registry; run ID xác định lần huấn luyện cụ thể.
9. (a) Không. (b) Ghi deletion event, lý do, phạm vi, retention policy và artifact còn lại. (c) Có thể tái lập code/config/environment và kiểm tra metadata, nhưng không tái tạo đầy đủ data-level run nếu snapshot không còn.

## 21. Checklist quản lý phiên bản thực nghiệm

- [ ] Dataset có ID/version bất biến và snapshot có thể truy xuất?
- [ ] Schema, đơn vị, row count và source/build revision được ghi lại?
- [ ] Label set có version, guideline và class mapping?
- [ ] Nhãn gắn với sample ID ổn định?
- [ ] Code commit hash đầy đủ được lưu?
- [ ] Working tree sạch hoặc patch/dirty state được ghi lại?
- [ ] Config resolved và config schema version được lưu?
- [ ] Dependency lockfile/container digest được lưu?
- [ ] Runtime/hardware metadata quan trọng được ghi?
- [ ] Split strategy, seed và split IDs được lưu?
- [ ] Group/time boundary được xác minh?
- [ ] Hash/checksum được tính và xác minh trước run?
- [ ] Manifest liên kết data, labels, code, config, environment, split và artifacts?
- [ ] Run ID và experiment ID được phân biệt?
- [ ] Metrics được gắn đúng train/validation/test role?
- [ ] Model, report, logs và predictions có URI/version/hash?
- [ ] Failed attempts và retry có lịch sử riêng?
- [ ] Secrets/PII không bị ghi vào Git hoặc manifest?
- [ ] Retention và access control được tuân thủ?
- [ ] Một người khác có thể truy xuất và chạy lại theo hướng dẫn?

## 22. Tổng kết

Tái lập thực nghiệm cần quản lý đồng thời phiên bản dữ liệu, nhãn, mã nguồn, cấu hình, môi trường và split. Dataset version xác định tập bản ghi/schema; label version xác định ý nghĩa target; Git commit xác định code snapshot; config resolved ghi lựa chọn thực tế; environment lockfile/container ghi dependency; split manifest xác định các mẫu thuộc từng tập.

Checksum giúp kiểm tra tính toàn vẹn byte-level nhưng không chứng minh dữ liệu đúng về ngữ nghĩa hoặc không có bias. Manifest và lineage liên kết các thành phần thành một bản ghi run có thể truy xuất. Experiment tracking lưu parameters, metrics và artifacts, nhưng vẫn cần data storage/versioning bất biến và quyền truy cập phù hợp.

Một workflow đáng tin tạo snapshot trước khi chạy, lưu code/config/environment/split, ghi run ID, log kết quả, tạo manifest và xác minh artifact. Nếu dữ liệu hoặc nhãn thay đổi, tạo version mới; không sửa lịch sử của run cũ. Reproducibility cũng phải tôn trọng quyền riêng tư, retention và bảo mật.

**Một thực nghiệm có thể tái lập khi người khác xác định được chính xác đầu vào, quy trình, môi trường và đầu ra của nó, rồi kiểm tra hoặc dựng lại kết quả trong các điều kiện được mô tả rõ ràng.**
