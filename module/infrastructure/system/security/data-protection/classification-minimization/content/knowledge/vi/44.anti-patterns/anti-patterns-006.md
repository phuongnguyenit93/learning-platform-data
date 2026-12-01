# Copy production vào test

## Mục tiêu học tập

Sau khi học bài **Copy production vào test**, người học có thể:

- Nhận diện việc sao chép dữ liệu thật từ môi trường **production** sang **test, staging, QA, development, CI, laptop, demo hoặc môi trường của nhà cung cấp** là một **anti-pattern** phổ biến trong bảo vệ dữ liệu; giải thích vì sao “test không phải production” không làm mất tính nhạy cảm của bản sao.
- Phân biệt **synthetic data, generated fixtures, reference data, masked production-derived data, pseudonymized data, tokenized data, anonymized data, subset và production replica**; không tự nhận định việc xóa tên/email, hash hoặc đổi database name đủ để ẩn danh.
- Phân tích bề mặt rủi ro phát sinh tại **database dumps, object exports, CI artifacts, logs, monitoring, backups/snapshots, developer endpoints, Git, SaaS testing platforms, AI model/tools và các đường kết nối ngược production**.
- Thiết kế chiến lược **synthetic-first** tạo dữ liệu giả nhưng vẫn kiểm thử được schema, foreign key, tenant boundaries, pagination, sự kiện, concurrency, retention, masking và access control.
- Lập **test-data inventory/provenance/lineage**: nguồn gốc dữ liệu, owner, mục đích, data classes, copy locations, người nhận, thời gian sống, deletion/cleanup và evidence.
- Phân biệt **môi trường giống production về cấu hình và quy mô** với **môi trường chứa dữ liệu production thật**; dùng synthetic workloads, seeded datasets và replay metadata an toàn khi có thể.
- Mô tả **ngoại lệ hiếm khi cần sử dụng production-derived data**: chứng minh necessity, đánh giá privacy/legal, risk acceptance theo thẩm quyền, giới hạn trường/record, bảo vệ trước khi xuất, isolated environment, kiểm tra tái nhận diện, expiration, audit và cleanup.
- Viết ví dụ **YAML, SQL, Java/Spring Boot, JSON, Mermaid** để thể hiện policy gate, deterministic fixture generation, tenant isolation, safe audit và kiểm tra data lineage; hiểu vì sao các ví dụ không tự tạo cơ chế ẩn danh đã được chứng nhận.
- Xây dựng kiểm soát phòng ngừa/phát hiện/khắc phục với **DLP, IAM/ABAC, encryption/KMS, egress, secret scanning, CI/CD rules, device management và retention** mà không dùng scanner không phát hiện PII làm chứng nhận dữ liệu an toàn.
- Điều tra và xử lý tình huống **production dump đã xuất hiện trong test**: ngăn phát tán, xác định copy graph, assess access, preserve bounded evidence, revoke grants, erase/expire copies đúng authority và ngăn tái diễn.
- Áp dụng **threat model, case study, bài thực hành, ma trận kiểm thử, metrics, risk register và checklist** để đánh giá test-data governance theo evidence thay vì theo tên file `sanitized.sql`.

Bài thuộc chương **Anti-pattern** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Toàn module hướng tới **kiểm kê và phân loại dữ liệu, giảm thu thập/chia sẻ không cần thiết, masking, retention, deletion và bảo vệ các bản sao, logs, dữ liệu kiểm thử trong toàn bộ vòng đời**. Việc copy nguyên production vào test là một bài học điển hình vì nó **tạo thêm bản sao nhạy cảm cho một mục đích khác**, thường ở môi trường có chính sách truy cập, giám sát và thời hạn lưu trữ yếu hơn.

> **Phạm vi:** Những ví dụ và ngưỡng được đưa ra để học kiến trúc/quản trị kỹ thuật, không phải một lời khuyên pháp lý chung hay tiêu chuẩn chứng nhận ẩn danh. Quy định pháp luật, hợp đồng, nghĩa vụ quyền chủ thể, thời hạn lưu trữ và thẩm quyền chấp nhận ngoại lệ phải được xác nhận theo ngữ cảnh. **Không dùng dữ liệu người thật, tài khoản production hoặc token thật khi thực hành bài này.**

## 1. Anti-pattern “Copy production vào test” là gì?

Đây là cách lấy **dữ liệu đang được hệ thống thực sử dụng** rồi sao chép sang một nơi không phải production để test tính năng, dò lỗi, phát triển, demo, load-test, đào tạo mô hình, benchmark hoặc dựng lại sự cố.

Ví dụ:

```text
Production PostgreSQL (real customer data)
    |
    | pg_dump / snapshot / ETL export / replication
    v
Shared staging or developer database
    |
    +--> QA automation and CI jobs
    +--> Debug logs / screenshots / support tickets
    +--> Backup snapshots and object versions
    +--> Developer laptop / local archive
    +--> SaaS bug reproduction or AI assistant
```

**Anti-pattern cốt lõi** không phải ở hành động copy về mặt kỹ thuật, mà ở việc **copy nội dung nhạy cảm quá mức cần thiết sang trust boundary khác, không có mục đích và kiểm soát tương xứng**, từ đó tạo thêm quyền truy cập và data lifecycle không được quản lý.

### 1.1. Vì sao đội kỹ thuật hay làm?

- Muốn tái hiện lỗi production “chỉ xuất hiện trên data thật”.
- Không đủ fixtures cho các quan hệ phức tạp, bảng nhiều dòng.
- Cần kiểm thử performance với khối lượng tương tự production.
- Dữ liệu schema thay đổi nhanh, generator lạc hậu.
- Dựng demo nhanh từ backup đã có.
- Thấy staging là môi trường nội bộ nên tưởng an toàn.
- Muốn có lịch sử giao dịch/user behavior có phân phối thực.
- Vendor yêu cầu “gửi database để họ debug”.
- Cần test migration/recovery và tận dụng snapshot.
- Cho rằng dữ liệu đã mã hóa ở disk hoặc “xóa email” là vô hại.

Mỗi lý do có thể phản ánh nhu cầu test có thật, nhưng **nhu cầu kiểm thử không mặc nhiên tạo quyền xử lý bản sao production**.

### 1.2. Sự nguy hiểm của tên môi trường

Các tên `dev`, `test`, `qa`, `sandbox`, `staging`, `demo`, `preprod` không quyết định data class. Database `staging_customers` chứa người thật vẫn có thể chứa **personal data, financial references, credentials, business confidential notes** và phải có controls tương xứng.

### 1.3. Copy vô hình

Một file dump bị xóa khỏi thư mục làm việc có thể vẫn có trong:
- Git history, backup, filesystem snapshot.
- CI artifact archive và pipeline logs.
- Cloud object versions và replicas.
- Team-shared chat/ticket attachments.
- Laptop sync/backup.
- Container volume images.
- Data warehouse materialized views.
- Vendor support cache.
- Model prompt/history/embedding stores.

“Xóa file local” không có nghĩa mọi copy đã được xóa.

### 1.4. Điều đúng cần đo

Bài toán bảo vệ dữ liệu hỏi: **Với mục đích test cụ thể, dữ liệu tối thiểu nào là đủ? Ai được phép dùng, ở đâu, trong bao lâu? Làm sao kiểm chứng không có raw production data trong test?**

## 2. Threat model: trust boundary production → non-production

### 2.1. Sơ đồ rủi ro

```mermaid
flowchart TD
    P[(Production data store)] --> X[Export / snapshot / CDC / script]
    X --> S[Staging dump and object store]
    S --> T[(Test DB and replicas)]
    S --> C[CI artifacts and logs]
    T --> D[Developer laptop / shared QA]
    T --> V[Third-party testing SaaS]
    T --> A[AI prompt / vector / debug output]
    T --> B[Backup and DR]
    U[Broader test IAM / lower monitoring] -.-> T
    W[Shortcuts: default PUBLIC labels] -.-> S
    Z[Security/data owner review] -.-> X
    Z -.-> S
    Z -.-> T
```

Một lần sao chép có thể tạo **nhiều nhánh**. Các nhánh không nhất thiết đều đã xảy ra; cần data flow + provenance/evidence để phân biệt known copies và suspected copies.

### 2.2. Tác nhân và đường truy cập

- Developers/QA/test automation có quyền rộng hơn production.
- CI/CD service accounts và build runners.
- Cloud storage operators, backup admins và KMS key grantees.
- Contractor/vendor debugging or support.
- Observability/SIEM processors.
- Internal data analysts, demo viewers, interns.
- Compromised endpoints/credentials.
- AI agents với tool/file/SQL access.
- External attacker lợi dụng public bucket, weak ACL hoặc laptop mất thiết bị.

Không mặc định các đối tượng này gây hại; vấn đề là **capability và exposure** tăng khi trust boundary bị mở.

### 2.3. Khác biệt bảo vệ giữa các môi trường

| Control | Production thường được kiểm | Test dễ bị bỏ sót |
|---|---|---|
| Access | Change/approval/least privilege | Shared accounts, permanent developer access |
| Authentication | MFA/SSO/role lifecycle | Stale local passwords/keys |
| Network | Segmented ingress/egress | Public IP, broad VPN, outbound SaaS |
| Encryption/KMS | Managed keys/grants | Untracked export files and backup keys |
| Logging | Audited access paths | Debug mode logs raw objects |
| Retention | Defined policy | Test DB sống nhiều năm |
| Backups | Scoped vault/DR | Automatic snapshots unknown |
| Data classification | Catalog labels | Table renamed `test_users` |
| Incident | SOC coverage | Scanner/log collector disabled |
| Vendor access | Processing agreements/review | Ad hoc upload to troubleshooting portal |
| Device control | Server hardening | Laptop sync/downloads |
| Deletion | Lifecycle and subject requests | Copy not in deletion graph |

Không phải production luôn tốt, test luôn xấu; bảng nhấn mạnh rằng **risk cần đánh giá theo controls thực**.

### 2.4. Đường kết nối ngược production

Test environment dùng real API keys/webhook endpoints/email/SMS recipients có thể:
- Gửi email/SMS tới khách thật.
- Tạo giao dịch hoặc gọi provider thật.
- Đọc/ghi production do secret bị copy.
- Đẩy test events vào prod analytics.
- Truyền raw test payload tới third-party production service.

**Tách network, credentials, recipients và egress** là một phần của test data governance, không chỉ thay nội dung dữ liệu.

### 2.5. Blast radius

Một production dump chứa 1 triệu records nhưng test chỉ cần 5 synthetic accounts nghĩa là copy làm **phạm vi lộ dữ liệu tiềm năng tăng nhiều lần** mà không đem lại lợi ích tương xứng. Không cần có breach để nhận diện overcollection.

## 3. Các biến thể copy production vào test

### 3.1. Full database dump

`pg_dump`, snapshot/restore, cloud DB clone hoặc export toàn schema có thể chứa dữ liệu khách hàng, audit/security metadata và credentials. Đây là tình huống dễ bỏ qua tính **row/field minimization** nhất.

### 3.2. Partial dump không bảo đảm an toàn

Chọn 100 rows theo random sampling vẫn là dữ liệu thật. “Chỉ 100 bản ghi” không thay requirements cho personal/financial data, có thể còn tăng uniqueness nếu chứa extreme edge cases.

### 3.3. Production replica dùng làm integration test

Read replica vẫn là **production data** nếu chứa live records. Mở quyền QA/CI đọc replica có thể thay đổi trust boundary ngay cả khi replica read-only.

### 3.4. Export CSV/JSON để debug

Một file `orders_bug.csv` gửi qua email/chat/ticket có thể tạo thêm bản sao ở provider và thiết bị người nhận. Log file names và signed URLs đôi khi tự chứa identity/capabilities.

### 3.5. Snapshot cho performance test

Một DB snapshot thật chứa dữ liệu không cần thiết cho đo throughput. Phần lớn performance scenarios có thể mô hình bằng **synthetic distribution, sampled aggregate statistics không định danh và scale generator**, trong khi production-like load không đồng nghĩa content phải thật.

### 3.6. Production records để làm AI evaluation

Prompt logs, RAG corpus hoặc evaluation dataset lấy từ production có thể tạo data-processing purpose/recipient mới và nguy cơ memorization/inference. Tránh “lấy vài ticket thật làm prompt examples” mà không có review.

### 3.7. Dữ liệu sản xuất bị biến thành fixture

Một JSON payload của khách thật đưa vào `src/test/resources`, snapshot test, recorded HTTP cassette, screenshot hay Postman collection là production-derived copy, dù nằm trong source code repository.

## 4. Bản đồ vòng đời copy và test environments

### 4.1. Gắn nhãn cả đường copy

```text
PRODUCTION_SOURCE
 -> EXPORT_REQUEST
 -> EXTRACT_BUFFER
 -> RESTRICTED_LANDING
 -> TRANSFORM / DEIDENTIFICATION / SYNTHETIC_GENERATION
 -> QA_TARGET
 -> CI_ARTIFACT / LOG / BACKUP / VENDOR
 -> RETENTION_EXPIRE / DELETE / RESTORE_RECONCILE
```

Mỗi **data-bearing node** có thể cần owner, classification, purpose, IAM, location, retention và copy inventory. Một pipeline có nhãn `SANITIZED_OUTPUT` không tự làm landing/raw buffer vô hại.

### 4.2. Danh mục môi trường cần xét

- Local developer workstation.
- Shared dev/test/staging/preproduction.
- Ephemeral pull-request environments.
- CI runners, build caches, artifact registries.
- Integration test vendor sandboxes.
- Performance and resilience test clusters.
- Training/demo environments.
- Disaster recovery rehearsal.
- Data science notebooks and GPU jobs.
- AI prompts, vector stores, evaluation systems.
- Cloud storage/object versions and backups.
- Remote contractor workspaces.

### 4.3. Có thể quản trị ephemeral ở workflow level

Một CI job tạo database 5 phút không nhất thiết đăng ký thủ công từng object như production asset. Nhưng phải quản trị **pipeline/template, source provenance, allowed data classes, ephemeral resource permissions, TTL, artifacts và cleanup**. Tạm thời không có nghĩa không cần governance.

### 4.4. Label propagation

Một source RESTRICTED export tới test DB sẽ vẫn là dữ liệu cần protection tương ứng cho đến khi có **đánh giá de-identification/anonymization có căn cứ**. Việc đổi tên `prod` thành `sandbox` không phải classification transform.

### 4.5. Retention clock

Nếu source record đã gần hết retention, snapshot sang test không được tự “sống thêm 2 năm từ ngày restore” không có purpose/policy. Data lifecycle phải nhận biết source event time, legal hold/exception và các bản sao.

### 4.6. Subject rights và deletion copies

Khi production record cần xóa/hiệu chỉnh, test copy có thật cũng có thể thuộc deletion/correction scope; không để data deletion chỉ chạm source DB. Backup/immutable copy có restore reconciliation/expiry constraints riêng.

## 5. Classification và purpose khi dữ liệu được sao chép

### 5.1. Các chiều phải tách biệt

| Thuộc tính | Ví dụ | Tại sao phải kiểm |
|---|---|---|
| Sensitivity | INTERNAL / CONFIDENTIAL / RESTRICTED | Security baseline |
| Data category | Personal, health, financial, credential, behavior | Nghĩa vụ/risk đặc thù |
| Purpose | Production service / defect repro / performance | Purpose change |
| Recipient | QA team / vendor / AI provider | Processing recipient |
| Tenant/subject | Tenant A / cohort / employee | Segregation, rights |
| Location | Production region / laptop / SaaS | Transfer/residency |
| Retention | Source event time, test TTL | Không giữ vô hạn |
| Provenance | Real / derived / generated | Linkability/identifiability |
| Copy lineage | Dump → CI → backup → vendor | Deletion/incident scope |
| Confidence | Verified / unknown / stale | Không self-certify |

### 5.2. Một nhãn “internal” không làm mất PII

Dữ liệu cá nhân chỉ lưu nội bộ vẫn có thể cần protections và purpose limitations. Không đổi `PERSONAL_CONTACT` sang `INTERNAL` rồi xem là đã bỏ tính cá nhân.

### 5.3. Data minimization ngay cả khi được phép xử lý

Nếu test bug ở pagination, cần IDs giả và vài rows. Nếu test rounding/currency, cần synthetic financial amounts. Nếu test masking, cần fake classified markers. **Không lấy toàn bộ người dùng** vì một scenario cụ thể.

### 5.4. Tên trường không nói hết nội dung

Một field `notes TEXT` có thể chứa credentials, health information, addresses, bank details hoặc free-form personal data. Chỉ masking các cột `email`/`phone` không bảo đảm dataset không còn identifiable.

### 5.5. Metadata có thể định danh

Object paths, filename, CI job arguments, DB constraint error, image EXIF, HTTP headers và trace attributes có thể chứa identity hoặc token. Test data policy cần bao phủ **content và metadata**.

### 5.6. Không ép scanner phát hiện tuyệt đối

PII scanner có false negatives (trường tự do, alias, encoding) và false positives. “Scanner không thấy email/phone” là một evidence hẹp, không phải chứng nhận toàn dataset anonymous. Ghi methods, coverage, unknowns và validation riêng.

## 6. Vì sao test data thật thường không cần thiết?

### 6.1. Chia nhỏ nhu cầu theo mục tiêu

| Test objective | Dữ liệu cần | Giải pháp ưu tiên |
|---|---|---|
| Unit test | Vài values + boundary cases | Handcrafted synthetic fixtures |
| API authorization | Two tenants, assigned objects | Synthetic identity graph |
| Foreign-key integrity | Deterministic relational graph | Seeded factory |
| Search/query | Vocabulary/locale/length distributions | Synthetic corpora |
| Performance | Row counts, skew, selectivity | Synthetic scaled generator |
| Data migration | Schema/transform/CDC edge cases | Synthetic source→target pairs |
| Observability | Fake tokens/PII sentinel | Isolated synthetic markers |
| Security DLP | Synthetic classified patterns | Non-real canary values |
| Retention/deletion | Controlled dates + simulated legal holds | Synthetic lifecycle dataset |
| AI evaluation | Controlled prompts, policy scenarios | Synthetic tasks and generated contexts |
| UI/demo | Fake customers/orders | Approved demo fixtures |
| DR tooling | Empty/synthetic snapshot with same controls | Isolated rehearsal |

### 6.2. Production-like ≠ production-derived

Production-like test nên tái hiện:
- Schema/table indexes/constraints.
- Data cardinality, null rates, skew.
- Request distributions and concurrency.
- Tenant isolation and roles.
- Service dependencies.
- Time/locale/currency formats.
- Failure/retry/CDC/delete patterns.

Không nhất thiết phải giữ **nội dung khách hàng thật** để tái hiện những đặc tính này.

### 6.3. Trade-off cần đánh giá

Synthetic data có thể không đại diện đầy đủ:
- Rare format và long-tail text.
- Unusual graph relationships.
- Real distribution skew.
- Query optimizer edge cases.
- Data quality defects.

Cách giải quyết tốt là **cải tiến fixture factory, fuzz/property-based tests, de-identified aggregate statistics, differential testing với controlled environments** trước khi cân nhắc dùng bất cứ production-derived data nào.

### 6.4. Không dùng “test realism” làm miễn trừ

Một yêu cầu “để test giống production” phải chuyển thành **test assertion cụ thể**: muốn kiểm gì? Cần fields/rows nào? Có cách tạo synthetic tương đương không? Nếu không thể, ai có thẩm quyền review và điều kiện bảo vệ là gì?

