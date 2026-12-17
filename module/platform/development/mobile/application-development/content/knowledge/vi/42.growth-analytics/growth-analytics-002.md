# Ghi sự kiện qua chuyển nền, process death và mất mạng bằng hàng đợi, định danh chống trùng và thời điểm phát sinh

## 1. Một sự kiện xảy ra một lần không đồng nghĩa một HTTP request

Khi người dùng bấm “Lưu ghi chú” trong ứng dụng di động, hệ thống phân tích cần ghi nhận **một hành động người dùng**. Nhưng ngay sau khi bấm, mạng có thể mất, người dùng chuyển ứng dụng xuống nền, Android hủy process vì bộ nhớ, iOS tạm dừng ứng dụng hoặc request đã tới server nhưng response thất lạc. Nếu mã chỉ thực hiện `analytics.post(event)` trong callback UI và quên mọi trạng thái, các thống kê “tạo ghi chú”, “hoàn tất onboarding”, “chuyển đổi trả phí” và retention sẽ **thiếu sự kiện** hoặc **đếm trùng**.

Bài này là **“Ghi sự kiện qua chuyển nền, process death và mất mạng bằng hàng đợi, định danh chống trùng và thời điểm phát sinh”**, thuộc chương **Đo tăng trưởng di động**, module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module là thiết kế/kiểm thử/phát hành Android và iOS, SDK gốc, vòng đời ứng dụng, quyền, lưu trữ offline, tác vụ nền và cân nhắc giải pháp đa nền tảng. Trọng tâm bài: thiết kế event analytics **durable outbox** trên thiết bị, gửi lại an toàn khi OS cho phép, **idempotent ingestion** trên server, lưu **event time** ngay khi hành động xảy ra và đo được loss/duplication/latency. Nội dung này không giả rằng WorkManager hay BGTaskScheduler bảo đảm gửi ngay, hoặc gọi một SDK analytics là tự nhiên có “exactly once”.

### 1.1. Mục tiêu học tập

1. Phân biệt **sự kiện nghiệp vụ**, **attempt gửi qua mạng**, **server acceptance** và **dòng báo cáo**.
2. Thiết kế envelope có `event_id` bất biến, `occurred_at`, `recorded_at`, `received_at`, schema version và nguồn user/tenant theo quyền.
3. Thực hiện hàng đợi bền trong SQLite/Room/Core Data/SQLite Swift; không chỉ dùng mảng RAM.
4. Giải thích state machine `PENDING → LEASED → ACKED`, phục hồi lease sau crash và xử lý network timeout không rõ kết quả.
5. Sử dụng **cùng event_id khi retry**, thay đổi attempt ID, và khử trùng server bằng unique constraint trên idempotency scope.
6. Phân biệt event time/client clock với server ingestion time, timezone, clock skew, monotonic time và giới hạn backdating của nhà cung cấp analytics.
7. Áp dụng Android WorkManager/Constraints và iOS BGTaskScheduler/URLSession background đúng khả năng, không hứa SLA tuyệt đối.
8. Thiết kế retry/backoff/jitter, batch/partial ACK, 4xx/5xx, TTL, quota và dead-letter, tránh mất/nhân sự kiện.
9. Bảo vệ quyền riêng tư: chỉ ghi sau consent/legal basis phù hợp, không đưa PII/secret vào payload, xử lý logout/account switch/deletion.
10. Kiểm thử offline→online, process death, response lost, clock jump, concurrent uploaders, OS restrictions, provider-specific limits và KPI chất lượng telemetry.

### 1.2. Fixture xuyên suốt: ứng dụng ghi nhận hiện trường

Ứng dụng hư cấu **APP-101 / Sổ tay hiện trường** có Android/iOS bản **REL-42**. User A tạo ghi chú `NOTE-101` trong tenant A; user B thuộc tenant B khác; mỗi lần **hành động thật** tạo một event, có thể được lưu offline. Các event cần đo:

| Event | Thời điểm xảy ra | Ý nghĩa chính |
|---|---|---|
| `note_created` | Commit ghi chú thành công ở local database. | Một ghi chú mới được tạo, không phải mỗi lần server retry. |
| `note_sync_confirmed` | Server ứng dụng trả xác nhận cho NOTE-101. | Việc đồng bộ thành công, khác `note_created`. |
| `photo_attached` | Ảnh được gắn thành công vào note, file/local ref đã lưu. | Không đếm lần mở camera rồi cancel. |
| `onboarding_completed` | State machine onboarding đạt bước hoàn tất được định nghĩa. | Không phát mỗi lần screen compose/render lại. |
| `subscription_activated` | Server entitlement xác nhận trạng thái active đủ tiêu chuẩn. | Không đo bằng nút tap “Buy” hoặc purchase pending. |

Trong ví dụ, `EV-001` là event “note_created”, xảy ra **2026-04-20 09:00:00 Asia/Ho_Chi_Minh**, tương ứng **2026-04-20T02:00:00Z**. Mạng mất cho tới 14:00 cùng ngày; server nhận lúc **2026-04-20T07:00:05Z**. Hai lần gửi sau timeout cùng mang `event_id=EV-001`. Các mốc và IDs là **fixture độc lập**, không mô tả traffic hoặc user thật. `SPECIAL_NOTE` rỗng; không có `PRACTICE_CONTEXT` riêng.

### 1.3. Ba phát biểu phải tách

- “**Ghi sự kiện thành công**”: event đã được lưu bền cục bộ theo transaction/commit đã định nghĩa, chưa nhất thiết có internet.
- “**Gửi sự kiện thành công**”: có bằng chứng server xác nhận đã nhận/lưu idempotently, không chỉ HTTP request rời máy.
- “**Sự kiện xuất hiện trên dashboard**”: pipeline/server/provider xử lý/đồng bộ và dashboard lọc đúng schema/time window; 2xx chưa luôn đồng nghĩa hiển thị ngay trên báo cáo của third-party.

## 2. Định nghĩa semantics trước khi chọn SDK và hàng đợi

### 2.1. Một hành động người dùng và nhiều attempts

~~~mermaid
sequenceDiagram
    participant U as User
    participant App as App domain
    participant Q as Durable queue
    participant Net as Network
    participant S as Ingestion server
    U->>App: Create NOTE-101
    App->>Q: Commit event EV-001
    Q-->>App: Durable
    App->>Net: POST EV-001 attempt 1
    Net->>S: Delivered
    S->>S: INSERT UNIQUE(EV-001)
    S--xNet: Response lost
    Note over App,Q: Process killed / app relaunched
    Q->>Net: POST EV-001 attempt 2
    Net->>S: Same EV-001
    S->>S: Already exists -> duplicate ACK
    S-->>Q: ACK EV-001
    Q->>Q: Mark ACKED / prune
~~~

**Một hành động** tạo **một event_id** nhưng có thể có **0, 1 hoặc nhiều request attempts**. Đừng gán `event_id = UUID()` trong loop retry; đó là cách biến một sự kiện thành nhiều sự kiện.

### 2.2. Delivery guarantees thực tế

| Mô hình | Mô tả | Ứng dụng |
|---|---|---|
| **At-most-once** | Gửi một lần, có thể mất nếu crash/network fail. | Event ít quan trọng, chấp nhận sampling. |
| **At-least-once** | Lưu bền và retry cho tới ACK/TTL/policy; cùng event có thể tới server nhiều lần. | Durable analytics outbox. |
| **Effectively-once counting** | At-least-once delivery + stable event ID + server dedup. | Mục tiêu thống kê sự kiện không đếm trùng theo key/scope. |
| **Exactly-once end-to-end** | Khẳng định mạnh về toàn pipeline/báo cáo/side effects. | Không nên tuyên bố khi thiếu giao dịch xuyên device, network, backend, warehouse và provider. |

Nếu SQLite đã commit event và không bị uninstall/data wipe/eviction/quota policy, outbox có thể tồn tại qua process death. Tuy nhiên ngay cả thế, crash **trước commit**, thiết bị bị xóa dữ liệu, consent bị thu hồi, hàng đợi quá quota, hết hạn hoặc OS không cho upload vẫn khiến analytics không hoàn hảo. **Cam kết là semantics đã thiết kế trong scope kiểm chứng**, không phải 100% tuyệt đối.

### 2.3. Event analytics khác business transaction

Việc ghi NOTE-101 phục vụ người dùng phải **không bị analytics network chặn**. Nếu cùng một local DB, có thể transactionally commit note và analytics event để tránh gap; nếu nhiều stores/SDK riêng, không có atomicity mặc định. Analytics không phải audit ledger hoặc hệ thống thanh toán. Với `subscription_activated`, nguồn sự thật là server entitlement sau transaction StoreKit/Google Play Billing được xác minh, không phải mobile event tự báo.

### 2.4. Độ tin cậy cần chấp nhận những giới hạn cố ý

Một analytics event là dữ liệu có mục đích, retention, consent và budget riêng. Khi user không đồng ý analytics hoặc yêu cầu xóa, **không tiếp tục retry chỉ vì mục tiêu “không mất sự kiện”**. Data minimization và right-to-delete có thể ưu tiên hơn delivery. Những event bị drop vì policy phải được ghi ở **counters tổng hợp không nhạy cảm** nếu phù hợp, không tạo một bản tracking khác để vòng tránh consent.

## 3. Event envelope: ID, thời điểm, provenance và schema version

### 3.1. Đề xuất envelope tối thiểu

~~~json
{
  "event_id": "EV-001",
  "event_name": "note_created",
  "schema_version": 1,
  "occurred_at": "2026-04-20T02:00:00.000Z",
  "recorded_at": "2026-04-20T02:00:00.050Z",
  "event_source": "ios",
  "app_build": "REL-42",
  "installation_id": "INST-TEST-01",
  "actor_scope": "USER-A-TEST",
  "tenant_scope": "TENANT-A-TEST",
  "consent_epoch": 3,
  "properties": {
    "has_photo": false,
    "entry_mode": "offline"
  }
}
~~~

Đây là JSON minh họa, không phải **thông tin định danh thật** hay production API. `event_id` như “EV-001” chỉ dùng trong bài; production cần random UUID/ULID loại phù hợp có entropy cao, không đưa sequential user IDs dễ đoán làm identifier công khai. `installation_id` nếu dùng là một pseudonymous identifier có retention/consent phù hợp, **không** tương đương hardware fingerprint cố định.

### 3.2. Trường bắt buộc và tùy chọn

| Trường | Sinh ở đâu | Bất biến qua retries? | Vì sao |
|---|---|---|---|
| `event_id` | Tại **hành động thực** trước khi queue. | **Có.** | Khử trùng server. |
| `event_name` | Domain/adaptor event taxonomy. | Có. | Phân loại sự kiện. |
| `schema_version` | Tracking plan; đóng cùng payload. | Có. | Server decode/migrate. |
| `occurred_at` | Ngay lúc event xảy ra. | **Có.** | Phân tích theo event time. |
| `recorded_at` | Lúc ghi vào outbox/DB, có thể khác rất nhỏ. | Có, nếu được xác lập. | Phân biệt capture delay. |
| `received_at` | **Server** lúc accept request. | Tạo trên server, không từ client. | Theo dõi lag. |
| `installation_id` | App-scoped pseudonymous ID nếu thực cần. | Trong vòng đời hợp lệ, có thể rotate. | Phân biệt local source; privacy-sensitive. |
| `actor/tenant scope` | Theo authenticated context nếu được phép analytics. | Gắn snapshot đúng lúc event. | Tránh chuyển A sang B khi user switch. |
| `session_id` | Session manager theo định nghĩa sản phẩm. | Có cho event đã ghi. | Session metrics, không phải network batch ID. |
| `attempt_id` | Mỗi lần transport thử. | **Không.** | Observability của request attempts. |
| `queue_status` | Local store. | Không; state transitions. | Lease/retry/ACK. |
| `properties` | Whitelist theo event schema. | Có cho cùng logical event. | Không thay đổi payload sau retry. |

### 3.3. Không biến telemetry thành kho dữ liệu người dùng

Thay `properties.note_text` bằng các chỉ số được cho phép như `has_photo`, `field_count_bucket`; không gửi ghi chú bệnh nhân/địa chỉ cụ thể, số điện thoại, OAuth tokens, email, GPS chính xác hoặc ảnh vào analytics. Nếu cần nghiên cứu chi tiết, dùng một hệ thống được thiết kế với consent/quyền/retention riêng và không lách bằng “event properties”.

### 3.4. Stable ID và collision policy

Sinh UUID ngẫu nhiên một lần khi tạo logical event, **không phải dựa mỗi màn render**. Server dùng unique key có namespace phù hợp, ví dụ `(producer_app, event_id)` hoặc `(tenant_scope, event_id)` nếu tenant được xác minh và event ID đảm bảo global uniqueness trong app. Không chỉ unique `event_name + occurred_at`: hai hành động cùng mili-giây hoàn toàn có thể hợp lệ.

### 3.5. Khi event payload trùng ID nhưng khác nội dung

Server phải xem đây là **vi phạm bất biến payload**, không “last write wins” để sửa lịch sử. Có thể so stable canonical payload hash và trả conflict hoặc quarantine; không thay thế event đã chấp nhận bằng phiên bản có khác user/consent/time. Cẩn trọng canonical JSON: thứ tự object keys, Unicode normalization, decimal representation có thể làm hash khác dù ngữ nghĩa tương đương, nên hash **canonical representation đã định nghĩa** chứ không tùy serializer.

## 4. Thiết kế định danh chống trùng và tránh trộn người dùng

### 4.1. Vòng đời của event_id

~~~text
User action -> domain result -> generate event_id once
    -> commit outbox row
    -> attempt A (same ID)
    -> timeout / OS kill / lease expiry
    -> attempt B (same ID)
    -> server UNIQUE conflict means already accepted
    -> ACK only after server positive receipt
~~~

`event_id` không phải `attempt_id`, `request_id`, `session_id`, `order_id` hay ID của note. `note_id` có thể xuất hiện trong **backend nghiệp vụ** nhưng không mặc nhiên gửi vào analytics nếu có thể suy thông tin người dùng; sự kiện có thể dùng event ID để dedup mà không cần note ID.

### 4.2. Cùng người dùng, hai hành động thật

Nếu user A nhấn tạo **hai ghi chú khác nhau**, phải có EV-001 và EV-002, dù cùng event_name/time gần nhau. Nếu user retry một request tạo ghi chú vì UI timeout nhưng backend idempotency key cho biết **cùng một thao tác nghiệp vụ**, analytics phải theo **domain action identity** đã định nghĩa, không mỗi tap luôn tính một completion. Khác biệt giữa `button_tapped` và `note_created` là rất quan trọng.

### 4.3. Tài khoản chuyển A sang B khi còn hàng đợi

Hàng đợi phải lưu **owner/tenant snapshot** cùng event, không gắn actor hiện tại vào payload lúc upload. Khi B login, không được gửi event A với token B hoặc biến event A thành B; có thể giữ partition riêng, xóa theo chính sách, hoặc chỉ gửi lại sau auth scope đúng, tùy privacy/consent. Không chọn “tạm dùng token B vì có mạng” để tăng delivery rate.

### 4.4. Installation ID và app reinstall

`installation_id` không phải device ID toàn đời. Reinstall, app data wipe, user data reset, consent revocation có thể đổi hoặc xóa identifier. Nếu cố ghép bằng device fingerprint/advertising ID không có cơ sở phù hợp, sẽ vi phạm privacy; **không cần perfect identity stitching** để xây durable local queue.

### 4.5. Server-side uniqueness mới bảo đảm counting scope

Client-side `Set<String>` trong RAM chỉ ngăn trùng trên một phiên process, không chống retry sau crash hoặc duplicate do hai network requests đua nhau. Mọi payload hợp lệ khi server nhận phải đi qua **atomic unique insert** hoặc tương đương trước khi side effect/warehouse publish; check-then-insert không transaction là race condition.

## 5. Thời điểm phát sinh, thời điểm gửi và thời điểm nhận

### 5.1. Bốn mốc thời gian dễ bị nhầm

| Field | Giải nghĩa | Ai quyết định |
|---|---|---|
| `occurred_at` / event time | Hành động thực diễn ra. | Domain client/server theo source of truth. |
| `recorded_at` | Hàng đợi đã nhận event vào local persistent store. | Client store. |
| `sent_at` | Một attempt rời thiết bị, **không phải nguồn sự kiện**. | Transport layer, mỗi attempt khác. |
| `received_at` / ingestion time | Server chấp nhận request/ghi row. | Server clock. |

### 5.2. Ví dụ EV-001 mất mạng năm giờ

~~~text
2026-04-20 09:00:00 Asia/Ho_Chi_Minh = 02:00:00Z
    EV-001 occurred and recorded
09:00–14:00 local: network unavailable
14:00:05 local = 07:00:05Z: server received EV-001

Event day/hour: 20 April, 09:00 local
Ingestion hour: 20 April, 14:00 local
Lag approx: 5h 5s = 18,005 seconds
~~~

Không ghi đè `occurred_at=07:00:05Z` khi retry; nếu làm vậy biểu đồ “giờ tạo ghi chú” sẽ dồn mọi sự kiện offline vào giờ reconnect. Ingestion time vẫn giữ để giám sát sức khỏe pipeline và lọc late arrivals.

### 5.3. Đồng hồ client không phải chân lý tuyệt đối

Thiết bị có thể chỉnh giờ thủ công, clock skew, timezone thay đổi, DST, khởi động lại. Lưu **instant UTC + timezone/offset nếu phân tích giờ địa phương có cơ sở**, server nhận thời gian riêng, và phát hiện timestamp quá xa tương lai/quá cũ. Monotonic clock như `elapsedRealtime()` Android hoặc monotonic uptime iOS hỗ trợ đo interval **trong một boot/context** nhưng không trực tiếp chuyển thành timestamp UTC qua reboot nếu không có anchor/correction.

### 5.4. Sự kiện server có thể đáng tin hơn event client

`subscription_activated` nên được phát sinh từ server theo trạng thái entitlement đã xác minh: `occurred_at` gắn thời điểm business transition của server/receipt, không lấy thời điểm client bấm mua hoặc sync offline. Với `note_created` local, client event time có ý nghĩa nếu ứng dụng cho phép tạo offline. Tracking plan phải nói rõ mỗi event nguồn ở client hay server.

### 5.5. Đừng trộn date-time encoding

UTC ISO-8601 `2026-04-20T02:00:00.000Z` rõ ràng hơn `20/04/2026 09:00` thiếu timezone. Khi gửi epoch timestamps, ghi đơn vị rõ (`seconds`, `milliseconds`, `microseconds`): ví dụ cùng instant có giá trị `1776650400` giây, `1776650400000` mili-giây và `1776650400000000` micro-giây. Tính bằng API UTC/trusted parser thay vì nối string ngày/tháng tùy locale.

## 6. Hàng đợi bền trên thiết bị: durable outbox và state machine

### 6.1. Hàng đợi không phải một danh sách chờ trong bộ nhớ

~~~mermaid
stateDiagram-v2
  [*] --> PENDING: Domain event committed
  PENDING --> LEASED: Claim batch atomically
  LEASED --> ACKED: Positive server ACK
  LEASED --> PENDING: Timeout / retryable / lease expires
  LEASED --> REJECTED: Permanent schema/policy failure
  PENDING --> DROPPED: Consent revoked / TTL / retention policy
  LEASED --> DROPPED: Deletion/consent safety after fencing
  ACKED --> [*]: Local prune according to policy
  REJECTED --> [*]: Quarantine/aggregate diagnostics without PII
  DROPPED --> [*]: Secure deletion/cleanup
~~~

**PENDING** nghĩa là event đã lưu bền, **LEASED** nghĩa là một uploader tạm sở hữu một batch, **ACKED** là server đã xác nhận theo contract, **REJECTED** cần chẩn đoán permanent error, **DROPPED** là xóa có chủ ý vì policy/quota/retention. Không đồng nhất LEASED với gửi thành công.

### 6.2. Lược đồ local outbox đề xuất

