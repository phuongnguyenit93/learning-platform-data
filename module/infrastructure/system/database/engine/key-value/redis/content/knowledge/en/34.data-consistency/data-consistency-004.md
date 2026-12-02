# Sự kiện thay đổi dữ liệu, outbox và cơ chế đồng bộ lại

## Mục tiêu và phạm vi

Trong module **DATABASE_ENGINE_KEY_VALUE_REDIS**, Redis có thể là bộ nhớ đệm cho String/Hash, nơi lưu tập hợp Set/Sorted Set, hoặc kênh sự kiện dựa trên Streams. Các dữ liệu này thường được tạo ra từ một **nguồn dữ liệu gốc** như PostgreSQL/MySQL. Khi dữ liệu gốc đổi, những bản sao trong Redis có thể chưa đổi kịp. Nếu mỗi service cập nhật Redis một cách tùy ý, ứng dụng dễ gặp cache cũ, sự kiện mất, ghi đè ngược phiên bản và trạng thái không thể truy nguyên.

Bài học của chương **Nhất quán dữ liệu** trình bày cách phát sự kiện thay đổi dữ liệu đáng tin cậy bằng **transactional outbox**, chuyển sự kiện qua Redis Streams hoặc message broker, xử lý lặp và sai thứ tự, đồng thời xây dựng cơ chế **đồng bộ lại (reconciliation/anti-entropy)** để phát hiện và sửa chênh lệch sau lỗi.

Sau bài học, người học có thể:

1. Giải thích vì sao ghi DB và phát event trực tiếp có thể mất sự kiện dù từng lệnh riêng lẻ thành công.
2. Thiết kế một outbox ghi **cùng giao dịch DB** với thay đổi nghiệp vụ.
3. Mô tả relay/CDC, Redis Streams consumer group, cơ chế ACK, retry, pending và xử lý event lỗi.
4. Phân biệt event ID, version theo thực thể, thứ tự commit và các bảo đảm **at-least-once**, *idempotency*, *eventual consistency*.
5. Chọn **invalidate**, **update theo version** hoặc **rebuild** bản sao Redis.
6. Lập quy trình replay, quét đối soát, đo lag, diễn tập sự cố và đưa dữ liệu về trạng thái nhất quán theo SLO.

> **Giả định xuyên suốt:** Cơ sở dữ liệu quan hệ là nguồn sự thật cho dữ liệu sản phẩm; Redis chứa bản sao phục vụ đọc. Ví dụ dùng PostgreSQL và Redis Open Source tự quản trị. Redis Enterprise/Cloud, các nhà cung cấp queue khác và các ứng dụng dùng Redis làm nguồn dữ liệu chính sẽ có lựa chọn vận hành khác. Ví dụ SQL/CLI mang tính hướng dẫn, cần đối chiếu phiên bản, quyền truy cập và cấu hình môi trường trước khi chạy thật.

## 1. Vấn đề: dữ liệu gốc đổi, Redis chưa đổi

Ví dụ ứng dụng thương mại điện tử lưu sản phẩm trong bảng `products` và cache chi tiết sản phẩm ở Redis:

```text
SQL:   products(id=123, price_vnd=15_000_000, version=7)
Redis: product:{123}:value -> {"id":123,"priceVnd":15000000,"version":7}
```

Khi giá thay đổi thành 14.000.000 VND, SQL đã commit phiên bản 8. Nhưng nếu không vô hiệu hóa Redis, API vẫn trả giá v7 cho đến khi cache hết TTL, bị eviction hoặc có một tác nhân sửa lại.

Sự nhất quán trong thiết kế này không nhất thiết có nghĩa là mọi bản sao đổi trong cùng một nano giây. Điều cần làm rõ là **hợp đồng nhất quán**:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Nguồn dữ liệu nào là sự thật? | Bản ghi đã commit trong SQL DB. |
| Bản sao nào chấp nhận stale? | Cache trang danh mục có thể stale vài giây. |
| Dữ liệu nào phải đọc phiên bản mới ngay? | Giá tính tiền ở bước thanh toán cần kiểm tra theo nguồn chính. |
| Thời gian lan truyền tối đa mong muốn? | SLO: 99,9% lần thay đổi được áp dụng lên cache trong 5 giây. |
| Khi Redis/broker lỗi thì sao? | Ghi DB vẫn hoàn tất theo chính sách; outbox lưu sự kiện để phát lại, cache tạm dùng TTL/fallback. |
| Nếu backlog vượt SLO? | Cảnh báo, xử lý lại, đối soát hoặc chuyển đường đọc sang DB cho phần dữ liệu nhạy cảm. |

Phân biệt các khái niệm:

- **Strong consistency:** đường đọc cần đáp ứng bảo đảm chặt hơn về thứ tự/phiên bản; cache-aside bất đồng bộ không tự cung cấp điều này.
- **Eventual consistency:** khi ngừng có cập nhật mới và các thành phần tiếp tục hoạt động, bản sao được kỳ vọng sẽ hội tụ về dữ liệu nguồn.
- **Propagation lag:** khoảng từ lúc DB commit đến lúc bản sao hoặc cơ chế đọc quan sát thay đổi.
- **Reconciliation:** so sánh nguồn và bản sao để phát hiện sai lệch, sau đó sửa lại; không phụ thuộc hoàn toàn vào sự kiện đã nhận.
- **Idempotency:** xử lý lại cùng sự kiện không tạo thêm tác dụng sai.

Với cache có TTL, hết hạn giúp giới hạn vòng đời bản sao, nhưng **không tự bảo đảm mọi thay đổi được phản ánh ngay** và không thay thế được quy trình đối soát khi Redis còn lưu các materialized view hoặc state khác.

## 2. Vì sao gửi sự kiện ngay sau khi ghi DB là chưa đủ?

Cách triển khai thường gặp:

```text
BEGIN
UPDATE products SET price = ...
COMMIT
redis.XADD("product-events", ...)
```

