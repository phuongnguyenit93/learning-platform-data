# Quản lý quyền truy cập và thời hạn lưu dữ liệu cách ly

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **vì sao quarantine/DLQ là vùng dữ liệu có rủi ro**, không phải kho lưu trữ không giới hạn hoặc bảng lỗi ai cũng được xem.
2. Xác định **chủ thể, hành động, tài nguyên, mục đích sử dụng, tenant, mức độ nhạy cảm, trạng thái dữ liệu, thời hạn và căn cứ phê duyệt** trong một quyết định truy cập.
3. Thiết kế kiểm soát **least privilege, deny by default, RBAC kết hợp ABAC, separation of duties, just-in-time access, break-glass có giám sát** và quyền của service accounts.
4. Phân biệt **truy cập metadata đã che**, **đọc payload gốc**, **tải/xuất bản sao**, **sửa annotation**, **replay**, **đánh dấu chính sách giữ lại** và **duyệt/xóa**; không gộp vào một quyền “admin”.
5. Thiết lập thời hạn lưu theo **data classification, mục đích và policy version**, chỉ rõ mốc bắt đầu tính hạn, giới hạn tối đa và retention exception/hold được phê duyệt.
6. Phân biệt **đã quá hạn**, **đã khóa truy cập**, **đang chờ xóa**, **xóa từng thành phần**, **xóa hoàn tất có chứng cứ** và **không thể xác minh xóa**.
7. Dùng **PostgreSQL** tạo schema cho metadata quarantine, access policy/assignment, legal hold, purge work items và audit events; viết truy vấn quyết định quyền, lấy dữ liệu trong hạn và quét bản ghi cần xóa.
8. Dùng **Java 17+** xây policy evaluator có đồng hồ được truyền vào, kiểm tenant/role/scope/purpose/expiry/hold/replay/receipt, bảo đảm fail closed.
9. Thiết kế pipeline xóa qua **PostgreSQL, object storage, DLQ, search index, cache, backup và downstream exports**, tính đến race conditions, retries, idempotency và bằng chứng thao tác.
10. Giám sát các SLI về dữ liệu quá hạn, quyền truy cập, holds, purge backlog và evidence integrity; viết test và runbook xử lý sự cố tuân thủ chính sách.

**Bối cảnh:** Bài độc lập thuộc chương **Quản trị chất lượng**, module **DATA_QUALITY**. Module đánh giá chất lượng dữ liệu theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, sử dụng data profiling, quy tắc/chỉ số, xử lý bản ghi lỗi, quan sát pipeline và thực hành SQL/Java. Dữ liệu cách ly là **một phần của hệ thống kiểm soát chất lượng**: khi bản ghi bị phát hiện sai hoặc chưa thể đánh giá, hệ thống cần giữ đủ chứng cứ để điều tra và sửa lỗi **nhưng phải hạn chế truy cập và xóa đúng hạn theo chính sách có thẩm quyền**.

> **Nguyên tắc cốt lõi:** “Dữ liệu lỗi” không phải “dữ liệu vô chủ”. Đưa bản ghi vào quarantine **không thay đổi chủ sở hữu dữ liệu, phân loại nhạy cảm, mục đích được phép sử dụng hay nghĩa vụ xóa**. Việc cần chứng cứ để debug không tự trao quyền đọc raw PII, và việc có legal hold không tự trao quyền replay/export.

**Giả định pháp lý:** Thời hạn **7 và 14 ngày** trong ví dụ bên dưới là **con số học thuật giả lập**, không phải thời hạn pháp luật áp dụng cho một quốc gia/ngành cụ thể. Hệ thống thực phải lấy thời hạn lưu và ngoại lệ từ **chính sách, hợp đồng, yêu cầu pháp lý và lịch xóa đã được bộ phận có thẩm quyền phê duyệt**; không tự chọn TTL từ bài học.

## 1. Quarantine chứa gì và vì sao cần quản trị riêng?

Một nền tảng ingest dữ liệu đơn hàng có thể đưa bản ghi vào quarantine do:

- Sai định dạng, parse exception hoặc trường bắt buộc trống.
- Không hợp lệ so với business rule/domain.
- Không nhất quán giữa header/detail hoặc tham chiếu chưa sẵn.
- Trùng khóa, conflicting versions hoặc dữ liệu đến muộn vượt chính sách.
- Sự cố dependency khiến **chưa thể kết luận**, không phải nguồn đã sai.

Quarantine thường chứa **payload gốc, mã lỗi, rule version, evidence, lineage, timestamp, source key và repair history**. Payload có thể có email, số điện thoại, địa chỉ, account identifiers, token, hợp đồng hoặc thông tin giá trị giao dịch. Bản ghi lỗi đôi khi còn **nhạy cảm hơn** bản ghi sạch vì chứa dữ liệu nhập không được chuẩn hóa, stack traces, trường ngoài schema hoặc text tùy ý.

### 1.1. Bốn lớp dữ liệu không nên có cùng quyền

| Lớp | Ví dụ | Ai nên được xem? | Vì sao |
| --- | --- | --- | --- |
| **Aggregate metrics** | `invalid_rate`, số bản ghi pending/expired theo source | Data quality monitors, owners được phê duyệt | Không cần raw payload |
| **Sanitized metadata** | Quarantine ID, reason code, classification, owner, age, status | Investigator trong đúng tenant/case | Điều phối và triage |
| **Restricted evidence** | Field path, redacted values, object version/digest, safe excerpts | Người có nhiệm vụ điều tra đúng scope | Xác minh rule/root cause |
| **Raw sensitive payload** | JSON chứa PII, original bytes, file row | Người có quyền rất hẹp và mục đích rõ | Dùng khi metadata/redaction không đủ |

Tải raw payload về laptop hay gửi qua chat không “nhẹ” hơn xem trong console: đó là **tạo bản sao mới** với retention, kiểm soát và rủi ro riêng.

### 1.2. Không xem mọi quarantine item là “nguồn sai”

Các outcome nên phân biệt:

```text
CONFIRMED_SOURCE_INVALID
PARSER_ERROR
MAPPING_ERROR
CONFLICTING_SOURCE_VERSIONS
REFERENCE_NOT_READY
EVALUATION_ERROR
REVIEW_REQUIRED
NOT_EVALUATED
```

Một `REFERENCE_NOT_READY` có thể được khắc phục khi bản tham chiếu đến, **không đòi hỏi sửa dữ liệu của khách hàng**. Dù thuộc loại nào, payload vẫn chịu cùng các nguyên tắc **phân quyền, mục đích, lưu có hạn và xóa**.

### 1.3. Quarantine là vùng kiểm soát, không là archive mặc định

```mermaid
flowchart LR
    A["Ingestion / source capture"] --> B["DQ checks / parser / references"]
    B -->|"Conclusive PASS"| C["Approved downstream publish"]
    B -->|"FAIL or unready"| D["Quarantine metadata + restricted raw reference"]
    D --> E["Authorized investigation and remediation"]
    E -->|"Approved replay before expiry"| B
    D -->|"Expiry, no valid hold"| F["Access blocked + purge queue"]
    F --> G["Object/cache/index deletion and receipts"]
    G --> H["Minimal non-sensitive audit tombstone"]
```

Quarantine có thể giữ **reference** trỏ tới raw source thay vì tạo bản sao bytes, nếu source có quyền/retention tương thích và dữ liệu vẫn truy hồi an toàn; nhưng reference không giải quyết được quyền truy cập nếu object gốc cho phép đọc quá rộng.

## 2. Tình huống xuyên suốt và chính sách minh họa

Giả sử platform nhận đơn hàng của hai tenants **TENANT-A** và **TENANT-B**, dùng phân loại:

- `HIGH`: payload chứa PII nhạy cảm theo mô hình giả lập; **TTL 7 ngày từ `quarantined_at`**.
- `INTERNAL`: payload nghiệp vụ không chứa trường nhạy cảm theo classification đã duyệt; **TTL 14 ngày từ `quarantined_at`**.

Một tenant có thể có nhiều datasets; **tenant boundary không bao hàm quyền đọc toàn dataset**. Người điều tra phải được phân công đúng case, đúng mục đích và quyền cần thiết. `hold` nếu có chỉ tạm ngưng purge trong phạm vi được phê duyệt, **không mở thêm quyền đọc**.

### 2.1. Sáu bản ghi mô phỏng

Lấy thời điểm đánh giá cố định:

```text
as_of = 2026-12-10T12:00:00Z
Policy HIGH 7 days; INTERNAL 14 days
```

| ID | Tenant | Classification | Quarantined at UTC | Retain until UTC | State | Hold | Quyết định ở as-of |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Q-001** | A | HIGH | 01/12 10:00 | 08/12 10:00 | QUARANTINED | Không | **Hết hạn, đủ điều kiện đưa vào purge** |
| **Q-002** | A | HIGH | 01/12 11:00 | 08/12 11:00 | QUARANTINED | **Active** | **Quá TTL nhưng được giữ vì hold** |
| **Q-003** | B | INTERNAL | 08/12 10:00 | 22/12 10:00 | QUARANTINED | Không | Còn hạn, quyền thuộc tenant B |
| **Q-004** | A | INTERNAL | 06/12 12:00 | 20/12 12:00 | QUARANTINED | Không | Còn hạn, có thể điều tra/replay nếu được duyệt |
| **Q-005** | A | HIGH | 01/12 12:00 | 08/12 12:00 | PURGE_PENDING | Không | Đã khóa đọc; **chưa có đủ receipts xóa** |
| **Q-006** | A | HIGH | 01/12 13:00 | 08/12 13:00 | PURGED | Không | Đã ghi nhận hoàn tất purge trong fixture |

Ở thời điểm này có thể ghi:

```text
Quarantine items in example inventory:               6
Payload-active (QUARANTINED) items:                   4
Expired, no hold, still QUARANTINED (Q-001):          1
Expired, active approved hold (Q-002):               1
In retention, available only after authorization:    2
PURGE_PENDING and not yet verified erased (Q-005):    1
PURGED with evidence record (Q-006):                 1
```

**Không đồng nhất `PURGE_PENDING` với `PURGED`**: Q-005 có thể còn object ở một backend. Từ khi purge bắt đầu, các API đọc/replay thông thường phải bị chặn; chỉ worker xóa tối thiểu hoặc người có thẩm quyền kiểm failure evidence mới được xử lý.

### 2.2. Bốn nhân vật giả lập

| Actor | Vai trò | Tenant/scope | Ví dụ được phép | Giới hạn |
| --- | --- | --- | --- | --- |
| **analyst-a** | DQ investigator | TENANT-A, case Q-004, purpose DQ_REMEDIATION | Metadata, redacted evidence | Không mặc nhiên raw export/replay |
| **resolver-a** | DQ repair operator | TENANT-A, case Q-004, purpose APPROVED_REPLAY | Tạo replay sau approval đúng version | Không tự phê duyệt yêu cầu mình tạo |
| **analyst-b** | DQ investigator | TENANT-B, case Q-003 | Metadata/evidence được che của B | Không được đọc Q-004 của A |
| **purge-svc** | Service principal | Quyền task purge theo partition, không quyền business-read | Nhận task xóa, ghi receipts | Không xem raw payload hoặc dùng token đọc |

Không dùng một account `admin` có thể vừa thay TTL, phê duyệt hold, xem raw, xuất file, replay, xóa và tự xác nhận xóa. Một account kỹ thuật được cấp quyền quá rộng có thể phá cả **privacy** lẫn **chứng cứ incident**.

### 2.3. Những kết quả phải được tách khi trả lời câu hỏi

- **Q-003:** Có thể còn trong hạn nhưng **analyst-a vẫn bị từ chối** vì khác tenant/case.
- **Q-004:** Còn trong hạn và được giao cho analyst-a; có thể **xem metadata** nhưng **tải raw payload** cần entitlement bổ sung.
- **Q-001:** Ngay cả investigator đúng tenant cũng **không được xem payload** sau TTL nếu không có hold hợp lệ.
- **Q-002:** Active hold có thể ngăn purge nhưng **không cấp quyền xem, export hay replay**.
- **Q-005:** Đã vào purge queue, **đừng đánh dấu thành công** khi object store chưa xác nhận xóa.
- **Q-006:** Có deletion receipts/tombstone mô phỏng; không thể dựa vào một cột `status='PURGED'` đơn độc để chứng minh mọi bản sao hoặc backup đều đã hết.

## 3. Các ranh giới tin cậy phải nhận diện trước

### 3.1. Dữ liệu qua bao nhiêu nơi?

```text
source object / broker
 -> raw ingestion storage
 -> parser/intermediate staging
 -> quarantine database metadata
 -> restricted quarantine object
 -> DQ error details/evidence artifact
 -> logs/traces/metrics
 -> investigator console, downloads/exports
 -> replay topic/new processing runs
 -> backup/replica/search index/cache
```

**Xóa một hàng PostgreSQL không nhất thiết xóa các nơi khác.** Một report purge “100%” chỉ có ý nghĩa nếu định nghĩa rõ **những storage representations nằm trong scope** và nhận được bằng chứng/xử lý hợp lệ từ mỗi nơi.

### 3.2. Chuỗi ủy quyền cho từng lần đọc

Khi một actor yêu cầu đọc payload, hệ cần tối thiểu:

1. Xác thực chủ thể/service identity đáng tin, không lấy `user_id` do client tự gửi.
2. Xác định tenant và dataset của item từ metadata có authority.
3. Xác định classification và required sensitivity clearance.
4. Kiểm role/permission theo hành động, không theo nút UI đơn thuần.
5. Kiểm assignment/purpose/approval còn hiệu lực.
6. Kiểm current lifecycle state, `retain_until` và active hold rules.
7. Kiểm session/device/secure execution location nếu policy yêu cầu.
8. Cấp URL/capability **ngắn hạn**, đúng object version và quyền nếu thật sự phải đọc bytes.
9. Ghi audit event an toàn; không log raw value, token hoặc URL có quyền.

Một signed URL hợp lệ không có nghĩa **quyền đã được kiểm ở thời điểm sử dụng** nếu URL sống quá lâu hoặc được phát trước khi quyền bị thu hồi. Thiết kế cần giới hạn URL TTL, thu hồi khi cần và đặt access gateway nếu đòi hỏi **revocation tức thời**.

## 4. Phân quyền theo hành động thay vì một cờ “can_view”

| Action | Ý nghĩa | Thẩm quyền điển hình | Rủi ro |
| --- | --- | --- | --- |
| `LIST_AGGREGATES` | Xem số thống kê không định danh | Monitoring role | Phân tách tenant và chống inference từ nhóm quá nhỏ |
| `VIEW_METADATA` | ID nội bộ, rule code, status, masked fields | Assigned investigator | Có thể lộ tenant/source IDs |
| `VIEW_REDACTED_EVIDENCE` | Excerpt có che nhạy cảm | Investigator có case assignment | Redaction không luôn đủ, kiểm free text |
| `READ_RAW_PAYLOAD` | Đọc bytes nguồn nguyên bản | Elevated, purpose-bound entitlement | PII/data disclosure |
| `EXPORT_RAW` | Tạo bản sao ngoài vùng cách ly | Exceptional approval + DLP | Retention ngoài nguồn, exfiltration |
| `ANNOTATE_CASE` | Thêm ghi chú/đề xuất nguyên nhân | Case owner | Ghi nhầm PII vào comment |
| `REQUEST_REPLAY` | Đề xuất đưa payload vào pipeline lại | Resolver | Side effects nếu replay sai |
| `APPROVE_REPLAY` | Phê duyệt replay đúng scope/version | Independent approver | Self-approval conflict |
| `RUN_REPLAY` | Thực thi replay đã duyệt | Scoped service principal | Duplicate processing, downstream effects |
| `REQUEST_HOLD` | Đề xuất giữ sau TTL | Authorized role | Retention kéo dài vô căn cứ |
| `APPROVE_HOLD` | Kích hoạt hold đúng căn cứ | Legal/compliance owner theo policy | Giữ quá hạn không được phép |
| `RELEASE_HOLD` | Chấm dứt giữ | Authorized independent role | Xóa trước khi review đầy đủ |
| `SCHEDULE_PURGE` | Đưa eligible items vào queue | Retention worker | Xóa nhầm hoặc bỏ sót |
| `EXECUTE_PURGE` | Xóa từng representation theo task | Purge-only service | Xóa quá scope, mất evidence |
| `VERIFY_PURGE` | Đối soát receipts/hoàn tất | Independent verifier/policy control | Đánh dấu PURGED giả |

Tổ chức có thể gộp một vài vai trò ở mức rủi ro thấp, nhưng quyết định phải có **policy version và approval trail**; sự tiện lợi không phải lý do mặc định cấp quyền ghi/xóa raw cho mọi investigator.

## 5. RBAC và ABAC: cần cả hai

### 5.1. RBAC trả lời “vai trò được làm loại việc nào”

Ví dụ:

```text
DQ_INVESTIGATOR:
  VIEW_METADATA, VIEW_REDACTED_EVIDENCE, ANNOTATE_CASE

DQ_REPLAY_OPERATOR:
  VIEW_METADATA, REQUEST_REPLAY, RUN_REPLAY

DQ_POLICY_APPROVER:
  APPROVE_REPLAY, APPROVE_HOLD, RELEASE_HOLD

DQ_PURGE_WORKER:
  SCHEDULE_PURGE, EXECUTE_PURGE

DQ_AUDITOR:
  READ_SANITIZED_AUDIT, VERIFY_PURGE
```

Role không có nghĩa actor được tác động mọi item trong hệ. `DQ_INVESTIGATOR` của TENANT-A **không tự có quyền với TENANT-B**.

### 5.2. ABAC trả lời “trên bản ghi nào, lúc nào và vì mục đích gì”

Một rule đọc raw có thể cần tất cả:

```text
identity authenticated and active
role grants READ_RAW_PAYLOAD
actor.tenant_id = item.tenant_id
actor.dataset_scope includes item.dataset_id
actor has active case assignment for item.case_id
purpose = approved investigative purpose
classification <= actor clearance
item.state = QUARANTINED
clock < item.retain_until
no active privacy restriction or deletion lock
raw-read approval exists, unexpired, correct action
channel is authorized secured viewer
```

Nếu bất kỳ thuộc tính nào **UNKNOWN** (mất assignment, thiếu classification, policy unavailable, clock không đáng tin), **deny by default**. Tuy nhiên deny access **không đồng nghĩa được xóa**: xóa yêu cầu chính sách retention, hold và receipts riêng.

### 5.3. Quyền đọc khác quyền duyệt retention exception

Người có `READ_RAW_PAYLOAD` không tự có `APPROVE_HOLD`. Một user có `APPROVE_HOLD` không được dùng hold như “vé VIP” để xem dữ liệu. Cần phân tách **permission to keep**, **permission to inspect** và **permission to use/reprocess**.

### 5.4. Tenant boundary nằm ở dữ liệu server, không ở input client

Sai:

```sql
-- Không tin tenant được client truyền như quyền.
SELECT * FROM quarantine_items
WHERE tenant_id = :client_supplied_tenant;
```

Đúng về nguyên tắc: tenant lấy từ **authenticated session/identity provider đã kiểm**, enforce ở data service, SQL row-level security hoặc security-definer gateway, kiểm cả object storage IAM và search index. Ngay cả khi giao diện chỉ hiện TENANT-A, API backend vẫn phải reject truy vấn ID của TENANT-B.

## 6. Retention: thời hạn phải được tính, lưu và giải thích

### 6.1. Các timestamp không thay thế nhau

```text
source_event_at     -> Khi giao dịch nguồn xảy ra
raw_ingested_at     -> Khi ingestion ghi durable
quarantined_at      -> Khi bản ghi được đưa vào vùng cách ly
policy_effective_at -> Khi retention policy áp dụng
retain_until        -> Hạn lưu đã tính theo policy version
hold_started_at     -> Khi hold được phê duyệt hiệu lực
hold_released_at    -> Khi hold được kết thúc
purge_requested_at  -> Khi hệ đặt task xóa
purge_completed_at  -> Khi xác minh xóa hoàn tất theo scope
```

Một hệ dùng `source_event_at` để tính TTL nhưng hợp đồng nói từ `quarantined_at` sẽ xóa sai hạn nếu event đến muộn. Phải **ghi basis field**, timezone, version và cách tính lịch, không dùng server local time tùy ý.