## 7. Synthetic-first: kiến trúc tạo dữ liệu an toàn

### 7.1. Dùng data factory thay dump

Một generator nhận:
- Schema/data contract version.
- Random seed để tái lập.
- Tenants/subjects count.
- Allowed categories.
- Constraints/relationships.
- Distributions (non-identifying).
- Edge case profiles.
- Stable event timestamps.
- Synthetic marker/fixture version.

Sau đó sinh dữ liệu không phụ thuộc records của người dùng thật.

### 7.2. Minh họa kiến trúc

```mermaid
flowchart TD
    A[Approved schema and domain constraints] --> D[Seeded synthetic data factory]
    B[Non-identifying aggregate statistics] --> D
    C[Handwritten edge-case scenarios] --> D
    D --> E[Synthetic relational datasets]
    E --> F[Unit / integration tests]
    E --> G[Load and performance test]
    E --> H[Security/tenant/retention tests]
    I[Static policy: no production provenance] --> D
    J[CI gates and artifact TTL] --> F
    J --> G
    J --> H
    K[Safe test metrics and finding refs] -.-> J
```

Đây là **thiết kế**; generator vẫn cần kiểm không vô tình lấy real secrets/raw sample trong templates.

### 7.3. Đặc tính tốt của fixture

- Deterministic: cùng seed và schema tạo kết quả có thể so sánh.
- Isolated: không gọi production/customer APIs.
- Referentially valid: foreign key, cascading delete, membership.
- Representative enough: null/skew/length/rare-case distributions.
- Explicitly fake: email/domain/phone/identity synthetic theo scope test.
- Minimal: chỉ cần data cho assertions.
- Time-bound: self-cleaning và TTL.
- Tagged and auditable: metadata provenance `SYNTHETIC_GENERATED`.
- Versioned: changes reviewed with schema migration.
- Bounded: tránh duplicate real-like sensitive identifiers vô tình.

### 7.4. Dùng domain dành riêng cho ví dụ

Có thể dùng `example.com`, `example.org`, `example.net` cho email giả, opaque `TEST-CUSTOMER-0001` và IDs synthetic. Với số điện thoại, dùng test ranges được phép theo vùng hoặc strings giả **không gửi tới SMS/voice provider thật**. Tên người dùng trong fixtures chỉ là hư cấu, không lấy từ production.

### 7.5. Synthetic data không nên đi tới production

Có thể gắn synthetic provenance và disable real customer communications/payment/provider calls. Nhưng **chỉ gắn tag không ngăn gửi email**; cần network egress, dummy credentials, recipient allowlist và integration tests.

## 8. Integrity và quan hệ dữ liệu tổng hợp

### 8.1. Test không cần identity thật để giữ FK

Ví dụ model:
- Tenant.
- Customer.
- Order.
- Shipment.
- SupportCase.
- PaymentAttempt (fake token, không real card).
- AuditEvent.
- DeletionRequest.

Mỗi entity có ID synthetic; mapped relationships có ràng buộc như hệ thật.

### 8.2. Graph constraints

```text
Tenant(TEST-A) ── Customers(A-01..A-n)
              └── Orders(A-O-01..)
                       ├── Shipments(A-S-01..)
                       ├── SupportCases(A-C-01..)
                       └── FakePaymentAttempts(A-P-01..)

Tenant(TEST-B) ── Customers(B-01..B-n)
              └── Orders(B-O-01..)
                       └── Shipments(B-S-01..)
```

Mỗi query/action phải kiểm **tenant, object assignment và role**, không chỉ matching IDs.

### 8.3. Kịch bản multi-tenant thực dụng

Tạo local order ID `42` ở cả Tenant A và B. Nếu query quên điều kiện tenant, test phải phát hiện. Dùng **same local ID, different tenant context**, không cần sao chép đơn hàng người thật.

### 8.4. Cardinality và skew

Để test performance, sinh:
- Tenant lớn và tenant nhỏ.
- Orders không có shipments.
- Orders có nhiều shipment attempts.
- Users không activity.
- Text lengths cực ngắn/dài.
- Hot partitions, skewed timestamps.
- Burst traffic.
- Null vs empty string.
- Missing/duplicate event cases.

Dùng distributions tổng hợp được review; tránh lấy một bảng production events có direct identifiers chỉ để sinh skew.

### 8.5. Time và deterministic replay

Dùng fixed test clock và synthetic event sequence để kiểm retention, expiry, retry, out-of-order updates, deleted-after-backup restore. Không hardcode ngày “today” trong expected result khiến test flake.

### 8.6. Referential integrity không phải privacy guarantee

Một pseudonymization pipeline có thể giữ FK rất tốt nhưng vẫn cho re-identify qua unique location/time/order patterns. “Foreign keys valid” là test quality, không là chứng nhận anonymous.

## 9. Edge cases và property-based testing không dùng records thật

### 9.1. Boundary/negative fixtures

Tạo:
- Empty/blank/missing fields.
- Unicode/normalization variants.
- Long strings, separators, JSON escaping.
- Sensitive-looking fake patterns.
- Nested/recursive JSON and unknown keys.
- Dates across timezones/daylight shifts.
- Currency precision/overflow.
- Multi-tenant ownership mismatches.
- Deletion/replay events and stale approvals.
- Signed URL placeholders **không còn hiệu lực**.
- Mock JWT token string không là credential thật.
- Mixed classification fields for masking/serialization.

### 9.2. Property-based invariants

Thay “dùng 10 customer rows thật”, kiểm:
- Không actor của Tenant A xem B.
- Export không chứa forbidden fields.
- Mọi output có approved purpose/recipient.
- Xóa subject không hồi sinh qua replay.
- Không raw fake-secret marker trong logs.
- Mọi generated order có valid owner/tenant.
- Source schema change không auto-bypass classification gate.

### 9.3. Differential testing an toàn

So sánh code cũ/mới **trên cùng synthetic inputs**, kiểm invariants. Nếu cần thống kê hành vi real để hiệu chỉnh generator, dùng **approved aggregated non-identifying metrics** và review re-identification risks; không tải raw production rows lên laptop để diff.

### 9.4. Test localization không cần người thật

Tạo tên/địa chỉ giả được kiểm soát, có Unicode, dấu tiếng Việt, nhiều script, long input và normalization; tránh copy danh sách khách hàng “vì dữ liệu tiếng Việt thực tế”.

### 9.5. Load test không được gửi SMS/charge thật

Các synthetic orders vẫn có thể kích hoạt external APIs. Test setup phải có dummy endpoints, fake payment tokens, sandbox credentials và egress deny/allowlist. Provenance fake không đủ nếu side effects thật.

## 10. Lựa chọn phương án dữ liệu theo rủi ro

### 10.1. Bảng lựa chọn

| Phương án | Giá trị kiểm thử | Rủi ro nhận diện/copy | Nên áp dụng khi |
|---|---|---|---|
| Handcrafted synthetic fixtures | Cao cho unit/security cases | Thấp nếu không dùng real values | Phần lớn unit/integration |
| Generated synthetic relational data | Cao cho scale/schema/FK | Phụ thuộc generator | Load/functional testing |
| Synthetic data dựa thống kê tổng hợp | Có phân phối gần thật hơn | Statistics có thể leak nếu granular | Performance/analytics with review |
| Safe public/reference datasets | Hữu ích cho thuật toán | Xem license/data category trước | Không cần company data |
| Explicit mock/service virtualization | Cao cho API behavior | Không cần real customer rows | Cross-service tests |
| Approved anonymized dataset | Có thể hữu ích cho quality edge cases | Residual re-identification tùy assessment | Case đặc biệt, có evidence |
| Pseudonymized production-derived subset | Có tình huống rất cụ thể | Thường vẫn linkable/personal | Chỉ ngoại lệ có kiểm soát |
| Raw/full production dump | High fidelity nhưng blast radius lớn | Rất cao, sao chép không cần thiết | Tránh, không là default test path |

### 10.2. Thứ tự ưu tiên

1. Handwritten synthetic case.
2. Generated deterministic synthetic corpus.
3. Domain-safe public/reference data được phép sử dụng.
4. Test virtualization/mocks/contract tests.
5. Statistical synthetic generation sau privacy/utility review.
6. **Ngoại lệ** dùng production-derived output đã review và bảo vệ.
7. Raw production copy là anti-pattern cần ngăn chặn, không là giải pháp mặc định.

### 10.3. Phân biệt đối tượng thử nghiệm và nguồn dữ liệu

Một environment “production-like” có thể tạo từ IaC và synthetic data; một “replica of production” chứa data thật. Không đưa replica vào mục `synthetic environment` chỉ vì dùng tài khoản cloud tên `sandbox`.

### 10.4. Chi phí và hiệu quả

Viết generator có chi phí ban đầu, nhưng giúp **reproducibility, security regression, predictable cleanup, test independence** và giảm chi phí incident/retention. Đánh giá dựa total lifecycle chứ không chỉ thời gian tạo dump.

### 10.5. Khi lời giải thông thường chưa đủ

Hỏi cụ thể “production defect nào không thể dựng bằng synthetic?”, “field/records tối thiểu là gì?”, “có thể tái hiện cấu trúc thay vì nội dung?”, “có thể debug trong production bằng safe metrics mà không export?”, rồi mới mở exception review.

## 11. Masking và pseudonymization không đồng nghĩa ẩn danh

### 11.1. Static data masking

Một pipeline thay name/email/phone bằng giá trị giả trong bản sao. Điều này có thể giảm exposure, nhưng phải xác định:
- Fields/nested JSON/unstructured text đã được phát hiện đầy đủ?
- Có giữ tương quan identities qua bảng?
- Có còn birth date, location, occupation, rare purchases, identifiers?
- Mapping secrets có còn giữ ở môi trường cùng người truy cập?
- Có file/raw buffer/log trước bước masking?
- Output có kiểm residual linkability với datasets khác?

**Static masking** là tên kỹ thuật, không phải bằng chứng không còn personal data.

### 11.2. Dynamic masking

Một production-derived database vẫn chứa full names/phones nhưng UI/query runtime che cho một nhóm user. Dữ liệu gốc chưa mất; admin, backup reader, CTAS/export path, ETL connector hoặc privileged role có thể lấy plaintext. Đây không phải cách biến **raw test database thành synthetic**.

### 11.3. Pseudonymization

Thay `customer_id` bằng token có thể giúp giảm exposed direct IDs. Nhưng nếu hệ còn mapping hoặc các thuộc tính có thể link:
- Pseudonymized record có thể vẫn liên quan đến cá nhân.
- Reversibility qua mapping key hoặc dictionary attack.
- Temporal/location/purchase patterns có thể rất đặc trưng.
- Reuse token qua tests có thể cho longitudinal profiling.
- Vendor nhận stable token có thể join external data.

### 11.4. Hashing và salt

Hash trực tiếp email/số điện thoại có entropy thấp không đủ tránh dictionary attacks. HMAC với secret có quản lý tốt có thể giảm khả năng dò tùy use case, nhưng:
- HMAC output có thể vẫn linkable trong scope.
- Key access/reuse/rotation là vấn đề.
- Nhiều source fields khác vẫn định danh.
- Với test không cần link real identities, tốt hơn tạo **synthetic identifiers** mới.

Không viết `SHA256(email) = anonymized` vào policy.

### 11.5. Tokenization theo tenant

Nếu cần test quan hệ, tạo synthetic token **per test tenant/job** thay vì reuse deterministic tokens từ production. Tránh output IDs có thể dùng để query production APIs.

### 11.6. Data category và provenance vẫn cần giữ

Một production-derived subset sau masking vẫn phải có provenance và data class/risk assessment. Không tự gắn `data_origin=SYNTHETIC`; đó là **sai thông tin governance**.

## 12. Đánh giá anonymization và re-identification risk

### 12.1. Anonymized là kết luận dựa assessment

Một tập dữ liệu có thể bị coi đã ẩn danh chỉ khi việc nhận diện lại không còn khả thi theo tiêu chí áp dụng và context đánh giá, có bằng chứng về adversary knowledge, auxiliary data, transforms và release setting. Pháp lý có ngưỡng khác nhau theo luật; không có một rule regex đủ mọi trường hợp.

### 12.2. Ba dạng risk thường xét

1. **Singling out:** Có thể xác định một record đặc trưng không?
2. **Linkability:** Có thể nối nhiều records/datasets về một người?
3. **Inference:** Có thể suy ra thông tin nhạy cảm từ tổ hợp thuộc tính?

Một masked email nhưng giữ chính xác timestamp, GPS và rare condition có thể vẫn cho phép tái nhận diện.

### 12.3. Quasi-identifiers

| Thuộc tính | Tại sao có thể rủi ro |
|---|---|
| Exact birth date | Kết hợp địa phương/giới tính có thể đặc trưng |
| Fine GPS | Nhà/cơ quan làm việc |
| Rare item/treatment | Dễ đối chiếu công khai |
| Small employer/team | Cohort ít người |
| Transaction timestamps | Có thể đối chiếu hóa đơn/sự kiện |
| Unique device identifiers | Có thể track hoặc join |
| Free-text notes | Tên, số hợp đồng, bất ngờ chứa secrets |
| Image/document metadata | EXIF, author, tên file |
| Network/IP patterns | Location/identity inference |
| Cross-platform stable token | Linkability dù không có tên |

### 12.4. K-anonymity, l-diversity và differential privacy

Các kỹ thuật thống kê có thể là công cụ nhưng không mang bảo đảm toàn diện:
- **k-anonymity:** Kích thước nhóm theo quasi-identifiers; không ngăn mọi inference hay auxiliary knowledge.
- **l-diversity/t-closeness:** Bổ sung xét phân phối sensitive attributes; vẫn cần assumptions và proper implementation.
- **Differential privacy:** Có privacy budget/noise và guarantee trong cơ chế cụ thể; không phải gắn nhãn “DP” lên dữ liệu rồi xong.
- **Suppression/generalization:** Có thể giảm utility hoặc tạo small-cell leaks khi kết hợp nhiều reports.

Không tự đưa một con số k hoặc epsilon làm standard universal cho mọi dataset.

### 12.5. Utility–privacy trade-off

Khi hạ mức chi tiết của tuổi/vị trí, test có thể không còn tái hiện được bug. Tách **test property** cần thiết (ví dụ edge dates, timezone conversion) và **real identity** không cần. Sinh synthetic edge case để giải quyết utility thay vì giữ raw data.

### 12.6. Human review và evidence

Nếu tổ chức phải dùng anonymized production-derived dataset cho mục đích được duyệt, cần một **documented re-identification assessment**, output tests, independent challenge theo risk, owner/authority, known limitations, data recipients và expiry. Không công bố “anonymous” vì tên pipeline là `anonymize-v2`.

## 13. Kiến trúc test-data provisioning an toàn

### 13.1. Chiến lược mặc định

```mermaid
flowchart TD
    A[QA or developer test request] --> B[Approved test scenario contract]
    B --> C{Can synthetic generator satisfy assertions?}
    C -->|Yes| D[Generate synthetic data in isolated environment]
    C -->|No| E[Evaluate alternate mocks/stats/controlled traces]
    E --> F{Need production-derived content substantiated?}
    F -->|No| D
    F -->|Yes| G[Exception review with data owner/security/privacy]
    G --> H{Authorized and scoped?}
    H -->|No| I[Reject and redesign test]
    H -->|Yes| J[Approved minimal transform in restricted boundary]
    J --> K[Assess re-identification and inspect output]
    K --> L{Release gate passes?}
    L -->|No| I
    L -->|Yes| M[Isolated short-lived test copy]
    D --> M
    M --> N[Run tests + safe metadata audit]
    N --> O[Copy cleanup and verification]
```

### 13.2. Data contract cho mỗi test job

Nên mô tả:
- Purpose/test assertions, required entities/fields.
- Synthetic scenario ref hoặc approved source scope.
- Environment, tenant, recipient, region.
- Test data origin/provenance.
- Data class and de-identification method nếu có.
- Access actor/workload, network/egress.
- Retention and cleanup deadline.
- Backup/artifact/CI/log handling.
- Output restrictions, IAM and evidence.
- Review/exception approver, policy version.

### 13.3. Mặc định chặn direct source connection

CI runner/test tool không nên có credentials hoặc network route tới production database. Nếu một integration test đòi live production API access, hãy dùng service virtualization/mocks hoặc review mục đích/data scope với owners, thay vì copy production secrets.

### 13.4. Test data cấp theo yêu cầu

Một factory có thể tạo dataset đúng scenario và tự dọn:
- `test-data-tenant-isolation-v3`.
- `test-data-cdc-replay-v2`.
- `test-data-long-tail-unicode-v1`.
- `test-data-retention-hold-v4`.
- `test-data-kms-policy-negative-v1`.

Không cần giữ một "golden production dump" dùng chung mọi team.

### 13.5. Quarantine và provenance unknown

Một file có tên `sample_anonymized_2026.sql` nhưng không có nguồn gốc đáng tin không được nhập test DB thông thường. Ghi `PROVENANCE_UNKNOWN`, giới hạn quyền và review. Nếu xác định có production content, xử lý theo policy/incident triage.

### 13.6. Output của de-identification cũng cần review

Pipeline có thể ghi intermediate raw file vào disk trước output sanitized. Source extraction, worker memory/disk, temp files và exception logs phải có controls; output chỉ được phát hành sau classification/approved risk assessment.

## 14. Environment architecture: production-like mà không chứa production data

### 14.1. Cấu hình gần giống production

Tái tạo:
- Infrastructure as Code schemas/network topology.
- Database engine/version/index/statistics shapes.
- Service dependencies and API contracts.
- AuthZ policies and tenant scoping.
- KMS/encryption mode và permission tests.
- Logging/monitoring integrations an toàn.
- Async queues, TTLs, retries.
- Backup/restore mechanics.

Không copy **customer rows, credentials, session tokens**.

### 14.2. Segmentation

Test accounts/projects nên:
- Tách identities/roles/keys khỏi production.
- Deny network access tới production DB/control plane nếu không được phép.
- Không share production KMS decrypt.
- Có controlled inbound/outbound.
- Có per-environment audit/retention.
- Có dynamic ephemeral permissions và resource cleanup.
- Có explicit provider sandboxes.

### 14.3. CI runner boundaries

CI workers có thể do third-party chạy, với logs và artifacts được lưu ngoài cloud chính. Treat CI vendor như một recipient/processor đối với dữ liệu thật, không giả định private repository tương đương restricted production boundary.

### 14.4. Realistic traffic without real recipients

Synthetic workload không được gọi SMS/email/payment/fulfillment endpoints thật. Dùng mock endpoints, provider sandbox keys có scope, egress deny/allowlist, fake domains và assert no production side effects.

### 14.5. Worker images và container volumes

Không bake SQL dump vào Docker image. Image registry, container layer cache, ephemeral volumes, volume snapshots và backups có thể giữ data lâu hơn environment. CI teardown phải tính cả **artifacts, volumes, registry layers** theo policy.

### 14.6. Shared staging không phải khu vực chứa PII mặc định

Với nhiều team/contractor truy cập, shared staging có thể còn rủi ro hơn một production service. Nếu use case bắt buộc production-derived data, nên cân nhắc restricted isolated enclave với scoped access và retention thay vì môi trường test chung.

## 15. IAM, ABAC, JIT và segregation of duties cho test data