Ở đây có **hai hệ thống giao dịch độc lập**. Khi DB commit xong mà process chết trước `XADD`, sự kiện không bao giờ được phát. SQL đã v8 nhưng Redis vẫn có v7.

Đổi thứ tự cũng không giải quyết:

```text
redis.XADD("product-events", ...)
BEGIN
UPDATE products SET price = ...
COMMIT
```

Consumer có thể nhận event **trước khi** DB commit, rồi đọc lại v7; hoặc DB rollback nhưng sự kiện v8 đã được công bố. Redis `MULTI/EXEC` và Lua cũng không thể khiến `COMMIT` của PostgreSQL trở thành một phần của giao dịch Redis.

```mermaid
sequenceDiagram
  participant A as Application
  participant D as SQL DB
  participant R as Redis Stream
  A->>D: UPDATE + COMMIT v8
  D-->>A: Success
  Note over A: Process crash
  A-xR: XADD event v8
  Note over D,R: DB v8 nhưng không có event
```

Điểm cốt lõi: **để có thay đổi DB và ý định phát sự kiện cùng tồn tại hoặc cùng rollback, phải lưu ý định phát trong chính giao dịch DB**. Đây là lý do của transactional outbox.

## 3. Kiến trúc transactional outbox

Thêm bảng `outbox_events` ở cùng cơ sở dữ liệu giao dịch với `products`. Trong **một transaction SQL**, ghi thay đổi nghiệp vụ và dòng outbox. Sau commit, một relay hoặc CDC connector truyền event ra Redis Streams/broker. Consumer cập nhật cache hoặc các projection khác.

```mermaid
flowchart LR
  W["Java write API"] -->|"BEGIN / UPDATE / INSERT outbox / COMMIT"| DB[("SQL DB")]
  DB --> P["products"]
  DB --> O["outbox_events"]
  O --> RELAY["Outbox relay hoặc CDC"]
  RELAY -->|"XADD"| STREAM[("Redis Stream")]
  STREAM --> CONSUMER["Consumer group"]
  CONSUMER -->|"DEL / versioned refresh"| CACHE[("Redis cache")]
  READ["Read API"] -->|"GET"| CACHE
  READ -->|"cache miss / fallback"| P
```

### 3.1. Ví dụ schema và thay đổi trong cùng transaction

Một bảng tối giản có thể chứa:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    price_vnd BIGINT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    schema_version INT NOT NULL DEFAULT 1,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL DEFAULT 'NEW',
    attempts INT NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_dispatch
    ON outbox_events (status, available_at, created_at);
```

Khi một request thay giá, ứng dụng tạo `event_id` duy nhất và dùng **một connection/transaction SQL**:

```sql
BEGIN;

UPDATE products
SET price_vnd = 14000000,
    version = version + 1,
    updated_at = now()
WHERE id = 123
RETURNING id, price_vnd, version;

-- Ví dụ UPDATE trả version = 8.
INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, schema_version, payload
) VALUES (
    '05bd4210-d496-4643-8bc7-dd108bb65463',
    'product', 123, 8, 'ProductPriceChanged', 1,
    '{"productId":123,"priceVnd":14000000,"version":8}'
);

COMMIT;
```

Trong ứng dụng thật, không hardcode version 8: lấy giá trị từ `UPDATE ... RETURNING` trong **cùng transaction** và dùng tham số SQL. Kiểm tra UPDATE thực sự thay đổi **đúng một dòng**. Nếu insert outbox thất bại, transaction rollback cả thay đổi giá. Nếu SQL commit thành công, dòng outbox đã tồn tại và có thể được retry sau khi ứng dụng khởi động lại.

`version` cần tăng đơn điệu theo **từng sản phẩm** dưới cùng cơ chế khóa/optimistic locking của SQL. Timestamp `created_at`, thời gian phát event hoặc Redis Stream ID **không thay thế** version nghiệp vụ: đồng hồ máy, transaction song song và thứ tự dispatch có thể khác thứ tự bản ghi được commit.

Trong thiết kế thực tế nên bổ sung `request_id` duy nhất để ghi API idempotent khi caller retry không biết transaction trước đã commit hay chưa. Event ID và request ID phục vụ hai vấn đề khác nhau: **event ID định danh một sự kiện**, còn request ID định danh yêu cầu nghiệp vụ.

### 3.2. Event contract

Một event nên có dữ liệu đủ để định danh, phân phiên bản và truy nguyên:

```json
{
  "eventId": "05bd4210-d496-4643-8bc7-dd108bb65463",
  "eventType": "ProductPriceChanged",
  "schemaVersion": 1,
  "aggregateType": "product",
  "aggregateId": "123",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-29T02:00:00Z",
  "traceId": "request-7e4c",
  "payload": {
    "priceVnd": 14000000
  }
}
```

Các trường quan trọng:

| Trường | Dùng để |
| --- | --- |
| `eventId` | Phát hiện event đã được xử lý và truy vết retry. |
| `aggregateType` / `aggregateId` | Biết thực thể nào thay đổi, xác định cache key/projection liên quan. |
| `aggregateVersion` | Chống áp dụng dữ liệu cũ sau dữ liệu mới trong cùng thực thể. |
| `eventType` | Phân biệt tạo, cập nhật, xóa, đổi quan hệ, v.v. |
| `schemaVersion` | Nâng cấp consumer mà vẫn xử lý được format cũ. |
| `occurredAt` | Quan sát và phân tích; **không** dùng như thứ tự duy nhất. |
| `traceId` | Truy nguyên từ request → DB → relay → consumer. |
| `payload` | Có thể chứa ID/version (invalidate) hoặc dữ liệu cần refresh. |

Chỉ đưa vào payload dữ liệu consumer thực sự cần; tránh đưa token, secret và PII nếu không có yêu cầu/chính sách bảo vệ phù hợp. Thiết kế version và schema evolution để consumer cũ không làm sai projection khi thấy event mới.

### 3.3. Polling relay và CDC

Có hai cách lấy outbox phổ biến.

**Polling:** tiến trình định kỳ lấy event chưa publish, dùng cơ chế claim để nhiều worker không xử lý cùng một hàng một lúc. Trong PostgreSQL, có thể dùng `FOR UPDATE SKIP LOCKED` để claim các dòng phù hợp.

```sql
-- Pseudocode transaction claim một lô, cần thêm retry/lease-expiry đầy đủ.
BEGIN;
WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE
      (status IN ('NEW', 'RETRY') AND available_at <= now())
      OR (status = 'CLAIMED' AND lease_until <= now())
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_events AS e
SET status = 'CLAIMED',
    lease_owner = 'relay-1',
    lease_until = now() + INTERVAL '30 seconds',
    attempts = attempts + 1
