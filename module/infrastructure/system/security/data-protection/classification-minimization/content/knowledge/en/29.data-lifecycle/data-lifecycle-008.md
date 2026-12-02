# Anonymize data

## 1. Tình huống mở đầu: bỏ tên học viên có phải dữ liệu đã vô danh?

Một nền tảng học tập muốn công bố báo cáo chất lượng khóa học cho đối tác nghiên cứu. Dữ liệu nguồn chứa tên, email, mã học viên, ngày sinh, mã bưu chính, khóa học, kết quả kiểm tra, điểm, thời gian làm bài và ghi chú hỗ trợ. Nhân viên xuất CSV, xóa hai cột `full_name` và `email`, rồi đặt tên file là `anonymous_learner_results.csv`.

File vẫn chứa:

```csv
learner_ref,birth_year,postal_area,course_id,completion_date,final_score
L-TEST-001,1992,AREA-07,C-07,2026-10-12,91
L-TEST-002,1997,AREA-08,C-12,2026-10-13,85
L-TEST-003,1992,AREA-07,C-07,2026-10-12,93
```

Những giá trị này là dữ liệu **giả lập**. Tuy nhiên, trong thực tế:

- `learner_ref` ổn định có thể liên kết qua nhiều bảng và nhiều kỳ.
- Năm sinh, khu vực, khóa học và ngày hoàn thành có thể tạo tổ hợp hiếm.
- Một người biết bạn mình học đúng khóa và nhận chứng chỉ đúng ngày có thể tìm ra bản ghi.
- Các công bố khác của chính tổ chức hoặc đối tác có thể được ghép để xác định người học.
- Điểm và ghi chú hỗ trợ có thể là thông tin nhạy cảm dù không còn tên.
- Bản gốc, file trung gian, logs, backup hoặc export cũ vẫn chứa định danh.

Đây là bài toán **anonymization**: không chỉ xóa vài trường, mà phải đánh giá xem dữ liệu đã biến đổi có còn liên kết tới người có thể nhận diện được, theo những phương tiện có khả năng được sử dụng trong ngữ cảnh áp dụng hay không.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài **Anonymize data** thuộc chương **Data lifecycle**. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê/gắn nhãn nhạy cảm tới mục đích sử dụng/phạm vi chia sẻ, masking, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **anonymization**, **de-identification**, **pseudonymization**, **masking**, **redaction**, **tokenization**, **encryption** và **deletion**.
2. Nhận diện direct identifiers, quasi-identifiers, sensitive attributes, linkable metadata và các tập dữ liệu bên ngoài có thể ghép.
3. Định nghĩa **release context, đối tượng nhận, threat model, khả năng liên kết, tác động tiết lộ và mục đích hợp lệ** trước khi chọn kỹ thuật.
4. Áp dụng aggregation, suppression, generalization, binning, top/bottom coding, sampling hoặc noise theo thiết kế có kiểm chứng.
5. Hiểu cơ chế và giới hạn của **k-anonymity, l-diversity, t-closeness, differential privacy**, cũng như synthetic data.
6. Thiết kế luồng xử lý dữ liệu thật để tạo **data product giảm khả năng tái nhận diện**, đánh giá utility và rủi ro tồn dư trước chia sẻ.
7. Tạo pipeline có provenance, policy, kiểm thử, governance và audit, không làm lộ dữ liệu gốc qua staging, logs, backups, snapshots hay bản export.
8. Đánh giá tính phù hợp cho analytics, test environments, machine learning, RAG, công bố công khai và chia sẻ với đối tác.
9. Xây ví dụ SQL, Java/Spring Boot, YAML, Mermaid, test cases và checklist vận hành.

## 2. Từ dữ liệu nhận diện được đến dữ liệu vô danh: các khái niệm

### 2.1. Anonymization là một đánh giá về khả năng nhận diện

**Anonymization (vô danh hóa)** là quá trình biến đổi, giới hạn hoặc tổng hợp dữ liệu để các cá nhân trong dữ liệu **không còn được nhận diện một cách hợp lý trong ngữ cảnh và mô hình rủi ro liên quan**. Không có một thao tác `removeName()` phổ quát bảo đảm vô danh cho mọi tình huống.

Tính vô danh cần được xem theo:

- Tập dữ liệu cuối cùng.
- Bên giữ dữ liệu và bên có thể tiếp cận.
- Những tập thông tin khác có sẵn hoặc có khả năng xuất hiện.
- Công cụ, năng lực, thời gian và chi phí tái nhận diện hợp lý.
- Cách công bố: nội bộ hạn chế, đối tác, công khai trên Internet.
- Khả năng liên kết nhiều lần phát hành hoặc nhiều câu truy vấn.
- Kỹ thuật và nguồn dữ liệu thay đổi theo thời gian.

Đối với yêu cầu pháp lý hoặc quy định, khái niệm “anonymous” có định nghĩa và ngưỡng đánh giá tùy khu vực pháp lý; tổ chức phải đối chiếu quy định áp dụng, không tự lấy một thuật toán như bằng chứng tuân thủ.

### 2.2. Bảng phân biệt

| Kỹ thuật/khái niệm | Điều làm được | Điều **không** tự chứng minh |
| --- | --- | --- |
| **Anonymization** | Mục tiêu loại bỏ khả năng nhận diện hợp lý trong ngữ cảnh | Không có bảo đảm tuyệt đối chỉ từ tên thuật toán |
| **De-identification** | Giảm hoặc loại bỏ yếu tố nhận diện | Có thể vẫn tái nhận diện được |
| **Pseudonymization** | Thay định danh bằng mã/alias; giữ khả năng liên kết hoặc khôi phục trong điều kiện nào đó | Không tự thành anonymous data |
| **Masking** | Ẩn/che một phần giá trị khi xem/xuất | Có thể còn nhận diện qua trường khác |
| **Redaction** | Loại bỏ nội dung cụ thể khỏi đầu ra | Không chứng minh các trường còn lại an toàn |
| **Tokenization** | Thay giá trị bằng token, có thể tra cứu trong vault | Token có thể linkable; vault tồn tại |
| **Hashing** | Tạo biểu diễn dạng hash | Có thể đoán/đối chiếu, nhất là giá trị ít entropy |
| **Encryption** | Che nội dung trước bên không có khóa | Bên có khóa vẫn đọc được; không loại linkability khi giải mã |
| **Aggregation** | Tổng hợp nhiều record thành thống kê | Nhóm quá nhỏ hoặc truy vấn khác biệt vẫn có thể tiết lộ |
| **Deletion** | Loại bỏ dữ liệu theo scope/lifecycle | Không nhất thiết vô danh hóa các bản sao còn lại |
| **Synthetic generation** | Tạo dữ liệu mới dựa trên mô hình/quy tắc | Có thể ghi nhớ hoặc phản ánh record thật |

Chính sách phải phân loại kết quả dựa trên **đặc tính cuối**, không dựa vào tên hàm (ví dụ `anonymizeEmail`) hoặc tên file.

### 2.3. Pseudonymization hữu ích nhưng khác anonymization

Ví dụ thay email bằng một mã ngẫu nhiên:

```text
email: learner001@example.test
        |
        v
pseudonym: usr_7f25c9... (random token)
        |
        +-- protected mapping table: token -> email
```

Việc mapping table tồn tại khiến người có quyền có thể khôi phục danh tính. Ngay cả khi mapping bị tách khỏi bản chia sẻ, token ổn định có thể liên kết hành vi qua nhiều kỳ. **Đây có thể là biện pháp an toàn rất có giá trị cho xử lý nội bộ**, nhưng không nên tự gắn nhãn dữ liệu đầu ra `ANONYMOUS`.

### 2.4. Masking và redaction thường mang tính theo ngữ cảnh hiển thị

Một nhân viên hỗ trợ nhìn thấy `l***@example.test` thay email đầy đủ được giảm mức tiếp xúc. Nhưng:

- Backend có thể vẫn giữ email.
- Người xem có thể ghép với course, ngày sinh và profile khác.
- Logs hoặc API ẩn có thể trả raw email.
- Chuỗi masked nhất quán qua nhiều record có thể vẫn nhận diện một số người.

Masking là control **data minimization và access control**, không tự là anonymization.

### 2.5. Encryption không “anonymize” dữ liệu

Một database mã hóa ở trạng thái lưu và kết nối TLS khi truyền vẫn chứa hồ sơ nhận diện được, chỉ là có bảo vệ bí mật trước các actor nhất định. Dữ liệu được giải mã khi ứng dụng xử lý; access scope và retention vẫn cần kiểm soát.

### 2.6. Không có “mức vô danh vĩnh viễn” cho mọi phát hành

Một tập dữ liệu được đánh giá có rủi ro thấp hôm nay có thể bị liên kết với nguồn mới trong tương lai. Đánh giá cần ghi:

- Đối tượng phát hành đã xét.
- Giả định về thông tin phụ trợ (auxiliary information).
- Kỹ thuật/threshold đã dùng.
- Ngày và phiên bản dữ liệu.
- Rủi ro tồn dư và trigger review.

## 3. Data lifecycle: vô danh hóa ở đâu và để làm gì?

### 3.1. Chuỗi vòng đời

```mermaid
flowchart LR
    C["Collect minimum necessary data"]
    I["Inventory + classify"]
    P["Process for approved purpose"]
    D{"Need identifiable records?"}
    R["Restricted identifiable data"]
    T["Transform/de-identify for use"]
    A["Anonymization assessment"]
    O["Release/use approved output"]
    L["Retain/delete originals + copies"]
    C --> I --> P --> D
    D -->|"Yes and authorized"| R --> L
    D -->|"No"| T --> A --> O --> L
    A -->|"Risk too high"| T
```

Một pipeline có thể vừa tạo **output được đánh giá vô danh** vừa giữ **source identifiable** cho mục đích/retention riêng. Không vì output giảm rủi ro mà coi toàn bộ hệ thống đã “anonymized”.

### 3.2. Mục đích đi trước kỹ thuật

Ví dụ:

| Mục đích | Dữ liệu có thể cần | Dữ liệu không nên mặc định cần |
| --- | --- | --- |
| Báo cáo tỷ lệ hoàn thành | Khóa/kỳ, số enrolled/completed | Tên, email, số điện thoại, định danh hồ sơ |
| So sánh hiệu quả phương pháp học | Chỉ số kết quả được gom, cohort đủ lớn | Raw transcript/tin nhắn hỗ trợ |
| Kiểm thử API | Record synthetic với trạng thái nghiệp vụ | Bản sao production students |
| Khắc phục sự cố theo một case | Safe event refs, mã lỗi, scope nhỏ | Dump toàn database |
| Mô hình dự báo rủi ro bỏ học | Feature cần thiết, policy/training governance | Nhận diện trực tiếp không có căn cứ |
| Công bố nghiên cứu mở | Summary có đánh giá disclosure | Microdata có quasi-identifiers hiếm |

Nếu mục tiêu chỉ cần thống kê tổng hợp, **không nên tạo một file record-level rồi mới cố làm vô danh**, trừ khi thực sự có nhu cầu khoa học được phê duyệt.

### 3.3. Mỗi bản copy có vòng đời riêng

- Source database chứa định danh.
- Export tạm/ETL checkpoint có thể chứa raw rows.
- Staging table có thể còn IDs sau khi output đã aggregate.
- Notebook hoặc BI extract có thể lưu bản cũ.
- Backup/snapshot có thể phục hồi nội dung đã xóa.
- Logs, telemetry, error report có thể chứa query parameters/PII.
- Dữ liệu thử có thể được clone ra môi trường ít bảo vệ.
- Search index, embeddings và model artifacts có thể chứa/nhớ thông tin.

Không chỉ kiểm tra file cuối; cần **provenance, lineage, retention, quyền và biến thể dẫn xuất**.

### 3.4. Phân loại output không được tự động hạ theo tên job

Job `daily-anonymization` trả file `anonymized.csv` nhưng chứa email hash ổn định không đủ làm output thành PUBLIC. Tạo metadata đáng tin:

```yaml
derived_dataset:
  dataset_ref: course-completion-public-candidate
  source_ref: assessment-results-prod
  source_classification: CONFIDENTIAL
  transformation_ref: approved-cohort-aggregation-v2
  proposed_audience: PUBLIC
  anonymization_assessment_state: REVIEW_REQUIRED
  data_owner_ref: learning-results-owner
  approved_purpose_ref: annual-course-outcomes
  release_state: NOT_PUBLISHED
```

YAML là **metadata minh họa**, không thực thi privacy guarantee hoặc quyết định pháp lý tự động.

### 3.5. Dùng data minimization trước anonymization

Quy trình ưu tiên:

1. Xác định output fields, granularity, audience, purpose.
2. Tránh thu thập hoặc đưa vào pipeline trường không cần.
3. Tạo aggregate từ query scoped nếu đủ cho mục tiêu.
4. Áp disclosure controls lên thống kê.
5. Đánh giá rủi ro và utility.
6. Chỉ phát hành đúng đối tượng được phê duyệt.

Giảm dữ liệu **trước khi** tạo bản xuất giúp giảm số nơi phải bảo vệ raw PII.

## 4. Direct identifiers, quasi-identifiers và sensitive attributes

### 4.1. Phân loại thuộc tính

| Loại | Ví dụ | Vai trò trong đánh giá |
| --- | --- | --- |
| **Direct identifier** | Tên, email, số điện thoại, ID tài khoản định danh | Có thể nhận diện trực tiếp hoặc dễ tra cứu |
| **Quasi-identifier** | Tuổi/năm sinh, khu vực, giới tính, ngày hoàn thành, mã khóa hiếm | Có thể nhận diện khi kết hợp |
| **Sensitive attribute** | Điểm, hỗ trợ cá nhân, tình trạng kỷ luật hoặc dữ liệu hạn chế | Nội dung có nguy cơ lộ sau liên kết |
| **Linkable operational ID** | Event ID ổn định, session/device fingerprint, pseudonym | Ghép nhiều tập/đường xử lý |
| **Free-text/attachment** | Bình luận, transcript, PDF, ảnh, screenshot | Có thể chứa định danh không cấu trúc |
| **Metadata** | Timestamp, file path, URL, GPS/IP, author, tenant | Có thể thu hẹp tập người hoặc lộ context |

Một trường có thể là direct identifier trong bối cảnh này và quasi-identifier ở bối cảnh khác. Ví dụ mã học viên là direct đối với tổ chức có bảng đối chiếu nhưng có thể là pseudonym ổn định đối với người khác. **Không có danh mục bất biến áp cho mọi hệ thống**.

### 4.2. Quasi-identifiers hoạt động theo tổ hợp

Mỗi thuộc tính riêng lẻ có thể tương đối phổ biến, nhưng tổ hợp:

```text
birth_year = 1992
postal_area = AREA-07
course_id = C-07
completion_date = 2026-10-12
```

có thể chỉ còn một học viên trong một tập nhỏ. Người biết thời điểm hoàn thành từ bài đăng mạng xã hội hoặc chứng chỉ có thể liên kết. Vì vậy cần phân tích **joint uniqueness**, không chỉ đếm tần suất mỗi cột.

### 4.3. Dữ liệu thời gian, vị trí và đường đi

Chuỗi truy cập hoặc sự kiện theo thời gian có thể đặc trưng cho một cá nhân, ngay cả khi bỏ user ID. Dữ liệu vị trí chính xác, timeline học, timestamp giây hoặc chuỗi khóa đã tham gia có thể dễ bị liên kết hơn bảng tĩnh. Thường cần **coarsening, time buckets, suppression** và giảm độ dài chuỗi trước phát hành.

### 4.4. Free text và document metadata

Một trường `support_notes` có thể chứa “Mình là nhân viên của công ty X, học lớp tối thứ Năm”. Xóa tên/email từ schema không loại định danh nằm trong text. Nếu có OCR/NER/redaction, cần kiểm tra false negatives; không mặc định text model sẽ loại bỏ mọi thông tin nhận diện.

### 4.5. Các tập bổ trợ bên ngoài

Nguồn có thể dùng để ghép:

- Website công bố danh sách được cấp chứng chỉ.
- Hồ sơ nghề nghiệp/mạng xã hội với tên khóa và ngày học.
- Dữ liệu đã phát hành kỳ trước có stable IDs.
- Thông tin công khai về nhóm học rất nhỏ.
- Bảng khách hàng hoặc CRM của một đối tác.
- Dữ liệu bị lộ trước đây.

Trong đánh giá, không nên chỉ hỏi “bên ngoài có đúng mapping table của mình không?”, mà xem **nguồn thông tin hợp lý bên nhận có thể có được**.

## 5. Threat model: đánh giá ai có thể tái nhận diện

### 5.1. Đối tượng và khả năng

```mermaid
flowchart TD
    D["Derived dataset"]
    A["Internal analyst"]
    B["Approved external researcher"]
    C["Anonymous public"]
    K["Auxiliary knowledge / prior releases"]
    G["Identity lookup or linkage attempts"]
    D --> A
    D --> B
    D --> C
    K --> G
    A --> G
    B --> G
    C --> G
```

Mỗi audience khác nhau về công cụ, thông tin bổ trợ, quyền truy cập và khả năng cam kết không tái nhận diện. Một tập microdata có thể phù hợp trong **secure research enclave với hợp đồng/monitoring**, nhưng không phù hợp để public download.

### 5.2. Các loại rủi ro tiết lộ

