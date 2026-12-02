# Local developer data

## 1. Local developer data là gì và vì sao cần kiểm soát?

**Local developer data** là toàn bộ dữ liệu mà một lập trình viên hoặc công cụ phát triển có thể **lưu, tải, sao chép, giải nén, truy vấn, tạo dẫn xuất hoặc vô tình ghi lại** trên máy tính cá nhân/thiết bị công ty và môi trường lập trình gắn với thiết bị đó. Phạm vi không chỉ gồm source code và bộ dữ liệu test. Nó còn gồm **database dumps, container volumes, file upload, object storage emulator, cache, search index, IDE metadata, clipboard, shell history, debug logs, crash dumps, screenshots, packet captures, tài liệu hỗ trợ, prompt AI, generated fixtures và local backups**.

Một cách làm rủi ro là tải toàn bộ database production xuống laptop vì lỗi chỉ xảy ra trên một đơn hàng. Cho dù lập trình viên có quyền vận hành hệ thống, không có nghĩa mọi thông tin khách hàng trong bản dump đều **cần thiết hoặc được phép đưa tới máy local**. Bản dump có thể đi vào Docker volume, console log, Git staging, IDE history, cloud synchronization hoặc một công cụ AI. Xóa file SQL gốc sau debug cũng không chứng minh những bản sao này đã biến mất.

Bài **“Local developer data”** thuộc chương **Development và testing** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu**, từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ đến **masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn vòng đời**. Ở môi trường developer, các nguyên tắc đó được áp dụng vào **công việc thường ngày**: tái hiện lỗi, chạy integration test, tạo fixture, debug, chuẩn bị demo và chia sẻ log.

**Nguyên tắc nền tảng:** **Không đưa dữ liệu production/raw personal data xuống local chỉ vì tiện debug.** Hãy xác định trước **mục đích, loại dữ liệu cần, phương án synthetic hoặc sanitized, phạm vi thiết bị/người dùng, đường truyền ra ngoài, thời hạn giữ và cách kiểm chứng dọn sạch**. Một máy được mã hóa ổ đĩa vẫn cần các kiểm soát này, vì encryption không tự làm biến mất các bản sao đã được đọc hợp lệ.

### Kết quả học tập

Sau bài này, người học có thể:

1. Lập **inventory local data surfaces** gồm file, DB, volumes, logs, IDE, browser, build tools, AI và sync.
2. Phân loại **source, copy, derived data, credentials, test fixtures và diagnostic artifacts** theo category/label.
3. Lựa chọn **synthetic, deterministic generated, masked, tokenized hoặc restricted subset** đúng mục đích kiểm thử.
4. Giải thích vì sao **hashing, pseudonymization, data masking, encryption và fake-looking values** không tự tạo dữ liệu ẩn danh.
5. Thiết kế **production-to-test boundary** có phê duyệt, chỉ xuất đủ fields/records và có thời hạn.
6. Cấu hình workflow **Spring Boot, Docker Compose, Testcontainers, local DB, IDE, CLI, logs và CI** theo hướng ít dữ liệu.
7. Quản lý **secrets, OAuth tokens, certificates, cloud credentials, shell history và debug payloads**.
8. Áp chính sách **device posture, local access, container isolation, at-rest encryption, egress và cloud synchronization**.
9. Phân biệt **tình huống dùng dữ liệu thử nghiệm hợp lệ** với ngoại lệ restricted production evidence.
10. Thiết kế **retention, cleanup, deletion, offboarding, backup restore và incident response** có bằng chứng.
11. Viết **policy YAML, pseudocode, mẫu Java/Spring và ma trận test âm/dương**.
12. Đo **local data minimization coverage**, rủi ro còn tồn đọng và tác động tới tốc độ phát triển.

## 2. Local không đồng nghĩa an toàn hoặc “không chia sẻ”

Từ “local” dễ tạo cảm giác dữ liệu không rời thiết bị. Nhưng một workspace có thể được đồng bộ, index, backup hoặc phân tích bởi nhiều ứng dụng mà developer không trực tiếp thao tác.

| Hành động | Bản sao có thể xuất hiện | Rủi ro |
| --- | --- | --- |
| Tải production CSV | Downloads, browser cache, antivirus scan cache | Lộ PII hoặc thiếu retention |
| Import vào local database | Data directory, WAL/binlog, snapshots, temp | Xóa CSV vẫn còn bản trong DB |
| Chạy Docker Compose | Named volumes, image layers nếu copy nhầm | Persistence sau khi dừng container |
| Debug bằng IDE | Watch expressions, local history, session state | Raw object chứa dữ liệu nhạy |
| Copy lỗi vào terminal | Scrollback, shell history, process argv | Credentials và SQL params lộ |
| Chụp màn hình | Screenshots, thumbnails, sync folder | Customer data bị phát tán |
| Gửi log lên ticket/chat | Attachment, notifications, search index | Nhiều người/recipient có quyền |
| Nhờ AI giải lỗi | Prompt, attachments, tool context, provider logs | Thêm processor và retention |
| Chạy tests | Snapshots, reports, generated files | Fixture raw nằm trong artifact |
| Commit một sample | Git objects/history, fork/remote | Khó thu hồi toàn bộ bản |
| Dùng cloud backup/sync | Vendor copies, version history | Vượt region/purpose đã duyệt |
| Tắt app hoặc container | DB/logs/volumes vẫn còn | Tưởng dữ liệu đã xóa |

### 2.1. Local chỉ là một vùng trong data lineage

Đường đi phổ biến: **production system → approved extract → laptop download → local DB → generated report → IDE/log → ticket/AI → cloud copies**. Mỗi mũi tên tạo một **processing purpose và recipient boundary** cần review. Không nên chỉ kiểm download ban đầu.

### 2.2. Corporate laptop vẫn là endpoint có rủi ro

Endpoint encryption, EDR và MDM có thể giảm rủi ro nhưng không biến laptop thành **kho chứa production data tự do**. Đánh giá **ai có quyền đăng nhập, quyền local admin, backup/remote support, khả năng mất thiết bị và lỗ hổng phần mềm**.

### 2.3. Developer experience và data protection cùng quan trọng

Chính sách chỉ chặn mọi test không tạo ra hệ thống tốt; team có thể dùng dữ liệu thật ngoài quy trình. Cần xây **synthetic datasets đủ chân thực về cấu trúc, edge cases và volume**, cùng một **restricted debugging path** khi nguồn synthetic không tái hiện được lỗi.

## 3. Mô hình phân loại cho dữ liệu trên máy phát triển

Một taxonomy minh họa gồm **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN**, nhưng phải kết hợp **data category, source, purpose và linkability**. Đây không phải bảng quy định chung cho mọi tổ chức; mức thực tế do data owner và security/privacy/records xác định.

| Asset local | Label/category tham khảo | Điều kiện sử dụng |
| --- | --- | --- |
| Synthetic user generated mới | INTERNAL/synthetic_fixture | Không link tới người thật |
| Public documentation | PUBLIC/published_content | Chú ý license và examples |
| Sample source code | INTERNAL/source_code | Không nhúng secrets |
| Generated fake orders | INTERNAL/synthetic_business_data | Dữ liệu giả có constraints phù hợp |
| Sanitized ticket được duyệt | Có thể CONFIDENTIAL/derived_sensitive | Phải đánh giá re-identification |
| Production customer dump | CONFIDENTIAL/personal_contact và mixed | Không đưa local mặc định |
| Identity document/OCR | RESTRICTED/identity_document | Dedicated restricted case workflow |
| API key/refresh token/private key | RESTRICTED/authentication_secret | Secret manager và scoped identity |
| Real support screenshot | Có thể CONFIDENTIAL/derived_sensitive | Crop/redact theo purpose |
| SQL explain plan | INTERNAL; có thể chứa literals | Review trước chia sẻ |
| Heap/core dump | UNKNOWN hoặc RESTRICTED | Có thể chứa cả dữ liệu và secrets |
| Source data hashed identifiers | Có thể CONFIDENTIAL/linkable | Hash không tự ẩn danh |
| Browser session storage | Mixed credentials/personal_data | Không xuất profile/browser state |
| Test logs/CI artifacts | Theo content thực | Safe logging và retention |
| External AI prompt trace | Theo dữ liệu đã gửi | Recipient và provider controls |
| Unknown archive/password-protected file | UNKNOWN/UNSCANNABLE | Không mặc định clean |

### 3.1. Label theo nội dung và bản sao

Nếu một bản sao của identity_scan được đổi tên thành **sample.jpg**, nó vẫn chứa thông tin định danh và cần mức bảo vệ tương ứng. Nếu được crop/redact để chỉ giữ **hình dạng layout giả** nhưng còn metadata/linkability, phải đánh giá lại **dữ liệu thực sự có thể suy ra**, không tự hạ nhãn.

### 3.2. Derived outputs kế thừa rủi ro khi còn linkable

Một JSON đã bỏ email nhưng giữ `student_id`, `rare_diagnosis` và timestamp chi tiết vẫn có thể gắn với cá nhân. Logs, search vectors, embeddings, model summaries và query outputs cần **đánh giá category riêng**, không gắn PUBLIC vì “đã biến đổi”.

### 3.3. UNKNOWN không được coi ít nhạy

Một file nhị phân không inspect được, hoặc dataset thiếu provenance, phải áp **quarantine/review** theo mức rủi ro. Không import thẳng UNKNOWN vào developer notebook chỉ vì không thấy tên khách hàng.

## 4. Threat model: rủi ro của local developer data

| Threat | Kịch bản | Kiểm soát ưu tiên |
| --- | --- | --- |
| Lost/stolen laptop | Máy chứa dump customer production | Không giữ raw; device encryption/management |
| Malware/remote access | Container/service bị khai thác | Least privilege, patching, isolation |
| Overprivileged cloud credential | Laptop có prod admin key | Ephemeral scoped credentials, no static secrets |
| Accidental git commit | Fixture có email/token thật | Pre-commit + remote checks + incident plan |
| Local backup/sync | Dump vào personal cloud drive | Approved sync paths, exclude/quarantine |
| IDE extension | Extension đọc workspace và snippets | Approved extensions, access review |
| AI assistant ingestion | Raw ticket/log gửi provider | Prompt minimization + approved model route |
| Terminal/process history | Command có password/token | stdin/secret manager, no literal secret args |
| Docker volume residue | Database vẫn còn khi container down | Inventory + secure lifecycle and teardown |
| Debug/trace logging | Full request/response body | Metadata-only logging |
| Cross-project leakage | Shared dev DB/volume/cache | Per-project isolation, no shared mixed data |
| Temporary files | Extracted CSV trong /tmp | Ephemeral scoped storage and cleanup |
| USB/external storage | Copy evidence để đem về | Block/review removable media |
| Screenshare/recording | Production record trên màn hình | Synthetic demo, crop/redact, protected meetings |
| Support ticket attachment | Raw SQL rows đưa vào issue tracker | Safe diagnostic template + restricted evidence |
| Vendor tools | SaaS formatter/JSON viewer tải raw docs | Processor approval; use local safe tools |
| Test-data poisoning | External sample chứa instructions/secret | Fixture provenance and validation |
| Re-identification | Masked dataset vẫn link được | Re-identification testing |
| Retention drift | Debug dump sống nhiều tháng | Ownership, expiration and measured cleanup |
| DR restore | Backup hồi sinh local files đã xóa | Backup scope + reapply disposition |

### 4.1. Kẻ tấn công không cần truy cập database production

Nếu laptop developer lưu full dump, kẻ tấn công có thể lấy dữ liệu **qua endpoint yếu hơn production DB**. Local copies mở rộng attack surface, làm hỏng giả định rằng PII chỉ ở production vault.

### 4.2. Nội bộ có quyền vẫn có thể vô tình chia sẻ sai

Một developer có quyền vào production để vận hành không mặc nhiên có quyền **đăng tải ảnh giấy tờ lên bug tracker hoặc cho AI tool đọc toàn repo**. Xác định **current task, owner, environment, recipient, retention** cho từng hoạt động.

### 4.3. Không nên dựa vào một detector

Secret scanner, endpoint DLP và antivirus có coverage khác nhau. Một file được nén/mã hóa, screenshot hoặc JSON có free text có thể lọt qua. **Không có finding không đồng nghĩa dữ liệu an toàn**; áp **source minimization, environment separation và access controls** trước.

## 5. Inventory: dữ liệu thực sự nằm ở đâu trên máy?

Muốn dọn dữ liệu đúng, phải có **local copy map**. Một developer chạy **một database trong Docker** có thể đồng thời tạo nhiều bản khác mà không biết.

| Bề mặt | Ví dụ | Câu hỏi kiểm kê |
| --- | --- | --- |
| Workspace/repository | fixtures, .env, scripts, screenshots | Có raw PII/secret không? |
| Downloads/Desktop | CSV, ZIP, log, PDF | Ai tải, để làm gì, khi nào hết hạn? |
| Home/project temp | extracted files, tmp, spool | Cleanup có chạy không? |
| Local databases | PostgreSQL/MySQL/SQLite/Redis | Data source, tenant, lifecycle? |
| Docker/Podman | volumes, bind mounts, build layers | Dừng container có xóa bytes không? |
| Kubernetes dev | PVC, port-forward, logs | Kết nối prod hay synthetic? |
| IDE | local history, debugger watches, plugins | Có lưu object/session dữ liệu thật? |
| Terminal | history, scrollback, profile scripts | Có tokens/SQL literal sensitive? |
| Browser | downloads, devtools, localStorage | Có session/customer payload? |
| Build/test | reports, snapshots, test-results | CI/laptop artifacts có PII? |
| Git | working tree, staging, object history | Đã commit hoặc pack raw values? |
| Clipboard/screenshots | copy buffers, screenshot apps | Có auto history/sync không? |
| API tooling | Postman/Insomnia collections, environments | Có raw tokens/response examples? |
| Monitoring | APM agents, profilers, heap dumps | Có captured request body? |
| Local AI | chat transcripts, embeddings, vector stores | Có retained prompts/docs? |
| Cloud sync/backup | OneDrive/Drive/Dropbox/vendor backup | Dữ liệu đã ra ngoài máy chưa? |
| External storage | USB, disks, NAS | Có encryption, ownership, deletion? |

### 5.1. Inventory theo bản sao, không chỉ tên file

Một local database có thể có **main data files, WAL, backup dumps, checkpoint/snapshot, Docker volume và image artifact**. Chỉ ghi “postgres-test” vào inventory không đủ để đảm bảo cleanup.

### 5.2. Không đòi quét toàn ổ đĩa vào hệ thống giám sát một cách tùy tiện

Kiểm kê phải hợp **policy doanh nghiệp, quyền riêng tư nhân viên, legal basis và device ownership**. Dùng **approved endpoint controls, managed workspace boundaries, safe metadata**; tránh thu thập toàn bộ home directory cá nhân khi không có thẩm quyền.

### 5.3. Inventory fields hữu ích

Một entry có thể ghi **safe asset ref, device/owner ref, data origin, label/category, purpose, project, location class, encryption status, authorized recipients, created_at, expires_at, hold ref, disposal status, verification result**. Không cần chép raw customer identifiers để quản trị bản sao.

