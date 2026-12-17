# Phân biệt checkpoint thử nghiệm với artifact được phê duyệt để sử dụng

## Mục tiêu học tập

Trong chương **Tái lập thực nghiệm** của module **AI_MACHINE_LEARNING**, một lần huấn luyện thường tạo ra nhiều tệp và nhiều phiên bản trạng thái: checkpoint theo epoch, checkpoint tốt nhất, checkpoint gần nhất, trọng số xuất khẩu, cấu hình inference và báo cáo đánh giá. Các tệp này có thể trông giống nhau nhưng phục vụ những mục đích khác nhau.

**Checkpoint thử nghiệm** lưu trạng thái của một lần chạy để có thể tiếp tục huấn luyện, kiểm tra hoặc phân tích. **Artifact được phê duyệt để sử dụng** là gói mô hình đã được chọn, đóng gói, kiểm tra, truy xuất nguồn gốc và phê duyệt cho một mục đích, phạm vi và môi trường cụ thể.

Không thể xem một checkpoint có metric cao là artifact đã sẵn sàng sử dụng. Kết quả tốt trong một lần chạy chưa chứng minh rằng gói inference đầy đủ, dữ liệu đầu vào tương thích, quy trình có thể tái lập, quyền sử dụng hợp lệ hoặc các kiểm soát triển khai đã được đáp ứng.

Sau bài học, bạn có thể:

1. Phân biệt checkpoint phục vụ khôi phục training với artifact phục vụ inference.
2. Xác định dữ liệu trạng thái cần lưu trong checkpoint để tiếp tục một lần chạy.
3. Xác định thành phần cần có trong gói artifact có thể triển khai.
4. Giải thích vì sao checkpoint tốt nhất không tự động được phê duyệt.
5. Mô tả vòng đời từ experiment run đến candidate, approval và release.
6. Thiết kế manifest chứa model version, data lineage, code version và checksum.
7. Phân biệt tính toàn vẹn bằng hash với tính xác thực bằng chữ ký số.
8. Xây dựng quy trình kiểm tra trước khi phê duyệt artifact.
9. Giải thích các mức độ tái lập: bitwise, computational, statistical và operational.
10. Lưu checkpoint và xuất inference artifact bằng Python/PyTorch.
11. Quản lý registry, quyền truy cập, phiên bản và rollback.
12. Lập checklist để xác định một artifact đã đủ bằng chứng sử dụng hay chưa.

**Nguyên tắc:** Checkpoint là bằng chứng về trạng thái của một lần thực nghiệm. Artifact được phê duyệt là một sản phẩm kỹ thuật có mục đích sử dụng, hợp đồng đầu vào/đầu ra, bằng chứng kiểm tra, nguồn gốc và quyết định phê duyệt được ghi nhận.

## 1. Hai loại tệp, hai mục đích khác nhau

### 1.1. Checkpoint thử nghiệm là gì?

Checkpoint là bản lưu trạng thái của một lần chạy tại một thời điểm. Trong học máy, checkpoint thường được tạo sau một số epoch, một số bước tối ưu hoặc khi metric đạt mức tốt nhất đến thời điểm hiện tại.

Checkpoint có thể chứa:

- Trọng số mô hình tại thời điểm lưu.
- Trạng thái optimizer, ví dụ momentum hoặc moment estimates.
- Trạng thái learning-rate scheduler.
- Epoch và global step.
- Trạng thái mixed-precision scaler.
- Cấu hình thí nghiệm.
- Random number generator states.
- Trạng thái sampler hoặc vị trí đọc dữ liệu, nếu framework hỗ trợ.
- Metric tại thời điểm lưu.
- Run ID, data version và code revision.

Mục tiêu chính là tiếp tục hoặc kiểm tra thực nghiệm. Ví dụ, nếu một job huấn luyện bị gián đoạn, checkpoint gần nhất có thể giúp tiếp tục từ trạng thái đã lưu thay vì huấn luyện lại từ đầu.

Checkpoint cũng có thể được dùng để so sánh các thời điểm trong training, phân tích overfitting hoặc xác định epoch tốt nhất theo validation. Việc lưu checkpoint không đồng nghĩa rằng mô hình ở thời điểm đó đã vượt qua quy trình phê duyệt.

### 1.2. Artifact được phê duyệt để sử dụng là gì?

Artifact được phê duyệt là gói có thể được một hệ thống downstream hoặc một nhóm vận hành sử dụng trong phạm vi đã xác định. Gói này cần đủ thông tin để nạp mô hình và thực hiện inference đúng hợp đồng.

Tùy bài toán, artifact có thể bao gồm:

- Trọng số đã chọn.
- Định nghĩa kiến trúc hoặc package chứa model code tương thích.
- Preprocessing đã được fit và cấu hình biến đổi.
- Feature schema hoặc tokenizer/vocabulary.
- Label mapping và output schema.
- Calibration và decision threshold nếu có.
- Cấu hình inference.
- Manifest và checksum.
- Model version, data version và training run ID.
- Báo cáo đánh giá, giới hạn và intended use.
- Dependency lock hoặc môi trường runtime đã kiểm thử.
- License và quyền sử dụng thành phần.
- Approval record, chữ ký hoặc thông tin xác thực theo quy trình quản trị.

Artifact phải được kiểm tra trong bối cảnh sử dụng. Một gói chạy được trên máy của tác giả chưa chắc chạy đúng trong môi trường production hoặc tương thích với dữ liệu của hệ thống nhận.

### 1.3. Ví dụ dễ nhầm

Giả sử một mô hình phân loại ảnh có 40 epoch. Sau mỗi epoch, nhóm lưu một checkpoint. Checkpoint ở epoch 27 có validation F1 cao nhất.

Điều đó chỉ cho biết checkpoint ở epoch 27 đứng đầu theo metric và quy trình validation đang dùng. Trước khi sử dụng, nhóm còn phải xác nhận:

- Metric đó được tính trên validation hợp lệ, không rò rỉ test.
- Nhãn và preprocessing đúng phiên bản.
- Trọng số có thể nạp bằng inference code đã phát hành.
- Input shape, normalization và class mapping khớp.
- Kết quả ổn định trên các kiểm tra cần thiết.
- Các nhóm hoặc tình huống quan trọng đã được đánh giá.
- License và quyền sử dụng dữ liệu/model phù hợp.
- Artifact đã được người có thẩm quyền phê duyệt.

Nếu thiếu một bước quan trọng, checkpoint vẫn là kết quả thực nghiệm hoặc candidate, chưa phải artifact được phê duyệt.

