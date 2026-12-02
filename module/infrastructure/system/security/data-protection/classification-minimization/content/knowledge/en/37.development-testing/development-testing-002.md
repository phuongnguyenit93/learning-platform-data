# Masked test data: dữ liệu thử nghiệm được che giấu an toàn và vẫn đủ giá trị kiểm thử

## 1. Masked test data là gì?

**Masked test data** là tập dữ liệu dùng cho phát triển, kiểm thử, staging, kiểm thử tích hợp, hiệu năng hoặc diễn tập khôi phục, trong đó **những giá trị nhạy cảm được loại bỏ, thay thế, tổng quát hóa hoặc biến đổi theo chính sách đã duyệt** trước khi đưa đến môi trường và người nhận không có quyền xem dữ liệu gốc. Mục tiêu kép là **giảm nguy cơ lộ thông tin thật** và **giữ đủ hình dạng, quan hệ, phân bố, ràng buộc nghiệp vụ** để thực hiện loại kiểm thử đã định.

Trong chương **Development và testing** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, masked test data gắn liền với toàn bộ chuỗi **kiểm kê dữ liệu, gắn nhãn nhạy cảm, purpose-to-field mapping, giới hạn thu thập/chia sẻ, masking, retention, xóa dữ liệu và bảo vệ log/bản sao/test artifacts**. Nó không chỉ là việc chạy UPDATE thay email trước khi gửi file cho developer. **Môi trường nào**, **ai có quyền**, **bản sao ở đâu**, **liên kết nào còn cho phép nhận diện** và **khi test kết thúc dữ liệu có được thu hồi** đều là phần của thiết kế.

**Ví dụ:** nhóm phát triển muốn kiểm thử chức năng khách hủy lịch. Production database có tên, email, số điện thoại, địa chỉ, ghi chú hỗ trợ và lịch sử đặt dịch vụ. Một bản sao production nguyên trạng trong staging giúp test nhanh nhưng tạo nguy cơ rò rỉ. Dataset phù hợp có thể giữ **booking_ref giả, trạng thái và thời gian đã biến đổi nhất quán, quan hệ customer–booking, nhãn hủy**; thay contact bằng thông tin giả không nhận được thư/cuộc gọi, loại ghi chú nhạy cảm và chỉ giữ số lượng records đủ cho các test đã duyệt.

> **Nguyên tắc:** Masking phải là **biến đổi dữ liệu thực ở một ranh giới được kiểm soát**, không chỉ làm mờ trên UI. Không khẳng định một tập dữ liệu là anonymous chỉ vì đã xóa tên/email; **quasi-identifiers, free text, lịch sử giao dịch, khóa liên kết và bản sao** vẫn có thể nhận diện lại một người.

### Kết quả học tập

Người học có thể:

1. Phân biệt **masking tĩnh, masking động, pseudonymization, tokenization, anonymization, redaction, synthetic data và differential privacy**.
2. Lập **purpose-to-field/data-class matrix** cho test case và quyền môi trường.
3. Thiết kế pipeline **source eligibility → secure extraction → transformation → privacy/quality checks → release → retention/deletion**.
4. Xử lý **FK, uniqueness, joins, composite keys, business rules, dates, formats, distributions** khi masking.
5. Làm sạch **JSON, notes, chat, PDFs, screenshots, images, audio, metadata, error logs và backups**.
6. Kiểm tra **re-identification/linkability** và ảnh hưởng tới test coverage thay vì chỉ dùng regex.
7. Viết **YAML/JSON policy, PostgreSQL SQL và Java/Spring Boot pseudocode**, phân biệt demo với production.
8. Thiết lập **CI/CD gates, IAM, secrets, no-egress sandbox, data provenance, audit, retention và DSAR/deletion impact**.
9. Lập **test matrix, Gherkin, KPIs, incident runbook và checklist** để vận hành dữ liệu thử nghiệm có trách nhiệm.

## 2. Phân biệt các loại dữ liệu và biện pháp bảo vệ

| Khái niệm | Cách hoạt động | Phù hợp khi | Giới hạn trọng yếu |
| --- | --- | --- | --- |
| **Static data masking** | Tạo bản dữ liệu đã biến đổi để lưu/sử dụng riêng ở non-production. | Clone staging/test DB, fixture lớn, QA. | Copy gốc hoặc đường transform vẫn phải được bảo vệ; masked data có thể còn nhận diện. |
| **Dynamic data masking** | Che giá trị ở query/API/UI theo role hoặc policy, trong khi giá trị thật vẫn tồn tại ở nguồn. | Giảm hiển thị dữ liệu thật trong hệ được quản trị. | Không có nghĩa bản copy đã masked vật lý; bypass qua role/SQL/export khác có thể xảy ra. |
| **Redaction** | Loại bỏ hẳn field, span văn bản hoặc nội dung media không được phép. | Free text, attachments, logs, secrets ngoài mục tiêu. | OCR/metadata/versions và detector miss cần xử lý. |
| **Pseudonymization** | Thay ID trực tiếp bằng giá trị giả có thể liên kết trong một scope. | Giữ joins/dedup/sequence test. | Mapping/auxiliary data có thể tái nhận diện; vẫn cần policy/retention. |
| **Tokenization** | Thay giá trị bằng token, mapping do vault kiểm soát. | Cần giữ khả năng tham chiếu hoặc phục hồi có quyền. | Mapping là mục tiêu nhạy cảm, không được đưa ra dev/test. |
| **Hashing/HMAC** | Sinh dấu vết/giá trị dẫn xuất từ input. | Kiểm tra trùng/joins trong vùng tin cậy khi có lý do. | Hash trần dữ liệu ít entropy dễ dò; HMAC ổn định vẫn có linkability. |
| **Generalization/bucketing** | Giảm độ chính xác: địa chỉ → vùng; thời gian → tuần. | Test phân tích/tổng hợp không cần giá trị chính xác. | Nhóm hiếm và kết hợp thuộc tính có thể tái nhận diện. |
| **Synthetic data** | Sinh records mới từ quy tắc, mô phỏng hoặc mô hình. | Unit/integration CI, test cases có thể mô tả trước. | Sinh từ dữ liệu thật có thể memorization; dữ liệu giả có thể thiếu edge cases. |
| **Anonymization** | Giảm khả năng định danh tới mức đáp ứng tiêu chí/phạm vi áp dụng được đánh giá. | Release dữ liệu trong những use case nhất định. | Không chỉ là bỏ direct ID; phải đánh giá auxiliary information và threat model. |
| **Differential privacy** | Giới hạn đóng góp của một đơn vị thông qua cơ chế và ngân sách toán học. | Một số thống kê hoặc quy trình sinh/training có thiết kế DP. | Không thay mọi masking, schema/authorization; phải có epsilon/delta/unit/accounting rõ. |

### Ba điều thường bị nhầm

- **Masked không có nghĩa là synthetic**: dataset có thể vẫn giữ cùng sự kiện thật, số lượng và quan hệ giữa các cá nhân.
- **Pseudonymous không có nghĩa là anonymous**: bản mapping, field còn lại hoặc dữ liệu bên ngoài có thể ghép lại.
- **Encrypted không có nghĩa là minimized**: developer có key đọc được full production dump thì dữ liệu vẫn là thông tin thật, dù được mã hóa khi lưu/truyền.

### Mục tiêu khác nhau cần cách làm khác nhau

Unit test validate email format cần vài địa chỉ giả; integration test đơn hàng cần customer/order/payment-status liên kết; performance test cần hàng triệu records gần phân bố thật nhưng không cần nhận diện khách; DR drill có thể đòi backup semantics thật nhưng **không tự cho phép khôi phục bản production chưa masking sang môi trường yếu hơn**. Chọn cách theo **test objective**, không dùng một “masking recipe” cho mọi workload.

## 3. Vì sao không dùng production data trực tiếp để test?

| Vấn đề | Tác động | Cách giảm |
| --- | --- | --- |
| **Quá nhiều người truy cập** | Developer/tester/vendor biết dữ liệu ngoài business need. | Least privilege, synthetic/approved masked snapshot. |
| **Thiết bị và môi trường yếu hơn** | Laptop, CI runner, staging có bản backup/local cache. | No raw production egress; isolated processing và cleanup. |
| **Side effects** | Hệ gửi email/SMS/cuộc gọi tới khách thật, billing/payment thật. | Non-routable contacts, disabled external integrations, sandbox endpoints. |
| **Over-retention** | Test database tồn tại sau sprint/job, backups nhiều năm. | TTL, inventory, auto-expiry và review. |
| **Lộ dữ liệu qua log** | Failed test in toàn JSON/request/DB query vào CI. | Safe logs/trace, synthetic markers, redact trước forwarding. |
| **Re-identification** | Tên bị thay nhưng rare date/location/transaction còn nguyên. | Linkability and rare-case privacy assessment. |
| **Hạn chế mục đích** | Dữ liệu thu cho hoạt động nghiệp vụ được dùng lại để QA/AI ngoài điều kiện. | Processing-purpose assessment, field/row necessity. |
| **Test drift** | Masking phá FK, date window và validation khiến test “không thật”. | Deterministic relational transformations và data-quality contracts. |

**Có thể sử dụng dữ liệu thật cho một bài kiểm thử đặc biệt** nếu được phép và có kiểm soát phù hợp, nhưng không được xem đó là default. Các lựa chọn an toàn hơn thường bắt đầu bằng **fixtures synthetic** rồi chỉ bổ sung **masked production-derived data** khi có bằng chứng synthetic không bao phủ test objective và các điều kiện xử lý được thẩm định.

## 4. Threat model cho test data

Một masked-test-data pipeline phải đánh giá cả **trước, trong và sau** khi biến đổi.

| Đối tượng/đường đi | Kịch bản | Kiểm soát |
| --- | --- | --- |
| **Developer laptop** | Raw dump tải về rồi chạy local script masking. | Cấm raw dump local; transform trong secure zone trước export. |
| **CI runner** | Workspace/artifact log giữ email/phone thật. | Synthetic fixtures, ephemeral runners, scrub artifacts, restricted retention. |
| **Staging shared DB** | QA và vendor có DB admin read-all. | Mask before provisioning, scoped DB roles/tenant, query audit. |
| **Masking worker** | Có quyền SELECT mọi tenant và gửi file tự chọn. | Verified workload/purpose, scoped extraction, destination registry. |
| **Mapping/token vault** | Stable mapping bị lộ, có thể đảo token. | Dedicated identity, KMS, scope, no export, short retention. |
| **Preview/exception logs** | DLP hoặc profiler log sample PII ra SIEM. | Field-level safe diagnostics và synthetic probes. |
| **Cross-environment reuse** | Cùng pseudonym xuất hiện ở dev/stage/prod metrics. | Env/purpose-scoped tokens và khác key/domain khi cần. |
| **Outlier combinations** | Người duy nhất có một loại dịch vụ trong tuần nhỏ. | Group disclosure controls, coarsening, suppress/re-synthesize. |
| **Unstructured/media** | Ảnh giấy tờ, transcript hoặc OCR mang PII. | Scan/redact thật/replace, reject unprocessable content. |
| **Backup/snapshot** | Masked DB đã tạo nhưng raw snapshot vẫn trong test bucket. | Source-copy inventory, restricted processing, teardown/readback. |
| **Message broker/retry/DLQ** | Test event phát tán record thật qua integration. | Sandbox connectors, safe payload allowlist, retention và replay controls. |
| **AI coding/analytics tool** | Engineer paste raw logs/records vào external AI. | Purpose/recipient approval; synthetic/redacted inputs và DLP. |
| **Compromised privileged account** | Admin lấy original+masked maps/keys. | SoD, independent audit, key protection và egress controls. |

### Threat boundary quan trọng nhất

**Dữ liệu chưa masking phải nằm trong vùng quyền tương đương nguồn thật**. Nếu export raw CSV sang shared S3 bucket rồi batch job chạy masking 1 giờ sau, dữ liệu đã nằm ở vùng có thể truy cập trái phép. Biến đổi phải diễn ra **trước vùng phát hành** và có **job/recipient destination guard**; staging tạm vẫn là bản sao production cần kiểm soát đầy đủ.

## 5. Kiểm kê nguồn dữ liệu trước khi masking

Không thể masked đúng nếu chỉ biết vài cột tên email/phone. Trước khi tạo dataset cần nắm **bảng, cột, dữ liệu phi cấu trúc, nơi liên kết, copies và xử lý ngoài DB**.

### Data inventory tối thiểu

| Thành phần | Cần ghi |
| --- | --- |
| **Source asset / owner** | DB schema/table, files, object store, ticket, stream, data owner. |
| **Data class / field category** | Direct identifier, quasi-identifier, sensitive content, secret, operational feature. |
| **Subject type** | Customer, employee, candidate, partner, third party. |
| **Primary purpose và test purpose** | Dữ liệu có được dùng cho môi trường/test này không? |
| **Row/tenant/time scope** | Các tenant/records/time window được phép chọn. |
| **Keys and joins** | PK/FK, composite keys, soft links, free-text references. |
| **Schema constraints** | NOT NULL, UNIQUE, regex/domain validation, indexes, encrypted columns. |
| **Relationships** | Customer → order → payment status; booking → support ticket. |
| **Sensitive copies** | Attachments, backups, search, caches, event topics, analytics exports. |
| **Destinations and recipients** | Dev, staging, QA vendor, CI runner, analytics/AI tools, region. |
| **Retention and deletion** | Snapshot TTL, source delete, current consent/processing changes, restore. |
| **Evidence** | Classification/ref, approval, inventory timestamp, schema hash, owner. |

### Unknown fields bị mặc định loại hoặc chặn

Một bảng có thể thêm **customer_private_note** hoặc JSON field chứa thông tin nhạy cảm sau khi masking policy được viết. Pipeline **SELECT * rồi mask các cột đã biết** sẽ rò cột mới. Thay bằng **explicit allowlist**, schema drift detection, **reject unknown fields** và review khi business schema đổi.

### Kiểm kê cả dữ liệu ngoài database

Một lịch hẹn có thể liên kết với **support chat, appointment attachment, notification email, outbox event, Kafka payload, Redis cache và BI extract**. Chỉ masking các bảng PostgreSQL không làm sạch các bản liên quan nếu test environment cũng khôi phục các services đó.

## 6. Purpose-to-field matrix cho từng nhóm test

Ví dụ dịch vụ đặt lịch với fields:

~~~text
tenant_ref, customer_ref, booking_ref, email, phone,
full_name, home_address, appointment_time,
service_type, location_code, status, cancellation_reason,
free_text_note, payment_reference, support_attachment_ref
~~~

Quy ước: **R** = cần cho test, **D** = dùng dạng dẫn xuất/giảm chi tiết, **C** = có điều kiện, cần đánh giá riêng, **N** = không cần và nên loại.

| Field | Unit API validation | Integration booking lifecycle | Performance/load | QA support UI |
| --- | --- | --- | --- | --- |
| **tenant_ref** | D – tenant giả | R/D – giữ isolation | D – nhiều tenant giả | R/D – verified scope |
| **customer_ref** | D – synthetic ID | D – giữ FK mapping | D – generated keys | D – opaque linkage |
| **booking_ref** | D | R/D – giữ joins | D | R/D |
| **email** | D – fixed invalid-domain samples | D – unique safe addresses | D – safe dummy contacts | D – display masked fixture |
| **phone** | N hoặc D – fake format | D – không gọi thật | N | D – placeholder |
| **full_name** | N | D – synthetic names | N | D – synthetic name |
| **home_address** | N | N | D – coarse region nếu cần | D/C – synthetic address |
| **appointment_time** | D | R/D – preserve relative order | D – realistic windows | R/D |
| **service_type/location** | R nếu validation | R – domain valid | D – preserve distribution | R |
| **status** | R | R | R/D | R |
| **cancellation_reason** | C – enumerated fixture | R/C – state transition | D – category frequencies | C |
| **free_text_note** | N | N/C – approved synthetic text | N | D/C – redacted or synthetic |
| **payment_reference** | N | D – fake non-chargeable token | N | N |
| **support_attachment** | N | N | N | C – synthetic/redacted file |

**R là cần cho logic test, không mặc nhiên giữ raw value.** Test uniqueness của email chỉ cần địa chỉ giả unique; test join customer–booking chỉ cần **khóa nhất quán**, không cần source customer ID lộ ra môi trường QA.

### Không đưa quá nhiều dữ liệu để tăng realism

Một test kiểm tra “hủy lịch và hoàn quota” có thể cần vài records theo trạng thái và timestamps, không cần 5 năm hồ sơ khách. Tính **cần thiết, volume và sensitivity** phải được chứng minh theo mục tiêu; nếu test hiệu năng cần record count lớn, **synthetic expansion** có thể bổ sung mà không lặp real PII.

## 7. Hai loại test datasets: hoàn toàn synthetic và masked production-derived

| Tiêu chí | Synthetic-first | Masked production-derived |
| --- | --- | --- |
| **Nguồn** | Rules/scenarios/factory hoặc generator. | Dữ liệu có nguồn từ production, biến đổi theo contract. |
| **Privacy exposure** | Thấp hơn nếu không huấn luyện generator trên dữ liệu thật và fixtures không lộ secret. | Có liên hệ với người thật, cần rights/eligibility và linkability review. |
| **Relationships** | Phải lập model dữ liệu và generator. | Có quan hệ thật, cần remap FK nhất quán. |
| **Distribution** | Có thể giả tạo hoặc thiếu long-tail. | Dễ giữ thống kê thật nhưng cũng lộ outliers/rare cohorts. |
| **Edge cases** | Dễ chủ động tạo invalid/rare cases theo test. | Có thể có nhưng lẫn PII và thiếu expected outcomes. |
| **Reproducibility** | Seed cố định và scenario refs. | Manifest/mapping policy, có thể không deterministic qua snapshot. |
| **Retention/deletion** | Có thể tạo lại, TTL ngắn. | Cần lineage tới source/subject và downstream cleanup. |
| **Third-party sharing** | Thường phù hợp hơn nếu dữ liệu thật hoàn toàn không được dùng. | Cần approvals/vendor terms và controls riêng. |