### 6.2. Chọn nguồn chính sách, không tự suy từ tuổi bản ghi

Ví dụ `retention_policy_v1`:

| Classification | TTL giả lập | Clock starts at | Nghĩa |
| --- | --- | --- | --- |
| HIGH | 7×24 giờ | `quarantined_at` | Phải chặn quyền thông thường từ `retain_until` |
| INTERNAL | 14×24 giờ | `quarantined_at` | Không giữ vô hạn vì “ít nhạy cảm” |

`Retain_until = quarantined_at + duration`, với `duration` là thời lượng chính xác theo policy. Nếu business policy nói **“đến hết ngày làm việc địa phương”** thay vì số giờ, phép tính cần **calendar/timezone riêng**, không đổi ngầm thành `7*24h`.

### 6.3. TTL không tự tạo quyền dùng dữ liệu

Một item còn TTL **chỉ đủ điều kiện thời gian**, không có nghĩa ai cũng được xem. Cần cùng lúc authorization/purpose/need-to-know. Một item hết TTL bình thường phải bị chặn **ngay từ serving layer**, không đợi cron quét sau đó mới từ chối.

### 6.4. Thời hạn lưu trên nhiều bản sao

Nếu quarantine giữ raw bytes ở object store và bản sao ở backup, phải phân biệt:

- **Active serving retention:** API ngừng truy cập khi expired hoặc purge requested.
- **Physical deletion schedule:** object/DB/index/cache purge theo SLA chính sách.
- **Backup lifecycle:** backup hết vòng đời độc lập hoặc có deletion/restore safeguards theo policy.
- **Audit evidence retention:** có thể giữ metadata tối thiểu trong thời hạn khác, nhưng không giữ payload nhạy cảm dưới tên “audit”.
- **Legal hold/other mandatory retention:** có authority và scope riêng, không tự cấp vì debug.

Hệ thống không được tuyên “bytes đã xóa ở mọi nơi” khi mới chỉ ẩn API hoặc xóa một DB row.

## 7. Hold, exception và xung đột với yêu cầu xóa

### 7.1. Hold là lệnh ngăn xóa có phạm vi, không phải “TTL vô hạn”

Một **legal/compliance hold** phải có:

```text
hold_id
item_id / dataset scope / source version
reason_category (không ghi raw PII trong lý do)
requester_id and independent approver_id
approved_at, effective_at, expiry/review_at
release_authority and released_at
policy/legal basis reference (restricted)
allowed processing restrictions
audit event and incident/case reference
```

Với Q-002, `retain_until` vẫn là **08/12 11:00 UTC**. Hold có hiệu lực khiến **chưa được purge**, nhưng không thay giá trị TTL lịch sử thành `NULL` hoặc `9999-12-31`. Khi hold được giải phóng sau hạn, bản ghi trở nên **đủ điều kiện purge ngay tại thời điểm đánh giá tiếp theo**, trừ một nghĩa vụ giữ hợp lệ khác.

### 7.2. Không tự gia hạn theo mỗi lần đọc

Sai:

```text
every READ_RAW -> retain_until = NOW() + 7 days
every replay -> reset quarantine clock indefinitely
every investigator note -> start new TTL
```

Cách này biến truy cập hoặc retry thành công cụ giữ dữ liệu vô hạn. Nếu chính sách cho phép exception/gia hạn, phải là **một sự kiện có approval và giới hạn**, có lý do và evidence. Có thể lưu **effective retention decision** riêng, không ghi đè `original_retain_until`.

### 7.3. Hold không được làm trôi mục đích sử dụng

Một lệnh giữ lại để phục vụ tranh chấp có thể chỉ cho phép **lưu bất biến**, không cho phép điều tra viên dùng dữ liệu để huấn luyện mô hình hay tạo báo cáo mới. **Tách hold preservation permission khỏi processing permission**. Với Q-002, policy thông thường trong bài vẫn **chặn READ_RAW/EXPORT/REPLAY** khi hết hạn dù hold còn hiệu lực; nếu cần truy xuất theo nghĩa vụ pháp lý, dùng **quy trình evidence access riêng**, có thẩm quyền, purpose và audit.

### 7.4. Hold không phải câu trả lời chung cho mọi trường hợp

Trường hợp một chủ thể yêu cầu xóa trong khi có hold:

1. Xác định **scope và identity của yêu cầu xóa**.
2. Kiểm authority/căn cứ của hold, hiệu lực và giới hạn xử lý.
3. Để legal/privacy owner quyết định thứ tự nghĩa vụ; không dùng business debug làm lý do tự động từ chối xóa.
4. Chặn người không có quyền; lưu quyết định có version và evidence.
5. Xóa những **representations không thuộc hold** nếu được phép và hợp lý.
6. Khi release hold, chạy lại eligibility và purge tasks theo retention policy hiện hành.

Không suy từ bài này một kết luận pháp luật chung cho tất cả hệ thống. **Các quy tắc retention và hold là policy input bắt buộc, không phải mặc định cố định ở SQL.**

## 8. Vòng đời dữ liệu cách ly

### 8.1. Tách lifecycle vật lý và trạng thái điều tra

Một item có hai nhóm trạng thái khác nhau:

**Data custody/lifecycle:**

```text
QUARANTINED -> PURGE_PENDING -> PURGED
      |              |
      |              -> RETRY_DELETE / PARTIAL_FAILURE
      -> [active hold prevents transition to purge]
```

**Case/remediation:**

```text
NEW -> TRIAGED -> INVESTIGATING -> READY_FOR_REPLAY
    -> REPLAY_APPROVED -> REPLAYED_AND_REVALIDATED
    -> RESOLVED / REJECTED / SUPERSEDED
```

Một case `RESOLVED` không tự xóa item. Một item `PURGE_PENDING` có thể còn case ticket với metadata, nhưng **payload bytes không được phục vụ như còn sống**. Không nên gộp hai trục thành một trường `status` khó kiểm.

### 8.2. Vì sao phải có PURGE_PENDING?

Xóa đồng thời một record ở DB, object store, search index và broker **không phải một transaction ACID chung**. Phải khóa quyền truy cập thông thường trước, sau đó dùng workflow có idempotency:

```mermaid
flowchart TD
    A["QUARANTINED"] --> B{"Expired and no approved hold?"}
    B -->|"No"| C["Keep restricted, re-evaluate"]
    B -->|"Yes"| D["Mark PURGE_PENDING transactionally"]
    D --> E["Deny reads / replay / export"]
    E --> F["Delete object and secondary copies"]
    F --> G{"All required receipts verified?"}
    G -->|"No"| H["Retry / investigate partial failure"]
    H --> F
    G -->|"Yes"| I["Scrub sensitive metadata and mark PURGED"]
    I --> J["Minimal audit tombstone within policy"]
```

`PURGE_PENDING` có nghĩa **chưa thể chứng nhận đã xóa hoàn tất**. Nó không phải trạng thái lỗi tuân thủ “đã xử lý” chỉ vì một task đã được enqueue.

### 8.3. Khi PURGED rồi, có phải mọi dấu vết đều mất?

Một **tombstone không nhạy cảm** có thể giữ:

```json
{
  "deletion_operation_id": "DELETE-Q-006-v1",
  "item_token": "opaque-non-reversible-reference",
  "policy_version": "quarantine-policy-demo-v1",
  "deleted_at": "2026-12-09T08:00:00Z",
  "receipt_set_ref": "restricted:audit/deletions/DELETE-Q-006-v1"
}
```

Không ghi raw payload, original access URLs, customer PII hoặc token có khả năng đảo ngược vào tombstone. Nếu tombstone vẫn là dữ liệu cá nhân/định danh theo bối cảnh, nó cũng cần retention, quyền truy cập và deletion policy riêng.

## 9. Một policy decision cần ba lớp kiểm tra

### 9.1. Lớp 1 — item có còn được phục vụ không?

```text
state == QUARANTINED
AND as_of < retain_until
AND deletion_lock == false
AND classification and provenance verified
```

**Q-001 expired** ⇒ deny; **Q-005 PURGE_PENDING** ⇒ deny; **Q-006 PURGED** ⇒ deny. Q-002 có hold active nhưng đã expired ⇒ deny theo regular access rule của ví dụ.

### 9.2. Lớp 2 — actor có đúng quyền và scope không?

```text
trusted_authenticated_actor
approved_role_allows_action
tenant matches
dataset matches
case assignment matches
classification clearance sufficient
grant effective now
grant purpose matches requested purpose
no explicit deny/revocation
```

**Q-003 TENANT-B** ⇒ analyst-a TENANT-A không được đọc, dù nó vẫn còn hạn. **Q-004 TENANT-A** ⇒ analyst-a được VIEW_METADATA nếu grant còn hiệu lực, chưa chắc được raw read.

### 9.3. Lớp 3 — hành động có yêu cầu phê duyệt riêng?

`READ_RAW_PAYLOAD`, `EXPORT_RAW` hoặc `RUN_REPLAY` có thể cần approval thêm:

- Request ghi rõ **item/version/purpose/action**, TTL của approval.
- Approver độc lập người tạo request nếu policy yêu cầu.
- Re-evaluate item current state/expiry/hold trước **mỗi hành động**, không dùng approval cũ vượt quyền.
- Với replay: idempotency key, target pipeline, side-effect controls và kết quả revalidation.
- Với export: DLP, encrypted destination, recipient allowlist, expiry of export, export audit.

Approval **không vượt** tenant restriction hoặc retention ban đầu trừ khi một **exception policy cụ thể** cho phép và được ghi riêng.

## 10. PostgreSQL: các bảng metadata và chính sách lưu

Đoạn SQL minh họa **PostgreSQL** trên database sandbox; không chạy trực tiếp vào production. Cần chạy các đoạn theo thứ tự trong bài. `restricted:...` là chuỗi minh họa, không chứa bytes hay credentials thật.

### 10.1. Retention policy version

```sql
CREATE TABLE dq_gov_retention_policies (
    policy_id         TEXT PRIMARY KEY,
    classification    TEXT NOT NULL
        CHECK (classification IN ('HIGH','INTERNAL')),
    retain_hours      INTEGER NOT NULL
        CHECK (retain_hours > 0),
    clock_basis       TEXT NOT NULL
        CHECK (clock_basis='QUARANTINED_AT'),
    approved_by       TEXT NOT NULL,
    effective_at      TIMESTAMPTZ NOT NULL,
    retired_at        TIMESTAMPTZ,
    policy_ref        TEXT NOT NULL
);

INSERT INTO dq_gov_retention_policies (
    policy_id,classification,retain_hours,
    clock_basis,approved_by,effective_at,policy_ref
) VALUES
(
    'HIGH-DEMO-V1','HIGH',168,
    'QUARANTINED_AT','privacy_policy_owner',
    TIMESTAMPTZ '2026-11-01 00:00:00+00',
    'restricted:policies/HIGH-DEMO-V1'
),
(
    'INTERNAL-DEMO-V1','INTERNAL',336,
    'QUARANTINED_AT','data_governance_owner',
    TIMESTAMPTZ '2026-11-01 00:00:00+00',
    'restricted:policies/INTERNAL-DEMO-V1'
);
```

**168 giờ = 7×24 giờ; 336 giờ = 14×24 giờ**. Ví dụ dùng exact hours để tránh mơ hồ DST/lịch; nếu policy thật định nghĩa theo local calendar days, SQL cần đổi theo policy đã duyệt, không dùng exact hours tự ý.

### 10.2. Quarantine item metadata và resource locator

```sql
CREATE TABLE dq_gov_quarantine_items (
    item_id            TEXT PRIMARY KEY,
    tenant_id          TEXT NOT NULL,
    dataset_id         TEXT NOT NULL,
    case_id            TEXT NOT NULL,
    classification     TEXT NOT NULL
        CHECK (classification IN ('HIGH','INTERNAL')),
    policy_id          TEXT NOT NULL
        REFERENCES dq_gov_retention_policies(policy_id),
    source_record_ref  TEXT,
    reason_code        TEXT NOT NULL,
    quarantined_at     TIMESTAMPTZ NOT NULL,
    retain_until       TIMESTAMPTZ NOT NULL,
    lifecycle_state    TEXT NOT NULL
        CHECK (lifecycle_state IN (
            'QUARANTINED','PURGE_PENDING','PURGED'
        )),
    payload_object_ref TEXT,
    payload_version_id TEXT,
    payload_digest_ref TEXT,
    purge_requested_at TIMESTAMPTZ,
    purge_verified_at  TIMESTAMPTZ,
    policy_decision_ref TEXT NOT NULL,
    CHECK (retain_until >= quarantined_at),
    CHECK (
        lifecycle_state<>'PURGED'
        OR (
            payload_object_ref IS NULL
            AND payload_version_id IS NULL
            AND payload_digest_ref IS NULL
            AND purge_verified_at IS NOT NULL
        )
    )
);
```

**Vì sao để `payload_object_ref` nullable?** Trạng thái `PURGED` phải scrub locator có thể dẫn đến bytes. Một item `PURGE_PENDING` có thể vẫn cần locator cho **purge-only worker**, nhưng không được trả locator qua investigator API. `payload_digest_ref` ở đây chỉ là tham chiếu tới evidence có quyền, **không tự chứng minh digest đáng tin**.

Ở hệ thật nên thêm tenant-level RLS, opaque IDs, source version, audit fields, optimistic lock/version, encryption key ref, owner/approval fields và data-classification provenance. Bảng này ưu tiên **dễ đọc**, chưa phải production DDL toàn diện.

### 10.3. Holds có người duyệt độc lập và trạng thái hiệu lực

```sql
CREATE TABLE dq_gov_holds (
    hold_id          TEXT PRIMARY KEY,
    item_id          TEXT NOT NULL
        REFERENCES dq_gov_quarantine_items(item_id),
    reason_category  TEXT NOT NULL,
    requester_id     TEXT NOT NULL,
    approved_by      TEXT NOT NULL,
    approved_at      TIMESTAMPTZ NOT NULL,
    released_at      TIMESTAMPTZ,
    review_due_at    TIMESTAMPTZ,
    basis_ref        TEXT NOT NULL,
    CHECK (requester_id<>approved_by),
    CHECK (
        released_at IS NULL
        OR released_at>=approved_at
    )
);
```

**Hold active tại as-of** nếu `approved_at<=as_of` và (`released_at IS NULL` hoặc `released_at>as_of`). `review_due_at` tạo deadline để review; **đến hạn review không tự làm hold hết hiệu lực** trừ khi policy cụ thể quy định như vậy. Để xử lý hold hiệu lực từ một mốc khác approval, bổ sung `effective_at`; fixture đồng nhất hai mốc.

### 10.4. Grants theo actor, case, purpose và action

```sql
CREATE TABLE dq_gov_access_grants (
    grant_id           TEXT PRIMARY KEY,
    principal_id       TEXT NOT NULL,
    principal_kind     TEXT NOT NULL
        CHECK (principal_kind IN ('HUMAN','SERVICE')),
    tenant_id          TEXT NOT NULL,
    dataset_id         TEXT NOT NULL,
    case_id            TEXT NOT NULL,
    action             TEXT NOT NULL
        CHECK (action IN (
            'VIEW_METADATA',
            'VIEW_REDACTED_EVIDENCE',
            'READ_RAW_PAYLOAD',
            'EXPORT_RAW',
            'REQUEST_REPLAY'
        )),
    allowed_purpose    TEXT NOT NULL,
    max_classification TEXT NOT NULL
        CHECK (max_classification IN ('INTERNAL','HIGH')),
    valid_from         TIMESTAMPTZ NOT NULL,
    valid_until        TIMESTAMPTZ NOT NULL,
    approved_by        TEXT NOT NULL,
    revoked_at         TIMESTAMPTZ,
    CHECK (valid_until>valid_from)
);
```

Mỗi grant chỉ cho một action; quyền xử lý nhạy cảm như `EXPORT_RAW` hoặc `RUN_REPLAY` cần thêm **approval/confirmation** ngoài bảng này. `max_classification` dùng để minh họa rank; trong production, classification taxonomy và clearance phải được quản lý có phiên bản.

## 11. PostgreSQL: bảng purge tasks, receipts và audit

### 11.1. Một task purge theo item; retries vẫn được lưu

```sql
CREATE TABLE dq_gov_purge_tasks (
    purge_task_id     TEXT PRIMARY KEY,
    item_id           TEXT NOT NULL UNIQUE
        REFERENCES dq_gov_quarantine_items(item_id),
    task_state        TEXT NOT NULL
        CHECK (task_state IN (
            'OPEN','IN_PROGRESS','ERROR','VERIFIED'
        )),
    attempt_n         INTEGER NOT NULL DEFAULT 0
        CHECK (attempt_n>=0),
    created_at        TIMESTAMPTZ NOT NULL,
    last_attempt_at   TIMESTAMPTZ,
    last_error_code   TEXT,
    verified_at       TIMESTAMPTZ
);

CREATE TABLE dq_gov_purge_components (
    purge_task_id TEXT NOT NULL
        REFERENCES dq_gov_purge_tasks(purge_task_id),
    component     TEXT NOT NULL
        CHECK (component IN (
            'QUARANTINE_OBJECT','SEARCH_INDEX',
            'CACHE','DLQ_COPY','STAGING_COPY'
        )),
    required      BOOLEAN NOT NULL,
    step_state    TEXT NOT NULL
        CHECK (step_state IN (
            'PENDING','ERROR',
            'VERIFIED_DELETED','NOT_APPLICABLE'
        )),
    verified_at   TIMESTAMPTZ,
    receipt_ref   TEXT,
    PRIMARY KEY (purge_task_id,component),
    CHECK (
        (step_state='VERIFIED_DELETED'
            AND verified_at IS NOT NULL
            AND receipt_ref IS NOT NULL)
        OR step_state<>'VERIFIED_DELETED'
    )
);
```

**Quy tắc hoàn tất:** Với mỗi component **required** (theo storage inventory/plan có thẩm quyền), phải có `VERIFIED_DELETED` cùng receipt. Với component không áp dụng, `NOT_APPLICABLE` phải có **scope/owner evidence** chứ không tự mặc định “không tìm thấy ⇒ không tồn tại”. `QUARANTINE_OBJECT` trong bảng là một loại bản sao; nếu object versioned và có nhiều versions, cần manifest **từng version/copy** chứ không chỉ một dòng per component.

### 11.2. Audit event tối thiểu, không chứa raw payload

```sql
CREATE TABLE dq_gov_audit_events (
    audit_event_id      TEXT PRIMARY KEY,
    occurred_at         TIMESTAMPTZ NOT NULL,
    item_id             TEXT,
    actor_id            TEXT NOT NULL,
    action              TEXT NOT NULL,
    decision            TEXT NOT NULL,
    reason_code         TEXT NOT NULL,
    policy_version      TEXT NOT NULL,
    request_ref         TEXT,
    approval_ref        TEXT,
    evidence_ref        TEXT,
    CHECK (
        decision IN (
            'ALLOW','DENY','REVIEW','SUCCESS','ERROR'
        )
    )
);
```

Audit phải bám **trusted actor identity**, không dùng client-supplied actor claim. `item_id` có thể cần **opaque token/pseudonymization và retention** để không còn nhận dạng người dùng sau khi payload đã được xóa đúng nghĩa vụ. Hệ production nên dùng append-only/tamper-evident audit sink và phân quyền tách khỏi app operator; `CREATE TABLE` không tự làm logs bất biến.

### 11.3. Vì sao không ghi `before/after raw JSON` vào audit?

Nếu log truy cập từng giá trị lỗi vào audit rồi chỉ xóa bảng quarantine, dữ liệu nhạy cảm vẫn sống trong audit storage. Audit nên ghi:

```json
{
  "action": "READ_RAW_PAYLOAD",
  "decision": "DENY",
  "reason_code": "RETENTION_EXPIRED",
  "actor_type": "HUMAN",
  "policy_version": "HIGH-DEMO-V1",
  "item_ref": "opaque:Q-001",
  "timestamp": "2026-12-10T12:00:00Z"
}
```

Không ghi raw payload, các trường PII, signed URL, access token hoặc stack traces chứa data. Một số business IDs/source keys cũng có thể nhạy cảm; việc ẩn hay dùng token phải theo data classification.