## 2. Vòng đời từ experiment đến artifact

### 2.1. Các giai đoạn

Một quy trình thường có các giai đoạn:

1. **Experiment run:** chạy một cấu hình huấn luyện và ghi lại môi trường, dữ liệu, tham số.
2. **Checkpointing:** lưu trạng thái theo lịch hoặc theo điều kiện.
3. **Candidate selection:** chọn checkpoint hoặc run đáng để đánh giá sâu hơn.
4. **Validation:** kiểm tra chất lượng, tính tương thích, robustness, latency và các tiêu chí liên quan.
5. **Packaging:** đóng gói weights, preprocessing, schema, config, manifest và tài liệu.
6. **Approval:** ghi nhận bằng chứng, người phê duyệt, phạm vi và điều kiện sử dụng.
7. **Release:** đưa artifact bất biến vào registry hoặc kho phát hành.
8. **Deployment:** triển khai artifact đã phát hành vào môi trường được phép.
9. **Monitoring:** theo dõi hiệu năng, drift, lỗi và sự cố sau triển khai.

### 2.2. Sơ đồ trạng thái

~~~text
Experiment run
      |
      v
Training checkpoints
      |
      v
Candidate selection
      |
      v
Validation gates
      |
      +---- không đạt ----> Reject / revise / retrain
      |
      v
Package inference artifact
      |
      v
Approval review
      |
      +---- chưa duyệt ----> Candidate / Hold
      |
      v
Approved release
      |
      v
Deployment
      |
      v
Monitoring and incident review
      |
      +---- có vấn đề ----> Rollback / suspend / re-approve
~~~

Checkpoint có thể tồn tại ở nhiều giai đoạn training. Candidate có thể là một checkpoint được chọn để đánh giá. Artifact được phê duyệt chỉ xuất hiện sau khi gói phát hành đáp ứng các yêu cầu đã định nghĩa và có quyết định phê duyệt.

### 2.3. Không tự động chuyển trạng thái

Không nên đặt quy tắc kiểu “validation score cao nhất thì tự động chuyển thành production”. Một metric duy nhất không bao quát mọi yêu cầu.

Ví dụ, một checkpoint có F1 cao nhưng:
- Inference preprocessing khác preprocessing khi validation.
- Runtime thiếu một dependency.
- Model không đáp ứng latency.
- Hiệu năng giảm mạnh ở một nhóm quan trọng.
- License của một thành phần không cho phép mục đích sử dụng.
- Báo cáo không chỉ ra giới hạn của dữ liệu.

Khi đó, candidate chưa đủ điều kiện phê duyệt dù metric chính tốt.

## 3. So sánh checkpoint và approved artifact

| Khía cạnh | Experiment checkpoint | Artifact được phê duyệt |
| --- | --- | --- |
| Mục đích | Resume, debug, phân tích training | Inference hoặc sử dụng trong phạm vi đã duyệt |
| Thời điểm tạo | Trong quá trình chạy hoặc khi kết thúc run | Sau lựa chọn, validation và packaging |
| Trọng số | Trạng thái tại một epoch/step | Trọng số đã chọn và cố định |
| Optimizer state | Thường có để resume | Thường không cần cho inference |
| Scheduler/scaler | Có thể cần để resume | Thường không cần |
| RNG state | Có thể cần để tái lập tiếp tục | Không cần cho inference thông thường |
| Preprocessing | Có thể chỉ tham chiếu trong config run | Phải được đóng gói hoặc tham chiếu bất biến, tương thích |
| Input/output contract | Có thể chưa hoàn chỉnh | Phải được định nghĩa và kiểm thử |
| Validation evidence | Metric trong run | Bộ bằng chứng được chấp nhận theo tiêu chí release |
| Lineage | Nên có run ID và data/code version | Phải truy xuất được nguồn gốc đầy đủ |
| Approval | Không mặc định có | Có approval record theo phạm vi |
| Retention | Theo chính sách lưu thí nghiệm | Theo chính sách artifact/release |
| Deployment | Không dùng trực tiếp nếu chưa kiểm tra | Có thể triển khai sau khi release |
| Rollback | Dùng để khôi phục training | Dùng phiên bản artifact đã phát hành trước đó |

Một artifact đã phê duyệt vẫn có thể được lưu cùng các checkpoint nguồn để phục vụ audit hoặc tái lập. Hai loại tệp không loại trừ nhau; chúng có hợp đồng và vòng đời riêng.

## 4. Checkpoint cần lưu những gì?

### 4.1. Trạng thái mô hình

Ít nhất cần lưu trọng số và thông tin nhận diện kiến trúc. Với PyTorch, state_dict chứa các parameter và buffer của mô hình.

Chỉ lưu weights có thể đủ cho inference nếu kiến trúc, preprocessing và các thành phần còn lại đã được quản lý riêng. Nhưng chỉ weights thường không đủ để tiếp tục training đúng trạng thái.

### 4.2. Trạng thái optimizer

Optimizer có thể lưu:
- Momentum.
- Moving averages.
- Step counters.
- Các biến trạng thái khác phục vụ cập nhật gradient.

Nếu chỉ khôi phục model weights mà tạo optimizer mới, quá trình tiếp tục có thể không tương đương với việc tiếp tục từ trạng thái training cũ.

Ví dụ, Adam lưu các moment estimates. Khởi tạo Adam mới làm mất lịch sử cập nhật đó, dù weights vẫn được khôi phục.

### 4.3. Scheduler và mixed precision

Nếu learning rate thay đổi theo epoch hoặc step, cần lưu trạng thái scheduler để tiếp tục đúng lịch. Với mixed precision, scaler có thể điều chỉnh scale của gradient; nếu bỏ qua trạng thái này, quá trình resume có thể khác.

### 4.4. Tiến độ và dữ liệu

Nên lưu:
- Epoch và global step.
- Batch hoặc sampler position nếu có thể khôi phục.
- Data version và split version.
- Seed và RNG states.
- Cấu hình augmentation.
- Batch size, gradient accumulation và số worker.
- Các tham số ảnh hưởng đến thứ tự dữ liệu.

Lưu epoch không đảm bảo tiếp tục chính xác từ đúng batch trong epoch. Với distributed training, prefetching hoặc sampler tùy biến, việc khôi phục vị trí dữ liệu có thể cần cơ chế riêng.

### 4.5. Môi trường và nguồn gốc

Checkpoint nên được liên kết với:
- Run ID.
- Git commit hoặc source revision.
- Config đã resolve.
- Dataset version hoặc immutable snapshot ID.
- Phiên bản framework và thư viện chính.
- Hardware/runtime nếu có ảnh hưởng.
- Metric và thời điểm lưu.