~~~sql
CREATE TABLE event_outbox (
    event_id TEXT PRIMARY KEY,
    owner_scope TEXT,
    tenant_scope TEXT,
    consent_epoch INTEGER NOT NULL,
    event_name TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    occurred_at_ms INTEGER NOT NULL,
    recorded_at_ms INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    payload_digest TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK(status IN ('PENDING','LEASED','ACKED','REJECTED')),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_retry_at_ms INTEGER NOT NULL DEFAULT 0,
    lease_owner TEXT,
    lease_expires_at_ms INTEGER,
    created_at_ms INTEGER NOT NULL,
    updated_at_ms INTEGER NOT NULL
);
CREATE INDEX idx_outbox_ready
    ON event_outbox(status, next_retry_at_ms, occurred_at_ms);
CREATE INDEX idx_outbox_owner
    ON event_outbox(owner_scope, tenant_scope, status);
~~~

Đây là **SQL thiết kế**, không phải migration production đã chạy. Để đạt end-to-end reliability cần quyết định cách giữ `ACKED` (prune theo window), mã hóa/bảo vệ database, migration, concurrent connection và transaction isolation. Không đặt `DROPPED` trong CHECK nếu app xóa row ngay sau policy drop; nếu muốn audit cục bộ, mở rộng schema và retention có cơ sở.

### 6.3. Lease để phục hồi sau process death

Uploader A chọn batch 20 rows và đánh dấu `LEASED` với `lease_owner=RUN-A`, `lease_expires_at_ms`. Process bị kill; khi startup hoặc scheduled worker sau thời gian lease, uploader B reclaim batch (same event IDs), không tạo events mới. Nếu A sống lại gửi ACK quá trễ, phải có **fencing token/lease generation** để không xóa row mà B đã cập nhật; server vẫn dedup event IDs.

### 6.4. TTL, capacity và drop policy

Không giữ vô hạn vài triệu events trên điện thoại; xác lập cỡ batch, max bytes, max queue age, số lần thử, ưu tiên loại event và phân loại permanent error. Ví dụ telemetry thấp ưu tiên có thể bị drop khi quá quota; nếu `note_created` là nguồn business audit quan trọng thì analytics outbox **không** phải nơi giữ duy nhất, cần server/business audit ledger riêng. Drop policy phải được công bố/đồng thuận phù hợp, không biến “đã bảo đảm gửi” thành “tự xóa mà không báo”.

### 6.5. Đưa event vào queue trước khi yêu cầu OS chạy nền

Thứ tự an toàn: **commit local row → schedule/work signal → worker lấy row → HTTP**. Nếu schedule trước rồi app kill trước insert, worker chạy thấy queue rỗng và event mất. Nếu insert thành công nhưng schedule thất bại, một lần mở app/kết nối trở lại hoặc periodic fallback có thể reschedule, hàng đợi vẫn còn.

### 6.6. Không coi read-and-delete là delivery

Code `rows = dequeue(); delete(rows); post(rows)` làm mất event ngay khi process chết giữa delete và POST. Thay bằng claim/lease và chỉ mark ACKED/prune **sau** server contract ACK. Nếu server trả request 2xx nhưng body không cho biết từng ID được chấp nhận, cần định nghĩa rõ batch-level acknowledgment và xử lý một phần; không tự suy tất cả được nhận.

## 7. Ranh giới transaction và vị trí gọi analytics

### 7.1. Chọn trigger là kết quả nghiệp vụ đã commit

Một event `note_created` nên phát khi **local note insert transaction thành công**, không khi user mới focus text field hay khi UI `onClick` xảy ra nhưng validation fail. Với ứng dụng offline-first, có thể thiết kế note table + outbox row trong **cùng transaction SQLite**, làm cho note và event xuất hiện hoặc rollback cùng nhau:

~~~sql
BEGIN IMMEDIATE;
INSERT INTO notes(note_id, owner_id, title)
VALUES ('NOTE-101','USER-A-TEST','Fixture note');
INSERT INTO event_outbox(
  event_id, owner_scope, tenant_scope, consent_epoch,
  event_name, schema_version, occurred_at_ms, recorded_at_ms,
  payload_json, payload_digest, status, created_at_ms, updated_at_ms
) VALUES (
  'EV-001','USER-A-TEST','TENANT-A-TEST',3,
  'note_created',1,1776650400000,1776650400050,
  '{"has_photo":false}', 'DIGEST-FIXTURE-01', 'PENDING',
  1776650400050,1776650400050
);
COMMIT;
~~~

**Dữ kiện SQL trên chỉ minh họa**: timestamp epoch cần được tính/kiểm bằng UTC parser trước khi dùng, không tin số trong bản nháp. `DIGEST-FIXTURE-01` là placeholder, không phải SHA hash thật. Khi privacy consent **không cho phép analytics**, transaction note vẫn thành công nhưng **không insert outbox event**. Nếu analytics storage bị lỗi mà business requirement ưu tiên note, cần xác định atomicity/tradeoff thay vì làm mất dữ liệu người dùng.

### 7.2. Trường hợp nghiệp vụ và telemetry nằm ở hai databases

Không có transaction xuyên SQLite A và SDK B mặc định. Có thể ghi **business domain event outbox** cùng DB với nghiệp vụ rồi một bridge consumer chuyển sang analytics queue có cùng stable ID và privacy gate; hoặc chấp nhận một cửa sổ mất event và **đo** nó. Không khẳng định “transactional” khi thực chỉ là hai lời gọi song song.

### 7.3. UI render/recomposition không phải domain event

Android Compose có thể recompose, iOS SwiftUI có thể render lại, Activity/Scene có thể recreate; `screen_view` nếu track từ `onAppear` hoặc `LaunchedEffect` không có policy sẽ bắn trùng. Với `onboarding_completed`, gắn event vào **state transition bền** từ unfinished→finished, không vào redraw. `screen_view` có semantics riêng (mỗi screen entry) nhưng phải tránh double fire khi orientation change/multiwindow.

### 7.4. Event theo user action vs event theo server commit

`button_tapped` là hành động UI (có thể thất bại). `note_created` là local data commit. `note_sync_confirmed` là server ACK. `subscription_activated` là verified entitlement. Các events có nguồn và timepoints khác nhau; một UI click không được dùng làm proxy cho cả bốn KPI.

### 7.5. Không blocking main thread

DB write cần chạy qua coroutine/async database layer đúng quy tắc threading; không `runBlocking` trên UI. Event path có thể trả về sau một durable commit cần thiết nhưng tránh network sync trên main thread. Nếu note commit thành công và analytics enqueue fail, báo metric nội bộ theo privacy policy, không khiến note của user biến mất chỉ vì một dịch vụ marketing.

## 8. Android: kiến trúc Room outbox và WorkManager

### 8.1. Tách component để dễ kiểm

~~~mermaid
flowchart LR
  UI[Compose/View screen] --> DOMAIN[NoteUseCase]
  DOMAIN --> REPO[NoteRepository + tracking plan]
  REPO --> DB[(Room: notes + event_outbox)]
  DB --> WM[WorkManager: constrained flush]
  WM --> API[Ingestion HTTPS API]
  API --> SERVER[(Deduplicated server store)]
~~~

`NoteUseCase` quyết định **event nào xảy ra**. `TrackingRepository` serialize và insert row. `EventUploadWorker` thực hiện upload theo OS constraints. `Ingestion API` mới quyết định uniqueness toàn cục và ACK.

### 8.2. Tại sao WorkManager phù hợp

Theo [Android Developers — Task scheduling](https://developer.android.com/develop/background-work/background-tasks/persistent), WorkManager được thiết kế cho công việc cần chạy đáng tin cậy dù user rời màn hình, app process dừng hoặc thiết bị restart; **sending analytics to backend** là ví dụ trong tài liệu chính thức. Tuy nhiên OS có Doze, App Standby, network/battery constraints, quota và user force-stop, nên **không** hứa chạy ngay trong vài giây.

### 8.3. WorkManager không thay durable outbox

WorkManager lưu thông tin **work requests**, không tự biến event analytics thành record bền với event_id ổn định và consent/owner/ACK semantics. Nếu code đưa toàn bộ events vào `Data` input của job và enqueue nhiều work cho từng click, có thể gặp giới hạn payload, duplicate schedule và thiếu transaction với business DB. Nên dùng WorkManager như **tín hiệu flush**; dữ liệu cần gửi nằm trong local outbox có schema riêng.

### 8.4. Kích hoạt nhiều nơi, một logical flush

Có thể enqueue unique work khi outbox từ rỗng thành có row, khi app vào foreground, khi network regained và theo periodic fallback phù hợp. `ExistingWorkPolicy.KEEP` giảm duplicate scheduler work nhưng **không** tạo exactly-once network semantics; workers vẫn có thể retry, process die, và server phải dedup.

### 8.5. Giới hạn background network

Thiết bị có thể tạm dừng task khi màn khóa, battery saver, roaming/low-data modes, app force-stopped, hoặc app bị hạn chế background. Không dùng foreground service chỉ để gửi vài sự kiện marketing liên tục (dễ gây tiêu hao pin, notification và policy issue); dùng batch network constrained nonurgent. Thay đổi cách flush theo privacy và battery budget.

## 9. Android: code Room model và transaction một sự kiện

### 9.1. Entity bền (mẫu Kotlin)

~~~kotlin
@Entity(tableName = "event_outbox")
data class AnalyticsOutboxEntity(
    @PrimaryKey val eventId: String,
    val name: String,
    val ownerScope: String?,
    val tenantScope: String?,
    val consentEpoch: Long,
    val occurredAtEpochMs: Long,
    val recordedAtEpochMs: Long,
    val schemaVersion: Int,
    val payloadJson: String,
    val payloadDigest: String,
    val status: String = "PENDING",
    val attemptCount: Int = 0,
    val nextRetryAtMs: Long = 0L,
    val leaseOwner: String? = null,
    val leaseExpiresAtMs: Long? = null
)

@Dao
interface EventOutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(entity: AnalyticsOutboxEntity)

    @Query("""
        SELECT * FROM event_outbox
        WHERE status = 'PENDING' AND nextRetryAtMs <= :nowMs
        ORDER BY occurredAtEpochMs, eventId LIMIT :limit
    """)
    suspend fun ready(nowMs: Long, limit: Int): List<AnalyticsOutboxEntity>

    @Query("""
        UPDATE event_outbox SET status = 'ACKED'
        WHERE eventId IN (:ids) AND status IN ('PENDING','LEASED')
    """)
    suspend fun markAcked(ids: List<String>)
}
~~~

**Mẫu định hướng, chưa phải DAO production**. Để chạy cần imports Room/Entity/Dao và migration cho những cột thiếu (`updatedAt`, generation), transaction claim riêng và fencing. Query `ready` chỉ đọc PENDING nên **không claim**; không gọi đồng thời nhiều workers và cho rằng `ready` tránh race. Production dùng `@Transaction`/SQL conditional UPDATE và owner token để claim atomic, rồi chỉ ACK rows mình sở hữu hoặc đã xác minh contract.

### 9.2. Ghi event cùng note khi cùng database

~~~kotlin
class NoteRepository(
    private val db: AppDatabase,
    private val clock: Clock,
    private val consent: AnalyticsConsent,
    private val idFactory: EventIdFactory
) {
    suspend fun createNote(input: NoteInput, owner: Owner): String {
        val occurredAt = clock.instant().toEpochMilli()
        val id = idFactory.newEventId()
        val noteId = idFactory.newNoteId()

        db.withTransaction {
            db.noteDao().insert(NoteEntity(noteId, owner.userId, input.title))
            if (consent.allowsCollection(owner)) {
                db.eventDao().insert(
                    AnalyticsOutboxEntity(
                        eventId = id,
                        name = "note_created",
                        ownerScope = owner.analyticsScope,
                        tenantScope = owner.tenantAnalyticsScope,
                        consentEpoch = consent.epoch(owner),
                        occurredAtEpochMs = occurredAt,
                        recordedAtEpochMs = clock.instant().toEpochMilli(),
                        schemaVersion = 1,
                        payloadJson = """{"entry_mode":"offline"}""",
                        payloadDigest = "compute-canonical-digest"
                    )
                )
            }
        }
        return noteId
    }
}
~~~

Các classes như `AppDatabase`, `NoteInput`, `Owner`, `AnalyticsConsent`, `EventIdFactory` là **contracts giả**. Mã không compile độc lập, không truyền token hoặc note title vào analytics. `payloadDigest` trong ví dụ là placeholder: production phải tính canonical hash chính xác trước khi enqueue. Thiết kế consent snapshot cần được xác minh **lại lúc upload** vì người dùng có thể thu hồi quyền sau lúc enqueue. Với business transaction, lỗi insert event có thể rollback note; nếu mục tiêu note phải luôn lưu, cần policy fallback/tradeoff rõ thay vì âm thầm hứa cả hai atomic và không ảnh hưởng user.

### 9.3. Gắn thời điểm đúng ranh giới

`occurredAt` lấy tại thời điểm domain action được công nhận (trước/ở commit), `recordedAt` gần lúc outbox insert. Sau khi process restart, worker phải **đọc hai giá trị đã lưu**, không tính lại từ `System.currentTimeMillis()` lúc gửi.

### 9.4. Bất biến “sự kiện mới” trên UI

Nếu user double tap tạo note dẫn tới hai note hợp lệ thì hai `note_created` có hai IDs. Nếu backend/domain đã dùng idempotency key để gộp một thao tác và UI chỉ hiển thị một note, analytics cần nối vào **domain completion một lần**, không nhất thiết phát event mỗi tap. Định nghĩa denominator trước khi tối ưu conversion.

## 10. Android: WorkManager flush theo mạng và backoff

### 10.1. Lập lịch một công việc duy nhất

~~~kotlin
fun scheduleAnalyticsFlush(context: Context) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()
    val request = OneTimeWorkRequestBuilder<UploadAnalyticsWorker>()
        .setConstraints(constraints)
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30, TimeUnit.SECONDS
        )
        .build()

    WorkManager.getInstance(context)
        .enqueueUniqueWork(
            "analytics-outbox-flush",
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

Đây là mã Kotlin minh họa, cần các imports AndroidX WorkManager/Kotlin và class worker. `ExistingWorkPolicy.KEEP` tránh xếp nhiều job cùng tên khi job cũ chưa kết thúc; **không** ngăn hai uploaders trực tiếp hoặc duplicate server requests. Nếu công việc vừa hoàn tất và queue còn PENDING mới đến, nên có cơ chế lên lịch lại/foreground flush/periodic fallback, không ỷ lại một lần enqueue duy nhất.

### 10.2. WorkManager backoff và local event retry khác nhau

WorkManager `Result.retry()` áp dụng backoff ở **job level**; mỗi row cũng có thể có `attempt_count`, `next_retry_at_ms` tại **event level** để tránh một event poison chặn cả queue. Hai tầng không được cộng vào nhau không kiểm soát: nếu cả worker backoff và row backoff lớn có thể tăng time-to-deliver ngoài mục tiêu. Theo [Android — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work), WorkManager hỗ trợ linear/exponential, minimum 10 giây, mặc định exponential 30 giây. OS vẫn có thể hoãn lâu hơn.

### 10.3. Worker skeleton: không xóa trước ACK

~~~kotlin
class UploadAnalyticsWorker(
    appContext: Context,
    params: WorkerParameters,
    private val outbox: OutboxStore,
    private val api: EventIngestionClient
) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        val lease = outbox.claimNextBatch(
            maxItems = 20,
            owner = id.toString(),
            nowMs = System.currentTimeMillis()
        )
        if (lease.items.isEmpty()) return Result.success()
        try {
            val ack = api.upload(lease.items.map { it.envelope })
            outbox.applyServerAck(
                lease = lease,
                acceptedIds = ack.acceptedIds,
                duplicateIds = ack.duplicateIds,
                rejectedIds = ack.rejectedIds
            )
            return if (ack.hasRetryableItems) Result.retry()
                   else Result.success()
        } catch (ex: IOException) {
            outbox.releaseForRetry(lease)
            return Result.retry()
        }
    }
}
~~~

Các kiểu `OutboxStore`, `EventIngestionClient`, `Lease`, `Ack` là **interfaces giả**, không compile độc lập. Production cần kiểm `isStopped`/cancellation để không ACK sau revoke consent, per-row error, HTTP classification, account scope, lease fencing và retry policy. Đừng bắt mọi exception thành retry vô hạn; malformed payload 400 cần quarantine/fix schema, auth 401 cần auth recovery hoặc hold theo owner, 429/503 retry với backoff phù hợp.

### 10.4. Force-stop, reboot và device idle

WorkManager có cơ chế scheduling bền và reschedule theo điều kiện hỗ trợ, nhưng app **force-stopped** có thể không được tự chạy tới khi user mở lại; Android version/OEM/battery optimization ảnh hưởng. **Không** hứa “luôn gửi trước 10 giây” hay “gửi khi điện thoại tắt”. Đọc [Android — Persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent) và [Doze/App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby) trước khi đưa SLA vào product.

### 10.5. Battery/network budget

Batch 20–100 events tùy size, gửi theo mạng phù hợp, chống burst bằng jitter và bám giới hạn server. Không đánh thức thiết bị cho mỗi tap. Khi metered/roaming/low battery và không cần real-time analytics, có thể trì hoãn; tuy nhiên high-value compliance audit không nên gộp vào marketing analytics cần consent như một cớ cho background priority đặc biệt.

## 11. Android: giao dịch claim/ACK/lease an toàn hơn

### 11.1. Claim phải atomic

Một pattern tốt là **transaction**:

~~~text
BEGIN TRANSACTION
  1. Reclaim eligible LEASED rows whose lease expired.
  2. SELECT ready PENDING rows ordered by occurrence/id, LIMIT batch.
  3. Conditional UPDATE rows to LEASED, owner=RUN-X, generation += 1.
  4. Persist lease expiry and attempt_count, COMMIT.
Upload over network OUTSIDE transaction.
Upon ACK: conditional UPDATE only matching event_id, owner, generation.
~~~

Không giữ DB write transaction mở suốt HTTP request; sẽ block UI/cache, tăng deadlocks và chết process lúc transaction chưa hoàn thành. Lease được chọn có `generation` tăng đơn điệu để late worker không ghi đè state của uploader mới. Unique WorkManager request **không thay** DB claim khi có nhiều process/service/foreground flush.

### 11.2. Tranh chấp hai uploaders

Uploader A claim EV-001, lease hết hạn trước khi upload xong; uploader B reclaim và gửi lại EV-001. Server dedup vì same stable ID. Nếu A nhận ACK sau và cố set ACKED, có thể không cần đổi row nếu lease generation đã khác; B sẽ ACK theo state mới. Chặn race bằng conditional update:

~~~sql
UPDATE event_outbox
SET status = 'ACKED', updated_at_ms = :now
WHERE event_id = :eventId
  AND status = 'LEASED'
  AND lease_owner = :owner
  AND lease_generation = :generation;
~~~

Cột `lease_generation` là **mở rộng** so với schema mục 6; phải thêm bằng migration trước khi chạy query này. Không copy SQL vào production mà chưa triển khai schema tương ứng.

### 11.3. Idempotency ở hai tầng

Local `INSERT event_id PRIMARY KEY` tránh ứng dụng lưu hai rows cùng ID trên một installation. Server `UNIQUE(scope,event_id)` chống duplicate HTTP requests giữa các retries/devices. Không lấy local dedup làm bằng chứng server exactly once, và không lấy server dedup làm lý do bỏ queue idempotency/correctness.

### 11.4. ACK phải có semantics rõ

Ví dụ server trả:

~~~json
{
  "accepted": ["EV-001"],
  "duplicate": ["EV-002"],
  "retryable": ["EV-003"],
  "rejected": [
    {"event_id": "EV-004", "reason": "unsupported_schema"}
  ]
}
~~~

