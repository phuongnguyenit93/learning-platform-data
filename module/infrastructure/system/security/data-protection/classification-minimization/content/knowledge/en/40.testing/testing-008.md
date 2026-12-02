# Test anonymization

## 1. Vì sao phải kiểm thử ẩn danh hóa?

Một nền tảng đào tạo xây báo cáo kết quả học tập cho đối tác nghiên cứu. Nhóm phát triển loại bỏ cột `full_name` và `email`, rồi xuất CSV chứa `course_id`, `age`, `province`, `enrolled_at`, `score` và `completion_status`. Dữ liệu được gắn nhãn “anonymous” và chia sẻ ra ngoài. Tuy nhiên, một học viên trong khóa chuyên biệt chỉ có một người ở tỉnh đó, có độ tuổi hiếm và đăng ký vào thời điểm đã công bố công khai. Bản ghi vẫn có thể liên kết với một cá nhân dù không còn tên.

Trong một pipeline khác, developer dùng `SHA-256(email)` làm `learner_id` và gọi đó là ẩn danh. Một người có danh sách email ứng viên có thể thử băm các giá trị để đối chiếu, hoặc liên kết token ổn định qua nhiều datasets. Một bộ dữ liệu được mask lại chứa raw email ở log khi transformation thất bại. Một báo cáo aggregate chỉ có một người trong nhóm khiến điểm số của họ có thể bị suy ra.

Những ví dụ trên cho thấy **ẩn danh hóa không được chứng minh chỉ bằng việc xóa vài cột hoặc chạy một hàm biến đổi**. Cần kiểm thử đầu ra, cách dữ liệu được truy cập, thông tin phụ mà bên nhận có thể có, khả năng kết hợp với dữ liệu khác, thời gian công bố, nhu cầu sử dụng và các bản sao phụ.

**Test anonymization** là thiết kế và thực hiện các kiểm thử nhằm đánh giá một phép biến đổi dữ liệu có đạt mục tiêu giảm khả năng nhận diện, liên kết hoặc suy ra thông tin về cá nhân **trong threat model và phạm vi công bố đã xác định** hay không. Kết quả không chỉ là Boolean “anonymous=true”; cần phân biệt mức bằng chứng, giới hạn và rủi ro còn lại.

Bài nằm trong chương **Testing** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module hướng đến kiểm kê, phân loại và tối thiểu hóa dữ liệu theo mục đích sử dụng/phạm vi chia sẻ; người học thực hành masking, hạn chế thu thập, retention, xóa và bảo vệ log, backups, copies, dữ liệu kiểm thử xuyên suốt vòng đời. Do đó bài học kiểm thử ẩn danh hóa phải kết hợp **privacy risk, utility, security access controls, lineage, CI và lifecycle**, không chỉ thống kê trên một CSV.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **anonymization, de-identification, pseudonymization, tokenization, masking, redaction, aggregation, synthetic data** và **differential privacy**.
2. Xác lập threat model theo bên nhận, dữ liệu phụ, khả năng liên kết, người dùng nội bộ/bên ngoài, thời hạn và các lần công bố lặp lại.
3. Nhận diện direct identifiers, quasi-identifiers, sensitive attributes và indirect identifiers trong dữ liệu có cấu trúc, free text, log, media, AI.
4. Hiểu, kiểm thử và nêu giới hạn của `k-anonymity`, `l-diversity`, `t-closeness` và các cách đo uniqueness/linkability.
5. Phân biệt đánh giá privacy risk với kiểm thử **độ hữu dụng và tính đúng nghiệp vụ** của dữ liệu sau biến đổi.
6. Thiết kế test fixtures tổng hợp, negative cases, threshold có phê duyệt, review gates và evidence không tiết lộ thêm dữ liệu nhạy.
7. Viết ví dụ SQL/Java/JUnit/YAML và mô hình quy trình kiểm thử có thể tích hợp CI/CD.
8. Đánh giá rủi ro ở reporting, APIs, analytics, test databases, logs, exports, vector indexes, third parties và sau retention/deletion.

## 2. Phân biệt các kỹ thuật và mức bảo vệ

### 2.1. Anonymization

Ẩn danh hóa nhằm biến đổi dữ liệu sao cho không còn khả năng nhận diện cá nhân theo tiêu chí và bối cảnh áp dụng. **Đánh giá phụ thuộc đối tượng có quyền truy cập, dữ liệu phụ, công nghệ và yêu cầu pháp lý/chính sách**; không có một nút kỹ thuật hay phép kiểm chung luôn chứng minh kết quả là vô danh trong mọi bối cảnh.

### 2.2. De-identification

De-identification là khái niệm rộng chỉ việc loại bỏ, che hoặc biến đổi yếu tố nhận diện. Tùy tiêu chuẩn/pháp luật, de-identified data chưa chắc đạt mức anonymous; cần công bố đúng phạm vi và phương pháp. Một file bỏ `email` có thể đã de-identify ở mức trực tiếp nhưng chưa chống linkage.

### 2.3. Pseudonymization

Thay định danh trực tiếp bằng token hoặc mã giả, vẫn có thể quy về cá nhân qua mapping/key hoặc thông tin liên kết. Đây là **biện pháp bảo vệ quan trọng**, nhưng không tự đồng nghĩa anonymization. Token cố định có thể cho phép nối hành vi một người qua nhiều lần công bố.

### 2.4. Masking và redaction

Masking ẩn một phần giá trị cho người xem cụ thể, chẳng hạn `le***@example.test`. Redaction loại bỏ hoặc che một vùng nội dung. Nếu dữ liệu gốc hoặc mapping còn trong hệ thống, việc masking ở UI không xóa PII trong API/log/export. Cần kiểm cả response/body/metadata.

### 2.5. Tokenization

Tokenization thay một giá trị nhạy bằng token, có thể dùng vault để tra ngược. Nếu mapping còn và tổ chức có thể truy xuất, đó thường là dữ liệu có thể liên kết. Cần key/vault security, scope theo mục đích, expiry và access logging; không gắn nhãn anonymous chỉ vì token trông ngẫu nhiên.

### 2.6. Generalization, suppression, perturbation

- **Generalization:** Thay tuổi 28 bằng nhóm 25–34, thay địa chỉ chính xác bằng vùng rộng hơn.
- **Suppression:** Không công bố một record/field/cell khi rủi ro cao.
- **Perturbation:** Biến đổi một số giá trị theo thiết kế thống kê phù hợp.

Cần cân nhắc utility và tính trung thực: generalization vẫn có thể để lại nhóm duy nhất; suppression có thể làm sai lệch kết quả; noise ngẫu nhiên không có tham số privacy rõ không tự là differential privacy.

### 2.7. Aggregation

Thay dữ liệu cá nhân bằng thống kê nhóm, chẳng hạn tỷ lệ hoàn thành theo quý và loại khóa học. Nhưng nhóm chỉ có 1 người, các bảng chồng lấn hoặc công bố nhiều lần có thể suy ra số liệu cá nhân. Test small-cell disclosure, overlap và query differencing.

### 2.8. Synthetic data

Tạo dữ liệu mới mô phỏng cấu trúc/quy luật để test hoặc phát triển. **Synthetic không tự vô danh**: nếu quá khớp dữ liệu gốc, sao chép rare records hoặc memorization trong generative model, vẫn có nguy cơ lộ. Kiểm privacy/utility và nguồn tạo; tốt nhất dùng fully invented fixtures cho routine development.

### 2.9. Differential privacy

Differential privacy (DP) định nghĩa bảo đảm thống kê có tham số và giả định rõ về mức thay đổi output khi thêm/bớt một đóng góp của cá nhân. Nó là thuộc tính của **cơ chế** và quá trình truy vấn/huấn luyện được thiết kế, không phải nhãn dán cho một bảng đã thêm noise. Cần xem adjacency, sensitivity, cơ chế, `epsilon`, `delta`, composition/budget và implementation; một số giao diện công bố DP chỉ ở mức aggregate.

### 2.10. Bảng đối chiếu

| Kỹ thuật | Đầu ra ví dụ | Có thể truy ngược/linkable? | Kiểm thử trọng tâm |
| --- | --- | --- | --- |
| Bỏ email | Tuổi, tỉnh, ngày nộp | Có thể | QI/linkage, rare combinations |
| Mask ở UI | `a***@example.test` | Có thể qua API/log | Multi-surface leakage |
| HMAC stable ID | Opaque learner token | Có thể qua key, linkage | Mapping/key scope, joinability |
| Token vault | Token thay contact | Có qua vault | Least privilege, expiry, join scope |
| Generalization | Age band/region | Có thể trong nhóm nhỏ | Equivalence classes |
| Aggregation | Completion count | Có thể nếu cell nhỏ/chồng lấn | Suppression, differencing, utility |
| Synthetic data | Fake learners/scores | Có thể nếu copy originals | Similarity/membership/rare records |
| DP aggregate | Noisy count | Phụ thuộc bảo đảm cơ chế | Sensitivity, budget, bounds |

**Nguyên tắc:** Dùng tên kỹ thuật mô tả chính xác. Nếu còn khả năng liên kết trong bối cảnh đã biết, tiếp tục quản trị như dữ liệu có rủi ro nhận diện; không tự miễn quyền truy cập, retention hay yêu cầu bảo vệ.

## 3. Threat model cho kiểm thử ẩn danh hóa

### 3.1. Ai là bên có thể suy ra danh tính?

Threat model có thể gồm:

- Người dùng công khai chỉ thấy một báo cáo aggregate.
- Nhà nghiên cứu nhận file CSV nhưng không có mapping nội bộ.
- Nhân viên có quyền xem thêm CRM/course roster.
- Vendor analytics có stable identifiers từ các lần công bố trước.
- Một người biết dữ kiện công khai về học viên (tỉnh, lớp, thời điểm nhận chứng chỉ).
- Kẻ có thể truy cập log, backup hoặc token vault qua quyền không phù hợp.

Không đánh giá “anonymous với mọi người” nếu chỉ kiểm riêng outsider không có dữ liệu phụ.

### 3.2. Dữ liệu phụ thực tế

Thông tin phụ có thể đến từ lịch học công khai, danh sách tốt nghiệp được cấp phép, profile mạng xã hội, email nhận thông báo, lịch sự kiện hoặc các báo cáo đã công bố. Không cần giả định adversary có quyền xâm nhập trái phép để thấy nguy cơ; liên kết có thể phát sinh từ các dữ kiện hợp pháp có sẵn.

### 3.3. Ranh giới công bố

Một dataset chỉ ở protected enclave, chỉ cho researcher đã ký thỏa thuận, có audit và cấm onward transfer là môi trường khác một file được publish công khai không hạn thời gian. Cùng một transformation có thể có residual risk khác nhau. Testing cần gắn audience/region/duration/recipient contract.

### 3.4. Ba nhóm nguy cơ cơ bản

| Nguy cơ | Câu hỏi |
| --- | --- |
| **Identity disclosure** | Có xác định record thuộc về ai không? |
| **Attribute disclosure** | Có suy ra đặc điểm nhạy của một người ngay cả khi chưa nêu tên? |
| **Membership disclosure** | Có biết một người có/không nằm trong dataset không? |

Linkage giữa các phiên bản/công bố hoặc qua stable token có thể làm tăng cả ba nguy cơ.

### 3.5. Dữ liệu nhạy chưa chắc nằm ở cột tên

Một khóa học hỗ trợ đặc biệt, ghi chú học tập, lịch tham gia lớp hiếm, điểm ở nhóm rất nhỏ hoặc tài liệu chứng chỉ có thể bộc lộ thông tin khi kết hợp. Data classification và purpose phải theo semantics, không chỉ regex phát hiện email/phone.

### 3.6. Assumptions và thời gian

Risk hôm nay có thể tăng khi dữ liệu mới được công bố, tổ chức đổi mã định danh hoặc model mới cho phép liên kết tốt hơn. Test outcome cần review cadence/event triggers, không chứng nhận vĩnh viễn.

### 3.7. Authorization cho privacy testing

Kiểm thử linkage/re-identification chỉ thực hiện trên dữ liệu synthetic hoặc trong môi trường được phép, với mục đích, đối tượng, phương pháp và evidence handling được phê duyệt. **Không cần tìm danh tính người thật trong dữ liệu công khai** để chứng minh một failure mode: synthetic canaries, uniqueness checks và controlled risk evaluation thường đủ.

### 3.8. Threat-model contract

```yaml
anonymization_threat_model:
  assessment_ref: ANON-SYNTH-REVIEW-017
  source_ref: learner-completion-dataset
  release_ref: research-quarterly-export-v2
  audience: APPROVED_RESEARCH_PARTNER
  external_auxiliary_information:
    - COARSE_LOCATION_PUBLICATION
    - COURSE_COMPLETION_ANNOUNCEMENTS
  attacker_capabilities: LINK_DATASETS_AND_COMPARE_RELEASES
  sensitive_attributes:
    - assessment_score
    - special_support_flag
  expected_use: AGGREGATE_EDUCATION_RESEARCH
  duration_and_access_ref: RESEARCH_DATA_SHARING_POLICY-v2
  decision_owner_ref: privacy-data-steward
  review_state: NEEDS_TEST_EVIDENCE
```

YAML ví dụ, các danh mục là mô hình minh họa; không làm bằng chứng đã có legal basis hay risk approval.

## 4. Kiểm kê, phân loại và kiểm soát nguồn

### 4.1. Schema và data dictionary

Trước khi test cần biết mọi fields có ý nghĩa, ai là data subject, phân loại trực tiếp/gián tiếp/nhạy, relationships, cardinality, time granularity, key semantics và nguồn gốc.

| Field | Vai trò | Rủi ro |
| --- | --- | --- |
| `learner_email` | Direct identifier | Nhận diện ngay |
| `learner_ref` | Stable identifier | Link across datasets |
| `age` | Quasi-identifier | Rare age combinations |
| `province` | Quasi-identifier | Link với công khai |
| `enrolled_at` | Temporal QI | Exact timestamps unique |
| `course_ref` | QI/purpose context | Course hiếm |
| `assessment_score` | Sensitive attribute | Lộ kết quả |
| `support_note` | Unstructured sensitive | Names, free text, context |
| `guardian_phone` | Direct identifier của người khác | Multi-subject data |
| `certificate_pdf` | Embedded/visual identity | Metadata/text/QR |

### 4.2. Data lineage trước biến đổi

```mermaid
flowchart TD
    SRC[("Learning service / primary DB")]
    CLASS["Classify fields and purpose"]
    PROJ["Select permitted rows / columns"]
    TRANS["Anonymization / de-identification process"]
    TEST["Privacy & utility evaluation"]
    GATE{"Release gate"}
    DEST["Approved research export"]
    Q["Restricted quarantine"]
    LOG[("Safe evidence ledger")]
    SRC --> CLASS --> PROJ --> TRANS --> TEST --> GATE
    GATE -->|"Approved for scope"| DEST
    GATE -->|"Failed / unknown"| Q
    TEST --> LOG
```

Mô hình cố ý đặt projection trước transformation: ít dữ liệu thu thập/xuất đi tốt hơn cố “anonymize” toàn bộ hồ sơ gồm fields không cần.

### 4.3. Check các bản sao ngoài dataset chính

Thư mục staging, Kafka topics, failed-job DLQ, SQL query results, backups, log payloads, cached CSV, analytics extracts và vendor attachments có thể còn raw PII. Kiểm thử anonymization không chỉ xem file cuối rồi quên bản gốc mới xuất hiện.

### 4.4. Kiểm version

Record source schema version, transformation version, detector rules version, threat model/audience, source snapshot window và release policy. Nếu thêm field `family_support_note` vào schema, test suite phải fail/review khi field chưa có classification.

### 4.5. Tenant and authorization boundaries

Một nhóm giả danh có thể dùng token chung giữa tenants hoặc leak tenant mapping qua `course_ref`; test theo recipient/tenant scopes. Role được xem dữ liệu nghiên cứu không tự có quyền xem token vault/source PII.

### 4.6. Phân loại derived features

`completion_probability`, `engagement_cluster`, embeddings hoặc model outputs vẫn có thể chứa suy luận cá nhân. Không tự downgrade classification chỉ vì field mới không giống định danh gốc.

### 4.7. Data minimization trước anonymization

Nếu nghiên cứu chỉ yêu cầu tỷ lệ hoàn thành, cân nhắc xuất aggregate đã đánh giá thay vì row-level anonymous CSV. Nếu cần row-level vì mục đích hợp lệ, giới hạn fields/precision/time period và audience đúng mức.

### 4.8. Gắn retention và owner

Source data, working copy, transformed candidate, test evidence và approved output có retention khác. Mỗi bản cần owner, purpose, storage/region, ACL và deletion schedule; không để test staging copy sống vô hạn.

## 5. Xây test plan: privacy risk và utility là hai cổng độc lập

### 5.1. Giả thuyết cần kiểm

Một test plan hữu ích phải nêu: dữ liệu nào được dùng; đầu ra dự kiến; ai nhận; họ có thể biết gì; mức rủi ro nào được chấp thuận theo authority; business questions nào phải còn trả lời được; không được phép còn những fields/copies nào.

### 5.2. Privacy objectives

- Không còn direct identifiers ở mọi surface được phép công bố.
- Không có unknown/unapproved fields trong schema output.
- Quasi-identifier groups không vi phạm chính sách uniqueness/small-cell.
- Không giữ stable identifier cho phép join ngoài scope đã duyệt.
- Không có raw PII trong logs, error reports, thumbnails hoặc metadata.
- Không cho phép query differencing nhận ra một học viên theo model đã định.
- Không publish khi threat model/auxiliary-data assumptions chưa được đánh giá.