Không nên chỉ ghi tên file **best.pt** mà thiếu thông tin để biết nó thuộc run nào, dùng dữ liệu nào và vì sao được xem là tốt nhất.

### 4.6. Checkpoint gần nhất và checkpoint tốt nhất

Hai khái niệm này khác nhau:

- **Latest checkpoint:** trạng thái gần nhất đã lưu, thường dùng để resume.
- **Best checkpoint:** trạng thái có metric tốt nhất theo tiêu chí validation đã chọn.

Latest checkpoint có thể nằm ở epoch 32, trong khi best checkpoint ở epoch 27. Nếu job bị ngắt, resume từ latest; nếu cần candidate để đánh giá, lấy best theo tiêu chí đã định nghĩa.

Cần ghi rõ metric, hướng maximize/minimize, validation split và tie-breaking rule khi chọn best checkpoint.

## 5. Artifact inference cần đóng gói những gì?

### 5.1. Weights và model code

Gói inference cần có weights cùng kiến trúc tương thích. Có thể:
- Cung cấp package model code được version hóa.
- Dùng định dạng mô hình portable được runtime hỗ trợ.
- Dùng một serving package có entrypoint rõ ràng.

Không nên phụ thuộc vào đường dẫn source code cá nhân hoặc class chỉ tồn tại trong notebook của người huấn luyện.

### 5.2. Preprocessing và feature contract

Đây là phần rất dễ bị bỏ quên.

Ví dụ, mô hình được huấn luyện trên dữ liệu đã:
- Chuẩn hóa bằng mean/std cụ thể.
- Impute missing values theo thống kê fit trên train.
- Mã hóa category bằng mapping cố định.
- Chuyển văn bản bằng tokenizer và vocabulary cụ thể.
- Sắp xếp feature theo một thứ tự xác định.

Nếu inference dùng cách xử lý khác, model weights có thể nạp thành công nhưng dự đoán sai.

Artifact cần lưu hoặc tham chiếu bất biến:
- Preprocessing code/version.
- Fitted transformer parameters.
- Feature names và order.
- Dtype, shape và đơn vị.
- Quy tắc missing values.
- Tokenizer/vocabulary.
- Label mapping.
- Các quy tắc post-processing.

### 5.3. Output contract và decision policy

Cần xác định output của model là:
- Logits.
- Probability.
- Class label.
- Embedding.
- Score hoặc ranking.

Nếu hệ thống dùng threshold, calibration hoặc policy rules, cần version hóa các thành phần đó riêng và ghi rõ mối liên hệ với model version.

Không nên nhúng threshold vào một nơi không được quản lý rồi giả định nó luôn đồng bộ với weights.

### 5.4. Manifest

Manifest là bản mô tả có cấu trúc về artifact. Nó giúp hệ thống biết đang nạp gì và người kiểm tra truy xuất nguồn gốc.

Các trường thường có:
- Artifact ID và version.
- Model name và task.
- Artifact format.
- Weight file và checksum.
- Model code version.
- Training run ID.
- Data snapshot/version.
- Feature schema và preprocessing version.
- Training configuration.
- Evaluation report references.
- Intended use và limitations.
- Dependency/runtime version.
- Approval status, approver và timestamp.

Manifest không thay thế nội dung artifact. Nó mô tả artifact và kết nối các bằng chứng liên quan.

### 5.5. Model card và tài liệu sử dụng

Tùy mức độ rủi ro, nên kèm tài liệu mô tả:
- Mục đích và nhóm người dùng dự kiến.
- Dữ liệu huấn luyện và phạm vi đại diện.
- Metric và cách đánh giá.
- Các giới hạn đã biết.
- Trường hợp không nên sử dụng.
- Hành vi khi thiếu dữ liệu hoặc input ngoài phân phối.
- Hướng dẫn inference và monitoring.
- Phiên bản và lịch sử thay đổi.

Một artifact có thể chạy được nhưng vẫn chưa đủ tài liệu để người dùng hiểu giới hạn và sử dụng đúng.

## 6. Approval là một quyết định có phạm vi

### 6.1. Phê duyệt cho mục đích cụ thể

“Approved” không có nghĩa mô hình phù hợp với mọi tình huống. Approval nên xác định:

- Mục đích sử dụng.
- Người dùng hoặc nhóm người dùng.
- Loại dữ liệu đầu vào.
- Khu vực hoặc môi trường triển khai.
- Hành động được phép dựa trên output.
- Các giới hạn và ngoại lệ.
- Ngày phê duyệt và thời điểm cần review lại.
- Người hoặc bộ phận chịu trách nhiệm.

Ví dụ, một mô hình có thể được duyệt để hỗ trợ nhân viên ưu tiên xem xét hồ sơ, nhưng chưa được duyệt để tự động từ chối hồ sơ.

### 6.2. Bằng chứng cần có

Approval record có thể tham chiếu:
- Evaluation report.
- Data quality report.
- Subgroup/fairness analysis khi phù hợp.
- Robustness và stress test.
- Security scan.
- License review.
- Latency/load test.
- Input/output contract test.
- Risk assessment.
- Monitoring và rollback plan.

Không phải mọi artifact đều cần cùng một bộ kiểm tra. Mức kiểm tra phải tương xứng với mục đích và hậu quả nếu hệ thống sai.

### 6.3. Ai phê duyệt?

Vai trò có thể gồm:
- Chủ sở hữu nghiệp vụ xác nhận mục tiêu và phạm vi.
- Nhóm ML xác nhận model và evaluation.
- Nhóm platform xác nhận runtime, security và vận hành.
- Nhóm governance/risk/privacy/legal tham gia khi bối cảnh yêu cầu.
- Người có thẩm quyền release xác nhận quyết định cuối.

Một người tạo checkpoint không nên tự động là người duy nhất xác nhận mọi khía cạnh sử dụng.

### 6.4. Khi nào approval hết hiệu lực hoặc cần review?

Cần xem xét lại khi:
- Thay weights hoặc kiến trúc.
- Thay preprocessing hoặc feature schema.
- Thay data source hoặc intended population.
- Thay threshold hoặc policy.
- Nâng phiên bản runtime có thể ảnh hưởng kết quả.
- Có drift hoặc incident.
- Có thay đổi license hoặc điều kiện nhà cung cấp.
- Mục đích sử dụng thay đổi.

Một thay đổi nhỏ trong code cũng có thể làm thay đổi hành vi inference. Vì vậy, phải xác định thay đổi nào cần chạy lại kiểm thử và approval.