FROM picked
WHERE e.event_id = picked.event_id
RETURNING e.*;
COMMIT;
```

Sau khi **đã commit claim**, relay publish tới stream, rồi cập nhật event sang `PUBLISHED` theo `event_id` và `lease_owner` phù hợp. Nếu publish thất bại, đặt lịch retry với backoff, ghi lỗi và cho lease hết hạn khi process chết. TTL lease phải xét thời gian xử lý lô và chính sách gia hạn; không giữ DB transaction/row lock mở trong suốt một cuộc gọi mạng dài. Không xoá row outbox ngay sau publish khi còn cần replay/audit.

**CDC (Change Data Capture):** một connector đọc thay đổi đã commit từ WAL/binlog và phát event theo cấu hình. CDC giảm nhu cầu polling nhưng cần vận hành replication slot/offset, snapshot ban đầu, schema và khả năng xử lý lại. CDC không tự mang lại exactly-once giữa SQL và Redis; consumer vẫn phải idempotent.

### 3.4. Bảng lỗi relay

| Lỗi xảy ra ở đâu | Trạng thái | Xử lý |
| --- | --- | --- |
| UPDATE DB thất bại | Dữ liệu và outbox rollback cùng nhau | Trả lỗi nghiệp vụ, không phát event giả. |
| COMMIT SQL xong, relay chưa chạy | Outbox còn `NEW` | Relay đọc và phát sau. |
| Relay publish bị timeout | Không biết stream đã nhận hay chưa | Retry cùng `eventId`; consumer xử lý lặp an toàn. |
| `XADD` thành công, relay chết trước khi đánh dấu `PUBLISHED` | Stream có event nhưng outbox còn claim/retry | Publish lại được; dùng eventId để deduplicate. |
| Đã đánh dấu `PUBLISHED` nhưng consumer lỗi | Event đã vào stream, chưa chắc projection đã cập nhật | Dùng pending/retry; có metrics và reconciliation. |
| Redis stream bị mất/trim trước khi consumer nhận | Có thể không còn event trong stream | Replay từ outbox còn giữ hoặc đồng bộ lại từ DB; điều chỉnh persistence và retention. |

`PUBLISHED` chỉ nghĩa là relay đã ghi event vào kênh truyền theo chính sách xác nhận của nó, **không đồng nghĩa** mọi downstream đã xử lý xong.

## 4. Dùng Redis Streams để phân phối thay đổi

Redis Streams có `XADD`, `XREADGROUP`, `XACK`, `XPENDING`, `XAUTOCLAIM` để tạo log sự kiện và làm việc theo consumer group. So với Pub/Sub (message không có cơ chế lưu giữ cho subscriber mất kết nối), Streams có thể giữ event để consumer đọc sau và quản lý trạng thái pending.

### 4.1. Tạo stream, group và publish

Ví dụ CLI (chạy trong môi trường thử nghiệm):

```bash
# Tạo group trên stream mới; 0 nghĩa là đọc cả các entry hiện có.
redis-cli XGROUP CREATE product:change-events cache-projectors 0 MKSTREAM

# Relay xuất event theo schema đã thống nhất.
redis-cli XADD product:change-events '*' \
  eventId 05bd4210-d496-4643-8bc7-dd108bb65463 \
  aggregateType product \
  aggregateId 123 \
  aggregateVersion 8 \
  eventType ProductPriceChanged \
  schemaVersion 1

# Consumer mới đọc message CHƯA giao cho consumer nào trong group.
redis-cli XREADGROUP GROUP cache-projectors worker-1 \
  COUNT 10 BLOCK 2000 STREAMS product:change-events '>'
```

Nếu tạo group với `$`, group bắt đầu từ **cuối stream** và có thể bỏ qua event đã tồn tại. Chọn `0` hay `$` dựa trên chiến lược bootstrap/replay, tuyệt đối không coi chúng tương đương.

Trong Redis Cluster, `XADD` vào một stream key được định tuyến tới node sở hữu slot đó. Một stream toàn hệ thống có thể thành hot key/hot shard khi throughput lớn; có thể partition stream theo nhóm entity hoặc shard logic nhưng lúc này consumer cần quản lý nhiều stream và thứ tự theo aggregate.

### 4.2. ACK, pending và phục hồi consumer

Sau `XREADGROUP`, entry được giao vào **Pending Entries List (PEL)** của group. Consumer chỉ gọi `XACK` khi tác dụng cần thiết đã áp dụng thành công hoặc đã xác nhận rằng message đã được xử lý trước đó.

```bash
# Xem pending toàn nhóm.
redis-cli XPENDING product:change-events cache-projectors

# Nhận lại message của worker đã chết nếu idle đủ lâu.
redis-cli XAUTOCLAIM product:change-events cache-projectors worker-2 \
  60000 0-0 COUNT 100