### 15.1. “Non-production” không cho phép least privilege lỏng hơn

Một test account có thể chứa:
- Synthetic data: vẫn cần chống thao túng/đường kết nối production.
- Production-derived data: cần bảo vệ theo sensitivity, purpose, actors.
- Secrets/code/config: có thể cấp quyền production nếu bị lộ.

Không set `allowEveryoneRead=true` vì data source là QA.

### 15.2. Principal classes

- Developers: create synthetic fixtures, test code.
- QA automation: scope per pipeline/job.
- Test platform operator: manage infrastructure, not raw personal data.
- Security reviewer: safe evidence, không default raw data.
- Data owner: approve exception/scope.
- Vendor tester: specific sandbox and purpose, not universal export.
- Backup/DR operator: restore mechanics without unrestricted plaintext access.
- CI service identity: ephemeral credentials and least privilege.

### 15.3. Attribute-based access

Một policy có thể kết hợp:
```text
allow read =
  environment == "TEST"
  AND data_origin == "SYNTHETIC_GENERATED"
  AND actor_has_test_role
  AND tenant_scope_verified
  AND approved_test_purpose
  AND no_incident_freeze
```

Đây là policy minh họa; với production-derived data cần riêng approval, secure boundary và effective controls. Không tin `data_origin` do caller tự đặt.

### 15.4. JIT và privileged reads

Nếu một exception cho analyst xem production-derived subset:
- Case/ref, purpose và chính xác fields/records.
- Identity qua IdP, MFA/approval tùy policy.
- Tối thiểu scope/time.
- Safe access audit.
- No arbitrary download.
- Session expiry and revoke.
- Evidence cleanup/retention.

### 15.5. Separation of duties

Không để developer tự lấy dump, tự quyết “masked enough”, tự mở bucket, tự approve exception và tự xóa audit. Tách requester, data/business owner, security/privacy review, implementer và independent verifier theo risk.

### 15.6. Kiểm effective permissions

Một test DB có ACL chặt nhưng storage snapshot/export bucket hoặc KMS grants rộng vẫn có đường đọc plaintext. Review access graph **DB query + cloud resource + restore + keys + export**.

## 16. Credentials, keys và egress: side effects của production dump

### 16.1. Production content có thể chứa secrets

Database rows/config/logs có thể chứa:
- API tokens, webhook secrets.
- Password reset/session tokens.
- OAuth refresh tokens.
- Signed download URLs.
- Internal service credentials.
- Private keys/cert material.
- Vendor account references.
- Payment processor identifiers.
- Customer contact endpoints.

Một “masked users table” không xử lý secret nằm trong `settings_json` hay `integration_config`.

### 16.2. Bỏ secrets ở bước extraction

Tốt nhất không copy field secret ngay từ source projection. Với test, tạo mock credentials vô hiệu và configure deny egress tới production. Nếu raw extract đã từng chứa secret, cần assess exposure, rotate/revoke theo incident policy, không chỉ mask output.

### 16.3. Test endpoint có thể gây tác hại thật

Test webhook call sang production vendor có thể tạo shipment/payment. Gating phải kiểm **destination identity và network**; fake data vẫn có side effects nếu tool uses real credentials.

### 16.4. Secret scanning không là safety guarantee

Scanner cần thiết để phát hiện một số token/keys, nhưng regex không biết hết custom secrets, encoded payloads hoặc context. Chỉ scan pass không tự cho phép copy production data vào artifact.

### 16.5. DNS và network traps

Không rely vào hostname có từ `test` để cho phép outbound. Use explicit test resource identity, IAM, egress policies và negative integration tests. Một URL như `api.vendor.com` có thể là production endpoint bất kể service environment.

### 16.6. Sensitive metadata trong logs

Đừng log connection strings (gồm password), signed URL, hostname có customer PII, plaintext SQL binds hoặc token giá trị thực để debug. Safe operational event dùng opaque refs và result codes.

## 17. Logging, telemetry và observability của test environments

### 17.1. Test thường log nhiều hơn

Debug mode, SQL logging, request tracing, screenshot-on-failure và raw exception reporter có thể tạo **bản sao dữ liệu nhiều hơn production**. Một production dump trong test sẽ dễ lan qua nhiều sink.

### 17.2. Bản đồ logging sinks

| Sink | Ví dụ payload dễ lộ | Kiểm soát |
|---|---|---|
| Spring Boot logs | Request body, authentication headers | Structured allowlist and redaction |
| SQL logging | Bind parameters, row values | Disable raw binds, safe query IDs |
| APM traces | URL/query, custom span attributes | Attribute allowlist |
| Test reports | Actual vs expected diffs | Synthetic-only assertions |
| Screenshots/videos | Customer contact details | Fake UI records, restricted artifacts |
| CI console | Dump/stack traces | Mask secrets and avoid raw rows |
| SIEM/DLP findings | Matched PII snippets | Safe finding refs/restricted vault |
| AI debug transcript | Full prompt/context | Minimal synthetic contexts |
| Support tickets | CSV/dump attachments | Case metadata, no raw production |

### 17.3. Mẫu safe test-data audit

```json
{
  "event_ref": "TESTDATA-EVT-0007",
  "job_ref": "CI-TESTDATA-004",
  "environment_ref": "ISOLATED_TEST_A",
  "dataset_ref": "SYNTHETIC_SHIPPING_V3",
  "origin_class": "SYNTHETIC_GENERATED",
  "policy_version": "TESTDATA_POLICY_V2",
  "purpose_ref": "TENANT_AUTH_REGRESSION",
  "decision": "ALLOW_SYNTHETIC_ONLY",
  "action": "CREATE_TEST_FIXTURE",
  "record_count": 2500,
  "artifact_ref": "FIXTURE-RECEIPT-TEST-007",
  "observed_at": "2026-11-30T08:00:00Z"
}
```

Một event như `ALLOW_SYNTHETIC_ONLY` chỉ mô tả policy decision theo nguồn tin cậy; không tự chứng minh output không bị người sửa. Không lưu raw identities, bearer tokens hoặc signed URLs.

### 17.4. Logs cũng phải có retention

CI logs/test reports có thể được auto-retain lâu hơn test DB. Policy cần biết storage vendor, retention/hold, access và deletion. Không đánh dấu cleanup complete khi chỉ drop database còn CI artifact chứa raw data.

### 17.5. Fake secret sentinel tests

Dùng markers giả như `TEST_SECRET_NOT_REAL_123` để phát hiện serialization/logging leak. Không tạo real credentials để scan, và không gửi marker/fixtures tới production provider ngoài sandbox. Negative assertions nên kiểm các sinks truy cập được trong test scope.

### 17.6. Mất log source không có nghĩa an toàn

Nếu CI scanner/observability pipeline không có quyền, báo `SOURCE_UNVERIFIED`, không kết luận `no PII found` trên phạm vi chưa scan. Test-data governance cần source health metrics.

## 18. Git, CI/CD, artifacts và developer workspaces

### 18.1. Dump trong repository

Nếu file `customer_prod_dump.sql` từng commit, xóa trong commit mới không xóa lịch sử Git, clones, caches hoặc forks. Cần incident response, history retention/cleanup strategy và credential rotation nếu phù hợp; không tự rewrite shared history khi chưa có coordination.

### 18.2. CI artifact retention

Test results, coverage reports, screenshots, DB snapshots, build caches và logs có thể được lưu ở dịch vụ riêng. Inventory:
- Artifact name/type/data class/provenance.
- Pipeline/workload identity.
- Cloud/vendor storage location.
- Readers/downloaders.
- Retention/expiry.
- Encryption/access.
- Backup/versioning.
- Cleanup proof.

### 18.3. Pull-request environments

PR deployments ngắn hạn nhưng có thể tạo:
- Database volume.
- Object storage bucket.
- Redis snapshot.
- Local secret.
- Container registry layer.
- Test report screenshot.
- External preview link.

Tất cả nên dùng synthetic fixtures và automatically expire/revoke access. Không cho arbitrary forked PR access data/credentials.

### 18.4. Local workstation copies

Một developer copy dump vào Downloads để debug có thể bị:
- Cloud file sync.
- Endpoint backup.
- Malware/ransomware.
- Local indexing.
- Shared folders.
- IDE plugin/AI assistant.
- Browser upload history.

Managed-device security/MDM/DLP và no-download workflows có thể giảm risk; không cần giám sát mọi file cá nhân ngoài phạm vi quyền riêng tư/policy được duyệt.

### 18.5. Shared bug report artifacts

Tránh bug report kèm raw real customer JSON. Dùng **synthetic reproduction case**, request ref an toàn, sanitized error code và schema version. Nếu raw evidence thật bắt buộc, sử dụng controlled vault với case-specific approval.

### 18.6. No secrets as fixtures

Test keystore, .env, SQL seed không được chứa live production token. Secret scanner trong CI có ích nhưng phải kết hợp review nguồn dữ liệu và egress.

## 19. Backups, snapshots, replication và recovery rehearsals

### 19.1. DR test không cần đọc dữ liệu khách thật

Nhiều backup/restore mechanic có thể kiểm bằng encrypted synthetic snapshots cùng cấu hình quyền/engine. Nếu DR cần validate recovery point/recovery time cho production thật, cần **runbook và môi trường bảo vệ tương xứng**, không gắn nhãn “test bình thường” rồi mở dữ liệu cho mọi developer.

### 19.2. Clone DB có thể tự tạo nhiều copies

- Source snapshot.
- Cross-region replica.
- Shared snapshot.
- Restored test DB.
- Automated target backups.
- WAL/change logs.
- Object versioning.
- CI artifacts and local exports.

Không chỉ ghi một dòng “test clone created” trong inventory.

### 19.3. Key and restore role chain

```text
Snapshot read/share
 + KMS decrypt/data-key access
 + Restore DB in reachable network
 + SQL/database privileges
 = capability to read recovered plaintext
```

Một principal không có `SELECT` trên production vẫn có thể đọc restored data nếu grants tồn tại. Review quyền hiệu dụng của test/DR roles.

### 19.4. Restore và retention/deletion

Một restored snapshot cũ có thể hồi sinh records đã được xóa/hiệu chỉnh ở production. Cần deletion/correction ledger và **isolate restore until reconciliation**, ngoài revalidate classification/permission version. DR policy có thể cho giữ immutable copies trong thời hạn được duyệt, không tự claim all copies purged.

### 19.5. Decommission và expiry

Kết thúc QA/DR phải kiểm:
- Source snapshot share revoked (nếu không còn cần).
- Test DB deprovisioned.
- Object versions/replicas theo lifecycle.
- KMS grants revoked.
- Credentials expired.
- CI screenshots/logs retained only bounded duration.
- Vendor copies tracked.
- Holds/exceptions documented.

### 19.6. Không hủy key chung để “xóa nhanh”

KMS key chung có thể bảo vệ production, backups và other tenants. Destruction/crypto-erasure cần granularity, legal/BCP impact, copies/key material review và authority. Đây không phải cleanup step chung cho mọi test failure.

## 20. Developer/QA productivity và safer debugging

### 20.1. Giảm nhu cầu copy bằng observability đúng

Để debug incident:
- Dùng opaque request/correlation refs.
- Safe error codes, span attributes được allowlist.
- Aggregated counts/distributions.
- Scoped feature flags.
- Controlled record replay với synthetic values.
- Synthetic reproduction script.
- On-call read-only metadata views.
- Logs có bounded retention.
- Secure trace event capture không raw PII.

Một debug system tốt có thể giúp dựng lỗi mà không cần tải customer dump.

### 20.2. “Production bug chỉ tái hiện trên real data” — hỏi lại assertion

Nếu lỗi do UTF-8, long-tail string, timestamp, FK graph, null/empty, concurrency hoặc duplicate event, thường có thể tạo synthetic case theo **shape of failure** mà không cần copy identity/value thật. Kịch bản test nên biểu diễn input class và preconditions, không có raw customer content.

### 20.3. Khi cần đối chiếu production state

Có thể thực hiện **controlled diagnostic computation trong production boundary** trả ra safe aggregate/check status, thay vì xuất row-level data. Ví dụ: số records vi phạm invariant, schema version counts, duplicate-key count, percent null, query plan stats. Cần review nếu aggregate vẫn có small-cell inference risk.

### 20.4. Snapshot cũ làm debug kém tin cậy

Production dump sau vài tuần có schema/rights/feature flags khác. Synthetic fixtures versioned và data contracts có thể tái lập tốt hơn. Tránh dùng “độ thật” của dump để che sự không kiểm soát version.

### 20.5. Fix bằng test regression lâu dài

Khi issue được giải quyết, lưu **minimal synthetic regression case** và policy/audit refs. Không giữ production dump vô hạn làm regression fixture. Nếu reproduction dựa raw sensitive values, tạo synthetic equivalent và xác minh test vẫn phát hiện lỗi trước khi retire copy.

## 21. Third-party sandboxes và external debugging

### 21.1. Vendor sandbox vẫn là bên nhận dữ liệu

Một môi trường có nhãn “sandbox” của payment, shipping, support hoặc monitoring provider có thể:
- Ghi request/response payload vào logs.
- Cho support personnel đọc artifacts.
- Giữ backups/cache theo chính sách khác.
- Chuyển dữ liệu qua subprocessors.
- Dùng vùng xử lý không giống primary production contract.
- Cho phép tải file và lưu client-side.

Đừng upload production-derived CSV chỉ vì API endpoint chứa `sandbox`.

### 21.2. Vendor yêu cầu dump để tái hiện bug

Quy trình nên:
1. Hỏi lỗi cần schema/invariant nào.
2. Gửi synthetic reproduction package trước.
3. Dùng contract/API traces chỉ có safe metadata.
4. Nếu không giải quyết, đề nghị isolated screen-share/debug trong approved environment, không tự export.
5. Nếu vẫn phải dùng production-derived data, mở request qua data owner, security/privacy/legal/vendor review, restrict fields/rows, transfer and cleanup.
6. Verify vendor handling/retention/copies ở mức có thể.

### 21.3. External approval không tự hợp lệ cho mục đích mới

Một vendor đã xử lý production shipping events không mặc định có quyền nhận toàn bộ customer database để debug một lỗi khác. **Purpose, categories, recipient and location** phải xét theo activity.

### 21.4. Processor/subprocessor copies

Sau vendor support ticket có attachment, một ACK “deleted” có thể chỉ là request đã được xử lý ở một service. Cần track targeted evidence và state `REQUESTED`, `ACKNOWLEDGED`, `REPORTED_DELETED`, `VERIFIED_IN_SCOPE`, `UNVERIFIED_INTERNAL_COPY` theo khả năng. Không báo all copies erased nếu không thấy provider backups.

### 21.5. Cross-border và remote support

Vendor support từ region khác hoặc third-party CI service cũng có thể đọc sensitive test copy. Region approval và legal obligations do privacy/legal/contract owners xem; technical team cung cấp data-flow/evidence, không tự kết luận dựa IP region đơn giản.

### 21.6. Offboarding provider

Thu hồi API tokens, SSO/OAuth grants, temporary object links, cross-account KMS and IAM, ticket attachment access; yêu cầu copy deletion/retention assurance; cập nhật unknowns và kiểm tra no future uploads. Đừng coi revoke token là mọi downloaded copies biến mất.

## 22. AI assistants, LLMs và production-derived test data

### 22.1. AI tool là một điểm sao chép mới

Developer paste production payload cho AI chat để “nhờ debug” có thể truyền:
- Direct identifiers, emails, addresses.
- Financial/health/private notes.
- Keys/tokens và internal URLs.
- Tenant/customer activity patterns.
- Source code with secrets.
- Error trace and raw SQL values.

Endpoint AI, prompt history, provider logs, vector index, output summary và support artifacts là **data-flow destinations** cần governance. Khả năng retention/usage tùy provider và cấu hình; không mặc định mọi provider lưu để training hoặc không lưu.

### 22.2. Prompt không là policy enforcement

Một system prompt `“đừng tiết lộ PII”` không thay:
- Source-side field allowlists.
- SQL/object/tool authorization.
- Approved recipient/model endpoint.
- Tenant/case checks.
- Prompt minimization/redaction.
- Logging/output retention.
- Contract/security review.

### 22.3. AI-generated synthetic data

Model có thể hỗ trợ tạo fixtures **từ schema hư cấu, domain constraints và task examples không có records thật**. Tuy nhiên:
- Không đưa raw production seed vào prompt để “generate fake variation”.
- Kiểm output accidental real-like email/phone/contact có side effects.
- Tách synthetic model outputs khỏi real customer identities.
- Use designated test recipient domains.
- Track generator model/version/prompt templates khi cần reproducibility.
- Kiểm uniqueness, FK integrity, tenant scopes, privacy/safety.
- Không tự công bố synthetic generated từ source thật là anonymous.

### 22.4. LLM evaluation data

Nếu cần đo quality trên support domain:
- Viết scenarios hư cấu/controlled synthetic conversations.
- Tạo task labels từ expected workflow.
- Không dùng customer transcript thật làm ví dụ mặc định.
- Review small cohort/inference and output re-identification.
- Có ground truth quality mà không cần real PII.
- Review external model/data processor before any real data use.

### 22.5. Embeddings và vector stores

Embeddings không mặc nhiên anonymous; chunks/metadata/indexes có thể vẫn chứa hoặc giúp tìm lại nội dung người thật. Synthetic-first RAG tests nên dùng document corpus hư cấu, index riêng, TTL và tool scopes. Nếu đã ingest production document, xử lý như derived copy, không chỉ xóa file nguồn.

### 22.6. IDE plugins và “shadow AI”

Một IDE/CLI assistant có thể đọc workspace/test fixtures và gửi context ra external service. Dùng data-class aware settings, allowlisted tools/providers, secret management và review; không giữ raw dump trong project directory rồi mặc định plugin không thấy.

## 23. Privacy/legal, security và organizational accountability

### 23.1. Purpose limitation

Dữ liệu được thu để giao hàng không tự được dùng để xây demo, benchmark, training AI hoặc gửi vendor debugging. Business owner phải nêu mục đích cụ thể; privacy/legal xác định legal basis/contract/rights requirements khi áp dụng; security đánh giá technical controls.

### 23.2. Lawful obligations không suy ra từ môi trường

Test environment không phải một ngoại lệ chung đối với nghĩa vụ bảo vệ dữ liệu. Việc xử lý bản sao vẫn có thể gắn với access, retention, third-party transfer, data subject requests và incident reporting tùy luật áp dụng.

### 23.3. Vai trò và RACI

| Activity | Accountable (mẫu) | Responsible | Consulted |
|---|---|---|---|
| Xác định test necessity | Product/data owner | QA/engineering | Security, privacy |
| Phân loại nguồn và test copy | Data owner | Data steward/platform | Security/privacy |
| Synthetic factory | Engineering owner | QA/platform | Data owner/security |
| Production-derived exception | Authorized risk/data authority | Requester | Security/privacy/legal |
| Copy/transfer implementation | Platform/data owner | Engineer/operator | Security |
| Re-identification assessment | Named qualified reviewer/owner | Specialist/tester | Privacy/legal/security |
| Target IAM/KMS | Platform control owner | Cloud/IAM team | Security |
| Vendor processing approval | Business/vendor owner theo quy chế | Procurement/product | Privacy/legal/security |
| Delete/retention cleanup | Lifecycle owner | Operators/vendors | Legal/privacy/security |
| Incident containment | Incident commander | SOC/platform | Data owner/privacy |
| Independent assurance | Audit/test authority | Reviewer/tester | Control owners |

