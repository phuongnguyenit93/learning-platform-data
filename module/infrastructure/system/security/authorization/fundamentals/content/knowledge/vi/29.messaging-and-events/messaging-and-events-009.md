# Dead-letter access

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **dead-letter queue (DLQ)** và vì sao việc **xem, xuất, phát lại, xóa hoặc purge** message lỗi phải có chính sách authorization riêng.
2. Phân biệt quyền của **operator điều tra**, **người khởi tạo tác vụ**, **worker thực thi**, **approver** và **broker**, đồng thời xác định ranh giới **subject – action – resource – context**.
3. Áp dụng RBAC, ABAC, tenant isolation, object-level và field-level authorization để bảo vệ **metadata, payload, header, nội dung nhạy cảm và quyền replay**.
4. Thiết kế luồng **replay/redrive an toàn**: kiểm tra nguồn gốc, approval, thời hạn, quyền nghiệp vụ hiện tại, chống confused deputy, poison message, retry trùng, TOCTOU và race.
5. Tổ chức PEP/PDP/PIP ở server, broker least privilege, audit/outbox/retention, kiểm thử cross-tenant/BOLA/BFLA và xử lý lỗi theo nguyên tắc deny by default.

## 1. Dead-letter access là gì?

Một hệ thống bất đồng bộ có producer, message broker/queue và consumer/worker. Message không xử lý được sau chính sách retry (hoặc bị từ chối không thể khôi phục) có thể được chuyển sang **dead-letter queue** để điều tra, khắc phục hoặc xử lý thủ công.

**Dead-letter access** là **quyền truy cập và thao tác với message đã bị đưa vào DLQ**, gồm nhiều khả năng rất khác nhau:

- **Liệt kê** số lượng/metadata message lỗi.
- **Xem payload** hoặc trường dữ liệu cần điều tra, có thể chứa PII, secret hay dữ liệu khách hàng.
- **Replay/redrive** message để một worker thực hiện lại tác vụ.
- **Cập nhật ghi chú xử lý/quarantine** theo workflow đã kiểm soát.
- **Xóa một message**, xóa theo lô hoặc **purge** cả DLQ.
- **Thay đổi cấu hình broker**: retry policy, redrive destination, retention, queue binding.

Không được kết luận “operator đã vào được màn hình DLQ” tức là có quyền thực hiện tất cả những hành động trên.

### Ví dụ xuyên suốt

Nền tảng báo cáo phục vụ hai tenant **North** và **South**.

```text
North:
  user:lan    editor@North, owner report R17
  user:mai    operator@North, được xem DLQ metadata
  report:R17  active, tenant=North
  job:J17     do Lan tạo, action=report:export, resource=R17
  DLQ M17     export J17 lỗi do object storage tạm unavailable

South:
  user:hoa    editor@South, owner report R77
  DLQ M77     export một tài liệu nhạy cảm của South
```

Mai có thể được phép xem thông tin `M17 đã lỗi lúc nào, ở bước nào, lỗi loại gì` để hỗ trợ vận hành. Điều đó **không có nghĩa** Mai được đọc file xuất của R17, xem payload chứa dữ liệu báo cáo, replay tác vụ `report:export` bằng service account đặc quyền hoặc xem M77 của South.

**Quy tắc cốt lõi:** **Quyền quản trị vận hành message** không tự cấp **quyền nghiệp vụ lên tài nguyên** mà message đề cập.

## 2. Vòng đời từ message bình thường sang DLQ

```mermaid
flowchart LR
    A[Producer/API đã kiểm quyền] --> B[Trusted job + outbox]
    B --> C[Main queue]
    C --> D[Worker / consumer]
    D --> E{Xử lý thành công?}
    E -->|Có| F[Commit outcome + ACK]
    E -->|Thất bại có thể retry| G[Retry có giới hạn]
    G --> C
    E -->|Không thể xử lý / hết retry| H[Dead-letter queue]
    H --> I[Metadata inspect qua PEP]
    I --> J{Có quyền replay?}
    J -->|Không| K[Giữ/quarantine + audit]
    J -->|Có| L[Revalidate job / actor / tenant / resource]
    L --> M[Re-drive với idempotency + kiểm quyền tại worker]
```

Một DLQ có thể nhận message vì **retry quá số lần**, lỗi schema không tương thích, dữ kiện nghiệp vụ không còn hợp lệ, dependency outage, hoặc poison message. Cần phân loại **retriable/non-retriable** để tránh phát lại vô hạn một message đã biết là sai.

**Không phải mọi broker đều có cùng semantics**: “peek”, “receive”, “ACK”, “redrive”, visibility timeout, message ID và retention khác nhau giữa Amazon SQS, RabbitMQ, Kafka-based DLQ, Azure Service Bus và hệ thống tự xây. Bài này trình bày **mô hình authorization độc lập broker**; thao tác cụ thể phải dựa trên SDK và hợp đồng triển khai.

## 3. Tài sản và bề mặt tấn công của một DLQ

| Tài sản/bề mặt | Nội dung điển hình | Rủi ro khi bảo vệ thiếu |
| --- | --- | --- |
| **Queue-level metadata** | Tên queue, tenant, số lượng lỗi, độ trễ, retry rate | Tiết lộ sự kiện bảo mật, số khách hàng, mẫu hoạt động |
| **Message metadata** | messageId, queue, tenant, action, timestamp, attempts, lỗi | BOLA qua ID, dò tenant, tiết lộ danh tính tác vụ |
| **Message payload** | Đầu vào job, địa chỉ người nhận, nội dung nghiệp vụ | Rò PII, credential, tài liệu nhạy cảm |
| **Headers/attributes** | Correlation ID, routing key, trace, tenant claim | Giả metadata/tenant, thông tin nhạy cảm trong header |
| **Replay** | Đưa message trở lại luồng xử lý | Thực thi action không còn quyền, duplicate side effect |
| **Delete/quarantine** | Gỡ message khỏi DLQ | Xóa bằng chứng, mất khả năng hồi phục |
| **Purge** | Xóa nhiều/toàn bộ message | Mất dữ liệu diện rộng, phá audit |
| **Redrive policy/config** | Chọn source/destination, max attempts, broker IAM | Chuyển dữ liệu sang queue khác tenant, mở rộng đặc quyền |
| **DLQ export/download** | JSON/CSV/bulk dump | Bypass field-level, tạo bản sao khó thu hồi |
| **Logs/search/metrics** | Error stacktrace, payload excerpts | Lộ dữ liệu dù API DLQ đã khóa |

Trong hệ thống nhiều tenant, **list/count/search** cũng có thể tiết lộ dữ liệu. API `GET /dlq/messages?tenant=South` hoặc `?search=email` không an toàn chỉ vì chưa tải raw payload.

## 4. Các principal cần phân biệt

| Principal | Ví dụ | Trách nhiệm đúng |
| --- | --- | --- |
| **Original requester** | Lan | Khởi tạo export J17 khi có quyền lúc enqueue |
| **Producer workload** | reports-api | Ghi trusted job/outbox, không tự cấp quyền thay user |
| **Consumer workload** | report-export-worker | Xử lý action được service cấp phép **và** job authorization |
| **DLQ operator** | Mai | Điều tra lỗi theo tenant/queue/message scope |
| **Approver/security officer** | Trưởng nhóm hoặc security reviewer | Phê duyệt truy cập payload/replay/delete theo SoD/JIT |
| **Broker/relay identity** | queue-relay service | Nhận/gửi/ACK theo queue policy, không phải human user |
| **Target resource owner** | Lan owner R17 | Quyền trên report R17, không tự là owner DLQ |
| **Tenant admin** | Quản trị North | Có quyền theo policy cụ thể, không mặc nhiên được đọc payload mọi tenant |

**Actor điều tra** khác **original requester**. Nếu Mai replay M17, audit phải giữ cả **Mai (người kích hoạt replay)**, **Lan (người khởi tạo job)** và **worker (service thực thi)**; không biến mọi hoạt động thành `system/admin` hoặc `user:lan`.

Một job có thể là **system-initiated** không có user requester; trường hợp đó cần **service principal**, scheduler policy và nguồn quyền riêng. Không tạo requester giả `superadmin` để “điền đủ dữ liệu” rồi bỏ kiểm quyền.

## 5. Action taxonomy: chia quyền thật nhỏ

| Action phía server | Resource | Điều kiện gợi ý |
| --- | --- | --- |
| `dlq:queue:list` | Danh sách queue trong tenant | Permission vận hành đúng tenant |
| `dlq:metadata:read` | Một message cụ thể | Membership active + queue/message tenant scope |
| `dlq:payload:read` | Payload hoặc field nhạy cảm | Permission riêng + JIT approval/MFA + projection |
| `dlq:payload:export` | Bulk/export payload | Quyền xuất riêng, giới hạn dòng/field/destination/TTL |
| `dlq:replay` | Một message/job | Operator permission + approval + business authorization hiện tại |
| `dlq:quarantine` | Message | Permission điều tra/incident policy, audit |
| `dlq:delete` | Một message | Permission riêng, reason, approval, retention policy |
| `dlq:purge` | DLQ hoặc scope hàng loạt | Quyền rất cao, two-person control + safeguard |
| `dlq:config:update` | Broker queue/redrive config | Admin chức năng riêng, change approval và audit |

**Không** dùng một quyền `dlq:admin` duy nhất cho read/replay/delete/purge nếu không có yêu cầu kinh doanh đặc biệt và cơ chế giám sát rõ. Một người cần đọc metadata để sửa lỗi không nên có khả năng xóa hàng loạt hoặc xuất payload.

**Route/action mapping do server quyết định.** Body chứa `{"action":"dlq:metadata:read"}` không biến endpoint `POST /replay` thành read. API/worker phải map từ route hoặc operation đến action, validate input schema và từ chối action không được định nghĩa.

## 6. Ba lớp phạm vi: tenant, queue và message

Với một message M17:

```text
Tenant scope: North
Queue scope: reports-export-dlq
Message scope: M17
Referenced job: J17
Referenced resource: report:R17@North
Original action: report:export
```

Một yêu cầu `dlq:replay` phải đồng thời thỏa:

1. Operator đã xác thực, có permission `dlq:replay` trong **North**.
2. Queue `reports-export-dlq` nằm trong allowlist được phép tại North.
3. Message M17 được **server/broker xác nhận** thuộc đúng queue/tenant; không dựa vào `tenantId` tự khai từ raw payload.
4. Message gắn với **trusted job J17**, action/report/tenant phù hợp với record đã commit.
5. Message còn ở trạng thái và thời hạn cho phép replay; chưa bị quarantine, legal hold hoặc xử lý thành công.
6. Quyền nghiệp vụ tại lúc xử lý lại **vẫn hợp lệ**, hoặc có workflow xử lý ngoại lệ riêng được phê duyệt.

**Đừng tin chỉ queue name chứa tenant** như `north_dlq`. Mapping queue→tenant, dữ kiện tenant trong envelope và job/resource phải được đối chiếu từ hệ thống có thẩm quyền. Nếu DLQ chia sẻ giữa tenant, cần thiết kế thêm partition/access layer để broker credential không cho operator đọc chéo tenant.

### BOLA/IDOR ở DLQ

Mai biết `messageId=M77` của South không có nghĩa được xem `M77`. API phải lookup bằng **`messageId + tenantId + queueId`** và kiểm membership/capability đúng tenant, kể cả khi ID đoán được hoặc message ID là UUID không thể đoán.

## 7. Metadata access khác payload access

Một API điều tra có thể trả metadata an toàn:

```json
{
  "messageId": "M17",
  "queue": "reports-export-dlq",
  "tenantId": "North",
  "jobId": "J17",
  "failureCategory": "DEPENDENCY_TIMEOUT",
  "firstFailedAt": "2026-11-28T09:00:00Z",
  "attemptCount": 5,
  "replayEligible": false
}
```

**`replayEligible=false` chỉ là tín hiệu cho UI**; khi client bấm Replay, PEP/PDP phải quyết định lại. Trường `failureCategory` cần phân loại bởi server, không phản chiếu raw stacktrace chứa secret. Một message lỗi có thể gồm email, customer ID, file URL, payment reference hay raw token dù worker không cần chúng.

Với `dlq:payload:read`, một policy có thể chỉ cho phép xem **sanitized payload projection** như `reportId`, `requestedFormat`, `failureCode`, không cho xem export body, signed URL hoặc raw Authorization header. **Phân quyền trường** cần áp cho API list, detail, search, export, audit và file tải về.

| Tình huống | Kết quả |
| --- | --- |
| Mai có `dlq:metadata:read` nhưng thiếu `payload:read` | Chỉ trả metadata được cấp |
| Mai thêm `?includePayload=true` | Không mở payload nếu thiếu policy riêng |
| Mai tìm kiếm `userEmail` trong message South | Không trả kết quả/count trái tenant |
| Mai có permission payload với approval hết hạn | Không còn quyền xem, kể cả cache cũ |
| Admin xem payload đã redacted nhưng gọi bulk export raw | Export phải có action/projection riêng |

## 8. Payload và header của DLQ là dữ liệu không đáng tin

Một message **nằm trong queue nội bộ** không tự làm các byte của nó đáng tin. Producer có thể gửi payload bị giả mạo, message cũ có schema khác, hoặc broker redrive một message đã bị sửa/ghi từ đường phụ.

**Phân lớp trust:**

```text
Untrusted:
  rawPayload, free-form headers, body.userId,
  body.tenantId, body.permissions, retryCount do client khai

Trusted only after verification:
  broker/source identity, server-owned envelope record,
  job DB record, immutable original requester binding,
  tenant/resource from DB, signed/validated event schema,
  authoritative policy and actor session
```

Payload là **input của tác vụ**, không phải bằng chứng `Lan có quyền report:export`. Chỉ vì broker có thể đọc một message không có nghĩa mọi operator hoặc service biết message ID đều có quyền thực thi.

**Không log raw payload/headers** để điều tra cho tiện; nếu lỗi parser, ghi message ID, classification, schema version và mã lỗi đã làm sạch. Stack trace, serialization error hoặc dead-letter reason có thể chứa giá trị nhạy cảm do thư viện nhúng vào exception.

## 9. Chế độ read-only điều tra và break-glass/JIT

Quyền vận hành thường chia ba mức:

| Mức | Phạm vi | Bảo vệ |
| --- | --- | --- |
| **Quan sát thường ngày** | Queue health, lỗi tổng hợp, metadata theo tenant | Role vận hành + tenant scope + rate limit |
| **Điều tra dữ liệu nhạy cảm** | Payload đã redacted, header được lọc, search | Permission hẹp + approval còn hạn, MFA, reason/ticket, audit |
| **Thao tác thay đổi trạng thái** | Replay, quarantine, delete, purge, config | Action riêng, SoD/two-person control khi cần, idempotency, revalidation |

Một workflow **JIT (just-in-time)** có thể yêu cầu Mai gửi ticket, chọn M17 và action `dlq:payload:read` trong 10 phút. Approval từ hệ thống có thẩm quyền bind **operator – tenant – queue – message – action – time – approver** và phải không cho Mai tự phê duyệt.

**Không coi ticket ID tự khai là approval.** Server phải nạp record đã duyệt, kiểm trạng thái, hạn, approver permission và scope chính xác. Nếu approval đổi/revoke, access cache hay worker nhận lệnh cũ không được tự giữ quyền mãi.

## 10. Replay/redrive không đơn giản là “gửi lại message”

Mỗi replay có ít nhất **hai phép kiểm quyền**:

1. **Control-plane permission:** Mai có quyền vận hành `dlq:replay` với M17/queue North hay không? Approval/MFA/purpose có hợp lệ?
2. **Business-plane permission:** Tác vụ `report:export` cho J17/R17 do Lan khởi tạo có **còn được thực thi** theo quyền hiện hành, object state, tenant, job TTL, cancellation và chính sách hiện tại không?

Không nên đánh đồng **quyền tạo yêu cầu replay** với **quyền thực thi tác vụ nghiệp vụ**. Một operator có `dlq:replay` không trở thành owner R17, và một worker có quyền truy cập object storage không được xuất dữ liệu trái quyền thay Lan.

### Hai loại replay cần xử lý khác nhau

- **Retry của cùng tác vụ đã được duyệt:** Giữ trusted job ID, actor gốc, action/resource/tenant, idempotency key và TTL; **revalidate** theo consistency contract ở replay enqueue và worker execution. Nếu người khởi tạo đã mất quyền, job hết hạn hoặc resource archived, phải **DENY** thay vì tạo job mới bằng admin identity.
- **Reprocessing có authority riêng:** Ví dụ hệ thống cần sửa dữ liệu/sự kiện kế toán sau incident, không thể dựa vào quyền user gốc. Cần workflow service/admin riêng với policy, phê duyệt, phạm vi/TTL và audit, **không** đổi lén `actorId=system` trong message.

### Các điểm dễ bị nhầm

| Nhầm lẫn | Tại sao sai |
| --- | --- |
| “Đã được authorize lúc enqueue nên replay luôn được” | Permission/resource/tenant/session có thể đổi sau nhiều ngày |
| “Service worker có DB quyền nên export được” | Workload permission không thay quyền requester |
| “M17 nằm trong North DLQ nên action an toàn” | Message payload và routing headers có thể giả, job không còn hợp lệ |
| “Replay một lần nên không cần idempotency” | Broker/client có thể retry, ACK có thể mất, worker có thể nhận duplicate |
| “Chỉ cần admin approve purge/replay một lần” | Approval phải bind scope/message/action, không biến thành quyền wildcard |

**Nguyên tắc:** DLQ là nơi lưu dữ liệu lỗi và yêu cầu vận hành; **không phải kho permission có thể dùng lại vô thời hạn**.

## 11. Mô hình policy cụ thể của ví dụ

Để thực hành, chúng ta định nghĩa chính sách **minh họa** cho `reports-export-dlq`:

| Điều kiện | Đọc metadata | Xem payload | Replay | Delete |
| --- | --- | --- | --- | --- |
| Actor đã xác thực và còn active | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| Membership đúng tenant | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| Permission theo action | `dlq:metadata:read` | `dlq:payload:read` | `dlq:replay` | `dlq:delete` |
| Queue/message đều thuộc tenant | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| JIT approval, không tự duyệt, ticket active | Không | Có | Có | Có |
| MFA step-up trong 5 phút | Không | Có | Có | Có |
| Thời hạn message/trạng thái | Còn được giữ theo retention | Chưa deleted | Trạng thái dead + retryable | Dead/quarantined, không legal hold |
| Quyền nghiệp vụ của Lan với R17 | Không cần để xem metadata | Không tự mở raw report data | **Phải được kiểm tra lại** | Không dùng để thay delete permission |
| Dữ liệu trả về | Metadata tối thiểu | Payload **đã lọc** | ACK/ticket cho lệnh replay | Receipt không chứa payload |

Trong mô hình này, Mai có permission `dlq:metadata:read` với North. Muốn replay M17, Mai cần thêm `dlq:replay`, ticket/JIT approval cho **đúng M17**, MFA mới, trusted job hợp lệ và **quyền report:export của Lan còn hiệu lực**. Nếu cần xem payload bị gắn phân loại `restricted`, policy có thể cấm hoàn toàn đối với Mai hoặc yêu cầu quyền riêng nghiêm ngặt hơn; đừng lấy permission replay thay quyền xem raw payload.

**Không mặc định quyền này áp dụng cho mọi DLQ.** Message chứa thẻ thanh toán, thông tin y tế, token đăng nhập hay dữ liệu pháp lý có thể cần mô hình access/two-person control chặt hơn và chính sách lưu trữ khác.

Trong policy thực hành, `editor@North + owner R17 + exportAllowed` được **ánh xạ thành quyền `report:export`** của Lan. Hệ thống thực tế có permission catalog riêng phải kiểm thêm permission này từ IAM/PIP; không được suy rằng mọi role `editor` đều được export.

## 12. Luồng quyết định cho yêu cầu replay

```mermaid
sequenceDiagram
    actor M as Mai / DLQ operator
    participant API as DLQ Management API / PEP
    participant PIP as IAM + Approval + Job PIP
    participant PDP as PDP
    participant DB as Trusted job + DLQ ledger
    participant Q as Broker / Replay queue
    participant W as Report export worker
    M->>API: POST North/M17/replay, ticket ap-17
    API->>PIP: Verify Mai role/MFA/approval for M17
    API->>DB: Load M17@North/queue + J17/R17 + Lan
    API->>PDP: dlq:replay(Mai,M17,North,J17,R17)
    alt DENY, stale, untrusted or not retryable
        PDP-->>API: DENY
        API-->>M: 403/404/409; no state change
    else PERMIT
        PDP-->>API: PERMIT with policy version
        API->>DB: Transactional recheck + CAS + replay intent/outbox
        DB-->>API: durable replay request
        API-->>M: 202 accepted for processing, not completed
        DB->>Q: Outbox relay publishes jobId/replayId
        Q->>W: Message delivered, possibly duplicated
        W->>DB: Claim + verify workload, job, requester and TTL
        W->>PDP: Business authorization at execution
        W->>DB: Guarded side effect + outcome/audit
    end
```

**`202 Accepted` chỉ nói lệnh replay đã được ghi bền vững**; không được dùng để nói worker đã chạy thành công. Worker có thể từ chối do quyền vừa thu hồi, dependency tiếp tục lỗi hoặc job đã hết hạn.

## 13. TypeScript: định nghĩa dữ kiện có thẩm quyền

Đoạn code tiếp theo là **pseudocode TypeScript** phục vụ học tập. Không có broker, DB, HTTP framework hay JWT verifier cụ thể; các helper phải được hiện thực và kiểm chứng riêng. **TypeScript interface không biến JSON của client thành nguồn tin cậy.**