## 7. Tái lập thực nghiệm có những mức độ nào?

### 7.1. Bitwise reproducibility

Kết quả được tái tạo giống hệt ở mức bit. Điều này thường khó bảo đảm trên mọi phần cứng và runtime vì:
- Thứ tự phép toán song song.
- Kernel GPU khác nhau.
- Thư viện toán học khác phiên bản.
- Nondeterministic operators.
- Khác biệt driver hoặc hardware.

Bitwise reproducibility hữu ích trong môi trường được kiểm soát, nhưng không phải lúc nào cũng là điều kiện thực tế.

### 7.2. Computational reproducibility

Có thể chạy lại cùng code, dữ liệu, cấu hình và môi trường tương đương để tạo kết quả gần như giống nhau trong một mức sai số đã xác định.

Cần lưu:
- Source revision.
- Data snapshot.
- Resolved configuration.
- Dependency lock.
- Runtime/container.
- Seed và deterministic settings.
- Hardware metadata khi liên quan.

### 7.3. Statistical reproducibility

Khi huấn luyện có tính ngẫu nhiên, các lần chạy có thể không giống hệt nhau. Ta quan tâm phân phối kết quả qua nhiều seed hoặc lần chạy.

Ví dụ, thay vì yêu cầu F1 đúng bằng 0,9123 ở mọi lần, có thể đặt tiêu chí:
- Mean và standard deviation qua nhiều seed.
- Khoảng tin cậy.
- Chênh lệch so với baseline.
- Tính ổn định theo nhóm hoặc thời gian.

### 7.4. Operational reproducibility

Artifact đã đóng gói có thể được nạp và tạo output đúng hợp đồng trong môi trường mục tiêu. Điều này bao gồm:
- Dependency tương thích.
- Preprocessing đúng.
- Schema đầu vào đúng.
- Runtime và resource đủ.
- Kết quả qua smoke test.
- Logging và monitoring hoạt động.

Một training run có thể tái lập nhưng artifact inference vẫn lỗi nếu thiếu tokenizer hoặc dùng sai feature order.

### 7.5. Reproducibility không chỉ là random seed

Seed là một phần của khả năng tái lập. Chỉ ghi **random_state=42** không đảm bảo tái tạo được kết quả nếu:
- Data snapshot đã thay đổi.
- Train/validation split khác.
- Code đã sửa.
- Thư viện thay đổi.
- Sampler không được khôi phục.
- Preprocessing được fit lại trên dữ liệu khác.
- Hardware/runtime thay đổi.

Nên ghi cả những yếu tố ảnh hưởng đến kết quả và xác định mức tái lập cần đạt.

## 8. Quy trình chuyển checkpoint thành artifact

### 8.1. Bước 1: Chọn candidate có căn cứ

Xác định quy tắc chọn trước khi nhìn kết quả:
- Metric chính.
- Hướng tối ưu.
- Validation protocol.
- Cách xử lý metric hòa.
- Ràng buộc latency hoặc memory.
- Các điều kiện không được vi phạm.

Không chọn checkpoint chỉ vì tên là **best.pt**. Cần biết best theo metric nào, trên split nào và ở lần chạy nào.

### 8.2. Bước 2: Khóa nguồn gốc

Ghi lại:
- Run ID.
- Checkpoint digest.
- Model code commit.
- Dataset snapshot.
- Config đã resolve.
- Environment.
- Evaluation report version.

Nếu không xác định được checkpoint xuất phát từ run nào hoặc dữ liệu nào, việc phê duyệt sẽ thiếu bằng chứng.

### 8.3. Bước 3: Export inference package

Tạo gói chỉ chứa thành phần cần cho inference và kiểm tra:
- Weights đã chọn.
- Model code hoặc định dạng portable.
- Preprocessing.
- Schema.
- Label mapping.
- Threshold/calibration nếu dùng.
- Manifest.
- Dependency/runtime declaration.

Không cần mang optimizer state vào inference bundle trừ khi có một use case cụ thể yêu cầu.

### 8.4. Bước 4: Chạy validation gates

Một bộ gate có thể gồm:

| Gate | Câu hỏi |
| --- | --- |
| Integrity | File có đầy đủ, đúng checksum và không hỏng? |
| Compatibility | Model có nạp được trong runtime mục tiêu? |
| Contract | Input/output schema có đúng? |
| Functional | Inference có hoạt động với các trường hợp đại diện? |
| Quality | Metric có đạt tiêu chí đã thống nhất? |
| Robustness | Thiếu dữ liệu, giá trị biên và input bất thường được xử lý ra sao? |
| Fairness/reliability | Các nhóm hoặc tình huống quan trọng có vấn đề không? |
| Performance | Latency, throughput và memory có đáp ứng? |
| Security | Artifact và dependency có nguồn gốc đáng tin? |
| Governance | License, tài liệu, approval và intended use đã rõ? |

### 8.5. Bước 5: Phê duyệt và phát hành

Sau khi gates đạt:
- Ghi approval record.
- Tính digest của toàn bộ package.
- Ký artifact hoặc manifest nếu quy trình yêu cầu.
- Đưa vào registry/kho phát hành.
- Gắn release version bất biến.
- Cấp quyền đọc cho môi trường được phép.

### 8.6. Bước 6: Triển khai và theo dõi

Trước khi phục vụ toàn bộ traffic, có thể dùng:
- Offline replay.
- Shadow deployment.
- Canary.
- Rollout theo từng phần.
- Human review.

Theo dõi metric vận hành và metric chất lượng khi nhãn đã có. Nếu có sự cố, rollback về artifact đã phê duyệt trước đó, không lấy một checkpoint tùy ý làm bản dự phòng.

## 9. Ví dụ Python: lưu checkpoint để resume

Ví dụ dùng PyTorch. Checkpoint chứa model state, optimizer state và scheduler state cùng tiến độ. Các giá trị trong ví dụ được giữ ở dạng tensor và kiểu dữ liệu cơ bản để có thể dùng chế độ **weights_only=True** khi load trên phiên bản PyTorch hỗ trợ.

~~~python
from pathlib import Path
import os
import torch

def save_training_checkpoint(
    path,
    model,
    optimizer,
    scheduler,
    epoch,
    global_step,
    best_validation_score,
    run_metadata,
):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")

    checkpoint = {
        "format_version": 1,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "scheduler_state_dict": (
            scheduler.state_dict() if scheduler is not None else None
        ),
        "epoch": int(epoch),
        "global_step": int(global_step),
        "best_validation_score": float(best_validation_score),
        "run_metadata": run_metadata,
    }

    torch.save(checkpoint, temporary_path)
    os.replace(temporary_path, path)


