# Dùng dấu xóa để ngăn dữ liệu đã xóa xuất hiện trở lại

> **Chương:** Nhất quán dữ liệu  
> **Module:** `DATA_CACHING`

## 1. Xóa ở nguồn rồi xóa cache: tại sao dữ liệu vẫn xuất hiện trở lại?

Một API sản phẩm dùng database làm **nguồn có thẩm quyền**, Redis làm cache dùng chung và Caffeine làm cache local tại mỗi instance Spring Boot. Sản phẩm `P42` từng tồn tại với phiên bản `v7`. Người quản trị xóa sản phẩm, database xác nhận thao tác xóa ở phiên bản `v8`. Vài mili giây sau, một request khác vẫn trả lại thông tin `P42` như thể sản phẩm còn tồn tại.

Một kịch bản thường gặp:

```text
T1  Request A: Redis miss; bắt đầu đọc DB/replica và nhận P42 v7
T2  Request B: DELETE P42; DB commit trạng thái đã xóa ở v8
T3  Request B: DEL cache key P42 thành công
T4  Request A: xử lý chậm, ghi lại P42 v7 vào Redis
T5  Request C: Redis hit v7 → sản phẩm đã xóa xuất hiện trở lại
```

Đây là **resurrection (tái xuất hiện dữ liệu đã xóa)**. Nó có thể xảy ra dù lệnh `DEL` đã thành công: một tác vụ cũ hoàn tất muộn và **nạp lại giá trị đã bị xóa**. Các tình huống tương tự xuất hiện khi event cập nhật v7 được xử lý sau event xóa v8, một read replica còn chậm hoặc một JVM Caffeine bỏ lỡ invalidation.

**Dấu xóa (tombstone)** là một bản ghi trạng thái cho biết **đối tượng đã bị xóa tại một phiên bản xác định**, thay vì chỉ để key biến mất. Bản tombstone giúp hệ thống nhận ra một thao tác nạp/cập nhật cũ và từ chối cho nó phục hồi dữ liệu trước khi bị xóa.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng bằng cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis và Spring Cache. Tombstone là một công cụ phục vụ **tính nhất quán của thao tác xóa**; nó không thay thế các chính sách TTL, capacity, phân quyền hay giao dịch tại nguồn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **cache miss**, **negative cache** và **tombstone** có ý nghĩa khác nhau.
2. Mô tả race giữa delete, loader, out-of-order event và replica lag dẫn tới resurrection.
3. Xây dựng mô hình `LIVE(version)` / `DELETED(version)` với **version tăng đơn điệu**.
4. Dùng **so sánh và ghi nguyên tử** để từ chối một bản cập nhật cũ hơn tombstone.
5. Chọn retention/TTL của tombstone trên cơ sở độ trễ tối đa, đồng thời nhận biết giới hạn của TTL.
6. Áp dụng mô hình với Redis, Caffeine và Spring Cache; kiểm tra toàn bộ đường đọc nhiều instance.
7. Đo và kiểm thử khả năng ngăn dữ liệu đã xóa xuất hiện lại trong cả trường hợp lỗi.

## 2. Định nghĩa: tombstone không chỉ là một key bị xóa

Một tombstone thường lưu **định danh, trạng thái đã xóa, phiên bản hoặc thứ tự logic của thao tác** và metadata phục vụ đồng bộ. Nó có thể tồn tại ở nhiều nơi với vai trò khác nhau:

| Nơi lưu | Vai trò của tombstone | Điều cần chú ý |
| --- | --- | --- |
| **Database nguồn / deletion registry** | Ghi lại sự kiện hoặc trạng thái xóa bền vững, giữ thứ tự phiên bản của aggregate | Nếu hard-delete row, phải còn cách xác minh version hoặc lịch sử xóa |
| **Redis / cache dùng chung** | Ngăn giá trị cũ được ghi lại khi tombstone còn tồn tại và mọi writer tuân thủ version guard | Key có thể hết TTL hoặc bị eviction, làm mất hàng rào ngăn ghi cũ |
| **Caffeine L1 mỗi JVM** | Cho instance biết key đã xóa, tránh tiếp tục trả bản local cũ | Tombstone tại JVM A không tự chuyển sang JVM B |
| **Outbox/event stream** | Truyền sự kiện xóa, hỗ trợ retry/replay sau lỗi | Trình tự nhận event không nhất thiết bằng trình tự commit |

Tombstone **không phải nội dung sản phẩm bị xóa**. Một thiết kế gọn chỉ lưu trạng thái và version, tránh tiếp tục lưu payload chứa thông tin cá nhân hoặc bí mật sau khi xóa. Yêu cầu xóa dữ liệu theo chính sách bảo mật/tuân thủ vẫn phải xử lý ở nguồn, bản sao, snapshot, backup, log và các hệ thống khác; tombstone không tự chứng minh dữ liệu nhạy cảm đã được xóa vật lý khỏi mọi nơi.

### 2.1. Ba trạng thái phải phân biệt

| Trạng thái đọc cache | Ý nghĩa | Hành vi đọc thông thường |
| --- | --- | --- |
| `LIVE(v7, payload)` | Cache có bản ghi đang tồn tại theo phiên bản đã biết | Trả payload nếu version và hợp đồng độ mới cho phép |
| `DELETED(v8)` | Cache biết đối tượng đã xóa ở phiên bản v8 | Không trả payload cũ; thường ánh xạ 404/410 theo hợp đồng API |
| `ABSENT` | Cache không lưu gì cho key | **Không biết** đối tượng chưa từng tồn tại, đã xóa hay bị eviction; phải tham khảo nguồn/loader |

Đây là khác biệt cốt lõi: **`ABSENT` không mang thông tin thứ tự**. Sau `DEL product:P42`, cache không biết liệu giá trị `v7` sắp được ghi vào có cũ hơn thao tác xóa hay không. Trong khi đó `DELETED(v8)` có thể bác bỏ `LIVE(v7)`.

