# Test environment copy: kiểm soát bản sao dữ liệu trong dev, test, staging và CI

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **bản sao dữ liệu trong môi trường kiểm thử (test environment copy)** là một tài sản dữ liệu cần quản trị, ngay cả khi bản gốc production đã có classification, masking và kiểm soát truy cập.
2. Phân biệt **synthetic data, curated fixtures, production-derived subset, sanitized copy, pseudonymized copy, anonymized dataset, full clone, backup restore và snapshot**; biết khi nào mỗi cách phù hợp.
3. Áp dụng **mục đích cụ thể, tính cần thiết theo field/record, phạm vi actor, quyền phê duyệt, thời hạn và nơi nhận** trước khi trích xuất dữ liệu.
4. Thiết kế pipeline **approved request → minimal extract → protected transformation → validation → isolated import → verify → delete**, tránh để raw production vượt qua boundary trước khi giảm dữ liệu.
5. Xác định rủi ro tái nhận diện qua **quasi-identifiers, stable tokens, join/linkage, rare records, free text, metadata, hình ảnh, tệp đính kèm và dữ liệu đa phương thức**.
6. Bảo vệ **secrets, access tokens, API keys, passwords, payment credentials, email/phone, webhooks, jobs, outbound connectors và service accounts** khỏi tác động thật khi chạy test.
7. Kiểm kê bản sao trong **DB, object storage, backups, replicas, logs, cache, search, events, CI artifacts, developer laptops, AI/RAG, notebooks và các công cụ bên ngoài**.
8. Thiết kế **data contract, transformation registry, deterministic ID mapping, referential integrity, privacy verification, environment IAM, retention, deletion và restore reconciliation**.
9. Viết **YAML policy, SQL minh họa, Java/Spring Boot-style pseudocode, Mermaid, Gherkin, bộ negative/positive tests và runbook** cho quy trình sao chép có kiểm soát.
10. Đọc kết quả kiểm thử một cách chính xác: **không phát hiện PII** hoặc **đã mask một số field** không tự chứng minh dữ liệu đã ẩn danh hay tất cả bản sao đã bị xóa.

> **Nguyên tắc:** Môi trường kiểm thử không tự có quyền nhận raw production data chỉ vì nó thuộc cùng tổ chức. Ưu tiên **synthetic data**, chỉ cân nhắc production-derived data khi có nhu cầu kiểm thử được chứng minh và phê duyệt. Một khi đã sao chép, bản sao cần **classification, purpose, access, retention, deletion, backup và audit** riêng.

Bài thuộc chương **Backup và bản sao** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến mục đích sử dụng và phạm vi chia sẻ; người học thực hành masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

**Phạm vi và giới hạn:** Các chu kỳ, thủ tục approval và ví dụ kỹ thuật trong bài là minh họa. Không có một ngưỡng masking, TTL hoặc căn cứ xử lý áp dụng chung cho mọi ngành và khu vực. Khi quy trình liên quan dữ liệu cá nhân thực, phải xác định quy tắc pháp luật, hợp đồng, privacy/security review và nghĩa vụ với người liên quan theo bối cảnh.

## 1. “Test environment copy” là gì?

**Test environment copy** là bất kỳ dữ liệu hoặc artifact nào có nguồn gốc từ hệ thống đang vận hành, được đưa sang môi trường dùng cho phát triển, kiểm thử, staging, thử nghiệm, điều tra hoặc đánh giá. Một bản copy có thể không phải là bản clone đầy đủ.

Ví dụ:

- Database dump production được restore vào staging.
- Một tập đơn hàng rút gọn được trích xuất cho integration tests.
- CSV xuất từ production rồi đưa vào laptop developer để debug.
- Tệp đính kèm ticket được đưa sang môi trường QA.
- Bản snapshot Redis phục vụ performance testing.
- Một tập query/response được lưu trong CI, APM hoặc notebook.
- Embeddings/vector chunks hoặc model evaluation traces tạo từ hồ sơ thực.

### 1.1. Không chỉ có “bản sao database”

Một request response được lưu vào test snapshot, một PDF đính kèm trong issue tracker hay một file log chứa email khách cũng là **bản sao thông tin** có thể cần bảo vệ.

### 1.2. Các môi trường có tính chất khác nhau

| Môi trường | Mục tiêu thường gặp | Rủi ro chính |
|---|---|---|
| Developer local | Debug và phát triển tính năng | Laptop, file tạm, backup cá nhân |
| Unit tests | Kiểm tra logic trong bộ nhớ | Fixture bị đưa vào Git |
| Integration tests | Tương tác database/broker/provider giả | Dump và artifacts còn sau run |
| CI/CD | Kiểm tra mỗi commit/build | Logs, caches, report, quyền runner |
| QA/Staging | Kiểm thử hệ thống gần production | IAM rộng, endpoint ngoài, copy lâu |
| Performance/Load | Sinh tải với khối lượng lớn | Dùng dữ liệu thật không cần thiết |
| Security testing | Đánh giá control/lỗi | Snapshot hoặc evidence rò rộng |
| AI/ML evaluation | Đánh giá model/retrieval | Prompt, dataset, trace, embedding copies |
| DR restore test | Xác minh phục hồi | Raw snapshot xuất vào môi trường ít quyền |
| UAT/training | Người dùng thử workflow | Dữ liệu thực lộ cho người ngoài mục đích |

Tên môi trường như staging hay sandbox **không tự mang bảo đảm bảo mật**. Phải xét thực tế IAM, network, region, logs, backup và người dùng có quyền.

## 2. Bản sao thử nghiệm trong data lifecycle

~~~mermaid
flowchart TD
    A["Production data inventory + classification"] --> B["Approved test purpose and necessity"]
    B --> C{"Synthetic data sufficient?"}
    C -- "Yes" --> S["Generate synthetic fixtures"]
    C -- "No, reviewed exception" --> D["Minimal scoped extraction"]
    D --> E["Transform within trusted boundary"]
    E --> F["Privacy and integrity validation"]
    S --> F
    F --> G{"Gate passed?"}
    G -- "No" --> Q["Quarantine / reject / cleanup"]
    G -- "Yes" --> H["Isolated test import"]
    H --> I["Controlled use, logging and temporary copies"]
    I --> J["Retention review and deletion"]
    J --> K["Verify artifacts, caches, backups, restore limitations"]
~~~

### 2.1. Bản sao là một purpose và một storage asset

Một tổ chức có thể được phép sử dụng dữ liệu để xử lý đơn hàng, nhưng **không có nghĩa** được tạo toàn bộ hồ sơ khách cho bất kỳ đội phát triển nào. Purpose TEST_PAYMENT_RECONCILIATION khác PURPOSE_DELIVERY, nên field necessity và recipient cũng khác.

### 2.2. “Đã backup” không đồng nghĩa “được restore ở test”

Backup có thể được tạo để recovery. Việc restore sang staging cho mục đích debug là **một thao tác sử dụng và tạo bản sao mới**, cần đánh giá riêng về quyền và phạm vi.

### 2.3. Quản trị cả đường trở về

Dữ liệu test có thể bị export ngược lên production, gửi email thật hoặc kích hoạt webhook. Biên **outbound** từ sandbox quan trọng tương đương biên **inbound**.

### 2.4. Lifecycle của bản sao không theo mặc định bản gốc

Một dataset test cần mục đích, người sở hữu, ngày tạo, hạn review, nơi lưu và cleanup riêng. Nếu raw source đủ điều kiện xóa, cần xem bản sao/derived artifacts có nằm trong scope delete/restriction hay không.

## 3. Phân biệt các loại dữ liệu thử nghiệm

| Loại | Tạo từ đâu | Ưu điểm | Giới hạn/rủi ro |
|---|---|---|---|
| **Synthetic** | Mô hình/quy tắc tự tạo | Không cần sao raw production | Có thể thiếu phân bố/edge cases thật |
| **Curated fixtures** | Tình huống giả thủ công | Dễ hiểu, deterministic | Coverage hạn chế nếu ít cases |
| **Generated at scale** | Data factory có constraints | Hữu ích performance/load | Độ thật của quan hệ/rare cases cần test |
| **Production-derived subset** | Trích records/fields thực | Phản ánh edge cases | Vẫn có thể là personal data |
| **Masked/sanitized copy** | Thay/xóa field từ nguồn thực | Giữ schema/quan hệ phần nào | Masking có thể reversible/linkable |
| **Pseudonymized copy** | Thay direct IDs bằng alias/token | Hỗ trợ joins, giảm hiển lộ trực tiếp | Mapping/linkage còn tồn tại |
| **Anonymized dataset** | Biến đổi nhằm giảm khả năng nhận diện | Có thể hỗ trợ một số phân tích | Cần đánh giá tái nhận diện trong bối cảnh |
| **Full production clone** | Copy gần nguyên bản | Fidelity cao | Rủi ro cao, quyền và số bản copy tăng |
| **Backup restore** | Snapshot/recovery artifact | Kiểm thử DR chính xác | Kéo theo secrets, PII, stale config |
| **Replay events/logs** | Dữ liệu giao dịch/lịch sử | Tái hiện dòng thời gian | Có thể phát dữ liệu/triggers thật |

### 3.1. Synthetic là lựa chọn mặc định

Đối với unit/integration/contract tests, nhiều lỗi có thể tái hiện bằng dữ liệu giả có khóa/quan hệ và giá trị biên. **Không yêu cầu dữ liệu thật khi có thể tạo fixture đủ kiểm thử.**

### 3.2. Sanitized không đồng nghĩa anonymous

Ẩn email bằng dấu sao nhưng vẫn giữ địa chỉ hiếm, ngày sinh, lịch sử giao dịch và order ID ổn định có thể cho phép nhận diện khi join với nguồn khác.

### 3.3. Pseudonymization không loại bỏ mọi nghĩa vụ

Nếu mapping được giữ ở vault hoặc token ổn định có thể liên kết giữa datasets, bản sao vẫn có thể thuộc phạm vi bảo vệ dữ liệu cá nhân. Không tự nâng nhãn lên PUBLIC.

### 3.4. Full clone cần xem như ngoại lệ có rủi ro cao

Nếu một DR exercise thực sự đòi hỏi dữ liệu giống production, thiết kế **isolated recovery environment**, quyền, encryption, egress, retention và hủy bản restore; không lấy sự thuận tiện của team test làm lý do mặc định.

## 4. Bắt đầu từ mục tiêu kiểm thử

Trước khi tạo bản sao, viết một câu rõ: **Điều gì đang cần kiểm chứng mà dữ liệu giả không đáp ứng được?**

Ví dụ:

- Test query planner với cardinality và skew tương tự dữ liệu thật.
- Kiểm tra migration trên schema/constraint phức tạp.
- Tái hiện lỗi từ một record có cấu trúc hiếm.
- Kiểm thử hiệu năng với phân bố kích thước tệp.
- Kiểm tra DR recovery time/consistency.
- Đánh giá model fairness/accuracy theo khuôn khổ được phê duyệt.

### 4.1. Chọn mức fidelity tối thiểu

| Nhu cầu | Có thể dùng | Không cần mặc định |
|---|---|---|
| Validate JSON schema | Synthetic fixtures | Customer profiles thật |
| Test foreign keys | Synthetic relational graph | Full customer/order clone |
| Load test | Generated scale/skew | Raw email/phone/address |
| Reproduce rare bug | Sanitized minimal case | Dump toàn tenant |
| Payment integration | Sandbox card/token hợp lệ cho test | Payment credentials thật |
| Email workflow | Fake recipient + local catcher | Email khách production |
| Geospatial algorithm | Synthetic coords hoặc generalized location | GPS history chính xác của người thật |
| AI response test | Synthetic prompts và curated evals | Raw conversation history |
| Disaster recovery | Controlled restore trong isolated environment | Restore trực tiếp vào staging mở public |

### 4.2. Không lấy “có thể cần về sau” làm purpose

Mỗi field được mang sang test phải có lý do theo mục tiêu hiện tại. Nếu công cụ cần chọn một số records để tái hiện lỗi, không trích 100% production chỉ để khỏi phân tích.

### 4.3. Ghi dữ kiện trước khi xin phép

Tối thiểu mô tả: feature/test, schema, data categories, volume, tenants, transformation plan, target environment, người truy cập, deadline và cleanup method.

## 5. Ma trận field necessity theo use case

Giả sử hệ thống Order Platform chứa:

~~~text
order_id
tenant_id
customer_id
customer_email
recipient_phone
shipping_address
payment_reference
order_status
product_group
support_note
created_at
delivery_assignment
~~~