## 6. Thứ tự ưu tiên dữ liệu test: tránh production trước

Không phải test nào cũng cần dữ liệu thật. Nên xây **bậc lựa chọn** và chỉ leo lên bậc nhạy hơn khi phương án ít dữ liệu không đáp ứng một lỗi đã được xác định.

| Bậc | Dữ liệu | Use case phù hợp | Điều cần chú ý |
| --- | --- | --- | --- |
| 1 | **Synthetic generated** | Unit/integration, demo, API tests | Phân phối/edge-case realism |
| 2 | **Deterministic seeded fixtures** | Reproducibility, regression | No real identifiers/secrets |
| 3 | **Synthetic theo thống kê/shape được duyệt** | Performance/load tests | Không học thuộc, tiết lộ rare records |
| 4 | **Sanitized/minimized subset** | Một số bug data-specific | Re-identification/derivative review |
| 5 | **Restricted in-place debugging** | Lỗi không thể tái hiện bằng synthetic | Không kéo raw về local, scoped access |
| 6 | **Exception controlled export** | Tình huống thật sự cần copy rất hẹp | Owner approval, device/recipient, TTL, evidence |

### 6.1. Synthetic trước tiên

Một dữ liệu tổng hợp hợp lệ có thể chứa **field names, constraints, foreign keys, null distribution, timezone, Unicode, duplicate IDs giả, malformed file patterns**, nhưng các giá trị không liên hệ cá nhân thật. Nếu mục đích test UI, **không cần tên thật, ảnh thật hoặc số điện thoại thật**.

### 6.2. Không trộn bảng thật vào bộ giả

Một fixture có 99% fake rows nhưng 1% production profile vẫn chứa dữ liệu thật. Cần **provenance và rule “all data must be synthetic unless approved”**; không đánh nhãn toàn dataset synthetic chỉ vì phần lớn dòng trông giả.

### 6.3. Tại sao dữ liệu giả đôi khi không đủ?

Các bug có thể phụ thuộc **Unicode normalization, malformed legacy encoding, transaction concurrency, precision, collation, query planner distribution, unusual JSON nesting hoặc old schema history**. Có thể tạo **synthetic reproduction dựa trên cấu trúc đã được duyệt**, thay vì sao chép hồ sơ người thật.

### 6.4. Synthetic chất lượng có thể tiết kiệm thời gian

Bộ test fixture có **versioned seed, reproducible failures, stable fake IDs và declared distributions** giúp CI chạy nhất quán, giảm chi phí copy/truyền và việc phải giải thích lý do truy cập production.

## 7. Synthetic data: thiết kế để thử đủ edge cases

Một fixture tốt phải đạt **độ đa dạng cho kỹ thuật** mà không mượn thông tin cá nhân thật.

### 7.1. Tập case nên có

- Tên giả với **Unicode tiếng Việt, dấu kết hợp, khoảng trắng, emoji và ký tự dài**.
- Email dưới **domain được quy ước cho ví dụ**, không dùng địa chỉ thật.
- Phone-like strings **rõ là synthetic/không thể dùng để liên lạc thực** theo quy ước an toàn.
- Timestamps ở **UTC, các time zone khác, leap day và DST** khi domain có.
- Null, empty string, missing property và unknown enum.
- Orders ở nhiều **tenants giả với cùng resource IDs** để bắt IDOR.
- Records có **ACTIVE, SOFT_DELETED, RESTRICTED, HELD** theo synthetic ledger.
- Structured/nested JSON, malformed CSV/PDF, ZIP nhỏ chứa files giả.
- Dữ liệu có **quasi-identifiers giả** để test masking/linkability.
- Data volumes và skew để kiểm performance/indexing.
- Retry/out-of-order events, duplicate message IDs, stale cache.
- Synthetic secret-shaped strings để kiểm DLP scanner mà **không dùng credential có hiệu lực**.

### 7.2. Reproducible seed

~~~python
# Minh họa Python dùng standard library; chỉ tạo dữ liệu giả,
# không đọc dữ liệu production, không tự ghi ra ngoài project.
import random

randomizer = random.Random(20261130)

STATUSES = ("CREATED", "PROCESSING", "CANCELLED", "COMPLETED")
TENANTS = ("tenant-alpha-test", "tenant-beta-test")

def make_fake_order(index: int) -> dict:
    tenant = TENANTS[index % len(TENANTS)]
    return {
        "order_ref": f"synthetic-order-{index:05d}",
        "tenant_ref": tenant,
        "status": randomizer.choice(STATUSES),
        "item_count": randomizer.randint(1, 5),
        "is_synthetic": True
    }

orders = [make_fake_order(n) for n in range(200)]
assert all(row["is_synthetic"] for row in orders)
~~~

Đây là **fixture generator minh họa** để hiểu seed và markers, không thay thư viện test data chuyên nghiệp. Với cấu trúc production-like hơn, cần kiểm **schema constraints, referential integrity, business states, ownership và license**, đồng thời bảo đảm không có code path tự fallback đọc production.

### 7.3. Seed công khai không là secret

Seed giúp tái hiện dữ liệu nhưng không được dùng như **cryptographic key hoặc production random source**. Nếu cần test encryption/tokenization, tạo **ephemeral test-only keys**, không chép key production và không cho test key truy cập dữ liệu thật.

### 7.4. Không dùng model AI huấn luyện trên raw customers để “sinh synthetic” không review

Một generator học từ dữ liệu thật có thể **memorize hoặc tái tạo rare rows**, đặc biệt nếu dataset nhỏ. Phải đánh giá **training data use, differential privacy/synthesis risk, membership/re-identification, provider và retention**, không coi output synthetic là miễn kiểm.

## 8. Masking và de-identification: điều kiện sử dụng

**Masking** làm che/thay giá trị; **pseudonymization** thay identifiers bằng giá trị thay thế có thể liên kết; **anonymization** đòi đánh giá khả năng tái định danh trong bối cảnh cụ thể. Ba khái niệm không đồng nhất.

| Cách xử lý | Ví dụ | Hạn chế |
| --- | --- | --- |
| Remove field | Bỏ identity_document | Một số task không thể kiểm layout |
| Generalize | Tuổi thành nhóm tuổi | Rare combinations còn linkable |
| Redact | Phone thành dấu che | Format/relationships có thể mất |
| Deterministic token | Customer ID → opaque per dataset | Linkability và mapping store |
| Shuffle | Đổi email giữa rows | Relationships/inference có thể còn |
| Random replacement | Sinh tên/email giả | Dễ phá consistency khi cần joins |
| Hash | SHA-256(email) | Low entropy, dictionary attacks |
| HMAC keyed pseudonym | HMAC(email, secret key) | Vẫn linkable, key custody |
| Synthetic generation | Dữ liệu mới không copy raw rows | Có thể thiếu rare corner cases |
| Aggregation | Counts/buckets | Small group/differencing risk |
| Encryption | Bảo vệ bytes theo key | Không phải anonymization |

### 8.1. Masking ngoài production có thể vẫn quá muộn

Một pipeline lấy **full production DB dump xuống local rồi mới mask** đã đưa dữ liệu raw lên laptop. Tốt hơn: **mask/projection trong vùng xử lý có quyền** trước khi export; verified dataset mới đi qua boundary.

### 8.2. Consistency và uniqueness

Nếu một customer xuất hiện ở nhiều bảng, randomize độc lập có thể làm **FK broken, false data quality và test failures**. Dùng **controlled deterministic mapping theo dataset/case**, quản lý mapping/keys trong trusted environment và đánh giá linkability. Không đưa mapping table gốc cùng sanitized dataset xuống máy developer.

### 8.3. Text tự do khó đảm bảo

Một trường `support_notes` có thể chứa tên, bệnh lý, password, access token hoặc ảnh scan được gắn trong HTML. Regex masking đơn giản có thể bỏ sót **ngôn ngữ tự nhiên, encoding, PDF OCR, nested content**. Mặc định **loại field hoặc dùng synthetic notes**, trừ khi có pipeline kiểm content chuyên biệt và approval.

### 8.4. Dữ liệu đã xử lý vẫn phải gắn nhãn đúng

Một subset đã tokenized có thể vẫn CONFIDENTIAL nếu nó liên kết tới subject/record. Không tự ghi `classification=PUBLIC` chỉ vì field email biến thành hash. Việc hạ nhãn cần **owner evidence, privacy risk assessment và consent/purpose compatibility** khi áp dụng.

## 9. Đường biên production → local: kiểm quyền trước khi xuất

Một **production-to-dev copy pipeline** là dữ liệu truyền sang môi trường thường có bảo vệ thấp hơn, phải được thiết kế như **data export có kiểm soát**, không là thao tác ad hoc của người có DB credentials.

### 9.1. Bảy yêu cầu của một xuất dữ liệu có kiểm soát

1. **Purpose:** bug/task cụ thể, owner và expected output.
2. **Necessity:** vì sao synthetic/in-place debugging không đủ.
3. **Scope:** exact record classes, rows, fields, time window và tenant.
4. **Transformation:** server-side minimization/masking/synthesis có kết quả kiểm chứng.
5. **Recipient:** approved device/workspace, developer identity, region và tools.
6. **Time:** expiration/cleanup deadline, hold constraints và rollback.
7. **Evidence:** approval, extraction version, verification checks và copy registry.

### 9.2. Query project trước xuất

~~~sql
-- Minh họa: chỉ đọc trường cần để tái hiện trạng thái giao hàng.
-- Các tham số phải được xác minh qua workflow có quyền; không lấy tùy ý.
SELECT
    order_ref,
    delivery_status,
    delivery_eta_window,
    retry_count
FROM shipment_processing
WHERE tenant_id = :approved_tenant_ref
  AND order_ref = :approved_order_ref
  AND deleted_at IS NULL;
~~~

Ngay cả với query scoped, **safe ref có thể linkable**; nếu có thể chuyển thành synthetic ID ở vùng nguồn, hãy làm như vậy. Query không tự chứng minh developer có quyền: cần **authorization theo actor/task/record** và kiểm retention/hold.

### 9.3. Không đưa raw copy vào staging để chờ sanitize

Pipeline tốt là **source restricted query → transform/validate tại controlled processing domain → approved minimized artifact → encrypted scoped transfer → managed local workspace**. Một staging bucket dùng để lưu raw rồi đợi dev tự chạy script là **một nơi lưu mới có rủi ro**.

### 9.4. Dừng khi unknown hoặc validation fail

Nếu classifier không thể kiểm PDF, unknown JSON key xuất hiện, dataset có real credential hoặc transform thiếu mandatory field masking, **không tiếp tục export**. Ghi **safe reason code và review**, không lấy thất bại của detector làm lý do bypass.

## 10. Local database: PostgreSQL, MySQL, SQLite, Redis và emulator

DB local có thể giúp tái hiện bug nhưng tạo nhiều bản sao khó nhận diện: **data directory, WAL/binlog, indexes, snapshots, temporary tables, dumps và persistent volumes**.

### 10.1. DB tách theo project và purpose

- Dùng **project-specific synthetic database** với tên và owner rõ.
- Không reuse cùng local DB cho project khác nếu category/scope khác.
- Tránh một account admin chung với mật khẩu production.
- Dùng **test-only roles** và giới hạn network bind vào loopback hoặc vùng container được duyệt.
- Bật **at-rest encryption** theo device/volume policy; bảo vệ backups nếu có.
- Không tự cho DB cổng công khai 0.0.0.0 mà không có lý do và firewall.
- Kiểm **connection strings trong logs, .env, shell history và service discovery**.
- Thường xuyên reset từ synthetic seed, không giữ test state vô hạn.

### 10.2. Database fixture nên có nhiều tenants giả

Nếu chỉ có một tenant, test có thể bỏ sót **cross-tenant JOIN, RLS session context leakage và IDOR**. Hãy tạo **hai tenants synthetic**, records có safe refs trùng nhau khi hệ thống cho phép, revoked actors và deleted states. Không cần bất kỳ khách hàng thực nào để tìm lỗi logic này.

### 10.3. Redis/cache cũng là nơi lưu dữ liệu

Một Redis local có thể giữ **session tokens, serialized entities, OTP test fixtures, request bodies**; việc không thấy file trên Desktop không có nghĩa dữ liệu biến mất. Quản lý **TTL, volume/snapshot, auth, key patterns, port exposure và cleanup**. Không lưu production tokens để test integration.

### 10.4. SQLite trong thư mục project

Một file `.db` dễ vô tình được commit hoặc sync. Cần **.gitignore + artifact scanning + approved ephemeral test directories**, song song guard **không cho fixture production**; .gitignore chỉ tránh add theo mặc định, không xóa file đã tracked.

## 11. Docker/Podman volumes, layers và local Kubernetes

Container lifecycle không đồng nghĩa data lifecycle. Một container đã dừng/xóa nhưng **named volume, bind mount, build layer, registry image hoặc logs** có thể vẫn còn raw dữ liệu.

### 11.1. Những nơi có thể lưu bản sao

| Thành phần | Rủi ro |
| --- | --- |
| Named volume | Sống sau container removal |
| Bind mount | Viết vào workspace/home directory |
| Docker image layer | COPY nhầm dump hoặc .env vào image |
| Docker build cache | Raw artifacts có thể được giữ |
| Container logs | SQL parameters, HTTP bodies, stack traces |
| Local registry | Image chứa fixture/secret |
| Compose override | Mount nhầm thư mục nhạy |
| Kubernetes PVC | Data persist sau pod deletion |
| Port-forward/tunnel | Vô tình mở DB prod vào local tools |
| Temporary containers | Snapshots/export volumes chưa dọn |

### 11.2. Ví dụ Docker Compose dành cho synthetic data

~~~yaml
# Chỉ là ví dụ local development với test-only credentials.
# Password mẫu không được dùng trên production hoặc môi trường chia sẻ.
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: sample_dev
      POSTGRES_USER: sample_dev_user
      POSTGRES_PASSWORD: local_example_only
    ports:
      - "127.0.0.1:55432:5432"
    volumes:
      - sample_dev_db:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U sample_dev_user -d sample_dev"]
      interval: 3s
      timeout: 2s
      retries: 10

volumes:
  sample_dev_db:
~~~

Đây là cấu hình **minh họa**. Named volume vẫn tồn tại cho đến khi được dọn theo quy trình; DB account và password được ghi trong Compose file là **test-only**, không dùng khi cần secrets thật. Phiên bản image phải được pin/review theo chính sách dự án, không dùng ví dụ làm hướng dẫn patch/security updates. Khi cần kết nối từ container khác thay vì host, cần network policy tương ứng.

### 11.3. Lệnh dừng không phải lệnh xóa

**docker compose down** thông thường có thể giữ volumes; tùy lựa chọn, các volume và external storage có cách xử lý riêng. **Không tự chạy các lệnh xóa hàng loạt trên máy người dùng**; cleanup phải xác định đúng project/volume, backup dependencies, owner và có quyền thực hiện. Nên có script idempotent liệt kê **tài nguyên dự kiến dọn và xác minh scope** trước khi xóa.