### 2.2. Tombstone khác negative caching như thế nào?

**Negative caching** thường lưu “không tìm thấy” trong thời gian ngắn để tránh đọc lại một key không có trong nguồn. Nó có thể chỉ chứa `NOT_FOUND` và TTL, không có version xác định **một thao tác xóa đã được commit**.

**Tombstone có version** diễn đạt “đối tượng `P42` bị xóa ở `v8`; không cho một bản cập nhật `v7` khôi phục nó”. Nó vừa là kết quả đọc (không tồn tại) vừa là **hàng rào về thứ tự**.

Một negative cache có version và chính sách ghi có điều kiện có thể thực hiện chức năng tombstone. Điều quan trọng không phải tên gọi mà là **nguồn tạo version, cách so thứ tự và khả năng giữ dấu xóa đủ lâu**.

## 3. Vì sao chỉ dùng `DEL` hoặc TTL không đủ?

Giả sử ứng dụng triển khai cache-aside:

```text
read(id):
    cached = redis.GET(id)
    if cached exists:
        return cached

    value = database.read(id)
    redis.SET(id, value, EX=60)
    return value

delete(id):
    database.delete(id)
    redis.DEL(id)
```

Mã trên thiếu hai bảo đảm:

1. **Thứ tự thao tác:** loader có thể khởi chạy trước delete, rồi `SET` sau `DEL`.
2. **Nguồn đọc:** database read replica có thể còn thấy bản ghi cũ dù primary đã commit delete.

TTL 60 giây có thể giới hạn tuổi của bản cache sai trong một số điều kiện, nhưng không **ngăn resurrection**. Nếu loader tiếp tục đọc dữ liệu cũ và điền lại, khoảng sai lệch có thể lặp lại. TTL cũng không tự cam kết thời gian hội tụ nếu replica hoặc hàng đợi sự kiện bị trễ.

### 3.1. Một lỗi đến từ sự kiện cập nhật bị đảo thứ tự

```mermaid
sequenceDiagram
    participant DB as Database nguồn
    participant Q as Event consumer
    participant R as Redis
    DB-->>Q: UPDATE P42 v7 (event chậm)
    DB-->>Q: DELETE P42 v8 (event đến trước)
    Q->>R: DEL P42 vì DELETE v8
    Note over R: Không còn dấu version v8
    Q->>R: SET P42 v7 vì UPDATE đến muộn
    Note over R: P42 v7 xuất hiện trở lại
```

Ở đây lỗi không nằm ở Redis: consumer đã dùng **thứ tự nhận** thay cho **thứ tự commit**. Giải pháp là để bản cập nhật cũ gặp tombstone `v8` và bị chặn bởi điều kiện phiên bản.

## 4. Mô hình trạng thái có version: LIVE và DELETED

Thiết kế mỗi aggregate một **generation/version tăng đơn điệu** do nguồn có thẩm quyền quản lý:

```text
P42 v6: LIVE     (giá 90.000)
P42 v7: LIVE     (giá 100.000)
P42 v8: DELETED  (tombstone; không có payload sản phẩm)
P42 v9: LIVE     (chỉ khi nghiệp vụ chủ động cho phép tạo lại)
```

**Quy tắc nhận bản ghi tại cache:**

1. Nếu `incoming.version < stored.version` → **bỏ qua** thao tác đến muộn.
2. Nếu `incoming.version > stored.version` → có thể nhận trạng thái mới theo hợp đồng, bao gồm xóa hoặc tạo lại có chủ đích.
3. Nếu `incoming.version = stored.version` → thao tác lặp phải idempotent; tránh cho `LIVE` cùng version ghi đè `DELETED`.
4. Nếu cache đang `ABSENT` → không có hàng rào tại cache; muốn chống giá trị rất cũ phải dựa vào tombstone còn lưu hoặc kiểm tra version authoritative trước khi nhận.

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> LIVE: Nạp bản đang tồn tại v7
    ABSENT --> DELETED: Nhận dấu xóa v8
    LIVE --> LIVE: Cập nhật version mới hơn
    LIVE --> DELETED: DELETE version mới hơn
    DELETED --> DELETED: Nhận lại event cũ hoặc trùng
    DELETED --> LIVE: Tạo lại có chủ đích với version mới hơn
    LIVE --> ABSENT: Eviction / expiration / xóa không giữ dấu
    DELETED --> ABSENT: Tombstone hết retention / bị loại
```

Mô hình cho phép **tạo lại** khi có sự kiện mới thật sự mang `v9`. Nếu nghiệp vụ cấm tái sử dụng định danh sau delete, hãy quy định ở nguồn có thẩm quyền; không dựa vào tombstone cache vốn có thể hết hạn.

### 4.1. Chọn version đúng

Version có thể là số thứ tự tăng dần trên mỗi aggregate (ví dụ `v7, v8`) hoặc generation được cấp trong transaction nguồn. Cần:

- Cấp version cùng với thay đổi nghiệp vụ hoặc deletion record theo cơ chế transaction/kiểm soát concurrency.
- **Không đặt lại version về 1 khi tạo lại cùng ID**, nếu event cũ vẫn có thể lưu hành. Đây là lỗi **ABA**: cùng ID trở lại trạng thái LIVE nhưng không thể phân biệt thế hệ cũ.
- Nếu event được tạo trên nhiều dịch vụ, phải có một quy tắc thứ tự chung **trong phạm vi cần so sánh**; timestamp lấy từ đồng hồ các máy khác nhau có thể lệch.
- Đặt cả trạng thái và version trong payload cache; đừng chỉ kiểm tra TTL.
- Xác định rõ semantics của các thao tác đồng version: ưu tiên tombstone thay vì cho bản LIVE cùng version phục hồi dữ liệu.

Một `sourceVersion` thực sự tin cậy quan trọng hơn việc dùng kiểu số lớn. Version **theo từng aggregate** thường đủ; không phải mọi hệ thống cần global counter duy nhất, miễn mọi thao tác cho cùng key được so đúng thứ tự.

## 5. Luồng xóa bền vững: database tombstone và transactional outbox

Một ứng dụng chỉ gọi `DB DELETE; Redis DEL` có thể mất ý định xóa khi tiến trình chết sau DB commit. **Transactional outbox** ghi thay đổi và thông điệp xóa trong **cùng transaction nguồn**, để worker tiếp tục truyền tombstone sau khi phục hồi.

### 5.1. Bảo vệ thứ tự phiên bản trong database

Nếu dùng **soft delete**, hàng còn tồn tại với cờ `deleted` và version mới:

```sql
BEGIN;

