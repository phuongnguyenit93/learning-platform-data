# Lưu trữ dài hạn và quy trình hủy dữ liệu theo chính sách

## 1. Vì sao “đã xóa khỏi ứng dụng” không có nghĩa dữ liệu đã hết tồn tại?

Một nền tảng thương mại điện tử trên **Alibaba Cloud** có ứng dụng Spring Boot trên ECS/ACK, đơn hàng ở **ApsaraDB RDS**, file chứng từ ở **Object Storage Service (OSS)**, nhật ký xử lý tại **Simple Log Service (SLS)**, dữ liệu phân tích ở **MaxCompute/Hologres**, lịch sử sự kiện ở **Tablestore**, các pipeline chạy bằng **DataWorks** và bản sao lưu trong **Cloud Backup**. Một khách hàng yêu cầu xóa dữ liệu đã hết mục đích sử dụng. API ứng dụng xóa record khỏi RDS rồi trả `200 OK`; tuy nhiên:

- Object ảnh/chứng từ còn trong **OSS**, có thể tồn tại ở **previous versions** dù key hiện tại trả `404`.
- File lưu trữ dài hạn đã được chuyển thành **Archive/Cold Archive**, và một số phiên bản đang được bảo vệ bằng **WORM retention**.
- Hàng đã xóa trong RDS vẫn có thể xuất hiện trong **backup/PITR**, read replicas, CDC exports, audit logs hoặc data warehouse.
- Bảng tổng hợp MaxCompute chứa dữ liệu đã được **denormalize**, Tablestore giữ events, Hologres phục vụ dashboard và Tair có cache.
- **OSS cross-region replication (CRR)**, file sao lưu ngoại vi và dữ liệu trong vùng DR có chính sách xóa riêng.
- Lệnh xóa một đối tượng hoặc bảng có thể chạy **bất đồng bộ**; bằng chứng cần phân biệt API accepted, dữ liệu không thể đọc, các phiên bản đã biến mất và bản sao lưu hết hạn.

Ngược lại, một doanh nghiệp có **nghĩa vụ lưu giữ chứng từ** có thể vi phạm quy định nếu tự động xóa dữ liệu ngay sau khi user yêu cầu, trong lúc vẫn còn **legal hold, yêu cầu bảo toàn chứng cứ hoặc lịch lưu trữ bắt buộc**.

Vì vậy **quản trị vòng đời dữ liệu** phải đồng thời giải quyết: *được giữ bao lâu, giữ ở đâu, ai truy cập, khi nào được xóa, ai phê duyệt, phải xóa những bản sao nào và chứng minh kết quả ra sao*.

Đây là bài của chương **Quản trị và di chuyển dữ liệu** trong module **CLOUD_PROVIDERS_ALIBABA**: học triển khai và vận hành hệ thống Alibaba Cloud từ tài khoản/RAM/VPC/ECS/OSS/RDS đến container, serverless, tích hợp sự kiện, quan sát an ninh và chi phí. Chủ đề này kết nối trực tiếp **lưu trữ dài hạn, di chuyển hot-to-cold, phục hồi và hủy dữ liệu theo chính sách**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **retention, archival, expiration, deletion, purge, cryptographic erasure, legal hold, backup expiry**.
2. Tạo **data inventory** và **retention schedule** theo loại dữ liệu, mục đích, chủ sở hữu, Region, điều kiện xóa và chứng cứ.
3. Thiết kế **OSS lifecycle rules** cho Standard → IA/Archive/Cold Archive/Deep Cold Archive → expiration, hiểu minimum billable duration, restore cost/RTO.
4. Hiểu **OSS versioning**, delete markers, noncurrent versions, cross-region replication và cách chúng ảnh hưởng đến xác nhận xóa.
5. Phân biệt **BucketWorm**, **ObjectWorm**, quyền xóa RAM và quy trình legal hold; không cố vượt qua retention lock.
6. Phân tích vòng đời dữ liệu của **RDS backups/PITR**, **Cloud Backup vaults**, **MaxCompute lifecycle**, **Tablestore TTL** và các dữ liệu dẫn xuất.
7. Thiết kế **end-to-end erasure workflow** có case ID, approval, hold check, discovery, execution, verification và evidence.
8. Đặt lịch xóa/hủy an toàn mà không làm mất dữ liệu đang còn nghĩa vụ lưu giữ.
9. Xây dựng kiểm thử sandbox, runbook, audit và **FinOps** cho lưu trữ dài hạn.

**Phạm vi và giới hạn:** mọi số ngày trong ví dụ như 30/90/365/2.555 ngày đều **giả định để học**, không phải thời hạn pháp lý chung hay lời khuyên pháp lý cho một quốc gia/ngành cụ thể. Luật bảo vệ dữ liệu, lưu trữ hồ sơ, chứng từ kế toán, chứng cứ và quyền xóa thay đổi theo nơi hoạt động; **legal/privacy/compliance owner phải phê duyệt retention schedule**. Không thực hiện xóa dữ liệu thật, khóa KMS hay sửa WORM production chỉ để thực hành bài này.

## 2. Từ ngày tạo đến ngày hủy: vòng đời một tập dữ liệu

~~~mermaid
flowchart LR
    CREATE["Collect / Create"] --> USE["Active usage: hot"]
    USE --> COOL["Warm / Infrequent"]
    COOL --> ARCH["Long-term archive"]
    ARCH --> CHECK{"Retention expired AND no hold?"}
    CHECK -->|No| KEEP["Retain with access restrictions"]
    KEEP --> CHECK
    CHECK -->|Yes| ERASE["Approved deletion / purge"]
    ERASE --> VERIFY["Verify all versions / replicas / derivatives"]
    VERIFY --> EVID["Record evidence + close case"]
~~~

*Sơ đồ logic, không phải một OSS lifecycle rule duy nhất.* Hệ thống giao dịch, bản sao lưu, object storage và data warehouse có **điều kiện xóa, cách phục hồi và độ trễ riêng**.

| Thuật ngữ | Ý nghĩa | Điểm hay nhầm |
| --- | --- | --- |
| **Data retention** | Nghĩa vụ/chính sách giữ dữ liệu trong một khoảng thời gian | Không đồng nghĩa dữ liệu luôn ở storage class đắt nhất |
| **Archival** | Chuyển sang trạng thái lưu trữ ít truy cập, tối ưu chi phí | Không phải xóa và không thay nghĩa vụ backup |
| **Expiration** | Dữ liệu đạt điều kiện hết hạn theo policy | Chưa chắc đã bị hủy vật lý ngay lập tức |
| **Logical delete / soft delete** | Ẩn hoặc đánh dấu record/object không còn sử dụng | Có thể khôi phục; không bằng purge |
| **Delete marker** | Trong OSS versioning, một phiên bản đánh dấu key hiện tại đã bị xóa | Các noncurrent versions có thể vẫn tồn tại |
| **Purge** | Xóa các phiên bản/bản sao trong phạm vi được phép theo hệ thống | Cần chứng cứ và có thể không hoàn tất tức thì |
| **Cryptographic erasure** | Làm mất khả năng giải mã thông qua hủy khóa được quản lý | Không đồng nghĩa mọi bản mã ở nơi khác đã bị xóa |
| **Legal hold** | Lệnh/quy trình bảo toàn dữ liệu, tạm dừng xóa theo yêu cầu hợp pháp | Không phải một bucket tag đơn giản thay quyền pháp lý |
| **WORM** | Write Once, Read Many: chống sửa/xóa trong thời hạn đã khóa | Có thể cố ý xung đột yêu cầu xóa sớm |
| **Data subject erasure** | Xử lý yêu cầu xóa dữ liệu cá nhân theo căn cứ pháp lý áp dụng | Phải xét ngoại lệ/bảo lưu và dữ liệu dẫn xuất |
| **Backup expiry** | Bản backup hết thời gian giữ và bị dịch vụ dọn theo policy | Không phải delete ngay khi production row bị xóa |
| **Evidence of deletion** | Log/status/manifest đối soát cho một case | `200 OK` của một API chưa đủ chứng minh toàn bộ |

### 2.1. Ba loại “đã xóa” cần ghi trong báo cáo

**Loại A – Không còn ở đường truy cập nghiệp vụ:** API trả “not found”, query business không thấy; cache đã invalidated.

**Loại B – Phiên bản/dữ liệu quản lý trực tiếp đã được purge:** OSS versions, warehouse rows/partitions, database tables và bản copy trực tiếp đã được xử lý theo target list.

**Loại C – Bản sao lưu/khả năng phục hồi đã hết hạn:** backups, snapshots, replicas, DR archives được xử lý hoặc đang chờ hết vòng retention theo service policy. Với nguồn immutable, báo cáo **pending until scheduled expiration** chứ không tự tuyên bố hoàn tất.

Một workflow erasure tốt lưu **trạng thái theo từng lớp**, không dùng một cờ `isDeleted=true` cho mọi hệ thống.

## 3. Thiết kế retention policy từ dữ liệu, không từ loại storage

Trước khi chọn OSS Archive/Deep Cold, hãy trả lời:

- Dữ liệu là **gì** (hóa đơn, hồ sơ người dùng, raw clickstream, backup, event telemetry, audit logs)?
- Ai là **data owner**, bên liên quan pháp lý và **system-of-record**?
- Mục đích thu thập còn tồn tại hay đã kết thúc?
- Nghĩa vụ lưu giữ tối thiểu/tối đa, theo **khu vực và loại dữ liệu**, có ngoại lệ?
- Điều kiện **start clock**: ngày tạo, ngày giao dịch kết thúc, ngày hợp đồng kết thúc, thời điểm nhận yêu cầu xóa?
- Có thể nén/ẩn danh/tổng hợp hay phải giữ nguyên bản gốc?
- Khả năng truy xuất cần gì: realtime, vài phút, 1–12 giờ hay 12–48 giờ?
- RPO/RTO, backup/DR và yêu cầu chứng cứ là gì?
- Chứng cứ phải giữ bao lâu **sau khi dữ liệu gốc được xóa**?

### 3.1. Retention schedule minh họa

| Data class | System of record & copies | Trigger bắt đầu tính | Hot/warm/archive (giả định) | Điều kiện xóa |
| --- | --- | --- | --- | --- |
| `order_records` | RDS primary/replica, MaxCompute marts, OSS exports, backups | Đơn hàng hoàn tất/hợp đồng kết thúc | RDS active, OSS archive khi ít truy cập | Hết thời hạn theo policy **và** không có hold |
| `customer_profile` | RDS, Tair cache, search index, analytics | Tài khoản đóng hoặc yêu cầu hợp lệ | Active đến khi mục đích kết thúc | Erasure workflow theo căn cứ pháp lý/ngoại lệ |
| `telemetry_raw` | Tablestore, OSS raw, DataWorks output | Event timestamp/ingestion timestamp | 30 ngày hot, 90 ngày warm, archive nếu cần | TTL/partition expiry theo policy |
| `application_logs` | SLS, OSS export, backup | Event/ingestion date | Query window ngắn, archive có kiểm soát | Log retention, trừ security/legal hold |
| `financial_evidence` | OSS WORM archive và registry | Ngày ký hoặc sự kiện pháp lý | Archive/Cold theo retrieval SLA | **Không xóa** trước retention lock hết và approval |
| `database_backup` | RDS backup/PITR, Cloud Backup | Thời điểm tạo backup chain | Theo backup policy/RPO | Hết hạn chain, xác nhận restore còn đáp ứng RPO |
| `deletion_evidence` | Audit system/SLS/OSS proof ledger | Case closed date | Ít truy cập; giữ tối thiểu cần thiết | Theo policy chứng cứ riêng, không lộ PII gốc |

**Bảng này là ví dụ kiến trúc; không quy định số ngày bắt buộc.** Dùng một `policy_id` có version để tránh hai ứng dụng diễn giải cùng data class theo hai thời hạn khác nhau.

### 3.2. Thông tin tối thiểu trong một retention policy record

~~~yaml
# Ví dụ cấu trúc policy của doanh nghiệp, KHÔNG phải định dạng API Alibaba.
policy_id: retention.orders.v3
classification: confidential
data_owner: commerce-data-owner
legal_basis_ref: approved-retention-register
region_scope: approved-regions-only
retention_start_event: order_finalized
retention_duration_days: 365
archive_allowed: true
require_immutable_archive: false
delete_after_retention: true
block_when_legal_hold: true
required_approvals:
  - data_owner
  - privacy_or_legal
verification:
  require_all_storage_locations: true
  require_all_object_versions: true
  backup_treatment: expire_per_policy
evidence_retention_policy: deletion-evidence.v2
~~~

Những trường này thuộc **policy registry nội bộ**; không được copy vào OSS Console như lifecycle configuration. Giá trị `365` chỉ để giảng giải logic. Lưu mọi thay đổi policy với **effective date, người duyệt, lý do, dữ liệu bị ảnh hưởng và rollback**.

## 4. Data inventory: tìm đủ mọi bản sao mới có thể hủy đúng

Một yêu cầu xóa theo `customer_id` có thể phải xử lý:

~~~mermaid
flowchart TB
    ID["Data subject / customer_id"] --> RDS["RDS primary + read replicas"]
    ID --> OSS["OSS documents + versions + CRR"]
    ID --> OTS["Tablestore events"]
    ID --> DWH["MaxCompute/Hologres/SLS derived data"]
    ID --> CACHE["Tair/Redis + search caches"]
    ID --> BAK["RDS PITR/Cloud Backup/OSS backups"]
    ID --> EXPORT["CSV/API exports/partner copies"]
    ID --> AUDIT["Security/audit evidence: separate retention"]
~~~

**Một system-of-record không phải toàn bộ data footprint.** Định kỳ xây data map qua **DataWorks Data Map/metadata/lineage**, OSS object tags/prefixes, RDS schemas, IAM/resource inventory, logs và data contracts; auto-lineage có thể thiếu API exports, dynamic SQL và shadow backups.

### 4.1. Mẫu inventory cho một dataset

| Trường | Ví dụ cần ghi |
| --- | --- |
| Dataset ID / owner | `orders.events.v2`, commerce-data |
| Classification | Confidential / personal / regulated |
| Primary source | RDS MySQL project/instance/table |
| Downstream | MaxCompute `dwd_orders`, Hologres dashboard, OSS export |
| Auxiliary copies | Tair cache, read replicas, snapshots, DR OSS |
| Matching identifier | Internal opaque ID; mapping được giữ bảo mật |
| Retention policy version | `retention.orders.v3` |
| Legal hold state | None / Pending review / Active + case ID |
| Residency / transfer | Region, destinations, vendor contracts |
| Archive/backup owner | Platform/DBA/Backup team |
| Deletion mechanism | Row delete, object-version purge, partition cleanup, backup expiry |
| Verification method | Readback/probe + versions list + job proof |

Đừng đặt `customer_email` hoặc số giấy tờ tùy thân thành OSS key hay **metric label** để dễ tìm; dùng opaque identifiers và lookup được cấp quyền.

### 4.2. Inventory phải bao gồm dữ liệu sinh ra ngoài pipeline chính

Debug dumps, export tạm trên ECS, ZIP archive do analyst tải về, notebook outputs, DataWorks staging files, external BI extracts và file chuyển qua đối tác có thể không xuất hiện trong lineage tự động. Vì thế cần **asset ownership, export approval và chính sách đối tác**; không kết luận xóa đầy đủ chỉ bằng một SQL query trên RDS.

## 5. Chọn retention clock và tính mốc hết hạn

**Thời điểm bắt đầu tính** khác nhau theo nghiệp vụ và tính năng cloud:

| Dữ liệu/cơ chế | Clock thường dùng | Điều cần kiểm |
| --- | --- | --- |
| Đơn hàng/hợp đồng | Ngày trạng thái hoàn tất/kết thúc | Ngày phát sinh nghĩa vụ bảo lưu |
| Hồ sơ người dùng | Khi hết mục đích hoặc yêu cầu xóa đủ điều kiện | Hạn xử lý pháp lý, exceptions |
| OSS object lifecycle | Tuổi theo **last modified time** hoặc date/rule đặc thù | Không đồng nghĩa business event date |
| OSS noncurrent version | Tuổi kể từ khi version trở thành **noncurrent** | Khác thời điểm upload đầu tiên |
| OSS BucketWorm | **Last modification time + retention period** theo docs | Không xóa trước `retain until` |
| MaxCompute table lifecycle | **LastModifiedTime** của table/partition | Backfill/update làm refresh clock |
| Tablestore Wide Column TTL | **Attribute version timestamp** | Không mặc định theo business event timestamp |
| RDS/Cloud Backup retention | Ngày/chu kỳ backup và backup chain dependencies | Khi nào có thể purge phụ thuộc service policy |