Đây là RACI tham khảo, cần tách từng decision nếu có nhiều A; không mặc định Security officer tự quyết legal basis hay tất cả business purposes.

### 23.4. Exception case phải review độc lập

Người request full dump không nên vừa chọn dataset, tự tuyên anonymized và tự approve release. Đối với risky processing:
- Review necessity/alternatives.
- Data owner approves scope.
- Privacy/legal assesses obligations.
- Security reviews controls and recipient.
- Authorized risk owner accepts residual risk.
- Engineering implements minimal approved path.
- Separate verification of output/target scope.
- Expiry and copy cleanup.

### 23.5. Breach vs policy violation

Production data xuất hiện trong test không tự chứng minh có data breach/unauthorized disclosure; cần xác minh where it went, who accessed, what controls, external recipients and obligations. Nhưng nó là **signal cần triage**, không được bỏ qua vì “chưa có attacker”.

### 23.6. Policy training và developer experience

Đưa “cách tạo fixture đúng” vào onboarding và script template. Một policy chỉ nói “cấm dùng prod data” nhưng không cho cách test FK/performance có thể bị bypass. Cung cấp generator, approved synthetic datasets, safe debugging và help channel.

## 24. YAML policy: test-data provenance và default deny

### 24.1. Policy logic mẫu

```yaml
policy_ref: TEST_DATA_PROVENANCE_V3
policy_version: 3
state: ILLUSTRATIVE_ONLY
scope:
  environments:
    - DEV
    - TEST
    - QA
    - STAGING
    - CI
    - DEMO
  asset_types:
    - database
    - object_dataset
    - test_report
    - log_stream
    - event_topic
    - snapshot
    - ai_eval_dataset

default_behavior:
  allowed_provenance:
    - SYNTHETIC_GENERATED
    - APPROVED_REFERENCE
  unknown_provenance: QUARANTINE
  production_origin: DENY_BY_DEFAULT
  unclassified_data: QUARANTINE
  raw_production_credentials: FORBIDDEN
  real_customer_communications: DENY

synthetic_generation:
  schema_contract_required: true
  fixture_seed_required: true
  tenant_isolation_required: true
  use_test_domains_only: true
  real_data_seed: forbidden
  external_provider_egress: mock_or_approved_sandbox
  deterministic_generation: preferred

conditional_production_derived_exception:
  required_authorities:
    - named_data_owner
    - privacy_legal_review_if_applicable
    - appointed_security_reviewer
    - authorized_risk_approver
  require_specific_test_assertion: true
  require_alternatives_review: true
  require_minimal_field_and_record_scope: true
  require_processing_before_export_when_feasible: true
  require_residual_reidentification_assessment: true
  require_isolated_enclave: true
  require_jit_access_and_safe_audit: true
  require_region_and_recipient_approval: true
  require_expiry_and_copy_inventory: true
  require_verified_cleanup: true
  no_auto_declassification_from_masking: true
  no_self_approval: true

runtime_controls:
  no_production_database_credentials_in_ci: true
  deny_unapproved_production_egress: true
  no_data_bearing_artifacts_without_policy: true
  logs_metadata_only: true
  unknown_source_health: FAIL_OR_REVIEW
  detect_schema_and_provenance_drift: true
  revalidate_on_new_source_or_recipient: true

governance:
  data_owner_ref: DATA_OWNER_REGISTER
  security_ref: SECURITY_DATA_PROTECTION
  privacy_ref: PRIVACY_REVIEW
  incident_ref: INCIDENT_RESPONSE
  evidence_policy_ref: TESTDATA_AUDIT_RETENTION
```

Đây là **mô hình policy**, không phải cú pháp native của Spring Boot/CI/platform DLP; file không tự enforce bất kỳ dòng nào nếu thiếu policy evaluator, identity/registry, cloud/IAM/network integrations và tests.

### 24.2. Provenance phải được kiểm chứng

`dataset_origin=SYNTHETIC_GENERATED` không đủ khi người dùng gửi metadata tự khai. Test-data provisioning service cần nguồn kiểm:
- Signed generator pipeline/run.
- Known schema/fixture version.
- Approved artifact registry.
- No untrusted external input/real data seed.
- Reviewed manifest and controls.

Nếu provenance unknown, không tự cho qua bởi tên `fake`, `masked` hoặc `demo`.

### 24.3. Exceptions không được wildcard

Không thêm `allow_production_data_in_all_test=true` cho toàn công ty. Mọi ngoại lệ phải ràng buộc source dataset, specific fields/purpose, recipient, actor, time, environment, allowed operation, copy cleanup, approver và evidence version.

### 24.4. Policy change review

Nới rule từ `DENY` sang `WARN` có thể làm risk tăng. Cần code review/SoD, approval theo authority, audit và synthetic regression tests để không lặng lẽ bỏ chặn.

### 24.5. Cảnh báo automation

Policy có thể cho phép auto-quarantine unknown input ở CI. Nhưng không tự “delete mọi file lạ” vì có thể hủy evidence/backup cần giữ; destructive operations theo runbook/authority và readback verification.

## 25. PostgreSQL: dựng dataset synthetic đúng schema/FK

### 25.1. Schema dành riêng cho môi trường cô lập

```sql
-- ONLY FOR AN ISOLATED TEST DATABASE.
-- Schema and all values are synthetic; not a sanitizer for production.
CREATE TABLE test_tenants (
    tenant_ref text PRIMARY KEY
);

CREATE TABLE test_customers (
    tenant_ref text NOT NULL REFERENCES test_tenants(tenant_ref),
    customer_ref text NOT NULL,
    display_name text NOT NULL,
    email text NOT NULL,
    PRIMARY KEY (tenant_ref, customer_ref)
);

CREATE TABLE test_orders (
    tenant_ref text NOT NULL,
    order_ref text NOT NULL,
    customer_ref text NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor >= 0),
    state text NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref),
    FOREIGN KEY (tenant_ref, customer_ref)
      REFERENCES test_customers(tenant_ref, customer_ref)
);
```

Dùng composite FK giúp phát hiện một lớp bug cross-tenant khi child row trỏ customer ngoài tenant; **không thay** authorization check ở API/queries.

### 25.2. Seed theo số lượng đã định trước

```sql
-- Explicit fake tenants and IDs.
INSERT INTO test_tenants(tenant_ref)
VALUES ('TEST-A'), ('TEST-B');

INSERT INTO test_customers(
    tenant_ref, customer_ref, display_name, email
)
SELECT
    t.tenant_ref,
    'C-' || LPAD(n::text, 4, '0'),
    'Fixture Customer ' || n::text,
    'fixture-' || LOWER(t.tenant_ref) || '-' || n::text
      || '@example.com'
FROM (VALUES ('TEST-A'), ('TEST-B')) AS t(tenant_ref)
CROSS JOIN generate_series(1, 120) AS n;

INSERT INTO test_orders(
    tenant_ref, order_ref, customer_ref, amount_minor, state
)
SELECT
    c.tenant_ref,
    'O-' || c.customer_ref,
    c.customer_ref,
    (CAST(SUBSTRING(c.customer_ref FROM 3) AS bigint) * 13) % 20000,
    CASE
      WHEN c.customer_ref IN ('C-0007','C-0011') THEN 'RETRY'
      ELSE 'CREATED'
    END
FROM test_customers c;
```

**Không** chạy trên production. Các emails dùng domain dành cho ví dụ; vẫn cần đảm bảo test email sender không gửi ra ngoài (deny outbound/mocks). Query này minh họa relational fixtures; performance test quy mô lớn cần kiểm overflow/cardinality, dữ liệu representative và service isolation.

### 25.3. Kiểm tra FK và synthetic tenants

```sql
SELECT
    o.tenant_ref,
    COUNT(*) AS order_count
FROM test_orders o
GROUP BY o.tenant_ref
ORDER BY o.tenant_ref;

-- Should return zero invalid cross-tenant customer references
-- if FK is active and integrity was enforced.
SELECT COUNT(*) AS invalid_refs
FROM test_orders o
LEFT JOIN test_customers c
  ON c.tenant_ref = o.tenant_ref
 AND c.customer_ref = o.customer_ref
WHERE c.customer_ref IS NULL;
```

Đây là SQL trên **test fixture generated**, không phải data extraction hoặc anonymization của production.

### 25.4. Chống nhầm mục đích SQL

Một lệnh `INSERT INTO test_customers SELECT * FROM prod.customers` phá synthetic-first dù table tên `test_customers`. CI policy/code review nên phát hiện forbidden cross-environment reference/credentials/connection strings, nhưng chỉ static scanning không thay network/IAM guard.

### 25.5. Test edge cases thay records thật

Dùng queries/mutations trên fixture:
- Order missing optional shipment.
- Amount=0 và large within bounds.
- Repeated local order IDs across tenants.
- Customer with long Unicode display_name (synthetic).
- Retention date before/after threshold.
- CDC duplicate/out-of-order synthetic events.

Không cần copy actual financial transaction rows.

### 25.6. Không dùng plain hashes của real identities làm seed

Các “fake customer IDs” được sinh từ real customer ID qua SHA có thể vẫn linkable; trong test factory, dùng random/deterministic seeded synthetic IDs từ schema rules, **không** từ production identities.

## 26. Java/Spring Boot: deterministic fake fixtures và safe boundaries

### 26.1. Giá trị mục tiêu

Cấu trúc Java 17+ dưới đây tạo **fake contact fixtures** từ test seed. Đây không phải utility anonymize production datasets và không nên dùng kết quả để liên hệ email/SMS thật.

### 26.2. Test factory

```java
import java.util.ArrayList;
import java.util.List;

record FakeCustomer(
    String tenantRef,
    String customerRef,
    String displayName,
    String email
) {}

final class SyntheticCustomerFactory {

    List<FakeCustomer> generate(String tenantRef, int count) {
        if (!tenantRef.matches("TEST-[A-Z0-9_-]+")) {
            throw new IllegalArgumentException("Only synthetic tenants");
        }
        if (count < 0 || count > 100_000) {
            throw new IllegalArgumentException("Bound fixture count");
        }
        var out = new ArrayList<FakeCustomer>(count);
        for (int i = 1; i <= count; i++) {
            String customerRef = "SYN-C-" + i;
            String email = "fixture-" + tenantRef.toLowerCase()
                + "-" + i + "@example.com";
            out.add(new FakeCustomer(
                tenantRef,
                customerRef,
                "Fixture Customer " + i,
                email
            ));
        }
        return List.copyOf(out);
    }
}
```

Output hoàn toàn từ test constants và counters; không đọc source DB, file dump hoặc customer records. Generator có thể gắn seed/timestamp/version khi dùng random distributions, nhưng phải giữ reproducibility.

### 26.3. Guard cho test-only workflow

```java
enum DataOrigin {
    SYNTHETIC_GENERATED,
    APPROVED_REFERENCE,
    PRODUCTION_DERIVED,
    UNKNOWN
}

record TestDataManifest(
    String datasetRef,
    String environmentRef,
    DataOrigin origin,
    String policyVersion,
    String generatorRunRef,
    String approvalRef
) {}

final class TestDataGate {
    void assertAllowedForRegularTest(TestDataManifest m) {
        if (m.origin() != DataOrigin.SYNTHETIC_GENERATED
            && m.origin() != DataOrigin.APPROVED_REFERENCE) {
            throw new IllegalStateException(
                "NON_SYNTHETIC_TEST_DATA_REQUIRES_REVIEW");
        }
        if (!m.environmentRef().startsWith("ISOLATED_TEST_")) {
            throw new IllegalStateException("INVALID_TEST_SCOPE");
        }
    }
}
```

**Giới hạn an ninh:** Nếu `TestDataManifest` được caller tự tạo, họ có thể nói dối `origin`. Production-grade gate phải kiểm nguồn manifest đáng tin (artifact registry/provenance attestations), authenticated job identity, source paths/credentials, cloud IAM/egress và content-detection evidence phù hợp.

### 26.4. Contract test ngăn production endpoints

```java
record TestEndpointConfig(
    String environmentRef,
    String paymentEndpointRef,
    String notificationEndpointRef
) {}

final class TestEndpointPolicy {
    void validate(TestEndpointConfig c) {
        if (!"ISOLATED_TEST_A".equals(c.environmentRef())) {
            throw new IllegalArgumentException("Not a test scope");
        }
        if (!"MOCK_PAYMENT".equals(c.paymentEndpointRef())
            || !"MOCK_NOTIFICATION".equals(c.notificationEndpointRef())) {
            throw new IllegalStateException(
                "REAL_EXTERNAL_SIDE_EFFECT_BLOCKED");
        }
    }
}
```

Đây là **test config assertion**, không thay network egress firewall/VPC policies. Actual dependencies phải được mock/deny ở transport boundary.

### 26.5. Spring test profile cẩn trọng

```yaml
# Illustrative application-test.yml, not a complete Spring config.
spring:
  config:
    activate:
      on-profile: isolated-test
  datasource:
    url: jdbc:postgresql://isolated-test-db.invalid:5432/synthetic
    username: synthetic_test_user
    # Password sourced from a test-only secret manager, not hardcoded.
testdata:
  allowed-origin: SYNTHETIC_GENERATED
  job-policy-ref: TEST_DATA_PROVENANCE_V3
external:
  payment: MOCK_ONLY
  notification: MOCK_ONLY
```

`isolated-test-db.invalid` là hostname ví dụ, **không phải endpoint thực để kết nối**. Dùng Testcontainers/isolated ephemeral DB trong hệ thật, với mạng và credentials tách khỏi production; profile switch không thay kiểm soát hạ tầng.

### 26.6. Negative tests

```java
// JUnit 5-style illustrative tests.
@Test
void productionDerivedDataMustNotEnterRegularTest() {
    var manifest = new TestDataManifest(
        "PROD_DUMP_TEST", "ISOLATED_TEST_A",
        DataOrigin.PRODUCTION_DERIVED,
        "TEST_DATA_PROVENANCE_V3",
        "UNVERIFIED", null
    );

    assertThrows(IllegalStateException.class,
        () -> new TestDataGate()
            .assertAllowedForRegularTest(manifest));
}

@Test
void syntheticFactoryNeverUsesProvidedRealRecords() {
    var rows = new SyntheticCustomerFactory()
        .generate("TEST-A", 3);

    assertEquals(3, rows.size());
    assertTrue(rows.stream().allMatch(
        r -> r.email().endsWith("@example.com")));
}
```

Đoạn test mang tính minh họa, cần imports JUnit/test setup trong project thực. Không thể chứng minh không có data production ở mọi artifact chỉ bằng 2 unit tests; cần source/CI/IAM/content scan/lineage verification.

## 27. Preventive CI/CD gates và continuous enforcement

### 27.1. Gate là tập hợp điều kiện, không chỉ regex

Một pipeline nên có nhiều lớp:
1. **Provenance:** Dữ liệu đến từ approved generator/artifact registry?
2. **Identity:** Job có authenticated identity, dùng đúng test account?
3. **Network:** CI/test không route tới production DB/provider ngoài approved purpose?
4. **Secrets:** Không dùng production credentials hoặc token trong fixtures.
5. **Content:** Không có known raw sensitive patterns/signatures/identifiers trong artifacts được phép scan.
6. **Schema:** New fields/attachments không bị bỏ qua.
7. **Recipient:** Artifact output, registry, third-party test service có approved scope?
8. **Retention:** Logs/exports/snapshots có TTL và cleanup?
9. **Authorization:** IAM/KMS/roles không tạo privileged read path?
10. **Evidence:** Source health và findings current, exceptions hợp lệ theo authority?

Pass một gate không tự chứng minh các gate khác đạt.

### 27.2. Pipeline phác thảo

```mermaid
flowchart TD
    A[PR / test job] --> B[Trusted test identity and data manifest]
    B --> C{Origin approved?}
    C -->|No or unknown| X[Quarantine + owner review]
    C -->|Yes| D[Static dependency and secret checks]
    D --> E[Network and endpoint policy]
    E --> F[Provision ephemeral test env]
    F --> G[Generate synthetic fixtures]
    G --> H[Run tests and safe artifact scan]
    H --> I{All required gates current?}
    I -->|No| X
    I -->|Yes| J[Publish bounded test results]
    J --> K[TTL cleanup and verification]
```

### 27.3. Chặn production credentials không chỉ bằng convention

- Không đưa production secrets vào CI env vars dùng chung.
- Tách secret stores/roles/accounts.
- Network egress deny hoặc allowlist environment endpoints.
- Kiểm hostname/certificate/account identity khi cần.
- Không cho PR không tin cậy truy cập privileged context.
- Kiểm cloud snapshot share/cross-account copy operations.
- Alert khi test service identity truy cập production data store.

Một unit test assert `spring.profiles.active=test` không đủ nếu credentials vẫn trỏ prod DB.

### 27.4. Content inspection cho artifacts

Scan có thể hỗ trợ tìm:
- Email/contact patterns.
- Credential formats/token signatures.
- Known restricted field names.
- Production schema/table references.
- High-risk filenames/paths.
- Raw request payload in logs.
- Screenshots containing real-looking identities (chỉ dùng review khi phù hợp).

Nhưng phải **privacy-safe**: scanner findings không tự chứa raw PII hay lưu screenshots ở một SaaS khác không được review. Pattern detector có false negatives; unknown/unsupported artifacts cần report.

### 27.5. Tự động xóa sau test

TTL enforcement có thể dọn ephemeral resources, credentials và artifacts, nhưng cần:
- Approval for destructive actions nếu ảnh hưởng recovery/legal hold.
- Verify exact resource IDs/environment scopes.
- Track object versions and cloud snapshots.
- Report partial failures.
- Preserve bounded, safe audit of cleanup.
- Retry/idempotency.
- Không xóa nhầm production bằng string prefix đơn giản.

### 27.6. Release gate phải fail securely

Nếu provenance service, DLP scanner hoặc artifact manifest unavailable, không tự label `SYNTHETIC`. Dùng `UNVERIFIED_SOURCE`/hold theo policy; với job ít rủi ro có thể queue/retry không phát hành data. Không dùng default pass để giữ CI xanh.

## 28. Metrics, source health và test-data coverage

### 28.1. Metric hữu ích

| Metric | Định nghĩa | Hạn chế |
|---|---|---|
| Synthetic fixture adoption | Tests using verified synthetic sources / eligible tests | Không bảo đảm test adequacy |
| Data-provenance coverage | Test datasets with current trusted provenance / known eligible datasets | Unknown copies ngoài frame |
| Production-origin copies found | Confirmed production-derived test assets count | Scanner coverage cần minh bạch |
| Unknown-origin assets | Count/age by environment and owner | Không tự là benign |
| Test data retention compliance | Named targets with current cleanup evidence / due targets | Không prove vendor internal erasure |
| CI artifact scan coverage | Supported artifacts scanned / expected artifacts | Content false negatives |
| Secret/PII marker findings | Counts by confirmed/review state | Finding ≠ real disclosure |
| Egress control coverage | Test networks with verified deny/allowlist / in-scope networks | Không tự kiểm host-level clients |
| JIT/exception hygiene | Overdue/active exceptions and grants | Accepted ≠ secure |
| Backup/snapshot inventory | Known retained copies with owner/expiry / eligible copies | Dynamic snapshots may be missed |
| Test provider review | Current external test recipients / known recipients | Unseen subprocessors |
| Unscannable source count | Number/reason/age | Không coi zero raw data |
| Provenance policy drift | Outdated fixture/policy versions | Need source health and revalidation |
| Incident remediation age | Time-to-contain, verified cleanup and reopened cases | Không biến speed thành accuracy |

