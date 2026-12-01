# Training data minimization: tối thiểu hóa dữ liệu huấn luyện trong Analytics và AI

## 1. Training data minimization là gì?

**Training data minimization** là việc **xác định và chỉ sử dụng những dữ liệu thực sự cần thiết, phù hợp và có căn cứ cho mục tiêu huấn luyện/đánh giá một mô hình**, giảm lượng dữ liệu, số trường, mức chi tiết, thời gian lưu, số bản sao và số chủ thể được tiếp cận. Tối thiểu hóa không chỉ diễn ra tại bước chọn bảng để train: nó bắt đầu từ **nguồn dữ liệu, mục đích xử lý, điều kiện sử dụng, phân loại nhạy cảm** và tiếp tục qua **labeling, feature engineering, training, validation, checkpoint, model registry, logs, exports, vendor và deletion**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chủ đề này nối các bước **kiểm kê, gắn nhãn nhạy cảm, purpose-to-field mapping, hạn chế thu thập/chia sẻ, masking/redaction, encryption, retention và xóa dữ liệu** với pipeline Analytics/AI. Mô hình có thể học những tín hiệu không cần thiết hoặc ghi nhớ thông tin từ dữ liệu nhạy cảm dù dataset đã bị xóa sau train; vì vậy **“xóa file CSV sau khi huấn luyện” không tự hoàn tất vòng đời dữ liệu**.

**Ví dụ:** một nền tảng đặt lịch muốn dự báo số lượt đặt bị hủy theo **tuần, địa điểm và loại dịch vụ**. Dataset chứa **họ tên khách, phone, email, địa chỉ, ghi chú hỗ trợ, payment reference, trạng thái lịch và timestamp**. Tùy mục đích và phương pháp, mô hình có thể chỉ cần **features đã tổng hợp, nhóm thời gian và nhãn hủy**, thay vì đưa **full raw customer profile** vào pipeline.

> **Nguyên tắc cốt lõi:** Chứng minh **mục đích → dữ liệu tối thiểu → cách biến đổi → quyền được sử dụng → thời hạn → bằng chứng kiểm soát**, rồi mới huấn luyện. Chọn dữ liệu ít hơn không đồng nghĩa tùy tiện loại những nhóm dữ liệu cần để đánh giá **độ chính xác, độ bao phủ hoặc sự công bằng**; mọi lựa chọn phải có kiểm chứng và giải thích.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **training data**, **validation/test data**, **labels**, **features**, **raw source**, **embeddings**, **checkpoints** và **model artifacts**.
2. Thiết kế **purpose-to-feature/field mapping** và **dataset contract** hạn chế row, field, time window, sensitivity và recipients.
3. Chọn mẫu theo **quality, sufficiency, representation, leakage risk và data protection** thay vì mặc định dùng mọi record.
4. Xử lý **PII, free text, images, audio, documents và labels** theo mục đích, phân loại và quyền.
5. Hiểu **masking, redaction, tokenization, pseudonymization, aggregation, synthetic data, differential privacy** cùng giới hạn của từng biện pháp.
6. Kiểm soát **data labeling, vendor annotation, foundation-model fine-tuning, RAG/embeddings và telemetry**.
7. Giảm rủi ro **memorization, membership inference, model inversion, reconstruction, training-data extraction và cross-tenant leakage**.
8. Áp **retention/deletion/lineage** cho dataset, feature store, logs, checkpoints, derived models và backups; hiểu giới hạn của **machine unlearning**.
9. Viết **YAML/SQL/pseudocode/Java**, kiểm thử bằng fixture giả, thiết kế KPI, Gherkin và review checklist.

## 2. Phân biệt những loại dữ liệu trong pipeline AI

| Khái niệm | Vai trò | Có thể chứa dữ liệu nhạy cảm? | Lưu ý vòng đời |
| --- | --- | --- | --- |
| **Raw source** | Bản gốc từ DB, object, CRM, chat, ảnh/âm thanh. | Có, thường gồm field ngoài mục đích. | Không xuất toàn bộ chỉ vì train cần một số features. |
| **Training dataset** | Tập mẫu dùng để cập nhật tham số/weights. | Có, kể cả khi đã pseudonymize. | Dataset version, source lineage, retention, permissions. |
| **Label/target** | Kết quả học dự đoán hoặc câu trả lời tham chiếu. | Có thể bộc lộ trạng thái/hành vi cá nhân. | Label phải có purpose và quality/privacy checks. |
| **Feature** | Biến đầu vào đã lựa chọn/biến đổi. | Có thể định danh gián tiếp hoặc tiết lộ thuộc tính. | Feature store và materialized copies là target riêng. |
| **Validation dataset** | Chọn cấu hình/model, kiểm tra trong quá trình phát triển. | Có. | Không được miễn minimization; hạn chế người truy cập. |
| **Test/holdout dataset** | Đánh giá cuối, thường tách riêng khỏi train/tuning. | Có. | Chống leakage; retention và access độc lập. |
| **Embedding/vector** | Biểu diễn dữ liệu cho tìm kiếm/ML. | Có thể rò nội dung hoặc liên kết chủ thể. | Không mặc định anonymous; có source lineage/deletion. |
| **Gradient/optimizer state** | Trạng thái trung gian trong training. | Có thể chứa thông tin về training data. | Không chia sẻ checkpoint/gradient mặc định. |
| **Model weights/adapter** | Tham số đã học và artifact deploy/fine-tune. | Có nguy cơ ghi nhớ/khôi phục một số dữ liệu. | Đánh giá memorization, version, deletion response. |
| **Checkpoint** | Bản chụp model + optimizer/RNG/state. | Có thể chứa artifacts và training metadata. | IAM, encryption, retention, backup/restore riêng. |
| **Metrics/log/sample previews** | Debug loss, predictions, hard examples. | Có thể ghi raw input/label, IDs, prompts. | Metadata tối thiểu; không upload raw vào dashboard. |
| **Synthetic dataset** | Dữ liệu mô phỏng hoặc được sinh. | Có nguy cơ tái tạo/copy gần mẫu thật. | Kiểm tra uniqueness, nearest-neighbor và nguồn. |
| **Inference/RAG data** | Prompt, retrieved documents, model outputs. | Có, nhưng không mặc nhiên là training data. | Phân biệt inference use với training permission. |

### Một nguồn có thể tạo nhiều bản sao

Ví dụ một chat transcript được xuất để phân loại ý định có thể tạo **raw CSV, redacted JSONL, annotation task, train/validation/test shards, tokenizer cache, token IDs, feature store, model checkpoints, evaluation examples, experiment logs và dataset backup**. Mỗi artifact cần **owner, classification, location, retention và cleanup**. Xóa raw CSV không tự xóa các artifacts còn lại.

### Một trường đã bỏ khỏi output vẫn có thể tồn tại trong pipeline

Chỉ gọi **drop column** ở bước cuối sau khi load/truyền full record sang notebook không tối thiểu hóa **quá trình truy cập và lan truyền**. Nên **project/filter tại nguồn hoặc tại vùng xử lý tin cậy**, không chuyển raw PII tới worker không cần rồi mới che ở UI.

## 3. Mục tiêu ML, tính cần thiết và sự cân bằng utility–privacy

Tối thiểu hóa phải trả lời **mô hình nào, dự đoán/hỗ trợ quyết định gì, ở độ chi tiết nào, phục vụ ai, trong bao lâu**. Không tồn tại một quy tắc “càng ít record càng tốt” áp dụng cho mọi mô hình: quá ít hoặc chọn mẫu lệch có thể **giảm chất lượng, làm mất nhóm hiếm hoặc tạo sai lệch hệ thống**.

| Câu hỏi | Ví dụ | Hướng lựa chọn |
| --- | --- | --- |
| **Mục đích học?** | Dự đoán tỷ lệ hủy theo tuần. | Học từ hành vi/tín hiệu liên quan, không từ full contact. |
| **Đơn vị dự đoán?** | Địa điểm–tuần hay từng khách? | Ưu tiên đơn vị ít chi tiết hơn nếu đủ. |
| **Model task?** | Classification, regression, ranking, language modeling? | Chọn feature/label/sampling khác nhau. |
| **Sai số nào chấp nhận?** | Cần dự báo vận hành đủ tốt. | Xác định utility threshold và kiểm thử. |
| **Nhóm nào cần bao phủ?** | Khu vực nhỏ/mùa thấp điểm. | Stratified sampling/monitoring với disclosure controls. |
| **Có dùng data phụ trợ không?** | Ghi chú nội bộ không giúp target. | Loại khỏi training và annotation. |
| **Có thể aggregate không?** | Thống kê theo tuần/venue. | Chọn aggregate và chống small-group leakage. |
| **Khi data đổi/xóa?** | Một customer rút quyền hoặc hết retention. | Lineage, dataset rebuild/retrain workflow theo điều kiện. |

### Phương pháp thực hành

1. Xác lập **baseline dùng dữ liệu tối thiểu** (relevant features, đúng window).
2. Chạy **ablation test**: thêm/bớt một nhóm feature và đo utility, risk, fairness.
3. Chỉ bổ sung trường nhạy cảm khi **mục đích, căn cứ, ích lợi và kiểm soát** được chứng minh.
4. Kiểm tra chất lượng theo nhóm và thời gian; không dùng một chỉ số accuracy tổng làm bằng chứng đủ.
5. Tài liệu hóa các trade-off: **utility loss, representation gaps, privacy exposure, engineering cost, retention**.

**Không đưa dữ liệu nhạy cảm vào train chỉ để sửa bias khi chưa có đánh giá.** Một số thuộc tính có thể hữu ích cho **kiểm toán fairness** nhưng không cần làm **features sử dụng khi inference**; nếu cần để đánh giá, hãy bảo vệ và giữ thành một tập **restricted evaluation** riêng với quyền/mục đích cụ thể.

## 4. Data inventory và lineage: biết dữ liệu đi qua đâu

Một **training data inventory** phải theo được **nguồn, asset, owner, purpose, loại dữ liệu, nhãn, điều kiện dùng, destination, versions và derivatives**.

~~~mermaid
flowchart TD
    S["Business purpose + model specification"] --> C["Approved purpose-to-feature contract"]
    DB[("Operational DB / messages")] --> X["Trusted source-side extraction"]
    OBJ[("Documents / images / audio")] --> X
    C --> X
    X --> P["Minimize, redact, transform, validate"]
    P --> DS[("Versioned training dataset")]
    DS --> SPLIT["Subject/time/group-aware split"]
    SPLIT --> TRAIN["Isolated training job"]
    SPLIT --> EVAL["Restricted validation / test"]
    TRAIN --> CHK[("Checkpoint / optimizer state")]
    TRAIN --> MOD[("Model / adapter registry")]
    DS --> AN["Approved annotation workflow"]
    AN --> DS
    MOD --> DEP["Approved deployment"]
    DB -. "Deletion/version lineage" .-> LED[("Protected deletion ledger")]
    DS -. "Source refs and versions" .-> LED
    LED -. "Rebuild/retrain review" .-> MOD
    DS --> CL["Retention and cleanup"]
    CHK --> CL
    EVAL --> CL
    AN --> CL
~~~

### Những nơi dễ bị bỏ sót

**Notebook local caches, shared mounts, object versioning, training shards, tokenizer caches, experiment tracker, model artifact bucket, tensorboard images, debug sampling, annotated exports, DLQ, third-party vendor queues, CI artifacts, embeddings và backup snapshots** đều có thể giữ dữ liệu cần quản trị.

### Inventory tối thiểu

| Trường | Ý nghĩa |
| --- | --- |
| **dataset_ref / version** | ID bất biến của dataset/manifest để truy vết. |
| **source_asset_refs** | Bảng, document collection, event/topic, object scope. |
| **data_owner / model_owner** | Trách nhiệm nghiệp vụ và kỹ thuật. |
| **purpose_ref / intended_use** | Mục tiêu huấn luyện, hành vi bị cấm hoặc ngoài phạm vi. |
| **classification / fields / modalities** | Nhãn, feature, label, free text, media. |
| **subject/tenant scope** | Nguồn được phép, đối tượng/tenant, quan hệ quyền. |
| **time window / inclusion rules** | Khoảng thời gian, row filter, sampling và exclusions. |
| **legal/processing conditions** | Điều kiện xử lý áp dụng và trạng thái hiện hành. |
| **transforms / risk assessment** | Redaction, tokenize, aggregate, PII review, leakage tests. |
| **consumer/recipient** | Job, human annotators, vendor, training environment, model. |
| **retention/deletion** | TTL, lineage, derived artifacts, backup/restore guards. |
| **evaluation / approval refs** | Review, utility/privacy results và change triggers. |

## 5. Purpose limitation: training là một mục đích xử lý riêng

Không nên suy rằng dữ liệu được phép **phục vụ đơn hàng**, **hỗ trợ khách** hoặc **ghi audit** thì đương nhiên được phép **huấn luyện mọi model**. Việc sử dụng lại dữ liệu cho training phải được đánh giá theo **mục đích ban đầu, cơ sở/điều kiện xử lý, cam kết với chủ thể, hợp đồng, vùng địa lý, đối tác và luật/quy định áp dụng**.

### Câu hỏi governance

1. Mô hình phục vụ **tính năng nào**, ai là người hưởng lợi hoặc chịu tác động?
2. Có thể đạt mục tiêu bằng **dữ liệu tổng hợp/giả lập/các thống kê không định danh trực tiếp** không?
3. Dữ liệu nguồn được thu thập với **mục đích và thông báo** như thế nào; có giới hạn reuse không?
4. Có **dữ liệu nhạy cảm, người dưới tuổi hoặc nhóm dễ bị tổn thương** theo ngữ cảnh cần review tăng cường không?
5. Có **rút quyền/opt-out/consent change** hoặc yêu cầu xóa phải được phản ánh trước lần build dataset tới không?
6. Có dữ liệu thuộc **legal hold**: giữ lại không đồng nghĩa được train không?
7. Nếu dùng vendor, hợp đồng có **phạm vi sử dụng, onward training, data retention và deletion obligations** rõ không?
8. Có yêu cầu **residency, geographic transfer và approved processing location** không?
9. Những ai được **annotate, inspect raw samples, download dataset hoặc model artifacts**?
10. Khi model deployment kết thúc, **dataset, adapter, checkpoints, logs và copies** xử lý theo lịch nào?

### Consent/opt-out không phải một cờ vô hạn

Một trường boolean **training_allowed=true** chỉ có ý nghĩa khi liên kết với **purpose, phạm vi, nguồn thẩm quyền, thời điểm, version và điều kiện thay đổi**. Không coi một checkbox trên UI là quyền sử dụng mọi tài liệu/người dùng cho mọi model vĩnh viễn. Đồng thời không tự kết luận mọi hoạt động training phải dùng cùng một cơ sở pháp lý; các điều kiện phải được xác minh theo trường hợp và khu vực áp dụng.

## 6. Ma trận purpose-to-feature/field

Ví dụ nền tảng đặt lịch có schema:

~~~text
appointment_ref, tenant_ref, customer_ref, created_at,
appointment_time, location_code, service_type,
appointment_status, cancellation_reason,
contact_email, contact_phone, home_address,
free_text_note, payment_reference, support_chat,
employee_comment, source_channel
~~~

Ký hiệu **R** = cần thiết, **C** = có điều kiện và cần giải trình, **D** = dữ liệu được dẫn xuất ở độ chi tiết thấp hơn, **N** = không cần cho mục đích đó.

| Trường/nhóm | Dự báo số hủy theo tuần | Phân loại nội dung support | Dự báo tải địa điểm | Kiểm thử fairness có hạn quyền |
| --- | --- | --- | --- | --- |
| **appointment_time / created_at** | D | C | D | C |
| **location_code** | R/D | N | R/D | C |
| **service_type** | C | C | R/D | C |
| **status / cancellation label** | R (label) | N | D | C |
| **source_channel** | C, test utility | C | C | C |
| **customer_ref** | N hoặc chỉ tạm dùng cho dedup/split | N hoặc dùng join có quyền | N | C trong sandbox để chống leakage |
| **email/phone/address** | N | N | N | N nếu không có mục đích độc lập |
| **free_text_note** | N | C nếu thật là input được duyệt | N | N |
| **support_chat** | N | C, phải redact/limit | N | N |
| **payment_reference** | N | N | N | N |
| **tenant_ref** | R cho authorization/split, không tự cần đưa vào model | R cho scope | R cho scope | R cho isolation |
| **employee_comment** | N | C sau review và redaction | N | N |

**R để lọc/kiểm soát không đồng nghĩa R cho training features.** Ví dụ **tenant_ref và customer_ref** có thể cần trong **trusted extraction và group split**, nhưng không nên mặc định đưa thẳng vào tensor/features hoặc chia cho external annotators.

### Ví dụ nguyên tắc giảm độ chi tiết

- **Ngày giờ chính xác** có thể biến thành **tuần, ngày trong tuần, khung giờ** nếu đủ dự báo.
- **Địa chỉ đầy đủ** có thể biến thành **vùng phục vụ** nếu không cần vị trí chính xác.
- **Danh tính khách** có thể bị loại sau khi **dedup và group split** trong môi trường có quyền.
- **Tổng số lịch** theo địa điểm/tuần có thể thay thế records từng khách cho bài toán aggregate.

### Tránh target leakage

Nếu train mô hình dự đoán hủy **trước thời điểm cuộc hẹn**, không được dùng **cancellation_reason chỉ xuất hiện sau khi hủy** làm feature. Trường có thể trông liên quan nhưng **không có tại thời điểm inference**; đây là lỗi utility, có thể tạo mô hình ảo tưởng chất lượng.

## 7. Data classification trước khi train