def restore_training_checkpoint(
    path,
    model,
    optimizer,
    scheduler,
    device,
):
    checkpoint = torch.load(
        path,
        map_location=device,
        weights_only=True,
    )

    if checkpoint["format_version"] != 1:
        raise ValueError("Unsupported checkpoint format")

    model.load_state_dict(checkpoint["model_state_dict"])
    optimizer.load_state_dict(checkpoint["optimizer_state_dict"])

    if scheduler is not None:
        scheduler_state = checkpoint["scheduler_state_dict"]
        if scheduler_state is not None:
            scheduler.load_state_dict(scheduler_state)

    return {
        "start_epoch": checkpoint["epoch"] + 1,
        "global_step": checkpoint["global_step"],
        "best_validation_score": checkpoint["best_validation_score"],
        "run_metadata": checkpoint["run_metadata"],
    }
~~~

Các điểm cần lưu ý:

- **os.replace** giúp thay thế file đích sau khi file tạm đã được ghi trên cùng filesystem; đây là cách giảm nguy cơ nhìn thấy một checkpoint ghi dở. Với yêu cầu durability cao, cần bổ sung fsync và kiểm soát filesystem phù hợp.
- Chế độ **weights_only=True** chỉ phù hợp khi nội dung checkpoint nằm trong tập kiểu dữ liệu được phép. Nếu cần lưu RNG state hoặc object tùy biến, hãy serialize chúng theo định dạng an toàn, có schema rõ ràng; không tùy tiện load pickle từ nguồn không tin cậy.
- Ví dụ chưa khôi phục RNG state hoặc sampler position. Muốn resume gần tương đương hơn, cần lưu và khôi phục các trạng thái này bằng cách phù hợp với framework và data pipeline.
- Với distributed training, cần xác định checkpoint là trạng thái toàn cục hay theo từng rank.
- Checkpoint này phục vụ resume. Không nên đưa nguyên gói optimizer và training metadata vào serving runtime nếu không cần thiết.

### 9.1. Resume không có nghĩa là bắt đầu một run mới

Khi resume, cần giữ liên kết với run gốc hoặc tạo một continuation record trỏ về run gốc. Nếu thay đổi learning rate, data version hoặc model code khi tiếp tục, phải ghi nhận đó là một thay đổi trong lịch sử thí nghiệm.

Không nên ghi đè lineage để làm như thể toàn bộ quá trình là một lần chạy nguyên vẹn với cùng cấu hình.

## 10. Ví dụ Python: xuất inference artifact và manifest

Ví dụ sau giả định model architecture có thể được tạo từ code đã version hóa. Chỉ lưu state_dict và metadata cần cho inference.

~~~python
from pathlib import Path
import hashlib
import json
import torch

def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def export_inference_artifact(
    output_dir,
    model,
    model_name,
    artifact_version,
    run_id,
    data_version,
    code_commit,
    feature_schema_version,
    preprocessing_version,
    evaluation_report_uri,
):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    weights_path = output_dir / "model_state.pt"
    temporary_weights_path = output_dir / "model_state.pt.tmp"

    torch.save(model.state_dict(), temporary_weights_path)
    temporary_weights_path.replace(weights_path)

    manifest = {
        "artifact_id": f"{model_name}:{artifact_version}",
        "model_name": model_name,
        "artifact_version": artifact_version,
        "artifact_type": "inference",
        "weights_file": weights_path.name,
        "weights_sha256": sha256_file(weights_path),
        "training_run_id": run_id,
        "training_data_version": data_version,
        "training_code_commit": code_commit,
        "feature_schema_version": feature_schema_version,
        "preprocessing_version": preprocessing_version,
        "evaluation_report_uri": evaluation_report_uri,
        "intended_use": "Defined use case only; see approval record",
        "approval_status": "pending",
    }

    manifest_path = output_dir / "manifest.json"
    temporary_manifest_path = output_dir / "manifest.json.tmp"

    temporary_manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary_manifest_path.replace(manifest_path)

    return manifest_path
~~~

Manifest trên chỉ là ví dụ tối thiểu. Một package thực tế có thể cần:
- Model architecture/package version.
- Preprocessing parameters hoặc artifact URI bất biến.
- Input/output schema.
- Label mapping.
- Calibration/threshold.
- Runtime dependencies.
- Model card và risk assessment.
- Approval record tách biệt.
- Signature và package digest.

Trường **approval_status** trong ví dụ khởi tạo là **pending**. Không được đổi thành **approved** chỉ vì export hoàn tất.

### 10.1. Kiểm tra checksum trước khi load

~~~python
from pathlib import Path
import json
import torch

artifact_dir = Path("released/model-x/1.2.0")
manifest = json.loads(
    (artifact_dir / "manifest.json").read_text(encoding="utf-8")
)

weights_path = artifact_dir / manifest["weights_file"]
actual_digest = sha256_file(weights_path)

if actual_digest != manifest["weights_sha256"]:
    raise ValueError("Artifact weights checksum mismatch")

model = build_model_from_versioned_code()
state_dict = torch.load(
    weights_path,
    map_location="cpu",
    weights_only=True,
)
model.load_state_dict(state_dict)
model.eval()
~~~

Kiểm tra checksum phát hiện file khác với digest đã ghi. Nó không chứng minh ai tạo file hoặc file đến từ nguồn đáng tin. Nếu cần xác thực nguồn phát hành, cần chữ ký số hoặc cơ chế provenance được bảo vệ.

## 11. Manifest, lineage và provenance

### 11.1. Lineage phải nối được các thành phần

Một artifact tốt cần truy xuất được:

\[
\text{Data snapshot}
\rightarrow
\text{Training run}
\rightarrow
\text{Checkpoint}
\rightarrow
\text{Candidate}
\rightarrow
\text{Approved artifact}
\rightarrow
\text{Release}.
\]

Mỗi bước cần ID bất biến hoặc tham chiếu có thể xác minh. Không nên chỉ dựa vào tên file hoặc tag có thể bị đổi.

### 11.2. Manifest không phải toàn bộ provenance

Manifest mô tả một artifact. Provenance còn bao gồm:
- Ai tạo run.
- Quy trình nào tạo artifact.
- Dữ liệu và code nào được sử dụng.
- Công cụ/build process nào đã đóng gói.
- Kiểm tra nào đã chạy.
- Ai phê duyệt.
- Artifact được chuyển vào registry bằng cách nào.

Có thể lưu provenance trong hệ thống tracking hoặc registry và tham chiếu từ manifest. Điều quan trọng là liên kết phải bền vững và audit được.