| Rủi ro | Câu hỏi |
| --- | --- |
| **Identity disclosure** | Có thể xác định một record thuộc về ai không? |
| **Attribute disclosure** | Dù không xác định hoàn toàn, có thể suy ra điểm/tình trạng nhạy cảm không? |
| **Membership disclosure** | Có thể suy ra một người có trong dataset/chương trình không? |
| **Linkage** | Có thể nối các bảng/đợt phát hành thành hồ sơ phong phú không? |
| **Inference** | Có thể suy đoán thông tin về một nhóm nhỏ/cá nhân từ aggregate không? |
| **Model leakage** | Model/training output có vô tình ghi nhớ/tiết lộ record nguồn không? |

Giảm **identity disclosure** không tự xóa **attribute/membership disclosure**.

### 5.3. Một threat model phải có điều kiện rõ

```yaml
anonymization_threat_model:
  assessment_ref: ANON-ASSESS-2026-017
  source_ref: learner-outcomes
  intended_release: public_aggregate_report
  audience:
    - anonymous_internet
  potential_auxiliary_sources:
    - publicly_listed_course_completion_dates
    - previously_published_aggregate_reports
    - program_cohort_sizes
  threat_events:
    - linkage_of_rare_course_and_completion_date
    - inference_from_small_group_count
    - differencing_across_report_versions
  identified_high_risk_fields:
    - learner_ref
    - exact_completion_timestamp
    - fine_geography
    - rare_program_path
  release_decision: PENDING_RISK_AND_UTILITY_TESTS
```

Các nguồn/nhãn ví dụ không khẳng định có sẵn một công bố thật. Cần cập nhật khi audience/dataset và khả năng linkage đổi.

### 5.4. Public release có rủi ro khác controlled sharing

Với controlled access, tổ chức có thể áp hợp đồng, giới hạn truy vấn, ghi log, thiết lập safe room, yêu cầu xác thực/đào tạo và cấm tái nhận diện. Những biện pháp đó **giảm rủi ro trong ngữ cảnh**, nhưng không tự biến microdata còn nhận diện được thành “anonymous” theo mọi định nghĩa.

### 5.5. Lượng dữ liệu và khả năng liên kết

Dataset càng nhiều cột, càng chi tiết và càng có tính duy nhất, càng cần xem nguy cơ. Nhưng **ít dòng không luôn an toàn hơn**: một nhóm chỉ một học viên đôi khi còn dễ tiết lộ hơn cohort lớn. Một dashboard cho phép filter tùy ý có thể tái tạo câu trả lời về một người từ nhiều truy vấn.

### 5.6. Risk statement thay cho khẩu hiệu

Không đủ: “Dữ liệu vô danh vì chúng tôi đã xóa email”.

Tốt hơn:

> “Bản phát hành chỉ chứa số hoàn thành theo khóa/kỳ đã áp ngưỡng nhóm và kiểm soát truy vấn liên kỳ. Đã xem các nguồn thông tin bổ trợ xác định trong threat model, thử nghiệm liên kết và kiểm tra giới hạn. Quyết định chỉ áp dụng cho artifact/version/audience này và có trigger review.”

Ngay cả phát biểu này cần evidence cụ thể; không được dùng như giấy bảo đảm không thể tái nhận diện trong mọi tình huống.

## 6. Quy trình anonymization có quản trị

### 6.1. Một pipeline chuẩn

```mermaid
flowchart TD
    A["Approved purpose and audience"]
    B["Inventory source, labels and copies"]
    C["Select minimum fields and records"]
    D["Identify direct/quasi/sensitive attributes"]
    E["Threat model and re-identification risks"]
    F["Choose transformation + disclosure controls"]
    G["Create versioned candidate output"]
    H["Test privacy risk + data utility"]
    I{"Acceptable under release policy?"}
    J["Independent review + approval"]
    K["Controlled release/usage"]
    L["Monitor reuse, drift, new auxiliary data"]
    M["Restrict further / redesign"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|"Yes"| J --> K --> L
    I -->|"No or unknown"| M --> F
```

Trong pipeline thực, một số bước có thể lặp nhiều lần. Điều kiện quan trọng là **không public candidate output trước khi risk/utility review và approval hoàn tất**.

### 6.2. Vì sao cần version/content binding?

Một file `cohort-summary-v1` đã được duyệt có thể khác `v2` nếu xuất thêm phân nhóm giới tính/ngày/thành phố. Approval cho v1 không tự áp cho v2. Metadata cần ràng buộc:

- Dataset/source version.
- Transformation code/config version.
- Quasi-identifier definitions và thresholds.
- Output schema/granularity.
- Threat model và intended audience.
- Policy/reviewer/decision.
- Timestamp và review triggers.

### 6.3. Phân quyền người thao tác

| Vai trò | Trách nhiệm | Giới hạn |
| --- | --- | --- |
| Data owner | Xác định mục đích, nguồn, disclosure policy | Không tự bỏ kiểm tra bảo mật theo ý muốn |
| Data engineer | Biến đổi dữ liệu, quản lý ETL | Không mặc định quyền công khai raw data |
| Privacy/security reviewer | Đánh giá tái nhận diện và release controls | Raw data access theo nhiệm vụ |
| Domain expert | Kiểm tra utility và ý nghĩa số liệu | Không tự xem PII không cần |
| Platform/IAM owner | Enforce storage/API permissions | Không là người duy nhất quyết định nội dung public |
| Auditor | Xem decisions/metadata/provenance | Không cần toàn raw dataset |
| Incident responder | Containment khi phát hành sai | Evidence được giới hạn và bảo vệ |

Tổ chức nhỏ có thể gộp vai trò nhưng cần nguyên tắc **least privilege, trách nhiệm rõ và kiểm soát bù trừ**.

### 6.4. Ngưỡng chấp nhận theo use case

Không chọn một con số `k` hoặc `epsilon` chung cho mọi dataset. Xác định:

1. Loại tiết lộ nguy hiểm nhất.
2. Mức độ nhạy cảm và ảnh hưởng của kết quả.
3. Audience public hay controlled.
4. Khả năng sử dụng thông tin phụ trợ.
5. Tần suất phát hành và liên kết các kỳ.
6. Cách đo utility đủ cho mục tiêu.
7. Ngưỡng/biện pháp bù trừ được người có thẩm quyền phê duyệt.

Một số kỹ thuật có thuộc tính toán học chặt cho một loại threat model, nhưng **vẫn cần chọn tham số, cơ chế thực thi và phạm vi phát hành đúng**.

## 7. Kỹ thuật 1: bỏ định danh và giảm thuộc tính

### 7.1. Suppression/redaction

**Suppression** loại bỏ một trường hoặc giá trị, ví dụ không xuất email, mã học viên, số điện thoại. Có thể bỏ cả record/nhóm có nguy cơ cao tùy mục đích, nhưng không được tự làm sai độ bao phủ thống kê mà không mô tả.

```text
Source:
  learner_ref, email, birth_year, postal_area, course_id,
  completion_date, score, support_notes

Candidate:
  birth_decade, broad_region, course_group, completion_quarter,
  score_band
```

Đây **chỉ là candidate de-identified**, chưa thể kết luận anonymous nếu các tổ hợp vẫn quá hiếm hoặc kết hợp với nguồn khác.

### 7.2. Generalization và coarsening

| Dữ liệu chi tiết | Biến đổi ví dụ | Trade-off |
| --- | --- | --- |
| Ngày sinh | Nhóm tuổi rộng | Mất độ chính xác cho phân tích tuổi |
| Postal code nhỏ | Vùng địa lý rộng | Mất chi tiết vùng |
| Exact timestamp | Tháng/quý | Không nghiên cứu được hành vi theo giờ |
| Điểm chính xác | Score band | Mất phân phối chi tiết |
| Khóa hiếm | Nhóm chuyên ngành | Mất phân tích từng khóa |
| Sự kiện từng lần click | Số sự kiện theo cohort | Mất chuỗi hành vi |

**Coarsening không chỉ làm tròn**; chọn bins cần dựa trên phân phối thực để giảm nguy cơ uniqueness, tránh nhóm ở rìa chỉ có một người.

### 7.3. Top-/bottom-coding

Các giá trị cực đoan có thể nhận diện người hiếm, ví dụ “số năm kinh nghiệm 49” hoặc “điểm rất cao duy nhất”. Có thể nhóm tất cả trên một ngưỡng thành `X+` hoặc thấp hơn thành `≤Y` tùy phân tích. Nhưng nếu cả nhóm vẫn chỉ một người, nguy cơ không biến mất.

### 7.4. Sampling

Chỉ phát hành một mẫu có thể giảm số bản ghi, nhưng **không tự loại membership/linkage risk**, đặc biệt nếu xác suất chọn và nguồn bổ trợ đã biết. Sampling còn ảnh hưởng bias/utility và cần mô tả phương pháp.

### 7.5. Loại bỏ metadata

Với PDF/Excel/ảnh:

- Author, comments, tracked changes.
- Hidden sheets/columns, named ranges.
- EXIF/device/location metadata.
- Internal hyperlinks, document properties.
- Embedded files/thumbnail previews.
- File paths hoặc object names có ID.

Không chỉ xem những gì hiển thị trên màn hình; cần kiểm tra cả **cấu trúc và lớp ẩn**. Một file đã redacted bằng hình chữ nhật đen nhưng text layer vẫn copy được là chưa được loại bỏ dữ liệu.

### 7.6. Vẫn cần kiểm tra ghép

Nếu output còn `birth_decade + broad_region + rare_course_group` và các kỳ khác công bố đủ chi tiết, khả năng tái nhận diện vẫn có thể cao. Kết hợp suppression/generalization với thử nghiệm linkage và release review.

## 8. Kỹ thuật 2: aggregation và statistical disclosure control

### 8.1. Tại sao aggregate thường là điểm bắt đầu tốt?

Khi mục tiêu là đếm số học viên hoàn thành theo khóa/kỳ, không cần phát hành từng record. Một dataset:

```csv
course_group,period,completed_count
backend-foundations,2026-Q3,138
cloud-foundations,2026-Q3,92
```

có ít liên kết tới cá nhân hơn microdata. Nhưng nếu `completed_count=1` hoặc bảng có filter trừ ra một người, thống kê cũng có rủi ro.

### 8.2. Small cell suppression

Một quy tắc có thể yêu cầu không phát hành cell count dưới ngưỡng `m` do policy quy định:

```text
if cell_count < minimum_release_size:
    suppress_or_combine_cell
```

Không mặc định `m=5` hay bất kỳ số cụ thể nào là đủ trong mọi bối cảnh. Ngưỡng phụ thuộc dữ liệu, audience, khả năng liên kết, chuỗi phát hành và mục tiêu sử dụng.

### 8.3. Complementary suppression

Giả sử bảng:

| Kết quả | Số người |
| --- | ---: |
| Hoàn thành | 98 |
| Chưa hoàn thành | Đã ẩn |
| Tổng | 100 |

Người đọc vẫn suy ra số chưa hoàn thành là **2** bằng phép trừ. Chỉ che một cell yếu không đủ nếu có marginal totals. Cần **secondary/complementary suppression**, điều chỉnh tổng hoặc thiết kế query/release để không khôi phục cell nhạy.

### 8.4. Differencing across releases

Nếu hôm qua công bố `completed_count=99` và hôm nay công bố `completed_count=100` cho cohort mà người đọc biết chỉ một người vừa hoàn thành, có thể suy ra kết quả cá nhân. Cần đánh giá:

- Tần suất refresh.
- Cohort inclusion/exclusion.
- Overlapping filters.
- Public dashboards có truy vấn tùy ý.
- Public releases của nhiều nguồn cùng lúc.

**Đánh giá từng bảng độc lập có thể bỏ sót leakage khi ghép nhiều bảng**.

### 8.5. SQL aggregate minh họa

```sql
-- Query minh họa trong PostgreSQL; tenant/period đã được
-- xác thực ở server context, không lấy trực tiếp từ người gọi.
SELECT
    course_group,
    date_trunc('quarter', finalized_at) AS period_start,
    COUNT(DISTINCT learner_ref) AS completed_count
FROM approved_course_completion_view
WHERE tenant_id = :verified_tenant_id
  AND finalized_at >= :approved_from
  AND finalized_at < :approved_to
  AND completed = TRUE
GROUP BY course_group, date_trunc('quarter', finalized_at);
```

Đây là bước **tạo số liệu**, không phải chứng minh anonymization. Cần kiểm tra phân phối nhóm, suppression/perturbation, overlapping releases, completeness và khả năng suy luận; tên view/chủ đề là ví dụ, không có sẵn trong PostgreSQL.

### 8.6. Không làm lộ nhóm hiếm qua lỗi/empty response

Một API trả `404` cho nhóm không có ai và `200 count=1` cho một học viên có thể tạo membership oracle. Khi release công khai, policy cần xem cả **lỗi, status code, timing và filter combinations**, không chỉ cột output.

### 8.7. Kết hợp nhóm mà không gian dối số liệu

Gộp những khóa nhỏ thành `OTHER_COURSES` có thể giảm chi tiết và giữ số tổng, nhưng nếu một khóa quá hiếm vẫn dễ suy ra từ nguồn phụ trợ thì rủi ro còn. Báo cáo phải mô tả quy tắc aggregation/suppression để người phân tích không hiểu sai số liệu.

## 9. Kỹ thuật 3: k-anonymity và equivalence classes

### 9.1. Ý tưởng

Một bảng dạng microdata thỏa mãn **k-anonymity** theo tập quasi-identifiers đã chọn khi mỗi tổ hợp giá trị quasi-identifiers xuất hiện ít nhất `k` lần trong bảng đã phát hành.

Ví dụ minh họa:

| Birth decade | Broad region | Course group | Count |
| --- | --- | --- | ---: |
| 1990s | Region A | Backend | 5 |
| 1990s | Region B | Backend | 8 |
| 2000s | Region A | Cloud | 6 |

Nếu toàn bộ QI được xét chỉ gồm ba cột này, mọi equivalence class ở trên có kích thước ít nhất 5. Tuy nhiên đây là **kiểm tra cấu trúc một bản dữ liệu với QI đã lựa chọn**, không chứng minh không thể nhận diện người thật qua những thông tin khác.

### 9.2. k-anonymity không phải ngưỡng thần kỳ

Giới hạn quan trọng:

- Nếu bỏ sót một quasi-identifier thực sự, uniqueness có thể bị đánh giá sai.
- Homogeneity: trong một nhóm 5 người, cả 5 cùng có cùng sensitive outcome thì vẫn suy ra được outcome.
- Background knowledge: attacker biết thêm một người thuộc nhóm nào.
- Linkage với bản công bố trước đó hoặc bảng bên ngoài.
- Group size 5 không đồng nghĩa xác suất tái nhận diện chính xác là 1/5.
- Không tự giảm nguy cơ membership disclosure trong mọi bối cảnh.
- Không có bảo đảm chống suy luận khi public query filter và refresh liên tục.

Chọn `k` phải đi cùng threat model, sensitivity, utility và audience; **không tự kết luận k=5 hay k=10 đủ theo quy định**.

### 9.3. SQL kiểm tra equivalence classes

```sql
-- Dữ liệu giả định đã có các QI coarsened.
-- Đây là test group size, KHÔNG là chứng nhận anonymous.
SELECT
    birth_decade,
    broad_region,
    course_group,
    COUNT(*) AS group_size
FROM anonymization_candidate
GROUP BY birth_decade, broad_region, course_group
HAVING COUNT(*) < :reviewed_minimum_k
ORDER BY group_size ASC;
```

Nếu query trả rows, ứng viên **chưa đạt ngưỡng group size được đặt ra** cho QI xác định. Nếu query không trả rows, vẫn phải kiểm tra attributes còn lại, record-level links, external data, released versions và nhạy cảm trong nhóm.

### 9.4. Chú ý trùng record của cùng một người

Nếu một học viên có 10 events, `COUNT(*)` cho nhóm QI có thể là 10 dù chỉ một học viên. Khi một người có nhiều rows, định nghĩa equivalence classes và group support phải phản ánh **số cá nhân distinct** và cách một người đóng góp dữ liệu. Không để record multiplicity tạo cảm giác đạt k giả.

Ví dụ test theo distinct subject reference trong **môi trường hạn chế, trước khi loại ID**:

```sql
SELECT
    birth_decade,
    broad_region,
    course_group,
    COUNT(DISTINCT subject_ref) AS distinct_people
FROM restricted_anonymization_workspace
GROUP BY birth_decade, broad_region, course_group
HAVING COUNT(DISTINCT subject_ref) < :reviewed_minimum_k;
```

Không xuất `subject_ref` trong dữ liệu phát hành; dùng nó có kiểm soát **chỉ để đánh giá nội bộ**. `COUNT(DISTINCT)` có semantics riêng với NULL và record linking; cần kiểm tra dữ liệu nguồn đầy đủ/đúng.

### 9.5. Generalization có thể tạo bias

Nếu bỏ những nhóm hiếm khỏi dữ liệu, các subgroup có rủi ro cao có thể bị loại khỏi phân tích. Phải đo:

- Tỷ lệ records được giữ.
- Sự lệch phân phối score/course/region.
- Biến động kết quả nghiệp vụ.
- Các nhóm bị suppress có bị mất đại diện không.

Đánh giá **privacy và utility** song song, không chạy tối ưu để đạt k bằng cách xóa mọi trường cần nghiên cứu.

## 10. Kỹ thuật 4: l-diversity và t-closeness

### 10.1. Tại sao nhìn k-anonymity chưa đủ?

