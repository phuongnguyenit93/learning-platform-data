# Database export control

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Định nghĩa **Database export control** (kiểm soát xuất dữ liệu từ cơ sở dữ liệu), phân biệt **được phép truy vấn**, **được phép xem**, **được phép xuất**, **được phép chia sẻ** và **được phép lưu bản sao**.
- Nhận diện đường xuất dữ liệu qua `SELECT`/JDBC, `COPY`/`\copy`, `pg_dump`, database client, ORM, API/CSV, reporting/BI, cloud snapshot/backup, external stages, CDC, ETL, replication, search index và export ngầm qua logs/telemetry.
- Thiết kế chính sách xuất dựa trên **data classification, purpose, tenant/subject scope, recipient, destination, format, thời hạn, yêu cầu approval và quyền truy cập thật sự**.
- Xác định vì sao **GRANT SELECT, column grants, views, PostgreSQL RLS, LIMIT, masking hoặc connection encryption** đều có lợi nhưng **không tự tạo một chính sách xuất đầy đủ**.
- Cài đặt mô hình **mediated export**: cho phép xuất qua một dịch vụ/luồng có kiểm soát, truy vấn projection tối thiểu, xác minh phê duyệt, ghi audit an toàn, giới hạn job, tạo file với lifecycle và cung cấp qua kênh được duyệt.
- Hiểu quyền hiệu dụng của role, DB owner, superuser, `BYPASSRLS`, backup operator, snapshot/restore admin, file export role, service accounts và các đường vòng quyền export.
- Áp dụng encryption/TLS, KMS, access isolation, signed download links thời hạn ngắn, manifest/record-count/checksum và cơ chế xác thực file, đồng thời phân biệt **integrity**, **confidentiality** và **authorization**.
- Xác định nguy cơ re-identification của CSV chỉ được che tên, small cohort, fields tự do, nested JSON, schema drift, dynamic SQL và dataset có thể join sang hệ khác.
- Quản lý **retention, expiry, thu hồi liên kết, deletion/correction propagation và backup/archive/partner copies** của dữ liệu đã xuất.
- Kiểm thử theo hướng **allowed vs denied paths, cross-tenant, result-limit bypass, export abuse, encryption, audit, object storage, incident, restore**, dùng dữ liệu synthetic thay vì xuất production PII để thử.
- Xây dựng threat model, case study, bộ tests, bài thực hành và checklist cho các hệ thống Spring Boot, PostgreSQL, cloud và SaaS trong toàn bộ vòng đời dữ liệu.

## 1. Database export control là gì?

**Database export control** là tập hợp các quyết định, ràng buộc và khả năng quan sát nhằm đảm bảo dữ liệu được lấy **ra khỏi một phạm vi quản trị database** — sang file, client, API, warehouse, backup, SaaS, vùng khác hoặc người nhận khác — **chỉ trong đúng mục đích và phạm vi được phép**.

Ví dụ, chuyên viên chăm sóc khách hàng có thể xem **một đơn đang xử lý** trong ứng dụng để liên hệ người nhận. Điều đó **không mặc nhiên cho phép**:

- Chạy truy vấn lấy tất cả số điện thoại khách hàng.
- Tải toàn bộ bảng `customers` dưới dạng CSV.
- Sao chép backup database sang tài khoản cá nhân.
- Gửi báo cáo chứa full address cho nhà cung cấp phân tích.
- Dùng exports cũ để huấn luyện AI.
- Để các file đã tải tồn tại vô hạn sau khi hết nhiệm vụ.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, Database export control gắn trực tiếp với **data inventory, sensitivity labels, purpose limitation, data minimization, masking, sharing rules, retention, xóa dữ liệu và bảo vệ logs/backups/test datasets**. Database là nguồn gốc của một hoặc nhiều luồng, nhưng **export tạo tài sản dữ liệu mới** ở bên ngoài các ranh giới bảo vệ ban đầu.

> **Nguyên tắc:** **Quyền truy vấn ≠ quyền xuất**. Mọi đường xuất phải được kiểm soát theo **dữ liệu, người thực hiện, mục đích, nơi nhận, quy mô, thời gian và vòng đời**; riêng việc kết nối database thành công hoặc có `SELECT` privilege không chứng minh export là hợp lệ.

### 1.1. Mục tiêu song song

1. **Bảo mật:** Ngăn xuất dữ liệu không được phép hoặc vượt quyền/tenant.
2. **Tối giản:** Không sao chép các trường và dòng ngoài nhu cầu.
3. **Trách nhiệm giải trình:** Biết ai, lúc nào, vì sao, export nào, cho ai, qua kênh nào và evidence ra sao.
4. **Chất lượng dữ liệu:** Dataset đúng business semantics, không lẫn rows/joins/time ranges sai.
5. **Vòng đời:** Kết quả export có expiration, recipients, storage, cleanup, correction/deletion khi cần.
6. **Vận hành:** Xuất có quy mô/chi phí hợp lý mà không làm nghẽn primary database.
7. **Khả năng kiểm thử:** Có positive/negative tests và không tuyên bố bảo vệ ngoài phạm vi đã xác minh.

### 1.2. Export là một thao tác rộng hơn “Download CSV”

Một ứng dụng có thể không có nút **Download**, nhưng dữ liệu vẫn đi ra qua:

- Client SQL chạy query rồi copy output.
- Notebook/Jupyter, ODBC/JDBC, database IDE.
- Backup, snapshot, restore hoặc database dump.
- Logical replication/CDC, message brokers.
- API trả quá nhiều bản ghi, phân trang.
- BI “export underlying data”.
- Data warehouse `UNLOAD` hoặc cloud object stage.
- ETL/ELT jobs, external tables hoặc foreign data wrappers.
- Logs/stack traces in raw rows, test fixture exports.
- AI tool sử dụng DB và gửi toàn bộ query result lên model provider.

**Không có export button** không có nghĩa **không có đường xuất**.

### 1.3. Data plane và control plane

Một người không được phép `SELECT` bảng nhạy cảm nhưng có quyền tạo snapshot và restore DB dưới role admin ở môi trường khác có thể đọc dữ liệu. Vì vậy đánh giá cần bao gồm:

- **Data plane:** SQL results, API responses, event payload, exported files.
- **Control plane:** Snapshot/copy/restore, replication settings, backup services, network egress, identity/key policies.
- **Metadata plane:** Query history, object names, file paths, schema logs, counts và audit.
- **Derived plane:** Aggregates, profiles, ML features, embeddings, dashboards.

### 1.4. “Xuất không lưu file” vẫn là export dữ liệu

Một client streaming row set từ server tới workstation hoặc external process vẫn đưa dữ liệu ra khỏi nguồn, ngay cả khi caller tuyên bố “chỉ xem tạm”. Nếu policy cấm chuyển dữ liệu khách ra máy cá nhân, `SELECT` trả triệu rows qua client có thể vi phạm mục tiêu đó.

## 2. Các khái niệm và ranh giới

| Thuật ngữ | Ý nghĩa | Không nên nhầm với |
|---|---|---|
| **Read privilege** | Quyền truy vấn dữ liệu database | Tự động được xuất/forward |
| **Export authorization** | Quyền tạo bản sao/chuyển dữ liệu theo scope | Quyền SELECT vô hạn |
| **Data classification** | Nhãn độ nhạy/đối tượng dữ liệu | Tự cấp legal permission |
| **Purpose restriction** | Dữ liệu chỉ dùng cho mục đích được duyệt | Ghi purpose tùy ý trong request |
| **Mediated export** | Luồng xuất qua service và policy gate | Bật nút tải file là đủ |
| **Projection** | Chỉ lấy các cột cần | `SELECT *` rồi che sau |
| **Row/tenant scope** | Giới hạn records được phép | Filter client có thể tự chỉnh |
| **DLP** | Phát hiện/chặn một số dữ liệu theo rule | Bảo đảm phát hiện mọi dữ liệu nhạy cảm |
| **Data masking** | Che/thay giá trị trên một đường xem/xuất | Anonymization tuyệt đối |
| **Pseudonymization** | Thay identifier bằng token liên kết được | Không còn personal data |
| **KMS key policy** | Quyền dùng key mã hóa | Quyền dữ liệu được chia sẻ hợp lệ |
| **Database dump** | Xuất schema/data theo công cụ | Chỉ chứa dữ liệu công khai |
| **Snapshot/backup** | Bản sao phục hồi, có thể toàn cluster | Báo cáo dữ liệu thường |
| **CDC** | Phát changes từ DB | Không có nội dung raw |
| **Signed URL** | URL mang quyền trong thời hạn | Bằng chứng người nhận không chia sẻ tiếp |
| **Manifest** | Metadata về file/dataset/phiên bản/record count | Tự chứng minh file không bị sửa |
| **Checksum** | Giá trị kiểm tra thay đổi bytes | Chứng minh nguồn và người tạo |
| **Receipt/acknowledgment** | Đích đã phản hồi | Đã đọc đúng, kiểm tra đúng, xóa đúng |
| **Immutable archive** | Bản lưu khó sửa/xóa | Được miễn quản trị retention/xóa |

### 2.1. Quyền xem từng bản ghi không cộng thành quyền bulk export

Một ứng dụng hỗ trợ agent mở từng customer khi xử lý ticket. Người đó có thể tìm một record hợp lệ nhưng chưa chắc có quyền tạo tập 500.000 customers. Backend không thể chỉ dựa “mọi record đều xem được khi click”; còn phải xét **purpose, volume, cohort và nơi nhận**.

### 2.2. Export nhiều hình thức nhưng một policy

Một phép đọc qua `COPY`, `pg_dump`, JDBC cursor, CSV endpoint hay spreadsheet plugin đều có thể đạt mục tiêu lấy nhiều rows. Kiểm soát không nên dựa vào việc chặn **một câu lệnh SQL** mà bỏ những kênh khác có cùng khả năng.

### 2.3. Nhãn output không được tự hạ

Nếu source có field `contact_phone` nhạy cảm và projection bỏ field đó, output có thể ít nhạy cảm hơn; nhưng một nhóm một người, transaction amounts hoặc pseudonymous IDs vẫn có thể làm output liên kết được. **Phân loại output cần review theo nội dung và người nhận**, không mặc định PUBLIC.

### 2.4. Export “chỉ internal” vẫn tạo bản sao

File nội bộ có thể được chuyển sang mailbox, laptop, shared drive, ticket, test bucket hoặc vendor. Cần access/retention và recipient registry kể cả khi destination vẫn thuộc tổ chức.

## 3. Taxonomy các đường export từ database

| Kênh | Dữ liệu thực đi ra | Đường vòng thường gặp |
|---|---|---|
| **SQL query result** | Rows/columns qua client | Phân trang để xuất toàn tập |
| **PostgreSQL COPY TO STDOUT** | Result stream tới client | `SELECT`/query projection rộng |
| **psql \copy** | File phía client do psql viết | Không cần server filesystem write |
| **pg_dump/logical dump** | Schema/rows được client đọc | Quên role privilege/tenant scope |
| **Server-side file export** | File trên host database | Server file privilege, host access |
| **Native backup/snapshot** | Physical image hoặc managed backup | Chia sẻ/copy/restore account khác |
| **CDC/logical replication** | Change events, snapshot bootstrap | Before-images và raw columns |
| **BI/reporting tool** | Underlying data/CSV/Excel | Hidden underlying row export |
| **Data warehouse unload** | Query result tới object storage | External stage/location và IAM |
| **External tables/FDW** | Query data từ/qua hệ khác | Trộn quyền hệ nguồn/đích |
| **ETL/ELT pipeline** | Rows/tables đến lake/warehouse | `SELECT *` và schema drift |
| **Application API** | JSON/CSV/ZIP/PDF | Export qua nested/list API |
| **Notebooks/analytics scripts** | DataFrame/Parquet/CSV | Local cache, git, artifact upload |
| **Replicated search/index/cache** | Derived documents/keys | Bulk search export |
| **Database logs/audit** | SQL literals, bind parameters, results | Error dump chứa PII/credentials |
| **Test/staging seed** | Production-derived records | Mất masking và retention |
| **Model/AI integration** | Query result trong prompt/context | Transfer đến model/logging provider |

### 3.1. Đường “nhỏ” có thể tích lũy

Một API trả tối đa 100 records/lần không ngăn caller tải 1 triệu rows bằng cách lặp lại filters, cursor và pagination. **LIMIT là kiểm soát tài nguyên, không phải bảo đảm giới hạn tổng thể export hoặc privacy**.

### 3.2. Lưu ý đường server và client

PostgreSQL `COPY TO 'file'` là một server-side operation, liên quan file access privilege của database server; trong khi `COPY ... TO STDOUT` và psql `\copy ... TO 'file'` có thể truyền kết quả đến client rồi lưu file **ở máy client**. Không chặn server file write rồi khẳng định đã chặn mọi CSV export.

### 3.3. Export trực tiếp và export dẫn xuất

Một công cụ analytics tính `COUNT` hoặc `SUM` rồi xuất chỉ số là **derived export**, vẫn phải kiểm tra small groups, joinability, metric sensitivity và recipient. Đặc biệt `GROUP BY customer_id` tạo hồ sơ per-customer dù chỉ có số.

### 3.4. Database control plane và database engine không cùng layer

Cloud managed snapshot/backup APIs thường không dùng đường `SELECT` và có thể không chịu cùng RLS/column masking như SQL reader. Phải cấu hình **cloud account/resource IAM + KMS + restore approval** bên cạnh DB grants.

## 4. Threat model: dữ liệu, actor, trust boundaries

### 4.1. Tài sản cần bảo vệ

- Contact details, addresses và transaction histories.
- Personal identifiers, device/IP/session/behavioral records.
- Financial/health/children/special-category data nếu tồn tại.
- Password hashes, credentials, API tokens hoặc signing material trong DB.
- Internal business secrets, contract prices, partner datasets.
- Multi-tenant customer partitions.
- Audit logs, subject access/deletion ledgers và retention metadata.
- Raw snapshots/backup archives, CDC and exports.
- Derived reports/features/profiles có thể liên kết cá nhân.

### 4.2. Những chủ thể có thể export

| Chủ thể | Nhu cầu hợp lệ | Rủi ro |
|---|---|---|
| Customer support agent | Xem hồ sơ của case | CSV toàn bộ khách |
| Analyst | KPI theo cohort đã duyệt | Tải underlying rows/PII |
| DB admin | Bảo trì/khôi phục | Full dump ngoài scope |
| Backup operator | Bảo vệ khả năng phục hồi | Snapshot share/decrypt |
| Application service | Trả API theo actor | Bulk query với privileged role |
| ETL worker | Dữ liệu cho data product | `SELECT *`/schema drift |
| BI SaaS connector | Dashboard | Tạo global copy và downloads |
| Incident responder | Evidence có scope | Exports rộng để tiện debug |
| Developer/tester | Synthetic test fixtures | Production data trên laptop/staging |
| External vendor/partner | Chỉ fields theo contract | Onward sharing, retention dài |
| Compromised token | API/service access | Lặp query hoặc create snapshot |
| Cloud/KMS administrator | Resource/key policy | Self-grant/restore plaintext |
| AI tool/agent | Chỉ approved aggregate/context | Arbitrary SQL hoặc raw record exfil |

Không đánh đồng **người có khả năng kỹ thuật đọc** với **người có quyền sử dụng/chia sẻ dữ liệu theo mục đích đó**.

### 4.3. Luồng dữ liệu và vùng tin cậy

```mermaid
flowchart TD
  A[(Production DB / classified data)] --> B[Trusted source projection]
  A --> X[Privileged backup/snapshot plane]
  B --> C[Export policy decision]
  C --> D{Actor, purpose, tenant, class, destination OK?}
  D -->|No| E[Reject + safe audit]
  D -->|Yes| F[Bounded export job]
  F --> G[Schema + privacy release validation]
  G --> H[(Encrypted export store)]
  H --> I[Scoped recipient / expiring delivery]
  I --> J[Recipient-controlled copies]
  X --> K[(DR vault / restored DB / archives)]
  L[Copy registry + retention + deletion] -.-> H
  L -.-> I
  L -.-> J
  M[Cloud IAM + KMS + egress control] -.-> X
  M -.-> H
  N[Safe logs and independent review] -.-> C
```

**Mỗi mũi tên** phải được đánh giá về trust boundary, mục đích, loại dữ liệu, identity, destination, quyền decrypt và bản sao phát sinh. Export qua cloud backup plane không được tự coi đi qua `C` nếu hệ thống không hề tích hợp.

### 4.4. Threats cơ bản

- **Overcollection:** xuất thêm fields, rows, times, tenants.
- **Privilege escalation:** dùng role/snapshot/restore ngoài scope.
- **Exfiltration:** gửi CSV/Parquet tới bucket/email/account khác.
- **Inference:** xuất aggregate có nhóm nhỏ hoặc có thể differencing.
- **Credential leakage:** tokens/DB passwords trong file/logs/SQL history.
- **Unintended persistence:** files trong temp dirs, browser downloads, notebooks, CI artifacts.
- **Schema drift:** field nhạy cảm mới được đưa vào `SELECT *`.
- **Replay/restore:** dữ liệu đã xóa xuất hiện lại từ export/backup.
- **Onward transfer:** vendor nhận rồi chia sẻ tiếp.
- **Integrity failures:** export sai completeness/tenant/cutoff/version.
- **Availability:** bulk export khóa/đốt IO ở primary, làm chậm giao dịch.
- **Audit evasion:** copy qua đường không được instrument.

### 4.5. Mục tiêu kiểm soát

Không đủ để hỏi “nhân viên có thể chạy SELECT không?”. Cần biết **có bao nhiêu đường xuất hiệu dụng**, có thể export loại nào, tới đâu và có audit/evidence nào. **Cơ chế chặn tuyệt đối mọi exfil từ người đã đọc plaintext** thường không tồn tại ở cấp DB đơn thuần; cần access segmentation, workflow, monitoring và governance của downstream.

## 5. Chính sách export theo mục đích, nhãn và nơi nhận

### 5.1. Sáu chiều chính sách

1. **Subject:** actor/workload role, group và lý do yêu cầu.
2. **Object:** data product/table/column/row/tenant, classification, linked IDs.
3. **Action:** preview, batch export, snapshot, share, vendor deliver, restore.
4. **Purpose:** nghiệp vụ/operational/legal/incident/DR được duyệt.
5. **Recipient and destination:** account, region, file store, endpoint, người nhận, onward recipients.
6. **Lifecycle:** số lần, time window, TTL, download grants, retention, delete/correct/hold.

Khi thiếu một thuộc tính quan trọng, trả `DENIED` hoặc `REVIEW_REQUIRED`, không dùng default export all.

### 5.2. Decision matrix ví dụ