### 11.3. Dùng digest thay cho tên file làm định danh nội dung

Tên **model-final.pt** có thể được ghi đè. SHA-256 digest giúp nhận diện nội dung cụ thể của file.

Tuy nhiên:
- Digest chỉ cho biết nội dung có khớp với digest đã biết hay không.
- Digest không chứng minh digest ban đầu được tạo bởi người có thẩm quyền.
- Digest của weights không bảo vệ các file khác trong package nếu không được bao phủ.

Có thể tạo digest cho từng file và digest tổng thể của package hoặc ký manifest chứa danh sách digest.

### 11.4. Tính bất biến

Sau khi artifact được phê duyệt, không chỉnh sửa trực tiếp file bên trong release. Nếu cần thay đổi:
1. Tạo artifact version mới.
2. Tính lại digest.
3. Chạy kiểm tra cần thiết.
4. Ghi approval mới hoặc approval amendment.
5. Phát hành phiên bản mới.

Không nên thay nội dung tại một URI production trong khi giữ nguyên version. Điều đó làm mất khả năng biết hệ thống đã chạy đúng artifact nào.

## 12. Artifact registry và quản lý trạng thái

### 12.1. Registry làm nhiệm vụ gì?

Model/artifact registry giúp:
- Lưu artifact và manifest.
- Quản lý version.
- Gắn lineage với experiment tracking.
- Lưu evaluation reports.
- Ghi approval và release history.
- Kiểm soát quyền truy cập.
- Tìm artifact theo model, task, version hoặc trạng thái.

Registry có thể là một sản phẩm chuyên dụng hoặc một quy trình nội bộ có kiểm soát. Dù dùng công cụ nào, trạng thái và bằng chứng phải rõ ràng.

### 12.2. Các trạng thái tham khảo

| Trạng thái | Ý nghĩa |
| --- | --- |
| Experiment | Run hoặc checkpoint đang phục vụ nghiên cứu |
| Candidate | Đã chọn để đánh giá sâu hơn |
| Validated | Đã qua các validation gates đã định nghĩa |
| Pending approval | Đủ hồ sơ để chờ người có thẩm quyền quyết định |
| Approved | Được chấp thuận trong phạm vi cụ thể |
| Released | Có version bất biến trong registry phát hành |
| Deployed | Đang được sử dụng trong môi trường xác định |
| Deprecated | Không khuyến nghị dùng cho luồng mới |
| Suspended | Tạm ngừng do rủi ro hoặc sự cố |
| Archived | Lưu trữ theo chính sách |

Các trạng thái có thể khác tên giữa các tổ chức. Điều quan trọng là không trộn lẫn “đã đánh giá”, “đã phê duyệt”, “đã phát hành” và “đang triển khai”.

### 12.3. Tag mutable và version immutable

Tag như **latest**, **champion** hoặc **production** thường là con trỏ có thể thay đổi. Nó hữu ích để tìm phiên bản hiện tại nhưng không nên là định danh duy nhất trong log inference.

Mỗi request hoặc deployment record nên ghi artifact version hoặc digest cụ thể. Khi tag được chuyển sang version mới, có thể truy ngược hệ thống trước đó đã dùng gì.

### 12.4. Version hóa các thành phần liên quan

Không chỉ model weights có version. Cần cân nhắc version cho:
- Feature schema.
- Preprocessing.
- Tokenizer.
- Label mapping.
- Calibration.
- Threshold/policy.
- Runtime package.
- Serving contract.

Nếu thay đổi một thành phần ảnh hưởng kết quả, phải đánh giá compatibility và xác định có cần approval lại hay không.

## 13. Bảo mật và an toàn của artifact

### 13.1. Không load artifact từ nguồn không tin cậy

Một số định dạng serialization có thể thực thi hành vi không mong muốn khi deserialize. Đặc biệt, các định dạng dựa trên pickle không nên được load từ nguồn không xác minh.

Thực hành an toàn:
- Chỉ lấy artifact từ registry hoặc nguồn đã xác thực.
- Dùng định dạng chỉ chứa tensor/primitive khi có thể.
- Bật chế độ load an toàn như **weights_only=True** khi framework hỗ trợ và nội dung phù hợp.
- Dùng định dạng tensor chuyên dụng như safetensors nếu tương thích.
- Không load toàn bộ Python object chỉ để lấy weights.
- Quét dependency và kiểm soát quyền ghi vào artifact store.

### 13.2. Hash và signature khác nhau

- **Hash/checksum:** phát hiện nội dung thay đổi so với digest đã biết.
- **Digital signature:** xác minh người hoặc hệ thống sở hữu khóa đã ký nội dung.
- **Access control:** giới hạn ai có thể đọc, ghi, approve hoặc release.
- **Audit log:** ghi lại ai thực hiện hành động nào và khi nào.

Các cơ chế này bổ sung cho nhau. Một hash không thay thế chữ ký; chữ ký không thay thế kiểm soát quyền truy cập.

### 13.3. Secrets và dữ liệu nhạy cảm

Không đưa vào checkpoint hoặc manifest:
- Password.
- API key.
- Access token.
- Private key.
- Thông tin cá nhân không cần thiết.
- Dữ liệu huấn luyện thô nếu không có lý do và kiểm soát phù hợp.

Checkpoint có thể chứa dữ liệu optimizer hoặc metadata nhạy cảm. Cần phân quyền và retention tương ứng, không xem checkpoint là file vô hại.

### 13.4. Kiểm soát nguồn ghi

Chỉ pipeline hoặc người được phép mới được ghi vào vùng release. Developer không nên có thể ghi đè trực tiếp artifact đã phê duyệt mà không tạo audit record.

Tách quyền:
- Tạo experiment.
- Đăng candidate.
- Phê duyệt.
- Phát hành.
- Triển khai.
- Thu hồi hoặc archive.

Phân tách trách nhiệm giúp giảm rủi ro nhầm lẫn hoặc thay thế artifact sau phê duyệt.

## 14. Kiểm tra tương thích và deployment

### 14.1. Input/output contract

Kiểm tra:
- Tên feature.
- Thứ tự feature.
- Kiểu dữ liệu.
- Shape.
- Đơn vị.
- Quy tắc null/missing.
- Giá trị category hợp lệ.
- Label mapping.
- Ý nghĩa và miền giá trị của output.

Một model có thể nạp thành công nhưng nhận feature sai thứ tự, dẫn đến kết quả không đúng mà không phát sinh exception.

### 14.2. Smoke test và golden test