Giả sử một equivalence class gồm 8 học viên cùng nhóm QI, và cả 8 đều có `academic_intervention=true`. Người biết một cá nhân thuộc nhóm có thể suy ra thuộc tính đó, dù không chỉ ra được bản ghi cụ thể. Đây là dạng **attribute disclosure**.

### 10.2. l-diversity

**l-diversity** bổ sung ý tưởng rằng mỗi equivalence class cần có mức độ đa dạng hợp lý về sensitive attribute (có nhiều biến thể/giá trị đủ ý nghĩa tùy định nghĩa). Có nhiều biến thể của l-diversity, ví dụ distinct, entropy, recursive; không chỉ một phép đếm đơn giản đáp ứng mọi threat model.

Hạn chế:

- Các giá trị khác nhau nhưng về mặt ngữ nghĩa gần nhau có thể vẫn tiết lộ nhiều.
- Khi phân phối sensitive attribute trong toàn dataset rất lệch, yêu cầu đa dạng có thể không phù hợp.
- Việc thỏa điều kiện trên một thuộc tính không bảo vệ tất cả thuộc tính khác.
- Linkage/correlation/membership vẫn phải xem riêng.

### 10.3. t-closeness

**t-closeness** đặt ràng buộc rằng phân phối sensitive attribute trong mỗi equivalence class không quá khác biệt so với phân phối trong tập tham chiếu, theo một khoảng cách phân phối được chọn và ngưỡng `t`. Kết quả phụ thuộc **distance metric, population/reference distribution và tham số**; không có một tiêu chuẩn universal chỉ từ từ “t-closeness”.

### 10.4. Chọn mô hình theo dữ liệu

| Mô hình | Tập trung | Không tự giải quyết |
| --- | --- | --- |
| k-anonymity | Mức giống nhau của tổ hợp QI | Homogeneous sensitive attributes, cross-release inference |
| l-diversity | Diversity của sensitive attributes trong nhóm | Semantic similarity hoặc skewness trong nhiều bối cảnh |
| t-closeness | Khoảng cách phân phối sensitive attribute | Tất cả nguồn auxiliary data, membership và dynamic queries |
| Differential privacy | Giới hạn ảnh hưởng của một cá nhân lên output theo tham số/cơ chế | Mọi vấn đề dữ liệu và triển khai ngoài DP boundary |

Những phương pháp này có thể bổ sung nhau, nhưng **không thay cho quản trị dataset, legal review, access control hoặc data minimization**.

### 10.5. Ví dụ nhóm điểm chưa an toàn

Giả sử lớp chỉ có năm người; các điểm cuối kỳ của năm người đều ở nhóm `90–100`. Dù mỗi người không bị chỉ ra riêng trong bảng, người đã biết một học viên thuộc lớp có thể suy ra mức điểm rất cao. Giải pháp có thể là:

- Gộp cohort rộng hơn theo kỳ hoặc ngành.
- Chỉ công bố thống kê không tiết lộ sensitive outcome của nhóm nhỏ.
- Áp disclosure controls cho các bảng phụ/truy vấn chồng lấn.
- Với nhiều truy vấn, cân nhắc cơ chế bảo vệ formal phù hợp.

Không tự “làm đẹp” phân phối bằng cách thay đổi điểm thật mà không mô tả được ý nghĩa và tác động khoa học.

## 11. Kỹ thuật 5: differential privacy (DP)

### 11.1. Ý tưởng trực quan

**Differential privacy** là một khuôn khổ toán học định nghĩa giới hạn mức thay đổi phân phối kết quả của một thuật toán khi dữ liệu đầu vào thay đổi ở một cá nhân (theo quan hệ neighboring datasets đã định nghĩa).

Một định nghĩa thường gặp của \((\varepsilon,\delta)\)-DP là:

\[
\Pr[M(D)\in S]\le e^{\varepsilon}\Pr[M(D')\in S]+\delta
\]

với mọi tập kết quả \(S\) và cặp tập dữ liệu lân cận \(D,D'\) theo định nghĩa của hệ thống. Cần làm rõ adjacency **add/remove one person** hay **replace one person**; lựa chọn này ảnh hưởng sensitivity và tham số.

### 11.2. Vai trò của epsilon và delta

| Tham số | Diễn giải khái niệm |
| --- | --- |
| `epsilon (ε)` | Giới hạn tỉ lệ ảnh hưởng tới phân phối đầu ra giữa datasets lân cận; nhỏ hơn thường bảo vệ mạnh hơn trong một setup cố định |
| `delta (δ)` | Mức slack xác suất trong approximate DP; cần được chọn và giải trình |
| Sensitivity | Mức thay đổi tối đa của truy vấn do dữ liệu một cá nhân theo adjacency |
| Privacy budget | Tài nguyên riêng tư được tiêu thụ khi thực hiện nhiều truy vấn/phát hành |
| Composition | Nhiều kết quả DP kết hợp có thể tiêu thụ budget, cần tính bằng accounting phù hợp |

**Không chọn epsilon tùy tiện rồi viết “đã đạt anonymous”**. Phải xác định mechanism, unit of protection, sensitivity, clipping/bounding, randomness, composition, budget và threat model.

### 11.3. Ví dụ count query với Laplace noise

Với truy vấn **đếm số người** mà mỗi cá nhân được bảo đảm đóng góp nhiều nhất 1 vào count (theo add/remove adjacency), global \(L_1\) sensitivity là 1. Một ví dụ cơ chế Laplace:

\[
\widetilde{c}=c+\operatorname{Laplace}(0,1/\varepsilon).
\]

Đây là ví dụ **cơ chế DP cho một count được giới hạn đóng góp**, không có nghĩa mọi dashboard hay toàn bộ chuỗi counts được bảo đảm ε-DP chỉ vì thêm noise vào từng ô.

### 11.4. Pseudocode DP count (để hiểu, không dùng production)

```text
function dpCountAuthorizedCohort(rawRows, approvedQuery, epsilon):
    assert epsilon > 0 and approved by privacy policy
    assert single verified person cannot contribute more than one
    assert query scope and neighboring-dataset relation are defined
    assert privacy budget available for dataset and audience

    trueCount = countDistinctPeopleWithApprovedCriteria(
        rawRows, approvedQuery
    )
    randomNoise = trustedDpMechanism.sampleLaplace(
        location=0, scale=1/epsilon
    )
    reserveAndCommitBudgetForRelease()
    return trueCount + randomNoise
```

Trong triển khai phải dùng **cơ chế tạo số ngẫu nhiên, accounting và library DP đã được kiểm chứng**. Không dùng `Math.random()` hoặc tự viết mã mật mã/DP naive cho dữ liệu nhạy cảm, không đưa trueCount ra log công khai. Một số hệ thống cần xử lý rounding, clamping và consistency; post-processing không làm suy yếu DP guarantee trong các giả định, nhưng biểu diễn và privacy analysis phải chính xác.

### 11.5. Bounded contribution

Nếu một người đăng ký 15 khóa và một truy vấn đếm mọi lần hoàn thành, thay đổi dữ liệu của người đó có thể làm count đổi 15. Dùng sensitivity 1 là sai trừ khi:

- Một người chỉ đóng góp tối đa 1 theo định nghĩa query/unit.
- Hoặc có clipping/bounding đóng góp theo quy tắc được phân tích.
- Hoặc sensitivity đã được tính theo mức tác động tối đa thực sự.

**Unit of privacy** (event, learner, household…) là quyết định thiết kế đầu tiên, không chỉ tham số của hàm noise.

### 11.6. Composition và truy vấn nhiều lần

Nếu người dùng được phép yêu cầu kết quả DP vô hạn với các seeds độc lập, lấy trung bình nhiều lần có thể làm giảm noise và tổng privacy loss tăng theo composition. Cần:

- Privacy ledger/budget per dataset/cohort/scope.
- Giới hạn truy vấn và các bộ lọc.
- Reuse/caching output theo release khi phù hợp.
- Composition accountant.
- Quản lý các lần phát hành ở các hệ thống khác nhau.

Một dashboard cần thiết kế query plan, không “rải noise” độc lập vô hạn rồi xem đã an toàn.

### 11.7. DP không bảo vệ toàn bộ pipeline trước khi output

DP chỉ bảo vệ output trong phạm vi thuật toán/cơ chế được phân tích. Source rows, training data, query processing, temporary tables, logs và backups vẫn cần:

- IAM/least privilege.
- Encryption/secure transport.
- Data minimization.
- Retention/deletion.
- Access review và incident response.

Không dùng nhãn “DP report” để cho phép source DB hoặc model training artifacts được truy cập công khai.

### 11.8. Differential privacy và utility

Noise làm kết quả bớt chính xác. Với nhóm rất nhỏ, số đếm có thể âm hoặc lệch nhiều, cần policy về display/reporting và giới hạn diễn giải. Không “sửa số cho đẹp” trong báo cáo mà không hiểu hậu quả thống kê; cần mô tả uncertainty phù hợp audience và loại nghiên cứu.

### 11.9. Không dùng DP cho mọi mục tiêu một cách máy móc

Nếu business purpose yêu cầu gửi đúng kết quả học tập cho từng học viên, một noisy score có thể là sai nghiệp vụ. Ở đó giải pháp là **identity-bound access và authorization**, không phải anonymization hoặc DP. DP phù hợp hơn với một số dạng thống kê/phân tích có thể chấp nhận noise và được thiết kế đúng.

## 12. Kỹ thuật 6: dữ liệu tổng hợp (synthetic data)

### 12.1. Synthetic không phải một khái niệm đồng nhất

Có thể chia:

1. **Rule-based synthetic:** tạo records từ quy tắc giả hoàn toàn, không dùng hồ sơ thật.
2. **Statistics-based synthetic:** tạo từ phân phối/thống kê đã được đánh giá.
3. **Generative synthetic:** học mô hình từ dữ liệu thật rồi sinh bản ghi mới.
4. **Privacy-preserving synthetic:** có các cơ chế/đảm bảo riêng tư chính thức được phân tích, ví dụ dùng DP trong pipeline phù hợp.

Loại đầu thường phù hợp cho **test fixtures nghiệp vụ** khi các edge cases được thiết kế rõ. Loại generative có thể **memorize** một số record thật và cần kiểm thử privacy riêng.

### 12.2. Một record nhìn giả nhưng nguồn vẫn nhạy cảm

Nếu lấy hồ sơ học viên thật rồi thay tên thành “Người dùng 001” nhưng giữ điểm, ngày học, khóa và ghi chú, đó không trở thành synthetic an toàn. Gắn tên `fake_data.csv` không thay provenance.

### 12.3. Thiết kế synthetic fixtures

```json
{
  "learnerRef": "SYNTH-LEARNER-001",
  "courseId": "SYNTH-COURSE-007",
  "enrollmentStatus": "ACTIVE",
  "assessmentScore": 85,
  "containsProductionPersonalData": false,
  "generationMethod": "RULE_BASED_SYNTHETIC"
}
```

Các ID giả không nên vô tình trùng user thật hoặc gọi endpoint production. Thiết kế test cases bao gồm missing values, invalid states, multi-tenant boundaries, outliers và các tình huống nghiệp vụ cần kiểm tra.

### 12.4. Privacy tests đối với generative synthetic

Nếu huấn luyện mô hình trên hồ sơ thật, cần đánh giá:

- Exact/near-duplicate record extraction.
- Membership inference.
- Attribute inference.
- Rare records/outlier memorization.
- Linkage giữa synthetic và dữ liệu công khai.
- Privacy–utility trade-off.
- Truy cập và retention của training corpus/model checkpoints.

Không suy luận “được sinh bởi AI” đồng nghĩa “không chứa PII”.

### 12.5. Synthetic quality và utility

Một bộ dữ liệu test hoàn toàn giả có thể không có cấu trúc correlation quan trọng; cần thiết kế scenarios có ý nghĩa (đăng ký lại khóa, nhiều attempts, điểm chưa final, tenant sai, absence/expiry). Nhưng giữ correlation không phải lý do copy raw hồ sơ production vào test. Tách **functional realism** khỏi **personal identifiability**.

### 12.6. Tài liệu về synthetic cần minh bạch

Ghi phương pháp, tham số, nguồn thống kê được phép, đánh giá privacy, hạn chế representativeness và conditions khi chia sẻ. Không tuyên bố synthetic output “vô danh tuyệt đối” nếu chưa kiểm chứng khả năng nhớ/ghép từ dữ liệu huấn luyện.

## 13. Hashing, HMAC, tokenization và deterministic pseudonyms

### 13.1. Hash email không phải vô danh hóa

Ví dụ:

```text
sha256("learner@example.test") -> fixed hexadecimal digest
```

Email có không gian dự đoán tương đối nhỏ và nhiều nguồn danh sách công khai. Người có thể băm các giá trị đoán trước rồi so khớp. Hash ổn định còn cho phép liên kết các record/các kỳ phát hành.

**Hashing không làm mất khả năng nhận diện một cách đáng tin chỉ vì digest không hiển thị tên.**

### 13.2. Salt, keyed HMAC và token vault

| Kỹ thuật | Lợi ích | Giới hạn |
| --- | --- | --- |
| Unsalted hash | Dễ so sánh equality | Dễ dictionary/linkage với inputs đoán được |
| Salted hash | Giảm precomputed dictionary reuse | Nếu salt public và đầu vào dễ đoán, vẫn có thể dò |
| Keyed HMAC | Khó tính digest cho guesses nếu không có key | Key holder có thể liên kết; output vẫn pseudonymous |
| Random token + mapping vault | Tách raw identifier khỏi consumer | Mapping/vault vẫn chứa khả năng khôi phục |
| Random per-release pseudonym | Giảm cross-release linkability | Các quasi-identifiers còn có thể link |

Không có kỹ thuật nào trong bảng tự biến toàn bộ data row thành anonymous; chúng chủ yếu phục vụ **pseudonymization và kiểm soát liên kết**.

### 13.3. Khi pseudonymization là lựa chọn đúng

Phân tích nội bộ cần nối các sự kiện của cùng một học viên trong một quý để cải thiện chất lượng học, nhưng không cần nhìn email. Có thể:

- Cấp token chuyên biệt theo purpose/project.
- Tách mapping table sang vùng có quyền đặc biệt.
- Hạn duration, owner và access của mapping.
- Hạn linkability giữa các hệ thống và kỳ.
- Kiểm tra free text/quasi-identifiers còn lại.
- Vẫn phân loại dataset là dữ liệu có khả năng nhận diện theo policy.

Đây là lựa chọn hợp lý khi **nghiệp vụ thật cần longitudinal linkage**, và chính sách cho phép xử lý đó; không nên hứa đã anonymous.

### 13.4. Token vault và quyền kiểm soát

Một service có quyền `REIDENTIFY`, `EXPORT_MAPPING` hoặc đọc token vault có quyền nhạy cảm. Đặt audit, purpose, SoD, JIT khi phù hợp và retention cho cả mapping lẫn records. Không lưu mapping vào logs/ETL exports/backup public.

### 13.5. Không tái tạo link qua metadata

Ngay cả token ngẫu nhiên khác mỗi kỳ, cặp `course_id + exact_completion_date + rare_event` có thể nối được cùng người. Cần xem tất cả fields và auxiliary information, không chỉ cơ chế thay khóa.

## 14. Anonymization không đồng nghĩa data masking trong ứng dụng

### 14.1. Masking theo role

Một màn hình support có thể trả:

```json
{
  "caseRef": "SUPPORT-TEST-017",
  "learnerRef": "L-TEST-001",
  "contactHint": "l***@example.test",
  "status": "UNDER_REVIEW"
}
```

Đây là **view hạn chế thông tin**, phù hợp với least privilege. Nhưng `learnerRef` vẫn linkable; backend có thể có raw records, nên không gắn nhãn view là public anonymous.

### 14.2. Dynamic data masking tại database

Một DB feature có thể thay đổi giá trị hiển thị theo role, nhưng actor đặc quyền hoặc query khác có thể đọc raw value. Masking at query time không tự bảo vệ backups, logs hoặc các bảng khác. **Không dùng quyền masking để thay đánh giá anonymization cho dữ liệu xuất công khai**.

### 14.3. Redaction trong logs/PDF

Thay `Authorization: Bearer <token>` bằng `Authorization: [REDACTED]` giúp bảo vệ log; vẫn phải xem IP, URL, timestamps, body, exceptions và correlation IDs có thể nhận diện. Một PDF có black boxes phải đảm bảo **text layer/metadata đã bị xóa thực**, không chỉ che hình.

### 14.4. Data view có mục đích khác public data product

| Tình huống | Kiểm soát phù hợp hơn |
| --- | --- |
| Học viên xem điểm của mình | Authentication/record authorization, không làm noise điểm |
| Support chỉ cần contact hint | Dynamic masking, purpose-based DTO |
| ETL nội bộ cần join events | Pseudonymization và mapping vault |
| Public thống kê hàng quý | Aggregation, disclosure controls, release review |
| Test API | Synthetic fixtures, không dùng raw production |
| Audit incident | Protected references, hạn raw access, retention |

Chọn kỹ thuật từ **yêu cầu nghiệp vụ**, không chỉ từ mong muốn “gắn nhãn anonymous”.

## 15. Re-identification attacks và đánh giá rủi ro

### 15.1. Linkage attack

Attacker có một bảng kết quả khóa học không có tên và một trang chứng chỉ công khai có khóa/ngày tốt nghiệp. Nếu tổ hợp QI chỉ có một ứng viên, attacker có thể liên kết bản ghi.

Kiểm thử phù hợp cần:

1. Xác định các QI khả dụng ở output.
2. Xác định nguồn auxiliary có khả năng truy cập hợp lý.
3. Đánh giá uniqueness và overlap.
4. Thử linkage trên dữ liệu giả/được phép.
5. Ghi false matches, uncertainty và residual risk.

Không chạy các hoạt động tái nhận diện trên dữ liệu người thật ngoài phạm vi cho phép. Có thể làm assessment bằng môi trường restricted có reviewer được ủy quyền.

### 15.2. Attribute inference

Nếu một cohort chỉ gồm ba học viên và cả ba nhận cùng một đánh giá nhạy cảm, việc công bố phân phối có thể tiết lộ thuộc tính dù không ai được chỉ định record cụ thể. Cần suppression/aggregation và đánh giá phân phối sensitive attributes.

### 15.3. Membership inference

Chỉ biết một người có nằm trong tập “học viên bị xử lý kỷ luật” hoặc “đã tham gia chương trình đặc biệt” cũng có thể nhạy cảm. Một báo cáo chỉ công bố count có thể tiết lộ membership qua differencing khi người quan sát biết quy mô cohort còn lại.

### 15.4. Reconstruction từ nhiều aggregate

Nếu người dùng được phép truy vấn mọi filter/nhóm tùy ý, họ có thể lấy chênh lệch giữa các tổng để suy ra thông tin cá nhân. Không đủ để mỗi truy vấn có ít nhất 5 records nếu có nhiều truy vấn liên quan cho phép cô lập một record. Cần:

- Query restrictions.
- Release planning/cell suppression complement.
- Rate limits nhưng không chỉ rate limits.
- DP và privacy accounting nếu thích hợp.
- Theo dõi/chặn overlapping releases theo thiết kế.

### 15.5. Rare records và outliers

Một học viên là người duy nhất học khóa C-99 vào ngày cụ thể hoặc có giá trị cực đoan có thể dễ bị nhận diện. Cân nhắc generalization, suppression, top coding hoặc không phát hành record-level details. Tác động utility phải được ghi và review.

### 15.6. Khả năng của người nhận

Một đối tác đã có CRM riêng có thể liên kết dữ liệu dễ hơn người dùng Internet ngẫu nhiên. Hợp đồng cấm re-identification là kiểm soát giảm rủi ro **hành vi người nhận**, không phải thuộc tính kỹ thuật “anonymous” tự thân. Ghi rõ reliance on recipient controls khi đánh giá.

## 16. Đánh giá utility cùng privacy

### 16.1. Không thể tối ưu một phía

Xóa hết mọi dòng và cột tạo ra file không còn thông tin cá nhân, nhưng cũng không giải quyết mục đích báo cáo. Một thuật toán thêm noise vô hạn có thể giảm utility. Mục tiêu là **kết quả đủ dùng cho purpose với rủi ro tiết lộ chấp nhận được theo review**.

### 16.2. Các khía cạnh utility

| Khía cạnh | Câu hỏi |
| --- | --- |
| Completeness | Bao nhiêu record/group bị loại? |
| Accuracy | Chênh lệch thống kê so với dữ liệu chuẩn ra sao? |
| Bias/fairness | Nhóm hiếm có bị suppress quá mức không? |
| Granularity | Còn khả năng phân tích khóa/kỳ/nhóm phù hợp không? |
| Consistency | Có mâu thuẫn giữa tổng và các bảng con không? |
| Timeliness | Dữ liệu còn đúng kỳ/thời điểm không? |
| Reproducibility | Có thể tái lập cùng release với version/seed theo policy không? |
| Fitness for purpose | Bên nhận có thực hiện được phân tích đã duyệt không? |

Không nên công khai true counts, noise seeds/individual contributions ở audit rộng để “giải thích” một DP output nếu việc đó phá privacy protection.

### 16.3. Chỉ số đánh giá

Ví dụ đối với báo cáo tổng hợp:

```text
coverage_rate
  = represented_eligible_people / all_eligible_people

suppression_rate
  = suppressed_candidate_cells / candidate_cells

aggregate_absolute_error
  = abs(released_estimate - true_count)

group_imbalance
  = variation of retained population by approved cohort
```

Mẫu số/định nghĩa phải rõ; có thể không định nghĩa khi bằng 0. Các metric này không trực tiếp đo re-identification risk. Privacy assessment cần chỉ số và thử nghiệm riêng theo threat model.

### 16.4. Synthetic utility tests

Với test data, ngoài tỷ lệ trùng thống kê hãy thử:

- Constraints: kết quả chỉ final sau khi khóa/kỳ kết thúc.
- Referential integrity: course/learner/attempt có quan hệ phù hợp.
- Boundary conditions: nhiều lần học, null fields, course hiếm.
- Multi-tenant isolation.
- Drift qua kỳ.
- Không lặp lại record thật theo exact/nearness detection phù hợp.

Synthetic dataset chất lượng tốt phục vụ test không nhất thiết có cùng phân phối mọi biến với production.

### 16.5. Human review cho utility rất quan trọng

Một chuyên gia domain cần xác nhận các bins và cách gộp cohort không làm sai nghĩa số liệu. Ví dụ “completion rate” phải thống nhất denominators, xử lý học viên rút học hoặc chuyển lớp, không dùng privacy suppression như cách che số liệu xấu.

## 17. Kiến trúc pipeline: tách vùng raw, xử lý và phát hành

### 17.1. Data zones và trust boundaries

```mermaid
flowchart LR
    SRC[("Raw learner data")]
    R["Restricted processing zone"]
    OUT["Candidate transformed output"]
    VAL["Privacy + utility validation"]
    REV["Independent release review"]
    PUB[("Approved audience store")]
    LOG[("Protected metadata audit")]
    TMP[("Restricted temp/ETL workspace")]
    SRC -->|"Scoped authenticated access"| R
    R --> TMP
    R --> OUT --> VAL --> REV
    REV -->|"Approved version only"| PUB
    VAL --> LOG
    REV --> LOG
    TMP -->|"Lifecycle disposal"| LOG
```

**Source, temporary processing và release output phải có kiểm soát độc lập.** Không dùng cùng một public bucket cho raw extracts và báo cáo đã duyệt. Nếu chuyển output tới CDN/search/partner, tạo metadata về recipient và copies.

### 17.2. Tập kiểm soát tại mỗi zone

| Zone | Cần kiểm soát |
| --- | --- |
| Raw source | Classification, access control, audit, retention, backups |
| Restricted processing | Service identity, approved purpose, limited SQL/columns, encryption |
| Temp/checkpoint | Access hạn chế, TTL, không log record, xử lý lỗi |
| Candidate output | Label `REVIEW_REQUIRED`, private ACL, content/version binding |
| Privacy validation | Threat model, test uniqueness/linkage/disclosure, evidence |
| Utility validation | Phân phối, sai lệch, completeness, business definitions |
| Approved release | Audience/expiry/license/purpose, publishing gate, monitoring |
| Downstream copies | Catalog, lineage, deletion/review triggers, external obligations |

Khi một assessment thất bại, candidate output phải **tiếp tục private**; không có fallback “cho phép tải vì analytics deadline”.

### 17.3. Kiểm soát query đầu nguồn

Ứng dụng báo cáo không nên cần `SELECT *` trên profile/verification. Dùng view, stored query hoặc policy service giới hạn tenant/kỳ/record và chỉ các cột cần cho phân tích. Dù output cuối là aggregate, phần xử lý vẫn có khả năng truy cập dữ liệu có định danh nên quyền phải hạn chế.

### 17.4. Idempotency và versioning

Khi pipeline retry:

- Không tạo nhiều raw extracts ngoài ý muốn.
- Không gửi candidate chưa review qua email.
- Không phát hành hai lần theo cùng một approval đã hết hạn.
- Tham chiếu source snapshot, transform version và release version.
- Re-evaluate khi schema hoặc người nhận đổi.

**Approved version** là artifact đã kiểm tra cụ thể, không phải quyền blanket cho mọi output của job.

### 17.5. Mã hóa và pseudonymization cho vùng xử lý

Ngay cả khi mục tiêu là anonymization, raw zone có thể cần TLS/mTLS, encryption at rest, access logging, tokenization hoặc pseudonymization để giảm số người thấy định danh. Những kiểm soát này **bảo vệ quá trình**, không tự chứng nhận output anonymous.

### 17.6. Không lưu mẫu dữ liệu thật trong error

Một ETL job có thể log hàng lỗi khi parser gặp định dạng không hợp lệ:

```text
BAD:
  parse failed for row: full_name=..., email=..., score=...

BETTER:
  parse failed; source_ref=grade-feed; row_ref=opaque-00017;
  error_code=INVALID_SCORE_FORMAT; release_ref=ANON-RUN-017
```

`row_ref` vẫn có thể liên kết tới cá nhân trong môi trường nội bộ, nên giữ log có quyền/retention phù hợp.

## 18. SQL thực hành: thiết kế nguồn và dữ liệu phát hành

### 18.1. Mô hình bảng nguồn minh họa

```sql
-- Dữ liệu thật thuộc vùng restricted; tên schema chỉ là ví dụ.
CREATE TABLE restricted_learning_events (
    event_ref        VARCHAR(120) PRIMARY KEY,
    learner_ref      VARCHAR(120) NOT NULL,
    tenant_ref       VARCHAR(120) NOT NULL,
    course_ref       VARCHAR(120) NOT NULL,
    course_group     VARCHAR(120) NOT NULL,
    postal_area      VARCHAR(50),
    birth_year       INTEGER,
    event_at         TIMESTAMPTZ NOT NULL,
    completed        BOOLEAN NOT NULL,
    final_score      NUMERIC(5, 2),
    support_notes    TEXT
);
```

Các tên trường có thể là direct/quasi/sensitive identifiers tùy context. Bảng không phải schema sẵn có. Không đưa bảng này vào public schema hoặc file repo/test.

### 18.2. Tạo bảng summary candidate theo purpose

```sql
-- Query tạo số đếm, CHƯA tự giải quyết disclosure risk.
SELECT
    tenant_ref,
    course_group,
    date_trunc('quarter', event_at) AS quarter_start,
    COUNT(DISTINCT learner_ref)
        FILTER (WHERE completed = TRUE) AS completed_people,
    COUNT(DISTINCT learner_ref) AS observed_people
FROM restricted_learning_events
WHERE tenant_ref = :verified_tenant_ref
  AND event_at >= :approved_start
  AND event_at < :approved_end
GROUP BY
    tenant_ref, course_group, date_trunc('quarter', event_at);
```

Query minh họa cần được domain expert kiểm tra: một người có thể có nhiều events/attempts và denominator “observed_people” không nhất thiết bằng “eligible/enrolled_people”. Hãy dùng định nghĩa completion/enrollment chuẩn đã duyệt. Không public `tenant_ref` nếu nó là quasi-identifier hoặc kết hợp làm nhóm quá nhỏ.

### 18.3. Một điều kiện filter cho screening

```sql
WITH candidate AS (
    SELECT course_group,
           date_trunc('quarter', event_at) AS quarter_start,
           COUNT(DISTINCT learner_ref) AS people_count
    FROM restricted_learning_events
    WHERE tenant_ref = :verified_tenant_ref
    GROUP BY course_group, date_trunc('quarter', event_at)
)
SELECT course_group, quarter_start, people_count
FROM candidate
WHERE people_count < :approved_minimum_group_size;
```

Đây là screening các nhóm nhỏ, **không phải thuật toán đầy đủ để quyết định publish**. Nếu kết quả rỗng, vẫn cần kiểm tra complementary suppression, overlapping releases, sensitive attributes và data utility. Ngưỡng phải do policy xác định, không hard-code vào tài liệu như chuẩn chung.

### 18.4. Tạo release riêng thay vì dùng raw DB view

Một cách tổ chức:

```sql
CREATE TABLE release_candidate_metrics (
    release_ref       VARCHAR(160) NOT NULL,
    course_group      VARCHAR(120) NOT NULL,
    quarter_start     DATE NOT NULL,
    completed_count   INTEGER,
    disclosure_state  VARCHAR(40) NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (release_ref, course_group, quarter_start)
);
```

Tạo bảng trong **vùng private**. Khi privacy reviewer approve đúng release/version, một job riêng có quyền hạn chế có thể chuyển tập columns/rows được phép sang đích. Không cho public clients query `release_candidate_metrics` trước approval. `disclosure_state` là metadata kỹ thuật, không tự thực thi access control.

### 18.5. Kiểm thử leaked identifiers ở schema

```text
for every column in publicReleaseSchema:
    assert column is part of approvedOutputContract
    assert no direct identifier column
    assert no unreviewed stable pseudonym
    assert no raw free-text or hidden document metadata
```

Schema test không thay content-based tests: một trường tên `summary` vẫn có thể chứa nguyên email trong text.

### 18.6. Có thể dùng view có bảo vệ nội bộ

Một view chỉ chọn đúng cột còn nhận diện được có thể hữu ích cho analysts theo purpose. Nhưng nếu reviewer quyết định nó chỉ là **pseudonymized**, phải giữ trong restricted access và không copy vào public releases.

## 19. Java/Spring Boot: data contract và publish gate

### 19.1. Tách request thống kê khỏi raw entity

Ví dụ response DTO chỉ có số liệu cần thiết:

```java
package com.example.learning.privacy;

import java.time.LocalDate;

public record CohortSummaryView(
        String courseGroup,
        LocalDate quarterStart,
        Long completedCount
) {}
```

DTO này giảm số field nhưng **chưa chứng minh privacy**; có thể còn group counts quá nhỏ. Không dùng `CohortSummaryView` như lệnh mặc định được công khai.

### 19.2. Mô hình decision có trường dữ liệu cần thiết

```java
package com.example.learning.privacy;

public record AnonymizationReleaseRequest(
        String candidateRef,
        String intendedAudienceRef,
        String purposeRef
) {}
```

Chỉ coi đây là input **request**. Server phải lấy actor identity từ authentication context và asset metadata/version, classification, release approval từ nguồn tin cậy; không chấp nhận caller tự đặt `isAnonymous=true` hoặc `privacyApproved=true`.

### 19.3. Policy service minh họa

```java
package com.example.learning.privacy;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class AnonymizedReleaseGate {
    private final TrustedReleaseRegistry registry;
    private final AudiencePolicy audiencePolicy;
    private final Clock clock;

    public AnonymizedReleaseGate(
            TrustedReleaseRegistry registry,
            AudiencePolicy audiencePolicy,
            Clock clock) {
        this.registry = Objects.requireNonNull(registry);
        this.audiencePolicy = Objects.requireNonNull(audiencePolicy);
        this.clock = Objects.requireNonNull(clock);
    }

    public ReleaseVerdict evaluate(
            String authenticatedActorRef,
            AnonymizationReleaseRequest request) {
        if (authenticatedActorRef == null || request == null) {
            return ReleaseVerdict.DENY;
        }
        var candidate = registry.loadVerifiedCandidate(
                request.candidateRef());
        if (candidate == null || !candidate.hasTrustedProvenance()
                || !candidate.privacyAssessmentPassed()
                || !candidate.utilityAssessmentPassed()) {
            return ReleaseVerdict.REVIEW_REQUIRED;
        }
        Instant now = Instant.now(clock);
        if (!candidate.approvalStillValidAt(now)
                || !candidate.approvedFor(request.purposeRef(),
                                         request.intendedAudienceRef())
                || !audiencePolicy.canPublish(
                        authenticatedActorRef, candidate)) {
            return ReleaseVerdict.DENY;
        }
        return ReleaseVerdict.ALLOW_VERSIONED_RELEASE;
    }
}
```

`TrustedReleaseRegistry`, `AudiencePolicy`, `ReleaseVerdict` và các methods là **application-specific types chưa triển khai**, mã chỉ minh họa trách nhiệm enforcement. `privacyAssessmentPassed` phải tham chiếu assessment có authority, version/content hash và evidence, không là cờ Boolean do caller tự tạo.

### 19.4. Authorization không phải phép kiểm tra duy nhất

`ALLOW_VERSIONED_RELEASE` có nghĩa **phát hành theo approval và scope**, không phải engine tự chứng minh thuật toán DP/aggregation đúng. Reviewer cần kết quả privacy/utility, data contract và các giới hạn cụ thể. Khi candidate thay đổi giữa check và publish, phải re-evaluate và dùng provider version preconditions/transactional safeguards.

### 19.5. Đừng public raw record rồi mới gọi anonymizer bất đồng bộ

Sai:

```text
upload raw CSV to public object storage
schedule anonymization task asynchronously
if task succeeds, replace file later
```

Nguy cơ: có cửa sổ công khai raw. Đúng hơn: xử lý trong vùng hạn chế, tạo candidate private, kiểm tra và approve, **chỉ upload đúng final immutable artifact vào public zone**.

### 19.6. Các API đích khác nhau

Một API `GET /me/grades` phải trả điểm thật theo authn/authz; một API `GET /public/course-completion` trả summary đã được approve, áp risk/utility controls. Không để endpoint public nhận arbitrary SQL filter khiến người dùng tạo reconstruction queries.

### 19.7. Không log raw thông tin trong pipeline

```java
// Anti-pattern: tránh stringify toàn record hoặc candidate file.
log.info("Anonymization input={}", rawLearnerRow);

// Ví dụ metadata an toàn hơn:
log.info("privacyRelease candidateRef={} policyRef={} verdict={}",
        candidateRef, policyRef, verdict);
```

Ngay cả `candidateRef` có thể liên kết tới cá nhân/tenant, nên logs cần quyền truy cập và retention phù hợp.

## 20. Privacy review: đánh giá trước và sau biến đổi

### 20.1. Một review form

```yaml
anonymization_release_review:
  review_ref: ANON-REV-2026-026
  candidate_ref: quarterly-learning-outcomes-v3
  source_ref: assessed-learning-events-prod
  source_classification: CONFIDENTIAL
  intended_audience: public_report_readers
  purpose_ref: aggregate_program_quality_reporting
  dataset_version_ref: snapshot-q4-v3
  transform_version_ref: aggregation-policy-v2
  proposed_output_fields:
    - course_group
    - quarter
    - completed_count
  removed_direct_identifiers:
    - learner_ref
    - email
  indirect_identifiers_reviewed:
    - rare_course_group
    - small_cohort
    - time_bucket
  privacy_tests:
    - small_cell_screening
    - complementary_suppression_check
    - cross_release_difference_check
    - external_linkage_review
  utility_tests:
    - completeness
    - business_count_reconciliation
    - subgroup_bias_review
  reviewer_ref: designated-privacy-reviewer
  data_owner_ref: learning-outcomes-owner
  status: REVIEW_REQUIRED
  output_publication_state: PRIVATE_CANDIDATE
```

Mẫu chỉ lưu metadata. Không lưu raw IDs/records hoặc reconstruction attempts gây tiết lộ trong form chung. Kết quả assessment phải có evidence và scope; `REVIEW_REQUIRED` không tự biến thành `PASS` khi đủ các keys.

### 20.2. Privacy test với thông tin phụ trợ

Reviewer cần trả lời:

- Output còn tổ hợp QI hiếm không?
- Có bộ dữ liệu phát hành trước có thể ghép không?
- Có public website/certificates/course rosters dùng để link không?
- Có group-size inference hoặc sensitive homogeneity không?
- Data có small-cell differences qua từng kỳ không?
- Bên nhận có CRM/đặc quyền bổ trợ nào?
- Có giới hạn thực tế của techniques/measurements không?

### 20.3. Utility test

Domain expert cần kiểm tra:

- Định nghĩa số hoàn thành hợp lệ.
- Không đếm attempts trùng thành nhiều người.
- Course grouping đủ cho mục tiêu phân tích.
- Suppression không tạo mô tả sai lệch nghiêm trọng.
- Noise (nếu có) có diễn giải uncertainty phù hợp.
- Các thay đổi theo thời gian không chỉ phản ánh transform drift.

### 20.4. Release verdict

```text
NOT_READY:
  source/label/owner incomplete

NEEDS_TRANSFORMATION:
  quasi-identifiers or small groups too revealing

CONTROLLED_ACCESS_ONLY:
  utility requires detailed microdata; no public release

APPROVED_AGGREGATE_RELEASE:
  reviewed output/version/audience, residual risk accepted

DENIED:
  purpose or disclosure risk incompatible with publication
```

Không phải tất cả dữ liệu cần biến thành public anonymous output; **CONTROLLED_ACCESS_ONLY** có thể là quyết định tốt khi nghiên cứu cần microdata chi tiết.

### 20.5. Đóng một review

Một review được đóng khi có:

- Source/version và scope.
- Test evidence, reviewer/decision.
- Output manifest/content digest.
- Publishing action và destination.
- Verification rằng đúng version/schema được phát hành.
- Chính sách retention và nguồn/bản copy.
- Residual risk, assumptions và future triggers.

Không kết luận “anonymous forever” hoặc “privacy guaranteed” nếu phương pháp chỉ giảm rủi ro theo giả định cụ thể.

## 21. Retention, deletion và chuyện “vô danh” ở từng bản sao

### 21.1. Source còn nhận diện được phải được quản trị riêng

Một public aggregate release có thể đã được privacy review, nhưng database nguồn vẫn có email/điểm và chịu retention/consent/contractual obligations riêng. **Không gắn nhãn toàn tenant là anonymous** vì có một báo cáo đã được duyệt.

### 21.2. Staging/ETL copies

Pipeline có thể tạo:

- CSV tạm trên runner.
- Intermediate object ở cloud bucket.
- Database staging tables.
- Retry/DLQ messages chứa raw rows.
- Notebook outputs, caches, local downloads.
- Debug snapshots.

Mỗi bản cần classification, owner, access, TTL và deletion/disposition. Có thể thiết kế in-memory processing hoặc direct aggregate để giảm copies, nhưng vẫn phải xem crash dumps/logging.

### 21.3. Backup và restore

Xóa source record hoặc mapping table không tự xóa mọi bản backup tức thì. Tùy chính sách, backup có lifecycle và hold riêng; khi restore phải re-apply deletion/expiry và không phát hành lại data đã bị loại hoặc raw snapshot ra vùng công khai.

### 21.4. Có nên xóa mapping table để thành anonymous?

Xóa mapping của pseudonyms có thể giảm khả năng khôi phục trực tiếp, nhưng **không đủ** nếu stable tokens/quasi-identifiers vẫn có thể liên kết qua nguồn khác. Đồng thời, một số mục đích hợp lệ có preservation/retention obligations; không xóa mappings trái quy trình. Cần review rủi ro trên dữ liệu còn lại và các copies.

### 21.5. Backups chứa keys/tokens

Nếu token vault/mapping đã được xóa khỏi production, bản backup của vault có thể vẫn tạo khả năng re-identify. Đánh giá cả **data row, mapping, encryption/HMAC keys và access paths**, không chỉ file CSV đã biến đổi.

### 21.6. Legal/preservation hold

Một hold hợp lệ có thể yêu cầu bảo toàn records trong phạm vi. Việc anonymize hoặc delete không được tự ý phá evidence đang chịu nghĩa vụ bảo toàn. Trách nhiệm, căn cứ, scope, hạn review và kết thúc hold cần được quản trị theo policy.

### 21.7. Một lịch retention minh họa

| Tài sản | Lifecycle cần định nghĩa |
| --- | --- |
| Raw learner record | Thời hạn theo purpose/nghĩa vụ nguồn |
| Pseudonym mapping/vault | Thời hạn/scope riêng, quyền rất hạn chế |
| ETL raw temp | TTL ngắn và verification disposal |
| Anonymous candidate private | Chỉ tồn tại trong kỳ review hợp lệ |
| Approved public aggregate | Thời hạn công bố, cập nhật/thu hồi và phiên bản |
| Privacy test evidence | Metadata có scope, tránh raw identifier |
| Re-identification test artifacts | Bảo vệ cao và hạn chế retention |
| Backup/DR images | Lifecycle và restore reconciliation |

Không gán một con số ngày chung vì mục đích/luật/hợp đồng/mức rủi ro khác nhau.

## 22. Bảo vệ logs, metrics, traces và telemetry

### 22.1. Log có thể làm lộ những gì pipeline đã loại khỏi output

Ví dụ job đã tạo aggregate, nhưng log:

```text
WARN failed to parse row:
 learner_ref=L-TEST-001 email=learner@example.test
 final_score=91 support_notes=PRIVATE...
```

Như vậy output có thể giảm rủi ro nhưng tổ chức đã tạo **bản copy PII ở log**. Log có thể được gửi tới SIEM/observability vendor rộng hơn DB và giữ lâu hơn.

### 22.2. Safe structured event

```json
{
  "eventType": "privacy_release_assessment",
  "sourceRef": "assessment-results-prod",
  "candidateRef": "quarterly-learning-outcomes-v3",
  "policyRef": "public-statistics-release-v2",
  "assessmentRef": "ANON-REV-2026-026",
  "verdict": "REQUIRES_TRANSFORMATION",
  "reasonCodes": [
    "SMALL_COHORT_DISCLOSURE_RISK",
    "CROSS_RELEASE_DIFF_RISK"
  ],
  "observedAt": "2026-11-30T08:00:00Z"
}
```

Đây là event giả lập. Không cần email/học viên/row values trong alert chung. Metadata vẫn cần quyền và retention.

### 22.3. Metrics theo nhóm nhỏ cũng có thể lộ

Một dashboard nội bộ hoặc public đo `completed_count{course="C-99", instructor="X"}=1` có thể tiết lộ hành vi khi cohort nhỏ và tên giảng viên được biết. Privacy review áp cả **metrics labels, tags, tracing attributes**.

### 22.4. Tracing và support tickets

Không đưa nguyên JSON request/response chứa raw learner fields vào span attributes. Một incident ticket có screenshot/copy data cũng cần cùng classification và retention. Dùng opaque refs, safe error code, trace ID có quyền và dữ liệu synthetic cho reproduction.

### 22.5. External telemetry/AI services

Gửi candidate microdata sang một model hoặc DLP scanner bên thứ ba để “kiểm tra vô danh” bản thân là **một data transfer**, có thể cần thẩm quyền/hợp đồng/giảm dữ liệu và review riêng. Không mặc định external tool không lưu/training data; đánh giá năng lực và cấu hình đúng trước khi dùng.

## 23. Analytics, BI dashboards và công bố lặp lại

### 23.1. Dashboard có bộ lọc là hệ thống truy vấn

Một bảng summary có thể an toàn khi chỉ publish ba nhóm lớn, nhưng dashboard cho phép:

```text
course=C-07
AND period=2026-Q4
AND city=Region A
AND ageBand=60+
AND completionStatus=false
```

có thể thu hẹp về một người. Vì vậy cần **query authorization, dimension restrictions, small-cell controls, cumulative release assessment và budget** khi cần. Frontend ẩn một bộ lọc không đủ nếu backend API vẫn nhận mọi filters.

### 23.2. Differencing qua API

Nếu public API trả `count(all learners)=100` và `count(except cohort X)=99`, người xem suy ra nhóm X có một record. Thêm threshold cho từng response chưa chắc chặn được nếu vẫn cho các truy vấn chồng lấn. Có thể giới hạn query templates, fixed cohorts, complementary suppression hoặc dùng DP được thiết kế đúng.

### 23.3. Scheduled reports

Hằng ngày/quý publish số liệu mới cũng có thể cho phép suy luận bằng thay đổi theo thời gian. Khi một học viên mới đăng ký/hoàn thành, delta của báo cáo công khai có thể tiết lộ kết quả. Cần xem refresh cadence và public release compositions.

### 23.4. Public data portal

Một data portal nên có release manifest:

```yaml
public_data_release:
  release_ref: public-learning-outcomes-2026-q4
  data_product_ref: approved-course-cohort-aggregates
  approved_version_ref: v3
  output_schema_ref: cohort-metrics-v2
  purpose_ref: public-program-quality-reporting
  assessment_ref: ANON-REV-2026-026
  publication_audience: ANONYMOUS_PUBLIC
  release_state: PENDING_REVIEW
  storage_zone: private_candidate
  allowed_query_dimensions:
    - course_group
    - quarter
  free_form_microdata_export: false
  reviewer_ref: designated-data-owner
```

Mẫu không chứng minh vô danh và không thay access controls; phải kiểm tra actual file content, docs/metadata và dashboard APIs.

### 23.5. Dataset có thể thay phân loại qua thời gian

Khi source có thêm cột cá nhân hoặc có thêm dữ liệu công khai bên ngoài, một release từng được duyệt có thể cần đánh giá lại. **Release review trigger** không chỉ là thay schema, mà còn thay audience, law/contract assumptions, external auxiliary information hoặc hệ thống cung cấp truy vấn.

## 24. Machine learning, RAG và model artifacts

### 24.1. Không chỉ file training mới chứa rủi ro

ML lifecycle có:

- Raw training corpus.
- Cleaned/deduplicated datasets.
- Feature store.
- Embeddings/vector indexes.
- Checkpoints và model weights.
- Evaluation prompts/results.
- Model outputs và logs.

Một model có thể ghi nhớ chuỗi hiếm, tiết lộ membership hoặc tái tạo training examples trong một số tình huống. **Gắn tên “anonymized training data” không thay threat modeling hoặc privacy testing cho model artifacts**.

### 24.2. RAG và ACL propagation

Một chatbot public chỉ nên retrieve tài liệu đã được approved public; chunk/embedding từ support notes hay hồ sơ riêng có thể lộ qua snippets hoặc generated answer nếu retrieval thiếu ACL. Anonymization/pseudonymization của chunk còn cần đánh giá khả năng ghép và tác động của metadata.

### 24.3. Model training cần purpose và minimization

Trước khi train:

1. Tách trường cần để học task.
2. Loại direct identifiers không có căn cứ.
3. Review free text, IDs, rare events.
4. Xem train/validation/test split và leakage.
5. Hạn access tới checkpoints/model artifacts.
6. Khi public model, thử membership/extraction/linkage theo quyền.
7. Xác định retention/deletion và khả năng đáp ứng yêu cầu trên dữ liệu nguồn.

Một số phương pháp như DP-SGD có thể cung cấp bảo đảm formal theo giả định và accounting phù hợp, nhưng không tự giải quyết mọi rủi ro về prompt, deployment, model outputs hoặc quyền truy cập.

### 24.4. “Synthetic by LLM” vẫn cần kiểm tra

Nếu đưa raw learner profiles vào LLM rồi yêu cầu “viết lại thành dữ liệu giả”, output có thể giữ nét đặc trưng hoặc nguyên một số giá trị. Hơn nữa, việc gửi raw profiles tới provider là một luồng xử lý/chia sẻ riêng cần authority. Ưu tiên **rule-based synthetic** cho test khi đáp ứng nhu cầu, và privacy evaluation cho generative synthetic nếu cần.

### 24.5. Không đánh giá an toàn chỉ bằng exact-match

Model có thể không lặp exact record nhưng sinh record gần giống, hoặc cho phép suy luận thuộc tính. Các tests cần xét near-duplicates, extraction risks và linkability; nếu không có khả năng kiểm thử đủ, ghi `ASSESSMENT_INCOMPLETE` thay vì `PRIVACY_SAFE`.

## 25. Case study A: báo cáo hoàn thành khóa học cho đối tác

### 25.1. Bối cảnh

Một tổ chức đào tạo vận hành Spring Boot/Java, PostgreSQL, data warehouse và dashboard. Đối tác chương trình muốn biết:

- Số người đã đăng ký và hoàn thành từng nhóm khóa học.
- Tỷ lệ hoàn thành theo quý.
- Mức thay đổi giữa các kỳ.

Đối tác **không cần** xem email, mã học viên, số giấy tờ, ngày sinh chính xác, điểm từng bài hoặc support tickets.

### 25.2. Dữ liệu nguồn

```csv
learner_ref,email,birth_year,postal_area,course_id,completed_at,score
L-TEST-001,learner001@example.test,1992,AREA-07,C-07,2026-10-12,91
L-TEST-002,learner002@example.test,1997,AREA-08,C-12,2026-10-13,85
L-TEST-003,learner003@example.test,1992,AREA-07,C-07,2026-10-12,93
```

Đây là **dữ liệu synthetic**. Nếu chỉ bỏ `email` rồi xuất, còn `learner_ref` và tổ hợp QI cho phép liên kết. Nếu hash `learner_ref` bằng SHA-256 cố định, vẫn có stable pseudonym và quasi-identifiers; không tự biến thành anonymous.

### 25.3. Tách ba data products

| Data product | Dữ liệu | Audience | Xử lý |
| --- | --- | --- | --- |
| `raw-assessment-records` | Điểm/hồ sơ từng người | Service và người được cấp quyền | Restricted retention |
| `internal-longitudinal-analysis` | Pseudonym + sự kiện cần thiết | Analysts theo purpose | Không công khai, mapping tách biệt |
| `partner-quarterly-summary` | Course group/quarter/count/rate | Named partner sau review | Aggregation và disclosure checks |

Tách products tránh dùng một file “vừa raw vừa aggregate” và mở quyền rộng chỉ để tiện phân tích.

### 25.4. Thiết kế query đúng mục đích

```sql
WITH per_learner AS (
    SELECT tenant_ref,
           course_group,
           date_trunc('quarter', event_at) AS quarter_start,
           learner_ref,
           BOOL_OR(completed AND final_score IS NOT NULL) AS completed
    FROM restricted_learning_events
    WHERE tenant_ref = :verified_tenant_ref
      AND event_at >= :approved_start
      AND event_at < :approved_end
    GROUP BY tenant_ref, course_group,
             date_trunc('quarter', event_at), learner_ref
)
SELECT course_group,
       quarter_start,
       COUNT(*) AS observed_people,
       COUNT(*) FILTER (WHERE completed) AS completed_people
FROM per_learner
GROUP BY course_group, quarter_start;
```

Đây là query minh họa, không định nghĩa completion chính thức. Một học viên chuyển kỳ hoặc có attempts khác nhau có thể cần logic riêng. Sau query vẫn cần **small-cell/complementary suppression, linkage, differencing và utility review**.

### 25.5. Nguy cơ nhóm một người

Giả sử nhóm khóa `rare-course` trong quý chỉ có một học viên, và một thông báo công khai cho biết người đó là ai. Công bố `completed_people=1` làm lộ outcome theo known membership. Một reviewer có thể:

- Gộp với nhóm khóa đủ rộng.
- Công bố theo năm thay quý.
- Bỏ một số phân nhóm quá hiếm.
- Điều chỉnh totals bằng complementary suppression.
- Không công bố raw microdata.

Lựa chọn cuối phải xem utility và policy, không làm sai số một cách không minh bạch.

### 25.6. Khác biệt theo audience

Đối tác nghiên cứu được xác thực và có nghĩa vụ bảo mật có thể được dùng một **controlled data product** chi tiết hơn báo cáo public, nhưng vẫn cần purpose, data minimization, quyền, retention, no-reidentification agreements khi thích hợp và đánh giá đầy đủ. Không gọi microdata còn linkable là anonymous chỉ vì có hợp đồng.

### 25.7. Release approval mẫu

```yaml
release_review_result:
  release_ref: partner-course-outcomes-q4-v3
  source_ref: restricted-learning-events-prod
  candidate_version_ref: v3
  audience_ref: named-approved-partner
  purpose_ref: quarterly-program-evaluation
  transformation_ref: cohort-aggregation-v2
  privacy_review_ref: ANON-REV-2026-026
  utility_review_ref: QUALITY-REV-2026-019
  permitted_fields:
    - course_group
    - quarter_start
    - observed_people
    - completed_people
  forbidden_fields:
    - learner_ref
    - email
    - exact_completion_date
    - support_notes
  release_state: REVIEW_PENDING
  sharing_mode: identity_bound_delivery
```

Các trường chỉ là ví dụ, chưa có approval thật. Nếu output là `REVIEW_PENDING` thì vẫn phải private; chỉ được publish khi điều kiện quyết định được xác minh.

### 25.8. Thử liên kết qua các kỳ

Team phải so sánh v1/v2/v3 và các dashboard khác. Nếu chỉ một nhóm tăng từ 5 lên 6 và thông tin bổ trợ xác định ai mới tham gia, release có thể tiết lộ membership/outcome. Cần kiểm soát cadence, cohort filters, suppression và thông tin phát hành trước.

### 25.9. Bằng chứng đóng

Một kết quả được phép đóng khi:

1. Có schema/transform version và manifest đúng.
2. Query và definition được domain reviewer xác nhận.
3. Privacy assessment gồm uniqueness/linkage/differencing và giới hạn.
4. Utility tests đạt ngưỡng được duyệt.
5. Named recipient access có TTL/audit thích hợp.
6. Raw exports/temp logs không bị đưa ra ngoài.
7. Backup/retention/copies được quản trị.
8. Release thật được kiểm chứng cùng version approved.

## 26. Case study B: “anonymized” test data vẫn tái nhận diện được

### 26.1. Tình huống

Đội QA cần dữ liệu để test việc học viên đăng ký nhiều khóa, nộp nhiều bài và xem kết quả. Một engineer lấy snapshot production, bỏ cột `full_name`/`email`, thay `learner_ref` bằng hash không salt rồi copy sang staging. Một public preview environment dùng database đó; logs ghi timestamps và course IDs.

Đội cho rằng dữ liệu đã anonymous vì “không còn tên”.

### 26.2. Nguyên nhân

- Hash ổn định có thể được dò với tập candidate IDs.
- Quasi-identifiers và chuỗi hành vi vẫn liên kết được.
- Staging có quyền public và truy cập yếu hơn production.
- Backups và logs chứa dữ liệu.
- Một tool QA có thể xuất nguyên DB.
- Không có privacy assessment hoặc data-generation provenance.

### 26.3. Thiết kế lại

Đầu tiên hỏi **test case thực sự cần gì**:

- Học viên giả đã/ chưa đăng ký.
- Khóa đang mở/đã đóng.
- Nhiều lần nộp bài/attempts.
- Điểm hợp lệ/không hợp lệ.
- Tenant isolation.
- Deadline/timezone boundary.
- Các tình huống duplicate/event replay.

Có thể tạo **rule-based synthetic fixtures** đáp ứng logic, không cần bản sao production.

### 26.4. Data generator minh họa

```java
package com.example.learning.testdata;

import java.time.Instant;

public record SyntheticLearningAttempt(
        String learnerRef,
        String courseRef,
        int attemptNumber,
        int score,
        boolean finalized,
        Instant submittedAt
) {}
```

Ví dụ fixture:

```json
[
  {
    "learnerRef": "SYNTH-A",
    "courseRef": "SYNTH-C07",
    "attemptNumber": 1,
    "score": 65,
    "finalized": true,
    "submittedAt": "2026-11-10T08:00:00Z"
  },
  {
    "learnerRef": "SYNTH-A",
    "courseRef": "SYNTH-C07",
    "attemptNumber": 2,
    "score": 88,
    "finalized": false,
    "submittedAt": "2026-11-12T08:00:00Z"
  }
]
```

Toàn bộ ID và sự kiện là synthetic; test vẫn cần kiểm tra business rules. Nếu cần stress/load testing, sinh đủ records hợp lệ với distribution được thiết kế, không copy raw PII.

### 26.5. Lộ trình migration

1. Ngừng public/không cho kết nối staging bị mở.
2. Xác định mọi snapshots, exports và logs của clone đã tạo.
3. Đánh giá nguy cơ và xử lý theo incident nếu có dữ liệu thật lộ.
4. Thay production-derived fixtures bằng synthetic generator.
5. Cập nhật test cases và data versioning.
6. Áp access controls, TTL và environment guardrails.
7. Kiểm tra public preview endpoints không trả private dataset.
8. Hạn quyền có thể clone raw production vào test.
9. Theo dõi changes/drift và purge theo lifecycle.

### 26.6. Bài học

**Không nên xây quy trình test bằng cách dựa vào một bước bỏ tên trước khi copy production snapshot**. Nếu mục tiêu kiểm tra logic nghiệp vụ, synthetic data chủ động và môi trường tách biệt thường dễ kiểm soát hơn; nếu mục tiêu thực sự cần phân tích phân phối từ production, phải có review quyền/data minimization/privacy và mục đích rõ.

## 27. Incident response: nghi dữ liệu “vô danh” bị tái nhận diện

### 27.1. Dấu hiệu

- Một đối tác có thể nối released dataset với public certificate list.
- Công bố số liệu nhóm nhỏ bị suy ra qua phép trừ nhiều bảng.
- A file labeled anonymous chứa stable email hashes hoặc learner IDs.
- RAG chatbot public trả transcript/điểm từ chunk nguồn private.
- Model outputs lặp lại một record nhạy cảm hiếm.
- Quasi-identifiers chi tiết hơn khi job nâng phiên bản.
- Public API cho phép filter khiến một người có thể được cô lập.
- Data candidate được public trước approval.

### 27.2. Quy trình xử lý

```mermaid
flowchart TD
    A["Detect suspected re-identification risk"]
    B["Identify released artifact/version/audience"]
    C["Contain access and stop unsafe new releases"]
    D["Preserve minimal protected evidence"]
    E["Map source, linked releases and auxiliary information"]
    F["Assess identifiability, disclosure and observed access"]
    G["Remediate datasets, queries, tokens, caches, model outputs"]
    H["Verify fixes on tested routes + utility"]
    I["Review response obligations + external copies"]
    J["Root cause, transform policy and regression tests"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

Khi có đường lộ nghiêm trọng đang hoạt động, containment có thể song song việc bảo vệ bằng chứng. Không trì hoãn chặn công bố mới chỉ để chờ đánh giá lý thuyết hoàn chỉnh.

### 27.3. Những hành động khắc phục có thể cần

- Thu hồi public link/ACL, đóng endpoint/filter chưa được duyệt.
- Gỡ file khỏi portal/CDN và làm sạch cache/index theo provider.
- Dừng xuất thêm datasets với cùng quasi-identifiers.
- Giảm dimensions, gộp nhóm hoặc thiết kế release mới.
- Rotate/revoke tokens nếu stable pseudonym/mapping secret bị lộ khi thích hợp.
- Xử lý log, notebook, test clone và model artifacts.
- Đánh giá những bên đã tải/file copies theo quyền/thỏa thuận.
- Cập nhật threat model dựa trên auxiliary data mới.

Không thể bảo đảm xóa mọi bản copy đã tải hoặc kiến thức người nhận có được. Cần ghi giới hạn và xử lý nghĩa vụ với bên nhận nếu áp dụng.

### 27.4. Phân biệt exposure và confirmed re-identification

| Mức | Kết luận thận trọng |
| --- | --- |
| Stable pseudonym trong release | Có khả năng liên kết, cần assessment |
| Một QI combination độc nhất | Có nguy cơ singling out, chưa tự xác nhận danh tính |
| Có nguồn public cùng khóa/ngày | Khả năng linkage tăng |
| Controlled test xác định đúng subject | Có evidence tái nhận diện trong phạm vi test |
| Người nhận báo đã xác định người | Cần kiểm tra độ tin cậy và phạm vi |
| Không có log truy cập | Không chứng minh chưa có download/re-identification |

Không mô tả mọi khả năng là “confirmed breach”; cũng không bỏ qua rủi ro cao chỉ vì chưa quan sát hành động thật.

### 27.5. Không gửi raw data vào ticket để chứng minh rủi ro

Một vulnerability report có thể dùng:

```json
{
  "incidentRef": "PRIV-TEST-2026-041",
  "releaseRef": "public-learning-outcomes-v3",
  "riskType": "CROSS_RELEASE_LINKAGE",
  "affectedCategory": "ASSESSMENT_RESULT",
  "sourceClassification": "CONFIDENTIAL",
  "finding": "RARE_COHORT_POTENTIAL_DISCLOSURE",
  "evidenceRef": "restricted-review-evidence-041",
  "remediationState": "IN_PROGRESS"
}
```

Nếu thật sự cần raw evidence, lưu trong khu vực có quyền/retention riêng. Không chuyển toàn bảng học viên sang mail/chat rộng để chứng minh lộ.

### 27.6. Đánh giá pháp lý và nghĩa vụ

Các định nghĩa về dữ liệu cá nhân, vô danh hóa và xử lý sự cố có thể khác theo pháp luật, ngành và hợp đồng. Người phụ trách privacy/legal cần xác định nghĩa vụ tương ứng với jurisdiction, vai trò controller/processor và thực tế data flow; bài này không thay tư vấn pháp lý.

### 27.7. Post-incident

Một sự cố nên tạo thay đổi:

1. Sửa nguồn/query/pipeline.
2. Bổ sung tests cho nhóm hiếm, differencing và prior releases.
3. Điều chỉnh policy/approval/budget.
4. Review IAM và quyền publish.
5. Cập nhật data inventory/lineage.
6. Sửa logs/temporary copies và retention.
7. Cập nhật tài liệu limitations và reviewer evidence.

## 28. Ma trận kiểm thử Anonymize data

### 28.1. Kiểm thử dữ liệu và nhận diện

| Test | Bối cảnh | Kỳ vọng |
| --- | --- | --- |
| Xóa direct email | QI vẫn tồn tại | Không tự pass anonymous |
| Hash learner ID | Stable hash qua hai kỳ | Linkability được phát hiện/review |
| Salted hash | Input domain nhỏ | Không tự coi anonymous |
| HMAC token | Key và data cùng môi trường | Kiểm soát mapping/key; label pseudonymous |
| Token vault | Consumer không có vault | Không khẳng định anonymous nếu QI liên kết được |
| Microdata unique QI | Một tổ hợp chỉ một người | Flag risk/transform |
| Multi-row per person | K kiểm tra bằng COUNT(*) | Test distinct people contribution |
| Group đủ k | Sensitive outcome đồng nhất | L-diversity/attribute disclosure review |
| Rare subgroup count=1 | Public aggregation | Suppress/combine/review |
| Complementary count | Tổng và một cell bị che | Không suy ra hidden cell |
| Cross-release differencing | Hai quý chồng lấn | Detect possible inference |
| Public auxiliary dataset | Có course+date từ nguồn khác | Linkage review |
| Free-text notes | Có tên/ID trong câu | Không auto-release chỉ vì schema sạch |
| PDF redact | Text layer còn copy được | Fail redaction verification |
| XLSX hidden sheet | Chứa email/ID | Fail output-content test |
| Image metadata | Có GPS/author | Review strip/metadata controls |
| Encrypted ZIP | Parser không đọc được | UNINSPECTABLE, không mark safe |
| Unknown classification | Candidate mang nhãn rỗng | Remains private |
| Version changed | Thêm trường mới sau approval | Re-assessment required |

### 28.2. Kiểm thử DP và synthetic data

| Test | Mục tiêu | Kết quả kỳ vọng |
| --- | --- | --- |
| DP count contribution=1 | Sensitivity giả định hợp lệ | Có proof/test contribution bound |
| Một người đóng góp nhiều event | Sensitivity bị đánh giá thấp | Fail policy/adjust bound |
| ε không hợp lệ | epsilon ≤ 0 hoặc thiếu approval | Deny execution |
| Budget exhausted | Quá nhiều queries/releases | Không trả noise mới ngoài budget |
| Repeat same query | Noise averaging/release reuse | Cơ chế accounting/caching đúng |
| Cross-system composition | Hai dashboard cùng nguồn | Có ledger/coordination hoặc risk assessment |
| Fixed seed public | Noise suy ra từ release/seed | Không làm lộ randomness/true counts trái thiết kế |
| Synthetic near duplicate | Copy record thật | Flag memorization risk |
| Synthetic membership inference | Có nguy cơ dự đoán inclusion | Review/deny tùy criteria |
| Synthetic with no real source | Rule-based fixtures | Verify provenance, business consistency |
| ML model generation | Output lặp rare training example | Privacy regression fail |

### 28.3. Kiểm thử pipeline/authorization

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Public endpoint | Candidate chưa approval | Deny |
| Version mismatch | Approval v1, file v2 | Deny/review |
| Unauthorized actor | Tự gửi `approved=true` | Server không tin |
| Authorized release | Đúng audience/content/version | Publish đúng schema |
| Other tenant | User đổi tenantRef | Không query source tenant khác |
| Raw source access | Analyst không có role | Deny |
| Mapping vault access | Report user yêu cầu | Deny/audit |
| CI pipeline | Artifact có source dump | Không public build |
| Logs | Source error row chứa PII | Không ghi raw fields |
| Backup restore | Old mapping reappears | Reconcile retention/access |
| Search/RAG index | Old private chunks | Không retrieve public |
| Public API filters | Query nhỏ cô lập một người | Reject/aggregate/DP theo policy |
| Partner share | Named recipient và purpose | Scope/expiry được áp dụng |
| Release evidence | Review logs có raw PII | Fail audit minimization |
| Legal hold | Source cần bảo toàn | Không xóa trái authority |
| Delete temporary rows | Sau job success/failure | Cleanup verified theo policy |

### 28.4. Negative test và positive test cần đi cùng

**Negative:** không phát hành file có email/hash linkable; không cho anonymous query từng học viên; không thể dùng approval cũ public version mới; parser uninspectable không được đánh dấu clean.

**Positive:** đối tác có quyền vẫn xem được aggregate đã duyệt; job analytics nội bộ theo purpose vẫn hoạt động trong zone hạn chế; test suite dùng synthetic records vẫn bao phủ business cases; privacy controls không làm sai báo cáo beyond accepted utility.

### 28.5. Test với dữ liệu thật có giới hạn

Một privacy assessment thực có thể cần dùng source restricted để đo uniqueness/utility, nhưng phải thực hiện với permission và safeguards tương xứng, tránh xuất raw data cho reviewer ngoài scope. Các hoạt động re-identification cần chỉ định phạm vi, legal/ethical authorization, logging và storage bảo vệ; không thử trên dữ liệu người thật ngoài quyền.

### 28.6. Không đánh đồng test kỹ thuật với kết luận pháp lý

Đạt một threshold như “mọi nhóm có ít nhất k người” là kết quả kỹ thuật về một mô hình. Tuyên bố dataset không còn là personal data theo một chế độ pháp luật có thể cần đánh giá bổ sung về khả năng nhận diện, nguồn liên kết, ngữ cảnh và tiêu chí pháp lý.

### 28.7. Review an toàn của các truy vấn đánh giá

Khi đo uniqueness, tránh in hàng hiếm nguyên văn ra dashboard công khai. Có thể ghi số lượng nhóm rủi ro, các cột liên quan và evidence ref; chi tiết raw của trường hợp bị flag để trong protected workspace.

## 29. Governance, review cadence và release accountability

### 29.1. Không trao một quyền “anonymize và publish mọi thứ”

Người vận hành ETL có thể biết cách transform, nhưng quyết định **dữ liệu nào được công khai**, **ai được nhận**, **nội dung có khả năng tái nhận diện không** và **rủi ro nào chấp nhận được** cần authority khác. Một mô hình phân trách nhiệm:

| Vai trò | Quyết định/công việc | Kiểm soát |
| --- | --- | --- |
| Business/data owner | Purpose và dữ liệu cần thiết | Không tự vượt privacy policy |
| Data steward | Classification và lineage | Nhãn có provenance |
| Engineer | Transform/query/test pipeline | Không tự publish candidate |
| Privacy/security reviewer | Identifiability/attacker model, rủi ro, policy | Quyền raw theo case |
| Domain/statistics reviewer | Utility/sai lệch/định nghĩa | Không tiếp cận PII quá nhu cầu |
| Publisher/platform | Deploy đúng version/ACL/destination | Không tự duyệt nội dung |
| Recipient/data user | Dùng đúng mục đích và thỏa thuận | Không liên kết/tái nhận diện trái điều kiện |
| Auditor | Xem evidence, versions, decisions | Không mặc định xem mapping/raw |

### 29.2. Release manifest

```yaml
anonymization_release_manifest:
  release_ref: course-completion-outcomes-2026-q4
  candidate_ref: candidate-cohort-summary-v3
  content_version_ref: sha256-content-digest-ref
  transformation_ref: quarter-aggregation-v2
  source_data_snapshot_ref: governed-source-snapshot-2026q4
  intended_audience: named-approved-research-partner
  publication_purpose_ref: program-outcome-evaluation
  output_schema_ref: approved-cohort-summary-schema-v2
  privacy_assessment_ref: ANON-ASSESS-2026-017
  utility_review_ref: QUALITY-REV-2026-019
  decision_ref: APPROVAL-PENDING
  source_data_classification: CONFIDENTIAL
  derived_data_classification: PENDING_REVIEW
  permitted_distribution:
    - identity_bound_portal
  public_website_release: false
  lineage_required: true
  audit_raw_rows: false
```

Manifest mô tả metadata dự kiến; **`sha256-content-digest-ref` là placeholder**, không phải digest thực. Nội dung và approval phải được xác minh ở hệ thống đáng tin, không lấy từ request body tự khai.

### 29.3. Change review triggers

- Thêm cột, nhóm phân loại, dimensions hoặc filter.
- Đổi business definition của completion/score/denominator.
- Đổi output granularity (quarter → day).
- Xuất thêm microdata thay vì aggregate.
- Đổi recipient từ named partner sang anonymous public.
- Đổi SQL query/DP mechanism/epsilon/budget.
- Release lặp lại tạo nguy cơ differencing.
- Có nguồn auxiliary mới làm linkage dễ hơn.
- Hệ thống đưa dữ liệu vào model/training hoặc RAG.
- Thay retention, storage, secrets/mapping vault.
- Migrate dataset sang provider/vùng dữ liệu mới.
- Phát hiện ảnh hưởng nhóm hiếm hoặc utility bias chưa dự đoán.

Một thay đổi source schema có thể không đổi output schema nhưng vẫn làm privacy risk khác (ví dụ thêm một cohort quá nhỏ). Review dựa trên impact, không chỉ diff YAML.

### 29.4. State machine của release

```text
REGISTERED
  -> TRANSFORMING_RESTRICTED
  -> PRIVATE_CANDIDATE
  -> PRIVACY_REVIEW
  -> UTILITY_REVIEW
  -> APPROVED_FOR_SPECIFIED_AUDIENCE
  -> PUBLISHING
  -> VERIFIED_RELEASED
  -> MONITORING / REVIEW_DUE / RETIRED

PRIVACY_REVIEW or UTILITY_REVIEW
  -> TRANSFORM_REWORK_REQUIRED
  -> PRIVATE_CANDIDATE
```

Một candidate không được đi thẳng từ `TRANSFORMING` sang `PUBLIC` chỉ vì job thành công. `VERIFIED_RELEASED` phải phản ánh đúng file/version/destination/audience.

### 29.5. Access controls sau quyết định

Ngay cả data product được đánh giá có mức rủi ro thấp, **public vs named sharing** còn phụ thuộc business purpose, hợp đồng và nghĩa vụ khác. Một report có thể an toàn ở góc độ re-identification nhưng vẫn là tài liệu nội bộ về hiệu quả kinh doanh; anonymization không tự quyết định được quyền public.

### 29.6. Cách ghi nhận residual risk

Một quyết định có trách nhiệm nên ghi:

- Threat model đã xét.
- Những giả định về nguồn data bên ngoài.
- Các trường hoặc subgroup đặc biệt đã suppress.
- Các phép test đã chạy và giới hạn coverage.
- Utility loss chấp nhận.
- Những lần phát hành trước đã so sánh.
- Rủi ro còn lại và reviewer/authority chấp thuận.
- Trigger re-assessment.

Không viết một câu `risk=zero` nếu không có cơ sở.

## 30. Metrics, kiểm soát vận hành và drift

### 30.1. KPI và mức diễn giải

| Chỉ số | Điều muốn đo | Giới hạn |
| --- | --- | --- |
| `raw_data_fields_used` | Dữ liệu đầu vào pipeline thực cần | Số field ít không tự đồng nghĩa rủi ro thấp |
| `unreviewed_release_candidates` | Backlog candidate chưa đánh giá | Candidate không phải released data |
| `small_equivalence_class_count` | Nhóm QI nhỏ trong candidate | Phụ thuộc QI definitions và grain |
| `unique_record_fraction` | Tỷ lệ tổ hợp QI hiếm | Không là trực tiếp xác suất nhận diện |
| `cross_release_risk_findings` | Suy luận qua các công bố | Cần inventory version đầy đủ |
| `attribute_disclosure_findings` | Homogeneous sensitive outcomes | Tập kiểm thử và source context cần rõ |
| `uninspectable_content_count` | PDF/ảnh/archives chưa quét | Không được tính là safe |
| `dp_budget_remaining` | Khả năng cấp thêm query/release | Phụ thuộc unit/ledger/accountant |
| `synthetic_near_duplicate_findings` | Memorization/record match | Không đủ để loại mọi membership risk |
| `output_contract_violations` | Field/schema ngoài approval | Không thấy dữ liệu trong free text nếu chỉ schema |
| `release_version_mismatches` | Artifact thay sau privacy review | Phải kiểm tra content hash/trust |
| `anonymous_export_attempts` | Cố mở dữ liệu không approved | Không đồng nghĩa external transfer |
| `raw_temp_retention_overdue` | Copies quá kỳ hạn | Phụ thuộc inventory đầy đủ |
| `mapping_vault_access_anomalies` | Bất thường quyền re-identification | Không tự chứng minh misuse |
| `privacy_review_overdue` | Review đến hạn | Không tự gia hạn trạng thái |
| `reassessment_after_new_auxiliary_data` | Cập nhật risk assumptions | Không có mẫu số dễ định nghĩa |
| `approved_release_utility_error` | Độ sai số output | Không thay disclosure risk |
| `coverage_unknown_sources` | Kho dữ liệu/backup chưa scan | Không được quy thành no finding |

### 30.2. Đánh giá chất lượng detector và privacy tests

Nếu classifier nhận diện PII trong văn bản, có thể dùng precision/recall theo tập kiểm thử có nhãn. Nhưng **precision/recall của detector** không phải xác suất một record có thể bị tái nhận diện; hai chỉ số giải quyết vấn đề khác nhau.

Đối với uniqueness/linkage assessment, định nghĩa:

- Attacker knowledge/auxiliary sources.
- Candidate dataset version.
- Điều kiện match.
- False matches và uncertainty.
- Phạm vi test được phép.

Không đưa kết quả có row-level matching thật vào dashboard KPI rộng.

### 30.3. Theo dõi drift

```mermaid
flowchart LR
    SOURCE[("Source data/schema changes")]
    TRANS["Transform and policy version"]
    OUTPUT[("Candidate/released assets")]
    REVIEW["Privacy + utility checks"]
    DIFF["Compare with approved release manifest"]
    CASE["Owner review or stop new release"]
    AUD[("Safe evidence")]
    SOURCE --> TRANS --> OUTPUT --> DIFF
    REVIEW --> DIFF --> CASE
    DIFF --> AUD
```

Khi một privacy check không chạy vì detector outage, không được âm thầm coi `PASS`. Giữ state `UNKNOWN/REVIEW_REQUIRED` theo risk policy và ghi coverage.

### 30.4. Không dùng một con số “anonymization score”

Một điểm tổng hợp 0–100 dễ tạo hiểu lầm rằng trên 90 là an toàn. Nếu xây scoring nội bộ, cần giải thích các thành phần, threshold, blind spots, trọng số và không dùng score thay cho quyết định có thẩm quyền. Rủi ro có thể phụ thuộc sự kiện hiếm hoặc nguồn auxiliary không nằm trong score.

### 30.5. Đối soát releases theo kỳ

Một dashboard được công bố hàng tháng cần biết:

- Lần nào phát hành?
- Dataset/transform/version nào?
- Có dùng lại cùng cohort và dimensions không?
- Đã tính disclosure/differencing với các kỳ chưa?
- Nếu DP: budget theo unit/accountant đã tiêu thụ?
- Có public copy/index/partner đã tải?

Không chỉ kiểm tra file tháng hiện tại rồi bỏ dữ liệu đã phát hành.

### 30.6. Nhắc lại: observed “không có sự cố” không phải chứng minh anonymous

Nếu chưa thấy report tái nhận diện hoặc log download, vẫn có khả năng disclosure; đánh giá dựa trên design, threat model, tests và monitoring, không chờ incident mới quyết định risk.

## 31. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vấn đề | Cách tiếp cận |
| --- | --- | --- |
| “Bỏ tên/email là anonymous.” | Quasi-identifiers và metadata có thể liên kết | Threat model + linkage test |
| “SHA-256 email làm dữ liệu vô danh.” | Dictionary attacks, stable linkability | Coi là pseudonymization nếu còn nhận diện được |
| “Dùng HMAC có secret nên chắc chắn anonymous.” | Key holder và QI vẫn có thể link | Bảo vệ key, review full dataset |
| “Xóa token vault là đủ.” | Copies và auxiliary data còn | Review residual identifiability/retention |
| “Masking = anonymization.” | Backend/source vẫn chứa PII | Phân biệt view và release data product |
| “Encryption = anonymization.” | Bên giải mã vẫn đọc được | Kết hợp access controls và đúng technique |
| “Dữ liệu không có tên chắc chắn không nhạy cảm.” | Sensitive outcomes/membership vẫn có | Attribute disclosure review |
| “K=5 nghĩa là không bao giờ xác định ai.” | QI thiếu, homogeneity, background data | Model limitation và independent tests |
| “Group có 5 rows là 5 người.” | Một người có nhiều events | Đếm distinct person và bound contribution |
| “l-diversity bảo vệ mọi inference.” | Semantic/skewness khác nhau | Attribute/distribution review |
| “t-closeness có ngưỡng chuẩn chung.” | Metric/distribution/threshold tùy design | Document assumptions |
| “Chỉ cần thêm Laplace noise.” | Sensitivity, budget và composition có thể sai | Dùng library/accounting được thẩm định |
| “DP ε=1 là an toàn tuyệt đối.” | Tham số phụ thuộc setup/threat model | Review unit, δ, budget, output, utility |
| “DP output thì source không cần bảo vệ.” | Raw/temp/logs còn | Least privilege/retention |
| “Lặp truy vấn DP vô hạn vẫn giữ cùng privacy.” | Composition/repeated averaging | Budget/ledger/query design |
| “Synthetic từ model luôn không phải PII.” | Memorization và membership inference | Privacy tests/provenance |
| “Thay tên thật bằng tên giả là synthetic.” | Attributes/timeline vẫn là người thật | Generate rule-based fixtures |
| “Bảng count không thể tiết lộ cá nhân.” | Small groups/differencing | Suppression/DP/release review |
| “Che một cell là đủ.” | Total cho phép tính ngược | Complementary suppression |
| “Noindex là giữ bí mật.” | URL vẫn truy cập được | Access control và approved release |
| “CORS chặn truy vấn trái phép.” | Non-browser clients và server bugs | Server authz/query restrictions |
| “Có approval một lần cho mọi version.” | Version mới có thể thêm QI | Content/version binding |
| “Không có duplicate exact là an toàn.” | Near duplicates và auxiliary linkage | Multiple privacy tests |
| “Preview có thể public vì không phải source.” | Derived content vẫn có thể lộ | ACL/label propagation |
| “Embedding tự động vô danh.” | Linkage/inference/model leakage | Review vector data và RAG outputs |
| “Dữ liệu staging luôn an toàn để public.” | Clone production và logs thật | Synthetic fixtures + environment guardrails |
| “Xóa output khỏi portal là xóa mọi bản.” | External copies, cache, backup còn | Ghi scope và disposition |
| “Privacy review chỉ cần data engineer.” | Purpose/utility/legal/risks khác chuyên môn | Owner/reviewer/SoD |
| “Không có PII detector match tức là anonymous.” | Unsupported file và false negatives | Coverage state + threat model |
| “Bản report cũ không ảnh hưởng bản mới.” | Cross-release inference | Release inventory/composition |
| “Khi làm anonymous không cần retention.” | Source/temp/mapping/copies còn | Lifecycle cho từng asset |
| “Không ai báo bị tái nhận diện nghĩa là không có rủi ro.” | Thiếu evidence không chứng minh không thể | Controlled tests và monitoring |

## 32. Câu hỏi thường gặp

**Q1. Anonymize data có nghĩa là chỉ bỏ tên và email?**

Không. Một bộ dữ liệu còn năm sinh, mã khu vực, ngày hoàn thành, khóa học hiếm hoặc stable IDs có thể nhận diện khi ghép. Cần xét toàn bộ data, audience và nguồn thông tin bổ trợ.

**Q2. Pseudonymization và anonymization khác nhau thế nào?**

Pseudonymization thay định danh bằng token/alias nhưng còn khả năng liên kết hoặc khôi phục trong một số điều kiện. Anonymization cần đánh giá rằng cá nhân không còn có thể được nhận diện hợp lý theo ngữ cảnh liên quan, không chỉ thay khóa.

**Q3. Băm email bằng SHA-256 có đủ?**

Không. Email có thể dò từ từ điển, hash ổn định còn hỗ trợ liên kết. Salt/HMAC có thể cải thiện bảo vệ pseudonymization nhưng không tự vô danh hóa toàn bảng.

**Q4. Nếu đã mã hóa toàn bộ DB thì sao còn cần anonymization?**

Mã hóa bảo vệ dữ liệu khỏi bên không có khóa, còn DB có thể giải mã trong xử lý. Nếu mục tiêu phát hành dữ liệu cho người khác, cần xem recipient, purpose, minimization và rủi ro tái nhận diện.

**Q5. Thế nào là quasi-identifier?**

Một thuộc tính có thể không định danh riêng nhưng có thể nhận diện khi kết hợp, ví dụ năm sinh, khu vực, khóa, ngày học, timeline hoặc metadata hiếm.

**Q6. k-anonymity bảo đảm điều gì?**

Theo tập QI và định nghĩa records, mỗi tổ hợp QI trong output có ít nhất `k` instances. Nó không tự bảo vệ homogeneity, membership, background knowledge hoặc phát hành lặp lại.

**Q7. Có ngưỡng k cụ thể áp dụng cho mọi hệ thống không?**

Không có con số universal đủ để khẳng định anonymous. Chọn theo sensitivity, threat model, audience, tính duy nhất và utility; cần review.

**Q8. Tại sao l-diversity hoặc t-closeness vẫn chưa phải giải pháp toàn diện?**

Chúng xem các đặc tính bổ sung của sensitive attribute/distributions theo mô hình cụ thể, nhưng có giới hạn do semantic similarity, skewness, linkability và scope.

**Q9. Differential privacy có cần tổ chức kiểm soát số lần truy vấn?**

Có. Để giữ guarantee trên nhiều releases cần privacy budget/composition accounting và query design. Lặp nhiều output cùng dữ liệu có thể làm mất tính bảo vệ kỳ vọng nếu bỏ accounting.

**Q10. Thêm noise ngẫu nhiên vào số đếm có phải DP?**

Không tự động. Cần định nghĩa neighboring datasets, sensitivity, mechanism, privacy parameters, bounded contribution và composition, và triển khai đúng.

**Q11. Một DP result có còn là dữ liệu cá nhân hay không?**

Đánh giá phụ thuộc output, cơ chế, context và pháp luật áp dụng. DP cho một formal guarantee theo định nghĩa cụ thể, không tự thay mọi kết luận pháp lý hoặc privacy assessment của toàn pipeline.

**Q12. Khi nào dùng synthetic data?**

Đặc biệt hữu ích cho test khi có thể tạo business scenarios từ quy tắc giả. Generative synthetic học từ dữ liệu thật cần thêm privacy/memorization tests và governance của training data.

**Q13. Có nên dùng production snapshot để test rồi bỏ email?**

Không mặc định. Còn quasi-identifiers, logs, backups và permission của staging. Ưu tiên synthetic fixtures; nếu thật sự cần dùng dữ liệu thật, phải có purpose, controls và assessment.

**Q14. Chỉ công bố count có thể lộ thông tin không?**

Có thể. Nhóm nhỏ, complementary totals và so sánh nhiều kỳ có thể tiết lộ membership/outcomes; cần disclosure controls.

**Q15. Xóa trường learnerRef trước release đã đủ chưa?**

Chưa chắc. Còn QIs, free text, metadata và auxiliary datasets; kiểm tra output content và khả năng liên kết.

**Q16. Vì sao phải xét các đợt công bố trước?**

Hai bảng riêng nhìn an toàn có thể cho phép tính hiệu, nối qua period/cohort và suy ra thông tin một cá nhân. Release review cần xem history và audience.

**Q17. Một đối tác có hợp đồng cấm re-identify thì dữ liệu tự thành anonymous?**

Không. Hợp đồng là một kiểm soát hành vi/recipient, có thể hỗ trợ controlled disclosure, không tự thay thuộc tính linkability/identifiability của dữ liệu.

**Q18. Làm sao biết dữ liệu đã đủ an toàn cho public?**

Không chỉ một phép thử. Phải xác định purpose/audience/threat model, review QI/auxiliary data, kiểm soát output, đánh giá utility, quyết định có thẩm quyền và giới hạn còn lại.

**Q19. Nếu dùng generalization nhiều quá làm mất ý nghĩa thống kê thì sao?**

Có thể chọn controlled access thay public release, điều chỉnh mục đích/độ hạt hoặc dùng các kỹ thuật phù hợp như DP với utility trade-offs đã được review. Không sửa số liệu tùy tiện.

**Q20. Anonymization có xóa hết dữ liệu gốc không?**

Không nhất thiết. Pipeline tạo output mới; source có lifecycle riêng. Nếu data source hết purpose hoặc có nghĩa vụ xóa, xử lý retention/deletion độc lập.

**Q21. Xóa mapping table là đủ để không ai tái nhận diện?**

Không chắc. Cần xét backups/mapping copies, stable pseudonyms, quasi-identifiers và nguồn phụ trợ; đánh giá rủi ro tồn dư.

**Q22. Dữ liệu sau anonymization có cần classification không?**

Có. Cần lưu đánh giá, scope, audience và provenance; một output có thể chỉ phù hợp named partner nhưng không phù hợp public, hoặc còn nhạy cảm vì mục đích kinh doanh.

**Q23. Có thể dùng LLM để xóa PII trong toàn bộ dữ liệu không?**

Có thể hỗ trợ detection/redaction trong một số workflow, nhưng có false negatives, copy risk và external processing risks. Cần kiểm tra chính xác/coverage và đánh giá luồng dữ liệu gửi tới model.

**Q24. Có thể public embeddings vì chúng không chứa text gốc?**

Không mặc định. Embeddings có thể liên kết với nguồn hoặc chứa thông tin suy ra; index/retriever cũng có thể tiết lộ qua chunks/metadata. Cần đánh giá theo use case.

**Q25. Khi nào phải review lại một dataset đã duyệt?**

Khi nguồn/schema/transform/audience/query granularity/threat model/auxiliary data, privacy parameters, legal obligations hoặc nơi lưu/bản sao thay đổi.

**Q26. Có thể log các record bị phát hiện uniqueness để QA không?**

Chỉ trong protected workspace với quyền/purpose phù hợp. Logs chung nên ghi tổng số finding, QI fields và evidence reference, không ghi row nhạy cảm.

**Q27. Làm sao tránh một job tự đổi classification thành PUBLIC?**

Dùng trusted catalog, owner/reviewer, policy gate, content/version binding, access control và negative tests. Không lấy `isAnonymous` tự báo từ code làm proof.

**Q28. Nếu đã lỡ public một dataset giả vô danh thì làm gì?**

Containment, xác định artifact/route/copies, đánh giá rủi ro tái nhận diện và bằng chứng truy cập, xử lý recipient/caches/model outputs theo quyền, sửa pipeline và cập nhật reviewer tests.

## 33. Bài tập vận dụng

Một nền tảng học tập có các dữ liệu `learner_profiles`, `assessment_results`, `course_completion_events`, `verification_documents`, `support_tickets`, `security_audit` và `backup_snapshots`. Hệ thống Spring Boot đọc PostgreSQL, chạy ETL qua data warehouse, tạo dashboard thống kê và cung cấp môi trường staging/QA. Một đối tác nghiên cứu muốn nhận số liệu hoàn thành; đội sản phẩm muốn dùng dữ liệu “giả” để kiểm thử và phát triển chatbot công khai.

### 33.1. Câu hỏi khái niệm

1. Phân biệt anonymization, pseudonymization, masking, redaction, tokenization và encryption.
2. Giải thích vì sao dữ liệu sau khi bỏ tên/email vẫn có thể tái nhận diện.
3. Lập bảng direct identifiers, quasi-identifiers, sensitive attributes cho learner results.
4. Nêu năm nguồn auxiliary information có thể liên kết với báo cáo.
5. Giải thích identity disclosure khác attribute disclosure và membership disclosure.
6. So sánh phát hành dữ liệu công khai với chia sẻ cho đối tác có danh tính/contract.
7. Phân biệt data minimization ở nguồn với anonymization trước khi chia sẻ.
8. Nêu vì sao retention và deletion không thể thay anonymization.
9. Giải thích vì sao một token ngẫu nhiên ổn định vẫn có thể linkable.
10. Chỉ ra trường hợp pseudonymization hợp lý hơn anonymous public release.

### 33.2. Bài tập kỹ thuật

11. Thiết kế query SQL tính số học viên hoàn thành theo khóa/kỳ mà không xuất email.
12. Đánh giá query khi mỗi học viên có nhiều attempts, tránh đếm sai.
13. Thiết kế generalization cho ngày hoàn thành, tuổi, khu vực và course IDs.
14. Tạo một bảng QI equivalence classes và tìm các nhóm nhỏ theo ngưỡng do policy đặt.
15. Giải thích vì sao `COUNT(*)` có thể cho sai k khi một người có nhiều records.
16. Thiết kế kiểm tra attribute homogeneity trong một nhóm QI.
17. So sánh k-anonymity, l-diversity và t-closeness ở ví dụ điểm.
18. Thiết kế complementary suppression khi tổng cho phép suy ra cell bị che.
19. Xác định một cặp thống kê công bố qua hai kỳ có thể tạo differencing risk.
20. Đề xuất khi nào chỉ gộp nhóm có thể đủ và khi nào cần cơ chế khác.
21. Giải thích unit of privacy, sensitivity và contribution bounding của một DP count.
22. Tính privacy-budget planning ở mức khái niệm khi release nhiều DP queries.
23. Giải thích vì sao lặp noise độc lập vô hạn có thể làm lộ thống kê gốc.
24. Thiết kế một synthetic fixture cho nhiều attempts/multi-tenant mà không lấy production rows.
25. Đề xuất test phát hiện near-duplicate giữa generative synthetic và nguồn thật.
26. Thiết kế whitelist schema và kiểm tra hidden Excel sheet/PDF metadata.
27. Nêu cách bảo vệ token vault và audit các hoạt động re-identification.
28. Giải thích vì sao email hash bằng SHA-256 không tự anonymous.
29. So sánh salted hash, HMAC và random mapping token theo linkability.
30. Nêu lý do không được công khai `ANON_CANDIDATE` trước review.

### 33.3. Bài tập kiến trúc và governance

31. Vẽ raw zone → transform zone → candidate output → privacy review → release.
32. Lập data contract cho báo cáo `completion_count` chỉ có field cần thiết.
33. Xây policy YAML có dataset version, purpose, audience và risk assessment ref.
34. Thiết kế Spring Boot release gate từ trusted catalog thay vì client `approved=true`.
35. Xử lý race khi source/schema/output thay đổi sau privacy review.
36. Thiết kế phân quyền engineer, data owner, reviewer và publisher theo SoD.
37. Xác định cách quản trị raw CSV temp, ETL retry, DLQ, CI logs và notebook cache.
38. Lập retention policy riêng cho source, mapping vault, candidate, release và backup.
39. Xử lý restore snapshot có thể tái tạo data/mapping đã xóa.
40. Thiết kế authenticated analytics API nếu cần microdata cho nghiên cứu có kiểm soát.
41. Xác định ACL propagation cho search index/embeddings từ hồ sơ private.
42. Thiết kế test public RAG chatbot không trả private learner data.
43. Lập change-review triggers khi thêm filter hoặc dimension mới vào dashboard.
44. Tạo audit event privacy-safe không ghi raw PII.
45. Thiết kế metric theo dõi small groups, coverage và candidate release chưa review.

### 33.4. Bài tập incident

46. Một public CSV có `sha256(email)` và course timeline: nêu rủi ro và cách containment.
47. Một thống kê group count=1 bị công bố: đánh giá attribute/membership disclosure.
48. Hai báo cáo Q3 và Q4 khác nhau một học viên: thiết kế cross-release assessment.
49. Một file PDF che tên bằng hình đen nhưng copy text còn tên: đề xuất test và sửa.
50. Một snapshot production được coi là synthetic trong staging: lập remediation plan.
51. Một model sinh văn bản giống hệt support note thật: lập privacy incident response.
52. Một đối tác tải dữ liệu rồi phát tán: phân biệt quyền thu hồi tương lai và bản sao offline.
53. Một reviewer muốn đưa raw outliers vào ticket để minh họa: thiết kế evidence an toàn.
54. Một collector không quét được archive mã hóa: nêu trạng thái và policy outcome.
55. Một release đã duyệt bản v1 nhưng v2 thêm `postal_area`: nêu quy trình revalidation.

### 33.5. Đáp án định hướng

Một lời giải tốt có các yếu tố:

- **Rõ purpose và audience**, không tự chọn public vì file mang tên anonymous.
- Xác định **direct/quasi/sensitive identifiers và external auxiliary sources**.
- Dùng **minimum necessary fields** hoặc tạo aggregate ngay từ query.
- Hiểu anonymity là **đánh giá trên kết quả và ngữ cảnh**, không phải một hàm xóa ID.
- Nêu đúng giới hạn của k-anonymity, l-diversity/t-closeness và DP.
- Có **contribution bound, privacy budget và release composition** nếu dùng DP.
- Tạo synthetic data với provenance và privacy tests nếu có nguồn thật.
- Có data utility review: độ đúng, bias, group coverage và business semantics.
- Tách restricted source, candidate và approved release, có quyền/retention cho copies.
- SoD, version-bound approval, negative/positive tests và audit an toàn.
- Phân biệt potential re-identification với confirmed impact; nêu residual uncertainty.

### 33.6. Mini-lab dùng synthetic data

Trong môi trường test được cấp quyền:

1. Tạo bảng synthetic gồm một số học viên giả, nhóm khóa và ngày hoàn thành.
2. Thêm một số combination QI hiếm để mô phỏng uniqueness.
3. Tạo bản bỏ tên/email nhưng giữ QI; chứng minh vì sao chưa đủ.
4. Thử generalization/bins cho ngày, nhóm khóa, khu vực.
5. Đo group size và kiểm tra distinct people thay vì row count.
6. Tạo báo cáo aggregate; thử small-cell và complementary suppression.
7. Tạo hai release tổng hợp có overlap; tìm trường hợp differencing.
8. Viết policy gate chặn release candidate chưa có assessment.
9. Kiểm tra output contract và metadata trong CSV/Excel/PDF.
10. Ghi privacy/utility evidence bằng refs; dọn temp artifacts theo retention test.

Không dùng nguồn PII thật, không thực hiện re-identification ngoài phạm vi có quyền, và không phát tán test result chứa raw case details.

## 34. Checklist triển khai Anonymize data

### A. Mục đích, phân loại và nguồn

- [ ] Có mục đích xử lý rõ và xác định cần record-level hay chỉ aggregate.
- [ ] Có intended audience: nội bộ, named recipient hay anonymous public.
- [ ] Có data catalog/source classification và owner.
- [ ] Đã nhận diện direct identifiers, quasi-identifiers và sensitive attributes.
- [ ] Đã rà soát free-text, attachments, filenames, metadata và hidden content.
- [ ] Đã kiểm tra auxiliary data có khả năng được bên nhận sử dụng.
- [ ] Có inventory source, exports, temporary tables, backups, logs và derived assets.
- [ ] Không tự hạ classification khi tên job/file chứa chữ `anonymous`.
- [ ] Không dùng raw production data cho test khi synthetic đáp ứng mục tiêu.

### B. Biến đổi và đánh giá kỹ thuật

- [ ] Loại trường và record không cần trước khi xuất hoặc đưa vào ETL.
- [ ] Đã quyết định suppression/generalization/aggregation theo purpose.
- [ ] Đã đánh giá uniqueness theo tổ hợp QI và số distinct people.
- [ ] Đã kiểm tra sensitive attribute disclosure, membership và rare cohorts.
- [ ] Đã xem small-cell/complementary suppression và cross-release differencing.
- [ ] Đã xác định hạn chế của k-anonymity/l-diversity/t-closeness nếu sử dụng.
- [ ] Nếu dùng DP, đã định nghĩa adjacency, privacy unit, sensitivity và contribution bound.
- [ ] Nếu dùng DP, đã chọn mechanism, ε/δ, privacy accountant và release budget theo review.
- [ ] Không tự viết DP ngẫu nhiên thủ công cho dữ liệu thật thiếu thẩm định.
- [ ] Nếu dùng synthetic từ dữ liệu thật, có privacy/memorization/linkage tests.
- [ ] Đã kiểm tra exact/near duplicates và utility/business consistency.
- [ ] Đã kiểm tra PDF text layer, spreadsheets hidden sheets, OCR/archives khi cần.
- [ ] Trạng thái unsupported/uninspectable không được coi là không có dữ liệu nhạy.

### C. Privacy–utility review và release

- [ ] Có threat model theo audience và nguồn thông tin bổ trợ.
- [ ] Có scope của assessment, assumptions, residual risk và test evidence.
- [ ] Có utility review về business semantics, completeness, bias và noise.
- [ ] Có người review được ủy quyền, SoD khi cần.
- [ ] Release approval gắn với source/transform/output version và content hash.
- [ ] Candidate output luôn private trước khi được approve.
- [ ] Release chỉ có trường, hàng, nhóm và granularity được duyệt.
- [ ] Public dashboard/API không cho filter tùy ý làm lộ nhóm một người.
- [ ] Đã xem khả năng kết hợp với các release trước.
- [ ] Đã kiểm tra đúng audience/recipient, không suy từ tên folder/role.
- [ ] Đã verify artifact thật được công bố, không chỉ trạng thái trong registry.
- [ ] Có review trigger khi dữ liệu, schema, policy, purpose hoặc nguồn auxiliary đổi.

### D. Kỹ thuật, quyền và lifecycle

- [ ] Raw source và mapping vault có IAM/least privilege, audit và retention.
- [ ] ETL/staging/temp/outbox/DLQ được bảo vệ và có cleanup.
- [ ] Không log raw records, token, matched PII hoặc mapping keys vào hệ thống rộng.
- [ ] Có access controls/secure transport/encryption phù hợp source và candidate.
- [ ] Có quy trình cho backup/restore, deletion và preservation hold.
- [ ] Mapping keys/vault copies được tính vào khả năng re-identification.
- [ ] Search indexes, previews, embeddings và model artifacts giữ classification phù hợp.
- [ ] Không đưa raw dataset sang external AI/OCR/DLP tool mà thiếu authority.
- [ ] Có inventory versions/copies/release history và access routes.
- [ ] Không coi xóa một link/file là xóa mọi bản copy bên ngoài.

### E. Kiểm thử, giám sát và sự cố

- [ ] Có positive tests chứng minh report hợp lệ còn sử dụng được.
- [ ] Có negative tests về rare QI, membership và complementary counts.
- [ ] Có test multiple attempts để tránh đếm record thành people.
- [ ] Có test stale approval/content change và không public candidate.
- [ ] Có test cross-tenant/resource authorization.
- [ ] Có monitor drift khi output schema hoặc nguồn thay đổi.
- [ ] Có metrics privacy tests, candidate backlog và data utility.
- [ ] Có privacy budget ledger khi sử dụng DP nhiều lần.
- [ ] Có incident response cho accidental release và re-identification risk.
- [ ] Có kiểm chứng caches/partners/search/model outputs sau remediation.
- [ ] Có safe evidence và ghi giới hạn khi không xác minh được external copies.
- [ ] Không kết luận “anonymous tuyệt đối” chỉ từ một thuật toán, một k hoặc một lần test.

## 35. Ghi nhớ

**Anonymize data không đơn giản là xóa tên, hash email hay thay ID bằng token.** Mức độ có thể nhận diện của một cá nhân phụ thuộc **dữ liệu còn lại, tổ hợp quasi-identifiers, các lần phát hành trước, thông tin bên ngoài, bên nhận và khả năng suy luận**. Một kỹ thuật có thể giảm đáng kể rủi ro nhưng vẫn chỉ tạo pseudonymized hoặc de-identified data nếu có thể link/khôi phục danh tính theo bối cảnh.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, trình tự cốt lõi là **xác định purpose và audience → kiểm kê source/copies/labels → chỉ lấy trường thật cần → threat model về identity/attribute/membership disclosure → chọn suppression/generalization/aggregation/DP hoặc synthetic phù hợp → đo privacy risk và utility → review/approve đúng phiên bản → phát hành có quyền → giám sát re-identification risk, các bản dẫn xuất và nguồn phụ trợ mới → quản trị retention/deletion và response khi phát hiện sai**.

Kết quả tốt không phải số lượng cột bị xóa nhiều nhất, mà là **dữ liệu được sử dụng đúng mục đích với rủi ro tái nhận diện được đánh giá và giảm theo phương pháp có thể giải trình, không làm sai giá trị thống kê quá mức và không tạo thêm bản sao nhạy cảm không được kiểm soát**.

**Tài liệu tham khảo định hướng:** NIST Privacy Framework và các hướng dẫn về de-identification/privacy engineering; các nguyên tắc bảo vệ dữ liệu của GDPR/EDPB và các chuẩn pháp luật áp dụng đối với đánh giá tính nhận diện; các công trình nền tảng về k-anonymity, l-diversity, t-closeness và differential privacy; OWASP Logging, Authorization và Data Protection Cheat Sheets; tài liệu vận hành PostgreSQL, Spring Security/Spring Boot, privacy-preserving analytics/DP libraries và quản trị data lifecycle của hệ thống thực tế. YAML, SQL, Java, JSON, Mermaid, tập dữ liệu synthetic và tình huống trong bài **chỉ phục vụ học tập**; không phải chứng nhận vô danh pháp lý, không phải cơ chế DP production sẵn có và không phải bằng chứng đã kiểm thử môi trường thật. Cần đánh giá theo phiên bản kỹ thuật, threat model, nguồn dữ liệu, quyền truy cập, quy định và chính sách áp dụng.