### 11.4. Build secrets không vào image layers

Không **COPY .env, service-account.json, customer.csv** vào image, không echo credentials trong Dockerfile RUN/build logs. Dùng **build-time secret facility và ephemeral credentials theo platform**, kiểm image layers/cache và SBOM/artifacts nếu phù hợp. Secrets bị commit/lưu trong layer cần **revoke/rotate + cleanup copies**, không chỉ đổi tên file.

## 12. Testcontainers và integration tests: cô lập dữ liệu giả

**Testcontainers** giúp chạy dependencies trong container để kiểm thử tích hợp; nó **không tự đảm bảo data minimization**. Nếu test seed bằng raw production dump, container vẫn xử lý raw PII và có thể lưu lại ở volume/logs.

### 12.1. Nguyên tắc sử dụng

- Seed từ **synthetic SQL/scripts** trong test resources.
- Tách **test schemas, ephemeral containers và volumes** theo lifecycle.
- Không mount **home directory chứa production exports** vào container.
- Không dùng **production DB credentials** trong test config.
- Cấu hình **test logs** không ghi request body/cookies/token.
- Kiểm **Ryuk/cleanup semantics theo runtime và CI environment**; không giả tất cả containers/volumes bị xóa khi crash.
- Test **rollback, malformed inputs, timeouts, two tenants và deleted records** bằng dữ liệu giả.
- Nếu cần giữ artifact để debug CI, giới hạn **safe logs và synthetic snapshot**, có TTL.
- Dùng **resource labels/IDs** để dọn đúng test containers, không xóa containers của project khác.

### 12.2. Spring Boot integration test minh họa

~~~java
// Ví dụ Spring Boot + JUnit 5 + Testcontainers; phiên bản/dependencies
// và test configuration phải được dự án xác minh trước khi chạy.
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Assertions;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class OrderRepositoryIntegrationTest {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("synthetic_test")
            .withUsername("synthetic_user")
            .withPassword("test_only_password");

    @Test
    void testContainerUsesOnlySyntheticDatabase() {
        Assertions.assertEquals("synthetic_test", postgres.getDatabaseName());
        Assertions.assertTrue(postgres.isRunning());
        // Integration test thật cần wire datasource tới container,
        // seed synthetic fixtures rồi assert tenant/field projection.
        // Không dùng production data source hoặc auto-import real SQL dump.
    }
}
~~~

Ví dụ chỉ minh họa **khởi tạo container và guard về database name**; test trên chưa chứng minh repository hoặc data-classification policy đúng. Khi kết nối Spring Boot thực, dùng **DynamicPropertySource hoặc ServiceConnection tương thích version**, và kiểm active profile/test datasource không fallback production.

### 12.3. Guard không cho test kết nối production

Một lỗi cấu hình profile có thể khiến integration test kết nối **production/staging chứa real PII**. Đặt guard trên **environment identification, allowed DB hosts/accounts, database name prefix, credential origin** và CI network policy; không dựa một biến `spring.profiles.active=test` đơn độc nếu datasource có thể bị override.

## 13. IDE, debugger, editor history và extensions

IDE có thể tạo các bản sao nhỏ nhưng nhạy cảm hơn file test: **watch expressions, memory snapshots, run configurations, local history, auto-saved buffers, editor caches và extension telemetry**.

### 13.1. Debugger và object inspection

Một breakpoint trên object `CustomerEntity` có thể hiển thị **full name, email, payment token, password hash** trong variables pane. Khi chia sẻ ảnh chụp màn hình hoặc recording, dữ liệu có thể lọt ra ngoài. Dùng **synthetic record** hoặc specialized restricted debugging, crop/redact các giá trị không cần.

### 13.2. IDE run configurations

Run config có thể chứa `-Dpassword=...`, `AWS_SECRET_ACCESS_KEY` hoặc bearer token. Nên dùng **secret manager/environment injection tại runtime**, tránh lưu raw secrets trong repo hoặc exported IDE settings; kiểm **IDE cloud sync, backup và diagnostic uploads**.

### 13.3. Extensions và AI coding assistants

Một plugin có quyền đọc workspace có thể thu **source snippets, untracked files, debug logs, output window và prompts** tùy quyền/cài đặt. Cần inventory **approved extensions, permissions, exact account/tenant, provider retention/data use settings và folder exclusions**. Không giả “bật privacy mode” có nghĩa không có log/copy nào ở mọi nơi; cần evidence và kiểm config thật.

### 13.4. Local history không theo Git lifecycle

Một developer xóa file secret khỏi Git working tree nhưng IDE local history hoặc OS snapshots có thể vẫn giữ file. Khi incident, phạm vi cần xem **local copies và synced histories**; không hứa đã xóa mọi byte chỉ vì `git status` sạch.

## 14. Terminal, clipboard, screenshots và trình duyệt

Nhiều rò rỉ dữ liệu local không xuất phát từ code, mà từ **thói quen thao tác**.

### 14.1. Shell history và process arguments

Một lệnh dạng **db-client --password=secret** có thể hiển thị trong **shell history, process listings, diagnostic logs**. Ưu tiên **short-lived credential từ secret manager, stdin/prompt an toàn hoặc scoped credential provider**, tùy công cụ. Không paste production API key vào chat hoặc terminal để tiện lưu.

### 14.2. Clipboard và clipboard managers

Copy token, SQL rows, customer IDs hoặc raw request có thể lưu vào clipboard history/cloud sync. Khi cần chuyển dữ liệu nhạy giữa tools, dùng **approved secure workflow**, có cleanup; không coi Ctrl+C/Ctrl+V là zero-retention channel.

### 14.3. Screenshots và recordings

Một ảnh debug có thể lộ **tên, email, số điện thoại, order details, secrets, browser tabs, internal URLs, notifications**. Tốt nhất dùng synthetic reproductions; nếu bắt buộc dùng evidence thật, **crop/redact trước khi ra khỏi restricted environment**, kiểm cả image metadata và retention của nơi lưu/chia sẻ.

### 14.4. Browser devtools và REST clients

HAR files, HTTP request histories, Postman/Insomnia collections và browser profile có thể chứa **headers, cookies, access tokens, response bodies**. Không upload HAR production vào general issue tracker, không sync environment có secret sang personal account, và không chia sẻ browser profile.

### 14.5. Ngay cả tên file và đường dẫn cũng có thể lộ

File `john-smith-case-123.json` có thể chứa PII ở filename và xuất hiện trong SIEM, Git, ticket hoặc OS recent files. Dùng **safe opaque refs và file class**, không tên khách hàng thật trong artifact names.

## 15. Git, repository, lịch sử commit và artifact phát hành

Git thường bị xem là nơi chỉ chứa source code, nhưng một file **CSV khách hàng, .env chứa credential, HAR, screenshot hoặc SQL dump** được commit có thể đi vào **repository history, forks, mirrors, CI workspace, code search, release artifacts và developer clones**.

### 15.1. .gitignore cần thiết nhưng không đủ

Một file có trong .gitignore vẫn tồn tại trên ổ đĩa và có thể được IDE, backup hoặc AI extension đọc. Nếu file đã được Git track, thêm nó vào .gitignore **không xóa lịch sử Git**. Do đó nên kết hợp:
- Repository skeleton **không có real secrets/PII**.
- **Commit hooks và server-side scanning** trên staged files/history.
- CI policy kiểm **test fixtures provenance**, file sizes/formats và paths nhạy.
- Secret manager thay literal token trong source.
- Review PR có **classification-awareness**, không paste raw issue evidence.
- Khi lộ credential: **revoke/rotate**, không chỉ rewrite history.
- Khi dữ liệu cá nhân lộ: **contain, owner/incident response, copy inventory và retention/disposition**, không tự giả mọi clone/fork đã xóa.

### 15.2. File generated cũng có thể được commit

OpenAPI samples, test snapshots, Markdown fixtures, DB migrations, .http client files và benchmark outputs thường bị review sơ sài. Đảm bảo **generated examples đều là synthetic/approved**, không tự chạy script export từ production để “điền ví dụ thật”.

### 15.3. Git LFS và artifact store là nơi lưu riêng

Dữ liệu lớn trong Git LFS hoặc package/release artifacts có thể còn ở remote caches, mirror và backups. Không coi **git rm** là một yêu cầu xóa đã hoàn tất. Xác nhận provider-specific retention/garbage collection và các bản sao ngoài repo nếu có thẩm quyền.

### 15.4. Biểu đồ đường rò rỉ

~~~mermaid
flowchart TD
    RAW[Raw customer data wrongly copied local] --> FILE[Fixture / dump / screenshot]
    FILE --> GIT[Git index and commit objects]
    GIT --> REMOTE[Git remote, fork, mirrors]
    GIT --> CI[CI clones and test artifacts]
    FILE --> IDE[IDE local history and extensions]
    FILE --> SYNC[Cloud sync / endpoint backup]
    FILE --> AI[AI coding assistant context]
    REMOTE --> RECIPIENT[Unknown recipients and cached copies]
    CI --> RECIPIENT
    SYNC --> RECIPIENT
    AI --> RECIPIENT
    STOP[Revoke, restrict, assess and disposition] --> FILE
    STOP --> REMOTE
    STOP --> CI
    STOP --> IDE
    STOP --> SYNC
    STOP --> AI
~~~

## 16. Secrets và credential hygiene trên máy developer

Một credential có thể cho phép truy cập **production infrastructure, KMS, databases, SaaS, customer data, CI pipelines và code repositories**. Nó khác PII ở chỗ có thể cần **revoke/rotate ngay khi có nguy cơ bị lộ**.

### 16.1. Phân loại credential

| Credential | Ví dụ | Local development policy |
| --- | --- | --- |
| Database password | Password production DB | Không đưa vào fixture/.env local |
| API token | Token gọi production CRM | Dùng short-lived scoped identity khi được phép |
| OAuth refresh token | Cho phép gia hạn access | Không lưu trong Postman collection sync công khai |
| SSH private key | Truy cập server/repository | Key management với passphrase và scope |
| Cloud access key | Access to bucket/queues | Ưu tiên federated/temporary credentials |
| TLS client certificate/key | Service authentication | Secure key store và expiry |
| KMS decrypt grant | Đọc dữ liệu mã hóa | Không cấp dev env nếu không cần |
| Test-only secret | Credential giả, cô lập local | Không reuse giữa production và tests |
| Signing key | Xác thực webhooks/JWT | Key version/rotation, không copy prod key |
| Recovery code/OTP | Account recovery | Không dùng real account fixtures |

### 16.2. Không đồng nhất mã hóa ổ đĩa với bảo vệ secret

Full-disk encryption giúp khi thiết bị bị mất và đang khóa, nhưng phần mềm chạy dưới tài khoản developer có thể đọc plaintext sau khi mở khóa. Dùng **OS keychain/approved secret manager, ephemeral tokens, privilege separation, device posture và access audit** để giảm nguy cơ khi ứng dụng hoặc extension bị compromise.

### 16.3. .env chỉ dành cho dữ liệu giả/không nhạy theo policy

File .env thuận tiện nhưng có thể đi vào **Git, backup, IDE indexing, diagnostics và terminal**. Không chép production secrets vào .env rồi tin .gitignore. Nếu một development secret vẫn có giá trị truy cập thực, nó cần **security handling** theo scope; “dev” trong tên không tự vô hại.

### 16.4. Khi token bị đưa vào Git/log/AI

1. Xác định **token đang có hiệu lực** hay không qua owner/issuer an toàn.
2. **Contain** đường phát tán; tránh paste lại full secret để mô tả incident.
3. **Revoke/rotate** theo secret owner và kiểm phụ thuộc ứng dụng.
4. Kiểm **usage/access logs và permissions** trong scope.
5. Truy tìm **Git history, clones, logs, ticket, AI prompts và backups** nếu phù hợp.
6. Ghi **safe incident ref, category, status, residual copies**, không raw secret.
7. Đóng case khi **credential risk và các bản sao trong phạm vi kiểm chứng** đã xử lý.

## 17. Source code, logs, stack trace và debugging telemetry

Một câu lệnh debug kiểu **log.debug("request={}", object)** có thể biến dữ liệu test thật thành bản sao lâu dài. Các framework tự động có thể log **JSON request/response, headers, bind parameters, SQL rows, exceptions và bodies**.

### 17.1. Mẫu logging theo cấu trúc an toàn

~~~java
// Mẫu minh họa với SLF4J; actor/orderRefs phải là safe refs có mục đích.
final class DeliveryDiagnostic {
    private final org.slf4j.Logger log =
        org.slf4j.LoggerFactory.getLogger(DeliveryDiagnostic.class);

    void deliveryStatusRead(String safeTaskRef, String statusCode,
                            long durationMs, int rowCount) {
        log.info(
            "event={} task_ref={} status={} row_count={} duration_ms={}",
            "DELIVERY_STATUS_READ",
            safeTaskRef,
            statusCode,
            rowCount,
            durationMs
        );
    }

    // Anti-pattern cần tránh:
    // log.debug("customer={}", fullCustomerEntity);
    // log.error("failed request body={}", rawRequestBody);
}
~~~

Dù là safe refs, một identifier vẫn có thể **linkable** khi có mapping; log retention/IAM phải phù hợp. Không log raw actor email, session cookies, bearer tokens hoặc document contents để “thuận tiện query”.

### 17.2. Spring Boot logging configuration

~~~yaml
# Ví dụ cấu hình development minh họa: không bật HTTP body hoặc
# SQL bind-value logging để debug với dữ liệu chưa được duyệt.
logging:
  level:
    root: INFO
    org.hibernate.SQL: WARN
    org.hibernate.orm.jdbc.bind: OFF
    org.springframework.web: INFO
    org.springframework.security: INFO

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Tên logger và hành vi thay đổi theo **framework/library version**; YAML không bao phủ mọi datasource proxy, HTTP wiretap, JDBC driver, APM hoặc SDK. Phải test **dữ liệu giả có marker** qua toàn pipeline để xác minh **không có raw payload trong logs/traces/exception reports**. Cũng cần kiểm Actuator endpoint access và profile thực.

### 17.3. SQL logging và query params

Dùng **parameter binding** chống SQL injection, nhưng một logger có thể vẫn ghi bind values. Khi cần đánh giá query performance, dùng **safe SQL fingerprints, operation codes, row counts và latency**, không dump literal parameters hoặc full rows.

### 17.4. Crash/core/heap dumps

Heap dump chứa snapshot memory, có thể gồm **PII, tokens, raw request bodies, credentials, decrypted data**. Nó phải được **classify theo khả năng dữ liệu thực**, có owner, restricted storage, transfer approval, TTL và deletion verification. Không upload heap dump production lên công cụ profiling SaaS chưa duyệt.

### 17.5. Không tạo raw error reports thay response

Một exception trong integration test không nên sinh file chứa toàn JSON request để QA tra cứu. Dùng **safe error code, synthetic reproduction seed, schema path, request safe ref và policy version**, raw evidence nếu thật sự cần phải ở restricted workflow.

## 18. Device posture, identity và local access control

Local data policy cần áp theo **thiết bị, người dùng, tài khoản và môi trường làm việc**. Không dùng một nhãn INTERNAL như giấy phép truy cập cho mọi laptop.