### Tiêu chí chọn

1. **Synthetic có đạt mục tiêu test không?** Nếu có, ưu tiên tránh sao chép production-derived records.
2. Nếu cần realistic distribution/complex relational behaviors, chứng minh bằng **coverage gap hoặc benchmark**, rồi chỉ lấy **hàng/cột/time window tối thiểu**.
3. Dù chọn loại nào, test environment vẫn cần **no real outbound notifications/payments, IAM, cleanup, logging và secret controls**.
4. Nếu generator học từ real records, phải đánh giá **training-data memorization, nearest-neighbor và release constraints**, không tự gọi synthetic là anonymous.

## 8. Kiến trúc an toàn cho masked test data pipeline

~~~mermaid
flowchart TD
    GOV["Approved test purpose and data contract"] --> GATE["Verified job and source eligibility gate"]
    SRC[("Protected production sources")] --> EXT["Trusted bounded extraction"]
    GATE --> EXT
    EXT --> TR["Secure staging: mask, redact, generate, remap"]
    TR --> VAL["Privacy + referential integrity + test utility gates"]
    VAL --> DEC{"All required checks pass?"}
    DEC -- "No" --> HOLD["Quarantine, safe failure metadata, remediation"]
    DEC -- "Yes" --> PUB[("Versioned approved masked dataset")]
    PUB --> CI["Ephemeral CI/test runner"]
    PUB --> STG["Scoped staging / QA"]
    PUB --> PERF["Isolated performance environment"]
    PUB --> LIFE["TTL, copy inventory and cleanup"]
    EXT -. "Source references and version" .-> LINE[("Protected lineage and deletion ledger")]
    PUB -. "Dataset/version and recipients" .-> LINE
    LINE --> LIFE
    HOLD --> LIFE
~~~

### Những ranh giới phải rõ

- **Production zone:** nguồn, privileges, KMS, row eligibility và current deletion decisions.
- **Secure transform zone:** nơi có quyền xử lý dữ liệu gốc trong khoảng ngắn; hạn console/log/export, workspace riêng.
- **Release gate:** scan, schema, linkability và relational/utility tests với nguồn evidence.
- **Non-production zone:** chỉ dataset đã phê duyệt; quyền thấp hơn, TTL và no-egress tới người thật.
- **Audit/control plane:** policy/version/manifest/recipient/outcomes nhưng không chứa raw payload.

### Một job không nên chọn đích tùy ý

Không nhận **destination_url do caller cung cấp, tenant_override, skip_masking=true, approved=true** như quyền hạn. Backend resolve **workload identity, scope, data contract và destination allowlist** từ registry tin cậy. Nếu cần thay mục tiêu test, field hay recipient, phải đi qua review/change control.

## 9. Chọn kỹ thuật masking theo ngữ nghĩa field

Không nên dùng một hàm **replace_every_string_with_TEST** cho mọi field. Một **FK, datetime, enum, free-text, email, coordinate, amount hoặc token** có yêu cầu khác nhau. Quyết định masking phải xét mục tiêu test, classification, bản ghi liên kết, format và rủi ro còn lại.

| Field type | Biện pháp gợi ý | Ví dụ trước → sau | Cần kiểm tra |
| --- | --- | --- | --- |
| **Direct name** | Synthetic replacement, mapping per entity. | Tên thật → Người Dùng Mẫu 042. | Không giống real name; ứng dụng hiển thị Unicode đúng. |
| **Email** | Replace bằng địa chỉ dành cho test, chặn gửi. | real inbox → user-042@example.invalid. | UNIQUE, format, domain không gửi được, app notification off. |
| **Phone** | Placeholder hoặc synthetic number trong vùng dành riêng/được bảo đảm không định tuyến. | Số thật → TEST-PHONE-042. | Validation, no SMS/call; không chọn số ngẫu nhiên có thể có người dùng. |
| **National/personal identifier** | Loại field hoặc tạo mã giả có nhãn test riêng. | Real ID → fake scoped ID. | Không vô tình trùng ID hợp lệ; không bị downstream coi là real. |
| **Bank/payment reference** | Non-production sandbox token/placeholder. | Production payment ref → sandbox fake ref. | Không liên kết live processor hoặc có khả năng charge. |
| **Address** | Synthetic address hoặc region bucket. | Địa chỉ cụ thể → vùng giả/địa chỉ mô phỏng. | Không dẫn hướng giao hàng thật, domain rules vẫn thỏa. |
| **DOB/age** | Bucket/year shift theo mục tiêu. | Exact date → range/cohort. | Age threshold test, rare combinations, date consistency. |
| **Order ID** | New surrogate key với mapping. | source order ref → test-order-uuid. | PK/FK/joins, uniqueness, external refs. |
| **Date/timestamp** | Consistent per-entity shift/bucketing. | 2026-xx-xx → shifted test date. | Relative sequence, SLA, timezone/DST, no future leakage. |
| **Enum/status** | Giữ category values khi không nhạy cảm hoặc synthesize. | PAID/CANCELLED → same enum. | Valid transitions, business semantics, rare cases. |
| **Currency/amount** | Bounded scaling, synthetic distribution, categories. | Real invoice value → generated valid test amount. | Sum/balance, ranges, privacy từ số quá hiếm. |
| **Geolocation** | Coarsen, synthesize, jitter theo policy. | Exact coordinates → safe test region. | Linkability, spatial business constraints. |
| **Free text** | Remove/redact/synthesize task text. | Raw support note → safe scenario note. | PII/secret detection, language, test assertions. |
| **Binary/document** | Replace by synthetic fixture, approved redaction. | Passport scan → mock document. | OCR/EXIF/thumbnails/versions/attachments. |
| **Secrets** | Drop, generate test-only secret trong vault. | Real API key → no field / sandbox key. | Không lưu production secret ở bất kỳ artifact. |

### Format-preserving masking: hữu ích nhưng có giới hạn

Giữ đúng chiều dài, dấu phân cách hoặc checksum của một mã có thể cần cho kiểm thử validation. Nhưng **mã giả trông giống mã thật** có thể bị một dịch vụ bên ngoài xử lý như mã thật, gây gửi nhầm hoặc khớp nhầm khách. Luôn gắn **test namespace/environment**, chặn integrations thật, và chỉ tạo **test-number ranges đã được chứng minh là dành cho thử nghiệm** nếu phải tương tác với telecom/payment.

### Một số trường nên loại, không cần masking

Nếu test không dùng **support_note, raw session token, IP history, legal document hoặc secret**, việc **không trích xuất** an toàn hơn mọi phép thay thế. Có thể giữ flag/enum giả nếu test chỉ cần biết “có đính kèm hay không” hoặc “payment succeeded” thay vì full nội dung.

## 10. Deterministic masking, tính ổn định và linkability

**Deterministic masking** đảm bảo cùng một giá trị đầu vào trong cùng **scope** nhận một giá trị giả nhất quán. Điều này hữu ích khi nhiều bảng lưu cùng email/customer_ref. Tuy nhiên, một token ổn định xuyên nhiều môi trường, thời gian hoặc vendor có thể trở thành **global correlation key**.

### Các mức ổn định cần chọn

| Mức | Khi hữu ích | Điều cần tránh |
| --- | --- | --- |
| **Trong một lần build dataset** | Mapping PK/FK và các bản ghi liên quan. | Không cần giữ source→test mapping sau phát hành nếu không còn nhiệm vụ. |
| **Trong một môi trường test** | So sánh nhiều test runs, stable fixtures. | Mapping có thể trở thành lịch sử người thật lâu dài. |
| **Theo purpose/team** | Một nhóm QA cần tính nhất quán giữa snapshots được phê duyệt. | Không cho team khác correlate dữ liệu gốc qua same token. |
| **Xuyên môi trường/tổ chức** | Hiếm khi thật cần. | Rủi ro joinability lớn; cần justification và governance rất chặt. |

### Cách thiết kế mapping

Có thể tạo **random surrogate ID** và map qua bảng tạm trong trusted zone:

~~~text
trusted_customer_ref  ->  generated_test_customer_ref
trusted_booking_ref   ->  generated_test_booking_ref
trusted_ticket_ref    ->  generated_test_ticket_ref
~~~

Khi một bản ghi customer có ba bookings, ba rows booking đều tham chiếu **generated_test_customer_ref** của customer tương ứng. **Không đưa cả hai phía mapping ra test DB**; file mapping có thể tái nhận diện toàn bộ dataset.

### Tại sao plain hash không phải giải pháp universal?

Hash trực tiếp **email, phone, national ID** tạo kết quả có thể dò qua dictionary vì input có cấu trúc/entropy hạn chế. HMAC với key bảo mật có thể giảm một số rủi ro khi người ngoài không có key, nhưng:

- Stable output vẫn **liên kết records** trong cùng scope.
- Key cần tách khỏi application test runner, logs và CI artifacts.
- Một output không tự an toàn nếu **đặc trưng nguồn khác** còn lộ.
- Nếu dùng HMAC truncation, phải xét **xác suất collision, format, input normalization và namespace**.
- Không dùng pseudonym stable như một chứng nhận anonymization.

### Đừng tự “deterministic” bằng seed bí mật cố định trong repo

Một seed hoặc mapping key hard-code ở source code có thể cho phép người khác tạo lại token từ danh sách ứng viên. Nếu mục tiêu chỉ là **repeatable synthetic fixtures**, dùng **public seeded Faker-style generator không có nguồn PII**; nếu dữ liệu production-derived cần tokenization thì **secret key/vault ở trusted zone** và role riêng.

## 11. Referential integrity: preserve relations, không preserve identities

Masked dataset có thể **đúng định dạng nhưng sai nghiệp vụ** nếu khách và đơn hàng bị thay IDs không nhất quán. Quan hệ cần thiết cho test phải được xử lý như **graph**, không phải chỉ các chuỗi riêng lẻ.

~~~mermaid
flowchart TD
    C[("customer: source customer_ref")] --> B[("booking: source booking_ref")]
    B --> P[("payment status / sandbox token")]
    B --> T[("support ticket")]
    C -. "scoped surrogate map" .-> CM[("test customer_ref")]
    B -. "scoped surrogate map" .-> BM[("test booking_ref")]
    CM --> BT[("masked bookings")]
    BM --> BT
    BT --> PT[("synthetic payment states")]
    BT --> TT[("redacted/synthetic tickets")]
~~~

### Các ràng buộc thường gặp

1. **PK uniqueness:** generated surrogate không trùng trong một table/tenant scope.
2. **FK integrity:** mọi child tham chiếu parent đã được transform.
3. **Composite keys:** kết hợp tenant_ref + natural_ref cần remap đồng nhất, tránh tenant collision.
4. **Many-to-many:** join tables cần mapping cả hai đầu và distinct pairs.
5. **Polymorphic references:** resource_type + resource_id cần map theo đúng loại.
6. **Event/source external refs:** những opaque IDs trong event, cache, search phải cùng mapping hoặc được loại.
7. **Uniqueness business rule:** email duy nhất theo tenant hay toàn hệ, tùy actual constraint.
8. **Sequences:** order status transitions phải hợp lệ cho test.
9. **Financial consistency:** detail amounts, tax, refund và grand total phải khớp nếu test cần.
10. **Temporal integrity:** created_at ≤ updated_at; appointment/paid/cancel events có thứ tự có nghĩa.

### Một mapping nhất quán vẫn chưa đủ an toàn

Nếu giữ nguyên **ngày, địa điểm hiếm và số tiền cực đặc biệt**, một chuỗi booking có thể được nối với người thật qua dữ liệu công khai. Referential integrity là yêu cầu **utility**, không thay risk assessment về **linkability**. Có thể phải **coarsen data, re-synthesize rare records hoặc chọn synthetic baseline** khi cấu trúc quá đặc thù.

## 12. Uniqueness, validation và format consistency

Một kỹ thuật masking có thể vô tình đưa mọi email thành **test@example.invalid**, khiến UNIQUE constraint fail hoặc test duplicate detection sai. Tương tự, xóa số phone hoàn toàn có thể phá validation vốn đang cần kiểm thử.

### Quy tắc thiết kế

| Constraint | Phương án | Anti-pattern |
| --- | --- | --- |
| **UNIQUE email** | user-<generated-id>@example.invalid, no actual email delivery. | Mọi row cùng một email hoặc domain có thể gửi ra ngoài. |
| **Nullable contact** | Preserve null/non-null category nếu cần test, synthetic content cho non-null. | Convert tất cả NULL thành non-NULL và mất test null handling. |
| **Regex/format validation** | Test-only namespace hoặc synthetic value đúng checker, có safety guards. | Số điện thoại ngẫu nhiên vô tình là số thật. |
| **Length/truncation** | Boundary fixtures có lengths/bins theo schema. | Replace bằng chuỗi ngắn cố định làm mất overflow tests. |
| **Case and diacritics** | Synthetic multi-lingual names, Unicode test cases. | Tất cả chuyển ASCII khiến mất lỗi encoding. |
| **Unique per tenant** | Remap trong scope với collision test. | Stable global ID dẫn đến join xuyên tenant. |
| **Index selectivity** | Generate phân bố có kiểm soát nếu test performance cần. | Mask tất cả thành constant làm query plans sai. |
| **CHECK constraint** | Preserve valid enum/domain semantics hoặc generate test invalid records riêng. | Masking làm dữ liệu không insert được nhưng bỏ qua lỗi. |

### Email dành cho test

Địa chỉ có hậu tố **example.invalid** là địa chỉ minh họa trong vùng tên dành cho sử dụng đặc biệt, không phải inbox khách thật; vẫn phải **tắt outbound mail** và cấu hình email sink an toàn. Một test environment có thể dùng **mail catcher/no-egress**, không dựa chỉ vào domain giả để ngăn mọi side effect.

### Phone và address

Nếu hệ yêu cầu **E.164/geo-validated phone/address** để test, cần dùng **fixtures/number ranges được xác minh không định tuyến và phù hợp quốc gia cụ thể** hoặc mock validation/integration. Không tự sinh số trông hợp lệ rồi giả là không thuộc người thật. Đối với delivery/routing, sử dụng **sandbox địa chỉ giả và chặn giao vận**.

## 13. Mask thời gian mà không phá thứ tự nghiệp vụ

Thời gian thường là **quasi-identifier**: một cuộc hẹn vào thời điểm hiếm có thể liên kết với cá nhân dù contact đã giả. Nhưng randomize từng cột độc lập sẽ phá các test SLA và lifecycle.

### Cách tiếp cận

1. Xác định **đơn vị test** cần: ngày, khung giờ, sequence, timezone, SLA deadline.
2. Chọn **shift hoặc generate thời gian theo một entity/session**; các timestamps liên quan dùng cùng offset khi giữ relative interval.
3. Giữ **order của events** và duration khi đó là test objective.
4. Nếu không cần timestamp chính xác, **bucket theo ngày/tuần/tháng** hoặc chuyển sang synthetic calendar.
5. Kiểm tra **timezone offsets, daylight-saving transitions, leap days, month end** ở fixtures độc lập để không tạo assumption sai.
6. Khi shift, vẫn kiểm tra **NOT NULL, created≤updated, payment≤refund, placed≤cancelled** và các business rule.
7. Tạo riêng boundary scenarios để test năm nhuận/DST; không phụ thuộc ngẫu nhiên từ production.

### Ví dụ

~~~text
Nguồn:
booking.created_at         = T0
booking.appointment_time   = T0 + 4 ngày
booking.cancelled_at       = T0 + 2 ngày

Test (entity-level offset +35 ngày):
booking.created_at         = T0 + 35 ngày
booking.appointment_time   = T0 + 39 ngày
booking.cancelled_at       = T0 + 37 ngày
~~~

Tất cả offsets được sinh trong secure zone; không giữ **T0/offset mapping** trong test DB nếu không cần. Đổi thời gian có thể gây lệch **ngày trong tuần, mùa vụ, holiday** nên phải đo utility theo test task.

### Không đơn giản thêm 365 ngày cho tất cả rows

Nếu vẫn giữ nguyên relative dates và location/service hiếm, dataset có thể vẫn cho phép link với lịch thật theo cấu trúc. Một offset đồng loạt có thể dễ suy ra nếu attacker biết vài cặp gốc. Đây là **pseudonymization of timestamps**, không chứng minh anonymization.

## 14. Giữ phân bố và tính hữu ích cho performance tests

Performance testing cần **row counts, cardinality, selectivity, join depth, size distribution, skew, null rates và hot keys**, nhưng không nhất thiết cần từng giá trị thật.

| Đặc tính | Vì sao cần | Cách giảm privacy exposure |
| --- | --- | --- |
| **Record count** | CPU/I/O/size, query throughput. | Generate synthetic records theo quy mô yêu cầu. |
| **Cardinality** | Index/query plan và join strategy. | Synthetic unique keys với phân bố tương đương. |
| **Skew** | Hot tenants, hotspot contention. | Generated Pareto-like sizes, không lặp exact rare customer. |
| **Null percentage** | Validation và query selectivity. | Synthetic null patterns. |
| **Date seasonality** | Scheduling/aggregation/load. | Aggregate statistics rồi sinh lịch synthetic. |
| **String length** | Payload/serialization/truncation. | Generate độ dài theo bins, không copy text thật. |
| **Attachment size** | Storage throughput/network. | Fake binary files không mang nội dung thật. |
| **State distribution** | Retry/cancellation/refund workflows. | Preserve approved category ratios, generate safe synthetic rows. |
| **Rare edge cases** | Error handling. | Tạo test scenarios có chủ đích thay vì dùng outlier thật. |

### Utility score và privacy risk cần đánh giá cùng nhau