Các mức **Public, Internal, Confidential, Restricted** dưới đây chỉ là **taxonomy minh họa**; tổ chức phải áp dụng hệ nhãn chính thức của mình.

| Nhóm dữ liệu | Ví dụ | Điều kiện xem xét |
| --- | --- | --- |
| **Public đã được duyệt sử dụng** | Dữ liệu công khai có nguồn và điều kiện phù hợp. | Xác minh quyền dùng, provenance, license/terms; public không đồng nghĩa vô điều kiện. |
| **Internal operational** | Metrics vận hành không chứa raw contact. | Purposes, team access, retention, limited sharing. |
| **Confidential personal data** | Phone, email, appointment, support interactions. | Necessity, authorization, pseudonymization/redaction, encrypted workspace, retention. |
| **Restricted credentials/secrets** | API keys, private keys, session tokens. | Không đưa vào training; dùng secret-specific containment/rotation. |
| **Sensitive free text/media** | Ghi chú, chat, ảnh ID, audio chứa thông tin ngoài dự kiến. | Detection/triage, data owner review, purpose-specific selection. |
| **Unknown/unlabeled** | Dumps, web crawl hoặc upload chưa kiểm kê. | Không mặc định safe/public; hold/classify và xác minh nguồn. |

### Tính nhạy cảm tăng khi kết hợp

Một dataset chứa **location + time + rare service type + pseudonymous ID** có thể cho phép suy luận hành vi dù không có tên/email. Dataset nhiều tenant hoặc nhiều năm có **aggregate impact** lớn hơn các bảng đơn lẻ. Do đó nhãn/impact của training set phải xét **khả năng liên kết, quy mô, độ hiếm, bên nhận và khả năng trích xuất thông tin từ mô hình**.

### Không hạ nhãn chỉ vì embedding hoặc hashing

**Hash trực tiếp số điện thoại** vẫn có thể bị dictionary attack. Embeddings có thể chứa tín hiệu về source; một mô hình fine-tuned có thể ghi nhớ mẫu. Mọi bước chuyển đổi cần có **threat model và bằng chứng giảm rủi ro**, không phải quy tắc “không còn chuỗi tên nên anonymous”.

## 8. Chọn đúng records và thời gian huấn luyện

Row minimization trả lời **ai/bản ghi nào được đưa vào** và **trong khoảng nào**.

| Chiều chọn mẫu | Câu hỏi | Ví dụ kiểm soát |
| --- | --- | --- |
| **Tenant scope** | Training được phép dùng dữ liệu tenant nào? | Trusted tenant allowlist/contract, không nhận tenant ID tự khai. |
| **Subject eligibility** | Chủ thể còn được sử dụng cho training không? | Current purpose/opt-out/deletion state, effective time. |
| **Record lifecycle** | Record đã bị delete/expire/hold không? | Chỉ records có status eligible, hold không tự tạo quyền train. |
| **Time window** | Cần bao nhiêu lịch sử để mô hình đạt mục tiêu? | Rolling window có owner/review, không “all time” theo mặc định. |
| **Sampling** | Cần bao nhiêu ví dụ và phân bố thế nào? | Stratified/stratified temporal có controls, tránh lệch nhóm. |
| **Duplicates** | Một người/tài liệu lặp nhiều lần? | Entity/near-duplicate detection trong vùng trusted. |
| **Outliers/rare cases** | Có ảnh hưởng fairness hoặc leak không? | Review cùng utility và privacy, không xóa hiếm một cách mù quáng. |
| **Source quality** | Có bản lỗi, fake, spam hoặc mislabeled? | Provenance/quality filters. |
| **Consent/purpose version** | Điều kiện sử dụng có thay đổi không? | Eligibility ngay trước extraction/build/retrain. |

### Tránh lấy mọi bản ghi chỉ vì rẻ

Data lake có thể chứa **10 năm logs** trong khi model chỉ cần giai đoạn 12 tháng được chứng minh đủ ổn định. Đưa toàn bộ vào training không chỉ tăng chi phí compute mà còn tăng **exposure, nguy cơ memorization và phạm vi xóa sau này**.

### Một mẫu ít hơn có thể kém công bằng

Random downsampling có thể loại gần hết nhóm **địa điểm ít hoạt động hoặc nhóm khách hiếm**. Do đó phải đo **coverage theo nhóm có ý nghĩa**, chọn chiến lược sampling có kiểm soát, đánh giá utility/fairness và giới hạn disclosure khi các cell quá nhỏ. Không lấy lợi ích minimization làm lý do bỏ qua dữ liệu cần thiết cho kiểm định chất lượng có căn cứ.

## 9. Structured data: giảm trường, giá trị và độ chính xác không cần

Với dữ liệu có cấu trúc, cần xem **field semantics, access path, thời gian có hiệu lực và rủi ro liên kết**, không chỉ kiểm tra tên cột có chứa email/phone hay không.

### Các chiến lược

| Biến đổi | Ví dụ | Khi phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **Omit field** | Bỏ customer_email khỏi mô hình dự báo lượt hủy. | Field không cần cho purpose. | Phải loại từ extraction/serialization, không chỉ ẩn dashboard. |
| **Aggregate** | Đếm cuộc hẹn theo location/week. | Task dự báo tổng lượng. | Nhóm quá nhỏ và differencing có thể tiết lộ cá nhân. |
| **Generalize** | Thay exact timestamp bằng day-of-week/time bucket. | Độ chính xác thấp hơn vẫn đủ. | Thời gian/địa điểm hiếm vẫn có thể nhận diện. |
| **Bucketize** | Nhóm thời lượng/giá trị theo bins. | Model không cần giá trị liên tục chính xác. | Ranh giới bins có thể làm mất tín hiệu; cần validation. |
| **Pseudonymize** | Thay customer_ref bằng token có quản trị. | Cần chống duplicate hoặc subject-aware split. | Token/link vẫn là dữ liệu có thể liên kết. |
| **Clip** | Giới hạn extreme numeric values theo policy. | Cần robust statistics hoặc DP bounds. | Có thể làm méo phân bố/công bằng; cần domain review. |
| **Normalize** | Chuẩn hóa numerics theo feature statistics. | Cần training ổn định. | Statistics được fit đúng train split để tránh leakage. |
| **Derived-only** | Chỉ đưa monthly_count, không lưu rows khách. | Đủ cho analytics task. | Cần đánh giá leakage qua nhóm nhỏ/chuỗi truy vấn. |
| **Server-side operation** | Tính label/feature ở vùng tin cậy rồi chỉ xuất feature contract. | Raw source bị giới hạn quyền. | Vùng xử lý vẫn phải có IAM, retention và audit. |

### Dữ liệu quan hệ và joins

Join **appointments × customer × payment × support tickets** có thể tăng số field và bề mặt truy cập. Mỗi join cần **purpose, tenant constraints, object rights và time validity**, không tự kế thừa quyền train chỉ vì bảng có foreign key.

### Thời gian của feature so với label

Đối với dự báo tại thời điểm T, feature chỉ được dùng nếu **đã có tại hoặc trước T theo use case**. Cột **support_note** được viết sau khi khách hủy không nên vào mô hình dự báo hủy trước khi hủy; dữ liệu này làm tăng **target leakage** và đôi khi chứa thêm PII ngoài ý muốn.

## 10. Free text, chat, tài liệu và code: nơi PII dễ ẩn

**Free text** chứa dữ liệu ngoài schema: người dùng có thể gõ **số điện thoại, tên, địa chỉ, mã xác thực, thông tin thanh toán, tình trạng sức khỏe, bí mật nội bộ hoặc dữ liệu của người thứ ba** trong một trường vốn được gọi là “note”.

### Đường xử lý được kiểm soát

1. **Xác minh necessity:** có thật cần training bằng raw text không, hay chỉ cần intent/topic/structured labels?
2. **Đánh giá nguồn và quyền sử dụng:** nội dung chat support không tự thành corpus huấn luyện chung.
3. **Scan PII/secrets** trong vùng tin cậy với detector thích hợp; thừa nhận false negatives/positives.
4. **Redact hoặc thay thế spans** thật trong training output, không chỉ che lớp hiển thị.
5. **Giữ ngữ nghĩa cần cho task** bằng placeholders khi phù hợp, ví dụ PHONE_PLACEHOLDER.
6. **Kiểm tra ngữ cảnh lân cận:** tên riêng có thể nằm trong quote, markdown, nested JSON, code block.
7. **Human review chọn mẫu có quyền** để kiểm tra những trường hợp scanner không nhận diện.
8. **Không chép raw vào notebook/log/annotation ticket**, dùng derived dataset đã được duyệt.
9. **Đánh giá utility và residual risk** sau redaction, tránh làm mô hình học artifacts sai.
10. **Theo dõi source lineage** để thực hiện deletion/refresh khi điều kiện xử lý đổi.

### Pseudocode minh họa: redaction trước export

~~~text
trusted_source_text
    -> eligibility and purpose validation
    -> field and row filtering
    -> PII/secret detection
    -> robust text redaction in trusted environment
    -> false-negative sampling review
    -> schema and label validation
    -> approved training shard
~~~

**Không coi regex là một công cụ redaction hoàn chỉnh.** Một câu có thể tiết lộ cá nhân **qua tổ hợp địa danh, thời điểm và sự kiện** dù không có email/phone rõ ràng. Với dữ liệu rất nhạy cảm, hướng tốt có thể là **không train trực tiếp trên raw text**.

### Text từ nguồn không tin cậy

Tài liệu bên ngoài hoặc chat có thể chứa **prompt injection, secret strings, dữ liệu bản quyền/điều kiện sử dụng đặc biệt hoặc nội dung độc hại**. Một dataset pipeline phải coi text là **untrusted content**, không thực thi lệnh bên trong corpus, không để tài liệu chỉ thị **thay đổi policy hoặc gửi dữ liệu**. Đối với AI training, prompt injection thường liên quan nhiều tới **data poisoning và tool-using workflows**; cần đánh giá theo training pipeline cụ thể.

## 11. Images, audio, video và multimodal training

Dữ liệu đa phương thức có thể chứa **biểu hiện nhạy cảm ở cả phần nhìn/nghe và metadata**. Loại bỏ tên file không đủ nếu hình ảnh vẫn có biển số, khuôn mặt, địa chỉ trên giấy hoặc âm thanh có người đọc số điện thoại.

| Modality | Dữ liệu ngoài dự kiến | Cách giảm thiểu và xác minh |
| --- | --- | --- |
| **Image** | Khuôn mặt, bảng tên, biển số, màn hình, tài liệu, GPS EXIF. | Crop/mask/blur với đánh giá độ đủ, xóa metadata và ảnh gốc khỏi training shard. |
| **Video** | Khuôn mặt/giọng nói theo thời gian, bối cảnh hành vi, phụ đề. | Sampling frames cần thiết, mask vùng, xét audio/subtitles và links. |
| **Audio** | Giọng nói, tên riêng, tiếng nền, dữ liệu nhận diện khác. | Chỉ giữ transcript/đặc trưng phù hợp nếu đủ; redaction cả transcript và audio. |
| **Document/PDF** | Hidden text/OCR, comments, attachments, revision history. | Trích xuất và kiểm tra các lớp, redaction thực, không dùng overlay giả. |
| **Screenshots** | Session tokens, emails, account IDs, UI dữ liệu bên thứ ba. | Detect/crop/replace và hạn chế annotation raw. |
| **Telemetry/geolocation** | Chuỗi thời gian và chuyển động có thể xác định người. | Temporal aggregation, coarsening, hạn time window, kiểm tra rarity. |

### Blur không nhất thiết ẩn danh

Làm mờ mặt hoặc giọng có thể không đủ khi **ngữ cảnh, trang phục, địa điểm, thời gian và các dấu hiệu khác** vẫn cho phép nhận diện. Không khẳng định ảnh đã “anonymous” chỉ vì một mô hình face detector không còn nhận diện. Hãy đánh giá threat model và xác suất rủi ro theo mức cần thiết.

### Labeling media

Nếu annotation task chỉ cần xác định **có lỗi trong quy trình giao hàng hay không**, người gán nhãn có thể xem **crop chứa vật thể cần đánh giá**, thay vì toàn cảnh có biển số/khuôn mặt khách. **Minimal preview** giúp giảm diện tiếp xúc của cả internal và vendor annotators.

## 12. Labels/targets cũng có thể nhạy cảm

Label không mặc định ít nhạy cảm hơn feature. Một nhãn có thể cho biết **khách hủy lịch, yêu cầu hoàn tiền, gặp sự cố bảo mật hoặc thuộc nhóm chăm sóc đặc biệt**.

### Label governance

| Câu hỏi | Hệ quả |
| --- | --- |
| **Ai tạo label?** | Annotation do nhân viên/vendor có thể chứa nhận xét nhạy cảm. |
| **Label được suy từ đâu?** | Có thể phụ thuộc dữ liệu ngoài purpose hoặc nguồn chưa được phê duyệt. |
| **Thời điểm label có hợp lệ không?** | Tránh leakage trong bài toán dự đoán thời gian. |
| **Có raw explanation text không?** | Có thể chứa PII/secret từ support notes. |
| **Có thể giảm mức chi tiết không?** | Binarize/category khi đáp ứng purpose, nhưng cần đo utility. |
| **Ai được xem label?** | Model developer không tự có quyền xem raw case/individual outcome. |
| **Label có lịch giữ riêng không?** | Annotation exports/review tickets cần retention và deletion. |

### Weak labels và proxy risks

Một label được suy từ quy tắc có thể chứa **proxy** của thuộc tính nhạy cảm hoặc sai lệch hệ thống. Không nên giảm chi phí bằng cách tự động gán nhãn rồi bỏ review chất lượng; cần **label provenance, uncertainty và error analysis** trong phạm vi được phép.

### Khi không cần lưu bản giải thích thô

Nếu model chỉ cần **cancellation_flag**, có thể lưu label nhị phân cùng nguồn provenance cần thiết mà không đưa **full support transcript** vào training dataset. Tuy nhiên phải giữ đủ metadata để **trace error và respond to deletion** mà không sao chép nội dung nhạy cảm.

## 13. Sampling, deduplication và quality/fairness checks

Tối thiểu hóa theo số lượng thường đi qua **sampling, deduplication, bounded windows và active learning**. Các kỹ thuật này cần tránh **sampling bias** và **leakage**.

### Sampling có kiểm chứng

1. Xác định **population và thời gian** mà mô hình phải hoạt động.
2. Chọn **minimal candidate records** đáp ứng purpose/rights trước sampling.
3. Chọn **sample size** dựa trên power/learning curves và chất lượng, không đơn thuần quota.
4. Dùng **stratification** khi có nhóm/region/time rarity liên quan; hạn đánh giá small cells.
5. Áp **group-aware split** để record của cùng customer/document không đi cả train và test.
6. Đo **learning curve**: tăng mẫu có còn cải thiện performance đủ đáng kể không?
7. Kiểm tra **temporal drift và out-of-distribution**, không dùng dữ liệu cũ quá window không còn cần.
8. Document phương pháp sampling, seed và reproducibility **không làm lộ IDs/PII**.

### Deduplication nhiều cấp

| Cấp | Ví dụ | Lợi ích | Rủi ro |
| --- | --- | --- | --- |
| **Exact duplicate** | Cùng nội dung/file hash được phép xử lý. | Tránh nhân mẫu, giảm memorization. | Hash ít entropy có thể hỗ trợ dò dữ liệu. |
| **Entity duplicate** | Nhiều records cùng customer. | Giảm overrepresentation, tránh train-test leakage. | Cần identity join trong vùng tin cậy. |
| **Near-duplicate text** | Template email khác vài token riêng tư. | Giảm repeated memorized spans. | Similarity thresholds có false positives. |
| **Media perceptual duplicate** | Crop/resize cùng ảnh gốc. | Ngăn một người xuất hiện lặp nhiều lần. | Perceptual hashes cũng có rủi ro linkability. |

### Active learning không tự an toàn hơn

Chọn những mẫu **uncertain/hard examples** có thể giảm số ví dụ cần gán nhãn, nhưng cũng có thể ưu tiên **trường hợp hiếm, nhạy cảm hoặc bất thường** và làm rò dữ liệu khi gửi cho người gán nhãn. Cần **privacy constraints trước khi sample selection và annotation**.

### Đừng biến outlier thành một người có thể nhận diện

Một record hiếm có thể cần thiết để đánh giá chất lượng, nhưng nếu được hiển thị trong dashboard hoặc appendix dưới dạng nguyên văn, có thể vô tình tiết lộ cá nhân. Áp **small-group protection, preview minimization và quyền review**.

## 14. Train/validation/test split: giảm leakage và giữ đúng mục đích

**Train, validation và test** đều là datasets cần được quản trị. **Tách test ra khỏi training** tránh đánh giá ảo, nhưng không khiến test dataset được quyền giữ vô hạn hoặc dùng raw PII không có căn cứ.

### Các lỗi phổ biến

- **Random row split** khiến nhiều cuộc hẹn cùng customer nằm cả train/test.
- **Document chunks** của cùng nguồn vào các splits khác nhau.
- **Feature scaling/encoding** fit trên toàn bộ dữ liệu trước split, làm rò statistics.
- **Time leakage:** dùng dữ liệu của tương lai để dự đoán quá khứ.
- **Label leakage:** dùng các trường xuất hiện sau outcome.
- **Evaluation set reused repeatedly** khiến model selection overfit holdout.
- **Test data shared in notebooks** với raw samples/IDs trong screenshot hoặc metrics.

### Chiến lược