-- Minh họa một transaction PostgreSQL trong hệ thống thử nghiệm.
UPDATE products
SET deleted = TRUE,
    version = version + 1,
    deleted_at = now()
WHERE product_id = 'P42' AND deleted = FALSE
RETURNING version;

-- Giả sử UPDATE ở trên trả version = 8; ghi outbox cùng transaction.
INSERT INTO outbox_events (
    event_id, aggregate_id, aggregate_version,
    event_type, status
) VALUES (
    'evt-delete-P42-v8', 'P42', 8,
    'PRODUCT_DELETED', 'PENDING'
);

COMMIT;
```

Đây là đoạn **minh họa ý tưởng**, chưa phải một thủ tục SQL an toàn để chạy nguyên văn trong mọi trường hợp. Logic ứng dụng phải:

1. Chỉ ghi event tương ứng khi thay đổi nguồn thực sự xảy ra và biết version được commit.
2. Xử lý delete lặp/idempotency, concurrency và uniqueness của event ID đúng cách.
3. Không dùng version giả định `8` nếu SQL thực tế trả giá trị khác.
4. Đặt truy vấn đọc thông thường loại hàng `deleted = TRUE` và trả `not found` theo hợp đồng.

Nếu cần **hard delete** xóa vật lý row, hãy giữ metadata version/deletion event ở một **deletion registry** hoặc cơ chế lịch sử phù hợp. Khi row biến mất hoàn toàn, một loader từ replica chậm có thể vẫn đọc bản cũ; không có thông tin phiên bản hiện hành để chống resurrection nếu cache tombstone cũng đã mất.

### 5.2. Outbox truyền sự kiện xóa

```mermaid
sequenceDiagram
    participant S as Write service
    participant DB as DB + Outbox
    participant W as Worker
    participant R as Redis
    participant A as Caffeine instance A
    participant B as Caffeine instance B
    S->>DB: Transaction: delete P42 v8 + outbox E8
    DB-->>S: COMMIT thành công
    W->>DB: Đọc E8 chưa xử lý
    W->>R: Ghi TOMBSTONE P42 v8 có điều kiện
    R-->>W: Đã áp dụng hoặc đã có version mới hơn
    W->>A: Invalidate / ghi tombstone L1
    W->>B: Gửi sự kiện cùng version
    Note over A,B: Cần xử lý instance offline và replay
```

Outbox giúp **không mất ý định truyền sự kiện** nếu tiến trình ghi chết sau commit. Nó **không** làm DB và Redis trở thành một transaction nguyên tử; có thể tồn tại khoảng trễ trước khi Redis nhận tombstone.

Consumer cần chịu được việc xử lý **at-least-once**:

- Event cùng `eventId` có thể nhận nhiều lần: thao tác lặp phải idempotent.
- Event UPDATE v7 đến sau DELETE v8: phải bị từ chối vì version thấp hơn.
- Worker có thể đã ghi Redis rồi chết trước khi đánh dấu event hoàn thành: retry vẫn phải an toàn.
- Instance Caffeine offline có thể bỏ lỡ Pub/Sub: cần durable replay, TTL có giới hạn hoặc kiểm tra version ở đường đọc.

**Không được coi outbox là bằng chứng mọi client đã nhìn thấy trạng thái đã xóa.** Muốn đo hội tụ phải kiểm tra từng đường đọc có thể trả dữ liệu.

## 6. Redis: ghi tombstone và chặn cập nhật cũ bằng thao tác nguyên tử

Redis là nơi lưu key/value, không tự biết thao tác xóa đã commit ở DB. Ứng dụng cần gửi **thông điệp xóa có version**, và mọi đường ghi cache phải tuân theo **một quy tắc nhận version**.

Ví dụ cấu trúc cho `product:P42` là Redis Hash:

```text
Key: product:P42
HGETALL khi còn sống:
  version = 00000000000000000007
  state   = LIVE
  payload = {...}

HGETALL sau khi xóa:
  version = 00000000000000000008
  state   = DELETED
  payload = <không có>
```

Giữ trạng thái `DELETED` **ngay tại key mà loader muốn điền lại** giúp kiểm soát cạnh tranh. Nếu tách tombstone sang key khác (`product:P42:deleted`), cần cơ chế kiểm tra/ghi nguyên tử trên hai key hoặc một thế hệ authoritative phù hợp; nếu không, hai request vẫn có thể race giữa `GET tombstone` và `SET payload`.

### 6.1. Quy tắc viết phải được thực hiện atomically

Pseudo-code:

```text
conditionalPut(key, incomingVersion, incomingState, incomingPayload):
    ATOMIC:
        existing = readStateAndVersion(key)
        if existing.version > incomingVersion:
            return IGNORED_STALE
        if existing.version == incomingVersion
            and existing.state == DELETED
            and incomingState == LIVE:
            return IGNORED_REINTRODUCTION
        write(key, incomingVersion, incomingState, incomingPayload)
        setTtlForState(key, incomingState)
        return APPLIED