```ts
type Effect = "PERMIT" | "DENY";
type DlqAction =
  | "dlq:metadata:read"
  | "dlq:payload:read"
  | "dlq:replay"
  | "dlq:delete";
// Các action queue-level (dlq:queue:list, dlq:purge,
// dlq:config:update) dùng PDP/approval schema RIÊNG, không
// được suy từ DlqAction đang áp cho một message cụ thể.
type QueueName = "reports-export-dlq";

type Actor = {
  id: string;
  active: boolean;
};
type ActorSession = {
  subjectId: string;
  active: boolean;
  expiresAtMs: number;
  mfaVerifiedAtMs: number | null;
};
type Membership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  expiresAtMs: number;
  role: "operator" | "security" | "editor" | "viewer";
  permissions: readonly DlqAction[];
  version: number;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type QueueRecord = {
  id: string; // Server-defined ID; queue URL/name do client không quyết.
  name: QueueName;
  tenantId: string; // Nếu physical queue shared, đây là logical scope.
  status: "active" | "disabled";
};
type DeadMessage = {
  id: string;
  tenantId: string;
  queueId: string;
  jobId: string;
  status: "dead" | "quarantined" | "replay_pending" | "deleted";
  classification: "internal" | "restricted";
  failureCategory: "DEPENDENCY_TIMEOUT" | "INVALID_SCHEMA" |
                   "POLICY_DENIED" | "UNKNOWN";
  deadAtMs: number;
  retentionUntilMs: number;
  attemptCount: number;
  redriveCount: number;
  version: number;
  legalHold: boolean;
  // True chỉ sau khi server kiểm trusted envelope/job provenance.
  provenanceVerified: boolean;
};
type OriginalJob = {
  id: string;
  tenantId: string;
  requesterId: string; // Từ trusted job record, không từ payload.
  resourceType: "report";
  resourceId: string;
  action: "report:export";
  status: "failed" | "cancelled" | "completed";
  expiresAtMs: number;
  version: number;
};
type BusinessUser = {
  id: string;
  active: boolean;
};
type BusinessMembership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  role: "viewer" | "editor";
  expiresAtMs: number;
};
type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "archived";
  exportAllowed: boolean;
  version: number;
};
type Approval = {
  id: string;
  tenantId: string;
  queueId: string;
  messageId: string;
  operatorId: string;
  approverId: string;
  action: DlqAction;
  status: "approved" | "revoked" | "expired";
  ticketStatus: "open" | "closed";
  notBeforeMs: number;
  expiresAtMs: number;
  version: number;
};
type RequestContext = {
  verifiedActorId: string;
  tenantId: string;
  messageId: string;
  queueId: string;
  action: DlqAction; // Server route mapping, không nhận body.action.
  nowMs: number;     // Trusted server/DB clock, thống nhất đơn vị ms.
};
type DlqFacts = {
  actor: Actor | null;
  session: ActorSession | null;
  membership: Membership | null;
  tenant: Tenant | null;
  queue: QueueRecord | null;
  message: DeadMessage | null;
  approval: Approval | null;
  originalJob: OriginalJob | null;
  requester: BusinessUser | null;
  requesterMembership: BusinessMembership | null;
  report: Report | null;
  context: RequestContext | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "dlq-access-v1";
const MAX_REDRIVES_PER_MESSAGE = 3;
const MFA_MAX_AGE_MS = 5 * 60 * 1000;
function decide(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}
function validTime(n: unknown): n is number {
  return typeof n === "number" && Number.isSafeInteger(n) && n >= 0;
}
function validId(n: unknown): n is string {
  return typeof n === "string" && n.length > 0 && n.length <= 128;
}
function hasPermission(m: Membership, action: DlqAction): boolean {
  return Array.isArray(m.permissions) &&
    m.permissions.every(p => typeof p === "string") &&
    m.permissions.includes(action);
}
function recentVerifiedMfa(
  verifiedAtMs: number | null, nowMs: number
): boolean {
  return validTime(verifiedAtMs) &&
    verifiedAtMs <= nowMs &&
    nowMs - verifiedAtMs <= MFA_MAX_AGE_MS;
}
```

### 13.1. Nguồn dữ liệu tương ứng

| Fact | Nguồn tin cậy | Lưu ý |
| --- | --- | --- |
| `actor, session` | IdP/session verifier | Không nhận `operatorId`/MFA từ body |
| `membership.permissions` | IAM/PIP bind actor + tenant | Không dựa vào role string từ client |
| `queue, message` | Queue catalog + DLQ ledger/broker adapter | Broker metadata phải đối chiếu với tenant/queue |
| `approval` | Workflow/PAP, có status/TTL/ticket | Không nhận `approved=true` client khai |
| `originalJob` | Job DB/outbox có thẩm quyền | Job ID không phải capability; job chưa đủ làm quyền |
| `requester, requesterMembership, report` | Identity/membership/resource DB hiện hành | Không dựa vào snapshot user roles trong payload cũ |
| `context.action/nowMs` | Handler và clock server | Không lấy `action` hoặc `createdAt` từ payload |

Nếu DLQ chứa dữ liệu lịch sử không còn job record, không được tự suy `requesterId` đáng tin từ raw JSON rồi replay. Hãy **quarantine/điều tra** hoặc đi qua workflow reprocessing khác có nguồn quyền được xác minh.

## 14. PDP: kiểm tra phần chung trước mọi hành động DLQ

```ts
function authorizeDlqAction(f: DlqFacts): Decision {
  const { actor, session, membership: m, tenant, queue,
    message: msg, approval: ap, originalJob: job,
    requester, requesterMembership: rm, report,
    context: c } = f;

  if (!c || !validTime(c.nowMs) ||
      !validId(c.verifiedActorId) || !validId(c.tenantId) ||
      !validId(c.queueId) || !validId(c.messageId) ||
      ![
        "dlq:metadata:read", "dlq:payload:read",
        "dlq:replay", "dlq:delete",
      ].includes(c.action)) {
    return decide("DENY", "INVALID_CONTEXT_OR_ACTION");
  }
  if (!actor || actor.active !== true ||
      actor.id !== c.verifiedActorId ||
      !session || session.active !== true ||
      session.subjectId !== actor.id ||
      !validTime(session.expiresAtMs) ||
      session.expiresAtMs <= c.nowMs) {
    return decide("DENY", "OPERATOR_SESSION_INVALID");
  }
  if (!tenant || tenant.id !== c.tenantId ||
      tenant.status !== "active" ||
      !m || m.active !== true ||
      m.subjectId !== actor.id ||
      m.tenantId !== tenant.id ||
      !validTime(m.expiresAtMs) ||
      m.expiresAtMs <= c.nowMs ||
      !validTime(m.version) ||
      !hasPermission(m, c.action)) {
    return decide("DENY", "OPERATOR_NOT_ALLOWED_IN_TENANT");
  }
  if (!queue || queue.id !== c.queueId ||
      queue.tenantId !== tenant.id ||
      queue.name !== "reports-export-dlq" ||
      queue.status !== "active" ||
      !msg || msg.id !== c.messageId ||
      msg.queueId !== queue.id ||
      msg.tenantId !== tenant.id ||
      msg.provenanceVerified !== true ||
      !validTime(msg.deadAtMs) ||
      !validTime(msg.retentionUntilMs) ||
      !validTime(msg.version) ||
      !validTime(msg.attemptCount) ||
      !validTime(msg.redriveCount) ||
      msg.deadAtMs > c.nowMs ||
      msg.retentionUntilMs <= c.nowMs ||
      msg.status === "deleted") {
    return decide("DENY", "QUEUE_OR_MESSAGE_NOT_IN_SCOPE");
  }

  // Metadata không tự cho phép xem payload hoặc phát lại message.
  if (c.action === "dlq:metadata:read") {
    return decide("PERMIT", "METADATA_PROJECTION_ONLY");
  }

  // Các thao tác nhạy cảm cần approval gắn đúng actor/tenant/message/action.
  if (!ap || ap.status !== "approved" ||
      ap.ticketStatus !== "open" ||
      ap.operatorId !== actor.id ||
      ap.approverId === actor.id ||
      !validId(ap.approverId) ||
      ap.tenantId !== tenant.id ||
      ap.queueId !== queue.id ||
      ap.messageId !== msg.id ||
      ap.action !== c.action ||
      !validTime(ap.version) ||
      !validTime(ap.notBeforeMs) ||
      !validTime(ap.expiresAtMs) ||
      ap.notBeforeMs > c.nowMs ||
      ap.expiresAtMs <= c.nowMs ||
      ap.expiresAtMs <= ap.notBeforeMs ||
      !recentVerifiedMfa(session.mfaVerifiedAtMs, c.nowMs)) {
    return decide("DENY", "JIT_APPROVAL_OR_MFA_REQUIRED");
  }

  if (c.action === "dlq:payload:read") {
    // Chỉ metadata nâng cao và field projection đã redacted.
    // restricted payload cần policy/permission đặc biệt khác.
    if (msg.classification !== "internal") {
      return decide("DENY", "RESTRICTED_PAYLOAD");
    }
    return decide("PERMIT", "SANITIZED_PAYLOAD_ONLY");
  }
  if (c.action === "dlq:delete") {
    if (msg.legalHold ||
        (msg.status !== "dead" && msg.status !== "quarantined")) {
      return decide("DENY", "DELETE_BLOCKED_BY_STATE_OR_HOLD");
    }
    return decide("PERMIT", "MAY_DELETE_MESSAGE");
  }

  // Đến đây action còn lại là dlq:replay.
  if (msg.status !== "dead" ||
      msg.failureCategory !== "DEPENDENCY_TIMEOUT" ||
      msg.legalHold ||
      msg.redriveCount >= MAX_REDRIVES_PER_MESSAGE) {
    return decide("DENY", "MESSAGE_NOT_REPLAYABLE");
  }
  if (!job || job.id !== msg.jobId ||
      job.tenantId !== msg.tenantId ||
      job.resourceType !== "report" ||
      job.action !== "report:export" ||
      job.status !== "failed" ||
      !validTime(job.expiresAtMs) ||
      job.expiresAtMs <= c.nowMs ||
      !validTime(job.version)) {
    return decide("DENY", "TRUSTED_JOB_NOT_ELIGIBLE");
  }
  if (!requester || requester.active !== true ||
      requester.id !== job.requesterId ||
      !rm || rm.active !== true ||
      rm.subjectId !== requester.id ||
      rm.tenantId !== tenant.id ||
      rm.role !== "editor" ||
      !validTime(rm.expiresAtMs) ||
      rm.expiresAtMs <= c.nowMs ||
      !report || report.id !== job.resourceId ||
      report.tenantId !== tenant.id ||
      report.ownerId !== requester.id ||
      report.status !== "active" ||
      report.exportAllowed !== true ||
      !validTime(report.version)) {
    return decide("DENY", "ORIGINAL_REQUESTER_AUTHORITY_LOST");
  }
  return decide("PERMIT", "REPLAY_INTENT_MAY_BE_CREATED");
}
```

### 14.1. Giải thích logic PDP

Thứ tự có ý nghĩa:

1. **Caller và action hợp lệ**: session Mai còn active, action do server chọn.
2. **Tenant/queue/message đúng**: Mai có permission cho North; M17 thuộc queue được phép; provenance đã được kiểm.
3. **Metadata vs thao tác nhạy cảm**: chỉ metadata read không yêu cầu JIT; payload/replay/delete phải có approval và MFA đúng message/action.
4. **Payload read**: giới hạn `internal`, chỉ cấp projection **đã làm sạch**, không tự cho xem raw bytes.
5. **Delete**: không được xóa message legal hold hoặc trạng thái đang replay.
6. **Replay**: chỉ cho message lỗi dependency có thể retry, dưới redrive ceiling, job chưa cancel/complete/expire, requester còn đủ quyền export đúng report.

**Đây là một policy cụ thể**, không phải mọi sản phẩm đều phải cấm replay với `INVALID_SCHEMA`; nếu muốn replay sau khi migrate schema, cần **workflow repair mới** với transform được duyệt, version, tests và quyền tác vụ mới. Không được ép `failureCategory="DEPENDENCY_TIMEOUT"` bằng client body để qua policy.

**Lỗ hổng tinh vi:** Quyết định này cho phép **tạo replay intent**, không bảo đảm worker được phép xuất R17 khi thực sự chạy. Quyền Lan, trạng thái R17, TTL job và policy có thể đổi trong khoảng chờ queue. Worker phải kiểm lại hoặc sử dụng một authority đã được thiết kế tương đương.

### 14.2. Điều kiện cần mở rộng cho production