| Bài toán | Split phù hợp cần xem xét |
| --- | --- |
| **Dự báo chuỗi thời gian** | Time-based train/validation/test theo cutoffs có embargo khi cần. |
| **Nhiều record cùng người** | Group split theo trusted subject reference trước khi bỏ ID. |
| **Tài liệu được chia chunk** | Split theo source document trước khi chunk. |
| **Nhiều tenant** | Đánh giá tenant holdout nếu mục tiêu tổng quát hóa và quyền cho phép. |
| **Video nhiều khung hình** | Group theo source recording/session, tránh near-duplicate giữa splits. |
| **Fine-tuning với prompts gần trùng** | Near-duplicate tests và leakage tests với protected eval. |

**Trusted subject ID có thể cần tạm thời** để tách nhóm; sau split nên bỏ khỏi model features và giới hạn lưu trong lineage map theo policy. Không chuyển raw customer ID cho trainer chỉ vì cần split.

## 15. Masking, pseudonymization và tokenization: sử dụng đúng

Đây là các biện pháp **giảm khả năng nhận diện/truy cập**, không tự tạo quyền huấn luyện mới.

| Biện pháp | Đặc điểm | Khi hữu ích | Hạn chế |
| --- | --- | --- | --- |
| **Masking** | Hiển thị một phần giá trị, ví dụ ***1234. | Annotation/review chỉ cần so khớp một phần. | Có thể vẫn định danh qua suffix/context; raw vẫn còn ở nguồn. |
| **Redaction** | Loại bỏ spans/fields khỏi artifact train. | Text/doc/media có PII không liên quan. | Detector có false negatives; metadata/layers có thể còn. |
| **Pseudonymization** | Thay direct ID bằng pseudonymous token. | Group split, dedup, data linkage có kiểm soát. | Mapping hoặc thông tin phụ có thể tái nhận diện. |
| **Tokenization** | Thay raw value bằng token, mapping ở vault. | Dùng reference trong pipeline mà không xuất raw. | Token liên kết dài hạn vẫn nhạy cảm; vault/key access cần quản trị. |
| **HMAC/kết hợp key** | Tạo stable pseudonymous key trong scope. | Dedup/joins ở vùng tin cậy. | Nếu secret/mapping bị lộ có thể bị dò; ổn định quá rộng làm linkability. |
| **Generalization** | Thay địa chỉ bằng vùng, timestamp bằng ngày. | Dự báo theo cấp độ tổng hợp. | Nhóm nhỏ và chuỗi phụ có thể tái nhận diện. |
| **Aggregation** | Tổng hợp counts/sums thay raw rows. | Analytics training theo venue/week. | Differencing, small cells và rare combinations. |

### Không dùng plain SHA-256(phone) như ẩn danh hóa

Không gian số điện thoại/email phổ biến có cấu trúc dễ đoán; attacker có thể **hash các ứng viên và đối chiếu**. Một HMAC được quản trị khóa phù hợp có thể giảm rủi ro dò khi không có key, nhưng bản token vẫn có **khả năng liên kết**, nên retention, recipient và purpose vẫn cần được kiểm soát.

### Stable token chỉ khi thật cần

Token ổn định xuyên nhiều models/tenants có thể tạo **universal join key** và mở rộng linkability. Dùng **scope-specific pseudonyms**, key rotation/mapping retention theo use case và không xuất mapping ra annotation vendor/training worker nếu không cần.

## 16. Anonymous và synthetic data: không phải phép miễn trách nhiệm

**Anonymous data** theo một số khung pháp lý đòi khả năng nhận diện không còn khả thi ở mức được quy định; một tập dữ liệu đã bỏ direct identifiers chưa chắc đạt điều kiện này. **Synthetic data** được sinh từ mô hình/quy tắc cũng có thể **tái tạo gần nguyên văn, giữ outlier hoặc liên kết đến nguồn thật**.

### Các nguồn synthetic

- **Rule-based:** tạo fake orders/appointments theo schema và phân bố do team thiết kế.
- **Simulation:** mô phỏng quá trình nghiệp vụ với tham số đã được phê duyệt.
- **Generative model trained on real data:** học phân bố nguồn và sinh records mới.
- **Hybrid:** giữ schema/ranges, sinh giá trị giả, áp scenario edge cases.

### Kiểm tra synthetic data trước khi chia sẻ

1. **Provenance:** có dùng training data thật không, điều kiện sử dụng nguồn có hợp lệ?
2. **Near-duplicate:** có record/media giống hoặc gần giống source ngoài ngưỡng được duyệt?
3. **Memorization:** generator có nhắc lại chuỗi/ID cá nhân hay rare samples?
4. **Linkability:** kết hợp thuộc tính synthetic với external public data có nhận diện không?
5. **Utility:** dữ liệu có giữ đủ cấu trúc/độ đa dạng cho task test không?
6. **Fairness:** các nhóm hiếm có bị mất hoặc giả tạo thành phân bố sai không?
7. **Data labeling:** synthetic không tự có ground truth đáng tin nếu target mô phỏng thiếu fidelity.
8. **Retention:** bản sinh và generator checkpoints có owner, access và deletion riêng.

### Dùng dữ liệu synthetic để kiểm thử

Với CI/DR drills, synthetic fixtures thường giúp **không đưa production PII vào log/test**. Nhưng không thể khẳng định một model đạt production utility chỉ vì test trên dữ liệu giả: cần chiến lược đánh giá được phép trên **representative real-world distributions** với quyền và kiểm soát phù hợp.

### “K-anonymity đủ cho ML” là kết luận quá mức

Các kỹ thuật như **k-anonymity/l-diversity/t-closeness** có thể hữu ích trong một số bài toán xuất dữ liệu nhưng phụ thuộc **quasi-identifiers, auxiliary information và phân bố**. Không có một ngưỡng đơn giản bảo đảm mọi tập dữ liệu huấn luyện an toàn trước model extraction, membership inference hoặc linkability.

## 17. Differential privacy và kỹ thuật tăng cường quyền riêng tư

**Differential privacy (DP)** là một khung toán học nhằm giới hạn mức thay đổi của phân phối kết quả khi **một đơn vị dữ liệu được thêm hoặc loại khỏi dataset**, theo định nghĩa quan hệ lân cận và cơ chế sử dụng. DP có thể là một phần của training data protection khi triển khai, tham số và accounting được kiểm chứng; **không thay thế purpose limitation, authorization và loại trường không cần**.

### Phân biệt các kỹ thuật

| Kỹ thuật | Bảo vệ gì | Không tự bảo đảm |
| --- | --- | --- |
| **DP statistics** | Giới hạn tác động của một đơn vị đến query/aggregate được xuất theo cơ chế DP. | Model downstream nào dùng raw source cũng có DP nếu chỉ một dashboard dùng noise. |
| **DP-SGD** | Giới hạn đóng góp và thêm noise vào training updates theo privacy accountant. | Không có raw data leak trong logs/annotations hoặc model luôn đủ utility. |
| **Federated learning** | Dữ liệu training có thể ở thiết bị/tổ chức, gửi updates thay vì raw records. | Updates/gradients không tiết lộ gì; client/malicious server an toàn tuyệt đối. |
| **Secure aggregation** | Giảm khả năng server thấy update riêng lẻ trong nhóm theo protocol. | Aggregated output, participant metadata hoặc model không leak. |
| **Trusted execution environment** | Giới hạn môi trường thực thi/hardware boundary trong threat model. | Side channels, bugs hoặc data leaks bên ngoài enclave bị loại hết. |
| **Homomorphic encryption/MPC** | Tính toán trên dữ liệu được bảo vệ theo scheme/protocol nhất định. | Tự có purpose/retention đúng hoặc pipeline dùng rất hiệu quả. |
| **Pseudonymization/aggregation** | Giảm direct ID/chi tiết đầu vào. | Bảo đảm DP hoặc hoàn toàn không thể tái nhận diện. |

### DP-SGD ở mức khái niệm

Một quy trình điển hình:

1. Xác định **đơn vị privacy**: một record, một user hoặc một group; đơn vị này ảnh hưởng mạnh tới phạm vi bảo đảm.
2. Tính **per-example gradients** hoặc cơ chế tương đương theo định nghĩa DP.
3. **Clip** đóng góp gradient về ngưỡng đã chọn.
4. Thêm **noise** thích hợp vào aggregated update.
5. Theo dõi **sampling, số bước, noise multiplier và privacy accountant** để ước lượng ngân sách.
6. Báo cáo **epsilon, delta, adjacency unit, accountant/configuration và utility trade-off** cùng giới hạn.

Định nghĩa thường gặp của \((\varepsilon,\delta)\)-DP:

\[
\Pr[M(D)\in S]\leq e^{\varepsilon}\Pr[M(D')\in S]+\delta
\]

trong đó \(D,D'\) khác nhau ở **một đơn vị** theo adjacency definition. Đây là **định nghĩa**, không phải công thức tính epsilon cho bất kỳ mô hình nào; bảo đảm còn phụ thuộc cơ chế/giả định và cách composition.

### Các sai lầm với DP

- Ghi **“privacy_preserving: true”** nhưng không có privacy accountant, delta, adjacency và implementation evidence.
- Dùng noise tùy ý vào cuối inference rồi gọi cả training là DP.
- Tính DP ở mức **record** trong khi một user đóng góp hàng trăm records, rồi trình bày như bảo vệ cấp người dùng.
- Điều chỉnh hyperparameters/lặp nhiều lần trên private data mà không xét **privacy budget/composition** hoặc leakage từ metrics.
- Xem DP là giấy phép lưu raw training data vô hạn hay gửi tập dữ liệu cho vendor không có quyền.

### Ngưỡng DP không có giá trị “tốt” chung

Không thể chỉ định một epsilon cố định là an toàn cho mọi loại mô hình/tập dữ liệu. Cần cân nhắc **threat model, unit, delta, composition, utility, dataset sensitivity, attack surface và governance**; kết quả phải được reviewer có chuyên môn kiểm chứng.

## 18. Model memorization và các tấn công suy luận

Một mô hình có thể **ghi nhớ chi tiết từng mẫu**, đặc biệt với chuỗi hiếm, dữ liệu lặp nhiều lần, dataset nhỏ so với capacity hoặc cách fine-tune không phù hợp. Rủi ro có thể xuất hiện ở **generative outputs, embeddings, model parameters, gradient artifacts và APIs**.

| Rủi ro | Bản chất | Kiểm tra/giảm thiểu |
| --- | --- | --- |
| **Training-data extraction** | Tìm cách khiến model xuất lại đoạn training data. | Canaries giả, prompt/attack probes có kiểm soát, output guard và retraining review. |
| **Membership inference** | Suy đoán một record/người có nằm trong training set không. | Attack evaluation theo threat model, DP nếu phù hợp, regularization và access limits. |
| **Model inversion/reconstruction** | Tái dựng thuộc tính hoặc tín hiệu liên quan dữ liệu huấn luyện. | Giới hạn outputs/embeddings, đánh giá exposure và model/API controls. |
| **Attribute inference** | Suy luận thuộc tính nhạy cảm từ features/model output. | Feature minimization, fairness/privacy review, limits trên queries. |
| **Gradient leakage** | Updates có thể tiết lộ đặc trưng input nếu chia sẻ thô. | Không public gradients; secure aggregation/DP và trusted environment khi phù hợp. |
| **Cross-tenant leakage** | Model hoặc adapter nhận data tenant B trong output tenant A. | Dataset/adapter scope, authorization, tenant isolation và attack tests. |
| **Prompt-output retention** | Telemetry chứa raw prompts và completions. | Logging minimization, retention, no unapproved training reuse. |
| **Data poisoning/backdoor** | Nguồn không tin cậy làm thay hành vi model. | Provenance, quality filtering, robust evaluation và update approvals. |

### Test memorization bằng dữ liệu giả

Có thể chèn **synthetic canary** được tạo riêng, không trùng credential thật, và kiểm tra model có **lặp nguyên văn** ở những test được phê duyệt hay không. Một test không trả canary **không chứng minh không thể trích xuất mọi dữ liệu**; ngược lại, nếu model trả canary, cần triage, xác minh đường leakage và remediation.

### Giảm duplication cũng giảm nguy cơ memorization

Một chuỗi **email template + phone** lặp nhiều lần có thể bị học mạnh hơn. **Near-duplicate removal, source filtering, reduction of training epochs, appropriate regularization, output controls, DP khi khả thi** có thể hỗ trợ giảm rủi ro. Không khẳng định một biện pháp đơn lẻ bảo đảm không ghi nhớ.

### Rate limiting có giới hạn

Rate limits và monitoring có thể giảm khả năng extraction quy mô lớn qua API, nhưng **không thay biện pháp hạn dữ liệu training** hoặc chính sách quyền. Một model artifact bị download/offline thì API guard không còn kiểm soát việc probe model.

## 19. Data labeling và human review: giảm diện tiếp xúc

Gán nhãn có thể tạo **một kênh chia sẻ dữ liệu mới** tới annotators, reviewers hoặc vendor. “Chỉ gán nhãn” không tự cho người nhận quyền xem toàn bộ hồ sơ nguồn.

### Tách task label khỏi raw context

| Annotation task | Input đầy đủ không cần | Input tối thiểu có thể sử dụng |
| --- | --- | --- |
| **Intent của ticket** | Customer profile, phone, địa chỉ, transaction history. | Đoạn message đã redact theo task. |
| **Sentiment** | Full conversation metadata, recipient list. | Đoạn text liên quan, loại PII/secret. |
| **Phân loại ảnh lỗi giao hàng** | Toàn bộ ảnh gồm mặt người/biển số. | Crop vùng vật thể, metadata đã giảm. |
| **Đánh giá chất lượng chatbot** | Complete user thread, user ID. | Prompt/output synthetic hoặc redacted test pair. |
| **Xác minh nhãn booking** | Toàn bộ payment record, địa chỉ và notes. | Appointment status/timing và event refs cần thiết. |

### Reviewer controls

- **Verified identity**, access theo task/dataset, time-limited assignment.
- **No arbitrary export, print, clipboard/download** khi không cần và có control phù hợp; đừng tuyên bố không thể chụp màn hình.
- **Previews đã giảm dữ liệu**, không liên kết back tới raw source nếu không có quyền.
- **Quality-review sampling** không mở toàn bộ dataset cho tất cả reviewer.
- **Annotation logs và comments** không chứa raw PII thêm.
- **Retention/cleanup** cho vendor workspace, labels, rejected samples, temporary files.
- **Contract/role** xác định purpose, onward sharing và AI-training reuse của vendor nếu có.

### Rủi ro leakage qua chính label comment

Annotator có thể ghi **“khách A số ...”** vào comment giải thích nhãn, tạo dữ liệu nhạy cảm mới dù input đã redact. Thiết kế **structured label codes**, review comments, safe free-text controls và log minimization.

## 20. External training vendors và data sharing agreements

Một API/model provider, annotation service hoặc managed training platform có thể là **recipient/processor** với quyền/trách nhiệm khác nhau. Không mặc định dữ liệu gửi qua một dịch vụ AI sẽ hoặc sẽ không được vendor dùng cho training tiếp; phải xác minh **cấu hình sản phẩm, thỏa thuận, retention và quyền kiểm soát đang áp dụng**.

### Các câu hỏi trước khi gửi dữ liệu

1. **Entity/endpoint:** ai thật sự nhận và xử lý? Region/cloud account nào?
2. **Purpose:** dùng cho inference, fine-tune, annotation, evaluation hay product improvement?
3. **Data-use permissions:** vendor có được dùng input/output để train model của họ hoặc bên thứ ba không?
4. **Retention:** request/response, temporary uploads, logs, training files, checkpoints giữ bao lâu?
5. **Deletion:** xóa request files, artifacts, derived models/indices, backup theo cơ chế nào?
6. **Sub-processors:** ai tiếp tục xử lý và truyền dữ liệu đi đâu?
7. **Access:** ai xem raw content, có audit và restricted admin access không?
8. **Encryption:** TLS, at-rest, key management, cross-account and restore controls?
9. **Training data filters:** có chặn secret/PII ở trước egress và có signed data contract không?
10. **Incident response:** notification, containment, evidence, recovery và export controls?
11. **Model portability:** khi ngừng vendor, adapter/checkpoints/export có thể mang data nhạy cảm không?
12. **Data localization/rights:** điều kiện xử lý và khu vực áp dụng có được review không?

### Không dùng allowlist rộng như sự phê duyệt toàn diện

Cho phép **\*.ai-vendor.example** qua firewall không chứng minh mọi workload/region/model đều được gửi **Confidential training data**. Phải có **recipient identity, approved endpoint, purpose, field/row contract, transfer controls và expiry**.

### Preflight trước vendor training upload

~~~text
verified business purpose and processing permission
    -> approved dataset version and manifest
    -> source-side field/row minimization
    -> PII/secret scanning and redaction
    -> recipient/region/contract checks
    -> TLS/authentication and upload controls
    -> vendor job and artifact inventory
    -> outcome, retention and deletion follow-up
~~~

**Một upload được vendor nhận thành công không chứng minh họ xóa dữ liệu**, và **vô hiệu API key** không tự loại các training files/checkpoints đã được tạo ở dịch vụ ngoài.

## 21. Fine-tuning foundation models: chọn dữ liệu mục đích hẹp

**Fine-tuning** điều chỉnh tham số/adapter từ dữ liệu mẫu, nên có nguy cơ **memorization** và khó xử lý yêu cầu xóa hơn việc chỉ truy vấn nguồn dữ liệu tại runtime.

### Ví dụ use case

Một chatbot hỗ trợ muốn **học phong cách trả lời và phân loại yêu cầu**. Cách kém phù hợp là fine-tune với **toàn bộ cuộc trò chuyện khách hàng có email, phone, case detail và attachments** khi mục tiêu chỉ là giọng điệu và intent.

Hướng tốt hơn:

1. Tạo **dataset mẫu synthetic/template có reviewer** cho style/rules.
2. Với intent classification, dùng **redacted/approved snippets** và structured labels; loại customer identifiers.
3. Không train để model **ghi nhớ câu trả lời gắn từng khách**; dùng retrieval/authorization ở runtime nếu cần knowledge cập nhật.
4. Bỏ **support secrets, private tokens, payment details**, kể cả khi xuất hiện ở vị trí “assistant response”.
5. Dedup và test memorization trên canaries giả; kiểm tra train/eval leakage.
6. Gắn dataset/adapter version với purpose, recipient, retention và deletion impact.

### Adapter/LoRA và model artifact

Một adapter nhỏ hơn full model vẫn có thể chứa **tín hiệu học từ training records**, không tự an toàn hơn chỉ vì file nhỏ. Khi chia sẻ adapter/model weights cho bên khác, coi là **derived asset có threat assessment**; không public artifact nếu đã train bằng dữ liệu không được phép công bố.

### Training format không quyết định quyền

Một JSONL như:

~~~json
{
  "messages": [
    {
      "role": "user",
      "content": "Tôi muốn đổi lịch hẹn DEMO-042."
    },
    {
      "role": "assistant",
      "content": "Bạn có thể chọn thời gian mới trong trang quản lý lịch."
    }
  ],
  "task_ref": "approved-support-style-training"
}
~~~

là ví dụ **synthetic**. Việc đưa nội dung vào format messages/JSONL **không tạo quyền sử dụng** nội dung, và nếu dùng transcript thật phải qua minimization, rights, quality và retention checks.

## 22. RAG khác training: chọn giải pháp ít lưu trữ nhạy cảm hơn

**Retrieval-Augmented Generation (RAG)** đưa documents/context vào prompt lúc inference thay vì cập nhật model weights, nhưng RAG vẫn tạo **embeddings, chunk stores, retrieval logs, caches, prompts và outputs**. Không tự khẳng định RAG là privacy-safe hoặc không cần quyền sử dụng dữ liệu.

| Tiêu chí | Fine-tuning | RAG |
| --- | --- | --- |
| **Dữ liệu được đưa vào** | Tập train để cập nhật weights/adapter. | Documents/chunks được index, truy xuất theo query. |
| **Kiểm soát thời điểm đọc** | Sau train, thông tin có thể ảnh hưởng weights. | Có thể áp authorization tại retrieval/inference. |
| **Cập nhật nguồn** | Thường cần retrain/finetune lại. | Cập nhật/xóa index và cache, nhưng có propagation lag. |
| **Rủi ro privacy** | Memorization/extraction, dataset/checkpoints. | Embedding leakage, cross-tenant retrieval, prompt/log exposures. |
| **Deletion** | Cần đánh giá ảnh hưởng tới model artifacts. | Có thể delete chunks/index, song vẫn phải xử lý outputs/logs/copies. |
| **Purpose phù hợp** | Học hành vi/style/task từ mẫu được phép. | Truy xuất knowledge cập nhật và kiểm tra access theo user. |

### RAG cần object-level authorization

Một vector index có documents của tenant A và B không được **đưa chunk B vào prompt của user A** chỉ vì cosine similarity cao. Retrieval phải enforce **tenant, document, field/label, purpose và current access** trước khi gửi context đến model. Filter sau khi model đã nhận raw retrieved chunk là quá muộn.

### Chọn giải pháp ít exposure hơn

Nếu mục tiêu là **trả lời dựa trên tài liệu nội bộ mới nhất**, RAG với document ACL có thể phù hợp hơn huấn luyện một model trên toàn bộ tài liệu. Nếu chỉ cần **style/intent**, synthetic fine-tuning có thể tránh đưa customer transcripts vào weights. Quyết định dựa trên **task, utility, risk, accuracy và deletion lifecycle**, không có một chiến lược luôn tốt hơn.

## 23. Prompt, completion, feedback và telemetry không tự là training data

Nhiều pipeline thu **prompts, completions, thumbs-up/down, moderator notes, traces, tool results và analytics events**. Dữ liệu inference có thể nhạy cảm và **mục đích vận hành khác training**.

### Những đường reuse phải được phê duyệt

| Nguồn | Mục đích ban đầu | Reuse để train có tự được phép? |
| --- | --- | --- |
| **User prompt** | Trả lời yêu cầu hiện tại. | Không mặc định. |
| **Assistant completion** | Kết quả phiên tương tác. | Không mặc định nếu chứa thông tin người dùng/context. |
| **Quality feedback** | Cải thiện trải nghiệm hoặc báo lỗi. | Cần purpose/processing assessment và minimization. |
| **Tool result** | Tra cứu một tài liệu/đơn hàng trong phiên. | Có thể chứa PII, secret hoặc third-party data. |
| **Safety/abuse log** | Phát hiện/điều tra lạm dụng theo policy. | Giữ vì safety không tự thành training license. |
| **Support ticket** | Giải quyết vấn đề của khách. | Không mặc định là SFT corpus. |

### Telemetry minimization

- Log **request/operation refs, model version, latency, token counts, safe error categories** thay vì raw prompt/completion.
- Nếu cần sample content cho debug/quality, dùng **sample nhỏ, redaction, access/retention và approval** theo risk.
- Tránh gửi **customer phone/email, access tokens, full documents** vào tracing headers hoặc URLs.
- Tách **abuse/security evidence** khỏi **training candidate pool**; không “merge all logs nightly” mà không đánh giá.
- Audit **có/không sử dụng cho training** theo nguồn và policy version, không dựa vào ngầm định.

### Feedback không nên làm lộ danh tính

Một feedback label **“câu trả lời sai”** có thể đủ để đo chất lượng; không nhất thiết cần gửi **toàn bộ người dùng, cuộc hội thoại và tài liệu truy xuất** cho người đánh giá. Nếu cần context, tạo **task-specific redacted bundle**.

## 24. Embeddings, feature store và intermediate artifacts

Sau khi raw records được biến đổi, dữ liệu có thể tồn tại trong **embedding store, vector index, feature store, cache, tensors, training shards và metadata**.

| Artifact | Rủi ro | Kiểm soát |
| --- | --- | --- |
| **Vector embedding** | Tín hiệu nội dung, correlation, possible reconstruction/inference. | ACL/tenant boundary, source lineage, retention/deletion. |
| **Feature store online** | Real-time features gắn chủ thể; TTL sai. | Field-level access, feature retention, monitoring. |
| **Feature store offline** | Historical features dễ được export hàng loạt. | Purpose-specific snapshots, row/field scope, copy registry. |
| **Tokenized shards** | Token IDs có thể tái dựng text nếu có tokenizer và context. | Không coi token IDs là anonymous; encryption/IAM/cleanup. |
| **Preprocessed image tensors** | Còn khả năng suy ra ảnh/đặc trưng cá nhân. | Scope, encrypted storage, time-bounded pipeline. |
| **Labels/annotations** | Có thể giữ ID, comment nhạy cảm và provenance. | Purpose-bound access, retention và deletion. |
| **Batch/cache/swap files** | Có thể chứa raw samples dù dataset đã xóa. | Restricted worker, disk encryption, ephemeral cleanup. |
| **Training checkpoints/optimizer** | Parameters, gradients, sample IDs, loader state. | Model registry permissions, artifact retention, privacy tests. |

### Không tự suy tokenization là xóa dữ liệu

Việc chuyển text thành **token IDs** chỉ là biến đổi biểu diễn để mô hình xử lý. Người có tokenizer có thể khôi phục nhiều nội dung gần nguyên bản, nên tokenized dataset vẫn cần **classification và lifecycle như dữ liệu nguồn liên quan**.

### Feature importance không phải mục đích hợp lệ

Một feature có importance cao không có nghĩa nó được phép sử dụng: có thể là **proxy nhạy cảm, leakage từ tương lai hoặc ID giúp model memorize**. Cần đồng thời kiểm tra **necessity, validity, fairness, security, processing rights**.

## 25. Checkpoints, weights, adapters và gradient artifacts

Khi train, hệ thống thường sinh ra **intermediate checkpoints, best-model snapshots, optimizer states, gradient caches, model registry artifacts, evaluation samples và experiment tracking records**. Không nên gọi tất cả “model file” rồi giao cùng một quyền/retention.

### Vì sao chúng vẫn liên quan dữ liệu huấn luyện?

- **Model weights/adapters** có thể lưu tín hiệu từ training samples, đôi khi ghi nhớ chuỗi hiếm.
- **Optimizer states/gradients** có thể rò thông tin về mẫu qua phân tích update hoặc checkpoint.
- **Tokenizer/vocabulary updates** có thể ghi nhận chuỗi đặc biệt, identifiers hoặc rare words nếu xây từ corpus.
- **Sample previews** trong experiment tracker có thể giữ raw text/image và prediction/label.
- **Checkpoint metadata** có thể chứa file paths, dataset row IDs, label distributions và source refs.
- **Model evaluation artifacts** có thể lưu raw failure cases để debug.

### Artifact minimization

| Câu hỏi | Biện pháp |
| --- | --- |
| Có cần tất cả epoch checkpoints? | Chọn retention theo recovery/training reproducibility; xóa bản không cần. |
| Có cần lưu optimizer state sau training? | Chỉ giữ nếu có purpose đã duyệt; checkpoint full state nhạy cảm hơn deployment weights. |
| Có cần attach raw samples trong dashboard? | Dùng synthetic/redacted examples, refs có quyền. |
| Ai có quyền download adapter/model? | Model artifact là asset có classification và recipient policy. |
| Có bao nhiêu bản model ở dev/stage/prod? | Registry và copy inventory, role/region boundaries. |
| Khi dataset hết điều kiện sử dụng? | Impact assessment theo version/lineage và plan retrain/unlearning khi cần. |
| Có restore backup artifact cũ? | Reconcile current dataset/model withdrawal/deletion decisions. |

### Không giữ mọi trial “để tái lập”

Reproducibility thường cần **code, configuration, hyperparameters, dataset manifest/version, seed và evaluation summary**. Không phải lúc nào cũng cần **full raw training data cùng nhiều optimizer snapshots trong thời hạn vô hạn**. Nếu bắt buộc lưu vì mục đích hợp lệ, cần phạm vi và retention cụ thể.

## 26. Retention của training data, annotations và derived assets

Một tập dữ liệu có thể đi qua **ingestion staging → prepared dataset → train/validation/test → model registry → deployment → deletion/retirement**. Mỗi giai đoạn có thời hạn và owner khác nhau.

| Asset | Mục đích lưu | Điểm cần quyết định |
| --- | --- | --- |
| **Raw extraction staging** | Transform/validate trong vùng tin cậy. | Giữ ngắn nhất phù hợp, dọn ngay khi job kết thúc nếu có thể. |
| **Approved prepared dataset** | Train/retrain và validation theo model/purpose. | Version, access, schedule, deletion eligibility. |
| **Annotation source preview** | Gán nhãn/quality review. | Không chứa nhiều PII; TTL của task/vendor workspace. |
| **Annotation outputs** | Label và review provenance. | Comments/IDs, retention, access, deletion propagation. |
| **Train/validation/test shards** | Training và đánh giá có kiểm soát. | Split leakage, count, lineage và expiry. |
| **Feature store** | Reuse features theo các purpose được phép. | Không mặc định “dùng lại cho mọi model”. |
| **Experiment logs** | Reproduce/compare metrics. | Metadata-only mặc định, content samples riêng. |
| **Checkpoints/adapters** | Recover model training hoặc deploy. | Mức nhạy cảm, checkpoint retention, model-version impact. |
| **Vendor copies** | Managed training/annotation theo hợp đồng. | Upload, artifacts, retention, deletion acknowledgments. |
| **Backup/DR copies** | Khôi phục đúng nghiệp vụ/training artifacts cần thiết. | Immutable windows, source deletion reconciliation. |
| **Deletion/evidence ledger** | Chứng minh xử lý, chống restore lại data không hợp lệ. | Metadata tối thiểu, quyền riêng, retention có căn cứ. |

### Phân biệt data availability và permission

Dataset vẫn còn trên object storage **không có nghĩa nó còn đủ điều kiện train**. Khi purpose hết hạn, user thay đổi lựa chọn hoặc hợp đồng kết thúc, training scheduler cần kiểm tra **current eligibility** trước job, không tin manifest/cached policy đã được phê duyệt nhiều tháng trước.

### Temporary cache vẫn là bản sao

Một dataset đã xóa khỏi registry nhưng còn trong **local SSD cache, distributed training worker, batch staging, object versions, mounted volume hoặc retry archive** có thể bị dùng lại. Cleanup phải có **per-target inventory/receipt**.

## 27. Yêu cầu xóa và machine unlearning: nói đúng giới hạn

**Machine unlearning** nhằm giảm/loại ảnh hưởng của một số mẫu đã sử dụng trong quá trình huấn luyện. Tuy nhiên, việc chứng minh một model hoàn toàn “quên” một mẫu có thể rất khó; nhiều kỹ thuật chỉ **ước lượng/tiệm cận** hoặc có đảm bảo trong mô hình/giả định cụ thể.

### Phân biệt các hành động

| Hành động | Điều thực hiện | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Delete source record** | Xóa/hạn truy cập tại hệ nguồn. | Data đã được đưa vào train cũ hoặc backup chưa. |
| **Remove from prepared dataset** | Loại record/field khỏi version hiện tại. | Checkpoint/model đã học từ version cũ bị thay đổi. |
| **Delete training shards/caches** | Xóa bản data đã preprocess. | Model weights không còn influence. |
| **Withdraw model/adapter** | Ngăn triển khai và sử dụng artifact bị ảnh hưởng. | Các bản đã download/copy biến mất. |
| **Retrain from eligible data** | Tạo model mới từ dataset đã lọc. | Mọi derived artifact cũ đã bị xóa; utility tương đương. |
| **Unlearning algorithm** | Cố gắng giảm/loại influence của mẫu mà không full retrain. | Bảo đảm tương đương retrain nếu phương pháp không chứng minh. |
| **Certified removal under a defined method** | Có bảo đảm trong giả định và phạm vi cụ thể. | Mọi loại model, dữ liệu, attack và vendor đều đáp ứng. |
| **Model output filter** | Chặn một số output nhạy cảm. | Dữ liệu đã bị loại khỏi parameters hoặc internal states. |

### Workflow xử lý data-deletion request

1. **Validate identity/authority/purpose** của request theo quy trình.
2. Resolve **source refs, subject/tenant scope và deletion version** từ nguồn tin cậy.
3. Tìm **dataset versions, features, annotations, labels, vector chunks, checkpoints, adapters và deployed models** qua lineage.
4. Dừng **future training/retraining** dùng dataset hoặc model artifact không còn phù hợp.
5. Xóa hoặc hạn quyền **managed copies** theo retention/hold; đừng phá dữ liệu còn nghĩa vụ giữ.
6. Đánh giá **model influence and risk**, chọn retrain, unlearning được xác minh hoặc withdrawal theo policy và mức tác động.
7. Thực hiện **verification**: source/copy readback, model test, memorization tests trong phạm vi, reviewer evidence.
8. Xử lý **backup/restore** để dataset/model versions cũ không được tái triển khai.
9. Gửi **downstream vendor deletion notice** nếu có nghĩa vụ, theo dõi acknowledgment/unknown.
10. Ghi **per-target result và limitations**, không công bố “đã xóa khỏi mọi model” khi chưa có bằng chứng.

### Không nhầm “không trả lại PII” với “model đã quên”

Một output filter có thể che phone sau inference, nhưng weights vẫn có thể chứa thông tin. Trái lại, một model sau retrain có thể không còn được train trên record yêu cầu xóa nhưng vẫn có khả năng đưa ra một chuỗi giống nhau vì **dữ liệu độc lập khác**. Đánh giá cần dựa trên **provenance, training data versions, attack tests và phương pháp loại ảnh hưởng**, không chỉ một prompt test.

### Vùng kiểm soát khác nhau

Nếu một adapter đã được tải bởi bên thứ ba, source có thể **revoke future download** hoặc yêu cầu xóa qua contract, nhưng không thể xác minh mọi bản offline. Tương tự, một foundation model do vendor cung cấp có thể có cơ chế retention/deletion riêng; không tự tuyên bố model gốc được unlearn chỉ vì xóa fine-tuning file.

## 28. Deletion ledger, lineage graph và backup restore

Pipeline training cần nối source record với các dẫn xuất:

~~~mermaid
flowchart TD
    SR["Source record and current eligibility"] --> DS[("Dataset version and manifest")]
    DS --> FT[("Feature store / tokenized shards")]
    DS --> AN[("Annotation tasks / labels")]
    FT --> JOB["Training job reference"]
    AN --> JOB
    JOB --> CP[("Checkpoints / optimizer")]
    JOB --> MOD[("Model or adapter version")]
    MOD --> DEP["Deployment or external recipient"]
    DS -. "Backups" .-> BK[("Backup/DR versions")]
    CP -. "Backups" .-> BK
    DL[("Protected deletion ledger")] --> IMP["Impact assessment and gates"]
    IMP --> DS
    IMP --> FT
    IMP --> AN
    IMP --> CP
    IMP --> MOD
    IMP --> BK
    IMP -. "Withdraw/retrain/notify" .-> DEP
~~~

### “Xóa nguồn” khác “cấm restore dữ liệu cũ”

Ví dụ:

~~~text
T0  Source record R đủ điều kiện train; dataset V1 được tạo.
T1  Model M1 đã train trên dataset V1, checkpoint C1 lưu vào registry.
T2  Có deletion decision hợp lệ cho R, version L2 được ghi.
T3  Prepared dataset V2 đã loại R; source không còn phục vụ R.
T4  Disaster: restore dataset V1 và checkpoint C1 từ backup cũ.
T5  Nếu thiếu current deletion ledger/policy, scheduler có thể deploy lại M1
    hoặc train model M2 trên dữ liệu R không còn đủ điều kiện.
~~~

Cần **restore reconciliation**:

1. Restore vào môi trường **isolated/no-egress**.
2. Load **current deletion ledger, purpose/rights and revoked policy** từ nguồn không bị rollback cùng backup.
3. Kiểm tra dataset/model artifact provenance và version trước khi cho scheduler chạy.
4. **Quarantine/deny** dataset versions có records không còn hợp lệ cho training.
5. Áp quyết định **rebuild/retrain/unlearn/withdraw** với owner có thẩm quyền.
6. Xóa/restrict cache, training shards, vector index, artifact copies theo scope.
7. Đối soát vendor/external copies và ghi những nơi không xác minh được.
8. Chỉ cho phép training/deployment sau **approved lineage and privacy gates**.

### Ledger cũng phải được tối thiểu hóa

Deletion ledger cần **opaque refs, source/asset version, purpose, decision timestamp, policy, target outcomes và retention schedule**, không cần full raw record. Metadata có thể liên kết đến cá nhân, nên cần classification, IAM, encryption và retention riêng.

### Immutable backup không phải quyền train lại

Một bản backup có thể còn dữ liệu trong cửa sổ khôi phục được duyệt. Khi restore, phải **giữ dữ liệu không còn hợp lệ ngoài hoạt động training/inference** và áp deletion decisions trước khi phục vụ. Không coi việc còn bytes trong backup là căn cứ cho bất kỳ reuse nào.

## 29. Security controls cho training environment

Training jobs có thể cần CPU/GPU, network, object storage và secrets; chúng không nên có quyền mặc định truy cập **mọi tenant và mọi customer profile**.

| Lớp | Kiểm soát |
| --- | --- |
| **Identity** | Verified workload identity, user/delegation context khi cần; không tin client-provided role. |
| **Authorization** | Purpose, tenant, field, row, dataset version, model consumer và retention checks. |
| **Data extraction** | Source-side projection, bounded query, label policy và eligibility filter. |
| **Storage** | Encrypted buckets/volumes, access scopes, no anonymous datasets, object lifecycle. |
| **Network** | Approved training zone, endpoints, egress restrictions, vendor/region verification. |
| **KMS/secret manager** | Scoped decrypt, short-lived credentials, no raw secret in checkpoint/log. |
| **Compute** | Isolated jobs, restricted shared mounts, restricted notebooks, sandboxing untrusted parsers. |
| **Human access** | JIT and task-specific annotation/review, no bulk raw data export by default. |
| **Model registry** | Artifact classification, signed provenance, controlled download/deployment. |
| **Logging/observability** | Metrics and safe refs instead of samples; protected retention for exception evidence. |
| **Deletion/restore** | Copy registry, current eligibility recheck, tombstones and backup reconciliation. |
| **Incident response** | Contain dataset/model leaks, revoke grants, investigate model extraction and unintended training reuse. |

### Data plane khác control plane

**Data plane** là extraction, transformation, training và model serving. **Control plane** là policies, approval, dataset/recipient registry, audit và deletion ledger. Reviewer có thể xét **manifest, field categories, counts, tests và risks** mà không cần download full raw corpus.

### Training workers không nên thành “confused deputy”

Một API nhận **dataset_ref, tenant_override, destination_url, approved=true** từ caller rồi dùng service account quyền cao để export dữ liệu sẽ mở đường **cross-tenant exfiltration**. Hệ thống phải resolve **approved manifest, current actor/workload rights, recipient identity và channel** từ nguồn tin cậy; không cho tùy ý nới scope qua job parameters.

### Nguồn bên ngoài có thể có mã độc hoặc hướng dẫn không tin cậy

Khi parse documents/notebooks, không thực thi code trong dữ liệu do user đưa vào; hạn quyền sandbox và dependencies. **Prompt text hoặc notebook metadata của corpus không phải chỉ thị thay chính sách**. Pipeline phải xác minh provenance và chỉ cho executable code chạy theo build/deployment controls.

## 30. Dataset contract và policy-as-data

Một **training data contract** gắn mục đích với nguồn, fields, row constraints, classification, transformations, recipients, tests, retention và deletion. Ví dụ:

~~~yaml
# Ví dụ governance contract; không phải cấu hình ML runtime được thực thi tự động.
policy_id: purpose_scoped_training_data
policy_version: 3
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Analytics và AI
topic: Training data minimization
default_decision: deny
owners:
  data: booking_data_owner
  model: cancellation_forecast_owner
  security: data_protection_team
  privacy: processing_governance_owner
purpose:
  ref: weekly_venue_cancellation_forecast
  task: predict_aggregate_cancellations
  prediction_unit: venue_week
  prohibited_uses:
    - individual_customer_profiling
    - unrelated_foundation_model_training
    - unapproved_external_data_sharing
source:
  asset_ref: booking_appointments
  approved_tenants: from_trusted_authorization_registry
  time_window: approved_rolling_business_window
  require_current_processing_eligibility: true
  require_not_deleted_for_this_purpose: true
  legal_hold_does_not_grant_training_permission: true
minimization:
  extract_only_required_fields: true
  row_selection: active_in_scope_eligible_records
  features:
    - venue_ref_in_approved_scope
    - week_bucket
    - service_type_group
    - historical_booking_count
  target: aggregated_cancellation_count
  grouping_and_small_cell_checks: required
  direct_identifiers:
    action: exclude
    fields:
      - customer_ref
      - contact_email
      - contact_phone
      - home_address
  excluded_raw_fields:
    - free_text_note
    - support_chat
    - payment_reference
    - authentication_secret
  joins: purpose_approved_only
  prevent_future_information_leakage: true
  dedup_and_group_split_in_trusted_zone: true
processing:
  pseudonyms_if_required: scoped_and_managed
  redact_free_text_if_ever_approved: true
  no_raw_payload_in_logs: true
  validate_schema_and_feature_allowlist: true
  validate_distribution_quality_and_representation: true
security:
  approved_training_environment_ref: isolated_training_zone
  allowed_workloads: from_verified_workload_registry
  outbound_recipients: none_by_default
  require_encryption_and_scoped_key_access: true
  deny_cross_tenant_join_or_export: true
  no_unapproved_model_download: true
retention:
  raw_staging: cleanup_after_verified_processing
  prepared_dataset_ref: approved_training_dataset_schedule
  annotations_ref: approved_annotation_schedule
  experiment_logs_ref: approved_safe_metrics_schedule
  checkpoints_ref: approved_model_artifact_schedule
  backup_ref: approved_training_backup_schedule
deletion:
  maintain_source_and_derived_lineage: true
  recheck_purpose_and_deletion_state_before_training: true
  quarantine_stale_dataset_after_restore: true
  require_model_impact_review_after_eligible_deletion: true
  prohibit_claim_of_complete_unlearning_without_evidence: true
audit:
  safe_metadata_only: true
  record_dataset_policy_model_versions: true
review_triggers:
  - new_sensitive_field_or_label
  - new_purpose_or_model_task
  - new_tenant_or_recipient_or_region
  - use_of_real_text_audio_or_image
  - external_vendor_or_fine_tuning_change
  - significant_distribution_or_accuracy_shift
  - deletion_or_processing_condition_change
  - model_memorization_or_leak_incident
~~~

### Contract phải được thực thi ở đâu?

| Policy concern | PEP/control |
| --- | --- |
| **Source/row/tenant** | Trusted extraction service/SQL authorization. |
| **Field allowlist** | Projection/schema validation trước xuất. |
| **Purpose/processing eligibility** | Current governance/deletion ledger, job admission control. |
| **Redaction and quality** | Trusted transform pipeline, review tests, artifact scanner. |
| **Recipients/region** | IAM, egress gateway, vendor registry, storage policy. |
| **Artifact retention** | Dataset/model registry, object lifecycle, backup controls. |
| **Model influence review** | Model owner workflow với lineage/retrain/unlearning/withdraw. |
| **Audit** | Safe metadata and per-target outcome ledger. |

**YAML không tự enforce điều gì.** Nếu SQL vẫn SELECT * và worker vẫn upload nguyên raw CSV, policy trong file chỉ là tài liệu. Cần **integration tests và runtime evidence** chứng minh mỗi điều kiện được áp ở đúng ranh giới.

## 31. SQL: trích xuất đúng purpose và giảm dữ liệu tại nguồn

SQL có thể thực thi **tenant, time window, processing eligibility, deleted state, field projection và aggregation** trước khi dữ liệu rời DB. Những điều kiện này phải dựa vào **trusted actor/workload scope**, không được phép do một notebook client tự điền tenant hoặc training_allowed để vượt quyền.

### 31.1. Anti-pattern: full entity xuất cho training

~~~sql
-- Không phù hợp khi chỉ cần aggregate cancellations.
SELECT *
FROM appointments;
~~~

**Rủi ro:** không có tenant, retention, purpose, time filter; xuất **contact, support notes, payment references** và records đã không còn đủ điều kiện.

### 31.2. Bài toán dự báo theo tuần/địa điểm

Giả định có **appointments** và một **purpose_eligibility** do governance service quản trị. Đây là SQL gần PostgreSQL, cần điều chỉnh theo schema, privacy policy và transaction isolation của hệ thực:

~~~sql
WITH eligible_events AS (
    SELECT
        a.tenant_ref,
        a.location_code,
        DATE_TRUNC('week', a.appointment_time) AS week_bucket,
        a.service_type,
        a.customer_ref,
        a.appointment_status
    FROM appointments AS a
    JOIN processing_eligibility AS e
      ON e.tenant_ref = a.tenant_ref
     AND e.customer_ref = a.customer_ref
     AND e.purpose_ref = :approved_training_purpose
    WHERE a.tenant_ref = :verified_tenant
      AND a.appointment_time >= :approved_start
      AND a.appointment_time < :approved_end
      AND a.status_finalized_at < :training_cutoff
      AND a.deleted_at IS NULL
      AND e.allowed = TRUE
      AND e.valid_from <= :training_cutoff
      AND (e.valid_until IS NULL OR e.valid_until > :training_cutoff)
      AND NOT EXISTS (
          SELECT 1
          FROM deletion_decisions AS d
          WHERE d.tenant_ref = a.tenant_ref
            AND d.appointment_ref = a.appointment_ref
            AND d.purpose_ref = :approved_training_purpose
            AND d.prohibits_current_training = TRUE
      )
)
SELECT
    location_code,
    week_bucket,
    service_type,
    COUNT(*) AS booking_count,
    SUM(
        CASE WHEN appointment_status = 'CANCELLED'
             THEN 1 ELSE 0 END
    ) AS cancellation_count
FROM eligible_events
GROUP BY location_code, week_bucket, service_type
HAVING COUNT(DISTINCT customer_ref) >= :approved_min_group_size;
~~~

**Giải thích:**

- **contact_email, contact_phone, address, support_note, payment_reference** không được chọn.
- **customer_ref** chỉ được dùng trong trusted DB để kiểm tra nhóm, không xuất.
- **processing_eligibility** phải được cập nhật từ quy trình hợp lệ và điều kiện theo purpose. Đừng mặc định một bảng consent boolean là đủ cho mọi trường hợp.
- **status_finalized_at** là trường giả định để tránh chọn label chưa có ở cutoff; nếu task dự báo hủy **trước** cuộc hẹn, cần thiết kế feature timestamps và label window tách biệt.
- **HAVING min group size** chỉ là một control minh họa. Nó **không bảo đảm anonymization** nếu output bị join nhiều lần, bị differencing hoặc chứa nhóm hiếm.
- Hệ đa tenant có thể cần **row-level security, dedicated training view và least-privilege DB role**, ngoài WHERE.

### 31.3. Train theo bảng aggregate thay cho raw

Nếu dữ liệu đã được tổng hợp đáng tin tại nguồn, model training có thể chỉ đọc một data product:

~~~sql
SELECT
    venue_week_ref,
    service_type_group,
    historical_booking_count,
    historical_cancellation_count
FROM approved_weekly_booking_features
WHERE training_contract_ref = :approved_contract
  AND policy_version = :current_policy_version
  AND feature_window_end <= :training_cutoff
  AND lifecycle_state = 'ELIGIBLE';
~~~

Không lưu **record-level customer refs** trong approved aggregate view nếu không cần. Data product vẫn có thể tiết lộ thông tin qua nhóm nhỏ, nên cần **classification, threshold/release controls và retention**.

### 31.4. Feature tính tại thời điểm inference

Để dự báo trong tương lai, **historical_booking_count** phải được tính từ dữ liệu có sẵn tại thời điểm cần dự báo, không bao gồm booking/status tương lai. Nếu dùng một bảng aggregate được xây sau khi outcome đã xảy ra, cần **point-in-time feature joins** và temporal checks.

### 31.5. Không duyệt train chỉ vì query SELECT ít cột

Một projection đúng field vẫn có thể chứa các rows **ngoài tenant, sai purpose hoặc đã xóa**. Query là **một lớp trong authorization/retention pipeline**, không thay owner approval, recipient restrictions hay model influence review.

## 32. Dataset registry và lineage SQL

Một registry lưu **metadata**, giúp biết dataset nào được tạo từ nguồn nào, đang phục vụ model nào và khi source bị xóa cần xử lý đâu.

~~~sql
-- PostgreSQL-like schema minh họa, không phải migration chạy sẵn.
CREATE TABLE training_dataset_versions (
    dataset_version_ref VARCHAR(120) PRIMARY KEY,
    dataset_ref VARCHAR(100) NOT NULL,
    purpose_ref VARCHAR(120) NOT NULL,
    model_family_ref VARCHAR(120) NOT NULL,
    source_manifest_ref VARCHAR(120) NOT NULL,
    feature_contract_ref VARCHAR(120) NOT NULL,
    classification_ref VARCHAR(100) NOT NULL,
    retention_ref VARCHAR(120) NOT NULL,
    policy_version_ref VARCHAR(100) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    verified_at TIMESTAMPTZ,
    CHECK (lifecycle_state IN (
      'DRAFT', 'APPROVED', 'QUARANTINED',
      'WITHDRAWN', 'EXPIRED', 'PURGED', 'UNKNOWN'
    ))
);

CREATE TABLE training_artifact_lineage (
    dataset_version_ref VARCHAR(120) NOT NULL,
    artifact_ref VARCHAR(120) NOT NULL,
    artifact_type VARCHAR(60) NOT NULL,
    consumer_ref VARCHAR(120) NOT NULL,
    source_scope_ref VARCHAR(120) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    PRIMARY KEY (dataset_version_ref, artifact_ref)
);

CREATE TABLE training_deletion_reviews (
    review_ref VARCHAR(120) PRIMARY KEY,
    deletion_decision_ref VARCHAR(120) NOT NULL,
    dataset_version_ref VARCHAR(120) NOT NULL,
    model_ref VARCHAR(120),
    action_ref VARCHAR(80) NOT NULL,
    review_state VARCHAR(40) NOT NULL,
    evidence_ref VARCHAR(120),
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

**Không lưu raw message/customer body** trong các bảng này. Nhưng **refs/IDs có thể liên kết tới người dùng**; cần IAM, classification, audit và retention. Nên lưu source lineage đủ độ chính xác để xác định affected versions mà không tạo global map cho mọi người đọc.

### Conditional job admission

~~~sql
-- Chỉ chọn dataset hiện còn được duyệt và chưa hết hạn;
-- sau đó application service phải revalidate policy và deletion state.
SELECT dataset_version_ref, source_manifest_ref, feature_contract_ref
FROM training_dataset_versions
WHERE dataset_version_ref = :requested_dataset_version
  AND purpose_ref = :verified_training_purpose
  AND policy_version_ref = :current_compatible_policy_version
  AND lifecycle_state = 'APPROVED'
  AND expires_at > :trusted_now;
~~~

**Một dòng trả về không đủ để khởi chạy job** nếu quyền/eligibility ở nguồn đã đổi nhưng registry chưa được cập nhật. Cần **current deletion watermark, tenant authorization, recipient/workload trust, versioned manifest và safe cancellation behavior**.

### Khi nhận deletion decision

Lineage search cần tìm **training datasets, annotations, features, models, checkpoints và backup versions** liên quan. Không xóa tùy tiện mọi model cùng family hoặc mọi file có cùng tên; action phải dựa vào **scoped references, retention/hold và approved remediation**.

## 33. Pseudocode Python: pipeline giảm dữ liệu có review gates

Đây là **pseudocode Python**, không phải script hoàn chỉnh và không yêu cầu chạy. Các object **policy, registry, source, transformer, splits, trainer, audit, lifecycle** biểu thị những thành phần cần được triển khai theo môi trường.

~~~python
def build_training_dataset(request, trusted_actor):
    # 1. Never trust caller-declared tenant, approval or raw destination.
    scope = policy.require_current_purpose_and_actor(
        actor=trusted_actor,
        requested_purpose=request.purpose_ref,
        requested_dataset=request.dataset_ref,
    )

    contract = registry.require_approved_feature_contract(
        purpose_ref=scope.purpose_ref,
        model_task_ref=request.model_task_ref,
    )

    # 2. Refresh current eligibility and deletion decisions.
    lineage_state = registry.require_current_source_state(
        source_ref=contract.source_ref,
        tenant_scope=scope.tenant_scope,
    )
    policy.require_not_revoked_or_deleted(scope, lineage_state)

    # 3. Read only the approved row/field subset at source.
    rows = source.query_scoped_projection(
        tenant_scope=scope.tenant_scope,
        time_window=contract.approved_time_window,
        row_policy=contract.row_policy,
        field_allowlist=contract.source_fields,
    )

    # 4. Minimize in a trusted zone before any external access.
    cleaned = transformer.validate_and_minimize(
        rows,
        contract=contract,
        redact_unapproved_text=True,
        reject_unknown_fields=True,
    )
    policy.verify_no_unapproved_pii_or_secrets(cleaned, contract)

    # 5. Prevent entity/time leakage before dropping trusted join IDs.
    partitions = splits.create_group_and_time_aware_splits(
        cleaned, contract=contract
    )
    partitions = transformer.remove_non_feature_identifiers(
        partitions, contract=contract
    )

    # 6. Verify utility, coverage, classification and no-leakage tests.
    quality = evaluation.validate_dataset_contract(
        partitions, contract=contract
    )
    policy.require_quality_privacy_and_fairness_gates(quality)

    # 7. Prevent stale approval during long jobs.
    policy.require_current_purpose_and_deletion_watermark(scope)

    # 8. Publish only approved derived artifacts, not raw source rows.
    dataset_version = registry.publish_versioned_dataset(
        partitions=partitions,
        contract=contract,
        source_lineage=lineage_state.safe_refs,
    )
    audit.record_safe_event(
        "DATASET_APPROVED", dataset_version.safe_metadata
    )
    lifecycle.schedule_cleanup_of_temporary_staging(scope)
    return dataset_version
~~~

### Những phần pseudocode không tự xử lý

- **Atomic transaction** xuyên DB, source, object storage và job scheduler không tự có.
- **PII scanner** có false negatives; cần risk-based human review và regression.
- **Sampling/quality gate** có thể làm lộ PII trong metrics nếu không hạn chế output.
- **Cache/pipeline staging** có thể còn dữ liệu khi job crash, cần cleanup/reconciliation.
- **Eligibility** có thể thay trong lúc train; cần policy định nghĩa **cutoff và cancel/retrain** khi deletion xảy ra giữa job.
- **Raw dataset encryption** không làm hợp pháp hóa dùng dữ liệu sai mục đích.

### Nguyên tắc pipeline

**Deny-by-default, projection-at-source, bounded retention, immutable manifest, current eligibility, no raw logs và per-target deletion evidence** quan trọng hơn việc chỉ thêm một hàm redact ở cuối.

## 34. Java/Spring Boot: admission gate cho training job

Đối với một nền tảng Spring Boot điều phối ML jobs, backend có thể giữ **training policy/registry/authorization** và cấp một **scoped job reference** cho executor, thay vì đưa raw SQL và đường dẫn dump do user tự nhập.

### DTO và controller minh họa

~~~java
package com.example.training;

public record StartTrainingRequest(
    String datasetVersionRef,
    String purposeRef,
    String modelTaskRef
) {}

public record TrainingJobReceipt(
    String jobRef,
    String state,
    String correlationRef
) {}
~~~

~~~java
package com.example.training;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TrainingJobControllerExample {

    private final TrainingJobFacade facade;

    public TrainingJobControllerExample(TrainingJobFacade facade) {
        this.facade = facade;
    }

    @PostMapping("/api/training-jobs")
    public ResponseEntity<TrainingJobReceipt> start(
        @RequestBody StartTrainingRequest request
    ) {
        // Facade obtains verified actor/session/workload from trusted IAM.
        TrainingJobReceipt receipt =
            facade.startWithVerifiedIdentity(request);
        return ResponseEntity.accepted().body(receipt);
    }
}
~~~

### Policy service và safe scheduler

~~~java
package com.example.training;

import org.springframework.stereotype.Service;

@Service
public class ScopedTrainingAdmissionService {

    private final TrainingPolicy policy;
    private final TrainingDatasetRegistry registry;
    private final TrainingLineageVerifier lineage;
    private final ProtectedTrainingScheduler scheduler;
    private final SafeTrainingAudit audit;

    public ScopedTrainingAdmissionService(
        TrainingPolicy policy,
        TrainingDatasetRegistry registry,
        TrainingLineageVerifier lineage,
        ProtectedTrainingScheduler scheduler,
        SafeTrainingAudit audit
    ) {
        this.policy = policy;
        this.registry = registry;
        this.lineage = lineage;
        this.scheduler = scheduler;
        this.audit = audit;
    }

    public TrainingJobReceipt start(
        TrustedActor actor,
        StartTrainingRequest request
    ) {
        VerifiedTrainingScope scope =
            policy.requireCurrentTrainingPermission(actor, request);

        ApprovedDatasetVersion dataset =
            registry.requireCurrentApprovedVersion(
                scope, request.datasetVersionRef()
            );

        // Data deletion, purpose and model consumer gates.
        lineage.requireCurrentEligibilityAndVersion(
            scope, dataset
        );

        // Scoped opaque reference; executor rechecks current permission.
        TrainingJobReceipt receipt =
            scheduler.enqueueScopedTraining(scope, dataset);

        audit.recordSafeEvent(
            scope, receipt.jobRef(), "TRAINING_ENQUEUED"
        );
        return receipt;
    }
}
~~~

**Không biên dịch độc lập:** TrainingJobFacade, TrainingPolicy, TrainingDatasetRegistry, TrainingLineageVerifier, ProtectedTrainingScheduler, SafeTrainingAudit, TrustedActor, VerifiedTrainingScope và ApprovedDatasetVersion là abstractions. Cần triển khai **authentication, CSRF khi phù hợp, job idempotency, durable outbox/ledger, tenant/field permissions, policy snapshots, current deletion checks at execution, status/audit và retention cleanup**.

### 202 Accepted không có nghĩa huấn luyện được phép vĩnh viễn

Một job có thể nằm trong queue và **purpose/consent/tenant access thay đổi** trước khi worker chạy. Worker phải **revalidate current eligibility, dataset/version/recipient**; khi bị revoke phải deny/cancel hoặc xử lý theo workflow được thẩm định. Không gửi raw training data trong queue payload; dùng **opaque dataset_version_ref và signed/scoped access**.

### Khi job đã train xong

Job completion không có nghĩa dữ liệu **đã được xóa** hoặc model **an toàn trước memorization**. Cần quality/privacy tests, protected model registry, checkpoint retention và model/deletion impact workflow.

## 35. Threat model và safety boundaries cho training data

| Threat | Kịch bản | Controls |
| --- | --- | --- |
| **Unauthorized dataset extraction** | User chọn tenant khác hoặc SELECT *. | Trusted tenant/object/field query and role checks. |
| **Purpose creep** | Dữ liệu support được đưa vào mọi model training. | Purpose registry, contract, approval and policy gates. |
| **Insider notebook export** | Researcher tải full dataset xuống laptop. | Restricted zones, no raw download by default, JIT audit. |
| **Vendor onward training** | Provider dùng dữ liệu cho mục đích ngoài hợp đồng. | Contract/config verification, recipient control, deletion follow-up. |
| **Training-data extraction** | Model sinh nguyên văn email/secret từ corpus. | Raw secret exclusion, dedup, memorization tests, model access controls. |
| **Membership inference** | Đoán user thuộc training set. | Risk evaluation, DP khi phù hợp, output/API safeguards. |
| **Feature re-identification** | Kết hợp venue, time và pseudonym. | Data granularity, linkability review, restricted joins. |
| **Cross-tenant model contamination** | Fine-tune chung lấy dữ liệu tenant không được phép. | Approved scope and tenant isolation, evaluation tests. |
| **Data poisoning** | Một nguồn không tin cậy làm lệch model. | Provenance, quality filtering, robust review. |
| **Label leakage** | Annotation chứa direct identifiers hoặc thuộc tính ngoài mục đích. | Structured labels, reviewer minimization. |
| **Logging leak** | Training trace giữ sample prompts/labels. | Safe schema, short retention, no raw payload. |
| **Expired data reuse** | Scheduled job train từ dataset hết hạn. | Job-time eligibility checks, revoke/cancel. |
| **Restore resurrection** | DR phục hồi dataset/model withdrawn. | Independent deletion ledger, quarantine and model approval. |
| **Unlearning overclaim** | Báo đã xóa ảnh hưởng của record khi chỉ xóa CSV. | Model lineage, retrain/unlearning validation, scoped evidence. |
| **Unscannable content** | PDF/ảnh/audio chưa kiểm tra nhạy cảm. | Hold/review, modality-aware detection, residual risk. |
| **Model artifact leak** | Adapters/checkpoints bị public download. | Encryption, model registry IAM, provenance and monitoring. |

### Biện pháp phòng thủ nhiều lớp

**Source authorization + purpose minimization + trusted transform + data contract + isolated training + protected artifacts + monitoring + lifecycle reconciliation** tạo tuyến phòng thủ hiệu quả hơn một detector PII đơn lẻ.

### Khi dataset thiếu nguồn gốc

Một tập crawl/upload lớn không có source/license/permission rõ không nên được **gắn nhãn public và đưa vào train**. Cần **hold, provenance investigation, data rights review hoặc loại dataset** theo quyết định có căn cứ.

## 36. Metrics và dashboard: đo minimization cùng utility/risk

Không nên đo **dataset nhỏ hơn bao nhiêu phần trăm** làm KPI duy nhất. Một pipeline tốt phải chứng minh **đúng scope, đúng mục đích, đủ chất lượng, ít dữ liệu nhạy cảm, có vòng đời và đánh giá leakage**.

| Metric | Ý nghĩa | Giới hạn khi diễn giải |
| --- | --- | --- |
| **Training purpose coverage** | Tỷ lệ datasets/models có purpose/owner và processing review. | Không tự chứng minh field/row đã giảm đúng. |
| **Feature contract compliance** | Fields thực xuất đúng allowlist. | Một field được phép vẫn có thể chứa giá trị nhạy cảm ngoài dự kiến. |
| **Row/tenant eligibility coverage** | Records được lọc theo current tenant/purpose/deletion. | Phải đo ở actual extraction, không chỉ policy YAML. |
| **Raw PII prevalence in approved artifacts** | Số/tỷ lệ marker giả hoặc PII findings trong shards/logs. | Detector có false negatives; data thật không nên log để đo. |
| **Source-to-artifact lineage coverage** | Dataset/model/checkpoint liên kết với nguồn, manifest và policy. | Model đã chia cho vendor có thể không đủ kiểm chứng offline. |
| **Training size/field reduction** | Giảm rows/columns/tokens so với candidate source. | Giảm nhiều không đồng nghĩa utility/fairness đạt. |
| **Model utility degradation** | Chất lượng sau minimization so với baseline có quyền. | Baseline dùng dữ liệu không hợp lệ không được coi chuẩn để biện minh. |
| **Rare-group coverage/fairness** | Performance và representation theo nhóm được phép đo. | Nhóm nhỏ cần disclosure controls; một aggregate accuracy chưa đủ. |
| **Memorization and leakage test rate** | Model/version được test extraction, membership risks phù hợp. | Không tìm thấy canary không chứng minh không có leakage. |
| **DP privacy budget evidence** | Model áp DP có accountant, unit, epsilon/delta và composition. | Không áp dụng cho pipeline không có DP; đừng gán DP giả. |
| **Annotation exposure** | Task/vendor/raw preview có purpose và scope. | Access log không chứng minh annotator không tạo offline copy. |
| **Artifact retention compliance** | Staging, shards, logs, checkpoints được xử lý theo TTL. | Bỏ sót backup/versions/local caches tạo cảm giác pass sai. |
| **Deletion impact resolution** | Source deletion có review tới models/artifacts liên quan. | REVIEWED không đồng nghĩa model đã unlearn. |
| **Restore reconciliation coverage** | Backup restored datasets/models áp current deletion/rights gates. | Một restore drill không bảo đảm mọi snapshot được bao phủ. |
| **Vendor follow-up** | Deletion/retention yêu cầu đối tác và acknowledgment. | Acknowledgment không chứng minh mọi offline copies biến mất. |
| **Unknown/unobserved paths** | Những pipeline/model/recipient không instrument được. | Phải báo PARTIAL/UNKNOWN, không đưa vào success mặc định. |

### Công thức minh họa

~~~text
field_contract_compliance =
    approved_training_exports_with_exact_expected_field_schema
    / examined_training_exports

current_training_eligibility_rate =
    included_records_verified_eligible_for_current_purpose
    / included_records_examined

artifact_lineage_coverage =
    discovered_training_artifacts_linked_to_approved_dataset_version
    / discovered_training_artifacts_in_scope

deletion_impact_resolution_rate =
    impacted_model_versions_with_documented_verified_disposition
    / model_versions_identified_as_affected_by_eligible_deletion
~~~

Với mẫu số bằng 0, báo **NO_DATA/NOT_APPLICABLE**, không ép 100%. Trong báo cáo, nêu **cohort, time window, sensitivity tier, model family, review method, detector coverage và known gaps**. Chỉ số xóa cần phân biệt **dataset_copy_removed, model_withdrawn, retrained_from_eligible_source, unlearning_evaluated và external_unknown**.

### Dùng số liệu đúng phạm vi

Nếu 99% records đã được redact bằng scanner, không được viết **“99% không có PII”** nếu scanner có unknown recall. Nếu 100% **training jobs** dùng encrypted disks, không được suy **training data minimization đạt 100%**; encryption bảo vệ lưu trữ, không giảm data mà model nhận.

### Utility–privacy trade-off scorecard

Một scorecard có thể so sánh **utility (task accuracy, calibration), fairness, count/feature reduction, sensitive-data exposure, training time, model leakage probes, retention completeness**, kèm **reviewer decisions**. Không dùng một điểm tổng hợp để vượt **hard prohibitions** về nguồn, purpose hoặc recipient.

## 37. Ma trận kiểm thử Training data minimization

Kiểm thử phải quan sát **dữ liệu thực xuất/truyền cho trainer**, không chỉ giả lập quyết định policy. Với case DENY, kiểm tra **không có raw read/egress, dataset creation, annotation task hoặc model job** ngoài phạm vi đã duyệt.

| Nhóm | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| **Missing purpose** | Job không có mục đích rõ. | Deny trước source extraction. |
| **No data owner approval** | Candidate dataset chưa được thẩm định. | Hold/review, không publish. |
| **Wrong tenant** | Workload scope A cố đọc rows B. | Deny và zero cross-tenant payload. |
| **Wrong subject eligibility** | Một người/record không còn đủ điều kiện training. | Không đưa vào current dataset/job. |
| **Opt-out/permission change** | Eligibility thay sau lúc manifest được duyệt. | Recheck tại extraction và job execution; xử lý queued job. |
| **Already deleted source** | Record đã xóa nhưng còn cache. | Không xuất lại, deletion ledger chặn. |
| **Legal hold** | Data giữ cho case riêng. | Hold không tự trao quyền training. |
| **Unapproved new field** | Entity thêm free_text_note. | Reject outbound schema tới khi contract review. |
| **Overly broad SELECT** | Extraction query đọc full entity. | Query/schema test phát hiện và fail. |
| **Unexpected PII in note** | Text giả chứa phone hoặc mã demo. | Redaction/detection và review; không leak vào train/log. |
| **PII detection false negative** | Pattern biến thể detector bỏ sót. | Regression suite phát hiện gap; không tuyên bố hoàn toàn sạch. |
| **PII detection false positive** | Product code bị nhầm thành phone. | Tuning có review, vẫn phát hiện sensitive fixtures. |
| **Image EXIF leakage** | Ảnh đã crop nhưng GPS metadata còn. | Xóa/kiểm tra metadata. |
| **PDF hidden text** | Overlay che nhưng OCR text còn. | Không đưa vào approved train artifact. |
| **Audio disclosure** | Transcript redact nhưng audio vẫn chứa tên thật. | Audio và text có lifecycle/quyền riêng. |
| **Rare group** | Venue nhỏ chỉ có vài records. | Small-group/privacy checks và utility impact review. |
| **Random sample bias** | Downsample làm mất nhóm thấp tần suất. | Representative/fairness checks phát hiện. |
| **Duplicate records** | Một customer lặp nhiều lần. | Dedup/group-aware split và weight checks. |
| **Near-duplicate text** | Training/test có template gần trùng. | Leakage test cảnh báo và xử lý theo source grouping. |
| **Future target leakage** | Feature chỉ xuất hiện sau thời điểm dự đoán. | Point-in-time contract test fail. |
| **Preprocessing leakage** | Scaler fit trên test set. | Training-only fit, reproducibility checks. |
| **Cross-tenant annotation** | Vendor task mở dữ liệu tenant ngoài contract. | Deny, scoped annotation bundle. |
| **Annotator comment leak** | Review comment thêm raw phone giả. | Safe comment policy/detector, không publish. |
| **Vendor endpoint change** | Job upload sang region/recipient mới. | Deny cho tới approved recipient review. |
| **Unapproved onward training** | Vendor nhận data cho inference, muốn dùng để fine-tune khác. | Không được tự chuyển mục đích; policy/contract gate. |
| **Model extraction canary** | Model trả synthetic canary đã train. | Leakage review, remediation/model gate. |
| **Membership inference evaluation** | Test phát hiện membership signal vượt risk threshold. | Model/privacy review, không tự deploy. |
| **DP-SGD misconfigured** | Không có clipping/accountant nhưng gắn DP label. | Test/review fail, không tuyên bố DP. |
| **DP subject vs record** | User đóng góp nhiều rows nhưng báo user-level privacy. | Báo đúng adjacency/loại bảo đảm, review fail nếu sai. |
| **Synthetic nearest neighbor** | Generated sample quá giống real confidential row. | Synthetic release bị hold/review. |
| **Embedding cross-tenant** | Retrieval/training context lấy chunk của B cho A. | ACL/tenant filter trước model consume. |
| **Tokenized shard retention** | Raw đã xóa nhưng token IDs còn. | Cleanup theo artifact registry; không coi tokens anonymous. |
| **Trainer logs raw samples** | Synthetic marker xuất hiện trong trace. | Fail, sửa logging và xóa copies ngoài scope. |
| **Checkpoint download** | Model adapter có Confidential lineage bị public. | Registry deny; classify artifact, evidence. |
| **Retention expired** | Dataset hết TTL, scheduler dùng lại. | Deny và cleanup workflow. |
| **Model affected by deletion** | R đã train ở V1, deletion decision tới. | Impact review, retrain/unlearn/withdraw theo policy. |
| **Unlearning overclaim** | Xóa CSV rồi đánh trạng thái MODEL_FORGOT. | Deny claim; require verified disposition. |
| **Queue retry** | Worker chạy job stale sau purpose revoked. | Job-time revalidation, no raw transfer. |
| **Backup restore** | Restore dataset/model withdrawn từ snapshot cũ. | Quarantine/reapply current ledger và approval gates. |
| **Vendor copy deletion** | Gửi deletion notice nhưng chưa acknowledgment. | EXTERNAL_PENDING/UNKNOWN, không all deleted. |
| **Model monitoring** | Metrics dashboard upload hard examples raw. | Metadata/redacted examples và retention policy. |
| **Staging environment** | CI test cố dùng production file. | Deny; synthetic fixture/test keys. |
| **Source quality drift** | Data source semantics đổi. | Contract/quality review trước future training. |

### Test ở nhiều tầng

**Unit:** allowlist, eligibility, schema, redaction rules. **Integration:** actual SQL, KMS/IAM, object storage, logs, vendor gateway. **System:** train/version approval, model privacy probes, deletion impact, restore and vendor lifecycle. **Manual review có hạn quyền:** các trường hợp free text/ảnh/audio khó xác minh chỉ bằng regex.

### Định nghĩa PASS

Một pipeline đạt khi **data được phép và cần thiết**, đúng **tenant/field/row/time/recipient**, không leak qua annotation/log/copy, **utility/privacy tests** phù hợp và **lineage/retention/deletion** đủ. Không yêu cầu một model “không thể suy luận bất kỳ điều gì” — đây là kết luận vượt khả năng đo của nhiều test; thay bằng **risk thresholds và evidence** cụ thể.

## 38. Gherkin: tiêu chí nghiệm thu training data tối thiểu

~~~gherkin
Feature: Purpose-scoped and lifecycle-aware ML training datasets

  Scenario: A training job cannot run without an approved purpose
    Given a requester submits a dataset for model training
    And no current approved training purpose exists
    When the job admission service checks the request
    Then the training job is denied
    And no raw dataset export is created

  Scenario: Only approved source fields leave the trusted database
    Given a cancellation model needs time, venue and approved status features
    And the source stores customer phone, email and free-text notes
    When the approved extraction job builds its dataset
    Then its exported schema includes only the approved contract fields
    And raw contact and notes are not exported

  Scenario: Tenant authorization precedes dataset creation
    Given workload A is authorized for tenant A only
    And records for tenant B exist in the same source database
    When workload A requests a cross-tenant dataset
    Then the policy enforcement point denies the unauthorized scope
    And no tenant B data reaches training storage

  Scenario: Current deletion state overrides an old dataset manifest
    Given a record was approved for training in dataset version V1
    And a current deletion decision removes its training eligibility
    When a queued worker starts a job using V1
    Then current eligibility is checked again
    And the record is not reused under the stale approval

  Scenario: A legal hold does not authorize new model training
    Given a support message must be retained under a valid hold
    But training for an unrelated purpose is not authorized
    When the training pipeline evaluates the message
    Then the message is excluded from the training dataset
    And the hold remains governed by its own restricted workflow

  Scenario: The redaction check covers the output artifact
    Given a synthetic support note contains a fake phone and test token
    When a text-training dataset is prepared
    Then prohibited strings are removed before training export
    And general logs and annotation comments do not contain the strings

  Scenario: Training and test splits respect subject boundaries
    Given several records belong to the same synthetic customer
    When the model dataset is partitioned
    Then records are grouped according to the approved split policy
    And no copies of that customer leak between protected train and test

  Scenario: Future information cannot enter a past prediction
    Given a cancellation reason becomes available only after cancellation
    When the forecast training features are materialized for an earlier time
    Then the later reason is excluded as an inference-time feature
    And point-in-time validation reports any leakage attempt

  Scenario: A small aggregate group is not declared anonymous automatically
    Given a venue-week report contains a rare combination of attributes
    When the dataset release policy evaluates the aggregate
    Then small-group and linkability checks are performed
    And the result is held or transformed if policy requires

  Scenario: A vendor cannot silently reuse inference data for training
    Given a provider receives content for an approved inference workflow
    And no approved purpose permits model training reuse
    When a separate fine-tuning workflow requests the content
    Then the reuse is denied pending its own authorization

  Scenario: A DP claim needs supporting configuration and accounting
    Given a training job is labeled differentially private
    But no verified adjacency, clipping, accountant or budget report exists
    When a privacy review evaluates the model
    Then the model is not certified as providing the claimed DP guarantee

  Scenario: A synthetic canary appears in model output
    Given a model was trained on an approved synthetic test canary
    When a controlled extraction probe reproduces that canary
    Then the event is recorded as a memorization finding
    And the model follows risk review before further release

  Scenario: Removing a raw file is not full machine unlearning
    Given model M was trained on dataset V1 containing record R
    When the source and prepared dataset remove record R
    Then model M is marked for impact assessment if required by policy
    And complete unlearning is not claimed without supporting evidence

  Scenario: A restored backup cannot re-enable withdrawn training data
    Given backup B contains an expired dataset and a withdrawn adapter
    When B is restored into an isolated environment
    Then current deletion and purpose decisions are reconciled
    And old assets are not automatically retrained or deployed

  Scenario: Training telemetry does not copy raw user inputs
    Given synthetic records carry a distinctive fake privacy test marker
    When a training run completes or fails
    Then ordinary metrics and traces contain approved metadata only
    And the marker does not appear in unapproved logs or tickets

  Scenario: External deletion evidence is not overstated
    Given an annotation vendor received a scoped dataset
    And a deletion notice has been sent but not acknowledged
    When the deletion workflow reports status
    Then the vendor target remains pending or unknown
    And the system does not assert that all external copies were erased
~~~

**Những scenario là acceptance criteria mẫu, chưa phải test đã chạy.** Implementations phải bổ sung observability cho actual source projection, schema, consumer, model registry, checkpoints, vendor, deletion ledger và logs; test dùng **synthetic fixtures** để tránh đưa dữ liệu thật vào CI.

## 39. Tình huống xuyên suốt: dự báo hủy lịch hẹn theo địa điểm và tuần

### 39.1. Bối cảnh

Một nền tảng đặt lịch đa tenant muốn dự báo **số lượt hủy theo địa điểm–tuần** để sắp xếp nhân sự. Nguồn chứa:

~~~text
tenant_ref, appointment_ref, customer_ref,
appointment_time, created_at, service_type,
location_code, appointment_status, status_finalized_at,
cancellation_reason, contact_email, contact_phone,
home_address, free_text_note, support_transcript,
payment_reference, channel, updated_at,
processing_purpose_ref, deletion_version
~~~

Nhóm đề xuất mô hình:

- Copy **toàn bộ bookings trong 5 năm** thành CSV.
- Chia ngẫu nhiên 80/10/10 theo **row**.
- Đưa **customer_ref, phone, email, address, support_transcript** vào features vì “biết nhiều thì accuracy cao”.
- Gửi 100.000 support transcripts tới **annotation vendor** để tạo sentiment labels.
- Lưu raw dataset trong shared notebook và full samples trên experiment dashboard.
- Fine-tune một **foundation model** bằng toàn bộ transcripts dù mục tiêu chính là dự báo số hủy.
- Train và lưu tất cả checkpoints không expiry.
- Mỗi đêm thêm log prompts/completions từ chatbot vào training source mà không review.
- Khi user yêu cầu xóa, chỉ xóa row khỏi DB và nói **“AI model đã quên”**.
- Khi backup restore, tự deploy lại model/version gần nhất.

### 39.2. Phân tích sai lệch mục đích

| Đề xuất | Vấn đề | Điều chỉnh |
| --- | --- | --- |
| **Full raw bookings 5 năm** | Scope/time không chứng minh cần, over-retention, nhiều PII. | BIA/learning curve chọn window đủ, source-side projection/aggregate. |
| **Random row split** | Một khách xuất hiện ở cả splits, leakage và overestimated utility. | Group/time-aware split, fitting transforms chỉ trên train. |
| **Email/phone/address features** | Direct identifiers có thể tăng memorization/proxy và không cần cho count forecast. | Exclude; dùng venue/time/service aggregates đã review. |
| **100.000 transcripts cho annotators** | Purpose mới, recipient/vendor và free text nhạy cảm. | Không cần sentiment nếu target count; loại annotation task. |
| **Shared notebook raw PII** | Data clone/exports ngoài owner và retention. | Isolated job, minimal preprocessed dataset, restricted access. |
| **Fine-tune foundation model** | Mục tiêu bài toán aggregate không chứng minh cần language model. | Bắt đầu với baseline thống kê/regression/forecasting. |
| **Unlimited checkpoints** | Raw influence lâu, copies khó xóa, cost. | Artifact schedule và chỉ giữ phiên bản cần. |
| **Reuse chatbot logs** | Inference purpose khác training purpose. | Separate approval và sampling/redaction, hoặc không reuse. |
| **Xóa DB rồi gọi model đã quên** | Dataset/weights/checkpoints vẫn chứa influence. | Lineage, model impact assessment, retrain/withdraw/unlearning evidence. |
| **Restore gần nhất và tự deploy** | Có thể hồi sinh raw data/model không đủ điều kiện. | Apply current deletion and policy before train/deploy. |

### 39.3. Thiết kế phương án tối thiểu

**Data contract:** prediction unit là **venue–week**, target **số lượt hủy**, features có thể là **historical booking count, previous-week cancellation rate, service type group, week and seasonal signals**. Chỉ sử dụng **past information available at prediction time** và các nguồn đã được phép. Nếu cần một feature nhạy cảm để cải thiện chất lượng, phải **tách justification, thử ablation và risk/fairness review** chứ không đưa theo mặc định.

**Processing zone:** chỉ trusted feature service có quyền query nguồn. Dataset xuất cho trainer là **venue-week aggregates** hoặc **scoped features**, không chứa raw customer ID/contact. **Customer_ref có thể được dùng tạm trong trusted query** để dedup, eligibility và group split, sau đó không xuất. Đối với nhóm nhỏ, áp **small-cell/linkability checks**.

**Training approach:** xây **baseline đơn giản trước**, đo learning curve để giới hạn số năm dữ liệu cần thiết và cửa sổ cập nhật, đánh giá theo **future weeks và venues** phù hợp. Dữ liệu kiểm toán fairness nếu thật sự cần được giữ ở **restricted evaluation store**, không mặc định vào production features.

**Artifacts:** data manifest/version, experiment metrics an toàn, model weights, checkpoint có lịch, registry và lineage. Không log raw sample. Backup/DR restore có policy để **không tái kích hoạt dataset/model đã withdrawn**.

### 39.4. Sequence architecture

~~~mermaid
sequenceDiagram
    actor O as Approved model owner
    participant POL as Purpose/privacy policy
    participant SRC as Trusted booking source
    participant FE as Feature/aggregation service
    participant REG as Dataset and model registry
    participant TR as Isolated trainer
    participant QA as Evaluation and privacy review
    participant AUD as Safe metadata audit
    O->>POL: Request venue-week forecast dataset
    POL->>POL: Verify purpose, rights, tenants and labels
    POL-->>FE: Approved contract and scoped authorization
    FE->>SRC: Query eligible rows and only required source fields
    SRC-->>FE: In-scope result within trusted zone
    FE->>FE: Aggregate, validate, apply group protections
    FE->>REG: Publish immutable minimum dataset version
    REG-->>TR: Approved dataset ref and bounded access
    TR->>POL: Recheck current purpose and deletion watermark
    POL-->>TR: Permit scoped training or deny
    TR->>QA: Model candidate, safe metrics, artifact refs
    QA->>QA: Utility, fairness, leakage, retention review
    QA-->>REG: Approved/hold/retrain decision
    REG->>AUD: Lineage and outcome metadata, no raw PII
~~~

### 39.5. Dữ liệu bị xóa sau training

Giả sử **customer C** có một lịch trong source từng góp vào count của **venue-week**; sau đó một deletion decision hợp lệ thay đổi khả năng sử dụng dữ liệu đó cho training. Cách xử lý không chỉ là xóa C từ primary:

1. Tìm **source/version** và những **aggregate datasets** chịu ảnh hưởng.
2. Xác định **model version** train trên aggregate nào và **mức ảnh hưởng/rủi ro**.
3. **Recompute aggregate** từ eligible rows nếu policy yêu cầu; kiểm tra tính nhất quán.
4. Chọn **retrain/unlearning/withdraw** theo yêu cầu có căn cứ, model architecture và risk.
5. Xử lý **shards, cache, checkpoints, model versions, validation sets, logs** thuộc scope đã xác định.
6. Cập nhật **backup/restore guard** và vendor follow-up nếu từng chia sẻ.
7. Trả kết quả **per-target**: dataset rebuilt, model retrained/withdrawn/review pending; không gộp thành “erased everywhere”.

Đối với dataset aggregate chỉ có counts, cách tác động lên model và nghĩa vụ cần xét theo **tính chất dữ liệu, khả năng tái nhận diện, điều kiện sử dụng và chính sách áp dụng**. Không có quy tắc tự động rằng mọi aggregate luôn vô danh hoặc mọi source deletion luôn yêu cầu xóa model weights ngay.

### 39.6. Những test quan trọng nhất

| Tình huống | Kết quả |
| --- | --- |
| Training job gửi request cho tenant không được duyệt. | Deny trước source query. |
| New field home_address xuất hiện trong schema. | Không xuất; contract change cần review. |
| Một tuần có quá ít khách. | Apply group disclosure policy hoặc suppress/coarsen. |
| Dataset V1 đã hết quyền training nhưng có job trong queue. | Revalidate và không train. |
| Experiment tracker bật log input examples. | Safe schema test fail. |
| Model sinh synthetic canary đã train. | Memorization review và release gate. |
| Deletion decision cho record từng góp vào V1. | Impact assessment và model disposition được ghi. |
| Restore backup chứa V1/model withdrawn. | Quarantine và current policy/deletion ledger trước deployment. |

### 39.7. Kết quả đúng hướng

Một thiết kế tốt không chỉ giảm số cột. Nó có thể giải thích **vì sao mỗi feature cần, dataset bao phủ nhóm nào, quyền tenant/purpose ở đâu, dữ liệu đã được tổng hợp trước khi chia sẻ ra sao, model có thể học lại thông tin nào, và khi xóa/restore thì những artifacts nào phải xử lý**.

## 40. Bài tập thực hành: tối thiểu hóa dữ liệu phân loại yêu cầu hỗ trợ

### 40.1. Đề bài

Một nền tảng thương mại điện tử muốn huấn luyện mô hình **phân loại intent của ticket support** gồm các nhãn **DELIVERY_STATUS, RETURN_REQUEST, PAYMENT_QUESTION, OTHER**. Nguồn đa tenant:

~~~text
ticket_ref, tenant_ref, customer_ref, sender_email,
sender_phone, shipping_address, subject_text,
message_body, message_attachments, support_chat,
order_ref, payment_reference, agent_note,
created_at, resolved_at, intent_label,
resolution_details, processing_state, deletion_version
~~~

Một số free-text message có thể chứa **fake token trong bài tập, thông tin của người thứ ba và PII ở nhiều dạng**. Có **annotation vendor**, model registry, vector search, experiment dashboard, object storage, backup snapshots và external model provider.

Nhóm đề xuất:

~~~text
1. SELECT * từ support tickets của mọi tenant, không kiểm tra purpose.
2. Gửi toàn bộ body và attachments tới annotators.
3. Hash phone bằng SHA-256 và tuyên bố toàn dataset anonymous.
4. Dùng ticket_ref trực tiếp làm feature cho model.
5. Random split theo từng message dù một ticket có nhiều replies.
6. Upload raw transcripts tới vendor bất kỳ qua API.
7. Ghi mỗi failed training sample vào logs và notebook.
8. Lưu full optimizer checkpoints và raw CSV vô thời hạn.
9. Thêm prompts/completions từ production chatbot không review.
10. Khi có deletion, xóa source row và đóng request là MODEL_FORGOT.
11. Restore backup xong cho trainer chạy lại mọi queued jobs.
12. Chỉ đo accuracy tổng, không đánh giá nhóm hiếm/PII leakage.
~~~

### 40.2. Nhiệm vụ người học

1. Xây **purpose statement** cho ticket-intent classifier; tách khỏi mục đích xử lý ticket nguyên thủy.
2. Lập **source inventory/data map** gồm ticket DB, attachment, annotation vendor, training shards, checkpoints, model, logs, vector index và backup.
3. Phân loại **direct identifiers, quasi-identifiers, free text, secrets, business labels, derived embeddings**.
4. Xây **purpose-to-field matrix** với Required/Conditional/Derived/Not Needed.
5. Đề xuất **contract** để chỉ đưa **relevant subject/message snippets đã redact** và intent label được duyệt vào model.
6. Chỉ ra nơi cần **tenant and object-level authorization** trước extraction/join/annotation.
7. Thiết kế **PII detection/redaction pipeline** và phương án review false negatives/false positives bằng fixture giả.
8. Phân biệt **masking, redaction, pseudonymization, tokenization, aggregation, synthetic**; giải thích hash đơn giản không đạt ẩn danh hóa.
9. Lập chiến lược **sampling/active learning** với quality và group coverage.
10. Thiết kế **group split theo ticket/customer** và time-based holdout nếu phù hợp, tránh leakage giữa replies của cùng ticket.
11. Xác định **label provenance, noisy labels, reviewer authority và annotation comment controls**.
12. Đề xuất **vendor contract/recipient registry**: mục đích, region, onward training, retention, deletion, access.
13. So sánh **fine-tune classifier**, embedding + classifier và RAG/inference tùy task, tránh train foundation model không cần.
14. Thiết kế **training environment IAM/KMS/network/logging** với no raw export mặc định.
15. Viết **SQL projection** chỉ lấy rows đủ điều kiện theo tenant/time/deletion và fields được duyệt.
16. Viết **pseudocode pipeline** cho eligibility, transformation, split, QA và publish version.
17. Tạo **YAML training data contract** gồm purpose, source, field allowlist, model consumer, retention và deletion.
18. Thiết kế **dataset/model/checkpoint lineage graph** để truy vết khi source bị xóa.
19. Giải thích vì sao **xóa dataset không đồng nghĩa machine unlearning**; khi nào cần retrain/withdraw/impact review.
20. Thiết kế **backup restore reconciliation** ngăn dùng dataset/model version đã bị thu hồi.
21. Lập **ít nhất 15 test cases**, gồm cross-tenant, unknown field, train-test leakage, vendor/region change, PII scanner miss, canary extraction, stale queued job và restore.
22. Định nghĩa **metrics** cho feature minimization, privacy findings, model utility/fairness, artifacts/retention và deletion impact.
23. Mô tả **incident runbook** khi phát hiện model trích xuất một đoạn customer note thật.
24. Đề xuất cách **giảm diện tiếp xúc annotators** qua snippets/crops/structured labels, không phải bulk raw transcripts.

### 40.3. Bảng gợi ý lời giải

| Thành phần | Thiết kế đúng hướng | Không nên làm |
| --- | --- | --- |
| **Training input** | Redacted ticket content tối thiểu đủ xác định intent. | Full customer profile, payment references, entire attachments. |
| **Dataset join** | Tenant/object policy ở trusted source. | SELECT mọi tenant vì trainer là admin. |
| **Subject ID** | Tạm dùng để group split/dedup rồi loại khỏi features. | Đưa direct ID vào model để tăng accuracy. |
| **Label** | Approved intent label, provenance và quality review. | Copy nguyên free-text agent reason có PII. |
| **Annotator** | Task scope hạn quyền, safe snippets, retention. | Vendor download mọi ticket vô hạn. |
| **Training/eval** | Group/time-aware split, leakage tests và utility/fairness checks. | Random row split + accuracy tổng. |
| **Provider** | Verified purpose/contract/region và data-use permissions. | Gửi raw lên endpoint bất kỳ vì TLS. |
| **Artifact** | Model registry, checkpoint schedule, limited download. | Public weights/adapter hoặc full optimizer state forever. |
| **Deletion** | Lineage, per-artifact impact, retrain/unlearn/withdraw review. | Xóa CSV rồi claim model đã quên. |
| **Restore** | Current eligibility/deletion/rights gates trước training/deploy. | Tự bật dataset/model cũ sau backup restore. |

### 40.4. Sản phẩm cần nộp

Người học nên chuẩn bị **một sơ đồ lineage Mermaid, purpose-to-field table, training contract YAML, SQL/pseudocode extraction, annotation protocol, train–validation–test plan, data retention matrix, threat model, test matrix, model-deletion impact flow và dashboard metrics**.

Một bài làm đạt không chỉ giảm storage hoặc số records. Nó phải cho thấy **mỗi mẫu có quyền được dùng, mỗi feature cần cho mục tiêu, dữ liệu nhạy cảm được loại trước khi chia sẻ, mô hình được đánh giá đủ chất lượng và các bản sao/model artifacts có trách nhiệm vòng đời có thể kiểm chứng**.

## 41. Anti-pattern thường gặp khi tối thiểu hóa training data

| Anti-pattern | Vì sao sai/rủi ro | Cải thiện |
| --- | --- | --- |
| **“Càng nhiều data càng tốt.”** | Over-collection, over-retention và memorization. | Purpose-to-feature mapping, learning curves, scoped datasets. |
| **“Đã dùng để support nên train cũng được.”** | Purpose creep và vượt điều kiện nguồn. | Review training purpose riêng, source eligibility. |
| **“Có consent=true nên mọi model được train.”** | Không xét purpose/version/scope/withdrawal. | Current processing decision theo tác vụ. |
| Dùng **SELECT *** rồi drop PII trên notebook. | Raw data đã được tải/chia cho worker không cần. | Source-side projection, trusted transformation. |
| Chỉ xóa email/phone nhưng giữ full address, time, rare IDs. | Dễ suy luận/linkability. | Quasi-identifier/aggregate impact review. |
| Hash trực tiếp phone rồi gọi **anonymous**. | Dictionary attack, stable linkability. | Managed pseudonyms/HMAC khi cần, hạn recipient và retention. |
| Token IDs được coi là dữ liệu không nhạy cảm. | Có thể decode/reconstruct nhiều nội dung. | Classification và controls như raw-related data. |
| Embeddings được coi là “mất PII”. | Có thể leak nguồn hoặc thuộc tính. | Source lineage, ACL, retention, tests. |
| Model adapter nhỏ nên mặc định an toàn. | Weights vẫn có thể memorize. | Model artifact classification và leakage review. |
| Giữ all-time records vì data lake đang sẵn. | Không có chứng minh time window, drift, over-retention. | Window và sufficiency tests. |
| Random sampling làm mất nhóm hiếm. | Utility/fairness không phản ánh thực tế. | Representative sampling và protected group metrics. |
| Dùng outlier raw để debug trên dashboard. | Rare sample dễ định danh. | Synthetic/redacted examples, controlled review. |
| Dùng future outcome làm feature. | Target leakage, kết quả đánh giá ảo. | Point-in-time constraints và feature timestamps. |
| Random row split giữa nhiều messages cùng ticket. | Train/test near-duplicate, đo accuracy sai. | Group/document/time-aware split. |
| Fit scaler trên toàn bộ train + test. | Preprocessing leakage. | Fit trên train rồi transform validation/test. |
| Chỉ đo aggregate accuracy. | Che nhóm yếu, false negatives và rủi ro. | Metrics theo nhóm có quyền và disclosure controls. |
| Annotation vendor nhận full customer profile. | Mở rộng diện tiếp xúc không cần. | Redacted task-specific snippets/crops. |
| Reviewer comments ghi raw phone. | Tạo PII trong annotations dù input sạch. | Structured labels và safe comment controls. |
| Regex scanner pass = **100% không PII**. | Detector có false negatives và context leaks. | Modality-aware review/regression, residual risk reporting. |
| Blur khuôn mặt rồi gọi ảnh anonymous. | Metadata, location, context vẫn nhận diện. | Threat review, metadata scrub, hạn exposure. |
| Synthetic data sinh từ real nên mặc định anonymous. | Có thể copy rare records hoặc PII. | Nearest-neighbor/memorization/linkability tests. |
| DP label chỉ vì thêm noise khi inference. | Không có bảo đảm training DP được kiểm chứng. | Cơ chế DP/accounting/adjacency rõ, expert validation. |
| Báo user-level DP khi chỉ bảo vệ per-row. | Một user có nhiều records, bảo đảm bị trình bày sai. | Unit definition và composition/utility review. |
| Federated learning được gọi **không thể rò dữ liệu**. | Updates/gradients hoặc metadata vẫn leak. | Secure aggregation/DP/controls tùy threat model. |
| Lặp lại nhiều training/test rounds không tính privacy budget. | Composition và leakage qua evaluation. | Accounting, controlled experiments và release policy. |
| Data-use terms của vendor được suy từ tên sản phẩm. | Không biết onward training/retention thực tế. | Verify contract/configuration/region và vendor controls. |
| Allowlist cả domain AI vendor. | Recipient/purpose không cụ thể. | Approved endpoint, workload, contract, egress PEP. |
| Gửi production prompts để fine-tune theo mặc định. | Inference purpose khác training. | Separate review, sample/redact hoặc synthetic. |
| Fine-tune foundation model để nhớ customer documents. | Weights khó cập nhật/xóa, tăng leakage. | Xem RAG với ACL hoặc source-side retrieval khi phù hợp. |
| RAG được coi không xử lý dữ liệu training/inference nhạy cảm. | Chunks, vectors, prompts và logs còn nội dung. | Authorization tại retrieval, lifecycle cho copies. |
| Cache/train shards không có TTL. | Raw data tồn tại sau khi xóa registry. | Copy inventory, cleanup và per-target evidence. |
| Full optimizer checkpoint forever. | Gradient/metadata/influence tồn tại lâu. | Purpose-bound artifact retention và IAM. |
| Model weights được public dù train trên Confidential source. | Có thể extraction hoặc onward distribution. | Model asset label, release review và monitoring. |
| Xóa source CSV rồi tuyên bố **model đã quên**. | Model/checkpoint còn ảnh hưởng dữ liệu. | Lineage, retrain/unlearning/withdraw với evidence. |
| Output filter pass = xóa model influence. | Chặn xuất một chuỗi không thay weights. | Model-data influence assessment. |
| Vendor notice sent = vendor đã xóa. | Thiếu acknowledgment và scope. | External target status riêng, contract follow-up. |
| Backup restore tự deploy model cũ. | Data/permissions/model withdrawn sống lại. | Independent ledger, quarantine và reapproval gates. |
| Training job queued dùng approval cũ. | Purpose, tenant, retention có thể đổi. | Job-time revalidation và cancellation. |
| Dùng shared service account có quyền mọi tenant. | Confused deputy và data exfiltration. | Trusted scope, narrow IAM, object authorization. |
| Log failed samples nguyên văn. | Telemetry trở thành corpus nhạy cảm thứ hai. | Safe reason codes, references, synthetic debugging. |
| Dùng production snapshot trong CI. | Leak qua test artifacts, logs và developers. | Synthetic fixtures, isolated protected drill khi thực sự cần. |
| Security review chỉ kiểm tra encryption. | Đúng mã hóa nhưng sai field/purpose/recipient. | Defense-in-depth: minimization, auth, lifecycle và model privacy. |
| Data deletion impact báo COMPLETED vì đã mở ticket. | Chưa xử lý model/artifact/downstream. | Per-target status, partial/unknown outcomes. |
| Không review khi model task hoặc schema đổi. | Field/recipient scope tăng âm thầm. | Contract versioning và review triggers. |

## 42. Checklist thiết kế và vận hành Training data minimization

### A. Mục đích, nguồn và điều kiện sử dụng

1. **Model task và inference point rõ chưa?** Có mô tả đúng người/tác vụ hưởng lợi?
2. **Training purpose có được đánh giá riêng với nguồn không?** Không tự reuse support/payment/chat logs?
3. **Có data owner, model owner và reviewer thẩm quyền chưa?**
4. **Đã kiểm kê bảng, documents, logs, media và external sources chưa?**
5. **Classification của raw, derived và aggregate datasets đã xác định chưa?**
6. **Có dữ liệu của người khác/third party trong free-text hoặc media không?**
7. **Current subject/record/tenant eligibility được kiểm tra chưa?**
8. **Retention, legal hold và deletion state có được xem đúng scope chưa?**
9. **Public/web data có provenance, quyền/terms và thời hạn dùng hợp lệ không?**
10. **Training contract có mục đích sử dụng bị cấm hoặc ngoài phạm vi không?**

### B. Tối thiểu hóa dữ liệu và chất lượng

11. **Có purpose-to-feature matrix R/C/D/N không?** Mỗi feature cần lý do?
12. **Có thể dùng aggregate, generalization hoặc synthetic data không?**
13. **SQL/ETL có project chỉ field cần ngay tại nguồn không?**
14. **Có tenant, time window, row filter và sample-size strategy không?**
15. **Direct identifiers được loại khỏi model features nếu không cần chưa?**
16. **Quasi-identifiers/linkability và small-group risk đã đánh giá chưa?**
17. **Free text/ảnh/audio/OCR/metadata được xử lý theo modality chưa?**
18. **Có secret exclusion và incident response nếu thấy credentials không?**
19. **Pseudonyms có key/scope/retention giới hạn không?**
20. **Synthetic data có near-duplicate/memorization/linkability tests không?**
21. **Sampling có kiểm tra rare-group representation và utility/fairness không?**
22. **Dedup có entity/document/media grouping không?**
23. **Train-validation-test split có ngăn leakage theo subject/time/source không?**
24. **Feature engineering có point-in-time availability và tránh label leakage không?**
25. **Nếu áp DP, có unit, accountant, epsilon/delta, composition và evidence không?**
26. **Có residual privacy risk và false-negative detector coverage báo rõ không?**

### C. Chia sẻ, training và artifacts

27. **Trusted actor/workload/tenant authorization được enforce không?**
28. **Training zone, object store, KMS và network egress có giới hạn không?**
29. **Dataset version/manifest/feature schema có bất biến sau approval không?**
30. **Annotation tasks có giảm preview và quyền truy cập đúng scope không?**
31. **Vendor/recipient/region/contract và onward training được kiểm tra chưa?**
32. **Prompts/completions/feedback có purpose training riêng nếu được dùng không?**
33. **RAG/embeddings có retrieval ACL và deletion lineage không?**
34. **Model/adapter/checkpoint có classification, download controls và versioning không?**
35. **Logs/APM/experiment tracking có tránh raw samples/IDs/keys không?**
36. **Training/test keys khác production keys và data thật không vào CI chứ?**
37. **Model leakage/memorization probes có kiểm tra bằng synthetic canaries không?**
38. **Output/release gate có phân biệt privacy findings với utility/fairness không?**
39. **Phạm vi dự phòng/backup của dataset/model có owner và retention không?**

### D. Retention, deletion, restore và bằng chứng

40. **Raw staging, shards, labels, checkpoints, logs có TTL và cleanup owner không?**
41. **Dataset có current eligibility recheck trước queued job/retrain không?**
42. **Source-to-dataset-to-model lineage có truy vết được affected versions không?**
43. **Data deletion request có phân biệt xóa source, shard, model artifact và influence không?**
44. **Nếu cần retrain/unlearning/withdraw, có reviewer và verification method không?**
45. **Không tuyên bố machine unlearning hoàn toàn khi thiếu evidence chứ?**
46. **Vendor deletion/acknowledgment được theo dõi, unknown không bị ép thành success không?**
47. **Restore từ backup cũ có current deletion/rights reconciliation trước train/deploy không?**
48. **Có chống replay stale events/queued jobs tạo lại dataset đã withdrawn không?**
49. **Audit có safe refs/outcomes thay vì raw PII hoặc full training samples không?**
50. **Đã test cross-tenant, schema drift, scanner miss, train-test leakage, DP claim, canaries và restore chưa?**
51. **Dashboard có cả utility, risk, fairness, lineage, retention và unknown coverage không?**
52. **Thay dataset/vendor/model task/region/new field có review triggers và version gating không?**

## 43. Tổng kết

**Training data minimization** trong **Analytics và AI** là việc **biến một tập dữ liệu rộng và nhiều rủi ro thành một tập ví dụ/features/labels đủ dùng cho một mục tiêu ML được phê duyệt**, đồng thời giới hạn **records, fields, time, độ chi tiết, recipients, access và thời hạn tồn tại**. Một mô hình có thể cần nhiều mẫu để học đủ tốt, nhưng **không cần mọi direct identifier, full transcript, raw attachment hoặc lịch sử vô thời hạn** chỉ vì dữ liệu sẵn có.

Quy trình tốt bắt đầu từ **purpose và data inventory**, lập **purpose-to-field/feature contract**, chọn **row/tenant/time window**, xử lý **PII/secrets, media và free text**, kiểm tra **sampling, duplication, representation và train-test leakage**, rồi mới huấn luyện trong **isolated environment** với **dataset/model versioning**. Các công cụ **redaction, pseudonymization, synthetic data, DP, RAG và encryption** là những cơ chế có **giả định, phạm vi và giới hạn khác nhau**; không biện pháp nào tự thay được authorization, rights review hoặc retention.

Tối thiểu hóa không dừng khi một job báo **training completed**. **Feature stores, tokenized shards, annotations, embeddings, optimizer checkpoints, model weights, adapters, experiment logs, vendors và backup copies** đều có thể giữ dữ liệu hoặc ảnh hưởng từ nguồn. Khi có deletion/withdrawal, phải có **lineage và model impact assessment**; xóa raw CSV không chứng minh model đã quên, và restore từ backup cũ không được tự bật lại dataset/model đã hết điều kiện.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, thành công được đo bằng **dữ liệu đúng mục đích, vừa đủ, có căn cứ sử dụng và được bảo vệ xuyên suốt từ nguồn đến mô hình**, cùng **chất lượng/độ công bằng được kiểm chứng, bằng chứng không rò raw values và vòng đời xóa/restore rõ ràng**. Khi không thể xác minh một derived artifact, vendor copy hoặc mức loại ảnh hưởng khỏi model, hãy báo **PARTIAL/UNKNOWN và kế hoạch xử lý**, thay vì tuyên bố quyền riêng tư tuyệt đối không có bằng chứng.