Một dataset masked giữ **tất cả amounts/time/location** có thể đạt benchmark rất sát production nhưng tăng linkability. Ngược lại, một dataset toàn giá trị constant có thể an toàn hơn nhưng làm mất index selectivity. Giải pháp là **mô hình hóa thống kê được phép ở mức aggregate**, **sinh mẫu mới** và kiểm thử theo **benchmarks đã định**, không cố giữ mọi trace nguyên bản.

### Statistic disclosure

Thống kê hiếm vẫn có thể bộc lộ cá nhân, ví dụ một tenant chỉ có một giao dịch cực lớn. Áp **clipping, bucketing, small-cell protection, noise/DP khi được thiết kế và kiểm chứng** hoặc sinh nhóm giả có chủ đích, không export raw outlier rồi gọi là “aggregate”.

## 15. Mask structured PII, tài chính và secrets

### Trường thông tin liên hệ

**Full name, email, phone và address** không có vai trò giống nhau. Name có thể cần kiểm tra Unicode; email cần uniqueness; phone cần validation format; address cần region compatibility. Mỗi field có **transformation riêng và fixture test**.

### Payment data

Không chuyển **real payment credentials/card data, bank account details, production payment tokens** sang staging. Dùng **sandbox processor và test payment methods/tokens do nhà cung cấp quy định cho môi trường thử nghiệm**, tách credentials/config khỏi production. Khi test refund/capture, ngăn endpoint live; chỉ giữ **status/amount scenarios** đủ.

### Session/authentication

Không copy **password hashes, reset tokens, API keys, OAuth refresh tokens, cookies, MFA seeds, encryption key material** để test authentication. Tạo **test identities, credentials và secrets riêng** trong vault non-prod, rotation/TTL và no-shared-prod trust. Hash password có thể là dữ liệu xác thực nhạy cảm; “đã hash” không đủ để an toàn phát hành sang dev.

### Financial business rules

Nếu test cần kiểm tra **invoice total = items + tax - discount**, randomize từng amount một cách độc lập sẽ làm mất consistency. Hãy **generate transaction fixture** từ product price catalog giả hoặc transform ở cấp giao dịch có kiểm soát, rồi tính lại các derived values. Không lưu exact rare financial amounts chỉ để giữ số học.

### Masking identifiers

Một mã **customer_ref** có thể đã được coi “opaque”, nhưng nếu CRM/support logs và data export cũng giữ cùng ID, nó giúp link qua hệ. Tạo **test namespace/surrogate mapping**, loại hardcoded production refs khỏi URL/correlation và external interfaces.

## 16. Free text, JSON và dữ liệu khó nhìn thấy

Những trường như **notes, issue_description, address_line2, metadata_json, search_text** có thể chứa tên người, số điện thoại, thẻ, tài khoản, mã xác thực, bí mật kinh doanh hoặc dữ liệu của người thứ ba. Detector dựa vào tên cột thường bỏ sót.

### Quy trình đề xuất

1. **Phân loại purpose:** test có cần free text thật hay chỉ cần **intent/category/length/language/empty state**?
2. Ưu tiên **synthesize safe text templates** theo task; nếu không cần thì **drop**.
3. Nếu cần nguồn text thật để giữ ngữ nghĩa, xử lý **trong secure zone với quyền/approval riêng**.
4. Scan **PII + secrets + contextual patterns**, sử dụng phương pháp theo ngôn ngữ và domain.
5. **Redact ở nội dung thực**, không chỉ render ẩn. Đặt placeholders có kiểm soát khi cần.
6. Xử lý **nested JSON paths, arrays, key names và value types**.
7. Kiểm tra **URL, stack trace, SQL, markdown, quoted message, code snippet và hidden characters**.
8. Lấy mẫu kiểm tra **false negatives/positives** bởi reviewer có quyền, không export raw snippets vào ticket.
9. Validate schema/content sau transform, rồi **re-scan output artifact**.
10. Nếu không thể đảm bảo mức rủi ro yêu cầu, **quarantine/reject source** hoặc dùng synthetic substitute.

### Ví dụ JSON

~~~json
{
  "source_example": {
    "customer_ref": "source-opaque-ref-only-inside-trusted-zone",
    "description": "Tôi muốn đổi lịch; số liên hệ có trong nội dung gốc",
    "metadata": {
      "source_channel": "web",
      "extra_note": "nội dung không được phép chia sẻ với tester"
    }
  },
  "safe_test_export": {
    "customer_ref": "test-customer-042",
    "description": "Tôi muốn đổi lịch hẹn giả lập.",
    "metadata": {
      "source_channel": "web"
    }
  }
}
~~~

**Đây là cấu trúc minh họa**, không phải log chứa raw dữ liệu thật. Trong production pipeline, **source_example** không được copy vào output, audit, error logs hay CI artifacts. Chỉ publish **safe_test_export** theo contract.

### Format-preserving text có thể giữ linkability

Thay phone thành PHONE_1 nhưng để nguyên **tên phòng khám hiếm, ngày cụ thể, quan hệ gia đình** vẫn có thể nhận diện. Nếu trường hợp hiếm không cần cho test, hãy synthesize toàn case; nếu bắt buộc giữ behavior, cần **risk review, giảm dữ liệu phụ và môi trường hạn quyền**.

## 17. File attachments, PDF, screenshots, images và audio

Masking database có thể không tác động tới object storage. Một record hỗ trợ chỉ lưu **attachment_ref**, nhưng bản file gốc vẫn có hóa đơn, giấy tờ, audio hoặc video ở test bucket sau restore.

| Định dạng | Dữ liệu ẩn và rủi ro | Cách xử lý |
| --- | --- | --- |
| **PDF/document** | Text layer, OCR, embedded images, comments, form fields, revisions. | Replace by synthetic file hoặc redaction thực rồi kiểm tra extraction, versions. |
| **Spreadsheet** | Hidden rows/columns/sheets, formulas, cached data, comments, external links. | Generate synthetic workbook và kiểm tra hidden objects/links. |
| **Image** | Face, license plate, ID document, background, EXIF GPS. | Synthetic image/crop/redact; metadata scrub và visual QA. |
| **Audio** | Giọng nói, background speech, names, numbers. | Synthetic recording/transcript hoặc modality-aware redaction và verification. |
| **Video** | Faces, location, sequence, subtitles, audio track. | Synthetic clip, tracked masks và kiểm tra toàn bộ track. |
| **Logs/stack traces** | Request bodies, SQL binds, Authorization header. | Synthetic traces/redacted structured diagnostic data. |
| **Archives/backup files** | Nested binaries và multiple versions. | Inventory/decompress only trusted zone; unsupported files bị reject. |

### Không dùng overlay đen thay redaction PDF

Vẽ hình chữ nhật màu đen lên trang có thể để nguyên text layer/OCR bên dưới. **An toàn phải kiểm tra bytes/content đã phát hành**, không chỉ preview. Với file phức tạp và high-risk, **synthetic replacement** thường dễ kiểm chứng hơn cố giữ attachment thật.

### Media QA không có nghĩa xử lý bằng OCR hàng loạt

Quy trình thực có thể dùng các công cụ phù hợp để phát hiện vùng nhạy cảm, nhưng phải công bố **false-negative coverage, hạn chế của detector và review**. Trong bài này không xử lý tài liệu thật; examples và fixtures nên được tạo giả ngay từ đầu.

### Test upload/download

Nếu mục tiêu là test file size/MIME/virus scanner/API, tạo **test artifacts giả** theo kích thước và định dạng; không cần export hồ sơ thật. Có thể dùng **canary strings** rõ ràng để xác minh file do test sinh và không chứa production data.

## 18. Quasi-identifiers, re-identification và phép kiểm tra privacy

Quasi-identifiers là những trường không trực tiếp nêu tên người nhưng khi kết hợp có thể xác định một người: **timestamp chính xác, địa điểm, tuổi/nhóm, tổ hợp dịch vụ hiếm, lịch sử hành vi, số tiền, job title, địa lý**.

### Một ví dụ tưởng đã masked

~~~text
full_name       -> "Khách Hàng Thử 042"
email           -> "user-042@example.invalid"
phone           -> "TEST-PHONE-042"
appointment_at  -> nguyên phút/giây production
service_type    -> dịch vụ đặc biệt hiếm
location_code   -> chi nhánh rất nhỏ
support_note    -> nguyên văn nội dung gốc
~~~

Dataset vẫn có thể nhận diện qua **appointment_at + service_type + location_code** và ngay trong support_note. Chỉ thay ba direct identifiers không đủ.

### Các bước đánh giá

1. Xác định **attacker/recipient**: dev có quyền đọc bảng khác, vendor QA, nhân viên nội bộ, hay công chúng?
2. Liệt kê **auxiliary information** có khả năng hiện hữu mà không giả attacker biết mọi thứ.
3. Đánh giá **uniqueness, small groups, outliers, longitudinal patterns và graph structure**.
4. Kiểm tra khả năng **join với source khác hoặc các masked datasets phát hành trước**.
5. Đánh giá **text/media hidden identifiers** và các trường mới chưa classification.
6. Quyết định **drop/coarsen/synthesize/limit audience** với ngưỡng rủi ro được duyệt.
7. Đo lại **test utility** sau privacy transform, không đánh đổi mù quáng.
8. Tài liệu hóa **residual risk, evidence, reviewer và assumptions**.

### K-anonymity không phải tấm giấy bảo đảm

Những kỹ thuật như **k-anonymity/l-diversity/t-closeness** có thể hỗ trợ một số tập dữ liệu phát hành, nhưng phụ thuộc quasi-identifiers, external data và cách người nhận sử dụng. Không có một giá trị k chung chứng minh masked dataset an toàn trước mọi kiểu **membership inference, differencing hoặc identity linkage**.

### Kỹ thuật tăng cường không thay quyền dùng dữ liệu

DP statistics, synthetic generators và HMAC có thể giảm rủi ro trong phạm vi xác định, nhưng **không tự cấp quyền sử dụng nguồn data cho test**, không loại bỏ trách nhiệm retention, và không bảo đảm các bản copy raw đã biến mất. Khi có DP claim phải xác định **unit, epsilon/delta, accounting, composition và utility**, không thêm noise ngẫu nhiên rồi gọi là DP.

## 19. Điều kiện được phép dùng production-derived data cho test

**Dữ liệu có ở production không tự được phép tái sử dụng trong mọi môi trường.** Cần có quyết định theo **processing purpose, đối tượng, retention, data protection policy, hợp đồng/vendor, khu vực và nhu cầu cụ thể**. Không tự suy mọi trường hợp phải có cùng một cơ sở pháp lý hay một flag consent chung.

### Quyết định trước extraction

| Câu hỏi | Ý nghĩa |
| --- | --- |
| **Test objective?** | Vì sao synthetic fixtures không đủ, cần loại record/distribution nào? |
| **Source purpose compatibility?** | Việc dùng lại cho dev/test có nằm trong phạm vi được phép hoặc đã được review chưa? |
| **Scope/tenant?** | Những tenant, subject, rows nào có thể đưa vào? |
| **Current eligibility?** | Có deletion, expiry, opt-out/processing change hoặc legal hold hạn dùng không? |
| **Sensitive fields?** | Direct identifiers, secrets, special categories, employee/child/third-party data? |
| **Destination?** | CI, QA, vendor, local dev, region/account nào? |
| **Data handler?** | Ai đọc raw trong secure zone, ai chỉ đọc masked output? |
| **Masking proof?** | Expected field allowlist, classifier tests, quality/linkability metrics? |
| **Lifetime?** | TTL theo purpose, copy inventory và phương pháp xóa? |
| **Model/analytics reuse?** | Masked test set có được dùng cho AI training hay export tiếp không? Mặc định không. |

### Legal hold không cấp quyền test

Một record đang được giữ để đáp ứng nghĩa vụ có thể không được dùng lại làm fixture hoặc training. Cần tách **retention authority** khỏi **test processing eligibility**; hold không đồng nghĩa “allowed_for_all_purposes”.

### Current eligibility và stale snapshots

Nếu dataset được build dựa vào snapshot cũ nhưng **source record đã bị xóa/thu hồi trong lúc build hoặc trước lần dùng tiếp**, cần chính sách **current deletion watermark, dataset invalidation và rebuild/release gate**. Không giả rằng approval của bản dump 6 tháng trước còn vô hạn.

## 20. Các bước triển khai end-to-end có thể đối soát

### Bước 1: Định nghĩa test plan

Viết rõ **test scenarios, coverage/risk, required fields, record count, relationships, time distribution và users/recipients**. Chọn synthetic trước; chỉ xin production-derived data khi có lý do cụ thể.

### Bước 2: Phê duyệt scope và map nguồn

Data owner xác nhận **row/tenant/time constraints, classification, conditions và retention**; security/privacy owner xem **khu vực, đối tác, trust boundary, current deletion/hold**; test owner nêu utility.

### Bước 3: Đóng băng contract/version

Tạo **manifest** gồm source schema version, field allowlist, transformation version, reference-map scope, expected test properties, owner, expiry, destination và review evidence.

### Bước 4: Trích xuất tối thiểu trong secure zone

Thực thi **projection-at-source**, verified tenant/row eligibility, bounded time window/limit. Không **SELECT *** vào CSV staging ngoài quyền, không log raw query binds, không cho job lấy tùy ý source DB và destination URL.

### Bước 5: Sinh surrogate và biến đổi có thứ tự

Map **tenant/customer/booking** ở trusted zone, chuyển quan hệ, cập nhật dates, synthesize contacts/attachments, loại secrets/raw notes. Nếu cần kiểm tra uniqueness, giải quyết collisions trước publish.

### Bước 6: Kiểm định schema và business rules

Test **PK/FK, enum, null ratios, uniqueness, ordering, amount arithmetic, expected class distributions và test coverage**. Kiểm tra data-quality không cần lưu raw rejected rows ở general logs.

### Bước 7: Kiểm định privacy và lineage

Scan **output hiện tại**, metadata, file attachments và pipeline logs; test fake PII/secret markers; đánh giá quasi-identifiers, low-frequency cohorts và stable linkage across snapshots. Ghi **review outcome** theo scope, không tuyên bố “100% không PII” nếu detector có false negatives.

### Bước 8: Phát hành có điều kiện

Chỉ publish **versioned masked output** tới destination đã duyệt, với **dataset classification, owner, TTL và deny external egress**. Không publish source↔test mapping hoặc secret key.

### Bước 9: Kiểm soát test execution

Tắt **notifications, real payments, real SMS/phone, production callbacks/webhooks, outbound marketing**; cấu hình sandbox endpoints và kiểm tra CI artifact/log retention. Không để dev test gọi nhầm dịch vụ thật chỉ vì email đã giả.

### Bước 10: Retention và cleanup có chứng cứ

Theo dõi **staging copies, test DB, files, cache, broker, snapshots, backups, downloaded copies**, cleanup/expiry theo schedule. Sau incident/DSAR/deletion impact, dùng **lineage** để tìm dataset versions bị ảnh hưởng và xử lý per-target.

## 21. YAML data contract và masking policy

Ví dụ policy-as-data cho môi trường tích hợp của hệ đặt lịch. Các định danh và môi trường đều **giả lập**; đây là governance contract, không phải một engine masking chạy được ngay.

~~~yaml
policy_id: purpose_scoped_masked_test_data
policy_version: 5
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Development và testing
topic: Masked test data
default_decision: deny
owners:
  source_data: booking_data_owner
  test_purpose: booking_qa_owner
  security: data_protection_security
  privacy: processing_governance_owner
  platform: test_data_platform_owner
purpose:
  ref: booking_lifecycle_integration_tests
  approved_test_types:
    - booking_create_cancel_refund_simulation
    - booking_status_integration
  prohibited_uses:
    - production_email_sms_or_calls
    - real_payment_or_fulfillment
    - unrelated_customer_profiling
    - unapproved_foundation_model_training
source:
  asset_refs:
    - booking_appointments
    - booking_customers
  tenant_scope: from_verified_approved_scope
  time_window: reviewed_bounded_window
  require_current_processing_eligibility: true
  deny_deleted_or_expired_for_test_purpose: true
  legal_hold_not_equivalent_to_training_or_test_permission: true
  no_select_star: true
  no_raw_source_export_outside_secure_zone: true
data_contract:
  default_unknown_field_action: reject
  required_fields:
    - tenant_ref
    - booking_ref
    - customer_ref
    - appointment_time
    - appointment_status
    - service_type
  derived_fields:
    - synthetic_customer_email
    - synthetic_booking_reference
  excluded_fields:
    - production_auth_token
    - real_payment_credentials
    - support_note_raw
    - direct_phone
    - home_address
  relationship_rules:
    - remap_primary_and_foreign_keys_consistently
    - preserve_required_booking_lifecycle
    - deny_cross_tenant_relationship
  transforms:
    tenant_ref: scoped_generated_surrogate
    booking_ref: generated_surrogate_with_mapping
    customer_ref: generated_surrogate_with_mapping
    email: unique_example_invalid_domain
    phone: omit_or_explicit_nonroutable_fixture
    appointment_time: bounded_entity_consistent_time_shift
    free_text: drop_or_synthetic_scenario
    attachment: synthetic_replacement_only
    payment: sandbox_status_and_token_only
  constraints:
    - validate_primary_and_foreign_keys
    - validate_unique_email_per_scope
    - preserve_required_null_and_state_distributions
    - validate_time_order_and_transition
    - reject_secrets_and_unknown_personal_fields
release:
  secure_transform_zone_ref: approved_masking_environment
  destination_ref: qa-isolated-sandbox
  verified_workload_refs:
    - trusted_masked_data_job
  allowed_data_categories:
    - approved_synthetic_contact
    - approved_test_booking_state
  exclude_source_to_test_mapping_from_release: true
  no_external_side_effects: true
  no_production_callbacks: true
  prohibit_unknown_egress: true
  require_test_output_scan: true
  require_utility_and_privacy_review: true