Code không kiểm hết mọi ràng buộc thực tế: operator account risk/device, SoD của người phê duyệt, classification của raw payload, permission `report:export` tách role, policy version thay đổi, source/event signature, tenant migration, data residency, quota, pháp lý và service-level authorization. Nếu nghiệp vụ có các điều kiện đó, phải **nạp facts + kiểm tra + test**; không xem các trường bị bỏ qua là mặc định allow.

## 15. API contracts: tách đọc, replay, delete và purge

Một API quản lý DLQ có thể dùng:

| Endpoint minh họa | Method | Action ở handler | Ý nghĩa |
| --- | --- | --- | --- |
| `/tenants/{t}/dlqs/{q}/messages` | GET | `dlq:queue:list` | Danh sách metadata đã lọc |
| `/tenants/{t}/dlqs/{q}/messages/{id}` | GET | `dlq:metadata:read` | Metadata của một message |
| `.../messages/{id}/payload-preview` | GET | `dlq:payload:read` | Projection đã redacted |
| `.../messages/{id}/replays` | POST | `dlq:replay` | Tạo replay intent với JIT |
| `.../messages/{id}` | DELETE | `dlq:delete` | Xóa một message có kiểm soát |
| `/tenants/{t}/dlqs/{q}/purge-requests` | POST | `dlq:purge` | Workflow queue/batch đặc biệt |
| `/tenants/{t}/dlqs/{q}/config` | PATCH | `dlq:config:update` | Quyền quản lý broker khác DLQ read |

**Không dùng một generic endpoint** `POST /dlq/action` với `{"functionName":"purgeAll"}` và dispatch theo chuỗi client tự khai. Route–action mapping rõ ràng giảm nguy cơ **Broken Function Level Authorization (BFLA)**.

Với **list**, phải áp tenant/queue filter trong truy vấn **trước** khi phân trang và tính count; không list cả DLQ rồi lọc rows trong frontend. Với **payload-preview**, cần projection/field policy server-side; không trả raw payload khi client gửi `?includeAll=true`. Với **purge**, không tái sử dụng PDP cho một message để cấp quyền toàn queue.

## 16. PEP đọc metadata và payload-preview

Trong ví dụ, client gọi API qua một **DLQ management service**; operator **không được nhận trực tiếp** credential có quyền `ReceiveMessage/DeleteMessage` trên broker để tự xem/xóa tùy ý.

```ts
// PSEUDOCODE: HTTP/session, PIP và DB functions là abstractions.
async function getDlqMessageMetadataHandler(request) {
  const operatorSession = await requireVerifiedOperatorSession(request);
  if (!operatorSession) return http(401);

  const path = parseDlqMessagePathStrict(request.params);
  if (!path.ok) return http(422);
  const { tenantId, queueId, messageId } = path.value;

  let facts: DlqFacts;
  try {
    facts = await loadTrustedDlqFacts({
      verifiedActorId: operatorSession.subjectId,
      actorSessionId: operatorSession.sessionId,
      tenantId, queueId, messageId,
      approvalId: null,
      action: "dlq:metadata:read",
      nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }
  // Lookup phải scope theo tenant + queue + message; không leak
  // tồn tại của M77 trong tenant South nếu actor chỉ thuộc North.
  if (!facts.message) return http(404);

  let decision: Decision;
  try {
    decision = authorizeDlqAction(facts);
  } catch {
    return http(503); // PDP exception: không được đọc message.
  }
  auditDlqDecisionSafely({
    actorId: operatorSession.subjectId,
    tenantId, queueId, messageId, decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Helper phải kiểm lại tenant/message scope và field projection.
  // Không return raw broker message, raw stacktrace hoặc payload.
  try {
    const safeMetadata = await readAuthorizedDlqMetadata({
      tenantId, queueId, messageId,
      actorId: operatorSession.subjectId,
      expectedMessageVersion: facts.message!.version,
      allowedFields: [
        "messageId", "jobId", "failureCategory",
        "deadAt", "attemptCount", "status",
      ],
    });
    return http(200, safeMetadata);
  } catch (error) {
    return safeDlqReadError(error);
  }
}
```

**Điểm cần kiểm:** Hàm `loadTrustedDlqFacts` không phải API mà client có thể truyền `actorId=admin`. Nó lấy actor từ session đã xác minh; queue/message phải được tìm theo tenant/queue ID đã đối chiếu với PIP. `messageId` không phải capability.

### Payload preview là endpoint khác

```ts
async function previewDlqPayloadHandler(request) {
  const operatorSession = await requireVerifiedOperatorSession(request);
  if (!operatorSession) return http(401);
  const path = parseDlqMessagePathStrict(request.params);
  const body = parsePreviewTicketStrict(request.query);
  if (!path.ok || !body.ok) return http(422);
  const { tenantId, queueId, messageId } = path.value;

  let facts: DlqFacts;
  try {
    facts = await loadTrustedDlqFacts({
      verifiedActorId: operatorSession.subjectId,
      actorSessionId: operatorSession.sessionId,
      tenantId, queueId, messageId,
      approvalId: body.value.approvalId,
      action: "dlq:payload:read",
      nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }
  if (!facts.message) return http(404);
  let decision: Decision;
  try {
    decision = authorizeDlqAction(facts);
  } catch {
    return http(503);
  }
  if (decision.effect !== "PERMIT") return http(403);

  try {
    // Đọc từ trusted encrypted store sau JIT, hạn chế payload bytes.
    // Redaction phải áp bằng server policy trước serialize/log/export.
    const preview = await readAuthorizedSanitizedDlqPreview({
      actorId: operatorSession.subjectId,
      tenantId, queueId, messageId,
      approvalId: facts.approval!.id,
      expectedApprovalVersion: facts.approval!.version,
      expectedMessageVersion: facts.message!.version,
      fieldAllowlist: [
        "reportId", "requestedFormat", "failureCategory",
      ],
      maxResponseBytes: 4096,
      reauthorizeAtRead: true,
    });
    auditSensitiveDlqReadSafely({
      actorId: operatorSession.subjectId,
      messageId, tenantId, approvalId: facts.approval!.id,
    });
    return http(200, preview);
  } catch (error) {
    return safeDlqReadError(error);
  }
}
```

PDP call của payload-preview có **boundary fail-closed** (exception → không trả dữ liệu), tương tự metadata handler. Mã PEP trên là pseudocode tập trung vào luồng; hệ thống cần middleware lỗi tập trung để không lộ exception/payload. Audit sensitive read cũng có thể là **điều kiện bắt buộc trước khi cấp kết quả** theo chính sách bảo mật dữ liệu; không được gọi `audit...Safely` rồi mặc định audit luôn bền vững nếu hạ tầng audit thất bại.

**Không đưa approval token hay raw message vào URL** vì URL/query thường xuất hiện trong log. Ví dụ dùng `approvalId` như selector; một triển khai an toàn thường gửi selector qua kênh authenticated, bảo đảm audit/log minimization và để server **tra record** chứ không coi ID là secret cấp quyền.

## 17. PEP replay: chấp nhận lệnh không đồng nghĩa tác vụ đã chạy

Một endpoint cho replay:

```http
POST /tenants/North/dlqs/reports-export-dlq/messages/M17/replays
Authorization: Bearer <verified-operator-token>
Content-Type: application/json
Idempotency-Key: rep-M17-001

{"approvalId":"ap-17","reasonCode":"DEPENDENCY_RECOVERED"}
```

**Body strict**: chỉ những trường thực sự cần thiết mới được chấp nhận. Không nhận `actorId`, `tenantId`, `newOwnerId`, `jobId`, `action`, `workerPermissions`, `destinationQueue`, `payload` hoặc `force=true` để client tự biến việc replay thành thao tác đặc quyền.

```ts
// PSEUDOCODE: các helpers cần transaction, CAS và Idempotency DB.
async function replayDlqMessageHandler(request) {
  const operatorSession = await requireVerifiedOperatorSession(request);
  if (!operatorSession) return http(401);
  const path = parseDlqMessagePathStrict(request.params);
  const body = parseReplayRequestStrict(request.body);
  const idem = parseScopedIdempotencyKey(request.headers);
  if (!path.ok || !body.ok || !idem.ok) return http(422);

  const { tenantId, queueId, messageId } = path.value;
  const action: DlqAction = "dlq:replay"; // Server-defined.
  let facts: DlqFacts;
  try {
    facts = await loadTrustedDlqFacts({
      verifiedActorId: operatorSession.subjectId,
      actorSessionId: operatorSession.sessionId,
      tenantId, queueId, messageId,
      approvalId: body.value.approvalId,
      action, nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }
  if (!facts.message) return http(404);

  let decision: Decision;
  try {
    decision = authorizeDlqAction(facts);
  } catch {
    return http(503);
  }
  if (decision.effect !== "PERMIT") {
    auditDlqDecisionSafely({
      actorId: operatorSession.subjectId,
      tenantId, queueId, messageId, decision,
    });
    return http(403);
  }

  try {
    const replayIntent = await createReplayIntentTransactionally({
      verifiedOperatorId: operatorSession.subjectId,
      tenantId, queueId, messageId,
      approvalId: facts.approval!.id,
      expectedApprovalVersion: facts.approval!.version,
      expectedMessageVersion: facts.message!.version,
      expectedJobVersion: facts.originalJob!.version,
      expectedReportVersion: facts.report!.version,
      originalJobId: facts.originalJob!.id,
      action, reasonCode: body.value.reasonCode,
      idempotencyKey: idem.value,
      policyVersion: decision.policyVersion,
      // Helper recheck role/approval/source job/tenant/report/time
      // khi commit, CAS message dead -> replay_pending và
      // redriveCount++, lưu intent + audit + outbox cùng transaction.
    });
    // 202 chỉ sau transaction commit; worker còn có thể DENY.
    return http(202, {
      replayId: replayIntent.id,
      status: "ACCEPTED_FOR_PROCESSING",
    });
  } catch (error) {
    auditDlqReplayFailureSafely({
      actorId: operatorSession.subjectId, messageId, error,
    });
    return safeDlqReplayError(error); // 403/409/503 tùy tình huống.
  }
}
```

### Các bất biến của transaction

- **Message ở trạng thái `dead` và đúng version**; hai operator cùng bấm replay không tạo hai intent độc lập cho một attempt.
- **Approval còn active và đúng scope** tại commit; actor/role/tenant/owner/job chưa đổi vượt policy.
- **Idempotency key** bind với actor, tenant, queue, message, action và fingerprint body. Cùng key + cùng request có thể trả kết quả đã ghi, cùng key + body khác phải từ chối conflict.
- **Không gửi trực tiếp broker trước commit**. Ghi replay intent, audit và outbox trong cùng transaction để tránh trạng thái “queue đã phát nhưng DB rollback”.
- **Broker redrive có thể phát lặp** sau retry/crash. Consumer phải có idempotency/dedupe và business transaction guard, không giả định exactly-once.
- **Không tăng TTL của original job** và không reset `redriveCount` về 0 sau mỗi lần thất bại.

Một helper tên `Transactionally` **không bảo đảm mọi nguồn quyền từ IAM/IdP là atomic với database**. Cần giao thức revoke/epoch, snapshot version hoặc revalidation phù hợp điểm commit và mức nhạy cảm nghiệp vụ.

## 18. Outbox relay, queue message và worker authorization

Message đẩy từ outbox sang queue nên tối giản:

```json
{
  "schemaVersion": 1,
  "replayId": "rp-17"
}
```