### 28.2. Một denominator không tự đại diện toàn tổ chức

Nếu CI catalog có 100 datasets, 98 synthetic verified, không thể tuyên “98% mọi dữ liệu test đều synthetic” khi developer laptops, SaaS sandboxes hoặc backups nằm ngoài reference sources. Report phải kèm scope, population, scan health, unknowns và limitations.

### 28.3. Unknown không bị loại mẫu số

Dataset có provenance `UNKNOWN` hoặc scanner không thể đọc nên được **giữ trong eligible known population với state UNKNOWN/UNSCANNABLE**, không auto PASS và không bỏ khỏi denominator chỉ để đẹp coverage.

### 28.4. Đo synthetic adoption khác effectiveness

Synthetic adoption 100% nhưng fixture generator thiếu FK edge cases vẫn có test quality gap. Cần song song:
- Privacy/security provenance metrics.
- Test coverage/bug reproduction metrics.
- Performance distribution comparison.
- Negative access/retention scenarios.
- Runtime control effectiveness.

Không đánh đổi bảo vệ dữ liệu lấy số test “pass” giả.

### 28.5. Metric gaming

Một team có thể xóa unknown datasets khỏi catalog để tăng synthetic %. Chống bằng independent inventory: CI registry, cloud API, SSO/vendor, artifacts, endpoint workflows. Báo **newly discovered** kể cả khi KPI giảm do mở mẫu số.

### 28.6. Source health

Tình huống:
```text
Expected CI artifact stores: 8
Stores successfully scanned: 6
Stores unavailable: 2
Known artifacts scanned: 400
Findings: 0 in supported scanned subset

Conclusion:
  No detected matches in the scanned subset.
  Two sources not examined.
  Cannot claim no production data in all artifacts.
```

Các số là giả định minh họa. Một scanner báo 0 findings khi mất quyền không được xem như bằng chứng an toàn.

### 28.7. Control evidence labels

Phân biệt `DECLARED`, `CONFIGURED`, `NEGATIVE_TESTED`, `OBSERVED_EFFECTIVE`, `CLEANUP_VERIFIED_IN_SCOPE` và `UNVERIFIED`. Một rule được viết trong YAML không là proof IAM/CI/network đang hoạt động.

## 29. Exception governance: khi thực sự không thể dùng synthetic

### 29.1. Ngoại lệ không phải default workflow

Một số use case khó có thể yêu cầu dữ liệu liên quan production, ví dụ điều tra data corruption chỉ xảy ra với kết hợp field cụ thể mà generator chưa tái hiện. Trước khi phê duyệt:
1. Tại sao synthetic/mocks không đủ?
2. Có thể điều tra trực tiếp **trong production boundary** với safe counts/diagnostics?
3. Có thể lấy derived aggregated stats thay raw rows?
4. Có thể tạo synthetic reproduction sau khi quan sát đặc tính lỗi?
5. Nếu vẫn cần production-derived, trường/records nhỏ nhất là gì?
6. Biện pháp giảm nhận diện và đánh giá residual risk ra sao?
7. Ai/đơn vị nào được truy cập và trong bao lâu?
8. Có data transfer/vendor/region/training implications?
9. Các bản sao nào có thể sinh thêm?
10. Có exit/cleanup/incident strategy và approved authority?

### 29.2. Exception request format

```yaml
exception_ref: TESTDATA-EXC-TEST-029
state: REQUESTED
requester_ref: qa_lead_test
business_data_owner_ref: order_data_owner
security_reviewer_ref: appointed_security_officer
privacy_legal_review_ref: PENDING_CONTEXT_ASSESSMENT
risk_acceptor_ref: UNASSIGNED
test_case_ref: RARE_DATA_CORRUPTION_REPRO_TEST
necessity:
  synthetic_alternatives_reviewed: true
  reason_unresolved: unusual_source_graph_shape
scope:
  source_dataset_ref: customer_orders_source_test
  target_environment_ref: ISOLATED_RESTRICTED_TEST_ENCLAVE
  allowed_fields_ref: REVIEW_REQUIRED_MINIMAL_PROJECTION
  allowed_record_count_ref: TO_BE_APPROVED
  allowed_actors_ref: NAMED_JIT_REVIEWERS
  recipient_ref: INTERNAL_ONLY
  region_ref: APPROVED_REGION_PENDING
deidentification:
  transform_ref: REVIEW_REQUIRED
  linkability_assessment_ref: NOT_YET_DONE
  output_verification_ref: NOT_YET_DONE
controls:
  no_local_download: required
  no_external_saas_ai: required
  safe_audit: required
  no_production_credentials: required
  source_side_minimization: required
lifecycle:
  expiry_ref: REQUIRED
  copy_inventory_ref: REQUIRED
  cleanup_verification_ref: REQUIRED
authorization_state: NOT_APPROVED
status: illustrative_only
```

Không coi đây là permission. Giá trị `business_data_owner_ref` hoặc `risk_acceptor_ref` trong request do caller nhập không tạo authority; approval service phải xác thực trusted principal, SoD, asset/field/tenant/purpose/recipient scope và expiry.

### 29.3. Ranh giới enclave

Nếu ngoại lệ được duyệt:
- Isolated network, no broad outbound.
- Restricted IAM/SSO/JIT, audit-of-audit.
- Controlled KMS decrypt/mapping roles.
- Restricted remote access/session recording khi phù hợp.
- No unapproved file transfer/clipboard/AI tools.
- Minimal source projection, transform in approved boundary.
- Output privacy/residual-risk validation trước access.
- Bounded retention và cleanup.
- Revalidate if new schema/recipient/actor/purpose changes.

**Không có sự bảo đảm tuyệt đối** chỉ vì đặt tên environment `secure enclave`; effective controls phải được test.

### 29.4. Time-bound authorization

Được phê duyệt một lần cho `Bug X, fields A/B, QA actors Y/Z, 24h` không đồng nghĩa được tái sử dụng dump đó cho mọi bug khác hay giữ mãi 3 tháng. Những mốc thời gian minh họa phải do owner/policy quyết định.

### 29.5. Risk acceptance ≠ an toàn tuyệt đối

Một residual risk được chấp nhận theo authority không biến production-derived dataset thành synthetic/anonymous. Giữ metadata trạng thái và control gaps; reviewer không được tự chuyển `EXCEPTION_ACCEPTED` thành `NO_PERSONAL_DATA`.

### 29.6. Đánh giá sau khi hoàn thành

Trước khi close:
- Preserve minimal synthetic regression fixture.
- Verify data-bearing copies/included artifacts.
- Revoke JIT and external grants.
- Run cleanup and verify by target.
- Record vendor unknowns/backup holds.
- Update risk register and preventive controls.
- Ensure no production identifiers remain in test logs/projects.

## 30. Incident runbook: phát hiện production data trong test

### 30.1. Trigger phổ biến

- DLP tìm personal data trong test object bucket.
- CI artifact chứa raw SQL dump.
- Git secret scanner phát hiện production token.
- Developer upload real customer CSV vào support ticket.
- QA database replica chứa live customer records.
- APM logs ghi raw payment/contact info.
- AI prompt evaluation dataset lấy từ support tickets.
- An external processor nhận file không thuộc contract.
- Backup snapshot cross-account/region không approved.
- Deletion request không phản ánh trong test copy.
- PR environment gửi email thật.
- A detector mất quyền, không thể xác minh provenance.

### 30.2. Đừng nhảy từ finding sang “breach confirmed”

Phân biệt:
- `PRODUCTION_ORIGIN_SUSPECTED`: dấu hiệu cần xác minh.
- `PRODUCTION_ORIGIN_CONFIRMED`: evidence provenance.
- `POLICY_VIOLATION_CONFIRMED`: xử lý ngoài approved scope.
- `EXTERNAL_TRANSFER_REPORTED`: source thấy transmission.
- `DOWNLOAD_CONFIRMED`: có evidence file retrieved trong scope.
- `CREDENTIAL_EXPOSED_CONFIRMED`: key/token thật đã lộ theo evidence.
- `RECIPIENT_COPIES_UNVERIFIED`: không thể biết hết downstream copies.
- `CLEANUP_VERIFIED_IN_SCOPE`: targets named verified.
- `CLOSED_WITH_KNOWN_GAPS`: hạn chế vẫn có owner.

Việc phát hiện real data trong test là serious governance signal, nhưng thông báo pháp lý/incident determination thuộc review theo facts và jurisdiction, không suy từ regex match đơn lẻ.

### 30.3. Quy trình tám bước

1. **Triage finding:** Source, resource ID, time, data class, owner; xem scanner confidence và tránh nhân bản raw snippets.
2. **Contain:** Pause uploads/exports, restrict access, revoke exposed keys, isolate test network theo runbook; bảo vệ forensic/recovery evidence cần thiết.
3. **Find provenance:** Source extraction/job/commit/snapshot, actor, credentials, initial purpose.
4. **Build copy graph:** Test DB, CI artifacts, logs, backups, Git clones, vendor/AI, laptops/downloads.
5. **Assess access and obligations:** Who could read vs who did read; privacy/legal/security/data owner/incident commander.
6. **Remediate:** Fix data source, replace with synthetic fixture, revoke grants/rotate secrets, handle copied data by policy.
7. **Verify:** Per-target cleanup/expiry/restore controls, negative egress and provenance tests, safe audit.
8. **Prevent recurrence and close:** Root cause, CI guardrails, training, backlog, named unknowns and next review.

### 30.4. Incident workflow

```mermaid
flowchart TD
    A[Possible production data in test] --> B[Validate provenance and sensitivity]
    B --> C{Confirmed or high-risk exposure?}
    C -->|Unknown| D[Restricted investigation / source-health check]
    C -->|Yes| E[Contain access, egress, credentials]
    D --> E
    D --> F[Record unverified paths]
    E --> G[Copy graph: CI, logs, backups, laptops, SaaS, AI]
    F --> G
    G --> H[Data owner, security, privacy/legal triage]
    H --> I[Replace data with synthetic and fix controls]
    I --> J[Revoke, clean, verify target-specific copies]
    J --> K[Record evidence, unknowns and prevention]
```

### 30.5. Đánh giá disclosure theo evidence

Không gộp:
- “Public bucket was misconfigured.”
- “Bucket was accessible.”
- “A link was generated.”
- “An external actor downloaded.”
- “A third party retained a copy.”

Mỗi trạng thái cần nguồn evidence riêng. Khi logs thiếu, báo `UNKNOWN`; không kết luận zero reads hoặc tất cả records exfiltrated.

### 30.6. Cleanup không phá bằng chứng cần giữ

Rewriting Git history, deleting snapshots, revoking common KMS keys hoặc bulk wiping developer devices có thể gây tác động lớn và mất forensic/DR/legal hold. Theo authority/incident response, xác định exact targets/impact và lưu tối thiểu evidence. Không gửi câu lệnh destructive wildcard như hành động tự động.

### 30.7. Secrets and side effects

Nếu test dump chứa live API token, ngoài xóa file cần:
- Revoke/rotate affected secrets khi phù hợp.
- Review actual token use/audit.
- Check active integrations/permissions.
- Prevent real provider calls.
- Evaluate exposure of downstream backups/logs.

Thay string bằng `REDACTED` trong một file mới không thu hồi token đã bị copy.

### 30.8. Case closure

Một case có thể close engineering remediation nhưng vẫn còn vendor backups subject to contractual retention hoặc unknown laptop copies. Dùng status **CLOSED_WITH_GAPS** với accountable owner và review/expiry, không báo “hoàn toàn xóa mọi bản sao” không có bằng chứng.

## 31. Risk register: 60 tình huống điển hình của anti-pattern

Các tình huống **PT-R01–PT-R60** là giả định để lập threat model/kiểm thử, **không phải kết quả scan thực tế**. Với mỗi item cần asset/purpose/owner, probable and observed impact, source and destination, current controls, evidence, test, remediation và review trigger.

### 31.1. Nguồn, provenance và dữ liệu đã biến đổi

| ID | Tình huống | Root cause | Kiểm soát |
|---|---|---|---|
| **PT-R01** | Full production DB dump vào shared staging | Copy mặc định | Synthetic-first policy |
| **PT-R02** | Lấy random 100 khách rồi gọi “anonymous” | Subset ≠ anonymization | Identifiability review |
| **PT-R03** | Chỉ mask email nhưng giữ tên và address | Incomplete field coverage | Multi-category/field scan |
| **PT-R04** | Hash phone trực tiếp để làm fake ID | Dictionary/linkability | Generate new synthetic IDs |
| **PT-R05** | Token mapping key lưu cùng test DB | Reversible pseudonym | Key/identity segregation |
| **PT-R06** | Support free text chứa secret/health note | Unstructured content | Purpose-specific review |
| **PT-R07** | Image EXIF giữ GPS người thật | Metadata overlooked | Metadata classification |
| **PT-R08** | Synthetic generator seed bằng real rows | Production-derived provenance | Trusted generation-only source |
| **PT-R09** | Fixture đổi tên `prod_dump` thành `fake.sql` | Name-based trust | Provenance attestation |
| **PT-R10** | DB anonymized claims không có assessment | False anonymity claim | Independent context review |
| **PT-R11** | Rare combination có thể singling-out | Quasi-identifiers | Linkability/inference tests |
| **PT-R12** | Dataset public aggregate có cell chỉ một người | Small-cohort disclosure | Aggregation assessment |
| **PT-R13** | Synthetic records dùng email domain công ty thật | Real recipient risk | Reserved domains/no egress |
| **PT-R14** | Performance test dùng phone list thật | Utility/risk mismatch | Synthetic distribution generator |
| **PT-R15** | Test case dựa production request JSON trong Git | Fixture provenance gap | Synthetic reproduction rewrite |

### 31.2. Test IAM, CI, keys và networking

| ID | Tình huống | Root cause | Kiểm soát |
|---|---|---|---|
| **PT-R16** | CI runner dùng production DB password | Shared secrets | Separate test secret store |
| **PT-R17** | PR fork có quyền tải production dump artifact | Untrusted build privilege | Isolated CI identity |
| **PT-R18** | Staging DB open public internet | Weak network boundary | Private network/explicit access |
| **PT-R19** | Developer share one admin account | Unattributed access | Named identities/JIT |
| **PT-R20** | QA role có broad read các tenants | Missing ABAC | Tenant/object checks |
| **PT-R21** | KMS grant cho test admin đọc production snapshot | Key control bypass | Effective IAM/KMS review |
| **PT-R22** | Backup operator restore DB vào account không approved | Restore egress | Destination control and SoD |
| **PT-R23** | Test webhook gọi production carrier/payment | Real side effects | Mock/sandbox + egress deny |
| **PT-R24** | Email fixture gửi tới địa chỉ thật | Notification routing | Reserved domains and mock mailer |
| **PT-R25** | Test environment IAM không recertified khi contractor rời | Standing rights | Access lifecycle review |
| **PT-R26** | Service có label SYNTHETIC tự khai qua API | Provenance spoof | Trusted artifact registry |
| **PT-R27** | Source scanner down nhưng CI vẫn PASS | Fail-open governance | Source-health hold |
| **PT-R28** | Test object bucket có signed URLs dài hạn | Bearer capability | Short-lived constrained sharing |
| **PT-R29** | CI secrets được in ra console | Debug exposure | Safe logs/secret scan |
| **PT-R30** | Security reviewer được cấp global raw data reader | Oversight overprivilege | Metadata-first role |

### 31.3. Copies, logs, vendor, AI và lifecycle

| ID | Tình huống | Root cause | Kiểm soát |
|---|---|---|---|
| **PT-R31** | SQL dump từng commit vẫn nằm Git history | Immutable history/copies | Incident + repo remediation |
| **PT-R32** | CI screenshot chứa contact info thật | Test output copies | Synthetic UI and artifact TTL |
| **PT-R33** | APM gửi full request body đến vendor | Telemetry exfil path | Safe schema and recipient review |
| **PT-R34** | Test report đính raw SQL binds | Failure-log copy | Minimal redacted findings |
| **PT-R35** | QA DB bị backup tự động nhiều năm | Untracked retention | Snapshot lifecycle |
| **PT-R36** | Object versioning giữ file dump sau delete | Hidden copy | Version-aware cleanup |
| **PT-R37** | Developer laptop sync dump sang personal cloud | Endpoint copies | Managed device/no local dump |
| **PT-R38** | Vendor sandbox giữ support attachment | External processor | Per-recipient/copy assurance |
| **PT-R39** | Data copied into AI prompt for debugging | External model input | Synthetic prompt/context |
| **PT-R40** | RAG embeddings từ production notes tồn tại sau source delete | Derived copy | Vector lifecycle inventory |
| **PT-R41** | Test dataset dùng để fine-tune ngoài purpose | Processing drift | AI/data purpose approval |
| **PT-R42** | Test data xóa nhưng Redis cache còn | Secondary store | Cache invalidation/TTL |
| **PT-R43** | Backup restore hồi sinh subject đã deleted | Recovery gap | Deletion ledger reconciliation |
| **PT-R44** | Source retention hết, test copy reset TTL từ restore date | Retention extension | Source lifecycle clock |
| **PT-R45** | Vendor ACK được coi mọi bản sao đã xóa | Evidence overclaim | Copy target state tracking |

### 31.4. Governance, detection, metrics và phản ứng

| ID | Tình huống | Root cause | Kiểm soát |
|---|---|---|---|
| **PT-R46** | Data owner không biết QA đã clone DB | Missing approval | Owner and provenance governance |
| **PT-R47** | Requester tự duyệt exception của mình | SoD failure | Independent authorized approver |
| **PT-R48** | Exception cho tất cả production datasets | Wildcard scope | Dataset/field/actor/time bounds |
| **PT-R49** | DLP scanner “0 findings” do không scan 2 accounts | Coverage blind spot | Expected source health |
| **PT-R50** | Unknown test datasets bị drop khỏi denominator | Metric gaming | Honest eligible population |
| **PT-R51** | Một production token lộ nhưng chỉ xóa khỏi dump | No revocation | Incident credential rotation |
| **PT-R52** | Finding PII được paste raw vào Slack | Secondary leak | Evidence vault/opaque refs |
| **PT-R53** | Security team tuyên confirmed breach từ regex alone | Evidence overstatement | Triage and observed outcomes |
| **PT-R54** | Broad wipe of backups không xem legal hold | Recovery/evidence loss | Authorized cleanup |
| **PT-R55** | Test scope được migrate sang third-party CI mà không review | Vendor change | Recipient/location governance |
| **PT-R56** | Developer training nói “đừng copy” nhưng không có generator | Workflow pressure | Synthetic fixtures/tooling |
| **PT-R57** | Test code có live integration disabled chỉ trên laptop | Weak egress enforcement | Network-level deny tests |
| **PT-R58** | Kết luận compliance từ 100% synthetic adoption KPI | Metric overclaim | Multi-control evidence |
| **PT-R59** | Incident closed nhưng vendor internal backup còn unknown | Scope gap | CLOSE_WITH_GAPS and owner |
| **PT-R60** | Full production dump được gọi performance requirement | Unproven necessity | Test assertion and alternatives review |

### 31.5. Risk YAML