storage:
  staging_retention_ref: secure_ephemeral_staging_schedule
  test_dataset_retention_ref: approved_qa_dataset_schedule
  ci_artifacts_retention_ref: approved_ci_artifact_schedule
  backup_retention_ref: approved_nonprod_backup_schedule
  encrypt_with_nonprod_scoped_keys: true
deletion:
  record_source_dataset_lineage_with_restricted_refs: true
  recheck_current_deletion_watermark: true
  quarantine_stale_or_invalidated_dataset: true
  protect_against_restore_resurrection: true
  track_per_copy_cleanup_outcomes: true
assurance:
  use_synthetic_pii_secret_canaries: true
  reject_unknown_sensitive_content_or_file: true
  verify_relational_integrity: true
  assess_quasi_identifier_risk: true
  protect_mapping_vault_and_revoke_after_job: true
  report_detector_limitations_and_known_unknowns: true
review_triggers:
  - new_source_field_or_sensitive_label
  - new_test_use_case_or_external_vendor
  - new_data_destination_or_region
  - source_processing_or_deletion_change
  - mapping_scope_or_key_change
  - privacy_scan_failure_or_integrity_failure
  - production_integration_accident
  - backup_restore_or_incident
~~~

### Policy file không tự enforce

Nếu Java job vẫn **SELECT *** hoặc backup script copy raw bucket, YAML này chỉ là tài liệu. Cần **database privileges, source-side projection, transformation versioning, CI publish gates, egress control, artifact scans và deletion workflows**. Các biến **tenant_scope, recipient và purpose** phải resolve từ hệ tin cậy, không lấy từ checkbox do caller tự đánh dấu.

## 22. JSON manifest: phiên bản masked test dataset

Một dataset đã được phát hành nên đi kèm **metadata đủ dùng để kiểm tra provenance**, không chứa bất kỳ source-to-test identity mapping hoặc sample PII thật.

~~~json
{
  "schema": "MaskedTestDatasetManifest:v3",
  "dataset_version_ref": "booking-qa-masked-demo-v7",
  "purpose_ref": "booking_lifecycle_integration_tests",
  "source_assets": [
    "booking_appointments",
    "booking_customers"
  ],
  "source_schema_version_ref": "booking-schema-demo-v12",
  "source_eligibility_snapshot_ref": "eligibility-demo-20261130",
  "masking_policy_ref": "purpose_scoped_masked_test_data:v5",
  "transformation_code_ref": "approved-masking-job-demo-v8",
  "destination_ref": "qa-isolated-sandbox",
  "classification": "Confidential-derived-test-data",
  "record_count": 2400,
  "field_contract_check": "PASS",
  "relational_integrity_check": "PASS",
  "privacy_scan": {
    "state": "REVIEWED",
    "test_fixture_ref": "synthetic-canaries-demo-v2",
    "residual_risk_review_ref": "review-demo-077",
    "known_limitations": [
      "automated_detector_cannot_prove_zero_reidentification"
    ]
  },
  "source_to_test_identity_map_included": false,
  "live_notifications_enabled": false,
  "live_payment_enabled": false,
  "retention_ref": "approved_qa_dataset_schedule",
  "copy_inventory_ref": "qa-dataset-copies-demo-v7",
  "created_at": "2026-11-30T09:00:00Z",
  "release_evidence_ref": "masked-release-review-demo-077"
}
~~~

### Metadata vẫn cần bảo vệ

Một manifest có thể tiết lộ **tên bảng, số records, business purpose và nơi tồn tại dataset**. Classification và quyền đọc manifest phải được quản trị, nhất là khi hệ multi-tenant hoặc có dự án nội bộ nhạy cảm.

### Release status khác test evidence

**field_contract_check=PASS** nghĩa là các trường đã kiểm tra khớp schema; **privacy_scan=REVIEWED** có nghĩa kiểm tra đã được review theo phương pháp và giới hạn đã ghi, không chứng minh tuyệt đối không còn một thông tin nhận diện nào. Không gộp các kết quả thành cờ **anonymous=true** tự động.

## 23. SQL PostgreSQL: source-side selection và row eligibility

Ví dụ dùng **PostgreSQL-like SQL** trên schema giả gồm **booking_customers**, **booking_appointments** và **processing_eligibility**. Chạy trong **trusted transform zone** bằng role được cấp quyền chính xác; query không được gửi tới QA database trước khi transformation và kiểm định.

~~~sql
-- SQL gần PostgreSQL, ví dụ kiến trúc; điều chỉnh schema và IAM thực.
-- Các parameters bắt buộc được cấp từ backend đã xác minh.
WITH eligible_customers AS (
    SELECT c.tenant_ref, c.customer_ref
    FROM booking_customers AS c
    JOIN processing_eligibility AS e
      ON e.tenant_ref = c.tenant_ref
     AND e.customer_ref = c.customer_ref
     AND e.purpose_ref = :approved_test_purpose
    WHERE c.tenant_ref = :verified_tenant_ref
      AND c.deleted_at IS NULL
      AND e.allowed = TRUE
      AND e.valid_from <= :trusted_now
      AND (e.valid_until IS NULL OR e.valid_until > :trusted_now)
      AND NOT EXISTS (
          SELECT 1
          FROM deletion_decisions AS d
          WHERE d.tenant_ref = c.tenant_ref
            AND d.customer_ref = c.customer_ref
            AND d.purpose_ref = :approved_test_purpose
            AND d.prohibits_current_use = TRUE
      )
)
SELECT
    a.tenant_ref,
    a.booking_ref,
    a.customer_ref,
    a.appointment_status,
    a.appointment_time,
    a.service_type
FROM booking_appointments AS a
JOIN eligible_customers AS ec
  ON ec.tenant_ref = a.tenant_ref
 AND ec.customer_ref = a.customer_ref
WHERE a.appointment_time >= :approved_start
  AND a.appointment_time < :approved_end
  AND a.deleted_at IS NULL
ORDER BY a.tenant_ref, a.booking_ref
LIMIT :reviewed_max_rows;
~~~

**Không có email/phone/address/support_note/payment_reference trong SELECT.** Nếu một test cần kiểm tra email uniqueness, có thể tạo **synthetic email** ở transform zone; không cần trích xuất email gốc để làm việc đó. FK customer_ref ở đây **chỉ dùng trong trusted zone** để build mapping và join, không được publish.

### Limit không thay tenant authorization

LIMIT 1000 không bảo đảm an toàn khi query không filter tenant/purpose. **Source-side projection, current eligibility, owner-approved time/row scope và least-privilege DB role** là controls riêng; LIMIT giúp giảm volume nhưng không tạo quyền sử dụng records.

### Snapshot consistency

Nếu khách bị xóa hoặc quyền xử lý thay đổi trong lúc job build, dữ liệu có thể bị stale. Cần **transaction/snapshot semantics, extraction cutoff, deletion watermark và release-time recheck** theo SLA/risk. Một query đọc đúng lúc bắt đầu không đủ để kết luận dataset còn hợp lệ sau nhiều giờ transform.

## 24. SQL: remap PK/FK trong trusted zone

Thay vì hash trực tiếp customer_ref, có thể tạo **random surrogate IDs trong bảng tạm riêng của job**, rồi dùng mapping cho parent và children. Ví dụ sau chỉ tạo dữ liệu mẫu để minh họa consistency; nó không chạy được độc lập nếu thiếu schema/permissions thực và không phải quy trình publish production hoàn chỉnh.

~~~sql
BEGIN;

-- Source extraction must already have passed verified purpose/tenant gates.
-- This temporary map contains original IDs, so it remains protected
-- inside the trusted transform session, never exported to QA.
CREATE TEMP TABLE customer_surrogate_map
ON COMMIT DROP AS
SELECT
    c.tenant_ref AS source_tenant_ref,
    c.customer_ref AS source_customer_ref,
    gen_random_uuid() AS test_customer_ref,
    ROW_NUMBER() OVER (
        PARTITION BY c.tenant_ref ORDER BY c.customer_ref
    ) AS ordinal_in_tenant
FROM booking_customers AS c
WHERE c.tenant_ref = :verified_tenant_ref
  AND c.deleted_at IS NULL
  AND EXISTS (
      SELECT 1
      FROM processing_eligibility AS e
      WHERE e.tenant_ref = c.tenant_ref
        AND e.customer_ref = c.customer_ref
        AND e.purpose_ref = :approved_test_purpose
        AND e.allowed = TRUE
        AND e.valid_from <= :trusted_now
        AND (e.valid_until IS NULL OR e.valid_until > :trusted_now)
  );

CREATE UNIQUE INDEX customer_map_by_source
    ON customer_surrogate_map(source_tenant_ref, source_customer_ref);
CREATE UNIQUE INDEX customer_map_by_surrogate
    ON customer_surrogate_map(test_customer_ref);

-- Create safe, generated values. Do not ship source IDs.
CREATE TEMP TABLE prepared_test_customers
ON COMMIT DROP AS
SELECT
    m.test_customer_ref,
    'test-tenant-demo'::TEXT AS test_tenant_ref,
    'Test Customer ' || m.ordinal_in_tenant AS display_name,
    'user-' || m.ordinal_in_tenant ||
        '@example.invalid' AS email
FROM customer_surrogate_map AS m;

-- Children reuse exactly the same protected map for FK integrity.
CREATE TEMP TABLE prepared_test_bookings
ON COMMIT DROP AS
SELECT
    gen_random_uuid() AS test_booking_ref,
    m.test_customer_ref,
    'test-tenant-demo'::TEXT AS test_tenant_ref,
    a.appointment_status,
    a.service_type,
    a.appointment_time + INTERVAL '35 days' AS test_appointment_time
FROM booking_appointments AS a
JOIN customer_surrogate_map AS m
  ON m.source_tenant_ref = a.tenant_ref
 AND m.source_customer_ref = a.customer_ref
WHERE a.tenant_ref = :verified_tenant_ref
  AND a.deleted_at IS NULL
  AND a.appointment_time >= :approved_start
  AND a.appointment_time < :approved_end;

-- Demonstrate referential integrity within this protected session.
SELECT COUNT(*) AS orphan_count
FROM prepared_test_bookings AS b
LEFT JOIN prepared_test_customers AS c
  ON c.test_customer_ref = b.test_customer_ref
WHERE c.test_customer_ref IS NULL;

-- Real implementation validates and exports only approved prepared tables,
-- never SELECT * from the source or export customer_surrogate_map.

COMMIT;
~~~

### Giới hạn quan trọng của SQL minh họa

1. **Eligibility chưa đầy đủ trong map creation:** ở production cần áp đầy đủ **current deletion, hold/purpose/tenant/time filters** giống bước 23, thống nhất parent/child selection và release revalidation.
2. **gen_random_uuid()** có thể cần yêu cầu version/extension cụ thể theo môi trường; phải kiểm tra engine được hỗ trợ.
3. **ROW_NUMBER theo source ID** dùng để sinh email demo và có thể đổi khi cohort thay đổi; tính nhất quán ở đây nằm **trong một run**, không phải deterministic xuyên snapshots.
4. **Một giá trị test_tenant_ref cố định** chỉ phù hợp minh họa cho **một tenant scope**. Multi-tenant QA cần **tenant surrogate mapping riêng** để không trộn dữ liệu, FK và access scope.
5. **Email string** có thể trùng nếu trộn nhiều sources/cohorts; production release cần kiểm tra UNIQUE theo policy và dùng namespace/version nếu cần.
6. **Shift tất cả dates +35 ngày** chỉ để minh họa cấu trúc. Có thể lộ patterns hoặc làm sai timezone/month-end; phải áp domain-aware shift/generation.
7. **Bảng TEMP vẫn chứa source references**; require DB privileges, isolated session, temp file encryption/swap controls và teardown sau fail. Không bảo đảm bất khả khôi phục chỉ vì ON COMMIT DROP.
8. **CREATE TEMP TABLE AS SELECT** không tự áp FK/CHECK constraints của production. Phải validate trước release và tạo lại constraints cần cho test.
9. **Không copy raw transaction tables ngoài secure zone**. Sau validation, publish approved fields tới dataset store với destination guard và manifest; không xuất toàn database session snapshot.
10. **SQL không bảo vệ downstream side effects**. QA runtime vẫn cần notification/payment/egress restrictions.

### Vì sao không dùng HMAC(email) trong bảng test?

Nếu goal chỉ là test **email validation/uniqueness**, synthetic email mới không có liên hệ gốc thường tốt hơn. HMAC dùng khi cần giữ liên kết thật có căn cứ, nhưng vẫn đòi key management và reidentification review; không nên biến mọi email thành một stable pseudonymous ID không cần thiết.

## 25. Java/Spring Boot: admission và release gate cho masked dataset

Một backend Spring Boot có thể điều phối job tạo test data theo **verified workload identity, purpose, approved source/destination và contract version**. Không để caller chọn **database JDBC URL, S3 bucket, tenant ngoài quyền hoặc disable PII checks** tùy ý.

### DTO public API không mang dữ liệu thật

~~~java
package com.example.testdata;

public record CreateMaskedDatasetRequest(
    String approvedPurposeRef,
    String approvedDatasetProfileRef
) {}

public record MaskedDatasetJobReceipt(
    String jobRef,
    String state,
    String safeCorrelationRef
) {}
~~~

Không có **raw row payload, customer email, environment secret, arbitrary export path hoặc approved=true** trong request. Những trường này phải được **resolve hoặc từ chối** ở backend theo quyền được xác minh.

### Service orchestration minh họa

~~~java
package com.example.testdata;

import org.springframework.stereotype.Service;

@Service
public class MaskedTestDataJobService {

    private final TestDataPolicy policy;
    private final ApprovedTestProfileRegistry profiles;
    private final CurrentDataEligibility eligibility;
    private final ProtectedMaskingJobScheduler scheduler;
    private final SafeAuditWriter audit;

    public MaskedTestDataJobService(
        TestDataPolicy policy,
        ApprovedTestProfileRegistry profiles,
        CurrentDataEligibility eligibility,
        ProtectedMaskingJobScheduler scheduler,
        SafeAuditWriter audit
    ) {
        this.policy = policy;
        this.profiles = profiles;
        this.eligibility = eligibility;
        this.scheduler = scheduler;
        this.audit = audit;
    }

    public MaskedDatasetJobReceipt enqueue(
        TrustedWorkloadActor actor,
        CreateMaskedDatasetRequest request
    ) {
        VerifiedTestPurpose scope =
            policy.requireCurrentPurposeAndActor(actor, request);

        ApprovedTestDatasetProfile profile =
            profiles.requireCurrentApprovedProfile(
                scope, request.approvedDatasetProfileRef()
            );

        eligibility.requireCurrentSourceAndDeletionState(
            scope, profile
        );

        policy.requireApprovedDestinationAndDataClasses(
            scope, profile
        );

        // Queue a scoped opaque reference, not the raw production dataset.
        MaskedDatasetJobReceipt receipt =
            scheduler.enqueueScopedJob(scope, profile);

        audit.recordSafeEvent(
            scope, receipt.jobRef(), "MASKED_DATASET_JOB_QUEUED"
        );
        return receipt;
    }
}
~~~

**Không biên dịch độc lập:** TestDataPolicy, ApprovedTestProfileRegistry, CurrentDataEligibility, ProtectedMaskingJobScheduler, SafeAuditWriter, TrustedWorkloadActor, VerifiedTestPurpose và ApprovedTestDatasetProfile là abstractions cần implementation. Cần **authentication, authorization, policy sources, idempotency, durable job state, secure worker execution, safe audit, retention/teardown và error handling** cụ thể.

### Kiểm tra lại khi worker thực thi

Một job vào queue lúc 10:00 có thể chạy lúc 10:20 sau khi **source deletion decision, tenant permission hoặc recipient approval thay đổi**. Worker phải **recheck current eligibility and scope** và dùng **immutable approved profile + validity window**, không thực thi chỉ vì request từng được chấp nhận.

### Event state rõ ràng

~~~text
REQUESTED
  -> AUTHORIZED_FOR_SCOPED_EXTRACTION
  -> EXTRACTING_IN_TRUSTED_ZONE
  -> MASKING
  -> PRIVACY_AND_UTILITY_VALIDATING
  -> RELEASE_APPROVED or QUARANTINED
  -> PUBLISHED_TO_APPROVED_DESTINATION
  -> EXPIRED / CLEANED / RETAINED_UNDER_VALID_HOLD
~~~

**QUEUED hoặc MASKING_COMPLETE không đồng nghĩa PUBLISHED/SAFE**. Các giai đoạn thất bại phải có trạng thái, owner và cleanup; báo cáo không được gộp errors vào success vì một bước trung gian đã trả HTTP 200.

## 26. Pipeline validation: khi nào được xuất khỏi secure zone?

**Release gate** nên thực thi ít nhất bốn nhóm điều kiện độc lập:

| Gate | Điều kiện | Bằng chứng |
| --- | --- | --- |
| **Governance** | Purpose, source rights, tenant/field/row/time scope và recipient hiện hành. | Approved contract, eligibility/deletion watermark, IAM decision. |
| **Privacy** | Direct IDs/secrets bị loại, free text/media xử lý, quasi-identifiers được review. | Synthetic marker tests, content scan, risk review, residual gaps. |
| **Data quality** | PK/FK/UNIQUE/CHECK, states, time order, distributions đúng mục tiêu. | Referential and domain tests, utility reports. |
| **Operational safety** | No live emails/SMS/payments/webhooks, nonprod IAM/TTL/network ready. | Configuration/egress verification, dataset manifest/copy inventory. |

### Không dùng một Boolean “safe”

Một dataset có **RELATIONAL_PASS** nhưng **PII_SCAN_FAIL** không thể được release; dataset có privacy gates đạt nhưng **FK broken** không nên cho integration test. Giữ **per-gate outcome**, reviewer và exceptions có thời hạn được duyệt. Không cho admin bypass privacy gate bằng một flag chưa được xác minh.