`accepted` và `duplicate` có thể được client ACK cho cùng payload đã verify; `retryable` giữ lại; `rejected` đưa vào quarantine/fail state không retry mù. Server **không** nên dùng duplicate response để thay đổi event cũ; nếu same ID different digest, trả conflict/alert. Phản hồi phải có correlation/batch ID và xác thực TLS/auth phù hợp.

### 11.5. HTTP timeout sau server commit

Nếu server commit EV-001 nhưng response bị rớt, client nhìn thấy `IOException`. Mặc định **không biết** server đã nhận hay chưa, nên giữ event và retry cùng ID. Server thấy duplicate và trả ACK. Đừng đánh event là failed-permanent chỉ vì timeout, cũng đừng generate ID mới để “thử lại từ đầu”.

## 12. iOS: ghi event bền trước khi ứng dụng bị suspend

### 12.1. Thực trạng lifecycle iOS

SwiftUI Scene `scenePhase`, UIKit lifecycle callbacks, memory pressure, user swipe-away/force quit và iOS scheduling không bảo đảm có callback “sắp bị kill” để kịp flush network. Phải persist event **tại thời điểm occurrence**, không đợi `applicationDidEnterBackground` mới tạo ID và lưu hàng đợi. Nếu OS kill process trước commit, event không được ghi; giải quyết bằng transaction và cẩn trọng trigger point.

### 12.2. Store lựa chọn

| Cơ chế | Có thể bền qua process death? | Lưu ý |
|---|---|---|
| In-memory array/actor only | **Không.** | Chỉ dùng buffer ngắn trong process, không source of truth. |
| `UserDefaults` | Có persistence nhưng không phù hợp event queue giao dịch/race lớn. | Thiếu transaction/lease/query/size control. |
| SQLite/Core Data/SwiftData | Có thể bền khi commit được, hỗ trợ quản lý schema. | Cần thiết kế transaction, storage protection và migration. |
| File JSON append-only | Có thể nếu fsync/atomic append đúng. | Khó index/dedup/partial ACK/concurrency; dễ lỗi. |
| Keychain | Lưu bí mật nhạy cảm, **không phù hợp một outbox analytics số lượng lớn**. | Access semantics khác, không phải event database. |

Chọn database đã có trong app nếu transaction với domain note cần atomic. Với Analytics SDK riêng, kiểm chính sách SDK về offline caching, storage, consent và event dedup; không giả tự truy cập DB nội bộ của SDK.

### 12.3. Các thông số không phụ thuộc OS scheduling

`event_id` được sinh trước persistence, `occurred_at` capture ở domain completion, `payload` immutable. Khi app foreground lại, đọc các rows chưa ACK và schedule flush. Nếu user offline nhiều ngày, queue vẫn có thể tồn tại **theo retention/capacity policy** nhưng không bảo đảm nhà cung cấp GA4 chấp nhận event timestamp cũ như ý.

### 12.4. Hạn chế background execution

Apple [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) cho phép đăng ký/schedule work khi hệ thống xét phù hợp, nhưng **không bảo đảm thời điểm cụ thể**; tài liệu debug còn lưu ý task có thể được launch sau nhiều giờ. `BGAppRefreshTask` và `BGProcessingTask` có mục đích, config và constraints khác; App Review không chấp nhận dùng private debug APIs trong binary production.

### 12.5. Finite background time khi vừa chuyển nền

`UIApplication.beginBackgroundTask(expirationHandler:)` có thể xin một khoảng thời gian hữu hạn để hoàn tất thao tác quan trọng khi app rời foreground; phải cân bằng với `endBackgroundTask` và xử lý expiration. Nó **không** là API cho analytics chạy vô hạn, và không được dùng như lý do để đợi tới background mới ghi event vào DB.

## 13. iOS: Swift SQLite outbox skeleton và unit boundaries

### 13.1. Event model bất biến

~~~swift
import Foundation

struct AnalyticsEvent: Codable, Identifiable {
    let id: UUID
    let name: String
    let schemaVersion: Int
    let occurredAt: Date
    let recordedAt: Date
    let ownerScope: String?
    let tenantScope: String?
    let consentEpoch: Int
    let properties: [String: String]
}

protocol AnalyticsEventOutbox {
    // Must persist in an explicit DB transaction.
    func append(_ event: AnalyticsEvent) async throws
    func claimBatch(limit: Int, owner: String) async throws -> [AnalyticsEvent]
    func acknowledge(ids: [UUID], owner: String) async throws
    func releaseForRetry(ids: [UUID], owner: String) async throws
}
~~~

Protocol là **contract**, chưa cài đặt SQLite. `append` không nên chỉ lưu vào `@State`/`ObservableObject`. `acknowledge` production cần generation/fencing/consent recheck, không chỉ owner string; `claimBatch` phải atomic. Type `[String:String]` đơn giản, còn production payload có schema typed và canonical serialization cụ thể.

### 13.2. Service event creation

~~~swift
import Foundation

struct ConsentSnapshot {
    let allowsAnalytics: Bool
    let epoch: Int
}

final class NoteAnalyticsRecorder {
    private let outbox: AnalyticsEventOutbox
    private let now: () -> Date

    init(outbox: AnalyticsEventOutbox, now: @escaping () -> Date = Date.init) {
        self.outbox = outbox
        self.now = now
    }

    func recordCreatedNote(
        ownerScope: String?,
        tenantScope: String?,
        consent: ConsentSnapshot
    ) async throws {
        guard consent.allowsAnalytics else { return }
        let happened = now()
        let event = AnalyticsEvent(
            id: UUID(),
            name: "note_created",
            schemaVersion: 1,
            occurredAt: happened,
            recordedAt: now(),
            ownerScope: ownerScope,
            tenantScope: tenantScope,
            consentEpoch: consent.epoch,
            properties: ["entry_mode": "offline"]
        )
        try await outbox.append(event)
    }
}
~~~

**Lưu ý quan trọng:** recorder độc lập này **không** bảo đảm atomic với note DB commit. Nếu user ghi note xong, app kill trước `recordCreatedNote` thì event mất; muốn atomic hãy đặt insert outbox **trong transaction cùng note store** hoặc có cơ chế event log bền/bridge. Không gọi recorder khi chỉ mới tap nút mà business commit fail. `UUID()` một lần khi khởi tạo event; retry đọc lại ID đã lưu, không gọi recorder lần nữa.

### 13.3. Swift actor không tự biến dữ liệu thành durable

Một `actor AnalyticsQueue` giữ `var events:[AnalyticsEvent]` chỉ serialize access trong **process hiện tại**, nhưng kill/restart vẫn mất mảng. Actor rất hữu ích để điều phối DB writes và network concurrency, nhưng source of truth phải là persistence. Đừng nhầm thread safety với persistence.

### 13.4. Crash trong transaction

SQLite transaction chưa commit bị rollback sau process death, còn transaction đã commit là trạng thái bền trong giới hạn filesystem/SQLite sync policy. WAL giúp concurrency nhưng không bỏ qua thiết lập durability, encryption/file protection/migration. QA phải thử kill process ở **trước commit**, **sau commit**, **giữa upload**, và **sau server accepted trước ACK**.

### 13.5. Tại sao không dùng URLSession chung làm queue

`URLSession` chịu trách nhiệm network tasks; nó không định nghĩa event-domain unique ID, consent epoch, schema migration, retention/partial ACK và conflict digest. Dù dùng background uploads, vẫn cần outbox để quản lý canonical event và biết khi nào có thể xóa.

## 14. iOS: BGTaskScheduler là tín hiệu flush, không phải đồng hồ hẹn giờ

### 14.1. Sắp lịch theo event và constraints

~~~swift
import BackgroundTasks

func scheduleAnalyticsProcessing() {
    let request = BGProcessingTaskRequest(
        identifier: "com.example.fieldnotes.analytics-flush"
    )
    request.requiresNetworkConnectivity = true
    request.requiresExternalPower = false
    request.earliestBeginDate = Date().addingTimeInterval(15 * 60)
    do {
        try BGTaskScheduler.shared.submit(request)
    } catch {
        // Privacy-safe diagnostic; outbox remains durable.
    }
}
~~~

**`earliestBeginDate` là “không sớm hơn”, không phải “chạy đúng sau 15 phút”**. Production phải khai báo permitted identifiers/background modes phù hợp, register launch handler sớm trong app lifecycle, xử lý expiration, complete task theo API iOS version, và kiểm chính sách OS. Không chọn `requiresExternalPower=false` làm đảm bảo job sẽ chạy khi điện thoại pin thấp. Trên iOS versions mới, framework có thêm APIs; chọn đúng deployment target/release docs.

### 14.2. Thực hiện trong cửa sổ OS cho phép

Launch handler nên mở DB, claim một batch giới hạn, gửi network, persist ACK/retry state và gọi `setTaskCompleted(success:)` phù hợp. Expiration handler phải cancel/stop task có kiểm soát, giữ rows chưa ACK ở lease recovery. Đừng blocking main thread hoặc giữ một request không giới hạn làm OS terminate app; chia batch theo time budget.

### 14.3. ScenePhase và foreground recovery

Khi `scenePhase` chuyển active, app có thể schedule flush và cố thực hiện một lần theo UI/network/battery policy. `scenePhase=.background` không bảo đảm có đủ thời gian network; cứ đảm bảo event đã commit trước đó. Với nhiều scenes/multiwindow, tránh mỗi scene khởi tạo uploader độc lập không có DB claim.

### 14.4. Debugging BGTasks

Apple có private debugger simulation functions dùng trong phát triển để giả lập launch/expiration, nhưng **không được ship references private APIs trong App Store binary**. Kết quả từ simulator debug chỉ xác minh handler branch, không chứng minh iOS production scheduling SLA. Cần actual device QA về suspension/locked screen/battery/network.

### 14.5. User force quit và background permissions

Người dùng force quit có thể làm background relaunch không xảy ra theo behavior iOS; BGTaskScheduler còn chịu tài nguyên/battery/usage patterns. Hãy giữ queue để gửi lúc app mở lại, **không** hứa guaranteed delivery khi user không bao giờ mở lại app hoặc xóa ứng dụng.

## 15. iOS: URLSession background upload có thể hỗ trợ, nhưng có giới hạn

### 15.1. Khi nào cân nhắc background URLSession

Nếu batching tạo một request upload file lớn hoặc cần giữ transfer sau suspension, `URLSessionConfiguration.background(withIdentifier:)` có thể hữu ích. Apple nêu background URLSession hỗ trợ HTTP(S) upload từ **file**, không bảo đảm data/stream upload vẫn chạy sau app exits; phải có delegate và identifier ổn định cho session.

### 15.2. File-backed upload từ outbox batch

~~~swift
import Foundation

let config = URLSessionConfiguration.background(
    withIdentifier: "com.example.fieldnotes.analytics-transfer"
)
config.isDiscretionary = true
config.sessionSendsLaunchEvents = true
// Production requires a persistent delegate and relaunch handling.
// let session = URLSession(configuration: config, delegate: uploader, delegateQueue: nil)
// let uploadTask = session.uploadTask(with: request, fromFile: durableBatchFileURL)
// uploadTask.resume()
~~~

Đây là **skeleton**, không đủ tự upload vì chưa định nghĩa delegate/request/file/authorization. File chứa event payload cần được tạo bền, bảo vệ file protection/consent và cleanup đúng khi server ACK. Không dùng API secret/thông tin nhạy cảm hardcoded trong app để gọi GA4 Measurement Protocol từ mobile.

### 15.3. Tại sao background session không tự tạo exactly once

OS có thể tiếp tục transfer sau app suspend, nhưng app vẫn có thể mất response handler/need relaunch, network retry, server commit trước timeout. Khi xử lý delegate completion, vẫn phải map task/batch tới stable event IDs và **server-level dedup**, sau đó cập nhật outbox trong transaction. Các file batch cũ phải được reconcile với event IDs khi app restart, không tạo events mới.

### 15.4. Tránh biến mỗi event thành một background task

Apple cảnh báo launching nhiều ngàn background URLSession tasks có overhead và rate limiter, đặc biệt khi relaunch liên tục. Gom events vào những batches có kích thước/hạn quyền hợp lý, và đừng buộc iOS wake riêng cho mỗi `screen_view`.

### 15.5. Quyết định theo yêu cầu ứng dụng

Analytics telemetry thường **không cấp bách**, nên một durable SQLite outbox + foreground flush + opportunistic BGTask là đủ. Chỉ dùng background URLSession khi thật sự cần transfer/persistence qua suspension và có capacity/policy/energy budget; không gọi “mạnh hơn” theo nghĩa luôn chạy ngay. Bài toán chia sẻ ảnh lớn/data sync quan trọng khác về ưu tiên và có thể cần architecture riêng.

## 16. Server ingestion: idempotent key và xác nhận có ý nghĩa

### 16.1. Endpoint không nên tin mọi field do client gửi

Thiết kế endpoint giả `POST /v1/analytics/events:batch` qua HTTPS. Server:

1. Authenticate transport/app/session theo yêu cầu; không nhúng shared analytics server secret trong IPA/APK.
2. Validate schema version, event name, type/size, required timestamps và batch count.
3. Kiểm actor/tenant authorization từ **authenticated server context**, không chỉ từ `tenant_scope` do client tự khai.
4. Xác định privacy/consent retention policy, reject dữ liệu bị cấm.
5. Dùng atomic unique insert theo `(producer_namespace,event_id)`.
6. So payload digest với row đã nhận nếu duplicate key; cùng key khác payload là **conflict**, không tự thay.
7. Commit acceptance và/outbox for downstream trong một transaction nếu pipeline có nhiều stages.
8. Trả **per-event ACK** phân biệt accepted/duplicate/retryable/rejected.

### 16.2. Server response nên định danh rõ từng phần tử

~~~json
{
  "batch_id": "BATCH-TEST-007",
  "results": [
    {"event_id": "EV-001", "status": "accepted"},
    {"event_id": "EV-002", "status": "duplicate"},
    {"event_id": "EV-003", "status": "retryable", "retry_after_ms": 60000},
    {"event_id": "EV-004", "status": "rejected", "reason": "invalid_schema"}
  ],
  "server_time": "2026-04-20T07:00:05.000Z"
}
~~~

Không để response chứa status của event **không nằm trong request** được dùng để xóa bất kỳ row khác. Client phải map ID theo batch đã lease, owner/generation/fencing và consent; nếu response thiếu một ID thì row đó vẫn ở trạng thái không chắc chắn, không được ACK bằng suy đoán.

### 16.3. Authentication và dedup scope

Nếu server dùng unique key `(tenant_id, event_id)` nhưng tenant ID được lấy trực tiếp từ payload chưa được kiểm, attacker có thể replay vào tenant khác. Scope phải được xác định từ trusted auth context và policy; `event_id` có entropy phù hợp để ngăn đoán, không được dùng như bearer token. Khi event được ghi offline nhưng user logout, client có thể giữ attribution snapshot A và chờ A auth hợp lệ hoặc xóa theo policy, **không dùng token B** để cố send event A.

### 16.4. Server receipt không có nghĩa đã được báo cáo trên dashboard

Server có thể ACK khi row đã **durably accepted** vào ingestion DB hoặc durable log/outbox; downstream warehouse, BI aggregation và third-party SDK export còn asynchronous. Xác lập contract “ACK = accepted into durable trusted ingestion”, không viết “ACK = mọi dashboard đã cập nhật”. Nếu server ACK trước khi ghi bền rồi process crash, vẫn có thể mất event dù client đã xóa; đây là lỗi contract cần tránh.

### 16.5. Partial acceptance và poison event

Một event sai schema không được chặn 19 event hợp lệ mãi mãi. Batch endpoint có thể chấp nhận theo từng ID hoặc reject toàn batch với lỗi có thể sửa; cần client biết kiểu response. Với poison event v1 không còn support, đưa vào quarantine theo retention/privacy có kiểm soát, báo bộ đếm lỗi và shipping fix, không retry 400 vĩnh viễn gây pin/bandwidth waste.

## 17. Server unique constraints, atomic upsert và downstream publish

### 17.1. PostgreSQL schema minh họa

~~~sql
CREATE TABLE analytics_ingested_events (
    producer_namespace TEXT NOT NULL,
    event_id UUID NOT NULL,
    actor_scope TEXT,
    tenant_scope TEXT,
    event_name TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload_json JSONB NOT NULL,
    payload_sha256 TEXT NOT NULL,
    PRIMARY KEY (producer_namespace, event_id)
);

CREATE INDEX idx_ingestion_occurred
  ON analytics_ingested_events(occurred_at, event_name);
CREATE INDEX idx_ingestion_received
  ON analytics_ingested_events(received_at);
~~~

`EV-001` là ID ký hiệu; bảng thực sử dụng `UUID`. Khi dùng ULID hoặc custom ID, chọn column type và validator phù hợp. Không dùng `user_id` thô nếu analytics privacy policy không cho phép; ví dụ `actor_scope` chỉ lưu nếu có lawful basis và retention rõ.

### 17.2. Insert duplicate atomically

~~~sql
INSERT INTO analytics_ingested_events (
    producer_namespace, event_id, actor_scope, tenant_scope,
    event_name, schema_version, occurred_at,
    payload_json, payload_sha256
) VALUES (
    :namespace, :event_id, :actor, :tenant,
    :name, :version, :occurred,
    CAST(:payload AS jsonb), :digest
)
ON CONFLICT (producer_namespace, event_id) DO NOTHING
RETURNING event_id;
~~~

Nếu trả row, đây là insert mới; nếu không trả, **phải SELECT stored payload hash/identity** để phân biệt same-event duplicate với same-ID different-content conflict. Tất cả trong transaction/consistency design phù hợp; không chỉ `SELECT exists` rồi `INSERT` vì hai workers có thể đua nhau. Với multi-region eventual consistency, unique key trong một Postgres primary không tự giải quyết cross-region split-brain; cần routing/coordination/durable dedup architecture đúng deployment.

### 17.3. Dedup window và event lifetime

Nếu dedup table xóa event IDs sau 7 ngày nhưng client giữ queue offline 30 ngày, một event có thể được gửi lại sau ngày thứ 10 và bị đếm lần hai. Đặt **retention của dedup tombstone ≥ max accepted replay window**, hoặc thiết kế idempotency state ngoài raw event table và chính sách late drop. Không giả retention forever khi privacy laws đòi deletion; phải định nghĩa lifecycle/idempotency/replay window nhất quán.

### 17.4. Ingestion và warehouse là hai commit boundaries

~~~mermaid
flowchart LR
  DEV[Mobile durable outbox] --> API[Authenticated ingestion]
  API --> DB[(Unique event table)]
  API --> OUTBOX[(Server downstream outbox)]
  DB --> ACK[Per-event ACK]
  OUTBOX --> QUEUE[Broker / warehouse pipeline]
  QUEUE --> REPORT[Event-time materialized views]
~~~

Nếu server ghi DB rồi publish broker mà broker fail, outbox server giúp retry không mất. Nếu publish broker trước rồi DB insert fail, consumer có thể thấy duplicate/phantom. Một **transactional outbox** phía server là pattern để nối durable ingest với downstream, không cần giữ client chờ toàn warehouse.

### 17.5. Chống replay độc hại

Idempotency key không là cơ chế xác thực; attacker có thể gửi cùng ID liên tục hoặc create ID mới vô hạn. Áp dụng auth, scope validation, rate limits, payload cap, reject dangerous properties, quota tenant và security monitoring. Với analytics dựa client, không coi event count là số giao dịch tài chính xác thực; client có thể bị sửa/hook.

## 18. Event time, ingestion time và xử lý dữ liệu đến muộn

### 18.1. Hai cách nhóm dữ liệu dẫn đến hai biểu đồ khác nhau

EV-001 được tạo lúc 09:00 VN, nhận lúc 14:00:05 VN:

| Báo cáo | Cột dùng | EV-001 thuộc bucket |
|---|---|---|
| User action by hour | `occurred_at` | 09:00–09:59 local |
| Ingestion arrival by hour | `received_at` | 14:00–14:59 local |
| Upload lag | `received_at - occurred_at` | 18.005 giây nếu clock đúng |
| Retry attempts | Transport attempt log | Có thể 2 requests cho 1 event |
| Unique user action | Dedup `event_id` | **1** event được nhận |