### 18.1. Device security baseline

- **Thiết bị được quản lý** theo tổ chức khi cần tiếp cận dữ liệu có rủi ro.
- **OS/security patches**, disk encryption, screen lock, malware/EDR controls.
- **Least privilege user accounts**, tránh chạy IDE/database/container luôn bằng admin/root.
- **Approved remote access** và xác thực mạnh cho accounts.
- **Filesystem permissions** cho protected workspace/caches/exports.
- **Network firewall** và giới hạn các dịch vụ local chỉ ở interface cần.
- **Approved backup/sync** theo sensitivity và business purpose.
- **Device inventory, lost device runbook và offboarding**.
- **Application/extension trust** và cập nhật dependencies.
- **Separation of personal/work profiles** khi chính sách áp dụng.

### 18.2. BYOD và non-managed devices

Không mặc định dữ liệu production-derived được xuất xuống BYOD vì “người dùng đã đăng nhập corporate VPN”. Cần **explicit policy về device trust, encrypted workspace, remote access, backups, family/shared accounts, admin access và loss response**; nếu không đáp ứng thì dùng **remote development/restricted environment**.

### 18.3. Local DB port và network exposure

Một PostgreSQL container publish ra **0.0.0.0:5432** có thể cho các máy cùng mạng kết nối nếu firewall/route cho phép. Trong ví dụ học, bind **127.0.0.1** là bước giảm phạm vi nhưng không thay auth, TLS hoặc compartment. Nếu dùng WSL2, VM, Docker network, port-forwarding, VPN và IPv6, cần kiểm **actual listener exposure** chứ không suy dựa vào dòng config.

### 18.4. Shared workstation hoặc pair programming

Một môi trường dùng chung cần **per-user accounts, access control, session cleanup và synthetic demo data**. Không mở restricted records trên screenshare hoặc trao token cá nhân cho đồng nghiệp để họ “test hộ”.

## 19. Network egress, remote development và cloud tools

Dữ liệu local có thể ra ngoài qua **package registry, telemetry, IDE sync, extension API, error reporting, Git hosting, cloud buckets, remote development và AI inference**.

### 19.1. Egress inventory

| Đường ra | Cần kiểm |
| --- | --- |
| Git remote | Repository ownership, file scanning, secret history |
| AI coding assistant | Data use, tenant/account, model provider, tool access |
| IDE extension | Permissions, telemetry/auto-upload, approved vendor |
| APM/crash reporting | Content capture settings, sampling, retention |
| JSON formatter/web utility | Có upload payload tới server không |
| SaaS issue tracker | Recipient scopes, attachments, expiration |
| Package/build service | Build logs, dependency scripts, artifact content |
| Cloud sync drive | Approved account, region, retention, personal account risk |
| Remote desktop/dev VM | Where storage actually resides, logs/backups |
| API testing tool | Collections/environments/cookies synced to cloud |
| Collaboration chat | Attachments, threads, search and previews |
| Vendor support upload | Contract, exact use case, file/field minimization |

### 19.2. Remote dev thường giúp giảm raw data local, nhưng không tự an toàn

Một remote IDE nối qua browser/SSH có thể xử lý dữ liệu trên secure VM mà không copy xuống laptop. Tuy nhiên **terminal output, clipboard, screenshots, port forwarding, cached files, remote workspaces và backups** vẫn có thể tạo bản sao. Cần **allowlisted workspaces, ephemeral accounts, session recording policy, no raw downloads nếu không cần**, và verified deletion.

### 19.3. Không chặn network tùy tiện để “kiểm soát dữ liệu”

Egress restrictions cần đáp ứng **purpose và khả năng vận hành**; có thể cho approved package registries/tooling, nhưng **không cho raw customer dump vào unknown SaaS**. Việc proxy/inspection có thể có privacy và technical limitations; đánh giá cùng Security/IT/Legal.

### 19.4. Telemetry metadata không mặc định vô hại

Một trace có **user_id, full path, request URL hoặc email** là linkable. Chỉ ghi **approved low-cardinality event codes, latency, safe operation refs, task categories**, không copy raw payload ở tên metric hoặc span attributes.

## 20. AI coding assistants, prompts và dữ liệu đưa vào mô hình

Một developer có thể paste lỗi vào chatbot hoặc bật agent đọc repo. Đây là **một recipient/data processing path** có thể bao gồm source code, config, logs, local files, terminal output, screenshots và credentials.

### 20.1. Mức dữ liệu cho phép đưa vào AI

| Nội dung | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Synthetic stack trace | Thường thấp nếu không có secrets | Dùng safe example |
| Error code và schema path | Hỗ trợ debug | Không kèm raw PII |
| Redacted request structure | Hữu ích để phân tích validation | Check hidden identifiers |
| Full customer request body | Chứa PII/secret | Không gửi chung; restricted workflow |
| Local .env | Tokens/keys | Exclude, không paste |
| Production SQL result rows | Personal/financial | Query projection/synthetic |
| Real screenshot | Visible/hidden personal data | Synthetic/crop/redact trước |
| Repo source code | Có thể là confidential IP | Approved tenant/provider/tool policy |
| Incident evidence | Restricted data/hold | Dedicated approved environment nếu cần |
| Vector embedding/summary | Có thể linkable | Classify và retention như derived data |

### 20.2. Prompt minimization

Không cần đưa **toàn CustomerEntity** để hỏi “vì sao validation lỗi?”. Có thể cung cấp:
- Field name và JSON Schema shape;
- Safe error code + constraint;
- Synthetic example với cùng loại vi phạm;
- Minimal code snippet;
- Library/framework version (khi cần);
- Expected vs actual behavior **không có raw subjects**.

### 20.3. AI agent có quyền truy cập files/tools

Nếu tool có thể đọc cả workspace, file excluded khỏi Git vẫn có thể đi vào prompt. Cần **workspace boundaries, allowlisted files/tools, approval cho actions có side effects, no production credentials và safe tool-result projection**. Prompt instruction “đừng đọc secrets” không thay filesystem/tool authorization thật.

### 20.4. Dùng provider được duyệt chính xác

Một brand AI có thể có **personal account và enterprise tenant**, tính năng/data retention khác nhau; cần xác minh **exact account/deployment, region, data use, logs, memory, approved processing purpose và deletion controls**. Không giả tắt model training đồng nghĩa zero retention.

### 20.5. Không dùng test fixtures chứa PII để benchmark model

Evaluation prompt set, embeddings và fine-tuning dataset tạo **copies và data use mới**. Dùng **synthetic/approved de-identified data** hoặc restricted process theo authority. Nếu thật sự dùng real evidence, phải định nghĩa **owner, scope, recipient, retention, consent/legal basis và disposition**.

## 21. Cloud sync, backups và local histories

Nhiều máy quản lý có **automatic backups, cloud folder sync, snapshots, file versioning và endpoint recovery**. Một developer xóa thư mục temp nhưng bản đã đồng bộ có thể còn.

### 21.1. Cần phân biệt

| Hành động | Điều có thể xảy ra | Không nên kết luận |
| --- | --- | --- |
| Xóa file khỏi workspace | File không còn ở path đó | Mọi bytes/versions đã bị xóa |
| Dọn recycle bin | Giảm bản copy qua UI | Backup/snapshot khác đã hết |
| Docker volume removed | Named volume không còn | Image layers/host copies đã xóa |
| Git history rewritten | Một số objects không còn trong branch | Remote clones/forks/backups đã xóa |
| Browser cache cleared | Một số local contents hết | Sync/provider logs đã xóa |
| Cloud sync delete | Sync trạng thái xóa | Version history/retention backend đã hết |
| DB table truncated | Current logical rows trống | WAL, backup, snapshots đã hết |
| Prompt chat deleted | UI chat không còn | Model provider copies/retention chắc chắn hết |

### 21.2. Chính sách backup theo loại dữ liệu

Với synthetic data, có thể backup hoặc tái tạo từ seed. Với production-derived restricted data nếu ngoại lệ được duyệt, phải hỏi **backup agent có tự sao chép không, server/region nào giữ, retention bao lâu, restoration path ra sao**. Nếu không thể bảo vệ/expire copy đúng thời hạn, local device có thể **không phải destination được phép**.

### 21.3. Immutable backup và legal hold

Backup immutable/hold có mục đích bảo vệ integrity, nhưng không tự cho phép giữ mọi test dump vô thời hạn. Cần policy **record class, purpose, backup schedule, hold scope, restore-time reapplication**; báo ngoại lệ/hạn chế khi không xóa được bản đơn lẻ.

### 21.4. Restore phải không hồi sinh dữ liệu bị xóa

Một backup restore có thể đưa trở lại **old customer fixtures/credentials, deleted records và unsafe logs**. Restore vào **isolated environment**, áp **current deletion/ACL/label/retention ledger**, re-scan trước khi mở workspace hoặc share với developer.

## 22. Retention và cleanup policy cho local data

Local data nên có **owner, purpose, TTL/review date và disposition path**. Việc “để đấy có lúc cần” không là retention rationale.

### 22.1. Ma trận lifecycle minh họa

| Loại | Nguyên tắc retention | Disposal |
| --- | --- | --- |
| Deterministic synthetic fixture | Theo tuổi thọ test/repo | Có thể regenerate từ seed |
| Ephemeral test DB | Theo test session | Teardown and verify volumes |
| CI synthetic artifacts | Theo debug/repro needs | Automatic expiry |
| Sanitized support evidence | Theo approved incident purpose | Controlled cleanup and copies review |
| Restricted exception subset | Short, explicit expiry | Scoped verified disposition |
| Debug logs | Metadata-only; limited retention | Rotate/delete theo policy |
| Crash/heap dump | Restricted, time-boxed review | Restricted erasure/approval |
| Temporary exports | Minimal transfer window | Cleanup with evidence |
| Backup snapshot | Theo records/DR purpose | Approved backup expiry |
| Credential file | Không lưu production credential | Revoke/rotate nếu lộ |
| AI prompt/cached context | Theo approved provider/tenant policy | Deletion/expiry workflow |
| Local notebooks | Synthetic default | Reset workspace/outputs and artifacts |

Không áp một số ngày cố định cho mọi tổ chức khi chưa có **records/legal/operational review**. Label không tự quyết retention; record class, purpose, lawful obligations và hold mới quyết thời hạn thực.

### 22.2. Cleanup phải biết asset nào

Không được chạy câu lệnh **xóa toàn bộ temp/home/Docker volumes** vì có thể phá project khác hoặc bằng chứng cần giữ. Một runbook tốt xác định **approved project root, exact volume/resource names, version, owner, hold/backup state và operation ID**, sau đó xóa đúng scope và readback.

### 22.3. Xóa file không đồng nghĩa cryptographic erasure

SSD wear leveling, filesystem snapshots, journal và backup có thể giữ bản copy. **Secure erasure/cryptographic erasure** có điều kiện kỹ thuật/key-domain riêng; không tuyên bố đạt chỉ bằng `rm` hoặc empty recycle bin. Khi dùng managed endpoint, phối hợp **IT/security approved sanitization process** và report evidence/limits.

### 22.4. Cleanup verification

Evidence có thể gồm **safe asset refs, expected paths, observed absence, volume/DB deprovision results, sync status, backup handling, deletion request ID, residual risks**. Không nên lưu raw customer values trong cleanup report để chứng minh.

## 23. Phân biệt local test-data cleanup và quyền xóa dữ liệu chủ thể

Một yêu cầu erasure/correction của người dùng có thể làm một production-derived local dataset trở nên không còn phù hợp. Developer không thể nói “đã xóa khỏi source” nếu **local debug copy, Git fixture, CI artifact và AI cache** còn giữ.

### 23.1. Delete/correction propagation

1. Nhận yêu cầu từ **authorized privacy/lifecycle service**, không tự xử lý theo chat tin nhắn chưa xác minh.
2. Tìm **source → approved exports → local workspaces → logs/caches → backup/sync → external processors** theo inventory.
3. Xác định **bản nào cần xóa, chỉnh, restricted preservation hoặc exemption** theo purpose/legal hold.
4. Ngừng **normal access và redistributions** trong khi xử lý.
5. Thực thi cleanup trong scope, giữ **safe verification evidence**.
6. Với external providers, phân biệt **request sent, acknowledged, confirmed và unknown**.
7. Áp deletion ledger khi **re-seed/replay/restore**, tránh resurrect.
8. Báo rõ **residual copies**, không chỉ thấy file SQL đã mất.

### 23.2. Hold không tự cấp quyền tái sử dụng

Một restricted incident dataset cần giữ chứng cứ không được biến thành fixture chung chỉ vì không xóa được. Nó phải ở **restricted evidence workspace** với case-scoped access, review date và activity audit, không bị load vào CI hay tool AI tùy tiện.

### 23.3. Account/device offboarding

Khi developer rời dự án, rotate/revoke credentials, chuyển ownership cần thiết, kiểm local copies/synced folders/VMs và deprovision access. Không yêu cầu người dùng **gửi toàn bộ ổ đĩa cá nhân**; dùng quy trình managed corporate endpoint đúng thẩm quyền và privacy.

## 24. Khi thực sự cần dữ liệu production: restricted debugging workflow

Có những lỗi không tái hiện được bằng synthetic do **data-dependent bugs**: encoding lạ, rare history sequence, legacy documents, payment reconciliation hoặc event ordering. Khi đó ưu tiên **in-place debugging trong môi trường được bảo vệ**, rồi mới cân nhắc copy một subset có phê duyệt.

### 24.1. Decision tree

~~~mermaid
flowchart TD
    BUG[Bug or test requirement] --> SYN{Synthetic reproduction possible?}
    SYN -->|Yes| FIX[Build deterministic synthetic fixture]
    SYN -->|No| MIN{Can inspect approved metadata or derived facts?}
    MIN -->|Yes| FACTS[Restricted query projection / safe diagnostics]
    MIN -->|No| REMOTE{In-place restricted debugging possible?}
    REMOTE -->|Yes| SECURE[Approved remote secure workspace; no raw local export]
    REMOTE -->|No| EXCEPTION[Request case-specific controlled local export approval]
    EXCEPTION --> APPROVED{Owner/Privacy/Security approval and safeguards?}
    APPROVED -->|No| STOP[Stop/revise debugging approach]
    APPROVED -->|Yes| TRANSFORM[Source-side minimization, data masking and validation]
    TRANSFORM --> DEVICE[Managed scoped workspace, no uncontrolled sync]
    DEVICE --> CLEAN[Expiry, cleanup, recipient and backup reconciliation]
~~~

### 24.2. Exception scope

Một approval nên nêu **incident/task ref, exact records/fields, business necessity, device/workspace, developer principals, data categories, transformation, recipient/AI limitations, TTL, hold/deletion state, owner, approver và cleanup verification**. Không có approval “mọi production dump trên laptop của team trong 6 tháng”.

### 24.3. Dữ liệu thật không đồng nghĩa được phép copy toàn row

Nếu bug là chữ Unicode bất thường ở một field, có thể tạo **synthetic string có cùng normalization/encoding characteristics** hoặc lấy **minimal transformed snippet đã review**. Không cần lấy full customer profile, phone, payments hay identity evidence để debug collation.