```

Không dùng `HGET version` rồi `HSET payload` thành **hai lệnh độc lập** để thực hiện quy tắc: tác vụ khác có thể ghi tombstone vào giữa hai lệnh. Redis Lua script hoặc một primitive atomic tương đương là lựa chọn phù hợp.

### 6.2. Ví dụ Lua script đơn giản

Đoạn sau minh họa **một key trong một Redis instance**. Đầu vào:

- `KEYS[1]`: key Hash của sản phẩm.
- `ARGV[1]`: version dạng chuỗi **20 chữ số thập phân, đệm 0 bên trái** (ví dụ `00000000000000000008`).
- `ARGV[2]`: `LIVE` hoặc `DELETED`.
- `ARGV[3]`: payload đã tuần tự hóa; bỏ qua với `DELETED`.
- `ARGV[4]`: TTL **dương, tính bằng mili giây**, chọn theo policy của trạng thái.

```lua
local key = KEYS[1]
local incomingVersion = ARGV[1]
local incomingState = ARGV[2]
local payload = ARGV[3]
local ttlMs = tonumber(ARGV[4])

if not string.match(incomingVersion, '^%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d$')
    or (incomingState ~= 'LIVE' and incomingState ~= 'DELETED')
    or not ttlMs or ttlMs <= 0 then
    return redis.error_reply('invalid incoming envelope')
end

local storedVersion = redis.call('HGET', key, 'version')
local storedState = redis.call('HGET', key, 'state')

if storedVersion then
    if storedVersion > incomingVersion then
        return 'IGNORED_OLDER_VERSION'
    end
    if storedVersion == incomingVersion
        and storedState == 'DELETED'
        and incomingState ~= 'DELETED' then
        return 'IGNORED_TOMBSTONE_WINS'
    end
end

redis.call('HSET', key, 'version', incomingVersion, 'state', incomingState)
if incomingState == 'DELETED' then
    redis.call('HDEL', key, 'payload')
else
    redis.call('HSET', key, 'payload', payload)
end
redis.call('PEXPIRE', key, ttlMs)
return 'APPLIED'
```

**Vì sao đệm 20 chữ số?** Trong Lua tích hợp Redis ở các phiên bản thường gặp, số nguyên quá lớn có thể mất độ chính xác nếu chuyển sang number. So sánh từ điển trên **hai chuỗi chữ số cùng độ dài** giữ đúng thứ tự số không âm trong giới hạn giao thức đã định. Mọi writer phải dùng cùng định dạng và version không được quay về 0 khi tái tạo ID. Trong sản phẩm thực, cần version/protocol có validate chặt, xử lý migration, và test với Redis/phiên bản thư viện đang dùng.

Tính nguyên tử ở đây chỉ bao trùm các lệnh Redis trong script. **Nó không nguyên tử với DB commit**. Mọi writer không tuân thủ script (ví dụ một `SET` thô từ service khác) vẫn có thể ghi đè tombstone. Ngoài ra, nếu tombstone **hết TTL hoặc bị eviction**, key trở về `ABSENT` và script không còn phiên bản tham chiếu để chặn `v7` đến quá muộn.

### 6.3. Đường đọc xử lý tombstone như thế nào?

```text
readProduct(id):
    cached = redis.readEnvelope(id)

    if cached.state == DELETED:
        return NOT_FOUND    # Không trả payload; không gọi loader thông thường

    if cached.state == LIVE:
        return cached.payload theo freshness/consistency contract

    # Cache ABSENT; trạng thái thực của đối tượng chưa được biết.
    source = authoritativeRepository.readWithDeletionVersion(id)
    if source.state == DELETED:
        redis.conditionalPut(id, source.version, DELETED, empty)
        return NOT_FOUND
    if source.state == LIVE:
        redis.conditionalPut(id, source.version, LIVE, source.payload)
        return source.payload
```

Ở đường `ABSENT`, loader nên lấy version từ nguồn có thẩm quyền hoặc nguồn đã đáp ứng session/min-version. Nếu đọc từ replica trễ có thể trả lại `LIVE v7` trong khi DB chính đã xóa `v8`; tombstone còn giữ sẽ chặn việc ghi `v7`, nhưng loader **không được trả thẳng v7 cho caller** sau khi `conditionalPut` bị từ chối. Cần đọc lại trạng thái hợp lệ rồi trả đúng hợp đồng. Đây là chỗ dễ bỏ sót dù Redis đã chặn ghi cache.

### 6.4. Không được bỏ qua kết quả `IGNORED_OLDER_VERSION`

Giả sử loader đã lấy `LIVE v7`, nhưng script từ chối vì Redis đang giữ `DELETED v8`. Ứng dụng phải coi v7 là **không được phép công bố** theo hợp đồng phiên bản đã biết; không được làm:

```text
if cacheWriteWasRejected:
    return loadedV7  # SAI: response vẫn làm dữ liệu đã xóa xuất hiện