### 5.1. Ví dụ rủi ro sai clock

Giả sử một đơn hàng tạo năm 2024, kết thúc hợp đồng năm 2026, nhưng dữ liệu được **import sang OSS năm 2027**. Một rule “xóa sau 365 ngày kể từ last modified” của OSS sẽ tính từ upload/copy năm 2027, không từ thời điểm kết thúc hợp đồng năm 2026. Nếu cần retention theo **business event**, dùng **expiry metadata/catalog, tag/prefix hoặc quy trình batch có kiểm soát** theo khả năng sản phẩm, và kiểm tra điều kiện xóa. Không coi tuổi object là đại diện mặc định cho tuổi nghiệp vụ.

### 5.2. Timezone và ngày biên

Dùng thời gian **UTC có offset** để ghi mốc chính sách và timestamps, thể hiện business timezone rõ ràng trong dashboard. OSS lifecycle chạy theo lịch của dịch vụ, không phải cron chính xác đến từng giây; MaxCompute reclaims theo quét định kỳ. Nếu deadline tuân thủ đo theo ngày luật định, cần thiết kế **buffer/monitoring** và xác nhận behavior từ docs hoặc hợp đồng dịch vụ, không tự hứa tự động xóa đúng 00:00:00.

## 6. OSS storage classes: lưu lâu hơn không có nghĩa rẻ hơn trong mọi trường hợp

**Object Storage Service (OSS)** có các lớp **Standard, Infrequent Access (IA), Archive, Cold Archive và Deep Cold Archive**. Mỗi lớp có **storage price, minimum billable object size, minimum storage duration, retrieval latency/fees và hỗ trợ Region/redundancy** khác nhau.

Theo tài liệu Alibaba Cloud **Storage classes** cập nhật tháng 09/2026:

| Storage class | Tần suất truy cập điển hình | Minimum storage duration để tính phí | Khả năng truy xuất |
| --- | --- | --- | --- |
| **Standard** | Nhiều lần/tháng | Không có | Đọc trực tiếp, độ trễ thấp |
| **Infrequent Access (IA)** | Ít hơn 1 lần/tháng | **30 ngày** | Đọc trực tiếp, có retrieval fees theo giá |
| **Archive** | Ít hơn 1 lần/90 ngày | **60 ngày** | Hỗ trợ direct access hoặc restore tùy tính năng/chế độ |
| **Cold Archive** | Hiếm, có thể ít hơn 1 lần/năm | **180 ngày** | Phải **restore trước khi đọc**; thông thường 1–12 giờ |
| **Deep Cold Archive** | Gần như không đọc | **180 ngày** | Phải restore; có mức retrieval khoảng **12/48 giờ** |

**Cần phân biệt minimum billable duration và retention policy.** Đối tượng ở Deep Cold Archive **không tự bắt buộc phải lưu 180 ngày vì luật**; nếu xóa/chuyển sớm hơn, có thể phải trả **early deletion charge** theo thời gian tối thiểu. Ngược lại, lưu 7 năm ở Standard hoàn toàn có thể phù hợp tính năng nhưng không tối ưu chi phí.

### 6.1. RTO có thể quan trọng hơn giá lưu trữ

Nếu dữ liệu đang được kiểm toán cần lấy trong vòng **4 giờ**, Deep Cold Archive có thể không đáp ứng retrieval SLA. Xếp storage class phải xét:

\[
\text{Total Cost of Ownership} =
\text{Storage} + \text{Request/Retrieval} + \text{Restore} +
\text{Traffic} + \text{Minimum-duration penalties} +
\text{Operational overhead}.
\]

**Ví dụ giả định:** hai hồ sơ đều giữ 7 năm. Hồ sơ A bị truy xuất 2 lần/tuần nên IA/Archive có thể phát sinh phí retrieval lớn; hồ sơ B chỉ đọc lúc tranh chấp hiếm gặp nên Deep Cold Archive có thể kinh tế hơn nếu RTO cho phép.

### 6.2. Object nhỏ và số lần gọi API

IA/Archive/Cold có **minimum billable object size** theo loại lớp/tùy chọn (tài liệu nhiều lớp ghi **64 KB**). Lưu hàng tỷ object log **vài trăm byte** thành từng object riêng có thể tốn phí nhiều hơn gộp batch files đã có manifest/index. Khi gộp:

- Giữ metadata để truy xuất và **xóa chọn lọc** record theo policy; một record bị yêu cầu xóa không thể chỉ xóa riêng bytes nằm giữa file không có kiến trúc rewrite.
- Tách tập dữ liệu theo **retention class** và **legal hold state** để tránh cả một object lớn bị giữ chỉ vì một row cần bảo lưu.
- Ghi checksum/manifest và kiểm restore end-to-end, không chỉ xác nhận upload thành công.

## 7. OSS Lifecycle: tự động chuyển lớp và xóa theo điều kiện

**Lifecycle rule** là metadata cấp bucket, với scope có thể dùng **Prefix, Tag, ObjectSize** theo feature và một hoặc nhiều actions như **Transition** hoặc **Expiration**. Tài liệu OSS cập nhật **21/10/2026** nêu cấu hình có thể mất **tới 24 giờ để được nạp**, và chạy theo lịch định kỳ của hệ thống, không phải cron realtime.

~~~mermaid
flowchart LR
    PUT["OSS PUT logs/2026/..."] --> STD["Standard"]
    STD -->|30 days| IA["Infrequent Access"]
    IA -->|90 days| AR["Archive"]
    AR -->|365 days| EX{"Expire & no WORM protection?"}
    EX -->|Yes| DEL["Deletion behavior by versioning state"]
    EX -->|No| HOLD["Retained / protected"]
~~~

**Con số 30/90/365 chỉ minh họa.** Điều kiện transition, đặc biệt từ/đến Archive/Cold Archive, phải theo **allowed transition paths** và minimum durations của product. Không định nghĩa các rule xung đột rồi đoán engine sẽ “đi theo thứ tự” như code.

### 7.1. Phạm vi rule

| Bộ lọc | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Prefix** | `logs/app-a/` | Một prefix sai như `logs/` có thể ảnh hưởng mọi app |
| **Tag** | `retention-class=short` | Tags phải được gắn đầy đủ và đáng tin |
| **Object size** | Chỉ object lớn hơn ngưỡng theo hỗ trợ | Không bao gồm tất cả records như dự tính |
| **Last-modified age** | Move ở 30 ngày, expire ở 365 ngày | Không trùng business event date |
| **Noncurrent-version age** | Delete old versions sau N ngày noncurrent | Không tính từ current object date |

OSS lifecycle **không hỗ trợ wildcard/suffix/regular expression** trong prefix filter. `logs/*.csv` không có nghĩa match mọi CSV dưới `logs/`; thực tế chỉ match prefix literal theo cấu hình.

### 7.2. Mẫu thiết kế rule do đội vận hành xét duyệt

~~~yaml
# PSEUDOCODE mô tả desired state, KHÔNG phải OSS API payload.
rule_id: archive-observability-logs-v2
bucket: app-logs-sandbox
enabled: true
filter:
  prefix: logs/service-a/
  tags:
    policy: logs-archive-v2
current_object:
  transition:
    - after_days: 30
      storage_class: IA
    - after_days: 90
      storage_class: Archive
  expiration:
    after_days: 365
previous_versions:
  expiration:
    after_noncurrent_days: 180
abort_incomplete_multipart:
  after_days: 7
guardrails:
  prohibit_if_legal_hold: true
  require_approval: true
  bucket_versioning_state: explicit
~~~

**Tài liệu này không đưa một lệnh thực thi để xóa dữ liệu**. Trước khi chuyển biểu diễn trên thành cấu hình OSS, kiểm versioning, WORM, tag/prefix scope, overlaps, pending multipart uploads và danh sách objects thực tế bằng công cụ/SDK của phiên bản đang dùng.

### 7.3. Rule overlap và hành vi ưu tiên

Nếu một rule cho phép **Transition** và một rule khác **Expiration** cùng áp dụng vào object khi đến hạn, OSS có quy tắc priority; tài liệu nêu **deletion có thể ưu tiên transition** trong một số trường hợp. Thiết kế rule nên có scope **không chồng lấn ngoài ý muốn**, policy lint trước deploy và thử với objects giả trong sandbox.

### 7.4. Không dùng lifecycle như hệ thống phản hồi yêu cầu xóa tức thì

Lifecycle chạy **bất đồng bộ**, phù hợp bulk archival/expiration theo tuổi object. Một privacy erasure request đòi xử lý một user cụ thể có thể cần **work item + identifier lookup + explicit deletion workflow**, không thể chỉ tag object rồi hứa xóa đúng phút ngay lập tức.

## 8. OSS versioning: delete marker không phải permanent deletion

Bucket OSS có ba trạng thái versioning: **Disabled, Enabled, Suspended**. Khi đã bật versioning, bạn có thể **suspend** nhưng không trở về trạng thái **Disabled** như trước.

| Versioning | Overwrite | Xóa key không chỉ định version ID |
| --- | --- | --- |
| **Disabled** | Thay object hiện tại; không giữ version cũ qua cơ chế versioning | Xóa object hiện tại theo semantics không-versioned |
| **Enabled** | Tạo version mới, giữ versions cũ | Tạo **delete marker**; noncurrent versions vẫn tồn tại |
| **Suspended** | Có semantics `null version` riêng và versions lịch sử còn được giữ | Có thể tạo/ghi đè delete marker có null version ID |

Ví dụ:

~~~text
Bucket versioning=Enabled
  invoices/2026/001.pdf

v001 uploaded in January        ← previous version
v002 corrected in February      ← previous version
v003 current in March           ← current

DELETE invoices/2026/001.pdf (without versionId):
  v004 delete marker            ← current marker
  v003, v002, v001              ← retained versions, still billed

GET invoices/2026/001.pdf → 404
GET with authorized versionId may still fetch old version.
~~~

**Vì vậy `HEAD 404` không chứng minh đã purge.** Phải có kiểm kê **ListObjectVersions**, xác định versions/delete markers và xử lý theo quyền/retention. Khi xóa **một noncurrent version cụ thể** với `versionId` trong môi trường được phép, hành động có thể **không đảo ngược được**.

### 8.1. Current expiration và noncurrent expiration

Trong bucket versioning enabled, lifecycle **current expiration** thường tạo **delete marker**, đẩy current object thành noncurrent; không phải permanent deletion của bytes. **NoncurrentVersionExpiration** mới là cơ chế lifecycle để hủy các phiên bản cũ theo tuổi noncurrent, nếu không bị WORM giữ.

Để xây chính sách hủy đầy đủ:

1. Có **current expiration** theo retention clock phù hợp.
2. Có **previous/noncurrent expiration** với số ngày hợp lệ.
3. Có quy định xử lý **expired delete markers** theo behavior của OSS, không xóa marker trước khi hiểu versions còn lại.
4. Xem mọi phiên bản được bảo vệ bởi WORM; lifecycle không có quyền vượt retention.
5. Đối chiếu object **tại destination replicas**, không chỉ source.

### 8.2. Vô tình “khôi phục” dữ liệu khi xóa marker

Nếu phiên bản hiện tại là **delete marker** nhưng versions cũ vẫn ở dưới, **xóa marker** bằng version ID có thể khiến previous version trở thành current và làm object **hiển thị lại**. Điều này là rủi ro privacy/security đặc biệt nghiêm trọng. Runbook không được coi delete-marker cleanup là bước xóa chung cho mọi object.

### 8.3. Inventory storage versions trong chi phí

Mỗi object version có thể bị tính phí lưu trữ. Một file CSV 1 GB cập nhật hằng ngày trong bucket versioning enabled có thể tích lũy nhiều GB storage nếu không có noncurrent lifecycle; chi phí và risk surface tăng theo số versions.

## 9. WORM và khả năng hủy: phải có thứ tự chính sách

OSS hỗ trợ **retention policy theo mô hình Write Once, Read Many** để bảo vệ hồ sơ không bị sửa/xóa trong thời hạn quy định.

### 9.1. BucketWorm – retention cấp bucket

Theo tài liệu cập nhật **08/10/2026**:

- **BucketWorm** bảo vệ đối tượng trong bucket khỏi sửa/xóa trong retention period, kể cả bucket owner.
- Tạo policy có cửa sổ trạng thái **InProgress 24 giờ** để xác nhận/lock. **Đã lock thì không rút ngắn/xóa policy**; có thể kéo dài theo điều kiện.
- Policy có thể dùng **lifecycle transition để hạ storage class** trong khi dữ liệu vẫn immutable.
- OSS versioning có thể bật hoặc tắt, **không được ở trạng thái suspended khi tạo policy** theo prerequisites; sau khi lock, thay đổi versioning state bị hạn chế.
- Lifecycle **không được xóa protected object versions** khi retention còn hiệu lực; có thể nhận `409 FileImmutable` khi cố xóa/sửa.
- **BucketWorm và ObjectWorm không thể cùng được bật trong cùng bucket**.

### 9.2. ObjectWorm – retention theo object/version

Alibaba Cloud giới thiệu **ObjectWorm** cho cấp đối tượng, được tài liệu cập nhật 21/09/2026 mô tả **invitation-only** và hỗ trợ có điều kiện theo Region/feature availability. Có thể cấu hình thời hạn giữ riêng cho object/version thay vì áp đồng nhất toàn bucket. Hiện tài liệu mô tả **compliance mode**: protected object không thể bị xóa hoặc ghi đè, kể cả tài khoản root, trước retain-until.

**Không giả định mọi OSS Region/account đã có ObjectWorm.** Khi cần retention khác nhau theo record mà chỉ có BucketWorm, có thể phải **tách buckets theo retention class** hoặc thiết kế placement riêng; không tìm cách bypass WORM.

### 9.3. So sánh

| Yêu cầu | OSS Lifecycle | Versioning | BucketWorm/ObjectWorm |
| --- | --- | --- | --- |
| Chuyển Standard → Archive | Có | Có thể kết hợp | Có thể chuyển khi retention cho phép |
| Tự hết hạn/xóa object | Có theo rule | Phụ thuộc versions | **Bị chặn trước retain-until** |
| Phục hồi object ghi đè/xóa nhầm | Không phải chức năng chính | Có thể qua previous version | Bảo vệ bất biến, không thay backup |
| Bảo vệ chống admin xóa sớm | Không | Không bảo đảm | Có, khi WORM đã lock theo mode |
| Retention mỗi object khác nhau | Theo filter/tag/rule scope | Theo version lifecycle rules | ObjectWorm nếu được hỗ trợ; BucketWorm chung |
| Quy trình erasure sớm | Theo policy kỹ thuật | Cần purge versions | Có thể **không khả thi hợp lệ** trước hạn |

### 9.4. Legal hold và WORM không đồng nhất

**Legal hold** là quyết định pháp lý/quản trị: yêu cầu giữ dữ liệu để điều tra hoặc tuân thủ, có thể phát sinh **sau** khi dữ liệu đã có lịch xóa. WORM là cơ chế kỹ thuật không cho xóa/sửa trong thời hạn. Không dùng tag `legal_hold=false` do một service ghi là đủ để “gỡ” nghĩa vụ. Quy trình cần có **legal case registry**, authorization riêng và approval trước mọi thao tác hủy.

### 9.5. Trường hợp conflict không được “lách”

Khách hàng yêu cầu erasure hôm nay, object đang trong **locked WORM retention 7 năm**. Hệ thống không được cố tắt versioning, sửa clock, rotate key hoặc chuyển bucket để vượt retention. Phải:

1. Kiểm **căn cứ pháp lý/ngoại lệ và điều kiện giữ** với đội pháp chế.
2. Giới hạn truy cập/tách dữ liệu khỏi serving nếu được phép.
3. Ghi case **DEFERRED_RETENTION_LOCK** và `retain_until` do policy xác định.
4. Theo dõi đến thời điểm hợp lệ, thực hiện deletion workflow được phê duyệt.
5. Cung cấp phản hồi đúng thẩm quyền theo nghĩa vụ áp dụng, không hứa purge trước khi cơ chế cho phép.

## 10. OSS replication, backup và bản sao nằm ở Region khác

**Same-Region Replication (SRR)** hoặc **Cross-Region Replication (CRR)** có thể tạo một object copy ở destination bucket. Data residency, ownership, access policy và encryption keys của destination phải được đưa vào data map. Không suy rằng đã xóa source thì mọi destination sẽ mất dữ liệu đúng cùng lúc.

### 10.1. Hành vi xóa phụ thuộc replication policy và versioning

Tài liệu OSS **Data replication FAQ** mô tả việc replicate deletion phụ thuộc:

- Source bucket bật **versioning** hay không.
- Rule có replicate **additions/modifications** hay cả **deletions**.
- Lệnh delete có chỉ định **versionId** hay không.
- Destination có **WORM retention** hay policy chặn xóa không.
- Trạng thái replication đang đồng bộ hay có **lag/error**.

| Tình huống | Điều phải kiểm chứng |
| --- | --- |
| Unversioned source, chỉ replicate add/update | Xóa source **không nhất thiết** xóa destination |
| Unversioned source, replicate deletions | Hành vi xóa destination theo rule; cần verify |
| Versioned source, delete key không có versionId | Có thể replicate **delete marker** nhưng old versions còn |
| Destination còn WORM lock | Deletion bị giữ, không được vượt retention |
| Replication bị lag/tạm ngừng | Copy destination có thể tồn tại lâu hơn source |
| Partner export ngoài tài khoản | Không được OSS replication policy quản lý |

**Erasure checklist phải liệt kê source và từng destination riêng.** Một rule copy object có thể không đồng bộ các thao tác xóa version theo đúng kỳ vọng; đọc docs theo cấu hình bucket đang có. Đo việc xóa từ destination listing/metadata và evidence của cùng `case_id`.

### 10.2. Không nhầm CRR với backup

Replication thường sao chép **thay đổi**: nếu nguồn bị hỏng, mã hóa độc hại hoặc xóa nhầm, sự cố có thể lan sang bản sao theo policy. Backup cần **point-in-time history/immutability/restore drill** và retention độc lập để đáp ứng RPO/RTO. Ngược lại, backup có thể kéo dài thời gian tồn tại của dữ liệu đã xóa theo yêu cầu; vì vậy lifecycle backup phải nằm trong retention schedule.

### 10.3. Audit log cho CRR

Theo dõi các chỉ dấu: replication enabled/disabled, rule filters, destination Region, completion status, backlog, KMS/permission errors, lifecycle tại destination và WORM restrictions. Việc tạo replica không nên được ghi là **data deletion**; dữ liệu tăng số bản sao phải được phản ánh vào inventory, residency review và phí transfer/storage.

## 11. RDS: row deletion, snapshots, PITR và backup sau khi xóa instance

**ApsaraDB RDS for MySQL/PostgreSQL** có dữ liệu hoạt động, read replicas, backup sets, logs dùng cho **Point-in-Time Recovery (PITR)** và có thể có cross-region backup. Khi một hàng bị xóa bằng SQL:

~~~text
DELETE FROM customer_profiles WHERE customer_id = ?;
COMMIT;

  ↓ primary no longer returns row
  ↓ read replica applies changes asynchronously
  ↓ backups/PITR might still restore a snapshot containing the old row
  ↓ downstream CDC, OSS exports, analytics require their own handling
~~~

Lệnh là **minh họa dùng placeholder**; không chạy trên dữ liệu thật. SQL `DELETE` chỉ tác động các hàng khớp điều kiện trong một database và phải phù hợp FK, transactions, auditing và retention exceptions. Không có một `DELETE FROM` tự động đi xuyên mọi hệ thống dữ liệu Alibaba.

### 11.1. Backup retention của RDS MySQL

Theo tài liệu RDS MySQL **Full backup** cập nhật 2026:

- Automatic full backups thường được bật sẵn, có minimum frequency/retention phụ thuộc engine, edition và disk type.
- **Log backups** phục vụ PITR; retention của log có liên hệ với full backup retention.
- Tăng retention có thể tăng backup storage fees; rút retention không đồng nghĩa bytes biến mất ngay nếu backup chain còn phụ thuộc.
- Khả năng giữ backup lâu dài và tải backup về OSS/local cần tính phí, quyền và **bản sao mới** sinh ra.

Không tự tắt backup để xóa sớm dữ liệu rồi làm hệ thống mất khả năng phục hồi. Thay vào đó định nghĩa **backup exception** trong erasure policy và đảm bảo backup bị cô lập/không dùng để phục vụ thông thường trong thời gian còn phải giữ.

### 11.2. Backup vẫn tồn tại sau khi release instance

Theo tài liệu **RDS MySQL Backup retention for released instances** cập nhật **28/10/2026**, một số **cloud-disk RDS MySQL instances** mua từ 01/02/2024 có default **Latest**: bản sao lưu cuối được giữ sau release, miễn phí 7 ngày đầu rồi tính phí. Có lựa chọn **Latest, All, Do Not Retain** với điều kiện sản phẩm.

**Hệ quả quản trị:** `Release instance` **không đủ chứng minh** dữ liệu và backup đã hết. Phải kiểm **Backups for Deleted Instances**, cross-region backups, downloaded backup files và policies đang áp dụng. Đổi thành **Do Not Retain** là thao tác phá hủy backup không thể phục hồi; cần owner/legal/DR approval, không làm chỉ để hết bill.

### 11.3. Khi backup còn chứa dữ liệu đã xóa

Một trường hợp hợp lý là production row đã bị xóa, nhưng backup point-in-time cũ còn chứa dữ liệu đó đến khi retention hết hạn. Quy trình nên:

1. Ngăn ứng dụng production truy cập bản ghi đã bị xóa (kể cả cache/search index).
2. Ghi rằng **backup có thể chứa dữ liệu lịch sử** tới `backup_expiry_expected`.
3. Giới hạn backup restore permissions, encryption và auditing; chỉ dùng backup để phục hồi khi được phê duyệt.
4. Khi **restore backup**, bắt buộc có **deletion replay ledger/tombstone registry** để loại bỏ dữ liệu đã xóa hợp lệ trước khi đưa hệ thống trở lại phục vụ.
5. Khi backup hết hạn/chain được xóa bởi dịch vụ, đối soát theo backup policy và trạng thái hiển thị; không tuyên bố physical overwrite proof không có nguồn.

**Backup không cần được sửa tay để xóa một row** nếu dịch vụ không hỗ trợ chỉnh sửa granular; phải có policy giải thích thời gian lưu giữ, security controls và exception theo luật áp dụng.

### 11.4. Tránh “rút backup retention về 1 ngày” trên production

Rút retention có thể loại bỏ khả năng PITR cần thiết và vi phạm RPO, nghĩa vụ chứng cứ hoặc chống ransomware. Khi có xung đột giữa yêu cầu privacy và backup retention, cần **legal/privacy + DBA/SRE** quyết định chính sách, không để một API erasure tự thay cấu hình backup chung cho toàn database.

## 12. Cloud Backup vaults, immutable backups và backup chains

**Cloud Backup** có backup vaults lưu dữ liệu của nhiều workload như ECS/file systems/databases (tùy plan). Vòng đời của một vault **không giống** OSS object lifecycle:

| Thành phần | Điều khiển chính | Lưu ý |
| --- | --- | --- |
| Backup plan | Lịch sao lưu và policy retention | Mọi protected source có thể có plan riêng |
| Backup vault | Tập backup sets và access controls | Vault có thể có immutable feature |
| Archive plan | Chuyển/sao lưu dữ liệu tới kho archive | Retention có thể được cố định khi tạo |
| Backup chain | Full + incremental/log backups phụ thuộc | Không được xóa một bản gốc làm hỏng các restore points khác |
| Immutable backup | WORM-like protection trong thời gian retention | Không thể xóa/sửa trước hạn theo cấu hình |
| Restore workflow | Rehydrate/restore dữ liệu | Cần erasure replay trước production cutover |

Tài liệu **Manage backup vaults** và **Immutable backup** của Alibaba Cloud nêu khi bật immutable backup cho vault hỗ trợ, **không thể tắt lại**, và backup vẫn không bị xóa/sửa trong retention dù tài khoản có quyền. Một số database backup vault giữ **cả backup chain** đến khi phần phụ thuộc cuối hết hạn, làm storage chưa giảm ngay ở mốc kỳ vọng của riêng một file.

### 12.1. Khi nào được xóa một backup vault?

Chỉ sau khi:

- Không còn **retention requirement/legal hold** trên các backup sets.
- Recovery objectives đã được chuyển sang kho khác và restore drill xác nhận.
- Các backup chains không còn cần cho PITR.
- Chủ dữ liệu, platform/DR và security phê duyệt.
- Đã đo cost và hậu quả của thao tác không thể đảo ngược.

Không tự xem xóa vault là bước phụ của việc xóa một user record; **blast radius** có thể ảnh hưởng hàng nghìn khách hàng và toàn bộ hệ thống.

## 13. MaxCompute: lifecycle theo LastModifiedTime, không theo ngày trong partition

**MaxCompute** có thuộc tính **LIFECYCLE** ở cấp bảng, dùng để reclaim table/partition sau thời gian không được thay đổi. Theo tài liệu **MaxCompute Lifecycle** cập nhật tháng 09/2026:

- **Non-partitioned table:** hết lifecycle sau khi `LastModifiedTime` quá hạn có thể bị reclaim cả bảng.
- **Partitioned table:** lifecycle áp dụng **riêng theo LastModifiedTime của mỗi partition**, nhưng cấu hình **ở cấp table**, không cấp từng partition.
- Không tự reclaim nếu không cấu hình lifecycle; engine quét định kỳ và deletion có thể không xảy ra ngay đúng phút hết hạn.
- **Việc backfill/upsert/overwrite partition sẽ cập nhật LastModifiedTime**, có thể kéo dài retention theo lifecycle kỹ thuật.
- Task scheduling dependency trong DataWorks **không ngăn MaxCompute reclaim** khi partition hết lifecycle.

~~~sql
-- MẪU DDL trên MaxCompute sandbox; không chạy nếu chưa có change approval.
CREATE TABLE IF NOT EXISTS ods_events_retention_lab (
    event_id STRING,
    event_type STRING
)
PARTITIONED BY (ds STRING)
LIFECYCLE 90;
~~~

Với ví dụ trên, `LIFECYCLE 90` nghĩa là **90 ngày kể từ lần sửa cuối của mỗi partition**, **không nhất thiết** xóa dữ liệu có business date cũ hơn 90 ngày. Nếu job backfill ghi lại `ds=20240101` hôm nay, clock của partition đó có thể được reset.

### 13.1. Đừng đồng nhất `ds` với LastModifiedTime

| Partition | Ngày dữ liệu | Ngày sửa cuối | Chính sách “giữ 90 ngày từ sự kiện” | Lifecycle 90 theo LastModifiedTime |
| --- | --- | --- | --- | --- |
| `ds=20260101` | 01/01/2026 | 01/01/2026 | Hết hạn khoảng tháng 4/2026 | Có thể reclaim sau 90 ngày idle |
| `ds=20260101` | 01/01/2026 | 01/11/2026 do backfill | Hết hạn theo business data từ lâu | Có thể được giữ thêm 90 ngày kể từ 01/11 |

Nếu policy yêu cầu **hard retention based on event date**, cần **data governance job dùng business partition + hold registry** và evidence, hoặc thiết kế table partitioning/data contracts phù hợp. Không chỉ cấu hình `LIFECYCLE` rồi tuyên bố đáp ứng thời hạn pháp lý.

### 13.2. DataWorks Data Map và ownership

**DataWorks Data Map** giúp catalog metadata/lineage, hỗ trợ tìm downstream uses của MaxCompute/Hologres/Tablestore theo các connector/edition. Nhưng lineage không tự xóa dữ liệu; nó là **đầu vào discovery**, không phải một erasure engine. Khi xóa partition, cần xem DataWorks DAG/backfill có thể **tạo lại** partition đó ngay ngày hôm sau không.

### 13.3. MaxCompute recycle/recovery windows

Tài liệu **Manage table lifecycle** nêu dữ liệu reclaim có thể nằm trong **recycle bin** một thời gian mặc định trước khi xóa vĩnh viễn (tài liệu hiện nêu một ngày trong điều kiện mô tả). Hãy ghi rõ giai đoạn **logical reclaimed → recovery available → permanently expired**, không tuyên bố `DROP PARTITION` tức thì làm sạch mọi bản sao nội bộ.

## 14. Tablestore TTL và maxVersions: hết hạn không phải đồng hồ xóa tức thì

Trong **Tablestore Wide Column**, TTL là thuộc tính của bảng; dữ liệu version trong mỗi **attribute column** có timestamp phiên bản (millisecond từ epoch), và **TTL được tính dựa trên version timestamp**.

Theo tài liệu **Data versions and TTL** cập nhật tháng 05/2026:

- `TTL = -1` nghĩa là giữ vô thời hạn, khác với thiếu policy ở mức nghiệp vụ.
- TTL có đơn vị **giây**, giá trị hợp lệ thường **>= 86.400 giây** (một ngày) hoặc `-1`.
- Dữ liệu hết TTL có thể trở thành **không đọc được**, rồi được hệ thống **xóa bất đồng bộ**; không phải bằng chứng physical purge tức thì.
- `maxVersions` quản lý số versions còn giữ mỗi attribute; giảm giá trị có thể làm versions cũ unreadable trong khi hệ thống đang xóa bất đồng bộ.
- **Secondary/search indexes có điều kiện TTL/maxVersions riêng**; phải kiểm index lifecycle để tránh dữ liệu dẫn xuất còn tồn tại hoặc job fail.

### 14.1. Example policy logic

~~~text
Wide Column table: telemetry_raw
  TTL = 30 * 86400 seconds  (ví dụ kỹ thuật)
  maxVersions = 1
  data owner-approved retention = 30 business days

Nguy cơ:
  row được ghi hôm nay với custom version timestamp 60 ngày trước
  → version có thể đã quá TTL ngay lúc ghi;
  phải kiểm max version offset và thời điểm gán version.
~~~

Nếu nguồn gửi **event timestamp do thiết bị tự khai báo**, cần kiểm clock skew; không cho client tự ý backdate version để bypass retention/integrity policy. Khi business event retention khác với TTL version timestamp, xử lý bằng time buckets/bảng/exports riêng và chính sách cleanup kiểm soát.

### 14.2. Local indexes, GSI và Search Index

Không lấy việc `GetRow` trả null làm bằng chứng tất cả indexes đã hết bản ghi. Với Global Secondary Index/Search Index, cập nhật dữ liệu có thể bất đồng bộ. Erasure workflow phải **kiểm index status/refresh**, retention settings và mọi output vật lý theo service APIs.

## 15. SLS, NAS, ECS và các bản sao ít được chú ý

### 15.1. Simple Log Service (SLS)

**SLS Logstore** có chính sách lưu giữ theo số ngày hoặc permanent retention/tiered storage theo cấu hình. Tài liệu **How do I delete logs?** cập nhật 16/06/2026 nêu SLS **không hỗ trợ xóa trực tiếp từng log record**; log bị xóa tự động sau khi quá Logstore retention period. Thay đổi retention của cả Logstore có thể tác động **toàn bộ tenant/service logs** và có tính phá hủy.

**Thiết kế đúng từ đầu:**

- Không đưa PII, passwords, tokens, signed URLs vào logs.
- Chia **Logstores theo data class và retention schedule** khi cần khác hạn.
- Dùng redaction/masking trước ingest.
- Nếu cần xóa một customer cụ thể, kiểm quy trình legal/privacy và giới hạn hệ thống; không rút retention của toàn Logstore một cách vội vàng.
- Nếu logs đã export sang OSS/MaxCompute, xử lý copies đó riêng.