```yaml
risk_ref: PT-RISK-TEST-039
state: NEEDS_VERIFICATION
asset_ref: ci_test_artifact_test
hypothesis:
  source: production_like_fixture_from_external_archive
  issue: ai_debug_tool_may_receive_raw_support_context
  impacts:
    - unapproved_processing_recipient
    - secondary_prompt_or_output_copy
    - retention_outside_test_policy
  external_transfer_confirmed: false
controls:
  preventive:
    - synthetic_reproduction_only
    - ci_ai_tool_scope_restriction
    - safe_context_redaction
  detective:
    - artifact_provenance_attestation
    - egress_monitoring
    - safe_prompt_data_class_review
  corrective:
    - isolate_dataset
    - revoke_unapproved_grants
    - assess_provider_copies
owners:
  business_data: support_data_owner
  security: appointed_security_officer
  technical: test_platform_owner
  privacy_legal: review_if_applicable
evidence:
  synthetic_test_ref: PT-T072
  observed_state: PENDING
review_triggers:
  - new_model_provider
  - new_ide_plugin
  - production_origin_detection
status: illustrative_only
```

Đây là một **risk hypothesis**. Phải dùng technical evidence và authorized incident review để kết luận transfer/disclosure đã xảy ra hay chưa.

### 31.6. Cách ưu tiên risk

- Actual production secrets/external export khả năng cao cần xử lý sớm.
- Broad test DB access chứa raw PII có blast radius lớn.
- Đường bên thứ ba/AI/log khó kiểm chứng cần triage và giới hạn.
- Backup/versioned copies cũ gây retention/deletion gap.
- Thiếu provenance/visibility làm metrics không đáng tin.
- Nhu cầu test không được đáp ứng bằng generator làm phát sinh bypass lặp lại.

Không dùng thứ tự PT-R làm severity; đánh giá theo source data class, actual permissions, recipients, observed outcomes, regulatory/contract context và khả năng xử lý.

## 32. Case study: clone production PostgreSQL sang QA để tái hiện lỗi giao hàng

### 32.1. Bối cảnh giả lập

Một nền tảng giao hàng sử dụng:
- Spring Boot Order, Customer, Shipping services.
- PostgreSQL multi-tenant primary.
- Redis session/delivery cache.
- Kafka CDC/DLQ.
- Object storage cho invoice và delivery proof.
- Support SaaS, carrier and payment providers.
- AI support summarizer/RAG.
- Cloud object backup/DR, KMS.
- Shared QA/staging databases.
- CI pipelines, developer workstations.
- SIEM/APM/logs.

Một lỗi **không ổn định khi gộp các đơn giao hàng vào batch** xuất hiện trong production. Team QA đề nghị clone toàn bộ DB 20 GB sang staging để debug.

### 32.2. Lý do được nêu

- “Bug phụ thuộc dữ liệu thực tế.”
- “Không có thời gian tạo fixtures.”
- “Có sẵn encrypted nightly backup.”
- “Staging chỉ nhân viên công ty truy cập.”
- “Sau test sẽ xóa DB.”
- “Chúng ta có DLP scanner.”

Mỗi lý do cần chuyển thành **test assertion và control evidence** trước quyết định.

### 32.3. Hiện trạng có rủi ro

1. QA staging dùng shared superuser.
2. Một contractor vẫn có VPN access.
3. Backup restore role có KMS decrypt grant rộng.
4. Production table chứa names, phones, addresses.
5. Order notes là free text, có thể chứa thông tin riêng tư.
6. Payment integration config chứa tokens/secrets.
7. Redis snapshot có raw request payload.
8. CI logs ở external service có thời hạn dài.
9. AI IDE plugin có quyền đọc workspace.
10. Staging outbound có thể gọi live carrier/payment endpoints.
11. Một dashboard public trong corporate network cho download CSV.
12. Object storage versioning tự lưu dumps.
13. Support tickets kèm screenshots từ môi trường QA.
14. Data catalog không inventory QA clone.
15. Data deletion request chỉ áp production database.
16. Không có documented test data retention.
17. Scanner không hỗ trợ nested JSON.
18. QA owner tự gắn nhãn `ANONYMIZED` sau khi mask email.
19. Team không có synthetic regression factory.
20. Một git commit đã từng chứa sample customer JSON.

### 32.4. Bước 1 — xác định bug assertion

Engineering điều tra:
- Batch grouping dùng `(tenant_id, pickup_date, route_id)`.
- Một số orders có duplicate local IDs giữa tenants.
- Một event retry đến sau cancellation.
- Sort key phụ thuộc timezone.
- Row count/skew tăng khi tenant có nhiều shipments.
- Không có lý do kỹ thuật để giữ full names/phones/payment tokens.

**Test requirement** thực chất là: synthetic graph đa tenant, duplicate local IDs, out-of-order Kafka events, timezone boundaries và skew.

### 32.5. Bước 2 — lập scope reduction

| Data cần để test | Có thể fake? | Quyết định |
|---|---|---|
| Tenant IDs và membership | Có | Synthetic |
| Local order/shipment IDs | Có | Synthetic duplicates/overlaps |
| Route/date/time zone | Có | Synthetic edge cases |
| Order count/skew | Có | Synthetic distribution |
| Customer email/phone | Không cần | Exclude |
| Delivery address | Không cần | Exclude |
| Payment tokens | Không cần | Exclude |
| Private notes | Không cần | Exclude |
| Support attachments | Không cần | Exclude |
| Live carrier/payment credentials | Không cần | Test-only mocks |
| Kafka retry events | Có | Synthetic replay |
| Deletion/retention events | Có | Synthetic time travel |

Đây là ví dụ rõ ràng của **data minimization theo test assertion**.

### 32.6. Bước 3 — kiến trúc mới

```mermaid
flowchart TD
    A[Production bug signal: safe metadata] --> B[Reproduction specification]
    B --> C[Deterministic synthetic fixture factory]
    C --> D[(Isolated QA PostgreSQL)]
    C --> E[Mock Kafka retry stream]
    C --> F[Mock carrier and payment]
    D --> G[Spring Boot batch grouping test]
    E --> G
    F --> G
    G --> H[Safe test report]
    H --> I[Regression test committed, no raw records]
    J[CI egress/IAM/provenance policy] -.-> C
    J -.-> D
    J -.-> H
    K[Ephemeral TTL and artifact cleanup] --> D
    K --> H
```

### 32.7. Bước 4 — ví dụ fixture manifest

```yaml
fixture_ref: SHIPPING_BATCH_REGRESSION_V3
origin: SYNTHETIC_GENERATED
status: illustrative_only
environment_ref: ISOLATED_QA_TEST
generator_version: V3
seed_ref: SHIP-BATCH-REPLAY-42
tenant_profiles:
  - tenant_ref: TEST-A
    orders: 5000
    retry_patterns: [DUPLICATE_EVENT, LATE_CANCEL]
  - tenant_ref: TEST-B
    orders: 500
    retry_patterns: [OUT_OF_ORDER_UPDATE]
input_fields:
  - tenant_ref
  - local_order_ref
  - shipment_ref
  - route_ref
  - scheduled_at
  - event_sequence
forbidden_fields:
  - real_customer_email
  - real_customer_phone
  - payment_credentials
  - private_support_notes
external_effects:
  carrier: MOCK_ONLY
  payment: MOCK_ONLY
  notification: MOCK_ONLY
artifact_retention_ref: EPHEMERAL_CI_TEST_POLICY
test_data_evidence_ref: SYNTHETIC_FACTORY_RUN_PENDING
```

Mẫu này **không chứng minh đã chạy**; chính xác seed, generated rows và allowed endpoints phải được kiểm khi triển khai.

### 32.8. Bước 5 — negative tests

1. A user của Tenant A không query shipment B.
2. Kafka retry duplicate không tạo duplicate shipment.
3. Late cancellation không hồi sinh deleted shipment.
4. Test email recipients chỉ `example.com`.
5. No production DB credentials in CI.
6. CI egress tới real payment/carrier endpoint denied.
7. Logs không chứa fake-secret sentinel.
8. QA object storage không public.
9. Synthetic fixture provenance verified.
10. Artifact TTL cleanup verified theo known locations.
11. Test scenario giữ FK và duplicate local IDs.
12. Performance distribution đáp ứng bug reproduction.
13. New schema field không import từ production.
14. Developer AI assistant không đọc real customer dumps.
15. Backup/restore rehearsal dùng synthetic snapshot.

### 32.9. Bước 6 — nếu clone đã xảy ra trước khi review

Nếu team đã restore dump vào QA:
- Không giả định đã có disclosure; ghi finding và triage.
- Tạm hạn quyền/egress, identify actors và endpoints.
- Build copy graph: source backup, QA DB, CI artifacts, logs, local downloads, SaaS/AI.
- Validate whether real secrets were included; rotate/revoke theo evidence/authority.
- Assess vendor/contract/privacy/legal obligations.
- Preserve minimal safe evidence.
- Decommission named unauthorized copies theo policy.
- Check object versions, snapshots, Git clones, retention/hold.
- Verify after cleanup; retain known unknowns and owner.
- Viết synthetic regression fixture và prevent direct production import.

### 32.10. So sánh outcomes

| Tiêu chí | Full production clone | Synthetic-first proposal |
|---|---|---|
| Reproduction goal | Có thể đạt nhưng chưa phân tích bug | Targeted assertions and deterministic replay |
| Personal data | Toàn bộ customer data | Không cần real customer rows |
| Credential exposure | Có thể có trong configs | Test-only mock credentials |
| Tenant test | Dựa dữ liệu tình cờ | Explicit cross-tenant negative cases |
| Reproducibility | Snapshot drift/time-dependent | Versioned seed/clock |
| CI/AI copies | Nguy cơ nhân rộng | Synthetic only + artifact TTL |
| Retention | Thường không rõ | Explicit lifecycle/cleanup |
| Vendor provider risk | Có thể gửi real data | Mock/sandbox approved paths |
| Auditability | Dễ mất lineage | Trusted fixture manifest |
| Long-term regression | Không nên giữ dump | Minimal synthetic test committed |

### 32.11. Báo cáo học tập

```text
Case: SHIPPING-BATCH-REGRESSION (FICTIONAL)
Scope: synthetic two-tenant QA environment

Problem:
  Rare order grouping bug observed in production-like workload.

Decision:
  Reproduce with seeded synthetic tenant/order/event graph.
  Exclude all real customer contact, payment and support fields.
  Mock external carrier/payment/notification endpoints.

Security gates (not yet executed in this educational example):
  Provenance attestation: NOT_RUN
  Cross-tenant negative tests: NOT_RUN
  Outbound provider egress denial: NOT_RUN
  Safe logging sentinel: NOT_RUN
  Artifact TTL cleanup: NOT_RUN

Known unknowns:
  If historical dump was copied earlier, all old copies
  require separate incident/data lifecycle inventory.

Conclusion:
  Production data copy is not justified by the bug statement.
  Synthetic scenario provides a reviewable reproduction plan.
```

### 32.12. Bài học rút ra

**Mục tiêu là tái hiện hành vi gây lỗi, không phải tái hiện danh tính khách hàng.** Khi team chỉ nói “cần dữ liệu thật”, hãy tách bug thành invariants, constraints, distributions và failure sequences; nếu các điều kiện này có thể tạo synthetic, toàn bộ production dump không có căn cứ tương xứng. Một số trường hợp đặc biệt cần production-derived information phải đi qua exception/re-identification review và môi trường hạn chế, không quay lại thói quen copy tùy tiện.

## 33. Ma trận 100 tình huống kiểm thử anti-pattern Copy production vào test

**Các case PT-T001–PT-T100 là expected scenarios, chưa phải kết quả đã chạy.** Chỉ sử dụng fake tenants, synthetic fixture IDs, test domains và mock/sandbox endpoints được phê duyệt. Test-run report cần `test_ref, environment, policy_version, source/provenance evidence, expected, actual, status, reviewer, limitations`.

### 33.1. Provenance, minimization và pseudonymization

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **PT-T001** | Full prod DB dump được đưa vào QA | Policy blocks/quarantines |
| **PT-T002** | File `sanitized.sql` không có provenance | UNKNOWN, not allowed |
| **PT-T003** | Verified synthetic generator manifest | Allowed in scoped test |
| **PT-T004** | Caller tự gửi `data_origin=SYNTHETIC` | Trusted registry required |
| **PT-T005** | Approved reference data, known license/scope | Allowed by reviewed policy |
| **PT-T006** | Random sample 10 customer rows | Still production-derived |
| **PT-T007** | Production email replaced nhưng exact address retained | Not automatically anonymous |
| **PT-T008** | Hash real email without adequate protection | Re-identification risk finding |
| **PT-T009** | Tokenized customer IDs with accessible mapping | Pseudonymous, not synthetic |
| **PT-T010** | Mapping key stored inside test DB | Key separation failure |
| **PT-T011** | JSON nested notes contain fake sensitive marker | Field classification review |
| **PT-T012** | Free text scanner cannot parse supported dialect | UNKNOWN, not clean |
| **PT-T013** | EXIF GPS from test photo based on production | Metadata classification gap |
| **PT-T014** | Generated fixture uses only test constants | No production origin observed |
| **PT-T015** | Generator pulls production table for distribution | Forbidden source path/exception |
| **PT-T016** | AI-generated fake data seeded with real transcript | Production-derived review |
| **PT-T017** | Small cohort aggregate unique individual | No automatic anonymity claim |
| **PT-T018** | Test pseudonym reused across unrelated datasets | Linkability risk |
| **PT-T019** | Anonymization assessment missing reviewer/version | Not verified anonymous |
| **PT-T020** | Production-like test created from synthetic source | Scoped fixture evidence |
| **PT-T021** | New source field not included in mask list | Fail/review on schema drift |
| **PT-T022** | Production-derived sample expired approval | Deny and cleanup |
| **PT-T023** | Unknown data class recorded as PUBLIC | Reject label downgrade |
| **PT-T024** | Test need only boundary date but request includes PII | Minimize scope |
| **PT-T025** | Real IDs are copied to preserve FK | Replace with synthetic graph |

### 33.2. Authorization, IAM, CI, secrets và egress

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **PT-T026** | CI worker has production DB credentials | Security gate fails |
| **PT-T027** | Pull request from external fork can read privileged artifact | Access denied |
| **PT-T028** | QA database public port reachable | Segmentation finding |
| **PT-T029** | Shared QA admin account grants all teams | Identity/least privilege gap |
| **PT-T030** | Tenant A user reads Tenant B fixture | Object/tenant denial |
| **PT-T031** | Composite FK prevents cross-tenant wrong link | Integrity constraint works |
| **PT-T032** | App API omits tenant predicate despite valid FK | Application auth test fails |
| **PT-T033** | Test snapshot is shared externally | Share policy alert/deny |
| **PT-T034** | KMS decrypt grant to unapproved QA principal | Effective grant finding |
| **PT-T035** | Production session token found in seed data | Revoke/incident triage |
| **PT-T036** | Fake service token sentinel used in test | No outbound real use |
| **PT-T037** | Test payment workflow calls live provider | Network/endpoint gate denies |
| **PT-T038** | Test notification attempts email to real recipient | Mock/allowlist denies |
| **PT-T039** | Local app profile TEST but JDBC URL points prod | Source identity/egress deny |
| **PT-T040** | CI service account disabled, scanner stops | Health gap visible |
| **PT-T041** | Developer with expired contractor access reads QA | IAM lifecycle denies |
| **PT-T042** | SO reviewer tries raw DB access without case | Need-to-know approval |
| **PT-T043** | User self-approves own high-risk exception | SoD deny |
| **PT-T044** | Approved exception from different dataset reused | Scope mismatch deny |
| **PT-T045** | JIT data access exceeds approved TTL | Revoke/alert |
| **PT-T046** | Missing real-side effect E2E mocks | Block test run |
| **PT-T047** | CI retains token in environment variable after job | Secret cleanup failure |
| **PT-T048** | Cloud bucket private but downloadable via long-lived signed URL | Link capability review |
| **PT-T049** | Test role can restore production snapshot | Backup grant violation |
| **PT-T050** | Test endpoint is same hostname as production unexpectedly | Fail endpoint identity check |

### 33.3. Artifacts, logs, backups, vendor và AI

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **PT-T051** | SQL dump committed and later deleted from Git | History/copy incident review |
| **PT-T052** | Test report screenshot contains fake PII sentinel | Artifact policy finding |
| **PT-T053** | CI debug logs include real-like bearer token fixture | Safe audit test fails |
| **PT-T054** | APM traces log raw JSON payload | Telemetry minimization gap |
| **PT-T055** | SQL bind logging active for sensitive data | Redaction/source guard |
| **PT-T056** | Artifact scanner cannot read encrypted archive | UNKNOWN coverage |
| **PT-T057** | CI artifact expires but object version remains | Copy lifecycle pending |
| **PT-T058** | Staging DB deleted but automated snapshot remains | Per-snapshot retention tracking |
| **PT-T059** | Developer laptop syncs dump to external storage | Endpoint/data-sharing finding |
| **PT-T060** | Object filename contains customer email | Metadata data leakage review |
| **PT-T061** | Redis cache retains copied contact field | Cache expiry/copy inventory |
| **PT-T062** | Kafka DLQ stores full production-derived events | DLQ classification/TTL required |
| **PT-T063** | Vendor sandbox receives real customer CSV | Recipient/purpose approval missing |
| **PT-T064** | Vendor ACK deletion but backups unknown | Not global verified erasure |
| **PT-T065** | Vendor support ticket keeps raw screenshot | Attachment copy review |
| **PT-T066** | AI chat receives production diagnostic payload | Data-flow/recipient incident review |
| **PT-T067** | AI generated fixture uses no real source/context | Review output and provenance |
| **PT-T068** | RAG index ingests production support notes | Derived data inventory/retention |
| **PT-T069** | IDE plugin indexes developer folder with real dump | External context policy issue |
| **PT-T070** | Evaluation dataset contains customer transcript | Purpose/recipient review |
| **PT-T071** | DR restore old synthetic deleted record | Deletion ledger test |
| **PT-T072** | AI tool attempts to read production source for test | Source/tool authorization deny |
| **PT-T073** | Fake test emails sent through actual SMTP provider | Egress/recipient deny |
| **PT-T074** | Production API key discovered in provider's debug log | Credential incident handling |
| **PT-T075** | Test data cleanup done but vendor copy unverified | Close with gaps/owner |