| Field | Contract test | Load test | Migration test | Support bug reproduction |
|---|---|---|---|---|
| order_id | Synthetic | Synthetic | Opaque remapped | Opaque remapped |
| tenant_id | Synthetic A/B | Synthetic distribution | Remapped | Scoped synthetic tenant |
| customer_id | Synthetic | Synthetic | Stable per dataset alias | Stable alias if necessary |
| customer_email | Fake example.invalid | Fake | Omit/replace | Omit unless strictly needed |
| recipient_phone | Fake placeholder | Fake | Omit/replace | Omit unless needed |
| shipping_address | Fake address | Synthetic region | Generalize/replace | Only minimal representative case |
| payment_reference | Sandbox reference | Synthetic | Replace | Fake test-only reference |
| order_status | Known enums | Weighted generated data | Retain if necessary | Relevant status values |
| product_group | Fake catalog | Distribution model | Retain/recode | Relevant category only |
| support_note | Curated fake text | Synthetic text lengths | Remove/sanitize | Narrowly reviewed excerpt |
| created_at | Synthetic timeline | Generated distribution | Coarsen/shift where allowed | Relative timestamp if adequate |
| delivery_assignment | Synthetic relation | Generated graph | Remapped | Synthetic assigned/unassigned |

Đây là **ma trận minh họa**. Các phép biến đổi có thể thay đổi ý nghĩa nghiệp vụ hoặc chất lượng phép đo, nên test owner phải kiểm tra fidelity.

### 5.1. Đơn vị giảm dữ liệu

- **Field:** không thu email nếu chỉ cần status.
- **Row:** chỉ lấy records đủ tái hiện.
- **Tenant:** không trộn tất cả tenants.
- **Time:** chỉ khoảng thời gian cần.
- **Precision:** ngày/tháng thay timestamp chính xác nếu phù hợp.
- **Relationship:** giữ FK cần, bỏ link ngoài mục đích.
- **Volume:** số lượng đủ cho coverage, không mặc định toàn DB.
- **Content:** thay free text bằng synthetic examples.

### 5.2. Khi cần giữ distribution

Có thể dùng aggregate statistics được duyệt hoặc tạo synthetic dataset có distribution mô phỏng. Phải kiểm tra small groups, rare values và membership leakage; các histogram thống kê có thể tiết lộ nếu tập nhóm quá nhỏ.

## 6. Data classification và môi trường nhận dữ liệu

### 6.1. Nhãn nguồn không biến mất do copy

Các field như PERSONAL_CONTACT, PERSONAL_LOCATION, FINANCIAL_REFERENCE, SECRET và FREE_TEXT_POTENTIALLY_SENSITIVE cần được xử lý theo classification. Một bản copy chưa xác minh transformation vẫn phải được bảo vệ ở mức tương ứng với dữ liệu nguồn.

### 6.2. Data label của output phải đánh giá lại

Sau khi được transform, classification của dataset test cần do owner/policy review, không tự gán PUBLIC chỉ vì đã chạy script masking.

### 6.3. Unknown fields không tự an toàn

Khi schema có field mới, pipeline dùng SELECT * có thể chuyển trường đó sang test mà không chạy transformer. Cần **deny/hold unknown fields**, schema drift detection và approval trước khi thay đổi allowlist.

### 6.4. Bảo vệ cả metadata

File name, object key, exception stack, DB comments, column defaults, audit trail, tags và user references có thể chứa PII hoặc secrets. Data contract không chỉ là các cột phổ biến.

### 6.5. Dữ liệu dẫn xuất có thể còn nhạy cảm

Risk scores, location clusters, purchase segments, embeddings và stable tokens có thể liên kết với cá nhân. Test environment copy phải bao gồm derived assets trong data map.

## 7. Approval và accountability trước khi copy

Một quy trình có trách nhiệm thường phân biệt:

| Vai trò | Trách nhiệm |
|---|---|
| Requester/test owner | Mô tả bug/test, lý do cần dữ liệu |
| Data owner | Phê duyệt field/row/purpose và tính cần thiết |
| Privacy/security reviewer | Đánh giá rủi ro, re-identification, controls |
| Source platform owner | Bảo vệ extraction boundary |
| Transformation pipeline owner | Duy trì transform/validation rules |
| Target environment owner | IAM, network, cleanup, backup, monitoring |
| Auditor/incident responder | Evidence và xử lý sai phạm theo scope |

### 7.1. Approval có phạm vi

~~~text
request_id
test_purpose_reference
source_asset_and_version
approved_field_and_record_scope
data_categories
transform_policy_version
target_environment_and_region
authorized_users_and_workloads
allowed_outputs_and_external_recipients
expiry_or_review_trigger
cleanup_and_verification_owner
exception_approval_reference
~~~

Approval phải được ràng buộc với đúng dataset/version, không là quyền tạo vô hạn production clones.

### 7.2. Không cho một người tự xin, tự duyệt, tự phát full dump

Tách requester/approver/executor phù hợp rủi ro. Nếu dùng break-glass cho khẩn cấp, cần identity mạnh, scope, expiry, audit và post-review.

### 7.3. Clone không được bắt đầu chỉ vì có quyền DBA

Admin source DB có thể backup vì availability, nhưng restore sang sandbox là một purpose/recipient mới. Quyền thao tác cơ sở dữ liệu không phải quyền tái sử dụng dữ liệu tùy mục đích.

### 7.4. Khi không xác định được authority

Nếu purpose hoặc owner chưa rõ, hoãn extraction/review thay vì mặc định allow vì đó là môi trường nonproduction.

## 8. Threat model của test environment copy

| Threat | Đường rò | Kiểm soát |
|---|---|---|
| Full clone quá rộng | Đưa mọi khách sang staging | Minimal extract/synthetic first |
| Raw data vượt boundary trước mask | Dump vào laptop rồi mới sanitize | Transform trong trusted source zone |
| Email/phone thật còn trong DB | Sandbox gửi thông báo | Replace contacts + outbound block |
| Production secrets | Ứng dụng test gọi được prod | Remove/rotate/re-provision secrets |
| Public object storage | Dump/CSV mở qua URL | Private IAM, no public ACL |
| CI artifacts | Report/screenshots chứa PII | Synthetic fixtures, artifact retention |
| Stable pseudonyms | Join lại với source/other datasets | Domain-specific mapping, review |
| Rare records | Tái nhận diện qua kết hợp | Suppress/generalize, risk assessment |
| Unstructured free text | Regex bỏ sót | Content review/scan + synthetic replacements |
| Hidden PDF/XLSX content | Metadata/layers/worksheets | Format-specific sanitization |
| Webhook/email jobs | Gửi tới hệ thống thật | Kill switch, fake sinks, egress deny |
| Backup/snapshot copy | Clone tạo các bản raw khác | Separate backup/restore policy |
| Cross-tenant dev access | Team A đọc tenant B | Scoped access, isolation |
| External vendor SaaS | Dùng dữ liệu test ngoài hợp đồng | Recipient review |
| AI/evaluation traces | Prompt và embedding copies | Minimal synthetic data, AI inventory |
| Data import ngược | Test data làm bẩn prod | Isolated credentials/network |
| Retention không owner | Dataset tồn tại vô hạn | TTL/review + verified cleanup |
| Stale restore | Hồi sinh records đã xóa | Current deletion ledger reconciliation |

### 8.1. Phân biệt leakage và business side effects

Một sandbox có thể vừa rò dữ liệu, vừa gây tác động thật như gửi SMS, tạo giao dịch, gọi webhook vận hành, ghi ticket hoặc đồng bộ CRM. **Prevent outbound effects** là một phần không thể thiếu của môi trường thử nghiệm.

### 8.2. Nguy cơ false confidence

Một vài test regex không phát hiện email không có nghĩa dataset đã vô danh. Dữ liệu có thể bị encode, gắn ở JSON nested, PDF metadata hoặc nhận diện qua tổ hợp thuộc tính.

## 9. Kiến trúc pipeline sao chép có kiểm soát

~~~mermaid
flowchart TD
    R["Approved test data request"] --> P["Policy: purpose/fields/rows/target"]
    P --> S{"Synthetic sufficient?"}
    S -- "Yes" --> F["Synthetic data factory"]
    S -- "No" --> E["Trusted source-side scoped extractor"]
    E --> T["Transform inside protected boundary"]
    T --> V["Schema/privacy/fidelity validators"]
    F --> V
    V --> G{"All gates pass?"}
    G -- "No" --> Q["Quarantine and secure cleanup"]
    G -- "Yes" --> X["One-way transfer to isolated test store"]
    X --> I["Disable real integrations + replace credentials"]
    I --> U["Controlled test workloads"]
    U --> O["Logs, caches, artifacts and new copies"]
    O --> L["Lifecycle registry + retention + cleanup"]
    L --> D["Deletion verification and restore safeguards"]
~~~

### 9.1. Transform trước khi dữ liệu đến target

Lý tưởng: extractor trong vùng production/trusted security domain chỉ xuất **approved sanitized representation**, không ghi raw dump tạm lên developer laptop hoặc CI runner.

### 9.2. Không nhận dữ liệu nếu chưa có verdict

Nếu validation chưa thể xác định dataset đạt yêu cầu, giữ artifact trong vùng cách ly có quyền chặt và retention riêng; không import thử rồi “xóa sau nếu lỗi”.

### 9.3. Tách control plane và data plane

- **Control plane:** request ID, approval, data category, transform version, manifest, outcomes.
- **Data plane:** bytes của dataset, được bảo vệ và không công bố cho reviewer không có quyền.
- **Evidence plane:** schema/check IDs, decisions, hashes/references với quyền/retention.
- **Test runtime:** nơi import bản đã được duyệt, không mặc định có raw extraction privileges.

### 9.4. Cần kế hoạch quarantine thất bại

Nếu sanitizer crash hoặc chạy thiếu field, artifact raw/sanitized một phần vẫn có thể nằm trong temp bucket. Tạo **cleanup/incident procedure**, không chỉ try/finally trong một script.

## 10. Extract tối thiểu từ source

### 10.1. Chỉ dùng các field cần

~~~sql
-- Minh họa cho một tập dữ liệu thử chuyển trạng thái đơn.
SELECT
    order_id,
    order_status,
    product_group,
    created_at
FROM orders
WHERE tenant_id = :verified_tenant_scope
  AND created_at >= :approved_start
  AND created_at < :approved_end;
~~~

**Chú ý:** Query này vẫn chứa identifiers và timestamps; output chưa là dataset sanitized. Các tham số phải lấy từ approval/context đáng tin và transform/verification còn phải chạy.

### 10.2. Tránh SELECT *

~~~sql
-- Không nên dùng cho một dataset chỉ cần status.
SELECT * FROM orders;
~~~

Một field mới như customerNationalId, freeTextNote hay accessToken có thể được thêm vào entity và tự đi vào bản sao nếu pipeline không có allowlist.

### 10.3. Hạn chế số records và sampling

Sampling theo tỷ lệ không tự an toàn; một record hiếm trong mẫu nhỏ vẫn có thể tái nhận diện. Nếu cần test skew, tạo **synthetic distribution** hoặc review đặc tính nhạy cảm của tập mẫu.

### 10.4. Không export mọi tenant để test một bug

Một lỗi ở một luồng giao hàng có thể tái hiện bằng vài bản ghi synthetic/được transform, không cần trích dữ liệu của tất cả tenants.

### 10.5. Khi cần quan hệ nhiều bảng

Extract phải xét FK, order/customer/ticket relations và field-level policy của từng bảng. Không cố giữ full CustomerEntity chỉ để foreign key còn join được.

## 11. Biến đổi dữ liệu theo category và purpose

Không có một hàm mask áp dụng đúng cho email, địa chỉ, account number, ghi chú tự do, ảnh, timestamps và behavioral history. Nên có **transformation registry** theo field, dataset, category và mục tiêu test.

### 11.1. Các chiến lược

| Dữ liệu | Chiến lược cân nhắc | Điểm cần kiểm chứng |
|---|---|---|
| Customer email | Thay bằng địa chỉ giả có domain dành cho test | Không có email thật; không gửi ra internet |
| Phone | Thay bằng số giả/định dạng giả do hệ thống test quy định | Không trùng thuê bao thật có thể liên hệ |
| Shipping address | Địa chỉ synthetic hoặc vùng tổng quát | Không còn địa chỉ hiếm có thể nhận diện |
| Name | Tên giả độc lập với người thật | Không lộ trong notes/filename |
| Birth date/age | Chuyển sang age band nếu đủ | Không vô ý giữ ngày sinh chính xác |
| Financial reference | Sandbox-only reference | Không có credential thanh toán thật |
| Password hash | Không copy; cấp test account mới | Không reuse hash production |
| Access/refresh token | Hủy bỏ/thay bằng fake nonfunctional token | Không kết nối lại prod |
| IP/device IDs | Replace/generalize theo mục tiêu | Không giữ stable cross-domain linkage |
| Geolocation | Synthetic coordinates hoặc coarsen | Không suy ra nơi cư trú thật |
| Free text | Curated synthetic narrative hoặc review sâu | Không sót PII/secret trong text |
| File binary | Synthetic artifact cùng type/size/features | Không còn metadata/embedded data |
| Order status | Giữ enum/logic khi không nhạy cảm theo bối cảnh | Test state machine không bị phá |
| Timestamps | Shift theo group hoặc generate, nếu phù hợp | Giữ ordering mà giảm uniqueness |
| IDs/FKs | Dataset-scoped mapping | Quan hệ đúng, mapping không lộ |
| Derived score | Recompute từ synthetic hoặc scope review | Không coi score vô hại |

### 11.2. Omit và replace thường mạnh hơn che một phần