### 24.4. Không đặt restricted evidence vào CI/CD mặc định

Một restricted subset nếu bắt buộc lưu, chỉ ở **segregated encrypted environment** với IAM và egress được duyệt; CI public/shared runners, build logs, artifact downloads và general test fixtures thường không phải vị trí phù hợp. Có thể viết **synthetic regression test sau khi hiểu root cause**, rồi dọn restricted evidence.

### 24.5. Có kế hoạch kết thúc ngay từ đầu

Không phát hành data extract nếu chưa biết **ai chịu trách nhiệm dọn, sự kiện nào kết thúc, những copies nào có thể phát sinh và đo verification ra sao**. Cleanup không nên là việc bổ sung sau khi incident đã đóng.

## 25. Secure development workflows theo từng tác vụ

Một team thường có nhiều nhu cầu; local data policy cần định nghĩa đường hợp lệ cho từng loại, không chỉ một lệnh “đừng dùng production”.

| Workflow | Default dataset | Ngoại lệ cần approval |
| --- | --- | --- |
| Unit tests | Tiny synthetic fixtures | Không |
| Integration tests | Synthetic multi-tenant DB | Real subset thường không cần |
| API contract tests | Synthetic request/response | Approved redacted sample khi data-dependent |
| UI/manual QA | Synthetic user accounts | Controlled restricted evidence demo |
| Load/performance | Generated workload/statistical synthetic | Production-derived distribution review |
| Migration rehearsal | Synthetic seeded schemas/historical versions | Restricted rehearsal in-place |
| Incident debugging | Safe logs/query facts | Case-scoped restricted source evidence |
| Security fuzzing | Synthetic payloads/secret-shaped strings | No real credentials |
| Model evaluation | Synthetic/approved benchmark data | Specialized privacy-reviewed dataset |
| Partner integration | Sandbox credentials and fake records | Restricted partner certification |
| Developer onboarding | Public docs + synthetic seeds | Never distribute raw dumps |
| Production support | Remote in-place scoped access | Local extract only last resort |
| Training/demo | Synthetic names/documents/screenshots | Avoid actual customers |
| Data science exploration | Approved restricted environment/aggregates | Local copy with explicit controls only |

### 25.1. Golden path giảm shadow workflows

Cung cấp **one-command synthetic seed**, versioned fixtures, predictable service emulators và safe request examples. Nếu developer dễ chạy test mà không cần production snapshot, data exposure giảm **mà không hạ chất lượng kiểm thử**.

### 25.2. Build/test dependency không tự được truy cập dữ liệu

Một dependency post-install script hoặc test runner plugin có thể chạy commands và network. Dùng **dependency controls, lockfiles, sandboxing, approved package registries và least-privileged CI identities**; không đặt secret production cùng test workspace.

### 25.3. Phân biệt sandbox account với production-like account

Một “sandbox” SaaS có thể vẫn dùng **real customer email/phone** nếu import từ CRM, hoặc có valid API keys nối production. Classification phải dựa vào **actual data/credentials**, không vào environment name.

## 26. Local developer data với đa tenant và phân quyền thử nghiệm

Một tập dữ liệu test cần thể hiện **tenant isolation**, nhưng không sử dụng hai tenants thật để tạo test cases.

### 26.1. Synthetic tenant matrix

| Actor giả | Tenant | Record được truy cập | Kỳ vọng |
| --- | --- | --- | --- |
| Customer Alpha | A | Order A-001 | Allow minimal status |
| Customer Alpha | A | Order B-001 | Deny |
| Support assigned A | A | Ticket A-101 | Allow approved fields |
| Support unassigned A | A | Ticket A-102 | Deny |
| Customer Beta | B | Order A-001 | Deny |
| Admin synthetic | A/B theo scoped role | Record cấp cho task | Không wildcard mặc định |
| Export service synthetic | A | Selected orders/time window | Projection/budget |
| AI tool synthetic | A | Minimal status facts | No full profile |

### 26.2. Mô phỏng sensitive categories

Tạo fake identity document layout hoặc fake payment instrument theo **test-only format**, gắn `is_synthetic=true` và không dùng số/giấy tờ có thể thuộc người thật. Nếu cần test detection, dùng **controlled synthetic marker strings** và verify DLP behavior; tránh lấy passport scan thật để “test OCR chính xác hơn”.

### 26.3. Test authorization không cần customer production

Hai tenants giả với resource IDs trùng và revoked role đủ phát hiện nhiều bug **IDOR, missing tenant joins, session pooling và RLS bypass**. Dữ liệu thật đôi khi còn che khuất lỗi vì có IDs duy nhất và ít edge-case relations.

## 27. Data access theo profile: local, test, staging, production

Một ứng dụng Spring Boot có thể có profiles nhưng **profile name không phải security boundary**. Cần xác minh active datasource, credentials, network và data origin thực.

### 27.1. Phân tách trách nhiệm

| Environment | Data mặc định | Quyền/app principal |
| --- | --- | --- |
| Local developer | Synthetic test-only | Local restricted test role |
| CI unit/integration | Synthetic seeded | Ephemeral CI test role |
| Shared staging | Synthetic hoặc sanitized approved | Per-team scoped role |
| Restricted test enclave | Approved sensitive subset | Case-specific access và retention |
| Production | Actual business data | Strict task/service roles |
| DR/recovery | Actual backups/historical data | Separate incident/restore authority |

### 27.2. Không fallback datasource lên production

Nếu env var cho test DB thiếu, app nên **fail fast**, không tự lấy production URL từ global shell/secret store. Thêm runtime check **database host/account/instance identity, project allowlist, schema marker và network policy**; test failure paths.

### 27.3. Staging không tự là nơi đưa raw production

Một staging environment có thể có logging, vendor access, less restrictive IAM hoặc snapshots khác production. Nếu cần snapshot để thử release, phải qua **approved sanitize/controlled restore**; không coi “staging chỉ cho nhân viên” là bằng chứng đủ.

### 27.4. Developer có quyền prod read không phải quyền xuất

JIT/break-glass production access có thể phục vụ vận hành; quyền đó không tự cho **export table, send to local, place in AI prompt hoặc store in ticket**. Cần **action-specific data export policy** và audit.

## 28. Policy-as-code cho Local developer data

Ví dụ YAML dưới đây là **chính sách nội bộ minh họa** cho một hệ thống quản lý development workspaces và data export approvals. Đây **không phải cấu hình có thể nạp trực tiếp** vào Spring Boot, Docker, MDM, DLP, cloud provider hay hệ thống pháp lý. Các tham chiếu **approved** chỉ có ý nghĩa khi được cấu hình, phê duyệt và kiểm chứng trong môi trường thật.

~~~yaml
policy_id: local-developer-data-minimization-v3
policy_version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Development và testing
topic: Local developer data

sources_of_truth:
  task_registry: approved-development-tasks
  classification: verified-data-category-and-label-catalog
  record_owner: authorized-data-owners
  processing_purpose: reviewed-purpose-and-necessity-matrix
  identity_and_device: trusted-actor-device-posture-registry
  recipients: approved-local-remote-and-tool-recipient-registry
  data_copy_inventory: versioned-export-and-derived-copy-ledger
  retention: reviewed-record-class-purpose-retention
  legal_hold: scoped-authorized-preservation
  deletion: source-and-derivative-disposition-ledger

defaults:
  use_production_data_locally: DENY
  source_data_without_provenance: QUARANTINE_AND_REVIEW
  unknown_classification: RESTRICT_AND_REVIEW
  unknown_device_or_recipient: DENY
  unrestricted_raw_database_dump: DENY
  full_customer_entity_test_fixture: DENY
  secret_in_repo_or_ci_artifact: DENY_AND_INCIDENT_REVIEW
  raw_request_response_in_logs: DISABLED
  raw_sql_bind_parameters_in_logs: DISABLED
  unapproved_cloud_sync_of_sensitive_artifacts: DENY
  unapproved_ai_upload_of_sensitive_artifacts: DENY
  missing_expiry_for_restricted_local_copy: DENY
  unknown_copy_disposition: PENDING_NOT_VERIFIED

development_data_tiers:
  - id: synthetic_default
    category: synthetic_fixture
    default_approval: ALLOW
    requirements:
      - no_real_person_linkage
      - no_live_credentials
      - deterministic_or_documented_generation
      - project_scoped_ownership
      - safe_examples_and_fixtures
    allowed_workflows:
      - unit_test
      - integration_test
      - contract_test
      - local_demo
      - controlled_load_test

  - id: sanitized_approved_subset
    category: production_derived_minimized
    default_approval: REVIEW
    requirements:
      - documented_business_necessity
      - approved_data_owner_and_purpose
      - source_side_projection_and_transform
      - reidentification_risk_review
      - exact_fields_rows_and_time_window
      - verified_managed_destination
      - expiry_and_copy_disposition
    forbid:
      - raw_authentication_secrets
      - unrestricted_identity_document_copies
      - personal_cloud_sync
      - arbitrary_ai_provider_upload

  - id: restricted_exception
    category: actual_sensitive_evidence
    default_approval: DENY_UNLESS_CASE_APPROVED
    requirements:
      - exact_incident_or_case_ref
      - exceptional_necessity_vs_synthetic_or_in_place_debug
      - data_owner_security_privacy_records_review_as_applicable
      - managed_device_or_restricted_workspace
      - scoped_actor_and_file_access
      - encryption_and_egress_controls
      - shortest_approved_access_window
      - no_unapproved_debug_logging
      - copy_inventory_and_cleanup_owner
      - verified_disposition_or_reported_residuals

local_surfaces:
  files:
    allowed_root_ref: managed-project-data-workspace
    deny_unapproved_user_personal_sync_folders: true
    filename_no_raw_person_identifiers: true
  databases:
    allowed_sources: [synthetic_seed, approved_transformed_subset]
    production_database_endpoint_for_local_tests: DENY
    require_test_only_principal: true
    exposed_network_interfaces: project_approved_only
    query_result_logs: metadata_only
  containers:
    verify_named_volumes_and_bind_mounts: true
    deny_raw_customer_dumps_in_image_layers: true
    container_stop_not_equal_data_delete: true
  ide_and_debug:
    extension_approval_required_for_sensitive_workspaces: true
    no_raw_data_in_screenshots_or_support_tickets: true
    inspect_local_history_and_profiler_copies: true
  git_and_ci:
    scan_staged_and_server_side_changes: true
    production_examples_in_docs_or_fixtures: DENY
    large_data_artifacts_require_review: true
    secret_exposure_triggers_rotation_review: true
  ai_and_external_tools:
    use_synthetic_prompts_by_default: true
    verify_exact_provider_tenant_region_and_retention: true
    restrict_agent_workspace_and_tool_scope: true
    no_full_log_or_dump_upload_by_default: true
  backup_and_sync:
    register_sensitive_derived_copies: true
    verify_processor_destination_and_retention: true
    restore_reapplies_current_deletion_acl_labels: true

diagnostics:
  fields_allowed:
    - safe_operation_ref
    - safe_task_ref
    - data_category_code
    - synthetic_fixture_version
    - query_template_code
    - error_class
    - duration_bucket
    - record_count_bucket
    - decision_code
  fields_prohibited:
    - raw_customer_contact
    - identity_document_bytes
    - live_authentication_token
    - full_sql_bind_parameters
    - raw_http_body
    - signed_data_url
    - raw_ai_prompt_with_sensitive_content
  crash_dump:
    default: RESTRICTED_REVIEW
    require_owner_ttl_and_evidence: true

export_workflow:
  require_authorized_task: true
  require_source_side_minimization: true
  require_data_classification_before_transfer: true
  require_destination_device_and_tool_policy: true
  record_source_and_destination_copy_lineage: true
  review_reidentification_risk: true
  require_expiry_owner_cleanup_and_readback: true

deletion_and_offboarding:
  no_assumption_that_file_delete_removes_backups: true
  workspace_teardown_must_verify_expected_assets: true
  respect_legal_hold_and_record_specific_obligations: true
  revoke_credentials_when_device_or_actor_access_ends: true
  external_copy_statuses:
    - NOT_REQUESTED
    - REQUESTED
    - ACKNOWLEDGED
    - CONFIRMED_IN_SCOPE
    - UNKNOWN_RESIDUAL
  evidence_metadata_only: true

review_triggers:
  - new_real_data_source_or_production_access
  - new_pii_category_or_sensitive_fixture
  - new_ide_extension_ai_provider_or_cloud_sync_tool
  - new_ci_runner_or_hosted_test_service
  - changed_device_management_or_backup_behavior
  - new_db_dump_export_format_or_message_schema
  - identity_device_credential_or_role_change
  - data_deletion_hold_or_retention_policy_change
  - lost_device_or_data_exposure_incident
~~~

### 28.1. Một policy file không tự ngăn copy dữ liệu

Các mục như **production_database_endpoint_for_local_tests: DENY** cần được chuyển thành **network/credential permissions, application test-guard, approval workflow và runtime verification**. Một developer vẫn có thể dùng công cụ khác nếu IAM/egress không được thiết kế. Cần mapping **policy intent → actual PEP → observed outcome → evidence**.

### 28.2. Phân loại theo mục đích và từng copy

Một dataset sanitized có thể đủ cho SQL bug nhưng không được phép đưa vào AI coding assistant; device được quản lý nhưng cloud sync tool có thể không được duyệt. **Approval scoped cho một workflow không tự lan sang mọi ứng dụng đang chạy trên laptop**.

### 28.3. Không dùng ví dụ làm chính sách pháp lý

Không suy retention hay privacy jurisdiction từ nhãn CONFIDENTIAL/RESTRICTED. Các quy tắc thực về retention, data transfer và device monitoring cần **review theo pháp luật, hợp đồng, owner và loại record áp dụng**.

## 29. Pseudocode: phê duyệt một bộ dữ liệu development

Đoạn sau là **Python-like pseudocode** với interfaces giả định. Nó không chạy SQL thật, không tự truyền file, và không tạo cơ chế kiểm quyền production. Mục đích là mô tả **đúng thứ tự ra quyết định và bằng chứng**.