# ACK message sau khi xử lý thành công.
redis-cli XACK product:change-events cache-projectors 1700000000000-0
```

ID ở lệnh `XACK` chỉ là ví dụ; dùng ID thực do `XREADGROUP`/`XAUTOCLAIM` trả về. Sau khi consumer chết, message chưa ACK có thể được xử lý lại bởi consumer khác. Điều này đòi hỏi xử lý **idempotent**.

`XREADGROUP ... >` đọc event mới chưa giao; không tự giải quyết mọi pending cũ. Cần quy trình khôi phục pending, backoff và xử lý sự kiện độc hại (*poison message*). Với event bị lỗi schema hoặc liên tục thất bại, chuyển sang hàng đợi lỗi (DLQ) có lưu bền và khả năng phát lại; chỉ ACK khỏi nhóm chính sau khi việc ghi DLQ/điều tra đã được bảo đảm theo chính sách.

**Retention:** `XTRIM` hoặc tham số `MAXLEN` có thể xóa entry trước khi consumer còn chậm đọc tới; thậm chí consumer còn giữ pending ID trong khi entry gốc đã mất. Retention phải dựa trên độ trễ tối đa, backlog và nhu cầu replay; không trim mù quáng chỉ vì muốn giảm RAM.

**Persistence và failover:** Redis Streams tồn tại trên Redis nhưng độ bền thực tế vẫn phụ thuộc RDB/AOF, đồng bộ đĩa, replication, failover và cấu hình vận hành. `XADD` nhận phản hồi không đồng nghĩa message được lưu trên mọi replica hay không bao giờ mất điện. Vì vậy **outbox SQL + retry + reconciliation** mới là chuỗi bảo vệ khi phải phục hồi sau tổn thất ở Redis.

### 4.3. Consumer cập nhật cache theo chiến lược nào?

| Chiến lược | Consumer làm gì | Lợi ích và giới hạn |
| --- | --- | --- |
| **Invalidate** | `DEL product:key` khi nhận thay đổi | Đơn giản, idempotent; reader sau miss sẽ đọc DB. Vẫn có race reader nạp bản cũ. |
| **Refresh / update** | Đọc DB rồi `SET key value EX ttl` | Cache ấm sẵn; tốn DB read và phải chống ghi đè ngược version. |
| **Projection** | Cập nhật Hash/Sorted Set/materialized view | Phục vụ truy vấn nhanh; cần xử lý mọi loại event, version, xóa, rebuild và phụ thuộc chéo. |
| **Versioned key/guard** | So sánh version theo thực thể và chỉ áp dụng event hợp lệ | Ngăn một số lỗi sai thứ tự nhưng tăng độ phức tạp, phải duy trì metadata/TTL. |

Để bắt đầu, thường chọn **invalidate** với TTL hợp lý. Khi cần latency thấp hoặc nhiều view tổng hợp, chuyển sang update/projection có version và đường rebuild đầy đủ. Không được xem một phép `DEL` rời rạc là giao dịch nguyên tử với SQL DB.

## 5. Delivery at-least-once, idempotency và thứ tự sự kiện

### 5.1. “Nhận một lần” không đồng nghĩa “xử lý đúng một lần”

Giả sử consumer xử lý event v8 thành công, nhưng chết trước `XACK`. Group sẽ giao lại event đó. Nếu handler cộng tiền trực tiếp vào một số đếm, việc xử lý hai lần tạo sai số liệu. Thiết kế cần **effectively-once effects** trên dữ liệu đích dù event có thể được giao nhiều lần.

Ba khái niệm tách biệt:

- **At-most-once:** có thể mất event, không chủ động phát lại.
- **At-least-once:** cố gắng giao lại event cho đến khi được xử lý, có thể trùng; bảo đảm phụ thuộc retention, persistence, cơ chế retry và nguồn replay.
- **Exactly-once effect:** trong phạm vi tác dụng cụ thể, kết quả không thay đổi khi event lặp; thường đạt bằng idempotency key, version guard và giao dịch/atomic operation phù hợp. Không phải bảo đảm tự động xuyên SQL, Redis và mọi consumer.

Không dùng `SETNX processed:eventId` rồi thực hiện tác dụng Redis ở hai bước rời rạc mà coi như an toàn: nếu process chết sau `SETNX` nhưng trước khi cập nhật projection, lần retry bị bỏ qua và thay đổi không bao giờ được áp dụng. Với đích **chỉ ở Redis**, dùng Lua/atomic operation áp dụng **check và effect cùng lúc**. Nếu đích là SQL, dedup ledger và thay đổi projection cần nằm **cùng SQL transaction**.

### 5.2. Version theo aggregate đáng tin hơn timestamp

Ví dụ:

```text
DB product 123:
    transaction A commit version=8
    transaction B commit version=9

Stream/consumer:
    event v9 đến trước
    event v8 đến sau
```

Nếu consumer `SET` cache bằng payload v8 sau v9, bản sao bị lùi giá trị. Với dữ liệu theo một entity, ứng dụng nên phát một **version đơn điệu** tăng trong SQL transaction. Handler chỉ chấp nhận version không cũ hơn watermark/projection đã áp dụng.

Không giả định thứ tự Redis Stream ID là thứ tự commit SQL của mọi thực thể. Một SQL transaction có thể đổi nhiều entity; version theo từng aggregate không cho phép suy ra một thứ tự tổng quát cho mọi entity. Nếu nghiệp vụ cần snapshot nhất quán xuyên nhiều bản ghi, phải có protocol hoặc kiến trúc riêng.

### 5.3. Ví dụ Lua chống event cũ và cache fill cũ

Dùng hai Redis key trên **cùng hash slot** trong Redis Cluster:

```text
product:{123}:value     # JSON với version
product:{123}:minver    # watermark phiên bản cao nhất đã biết
```

Khi consumer nhận event version v8, một script có thể nâng watermark và xóa cache atomically:

```lua
-- KEYS[1]: product:{123}:value
-- KEYS[2]: product:{123}:minver
-- ARGV[1]: aggregateVersion từ event
-- ARGV[2]: TTL của watermark, milliseconds
local incoming = tonumber(ARGV[1])
local known = tonumber(redis.call('GET', KEYS[2]) or '-1')