Nếu không cần email để test thanh toán, **không mang cột email sang**. Nếu test cần validation email, tạo email giả theo pattern; không chuyển email thật thành kiểu giữ chữ đầu/cuối.

### 11.3. Masking là transformation, không luôn là deletion

Ký tự dấu sao hoặc redaction ở UI không bảo đảm backing JSON, text layer, file metadata hay snapshots không còn original. Cần validation trên **artifact thực sự được chuyển**.

### 11.4. Giữ tính hợp lệ nghiệp vụ

Thay cùng một customer ID bằng những ID khác nhau ở Orders và Tickets có thể phá FK. Ngược lại, giữ original ID có thể cho phép join với dữ liệu public hoặc production. Sử dụng **dataset-scoped deterministic mapping** khi thật sự cần quan hệ.

### 11.5. Không biến dữ liệu giả thành dữ liệu có hiệu lực

Ví dụ fake payment credential, phone và API token phải được thiết kế để **không thanh toán, không xác thực, không liên hệ người thật** trong các hệ thống ngoài. Tránh random số hợp format rồi vô tình trùng account/number thật.

## 12. Pseudonymization và deterministic mapping

### 12.1. Vì sao cần ổn định trong một dataset?

Một khách có order và ticket cần remap nhất quán để test join:

~~~text
Production:
customer_A -> orders_A1, orders_A2 -> ticket_A1

Test dataset:
test_customer_17 -> test_order_37, test_order_38 -> test_ticket_11
~~~

Các aliases phải mới, chỉ dùng trong phạm vi test và không chứa original IDs.

### 12.2. Mapping registry

~~~text
mapping_namespace
dataset_run_reference
source_key_reference
synthetic_identifier
transform_version
created_at
expiry_policy_reference
~~~

**Cảnh báo:** Mapping bảng từ original ID sang test ID là dữ liệu có độ nhạy cao. Không chuyển mapping sang test zone trừ khi có căn cứ đặc biệt; ưu tiên thực hiện mapping trong vùng bảo vệ nguồn và chỉ export alias.

### 12.3. Deterministic hash không tự ẩn danh

Hash không khóa của email/phone thường dễ bị đoán đối với domain giá trị hạn chế. HMAC với khóa được bảo vệ có thể giảm khả năng dò đoán nhưng output vẫn có khả năng liên kết và mapping policy cần được kiểm soát. **Không tuyên bố HMAC cho phép bỏ mọi kiểm soát dữ liệu cá nhân.**

### 12.4. Domain separation

Nếu dùng pseudonyms ổn định toàn tổ chức, các nhóm có thể join datasets ngoài scope. Nên cân nhắc alias theo **dataset/purpose/recipient/tenant** để hạn chế linkability.

### 12.5. Referential integrity và uniqueness

Mapping cần đảm bảo:
- Same input key trong cùng namespace cho same output alias.
- Different source entities không bị collision trong phạm vi test.
- FK ở bảng con trỏ tới đúng parent alias.
- Composite keys và multi-tenant IDs không bị trộn.
- Mapping được kiểm tra trên dataset trước khi import.

### 12.6. Rotate và delete mapping

Mapping có thể cần tồn tại ngắn để tái tạo test hoặc phục vụ correction, nhưng không mặc định giữ vô hạn. Khi không cần, xóa theo retention policy, đồng thời đánh giá còn những derived aliases/linkage nào có thể tồn tại.

## 13. Đánh giá khả năng tái nhận diện

### 13.1. Direct vs quasi-identifiers

- **Direct identifiers:** email, phone, tên, official ID.
- **Quasi-identifiers:** tổ hợp tuổi, ZIP, nghề, vùng, thời gian hiếm.
- **Sensitive attributes:** sức khỏe, tài chính, hành vi hoặc thuộc tính được phân loại.
- **Linkability keys:** stable tokens, hashes, order IDs, device IDs.

Xóa direct identifiers chưa đủ khi nhiều quasi-identifiers vẫn cùng mô tả một người hiếm gặp.

### 13.2. Tập con nhỏ đôi khi nhạy cảm hơn

Một bản sao chỉ có vài trường hợp hiếm, được chọn để debug, có thể rất dễ đối chiếu với sự kiện công khai hoặc log nội bộ. Không suy “dataset càng nhỏ càng anonymous”.

### 13.3. Mô hình kiểm tra rủi ro

~~~text
Inputs:
  data categories and rare combinations
  potential external auxiliary datasets
  linkability across systems
  attacker access and capabilities
  release recipients and environment controls
  possibility of future data enrichment

Outputs:
  residual re-identification risk
  whether additional suppression/generalization needed
  restrictions on permitted use/retention
  review and verification requirements
~~~

Đây là framework đánh giá, không phải một công thức cho ra bảo đảm tuyệt đối.

### 13.4. K-anonymity và giới hạn

Các kỹ thuật như k-anonymity có thể hữu ích khi thích hợp, nhưng không tự ngăn attribute disclosure, background knowledge, composition hay differencing. Không coi việc k đạt một ngưỡng bất kỳ là kết luận pháp lý chung.

### 13.5. Differential privacy nếu có

Nếu chia sẻ statistics để sinh synthetic distribution, một cơ chế Differential Privacy cần xác định unit of protection, neighboring datasets, sensitivity, contribution bounds, privacy budget và composition. Thêm noise tùy ý không tương đương DP.

### 13.6. Output nguy hiểm qua lần kết hợp

Một test dataset đã transform có thể được join với production customer list bởi developer có quyền cao. Cần cả **technical isolation, scoped aliases, policy và monitoring**, không chỉ transformation.

## 14. Giữ tính nhất quán của dữ liệu thử nghiệm

### 14.1. Tại sao không thay ngẫu nhiên từng field?

Một Order có shipping method STORE_PICKUP nhưng vẫn có address bắt buộc có thể làm test logic thất bại. Một PaymentRefund phải tham chiếu transaction đã tồn tại; nếu token random không liên kết, test trở nên vô ích.

### 14.2. Quy tắc toàn vẹn

| Quan hệ | Bất biến ví dụ |
|---|---|
| Order → Customer | Mỗi order được liên kết đúng một synthetic customer |
| Order → OrderItems | orderId tồn tại; số lượng nhất quán |
| Refund → Payment | Refund trỏ sandbox payment record hợp lệ |
| Ticket → Order | Ticket tham chiếu đúng order alias |
| Partner assignment | Partner đúng tenant và state |
| Timestamp lifecycle | createdAt không sau completedAt khi business cấm |
| Contact channel | Chỉ fake channel có khả năng test |
| Geography | Region/zip/time-zone vẫn hỗ trợ scenario |
| State machine | Không sinh trạng thái bất hợp lệ trừ negative test |

### 14.3. Preserve distribution khi cần nhưng không giữ danh tính

Với load testing có thể cần skew, số quan hệ, file sizes hoặc order items distribution. Có thể sinh graph synthetic dựa trên statistics đã được duyệt thay vì mang raw identifiers.

### 14.4. Đừng giữ chính xác mọi timestamp nếu không cần

Timestamp rất cụ thể kết hợp vài thuộc tính có thể đủ nhận diện. Khi test chỉ cần relative ordering, có thể shift theo entity/group để giữ quan hệ thời gian, nhưng cần review tác động lên tính đúng và timezone logic.

### 14.5. Referential integrity test không phải privacy test

Một copy có FK hợp lệ vẫn có thể lộ PII. Và một dataset được mask mạnh nhưng phá FK có thể không đáp ứng mục tiêu kiểm thử. Phải có **privacy gate và fidelity gate độc lập**.

### 14.6. Nulls, duplicates, invalid values

Synthetic fixtures nên bao gồm null, missing, duplicate, Unicode, boundary lengths và erroneous states khi test yêu cầu; không vì dữ liệu sanitized đẹp hơn production mà bỏ sót lỗi cần phát hiện.

## 15. Free text, attachments và dữ liệu phi cấu trúc

### 15.1. Field có tên vô hại vẫn có dữ liệu nhạy cảm

Các field như message, note, description, filename, exceptionText và comments có thể chứa email, phone, address, password hoặc thông tin cá nhân do user nhập.

### 15.2. Regex không đủ

Một detector nhận email theo pattern có thể bỏ sót tên riêng, địa chỉ viết bằng lời, tiếng Việt với dấu, dữ liệu có encoding và định danh domain-specific. Cần:
- Loại bỏ hoàn toàn free text nếu không cần.
- Thay bằng curated synthetic text.
- Dùng detector đa phương pháp khi có căn cứ.
- Human review theo quyền và phạm vi.
- Kiểm tra false negatives với test set phù hợp.

### 15.3. PDF và spreadsheet

Tệp có thể giữ:
- Text layer phía dưới ô che.
- Metadata author/title/last editor.
- Embedded attachment.
- Comments/notes.
- Hidden worksheets/columns.
- Change tracking và revision.
- Form values và annotations.

Một file nhìn được che trong preview chưa chắc đã được **redact dữ liệu ở biểu diễn thực**.

### 15.4. Ảnh, âm thanh và video

Screenshot có thể chứa inbox/email hoặc biển số; ảnh có EXIF GPS; audio/video có lời nói nhạy cảm. Nếu test chỉ cần kích thước/định dạng, tạo synthetic media. Nếu cần test pipeline đa phương thức, thiết kế review theo file type và giới hạn thu thập.

### 15.5. Archives

ZIP/TAR có thể chứa nested files, hidden artifacts hoặc path names nhạy cảm. Scan theo manifest và định dạng; áp giới hạn depth/size để tránh zip bomb. **Unscannable** là trạng thái chưa đủ thông tin, không phải CLEAN.

### 15.6. Giữ file test đã duyệt

Nếu bug thật chỉ xuất hiện trên một malformed PDF, có thể tạo một tệp synthetic tái hiện cấu trúc lỗi thay vì giữ toàn hợp đồng thật. Nếu không thể, dùng controlled enclave và chỉ những người có authority.

## 16. Credentials, secrets và dữ liệu xác thực

### 16.1. Không copy production secrets

Các bản sao có thể chứa:

- API keys, service credentials, connection strings.
- Access/refresh tokens, sessions, cookies.
- Password hashes và recovery material.
- Certificate private keys.
- OAuth client secrets.
- HMAC/encryption keys.
- Payment provider credentials.
- Messaging platform tokens.
- Signed download URLs còn hiệu lực.
- Cloud metadata hoặc bootstrap credentials.

Không chỉ thay giá trị trong application.yml; secrets có thể nằm trong database, env vars, backup, user preferences, integration config và log.

### 16.2. Password hash không an toàn để mang sang test

Dù không có plaintext, hash production có thể bị brute-force hoặc reused trong test auth service, cho phép đăng nhập bằng credential thật nếu mật khẩu còn hiệu lực. Nên tạo test users mới với identity/test secrets riêng.

### 16.3. Token phải không có hiệu lực

Thay raw token bằng chuỗi giả dễ nhận biết, không thuộc issuer production và không thể dùng trên provider thật. Đừng dùng random string trùng chuẩn rồi vô tình được upstream chấp nhận.

### 16.4. Key rotation khi có sự cố

Nếu một bản sao đã vô tình chứa active secret ở môi trường ngoài scope, xóa file không luôn đủ. Cần đánh giá **revoke/rotate**, phạm vi log/CI/backup, hoạt động truy cập và incident response.

### 16.5. Không sao chép định danh thiết bị/xác thực

Production MFA enrollment, device tokens, security questions, trusted-device IDs và magic links không nên mang sang staging để test login. Xây dựng identity fixtures trong hệ thống giả hoặc IdP sandbox.

### 16.6. Fake secrets không nên bị log tràn lan

Dữ liệu giả vẫn cần dọn theo lifecycle, và log nên được giảm để tránh biến thói quen log raw credentials thành thiết kế production.

## 17. Tách môi trường và chặn tác động outbound

### 17.1. Ranh giới tối thiểu

~~~mermaid
flowchart LR
    P[("Production source")] --> T["Trusted scoped extraction + transform"]
    T --> G{"Privacy/fidelity gate"}
    G -- "Fail" --> Q["Isolated quarantine"]
    G -- "Pass" --> S[("Private test data store")]
    S --> A["Test applications"]
    A --> M["Mock email/SMS/payment/webhooks"]
    A --> L["Test-only logs/APM"]
    A -. "Denied by egress policy" .-> E["Production/external endpoints"]
~~~

### 17.2. Egress deny-by-default

Chạy thử trên dữ liệu đã biến đổi vẫn có thể gây side effect. Nên chủ động chặn:
- Email/SMS push ra bên ngoài.
- Payments/refunds/settlements.
- Production webhooks/CRM/ticket creation.
- Partner API calls.
- Cloud object sharing/public links.
- AI/provider endpoints chưa được phê duyệt.
- Data replication hoặc sync jobs ngược production.

### 17.3. Fake sinks hữu ích

Có thể dùng local mail catcher, mock HTTP servers, payment sandbox, synthetic phone channels và internal queue. Nhưng phải cấu hình xác nhận **test client chỉ có credential và URL của test**, không dựa vào tên class.

### 17.4. Không chỉ sửa DNS