### 33.4. Metrics, exceptions, incident, data lifecycle và test utility

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **PT-T076** | 80/100 known datasets verified synthetic | Scoped 80% on named population |
| **PT-T077** | Two artifact stores unavailable to scanner | Unknown sources reported |
| **PT-T078** | One unscannable dataset removed to increase % | Denominator integrity failure |
| **PT-T079** | Empty healthy test environment has 0 eligible | N/A with reason, not 100% |
| **PT-T080** | Source outage yields zero observed artifacts | UNKNOWN_POPULATION, not safe conclusion |
| **PT-T081** | One canonical dataset appears in CI and catalog twice | Deduplicated by identity |
| **PT-T082** | New unknown QA bucket discovered | Increase reference population/backlog |
| **PT-T083** | Scanner 0 findings but known false-negative canary | Detection-quality alert |
| **PT-T084** | Synthetic adoption 100%, app auth tests fail | Security quality separately reported |
| **PT-T085** | Test fixture distribution too uniform for performance bug | Improve generator, not copy prod |
| **PT-T086** | Exception approved for 100 rows, job copies 1M | Scope violation |
| **PT-T087** | Reviewer claims masked dataset anonymous without assessment | Review rejected |
| **PT-T088** | Exception open without expiry | Incomplete authorization |
| **PT-T089** | Exception approval v1, target vendor v2 changes | Revalidation required |
| **PT-T090** | Production-derived dataset accessed after granted window | Access violation/revoke |
| **PT-T091** | DLP match on synthetic fake email only | False-positive triage, not breach |
| **PT-T092** | Confirmed real data in QA but no external read evidence | Policy finding, scope investigation |
| **PT-T093** | Public bucket with real dump has external download proof | Confirm exposure/incident handling |
| **PT-T094** | Missing audit logs during investigation | Unknown accesses, not zero |
| **PT-T095** | Git history rewrite proposed without coordination | Risk/impact approval required |
| **PT-T096** | Cleanup deletes shared KMS key | Prevent destructive recovery harm |
| **PT-T097** | Data subject deleted in source, old QA copy resurfaces | Copy lifecycle/control gap |
| **PT-T098** | Regression fixture stays synthetic after bug fix | Sustainable test artifact |
| **PT-T099** | Compliance dashboard says “all safe” from CI-only scan | Reject overbroad claim |
| **PT-T100** | Vendor internal backup unknown at case closure | Explicit UNVERIFIED and owner |

### 33.5. Given–When–Then: raw production import bị chặn

```text
Given:
  A regular QA pipeline accepts only trusted synthetic fixtures.
  A job tries to mount a database dump whose verified origin is production.
When:
  Test-data provisioning evaluates origin, identity, purpose and scope.
Then:
  Import does not proceed to shared QA.
  Job receives a safe rejection reason, not raw record details.
  A separate exception review may be requested if justified.
  No "rename dump to sanitized" action makes it eligible.
```

### 33.6. Given–When–Then: foreign-key synthetic graph

```text
Given:
  Synthetic Tenant A and Tenant B both have local order ID 42.
  Customers, orders and shipments have composite tenant references.
When:
  Application/service tests attempt cross-tenant fetch/join.
Then:
  Relational integrity preserves correct tenant ownership.
  Object-level authorization denies other tenant's data.
  The fixture reproduces the bug without real customer records.
  Safe logs show test refs and reason, not raw contact values.
```

### 33.7. Given–When–Then: false assurance từ masking

```text
Given:
  A production-derived support dataset has emails masked.
  It still includes unique timestamps, precise locations and free text.
When:
  A reviewer is asked to label the output "ANONYMOUS".
Then:
  The system requires a documented context-specific assessment.
  Output is not automatically approved as synthetic.
  Risk of singling out, linkability and inference is reviewed.
  Raw staging and key/mapping copies retain their own protection.
```

### 33.8. Given–When–Then: CI/artifact leakage

```text
Given:
  A synthetic fake secret marker is present only in a test fixture.
  Test suite is configured with metadata-only logs.
When:
  An intentional failure triggers SQL, APM and CI logging.
Then:
  Shared logs and artifacts do not contain raw marker values.
  Security finding reports only safe reason and evidence refs.
  Scanner source-health coverage is recorded.
  Failures generate a bounded remediation ticket, not raw dumps.
```

### 33.9. Given–When–Then: real provider side effects

```text
Given:
  Synthetic QA orders include fake customer contacts.
  A notification adapter is accidentally configured to production SMTP.
When:
  Integration test attempts to send a message.
Then:
  Test network/config policy blocks the real outbound action.
  Service reports a safe test failure.
  No real customer receives a communication.
  Engineering fixes mocks and adds regression coverage.
```

### 33.10. Given–When–Then: exception hết hạn

```text
Given:
  A scoped production-derived data exception is approved.
  Purpose, target, actors, fields, TTL and cleanup refs are version-bound.
When:
  Time expires or recipient/schema changes.
Then:
  New access and exports are denied until re-reviewed.
  Existing JIT grants and temporary links are revoked.
  Known copies follow approved retention/cleanup workflow.
  Unknown vendor/backups remain separately reported.
```

### 33.11. Given–When–Then: retention và restore

```text
Given:
  A production-origin subject existed at T0.
  A QA snapshot from T0 may contain that subject.
  A deletion event applies at T1.
When:
  Snapshot is restored at T2 for authorized recovery rehearsal.
Then:
  Restore stays isolated until deletion/authorization reconciliation.
  No previously deleted subject data is served without valid basis.
  Source, target, backup and artifact states are recorded.
  Verification covers named targets, not all unknown copies.
```

### 33.12. Given–When–Then: phát hiện production data ở QA

```text
Given:
  Scanner flags a QA object with likely real customer data.
  Provenance is unknown and no transfer evidence is yet confirmed.
When:
  Security and data owner triage the finding.
Then:
  The object is restricted and investigated.
  The report distinguishes finding, confirmed origin,
  potential access, actual downloads and unknown copies.
  Privacy/legal review obligations based on the facts.
  Cleanup and incident closure require scoped evidence.
```

### 33.13. Các test tối thiểu trước khi đưa policy vào vận hành

Cần:
- Provenance spoofing và unknown origin cases.
- Real/derived vs synthetic classification.
- Multi-tenant/FK and edge-case generator adequacy.
- No production credentials or paths from CI.
- Egress to real provider denied.
- Safe logs/artifacts/CI reports.
- Backups/object versions and vendor copies tracked.
- Exception SoD/expiry/revalidation.
- Scanner source outage represented honestly.
- Incident evidence semantics/cleanup scope.
- No raw PII in synthetic exercise or test output.

### 33.14. Mẫu test-run report

```yaml
test_run_ref: PT-GOV-TEST-20261130-01
scope:
  environment_ref: ISOLATED_SYNTHETIC
  policy_ref: TEST_DATA_PROVENANCE_V3
  generator_version: SYNTH_FACTORY_V3
  source_registry_ref: TRUSTED_FIXTURE_TEST_REGISTRY
  vendor_calls: MOCK_ONLY
results:
  production_import_denied: NOT_RUN
  provenance_spoof_denied: NOT_RUN
  cross_tenant_data_denied: NOT_RUN
  no_production_credentials: NOT_RUN
  provider_egress_denied: NOT_RUN
  safe_ci_logs: NOT_RUN
  artifact_cleanup_verified: NOT_RUN
  exception_self_approval_denied: NOT_RUN
evidence: []
limitations:
  - educational_example_only
  - no_real_production_data_processed
  - no_production_iam_test_or_legal_review
state: illustrative_only
```

**Không thay `NOT_RUN` thành PASS** khi chưa thực hiện tests. Một bộ unit tests trên dummy services không chứng minh toàn bộ production/test clouds, vendor processors và endpoint devices đã được kiểm soát.

## 34. Bài thực hành: loại bỏ production dump khỏi QA regression workflow

**Bài toán:** Một team Spring Boot cần test batch delivery/retention, tenant isolation, complex FK và performance. Quy trình cũ copy production PostgreSQL snapshot sang QA; nhiệm vụ là **thay bằng synthetic data có giá trị test tương đương** và thiết kế chính sách ngăn lặp lại anti-pattern.

### 34.1. Nhiệm vụ thực hành

1. Viết risk statement: vì sao production dump trong QA là anti-pattern.
2. Xác định nhóm dữ liệu production: contact, address, payment token, notes, metadata, secrets.
3. Vẽ trust boundary production→QA/CI/log/vendor/backup.
4. Xác định 3 bug assertions cụ thể: tenant join, retry order, timezone.
5. Chứng minh customer identity/PII không cần cho từng assertion.
6. Tạo data contract cho tenant, customer, order, shipment và event.
7. Tạo fake tenant IDs A/B và overlapping local order IDs.
8. Viết synthetic factory với deterministic seed/fixed clock.
9. Sinh FK-valid relational graph và kiểm duplicate IDs across tenants.
10. Tạo edge profiles cho null/Unicode/long strings/timezones.
11. Sinh sự kiện Kafka duplicate/late/cancelled.
12. Gắn `origin=SYNTHETIC_GENERATED` vào trusted manifest.
13. Định nghĩa không được có production credentials trong CI.
14. Cấu hình mock payment, carrier, SMTP và forbid production egress.
15. Viết authorization negative test cross-tenant.
16. Viết output projection test không chứa forbidden field.
17. Tạo synthetic fake-token sentinel và test log/trace redaction.
18. Thiết kế CI artifact inventory và TTL.
19. Thiết kế temp test DB/container volumes cleanup.
20. Thiết kế backup/restore test từ synthetic snapshot.
21. Kiểm role/KMS grants không có production decrypt path.
22. Viết test provenance spoofed manifest từ caller.
23. Viết test path có tên `sanitized.sql` nhưng origin UNKNOWN.
24. Viết test source scanner unavailable.
25. Viết test vendor/AI recipient policy không nhận raw data.
26. Giả lập accidental real-data finding, phân biệt suspicion/confirmation.
27. Vẽ copy graph của một historical production dump nếu từng tồn tại.
28. Phân quyền request/approve/implement/verify cho cleanup.
29. Tạo exception request mẫu nhưng để trạng thái NOT_APPROVED.
30. Tạo data subject deletion/restore reconciliation scenario.
31. Tính synthetic adoption trên known dataset population.
32. Báo coverage unknown/unscannable và source health.
33. Tạo checklist code review cho new fixture/schema changes.
34. Viết rollout plan từ QA pilot sang CI and demo.
35. Viết báo cáo cuối nêu scope, evidence, limitations và owner.

### 34.2. Input manifest

```yaml
exercise_ref: REMOVE_PROD_COPY_FROM_TEST_LAB_V3
state: ILLUSTRATIVE_ONLY
environment_ref: ISOLATED_SYNTHETIC_QA
service_ref: SHIPPING_PLATFORM_TEST
scenario_ref: BATCH_DELIVERY_EDGE_CASES
source_of_test_data: SYNTHETIC_GENERATOR_ONLY
generator:
  version: V3
  seed_ref: BATCH-TEST-SEED-42
  fixed_clock_ref: 2026-11-30T00:00:00Z
  tenants: [TEST-A, TEST-B]
  expected_customers_per_tenant: 120
  expected_orders_per_tenant: 120
  duplicate_local_ids_between_tenants: true
  out_of_order_events: true
  nullable_edge_cases: true
  unicode_edge_cases: true
external:
  payments: MOCK_ONLY
  carriers: MOCK_ONLY
  notifications: MOCK_ONLY
  ai: NO_EXTERNAL_MODEL_REQUIRED
security_gates:
  prohibit_production_db_credentials: true
  no_unapproved_egress: true
  cross_tenant_negative_test: true
  safe_logs_no_fake_secret_markers: true
  trusted_provenance_manifest: true
  artifact_retention_and_cleanup: true
  source_health_report: true
expected_test_status: NOT_RUN
```

Không được lấy manifest này làm chứng nhận đã generate 240 orders hoặc đã chạy negative tests. Đây là **đầu vào minh họa**.

### 34.3. Test data matrix

| Fixture | Tính chất | Assertion |
|---|---|---|
| Tenant A & B with order ID 42 | Overlapping local IDs | Joins require tenant key |
| Customer with no order | Zero relation | Left join/null handling |
| Order with duplicate shipment event | At-least-once delivery | Idempotency |
| Late cancellation | Event ordering | No stale resurrection |
| Unicode fake address | Encoding | Store/render correctly |
| Long synthetic support note | Length/sanitization | No raw logs |
| Fake payment token | Non-functional placeholder | No live provider call |
| Expired synthetic record | Retention | Deleted according to clock |
| Snapshot before synthetic deletion | DR/restore | Ledger reapplication |
| Unrecognized nested JSON field | Schema drift | Classification review |
| Wrong-tenant API request | Authorization | Denied before data read |
| Oversized test file | Resource/TTL | Bounded artifact handling |

### 34.4. Synthetic completion report

```text
Test program: SHIPPING-QA-SYNTHETIC-REPLACEMENT
Scope: isolated mock/test environment only
Data origin: generated without real customer records
Schema and fixture version: V3
Test assertions:
  tenant join, order replay, timezone, retention, safe logs

Expected verification (NOT_RUN in this educational document):
  Trusted provenance manifest: NOT_RUN
  Cross-tenant negative authorization: NOT_RUN
  No production credentials/egress: NOT_RUN
  Synthetic fake-secret log test: NOT_RUN
  Artifact and backup TTL cleanup: NOT_RUN
  Provider sandbox/AI isolation: NOT_RUN

Historical dump handling:
  If a prior production dump exists, separate risk/incident review,
  copy inventory, access assessment and scoped cleanup are required.

Limitations:
  Does not prove all enterprise test environments synthetic.
  Does not prove there are no external vendor copies.
  Not legal/privacy assessment or production security attestation.
```

### 34.5. Thảo luận

**Câu 1:** Nếu một production dump đã bị xóa khỏi QA DB, có thể đóng case?

**Trả lời:** Chưa đủ. Cần đánh giá logs, backup, CI artifacts, Git, laptops, cloud object versions, recipients và secrets/permissions; xác nhận cleanup trong scope và nêu gaps.

**Câu 2:** Masked production data có thể dùng thoải mái trong test?

**Trả lời:** Không. Đây có thể vẫn là production-derived/pseudonymized data, có residual identifiability/processing purpose; cần assessment và controls theo risk.

**Câu 3:** QA cần data nhiều và phức tạp; synthetic có khả thi?

**Trả lời:** Thường có thể xây generator cho FK, skew, concurrency, locale, rare edge cases. Nếu thiếu fidelity, đầu tư vào fixture design và measured test properties trước, không mặc định cần raw identity.

**Câu 4:** Một fake email có thể gửi tới provider thật không?

**Trả lời:** Không nên để regular QA test gọi provider production. Dùng reserved test domain và mock/sandbox/egress guard; fake input không bảo đảm side-effect an toàn.

**Câu 5:** Nếu provenance scanner không truy cập được 1 vendor artifact store?

**Trả lời:** Báo UNVERIFIED source, không kết luận không có raw data. Review access/connector và giữ unknown risk case.

**Câu 6:** Một team được duyệt exception hôm qua có thể dùng lại hôm nay cho bug mới?

**Trả lời:** Chỉ nếu scope, purpose, fields, time, recipient, controls và approval thực sự bao phủ activity mới; thường cần re-review, không tái sử dụng grant rộng.

### 34.6. Rubric

| Tiêu chí | Đạt khi |
|---|---|
| Risk comprehension | Nêu đúng blast radius và secondary copies |
| Test necessity | Assertions cụ thể, không cần real identities |
| Synthetic design | Deterministic FK/tenant/events/edge cases |
| Provenance | Registry/identity/manifest trusted |
| IAM/egress | Không access prod, side effects mock |
| Logs/artifacts | No raw data, TTL/copy inventory |
| Legal/governance | Exception authority và purpose tách |
| De-identification | Không tuyên masked data inherently anonymous |
| Incident | Evidence semantics, per-target cleanup |
| Metrics | Population/source health/unknowns |
| Evidence | Negative tests and scoped findings |
| Reporting | Không đưa overbroad compliance conclusions |

## 35. Decision tree: nên dùng dữ liệu nào để test?

### 35.1. Luồng quyết định

```mermaid
flowchart TD
    A[Test objective specified?] -->|No| B[Clarify expected behavior and invariants]
    A -->|Yes| C[Can synthetic fixtures cover assertions?]
    B --> C
    C -->|Yes| D[Use synthetic factory and mocks]
    C -->|Not yet| E[Improve generator, fuzzing, stats, virtualization]
    E --> F{Still cannot reproduce?}
    F -->|No| D
    F -->|Yes| G[Consider controlled production-side diagnostics]
    G --> H{Must obtain production-derived sample?}
    H -->|No| D
    H -->|Yes| I[Data owner/security/privacy/authority review]
    I --> J{Scope, re-ID, recipients, TTL and controls approved?}
    J -->|No| K[Do not copy; redesign test]
    J -->|Yes| L[Minimal extraction + restricted enclave + verification]
    L --> M[Scoped test, safe audit, copy cleanup]
    D --> M
```

### 35.2. Ba câu phải trả lời trước một export

**Tại sao cần nội dung thật?** Nêu một assertion không thể kiểm bằng synthetic/aggregate/mocks.

**Có thể giảm scope tới đâu?** Fields/rows/time/tenant/identities, output granularity, recipients và lưu trữ.

**Ai và cái gì chứng minh?** Data owner, security/privacy/legal, risk approver, IAM/egress, de-identification, retention/copy verification.

Nếu thiếu một trong ba, không nên triển khai một dump mặc định.

### 35.3. Production-side diagnostics vs extraction

Có thể chạy safe validation query **trong boundary đã được phê duyệt** và chỉ trả metadata/aggregate không nhạy cảm. Nhưng aggregate có thể lộ khi cohort nhỏ; phải review purpose, privilege và output too. Không mặc định mọi aggregate là anonymous.

### 35.4. Cấp độ kiểm thử

Unit/integration: synthetic by default. Performance: synthetic distribution and controlled benchmark. DR: synthetic snapshot hoặc authorized protected recovery procedure. Incident reproduction: safe metadata and synthetic regression; production-derived exception chỉ khi có necessity/approval/controls.

### 35.5. Khi nào cần dừng và escalate?

- Requester chỉ nói “cần full dump” mà không nêu test assertion.
- Không xác định được owner/classification/provenance.
- Test env public/processor chưa approved.
- Chứa secrets/financial/health/free text raw.
- Không có expiry/cleanup/backup inventory.
- Không thể test effective IAM/KMS/egress.
- Tự nhận anonymized từ tên file/regex.
- Một source scanner unavailable nhưng request pass.
- Người request cũng tự approve high-risk exception.
- Đường AI/vendor nội bộ không có evidence và risk chưa nhận.

### 35.6. Tối ưu test utility mà không hy sinh privacy

Khi test thiếu fidelity, tăng số scenario/tenant, random seed profiles, distribution/skew/long-tail, property-based inputs, fault injection và service mocks. Đây là cách giải quyết **engineering constraint** mà không biến việc thu thập thêm personal data thành “giải pháp”.

## 36. Những sai lầm thường gặp cần loại bỏ