if incoming <= known then
    return 0 -- event cũ/trùng không được lùi phiên bản
end

redis.call('SET', KEYS[2], tostring(incoming), 'PX', ARGV[2])
redis.call('DEL', KEYS[1])
return 1
```

Tất cả reader muốn fill cache cũng phải dùng **một script kiểm tra watermark và ghi dữ liệu cùng nguyên tử**:

```lua
-- KEYS[1]: product:{123}:value
-- KEYS[2]: product:{123}:minver
-- ARGV[1]: version của bản ghi đọc từ DB
-- ARGV[2]: JSON payload
-- ARGV[3]: TTL cache value (milliseconds)
-- ARGV[4]: TTL watermark (milliseconds)
local incoming = tonumber(ARGV[1])
local known = tonumber(redis.call('GET', KEYS[2]) or '-1')

if incoming < known then
    return 0 -- reader lấy bản cũ trước khi có event mới
end

redis.call('SET', KEYS[1], ARGV[2], 'PX', ARGV[3])
redis.call('SET', KEYS[2], tostring(incoming), 'PX', ARGV[4])
return 1
```

Khi event v8 đã tới và watermark là 8, reader chậm mang version 7 sẽ không được nạp lại cache. Khi reader v9 đã fill, event v8 đến trễ cũng không xóa bản v9. Mọi đường ghi vào hai key phải tuân thủ cùng giao thức.

**Giới hạn phải công bố rõ:**

1. Trước khi event v8 tới, hệ thống **vẫn có cửa sổ stale** sau DB commit. Đây không phải strong consistency.
2. Watermark hết TTL hoặc bị eviction sẽ mất rào chắn; TTL watermark phải dài hơn TTL giá trị và phù hợp độ trễ tối đa của reader, event, replay. Không có TTL hữu hạn nào bảo đảm an toàn trước độ trễ vô hạn.
3. Nếu Redis mất dữ liệu do failover/restore, phải rebuild từ SQL, không dùng watermark đã mất như chứng cứ.
4. Hai key dùng chung hash tag `{123}` để script thực thi trên một Redis Cluster slot.
5. Version phải thật sự tăng đơn điệu và duy nhất theo aggregate; so sánh số đơn giản chỉ phù hợp khi version luôn biểu diễn được chính xác trong ngữ cảnh Lua/runtime đang dùng.
6. Cache fill phải lấy version và payload từ **cùng snapshot nguồn**. Nếu nó đọc một SQL replica chậm hơn, phải xét thêm lag.

Với yêu cầu không cho phép bất kỳ stale read nào, **không** dựa riêng vào script này: cần đường đọc có consistency contract mạnh hơn, có thể truy vấn SQL primary hoặc kiểm tra version theo nguồn tin cậy trước khi trả.

## 6. Đồng bộ lại: cơ chế sửa sai độc lập với luồng event

Ngay cả với outbox và retry, vẫn có khả năng Redis cache khác DB do lỗi logic, event bị trim, consumer bug, credential sai, phiên bản schema thay đổi, failover hoặc restore snapshot cũ. Một hệ thống vững phải có **reconciliation**.

Có ba chế độ bổ trợ:

### 6.1. Đồng bộ khi đọc (read repair)

Khi cache miss, ứng dụng đọc DB rồi fill; nếu cache payload/schema lỗi, ứng dụng có thể bỏ cache và nạp lại. Với cache có version, ứng dụng có thể đối chiếu version DB khi nghiệp vụ yêu cầu hoặc khi lấy mẫu kiểm tra.

Đây là cơ chế rẻ với key thường xuyên được truy cập, nhưng **không sửa** key bị stale mà không ai đọc, và không phát hiện stale nếu chỉ GET cache rồi trả ngay mà không đối chiếu.

### 6.2. Đồng bộ theo sự kiện (event replay/catch-up)

Khi consumer restart, nó đọc lại pending qua `XPENDING`/`XAUTOCLAIM` và xử lý event mới qua `XREADGROUP`. Nếu stream đã mất lịch sử, có thể xuất lại event từ **outbox còn lưu giữ** hoặc từ nguồn CDC/broker có retention phù hợp.

Cần giữ checkpoint minh bạch:

- Checkpoint của relay: event SQL đã được publish thành công tới stream theo policy.
- Checkpoint của consumer: stream ID đã được ACK hoặc watermark theo aggregate đã áp dụng.
- Checkpoint của reconciliation: phân vùng/dải ID/phiên bản nguồn đã so sánh xong.

Không gộp các checkpoint khác nhau thành một con số “đã đồng bộ”. Nếu outbox bị xóa sau publish, event không còn trong stream và không có log CDC để replay, **chỉ còn cách dựng lại bản sao từ dữ liệu gốc**.

### 6.3. Đối soát định kỳ (anti-entropy)

Một job độc lập quét phạm vi sản phẩm theo **partition/keyset pagination**, lấy version và dữ liệu cần kiểm chứng từ SQL rồi so với Redis:

```text
for batch in sql.scanByPrimaryKey(lastId, batchSize):
    for product in batch:
        cached = redis.GET(product.cacheKey)
        if cached is missing:
            continue               # cache-aside cho phép miss
        if cached.schema_invalid or cached.version != product.version:
            redis.DEL(product.cacheKey)    # hoặc refresh có version guard
            recordDrift(product.id, cached.version, product.version)
    saveReconciliationCheckpoint(batch.lastId)