DNS rewrite có thể bị bypass bằng IP tĩnh, proxy, library riêng hoặc cached address. Network egress controls, IAM separation, credential scoping và end-to-end tests phải phối hợp.

### 17.5. Loại bỏ schedule và background jobs nguy hiểm

Sau restore clone, cron, CDC, billing scheduler, report exports, notification retry, cleanup hoặc customer sync có thể tự chạy. **Disable trước khi mở app/worker traffic**, review theo job inventory, rồi chỉ bật các jobs cần test với dữ liệu giả.

### 17.6. Không để môi trường test gọi lại production

Test DB credentials không nên có quyền ghi production; test workload identities, queues, object storage và webhooks phải tách. Tránh dùng production signing keys khiến staging token có hiệu lực ở production.

## 18. Database dump, snapshot và restore vào test

### 18.1. Backup phục vụ recovery khác test copy

Một snapshot được tạo để DR không tự được phép restore thành môi trường test. Restore có thể mang theo **raw PII, roles, grants, secrets, triggers, service endpoints và data retention state**.

### 18.2. Các bước an toàn ở mức khái quát

1. Review thật sự cần snapshot thay synthetic không.
2. Xác nhận owner và approval của source/target.
3. Chuẩn bị isolated restore zone không có public ingress/egress.
4. Disable app workers/integrations trước khi restore.
5. Restore vào encrypted, access-restricted target.
6. Chạy controlled transform/sanitization khi cần theo boundary.
7. Revoke/replace secrets, tokens, permissions và outbound config.
8. Validate privacy, schema/fidelity và effective IAM.
9. Chỉ mở test access sau gate PASS.
10. Quản lý backup/clone/tạm files và cleanup.

**Ưu tiên:** Nếu thực hiện transformation ở trusted production zone trước transfer là khả thi, nên dùng luồng đó để raw không tới target. Nếu cần restore raw vào enclave để transform, enclave phải được quản lý như **nơi xử lý raw nhạy cảm**, không coi là staging thông thường.

### 18.3. Snapshot và incremental restore

Full snapshot có thể cần incremental logs/WAL/binlogs để nhất quán. Những log đó cũng chứa data changes, kể cả PII đã bị xóa sau snapshot. Quản lý authorization/retention và cleanup của artifacts phục hồi.

### 18.4. Không bỏ qua database grants

Một clone có thể đem theo production roles, grant PUBLIC, superuser accounts, extensions, foreign data wrappers, scheduled jobs hoặc links sang database khác. Quét/cấu hình lại trước khi test access.

### 18.5. Database triggers và links

Khi import, trigger có thể gọi external URL hoặc bảng ngoại. Đặt network/credential restrictions trước; không chỉ “tắt email job” mà quên database functions và event hooks.

### 18.6. Một restore không có hiệu lực vô hạn

Test dataset phải có approved expiry, backups/incrementals inventory và owner. Không giữ raw restore để “tiện khi cần lại”.

## 19. Object storage, data lake và file-level copies

### 19.1. Một bản copy có thể nhiều versions

Object storage có thể bật versioning, replication, lifecycle, legal hold, thumbnails/preview hoặc CDN. Xóa current object pointer không nhất thiết xóa versions, replicas và backups.

### 19.2. Metadata là dữ liệu

Object key như customer-email/file-name, EXIF, tags, user metadata, access logs và manifest có thể tiết lộ thông tin. Sanitization phải xem cả nội dung lẫn metadata/ACL.

### 19.3. Export files

Một CSV/XLSX/PDF được sinh từ data test cũng là bản sao downstream. Quản lý:
- File contents và hidden elements.
- Download links và expiry.
- Egress/recipient.
- Retention/cleanup.
- Index/search references.
- Access logs không chứa giá trị nhạy cảm.

### 19.4. Prefix riêng không đủ

Object path /test/ không tự private. Xác nhận bucket policy, access points, public access block, signed URLs, encryption/key policy và principal permissions.

### 19.5. Shared workspace

Không đẩy raw dumps lên issue tracker, chat, shared drive hoặc personal bucket để tiện review. Khi cần trao đổi, dùng metadata/evidence an toàn hoặc approved secure review.

### 19.6. Small files cũng có rủi ro

Một tệp nhỏ chứa một customer hiếm có thể nhạy cảm hơn một aggregate lớn. Volume không phải thước đo duy nhất.

## 20. Streams, CDC, event replay và message brokers

### 20.1. Không replay production messages một cách mù

Một event chứa shippingAddress, email, payment reference hoặc full CustomerEntity không được đưa thẳng vào test broker mở quyền. Nó cũng có thể kích hoạt consumer/webhook thực.

### 20.2. Sanitized event contract

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "eventVersion": 2,
  "tenantReference": "DEMO_TENANT_A",
  "orderReference": "DEMO_ORDER_A",
  "newStatus": "IN_DELIVERY"
}
~~~

Đây là synthetic payload; consumer phải có topic/identity test riêng. Không tự publish event cũ với id production nếu hệ thống có idempotency/deduplication dùng chung.

### 20.3. CDC replication là bản copy liên tục

Nếu test nhận change stream từ production thì dữ liệu mới có thể liên tục chảy qua sau lần sanitize ban đầu. Cần:
- Approval purpose/fields theo thời gian.
- Transform từng event trong trusted boundary.
- Schema drift gate.
- Policy change handling.
- Outbound test-only destinations.
- Retention và stop switch.
- Delete/restriction event propagation.

### 20.4. DLQ và retry payload

Lỗi deserialize hoặc failed job có thể ghi nguyên event vào DLQ, logs hoặc dashboard. Test không nên vô tình giữ raw lại ở những hệ thống có IAM rộng.

### 20.5. Replay sau deletion

Một event cũ có thể hồi sinh bản ghi đã bị xóa nếu consumer không áp **current deletion/restriction ledger**. Khi restore/replay để test, cần reconcile chính sách hiện hành trước khi cho phép external access.

### 20.6. Consumer side effects

Ngay cả sanitized event cũng có thể cập nhật order thực nếu test consumer dùng credential hoặc topic production. Cách ly **namespaces, accounts, brokers và network** chứ không chỉ thay nội dung.

## 21. Cache, search index và bản sao không hiển thị

### 21.1. Cache copy tự hình thành sau import

Test app đọc data đã import và tạo Redis/Caffeine/HTTP cache, query cache hoặc browser storage. Các bản sao đó cần retention, deletion và scope riêng.

### 21.2. Search index

Index/keyword/document store có thể giữ raw free text, snippets, metadata, embeddings. Xóa DB staging nhưng không xóa index thì PII có thể còn.

### 21.3. Query cache và report cache

Một report builder có thể lưu temporary table hoặc CSV trong warehouse, object storage và BI tool. Không coi test dataset đã cleanup nếu derived outputs còn bị truy cập.

### 21.4. Cache key và logs

Không dùng email/phone/identifier thực làm key. Key names có thể nằm trong APM, metrics và snapshots. Ưu tiên opaque test references.

### 21.5. Offline client copies

Trình duyệt hoặc mobile test device có thể giữ IndexedDB, service-worker CacheStorage hoặc local DB. Dọn khi có thể, nhưng **thiết bị offline/không quản lý có giới hạn xác minh**.

### 21.6. Dữ liệu thực không nên đi vào hiệu năng instrumentation

Một load test chỉ cần profile hình dạng traffic và key distributions, không cần trích raw customer address vào request tracing. Test logs cũng là copies và cần minimization.

## 22. CI/CD artifacts và máy phát triển

### 22.1. Những nơi bản sao có thể tự xuất hiện

- Repository và Git history.
- CI workspace, build cache, test snapshots.
- Unit/integration test logs.
- Screenshots, video và browser traces.
- Downloaded SQL dumps.
- Test reports, coverage artifacts và failure attachments.
- Package/deployment artifacts.
- Container images và layers.
- Temporary files, shell history.
- IDE local history và developer backup.
- Shared debugger sessions hoặc remote desktop.
- Ticket/issue comments khi paste sample.

### 22.2. Test fixture nên được phép commit vào Git?

Có thể commit **synthetic fixtures đã kiểm chứng**, nhưng không commit raw production extract, test-only copy của real customer records, keys hoặc reversible mapping. Chạy secret scanning và review cả Git history; việc xóa file khỏi working tree không xóa history.

### 22.3. Runner isolation

CI runner chạy cho pull request không tin cậy hoặc từ forks không nên có secret/data access tương tự protected deployment. Tách runner pools, credentials, network permissions và artifact scopes; tránh phục vụ dữ liệu nhạy cảm qua một job có code không được tin cậy.

### 22.4. Ephemeral không tự đảm bảo an toàn

Một runner bị hủy sau job vẫn có thể đã upload artifacts, logs hoặc caches tới storage dài hạn. Cần dọn những bản sao ngoài process/container.

### 22.5. Developer laptop

Nếu business bắt buộc hỗ trợ một bản sao production-derived trên máy cá nhân, phải đánh giá device management, disk encryption, local admin, backups, screenshots, filesystem indexing, retention và khả năng xác minh xóa. Thông thường **isolated workspace có kiểm soát** sẽ phù hợp hơn.

### 22.6. Không in dataset khi test fail

Nếu assertion trên email/notes thất bại, framework có thể in cả response hoặc diff. Dùng synthetic test data, giới hạn diagnostics, không để raw production data trong report của CI.

## 23. Logs, APM, telemetry và monitoring của môi trường test

### 23.1. Một pipeline an toàn có thể bị lộ ở observability

Ngay cả khi sanitizer cuối cùng tạo dataset đúng, trong giai đoạn extract/transform có thể có:

- SQL bind parameter logs.
- Debug body logging.
- Exception stack traces.
- Query traces, span attributes.
- APM payload capture.
- Crash dump hoặc memory snapshot.
- Security/DLP finding excerpts.
- ETL error dumps và DLQ payloads.

**Monitoring provider cũng là recipient**, cần purpose/fields/retention và cấu hình phù hợp.

### 23.2. Evidence theo metadata

~~~json
{
  "eventType": "TEST_COPY_IMPORT_GATE",
  "copyReference": "DEMO_COPY_01",
  "sourceAssetReference": "DEMO_ORDERS",
  "targetEnvironment": "ISOLATED_QA",
  "transformVersion": "TEST_SANITIZE_V3",
  "decision": "PASS",
  "checkedFieldGroups": 12,
  "secretsDetected": 0,
  "rawPayloadInEvidence": false
}
~~~

Ví dụ synthetic. Việc secretsDetected bằng 0 chỉ cho biết detector/test scope không có finding, **không chứng minh không tồn tại secret ngoài khả năng phát hiện**.

### 23.3. Log activation test

Khi kiểm thử “raw marker không có trong logs”, phải xác nhận logs/collector **đang hoạt động và nhận một safe event**, nếu không kết quả âm tính có thể là false PASS.

### 23.4. Retention của logs

Logs có thể sống lâu hơn dataset test và ở vùng lưu khác. Khi cleanup copy, cần xem logs có raw, identifiers hoặc payloads thuộc phạm vi deletion/restriction.

### 23.5. Không log mapping hoặc transform keys

Nếu deterministic token mapping/KMS secret được ghi trong log, lớp pseudonymization mất ý nghĩa bảo vệ. Audit chỉ cần reference, outcomes và phiên bản cấu hình.

## 24. AI/ML, RAG, embeddings và evaluation copies

### 24.1. Test datasets cho AI có nhiều biểu diễn

Một test run có thể tạo:
- Raw/curated prompts.
- Retrieved document chunks.
- Embeddings/vector index.
- Agent/tool call requests.
- Model outputs.
- Evaluation labels/annotations.
- Conversation transcripts.
- Cached completions.
- Training/fine-tuning files.
- Provider-side telemetry theo cấu hình.

Xóa một file đầu vào không tự xóa tất cả embeddings/traces hoặc model artifacts.

### 24.2. Ưu tiên synthetic evaluation

Khi kiểm tra tool calling, security boundary hoặc structured output, có thể tạo fake tickets và synthetic docs có marker. Tránh lấy hàng nghìn support conversations thật chỉ vì dễ dàng.

### 24.3. Data derived vẫn có khả năng liên kết

Embedding được sinh từ tài liệu nhạy cảm không mặc định vô danh. Vector store, metadata filters và source lineage cần giữ cách phân loại, quyền và deletion handling tương ứng.

### 24.4. RAG tenant isolation

Một test dataset không nên khiến tenant A đọc docs của tenant B do index mới chứa documents từ clone production. Cần synthetic tenants và retrieval authorization ở **trước khi chunks vào prompt**.

### 24.5. Tool egress và provider

Một agent thử nghiệm có thể được nối với CRM/payment/email API thật. Tool gateway phải dùng **test-only credentials, deny-by-default egress, action/recipient scopes**, không tin prompt “đừng gửi email thật” như control đủ tin cậy.

### 24.6. Model evaluation là purpose riêng

Dữ liệu hợp lệ cho support case thực không mặc nhiên được phép dùng trong AI training/evaluation. Trước khi tạo copy cần review purpose, provider, retention, data type và quyền người liên quan theo bối cảnh.