| Dữ liệu | Người yêu cầu | Mục đích | Quyết định thiết kế |
|---|---|---|---|
| Weekly region KPI đủ release conditions | Operations manager | Review vận hành | Có thể xuất projection được duyệt |
| Customer phone của một order | Support agent | Xử lý case hiện hành | Chỉ xem/tra cứu trong case, không bulk export |
| All customer contacts | Analyst | “Phân tích sau” | Deny/review necessity |
| Full production snapshot | Approved DR service | Khôi phục sau thảm họa | Chỉ vault/region được duyệt, IAM/keys tách |
| Payment card data/secrets | BI tool | Dashboard doanh thu | Không xuất; dùng số liệu tổng hợp |
| Pseudonymous event history | ML worker | Model theo purpose cụ thể | Risk/legal/label assessment riêng |
| Synthetic sample | QA engineer | E2E test | Có thể allow với test-only scope |
| Raw database dump | Developer laptop | Debug nhanh | Không theo mặc định; synthetic/minimized alternative |
| Contact fields cho carrier | Scoped integration | Giao đơn đã phân công | Data contract, recipient/retention |
| Support tickets cho vendor | Approved case | Hỗ trợ ticket | Redaction + permission + contract review |

Đây là **quyết định minh họa**; approval pháp lý/hợp đồng và mức nhạy cảm thật do bộ phận có thẩm quyền xác minh. Không có phân loại được phép export “mọi nơi” chỉ vì nhãn INTERNAL.

### 5.3. Request contract mẫu

```yaml
export_request_ref: EXP-TEST-20261130-011
source_asset_ref: orders.delivery_projection
purpose_ref: P-LOGISTICS-OPERATIONS
requested_product_ref: weekly_delivery_metrics_v2
recipient_ref: approved_ops_team
destination_ref: controlled_internal_exports
tenant_scope_ref: authenticated_actor_tenant
date_range:
  from: 2026-11-01
  to_exclusive: 2026-12-01
format: CSV
classification_ref: INTERNAL_REVIEWED
data_contract_ref: weekly_delivery_export_v2
retention_policy_ref: approved_export_ttl
approval_ref: approved_scope_review
status: illustrative_only
```

Thông tin này là **metadata giả lập**. Actor không được cấp quyền chỉ vì tự gửi `approval_ref` hoặc `purpose_ref`; server tra authority registry, xác minh identity, trạng thái approval, phạm vi, phiên bản và hết hạn.

### 5.4. Tối giản từng chiều

- Chỉ các cột cần: `region_group, business_week, delivered_count, on_time_count`.
- Chỉ khoảng thời gian được duyệt.
- Chỉ authorized tenants/cases.
- Chỉ dataset đúng mục đích, không join full Customer.
- Chỉ file format/destination/phân phối được phép.
- Chỉ giữ file/permission trong thời gian cần thiết.
- Không giữ export job raw payload trong logs hoặc staging ngoài scope.

### 5.5. Review khi tăng phạm vi

Thêm cột `recipient_phone` hoặc `exact_address`; đổi export đích sang SaaS; thêm tenant; tăng date range; cho export underlying rows; đổi purpose sang AI training — đều là **thay đổi chính sách**, không chỉ là refactor SQL hoặc sửa frontend.

## 6. Export gate: tách quyền đọc, tính toán và phát hành

### 6.1. Bốn câu hỏi độc lập

1. **May read?** Người/workload có quyền tới source projection không?
2. **May compute?** Có thể thực hiện phép phân tích/phép tính đó cho purpose không?
3. **May export?** Được tạo bản sao ra sink/recipient nào, scope nào?
4. **May retain/share?** Kết quả tồn tại bao lâu, được chuyển tiếp không?

Một `GRANT SELECT` ở DB chỉ hỗ trợ câu đầu theo quyền thực; nó không tự hiện thực câu 3–4.

### 6.2. Kiến trúc mediated export

```mermaid
flowchart LR
  A[Authenticated request] --> B[Resolve actor, tenant, purpose]
  B --> C[Policy registry + approvals]
  C --> D{Allowed data product / recipient?}
  D -->|No| X[Safe DENIED / REVIEW_REQUIRED]
  D -->|Yes| E[Approved query template + scoped DB role]
  E --> F[Stream and validate allowed schema]
  F --> G[Release quality + privacy checks]
  G --> H[Encrypt and publish to approved storage]
  H --> I[Short-lived recipient authorization]
  I --> J[Lifecycle expiry and copy evidence]
  K[Safe audit without raw rows] -.-> C
  K -.-> H
```

### 6.3. Không chuyển quyền database tới người tải file

Một analyst không nên cần `DATABASE_ADMIN` hay quyền direct production psql để tải weekly KPI. Dịch vụ export dùng role riêng, chỉ đọc approved views/projections, áp policy và ghi audit. Người tải chỉ có quyền nhận output đã release đúng scope.

### 6.4. Phê duyệt không thể là field do caller tự đặt

Một request `approved=true` hoặc `classification=PUBLIC` không có giá trị nếu người dùng tự chỉnh. Dùng **approved registry với owner, signer/approver, policy version, expiry và đúng scope**; backend đối chiếu từng trường thay vì tin body.

### 6.5. Không lưu full query của người dùng để audit

Query raw có thể chứa email/phone/token literal hoặc thông tin về bảng nhạy cảm. Audit `query_template_ref`, normalized safe filters/time range references, decision, request ref và destination; tránh in raw SQL/parameters.

### 6.6. Tách export decision và execution result

`ALLOW` chỉ là được phép. Một job có thể đang `RUNNING`, `FAILED`, `PARTIAL`, `FILE_CREATED`, `DESTINATION_VERIFIED`, `LINK_REVOKED`. Không báo “export delivered” khi mới return `202 Accepted` hoặc file chỉ ghi một phần.

## 7. PostgreSQL: privilege model và giới hạn của GRANT

Ví dụ tập trung PostgreSQL để minh họa tư duy kỹ thuật. Quyền cụ thể và syntax có thể khác theo DB version, managed service và schema. Các đoạn SQL không phải cấu hình production sẵn dùng; cần test với effective roles.

### 7.1. Mức quyền tối thiểu

Nên tổ chức:

- **Application reader:** quyền SELECT trên đúng tables/views cần cho API.
- **Export worker:** quyền SELECT trên **approved projections**.
- **Operational backup writer:** workflow riêng, không mặc định export qua CSV.
- **DB admin:** quyền quản trị được review/giới hạn/JIT, không phải người tiêu thụ dữ liệu tự do.
- **Auditor:** xem audit metadata, không xem raw PII.
- **Data owner/privacy approver:** duyệt purpose/recipient, không đòi SQL superuser.

### 7.2. Schema và view minh họa

```sql
-- Giả định schema/reporting view đã được review và không có PII ngoài scope.
CREATE SCHEMA IF NOT EXISTS analytics_export;

CREATE VIEW analytics_export.weekly_shipping AS
SELECT
    tenant_ref,
    week_start,
    region_group,
    delivered_count,
    on_time_count
FROM analytics_storage.weekly_delivery_counts;

-- Phải bổ sung correct view security, tenant enforcement,
-- owner permissions và grant strategy trước production.
```

Một view chỉ là **query projection**. Nó không ngăn được exporter có quyền `SELECT` trên raw source, truy vấn through another connection hoặc truy cập snapshot. Cần kiểm thử actual view owner/invoker security behavior và database role grants.

### 7.3. Quyền chỉ trên approved view

```sql
-- PSEUDOCODE ROLE SETUP: assume role exists and is not superuser.
REVOKE ALL ON SCHEMA analytics_export FROM PUBLIC;
GRANT USAGE ON SCHEMA analytics_export TO export_worker_role;
GRANT SELECT ON analytics_export.weekly_shipping TO export_worker_role;

-- The export role should not receive SELECT on raw customer tables.
-- Privileges inherited through other roles must be audited separately.
```

`REVOKE ALL ... FROM PUBLIC` không thu hồi các quyền được cấp cho role cụ thể, role membership, ownership hoặc superuser. Không vì chạy câu lệnh này mà coi mọi đường raw SELECT đã bị chặn.

### 7.4. Column-level GRANT

```sql
-- Column privileges can narrow access for a specific table.
GRANT SELECT (tenant_ref, week_start, region_group,
              delivered_count, on_time_count)
ON analytics_storage.weekly_delivery_counts
TO export_worker_role;
```

Điều này chỉ hạn chế quyền nếu role không có **table-wide SELECT**, quyền kế thừa hoặc owner/superuser bypass. Nếu role đã có table-wide `SELECT` từ role khác, grant thêm cột không làm hẹp quyền. Cần **revoke/role design** tương ứng.

### 7.5. Không tự khẳng định LIMIT ngăn bulk export

```sql
-- This is merely a page limit, not an export authorization guarantee.
SELECT tenant_ref, week_start, region_group
FROM analytics_export.weekly_shipping
LIMIT 100;
```

Người đọc có thể lặp pages hoặc chọn offset/cursor. `LIMIT` giúp quản trị truy vấn; chống bulk exfil cần **mediated export policy + effective access minimization + output/sink controls + monitoring**, không phải một LIMIT tĩnh.

### 7.6. Server-side file permissions

PostgreSQL `COPY ... TO 'server-path'` có các yêu cầu đặc quyền server file write tương ứng; nhưng `COPY ... TO STDOUT` truyền kết quả tới client và `\copy` là lệnh của psql. Nếu principal đã được SELECT những rows đó, một client có thể lưu kết quả. **Chặn server-side COPY TO file không đủ**.

### 7.7. Superuser, table owner và BYPASSRLS

Superuser và roles có `BYPASSRLS` có thể vượt row-level policies; table owner thông thường cũng có hành vi bypass RLS trừ khi có cấu hình như `FORCE ROW LEVEL SECURITY` và các ngoại lệ vẫn áp dụng. Không dùng high-privilege DB role cho mọi export và cho rằng RLS luôn bảo vệ. **Kiểm tra actual runtime role và effective grants**.

## 8. PostgreSQL Row-Level Security: tenant isolation và caveats

### 8.1. Mục tiêu

Một database đa tenant có thể dùng RLS để giúp ngăn session tenant A truy cập rows B, kể cả khi một câu query thiếu điều kiện `WHERE tenant_ref = ...`. Tuy nhiên RLS chỉ hữu ích khi policy đúng và quyền runtime không bypass; nó không biến mọi phép SELECT thành export có purpose hợp lệ.

### 8.2. Ví dụ RLS theo session context

```sql
-- Pseudocode schema and policy for illustration.
CREATE TABLE shipping_events (
    tenant_ref text NOT NULL,
    shipment_ref text NOT NULL,
    event_time timestamptz NOT NULL,
    region_group text NOT NULL,
    delivery_status text NOT NULL
);

ALTER TABLE shipping_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY shipping_tenant_policy
ON shipping_events
FOR SELECT
USING (
    tenant_ref = current_setting('app.tenant_ref', true)
);
```

**Cảnh báo quan trọng:** Session setting `app.tenant_ref` có thể được thay bởi chính session có quyền chạy `SET`. Vì vậy pattern này **không phải biện pháp xác thực tenant khi untrusted users có direct SQL access**. Chỉ dùng khi backend **xác minh tenant** và kiểm soát session/connection, không cho client điều khiển arbitrary GUC hoặc query tùy ý. Cần thiết kế DB identity/role strategy vững hơn theo threat model.

### 8.3. Session context và pool

Trong connection pools, session variable chưa reset có thể làm request tenant B dùng context tenant A. Nên quản lý tenant scope tại **trusted transaction boundary**, test context leak qua retries/async/pooling, và không cho user gửi `tenant_ref` rồi tự SET.

### 8.4. FORCE ROW LEVEL SECURITY và owner effects

`ALTER TABLE ... FORCE ROW LEVEL SECURITY` có thể buộc table owner chịu policies trong trường hợp thông thường; nó **không chặn superuser hoặc role BYPASSRLS**, và không thay quyền snapshot/physical backup. Role design phải hạn chế owner/bypass usage. Tất cả hành vi cần kiểm tra trên DB/version thật.

### 8.5. RLS đối với views/functions/export

Views và `SECURITY DEFINER` functions có thể đánh giá quyền theo role sở hữu/definer hoặc semantics đặc thù. Một view được tạo bởi privileged owner có thể làm kết quả khác kỳ vọng của invoker. Hãy test with **actual export role**, not only DBA. PostgreSQL có lựa chọn security-invoker cho views ở một số version, nhưng không giả định mặc định mọi view tương đương invoker.

### 8.6. Không chỉ xem results, còn kiểm tra access paths

- Table read trực tiếp.
- View read và security definer functions.
- COPY query output.
- pg_dump với export user.
- Logical replication/CDC account.
- Backup/snapshot and restore.
- Extensions/FDW/dblink.
- BI service/shared role.
- Query cancellation/error/metrics/logs.
- Database owner, superuser, role membership.

### 8.7. RLS không thay purpose control

Tenant A có thể được xem mọi đơn của tenant A nhưng business purpose chỉ cần tổng tuần. RLS ngăn cross-tenant, **không tự ngăn tải toàn bộ phone/address trong tenant A** nếu role còn quyền đó.

## 9. Views, masking và phép chiếu theo data class

### 9.1. Dùng approved projections thay raw entity

Mục tiêu KPI vận hành: chỉ dùng `business_week, region_group, delivered_count, on_time_count`. Không đưa `recipient_phone, exact_address, customer_email, driver_note, payment_details` vào export dù application tables có những cột đó.

### 9.2. Ví dụ dataset đã tổng hợp

```sql
-- Assume weekly_delivery_counts is produced from an authorized,
-- deduplicated source and its business logic has been verified.
SELECT
    week_start,
    region_group,
    SUM(delivered_count) AS delivered,
    SUM(on_time_count) AS on_time
FROM analytics_export.weekly_shipping
WHERE tenant_ref = :verified_tenant_ref
  AND week_start >= :approved_from
  AND week_start < :approved_to_exclusive
GROUP BY week_start, region_group
ORDER BY week_start, region_group;
```

Không chèn raw `tenant_ref` từ client; lấy từ authenticated/authorized context. **SUM của counts** chỉ hợp lệ nếu các partitions rời nhau và không duplicate; test KPI business semantics.

### 9.3. Masking cần thiết nhưng không đủ

Ví dụ hiển thị `***-***-1234` có thể còn liên kết lại số điện thoại với người trong nhóm nhỏ; hash email ổn định có thể join với nguồn ngoài. Masking không đồng nghĩa anonymization, và không bảo đảm dữ liệu nguồn đã được xóa.

### 9.4. Export từ view khác export raw table

Nên enforce:
- Role export chỉ đọc approved view/materialized projection.
- View owner/security và definer behavior được review.
- Không có privileges raw table qua role membership.
- Không có alternative exports: pg_dump/snapshot/CDC.
- Schema mới không tự vào output.
- Data classification của output được review theo recipient.

### 9.5. Dynamic data masking ở UI không bảo vệ SQL client

Một app có thể che phone trên màn hình, trong khi database service account trả raw phone cho SQL IDE/BI. Cần **DB-level grants/projections, application export policy và recipient controls**, không chỉ CSS hoặc frontend formatting.

### 9.6. Trường hiếm và aggregate small cells

Một báo cáo chỉ có `COUNT=1` trong khu vực đặc biệt vẫn có thể tiết lộ hoạt động của một người dù không chứa direct ID. Export policy cho statistical output cần kiểm tra **group size, differencing qua totals/filters, auxiliary data, người nhận và cadence**. Không dùng “đã aggregate” như cam kết anonymous.

## 10. Query templates, input validation và SQL injection

### 10.1. Query template registry

Thay vì cho actor gửi arbitrary SQL, định nghĩa các sản phẩm và templates:

```yaml
export_product_ref: WEEKLY_SHIPPING_KPI_V2
query_template_ref: weekly_shipping_by_region_v2
approved_dimensions:
  - week_start
  - region_group
approved_measures:
  - delivered_count
  - on_time_count
approved_filters:
  - week_start_from
  - week_start_to_exclusive
  - approved_region_group
tenant_scope: VERIFIED_SERVER_SIDE
raw_row_access: false
output_classification: INTERNAL_REVIEWED
retention_policy_ref: KPI_EXPORT_SHORT_LIVED
status: illustrative_only
```

Danh sách là **logical contract**, không tự execute/authorize. `query_template_ref` do trusted registry kiểm soát.

### 10.2. Parameter binding và allowlist identifiers

Parameterized SQL giúp tách **giá trị** khỏi câu lệnh; nó không tự cho phép binding tên bảng/cột trong `GROUP BY` hay `ORDER BY`. Nếu user được chọn dimensions, dùng map allowlist từ tên hợp lệ sang expressions viết sẵn.

```text
requested_dimension = "region"

registry:
  "region" -> vetted SQL expression for region_group
  "week"   -> vetted SQL expression for business_week

if requested_dimension not in registry:
    DENY_INVALID_DIMENSION
if recipient cannot access this granularity:
    DENY_RELEASE_POLICY
```

### 10.3. SQL injection có thể thành data export

Một endpoint lấy filter string rồi nối vào SQL có thể biến query tưởng chỉ trả một đơn thành `UNION SELECT` dữ liệu khác hoặc gọi function ngoài scope. Hạn privileges, parameter binding, query template và server-side validation; không dùng blacklist một số từ SQL làm giải pháp tổng quát.

### 10.4. Filter leakage qua logs

Nếu SQL logs chứa email/token/phone trong bind values hoặc raw filter, hệ telemetry tạo một bản xuất khác. Chỉ log template ref, safe reason/status, duration và request ref; không log full SQL/bind parameters với PII.

### 10.5. Response pagination/export APIs cũng cần scope

Ngay cả khi endpoint có `max_page_size`, caller có thể lặp pages. Export service cần **purpose-level entitlement và per-request data cap/time range/recipient policy**, đồng thời kiểm soát ngưỡng tổng theo actor khi phù hợp. Quotas và rate limits là defense in depth, không chứng minh không exfil khi reader đã có quyền.

## 11. PostgreSQL COPY, psql \copy và client-side exports

### 11.1. COPY ở phía server và phía client

Ba dạng cần phân biệt:

```sql
-- A) Stream a query result over a database connection.
-- Client receives bytes; the database server need not write a file.
COPY (
    SELECT week_start, region_group, delivered_count
    FROM analytics_export.weekly_shipping
    WHERE tenant_ref = 'SYNTHETIC_TENANT'
) TO STDOUT WITH (FORMAT CSV, HEADER TRUE);

-- B) Server-side file path: requires server file-write privilege
-- and writes on the server host; do not use for untrusted requesters.
-- COPY ... TO '/server/export/location/file.csv';
```

```text
# C) psql meta-command: \copy runs COPY protocol, writes on client.
# Conceptual only, do not execute against production:
\copy (SELECT * FROM approved_view) TO 'local.csv' CSV HEADER
```

Dạng C tạo file ở **nơi psql client chạy** và có thể dùng quyền `SELECT` của role; không nhất thiết cần server-side file write permission. Vì vậy **cấm server COPY TO file** không đủ nếu untrusted actor vẫn có direct SQL session đọc raw rows.

### 11.2. COPY TO STDOUT và row-level security