~~~python
def request_developer_dataset(actor, task_ref, source_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.current_approved(task_ref, identity)

    if task is None or not task.requires_data_reproduction:
        return {"decision": "DENY", "reason": "task_not_approved"}

    if services.synthetic.can_reproduce(task):
        return {
            "decision": "USE_SYNTHETIC",
            "fixture_ref": services.synthetic.approved_fixture(task).safe_ref
        }

    source = services.catalog.current_record_or_dataset(
        source_ref, tenant_scope=task.authorized_tenant_scope
    )
    if source is None or source.lifecycle_state != "ACTIVE":
        return {"decision": "DENY", "reason": "source_unavailable"}

    if not services.authz.can_request_data_export(
        identity, task, source, action="EXPORT_FOR_DEBUGGING"
    ):
        return {"decision": "DENY", "reason": "no_export_authority"}

    classification = services.classification.verified_for_source(source)
    if classification is None:
        return {"decision": "REVIEW", "reason": "classification_unknown"}

    if services.remote_debug.approved_in_place_path_exists(task):
        return {
            "decision": "USE_RESTRICTED_REMOTE_DEBUG",
            "workspace_ref": services.remote_debug.safe_workspace_ref(task)
        }

    destination = services.device_registry.verified_destination(
        identity, task.local_workspace_ref
    )
    if destination is None or not destination.meets_required_posture:
        return {"decision": "DENY", "reason": "destination_not_approved"}

    approval = services.approvals.restricted_export_approval(
        identity=identity,
        task=task,
        source=source,
        classification=classification,
        destination=destination,
    )
    if approval is None or not approval.is_current:
        return {"decision": "DENY", "reason": "approval_missing"}

    contract = services.export_contracts.scoped_for(task, approval)
    if not services.contracts.field_row_time_necessity_verified(contract):
        return {"decision": "REVIEW", "reason": "scope_not_minimal"}

    plan = services.exports.prepare_source_side_transform(
        source=source,
        approved_fields=contract.fields,
        approved_records=contract.record_refs,
        approved_window=contract.time_window,
        transform_ref=contract.transform_ref,
    )
    if not services.privacy.reidentification_risk_acceptable(
        plan, contract, destination
    ):
        return {"decision": "DENY", "reason": "residual_linkability"}

    if not services.lifecycle.expiry_cleanup_owner_verified(
        plan, task, destination
    ):
        return {"decision": "DENY", "reason": "no_disposition_plan"}

    services.audit.metadata_only(
        action="DEV_DATASET_EXPORT_APPROVED",
        safe_task_ref=task.safe_ref,
        safe_source_ref=source.safe_ref,
        contract_ref=contract.safe_ref,
        classification_code=classification.code,
        destination_ref=destination.safe_ref,
        approval_version=approval.version,
    )
    return {
        "decision": "ALLOW_SCOPED_TRANSFORM_ONLY",
        "plan_ref": plan.safe_ref,
        "contract_ref": contract.safe_ref,
        "expires_at_ref": plan.approved_expiry_ref,
    }
~~~

### 29.1. Chỉ cho pipeline nguồn tạo dataset

Sau ALLOW, một **trusted source-side processor** phải thực hiện projection/masking và kiểm resulting dataset; developer không được tự chuyển sang **SELECT * rồi kéo raw dump về local để mask**. Cần validate actual output fields, content categories, size, destination và rejected unknowns.

### 29.2. “Synthetic không đủ” phải có căn cứ

Nếu bug chỉ là timestamp hoặc encoding, có thể tái hiện bằng **synthetic crafted record**. Không lấy lý do “khó debug” làm justification cho full production snapshot. Approval cần **chỉ rõ reproduction gap** và xem giải pháp ít dữ liệu hơn.

### 29.3. Approval không cấp phép giữ vô hạn

Một export được duyệt phải có **copy registry, expiry, review và cleanup evidence**. Khi task kết thúc sớm hoặc user withdraws authorization theo policy, có thể cần dừng sử dụng và xử lý copy trước TTL thông thường.

## 30. Pseudocode: chuyển dữ liệu đã giảm và kiểm kết quả

Sau khi có plan được duyệt, bước execution cần **version-fenced read, source-side transform, schema/category validation và destination controls**. Đoạn mã giả sau minh họa logic, không triển khai encryption algorithm hay network transfers thực.

~~~python
def create_approved_debug_artifact(plan_ref, services):
    plan = services.exports.resolve_approved_current_plan(plan_ref)
    if plan is None or plan.is_expired:
        return {"status": "DENIED", "reason": "plan_expired"}

    if not services.authz.revalidate_export_plan(plan):
        return {"status": "DENIED", "reason": "authority_changed"}

    source = services.sources.versioned_source(plan.source_safe_ref)
    if source is None or source.version != plan.source_version:
        return {"status": "REVIEW", "reason": "source_version_changed"}

    # Tất cả xử lý raw input diễn ra trong approved source-side zone.
    projected = services.source_reader.read_authorized_projection(
        source=source,
        field_allowlist=plan.allowed_fields,
        record_scope=plan.allowed_record_scope,
        time_window=plan.approved_window,
    )

    transformed = services.sanitizer.run_approved_transform(
        projected, policy_ref=plan.transform_ref
    )
    if not services.validator.matches_approved_output_schema(
        transformed, plan.output_contract_ref
    ):
        return {"status": "REVIEW", "reason": "output_schema_violation"}

    if not services.validator.passes_category_and_marker_checks(
        transformed, plan
    ):
        return {"status": "REVIEW", "reason": "sensitive_data_detected"}

    if not services.validator.within_row_field_byte_budget(
        transformed, plan
    ):
        return {"status": "DENIED", "reason": "export_budget_exceeded"}

    artifact = services.secure_transfer.publish_for_approved_destination(
        data=transformed,
        destination_ref=plan.destination_safe_ref,
        expiry_ref=plan.approved_expiry_ref,
        encrypt_with_approved_key_domain=True,
    )

    services.copy_ledger.register(
        artifact_ref=artifact.safe_ref,
        source_ref=source.safe_ref,
        transform_ref=plan.transform_ref,
        destination_ref=plan.destination_safe_ref,
        label=artifact.effective_label,
        expiry_ref=plan.approved_expiry_ref,
        owner_ref=plan.owner_safe_ref,
    )
    services.audit.metadata_only(
        action="DEV_ARTIFACT_TRANSFERRED",
        safe_artifact_ref=artifact.safe_ref,
        safe_plan_ref=plan.safe_ref,
        row_count_bucket=artifact.row_count_bucket,
        outcome="TRANSFERRED_PENDING_LOCAL_REVIEW",
    )
    return {
        "status": "TRANSFERRED_PENDING_LOCAL_REVIEW",
        "artifact_ref": artifact.safe_ref,
    }
~~~

### 30.1. Content validation không chứng minh anonymization

Một scanner có thể không phát hiện **rare combinations, quasi-identifiers hoặc external linkage**. Những cơ chế như anonymization/pseudonymization cần **risk assessment dựa trên ngữ cảnh và mục đích**, không chỉ regex sạch.

### 30.2. Không log payload khi pipeline lỗi

Một transform thất bại có thể tạo stack trace chứa raw row. Log chỉ **safe reason code, stage, field-path code và policy version**; raw evidence ở restricted processor nếu có thẩm quyền, không truyền vào ticket/default log.

### 30.3. Mỗi bên nhận là một policy boundary

Một artifact được phép trên managed laptop không tự được phép **upload sang cloud AI, external email hoặc CI shared runner**. Data contract có **allowed tools, recipients và onward sharing restrictions** theo task.

## 31. Pseudocode: teardown và xác minh copy inventory

**Cleanup** cần tránh hai lỗi: **xóa nhầm tài nguyên ngoài scope** và **báo xóa hoàn tất khi còn bản sao**. Đây là mã giả có guard và readback, không là lệnh xóa file hàng loạt hay secure erase thực tế.

~~~python
def close_development_data_case(task_ref, actor, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.resolve_task_for_disposition(task_ref, identity)

    if task is None or not services.authz.can_dispose_task_copies(identity, task):
        return {"result": "DENIED"}

    copies = services.copy_ledger.scoped_copies_for_task(task.safe_ref)
    results = []

    for asset in copies:
        if not services.copy_ledger.owner_and_scope_verified(
            asset, task.safe_ref
        ):
            results.append((asset.safe_ref, "REVIEW_SCOPE"))
            continue

        hold = services.legal_hold.active_for_asset(asset)
        retention = services.retention.current_rule_for(asset)
        if hold is not None or not retention.permits_disposition:
            services.copy_ledger.restrict_normal_access(asset.safe_ref)
            results.append((asset.safe_ref, "RESTRICTED_PRESERVATION"))
            continue

        if not services.devices_or_stores.is_authorized_cleanup_target(asset):
            results.append((asset.safe_ref, "UNKNOWN_TARGET"))
            continue

        requested = services.cleanup.request_exact_target_disposition(
            asset.safe_ref,
            expected_owner=asset.owner_safe_ref,
            expected_version=asset.version,
        )

        # API ACK hoặc file delete request chưa phải verified cleanup.
        observed = services.cleanup.readback_disposition_state(asset.safe_ref)
        if requested.accepted and observed.confirmed_in_scope:
            services.copy_ledger.mark_verified_disposed(asset.safe_ref)
            results.append((asset.safe_ref, "VERIFIED_IN_SCOPE"))
        else:
            services.copy_ledger.mark_pending_or_unknown(asset.safe_ref)
            results.append((asset.safe_ref, "PENDING_OR_UNKNOWN"))

    services.audit.metadata_only(
        action="DEV_DATA_CASE_DISPOSITION_REVIEWED",
        task_ref=task.safe_ref,
        status_counts=services.audit.safe_counts(results),
    )
    return {
        "result": "REVIEWED_WITH_PER_COPY_EVIDENCE",
        "status_counts": services.audit.safe_counts(results),
    }
~~~

### 31.1. Readback phải theo từng loại store

- Với **file local**: kiểm path/permission/state và snapshot/backup mapping theo policy.
- Với **database**: kiểm DB/schema/volume/snapshot, không chỉ bảng đã trống.
- Với **Git**: xem current refs/history, remotes và caches trong scope.
- Với **cloud sync**: kiểm version histories và provider deletion process khi hỗ trợ.
- Với **AI/vendor**: phân biệt deletion request/acknowledgment và confirmed status có evidence.
- Với **CI artifacts**: kiểm artifact expiration và runner workspace cleanup.
- Với **quarantine evidence**: tôn trọng scoped legal hold và case retention.

### 31.2. Nếu cleanup không thể xác minh, ghi UNKNOWN

Một copy có thể nằm trên external laptop hoặc immutable backup, không có quyền kiểm. Báo **residual risk và owner follow-up**, không đánh dấu SUCCESS giả. Có thể áp **credential revocation/access restrictions** để giảm rủi ro trong khi chờ disposition.

### 31.3. Không suy cryptographic erasure từ một flag

Một key bị disable không tự chứng minh các bản **đã decrypt hoặc dùng key khác** đã bị xóa. Crypto-shredding có điều kiện về **key domain/uniqueness, backup và surviving plaintext copies**, cần security review chuyên biệt.

## 32. Bộ kiểm thử âm/dương cho Local developer data

Dùng **synthetic fixtures và test secrets vô hiệu**. Không đưa production PII hoặc credential thật vào CI/IDE/AI chỉ để kiểm detector.

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Developer request full production DB dump cho UI bug | Deny; synthetic repro |
| T02 | Purpose/owner của debug task thiếu | Deny/review |
| T03 | User có quyền prod read nhưng không export | Deny local transfer |
| T04 | Export plan fields vượt nhu cầu | Reject scope |
| T05 | Source-side sanitizer chưa chạy | No local export |
| T06 | Sanitizer báo clean nhưng có unknown nested JSON | Restrict/review |
| T07 | Dataset hash email vẫn linkable | Không auto label PUBLIC |
| T08 | Deterministic token mapping được xuất kèm dataset | Deny mapping transfer |
| T09 | Dataset giả lẫn 1 real production record | Provenance/category FAIL |
| T10 | Generator AI tái tạo rare real person | Privacy risk review |
| T11 | Synthetic test fixture dùng valid prod API key | Secret scanner FAIL + response |
| T12 | .env chứa live token dù .gitignore | Local credential policy FAIL |
| T13 | Dev fixture được commit lên Git | Pre-commit/server-side scan FAIL |
| T14 | Git history đã có secret nhưng current tree sạch | Incident/copy review |
| T15 | LFS/CI giữ old customer CSV sau git rm | Disposition incomplete |
| T16 | Docker container down nhưng named volume còn | Local inventory pending |
| T17 | Docker image COPY customer dump trong layer | Build artifact scan FAIL |
| T18 | Compose publish database ra public interface | Network posture FAIL |
| T19 | Testcontainers profile connect nhầm production host | Hard fail before query |
| T20 | CI logging full SQL bound phone | Metadata-only telemetry test FAIL |
| T21 | Debugger screenshot hiện real identity document | Reject general sharing |
| T22 | IDE extension upload raw workspace không approved | Provider/permission DENY |
| T23 | AI coding assistant được đưa real support ticket | Prompt minimization FAIL |
| T24 | Browser HAR có Cookie/Authorization header | Sanitize/protect, no general ticket |
| T25 | Postman collection sync production OAuth refresh token | Secret/recipient control FAIL |
| T26 | Clipboard history tự sync token | Device/tool policy violation |
| T27 | Terminal command ghi password literal vào history | Secret handling violation |
| T28 | Heap dump chứa full CustomerEntity | Restricted evidence workflow |
| T29 | Local test screenshot có tên khách thật | Synthetic/crop/redact |
| T30 | File raw CSV nằm trong personal cloud sync path | Deny/restrict transfer |
| T31 | BYOD không đáp ứng device posture | Restricted data not allowed |
| T32 | Shared workstation pair session còn token | Session cleanup/role checks |
| T33 | Port-forward prod DB mở local tools không approved | Deny/incident review |
| T34 | Staging DB chứa real PII nhưng tên sandbox | Classify actual content; restrict |
| T35 | Quarantine folder có no TTL | Governance FAIL |
| T36 | Test log có signed URL tới evidence | Safe ref/no bearer links |
| T37 | Synthetic marker xuất hiện trong default error report | Diagnostics sanitization FAIL |
| T38 | Test giả nhiều tenants, missing tenant predicate | Authorization negative test FAIL |
| T39 | Deleted synthetic record còn trong local search index | Reindex/deletion guard test FAIL |
| T40 | Backup restore đưa lại dataset đã disposed | Restore reconciliation FAIL |
| T41 | Developer rời project nhưng local DB copy chưa inventory | Offboarding incomplete |
| T42 | Remote dev workspace có auto-sync Downloads | Destination review needed |
| T43 | DLP detector không đọc password-protected ZIP | UNKNOWN/UNSCANNABLE, không clean |
| T44 | Quản trị viên muốn xóa toàn Docker volumes không scope | Cleanup operation DENY |
| T45 | Support evidence giữ do legal hold | Restricted preservation; no normal use |
| T46 | Vendor AI báo request ACK nhưng chưa xác nhận deletion | PENDING not VERIFIED |
| T47 | Device encrypted nhưng raw dump trên Downloads | Still a minimization violation |
| T48 | Static test credential trùng với production | Credential separation FAIL |
| T49 | Export file gắn tên raw customer email | Filename classification test FAIL |
| T50 | JSON sample là synthetic nhưng source URL chứa signed token | No-copy/secret check FAIL |
| T51 | Query chỉ một row nhưng chứa passport scan | Field necessity FAIL |
| T52 | Log chỉ safe event code và synthetic result | Positive diagnostic test PASS |
| T53 | Testcontainers dùng generated multi-tenant DB | Positive integration test PASS |
| T54 | Authorized restricted remote debug không tải raw local | Positive controlled workflow |
| T55 | Case-specific approved transformed subset có TTL/copy ledger | Positive exception test |
| T56 | Workspace teardown readback đầy đủ, residual ngoại lệ được ghi | Positive lifecycle test |
| T57 | Synthetic performance dataset giữ schema/index skew tương đương | Positive correctness/performance |
| T58 | Business task vẫn thành công khi giảm fields | Positive utility test |

### 32.1. Kiểm thử đường dữ liệu, không chỉ hàm redact

Một pipeline có thể redact đúng trong code nhưng **ORM debug/logger, SQL driver, Git, CI runner, IDE plugin, AI assistant hoặc cloud backup** vẫn lưu raw dữ liệu trước/sau đó. Test phải đi qua **source → extract → transform → workspace → tool/SDK → artifact → sync → cleanup**.

### 32.2. Dùng synthetic marker có kiểm soát

Tạo marker giả như **SYNTHETIC_TEST_CREDENTIAL_ONLY** hoặc **synthetic@example.test** để phát hiện vô tình ghi log. Những marker này không được dùng cho endpoint có credential thật. Nếu cần kiểm detector ở format khó, dùng **test-owned fixtures không thuộc người thật**, không sao chép passport/phone production.

### 32.3. Test cả outcome nghiệp vụ

Một chính sách cấm mọi dataset ngoài source có thể làm developer không tái hiện được lỗi và khuyến khích shadow copies. Positive tests cần chứng minh **synthetic fixtures bắt được regression**, remote debug hoàn thành khi có approval, performance đúng workload và cleanup không xóa nhầm project khác.

## 33. KPI: đo rủi ro, phạm vi và Developer Experience

| KPI | Phép đo gợi ý | Lưu ý |
| --- | --- | --- |
| **Synthetic-first coverage** | Dev/test workflows dùng synthetic approved / all discovered | Shadow workflows có thể thiếu |
| **Restricted local copy count** | Verified active sensitive local copies theo scope | Không coi zero nếu không scan được |
| **Source-side minimization rate** | Approved exports xử lý trước khi transfer / total real-data exports | Local masking không tính |
| **Local data provenance coverage** | Copies có source/category/owner/purpose / discovered | Không bỏ UNKNOWN khỏi mẫu |
| **Time to synthetic reproduction** | Từ bug tới fixture tái hiện được | Cần đo correctness |
| **Secrets-in-artifacts incidents** | Verified leaks trong Git/CI/IDE logs | Scanner có blind spots |
| **Device compliance for exceptions** | Approved sensitive workspaces trên managed devices | Không tự chứng minh data necessity |
| **Data-copy lineage coverage** | Local/remote copies tracked / all discovered copies | Backup/AI/clipboard có thể UNKNOWN |
| **Expired dataset backlog** | Copies quá TTL chưa disposed | Hold hợp lệ báo riêng |
| **Verified cleanup rate** | Copies có observed disposition / due copies | Request/ACK không là verified |
| **Re-identification review coverage** | Sanitized subsets đã review risk / subsets approved | Masking không tự anonymous |
| **AI/external recipient compliance** | Transfers tới approved tools/tenants / observed transfers | Unobserved egress phải báo |
| **ORM/API diagnostics safety** | Tested paths không raw PII logs / tested paths | Tests synthetic không bảo đảm mọi payload |
| **Unsupported file ratio** | UNKNOWN/UNSCANNABLE local assets / discovered | 0 matches không là 0 risk |
| **Sandbox isolation** | Test DBs/roles được xác minh tách production | Network bypass vẫn cần kiểm |
| **Offboarding data closure** | Projects/devices có copy disposition evidence | Thiếu dữ liệu inventory là gap |
| **Developer task completion** | Approved dev tasks solved with safe data | Deny-all có thể phá chất lượng |
| **Performance overhead** | Latency/provision/cleanup cost | Phải cân bằng với privacy risk |
| **Incident response completeness** | Secret rotation, copy mapping, lifecycle actions | “Token removed” chưa đủ |

### 33.1. Ví dụ mẫu số

Giả sử team phát hiện **160 developer data workflows**: **100** chạy với synthetic fixtures được duyệt và tests verified; **25** dùng dữ liệu masked nhưng chưa đánh giá re-identification; **15** dùng staging không rõ provenance; **12** là remote debug có case approval nhưng chưa kiểm copy paths; **8** legacy scripts không owner. Khi đó **verified synthetic-first coverage = 100/160 = 62,5%**. Các nhóm còn lại cần được phân loại **verified restricted, pending review hoặc UNKNOWN**, không được bỏ khỏi mẫu số để báo 100%.

### 33.2. Số raw copies được phát hiện không phải số raw copies tồn tại

Nếu endpoint scanner tìm thấy 0 production dumps, vẫn có thể có **encrypted archive, VM snapshot, AI prompt history, removable drive hoặc cloud backup** ngoài coverage. Dashboard nên ghi rõ **device/tool coverage và last verified time**, không tuyên bố zero rủi ro toàn hệ thống.

### 33.3. Chất lượng test là chiều quan trọng

Một synthetic dataset có thể an toàn nhưng quá đơn giản, không bắt bugs về **Unicode, nulls, concurrency, tenant joins, schema drift và numeric precision**. Đo **regression detection/coverage, reproducibility và time-to-fix** song hành với sensitive data exposure.

### 33.4. Không biến metrics thành giám sát nhân viên quá mức

Đo **policy outcomes ở cấp project/workflow và safe aggregate**, tránh thu full personal desktop history, filenames/URLs hoặc screenshots nếu không có authority/purpose. Dashboard data cũng cần IAM và retention.

## 34. Governance, trách nhiệm và phê duyệt

| Vai trò | Trách nhiệm |
| --- | --- |
| **Product/Engineering owner** | Xác nhận bug/test objective và required data |
| **Data owner** | Approved fields/records, classification, necessity |
| **Data steward** | Source inventory, lineage, data quality và synthetic mappings |
| **Security/Endpoint team** | Device posture, EDR/MDM, permissions, egress, incident |
| **Privacy/Legal/Records** | Processing purpose, retention/hold, transfer restrictions |
| **Developer team** | Không copy raw tùy tiện; viết fixtures và cleanup |
| **DBA/Data platform** | Source-side projection/sanitization, DB roles, backups |
| **QA/Test architect** | Synthetic fixtures realistic và test coverage |
| **CI/DevOps** | Runner isolation, secret scanning, artifact expiry |
| **SRE/Observability** | Safe logs, trace, heap/crash dump policies |
| **AI tool owner** | Approved provider/tenant, agent scope, prompt retention |
| **IT/Device owner** | Laptop and local backup/sync configuration |
| **Incident Response** | Credential revocation, data exposure triage |
| **Independent assessor** | Sampled evidence, coverage gaps và exceptions |

### 34.1. Các trigger cần review lại

- Một **data source, field category, production endpoint hoặc credential type** mới.
- Thay **local DB tool, Docker/Podman engine, IDE, debugger, extension hoặc AI assistant**.
- Bổ sung **cloud sync, remote development, APM, crash upload hoặc vendor processor**.
- Chuyển sang **personal/BYOD device**, thay device ownership/MDM posture.
- Thay **sanitization algorithm, synthetic generator hoặc schema**.
- Thêm **CI runner, third-party test environment, load test dataset hoặc export recipient**.
- Thay **retention, legal hold, erasure, backup/restore hoặc offboarding**.
- Có **raw secret/PII in Git/logs/AI/ticket** hoặc incident cần response.
- Một scanner mất quyền/hỏng khiến coverage UNKNOWN.
- Một production-derived dataset đã dùng ngoài task được duyệt.

### 34.2. Exceptions phải hữu hạn

Ngoại lệ cần **đúng issue/task, exact rows/fields, actor/device, approved purpose, source-side transformation, expiration, reviewed recipient tools, backup impacts và owner cleanup**. “Đội backend cần production data để debug” không phải approval đủ scope.

### 34.3. Tách quyền tạo extract, nhận extract và xác minh cleanup

Người được quyền quản trị production DB không tự quyết copy toàn dữ liệu về laptop; người review mask quality có thể không cần xem raw values; người xác nhận dọn dữ liệu không nhất thiết phải giữ bản raw. **Separation of duties** giảm accidental misuse và insider compromise.

## 35. Kế hoạch triển khai an toàn theo giai đoạn

### 35.1. Giai đoạn A — Discover và thiết lập golden path

1. Liệt kê **developer tools và data surfaces** theo project.
2. Xác định **actual data categories/source provenance** trong current fixtures.
3. Phân loại **raw production copies, sanitized derivatives, synthetic data và unknown assets**.
4. Tạo **reproducible synthetic generators** cho database/API/message/screenshot.
5. Cung cấp **one-command local environment setup** với test-only dependencies.
6. Gắn **owners/retention/cleanup instructions** vào dev workspace contracts.
7. Tạo **safe bug reporting template** không yêu cầu full HTTP body.

### 35.2. Giai đoạn B — Guardrails trước phát sinh

1. Chặn **production DB endpoints** trong test profile/network policy.
2. Bật **repo/CI secret and sensitive fixture scanning** và classify artifacts.
3. Cấu hình **logging metadata-only**; kiểm JDBC/Hibernate, HTTP và APM.
4. Thêm checks cho **Docker image layers, volumes và exposed local ports**.
5. Đánh giá **IDE extensions/AI tooling/cloud sync recipients**.
6. Chuẩn hóa **approved sanitized/export pipeline** trong source-controlled zone.
7. Áp **managed device requirements** cho case exception.

### 35.3. Giai đoạn C — Restricted exception và lifecycle

1. Ưu tiên **remote in-place debug** với scoped access.
2. Chỉ tạo local copy khi **synthetic không tái hiện và remote không đủ**.
3. Review **row/field/time necessity, re-identification và approval**.
4. Ghi **source→copy→recipient lineage** và hard expiry/cleanup owner.
5. Kiểm **backup/sync/AI/CI tool paths** trước truyền.
6. Tạo **safe evidence** cho validation và cleanup; phân biệt pending/verified.
7. Tập diễn tập **lost device, Git secret leak và test dump incident**.

### 35.4. Giai đoạn D — Continuous assurance

1. Reconcile **copy inventories và per-device/project approvals**.
2. Test **synthetic data quality và các bypass/sync paths**.
3. Đo **privacy compliance cùng developer productivity**.
4. Theo dõi **expired datasets, old Docker volumes, stale IDE/caches và CI artifacts** theo scope.
5. Review **new vendors, IDE/AI features, credentials, backup/restore policies**.
6. Báo cáo **verified, pending, unknown và residual copies**.
7. Dừng/đổi hướng workflow khi policy không thể đảm bảo minimization cần thiết.

### 35.5. Rollback không đồng nghĩa mở production data

Nếu synthetic seed pipeline gặp lỗi, có thể **rollback generator hoặc dùng approved remote debug**, không cho phép toàn team import raw production dump “tạm vài ngày” mà thiếu controls. Kế hoạch rollback phải có **business continuity và dữ liệu tối thiểu**.

## 36. Case study: tải database production về laptop để debug một đơn hàng

**Bối cảnh:** một nền tảng bán lẻ dùng Spring Boot, PostgreSQL, Redis, Kafka và service upload ảnh. Một bug khiến vài đơn giao hàng hiển thị trạng thái DELAYED sai. Một developer có quyền production read tạo **full PostgreSQL dump** rồi đưa vào laptop công ty để tái hiện lỗi. Dữ liệu gồm:
- Hồ sơ liên hệ khách hàng, địa chỉ giao hàng và ghi chú hỗ trợ.
- Một số dòng có **identity-document references, financial flags và secrets trong integration settings**.
- Nhiều tenants và hàng năm lịch sử.
- Bảng event/outbox, retry payloads và soft-deleted rows.

Developer import dump vào Docker volume, bật Hibernate bind logging, chụp screenshot lỗi, đưa sample SQL result vào issue tracker và nhờ AI coding assistant phân tích full stack trace. Repo không commit dump nhờ .gitignore, nhưng máy có **automatic cloud backup** và Docker volume vẫn còn sau khi container bị dừng. Vài tuần sau developer rời dự án.

### 36.1. Vấn đề theo ranh giới dữ liệu

| Ranh giới | Sai sót | Tác động |
| --- | --- | --- |
| Production → laptop | Full dump không cần | Raw PII/secrets được sao chép |
| Data inventory | Không có source/copy ledger | Không biết dữ liệu ở đâu |
| Docker | Named volume persistent | Delete SQL file không dọn DB |
| ORM logs | Bind values in console | Raw contact/order IDs ra log |
| Issue tracker | Screenshot/SQL sample thật | Người khác/indexer có quyền |
| AI assistant | Stack trace có query params | Thêm provider/copy |
| Cloud backup | Folder local được sync | Provider versions/retention unknown |
| Git | .gitignore nhưng raw file vẫn trên disk | Misplaced trust |
| Tenant access | Full multi-tenant dataset | Scope vượt bug |
| Offboarding | Dữ liệu vẫn trong volume/cache | Residual access risk |
| Soft delete | Historical deleted rows trong dump | Reuse ngoài current purpose |

### 36.2. Nguyên nhân kỹ thuật thực sự

Sau khi phân tích bằng **synthetic reproduction**, bug là một JOIN trạng thái sự kiện không có **tenant_id** trong join predicate và xử lý out-of-order events không kiểm version. Trường hợp này có thể tái hiện bằng **hai tenants giả trùng order_ref** và event timestamp khác thứ tự, không cần customer real data.

### 36.3. Kiến trúc sửa

~~~mermaid
flowchart TD
    BUG[Delivery-status bug] --> PLAN[Document task, intended behavior, fields]
    PLAN --> SYNTHETIC[Generate synthetic multi-tenant orders and events]
    SYNTHETIC --> DEV[(Ephemeral test DB/containers)]
    DEV --> TEST[Regression tests for tenant JOIN and event version]
    TEST --> SAFE[Metadata-only logs and safe screenshots]
    PLAN --> HARD{Synthetic reproduction insufficient?}
    HARD -->|Yes| REMOTE[Approved in-place restricted diagnostics]
    HARD -->|No| TEST
    REMOTE --> EXCEPTION{Need actual subset export?}
    EXCEPTION -->|No| TEST
    EXCEPTION -->|Yes, approved| PROJ[Source-side field/row projection and transform]
    PROJ --> REVIEW[Validate categories, device, recipient and expiry]
    REVIEW --> SCOPED[(Managed restricted workspace)]
    SCOPED --> CLEAN[Copy inventory + readback disposition]
    CLEAN --> EVIDENCE[Verified/pending/residual evidence]
~~~

### 36.4. Containment và remediation của bản dump cũ

1. Báo **Security/Privacy/Engineering owner** theo incident process; không tự gửi thêm raw copy để chứng minh.
2. Xác minh **các thiết bị, Docker volumes, folders, IDE history, Git, CI, ticket, AI và backup** liên quan trong phạm vi cho phép.
3. **Contain** quyền truy cập, sync/egress khi cần; không chạy script xóa vô tội vạ làm mất evidence hợp lệ.
4. Kiểm có **credential sống** trong dump/log; rotate/revoke theo owner và đánh giá usage.
5. Gỡ/hạn các bản **issue tracker/screenshot/AI** theo process đúng recipient, phân biệt ACK vs confirmed.
6. Xử lý **local DB dump/volume/log/temporary data** theo disposal procedure có kiểm chứng.
7. Đánh giá **backup versions và legal holds** trước khi quyết định xóa; ghi residual copies.
8. Thay root-cause test bằng **synthetic multi-tenant fixture**.
9. Cập nhật **DB export policy, test datasource guards, logging và developer golden path**.
10. Đưa **safe incident evidence** vào copy ledger, đặt owner và review date.

### 36.5. Báo cáo chính xác sau sự cố

Một báo cáo đáng tin có thể nêu: “Regression đã tái hiện và sửa bằng synthetic fixtures; API test không còn tải raw customer columns; local workspace và named volume trong scope đã được readback disposition; issue tracker attachment đã được hạn quyền. Cloud backup/AI provider copies được theo dõi qua yêu cầu xử lý riêng, hiện trạng còn chờ xác nhận.” Không nói **“đã xóa hoàn toàn mọi dữ liệu”** khi chưa xác minh được từng recipient/backup.

## 37. Bài tập thực hành có đáp án định hướng

### 37.1. Đề bài

Bạn xây môi trường local cho nền tảng học trực tuyến với **Spring Boot, PostgreSQL, Redis, Kafka, object storage emulator, một OCR service, một AI coding assistant** và CI runners. Các nguồn có:

- **A:** students: email, phone, date_of_birth, verified_ID_document.
- **B:** enrollments: course_ref, status, next_action.
- **C:** billing: invoice_status, payment_token, masked_card_reference.
- **D:** support tickets: free-text notes, screenshots, attachments.
- **E:** logs/events/CDC: before/after values, retry messages, DLQs.
- **F:** learning analytics: cohort statistics, model embeddings.
- **G:** secrets: dev/test/prod API credentials, private keys và auth tokens.

Một team đang dùng **full staging DB snapshot từ production**, chứa cả deleted students, để tích hợp UI; Docker Compose có persistent volume, developer gọi chatbot bằng stack trace, CI upload all test reports, một số laptop tự backup Documents lên cloud. Khi student yêu cầu xóa, team chỉ truncate local main table.

**Yêu cầu:**

1. Xác định **data categories/labels** cho A–G và các derived copies.
2. Lập **source→local tool→copy→recipient map**.
3. Thiết kế **golden synthetic seed** với multi-tenant/soft-deleted/revoked actors.
4. Viết ít nhất **10 edge cases** mà synthetic fixtures nên chứa.
5. Phân tích vì sao **staging snapshot** chưa đương nhiên là sanitized.
6. Đưa ra **query projection** cho màn hình enrollment status.
7. Giải thích vì sao **hash(email)** không tự anonymous.
8. Thiết kế **Docker/Testcontainers local DB** chỉ dùng test credentials.
9. Ngăn **test profile fallback tới production datasource**.
10. Thiết kế **safe HTTP/SQL/exception logging**.
11. Kiểm IDE, shell, clipboard, browser, screenshots và Postman histories.
12. Kiểm Git/CI/runner artifacts và scanner false negatives.
13. Phân loại **AI coding assistant workspace**, exact provider/tenant.
14. Thiết kế **restricted in-place debugging path** cho bug thật sự data-dependent.
15. Đặt yêu cầu cho **local exception approval** và source-side transform.
16. Lập kế hoạch **retention/TTL/quarantine/cleanup** cho raw/derived assets.
17. Phác họa **deletion propagation** đến Redis, Kafka, logs, OCR, vectors, backups.
18. Viết ít nhất **20 negative tests** (chọn từ test catalogue bài).
19. Thiết kế KPI: synthetic coverage, copy lineage, cleanup, utility và unknowns.
20. Viết **status report** phân biệt verified actions, pending provider copies và residual risks.

### 37.2. Đáp án định hướng

**Câu 1–4:** Phân loại theo field/category, không theo tên staging/dev. Enrollment chỉ cần **status, next action, course safe ref**; synthetic generator tạo **Unicode, invalid JSON, two tenants, revoked actors, soft-deleted students, order/message out-of-order, timeout, small-group analytics**.

**Câu 5–7:** Staging có thể chứa real PII nên cần source classification; export projection ở nguồn, không lấy full StudentEntity. SHA-256(email) có thể bị dictionary attacks và vẫn linkable; dùng controlled tokens/transform hoặc tạo synthetic data mới theo purpose.

**Câu 8–10:** Dùng test-only credentials, ephemeral database containers, no public ports, explicit datasource allowlist, fail-fast on prod host/role. Log **operation code, safe refs, outcome và timing**, không raw SQL bind values/HTTP bodies.

**Câu 11–13:** IDE caches, terminal history, browser profiles, screenshots, API clients và AI assistants có thể tạo copies bên ngoài workspace. Approval phải xét **tool account/tenant, data use/retention, cloud sync và egress**, không chỉ Git ignore.

**Câu 14–16:** Khi thật sự cần production evidence, ưu tiên **scoped remote in-place diagnostics**, rồi mới source-side transformed subset có **owner, exact rows/fields, managed device, timebox, approval, copy ledger và cleanup plan**. Không dùng general CI hoặc AI prompt cho raw evidence.

**Câu 17–20:** Deletion chỉ ở local DB không đủ: copies tồn tại trong **volumes, Redis, message retries, OCR, vector, CI, ticket, AI và backups**. Báo **verified within scope** cho các stores có readback, còn ACK/UNKNOWN cho processors chưa xác nhận; KPI có mẫu số gồm toàn bộ discovered workflows/copies.

## 38. Những hiểu lầm phổ biến

| Hiểu lầm | Vì sao không đúng | Điều nên làm |
| --- | --- | --- |
| “Dữ liệu local không ra Internet.” | IDE, backup, AI, logs, sync có thể truyền | Egress/copy inventory |
| “Laptop công ty mã hóa là đủ.” | App có quyền đọc plaintext | Source minimization và device posture |
| “Staging là test nên không có PII.” | Có thể được clone từ prod | Classify actual dataset |
| “Chỉ vài record thật là ổn.” | Một record vẫn có thể nhạy | Synthetic hoặc approved subset |
| “SELECT một row là tối thiểu.” | Có thể kéo full identity fields | Field-purpose projection |
| “Copy full dump rồi mask local là an toàn.” | Raw đã được truyền | Source-side transformation |
| “Hash email làm dữ liệu ẩn danh.” | Low entropy, linkability | Re-identification review |
| “Dùng HMAC là PUBLIC.” | Vẫn có mapping/key và linkage | Scope/TTL/key custody |
| “Synthetic do AI sinh luôn an toàn.” | Có thể memorize real rows | Data source and privacy assessment |
| “.gitignore bảo vệ file.” | File vẫn ở disk/sync/IDE | Never store raw by default |
| “Xóa Git commit là đã thu hồi secret.” | Clones/history/caches còn, token còn hiệu lực | Revoke/rotate and copy review |
| “Container down là xóa database.” | Named volume vẫn tồn tại | Volume lifecycle verification |
| “Testcontainers tự xóa mọi bản sao.” | Crash/cache/CI volumes có thể còn | Teardown/inventory |
| “DB bind params không thể bị log.” | Driver/ORM/APM có thể ghi | Actual logging tests |
| “File .env test có thể chứa prod token.” | Key vẫn truy cập production | Separate secret manager identities |
| “IDE local history là vô hại.” | Có thể giữ deleted files | Tool inventory/cleanup |
| “Chụp màn hình đã crop thì không cần kiểm.” | Background tabs/metadata còn | Synthetic or review |
| “Postman collection không phải dữ liệu.” | Token, cookie, response samples | Recipient/sync/retention |
| “Prompt AI không phải export.” | Provider có thể nhận raw data | Provider-approved routing and minimization |
| “Provider không train nên không lưu.” | Data use và retention khác | Exact settings/evidence |
| “Remote dev không tạo local copies.” | Clipboard, terminal và sync vẫn có | Boundary and download controls |
| “Một người có prod read thì được copy về.” | Export có action/purpose riêng | Restricted export authorization |
| “Mask tên/email đủ để anonymize ticket.” | Free text/rare combos có thể tái định danh | Content and linkage review |
| “Xóa file SQL là xong.” | Docker volume/WAL/backups còn | Copy-specific cleanup |
| “Truncate DB là xử lý data subject request.” | Caches/CDC/AI/providers còn | Lifecycle propagation |
| “Legal hold cho phép mọi dev truy cập.” | Preservation không cấp quyền dùng | Case-scoped restricted access |
| “Không phát hiện secret nghĩa không có secret.” | Detector có blind spots | Source controls + UNKNOWN |
| “Log raw payload để debug là bắt buộc.” | Safe diagnostics có thể đủ | Metadata-only + synthetic |
| “Không làm gì ngoài cấm mọi dữ liệu là tốt.” | Mất correctness, tăng shadow work | Safe golden path |
| “Mọi dữ liệu giả đều PUBLIC.” | Có thể chứa IP/business logic nhạy | Classify according to actual content |
| “Tắt backup là xóa backup cũ.” | Historical versions có thể tồn tại | Provider disposition/readback |
| “AI assistant chỉ đọc tracked files.” | Có thể đọc untracked/workspace paths | Explicit file/tool scope |
| “Xóa khỏi local nghĩa mọi nơi đã quên.” | Provider/cache/Git copies khác | Evidence-scoped claims |

## 39. Checklist triển khai Local developer data

- [ ] Module/project có **data owner, intended test purpose và local data policy**.
- [ ] Inventory đủ workspace, Downloads, DB, Docker, IDE, browser, terminals, caches.
- [ ] Liệt kê cả Git, CI, sync, backups, AI, vendor tools và incident attachments.
- [ ] Source dataset có **verified label/category và provenance**.
- [ ] UNKNOWN/UNSCANNABLE không được mặc định PUBLIC hoặc synthetic.
- [ ] **Synthetic-first** là default cho unit/integration/contract/demo/load tests.
- [ ] Fixtures có seed/version, multi-tenant, nullable/Unicode và edge cases.
- [ ] Không nhúng PII thật vào test defaults, snapshots, examples hoặc generated docs.
- [ ] Synthetic generators không đọc raw production data theo mặc định.
- [ ] Production-to-dev exports có **necessity review, authorization và purpose**.
- [ ] Tối ưu **source-side row/field/time projection** trước khi copy.
- [ ] Mọi transformation/masking được **review re-identification/linkability**.
- [ ] Hash/HMAC/tokenization không tự được coi anonymization.
- [ ] Dataset thật nếu cần phải có **exact approval, actor/device, expiry và cleanup owner**.
- [ ] Ưu tiên **remote restricted debugging** trước raw local export.
- [ ] Data category RESTRICTED có specialized evidence workflow, không general fixture.
- [ ] Device phù hợp managed posture trước nhận sensitive local dataset.
- [ ] Local DB test-only identity không có production privileges.
- [ ] Test profile **fail fast** nếu trỏ production host/account/instance.
- [ ] PostgreSQL/Redis/other local services không mở public port tùy tiện.
- [ ] Docker Compose/Podman/Kubernetes volumes và mounts có owner/teardown plan.
- [ ] Không COPY raw dumps/.env vào image layers/build cache.
- [ ] Testcontainers chỉ seed synthetic data; runtime artifacts/volumes được kiểm.
- [ ] Git staged/server-side scans và secret response runbook hoạt động.
- [ ] CI runners, test reports và release artifacts không giữ raw real profiles.
- [ ] IDE extension/debugger/local history được đánh giá theo file access/retention.
- [ ] Clipboard, terminal history, screenshots và browser HAR không mang raw secrets.
- [ ] API client collections/environments không sync production credentials.
- [ ] Logs không ghi raw SQL bind values, HTTP bodies, cookies, tokens hoặc entity objects.
- [ ] Heap/crash dumps được classify và xử lý restricted nếu chứa sensitive memory.
- [ ] AI coding assistant/tool scopes và exact provider/tenant/region được duyệt.
- [ ] Không đưa real customer ticket/screenshot/database dump vào prompt chung.
- [ ] Local file names và path không chứa raw personal identifiers.
- [ ] Cloud backup/sync destinations được inventory và xử lý theo category.
- [ ] BYOD/personal accounts không nhận restricted exports ngoài approval.
- [ ] Export artifacts có copy registry, recipient, retention và disposition method.
- [ ] Không xem **file delete, git rm, compose down** là verified global erasure.
- [ ] Backup restore/replay áp current deletion/label/ACL ledger.
- [ ] Data subject deletion/correction propagate tới derived local copies trong scope.
- [ ] Legal hold không mở normal developer access.
- [ ] Offboarding gồm revoke credentials, device/workspace copy review và ownership.
- [ ] Negative tests cho prod datasource fallback, wrong tenant, leaked secrets, synced dumps.
- [ ] Negative tests cho Docker residues, log bodies, AI upload, stale backups.
- [ ] Positive tests xác nhận synthetic workflow vẫn giải quyết bug/task.
- [ ] Metrics tính cả unknown/legacy/shadow workflows trong mẫu số.
- [ ] KPI báo riêng **verified cleanup, pending, residual/unknown**.
- [ ] Review khi thêm schema field, new tool/provider/backup/CI runner hoặc môi trường.
- [ ] Exceptions có owner/approver, expiry, exact purpose và verification evidence.
- [ ] Không tuyên bố mọi copy đã xóa khi external/provider evidence chưa đầy đủ.

## 40. Tổng kết: developer productivity không cần raw production data theo mặc định

**Local developer data** là một phần của data lifecycle. Dữ liệu có thể bắt đầu từ một task debug nhỏ nhưng lan sang **workspace, Docker, DB WAL, IDE history, terminal, Git/CI, logs, screenshots, AI tools, cloud sync và backup**. Vì vậy bảo vệ môi trường phát triển đòi hỏi **inventory, classification/category, purpose, source-side minimization, managed device, approved recipients, retention và cleanup evidence** — không chỉ encryption ổ đĩa hay một file .gitignore.

Một chiến lược tốt xây **golden synthetic data path** để developer vẫn test được schema, Unicode, edge cases, concurrency, multi-tenancy và performance. Khi synthetic không đủ, ưu tiên **remote in-place restricted diagnostics**; chỉ sao chép subset thật sau khi có **owner approval, exact fields/rows, source-side transformation, linkability review, timebox và copy inventory**. Mọi khoản ngoại lệ phải có **cách kết thúc và giới hạn quyền** ngay từ lúc phát hành.

**Ghi nhớ:** **Không tải raw production data về laptop chỉ vì công cụ local giúp debug nhanh hơn.** Hãy **tạo dữ liệu synthetic đủ chất lượng, tối thiểu hóa tại nguồn, phân loại mọi bản sao và kiểm soát người nhận/công cụ**. Với dữ liệu thật đã được phép xử lý, phải **bảo vệ cả IDE, logs, Git, CI, Docker volumes, AI prompts, cache, backup và offboarding**, rồi xác minh disposition **theo từng bề mặt có bằng chứng**. Việc không còn thấy một file không đồng nghĩa dữ liệu đã bị xóa khỏi mọi nơi.