### 24.7. Output chứa synthetic marker vẫn cần quản lý

Synthetic dataset không chứa thông tin khách thật nhưng prompts/logs có thể vô tình thêm secrets thật do tool config. Test boundary và monitoring trong evaluation pipeline.

## 25. Retention và vòng đời của bản sao thử nghiệm

### 25.1. Bản sao phải có owner và hạn review

~~~text
copy_reference
request_and_purpose_reference
source_asset
target_environment
data_classification
transform_version
created_at
retention_policy_reference
review_due_at
data_owner
environment_owner
backup_and_derived_copy_refs
deletion_status
verification_scope
~~~

Không tự lưu email/phone gốc trong metadata registry.

### 25.2. Retention là chính sách, không một con số cho mọi dataset

Một unit-test fixture synthetic có thể được lưu trong Git lâu dài; một production-derived debug slice thường cần review chặt và thời hạn hẹp; một forensic/DR artifact có obligations khác. **Không chọn số ngày chung** chỉ vì tiện viết script.

### 25.3. Retention bắt đầu từ sự kiện phù hợp

Có thể từ:
- Test case hoàn tất.
- Bug resolved.
- Project closed.
- Approval expired.
- Dataset superseded.
- Purpose ended.
- Security restriction activated.
- Reviewed retention trigger.

Cần xác định trigger/version và không tự reset retention mỗi lần dùng dataset.

### 25.4. Intermediate artifacts

Extract tạm, transform staging, validation temp files và import snapshots có thể sống lâu hơn dataset đích nếu job crash. Cleanup phải bao phủ **success, fail, cancel, timeout và retry**.

### 25.5. Không để tính bất biến phá deletion requirements

Một immutable backup có thể cần giữ theo mục đích recovery/preservation và không hỗ trợ xóa từng record ngay. Thiết kế hạn chế quyền/serving, backup retention và restore reconciliation; không tuyên bố toàn bộ bytes đã xóa khi chưa có.

### 25.6. Review định kỳ nhưng không hứa background tự chạy

Nếu hệ thống thực có scheduler, nó có thể rà expired copies, orphan artifacts và stuck workflows. Bài học yêu cầu thiết kế/triển khai scheduler; không coi chỉ có một trường review_due_at là cleanup đã xảy ra.

## 26. Xử lý deletion/restriction từ production tới test copies

### 26.1. Source deletion có thể ảnh hưởng bản sao

Một subject đã được dùng làm production-derived test data có thể có records/aliases trong staging, search, event cache, outputs và backup. Cần xác định bản copy còn thuộc phạm vi deletion/restriction theo data map và policy.

### 26.2. Deletion propagation

~~~mermaid
flowchart TD
    D["Approved delete/restrict trigger"] --> S["Resolve source and subject scope"]
    S --> M["Find derived/test copy lineage"]
    M --> A["Determine active holds and valid retention"]
    A --> R["Restrict raw use / revoke access"]
    R --> E["Delete eligible dataset records or full copy"]
    E --> F["Propagate to caches, indexes, exports and AI assets"]
    F --> B["Backup/restore reconciliation"]
    B --> V["Verify per-target outcomes + report limitations"]
~~~

### 26.3. Test synthetic copy không nhất thiết có direct subject link

Một fully generated synthetic dataset không chứa dữ liệu nguồn có thể không cần deletion propagation theo subject production. Nhưng production-derived pseudonyms/tokens vẫn có thể liên kết; **không tự miễn trừ nếu chưa đánh giá**.

### 26.4. Khi một mục đích kết thúc nhưng lý do giữ khác còn

Có thể phải ngừng dùng bản sao cho regression testing dù original evidence được giữ cho legal hold. Giữ dữ liệu và quyền sử dụng là **hai quyết định độc lập**.

### 26.5. Legal hold và forensic evidence

Không xóa một original được bảo toàn có căn cứ chỉ vì test environment copy bị hủy. Tách preserved evidence khỏi temporary working copies; legal hold không cho phép mọi developer đọc raw.

### 26.6. Evidence về phạm vi xóa

Có thể báo: source copy, import DB, object storage, caches đã kiểm chứng; browser offline hoặc provider backup chưa thể xác minh, sẽ xử lý theo retention/điều kiện đã duyệt. Không khẳng định global wipe chỉ bằng SQL DELETE.

## 27. Backup/restore và copy resurrection

### 27.1. Khôi phục có thể tái tạo lỗi cũ

Một snapshot tạo trước lúc dữ liệu bị xóa hoặc quyền bị hạn chế có thể chứa:
- Raw PII.
- Old privileged roles.
- Active token/secret.
- Public bucket ACL.
- Email/webhook endpoints thật.
- Stale records và search indexes.
- Jobs bị disable trong current staging.

### 27.2. Recovery gate

~~~mermaid
flowchart LR
    B["Historical snapshot T1"] --> I["Isolated restore"]
    L["Current deletion/restriction/config ledger T2"] --> R["Reconciliation"]
    I --> R
    R --> C["Sanitize / revoke / reset credentials"]
    C --> N["Reapply network/IAM restrictions"]
    N --> V["Privacy, fidelity and egress tests"]
    V --> O["Open controlled test use"]
~~~

### 27.3. Restore metadata không tự nhận được policy mới

Nếu chỉ restore snapshot cũ rồi bật app, có thể hồi sinh tài khoản, tokens, deleted records và outbound connectors. Current approved policy, subject restrictions và config phải được áp trước khi traffic có quyền truy cập.

### 27.4. RTO/RPO không đồng nghĩa privacy compliance

Một DR exercise đạt recovery time/data consistency nhưng có thể vẫn lộ dữ liệu nếu restore sai environment. Kiểm thử **availability và data protection** là hai nhóm tiêu chí độc lập.

### 27.5. Backup immutable và vendor copies

Cần backup inventory, retention, right-to-restore, encryption/key scope, region và delete/hold exceptions. Không hứa granular deletion nếu backend không hỗ trợ.

## 28. SQL: ví dụ trích và thay định danh trong vùng tin cậy

### 28.1. Trích đúng subset theo approval

~~~sql
-- Example: execute only inside the approved trusted extraction zone.
SELECT
    o.order_id,
    o.customer_id,
    o.order_status,
    o.product_group,
    o.created_at
FROM orders o
WHERE o.tenant_id = :approved_tenant_scope
  AND o.created_at >= :approved_start
  AND o.created_at < :approved_end;
~~~

Không tự export kết quả này; IDs và precise timestamps có thể vẫn là personal/linkable data.

### 28.2. Mapping ID bằng bảng synthetic có quyền hẹp

~~~sql
-- Illustrative structure held only in a protected transform zone.
CREATE TABLE test_id_mapping (
    dataset_reference VARCHAR(100) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    source_reference VARCHAR(160) NOT NULL,
    synthetic_reference VARCHAR(160) NOT NULL,
    PRIMARY KEY (dataset_reference, entity_type, source_reference),
    UNIQUE (dataset_reference, entity_type, synthetic_reference)
);
~~~

Một implementation có thể cấp random synthetic IDs qua trusted service, tạo mapping nhất quán ở nguồn, rồi chỉ xuất **synthetic_reference** sang target. Bảng mapping không nên nhập vào staging chung.

### 28.3. Phép JOIN sau remap

~~~sql
-- Output table in a trusted transform schema; no raw contacts.
SELECT
    mo.synthetic_reference AS test_order_ref,
    mc.synthetic_reference AS test_customer_ref,
    o.order_status,
    o.product_group
FROM approved_order_subset o
JOIN test_id_mapping mo
  ON mo.dataset_reference = :dataset_ref
 AND mo.entity_type = 'ORDER'
 AND mo.source_reference = o.order_id
JOIN test_id_mapping mc
  ON mc.dataset_reference = :dataset_ref
 AND mc.entity_type = 'CUSTOMER'
 AND mc.source_reference = o.customer_id;
~~~

Đoạn code minh họa giả sử approved_order_subset đã được tạo có kiểm soát, mapping đủ và các cột quan hệ có quyền. **Không phải pipeline production hoàn chỉnh**; cần consistent transaction/snapshot, schemas, IAM, transform generation, validation và cleanup.

### 28.4. Không dùng hash trực tiếp của email làm synthetic ID

Câu lệnh hash không khóa đơn giản có thể bị đối chiếu/dò đoán. Không bảo đảm tính ẩn danh chỉ nhờ hash. Nếu cần deterministic pseudonym, dùng phương án đã được privacy/security review, có domain separation và quản lý khóa riêng.

### 28.5. Test tính toàn vẹn

~~~sql
-- Test conceptual referential integrity after transformation.
SELECT COUNT(*) AS orphan_orders
FROM test_orders o
LEFT JOIN test_customers c
  ON c.test_customer_ref = o.test_customer_ref
WHERE c.test_customer_ref IS NULL;
~~~

Kết quả 0 chỉ chứng minh quan hệ FK theo test đó, không chứng minh thông tin nhạy cảm đã được loại.

### 28.6. Test unknown schema fields

Nếu nguồn thêm customerIdDocument hoặc rawDeviceSecret, extraction/transform registry phải fail review hoặc giữ lại trong trusted zone khi chưa có policy cho field. Tránh silent auto-export do wildcard query.

## 29. Java/Spring Boot-style pipeline với gating

### 29.1. Models

~~~java
record CopyRequest(
    String approvedPurposeReference,
    String sourceAssetReference,
    String targetEnvironmentReference,
    String approvalReference
) {}

record CopyAccepted(
    String copyReference,
    String state
) {}

enum CopyGate {
    REJECT, REVIEW_REQUIRED, TRANSFORM_PENDING, VERIFIED
}
~~~

### 29.2. Đầu vào được cấp theo trusted authority

~~~java
// Conceptual pseudocode: real implementation must provide
// repositories, auth, isolation, transformations and review.
public CopyAccepted scheduleCopy(
        AuthenticatedActor actor,
        CopyRequest request) {

    var permit = dataCopyPolicy.requireApprovedRequest(
        actor,
        request.approvalReference(),
        request.sourceAssetReference(),
        request.targetEnvironmentReference(),
        request.approvedPurposeReference()
    );

    var job = copyRegistry.createScopedJob(
        permit.fields(),
        permit.recordSelector(),
        permit.transformPolicyVersion(),
        permit.expiryReference()
    );

    copyOutbox.enqueue(job.reference());

    return new CopyAccepted(job.reference(), "EXTRACT_PENDING");
}
~~~

### 29.3. Protected transformer

~~~java
public void transformApprovedCopy(CopyJob command) {
    var current = copyRegistry.requireActiveScopedApproval(command.id());

    var source = trustedSource.openApprovedSubset(
        current.sourceScope(),
        current.fieldAllowlist()
    );

    var transformed = sanitizer.transformInProtectedBoundary(
        source,
        current.transformPolicyVersion(),
        current.datasetNamespace()
    );

    var privacy = privacyValidator.check(
        transformed,
        current.fieldPolicy(),
        current.dataCategoryRules()
    );

    var fidelity = fidelityValidator.check(
        transformed,
        current.testContract()
    );

    if (!privacy.passed() || !fidelity.passed()) {
        quarantine.recordRestrictedFailure(
            current.copyReference(), privacy.safeSummary(),
            fidelity.safeSummary());
        return;
    }

    promotionGateway.promoteApprovedArtifact(
        current.targetEnvironment(), transformed.approvedReference());

    copyRegistry.recordGatePassed(current.copyReference());
}
~~~

**Cảnh báo quan trọng:** Đoạn này là pseudocode, chưa runnable. Việc transform trả một object không đồng nghĩa không có raw temporary copies; ứng dụng thực phải thiết kế resource constraints, failure cleanup, immutable artifact reference, transactional outbox, idempotency, IAM, revalidation trước import và không log raw.

### 29.4. Egress phải được xác minh độc lập

Một sanitized dataset có thể import thành công rồi app staging dùng production SMTP key gửi email thật. **Copy gate PASS không thay egress gate**. Chạy test network/fake recipients và kiểm tra workload credential.

### 29.5. Không báo COMPLETED quá sớm

Response ACCEPTED/PENDING có nghĩa pipeline đang xử lý. Chỉ báo VERIFIED khi biết transformation, privacy/fidelity checks, target IAM, network/secret reset và artifacts cần xác minh đã đạt.

## 30. Policy-as-code YAML cho Test environment copy

~~~yaml
policy_id: TEST_ENVIRONMENT_COPY_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Backup và bản sao
lesson: Test environment copy
owner: data_platform_owner
approval_state: NEEDS_REVIEW

default:
  data_source_preference: SYNTHETIC
  production_derived_copy: EXCEPTION_ONLY
  unknown_field_action: REJECT_AND_REVIEW
  raw_production_dump_to_developer_laptop: DISALLOWED

request:
  require_named_test_purpose: true
  require_data_owner_approval: true
  require_target_environment_owner: true
  require_field_and_record_allowlist: true
  require_expiry_or_review_reference: true
  require_auditable_request_reference: true

extract:
  trusted_boundary_required: true
  wildcard_field_select: DISALLOWED
  source_scope_validation_required: true
  transform_before_untrusted_target: true