## 12. PostgreSQL: tạo sáu bản ghi quarantine mô phỏng

### 12.1. Seed các records theo thời điểm cố định

```sql
INSERT INTO dq_gov_quarantine_items (
    item_id,tenant_id,dataset_id,case_id,
    classification,policy_id,
    source_record_ref,reason_code,
    quarantined_at,retain_until,
    lifecycle_state,
    payload_object_ref,payload_version_id,
    payload_digest_ref,
    purge_requested_at,purge_verified_at,
    policy_decision_ref
) VALUES
(
    'Q-001','TENANT-A','orders-v1','CASE-001',
    'HIGH','HIGH-DEMO-V1',
    'restricted:source/Q-001',
    'INVALID_CUSTOMER_FIELD',
    TIMESTAMPTZ '2026-12-01 10:00:00+00',
    TIMESTAMPTZ '2026-12-08 10:00:00+00',
    'QUARANTINED',
    'restricted:quarantine/Q-001','OBJ-V1',
    'restricted:digest/Q-001',
    NULL,NULL,'restricted:decisions/Q-001'
),
(
    'Q-002','TENANT-A','orders-v1','CASE-002',
    'HIGH','HIGH-DEMO-V1',
    'restricted:source/Q-002',
    'SOURCE_VERSION_CONFLICT',
    TIMESTAMPTZ '2026-12-01 11:00:00+00',
    TIMESTAMPTZ '2026-12-08 11:00:00+00',
    'QUARANTINED',
    'restricted:quarantine/Q-002','OBJ-V1',
    'restricted:digest/Q-002',
    NULL,NULL,'restricted:decisions/Q-002'
),
(
    'Q-003','TENANT-B','orders-v1','CASE-003',
    'INTERNAL','INTERNAL-DEMO-V1',
    'restricted:source/Q-003',
    'REFERENCE_NOT_READY',
    TIMESTAMPTZ '2026-12-08 10:00:00+00',
    TIMESTAMPTZ '2026-12-22 10:00:00+00',
    'QUARANTINED',
    'restricted:quarantine/Q-003','OBJ-V1',
    'restricted:digest/Q-003',
    NULL,NULL,'restricted:decisions/Q-003'
),
(
    'Q-004','TENANT-A','orders-v1','CASE-004',
    'INTERNAL','INTERNAL-DEMO-V1',
    'restricted:source/Q-004',
    'AMOUNT_REFERENCE_MISMATCH',
    TIMESTAMPTZ '2026-12-06 12:00:00+00',
    TIMESTAMPTZ '2026-12-20 12:00:00+00',
    'QUARANTINED',
    'restricted:quarantine/Q-004','OBJ-V1',
    'restricted:digest/Q-004',
    NULL,NULL,'restricted:decisions/Q-004'
),
(
    'Q-005','TENANT-A','orders-v1','CASE-005',
    'HIGH','HIGH-DEMO-V1',
    'restricted:source/Q-005',
    'INVALID_CUSTOMER_FIELD',
    TIMESTAMPTZ '2026-12-01 12:00:00+00',
    TIMESTAMPTZ '2026-12-08 12:00:00+00',
    'PURGE_PENDING',
    'restricted:quarantine/Q-005','OBJ-V1',
    'restricted:digest/Q-005',
    TIMESTAMPTZ '2026-12-08 13:00:00+00',
    NULL,'restricted:decisions/Q-005'
),
(
    'Q-006','TENANT-A','orders-v1','CASE-006',
    'HIGH','HIGH-DEMO-V1',
    NULL,
    'INVALID_CUSTOMER_FIELD',
    TIMESTAMPTZ '2026-12-01 13:00:00+00',
    TIMESTAMPTZ '2026-12-08 13:00:00+00',
    'PURGED',
    NULL,NULL,NULL,
    TIMESTAMPTZ '2026-12-08 14:00:00+00',
    TIMESTAMPTZ '2026-12-09 08:00:00+00',
    'restricted:decisions/Q-006'
);
```

**Q-006** là **tombstone còn metadata tối thiểu trong fixture**, được tạo sẵn để minh họa trạng thái; không có hàm xóa thật nào được chạy từ bài. Nếu `item_id, case_id, tenant_id` vẫn tạo khả năng liên kết tới cá nhân, chính bản tombstone cũng phải được phân loại và xóa theo policy riêng.

### 12.2. Hold Q-002 có phê duyệt

```sql
INSERT INTO dq_gov_holds (
    hold_id,item_id,reason_category,
    requester_id,approved_by,
    approved_at,released_at,review_due_at,basis_ref
) VALUES (
    'HOLD-002','Q-002','PRESERVATION_REVIEW',
    'compliance_requester',
    'independent_compliance_approver',
    TIMESTAMPTZ '2026-12-05 09:00:00+00',
    NULL,
    TIMESTAMPTZ '2026-12-20 09:00:00+00',
    'restricted:hold-basis/HOLD-002'
);
```

Q-002 đã vượt TTL nhưng có hold hiệu lực; **không** phải ứng viên purge ở `as_of=2026-12-10 12:00 UTC`. Tuy nhiên API đọc thông thường vẫn **deny EXPIRED** vì hold này chỉ là preservation.

### 12.3. Grants cho các ca đọc và replay

```sql
INSERT INTO dq_gov_access_grants (
    grant_id,principal_id,principal_kind,
    tenant_id,dataset_id,case_id,
    action,allowed_purpose,max_classification,
    valid_from,valid_until,approved_by,revoked_at
) VALUES
(
    'GRANT-A-004-META','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-004',
    'VIEW_METADATA','DQ_REMEDIATION','INTERNAL',
    TIMESTAMPTZ '2026-12-09 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-A-004-REDACTED','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-004',
    'VIEW_REDACTED_EVIDENCE',
    'DQ_REMEDIATION','INTERNAL',
    TIMESTAMPTZ '2026-12-09 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-B-003-META','analyst-b','HUMAN',
    'TENANT-B','orders-v1','CASE-003',
    'VIEW_METADATA','DQ_REMEDIATION','INTERNAL',
    TIMESTAMPTZ '2026-12-09 00:00:00+00',
    TIMESTAMPTZ '2026-12-16 00:00:00+00',
    'case_owner_b',NULL
),
(
    'GRANT-A-001-META','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-001',
    'VIEW_METADATA','DQ_REMEDIATION','HIGH',
    TIMESTAMPTZ '2026-12-01 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-A-002-META','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-002',
    'VIEW_METADATA','DQ_REMEDIATION','HIGH',
    TIMESTAMPTZ '2026-12-01 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-A-005-META','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-005',
    'VIEW_METADATA','DQ_REMEDIATION','HIGH',
    TIMESTAMPTZ '2026-12-01 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-A-006-META','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-006',
    'VIEW_METADATA','DQ_REMEDIATION','HIGH',
    TIMESTAMPTZ '2026-12-01 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-RESOLVER-004','resolver-a','HUMAN',
    'TENANT-A','orders-v1','CASE-004',
    'REQUEST_REPLAY','APPROVED_REPLAY','INTERNAL',
    TIMESTAMPTZ '2026-12-09 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'replay_case_approver',NULL
);
```

Q-004 được analyst-a xem metadata/redacted evidence; **không có grant READ_RAW_PAYLOAD hoặc EXPORT_RAW**. `resolver-a` được **REQUEST_REPLAY**, nhưng muốn **RUN_REPLAY** phải có request/approval với idempotency và current-state checks. Không nên kiểm quyền replay chỉ bằng grant này.

## 13. PostgreSQL: quyết định truy cập có thể giải thích

### 13.1. Query demo nhiều requests để kiểm RBAC/ABAC

Trong ví dụ, bảng requests mô phỏng **trusted identity context đã được gateway xác thực**. **Không** lấy `principal_id` hoặc `tenant_id` từ query parameters client rồi dùng như quyền trong production.

```sql
WITH requests (
    request_id,principal_id,item_id,
    requested_action,purpose,as_of
) AS (
    VALUES
    ('R01','analyst-a','Q-004',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R02','analyst-a','Q-004',
     'READ_RAW_PAYLOAD','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R03','analyst-a','Q-003',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R04','analyst-b','Q-003',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R05','analyst-a','Q-001',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R06','analyst-a','Q-002',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R07','analyst-a','Q-005',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R08','analyst-a','Q-006',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R09','resolver-a','Q-004',
     'REQUEST_REPLAY','APPROVED_REPLAY',
     TIMESTAMPTZ '2026-12-10 12:00:00+00')
),
entitlement AS (
    SELECT
        r.request_id,r.principal_id,r.item_id,
        r.requested_action,r.purpose,r.as_of,
        q.lifecycle_state,q.retain_until,
        q.classification,
        EXISTS (
            SELECT 1
            FROM dq_gov_access_grants AS g
            WHERE g.principal_id=r.principal_id
              AND g.tenant_id=q.tenant_id
              AND g.dataset_id=q.dataset_id
              AND g.case_id=q.case_id
              AND g.action=r.requested_action
              AND g.allowed_purpose=r.purpose
              AND g.valid_from<=r.as_of
              AND g.valid_until>r.as_of
              AND (
                  g.revoked_at IS NULL
                  OR g.revoked_at>r.as_of
              )
              AND (
                  g.max_classification='HIGH'
                  OR q.classification='INTERNAL'
              )
        ) AS has_entitlement
    FROM requests AS r
    LEFT JOIN dq_gov_quarantine_items AS q
      ON q.item_id=r.item_id
)
SELECT
    request_id,
    CASE
        WHEN NOT has_entitlement
            THEN 'DENY_NOT_AUTHORIZED_OR_NOT_FOUND'
        WHEN lifecycle_state<>'QUARANTINED'
            THEN 'DENY_ITEM_NOT_SERVEABLE'
        WHEN as_of>=retain_until
            THEN 'DENY_RETENTION_EXPIRED'
        WHEN requested_action IN (
            'READ_RAW_PAYLOAD','EXPORT_RAW'
        )
            THEN 'NEEDS_SEPARATE_PRIVILEGED_APPROVAL'
        WHEN requested_action='REQUEST_REPLAY'
            THEN 'ALLOW_REQUEST_ONLY'
        ELSE 'ALLOW_BASE_SCOPE'
    END AS policy_decision
FROM entitlement
ORDER BY request_id;
```

### 13.2. Kết quả kỳ vọng

| Request | Actor/item/action | Kết quả |
| --- | --- | --- |
| R01 | analyst-a, Q-004, VIEW_METADATA | `ALLOW_BASE_SCOPE` |
| R02 | analyst-a, Q-004, READ_RAW_PAYLOAD | `DENY_NOT_AUTHORIZED_OR_NOT_FOUND` |
| R03 | analyst-a, Q-003, VIEW_METADATA | `DENY_NOT_AUTHORIZED_OR_NOT_FOUND` |
| R04 | analyst-b, Q-003, VIEW_METADATA | `ALLOW_BASE_SCOPE` |
| R05 | analyst-a, Q-001, VIEW_METADATA | `DENY_RETENTION_EXPIRED` |
| R06 | analyst-a, Q-002, VIEW_METADATA | `DENY_RETENTION_EXPIRED` |
| R07 | analyst-a, Q-005, VIEW_METADATA | `DENY_ITEM_NOT_SERVEABLE` |
| R08 | analyst-a, Q-006, VIEW_METADATA | `DENY_ITEM_NOT_SERVEABLE` |
| R09 | resolver-a, Q-004, REQUEST_REPLAY | `ALLOW_REQUEST_ONLY` |

**Không lộ sự tồn tại của bản ghi sang tenant khác:** Với R03 không trả reason `CROSS_TENANT_Q003_EXISTS`. Đối với caller không có entitlement, nên dùng **một thông điệp từ chối chung**, không trả thông tin classification/owner/existence. Audit nội bộ có thể giữ reason chi tiết dưới quyền riêng.

### 13.3. Hạn chế của query quyết định

Query minh họa **một policy precheck**, chưa là security system hoàn chỉnh. Nó giả định:

- Actor identity/grants là nguồn server đáng tin và IdP đã kiểm role/session.
- Bảng và object store có isolation thực; người dùng không được query trực tiếp qua DB credentials vượt quyền.
- `valid_until` cùng clock đáng tin; không có explicit policy denies/ABAC scopes khác.
- Đọc metadata không tự tiết lộ raw reference; response layer chỉ trả **sanitized fields**.
- Raw approval, export restrictions, replay execution và legal-hold privileged evidence access được kiểm **ở services riêng**.
- Không có TOCTOU race giữa decision và object read; production cần token thời gian ngắn và **revalidation**.

Một `SELECT` trả ALLOW không tự thực thi access an toàn nếu app còn mở endpoint trả toàn bộ row gồm `payload_object_ref` cho caller.

## 14. PostgreSQL: xác minh tuổi lưu và các trường hợp quá hạn

### 14.1. Đối soát TTL đã tính theo policy version

```sql
SELECT
    q.item_id,q.classification,
    p.retain_hours,q.quarantined_at,
    q.retain_until,
    q.quarantined_at
        + p.retain_hours * INTERVAL '1 hour'
            AS recomputed_retain_until,
    q.retain_until=(
        q.quarantined_at
        + p.retain_hours * INTERVAL '1 hour'
    ) AS clock_matches_policy
FROM dq_gov_quarantine_items AS q
JOIN dq_gov_retention_policies AS p
  ON p.policy_id=q.policy_id
WHERE p.classification=q.classification
ORDER BY q.item_id;
```

**Kỳ vọng:** cả sáu items có `clock_matches_policy=true`. Trong production, nếu policy được đổi giữa kỳ, phải áp **policy decision/version effective at capture** hoặc migration được phê duyệt; không tự tính lại toàn bộ items theo TTL mới nếu điều đó làm xóa sớm/giữ quá hạn trái policy.

### 14.2. Truy vấn tình trạng retention tại as-of

```sql
WITH clock AS (
    SELECT TIMESTAMPTZ
        '2026-12-10 12:00:00+00' AS as_of
),
status AS (
    SELECT
        q.item_id,q.lifecycle_state,
        q.retain_until,
        q.retain_until<=c.as_of AS is_expired,
        EXISTS (
            SELECT 1
            FROM dq_gov_holds AS h
            WHERE h.item_id=q.item_id
              AND h.approved_at<=c.as_of
              AND (
                  h.released_at IS NULL
                  OR h.released_at>c.as_of
              )
        ) AS active_hold
    FROM dq_gov_quarantine_items AS q
    CROSS JOIN clock AS c
)
SELECT
    item_id,lifecycle_state,
    is_expired,active_hold,
    CASE
        WHEN lifecycle_state='PURGED'
            THEN 'PURGED_WITH_RECORDED_STATE'
        WHEN lifecycle_state='PURGE_PENDING'
            THEN 'PURGE_UNVERIFIED_IN_PROGRESS'
        WHEN NOT is_expired
            THEN 'WITHIN_RETENTION'
        WHEN active_hold
            THEN 'EXPIRED_HELD_NO_ROUTINE_ACCESS'
        ELSE 'EXPIRED_ELIGIBLE_FOR_PURGE'
    END AS custody_class
FROM status
ORDER BY item_id;
```

Kỳ vọng lần lượt:

```text
Q-001 EXPIRED_ELIGIBLE_FOR_PURGE
Q-002 EXPIRED_HELD_NO_ROUTINE_ACCESS
Q-003 WITHIN_RETENTION
Q-004 WITHIN_RETENTION
Q-005 PURGE_UNVERIFIED_IN_PROGRESS
Q-006 PURGED_WITH_RECORDED_STATE
```

### 14.3. Phân biệt expired backlog và held backlog

```sql
WITH c AS (
    SELECT TIMESTAMPTZ
        '2026-12-10 12:00:00+00' AS as_of
)
SELECT
    COUNT(*) FILTER (
        WHERE q.lifecycle_state='QUARANTINED'
          AND q.retain_until<=c.as_of
          AND NOT EXISTS (
              SELECT 1 FROM dq_gov_holds AS h
              WHERE h.item_id=q.item_id
                AND h.approved_at<=c.as_of
                AND (
                    h.released_at IS NULL
                    OR h.released_at>c.as_of
                )
          )
    ) AS expired_eligible_not_queued_n,
    COUNT(*) FILTER (
        WHERE q.lifecycle_state='QUARANTINED'
          AND q.retain_until<=c.as_of
          AND EXISTS (
              SELECT 1 FROM dq_gov_holds AS h
              WHERE h.item_id=q.item_id
                AND h.approved_at<=c.as_of
                AND (
                    h.released_at IS NULL
                    OR h.released_at>c.as_of
                )
          )
    ) AS expired_held_n,
    COUNT(*) FILTER (
        WHERE q.lifecycle_state='PURGE_PENDING'
    ) AS purge_pending_n,
    COUNT(*) FILTER (
        WHERE q.lifecycle_state='PURGED'
    ) AS purged_recorded_n
FROM dq_gov_quarantine_items AS q
CROSS JOIN c;
```

**Kỳ vọng trước khi chạy claim purge:** `1 / 1 / 1 / 1`, lần lượt Q-001, Q-002, Q-005, Q-006. Sau khi claim Q-001, **expired eligible not queued=0** và **purge pending=2**. Không nhầm **expired held** với **vi phạm purge SLA** nếu hold hợp lệ, nhưng vẫn phải giám sát **review_due_at** và legal authority.

## 15. PostgreSQL: bằng chứng Q-005 chưa xóa xong và Q-006 đã xóa

### 15.1. Tạo purge tasks với trạng thái khác nhau

```sql
INSERT INTO dq_gov_purge_tasks (
    purge_task_id,item_id,task_state,
    attempt_n,created_at,last_attempt_at,
    last_error_code,verified_at
) VALUES
(
    'PURGE-Q-005','Q-005','ERROR',2,
    TIMESTAMPTZ '2026-12-08 13:00:00+00',
    TIMESTAMPTZ '2026-12-09 10:00:00+00',
    'OBJECT_DELETE_TIMEOUT',NULL
),
(
    'PURGE-Q-006','Q-006','VERIFIED',1,
    TIMESTAMPTZ '2026-12-08 14:00:00+00',
    TIMESTAMPTZ '2026-12-09 08:00:00+00',
    NULL,
    TIMESTAMPTZ '2026-12-09 08:00:00+00'
);
```

### 15.2. Mọi storage component đều phải được kiểm

```sql
INSERT INTO dq_gov_purge_components (
    purge_task_id,component,required,
    step_state,verified_at,receipt_ref
) VALUES
-- Q-005: object delete fail; search/cache verified;
-- DLQ/STAGING confirmed not applicable in fixture.
('PURGE-Q-005','QUARANTINE_OBJECT',TRUE,
 'ERROR',NULL,NULL),
('PURGE-Q-005','SEARCH_INDEX',TRUE,
 'VERIFIED_DELETED',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 'restricted:receipts/Q-005/search'),
('PURGE-Q-005','CACHE',TRUE,
 'VERIFIED_DELETED',
 TIMESTAMPTZ '2026-12-09 08:05:00+00',
 'restricted:receipts/Q-005/cache'),
('PURGE-Q-005','DLQ_COPY',FALSE,
 'NOT_APPLICABLE',NULL,NULL),
('PURGE-Q-005','STAGING_COPY',FALSE,
 'NOT_APPLICABLE',NULL,NULL),

-- Q-006: all three required components verified.
('PURGE-Q-006','QUARANTINE_OBJECT',TRUE,
 'VERIFIED_DELETED',
 TIMESTAMPTZ '2026-12-09 07:55:00+00',
 'restricted:receipts/Q-006/object'),
('PURGE-Q-006','SEARCH_INDEX',TRUE,
 'VERIFIED_DELETED',
 TIMESTAMPTZ '2026-12-09 07:58:00+00',
 'restricted:receipts/Q-006/search'),
('PURGE-Q-006','CACHE',TRUE,
 'VERIFIED_DELETED',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 'restricted:receipts/Q-006/cache'),
('PURGE-Q-006','DLQ_COPY',FALSE,
 'NOT_APPLICABLE',NULL,NULL),
('PURGE-Q-006','STAGING_COPY',FALSE,
 'NOT_APPLICABLE',NULL,NULL);
```