### 15.2. File Storage NAS

NAS phục vụ shared filesystem cho ECS/ACK/FC; xóa file, snapshot và backup là các lớp riêng. Với NAS có lifecycle/archival features ở edition được hỗ trợ, cần kiểm điều kiện mount/retrieve/billing trước khi di chuyển file. Một inode bị xóa ở mount path không tự chứng minh **Cloud Backup hoặc OSS archive copy** đã bị hủy.

### 15.3. ECS system/data disks và snapshots

Disk cleanup trong VM như `rm` hoặc `DELETE` ở application database không xóa ECS snapshots đã được tạo. Khi thay disk/instance, cần có **snapshot retention**, backup ownership, cloud disk encryption, IAM controls và asset release checklist. Không hướng dẫn secure erase bằng cách ghi đè hàng loạt blocks trên managed cloud storage vì có thể không có ngữ nghĩa như disk vật lý và gây hại tài nguyên.

### 15.4. Tair/Redis và caches

TTL trên cache chỉ quyết định thời hạn key còn được phục vụ; không thay data retention ở system-of-record. Khi xóa customer record, phải invalidated các cache/search/CDN copies có thể phục vụ thông tin, đồng thời kiểm backing snapshots/persistence nếu loại cache được cấu hình backup.

### 15.5. DataWorks staging và ETL exports

DataWorks tasks có thể xuất data tạm vào OSS, MaxCompute temp tables, Hologres staging, log output hoặc external export. Retention policy phải bao gồm cả **intermediate artifacts** và job replay outputs. Không cho backfill job tái tạo dữ liệu đã bị xóa từ một snapshot nguồn cũ.

## 16. Quy trình xử lý yêu cầu xóa dữ liệu: từ yêu cầu đến bằng chứng

Một hệ thống hủy dữ liệu production nên có **quy trình kiểm soát**, không chỉ gọi API `DeleteObject`/SQL `DELETE`.

~~~mermaid
flowchart TB
    REQ["Receive verified request / policy expiry"] --> IDENT["Authenticate requester; identify records"]
    IDENT --> MAP["Discover all datasets, copies and destinations"]
    MAP --> GATE{"Legal hold, retention, exceptions?"}
    GATE -->|Active/unknown| HOLD["Restrict access; defer and review"]
    GATE -->|Eligible| APPROVE["Dual approval + impact assessment"]
    APPROVE --> PLAN["Generate scoped deletion manifest - dry run"]
    PLAN --> EXEC["Execute per-system idempotent handlers"]
    EXEC --> RECON["Verify versions, replicas, caches, indices, warehouse"]
    RECON --> BAK["Track backup retention/erasure replay"]
    BAK --> EVID["Record evidence and close/partially defer"]
    HOLD --> EVID
~~~

### 16.1. Tám giai đoạn

| Giai đoạn | Đầu ra | Nguyên tắc |
| --- | --- | --- |
| **1. Intake** | Case ID, identity verification, requested scope | Không xóa theo một email chưa xác minh |
| **2. Classification** | Policy/version và data categories | Tách dữ liệu được xóa và dữ liệu phải giữ |
| **3. Discovery** | Manifest các storage locations và dependencies | Không bỏ qua previous versions, CRR, snapshots |
| **4. Hold/eligibility** | Quyết định `eligible`, `blocked`, `pending` theo hệ thống | Legal/privacy owner phê duyệt |
| **5. Approval** | Change ticket, reviewers, planned window | Phân quyền người phê duyệt và người thực thi |
| **6. Execution** | Per-target request ID, status và timestamp | Idempotent, retry bounded, không xóa rộng |
| **7. Verification** | Query/list assertions, count, backup expiry plan | Phân biệt logical vs physical/backup |
| **8. Closeout** | Evidence ledger và trạng thái cuối | Có thể **partially deferred**, không giả Completed |

### 16.2. Trạng thái case rõ ràng

~~~text
RECEIVED
  → IDENTITY_VERIFIED
  → INVENTORY_COMPLETE
  → RETENTION_REVIEWED
  → APPROVED
  → EXECUTING
  → VERIFICATION_PENDING
      ↳ PENDING_BACKUP_EXPIRY
      ↳ DEFERRED_LEGAL_HOLD
      ↳ DEFERRED_WORM_RETENTION
      ↳ PARTIAL_FAILURE_RETRYABLE
  → VERIFIED_COMPLETE (nếu mọi điều kiện đã đạt)
  → CLOSED_WITH_DOCUMENTED_EXCEPTIONS (nếu pháp chế cho phép)
~~~

**`CLOSED_WITH_DOCUMENTED_EXCEPTIONS` không tương đương “đã xóa mọi bản sao”**; báo cáo phải hiển thị dữ liệu loại nào còn giữ, lý do và thời điểm giải quyết tiếp theo.

## 17. Xung đột giữa yêu cầu xóa và nghĩa vụ lưu giữ: decision table

| Tình huống | Có xóa ngay không? | Phản ứng |
| --- | --- | --- |
| Record hết retention, không hold, không dependency | Có thể sau approval | Xóa có phạm vi, verify |
| Customer request hợp lệ nhưng hóa đơn phải giữ theo luật | Chưa chắc | Tách data không cần giữ, hạn chế truy cập dữ liệu còn bảo lưu |
| Active litigation/incident legal hold | Không trong scope hold | Freeze, log case, chờ quyết định hợp lệ |
| BucketWorm đã lock còn hạn | OSS chặn xóa | Ghi pending và retain-until, không bypass |
| Backup chứa dữ liệu cũ, vẫn trong backup retention | Không thể tùy ý chỉnh backup granular | Cô lập, ghi expiry, restore replay |
| SLS Logstore chứa nhiều users, không có per-record deletion | Không tùy ý rút retention toàn Logstore | Chặn ingest nhạy cảm, xử lý theo policy/limitations |
| Data đã đưa cho đối tác thứ ba | Cần phối hợp | Gửi downstream deletion notice theo hợp đồng, lấy acknowledgement |
| Dữ liệu thực sự đã được ẩn danh không thể tái định danh | Cần xác minh định nghĩa và rủi ro | Có thể xử lý như tập aggregate theo policy được duyệt |
| Không xác minh được người yêu cầu | Không | Verify identity, chống unauthorized data destruction |

Không tự viện dẫn cụ thể một điều luật để khẳng định mọi loại dữ liệu **phải giữ bảy năm** hoặc **phải xóa trong 24 giờ**; quyết định tùy nơi hoạt động, tính chất hồ sơ và yêu cầu pháp lý. Data retention register phải được pháp chế cập nhật khi luật đổi.

### 17.1. Data minimization là giải pháp trước khi tranh luận về xóa

Với báo cáo doanh thu, có thể không cần lưu `customer_name`, số điện thoại và địa chỉ. Loại bỏ PII **trước khi** đồng bộ vào DWS/ADS giúp giảm số hệ thống phải xóa về sau. Tokenization/aggregation cần đánh giá **rủi ro tái định danh**; hash không salt của email chưa chắc là ẩn danh.

### 17.2. Legal hold có scope theo record chứ không nên cả tổ chức

Nếu vụ kiện chỉ liên quan 20 chứng từ, phải giữ đúng tập chứng từ được định danh; không đặt toàn bộ bucket chung vào WORM vô thời hạn trừ khi nghĩa vụ bắt buộc. **Bucket layout theo retention domain** giúp tránh áp retention lock quá rộng lên dữ liệu đáng lẽ đã hết hạn.

## 18. Deletion manifest: xác định chính xác cái gì sẽ bị ảnh hưởng

Tạo manifest có **case ID, target IDs, policy version, data subject IDs ở dạng mã hóa/opaque, environment, Region và expected verification method**. Ví dụ:

~~~json
{
  "caseId": "erase-case-2026-0042",
  "subjectRef": "opaque-subject-ref-7",
  "policyVersion": "retention.customer-profile.v4",
  "approved": false,
  "dryRun": true,
  "targets": [
    {
      "system": "RDS",
      "dataset": "customer_profile",
      "region": "approved-region-a",
      "selector": "opaque_id",
      "expectedRows": 1,
      "method": "transactional_delete_if_eligible"
    },
    {
      "system": "OSS",
      "dataset": "customer-documents",
      "region": "approved-region-a",
      "keyPrefix": "customers/opaque-subject-ref-7/",
      "enumerateAllVersions": true,
      "method": "version_aware_retention_checked_purge"
    },
    {
      "system": "MaxCompute",
      "dataset": "customer_activity_derived",
      "region": "approved-region-a",
      "selector": "opaque_id",
      "method": "rebuild_affected_partitions"
    },
    {
      "system": "Backup",
      "dataset": "approved-backup-vault",
      "region": "approved-region-a",
      "method": "expire_per_retention_and_replay_on_restore"
    }
  ]
}
~~~

**Đây là ví dụ manifest riêng của công ty, không phải OSS/RDS API.** `approved: false` và `dryRun: true` ngăn nhầm dữ liệu minh họa thành lệnh thực thi. `expectedRows` không đủ để cho phép xóa: phải xác minh **matching business key + tenant ownership + legal hold**.

### 18.1. Bản ghi từng target

| Trường | Ý nghĩa |
| --- | --- |
| `case_id` | Liên kết mọi hành động cùng yêu cầu |
| `target_id` | Định danh không trùng của một hệ thống/bản sao |
| `resource_arn/name` | OSS bucket, RDS instance, MaxCompute table, backup vault |
| `policy_version` | Quyết định retention tại thời điểm xử lý |
| `hold_state` | Active/none/unknown |
| `expected_impact` | Rows/objects/versions/partitions dự kiến |
| `executor_identity` | RAM role/service identity thực hiện |
| `request_id` | Cloud API request ID, job ID |
| `started_at/completed_at` | Thời gian UTC |
| `verification` | Query/list/consistency/backup expiry evidence |
| `outcome` | Deleted/pending/blocked/failed và lý do |

Ghi **IDs tối thiểu** vào evidence; không chép nguyên object content, SQL payload hoặc dữ liệu PII gốc vào ticket/logs.

## 19. Cơ chế duyệt hai lớp trước thao tác hủy

**Separation of duties**:

- **Request validator:** xác minh yêu cầu và phạm vi đúng data subject.
- **Data owner:** xác nhận dữ liệu có thể xóa mà không phá ràng buộc nghiệp vụ.
- **Legal/privacy owner:** kiểm retention, legal hold và ngoại lệ.
- **Platform executor:** chạy approved manifest bằng IAM role giới hạn.
- **Independent verifier:** kiểm kết quả theo read-only evidence.
- **Auditor:** xem evidence/số liệu nhưng không có quyền xóa.

### 19.1. Không cấp quyền hủy toàn hệ thống cho pipeline thông thường

Một FC job chỉ được xóa object của prefix `tmp/approved-sandbox/` không cần `oss:DeleteObjectVersion` trên toàn bucket production. Với RDS, một app role bình thường không nên có quyền `DROP DATABASE`; với backup/KMS, **delete vault/key** là hành động khác hẳn xóa một row. Dùng custom RAM policies scoped resource, SCP/Control Policy và approvals theo mô hình tổ chức.

### 19.2. Retention/hold gate ở đầu và sát lúc thực thi

Vì legal hold có thể được bật sau khi case được review, kiểm `hold_state` **hai lần**: lúc lập kế hoạch và ngay trước khi thực thi. Nếu policy thay đổi, manifest phải được **revalidated/reapproved**; không chạy một manifest cũ đã nằm trong queue nhiều tuần.

## 20. Một deletion orchestrator có idempotency và bounded retries

~~~mermaid
sequenceDiagram
    participant REQ as Intake API
    participant GOV as Policy/Hold Registry
    participant ORCH as Deletion Orchestrator
    participant SRC as RDS/OSS/Analytics
    participant EVD as Evidence Ledger
    REQ->>GOV: Validate subject and retention
    GOV-->>REQ: Eligible/Deferred + policy version
    REQ->>ORCH: Approved dry-run manifest + case ID
    ORCH->>GOV: Recheck legal hold before execute
    GOV-->>ORCH: Eligibility verdict
    loop Each approved target
        ORCH->>SRC: Scoped idempotent action
        SRC-->>ORCH: Request ID / outcome / error
        ORCH->>SRC: Independent readback/version inventory
        SRC-->>ORCH: Verification outcome
        ORCH->>EVD: Append immutable evidence event
    end
    ORCH-->>REQ: Complete/Partial/Pending retention
~~~

### 20.1. Pseudocode an toàn, không gọi cloud API

~~~text
function planAndMaybeExecute(case):
    validateRequesterIdentity(case)
    assert case.targets are within approved resources

    latestPolicy = policyRegistry.resolve(case.policyVersion)
    manifest = discoverCopies(case.opaqueSubjectId, latestPolicy)

    for target in manifest:
        target.eligibility = legalAndRetentionDecision(target)
        target.expectedImpact = estimateAffectedRowsAndVersions(target)

    persistImmutablePlan(manifest)
    if case.dryRun:
        return manifest // Không xóa gì.

    assert manifest.dualApprovalValidAtExecutionTime
    for target in manifest:
        if legalAndRetentionDecision(target) != ELIGIBLE:
            record(target, "DEFERRED_OR_BLOCKED")
            continue
        assert target within approved manifest scope
        executeIdempotentHandler(target, boundedRetryPolicy)
        verifyTargetAndRecordEvidence(target)

    scheduleBackupExpiryTrackingAndRestoreReplay(case)
    return summarizeRealOutcomesWithoutClaimingUnsupportedPurge()
~~~

**Điểm thiết kế:** các handler phải coi “record đã không tồn tại” là trạng thái có thể **idempotent success** nếu target đúng và đã xác minh; không retry `AccessDenied`, legal hold/WORM `FileImmutable` hoặc sai account như transient timeout. Có **dead-letter/exception queue** cho partial failures; không gắn `case=COMPLETED` nếu còn pending bản sao cần xóa.

### 20.2. Không dùng một global retry queue vô hạn

Khi OSS/RDS có sự cố, hàng nghìn erasure requests có thể cùng retry. Giới hạn concurrency theo service/Region, exponential backoff với jitter, retry budget và deadline; gửi alert khi quá hạn xử lý. Những thao tác xóa theo bucket/prefix cần **dry-run count threshold** và approval mới khi impact vượt dự toán.

## 21. Verification: kiểm đúng trạng thái, không dựa vào một response

| Tầng | Cách kiểm | Giới hạn |
| --- | --- | --- |
| RDS active row | Query theo exact opaque ID, kiểm primary + read replica lag | Backup có thể còn chứa row |
| Tair cache | Lookup key/refresh path, bảo đảm invalidation | Cache backup/persistence có retention riêng |
| OSS unversioned | HEAD/GET/List với permissions hợp lệ | Cần xét CRR/exports |
| OSS versioned | ListObjectVersions, current+previous+markers | WORM/lag; GET 404 không đủ |
| OSS CRR destination | Listing/metadata tại từng destination bucket | Replication policy và lag |
| MaxCompute/Hologres | Row count/partition checksum, downstream view | Materialized data có thể regenerate |
| Tablestore | GetRow + index consistency after delay | TTL async, index lag |
| SLS | Logstore retention policy/status | Không chứng minh từng log đã xóa ngay |
| Backup | Retention schedule + vault/backup sets + audit | Service có thể giữ chain đến hết hạn |
| External export | Vendor acknowledgement + contractual evidence | Không có quyền kiểm kỹ thuật trực tiếp |

### 21.1. Verification phải kiểm điều kiện đủ

Một OSS versioned object:

~~~text
HEAD key → 404                    (chỉ kiểm đường current)
ListObjectVersions(key) → v001    (vẫn còn data)
Erasure case status → PARTIAL / PENDING

Sau khi đủ điều kiện hợp lệ và xử lý versions:
ListObjectVersions(key) → no retained data versions
Kiểm destination/backup scope → theo từng nơi
Erasure case status → verified based on recorded scope
~~~

**Không nói “zero copies anywhere”** nếu cloud provider không cung cấp chứng cứ về mọi bản sao nội bộ, backup snapshots hoặc các bản xuất bên ngoài. Báo cáo dùng ngôn ngữ có giới hạn: “đã xác minh không còn object versions trong các buckets được liệt kê”, “backup dự kiến hết hạn ngày X”, “vendor đang chờ xác nhận”.