**Không** đưa raw payload bị lỗi, token cũ, role tự khai, `isAdmin=true` hoặc `tenantId` do client chọn vào message để worker tự quyết định quyền. `replayId` chỉ dùng để tải record tin cậy, không phải capability.

```ts
// PSEUDOCODE: queue handler có trusted workload authentication.
async function handleReplayMessage(delivery) {
  const workload = await verifyConsumerWorkloadIdentity(delivery);
  if (!workload ||
      !workload.permissions.includes("report-export-worker:execute")) {
    return rejectUntrustedDeliverySafely(delivery);
  }
  const input = parseReplayEnvelopeStrict(delivery.body);
  if (!input.ok) return quarantineInvalidEnvelopeSafely(delivery);

  let claim;
  try {
    // Claim CAS/lease/fencing; verifies replay intent and originating
    // job tenant/action/resource, operator approval state if required.
    claim = await claimAndLoadAuthorizedReplay({
      replayId: input.value.replayId,
      verifiedWorkloadId: workload.id,
      nowMs: trustedServerNowMs(),
    });
  } catch (error) {
    return retryOrAlertInfrastructureFailure(delivery, error);
  }
  if (claim.kind === "already-completed") {
    return ackDuplicateDeliverySafely(delivery);
  }
  if (claim.kind !== "claimed") {
    return rejectReplayAndAckSafely(delivery, claim.reason);
  }

  try {
    // Dùng job/tenant/report từ trusted DB, không từ queue body.
    const permission = await reauthorizeOriginalReportExport({
      requesterId: claim.job.requesterId,
      tenantId: claim.job.tenantId,
      resourceId: claim.job.resourceId,
      action: "report:export",
      originalJobId: claim.job.id,
      replayId: claim.replay.id,
      policyVersion: claim.replay.policyVersion,
      nowMs: trustedServerNowMs(),
      // Recheck requester/account/role/owner/ACL, job TTL/cancel,
      // field and destination policy, approval and grant if needed.
    });
    if (permission.effect !== "PERMIT") {
      await markReplayDeniedWithAudit(claim, permission.reason);
      return ackRejectedReplaySafely(delivery);
    }

    // Tạo artifact bằng idempotency/fencing. Trước khi publish,
    // recheck quyền nếu policy yêu cầu không xuất sau revoke.
    await exportReportWithFencingAndAuthorizationGuard({
      job: claim.job,
      replay: claim.replay,
      workerId: workload.id,
      leaseToken: claim.leaseToken,
      outputFields: ["id", "title", "summary"],
    });
    await markReplayCompletedAndAudit(claim);
    return ackSuccessfulReplaySafely(delivery);
  } catch (error) {
    return safelyRetryOrDeadLetterAgain(claim, delivery, error);
  }
}
```

**Workload identity là điều kiện cần, không đủ.** Worker có permission `report-export-worker:execute` chỉ được chạy các job có nguồn gốc/tenant/action phù hợp và authorization còn hiệu lực. Với một job đã được phê duyệt từ trước theo **long-lived delegated authority** hợp lệ, chính sách có thể đánh giá grant riêng thay vì yêu cầu session web gốc còn mở; điều quan trọng là **không bịa quyền mới bằng service account** và tôn trọng TTL/revoke của authority thực tế.

### Delivery sau broker redrive và chuyện xóa source

Broker có thể chuyển một message khỏi DLQ sang main queue, hoặc ứng dụng tạo một message mới rồi xóa message cũ. **Không có transaction ACID chung tự nhiên giữa DB và đa số broker**. Nếu relay publish thành công rồi crash trước khi cập nhật checkpoint/ACK, message có thể được phát lại. Thiết kế cần:

- **Durable replay intent + outbox**, trạng thái/attempt/version rõ.
- **Idempotency key** hoặc semantic dedupe theo job/action/resource/replay intent, bảo vệ side effects.
- **Lease/fencing token** nếu nhiều worker cạnh tranh, không để worker cũ ghi sau khi lease hết hạn.
- **ACK/xóa source** chỉ theo contract broker sau khi đảm bảo bước phù hợp đã bền vững; nếu ACK mất thì duplicate phải an toàn.
- **Reconciliation** giữa DLQ ledger, outbox, broker và artifact/DB outcome để phát hiện `replay_pending` treo, gửi lặp hoặc mất thông báo.

Không thể kết luận “exactly once execution” chỉ vì queue có tùy chọn dedupe hoặc messageId duy nhất; **business effect** còn phụ thuộc DB/transaction và external side effects như gửi email hoặc thanh toán.

## 19. Xóa một message, quarantine và purge toàn DLQ

### Delete một message là thao tác có tác động

Xóa M17 có thể làm mất cơ hội replay, thay đổi bằng chứng sự cố và gây khó khăn trong đối soát. Nó phải là action `dlq:delete` riêng, có lý do, approval, retention/legal hold check và log kết quả.

```ts
// PSEUDOCODE: PEP độc lập với quyền read/replay.
async function deleteDeadLetterHandler(request) {
  const operatorSession = await requireVerifiedOperatorSession(request);
  if (!operatorSession) return http(401);
  const path = parseDlqMessagePathStrict(request.params);
  const body = parseDeleteRequestStrict(request.body);
  if (!path.ok || !body.ok) return http(422);
  const { tenantId, queueId, messageId } = path.value;

  let facts: DlqFacts;
  try {
    facts = await loadTrustedDlqFacts({
      verifiedActorId: operatorSession.subjectId,
      actorSessionId: operatorSession.sessionId,
      tenantId, queueId, messageId,
      approvalId: body.value.approvalId,
      action: "dlq:delete",
      nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }
  if (!facts.message) return http(404);
  let authz: Decision;
  try {
    authz = authorizeDlqAction(facts);
  } catch {
    return http(503);
  }
  if (authz.effect !== "PERMIT") return http(403);

  try {
    const deletion = await deleteDlqMessageWithRecheck({
      verifiedActorId: operatorSession.subjectId,
      tenantId, queueId, messageId,
      action: "dlq:delete",
      approvalId: facts.approval!.id,
      expectedMessageVersion: facts.message!.version,
      expectedApprovalVersion: facts.approval!.version,
      reasonCode: body.value.reasonCode,
      // Transaction: CAS state, legal hold/retention check,
      // tombstone + audit/outbox; physical broker deletion
      // qua adapter được kiểm soát với reconciliation.
    });
    // Nếu broker deletion diễn ra bất đồng bộ, đừng trả 204
    // như thể physical message chắc chắn đã bị xóa.
    return http(202, {
      deletionId: deletion.id,
      status: "ACCEPTED_FOR_PROCESSING",
    });
  } catch (error) {
    return safeDeleteError(error);
  }
}
```

**Quarantine khác delete.** Quarantine thường giữ message để điều tra, cấm replay tự động và giới hạn ai đọc nội dung. Delete/purge có thể phải giữ **tombstone và audit** dù payload đã được xóa theo retention/erasure policy. Không dùng `delete` để né incident investigation hoặc legal hold.

Trong ví dụ, `202 Accepted` xác nhận yêu cầu xóa đã được ghi bền vững vào workflow có audit/outbox, **chưa chứng minh broker đã xóa vật lý**. Chỉ trả `204 No Content` nếu hệ thống đã xác minh việc xóa hoàn tất theo hợp đồng, tránh báo thành công giả khi relay/broker còn đang xử lý.

### Purge không được dựa vào quyền delete một message

Purge là **chức năng riêng** với phạm vi toàn queue/lô. Một workflow an toàn có thể gồm:

1. Operator tạo `purge request` cho **logical tenant+queue**, reason/ticket và **dry-run count**; không nhận wildcard tenant.
2. Server tạo **manifest những message IDs/version** trong scope tại một snapshot, hash/sign manifest và tính tác động. Chặn nếu có legal hold, incident/quarantine đang điều tra hoặc dữ liệu ngoài tenant.
3. Hai người được phép và **khác người yêu cầu** phê duyệt theo SoD/two-person rule; approval có TTL ngắn, giới hạn số message/bytes.
4. Execution worker xác minh approvals còn active, manifest chưa bị thay, tenant/queue/status/version còn đúng, áp dry-run/threshold và kiểm từng message.
5. Xóa theo lô có checkpoint/retry, audit từng deletion hoặc một record truy nguyên từng message cùng batch ID; phát alert nếu sai lệch.
6. Reconcile broker và ledger sau thao tác, tránh báo `purge completed` nếu mới xóa một phần.

Nếu **physical DLQ dùng chung nhiều tenant**, thao tác broker `PurgeQueue` xóa **mọi message** có thể phá tenant isolation. **Không dùng raw broker purge** cho yêu cầu chỉ xóa North: cần adapter xóa các message cụ thể có scope hoặc thiết kế queue tách tenant đủ mạnh. Một role có quyền broker purge không được tự trở thành API permission `dlq:purge`.

## 20. Broker IAM và application authorization là hai lớp khác nhau

| Thành phần | Quyền broker nên có | Quyền nghiệp vụ nên có |
| --- | --- | --- |
| Main worker | Consume/ACK queue nhiệm vụ được giao, dead-letter theo policy | Chỉ thực hiện job/action được phép, đúng tenant/resource |
| DLQ ingestion/relay | Ghi/đọc/ACK DLQ cụ thể theo service identity | Không đọc raw payload ra API người dùng |
| Management API | Có thể **không cần** broker direct access nếu dùng ledger/proxy | PEP cho metadata/payload/replay/delete đúng operator |
| Replay relay | Publish vào destination queue được allowlist | Chỉ dựa vào **durable replay intent** đã authorize |
| Security/ops admin | Change config theo least privilege nếu có | JIT approval, không tự kế thừa read payload/xóa mọi tenant |
| Human investigator | Tốt nhất **không có broker credential thô** | Chỉ truy cập qua management API có field/tenant controls |

**Đừng cấp quyền `Consume + Delete + Purge + Configure` cho toàn đội vận hành** chỉ để xem lý do retry thất bại. Một số broker có API `Receive` mang tính tạm khóa/di chuyển message (visibility timeout); “xem” qua receive trực tiếp có thể gây side effect. Nên dùng ledger/preview adapter chỉ đọc hoặc công cụ broker được kiểm soát, không gọi mọi broker receive là read-only.

### Cross-service và confused deputy

Nếu Management API có broker credential mạnh, kẻ tấn công có thể lợi dụng nó như **confused deputy**:

```text
Mai chỉ có metadata:read North
  -> gọi POST /dlq/replay với M77@South
  -> backend dùng broker admin credential để redrive M77
  -> export South chạy trái quyền
```

PEP phải kiểm **Mai, action, North/South, M77, job và resource**, broker adapter chỉ nhận lệnh đã authorize. **mTLS/workload identity** giữa API và broker chứng minh thành phần kỹ thuật, không chứng minh Mai được replay message South.

## 21. Concurrency, atomicity, TOCTOU và hệ thống phân tán

Giả sử PDP trả `PERMIT` lúc T1 nhưng thay đổi sau đó:

```mermaid
sequenceDiagram
    actor M as Mai / Operator
    participant API as DLQ PEP
    participant PDP as PDP
    participant DB as DLQ + Job DB
    participant IAM as IAM / Approval
    participant Q as Broker
    M->>API: Replay M17 lúc T1
    API->>PDP: Check Mai, approval, Lan, R17
    PDP-->>API: PERMIT snapshot
    IAM->>DB: Revoke Lan editor hoặc approval
    API->>DB: Recheck/CAS M17, job/version, grant
    alt Source rights còn hợp lệ
        DB-->>API: Commit replay intent + outbox
        DB->>Q: Relay intent
    else Revoke có hiệu lực
        DB-->>API: Conflict/DENY/rollback
        API-->>M: Không replay trái quyền
    end
```