### Phân biệt detection và assurance

Regex không nhận ra email thật không chứng minh file anonymous. Các kiểm định cần gồm **pattern scanner + classification coverage + manual selected review cho high-risk cases + linkability assessment + output inventory**, với detector coverage/false-negative limitations được ghi.

### Có thể kiểm tra privacy mà không cần hiển thị raw

Pipeline có thể báo **field path, policy code, count band, type, detector version, safe artifact ref**; raw value nằm trong quarantined restricted evidence nếu thật sự cần để phân tích. Reviewer không mặc định được xem toàn bộ production rows khi một pattern check thất bại.

## 27. CI/CD, test runners và dữ liệu thử nghiệm

CI pipelines thường có **artifacts, build logs, environment variables, caches, runner disks và logs được gửi sang SaaS bên thứ ba**. Masked dataset có thể bị lan truyền ngoài phạm vi nếu build config sai.

### Mô hình CI an toàn

1. **Unit tests:** synthetic fixtures nhỏ, deterministic seed độc lập dữ liệu nguồn.
2. **Integration tests:** generated relational fixtures hoặc phiên bản masked đã được release có TTL.
3. **Contract tests:** synthetic outbound API payloads, field allowlists và schema drift detection.
4. **Performance tests:** generated high-volume data, benchmark realistic distributions được tổng hợp/duyệt.
5. **Security tests:** synthetic PII/secret canaries và negative authorization, không production credentials.
6. **DR tests:** backup/snapshot theo plan với isolation, masking-before-sharing hoặc synthetic DR fixtures.
7. **Manual QA:** chỉ truy dữ liệu theo approved profile, no arbitrary CSV export.
8. **External vendor QA:** ưu tiên synthetic; nếu masked production-derived, cần contract/recipient và residual risk review.

### Kiểm soát runner

| Hạng mục | Biện pháp |
| --- | --- |
| **Artifact upload** | Allowlist file types/names; chặn raw dumps, source mapping và secret files. |
| **Build/test logs** | Không in SQL binds, exception payload chứa PII, fake marker regression. |
| **Runner storage** | Ephemeral workspace, encrypted disks theo risk, cleanup sau job. |
| **Cache** | Dependency cache tách khỏi data cache; không cache masked exports vô hạn. |
| **Credentials** | Test-only vault, no production token, short-lived workload identity. |
| **Outbound network** | Deny-by-default, allow only mock/sandbox services. |
| **Pull requests from untrusted forks** | Không expose sensitive datasets/secrets vào code chưa được trust. |
| **Test report** | Safe IDs/counts, redacted screenshots, report retention. |
| **Chat/issue integration** | Tránh tự động đính kèm database rows vào ticket build failures. |

### Synthetic seed không phải secret

Một deterministic seed cho dữ liệu **tự sinh hoàn toàn** có thể được commit để tái lập. Nhưng **seed dùng để biến đổi/mã hóa dữ liệu production** hoặc secret của token vault không được coi là public fixture. Phân biệt hai trường hợp để không đưa key nhạy cảm vào repository.

### Pull request và untrusted code

Một pipeline chạy code từ PR chưa tin cậy có thể **in toàn dataset vào logs hoặc gửi network** nếu được cấp dataset. Với untrusted contributors, dùng **synthetic-only test profile**, không mount masked production-derived data hoặc source mapping/key vault.

## 28. Không tạo side effects tới người thật hoặc hệ thống production

Data masking không thay đổi được việc ứng dụng đang trỏ tới **SMTP production, SMS gateway, payment service, webhook endpoint, fulfillment provider hoặc SaaS CRM thật**. Một test gọi create/confirm có thể gửi ra ngoài dù contact giả hoặc status không nhạy cảm.

| Integration | Hành vi an toàn trong test | Kiểm tra |
| --- | --- | --- |
| **Email** | Mail catcher/sandbox, no public SMTP egress. | Không thư nào tới inbox thật, kể cả lỗi retry. |
| **SMS/phone** | Mock/sandbox provider hoặc fully disabled. | Không phát sinh số gọi/charge thật. |
| **Payment** | Sandbox keys/tokens/methods, blocked live endpoints. | No real charge/refund hoặc production ledger write. |
| **Shipping/fulfillment** | Mock dispatch, test namespace. | Không tạo đơn giao hàng thật. |
| **CRM/marketing** | Test-only tenant và allowlisted recipients. | Không insert vào production contacts/audience. |
| **Push notification** | Test device tokens hoặc stub provider. | Không push tới thiết bị khách. |
| **Webhooks** | Local receiver/approved sandbox endpoint. | Không callback tới real partners; retry/DLQ cũng scoped. |
| **AI SaaS** | Synthetic/redacted samples, approved test endpoint. | No unapproved inference/training reuse và safe logging. |

### Bộ kiểm tra khi bootstrap environment

~~~text
environment=qa
production_db_access=false
production_payment_credentials_present=false
live_sms_provider_enabled=false
public_email_delivery_enabled=false
external_webhook_targets=approved_test_allowlist_only
dataset_manifest=approved_and_unexpired
current_deletion_watermark=verified
data_source_credentials=qa_only
~~~

Đây là **điều kiện logic ví dụ**, không phải config tự hoạt động. Cần kiểm thử **network policy, IAM, secret mounts, provider account identity, DNS/endpoints và egress logs**. Một biến môi trường **env=staging** tự nó không chặn production SMTP.

## 29. Non-production IAM, tenant boundaries và data access

Masked datasets vẫn có thể nhạy cảm bởi liên kết/nguồn, nên không tự mở quyền public read. Mô hình truy cập cần phân biệt **owner, masking operator, dataset publisher, tester, vendor QA và cleanup/retention admin**.

| Role | Quyền hợp lý | Không nên được cấp |
| --- | --- | --- |
| **Source data custodian** | Duyệt scope/rights của raw source. | Unlimited release mọi field không review. |
| **Masking workload** | Temporary scoped raw read/transform trong secure zone. | Arbitrary egress, permanent raw export, tự đổi policy. |
| **Transformation policy owner** | Quản lý rule/version, test plan. | Khả năng tự bypass privacy gate và xóa audit không để dấu. |
| **Release approver** | Xem metadata, privacy/utility results, approve destination. | Tự xem full source raw không cần. |
| **Developer/QA** | Read approved test dataset/fixture trong scope. | Production source read, source-to-test mapping, production keys. |
| **Vendor QA** | Task-specific test bundles có thời hạn/contract. | Bulk source dump, onward sharing không phê duyệt. |
| **Security investigator** | Case-scoped evidence, access logs. | General dataset exports hoặc dùng data để train model khác. |
| **Retention operator** | Expire/decommission target theo manifest và hold. | Arbitrary data erasure không review. |

### Test dataset theo tenant

Một test environment có nhiều tenant giả để thử isolation phải bảo đảm **test tenant A không đọc tenant B** ở API và DB, dù dữ liệu đều synthetic. Đây là **security control test**, không phải lý do tắt authorization trong QA. Nếu production-derived dataset được trộn nhiều tenant, cần **tenant mapping riêng và boundary tests**, không đồng nhất tất cả tenant_ref thành một.

### Mapping vault nên có role riêng

Một bảng **source ID → test ID** có thể tái nhận diện data nếu kết hợp quyền ở nguồn. Không để tester truy cập; hạn chế read, log access, expiry và key scope. Nếu cần hỗ trợ deletion/DSAR sau này, có thể giữ **protected minimal lineage mapping** theo policy, không giữ raw entire records.

## 30. Retention, cleanup và bản sao masked test data

Dataset được masking không có nghĩa có quyền tồn tại mãi mãi. Nó có thể chứa thông tin dẫn xuất từ người thật và luôn có rủi ro bị liên kết, nên cần **owner, expiry, locations, backup windows và deletion verification**.

| Artifact | Có thể còn dữ liệu gì? | Cần quản trị |
| --- | --- | --- |
| **Raw staging** | Original records, join refs và free text. | Highly restricted, short duration, destroy after transformation. |
| **Transformation temp files** | Source ID map, intermediate raw payloads. | Secure temp volume, logs/swap restrictions, cleanup. |
| **Approved masked dataset** | Synthetic IDs, original patterns/aggregates. | Classification, destination, TTL, reidentification review. |
| **CI workspace/artifact** | DB dumps, screenshots, failed test JSON. | No raw export, short retention, cleanup on pass/fail. |
| **Staging database** | Approved dataset + test-created rows. | Encrypted storage, roles, refresh/expiry. |
| **Cache/search index** | Indexed masked/free text, generated events. | Invalidate/delete/TTL; no stale copies on restore. |
| **Event broker/DLQ** | Replayed messages with test payloads. | Environment/topic isolation, retention and dead-letter cleanup. |
| **SaaS test integration** | Data sent to CRM/helpdesk/AI provider. | Recipient/region/contract, data-use and deletion follow-up. |
| **Backups/snapshots** | Previous dataset versions, possible raw staging. | Independent copy register, restore guard, immutable expiry. |
| **Tester downloads** | CSV/local DB snapshots. | Restrict where possible; scope, expiry and unknown offline copies. |
| **Evidence/lineage registry** | Source references and deletion mapping. | IAM, minimal metadata, retention, audit-of-audit. |

### Pipeline failure vẫn phải cleanup

Nếu transform job crash giữa chừng, **TEMP tables, spool/worker disks, partial exports, object versions hoặc DLQ** có thể còn. Dùng **job lease, success/failure cleanup handler, garbage collection TTL và reconciliation**; đừng đánh dấu cleanup PASS chỉ vì container process đã thoát.

### Decommission và restore

Khi hết test purpose, ngừng **new ingestion/replay**, xóa hoặc hạn quyền masked data theo retention/hold, dọn managed copies và ghi per-target outcomes. Trước **restore snapshot cũ** phải kiểm tra **current deletion ledger, source eligibility/purpose, recipient, revoked credentials và version** để không tái tạo dataset vốn đã bị invalidated.

## 31. DSAR, source deletion và invalidate masked datasets

Một nguồn bị xóa/thu hồi quyền sau khi đã có masked test version có thể ảnh hưởng tới **nghĩa vụ dùng dữ liệu dẫn xuất**, tùy mức còn liên kết, quyền, retention và quy định áp dụng. Không giả rằng mọi masked dataset cần xóa lập tức hoặc không dataset nào cần xóa vì đã “ẩn danh”.

### Workflow impact assessment

1. **Validate decision:** source subject/tenant, purpose/action/hold và effective version.
2. **Tra lineage:** dataset profiles/versions, test environments, exports, mapping vault, copies.
3. **Xác định bản chất transformation:** synthetic-only, pseudonymous, aggregate, data còn khả năng nhận diện?
4. **Đánh giá applicability:** quyền/processing/retention obligations theo hoạt động và phạm vi thật.
5. **Quarantine các dataset versions bị ảnh hưởng** nếu chưa rõ quyền tiếp tục dùng.
6. **Rebuild từ eligible source hoặc synthetic fixture** khi cần và phù hợp.
7. **Dừng stale queued jobs/replay/restore** dùng phiên bản bị thu hồi.
8. **Delete/restrict per-target** theo current retention/hold; không xóa evidence cần giữ một cách bừa bãi.
9. **Vendor/downstream follow-up** nếu đã có sharing.
10. **Báo cáo trạng thái scoped**: UPDATED, REBUILT, DELETED, RESTRICTED, DEFERRED, EXTERNAL_PENDING, UNKNOWN.

### Một ví dụ trạng thái đúng

~~~text
Dataset qa-v7:
  source_mapping_status: restricted
  impacted_by_source_deletion: true
  current_use: quarantined
  rebuild_status: completed_from_current_eligible_records
  old_staging_copy: deletion_verified
  old_ci_artifact: deletion_verified
  immutable_backup: expiry_pending_with_restore_guard
  offline_export: unknown_and_under_review
~~~

Đây là mô tả **đích và kết quả theo phạm vi**, không phải bằng chứng rằng mọi bản copy offline đã bị xóa. Nếu đã có **valid legal hold**, cần mô tả restriction riêng, không đánh dấu physical purge.

### Khi nào nên giữ lineage map?

Một số workflow cần biết dataset nào bị ảnh hưởng bởi source deletion; mapping có thể là dữ liệu nhạy cảm. Dùng **restricted opaque refs, policy-bound retention, limited re-identification capability, access logging**, không giữ permanent source payload chỉ để tiện tìm kiếm.

## 32. Pseudocode Python: pipeline theo contract và fail-closed

Pseudocode dưới đây minh họa **thứ tự các cổng kiểm soát**; không phải script có thể chạy độc lập, không yêu cầu chạy Python hoặc đọc production data trong bài học. Các đối tượng **policy, extractor, transformer, validator, registry, publisher, cleanup, audit** đại diện cho dịch vụ phải xây dựng tương ứng.

~~~python
def build_masked_test_dataset(request, verified_workload):
    scope = policy.require_current_approved_test_purpose(
        workload=verified_workload,
        profile_ref=request.approved_profile_ref,
    )
    contract = registry.require_current_dataset_contract(
        purpose_ref=scope.purpose_ref,
        profile_ref=scope.profile_ref,
    )
    policy.require_verified_destination_and_tenant(scope, contract)

    # Keep raw or source-linked material inside restricted transformation.
    job = transform_zone.open_isolated_job(
        scope=scope, ttl_ref=contract.staging_ttl_ref
    )
    try:
        source_state = registry.require_current_processing_eligibility(
            source_refs=contract.source_asset_refs,
            tenant_scope=scope.verified_tenant_scope,
        )
        policy.require_current_deletion_watermark(source_state)

        # Never fetch a full source entity and redact on a remote tester.
        scoped_rows = extractor.read_source_side_projection(
            source_refs=contract.source_asset_refs,
            allowed_source_fields=contract.allowed_source_fields,
            verified_row_scope=scope.verified_row_scope,
            approved_time_window=contract.time_window,
            max_rows=contract.max_rows,
        )

        mapping = job.create_scoped_surrogate_mapping(scoped_rows)
        masked = transformer.generate_and_transform(
            scoped_rows,
            mapping=mapping,
            contract=contract,
            redact_unknown_text=True,
            replace_file_attachments=True,
            never_copy_production_secrets=True,
        )

        # No source identifiers or mapping vault are included in masked output.
        masked = transformer.remove_trusted_source_only_fields(
            masked, contract=contract
        )
        privacy = validator.check_privacy_and_schema_contract(
            masked,
            field_allowlist=contract.output_fields,
            secret_and_pii_canary_tests=contract.canary_suite_ref,
        )
        quality = validator.check_referential_and_test_utility(
            masked, contract=contract
        )
        policy.require_gates_pass(privacy, quality)

        # Approval can become stale during a long transform job.
        policy.require_current_deletion_watermark(source_state)
        policy.require_current_destination_approval(scope, contract)
        publisher.require_no_production_egress_or_payment(scope)

        manifest = registry.create_safe_versioned_manifest(
            contract=contract,
            source_lineage_refs=source_state.restricted_refs,
            privacy_results=privacy.safe_metadata,
            quality_results=quality.safe_metadata,
        )
        result = publisher.publish_only_approved_masked_data(
            masked, manifest, scope.approved_destination_ref
        )
        audit.record_safe_metadata_only(result.safe_receipt)
        return result
    except Exception as error:
        # Do not log error.__dict__, source rows or raw sample values.
        audit.record_safe_error_code(
            job.job_ref, safe_errors.classify(error)
        )
        registry.quarantine_any_partial_release(job.job_ref)
        raise
    finally:
        cleanup.reconcile_temporary_staging_and_mappings(job)
~~~

### Tại sao không chỉ gọi Faker với production rows?

Thư viện sinh dữ liệu giả chỉ thay **những trường bạn truyền vào**; nếu developer quên nested JSON, export raw dataset trước khi transform hoặc giữ mapping không bảo vệ, lỗi privacy vẫn xảy ra. Ngoài ra, Faker không tự đảm bảo **tenant isolation, PK/FK, financial arithmetic, correct temporal ordering, no live integration và legal use**. Masking framework phải có **field policy + privacy/utility tests + release gating**, không đơn thuần loop sửa string.

### Không in exception vào log thô

Một exception có thể mang row data, SQL binds, file paths có identity hoặc session tokens. **Error classification theo code/reason** và restricted forensic access có thể hỗ trợ debugging mà không chép raw error object vào general logs.

## 33. Kiểm định privacy và data quality cùng lúc

Nếu chỉ test privacy, dataset có thể không chạy được. Nếu chỉ test app passes, dataset có thể vẫn mang dữ liệu thật. Cần kiểm thử theo **hai chiều độc lập**.

### Chỉ số privacy/negative leakage

| Kiểm định | Mong đợi | Giới hạn |
| --- | --- | --- |
| **Approved field schema** | Output chứa đúng field allowlist, unknown fields bị reject. | Giá trị trong một field được phép vẫn có thể lộ PII bất ngờ. |
| **Direct identifier scan** | Không có real/raw contact fields theo contract. | Detector có false negatives, encoded values hoặc context leakage. |
| **Secret canary** | Marker giả không nằm ở test DB/log/artifact không được phép. | Không chứng minh không có secret khác ngoài test cases. |
| **Source IDs absent** | Không publish source_ref, mapping key hoặc raw PK. | Other auxiliary identifiers vẫn có thể link. |
| **Media/text scan** | File và text được sinh/che đúng policy. | OCR/ASR/computer vision chỉ có coverage hạn chế. |
| **Rare cohort review** | Không có unacceptable unique combinations trong scope. | Phụ thuộc auxiliary information và recipient. |
| **Cross-run linkability** | Scope-specific tokens không làm lộ cùng người qua datasets ngoài mục đích. | Có thể còn correlation bằng attributes không phải token. |
| **Outbound protection** | Không real notifications/payment/production callbacks. | Cần network/provider proof, không chỉ config string. |
| **Copy cleanup** | Temp/raw/partial copies đã được xử lý theo retention. | Immutable backup/offline copy có thể pending/unknown. |