### 21.2. Evidence ledger cần chống sửa nhưng không chứa nội dung gốc

Log các sự kiện: request received, identity checked, policy decision, legal hold check, approval, scoped execution, provider request ID, verification query, pending cases và closeout. Evidence có thể dùng OSS WORM/SLS theo policy riêng, nhưng phải **không tái tạo dữ liệu cá nhân** trong evidence.

## 22. KMS và cryptographic erasure: có ích nhưng không thay deletion workflow

**Key Management Service (KMS)** giúp quản lý khóa bảo vệ dữ liệu OSS/RDS/backup theo cấu hình encryption. Một phương án đôi khi được nhắc tới là **cryptographic erasure**: phá hủy **khóa dùng để giải mã** khiến bản mã tương ứng không còn đọc được.

**Đây là biện pháp rủi ro rất cao nếu dùng sai phạm vi.** Một customer-managed key có thể mã hóa **hàng triệu object, nhiều database/snapshots và cả audit evidence**. Xóa key không chỉ ảnh hưởng một khách hàng mà có thể làm **mọi dữ liệu dùng key đó không thể khôi phục**, kể cả dữ liệu còn phải giữ.

### 22.1. Cách KMS deletion hoạt động

Theo tài liệu Alibaba Cloud KMS 2026:

- Khóa customer-managed không bị xóa **ngay lập tức**; phải đặt **scheduled deletion** với **waiting period** (tài liệu nêu 7–366 ngày).
- Khi ở trạng thái **Pending Deletion**, key không dùng bình thường cho encrypt/decrypt/data-key generation.
- Trước khi kỳ chờ kết thúc, có thể **cancel deletion**; sau khi key bị xóa cuối cùng thì **không phục hồi** bằng KMS.
- **Service-managed keys** có lifecycle do Alibaba Cloud quản lý, không phải đối tượng người dùng xóa thủ công như CMK.

### 22.2. Bảng quyết định

| Tình huống | Có nên xóa key? | Giải thích |
| --- | --- | --- |
| Xóa một customer khỏi shared OSS bucket dùng chung CMK | **Không** | Key còn mã hóa dữ liệu người khác |
| Kết thúc toàn bộ một vault/tập archive riêng, không còn nghĩa vụ giữ | Chỉ sau security/DR/legal approval | Kiểm toàn bộ encrypted assets, backups và replica |
| Key vẫn mã hóa retained audit logs/WORM objects | **Không** | Có nguy cơ phá nghĩa vụ lưu giữ và khả năng truy xuất |
| Rotating credentials/keys theo security policy | Thường cần rotation, không phải deletion | Các ciphertext cũ vẫn cần giải mã |
| Data object đã được purge có evidence, key còn dùng ở nơi khác | Giữ key theo policy hiện hành | Không xóa để “chứng minh thêm” |

**Không dùng crypto-erasure để vượt qua WORM/legal hold**. Nếu khóa bị xóa khiến protected record không thể đọc được trước khi hết retention, vẫn có thể vi phạm nghĩa vụ bảo toàn. Cần lập **key dependency inventory** trước khi schedule deletion.

### 22.3. Envelope encryption và data-key isolation

Khi thiết kế mới, có thể dùng envelope encryption theo **dataset/tenant** với data keys được kiểm soát và cô lập, giảm blast radius nếu sau này cần cryptographic erasure. Nhưng cơ chế này cần đánh giá ứng dụng, KMS quotas, key rotation, DR, backup key material và yêu cầu audit; **không** tự coi per-tenant key là một tính năng có sẵn mặc định ở mọi Alibaba-managed service.

## 23. Tự động hóa retention: policy-as-code nhưng phải có guardrails

Đối với OSS lifecycle, MaxCompute lifecycle và các lịch lưu giữ khác, nên quản lý bằng IaC hoặc deployment pipeline đã được phê duyệt thay vì thao tác tay không có audit.

~~~mermaid
flowchart LR
    REG["Retention register vN"] --> GEN["Generate service-specific desired policies"]
    GEN --> VALID["Static lint, scope check, min duration, WORM check"]
    VALID --> PREVIEW["Dry-run affected dataset count / sample"]
    PREVIEW --> REVIEW["Legal + owner + platform approval"]
    REVIEW --> APPLY["Apply to sandbox → controlled production"]
    APPLY --> MON["Readback policy, alerts, audit trail"]
    MON --> REG
~~~

### 23.1. Những validation rules cần có

| Check | Điều kiện không đạt |
| --- | --- |
| `policy_id/version` | Policy không có owner/version hoặc change ticket |
| Prefix scope | Một rule mới mở rộng từ `logs/app-a/` thành `logs/` mà chưa approval |
| Age trigger | Lấy last modified thay business date mà không được phê duyệt |
| Min billable duration | Chuyển/xóa object sớm gây early deletion fees ngoài dự toán |
| WORM compliance | Desired expiration sớm hơn `retain_until` |
| Versioning | Current expiration có nhưng không có noncurrent lifecycle khi policy yêu cầu purge |
| CRR replication | Chỉ source có rule, destination bị bỏ qua |
| Data residency | Chuyển archive/replica sang Region trái policy |
| Backup/PITR | Rút retention dưới RPO/retention floor |
| Existing object impact | Số objects/bytes affected vượt ngưỡng an toàn |
| Negative testing | Quy tắc vô tình match protected/legal-hold objects |
| Rollback ability | Cấu hình không thể đảo ngược (locked WORM, key delete) không có review đặc biệt |

### 23.2. Không giả định mọi policy có thể rollback

- **OSS Lifecycle** có thể sửa rule cho tương lai, nhưng các object/versions **đã xóa vĩnh viễn** không tự phục hồi khi hoàn tác rule.
- **MaxCompute Lifecycle** đổi giá trị không làm tự phục hồi partitions đã reclaimed sau khi recovery window hết.
- **BucketWorm locked** không thể rút ngắn theo cơ chế bảo vệ.
- **KMS key đã bị xóa sau waiting period** không thể lấy lại.
- **SLS retention rút ngắn** có thể làm log bị xóa không đảo ngược.

Do đó policy-as-code cần **pre-deploy simulation + approvals**, không chỉ Git revert khi sự cố đã xảy ra.

## 24. Monitoring và audit cho lưu trữ dài hạn

| Tầng | Metric/event | Tại sao cần |
| --- | --- | --- |
| OSS lifecycle | Rule enabled/version, object count/bytes theo storage class, transition/expiration job | Đảm bảo rule thật sự áp dụng |
| OSS versioning | Number of previous versions/delete markers, previous-version bytes | Tránh chi phí/lỗ hổng erasure |
| OSS WORM | Retained objects, retain-until dates, `FileImmutable` errors | Không bỏ sót hold |
| OSS CRR/SRR | Replication status/lag/failures, destination data class | Đảm bảo copies/retention chính xác |
| RDS backups | Backup age, PITR window, backup after-release policy, snapshot storage | Duy trì RPO và không giữ ngoài kế hoạch |
| Cloud Backup | Vault retention, immutable status, restore points, backup chain size | Giám sát kho chống xóa |
| MaxCompute | Table/partition lifecycle, LastModifiedTime, reclaim events | Backfill có thể kéo dài thời hạn |
| Tablestore | TTL/maxVersions/index status/storage usage | Dữ liệu cũ và index có thể còn |
| SLS | Logstore retention days, permanent storage flags, exports | Ngăn PII tồn tại quá hạn |
| Workflow | Erasure cases open/pending/failed, approval age, retries, target coverage | Theo dõi SLA xử lý |
| Security | RAM policy changes, KMS schedule deletion, WORM config changes | Phát hiện thao tác rủi ro |
| Billing | IA/Archive/Cold storage, retrieval, noncurrent bytes, snapshots | FinOps retention |

**ActionTrail** có thể ghi các sự kiện quản trị như thay policy, xóa resource, lifecycle reclamation của MaxCompute theo nguồn tương ứng. **SLS/CloudMonitor** dùng thu thập logs/metrics; đừng giả định mọi object deletion lifecycle tạo một event riêng cho từng file ở đúng định dạng cho audit. Thiết kế **evidence từ cloud API readback, policy states và event logs có thể xác minh**.

### 24.1. Cảnh báo cần ưu tiên

- OSS prefix mới có lifecycle delete rule **ngắn hơn retention floor**.
- Bucket versioning bật nhưng **noncurrent versions tăng nhanh** mà không có expiration policy.
- Một storage class archive bị **restore hàng loạt** hoặc egress bill tăng.
- Có legal hold nhưng deletion attempt vẫn xảy ra; `409 FileImmutable` tăng.
- RDS/Cloud Backup policies bị rút ngắn hoặc vault immutable bị bật ngoài change ticket.
- KMS key vào **Pending Deletion** khi vẫn có dependent resources.
- Erasure cases **quá SLA**, `PARTIAL_FAILURE` hoặc `PENDING_BACKUP_EXPIRY` quá mốc expected.
- MaxCompute old partitions bị refresh `LastModifiedTime` do backfill, phá lịch retention.
- Một Region DR không nhận policy revision như primary.

### 24.2. Audit evidence không phải bản sao dữ liệu gốc

Không lưu nguyên hồ sơ khách hàng hoặc backup data trong deletion ticket để “làm bằng chứng”. Một **manifest hash**, `resource_id`, object version IDs đã được mask/chuyển opaque, counts, Cloud API request IDs, timestamps, executor/approver IDs và readback status có thể đủ để audit theo policy. Việc giữ cả payload gốc trong evidence sẽ tạo ra **một bản sao mới phải xóa**.

## 25. FinOps: tối ưu tổng chi phí vòng đời

Các yếu tố:

~~~text
Total data lifecycle cost ≈
    Hot storage (OSS Standard / active RDS / data warehouse)
  + IA / Archive / Cold / Deep Cold storage
  + minimum billable duration / early deletion charges
  + metadata, object versions, indexes, replicated copies
  + lifecycle transition / retrieval / restore requests
  + Cloud Backup vault / RDS backup and PITR
  + compute for export, ETL, backfill, purge and verification
  + cross-Region transfer and egress
  + audit/governance/monitoring cost
  + cost of failed restoration or retention violations
~~~

**Giá và mức phí theo Region, storage class, redundancy, loại operations và account hiện hành; không hardcode đơn giá cũ vào policy.** Dùng Billing/Cost Management để tính giá trước triển khai.

### 25.1. Ví dụ dữ liệu 100 TB cần lưu 5 năm

Giả định data tạo đều, mỗi tháng thêm **2 TB** và đa số object chỉ còn được đọc sau 90 ngày. Một mô hình:

| Tuổi dữ liệu | Storage class thử nghiệm | Lý do |
| --- | --- | --- |
| Ngày 0–30 | Standard | Có khả năng sửa/đọc nhiều |
| Ngày 31–90 | IA | Truy cập ít hơn; đọc trực tiếp |
| Ngày 91–365 | Archive | Ít truy cập, retrieval SLA phù hợp |
| Sau ngày 365 tới retention expiry | Cold/Deep Cold nếu được hỗ trợ | Giảm storage cost nếu RTO cho phép |
| Hết retention, không hold | Approved expiration/purge | Phân biệt current/previous versions |

**Đây là phân lớp để đánh giá, không phải bảo đảm mọi transition path đều được OSS chấp nhận**. Phải kiểm allowed lifecycle transitions và minimum storage duration. Nếu archive còn bị truy xuất nhiều, retrieval charges có thể làm mô hình đắt hơn giữ IA.

### 25.2. Tính phí khi xóa sớm

Một object bị chuyển vào Cold Archive (minimum 180 ngày) rồi xóa sau 10 ngày có thể phát sinh phí cho **khoảng thời gian lưu tối thiểu còn thiếu**, dù object không còn. Không thiết kế retention 30 ngày nhưng chuyển sang Cold Archive vào ngày 20 rồi xóa ngày 30 chỉ vì đơn giá storage/GB thấp.

### 25.3. Versioning nhân storage

Ví dụ object report 100 MB được ghi đè 30 lần trong một bucket bật versioning; nếu các versions chưa bị lifecycle xóa, storage có thể gần **3 GB** trước compression/other overhead. Phải đưa **previous-version bytes** vào cost dashboard và retention register, không chỉ current object bytes.

### 25.4. Backups “miễn phí trong vài ngày” cũng cần chủ sở hữu

Một RDS đã release nhưng backup retention vẫn `Latest` có thể bắt đầu tính phí sau kỳ miễn phí theo tài liệu. FinOps không được tự chuyển thành `Do Not Retain` để cắt chi phí khi chưa có DR/legal approval. Tạo alert **retained backups of released instances** và gắn owner.

## 26. Đánh giá rủi ro: giữ quá lâu và xóa quá sớm đều có hại

| Rủi ro | Giữ quá lâu | Xóa quá sớm |
| --- | --- | --- |
| Privacy/security | Nhiều PII copies, blast radius lớn | Có thể ngăn đáp ứng yêu cầu xác minh/điều tra |
| Compliance | Vi phạm data minimization/retention ceiling | Vi phạm lưu giữ bắt buộc/legal hold |
| Operational | Càng nhiều backup/index/export cần bảo vệ | Mất khả năng restore/PITR, mất dữ liệu cần thiết |
| Cost | Storage/versions/CRR/logs tăng | Early deletion charges, phải phục hồi từ nguồn khác |
| Analytics | Dữ liệu lịch sử cũ tăng rủi ro truy cập trái phép | KPI bị sai/thiếu baseline |
| Audit | Evidence không nhất quán vì copies phân tán | Không còn bằng chứng truy vết sự cố |

Biện pháp cân bằng là **classification-based retention**, **policy-versioned decision**, legal hold gate, data minimization, restore testing và **destructive operation approvals**. Tốc độ xóa không nên là KPI duy nhất nếu nó khiến hệ thống vi phạm nghĩa vụ lưu giữ hoặc không thể khôi phục.

## 27. Lab 1: tạo retention register và data map cho một cửa hàng

**Mục tiêu:** lập kế hoạch lưu giữ và hủy dữ liệu với dữ liệu giả, không cần tài khoản cloud và không chạy thao tác xóa.

### 27.1. Tập dữ liệu giả

Một shop có:

- 100.000 orders ở RDS, với 20.000 file invoice PDF trong OSS.
- 5 triệu clickstream events ở Tablestore, nhân sang MaxCompute cho báo cáo.
- SLS logs có request path, internal user ID (không chứa raw credential).
- Backup RDS hằng ngày, một Cloud Backup vault và CRR của OSS tài liệu.
- 2.000 tài khoản đã đóng; 40 tài khoản có tranh chấp đang legal hold.

### 27.2. Bài tập

1. Điền bảng **data inventory** cho bốn data classes (`order_records`, `user_profiles`, `clickstream_raw`, `audit_logs`).
2. Xác định **system of record**, downstream copies, data owner, Region và versioning/backup.
3. Đề xuất retention clock cho mỗi class (event time, order finalized, contract end, log ingestion time).
4. Tách các hồ sơ có legal hold thành **deferred**, không xóa dù đã hết hạn.
5. Vẽ **deletion propagation DAG** từ RDS customer → OSS documents → MaxCompute/Hologres marts → cache → backups → external copies.
6. Ghi mốc `earliest_eligible_delete_at` và policy version ở timezone UTC, với thời hạn **giả định**.

### 27.3. Mẫu kết quả

| Dataset | Trigger | Retention do nhóm giả định | Hold? | Phương thức |
| --- | --- | ---: | --- | --- |
| User profile không còn mục đích | Yêu cầu erasure đã xác minh | Theo legal decision | No | App/RDS + downstream + backup tracking |
| Invoice có nghĩa vụ lưu giữ | Order finalized | Theo legal register | Yes nếu tranh chấp | Archive/WORM, deferred purge |
| Raw clickstream | Event ingested | 90 ngày | No | Tablestore TTL + MaxCompute lifecycle/verification |
| SLS access logs | Log ingestion | 30 ngày | Theo security case | Logstore retention, không per-record delete |