**Smoke test** xác nhận artifact có thể nạp và chạy một inference đơn giản.

**Golden test** dùng một tập input cố định và kết quả tham chiếu hoặc tolerance đã xác định để phát hiện thay đổi ngoài dự kiến.

Không nên yêu cầu output bitwise giống nhau nếu runtime có nondeterminism. Hãy đặt tolerance và tiêu chí phù hợp với loại mô hình.

### 14.3. Performance test

Đo trong môi trường tương đương deployment:
- Cold-start latency.
- Warm latency.
- Throughput.
- Memory.
- Batch behavior.
- Concurrent requests.
- CPU/GPU utilization.
- Timeout và lỗi khi quá tải.

Một artifact vượt quality gate nhưng không đáp ứng latency hoặc resource constraints vẫn chưa sẵn sàng cho môi trường đó.

### 14.4. Canary và rollback

Có thể phát hành cho một phần nhỏ traffic trước, theo dõi lỗi và metric, rồi mới mở rộng. Cần có:
- Version hiện tại và version trước đó.
- Cách chuyển traffic về bản cũ.
- Điều kiện rollback.
- Kiểm tra compatibility dữ liệu.
- Kế hoạch xử lý request đang chạy.
- Log đủ để xác định version đã phục vụ.

Rollback nên trỏ về một artifact đã phê duyệt và còn tương thích. Không dùng checkpoint training làm rollback target nếu nó chưa trải qua release gates.

## 15. Retention và vòng đời lưu trữ

### 15.1. Không giữ mọi checkpoint vô thời hạn

Checkpoint có thể rất lớn. Nên xác định:
- Lưu latest checkpoint để resume.
- Lưu best checkpoint theo metric đã định nghĩa.
- Lưu checkpoint tại mốc quan trọng.
- Lưu các run được chọn làm bằng chứng.
- Xóa hoặc archive checkpoint còn lại theo retention policy.

Không xóa dữ liệu cần thiết để đáp ứng audit, nghiên cứu hoặc yêu cầu pháp lý.

### 15.2. Artifact release cần retention khác

Artifact đã phát hành có thể cần được giữ trong suốt thời gian có hệ thống phụ thuộc hoặc cần tái lập quyết định trước đây.

Lưu:
- Package bất biến.
- Manifest và digest.
- Approval record.
- Evaluation evidence.
- Release/deployment history.
- Incident và rollback record.

Khi ngừng dùng, chuyển trạng thái deprecated hoặc archived theo quy trình; không xóa âm thầm version từng được triển khai.

### 15.3. Xử lý artifact bị thu hồi

Nếu phát hiện artifact có lỗi nghiêm trọng:
1. Đánh dấu suspended hoặc revoked theo quy trình.
2. Ngăn triển khai mới.
3. Xác định deployment đang dùng digest đó.
4. Rollback hoặc chuyển sang phương án dự phòng.
5. Đánh giá quyết định đã phát sinh.
6. Lưu bằng chứng và thông tin sự cố.

Không chỉ đổi tag production rồi bỏ qua các môi trường còn dùng version cũ.

## 16. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Gọi best.pt là production model | Không biết best theo metric nào và đã được duyệt chưa | Gắn run ID, metric, candidate state và approval riêng |
| Chỉ lưu model weights | Không thể resume đúng hoặc thiếu preprocessing | Lưu checkpoint state đầy đủ; đóng gói inference contract |
| Đưa optimizer state vào serving không cần thiết | Package nặng và lộ metadata training | Tách training checkpoint khỏi inference artifact |
| Chọn checkpoint bằng test score | Test leakage và selection bias | Chọn bằng validation, giữ test cho đánh giá cuối |
| Thiếu data version | Không tái lập được nguồn dữ liệu | Ghi snapshot/version bất biến |
| Không lưu preprocessing | Inference khác training | Version hóa fitted preprocessing và schema |
| Dùng latest làm version duy nhất | Không truy vết được nội dung cũ | Log version/digest cụ thể |
| Ghi đè artifact sau approval | Mất tính bất biến và auditability | Phát hành version mới |
| Chỉ có checksum | Không xác minh được nguồn phát hành | Kết hợp signature, access control và audit log |
| Load pickle không tin cậy | Rủi ro thực thi mã khi deserialize | Dùng nguồn xác thực và định dạng an toàn |
| Seed giống nhau nhưng data khác | Kết quả vẫn khác | Pin data, code, environment và split |
| Cho rằng resume là bitwise reproducible | Bỏ qua sampler, RNG, hardware và nondeterminism | Xác định mức tái lập và lưu state cần thiết |
| Chỉ kiểm tra model load được | Có thể sai feature order hoặc output contract | Chạy contract, golden và integration tests |
| Approval không nêu intended use | Artifact bị dùng ngoài phạm vi | Ghi scope, restrictions và review triggers |
| Không giữ bản cũ | Không rollback được | Giữ release đã phê duyệt theo retention policy |

## 17. Bài tập tự kiểm tra

### Bài 1. Phân loại tệp

Một file chứa model weights, optimizer state, scheduler state, epoch và global step.

**Câu hỏi:** File này thường phục vụ mục đích nào?

**Tự đối chiếu:** Đây là training checkpoint, chủ yếu phục vụ resume hoặc phân tích training. Nó chưa tự động là inference artifact được phê duyệt.

### Bài 2. Checkpoint có metric tốt nhất

Một checkpoint có validation AUC cao nhất trong 30 epoch.

**Câu hỏi:** Có thể triển khai ngay không?

**Tự đối chiếu:** Chưa. Cần xác minh validation protocol, preprocessing, input/output contract, robustness, runtime, lineage, tài liệu và approval.

### Bài 3. Optimizer state

Bạn khôi phục model weights nhưng tạo optimizer Adam mới.

**Câu hỏi:** Quá trình có tương đương với resume đầy đủ không?

**Tự đối chiếu:** Không. Adam có moment estimates và step state. Khởi tạo mới làm mất trạng thái optimizer cũ.

### Bài 4. Latest và best

Latest checkpoint ở epoch 32; best validation checkpoint ở epoch 27.

**Câu hỏi:** Dùng file nào để resume sau khi job bị ngắt và file nào làm candidate?

**Tự đối chiếu:** Thường resume từ latest checkpoint; chọn best checkpoint làm candidate nếu tiêu chí chọn đã được xác định trước.

### Bài 5. Preprocessing mismatch

Validation dùng StandardScaler đã fit trên train, nhưng inference tạo scaler mới trên từng batch.

**Câu hỏi:** Điều gì có thể xảy ra?