**TOCTOU** là khoảng cách giữa **time of check** và **time of use**. Giảm rủi ro bằng:

- **Optimistic version/CAS** cho message, job, approval và report; không chấp nhận snapshot đã đổi.
- **Row lock hoặc transaction isolation** với dữ liệu cùng DB; nếu IAM/PIP bên ngoài DB, phải có authz epoch/online check hoặc consistency contract khác.
- **Idempotency** cho replay request, outbox relay, consumer side effect và retries.
- **Fencing/lease** để ngăn worker cũ ghi sau khi task bị claim lại.
- **Redrive limit + state machine**: `dead → replay_pending → processing → completed` hoặc `dead/quarantined`, không reset vòng lặp vô hạn.
- **Reconcile** các trạng thái không atomic qua nhiều storage/broker.

Không tuyên bố một `SELECT...FOR UPDATE` trong DB có thể khóa luôn approval trên IAM service, hoặc một `PERMIT` lúc tạo intent bảo đảm quyền tại lúc consumer thực thi.

### SQL minh họa với transaction và CAS

```sql
BEGIN;

-- Mọi lookup có tenant + logical queue + message scope.
SELECT id, tenant_id, queue_id, job_id, status,
       version, redrive_count, legal_hold
FROM dlq_messages
WHERE id = :message_id
  AND tenant_id = :authorized_tenant_id
  AND queue_id = :queue_id
FOR UPDATE;

-- Giả định service đã revalidate authority, approval, source job,
-- resource, actor/tenant và thời gian ở điểm commit.
UPDATE dlq_messages
SET status = 'replay_pending',
    version = version + 1,
    redrive_count = redrive_count + 1
WHERE id = :message_id
  AND tenant_id = :authorized_tenant_id
  AND queue_id = :queue_id
  AND status = 'dead'
  AND legal_hold = FALSE
  AND version = :expected_version
  AND redrive_count < :max_redrives
RETURNING id, version;

-- Chỉ INSERT intent + audit/outbox nếu UPDATE trả đúng 1 dòng.
INSERT INTO replay_intents (
  id, tenant_id, queue_id, message_id,
  original_job_id, operator_id, policy_version,
  status, idempotency_fingerprint
) VALUES (
  :replay_id, :authorized_tenant_id, :queue_id, :message_id,
  :trusted_job_id, :verified_operator_id, :policy_version,
  'pending', :scoped_request_fingerprint
);

INSERT INTO security_audit_outbox (
  event_id, tenant_id, event_type, related_id, payload
) VALUES (
  :event_id, :authorized_tenant_id,
  'dlq.replay.accepted', :replay_id, :safe_audit_payload
);

COMMIT;
```

SQL là **khung minh họa**; nó không chạy một mình, chưa cho thấy cách bảo đảm `UPDATE 1 row`, xử lý unique idempotency hoặc revalidate quyền của Lan từ IAM tại commit. Trong triển khai thật, nếu UPDATE 0 dòng, **ROLLBACK**, không insert intent/audit accepted. Trạng thái broker vật lý không đồng bộ tự động với bảng ledger; cần adapter/reconciliation. Không cho client tùy ý sửa `expected_version` để bypass quyền.

## 22. Retention, dữ liệu nhạy cảm, encryption và vùng pháp lý

**DLQ không phải kho lưu trữ vĩnh viễn**. Một message lỗi lâu ngày có thể chứa thông tin không còn cần thiết hoặc quyền truy cập đã hết hiệu lực. Cần chính sách retention cho broker, message ledger, payload archive, audit và bản xuất CSV; những TTL này có thể khác nhau.

- **Encryption at rest/in transit:** TLS và key management theo tenant/classification; phân quyền `decrypt` không cấp cho mọi DLQ operator.
- **Field minimization:** Chỉ lưu các tham chiếu tới resource trong job khi có thể; tránh nhét nguyên nội dung report, auth token, customer secret vào message.
- **Payload preview:** Redact PII, tokens, URLs có chữ ký và nội dung nhạy cảm theo schema; kiểm nested JSON và dữ liệu nén/encoded.
- **Legal hold:** Không xóa/purge message thuộc điều tra/đóng băng khi không có workflow pháp lý riêng.
- **Erasure và retention:** Khi hết hạn, xóa payload theo policy; giữ tombstone/audit tối thiểu nếu được phép, không giữ secret “vì debug”.
- **Data residency:** Không redrive message North sang queue/staging/storage khác vùng hoặc khác tenant nếu policy không cho.
- **Quarantine:** Message schema lạ, signature không khớp, nghi chứa malware/poison input cần tách và phân quyền chặt.
- **Backups/search/logs:** Dữ liệu payload có thể xuất hiện trong lỗi parser, dead-letter reason, tracing, SIEM, object storage và bản dump; tất cả cần bảo vệ tương đương.

**Audit và retention không miễn trừ quyền riêng tư.** Một sự kiện kiểm toán cần actor/action/tenant/message/reason nhưng thường **không cần lưu lại raw payload**. Người xem audit cũng phải có quyền riêng; một dashboard cross-tenant có thể leak số lượng và loại lỗi dù API DLQ đã khóa.

## 23. Audit: theo dõi ai đã xem, replay, xóa và thực thi

| Event | Trường nên có | Không được nhầm |
| --- | --- | --- |
| `dlq.metadata.viewed` | operator, tenant, queue, message, decision/outcome | Metadata read ≠ payload read |
| `dlq.payload.previewed` | operator, approval, field projection, ticket, purpose | Không ghi raw payload |
| `dlq.replay.denied` | actor, action, message/job ID, reason, policyVersion | Deny ≠ đã gửi queue |
| `dlq.replay.accepted` | actor, approval, replayId, originalRequester, message, TTL | Accepted ≠ worker completed |
| `dlq.replay.executed` | replayId, originalRequester, worker principal, action, resource, outcome | Worker ≠ operator, phải giữ provenance |
| `dlq.message.quarantined` | actor, message, reason, state before/after | Không coi quarantine là delete |
| `dlq.message.deleted` | actor, approval, reason, message version, tombstone | Không coi click delete là broker delete succeeded |
| `dlq.queue.purge.approved/executed` | requestor, approvers, manifest hash, scope, counts, outcomes | Thực thi lô có thể partial |
| `dlq.config.changed` | admin actor, old/new config, approvers, policyVersion | Config permission khác read |

```json
{
  "eventType": "dlq.replay.accepted",
  "operatorId": "user:mai",
  "tenantId": "North",
  "queueId": "reports-export-dlq",
  "messageId": "M17",
  "originalJobId": "J17",
  "originalRequesterId": "user:lan",
  "resourceId": "R17",
  "originalAction": "report:export",
  "replayId": "rp-17",
  "approvalId": "ap-17",
  "decision": "PERMIT",
  "policyVersion": "dlq-access-v1",
  "executionOutcome": "accepted-for-processing",
  "requestId": "req-17"
}
```

**Audit tối thiểu và bất biến:** Ghi actor thật, target resource, tenant, action, outcome, policy version, correlation ID và nguồn phê duyệt. Hạn chế khả năng sửa/xóa audit, phân quyền truy xuất lịch sử, bảo vệ tính toàn vẹn và xử lý lỗi audit theo mức nghiêm trọng. **Không log raw Bearer token, payload, customer secret hay signed download URL.**

**Khi HTTP response mất sau commit**, idempotency/reconciliation giúp trả lại trạng thái `replay accepted` từ record bền vững, không ghi thêm nhiều event “đã chấp nhận” vô nghĩa. Worker failure và retried delivery phải được ghi thành các outcome riêng để không gộp `PERMIT` với kết quả nghiệp vụ.

## 24. Phân loại lỗi và fail-closed behavior

| Trường hợp | Hướng xử lý an toàn |
| --- | --- |
| Session operator không hợp lệ | `401`, không đọc hoặc mutate DLQ |
| Queue/message khác tenant hoặc ID không tồn tại | `404`/deny, tránh enumeration |
| Actor thiếu permission cho action | `403`, không cấp qua chức năng khác |
| Thiếu JIT approval, MFA cũ, ticket đóng | `403`, không đọc payload/replay/delete |
| Approval bị revoke/TTL hết | `DENY`, không dùng snapshot cũ |
| Raw payload có schema lạ/malicious input | Quarantine, không replay tự động |
| Job cancelled/completed/expired | Không replay; điều tra workflow |
| Original requester mất role/owner/quyền export | `DENY` replay hoặc require new authorized workflow |
| Message version đổi trong transaction | Conflict/rollback, không tạo hai replay intent |
| PIP/PDP/DB/broker adapter không xác minh được | `503`/lỗi an toàn, **không fail open** |
| Delete/purge bị legal hold | `DENY`, có audit và escalation riêng |
| Broker publish thành công nhưng ACK/checkpoint lỗi | Dedupe/reconciliation, không đoán “exactly once” |

Với các lỗi không xác định, không trả raw stacktrace hoặc payload trong response. **Lỗi broker không phải lý do để bỏ qua authorization.** Một request báo `403` nhưng đã redrive/xóa message ở broker vẫn là sự cố nghiêm trọng.

## 25. Anti-pattern về quyền truy cập dead-letter

| Anti-pattern | Rủi ro | Biện pháp đúng |
| --- | --- | --- |
| Operator được quyền `dlq:*` vì cần xem lỗi | Có thể đọc dữ liệu, replay, delete/purge mọi thứ | Tách quyền metadata/payload/replay/delete/purge/config |
| DLQ UI chỉ ẩn nút Replay theo role | API vẫn gọi được trực tiếp | Server-side PEP cho route và broker adapter |
| `messageId` là đủ để truy cập | BOLA/IDOR, dò chéo tenant | Tenant+queue+message lookup và permission |
| Dựa vào `body.tenantId` để chọn scope | Giả tenant của payload/headers | Đối chiếu trusted ledger/job/resource |
| Dùng `body.userId` làm requester | Identity spoofing, confused deputy | Requester từ trusted job DB |
| Metadata read trả cả `body`/headers | Lộ PII/secret | Server projection và data classification |
| `includePayload=true` mở toàn bộ JSON | Field-level bypass | Action payload riêng + JIT + redact |
| Search/count toàn bộ DLQ trước rồi lọc UI | Rò row/count/tenant | Filter tenant/queue trước DB query |
| Ticket ID đủ để approve | Approval spoof/reuse | Load approval record bind actor/action/message/TTL |
| Operator tự duyệt replay/delete | Bỏ SoD | Approver độc lập và quyền phê duyệt riêng |
| Replay sau khi Lan mất owner R17 | Thực thi export trái quyền | Revalidate business authority lúc intent và execute |
| Replay message khi job cancelled | Vô hiệu hóa cancellation | Job status/expiry check tại worker |
| Retry poison `INVALID_SCHEMA` vô hạn | DLQ loop, DoS | Quarantine, schema repair workflow riêng |
| Cho client chọn `destinationQueue` | Cross-tenant routing/data exfiltration | Destination allowlist server-managed |
| Gửi raw payload qua bus để redrive | Leak/poison input | Replay ID, trusted job, validate schema/fields |
| `worker:admin` bỏ qua requester ACL | Confused deputy | Workload permission AND original job/actor scope |
| Delete message ngay khi API nhận replay | Mất message nếu publish fail | Durable intent/outbox/reconciliation |
| Broker `PurgeQueue` cho physical queue shared | Xóa tenant khác | Purge theo tenant manifest hoặc queue cô lập |
| Nhầm `ReceiveMessage` với peek bất biến | Visibility/ACK có thể đổi state | Read-only ledger/adapter được kiểm soát |
| ACK replay trước DB commit | Success giả và mất audit | ACK sau durable intent, outcome worker riêng |
| Không có idempotency khi replay | Hai lần export/side effect | Scoped key, CAS, dedupe/fencing |
| Broker event được xem là authoritative identity | Message giả từ publisher không tin cậy | Verify producer + trusted job reference |
| Cache payload theo message ID đơn lẻ | Cross-tenant/actor data leak | Cache partition theo tenant/permission/projection/version |
| Debug log chứa nguyên payload/token | Credential leakage | Redacted structured audit, tránh raw body |
| Delete audit bằng quyền purge | Mất dấu vết điều tra | Audit append-only/quyền retention độc lập |
| Dựa vào trạng thái `PERMIT` để ghi “replay succeeded” | Bỏ qua lỗi worker | Decision, acceptance và execution outcome riêng |