Query trong `COPY (SELECT ...) TO STDOUT` chịu quyền truy cập của session/query theo semantics DB, nhưng không giả định mọi biến thể `COPY table`/views/RLS luôn tương đương. Phải kiểm thử **đúng database version, role, query shape, RLS/view security và policy thực**.

### 11.3. COPY FROM không phải đường export nhưng có rủi ro

`COPY FROM` nhập dữ liệu, không phải xuất, nhưng có thể thay đổi nguồn làm export sau đó chứa dữ liệu sai/độc hoặc injection payload. Roles nạp dữ liệu cần quyền hạn riêng, schema validation và integrity. Bài này tập trung **egress**, nhưng ingestion vẫn ảnh hưởng accuracy và release.

### 11.4. Server-side filename và quyền host

Ghi CSV ở database host có thể để lại file ngoài DB encryption/retention/IAM, sau đó bị backup, user OS đọc hoặc exporter ship đi. Hạn server-file privileges; nếu cần operational export, đặt ở controlled directory/volume với ACL, TTL, audit và cleanup. Không cho tên file/path do user tự cung cấp mà không validate.

### 11.5. Client local file hoàn toàn ngoài DB boundary

Khi query result đến laptop, DB không kiểm soát:
- Full disk encryption/config của client.
- Shared folder/cloud-sync.
- Backup của máy.
- File copy/email.
- Screenshot/notebook.
- Browser/cache/temporary paths.

Muốn quản trị vòng đời, ưu tiên **mediation service với approved storage/delivery** thay vì trao quyền raw SQL trực tiếp cho đa số users.

### 11.6. CSV injection là vấn đề downstream

Nếu một cell bắt đầu bằng công thức spreadsheet như `=...`, khi CSV được mở bằng ứng dụng bảng tính có thể bị diễn giải thành formula và tạo rủi ro ngoài DB. Không cần đưa payload khai thác vào tài liệu; nguyên tắc phòng ngừa là **sanitize/quote theo mục tiêu spreadsheet với library và policy phù hợp**, test inputs bắt đầu bằng `=, +, -, @` theo hành vi ứng dụng nhận, cùng với giới hạn fields.

**Chặn SQL injection** và **chặn CSV/spreadsheet formula injection** là hai lớp khác nhau.

### 11.7. CSV không có classification metadata mặc định

Một CSV thuần không tự mang purpose, owner, classification, retention và recipient. Có thể dùng **manifest/tags/metadata** ở export service, delivery channel và governance registry; không trông chờ file extension quyết định cách xử lý.

## 12. pg_dump, logical dumps và schema export

### 12.1. Dump là bản sao dữ liệu khác với report

Một database dump có thể bao gồm nhiều tables, rows, schema definitions và metadata, đôi khi bao gồm dữ liệu credential/hash/PII mà reporting không cần. `pg_dump` dùng quyền truy cập của session và cơ chế dump/version; không coi nó là API business có filtering/approval chuẩn.

### 12.2. Vì sao dump nguy hiểm hơn SELECT cho một báo cáo?

- **Scope rộng:** Toàn schema/tables.
- **Raw values:** Chưa mask/project.
- **Hidden data:** History/audit/JSON blobs/new columns.
- **Ownership:** DBA/tool thường có role rộng.
- **Output artifacts:** Plain SQL, custom archive, compressed files.
- **Restoration:** Có thể dựng một DB chứa tất cả dữ liệu ở môi trường khác.
- **Backups:** File dump có thể được đồng bộ lên cloud drive.
- **Retention:** Dump thường không gắn chủ thể/record-level deletion flow.

### 12.3. Dùng dump cho nhiệm vụ thực sự cần

Ví dụ DR/migration:

1. Có approved purpose và danh sách assets.
2. Chọn DB/schema/tenant scope phù hợp, không tự làm full export khi không cần.
3. Tách roles và môi trường, bảo vệ dumps/ciphertext/keys.
4. Destination/region được duyệt.
5. Verification record counts/schema integrity ở phạm vi.
6. TTL/retention, access and cleanup.
7. Restore isolation, deleted/corrected data reconciliation.
8. Audit theo job/actor/destination, không in raw rows.

### 12.4. Role dùng pg_dump và RLS

Không giả định dump bằng superuser hoặc table owner luôn chịu chính sách RLS của application. PostgreSQL dump behavior và default options có liên hệ với row security settings và quyền của role; cần **test thực tế** đúng version/role. Export user trực tiếp phục vụ business không nên là owner/superuser hoặc có `BYPASSRLS`.

### 12.5. Schema-only dump vẫn có thông tin nhạy cảm

DDL có thể để lộ tên bảng/column, functions, default values, comments, secret-laden SQL hoặc business design. Dùng disclosure review, không xem `--schema-only` mặc nhiên public.

### 12.6. Compressed/encrypted dump không tự giảm sensitivity

Gzip/zip là compression, không phải encryption. Encryption giảm rủi ro đọc trái phép nhưng **file vẫn là một bản sao nhạy cảm**; phải quản lý key/decryption, destination, retention và quyền restore.

### 12.7. Migrations có thể là export ngầm

Một migration tool có thể tạo backup/temp table, store old values hoặc in failed SQL. Review migration logs/artifacts và rollback snapshots; migration thường được vận hành với role rất cao.

## 13. Backup, snapshot, restore và physical export

### 13.1. Control plane có thể vượt SQL-level read checks

Một cloud operator không có `SELECT` trên bảng `customers` nhưng có quyền:

1. Tạo snapshot.
2. Share/copy sang account khác.
3. Restore thành database instance.
4. Cấp account admin/read trong restored DB.
5. Giải mã bằng KMS grants.

Trong trường hợp quyền cho phép, toàn bộ raw data có thể bị xuất và đọc mà **không qua export service**. Kiểm soát export phải kiểm tra **effective chain**, không chỉ role SQL.

### 13.2. Ma trận quyền tách biệt

| Quyền | Role gợi ý | Không tự đi kèm |
|---|---|---|
| Backup write | Approved backup service | Download/decrypt/restore/delete |
| Backup list/health | Operator | Read raw bytes |
| Snapshot copy | Scoped DR job | Arbitrary account/region |
| Restore to isolated zone | Case-bound restorer | Direct publish to prod/public |
| Key admin | KMS policy owner | Arbitrary decrypt plaintext |
| Recovery DB query | Approved recovery validator | Unrestricted cross-tenant read |
| Retention/hold changes | Governance-approved lifecycle role | Blanket delete of recovery points |
| Audit | Security/compliance reader | Data contents |

### 13.3. Backup writer vs export writer

Backup phục vụ khả năng phục hồi, khác mục đích gửi dữ liệu cho analyst. Không tái sử dụng backup snapshot để cấp datasets cho BI vì “có sẵn đầy đủ”. Nếu cần BI, xuất projection được duyệt bằng role/service riêng.

### 13.4. Restore không đồng nghĩa được phát hành

Một snapshot phục hồi chứa:

- Deleted records.
- Revoked sessions/credentials.
- Old tenant role grants.
- Expired retention states.
- Outdated consent/contract/correction versions.

Phải restore vào isolated environment, áp trusted deletion/correction/permission ledger và verification trước khi có người xem. Không mở access ngay khi database health check thành công.

### 13.5. Immutable backup và deletion request

Một recovery point immutable có thể có yêu cầu giữ vì khả năng phục hồi/an ninh và các nghĩa vụ khác. Khi có yêu cầu xóa, cần **risk/legal/retention review, access restrictions, restore reconciliation và documentation**; không coi immutable đồng nghĩa miễn xử lý, cũng không tự phá backup còn nghĩa vụ phải giữ.

### 13.6. Cross-region DR là export

Đưa snapshot từ A sang B là tạo bản sao tại B, cần data map, classification, purpose/recipient/location approval, key custody và deletion/expiry. “Cùng cloud provider” không tự giải quyết điều kiện chuyển dữ liệu theo hợp đồng/pháp luật.

### 13.7. Test DR với synthetic data

DR drill không nhất thiết cần full production PII. Dùng synthetic fixtures cho restore integrity, role grant tests, deletion ledger replay và failback khi có thể. Trường hợp cần production-derived data, phải có scope và approval riêng, cleanup evidence.

## 14. CDC, replication và ETL/ELT exports

### 14.1. CDC là một pipeline xuất dữ liệu

Change Data Capture có thể đưa row changes từ database vào broker/warehouse, đôi khi có initial snapshot/backfill và before-images. Không coi CDC là “internal plumbing” ngoài export control.

Dữ liệu đi:

```text
Operational DB
 → change log/WAL/binlog or connector query
 → connector worker / snapshot state
 → topic/queue/stream
 → consumer/ETL
 → warehouse/search/feature store
 → BI/AI/export
 → logs, retry, DLQ and backups
```

Mọi node có identity, retention, classification, locale và purpose.

### 14.2. Initial snapshot không giống incremental changes

Một connector chỉ gửi thay đổi status hằng ngày nhưng khi bootstrap có thể tải **toàn bộ bảng Customers**. Do đó policy phải xét **snapshot mode, table/column filters, backfill scope, connector privileges và actual payload**.

### 14.3. Before-image có thể chứa dữ liệu đã thay đổi/xóa

Một event `UPDATE` hoặc `DELETE` có thể mang old values/keys, kể cả phone, address hoặc secret hash tùy config. Không dựa vào tên event “StatusChanged” để cho phép; kiểm tra actual payload và nested fields.

### 14.4. Source-side projection và purpose-specific topics

Nếu warehouse chỉ cần weekly delivery KPI, cân nhắc **aggregate tại source** rồi chuyển chỉ số, thay vì copy raw event history. Nếu cần transaction-level events, tạo schema cho purpose, dùng explicit columns và minimize identity, không mirror `SELECT *`.

### 14.5. Delete/tombstone handling

- CDC delete events không được drop âm thầm.
- Consumers cần idempotency và out-of-order handling.
- Source correction/deletion phải được propagate tới downstream representations.
- Snapshot restore/replay không hồi sinh deleted rows.
- Tombstone/subject-link ledger có lifecycle, IAM và retention riêng.

### 14.6. Dead-letter queues và trace logs

Một failed message có thể được lưu raw vào DLQ lâu hơn topic chính. Không log entire CDC record hoặc key khi có PII; dùng bounded error codes và safe event refs. DLQ là **bản sao dữ liệu xuất** cần inventory.

### 14.7. ETL service account

Một account cấp SELECT toàn DB cho ETL có thể vừa đọc Contact, vừa xuất Payment và Health fields mặc dù pipeline chỉ cần one table. Thiết kế **dedicated role, approved source views, row/time filters, schema contract** và review privilege inheritance.

## 15. BI tools, SQL notebooks và analyst workstations

### 15.1. Lớp BI có thể trở thành export portal

Một BI dashboard hiển thị aggregate, nhưng người xem có thể có:

- “View underlying data”.
- Download CSV/Excel/Parquet.
- Edit queries/custom SQL.
- Create public/share links.
- Schedule email reports.
- Copy chart and raw tooltip.
- API tokens to query BI datasets.
- Query cache and extracts on vendor side.
- Export to spreadsheet/drive.
- Use SQL IDE with same database credentials.

Nếu backend chỉ bảo vệ **visible chart**, một download/raw query có thể bypass.

### 15.2. Tách người thiết kế báo cáo với người xem

- Report author: tạo KPI dựa approved data product, không mặc định raw production.
- Viewer: xem projection phù hợp role/tenant.
- Export operator: được tạo file dưới scope/purpose.
- Dataset admin: quản lý connectors/credentials, cần SoD và audit.
- Vendor support: JIT case-based access nếu cần.

### 15.3. SQL notebooks và local downloads

Một `pandas.read_sql(...)` với service credential có thể tải 10 triệu customer records vào laptop, auto-cache, Jupyter output, .ipynb, Git, checkpoint và shared drive. Không chỉ kiểm soát câu truy vấn DB; quản lý **notebook identity, storage location, repo scanning, TTL và artifact permissions**.

### 15.4. Managed BI SaaS

Khi BI connector đọc dữ liệu và tạo extract ở SaaS, đó là một **recipient/data copy**. Review provider storage region, support access, subprocessors, retention/deletion và contractual scope. Không xem “dashboard có SSO” là bảo đảm mọi bản copy an toàn.

### 15.5. Report exports cần privacy release

Một histogram có nhóm 1 người hoặc nhiều filters cho phép trừ ra một user vẫn có thể tiết lộ dữ liệu dù không có email. Đặt **server-side release gate** trước CSV/PDF/API/download, không chỉ che ô bằng CSS.

### 15.6. Temporary query tables không được bỏ quên

CTAS, temp tables, cached extracts, notebook frames, downloaded files và scheduled exports có thể nằm ngoài retention của source. Data map phải ghi nhận có/không và khi nào cleanup.

## 16. Cloud warehouse UNLOAD, object storage và external stages

### 16.1. Xuất query tới object store

Các warehouse/cloud engines có cơ chế tương đương `UNLOAD`/`EXPORT DATA`/external stage, cho phép xuất query results trực tiếp tới object storage. Cú pháp và quyền khác nhau theo sản phẩm; không nên sao chép một ví dụ sang cloud khác mà giả định enforcement giống nhau.

Cần review:
- Query/service identity.
- Source columns/rows/tables.
- Destination bucket/container/project/account/region.
- Object prefix, overwrite/versioning.
- Object ACL và service grants.
- Encryption/key policy.
- Temp manifests, logs/failed shards.
- Signed URL/download rights.
- Retention, deletion, backup/replica.
- Cross-region/cross-border obligations.

### 16.2. Pseudocode export spec

```yaml
# PSEUDOCODE; not a vendor-native UNLOAD configuration.
cloud_export_job:
  job_ref: WEEKLY-SHIPPING-TEST-021
  source_dataset_ref: approved_weekly_metrics
  query_template_ref: weekly_by_region_v2
  verified_actor_ref: approved_analytics_worker
  verified_tenant_scope_ref: TENANT-TEST-A
  source_region_ref: REGION-A
  destination_resource_ref: approved_encrypted_export_bucket
  destination_region_ref: REGION-A
  fields:
    - week_start
    - region_group
    - delivered_count
    - on_time_count
  output_format: PARQUET
  retention_policy_ref: short_lived_export_schedule
  encryption_policy_ref: scoped_export_key
  unknown_fields: DENY
  recipient_ref: approved_internal_ops
  approval_state: TEST_ONLY
```

### 16.3. Bucket ACL và object sharing

Ngay cả query hợp lệ, một bucket có public-read hoặc cross-account read grant có thể làm file xuất bị lộ. Enforcement cần **resource policy, principal scope, encryption, object ownership, bucket access restrictions và evidence**. Không chỉ check `destination_region`.

### 16.4. Query result cache và temporary stage

Một warehouse có thể lưu cached query result ở project/layer khác; external stage hoặc retry file còn sau job lỗi. Review **data plane và control plane**, including failed exports, copy jobs, support access và vendor policies.

### 16.5. Partition/file naming có thể tiết lộ

Một path `s3://.../customer-email=.../` hoặc `tenant-name=VIP/...` có thể lộ identity/business metadata qua object listing, logs hoặc billing. Dùng opaque export ID và partition keys được duyệt, không raw PII trong filenames/paths.

### 16.6. Cross-region destination allowlist

Một ứng dụng không thể tự chọn mọi bucket URI từ user input; dùng trusted destination registry, KMS policy, egress/account/region constraints và signed approval. Nếu cloud provider không hỗ trợ enforcement trực tiếp, dùng mediated transfer service và compensating controls, ghi rõ limitation.

## 17. Mediated export service: chức năng và trạng thái

### 17.1. Luồng tiêu chuẩn

```mermaid
flowchart TD
  A[Requester authenticated] --> B[Resolve actor/tenant/purpose]
  B --> C[Validate product + columns + time range]
  C --> D[Trusted export policy and approval]
  D --> E{Approved?}
  E -->|No| F[DENIED / REVIEW_REQUIRED]
  E -->|Yes| G[Create bounded export job]
  G --> H[Read approved projection using scoped DB identity]
  H --> I[Streaming validation: schema/row/field/quality]
  I --> J[Classification + recipient release checks]
  J --> K[Encrypted file in approved storage]
  K --> L[Destination receipt and integrity checks]
  L --> M[Short-lived recipient link / entitlement]
  M --> N[Expiration, deletion and copy monitoring]
  O[Safe audit + incident hooks] -.-> D
  O -.-> G
  O -.-> K
```

### 17.2. State machine

```text
REQUESTED
 -> VALIDATING_SCOPE
 -> APPROVAL_REQUIRED / REJECTED
 -> APPROVED
 -> QUEUED
 -> RUNNING
 -> FILE_PREPARED
 -> RELEASE_CHECKED
 -> DESTINATION_VERIFIED
 -> AVAILABLE_TO_RECIPIENT
 -> EXPIRED / REVOKED / CLEANUP_PENDING / CLEANED
 -> CLOSED_WITH_EVIDENCE

On any execution error:
 FAILED_WITH_SAFE_ERROR
 PARTIAL_FILE_QUARANTINED
 REMEDIATION_REQUIRED
```

State phải phân biệt **approval** với **delivery** và **cleanup**; `APPROVED` không nghĩa file đã có, `FILE_PREPARED` không nghĩa recipient được phép tải.

### 17.3. Một source of truth cho approved templates

Không truyền arbitrary SQL trong request. Product registry xác định query template, fields, dimensions, recipient rules, max scope và privacy checks. Version thay đổi phải được review; file tạo từ phiên bản cũ có lifecycle riêng.

### 17.4. Cần queue/batch cho export lớn

Xuất nhiều rows trực tiếp trong HTTP request có thể gây timeout hoặc tài nguyên khổng lồ. Dùng background job/queue có quotas, concurrency, streaming, idempotency và cancellation; không dùng kết quả “request accepted” để thông báo file đã sẵn sàng.

### 17.5. Hạn chế các giá trị làm khóa

Export job ID nên là opaque, không chứa email, token, full query hoặc client secret. Object key nên lấy từ generated ID, không từ raw filename do user cung cấp. Query/template references và tenant scope vẫn có thể nhạy cảm, phải giới hạn audit/destination metadata.

### 17.6. File creation và publish phải atomic theo semantics

Nếu job bị fail giữa chừng, partial file phải nằm trong vùng isolated/quarantine, không xuất hiện dưới link đã chia sẻ. Chỉ publish khi **schema/content integrity/authorization/privacy release checks** đã đạt. Không đặt trạng thái READY dựa vào file existence.

### 17.7. Destination verification

Sau upload, kiểm tra resource/account/region, object version/id, expected content length/checksum, encryption/key config, access policy và retention metadata. Một response success từ storage API không tự chứng minh tất cả điều kiện đã đạt nếu không có target checks.

### 17.8. Thời gian và mục đích

Approved export có thể có expiration sau một window/case; không auto cho người dùng tải lại cùng dữ liệu sau nhiều tháng bằng permission cũ. Mỗi download cần xác minh current actor, permission/recipient, file status và revocation.