Trong production, mỗi `NOT_APPLICABLE` phải dựa trên **storage inventory có authority**; nếu không có log xác nhận bản sao DLQ, không được mặc định `NOT_APPLICABLE`. Ví dụ không mô phỏng backup: chính sách backup/restore cần được xác định và chứng minh **riêng** trước khi tuyên xóa triệt để.

### 15.3. Query kiểm deletion receipt coverage

```sql
SELECT
    t.item_id,t.task_state,
    COUNT(*) AS enumerated_components,
    COUNT(*) FILTER (
        WHERE c.required
    ) AS required_components,
    COUNT(*) FILTER (
        WHERE c.required
          AND c.step_state='VERIFIED_DELETED'
          AND c.receipt_ref IS NOT NULL
    ) AS verified_required_components,
    BOOL_AND(
        CASE
            WHEN c.required THEN
                c.step_state='VERIFIED_DELETED'
                AND c.receipt_ref IS NOT NULL
            ELSE
                c.step_state IN (
                    'NOT_APPLICABLE','VERIFIED_DELETED'
                )
        END
    ) AS all_components_resolved,
    COUNT(*)=5 AS full_demo_component_manifest
FROM dq_gov_purge_tasks AS t
JOIN dq_gov_purge_components AS c
  ON c.purge_task_id=t.purge_task_id
WHERE t.item_id IN ('Q-005','Q-006')
GROUP BY t.item_id,t.task_state
ORDER BY t.item_id;
```

Kỳ vọng:

| Item | Task | Components listed | Required | Verified required | All resolved |
| --- | --- | ---: | ---: | ---: | --- |
| Q-005 | ERROR | 5 | 3 | 2 | **false** |
| Q-006 | VERIFIED | 5 | 3 | 3 | **true** |

Một bảng receipts đầy đủ nhưng `object_ref` còn tồn tại hoặc external storage trả lỗi khi kiểm lại cũng phải được điều tra. **Không tạo receipts giả** chỉ để làm query PASS; bằng chứng phải đến từ đúng adapter/source-of-truth của mỗi storage.

## 16. PostgreSQL: chọn bản ghi hết hạn an toàn để purge

### 16.1. Query chỉ tìm ứng viên, chưa xóa gì

```sql
WITH clock AS (
    SELECT TIMESTAMPTZ
        '2026-12-10 12:00:00+00' AS as_of
)
SELECT
    q.item_id,q.tenant_id,q.retain_until
FROM dq_gov_quarantine_items AS q
CROSS JOIN clock AS c
WHERE q.lifecycle_state='QUARANTINED'
  AND q.retain_until<=c.as_of
  AND NOT EXISTS (
      SELECT 1
      FROM dq_gov_holds AS h
      WHERE h.item_id=q.item_id
        AND h.approved_at<=c.as_of
        AND (
            h.released_at IS NULL
            OR h.released_at>c.as_of
        )
  )
ORDER BY q.retain_until,q.item_id;
```

**Kỳ vọng:** **chỉ Q-001**. Không chọn Q-002 (hold active), Q-003/Q-004 (chưa hết hạn), Q-005 (đã pending), Q-006 (đã purged).

### 16.2. Claim trong transaction và khóa row

```sql
BEGIN;

WITH candidates AS (
    SELECT q.item_id
    FROM dq_gov_quarantine_items AS q
    WHERE q.lifecycle_state='QUARANTINED'
      AND q.retain_until
          <= TIMESTAMPTZ '2026-12-10 12:00:00+00'
      AND NOT EXISTS (
          SELECT 1 FROM dq_gov_holds AS h
          WHERE h.item_id=q.item_id
            AND h.approved_at
                <= TIMESTAMPTZ '2026-12-10 12:00:00+00'
            AND (
                h.released_at IS NULL
                OR h.released_at
                   > TIMESTAMPTZ '2026-12-10 12:00:00+00'
            )
      )
    ORDER BY q.retain_until,q.item_id
    FOR UPDATE OF q SKIP LOCKED
    LIMIT 100
),
marked AS (
    UPDATE dq_gov_quarantine_items AS q
    SET lifecycle_state='PURGE_PENDING',
        purge_requested_at=
            TIMESTAMPTZ '2026-12-10 12:00:00+00'
    FROM candidates AS c
    WHERE q.item_id=c.item_id
      AND q.lifecycle_state='QUARANTINED'
    RETURNING q.item_id
)
INSERT INTO dq_gov_purge_tasks (
    purge_task_id,item_id,task_state,created_at
)
SELECT
    'PURGE-' || item_id,item_id,'OPEN',
    TIMESTAMPTZ '2026-12-10 12:00:00+00'
FROM marked
ON CONFLICT (item_id) DO NOTHING;

-- Khởi tạo phạm vi phải xác minh cho task mới
-- trước khi bất kỳ worker nào được thực thi purge.
INSERT INTO dq_gov_purge_components (
    purge_task_id,component,required,
    step_state,verified_at,receipt_ref
)
SELECT
    t.purge_task_id,s.component,s.required,
    'PENDING',NULL,NULL
FROM dq_gov_purge_tasks AS t
CROSS JOIN (
    VALUES
      ('QUARANTINE_OBJECT',TRUE),
      ('SEARCH_INDEX',TRUE),
      ('CACHE',TRUE),
      ('DLQ_COPY',FALSE),
      ('STAGING_COPY',FALSE)
) AS s(component,required)
WHERE t.item_id='Q-001'
ON CONFLICT (purge_task_id,component) DO NOTHING;

COMMIT;
```

**Kỳ vọng:** Q-001 đổi sang `PURGE_PENDING` và có task `PURGE-Q-001` với 5 component entries ban đầu `PENDING`. **Chưa có object bytes nào bị xóa** bởi đoạn SQL này. Q-005 vẫn ERROR, Q-006 vẫn PURGED, Q-002 vẫn được giữ do hold.

### 16.3. Điều kiện race quan trọng

`FOR UPDATE SKIP LOCKED` giúp hai sweepers không claim cùng item ở cùng thời điểm nhưng **không tự giải quyết cuộc đua giữa request HOLD và PURGE**. Workflow hold approval phải **khóa cùng item row**, kiểm state/expiry và commit trạng thái hold **trước khi claim**, hoặc dùng một coordinator/mutex/serializable transaction đúng cách. Nếu hold đến **sau khi xóa một object**, không thể “rollback xóa” ở object store: cần escalation để quản lý nghĩa vụ và preservation của bản sao còn hợp lệ, không tuyên đã ngăn xóa hoàn toàn.

Trong production, nên:

1. Claim row với optimistic lock/lease và **idempotent task ID**.
2. Đảm bảo decision dùng DB clock đáng tin, policy/hold versions không đổi ngoài transaction.
3. Chặn read/replay/export ngay khi state trở thành `PURGE_PENDING`.
4. Ghi required component manifest và outbox event trong cùng transaction.
5. Worker xử lý object deletion **ngoài transaction DB**, retry có kiểm và ghi receipts.
6. Chỉ đánh dấu `PURGED` sau khi đối soát mọi required components.

`SKIP LOCKED` không phải cơ chế bảo vệ pháp lý, và `ON CONFLICT DO NOTHING` không phải bằng chứng một task đã xử lý thành công.

### 16.4. Vì sao item đã expired vẫn có locator trong DB?

Q-001 ngay sau claim có `payload_object_ref` để worker xóa chính xác object/version. Nhưng **investigator API không được trả locator** trong trạng thái `PURGE_PENDING`. Worker nên dùng **dedicated task capability**, không chia sẻ general raw-read credentials. Sau khi xóa có bằng chứng, scrub các sensitive fields/locators và giữ tombstone tối thiểu theo policy.

## 17. PostgreSQL: tiêu chí kết luận đã xóa

### 17.1. Tập receipts chưa đủ không được tính là PURGED

```sql
SELECT
    t.item_id,t.task_state,
    COUNT(c.component) AS component_rows,
    COUNT(c.component) FILTER (
        WHERE c.required
          AND c.step_state='VERIFIED_DELETED'
    ) AS required_verified_n,
    COUNT(c.component) FILTER (
        WHERE c.required
    ) AS required_total_n,
    BOOL_AND(
        CASE
            WHEN c.required THEN
                c.step_state='VERIFIED_DELETED'
                AND c.receipt_ref IS NOT NULL
            ELSE
                c.step_state IN (
                    'VERIFIED_DELETED','NOT_APPLICABLE'
                )
        END
    ) AS all_registered_components_complete
FROM dq_gov_purge_tasks AS t
JOIN dq_gov_quarantine_items AS q
  ON q.item_id=t.item_id
LEFT JOIN dq_gov_purge_components AS c
  ON c.purge_task_id=t.purge_task_id
WHERE q.lifecycle_state='PURGE_PENDING'
GROUP BY t.item_id,t.task_state
ORDER BY t.item_id;
```

**Kỳ vọng sau claim:** Q-001 có 0/3 required verified, Q-005 có 2/3; không có item `PURGED` mới. Phải kiểm **full authorized component inventory**, không coi query `BOOL_AND` đúng khi thiếu rows/component plan hoặc do empty set. Trong ví dụ, mỗi task phải có đúng năm component entries theo approved demo manifest.

### 17.2. Mẫu điều kiện trước khi chuyển sang PURGED

Một validator/approver có thể yêu cầu:

```text
item.lifecycle_state == PURGE_PENDING
AND task identifies exact item and object version
AND all expected component rows exist
AND for each required component:
      state == VERIFIED_DELETED
      AND authentic receipt/source verification passed
AND non-required components have documented N/A basis
AND no policy/hold/version conflict
AND storage inventory coverage reviewed
AND sensitive locator fields scheduled to be scrubbed
AND idempotent receipt/transition audit committed
```

Tại thời điểm đó mới commit:

```sql
-- Minh họa cấu trúc UPDATE sau khi validator khác
-- đã xác minh receipts và lifecycle policy.
-- KHÔNG CHẠY TRONG FIXTURE khi Q-001/Q-005 chưa xóa.
UPDATE dq_gov_quarantine_items
SET lifecycle_state='PURGED',
    payload_object_ref=NULL,
    payload_version_id=NULL,
    payload_digest_ref=NULL,
    source_record_ref=NULL,
    purge_verified_at=:trusted_verified_at
WHERE item_id=:verified_item_id
  AND lifecycle_state='PURGE_PENDING';
```

**Cảnh báo:** Một lệnh `UPDATE` chạy thành công không chứng minh storage đã xóa. Production phải thực thi câu này **chỉ qua workflow đã xác minh**, dùng transaction/permission riêng, có receipt checks và tránh TOCTOU. Trong PostgreSQL chạy trực tiếp, placeholder `:trusted_verified_at` là tham số **do service đáng tin truyền**, không phải SQL literal có thể paste; câu lệnh được trình bày **có chủ ý không thực thi**.

### 17.3. Xử lý xóa lỗi và retry

Với Q-005:

```text
task_state = ERROR
last_error = OBJECT_DELETE_TIMEOUT
SEARCH_INDEX = VERIFIED_DELETED
CACHE = VERIFIED_DELETED
QUARANTINE_OBJECT = ERROR

Action:
  do not reopen routine reads
  retry exact object/version idempotently
  check provider deletion semantics / versioning
  write authenticated success/failure receipt
  require final verifier before PURGED
```

Một timeout khi gọi delete không cho biết object đã bị xóa hay chưa; **đừng tự kết luận SUCCESS hoặc FAILED thật sự** chỉ từ timeout. Đọc lại provider state, retry idempotently và kiểm eventual consistency theo storage contract.

### 17.4. Backup và replica có thể có lịch xóa khác

Hệ thống có thể thực hiện:

- Xóa primary object version và revoke associated KMS/decryption capabilities theo policy.
- Loại khỏi live indexes/caches.
- Giữ backup immutable tới vòng đời backup đã duyệt; khi restore phải áp tombstones trước khi phục vụ data.
- Ghi evidence về backup expiry/crypto-erasure nếu policy cho phép.

Không hứa “xóa tức thì mọi bản backup” khi công nghệ không hỗ trợ hoặc chính sách nói khác. Cũng không coi xóa KMS key là đủ nếu còn plaintext copies hoặc key backups ở nơi khác. **Phạm vi và giới hạn của xác nhận xóa phải viết chính xác**.

## 18. Bảo vệ dữ liệu ở nhiều lớp, không chỉ một query SQL

### 18.1. Ví dụ RLS và những giới hạn phải biết

PostgreSQL Row-Level Security (RLS) có thể giới hạn rows theo tenant. Ví dụ **minh họa migration, không chạy như lệnh cuối của fixture**:

```sql
-- Illustration only; production must manage privileges,
-- connection pools, role bypass, and trusted identity.
ALTER TABLE dq_gov_quarantine_items
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE dq_gov_quarantine_items
    FORCE ROW LEVEL SECURITY;

CREATE POLICY dq_gov_tenant_isolation
ON dq_gov_quarantine_items
FOR SELECT
USING (
    tenant_id =
    current_setting('app.trusted_tenant_id',TRUE)
);
```

**Điều kiện quan trọng:** `app.trusted_tenant_id` phải do **server thiết lập từ identity đã xác thực**, không cho người dùng SQL tùy ý `SET`; application role không được bypass/owner privilege tùy tiện; connection pool phải reset/transaction-scope context đúng cách. **RLS tenant alone chưa đủ** để enforce **case assignment, classification, purpose, expiration và lifecycle state**. Người dùng không nên kết nối trực tiếp DB bằng credential có quyền rộng. RLS cũng không tự bảo vệ object storage, broker hoặc các URL được ký.

### 18.2. Object storage cần kiểm object version và scope

Một raw reference:

```text
restricted:quarantine/Q-004
object_version=OBJ-V1
classification=INTERNAL
tenant=TENANT-A
expires=2026-12-20T12:00:00Z
```

Chỉ riêng chuỗi reference không trao quyền. Backend nên:

- Không cung cấp key/bucket paths cho caller chưa đủ quyền.
- Khi phát temporary access capability, buộc **exact object version**, thời gian sống ngắn, purpose, tenant và method.
- Re-evaluate retention khi request truy cập, giới hạn khả năng URL tiếp tục dùng sau revocation; nếu cần immediate revocation, dùng proxy/gateway thay signed URL dài hạn.
- Bật encryption at rest/in transit, least-privilege KMS access và rotation policy.
- Kiểm object-versioning/lifecycle deletion: delete marker chưa chắc xóa historical versions.
- Giữ evidence/audit mỗi lần raw read/export; không log token hoặc payload.

### 18.3. Broker/DLQ có tuổi lưu độc lập

Quarantine DB xóa item không có nghĩa message ở Kafka/DLQ được xóa ngay. Retention ở broker phụ thuộc topic configuration, compaction, partition offset, backup và khả năng per-message deletion. Một record cần xóa trước khi broker retention kết thúc có thể yêu cầu **quyết định kiến trúc** như reference-only DLQ, encrypted payload với key lifecycle phù hợp, hạn chế access và broker-native deletion khi có thể. **Không tuyên xóa vật lý per message ở hệ không hỗ trợ**.

### 18.4. Metrics, logs và traces có thể làm lộ dữ liệu

**Không** đặt `email, phone, raw order ID` làm metric labels. Các labels như `tenant_id` cũng cần hạn chế cardinality/quyền; metric ở nhóm nhỏ có thể tiết lộ tình trạng của một cá nhân. Logs cần:

```text
trace_id / request_id
sanitized item token
action + allow/deny
reason_code
policy_version
tenant scope at appropriate aggregation
latency / error code
```

Không đưa `payload JSON, signed URLs, bearer tokens, secrets, nguyên văn exception stack trace chứa PII` vào logs. Với error investigation, lưu **safe excerpt** riêng có access control và TTL.

### 18.5. “Ẩn khỏi UI” không phải xóa

Một bản ghi Q-005 có thể biến mất khỏi danh sách người dùng khi `PURGE_PENDING`, nhưng bytes vẫn ở object store. **Metric về visible items** không được thay thế **metric verified deletion coverage**. Cần đo riêng:

```text
payload_serving_blocked_n
pending_purge_n
purge_components_verified_n
purge_components_failed_n
expired_unheld_active_n
active_holds_review_due_n
verified_purged_n
backup_retention_exception_n
```

## 19. Log truy cập, theo dõi phê duyệt và kiểm báo cáo an toàn

### 19.1. Audit cả ALLOW lẫn DENY

Một log chỉ ghi quyền thành công sẽ bỏ mất tín hiệu truy vấn cross-tenant và item hết hạn. Ghi:

```text
who  -> trusted principal/session/workload ID
what -> action and item opaque token
why  -> purpose and approval/case reference
when -> event_at + collector_received_at (UTC)
where-> trusted service/channel boundary
decision -> ALLOW / DENY / REVIEW / ERROR
reason   -> stable machine-readable reason code
policy   -> approved rule version and classification
```

Nhưng **đừng log payload khi DENY**: từ chối truy cập mà vẫn ghi raw value vào error log là lộ dữ liệu qua đường khác.

### 19.2. Seed một số audit events mô phỏng

```sql
INSERT INTO dq_gov_audit_events (
    audit_event_id,occurred_at,item_id,
    actor_id,action,decision,reason_code,
    policy_version,request_ref,approval_ref,
    evidence_ref
) VALUES
(
    'EV-001',
    TIMESTAMPTZ '2026-12-10 12:00:00+00',
    'Q-004','analyst-a','VIEW_METADATA',
    'ALLOW','BASE_SCOPE_OK','INTERNAL-DEMO-V1',
    'restricted:req/R01',NULL,'restricted:audit/EV-001'
),
(
    'EV-002',
    TIMESTAMPTZ '2026-12-10 12:00:01+00',
    'Q-004','analyst-a','READ_RAW_PAYLOAD',
    'DENY','NO_RAW_ENTITLEMENT','INTERNAL-DEMO-V1',
    'restricted:req/R02',NULL,'restricted:audit/EV-002'
),
(
    'EV-003',
    TIMESTAMPTZ '2026-12-10 12:00:02+00',
    'Q-003','analyst-a','VIEW_METADATA',
    'DENY','NOT_AUTHORIZED','INTERNAL-DEMO-V1',
    'restricted:req/R03',NULL,'restricted:audit/EV-003'
),
(
    'EV-004',
    TIMESTAMPTZ '2026-12-10 12:00:03+00',
    'Q-001','analyst-a','VIEW_METADATA',
    'DENY','RETENTION_EXPIRED','HIGH-DEMO-V1',
    'restricted:req/R05',NULL,'restricted:audit/EV-004'
),
(
    'EV-005',
    TIMESTAMPTZ '2026-12-10 12:00:04+00',
    'Q-005','analyst-a','VIEW_METADATA',
    'DENY','PURGE_PENDING','HIGH-DEMO-V1',
    'restricted:req/R07',NULL,'restricted:audit/EV-005'
);
```

Tại đây logs **được seed thủ công**; không có truy vấn API thực nào đã diễn ra. Trong hệ thật, sự kiện cho một request phải có integrity/correlation và được phát **sau decision thật**, tránh UI tự ghi ALLOW trước khi backend authorization hoàn thành.

### 19.3. Query giám sát quyết định và lý do

```sql
SELECT
    action,decision,reason_code,
    COUNT(*) AS event_n
FROM dq_gov_audit_events
WHERE occurred_at>=TIMESTAMPTZ
    '2026-12-10 00:00:00+00'
  AND occurred_at<TIMESTAMPTZ
    '2026-12-11 00:00:00+00'
GROUP BY action,decision,reason_code
ORDER BY action,decision,reason_code;
```

**Kỳ vọng:** năm events trong fixture, **1 ALLOW** và **4 DENY**. Tránh hiểu tỷ lệ DENY cao là bằng chứng data quality kém: đó là **authorization/usage signal**, cần phân biệt policy-denied legitimate traffic với access abuse.

### 19.4. Kiểm policy drift

Quyền role/grant và retention policy phải có change approval. Các thay đổi cần log:

- Ai cấp/thu hồi quyền, TTL, purpose và case scope.
- Ai thay classification hoặc data product owner.
- Ai đổi active hold/release, căn cứ và effective time.
- Ai thay required purge components, storage inventory/backup policy.
- Ai đổi rule quyết định access, deployment/version và test evidence.
- Các exception/break-glass đã tự động hết hiệu lực hay còn active.

Không để operator vừa thay entitlement, vừa chạy export/replay, vừa xóa audit chứng cứ mà không có segregation/independent review.