**Tiêu chí đạt:** không áp một thời hạn như nhau cho mọi dataset; không có trường hợp tự hủy WORM/backups vì đã thấy user record bị xóa.

## 28. Lab 2: thiết kế OSS lifecycle bằng dry-run

**Điều kiện:** một **OSS bucket sandbox riêng** chỉ có dữ liệu giả, tài khoản đủ quyền đọc cấu hình và metadata; không dùng bucket production chung hoặc policy WORM đã lock. Mục tiêu chính là **đọc và preview**, không yêu cầu tạo destructive lifecycle rule thật.

### 28.1. Object layout

~~~text
sandbox-bucket/
  lab-retention/logs/2026-01/app-01.json
  lab-retention/logs/2026-02/app-02.json
  lab-retention/invoices/2026-01/invoice-01.pdf
  lab-retention/hold/case-01.pdf
  lab-retention/tmp/import-01.csv
~~~

Trên bảng tính, thêm các thuộc tính: `storageClass`, `lastModifiedUtc`, `policyId`, `retainUntil`, `wormState`, `versioning`, `replicationDestination` và `sizeBytes`.

### 28.2. Các bước

1. Trong OSS Console, chọn **đúng bucket sandbox**, xem Storage Class, Versioning, Lifecycle và Retention Policy status hiện tại.
2. Xác định **chỉ prefix `lab-retention/logs/`** áp dụng policy chuyển IA sau 30 ngày, Archive sau 90 ngày và expiration sau 365 ngày (giả định).
3. **Không áp** rule đó cho prefix `invoices/` hoặc `hold/`; ghi lý do.
4. Với mỗi object giả, tính `lastModified + 30/90/365 days`; so thời gian thực hiện lifecycle định kỳ.
5. Nếu bucket versioning Enabled, mô phỏng **current expiration → delete marker** và previous versions chờ NoncurrentVersionExpiration.
6. Nếu bucket có CRR, thêm một dòng kiểm destination bucket để không tuyên bố erasure chỉ từ source.
7. Review minimum storage duration và early deletion fees của storage class dự kiến.
8. Xuất **preview manifest** các objects bị tác động với `approved=false`, `dryRun=true`; không gửi API xóa.

### 28.3. Các câu hỏi bắt buộc

- Vì sao `lab-retention/logs/*.json` không phải filter wildcard đúng như bạn nghĩ?
- Nếu `app-01.json` được overwrite sau 200 ngày, mốc current lifecycle tính lại ra sao?
- Nếu BucketWorm lock đến 2030 nhưng expiration vào 2027, điều gì xảy ra?
- Tại sao `GET 404` ở versioned bucket không chứng minh previous versions đã mất?
- Nếu object chỉ ở Cold Archive 10 ngày rồi bị xóa, có loại phí nào cần tính?

**Lab có thể hoàn thành chỉ bằng lập manifest/dry-run**. Nếu muốn thử transitions thực, phải dùng bucket mới có budget, phiên bản API phù hợp và được chủ tài khoản đồng ý; không thử lock WORM vì hành động không thể đảo ngược trong thời hạn.

## 29. Lab 3: mô phỏng quyết định retention với Java thuần

**Mục tiêu:** viết logic policy eligibility **không có side effects**, không gọi Alibaba Cloud API, để thấy hold và retention là điều kiện cần trước khi xuất manifest.

Mã Java 17:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class RetentionDecision {
    public record Verdict(boolean eligible, String reason, Instant notBefore) {}

    public static Verdict evaluate(
            Instant now,
            Instant retentionStart,
            long retentionDays,
            boolean activeLegalHold) {

        Objects.requireNonNull(now);
        Objects.requireNonNull(retentionStart);
        if (retentionDays < 0) {
            throw new IllegalArgumentException("retentionDays must be non-negative");
        }
        Instant retentionDeadline =
                retentionStart.plus(Duration.ofDays(retentionDays));

        if (activeLegalHold) {
            return new Verdict(false, "LEGAL_HOLD", retentionDeadline);
        }
        if (now.isBefore(retentionDeadline)) {
            return new Verdict(false, "RETENTION_NOT_EXPIRED", retentionDeadline);
        }
        return new Verdict(true, "POLICY_ELIGIBLE_FOR_REVIEW", retentionDeadline);
    }
}
~~~

**Điểm cần hiểu:** `eligible=true` chỉ có nghĩa **qua một phép kiểm thời gian/hold đơn giản**, **chưa** là lệnh xóa được phép. Production còn phải kiểm legal jurisdiction, WORM, cloud copy inventory, prior approvals, identity, business dependencies và policy version. Code trên dùng `Duration.ofDays` theo 24 giờ; nếu policy nói “7 năm tính theo lịch”, phải dùng **calendar years** và quy tắc xử lý leap day theo pháp chế, không thay bằng `7*365`.

### 29.1. Bộ test kỳ vọng

| Case | Retention start | Days | `now` | Legal hold | Verdict |
| --- | --- | ---: | --- | --- | --- |
| A | 2026-01-01 UTC | 30 | 2026-01-15 UTC | No | Not expired |
| B | 2026-01-01 UTC | 30 | 2026-02-01 UTC | No | Eligible for review |
| C | 2026-01-01 UTC | 30 | 2026-05-01 UTC | Yes | Legal hold blocks |
| D | 2026-01-01 UTC | 0 | 2026-01-01 UTC | No | Eligible; vẫn phải approval |
| E | 2026-01-01 UTC | -1 | Any | No | Reject invalid policy |

**Cảnh báo:** một WORM retention period vẫn có thể dài hơn phép tính policy ở Java; đó là một gate bổ sung bắt buộc, không phải bug để “bypass”.

## 30. Lab 4: RDS và backup retention – thực hành bằng hồ sơ giả

**Mục tiêu:** chứng minh SQL delete không tự xóa dữ liệu trong backup/PITR; lab này dùng **bảng mô phỏng**, không yêu cầu xóa RDS instance hay backup thật.

### 30.1. Dữ liệu

~~~text
RDS MySQL sandbox:
  customerId = demo-17
  row exists at 2026-10-01
  backup created at 2026-10-01 23:00
  row deleted with authorized SQL at 2026-10-10 12:00
  backup retention remains until 2026-10-31 (assumption)

Results:
  Active RDS query after delete → not found
  Restore of 2026-10-01 backup → row can reappear
~~~

### 30.2. Bài tập

1. Lập bảng `production deleted`/`read replicas applied`/`backup retained`/`backup expired`.
2. Phân biệt trường hợp **same-day restore** và **restore từ trước 10/10**; tình huống nào cần deletion replay?
3. Giải thích vì sao không được đổi backup retention xuống 0 chỉ để xóa `demo-17`.
4. Nếu RDS instance được release, kiểm hướng dẫn **Backups for Deleted Instances** và chính sách Latest/All/Do Not Retain theo disk type/version.
5. Thiết kế test **restored sandbox quarantine → apply deletion ledger → verify row absent → permit serving**.

**Tiêu chí đạt:** diễn đạt rõ đã xóa active row, backup chứa data cho tới expiry và **chưa tuyên bố xóa vật lý toàn bộ**.

## 31. Lab 5: kiểm MaxCompute lifecycle và business-date policy

**Mục tiêu:** thấy `LIFECYCLE N` dựa vào `LastModifiedTime`, không tự dựa vào partition `ds`.

### 31.1. Mô hình

~~~text
Table: events_ods, LIFECYCLE 90

Partition A: ds=20260101
  event date:     2026-01-01
  last modified:  2026-01-02

Partition B: ds=20260101 (sau backfill)
  event date:     2026-01-01
  last modified:  2026-10-20

Rule: reclaim after 90 days of no modification.
~~~

Mặc dù A/B cùng `ds`, partition B có thể bị kéo dài vòng đời sau backfill. Người học phải giải thích vì sao **policy yêu cầu xóa event quá 90 ngày theo business date** không thể chỉ dựa vào `LastModifiedTime lifecycle`.

### 31.2. Bài tập thiết kế

1. Tính thời điểm mỗi partition **đủ điều kiện** reclaim theo LastModifiedTime.
2. Đề xuất **DataWorks governance job** chọn partition theo `ds`, kiểm hold/legal approval, lập manifest trước khi xóa.
3. Xem DataWorks downstream jobs/backfill có thể ghi lại partition sau xóa không; cần thiết kế deletion ledger.
4. Nếu MaxCompute lifecycle reclaim, cần đối chiếu event trong ActionTrail/metadata theo khả năng và ghi đúng **recovery window**.

**Lưu ý:** không dùng `DROP TABLE`/`DROP PARTITION` trên môi trường sản xuất chỉ để thực hành.

## 32. Lab 6: diễn tập một yêu cầu erasure end-to-end

**Mục tiêu:** tạo evidence trail có thể audit với dữ liệu **hoàn toàn giả**, không cần thực thi cloud delete.

### 32.1. Bối cảnh

User `opaque-user-42` đã xác minh danh tính và đủ điều kiện xóa hồ sơ marketing; nhưng **hóa đơn thanh toán của họ đang có retention bắt buộc**, và RDS backup còn lưu theo chính sách 30 ngày.

### 32.2. Các bước

1. Tạo case ID, identity verification status và data categories.
2. Discovery từ data map: RDS profile, OSS avatars, OSS invoices, Tair cached profile, MaxCompute marketing mart, RDS backup và SLS audit logs.
3. Gắn retention/hold decision theo từng target: marketing/profile đủ điều kiện; invoice **DEFERRED_LEGAL_RETENTION**; backup **PENDING_BACKUP_EXPIRY**.
4. Tạo dry-run manifest, trình data owner và privacy owner duyệt.
5. Mô phỏng các handlers trên **dữ liệu giả**; với OSS versioned object, **liệt kê toàn bộ versions**, không chỉ key HEAD.
6. Ghi readback sau execution cho RDS active, Tair, MaxCompute, OSS current/previous và CRR destination.
7. Đặt reminder/automation nội bộ của workflow cho backup expiry và invoice retention date; không tự xóa trước approval mới.
8. Lập evidence record: approvals, policy version, request IDs giả, verification outcomes, pending dates.
9. Sinh báo cáo cho người yêu cầu theo nội dung pháp chế phê duyệt, tránh lộ thông tin hệ thống không cần thiết.

### 32.3. Kết quả kiểm tra

| Target | Outcome | Phát biểu có thể kiểm chứng |
| --- | --- | --- |
| RDS active profile | Verified absent | Không còn trong bảng chính theo exact key |
| Tair cache | Invalidated | API không phục vụ cached profile cũ |
| OSS avatar current/versions | Verified after enumeration | Không còn versions trong bucket được kiểm |
| OSS invoice WORM | Deferred | Retain-until và policy ID đã ghi |
| MaxCompute marketing mart | Rebuilt/redacted | Query không còn subject |
| RDS backup | Pending expiry | Không dùng cho serving, restore phải replay deletion |
| SLS audit | Retained per policy | Không log PII thô, theo Logstore retention |
| Case tổng thể | Closed with documented exceptions hoặc pending | **Không** tuyên bố all copies destroyed |

**Bài lab thành công khi phát hiện được những gì chưa thể xóa**, không phải khi tất cả trạng thái đều xanh.

## 33. Ma trận nghiệm thu chính sách lưu trữ và hủy dữ liệu

| ID | Kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| R01 | Dataset chưa có owner/policy version | Bị chặn khi lên kế hoạch xóa |
| R02 | Retention tính từ order finalized nhưng OSS object mới upload | Không dùng last modified thay business date |
| R03 | OSS prefix `logs/app-a/` được áp rule | Không match `logs/app-b/` |
| R04 | Rule prefix có dấu wildcard | Bị review vì OSS prefix filter không dùng wildcard |
| R05 | Dữ liệu 20 ngày cần giữ 365 ngày | Không expiration sớm |
| R06 | Dữ liệu hết 365 ngày nhưng active legal hold | Deferred, không xóa |
| R07 | BucketWorm đã lock | Không thể shorten retention/delete protected versions |
| R08 | ObjectWorm chưa có tại Region | Không chọn feature khi chưa xác nhận |
| R09 | BucketWorm và ObjectWorm cùng bucket | Bị phát hiện mutual exclusivity |
| R10 | Versioning Enabled, DeleteObject không có version ID | Current trở thành delete marker, old versions còn |
| R11 | GET key trả 404 nhưng ListObjectVersions còn old version | Không tuyên bố purge |
| R12 | Xóa một delete marker khi old versions còn | Có nguy cơ lộ lại object cũ, ngăn thao tác vô ý |
| R13 | Current lifecycle chỉ tạo marker | Noncurrent expiration được kiểm riêng |
| R14 | CRR destination tồn tại nhưng source đã xóa | Chưa hoàn tất đến khi destination verified |
| R15 | Destination WORM đang có hiệu lực | Deletion deferred theo policy |
| R16 | IA object xóa trước 30 ngày | Early-deletion/min-duration charge được tính |
| R17 | Cold object cần lấy trong 2 giờ | RTO được kiểm, không chọn class theo giá đơn thuần |
| R18 | RDS row đã xóa nhưng snapshot trước đó còn | Mark pending backup expiry, restore replay |
| R19 | RDS released nhưng backup policy Latest | Kiểm Backups for Deleted Instances và billing |
| R20 | Cloud Backup immutable vault còn hạn | Không tự xóa vault/backup |
| R21 | Backup chain nhiều incremental sets | Không xóa một file làm mất restore points |
| R22 | MaxCompute `ds` cũ được backfill hôm nay | LastModifiedTime đổi, lifecycle không giống event date |
| R23 | MaxCompute reclaim partition theo lifecycle | Record event/recovery window, downstream impact |
| R24 | Tablestore TTL hết hạn nhưng GC async | Phân biệt unreadable với physical delete |
| R25 | Tablestore GSI/Search index chưa đồng bộ | Verify index/derived copies riêng |
| R26 | SLS Logstore có nhiều subjects | Không đổi retention của cả logstore để xóa một record tùy tiện |
| R27 | DataWorks export OSS tmp có chứa subject | Được ghi trong inventory và xử lý |
| R28 | Tair cache chưa invalidated | Case không đủ xác minh phục vụ ứng dụng |
| R29 | External vendor chưa xác nhận | Status `PENDING_VENDOR_ACK` |
| R30 | User chưa xác minh danh tính | Không cho phép data deletion |
| R31 | Hold phát sinh sau khi plan đã được duyệt | Recheck ngay trước execution, tạm dừng |
| R32 | Deletion job retry sau timeout | Không duplicate destructive actions ngoài manifest |
| R33 | Actual match count vượt dự toán nhiều lần | Automatic block và approval mới |
| R34 | SQL DELETE tác động cả tenant do sai predicate | Guardrails ngăn delete theo prefix/tenant rộng |
| R35 | KMS CMK đang mã hóa nhiều datasets | Không schedule key deletion để xử lý một subject |
| R36 | Khóa KMS bị Pending Deletion ngoài change | Alert và điều tra dependencies |
| R37 | Backup restored từ trước erasure | Apply deletion ledger trước khi serving |
| R38 | WORM protected audit evidence có PII gốc | Bị phát hiện data minimization violation |
| R39 | Dữ liệu đích không còn nhưng evidence thiếu | Case `VERIFICATION_PENDING`, không tự đóng |
| R40 | Retention rule chỉnh rồi Git revert | Không khẳng định bytes đã purge được phục hồi |

**Bằng chứng nghiệm thu:** có policy version, case ID, approval IDs, timestamp UTC, target resources/Regions, WORM/hold state, API/job request IDs, version inventory, backup schedule, actual verification outcome, pending reasons, billing impact và danh sách exceptions. Không chỉ dựa vào `status=SUCCESS` của một orchestration job.

## 34. Troubleshooting: nhận diện đúng lỗi của lifecycle và erasure