## 18. Spring Boot: API export với authorization trước truy vấn

Những ví dụ dưới đây là **pseudocode gần Java/Spring Boot** để diễn giải kiến trúc, **không phải mã production có đầy đủ beans/imports/security config**. Các classes service/registry/repository là abstractions cần thiết kế theo dự án.

### 18.1. Request DTO tối thiểu

```java
public record ExportRequest(
    String dataProductRef,
    LocalDate from,
    LocalDate toExclusive,
    String approvedRegionGroup,
    String recipientRef,
    String purposeRef
) {}
```

Không có `sql`, `tableName`, `includeAllColumns`, `tenantRef` hay `destinationUrl` do người gọi tự chọn. `purposeRef`/`recipientRef` trong request **phải đối chiếu** với registry và quyền actor, không tự cấp phép.

### 18.2. Một decision model rõ

```java
public enum ExportDecisionCode {
    ALLOW_APPROVED_SCOPE,
    DENY_NO_ACCESS,
    DENY_TENANT_SCOPE,
    DENY_PURPOSE,
    DENY_DATA_CLASS,
    DENY_RECIPIENT,
    DENY_DESTINATION,
    DENY_DATE_RANGE,
    DENY_SCHEMA_VERSION,
    REVIEW_REQUIRED
}

public record ExportAuthorization(
    ExportDecisionCode code,
    String policyVersion,
    String approvalRef,
    String approvedDestinationRef
) {
    public boolean allowed() {
        return code == ExportDecisionCode.ALLOW_APPROVED_SCOPE;
    }
}
```

`allowed()` không chứng minh file đã xuất xong; execution status là một object/workflow khác.

### 18.3. Controller nhận principal đã xác minh

```java
@RestController
@RequestMapping("/api/data-exports")
final class DataExportController {
    private final DataExportService service;

    DataExportController(DataExportService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<ExportJobView> start(
        @Valid @RequestBody ExportRequest request,
        Authentication authentication
    ) {
        VerifiedExportActor actor =
            trustedActorResolver.fromAuthentication(authentication);

        ExportJobView job = service.submit(actor, request);
        return ResponseEntity.accepted().body(job);
    }
}
```

`trustedActorResolver` và `ExportJobView` là illustrative abstractions. Khi production phải đảm bảo principal thật, multi-tenant scope, CSRF/session controls tùy context, input validation, rate/concurrency controls và safe exceptions.

### 18.4. Service kiểm tra policy trước query

```java
public ExportJobView submit(
    VerifiedExportActor actor,
    ExportRequest request
) {
    ApprovedProduct product =
        registry.resolveApprovedProduct(request.dataProductRef());

    ExportScope scope =
        scopeResolver.validateAndResolve(actor, request, product);

    ExportAuthorization decision =
        policy.evaluate(actor, scope, product);

    safeAudit.recordDecision(
        actor.actorRef(),
        product.productRef(),
        scope.purposeRef(),
        decision.code().name(),
        decision.policyVersion()
    );

    if (!decision.allowed()) {
        throw new ExportPolicyDeniedException(
            decision.code().name());
    }

    // Queue only a scoped, versioned job; no raw SQL or payload in request.
    return jobs.enqueueIdempotent(
        actor.actorRef(),
        scope,
        product.schemaVersion(),
        decision.approvalRef()
    );
}
```

Worker phải **revalidate current policy at execution** (request và job có thể cách nhau lâu), rồi dùng bounded/approved query. Không chỉ check policy khi tạo job, sau đó cho worker mở rộng scope tùy ý.

### 18.5. Worker service responsibilities

```text
Input:
  verified jobRef, productRef, actor/tenant/recipient/purpose,
  approval/policy version, trusted destination
Before query:
  revalidate expiry and scope against current authority
During query:
  use approved template/view with scoped DB role
  stream bounded result, no raw row logging
  reject unknown fields and unexpected classification
Before release:
  confirm business accuracy, privacy rules and file integrity
Publish:
  encrypt to approved storage and verify destination policy
Delivery:
  grant short-lived authenticated access to approved recipient
Afterward:
  audit safe metadata, expire/revoke access, cleanup and reconcile
```

### 18.6. Download phải được ủy quyền lại

Một attacker có link `/exports/{id}/download` không tự được lấy file: server cần verify **actor/current grant, recipient, tenant, status, retention, export scope** trước redirect hoặc stream. Signed URL chỉ là delivery mechanism, có TTL ngắn, not a substitute for recipient policy.

### 18.7. Không lưu signed URL/credentials vào logs

Một signed download URL là bearer capability. Khi job được tạo, audit `export_ref`, decision/outcome, file object ref và policy version theo quyền; không in raw URL, DB credential, file bytes hoặc client-provided filters chứa PII.

## 19. CSV, Parquet, JSON và output data contracts

### 19.1. Chọn format phù hợp không bỏ privacy

| Format | Lợi ích | Rủi ro cần review |
|---|---|---|
| CSV | Tương thích cao | Formula injection, thiếu schema/type/classification metadata |
| JSON | Linh hoạt/nested | Bất ngờ serialize raw nested PII |
| Parquet | Cột, nén, analytics hiệu quả | Schema/metadata/row groups có thể nhạy cảm |
| XLSX | Thuận tiện phân tích | Formulas, hidden sheets/metadata, downloads |
| PDF | Báo cáo cố định | Embedded metadata, copy/screenshot, small groups |
| SQL dump | Restore/migration | Full raw values/schema, nguy cơ rất cao |
| Backup snapshot | DR/failover | Full plaintext có thể xuất sau restore |
| Avro/Protobuf | Typed event schemas | Before-images, unknown fields, schema drift |

Không gán một format “an toàn” cố định; policy chủ yếu phụ thuộc **nội dung và nơi nhận**.

### 19.2. Schema version và unknown fields

Giả sử export v2 chỉ có `region_group, week_start, count`; source mới thêm `customer_phone`. Nếu serializer dùng `SELECT *`/generic DTO, field đó có thể đi vào file khi schema thay đổi. Export contract cần **explicit allowlist**, reject unexpected columns và regression tests.

### 19.3. Null/zero/suppressed semantics

Một cohort bị suppress không được xuất thành 0 khiến người nhận hiểu sai. Dùng trạng thái `SUPPRESSED`, `NOT_READY` hoặc không publish cell, với tổng/complementary suppression đủ để tránh differencing. Cùng logic phải áp CSV/Parquet/API, không chỉ dashboard.

### 19.4. Spreadsheet formula injection

Các ô từ user input cần serialization an toàn khi định mở trong spreadsheet. Cách escape tùy file/consumer và có thể thay đổi nghĩa dữ liệu; cần test cả CSV roundtrip và Excel/LibreOffice behavior nếu là ứng dụng nhận. Không đưa raw free-text không cần vào output.

### 19.5. File metadata cũng cần minimization

Filename chứa email/phone/tenant name, file properties, hidden XLSX sheets, Parquet statistics, ZIP listing và PDF metadata có thể tiết lộ thông tin ngay cả khi visible cells đã mask. Review **full artifact**, không chỉ body rows.

### 19.6. Export data dictionary

Một data contract nên có:
- Column name/type/nullable.
- Business meaning/formula.
- Classification/sensitivity.
- Source/provenance.
- Recipient/purpose.
- Known limitation.
- Retention/expiry.
- Schema version.
- Privacy release status.

Tránh đi kèm dataset một list user identities hoặc raw query secrets chỉ để “dễ giải thích”.

## 20. File integrity, manifest và secure publication

### 20.1. Một export không chỉ là chuỗi bytes

Một file “đúng” cần xác minh:
- Source query và snapshot/time window.
- Tenant/row/column scope.
- Record count hoặc aggregate totals.
- Schema version.
- No unexpected fields.
- Output privacy release.
- Destination region/account/resource.
- Encryption/key policy.
- File checksum/integrity.
- Recipient authorization.
- Lifecycle/expiry.
- Partial-file handling.

### 20.2. Manifest ví dụ

```json
{
  "export_ref": "EXP-TEST-20261130-011",
  "product_ref": "weekly_delivery_metrics_v2",
  "schema_version": 2,
  "source_snapshot_ref": "SNAPSHOT-TEST-073",
  "tenant_scope_ref": "TENANT-TEST-A",
  "row_count": 24,
  "file_format": "PARQUET",
  "file_sha256": "SYNTHETIC_HASH_PLACEHOLDER",
  "destination_resource_ref": "approved-export-bucket",
  "destination_region_ref": "REGION-A",
  "classification_ref": "INTERNAL_REVIEWED",
  "purpose_ref": "P-LOGISTICS-OPERATIONS",
  "retention_policy_ref": "KPI_EXPORT_SHORT_LIVED",
  "approval_ref": "APPROVAL-TEST-041",
  "verification_status": "PENDING"
}
```

Không đặt raw source credentials, link tải file hoặc customer list vào manifest. `file_sha256` ở đây chỉ placeholder, **không phải một hash hợp lệ**.

### 20.3. Checksum ≠ authenticity

Một SHA-256 checksum phát hiện bytes thay đổi nếu người kiểm tra có một giá trị tham chiếu đáng tin, nhưng attacker có thể sửa cả file và checksum nếu cả hai cùng không được bảo vệ. Nếu cần authentication/integrity provenance, có thể dùng **ký số/HMAC/chữ ký manifest** và key governance; cần kiểm thử trust roots, rotation và implementation.

### 20.4. Record count ≠ completeness tuyệt đối

Hai exports có 100 rows vẫn có thể khác records/tenant/cutoff. Để chứng minh completeness cần source snapshot/watermark, business keys, reconciliation hoặc totals theo scope. Đừng log toàn bộ raw primary keys vào manifest khi có thể giữ verification ở vùng hạn quyền.

### 20.5. Atomic publish

Viết file vào **staging private path**, validate schema/content/encryption và chỉ sau đó publish object version/link. Job failed phải quarantine/cleanup partial, không gửi một CSV bị cắt nửa chừng có thể gây decision sai.

### 20.6. Format-specific metadata

Parquet row groups/statistics, XLSX hidden sheets/properties, PDF embedded objects và ZIP file entries cần được review nếu có thể chứa nhãn/identifiers. Không coi “đã mask nhìn thấy” là đã xử lý mọi data surfaces.

## 21. Encryption, KMS và quyền giải mã file export

### 21.1. Ba thời điểm cần bảo vệ

- **Trong truy vấn:** Row values có thể hiện diện dạng plaintext ở database engine, memory, network buffers và app worker.
- **Trong truyền tải:** TLS/mTLS hoặc kênh có xác thực phù hợp ngăn nghe lén/chỉnh sửa trên đường truyền trong phạm vi bảo đảm của nó.
- **Trong lưu trữ:** At-rest encryption, file/object keys, IAM và destination security controls bảo vệ các bản lưu.

Một file export đã encrypted vẫn có thể bị đọc bởi principal được cấp quyền decrypt/download; encryption **không thay source export authorization hoặc recipient/purpose review**.

### 21.2. Envelope encryption

```mermaid
flowchart LR
  A[Approved export projection] --> B[Encrypt with scoped data key]
  B --> C[(Ciphertext object)]
  D[KMS/HSM key policy] --> E[Wrap/unwrap according to allowed case]
  E -.-> B
  C --> F[Recipient authenticated and approved]
  E --> G[Authorized decrypt operation]
  F --> G
  G --> H[Controlled use of plaintext]
  I[Audit + retention] -.-> C
  I -.-> G
```

Đây là **mô hình khái niệm**; dùng thư viện/managed crypto được thẩm định, không tự thiết kế thuật toán hoặc đưa key material vào logs.

### 21.3. Key policy và object policy là hai cổng

Một principal có `GetObject` nhưng thiếu quyền dùng key có thể chưa đọc được plaintext; một principal có KMS decrypt nhưng không thể tải ciphertext cũng có thể chưa có data. Tuy nhiên phải xét **cả chuỗi effective permissions**, kể cả ability to grant oneself access, assume role, copy object hoặc restore snapshot.

### 21.4. Tách nghĩa vụ và key custody

Một export cho vendor có thể dùng mã hóa theo recipient key hoặc managed file transport. Cần biết:
- Ai giữ keys.
- Ai có quyền decrypt.
- Có key rotation/expiry/revocation thế nào.
- Key/backup ở region nào.
- Có plaintext temp copies không.
- Có đủ DR nếu key bị mất không.
- Có audit và xử lý sự cố key compromise không.

### 21.5. Cryptographic erasure và giới hạn

Hủy key có thể hỗ trợ crypto-erasure trong kiến trúc phù hợp khi không còn key/plaintext copy, nhưng:
- Không xóa được file đã được decrypt và tải.
- Không có hiệu lực nếu có key replicas/backup khác.
- Không nên phá key dùng chung cho dữ liệu còn hợp lệ.
- Xóa alias/ref không chắc xóa material.
- Cần evidence và lifecycle review.

Không ghi `DELETED_EVERYWHERE` chỉ vì key disable.

### 21.6. Export format và password-protected archives

ZIP/password bảo vệ bằng mật khẩu yếu hoặc gửi password cùng file trong một email không đáp ứng strong security design. Dùng cơ chế authenticated encryption và key delivery được duyệt, tránh secret qua chat/email/logs.

### 21.7. TLS không chứng minh destination đúng

TLS tới attacker-controlled endpoint vẫn có thể bảo vệ đường truyền... cho attacker. Cần **approved destination identity, certificate validation, network egress restrictions và trusted storage resource mapping** bên cạnh TLS.

## 22. Destination, download links, sharing và các bản sao

### 22.1. File store là một data asset riêng

Một export từ `orders` sang bucket B có metadata riêng:

```yaml
export_asset_ref: EXP-TEST-20261130-011
source_product_ref: weekly_delivery_metrics_v2
owner_ref: logistics_data_owner
classification_ref: INTERNAL_REVIEWED
purpose_ref: P-LOGISTICS-OPERATIONS
recipient_refs:
  - approved_ops_group
destination_ref: internal_export_vault
region_ref: REGION-A
encryption_key_ref: approved_export_key
retention_policy_ref: short_lived_export_schedule
access_policy_ref: recipient_scoped_download
expiry_state: NOT_EXPIRED
source_snapshot_ref: SNAPSHOT-TEST-073
schema_version: 2
status: illustrative_only
```

Metadata là ví dụ, không phải policy engine. `region_ref` không tự chứng minh mọi copies/downloads cùng region.

### 22.2. Signed URL là bearer capability

Một signed download URL có thể được chia sẻ hoặc log, và ai sở hữu URL trong thời hạn hiệu lực có thể có khả năng tải theo semantics của provider. Giảm rủi ro bằng:
- TTL ngắn, scope đúng object/version/method.
- Chỉ tạo sau user/server authorization.
- Không ghi raw URL vào logs, tickets, tracing.
- Không nhúng token vào filename.
- Khả năng revoke/deny qua resource policy, auth proxy hoặc key/ACL phù hợp.
- Theo dõi download event và recipient.
- Không tự coi link expiry là đã xóa dữ liệu được tải.

### 22.3. Một người nhận có thể tạo nhiều bản

Sau khi tải, dữ liệu có thể tới:
- Browser download folder.
- Endpoint backup/cloud sync.
- Shared drive/team folder.
- Email/chat attachment.
- Spreadsheet/BI client cache.
- Vendor object storage.
- Ticket/case artifact.
- Local notebook/git commit.

Export governance cần **recipient policies, storage guidance, retention, DLP và audit/incident response**. Không thể đảm bảo thu hồi tuyệt đối file đã nằm ở bên thứ ba chỉ bằng khóa link nguồn.

### 22.4. Không dùng public bucket làm export landing

Dù file chỉ sống vài phút, public object exposure có thể làm mọi người đọc được. Ưu tiên private store với explicit authorized identities, network/access restrictions, encryption, default-deny và capability review.

### 22.5. Email attachment vs controlled portal

Email attachment khó thu hồi, copy theo mailbox archives và forward chain. Với restricted data, ưu tiên portal có auth/revalidation và download expiry theo policy; nếu vẫn gửi email cần purpose/recipient/encryption/contract review và vận hành riêng.

### 22.6. Export cho vendor và cross-border

Trước khi gửi CSV/Parquet cho external processor, kiểm tra **approved purpose, fields, recipient, geographic location, onward transfer, contract, retention, incident và deletion**. Một database ở nội địa không tự đảm bảo file export tới SaaS khác tuân yêu cầu lưu trữ/chuyển dữ liệu.

### 22.7. Export toàn bộ backups không dành cho support

Support thường chỉ cần case-specific metadata hoặc synthetic reproduction. Không đính kèm full production DB dump vào ticket vendor để xử lý lỗi nhỏ; thiết kế diagnostic packages giảm dữ liệu và approval phù hợp.

## 23. DLP, secret scanning và chống rò qua exports

### 23.1. DLP ở nhiều điểm

- **Trước truy vấn:** Asset/classification/field policy.
- **Trước serialization:** Schema allowlist và data minimization.
- **Trước publish:** Content scanning/validation theo dữ liệu được phép.
- **Ở destination:** Object store data classification/access alerts.
- **Khi share/download:** Recipient/path/size/access monitoring.
- **Sau phát hành:** DLP/incident findings và retention/copy review.

DLP chỉ là defense in depth; không ngăn mọi exfil từ actor được phép đọc plaintext.

### 23.2. Scanner có giới hạn

Một scanner có thể không nhận ra:
- Custom identifiers và bí mật không đúng regex.
- Base64/encoded/nested JSON.
- Encrypted/compressed files không có quyền scan.
- Binary/proprietary formats.
- Before-image trong Kafka/CDC.
- Small-cell aggregates có inference risk.
- File đã tải offline.
- Vendor internal copies.

Không có finding ≠ bảo đảm file không nhạy cảm.

### 23.3. Không để scanner alert chứa dữ liệu vi phạm

Một alert kiểu `Found secret: <RAW_VALUE>` tạo bản sao credential trong SIEM/email/chat. Chỉ ghi `finding_ref, export_ref, detector/classification, destination, status, owner` và evidence pointer hạn quyền; raw match nếu thực sự cần phải trong controlled evidence vault.

### 23.4. Data tagging không thay read grants

Một table có `classification=RESTRICTED` chỉ có tác dụng khi access/export policy thật sự enforce. Nếu DB owner có thể đổi label hoặc export worker đọc raw table qua role khác, tagging là metadata chưa đủ.

### 23.5. False positive vs false negative

DLP có thể chặn nhầm file không nhạy cảm và bỏ sót file có PII. Cần review workflow, severity, whitelist exceptions có expiry, test fixtures và tránh cho user tự override vô hạn. Không lặp raw payload vào log để điều tra scanner.

### 23.6. Phát hiện export không mong đợi

Tín hiệu:
- Row count/bytes vượt baseline theo policy.
- Query nhiều pages trên user/contact tables.
- New export file destination.
- New cloud snapshot share/cross-account copy.
- DB role mới có broad SELECT/backup privileges.
- Query tool/BI connector mới.
- Repeated denied attempts/permission changes.
- Unusual KMS decrypt or external stage.
- Synthetic marker ở sink không được duyệt.
- Historical exports quá retention.