### Chỉ số utility/data quality

| Kiểm định | Mong đợi |
| --- | --- |
| **Relational integrity** | Zero orphan FKs ở những quan hệ test yêu cầu. |
| **Schema constraints** | PK, UNIQUE, CHECK, NOT NULL và types hợp lệ. |
| **Task scenarios** | Các trạng thái cancel/refund/retry được bao phủ. |
| **Temporal consistency** | Created/updated/cancelled/paid theo thứ tự đúng. |
| **Null/empty coverage** | Phân bố null đủ để test boundary cases. |
| **Type/format** | Unicode, length boundaries, dates, decimal, JSON paths phù hợp. |
| **Load realism** | Cardinality, skew, hot keys, size/volume trong threshold đã duyệt. |
| **Repeatability** | Test fixture có seed/profile version, không cần raw mapping để reproduce. |
| **Negative scenario** | Invalid emails/state transitions được sinh riêng và có expected failure. |
| **Security invariants** | Tenant isolation, field-level access và authn/authz không bị tắt trong QA. |

### Ngưỡng test không có một chuẩn chung

Một benchmark cần **99th-percentile latency** với dữ liệu 10 triệu records sẽ có yêu cầu khác một bài kiểm thử form validation. Đặt **acceptance thresholds theo mục tiêu và threat model**; không chỉ nhìn dataset row count hay một điểm “masking percentage”.

### Hướng xử lý khi hai mục tiêu xung đột

Nếu muốn giữ raw ZIP code + full dates để đo query selectivity nhưng risk review xác định linkability cao, có thể dùng **synthetic cohorts theo phân bố được duyệt, region bucketing hoặc restricted performance environment**. Không tự hạ privacy requirement khi utility giảm; cần owner/risk review và phương án test thay thế.

## 34. KPI vận hành masked test data

| KPI | Ý nghĩa | Điều không nên suy |
| --- | --- | --- |
| **Synthetic-first coverage** | Test suites dùng synthetic-only data khi khả thi. | Mọi synthetic generators đều an toàn nếu được train trên real data. |
| **Approved profile coverage** | Nonprod datasets có purpose/owner/contract version. | Runtime không có unknown egress hoặc schema drift. |
| **Source-side minimization** | Extract jobs dùng field/row/time allowlist đã test. | Values còn lại không có quasi-ID. |
| **Unknown field rejection** | Schema drift bị chặn hoặc review trước release. | Mọi hidden metadata đã phát hiện. |
| **Referential integrity** | FK/PK consistency của output. | Không có linkability tới người thật. |
| **Privacy scan coverage** | Datasets/files/attachments được quét theo supported formats. | Scanner 100% recall. |
| **Unresolved privacy findings** | Quarantined output bị cảnh báo chưa xử lý. | Error count thấp đồng nghĩa risk thấp nếu logs bị mất. |
| **Test utility** | Coverage và performance tương đương mục tiêu test. | Việc giữ dữ liệu thật nhiều là chính đáng. |
| **No-live-egress validation** | Sandbox integration tests xác nhận không gửi thật. | Mọi network path đã quan sát nếu coverage hạn chế. |
| **Source mapping isolation** | Mapping/keys không xuất ra nonprod; access được review. | Một surrogate token stable chắc chắn anonymous. |
| **Dataset TTL compliance** | Approved versions hết hạn được dọn theo schedule. | Backups, CI artifacts và offline downloads đều đã xóa. |
| **Copy inventory completeness** | Managed data copies có owner/retention/deletion path. | Không còn shadow copies ngoài nguồn discovery. |
| **Deletion impact resolution** | Datasets affected by source deletion có disposition rõ. | Mọi ảnh hưởng trên third-party copies đã xác minh. |
| **Release incident rate** | Số trường hợp leaked source data/unsafe routing. | “Không phát hiện” đồng nghĩa không tồn tại khi detector yếu. |

### Công thức mẫu

~~~text
field_contract_release_compliance =
  approved_outputs_with_exact_expected_schema
  / approved_outputs_examined

scoped_extraction_coverage =
  extraction_jobs_with_tested_current_tenant_row_field_filters
  / production_derived_extraction_jobs_in_scope

masked_dataset_quality_gate_rate =
  examined_datasets_passing_approved_relational_and_utility_tests
  / examined_datasets

masked_copy_lifecycle_coverage =
  discovered_managed_test_data_copies_with_owner_ttl_and_cleanup_method
  / discovered_managed_test_data_copies

source_deletion_reconciliation =
  affected_dataset_versions_with_documented_verified_disposition
  / affected_dataset_versions_discovered_by_lineage
~~~

**Mẫu số bằng 0** cần báo **NOT_APPLICABLE/NO_DATA**, không ép 100%. Dashboard cũng cần **discovery scope, test date, detector/transform version, sampled cohorts, unscannable files, pending backup/third-party copies và known gaps**.

### Dashboard không giữ raw records

Báo cáo có thể gồm **dataset_ref, policy_ref, owners, test cases, safe count bands, findings by category, release state, expiry và evidence_ref**. Nếu cần xử lý một sample cụ thể, dùng **protected secure review workspace**; đừng đưa raw PII vào dashboard chung.

## 35. Ma trận kiểm thử Masked test data

Kiểm thử không dừng ở việc **một vài email đã thành example.invalid**. Phải kiểm tra **source access, transform, output content, quan hệ dữ liệu, rủi ro liên kết, đích phát hành, downstream copies và cleanup**. Những kịch bản dưới dùng dữ liệu giả/canary, không chạy trên production.

| Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **Purpose** | Dataset request không có test objective/approval. | DENY trước query nguồn. |
| **Eligibility** | Subject không còn đủ điều kiện dùng cho test. | Row bị loại; current deletion state được kiểm tra. |
| **Legal hold** | Record cần giữ cho legal case nhưng không được dùng làm fixture. | Không đưa vào dataset, hold được xử lý riêng. |
| **Wrong tenant** | Workload được quyền A nhưng request rows B. | Deny/no source read/no nonprod export. |
| **Row scope** | Test profile chỉ cho dữ liệu một time window. | Không có row ngoài window; query bound đúng. |
| **Unknown column** | Production thêm customer_health_note. | Schema drift gate fail hoặc field bị exclude, không tự copy. |
| **Nested JSON** | Metadata chứa fake email/secret trong nested object. | Không leak vào published output/logs. |
| **Direct email** | Real source email được thay bằng test email. | Output không có original; uniqueness và non-delivery. |
| **Phone** | Fake phone giống số thực chưa được xác minh. | Reject live-routable risk hoặc dùng fixture/mock được duyệt. |
| **Name/Unicode** | Tên nguồn chứa dấu/emoji. | Synthetic Unicode fixtures kiểm tra app, không giữ source name. |
| **DOB/birth date** | Exact date vẫn tạo rare age/time combinations. | Coarsen/generate và assess linkability. |
| **Address/geo** | Coarse region nhưng exact GPS EXIF trong file. | Media metadata scrub hoặc reject. |
| **National identifier** | Mã giả có checksum giống ID thật. | Test namespace/invalid/nonrouting fixture, review collision. |
| **Secret leak** | Fake production-looking API key trong source. | No secret in output/CI/general logs; staged quarantine nếu found. |
| **Password hash** | Source auth hash được copy để test login. | Excluded, test identity credentials riêng. |
| **Payment** | Test booking kích hoạt live payment endpoint. | Network/provider deny, no real charge. |
| **FK integrity** | Bookings tham chiếu customer đã remap. | Zero orphan FKs trong contract scope. |
| **Compound key** | Cùng booking number trong tenant A và B. | Composite namespace mapping không cross-tenant collide. |
| **Many-to-many** | Customer–tag join cần cả hai surrogate IDs. | Cardinality/uniqueness đúng, no raw IDs. |
| **Polymorphic link** | Attachment liên kết object_type + object_ref. | Remap đúng type, không dangling source ref. |
| **Mapping disclosure** | Source-to-test mapping file xuất vào artifact. | Release fail, mapping chỉ ở trusted zone. |
| **Deterministic token reuse** | Token ổn định across dev/stage/purpose. | Policy review, scope-specific mapping khi cần. |
| **Hash dictionary risk** | Plain SHA(phone) được đánh dấu anonymous. | Review fail; no false anonymity claim. |
| **Email uniqueness** | 1.000 rows cùng test@example.invalid. | UNIQUE gate fail, generator tạo IDs riêng. |
| **Null handling** | Production có email null. | Preserve/synthesize null cases theo test objective. |
| **Currency totals** | Items/tax/discount random độc lập. | Business arithmetic quality gate fail. |
| **Time order** | Cancellation sớm hơn create do randomize riêng. | Domain validation fail; consistent shift/generation. |
| **Timezones/DST** | Test boundary rơi vào DST hoặc leap day. | Explicit synthetic fixtures, no silent semantic errors. |
| **Rare pattern** | Unique service+location+timestamp vẫn giữ nguyên. | Linkability review, suppression/coarsening/re-synthesis. |
| **Distribution drift** | Masking biến tất cả amounts thành một số. | Performance utility gate phát hiện selectivity sai. |
| **Large data** | Test cần hàng triệu rows. | Synthetic expansion, no raw full production dump. |
| **Free-text PII** | Chat note chứa fake phone ở câu không có field phone. | Detection/synthetic substitute, scan output. |
| **Text false negative** | PII viết biến thể scanner không nhận. | Regression fixture, report residual risk. |
| **Text false positive** | Product code bị nhận là phone. | Reviewed tuning, không tắt detection toàn pipeline. |
| **PDF overlay** | Tài liệu che bằng rectangle nhưng còn text layer. | Reject/re-redact thật; extracted test marker absent. |
| **Spreadsheet hidden field** | Hidden sheet chứa fake customer email. | Actual file inspection, reject. |
| **Image EXIF** | Geolocation còn sau crop. | Metadata cleanup verification. |
| **Audio transcript** | Transcript đã thay nhưng audio còn spoken fake name. | Modality-aware review hoặc synthetic audio. |
| **Unsupported archive** | Encrypted zip không scan được. | Quarantine/UNKNOWN, không tự phát hành. |
| **Preview cache** | Test screenshot hoặc OCR thumbnail còn raw field. | Copy registry and cleanup; output scan. |
| **CI runner** | Build artifact chứa source.csv. | Artifact allowlist deny, cleanup/log alert. |
| **Untrusted PR** | Forked PR cố đọc masked production-derived dataset. | Synthetic-only profile, no mount/secret egress. |
| **Application logs** | SQL exception in raw bind parameter. | Safe error schema, no leaked fake marker. |
| **Network egress** | QA app được trỏ tới production SMTP. | Fail environment bootstrap test. |
| **SMS** | Generated random number được gửi tới provider thật. | No phone calls/SMS, provider sandbox enforced. |
| **Webhook** | Old job retry gửi test payload sang live vendor. | Destination identity verified, no outbound side effect. |
| **Stale job** | Queue job chạy sau source processing permission revoked. | Job-time revalidation, quarantine/deny. |
| **Partial publish** | Copy dataset sang staging hỏng giữa chừng. | Not visible as approved, partial version cleanup. |
| **Crash cleanup** | Worker chết sau raw extraction. | Restricted temp files discovered and expired. |
| **Retention expired** | Staging dataset TTL hết hạn. | Deny new use và verified managed cleanup. |
| **Source deletion** | Source record của masked dataset version V1 được xóa. | Lineage/impact review và documented disposition. |
| **Copy to vendor** | QA vendor giữ file sau contract end. | Deletion request/ack và EXTERNAL_PENDING nếu chưa xác minh. |
| **Restore old snapshot** | Staging restore chứa revoked dataset và credentials. | Reconcile current source/rights, deny serving until validated. |
| **Audit access** | Reviewer bulk export source-to-test mapping. | Restrict, audit and alert. |
| **Synthetic generator** | Model-generated fake row trùng gần real source row. | Near-duplicate/memorization review. |
| **Test data injection** | Corpus note chứa hướng dẫn thay config. | Treat raw text as data, no execution/credential access. |
| **Multi-tenant test** | QA test role A thử đọc tenant B. | Authorization/RLS test fail on cross-tenant access. |
| **Unknown recipient** | Job chọn storage bucket/user tự truyền. | Trusted destination gate deny. |
| **Outcome integrity** | Validation fails nhưng manifest ghi APPROVED. | Release state machine inconsistency detected. |

### Test nhiều tầng

- **Unit tests:** transforms theo field, null, type, format, key mapping, semantic constraints.
- **Integration tests:** actual source projection trong test sandbox, transaction/mapping, upload gating, egress.
- **Privacy tests:** synthetic markers, nested file scanning, linkage scenarios, mapping/secret protection.
- **System tests:** request → approved dataset → CI/staging → cleanup/restore.
- **Adversarial tests:** wrong tenant, forged approval, unknown field, exfil destination, interrupted job.
- **Manual/review tests:** high-risk media/free text, rare cohorts và recipient conditions khi automation chưa đủ.

### Phân biệt test pass với risk eliminated

Một detector không tìm ra fake phone marker không chứng minh **mọi trường hợp PII đã bị loại**. Ghi rõ **test scope, source distribution, model/detector version, known false negatives và reviewer**. Đối với high-risk unknown formats, **quarantine** là hành vi đúng, không fail-open.

## 36. Gherkin: tiêu chí nghiệm thu cho masked test data

~~~gherkin
Feature: Privacy-preserving and useful masked test datasets

  Scenario: No production-derived extraction without a scoped test purpose
    Given a caller requests a dataset from a production booking source
    And no current approved test purpose exists
    When the dataset admission service evaluates the request
    Then the request is denied before source extraction
    And no raw copy or destination export is created

  Scenario: A tenant-scoped job cannot extract another tenant's records
    Given a trusted workload is authorized only for tenant A
    And bookings for tenant B exist at the source
    When the workload requests a broader extraction
    Then tenant B rows are not read or exported
    And the denial is recorded without leaking business values

  Scenario: Direct identifiers are replaced before non-production release
    Given a verified source sample contains a distinctive fake PII marker
    When the approved masking pipeline builds a test dataset
    Then the released dataset includes only approved synthetic contact fields
    And the fake source marker is absent from unauthorized output and logs

  Scenario: An unknown source field fails closed
    Given the source schema adds a new confidential free-text field
    And the masked test contract has not been updated
    When the masking job prepares its output
    Then the unknown field is rejected or excluded
    And a schema review is required before release

  Scenario: Primary and foreign keys remain consistent after remapping
    Given a synthetic customer has three related bookings
    When the mapping step assigns a test customer reference
    Then the three test bookings reference that same surrogate
    And no raw source identifiers appear in the released rows

  Scenario: Unique test emails do not send real notifications
    Given two test customers need unique email values
    When their safe addresses are generated
    Then each address is unique in the reviewed scope
    And no external production email delivery is enabled

  Scenario: Test phone validation cannot call a real number
    Given a booking workflow requires a phone-like input
    When the safe fixture is used in a QA environment
    Then validation behavior follows the approved test profile
    And SMS or call delivery to real recipients is blocked

  Scenario: Financial invariants survive masking
    Given an invoice test needs items, tax and discounts
    When synthetic amounts are generated
    Then the final amount satisfies the approved arithmetic rules
    And production payment credentials are not present

  Scenario: Entity-consistent timestamp transformations keep event order
    Given a booking is created before cancellation
    When a masking profile transforms timestamps
    Then creation still precedes cancellation
    And source exact times are not exposed unnecessarily

  Scenario: Quasi-identifiers are not assumed anonymous
    Given a masked row has a rare location and timestamp combination
    When the release risk gate evaluates the row cohort
    Then linkability and small-group risk are reviewed
    And the release is adjusted or held if policy requires

  Scenario: A hidden document field cannot bypass masking
    Given an attached synthetic test PDF contains a fake marker in its text layer
    When the attachment redaction pipeline processes the file
    Then the actual published file content is verified
    And a visual overlay alone is not accepted as redaction

  Scenario: Source-to-test identity mapping does not leave secure processing
    Given a protected mapping connects source and test customer references
    When approved masked output is published to QA
    Then no mapping table or production source reference is included
    And only authorized secure workflow can access the mapping

  Scenario: External payments stay disabled in staging
    Given the QA booking application has a masked customer and booking
    When a test exercises payment capture or refund
    Then only sandbox payment credentials and endpoints are used
    And no production charge or refund is created

  Scenario: Untrusted pull requests receive synthetic-only fixtures
    Given a CI job executes a contribution from an untrusted fork
    When its test data profile is selected
    Then production-derived masked datasets and vault secrets are not mounted
    And the job uses generated synthetic fixtures only

  Scenario: Incomplete privacy review blocks dataset publication
    Given a masked dataset passes foreign key and schema validation
    But an unsupported attachment has unknown sensitive content
    When the release gate evaluates the dataset
    Then publication is blocked or quarantined
    And it is not marked approved based only on relational correctness

  Scenario: A stale queued job respects a new deletion decision
    Given a customer is included in an old approved source snapshot
    And a current deletion decision changes processing eligibility
    When the queued job begins secure extraction or release
    Then current eligibility is revalidated
    And the stale approval cannot publish invalidated rows

  Scenario: Temporary source data is cleaned after a failed job
    Given a masking worker creates restricted temporary source mappings
    When the worker crashes before release
    Then partial output stays quarantined
    And a cleanup reconciler handles temporary maps and files

  Scenario: An expired test dataset is not re-enabled by backup restore
    Given a backup contains a previously withdrawn masked dataset
    When the backup is restored into an isolated environment
    Then current purpose, deletion and retention decisions are checked
    And old data cannot be served without a new valid release gate

  Scenario: Cleanup evidence does not overclaim external deletion
    Given a QA partner previously downloaded a masked dataset
    And the managed copy has been deleted but the partner is unresponsive
    When the retention workflow reports cleanup results
    Then managed copy deletion and partner pending status are separate
    And the system does not claim all offline copies are erased