| Triệu chứng | Nguyên nhân có thể | Điều tra |
| --- | --- | --- |
| OSS object chưa chuyển IA dù đã đủ ngày | Lifecycle rule chưa load, scope tag/prefix sai, transition path không hợp lệ | Rule status, last modified, tags, docs lifecycle |
| OSS object không biến mất đúng 00:00 | Lifecycle là asynchronous | Kiểm lịch thực thi và policy effective date |
| OSS `403 AccessDenied` khi liệt kê versions | RAM thiếu quyền đối với versions/listing | IAM scope, resource ARN, executor role |
| OSS `409 FileImmutable` | WORM retention chưa hết | Policy ID, retain-until, legal hold |
| `HEAD 404` nhưng storage vẫn tính phí | Delete marker và historical versions còn | ListObjectVersions, noncurrent bytes |
| Dữ liệu destination CRR vẫn còn | Deletion replication rule/lag/WORM khác source | Destination inventory, CRR policy |
| IA/Cold bill chưa giảm sau xóa | Minimum duration/early deletion charge, versions | Billing details, class transition date |
| Object không đọc được sau transition | Cold/Deep Cold cần restore | Retrieval class/RTO/restore state |
| RDS row bị xóa nhưng sau restore xuất hiện lại | Snapshot trước deletion còn | Restore quarantine, deletion replay ledger |
| RDS đã release nhưng vẫn tính phí backup | Backup retention Latest/All sau release | Deleted Instance Backups, policy và owner |
| Cloud Backup vault không thể xóa | Immutable retention/backup chain còn hiệu lực | Vault type/policy/chain |
| MaxCompute `ds` cũ không bị reclaim | Partition vừa bị backfill, LastModifiedTime mới | Partition metadata, DataWorks jobs |
| Tablestore data không đọc được nhưng bytes còn báo storage | TTL expired trước async GC | TTL/version config, async reclaim metrics |
| SLS logs không xóa theo customer ID | SLS không có per-record delete | Logstore retention, privacy review |
| Deletion API success nhưng customer vẫn thấy data | Tair cache, read replica, index, BI extract | End-to-end read paths và lineage |
| Deletion workflow stuck | Hold review, approvals, backend retry, wrong Region | Case state, manifest, queue/dead-letter |
| Erasure target count khác estimate | Discovery thiếu versions/exports, filter quá rộng | Stop execution, re-review scope |
| KMS decryption lỗi sau key schedule | CMK Pending Deletion | Key association, owner approval, urgent security review |
| Audit không xác minh được | Evidence chỉ có log text, thiếu request IDs/versions | Append evidence ledger và independent readback |

### 34.1. Runbook khi thấy dữ liệu “đã xóa” xuất hiện lại

1. Xác nhận **đường truy cập**: API app, RDS replica, Tair, OSS previous version, Hologres/MaxCompute, BI cache hay hệ thống đối tác?
2. Thu `case_id`, identifier nội bộ, thời gian xuất hiện, request trace và môi trường, nhưng **không in dữ liệu cá nhân gốc vào ticket**.
3. Giới hạn access/serving của bản sao đang lộ (theo policy, không phá chứng cứ).
4. Xem deletion manifest: target có trong danh sách hay chưa, trạng thái từng bước, phiên bản/Region nào thiếu.
5. Kiểm **backup restore/backfill/CDC replay** đã tái tạo record từ nguồn cũ không.
6. Kiểm **OSS delete marker** và previous versions, CRR destination; không tự xóa marker nếu có nguy cơ khôi phục old version.
7. Kiểm legal hold/WORM: nếu đang bảo lưu hợp lệ, để trạng thái deferred và điều chỉnh exposure theo quyết định legal.
8. Nếu đủ điều kiện xóa, chạy **đúng approved target handler**, có bounded retry và readback; không đổi global retention rules của bucket hoặc database.
9. Kiểm các đường phục vụ, audit outcome và cập nhật data map/deletion replay ledger.
10. Nếu sự cố làm lộ PII, kích hoạt **security/privacy incident procedure** theo policy và nghĩa vụ thông báo áp dụng.

### 34.2. Runbook khi policy lỡ áp dụng xóa quá rộng

**Không áp thêm thao tác destructive để “sửa”**. Dừng pipeline/lifecycle rule tương ứng theo thẩm quyền nếu có thể; cô lập tác vụ, thu config snapshots, ChangeTrail/ActionTrail events, list affected objects/versions và đánh giá restore sources còn hợp lệ. Nếu object/partition đã bị purge và không có backup hợp lệ, có thể **không thể khôi phục**. Không hứa data recovery khi chưa được provider xác nhận. Báo data owner/legal/SRE và đánh giá cả data loss lẫn ảnh hưởng tuân thủ.

### 34.3. Runbook khi WORM chặn xóa

`409 FileImmutable` có thể là **đúng chức năng bảo vệ**, không phải lỗi cấu hình cần tắt. Xác nhận BucketWorm/ObjectWorm, `retain_until`, legal basis, policy version và data class. Cập nhật case deferred, hạn chế serving khi hợp lệ, đặt lịch review sau retention, và không thử rotate/delete KMS key hoặc dùng account root để vượt qua.

## 35. Operational metrics và SLO cho hủy dữ liệu

| KPI | Định nghĩa | Điều không được hiểu sai |
| --- | --- | --- |
| Eligible-case time-to-complete | Thời gian từ approval đến xác minh đủ các active/derived targets | Không tính deferred WORM như lỗi kỹ thuật |
| Cases overdue | Yêu cầu vượt hạn xử lý pháp lý/SLA theo policy | Phải tách blocked/awaiting vendor |
| Inventory coverage | Tỷ lệ datasets có owner/policy/locations đầy đủ | Auto lineage không bằng 100% discovery |
| Verified-target fraction | Số targets verified / targets eligible | Không phải toàn bộ cloud physical copies |
| Backup expiry backlog | Số cases chờ backup chain retention hết hạn | Không xóa backup trái RPO để làm đẹp KPI |
| WORM conflict rate | Yêu cầu erasure liên quan objects immutable | Dùng để cải thiện bucket segmentation |
| Restore replay success | Tỷ lệ restore drills áp ledger và không phục hồi dữ liệu đã xóa | Cần test, không chỉ viết runbook |
| Policy drift | Resource retention config lệch approved version | Cần audit/alert |
| Archived data restore p95 | Thời gian trả dữ liệu từ Cold/Deep Cold | Ảnh hưởng legal discovery RTO |
| Lifecycle cost per TB-month | Tổng storage/versions/retrieval/operations | Không chỉ giá Standard/Deep Cold |

**Mục tiêu định lượng** do legal, privacy, security và platform owner xác định dựa trên luật/nghĩa vụ hợp đồng. Không đặt “100% xóa mọi byte trong 1 giờ” khi dịch vụ có WORM, backups hay lifecycle asynchronous không cho phép.

## 36. Case study: nền tảng bán lẻ giữ chứng từ 7 năm và xóa dữ liệu marketing

**Bối cảnh giả định:** công ty bán hàng có ba mục đích lưu trữ khác nhau:

1. **Hồ sơ tài chính/hóa đơn** phải giữ nhiều năm theo retention register đã được legal review.
2. **Dữ liệu marketing và hành vi** chỉ cần giữ trong thời gian mục đích còn hiệu lực và theo chính sách đã duyệt.
3. **Backup vận hành** phải đáp ứng RPO/RTO, nhưng không được dùng như kho lưu trữ kinh doanh vĩnh viễn.

Tài nguyên:

| Dữ liệu | Nguồn và bản sao | Nhu cầu truy xuất |
| --- | --- | --- |
| Orders/transactions | RDS MySQL primary, replicas, backup/PITR | Transactional, restore |
| Invoice PDFs | OSS chứng từ bucket, CRR destination | Rare audit/legal discovery |
| Customer profile/avatar | RDS + OSS versioned objects + Tair cache | App active, personalized service |
| Clickstream/campaign events | Tablestore + MaxCompute/Hologres | Analytics, short/medium retention |
| Security/audit logs | SLS + một số OSS archive logs | Tra cứu incident, có policy riêng |
| Disaster recovery | RDS/OSS/Cloud Backup snapshots | Restore theo RPO/RTO |

### 36.1. Thiết kế storage tiers

Đối với **invoice PDFs**:

~~~text
Invoice finalized
   → OSS bucket theo retention domain, encryption, access policy
   → WORM retention đúng thời hạn được legal xác nhận
   → Lifecycle transition qua IA/Archive/Cold theo retrieval SLA
   → Khi không còn hold và retain-until đã qua:
       approved purge / version-aware cleanup / CRR verification
   → Deletion evidence retained theo policy riêng
~~~

Với invoice, WORM **giữ bytes bất biến** trong thời gian bắt buộc; lifecycle chỉ thay storage class nếu được hỗ trợ và không phá retention. Không cho ứng dụng trực tiếp đặt ngày retain-until theo input HTTP hoặc tự gỡ giữ bằng root credentials.

Đối với **marketing clickstream**:

~~~text
Event ingest → Tablestore raw with controlled TTL
             → DataWorks → MaxCompute DWD/DWS (lifecycle + policy clock)
             → Analytics aggregate without unnecessary PII
             → Approved delete after policy expiry
~~~

Nếu nguồn Tablestore giữ 90 ngày nhưng MaxCompute DWD được backfill và giữ 365 ngày, data inventory phải ghi rõ; không mặc định xóa Tablestore làm dữ liệu đã biến mất khỏi analytics.

### 36.2. Erasure request với customer ID

Khách hàng `opaque-user-42` đóng tài khoản. Legal decision:

- **Profile/avatar/marketing identifiers** đủ điều kiện xóa.
- **Invoice/order evidence** có retention obligation, phải giữ và hạn chế sử dụng.
- **Security incident logs** giữ riêng nếu có nghĩa vụ bảo lưu.
- **Backup snapshots** trong kỳ khôi phục 30 ngày, phải có deletion replay khi restore.

Workflow:

~~~mermaid
flowchart TB
    REQ["Verified erasure case"] --> SPLIT{"Data class"}
    SPLIT -->|Profile/marketing| ACTIVE["RDS profile + Tair + OSS avatar versions"]
    SPLIT -->|Derived analytics| DERIVED["Tablestore + MaxCompute + Hologres"]
    SPLIT -->|Invoice/evidence| WORM["OSS WORM retained, access restricted"]
    SPLIT -->|Backups| BACK["Retention schedule + restore replay ledger"]
    ACTIVE --> V["Independent verification"]
    DERIVED --> V
    WORM --> P["Deferred with retain-until"]
    BACK --> P
    V --> REPORT["Evidence report with partial/pending status"]
    P --> REPORT
~~~

### 36.3. Các quyết định dễ sai

| Quyết định | Sai | Đúng |
| --- | --- | --- |
| Xóa account khỏi RDS | Tuyên bố mọi dữ liệu đã biến mất | Xử lý copies/derived data và backups |
| Hủy invoice | Cố bypass BucketWorm vì có erasure request | Giữ trong thời hạn hợp lệ, hạn chế truy cập |
| Xóa avatar OSS | `DeleteObject` một lần rồi đóng case | List tất cả versions/CRR destination |
| Xóa analytics | Drop toàn bộ bảng DWS chứa dữ liệu nhiều users | Rebuild/redact affected data theo approval |
| Giảm SLS retention | Rút toàn Logstore vì một user | Tách dữ liệu, giảm ingest PII, xử lý theo policy |
| Giảm backup | Bỏ PITR 30 ngày để “xóa ngay” | Theo retention/DR policy, restore replay |
| Xóa KMS key | Schedule deletion CMK chung | Không dùng crypto-erasure khi key shared |
| Lưu evidence | Copy nguyên PII vào ticket | Manifest/evidence tối thiểu, đủ audit |

### 36.4. Nghiệm thu

Một case không được tuyên bố `VERIFIED_COMPLETE` nếu:

- OSS previous versions hoặc CRR destination còn ngoài retention exception.
- MaxCompute/Hologres query hoặc Tair vẫn trả dữ liệu đã đủ điều kiện xóa.
- Deletion replay ledger chưa được liên kết với runbook restore.
- Evidence không có approvals/policy version/request IDs/verification results.
- Đang còn WORM/legal hold/backup pending mà không được ghi ngoại lệ.

Ngược lại, có thể báo **“đã xóa dữ liệu active thuộc scope đủ điều kiện, các records bắt buộc lưu giữ còn bị hạn chế truy cập cho tới ngày X”**, nếu pháp chế phê duyệt nội dung báo cáo.

### 36.5. Kế hoạch phục hồi sau thảm họa

Giả sử 20 ngày sau erasure, RDS primary gặp sự cố và nhóm DBA restore snapshot 25 ngày trước. Snapshot có thể chứa hồ sơ đã xóa. Vì vậy phục hồi phải:

1. Restore vào **quarantine network/environment**.
2. Reconcile các deletion ledger entries tính từ snapshot timestamp đến hiện tại.
3. Thực thi các replay deletions được phê duyệt, đảm bảo business data retention exceptions.
4. Kiểm RDS active rows, cache rebuild, CDC replay, MaxCompute/Hologres publication path.
5. Chỉ công bố endpoint sau khi kiểm dữ liệu/privacy/QA và owner approval.

**Đây là một phần của RTO thực tế.** Không bỏ bước privacy replay chỉ để rút ngắn phục hồi vài phút.

## 37. Checklist production: thiết kế, triển khai và audit

### 37.1. Policy và ownership

- [ ] Có retention register được data owner, legal/privacy và security phê duyệt.
- [ ] Mọi dataset có **policy ID/version**, data class, Region, retention start event, expiry semantics và owner.
- [ ] Có tối thiểu các trạng thái **active**, **archived**, **blocked/held**, **eligible**, **purging**, **verified**, **backup pending**.
- [ ] Có review định kỳ khi luật/hợp đồng/dịch vụ thay đổi; không copy thời hạn pháp lý chung từ bài học.
- [ ] Legal hold registry có owner/scope/expiry/approval và không cho app thường tự tắt.
- [ ] Data inventory bao phủ system-of-record, replica, backup, warehouse, logs, cache, export và vendors.

### 37.2. OSS và object storage

- [ ] Storage class phù hợp **RTO, retrieval fees, minimum billable duration**, không chỉ giá/GB.
- [ ] Lifecycle prefix/tag/size scopes đã dry-run và chống overlap ngoài ý muốn.
- [ ] Đã xác định rõ **last modified clock vs business event clock**.
- [ ] Với versioned buckets, có current/noncurrent expiration policies và version enumeration.
- [ ] Có cảnh báo delete marker cleanup có thể làm old versions xuất hiện lại.
- [ ] BucketWorm/ObjectWorm được chọn đúng điều kiện Region/edition và mutual exclusivity.
- [ ] Locked retention không bị yêu cầu hủy trước retain-until; exceptions được theo dõi.
- [ ] CRR/SRR destinations có policy, data residency, owner, versions và verification riêng.
- [ ] KMS key ownership, encryption scope và dependencies đã được kiểm.

### 37.3. RDS, backups và data platforms

- [ ] RDS backup/PITR đáp ứng RPO/RTO và retention register.
- [ ] Chính sách **backup after release** đã được kiểm trên từng RDS MySQL instance/disk type.
- [ ] Cloud Backup immutable/vault/chain retention đã được ghi trong inventory.
- [ ] Restore drills bao gồm **deletion replay** và privacy verification.
- [ ] MaxCompute lifecycle và business-date retention được đối soát, kể cả partition vừa backfill.
- [ ] Tablestore TTL/maxVersions/secondary-search indexes được kiểm cho data class.
- [ ] SLS Logstore retention không vượt/thiếu policy và không ingest secrets/PII không cần thiết.
- [ ] DataWorks/Hologres/staging exports có policy xóa riêng.
- [ ] ECS/NAS snapshots, local exports và đối tác đã được nhận diện.

### 37.4. Execution, verification và governance

- [ ] Intake có xác minh chủ thể/căn cứ, không cho user giả yêu cầu xóa người khác.
- [ ] Legal hold và eligibility được kiểm **lúc planning và lúc executing**.
- [ ] Có dual approvals, scoped IAM role, dry-run manifest, count threshold và change ticket.
- [ ] Có per-system idempotent handlers, bounded retries và dead-letter queue.
- [ ] Có independent verification trên current/previous versions, replicas và consumers.
- [ ] Evidence ledger chứa tối thiểu request IDs/case ID/policy ID/timestamps/outcomes, không chép raw PII.
- [ ] Case trạng thái deferred/pending được giám sát, không đóng nhầm.
- [ ] Có monitoring/alert policy drift, overdue cases, unexpected key deletion và lifecycle failures.
- [ ] Có FinOps dashboard cho versions, storage classes, retrieval/restore, backups và CRR.
- [ ] Disaster recovery/restoration không đưa dữ liệu đã xóa trở lại phục vụ.