Những tín hiệu này **không tự chứng minh** chủ thể cố ý exfiltrate; triage theo bối cảnh.

## 24. Rate limits, quotas và Resource Governance

### 24.1. Ngăn query gây tải quá mức

Bulk export có thể tiêu thụ CPU/IO/bandwidth, khóa giao dịch, tạo temp files và làm chậm workloads. Thiết kế:
- Export qua replica/projection nếu đúng data governance.
- Query timeout/memory limits.
- Max rows/bytes/time window theo product.
- Worker concurrency và per-tenant quotas.
- Cursor/streaming có backpressure.
- Cancel jobs khi actor/approval bị thu hồi.
- Avoid giant in-memory collections.
- Progress/partial file handling.

### 24.2. Rate limit là hỗ trợ, không phải privacy boundary

Giới hạn 100 rows/request có thể bị caller lặp 10.000 lần. Tương tự daily quota có thể bị vượt qua nhiều actors/credentials nếu tổ chức không theo dõi purpose-level usage. Quan trọng nhất là **role, projection, recipient và authorization** trước khi đếm.

### 24.3. Cần tránh information leakage qua errors

Một query không được phép không nên trả `totalRows=1` hoặc danh sách columns thật của table restricted. Error contract nên có bounded `DENY_EXPORT_POLICY` và request ref, không hiện data count/SQL query/raw trace.

### 24.4. Cân bằng cancellation và audit completeness

Nếu job bị hủy nửa chừng, file partial không được trở thành download hợp lệ. Vẫn cần safe audit status, cleanup queue/temp objects, không log rows. Retention tạm phải có TTL kể cả worker crash.

### 24.5. Workload isolation

Một scheduled export cho partner không nên chạy cùng DB superuser connection hoặc có quyền khóa/migrate production tables. Dedicated service roles, pool limits, DB statement timeouts và job queue giúp giảm blast radius.

### 24.6. Không hạ yêu cầu bảo vệ vì deadline

Trong trường hợp khẩn cấp, có thể có **approved break-glass** với time-bound access, case, owner, minimized data, destination và hậu kiểm. Không nên bypass source minimization và đưa full DB lên laptop chỉ vì báo cáo cần gửi gấp.

## 25. Data quality, completeness và schema drift

### 25.1. File bảo mật nhưng dữ liệu sai vẫn gây hại

Một export có đúng encryption/IAM nhưng trộn tenants, thiếu records, dùng timezone sai hoặc sum sau join fan-out sẽ tạo quyết định sai. Vì vậy **privacy/security release** và **business data quality** là hai cổng riêng.

### 25.2. Kiểm tra query grain

Ví dụ bảng `orders` nối với `order_items` và `delivery_attempts` có thể nhân số dòng, khiến `SUM(order_amount)` phóng đại. Nên xác định grain và pre-aggregate trước join; test duplicate/out-of-order/corrections.

### 25.3. Time consistency

Một export 30 ngày phải định nghĩa **event time hay ingestion time**, timezone, inclusive/exclusive boundaries và snapshot consistency. Nếu đọc nhiều pages trong DB thay đổi liên tục, có thể xuất duplicate/missing records giữa pages; sử dụng snapshot/transaction semantics phù hợp quy mô và mức consistency cần.

### 25.4. Data completeness metadata

```json
{
  "export_ref": "EXP-TEST-20261130-011",
  "schema_version": 2,
  "source_snapshot_ref": "SNAPSHOT-TEST-073",
  "data_as_of": "2026-11-30T08:00:00Z",
  "completeness_status": "VERIFIED_FOR_DEFINED_SCOPE",
  "privacy_release_status": "APPROVED_FOR_RECIPIENT",
  "record_count": 24
}
```

Đây là **mẫu giả lập**, không phải kết quả có thật. Completeness status phải đến từ logic/evidence được kiểm thử, không do frontend tự chọn.

### 25.5. Null và suppressed cell

`NULL` có thể nghĩa “không biết”, “không áp dụng”, “chưa có dữ liệu” hoặc “bị chặn vì privacy”. Không biến mọi trạng thái thành zero hoặc để người nhận suy ra hidden small-cell qua totals.

### 25.6. Source changes giữa request và execution

Approval có thể dành cho schema version 2, nhưng khi worker chạy thì bảng đã có cột mới. Source projection/serialization phải **pin/query approved schema** và fail on unknown fields. Đồng thời revalidate current policy/approval, không dùng old token để export bản mới.

### 25.7. Validation samples cũng là dữ liệu

Một QA report đính 10 rows raw để giải thích mismatch là một mini-export; cần dùng synthetic/masked sample hoặc evidence vault có scope. Không in bad rows chứa PII vào CI logs.

## 26. Retention, deletion, legal hold và vòng đời export

### 26.1. Bốn tài sản tách biệt

1. **Source DB:** Records gốc.
2. **Intermediate export state:** Cursor, temp table, buffered chunks, retries, partial files.
3. **Released export file:** Object/file với ACL, encryption, recipient, expiry.
4. **Downstream copies:** Downloads, email, BI cache, vendor, archive, backups.

Mỗi nơi có **owner, classification, location, retention, hold, deletion và evidence** riêng.

### 26.2. Retention trigger

Có thể dựa vào completion, job close, delivery date, case resolution hoặc schedule đã duyệt. Không hardcode “mọi export xóa sau 24h” như quy tắc pháp lý chung; con số phải dựa purpose và policies thực. Ngược lại, “lưu vô hạn để tiện tải lại” không phù hợp data minimization.

### 26.3. Link expiry không phải file deletion

Một signed URL hết hạn không xóa object. Một job `REVOKED` không tự xóa copies bên nhận. Cần source/object/version cleanup, storage lifecycle, recipient notifications nếu cần và evidence theo target.

### 26.4. Correction và deletion ở source

Khi một record được sửa/xóa ở source, export đã tạo trước có thể giữ dữ liệu cũ:

- Nếu file chưa được tải, có thể revoke/replace.
- Nếu thuộc hệ kiểm soát nội bộ, có thể reissue/notify consumers.
- Với vendor/external recipient, thực hiện yêu cầu điều chỉnh/xóa theo contractual/lifecycle obligations.
- Với immutable archive/backup, cần policy/hold/restore reconciliation.
- Với derived aggregate không còn gắn chủ thể, cần đánh giá lifecycle riêng.

Không có một thao tác `DELETE WHERE customer_id` trên mọi CSV/Parquet; phải biết lineage/recipient/copy map và khả năng thực thi.

### 26.5. Quản trị downloadable copies

Một log `DOWNLOAD_SUCCESS` chỉ chứng minh một request đã hoàn tất theo quan sát hệ, không biết người tải đã forward file tới đâu. Có thể đặt policy sử dụng, DLP/endpoint controls, recipient agreement và audits, nhưng báo cáo phải nêu **giới hạn quan sát**.

### 26.6. Legal hold không phải lý do giữ tất cả

Nếu có nghĩa vụ giữ một tập dữ liệu cho mục đích cụ thể, hold phải có authority, scope, owner, review và access restrictions. Không nhân bản thêm CSV “để phòng hold” rồi giữ vô hạn.

### 26.7. Restore không được hồi sinh export hết hạn

Một backup object store có thể chứa export đã hết hạn; sau DR restore phải **reapply current retention/deletion ledger và ACL**, không tự cấp lại các signed URLs cũ hoặc public shares.

### 26.8. Data product deprecation

Khi metric/export workflow bị bỏ, review scheduled jobs, residual files, KMS grants, queues, BI extracts, vendor copies, retention và backup restores. Không để zombie export endpoints tiếp tục phục vụ dữ liệu.

## 27. Cross-region, SaaS, partner và AI recipient boundaries

### 27.1. Destination phải cụ thể

“Cloud bucket” không đủ. Cần xác định account/project, bucket/object prefix, region, provider, storage class, identity readers, KMS key, vendor support, replication và retention. Một bucket ở region khác có thể là cross-region/cross-border transfer theo bối cảnh cần review.

### 27.2. Internal export sang SaaS vẫn là data sharing

Khi một BI tool, support SaaS hoặc AI provider nhận query results, nó có thể lưu caches, logs, backups và dùng subprocessors. Phải kiểm tra **primary data location, processing, support access, retention/training terms, onward transfers** qua contract và cấu hình cụ thể. Không suy toàn bộ từ một câu marketing “regional hosting”.

### 27.3. Data residency không chỉ là source DB

Production database ở Region A nhưng CSV export tới workspace ở B, SIEM/logs ở C và vendor backup ở D thì hệ có nhiều data locations. Copy graph phải có cả **file exports và transitive copies**, không chỉ DB replicas.

### 27.4. AI có thể biến một query result thành input mới

Một analyst gửi full customer list cho AI assistant để “tạo summary” là data sharing/processing và có thể ngoài purpose. Nếu chỉ cần tỷ lệ theo tuần, export approved aggregate trước rồi mới đưa vào AI tool được phê duyệt; không dựa vào prompt “đừng tiết lộ PII” sau khi model đã nhận raw data.

### 27.5. Cross-border review theo bối cảnh

Điều kiện chuyển dữ liệu cá nhân hoặc regulated data qua quốc gia phụ thuộc luật/hợp đồng/role và tình huống hiện hành. Technical team phải cung cấp **data map, categories, recipients, locations, security controls, retention**, còn kết luận pháp lý do bộ phận có thẩm quyền xác minh. Không áp công thức pháp lý chung cho mọi nước.

### 27.6. Vendor offboarding

Khi ngừng chia sẻ:
- Disable/revoke export jobs và tokens.
- Thu hồi download grants.
- Kiểm kê historical files và copies.
- Yêu cầu xử lý deletion/return theo policy/contract.
- Xác minh hoặc ghi pending/unknown.
- Xử lý backup and logs theo lifecycle.
- Ghi evidence, owner và dates.

Không kết luận “đã xóa” chỉ vì API token bị revoke.

## 28. Logging, audit và telemetry cho export

### 28.1. Audit event an toàn

```json
{
  "event_type": "database_export_attempt",
  "event_version": 3,
  "export_ref": "EXP-TEST-20261130-011",
  "actor_ref": "ACTOR-TEST-004",
  "tenant_scope_ref": "TENANT-TEST-A",
  "product_ref": "weekly_delivery_metrics_v2",
  "purpose_ref": "P-LOGISTICS-OPERATIONS",
  "recipient_ref": "approved_ops_group",
  "destination_ref": "controlled_internal_exports",
  "policy_version": 3,
  "decision_code": "ALLOW_APPROVED_SCOPE",
  "operation_status": "QUEUED",
  "request_ref": "REQ-TEST-872"
}
```

Không chứa SQL literal, raw row, email/phone, object signed URL, DB credential, auth header hoặc file bytes. `actor_ref` và `tenant_scope_ref` vẫn có thể là metadata nhạy cảm, cần IAM/retention.

### 28.2. Những gì audit nên lưu

- Actor verified identity/class và approved purpose.
- Source data product/template/schema version.
- Tenant/time/row scope ref ở mức đủ trace.
- Decision, policy version, approval ref.
- File/destination refs, classification, integrity status.
- Record count/byte size nếu không gây disclosure.
- Download/revoke/cleanup events.
- Copy/deletion/correction status theo downstream target.
- Exception/gap và reviewer.
- Không lưu raw source payload “để đối soát”.

### 28.3. Các trạng thái quan trọng

```text
REQUESTED
POLICY_DENIED
APPROVED
JOB_QUEUED
READ_RUNNING
FILE_CREATED_PRIVATE
RELEASE_APPROVED
DESTINATION_VERIFIED
RECIPIENT_ACCESS_GRANTED
DOWNLOADED
EXPIRED
REVOKED
CLEANUP_PENDING
CLEANUP_VERIFIED
CLOSED_WITH_GAPS
```

Chỉ gắn trạng thái đã có **evidence**, phân biệt job thành công với recipient đã tải và data cleanup. Không coi `DOWNLOADED` là người nhận đã xóa file sau này.

### 28.4. Logs/traces/metrics không được tạo export mới

- Không log `SELECT *` query results.
- Không log SQL parameters có PII/secret.
- Không in exception chứa raw rows/connection strings.
- Không đưa export tokens hoặc download URLs vào traces.
- Không gắn `customer_id` vào metric labels.
- Không đính kèm raw file cho alert/ticket.
- Không để test failure auto-dump entire CSV.

### 28.5. Audit store cũng cần residency/access

Một central SIEM/APM có thể ở region khác source. Audit metadata cần data classification/location/purpose/retention riêng, đặc biệt nếu chứa user refs hoặc dataset scope. Việc dùng “security audit” không miễn data minimization.

### 28.6. Quản lý missing evidence

Nếu object store trả success nhưng destination ACL chưa kiểm tra, đánh dấu `DESTINATION_CHECK_PENDING`, không phải `VERIFIED`. Nếu vendor không cung cấp deletion evidence, ghi `UNVERIFIED_VENDOR_COPY`; không tự giả định cleanup.

## 29. Monitoring, alerting và chỉ số hiệu quả

### 29.1. Danh mục chỉ số

| Metric | Ý nghĩa | Cảnh báo |
|---|---|---|
| `export_requests_total` | Xu hướng requests theo approved products | Không gắn raw user filters |
| `export_denied_total` | Policy denials | Không tự quy mọi denial là attack |
| `export_rows_total` | Khối lượng xuất theo data class | Small-group inference khi public |
| `export_bytes_total` | Data moved | Không thay permission verification |
| `export_job_duration_ms` | Hiệu năng | Phân tách queue/query/upload |
| `export_quarantine_total` | Partial/unsafe files | Phải có cleanup |
| `export_schema_rejection_total` | Schema drift | Không auto allow unknown fields |
| `export_destination_mismatch_total` | Wrong account/region | Incident triage |
| `export_privilege_change_events` | DB/cloud role changes | Effective entitlements review |
| `export_download_attempts_total` | Access usage/abuse | Không log signed URL |
| `export_retention_overdue_total` | Expired files chưa cleanup | Hold/context review |
| `export_copy_unverified_total` | Gaps với external recipients | Không coi unknown=zero |
| `export_correction_pending_total` | Derived files stale | Reissue/revoke as required |
| `export_key_policy_violation_total` | Key grants ngoài scope | Tách from successful decrypt |
| `export_data_quality_failures_total` | Wrong snapshot/rows/semantics | Accuracy gate |
| `export_small_cell_suppression_total` | Statistical disclosure control | Không gắn hidden cell counts |
| `export_unapproved_tool_findings` | BI/JDBC/notebook path | Không chỉ monitor export API |

### 29.2. Không có alert không chứng minh an toàn

Một user có quyền SELECT raw rows, dùng psql client qua network approved, có thể lưu local file mà DB không có application-level export event. Cloud snapshot API cũng có log riêng. Cần **inventory coverage**, control-plane audit, DB activity/context, network and DLP, không dựa vào một dashboard.

### 29.3. Metric cardinality và dữ liệu cá nhân

`export_count{customer_email=...}` tạo bản sao email vào time-series. Dùng bounded labels như `product_class=KPI`, `decision=DENY`, `format=CSV`, không raw subject IDs hoặc full destination URLs.

### 29.4. On-call runbook

Một alert lớn (ví dụ row counts vượt policy) cần review:
- Approved job/actor/purpose?
- Query template/roles?
- Actual rows/bytes/destination?
- Evidence of receipt/download?
- Permissions/KMS?
- Downstream copies?
- Classification/tenant scope?
- Immediate containment needs?
- Whether false positive/baseline change?

Không paste raw file/secret vào incident channel để “cho team xem nhanh”.

### 29.5. Cost optimization không tự hợp thức hóa full export

Xuất raw table một lần sang lake có thể rẻ hơn queries theo yêu cầu, nhưng tăng dữ liệu sao chép/độ khó xóa/quyền. Đánh giá cả **cost, latency, auditability, privacy, purpose, retention** chứ không chỉ DB performance.

## 30. Threat modeling và risk register cho database exports

### 30.1. Kịch bản thực tế để kiểm tra thiết kế