```

Thay vào đó, đọc lại tombstone/version hoặc dùng nguồn đủ mới để quyết định trả `NOT_FOUND`, có retry giới hạn và deadline. Độ đúng của **response** quan trọng không kém độ đúng của cache storage.

## 7. Caffeine: tombstone ở L1 và phạm vi đồng bộ

Caffeine là cache local trong **mỗi JVM**. Một `LoadingCache` có thể gộp việc nạp cùng key trong một instance, nhưng không biết về tombstone tại Redis hoặc JVM khác nếu ứng dụng không truyền thông tin.

Ví dụ kiểu dữ liệu cache:

```java
// Phác thảo: ProductView là kiểu dữ liệu ứng dụng.
record CachedProduct(long version, boolean deleted, ProductView value) {}
```

Nếu ứng dụng dùng `Cache<String, CachedProduct>`, có thể bảo vệ cập nhật cùng key bằng thao tác `asMap().compute`:

```java
void apply(Cache<String, CachedProduct> cache,
           String id, CachedProduct incoming) {
    cache.asMap().compute(id, (key, old) -> {
        if (old != null && old.version() > incoming.version()) {
            return old;  // Có bản mới hơn.
        }
        if (old != null && old.version() == incoming.version()
            && old.deleted() && !incoming.deleted()) {
            return old;  // Tombstone thắng khi version trùng.
        }
        return incoming;
    });
}
```

Đây là **mẫu triển khai trong một cache instance**, không phải giải pháp distributed. Code giả định phiên bản nhất quán và object không bị sửa sau khi cache. Caffeine vẫn có thể **evict/expire tombstone** theo policy chung, làm mất hàng rào cục bộ. Một instance khác có thể đang giữ `LIVE v7` trong Caffeine, dù Redis đã có `DELETED v8`.

Các lựa chọn khi có nhiều JVM:

- Phát event `DELETED v8` để cập nhật/invalidation mọi L1, và có **replay** cho instance offline nếu yêu cầu hội tụ.
- Đặt TTL L1 phù hợp với ngân sách độ mới, nhưng không coi TTL là bảo đảm strong consistency.
- Chỉ dùng L1 hit cho endpoint chấp nhận độ trễ hội tụ; với đường đọc cần thấy xóa ngay, kiểm tra version/generation tin cậy hoặc bỏ qua L1.
- Khi Caffeine eviction tombstone, loader sau đó phải kiểm tra Redis tombstone hoặc nguồn có thẩm quyền trước khi công bố bản LIVE.

**Kết luận:** tombstone nằm ở Caffeine chỉ chặn thao tác cũ trong **chính JVM** nơi nó còn tồn tại. Tombstone nằm ở Redis chỉ có tác dụng với request/loader **thực sự đi qua Redis và tuân thủ version guard**.

## 8. Spring Cache: `@CacheEvict` không tạo tombstone tự động

Annotation của Spring Cache thường được dùng như sau:

```java
@Cacheable(cacheNames = "products", key = "#id")
public ProductView getProduct(String id) {
    return repository.loadView(id);
}

@CacheEvict(cacheNames = "products", key = "#id")
public void evictProduct(String id) {
    // Cache entry được xóa theo cache manager.
}
```

`@CacheEvict` **xóa entry** theo abstraction cache, không tự lưu `DELETED(version)`. Nếu loader đã đọc `v7` và chạy sau `@CacheEvict`, nó vẫn có thể cache lại `v7`. Tương tự, `@Cacheable` trả `null`/“not found” có hành vi phụ thuộc provider và không mặc nhiên trở thành tombstone có version.

Muốn bảo vệ delete bằng tombstone trong ứng dụng Spring:

1. Định nghĩa `VersionedEnvelope` hoặc kiểu tương đương, chứa `version` và `state`.
2. Để thao tác ghi/delete commit ở nguồn theo hợp đồng transaction.
3. Phát outbox event với version và người tiêu thụ có thể replay.
4. Dùng adapter chuyên biệt thao tác cache **atomic conditional put**, thay vì chỉ gọi `Cache.put` và kỳ vọng tự so version.
5. Cho read path nhận ra tombstone và loại phản hồi LIVE cũ đã bị version guard từ chối.

Lưu ý `@Transactional` điều khiển transaction DB trong phạm vi được cấu hình; không tự làm Redis/Caffeine thành một phần commit nguyên tử. Trong chế độ Spring proxy thông thường, self-invocation có thể bỏ qua `@Cacheable`/`@CacheEvict`, dẫn đến hành vi khác dự tính.

## 9. TTL và retention của tombstone: giữ bao lâu để an toàn?

Giữ tombstone **vĩnh viễn** giúp tránh một lớp lỗi nhưng chiếm bộ nhớ, đặc biệt khi số lượng object bị xóa lớn. Giữ quá ngắn thì một event/loader cũ có thể đến **sau khi tombstone biến mất**, làm giá trị cũ xuất hiện lại.

### 9.1. Ngân sách trì hoãn cần tính

Nếu mọi nguồn trì hoãn có **giới hạn đã được bảo đảm**, retention phải lớn hơn thời gian đầu cuối lâu nhất mà một thao tác cũ còn có thể ghi cache sau khi delete commit, bao gồm cả các độ trễ cộng dồn trên cùng đường thực thi:

```text
T_retention > max_end_to_end_stale_write_delay + biên an toàn

Các đường thực thi cần xét: loader đang chạy, replica lag,
retry/replay event, thời gian instance offline và queue/network delay.
Các độ trễ nối tiếp nhau có thể cộng dồn.
```

Đây là mô hình tư duy, không phải công thức đảm bảo nếu các giá trị là trung bình hoặc p99. Chẳng hạn một worker có thể offline **không giới hạn thời gian** thì không có TTL hữu hạn nào tự chặn được mọi event cũ sau khi tombstone bị dọn.

**Nếu không thể chứng minh giới hạn trên**, cần một nguồn version/deletion registry **bền vững** để kiểm tra trước khi nhận bản cũ, hoặc chính sách giữ tombstone dài hơn và cơ chế compaction/reconciliation có chứng minh an toàn. Không nên xóa tombstone chỉ vì “đã qua hai lần TTL sản phẩm” nếu event cũ vẫn có khả năng chạy lại.

### 9.2. Vì sao tombstone cũng có thể bị eviction?

Redis `maxmemory-policy` và Caffeine `maximumSize`/`maximumWeight` có thể loại key vì thiếu dung lượng, kể cả tombstone còn TTL. Nếu một nhóm recommendation rất lớn lấn cache, tombstone của sản phẩm có thể bị đẩy ra trước hạn.

Biện pháp:

- Tách kho metadata deletion/version bền vững khỏi cache dễ bị eviction nếu yêu cầu chống resurrection nghiêm ngặt.
- Chọn ngân sách riêng cho tombstone và đo churn; không chỉ đặt TTL.
- Với Redis, biết `maxmemory`/eviction policy áp ở phạm vi instance, không phải quota tự động theo tiền tố.
- Theo dõi số tombstone bị expiration/eviction và tuổi của tombstone tại lúc bị loại.
- Sau khi cache miss mà tombstone có thể đã bị evict, đọc một nguồn version tin cậy trước khi ghi LIVE.

**Không thể dựa tuyệt đối vào một tombstone đặt trong cache có eviction để cam kết không resurrection trong mọi điều kiện.** Cơ chế an toàn cuối cùng phải có dữ liệu thứ tự không dễ biến mất và đường đọc/ghi tuân thủ nó.

### 9.3. Độ cũ và chi phí bộ nhớ của tombstone

Giả sử hệ thống có 1.000 thao tác delete/giây, tombstone trung bình chiếm khoảng 120 byte resident tính cả overhead gần đúng, và retention 24 giờ:

```text
Tombstone count ≈ 1.000 × 86.400 = 86.400.000
Resident bytes ≈ 86.400.000 × 120 = 10.368.000.000 byte
              ≈ 10,37 GB (hệ thập phân, chỉ là ước lượng)