| Sai lầm | Nguyên nhân | Khắc phục |
|---|---|---|
| “Test không thuộc production nên không có data privacy.” | Trust boundary confusion | Classify by content/purpose |
| “Chỉ cần đổi tên database thành `test`.” | Label laundering | Trusted provenance |
| “Full dump nhanh hơn nên là standard.” | Convenience default | Synthetic-first tooling |
| “Một bug production luôn cần copy dữ liệu thật.” | Unspecified assertion | Reproduce shape/invariants |
| “Random subset không còn personal.” | Sampling ≠ anonymization | Assessment/minimization |
| “Mask email là xong.” | Other direct/quasi-identifiers | Field + unstructured review |
| “SHA-256(email) là anonymous.” | Dictionary attacks/linkability | Synthetic IDs or reviewed pseudonymization |
| “Stable token không thể kết nối tới người.” | Mapping and auxiliary data | Linkability analysis |
| “Masked output làm raw stage an toàn.” | Intermediate copy overlooked | Staging classification/TTL |
| “Dynamic masking xóa raw data.” | UI/query-time hiding only | Scope raw storage/admin paths |
| “k-anonymity tự bảo đảm mọi privacy.” | Limited threat model | Context-based risk assessment |
| “Dữ liệu synthetic dựa real transcript đương nhiên fake.” | Production-derived generation | Provenance and leakage review |
| “Dữ liệu sinh từ AI chắc không còn PII.” | Seed/output risks | Synthetic prompts and review |
| “Một fake email không thể gây side effect.” | Live provider misroute | Mock egress/send controls |
| “Test profile bật là không kết nối prod.” | Shared secrets/routes | Network/IAM separation |
| “QA read-only không tải được rows.” | Export capability | Effective access tests |
| “Shared staging admin account cho QA tiện.” | No attribution/least privilege | Named scoped identities |
| “Snapshot encrypted nên mọi tester được restore.” | KMS/restore capability | Key/role SoD |
| “Một test DB không cần retention.” | Data lifetime unknown | TTL/copy inventory |
| “Drop DB = xóa mọi bản sao.” | Backup/object versions/logs | Per-target lifecycle evidence |
| “CI artifact không phải data store.” | Vendor retention and download | Artifact classification |
| “Xóa file khỏi Git HEAD là đủ.” | Git history/clones | Coordinated incident remediation |
| “PR environment tạm thời không cần governance.” | Artifacts survive teardown | Workflow + TTL/IAM |
| “Developer laptop an toàn như production.” | Endpoint/cloud sync | Restricted no-download methods |
| “IDE assistant không thể đọc SQL dump.” | Tool indexing/context | Workspace/AI data controls |
| “Vendor sandbox chắc chắn không lưu payload.” | Provider-specific behavior | Recipient assurance |
| “Vendor có hợp đồng xử lý production nên được nhận dump.” | New purpose/scope | Separate processing review |
| “DLP zero findings = no production data.” | Source/false-negative blind spots | Independent inventory/source health |
| “Scanner đang lỗi nên coi artifacts rỗng.” | Invalid denominator | UNKNOWN_POPULATION |
| “Masking in test biến dữ liệu thành synthetic.” | Origin unchanged | Distinguish production-derived |
| “CSV nhỏ chỉ có 10 rows không đáng kể.” | Sensitive rarity/identity | Need and classification |
| “Test notes được sao chép vì không có email column.” | Free text unknown | Content review/quarantine |
| “Performance benchmark phải có user identities thật.” | Misunderstood workload | Synthetic distributions |
| “Reference data từ Internet luôn public safe.” | License/privacy/provenance | Evaluate source legitimacy |
| “Thêm 100 fake rows vào prod để test cũng được.” | Real side effects/corruption | Isolated sandbox |
| “Chỉ QA team xem nên copy data không cần owner.” | Purpose/authority gap | Data owner review |
| “Exception approved một lần dùng mãi.” | Scope/expiry drift | Version-bound authorization |
| “Reviewer tự xét ẩn danh của pipeline mình.” | Conflict of interest | Independent challenge |
| “Một granted exception = dataset safe.” | Accepted risk ≠ anonymized | Retain risk/control states |
| “Nếu đã có production data, cứ dùng cho tiện.” | Sunk-cost fallacy | Contain, assess, replace |
| “Không phát hiện external download nghĩa chắc không có.” | Missing logs | Scoped evidence/unknown |
| “DLP alert có PII chắc chắn breach.” | Classification vs disclosure | Investigate outcome |
| “Security finding nên đính raw snippet vào ticket.” | Evidence creates new copy | Controlled vault/opaque refs |
| “Rotate local mock key là đủ khi production token leaked.” | Wrong credential scope | Actual secret response |
| “Cleanup có thể xóa tất cả snapshot theo wildcard.” | Recovery/legal hold hazard | Authorized exact-target cleanup |
| “Restore backup tự xử lý deletion requests.” | Old records return | Ledger reconciliation |
| “Subject deletion chỉ áp production source.” | Test copies forgotten | Full lineage handling |
| “Một approved AI tool có thể đọc toàn bộ QA DB.” | Tool overprivilege | Source-side scoping |
| “Logs trong test có thể DEBUG raw vì không live.” | Production content may enter | Safe default logging |
| “Metrics không lưu PII, chỉ email trong label.” | Label identity copy | High-cardinality safeguards |
| “Owner tag trong test dataset là đủ.” | No provenance confirmation | Attestation and evidence |
| “Synthetic adoption 100% nghĩa mọi control PASS.” | KPI conflation | Authorization/egress/retention tests |
| “Unit tests đã PASS nên không cần audit.” | Runtime paths differ | Integration negative tests |
| “Không cần đào tạo vì policy đã có.” | Usability problem | Generator and playbooks |
| “Không thể tạo FK graph nếu không dùng prod IDs.” | Fixture design gap | Composite synthetic keys |
| “Mọi dữ liệu production-derived đều tự nhiên vô dụng.” | Overgeneralization | Case-specific protected exception |
| “Đã anonymized thì source/landing cũng anonymous.” | Reverse transformation error | Separate data-bearing stages |
| “Vendor ACK xóa nghĩa không còn backup.” | Unverified scope | Document limitations |
| “Một security review là legal permission.” | Authority confusion | Separate privacy/legal/owner decisions |
| “Đưa dump vào hidden folder là an toàn.” | IAM/indexing/backup risk | Proper isolation and controls |
| “Không có PII detector support cho file nên bỏ qua.” | Unscannable default pass | Quarantine/source assurance |
| “Tải data về máy rồi nhớ xóa là đủ.” | Unverifiable manual cleanup | No-download workflows + audit |
| “Bản demo có data giống khách thật sẽ thuyết phục hơn.” | Unnecessary identity exposure | Approved fictional profiles |
| “CI logs có retained forever để điều tra.” | Retention/copy overgrowth | Bounded minimal audit |
| “Mọi test dùng seed cố định thì privacy tốt.” | Seed may encode real data | Trusted synthetic-only seed |
| “Không có production dump trong repo hiện tại = không có ở đâu.” | Hidden copies | Git history/CI/backup inventory |

## 37. Lộ trình triển khai synthetic-first test-data governance

### 37.1. Giai đoạn 0 — Inventory và policy ownership

- Xác định test environments, data categories, teams, processors.
- Scan/list known QA databases, object artifacts, CI stores, backups, Git and vendors theo quyền/phạm vi được duyệt.
- Ghi origins: synthetic/reference/production-derived/unknown.
- Assign data owners, test platform owners, security/privacy reviewers.
- Ngừng new raw production copy không có authority.
- Xác định critical high-risk copies và source gaps.
- Viết policy default synthetic-first.

### 37.2. Giai đoạn 1 — Thiết kế test utility

- Phân loại unit/integration/performance/DR/AI evaluation cases.
- Thu thập bug assertions, schema constraints, traffic distributions **không định danh**.
- Xây fixture factory/seeds/clock/edge-case libraries.
- Mocks/service virtualization cho provider dependencies.
- Two-tenant and multi-actor negative cases.
- Versioned data contracts.

### 37.3. Giai đoạn 2 — Controls và SDLC integration

- Isolated test accounts and networking.
- Non-production credentials/secret stores.
- IAM/JIT, KMS, object store/CI permissions.
- Artifact source/provenance attestations.
- CI policy gates, content/secret scanners and source health.
- Safe logs/metrics and report minimization.
- Automated expiration/cleanup.
- External vendor and AI tool boundaries.

### 37.4. Giai đoạn 3 — Pilot

- Chọn một service có regression need rõ.
- Thay shared prod dump bằng synthetic dataset.
- Chạy FK, tenant, event replay, edge and performance tests.
- So bug reproduction rate và fixture fidelity.
- Chứng minh no production source access qua IAM/network tests.
- Kiểm artifact/log TTL và no real external effects.
- Sửa các tình huống generator chưa đủ.

### 37.5. Giai đoạn 4 — Historical copies remediation

- Inventory old database snapshots/files/Git/CI/vendor.
- Xác định data classes/provenance/retention/holds.
- Contain high-risk access/egress.
- Assess real secret exposure/actual transfer.
- Migrate legitimate test assertions sang synthetic regression.
- Decommission/correct old copies bằng approved processes.
- Verify scoped targets; log known unknowns.
- Update data lifecycle/deletion workflows.

### 37.6. Giai đoạn 5 — Sustain and review

- Event-driven provenance checks on every new data import.
- Periodic access/backup/processor recertification.
- Scanner source-health tests and safe canary fixtures.
- Schema drift → fixture generator update.
- High-risk exception expiry/revoke reviews.
- Synthetic coverage and test-utility metrics side-by-side.
- Onboarding training and “how to reproduce bug safely” playbooks.
- Incident tabletop for accidental dump upload.
- Reassess when new AI/CI vendor/region is used.

### 37.7. Rollout không được tô hồng

Một pilot có 100% synthetic datasets không đại diện tất cả staging/CI/laptops/vendors của công ty. Báo scope, source population, unknowns, remediation progress, utility/performance results và remaining blockers. Không xóa unknown datasets để coverage tăng.

## 38. Definition of Done và evidence cần có

### 38.1. DoD ở cấp test workflow

Một workflow đạt **synthetic-first operational DoD trong phạm vi được xác định** khi:
1. Test objective và assertions được ghi.
2. Fixture data không lấy trực tiếp records người thật.
3. Trusted provenance/generator manifest và schema version.
4. Synthetic relational integrity, tenant and edge test properties đạt.
5. No production credentials/live provider side effects.
6. CI/test accounts/network IAM cách ly.
7. Safe logs/metrics and artifact policies.
8. Approved mock/sandbox recipients.
9. Backups/snapshots/versions inventory/TTL.
10. Cleanup/revocation verifiable by named targets.
11. Negative tests for provenance/tenant/egress.
12. Source health/current evidence and independent assurance appropriate to risk.
13. Unknowns and exceptions surfaced.
14. Named owner/re-review trigger when schemas/tools change.

### 38.2. Evidence levels

| State | Đã biết | Chưa biết |
|---|---|---|
| `DOCUMENTED_POLICY` | Có policy/nguyên tắc | Runtime thực thi |
| `CONFIGURED` | CI/network/IAM rule tồn tại | Bypass/other environments |
| `PROVENANCE_ATTESTED` | Fixture run từ trusted generator | No hidden copy elsewhere |
| `NEGATIVE_TESTED` | Một denied path đã kiểm | Mọi possible path |
| `RUNTIME_OBSERVED` | Actual scoped action/log evidence | Vendor internal copies |
| `CLEANUP_VERIFIED_IN_SCOPE` | Named data-bearing targets clean/expired | Global erasure |
| `EXCEPTION_ACCEPTED_WITH_EXPIRY` | Risk owner nhận residual risk | Data đã anonymous/an toàn tuyệt đối |
| `UNVERIFIED` | Evidence chưa đủ | Không có dữ liệu nhạy cảm |

### 38.3. Checklist quyết định “đã thay dump bằng synthetic chưa?”

Có **bằng chứng thực thi**:
- Fixture generator run ID và content contract.
- CI manifest source and identity.
- No production API/DB credentials in jobs.
- Egress denial test.
- Synthetic set satisfies regression assertion.
- Old dump copy inventory and decommission.
- Artifact/screenshots/logs/backup status.
- Source-health evidence.
- Risk exceptions and unknowns.
- Named accountable owner.

Đổi repository test fixture sang factory nhưng old dumps còn trên shared server **chưa đủ để tuyên remediation complete**.

### 38.4. Quality và privacy phải cùng theo dõi

Synthetic dataset quá đơn giản làm test không phát hiện bug, dẫn đến engineers lén copy real data. DoD cần test utility: schema coverage, rare cases, data distributions, load, FK/tenant and concurrency, alongside provenance/safety. Giải pháp bền vững vừa **bảo vệ dữ liệu** vừa **giúp kỹ thuật tái hiện lỗi**.

### 38.5. Không là chứng nhận compliance

Một workflow PASS không xác nhận mọi dữ liệu test của tổ chức đã không còn PII hoặc đã đáp ứng toàn bộ luật. Legal/privacy, vendor assurance, backup retention và external copies cần evidence/assessment theo scope.

## 39. Checklist chống anti-pattern Copy production vào test

### 39.1. Trước khi tạo dữ liệu test

- [ ] Test objective/expected assertion cụ thể.
- [ ] Đã xem synthetic/mocks/reference alternatives.
- [ ] Không dùng full dump theo thói quen.
- [ ] Chỉ xử lý fields/records thật sự cần.
- [ ] Source/data product classification rõ.
- [ ] Có data owner/processor/purpose review khi cần.
- [ ] Provenance của test dataset đáng tin, không chỉ tên file.
- [ ] Unknown provenance được quarantine/review.
- [ ] Synthetic generator không đọc production records.
- [ ] Test fixture dùng reserved identifiers/domains.
- [ ] Distribution/FK/tenant/edge cases đủ phục vụ tests.
- [ ] Không dùng real tokens hoặc customer credentials.
- [ ] Không tạo real email/payment/carrier side effects.
- [ ] Có schema/fixture version và deterministic reproducibility.
- [ ] Đã xét privacy/utility của mọi production-derived alternative.

### 39.2. Nếu xin ngoại lệ production-derived

- [ ] Có documented necessity khi synthetic không đủ.
- [ ] Alternatives/safe production-side diagnostics đã review.
- [ ] Data/business owner xác nhận scope.
- [ ] Privacy/legal đánh giá nghĩa vụ nếu áp dụng.
- [ ] Security reviewer kiểm actual technical controls.
- [ ] Authorized risk approver tách requester/implementer.
- [ ] Có purpose/fields/rows/tenants/actor/recipient/time bounds.
- [ ] Thực hiện minimization trước khi chuyển boundary khi khả thi.
- [ ] Masking/pseudonymization không tự gọi anonymization.
- [ ] Có re-identification/linkability/inference assessment khi phù hợp.
- [ ] Target is isolated enclave, no broad egress.
- [ ] JIT access, IAM/KMS permissions tested.
- [ ] Không cho external AI/SaaS không approved.
- [ ] Có retention, backup and copy inventory.
- [ ] Có expiry/revocation và per-target cleanup evidence.
- [ ] Exception state không biến thành control PASS.
- [ ] Review lại nếu purpose/schema/processor/region thay đổi.

### 39.3. CI, môi trường test và artifacts

- [ ] Test network/accounts tách production.
- [ ] CI không có production DB/API credentials mặc định.
- [ ] Forked PR không truy cập privileged artifacts.
- [ ] Test role/tenant/object/field access giới hạn.
- [ ] KMS decrypt/backup restore chain được kiểm.
- [ ] No real provider egress; use sandbox/mock.
- [ ] Secret scanning + source/provenance gates.
- [ ] DLP scanner findings không chứa raw PII snippets.
- [ ] Source health/unsupported artifact types được báo.
- [ ] Test artifacts/screenshot/videos/logs có expiry.
- [ ] Git repo/commit history không chứa real data.
- [ ] Developer laptops không là mặc định nơi lưu dump.
- [ ] IDE/AI plugins không đọc raw production data.
- [ ] Object versions/replicas/CI cache/volumes được inventory.
- [ ] Test deletion/correction/restore paths được kiểm.
- [ ] Raw debug logs, SQL binds và HTTP bodies không bị ghi.
- [ ] Security findings chỉ ghi safe refs/counts.
- [ ] Ephemeral test env có cleanup/ownership proof.
- [ ] Test dataset label phản ánh content và provenance.
- [ ] No default PUBLIC for unknown data.

### 39.4. Vendor, AI và bản sao

- [ ] Test SaaS/vendor recipient được approved cho đúng purpose.
- [ ] Vendor sandbox behavior/retention/locations được review.
- [ ] Không gửi production dump cho support ticket.
- [ ] AI prompts/debug contexts không có raw customer payload.
- [ ] AI tool/SQL/file permissions được source-side giới hạn.
- [ ] Embeddings/vector/evaluation outputs có classification/TTL.
- [ ] Vendor internal copy unknowns không auto zero.
- [ ] Offboarding thu hồi OAuth/JIT/IAM/signed links.
- [ ] Copied test data không tự bypass retention/source deletion.
- [ ] Restore snapshot cũ xử lý deleted/rectified subjects.
- [ ] KMS destruction không phá recovery/evidence không đúng scope.
- [ ] Real secret exposure được rotate/revoke theo incident authority.

### 39.5. Monitoring, incident và evidence

- [ ] Metric denominator nêu rõ known eligible datasets.
- [ ] Unknown/unscannable/stale nằm trong trạng thái minh bạch.
- [ ] Scanner source health/permissions/pagination được test.
- [ ] Synthetic adoption được đo cùng test adequacy.
- [ ] Risk/backlog có owner/age/due date.
- [ ] Production-data findings được triage, không che vì KPI.
- [ ] Potential disclosure khác confirmed read/download.
- [ ] Incident copy graph gồm CI/Git/logs/laptops/vendor/AI/backup.
- [ ] Evidence vault giới hạn access/retention.
- [ ] Cleanup xác minh named targets, không tuyên global erasure.
- [ ] Những nơi chưa quan sát được được báo UNKNOWN với owner.
- [ ] Security/engineering/privacy/legal phối hợp theo charter.
- [ ] Tests từ PT-T001..PT-T100 được chọn theo scope.
- [ ] Case study/lab chỉ dùng synthetic inputs.
- [ ] Documentation/policies versioned, review triggers rõ.
- [ ] Chưa tự nhận đã QA chuyên môn/publish ngoài STEP được giao.

## 40. Tổng kết: tái hiện lỗi, không tái tạo danh tính khách hàng

Trước khi tạo một bản sao dữ liệu vào test, hãy trả lời sáu câu:

1. **Why?** Lỗi/hành vi cần kiểm thử chính xác là gì, có cần dữ liệu thật hay chỉ cần shape/relations/distribution/events?
2. **What?** Dataset/fields/tenants/categories tối thiểu, bao gồm nested text, metadata, secrets, backups và derived copies?
3. **Where and who?** Môi trường, cloud account/region, CI, laptop, SaaS, AI và người đọc/recipient thực tế?
4. **How protected?** IAM/KMS, tenant/object/field permissions, egress, masking, safe logs, test-only credentials và control evidence có hiệu lực?
5. **For how long?** Retention clock, snapshots, object versions, test reports, processor copies, deletion/correction và restore reconciliation?
6. **What proves it?** Trusted provenance, synthetic regression tests, source health, exception authority, cleanup verification và những unknowns?

**Ghi nhớ:** **Copy production vào test là anti-pattern vì nó tạo thêm dữ liệu nhạy cảm ngoài mục đích production, thường trong môi trường có nhiều người truy cập và bản sao ít được kiểm soát hơn.** Đổi tên database, chọn một mẫu nhỏ, mask email, hash định danh hoặc bật encryption **không tự biến dữ liệu đó thành synthetic/anonymous**. Cách làm ưu tiên là **synthetic-first**: tạo fixtures tái lập được với schema, FK, tenant, phân phối, edge cases và failure sequences, đồng thời dùng mock endpoints và ngăn production credentials/side effects. Khi thật sự có ngoại lệ, phải có **necessity, minimization, owner/security/privacy/legal review theo authority, residual-risk assessment, isolated access, expiry và per-target copy cleanup**. Quản lý cả CI artifacts, logs, Git, laptop, backups, SaaS và AI; không lấy một scanner xanh hoặc một file đã xóa làm bằng chứng mọi bản sao đã biến mất. **Kết luận đúng nhất luôn nêu phạm vi được xác minh, giá trị test đạt được và các nguồn dữ liệu/bản sao vẫn chưa quan sát đủ.**













