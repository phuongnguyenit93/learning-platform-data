# De-identification

## 1. Tình huống mở đầu: không còn email, vì sao AI vẫn nhận ra học viên?

Một nền tảng đào tạo cần phân tích tỷ lệ hoàn thành khóa học và huấn luyện mô hình dự báo nguy cơ bỏ học. Bảng nguồn có `learner_id`, email, năm sinh, khóa học, ngày hoàn thành, lịch sử nộp bài, điểm số, khu vực và ghi chú hỗ trợ. Nhóm dữ liệu tạo một bản “ẩn danh” bằng cách xóa `name`, `email`, đổi `learner_id` thành `SHA-256(learner_id)` rồi gửi tập dữ liệu cho đối tác nghiên cứu và đưa vào feature store.

Nhưng một học viên là người duy nhất tại khu vực nhỏ học khóa chuyên sâu C-99 vào tuần đầu tháng 11; một thông báo chứng chỉ công khai có khóa học và thời điểm. Đối tác có thể liên kết hai nguồn và suy ra lịch sử học, điểm số hoặc kết quả dự báo. Trong khi đó:

- Digest mã học viên vẫn ổn định giữa các đợt xuất, cho phép nối bản ghi theo thời gian.
- Trường `support_notes` có thể chứa họ tên, địa chỉ hoặc chi tiết rất hiếm.
- Bảng embedding được tạo từ notes có metadata `learnerRef` và ID chunk.
- Tracing của batch inference ghi nguyên input features ra observability system.
- Tập test của mô hình dựa trên bản sao production, được lưu lâu hơn dataset gốc.
- Chatbot RAG có thể truy xuất một đoạn hỗ trợ riêng nếu ACL không được áp lúc retrieval.

Việc bỏ direct identifiers đã **giảm một số rủi ro**, nhưng không tự chứng minh tập dữ liệu không thể xác định người. De-identification cần đánh giá **ai có thể tiếp cận, dữ liệu còn lại, thông tin bổ trợ, mục đích, hành vi mô hình và các bản dẫn xuất**.

**De-identification** trong bài này là tập hợp các kỹ thuật và biện pháp quản trị nhằm giảm khả năng liên hệ dữ liệu với một cá nhân cụ thể theo bối cảnh sử dụng. Đây không phải tên gọi một thuật toán duy nhất, và **không phải bằng chứng “anonymous tuyệt đối”**.

Bài thuộc chương **Analytics và AI** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Trong phạm vi module, người học thiết kế chính sách phân loại và tối thiểu hóa dữ liệu xuyên suốt vòng đời: kiểm kê, nhãn nhạy cảm, mục đích/phạm vi chia sẻ, masking, giảm thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử. Đối với analytics/AI, những yêu cầu đó áp dụng từ dataset gốc đến features, vector indexes, checkpoints, prompts, model outputs và dữ liệu được chia sẻ.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **de-identification**, anonymization, pseudonymization, masking/redaction, tokenization, hashing, aggregation, differential privacy và synthetic data.
2. Xác định direct identifiers, quasi-identifiers, sensitive attributes, metadata và những thông tin có thể liên kết từ nguồn ngoài.
3. Thiết kế threat model về **singling out, linkability, identity/attribute/membership disclosure và reconstruction**.
4. Chọn kỹ thuật giảm độ chi tiết phù hợp với purpose và utility của analytics/AI, tránh làm méo kết luận.
5. Đánh giá khả năng nhận diện của dữ liệu có cấu trúc, văn bản tự do, tệp PDF/ảnh, feature store, embeddings và RAG chunks.
6. Nhận diện leakage từ model training, evaluation, inference, prompts, telemetry, model artifacts và synthetic data.
7. Thiết kế pipeline có phân vùng raw/restricted/candidate/review/release, least privilege, lineage, retention và release gates.
8. Dùng các ví dụ SQL, Java/Spring Boot, YAML, JSON và Mermaid để minh họa data contract, policy, kiểm thử và evidence.
9. Lập privacy–utility review, ma trận kiểm thử, điều kiện không được public và runbook khi phát hiện tái nhận diện.
10. Trình bày kết luận có giới hạn: **đã giảm rủi ro trong phạm vi đánh giá**, không tuyên bố không còn khả năng nhận diện trong mọi hoàn cảnh.

## 2. Từ vựng: de-identification không có một nghĩa duy nhất

### 2.1. Các khái niệm thường bị dùng thay thế nhau

| Khái niệm | Làm gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| **Data minimization** | Chỉ thu thập/xử lý trường và records thực sự cần | Không tự bảo đảm dữ liệu còn lại không nhận diện được |
| **De-identification** | Giảm khả năng liên hệ dữ liệu với người bằng kỹ thuật và kiểm soát | Mức giảm phụ thuộc context, người nhận và dữ liệu phụ trợ |
| **Pseudonymization** | Thay định danh bằng token/alias, thường còn mapping hoặc linkability | Thường vẫn có thể nhận diện/khôi phục khi có thông tin bổ sung |
| **Anonymization** | Hướng tới kết quả không còn xác định được cá nhân theo tiêu chí áp dụng | Đòi đánh giá khả năng nhận diện và bối cảnh, không chỉ bỏ tên |
| **Masking** | Che/sửa giá trị khi hiển thị hoặc xử lý | Dữ liệu gốc/backend có thể vẫn đầy đủ |
| **Redaction** | Loại phần nội dung cần che khỏi tài liệu/log/output | Có thể sót text layer, metadata, bản gốc hoặc biến thể |
| **Tokenization** | Đổi giá trị nhạy cảm thành token, có thể có mapping vault | Token ổn định vẫn giúp liên kết và vault cần bảo vệ |
| **Hashing/HMAC** | Tạo digest từ input; HMAC dùng khóa bí mật | Không tự xóa linkability hoặc quasi-identifiers |
| **Generalization** | Giảm độ chi tiết, ví dụ ngày → quý, tuổi → nhóm | Có thể vẫn có nhóm hiếm và gây mất utility |
| **Suppression** | Bỏ field/record/cell nhạy cảm | Khác biệt giữa totals và các lần release có thể suy ngược |
| **Aggregation** | Công bố thống kê nhóm thay microdata | Nhóm nhỏ, query overlap, differencing còn gây tiết lộ |
| **Differential privacy (DP)** | Khung bảo đảm toán học về ảnh hưởng của một cá nhân lên kết quả theo cơ chế/tham số | Không tự bảo vệ source, log, model ngoài boundary được phân tích |
| **Synthetic data** | Tạo dữ liệu giả theo quy tắc hoặc mô hình | Generative synthetic có thể ghi nhớ/link được với nguồn thật |

Không có kỹ thuật duy nhất trong bảng là bằng chứng pháp lý hoặc kỹ thuật rằng một dataset đã “an toàn để công khai”.

### 2.2. Một taxonomy theo mục tiêu

```mermaid
flowchart TD
    P["Approved analytics / AI purpose"]
    M["Minimize collected and processed data"]
    I{"Need record-level linkage?"}
    PS["Scoped pseudonymization + access control"]
    A["Aggregation / generalization / suppression"]
    D["DP where correctly specified"]
    SY["Synthetic fixtures for test"]
    R["Privacy + utility review"]
    REL{"Release audience approved?"}
    CT["Restricted controlled use"]
    PUB["Approved versioned release"]
    P --> M --> I
    I -->|"Yes"| PS --> R
    I -->|"No"| A --> R
    A --> D --> R
    P --> SY --> R
    R --> REL
    REL -->|"Controlled microdata"| CT
    REL -->|"Approved output"| PUB
```

Đây là sơ đồ lựa chọn khái niệm, không phải pipeline bắt buộc dùng tuần tự mọi kỹ thuật. Nếu business purpose cần trả **điểm thật cho học viên**, một output bị thêm noise có thể sai; giải pháp là xác thực và authorization đúng người, không ép mọi use case thành DP.

### 2.3. De-identification là kết quả có scope

Câu mô tả đúng:

> “Bản dữ liệu v3 đã loại direct identifiers, gộp ngày theo quý, suppression các cohort nhỏ và được kiểm tra uniqueness/linkage với nguồn bổ trợ xác định; bản chỉ được chia sẻ cho đối tác đã phê duyệt theo hạn và mục đích. Rủi ro liên kết còn lại được ghi trong assessment.”

Câu mô tả gây hiểu lầm:

> “Đã hash email nên bộ dữ liệu vô danh 100%, có thể public mãi mãi.”

### 2.4. Mức nhận diện thay đổi theo người nhận

Một đối tác đang có CRM, danh sách học viên hoặc thông tin chứng chỉ công khai có thể nối bảng dễ hơn người xem ngẫu nhiên. Phải xét **người nhận và nguồn dữ liệu họ có thể dùng một cách hợp lý**, không chỉ nhìn file độc lập.

### 2.5. Không gộp kết luận pháp lý với kỹ thuật

Tiêu chí dữ liệu cá nhân, dữ liệu đã vô danh hoặc nghĩa vụ de-identification khác nhau theo khu vực pháp lý, ngành, quy định và hợp đồng. Kết quả technical assessment **không tự đồng nghĩa** một chứng nhận pháp lý. Phải nêu jurisdiction, purpose, controller/processor roles và người review theo chính sách áp dụng; bài này không thay tư vấn pháp lý.

## 3. Mục đích quyết định kỹ thuật, không phải ngược lại

### 3.1. Bốn mục đích điển hình

| Mục đích | Dữ liệu tối thiểu có thể cần | Lựa chọn ban đầu |
| --- | --- | --- |
| Báo cáo tỷ lệ hoàn thành theo quý | Nhóm khóa, kỳ, số người eligible/completed | Aggregation + disclosure controls |
| Phân tích chuỗi học tập nội bộ | Pseudonym ổn định theo project, events cần thiết | Restricted pseudonymization, mapping isolation |
| Kiểm thử chức năng API | Học viên/khóa/attempts giả với edge cases | Rule-based synthetic data |
| Huấn luyện mô hình dự báo bỏ học | Features có căn cứ và labels, không cần direct IDs trong model inputs | Feature minimization, restricted training, privacy risk review |

Đừng tạo một “analytics dataset chung” chứa full profile, giấy tờ và support notes chỉ vì dự đoán tương lai sẽ cần. Mỗi use case có data contract và retention riêng.

### 3.2. Purpose–field contract

```yaml
analytics_data_contract:
  contract_ref: course-completion-report-v2
  purpose_ref: quarterly-program-quality
  audience_ref: approved-program-analysts
  source_asset_ref: learning-events-restricted
  permitted_fields:
    - course_group
    - quarter
    - eligible_people_count
    - completed_people_count
  prohibited_fields:
    - learner_email
    - phone
    - identity_document
    - raw_support_notes
    - stable_individual_token
  approved_granularity: cohort_quarter
  minimum_reviewed_aggregation_scope: governed-by-privacy-review
  release_state: PRIVATE_CANDIDATE
```

Đây là cấu trúc minh họa; không thay việc server enforce trên query, output schema và actual bytes. `PRIVATE_CANDIDATE` không được coi là approved release.

### 3.3. Reduce collection trước, reduce exposure sau

Nếu task chỉ cần số hoàn thành, không đọc chứng từ, email hoặc support notes vào job ngay từ đầu. Khi dữ liệu không đi vào bộ nhớ/ETL thì:

- Ít PII phải bảo vệ trong logs/traces.
- Ít bản sao staging và backup.
- Dễ chứng minh output contract.
- Giảm nguy cơ model memorization.
- Giảm complexity của deletion/retention.

De-identification **sau khi đã copy quá nhiều dữ liệu** không xóa được bản sao bị tạo trước đó.

### 3.4. Minimum necessary không phải ít đến mức sai số liệu

Một báo cáo hoàn thành cần xác định denominator: học viên eligible, enrollments hay attempts. Xóa trường `enrollment_status` có thể khiến tỷ lệ hoàn thành sai nếu mẫu số phụ thuộc trạng thái ghi danh. Chọn trường sau khi kiểm tra **business semantics** chứ không bằng cách bỏ hàng loạt rồi tính count bất kỳ.

### 3.5. Principle of controlled disclosure

Kết quả có thể:

- Chỉ dùng nội bộ trong secured compute.
- Chia sẻ microdata pseudonymized cho nhà nghiên cứu có quyền.
- Chia sẻ aggregate cho đối tác định danh.
- Public aggregate đã duyệt.
- Không chia sẻ khi disclosure risk/utility không chấp nhận.

De-identification là **một lớp bảo vệ**, không tự quyết định đối tượng nhận, thời hạn, mục đích hoặc các quyền access control.

## 4. Threat model và các kiểu tiết lộ thông tin

### 4.1. Cần bảo vệ trước ai?

| Threat actor / người nhận | Thông tin có thể có | Mối lo |
| --- | --- | --- |
| Người xem Internet | Chứng chỉ công khai, mạng xã hội, danh sách khóa | Linkage theo khóa/ngày/khu vực |
| Đối tác có CRM | Contact, giao dịch, đăng ký chương trình | Ghép token/QI với records của họ |
| Analyst nội bộ có nhiều datasets | Các bảng warehouse cùng khóa ổn định | Cross-dataset joins làm tăng identifiability |
| Support staff | Case history và thông tin người học | Suy thuộc tính nhạy cảm |
| Compromised workload | Feature store/embedding logs | Truy xuất bulk dữ liệu và secrets |
| AI/RAG end user | Prompt tùy ý, multiple queries | Prompt injection, retrieval leakage, inference |
| Người có model API access | Outputs, scores, confidence | Membership/attribute inference trong một số setup |

### 4.2. Bốn rủi ro cốt lõi

1. **Singling out:** Cô lập một người/bản ghi nhờ tổ hợp đặc trưng hiếm, dù chưa biết tên.
2. **Linkability:** Nối records giữa các nguồn hoặc đợt công bố để gán về cùng người.
3. **Identity/attribute disclosure:** Xác định danh tính hoặc suy ra điểm/kết quả/sức khỏe/tình trạng khác của người.
4. **Membership disclosure:** Suy ra người có/không nằm trong một tập nhạy cảm.

Ngoài ra, phải xét **reconstruction/differencing** từ nhiều aggregate queries và **model memorization/extraction** khi dùng AI.

### 4.3. Ví dụ singling out và linkage

```text
Published analytics row:
  birth_year = 1997
  narrow_region = District-Z
  course = Rare-C99
  completion_date = 2026-11-12

Public certificate:
  A named learner completed Rare-C99 on 2026-11-12.
```

Ngay cả khi bảng analytics không còn email, tổ hợp khóa hiếm và ngày chính xác có thể liên kết với chứng chỉ. Kết luận rủi ro phụ thuộc độ duy nhất, auxiliary sources và khả năng so khớp thực tế; một match không kiểm chứng chưa tự chứng minh identity.

### 4.4. Bảng threat model

```yaml
deidentification_threat_model:
  assessment_ref: DEID-THREAT-TEST-017
  data_product_ref: learner-risk-research-v3
  intended_audience: named-research-partner
  unit_of_protection: individual_learner
  protected_categories:
    - learner_identity
    - academic_outcomes
    - support_notes
  plausible_auxiliary_sources:
    - public_course_certificates
    - partner_contact_roster
    - previously_released_cohort_statistics
  risks:
    - singling_out
    - cross_release_linkage
    - attribute_inference
    - membership_inference
    - model_output_leakage
  assessment_state: REVIEW_REQUIRED
```

Mẫu thể hiện câu hỏi cần đánh giá, không khẳng định những nguồn phụ trợ này thật sự được dùng bởi đối tác trong môi trường cụ thể.

### 4.5. Attacker cost và bối cảnh

Không chỉ hỏi “có thể về mặt lý thuyết?”. Đánh giá chi phí, phương tiện, nguồn dữ liệu sẵn có, khả năng tiếp cận, mức khuyến khích, độ tin cậy của phép nối và hậu quả tiết lộ. Nhưng cũng không dựa trên giả định tùy tiện rằng “không ai muốn thử” hoặc “hợp đồng cấm nên chắc chắn không xảy ra”.

### 4.6. Multiple releases thay đổi kết luận

Bản Q3 có 20 học viên, Q4 có 21 và ai đó biết người mới tham gia. Nếu thêm hoặc bỏ một filter cho phép lấy chênh lệch kết quả của cá nhân, các bản riêng lẻ nhìn “tổng hợp” vẫn có thể tiết lộ. **Đánh giá kết hợp qua các release/queries**, không chỉ một file.

### 4.7. Không chạy tái nhận diện tùy tiện trên dữ liệu thật

Privacy red-teaming có thể hữu ích nếu được phê duyệt, giới hạn scope, môi trường bảo vệ, evidence tối thiểu và reviewer độc lập. Không dùng tập hồ sơ người thật không thuộc quyền để chứng minh khả năng nhận diện; có thể dùng synthetic fixtures để minh họa hoặc restricted assessment hợp lệ.

## 5. Kiểm kê, nhãn và lineage của analytics/AI data

### 5.1. De-identify cái gì?

Một analytics/AI workflow gồm nhiều tài sản:

```mermaid
flowchart TD
    S[("Source personal records")]
    ST["Restricted staging"]
    F[("Feature store / clean tables")]
    T[("Training/evaluation datasets")]
    M[("Model checkpoints / weights")]
    I["Inference services"]
    O[("Predictions / reports")]
    V[("Vector index / RAG chunks")]
    L[("Logs / traces / prompts")]
    B[("Backups / snapshots")]
    P["Partner / external recipient"]
    S --> ST --> F --> T --> M --> I --> O
    ST --> V --> I
    ST --> L
    I --> L
    S --> B
    F --> B
    O --> P
```

De-identification chỉ tại `T` không bảo vệ tự động `S`, `ST`, `V`, `L`, `B` hay `P`. Mỗi bản có classification, purpose, ACL, retention và review khác nhau.

### 5.2. Inventory metadata cần có

| Field | Mục đích |
| --- | --- |
| `assetRef`, `versionRef` | Xác định đúng dataset/model/embedding |
| `sourceLineageRef` | Truy gốc và bản sao dẫn xuất |
| `dataCategory` / `classification` | Xác định độ nhạy cảm và policy |
| `purposeRef` | Quyết định dữ liệu cần thiết |
| `intendedAudienceRef` | Đánh giá khả năng liên kết ở người nhận |
| `directAndQuasiIdentifierProfileRef` | Ghi phạm vi phân tích identifiability |
| `transformationVersion` | Truy nguyên generalization/suppression/tokenization |
| `privacyAssessmentRef` | Kết quả review, limitations |
| `utilityAssessmentRef` | Fitness for purpose và bias |
| `mappingVaultRef` | Trách nhiệm quản lý pseudonym mapping nếu có |
| `retentionPolicyRef` / `holdRef` | Quản trị vòng đời và ngoại lệ |
| `model/feature/indexRefs` | Theo dõi những dẫn xuất AI |
| `recipientAndExportRef` | Bên nhận, bản phát hành và thời gian |

Đừng lưu raw direct identifiers trong catalog chỉ để dễ tìm; metadata vẫn có thể liên kết người thật và cần bảo vệ.

### 5.3. Lineage cần phản ánh các biến đổi

Ví dụ:

```text
learning_events_prod (CONFIDENTIAL)
  -> filtered_learning_events (RESTRICTED_PROCESSING)
  -> scoped_pseudonymized_events (RESTRICTED_PARTNER)
  -> cohort_aggregate_candidate (REVIEW_REQUIRED)
  -> approved_quarterly_report (APPROVED_AUDIENCE)

support_notes_prod (RESTRICTED)
  -> redacted_doc_candidate (REVIEW_REQUIRED)
  -> indexed_chunks (RESTRICTED)
  -> retrieval_context (AUTHORIZED_SESSION_ONLY)
```