```

Đây là ví dụ cho thấy **retention và tốc độ xóa quyết định dung lượng**, chưa tính replication/fragmentation/overhead khác. Với quy mô này, việc dùng Redis làm kho tombstone duy nhất có thể không kinh tế; có thể cần lưu metadata bền vững ở DB/LSM storage và dùng cache chỉ làm lớp tra cứu tăng tốc.

## 10. Tombstone và thao tác tạo lại cùng định danh

Một sản phẩm đã bị xóa có thể được phép tạo lại sau đó. Khi đó:

```text
v7 = LIVE (bản cũ)
v8 = DELETED
v9 = LIVE (tạo lại có chủ đích)
```

**Chính sách đúng:** chỉ `LIVE v9` được phép ghi đè `DELETED v8`; `LIVE v7` phải bị bác bỏ. Nếu đối tượng bị tạo lại nhưng hệ thống đặt version về 1, một event `DELETE v8` cũ có thể xóa sai đối tượng mới hoặc một cache không thể xác định thứ tự giữa thế hệ.

Có hai hướng:

- **Version tăng qua nhiều vòng đời ID** ở nguồn, không reset.
- **Generation/epoch tách biệt:** mỗi lần tạo lại có generation mới, các cập nhật trong cùng generation có thứ tự riêng. So sánh phải theo quy tắc nguồn có thẩm quyền, không đơn giản so timestamp.

Với ID thuộc phạm vi tenant, key nên chứa định danh đủ phạm vi như `tenantId + productId + generation` khi thích hợp. Không bỏ tenant khỏi cache key để giảm cardinality; đó có thể tạo lỗi lộ dữ liệu giữa các tenant.

## 11. Xử lý lỗi và bảo đảm nhất quán

Tombstone không đồng nghĩa tuyến tính hóa toàn hệ thống. Có thể có cửa sổ từ **DB commit delete** đến lúc **event tombstone được áp dụng trong Redis và mọi L1**. Một instance còn LIVE v7 có thể trả dữ liệu cũ trong khoảng đó.

| Yêu cầu nghiệp vụ | Chiến lược có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Danh mục cho phép chậm xóa trong một SLO xác định | Eventual consistency + tombstone version + outbox/replay + TTL có giới hạn | Đo thời gian hội tụ trên mọi tầng |
| Người vừa xóa phải ngay lập tức không thấy bản ghi | Read-your-deletes / minVersion sau delete | Gửi version xóa; read path không được trả entry cũ hơn |
| Mọi client sau delete phải không bao giờ thấy bản ghi | Đường đọc có bảo đảm mạnh từ nguồn/generation authoritative | Cache hit thuần không chứng minh guarantee; cần kiểm tra hoặc bypass |
| Dữ liệu quyền riêng tư nhạy cảm phải ẩn ngay | Không phục vụ bản không được xác minh; fail closed khi không thể bảo đảm | Quy trình purge payload ở mọi tầng và hệ thống lưu khác |
| Cache/Redis mất kết nối | Fallback tới nguồn với giới hạn concurrency và deadline | Không mặc định dùng stale LIVE cho thao tác xóa nhạy cảm |

### 11.1. Phản hồi DELETE nên nói gì?

Nếu database đã commit delete nhưng cập nhật Redis thất bại, trả “delete thất bại” như thể DB chưa đổi có thể khiến client lặp tác vụ không đúng cách. Hợp đồng API phải chỉ rõ **mốc hoàn thành nghiệp vụ** và yêu cầu đồng bộ cache:

- Với hệ thống eventual, có thể xác nhận deletion nghiệp vụ rồi xử lý đồng bộ cache qua outbox/retry, đồng thời chấp nhận cửa sổ hội tụ đã cam kết.
- Với yêu cầu ẩn ngay toàn hệ thống, phải có cơ chế bảo vệ đường đọc trong giai đoạn cache chưa cập nhật; **chỉ trả 200/204 không tạo guarantee**.
- Nếu dùng `202 Accepted`, phải thực sự có hợp đồng bất đồng bộ và cách quan sát trạng thái, không dùng 202 để che lỗi không có khả năng phục hồi.

### 11.2. Lỗi nguồn và stale data

Nếu Redis trả `DELETED v8`, request thông thường không nên tự “fallback” sang một replica cũ để phục hồi `LIVE v7`. Khi Redis không thể truy cập, đường đọc nghiêm ngặt cần kiểm tra nguồn version tin cậy; nếu không thể kiểm tra, từ chối hoặc degraded theo hợp đồng.

Với dữ liệu không nhạy cảm, stale-while-revalidate có thể được chấp nhận trước hard TTL, nhưng **tombstone là tín hiệu cấm trả giá trị của phiên bản cũ** theo mức guarantee đã cam kết. Không coi mọi lỗi cache là lý do được phép bỏ qua tombstone.

## 12. Kiểm thử đồng thời: cần chứng minh xóa không bị đảo ngược

### 12.1. Ma trận kiểm thử tối thiểu

| Trường hợp | Cách mô phỏng | Điều cần khẳng định |
| --- | --- | --- |
| Loader v7 hoàn tất sau delete v8 | Dùng latch chặn loader, commit delete rồi thả latch | `LIVE v7` không được ghi đè `DELETED v8` và không được trả ra |
| UPDATE v7 event đến sau DELETE v8 | Đảo thứ tự message | Tombstone thắng, consumer không phục hồi payload cũ |
| DELETE v8 bị xử lý lặp | Gửi cùng event nhiều lần | Idempotent; không đổi trạng thái sai |
| CREATE lại với v9 | Cho phép tái tạo ID theo nghiệp vụ | `LIVE v9` được nhận, `LIVE v7` vẫn bị bác bỏ |
| Redis tombstone hết TTL sớm | Cho TTL ngắn trong test rồi gửi event v7 muộn | Phát hiện giới hạn của TTL; có authoritative guard nếu guarantee yêu cầu |
| Cache đầy gây eviction tombstone | Tạo áp lực `maxmemory`/`maximumSize` | Không được ngầm coi tombstone còn tồn tại; read path an toàn |
| Outbox worker chết sau ghi Redis | Kill trước lúc mark event done | Replay idempotent, không mất dấu xóa |
| Caffeine L1 bỏ lỡ event | Ngắt một subscriber/JVM | Có TTL/replay/version guard đáp ứng SLO |
| Replica lag | Primary delete v8, replica còn v7 | Không nạp hoặc trả v7 sau khi biết tombstone v8 |
| Cache server timeout | Chặn Redis khi thao tác delete | Quan sát trạng thái không chắc chắn, retry/đường đọc bảo vệ |
| Delete ngay trước nhiều read hot key | Cho burst đọc đồng thời khi delete | Không cache stampede vượt tải nguồn; kết quả đúng hợp đồng |
| Xóa dữ liệu nhạy cảm | Kiểm tra tất cả tầng cache/log/backup theo chính sách | Không nhầm tombstone metadata với purge vật lý đã hoàn tất |

### 12.2. Pseudocode kiểm thử race loader–delete

```text
seed database with P42 LIVE v7
start read A:
    loadFromReplica(P42) -> capture LIVE v7
    pause before publishing to cache