Không phải mọi báo cáo phải dùng event time: vận hành pipeline cần ingestion rate và backlog theo received time, còn retention/activation cần event time theo tracking plan. Đừng so hai nhóm số lượng với timestamp policy khác nhau rồi kết luận có drop.

### 18.2. Windowing, late arrivals và watermark

Một warehouse/stream processor có thể tính “số ghi chú tạo mỗi giờ” theo `occurred_at`, nhưng chờ dữ liệu muộn trong **allowed lateness window** (ví dụ 24 giờ theo SLA nội bộ giả định). Nếu EV-001 tới sau 5 giờ, phải có cách cập nhật bucket 09:00 hoặc đánh dấu dữ liệu tạm. Không tự đặt **24 giờ** làm giới hạn Apple/Google; đó là lựa chọn pipeline sản phẩm. Các báo cáo ngày có thể được restate hoặc chấp nhận late-drop theo policy được công bố.

### 18.3. Event-time attribution không tự bảo toàn session

Nếu event offline gửi muộn, `session_id` và campaign attribution cần thiết kế theo event occurrence và provider-specific rules, nhưng GA4/attribution providers có cửa sổ nhận dữ liệu riêng. “Đã lưu timestamp gốc” **không** bảo đảm sự kiện được ghi đúng campaign/key event sau nhiều ngày. Trình bày rõ giới hạn khi gọi provider và khi tính dữ liệu warehouse của mình.

### 18.4. Lưu timezone cho phân tích địa phương có cơ sở

Để phân tích “người dùng hoạt động lúc nào trong giờ địa phương”, có thể lưu `occurred_at_utc` cùng timezone identifier/offset **nếu cần và được privacy cho phép**. Timezone có thể tiết lộ vùng sinh hoạt; không lưu GPS chính xác chỉ để biết ngày địa phương. Khi báo cáo, dùng timezone business chuẩn hoặc region aggregate thay vì tùy ý sửa timestamp UTC.

### 18.5. Sự kiện đến từ nhiều thiết bị không có thứ tự toàn cục

Một user A tạo note offline trên iPhone, đồng thời sửa trên Android. Cả hai có occurred_at theo đồng hồ khác, server nhận đảo thứ tự. Không suy absolute business order chỉ từ client timestamps; nếu cần ordering mạnh, dùng server revision/version vector/domain ordering, và analytics order được định nghĩa rõ. Dedup event IDs giải quyết **same event retries**, không giải quyết **conflict giữa hai hành động hợp lệ**.

### 18.6. Biểu đồ cập nhật muộn không được gọi là gian lận

Nếu dashboard hôm nay đổi số liệu ngày hôm qua do late arrivals, đó có thể là pipeline bình thường theo event-time semantics. Cần ghi last-updated/watermark/late-event share và provisional vs finalized cohorts. Ngược lại, nếu session attribution mất sau provider 48h window, không tự sửa số server received để che sai lệch.

## 19. Clock skew, reboot, DST và giới hạn timestamp của analytics provider

### 19.1. Wall clock và monotonic clock giải quyết hai câu hỏi

- `Instant.now()` / `Date()` tạo timestamp theo UTC wall clock, dùng gắn sự kiện vào lịch.
- `SystemClock.elapsedRealtime()` / monotonic APIs dùng **duration trong một boot** và chịu ít ảnh hưởng chỉnh giờ thủ công hơn.
- Khi reboot, monotonic anchor thay; **không** tiếp tục trừ hai monotonic values qua boot như cùng trục thời gian.
- Nếu device lệch +2 giờ, event time lệch +2 giờ dù request tới server chính xác. Nên có `clock_offset_estimate` từ trusted server time nếu thật sự cần, ghi **uncertainty** và không âm thầm sửa raw timestamp của người dùng.

### 19.2. Định nghĩa lag khi đồng hồ lệch

`received_at - occurred_at` có thể âm nếu client clock đi trước server. Không tự coi lag âm là zero rồi bỏ vấn đề; báo **negative-lag count** và clock skew anomalies. Có thể dùng `recorded_at`/`sent_at`/monotonic duration cho diagnostics trong cùng boot, server receive clock cho trust anchor. “Client timestamp nằm trong tương lai” cần xử lý/quarantine theo threshold, không sửa thành `now` một cách vô điều kiện.

### 19.3. Timezone và DST

`2026-04-20T02:00:00Z` tương ứng 09:00 Asia/Ho_Chi_Minh, timezone UTC+7 tại thời điểm fixture, không có DST. Nhưng một thiết bị ở khu vực có DST có giờ “02:30” xuất hiện hai lần hoặc không tồn tại. Lưu `UTC instant` và timezone ID nếu cần phân tích local date, không tự tính thêm 7 giờ cho mọi user.

### 19.4. GA4 Measurement Protocol giới hạn event backdating