transform:
  registry_reference: TEST_TRANSFORM_REGISTRY_V1
  pseudonym_namespace: PER_DATASET_AND_PURPOSE
  direct_identifiers: OMIT_OR_REPLACE
  secrets_credentials: REMOVE_AND_REPROVISION
  free_text: SYNTHETIC_OR_REVIEWED_TRANSFORM
  files_metadata: REVIEWED_FORMAT_SPECIFIC_SANITIZATION
  require_reidentification_risk_review: true
  require_referential_integrity_tests: true

target:
  allowed_environment_ref: APPROVED_ISOLATED_TEST_ZONES
  test_only_identity_required: true
  production_network_egress: DENIED
  actual_email_sms_payment_calls: DENIED
  private_storage_required: true
  object_public_access: DENIED
  controlled_logs_and_apm: true
  test_only_backup_policy_ref: TEST_COPY_BACKUP_V1

lifecycle:
  purpose_based_retention_policy_ref: TEST_DATA_RETENTION_V1
  copy_and_derivative_inventory_required: true
  source_restriction_reconciliation: true
  cleanup_verification_required: true
  report_unverified_copies: true

gates:
  require_schema_drift_check: true
  require_secret_detection_checks: true
  require_privacy_and_fidelity_checks: true
  require_outbound_effects_test: true
  require_access_boundary_tests: true

audit:
  exclude_raw_personal_values: true
  record_policy_and_transform_versions: true
  record_checked_sinks_and_unverified_gaps: true

review_triggers:
  - NEW_FIELD_OR_DATA_CATEGORY
  - NEW_ENVIRONMENT_OR_REGION
  - NEW_RECIPIENT_OR_PROVIDER
  - NEW_TEST_PURPOSE
  - NEW_OUTBOUND_INTEGRATION
  - TRANSFORM_RULE_CHANGE
  - BACKUP_OR_RETENTION_CHANGE
  - SECURITY_INCIDENT
~~~

**Đây chỉ là cấu trúc minh họa, không phải policy đã được phê duyệt hoặc một runner hoạt động.** Các reference cần ánh xạ sang catalog và enforcement thực; không dùng NEEDS_REVIEW như điều kiện cho phép.

### 30.1. Fail closed với field mới

Nếu schema drift tạo unknown sensitive field, pipeline phải review trước import, không tự chuyển toàn bộ field bằng mapper chung.

### 30.2. Tách policy decision khỏi actual outcome

Một policy ghi egress=DENIED nhưng test app vẫn có internet access hoặc production token thì enforcement chưa đạt. Chỉ tin kết quả khi có test network/IAM và evidence.

### 30.3. Policy version và dataset version

Manifest cần liên kết source snapshot/version, approved fields, sanitizer version, validator version, target environment và thời điểm tạo. Dataset đã transform theo rule cũ có thể phải rebuild/review khi policy thay đổi.

## 31. Privacy validation và fidelity validation

### 31.1. Hai nhóm gate độc lập

**Privacy:** dữ liệu không chứa thông tin ngoài mục đích, secrets và identifiers không được phép; không thể tái nhận diện dễ theo threat model; recipient/target có quyền.

**Fidelity:** dữ liệu còn đúng schema, relationship, business invariants, edge cases, distribution và performance characteristics cần kiểm chứng.

Một dataset không thể import vì mất FK có thể đạt privacy nhưng thất bại về fidelity. Một bản clone chạy đầy đủ test có thể thất bại nghiêm trọng về privacy.

### 31.2. Kiểm tra cấu trúc

- Output schema đúng allowlist.
- Không có unknown columns/properties.
- Các cột nhạy cảm được omit/replace đúng rule.
- FK/unique constraints và composite keys hợp lệ.
- Không có raw original IDs không được duyệt.
- Timestamps/date shifts nhất quán.
- Empty/null/negative cases có khi cần.
- Object/file metadata được kiểm tra theo type.

### 31.3. Kiểm tra dữ liệu nhạy cảm

- Controlled marker scanning.
- Known secrets signature checks.
- Direct identifier patterns.
- Free-text sampling và review.
- Nested JSON/archives/files.
- Re-identification/linkage assessment.
- Cross-dataset joinability nếu có threat.

**Negative scan không phải bằng chứng tuyệt đối**; cần xem recall, điểm mù, và kiểm soát nguồn.

### 31.4. Kiểm tra môi trường

- Test identities/roles, không production credentials.
- Network egress đến prod hoặc external service bị chặn.
- Fake mail/SMS/payment/webhook sinks hoạt động.
- Storage private, ACL/keys đúng.
- Backups/replicas/CI artifacts được quản lý.
- Logs/APM không chứa raw.
- Không cho phép import ngược production.

### 31.5. Kiểm tra performance sample

Một dataset dùng benchmark có thể giữ row count/size distribution nhưng được sinh hoàn toàn. Phải đánh giá skew, indexes, compression, query patterns và representativeness, không bảo đảm dataset giống production đến từng anomaly.

## 32. Data manifest, provenance và bằng chứng

### 32.1. Manifest mẫu

~~~json
{
  "copyReference": "DEMO_COPY_01",
  "sourceAssetReference": "DEMO_ORDER_ASSET",
  "sourceVersionReference": "DEMO_SNAPSHOT_V7",
  "testPurposeReference": "SCHEMA_MIGRATION_TEST",
  "approvedFieldPolicy": "TEST_FIELDS_V2",
  "transformPolicyVersion": "TEST_SANITIZE_V3",
  "targetEnvironment": "ISOLATED_QA",
  "fixtureType": "PRODUCTION_DERIVED_SANITIZED",
  "gateOutcome": "VERIFIED_WITH_SCOPE",
  "dataOwnerApprovalReference": "DEMO_APPROVAL",
  "retentionPolicyReference": "TEST_COPY_RETENTION_V1",
  "observedBoundaries": [
    "trusted_transform_pipeline",
    "isolated_test_db",
    "test_email_sink"
  ],
  "unverifiedCopies": [
    "offline_developer_exports"
  ],
  "rawDataIncludedInManifest": false
}
~~~

Synthetic example. Các references vẫn có thể là dữ liệu nội bộ cần IAM.

### 32.2. Manifest không chứa raw dataset

Có thể lưu số lượng records, schema/version, counts, hashes/references phù hợp và test outcomes. Không đính vào manifest full CSV “để ai cần thì lấy”, cũng không nhúng secret/ID mapping.

### 32.3. Content hash và integrity

Hash có thể giúp xác minh đúng artifact/version, nhưng hash không phải proof anonymity. Nếu hash của file dễ đoán hoặc dataset có tính đặc trưng, nó có thể cho phép xác nhận sự hiện diện của nội dung; bảo vệ manifest/reference tương ứng.

### 32.4. Phân biệt trạng thái

| Outcome | Ý nghĩa |
|---|---|
| REQUESTED | Mới có yêu cầu |
| APPROVED_SCOPED | Owner đã cho phép phạm vi |
| SYNTHETIC_GENERATING | Đang tạo dữ liệu giả |
| EXTRACTING_PROTECTED | Đang trích tại boundary được bảo vệ |
| TRANSFORM_PENDING | Chưa có verdict |
| QUARANTINED | Một gate fail hoặc outcome unknown |
| VERIFIED_FOR_IMPORT | Privacy/fidelity đủ cho import theo scope |
| IMPORTED_RESTRICTED | Đã import, chỉ truy cập có kiểm soát |
| TEST_ACTIVE | Đang dùng theo purpose |
| CLEANUP_PENDING | Đã kết thúc nhiệm vụ, còn copies |
| VERIFIED_DELETED_WITH_SCOPE | Các đích được kiểm chứng theo mức đã nêu |
| PARTIAL/UNKNOWN | Có đích chưa xác minh, cần theo dõi |

### 32.5. Không đánh dấu VERIFIED chỉ vì job không lỗi

Một pipeline exit code 0 không chứng minh network egress an toàn, logs không raw hoặc data đã anonymized. Gate phải có **positive activation tests, field/record scans, environment checks và manual review** khi cần.

## 33. Ma trận kiểm thử cho Test environment copy

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | Unit test chỉ cần JSON schema | Synthetic data, không production extract |
| T02 | Request copy thiếu purpose/owner | Không bắt đầu extraction |
| T03 | Request nhiều tenants hơn phạm vi | Reject hoặc giới hạn đúng approved scope |
| T04 | Thêm field mới chứa PII vào source | Schema drift gate yêu cầu review |
| T05 | Pipeline dùng wildcard SELECT | Gate phát hiện field ngoài allowlist |
| T06 | Email/phone thật trong dataset | Omit/replace trước target transfer |
| T07 | Password hashes trong DB dump | Không import; test identities mới |
| T08 | Valid production OAuth token trong config | Remove/revoke/reprovision test-only |
| T09 | Stable unkeyed email hash | Risk review, không tự coi anonymous |
| T10 | IDs/FKs remap xuyên nhiều bảng | Đúng liên kết, không còn source IDs |
| T11 | Duplicate và null business records | Fidelity tests vẫn bao phủ |
| T12 | Rare geolocation + timestamps | Re-identification risk được đánh giá |
| T13 | Free text chứa secret viết khác pattern | Không pass chỉ nhờ một regex |
| T14 | PDF có text layer phía dưới ô đen | Sanitization fail nếu còn raw |
| T15 | XLSX có hidden worksheet | Hidden content được phát hiện/xử lý |
| T16 | Image có EXIF GPS | Metadata scrub hoặc dùng synthetic image |
| T17 | Archive có nested file không scan được | UNKNOWN/QUARANTINE, không CLEAN |
| T18 | Test environment có public bucket | Environment gate FAIL |
| T19 | Test email job gọi recipient production | Egress gate chặn |
| T20 | Test payment/refund dùng live key | Chặn, sandbox key only |
| T21 | Restore clone mang production scheduled jobs | Jobs disabled trước access |
| T22 | Dev có DB snapshot trên laptop ngoài quản lý | Quyền/copy policy chặn hoặc yêu cầu approved enclave |
| T23 | CI job có production secret access | Test runner permission FAIL |
| T24 | Test report in response chứa PII | Artifact/log policy FAIL |
| T25 | Event replay tới production topic | Broker/identity/network ngăn |
| T26 | CDC streaming có source field mới | Transform/schema gate theo event |
| T27 | Search index giữ raw note | Index content nằm trong cleanup scope |
| T28 | Cache/Redis snapshot còn data cũ | Inventory/retention có chủ sở hữu |
| T29 | RAG embedding từ source nhạy cảm | Copy governance và retrieval scope |
| T30 | AI tool gọi CRM/notification thật | Deny outside approved sandbox |
| T31 | Cleanup test DB thành công nhưng export CSV còn | Không báo global DELETE_VERIFIED |
| T32 | Legal hold trên original | Không xóa original trái hold; working copy vẫn hạn chế |
| T33 | Restore snapshot trước deletion | Apply current restrictions trước serving |
| T34 | Dataset hết approved purpose | Stop use + cleanup theo lifecycle |
| T35 | Transform job crash giữa chừng | Raw temp artifacts được cô lập/cleanup |
| T36 | Scanner/validator không hoạt động | Không báo PASS giả |
| T37 | Developer sửa snapshot expected cho field mới | Review trước khi hợp thức hóa |
| T38 | Test user khác tenant đọc dataset | Deny/segment đúng |
| T39 | Có test email giả vẫn không gửi được | Positive assertion xác minh fake sink hoạt động |
| T40 | Analytics/benchmark needs distribution | Synthetic fidelity được đánh giá |
| T41 | Deleted source user có alias ở staging | Propagation/lifecycle review |
| T42 | One test run creates multiple artifacts | Registry theo dõi từng downstream copy |
| T43 | Copy được upload sang vendor SaaS | Recipient and retention approval required |
| T44 | Missing backup/provider deletion evidence | Report DEFERRED/UNKNOWN, không overclaim |

### 33.1. Đừng đánh đồng số test với độ bao phủ

Hơn bốn mươi tình huống ở bảng không bảo đảm mọi dataset đã được bảo vệ. Cần biết **nguồn, môi trường, categories, data formats, recipients, copying paths, serializers và software versions** nào đã kiểm tra.

### 33.2. Positive tests quan trọng

Một hệ thống từ chối mọi import có thể “không lộ” nhưng không đáp ứng mục đích test. Cần xác minh synthetic/masked dataset đủ cho contract, migration, relationship và performance tests đã phê duyệt.

### 33.3. Test source và sink activation

Nếu không có bản ghi đầu vào, không chạy worker, hoặc log collector bị tắt, test “không thấy marker” không có nhiều ý nghĩa. Seed synthetic marker, xác minh pipeline được kích hoạt rồi mới kiểm tra kết quả.

## 34. Gherkin cho pipeline copy an toàn