```

Đây là pseudocode: trong môi trường thật phải xử lý ID đã xóa, scope tenant, các key phụ thuộc như danh sách/ranking, giới hạn QPS và thay đổi đồng thời lúc đang quét. Nếu một bản ghi được ghi trong khi job đọc, so sánh đơn lẻ không tạo snapshot toàn DB; có thể recheck hoặc chạy vòng sau.

Một phương án thường hiệu quả là **invalidate sai lệch** rồi để reader refill từ SQL, giảm việc job phải ghi lại JSON có nguy cơ cũ. Với Redis dùng làm projection dài hạn (Sorted Set/Hash), cần có bộ **rebuild** đầy đủ, không thể chỉ dựa vào miss khi đọc.

**Bản ghi bị xóa:** nếu DB không còn product, job phải biết xóa cache tương ứng. Quét riêng DB không thấy bản ghi đã xóa sẽ không liệt kê được ID cần xóa. Dùng tombstone/delete event, nhật ký xóa hoặc liệt kê key Redis theo namespace trong một quy trình quản trị an toàn. Tránh `KEYS *` trên production; nếu cần duyệt key, dùng `SCAN` có giới hạn và hiểu rằng nó không cung cấp snapshot nhất quán.

### 6.4. Full rebuild sau mất mát lớn

Khi Redis được restore từ snapshot cũ hoặc projection sai hàng loạt:

1. Xác định nguồn sự thật, tập entity/projection bị ảnh hưởng và thời điểm/offset đáng tin cậy.
2. Nếu cache chỉ để tăng tốc, có thể xóa namespace liên quan theo kế hoạch và chấp nhận **cold cache**; bảo vệ DB bằng rate limiting/prewarm.
3. Nếu là materialized view, xây dựng **bản mới** từ snapshot SQL có checkpoint, ví dụ prefix/version mới, trong khi view cũ vẫn phục vụ theo SLO.
4. Tiếp tục bắt sự kiện từ mốc snapshot, replay và xử lý version cho đến khi độ trễ về ngưỡng.
5. Chuyển traffic/namespace sang bản mới bằng thao tác điều phối phù hợp; xác minh số lượng, checksum/version và sample nghiệp vụ.
6. Giữ quyền rollback theo thời gian quy định và dọn bản cũ sau khi đã xác minh.

Không coi một phép so sánh số key Redis với số row SQL là đủ: cache-aside chỉ lưu key được truy cập, key hết hạn/eviction là bình thường, projection có thể gộp nhiều bản ghi hoặc tạo nhiều key cho một entity.

### 6.5. Chọn chiến lược tùy loại dữ liệu Redis

| Bản sao | Khi có event | Khi cần đồng bộ lại |
| --- | --- | --- |
| String/Hash cache sản phẩm | `DEL` key hoặc refresh có version guard | Read repair; đối soát version, xóa cache lệch |
| Set danh sách ID theo danh mục | Cập nhật membership hoặc invalidate danh sách | Tính lại membership từ SQL; xác minh thêm quyền/tenant |
| Sorted Set xếp hạng | `ZADD`/`ZREM` có kiểm soát thứ tự/version | Rebuild ranking từ nguồn và so sánh score/top-N |
| Redis Streams của luồng sự kiện | Consumer ACK đúng; retry pending | Replay từ outbox/CDC còn lưu; tránh trim mất lịch sử |
| Counter dùng cho quyết định nghiệp vụ | Chỉ nếu có giao thức cập nhật nhất quán | Recompute từ nguồn giao dịch; không cộng lại event trùng |
| TTL cache ngắn hạn | Invalidate khi dữ liệu đổi | Chờ expiry có thể được chấp nhận nếu SLO cho phép |

## 7. Thiết kế vòng đời cho từng tình huống lỗi

```mermaid
flowchart TD
  A["SQL COMMIT + outbox"] --> B{"Relay publish thành công?"}
  B -->|Không| C["Lưu retry/lease, cảnh báo backlog"]
  C --> B
  B -->|Có| D["Redis Stream"]
  D --> E{"Consumer apply thành công?"}
  E -->|Không| F["Pending / retry / DLQ"]
  F --> E
  E -->|Có| G["XACK và ghi metric"]
  G --> H["Đối soát định kỳ với SQL"]
  H --> I{"Phát hiện lệch?"}
  I -->|Có| J["Invalidate / refresh / rebuild"]
  I -->|Không| K["Tiếp tục giám sát"]