## 20. Replay, export và chuyển dữ liệu khỏi vùng cách ly

### 20.1. Replay không phải “xem được thì gửi lại được”

Một replay an toàn đòi hỏi:

```text
source object/version and digest verified
record still within allowed use/retention
approved replay request (requester != approver)
business source/correction policy version pinned
target pipeline and idempotency key specified
dedup/conflict handling and side-effect bounds
downstream schema/reference readiness
revalidation outcome and correction lineage saved
raw/sensitive outputs minimized
```

Q-004 có `REQUEST_REPLAY` grant, **không tự có quyền RUN_REPLAY**. Q-001 đã expired nên không được dùng một approval cũ để replay sau 08/12. Q-002 được hold để bảo toàn nhưng replay theo routine policy vẫn không được phép vì đã hết hạn.

### 20.2. Replay không tự mở rộng TTL

```text
Original item Q-004:
  quarantined_at = 2026-12-06 12:00 UTC
  retain_until  = 2026-12-20 12:00 UTC

Approved replay attempt at 2026-12-10:
  new processing run ID
  idempotency key
  no reset of Q-004 original retain_until
```

Nếu replay tạo **bản ghi mới** cần quarantine lại, policy phải quyết định liệu đó là **một artifact mới có retention riêng hợp lệ** hay một bản sao tiếp tục chịu hạn gốc. Không để retry vô hạn tạo liên tiếp new IDs để giữ cùng raw PII vượt retention.

### 20.3. Export tạo nghĩa vụ governance mới

Trước khi xuất raw data:

1. Có legitimate purpose/cơ sở được phép; chứng minh redacted evidence chưa đủ.
2. Phê duyệt riêng action `EXPORT_RAW` đúng item set/tenant/version/recipient.
3. Destination được kiểm security posture, encryption, time-limited access, no public share.
4. Có export manifest: item references/versions, destination, owner, expiry, audit receipt.
5. Khi source quarantine hết hạn, **bản export cũng có lifecycle** theo policy; không thể tuyên source deleted nhưng export còn dùng vô hạn.
6. Thu hồi/revoke khi approval hết hạn; theo dõi copies và khả năng tiếp tục download.

Một email attachment, spreadsheet download hoặc log bundle là một **derived copy**. Nếu policy yêu cầu xóa cùng hạn, phải đưa chúng vào deletion scope; nếu có nghĩa vụ lưu khác hợp lệ thì **ghi riêng decision**.

### 20.4. Trường hợp break-glass

Trong một incident khẩn cấp, có thể cần truy raw để khắc phục hệ thống; cơ chế break-glass chỉ nên:

```text
separate privileged role not shared routinely
time-limited and case-bound
business/security owner approval where feasible
strong authentication and session recording
immediate alert to independent reviewer
automatic revocation
post-event justification and audit
legal/retention boundaries respected
```

**Break-glass không phải cách tự bỏ qua nghĩa vụ xóa hoặc tenant boundary**. Nếu policy thực cho phép quyền ngoại lệ ở tình huống đặc biệt, phải có định nghĩa rõ và legal/privacy oversight, không giả định tính hợp lệ từ nhu cầu debug.

## 21. Java 17+: bộ kiểm tra quyền và thời hạn thuần logic

Ví dụ Java 17 sau là **policy simulation**, không mở object store, không cấp token, không xóa dữ liệu và không gọi external API. Nó:

- Nhận **`Instant asOf` cố định**, tránh phép kiểm phụ thuộc `Instant.now()` khó tái lập.
- Tách `Item`, `Grant`, `Hold`, `Approval`, `PurgeReceipt` và action.
- Đánh giá **entitlement trước khi nêu trạng thái item**, tránh tiết lộ sự tồn tại cho actor không được phép.
- Từ chối khi **expired**, `PURGE_PENDING` hoặc `PURGED`.
- Không cho một `hold` làm override hạn của **ordinary READ/EXPORT/REPLAY**.
- Với action nhạy cảm đòi approval độc lập và trả **“còn phải qua các cổng vận hành khác”**, không coi precheck là đã chạy/đã xuất.
- Kiểm **deletion receipt set phải khớp toàn bộ component inventory đã định**.