delete P42 in primary -> commit DELETED v8
deliver tombstone v8 through version-guarded Redis update
resume read A -> attempts conditionalPut(LIVE v7)

assert cacheState(P42) == DELETED v8
assert readA did not return LIVE v7 after learning about rejection
assert next read returns NOT_FOUND under defined contract
```

Đoạn test cần thể hiện **cả kết quả ghi cache và kết quả trả về client**. Một phép thử chỉ kiểm tra `HGETALL product:P42` sau cùng có thể bỏ sót trường hợp loader đã trả v7 cho người dùng dù không ghi được Redis.

### 12.3. Kiểm tra giới hạn của guarantee

Ngay cả khi bài test trên PASS, nó chưa chứng minh linearizability toàn hệ thống: có thể có request đọc hit L1 cũ **trong khoảng DB đã commit nhưng event chưa tới**. Nếu yêu cầu cấm tuyệt đối, bổ sung kiểm thử gửi request ngay sau ACK của delete tới từng instance và xác minh cơ chế min-version/nguồn authoritative xử lý đúng.

## 13. Giám sát và vận hành tombstone

### 13.1. Chỉ số cần theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| `deleteCommitToInvisibleDelay` | Thời gian từ DB commit delete đến khi đường đọc không còn phục vụ bản cũ |
| `resurrectionCount` | Số lần LIVE version cũ được phát hiện/quan sát sau khi có tombstone mới hơn |
| `staleWriteRejected` | Số thao tác write cache bị version guard bác bỏ vì đến muộn |
| `tombstoneCount` và memory footprint | Dung lượng dành cho dấu xóa trong từng provider |
| `tombstoneExpired/Evicted` | Dấu xóa biến mất theo TTL hoặc áp lực memory |
| `outboxPendingAge` và retry count | Event xóa đang chậm hoặc cần xử lý lỗi |
| `sourceVersion` vs `servedVersion` | Đường đọc có trả phiên bản thấp hơn delete version không |
| L1/L2 hit, loader p95/p99, origin QPS | Chi phí hiệu năng và tải nguồn do tombstone/miss |

Với `deleteCommitToInvisibleDelay`, phải định nghĩa mẫu đo: một lần probe ở một instance không chứng minh mọi instance đã hội tụ. Có thể chạy probe qua các tuyến phục vụ, hoặc dùng metric theo version tại mỗi tầng/instance, kết hợp đối chiếu với version nguồn.

### 13.2. Khi phát hiện dữ liệu đã xóa xuất hiện lại

1. **Khoanh vùng:** key, tenant, phiên bản nguồn, version trong Redis và các JVM; ẩn payload nhạy cảm khi ghi log.
2. **Xác định lịch sự kiện:** DB commit, outbox, consumer, Redis conditionalPut, Caffeine invalidation, loader và replica lag.
3. **Đánh giá mức nghiêm trọng:** đây là dữ liệu hiển thị công khai hay là quyền, giá giao dịch, dữ liệu cá nhân?
4. **Bảo vệ read path trước:** đối với endpoint nhạy cảm, bypass cache hoặc chặn trả bản stale theo version nguồn đã biết.
5. **Khắc phục có kiểm soát:** phát lại tombstone mới nhất, khôi phục event backlog hoặc sửa writer bỏ qua version guard.
6. **Không xóa toàn bộ cache theo phản xạ:** `FLUSHALL`/flush diện rộng có thể tạo stampede làm DB quá tải và **cũng không tự ngăn loader cũ ghi lại**.
7. **Ngăn tái phát:** thêm kiểm thử interleaving, cảnh báo tombstone bị eviction và quy tắc retention/compaction có chứng minh.

**Một lỗi nhỏ nhưng thường gặp:** sau khi nhìn thấy dữ liệu đã xóa, đội vận hành tăng TTL của entry LIVE để giảm miss. Điều này có thể làm bản sai tồn tại lâu hơn; cần sửa thứ tự version và đường invalidation trước.

## 14. Checklist thiết kế

- [ ] Đã xác định nguồn có thẩm quyền cho trạng thái xóa và version.
- [ ] Đã tách `ABSENT`, `LIVE` và `DELETED` trong logic cache.
- [ ] Mỗi thao tác delete có version tăng đơn điệu; tái tạo ID không reset generation.
- [ ] Sự kiện xóa được phát từ transaction/outbox hoặc cơ chế bền vững tương đương theo yêu cầu.
- [ ] Mọi writer/loader vào cache đều dùng conditional atomic update, không có đường `SET` bypass.
- [ ] Loader bị từ chối ghi v7 **không** được vẫn trả LIVE v7.
- [ ] L1 Caffeine, L2 Redis và read replica được xem xét trong hợp đồng hội tụ.
- [ ] Tombstone retention xét max delay/replay/replica, không chỉ TTL trung bình.
- [ ] Có phương án khi tombstone bị evict, hết TTL hoặc cache lỗi.
- [ ] Có chính sách xử lý tạo lại cùng ID/version mới và xử lý event cũ.
- [ ] Đã kiểm thử delete–load race, event đảo thứ tự, retry lặp, crash và cold start.
- [ ] Có SLO về dữ liệu đã xóa không còn xuất hiện, metric và runbook.
- [ ] Không giữ payload nhạy cảm chỉ để làm tombstone; quy trình xóa dữ liệu độc lập được thực hiện.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** DB đã delete `P42 v8`, Redis `DEL` thành công, nhưng loader A vẫn đang giữ `LIVE v7` và ghi nó sau lệnh DEL. Vì sao chỉ xóa key không ngăn được resurrection?

*Gợi ý:* Key `ABSENT` không còn ghi lại phiên bản delete v8; loader v7 không có hàng rào để bị từ chối.

**Câu 2.** Sự khác biệt căn bản giữa `NOT_FOUND` negative cache không version và `DELETED v8` tombstone là gì?

*Gợi ý:* Tombstone mang thông tin thứ tự của thao tác xóa và có thể chống cập nhật v7 nếu mọi writer tuân thủ version guard.

**Câu 3.** Redis đã từ chối `conditionalPut(LIVE v7)` vì đang giữ `DELETED v8`. Ứng dụng có được trả payload v7 đã tải cho client không?

*Gợi ý:* Không đối với hợp đồng yêu cầu ngăn resurrection sau khi biết delete; phải đọc lại trạng thái mới nhất hoặc trả không tìm thấy theo hợp đồng.

**Câu 4.** Tại sao việc thực hiện `HGET version` rồi `HSET payload` bằng hai lệnh tách biệt không đủ?

*Gợi ý:* Một thao tác delete có thể xảy ra giữa hai lệnh. Cần check-and-set nguyên tử.

**Câu 5.** Tombstone `v8` có TTL 10 giây, trong khi event `LIVE v7` có thể bị retry sau 1 phút. Có thể khẳng định dữ liệu không bao giờ xuất hiện lại không?

*Gợi ý:* Không. Sau 10 giây hàng rào có thể biến mất. Cần retention lớn hơn giới hạn trễ được chứng minh hoặc registry/version tin cậy.

**Câu 6.** Redis L2 đang giữ `DELETED v8` nhưng một Caffeine L1 ở JVM B vẫn giữ `LIVE v7`. Vì sao request vẫn có thể thấy sản phẩm?

*Gợi ý:* Bản cache L1 hit không đi qua L2; cần invalidation/replay hoặc min-version/nguồn có thẩm quyền trên đường đọc.

**Câu 7.** Đối tượng được phép tạo lại cùng ID sau delete. Phiên bản mới nên là `v1` hay `v9` nếu đã có event v7/v8 trong hệ thống?

*Gợi ý:* Phải dùng version/generation mới cao hơn v8 theo quy tắc nguồn, không reset để tránh lỗi ABA.

**Câu 8.** Outbox gửi event xóa chắc chắn theo retry. Điều này đã đủ để hứa “mọi request ngay sau commit luôn trả 404” chưa?

*Gợi ý:* Chưa. Outbox tạo đường hội tụ cuối cùng, không làm DB và mọi tầng cache cập nhật nguyên tử; cần đường đọc với bảo đảm mạnh hơn nếu đó là hợp đồng.

**Câu 9.** Một tombstone bị evict trước TTL do `maxmemory`. Thành phần nào phải bảo vệ không cho một bản LIVE cũ được ghi lại?

*Gợi ý:* Nguồn version/deletion registry tin cậy hoặc cơ chế fencing vượt ra ngoài cache có eviction; không trông chờ vào key đã biến mất.

## Ghi nhớ

**Dấu xóa (tombstone)** không chỉ thông báo “không tìm thấy”; nó lưu **trạng thái đã xóa cùng phiên bản** để nhận diện và chặn một bản cập nhật cũ đến muộn. Để ngăn dữ liệu đã xóa xuất hiện trở lại, cần một version/generation tăng đơn điệu từ nguồn có thẩm quyền, **conditional check-and-set nguyên tử** cho mọi đường ghi cache, consumer chịu event trùng/đảo thứ tự và read path không trả bản stale đã bị từ chối ghi.

Trong **DATA_CACHING**, Redis có thể giữ tombstone dạng `DELETED(version)`, Caffeine có thể giữ trạng thái tương tự trong từng JVM, còn Spring Cache `@CacheEvict` chỉ xóa key chứ không tự cung cấp hàng rào version. Tombstone có TTL hoặc bị eviction có thể mất tác dụng, nên một guarantee nghiêm ngặt cần **deletion registry/version bền vững**, chính sách retention đúng phạm vi và bảo vệ toàn đường đọc, gồm replica và L1/L2. Cuối cùng, đo **resurrection, thời gian hội tụ sau delete, p95/p99, tải nguồn và bộ nhớ** để bảo đảm cache vừa nhanh, vừa không tái công bố dữ liệu đã bị xóa.