Theo [Google — Send Measurement Protocol events](https://developers.google.com/analytics/devguides/collection/protocol/ga4/sending-events) và [GA4 reference](https://developers.google.com/analytics/devguides/collection/protocol/ga4/reference), `timestamp_micros` là **Unix microseconds**; events có thể backdate tối đa **72 giờ**. Nếu gửi event cũ hơn 72h:

- `validation_behavior=RELAXED`/mặc định: Google Analytics có thể nhận nhưng **đưa timestamp về mốc 72 giờ trước collection**, không giữ nguyên event time gốc.
- `validation_behavior=ENFORCE_RECOMMENDATIONS`: Google Analytics **từ chối** event ngoài khoảng hỗ trợ.
- Các cửa sổ session attribution, key event/conversion có giới hạn **riêng** (tài liệu hiện nêu 24h cho session attributes, 48h cho key-event joining, điều kiện liên quan cụ thể).

Vì vậy một local queue giữ event 7 ngày **không** bảo đảm GA4 báo chính xác ngày cũ chỉ vì đã lưu `occurred_at`. Có thể giữ raw event-time tại first-party warehouse theo chính sách, gửi provider theo giới hạn, hoặc quyết định drop/aggregate; **không tự dời thời điểm phát sinh mà gọi đó là dữ liệu gốc**.

### 19.5. Provider SDK và Measurement Protocol không giống nhau

GA4 Measurement Protocol có request schema/validation/attribution constraints; Firebase Analytics SDK có collection/upload behavior của SDK riêng. Không lấy tham số `api_secret` của Measurement Protocol gắn vào app mobile để bypass backend. Đối chiếu docs từng provider/SDK/version và policy consent, không giả mọi SDK có event_id dedup mặc định.

### 19.6. Epoch units

~~~text
Example instant:
  2026-04-20T02:00:00.000Z

Unix seconds:      1776650400
Unix milliseconds: 1776650400000
Unix microseconds: 1776650400000000
~~~

Trong code, `Date().timeIntervalSince1970` là seconds dạng Double; `Instant.toEpochMilli()` trả milliseconds; Google MP `timestamp_micros` dùng microseconds. Nếu gửi milliseconds vào trường microseconds, sự kiện bị chuyển về năm 1970 hoặc bị provider reject/clamp tùy validation; đặt unit trong field name/schema.

## 20. Retry, error taxonomy, backpressure và sự kiện lỗi vĩnh viễn

### 20.1. Không retry cùng cách cho mọi lỗi

| Tình huống | Nhận thức của client | Quy tắc hợp lý |
|---|---|---|
| Offline/DNS/timeout | Server có thể chưa nhận **hoặc đã commit trước khi response rớt**. | Giữ same event ID, retry với backoff/jitter. |
| HTTP 500/502/503 | Server không đảm bảo request đã xử lý hay chưa. | Retry idempotently, theo Retry-After nếu có. |
| HTTP 429 | Quota/rate limit. | Theo Retry-After/backoff, giảm batch/adaptive throughput. |
| HTTP 408 | Request timeout, không biết side effect. | Retry same ID, kiểm server dedup. |
| HTTP 401 | Auth hết hạn/chưa hợp lệ. | Refresh đúng owner; hold/partition; không dùng token người khác. |
| HTTP 403 | Không đủ quyền hoặc bị policy chặn. | Quarantine/owner remediation; không retry mãi. |
| HTTP 400/422 schema | Payload/type/schema lỗi. | Permanent rejection/quarantine; shipping fix/migration. |
| HTTP 409 same ID diff digest | Identity conflict. | Security/schema invariant violation, không overwrite. |
| Per-event accepted/duplicate | Server có bằng chứng đã lưu chính sự kiện đó. | Mark ACKED, prune theo retention. |
| Consent revoked/deletion | Chính sách không cho gửi nữa. | Cancel/clear matching queue theo policy, không retry. |

**2xx từ server chưa đủ** nếu API contract không rõ batch ACK hoặc nhà cung cấp analytics nhận nhưng sau đó bỏ parameters. Nếu có 207/partial semantics, nên parse per-ID, không mark toàn bộ batch thành ACKED.

### 20.2. Backoff có jitter

Một chính sách giả định:

\[
delay_n=\min(2^n\times 10\ \mathrm{s},\ 30\ \mathrm{min})\times U(0.5,1.5).
\]

Với `n=0`: base 10 giây, khoảng jitter 5–15 giây. Với `n=1`: 20 giây, jitter 10–30 giây. Đây là **ví dụ nội bộ**, không phải WorkManager exact scheduling hoặc API provider SLA. Dùng clock test injection và cap, kiểm Retry-After; nếu policy cần không bao giờ vượt max 30 phút thực, phải clamp **sau jitter** hoặc thay công thức, vì công thức trên có thể tạo 45 phút. Không chạy retry loop busy khi device offline.

### 20.3. Backpressure và quota

Nếu app tạo 5 events/giây trong một screen loop do bug, queue có thể chiếm GB. Cần rate/sampling policies, maximum queue bytes/age, batch size, priority, dedup at source, và metric `events_dropped_by_reason` dưới privacy restrictions. Đừng bỏ dữ liệu bừa để giảm dung lượng khi business KPI cần toàn bộ event; sửa phát trùng đầu nguồn và chia rõ loại event.

### 20.4. Poison queue

Một event cũ schema v0 thiếu field được server yêu cầu có thể bị 400 mãi mãi. Đưa vào `REJECTED`, aggregate error counter, không khiến tất cả events mới bị fail cùng batch vô hạn. Với vendor-specific limitations (GA4 72h backdating) có thể giữ riêng trong first-party archive có retention hoặc bỏ vendor delivery; **không tự sửa occurred_at** để né validation mà không đánh dấu transformation.

### 20.5. Retry storms sau khi có mạng

Nếu 100.000 devices cùng reconnect, gửi toàn queue đồng thời sẽ làm server 429/503. Jitter, token bucket, per-device batch cap, server protection và Retry-After giúp tránh. Chia nhỏ theo retention/priority, không gửi nhiều ngàn URLSession tasks hoặc network request cho từng event.

### 20.6. Offline và auth khác nhau

Client có thể online nhưng `401` do token expired; không phải “offline” và không nên retry network liên tục mà không refresh auth. User A logout rồi B login phải ngăn callback network gắn nhầm owner; queue rows A có thể bị xóa/giữ theo consent và policy nhưng không gửi bằng token B.

## 21. Consent, privacy, deletion và user identity trong analytics queue

### 21.1. Thu thập tối thiểu trước khi lưu bền

Analytics data vẫn là dữ liệu người dùng nếu có thể liên kết một người/hành vi qua event IDs, user pseudonymous IDs, session và timestamps. **Không chờ đến lúc upload mới xin quyền** nếu collection đã diễn ra trên máy; tùy chính sách pháp lý/đặc tính app, cả việc ghi ra local queue cũng là xử lý dữ liệu. Hãy đặt consent/legal-basis gate **trước enqueue**, đồng thời recheck **trước upload**.

### 21.2. Một số event cần tuyệt đối tránh thu thập

Không đưa vào analytics: mật khẩu, token, OTP, note text chứa thông tin công trường/khách hàng, ảnh/âm thanh, GPS chính xác, email/số điện thoại, advertising ID khi chưa đủ cơ sở, profile health/financial data không được phép. Chỉ ghi `has_photo`, `note_size_bucket`, `permission_state` khi có nhu cầu thực và được phép; những fields nhỏ vẫn có thể suy người dùng khi ghép nhiều sự kiện.

### 21.3. Consent epoch và hồi tố

Giả sử A cho phép analytics ở `consent_epoch=3`, 10 events đang PENDING, sau đó A thu hồi ở epoch 4. Worker phải kiểm lại current consent/owner và **không gửi** các rows không còn hợp lệ; purge theo chính sách hoặc chuyển trạng thái không có dữ liệu nhạy cảm. Việc upload đã xảy ra trước revoke có thể cần backend deletion request/retention handling, không giải quyết chỉ bằng xóa local queue.

### 21.4. Logout/account switch

Khi A logout, không đổi `actor_scope` của 10 events A sang B. Các lựa chọn thiết kế:

1. Xóa events liên kết A theo privacy/security policy.
2. Giữ phân vùng A nhưng không upload khi không có auth/consent A hợp lệ.
3. Nếu event được phép anonymous, định nghĩa chính xác transformation **trước enqueue**; không tự thay identity sau khi event đã commit.

Tùy pháp lý/security, không thể tự suy “analytics events được phép gửi sau logout” cho mọi app. Device chung có người khác dùng; bảo vệ outbox storage và tránh trace cá nhân lộ qua app backup/shared files.

### 21.5. iOS App Tracking Transparency không phải generic analytics switch

Theo [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/), ATT áp dụng khi **tracking** theo định nghĩa liên kết dữ liệu app với dữ liệu bên thứ ba để quảng cáo/đo lường quảng cáo hoặc truy cập IDFA; không phải mọi first-party event analytics mặc nhiên cần cùng ATT prompt. Tuy nhiên App Privacy/Privacy Manifest và luật hiện hành có thể đặt nghĩa vụ khác, cả Android Play Data safety cũng yêu cầu khai báo đúng data flows. Không cố tránh ATT/privacy by fingerprinting. Thiết kế consent phù hợp mục đích cụ thể và jurisdiction, được privacy/legal review.

### 21.6. Right-to-delete và queue retention

Khi user yêu cầu xóa account/dữ liệu hoặc sự kiện hết retention, cần kiểm local database rows, WAL/backups, server ingestion, warehouse/exports và third-party providers theo scope và hợp đồng. “Đã xóa row local” không đồng nghĩa dữ liệu đã được xóa khỏi dashboard/vendor. Deletion tombstone/consent revocation có thể là **business privacy command** có reliability khác marketing event; không dùng analytics queue làm nguồn duy nhất cho lệnh xóa bắt buộc.

### 21.7. Minimize logging và telemetry self-monitoring

Nếu cần debug “queue backlog 200 events”, ghi count, age bucket, version và error class thay vì dump payload. Không log `Authorization` headers, user IDs, full occurred_at/location khi không cần. Diagnostic metrics về lỗi telemetry vẫn là collection; xem privacy policy trước khi gửi và chỉ giữ dữ liệu aggregate cần thiết.

## 22. SDK analytics có sẵn so với hàng đợi tự thiết kế

### 22.1. Không mặc định phải tự xây từ đầu

Firebase Analytics SDK và nhiều provider có batching/offline queue/retry built-in, nhưng **contract cụ thể thay đổi theo SDK, nền tảng và version**. Trước khi tự xây custom outbox, đọc official SDK behavior: stored event lifetime, event limits, privacy controls, delivery retries, dedup API, timestamps, session attribution, debug view và export time. Đừng tự gửi song song cùng một event cho SDK và backend nếu không có chiến lược dedup tại nơi báo cáo.

### 22.2. Khi nào custom durable outbox có giá trị?

| Nhu cầu | SDK provider thuần | First-party outbox |
|---|---|---|
 Event name/properties chuẩn | Thường có tracking APIs, có SDK guidelines. | Tự quản schema và taxonomy. |
 Offline buffering | Phụ thuộc SDK, có thể đủ dùng. | Kiểm đầy đủ row state/TTL/ACK. |
 Per-event stable ID/dedup | Không giả sẵn; phải verify SDK/provider. | Chủ động cả client và server. |
 Occurred vs received timestamp | Provider-specific. | Lưu cả hai thời điểm gốc, có clock-skew policy. |
 Multi-vendor routing | Dễ duplicate nếu gửi nhiều nơi. | Route server once với dedup/tags/privacy. |
 Consent revocation/deletion | API SDK và provider policy. | Có granular queue purge, vẫn cần downstream deletion. |
 Privacy/maintenance | Ít code nhưng vendor data/SDK risk. | Nhiều code/ops, cần audit và kiểm hệ thống. |

Nếu dùng SDK có queue nội bộ, không cố truy cập private database của SDK để “sửa event_id” mà có thể làm hỏng dữ liệu. Thay vào đó dùng **tracking plan** và API được hỗ trợ, đo hành vi bằng test provider exports.

### 22.3. GA4 Measurement Protocol là server-side bridge phù hợp hơn client direct

Theo [GA4 MP sending events](https://developers.google.com/analytics/devguides/collection/protocol/ga4/sending-events), request cho app stream cần `api_secret`, `firebase_app_id` và `app_instance_id`; **không nhúng api_secret dài hạn vào IPA/APK** vì có thể bị trích xuất. First-party backend có thể nhận event theo auth app, dedup và enforce privacy, rồi export sang vendor theo contract; không hứa vendor preserve event-time >72h.

### 22.4. Analytics event khác data warehouse row

Provider có thể sample, filter, late reject, threshold reports hoặc change schema processing; ngay cả khi nhận 2xx, số trên dashboard có thể khác first-party raw accepted. Tách `ingested_unique_count`, `exported_count`, `provider_accepted_count`, `report_visible_count` và reason codes (khi provider cung cấp). Tránh gọi “data loss” nếu khác định nghĩa event hoặc time window.

### 22.5. Hybrid migration

Khi chuyển từ SDK direct sang outbox server, có thể có giai đoạn cả hai emit cùng event. Dùng routing cutoff theo app build/feature flag/installation consent, dual-write shadow analytics **không xuất vào báo cáo chính** nếu chưa có dedup. Kiểm retention/attribution và schema; đừng cộng “old SDK events + new server events” mù.

### 22.6. Cross-platform không đồng nghĩa logic SDK giống nhau

Flutter/React Native/KMP có thể dùng event taxonomy/model chung, nhưng Android process/WorkManager khác iOS BGTaskScheduler/URLSession semantics, permissions/privacy SDK behavior khác. Shared code nên quản **event contract + dedup key + test fixtures**, các adapters quản OS scheduling/storage. Không biến cross-platform abstraction thành “background task chạy đều hai OS”.

## 23. SLO và số đo chất lượng của telemetry

### 23.1. Không chỉ nhìn tổng event_count

Một pipeline đáng tin cần theo dõi:

| Metric | Công thức/nguồn | Diễn giải |
|---|---|---|
| `queue_depth` | Số local PENDING/LEASED rows. | Hàng đợi có bị tồn không; cần privacy-safe aggregate. |
| `queue_oldest_age` | Now − min(occurred_at) của rows chưa ACK. | Late backlog; chịu clock skew. |
| `upload_lag` | Server received_at − occurred_at. | Độ trễ nhận, có âm nếu lệch clock. |
| `attempts_per_unique_event` | Tổng attempts / unique accepted IDs. | Chi phí retry, không phải conversion. |
| `duplicate_delivery_rate` | Duplicate server arrivals / total valid arrivals. | Retry/transport duplication, không phải duplicate business actions. |
| `permanent_rejection_rate` | Permanently rejected unique IDs / submitted unique IDs. | Schema/privacy mismatch. |
| `drop_by_reason` | Privacy/TTL/quota drop counts. | Loss intentional; không lưu payload nhạy cảm. |
| `ack_gap` | Local durable unique rows − confirmed accepted IDs khi scope và window phù hợp. | Cần cohort aging; không trừ các hàng chờ chưa đến hạn. |
| `late_event_share` | Unique received events with lag > threshold / unique received events. | Chất lượng event time/latency. |
| `event_count_unique` | Count distinct accepted event IDs trong scope. | Tránh count duplicate attempts. |

### 23.2. Các phép tính fixture

Giả sử một ca có **120 logical events**, server nhận **145 HTTP event deliveries**, trong đó 25 là repeats và **120 IDs duy nhất đã accepted**. Khi đó:

\[
\text{Delivery repeats}=145-120=25,
\quad\text{duplicate delivery share}=\frac{25}{145}\times100\%\approx17{,}24\%.
\]

`attempts_per_unique_event=145/120≈1.2083`. Nếu dashboard đếm 145 `note_created` thay vì 120, đó là overcount 25 events và tỷ lệ overcount so với actual unique là `25/120≈20,83%`; **17,24% và 20,83% có mẫu số khác nhau**, không đánh đồng.

### 23.3. Coverage tính được cần denominator chuẩn

Nếu QA tạo **100 domain actions đã commit**, local outbox lưu bền 98 event IDs, server accepted 95 unique IDs trong window, còn 3 đang PENDING, thì:

- Local capture ratio = `98/100 = 98%`.
- Server accepted unique ratio so domain actions = `95/100 = 95%` trong thời điểm chụp snapshot.
- Pending share among queued = `3/98≈3,06%`.
- Không gọi 5 events “permanent loss” vì 3 vẫn pending và 2 capture gap cần điều tra; phải xét time window, consent và policy.

### 23.4. SLO có scope rõ

Một SLO giả định có thể là: “≥95% consent-eligible events được server accepted trong 24 giờ **sau khi thiết bị có kết nối trở lại và app được OS cho cơ hội chạy**”. Đây không phải cam kết nền tảng. Cần số liệu phân lớp network/OS/app version, không lấy devices offline vĩnh viễn làm breach cùng loại với server 500.

### 23.5. Event correctness khác privacy violation

Thêm dữ liệu trái consent để nâng capture ratio từ 95% lên 100% **không** phải cải thiện chấp nhận được. Metric denominator phải loại events không đủ điều kiện thu thập theo privacy policy và ghi riêng legitimate drops. Kỹ thuật đảm bảo chất lượng analytics phải luôn tuân thủ user rights.

### 23.6. Báo cáo timestamp anomaly

Nếu `occurred_at` nằm **sau** `received_at` 2 giờ do device clock sai, `upload_lag` âm. Có thể flag `CLOCK_SKEW_SUSPECTED`, giữ raw occurred_at và server received_at, không ép mọi lag âm bằng 0 khiến metric ẩn lỗi. Khi báo cáo business cohort, áp policy clock-skew correction documented và giữ lineage.

## 24. Ma trận 48 ca kiểm thử: từ event source đến dashboard

**Các ca T01–T48 là kế hoạch kiểm thử, không phải kiểm thử đã chạy trên thiết bị/server thật.** Dùng dữ liệu tổng hợp trong tenant test, có quyền thu thập analytics và kết quả mong đợi độc lập. Mỗi case cần ghi build/OS, network/clock/device, event IDs, consent state, DB transaction point, server result, expected/observed và cleanup.

### 24.1. T01–T12: event IDs, thời điểm và domain semantics

| Ca | Setup/trigger | Oracle |
|---|---|---|
| **T01** | User tạo NOTE-101 thành công một lần. | Một `note_created` với **một event_id** và time của local commit. |
| **T02** | UI recomposition/SwiftUI re-render 5 lần. | Không phát thêm `note_created`. |
| **T03** | User mở camera rồi cancel. | Không phát `photo_attached`; có thể có `camera_opened` riêng nếu được phép. |
| **T04** | Hai notes thật được tạo cùng mili-giây. | **Hai event_ids** khác, không dedup theo timestamp. |
| **T05** | Retry một event 3 lần, request_id đổi. | `event_id`/occurred_at/payload giữ nguyên. |
| **T06** | User double tap nhưng domain idempotency chỉ tạo một note. | Một `note_created` nếu tracking plan theo successful creation. |
| **T07** | Subscription button tapped, StoreKit purchase pending. | Không có `subscription_activated` cho tới entitlement verified. |
| **T08** | Event xảy ra 09:00 VN, gửi 14:00:05. | `occurred_at=02:00Z`, `received_at=07:00:05Z`, lag 18.005s. |
| **T09** | Client clock đi trước server 2 giờ. | Ghi clock-skew anomaly, không âm thầm sửa raw event time. |
| **T10** | App đổi timezone sau ghi event. | Stored UTC instant không đổi; local display theo timezone policy. |
| **T11** | Epoch milliseconds bị gửi như microseconds GA4 MP. | Validator bắt sai đơn vị trước export. |
| **T12** | User thay đổi consent sau enqueue, trước upload. | Không gửi rows không còn được phép; chính sách deletion thực thi. |

### 24.2. T13–T24: queue bền, transaction và Android/iOS lifecycle

| Ca | Setup/trigger | Oracle |
|---|---|---|
| **T13** | Process death ngay **trước** local outbox commit. | Row chưa tồn tại; failure window được ghi, không tuyên bố “không bao giờ mất”. |
| **T14** | Process death ngay **sau** commit, trước scheduling. | Row PENDING còn; startup/periodic fallback có thể flush. |
| **T15** | Ghi note và event cùng DB transaction, forced rollback. | Cả note/event rollback theo atomic semantics. |
| **T16** | App background khi local queue có 20 rows. | Data đã bền; OS có thể hoãn upload mà không mất rows. |
| **T17** | Android WorkManager constraints = network connected, device offline. | Không chạy network upload; queue giữ nguyên. |
| **T18** | Android force-stop/restart/relaunch. | Không hứa upload trước khi mở lại; rows persist theo storage policy. |
| **T19** | Android two workers cùng claim 10 rows. | Lease atomic/fencing ngăn double delete; server dedup mọi attempts. |
| **T20** | Lease RUN-A hết hạn, RUN-B reclaim, late ACK A đến. | ACK A không ghi đè thế hệ lease B; không mất event. |
| **T21** | iOS Scene background trước khi flush. | Event commit trước suspend; BGTask có thể xử lý sau theo OS. |
| **T22** | iOS BGTask expiration trong lúc upload. | Cancel/record retry-safe state, complete task, không delete trước ACK. |
| **T23** | iOS background URLSession upload từ `Data` thay vì file, app exit. | Không kỳ vọng transfer tiếp tục; dùng file-backed upload theo Apple. |
| **T24** | iPhone lock + reboot, app không được phép chạy nền. | Queue bền cho tới cơ hội sau, không giả lịch nền chính xác. |

### 24.3. T25–T36: server dedup, ACK và network errors

| Ca | Setup/trigger | Oracle |
|---|---|---|
| **T25** | EV-001 gửi lần 1 server commit, response lost; retry. | Server lưu **một row**, trả duplicate ACK ở lần sau. |
| **T26** | Same event_id, same payload digest gửi đồng thời. | Atomic UNIQUE insert, một accepted và một duplicate. |
| **T27** | Same event_id nhưng payload khác occurred_at/actor. | Conflict/quarantine, không last-write-wins. |
| **T28** | Batch 4 IDs: 1 accepted, 1 duplicate, 1 retryable, 1 rejected. | ACK đúng hai; giữ một; quarantine một. |
| **T29** | HTTP 502 sau server xử lý không rõ. | Retry same ID/backoff; không tạo event_id mới. |
| **T30** | HTTP 429 kèm Retry-After. | Giảm throughput, honor retry window, không busy loop. |
| **T31** | HTTP 400 invalid schema. | Không retry vô hạn; quarantine và đếm schema errors. |
| **T32** | HTTP 401 khi user A logout và user B login. | Không gửi A bằng token B; auth/owner policy đúng. |
| **T33** | Response ACK thiếu một ID request. | Missing ID vẫn retryable/uncertain, không xóa mù toàn batch. |
| **T34** | Dedup tombstone TTL 7 ngày, offline replay sau 10 ngày. | Phát hiện nguy cơ đếm trùng; alignment replay window. |
| **T35** | Server ACK trước durable insert rồi crash. | Test phát hiện contract sai: client xóa row nhưng server mất. |
| **T36** | Export warehouse fail sau server unique insert. | Server outbox retry downstream; client ACK không cần lặp business event. |

### 24.4. T37–T48: privacy, late events, provider limits và metrics

| Ca | Setup/trigger | Oracle |
|---|---|---|
| **T37** | Consent disabled trước event occurrence. | Không enqueue event analytics bị cấm; business note vẫn hoạt động. |
| **T38** | User xóa account khi queue PENDING và server có data. | Local purge/stop + downstream deletion handling theo policy. |
| **T39** | User A logout, B login, callback A nhận về. | Không ghi data/attribution A vào B. |
| **T40** | Payload có note_text, email, exact GPS. | Schema/privacy gate reject, không log raw payload. |
| **T41** | Event 5 giờ muộn vào event-time window 09:00. | Late arrival bổ sung đúng bucket 09:00, không ép về 14:00. |
| **T42** | Event >72 giờ được gửi qua GA4 MP ở RELAXED. | Xác minh provider timestamp bị clamp theo docs, không báo giữ original time. |
| **T43** | Event >72 giờ qua GA4 MP ENFORCE_RECOMMENDATIONS. | Provider reject; có fallback/retention policy rõ. |
| **T44** | 145 deliveries/120 accepted unique IDs. | 25 repeats; duplicate delivery share ≈17,24%. |
| **T45** | 100 domain commits, 98 local rows, 95 accepted, 3 pending. | Capture 98%, accepted 95%, pending 3/98≈3,06%; gap cần điều tra. |
| **T46** | Queue đã đầy, low-priority event bị drop theo quota. | Policy drop metric aggregate, không bỏ silent event trọng yếu. |
| **T47** | SDK direct + first-party bridge đều gửi same event vào một dashboard. | Cần routing/dedup; không cộng số mù. |
| **T48** | Unit fake PASS nhưng chưa thử device/iOS/Android/server/provider. | **NOT TESTED** end-to-end; không công bố reliability SLO đạt. |

### 24.5. Cách ghi evidence

~~~text
Case: T25
Logical event: EV-001
Domain source: note_created after NOTE-101 commit
Occurred at: 2026-04-20T02:00:00Z
Network attempt 1: server accepted; response intentionally dropped
Network attempt 2: same ID and canonical payload
Expected unique server rows: 1
Observed unique server rows: <fill only after actual test>
Verdict: NOT TESTED until execution
No user payload/secret recorded in logs
~~~

**Không** ghi PASS vì lý thuyết nói “unique constraint sẽ đúng”. Phải có DB/network fault injection và observed state. Test trên production user data cần các quyền và mức an toàn riêng; dùng sandbox/synthetic dataset trước.

## 25. Bài thực hành C1–C20: event bền, retry đúng và timestamp chính xác

### 25.1. Luật chung cho bài tập

Người học thiết kế analytics cho ứng dụng giả **APP-101 / REL-42**, Android+iOS, có `note_created`, `photo_attached` và `subscription_activated`. Client có local durable outbox với `event_id` bất biến; server có atomic unique insert và per-event ACK; dữ liệu chỉ là synthetic và consent đã cho phép **trừ khi case quy định ngược lại**. Ngày/giờ theo **Asia/Ho_Chi_Minh (UTC+7)** trừ khi nói UTC khác. Khi bài toán cho clock hợp lệ, coi UTC của client và server được đồng bộ; khi case nói clock lệch, **không** dùng giả định đồng bộ. Những điều kiện trên là để tính toán, không khẳng định hệ thống thực đã được test.

**Mỗi ca C1–C20 độc lập**: reset local queue, server table, consent, network, account, thời gian và kết quả trước ca tiếp theo. Không cộng sự kiện C2 vào C3, không mang trạng thái expired/retry từ C9 sang C10. Đề và lời giải ở mục sau tách riêng.

### 25.2. Bảng đề độc lập

| Ca | Dữ kiện đầy đủ của riêng ca | Yêu cầu |
|---|---|---|
| **C1 — Thời điểm gốc** | EV-001 tạo 20/04/2026 09:00:00 VN, server nhận 20/04/2026 14:00:05 VN, đồng hồ đúng. | Viết UTC `occurred_at`/`received_at`, lag giây và bucket giờ tạo. |
| **C2 — Timeout mất ACK** | Một `note_created` có event_id E-A, 3 HTTP attempts vì hai lần timeout; server commit lần đầu và dedup đúng. | Có bao nhiêu event logic và server unique rows; event_id có đổi không? |
| **C3 — Duplicate deliveries** | Server quan sát 180 event deliveries, có 150 event IDs duy nhất accepted và 30 duplicate deliveries. | Tính duplicate delivery share và attempts/unique. |
| **C4 — Capture vs accepted** | 200 domain actions đã commit; outbox ghi 196 events; server accepted 188 unique IDs; còn 8 PENDING trong outbox, không có drop khác. | Capture ratio, accepted ratio theo domain, pending share theo enqueued, lost/unexplained local events. |
| **C5 — Clock skew** | Client timestamp `occurred_at=11:00Z` nhưng hành động thực/server receive là 09:00Z; client đi trước +2h. | Raw lag nếu trừ, nên ghi anomaly thế nào? |
| **C6 — Dung lượng queue** | Queue có đúng 500 rows, mỗi serialized row+index overhead được giả định là 100 bytes cho bài toán, không có compression. | Tối thiểu bao nhiêu bytes theo giả định; tại sao không suy dung lượng SQLite thực? |
| **C7 — Batch số lượng** | 47 PENDING events, batch size tối đa 20, không retry, mọi batch accepted. | Cần ít nhất mấy batch và số events trong mỗi batch? |
| **C8 — Backoff không jitter** | Base 10 giây, exponential `delay_n=10×2^n`, cap 30 phút, n=0..3, bỏ jitter theo đề. | Tính 4 delays và tổng thời gian chờ giữa attempts tương ứng. |
| **C9 — GA4 MP late event** | Event cách lúc gửi 96 giờ; timestamp_micros gốc; lần A dùng RELAXED, lần B ENFORCE_RECOMMENDATIONS, mỗi lần reset. | Provider xử lý ra sao theo doc; time gốc có còn chuẩn trong GA4 không? |
| **C10 — Consent revoke** | A có 10 event rows ở consent epoch 3, chưa gửi; sau đó A revoke, epoch 4. | Có tiếp tục upload 10 rows không? Có cần xử lý bản đã gửi từ trước nếu có? |
| **C11 — Account switch** | A tạo E-A offline, logout; B login và có token B, internet online. | Có được gửi E-A bằng token B/gán actor B không? Thiết kế queue thế nào? |
| **C12 — Two taps, one commit** | User double taps Create, domain idempotency đảm bảo đúng một NOTE-101 được commit; tracking plan là `note_created`. | Đúng số event theo domain commit; khác `button_tapped` ra sao? |
| **C13 — Partial ACK** | Batch 4 IDs: E1 accepted, E2 duplicate cùng payload, E3 retryable, E4 rejected malformed. | Bao nhiêu local rows ACKED, bao nhiêu retry, bao nhiêu quarantine? |
| **C14 — Lease** | Worker A claim E1 với lease 60 giây lúc t=0; bị kill lúc t=10; B chạy lúc t=70; server chưa nhận E1. | B có thể reclaim không và có cần tạo event ID mới không? |
| **C15 — Unit epoch** | `occurred_at=2026-04-20T02:00:00Z`, epoch seconds = 1.776.650.400. | Tính milliseconds/microseconds và chọn GA4 field. |
| **C16 — Timezone đổi** | Event lưu `2026-04-20T02:00:00Z` trên máy VN, sau đó user đổi timezone sang UTC+0 trước khi gửi; không lệch clock. | Có sửa UTC occurrence không? Local giờ trước/sau là mấy giờ? |
| **C17 — Kill point** | Case A app kill trước SQLite commit; case B app kill sau commit trước schedule. Mỗi nhánh reset. | Hệ quả rows còn tồn tại, cách giảm data gap? |
| **C18 — iOS transfer** | App dùng background URLSession để upload HTTP request từ in-memory `Data`, process thoát ngay sau schedule. | Có được hứa transfer tiếp tục không? Cách tạo file-backed upload? |
| **C19 — Dedup retention** | Client giữ offline queue tới 14 ngày, server xóa dedup tombstones sau 7 ngày. E1 từng accepted rồi client retry ngày 10 vì ACK mất. | Nguy cơ gì, chiến lược replay window phù hợp? |
| **C20 — Dual pathways** | SDK direct ghi 100 unique events vào báo cáo; first-party bridge gửi lại 15 events trong số đó, IDs/route không được dedup chung. | Báo cáo naive có bao nhiêu rows, bị dư bao nhiêu và tỷ lệ dư trên 100 events? |

### 25.3. Bài nộp yêu cầu

1. Vẽ chuỗi **domain action → durable outbox → OS scheduler → HTTP attempts → server unique insert → ACK → report** cho ít nhất C2, C14, C19.
2. Với C1/C5/C15/C16, ghi rõ UTC instants, offsets, đơn vị `seconds/milliseconds/microseconds`, ranh giới clock skew và event-time vs received-time.
3. Với C3/C4/C6/C7/C8/C20, trình bày công thức, mẫu số, đơn vị, rounding và **không cộng dữ kiện giữa các ca**.
4. Lập bảng trạng thái queue `PENDING/LEASED/ACKED/REJECTED` cho C13/C14, chỉ rõ conditions khiến lease có thể reclaim.
5. Với C9/C10/C11/C18/C19, giải thích giới hạn provider, privacy và OS; không đưa ra lời hứa không có trong docs.
6. Mô tả ít nhất 12 ca T01–T48 sẽ chạy trên Android, iOS và backend; phân biệt fake unit test với real-device/network fault injection.
7. Đề xuất tracking plan (event name, trigger, owner, timestamp source, schema version, allowed properties, consent policy, dedup scope) cho `note_created` và `subscription_activated`.
8. Ra quyết định **GO/NO-GO** cho dashboard dựa evidence: khi có duplicate counting, cross-account attribution hoặc privacy violation thì không GO dù network requests đều 2xx.

### 25.4. Rubric minh họa

| Năng lực | Trọng số |
|---|---:|
| Event semantics và timestamp correctness | 25% |
| Durable queue, lease, retry và server dedup | 30% |
| Android/iOS background behavior và testing | 20% |
| Privacy/consent/identity boundaries | 15% |
| Phép tính/observability và giải thích giới hạn | 10% |

**Điều kiện loại:** sử dụng user A event với token user B; thay event_id mỗi lần retry; xóa event trước ACK; gắn thời điểm reconnect làm occurred_at mà không ghi transformation; tiếp tục tracking sau revoke consent; hoặc ghi production PII/API secrets trong payload analytics.

## 26. Đáp án C1–C20: một logical event, nhiều lần gửi, timestamp bất biến

### 26.1. Bảng đáp án nhanh

| Ca | Đáp án trọng tâm | Vì sao |
|---|---|---|
| **C1** | 02:00:00Z → 07:00:05Z, lag **18.005 giây**, bucket 09:00 VN. | Giữ event time. |
| **C2** | 1 logical event, 3 attempts, **1 server row**. | Retry E-A, không đổi ID. |
| **C3** | 30/180≈**16,67%** duplicate delivery, 180/150=**1,2 attempts/unique**. | Mẫu số deliveries. |
| **C4** | Capture **98%**, accepted **94%**, pending 8/196≈**4,08%**, gap local **4**. | Tách captured/accepted/pending. |
| **C5** | Lag raw **−2 giờ**; flag CLOCK_SKEW. | Không ép thời gian giả thành sự thật. |
| **C6** | 500×100=**50.000 bytes**, theo giả định. | SQLite thực có page/index/WAL overhead khác. |
| **C7** | **3 batches**: 20 + 20 + 7. | Ceiling 47/20. |
| **C8** | 10, 20, 40, 80 giây; tổng **150 giây**. | Không jitter theo ca. |
| **C9** | RELAXED clamp tới 72h; ENFORCE reject. | GA4 không giữ 96h time gốc như mong muốn. |
| **C10** | Không upload 10 rows sau revoke; xử lý downstream nếu có. | Consent epoch/rights. |
| **C11** | Không gửi E-A bằng B. | Owner/tenant snapshot và privacy. |
| **C12** | **1** `note_created`; `button_tapped` có thể là **2** theo plan khác. | Domain commit khác UI tap. |
| **C13** | **2 ACKED**, **1 retry**, **1 REJECTED/quarantine**. | Partial ACK. |
| **C14** | B có thể reclaim theo lease expiry; **same E1 ID**. | Phục hồi sau crash. |
| **C15** | 1.776.650.400.000 ms; **1.776.650.400.000.000 μs**. | GA4 `timestamp_micros`. |
| **C16** | UTC occurrence bất biến; **09:00 VN**, **02:00 UTC+0**. | Timezone đổi chỉ cách hiển thị. |
| **C17** | Trước commit: có thể mất row; sau commit: row PENDING còn. | Transaction boundary. |
| **C18** | Không bảo đảm data-backed background transfer sau exit; dùng **fromFile**. | iOS URLSession rule. |
| **C19** | Replay ngày 10 có thể bị đếm lại do tombstone hết ở ngày 7. | Align dedup retention/replay window. |
| **C20** | **115 rows** naive, dư **15**, bằng **15%** của 100 logical events. | Dual pipeline không dedup. |

### 26.2. C1 — Thời điểm gốc không đổi qua năm giờ mất mạng

UTC+7 nên:

\[
09{:}00{:}00_{\text{VN}} - 7\ \mathrm{giờ}
=02{:}00{:}00Z.
\]

\[
14{:}00{:}05_{\text{VN}}-7\ \mathrm{giờ}
=07{:}00{:}05Z.
\]

\[
07{:}00{:}05-02{:}00{:}00
=\boxed{5\ \mathrm{giờ}\ 5\ \mathrm{giây}}
=\boxed{18\,005\ \mathrm{giây}}.
\]

Bucket **event time** = 09:00–09:59 tại VN, **ingestion time** = 14:00–14:59. Không thay `occurred_at` vì 14:00:05 chỉ là lúc server nhận.

### 26.3. C2 — Retry không tạo business event mới

E-A được tạo một lần lúc user hoàn tất note; attempt 1 tới server, commit thành công nhưng response mất. Attempts 2/3 cùng `event_id=E-A` và payload bất biến; server unique key trả duplicate cho retries. Có **1 logical event**, **3 transport attempts**, **1 accepted unique row**. Nếu dashboard đếm 3 thì server/warehouse dedup hoặc definition sai.

### 26.4. C3 — Hai mẫu số khác nhau

\[
\text{Duplicate share}=\frac{30}{180}\times100\%
=\boxed{16{,}666\ldots\%\approx16{,}67\%}.
\]

\[
\text{Attempts per unique}=\frac{180}{150}=\boxed{1{,}2}.
\]

Không dùng 30/150 = 20% rồi gọi là *share of deliveries*; 30/150 là số delivery dư tương đối so với số events duy nhất, metric khác có thể hữu ích nhưng phải đặt tên/mẫu số chính xác.

### 26.5. C4 — Capture, accepted và pending không đồng nhất

\[
\text{Capture}=\frac{196}{200}\times100\%=\boxed{98\%}.
\]

\[
\text{Accepted}=\frac{188}{200}\times100\%=\boxed{94\%}.
\]

\[
\text{Pending among queued}=\frac{8}{196}\times100\%
\approx\boxed{4{,}08\%}.
\]

`200−196=4` là **capture gap cần điều tra**; `196−188=8` chính là PENDING theo giả định. Không gọi cả 12 là permanent loss: tám vẫn đang chờ có thể được gửi sau. Nếu có legitimate consent drops thì denominator cần điều chỉnh, nhưng ca này nói đã đủ điều kiện.

### 26.6. C5 — Độ trễ âm vì đồng hồ nhanh

`received_at=09:00Z`, `occurred_at=11:00Z`:

\[
lag_{\mathrm{raw}}=09{:}00-11{:}00=\boxed{-2\ \mathrm{giờ}}.
\]

Gắn `CLOCK_SKEW_SUSPECTED`, lưu raw/client event time và trusted server receive time. Nếu có phép hiệu chỉnh, lưu offset + uncertainty/lineage, không âm thầm đổi event time gốc thành 09:00 để “trông hợp lý”.

### 26.7. C6 — Quota storage là bài toán byte, không chỉ row

\[
500\ \mathrm{rows}\times100\ \mathrm{bytes/row}
=\boxed{50\,000\ \mathrm{bytes}}.
\]

Trong SQLite thực, page size, indexes, WAL, encryption, JSON overhead, indexes/metadata làm on-disk file lớn hơn/khác phép nhân này. Ca chỉ yêu cầu **serialized assumption**, không coi 50KB là số đo production. Dùng disk usage test và queue cap/retention.

### 26.8. C7 — Batch count và kích cỡ

\[
\lceil 47/20 \rceil=\boxed{3\ \mathrm{batches}}.
\]

Vì đề giả không retry, có thể gửi 20, 20, 7. Tổng 47 sự kiện; nếu 4xx per-item, phải có partial handling nhưng ca này nói mọi batches accepted.

### 26.9. C8 — Exponential backoff không jitter

Với `delay_n=10×2^n seconds`, n=0,1,2,3: **10, 20, 40, 80 giây**; cap 30 phút chưa tác động.

\[
10+20+40+80=\boxed{150\ \mathrm{giây}}
=\boxed{2\ \mathrm{phút}\ 30\ \mathrm{giây}}.
\]

Đây là tổng bốn **khoảng chờ được đề cho**, không phải WorkManager guaranteed execution timeline; network/OS có thể hoãn thêm. Production nên dùng jitter và retry-after policy.

### 26.10. C9 — 96 giờ cũ vượt 72 giờ của GA4 MP

Một event occurred 96 giờ trước lúc upload là **quá** backdating limit 72 giờ **24 giờ**. Với `RELAXED` mặc định, docs GA4 MP mô tả timestamp bị dời đến **72 giờ trước collection**, không giữ 96h origin. Với `ENFORCE_RECOMMENDATIONS`, event bị từ chối. Nếu first-party warehouse cần event_time gốc, lưu theo policy của mình, không tuyên bố GA4 đã giữ 96h khi không có evidence.

### 26.11. C10 — Consent revoke là gate, không phải retry error

Sau khi epoch chuyển từ 3 sang 4 và user thu hồi analytics, cả 10 pending rows thuộc epoch cũ **không được upload** theo giả định consent policy. Xóa/stop queue và xử lý downstream data đã gửi trước đó nếu policy yêu cầu; việc xử lý delete không nhất thiết là gửi “analytics delete event” qua chính kênh không còn consent. Hãy dùng data deletion/privacy workflow phù hợp.

### 26.12. C11 — Session B không thể nhận sở hữu A

Không upload E-A với token B, cũng không đổi event actor thành B. Outbox lưu snapshot actor/tenant/consent, partition owner, chỉ gửi khi auth A còn hợp lệ và policy cho phép; nếu không, giữ/chờ hoặc xóa theo privacy retention. Account switch không tự biến một event cũ thành hành động mới.

### 26.13. C12 — Business completion khác tap count

Hai taps có thể tạo hai `button_tapped` nếu tracking plan cố đo taps, nhưng domain idempotency tạo đúng **một NOTE-101**, nên `note_created` phải là **một**. Phát ở domain transaction commit hoặc idempotent completion, không ở UI redraw/tap side effect trùng.

### 26.14. C13 — Partial ACK phải đối chiếu từng ID

E1 accepted và E2 duplicate same payload ⇒ local `ACKED` **2 rows**. E3 retryable ⇒ giữ `PENDING` sau lease release/backoff **1 row**. E4 malformed ⇒ `REJECTED`/quarantine **1 row**, không retry vô hạn. Không xóa cả bốn do batch HTTP 200.

### 26.15. C14 — Lease timeouts và fencing

Lease bắt đầu t=0, hết hạn t=60 giây. A kill t=10, B thức t=70 > t=60 nên có thể reclaim E1, tăng `lease_generation`, gửi **chính E1** cùng payload/time. Nếu A từ nơi khác nhận late ACK, conditional update theo owner/generation sẽ không phá B. Event ID không được regenerate.

### 26.16. C15 — Từ epoch seconds sang microseconds

Đề `1.776.650.400 seconds` cho 02:00Z:

\[
1\,776\,650\,400\times 1000
=\boxed{1\,776\,650\,400\,000\ \mathrm{ms}}.
\]

\[
1\,776\,650\,400\times1\,000\,000
=\boxed{1\,776\,650\,400\,000\,000\ \mu s}.
\]

GA4 Measurement Protocol sử dụng `timestamp_micros` (microseconds), còn local outbox mẫu có `occurred_at_ms`. Nếu dùng wrong unit, event sẽ bị xử lý như thời điểm vô lý.

### 26.17. C16 — Di chuyển múi giờ không đổi instant

Stored UTC vẫn là `2026-04-20T02:00:00Z`. Khi thiết bị ở VN UTC+7, hiển thị **09:00**; khi user đổi sang UTC+0, hiển thị **02:00**, cùng ngày. Không cập nhật raw `occurred_at` khi upload, vì user chỉ đổi timezone hiển thị chứ không du hành thời gian.

### 26.18. C17 — Process death trước/sau commit

- Nhánh A: kill **trước** commit, event row chưa bền và có thể không tồn tại; nếu note cũng rollback trong cùng transaction thì tracking plan “committed note” không phát event. Nếu note commit riêng trước, có thể mất analytics do gap cần redesign.
- Nhánh B: kill **sau** commit nhưng trước schedule, outbox row `PENDING` còn trên disk; app foreground/startup/periodic rescheduler phát hiện và flush khi OS/network cho phép.

Không giả việc schedule một WorkManager/BGTask request bù được mất event chưa được ghi bền.

### 26.19. C18 — Background URLSession yêu cầu file-backed upload

Không hứa `uploadTask(with:from: Data)` trong background session sẽ tiếp tục sau app exit. Tạo durable batch file phù hợp, dùng `uploadTask(with:fromFile:)` và background session có delegate, task mapping, relaunch handling; sau server ACK mới cập nhật local outbox. Đừng sử dụng shared Google Analytics API secret trong file/app.

### 26.20. C19 — Dedup state phải tồn tại đủ dài

Replay E1 vào **ngày 10**, nhưng server dedup ID đã bị xóa vào **ngày 7**, làm server có thể chấp nhận E1 lần hai → double count. Chọn retention idempotency/tombstone **ít nhất bằng replay window 14 ngày**, cộng margin nếu policy chấp nhận; hoặc **không** chấp nhận replay sau server dedup expiry, trả loại lỗi rõ và thực thi late drop. Privacy deletion và storage limits phải được thiết kế đồng bộ, không giữ user data vô thời hạn để dedup.

### 26.21. C20 — Dual write không dedup

100 logical events từ SDK direct + 15 events lặp từ first-party bridge:

\[
100+15=\boxed{115\ \text{dashboard rows naive}}.
\]

\[
\text{Overcount}=115-100=\boxed{15\ \text{events}}
\quad;\quad\frac{15}{100}\times100\%=\boxed{15\%}.
\]

Cần route một đường làm nguồn hoặc dedup ở cùng scope/destination; không chỉ đổi `event_name` một chút rồi cộng cả hai báo cáo.

## 27. Test harness cho các bất biến: clock, ID, store, ACK và fault injection

### 27.1. Những thứ test thuần có thể chứng minh

Unit test có thể kiểm cùng event ID qua retries, tính thời gian, byte/units, exponential backoff, state transition, lọc ACK và consent rules. Database integration test có thể kiểm transaction commit/rollback, unique constraint, lease reclaim. Network/device integration test mới chứng minh process death/OS scheduling/response lost thật. **Không** dùng fake database để kết luận “sau điện thoại reboot SQLite vẫn bảo đảm” khi chưa chạy trên thiết bị.

### 27.2. Kotlin: model transport độc lập với Android framework

~~~kotlin
import java.time.Instant
import java.util.UUID

data class LogicalEvent(
    val id: UUID,
    val name: String,
    val occurredAt: Instant,
    val payloadHash: String
)

data class Attempt(
    val requestId: UUID,
    val event: LogicalEvent,
    val sentAt: Instant
)

fun makeAttempt(event: LogicalEvent, clock: () -> Instant): Attempt =
    Attempt(
        requestId = UUID.randomUUID(),
        event = event, // Reuse stable logical event object.
        sentAt = clock()
    )
~~~

Đây là code minh họa; `UUID.randomUUID()` dùng cho request ID, còn event ID **được tạo khi business action phát sinh**. Payload hash trong mã chưa phải canonical hash implementation. Unit test cho instance có thể kiểm event ID/time vẫn giữ.

### 27.3. Kotlin/JUnit: ba lần gửi, cùng một event

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test
import java.time.Instant
import java.util.UUID

class EventRetryIdentityTest {
    @Test fun sameLogicalEventRetriedThreeTimes() {
        val event = LogicalEvent(
            UUID.fromString("00000000-0000-4000-8000-000000000001"),
            "note_created",
            Instant.parse("2026-04-20T02:00:00Z"),
            "HASH-TEST"
        )
        val attempts = (1..3).map {
            makeAttempt(event) { Instant.parse("2026-04-20T07:00:05Z") }
        }
        assertEquals(1, attempts.map { it.event.id }.distinct().size)
        assertEquals(1, attempts.map { it.event.occurredAt }.distinct().size)
        assertEquals(3, attempts.map { it.requestId }.distinct().size)
        assertNotEquals(event.id, attempts.first().requestId)
    }
}
~~~

Xác suất UUID request ID collision cực nhỏ nhưng test dùng random IDs làm assertion **về tính duy nhất tuyệt đối** không nên là chuẩn deterministic unit test; production tests nên inject ID factory có ba request IDs cố định. Mã trên là demonstration, không phải test suite đã chạy.

### 27.4. Kotlin: policy backoff có clamp sau jitter

~~~kotlin
import kotlin.math.min
import kotlin.math.roundToLong

fun retryDelayMillis(
    retryIndex: Int,
    jitterFactor: Double
): Long {
    require(retryIndex >= 0)
    require(jitterFactor in 0.5..1.5)
    val cappedExponent = min(retryIndex, 20)
    val baseMs = min(10_000L * (1L shl cappedExponent), 1_800_000L)
    return min((baseMs * jitterFactor).roundToLong(), 1_800_000L)
}
~~~

Khác với công thức minh họa mục 20, hàm này **clamp sau jitter**, nên max đúng 1.800.000 ms (=30 phút). Nó chưa xét `Retry-After`, deadline/quota, clock/time injection hoặc server 429; không dùng là implementation production hoàn chỉnh. Với n=0 và jitter 1.0, delay 10.000 ms.

### 27.5. Swift: kiểm event lag bằng dates và clock skew

~~~swift
import Foundation

enum EventClockAssessment {
    case normal(lagSeconds: TimeInterval)
    case possibleClockSkew(rawLagSeconds: TimeInterval)
}

func assessLag(occurredAt: Date, receivedAt: Date)
    -> EventClockAssessment {
    let lag = receivedAt.timeIntervalSince(occurredAt)
    return lag < 0 ? .possibleClockSkew(rawLagSeconds: lag)
                   : .normal(lagSeconds: lag)
}

let occurred = ISO8601DateFormatter()
    .date(from: "2026-04-20T02:00:00Z")!
let received = ISO8601DateFormatter()
    .date(from: "2026-04-20T07:00:05Z")!
let result = assessLag(occurredAt: occurred, receivedAt: received)
// Expected .normal(lagSeconds: 18005)
~~~

Force unwrap trong fixture chỉ vì chuỗi literal chắc chắn parse được; production nên dùng `guard let`/error handling, không crash do malformed timestamps. Nếu receivedAt đến từ server, nó có clock authority khác client; lag âm không nhất thiết do client sửa giờ — có thể do clock sync/server bug. Ghi uncertainty.

### 27.6. SQLite integration test: atomic note + event

~~~text
Test A: BEGIN -> insert note -> insert event -> ROLLBACK
Expected: 0 note, 0 event.

Test B: BEGIN -> insert note -> insert event -> COMMIT -> kill process
Expected on fresh process: 1 note, 1 PENDING event.

Test C: BEGIN -> insert note succeeds -> event insert fails duplicate ID
Expected: transaction rollback, or an explicitly designed safe business fallback.
Never claim both "same DB atomic" and "note always succeeds regardless event failure"
without specifying the fallback boundary.
~~~

### 27.7. Server dedup race harness

~~~text
Given 1 event E1 with canonical payload P
Start 20 concurrent POST requests with E1/P
Wait until every request has responded or timed out
Query unique event table by authenticated producer scope + E1

Expected:
  exactly one stored logical event row
  no overwritten payload
  accepted/duplicate ACK semantics consistent
  downstream report counts one event after processing

Repeat with E1/P' (different payload digest):
  conflict or rejected, never silent overwrite.
~~~

Concurrency harness cần test real DB unique constraint và server ingestion path. Dùng synthetic credentials/tenant riêng, rate limit test được phê duyệt, không flood production.

### 27.8. Network fault injection đúng vị trí

Chỉ làm `drop response after server commit` (server accepted → proxy drops response) mới test được vấn đề “timeout không rõ kết quả” đầy đủ. Nếu chỉ tắt mạng **trước** POST, client biết chưa gửi, không chứng minh server dedup khi ACK mất. Thêm fault points: before outbox commit, after local commit, after lease claim, before HTTP, after server DB commit, before client ACK, after consent revoke, process kill and reboot.

### 27.9. Thử time travel và timezone thay đổi

Inject fake `Clock`/Swift Date source; test event time saved 02:00Z rồi thiết bị đổi timezone và retry lúc 07:00Z. Kiểm stored timestamp unchanged. Với DST, dùng timezone có DST thực trong test riêng, không biến giờ địa phương thiếu offset thành UTC. Đối với monotonic duration sau reboot, test boot anchor invalidation.

### 27.10. Không dùng private OS debugging APIs trong build phát hành

Test Android WorkManager bằng official testing tools/môi trường WorkManager test driver, và iOS BGTaskScheduler bằng documented development/debug approaches; các private debugger simulation APIs của Apple **không được nằm trong App Store binary**. Mock scheduler PASS chỉ kiểm branch, không đủ chứng minh background scheduling production.

## 28. Kế hoạch triển khai, migration và giám sát theo từng giai đoạn

### 28.1. Tracking plan trước code

Mỗi event phải có:

| Trường tracking plan | Ví dụ |
|---|---|
| Event name | `note_created` |
| Owner | Product analytics + mobile + privacy |
| Trigger | Local note transaction committed |
| Source platform | Android/iOS, schema parity |
| Time authority | Client occurred_at at commit |
| Event ID | One UUID per logical committed event |
| Allowed props | `has_photo` boolean, `entry_mode` enum |
| Forbidden props | Note title/text, customer IDs, exact location |
| Consent/legal basis | Explicitly reviewed for purpose/region |
| Server unique scope | Authenticated producer + event ID |
| Retry/retention | Lease/backoff and max 14d hypothetical |
| Provider export | Separate GA4 72h policy or first-party warehouse |
| QA proof | Tests T01, T05, T14, T25, T37, T41 |

### 28.2. Phased rollout

1. **Phase A — Shadow instrumentation:** tạo event model/transactions trong test app, không gửi production user data; unit và local DB QA.
2. **Phase B — Internal dogfood:** outbox trên Android/iOS với test tenant, network fault injection, telemetry of queue lag, consent tests.
3. **Phase C — Server ingestion dry run:** unique insert, ACK contract, downstream outbox, authenticated scope; synthetic events only.
4. **Phase D — Small canary:** opt-in/cohort được phép, đo duplicate delivery/queue depth/provider mismatches theo release/build.
5. **Phase E — Broader rollout:** khi failure/PII gates đạt, rollout kiểm soát, duy trì rollback flag/drop/routing plan.
6. **Phase F — Decommission old pathway:** tắt direct SDK duplicated event route hoặc áp dedup thống nhất; xác nhận dashboard/cohorts không double count.

### 28.3. Rollback không xóa bừa event đang chờ

Nếu v2 schema sai, có thể dừng upload v2, giữ queue trong retention cho hotfix/migration, hoặc drop theo consent/TTL khi không thể gửi. Đừng tự gửi v2 như v1 bằng cách xóa required fields mà không tracking transformation; server schema version phải rõ. Rollback app binary có thể không rollback được SQLite migration, nên thiết kế backward compatibility và idempotent upgrade.

### 28.4. Release canary success criteria

~~~text
Source events committed to domain: 10,000 consent-eligible test actions
Local durable capture: target >= 99% within defined fault-free paths
Server accepted unique: target >= 98% within agreed connected-window
Duplicate counting: target 0 for same stable event_id and scope
Cross-tenant attribution: zero tolerance
PII/secret in analytics: zero tolerance
Consent revoked event uploaded afterward: zero tolerance
Backlog/lag/retention: measured and within documented envelope

These are fictional canary targets, not measured outcomes or OS guarantees.
~~~

Các target số % là ví dụ nội bộ; cần phân nhóm QA vs production-like/network offline, tránh đòi 100% delivery khi người dùng không có network suốt đời. **Không** làm căng metric bằng cách theo dõi người không consent.

### 28.5. Observability tiers

- **Client:** aggregate queue depth, oldest age bucket, retry class, consent drops, no raw payload.
- **Ingestion:** incoming attempts vs accepted unique, duplicates/conflicts, 429/5xx and latency.
- **Downstream:** export queue lag, warehouse unique rows, late-arrival corrections, provider rejected count.
- **Business:** unique note_created per event time, properly scoped funnel, retention and attribution consistent with provider windows.

### 28.6. Chẩn đoán khi dashboard số tăng đột biến

Khi count doubled, kiểm **event_id unique** và tracking source, không tăng server capacity ngay. Một bug UI lifecycle có thể bắn 2 `onboarding_completed` cho mỗi user, hoặc dual-write SDK+server. Khi count sụt, kiểm consent policy changes, queue drops, WorkManager/BGTask delays, provider 72h backdating/caps, schema rejects và report filters.

### 28.7. Chuyển nhà cung cấp analytics

Giữ canonical first-party event schema nếu có cơ sở và retention, map sang provider event format bằng adapter. Khi vendor chuyển từ timestamp milliseconds sang microseconds hoặc đổi session attribution, cần contract tests. Đừng xoá toàn bộ outbox ngay khi đổi vendor mà chưa xử lý user rights/accepted states/rollback.

### 28.8. Quyết định GO/NO-GO

**GO có điều kiện** khi mọi privacy/security critical pass, event ID stable/unique server, cross-account authorization đúng, event-time preserved, queue survives supported process death, SDK/provider contract biết giới hạn và runbook có owner. **NO-GO** khi event bị đếm trùng, data A gắn B, PII leak, consent revoke vẫn upload, hay server ACK trước durable commit. Mục tiêu tăng trưởng không cao hơn bảo vệ user.

## 29. Anti-pattern: sự kiện “đến được server” nhưng dashboard vẫn sai

| Sai lầm phổ biến | Tác hại | Cách sửa |
|---|---|---|
| Sinh `UUID()` mới mỗi retry. | Một logical event thành nhiều IDs/rows. | Sinh một event_id lúc occurrence, giữ qua retry. |
| Dùng `request_id` làm `event_id`. | Mỗi lần POST là một sự kiện mới. | Phân biệt transport attempt và business event. |
| Dedup bằng `event_name + timestamp`. | Hai hành động đúng cùng mili-giây bị gộp. | Stable unique ID và scope. |
| Chỉ dedup bằng Set trong RAM. | Process death/reinstall mất cache. | Unique constraint phía server. |
| Có unique index phía client nên bỏ server dedup. | Network retry vẫn gửi nhiều lần. | Server atomic insert/upsert. |
| Server làm SELECT rồi INSERT không transaction. | Concurrent requests tạo duplicate. | Atomic unique constraint. |
| Dedup tombstone chỉ giữ 3 ngày, queue replay 14 ngày. | Event cũ có thể bị nhận lại sau TTL. | Đồng bộ retention/replay window. |
| Same event_id khác payload nhưng last-write-wins. | Rewrite lịch sử, sai owner/time/consent. | Quarantine conflict, canonical digest check. |
| Generate `occurred_at` lúc gửi. | Mất timestamp sự kiện offline. | Capture tại domain occurrence và persist. |
| Dùng `received_at` thay mọi timestamp business. | Funnel/cohort bị dồn vào giờ reconnect. | Event time cho business, received time cho ops. |
| Đưa timestamps thiếu timezone vào JSON. | Parser hiểu ngày/giờ khác nhau. | UTC ISO-8601/epoch unit rõ. |
| Gửi epoch milliseconds vào `timestamp_micros`. | Timestamp lệch cả thập kỷ. | Contract test units. |
| Coi clock client luôn đúng. | Skew, chỉnh giờ, DST làm lag âm. | Save raw và anomaly policy/server time. |
| Lấy monotonic clock qua reboot như UTC. | Duration sai. | Monotonic cho interval same boot, UTC anchor. |
| Dời mọi event >72h thành giờ hiện tại mà không ghi transformation. | Sai lịch sử người dùng. | Provider-aware late handling, first-party event time. |
| Gọi GA4 72h “cửa sổ lưu trữ SDK” áp dụng mọi API. | Nhầm provider/SDK/MP semantics. | Đọc contract đúng từng SDK/version. |
| Dùng `api_secret` GA4 MP trực tiếp trong APK/IPA. | Secret bị trích xuất khỏi app. | Backend proxy/store secrets server-side. |
| Cập nhật event payload sau mỗi retry (actor B/current time). | ID giống nhưng nội dung/attribution đổi. | Canonical immutable payload; recheck consent riêng. |
| Chuyển user A→B rồi upload A bằng token B. | Data/identity cross-account leak. | Owner partition, hold/drop theo policy. |
| Event log chứa note title/email/exact GPS. | Lộ dữ liệu không cần cho tăng trưởng. | Whitelisted minimal properties. |
| Collect trước consent, chỉ kiểm consent khi upload. | Local collection trái mục đích/rights. | Consent gate trước enqueue và trước send. |
| Tiếp tục retry sau consent revoke. | Vòng tránh quyền thu hồi. | Cancel/purge pending, downstream deletion path. |
| Xóa local row rồi gọi HTTP. | Mất event nếu app kill trước request. | Claim/lease; chỉ prune sau ACK. |
| Mark ACKED khi socket write hoàn tất. | Server chưa chắc commit. | ACK contract server durable accepted. |
| Mark tất cả rows ACKED khi batch HTTP 200. | Partial rejection bị mất. | Per-ID ACK và retry/reject classification. |
| HTTP timeout ⇒ generate event mới. | Đếm trùng nếu server đã commit. | Retry same ID. |
| Retry mọi HTTP 400 vô hạn. | Poison batch, pin/data waste. | Quarantine schema errors. |
| Retry 401 bằng token user đang login bất kỳ. | Attributions sai/security. | Resolve owner-specific auth hoặc drop. |
| Ignore Retry-After của 429. | Retry storm, server bị quá tải. | Backoff/jitter/rate limiting. |
| Không clamp jitter sau max. | Delay vượt cap được công bố. | Clamp chính sách ở bước cuối. |
| Hold SQLite transaction trong network request. | Database lock, ANR/deadlocks. | Commit lease trước HTTP, ACK transaction riêng. |
| Chỉ SELECT PENDING, không claim atomically. | Workers gửi cùng rows ngoài kiểm soát. | Transactional claim + fencing. |
| Lease không có thời hạn. | Process kill tạo LEASED vĩnh viễn. | Lease expiry/reclaim. |
| Lease hết hạn nhưng không có generation. | Late worker xóa/cập nhật state worker mới. | Fencing token/conditional ACK. |
| WorkManager unique work được coi là exactly once. | Mạng/worker vẫn retry. | Server dedup kết hợp outbox. |
| Android `onStop` để ghi event lúc sắp bị kill. | Callback không bảo đảm trước kill. | Ghi ngay tại domain commit. |
| iOS `scenePhase=.background` mới insert events. | App có thể suspend/kill trước insert. | Persist at occurrence. |
| Swift actor giữ mảng RAM được gọi là outbox bền. | Mất events khi process chết. | SQLite/Core Data transactions. |
| Dùng UserDefaults cho queue hàng chục ngàn rows. | Query/transaction/size/control kém. | Dedicated structured store. |
| BGTaskScheduler `earliestBeginDate` được hiểu là deadline. | Không đạt “SLA 15 phút” giả. | OS-opportunistic upload. |
| iOS background URLSession upload từ Data sau app exit. | Transfer có thể không tiếp tục. | File-backed upload + delegate/relaunch. |
| Dùng foreground service liên tục chỉ để flush analytics. | Hao pin, gây notification và policy risk. | Background constrained batches. |
| Không reschedule khi insert đã commit nhưng enqueue job fail. | Queue tồn lâu mà không được phát hiện. | Startup/foreground/periodic recovery. |
| Xóa queue khi user update app mà không migration. | Đánh mất historical event_time. | Versioned DB migrations và retention. |
| Dùng backend ack khi chỉ ghi RAM trước crash. | Client xoá sau ACK nhưng server mất. | Durable ingest before ACK. |
| Server DB accepted rồi broker fail, không có server outbox. | Warehouse thiếu data dù client đã ACK. | Transactional downstream outbox. |
| Báo “exactly once” vì có UNIQUE key. | Không bao quát privacy, retry window, warehouse/provider. | Nêu effectively-once trong scope. |
| Lấy số HTTP requests làm conversion. | Retry làm tăng funnel giả. | Count unique accepted logical events. |
| SDK direct + backend bridge cùng gửi chung report. | Double count sau migration. | Unified routing/dedup. |
| So GA4 dashboard với warehouse nhưng không xét report windows. | Gán lỗi sai, bỏ provider limits. | So cùng cohort/time/schema/attribution. |
| Không phân biệt event_time và received_time dashboard. | Retention/funnel theo sai ngày. | Ghi rõ trục thời gian mỗi metric. |
| Coi 3 pending events là permanent loss. | Báo cáo loss quá lớn. | Phân loại pending theo age và retry. |
| Tính duplicate 25/120 rồi gọi “25/145 delivery share”. | Sai mẫu số. | Công khai công thức. |
| Lỗi QA chưa chạy được viết PASS vì code trông hợp lý. | Sai chứng cứ chất lượng. | NOT TESTED/INCONCLUSIVE rõ. |
| Thu thập ID cố định qua reinstall để nối user bằng fingerprint. | Privacy/tracking risk. | App-scoped identity, consent/rotate/delete. |
| Dùng analytics như nguồn dữ liệu kiểm toán thanh toán. | Client events có thể giả/mất/delay. | Server-verified domain ledger. |

## 30. Checklist kỹ thuật và sản phẩm trước khi bật event analytics bền

### 30.1. Event contract và thời điểm

- [ ] Mỗi event name có chủ sở hữu, trigger domain và schema version.
- [ ] `note_created` chỉ phát sau một local note commit hợp lệ.
- [ ] `subscription_activated` lấy từ verified server entitlement thay vì tap mua.
- [ ] Một logical event có event_id bất biến từ lúc xảy ra đến khi ACK/drop.
- [ ] Request attempt ID khác event_id và có thể đổi mỗi retry.
- [ ] `occurred_at` UTC lưu ngay tại occurrence, không ghi đè lúc upload.
- [ ] `recorded_at`/`sent_at`/`received_at` được phân biệt và có time authority.
- [ ] Epoch field names/units nêu rõ milliseconds/microseconds.
- [ ] Timezone/offset chỉ lưu khi cần, có privacy review.
- [ ] Clock skew/future timestamp/negative lag được phát hiện không che giấu.
- [ ] UI Compose/SwiftUI render/recomposition không phát completion trùng.
- [ ] User double tap và domain idempotency có semantics được test.
- [ ] Mỗi event chỉ chứa properties whitelist, không note text/PII/token.
- [ ] Payload immutable qua mọi retries, hash canonical được định nghĩa.

### 30.2. Local outbox và transaction

- [ ] SQLite/Room/Core Data/SwiftData store có schema/migration/backup policy.
- [ ] Business data và event cùng DB transaction khi yêu cầu atomic.
- [ ] Nếu nhiều stores, failure window/tradeoff được đo và ghi rõ.
- [ ] Queue rows chỉ vào PENDING sau durable commit.
- [ ] Không chỉ lưu events trong RAM/actor/ViewModel/UserDefaults làm source of truth.
- [ ] Claim batch atomic, có owner/lease generation/expiry.
- [ ] Upload ngoài DB transaction; ACK update với conditional owner/generation.
- [ ] Crash trước/sau commit, trước/sau schedule đã được fault-injection test.
- [ ] Khi schedule WorkManager/BGTask fail, queue vẫn giữ, có recovery trigger.
- [ ] ACKED/prune chỉ sau server durable acceptance theo per-ID contract.
- [ ] RETRY/REJECTED/DROPPED semantics và cleanup đã định nghĩa.
- [ ] Queue max size/age, privacy retention, expired rows, dead-letter có policy.
- [ ] Queue không chứa payload nhạy cảm dưới plaintext không phù hợp.
- [ ] Account owner và tenant partition chống A→B attribution.

### 30.3. Android và iOS background constraints

- [ ] Android WorkManager dùng constraints/network/backoff phù hợp.
- [ ] Unique work không bị diễn giải thành dedup business events.
- [ ] Android Doze/App Standby/force-stop/reboot được test thực.
- [ ] Không yêu cầu foreground service lâu dài chỉ cho analytics nếu không cần.
- [ ] iOS persist event trước scene background/suspend.
- [ ] BGTaskScheduler permitted identifiers/handlers/expiration đúng deployment target.
- [ ] `earliestBeginDate` không được quảng cáo là deadline.
- [ ] iOS force quit/locked device/battery/network behavior được đo trên device.
- [ ] Nếu dùng background URLSession, upload từ file, có delegate/relaunch mapping.
- [ ] Không thêm private iOS BGTask debugging APIs vào App Store binary.
- [ ] Batch sizing và trigger tôn trọng pin/data plan/network.
- [ ] Cross-platform layer dùng cùng event schema nhưng OS adapters riêng.

### 30.4. Server dedup, ACK và lỗi

- [ ] Unique constraint ở server theo trusted producer scope và event ID.
- [ ] Auth/tenant authorization không tin actor/tenant từ client một cách mù.
- [ ] Same ID/digest duplicate trả ACK, không insert row thứ hai.
- [ ] Same ID/different payload là conflict/reject, không overwrite.
- [ ] Per-event ACK phân biệt accepted/duplicate/retryable/rejected.
- [ ] Unknown status/missing ID trong ACK không làm mất row.
- [ ] 429/Retry-After, 5xx, timeout và retry jitter được test.
- [ ] 400/422 poison schema được quarantine/fix, không retry vô hạn.
- [ ] 401/403 có auth-owner policy, không dùng token của user khác.
- [ ] Dedup retention tương thích max replay/client queue retention.
- [ ] Server ACK **sau** ghi bền, không ACK trước DB commit.
- [ ] Downstream export có transactional outbox/at-least-once consumer dedup.
- [ ] Race test đồng thời và response-lost-after-commit test đã chạy.
- [ ] Server rate limit, validation, batch limits và security monitoring đã áp.

### 30.5. Privacy và vòng đời định danh

- [ ] Consent/legal-basis check diễn ra **trước enqueue** khi áp dụng.
- [ ] Current consent được recheck trước network upload.
- [ ] Revocation/deletion purge local queue và downstream theo policy.
- [ ] Không upload events A bằng token B sau account switch.
- [ ] Installation/session identifiers có vòng đời/retention/rotate rõ.
- [ ] Không cố dùng device fingerprint hoặc IDFA để né ATT.
- [ ] App Store App Privacy/privacy manifest đúng data flows và SDKs.
- [ ] Google Play Data safety phản ánh collection/sharing của SDK và backend.
- [ ] Không đưa raw payload/user secrets vào logs, metrics, crash reports.
- [ ] Server tenant isolation và user deletion được kiểm độc lập.
- [ ] Tracking analytics không chặn người dùng tạo ghi chú khi offline.

### 30.6. Measurement, provider và release

- [ ] Event-time và ingestion-time reports tách rời, có late-arrival policy.
- [ ] Provider backdating/attribution/session windows được ghi theo API/version.
- [ ] Nếu dùng GA4 MP, `timestamp_micros` microseconds, 72h policy được xét.
- [ ] MP `api_secret` được giữ trên server, không nhúng mobile.
- [ ] SDK built-in retry/dedup/offline behavior được xác minh trước khi tự viết queue.
- [ ] Không dual-write vào dashboard không có dedup.
- [ ] Queue depth, oldest age, lag, retry, conflicts, permanent rejection có metrics.
- [ ] Accepted unique không bị nhầm với request attempts hoặc report-visible rows.
- [ ] KPI có mẫu số, timezone và retention window rõ.
- [ ] Canary rollout/rollback không làm mất toàn bộ outbox bừa bãi.
- [ ] Lỗi consent/cross-tenant/PII/duplicate counting là NO-GO.
- [ ] Các ca T01–T48 được phân loại observed PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT TESTED.
- [ ] Release record có owner, runbook, tracking plan, schema docs và nguồn policy.

## 31. 40 câu hỏi tự kiểm tra và đáp án

### 31.1. Câu hỏi

**Câu 1.** Vì sao “user làm một hành động” không đồng nghĩa “client gửi một request HTTP”?

**Câu 2.** `event_id` khác `request_id` và `session_id` thế nào?

**Câu 3.** At-most-once, at-least-once và effectively-once counting khác nhau ở đâu?

**Câu 4.** Vì sao server-side atomic UNIQUE constraint quan trọng hơn chỉ dùng Set trong RAM?

**Câu 5.** Vì sao không được dedup bằng `event_name + occurred_at`?

**Câu 6.** Khi nào nên phát `note_created` trong ứng dụng offline-first?

**Câu 7.** `subscription_activated` có nên phát khi user bấm nút Buy không?

**Câu 8.** `occurred_at`, `recorded_at`, `sent_at` và `received_at` lần lượt là gì?

**Câu 9.** Event ngày 20/04/2026 lúc 09:00 VN tương ứng mốc UTC nào?

**Câu 10.** EV-001 xảy ra 09:00, server nhận 14:00:05 cùng ngày VN: lag bao nhiêu?

**Câu 11.** Khi event bị giữ offline 5 giờ, biểu đồ theo giờ tạo sự kiện có nên đưa vào bucket giờ reconnect không?

**Câu 12.** Tại sao không thể tin client wall clock tuyệt đối?

**Câu 13.** Đồng hồ monotonic giúp đo gì và không giải quyết được gì?

**Câu 14.** Khi user đổi timezone trước upload, có nên đổi raw UTC event time không?

**Câu 15.** State machine hàng đợi PENDING→LEASED→ACKED có ý nghĩa gì?

**Câu 16.** Vì sao phải có lease expiration và fencing generation?

**Câu 17.** “Đã socket write thành công” có nghĩa server đã ACK durable event chưa?

**Câu 18.** Nếu HTTP timeout sau server commit, client nên làm gì với event ID?

**Câu 19.** Nếu batch HTTP 200 có một item permanent rejected, có được xóa cả batch?

**Câu 20.** Vì sao retry 400 và 429 phải dùng chiến lược khác?

**Câu 21.** WorkManager có thể giúp gửi analytics khi app background/process death ra sao?

**Câu 22.** WorkManager unique work có làm network exactly-once không?

**Câu 23.** Vì sao phải commit event trước khi lên lịch WorkManager?

**Câu 24.** Với iOS, vì sao không nên chờ `scenePhase=.background` để ghi event?

**Câu 25.** `BGTaskScheduler.earliestBeginDate` có phải thời điểm OS chắc chắn launch task?

**Câu 26.** `UIApplication.beginBackgroundTask` có bảo đảm ứng dụng gửi event mãi khi ở nền?

**Câu 27.** Background URLSession muốn transfer tiếp tục sau app exit cần upload từ gì?

**Câu 28.** Swift actor chứa mảng events có đảm bảo qua process death không?

**Câu 29.** Khi nào local outbox và note cùng DB nên dùng transaction?

**Câu 30.** Tại sao server ACK cần diễn ra sau durable accept, không chỉ trước lưu DB?

**Câu 31.** Dedup ID giữ 7 ngày nhưng replay window 14 ngày gây nguy cơ gì?

**Câu 32.** “Same ID but different payload” nên được xử lý ra sao?

**Câu 33.** Consent revoke sau enqueue nhưng trước upload đòi hành động gì?

**Câu 34.** Tại sao không upload event của user A bằng token user B?

**Câu 35.** Apple ATT có mặc nhiên là checkbox cho mọi first-party analytics event không?

**Câu 36.** GA4 Measurement Protocol yêu cầu unit gì ở `timestamp_micros` và backdate tối đa bao nhiêu giờ?

**Câu 37.** GA4 MP RELAXED và ENFORCE_RECOMMENDATIONS khác nhau thế nào với event 96 giờ cũ?

**Câu 38.** Có 180 deliveries, 150 unique IDs, 30 duplicates: duplicate delivery share là bao nhiêu?

**Câu 39.** Có 200 domain actions, 196 local events, 188 accepted, 8 pending: capture và accepted ratios bao nhiêu?

**Câu 40.** Vì sao dù unit tests PASS vẫn cần Android/iOS real-device và server fault-injection tests?

### 31.2. Đáp án và diễn giải

1. Một action xảy ra một lần, nhưng internet/OS/timeouts có thể gây nhiều request attempts hoặc không gửi lần nào. Logical ID và durable queue tách hai khái niệm.

2. `event_id` định danh logical occurrence bất biến; `request_id` định danh từng network attempt; `session_id` nhóm các events theo session definition, không dùng thay event ID.

3. At-most-once có thể mất; at-least-once retry nhưng có thể duplicate delivery; effectively-once counting là at-least-once + stable ID + server dedup trong một scope. Không tuyên bố exactly-once toàn hệ thống.

4. RAM Set mất khi process bị kill, không phối hợp nhiều devices/worker; atomic server unique insert chống race và duplicate requests trong scope.

5. Hai hành động hợp lệ có thể cùng event name/timestamp; key này tạo false positives, còn các retries có thể có changed send time tạo false negatives.

6. Khi note đã được ghi bền theo định nghĩa domain commit; có thể ghi cùng DB transaction với outbox, không bắn từ UI redraw.

7. Không. Purchase tap có thể hủy/pending/fail; chỉ phát khi backend/verified entitlement xác nhận subscription active theo plan.

8. `occurred_at` là giờ xảy ra, `recorded_at` giờ lưu outbox, `sent_at` giờ gửi một attempt, `received_at` giờ server nhận/ghi bền. Không thay occurred_at bằng thời điểm upload.

9. Asia/Ho_Chi_Minh UTC+7 nên 09:00 local là **02:00Z** cùng ngày.

10. \(14{:}00{:}05-09{:}00{:}00=\boxed{5\ \mathrm{giờ}\ 5\ \mathrm{giây}}=\boxed{18\,005\ \mathrm{s}}\).

11. Không. Event-time report dùng bucket **09:00**, ingestion report có thể dùng **14:00**; cần xử lý late-arrival/warehouse watermark phù hợp.

12. User có thể chỉnh giờ, NTP skew, timezone/DST, reboot và clock không đồng bộ; lưu server received time và phát hiện anomalies.

13. Monotonic clock tốt cho duration trong cùng boot, ít chịu ảnh hưởng chỉnh giờ; không tự thành UTC timestamp, không so qua reboot mà không có anchor.

14. Không. UTC instant bất biến; giờ local hiển thị đổi theo timezone. Nếu cần lưu timezone gốc, dùng field riêng với privacy review.

15. PENDING đã lưu chờ gửi; LEASED uploader tạm claim; ACKED có server durable acknowledgment; chưa ACK thì không delete row.

16. Nếu process kill, lease không expiry sẽ kẹt; fencing generation chặn worker cũ ghi đè state của worker mới sau reclaim.

17. Chưa. Socket write chỉ là client transport attempt; server có thể chưa ghi DB, fail validation hoặc response không có per-ID ACK.

18. Giữ event và retry cùng `event_id` và immutable payload vì server có thể đã commit trước timeout.

19. Không. Đọc per-ID result: accepted/duplicate ACK, retryable giữ, permanently rejected quarantine; không delete cả batch.

20. 400 schema thường permanent, cần fix/quarantine; 429 là rate limit, dùng Retry-After/backoff/jitter để không gây overload.

21. WorkManager schedule persistent constrained work khi app rời màn hình/process restart trong khả năng OS; rất phù hợp làm signal flush analytics outbox.

22. Không. Một unique WorkRequest giảm job scheduling duplicates nhưng network có thể retry/timeout; server vẫn cần idempotent dedup.

23. Schedule trước insert có race: worker thấy queue trống, app chết trước ghi nên event mất; commit trước, dùng startup/fallback reschedule nếu scheduling fail.

24. iOS có thể suspend/kill mà không cho callback đủ thời gian network/DB; event phải được commit ngay tại occurrence.

25. Không. Đó là earliest eligibility, scheduler quyết định thời điểm thực tế theo OS/power/network/resource.

26. Không. Đây chỉ xin finite background execution time và phải end/cancel theo expiration; không chạy vô hạn và không thay BGTaskScheduler/outbox.

27. Theo Apple, background upload muốn tiếp tục sau app exits nên dùng **file-backed upload** (từ file) với delegate/relaunch handling, không dựa `Data`/stream upload.

28. Không. Actor giúp serialize access trong process, nhưng mảng RAM mất khi process death; cần SQLite/Core Data/structured durable store.

29. Khi event `note_created` phải cùng commit nghiệp vụ để tránh note được tạo nhưng analytics không được enqueue hoặc ngược lại. Cần nhận thức tradeoff nếu analytics insert fail.

30. Nếu server ACK rồi crash trước durable commit, client xóa event và analytics vĩnh viễn mất. ACK phải chứng minh accepted into durable ingestion.

31. Retry sau dedup state expiry có thể được server coi là event mới và đếm lại. Align retention/replay hoặc reject late replay rõ.

32. Quarantine/conflict theo canonical payload digest/identity; không overwrite stored event. Cũng không biến conflict thành success không kiểm.

33. Recheck consent trước upload, stop/purge không còn hợp lệ, phối hợp downstream deletion nếu luật/chính sách yêu cầu; không cố gửi vì “event đã queue”.

34. Actor/tenant A có quyền và consent khác B; dùng token B có thể làm sai attribution hoặc lộ/cross-account data. Partition/hold/drop theo policy.

35. Không. ATT áp dụng cho tracking theo định nghĩa của Apple/IDFA; first-party analytics vẫn có App Privacy/Privacy Manifest/law obligations. Không dùng fingerprinting để né ATT.

36. `timestamp_micros` là **Unix microseconds**. GA4 Measurement Protocol hiện cho backdating tối đa **72 giờ** theo docs, không áp mặc định cho mọi SDK.

37. `RELAXED` có thể nhận nhưng clamp occurred timestamp về 72 giờ trước collection; `ENFORCE_RECOMMENDATIONS` từ chối event cũ hơn limit.

38. \(30/180\times100\%=\boxed{16{,}67\%}\). Attempts per unique = \(180/150=\boxed{1{,}2}\). Không gọi \(30/150\) là duplicate delivery share.

39. Capture \(196/200=\boxed{98\%}\), accepted \(188/200=\boxed{94\%}\). Tám pending chưa gọi permanent loss; bốn gap capture cần điều tra.

40. Unit fake không chứng minh OS sẽ schedule đúng, SQLite bền qua device death, background URLSession behavior, server race/ACK, provider backdating hoặc privacy boundaries. Cần test trên build/OS/network/server thật và lưu observed evidence.

## 32. Tài liệu chính thức, ranh giới áp dụng và kiểm cập nhật

### 32.1. Android WorkManager và dữ liệu cục bộ

- [Android Developers — Task scheduling, reliable persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent): WorkManager cho công việc cần tồn tại khi app rời màn hình/process stop/device restart; sending logs/analytics là ví dụ.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): Constraints, `Result.retry()`, exponential/linear backoff, minimum/default delay và scheduling rules.
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work/periodic work, KEEP/REPLACE/APPEND policies và tác dụng giới hạn ở work scheduling.
- [Android Developers — Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby): battery/network restrictions, doze windows, không hứa background upload immediately.
- [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room): Entities, DAO, transactions, migrations và SQLite persistence.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent): test driver và kiểm workers không phụ thuộc immediate OS scheduling.