### 21.1. Mã Java hoàn chỉnh

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class QuarantineGovernanceDemo {
    enum Classification {
        INTERNAL(1), HIGH(2);

        final int rank;

        Classification(int rank) {
            this.rank = rank;
        }
    }

    enum ItemState {
        QUARANTINED, PURGE_PENDING, PURGED
    }

    enum Action {
        VIEW_METADATA,
        VIEW_REDACTED_EVIDENCE,
        READ_RAW_PAYLOAD,
        EXPORT_RAW,
        REQUEST_REPLAY,
        RUN_REPLAY
    }

    enum Purpose {
        DQ_REMEDIATION,
        APPROVED_REPLAY
    }

    enum AccessDecision {
        ALLOW_BASE_SCOPE,
        ALLOW_REQUEST_ONLY,
        APPROVAL_VALID_MORE_GATES_REQUIRED,
        NEEDS_SEPARATE_PRIVILEGED_APPROVAL,
        DENY_NOT_AUTHORIZED_OR_NOT_FOUND,
        DENY_ITEM_NOT_SERVEABLE,
        DENY_RETENTION_EXPIRED
    }

    enum PurgeDecision {
        ELIGIBLE,
        ACTIVE_HOLD,
        WITHIN_RETENTION,
        ALREADY_PENDING,
        ALREADY_PURGED
    }

    enum Component {
        QUARANTINE_OBJECT,
        SEARCH_INDEX,
        CACHE,
        DLQ_COPY,
        STAGING_COPY
    }

    enum ReceiptState {
        PENDING,
        ERROR,
        VERIFIED_DELETED,
        NOT_APPLICABLE
    }

    record Item(
        String itemId,
        String tenantId,
        String datasetId,
        String caseId,
        Classification classification,
        ItemState state,
        Instant quarantinedAt,
        Instant retainUntil,
        String policyVersion
    ) {
        Item {
            Objects.requireNonNull(itemId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(classification);
            Objects.requireNonNull(state);
            Objects.requireNonNull(quarantinedAt);
            Objects.requireNonNull(retainUntil);
            if (!retainUntil.isAfter(quarantinedAt)) {
                throw new IllegalArgumentException(
                    "Retention deadline is not after capture"
                );
            }
        }
    }

    record Grant(
        String principalId,
        String tenantId,
        String datasetId,
        String caseId,
        Action action,
        Purpose purpose,
        Classification clearance,
        Instant validFrom,
        Instant validUntil,
        Instant revokedAt
    ) {
        boolean matches(
            String actor,
            Item item,
            Action requestedAction,
            Purpose requestedPurpose,
            Instant asOf
        ) {
            return Objects.equals(principalId,actor)
                && Objects.equals(
                    tenantId,item.tenantId()
                )
                && Objects.equals(
                    datasetId,item.datasetId()
                )
                && Objects.equals(
                    caseId,item.caseId()
                )
                && action==requestedAction
                && purpose==requestedPurpose
                && clearance.rank>=
                    item.classification().rank
                && !asOf.isBefore(validFrom)
                && asOf.isBefore(validUntil)
                && (
                    revokedAt==null
                    || asOf.isBefore(revokedAt)
                );
        }
    }

    record Hold(
        String itemId,
        String requestedBy,
        String approvedBy,
        Instant approvedAt,
        Instant releasedAt,
        Instant reviewDueAt
    ) {
        boolean activeAt(Instant asOf) {
            return !Objects.equals(
                    requestedBy,approvedBy
                )
                && !asOf.isBefore(approvedAt)
                && (
                    releasedAt==null
                    || asOf.isBefore(releasedAt)
                );
        }
    }

    record AccessApproval(
        String itemId,
        String authorizedPrincipal,
        Action action,
        Purpose purpose,
        String requestedBy,
        String approvedBy,
        Instant approvedAt,
        Instant expiresAt
    ) {
        boolean matches(
            Item item,
            String actor,
            Action requestedAction,
            Purpose requestedPurpose,
            Instant asOf
        ) {
            return Objects.equals(
                    itemId,item.itemId()
                )
                && Objects.equals(
                    authorizedPrincipal,actor
                )
                && action==requestedAction
                && purpose==requestedPurpose
                && !Objects.equals(
                    requestedBy,approvedBy
                )
                && !asOf.isBefore(approvedAt)
                && asOf.isBefore(expiresAt);
        }
    }

    record Receipt(
        String itemId,
        Component component,
        boolean required,
        ReceiptState state,
        Instant verifiedAt,
        String evidenceRef
    ) {}

    record Request(
        String requestId,
        String principalId,
        String itemId,
        Action action,
        Purpose purpose
    ) {}

    static Instant t(String value) {
        return Instant.parse(value);
    }

    static List<Item> sampleItems() {
        return List.of(
            new Item(
                "Q-001","TENANT-A","orders-v1","CASE-001",
                Classification.HIGH,ItemState.QUARANTINED,
                t("2026-12-01T10:00:00Z"),
                t("2026-12-08T10:00:00Z"),
                "HIGH-DEMO-V1"
            ),
            new Item(
                "Q-002","TENANT-A","orders-v1","CASE-002",
                Classification.HIGH,ItemState.QUARANTINED,
                t("2026-12-01T11:00:00Z"),
                t("2026-12-08T11:00:00Z"),
                "HIGH-DEMO-V1"
            ),
            new Item(
                "Q-003","TENANT-B","orders-v1","CASE-003",
                Classification.INTERNAL,ItemState.QUARANTINED,
                t("2026-12-08T10:00:00Z"),
                t("2026-12-22T10:00:00Z"),
                "INTERNAL-DEMO-V1"
            ),
            new Item(
                "Q-004","TENANT-A","orders-v1","CASE-004",
                Classification.INTERNAL,ItemState.QUARANTINED,
                t("2026-12-06T12:00:00Z"),
                t("2026-12-20T12:00:00Z"),
                "INTERNAL-DEMO-V1"
            ),
            new Item(
                "Q-005","TENANT-A","orders-v1","CASE-005",
                Classification.HIGH,ItemState.PURGE_PENDING,
                t("2026-12-01T12:00:00Z"),
                t("2026-12-08T12:00:00Z"),
                "HIGH-DEMO-V1"
            ),
            new Item(
                "Q-006","TENANT-A","orders-v1","CASE-006",
                Classification.HIGH,ItemState.PURGED,
                t("2026-12-01T13:00:00Z"),
                t("2026-12-08T13:00:00Z"),
                "HIGH-DEMO-V1"
            )
        );
    }

    static Grant grant(
        String principal,
        String tenant,
        String caseId,
        Action action,
        Purpose purpose,
        Classification clearance
    ) {
        return new Grant(
            principal,tenant,"orders-v1",caseId,
            action,purpose,clearance,
            t("2026-12-01T00:00:00Z"),
            t("2026-12-15T00:00:00Z"),null
        );
    }

    static List<Grant> sampleGrants() {
        return List.of(
            grant(
                "analyst-a","TENANT-A","CASE-004",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.INTERNAL
            ),
            grant(
                "analyst-a","TENANT-A","CASE-004",
                Action.VIEW_REDACTED_EVIDENCE,
                Purpose.DQ_REMEDIATION,
                Classification.INTERNAL
            ),
            grant(
                "analyst-b","TENANT-B","CASE-003",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.INTERNAL
            ),
            grant(
                "analyst-a","TENANT-A","CASE-001",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.HIGH
            ),
            grant(
                "analyst-a","TENANT-A","CASE-002",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.HIGH
            ),
            grant(
                "analyst-a","TENANT-A","CASE-005",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.HIGH
            ),
            grant(
                "analyst-a","TENANT-A","CASE-006",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.HIGH
            ),
            grant(
                "resolver-a","TENANT-A","CASE-004",
                Action.REQUEST_REPLAY,
                Purpose.APPROVED_REPLAY,
                Classification.INTERNAL
            ),
            grant(
                "raw-reader-a","TENANT-A","CASE-004",
                Action.READ_RAW_PAYLOAD,
                Purpose.DQ_REMEDIATION,
                Classification.INTERNAL
            )
        );
    }

    static List<Hold> sampleHolds() {
        return List.of(
            new Hold(
                "Q-002","compliance_requester",
                "independent_compliance_approver",
                t("2026-12-05T09:00:00Z"),null,
                t("2026-12-20T09:00:00Z")
            )
        );
    }

    static List<AccessApproval> sampleApprovals() {
        return List.of(
            new AccessApproval(
                "Q-004","raw-reader-a",
                Action.READ_RAW_PAYLOAD,
                Purpose.DQ_REMEDIATION,
                "raw-reader-a",
                "independent_security_approver",
                t("2026-12-10T11:00:00Z"),
                t("2026-12-10T13:00:00Z")
            )
        );
    }

    static AccessDecision evaluateAccess(
        Item item,
        String actor,
        Action action,
        Purpose purpose,
        Instant asOf,
        List<Grant> grants,
        List<AccessApproval> approvals
    ) {
        if (item==null) {
            return AccessDecision
                .DENY_NOT_AUTHORIZED_OR_NOT_FOUND;
        }
        boolean entitled = grants.stream().anyMatch(
            g -> g.matches(
                actor,item,action,purpose,asOf
            )
        );
        if (!entitled) {
            return AccessDecision
                .DENY_NOT_AUTHORIZED_OR_NOT_FOUND;
        }
        if (item.state()!=ItemState.QUARANTINED) {
            return AccessDecision
                .DENY_ITEM_NOT_SERVEABLE;
        }
        if (!asOf.isBefore(item.retainUntil())) {
            return AccessDecision
                .DENY_RETENTION_EXPIRED;
        }
        if (action==Action.REQUEST_REPLAY) {
            return AccessDecision.ALLOW_REQUEST_ONLY;
        }
        if (action==Action.READ_RAW_PAYLOAD
                || action==Action.EXPORT_RAW
                || action==Action.RUN_REPLAY) {
            boolean approved = approvals.stream().anyMatch(
                a -> a.matches(
                    item,actor,action,purpose,asOf
                )
            );
            return approved
                ? AccessDecision
                    .APPROVAL_VALID_MORE_GATES_REQUIRED
                : AccessDecision
                    .NEEDS_SEPARATE_PRIVILEGED_APPROVAL;
        }
        return AccessDecision.ALLOW_BASE_SCOPE;
    }

    static PurgeDecision evaluatePurge(
        Item item,
        Instant asOf,
        List<Hold> holds
    ) {
        if (item.state()==ItemState.PURGED) {
            return PurgeDecision.ALREADY_PURGED;
        }
        if (item.state()==ItemState.PURGE_PENDING) {
            return PurgeDecision.ALREADY_PENDING;
        }
        if (asOf.isBefore(item.retainUntil())) {
            return PurgeDecision.WITHIN_RETENTION;
        }
        boolean activeHold = holds.stream().anyMatch(
            h -> Objects.equals(
                h.itemId(),item.itemId()
            ) && h.activeAt(asOf)
        );
        return activeHold
            ? PurgeDecision.ACTIVE_HOLD
            : PurgeDecision.ELIGIBLE;
    }

    static boolean required(Component component) {
        return switch (component) {
            case QUARANTINE_OBJECT, SEARCH_INDEX, CACHE
                -> true;
            case DLQ_COPY, STAGING_COPY -> false;
        };
    }

    static boolean receiptsComplete(
        String itemId,
        List<Receipt> receipts
    ) {
        Map<Component,Receipt> byComponent =
            new EnumMap<>(Component.class);
        for (Receipt r : receipts) {
            if (!Objects.equals(r.itemId(),itemId)) {
                return false;
            }
            if (byComponent.putIfAbsent(
                    r.component(),r
                )!=null) {
                return false;
            }
        }
        // The five-component inventory is an approved
        // fixture assumption; production inventory must
        // come from an authoritative per-item manifest.
        if (byComponent.size()!=Component.values().length) {
            return false;
        }
        for (Component component : Component.values()) {
            Receipt r = byComponent.get(component);
            if (r==null
                    || r.required()!=required(component)) {
                return false;
            }
            if (r.required()) {
                if (r.state()!=ReceiptState.VERIFIED_DELETED
                        || r.verifiedAt()==null
                        || r.evidenceRef()==null
                        || r.evidenceRef().isBlank()) {
                    return false;
                }
            } else if (
                r.state()!=ReceiptState.NOT_APPLICABLE
                && r.state()!=ReceiptState.VERIFIED_DELETED
            ) {
                return false;
            } else if (
                r.evidenceRef()==null
                || r.evidenceRef().isBlank()
                || (
                    r.state()==ReceiptState.VERIFIED_DELETED
                    && r.verifiedAt()==null
                )
            ) {
                return false;
            }
        }
        return true;
    }

    static Receipt receipt(
        String itemId,
        Component component,
        ReceiptState state
    ) {
        boolean isRequired = required(component);
        Instant when = state==ReceiptState.VERIFIED_DELETED
            ? t("2026-12-09T08:00:00Z") : null;
        String evidence = switch (state) {
            case VERIFIED_DELETED ->
                "restricted:receipt/" + itemId
                    + "/" + component;
            case NOT_APPLICABLE ->
                "restricted:inventory/not-applicable/"
                    + itemId + "/" + component;
            default -> null;
        };
        return new Receipt(
            itemId,component,isRequired,
            state,when,evidence
        );
    }

    static List<Receipt> receiptsFor(
        String itemId,
        boolean objectDeletionSucceeded
    ) {
        return List.of(
            receipt(
                itemId,Component.QUARANTINE_OBJECT,
                objectDeletionSucceeded
                    ? ReceiptState.VERIFIED_DELETED
                    : ReceiptState.ERROR
            ),
            receipt(
                itemId,Component.SEARCH_INDEX,
                ReceiptState.VERIFIED_DELETED
            ),
            receipt(
                itemId,Component.CACHE,
                ReceiptState.VERIFIED_DELETED
            ),
            receipt(
                itemId,Component.DLQ_COPY,
                ReceiptState.NOT_APPLICABLE
            ),
            receipt(
                itemId,Component.STAGING_COPY,
                ReceiptState.NOT_APPLICABLE
            )
        );
    }

    static void expect(
        Object actual,
        Object expected,
        String label
    ) {
        if (!Objects.equals(actual,expected)) {
            throw new AssertionError(
                label + ": expected=" + expected
                    + " actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        Instant asOf = t("2026-12-10T12:00:00Z");
        List<Item> items = sampleItems();
        Map<String,Item> indexed = new HashMap<>();
        for (Item item : items) {
            if (indexed.putIfAbsent(
                    item.itemId(),item
                )!=null) {
                throw new AssertionError(
                    "Duplicate item id"
                );
            }
        }
        List<Grant> grants = sampleGrants();
        List<Hold> holds = sampleHolds();

        List<Request> requests = List.of(
            new Request(
                "R01","analyst-a","Q-004",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R02","analyst-a","Q-004",
                Action.READ_RAW_PAYLOAD,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R03","analyst-a","Q-003",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R04","analyst-b","Q-003",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R05","analyst-a","Q-001",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R06","analyst-a","Q-002",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R07","analyst-a","Q-005",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R08","analyst-a","Q-006",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R09","resolver-a","Q-004",
                Action.REQUEST_REPLAY,
                Purpose.APPROVED_REPLAY
            )
        );

        List<AccessDecision> expected = List.of(
            AccessDecision.ALLOW_BASE_SCOPE,
            AccessDecision.DENY_NOT_AUTHORIZED_OR_NOT_FOUND,
            AccessDecision.DENY_NOT_AUTHORIZED_OR_NOT_FOUND,
            AccessDecision.ALLOW_BASE_SCOPE,
            AccessDecision.DENY_RETENTION_EXPIRED,
            AccessDecision.DENY_RETENTION_EXPIRED,
            AccessDecision.DENY_ITEM_NOT_SERVEABLE,
            AccessDecision.DENY_ITEM_NOT_SERVEABLE,
            AccessDecision.ALLOW_REQUEST_ONLY
        );

        for (int i=0;i<requests.size();i++) {
            Request request = requests.get(i);
            AccessDecision decision = evaluateAccess(
                indexed.get(request.itemId()),
                request.principalId(),
                request.action(),request.purpose(),
                asOf,grants,List.of()
            );
            expect(
                decision,expected.get(i),
                request.requestId()
            );
            System.out.println(
                request.requestId() + "=" + decision
            );
        }

        Item q004 = indexed.get("Q-004");
        AccessDecision beforeApproval = evaluateAccess(
            q004,"raw-reader-a",
            Action.READ_RAW_PAYLOAD,
            Purpose.DQ_REMEDIATION,
            asOf,grants,List.of()
        );
        expect(
            beforeApproval,
            AccessDecision
                .NEEDS_SEPARATE_PRIVILEGED_APPROVAL,
            "RAW_WITHOUT_APPROVAL"
        );
        AccessDecision afterApproval = evaluateAccess(
            q004,"raw-reader-a",
            Action.READ_RAW_PAYLOAD,
            Purpose.DQ_REMEDIATION,
            asOf,grants,sampleApprovals()
        );
        expect(
            afterApproval,
            AccessDecision
                .APPROVAL_VALID_MORE_GATES_REQUIRED,
            "RAW_WITH_APPROVAL"
        );
        System.out.println(
            "raw without approval=" + beforeApproval
        );
        System.out.println(
            "raw with approval=" + afterApproval
        );

        List<PurgeDecision> expectedPurge = List.of(
            PurgeDecision.ELIGIBLE,
            PurgeDecision.ACTIVE_HOLD,
            PurgeDecision.WITHIN_RETENTION,
            PurgeDecision.WITHIN_RETENTION,
            PurgeDecision.ALREADY_PENDING,
            PurgeDecision.ALREADY_PURGED
        );
        for (int i=0;i<items.size();i++) {
            Item item = items.get(i);
            PurgeDecision result = evaluatePurge(
                item,asOf,holds
            );
            expect(
                result,expectedPurge.get(i),
                "PURGE_" + item.itemId()
            );
            System.out.println(
                item.itemId() + " purge=" + result
            );
        }

        expect(
            receiptsComplete(
                "Q-005",receiptsFor("Q-005",false)
            ),
            false,"Q005_RECEIPTS_INCOMPLETE"
        );
        expect(
            receiptsComplete(
                "Q-006",receiptsFor("Q-006",true)
            ),
            true,"Q006_RECEIPTS_COMPLETE"
        );
        System.out.println(
            "Q-005 complete=false, Q-006 complete=true"
        );
    }
}
```

### 21.2. Đầu ra kỳ vọng

```text
R01=ALLOW_BASE_SCOPE
R02=DENY_NOT_AUTHORIZED_OR_NOT_FOUND
R03=DENY_NOT_AUTHORIZED_OR_NOT_FOUND
R04=ALLOW_BASE_SCOPE
R05=DENY_RETENTION_EXPIRED
R06=DENY_RETENTION_EXPIRED
R07=DENY_ITEM_NOT_SERVEABLE
R08=DENY_ITEM_NOT_SERVEABLE
R09=ALLOW_REQUEST_ONLY
raw without approval=NEEDS_SEPARATE_PRIVILEGED_APPROVAL
raw with approval=APPROVAL_VALID_MORE_GATES_REQUIRED
Q-001 purge=ELIGIBLE
Q-002 purge=ACTIVE_HOLD
Q-003 purge=WITHIN_RETENTION
Q-004 purge=WITHIN_RETENTION
Q-005 purge=ALREADY_PENDING
Q-006 purge=ALREADY_PURGED
Q-005 complete=false, Q-006 complete=true
```

### 21.3. Tại sao `APPROVAL_VALID_MORE_GATES_REQUIRED` không phải `ALLOW_READ_NOW`?

Approval được kiểm về actor/action/item/purpose/time, nhưng production còn phải kiểm **session, object version, token lifetime, storage IAM, DLP, no revocation, side effects**, và ghi access event. Trả `ALLOW_READ_NOW` từ hàm thuần logic có thể khiến người mới học tưởng chỉ một approval record đủ để lấy raw bytes. **Trong bài này, không action nào thực sự đọc raw hoặc chạy replay.**

### 21.4. Java demo không phải hệ thống xác thực hoàn chỉnh

- Actors/grants/holds được hardcode, chưa tích hợp identity provider hoặc kiểm chữ ký phê duyệt.
- Policy role trong code tương đương **materialized entitlements**; không có service roles, privileged commands hoặc deny overrides.
- Không có row lock/transaction chống race hold/purge, không có object token/ACL thực.
- Receipt `evidenceRef` là chuỗi minh họa; chưa kiểm storage provider signature, exact object version hoặc trạng thái backups.
- `NOT_APPLICABLE` giả định inventory đã được review; production phải có basis có thẩm quyền.
- Java dùng `Instant` UTC và exact durations của fixture; không áp nếu policy dùng calendar dates/time zones khác.
- Không có external legal policy interpretation hoặc data-subject request processing.
- `PURGED` được đưa vào fixture như input; muốn chứng nhận thực tế phải chứng minh **cả bytes/lifecycle** chứ không tin một enum.
- Không tạo/tải xuống file, không xuất dữ liệu nhạy cảm và không tự xóa gì.

**Mục tiêu là kiểm logic nhất quán giữa SQL và Java**, không chứng nhận đã triển khai chính sách bảo mật/retention production.

## 22. Quản trị thay đổi chính sách và tránh retention drift

### 22.1. Các phiên bản chính sách không phải là cấu hình tùy ý

Một thay đổi như:

```text
HIGH-DEMO-V1: 7 days from quarantined_at
HIGH-DEMO-V2: 3 days from quarantined_at
```

không có nghĩa platform được tự chạy:

```sql
-- ANTI-PATTERN: thay mọi TTL đã ghi mà không có policy
-- applicability, legal review và transition safeguards.
UPDATE dq_gov_quarantine_items
SET retain_until=quarantined_at+INTERVAL '3 days'
WHERE classification='HIGH';
```

Điều đó có thể khiến bản ghi bị xóa trước thời hạn bắt buộc đang áp dụng, hoặc trái **hold/ongoing request/policy transition**. Mỗi thay đổi cần:

1. Policy owner và legal/privacy approval nếu liên quan.
2. Effective time và **applies-to-new-only** hay **retroactive migration** có lý do rõ.
3. Impact analysis: bao nhiêu items đổi hạn, bao nhiêu holds, bao nhiêu tasks pending.
4. Dry run và danh sách chính xác các item IDs/versions sẽ thay đổi.
5. Plan chuyển tiếp, owner, notification, rollback phù hợp (không hứa rollback bytes đã xóa).
6. Test ngưỡng thời gian, policy precedence và audit artifact.
7. Sau deploy, compare expected policy decisions với actual stored deadlines.

### 22.2. Không tự tăng TTL khi thay tenant hoặc đổi data classification

Nếu một item từ `INTERNAL` được phân loại lại thành `HIGH`, điều đó có thể nghĩa **quyền phải hạn chế hơn và hạn lưu thay đổi**. Không được mặc định giữ TTL 14 ngày hay tự xóa về 7 ngày thiếu policy migration. Cần ghi:

```text
old_classification and evidence
new_classification and approval
effective_at
old_retention_decision + original_deadline
new_retention_decision if policy applies
access revocation/change impact
purge task and downstream copy implications
```

Trong mọi trường hợp, **không cho quyền truy cập tăng tự động** chỉ vì đổi classification. Chuyển tenant owner cần cập nhật object IAM, grants, RLS, search index ACL và audit; không chỉ `UPDATE tenant_id`.

### 22.3. Test policy ở ranh giới giờ

Với Q-004:

```text
retain_until = 2026-12-20 12:00:00Z

2026-12-20 11:59:59Z:
  may satisfy TIME_CONDITION

2026-12-20 12:00:00Z:
  expired, routine access DENY

2026-12-20 12:00:01Z:
  expired, purge eligibility depends on hold/state
```

Predicate chuẩn trong bài là **`as_of < retain_until`** cho phục vụ, **`as_of >= retain_until`** cho đánh giá hết hạn. Nếu dùng `<=` ở cả hai nơi sẽ có một khoảnh khắc data vừa còn được xem vừa đủ điều kiện purge.

### 22.4. Clock skew và replica lag

Nên dùng một nguồn thời gian nhất quán (database UTC clock hoặc time service đáng tin) cho quyết định, không trộn browser/device clock với DB timestamp. Các replica có thể chậm cập nhật `PURGE_PENDING`/grant revoked; nếu policy đòi revoke tức thời, đưa quyết định qua **authoritative authorization gateway** hoặc consistency model đủ mạnh.

Một JWT/URL chứa expiry có thể hết hạn đúng giờ nhưng service clock lệch; theo dõi clock synchronization, token TTL, trust boundary và enforce từ phía server. **Không đẩy quyền quyết định retention sang client**.

### 22.5. Lịch sử hết hạn không được xóa khi có hold

Một held item có thể có:

```text
original_retain_until = 2026-12-08 11:00Z
active_hold_since      = 2026-12-05 09:00Z
hold_review_due_at     = 2026-12-20 09:00Z
current_purge_allowed  = false
routine_raw_read       = false
```

Các trạng thái hợp lý cùng lúc, không mâu thuẫn. Nếu hold release lúc 21/12, `retain_until` không chuyển thành 28/12; item đã quá hạn và cần xếp lịch purge theo policy.

## 23. Giám sát vận hành và SLI/SLO liên quan quarantine

### 23.1. Mỗi metric phải có nghĩa và grain

| Metric | Grain/đơn vị | Ý nghĩa |
| --- | --- | --- |
| `quarantine_items_active_n` | Distinct item keys | Bao nhiêu item state=QUARANTINED |
| `quarantine_items_expired_unheld_n` | Distinct eligible keys | Bản ghi quá hạn không hold vẫn ở QUARANTINED |
| `quarantine_items_expired_held_n` | Distinct held keys | Quá TTL nhưng có approved hold |
| `quarantine_hold_review_overdue_n` | Distinct holds | Đã qua review_due_at và chưa release/review |
| `quarantine_purge_pending_n` | Distinct items | Đã khóa đọc, xóa chưa hoàn tất |
| `quarantine_purge_error_n` | Distinct tasks | Có lỗi storage delete cần xử lý |
| `quarantine_purge_required_steps_complete_pct` | Required component tasks | Tỷ lệ có verified receipts, theo scope hợp lệ |
| `quarantine_purge_completion_latency_seconds` | Task lifecycle | Thời gian từ eligible/queued tới verified |
| `quarantine_expired_payload_access_denied_n` | Access decisions | Yêu cầu đọc sau hạn bị từ chối |
| `quarantine_cross_tenant_denied_n` | Access decisions | Cảnh báo cố truy khác tenant (restricted reporting) |
| `quarantine_raw_export_n` | Approved export operations | Số bản export/recipients có lifecycle |
| `quarantine_replay_approval_coverage_pct` | Replay operations | Run có approval/idempotency/source evidence |
| `quarantine_audit_collector_freshness_seconds` | Telemetry | Audit collector có còn nhận được events |

**Không** đặt `item_id`, `customer_id` hoặc email vào metric label để debug; điều đó gây high cardinality và có thể lộ PII. Metric với 0 events khi collector đã dừng phải được phân biệt `UNKNOWN/MONITOR_STALE` với “không có yêu cầu vi phạm”.

### 23.2. Policy/SLO không được tự bịa làm luật

Ví dụ một tổ chức **có thể** đặt mục tiêu vận hành:

```text
100% routine read denied at or after retain_until
100% active holds have current authorization
100% PURGED declarations have required receipts
95% eligible purge tasks verified within 24 hours
all purge failures routed to an on-call owner
```

Đây là **đề xuất kiểm soát minh họa**, không phải chuẩn pháp lý mặc định. SLO 95% không trao quyền giữ 5% dữ liệu quá hạn trái nghĩa vụ; nó chỉ là mục tiêu theo dõi đội vận hành. **Hard privacy/retention gate vẫn có thể yêu cầu chặn truy cập 100%**, bất kể dashboard trung bình đạt.

### 23.3. SQL đo độ trễ backlog theo cutoff

```sql
WITH clock AS (
    SELECT TIMESTAMPTZ
        '2026-12-10 12:00:00+00' AS as_of
)
SELECT
    q.item_id,q.lifecycle_state,
    q.retain_until,q.purge_requested_at,
    EXTRACT(EPOCH FROM (
        c.as_of-q.retain_until
    ))::bigint AS seconds_since_retention_deadline,
    CASE
        WHEN q.purge_requested_at IS NULL
            THEN NULL
        ELSE EXTRACT(EPOCH FROM (
            c.as_of-q.purge_requested_at
        ))::bigint
    END AS seconds_since_purge_requested
FROM dq_gov_quarantine_items AS q
CROSS JOIN clock AS c
WHERE q.retain_until<=c.as_of
  AND q.lifecycle_state<>'PURGED'
ORDER BY q.retain_until;
```

Q-001, Q-002 và Q-005 có tuổi hết hạn dương. Q-002 có hold active nên **không tính chung vào SLA purge eligible**. Sau claim, Q-001 có `purge_requested_at=as_of`; Q-005 đã pending từ trước, có `seconds_since_purge_requested>0`. Không dùng metrics theo `CURRENT_TIMESTAMP` trộn với fixture as-of nếu muốn tái lập kết quả.

### 23.4. Phân đoạn chất lượng và tuân thủ

Các metric nên có **aggregates** theo:

```text
approved policy_version
classification bucket
tenant grouping where authorized
dataset family
error category / source system
purge component class
age band and hold state
```

Một tenant có 1 item HIGH bị giữ có thể là dữ liệu nhạy cảm dù chỉ hiển thị count; kiểm **aggregation suppression/small-cell privacy** khi cần. Không xuất dashboard cross-tenant cho mọi business users.

### 23.5. Những tín hiệu không thay thế nhau

```text
retention gate PASS ≠ DQ rule PASS
no access DENY events ≠ nobody tried access
purge request queued ≠ bytes removed
database row removed ≠ object version deleted
object delete acknowledged ≠ backups/copies verified
hold active ≠ raw read authorized
source record replayed ≠ revalidation PASS
quarantine empty ≠ source data complete/valid
```

Một dashboard chỉ hiển thị `quarantine_item_count=0` có thể là do **pipeline không thu nhận được bản ghi lỗi**, do all items expired, do collector stale hoặc do log bị mất. Cần source/manifest/check coverage từ các chương DQ khác, không dùng quarantine size làm chất lượng nguồn.

## 24. Runbook xử lý xóa không hoàn tất và quyền truy cập sai

### 24.1. Khi có item quá hạn nhưng còn QUARANTINED

Ví dụ Q-001:

1. Xác nhận `retain_until`, policy version, classification, source clock và as-of.
2. Kiểm active holds/restrictions trong cùng transaction, không dựa vào cached flags.
3. Xác minh item chưa được purge/claim ở worker khác.
4. Chặn routine access ngay tại gateway dựa trên deadline, dù task chưa chạy.
5. Claim `PURGE_PENDING` và tạo outbox/task, required component inventory.
6. Xóa theo backend adapters có idempotency, lưu receipts.
7. Đối soát đủ representations, scrub locators, ghi PURGED/tombstone.
8. Đo độ trễ và điều tra nguyên nhân backlog, không tăng TTL chỉ để làm dashboard xanh.

### 24.2. Khi object deletion timeout

Ví dụ Q-005:

```text
Incident category: PURGE_PARTIAL_FAILURE
Item: Q-005 (restricted reference)
Source policy: HIGH-DEMO-V1, expired
Serving state: blocked (PURGE_PENDING)
Required receipts: 2/3 verified
Failed component: QUARANTINE_OBJECT
Known error: OBJECT_DELETE_TIMEOUT
Unknown: actual object state after timeout
Immediate owner: storage deletion on-call
```

Hành động:

- Xác minh object key+version từ task đã claim, không dựa trên arbitrary caller input.
- Dùng provider API kiểm state/versioning, không đọc raw payload để “xem còn không” nếu không cần.
- Retry delete idempotent với backoff và explicit attempt IDs.
- Kiểm permissions, bucket policy, immutable/object-lock settings và storage retention conflict.
- Khi đã có **verified deletion receipt**, kiểm các required components còn lại.
- Cho independent verifier xác nhận trước khi chuyển `PURGED`.
- Nếu không thể xóa do nghĩa vụ lưu/immutable store, escalation legal/security với bằng chứng và **trạng thái đúng**, không giả SUCCESS.

### 24.3. Khi một người thấy dữ liệu TENANT-B

Nếu analyst-a đọc được metadata/payload Q-003 trong khi chỉ được TENANT-A:

1. Cô lập/revoke session, URL tokens hoặc grants bị lạm dụng theo policy.
2. Ghi event thời gian, resource/version, entitlement/role/tenant path.
3. Xác định API/RLS/object IAM/caches/search layers nào cho phép vượt tenant.
4. Kiểm scope thực tế của dữ liệu đã được phục vụ hoặc exported, không chỉ đếm HTTP requests.
5. Thông báo security/privacy/tenant owner theo incident policy nếu cần.
6. Khắc phục nguyên nhân, bổ sung negative cross-tenant tests và monitor.
7. Không copy raw PII sang postmortem; dùng restricted evidence refs.

**Không gộp privacy access incident vào “data invalid count”**; đây là một loại incident quản trị/bảo mật khác với rule FAIL, dù cùng bắt nguồn từ hệ thống quarantine.

### 24.4. Khi hold quá hạn review

Một `review_due_at` bị bỏ qua không có nghĩa hệ tự được xóa ngay hay tự kéo hold vô hạn. Cần:

1. Alert tới authorized hold owner/reviewer, ghi overdue duration.
2. Xác minh hold có còn lawful/approved basis, scope và nhiệm vụ bảo toàn.
3. Đóng/release hoặc gia hạn có approval mới theo policy.
4. Khi release, đánh giá retention expiry và schedule purge nếu quá hạn.
5. Rà các backups/copies được giữ theo hold để áp cùng release decision.

### 24.5. Không đánh đổi quyền riêng tư để tăng tốc RCA

Một đội data engineering muốn tải toàn bộ quarantine để debug nhanh có thể:

- Bắt đầu bằng **sample đã redacted** hoặc synthetic reproduction.
- Dùng secure enclave/controlled viewer thay raw download.
- Lấy record IDs theo scope case và purpose, không bulk extract toàn tenant.
- Nếu vẫn cần raw, áp export approval cụ thể, DLP và expiration.
- Ghi audit/lineage từ findings tới corrected pipeline mà không nhân payload copies.

**Một mô hình vận hành tốt giảm số lần phải truy raw**, không chỉ tăng tốc cấp quyền raw.

## 25. Kiểm thử chính hệ thống governance

### 25.1. Test quyền truy cập như logic business quan trọng

Một regression suite nên có **positive tests** (người đúng scope được xem metadata hợp lệ) và **negative tests** (cross-tenant, expired, revoked grant, wrong purpose, pending delete, unauthorized export). Nếu chỉ có negative tests, policy có thể deny mọi request mà vẫn PASS; nếu chỉ có positive tests, policy có thể allow tất cả.

### 25.2. Test retention tại đúng thời điểm

```text
Given item.retain_until = 2026-12-20T12:00:00Z

At 11:59:59Z:
  time gate may pass (subject to all other ABAC)

At 12:00:00Z:
  routine access denied
  purge eligibility if no hold + correct state

At 12:00:01Z:
  routine access still denied

If approved hold active:
  purge not eligible
  routine access still denied after expiry
```

### 25.3. Test lifecycle completion bằng mutation

```text
Object receipt missing:
  PURGE_PENDING, not PURGED

Receipt exists but wrong object version:
  not verified

Search+cache verified, object ERROR:
  not verified

Missing required component from manifest:
  not verified

Optional DLQ marked N/A without inventory basis:
  not verified

All required receipts authenticated and matches scope:
  may proceed to final verification transaction
```

Một test chỉ đọc `task_state='VERIFIED'` nhưng không kiểm components không chứng minh policy đúng. Một test chỉ nhìn object delete return code không kiểm backups/index cũng chưa đủ.

## 26. Ma trận 90 tình huống kiểm thử phân quyền và retention

Mỗi tình huống phải ghi **policy version, classification, role/grant, item/tenant, purpose, as-of, expected decision, evidence**. Các tests bên dưới dùng policy/demo fixtures; không tự xác lập thời hạn pháp lý cho tổ chức thật.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | analyst-a có grant metadata Q-004, còn hạn | `ALLOW_BASE_SCOPE` |
| T02 | analyst-a không có raw grant Q-004 | Deny; metadata permission không truyền sang raw |
| T03 | analyst-a truy Q-003 của TENANT-B | Deny generic, không lộ item existence |
| T04 | analyst-b truy metadata Q-003 đúng scope | Allow trong hạn |
| T05 | analyst-a metadata Q-001 sau hạn | `DENY_RETENTION_EXPIRED` |
| T06 | analyst-a metadata Q-002 quá hạn có hold | Deny routine access |
| T07 | analyst-a metadata Q-005 purge pending | `DENY_ITEM_NOT_SERVEABLE` |
| T08 | analyst-a metadata Q-006 purged | `DENY_ITEM_NOT_SERVEABLE` |
| T09 | resolver-a REQUEST_REPLAY Q-004 | Chỉ `ALLOW_REQUEST_ONLY` |
| T10 | resolver-a muốn RUN_REPLAY bằng REQUEST_REPLAY grant | Deny vì sai action |
| T11 | raw-reader-a có raw grant nhưng chưa approval | `NEEDS_SEPARATE_PRIVILEGED_APPROVAL` |
| T12 | raw-reader-a có grant + approval độc lập đúng Q-004 | Precheck approved; còn IAM/session gates |
| T13 | raw approval đúng item nhưng hết hạn | Không dùng approval; deny privileged operation |
| T14 | approval do chính requester tự duyệt | Reject theo separation of duties |
| T15 | approval đúng Q-004 nhưng action EXPORT thay READ | Không dùng để export |
| T16 | approval đúng action nhưng purpose khác | Deny, purpose-bound |
| T17 | actor đổi tenant qua client request parameter | Server dùng authenticated tenant, không cho vượt scope |
| T18 | actor có grant TENANT-A nhưng muốn đọc TENANT-B | Deny kể cả classification INTERNAL |
| T19 | actor đúng tenant sai case_id | Deny |
| T20 | actor đúng case sai dataset_id | Deny |
| T21 | actor clearance INTERNAL đọc HIGH | Deny |
| T22 | actor clearance HIGH đọc INTERNAL đúng scope | Có thể allow nếu các gates khác đúng |
| T23 | grant revoked trước as-of | Deny |
| T24 | grant valid_from sau as-of | Deny |
| T25 | grant valid_until đúng bằng as-of | Deny, upper bound exclusive |
| T26 | grant thiếu approval audit/ref theo policy | Deny/needs review |
| T27 | item classification NULL/unknown | Deny by default, không đoán INTERNAL |
| T28 | policy service unavailable | Fail closed, alert, không fallback allow |
| T29 | một item có state UNKNOWN ngoài enum | Reject/incomplete context, không serve |
| T30 | `as_of < retain_until` 1 giây | Time condition pass nhưng phải kiểm ABAC |
| T31 | `as_of = retain_until` | Routine access deny |
| T32 | `as_of > retain_until` | Routine access deny |
| T33 | Q-001 expired/unheld/quarantined | Eligible purge |
| T34 | Q-002 expired/active approved hold | Purge blocked, hold review tracked |
| T35 | Q-003 INTERNAL within 14-day retention | Not eligible purge |
| T36 | Q-004 INTERNAL within 14-day retention | Not eligible purge |
| T37 | Q-005 expired and already PURGE_PENDING | Không claim new task theo logic demo |
| T38 | Q-006 state PURGED | Không tạo purge task mới |
| T39 | Hold Q-002 được release sau TTL | Eligible ngay khi release và không hold khác |
| T40 | Hold release trước TTL | Không purge trước original deadline |
| T41 | Hold bị self-approved | Governance reject / review |
| T42 | Hold không có basis/approval version | Không coi valid hold |
| T43 | Hold review_due quá hạn nhưng chưa release | Escalate; không tự âm thầm xóa |
| T44 | Người điều tra tự cập nhật retain_until khi xem | Policy violation |
| T45 | Replay tạo duplicate quarantine copy và reset TTL vô hạn | Reject/flag retention evasion |
| T46 | Policy HIGH 7 ngày từ quarantined_at | Retain_until đúng +168 hours |
| T47 | Policy INTERNAL 14 ngày từ quarantined_at | Retain_until đúng +336 hours |
| T48 | Dùng source_event_at thay quarantined_at | Clock basis mismatch detected |
| T49 | Dùng local date thay exact UTC hour policy | Boundary test fail |
| T50 | Policy V2 rút TTL có hiệu lực vào quá khứ chưa review | Migration/approval gate deny |
| T51 | Policy V2 tăng TTL chỉ bằng config flag | Không tự gia hạn items đã tồn tại |
| T52 | Chuyển classification INTERNAL→HIGH | Re-evaluate ACL/retention via approved transition |
| T53 | Grant HIGH cấp raw read toàn tenant không case scope | Least-privilege test fail |
| T54 | Same signed URL sống sau khi access revoked | Token lifetime/revocation test fail |
| T55 | Object store cho phép đọc Q-003 dù DB RLS deny | Cross-layer authorization incident |
| T56 | Connection pool giữ tenant A context cho tenant B request | Tenant isolation test fail |
| T57 | Service account có quyền đọc raw khi chỉ purge | Separation-of-duties fail |
| T58 | UI ẩn button raw nhưng API vẫn trả bytes | Backend authorization fail |
| T59 | API trả payload_object_ref trong metadata response | Sensitive locator disclosure |
| T60 | Bulk export không có destination/recipient lifecycle | Export governance reject |
| T61 | Replay chạy khi only REQUEST_REPLAY grant | Deny execution; require approved run |
| T62 | Replay đúng approval nhưng source expired | Deny ordinary replay |
| T63 | Replay retry dùng idempotency key khác mỗi lần vô cớ | Duplicate processing risk / gate fail |
| T64 | Payload bị đưa vào logs/trace/metrics | Privacy/security test fail |
| T65 | Metric label dùng item_id/email | High cardinality/privacy control fail |
| T66 | Access DENY event ghi raw payload | Audit sanitization fail |
| T67 | Retention sweeper chọn Q-001 | Chỉ eligible item, no hold |
| T68 | Sweeper chọn Q-002 khi hold active | Hold/purge race test fail |
| T69 | Hai sweepers cùng claim Q-001 | Row-lock/idempotency phải ngăn double task |
| T70 | Hold approval chạy đồng thời với purge claim | Shared locking/serialization strategy required |
| T71 | Claim purge chỉ đổi state và enqueue task | Không báo bytes deleted |
| T72 | Q-005 có SEARCH và CACHE receipts, OBJECT ERROR | Không được mark PURGED |
| T73 | Object delete timeout | State unknown, recheck provider/idempotent retry |
| T74 | Delete marker có nhưng previous object version vẫn tồn tại | Not verified deleted for all required versions |
| T75 | Receipt thiếu đúng object/version ID | Not verified, reject |
| T76 | Required component row bị thiếu trong plan | Not verified even if BOOL_AND returns true |
| T77 | Optional DLQ NOT_APPLICABLE không có basis | Not verified |
| T78 | Q-006 có 3/3 required receipts theo approved fixture | Verified in demo scope; actual provider attestations still required |
| T79 | Q-006 PURGED nhưng payload locator vẫn còn | Scrubbing/integrity control fail |
| T80 | Q-005 biến mất khỏi UI, object vẫn tồn tại | Không claim physical deletion |
| T81 | Backup giữ raw beyond primary object deletion | Backup lifecycle/restore restriction must be recorded |
| T82 | Khôi phục backup làm Q-005 sống lại | Tombstone/re-erase before restore serving |
| T83 | Purge receipt bị client tự tạo | Reject untrusted evidence |
| T84 | Task state VERIFIED nhưng required component ERROR | Audit inconsistency / do not mark item PURGED |
| T85 | Metrics không nhận mới vì collector chết | Monitor state UNKNOWN/STALE, not healthy zero |
| T86 | Quarantine item count=0 vì ingestion fail | Source/manifest checks detect pipeline blindness |
| T87 | Access log chỉ ghi ALLOW | Missing DENY/abuse audit coverage |
| T88 | Break-glass approval hết hạn nhưng token còn sống | Revoke/short-lived capability test fail |
| T89 | Legal hold cho delete nhưng investigator dùng làm export approval | Deny: purposes and actions separate |
| T90 | Item xóa xong nhưng audit tombstone còn raw PII | Deletion/privacy lifecycle fail |

### 26.1. Ba mutation tests quan trọng

**Mutation A — hold không phải quyền đọc:** Đưa Q-002 vào một hold hợp lệ rồi yêu cầu READ_RAW sau `retain_until`. Test phải **DENY routine access** và **không cho purge** cho tới khi release hold; một trong hai điều kiện sai là bug.

**Mutation B — đã xóa index nhưng chưa xóa object:** Đặt `SEARCH_INDEX=VERIFIED_DELETED`, `CACHE=VERIFIED_DELETED`, `QUARANTINE_OBJECT=ERROR`. Test phải **không chuyển PURGED** và giữ task trạng thái chưa hoàn tất.

**Mutation C — quyền đúng role nhưng sai tenant:** Cho analyst-a một grant VIEW_METADATA TENANT-A rồi gọi endpoint Q-003 của TENANT-B; test phải **DENY ngay cả khi item còn hạn** và không lộ raw metadata qua error message.

### 26.2. Kiểm cả ALLOW hợp lệ để tránh policy khóa tất cả

Một bộ kiểm thử chỉ có negative cases sẽ PASS dù code `return DENY` cho mọi request. Phải có `analyst-a VIEW_METADATA Q-004` và `analyst-b VIEW_METADATA Q-003` là positive cases trong hạn, để chính sách vẫn hỗ trợ **data quality investigation hợp lệ**.

## 27. Bài tập thực hành

### 27.1. Nhóm A — quyền và phân loại dữ liệu

1. Vì sao quarantine không nên được coi là kho “data lỗi ai cũng được xem” dù phục vụ debug?
2. Phân biệt `VIEW_METADATA`, `VIEW_REDACTED_EVIDENCE`, `READ_RAW_PAYLOAD` và `EXPORT_RAW`. Vì sao không nên gộp thành `can_view`?
3. Với Q-004, analyst-a được phép VIEW_METADATA nhưng không có READ_RAW grant. Quyết định đúng ở thời điểm 10/12 12:00 UTC?
4. Với Q-003, analyst-a cùng vai trò investigator nhưng thuộc TENANT-A. Q-003 vẫn còn TTL; có được xem không?
5. Analyst-b có grant đúng Q-003. Còn những yếu tố nào phải kiểm ngoài tenant và grant?
6. Nếu Q-002 đang active hold và đã hết hạn, hold có trao quyền xem raw không? Vì sao?
7. Vì sao quyền `REQUEST_REPLAY` của resolver-a chưa đủ quyền `RUN_REPLAY`?
8. Một actor có `READ_RAW_PAYLOAD` grant nhưng muốn tải file sang laptop. Có được phép `EXPORT_RAW` mặc định không?

### 27.2. Nhóm B — thời hạn lưu, hold và time boundary

9. Tính `retain_until` cho một item HIGH quarantine lúc `2026-12-01T10:00:00Z` theo TTL 168 giờ.
10. Tính `retain_until` của Q-004 nếu policy INTERNAL là 336 giờ từ `quarantined_at`.
11. Tại `retain_until` chính xác, predicate nào cho phép đọc routine và predicate nào đánh giá expired?
12. Liệt kê tình trạng custody của Q-001 đến Q-006 tại `2026-12-10T12:00:00Z`.
13. Có bao nhiêu item quá hạn mà vẫn `QUARANTINED` không có hold, có hold, `PURGE_PENDING` và `PURGED` trong fixture trước khi claim?
14. Nếu hold Q-002 được release vào `2026-12-21 09:00 UTC`, có tự gia hạn TTL lên `2026-12-28` không?
15. Có nên tự xóa Q-002 khi `review_due_at` đến mà chưa ai review/release không?
16. Nếu chính sách HIGH đổi từ 7 ngày còn 3 ngày, có được cập nhật hàng loạt `retain_until` của mọi item cũ không? Những bước cần có?

### 27.3. Nhóm C — PostgreSQL kiểm authorization và retention

17. Viết SQL tìm các item `QUARANTINED` đã expired, **không có approved active hold** ở as-of của fixture.
18. Viết SQL liệt kê các holds còn active tại as-of, kèm item và hạn review.
19. Viết SQL đo các item còn `QUARANTINED` nhưng deadline đã qua, phân biệt có và không có hold.
20. Viết SQL kiểm `retain_until` khớp `quarantined_at + retain_hours` trong policy version.
21. Mô tả cách truy vấn/decision engine từ chối analyst-a đọc Q-003 mà không lộ existence của Q-003 qua lỗi.
22. Vì sao policy RLS `tenant_id = current_setting('app.trusted_tenant_id')` không tự đủ để kiểm raw read?
23. Viết SQL liệt kê các grants còn hiệu lực cho actor `analyst-a` ở `2026-12-10 12:00 UTC` mà không trả raw object references.
24. Viết SQL nhóm audit events theo `decision,reason_code` của fixture và tính bao nhiêu ALLOW/DENY.

### 27.4. Nhóm D — purge tasks, receipts và khôi phục

25. Vì sao Q-005 phải giữ `PURGE_PENDING` khi search/index và cache đã xóa thành công?
26. Một backend delete trả timeout. Có thể kết luận object chắc chắn còn tồn tại hay chắc chắn đã bị xóa không?
27. Viết SQL kiểm một task có bao nhiêu required components, bao nhiêu verified và liệu đủ năm component entries của demo không.
28. Vì sao `BOOL_AND(required_steps_ok)` có thể gây PASS giả nếu một component row cần thiết không tồn tại?
29. Nếu Q-001 được claim đúng, có thay đổi nào xảy ra ngay trong SQL transaction? Điều gì **chưa** xảy ra?
30. Vì sao `FOR UPDATE SKIP LOCKED` không tự giải quyết race giữa legal hold approval và purge?
31. Khi object storage có versioning, xóa “latest delete marker” có đủ chứng minh mọi bytes payload không còn không?
32. Hãy liệt kê ít nhất năm nơi/lớp cần xem xét trong inventory xóa ngoài PostgreSQL quarantine metadata.

### 27.5. Nhóm E — vận hành, quyền riêng tư và DQ workflow

33. Một user đưa Q-004 raw payload vào log để dễ debug. Vì sao điều này tạo một vấn đề retention thứ hai?
34. Quarantine có `0` bản ghi hôm nay có chắc chứng minh source data hoàn toàn hợp lệ không? Cần đối chiếu gì?
35. `Q-001 expired_unheld=1`, `Q-002 expired_held=1`, `Q-005 purge_pending=1`. Những số này có cùng ý nghĩa về SLA xóa không?
36. Replay Q-004 thành một pipeline mới có tự tạo thời hạn mới cho raw payload gốc không? Cần điều gì để tránh “giữ bằng retry”?
37. Vì sao `SUCCEEDED` của nhiệm vụ `DELETE object` không đủ là `PURGED` trong hệ có nhiều storage?
38. Một operator tự tạo raw-read grant và approval cho mình trong một incident. Control nào cần phát hiện?
39. Nếu backup được restore sau khi item đã PURGED, cần làm gì trước khi bản khôi phục phục vụ request?
40. Hãy đề xuất một báo cáo quản trị quarantine ngắn có **quyền truy cập, retention, active holds, purge errors, verified deletions, scope/unknowns, owner và việc cần làm**.

## 28. Đáp án hướng dẫn

### 28.1. Nhóm A — câu 1–8

1. Quarantine có thể chứa **PII, raw source values, sensitive free text, tokens hoặc corrupted payloads**; nó vẫn thuộc dữ liệu có chủ sở hữu, classification và purpose controls. Debug không tự có cơ sở dùng hoặc lưu vô hạn.
2. `VIEW_METADATA` chỉ xem trạng thái/mã lỗi; `VIEW_REDACTED_EVIDENCE` xem một phần evidence an toàn; `READ_RAW_PAYLOAD` truy bytes nguyên bản; `EXPORT_RAW` tạo bản sao ngoài vùng bảo vệ. Mỗi action có **rủi ro và approval/retention khác**; `can_view=true` dễ cấp quyền vượt cần thiết.
3. `ALLOW_BASE_SCOPE` cho VIEW_METADATA nếu identity/session và các gates khác thỏa; `READ_RAW_PAYLOAD` của analyst-a **DENY_NOT_AUTHORIZED_OR_NOT_FOUND` vì chưa có raw entitlement. Q-004 chưa hết hạn không đủ trao raw quyền.
4. **Không.** Tenant mismatch ⇒ deny, trả thông báo không lộ sự tồn tại. Mọi logic business/grant phải lấy tenant từ **trusted server identity**, không tin request parameter.
5. Kiểm **dataset/case assignment, action, purpose, classification clearance, grant valid_from/valid_until/revocation, item state/retention, authenticated session, any higher-priority deny** và backend/object IAM. RLS tenant alone chưa đủ.
6. **Không.** Hold được phê duyệt để ngăn purge/bảo toàn, không tự cấp raw access. Q-002 đã expired nên **routine access vẫn deny**; privileged evidence access nếu policy cho phép phải có quy trình riêng.
7. `REQUEST_REPLAY` chỉ cho phép **đề xuất**; `RUN_REPLAY` cần approval độc lập, exact source/version, idempotency, destination, side-effect controls, revalidation và kiểm state/TTL lại ngay trước thực thi.
8. **Không.** `EXPORT_RAW` tạo một bản sao và nghĩa vụ retention riêng, cần entitlement/approval, authorized destination, DLP, encryption, audit và deletion plan. Quyền xem trong controlled viewer không tự là quyền gửi file đi.

### 28.2. Nhóm B — câu 9–16

9. `2026-12-01T10:00:00Z + 168 giờ = 2026-12-08T10:00:00Z`. Quyền routine hết ngay tại mốc đó nếu policy dùng upper bound exclusive.
10. `2026-12-06T12:00:00Z + 336 giờ = 2026-12-20T12:00:00Z`.
11. Routine-time gate `as_of < retain_until`; expired condition `as_of >= retain_until`. **Tại đúng mốc bằng nhau**, không phục vụ routine nữa; purge còn phụ thuộc hold và lifecycle state.
12. Q-001 **expired eligible purge**; Q-002 **expired with active hold**; Q-003 và Q-004 **within retention**; Q-005 **PURGE_PENDING incomplete**; Q-006 **PURGED recorded with fixture receipts**.
13. Trước claim: **1 expired/unheld QUARANTINED** (Q-001), **1 expired/held QUARANTINED** (Q-002), **1 PURGE_PENDING** (Q-005), **1 PURGED** (Q-006). Q-003/Q-004 chưa hết hạn.
14. **Không.** Release hold làm **hết lý do tạm giữ**, nhưng original `retain_until=2026-12-08T11:00Z` vẫn là hạn gốc. Với item đã quá hạn và không có hold khác, cần đánh giá purge ngay theo policy.
15. **Không tự xóa chỉ vì review_due_at đã qua** nếu hold còn có hiệu lực pháp lý/chính sách. Escalate đến hold owner và reviewer, kiểm basis, release/extend có approval; không để hold bỏ qua review vô thời hạn.
16. Không cập nhật hàng loạt thiếu authority. Cần **policy owner approval, effective time, affected-items dry run, applicability/migration rule, hold/retention precedence, regression tests, recovery/evidence plan**. Bytes bị xóa thật không thể rollback chỉ bằng SQL.

### 28.3. Nhóm C — câu 17–24

17. SQL eligibility với cutoff cố định:

```sql
SELECT q.item_id
FROM dq_gov_quarantine_items AS q
WHERE q.lifecycle_state='QUARANTINED'
  AND q.retain_until
      <= TIMESTAMPTZ '2026-12-10 12:00:00+00'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_gov_holds AS h
      WHERE h.item_id=q.item_id
        AND h.approved_at
            <= TIMESTAMPTZ '2026-12-10 12:00:00+00'
        AND (
            h.released_at IS NULL
            OR h.released_at
                > TIMESTAMPTZ '2026-12-10 12:00:00+00'
        )
  );
```

**Kỳ vọng trước claim:** Q-001. Sau khi claim, không còn `QUARANTINED` eligible trong fixture; Q-001 đã PURGE_PENDING.

18. Holds active:

```sql
SELECT
    h.hold_id,h.item_id,
    h.approved_at,h.review_due_at
FROM dq_gov_holds AS h
WHERE h.approved_at
    <= TIMESTAMPTZ '2026-12-10 12:00:00+00'
  AND (
      h.released_at IS NULL
      OR h.released_at
          > TIMESTAMPTZ '2026-12-10 12:00:00+00'
  )
ORDER BY h.item_id;
```

**Kỳ vọng:** HOLD-002/Q-002, review_due 20/12 09:00 UTC. Trong hệ thật phải giới hạn người xem hold basis/actor identities.

19. Phân loại expired items theo hold:

```sql
SELECT
    q.item_id,
    CASE
        WHEN EXISTS (
            SELECT 1 FROM dq_gov_holds AS h
            WHERE h.item_id=q.item_id
              AND h.approved_at<=TIMESTAMPTZ
                  '2026-12-10 12:00:00+00'
              AND (
                  h.released_at IS NULL
                  OR h.released_at>TIMESTAMPTZ
                      '2026-12-10 12:00:00+00'
              )
        ) THEN 'EXPIRED_HELD'
        ELSE 'EXPIRED_UNHELD'
    END AS retention_state
FROM dq_gov_quarantine_items AS q
WHERE q.lifecycle_state='QUARANTINED'
  AND q.retain_until<=TIMESTAMPTZ
      '2026-12-10 12:00:00+00'
ORDER BY q.item_id;
```

**Kỳ vọng trước claim:** Q-001 EXPIRED_UNHELD và Q-002 EXPIRED_HELD. Sau claim, chỉ Q-002 còn `QUARANTINED` trong tập expired.

20. Kiểm deadline theo policy version:

```sql
SELECT
    q.item_id,p.policy_id,
    q.retain_until,
    q.quarantined_at
      + p.retain_hours*INTERVAL '1 hour'
        AS recomputed_deadline
FROM dq_gov_quarantine_items AS q
JOIN dq_gov_retention_policies AS p
  ON p.policy_id=q.policy_id
WHERE q.retain_until IS DISTINCT FROM
    q.quarantined_at
      + p.retain_hours*INTERVAL '1 hour';
```

**Kỳ vọng:** 0 rows. Cần bổ sung classification-policy match, effective date và transition decisions nếu làm production.

21. Kiểm quyền **trước khi đọc/trả existence**; item lookup nội bộ cũng phải guard tenant/case/action/purpose. Với actor không có entitlement, response dùng `DENY_NOT_AUTHORIZED_OR_NOT_FOUND`, không nói “đã tìm thấy Q-003 nhưng bạn khác tenant”, không trả classification/source IDs.
22. RLS tenant-only không kiểm classification clearance, assignment, purpose, expiry, hold, lifecycle, raw object IAM, export/replay approval; connection pool/custom session variable có thể bị spoof nếu không được quản lý. Cần **policy gateway + DB RLS + object IAM + auditing** đồng thời.
23. Grant metadata không chứa raw locator:

```sql
SELECT
    grant_id,tenant_id,dataset_id,case_id,
    action,allowed_purpose,max_classification,
    valid_until
FROM dq_gov_access_grants
WHERE principal_id='analyst-a'
  AND valid_from<=TIMESTAMPTZ
      '2026-12-10 12:00:00+00'
  AND valid_until>TIMESTAMPTZ
      '2026-12-10 12:00:00+00'
  AND (
      revoked_at IS NULL
      OR revoked_at>TIMESTAMPTZ
          '2026-12-10 12:00:00+00'
  )
ORDER BY grant_id;
```

**Kỳ vọng:** grant metadata/evidence cho Q-004 và grants metadata Q-001/Q-002/Q-005/Q-006. **Grant còn hiệu lực không đủ để phục vụ** vì item có thể expired/pending/purged.
24. Aggregate audit:

```sql
SELECT
    decision,reason_code,
    COUNT(*) AS events
FROM dq_gov_audit_events
GROUP BY decision,reason_code
ORDER BY decision,reason_code;
```

**Kỳ vọng:** **1 ALLOW** và **4 DENY** events trong fixture, phân theo `BASE_SCOPE_OK,NO_RAW_ENTITLEMENT,NOT_AUTHORIZED,RETENTION_EXPIRED,PURGE_PENDING`. Không suy có đúng năm requests thật ngoài fixture.

### 28.4. Nhóm D — câu 25–32

25. `Q-005` có `PURGE_PENDING` vì **QUARANTINE_OBJECT=ERROR**, mới **2/3 required components** có receipts thành công. Cache/search đã xóa nhưng object có thể còn bytes; `PURGED` cần **full authorized deletion scope** được xác minh.
26. **Không kết luận được từ timeout.** Request có thể chưa thực hiện, đã thực hiện nhưng reply mất, hoặc storage eventual consistency chưa phản ánh state. Cần kiểm exact object key+version, storage semantics, retry idempotently và authenticated receipt.
27. Đếm theo task:

```sql
SELECT
    t.item_id,
    COUNT(c.component) AS enumerated_components,
    COUNT(c.component) FILTER (
        WHERE c.required
    ) AS required_n,
    COUNT(c.component) FILTER (
        WHERE c.required
          AND c.step_state='VERIFIED_DELETED'
          AND c.receipt_ref IS NOT NULL
    ) AS verified_required_n,
    COUNT(c.component)=5
        AS demo_manifest_complete
FROM dq_gov_purge_tasks AS t
LEFT JOIN dq_gov_purge_components AS c
  ON c.purge_task_id=t.purge_task_id
GROUP BY t.item_id
ORDER BY t.item_id;
```

**Kỳ vọng sau khi claim Q-001:** Q-001 `5 components,3 required,0 verified`; Q-005 `5,3,2`; Q-006 `5,3,3`. Các receipts còn phải được kiểm origin/authenticity ngoài SQL.
28. Nếu query chỉ thấy hai component rows được đánh `VERIFIED_DELETED`, `BOOL_AND` trên **hai rows tồn tại** có thể trả true dù **component thứ ba bị thiếu**. Phải đối chiếu **expected component inventory** (ở demo đủ 5 rows) và item/object version scopes, không dùng tập actual làm mẫu số.
29. SQL claim chuyển Q-001 `QUARANTINED→PURGE_PENDING`, ghi `purge_requested_at`, tạo task `OPEN` và năm component `PENDING` **trong transaction**. **Không** gọi delete object, không ghi verified receipts, không scrub bytes. Investigator read phải bị khóa bởi state/TTL.
30. `SKIP LOCKED` chỉ ngăn **hai purge workers** cùng claim một item row đang bị khóa. Một hold approval ở bảng khác có thể chạy song song và commit sau khi purge đã nhìn thấy “no active hold”. Cần **cùng item lock/serialization**, policy coordination và recheck; xóa object ngoài DB transaction không thể rollback bằng SQL.
31. **Không.** Versioned object store có thể giữ previous versions dù xuất hiện delete marker. Cần version-aware deletion/retention policy và provider verification. Nếu có backup immutable hoặc key copies, phải mô tả scope/giới hạn đúng.
32. Ít nhất năm: **object storage**, **broker/DLQ topic**, **search index**, **cache**, **staging/temp storage**, **logs/traces**, **backups/replicas**, **export/download workspaces**, **replay/downstream derived copies**. Không phải mọi item đều có mọi nơi, nhưng `NOT_APPLICABLE` cần storage inventory basis.

### 28.5. Nhóm E — câu 33–40

33. Nếu log chứa raw Q-004, việc xóa bản gốc không xóa raw trong log. Log có quyền, retention, backup/export và search riêng; copy payload vào log là **tạo thêm một representation nhạy cảm** và có thể vi phạm minimization. Ghi safe reason code/trace + restricted evidence ref thay vì raw.
34. **Không.** Quarantine `0` có thể do không có dữ liệu đến, validator không chạy, alert collector ngừng hoặc pipeline nuốt lỗi. Cần independent source manifest/capture coverage, expected-rule evaluation coverage, DQ outcomes, last updated/monitor health.
35. Khác nhau: **expired_unheld=1** (Q-001) là ứng viên phải claim/purge; **expired_held=1** (Q-002) có approved hold ngăn purge nhưng cần review; **purge_pending=1** (Q-005) là deletion chưa verified và phải xử lý lỗi. Không cộng cả ba thành “3 vi phạm purge SLA”.
36. **Không tự tạo lại TTL của item gốc**. Replay Q-004 trước `retain_until` với đúng approval, source version, target và idempotency. Nếu tạo representation mới, chính sách phải quy định liệu dùng hạn gốc hay clock mới hợp lệ; tránh retry tạo item IDs mới vô hạn để giữ cùng PII.
37. `SUCCEEDED` của một delete adapter chỉ là bằng chứng **một component** theo semantics của adapter, chưa chứng minh search/cache/DLQ/backup/exports đã xử lý hoặc locator đã scrub. Cần expected component inventory và receipts/verification đầy đủ trước state PURGED.
38. **Separation of duties**, independent approval check (`requester != approver`), immutable access/policy change audit, JIT TTL, reviewer alert, no ability for same operator to grant+approve+erase evidence. Nếu có break-glass, cần event recording và hậu kiểm độc lập.
39. Trước khi restore phục vụ request, **replay deletion tombstones/retention decisions**, re-enforce actor authorization, kiểm object copies đã xóa/expired, re-delete hoặc block restore outputs theo policy. Không để Q-006 xuất hiện lại vì backup cũ.
40. Một mẫu report có thể là:

```text
Data product: orders-v1 quarantine (demo)
Policy basis: HIGH-DEMO-V1 168h;
              INTERNAL-DEMO-V1 336h
Evaluation as-of: 2026-12-10T12:00:00Z

Inventory:
  6 items total in fixture
  Q-001: expired, unheld, ready for purge claim
  Q-002: expired, approved hold, review due 20/12
  Q-003/Q-004: within TTL, access still ABAC-scoped
  Q-005: PURGE_PENDING, required receipts 2/3
  Q-006: PURGED, required receipts 3/3

Access:
  analyst-a VIEW_METADATA Q-004 allowed
  analyst-a READ_RAW Q-004 denied (no raw grant)
  analyst-a Q-003 denied (different tenant)
  expired/pending/purged routine reads denied

Purge:
  Q-001: claim; then delete with required receipts
  Q-005: retry/investigate QUARANTINE_OBJECT timeout
  Q-002: monitor authorized hold and review

Evidence:
  policy versions and source refs are illustrative
  storage receipts assumed only in demo, not attested
  backup/export coverage: needs production inventory

Owners:
  DQ steward + tenant case owner
  privacy/compliance hold approver
  storage deletion on-call
  independent deletion verifier

Closure:
  block expired routine access
  verify object/index/cache/DLQ/staging scope
  record authenticated receipts and scrub locators
  retain minimal audit trail under valid policy
```

**Điều kiện diễn giải:** Đây là kết quả **định nghĩa trên fixture**, không xác nhận compliance thật. Khi triển khai, phải thay mọi `restricted:...` references, hold basis và storage deletion receipts bằng chứng cứ có thẩm quyền và kiểm actual sources.

## 29. Checklist thiết kế quản trị dữ liệu cách ly

### 29.1. Định danh, phân loại và mục đích

- [ ] Mỗi item có **opaque ID, tenant, dataset, case/source version, classification, owner**.
- [ ] Có **classification authority** và quy trình review khi schema/source thay đổi.
- [ ] Dữ liệu gốc được giữ ở nơi kiểm soát; quarantine metadata không sao chép raw payload không cần thiết.
- [ ] Bản ghi `REFERENCE_NOT_READY` và `EVALUATION_ERROR` không bị coi source-invalid.
- [ ] Phân biệt source-record, quarantined item, retry attempt, error finding và case grain.
- [ ] API mặc định trả **sanitized metadata**, không raw values/object URLs.
- [ ] Không đưa raw PII vào dashboard, generic logs, traces, alerts hoặc metric labels.
- [ ] Dữ liệu/quyền access được giới hạn theo **purpose và need-to-know**, không theo tiện lợi debug.
- [ ] Kiểm small-cell aggregation/tenant isolation khi công bố thống kê.

### 29.2. Phân quyền và truy cập

- [ ] Chủ thể được xác thực server-side; không tin tenant/actor IDs do client khai báo.
- [ ] Quyền theo **hành động**: metadata, redacted, raw, export, replay, hold, purge, verify.
- [ ] RBAC role có version, ít quyền; ABAC kiểm tenant, dataset, case assignment, purpose, classification và time.
- [ ] `ALLOW` phải có đầy đủ các gates; khi thuộc tính không rõ, **fail closed**.
- [ ] Cross-tenant errors không lộ resource existence/classification.
- [ ] Grant/approval có **valid_from, valid_until, revoke** và owner/approval refs.
- [ ] Raw/export/replay có approval bổ sung; không tự nâng từ metadata permission.
- [ ] Requester và approver độc lập ở các hành động nhạy cảm.
- [ ] Hold preservation không được biến thành general read/replay permission.
- [ ] Session/token/signed URL ngắn hạn, đúng object version/purpose; revocation được thiết kế phù hợp.
- [ ] Bảo vệ cả database/RLS, object IAM, broker, search index, caches, export destinations.
- [ ] Connection pools không rò tenant security context giữa requests.
- [ ] Service purge chỉ được thực hiện deletion tasks; không có general raw-read/export.
- [ ] Break-glass có expiry, logging, alert/review độc lập và không bỏ qua policy cốt lõi.

### 29.3. Retention, holds và expiry

- [ ] TTL do **policy/legal/business authority** xác định, không lấy từ con số demo.
- [ ] Mỗi retention decision có **policy ID/version, classification, basis timestamp, effective date, retain_until**.
- [ ] Xác định rõ **duration vs calendar-date semantics**, timezone và clock source.
- [ ] Regular read checks `as_of < retain_until` mỗi lần phục vụ; không đợi cron.
- [ ] Không reset TTL theo raw read, annotation hoặc replay nếu policy không cho phép.
- [ ] Một hold có exact scope, requester, independent approver, reason/basis, review due, release trail.
- [ ] Hold active ngăn purge theo policy nhưng không đổi original deadline.
- [ ] Hold overdue review được alert, không tự release/suppress không phép.
- [ ] Khi release hold, reevaluate original deadline, không tự cộng thêm TTL.
- [ ] Có quy trình cân đối hold và deletion request do privacy/legal owner quyết định.
- [ ] Thay policy/classification phải có migration dry run, approval, test và audit.
- [ ] Không tự tính lại mọi item theo phiên bản TTL mới nếu thiếu applicability policy.

### 29.4. Xóa nhiều hệ và chứng cứ hoàn tất

- [ ] Có storage inventory: DB payload, object versions, DLQ, cache, search, staging, logs, exports, backups.
- [ ] Xác định required/optional components **trước khi xóa**, không dựa vào actual receipts để dựng mẫu số.
- [ ] Trạng thái `QUARANTINED→PURGE_PENDING→PURGED` có invariants và actor quyền riêng.
- [ ] Khi expired/unheld, routine read/replay/export bị chặn bất kể sweeper backlog.
- [ ] Có row lock/serialization và idempotency để ngăn duplicate claims, race hold–purge.
- [ ] Claim task + mark pending + outbox/required-plan được commit đáng tin trước external deletion.
- [ ] Delete adapters thực hiện đúng tenant/item/object version, không wildcard nguy hiểm.
- [ ] Error/timeout không bị coi success hoặc known failure physical cho đến khi xác minh.
- [ ] Mỗi required component có authentic `VERIFIED_DELETED` receipt đúng source/version.
- [ ] `NOT_APPLICABLE` có policy/manifest basis; thiếu row không tự xem là không tồn tại.
- [ ] Partial failure giữ `PURGE_PENDING` và chặn routine reads, có retry/backoff/escalation owner.
- [ ] `PURGED` chỉ ghi sau verified receipts, scrub locators và audit decision.
- [ ] Tombstone tối thiểu không giữ raw PII và có retention/permission riêng.
- [ ] Backup/restore được thiết kế không hồi sinh dữ liệu đã xóa; phân biệt live purge và backup lifecycle.
- [ ] Nếu storage không hỗ trợ per-message/object purge, ghi hạn chế và thiết kế reference/crypto/retention theo authority.
- [ ] Không xóa audit chứng cứ trái retention cũng không giữ PII vô hạn dưới danh nghĩa audit.

### 29.5. Data quality workflow, metrics và governance QA

- [ ] Replay cần source/version integrity, business owner approval, idempotency, side-effect controls và revalidation.
- [ ] Approved replay không tự có nghĩa payload vẫn trong hạn; recheck ngay lúc thực thi.
- [ ] Export cần destination/recipient allowlist, encryption/DLP, audit và lifecycle riêng.
- [ ] Access audit có ALLOW/DENY/ERROR cùng trusted actor, purpose, policy version và sanitized reason.
- [ ] Audit cũng phải có integrity, access controls và retention; không lưu raw payload.
- [ ] Monitoring đo **expired_unheld, expired_held, purge_pending, purge_errors, receipt coverage, hold reviews và collector freshness**.
- [ ] Không coi quarantine size=0 là dữ liệu nguồn hợp lệ/đầy đủ.
- [ ] Không coi `task_state=VERIFIED` đủ nếu components hoặc receipt proofs còn thiếu.
- [ ] Mọi metric có scope, as-of, grain, denominator, policy version và trusted collector.
- [ ] Có positive tests để không khóa mọi investigation hợp lệ.
- [ ] Có negative tests: cross-tenant, missing raw grant, wrong purpose, expired, pending, purged, revoked, self-approval.
- [ ] Test đúng time boundary `as_of==retain_until` và grant/approval expiry.
- [ ] Mutation test missing required component, wrong object version, timeout, N/A không basis và restore tombstone.
- [ ] Tình huống collector stale phải báo UNKNOWN, không “zero violations”.
- [ ] Changes to roles/TTL/hold/replay/purge logic có code review, policy owner approval và regression evidence.
- [ ] Runbook/case escalation có DQ steward, privacy, storage on-call, independent verifier.
- [ ] Đánh dấu **runtime compliance verification pending** nếu mới chạy fixture/SQL/Java demo, không tự chứng nhận hệ production.

## 30. Ghi nhớ

Quarantine là vùng chứa **dữ liệu chưa đạt hoặc chưa thể kết luận chất lượng**, nhưng vẫn chịu **chủ sở hữu, phân loại nhạy cảm, mục đích sử dụng và thời hạn lưu**. Quản trị tốt yêu cầu **ít quyền nhất** theo action, tenant, case và purpose; truy cập raw/export/replay có phê duyệt riêng; hold chỉ giữ dữ liệu theo căn cứ, **không trao quyền sử dụng** và không tự gia hạn TTL ban đầu.

Trong ví dụ của module **DATA_QUALITY**, tại `2026-12-10T12:00:00Z` có **Q-001 hết hạn đủ điều kiện đưa vào purge**, **Q-002 hết hạn nhưng có hold active**, **Q-003/Q-004 còn trong hạn**, **Q-005 xóa chưa hoàn tất** và **Q-006 có receipts hoàn tất trong phạm vi fixture**. SQL kiểm identity/expiry/assignment và khóa item khi claim, còn Java 17 tái hiện cùng policy decisions bằng đồng hồ cố định. Hai công cụ đều minh họa logic: **không có bản ghi nào được đọc chỉ vì nó còn TTL, và không có bản ghi nào được tuyên đã xóa chỉ vì đã có lệnh xóa**.

Chuỗi kiểm soát khép kín là: **phân loại và gắn chính sách có thẩm quyền → quarantine metadata tối thiểu → cấp quyền có scope/purpose/time → audit truy cập → giữ đúng hạn hoặc hold được duyệt → khóa serving khi hết hạn → purge từng representation idempotently → xác minh receipts và xử lý backups/exports → scrub dữ liệu và giữ tombstone tối thiểu đúng policy → giám sát và kiểm thử thường xuyên**. **Bảo vệ dữ liệu cách ly không cản trở điều tra chất lượng; nó làm cho việc điều tra, sửa lỗi và xóa dữ liệu có bằng chứng, đúng quyền và có thể kiểm toán.**