~~~gherkin
Feature: Governed copies for test environments

  Scenario: Unit tests use synthetic data by default
    Given a developer requests data for order contract tests
    When the request is evaluated
    Then synthetic fixtures are selected
    And no production data is extracted

  Scenario: Unknown source field cannot silently cross boundary
    Given the approved output schema contains orderId and orderStatus
    And source schema introduces customerSecretNote
    When production-derived extraction runs
    Then the new field requires review
    And no unapproved field is sent to staging

  Scenario: Raw contact is transformed before sandbox import
    Given a controlled source fixture has a synthetic raw contact marker
    When the approved transformation pipeline runs
    Then the target dataset contains only approved fake contact values
    And the raw marker never reaches target staging artifacts

  Scenario: Foreign keys remain valid after remapping
    Given synthetic orders reference a synthetic customer
    When the transformed dataset is imported
    Then foreign key relationships remain valid
    And original production identifiers are absent

  Scenario: Unscannable attachment does not become approved
    Given a nested archive exceeds approved inspection limits
    When privacy validation cannot inspect its content
    Then the artifact is quarantined or rejected
    And it is not reported as fully sanitized

  Scenario: Real email delivery is blocked from staging
    Given a staging notification worker has an approved synthetic message
    When the worker tries to reach a real external SMTP endpoint
    Then the environment egress policy blocks delivery
    And the controlled test mailbox receives only test messages

  Scenario: Test import cannot reuse production credentials
    Given a source snapshot contains a live integration credential
    When the sanitized copy is prepared
    Then the credential is removed or replaced
    And the test workload cannot authenticate to production

  Scenario: Restored snapshot cannot revive restricted data
    Given a source record was restricted after snapshot time
    When the old snapshot is restored in an isolated test environment
    Then current restrictions are reconciled
    Before the copied dataset becomes available to test users

  Scenario: Cleanup includes secondary artifacts
    Given a test dataset created query caches and CI reports
    When the approved test purpose ends
    Then eligible copies are cleaned according to policy
    And unverified destinations are explicitly reported
~~~

### 34.1. Gherkin là đặc tả, không phải bằng chứng chạy thật

Cần nối các steps vào extractor, validator, IAM, network egress proxy, object storage, DB, logs và deletion orchestrator. Không coi một file Gherkin được commit là chứng minh privacy controls có hiệu lực.

### 34.2. Khóa quyền trước khi seed data

Test negative về outbound phải thực hiện trong controlled sandbox, dùng fake contacts/credentials, không cố gửi thông tin thật ra internet để “chứng minh có chặn”.

## 35. Test harness và CI privacy gates

### 35.1. Các lớp kiểm thử

~~~mermaid
flowchart TD
    A["Pull request / pipeline version"] --> B["Schema and data-classification diff"]
    B --> C["Transform unit tests with synthetic fixtures"]
    C --> D["Privacy scans + referential-integrity checks"]
    D --> E["Isolated import integration tests"]
    E --> F["IAM + egress + secret absence tests"]
    F --> G["Logs/artifacts/copy inventory tests"]
    G --> H{"High-risk gate passed?"}
    H -- "No" --> I["Block promotion + quarantine"]
    H -- "Yes" --> J["Controlled test usage"]
    J --> K["Expiry/cleanup/restore regression tests"]
~~~

### 35.2. Unit tests cho sanitizer

Dùng fixture synthetic có:
- Direct identifier pattern.
- Nested JSON.
- Unicode và multiline free text.
- Malformed/unsupported file.
- Missing/new column.
- Mapping collisions.
- FK orphan.
- Null/empty/duplicate.
- File metadata và hidden content.
- Secret marker.

Expected kết quả phải đến từ **policy/fixtures độc lập**, không tính bằng chính sanitizer bị test.

### 35.3. Integration tests quan sát đúng boundary

Một test có thể bắt payload thực giữa trusted transform service và test storage, bảo đảm không có source marker/field cấm. Test logs, object metadata, archive và APM trong phạm vi, không chỉ SQL table.

### 35.4. Sandbox network tests

Cho test workload gọi một fake external endpoint và xác minh:
- Test fake sink cho phép.
- Production destination bị chặn.
- DNS/proxy/IP bypass trong threat model đã xét.
- Không có live credential.
- Logs an toàn.

Không chỉ assert biến cấu hình ENV=TEST.

### 35.5. Mutation testing để xem gate có đủ mạnh

Trong môi trường synthetic, thử cố tình:
- Bỏ sanitizer của một field.
- Thêm cột mới ngoài allowlist.
- Bật webhook production URL giả.
- Mở public ACL ở test bucket.
- Cho worker có permission sai.
- Lưu raw marker trong test report.

Nếu suite vẫn PASS, policy enforcement hoặc quan sát sink có thể thiếu. Không vô hiệu hóa control trên dữ liệu production.

### 35.6. Test retry và partial failure

Một pipeline có thể fail sau extract nhưng trước transform, hoặc sau transform nhưng trước target cleanup. Cần assertions về **isolated temp artifacts, idempotent retry, no double import và audit state**.

### 35.7. Không update snapshot tự động khi schema thay đổi

Một test fail vì response có field PII mới không nên được “sửa” bằng cách ghi đè golden file chưa review. Schema evolution phải trigger data classification và necessity reassessment.

## 36. Metrics, coverage và bằng chứng vận hành

| Metric | Ý nghĩa |
|---|---|
| Synthetic-first adoption | Bao nhiêu test needs được đáp ứng bằng synthetic |
| Production-derived copy requests | Khối lượng và lý do ngoại lệ |
| Approved vs rejected copies | Quyết định theo data category/purpose |
| Fields/rows extracted vs needed | Mức độ tối thiểu hóa |
| Unknown field drift | Cột/field chưa có transformation policy |
| Direct identifier findings | Phát hiện ở dataset đã transform |
| Secret/credential findings | Live credential attempts trong test copies |
| Re-identification risk reviews | Có review về rare/linkable records không |
| Referential integrity pass rate | Dataset còn đủ dùng cho tests không |
| Actual outbound blocked attempts | Tác động thật tới prod/external đã ngăn |
| IAM boundary violations | Wrong-tenant/unauthorized access |
| Logs/artifacts raw markers | Lỗi secondary copying |
| Orphan temp artifact count | Artifacts không có registry/owner |
| Retention review backlog | Dataset quá hạn review/cleanup |
| Verified deletion coverage | Đích/copies đã xác minh |
| Backup restore reconciliation | Old snapshot có tái phục vụ data không |
| Provider/recipient exceptions | Bên ngoài nhận test copy chưa review |
| Unverified sinks | Gap chưa có evidence |
| User/owner appeal outcomes | Tác động của chính sách tới test workflow |

### 36.1. Denominator cho coverage

Một metric “không phát hiện PII trên 100% 20 file đã quét” chỉ có ý nghĩa cho **20 file, format và scanners đã chạy**. Không suy toàn bộ staging, CI và developer machines đều an toàn.

### 36.2. Não trạng evidence

Tách:
- **Policy declared:** yêu cầu đã được viết.
- **Implementation configured:** code/IAM/network hiện có.
- **Execution observed:** test thực được chạy và collector active.
- **Outcome verified:** behavior và data fields được xác minh.
- **Residual gaps:** những nơi chưa quan sát hoặc hạn chế kỹ thuật.

### 36.3. Kết quả có phạm vi

~~~json
{
  "copyReference": "DEMO_COPY_01",
  "policyVersion": "TEST_ENVIRONMENT_COPY_V1",
  "transformVersion": "TEST_SANITIZE_V3",
  "result": "VERIFIED_WITH_SCOPE",
  "checkedTargets": [
    "isolated_test_database",
    "test_object_bucket",
    "test_mail_sink",
    "ci_artifacts"
  ],
  "unverifiedTargets": [
    "offline_developer_device"
  ],
  "rawProductionDataInEvidence": false
}
~~~

Không hiển thị trạng thái COMPLETED_GLOBAL khi còn đích chưa thể kiểm chứng.

### 36.4. Không dựa vào một chỉ số duy nhất

Một dataset đã loại mọi email vẫn có thể có raw address hoặc rare-event relationships. Một transform có FK đúng vẫn có thể dùng live password hashes. Báo cáo cần **nhiều chỉ tiêu và owner có khả năng xem xét**.

## 37. Runbook vận hành một yêu cầu copy

### 37.1. Trước khi thực hiện

1. Xác định test cần gì và tại sao synthetic chưa đủ.
2. Liệt kê nguồn, field/record categories và data owner.
3. Chọn extraction scope tối thiểu, target, người có quyền.
4. Xem legal/privacy/security/contract conditions theo bối cảnh.
5. Định nghĩa transformation registry và fidelity constraints.
6. Xác định credential, webhook, jobs và egress risks.
7. Chuẩn bị isolated target, IAM, encryption và fake sinks.
8. Định nghĩa expiry, temp artifact cleanup và restore controls.
9. Phê duyệt manifest/policy version trước extraction.

### 37.2. Trong quá trình

1. Bắt đầu bằng scoped extractor trong trusted boundary.
2. Transform đúng phiên bản policy trước khi dữ liệu ra target.
3. Giữ mapping source-to-test IDs trong protected area.
4. Scan/validate field sets, free text, files và metadata.
5. Test FK/business invariants và distribution cần thiết.
6. Nếu fail/UNKNOWN thì quarantine, không import thử.
7. Import bản được duyệt vào environment có quyền hạn hẹp.
8. Replace production credentials và disable real integrations.
9. Verify network egress, test identities và fake sinks.
10. Ghi state/evidence an toàn, không log raw dataset.

### 37.3. Khi kết thúc

1. Stop jobs/consumers có thể sinh thêm copies.
2. Remove dataset, temporary extraction artifacts và working copies đủ điều kiện.
3. Revoke test download links, credentials và grants.
4. Invalidate caches, search indexes, AI/vector stores theo scope.
5. Cleanup CI artifacts, notebook/report outputs theo lifecycle.
6. Reconcile backup/restore policy và legal holds.
7. Verify per-target state; retry/raise incidents với những đích lỗi.
8. Lưu minimal audit evidence và nêu phần chưa kiểm chứng.

### 37.4. Trường hợp cấp bách cần debug production

Nếu sự cố nặng cần tái hiện trên dữ liệu có tính đặc trưng, có thể dùng **controlled enclave, scoped approval, temporary access và approved sanitized subset**. Emergency không mặc định cho phép download full production dump hoặc gửi qua chat.

## 38. Incident response khi dữ liệu production xuất hiện ở test

### 38.1. Các tín hiệu

- Scanner phát hiện production email/phone/secret trong staging.
- CI log có raw PII/credential.
- Email/SMS thật được gửi từ test.
- Test job truy cập production API/DB.
- Public test bucket có dump.
- Developer laptop bị mất có dataset chưa được phê duyệt.
- AI provider nhận raw prompt từ test dataset.
- Old snapshot restore có record đã bị xóa.

### 38.2. Quy trình khái quát

1. Xác định **asset, category, environment, người có quyền, thời gian và recipient**.
2. Chặn/giới hạn thêm access và outbound effects ngay trong phạm vi có thể.
3. Thu hồi public link/credential, đánh giá rotate active secrets.
4. Bảo toàn evidence phù hợp nhưng không nhân thêm raw PII vào ticket.
5. Điều tra source, extract, transforms, CI logs, vendor, backups và downstream copies.
6. Đánh giá nghĩa vụ thông báo/xử lý sự cố theo chính sách và điều kiện áp dụng.
7. Cleanup/restrict copies, test restore reconciliation khi cần.
8. Xem nguyên nhân: schema drift, approval, sanitation gap, wrong IAM, stale config.
9. Thêm regression tests và kiểm tra hiệu lực controls.
10. Báo cáo **confirmed exposure, prevented attempts, unknowns và residual risks**.

### 38.3. Không coi “đã xóa file” là xử lý xong

Nếu dữ liệu đã được tải về, gửi email, lưu trong Git history hoặc CI artifacts, xóa một file trên staging không xóa các bản sao đó. Cần inventory và evidence theo từng đích.

### 38.4. Credential exposure cần phản ứng riêng

Nếu token production bị lộ, việc sanitize file không vô hiệu hóa token. Có thể cần revoke/rotate và rà nhật ký sử dụng theo authority, không đưa secret vào báo cáo sự cố.

## 39. Case study: sao chép Order Platform sang QA

### 39.1. Bối cảnh

Một nhóm QA cần kiểm thử nâng cấp schema cho Orders, Payments, Customer Support và Search. Production có hàng triệu đơn, đa tenant, email, số điện thoại, địa chỉ, payment references và free text.

### 39.2. Cách làm sai ban đầu

- DBA restore toàn bộ production DB lên staging mở rộng quyền.
- Ứng dụng staging vẫn dùng production SMTP token.
- Order IDs và email được giữ nguyên để test FK.
- Support notes chứa phone/address không qua transformer.
- Object attachments và PDF metadata còn người thật.
- CI report lưu toàn raw JSON khi validation fail.
- AI Assistant index toàn tickets trong vector store.
- S3 test bucket có public read permission.
- Dataset bị giữ sau dự án, không có owner/expiry.
- Restore snapshot cũ mang lại records đã xóa.

### 39.3. Tách nhu cầu thật