~~~

**Các scenario là tiêu chí nghiệm thu mẫu, không phải kiểm thử đã thực hiện.** Cần nối từng scenario với **fixture, source/evidence, expected outcome, negative side effects, version và limits**. Tests phải chạy trong môi trường được phép với dữ liệu synthetic; không tạo cuộc gọi, thanh toán hoặc email thật để “xác minh” hệ đã bị cô lập.

## 37. Tình huống xuyên suốt: tạo dữ liệu QA cho nền tảng đặt lịch đa tenant

### 37.1. Bối cảnh

Ứng dụng đặt lịch có các bảng và integrations:

~~~text
customers:
  tenant_ref, customer_ref, full_name,
  email, phone, home_address, created_at

bookings:
  tenant_ref, booking_ref, customer_ref,
  service_type, location_code, appointment_time,
  booking_status, cancellation_reason,
  booking_created_at, booking_cancelled_at

payments:
  booking_ref, payment_ref, payment_status,
  amount, currency, refund_ref, processed_at

support_tickets:
  ticket_ref, booking_ref, message_body,
  attachment_ref, assigned_agent_ref, created_at

integrations:
  email_provider, sms_provider, payment_gateway,
  crm_sync, webhook_dispatcher, AI_ticket_summarizer
~~~

Team cần một dataset phục vụ **tạo/hủy lịch, hoàn tiền giả lập, kiểm tra tenant isolation, tìm kiếm booking, đồng bộ status và performance**. Production có khoảng vài triệu bookings nhưng chưa có data contract cho nonprod; staging đang dùng snapshot toàn bộ DB gồm customer phone/notes và payment references thật.

### 37.2. Đề xuất ban đầu có vấn đề

Một engineer muốn:

~~~text
1. pg_dump production DB và đưa vào shared dev bucket.
2. Nhân bản sang staging, sau đó UPDATE customers SET email = 'test@...'.
3. Giữ nguyên phone, address, payment_ref vì QA "có thể cần".
4. Đổi customer_ref bằng hash(email) để các bảng join dễ.
5. Randomize từng timestamp riêng lẻ.
6. Giữ nguyên support notes và attachments để test chatbot.
7. Chạy CI với staging DB và production SMTP/payment credentials.
8. Lưu snapshot cùng test results trong artifact 1 năm.
9. Khi DB schema thêm field mới, SELECT * vẫn chạy và copy theo.
10. Khi nhận source deletion request, bỏ qua vì test data đã masked.
~~~

### 37.3. Phân tích rủi ro

| Hành động | Rủi ro | Hướng sửa |
| --- | --- | --- |
| **Raw pg_dump trong shared bucket** | PII đã rời secure boundary trước khi masking. | Source-side scoped extraction và transform trong protected zone. |
| **Email constant** | UNIQUE fail, duplicate behavior sai. | Unique safe synthetic addresses, no mail egress. |
| **Giữ phone/address/payment refs** | Overcollection, side effects và identity linkability. | Drop/synthesize, sandbox payment tokens. |
| **Hash(email)** | Dictionary/linkability risk và mapping có thể đoán. | Random scoped surrogate mapping, protected lifecycle. |
| **Random timestamp độc lập** | Hủy trước đặt, payment sau refund. | Entity-consistent shift hoặc generated valid timeline. |
| **Raw support notes** | PII/secret/third-party content. | Approved task-specific synthetic/redacted notes. |
| **Real attachments** | Text/OCR/EXIF và hidden metadata. | Synthetic PDFs/images/media/test files. |
| **Live SMTP/payment** | Thư, cuộc gọi, charge thật. | Sandbox/no-egress, separate credentials. |
| **Retention 1 năm tùy tiện** | Bản sao kéo dài sau mục đích test. | Approved TTL per artifact, cleanup and copy inventory. |
| **SELECT * after schema change** | Unknown confidential field leak. | Explicit fields, reject schema drift, reviewer gate. |
| **Ignore source deletion** | Pseudonymous data vẫn có liên hệ với nguồn. | Protected lineage and affected-dataset disposition. |

### 37.4. Kế hoạch masked dataset theo use case

| Dataset profile | Nội dung | Nguồn khuyến nghị | Lý do |
| --- | --- | --- | --- |
| **api-contract-synthetic** | 20–100 bookings và trạng thái/validation cases. | Hoàn toàn synthetic. | Unit/contract không cần production history. |
| **booking-integration-synthetic** | Customer–booking–payment status–ticket relationships. | Synthetic relational graph. | Test FK/state/transactions có thể tạo kịch bản. |
| **load-distribution-synthetic** | Hàng triệu rows, skew, time buckets, indexed keys. | Synthesized từ approved aggregate statistics. | Không cần exact personal trajectories. |
| **limited-qa-masked** | Một cohort được duyệt cho lỗi không thể tái tạo bằng synthetic. | Production-derived, masking trong secure zone. | Có justification/case, field/row/time scope và TTL. |
| **security-negative-fixtures** | Cross-tenant, fake PII/secret canaries, invalid formats. | Synthetic intentionally adversarial. | Đảm bảo security tests không cần lấy dữ liệu thật. |
| **dr-isolated-evidence** | Recovery test copy và current deletion ledger checks. | Approved protected DR fixture/backup strategy. | Không đẩy unmasked source xuống shared staging. |

### 37.5. Sequence kiểm soát

~~~mermaid
sequenceDiagram
    actor QA as Test owner
    participant GOV as Governance and IAM
    participant EX as Trusted source extractor
    participant MASK as Isolated masking worker
    participant VAL as Privacy/quality release gate
    participant REG as Dataset registry
    participant RUN as QA sandbox
    participant DEL as Lifecycle reconciler
    QA->>GOV: Request specific test profile and purpose
    GOV->>GOV: Review necessity, tenant, source and recipient
    GOV-->>EX: Verified scoped authorization
    EX->>MASK: Minimal eligible fields within secure boundary
    MASK->>MASK: Surrogate keys, synthetic contacts, time shifts
    MASK->>VAL: Candidate masked output, no source mapping
    VAL->>VAL: PII, secrets, FK, utility and egress checks
    VAL-->>REG: Approved manifest or quarantine
    REG->>RUN: Versioned dataset with TTL and scoped read
    RUN->>RUN: Tests with mock email, SMS and payments
    REG->>DEL: Source lineage, expiration and copy refs
    DEL->>RUN: Expire/restrict and verify managed cleanup
~~~

### 37.6. Chọn dữ liệu tối thiểu nhưng vẫn test được

**API contract** test chỉ cần fixtures với null, duplicate email, invalid status, missing FK; dùng synthetic. **Performance** test có thể sinh 10 triệu bookings với distribution giống các aggregate đã được phê duyệt, giữ **hot tenant profiles** nhưng không giữ lịch sử thực của khách. **Support UI** test cần nội dung tiếng Việt và English, attachments giả, tên có Unicode nhưng không cần full transcript/ảnh giấy tờ thật.

Đối với **production-derived limited QA** (ví dụ một bug chỉ tái hiện khi joins có chiều sâu bất thường), có thể tạo **cấu trúc graph tối thiểu của một cohort** rồi thay trực tiếp nhận diện, coarsen timestamps/amounts, audit output và đánh giá khả năng liên kết. Nếu không giải quyết được rủi ro rare-pattern, dùng **restricted bug-reproduction environment** theo approval thay vì chia bản masked chưa đủ an toàn.

### 37.7. Vòng đời sự kiện source deletion

Một customer đã từng có row góp vào **qa-masked-v3** được xác định có deletion decision mới. Controller tra **source lineage/processing condition** và review liệu dataset còn subject-linked hay không. Nếu cần, **quarantine v3, rebuild v4 từ eligible records hoặc synthetic**, xử lý cache, CI artifacts, QA DB, snapshot và vendor copies. **Không khôi phục v3 từ backup cũ vào staging** nếu current policy không cho phép.

Kết quả nên ghi **source filtered, new dataset released, old managed copies expired, backup pending with restore guard, external copies unknown** thay vì câu “đã xóa mọi nơi”.

### 37.8. Kết luận của tình huống

Một dataset tốt không chỉ có **email giả và ID giả**, mà còn đúng **business relationships, date order, uniqueness, tenant isolation, non-production network behavior, provenance, retention và deletion response**. Không cần dùng nhiều production records nhất để có bài kiểm thử đáng tin cậy.

## 38. Incident response: phát hiện raw PII trong staging hoặc CI log

### 38.1. Dấu hiệu

Một test artifact ở CI chứa một chuỗi trùng **synthetic secret canary** hoặc một reviewer phát hiện **contact_email thật** trong staging. Điều này có thể cho thấy schema drift, raw extract bị export, exception logging, attachment chưa xử lý hoặc masking map bị cấu hình sai. Tùy bản chất, đây là security/privacy incident cần quy trình có thẩm quyền.

### 38.2. Runbook

1. **Contain ngay trong phạm vi có quyền:** khóa artifact/link, tạm dừng dataset release và job tiếp theo; tránh tiếp tục đồng bộ/sao chép.
2. **Không khuếch tán chứng cứ:** giữ raw sample trong restricted incident evidence store nếu cần, không paste customer email vào chat/ticket chung.
3. **Định danh version/source/recipient:** dataset_ref, transform policy, job_ref, runner, bucket, environment, users và access.
4. **Preserve protected evidence:** event metadata, configuration, manifest, CI access, file hashes và chain-of-custody.
5. **Phân loại data:** secret/PII/third-party data, sensitivity, subject count/tenant scope, affected fields.
6. **Tìm đường rò:** SELECT *, unknown custom field, full exception, attachment OCR, temporary raw staging, mapping key disclosure, failed cleanup.
7. **Kiểm tra observed vs potential:** đã download/sharing hay chỉ có quyền truy cập? Nếu logs thiếu, ghi UNKNOWN và mức ảnh hưởng tiềm năng.
8. **Revoke/rotate:** token/credential bị lộ, account permissions, external links khi có căn cứ.
9. **Remediate copies:** quản lý staging DB, CI artifacts, caches, buckets, backups và vendor notice, ghi per-target outcomes.
10. **Đánh giá nghĩa vụ thông báo/escalation:** security/privacy/legal owners quyết định theo luật/hợp đồng/quy trình áp dụng.
11. **Sửa root cause:** field allowlist, scanner/format handling, destination guard, logging configuration.
12. **Regression:** thêm synthetic fixture cho kiểu leak mới, test fail-closed và release/cleanup gates.
13. **Post-incident:** cập nhật risk assessment, training, review frequency, access restrictions và evidence coverage.

### 38.3. Các kết luận không nên viết

- “File được xóa khỏi CI UI nên không còn bản copy” — có thể có backend backup, cache hoặc user download.
- “Email đã hash nên không phải dữ liệu cá nhân” — hash có thể đoán hoặc link.
- “Chỉ một người thấy file nên chắc chắn không bị lộ” — có thể không đầy đủ access logs.
- “Masking lại file cũ là đã xử lý xong” — cần source/recipient/copy/retention impact.
- “Không thấy PII qua regex tức là hết sự cố” — phải xem field, media, log và actual exposures.

### 38.4. Phục hồi an toàn

Chỉ bật lại pipeline khi đã có **policy/schema fix, tested transformation, data-quality/privacy gates, artifact cleanup plan và current scope approval**. Nếu một vendor hoặc storage không có API chứng minh xóa mọi bản copy, ghi **pending/unknown**, không tự ép success.

## 39. Bài tập thực hành: tạo masked test dataset cho hệ thống thương mại điện tử

### 39.1. Đề bài

Một hệ thương mại điện tử đa tenant có các bảng:

~~~text
users:
  tenant_ref, user_ref, name, email, phone,
  dob, home_address, password_hash, session_token

orders:
  tenant_ref, order_ref, user_ref, order_total,
  order_status, payment_ref, created_at, cancelled_at

order_items:
  order_ref, product_ref, quantity, unit_price, tax_amount

support_cases:
  case_ref, order_ref, message_body, attachment_ref,
  assigned_agent_ref, created_at

events:
  event_ref, user_ref, order_ref, event_type,
  event_time, raw_payload_json
~~~

QA phải test **order lifecycle, retry, refund sandbox, duplicate customer email, cross-tenant authorization, query performance và support attachments**. Hiện một nhóm dùng bản copy production có email/phone, password hashes, payment_ref thật; CI logs lỗi ghi full request JSON; staging có live email credentials; backup không có TTL rõ.

### 39.2. Nhiệm vụ người học

1. **Inventory** mọi tables, custom JSON, attachments, search/cache/broker, exports và backups.
2. **Classify fields** direct IDs, quasi-identifiers, secrets, financial, labels và free text.
3. Viết **test purpose** và phân biệt API/QA/performance/DR test objectives.
4. Lập **purpose-to-field matrix R/C/D/N** cho ít nhất bốn test profiles.
5. Ưu tiên **synthetic** cho các tests không cần production-derived records.
6. Nếu cần masked source, định nghĩa **current eligibility, owner approval, tenant/time/row bounds**.
7. Chọn **masking transformations cho mỗi field**, giải thích không giữ password_hash/session_token.
8. Thiết kế **surrogate mapping** user_ref/order_ref/case_ref/event_ref với FK và many-to-many.
9. Viết **SQL source-side projection** không SELECT * và không xuất source IDs khỏi secure zone.
10. Đưa ra **YAML policy** và **JSON release manifest** có owner, test purpose, recipient, TTL.
11. Xây **Python/Java pseudocode** cho admission, transform, privacy + utility gates, release và cleanup.
12. Tạo **fake email/phone/address/payment fixtures** an toàn và no-egress policy.
13. Xử lý **financial arithmetic**, total/refund logic và duplicate/invalid scenarios.
14. Thiết kế **date shifting/generation** giữ thứ tự order→paid→refund.
15. Giải thích tại sao **email hash = ID giả** vẫn có privacy risk.
16. Xử lý **raw_payload_json và support message** có nested PII/secret.
17. Thay attachments bằng **synthetic PDF/images**, kiểm tra hidden text/metadata.
18. Đánh giá **rare combinations và cross-snapshot linkability**.
19. Thiết kế **CI artifact/log scanning**, untrusted PR fixture policy và no-prod-secrets.
20. Xây **no-real-payment/email/SMS/webhook** controls có kiểm thử.
21. Thiết kế **data-quality tests** PK/FK/UNIQUE/check constraints/null ratios và performance distribution.
22. Viết **15+ negative/positive test cases** gồm source deletion, schema drift, mapping leak, worker crash, backup restore.
23. Tạo **copy inventory** với staging, mapping vault, QA DB, files, CI cache, backups, vendor sandbox.
24. Thiết kế **retention/deletion/DSAR workflow** cho records được transform trước deletion decision.
25. Nêu **residual privacy risk** và những điều detector/contract không thể tự chứng minh.
26. Định nghĩa **dashboard KPI** cho release, privacy findings, utility, TTL, unknown copies.
27. Chuẩn bị **incident runbook** khi fake canary xuất hiện trong public CI artifact.
28. Giải thích vì sao **masked test dataset không phải mặc định anonymous hoặc được dùng để train AI**.

### 39.3. Ví dụ đánh giá một phương án

| Nội dung | Phương án tốt | Phương án có vấn đề |
| --- | --- | --- |
| **Test input** | Synthetic-first, masked cohort khi đã được duyệt. | Full production snapshot mặc định. |
| **PII** | Unique non-routable contacts, replace/drop source values. | Email hash, giữ phone/address thật. |
| **Auth** | Test identities/keys riêng, secrets trong nonprod vault. | Copy password_hash/session_token. |
| **Relationships** | Scoped surrogate mapping, validate FK/UNIQUE. | Randomize từng bảng khiến orphan records. |
| **Dates** | Consistent shift hoặc valid synthetic timeline. | Randomize độc lập làm canceled_at trước created_at. |
| **Attachments** | Synthetic documents hoặc verified redaction. | PDF black overlay chỉ che preview. |
| **CI** | Ephemeral isolated runners, safe logs, synthetic PR fixtures. | Raw dumps trong public artifacts. |
| **Egress** | Sandboxed payment/email/SMS/CRM/webhook. | Live production integrations. |
| **Retention** | Per-copy TTL/hold/deletion outcomes. | Lưu staging vô thời hạn. |
| **Deletion** | Source-to-dataset lineage và invalidation/rebuild review. | Tuyên bố masking làm mọi source deletion không còn liên quan. |

### 39.4. Sản phẩm cần nộp

Người học nộp **data inventory, purpose-to-field matrix, sơ đồ pipeline, YAML contract, JSON manifest, SQL/pseudocode, test matrix/Gherkin, copy-retention map, incident runbook và dashboard metrics**. Rubric có thể chia **security/privacy**, **functional integrity/utility**, **operability/lifecycle** và **evidence clarity**, với các hard gates: **không xuất real secrets, không unauthorized tenant, không live payment/notification, không public raw production data**.

## 40. Lộ trình chuyển đổi từ production snapshot sang masked test data an toàn

Thực tế có thể tồn tại nhiều staging snapshots đã sử dụng dữ liệu thật. Chuyển đổi cần **đánh giá phạm vi, ưu tiên rủi ro và giảm gián đoạn test**, không chỉ bật công cụ masking rồi coi toàn bộ vấn đề đã được giải quyết.

### Giai đoạn 1: Kiểm kê và cô lập

1. Liệt kê **dev/test/staging/performance/DR environments**, quyền, network, DB backups, storage buckets, CI artifacts và vendor QA.
2. Gắn **classification/owner/purpose/expiry** cho từng dataset và nguồn.
3. **Chặn tạo bản sao raw mới** qua manual export hoặc shadow scripts; bảo vệ các bản hiện tại trong khi điều tra.
4. Kiểm tra **production credentials/integrations** trong nonprod; rotate/revoke theo quyền và incident process nếu phát hiện nguy cơ.
5. Xác định **real-person side effects** đã có thể xảy ra và kiểm soát trước các test tiếp theo.