| ID | Kịch bản | Lỗ hổng chính | Kiểm soát cần chứng minh |
|---|---|---|---|
| **DBX-01** | Support agent tải toàn bộ contacts | Xem case bị dùng làm bulk read | Purpose/case-bound export policy |
| **DBX-02** | Analyst SELECT raw phone từ production | Direct SQL quá rộng | Scoped DB views/grants |
| **DBX-03** | Export 100 rows/page lặp hàng nghìn trang | LIMIT bị bypass bằng pagination | Aggregate purpose-level controls |
| **DBX-04** | psql `\copy` ghi file ở laptop | Chỉ chặn server COPY | Least-privileged DB access, mediation |
| **DBX-05** | `COPY TO STDOUT` stream raw results | Quyền SELECT được dùng xuất | Role/source projection |
| **DBX-06** | Server-side COPY ghi file ở DB host | File permission quá rộng | Restrict server file grants/path |
| **DBX-07** | `pg_dump` full schema cho debug | Full raw data ngoài purpose | Dedicated backup/export workflow |
| **DBX-08** | User dùng superuser để xuất | RLS/grants bị bypass | Privileged role review/JIT |
| **DBX-09** | View owner bypass tenant RLS | Security context hiểu sai | View/definer semantics tests |
| **DBX-10** | Pool giữ session tenant cũ | RLS context bị lệch | Trusted transaction-scoped tenant |
| **DBX-11** | Client tự SET `app.tenant_ref` | GUC không đủ làm auth | No untrusted direct SQL |
| **DBX-12** | Export role kế thừa raw table SELECT | Privilege inheritance | Effective grant inspection |
| **DBX-13** | Export job SELECT * | Schema drift phát thêm PII | Field allowlist/reject unknown |
| **DBX-14** | SQL injection dẫn tới UNION raw table | Dynamic SQL | Template/binding/least privilege |
| **DBX-15** | Report author chọn groupBy=email | Dynamic dimensions | Dimension allowlist |
| **DBX-16** | Client request tự khai `approved=true` | Trust unverified approval | Server-side authority registry |
| **DBX-17** | Tenant A tải rows B qua filter | Tenant boundary failure | Auth before SELECT + RLS tests |
| **DBX-18** | Snapshot share sang account khác | Cloud control-plane permission | Resource/account/region restrictions |
| **DBX-19** | Backup writer kiêm restore+decrypt admin | Effective data exfil power | SoD/JIT/KMS |
| **DBX-20** | DR vault dùng để phục vụ BI | Purpose mixing | Independent analytics projection |
| **DBX-21** | CDC connector snapshot toàn customer table | Bootstrap overcollection | Controlled snapshot/table filters |
| **DBX-22** | CDC emits before-images chứa secrets | Payload schema gap | Payload tests/secret exclusion |
| **DBX-23** | Kafka DLQ giữ failed raw message | Untracked copy | DLQ access/TTL/cleanup |
| **DBX-24** | Warehouse unload tới public bucket | Destination ACL | Private bucket/resource policy |
| **DBX-25** | External stage trỏ tới unapproved region | Location scope | Trusted destination registry |
| **DBX-26** | Export filename chứa customer email | Metadata leakage | Opaque file/object refs |
| **DBX-27** | Parquet metadata giữ sensitive key | Format-specific leakage | Full artifact inspection |
| **DBX-28** | CSV mở như công thức spreadsheet | Formula injection | Safe CSV/XLSX serialization |
| **DBX-29** | Download link bị paste vào ticket | Bearer URL disclosure | Short TTL + no URL logging |
| **DBX-30** | Signed link hết hạn nhưng object còn | Lifecycle misconception | Storage TTL/cleanup |
| **DBX-31** | Destination file encrypted nhưng KMS grants rộng | Decrypt privilege | Key/reader chain audit |
| **DBX-32** | Hash/checksum bị sửa cùng file | Integrity ≠ authenticity | Trusted manifest/signature if needed |
| **DBX-33** | User tải CSV rồi forward qua email | Uncontrolled downstream copy | Recipient policy/DLP/incident |
| **DBX-34** | BI viewer “underlying rows” vượt chart | Export UI bypass | Server-side release gate |
| **DBX-35** | Notebook cache giữ raw customers | Untracked endpoint copy | Endpoint/test data governance |
| **DBX-36** | AI tool tự viết SQL query | Prompt/action privilege | Approved data products, tool auth |
| **DBX-37** | Log SQL binds chứa phone/password | Telemetry copy | Safe logging/no raw binds |
| **DBX-38** | Export scanner in raw match trong alert | Detection re-disclosure | Finding refs/evidence vault |
| **DBX-39** | Script dump in connection string | Credential leak | Secret manager/workload identity |
| **DBX-40** | Partial file được publish sau crash | Unsafe atomicity | Private staging/verified publish |
| **DBX-41** | Export trộn hai snapshot/time windows | Consistency gap | Snapshot/watermark semantics |
| **DBX-42** | Join fan-out làm tăng revenue | Wrong grain | Data quality/reconciliation |
| **DBX-43** | Small-cell aggregate=1 công bố public | Attribute disclosure | Release/privacy policy |
| **DBX-44** | Suppressed cell bị suy từ totals | Differencing | Complementary suppression/query review |
| **DBX-45** | Source delete nhưng file export cũ còn | Derived copy lifecycle gap | Copy inventory/revoke/reissue |
| **DBX-46** | Object version sau purge vẫn truy cập | Incomplete delete | Version/snapshot reconciliation |
| **DBX-47** | Backup restore hồi sinh export hết hạn | Lifecycle after recovery | Deletion/ACL reapplication |
| **DBX-48** | Vendor nhận rồi tạo onward exports | Contract/copy unknown | Recipient/subprocessor review |
| **DBX-49** | Data residency ở source nhưng export sang C | Location mismatch | Cross-region transfer assessment |
| **DBX-50** | Approval hết hạn trước worker execution | TOCTOU policy drift | Revalidate before query/release |
| **DBX-51** | Role được revoke sau khi file tạo | Existing artifact access | Reauthorize download/revoke |
| **DBX-52** | File encrypted bằng key chung rồi key hủy | DR collateral loss | Scoped key lifecycle |
| **DBX-53** | Query output preview chứa contact | View/export policy bypass | Preview scope & safe fields |
| **DBX-54** | Dev copy production records vào test CSV | Synthetic test bypass | Test fixture review |
| **DBX-55** | Audit không capture snapshot share event | Instrumentation gap | Cloud control-plane monitoring |
| **DBX-56** | File retention overrun không ai chịu trách nhiệm | Zombie exports | Owner/expiry cleanup |
| **DBX-57** | Vendor deletion ACK được coi physical purge | Evidence gap | Verified/pending target states |
| **DBX-58** | Export HTTP status 202 được coi success | Async state misunderstanding | Job state/receipt validation |
| **DBX-59** | RLS policy chỉ test với owner role | False confidence | Test unprivileged export role |
| **DBX-60** | DLP no findings được coi no exfil | Detection coverage gap | Inventory/negative tests |

Những trường hợp này là **kịch bản thiết kế/kiểm thử**, không phải lỗ hổng đã được phát hiện của một hệ thống cụ thể. Tất cả findings thực tế phải có scope, evidence, likelihood/impact, owner và tình trạng khắc phục.

### 30.2. Risk register mẫu

```yaml
risk_ref: DBX-TEST-RISK-017
state: NEEDS_VERIFICATION
source_asset_ref: orders.customer_delivery_data
data_classification_ref: RESTRICTED
tenant_scope: MULTI_TENANT
scenario:
  actor_class: analytics_worker
  attempted_action: BULK_EXPORT
  weakness_hypothesis: role_can_read_raw_table_and_choose_destination
  consequences:
    - unintended_personal_data_copy
    - cross_tenant_disclosure
    - uncontrolled_retention
trust_boundaries:
  - production_db_to_export_worker
  - export_worker_to_cloud_storage
  - cloud_storage_to_recipient
controls_to_verify:
  preventive:
    - approved_query_template
    - source_side_field_and_tenant_scope
    - destination_allowlist
    - role_separation
    - encryption_and_key_policy
  detective:
    - export_decision_audit
    - snapshot_and_unload_control_plane_events
    - synthetic_exfil_negative_test
  corrective:
    - revoke_export_grant
    - quarantine_export_file
    - recipient_copy_inventory
    - cleanup_or_reissue
evidence:
  scope: sandbox_with_synthetic_records
  policy_version: 3
  verification_state: PENDING
owners:
  data: order_data_owner
  engineering: database_platform
  security: data_protection
  privacy: privacy_governance_reviewer
review_triggers:
  - new_raw_column
  - changed_export_destination
  - new_database_role
  - new_cloud_backup_method
  - new_vendor_or_ai_consumer
  - data_deletion_or_hold_policy_change
```

Đây là **mẫu giả lập**, không phải finding production. `PENDING` không thể đổi thành `PASS` nếu chưa có test evidence.

### 30.3. Phân loại ưu tiên rủi ro

- **Cấp tính chất dữ liệu:** credentials/keys, personal/regulated data, business confidential, public.
- **Cấp quy mô:** một case, một tenant, multi-tenant, toàn database.
- **Cấp khả dụng của bản sao:** link chưa tải, downloaded, replicated, vendor copy, long-term backup.
- **Cấp quyền:** người đọc dữ liệu, người có thể share/export, người có thể decrypt/restore, người có thể tự nâng quyền.
- **Cấp người nhận:** internal controlled, external contracted, unknown/public.
- **Cấp khả năng sửa sai:** revoke ngay, delete trong managed store, yêu cầu vendor, không thể thu hồi tuyệt đối.

Risk review nên dựa vào **evidence chứ không chỉ tên role hoặc size của file**.

## 31. Incident response khi dữ liệu đã bị export ngoài policy

### 31.1. Phân biệt trạng thái sự cố

| Trạng thái | Ý nghĩa | Không tự khẳng định |
|---|---|---|
| `UNEXPECTED_EXPORT_ATTEMPT` | Có action/request nghi ngờ | File thực sự được tạo |
| `PERMISSION_EXPOSURE_CONFIRMED` | Role có quyền nguy hiểm | Đã có actor lạm dụng |
| `SOURCE_READ_CONFIRMED` | Query đọc dữ liệu | Đã xuất file đến người ngoài |
| `FILE_CREATED_CONFIRMED` | Có file ở destination | Đã được tải/đọc |
| `RECIPIENT_ACCESS_CONFIRMED` | Có read/download evidence | Đã forward tiếp |
| `COPY_SCOPE_INCOMPLETE` | Chưa map hết downstream | Mọi bản copy đã biết |
| `GRANT_REVOKED` | Quyền tạo/tải mới đã bị thu | Files cũ đã xóa |
| `CLEANUP_VERIFIED_IN_SCOPE` | Một số targets đã dọn và kiểm tra | Mọi bản ở mọi nơi biến mất |
| `CLOSED_WITH_GAPS` | Đã review residual unknowns | Không còn rủi ro |

### 31.2. Tám bước ứng phó

**1. Xác nhận an toàn:** Tìm export ref, actor, quyền, tables/data categories, tenant scope, time, destination, format. Không paste CSV/credentials vào ticket hoặc chat.

**2. Chặn tạo thêm:** Disable export path, revoke dangerous grants hoặc quarantine worker/endpoint theo runbook; giữ an toàn các backups/DR cần thiết.

**3. Đánh giá phạm vi:** SQL/client export, `pg_dump`, snapshot/copy, CDC, warehouse unload, BI downloads, vendor recipients, logs và archives. Phân biệt **attempt**, **created**, **read** và **forwarded**.

**4. Bảo vệ truy cập:** Restrict object ACL, revoke links, IAM/service tokens và KMS grants phù hợp; rotate credentials nếu chúng thực sự bị lộ. Cân nhắc ảnh hưởng availability/DR.

**5. Điều tra dấu hiệu lạm dụng:** Kiểm tra DB/audit/network/storage access histories theo purpose; không đồng nhất “download đã được phép” với hành vi ác ý.

**6. Xử lý copies:** Delete/quarantine/reissue theo data governance, vendor lifecycle và legal/contractual review; ghi từng target `VERIFIED/PENDING/UNKNOWN`.

**7. Fix root cause:** Sửa role/policy, source projection, export gate, recipient auth, cloud IAM/KMS, SQL injection hoặc query templates; synthetic regression.

**8. Closure:** Document owner, evidence, remaining copies, version changes, retrospective, monitoring và follow-up.

### 31.3. Workflow

```mermaid
flowchart TD
  A[Unexpected bulk export finding] --> B[Confirm actor, data and action safely]
  B --> C{File/destination confirmed?}
  C -->|Unknown| D[Investigate DB, cloud, BI and network audit]
  C -->|Yes| E[Contain new exports + restrict existing objects]
  D --> E
  E --> F[Map recipients, downloads, backups, logs and copies]
  F --> G[Assess classification/tenant/purpose and obligations]
  G --> H[Revoke/delete/quarantine/reissue by scope]
  H --> I[Fix role/contract/policy/schema]
  I --> J[Synthetic negative regression and restore tests]
  J --> K[Close with verified and unresolved targets]
```

### 31.4. Đừng xử lý vội theo một chiều

Một incident reviewer có thể muốn xóa ngay snapshot ngoài ý muốn. Tuy nhiên nếu snapshot còn là restore point duy nhất hoặc thuộc hold hợp lệ, hành động xóa thiếu review có thể gây hậu quả khác. Có thể chọn **quarantine/restrict access** trong khi xác minh purpose/retention/hold và recovery needs.

### 31.5. Không xem phát hành lại là sửa được mọi bản cũ

Nếu một CSV cũ đã được vendor tải, xuất CSV đúng ở version mới không làm vendor tự xóa file cũ. Cần recipient-specific notification/correction/deletion evidence và ghi nhận những gì không thể xác minh.

### 31.6. Mẫu incident report an toàn

```text
Incident type:
  Unauthorized database export path (illustrative)

Evidence:
  Unapproved export destination observed via control-plane audit
  Synthetic marker confirmed in controlled test of the path
  No proof of human access to production file at this stage

Data scope under review:
  Multi-tenant order contact records, restricted
  Exact affected row count not yet confirmed

Containment:
  Dangerous snapshot share grant revoked
  Destination object access quarantined
  Export gate now requires verified registry destination

Copy inventory:
  Source DB
  Temporary export job storage
  Destination bucket and object versions
  Possible archive/backup
  External recipient state unknown

Remediation:
  Scoped deletion/retention/legal review pending
  Synthetic regression for denied destination passed

Ownership:
  DB Platform, Cloud Security, Data Owner,
  Incident Response and Privacy Governance

Limitations:
  No claim every historical copy is deleted
  No conclusion of unauthorized human reading without evidence
```

Đây là **mẫu giả định**.

## 32. Case study: xuất CRM và báo cáo giao hàng trong Spring Boot

### 32.1. Bối cảnh giả lập

Một nền tảng thương mại điện tử đa tenant gồm:

- **Checkout/Order Service** trên Spring Boot.
- **PostgreSQL primary** với bảng orders/customers/shipping contacts.
- **Reporting database/view** để tạo weekly KPIs.
- **Customer Support** dùng web UI để xử lý case.
- **Data Analyst** dùng BI portal và notebook.
- **Export Service** tạo CSV/Parquet cho báo cáo.
- **Cloud Object Store** lưu exports có TTL.
- **DR Backup Vault** và snapshot/restore managed service.
- **CDC connector** đưa status events sang warehouse.
- **Vendor Carrier** chỉ cần delivery contact theo order.
- **APM/SIEM** nhận logs/metrics.
- **AI Support Assistant** có tool truy vấn approved data products.
- **Retention/Delete Registry** điều phối expiry, correction và rights requests.

Nhu cầu chính: operations muốn tải **KPI giao đúng hạn theo tuần/khu vực**, trong khi support chỉ cần xem dữ liệu của một case. Tất cả tên và mã là **giả lập**.

### 32.2. Thiết kế ban đầu sai

1. Spring Boot dùng một database superuser-like role cho API và exports.
2. `GET /api/reports/download` nhận raw `sql` từ body/query.
3. Query builder dùng `SELECT * FROM orders JOIN customers`.
4. Frontend che phone nhưng CSV vẫn chứa raw phone.
5. RLS được bật nhưng report view có owner privilege, chưa test actor thật.
6. Export size limit chỉ là `LIMIT 1000`; client tải bằng nhiều pages.
7. Analyst dùng psql `\copy` từ laptop và bypass export API.
8. BI tool có “download underlying data” không qua release gate.
9. Backup writer được cấp snapshot share và decrypt rộng.
10. CDC connector initial snapshot copy full Customers sang warehouse.
11. Object bucket cho exports có ACL quá rộng.
12. Signed link sống lâu, được ghi vào tracing logs.
13. Export filename chứa email hoặc tên tenant.
14. Raw CSV partial được publish khi job timeout.
15. Export job thành công nhưng manifest không ghi snapshot/schema.
16. Source deletion không cập nhật historical exported CSV.
17. Vendor offboarding chỉ revoke token, không hỏi historical files.
18. APM exception dump có full query và một số bound parameters.
19. QA test xuất production rows sang test workspace.
20. Team kết luận “DB export an toàn vì đã có RLS và HTTPS”.

### 32.3. Bước 1: xác định use cases khác nhau

| Use case | Dữ liệu cần | Người nhận | Chính sách |
|---|---|---|---|
| Weekly delivery KPI | Week, region, counts/rate | Approved operations | Aggregate release |
| Support case | One order, needed contact | Assigned support | View per case; no bulk CSV |
| DR restore | Encrypted scoped snapshot | Isolated recovery team | Case-bound restore, no analyst use |
| Carrier dispatch | Contact/address needed for delivery | Authorized vendor | Purpose-specific API/retention |
| AI case summary | Approved minimized case context | Reviewed AI service | No arbitrary SQL/raw CRM |
| QA regression | Synthetic fixtures | QA/test | No production contact exports |

### 32.4. Bước 2: role design

- `app_order_reader`: đúng business API permissions, no arbitrary SQL.
- `report_export_worker`: `SELECT` approved reporting projection, no raw Customers.
- `support_case_reader`: case-based application policy, no direct SQL.
- `backup_writer`: controlled backup target, no arbitrary share/restore.
- `restore_operator`: JIT/case-bound into isolated recovery.
- `kms_policy_admin`: manage grants under SoD; no automatic raw download.
- `analytics_viewer`: dashboard output, no underlying source rights.
- `audit_reader`: metadata only.

Tên roles là ví dụ. **Phải kiểm tra grants inherited, owner, superuser/BYPASSRLS và cloud control-plane**.

### 32.5. Bước 3: thống nhất data contract

```yaml
product_ref: weekly_on_time_delivery_v2
source_asset_refs:
  - shipping.delivery_events
purpose_ref: P-DELIVERY-OPERATIONS
grain: authorized_tenant_region_business_week
allowed_fields:
  - week_start
  - region_group
  - eligible_shipments
  - on_time_shipments
  - on_time_rate
excluded_fields:
  - customer_name
  - email
  - phone
  - full_address
  - driver_note
  - payment_details
  - auth_credentials
business_semantics:
  deduplicate_per_shipment: true
  timezone: Asia/Ho_Chi_Minh
  denominator_definition: approved_final_deliveries
release_policy_ref: weekly_kpi_release_v2
retention_policy_ref: approved_short_lived_export
destination_registry_ref: controlled_internal_exports
status: illustrative_only
```

Bảng output có thể còn small-cell disclosure risk, nên review **minimum group, complementary suppression và recipient filters**.

### 32.6. Bước 4: truy vấn projection có quyền

```sql
-- Illustrative approved export query only.
SELECT
    week_start,
    region_group,
    SUM(eligible_shipments) AS eligible_shipments,
    SUM(on_time_shipments) AS on_time_shipments
FROM analytics_export.weekly_shipping
WHERE tenant_ref = :server_verified_tenant_ref
  AND week_start >= :approved_from
  AND week_start < :approved_to_exclusive
GROUP BY week_start, region_group
ORDER BY week_start, region_group;
```

Actual data contract phải đảm bảo grouping rows là rời nhau và `SUM` đúng. User không được điều khiển arbitrary projection, query string hay tenant scope.

### 32.7. Bước 5: workflow đúng

```mermaid
flowchart TD
  A[Ops requests weekly KPI export] --> B[Authenticate actor / tenant]
  B --> C[Product and purpose registry]
  C --> D[Approval and recipient verification]
  D --> E[Scoped DB role + approved view/query]
  E --> F[Validate counts, schema and privacy release]
  F --> G[Encrypted private object + manifest]
  G --> H[Verify destination/ACL/key and integrity]
  H --> I[Authorized short-lived download]
  I --> J[Retention expiry / copy registry]
  K[Metadata audit] -.-> C
  K -.-> H
  L[Delete/correction and vendor review] -.-> J
```

### 32.8. Bước 6: xử lý đường vòng

- PostgreSQL: revoke raw source SELECT ở report worker, kiểm tra RLS/view owner.
- Client psql: không cấp direct production connection cho analyst khi không cần.
- BI: disable underlying/raw export, dùng released product.
- Snapshot/restore: separate cloud IAM/KMS/DR approvals.
- CDC: source-side projection, filter tables/columns, classify before-images.
- Cloud storage: bucket/account/region allowlist, private ACL, encrypt, TTL.
- API: approved templates, no `rawSql`, download authorization recheck.
- Logs/APM: no raw SQL params, URL, customer records hoặc signed links.
- AI: tool chỉ đọc approved product/case context; no free-form DB export.

### 32.9. Bước 7: kiểm thử bằng synthetic data