## 26. Ma trận kiểm thử Dead-letter access

**Fixture:** M17 thuộc logical queue `reports-export-dlq` của tenant North, source/job J17 do Lan khởi tạo cho `report:export` trên R17@North. Lan active, role editor North, owner R17, R17 active/exportAllowed=true. Job J17 `failed` nhưng chưa hết TTL. Message M17 `dead`, failure `DEPENDENCY_TIMEOUT`, classification `internal`, provenance đã xác minh, không legal hold, redriveCount=0, còn retention. Mai active, membership operator@North và quyền `dlq:metadata:read`. Các ca replay giả định Mai được cấp thêm `dlq:replay`, approval `ap-17` có ticket open đúng actor/North/queue/M17/action, approver độc lập, MFA 2 phút trước. M77 thuộc South, original requester Hòa và report R77. Mọi dependency còn hoạt động trừ khi ca chỉ rõ.

| Ca | Đầu vào hoặc tình huống | Kỳ vọng bảo mật |
| --- | --- | --- |
| 1 | Mai xem metadata M17@North | `PERMIT` với projection metadata tối thiểu |
| 2 | Mai xem payload M17 chỉ bằng metadata permission | `DENY`, không trả raw body |
| 3 | Mai thêm `includePayload=true` vào metadata API | Không bypass quyền payload |
| 4 | Mai truy cập M77@South bằng message ID đã biết | `DENY`/`404`, không leak message |
| 5 | Mai đổi URL tenant North thành South | Không dùng role North để đọc South |
| 6 | Mai gửi `tenantId=South` trong body dù path North | Reject schema/mismatch |
| 7 | Queue ID M17 bị đổi sang queue khác | `DENY`, message queue binding không khớp |
| 8 | Message ID giống nhau ở hai tenant | Lookup scope đúng tenant/queue, không trộn |
| 9 | Role Mai bị thu hồi hoặc account khóa | `DENY` mọi thao tác |
| 10 | Session operator hết hạn | `401`/`DENY`, không dùng token stale |
| 11 | Tenant North bị suspended | `DENY` theo policy |
| 12 | Mai chỉ có permission payload, thử replay | `DENY`, read không thay action replay |
| 13 | Mai có `dlq:replay` nhưng không có approval | `DENY` |
| 14 | Approval do Mai tự duyệt | `DENY` theo SoD |
| 15 | Approval đúng Mai nhưng message M77 | `DENY`, approval không chuyển scope |
| 16 | Approval chỉ cho payload:read, dùng để replay | `DENY`, action mismatch |
| 17 | Approval đúng M17 nhưng thuộc queue khác | `DENY` |
| 18 | Approval notBefore trong tương lai | `DENY` khi dùng sớm |
| 19 | Request đúng lúc approval.expiresAt | `DENY`, khoảng hiệu lực [start,end) |
| 20 | Approval bị revoke hoặc ticket closed | `DENY` |
| 21 | MFA Mai đã 20 phút, policy 5 phút | `DENY` replay/payload/delete |
| 22 | Body tự khai `mfaVerified=true` | Không biến thành MFA hợp lệ |
| 23 | Mai có `payload:read` + approval đúng M17 | Chỉ đọc sanitized projection, không raw payload |
| 24 | Payload classification chuyển `restricted` | `DENY` theo policy preview demo |
| 25 | Payload chứa Bearer token trong nested JSON | Token không xuất hiện ở preview/log/export |
| 26 | Raw error stacktrace chứa connection string | Metadata chỉ chứa failure category đã làm sạch |
| 27 | Mai gọi bulk export payload bằng quyền preview | `DENY` do `payload:export` riêng |
| 28 | Search `email` trên DLQ của South từ North | Không leak row/count/filter metadata |
| 29 | Mai request replay M17, rights/approval/job hợp lệ | Có thể `PERMIT` **tạo replay intent**, không báo worker completed |
| 30 | Client gửi `action=dlq:metadata:read` vào POST replay | Route vẫn yêu cầu `dlq:replay` |
| 31 | Client gửi `force=true` để bỏ ACL hoặc TTL | Reject field cấm, không replay |
| 32 | Client gửi `destinationQueue=South` | Reject, destination allowlist từ server |
| 33 | Job J17 cancelled trước khi Mai replay | `DENY`, không hồi sinh job đã hủy |
| 34 | Job J17 completed nhưng M17 vẫn còn DLQ | `DENY`, không xuất lần nữa |
| 35 | Job J17 expired | `DENY` theo original job TTL |
| 36 | Lan bị disable sau lần enqueue | `DENY` replay nếu không có authority riêng |
| 37 | Lan mất editor@North | `DENY` replay theo policy demo |
| 38 | R17 đổi owner từ Lan sang người khác | `DENY` replay |
| 39 | R17 archived hoặc exportAllowed=false | `DENY` replay |
| 40 | Header message khai `requesterId=admin` nhưng job J17 ghi Lan | Không tin header, verify trusted job binding |
| 41 | Payload message khai `tenantId=South` nhưng trusted job North | Reject/quarantine mismatch, không reroute |
| 42 | Job DB không còn, chỉ raw payload nói “Lan đã duyệt” | Không tự replay; quarantine/authority workflow riêng |
| 43 | Message `INVALID_SCHEMA` được sửa failureCategory ở body thành timeout | Không bypass classification từ server |
| 44 | Message quá giới hạn `redriveCount` | `DENY`, không tạo vòng lặp |
| 45 | M17 legal hold | Không replay/delete theo demo policy |
| 46 | M17 đang `replay_pending`, Mai bấm replay lần nữa | Không sinh intent thứ hai |
| 47 | Hai operator đồng thời replay M17 version cũ | CAS cho tối đa một transition hợp lệ |
| 48 | Client gửi lại cùng idempotency key + cùng request | Trả lại intent cũ, không double side effect |
| 49 | Cùng idempotency key nhưng thay approval/message/body | Reject conflict, không tái sử dụng quyền |
| 50 | DB intent commit nhưng HTTP response mất | Retry idempotent, không tạo replay khác |
| 51 | Outbox insert fail sau CAS update | Rollback cả message status/intent/audit |
| 52 | Broker publish thành công rồi relay crash trước ACK | Worker dedupe/reconcile, không export trùng |
| 53 | Worker nhận 2 delivery của cùng replayId | Idempotency/lease/fencing ngăn duplicate effect |
| 54 | Worker có service quyền mạnh nhưng requester đã revoke | Không export trái quyền tại execution |
| 55 | Worker nhận envelope `jobId=J99, isAdmin=true` | Reject schema, nạp job qua trusted replayId |
| 56 | Replay được accept, nhưng R17 mất quyền trước worker execute | Worker từ chối/re-evaluate, outcome không ghi completed |
| 57 | Replay worker lỗi dependency lần nữa | Retry có giới hạn hoặc trở lại DLQ/quarantine, audit riêng |
| 58 | Mai dùng `dlq:metadata:read` để DELETE M17 | `DENY`, delete permission khác |
| 59 | Delete M17 hợp lệ, nhưng message legalHold được bật trước commit | Recheck/rollback, không xóa |
| 60 | Mai gọi purge toàn physical DLQ chứa North + South | Không được xóa South theo quyền North |
| 61 | Purge request không có two-person approval/manifest | `DENY`, không xóa hàng loạt |
| 62 | Purge manifest đổi nội dung sau khi duyệt | Reject/version hash mismatch |
| 63 | Purge xóa 70/100 messages rồi broker fail | Báo partial outcome, không nói purge completed |
| 64 | Operator có broker credential quyền purge rộng nhưng không API permission | Không coi broker IAM thay authorization; kiểm soát credential |
| 65 | Client biết `messageId` và gọi raw broker Receive/Delete | Broker IAM không cho human trực tiếp vượt PEP |
| 66 | Audit ghi `PERMIT replay` là `export succeeded` dù worker chưa chạy | Không đạt; decision/accepted/executed tách biệt |
| 67 | Audit/log chứa raw token, email private hoặc payload | Không đạt, redaction và field access |
| 68 | PIP/PDP/approval store timeout | Không `PERMIT`, không gửi broker message |
| 69 | Revoke xảy ra giữa PDP và transaction commit | Guard/epoch revalidation theo consistency contract |
| 70 | Worker chuyển output artifact sang tenant/region không hợp lệ | Bị chặn bởi output/storage policy, không lấy quyền service account |

### Kiểm thử ở những tầng nào?

1. **Unit PDP:** actor/session/membership/tenant/queue/message/provenance/approval/MFA, từng action, null/unknown/error facts.
2. **API integration:** URL/path/body giả tenant, queue, message, requester, action, includePayload, force, destinationQueue; kiểm projection và HTTP.
3. **Broker adapter/IAM:** xác minh credential từng service, không có direct raw broker access cho operator, queue destination allowlist, source ACK semantics.
4. **Transactional DB:** CAS `dead→replay_pending`, expected versions, approval revoke tại commit, atomic intent/outbox/audit, replay/delete concurrency.
5. **Consumer integration:** trusted replayId, workload identity, quyền requester tại execute, idempotency và fencing khi double delivery.
6. **Purge/delete:** legal hold, manifest/SoD, queue dùng chung tenant, broker partial failure, tombstone và reconciliation.
7. **Privacy/audit:** raw payload/log leakage, field-level metadata, payload preview, aggregate/search/export và audit history ACL.
8. **Fault injection:** AS/PIP timeout, broker publish fail, worker crash, lost ACK, outbox retry, retention expiry, poison schema.

**Tiêu chí pass phải xét hậu quả**, không chỉ mã `403`: với test bị từ chối, không được có replay intent, broker publish, export artifact, xóa message, raw payload trong response/log hoặc audit “success” giả.

## 27. Unit test, property-based test và bất biến authorization

### 27.1. Oracle độc lập với implementation

Viết expected outcomes **từ policy nghiệp vụ**, tránh lấy ngay nhánh `if` trong PDP làm test expectation. Một bộ kiểm thử minh họa:

```ts
// PSEUDOCODE test: các helper thuộc test framework, không chạy độc lập.
const cases = [
  { actor: "mai", tenant: "North", message: "M17",
    action: "dlq:metadata:read", approval: null,
    expected: "PERMIT" },
  { actor: "mai", tenant: "South", message: "M77",
    action: "dlq:metadata:read", approval: null,
    expected: "DENY" },
  { actor: "mai", tenant: "North", message: "M17",
    action: "dlq:payload:read", approval: null,
    expected: "DENY" },
  { actor: "mai", tenant: "North", message: "M17",
    action: "dlq:replay", approval: "ap-17",
    expected: "PERMIT" },
  { actor: "mai", tenant: "North", message: "M17",
    action: "dlq:delete", approval: "ap-17",
    expected: "DENY" }, // Approval chỉ ràng buộc replay.
] as const;

for (const t of cases) {
  const facts = createTrustedDlqFixture({
    actorId: t.actor,
    tenantId: t.tenant,
    messageId: t.message,
    action: t.action,
    approvalId: t.approval,
  });
  const decision = authorizeDlqAction(facts);
  assertEqual(decision.effect, t.expected);
}
```

**Chú ý về fixture:** Mai mặc định chỉ có metadata permission; trong case replay test fixture cấp **permission `dlq:replay`**, approval, MFA, job còn hiệu lực. Nếu không, `DENY` vẫn có thể xảy ra nhưng test không đo đúng logic replay mong muốn. Unit test không thay integration test trên broker/DB thật trong môi trường test.

### 27.2. Những property mạnh

- **Tenant containment:** Thay một trong `tenantId` của operator/queue/message/job/report thành tenant khác phải tạo **không PERMIT**.
- **Action separation:** `PERMIT metadata:read` không tự kéo theo `PERMIT payload:read`, `replay`, `delete` hoặc `purge`.
- **Approval specificity:** Approval hợp lệ cho M17/replay không cho M77/replay hoặc M17/delete.
- **Time validity:** `now == expiresAt` phải `DENY`; MFA cũ và approval đã revoke cũng vậy.
- **No privilege amplification:** Revoke role/owner của requester khiến replay không còn được phép theo policy minh họa.
- **Poison-message containment:** `INVALID_SCHEMA` hoặc provenance unverified không tự được replay dù operator có quyền rộng.
- **No replay-on-deny:** Không có replay intent/outbox/broker publish khi PDP/transaction guard từ chối.
- **No double effect:** Hai delivery hợp lệ cùng `replayId` chỉ tạo business effect không quá một lần theo idempotent contract.
- **No read escalation:** Metadata list/count/search và payload preview không trả field ngoài projection, kể cả khi schema mới thêm field.
- **Purge isolation:** Một approval North không cho xóa bất kỳ message South nào, kể cả khi physical DLQ dùng chung.
- **Fail closed:** Facts bắt buộc không có, exception, state/version mismatch không tạo `PERMIT`.
- **Audit truthfulness:** Lúc accepted chỉ ghi accepted; completed chỉ ghi khi worker đã commit outcome.

Test property-based nên tạo hoán đổi random các cặp tenant, resource/action, approvals, timestamps, revoked membership, idempotency keys, broker duplicate deliveries. Test metamorphic có thể bắt đầu từ một ca `PERMIT`, chỉ thay đúng **một ràng buộc** (ví dụ queue ID) rồi xác nhận thành `DENY`.

### 27.3. Kiểm thử concurrency có hàng rào thời điểm

```text
T0: M17=dead, version 7, replayCount 0
T1: Operator Mai và Nam đều load M17 v7
T2: Mai PDP PERMIT; Nam PDP PERMIT
T3: Mai CAS M17 v7 -> replay_pending v8, lưu intent rp-17
T4: Nam CAS M17 v7 -> 0 rows, conflict
T5: Outbox relay có thể publish rp-17 hai lần sau crash
T6: Worker claim rp-17 một lần theo fencing/idempotency
T7: Business artifact/output không bị tạo trùng
```

Việc hai request có `PERMIT` ở T2 **không phải lỗi PDP**, vì cả hai nhìn snapshot hợp lệ. Lỗi xảy ra nếu **PEP/DB** cho cả hai commit một transition trái invariant hoặc worker thực hiện side effect hai lần. Bài kiểm thử cần kiểm CAS/unique/lease/ack, không chỉ assert hàm PDP.

## 28. Bài tập tình huống

Hệ thống báo cáo có DLQ M17/J17 thuộc North và M77 thuộc South. M17 là lỗi dependency timeout của tác vụ xuất R17 do Lan tạo. Mai là operator North, có quyền đọc metadata; cô có thể xin JIT approval để replay hoặc xem preview payload. R17 thuộc Lan, quyền export phải được kiểm tra tại lúc replay và lúc worker chạy. Worker có identity riêng và broker có thể phát lại message.

Hãy trả lời:

1. Mai xem metadata M17 mà không có JIT approval. Có thể hay không?
2. Mai thêm `?includePayload=true` vào API metadata, thấy raw payload có email khách hàng. Lỗi gì?
3. Mai biết ID M77 của South và gửi `GET /tenants/North/.../messages/M77`. PEP cần làm gì?
4. Mai có approval `ap-17` cho `dlq:payload:read` M17. Cô dùng approval đó để bấm Replay.
5. Mai được cấp `dlq:replay`, approval đúng M17 và MFA mới. Tuy nhiên Lan không còn owner R17.
6. M17 được replay nhưng worker nhận việc sau khi job J17 hết hạn.
7. Hai operator đồng thời replay cùng M17, broker redrive publish lặp sau timeout.
8. Admin muốn purge toàn physical DLQ chứa cả North và South để “dọn queue North”.
9. M17 thuộc legal hold, operator có `dlq:delete` và approval hợp lệ.
10. Worker đọc `{"userId":"admin","action":"report:export"}` từ raw payload và dùng credential DB để xuất R77.
11. Mai gọi API delete, HTTP trả `403` nhưng broker đã xóa message.
12. Đội vận hành muốn log raw body message khi parser lỗi để debug. Nêu rủi ro và cách thay.
13. Một event audit ghi `dlq.replay.executed` khi API vừa trả 202, chưa có worker result.
14. Replay được chấp nhận, nhưng nguồn broker không ACK do relay crash. Cần bảo đảm điều gì?

**Đáp án tham khảo:**

| Câu | Kết luận | Giải thích |
| --- | --- | --- |
| 1 | Có thể `PERMIT` metadata | Nếu operator/session/tenant/queue/message scope hợp lệ |
| 2 | Field-level/BFLA bypass | Metadata quyền thấp không được tự mở raw payload |
| 3 | `DENY`/`404` | Lookup tenant+queue+message, không tiết lộ South |
| 4 | `DENY` | Approval bind action; payload read không phải replay |
| 5 | `DENY` replay | Control-plane grant không thay source business authority |
| 6 | Worker phải từ chối/đánh giá lại | Intent accepted không kéo dài original job TTL |
| 7 | CAS/unique intent, idempotent consumer, fencing và reconciliation | Không double business effect |
| 8 | Không raw purge shared DLQ | Dùng tenant-scoped manifest + multi-approval/workflow |
| 9 | `DENY` delete | Legal hold ưu tiên, trừ workflow pháp lý riêng |
| 10 | Không được | Requester/action/resource phải từ trusted job, worker permission không thay quyền user |
| 11 | Lỗ hổng nghiêm trọng | Unauthorized side effect dù HTTP trả deny |
| 12 | Không log raw | Dùng reasonCode/schemaVersion/messageId và redacted diagnostics |
| 13 | Audit sai | `accepted` khác `executed`; ghi outcome worker khi thực sự commit |
| 14 | Dedupe theo intent, checkpoint, ACK và reconcile | Broker at-least-once không tự đảm bảo exactly-once |

### Bài thực hành mở rộng

Thiết kế DLQ cho hệ thống gửi thông báo có **tenant North và South**, payload chứa email và template parameters. Chia riêng `notifications:send:retry`, `dlq:metadata:read`, `dlq:payload:read`, `dlq:replay`, `dlq:purge`; quy định **consent/opt-out** của người nhận, TTL của event, quota, GDPR/retention, idempotency email, suppression list và audit per-recipient. Hãy xác định vì sao chỉ kiểm role operator không đủ để replay email cũ sau khi người nhận đã opt-out.

## 29. Checklist trước khi triển khai quản lý DLQ

- [ ] Biết DLQ là **nguồn message lỗi**, không phải kho quyền cho hành động gốc.
- [ ] Mọi operator/broker/workload/requester có **identity và quyền riêng**.
- [ ] Định nghĩa action riêng cho **queue list, metadata, payload, export, replay, delete, purge, config**.
- [ ] Handler map route→action ở server; không tin `functionName`/`action` client tự khai.
- [ ] Mọi lookup/list/count/search có **tenant + queue + message scope** và ACL phù hợp.
- [ ] Dùng trusted job/envelope provenance, không tin `userId/tenantId/role` từ raw payload.
- [ ] Metadata và payload preview có **projection/redaction theo field**, không echo raw headers/token.
- [ ] Payload xem nhạy cảm yêu cầu JIT/approval/MFA/purpose theo policy; approval bind đúng scope/action/time.
- [ ] Replay kiểm **operator permission AND original business authorization** hoặc workflow authority riêng được phê duyệt.
- [ ] Job TTL/cancellation, report owner/ACL, tenant/classification và requester status được revalidate tại execute.
- [ ] Worker workload permission không tự khuếch đại quyền requester; broker destination có allowlist.
- [ ] Poison/invalid schema hoặc provenance không tin cậy bị quarantine/repair theo workflow riêng.
- [ ] Replay request dùng CAS/version, approval recheck, scoped idempotency và redrive ceiling.
- [ ] Replay intent, audit và outbox ghi cùng transaction theo consistency contract.
- [ ] Broker ACK/delete/redrive retry không tạo duplicate business side effect.
- [ ] Worker dùng lease/fencing/idempotent write và recheck quyền trước commit/publish artifact.
- [ ] Delete/purge có permission, approval và legal-hold safeguards riêng.
- [ ] Không purge physical queue dùng chung tenant bằng một tenant-scoped request.
- [ ] Broker IAM least privilege, operator không có raw queue credential vượt management API.
- [ ] Retention, encryption, key access, data residency, log/backup redaction được kiểm soát.
- [ ] Audit actor, original requester, workload, queue/message, policy, approval, decision và outcome riêng.
- [ ] Monitoring/reconciliation phát hiện pending intent, lost ACK, partial purge, DLQ loop và stale grants.
- [ ] Test BOLA, BFLA, cross-tenant, payload leaks, revoke, TOCTOU, duplicates, purge và dependency fail closed.
- [ ] Negative tests đọc **DB + broker + outbox + payload/file + audit**, không chỉ HTTP status.

## 30. Ghi nhớ

**Dead-letter access là một bài toán phân quyền nhạy cảm trên cả dữ liệu và quyền tái thực thi tác vụ.** Một operator được xem lỗi **không tự được xem payload, replay, xóa hoặc purge**. Mỗi hành động phải ràng buộc **subject – action – tenant – queue – message – context** bằng PEP/PDP/PIP ở server, RBAC/ABAC và quyền theo đối tượng/trường, kèm JIT/approval/MFA khi cần. **Replay phải kiểm hai lớp**: quyền vận hành của operator **và quyền nghiệp vụ hiện hành của tác vụ gốc**, đồng thời giữ actor/requester/workload riêng, không dùng broker/service admin làm **confused deputy**. Transaction, outbox, CAS, idempotency và worker revalidation bảo vệ trước revoke, retry, duplicate delivery, lost ACK và race; purge/delete cần cơ chế riêng với retention/legal hold và chống cross-tenant. Chỉ coi hệ thống an toàn khi **không có dữ liệu, event hoặc side effect trái quyền**, kể cả lúc broker, IAM hay audit gặp lỗi.