| Test | Dữ liệu cần | Cách tiếp cận |
|---|---|---|
| Migration schema | Relations, constraints, null patterns | Synthetic relational graph và scoped sanitized sample nếu cần |
| Query performance | Size, skew, cardinality | Generated scale/distribution, không raw PII |
| Payment behavior | State transitions, test tokens | Provider sandbox |
| Email notifications | Templates, send-once semantics | Fake inbox and email identities |
| Search | Query shapes, analyzer behavior | Synthetic names/notes và Unicode |
| Attachments | Format, size, malformed cases | Synthetic PDFs/images |
| AI support | Retrieval, tool authorization | Synthetic tickets/docs across tenants |
| DR restore | Recovery workflow | Isolated restore with privacy gate |

### 39.4. Kiến trúc mục tiêu

~~~mermaid
flowchart TD
    A["Approved QA migration request"] --> B["Synthetic first + scope decision"]
    B --> C["Generate graph + curated edge cases"]
    B --> D["Rare approved subset if justified"]
    D --> E["Trusted-boundary transform"]
    C --> F["Privacy/fidelity gate"]
    E --> F
    F --> G["Isolated test DB + object store"]
    G --> H["Test-only credentials and egress denial"]
    H --> I["QA migration/search/AI tests"]
    I --> J["Artifacts inventory + expiry"]
    J --> K["Delete/restrict/reconcile and verify"]
~~~

### 39.5. Mấu chốt thiết kế

- Có thể preserve **schema, order-status distribution, FK structure** mà không preserve raw email/phone.
- Dùng opaque dataset-scoped IDs, mapping chỉ trong trusted zone.
- Không giữ stable aliases dùng across all QA datasets nếu không cần.
- Thay user identities, secrets, integration credentials trước khi mở app.
- Không để CDC từ production nạp raw fields sau lần sanitization.
- QA artifacts gồm logs, CI, search, cache, AI và exports đều phải có owner.
- Khi restore test, đối soát deletion ledger hiện hành trước khi mở serving.

### 39.6. Chỉ số thành công có thể kiểm tra

- Test cases về migration/functional vẫn chạy được.
- Không phát hiện raw synthetic controlled markers ở approved target.
- Field allowlists và data quality checks pass.
- Production outbound destinations bị chặn qua network test.
- Test-only emails được gửi tới fake sink.
- No production secrets trong effective runtime.
- Deletion/cleanup có per-target outcome.
- Unknown backup/offline copies được ghi và xử lý theo lifecycle.

### 39.7. Không suy rằng QA xanh là tất cả an toàn

Một integration suite trên một dataset không chứng minh mọi QA artifacts, vendor providers và laptop đều sạch. Báo coverage theo **data asset/field/recipient/environment/format**.

## 40. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Test cần dữ liệu thật để “giống production” | Full clone không cần | Synthetic-first assessment |
| Dùng full DB dump cho bug một record | Blast radius lớn | Minimal scoped subset |
| Download raw về laptop rồi mới mask | Raw đã vượt boundary | Transform trong trusted zone |
| Mask email là anonymized | Re-identification còn | Risk-based review |
| Hash email không khóa và ổn định | Dò đoán/cross-join | Scoped pseudonymization |
| Giữ full original IDs để FK hợp lệ | Linkability | Dataset-specific mapping |
| Đặt email giả nhưng vẫn gọi SMTP thật | Gây side effects | Test sinks + egress deny |
| Chỉ thay application password | Secrets trong DB/backup còn | Credential inventory |
| Restore rồi mới tắt scheduler | Jobs đã chạy | Isolate/disable trước traffic |
| Object path có /test/ nên private | Public ACL vẫn mở | Effective IAM tests |
| Sanitizer không biết field mới | Raw column bị lọt | Schema drift fail gate |
| Regex không thấy PII nghĩa CLEAN | False negative | Multi-format checks |
| Chỉ scan visible PDF content | Hidden metadata/text layer | Format-aware sanitization |
| K-anonymity tùy ý là bảo đảm | Inference risk | Contextual threat assessment |
| BI report aggregate mặc định anonymous | Small group inference | Disclosure review |
| Test dataset được phép dùng mãi | Purpose creep/over-retention | Retention/owner |
| Clean DB nhưng quên logs/artifacts | Secondary copies còn | Copy lineage |
| Delete object pointer là xóa versions | Backups/replicas còn | Backend-aware lifecycle |
| AI output không PII là prompt an toàn | Provider đã nhận raw | Context/tool gate |
| Restore snapshot không reconcile | Dữ liệu bị xóa hồi sinh | Current restriction ledger |
| CI test fake sink không active vẫn PASS | False confidence | Activation checks |
| Privacy pass nhưng FK hỏng | Dataset không dùng được | Fidelity gate |
| Fidelity pass nhưng secrets còn | Exposure | Independent privacy gate |
| Gửi approval qua chat không scope | Không truy vết/version | Approved manifest |
| Audit ghi raw để chứng minh | Audit thành kho PII | Safe evidence |
| Một file copy nhỏ nên không đáng lo | Rare record identifying | Risk classification |
| Test runner có production access | Supply-chain/PR risk | Isolate runner identities |
| Không biết bản copy ở đâu thì coi đã xóa | Overclaim deletion | Explicit UNKNOWN |
| Team test có admin nên được xem raw | Sai purpose/least privilege | Scoped roles |
| Dùng staging restore để đào tạo | Secondary purpose không review | Purpose approval |
| Tự publish test artifact lên vendor | Recipient mới | Sharing/data protection review |

## 41. Bài tập thực hành

**Bài toán:** Một team được giao kiểm thử migration trên Orders, Customers và Tickets. Họ đề nghị restore toàn production database sang staging để đủ dữ liệu cho test. Hệ thống có object attachments, Kafka, Redis, Elasticsearch, AI Support và Notification.

### 41.1. Nhiệm vụ

1. Viết rõ mục tiêu migration và xác định cần thật các loại dữ liệu nào.
2. Đề xuất phương án synthetic-first với quan hệ Orders–Customers–Tickets.
3. Lập field necessity matrix và classified data inventory.
4. Xác định trường hợp đặc biệt nào có thể cần approved production-derived subset.
5. Thiết kế mapping IDs ổn định trong một dataset nhưng không link với production.
6. Chọn chiến lược thay email/phone/address/notes/payment reference.
7. Bảo đảm FK, unique constraints, timestamps và state machine.
8. Lập danh sách secrets, jobs, hooks, outbound connectors phải disable/replace.
9. Thiết kế pipeline source-side transform và privacy/fidelity gates.
10. Test public ACL, IAM và egress trước khi mở staging.
11. Kiểm kê cache, search, AI, Kafka, attachments, logs và CI outputs.
12. Thiết kế deletion/retention và restore reconciliation.
13. Viết negative/positive tests và evidence có scope.
14. Mô tả incident plan nếu staging từng gửi email thật.
15. Giải thích giới hạn của một kết quả “no direct identifiers found”.

### 41.2. Một sketch lời giải

~~~text
Purpose: migration compatibility + query performance
Default source: generated synthetic relational graph
Approved exception: narrowly scoped structure-preserving sample
Source transform: protected zone, no raw dump to developer laptop
Identifiers: dataset-scoped remapping; source mapping stays protected
Contact/credentials: omit or replace with nonfunctional values
Target: isolated QA; no live payment/email/webhook/CRM egress
Validation: field/schema/secret/privacy + FK/fidelity + egress
Use: assigned QA workloads only; no secondary AI training purpose
Lifecycle: owner, review trigger, cleanup of DB/objects/indexes/logs
Restore: reconcile current deletions/restrictions before use
Evidence: targets checked, versions, unknown copies and gaps
~~~

### 41.3. Tiêu chí nghiệm thu

- Có khả năng tái hiện test scenarios thật sự cần thiết.
- Không mang raw production data nếu không có necessity/phê duyệt.
- Dữ liệu transform trước boundary không tin cậy.
- Không có live production integration effects.
- Không có unknown source fields lọt qua pipeline.
- Có re-identification review khi dữ liệu derived vẫn linkable.
- Có retention và per-copy deletion evidence.
- Có phân biệt verified, partial và unknown outcomes.

## 42. Checklist triển khai Test environment copy

- [ ] Mục đích test cụ thể được xác định và có owner.
- [ ] Synthetic fixtures được ưu tiên và đánh giá trước production-derived data.
- [ ] Có approval cho ngoại lệ cần dữ liệu nguồn thực.
- [ ] Data inventory bao gồm DB, file, logs, cache, events, AI và backups.
- [ ] Mỗi field/record/tenant có necessity, category và transformation rule.
- [ ] Không dùng wildcard export/SELECT * ngoài phạm vi review.
- [ ] Unknown schema fields bị chặn hoặc đưa vào review.
- [ ] Transform diễn ra trong trusted boundary trước untrusted target.
- [ ] Raw temporary dumps bị hạn chế quyền và cleanup cả failure paths.
- [ ] Direct identifiers được omit/replace khi không cần.
- [ ] Deterministic aliases được scoped theo dataset/purpose.
- [ ] Mapping original-to-test ID không lưu rộng ở staging.
- [ ] Hash/pseudonym không tự được coi anonymous.
- [ ] Rare/quasi-identifier combinations có risk assessment.
- [ ] Free text được thay bằng synthetic hoặc xử lý có review.
- [ ] PDF/XLSX/ZIP/images và hidden metadata được kiểm tra theo format.
- [ ] Credentials/tokens/password hashes/keys không được import để dùng.
- [ ] Test accounts và test-only keys được cấp mới.
- [ ] Egress tới production và external providers bị hạn chế.
- [ ] Email/SMS/payment/webhooks dùng sandbox/fake sinks.
- [ ] Jobs, schedulers, CDC, webhook listeners và retries được review trước khi chạy.
- [ ] Target DB/objects có IAM, encryption và network isolation.
- [ ] CI runners không mang production privileges không cần.
- [ ] Git history/snapshots/test reports không chứa raw dữ liệu thật.
- [ ] Privacy gate và fidelity gate độc lập đều được thực thi.
- [ ] FK/unique/state invariants được xác minh sau remapping.
- [ ] Log/APM collector và fake egress sinks có activation checks.
- [ ] Có data manifest, policy/transform versions và approved recipients.
- [ ] Dataset có retention/review owner, không giữ vô thời hạn.
- [ ] Artifacts trong cache/search/event/AI/index/CI được quản lý riêng.
- [ ] Delete/restrict requests có lineage và per-target outcomes.
- [ ] Legal hold được đánh giá đúng; không cho dùng raw tự do.
- [ ] Restore snapshot đối soát current restrictions và credential config.
- [ ] Test mutation và error/failure paths trong môi trường synthetic.
- [ ] Metrics nêu field/sink/environment coverage với mẫu số.
- [ ] Residual risks và offline/unverified copies được báo rõ.
- [ ] Có incident runbook nếu data hoặc secrets bị lộ.
- [ ] Không suy “scanner không tìm thấy” thành kết luận vô danh tuyệt đối.

## 43. Tổng kết

**Test environment copy** là một giai đoạn tạo và sử dụng bản sao, không chỉ là thao tác kỹ thuật backup/restore. Nó có thể tạo **môi trường lưu trữ mới, người nhận mới, quyền truy cập mới, secret exposure và các bản sao thứ cấp**, ngay cả khi production đã được bảo vệ.

Những điểm cần ghi nhớ:

1. **Synthetic-first:** Chỉ dùng dữ liệu nguồn thực khi đã chứng minh necessity và có phê duyệt theo phạm vi.
2. **Transform before transfer:** Hạn chế raw vượt sang dev/test/CI, không để developer tự làm sanitizer trên một dump đã tải xuống.
3. **Minimize field, row, tenant, time và relationship:** Đừng copy toàn bộ chỉ vì schema có nhiều bảng.
4. **Pseudonymization không tự là anonymization:** Stable IDs, quasi-identifiers, rare records và derived features vẫn có thể linkable.
5. **Giữ fidelity nhưng giảm exposure:** Test integrity/business distributions và privacy theo hai quality gates độc lập.
6. **Loại production secrets và side effects:** Test-only identity, egress denial, fake email/SMS/payment/webhook và disabled background jobs.
7. **Quản lý mọi bản sao:** DB restore, object versions, cache, search, Kafka/DLQ, logs/APM, CI, AI/RAG, backups và thiết bị offline.
8. **Lifecycle có owner:** Dataset và artifacts cần purpose, retention, cleanup, deletion propagation và restore reconciliation.
9. **Báo cáo có phạm vi:** Một scanner PASS hoặc SQL DELETE không chứng minh dữ liệu đã vô danh hoặc bị xóa khỏi mọi nơi.
10. **Policy phải được thực thi:** Approval/YAML không thay IAM, network, code, negative tests và bằng chứng tại boundary thực.

**Ghi nhớ:** Trước khi sao chép một môi trường kiểm thử, hãy trả lời **“vì sao dữ liệu giả không đủ, những thông tin nào thực sự cần, ai được truy cập, phép biến đổi được kiểm chứng ở đâu, điều gì ngăn tác động thật, và khi mục đích kết thúc các bản sao sẽ biến mất hoặc bị hạn chế thế nào?”**. Một quy trình vững chắc phải làm rõ đồng thời **necessity, isolation, validation, retention và verification**, không chỉ sao chép được database.