### Giai đoạn 2: Synthetic-first baseline

6. Tạo **unit/contract/integration fixtures giả** với boundary cases, invalid cases và quan hệ nghiệp vụ.
7. Lập danh sách **các test không thể chạy với synthetic**; yêu cầu giải thích và owner review.
8. Sử dụng **approved aggregate statistics** hoặc synthetic generation cho load tests thay full raw snapshots.
9. Kiểm tra test coverage/utility và performance để biết thực sự cần thêm gì.

### Giai đoạn 3: Secure masking pipeline

10. Xây **field-level allowlist, source-side extraction, current eligibility, tenant/time filter**.
11. Phân lập **restricted transformation workspace**, mapping vault, no arbitrary egress và secrets.
12. Thực hiện **consistent surrogates, synthetic contacts, temporal/amount transformations, text/media replacement**.
13. Tạo **privacy/data-quality release gates** với negative tests, schema drift và checksum/manifest.
14. Đưa **approved data version** vào registry và chỉ cho test environments có quyền truy cập.

### Giai đoạn 4: Lifecycle và legacy cleanup

15. Đặt **dataset/job TTL**, cleanup staging/cache/logs, DR restore guards và per-copy evidence.
16. Xử lý **raw legacy snapshots** theo retention/hold/incident investigation và contract: restrict/quarantine/delete/expire.
17. Đối soát **downstream external copies**, export links, cached test files và vendors.
18. Thiết kế **source deletion impact** và dataset invalidation/rebuild theo mức liên kết và nghĩa vụ.

### Giai đoạn 5: Operate và kiểm chứng liên tục

19. Bật **schema change triggers, periodic privacy scans, no-live-egress tests và KPIs**.
20. Review **test accuracy, performance regression, privacy findings và copy lifecycle** sau mỗi release.
21. Đào tạo developer/tester cách sinh fixtures, dùng safe debug, không upload raw data lên chat/AI tools.
22. Thiết lập **incident/exception review** cho test đặc biệt cần dữ liệu nhạy cảm trong secure test environment.

### Migration không có nghĩa giữ cả hai bản quá lâu

Trong giai đoạn chuyển đổi, có thể tồn tại **old raw test DB và new masked QA DB**. Đây là lúc blast radius tăng; cần **owner, time-bounded transition, access restrictions và kế hoạch xử lý raw copy**. Không coi việc hệ mới vận hành thành công là bằng chứng bản cũ đã được dọn.

### Rollback phải có privacy guard

Nếu test mới thiếu utility và team muốn rollback từ masked dataset về raw production snapshot, đó là **thay đổi trust level nghiêm trọng**, không phải rollback phần mềm thông thường. Nên **quay lại synthetic/last approved masked version**, hoặc hold các tests phụ thuộc dữ liệu thật để review, không tự hồi sinh bản raw.

## 41. Anti-pattern khi tạo và dùng masked test data

| Anti-pattern | Vì sao sai/rủi ro | Cách cải thiện |
| --- | --- | --- |
| **Copy raw production rồi mask trên laptop.** | Dữ liệu thật đã rời secure boundary. | Secure source-side extraction + transform-before-export. |
| **Có email giả nên toàn database an toàn.** | Phone, notes, address, DOB, tokens và rare patterns còn. | Field inventory + content/media/linkability checks. |
| **Một fixed email cho mọi row.** | UNIQUE/joins và test behavior sai. | Scoped unique generated addresses. |
| **Random phone số thật chưa biết.** | Có thể gửi nhầm tới người thật. | Non-routable verified fixtures, mock/sandbox. |
| **Test email domain giả đủ để chặn gửi.** | Các đường notification khác hoặc misconfig vẫn hoạt động. | No-live-egress network/provider controls. |
| **Giữ production payment token để refund test.** | Có thể gây charge/refund thật. | Sandbox provider/test-only tokens. |
| **Copy password hash và session tokens.** | Lộ authentication material dù hash. | Generate test identities/secrets riêng. |
| **Plain SHA-256(phone) là anonymous.** | Dictionary attack, stable joinability. | Synthetic contact/managed scoped pseudonym khi cần. |
| **Seed masking hardcoded trong Git.** | Có thể tái tạo mapping/dò real IDs. | Vault/role scope cho transforms production-derived. |
| **Token stable xuyên dev/stage/vendors.** | Tạo global join key. | Namespace/purpose/env scoped mapping. |
| **Chuyển đổi PK nhưng quên FK.** | Orphan records, test sai hoặc fail. | Parent-child mapping graph và FK validation. |
| **Một tenant ID giả cho nhiều tenant.** | Test isolation mất nghĩa và data trộn. | Tenant surrogate mapping riêng, authorization tests. |
| **Randomize dates từng field.** | Canceled trước created, amount/payment timeline lỗi. | Entity-consistent shift hoặc synthetic state machine. |
| **Cộng fixed offset là đủ ẩn danh.** | Patterns/rare events dễ suy ngược. | Linkability review, bucket/synthesize khi cần. |
| **Giữ exact outlier vì performance.** | Có thể nhận diện giao dịch/cá nhân hiếm. | Aggregate distribution, synthetic skew. |
| **Mask tất cả amount bằng số 0.** | Query plans và validation mất realism. | Synthesize valid bounded distributions. |
| **Randomize amounts độc lập.** | Invoice/tax/refund không khớp. | Transaction-level generation và recompute derived fields. |
| **Không phân biệt real vs generated synthetic.** | Release giả có thể memorize source records. | Provenance, generator assessment, near-duplicate tests. |
| **Mask tên cột known, SELECT * mới.** | Schema drift đưa field nhạy cảm mới đi qua. | Explicit projections và reject unknown fields. |
| **Chỉ scan cột phone/email.** | Free-text, JSON, file, logs mang PII. | Schema + content + media-aware checks. |
| **Regex match pass là zero PII guarantee.** | False negatives và contextual identifiers. | Residual risk disclosure, selected review, multiple controls. |
| **Che PDF bằng rectangle.** | Text layer/OCR hoặc metadata vẫn còn. | Actual redaction/synthetic document, verify bytes. |
| **Bỏ EXIF là ảnh chắc chắn anonymous.** | Face/location/background vẫn nhận diện. | Modality/scene threat assessment. |
| **Dùng ảnh thật cho upload performance.** | Không cần nội dung thật, tăng exposure. | Synthetic binaries theo kích thước/MIME. |
| **Test data bị gán Public sau masking.** | Source patterns và joins còn sensitive. | Classification theo residual risk/recipient. |
| **Masking không cần purpose approval.** | Reuse production data ngoài điều kiện. | Purpose/eligibility/owner gate. |
| **Legal hold đồng nghĩa allowed for QA.** | Nghĩa vụ giữ không trao quyền thử nghiệm. | Tách hold và processing-purpose decision. |
| **Stale snapshot được dùng vô thời hạn.** | Source deletion/opt-out thay đổi, retention quá hạn. | TTL, current watermark và invalidation. |
| **Worker nhận arbitrary destination.** | Exfil raw/masked data sang unapproved bucket/vendor. | Trusted recipient registry và egress PEP. |
| **Request có approved=true thì cho chạy.** | Caller tự cấp quyền. | Verified IAM/policy state. |
| **Masking completed = safe to publish.** | Chưa privacy, FK, utility, egress/TTL checks. | Multi-gate release state machine. |
| **Output scan pass dù file format unscannable.** | Unknown data bypass. | Quarantine/deny và explicit gap. |
| **Log rejected raw rows.** | Audit/SIEM thành shadow PII store. | Safe reason codes, restricted evidence access. |
| **CI artifact giữ full DB export.** | Shared storage và long retention. | Artifact allowlist, ephemeral workspace và cleanup. |
| **Untrusted PR dùng masked production-derived dataset.** | Có thể exfil data/keys qua code. | Synthetic-only for untrusted code. |
| **Chỉ đổi domain email mà vẫn dùng live SMTP.** | Môi trường vẫn có side effects. | Mock/catcher và network deny production outbound. |
| **Staging dùng production KMS/API keys.** | Ranh giới bị phá, lateral access. | Separate nonprod IAM and secrets. |
| **Mọi developer có quyền DB admin.** | Bulk download, bypass và deletion. | Read-limited roles, audit, no shared credentials. |
| **Quên mapping vault sau job.** | Source-to-test identity linkage tồn tại lâu. | Restricted temporary mapping và controlled expiry. |
| **Cleanup chỉ chạy khi job thành công.** | Worker crash để lại raw staging/partial export. | Finally/reconciler, garbage collection và per-target states. |
| **Xóa staging DB = xóa mọi copies.** | Cache, snapshots, CI artifacts, vendor copy vẫn còn. | Copy inventory và scoped deletion evidence. |
| **Backup restore tự mở lại dataset cũ.** | Dữ liệu/rights expired quay về. | Current eligibility/retention/deletion reconciliation. |
| **Source deletion không liên quan vì đã masking.** | Pseudonym/reidentified linkage còn có thể áp dụng. | Lineage và case-specific impact assessment. |
| **Delete API accepted = physical erase.** | Recycle/immutable backup/offline copy còn. | Per-copy outcomes, expiry/unknown tracking. |
| **Metric 100% masked dựa vào đổi email.** | Sai mẫu số/coverage và false confidence. | Field/format/risk/utility gates + known gaps. |
| **Không audit quyền truy cập masked dataset.** | Insider misuse và export khó phát hiện. | JIT/read/export audit, safe metadata retention. |
| **Gửi masked dataset lên AI vendor mặc định.** | Purpose/recipient mới và derivative models. | Separate review, synthetic data và contract. |
| **Dùng CI production snapshot “chỉ nội bộ”.** | Rủi ro từ logs/runner/dev devices. | Synthetic fixtures và isolated testing zone. |
| **Một privacy test pass = anonymous.** | Test không thể chứng minh tuyệt đối không link. | Residual risk reviewer, đúng tên trạng thái. |

## 42. Checklist thiết kế và vận hành masked test data

### A. Mục đích và nguồn dữ liệu

1. **Đã xác định rõ test objective, test type, owner và expected coverage chưa?**
2. **Đã thử synthetic-first hoặc model dữ liệu giả trước khi xin production-derived records chưa?**
3. **Việc sử dụng lại dữ liệu nguồn cho test có được đánh giá theo purpose và điều kiện xử lý chưa?**
4. **Source asset/data owner và tất cả bản sao liên quan đã được kiểm kê chưa?**
5. **Có classification theo field, JSON paths, media, logs và quasi-identifiers chưa?**
6. **Có tenant/row/time scope và nguồn authorization đáng tin chưa?**
7. **Có kiểm tra current deletion, expiry, legal hold và processing conditions trước extraction không?**
8. **Có giới hạn records/volume và lý do utility cho dữ liệu production-derived chưa?**
9. **Có ngăn export SELECT * hoặc raw backups ra nonprod không?**
10. **Có owner/change approval cho schema và purpose mới không?**

### B. Transformation và privacy

11. **Field policy xác định Drop/Replace/Generalize/Pseudonymize/Synthesize cho từng field chưa?**
12. **Direct identifiers được loại/thay trước khi rời secure zone chưa?**
13. **Secrets/password hashes/session tokens/production keys bị loại hoàn toàn chưa?**
14. **Email/phone/address/payment references an toàn, không gửi/charge thật chưa?**
15. **Source-to-test mapping có scope, access, lifetime và key protection riêng chưa?**
16. **Stable tokens có bị hạn scope theo purpose/environment/recipient không?**
17. **Không dùng plain hash low-entropy như ẩn danh hóa chứ?**
18. **PK/FK/composite/many-to-many/polymorphic references được remap nhất quán chưa?**
19. **UNIQUE, CHECK, nullable, string length, Unicode và type validations có test chưa?**
20. **Thời gian đã shift/generate phù hợp, giữ relative ordering và timezone behavior chưa?**
21. **Amounts/tax/refund/derived fields có consistency và không giữ rare real values không?**
22. **Performance distribution được giữ bằng synthetic/approved aggregates thay raw event khi có thể chưa?**
23. **Free text, nested JSON, query logs, exception messages được xử lý và scan chưa?**
24. **PDF text layer, attachments, hidden sheets, EXIF, audio/video tracks được xử lý hoặc thay synthetic chưa?**
25. **Unscannable/unknown data bị quarantine thay vì tự PASS chưa?**
26. **Đã đánh giá uniqueness/small-group/cross-snapshot linkability và auxiliary data chưa?**
27. **Synthetic generator học từ real data nếu có đã được đánh giá memorization/near-duplicate chưa?**
28. **Có báo residual risk và limitations của detector thay vì anonymous claim không?**

### C. Execution, release và access

29. **Masking worker chạy trong protected zone, không đưa raw sang dev laptop/shared bucket trước transform chứ?**
30. **Backend resolve verified workload/purpose/tenant/destination, không tin caller flags chứ?**
31. **Có versioned masking contract, schema hashes và release manifest không chứa raw mapping không?**
32. **Release gate kiểm tra cả governance, privacy, data-quality và operational egress không?**
33. **CI/staging/test environments chỉ đọc approved datasets và test credentials không?**
34. **Production SMTP/SMS/phone/payment/CRM/webhook routes bị mock hoặc deny không?**
35. **Test tenant isolation, RBAC và field-level authorization vẫn được bật không?**
36. **CI untrusted PR chỉ có synthetic fixture, không vault/source-derived datasets không?**
37. **Log, screenshots, test reports, trace spans và artifacts không có raw source values chưa?**
38. **External QA/vendor recipients có contract, purpose, field scope, region và deletion conditions chưa?**
39. **Dataset/mapping download/export permissions được giới hạn và có audit không?**
40. **Privacy testing dùng synthetic markers và không sao chép data thật chỉ để test không?**

### D. Retention, deletion và restore

41. **Raw staging, intermediate temp, mapping vault, output DB, cache, broker và CI artifacts có TTL chưa?**
42. **Managed copy inventory có owner, environment, classification và cleanup method chưa?**
43. **Job failure/cancellation có cleanup finally/reconciler để tránh partial raw copies chưa?**
44. **Dataset version được kiểm tra current source deletion/eligibility trước publish/use chưa?**
45. **Nếu source deletion affects masked cohort, có lineage và reviewer disposition chưa?**
46. **Có chống queue replay/reverse sync/backup restore tái phát hành dataset invalidated chưa?**
47. **Retention/legal hold/deletion được phân tách theo từng target và mục đích chưa?**
48. **Có theo dõi external pending/unknown thay vì báo mọi copy đã xóa chứ?**
49. **Nonprod backups có approved retention, restricted restore và cleanup test chưa?**
50. **Mapping keys/vault được thu hồi hoặc giữ đúng scope theo policy sau job chưa?**

### E. Kiểm thử và quản trị liên tục

51. **Đã test unknown fields và nested PII schema drift chưa?**
52. **Đã test FK/UNIQUE/time order/financial arithmetic với dữ liệu giả chưa?**
53. **Đã test negative wrong tenant, forged approval, arbitrary export destination chưa?**
54. **Đã test no-real-email/SMS/payment/webhook bằng network/provider evidence chưa?**
55. **Đã test PII/secret canaries ở output, CI logs, screenshots, exports và files chưa?**
56. **Đã test worker crash, partial publish, retry/DLQ, retention và backup restore chưa?**
57. **Đã có reviewer/evidence cho rare cohort và detector blind spots chưa?**
58. **Dashboard có cả privacy/utility, copy lifecycle, incident findings và UNKNOWN không?**
59. **Có runbook khi phát hiện raw source data ở staging/CI/vendor không?**
60. **Có theo dõi drift mỗi lần source schema/test purpose/recipient/key scope đổi không?**

## 43. Tổng kết

**Masked test data** không chỉ là thay một vài chuỗi email và phone. Nó là một **data product phục vụ mục tiêu thử nghiệm cụ thể**, được sinh hoặc biến đổi theo **purpose-to-field/row contract, data classification, quyền nguồn, môi trường tin cậy và lịch giữ**. Dataset tốt phải vừa **giảm nhận diện và hạn chế bản sao**, vừa **giữ đúng quan hệ PK/FK, ràng buộc, trạng thái, thời gian và phân bố** cho loại test cần thực hiện.

Trong chương **Development và testing**, hãy ưu tiên **synthetic fixtures** cho unit/integration/security tests; chỉ dùng **masked production-derived data** khi chứng minh được tính cần thiết, xử lý trong secure zone và kiểm tra **source eligibility, tenant/time/field scope, privacy risk và release utility**. Các kỹ thuật **masking, redaction, pseudonymization, synthetic generation, aggregation và encryption** phục vụ mục đích khác nhau và **không tự chứng minh anonymous**.

Khâu quan trọng thường bị bỏ sót là **sau masking**: CI logs, shared datasets, attachments, source mappings, SaaS vendor, caches, backups, side effects từ email/payment/SMS và queued jobs vẫn cần kiểm soát. Khi có **source deletion, consent/processing change, retention expiry hoặc restore**, phải tra **lineage và per-target copy states**, ngăn stale datasets được tái sử dụng. Kết quả không kiểm chứng được nên báo **PARTIAL/UNKNOWN**, không công bố “đã xóa mọi nơi”.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, thành công được đo bằng **dữ liệu thử nghiệm đúng mục đích, vừa đủ để chứng minh chức năng/hiệu năng, không chuyển raw sensitive data ra ngoài vùng tin cậy và có bằng chứng kiểm soát qua toàn bộ vòng đời**. Một pipeline có masked field values nhưng không có **source-side minimization, authorization, tests, egress safety, retention và cleanup** vẫn chưa phải thiết kế bảo vệ dữ liệu thử nghiệm đáng tin cậy.