### 5.3. Utility objectives

Sau biến đổi, dữ liệu vẫn hỗ trợ mục đích như tỷ lệ hoàn thành theo quý/nhóm khóa học, phân bố điểm có kiểm soát, đánh giá mô hình trên synthetic patterns hoặc kiểm logic API. Không vì chỉ đạt privacy gate mà công bố dữ liệu khiến quyết định nghiệp vụ sai nghiêm trọng.

### 5.4. Trade-off

Generalize ngày về quý có thể giảm uniqueness nhưng làm mất phân tích tuần; suppress nhóm nhỏ có thể làm bias so sánh; noise làm chỉ số kém chính xác. Chấp thuận không chỉ theo “privacy tốt” hay “utility tốt”, mà theo **mục đích hợp lệ, bối cảnh công bố và risk–utility assessment**.

### 5.5. Các lớp test

| Lớp | Mục tiêu | Mẫu test |
| --- | --- | --- |
| Schema gate | Không có field không được phê duyệt | Unknown fields reject |
| Format/identifier gate | Không lộ direct identifiers | Synthetic canaries absent |
| Statistical risk | QI uniqueness/groups và attributes | Count equivalence classes |
| Linkability | Không nối qua releases khi bị cấm | Stability/overlap analysis |
| Membership/attribute inference | Không để suy ra cá nhân theo model | Authorized simulation |
| Utility | Kết quả đủ cho purpose | Error/bias/drift tests |
| Lifecycle | Không raw copies trong logs/backups/CI | Storage/retention checks |
| Authorization | Recipient chỉ thấy đúng scope | Wrong-role/wrong-tenant deny |

### 5.6. Bằng chứng của PASS

“No email found by regex” chỉ chứng minh detector không tìm pattern trong phạm vi quét. Một kết quả PASS mạnh hơn nên gồm schema, source/candidate sample scope, quantitative risk metrics, utility metrics, output/metadata checks, roles, exceptions, dates và test version. Các unseen surfaces phải ghi rõ.

### 5.7. Failure policy

Với external sharing có high-risk data, nếu privacy gate FAIL hoặc UNKNOWN, không xuất candidate như dữ liệu anonymous. Có thể giữ trong restricted quarantine để sửa và kiểm lại. Với test-only pipelines, fail CI/gate theo policy; không tự động delete dữ liệu nguồn.

### 5.8. Acceptance contract

```yaml
anonymization_test_contract:
  test_plan_ref: ANON-RESEARCH-Q4-v3
  source_ref: completion-report-source-v4
  transformation_ref: course-aggregate-v3
  threat_model_ref: PARTNER-RESEARCH-THREAT-v2
  audience_ref: APPROVED-RESEARCH-PARTNER
  allowed_output_fields:
    - reporting_quarter
    - course_group
    - completion_count
    - mean_score_band
  prohibited_fields:
    - learner_ref
    - email
    - full_name
    - raw_support_note
    - exact_enrolled_at
  privacy_policy_ref: APPROVED-DISCLOSURE-CRITERIA-v2
  utility_policy_ref: COURSE-REPORT-UTILITY-v2
  unknown_fields: FAIL_CLOSED
  evidence_storage_ref: RESTRICTED-ANON-TEST-EVIDENCE
  review_state: PENDING
```

Đây là hợp đồng kiểm thử minh họa. Không có duration/k-threshold “mặc định hợp pháp” được ngầm áp dụng. Actual criteria phải được định nghĩa, có người phê duyệt và kiểm chứng.

## 6. K-anonymity: kiểm thử nhóm quasi-identifiers

### 6.1. Định nghĩa

Một dataset đáp ứng `k-anonymity` theo một tập quasi-identifiers xác định nếu mỗi tổ hợp QI được xuất hiện ít nhất `k` lần (trong biểu diễn được đánh giá). Nếu `k=5`, không một record nào có combination QI chỉ xuất hiện 1–4 lần. Điều này **không bảo đảm toàn diện** trước attribute disclosure, background knowledge hay linkage ngoài QI.

### 6.2. Equivalence class

Giả sử candidate research dataset có QI:

```text
age_band | province_group | enrollment_quarter
---------|----------------|-------------------
20-29    | NORTH          | 2026-Q1
20-29    | NORTH          | 2026-Q1
20-29    | NORTH          | 2026-Q1
30-39    | SOUTH          | 2026-Q1
30-39    | SOUTH          | 2026-Q2
```

Các hàng cùng `age_band,province_group,enrollment_quarter` thuộc một equivalence class. Trong ví dụ, lớp thứ nhất có 3 bản ghi, hai lớp còn lại có 1.

### 6.3. Tính minimum group size

Với một tập QI đã duyệt:

\[
k_{\mathrm{observed}}=\min_{g \in G} |g|
\]

`G` là tập các nhóm QI hiện diện trong candidate. Nếu tập rỗng thì không có `k_observed` có ý nghĩa; cần xử lý riêng. Giá trị này là thuộc tính của **cách chọn QI và release cụ thể**, không thể suy cho mọi auxiliary datasets.

### 6.4. Kết quả QI chỉ đúng trong một threat model

Nếu test chỉ xem `age_band,province_group` mà bỏ `course_ref` đã publish công khai, một cá nhân có course/time metadata có thể vẫn duy nhất. Review threat model và quasi-identifiers dựa vào khả năng người nhận liên kết, không chỉ các cột có tên “ID”.

### 6.5. K cao không đủ nếu nhóm đồng nhất điểm nhạy

Một nhóm 10 học viên cùng thuộc `special_support_flag=true` có thể đáp ứng k=10 nhưng tiết lộ thuộc tính khi membership được biết. Đây là lý do cần xem thêm **attribute diversity** và phân bố sensitive attributes.

### 6.6. Information loss

Generalization mạnh có thể làm mọi người ở cùng một nhóm lớn nhưng không còn useful age/course/time detail. Test k cần đi cùng utility metrics, bias theo nhóm và performance on intended analyses.

### 6.7. Ví dụ rule

```yaml
equivalence_class_policy:
  release_ref: PARTNER-COMPLETION-EXPORT-v2
  quasi_identifiers:
    - age_band
    - province_group
    - enrollment_quarter
  minimum_group_size_ref: DATA_OWNER_APPROVED_K
  no_singleton_groups: true
  unassessed_auxiliary_data: REVIEW_REQUIRED
```

`DATA_OWNER_APPROVED_K` là tham chiếu tới ngưỡng theo context, không phải tên một k-value chung. Việc có `no_singleton_groups` không thay được risk review.

### 6.8. Cảnh báo về “k-anonymous nên vô danh”

K-anonymity chỉ xem kích thước nhóm QI; không tự giải quyết temporal linkage, collusion, overlapping releases, rare attribute inference, unstructured text hay identity via separate mapping. Kết luận nên là `MET_SPECIFIED_K_CRITERION_IN_SCOPE`, không phải `ANONYMOUS_FOREVER`.

## 7. L-diversity và t-closeness: giảm suy luận thuộc tính

### 7.1. Vì sao k không đủ

Nếu mọi người trong một equivalence class đều có cùng điểm thấp, việc biết một người thuộc nhóm có thể tiết lộ điểm ngay cả khi không xác định hàng cụ thể. `l-diversity` hướng tới sự đa dạng các sensitive attributes trong nhóm.

### 7.2. Distinct l-diversity

Phiên bản đơn giản yêu cầu mỗi equivalence class có ít nhất `l` giá trị nhạy cảm khác nhau. Nhưng nếu một giá trị xuất hiện 99% và giá trị khác 1%, chỉ đếm distinct values có thể cho cảm giác an toàn giả. Có những biến thể như entropy/recursive diversity, với assumptions khác nhau.

### 7.3. Semantic similarity

Hai giá trị `“cần hỗ trợ ngôn ngữ”` và `“cần hỗ trợ đọc hiểu”` khác text nhưng có thể cùng nhóm nhạy theo mục đích. L-diversity theo labels không tự bảo vệ khi categories có nghĩa rất gần nhau.

### 7.4. T-closeness

`t-closeness` kiểm sự khác biệt giữa phân phối sensitive attribute trong mỗi equivalence class và phân phối toàn dataset, theo một distance metric và ngưỡng `t` đã chọn. Lựa chọn metric như Earth Mover's Distance phụ thuộc loại thuộc tính, thứ tự và thiết kế; không có phép so đơn giản chung cho mọi kiểu dữ liệu.

### 7.5. Giới hạn của t-closeness

Một dataset phân phối nhạy cảm rất lệch hoặc một nhóm rất nhỏ vẫn có nguy cơ; threat model, auxiliary knowledge và release composition không tự được giải quyết. Ngưỡng `t` là policy/risk decision, không phải universal legal standard.

### 7.6. Ví dụ synthetic

```text
QI group: province=NORTH, age_band=20-29, quarter=Q1
Number of learners: 12
Sensitive grades: [A,A,A,A,A,A,A,A,A,A,B,B]
Distinct labels: 2
Dominant label share: 10/12
```

Nhóm có 2 labels nên thỏa distinct-l=2 trong cách hiểu đơn giản, nhưng một attacker biết group membership vẫn có thể suy đoán grade A với xác suất lớn. Không công bố grade theo nhóm nhỏ chỉ vì qua một diversity test.

### 7.7. Thiết kế rule theo mục đích

Nếu output chỉ cần số lượt hoàn thành, **không xuất raw grades** có thể tốt hơn cố áp l-diversity cho grade. Data minimization trước transformation giúp loại hẳn một kiểu attribute disclosure.

### 7.8. Kiểm thử kết hợp

Một release gate có thể xem minimum QI group size, distribution of sensitive attributes, small-cell thresholds, repeated release risk, privacy/utility trade-off và manual review. Không lấy bất kỳ metric riêng lẻ làm chứng chỉ ẩn danh hóa tuyệt đối.

## 8. Differential privacy: kiểm thử cơ chế, không kiểm một file bằng regex

### 8.1. Nhận diện mục tiêu

DP thường hữu ích khi công bố thống kê/huấn luyện hoặc querying có kiểm soát. Nó mô tả quan hệ xác suất giữa output của hai datasets lân cận, chứ không phải “mỗi record đã được mask hoàn toàn”.

### 8.2. Một phát biểu cơ bản

Với cơ chế ngẫu nhiên `M`, hai datasets lân cận `D,D'` và tập kết quả `S`, bảo đảm `(ε,δ)-DP` thường được diễn tả:

\[
\Pr[M(D)\in S]\le e^{\varepsilon}\Pr[M(D')\in S]+\delta.
\]

Phải định nghĩa **adjacency** (thêm/bớt một người hay một event?), bounds số đóng góp, sensitivity và cơ chế. Không thể chỉ chọn ε nhỏ mà bỏ cơ chế/bounds.

### 8.3. Query sensitivity

Một count người học mỗi người đóng góp tối đa một lần có sensitivity khác count mọi attempts nếu một người nộp hàng nghìn lần. Nếu không bound contributions trước khi thêm noise, claim DP cấp người có thể sai.

### 8.4. Composition budget

Nhiều truy vấn/noisy tables cùng dataset có thể tích lũy privacy loss. Quản lý budget theo data subject/dataset/period/query mechanism; không reset budget mỗi lần dashboard reload chỉ để có thêm kết quả.

### 8.5. Kiểm phân phối và implementation

Unit/property tests cho cơ chế phải xác minh: clipping/bounding, seed handling đúng mục đích, noise distribution phù hợp, epsilon/delta accounting, prevention of bypass và reproducible statistical validation trong môi trường test. Một unit test chạy 10 lần không “chứng minh” tính chất xác suất; cần review thuật toán/implementation và assumptions.

### 8.6. Ngẫu nhiên không đồng nghĩa DP

Thêm `Math.random()*3` vào điểm hoặc xáo trộn rows không tự DP. Không tự lấy Gaussian noise chưa calibrate theo sensitivity/budget làm evidence. Nên dùng thư viện/cơ chế đã được kiểm chứng và đánh giá cấu hình/version phù hợp.

### 8.7. DP và utility

Với group count nhỏ, noise có thể lớn tương đối; mô tả confidence/error, suppression, bias và postprocessing/consistency constraints khi dùng. Không bịa số đếm chính xác cho các quyết định ảnh hưởng cá nhân dựa solely vào noisy aggregates.

### 8.8. DP không bao trùm mọi bản sao

Một DP dashboard không làm raw events trong source DB, log, Kafka, warehouse, cache hay partner exports tự vô danh. DP claim áp vào mechanism/output specific; lifecycle và access controls cho raw sources vẫn bắt buộc.

## 9. Liên kết, uniqueness và công bố nhiều lần

### 9.1. Uniqueness

Một record có QI combination duy nhất trong release có nguy cơ liên kết cao hơn group lớn. Nhưng uniqueness **không đồng nghĩa re-identification chắc chắn**, cũng như zero unique QI groups không bảo đảm an toàn.

### 9.2. Linkability giữa datasets

Nếu `learner_token` ổn định giữa một bảng điểm, một bảng truy cập khóa học và một bảng hỗ trợ, người nhận có thể tạo profile dài hạn. Token không chứa PII trực tiếp nhưng có thể kết hợp thành định danh mạnh.

### 9.3. Differencing attacks trong aggregates

Giả sử báo cáo công bố “tất cả học viên hoàn thành” rồi cho lọc bỏ đúng một course/learner group rất nhỏ. Hiệu giữa hai số liệu có thể bộc lộ thông tin của một người. Kiểm overlapping filters, repeated releases và query budget, không chỉ small-cell ở mỗi bảng riêng.

### 9.4. Temporal fingerprints

Exact submission timestamps, sequence of course enrollments hoặc event timings có thể độc đáo. Khi công bố nhiều kỳ, cùng chuỗi hoạt động trở thành fingerprint ngay cả nếu mỗi quý được generalize đơn lẻ.

### 9.5. Joinability qua metadata

Filenames, Excel sheet names, metadata trong PDF, vector source IDs, URL slugs, order of rows, record counts và auditRef có thể làm khóa nối. Kiểm downstream format/container, không chỉ columns trong bảng chính.

### 9.6. Membership inference ở mức kiểm thử

Với dataset/model sinh từ thông tin cá nhân, cần xem một người có thể suy ra membership hay không. Test dùng synthetic canaries và threat model được duyệt, đánh giá leak của output/model/aggregate; không cần chạy chiến dịch nhận diện người thật.

### 9.7. Repeated snapshots

Một bản release Q1 và Q2 với age band, course group thay đổi có thể khiến cùng cá nhân nổi lên khi so differences. Release gate nên có lịch sử outputs và policy composition, không chỉ test snapshot hiện tại.

### 9.8. External auxiliary knowledge thay đổi

Danh sách tốt nghiệp hoặc chứng chỉ được công bố sau khi export có thể làm release cũ dễ liên kết hơn. Có triggers review khi audience/auxiliary data/new release conditions thay đổi; nếu dữ liệu đã public và tải offline, không thể mặc định thu hồi hết.

## 10. Kiểm thử pseudonymization, tokenization và hashing

### 10.1. Câu hỏi quan trọng

Kiểm xem token có thể được đảo qua vault/key, có giữ tính ổn định giữa datasets, có thể dictionary attack, có xuất trong log/metric URL, có bị chia sẻ với parties khác và có thời hạn/rotation/revocation hay không. **Không gọi một token là anonymous chỉ vì trông giống random UUID.**

### 10.2. SHA-256 của email

`SHA-256(lowercase(trim(email)))` có thể tạo một giá trị ổn định giữa mọi hệ thống; vì email là tập có cấu trúc, attacker có danh sách ứng viên có thể so digest. Salting/HMAC đúng cách có thể tăng bảo vệ theo threat model nhưng output vẫn linkable, và keys/mapping có lifecycle.

### 10.3. HMAC theo mục đích

```text
purposeA_token = HMAC(keyA, canonical_learner_identifier)
purposeB_token = HMAC(keyB, canonical_learner_identifier)
```

Nếu khóa khác nhau và được giữ bí mật, token có thể khó join giữa hai purposes đối với bên không có keys. Điều này **không tự làm dữ liệu anonymous**, đặc biệt khi cùng QIs/metadata xuất ở cả hai nơi, keys bị lộ, hay token mapping có quyền quá rộng.

### 10.4. Collision và stability tests

Một token function nên test uniqueness/collisions trên synthetic fixtures theo expected bounds, canonicalization (case, Unicode, null, normalization), consistency trong scope và **không ổn định ngoài scope nếu yêu cầu privacy**. Token rotation cần có migration/joins policy, không vô tình giữ token cũ ở backup.

### 10.5. Vault access

Nếu vault chứa token→real ID, phải kiểm denial cho analyst/vendor không có quyền, JIT/break-glass audit, key rotation/retention và access logs không ghi raw mapping. Một anonymization test không được tự mở vault chỉ để “xem tên” ngoài authority.

### 10.6. Partial masking

`learner***@domain.test` vẫn để lộ domain/name pattern; `***-***-1234` vẫn có thể join với các thông tin khác. Test context and entropy; “đã hiển thị dấu *” chỉ là UI presentation test, không là anonymization proof.

### 10.7. Hashing không thay field minimization

Nếu model chỉ cần course-group count, việc gửi `hash(email)` cho vendor là thêm một stable per-person feature không cần thiết. Không chuyển định danh dù đã băm chỉ vì tiện debug/join.

### 10.8. Chứng minh giới hạn

Output report có thể ghi `PSEUDONYMIZED_WITH_PURPOSE_SCOPED_KEY` và `TOKEN_VAULT_RESTRICTED` thay `ANONYMOUS`; hiện residual linkage/utility và storage risks để người quyết định chia sẻ hiểu đúng.

## 11. Kiểm thử synthetic data và khả năng ghi nhớ dữ liệu nguồn

### 11.1. Synthetic theo hai con đường

**Rule-based synthetic** tạo data hoàn toàn giả theo domain constraints, chẳng hạn khóa học, tuổi hợp lệ, attempts, foreign keys. **Model-generated synthetic** học distributions từ dữ liệu gốc và tạo records mới. Cả hai cần utility tests; model-generated cần xem membership/nearest-neighbor/memorization risk phù hợp.

### 11.2. Không copy production row rồi đổi tên

Thay `full_name` và `email` nhưng giữ exact timestamps, rare course, support notes, score và stable IDs vẫn có thể là production-derived data linkable. Đừng gắn nhãn synthetic nếu thực chất là disguised clone.

### 11.3. Exact duplicate detection

Với data model-generated, kiểm normalized exact matches của multi-field records và rare combinations với source trong vùng kiểm soát; không xuất records matched vào CI report. Nếu chỉ test checksum toàn record, có thể bỏ gần-duplicate với một trường bị biến đổi; cần field-aware tests.

### 11.4. Nearest-neighbor và rare records

Độ gần giữa synthetic và source cần metric/scaling/representation phù hợp. Một model có thể sinh ra rare record gần như y hệt nguyên mẫu dù toàn dataset distribution tốt. Đánh giá high-risk cases, chứ không chỉ average nearest-neighbor distance.

### 11.5. Membership inference theo threat model

Kiểm xem outputs hoặc synthetic dataset có cho observer phân biệt một record từng nằm trong training set so với non-members không, với baseline và attack capability được duyệt. Không thử định danh người thật bằng public datasets trái quyền; dùng controlled synthetic/canary splits.

### 11.6. Utility tests

Synthetic phải giữ các constraints cần cho nghiệp vụ: attempts không âm, completion status phù hợp grade rules, tenant isolation, valid timestamps, FK consistency, error edge cases và logic thời hạn. Utility distribution-level không đồng nghĩa full behavior fidelity; một rare business branch có thể bị mất.

### 11.7. Overfitting và generalization

Train/generate được nhiều plausible records không chứng minh riêng tư. Nếu memorization risk quá cao, cần giảm model capacity, regularization/synthesis methods, mục tiêu DP phù hợp hoặc không dùng real training input cho mục đích đó. Lựa chọn dựa đánh giá chuyên môn và dữ liệu.

### 11.8. Publishing synthetic data

Nếu bộ dữ liệu được public, threat model có thể nghiêm ngặt hơn sandbox nội bộ. Cần versioned sign-off, utility/risk evidence, licenses/contracts, API/download restrictions nếu applicable; không public vì “đã chạy synthetic generator”.

## 12. Unstructured text: tên riêng, ghi chú, prompt và exception messages

### 12.1. Regex không đủ

Một email detector có thể tìm `learner17@example.test` nhưng không nhận tên riêng hiếm, địa chỉ viết tự nhiên, số định danh chưa chuẩn hóa, mô tả quan hệ gia đình hay thông tin suy ra từ ngữ cảnh. Detector có false negatives và false positives.

### 12.2. Structured + contextual analysis

Kiểm schema fields, named-entity candidates, dictionary/format patterns và human-review samples theo risk, trong protected environment. Không gửi raw free text tới external scanner không có approved processing purpose/contract.

### 12.3. Prompt và RAG

Trong AI workflow, raw `support_note` có thể được đưa vào prompt, retrieved chunks, tool output, model response và external provider logs. Không chỉ test input CSV đã redact; test **effective assembled request** và response/output sinks trong phạm vi có quyền.

### 12.4. Contextual identifiers

Văn bản “người duy nhất đạt chứng chỉ vào ngày X tại trung tâm Y” có thể định danh ngay cả không có tên. Cần review rare event combinations và threat model, không chỉ entity spans.

### 12.5. Exception/error messages

`throw new IllegalArgumentException("Unknown learner " + email)` có thể đưa email vào error-tracking vendor và logs. Test safe reasonCode/requestRef, đảm bảo raw exception không được in vào CI/external alert.

### 12.6. HTML/Markdown và hidden text

Ẩn một đoạn bằng CSS hoặc comment không loại khỏi HTML source. Markdown front matter, embedded links, alt text, code blocks và metadata có thể chứa PII. Test **bytes/DOM/output** chứ không chỉ những gì mắt thấy trên UI.

### 12.7. Ngôn ngữ, Unicode và biến thể

Tên/địa chỉ có dấu, viết tắt, alternate Unicode normalization, split by punctuation và OCR artifacts có thể làm detector bỏ sót. Thiết kế synthetic fixtures với nhiều scripts/diacritics phù hợp ngôn ngữ, không khẳng định regex English-only bao phủ mọi trường hợp.

### 12.8. Redaction có thể phá ngữ nghĩa

Trong support classification, bỏ tất cả tên course hoặc status có thể khiến model không còn phân loại được lỗi. Cần utility tests và purpose-specific safe replacements (ví dụ course category/code thay tên cụ thể), không giữ raw PII chỉ để duy trì accuracy.

## 13. Ảnh, video, âm thanh, tài liệu và metadata

### 13.1. Visual anonymization có nhiều lớp

Che tên học viên trên screenshot không xóa ảnh mặt, ID badge, QR code, địa chỉ trong background, file metadata, preview thumbnail hoặc embedded original. Test final rendered view **và** underlying file/container.

### 13.2. PDF/Office

PDF có searchable text/OCR layer, annotations, attachments, XMP metadata và embedded images. DOCX/PPTX/XLSX có comments, tracked changes, hidden sheets, alt text và embedded files. Chỉ đặt hình chữ nhật che phủ bằng overlay có thể để text gốc ở underneath.

### 13.3. Audio

Giọng nói, tên được đọc, background conversations, transcript/captions, speaker diarization và filenames có thể định danh. Thay transcript bằng mã nhưng giữ bản audio chưa được review vẫn có rủi ro.

### 13.4. Video

Khuôn mặt, giọng, biển tên, location cues, screen-share notifications và frame metadata có thể liên kết. Blur một frame không bảo đảm đủ trên toàn video; cần frame/segment review theo risk.

### 13.5. EXIF/GPS và thumbnails

Ảnh có EXIF GPS, camera/device identifiers hoặc software history. Export pipeline có thể tạo thumbnail/cache giữ bản gốc; kiểm metadata stripping và lifecycle/copies.

### 13.6. QR codes và encoded data

Chứng chỉ/ID QR có thể encode link/identifier; blur chữ không loại QR payload. Kiểm underlying decoded content trong môi trường được phép và signed URLs, không publish unreviewed tokens.

### 13.7. Logs của công cụ xử lý

OCR/redaction services, transcription vendors, image processing SDK có thể giữ raw input, debugging captures và outputs. Test purpose/retention/contracts/copies, không chỉ release artifact.

### 13.8. Verification evidence

Không đưa raw before/after images có PII lên public CI reports; nếu cần manual review, dùng protected storage, caseRef, limited access, TTL và safe assertion summaries. Một file có hậu tố `_anonymized.pdf` không chứng minh đã loại hết lớp dữ liệu gốc.

## 14. Dữ liệu vị trí, thời gian và hành vi

### 14.1. QI có thể nằm ở chuỗi sự kiện

Các lượt đăng nhập lúc 05:12, 08:37, 20:05, kết hợp course/locale/device có thể độc đáo. Generalize từng event timestamp không tự ngăn linkage nếu người nhận thấy trajectory dài.

### 14.2. Location generalization

Thay địa chỉ cụ thể bằng tỉnh có thể vẫn định danh ở khu vực ít người học của khóa chuyên biệt. Group geography theo population/business purpose và đánh giá rare combinations; một zip prefix hoặc coordinate rounding không tự bảo đảm k.

### 14.3. Time bucketing

Chuyển exact `submitted_at` sang calendar week/quarter có thể giảm temporal precision. Nhưng nếu cohort chỉ có một học viên tuần đó, điểm vẫn dễ suy. Test k/small cell và utility, không coi rounding luôn đủ.

### 14.4. Event sequence fingerprint

Một chuỗi học 12 khóa theo thứ tự độc đáo có thể liên kết với public achievement badges. Nếu nghiên cứu không cần full sequence, tổng hợp course categories/histograms trước transfer.

### 14.5. Repeated disclosures

Một lần công bố số học viên hoàn thành theo quarter và lần sau theo month, rồi thêm filter course, có thể tạo overlapping sets. Kiểm release history và query access policy/composition thay vì test từng view độc lập.

### 14.6. Small population

Trong lớp chỉ 3 người, age bands hoặc province groups dễ tạo singleton. Một policy generalization hoạt động tốt ở tenant lớn có thể thất bại ở tenant nhỏ; acceptance per cohort/recipient scope, không chỉ toàn company average.

### 14.7. Missing và rare values

`NULL` hoặc “other” có thể là một category hiếm; group theo một số fields rồi để nulls tách riêng có thể làm class duy nhất. Test null/unknown/outliers theo threat model, không tự loại rows bằng WHERE rồi bỏ qua bias.

### 14.8. Utility theo thời gian

Nếu đánh giá retention/dropout theo tuần, generalize thành năm sẽ làm mất utility. Đề xuất alternative: protected analysis environment và chỉ publish aggregate approved, hoặc DP query mechanism với budget thích hợp.

## 15. Quantitative risk metrics và những gì chúng không chứng minh

### 15.1. Uniqueness rate

\[
\text{sample uniqueness rate} =
\frac{\text{records in size-1 QI classes}}
{\text{total records in sample}}.
\]

Đây là một chỉ số trên dataset/QI được kiểm, không tự là xác suất re-identification trong population. Không suy “0% uniqueness = safe forever”.

### 15.2. Minimum and distribution of class sizes

Xem `min group size`, fraction dưới ngưỡng, median/P5 hoặc histogram sizes; một min=1 có thể quan trọng dù 99% records ở nhóm lớn. Kèm labels data class/purpose và coverage.

### 15.3. Attribute concentration

Đo dominance của sensitive value trong mỗi group, entropy/other metrics khi phù hợp. Nếu một lớp có 95% một giá trị nhạy, risk có thể cao dù distinct count ≥2; utility phải được xét cùng privacy.

### 15.4. Linkability across releases

Đánh giá mức overlap của anonymous IDs, date/course groups hoặc fingerprint fields giữa releases trong controlled test. Không cần/không nên đính kèm raw matched identities vào report; output là counts/risk categories với protected evidenceRef.

### 15.5. Suppression rate

\[
\text{suppression fraction} =
\frac{\text{records removed under a defined rule}}
{\text{records eligible before suppression}}.
\]

Suppression cao có thể làm research dataset không đại diện. Báo theo cohort và reason, kiểm bias; không xuất count của cohort một người lên public dashboard nếu bản thân count nhạy cảm.

### 15.6. Distance and similarity

Trong synthetic data, nearest-neighbor metrics hoặc distributional similarity có thể giúp phát hiện near clones nhưng phụ thuộc metric và data encoding. Không so raw Euclidean distance trên email strings/grades mà tuyên bố privacy guarantee.

### 15.7. Attack success estimates

Kết quả của một authorized simulated linkage/inference test phụ thuộc attacker knowledge, candidate pool, prior probability, matching method và measurement. Một attack thành công trong synthetic stress test là finding; thất bại không bảo đảm mọi adversary sẽ thất bại.

### 15.8. Coverage, confidence, uncertainty

Mỗi metric cần dataset version, QI/sensitive fields, audience, sample/population scope, detector limitations, run timestamp, policy refs và owner. Nếu unstructured/media/backup/third-party surfaces không được kiểm, ghi `PARTIAL/UNKNOWN` thay “fully anonymized”.

## 16. Utility tests: dữ liệu giảm rủi ro nhưng phải còn đúng mục đích

### 16.1. Định nghĩa use case trước khi biến đổi

Ví dụ: “Báo cáo số người hoàn thành theo quý và course group, đánh giá xu hướng ở mức cohort”. Nếu purpose này không cần exact score hoặc stable learner IDs, test utility theo counts/trends đã được phê duyệt, không theo khả năng reconstruct full profile.

### 16.2. Statistical fidelity

Có thể kiểm chênh lệch aggregate counts, means/medians (khi allowed), category distributions, temporal trends và ranking stability với reference trong protected environment. Không chuyển raw reference dataset ra CI/external analytics để đo.

### 16.3. Business invariants

Một anonymized/synthetic test dataset phải giữ những quy tắc cần kiểm: `attempt_no ≥ 1`, `completion_state=FINAL` phù hợp decision rules, scores trong expected range, `course_ref` tồn tại theo schema, timestamps hợp lý, tenant boundaries và unique constraints.

### 16.4. Bias theo cohort

Suppression/aggregation có thể làm nhóm học viên ít gặp bị biến mất khỏi phân tích. Kiểm error/suppression rates theo nhóm có phép để đo, nhưng **không công khai per-group tiny counts/PII trong báo cáo kiểm thử**. Nếu không thể kiểm một subgroup do quyền hạn, ghi UNKNOWN.

### 16.5. Temporal utility

Quý vs tháng có thể đáp ứng annual planning nhưng không đủ phát hiện lỗi enrollment từng ngày. Privacy owner/business owner phải thống nhất acceptable granularity trước khi đặt release gate, không để developer tự tăng chi tiết vì tests “không chính xác”.

### 16.6. Test data utility

Với unit/integration tests, không cần giữ phân phối production chính xác khi mục tiêu chỉ là validation/race/error handling. Tạo fixtures hoàn toàn giả nhưng có edge cases quan trọng; không “hy sinh privacy” vì thích test giống người thật.

### 16.7. Baseline and thresholds

Ngưỡng utility phải gắn vào intended use và mức chấp nhận sai lệch được chủ nghiệp vụ phê duyệt. Ví dụ `max_aggregate_error_ref` và `max_suppression_bias_ref` trỏ policy; không tự đặt ±1% như bảo đảm áp cho mọi dữ liệu.

### 16.8. Fail cả hai hướng

Một release có privacy PASS nhưng utility FAIL có thể không nên publish nếu dữ liệu làm người dùng quyết định sai. Một release utility PASS nhưng privacy FAIL cũng không được publish. Nếu cả hai UNKNOWN, giữ restricted/quarantine chờ review.

## 17. SQL: kiểm số nhóm QI và uniqueness trên dữ liệu synthetic

### 17.1. Bảng kiểm thử giả định

```sql
CREATE TABLE test_candidate_completion (
    synthetic_row_ref       VARCHAR(80) PRIMARY KEY,
    age_band                VARCHAR(24) NOT NULL,
    province_group          VARCHAR(40) NOT NULL,
    enrollment_quarter      VARCHAR(12) NOT NULL,
    course_group            VARCHAR(60) NOT NULL,
    score_band              VARCHAR(12),
    completion_state        VARCHAR(24) NOT NULL
);
```

Chỉ chạy với synthetic/anonymization candidate trong môi trường đã cấp phép. `synthetic_row_ref` là technical test key; nếu xuất ra ngoài, nó có thể thành joinable ID, nên không có trong released output.

### 17.2. Seed synthetic

```sql
INSERT INTO test_candidate_completion
  (synthetic_row_ref, age_band, province_group,
   enrollment_quarter, course_group, score_band, completion_state)
VALUES
  ('SYN-01', '20-29', 'NORTH', '2026-Q1', 'BACKEND', 'A', 'FINAL'),
  ('SYN-02', '20-29', 'NORTH', '2026-Q1', 'BACKEND', 'B', 'FINAL'),
  ('SYN-03', '20-29', 'NORTH', '2026-Q1', 'BACKEND', 'A', 'FINAL'),
  ('SYN-04', '30-39', 'SOUTH', '2026-Q1', 'DATA', 'C', 'FINAL'),
  ('SYN-05', '30-39', 'SOUTH', '2026-Q2', 'DATA', 'C', 'FINAL');
```

Đây là dữ liệu giả; không có PII thật hoặc nghiên cứu kết quả thực.

### 17.3. Count equivalence classes

```sql
SELECT age_band, province_group, enrollment_quarter,
       COUNT(*) AS class_size
FROM test_candidate_completion
GROUP BY age_band, province_group, enrollment_quarter
ORDER BY class_size, age_band, province_group, enrollment_quarter;
```

Kết quả trong ví dụ: một class size 3 và hai classes size 1. Nếu `course_group` cũng là QI trong threat model, phải thêm vào `GROUP BY`; không tự dùng kết quả hiện tại để chứng nhận an toàn.

### 17.4. Tính các chỉ số tổng quát

```sql
WITH class_sizes AS (
    SELECT COUNT(*) AS class_size
    FROM test_candidate_completion
    GROUP BY age_band, province_group, enrollment_quarter
)
SELECT
    MIN(class_size) AS observed_k,
    SUM(CASE WHEN class_size = 1 THEN class_size ELSE 0 END)
        AS records_in_singletons,
    COUNT(*) AS equivalence_class_count
FROM class_sizes;
```

SQL tổng hợp chỉ trả số liệu group sizes. Với production-derived data, cả singleton count có thể nhạy trong cohort nhỏ; lưu ở protected test report, không public.

### 17.5. Check policy threshold

```sql
WITH class_sizes AS (
    SELECT COUNT(*) AS class_size
    FROM test_candidate_completion
    GROUP BY age_band, province_group, enrollment_quarter
)
SELECT
  CASE
    WHEN COUNT(*) = 0 THEN 'EMPTY_OR_NOT_EVALUABLE'
    WHEN MIN(class_size) >= :approved_k_threshold THEN 'K_CRITERION_MET'
    ELSE 'K_CRITERION_FAILED'
  END AS k_test_outcome
FROM class_sizes;
```

`:approved_k_threshold` được cung cấp từ approved testing policy và phải validate ≥2 hoặc theo chính sách cụ thể; không hardcode arbitrary number rồi nói anonymous. Query chỉ kiểm **một criterion**, không là release decision.

### 17.6. Distinct attribute diversity

```sql
SELECT
    age_band,
    province_group,
    enrollment_quarter,
    COUNT(*) AS class_size,
    COUNT(DISTINCT score_band) AS distinct_score_bands
FROM test_candidate_completion
GROUP BY age_band, province_group, enrollment_quarter;
```

`COUNT(DISTINCT ...)` trong SQL thường không tính NULL, nên phải định nghĩa semantics cho missing score. Distinct count chưa kiểm entropy, dominance hay distance distributions.

### 17.7. Khi group được suppression

Nếu muốn loại những nhóm nhỏ khỏi release, hãy tính class counts trong protected source, apply suppression với approval, rồi **tính lại các risk metrics trên candidate thực sự xuất đi**. Nếu suppress rows trong một bảng rồi giữ totals/report khác, differencing vẫn có nguy cơ.

### 17.8. Không chạy full PII extract vào test CI

Nếu cần test riêng trên production-derived dataset, sử dụng restricted compute/queries, trả safe aggregate metrics và evidence refs. Không `SELECT *` và in kết quả vào JUnit logs/CSV chung chỉ để kiểm k.

## 18. SQL: small-cell, aggregation và kiểm khác biệt giữa bản công bố

### 18.1. Aggregate count

```sql
-- Bảng nguồn minh họa trong môi trường được cấp phép.
SELECT
    date_trunc('quarter', completed_at) AS reporting_quarter,
    course_group,
    COUNT(DISTINCT learner_ref) AS completed_people
FROM learning.learning_completion
WHERE completion_state = 'FINAL'
  AND tenant_ref = :verified_tenant_ref
GROUP BY date_trunc('quarter', completed_at), course_group;
```

Query aggregation không tự làm output anonymous. Cần small-cell policy, overlapping releases/filters, bias/utility và quy tắc xử lý zero/unknown.

### 18.2. Small-cell gate ở protected computation

```sql
WITH counts AS (
    SELECT course_group,
           COUNT(DISTINCT learner_ref) AS people_count
    FROM learning.learning_completion
    WHERE completion_state = 'FINAL'
      AND tenant_ref = :verified_tenant_ref
    GROUP BY course_group
)
SELECT
    course_group,
    CASE
      WHEN people_count >= :approved_cell_threshold
        THEN people_count
      ELSE NULL
    END AS public_count,
    CASE
      WHEN people_count >= :approved_cell_threshold
        THEN 'RELEASE_CANDIDATE'
      ELSE 'SUPPRESSED'
    END AS disclosure_state
FROM counts;
```

Output còn cần kiểm: tổng/quý/overlap có thể suy suppressed cell, và tên group có thể nhạy. Bảo vệ count ở source compute; `NULL` không phải chứng nhận an toàn.

### 18.3. Complementary suppression

Nếu báo tổng bằng 18, hai nhóm hiển thị 10 và 7, ô bị suppress còn 1 có thể suy từ hiệu. Có thể cần suppress thêm cells/totals, giới hạn filters hoặc dùng DP queries khi phù hợp, theo release review.

### 18.4. Noise vs suppression

Thêm noise vào counts cần cơ chế và budget được hiểu; suppression không tự bảo vệ membership khi nhiều overlapping dashboards. Đây là hai phương pháp có trade-offs, không kết hợp tùy tiện để báo “double protection”.

### 18.5. Aggregation over multi-tenant data

Một report per tenant với cohort rất nhỏ có thể lộ cá nhân, dù toàn công ty có hàng nghìn học viên. Test theo chính audience được cấp quyền (tenant admin, research partner, public), không chỉ tính trên global dataset.

### 18.6. Differential release test

Lưu reference tới các releases trước trong restricted catalog: `releaseRef,filterSetRef,queryDefinitionVersion,privacyBudgetRef,scope/recipient`. Kiểm overlap/differencing trong review mà không đưa raw prior rows ra ngoài.

### 18.7. Accuracy controls

COUNT rows có thể khác COUNT DISTINCT learners; test đúng grain và business definition of completion. Một báo cáo đã anonymize nhưng đếm attempts thành people vẫn là bug. Privacy và correctness đều quan trọng.

### 18.8. Query policy enforcement

Không chỉ cho client sửa `approved_cell_threshold` bằng HTTP query; threshold và allowed dimensions phải lấy từ trusted policy, với authz/tenant scope server-side. Kết quả SQL là một candidate, release gate còn cần output format/copy risk.

## 19. Java/Spring Boot: DTO projection và policy boundary

### 19.1. Không serialize entity đầy đủ

Anti-pattern:

```java
// Không gửi nguyên entity chứa email, notes, grade và token.
return learnerRepository.findAll();
```

Nếu HTTP endpoint dành cho research đã được phân quyền, nó vẫn cần **output contract riêng**; quyền đọc database của backend không đồng nghĩa recipient được xem mọi fields.

### 19.2. Record đầu ra tối thiểu

```java
package com.example.learning.privacy;

public record CompletionResearchRow(
        String ageBand,
        String provinceGroup,
        String enrollmentQuarter,
        String courseGroup,
        String completionState
) {}
```

DTO không chứa raw email/name, nhưng vẫn có QIs; một record duy nhất có thể linkable. Projection là lớp đầu, không chứng minh anonymous.

### 19.3. Service interface

```java
package com.example.learning.privacy;

import java.util.List;

public interface AnonymizationCandidateService {
    List<CompletionResearchRow> generateRestrictedCandidate(
            AuthorizedResearchScope scope);
}
```

`AuthorizedResearchScope` là domain type chưa triển khai, phải được xây từ verified principal/purpose/tenant/policy. Không cho caller tự nhập arbitrary tenantRef và đánh `approved=true`.

### 19.4. Policy gate

```java
package com.example.learning.privacy;

public interface ResearchReleaseGate {
    ReleaseDecision evaluate(
            AuthorizedResearchScope scope,
            AnonymizationTestEvidence evidence);
}
```

Các types `ReleaseDecision`, `AnonymizationTestEvidence` cần app-specific implementation; gate phải kiểm privacy/utility/coverage/evidence versions và **deny by default** cho unknown high-risk outcomes.

### 19.5. Release stages

```text
REQUESTED
  → AUTHORIZED_FOR_SOURCE_ACCESS
  → CANDIDATE_CREATED_IN_RESTRICTED_ZONE
  → TESTED_PRIVACY_AND_UTILITY
  → APPROVED_FOR_SPECIFIC_RECIPIENT
  → EXPORTED_WITH_RETENTION
  → MONITORED_OR_REVOKED_AS_POSSIBLE
```

Không cho candidate đi thẳng tới public S3 URL khi job “transform success”. Test passed ≠ legal/contract approval nếu sharing purpose còn chưa được phê duyệt.

### 19.6. Error messages

Đừng throw `new IllegalArgumentException("Unsafe learner " + learnerEmail)` rồi log full exception. Dùng safe `reasonCode,releaseRef,evidenceRef` trong protected audit; raw matched content giữ trong enclave nếu thật cần.

### 19.7. Spring profiles

Dev/test profile có thể bật verbose data logging và expose datasets rộng hơn. Kiểm effective runtime config/test artifacts, không assume `application-prod.yml` đủ nếu env override hoặc HTTP client logging khác.

### 19.8. Authorization và access lifecycle

Research recipient nên được phép **chỉ xem approved release**, không được phép query candidate dataset, token vault, raw training samples hay hidden files. Track expiration/recipient access/audit/contract restrictions; anonymization không thay authorization.

## 20. Java/JUnit: test schema, synthetic canary và nhóm QI

### 20.1. Nguyên tắc fixture

Tests phải dùng dữ liệu giả như `learner17@example.test` và `SYNTH-PII-CANARY-017`, không load dữ liệu thật để chứng minh tính đúng của một mapper. Nếu cần privacy evaluation trên production-derived samples, chạy protected job riêng và chỉ trả safe summary.

### 20.2. Unit test cấu trúc đầu ra

```java
package com.example.learning.privacy;

import static org.junit.jupiter.api.Assertions.*;

import java.lang.reflect.RecordComponent;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class CompletionResearchRowSchemaTest {
    @Test
    void approvedOutputHasOnlyExpectedFields() {
        Set<String> fields = List.of(
                CompletionResearchRow.class.getRecordComponents())
                .stream()
                .map(RecordComponent::getName)
                .collect(Collectors.toSet());

        assertEquals(Set.of(
                "ageBand", "provinceGroup",
                "enrollmentQuarter", "courseGroup",
                "completionState"), fields);
    }
}
```

Nếu mapper có serializable getters/extra JSON properties ngoài record components, schema reflection đơn lẻ chưa đủ: **test actual serialized JSON bytes**, nested output, HTTP headers, stack traces và default Jackson config.

### 20.3. Test k criterion bằng Java thuần

```java
package com.example.learning.privacy;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class EquivalenceClassCriterionTest {
    record Row(String ageBand, String region, String quarter) {}
    record QI(String ageBand, String region, String quarter) {}

    int minimumClassSize(List<Row> rows) {
        if (rows.isEmpty()) {
            throw new IllegalArgumentException("empty candidate");
        }
        Map<QI, Long> classes = rows.stream()
                .collect(Collectors.groupingBy(
                        r -> new QI(r.ageBand(), r.region(), r.quarter()),
                        Collectors.counting()));
        return classes.values().stream()
                .mapToInt(Long::intValue)
                .min()
                .orElseThrow();
    }

    @Test
    void singletonGroupFailsAnIllustrativeK3Criterion() {
        var rows = List.of(
                new Row("20-29", "NORTH", "2026-Q1"),
                new Row("20-29", "NORTH", "2026-Q1"),
                new Row("20-29", "NORTH", "2026-Q1"),
                new Row("30-39", "SOUTH", "2026-Q1"));
        assertEquals(1, minimumClassSize(rows));
        assertFalse(minimumClassSize(rows) >= 3);
    }
}
```

`k=3` ở đây là **ngưỡng giả lập để minh họa failing test**, không phải ngưỡng đủ để release dữ liệu thực. Test còn thiếu sensitive attribute diversity, auxiliary data và multi-release risk.

### 20.4. Test không rò canary vào JSON

```java
package com.example.learning.privacy;

import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class SafeOutputSerializationTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void serializedRowDoesNotContainSyntheticIdentifier() throws Exception {
        var candidate = new CompletionResearchRow(
                "20-29", "NORTH", "2026-Q1", "BACKEND", "FINAL");

        String json = mapper.writeValueAsString(candidate);

        assertFalse(json.contains("learner17@example.test"));
        assertFalse(json.contains("SYNTH-PII-CANARY-017"));
        assertFalse(json.contains("learnerEmail"));
    }
}
```

**Hạn chế quan trọng:** Test này chỉ cho thấy một DTO hardcoded không chứa canary. Test có giá trị mạnh hơn phải chạy mapper từ **synthetic input có canary** qua service/API thật và kiểm payload + errors + logs + export files; không tuyên bố anonymization thành công từ một string không chứa canary ngay từ đầu.

### 20.5. Positive mapping test

Với synthetic input có email, grade, phone và notes, gọi real mapping function, assert expected safe output fields và không còn forbidden values. Nếu service trả `CompletionResearchRow` nhưng raw entity vẫn bị log, privacy gate phải fail ở integration test.

### 20.6. Negative schema test

Thêm field `studentEmail` vào source DTO và test bộ xuất dữ liệu có deny-by-default unknown fields. Với explicit allowlist, output schema không được âm thầm chứa field mới. Ngược lại, kiểm rằng approved field không bị mất gây utility regression.

### 20.7. Null/outlier test

Test null province, age 99, course hiếm, single-person cohort, repeated attempts và Unicode text. Unknown/missing values có thể tạo equivalence class độc nhất; không filter bỏ chúng rồi tự coi tổng dataset an toàn.

### 20.8. Không chạy code mẫu như production suite chưa hoàn chỉnh

Các class/properties ví dụ phụ thuộc dự án và Spring Boot/JUnit versions; tests phải kết hợp policy thresholds, real service serialization, actual auth, restricted job outputs và integration environments. Đây là mẫu tư duy, không phải certification hay thay privacy assessment.

## 21. Property-based, metamorphic và regression testing

### 21.1. Property-based tests

Tạo nhiều synthetic fixtures với combinations QI, nulls, rare groups, date granularity, changing distributions. Với mỗi candidate, assert các invariants như forbidden fields absent, group size criterion met **nếu** policy yêu cầu, unknown classification blocked và utility constraints được giữ.

### 21.2. Metamorphic testing

Metamorphic relation kiểm biến đổi đầu ra khi input thay đổi. Ví dụ:

- Thêm một row thuộc nhóm QI mới không được cho qua small-cell gate khi group còn quá nhỏ.
- Đổi email synthetic mà giữ aggregate purpose không nên đổi approved count.
- Đổi request order không làm xuất row identifiers.
- Bật output debug flag từ untrusted client không được hiện raw data.

Các properties phải phù hợp thuật toán; với differential privacy có random outcomes, không assert exact output count giữa các lần.

### 21.3. Golden schema snapshots

Snapshot JSON schema và field contract có thể phát hiện unapproved field additions. Golden fixtures phải synthetic, không commit real API bodies hay production-derived data. Nếu schema version thay đổi, review data classification và release approval.

### 21.4. Differential utility tests

Chạy reference query trong restricted source compute và candidate query trong transformed compute, so counts/trends theo approved tolerance; xuất safe summary. Không tạo raw joined CSV ra CI để tiện diff.

### 21.5. Test history across releases

Một release Q1 riêng lẻ đạt k criterion nhưng Q2 thêm filter làm nhóm hiếm lộ. Regression suite nên dùng safe release manifests và controlled simulated differencing/overlap tests với synthetic datasets, không chỉ record-by-record test hiện tại.

### 21.6. Mutation testing cho gate

Thử bỏ phép suppression, thêm exact timestamp, đổi `province_group` thành precise district, thêm stable token hoặc bypass utility check để bảo đảm tests fail. Không đưa mutation nguy hiểm vào production; chỉ dùng test branch/sandbox.

### 21.7. Negative authorization tests

Một developer không có quyền access raw source/token vault không thể dùng debug endpoint để lấy source; một research partner chỉ được tải approved release, không thấy candidate staging copies/previous failed versions. Kiểm cả direct APIs và object URLs.

### 21.8. Determinism và randomness

Với synthetic generators có seed, phải hiểu seed dùng để reproduce test chứ không thể hứa privacy. Với DP, test deterministic subcomponents/budget và statistical behavior theo methodology; không cố fix seed một cách làm mất safety assumptions trong production.

## 22. CI/CD: release gate không được tự làm lộ dữ liệu

### 22.1. Pipeline mẫu

```mermaid
flowchart TD
    CHANGE["Schema / transformation change"]
    STATIC["Field allowlist and classification checks"]
    UNIT["Synthetic unit/property tests"]
    PROTECTED["Restricted privacy evaluation job"]
    UTILITY["Purpose-specific utility tests"]
    REVIEW{"Evidence and owner approval?"}
    RELEASE["Approve scoped release"]
    HOLD["Hold candidate in restricted zone"]
    AUD[("Safe evaluation evidence")]
    CHANGE --> STATIC --> UNIT --> PROTECTED --> UTILITY --> REVIEW
    REVIEW -->|"Approved"| RELEASE
    REVIEW -->|"Failed/unknown"| HOLD
    PROTECTED --> AUD
    UTILITY --> AUD
```

Nếu production-derived sample thực sự cần cho risk evaluation, job phải nằm trong approved restricted environment, output safe metrics/evidenceRef; không copy raw candidate vào public CI artifacts.

### 22.2. Các artifacts phải kiểm

JUnit XML reports, assertion diffs, test snapshots, coverage/profiler files, `*.csv`, screenshots, failed request bodies, SQL backups, pipeline debug logs và object storage exports. Một test thất bại có thể in expected/actual DTO chứa PII dù normal output đã an toàn.

### 22.3. CI logs

Không bật `set -x` hoặc in env vars/vendor credentials/raw test input. Tránh logger debug serialization của source entities. Use safe reasonCode, counts, releaseRef và protected evidence link theo policy; audit reviewer access.

### 22.4. Branch/fork security

Một pull request từ fork hoặc contributor không có quyền không được nhận production secrets/real data/anonymization mapping. Kiểm environment protection, runner identities, artifact permissions, vault scopes và external dependencies.

### 22.5. Static policy gate

```yaml
anonymization_ci_gate:
  gate_ref: RESEARCH-EXPORT-PRIVACY-v3
  test_fixture_mode: SYNTHETIC_ONLY
  required_checks:
    - OUTPUT_SCHEMA_ALLOWLIST
    - NO_DIRECT_IDENTIFIERS_IN_OUTPUT
    - QI_RISK_POLICY_CHECK
    - SENSITIVE_ATTRIBUTE_DISCLOSURE_REVIEW
    - CROSS_RELEASE_LINKABILITY_REVIEW
    - UTILITY_CONTRACT_CHECK
    - NO_PII_IN_TEST_REPORTS
    - OUTPUT_DESTINATION_AND_TTL
  unknown_risk: FAIL_CLOSED
  release_authority_ref: DATA_PRIVACY_REVIEW_BOARD
```

Đây là config contract minh họa, không phải native GitHub Actions/GitLab pipeline. Cần enforce bằng tools/code/rules phù hợp, không chỉ lưu YAML.

### 22.6. Failures và quarantine

Khi test FAIL/UNKNOWN, giữ candidate trong storage restricted có owner/TTL, không export “bản tạm” sang shared drive để review. Không đính kèm raw failing rows vào public issue tracker.

### 22.7. Scan coverage

Một CI job chỉ kiểm JSON column names, chưa kiểm XLSX hidden sheets, PDF metadata, vendor logs hay historical releases. Report `TESTED_SCOPE` và `UNTESTED_SURFACES`; không tự nâng conclusion.

### 22.8. Approval và provenance

Lưu source schema hash/version, transformation commit ref, policy version, test evidence type, review actor/date, recipient, retention. Không chứa source PII trong metadata, nhưng refs vẫn có thể linkable và cần access controls.

## 23. API, logging, telemetry và data-copy surfaces

### 23.1. Response-safe ≠ system-safe

Một controller trả approved anonymous aggregate nhưng middleware log request body có raw identifiers hoặc APM gửi query params ra vendor. Test end-to-end từ source/transform/API/log/proxy/CDN/CI, không chỉ assert controller response JSON.

### 23.2. Headers/cookies/query

`Authorization`, session cookies, `learner_id` trong URL, signed file links và `X-User-Email` có thể xuất ở gateway traces, access logs, browser history. Tránh direct identifiers trong URL khi không cần; test redaction và access control.

### 23.3. Error responses

Một validator trả `"Invalid learner profile: ..."` có thể echo full request. Dùng generic error codes/requestRefs. Test malformed payload, timeout, serializer exception, stacktrace and invalid field paths; chính failure modes thường lộ raw data.

### 23.4. Spring Actuator/debug

Endpoints như `heapdump`, environment/config/trace/loggers tùy Spring Boot version/config có thể lộ runtime data hoặc cho bật verbose logging. Không giả định luôn enabled; kiểm effective exposure/authz/network access, không public debug endpoints chỉ để test anonymization.

### 23.5. Database/SQL trace

Query đã project safe columns nhưng Hibernate/driver TRACE in bind values từ source lookup có thể lộ PII. Test actual log categories/version, không dùng một `show_sql=false` như bảo đảm mọi library không log.

### 23.6. DLQ/retries

Một anonymization job fail và gửi original raw event vào Kafka DLQ; shared monitoring consumer có thể đọc. Test schema/config cho key/header/payload/error stack, retention/quarantine và retry semantics; không append raw PII vào `errorMessage`.

### 23.7. Cache/preview

Previous unredacted PDF có thể còn trên CDN, object version, thumbnails hoặc browser cache. New release an toàn không tự purge old copies. Test source/version/URL cache invalidation và retention theo từng target.

### 23.8. Observability của kiểm thử

Metrics labels nên dùng `dataset_type,policy_ref,outcome_code,environment` có cardinality giới hạn; không dùng email/subject ID/record hash. Test report nên lưu safe counts và protected evidenceRef, không list bản ghi “có thể nhận diện” công khai.

## 24. Storage, backups, data lineage và retention của dữ liệu kiểm thử

### 24.1. Test anonymization tạo bản sao riêng

Một job có thể tạo raw source extract, working copy, transformed candidate, test fixtures, failed output, approved release, log sample và reviewer attachments. Dù candidate đã đạt privacy checks, **raw input** và failed intermediate artifacts vẫn có độ nhạy/retention riêng; không tự hạ classification của cả workspace.

### 24.2. Phân tách môi trường

Raw production-derived evaluation chỉ ở restricted compute/storage được duyệt. Synthetic CI fixtures có thể ở test repository nếu thực sự không chứa data gốc hoặc token có thể linkable. Không đặt raw dataset trên public object bucket hoặc developer laptop vì “chỉ kiểm thử”.

### 24.3. Artifact metadata

```yaml
anonymization_artifact:
  artifact_ref: ANON-ARTIFACT-SYNTH-017
  source_ref: COURSE-COMPLETION-CANDIDATE-v3
  artifact_type: RESTRICTED_TEST_CANDIDATE
  classification: CONFIDENTIAL
  transformation_ref: ANON-PIPELINE-v4
  purpose_ref: RESEARCH_EXPORT_REVIEW
  owner_ref: privacy-data-steward
  created_at: "2026-11-30T05:00:00Z"
  policy_ref: ANON-EVIDENCE-RETENTION-v2
  approved_recipients_ref: PRIVACY-EVALUATION-TEAM
  external_share: DENIED_UNTIL_APPROVED
  observation_status: TEST_PENDING
```

IDs/thời điểm chỉ minh họa. Inventory metadata có thể nhạy nếu dẫn tới subject/source records; bảo vệ quyền truy cập.

### 24.4. Backups và object versions

Xóa candidate version mới khỏi staging bucket không chứng minh raw working copy, old object versions, snapshots hoặc backups đã purge. Retention policy phải nêu source/derived/test copies, backup expiry, legal holds và restore reconciliation.

### 24.5. Cleanup sau test failure

Khi job crash trước khi redact hoặc quá thời hạn, files tạm có thể còn trong `/tmp`, pod volume, distributed scratch, Spark staging, notebook snapshots hoặc CI artifacts. Cần owner, cleanup-on-failure, orphan scan, expiry và evidence. Không chỉ log “job failed”.

### 24.6. Retention of evidence

Không cần giữ full bad records để chứng minh privacy gate failed nếu safe metric + evidenceRef đủ. Nếu bắt buộc lưu một mẫu forensic, hạn phạm vi, access, TTL, policy và kiểm cả audit/logs; không làm bộ kiểm thử trở thành repository chứa PII lâu dài.

### 24.7. Restore anti-resurrection

Backup restore có thể hồi phục unredacted candidate hoặc source đã bị xóa. Restore vào vùng cô lập, reconcile current deletion/retention ledger và permissions trước khi mở API/export. Không dùng old snapshot làm test fixture vô hạn.

### 24.8. Sharing after approval

Một release approved cho research partner X không có nghĩa người khác được phép reuse ở marketing/AI training. Track purpose, audience, contract, link expiry/downloads, copies và revocation limitations; nếu public offline copies tồn tại, báo đúng hạn chế.

## 25. Vendor, outsourcing và AI provider: kiểm thử đến ranh giới chia sẻ

### 25.1. Third-party threat model

Vendor có thể thấy raw API payload, logs, support tickets, training/evaluation data hoặc subprocessor backups theo dịch vụ/hợp đồng. Khi chỉ có quyền xem approved export, phải kiểm không forward source fields qua headers, retries, SDK auto-collection và telemetry.

### 25.2. DPA/contract không thay kỹ thuật

Một hợp đồng cấm dùng dữ liệu sai mục đích là control quản trị; vẫn cần kiểm actual fields, storage/retention options, ability to delete/return, subprocessor notices, access/audit và evidence. Không tự suy vendor “đảm bảo anonymous” chỉ từ security certificate chung.

### 25.3. Provider AI terms

Không khẳng định mọi AI provider đều dùng inputs để train hay đều giữ prompts cùng thời hạn. Kiểm product/account/API endpoint version, opt-in/opt-out, default data retention, abuse monitoring, tool logs, file uploads, derived outputs và allowed secondary uses.

### 25.4. Synthetic support snippets

Nếu vendor chỉ cần phân loại `LOGIN_FAILURE`, gửi category, safe error code và synthetic/redacted summary thay raw support conversation. Nếu cần real text để đánh giá model, phải có purpose/security/legal review, minimized scope và evidence; không coi một regex sanitizer đơn lẻ đủ bảo vệ.

### 25.5. Subprocessor chain

Vendor A có thể lưu logs ở B hoặc backup ở C. Test coverage có thể chỉ trực tiếp kiểm A; assurance downstream cần contract/attestation/review theo scope. Không report “all copies erased” nếu vendor subcontractors chưa có bằng chứng.

### 25.6. Independent controller scenarios

Một recipient có thể xử lý theo purpose/obligations độc lập, không phải mọi request xóa đều chỉ là API command của bên gửi. Đánh giá actual roles/legal basis/hợp đồng; không tự hứa thay vendor về các dữ liệu có nghĩa vụ giữ riêng.

### 25.7. Output version and onward transfer

Một đối tác có thể tạo CSV export từ approved research report rồi chia sẻ lại. Test và contract cần track recipient, allowed secondary processing, forwarding, retention, deletion cooperation và limitations. Anonymization failure risk tăng khi dữ liệu phụ được ghép vào.

### 25.8. Không kiểm được vendor internal bytes

Nếu vendor chỉ đưa attestation định kỳ, ghi `ASSURED_BY_VENDOR_DOCUMENTATION`, không coi là `CUSTOMER_VERIFIED_PHYSICAL_PURGE`. Không điền zero bytes cho unknown copies; residual risk được báo minh bạch.

## 26. Quy trình review và bằng chứng của một lần kiểm thử

### 26.1. Quy trình đề xuất

```mermaid
flowchart TD
    REQ["Release/use-case request"]
    AUTH["Verify purpose and audience"]
    INV["Inventory fields, copies, lineage"]
    MODEL["Threat model and assumptions"]
    TRANS["Protected transformation candidate"]
    PRIV["Privacy risk tests"]
    UTIL["Utility tests"]
    DEC{"Approved policy and evidence?"}
    SHARE["Scoped release with audit and TTL"]
    QUAR["Restricted quarantine and remediation"]
    MON["Monitor drift, repeated releases and copies"]
    REQ --> AUTH --> INV --> MODEL --> TRANS
    TRANS --> PRIV --> UTIL --> DEC
    DEC -->|"Yes"| SHARE --> MON
    DEC -->|"No / unknown"| QUAR
```

Không có bước “sửa CSV thủ công rồi upload để reviewer xem” qua public channel. Review cần đúng authority, bảo vệ candidate và tránh expose raw findings.

### 26.2. Kết quả tách lớp

Một review có thể ghi:

```text
Schema / direct-ID checks:       PASS_IN_TESTED_SCOPE
QI group-size criterion:         PASS_FOR_DEFINED_QI_SET
Attribute disclosure review:     REVIEW_REQUIRED
Cross-release linkability:       PARTIAL_COVERAGE
Utility for cohort trends:       PASS
PDF/metadata artifacts:          NOT_EVALUATED
Third-party backup assurance:    UNKNOWN
Overall release decision:        NOT_APPROVED_YET
```

Không chuyển mọi subgroup PASS thành overall PASS nếu critical review vẫn pending.

### 26.3. Evidence manifest

```json
{
  "reviewRef": "ANON-REVIEW-SYNTH-017",
  "candidateRef": "COURSE-REPORT-v3",
  "sourceSchemaRef": "completion-source-v4",
  "transformationRef": "anonymizer-v4",
  "threatModelRef": "RESEARCH-AUDIENCE-v2",
  "privacyCriteriaRef": "APPROVED-QI-RISK-v3",
  "utilityCriteriaRef": "APPROVED-TRENDS-UTILITY-v2",
  "testScope": "STRUCTURED_CSV_AND_AGGREGATES",
  "privacyOutcome": "PARTIAL",
  "utilityOutcome": "PASS",
  "untestedSurfaces": ["VENDOR_BACKUP", "HISTORICAL_RELEASES"],
  "releaseDecision": "HOLD_FOR_REVIEW",
  "rawPersonalValuesInEvidence": false
}
```

Tất cả dữ liệu giả; field `rawPersonalValuesInEvidence:false` là nội dung cần kiểm actual evidence logs, không tự chứng minh safety.

### 26.4. Risk acceptance

Một risk acceptance cần được authorized reviewer cấp, với purpose, recipient, scope, residual risk, mitigation, expiry và review cadence. Không cho pipeline operator tự set `APPROVED` vì scan “không thấy email”.

### 26.5. Unknowns

Nếu không thể test embedded PDF attachments hoặc auxiliary dataset, ghi `UNKNOWN/REVIEW_REQUIRED`; có thể hạn release xuống loại data đã kiểm, chuyển sang protected analysis hoặc yêu cầu review bổ sung.

### 26.6. Approved transformations are not evergreen

Schema mới, fields mới, vendor mới, public data mới, thay đổi QI cardinality, model update, new dashboards/filters hoặc legal framework thay đổi đều có thể kích hoạt re-evaluation. Versioned approval không có nghĩa mãi mãi anonymous.

### 26.7. Audit tối thiểu

Ghi reviewRef, decisions, policy versions, actor/role, timestamps, scoped evidenceRef, exceptions và release destinations. Không ghi từng row có rủi ro nhận diện vào public audit để “có bằng chứng”.

### 26.8. Hậu kiểm sau công bố

Theo dõi audience/access, leakage of new identifiers, repeated releases, user deletion obligations khi applicable, retention/copies và incident reports. Hậu kiểm không thể thu hồi chắc chắn mọi offline public copies, nên pre-release risk assessment quan trọng.

## 27. Case study A: xuất CSV học viên nghiên cứu nhưng nhóm tuổi–địa điểm là duy nhất

### 27.1. Bối cảnh

Một đối tác nghiên cứu xin dữ liệu đánh giá của 4.000 học viên trong khóa học kỹ thuật. Nhóm phát triển xóa `name` và `email`, nhưng giữ `age`, `province`, `course_name`, `enrolled_date` và `score`. Phần lớn học viên thuộc nhóm đông; một số khóa chuyên đề hiếm chỉ có 1–2 người tại mỗi địa phương.

### 27.2. Threat model

Research partner có thể biết danh sách học viên công khai đạt chứng chỉ trong khóa chuyên đề, ngày công bố và tỉnh. Không cần quyền truy cập DB hoặc token vault để có nguy cơ link một row với một học viên.

### 27.3. Kết quả test synthetic

```text
Release candidate rows                    4,000
QI fields: age, province, course, date
Records in singleton equivalence classes    138
Small groups below approved policy          present
Sensitive score distribution                highly concentrated in some groups
Cross-release overlap                       not yet assessed
Decision                                   HOLD
```

Số liệu giả. Không công bố danh sách 138 rows hoặc unique combinations trong shared ticket; chỉ safe metrics trong protected review.

### 27.4. Thiết kế biến đổi

1. Chuyển `age` thành approved band nếu purpose cho phép.
2. Chuyển địa điểm về region/group đủ lớn theo assessment.
3. Chuyển exact date thành quarter (nếu utility phù hợp).
4. Không xuất `course_name` hiếm trực tiếp; tổng hợp course group hoặc suppress.
5. Bỏ raw `score` nếu đối tác chỉ cần trend; chỉ xuất approved score band/count.
6. Re-run uniqueness/diversity/small-cell and cross-release tests.

### 27.5. Utility review

Nếu mục đích nghiên cứu so hiệu quả theo từng khóa hiếm, suppress có thể làm mất utility. Giải pháp có thể là protected research enclave với query controls/approved output review, không buộc public row-level data đáp ứng cả precision và anonymity.

### 27.6. Test kết quả

```yaml
case_a_outcome:
  case_ref: ANON-CASE-A-SYNTH
  direct_identifiers_removed: VERIFIED_IN_SCOPE
  qi_group_risk: REVIEWED_AFTER_GENERALIZATION
  sensitive_attribute_leakage: NEEDS_DISCLOSURE_APPROVAL
  cross_release_assessment: PENDING
  utility_trend_report: ACCEPTABLE_IN_TEST
  share_decision: NOT_APPROVED_UNTIL_REVIEW
```

### 27.7. Regression

Một tenant mới có nhóm tuổi/tỉnh hiếm phải không vượt qua gate; một filter mới trên dashboard không được tạo cell size 1 mà không review. Test schema additions, exact timestamp resurgence và overlapping release.

### 27.8. Bài học

**Ẩn danh hóa theo cột không đủ khi tổ hợp quasi-identifiers vẫn độc đáo.** Cần dữ liệu phụ/threat model, k/diversity/utility tests và audience-specific release decision.

## 28. Case study B: stable hash email trong analytics “anonymous”

### 28.1. Bối cảnh

Đội analytics thay `email` bằng `SHA-256(email)` trong Kafka events, warehouse và một analytics SaaS. Họ gọi dataset là “fully anonymous”. Các events có `courseRef,submittedAt,gradeBand,userHash` và được giữ lâu để phân tích hành vi.

### 28.2. Risk

Hash email có thể bị đối chiếu với danh sách ứng viên; token ổn định cho phép join across products và time; course/time events độc đáo tạo fingerprint. Dù email gốc không hiển thị, người nhận có thể xây long-lived learner profile.

### 28.3. Kiểm thử

- Kiểm field contract: có cần per-person token hay chỉ aggregate cohort counts?
- Kiểm token stability across tenants/purposes.
- Kiểm threat model: vendor biết những dữ kiện phụ gì?
- Kiểm snapshots, event history, topic keys/headers/logs.
- Kiểm retention và quyền đối tác với tokens.
- Dùng synthetic candidate emails để chứng minh hash determinism/dictionary-risk trong sandbox có quyền, không tấn công người thật.

### 28.4. Findings

```text
Direct raw email in exported JSON: absent in tested scope
Stable subject token: present
Cross-release joinability: demonstrated on synthetic fixtures
Source email mapping: exists internally
Vendor event retention: documented for some data stores
Subprocessor historical copies: UNKNOWN
Correct label: PSEUDONYMIZED / LINKABLE
```

### 28.5. Remediation

Nếu chỉ cần aggregate trends, bỏ individual token trước transfer. Nếu cần per-person tracking theo purpose hợp lệ, dùng purpose-specific token/HMAC và strict access/retention; label pseudonymized chứ không anonymous. Không cho vendor kết hợp với unrelated datasets nếu purpose/contract không cho phép.

### 28.6. Impact tới downstream

Thay token scheme có thể ảnh hưởng analytics joins, dedup và attribution. Thiết kế migration có authorization và retention cho old/new tokens, không để dual-run token mapping vô hạn. Tests cần xác nhận utility correctness và purpose segmentation.

### 28.7. Exit/third-party

Một token đã được vendor lưu trong event topics, backups, report exports hoặc ML features không biến mất chỉ vì service thay key. Cần inventory historical copies, deletion/retention assurance, limited claims.

### 28.8. Bài học

**Hashing định danh thường là pseudonymization, không phải bằng chứng anonymous.** Test phải xem tính ổn định, linkability, dictionary risk, purpose và hậu quả sharing.

## 29. Case study C: báo cáo đã redact nhưng support logs và PDF còn PII

### 29.1. Bối cảnh

Một team hỗ trợ dùng AI để phân loại ticket học viên. Họ gọi hàm redact email/phone trong `ticket_summary`, lưu JSON báo cáo, rồi tạo PDF tổng hợp cho bên cung cấp mô hình. Candidate JSON qua regex scan, nhưng `exception.getMessage()` và raw prompt vẫn ở APM vendor; PDF còn searchable text chứa email từ layer gốc dù trên trang đã bị che bằng hình chữ nhật.

### 29.2. Vì sao test ban đầu qua sai

- Test chỉ scan JSON field `ticket_summary`, không kiểm assembled prompt.
- Không kiểm HTTP/SDK/agent logs, failed-job artifacts và DLQ.
- PDF reviewer chỉ xem hình ảnh rendered, không kiểm searchable text/embedded metadata.
- Email regex không nhận tên riêng/guardian contact trong free text.
- No vendor-copy inventory, nên một external recipient mới không được review.

### 29.3. Data-flow correction

```mermaid
flowchart TD
    SRC[("Restricted ticket data")]
    MIN["Purpose-bound field projection"]
    RED["Structured + contextual redaction"]
    PROMPT["Assembled prompt and tool inputs"]
    MODEL["Approved AI processing boundary"]
    RESP["Response and PDF rendering"]
    TEST["Test JSON, PDF, logs, metadata, exports"]
    GATE{"Privacy and utility pass?"}
    PUB["Scoped approved report"]
    Q["Restricted quarantine"]
    SRC --> MIN --> RED --> PROMPT --> MODEL --> RESP --> TEST --> GATE
    GATE -->|"Yes"| PUB
    GATE -->|"No / unknown"| Q
```

### 29.4. Synthetic canary lab

Đưa `learner17@example.test`, `SYNTH-GUARDIAN-017`, fake signed URL và a rare support note vào test fixture. Chạy pipeline end-to-end trong môi trường test được duyệt, sau đó kiểm actual request bodies, external logs nếu có quyền, PDF text layer, metadata, thumbnails và final output.

### 29.5. Hành động kỹ thuật

1. Không gửi raw full tickets khi mục đích chỉ cần safe category/reason code.
2. Dùng allowlist fields và protected preprocessor trước external boundary.
3. Sửa exception logging và APM span attributes; không log raw prompt.
4. Render PDF bằng quy trình loại underlying text/attachments cần thiết, kiểm file structure thật.
5. Review vendor terms/purpose/retention; nếu copies đã gửi, có incident/retention action.
6. Bổ sung negative tests khi tool call/exception/timeout xảy ra.

### 29.6. Test result

```yaml
case_c_evidence:
  case_ref: ANON-CASE-C-SYNTH
  json_allowlist: PASS_IN_TEST
  prompt_boundary: REVIEWED_AFTER_REFACTOR
  apm_raw_prompt: FINDING_CONFIRMED_IN_TEST
  pdf_text_layer: FINDING_CONFIRMED_IN_TEST
  revised_pdf_output: TEST_PENDING
  vendor_backup_scope: UNKNOWN
  release_decision: HOLD_FOR_RETEST
```

### 29.7. Bài học vận hành

Một báo cáo “có vẻ đã ẩn danh” vẫn có thể lộ dữ liệu qua diagnostics, document format và third-party copies. Risk evaluation phải xét cả **đường đi và bản sao** của đầu ra.

### 29.8. Bài học

**Không chỉ kiểm dữ liệu sau biến đổi; phải kiểm các kênh mà dữ liệu gốc đi qua trước, trong và sau biến đổi.** Privacy testing cũng phải tối thiểu hóa forensic evidence để tránh nhân bản PII.

## 30. Xử lý sự cố khi đã công bố dữ liệu dễ nhận diện

### 30.1. Detection signals

- Một nhóm QI/cell bị công bố với kích thước rất nhỏ.
- Stable token cho phép join nhiều releases ngoài purpose.
- Raw identifier xuất trong CSV/PDF/HAR/logs/CI.
- Vendor nhận extra fields không được duyệt.
- Test schema bypass khi thêm field nhạy mới.
- Dataset gắn nhãn anonymous nhưng mapping vault vẫn accessible.
- APM/tracing xuất prompt/support note không qua preprocessing.
- Old unredacted exports còn public sau khi pipeline được sửa.

### 30.2. Không mặc định đã xảy ra nhận diện thực tế

Việc một combination có khả năng liên kết là một vulnerability/finding; không tự kết luận ai đó đã nhận diện một người nếu chưa có evidence. Ngược lại, thiếu access logs không chứng minh không có downloads nếu log coverage thiếu.

### 30.3. Quy trình

```mermaid
flowchart TD
    FIND["Detect potential re-identification / leak"]
    CONT["Restrict further releases, links and affected access"]
    EVI["Preserve minimum protected evidence"]
    ASSESS["Assess audience, auxiliary data, copies and impact"]
    FIX["Fix transformation, data contracts and logging"]
    TEST["Rerun privacy + utility + lifecycle checks"]
    SHARE{"Approved to resume?"}
    MON["Monitor releases, vendors and residual copies"]
    FIND --> CONT --> EVI --> ASSESS --> FIX --> TEST --> SHARE
    SHARE -->|"Yes"| MON
    SHARE -->|"No / unknown"| FIX
```

Containment và evidence preservation có thể diễn ra đồng thời; không xóa tài liệu bắt buộc giữ theo authority chỉ để cải thiện dashboard.

### 30.4. Scope

Lập danh sách source schemas, affected releases/versions, exact destinations, download links, vendors/subprocessors, logs, object versions, backups, screenshots và test artifacts. Không gửi toàn raw dataset vào public incident ticket.

### 30.5. Remediation

Revoke/public link restrictions khi có thể, stop new sharing, repair field projection/generalization, rotate exposed credentials nếu cần, delete/expire copies theo policy/holds và làm rõ offline limitations. Không tuyên bố revoke link đã xóa downloads.

### 30.6. Legal/compliance review

Áp dụng pháp luật, quyền của data subjects, breach notifications, retention/hold và contractual obligations phụ thuộc jurisdiction/purpose/controller/processor roles. Security/privacy/legal owners xác định nghĩa vụ cụ thể; không tự đặt thời hạn thông báo chung.

### 30.7. External communication

Chỉ phát biểu những điều có thể xác minh: data categories/release, recipient, thời điểm, controls và uncertainty. Không nói “đã anonymize hoàn toàn” nếu validation evidence không đủ; tránh công bố chi tiết có thể giúp re-identification.

### 30.8. Postmortem

Kiểm schema gates, QI coverage, cross-release review, vendor copy inventory, document metadata, CI artifacts, detector false negatives, incident playbooks và owner review cadence. Bổ sung synthetic regression tests cho failure mode đã xác định.

## 31. Ma trận kiểm thử chấp nhận Test anonymization

### 31.1. Source, classification và schema

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Direct identifier | `email` trong output | Block/review |
| Unexpected field | Schema thêm `guardianPhone` | Fail closed |
| Stable token | `learnerRef` vẫn xuất | Linkability review |
| Unknown classification | New raw field | REVIEW_REQUIRED |
| Source lineage | Missing transformation provenance | Gate blocks |
| Tenant mismatch | Wrong tenant data in candidate | Authorization/test FAIL |
| Sensitive course | Rare special course | Classification/attribute review |
| Free-text notes | Names in support summary | Contextual finding |
| Dates | Exact timestamp retained | QI/temporal test |
| Nulls | Missing location forms singleton | Risk evaluation |
| Derived risk score | No direct name | Still classified/reviewed |
| Extra metadata | Raw sourceRef in export file | Check/strip as needed |

### 31.2. K/l/t và QI tests

| Test | Điều kiện | Kết quả |
| --- | --- | --- |
| QI singleton | One synthetic learner unique | K criterion fails |
| Partial QI set | Relevant course omitted | REVIEW_REQUIRED |
| Group size acceptable | All groups ≥ approved k | Only k criterion PASS |
| Diverse attributes | Distinct values meet l | Not automatically anonymous |
| Highly dominant label | 95% one sensitive value | Attribute-risk review |
| Rare semantic categories | Labels different but similar meaning | Review semantic homogeneity |
| T-closeness | Distance too large | Policy FAIL |
| Empty candidate | Zero rows | NOT_EVALUABLE/defined outcome |
| Small tenant | Global groups large, tenant small | Audience-scope evaluation |
| Cross-release overlap | Two report filters expose singleton | Fail/review |
| New public auxiliary data | Previously safe QIs linkable | Reassessment triggered |
| Sensitive field removed | No grade needed | Minimized output confirmed |

### 31.3. Pseudonym, synthetic, DP

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| SHA-256 email | Candidate-list match possible | Not classified anonymous solely by hash |
| Stable token across purposes | Same token joins A and B | Purpose isolation review |
| Token vault | Research role tries reverse lookup | Access denied |
| HMAC key rotation | Old and new tokens | Mapping/retention control |
| Exact clone | Synthetic record equals real source | Risk finding in protected evaluation |
| Near clone | Rare source event replicated | Similarity/membership review |
| Missing business edge case | Synthetic fixtures ignore retry | Utility FAIL |
| DP missing contribution bound | Unbounded attempts | Claim invalid/review |
| DP budget reset | Each query unlimited | Budget gate FAIL |
| DP noise without mechanism | Arbitrary random tweak | Not a DP proof |
| Distribution mismatch | Core trend lost | Utility FAIL |
| Model version changed | Generation behavior different | Privacy/utility re-evaluate |

### 31.4. Structured/unstructured/format

| Test | Tình huống | Kết quả |
| --- | --- | --- |
| JSON nested field | Direct ID in nested object | Block |
| Serialized record | DTO added getter | Schema/actual output detect |
| HTML hidden comment | Original email exists | Test FAIL |
| PDF covered text | Searchable hidden PII | Test FAIL |
| DOCX tracked changes | Old learner name | Format review catches |
| XLSX hidden sheet | Raw gradebook | Block |
| EXIF GPS | Image metadata retained | Remove/restrict/review |
| QR code | Linkable subject ID | Decode/review |
| Video face/name | Blur incomplete | Review |
| Audio transcript | Raw name still present | Review |
| Unicode variation | Detector misses accent variants | Extend tests/UNKNOWN |
| Rare free-text description | No obvious email | Contextual review |

### 31.5. CI/API/logs/access

| Test | Điều kiện | Kết quả |
| --- | --- | --- |
| Synthetic canary | Present in input | Absent from approved output and shared logs |
| Failed assertion | Full DTO included | Test report FAIL |
| HTTP error | Exception echoes raw request | FAIL |
| APM span | Raw prompt/learner token | FAIL |
| SQL TRACE | Bind values reach shared log | FAIL |
| DLQ | Raw failed payload in public queue | Restrict/remediate |
| Wrong role | Vendor requests candidate file | Denied |
| Wrong tenant | API query other tenant | Denied |
| Debug header | Client attempts raw capture | Ignored |
| Stage export | Failed candidate accessible publicly | FAIL |
| Object versions | Old raw release remains | Residual copy tracked |
| Unknown vendor backup | No assurance | UNKNOWN not PASS |
| Static schema gate | Field contract drift | CI fails pending review |
| Approval expired | Release request reused | Denied/re-review |

### 31.6. Utility and lifecycle

| Test | Tình huống | Kết quả |
| --- | --- | --- |
| Count vs distinct | Attempts counted as people | Utility FAIL |
| Agg trends | Generalization changes approved trends too much | Utility FAIL |
| Cohort bias | Rare groups suppressed disproportionately | Review |
| Test FK | Synthetic orphan records | Utility FAIL |
| Report purpose | Retained fields not needed | Minimization finding |
| Retention expired | Candidate staging still present | Cleanup/overdue |
| Backup restore | Deleted source reappears | Reconciliation FAIL |
| Vendor copy | Only attestation available | Assurance type recorded |
| Cross-release history | Prior report changes risk | Review |
| Policy version | Acceptance threshold changed | Gate re-evaluates |
| Evidence report | Includes raw PII | Security FAIL |
| Empty/unknown risk data | Scanner cannot inspect binary | UNKNOWN |

### 31.7. Test outcome taxonomy

```text
PASS_IN_DEFINED_SCOPE   The expected criterion was observed in tested scope
FAIL                    A prohibited property or risk gate failure observed
UNKNOWN                 Coverage/evidence insufficient for that criterion
REVIEW_REQUIRED         Policy, legal, threat model or exception unresolved
NOT_APPLICABLE          Explicitly excluded with documented rationale
```

Không biến nhiều `PASS_IN_DEFINED_SCOPE` thành tuyên bố “anonymous under every possible dataset”. Quyết định external release là một bước riêng.

### 31.8. Positive tests

Hệ thống vẫn phải cho phép nghiên cứu hợp lệ khi privacy+utility pass theo audience/copy controls; cho phép protected analysts dùng dữ liệu cần thiết trong enclave; tạo synthetic fixtures đúng nghiệp vụ; và giữ audit/holds có căn cứ. **Một privacy gate chỉ biết block mọi thứ** không chứng minh giải quyết mục đích nghiệp vụ.

## 32. Anti-pattern và nhầm lẫn cần tránh

| Nhầm lẫn | Vì sao sai | Hướng kiểm thử/kiểm soát |
| --- | --- | --- |
| “Không có tên/email nghĩa anonymous.” | QIs vẫn linkable | Uniqueness/linkage threat model |
| “Đổi email bằng SHA-256 đủ vô danh.” | Dictionary attack và stable joins | Pseudonym risk assessment |
| “Token UUID là anonymous.” | Có thể có mapping/vault | Vault/access and purpose scope |
| “HMAC là vô danh trong mọi bối cảnh.” | Key/cross-attributes/linkability còn | Scope and key risk |
| “Mask UI che hết data.” | APIs/logs/exports còn raw | End-to-end output tests |
| “CSS hidden text là redaction.” | Raw HTML/PDF vẫn chứa text | Inspect actual bytes/metadata |
| “Synthetic data luôn không có người thật.” | Trained generator có thể memorize | Exact/near clone tests |
| “Thay tên vào production record là synthetic.” | Rare QI/times vẫn linkable | Fully synthetic fixtures |
| “k=5 luôn đủ theo luật.” | Ngưỡng và threat model context-specific | Approved policy + multiple tests |
| “k-anonymity ngăn mọi attribute inference.” | Homogeneous sensitive values | Diversity/concentration checks |
| “Distinct l-diversity bảo đảm risk thấp.” | Dominant labels/semantic similarity | Distribution review |
| “t-closeness là risk probability trực tiếp.” | Depends distance/attributes | Explicit assumptions |
| “Nếu unique rate 0, không thể nhận diện.” | Auxiliary data/multiple releases | Scope-based residual risk |
| “Một email regex PASS chứng minh sạch.” | Other formats/semantic identifiers | Layered detectors + review |
| “Regex fail zero findings nghĩa mọi nơi safe.” | Scan gaps/false negatives | Coverage and UNKNOWN |
| “DP chỉ là thêm một ít noise.” | Need mechanism/budget/sensitivity | Formal configuration review |
| “epsilon càng bé thì mọi output tự đúng.” | Utility and assumptions remain | Utility and DP mechanism tests |
| “DP cho dashboard bảo vệ raw DB/log.” | Output mechanism only | Raw copy controls |
| “Người dùng nào cũng có cùng auxiliary data.” | Audience khác nhau | Recipient-specific threat model |
| “Một release PASS chứng minh mọi release khác PASS.” | Composition/joinability changes | Cross-release review |
| “Không có person IDs nên event timing vô hại.” | Trajectories unique | Temporal QI tests |
| “Nhóm đủ lớn thì không tiết lộ điểm.” | Same sensitive value trong group | Attribute concentration |
| “Suppress cell nhỏ là xong.” | Tổng/overlap reveals suppressed cells | Complementary suppression review |
| “Anonymous report được query không giới hạn.” | Differencing qua filters | Query budget/access controls |
| “Một kho dữ liệu đã anonymize thì được chia sẻ tùy ý.” | Audience/purpose conditions | Versioned release authorization |
| “Không cần legal basis sau khi transform.” | Role/processing law depends context | Legal/privacy assessment |
| “De-identification và anonymization đồng nghĩa.” | Different guarantees/definitions | Accurate labeling |
| “Không scan được binary nghĩa nó sạch.” | Unsupported visibility | UNKNOWN/RESTRICTED |
| “Ảnh đã blur một vùng nên an toàn.” | Background/thumbnails/other frames | Media/metadata QA |
| “PDF bị che bằng hình vuông là redacted.” | Searchable underlying text | File-level verification |
| “DOCX không còn text visible là an toàn.” | Comments/tracked changes/files | Format-specific checks |
| “Hash filenames không thể link subjects.” | Stable refs/correlation | Linkability review |
| “Bỏ một field không ảnh hưởng utility.” | May break trend/rules | Purpose-specific utility tests |
| “Utility tốt thì privacy phải tốt.” | Accuracy không bảo vệ identity | Independent gates |
| “Privacy tốt thì data dùng được.” | Suppression/noise có thể bias | Statistical/business invariants |
| “CI test dùng real dataset tốt hơn.” | Tạo production-derived copies | Synthetic first, enclave if needed |
| “Failed test logs vô hại.” | Assertion diff/toString lộ PII | Safe CI artifacts |
| “API JSON safe nghĩa system safe.” | Proxy/APM/DLQ có raw payload | End-to-end copy inventory |
| “Bản log là auditing, giữ mãi được.” | Retention/masking required | Safe audit refs and TTL |
| “Actuator env sanitize nên public được.” | May reveal configs/diagnostics | Management endpoint authz |
| “Không có lỗi trong normal path là đủ.” | Error path prints values | Negative/error tests |
| “Không cần test null/rare records.” | Singleton, outlier linkability | Synthetic edge cases |
| “Generalize ngày luôn an toàn.” | Rare cohort/time sequence | Audience QI review |
| “Đã xóa output file thì raw candidate cũng mất.” | Staging/logs/backups remain | Per-target disposition |
| “DELETE accepted nghĩa physical purge.” | Async/backup copies unknown | Verification semantics |
| “Vendor nói compliant nghĩa bytes đã xóa.” | Assurance scope limited | Evidence type |
| “Link hết hạn nghĩa mọi offline downloads đã xóa.” | Copies may persist | Honest scope/limitations |
| “One-time approval được dùng vô hạn.” | New QIs/releases/audience | Re-review triggers |
| “Có kết quả PASS không cần reviewer.” | Policy/legal/recipient authorization separate | Approval gate |
| “Risk test nên xuất các row độc nhất để chứng minh.” | Tạo PII leak mới | Safe counts/evidence vault |
| “Không phát hiện re-identification nghĩa impossible.” | Attacker/knowledge/testing limits | Residual risk statement |
| “Privacy test là một phép đo xác suất chính xác duy nhất.” | Metrics/proxies/assumptions | Multiple criteria and uncertainty |

## 33. Câu hỏi thường gặp

**Q1. Test anonymization kiểm gì?** Kiểm khả năng nhận diện/liên kết/suy luận theo threat model, cùng utility, dataflow, security và lifecycle của dữ liệu sau biến đổi.

**Q2. Bỏ tên và email đã đủ chưa?** Chưa; quasi-identifiers như tuổi, địa điểm, course/time có thể làm một record độc đáo.

**Q3. Pseudonymization khác anonymization?** Pseudonym giữ khả năng liên kết/truy ngược qua mapping/key hoặc dữ liệu phụ; không tự là anonymous.

**Q4. HMAC giúp gì?** Có thể hạn dictionary attack/cross-purpose joins theo key isolation, nhưng token vẫn có thể linkable; cần threat model và key governance.

**Q5. Masking UI có phải ẩn danh hóa?** Không mặc định. Backend/API/export/log có thể vẫn chứa raw values.

**Q6. Synthetic data có chắc không chứa PII?** Không, nếu generator copy/memorize source records hoặc giữ rare combinations; cần kiểm nguồn và privacy risk.

**Q7. Fully invented fixture khác production-derived synthetic?** Fixture tự tạo không lấy người thật giúp giảm risk; model-generated từ source cần thêm membership/similarity/privacy review.

**Q8. Quasi-identifier là gì?** Field không trực tiếp nêu tên nhưng có thể nhận diện khi kết hợp với fields/dữ liệu phụ, như age/location/time/course.

**Q9. Sensitive attribute khác QI?** QI giúp liên kết identity; sensitive attribute là đặc điểm cần bảo vệ như điểm/ghi chú hỗ trợ. Một field có thể đóng nhiều vai trò theo context.

**Q10. k-anonymity là gì?** Mỗi group có cùng QIs chứa ít nhất k records trong release đã đánh giá.

**Q11. K=5 có bảo đảm hoàn toàn không?** Không. K chỉ là criterion theo QI và release scope, không ngăn mọi inference/cross-release linkage.

**Q12. L-diversity giúp gì?** Đánh giá độ đa dạng sensitive values trong một equivalence class để giảm một số attribute-disclosure risks.

**Q13. Distinct l-diversity có giới hạn?** Có. Hai labels khác nhau có thể gần nghĩa hoặc một label chiếm hầu hết rows.

**Q14. T-closeness là gì?** Một cách so phân phối sensitive attributes ở từng QI group với phân phối tổng thể theo metric/ngưỡng xác định.

**Q15. Có một threshold k/l/t chung cho mọi tổ chức?** Không. Lựa chọn dựa purpose, attacker model, audience, law/contract và utility.

**Q16. Uniqueness rate 0 có đủ an toàn?** Không; linkability/auxiliary data và attribute disclosure vẫn có thể xảy ra.

**Q17. DP có khác noise tùy ý?** Có. DP phải có cơ chế, adjacency, sensitivity, epsilon/delta/budget và assumptions rõ.

**Q18. DP budget là gì?** Cách quản lý privacy loss khi có nhiều lần query/output/learning theo composition rule phù hợp.

**Q19. Đổi ε để accuracy tốt hơn có sao không?** Có trade-off privacy/utility; phải theo policy và threat model, không tự tăng epsilon không review.

**Q20. DP dashboard làm raw records hết nhạy?** Không. Raw source/logs/backups vẫn cần ACL, retention và deletion controls.

**Q21. Small-cell disclosure là gì?** Một ô thống kê có số người rất ít hoặc có thể suy từ tổng/filters, làm lộ thông tin.

**Q22. Suppress một ô nhỏ là đủ?** Không luôn; totals và overlapping queries có thể reveal ô bị ẩn.

**Q23. Vì sao kiểm release history?** Nhiều công bố có thể được trừ/ghép để suy ra thông tin mà từng release riêng lẻ không lộ.

**Q24. Exact timestamps có nguy hiểm không?** Có thể, nhất là trong lớp/khóa hiếm hoặc chuỗi sự kiện độc đáo.

**Q25. Dùng region thay địa chỉ là anonymous?** Chưa chắc. Một nhóm region/course/age vẫn có thể chỉ một người.

**Q26. Regex scan bắt mọi tên riêng?** Không; ngôn ngữ tự nhiên, Unicode và ngữ cảnh có false negatives.

**Q27. Vì sao PDF phải kiểm bên trong?** Underlying text/OCR/annotations/metadata/thumbnails có thể giữ PII dù trang hiển thị bị che.

**Q28. Screenshot blur có đủ không?** Phụ thuộc frames/background/metadata/QR và file copies; cần QA cụ thể.

**Q29. Voice/video có thể định danh?** Có thể qua khuôn mặt, giọng nói, ngữ cảnh, transcript và metadata.

**Q30. Embeddings có là anonymous không?** Không mặc định; có thể linkable/infer semantic content, cần classification và lineage.

**Q31. Prompts AI đã redact input thì đủ?** Chưa chắc. Tool outputs, retrieved chunks, responses, logs, vendor storage và training terms cần review.

**Q32. Có phải mọi AI provider đều dùng prompt để train?** Không. Phụ thuộc sản phẩm/hợp đồng/config, cần xác minh cụ thể.

**Q33. Xóa vector record làm model quên dữ liệu?** Không tự động; model training/weights/logs có properties khác DB rows.

**Q34. Unit test JSON không có email có chứng minh anonymous?** Không; chỉ kiểm một output/canary/schema trong scope cụ thể.

**Q35. Tại sao cần test utility?** Biến đổi có thể làm mất trend, tạo bias hoặc làm sai logic nghiệp vụ.

**Q36. Privacy PASS, utility FAIL thì có xuất báo cáo?** Cần quyết định theo purpose và approved gate; không nên publish output gây hiểu sai khi utility requirement chưa đạt.

**Q37. Có nên dùng production data trong CI?** Không mặc định. Dùng synthetic fixtures; protected evaluation riêng nếu thật sự cần nguồn production-derived.

**Q38. CI assertion failure có thể leak?** Có. ToString/expected-actual diff có thể in raw PII vào logs/artifacts.

**Q39. API response an toàn thì logs chắc an toàn?** Không. HTTP proxy, ORM, APM, exceptions và DLQ có đường thu riêng.

**Q40. Research partner có thể xem raw candidate vì đã ký DPA?** Chỉ theo authority/contract/purpose; DPA không tự cho quyền truy cập mọi dữ liệu nguồn.

**Q41. Vendor attestation có chứng minh physical purge không?** Chỉ trong phạm vi cam kết/assurance; không tự là quan sát trực tiếp toàn physical bytes.

**Q42. Một file đã xóa ở S3 có hết bản sao?** Không chắc: object versions, replicas, backups, CDN caches và offline downloads có thể còn.

**Q43. Nếu detector không scan được binary thì sao?** Ghi UNKNOWN/REVIEW_REQUIRED, không coi “0 findings” là PASS.

**Q44. Khi source schema thêm field phải làm gì?** Diff classification/field contract, rerun tests và reapprove audience/release nếu affected.

**Q45. Có phải một lần review đủ cho các lần publish sau?** Không; releases/auxiliary data/new filters/vendor configs có thể đổi risk.

**Q46. Có thể đo re-identification probability chính xác không?** Thường phụ thuộc attacker knowledge/candidate pool/assumptions; các metrics là proxy/estimates với limitation.

**Q47. Privacy incident khi phát hiện singleton đã publish?** Contain further sharing, scope releases/copies, preserve minimum evidence, assess impact, fix and retest theo governance.

**Q48. Nên đưa gì vào test evidence?** Safe outcome, criterion, dataset/policy/release version, scope, timestamp, owner, limitations/evidenceRef; không raw matching identities.

**Q49. Không có kết quả nhận diện thực tế nghĩa không có rủi ro?** Không. Failure của criteria hoặc plausible linkage risk vẫn cần review/remediation dù chưa có confirmed adversarial use.

**Q50. Bắt đầu triển khai Test anonymization ở đâu?** Lập field inventory và threat model/audience, giảm dữ liệu trước chia sẻ, định nghĩa privacy+utility gates, dùng synthetic canaries và kiểm end-to-end copies/retention.

## 34. Bài tập thực hành theo chủ đề

Giả sử nền tảng học tập dùng Spring Boot/PostgreSQL, Kafka, Redis, cloud object storage, report exporters, CI/CD và một đối tác nghiên cứu. Chỉ dùng **synthetic fixtures** hoặc môi trường được ủy quyền; không tiến hành nhận diện học viên thật, trích xuất production PII hoặc công bố dataset bên ngoài khi chưa có phê duyệt.

### 34.1. Khái niệm và threat model

1. Định nghĩa `Test anonymization` và khác biệt với kiểm tra xóa email bằng regex.
2. Phân loại direct identifier, quasi-identifier, sensitive attribute và metadata identifier trong một schema learner.
3. Phân biệt anonymization, pseudonymization, masking, tokenization, redaction và synthetic generation.
4. Tạo threat model cho research partner nhận row-level course-completion data.
5. Liệt kê auxiliary information mà một audience công khai có thể hợp pháp biết.
6. Vẽ dataflow source→transform→candidate→report→partner và các bản sao phát sinh.
7. Nêu tình huống name/email đã bị xóa nhưng unique QIs vẫn linkable.
8. Phân tích sự khác biệt giữa identity, attribute và membership disclosure.
9. Đánh giá rủi ro stable hashed email qua nhiều vendors.
10. Thiết kế purpose-specific HMAC keys và chỉ ra giới hạn về linkability.
11. Xây mapping giữa source field classifications và derived outputs.
12. Thiết kế negative case với tenant rất nhỏ và khóa học hiếm.
13. Đánh giá vì sao QI set phải phụ thuộc recipient/auxiliary knowledge.
14. Phân biệt test result PASS_IN_SCOPE với legal/compliance release approval.
15. Liệt kê những nơi data có thể tồn tại ngoài released CSV.

### 34.2. Statistical privacy

16. Viết SQL nhóm theo `age_band,province_group,quarter` và đếm class sizes.
17. Tính minimum observed k trong synthetic dataset.
18. Thêm `course_group` vào QIs và so thay đổi uniqueness.
19. Tạo synthetic group thỏa k=5 nhưng mọi sensitive value giống nhau.
20. Tính distinct-l score và chỉ ra hạn chế khi one label chiếm đa số.
21. Mô tả mục tiêu t-closeness và chọn distance cho ordinal score categories.
22. Thiết kế small-cell rule có complementary suppression để tránh suy từ tổng.
23. Tạo hai synthetic overlapping releases và tìm chênh lệch số liệu có thể lộ.
24. Đánh giá temporal fingerprint từ 5 event timestamps đã generalize.
25. Phân tích vì sao sample uniqueness không bằng population re-ID probability.
26. Mô tả DP adjacency cấp người và cấp event khác nhau như thế nào.
27. Nêu vì sao count attempts cần contribution bound khi claim user-level DP.
28. Thiết kế bảng budget cho ba DP queries theo một privacy policy giả định.
29. Giải thích vì sao random noise không được calibrate không tự chứng minh DP.
30. Thiết kế privacy criterion và utility criterion độc lập cho báo cáo cohort.

### 34.3. Java, JSON, SQL và CI

31. Tạo `CompletionResearchRow` DTO chỉ có approved fields.
32. Viết JUnit test phát hiện schema thêm `learnerEmail`.
33. Viết synthetic input có canary rồi chạy actual mapper, kiểm JSON bytes.
34. Viết JUnit grouping test fail khi có một equivalence class size 1.
35. Thêm null/province unknown/rare age và quan sát group sizes.
36. Tạo test kiểm Java record `toString()` không được log trực tiếp với PII.
37. Tạo contract cho error responses chỉ gồm safe code/requestRef.
38. Kiểm unauthenticated user không truy cập candidate staging endpoint.
39. Kiểm user tenant A không đọc research output tenant B ngoài authority.
40. Kiểm output allowlist vẫn được enforce khi source schema đổi version.
41. Viết test utility cho count distinct learners khác count attempts.
42. Viết kiểm thử distribution error của score bands theo approved tolerance.
43. Tạo release manifest gồm source/policy/transform/test versions.
44. Viết property-based synthetic test cho các combinations QI khác nhau.
45. Thiết kế mutation test: bỏ suppression hoặc thêm exact timestamp phải fail.

### 34.4. Free text, media, AI và lifecycle

46. Tạo synthetic free text có tên riêng, email, số liên hệ và course hiếm, đánh giá detector coverage.
47. Kiểm PDF được che visual nhưng còn searchable text bằng một fixture không nhạy.
48. Tạo DOCX/XLSX synthetic có comments/hidden sheet rồi xác minh export policy.
49. Đánh giá ảnh có EXIF/GPS và QR chứa synthetic token.
50. Thiết kế media review cho screenshot/video chứa notification pop-up.
51. Mô tả rủi ro prompt/tool outputs/APM lưu raw support note.
52. Thiết kế sourceRef→chunkRef→vectorRef lineage và deletion test.
53. Tạo synthetic model-generated records và test near-clone/membership risk đúng scope.
54. Liệt kê vendor/subprocessor copies cần contract/retention assurance.
55. Thiết kế retention/cleanup cho failed anonymization candidate và CI artifact.
56. Test Kafka DLQ không log raw input khi transformation throws exception.
57. Mô phỏng object versioning còn old raw CSV sau khi candidate mới đã an toàn.
58. Tạo incident report khi một small-cell report đã được public, tách risk/confirmed access.
59. Thiết kế re-review trigger khi new public data hoặc vendor schema change.
60. Viết final decision report có privacy, utility, coverage, unknowns và authority.

### 34.5. Câu hỏi tình huống

**Tình huống A:** Một báo cáo có 20.000 records, minimum QI group 1, nhưng overall uniqueness rate chỉ 0,2%. Hãy giải thích tại sao không chỉ dựa average/percent thấp để publish, và cách ưu tiên review high-risk singletons.

**Tình huống B:** Một dashboard aggregate đã suppress mọi cell dưới ngưỡng, nhưng người nhận có quyền lọc năm/quarter và course, tạo chênh lệch bằng một người. Thiết kế kiểm cross-query, complementary suppression hoặc controlled query access.

**Tình huống C:** Hash email dùng chung trong Kafka, warehouse và vendor AI. Nhóm an toàn xác nhận raw email absent. Hãy phân biệt direct-ID test PASS với linkability risk FAIL và lựa chọn kiến trúc ít dữ liệu hơn.

**Tình huống D:** PDF report có chữ bị che nhưng PDF text extraction vẫn thấy tên học viên. Hãy nêu vì sao visual QA chưa đủ, tác động tới public copies và quy trình kiểm lại output bytes.

**Tình huống E:** Synthetic grade dataset không chứa exact records nhưng grade distribution sai ở nhóm học viên ít gặp. Hãy thiết kế privacy+utility review và không ép giữ raw production rows chỉ để cải thiện accuracy.

### 34.6. Tiêu chí chấm bài thực hành

Một bài làm đạt khi:

- Phân biệt đúng kỹ thuật và nêu assumptions/audience của privacy claim.
- Có trường QI và sensitive attributes trong data dictionary.
- Không gọi pseudonym/hash/partial masking là “fully anonymous” vô điều kiện.
- Có tests cho singleton groups, attribute concentration và repeated release.
- Có utility metrics phù hợp business purpose, không đánh đổi correctness không kiểm soát.
- Test dùng synthetic fixtures; protected risk evaluation không đưa raw PII vào CI.
- Kiểm JSON/media/log/metadata/backup/vendor surfaces theo coverage thật.
- Quyết định release phải có policy version, owner, evidence và unknowns.

## 35. Mini-lab tổng hợp: kiểm thử bản xuất nghiên cứu dữ liệu học tập

### 35.1. Mục tiêu lab

Tạo mock service có bảng synthetic learners/attempts, một anonymization pipeline cho reporting và một privacy release gate. Kiểm direct identifiers, quasi-identifiers, field schema drift, small-cell disclosure, repeated exports, utility và cleanup. Không sử dụng dữ liệu thật hay tấn công identity của người học.

### 35.2. Dataset synthetic

```json
[
  {
    "learnerRef": "SYNTH-LEARNER-A1",
    "email": "learner.a1@example.test",
    "age": 22,
    "province": "NORTH-AREA",
    "courseGroup": "BACKEND",
    "enrolledAt": "2026-01-14T08:00:00Z",
    "score": 86,
    "completionState": "FINAL"
  },
  {
    "learnerRef": "SYNTH-LEARNER-B1",
    "email": "learner.b1@example.test",
    "age": 49,
    "province": "RARE-AREA",
    "courseGroup": "SPECIAL-COURSE",
    "enrolledAt": "2026-01-14T08:07:00Z",
    "score": 96,
    "completionState": "FINAL"
  }
]
```

Mở rộng fixture thêm nhiều rows để test k, l và cohort diversity. Những giá trị `RARE-AREA`, `SPECIAL-COURSE` được tạo giả để kiểm nguy cơ nhận diện theo tổ hợp hiếm.

### 35.3. Input/output contract

```yaml
mini_lab:
  input_ref: SYNTH-LEARNING-RECORDS-v1
  authorized_analyst: SYNTH-PRIVACY-REVIEWER
  output_audience: SIMULATED-RESEARCH-PARTNER
  privacy_policy_ref: SYNTH-RISK-CRITERIA-v2
  utility_policy_ref: SYNTH-COURSE-REPORT-v1
  candidate_fields:
    - age_band
    - province_group
    - enrollment_quarter
    - course_group
    - score_band
  forbidden_output_fields:
    - learnerRef
    - email
    - enrolledAt
    - supportNote
  release_mode: HOLD_UNTIL_EVIDENCE_APPROVED
```

`candidate_fields` vẫn có QIs, không tự khẳng định anonymous. Lab có thể thay candidate row-level bằng approved aggregate theo use case.

### 35.4. Thực hành

1. Tạo bảng source và populate synthetic data.
2. Xác định data dictionary: direct IDs, QIs, sensitive attributes.
3. Tạo candidate DTO/output schema với field allowlist.
4. Verify exact JSON serialization không có raw email/learnerRef.
5. Tạo age/region/quarter generalization theo rule.
6. Chạy SQL kiểm equivalence classes, min size và singleton count.
7. Bổ sung rare course/time vào threat model, tính lại risk.
8. Tạo nhóm nhiều records nhưng cùng score band để thấy giới hạn k.
9. Kiểm attribute diversity/concentration ở từng class.
10. Thiết kế suppression/aggregation có threshold giả lập được phê duyệt cho lab.
11. Tạo overlap giữa release Q1 và Q2, kiểm differencing.
12. Tạo synthetic canary trong free text và test redactor.
13. Tạo PDF từ sample report có synthetic text/metadata, kiểm không còn underlying forbidden values.
14. Thêm unapproved field `guardianPhone` vào source schema và test gate fail.
15. Viết JUnit property test cho null/outliers/Unicode và small cohorts.
16. So count distinct learners/attempts trước và sau biến đổi.
17. Đánh giá utility distribution/drift và subgroup bias.
18. Mô phỏng failed test in raw entity vào CI log; sửa logger/assertions.
19. Mock vendor recipient, verify chỉ nhận approved fields/copy/TTL.
20. Tạo staging candidate và cleanup test, kể cả khi job crash.
21. Mô phỏng old unredacted object version còn tồn tại, ghi unknown/cleanup decision.
22. Ghi release evidence có privacy/utility/coverage statuses.
23. Cho request sai role/tenant; phải không xem được candidate/source.
24. Đổi test threat model (external auxiliary info), trigger review lại.
25. Tổng hợp decision: APPROVE/HOLD/REJECT theo authority và evidence.

### 35.5. Output test report mẫu

```yaml
mini_lab_result:
  review_ref: ANON-LAB-SYNTH-017
  source: SYNTHETIC_ONLY
  test_cases_executed:
    - schema_allowlist
    - direct_id_canary
    - qi_group_sizes
    - sensitive_attribute_diversity
    - cross_release_overlap
    - aggregate_utility
    - logging_output_security
    - object_version_retention
  outcomes:
    schema_allowlist: PASS_IN_TESTED_SCOPE
    direct_id_canary: PASS_IN_TESTED_SCOPE
    qi_group_sizes: FAIL_FOR_INITIAL_CANDIDATE
    sensitive_attribute_diversity: REVIEW_REQUIRED
    cross_release_overlap: PARTIAL_COVERAGE
    aggregate_utility: PASS_FOR_DEFINED_TRENDS
    logging_output_security: PASS_AFTER_REFACTOR
    object_version_retention: VERIFY_PENDING
  release_decision: HOLD
  raw_identity_values_in_report: false
```

Không biến `PASS_AFTER_REFACTOR` thành chứng nhận production khi lab chưa chạy trong runtime thật. Reporting cần nêu source/transform/test versions, time, owner, recipient và coverage.

### 35.6. Positive test

Sau generalization/suppression hoặc aggregate design phù hợp, candidate phải giữ đúng utility cần cho course-completion trends, và được **mô phỏng** approved under policy. Không thiết kế lab sao cho privacy chỉ đạt bằng cách xóa hết dữ liệu không còn hữu dụng.

### 35.7. Negative test

Tạo một singleton và một stable ID lén thêm vào metadata; privacy gate phải block. Tạo one-person small cell xuất qua totals; test phải phát hiện. Tắt scanner giữa chừng; outcome phải UNKNOWN/INCOMPLETE chứ không PASS.

### 35.8. Bài học lab

**Mục tiêu của Test anonymization là một quyết định bảo vệ dữ liệu có căn cứ, không phải một tên file “anonymous.csv”.** Hãy chứng minh đúng criterion trong đúng scope và giải thích điều chưa thể chứng minh.

## 36. Checklist triển khai Test anonymization

### A. Mục đích, phạm vi và phân loại

- [ ] Có mục đích xử lý/chia sẻ cụ thể và recipient/audience được xác định.
- [ ] Phân biệt output dùng public, partner nghiên cứu, nội bộ hoặc protected enclave.
- [ ] Có field inventory: direct IDs, quasi-identifiers, sensitive attributes, derived data và metadata.
- [ ] Đã kiểm nested objects, free text, logs, media và historical release fields.
- [ ] Đã ghi data source, transformation, lineage, schema/version và owner.
- [ ] Đã giảm các fields/rows/time precision không cần trước transformation.
- [ ] Không coi masked/hashed/tokenized values tự là anonymous.
- [ ] Có threat model với auxiliary information và attacker capability phù hợp.
- [ ] Đã xét small cohorts, rare events và temporal fingerprints.
- [ ] Biết nguồn nào còn UNKNOWN/untested và đã có responsible owner.

### B. Thiết kế biến đổi và privacy criteria

- [ ] Có approved field allowlist và unknown-field rejection.
- [ ] Generalization/suppression được thiết kế cho purpose và QI set.
- [ ] Có min QI group size theo policy/context, không dùng k universal.
- [ ] Có sensitive attribute diversity/concentration review khi cần.
- [ ] Nếu dùng t-closeness, metric và threshold được định nghĩa phù hợp field.
- [ ] Có đánh giá linkage khi stable IDs còn và khi có nhiều releases.
- [ ] Có small-cell/complementary suppression hoặc query controls phù hợp.
- [ ] Có test null, outliers, rare categories, Unicode và temporal granularity.
- [ ] Hash/HMAC/token vault có purpose isolation, key/access/retention review.
- [ ] Nếu dùng DP, adjacency, sensitivity, contribution bounds, epsilon/delta/budget và mechanism được review.
- [ ] Không gọi arbitrary noise, regex masking hay stable hash là DP/anonymization proof.
- [ ] Test claims ghi rõ phạm vi/assumptions, không nêu “anonymous in all contexts”.

### C. Synthetic data và utility

- [ ] Test/unit/integration fixtures ưu tiên fully synthetic invented records.
- [ ] Không copy production rows rồi chỉ thay tên/email.
- [ ] Model-generated synthetic data có exact/near clone/membership risk review nếu sử dụng dữ liệu thật để huấn luyện.
- [ ] Source data chỉ đi vào protected evaluation khi purpose/authority phù hợp.
- [ ] Có utility tests cho business counts, distributions, temporal trends, edge cases.
- [ ] Không nhầm record count với count distinct people hoặc attempts.
- [ ] Có review bias do suppression/generalization ở các nhóm đủ điều kiện được phép kiểm.
- [ ] Utility thresholds có owner và purpose/version rõ.
- [ ] Privacy PASS nhưng utility FAIL không tự được publish.
- [ ] Synthetic generator outputs/seed/training snapshots có retention và audit phù hợp.

### D. SQL, Java, API và CI/CD

- [ ] SQL QI groups được tính trên correct release candidate và field set.
- [ ] SQL testing không đổ full production PII vào CI logs.
- [ ] Output DTO/schema mapping dùng explicit allowlist, không full entity serialization.
- [ ] Actual JSON serialization được kiểm, không chỉ DTO reflection.
- [ ] Error responses/exception messages không echo raw identities.
- [ ] Authn/authz và tenant scoping được test server-side cho source/candidate/output.
- [ ] Tests có synthetic canaries và fail khi forbidden value xuất ở output/logs.
- [ ] Có property-based/metamorphic tests cho group/risk edge cases.
- [ ] Schema/field drift kích hoạt reclassification/review trước release.
- [ ] JUnit assertion/CI snapshots không in expected/actual raw source data.
- [ ] CI branch/fork không có production credentials/data hoặc token vault access không phù hợp.
- [ ] Privacy report chỉ chứa safe metrics, evidenceRefs và scopes/limitations.

### E. Free text, media và AI

- [ ] Text detectors xử lý ngôn ngữ/Unicode/nested structures phù hợp, có false-negative limitation.
- [ ] Contextual rare descriptions được review theo threat model.
- [ ] PDF có kiểm searchable text, overlays, annotations và metadata.
- [ ] Office files có kiểm hidden sheets, comments, tracked changes, embedded objects.
- [ ] Images/video/audio có kiểm faces, voice, background, captions, EXIF/GPS/QR nếu áp dụng.
- [ ] OCR/transcription/redaction vendor terms và input logs được review.
- [ ] AI prompt/tool outputs/retrieved chunks/model responses không tự gửi raw fields không cần.
- [ ] Embeddings/vector index/feature stores có source lineage và retention.
- [ ] Provider AI training/secondary use terms được xác minh cho đúng product/account/version.
- [ ] Không tuyên bố model weights đã unlearn chỉ vì vector/input record bị xóa.

### F. Copies, retention và third parties

- [ ] Source/staging/candidate/failed outputs/approved export có classification và retention riêng.
- [ ] Temporary files, container volumes, notebooks và CI artifacts có owner/cleanup/TTL.
- [ ] Object versions, backups, CDN caches, exports và download links được kiểm khi cần.
- [ ] Delete requests khác postcondition verification và backup assurance.
- [ ] Restore/replay pipeline có deletion ledger reconciliation để không hồi sinh dữ liệu đã xóa.
- [ ] External recipients/contract/subprocessors có access và onward-transfer review.
- [ ] Vendor assurance được ghi đúng scope, không biến thành physical purge observed.
- [ ] Trường hợp có legal holds/obligations được xử lý trước destructive cleanup.
- [ ] Approved release không bị reuse cho mục đích/recipient mới khi chưa review.
- [ ] Hạn chế thu hồi offline public copies được báo rõ.

### G. Release decision, incident và giám sát

- [ ] Có review owner cho risk/utility/contract, không cho job tự approve bằng flag.
- [ ] Evidence manifest có source/transformation/test/threat model/policy/recipient versions.
- [ ] Outcome taxonomy phân biệt PASS_IN_SCOPE, FAIL, UNKNOWN, REVIEW_REQUIRED.
- [ ] Không công bố khi privacy/authorization critical gate còn FAIL/UNKNOWN.
- [ ] Có triggers re-review khi schema, population, audience, public auxiliary data hoặc release history đổi.
- [ ] Có logs/audits không chứa raw record list hoặc PII matched.
- [ ] Có incident runbook containment, protected evidence và impact assessment.
- [ ] Có kiểm API/log/CI/vendor outputs khi pipeline fail hoặc retry.
- [ ] Có metrics về scope coverage, test failures, release approvals và overdue test evidence review.
- [ ] Cuối mỗi review ghi rõ **điều đã kiểm, đối tượng có khả năng liên kết, residual risk, mức tiện ích và điều chưa thể xác minh**.

## 37. Ghi nhớ

**Test anonymization không phải bài toán tìm và xóa tất cả chuỗi trông giống email.** Một bản dữ liệu đã bỏ tên vẫn có thể tiết lộ người học qua `age + location + course + time`, rare events, stable hash, metadata, multiple releases, logs hoặc bản sao ở vendor. Kết luận phải dựa **mục đích chia sẻ, bên có thể truy cập, thông tin phụ, fields được công bố, phương pháp biến đổi và bằng chứng kiểm thử**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chuỗi thực hành là **kiểm kê và phân loại → xác định purpose/audience → giảm dữ liệu trước chuyển giao → threat model về identity/attribute/membership disclosure → áp kỹ thuật phù hợp (generalization, suppression, aggregation, tokenization, DP hoặc synthetic khi có căn cứ) → kiểm k/l/t/uniqueness/linkage theo phạm vi → kiểm utility/bias → kiểm actual JSON/PDF/media/log/CI/AI outputs và copies → ghi evidence/unknowns → chỉ phát hành khi được phê duyệt → monitor schema drift, release history, vendor retention và deletion**.

Ba điều cần nhớ:

1. **Đặt đúng tên mức bảo vệ.** Pseudonymization, hashing, masking, generalization và synthetic generation không mặc định đạt anonymization. Các chỉ số như k-anonymity hoặc DP chỉ có ý nghĩa với điều kiện được định nghĩa rõ.
2. **Privacy và utility phải được kiểm riêng.** Một dataset an toàn hơn nhưng sai về số người hoàn thành, mất nhóm quan trọng hoặc làm sai nghiệp vụ không tự có giá trị sử dụng; ngược lại utility cao không hợp thức hóa data disclosure.
3. **Kiểm toàn tuyến, không chỉ file cuối.** Logs, exception messages, DLQ, test artifacts, PDF text layers, backups, caches, vendor outputs và historical releases có thể giữ dữ liệu gốc. Không coi test PASS là bảo đảm vô hạn hoặc thay thế quyền truy cập, retention và trách nhiệm pháp lý.

**Tài liệu tham khảo định hướng:** Hướng dẫn privacy-by-design, de-identification và disclosure-control của các cơ quan/chuẩn được áp dụng theo từng ngành; nghiên cứu nền tảng về k-anonymity, l-diversity, t-closeness và differential privacy; NIST Privacy Framework; OWASP Data Protection, Logging, Authorization và API Security guidance; Java/JUnit/Spring Boot, PostgreSQL, document format và vendor AI/data-processing documentation. Các SQL/Java/YAML/JSON/Mermaid, test values, metrics và k/l/t examples trong bài **chỉ phục vụ học tập**, không phải phép chứng nhận dữ liệu vô danh, code production hoàn chỉnh hay tư vấn pháp lý. Trước khi áp dụng cần kiểm threat model, phương pháp, phiên bản công cụ, luật/hợp đồng, quyền và actual released artifacts.