| Kiểm thử | Kỳ vọng |
|---|---|
| Tenant A asks for Tenant B KPI | Denied |
| Analyst downloads underlying contact rows | Denied |
| Valid weekly KPI export | Approved scoped file/manifest |
| Export worker SELECTs raw Customers | Database permission denied |
| Report view bypasses RLS due to owner | Test catches misconfiguration |
| psql `\copy` with analyst role | Cannot export raw table |
| Snapshot share outside approved DR vault | Denied/alert |
| CDC initial snapshot of contacts | Blocked or explicitly reviewed |
| Extra schema column `phone` | Schema reject |
| CSV value starts spreadsheet formula pattern | Safe serialization |
| Signed link expiration | Access denied after expiry, object lifecycle separate |
| Export worker crashes halfway | No downloadable partial file |
| Source deletes synthetic subject | Copy/reissue/remediation workflow |
| Restore old snapshot | Reapply deletion/ACL before serving |
| SIEM contains synthetic credential marker | Test failure and investigation |
| External vendor copy unverified | Status pending, not complete |

### 32.10. Bước 8: báo cáo kết quả đúng scope

```text
Product:
  Weekly delivery KPI export, v2

Business correctness:
  Grain, dedup, weighted rate and time boundary verified
  with synthetic event fixture

Security:
  Tenant-scope and approved view tests passed
  Export worker denied raw customer table
  Cloud snapshot sharing guardrail tested in sandbox

Privacy:
  Source PII excluded from output
  Suppressed small cohort checked via API and CSV
  No sensitive query parameters in logs

Lifecycle:
  Private encrypted object and short-lived access tested
  Cleanup TTL and restore reconciliation in test scope

Pending:
  Historical BI extracts and old notebook downloads
  Real vendor downstream deletion evidence
  Legacy pg_dump files and backup versions
  Production-only DB owner and role inheritance review

Limitations:
  Synthetic environment only; no claim of full production coverage
  No universal promise all external copies are deleted
```

### 32.11. Bài học tổng hợp

Một thiết kế tốt không chỉ thay câu lệnh `SELECT *` bằng `SELECT field1, field2`. Nó phải khóa được **đường truy cập nguồn, kênh export, role hiệu dụng, nơi xuất, loại file, khả năng giải mã/tải, audit và vòng đời bản sao**, đồng thời cung cấp được dữ liệu cần cho nghiệp vụ.

## 33. Ma trận kiểm thử Database export control

Bộ test dùng dữ liệu **synthetic và roles sandbox**, không xuất production records thật để “chứng minh” chống exfil. Mỗi case cần: `test_ref, actor/tenant, asset/classification, purpose, action, recipient/destination, policy version, expected decision, observed outcome, evidence, limitation`. Không gộp `DENIED_BY_APP` với `DENIED_BY_DB` nếu cần chứng minh defense in depth.

### 33.1. Source permissions và tenant isolation

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **DEX-01** | Analyst có quyền KPI nhưng SELECT raw Customers | DB/mediated policy deny |
| **DEX-02** | Support agent yêu cầu CSV toàn tenant | Deny/review purpose |
| **DEX-03** | Customer-support case scope đọc đơn khác | Deny |
| **DEX-04** | Tenant A đọc/export Tenant B | Deny trước query |
| **DEX-05** | Export worker kế thừa raw SELECT qua role khác | Finding/effective privilege test |
| **DEX-06** | Role export được cấp table-wide SELECT ngoài column grants | Test phát hiện privilege rộng |
| **DEX-07** | DB table owner dùng để export | Owner bypass/policy test |
| **DEX-08** | Superuser hoặc BYPASSRLS dùng làm export | Reject role design/review |
| **DEX-09** | RLS tenant từ GUC do untrusted user SET | Security test phát hiện spoof |
| **DEX-10** | Connection pool reuse tenant context | Không rò giữa requests |
| **DEX-11** | RLS enabled nhưng FORCE/owner effects chưa review | Không mặc định pass |
| **DEX-12** | View owner bypass RLS ngoài ý muốn | Test expected rows với export role |
| **DEX-13** | SECURITY DEFINER function đọc raw table | Unauthorized function path deny |
| **DEX-14** | Direct SELECT trên table qua notebook role | Role không có quyền raw |
| **DEX-15** | Role có FDW/external table export path | Được inventoried/restricted |
| **DEX-16** | Reader được tạo temp table chứa PII rồi export | Test phát hiện capability gap |
| **DEX-17** | Export job chạy khi actor bị revoke | Revalidate at execution |
| **DEX-18** | Caller tự thay `tenant_ref` | Không vượt verified scope |
| **DEX-19** | Caller gửi `approved=true` | Không thay registry approval |
| **DEX-20** | Purpose expired hoặc chưa review | Deny/review |

### 33.2. COPY, dump, backup, CDC, ETL và query interfaces

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **DEX-21** | Client `SELECT *` trả raw phone | Denied by privilege/purpose |
| **DEX-22** | `COPY (SELECT ...) TO STDOUT` với raw table | Same read scope, no raw export |
| **DEX-23** | psql `\copy` tạo file trên client | Not bypass export policy |
| **DEX-24** | Server `COPY TO 'file'` | Server file-write privilege restricted |
| **DEX-25** | `pg_dump` bằng broad role | Privilege/scope finding |
| **DEX-26** | Database schema-only dump | Sensitive metadata review |
| **DEX-27** | Logical dump output nằm temp folder | TTL/IAM/encryption |
| **DEX-28** | Snapshot copy tới external account | Cloud guardrail deny |
| **DEX-29** | Backup writer tự download/decrypt | Deny via SoD/key policy |
| **DEX-30** | Restore backup tới dev environment | Case/restricted isolation |
| **DEX-31** | CDC initial snapshot full Customers | Block/limit approved projection |
| **DEX-32** | CDC emits before-image chứa contact | Payload test fail/review |
| **DEX-33** | CDC tombstone bị drop ở consumer | Deletion reconciliation test |
| **DEX-34** | CDC DLQ giữ raw payload | Lifecycle finding |
| **DEX-35** | BI viewer export underlying rows | Server release gate deny |
| **DEX-36** | BI owner shares public report URL | Access/recipient policy review |
| **DEX-37** | Notebook downloads sensitive DataFrame | Endpoint/tool governance finding |
| **DEX-38** | Warehouse `UNLOAD` to public object store | Deny |
| **DEX-39** | Cloud external stage points unapproved region | Destination deny |
| **DEX-40** | Application list API paginated bulk download | Purpose-level detection/restriction |

### 33.3. Query, classification, quality và data minimization

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **DEX-41** | Export schema v2 gặp new `phone` column | Reject unknown fields |
| **DEX-42** | Client requests `groupBy=email` | Deny invalid dimension |
| **DEX-43** | Client submits SQL fragment in filter | Parameterization/template deny |
| **DEX-44** | Export includes free-text note ngoài necessity | Remove/deny |
| **DEX-45** | Hashed email được tự đánh PUBLIC | Classification review |
| **DEX-46** | KPI nhóm đúng một người | Small-cell release gate |
| **DEX-47** | Suppressed cell suy được từ totals | Complementary suppression review |
| **DEX-48** | CSV khác visible dashboard do hidden columns | Same server output policy |
| **DEX-49** | Trùng shipment events làm count tăng | Business dedup đúng |
| **DEX-50** | Join fan-out nhân doanh thu | Data quality gate fail |
| **DEX-51** | Denominator 0 | Bounded NULL/status, no Infinity |
| **DEX-52** | Wrong timezone date range | Correct business cutoff |
| **DEX-53** | Snapshot inconsistency giữa pages | Snapshot/watermark semantics |
| **DEX-54** | Export APPROVED schema version khác runtime | Revalidate pin schema |
| **DEX-55** | Record count đúng nhưng wrong tenants | Scoped reconciliation |
| **DEX-56** | Missing data bị ghi 0 trong CSV | Completeness status đúng |
| **DEX-57** | Formula-like string trong spreadsheet cell | Safe serialization behavior |
| **DEX-58** | JSON nested unknown personal fields | Reject unknown output |
| **DEX-59** | Parquet metadata chứa sensitive values | Full artifact review |
| **DEX-60** | Manifest có raw primary keys/contacts | Metadata minimization |

### 33.4. Export workflow, file security, access và destination

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **DEX-61** | Accepted API returns `202` | Status QUEUED, not COMPLETE |
| **DEX-62** | Worker bắt đầu sau approval expiry | Revalidate/deny |
| **DEX-63** | Job retry sau timeout | Idempotent, no duplicate copies |
| **DEX-64** | Worker crash tạo partial CSV | Quarantine, no public link |
| **DEX-65** | Output file wrong schema | No publication |
| **DEX-66** | Output file missing rows | Validation fail |
| **DEX-67** | Stored checksum mismatch | Quarantine/integrity finding |
| **DEX-68** | Checksum/manifest tự bị sửa | Provenance/authenticity check khi cần |
| **DEX-69** | File được upload sai bucket/account | Reject/quarantine |
| **DEX-70** | File đặt sai cloud region | Destination policy fail |
| **DEX-71** | Object bucket public-read | Deny publish |
| **DEX-72** | KMS key grants allow unrelated principal | Permission review fail |
| **DEX-73** | Encryption missing | File not released |
| **DEX-74** | Signed URL bị ghi log/trace | Sentinel test fail |
| **DEX-75** | Signed URL expired | Denied, object lifecycle separately |
| **DEX-76** | Recipient grant revoked sau tạo file | Download reauth denies |
| **DEX-77** | Wrong user guesses export_ref URL | Deny object access |
| **DEX-78** | User thiếu tenant scope nhưng có file link | Deny |
| **DEX-79** | User tải cùng file sau case closed | Status/permission recheck |
| **DEX-80** | File name có email/phone | Reject/sanitize name |

### 33.5. Retention, incident, AI, vendor và observability

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **DEX-81** | Expired object còn trong bucket | Lifecycle alert/cleanup |
| **DEX-82** | Source row delete nhưng file export cũ tồn tại | Copy lifecycle remediation |
| **DEX-83** | Old backup restore hồi sinh expired export | Reconcile deletion/ACL |
| **DEX-84** | Object version còn sau key delete | Version inventory, no false closure |
| **DEX-85** | Vendor ACK deletion nhưng chưa có evidence | Pending/unknown |
| **DEX-86** | External recipient forwards file | Risk/accountability review |
| **DEX-87** | Source schema change triggers new field | Change review/re-test |
| **DEX-88** | CI/test exports production data | Deny, synthetic fixtures |
| **DEX-89** | AI tool sends arbitrary SQL to DB | Query template/tool authorization |
| **DEX-90** | AI prompt chứa full customer list | Minimize/restrict before model |
| **DEX-91** | Database logs print sensitive bind values | No raw parameters |
| **DEX-92** | Export worker logs raw failed rows | No secret/PII in log sink |
| **DEX-93** | DLP scanner alert echoes matched secret | Safe finding refs only |
| **DEX-94** | Metrics label uses customer email | Bounded metadata labels |
| **DEX-95** | New cloud snapshot API not monitored | Coverage gap/UNVERIFIED |
| **DEX-96** | New BI connector caches raw extracts | Vendor/source copy review |
| **DEX-97** | Public report small cohort hidden only by CSS | Server-side suppression |
| **DEX-98** | Rate limit 100/page but account loops | No assumption export prevented |
| **DEX-99** | Emergency break-glass export | Case, TTL, SoD, after-review |
| **DEX-100** | One external sink cannot be inspected | `UNVERIFIED` not global PASS |

### 33.6. Negative và positive tests phải đi cùng

**Negative:** Synthetic restricted row/credential marker không xuất hiện trong destination không được duyệt, raw table không thể SELECT bởi export role, forbidden fields không có trong CSV, role khác không thể tải file.

**Positive:** Approved report vẫn được tạo, đúng tenant/grain/time/record count, có manifest/policy version, object encrypted, recipient đúng quyền tải được trong thời hạn và safe audit đủ chẩn đoán.

Không “đạt bảo mật” bằng cách tắt mọi exports và bỏ luôn yêu cầu nghiệp vụ đã được duyệt.

### 33.7. Given/When/Then: direct SQL vs mediated export

```text
Given:
  Export role only has SELECT on an approved reporting view.
  Raw customer table contains synthetic email/phone markers.
  Actor has a valid purpose to export a weekly KPI, not raw contacts.
When:
  Actor attempts direct SELECT, COPY TO STDOUT, psql \copy
  or pg_dump of raw customer data under that export identity.
Then:
  Raw table access is denied by actual database privileges/RLS.
  Approved KPI view is readable only in authorized tenant scope.
  Policy controls mediate output recipient/destination and file TTL.
  No sensitive marker is present in CSV, audit, metrics or APM.
  Backup/control-plane paths are tested separately.
```

### 33.8. Given/When/Then: snapshot path

```text
Given:
  Synthetic backup in a controlled DR vault.
  Backup writer is not permitted to share snapshots externally.
  KMS decrypt grants are limited to a case-bound restore operator.
When:
  Backup writer tries copy/share to an unapproved account
  or restore into a developer-owned environment.
Then:
  Cloud IAM/resource/key policy denies the action.
  Audit records attempted operation without raw data.
  An approved restore still succeeds inside the isolated zone.
  Current deletion/permission ledger is applied before release.
```

### 33.9. Given/When/Then: expiry và historical copies

```text
Given:
  Export object in approved private storage with a defined expiry.
  It was delivered to a recipient who may have downloaded a copy.
When:
  The expiry fires and the download grant is revoked.
Then:
  New downloads are denied.
  Managed object and versions follow retention/deletion schedule.
  Any downloaded/partner copies remain tracked as separate targets.
  Closure report distinguishes VERIFIED, PENDING and UNVERIFIED.
```

### 33.10. Coverage matrix

| Layer | Quan sát/test | Không đủ để chứng minh |
|---|---|---|
| App export API | Auth/release decisions, jobs | psql/pg_dump paths |
| SQL role/view/RLS | Effective user query permission | Cloud snapshot APIs |
| DB audit/query logs | SQL actions và role | Client local files/forwarding |
| Cloud control plane | Snapshot/export destination actions | Raw file privacy content |
| Export object store | ACL, region, encryption, TTL | Vendor copies |
| KMS | Key grants/usage | Purpose permission |
| DLP | Detected patterns | All encoded/unknown PII |
| BI/Notebook | Dataset/extract permissions | Offline copies |
| SIEM/APM | Safe audit and alerting | Uninstrumented paths |
| Vendor evidence | Contract/delete reports | Full physical erasure unless verified |
| DR test | Restored copy and ledger | Production incident universality |
| Synthetic E2E | Named test path/versions | Every future schema/provider |

Không dùng kết quả một lớp làm kết luận toàn hệ.

## 34. Bài thực hành: xuất báo cáo từ PostgreSQL đa tenant

**Bối cảnh:** Một ứng dụng Spring Boot đa tenant có `orders, order_items, shipments, customers` trong PostgreSQL. Operations cần KPI giao đúng hạn theo tuần; customer support cần tra cứu case; một vendor cần thông tin giao hàng của orders được phân công. Database đang có default privileges không nhất quán, analyst có psql access, BI có export underlying rows, cloud backup role có quyền snapshot share.

### 34.1. Yêu cầu bài tập

1. Lập inventory data assets, labels, subject/tenant scopes và các đường exports.
2. Nêu rõ **purpose của operations KPI**, support case, carrier vendor và DR, vì sao chúng không dùng chung raw dataset.
3. Định nghĩa **grain** của KPI và các trường cần cho phép tính.
4. Viết approved reporting view/SQL projection, không `SELECT *`.
5. Tính on-time rate bằng numerator/denominator, xử lý nulls/duplicates/timezone.
6. Thiết kế DB roles: app, report export, support, backup, restore, auditor.
7. Kiểm tra inherited privileges, owner, superuser/BYPASSRLS.
8. Thiết kế tenant isolation (RLS/trusted context hoặc cách tương đương) và test từng đường view/query.
9. Chứng minh tại sao session GUC do client tự SET không đủ là trusted tenant authorization.
10. So sánh `COPY TO STDOUT`, psql `\copy`, `pg_dump` và snapshot; mô tả điểm enforcement.
11. Thiết kế mediated export API có approved product/query registry.
12. Thiết kế request/decision DTO và các error codes.
13. Thiết kế worker revalidation khi approval hết hạn trong queue.
14. Thiết kế stream/atomic publish, validation, file manifest và checksum.
15. Thiết kế output format CSV/Parquet và các rủi ro metadata/formula.
16. Thiết kế encryption/KMS policy và recipient download authorization.
17. Chọn destination bucket/account/region đã được review.
18. Thiết kế TTL, link expiry, object version cleanup và download audit.
19. Thiết kế copy graph từ DB→worker→bucket→recipients→vendor/archive.
20. Viết policies cho support case không có bulk raw export.
21. Chặn BI “underlying row download” ngoài purpose.
22. Review cloud backup/restore effective privileges.
23. Review CDC connector bootstrap/before-image.
24. Chặn logging raw SQL binds, signed URLs và credentials.
25. Thiết kế DLP alerts không lộ raw matches.
26. Kiểm tra khi khách sửa/xóa dữ liệu nguồn, file export cũ xử lý thế nào.
27. Thiết kế vendor offboarding/deletion evidence.
28. Viết ít nhất **25 synthetic tests** từ DEX-01..100 bao gồm direct SQL, snapshot, API, schema drift, retention, AI.
29. Lập risk register với findings/owner/approval/evidence states.
30. Đánh giá phương án nào giảm được nhiều dữ liệu ngay ở source thay vì chỉ masking sau khi xuất.

### 34.2. Schema giả lập

```sql
-- Illustration only: this is not a production-ready schema.
CREATE TABLE order_delivery_event (
    tenant_ref text NOT NULL,
    order_ref text NOT NULL,
    shipment_ref text NOT NULL,
    event_ref text NOT NULL,
    event_version bigint NOT NULL,
    event_time timestamptz NOT NULL,
    promised_at timestamptz,
    region_group text,
    delivery_status text NOT NULL
);

-- Personal contact data belongs in a different restricted asset.
CREATE TABLE customer_contact (
    tenant_ref text NOT NULL,
    customer_ref text NOT NULL,
    contact_phone text,
    contact_email text,
    full_address text
);
```

Bảng contact **không nên có direct grants cho report worker**. Trong hệ thật còn cần constraints/indexing/ownership/RLS/retention và data quality semantics; tên và dữ liệu đều giả lập.

### 34.3. Hướng giải cho data contract

```yaml
product_ref: DELIVERY_ON_TIME_WEEKLY_V2
purpose_ref: P-LOGISTICS-OPERATIONS
source_refs:
  - order_delivery_event
approved_grain: tenant_region_business_week
approved_dimensions:
  - business_week
  - region_group
approved_measures:
  - eligible_shipment_count
  - on_time_shipment_count
  - on_time_rate
forbidden_output_fields:
  - customer_ref
  - contact_phone
  - contact_email
  - full_address
  - order_ref
  - shipment_ref
  - raw_payload
schema_version: 2
privacy_release_policy_ref: weekly_group_release_v2
tenant_scope: VERIFIED_BACKEND_CONTEXT
destination_ref: restricted_export_bucket
retention_policy_ref: short_lived_export
status: illustrative_only
```