**Tự đối chiếu:** Phân phối feature tại inference bị biến đổi khác validation, khiến output sai. Phải đóng gói fitted scaler hoặc một preprocessing artifact tương thích.

### Bài 6. Checksum và signature

Hai package có cùng SHA-256 digest với digest trong manifest.

**Câu hỏi:** Điều đó chứng minh package được phát hành bởi người có thẩm quyền không?

**Tự đối chiếu:** Không. Hash kiểm tra tính toàn vẹn so với digest đã biết. Cần signature và quy trình xác thực nguồn để xác nhận bên phát hành.

### Bài 7. Random seed

Một lần chạy dùng seed 42 nhưng không lưu dataset version và code commit.

**Câu hỏi:** Đã đủ để tái lập experiment chưa?

**Tự đối chiếu:** Chưa. Seed không xác định dữ liệu, code, split, dependency và môi trường.

### Bài 8. Approved scope

Một artifact được duyệt để hỗ trợ nhân viên xếp thứ tự hồ sơ.

**Câu hỏi:** Có thể tự động dùng artifact để từ chối hồ sơ không?

**Tự đối chiếu:** Không nếu mục đích từ chối nằm ngoài phạm vi phê duyệt. Cần đánh giá và approval mới cho intended use khác.

### Bài 9. Artifact registry

Tag production đã chuyển từ version 1.1 sang 1.2.

**Câu hỏi:** Log inference có nên chỉ lưu tag production không?

**Tự đối chiếu:** Không. Nên lưu version hoặc digest cụ thể đã xử lý request để truy vết sau khi tag thay đổi.

### Bài 10. Serialization an toàn

Một file model được gửi qua email từ nguồn không xác định và dùng pickle.

**Câu hỏi:** Có nên load trực tiếp để kiểm tra không?

**Tự đối chiếu:** Không. Cần xác minh nguồn, chữ ký hoặc digest tin cậy và dùng định dạng an toàn. Deserialize pickle không tin cậy có thể gây thực thi mã.

### Bài 11. Deployment rollback

Production đang chạy artifact version 2.0 nhưng xuất hiện lỗi input contract. Có một checkpoint training mới hơn chưa qua validation.

**Câu hỏi:** Nên rollback về checkpoint mới hay artifact release trước?

**Tự đối chiếu:** Dùng artifact release trước đã phê duyệt và còn tương thích. Checkpoint mới phải đi qua quy trình validation và approval trước khi sử dụng.

### Bài 12. Mức độ tái lập

Hai lần chạy dùng cùng config và data snapshot nhưng metric lệch nhẹ do GPU kernels không deterministic.

**Câu hỏi:** Có thể đánh giá khả năng tái lập bằng cách nào?

**Tự đối chiếu:** Xác định tolerance và tiêu chí statistical reproducibility; lưu runtime/hardware và kiểm tra phân phối kết quả qua nhiều seed hoặc lần chạy nếu cần.

## 18. Checklist phát hành artifact

### Trước khi chọn candidate

- [ ] Có experiment/run ID duy nhất.
- [ ] Có data snapshot/version.
- [ ] Có source commit và resolved config.
- [ ] Có validation protocol và metric chính.
- [ ] Quy tắc chọn checkpoint đã được xác định.
- [ ] Checkpoint có thể đọc và kiểm tra integrity.
- [ ] Biết rõ checkpoint là latest hay best.

### Trước khi đóng gói

- [ ] Chọn đúng weights và kiến trúc tương thích.
- [ ] Có fitted preprocessing hoặc tham chiếu bất biến.
- [ ] Có feature/input schema và output contract.
- [ ] Có tokenizer, vocabulary và label mapping nếu cần.
- [ ] Có calibration/threshold/policy version nếu dùng.
- [ ] Không đưa secrets hoặc dữ liệu không cần thiết vào package.
- [ ] Có manifest và lineage references.
- [ ] Có dependency/runtime declaration.

### Trước khi phê duyệt

- [ ] Integrity và checksum đã xác minh.
- [ ] Nạp model được trong runtime mục tiêu.
- [ ] Input/output contract tests đạt.
- [ ] Smoke/golden tests đạt trong tolerance đã định nghĩa.
- [ ] Quality và subgroup evaluation đạt tiêu chí.
- [ ] Robustness, missing input và error handling đã kiểm tra.
- [ ] Latency, throughput và memory đáp ứng.
- [ ] Security, license và data-use review hoàn tất khi cần.
- [ ] Intended use, limitations và restrictions được ghi rõ.
- [ ] Monitoring, incident response và rollback plan sẵn sàng.
- [ ] Approval record có người chịu trách nhiệm và phạm vi.

### Sau khi phát hành

- [ ] Artifact package bất biến.
- [ ] Version và digest được ghi vào registry.
- [ ] Signature/provenance được xác minh nếu quy trình yêu cầu.
- [ ] Deployment log ghi version/digest cụ thể.
- [ ] Bản release trước được giữ theo retention policy.
- [ ] Theo dõi drift, lỗi, latency và chất lượng.
- [ ] Có quy trình suspend, revoke và rollback.
- [ ] Thay đổi weights/config/schema tạo version mới và được đánh giá lại.

## Ghi nhớ

Checkpoint lưu trạng thái của một lần chạy, thường gồm weights, optimizer, scheduler, tiến độ và metadata để resume hoặc phân tích. Nó có thể là latest checkpoint hoặc best checkpoint theo validation, nhưng một kết quả tốt chưa chứng minh gói đó đã sẵn sàng sử dụng.

Artifact được phê duyệt là gói inference có weights, model code/format, preprocessing, schema, output contract, manifest, lineage, tài liệu, bằng chứng kiểm tra và approval record. Approval luôn gắn với intended use, nhóm người dùng, môi trường và giới hạn cụ thể.

Tái lập thực nghiệm cần nhiều hơn random seed: phải quản lý data snapshot, source commit, config, dependency, runtime và trạng thái ngẫu nhiên phù hợp. Checkpoint dùng để resume; inference artifact cần được export và kiểm tra riêng. Hash giúp kiểm tra tính toàn vẹn, signature giúp xác thực nguồn, còn access control và audit log bảo vệ quy trình phát hành.

Hãy chọn candidate theo validation protocol đã định nghĩa, đóng gói inference contract, chạy validation gates, ghi nhận approval rồi mới release. Sau triển khai, log version hoặc digest cụ thể, theo dõi hoạt động và giữ một release đã phê duyệt để rollback. Không đưa checkpoint chưa qua kiểm tra vào môi trường sử dụng chỉ vì nó có metric tốt nhất.