## 38. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý đúng |
| --- | --- | --- |
| “Đã xóa trên API tức là mọi data mất” | Backup/index/CRR còn | Discovery + per-target verification |
| “Archive là delete” | Dữ liệu vẫn tồn tại | Tách lưu giữ và hủy |
| “Deep Cold luôn rẻ nhất” | Retrieval/minimum-duration fees cao | Tính TCO + RTO |
| “Lifecycle xóa đúng 00:00:00” | Async execution | Buffer/monitoring và deadline semantics |
| “OSS lifecycle dựa vào invoice finalized date” | Thường tính theo object metadata | Business-date policy nếu cần |
| “Prefix `*.json` là wildcard” | Rule không match như mong đợi | Dùng literal prefix/tag |
| “Versioning = data đã xóa hoàn toàn” | Noncurrent versions còn | Enumerate + expire prior versions |
| “HEAD 404 chứng minh purge” | Delete marker che versions | ListObjectVersions |
| “Xóa marker là dọn dẹp an toàn” | Previous version có thể hiện lại | Kiểm version order trước |
| “Bật CRR thì delete luôn đồng bộ” | Rule/versioning/WORM khác nhau | Verify destination |
| “Bật WORM thì không cần backup” | Chống xóa không thay restore/PITR | Kết hợp backup/DR |
| “Có quyền root thì xóa được WORM” | Locked retention không cho phép | Tôn trọng retain-until |
| “ObjectWorm có mọi Region/account” | Feature invitation-only/hỗ trợ có điều kiện | Kiểm docs/Console/support |
| “Legal hold là một tag do app bật/tắt” | Không phản ánh thẩm quyền pháp lý | Legal hold registry/approval |
| “Một request xóa một user nên có thể rút SLS retention toàn Logstore” | Mất evidence của người khác | Chính sách logstore và privacy review |
| “RDS DELETE sẽ xóa cả backups” | PITR có thể khôi phục row cũ | Backup expiry + restore replay |
| “RDS release là không còn backup bill” | Retained Latest/All còn | Kiểm deleted-instance backups |
| “Cloud Backup có thể xóa mọi vault tùy lúc” | WORM/backup chain chặn | Check retention/chain và owner |
| “MaxCompute `LIFECYCLE 90` là 90 ngày từ `ds`” | Backfill làm reset clock | Phân biệt LastModifiedTime |
| “Tablestore TTL lập tức xóa vật lý” | Async deletion | Report unreadable vs purged |
| “Cache hết TTL nghĩa data được xóa trên tất cả hệ thống” | Source/backup/analytics còn | Xóa theo data map |
| “Xóa KMS key chung để quên một user” | Làm hỏng dữ liệu người khác | Per-target scoped deletion |
| “Git revert cứu object đã purge” | Permanent operations không rollback | Preflight/approval/backup |
| “Bản audit phải chứa nguyên record để chứng minh” | Sinh thêm bản sao PII | Evidence tối thiểu có xác minh |
| “Rerun DataWorks chỉ phục hồi data cần thiết” | Có thể tái tạo record đã xóa | Apply deletion ledger/reconcile |

## 39. Câu hỏi tự kiểm tra

**1. Retention và archival khác nhau thế nào?** Retention là chính sách/nghĩa vụ giữ trong một thời hạn; archival chỉ chuyển dữ liệu sang mô hình lưu trữ ít truy cập hơn.

**2. Xóa một object ở OSS bucket bật versioning và nhận HTTP success có chứng minh purge không?** Không; xóa key không có versionId thường tạo delete marker, các versions cũ vẫn còn.

**3. `HEAD 404` có đủ xác nhận erasure đối với OSS versioned object không?** Không. Phải kiểm các noncurrent versions, delete markers, CRR destinations và bảo lưu.

**4. Vì sao xóa delete marker có thể làm lộ lại file cũ?** Previous version còn lại có thể trở thành current và được truy xuất bằng key thông thường.

**5. OSS lifecycle có chạy chính xác vào phút object đạt 90 ngày không?** Không; service nạp và chạy rule bất đồng bộ theo lịch.

**6. Storage classes nào cần restore trước khi đọc?** Cold Archive và Deep Cold Archive trong mô hình phổ biến; Archive có khả năng truy cập/restore tùy class/feature.

**7. Minimum billable duration của IA/Archive/Cold khác retention pháp lý thế nào?** Một bên là **điều kiện tính phí**, một bên là **nghĩa vụ/retention policy**.

**8. Có thể xóa BucketWorm policy đã locked trước khi hết hạn không?** Không theo tính năng bảo vệ; không được tìm cách bypass.

**9. BucketWorm và ObjectWorm có cùng bật trong một bucket được không?** Không. ObjectWorm còn có điều kiện invitation-only/Region theo docs 2026.

**10. Legal hold và WORM có giống nhau không?** Không. Legal hold là quyết định pháp lý/quản trị; WORM là enforcement kỹ thuật.

**11. Nếu object đã đến hạn lifecycle nhưng WORM vẫn còn hiệu lực, kết quả nào được kỳ vọng?** Deletion bị chặn/deferred cho tới khi hết thời hạn bảo vệ hợp lệ.

**12. Cross-region replication có bảo đảm xóa source thì destination cũng xóa không?** Không mặc định; phụ thuộc replication policy, versioning, delete marker và WORM.

**13. Vì sao xóa RDS row không đồng nghĩa xóa backup?** Backup/PITR chứa snapshots/logs lịch sử và có retention độc lập.

**14. Khi restore backup từ trước ngày erasure, cần làm gì?** Restore trong môi trường cách ly và replay deletion ledger trước khi đưa trở lại serving.

**15. RDS instance released còn backup và tính phí không?** Có thể. Với một số MySQL cloud-disk instances policy after-release mặc định Latest, cần kiểm Backups for Deleted Instances.

**16. Cloud Backup immutable vault có thể bị xóa ngay bởi admin không?** Không khi retention/immutability đang có hiệu lực theo feature.

**17. MaxCompute `LIFECYCLE 90` nghĩa là giữ dữ liệu từ event `ds` 90 ngày phải không?** Không; dựa vào `LastModifiedTime` của table/partition, và backfill có thể cập nhật clock.

**18. Tablestore TTL dựa vào timestamp nào?** Timestamp phiên bản của thuộc tính, không nhất thiết business event date.

**19. Tablestore TTL hết hạn có đồng nghĩa bytes đã bị xóa vật lý cùng lúc không?** Không; expired data trở nên unreadable và được cleanup bất đồng bộ.

**20. SLS có hỗ trợ xóa trực tiếp một log record bất kỳ không?** Tài liệu 2026 nêu không; logs hết hạn theo Logstore retention.

**21. Vì sao không nên dùng KMS key deletion để xóa dữ liệu một user trong shared bucket?** Vì key có thể còn bảo vệ dữ liệu của nhiều users và services; deletion gây mất giải mã hàng loạt.

**22. Khi nào được coi case hoàn tất?** Khi mọi target **eligible** đã được xác minh và các pending/legal exceptions được xử lý/ghi minh bạch theo định nghĩa closeout được phê duyệt.

**23. Tại sao retention clock phải được định nghĩa theo nghiệp vụ?** Các service như OSS/MaxCompute tính từ last modified, có thể lệch ngày hợp đồng/sự kiện.

**24. Điều gì xảy ra nếu OSS lifecycle rule xóa object sau 10 ngày nhưng object vừa chuyển Cold Archive?** Có thể chịu early deletion fees vì minimum storage duration, và còn phải xét WORM.

**25. Có thể xem ActionTrail event “deletion accepted” là chứng cứ đã hủy mọi physical copies không?** Không; phải đọc lại target/copies và báo giới hạn chứng cứ.

**26. Vì sao legal hold cần được kiểm lại ngay trước xóa?** Vì hold hoặc policy có thể thay đổi trong lúc manifest đang chờ phê duyệt.

**27. Deletion manifest có những trường nào?** Case ID, policy version, resource scope, owner, legal hold, expected impact, approvals, action/verification và trạng thái.

**28. Dual approval giúp gì?** Tách người xác nhận tính hợp lệ/phạm vi với người thực thi hành động phá hủy, giảm rủi ro sai hoặc lạm dụng.

**29. Vì sao một deletion job cần idempotency?** Timeouts/retries có thể chạy lại; không được biến retries thành xóa thêm dữ liệu ngoài scope hoặc đóng case sai.

**30. Tại sao backup retention và erasure cần được lập kế hoạch chung?** Retention để phục hồi có thể giữ thông tin cũ, nhưng privacy deletion yêu cầu không tái xuất hiện dữ liệu khi restore.

**31. Dữ liệu đã mất khỏi system-of-record nhưng Hologres vẫn phục vụ là lỗi gì?** Thiếu downstream erasure/mart rebuild/cache invalidation trong data inventory.

**32. Khi nào có thể dùng OSS WORM evidence ledger?** Khi cần chống sửa audit record và đã thiết kế retention/PII tối thiểu; tránh biến ledger thành kho dữ liệu gốc mới.

**33. Chọn Cold hay Deep Cold nên dựa vào đâu?** TCO, số lần retrieval, retrieval time/RTO, size, min duration, Region/support và nghĩa vụ pháp lý.

**34. Vì sao không nên gộp mọi records khác retention class trong một object lớn?** Một record cần giữ hoặc xóa riêng có thể bắt phải giữ/xóa/viết lại toàn object, làm phức tạp compliance.

**35. Cần làm gì nếu `FileImmutable` xuất hiện?** Kiểm WORM/retain-until và legal hold; hoãn hoặc xử lý theo phê duyệt, không bypass.

**36. Khi một erasure case còn backup pending, status phù hợp là gì?** `PENDING_BACKUP_EXPIRY` hoặc closeout với exceptions được mô tả rõ, không tuyên bố all copies destroyed.

**37. Một policy-as-code có thể bị đảo bằng Git revert sau khi lifecycle đã xóa bytes không?** Không; revert cấu hình không khôi phục dữ liệu đã purge.

**38. Khi việc lưu trữ dài hạn gây phí bất thường, nên xem gì trước?** Previous versions, storage class transitions, early deletion/retrieval, backups retained after instance release, replication copies và abandoned exports.

**39. Ai phải phê duyệt retention duration?** Data owner và legal/privacy/compliance owner theo quy trình; đội kỹ thuật chỉ hiện thực và xác minh chính sách.

**40. Một báo cáo “đã xóa” đúng có gì?** Scope, các hệ thống đã kiểm, kết quả per-target, approved exceptions, backup expiry, thời gian, request IDs và giới hạn xác minh.

## 40. Tài liệu Alibaba Cloud chính thức

Các liên kết bên dưới được đối chiếu với tài liệu Alibaba Cloud cập nhật trong **năm 2026**. Những ngày giữ mẫu trong bài là dữ liệu giả. Trước khi thao tác trên production, kiểm **Region, product edition, API version, data residency, WORM state, billing method, IAM permissions** và yêu cầu pháp lý hiện hành:

1. [OSS – Storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/overview-53) – Standard/IA/Archive/Cold/Deep Cold, minimum billable duration, restore/retrieval.
2. [OSS – Lifecycle overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/) – scope, actions, rule loading và asynchronous scheduling; cập nhật 21/10/2026.
3. [OSS – Lifecycle based on last modified time](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle-rules-based-on-the-last-modified-time) – prefix, tag, overlapping rules, noncurrent expiration.
4. [OSS – Lifecycle configuration elements](https://www.alibabacloud.com/help/en/oss/user-guide/configuration-elements) – XML/API fields, transitions/expiration/versioning.
5. [OSS – Lifecycle and object version management](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions) – current expiration và noncurrent version cleanup.
6. [OSS – Manage objects in a versioned bucket](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket) – delete by version ID, permanent deletion và restore.
7. [OSS – Delete marker](https://www.alibabacloud.com/help/en/oss/user-guide/delete-marker) – tại sao marker tạo 404 và xóa marker có thể hồi sinh previous version.
8. [OSS – Versioning overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/) – Disabled/Enabled/Suspended và phí mỗi version.
9. [OSS – BucketWorm retention policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-retention-policies) – lock, retain-until và immutable data; cập nhật 08/10/2026.
10. [OSS – ObjectWorm retention policy](https://www.alibabacloud.com/help/en/oss/user-guide/object-level-retention-policy-object-worm) – retention theo object, invitation-only/Region restrictions; cập nhật 21/09/2026.
11. [OSS – Replication troubleshooting](https://www.alibabacloud.com/help/en/oss/user-guide/data-replication-troubleshooting) – deletion propagation phụ thuộc versioning/policy/WORM.
12. [OSS – Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview) – versioning, replication và backup-like features.
13. [RDS MySQL – Full backups and log backups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup) – backup retention, PITR và period settings.
14. [RDS MySQL – Backups of released instances](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-backup-retention-policies-for-released-instances) – Latest/All/Do Not Retain, billing; cập nhật 28/10/2026.
15. [RDS MySQL – Release and unsubscribe](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/release-or-unsubscribe-from-an-instance) – recycle bin, backup after release và data retention.
16. [RDS MySQL – Long-term backup retention](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/retain-the-backup-files-of-an-apsaradb-rds-for-mysql-instance-for-a-long-period-of-time) – các phương án giữ backup lâu dài.
17. [Cloud Backup – Manage backup vaults](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-storage-vaults) – vault policies, retention, backup chain và immutability.
18. [Cloud Backup – Immutable backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/immutable-backup) – WORM vault/retention và hành vi không thể tắt.
19. [MaxCompute – Lifecycle](https://www.alibabacloud.com/help/en/maxcompute/user-guide/lifecycle) – LastModifiedTime của table/partition, asynchronous reclaim.
20. [MaxCompute – Manage lifecycle](https://www.alibabacloud.com/help/en/maxcompute/lifecycle-management-operations) – lifecycle table-level, reclaim và recycle window.
21. [Tablestore – Data versions and TTL](https://www.alibabacloud.com/help/en/tablestore/table-store-service/data-versions-and-ttl) – attribute version timestamp, TTL, async deletion.
22. [Tablestore – TableOptions](https://www.alibabacloud.com/help/en/tablestore/developer-reference/tableoptions) – `time_to_live`, `max_versions`, version offset.
23. [SLS – How to delete logs](https://www.alibabacloud.com/help/en/sls/how-do-i-delete-logs) – retention-based deletion và giới hạn per-log deletion.
24. [SLS – Manage Logstores](https://www.alibabacloud.com/help/en/sls/manage-a-logstore) – Logstore retention days/permanent storage.
25. [DataWorks – Data Map Overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-map/) – metadata, lineage, ownership và edition limitations.
26. [KMS – Manage keys](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-keys-2) – deletion protection, scheduled deletion, key dependency risk.
27. [KMS – Key management FAQs](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/key-management-faq) – key deletion waiting period và service-managed keys.
28. [OSS – Bucket overview](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-overview) – storage classes, redundancy và storage constraints.

### Kết luận

**Lưu trữ dài hạn và hủy dữ liệu theo chính sách không phải hai nút “Archive” và “Delete”.** Đó là một quy trình có thể audit xuyên **OSS versions, WORM, CRR, RDS/PITR, Cloud Backup, MaxCompute, Tablestore, SLS, cache, ETL exports và bản sao bên thứ ba**. Hãy bắt đầu từ **data inventory và retention clock**, chọn storage class theo **RTO/TCO**, khóa dữ liệu khi có nghĩa vụ giữ, rồi thực hiện erasure bằng **hold gate → dual approval → scoped dry-run → idempotent execution → independent verification → evidence**.

Một kiến trúc đúng không chỉ xóa được dữ liệu đã hết nghĩa vụ, mà còn **không xóa sớm dữ liệu phải giữ**, **không làm mất khả năng phục hồi**, **không tái tạo dữ liệu đã xóa từ backup** và **không tuyên bố hoàn tất vượt quá bằng chứng thực tế**.