### 32.2. iOS lifecycle, background scheduling và file-backed transfers

- [Apple Developer — Background Tasks](https://developer.apple.com/documentation/backgroundtasks): BGTaskScheduler, BGAppRefreshTask, BGProcessingTask, scheduling/expiration và hạn chế platform.
- [Apple Developer — Using background tasks to update your app](https://developer.apple.com/documentation/uikit/using-background-tasks-to-update-your-app): Background Modes, permitted identifiers, đăng ký task handlers và app scheduling.
- [Apple Developer — Starting and terminating tasks during development](https://developer.apple.com/documentation/backgroundtasks/starting-and-terminating-tasks-during-development): debug simulation có thể launch rất muộn; private debug APIs không được ship trong App Store binary.
- [Apple Developer — beginBackgroundTask(expirationHandler:)](https://developer.apple.com/documentation/uikit/uiapplication/beginbackgroundtask%28expirationhandler:%29): finite background time và obligation `endBackgroundTask`.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): default/ephemeral/background sessions và delegate.
- [Apple Developer — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background): background URLSession requests, rate limits, file-backed uploads/suspended app constraints.
- [Apple Developer — URLSessionUploadTask](https://developer.apple.com/documentation/foundation/urlsessionuploadtask): upload file tasks, callback và background behavior.
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata): persistence/store lifecycle và model migrations; thay thế SQLite raw nếu app dùng Core Data.

### 32.3. Analytics providers, thời điểm và privacy

- [Google Analytics — GA4 Measurement Protocol reference](https://developers.google.com/analytics/devguides/collection/protocol/ga4/reference): `timestamp_micros` Unix microseconds, event name/parameter limits, event-level timestamp và validation behavior.
- [Google Analytics — Send Measurement Protocol events](https://developers.google.com/analytics/devguides/collection/protocol/ga4/sending-events): 72h backdating limit; `RELAXED` clamp older timestamps, `ENFORCE_RECOMMENDATIONS` reject, session/key-event attribution windows có điều kiện riêng.
- [Google Analytics — Troubleshooting Measurement Protocol](https://developers.google.com/analytics/devguides/collection/protocol/ga4/troubleshooting): DebugView/validation, payload constraints, time unit/backdating/errors.
- [Firebase — Google Analytics for Firebase](https://firebase.google.com/docs/analytics): SDK collection/event logging, SDK-specific default events, privacy và export. **Đối chiếu SDK version**, không mặc nhiên áp luật MP server cho mọi SDK.
- [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/): App Tracking Transparency definition, app privacy data details, third-party SDK/privacy manifests.
- [Apple — App privacy details](https://developer.apple.com/app-store/app-privacy-details/): khai báo collection/tracking/data practices trong App Store.
- [Google Play — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469): thông tin thu thập/chia sẻ/bảo mật dữ liệu app và SDK; chủ app chịu trách nhiệm accuracy.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): storage/network/auth/privacy secure design cho ứng dụng di động.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework): nhận diện/quản lý privacy risks và data minimization/retention.

### 32.4. Server data integrity và giới hạn “exactly once”

- [PostgreSQL — Unique constraints](https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-UNIQUE-CONSTRAINTS): unique keys và conflict behavior tại DB.
- [PostgreSQL — INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic conflict resolution (`DO NOTHING`/`DO UPDATE`) trong database.
- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): atomic transaction và lock/recovery semantics.
- [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html): WAL/commit/recovery/concurrency tradeoffs.
- [CloudEvents — Specification](https://cloudevents.io/): chuẩn event envelope dùng để tham khảo event identity/time/source; bài này không bắt buộc dùng CloudEvents.

### 32.5. Những giới hạn phải nói rõ khi áp dụng

1. **Bài chỉ hoàn thành STEP 4 Knowledge writing.** Không có ứng dụng Android/iOS, không chạy Kotlin/Swift, SQLite/PostgreSQL, WorkManager/BGTasks, không gửi request GA4, không dùng user data/SDK thật, không có dashboard và chưa Content QA STEP 6.
2. `APP-101`, `REL-42`, `EV-001`, `NOTE-101`, `USER-A-TEST`, `TENANT-A-TEST`, các bảng SQL/JSON, IDs và ngày giờ tháng 04/2026 đều **fixture học tập**, không có event production.
3. Ví dụ Room/Kotlin/Swift/SQL là **skeleton minh họa**, có protocol/class placeholders và cần implement imports, migrations, auth, DB locks, canonical digest, lease generation, cancellation, network response handling trước khi có thể chạy. Không báo code đã compile.
4. `WorkManager` và `BGTaskScheduler` có cơ chế bền/schedule nhưng chịu OS/battery/network/process restrictions; **không cam kết deadline** khi user force-stop, offline vô hạn hoặc app bị uninstall.
5. iOS background URLSession chỉ hỗ trợ transfer với điều kiện theo API và file-backed upload sau app exit; không thay event queue/ACK semantics, không làm mọi POST sống sót sau crash.
6. Giới hạn **72 giờ** trong bài là **GA4 Measurement Protocol backdating** theo tài liệu được đối chiếu ngày **15/12/2026**, không phải retention chung của mọi analytics SDK hay first-party store. Provider session/key-event attribution còn có windows riêng.
7. First-party analytics event timestamps là **khẳng định của nguồn phát**, có thể sai do clock skew; server received_at là nguồn thời gian khác, phải có policy correction/uncertainty.
8. “Effectively once” chỉ đạt trong **idempotency scope/window** được định nghĩa và các stages có unique/durable commitments. Không bao gồm events chưa commit, app data wiped, revoked consent, quota/TTL drops, multi-provider report semantics hoặc devices không bao giờ kết nối lại.
9. Khi muốn đo doanh thu/giao dịch/điểm thưởng, dùng server-verified records/financial ledger thay client analytics event để quyết định entitlement hoặc audit.
10. Privacy/consent/App Privacy/Play Data safety/ATT có scope khác nhau. Không thể thay tư vấn quyền riêng tư theo sản phẩm và jurisdiction chỉ bằng một checkbox hoặc một API code sample.
11. Các KPI và SLO ví dụ như “≥99% capture” trong mục 28 là **target giả**, không phải kết quả đã đo. Các phép tính C1–C20 và test T01–T48 chỉ được tính/thiết kế, **chưa được chạy thực tế**.
12. Khi OS, SDK hoặc nhà cung cấp cập nhật behavior/policy, owner phải kiểm lại docs tại release date, sửa tracking plan/tests và không tiếp tục giả định cũ.

## 33. Kết luận: lưu từ lúc xảy ra, gửi khi có cơ hội, đếm một lần ở nơi có thẩm quyền

### 33.1. Sáu nguyên tắc cốt lõi

1. **Event là một hành động có nghĩa:** phát theo domain commit, không theo mỗi callback UI, màn redraw hay lần gửi.
2. **ID ổn định và queue bền:** một event_id + occurred_at bất biến; ghi vào SQLite transaction trước khi nhờ OS upload; lease/ACK/recovery để sống qua process death.
3. **OS chỉ tạo cơ hội truyền:** Android WorkManager và iOS BGTaskScheduler/URLSession phải được dùng đúng giới hạn; offline hoặc force-stop không có SLA gửi tức thì.
4. **Server dedup là ranh giới authoritative:** unique insert trong trusted scope, same-ID conflict detection, per-event ACK sau durable acceptance và downstream outbox.
5. **Time và metrics phải minh bạch:** phân biệt occurred/recorded/sent/received, xử lý clock skew/late arrivals, kiểm provider 72h backdating, tính đúng mẫu số.
6. **Privacy luôn thắng độ đầy của số liệu:** chỉ thu thập hợp lệ, không PII/secret, xử lý account switch, consent revoke, data deletion và retention ngay trong architecture.

### 33.2. Sơ đồ quyết định tối giản

~~~mermaid
flowchart TD
  ACTION[Domain operation completed] --> CONSENT{Analytics collection permitted?}
  CONSENT -->|No| SKIP[No analytics enqueue]
  CONSENT -->|Yes| PERSIST[Create stable event ID and original occurred_at]
  PERSIST --> DB[(Durable local outbox)]
  DB --> OS[Foreground / WorkManager / BGTask / background URLSession opportunity]
  OS --> UPLOAD{Network and owner/consent still valid?}
  UPLOAD -->|No| WAIT[Hold or purge per policy]
  UPLOAD -->|Yes| POST[Send batch with same IDs]
  POST --> INGEST[Server auth, schema and consent validation]
  INGEST --> UNIQUE{Atomic ID/digest check}
  UNIQUE -->|New| STORE[Durable accept and server downstream outbox]
  UNIQUE -->|Duplicate same payload| ACK[Positive duplicate ACK]
  UNIQUE -->|Conflict or invalid| REJECT[Quarantine/reject]
  STORE --> ACK
  ACK --> LOCAL[Mark local ACKED after verifying per-ID result]
  LOCAL --> REPORT[Warehouse event-time report with late arrivals]
  REJECT --> DIAG[Privacy-safe diagnostics and remediation]
  WAIT --> OS
~~~

Sơ đồ này là **mô hình logic**; nhánh `WAIT → OS` không được hiểu là thiết bị sẽ retry mãi bất chấp TTL/consent, vì wait có thể kết thúc bằng xóa theo policy. Server unique/reject logic còn có network failure và reattempt cases được chi tiết tại các phần trước.

### 33.3. Tám câu hỏi trước khi phát hành

~~~text
What exact domain transition creates this event?
Was the event ID generated once and committed durably before upload?
Does every retry preserve event ID, payload and original timestamp?
Can Android/iOS survive process death and defer sending without loss of state?
Does the authenticated server atomically dedup and ACK only after durable accept?
Are late arrivals, clock skew and provider backdating limits understood?
Can account switch, revocation and deletion stop inappropriate collection?
Have we tested duplicate/loss faults on real devices, server and reporting path?
~~~

**Kết luận:** một hệ thống đo tăng trưởng di động đáng tin không cố ép Android/iOS “luôn online” hoặc biến mọi request thành dữ liệu mới. Nó **ghi sự kiện ngay khi hành động thật xảy ra**, lưu `event_id` và `occurred_at` bền qua chuyển nền/process death, sử dụng cơ hội gửi khi hệ điều hành cho phép, **retry cùng định danh** và để server chấp nhận/khử trùng bằng unique constraint cùng ACK rõ ràng. Khi có thêm cách xử lý clock skew, late arrivals, privacy/consent, quota, provider limits và các phép kiểm chứng qua fault injection, đội ứng dụng có thể dựa vào số liệu funnel, conversion và retention **mà không thổi phồng lượt hành động, đánh tráo thời gian phát sinh hay đánh đổi quyền riêng tư của người dùng**.