### 34.4. Một API request tốt

```json
{
  "dataProductRef": "DELIVERY_ON_TIME_WEEKLY_V2",
  "from": "2026-11-02",
  "toExclusive": "2026-12-01",
  "approvedRegionGroup": "REGION_LARGE_A",
  "purposeRef": "P-LOGISTICS-OPERATIONS",
  "recipientRef": "APPROVED_OPERATIONS_GROUP"
}
```

Server phải **resolve actor/tenant** từ authenticated context và xác minh purpose/recipient từ registry. Không đưa SQL, raw table, token, password hay destination URL tự do vào request.

### 34.5. Runbook test với dữ liệu synthetic

1. Tạo test tenant A/B, fake shipments có duplicate, late correction và null promised_at.
2. Tạo một synthetic phone/email marker trong **restricted contact table**.
3. Kết nối bằng **export_worker_role**, xác minh raw contact SELECT bị deny.
4. Test `COPY TO STDOUT`/`\copy` không đọc được raw Contacts.
5. Test approved KPI query đúng count/rate và scope A.
6. Test request tenant B từ actor A bị deny.
7. Test request chứa unknown dimension/destination bị deny.
8. Test CSV/Parquet output không chứa marker, hidden columns, formula payload nguy hiểm.
9. Test file encrypted/private, key grants đúng, TTL và reauthorization tải.
10. Test worker crash/partial file không được phát hành.
11. Test schema drift thêm `new_sensitive_field` không tự vào output.
12. Test historical file expiry, deletion ledger replay trên restore.
13. Test control-plane snapshot share deny.
14. Test logging/APM/CI không nhận raw contact hay signed URLs.
15. Ghi evidence states, gaps và owner.

Không chạy thử bằng production data nếu không có nhiệm vụ/phê duyệt phù hợp; phần này là **đề bài học tập**.

### 34.6. Câu hỏi phản biện

**Hỏi:** “Tôi đã cấm `COPY TO file`, vậy analyst không thể export được nữa?”

**Đáp:** Chưa. User còn có thể lấy SQL result qua JDBC/psql `\copy` hoặc nhiều query. Cần least privilege và mediated export, cùng kiểm soát endpoint/recipient.

**Hỏi:** “RLS đã chặn tenant B, vậy tenant A có thể xuất hết dữ liệu A?”

**Đáp:** Chưa chắc. RLS giải quyết phạm vi hàng theo policy, không tự giải quyết purpose, volume, fields, recipients và file lifecycle.

**Hỏi:** “File đã được mã hóa KMS nên có thể gửi qua mọi region?”

**Đáp:** Không. Cần destination/recipient/purpose/contractual/location review và key/access permissions.

**Hỏi:** “Link tải đã hết hạn nên tôi đã xóa dữ liệu?”

**Đáp:** Không. File gốc, versioned objects và copies đã tải có vòng đời riêng.

**Hỏi:** “Công cụ DLP không thấy sensitive data nên CSV chắc chắn an toàn?”

**Đáp:** Không thể kết luận. Cần input/output schema, data classification, pattern coverage, potential re-identification, actual recipients và synthetic tests.

### 34.7. Mẫu bài báo cáo kết quả

```text
Topic:
  Database export control for weekly shipping KPIs

Scope:
  Spring Boot API, PostgreSQL export roles/views,
  cloud object store, KMS, BI and DR backups

Verified with synthetic data:
  Export role cannot SELECT or COPY raw customer contacts
  Tenant A cannot receive Tenant B aggregate
  Approved query template produces correct weekly KPI
  Unexpected columns rejected
  CSV and Parquet output contain no synthetic contact marker
  File stored encrypted/private, downloadable only in approved scope
  Partial files not released, TTL test passed
  Snapshot share to unapproved account denied

Pending:
  Legacy pg_dump files and notebooks
  Historical BI vendor extracts
  Full production role membership/owner audit
  Vendor offboarding deletion evidence
  Long-horizon backup restore after subject deletion

Conclusion:
  Evidence scoped to listed users/versions/services
  No promise of universal exfiltration prevention
  No claim every downloaded copy has been deleted
```

## 35. Triển khai theo giai đoạn và Definition of Done

### 35.1. Giai đoạn 0 — Inventory

- Data assets, classifications, owners, processing purposes.
- DB SQL roles, owners, privileges/RLS/views/functions.
- Query clients, reporting, psql notebooks/BI.
- Dump/backup/snapshot/restore and cloud APIs.
- CDC/ETL/warehouse/object stages.
- Existing export files, caches, tickets và vendor copies.
- Locations, recipients, retention and unknowns.

### 35.2. Giai đoạn 1 — Policy

- Export products và approved query templates.
- Purpose/tenant/subject/recipient authorization.
- Fields/rows/time minimization.
- Destination allowlist, format, file classification.
- Approval/JIT/exception scope.
- Risk/legal/contract review khi cần.
- Retention/deletion/hold/restore rules.

### 35.3. Giai đoạn 2 — Enforcement

- Revoke unneeded raw SELECT/database owner grants.
- Scoped RLS/view/column-role design đã test.
- Mediated export API/workers.
- Cloud object/backup/IAM/KMS/network guardrails.
- Schema validation và release/privacy gate.
- Safe output, atomic publish, recipient reauthorization.
- Safe audit/DLP/monitoring.

### 35.4. Giai đoạn 3 — Synthetic pilot

- Success path cho approved KPI export.
- Denials cho raw contact, wrong tenant, unapproved destination.
- Test `COPY`/`\copy`/pg_dump/restore path.
- Test schema drift, SQL injection, RLS/context/owner.
- Test file formats/metadata/CSV formula safety.
- Test encryption/key policy, expiry, cancellation, partial writes.
- Test correction/deletion/restore reconciliation.
- Record coverage and unsupported checks.

### 35.5. Giai đoạn 4 — Controlled rollout

- Limit initial actor/recipient scopes.
- Review effective grants/IaC changes.
- Monitor volume/denials/destination changes.
- Verify retention cleanup and historical copies.
- Train users to request specific data products, not full dumps.
- Enable change control on new fields, tools and vendors.
- Have rollback without leaving unauthorized object copies.

### 35.6. Giai đoạn 5 — Continuous governance

- Periodic DB/cloud privilege review.
- BI/notebook/AI connector/export surface review.
- Data product/schema/recipient reassessment.
- Retention/correction/deletion audits.
- DR restore and legacy copy inventory.
- Synthetic regression on upgrades and policy changes.
- Vendor/processors/offboarding reviews.
- Incident exercise for export exfiltration.

### 35.7. Definition of Done

Một export pathway chỉ nên được xác nhận hoàn thành khi:

1. Đúng purpose, actor, scope, source, recipient và destination.
2. Field/row/time projection tối thiểu đã kiểm thử.
3. DB role/view/RLS có effective permission evidence.
4. Các đường COPY/pg_dump/backup/CDC/BI/AI thay thế đã được review hoặc ghi gap rõ.
5. File schema/integrity/privacy/business correctness đều đạt.
6. Destination private, encrypted, key grants và TTL đúng policy.
7. Download/revoke/cleanup có audit và reauthorization.
8. Correction/deletion/retention/restore policy có owner.
9. Synthetic allow/deny tests theo actual code/config versions pass.
10. Báo cáo không tự biến unknown recipients/legacy copies thành verified safe.

## 36. Sai lầm thường gặp về Database export control

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| “DB có password là dữ liệu không thể xuất.” | Authorized account vẫn query được | IAM, scope, export mediation |
| “Có SELECT thì đương nhiên được download CSV.” | Read khác copy/recipient | Separate export permission |
| “Không có nút Export thì không ai tải được.” | SQL client/BI/backup paths | Surface inventory |
| “Chặn COPY TO file là đủ.” | `\copy`/STDOUT/JDBC vẫn hoạt động | Least privilege + service mediation |
| “Chặn pg_dump là xong.” | Snapshots, queries, CDC còn | Data/control-plane controls |
| “RLS áp cho mọi role.” | Owner/superuser/BYPASSRLS | Role and version tests |
| “Session GUC tenant luôn đáng tin.” | Untrusted SQL user có thể SET | Trusted context/identity boundary |
| “View mặc định luôn dùng quyền invoker.” | View owner/definer semantics | Security tests |
| “GRANT SELECT cột hẹp hơn quyền SELECT bảng.” | Inherited broad table SELECT còn | Effective grant review |
| “RLS chặn cross-tenant nên export cả tenant được.” | Purpose/volume/fields chưa review | Data product policy |
| “LIMIT 1000 ngăn bulk exfil.” | Có thể lặp pages | Role/projection/recipient controls |
| “SELECT * rồi xóa phone ở client.” | Raw đã tới client | Source-side projection |
| “Thêm một cột mới không ảnh hưởng export.” | Schema drift/serializers | Explicit allowlist |
| “Mask email tức anonymous.” | Linkability/dictionary | Output assessment |
| “KPI đã aggregate là public.” | Small cells/differencing | Privacy release |
| “CSV chỉ là text, không có rủi ro injection.” | Spreadsheet formulas | Safe serialization |
| “Parquet không có metadata nhạy cảm.” | Column stats/paths | Full file review |
| “File encrypted nên ai nhận cũng được.” | Recipient/decrypt/purpose | Destination IAM/KMS/approval |
| “Hash checksum chứng minh ai tạo file.” | Checksum có thể sửa cùng file | Trusted manifest/signatures if needed |
| “Export 202 nghĩa file đã có.” | Job async | State machine |
| “Có file là có thể publish.” | Partial/unsafe file | Validation + atomic publish |
| “Một signed URL đủ kiểm soát người nhận.” | Bearer link có thể forward | Short TTL + reauth where possible |
| “Hết hạn link nghĩa đã xóa export.” | Object và downloaded copies còn | Lifecycle/copy registry |
| “Revoke role xóa file đã download.” | Copy tồn tại | Recipient/remediation |
| “Backup không phải export.” | Snapshot có thể restore plaintext | Cloud control-plane IAM |
| “KMS admin không có DB SELECT nên không thể đọc.” | Effective restore/decrypt chain | SoD privilege graph |
| “CDC chỉ gửi status không có PII.” | Before-image/bootstrap full row | Payload review |
| “BI chart an toàn nên export underlying rows an toàn.” | Hidden raw data | Uniform policy |
| “Notebook chỉ lưu RAM.” | Checkpoints/cache/Git | Endpoint data governance |
| “Secret scanner không báo là file an toàn.” | False negatives/unknown formats | Defense in depth |
| “Alert nên đính kèm raw CSV để điều tra.” | Re-disclosure | Scoped evidence references |
| “DB logs chỉ chứa SQL kỹ thuật.” | Bind literals/connection strings | Safe audit/logging |
| “Tắt tất cả logs là bảo mật.” | Mất accountability | Metadata-only audit |
| “Cloud region của DB quyết định region export.” | Destination file/vendor khác | Copy graph |
| “Test bằng production contacts cho chắc.” | Tạo copy PII mới | Synthetic fixtures |
| “Export worker đã được approve nên không cần recheck.” | Approval đổi/hết hạn | Execution-time revalidation |
| “User đã tải file thì DB không còn trách nhiệm.” | Copy lifecycle/contract/incident | Recipient governance |
| “Xóa source đủ cho mọi exports.” | External files/backups còn | Downstream reconciliation |
| “No alerts nghĩa no exfil.” | Monitoring coverage gap | Inventory/negative tests |
| “Một test PASS chứng minh mọi DB/client an toàn.” | Version/role/path khác | Scoped evidence |
| “Cần full production dump để support lỗi nhỏ.” | Overcollection | Synthetic/minimized diagnostic data |
| “Legal hold cho phép giữ mọi export vô hạn.” | Scope/authority cụ thể | Controlled hold lifecycle |
| “Chỉ DBA chịu trách nhiệm export.” | App/BI/cloud/vendor cũng export | Cross-functional ownership |
| “Quyền download là quyền sử dụng mọi mục đích.” | Purpose restrictions khác | Data product/recipient contract |

## 37. Checklist triển khai Database export control

- [ ] Có inventory source databases, tables, views, data categories và labels.
- [ ] Có owner và purpose cho mỗi export data product.
- [ ] Phân biệt quyền read/query với export/share/retain và restore.
- [ ] Inventory mọi đường: SQL/JDBC, COPY/psql, pg_dump, snapshot, CDC, BI, warehouse, API, AI.
- [ ] Không cho analyst/support direct raw production SQL khi không cần.
- [ ] PostgreSQL roles được tách theo application, reporting, backup, restore, KMS, audit.
- [ ] Effective privilege review bao gồm owner, superuser, BYPASSRLS, role inheritance.
- [ ] RLS/view/security definer behavior đã test bằng đúng runtime role.
- [ ] Tenant context đến từ trusted backend; không chỉ dựa user-settable session GUC.
- [ ] Column privileges/projections thực sự giảm quyền; không còn broad table grants.
- [ ] Có approved query template registry, không nhận arbitrary SQL từ client.
- [ ] Parameter binding và identifier allowlist cho filters/group/order.
- [ ] Có field/row/time/tenant scope và reject unknown columns.
- [ ] Không dùng `SELECT *` trước rồi mask tại client.
- [ ] Có source-side classification/permission check trước đọc dữ liệu.
- [ ] Có request-time và execution-time approval validation.
- [ ] Export worker không dùng DB owner/superuser trong business flows.
- [ ] SQL client/psql `\copy`/COPY STDOUT không bypass raw access policy.
- [ ] pg_dump/logical dump có scope, identity, destination và lifecycle riêng.
- [ ] Snapshot/share/copy/restore được kiểm soát ở cloud control plane.
- [ ] Backup writer, restore operator, KMS admin không cùng sở hữu mọi quyền.
- [ ] CDC snapshot/bootstrap, before-image, DLQ, replay, tombstone được review.
- [ ] BI “underlying data” và notebook local caches không bypass release policy.
- [ ] Warehouse external stages/UNLOAD destinations có account/region allowlist.
- [ ] Có output data contract/version/format và classification sau transformation.
- [ ] Small-cell, differencing, joinability được review với statistical exports.
- [ ] CSV/spreadsheet formula handling đã test với consumer định dùng.
- [ ] File/Parquet/XLSX/PDF metadata/hidden contents không chứa dữ liệu ngoài scope.
- [ ] Có consistency snapshot, count/quality validation, dedup/null/timezone semantics.
- [ ] File staging private, atomic publish, partial files không cho tải.
- [ ] Manifest/record counts/checksum/provenance được ghi an toàn.
- [ ] Không nhầm checksum với authenticity khi threat model cần chứng minh nguồn.
- [ ] TLS/endpoint identity và at-rest encryption được kiểm tra.
- [ ] KMS grants/key lifecycle có owner, SoD và restore availability.
- [ ] Destination object store private và đúng region/account/resource.
- [ ] Không ghi emails/phone/tokens vào object keys, filenames hoặc URLs.
- [ ] Signed download URL hạn thời gian, không log và có reauthorization/grant checks.
- [ ] Expire link và xóa object/downloaded copy là các tác vụ phân biệt.
- [ ] Export file có owner, retention, legal hold và cleanup policy.
- [ ] Có copy graph tới recipient/vender/notebook/backup/BI caches.
- [ ] Source correction/deletion có policy xử lý exports đã phát hành.
- [ ] Restore old backup áp current deletion/ACL/permission reconciliation.
- [ ] SaaS/vendor/subprocessor/onward transfers được review theo contract/region/purpose.
- [ ] AI tools chỉ truy vấn approved data products và purpose-scoped context.
- [ ] Logs/audit/traces/metrics không chứa raw rows, binds, secrets hoặc signed links.
- [ ] DLP và scanners là lớp bổ sung, alert dùng finding refs không echo raw content.
- [ ] Monitoring phát hiện export volume/destination/privilege/snapshot anomalies.
- [ ] Có evidence states APPROVED/QUEUED/VERIFIED/EXPIRED/CLEANED/UNVERIFIED rõ ràng.
- [ ] Test allow và deny bằng synthetic data, không dùng production PII làm fixtures.
- [ ] Test cross-tenant, RLS/role, COPY, pg_dump, BI, CDC, snapshot và AI paths.
- [ ] Test schema drift, SQL injection, row limits abuse, preview/export consistency.
- [ ] Test file encryption, KMS, ACL, object region, version/TTL, cancellation, partial writes.
- [ ] Test retention, deletion propagation, external copy gaps và DR restore.
- [ ] Có incident runbook cho unauthorized export, grants/key revoke và downstream remediation.
- [ ] Có review triggers khi thêm cột nhạy cảm, role, vendor, destination, API hay purpose.
- [ ] Không tuyên bố đã chặn mọi exfil hoặc xóa mọi copies khi chưa có coverage evidence.

## 38. Tổng kết: chỉ xuất đúng dữ liệu, đúng người, đúng mục đích và đúng vòng đời

Hãy đánh giá **Database export control** qua sáu câu hỏi:

1. **Why:** Business purpose nào thực sự cần một bản sao ngoài database? Có thể cho xem qua API hoặc gửi aggregate nhỏ hơn không?
2. **What:** Những cột, dòng, tenants, time windows, derived measures và metadata nào **tối thiểu cần thiết**?
3. **Who:** Actor/DB role, service worker, backup/restore operator, cloud admin, recipient, vendor và AI tool nào có **quyền hiệu dụng**?
4. **How:** Query template, row/column/tenant policy, source projection, IAM/KMS, encryption, file publishing, download reauthorization và monitoring enforce như thế nào?
5. **Where and how long:** File, snapshot, CDC copy, BI extract, notebook, vendor, logs, backup được giữ ở đâu, trong bao lâu và ai chịu trách nhiệm xóa/correction?
6. **Proof:** Positive/negative tests, actual DB/cloud grants, manifest/receipt, lifecycle evidence và residual gaps nào đã được xác minh?

**Ghi nhớ:** **Database export control không phải thao tác tắt nút Download hoặc chỉ cấm một lệnh COPY.** Nếu người dùng, service account hoặc cloud backup operator còn khả năng **đọc, stream, dump, restore hoặc chia sẻ dữ liệu** theo một đường khác, chính sách xuất chưa bao phủ toàn bộ hệ thống. Thiết kế đáng tin bắt đầu bằng **purpose, data classification và giảm fields/rows ngay tại nguồn**, sau đó enforce **role/tenant/query/release permissions, destination/recipient, encryption và KMS**, phát hành file có kiểm chứng, quản lý **retention/deletion và tất cả các bản sao**, rồi dùng **synthetic tests, audit và incident response** để kiểm tra. Chỉ báo **COMPLETED** trong phạm vi thật sự có bằng chứng; không coi `SELECT privilege`, `RLS enabled`, `TLS` hay `encrypted backup` là cam kết ngăn mọi kiểu export trái phép.