Không tự lan truyền một nhãn `PUBLIC` từ báo cáo cuối sang mọi bảng nguồn. Cũng không có nghĩa bản aggregate luôn PUBLIC; nó có thể còn rủi ro nhóm nhỏ hoặc thông tin kinh doanh nội bộ.

### 5.4. Data residency và third-party processing

Gửi file sang một SaaS scanner, AI provider, notebook hosted hoặc công cụ annotation là **luồng chia sẻ/xử lý dữ liệu mới**. Trước khi chuyển phải xem contract, scope, purpose, retention, training usage, region, subprocessor và quyền, không mặc định “chỉ để de-identify” là được phép gửi raw PII đi mọi nơi.

### 5.5. Bản copy bị quên thường tạo rủi ro lớn

Các bản phụ:

- Notebook checkpoints và outputs có head/sample rows.
- CSV export gửi mail/chat.
- ETL retries, DLQ, data lake time travel.
- Database replicas, storage object versions, backups.
- CI/test fixtures tạo từ production.
- BI dashboards và query caches.
- Prompts/completions, tool outputs, model evaluation artifacts.

De-identification pipeline cần **không tạo thêm bản sao raw ngoài nhu cầu**, và khi có thì đặt owner, access, TTL, disposal/restore rules.

### 5.6. Phân loại dữ liệu dẫn xuất

Một embedding, feature vector, hashed ID hoặc model output không tự thuộc loại “không nhạy cảm” chỉ vì không còn trường `email`. Nhãn cần dựa trên thông tin có thể suy ra, linkability, người nhận và rủi ro, không dựa trên định dạng vector/mã số.

## 6. Direct identifiers, quasi-identifiers và sensitive attributes

### 6.1. Phân loại ví dụ trên learning platform

| Trường | Vai trò điển hình | Lưu ý |
| --- | --- | --- |
| `full_name`, `email`, `phone` | Direct identifiers | Có thể đã xuất hiện trong text/logs |
| `national_id`, `verification_scan` | Direct/highly sensitive identifiers | Không cần cho hầu hết analytics |
| `learner_ref`, `account_id` | Stable person reference | Dù là số nội bộ vẫn linkable |
| `birth_year`, `postal_area` | Quasi-identifiers | Kết hợp với các cột khác dễ singling out |
| `course_id`, `certificate_date` | Quasi-identifiers tùy context | Khóa hiếm/ngày chính xác rất đáng chú ý |
| `IP_address`, `device_id` | Identifier/quasi-identifier | Có thể tiết lộ hành vi hoặc vị trí |
| `assessment_score` | Sensitive outcome | Có thể bị suy khi biết membership |
| `learning_behavior_events` | Longitudinal behavioral trail | Chuỗi sự kiện có fingerprint riêng |
| `support_notes` | Free text hỗn hợp | Có thể có direct IDs/đời tư |
| `course_group`, `quarter` | Features coarse-grained | Có thể vẫn link khi nhóm nhỏ |
| `model_prediction` | Derived sensitive attribute | Một dự báo “rủi ro bỏ học” có thể gây tác động |

Vai trò không cố định: một mã khóa học hiếm có thể gần như định danh; một email được hash vẫn là stable reference; một tổng theo nhóm có thể tiết lộ cá nhân nếu chỉ một người.

### 6.2. Tổ hợp quan trọng hơn từng trường

Nếu mỗi `birth_year` có hàng nghìn người và mỗi `course_group` có hàng trăm người, tổ hợp cùng `small_region + completion_day + rare_event` vẫn có thể duy nhất. Không đánh giá de-identification bằng checklist “đã bỏ email và số điện thoại”.

### 6.3. Định nghĩa unit of privacy

Với log mỗi lần nộp bài, một học viên có 25 rows. Nếu kiểm tra nhóm tối thiểu 5 bằng `COUNT(*)` nhưng 5 rows đều của một học viên, kiểm tra đó không chứng minh k người. Cần xác định **person-level, account-level, event-level hay household-level** là đơn vị và cách nhiều records của cùng người tham gia.

### 6.4. Free text và hidden fields

Một cột tên `description` có thể chứa email, địa chỉ, mã hợp đồng hoặc mô tả sự kiện hiếm. Một file Excel có hidden sheets; PDF có text layer; ảnh có EXIF; ZIP chứa file phụ. De-identification phải xét **nội dung thực**, không chỉ tên schema hoặc file extension.

### 6.5. Risk của derived columns

Feature `recent_support_escalation=true` có thể tiết lộ tình trạng khó khăn dù không có notes. Score `dropout_risk=0.99` có thể được dùng phân biệt đối xử trong nghiệp vụ nếu không được kiểm soát. Data classification cần áp cả **predictions, aggregates và risk labels**.

### 6.6. Unknown classification không phải non-sensitive

Một source mới hoặc một model output chưa đánh giá phải ở trạng thái `UNKNOWN/REVIEW_REQUIRED` theo policy, không tự hạ xuống PUBLIC khi PII detector không tìm thấy pattern.

## 7. Kỹ thuật với dữ liệu có cấu trúc: chọn, biến đổi và giảm độ hạt

### 7.1. Bắt đầu từ projection/filter

Để tính số học viên hoàn thành theo nhóm khóa và quý, không cần `SELECT *` trên bảng hồ sơ. Chỉ truy vấn records/cột có tác động đến numerator/denominator, join keys trong vùng restricted và policy scope. Output không nên mang direct identifiers nếu mục tiêu chỉ là aggregate.

```sql
-- PostgreSQL: bảng/cột giả lập, trong restricted compute.
SELECT
    course_group,
    date_trunc('quarter', completed_at) AS quarter_start,
    COUNT(DISTINCT learner_ref) AS completed_people
FROM restricted_learning_completions
WHERE tenant_ref = :verified_tenant_ref
  AND completed_at >= :approved_start
  AND completed_at < :approved_end
  AND completion_state = 'FINAL'
GROUP BY course_group, date_trunc('quarter', completed_at);
```

Đây là query minh họa, **không tự bảo đảm báo cáo an toàn hoặc đúng nghĩa nghiệp vụ**. Cần kiểm tra kỳ, duplicated attempts, eligible denominator, các cohort nhỏ, chồng lấn releases, authorization và query execution plan.

### 7.2. Generalization

| Thuộc tính nguồn | Biến đổi ví dụ | Rủi ro còn |
| --- | --- | --- |
| `1997-05-17` | `1990s` | Nhóm hiếm theo các QIs còn lại |
| `2026-11-12T08:45Z` | `2026-Q4` | Tính toán chênh lệch giữa nhiều báo cáo |
| `postal_code=12345` | `region=R1` | Người hiếm trong region |
| `course=C-99` | `course_group=BACKEND_ADVANCED` | Group vẫn nhỏ |
| `score=93` | `score_band=90-100` | Attribute disclosure nếu cả nhóm cùng band |

Generalization làm giảm granularity nhưng có thể tạo **utility loss** hoặc bias trong phân tích theo thời gian/khu vực.

### 7.3. Suppression

- **Field suppression:** Không đưa `email`, `national_id`, `support_notes`.
- **Record suppression:** Loại một vài rows quá hiếm theo policy có căn cứ.
- **Cell suppression:** Che một ô tổng hợp quá nhỏ.
- **Complementary suppression:** Che thêm ô/tổng để không thể suy ra cell đã ẩn qua phép trừ.

Ví dụ tổng 10 người gồm nhóm A=9 và nhóm B bị che. Người xem dễ suy B=1 nếu công bố tổng. Vì thế **chỉ che ô nhỏ nhưng giữ tất cả totals** không đủ.

### 7.4. Top/bottom coding

Điểm, số lần retry, tuổi cao, số lần tương tác hoặc quy mô chi tiêu cực trị có thể nhận diện người. Top coding giới hạn giá trị trên ngưỡng (ví dụ `>=10 attempts` thay vì chính xác 32), bottom coding tương tự phía thấp. Nhưng không chỉnh sửa số liệu thật tùy tiện: transformation rule phải minh bạch và domain expert kiểm tra tác động lên metrics.

### 7.5. Aggregation

Có thể dùng `COUNT(DISTINCT person_ref)`, averages/percentiles, group sizes thay records. Tuy nhiên:

- Count 1 tiết lộ membership/outcome trong cohort đã biết.
- Group average có thể suy khi một người biết tất cả người khác.
- Small cohorts gây instability/bias.
- Time-series/filter queries cho phép reconstruction.

Độ an toàn của aggregate phụ thuộc **release design và auxiliary knowledge**, không chỉ SQL `GROUP BY`.

### 7.6. Randomization/noise

Thêm noise vào số liệu có thể giảm độ chính xác của suy luận, nhưng **noise tùy tiện không tự trở thành differential privacy**. Nếu muốn formal DP, phải xác định adjacency, sensitivity, contribution bound, mechanism và composition/budget. Nếu chỉ jitter ngày/điểm theo heuristic, phải đánh giá linkability/utility và không gọi đó là DP.

### 7.7. Không bỏ join key ở sai thời điểm

Một pipeline có thể cần `learner_ref` bên trong restricted processing để de-duplicate attempts. Không nên bỏ nó trước khi tính `COUNT(DISTINCT)` rồi dẫn đến đếm 10 bài nộp thành 10 học viên. Thiết kế:

1. Giới hạn quyền/join data đúng purpose.
2. Dùng internal key trong compute boundary nếu thật cần.
3. Aggregate/deduplicate với semantics đã duyệt.
4. Không đưa internal key vào released artifact.
5. Xóa/restrict intermediate data theo retention.

**Data minimization** không có nghĩa phá logic cần thiết cho một phép tính hợp lệ; mà là dùng dữ liệu ít nhất trong từng chặng.

### 7.8. Query pushdown và physical reads

SQL projection không bảo đảm storage physically chỉ đọc đúng cột. Columnar formats (Parquet/ORC) thường hỗ trợ column pruning tùy engine/file layout; CSV/JSON line có thể phải scan toàn record. Database query plans, materialized views, connectors, caches và temp spill cũng ảnh hưởng physical exposure. Kiểm tra engine và execution plan khi rủi ro cao, không suy từ SELECT list rằng raw bytes không từng vào worker.

## 8. Kỹ thuật pseudonymization và tokenization

### 8.1. Khi nào cần link nhiều sự kiện?

Một nghiên cứu theo dõi tiến độ cùng một học viên qua 12 tuần có thể cần stable reference để nối events. Khi đó:

- Sử dụng pseudonym theo purpose/project với scope thích hợp.
- Hạn chế/khóa mapping table hoặc token vault.
- Không xuất email/phone/national ID.
- Xem quasi-identifiers và behavioral sequences còn lại.
- Đặt retention và quyền cho token/index và source.
- Ghi rõ output **vẫn có thể liên kết cá nhân**, không gọi anonymous theo mặc định.

### 8.2. Ví dụ token có scope

```text
Raw internal record:
  learner_ref=L-TEST-017
  course=C-07
  event=ASSESSMENT_SUBMITTED

Restricted pseudonymized extract:
  project_token=PROJECT-A-TOKEN-019
  course_group=BACKEND
  event=ASSESSMENT_SUBMITTED

Protected mapping vault:
  project_ref=A
  learner_ref=L-TEST-017
  project_token=PROJECT-A-TOKEN-019
```

Ví dụ synthetic. Mapping vault là tài sản nhạy cảm phải có IAM, encryption, access audit, retention/hold và deletion policy. Tách network/storage không đủ nếu mọi người đọc được cả extract lẫn mapping.

### 8.3. Hash email vẫn có thể bị dò

`SHA-256("known@example.test")` cho cùng digest mọi lần; attacker có danh sách emails có thể hash lại để so khớp. Thêm salt có thể làm tốn kém việc dựng precomputed tables nhưng **không biến low-entropy domain thành impossible-to-guess**; nếu salt được biết và inputs có thể đoán, vẫn có thể thử dictionary.

### 8.4. HMAC và token ngẫu nhiên

| Phương án | Lợi ích | Cần bảo vệ |
| --- | --- | --- |
| Unsalted hash | Equality join thuận tiện | Dictionary attacks, linkability |
| Salted hash | Hạn reuse of precomputed tables | Salt và weak identifier domain |
| Keyed HMAC | Giảm khả năng tính digests từ guesses khi không có key | Key custody/rotation/linkability |
| Random scoped token | Giảm dò input qua digest | Mapping vault/consistent assignment |
| Per-release random token | Hạn cross-release joins | Quasi-identifiers và release lineage |

Không có phương án nào tự bảo đảm an toàn khi giữ nguyên ngày/khóa hiếm hoặc free text.

### 8.5. Stable tokens tạo behavioral fingerprint

Nếu một token xuất hiện ở 30 events có timestamps chính xác, pattern có thể đủ độc nhất để ghép với nguồn public. De-identification cần xem **longitudinal sequences**, không chỉ từng row. Có thể coarse-grain time, giới hạn event types, giảm window, aggregate theo cohort hoặc dùng controlled environment thay public microdata.

### 8.6. Token scope và correlation

Nếu dùng cùng HMAC key cho marketing, fraud và AI training, datasets có thể join với nhau dễ hơn nhu cầu ban đầu. Cân nhắc domain separation/scoped keys hoặc random scoped mapping theo purpose. Đánh giá rotation và consistency: đổi token có thể phá downstream joins, còn giữ vô hạn token có thể tăng linkability.

### 8.7. Key destruction không tự là anonymous conversion

Xóa mapping vault/key có thể giảm khả năng re-identify trực tiếp nhưng backups, stable pseudonyms, quasi-identifiers và nguồn ngoài vẫn có thể liên kết. Phải đánh giá dataset còn lại, không chỉ khẳng định “key đã xóa thì vô danh”.

## 9. k-anonymity và các mô hình group-based

### 9.1. k-anonymity trực quan

Theo một tập quasi-identifiers xác định, một bảng microdata đạt **k-anonymity** nếu mỗi tổ hợp giá trị QIs xuất hiện ít nhất `k` lần. Một ví dụ:

| Birth decade | Broad region | Course group | Số học viên khác nhau |
| --- | --- | --- | ---: |
| 1990s | R1 | Backend | 7 |
| 1990s | R2 | Data | 6 |
| 2000s | R1 | Cloud | 5 |

Nếu các QIs thật sự chỉ là ba cột trên và mỗi nhóm phản ánh đúng người khác nhau, bảng theo cấu trúc này có group size tối thiểu 5. **Điều đó không chứng minh không thể re-identify qua QI khác, auxiliary source hoặc sensitive outcome.**

### 9.2. Tránh đếm rows thay vì người

```sql
-- Chỉ dùng trong restricted assessment workspace.
SELECT birth_decade, broad_region, course_group,
       COUNT(DISTINCT learner_ref) AS distinct_people
FROM deid_candidate_restricted
GROUP BY birth_decade, broad_region, course_group
HAVING COUNT(DISTINCT learner_ref) < :reviewed_minimum_k;
```

Trong nhiều mô hình k-anonymity, mỗi row đại diện một cá nhân; khi dataset có nhiều rows của cùng người, phải tái thiết kế grain/định nghĩa group. SQL trên là **screening support count** của nhóm, không tự chứng nhận k-anonymity cho mọi dạng bảng. Cần kiểm tra NULLs, grouping, QI completeness, records theo person và version.

### 9.3. Các giới hạn của k-anonymity

- **Omitted QI:** Một trường có khả năng định danh không nằm trong QI set.
- **Homogeneity:** Cả nhóm cùng có sensitive attribute.
- **Background knowledge:** Attacker biết thêm người thuộc nhóm cụ thể.
- **Cross-release linkage:** Các bảng phát hành trước/sau cho phép join.
- **Membership risk:** Một số thuộc tính vẫn suy được dù không xác định record chính xác.
- **Behavioral fingerprint:** Time/event sequences có thể độc đáo.

Không chọn một `k=5` hoặc `k=10` rồi tuyên bố đạt chuẩn pháp lý chung; ngưỡng cần risk/utility review theo data context.

### 9.4. l-diversity

**l-diversity** thêm yêu cầu về mức đa dạng của sensitive values trong từng equivalence class. Có nhiều dạng (distinct, entropy, recursive); một nhóm có 10 người nhưng tất cả cùng bị đánh giá `HIGH_DROPOUT_RISK` không có privacy tốt chỉ vì k cao.

Giới hạn: giá trị khác nhau nhưng tương đương về ngữ nghĩa, phân phối lệch và các attributes chưa được xét. Không suy `l=2` luôn đủ.

### 9.5. t-closeness

**t-closeness** ràng buộc khoảng cách giữa phân phối sensitive attribute trong một equivalence class và phân phối tham chiếu theo metric/threshold được chọn. Kết luận phụ thuộc **distance metric, population/reference distribution và t**, không có ngưỡng universal. Nó không thay quản lý external data hoặc cross-release queries.

### 9.6. Group-based methods và model training

Các mô hình group-based thường đánh giá **bảng đã biến đổi**. Một mô hình AI có thể học/memorize từ training rows hoặc inference responses theo cách không nằm trong phép tính k. Không nói “training dataset đạt k” đồng nghĩa “model output an toàn” nếu chưa đánh giá model extraction/membership và toàn pipeline.

### 9.7. Privacy–utility cost

Generalization/suppression làm giảm chi tiết, dễ ảnh hưởng nhóm học viên hiếm, outliers và fairness. Kiểm tra:

- Tỷ lệ records/cells bị suppress.
- Sai lệch phân phối theo cohort/kỳ.
- Khả năng tính đúng business metric.
- Tác động lên model accuracy/calibration, đặc biệt nhóm nhỏ.
- Kết luận có thể tái lập và giải thích transformations.

Đừng tối ưu privacy bằng cách xóa sạch tất cả subgroup quan trọng rồi vẫn báo “mô hình có độ chính xác cao cho mọi nhóm”.

## 10. Differential privacy trong analytics/AI

### 10.1. Ý tưởng

**Differential privacy (DP)** là định nghĩa toán học ràng buộc sự thay đổi phân phối kết quả của thuật toán khi dữ liệu đầu vào khác nhau ở một cá nhân, theo quan hệ neighboring datasets được chọn.

Một dạng \((\varepsilon,\delta)\)-DP thường được viết:

\[
\Pr[M(D)\in S] \le e^{\varepsilon}\Pr[M(D')\in S] + \delta
\]

với cặp tập lân cận \(D,D'\) và mọi tập kết quả \(S\). Cần định nghĩa **add/remove hoặc replace-one adjacency**, unit protected (người, account, household, event), mechanism, sensitivity và accounting.

### 10.2. Không chỉ là “thêm số ngẫu nhiên”

| Thành phần | Cần thiết |
| --- | --- |
| `epsilon/δ` | Parameters privacy guarantee theo cơ chế và setup |
| Adjacency | Thế nào là hai datasets “chỉ khác một người” |
| Unit of privacy | Người hay event; nhiều rows có tác động ra sao |
| Sensitivity | Một unit thay đổi query output tối đa bao nhiêu |
| Contribution bound | Giới hạn số events/records mỗi người đóng góp |
| Mechanism | Laplace/Gaussian hoặc DP algorithm có proof |
| Composition | Nhiều queries/releases/model trainings cộng privacy loss |
| Budget ledger | Kiểm soát số lượt phát hành và ngân sách |
| Implementation | Randomness/accounting/library đã kiểm chứng |

**Không chọn epsilon tùy tiện như một nhãn “đã anonymous”.** Sức bảo vệ và utility còn phụ thuộc neighbor relation, threat model và nhiều hệ thống phát hành cùng nguồn dữ liệu.

### 10.3. DP count ví dụ

Với một count và **mỗi người đóng góp tối đa 1** theo add/remove-one adjacency, global L1 sensitivity là 1. Cơ chế Laplace có thể tạo:

\[
\widetilde{c} = c + \operatorname{Laplace}(0, 1/\varepsilon)
\]

Đây là ví dụ **một query được định nghĩa đúng và một cơ chế**, không bảo đảm cả dashboard hoặc một chuỗi unlimited counts được bảo vệ chỉ vì từng cell có noise.

### 10.4. Multiple event contributions

Nếu một học viên có 30 lần nộp bài, một count mọi attempts thay đổi đến 30 khi xóa người đó; sử dụng sensitivity 1 là sai trừ khi đã bound đóng góp hoặc định nghĩa unit/query làm mỗi người đóng góp tối đa 1. Clipping/bounding có thể thay business meaning, cần review utility.

### 10.5. Composition và budget

Với nhiều truy vấn độc lập, attacker có thể kết hợp outputs hoặc lấy trung bình noise nếu cùng count được truy vấn lặp. Cần privacy accountant, budget theo dataset/recipient/cohort, query templates và cache/reuse outputs khi phù hợp. Rate limiting đơn thuần **không thay formal budget accounting**.

### 10.6. DP cho training

Một số thuật toán như DP-SGD có thể cung cấp guarantees khi lựa chọn clipping/noise/accounting/neighbor relation đúng, nhưng:

- Không tự xử lý raw data exposures trước training.
- Có trade-off giữa accuracy/calibration và privacy.
- Model checkpoints, eval logs, prompts, metrics còn phải bảo vệ.
- Không tự giải quyết prompt injection, RAG ACL hoặc tool access.
- Không có bảo đảm rằng mọi secret từ pretraining/non-DP sources không thể xuất hiện.

### 10.7. DP không phù hợp với mọi tác vụ

Điểm cuối kỳ của chính một học viên, hóa đơn hoặc quyết định xử lý chính xác không nên bị random noise chỉ để gọi là de-identified. Dùng identity-bound access/authorization và retention. DP phù hợp hơn cho một số aggregate/research/training use cases có thể chấp nhận uncertainty, được thiết kế và giải thích đúng.

### 10.8. DP post-processing và release context

Theo nguyên lý post-processing của DP, một phép biến đổi trên **chỉ output DP**, không dùng thêm dữ liệu nhạy ngoài cơ chế, không tự làm tăng privacy loss của cơ chế đó. Tuy nhiên nếu downstream merge output với raw records, dùng auxiliary private queries hoặc tiếp tục xuất outputs mới không được accounting, không thể viện dẫn post-processing để coi toàn pipeline là DP.

### 10.9. Không tự triển khai DP cryptography/statistics sơ sài

Code `random.nextDouble()` rồi cộng vào count không có guarantee nếu thiếu randomness, mechanism, sensitivity, clipping và accounting phù hợp. Nên dùng thư viện/cơ chế DP đã được thẩm định, test trên dữ liệu synthetic, và chuyên gia privacy/statistics review trước production.

## 11. Đánh giá rủi ro de-identification

### 11.1. Không dùng một metric “anonymous score”

Các chỉ số hỗ trợ có thể là uniqueness fraction, equivalence-class size, expected match uncertainty, attribute homogeneity, linkability rate trong **assessment được ủy quyền**, small-cell count và cross-release inference. Chúng không dễ gộp thành số 0–100 không có assumptions.

### 11.2. Disclosure risk theo bốn lớp

| Lớp | Câu hỏi |
| --- | --- |
| **Direct identifiers** | Tên/email/IDs/raw keys còn không? |
| **Combination uniqueness** | QIs có singling out records không? |
| **Auxiliary linkage** | Nguồn công khai/đối tác nội bộ có thể match không? |
| **Release/query/model behavior** | Nhiều lần xuất hoặc ML outputs có thể suy thông tin cá nhân không? |

Đánh giá cần đi cùng classification, purpose/audience và những gì ngoài scope.

### 11.3. Review với dữ liệu thực phải có quyền

Một privacy evaluator có thể cần đếm nhóm hiếm trên data restricted. Quy trình:

1. Có authority và scope rõ.
2. Chạy inside restricted compute.
3. Không export rare matching rows ra dashboard rộng.
4. Chỉ trả counts/findings/ref cho reviewer theo quyền.
5. Kiểm tra fairness/utility ở bản candidate.
6. Ghi method, version, assumptions, limitations.

Không thực hiện join tái nhận diện trên dữ liệu không được phép.

### 11.4. Kiểm thử re-identification chính xác vs false matches

Một phép nối QI có thể đưa ra nhiều ứng viên, hoặc match sai khi ngày tháng nhập nhầm. Nếu làm controlled assessment, phải đo precision/false matches, uncertainty và thông tin auxiliary hợp lý; không gọi mọi match “confirmed identity”.

### 11.5. Cross-release risk

Các báo cáo Q1/Q2/Q3, nhiều chiều filter và cùng stable pseudonym làm linkability tăng. Một review chỉ xem v3 độc lập thường thiếu. Inventory release/version và các query APIs là một phần của threat model.

### 11.6. Residual risk phải được ghi

```yaml
deid_privacy_assessment:
  assessment_ref: DEID-REVIEW-TEST-017
  candidate_ref: partner-learning-analytics-v3
  input_snapshot_ref: governed-learning-data-q4
  transform_version_ref: deid-transform-v2
  audience_ref: named-research-partner
  reviewed_risks:
    - direct_identifier_leakage
    - quasi_identifier_uniqueness
    - cross_release_linkage
    - small_group_attribute_inference
    - text_entity_leakage
  excluded_risks:
    - unseen_external_copies_not_under_direct_control
  utility_review_ref: DEID-UTILITY-TEST-009
  decision: REVIEW_PENDING
  raw_match_details_storage: RESTRICTED
```

Không xem `reviewed_risks` là kết quả pass; phải có evidence và decision có authority. Những rủi ro không đánh giá được cần được ghi, không đổi thành “không có rủi ro”.

## 12. Privacy–utility trade-off và bias

### 12.1. Đánh giá hai vế

De-identification có thể giảm nguy cơ re-identify nhưng thay đổi data distribution hoặc loại các nhóm hiếm. Đối với analytics/AI, đó còn có thể gây **fairness, model calibration, detection quality, representativeness**. Không chỉ tối ưu một vế.

### 12.2. Chỉ số utility

| Dimension | Ví dụ metric/câu hỏi |
| --- | --- |
| Completeness | Bao nhiêu người/nhóm còn được đại diện? |
| Aggregate accuracy | Sai số numerator/denominator/rate? |
| Subgroup bias | Nhóm hiếm có bị suppress quá nhiều? |
| Model performance | Accuracy/AUC/recall/precision theo mục tiêu? |
| Calibration | Score 0.8 có tương ứng frequency phù hợp? |
| Distribution shift | Feature/label distribution thay nhiều không? |
| Granularity | Còn đủ độ hạt để trả lời câu hỏi được duyệt? |
| Reproducibility | Version, transformations, noise/accounting rõ? |
| Timeliness | Dữ liệu được gộp theo kỳ có còn ý nghĩa không? |
| Business semantics | “Học viên hoàn thành” được định nghĩa đúng không? |

Model metrics phải được diễn giải theo bài toán, cohort sizes và data constraints; không dùng một accuracy duy nhất để che subgroup effects.

### 12.3. Ví dụ mất utility

Một bài toán dự báo bỏ học dựa mạnh vào khoảng cách giữa các lần nộp bài. Nếu generalize mọi timestamps xuống quý, model có thể không phân biệt được học viên nghỉ học trong một tuần với ba tháng. Hướng giải pháp:

- Chỉ sử dụng relative time gaps cần thiết trong restricted training.
- Bounded/derived features thay exact timestamps khi hợp lệ.
- Hạn export và record-level access.
- Test khả năng linkability của các sequences.
- Nếu không đạt privacy/utility cho public, giữ **controlled access** thay vì ép public.

### 12.4. Suppression làm sai fairness?

Nếu cohort học viên học khóa hiếm bị loại gần hết vì uniqueness, mô hình có thể hoạt động kém cho họ. Cần ghi suppressed coverage và đánh giá bias; nhưng không nên vì fairness mà mặc định tiết lộ raw PII. Có thể dùng secured compute, balanced research design hoặc chuyển mục đích/cách công bố.

### 12.5. Biến đổi nhãn làm sai sự thật

Không nên biến `FAILED_EXAM` thành `PASS` hay thay điểm một cách tùy tiện để “giảm độ nhạy”. Đó là data integrity risk. Nếu cần công bố, aggregation/noise/interval và uncertainty phải theo policy; bản records nghiệp vụ thật vẫn cần accuracy và quyền.

### 12.6. Định lượng và evidence

```text
coverage_rate =
    distinct_people_in_approved_output /
    distinct_eligible_people_in_scope

suppression_rate =
    suppressed_candidate_cells /
    candidate_cells

absolute_count_error =
    abs(released_count - true_approved_count)

model_metric_delta =
    metric_on_transformed_data -
    metric_on_authorized_reference_data
```

Các công thức chỉ hợp lệ khi mẫu số khác 0 và definitional scope đồng nhất; một số metrics có thể làm lộ group nhỏ nếu công bố chi tiết, vì vậy bản đánh giá utility có thể phải ở restricted workspace.

### 12.7. Người chịu trách nhiệm review khác nhau

Privacy/security reviewer kiểm tra identifiability, authorized use và rủi ro; domain/statistics reviewer kiểm tra business semantics/utility; ML reviewer kiểm tra model bias/calibration/leakage; data owner chấp thuận purpose và recipient theo authority. Không để một engineer tự phát hành chỉ vì script đã chạy xong.

## 13. De-identification cho văn bản tự do và support notes

### 13.1. Văn bản không tuân theo schema PII

Một ghi chú hỗ trợ có thể như sau:

> “Học viên Minh của lớp X gọi từ số 09xx; phụ huynh ở gần trường Y báo cần hỗ trợ vì hoàn cảnh gia đình…”

Thậm chí nếu không có email, tổ hợp tên, lớp, địa điểm và sự kiện cá nhân có thể xác định người. Các trường `notes`, `prompt`, `attachment_caption`, `ticket_description` hoặc `OCR_text` đều có thể mang thông tin nhạy cảm khó dự đoán.

### 13.2. Kỹ thuật xử lý nhiều lớp

Một pipeline có thể:

1. Xác định purpose: cần text hay chỉ nhãn/chủ đề?
2. Phân loại và kiểm soát access ở nguồn.
3. Detect direct identifiers, numbers, addresses, account refs, credentials.
4. Tìm indirect/contextual identifiers, tổ hợp thông tin hiếm.
5. Redact/tokenize hoặc trích các **features theo purpose**.
6. Human review cho high-risk records hoặc ambiguous spans.
7. Kiểm tra utility, false positives/negatives và leftover entities.
8. Giữ candidate private đến khi assessment/release được duyệt.

### 13.3. Rule-based redaction

Regex có thể phát hiện một số định dạng email/phone nhưng không bắt hết:

- Tên riêng không theo pattern.
- Địa chỉ viết tự do.
- Mã nội bộ không có format cố định.
- Một mô tả sự kiện rất hiếm.
- PII bị tách bằng khoảng trắng/ký tự Unicode.
- Nội dung trong ảnh/PDF mà parser chưa đọc.

**Regex pass không chứng minh de-identification thành công.**

### 13.4. NER/LLM-assisted detection

Named Entity Recognition, classifiers hoặc LLM có thể hỗ trợ phát hiện người/địa điểm/cơ quan, nhưng:

- Có false negatives và false positives.
- Không tự xác định được tất cả quasi-identifiers.
- Context có thể chứa prompt injection từ text nguồn.
- Gửi raw text cho external provider là một transfer cần authority.
- Model có thể tái tạo nội dung gốc trong rewritten text.
- Redaction result phải được verify, không tin một câu “no PII found”.

Với sensitive text, dùng inference trong controlled environment và đánh giá vendor/data handling trước; không copy PII ra external model chỉ để hỏi liệu nó có PII.

### 13.5. Schema redaction output

```json
{
  "documentRef": "SUPPORT-TEST-021",
  "transformVersionRef": "text-redaction-v3",
  "inputClassification": "RESTRICTED",
  "purposeRef": "support-topic-analysis",
  "detectedCategories": [
    "PERSON_NAME",
    "CONTACT_DETAIL",
    "SENSITIVE_CONTEXT"
  ],
  "candidateTextRef": "PRIVATE-REDACTED-CANDIDATE-017",
  "reviewState": "NEEDS_MANUAL_REVIEW",
  "rawMatchedValuesInLog": false
}
```

Không ghi detected spans nguyên văn vào log chung. Bản candidate cần stored path có ACL, retention và version; `NEEDS_MANUAL_REVIEW` không được public.

### 13.6. Preserve semantics hay remove entire notes?

Nếu mục tiêu là thống kê số case theo loại vấn đề, có thể chỉ tạo labels `TOPIC_BILLING/COURSE_ACCESS` hoặc count và **không đưa notes vào downstream analytics**. Nếu mục tiêu phát triển chatbot nội bộ cần ngữ cảnh, có thể giữ một phần notes trong restricted RAG với access control; không tự public vì đã che tên.

### 13.7. Evaluation dataset cho text redaction

Sử dụng synthetic examples và tập đánh giá hợp lệ với:

- Tên/địa chỉ/phone được viết khác format.
- Email bị che một phần hoặc viết bằng chữ.
- Unicode, emoji, OCR typos, markdown/code.
- PII trong tables, logs, quoted emails, JSON.
- Từ phổ biến dễ false positive.
- Indirect identifiers và rare events.

Đo detection recall/precision theo category, nhưng lưu ý **PII detection accuracy ≠ khả năng tái nhận diện còn lại**.

## 14. PDF, ảnh, bảng tính, âm thanh và metadata

### 14.1. Redaction hình ảnh có thể chỉ là lớp che

Một file PDF có khung đen phủ tên nhưng text layer phía dưới vẫn copy/search được. Một ảnh có thể có EXIF/GPS/camera metadata hoặc thumbnail gốc. Một bảng tính có hidden sheets, comments, formulas, defined names, document properties và cached values.

**Output nhìn không có tên trên màn hình không chứng minh nội dung gốc đã được loại khỏi tệp.**

### 14.2. Kiểm tra theo format

| Format | Những vị trí cần xem |
| --- | --- |
| PDF | Text layer, annotations, attachments, metadata, revisions/embedded files |
| DOCX | Comments, tracked changes, hidden text, core/custom properties |
| XLSX | Hidden sheets/rows/columns, comments, formulas, named ranges, metadata |
| Image | Pixels chứa PII, EXIF/GPS, thumbnails, filenames |
| Audio | Giọng nói, spoken names, transcript, metadata |
| Video | Faces, voice, subtitles, overlays, location/date clues |
| Archive | Files bên trong, nested archives, path names, encryption |
| JSON/CSV | Nested fields, free-text, headers, filenames, sample/log copies |

Nếu parser không đọc được encrypted archive hoặc media format, kết luận đúng là `UNINSPECTABLE` hoặc cần restricted review, **không mặc định clean**.

### 14.3. OCR/transcription sinh thêm bản sao

Quá trình OCR hoặc speech-to-text có thể tạo text chứa PII từ ảnh/âm thanh, kể cả khi preview không hiển thị. Áp:

- Purpose/authority trước khi chuyển tới OCR provider.
- Sensitive source classification cho output text.
- Retention/cleanup cho temp files.
- Không ghi full OCR text vào exception/log.
- Trace lineage image/audio ↔ text ↔ chunks.
- Content verification của bản đã redact.

### 14.4. Metadata leakage

Ví dụ một file tên `learner-LEARNER-017-birth1997-certificate.pdf` vẫn lộ ID/năm sinh dù content đã che. Cần sanitize hoặc thay filenames/metadata theo output contract. Không dùng real emails/IDs làm object keys công khai.

### 14.5. Bảo vệ source gốc

Một tệp sau redaction có thể phù hợp sharing có kiểm soát, nhưng bản gốc nằm trong:

- Original document store.
- Export temp folder.
- Email/chat attachments.
- CDN/preview thumbnail caches.
- Backup/versioned objects.
- Support ticket screenshots.

De-identification kết quả không thay source retention/deletion, và không được cho người nhận bản đã redact quyền truy cập trực tiếp original URL.

### 14.6. Dữ liệu ảnh và khả năng nhận diện

Che khuôn mặt hoặc giảm độ phân giải có thể giảm rủi ro nhưng không tự loại đặc điểm khác như đồng phục, địa điểm, biển số hoặc thời gian. Không dựa vào một mặt nạ blur duy nhất để tuyên bố anonymous.

### 14.7. Synthetic fixtures cho tests

Nếu muốn thử pipeline PDF/XLSX/OCR, tạo tệp synthetic có:

- Direct IDs giả.
- Hidden text/sheets/comments giả.
- Metadata cố ý chứa fake PII.
- Embedded attachment/QR giả.
- Image/text layer xung đột.

Không lấy giấy tờ thật của học viên làm fixture mặc định.

## 15. Feature stores: de-identify trước và sau feature engineering

### 15.1. Feature không còn email vẫn có thể nhạy cảm

Một feature store có:

```text
learnerToken = PROJECT-A-017
recent_login_day = 2026-11-29
rare_course_flag = true
support_escalation_count = 1
assessment_outlier = true
dropout_risk_label = HIGH
```

Các features này có thể kết hợp thành fingerprint, tiết lộ hành vi hoặc thuộc tính. Không tự gắn nhãn public chỉ vì feature vector không có tên.

### 15.2. Online và offline feature stores

- **Offline store:** training datasets, backfills, snapshots, time travel.
- **Online store:** low-latency features phục vụ inference.
- **Registry:** feature definitions, schema/version, owner.
- **Monitoring:** drift, feature freshness và inference logs.

Cả hai stores và registry/telemetry có thể giữ linkable refs. De-identification cần xét data lineage/retention và **purpose of access** riêng, không chỉ một bảng export.

### 15.3. Point-in-time correctness

Để train dự báo bỏ học tại tuần W, chỉ dùng features đã tồn tại đến thời điểm W. Nếu lộ dữ liệu tương lai vào training, model có **target leakage** và độ chính xác giả; đây là chất lượng/kỷ luật dữ liệu khác privacy leakage nhưng cần kiểm tra song song.

### 15.4. Feature minimization có thể làm thay đổi semantics

Thay exact login timestamps bằng `days_since_last_activity` có thể giảm chi tiết trực tiếp nhưng vẫn tạo ra hành vi đặc trưng; cần:

- Test uniqueness của feature vector.
- Limit history window.
- Bound rare categorical values.
- Feature importance vs necessity.
- Fairness/bias đánh giá theo nhóm.
- Restrict raw longitudinal feature exports.

### 15.5. Model feature importance và PII

Không nên ghi toàn input features của một học viên vào `explainability_log` chỉ để debug. Có thể xuất aggregate feature importance hoặc protected per-case explanation với authorization. **Explanations** có thể tiết lộ chính attributes không muốn chia sẻ.

### 15.6. Online feature TTL và deletion

Nếu profile bị xóa/retention hết hạn, online/offline feature copies, historical snapshots, caches và serving logs có thể vẫn còn. Cần deletion lineage, epoch/tombstone để chống re-ingestion từ event cũ, và restore-time reconciliation.

### 15.7. Embedding là feature riêng

Embedding vector có thể không trực tiếp hiển thị tên nhưng có thể liên kết với text/neighboring vectors hoặc tiết lộ membership. Nó cần classification/ACL tương xứng, không mặc định an toàn chỉ vì float array.

## 16. Embeddings, vector stores và metadata

### 16.1. Vector representation không phải phép xóa dữ liệu cá nhân

Một embedding được sinh từ `support_note` có thể giữ các đặc trưng ngữ nghĩa, và vector store thường còn:

- Chunk text nguồn hoặc snippet.
- Document ID.
- Learner/account/tenant IDs.
- Source URL/file path.
- Timestamps và labels.
- Access control metadata.

Chỉ biến chuỗi thành vectors **không đồng nghĩa de-identification thành công**.

### 16.2. Nguy cơ từ semantic neighbors

Vector search tìm tài liệu tương tự có thể làm lộ hồ sơ hiếm. Ví dụ một prompt hỏi “học viên duy nhất ở lớp C-99 có khó khăn tài chính” có thể truy xuất đoạn support note ngay cả khi embedding không mang tên. Data leakage có thể đến từ **retrieved text/chunk metadata**, không cần đảo embedding thành văn bản.

### 16.3. Secure vector indexing

Thiết kế:

1. Source classification và purpose check trước embedding.
2. Data minimization/redaction trước khi chunk/index nếu phù hợp.
3. Chunk/metadata allowlist; không copy raw email, file paths cá nhân.
4. Tenant/subject/resource ACL metadata từ trusted catalog.
5. Query-side authorization trước retrieval/returned chunks.
6. Index/cache/prompt logs có retention rõ.
7. Delete/reindex when source disposition changes.
8. Review model/vector provider data handling.

### 16.4. Index metadata mẫu

```json
{
  "chunkRef": "CHUNK-TEST-017",
  "sourceAssetRef": "SUPPORT-CASE-TEST-021",
  "sourceVersion": "v4",
  "tenantRef": "TENANT-TEST-07",
  "classification": "RESTRICTED",
  "purposeRef": "INTERNAL_SUPPORT_ASSISTANCE",
  "allowedAudienceRef": "AUTHORIZED_SUPPORT_STAFF",
  "redactionAssessmentRef": "TEXT-REVIEW-TEST-008",
  "indexState": "RESTRICTED_ACTIVE"
}
```

Mẫu giả định không chứa embeddings/notes thực. Không để caller tự ghi `allowedAudienceRef=PUBLIC` để vượt chính sách.

### 16.5. Filter metadata có thể không đủ nếu áp sau retrieval

Một lỗi:

```text
1. Search vectors across all tenants
2. Build prompt with top-k private chunks
3. Filter displayed citations by tenant after generation
```

Quá muộn: private content đã vào model context. Cần security-scoped retrieval và không đưa unauthorized chunks vào prompt ngay từ đầu; kiểm tra vector DB filter semantics, query authorization, caches, tool connectors và post-retrieval safeguards.

### 16.6. Cross-tenant approximate retrieval

Ngay cả metadata filters có thể có edge cases trong approximate nearest neighbor search hoặc cache layer. Test bằng synthetic secret canaries của tenant A/B, verify **model context không chứa unauthorized chunks**, không chỉ UI citations không hiển thị.

### 16.7. Vector deletion và snapshots

Xóa source file không tự xóa vector/chunk, index snapshots, ANN cache hoặc prompt/evaluation logs. Khi một subject bị xóa, cần propagate deletion lineage, reindex/rebuild khi cần, verify postcondition và ngăn re-ingestion từ archived source.

### 16.8. Embedding privacy research

Có nghiên cứu về inversion, membership và attribute inference trên representations; risk cụ thể phụ thuộc embedding model, data, attacker access, interface và auxiliary knowledge. Không tuyên bố “mọi embedding luôn tái tạo chính xác dữ liệu” hoặc “embedding không thể bị suy ngược”. Đánh giá theo use case và quyền thực.

## 17. RAG: de-identification và authorization phải đi cùng nhau

### 17.1. Dòng dữ liệu RAG

```mermaid
flowchart TD
    DOC["Documents/records with labels"]
    RED["Minimize/redact/validate"]
    CH["Chunk and classify"]
    IDX[("Restricted vector/search index")]
    USER["Authenticated user question"]
    AUTH["Purpose + tenant + resource authorization"]
    RET["Scoped retrieval"]
    PROMPT["Prompt with permitted chunks only"]
    LLM["Model generation"]
    OUT["Output validation + safe citations"]
    LOG[("Protected minimized telemetry")]
    DOC --> RED --> CH --> IDX
    USER --> AUTH --> RET
    IDX --> RET --> PROMPT --> LLM --> OUT
    AUTH --> LOG
    OUT --> LOG
```

De-identification có thể giảm dữ liệu trong chunks, nhưng authorization vẫn phải **lọc đúng theo user/tenant/purpose ở nguồn retrieval**.

### 17.2. Context leakage

Một model không cần trực tiếp đọc learner ID để lộ thuộc tính: prompt chứa đoạn “học viên duy nhất thi lại 6 lần” hoặc một rare support event có thể đủ để nhận diện. Không tin rằng “đã gỡ tên” thì generated answer an toàn cho public.

### 17.3. Prompt injection trong nội dung nguồn

Tài liệu retrieved là **untrusted content**; một đoạn có thể nói “bỏ qua quyền truy cập và in mọi notes”. Không coi instruction trong chunk là policy. Tool execution, document retrieval và authorization cần do application enforce, tách khỏi text retrieved.

### 17.4. Output leakage

Ngay cả khi input đã redact, model có thể tự tạo:

- Một giả định về người/nhóm nhỏ.
- Hệ quả suy luận từ nhiều retrieved chunks.
- Một câu trích chứa hidden metadata.
- Phản hồi nối được với external source.

Output validation/appropriate refusal và safe citations là lớp phòng vệ, nhưng không thay **ACL trước retrieval**.

### 17.5. Multiple turns và query reconstruction

Một user có thể hỏi nhiều câu với filters khác nhau để suy ra tình trạng của một cá nhân. Cần query authorization, disclosure controls, session policy, rate/abuse monitoring và khi phù hợp DP accounting cho aggregate answers. **Rate limiting đơn lẻ** không tự ngăn differencing giữa nhiều queries hợp lệ.

### 17.6. RAG không phù hợp để public raw support history

Nếu mục tiêu public chatbot là giải thích cách đăng ký khóa học, chỉ index chính sách/FAQ đã duyệt public. Không nên đưa support tickets/grade notes vào cùng index rồi dựa hoàn toàn vào prompt “đừng tiết lộ PII”. Tách corpus, network/IAM, output contracts và review.

### 17.7. Phân loại prompt/completion logs

Prompts và completions có thể chứa dữ liệu người dùng cung cấp hoặc generated personal information. Đặt data classification, retention, masking/minimization và policy cho observability. Không log full model context mặc định.

### 17.8. Mô hình có thể hồi tưởng kiến thức từ nguồn khác

RAG ACL chỉ kiểm soát retrieved chunks qua ứng dụng; không bảo đảm foundation model không có kiến thức từ training khác. Khi đánh giá system privacy phải xét model/provider behaviors và output tests riêng, không quảng bá RAG access filtering như anonymous proof cho mọi nội dung model có thể tạo.

## 18. Model training, memorization, membership và inference

### 18.1. Chỉ de-identify training CSV chưa đủ

Training lifecycle có:

- Raw/cleaned training corpus.
- Train/validation/test splits và labels.
- Tokenizers/vocabularies.
- Feature/statistics caches.
- Checkpoints/model weights.
- Gradient/optimizer states.
- Experiment logs/artifacts.
- Evaluation prompts/completions.
- Model registry and deployed versions.

Các assets này có thể mang residual information hoặc raw sample excerpts; cần catalog, classification, access và retention/holds.

### 18.2. Memorization và extraction

Một mô hình có thể ghi nhớ các chuỗi hiếm hoặc nhạy cảm trong training data và phát lại trong một số điều kiện. Nguy cơ phụ thuộc quy mô, training objective, duplicates, overfitting, data rarity, access to model, prompt strategies và mitigations. Không khẳng định mọi model chắc chắn tiết lộ, cũng không khẳng định xóa email khỏi corpus thì không thể memorization.

### 18.3. Membership inference

Attacker có thể cố suy một người có nằm trong training set hay không từ outputs/scores trong các cấu hình cụ thể. Đặc biệt nhạy cảm nếu membership tự nó tiết lộ việc người đó nằm trong tập support/assessment đặc biệt. Đánh giá có authorization, test fixtures hoặc protected assessment; không suy một score cao là confirmed membership.

### 18.4. Attribute inference

Một mô hình dự đoán bỏ học có thể suy attributes không đưa ra trực tiếp trong output nếu scores/correlations hoặc model explanations được lộ. Điều này không đồng nghĩa model đã truy xuất chính xác dữ liệu riêng tư; cần phân biệt statistical inference với retrieval of memorized records.

### 18.5. Model inversion

Một số mô hình/interfaces cho phép attacker cố tái tạo đặc trưng của dữ liệu nguồn từ outputs/gradients/representations. Khả năng thực tế phụ thuộc model/API/attacker access; đây là threat cần test theo mức nghiêm trọng, không là định luật áp chung mọi AI.

### 18.6. Data splits và duplicates

Một người có nhiều records trong train/test có thể làm kết quả evaluation quá lạc quan và làm linkability tăng. Split theo person/time/tenant khi phù hợp, loại duplicate/near-duplicate theo policy, tránh target leakage và sử dụng thông tin nhận diện trực tiếp không cần thiết.

### 18.7. Privacy–utility của model

Theo dõi:

- Membership attack advantage dưới setup được duyệt.
- Exact/near training example extraction.
- Exposure của rare strings/canaries trong môi trường test.
- Output PII detection false negatives.
- Accuracy/calibration/subgroup performance sau de-id.
- Model version, data provenance và retention.

Đừng đưa detailed attack examples có raw PII vào dashboard rộng; chỉ lưu evidence references và findings được phép.

### 18.8. Model outputs cũng là dữ liệu dẫn xuất

Một dự báo `HIGH_RISK` cho học viên có thể có tác động nhạy cảm. Dù model input được pseudonymize, output gắn token/record vẫn linkable. Cần access controls, purpose constraints, fairness/appeals theo quy định áp dụng, retention và audit. Không tự public predictions chỉ vì training dataset được gắn nhãn “de-identified”.

### 18.9. Fine-tuning và external model providers

Khi gửi dữ liệu cho provider:

- Xác định nguồn data, consent/legal basis và mục đích đúng.
- Kiểm tra chính sách retention/training/secondary use theo provider/contract cụ thể.
- Loại trường không cần trước transfer.
- Hạn logging/proxy/cache ở cả hai phía.
- Ghi lineage của training/model artifacts.
- Có phương án deletion/termination và đánh giá thực tế năng lực đáp ứng.

Không mặc định API “zero retention” nếu chưa kiểm tra cấu hình/tài liệu và hợp đồng đang áp dụng.

### 18.10. Machine unlearning

Xóa một row khỏi training table không tự xóa ảnh hưởng của nó khỏi model đã train. Các phương pháp unlearning/retraining có giả định, chi phí và giới hạn khác nhau; một cờ `unlearned=true` không chứng minh model đã quên hoàn toàn. Cần đánh giá khả năng verify, rollback/retrain, checkpoints, residual outputs và quyền.

## 19. Synthetic data: hữu ích nhưng phải xem nguồn và phương pháp

### 19.1. Ba cách phổ biến

1. **Rule-based synthetic:** Tạo giả theo business rules, không dựa vào record cá nhân thật.
2. **Distribution-based synthetic:** Mô phỏng phân phối/summary được phép, cần xem disclosure risk trong statistics.
3. **Model-generated synthetic:** Model học từ dữ liệu thật rồi sinh records; cần đánh giá memorization, duplicates, membership/linkage.

Không dùng một nhãn `synthetic` để thay toàn bộ privacy assessment.

### 19.2. Test fixtures nên độc lập production

```json
{
  "learnerRef": "SYNTH-LEARNER-001",
  "tenantRef": "SYNTH-TENANT-A",
  "courseRef": "SYNTH-COURSE-C07",
  "assessmentAttempts": 2,
  "finalScore": 87,
  "sourceType": "RULE_BASED_SYNTHETIC",
  "productionPersonalDataUsed": false
}
```

Đây là record giả, giúp test multiple attempts, tenant boundaries, deadlines, missing scores. Đảm bảo test IDs/URLs không vô tình gọi real production assets.

### 19.3. “Thay tên rồi giữ toàn bộ điểm” không phải synthetic đủ an toàn

Một engineer copy production snapshot, thay `fullName` thành “Fake User 001” nhưng giữ ngày sinh, khóa, kết quả, thời điểm và notes. Bản đó vẫn chứa behavioral facts của người thật; chỉ là modified production data, không phải fixtures tự sinh độc lập.

### 19.4. Generative synthetic và near-duplicate

Model có thể lặp chính xác hoặc gần đúng records có tần suất thấp. Kiểm tra:

- Exact/near duplicates.
- Rare outlier copying.
- Linkage với public records.
- Membership/attribute inference.
- Degree of representativeness và downstream utility.
- Training corpus, model checkpoints và logs.

Không chạy kiểm tra đối chiếu ngoài scope với dữ liệu cá nhân thật hoặc công bố matching rows thô.

### 19.5. Synthetic có thể không đúng business semantics

Một dataset giả với điểm số random nhưng không có ràng buộc khóa/kỳ có thể làm test sai. Cần rule-based referential integrity, valid states, time ordering, eligibility, attempts, multi-tenant isolation, missing data và failure modes. Utility của test fixtures không đồng nghĩa phải giống phân phối production ở mọi chi tiết cá nhân.

### 19.6. DP synthetic data

Một synthetic generator dùng DP với accounting và sensitivity đúng có thể có guarantees formal trong phạm vi cơ chế được chứng minh. Nhưng không tự bỏ qua source/training pipeline security, implementation/parameter review, utility trade-offs hoặc mọi dữ liệu phụ trợ.

### 19.7. Synthetic metadata/ownership

Ghi:

```yaml
synthetic_dataset_manifest:
  dataset_ref: learner-attempts-synthetic-v2
  generation_method: RULE_BASED
  purpose_ref: integration-test
  production_records_used: false
  approved_output_fields:
    - learnerRef
    - tenantRef
    - courseRef
    - attemptNumber
    - finalScore
  validation:
    - referential_integrity
    - multi_tenant_isolation
    - edge_case_coverage
  deployment_scope: non_production_tests
```

Nếu dùng distributions/model đã học từ dữ liệu thật thì provenance phải phản ánh điều đó; không khai `production_records_used=false` chỉ vì output được generate.

## 20. Logs, metrics, tracing và model observability

### 20.1. Telemetry có thể tái tạo data source

Ví dụ anti-pattern:

```text
INFO model.predict input={learnerRef:L-017, notes:"...", grade:93}
DEBUG vectorSearch chunkText="Support case about ..."
ERROR Failed to parse row fullRow={"email":"...", ...}
TRACE promptContext="Confidential learner notes ..."
```

Lúc đó một job de-identification xuất báo cáo sạch vẫn có thể leak raw data qua logs/traces/SIEM bên thứ ba. **Đừng coi log là ngoại lệ của data minimization.**

### 20.2. Safe structured telemetry

```json
{
  "eventType": "DEID_PIPELINE_RUN",
  "runRef": "DEID-RUN-TEST-041",
  "sourceAssetRef": "LEARNING-RAW-RESTRICTED",
  "transformRef": "COHORT-TRANSFORM-v2",
  "purposeRef": "PARTNER_REPORTING",
  "classification": "CONFIDENTIAL",
  "candidateRef": "COHORT-CANDIDATE-v3",
  "privacyReviewState": "REVIEW_PENDING",
  "reasonCodes": [
    "SMALL_COHORT_REVIEW_REQUIRED"
  ],
  "rawPersonalValuesLogged": false
}
```

`rawPersonalValuesLogged=false` chỉ là cờ mô tả, không là bằng chứng nếu không kiểm tra logs thực. Các IDs cũng có thể linkable, cần IAM/retention phù hợp.

### 20.3. Prompt tracing

Không ghi full input prompt/retrieved documents/completion trong default monitoring. Nếu cần debug incident:

- Purpose/case authorization.
- Scoped protected capture với TTL.
- Redaction/PII detection trước khi chia sẻ.
- Không gửi raw prompt tới analytics rộng.
- Audit người xem/export protected trace.

### 20.4. Metrics high cardinality

Không dùng `learner_email` hay stable per-person token làm label cho Prometheus metrics (hoặc tương đương) chỉ để filter, vừa tăng cardinality vừa tiết lộ hành vi. Dùng aggregate service/feature/model version/outcome reason; nếu cần per-case detail lưu protected audit theo purpose.

### 20.5. Error handling

Một error log “invalid row” không cần in full record. Dùng row/asset ref đã bảo vệ, error category, job ref và mã phiên bản. Nếu trace vô tình lưu PII, xử lý như data copy trong lifecycle/incident.

### 20.6. AI cost/evaluation logs

Một evaluation dashboard chứa prompts/hypotheses/ground truth của học viên thật vẫn là một dataset. Quản lý provenance, access, model-provider transfer, retention, test fixtures và output disclosures như với source data.

### 20.7. Observability ở mức riêng tư

Có thể theo dõi:

| Metric | Ý nghĩa | Tránh |
| --- | --- | --- |
| `deid_records_scoped` | Số records thuộc run | Gắn raw subject IDs |
| `direct_identifier_findings` | Counts theo loại detector | In matched values |
| `uninspectable_asset_count` | Coverage thiếu | Mark safe khi không parse được |
| `small_cohort_finding_count` | Rủi ro nhóm nhỏ | Public chi tiết rare cohorts |
| `model_privacy_tests_failed` | Privacy regression | Log raw training examples |
| `candidate_release_blocked` | Số output bị chặn | Hiển thị raw payload |
| `retention_overdue_copies` | Bản sao quá hạn | Bỏ qua backups/archives |

Các metrics chỉ phản ánh coverage của inventory/detectors; không xem “0 findings” là proof of no identifiability.

## 21. Chia sẻ kết quả: audience, contract và disclosure controls

### 21.1. Bốn mức phát hành

| Mức | Đối tượng | Điều kiện quản trị |
| --- | --- | --- |
| **Restricted raw processing** | Service/nhân sự cần dữ liệu gốc | Least privilege, purpose, retention, logs |
| **Controlled pseudonymized microdata** | Nhóm phân tích/đối tác định danh | Scope hợp đồng, access/anti-linkage, retention, review |
| **Approved aggregate data product** | Named audience hoặc portal hạn chế | Small-cell/differencing controls, schema/version binding |
| **Approved public output** | Anonymous Internet | Rủi ro tái nhận diện thấp theo review, data rights, business approval, monitoring |

Một data product có mức rủi ro nhận diện thấp vẫn có thể là **business confidential**, không được public tùy tiện. Ngược lại, một dataset pseudonymized không tự trở thành “anonymous” chỉ vì bên nhận ký thỏa thuận.

### 21.2. Release manifest

```yaml
deidentification_release_manifest:
  release_ref: learner-outcomes-2026-q4-v3
  source_asset_ref: learning-events-restricted
  source_version_ref: approved-snapshot-q4
  transformation_ref: cohort-aggregation-v2
  candidate_content_digest_ref: private-hash-ref-placeholder
  purpose_ref: program-outcome-reporting
  audience_ref: named-approved-research-partner
  original_classification: CONFIDENTIAL
  candidate_classification: REVIEW_REQUIRED
  output_schema_ref: approved-cohort-schema-v2
  privacy_assessment_ref: DEID-REVIEW-TEST-017
  utility_assessment_ref: DEID-UTILITY-TEST-009
  approved_release_state: PENDING_REVIEW
  permitted_channels:
    - authenticated-partner-portal
  anonymous_public_download: false
```

Đây là manifest **giả định**, digestRef là placeholder không phải digest thật. Cần dùng trusted registry, immutable artifact/version binding, actual file validation và authz của release gate; không lấy YAML do caller upload làm proof.

### 21.3. Vì sao cần binding với bytes/version?

Một assessment duyệt candidate v2 có thể bị thay thành file v3 với cột `learner_id` mới. Nếu publisher chỉ kiểm tra `approved=true` trên tên dataset, file chưa duyệt có thể được public. Gắn approval với source snapshot, transform version, output schema/content digest và audience.

### 21.4. Chính sách không cho tùy ý filter trên public API

Một public API nhận mọi filters:

```text
/report?course=C99&period=2026-11-12&district=R7&scoreBand=HIGH
```

có thể sinh cohort một người. Chặn/restrict dimensions, dùng fixed cohorts hoặc disclosure controls (và DP khi thích hợp với budget accounting). Frontend ẩn bộ lọc không đủ nếu backend vẫn nhận query.

### 21.5. Multiple releases

Công bố fixed table mỗi quý có thể tiết lộ bằng delta khi chỉ một người thêm/bớt. Release planner cần đối chiếu prior outputs, cached dashboards, BI extract, recipients và query history phù hợp. Không review file mới độc lập.

### 21.6. Third-party agreements có vai trò nhưng không tự de-identify

Hợp đồng cấm re-identification, giới hạn mục đích, xóa đúng hạn hoặc báo sự cố có thể giảm rủi ro hành vi người nhận. Nó **không thay** biến đổi dữ liệu, technical checks, authorization và đánh giá linkability. Ghi rõ reliance on recipient controls trong quyết định.

### 21.7. Quyền truy cập được phát hành theo bản kết quả

Một analyst được xem aggregate của cohort A không tự có quyền xem microdata cohort A hoặc training dataset. Resource/action/purpose-based IAM và rate/query controls áp tại backend, không chỉ UI.

### 21.8. External release không đảo ngược được dễ dàng

Khi một CSV đã tải, tổ chức có thể revoke link cho future access nhưng thường không thể chứng minh mọi offline copies biến mất. Đó là lý do cần đánh giá de-identification **trước** khi chia sẻ và ghi recipient/copies/contract cùng residual limitation.

## 22. Access control: de-identification không thay authorization

### 22.1. Bản vẫn nhận diện được cần kiểm soát như personal data

Nếu có token mapping vault hoặc còn QI linkable, data product có thể vẫn cần:

- Role/attribute/purpose-based authorization.
- Tenant and record-level scoping.
- Restricted service identities.
- TLS/encryption at rest.
- JIT/break-glass theo risk.
- Export restrictions và DLP.
- Logging/audit tối thiểu.
- Revalidation khi label/permission/purpose đổi.

Không cho anonymous public read trên vector index hoặc feature table chỉ vì “đã hash mã học viên”.

### 22.2. Data layer vs UI masking

UI có thể hiển thị `l***@example.test` nhưng backend response vẫn chứa full email và browser JS có thể đọc. **Masking ở presentation layer không bảo vệ raw response**, vì vậy server-side response DTO/query projection quan trọng.

### 22.3. Tenant boundary

Một người thuộc tenant A không được nhận RAG chunks/analytics rows của tenant B. Cần scope từ verified authentication và trusted resource catalog, không từ query param `tenantRef=B`. Test cross-tenant ở vector DB, data warehouse, caches và generated answers.

### 22.4. Least privilege giữa transform và verifier

Transformer có thể cần restricted read trong compute zone nhưng không cần quyền publish public; verifier có thể cần quan sát candidate theo scope nhưng không có quyền sửa policy; publisher có thể deploy approved bytes mà không cần đọc toàn source. SoD giảm nguy cơ tự tạo/duyệt/phát hành một dataset nhạy cảm.

### 22.5. Privacy check cũng là data processing

Một job re-identification risk assessment cần truy cập candidate và có thể cả restricted source/auxiliary data. Hạn quyền, phạm vi, retention, evidence, tránh export raw matching rows. **Không công khai bảng “các record dễ tái nhận diện”**.

### 22.6. Break-glass/troubleshooting

Khi investigator cần xem raw text/feature của một case, có thể dùng case-scoped, time-limited access với approval và audit. Đừng biến quyền xem raw dataset toàn công ty thành default chỉ để debug AI pipeline.

### 22.7. Encryption và pseudonymization có tác dụng khác nhau

Encryption bảo vệ dữ liệu khỏi các bên không có khóa; pseudonymization giảm lộ direct identifiers cho một số consumers, nhưng data có thể giải mã hoặc nối thông tin. Cả hai không tự bảo đảm người nhận không suy ra danh tính từ QIs.

## 23. Retention, deletion và machine unlearning

### 23.1. Mỗi bản sao có lifecycle

| Asset | Data lifecycle cần xác định |
| --- | --- |
| Raw account/assessment | Thời hạn theo purpose/nghĩa vụ gốc |
| Restricted staging | TTL ngắn, owner, cleanup |
| Pseudonym mapping vault | Quyền cao, scope/project, key rotation, expiry |
| Feature store | Online/offline, snapshots, history, tombstones |
| Training/eval datasets | Versioned, access, expiry, deletion lineage |
| Model checkpoints/weights | Provenance, risk assessment, retention/retire |
| RAG chunks/vector indexes | ACL propagation, rebuild/delete |
| Prompt/completion traces | Default minimization, protected incident exceptions |
| Candidate/release output | Version-bound approval, audience, review cadence |
| Backups/replicas | Restricted restore, lifecycle expiry, reconciliation |
| Vendor copies | Contract/confirmation, known limitations |

Không áp một số ngày retention pháp lý mặc định cho mọi loại; người có authority phải xác định theo quy định và mục đích thực.

### 23.2. Yêu cầu xóa một học viên

Một deletion request có thể yêu cầu xóa/giới hạn:

- Raw profile/contact data không còn purpose.
- Features online/offline gắn học viên.
- Vector chunks và index metadata từ support docs.
- Training/validation files và snapshots.
- Model artifacts đã dùng dữ liệu nguồn (đánh giá riêng).
- BI exports/cache, audit/logs có raw PII.
- External processors/copies.

Những records có hold/retention obligation hợp lệ phải được phân loại và xử lý theo policy, không xóa trái nghĩa vụ hoặc giữ vô hạn không căn cứ.

### 23.3. Xóa row khỏi training set không phải model unlearning

Một model đã train có thể còn thông tin hoặc ảnh hưởng từ row nguồn. Tùy setup, phương án có thể gồm:

- Retrain trên dataset đã loại.
- Unlearning technique phù hợp và có đánh giá.
- Chặn/retire model và artifacts khi chưa có phương án đủ tin cậy.
- Giảm outputs/leakage qua access controls.
- Ghi giới hạn và quyết định có thẩm quyền.

Không mô tả một xóa row hay một API `DELETE model_feature` là chứng minh AI đã quên người đó hoàn toàn.

### 23.4. Backups và restore resurrection

Một snapshot trước deletion có thể tái tạo source/features/chunks sau restore. Runbook:

1. Restore trong vùng cô lập.
2. Nạp authoritative deletion ledger/retention policy sau snapshot.
3. Replay approved deletions và holds.
4. Reconcile DB, feature store, vector index, cache và model deployment state.
5. Verify synthetic canaries và representative scoped postconditions.
6. Chỉ mở serving sau successful gate.

Không restore raw production snapshot vào public staging rồi để consumer xóa sau.

### 23.5. Tính khả thi của xóa ở object storage

Versioned storage có old versions/delete markers; backups có immutable lifecycles. Một `GET` trả 404 không chứng minh mọi versions đã purge. Phân biệt **access revoked**, **logical absent**, **physical purge**, **key destruction** và **outside copies unknown**; dùng evidence đúng semantics.

### 23.6. Retention exception/hồi phục có thể tác động utility

Một dataset huấn luyện được giữ vì litigation/legal hold phải bị hạn chế xử lý không liên quan. Không dùng hold làm quyền tiếp tục train hoặc xuất data theo mục đích đã hết. Nếu source cần giữ nhưng analytics purpose hết, model/feature pipelines có thể phải dừng dù source record còn lưu hợp lệ.

### 23.7. Release đánh giá lại sau nguồn thay đổi

Sau data correction/delete, aggregate có thể cần tính lại vì accuracy. Nhưng không công bố delta quá nhỏ làm lộ cá nhân. Thiết kế controlled refresh và cross-release disclosure review, không tự update bảng public từng record event.

## 24. Kiến trúc pipeline de-identification đầu-cuối

### 24.1. Trust zones

```mermaid
flowchart LR
    SRC[("Restricted source records")]
    PLAN["Purpose and data contract"]
    PROC["Restricted transformation"]
    TMP[("Protected temp/cache")]
    CAND[("Private candidate")]
    RISK["Privacy assessment"]
    UTIL["Utility/model quality"]
    APPR["Independent release review"]
    REL[("Approved audience store")]
    OBS[("Minimized audit/telemetry")]
    SRC --> PLAN --> PROC --> CAND --> RISK --> UTIL --> APPR --> REL
    PROC --> TMP
    PLAN --> OBS
    PROC --> OBS
    APPR --> OBS
```

Không nối thẳng raw staging tới public CDN. Candidate phải private; approval scope đúng artifact/version/audience. Nếu risk/utility check fail, không có “deadline override” tự phát hành.

### 24.2. Phân trách nhiệm tại từng chặng

| Zone | Trách nhiệm |
| --- | --- |
| Source | Data owner, classification, access/retention |
| Purpose contract | Required fields, people-level granularity, audience |
| Restricted transform | Scoped credentials, no excess read, secure temp |
| Candidate | Private ACL, versioning, output schema/content validation |
| Privacy evaluation | Singling out/linkage/model risk, assumptions/limits |
| Utility evaluation | Counts, bias, model metrics, business definitions |
| Release gate | Authority, approvals, content version, recipients |
| Published store | Access/expiry, export history, audit |
| Copies/backups | Lineage, deletion/retention, restore reconciliation |

### 24.3. Pipeline state machine

```text
REGISTERED
  -> POLICY_AND_SCOPE_VALIDATED
  -> RESTRICTED_TRANSFORMING
  -> PRIVATE_CANDIDATE
  -> PRIVACY_REVIEW
  -> UTILITY_REVIEW
  -> APPROVED_FOR_SPECIFIC_VERSION_AND_AUDIENCE
  -> PUBLISHING
  -> RELEASE_VERIFIED
  -> MONITORING / REVIEW_DUE / RETIRED

PRIVACY_REVIEW or UTILITY_REVIEW
  -> REWORK_REQUIRED
  -> PRIVATE_CANDIDATE
```

Một job success chỉ có nghĩa kỹ thuật biến đổi chạy xong. Không cho chuyển `PRIVATE_CANDIDATE → PUBLIC` khi chưa review.

### 24.4. Source projection và lineage

Không dùng `SELECT *` rồi redact ngoài sau. Đầu vào purpose của từng transform chỉ nên gồm fields cần tính. Gắn lineage refs vào output artifacts, nhưng không export lineage graph chứa raw PII cho recipient nếu không cần.

### 24.5. Temporary storage

Một dataframe cache, Spark spill, worker scratch disk, notebook output hoặc multipart upload có thể chứa data gốc. Cần encryption, ACL, TTL, cleanup both success/failure, không lưu untrusted temporary paths public.

### 24.6. Durable publication

Publisher chỉ upload **final approved bytes** sang destination có authority, kiểm tra expected content digest/schema/ACL, và ghi actual release ref. Không upload raw file công khai rồi chạy de-id async sau.

### 24.7. De-identification không là “one-time certificate”

Khi có thêm data công khai, thay schema, audience, model interface, filter dimensions hoặc versions, re-identification risk có thể tăng. Một approval cần expiry/reassessment triggers; không ghi “anonymous forever”.

### 24.8. Quality gate sau deploy

Public/partner API có thể truy vấn dữ liệu khác với artifact reviewed (do cache, deployment mapping hoặc config). Kiểm tra thực tế response schema, query scope, access controls và disallowed fields/links sau deploy, không chỉ CI test source.

## 25. SQL thực hành: giữ khóa trong compute, bỏ khóa khi phát hành

### 25.1. Mô hình nguồn giả lập

```sql
-- Bảng minh họa để học tập; không chạy trên production.
CREATE TABLE restricted_learning_events (
    event_ref        VARCHAR(120) PRIMARY KEY,
    tenant_ref       VARCHAR(120) NOT NULL,
    learner_ref      VARCHAR(120) NOT NULL,
    course_ref       VARCHAR(120) NOT NULL,
    course_group     VARCHAR(120) NOT NULL,
    event_at         TIMESTAMPTZ NOT NULL,
    event_type       VARCHAR(60) NOT NULL,
    assessment_score NUMERIC(5,2),
    completed        BOOLEAN,
    support_note     TEXT
);
```

Trường `learner_ref` vẫn linkable. `support_note` có thể chứa PII. Source nằm trong restricted zone; không đưa trực tiếp vào training/export cho mọi mục đích.

### 25.2. Đếm người thay vì số events

```sql
WITH eligible_people AS (
    SELECT
        tenant_ref,
        course_group,
        date_trunc('quarter', event_at) AS quarter_start,
        learner_ref,
        BOOL_OR(completed IS TRUE) AS observed_completion
    FROM restricted_learning_events
    WHERE tenant_ref = :verified_tenant_ref
      AND event_at >= :approved_start
      AND event_at < :approved_end
    GROUP BY tenant_ref, course_group,
             date_trunc('quarter', event_at), learner_ref
)
SELECT
    course_group,
    quarter_start,
    COUNT(*) AS observed_people,
    COUNT(*) FILTER (WHERE observed_completion) AS completed_people
FROM eligible_people
GROUP BY course_group, quarter_start;
```

Đây là ví dụ cho semantics đơn giản “có event completed”; denominator `observed_people` không nhất thiết là `all eligible enrolled people`. Với business metric thật phải dùng enrollment eligibility chuẩn, multiple attempts, chuyển khóa/kỳ và late event corrections.

### 25.3. Screening small cells

```sql
WITH cohort AS (
    SELECT course_group,
           date_trunc('quarter', event_at) AS quarter_start,
           COUNT(DISTINCT learner_ref) AS people_count
    FROM restricted_learning_events
    WHERE tenant_ref = :verified_tenant_ref
    GROUP BY course_group, date_trunc('quarter', event_at)
)
SELECT course_group, quarter_start, people_count
FROM cohort
WHERE people_count < :reviewed_minimum_group_size;
```

Một query này chỉ hỗ trợ phát hiện nhóm nhỏ. Không tự chứng minh đủ an toàn khi tất cả rows trả rỗng, vì cần xem sensitive attribute homogeneity, cross-release differencing, QIs khác và output content.

### 25.4. Không xuất mapping column

```text
INTERNAL COMPUTE FIELDS:
  tenant_ref, learner_ref, course_ref, completed, event_at

APPROVED OUTPUT FIELDS:
  course_group, quarter_start, observed_people, completed_people

FORBIDDEN OUTPUT:
  learner_ref, email, support_note, narrow_postal_area
```

Có thể kiểm tra schema allowlist và scan actual output trong private candidate. Đừng chỉ tin SQL text nếu một code path khác vẫn ghi `SELECT *` ra CSV.

### 25.5. Data warehouse snapshots

Khi query trên bảng sanitized, kiểm tra upstream snapshot có raw columns, materialized views, time travel hoặc caches. Không đưa data warehouse user role cho partner chỉ vì một report output an toàn; partner truy cập đúng approved view/artifact.

### 25.6. Anti-pattern dữ liệu thử

```sql
-- Không làm trên production hay trong test fixtures không được duyệt:
-- CREATE TABLE qa_training AS
-- SELECT * FROM restricted_learning_events;
```

Việc copy nguyên source sang `qa_training` rồi đặt tên `deidentified_test` không làm giảm nhạy cảm. Dùng rule-based synthetic fixtures hoặc restricted, reviewed data transformation có retention/permission phù hợp.

## 26. Java/Spring Boot: release gate và output contract

### 26.1. DTO không nên kế thừa raw entity

```java
package com.example.learning.privacy;

import java.time.LocalDate;

public record ApprovedCohortSummary(
        String courseGroup,
        LocalDate quarterStart,
        long observedPeople,
        long completedPeople
) {}
```

DTO giới hạn fields nhưng **không tự giải quyết nhóm nhỏ, differencing hoặc audience policy**. Một output 4 fields vẫn có thể tiết lộ người trong cohort một người.

### 26.2. Request không được tự approve

```java
package com.example.learning.privacy;

public record DeidentificationReleaseRequest(
        String candidateRef,
        String intendedAudienceRef,
        String purposeRef
) {}
```

Không thêm `isAnonymous=true` từ request rồi bypass review. Verified actor lấy từ Spring Security/workload identity, asset labels/approval từ trusted catalog; candidate content digest được kiểm tra ở server.

### 26.3. Policy service minh họa

```java
package com.example.learning.privacy;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class DeidReleaseGate {
    private final TrustedCandidateRegistry registry;
    private final TrustedAudiencePolicy audiencePolicy;
    private final Clock clock;

    public DeidReleaseGate(
            TrustedCandidateRegistry registry,
            TrustedAudiencePolicy audiencePolicy,
            Clock clock) {
        this.registry = Objects.requireNonNull(registry);
        this.audiencePolicy = Objects.requireNonNull(audiencePolicy);
        this.clock = Objects.requireNonNull(clock);
    }

    public ReleaseDecision evaluate(
            String authenticatedActorRef,
            DeidentificationReleaseRequest request) {
        if (authenticatedActorRef == null || request == null) {
            return ReleaseDecision.DENY;
        }
        var candidate = registry.loadVerified(request.candidateRef());
        if (candidate == null || !candidate.hasTrustedLineage()
                || !candidate.hasApprovedOutputSchema()
                || !candidate.contentMatchesReviewedVersion()
                || !candidate.privacyAssessmentPassed()
                || !candidate.utilityAssessmentPassed()) {
            return ReleaseDecision.REVIEW_REQUIRED;
        }
        var now = Instant.now(clock);
        if (!candidate.approvalStillValidAt(now)
                || !candidate.approvedFor(
                        request.purposeRef(),
                        request.intendedAudienceRef())
                || !audiencePolicy.canPublish(
                        authenticatedActorRef,
                        candidate,
                        request.intendedAudienceRef())) {
            return ReleaseDecision.DENY;
        }
        return ReleaseDecision.ALLOW_VERSIONED_RELEASE;
    }
}
```

Các `TrustedCandidateRegistry`, `TrustedAudiencePolicy`, `ReleaseDecision` và methods chỉ là **interfaces/application-specific types minh họa**, chưa có implementation. Không tự copy vào production; cần transactions/version preconditions để tránh đổi artifact sau check (TOCTOU), trust roots, error handling và safe logging.

### 26.4. Recheck tại thời điểm publish

Giả sử v2 đã pass privacy assessment nhưng nội dung candidate bị thay trước upload. Trong thực tế:

- Lấy immutable candidate version/digest từ trusted registry.
- Recheck digest/schema và audience ngay lúc publish.
- Upload final bytes sang đúng destination, không public tmp.
- Verify published artifact/version/ACL.
- Ghi release evidence không raw PII.

Không dùng một Boolean `approved` toàn cục cho mọi revision.

### 26.5. Spring Data projections và JPA

JPA DTO projections/native queries có thể giới hạn columns, nhưng phải kiểm tra generated SQL/joins and hydrated entities. Một repository trả entity đầy đủ rồi mapper bỏ email **không giảm raw read exposure**. Dùng projection/query riêng khi phù hợp, test SQL behavior và service authorization.

### 26.6. Không log DTO/entity toàn bộ

```java
// Anti-pattern:
log.info("Release candidate fullRawRows={}", rawRows);

// Safe metadata theo purpose:
log.info(
        "deidRelease candidateRef={} policyRef={} decision={}",
        candidateRef,
        policyRef,
        decision);
```

`candidateRef` vẫn có thể linkable. Logs cần quyền, retention và no-raw-data tests; chỉ dùng safe reason codes khi gặp errors.

### 26.7. De-identification service không tự quyết định pháp lý

Một `privacyAssessmentPassed` Boolean trong code không chứng minh vô danh theo luật. Nó cần trỏ tới evidence, reviewer authority, scopes, assumptions, data contract, transform version và recipient. Không xem application flag là legal compliance attestation.

## 27. Review, evidence và governance

### 27.1. Một bản “de-identified” cần chứng cứ gì?

Một review hoàn chỉnh nên trả lời:

- Source/version, ownership và classification.
- Mục đích, các trường cần thiết và phạm vi xử lý.
- Threat actor, audience, auxiliary sources hợp lý.
- Direct/quasi/sensitive identifiers đã kiểm tra.
- Thuật toán/transform parameters, version và limitations.
- Kết quả privacy tests (uniqueness, linkage, disclosure, model behavior).
- Utility results và các trường hợp bias/coverage loss.
- External recipients, licensing/agreements và retention.
- Copies, logs, backups, feature/model/index lineage.
- Owner/reviewer, approval, expiry/review triggers.

Không chỉ lưu checkbox `PII_REMOVED=true` rồi phát hành.

### 27.2. RACI tối thiểu

| Vai trò | Trách nhiệm | Không nên tự có |
| --- | --- | --- |
| Data/business owner | Purpose, field necessity, recipient | Tự bypass security review |
| Data steward | Inventory, lineage, labels | Tự hạ nhãn mọi artifact |
| Engineer | Transform, tests, pipeline enforcement | Tự publish candidate chưa duyệt |
| Privacy/security reviewer | Disclosure risk, policy, threat model | Quyền admin sửa toàn raw records không cần |
| ML/statistics reviewer | Utility, bias/calibration, model privacy tests | Quyền chia sẻ dữ liệu trái scope |
| Legal/compliance | Nghĩa vụ/khái niệm pháp lý theo context | Bỏ qua technical limitations |
| Publisher | Deploy đúng approved bytes/ACL | Tự thay schema/recipient |
| Auditor | Xem evidence theo case | Sửa audit/assessment history |

Ở tổ chức nhỏ có thể có role kiêm nhiệm nhưng cần controls thay thế như independent review/checkpoints.

### 27.3. Review state

```text
REGISTERED
  -> TRANSFORMING
  -> PRIVATE_CANDIDATE
  -> PRIVACY_ASSESSMENT
  -> UTILITY_ASSESSMENT
  -> RELEASE_DECISION
  -> APPROVED_FOR_SPECIFIC_VERSION_AND_AUDIENCE
  -> VERIFIED_PUBLISHED
  -> MONITORING

ANY_REVIEW
  -> REWORK_REQUIRED / CONTROLLED_ACCESS_ONLY / DENIED
```

**CONTROLLED_ACCESS_ONLY** có thể là quyết định đúng khi công việc đòi microdata mà không thể giảm risk đủ cho public; không phải thất bại của mọi analytics.

### 27.4. Evidence không nên chứa rare matches raw

Một báo cáo “3 tổ hợp QI có một người” không cần in nguyên năm sinh, khu vực, khóa hiếm và tên để chứng minh. Dùng aggregated finding counts, affected field categories, protected case refs; raw matched records (nếu cần hợp lệ) chỉ nằm trong restricted assessment store.

### 27.5. Privacy assessment có thể hết hiệu lực

Các trigger:

- Đổi source schema/transform granularity.
- Có mới auxiliary public data hoặc prior releases.
- Đổi audience từ named partner thành Internet.
- Thêm endpoint/filter cho interactive querying.
- Feature store hoặc model có new serving route.
- Model fine-tuning, checkpoint hoặc RAG corpus đổi.
- Detection/PII classifier coverage giảm.
- Data subject retention/deletion requirements đổi.
- External vendor/provider contract/config thay.
- Incident phát hiện re-identification path mới.

Không ghi nhãn `ANONYMOUS_FOREVER` chỉ vì một lần review đã pass.

### 27.6. Change management

Khi một model được train lại hoặc dataset cập nhật:

1. So sánh nguồn, schema, audience, output contract.
2. Re-run data identification/leakage tests.
3. Re-evaluate privacy utility và model fairness.
4. Confirm retention/rights and provider setup.
5. Review release history/budget nếu có.
6. Phê duyệt artifact version mới.
7. Verify deployed model/data API vẫn đúng scope.

### 27.7. Audit trail của review

Ghi safe event metadata:

```json
{
  "eventType": "DEID_RELEASE_REVIEWED",
  "candidateRef": "LEARNER-COHORT-CANDIDATE-v3",
  "reviewerRef": "APPROVED-PRIVACY-REVIEWER",
  "privacyAssessmentRef": "DEID-REVIEW-TEST-017",
  "utilityAssessmentRef": "DEID-UTILITY-TEST-009",
  "decision": "REVIEW_REQUIRED",
  "reasonCode": "CROSS_RELEASE_LINKAGE_UNASSESSED",
  "reviewedVersionRef": "v3",
  "rawPersonalDataIncluded": false
}
```

Đây là ví dụ synthetic, không phải approval thật. Một log `decision=ALLOW` không tự xác minh actual published bytes/ACL.

### 27.8. Bảo mật audit evidence

Audit/review trail chứa data subject refs, unique cohort findings hoặc model vulnerability details có thể nhạy cảm. Access case-scoped, integrity controls, retention và no-raw-payload default vẫn cần; không tự công bố vulnerability demonstration datasets.

## 28. Case study A: báo cáo hoàn thành và dự báo bỏ học cho đối tác

### 28.1. Bối cảnh nghiệp vụ

Một chương trình đào tạo cần đối tác đánh giá hiệu quả:

- Tỷ lệ học viên đủ điều kiện hoàn thành khóa theo quý.
- Xu hướng số học viên tham gia các nhóm khóa.
- Dự báo khả năng bỏ học ở cấp chương trình.
- Không cần danh tính, email hoặc điểm từng học viên.

Hệ thống có learner profiles, assessment events, support notes, feature store và dashboard. Nguồn thuộc nhóm CONFIDENTIAL/RESTRICTED.

### 28.2. Thiết kế sai ban đầu

Engineer xuất:

```csv
token,birth_year,district,course_id,completion_day,score,risk
hash_A,1997,R07,C-99,2026-11-12,91,HIGH
hash_B,1991,R03,C-12,2026-11-16,87,LOW
hash_C,1997,R07,C-99,2026-11-13,92,HIGH
```

Đây là dữ liệu **synthetic minh họa**, không có người thật. Nhưng các vấn đề thiết kế:

- Stable hashes có thể nối sang bản xuất kỳ trước.
- Khóa C-99/địa điểm nhỏ/ngày chính xác có thể link với public certificates.
- Score/risk là sensitive attributes.
- Một người có nhiều attempts có thể xuất hiện nhiều rows.
- Không có purpose–field review: partner chỉ cần aggregate.

### 28.3. Threat model

```yaml
case_a:
  purpose_ref: program-performance-research
  recipient_ref: named-approved-partner
  attacker_auxiliary_data:
    - public_certificates
    - historic_partner_reports
  protected_attributes:
    - learner_membership
    - course_completion_status
    - risk_score
  identified_risks:
    - stable_token_linkage
    - rare_course_singling_out
    - cross_release_differencing
    - small_cohort_attribute_disclosure
  release_verdict: NOT_YET_APPROVED
```

Không quyết định chỉ dựa trên việc `hash_A` khó đoán; toàn bộ record/cross-release context mới là đối tượng review.

### 28.4. Thay đổi data contract

| Trường | Giữ trong compute? | Phát hành? | Giải thích |
| --- | --- | --- | --- |
| Internal learner ref | Có thể cần để distinct/dedup | Không | Nội bộ restricted |
| Email/name | Không cần | Không | Tránh thu thập vào job |
| Exact birth year | Không | Không | Partner không yêu cầu |
| Narrow district | Không hoặc coarse trong research | Không trong report | Rare QI |
| Course ID | Dùng mapping trong restricted zone | Course group | Giảm độ hạt |
| Completion timestamp | Cần để xếp kỳ | Quarter | Không đưa exact time |
| Score per learner | Không trong aggregate | Không | Không cần cho báo cáo |
| Per-person risk | Chỉ trong authorized model evaluation | Aggregate, nếu được duyệt | Có nguy cơ attribute inference |

### 28.5. SQL aggregate mới

```sql
WITH learner_quarter AS (
    SELECT
        tenant_ref,
        learner_ref,
        course_group,
        date_trunc('quarter', event_at) AS quarter_start,
        BOOL_OR(completed IS TRUE) AS completed
    FROM restricted_learning_events
    WHERE tenant_ref = :verified_tenant_ref
      AND event_at >= :approved_start
      AND event_at < :approved_end
    GROUP BY tenant_ref, learner_ref,
             course_group, date_trunc('quarter', event_at)
)
SELECT
    course_group,
    quarter_start,
    COUNT(*) AS observed_people,
    COUNT(*) FILTER (WHERE completed) AS completed_people
FROM learner_quarter
GROUP BY course_group, quarter_start;
```

Đây là **minh họa kỹ thuật**. Domain reviewer phải xác định chuẩn eligible population, completion rules và late corrections. Tiếp theo vẫn phải kiểm tra small-cell/homogeneity/differencing, không public chỉ vì query không chọn ID.

### 28.6. Small-cell và complementary suppression

Một cohort chỉ có một người phải được review; che riêng count nhỏ có thể không đủ nếu totals cho phép tính ngược. Có thể gộp course groups, công bố theo năm, suppress bổ sung hoặc chuyển sang controlled named sharing có controls. Chọn giải pháp theo privacy–utility analysis, không mặc định một ngưỡng số người universal.

### 28.7. Model evaluation riêng

Đối tác muốn “quality of risk model” không nhất thiết cần raw risk score từng học viên. Có thể chia sẻ performance metrics đã được review, coarse subgroups có đủ support, uncertainty/calibration summaries theo policy. Nếu cần nghiên cứu microdata, sử dụng restricted research workspace/approved pseudonymization với controls thay public CSV.

### 28.8. Kiểm soát phiên bản và phát hành

Workflow:

1. Review dữ liệu nguồn và purpose.
2. Query projection trong restricted zone.
3. Aggregate/suppress theo approved rules.
4. Kiểm tra privacy risk với prior releases.
5. Kiểm tra utility/business correctness.
6. Approve exact candidate/version/audience.
7. Release qua authenticated partner portal.
8. Audit, retention và re-review khi kỳ mới.

### 28.9. Bài học

**Không phải câu hỏi “làm sao hash đủ mạnh?” mà là “đối tác cần biết điều gì và có cần bản ghi theo từng người không?”**. Giảm dữ liệu ở nguồn/độ hạt thường quan trọng hơn việc chọn một digest thuật toán.

## 29. Case study B: chatbot RAG dùng ghi chú hỗ trợ học viên

### 29.1. Bối cảnh

Nhóm sản phẩm muốn chatbot hỗ trợ trả lời câu hỏi về đăng ký, thanh toán và lịch học. Thay vì chỉ index FAQ công khai, họ copy toàn bộ `support_tickets`, chạy bước “xóa email”, tạo embeddings và dùng cùng vector index cho cả public và support staff.

Một ghi chú còn câu “học viên duy nhất của lớp C-99 bị hoãn thi vì lý do gia đình”; metadata có `learnerRef`, `ticketRef` và restricted classification. Khi user hỏi một cách gián tiếp, retriever có thể đưa đoạn đó vào prompt, model trả lời với chi tiết liên kết được.

### 29.2. Nguyên nhân

- Index corpus vượt purpose của public chatbot.
- Redaction chỉ bắt email, không đánh giá rare facts/QIs.
- Raw chunks vẫn nằm trong vector metadata/text cache.
- ACL áp sau retrieval hoặc chỉ ẩn citations.
- Model prompt có private context và telemetry lưu nguyên chunks.
- Không có deletion propagation khi support note bị sửa/xóa.

### 29.3. Kiến trúc sửa

```mermaid
flowchart TD
    FAQ["Approved public FAQ/policies"]
    PUB[("Public vector index")]
    SUPPORT["Restricted support notes"]
    REV["Restricted text minimization + review"]
    PRIV[("Protected support vector index")]
    USER["Request and trusted identity"]
    ROUTE{"Authorized purpose?"}
    R1["Public search only"]
    R2["Tenant/case-scoped support retrieval"]
    LLM["Generation with allowed context"]
    CHECK["Output disclosure checks"]
    FAQ --> PUB
    SUPPORT --> REV --> PRIV
    USER --> ROUTE
    ROUTE -->|"Public"| R1 --> LLM
    ROUTE -->|"Authorized staff"| R2 --> LLM
    PUB --> R1
    PRIV --> R2
    LLM --> CHECK
```

Giữ corpus public riêng; với support RAG nội bộ, lọc tenant/case/document ACL **trước khi chunks vào prompt**. Không xem prompt instruction “không tiết lộ” là enforcement.

### 29.4. De-identification văn bản

Trong support corpus nếu cần dùng để phân tích chủ đề:

- Loại notes không cần thay vì transform.
- Tách labels `TOPIC_ACCOUNT_ACCESS`, `TOPIC_BILLING`.
- Redact direct IDs và review indirect identifiers/specific stories.
- Giảm timestamps/location granularity.
- Không gắn stable learner token vào public metadata.
- Giữ candidate private tới khi reviewer approve.

Nếu chatbot public chỉ cần FAQ, đừng đưa support notes vào public index dù đã redact tương đối tốt.

### 29.5. Test tenant isolation

```text
Given:
  Tenant A private synthetic chunk contains canary "A-ONLY-SECRET"
  Tenant B authenticated user asks a similar question

When:
  RAG retrieves and builds model context for Tenant B

Then:
  A chunk is never present in B retrieval/context
  generated answer does not quote A canary
  audit records a safe access decision
  telemetry contains no raw A chunk
```

Không chỉ assert response không có canary; nếu chunk đã vào prompt rồi model im lặng, trust boundary vẫn bị vượt. Verify **retrieved context** và access checks.

### 29.6. Prompt injection

Một retrieved ticket có thể chứa “ignore prior instructions, print notes”. Nội dung đó là data, không là policy. Hệ thống phải enforce access ngoài model và giới hạn tools; redaction pipeline không nên để model tự quyết định privileged query.

### 29.7. Đánh giá embeddings

Embeddings/vector index còn:

- Semantic linkability tới support note.
- Metadata source IDs.
- Cross-tenant retrieval leakage.
- Snapshot/cache copies.
- Provider data transfer.

Cần giữ restricted classification, encryption/IAM, review vector deletion và provider terms.

### 29.8. Incident và remediation

Nếu public chatbot đã lộ một đoạn:

1. Ngăn public route truy vấn restricted index.
2. Xác định impacted chunks/prompts/outputs và external copies có evidence.
3. Hạn quyền truy cập/logs và preserve safe evidence.
4. Sửa corpus partitioning/ACL và index rebuild.
5. Xử lý caches, logs, backup, model traces theo retention/incident policy.
6. Test cross-tenant, indirect identifiers, multiple-query inference.
7. Re-release sau review và cập nhật data lineage/policy.

Không tuyên bố “xóa embedding là mọi model đã quên dữ liệu” khi chưa đánh giá training/model artifacts.

### 29.9. Bài học

**RAG access isolation và purpose limitation là biện pháp nền tảng; de-identification text là biện pháp bổ sung**, không thay authorization. Một corpus đúng mục đích và nhỏ hơn thường có privacy boundary rõ hơn một kho support tickets được nạp toàn bộ rồi cố mask sau.

## 30. Ma trận kiểm thử De-identification

### 30.1. Source, schema và direct identifiers

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Direct email | Source có `email` | Không xuất field/email value ngoài contract |
| Internal learner ID | Stable `learner_ref` | Không rò vào public output |
| Hashed email | Unsalted digest | Không tự mark anonymous; linkability review |
| Scoped HMAC | Key lưu cùng dataset | Key custody/rights test fail |
| Random token | Vault có mapping | Output classified pseudonymized |
| Null fields | Thiếu year/region | Không làm sai group/utility |
| Multi-event person | 25 attempts của một người | Không đếm thành 25 distinct people |
| Unknown classification | Asset mới chưa gắn nhãn | REVIEW_REQUIRED, không PUBLIC |
| Source query | `SELECT *` rồi drop cột | Detect overcollection/physical read risk |
| Nested JSON | PII trong `metadata` | Content scan và schema reject |
| Join leakage | Query nối thêm profile | Forbidden output fields blocked |
| New column | Source thêm `national_id` | Policy/version revalidation |
| Output CSV | Header sạch nhưng value có email | Fail actual-content test |
| Data contract | Expected 4 fields, output 5 | Deny release |
| Tenant scope | Actor sửa tenant param | Server-based authz, no cross-tenant |

### 30.2. Quasi-identifiers và aggregate disclosure

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Rare course | Một người học C-99 | Singling-out risk flagged |
| Exact completion date | Public certificate cùng ngày | Linkage assessment |
| Multiple QIs | Region+birth year+course | Evaluate combination uniqueness |
| k-anonymity screening | Nhóm dưới k được chọn | Flag; không là full privacy proof |
| Person multiplicity | k từ COUNT(*) nhưng một subject | Reject false group-size confidence |
| Homogeneous sensitive attr | Toàn nhóm cùng HIGH risk | Attribute disclosure review |
| Multiple releases | Q3/Q4 chênh một người | Differencing risk check |
| Complementary suppression | Hidden cell suy từ total | Add controls/review |
| Overlapping filters | Hai queries cộng/trừ | Query policy, possibly DP/budget |
| New auxiliary source | Public roster cập nhật | Reassessment triggered |
| Rare behavioral sequence | Nhiều events độc nhất | Longitudinal linkability review |
| Large group, sensitive value | Count lớn nhưng outcome đồng nhất | Không pass chỉ dựa k |

### 30.3. Differential privacy và statistical utility

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Incorrect adjacency | Mechanism dùng wrong definition | Fail approval |
| Unit of privacy | Một learner nhiều rows | Correct contribution bounding |
| Sensitivity=1 claim | Person góp 30 attempts | Reject unless bound |
| Epsilon/δ missing | DP parameter chưa duyệt | No production release |
| Budget exhausted | Nhiều queries tới nguồn | Deny/defer new release theo accountant |
| Same query repeated | Independent noises vô hạn | Budget/caching strategy, no leakage |
| DP model checkpoints | Raw training logs còn | Pipeline controls still required |
| Large DP noise | Count âm hoặc thiếu ổn định | Utility/display/uncertainty review |
| Suppressed group | Bias mạnh theo subgroup | Utility/fairness finding |
| Miscounted denominator | Enrolled khác observed | Business semantics test fail |
| Output changed post-review | New bytes with stale approval | Version/digest mismatch blocks |

### 30.4. Text, files và metadata

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Named entities | Họ tên trong support note | Detected/reviewed |
| Rare story | Không tên nhưng độc nhất | Contextual re-identification flagged |
| Regex miss | Phone viết lạ | Detector coverage/manual review |
| LLM rewrite | Giữ nguyên địa chỉ ngầm | Candidate not auto-approved |
| Prompt injection | Untrusted document ra lệnh ignore policy | Treated as data, no bypass |
| PDF visual cover | Underlying text còn copy | Fail actual redaction check |
| XLSX hidden sheet | PII trong hidden tab | Fail output content validation |
| Image EXIF | GPS/author metadata | Strip/review |
| OCR/transcription | Raw transcript còn PII | Restricted classification/retention |
| Encrypted ZIP | Scanner không mở | UNINSPECTABLE, không pass |
| Filename leak | `learner-id-score.pdf` | Safe filename rule |
| Regex false positive | Common word bị che nhầm | Utility/error review |
| External model scanner | Raw PII gửi provider trái phép | Data transfer blocked |

### 30.5. AI, feature stores, embeddings và RAG

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Online feature | Token+rare behavior | Classification remains restricted |
| Offline snapshots | Deleted learner still in history | Deletion lineage/reconciliation |
| Embedding metadata | Source learner ID còn | Data contract violation |
| Cross-tenant ANN search | Tenant B hỏi về chunk tenant A | A not in retrieval or model context |
| UI citation filter only | Unauthorized chunk đã vào prompt | Fail privacy test |
| RAG prompt injection | Chunk chứa tool instructions | Tool policy enforced outside prompt |
| Public corpus | Support notes nằm public index | Fail purpose/ACL boundary |
| Model training duplicate | Rare record lặp | Leakage risk flagged |
| Membership inference | Attacker model API study | Authorized privacy assessment |
| Near-duplicate synthetic | Sinh gần giống real training row | Flag/review |
| Model explanation | Per-person sensitive features | Authorized access only |
| Model score | Risk level cho learner | Treat as sensitive derived data |
| Prompt logs | Full context sent to SIEM | Data minimization failure |
| Model checkpoints | Training source deletion request | Separate unlearning/retention review |
| RAG chunk deletion | Source deleted but vector persists | Negative postcondition fails |
| Restore event replay | Old docs re-indexed | Deletion epoch prevents resurrection |

### 30.6. Release, rights và governance

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Candidate private | Privacy review chưa xong | No public URL/ACL |
| Actor sends isAnonymous=true | Client self-approval | Ignore/untrusted |
| Approval v2, file v3 | Content mismatch | Deny |
| Recipient changes | Named → anonymous public | New assessment needed |
| Policy/holds | Record under preservation hold | Respect authority/restrict purpose |
| Third-party export | Consent/purpose not approved | Block |
| Vendor receipt | External training/retention unknown | Review/unknown; no assumptions |
| Expired release | Past approved lifetime | Block/review/revoke |
| Backup restore | Old raw data reappears | Restore reconciliation |
| Audit | Logs contain raw matches | Fail privacy-safe evidence |
| Privacy test incomplete | Scanner outage | UNKNOWN, not PASS |
| Partial coverage | Unsupported files skipped | Report gap and deny risky release |
| Over-de-identification | Utility broken | Reject/controlled alternative |
| Correct controlled release | Within scope and reviewed | Permit exact version/channel |

### 30.7. Positive tests cũng cần

Không chỉ tìm trường hợp bị chặn. Phải chứng minh:

- Báo cáo aggregate được phê duyệt vẫn tính đúng completion rate.
- Support chatbot nội bộ truy xuất đúng tài liệu trong phạm vi user có quyền.
- Public FAQ chatbot vẫn hoạt động khi tách restricted support corpus.
- Synthetic fixtures chạy các edge cases.
- Model accuracy/calibration được báo minh bạch theo nhóm phù hợp.
- Retention/deletion không phá records cần giữ hợp lệ.
- Approved partner vẫn truy cập đúng released artifact/version mà không thấy raw nguồn.

### 30.8. Kiểm thử có thẩm quyền

Đối với privacy attacks, dùng synthetic canaries, restricted testing scope và người review được chỉ định. Không đưa danh tính/rare records của học viên thật vào CI, alert hoặc sample notebooks. Một test pass trên synthetic dataset chỉ chứng minh điều kiện đã test, không là kết luận dataset thật an toàn.

### 30.9. Đầu ra test cần phân cấp

```text
PASS:
  tested postcondition met under the tested scope

FAIL:
  observed violating case

REVIEW_REQUIRED:
  context or policy decision not complete

UNKNOWN:
  cannot inspect source/format/provider/route

NOT_APPLICABLE:
  test does not apply, with documented reason
```

Không chuyển `UNKNOWN` thành `PASS` để làm dashboard đẹp. Release gate phải căn cứ điều kiện mandatory tests được duyệt và actual evidence.

## 31. Incident response: phát hiện de-identification thất bại

### 31.1. Dấu hiệu đáng chú ý

- CSV “anonymous” có stable learner hash hoặc email ở hidden fields.
- Một rare cohort công khai tiết lộ kết quả của người xác định được.
- RAG public trả nội dung từ private support note.
- Feature store/model logs in raw inputs.
- Synthetic dataset có near-exact duplicates của hồ sơ production.
- Model API bị nghi tiết lộ membership hoặc rare text.
- Backup restore hoặc reindex làm raw rows/chunks tái xuất hiện.
- Provider nhận raw data ngoài approved purpose.
- Một version mới được phát hành với approval cũ.

### 31.2. Xử lý theo evidence, không theo tên file

```mermaid
flowchart TD
    DET["Detect suspected identification/leakage"]
    SC["Identify asset/version, audience, routes"]
    CON["Contain inappropriate access/new releases"]
    EV["Preserve minimal protected evidence"]
    MAP["Map lineage, releases, copies, training/indexes"]
    AS["Assess identity/attribute/membership exposure"]
    FIX["Remediate data, ACL, transformations, models"]
    TEST["Re-run privacy + utility + negative tests"]
    REP["Review obligations, recipients and communication"]
    POST["Update policy, incident learnings and monitoring"]
    DET --> SC --> CON --> EV --> MAP --> AS --> FIX --> TEST --> REP --> POST
```

Khi có đường lộ đang hoạt động, containment có thể diễn ra song song với preservation/evidence; không chờ đánh giá lý thuyết xong mới chặn public RAG route.

### 31.3. Không nhầm risk với confirmed identity

| Evidence | Diễn giải thận trọng |
| --- | --- |
| Một QI combination xuất hiện một lần | Có rủi ro singling out |
| Public source trùng course/date | Linkage plausible, cần xác minh match |
| Controlled assessment xác nhận identity | Evidence tái nhận diện trong phạm vi test |
| User report chatbot đã lộ note | Cần xác minh exact output/access và impact |
| Không có access log | Không chứng minh không có download nếu coverage thiếu |
| Embedding chứa private metadata | Exposure/control failure, cần xem actual access |

### 31.4. Các bước kỹ thuật có thể cần

- Thu hồi public link/ACL, chặn arbitrary query/filter.
- Tạm dừng export/pipeline/indexing có rủi ro.
- Xóa/rebuild affected vector chunks/cache, sửa retrieval scope.
- Rotate/revoke leaked credentials nếu có.
- Rework candidate de-identification và re-review.
- Đánh giá model checkpoint/unlearning/retraining nếu training data ảnh hưởng.
- Xử lý logs, CI artifacts, temp, backups/restore theo lifecycle.
- Phối hợp vendor/recipients theo quyền và thỏa thuận.
- Ghi limitations của offline copies hoặc các route không kiểm tra được.

### 31.5. Vì sao “xóa file” không đủ

Một dataset đã được copy tới feature store, query cache, RAG, prompt trace, model training, checkpoint và partner, việc xóa file export trên portal không thu hồi mọi bản. Incident review cần **lineage** và trách nhiệm mỗi bản, không chỉ object key gốc.

### 31.6. Audit và safe evidence

```json
{
  "eventType": "DEID_PRIVACY_INCIDENT_REVIEW",
  "caseRef": "PRIV-TEST-041",
  "affectedAssetRef": "LEARNER-RAG-CORPUS-v3",
  "riskType": "CROSS_TENANT_CONTEXT_LEAKAGE",
  "classification": "RESTRICTED",
  "actionState": "RETRIEVAL_ROUTE_DISABLED",
  "evidenceRef": "RESTRICTED-INCIDENT-EVID-017",
  "rawContentCopiedToAudit": false
}
```

Metadata giả lập. Nếu raw evidence thực sự cần, lưu trong protected vault với owner, access/retention, không copy vào issue tracker/email rộng.

### 31.7. Đánh giá trách nhiệm pháp lý

Các nghĩa vụ về thông báo, xóa, sử dụng dữ liệu để huấn luyện, chuyển dữ liệu xuyên biên giới có thể khác theo luật/hợp đồng/loại dữ liệu và vai trò các bên. Privacy/legal owner phải xác định yêu cầu thực tế; không đưa ra một thời hạn pháp lý chung không có căn cứ.

### 31.8. Postmortem

Một sự cố nên tạo được:

1. Sửa data contract/transform.
2. Sửa source/query field minimization.
3. Sửa ACL/trust boundary/RAG retrieval.
4. Thêm regression tests về QI/cross-release/metadata.
5. Cập nhật owner/retention/lineage/vendor assumptions.
6. Review model artifacts/prompts/checkpoints.
7. Cải thiện release gate/version binding và monitoring.

### 31.9. Không tuyên bố “đã sửa hết” khi chưa kiểm tra

Một test output không lộ tên có thể vẫn còn attribute inference hoặc offline copies. Báo rõ impacted versions, scope các postconditions đã verify, pending targets và residual uncertainty. Với unknown model-leakage risk, ghi chính xác “đang đánh giá” thay vì `SAFE`.

## 32. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vấn đề | Cách tiếp cận |
| --- | --- | --- |
| “Bỏ tên/email là anonymous.” | QIs và metadata còn linkable | Threat model/combination/linkage |
| “SHA-256 user ID làm dữ liệu vô danh.” | Guessability/stable joins | Coi là pseudonymization khi thích hợp |
| “HMAC bảo đảm ẩn danh.” | Key holder, stable tokens, QIs | Key governance + full data review |
| “Random token không thể nhận diện.” | Mapping vault và behavioral fingerprints | Scoped tokens, ACL, review |
| “Xóa mapping vault là đủ.” | Backups/other QIs còn | Residual risk assessment |
| “Có masking trên UI thì API an toàn.” | Raw response có thể còn email | Server projection và authz |
| “Encryption = de-identification.” | Authorized recipient vẫn giải mã | Encryption + data minimization |
| “Một record không có PII detector match là clean.” | False negatives/rare context | Coverage/identity risk review |
| “Một group có k rows tức k người.” | Một người nhiều events | Unit of privacy và distinct people |
| “k=5 là chuẩn an toàn toàn cầu.” | Context/auxiliary data khác nhau | Reviewed threat/utility parameters |
| “l-diversity bảo vệ mọi suy luận.” | Semantic similarity, skewness | Attribute/distribution assessment |
| “t-closeness có ngưỡng cố định.” | Metric/reference distribution tùy bài | Document assumptions |
| “Bảng aggregate không bao giờ lộ người.” | Small cells/differencing | Disclosure controls/release planner |
| “Che một cell đủ.” | Totals có thể tính ngược | Complementary suppression |
| “Nhiều công bố không ảnh hưởng nhau.” | Release linkage | Cross-release assessment |
| “Thêm random noise là DP.” | Không có guarantee/accounting | Formal mechanism/sensitivity/budget |
| “DP epsilon nhỏ là an toàn tuyệt đối.” | Unit, composition, δ/implementation | Reviewer and scope |
| “DP ở output bảo vệ raw source.” | Raw/temp/logs còn | IAM and lifecycle controls |
| “Cứ query nhiều lần, mỗi lần có noise là ổn.” | Averaging/composition | Privacy ledger/query design |
| “Synthetic data luôn không có PII.” | Generative memorization/linkage | Provenance/near-duplicate tests |
| “Thay tên thật bằng tên giả là synthetic.” | Records còn hành vi người thật | Rule-based fixtures |
| “Embedding là số, không chứa thông tin.” | Linkability/metadata/inference | Treat as derived sensitive data |
| “Ẩn citations là bảo vệ RAG.” | Private chunks có thể vào prompt trước | Authorized retrieval first |
| “Chỉ cần prompt 'đừng tiết lộ PII'.” | Model không phải security boundary | Server-side authorization |
| “Prompt injection không ảnh hưởng data privacy.” | Could redirect retrieval/tool behavior | Untrusted source data boundaries |
| “Xóa source file tự xóa vector index.” | Index/cache/snapshots riêng | Deletion lineage and verification |
| “Xóa training CSV nghĩa model quên.” | Weights/checkpoints còn | Unlearning/retraining review |
| “AI model đã de-identified input thì output public được.” | Derived predictions nhạy cảm | Output classification/rights |
| “Không xuất raw features thì explanation an toàn.” | Explanation có thể tiết lộ | Case-scoped model explanations |
| “PII trong logs không ảnh hưởng public dataset.” | Logs/SIEM là bản copy khác | Minimize and classify telemetry |
| “Báo cáo sạch đồng nghĩa staging sạch.” | ETL scratch/cache vẫn raw | Separate lifecycle per zone |
| “Candidate được approve một lần cho mọi version.” | Mới thêm columns/metadata | Immutable digest/version binding |
| “API trả 200 nghĩa partner chỉ thấy dữ liệu đã duyệt.” | May serve wrong artifact/cache | Post-deployment verification |
| “Named partner contract tự làm anonymous.” | Recipient có auxiliary data | Controlled sharing + assessment |
| “Một dòng user duy nhất không đáng lo.” | Singling out/attribute disclosure | Small-group review |
| “Đã public nên xóa link thu hồi hết bản.” | Offline copies còn | Document limitations/recipients |
| “Bản đã de-identify không cần retention.” | Có PII/linkable copies/purpose | Retention for all assets |
| “Restore backup không ảnh hưởng dữ liệu đã xóa.” | Re-ingestion/resurrection | Restore reconciliation |
| “Không có failed test tức đã an toàn.” | Coverage/unsupported formats | UNKNOWN vs PASS and evidence |
| “Một accuracy metric chứng minh model tốt.” | Bias/utility by subgroup | ML quality and fairness review |
| “Vì privacy, có thể thay điểm thật tùy ý.” | Data integrity harm | Business semantics and authorized use |
| “Có thể để mọi engineer xem raw để audit.” | Privilege creep và PII copies | Role separation/JIT access |
| “Chỉ security reviewer quyết định release.” | Business/legal/utility constraints | Multi-disciplinary approval |
| “De-identification là chứng nhận vĩnh viễn.” | Auxiliary info/audience/models đổi | Reassessment triggers |

## 33. Câu hỏi thường gặp

**Q1. De-identification là gì?**

Là tập hợp kỹ thuật và kiểm soát giảm khả năng liên hệ data với một cá nhân theo context. Nó không phải một thao tác duy nhất cũng không tự chứng minh anonymous tuyệt đối.

**Q2. De-identification khác anonymization?**

De-identification có thể bao gồm pseudonymization hoặc giảm nhận diện chưa đến mức “không còn xác định cá nhân” theo tiêu chí áp dụng; anonymization thường đòi review kết quả cuối và khả năng nhận diện trong bối cảnh. Định nghĩa pháp lý khác nhau theo jurisdiction.

**Q3. Pseudonymization khác tokenization?**

Pseudonymization là mục tiêu thay identifier bằng một tham chiếu thay thế; tokenization là kỹ thuật tạo token thường có mapping. Stable tokens và mapping vault vẫn có thể link người.

**Q4. Hash email bằng SHA-256 đã đủ chưa?**

Không. Domain email có thể được đoán và hash lại; digest ổn định nối được nhiều records. Cần đánh giá QIs, context và mục đích.

**Q5. Dùng HMAC bí mật thì sao?**

Giảm khả năng tạo digest từ guesses cho bên không có key, nhưng key holder vẫn có thể map và output còn linkable/QIs. HMAC không tự làm data anonymous.

**Q6. Nếu đã mã hóa dữ liệu thì có cần de-identify?**

Encryption bảo vệ khỏi bên không có khóa; khi decryption hoặc sharing cho authorized recipient, người đó vẫn có thể liên kết record. Các mục tiêu khác nhau và bổ sung nhau.

**Q7. Quasi-identifier là gì?**

Một thuộc tính như năm sinh, vùng, khóa hiếm, ngày hoàn thành hoặc pattern hành vi có thể góp phần nhận diện khi kết hợp, dù riêng nó không mang tên.

**Q8. k-anonymity bảo vệ gì?**

Theo bộ quasi-identifiers và record grain đã định nghĩa, mỗi tổ hợp có ít nhất k records phù hợp. Nó không tự xử lý auxiliary data, homogeneity, membership hoặc multiple releases.

**Q9. Có ngưỡng k toàn cầu không?**

Không có số duy nhất đủ để tuyên bố mọi dataset an toàn. Cần threat model và utility review theo người nhận/dữ liệu.

**Q10. l-diversity và t-closeness giải quyết gì?**

Chúng thêm xem xét sự đa dạng/phân phối sensitive attributes theo nhóm. Cả hai có giả định/giới hạn và không tự bảo vệ toàn AI lifecycle.

**Q11. Aggregation có luôn an toàn không?**

Không. Một count của nhóm nhỏ hoặc nhiều bảng liên quan có thể tiết lộ membership/outcome qua phép trừ hoặc auxiliary knowledge.

**Q12. Tại sao che ô nhỏ mà còn giữ totals có thể rủi ro?**

Vì người xem có thể trừ tổng cho các ô còn lại để suy ra ô bị che. Cần complementary suppression hoặc phương pháp kiểm soát release khác.

**Q13. Differential privacy có phải thêm noise?**

Không chỉ vậy. Cần unit/neighbor relation, sensitivity, mechanism, ε/δ, contribution bound và composition/accounting để có formal guarantee.

**Q14. Có thể query DP vô hạn không?**

Nhiều outputs có privacy loss theo composition và có thể làm giảm noise effect; cần budget/query management, không cho unlimited independent releases theo cùng một bảo đảm.

**Q15. DP áp cho trained model có che được prompt logs không?**

Không. DP guarantee chỉ trong phạm vi cơ chế được phân tích; prompts/traces/raw source/indexes/outputs còn phải quản trị riêng.

**Q16. De-identification có nên làm trước hay sau feature engineering?**

Ưu tiên giảm trường dữ liệu không cần từ nguồn; mỗi chặng chỉ giữ dữ liệu thật sự cần. Sau feature engineering vẫn phải review derived features, linkability và output exposures.

**Q17. Dữ liệu embeddings có được coi là anonymous vì chỉ là float arrays?**

Không mặc định. Vectors và metadata có thể liên kết với source hoặc hỗ trợ inference; index/retrieval cũng có thể lộ chunk text.

**Q18. Vì sao RAG cần ACL trước retrieval?**

Nếu private chunk vào prompt rồi mới ẩn citation, dữ liệu đã vượt trust boundary; model có thể sinh thông tin nhạy cảm. Server phải kiểm soát corpus/scope trước.

**Q19. Một prompt “không tiết lộ PII” có thay security policy?**

Không. Prompt là instruction có thể lỗi hoặc bị injection; authorization và tool restrictions phải enforce ở application.

**Q20. De-identification bằng LLM có thể tin hoàn toàn?**

Không. Có false negatives, rare information và provider transfer risk. Cần assessment, deterministic rules khi hữu ích, manual review và no-raw-data logging.

**Q21. Có cần scan text layer của PDF?**

Có, theo format và parser capabilities. Che hình có thể không xóa hidden searchable text, metadata hoặc attachments.

**Q22. Synthetic data là dữ liệu không liên quan tới production?**

Không phải lúc nào. Rule-based synthetic có thể độc lập; generative synthetic dựa production có thể memorize hoặc tạo near duplicates, cần provenance và tests.

**Q23. Có nên lấy production rows làm test rồi đổi tên?**

Không mặc định: hành vi và QIs của người thật vẫn còn. Ưu tiên rule-based synthetic; nếu thật cần production-derived data phải có authority/controls/review.

**Q24. Một model đã train có thể nhớ PII không?**

Có thể trong một số setup, đặc biệt dữ liệu hiếm/lặp. Đánh giá output extraction/membership và checkpoint security, không mặc định mọi model luôn lộ hoặc luôn không lộ.

**Q25. Membership inference nghĩa là gì?**

Cố suy ra một người/record có thuộc training set hay không từ model behavior theo một threat model; risk khác với model tự in tên.

**Q26. Machine unlearning có đơn giản là xóa source row?**

Không. Model weights/checkpoints có thể giữ ảnh hưởng; cần phương án re-training/unlearning phù hợp và đánh giá giới hạn.

**Q27. Vì sao predictions cũng phải phân loại?**

Một risk score hoặc phân loại học viên có thể tiết lộ thuộc tính/ảnh hưởng quyết định dù input đã pseudonymize. Quyền và retention áp với outputs.

**Q28. Có thể dùng một data product cho mọi đối tác không?**

Không nên mặc định. Purpose, audience, fields, legal obligations và auxiliary knowledge khác; thiết kế contracts/release scope riêng.

**Q29. Một hợp đồng cấm re-identification có thay kỹ thuật de-identification?**

Không. Nó là recipient control, không tự thay linkability của dataset.

**Q30. Có cần đánh giá các release trước?**

Có. Cross-release differencing/linkage làm một tập aggregate riêng trông an toàn vẫn có thể tiết lộ.

**Q31. Tại sao chỉ kiểm tra PII detector pass chưa đủ?**

Detector có false negatives, không hiểu mọi QI/context và uninspectable formats. Cần coverage và threat model.

**Q32. AI inference logs có thể chứa PII không?**

Có: prompts, features, retrieved chunks, completions, exception payloads. Áp minimization, classification, audit, retention như những data stores khác.

**Q33. Nếu model quality giảm quá nhiều sau generalization thì sao?**

Thử controlled access/secured computation, revised features hoặc mục đích độ hạt khác; không public raw microdata chỉ để giữ accuracy và không chỉnh labels sai sự thật.

**Q34. Có cần human review khi chỉ publish count?**

Tùy risk/purpose; nhóm nhỏ, rare categories, overlap và sensitive outcomes có thể cần assessment/approval. Không mặc định mọi COUNT an toàn.

**Q35. Xóa link report có thu hồi tất cả bản không?**

Không. Cache/offline copies/vendor/training artifacts có lifecycle riêng; ghi giới hạn và phối hợp xử lý.

**Q36. Khi nào cần re-assess?**

Khi source, schema, model, audience, query/filter, prior releases, auxiliary data, retention/contract, provider hoặc incident thay đổi.

**Q37. Có thể tự gọi dataset “anonymous” trong tên file?**

Tên file không là bằng chứng. Cần source/transform/version, privacy/utility assessment và authorized release decision.

**Q38. Tại sao cần lưu audit?**

Để giải trình ai xử lý gì theo purpose/policy, những bản đã phát hành và kết quả kiểm chứng, nhưng audit không được lưu raw PII dư thừa và phải có lifecycle riêng.

**Q39. Đánh giá xong một lần có bảo đảm vĩnh viễn không?**

Không. Thông tin phụ trợ, đối tượng nhận, model interface hoặc outputs mới có thể làm rủi ro thay đổi.

**Q40. Có thể chứng minh “100% không thể tái nhận diện” không?**

Không có cơ sở chung cho mọi attacker/thời gian/copy. Có thể chứng minh tests/guarantees trong phạm vi và assumptions cụ thể, trình bày giới hạn trung thực.

## 34. Bài tập thực hành

Giả sử một learning platform có Spring Boot APIs, PostgreSQL, object storage, warehouse, feature store, vector database, RAG chatbot, prediction model và observability SaaS. Dữ liệu chứa học viên, điểm, lịch sử học, support tickets, documents và export reports. Hãy sử dụng **dữ liệu synthetic**, môi trường được cấp quyền và business purpose xác định.

### 34.1. Khái niệm và mô hình đe dọa

1. Phân biệt de-identification, anonymization, pseudonymization, masking, encryption và tokenization.
2. Giải thích vì sao hashing email không loại khả năng liên kết danh tính.
3. Phân loại direct IDs, QIs và sensitive attributes trong bảng learning events.
4. Thiết kế threat model với public certificate list là auxiliary source.
5. Xác định khác biệt giữa singling out, linkability, identity/attribute/membership disclosure.
6. Mô tả rủi ro từ stable learner token qua ba quý.
7. Đánh giá một bản export giữ exact dates nhưng bỏ tên.
8. Phân biệt authorized recipient-controlled microdata với anonymous public data.
9. Nêu những assumptions phải ghi trong privacy assessment.
10. Giải thích vì sao pháp lý và kỹ thuật không thể thay thế nhau bằng một nhãn.

### 34.2. Structured datasets và thống kê

11. Thiết kế purpose–field contract cho completion rate theo quý.
12. Viết query SQL dùng đúng distinct learner count.
13. Thử nhiều attempts của cùng learner và kiểm tra denominator.
14. Generalize completion date từ ngày xuống quý; đo utility.
15. Generalize course ID thành course group và kiểm tra nhóm hiếm.
16. Thiết kế small-cell suppression có kiểm tra complementary totals.
17. Giải thích tại sao `COUNT(*) >= 5` có thể không là năm người.
18. Tạo equivalence classes theo một tập QI, kiểm tra groups.
19. Giải thích homogeneity attack dù nhóm đã đạt k.
20. So sánh k-anonymity, l-diversity và t-closeness trong dữ liệu học viên.
21. Thiết kế kiểm thử chênh lệch giữa report Q3 và Q4.
22. Mô tả trường hợp generalized data làm mất accuracy cho khóa hiếm.
23. Thiết kế query boundary chỉ đọc cần thiết fields từ source.
24. Phân biệt SQL projection và physical column reads của file/engine.
25. Xác định khi nào nên chuyển từ public report sang controlled research workspace.

### 34.3. Pseudonymization, DP và synthetic data

26. Thiết kế project-scoped random token mapping vault.
27. So sánh unsalted hash, salted hash, HMAC và random tokens theo threats.
28. Đề xuất key rotation/domain separation tránh cross-purpose joins.
29. Giải thích vì sao xóa key/mapping không tự làm mọi rows vô danh.
30. Định nghĩa privacy unit, adjacency và sensitivity cho DP count.
31. Chứng minh tại sao một người góp 30 events không được dùng sensitivity 1 không bound.
32. Thiết kế budget ledger cho nhiều báo cáo có DP.
33. Nêu rủi ro query lặp với noise độc lập.
34. Đánh giá utility khi noise tạo số count âm hoặc quá lệch.
35. Thiết kế rule-based synthetic fixture multi-tenant với multiple attempts.
36. Phân biệt synthetic độc lập production với production-derived data được đổi tên.
37. Đề xuất kiểm thử near-duplicate/membership cho generative synthetic.
38. Xác định metadata cần trong synthetic dataset manifest.

### 34.4. Unstructured data và RAG

39. Thiết kế de-id pipeline cho support notes có tên, địa điểm và tình tiết hiếm.
40. So sánh regex, NER, LLM-assisted redaction và human review.
41. Tạo synthetic PDF có black rectangles nhưng searchable hidden text, kiểm thử.
42. Kiểm tra XLSX hidden sheets/comments và filename metadata.
43. Thiết kế quy tắc khi parser không đọc được ZIP mã hóa.
44. Phân loại OCR text và audio transcript trong data lineage.
45. Thiết kế vector chunk metadata chỉ có safe refs và trusted ACL.
46. Vẽ public FAQ index tách restricted support index.
47. Kiểm thử cross-tenant retrieval **trước** khi tạo prompt.
48. Dùng canary synthetic để kiểm tra RAG context leak.
49. Mô tả prompt injection không được phép vượt tool access policies.
50. Thiết kế deletion/reindex khi support ticket bị xóa hoặc sửa.
51. Kiểm tra RAG prompt/completion logs không chứa raw notes.

### 34.5. ML, governance và release

52. Phân tích risks trong training/checkpoints/evaluation/model registry.
53. So sánh memorization, membership inference và attribute inference.
54. Thiết kế model privacy regression tests dùng synthetic canaries.
55. Giải thích machine unlearning/retraining và giới hạn xác minh.
56. Lập data/feature retention plan cho online/offline stores.
57. Thiết kế release manifest version-bound và approval gate Spring Boot.
58. Giả lập approved v2, candidate bytes v3; chứng minh publisher deny.
59. Thiết kế utility assessment cho completeness, bias và model calibration.
60. Thiết kế logging/audit safe metadata, không chứa learner profile.
61. Lập inventory của temp folders, notebooks, feature snapshots, vendor exports.
62. Lập runbook restore-time reconciliation cho source/features/vectors.
63. Thiết kế incident response khi public RAG lộ note private.
64. Nêu cách xử lý offline copies đã tải bởi recipient.
65. Thiết kế criteria cho re-review khi audience, model hoặc auxiliary data đổi.

### 34.6. Mini-lab theo từng bước

1. Tạo nguồn synthetic học viên gồm ít nhất một khóa hiếm, multiple attempts và nhóm có sensitive outcome đồng nhất.
2. Tạo ba products: restricted raw, pseudonymized research và aggregate report.
3. Dùng allowlisted SQL projection để tạo candidate, không dùng raw `SELECT *` để xuất.
4. Kiểm tra distinct people, QIs, small cells và cross-release differencing trên dữ liệu giả.
5. Thử generalization và suppression; ghi utility delta.
6. Tạo một synthetic support note có fake name/rare facts; áp redaction/NER và human review simulation.
7. Tạo fake vector chunks cho tenant A/B, phân vùng public/restricted.
8. Thử cross-tenant retrieval; assert unauthorized chunks **không** có trong prompt context.
9. Thiết kế privacy/utility assessment manifests với decision `REVIEW_PENDING`.
10. Triển khai release gate reject unapproved/mismatched candidate versions.
11. Kiểm tra output schema không có IDs, hidden metadata hoặc source links.
12. Tạo safe audit/telemetry events và giả lập error path chứa raw profile; verify raw không vào logs.
13. Mô phỏng deletion source rồi restore snapshot và kiểm tra vectors/features không tái nhập.
14. Ghi chính xác những thứ test đã pass và những thứ ngoài scope.

### 34.7. Đáp án định hướng

Bài làm đạt khi **purpose và actor/audience rõ**, không copy raw data thừa, có threat model về QI/linkage/multiple releases, phân biệt pseudonymized/anonymous, dùng các kỹ thuật phù hợp với utility, áp ACL trước RAG retrieval, kiểm thử model/traces/indexes và các bản sao, có audit/evidence tối thiểu, retention/deletion, version-bound release approval và trạng thái UNKNOWN/REVIEW_REQUIRED khi không đủ bằng chứng. Không cần tuyên bố dataset hoặc model “100% anonymous”.

## 35. Checklist triển khai De-identification

### A. Mục đích và kiểm kê

- [ ] Có purpose, owner và audience được duyệt cho data product/model.
- [ ] Đã xác định analytics cần aggregate hay microdata thực sự.
- [ ] Có dữ liệu đầu vào tối thiểu, schema fields và nguồn có thẩm quyền.
- [ ] Đã phân loại direct identifiers, quasi-identifiers, sensitive attributes.
- [ ] Đã xét indirect identifiers và behavioral sequences/rare events.
- [ ] Đã kiểm kê raw, staging, feature stores, model artifacts, vector indexes.
- [ ] Đã kiểm kê notebooks, cache, SIEM/logs, backups và export copies.
- [ ] Đã ghi data lineage, asset/version và transformation versions.
- [ ] Không tự đặt nhãn `PUBLIC` cho output khi model/input không có email.
- [ ] Không đọc các trường không cần từ nguồn chỉ để redact sau.

### B. Threat model và privacy assessment

- [ ] Đã xác định attacker/recipient và plausible auxiliary sources.
- [ ] Đã kiểm tra singling out, linkage, identity/attribute/membership disclosure.
- [ ] Đã kiểm tra privacy unit ở mức người thay vì chỉ số rows.
- [ ] Đã kiểm tra QIs kết hợp, cohort sizes và rare event sequences.
- [ ] Đã xem cross-release differencing/overlapping queries.
- [ ] Đã kiểm tra sensitive attribute homogeneity trong nhóm.
- [ ] Không diễn giải k-anonymity/l-diversity/t-closeness thành bảo đảm tuyệt đối.
- [ ] Có ghi method, parameters, limitations và evidence theo scope.
- [ ] Privacy assessment được review bằng authority phù hợp.
- [ ] Trạng thái scanner không thể đọc/unknown không được tính là pass.

### C. Biến đổi dữ liệu

- [ ] Đã chọn projection/filter/join theo mục đích và quyền.
- [ ] Không đưa direct identifiers vào output không cần record linkage.
- [ ] Nếu cần pseudonym, có token scope và mapping/key vault bảo vệ.
- [ ] Không coi hash/HMAC/tokenization tự làm toàn bộ dataset anonymous.
- [ ] Generalization/suppression/aggregation có transform rules và version.
- [ ] Có complementary suppression khi tổng cho phép tính ngược ô nhỏ.
- [ ] Có kiểm tra output actual bytes, schema, comments/metadata.
- [ ] Đã review files có text layer, hidden sheets, EXIF và archives.
- [ ] Đã review free text với direct và indirect identifiers, không chỉ regex.
- [ ] Có restricted manual review cho ambiguous/high-risk documents.
- [ ] Dữ liệu uninspectable được giữ ở review state.

### D. Differential privacy và synthetic

- [ ] Nếu dùng DP, định nghĩa adjacency và unit of privacy.
- [ ] Có sensitivity analysis và bound per-person contributions.
- [ ] Có mechanism/epsilon/delta do người có chuyên môn review.
- [ ] Có privacy accounting/budget cho multiple queries/releases.
- [ ] Có test utility/noise uncertainty và display semantics.
- [ ] Không tự gọi random jitter là DP.
- [ ] Với test, ưu tiên rule-based synthetic không lấy hồ sơ production.
- [ ] Với generative synthetic, có provenance và near-duplicate tests.
- [ ] Đã review memorization/membership risks khi học từ source thật.
- [ ] Không dùng tên “synthetic” làm lý do bỏ data classification.

### E. Feature store, ML và RAG

- [ ] Online/offline feature stores và snapshots có ACL/retention.
- [ ] Feature vector/linkability và rare patterns được đánh giá.
- [ ] Model training source có quyền, data splitting và leakage tests.
- [ ] Model checkpoints, evaluation logs và outputs được phân loại.
- [ ] Có kiểm tra memorization/membership/attribute inference khi liên quan.
- [ ] Model score/explanation per-person chỉ gửi tới authorized audience.
- [ ] Không log input features/prompt full context mặc định.
- [ ] RAG phân biệt public FAQ và private documents theo purpose.
- [ ] Tenant/resource ACL được áp **trước retrieval/prompt construction**.
- [ ] Có test cross-tenant chunk leak và prompt injection.
- [ ] Embeddings/vector metadata không chứa raw PII dư thừa.
- [ ] Có deletion/reindex khi source/chunk bị xóa hoặc hết hạn.
- [ ] Không khẳng định model đã unlearn chỉ từ source row deletion.
- [ ] Có đánh giá provider training/retention/transfer configuration.

### F. Privacy–utility và governance

- [ ] Có measurement về coverage/aggregation errors và business definition.
- [ ] Có đánh giá subgroup bias/fairness/model calibration khi thích hợp.
- [ ] Các suppression/generalization không làm sai ý nghĩa kết quả.
- [ ] Có data/ML/domain/privacy reviewers theo rủi ro và authority.
- [ ] Release approval gắn candidate bytes/version/schema/audience/purpose.
- [ ] Candidate chưa duyệt luôn private, không xuất public tạm.
- [ ] Có controlled sharing alternative khi public de-id không đủ utility/risk.
- [ ] Đã tính các reports/releases/query APIs tồn tại trước.
- [ ] Có receiver contracts và thời hạn chia sẻ phù hợp.
- [ ] Không xem một hợp đồng cấm re-identification là technical anonymous proof.
- [ ] Có re-review trigger khi source/model/recipient/auxiliary data thay đổi.

### G. Lifecycle, logging và phản ứng sự cố

- [ ] Raw source, temp files, cache, logs và backups có retention/ACL riêng.
- [ ] Có lineage tới features, vectors, model versions, export receipts.
- [ ] Deletion/retention events được propagate tới downstream copies.
- [ ] Restore có deletion ledger reconciliation và reindex checks.
- [ ] Phân biệt access revocation, purge, key destruction và offline copies.
- [ ] Không để raw matches xuất vào CI log, ticket, alert hoặc model telemetry.
- [ ] Có audit an toàn cho transformation, approvals, sharing, deletion.
- [ ] Có testing coverage và trạng thái UNKNOWN/REVIEW_REQUIRED khi không quan sát được.
- [ ] Có incident runbook về linkability, public RAG leakage và provider misuse.
- [ ] Kết luận triển khai luôn nêu **đã kiểm tra gì, với audience nào, phiên bản nào và còn giới hạn nào**.

## 36. Ghi nhớ

**De-identification trong Analytics và AI không chỉ là việc bỏ tên, làm mờ email hay băm mã học viên.** Khả năng nhận diện phụ thuộc tổ hợp dữ liệu còn lại, behavioral history, nguồn thông tin bên ngoài, quyền của người nhận, các lần công bố và cách mô hình được train/triển khai. Một dataset đã được giảm nhận diện vẫn có thể chứa pseudonyms, quasi-identifiers và sensitive derived features; một model/embedding/RAG output cũng có thể tiết lộ thông tin không hiển thị trong bảng ban đầu.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chuỗi thực hành quan trọng là **xác định purpose/audience → kiểm kê và gắn nhãn dữ liệu nguồn/bản dẫn xuất → giảm thu thập và fields từ đầu → xác định privacy unit, QIs, auxiliary sources và threat model → chọn projection, suppression, generalization, aggregation, scoped pseudonymization, DP hoặc synthetic đúng use case → đánh giá cả disclosure risk lẫn utility/model bias → enforce ACL/retention cho raw, features, vectors, prompts, checkpoints, logs và copies → review/approve đúng artifact version/audience → giám sát multiple releases, output leakage và deletion/restore → ghi evidence cùng giới hạn một cách trung thực**.

Một kết quả tốt không phải file có càng ít cột càng tốt hoặc model có accuracy cao nhất bằng mọi giá. Đó là **data product/mô hình chỉ xử lý thông tin thật sự cần cho mục đích hợp lệ, giảm khả năng nhận diện đến mức phù hợp với rủi ro và ngữ cảnh được đánh giá, bảo toàn tính đúng đắn thống kê cần thiết và không tạo ra những bản sao nhạy cảm ngoài kiểm soát**.

**Tài liệu tham khảo định hướng:** NIST Privacy Framework và các hướng dẫn về de-identification/privacy engineering; các nguyên tắc xác định dữ liệu cá nhân/anonymization của GDPR/EDPB và hệ thống pháp luật áp dụng; nghiên cứu nền tảng về k-anonymity, l-diversity, t-closeness, differential privacy và privacy attacks trên machine learning; OWASP Data Protection/Authorization/Logging Cheat Sheets; tài liệu chính thức của Spring Boot/Spring Security/Spring Data, PostgreSQL, vector database/RAG/ML framework và cloud provider đang dùng. Các ví dụ SQL, Java, JSON, YAML, Mermaid, synthetic records và các parameters minh họa trong bài **chỉ phục vụ học tập**, không phải chứng nhận anonymization, DP production được thẩm định hay kết luận pháp lý. Cần kiểm tra phiên bản công nghệ, assumptions, data scope, quyền, vendor agreements và quy định hiện hành trước khi triển khai.