```

| Tình huống | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| SQL commit xong, relay downtime | Service ngừng, credential hết hạn | Outbox lưu event; tiếp tục polling/CDC khi hồi phục. |
| Relay publish trùng | XADD xong nhưng chưa kịp mark PUBLISHED | Cùng `eventId`, consumer dedup/version guard. |
| Consumer chết trước XACK | Pending tồn đọng | `XPENDING`/`XAUTOCLAIM`; idempotent apply. |
| Event v9 đến trước v8 | Multiple relay/partition/retry | Version theo aggregate, không ghi lùi projection. |
| Redis failover hoặc mất AOF gần nhất | Message/cache có thể biến mất | Dựa nguồn outbox giữ lại, replay/reconciliation/rebuild. |
| Schema event mới | Consumer cũ không parse được | Schema version, backward-compatible rollout, DLQ và sửa. |
| DB replica đọc bị lag | Refresh lấy dữ liệu cũ | Đọc SQL primary hoặc cơ chế kiểm tra version/lag phù hợp. |
| Cache stale do reader fill trễ | Race quanh invalidate | TTL + watermark/version guard hoặc đường đọc mạnh hơn. |
| Consumer không xử lý được event “poison” | Format lạ, dữ liệu bất hợp lệ | Retry có giới hạn, DLQ bền vững, cảnh báo và sửa lỗi gốc. |
| Outbox tăng mãi | Relay hỏng hoặc không có retention | Theo dõi backlog, lên kế hoạch partition/archive sau khi xác nhận replay horizon. |

Một retry không có giới hạn có thể tạo vòng lặp tốn CPU và làm nghẽn các event sau. Dùng backoff, phân loại lỗi tạm thời/lỗi dữ liệu, dead-letter và xử lý thao tác bổ sung dựa trên SLO.

## 8. Các chỉ số để biết bản sao đã hội tụ

“Consumer đang chạy” chưa đủ để chứng minh dữ liệu đúng. Nên đo tối thiểu:

| Metric | Diễn giải | Khi bất thường |
| --- | --- | --- |
| `outbox_pending_count` | Số event NEW/RETRY/CLAIMED chưa publish | Relay chậm, lease hỏng hoặc Redis lỗi. |
| `outbox_oldest_age_seconds` | Tuổi event chưa được phát lâu nhất | Nguy cơ vượt SLO propagation lag. |
| `relay_publish_errors_total` | Lỗi XADD/transport | Network/auth/Redis state. |
| `stream_group_pending` | Message đã giao nhưng chưa XACK | Consumer chậm/chết, event lỗi. |
| `stream_oldest_pending_age` | Pending quá lâu | Cần reclaim/DLQ. |
| `event_duplicate_total` | Event lặp đã được dedup | Theo dõi retry; tăng nhẹ có thể bình thường sau failover. |
| `event_out_of_order_total` | Event version thấp hơn watermark | Dispatcher/consumer lệch thứ tự. |
| `apply_latency_seconds` | Độ trễ commit → apply | Tính từ dấu thời gian đáng tin cậy, lưu ý clock skew. |
| `reconciliation_drift_count` | Số key/projection bị phát hiện sai | Có lỗ hổng event/logic hoặc restore cũ. |
| `reconciliation_last_success` | Lần đối soát thành công gần nhất | Đối soát ngừng hoặc quá thời gian. |
| `cache_stale_read_total` | Các lần quan sát bản sao không đúng | Vi phạm hợp đồng consistency. |

Nếu SLO yêu cầu 99,9% thay đổi sản phẩm phản ánh trong 5 giây, phải có cách **đo thực tế** từ DB commit tới lúc projection đã áp dụng. `XADD` latency chỉ đo relay, `XACK` chỉ đo consumer đã xử lý theo logic của nó; với cache-aside invalidation, phản ánh vào API còn phụ thuộc reader fill/version.

Có thể đo **canary**: thay đổi một bản ghi thử nghiệm với request ID, quan sát version DB và cache qua API thật, ghi lại thời gian hội tụ. Không lạm dụng canary để thay thế việc đối soát mẫu rộng và kiểm tra logic với nhiều loại entity.

Các ngưỡng cụ thể cần được chọn theo tải và yêu cầu nghiệp vụ, ví dụ cảnh báo nếu event già nhất vượt 30 giây, pending không giảm 5 phút, hoặc tỷ lệ lệch trong mẫu 0,1% vượt baseline. Đây chỉ là **ví dụ**, không phải ngưỡng mặc định của Redis.

## 9. Ví dụ luồng Java Spring: ghi outbox trong một transaction

Pseudo-implementation dùng Spring Boot/Spring JDBC; `DataSourceTransactionManager` áp dụng cùng nguồn SQL cho update và insert outbox:

```java
import java.util.UUID;
import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductWriteService {
    private final JdbcTemplate jdbc;

    public ProductWriteService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public long changePrice(long productId, long newPriceVnd) {
        Long version;
        try {
            version = jdbc.queryForObject(
                """
                UPDATE products
                SET price_vnd = ?, version = version + 1, updated_at = now()
                WHERE id = ?
                RETURNING version
                """,
                Long.class, newPriceVnd, productId
            );
        } catch (EmptyResultDataAccessException notFound) {
            throw new IllegalArgumentException("Product does not exist", notFound);
        }

        UUID eventId = UUID.randomUUID();
        String payload = "{\"productId\":" + productId
            + ",\"priceVnd\":" + newPriceVnd
            + ",\"version\":" + version + "}";

        jdbc.update(
            """
            INSERT INTO outbox_events (
                event_id, aggregate_type, aggregate_id, aggregate_version,
                event_type, schema_version, payload
            ) VALUES (?, 'product', ?, ?, 'ProductPriceChanged', 1,
                      CAST(? AS jsonb))
            """,
            eventId, productId, version, payload
        );

        return version;
    }
}
```

**Lưu ý với ví dụ:** Điều kiện `@Transactional` chỉ thực sự phát huy khi được gọi qua Spring proxy, transaction manager phù hợp và cả hai lệnh cùng SQL data source. Mã minh họa chưa kiểm tra giá âm, độ lớn tiền tệ, quyền người gọi, schema event, SQL row count và idempotent request; đây là trách nhiệm của ứng dụng thật.

Không gọi `XADD` trực tiếp bên trong transaction rồi giả định sẽ rollback cùng DB. Relay độc lập lấy các dòng outbox đã commit theo cơ chế claim/CDC ở mục 3.

### 9.1. Phác thảo consumer logic

```java
void handle(ProductChangedEvent event, String streamId) {
    try {
        // Nhận event nhiều lần là bình thường.
        // applyVersionedInvalidation thực hiện check+DEL nguyên tử
        // trong Redis, sử dụng cùng key/hash slot cho value và watermark.
        applyVersionedInvalidation(
            event.productId(),
            event.aggregateVersion()
        );

        redis.xack("product:change-events",
                   "cache-projectors", streamId);
    } catch (RetryableException ex) {
        // Không XACK; retry theo backoff/reclaim.
        metrics.increment("consumer.retryable_error");
    } catch (InvalidSchemaException ex) {
        // Lưu sang DLQ bền vững với eventId và nguyên nhân,
        // sau đó ACK theo chính sách vận hành.
        deadLetterDurably(event, streamId, ex);
        redis.xack("product:change-events",
                   "cache-projectors", streamId);
    }
}
```

Đây là **pseudocode Java về điều phối**, không phải API chính xác cho mọi phiên bản Lettuce/Jedis/Spring Data Redis. Trong bản triển khai thật phải xử lý trạng thái không rõ sau timeout: có thể invalidate đã áp dụng nhưng `XACK` thất bại; retry phải an toàn. Cần xác định cách xử lý khi Redis mất kết nối trước khi DLQ/ACK hoàn tất và tránh khối lệnh lỗi làm nghẽn cả partition.

## 10. Thực hành: phát sự kiện và tự phục hồi sau lỗi

**Bối cảnh:** PostgreSQL lưu sản phẩm 123 v7. Redis cache lưu v7 với TTL 300 giây. Ứng dụng Java cập nhật giá lên v8, ghi event trong SQL outbox; relay publish vào Redis Stream; consumer invalidate hoặc làm mới cache. Các bước được làm trên staging, không ngắt các service production.

### Phần A — Luồng bình thường

1. Chuẩn bị schema `products`, `outbox_events` và một sản phẩm mẫu. Ghi baseline cache, DB và các chỉ số relay/consumer.
2. Chạy một request cập nhật giá. Kiểm tra **cùng transaction SQL** đã tăng version v7 → v8 và tạo đúng một outbox event.
3. Đợi relay publish `XADD`, quan sát Stream ID; xác minh consumer đã xử lý đúng event ID và `XACK` sau xử lý.
4. Kiểm tra Redis key đã bị invalidate hoặc có payload version v8 theo chiến lược. Gửi request đọc API, ghi lại thời gian từ commit tới lúc thấy v8.

### Phần B — Tiêm lỗi

5. **Tắt relay** trước khi cập nhật v9. Chứng minh DB và outbox vẫn commit, Redis chưa đổi; bật relay lại và đo thời gian catch-up.
6. Để relay publish v9 rồi **ngắt trước khi mark `PUBLISHED`**. Cho relay phát lại và chứng minh consumer idempotent.
7. Ngắt consumer sau khi apply v9 nhưng **trước `XACK`**. Dùng `XPENDING`/`XAUTOCLAIM` trong môi trường thử nghiệm và kiểm tra replay không tạo sai lệch.
8. Đưa event v11 tới trước v10. Đối chiếu version guard: bản sao cuối không được lùi về v10.
9. Giữ một reader sau khi nó đọc DB v11, sau đó commit v12 và invalidate, rồi thả reader để fill. Kiểm tra stale repopulation và cách watermark từ mục 5 có thể chặn khi event v12 đã được áp dụng.
10. Giả lập mất stream nhưng **giữ outbox**; kiểm tra replay từ nguồn đã lưu, hoặc chạy reconciliation DB–Redis. Thực hành không cần xóa dữ liệu production.
11. Thực hiện đối soát một dải ID và lưu bằng chứng số key sai, cách sửa và số liệu sau sửa.

### Phần C — Bảng bằng chứng

| Mốc | DB version | Outbox status | Stream / PEL | Cache version | Kết luận |
| --- | --- | --- | --- | --- | --- |
| T0: baseline | 7 | — | Không có event mới | 7 | Khởi đầu |
| T1: commit | 8 | NEW | Chưa publish | 7 | Stale tạm thời |
| T2: relay | 8 | PUBLISHED | Entry v8 | 7 | Đang chờ consumer |
| T3: consumer ACK | 8 | PUBLISHED | Đã ACK | Miss hoặc 8 | Đã áp dụng |
| T4: API read | 8 | PUBLISHED | Ổn định | 8 | Đã hội tụ |

Giá trị trong bảng là ví dụ. Số liệu thực phải lấy từ log có trace ID, SQL query, Redis command output và metric.

**Tiêu chí đạt:** update và event atomically commit trong SQL; relay retry sau restart; consumer xử lý event lặp/sai thứ tự an toàn; pending không bị bỏ quên; có cách replay hoặc đối soát khi mất lịch sử stream; chỉ số propagation lag và drift được đo; có tài liệu hướng dẫn rebuild/cold-cache và giới hạn nhất quán được công bố.

### Câu hỏi tự kiểm tra

1. Vì sao trình tự `UPDATE DB; COMMIT; XADD` vẫn có thể làm mất sự kiện?
2. Ghi event vào SQL outbox trong cùng transaction giải quyết phần nào và **chưa** giải quyết phần nào?
3. Khi `XADD` đã thành công nhưng relay chưa đánh dấu `PUBLISHED`, lần chạy lại phải xử lý ra sao?
4. Vì sao consumer phải idempotent dù Redis Streams có PEL và `XACK`?
5. `XREADGROUP ... >` có tự xử lý pending cũ sau khi worker chết không?
6. Khi nào timestamp sự kiện không thể dùng làm thứ tự thay thế `aggregateVersion`?
7. Vì sao chỉ giữ event trong Redis Streams có thể chưa đủ để khôi phục sau mất AOF/trim?
8. Một Redis cache key đã bị xóa sau event mới; reader cũ có thể fill lại giá trị cũ bằng cách nào?
9. Read repair, event replay, periodic reconciliation và full rebuild khác nhau ở mục tiêu nào?
10. Hệ thống có 0 pending event nhưng cache vẫn sai có thể xảy ra không? Bạn sẽ phát hiện bằng metric nào?
11. Nếu SQL đã xóa sản phẩm, job chỉ quét bảng `products` có tìm được mọi cache key cần xóa không?
12. Outbox đánh dấu `PUBLISHED` có chứng minh API cuối đã phản ánh thay đổi không?

## Tài liệu tham khảo

- [Redis — Streams](https://redis.io/docs/latest/develop/data-types/streams/): mô hình dữ liệu Stream và consumer group.
- [Redis — XADD](https://redis.io/docs/latest/commands/xadd/): thêm entry vào stream.
- [Redis — XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/): lấy entry theo consumer group và pending.
- [Redis — XACK](https://redis.io/docs/latest/commands/xack/): xác nhận đã xử lý.
- [Redis — XPENDING](https://redis.io/docs/latest/commands/xpending/) và [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/): quan sát và nhận lại pending.
- [Redis — Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB/AOF và những giới hạn cần tính khi lưu sự kiện.
- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html): kiến trúc CDC với outbox.
- [PostgreSQL — SELECT](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` khi claim công việc.
- [Spring Framework — Declarative transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): giao dịch SQL trong ứng dụng Java.
