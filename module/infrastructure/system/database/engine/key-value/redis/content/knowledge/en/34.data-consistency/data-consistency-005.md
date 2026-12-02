# Phiên bản dữ liệu và ngăn cập nhật cũ ghi đè trong Redis

Redis xử lý lệnh rất nhanh, nhưng tốc độ không giải quyết được vấn đề **thứ tự sự kiện đến đích**. Trong một hệ thống Java có nhiều instance, cache-aside, message queue, replication hoặc retry khi timeout, một bản cập nhật được tạo trước có thể đến Redis **sau** bản cập nhật mới hơn. Nếu chỉ dùng `SET` hoặc `HSET` không điều kiện, bản cũ sẽ ghi đè bản mới, khiến ứng dụng đọc sai trạng thái.

Bài học thuộc chương **Nhất quán dữ liệu** của module Redis. Các kiểu dữ liệu String, Hash, Set, Sorted Set, Streams, TTL và cơ chế giao dịch, replication, clustering đều có thể tham gia một luồng cập nhật. Trọng tâm là **gắn phiên bản cho trạng thái**, so sánh phiên bản bằng thao tác nguyên tử và xác định giới hạn bảo đảm khi dữ liệu hoặc node Redis biến mất.

Sau bài học, bạn có thể:

- Phân biệt **lost update**, sự kiện đến sai thứ tự, retry trùng lặp và dữ liệu đọc cũ.
- Chọn nguồn sinh phiên bản tăng đơn điệu theo từng đối tượng nghiệp vụ.
- Triển khai **compare-and-set theo version** trong Redis bằng Lua và gọi từ Spring Data Redis.
- Xử lý version bằng nhau, xóa có tombstone, TTL, cache miss, failover và Redis Cluster.
- Thiết kế kiểm thử cố tình đảo thứ tự cập nhật để xác nhận bản cũ không ghi đè bản mới.

## 1. Vì sao Redis cần phiên bản dữ liệu?

Giả sử database có sản phẩm `product:42`. Giá thay đổi lần lượt từ 100 → 120 → 150, tương ứng revision 7, 8, 9. Một pipeline sự kiện dùng hai consumer:

```mermaid
sequenceDiagram
    participant DB as Database
    participant Q as Event Queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant R as Redis
    DB->>Q: ProductUpdated v8, price=120
    DB->>Q: ProductUpdated v9, price=150
    Q->>C1: v8
    Q->>C2: v9
    C2->>R: HSET price=150, version=9
    Note over R: Trạng thái mới nhất: v9
    C1->>R: HSET price=120, version=8
    Note over R: Sai: v8 ghi đè v9!
```

Redis thực thi các lệnh trên **một primary theo thứ tự nó nhận được**, nhưng không tự biết sự kiện nào được tạo trước trong database. Thứ tự **lệnh đến Redis** có thể khác thứ tự **thay đổi nghiệp vụ**. Cần quy tắc:

> Chỉ một cập nhật có phiên bản **mới hơn** phiên bản đang lưu mới được thay thế trạng thái; cập nhật cũ phải bị từ chối.

Một phiên bản là con số hoặc token thể hiện **thứ tự có ý nghĩa trong một miền xác định**. Nếu hai sự kiện thuộc cùng một sản phẩm, có thể dùng số revision tăng theo sản phẩm. Nếu chúng thuộc hai sản phẩm khác nhau, việc so sánh revision giữa chúng thường không có ý nghĩa.

### 1.1. Ba hiện tượng thường bị nhầm

| Hiện tượng | Ví dụ | Điều cần xử lý |
|---|---|---|
| **Lost update** | Hai request cùng đọc revision 4, lần lượt sửa và ghi đè nhau tại database. | **Optimistic locking tại nguồn ghi**: chỉ commit nếu revision mong đợi vẫn đúng. |
| **Out-of-order update** | Event v6 đến Redis sau event v7. | **Version guard tại Redis**: bỏ qua v6. |
| **Duplicate/retry** | Event v7 xử lý thành công nhưng ACK mất; broker giao lại v7. | **Idempotency**: cùng version và cùng nội dung không tạo thay đổi lần nữa. |
| **Stale read** | Redis vẫn còn v6 trong khi database đã commit v7 nhưng event chưa được xử lý. | TTL, độ trễ event, đối chiếu version hoặc đọc nguồn dữ liệu có độ nhất quán cần thiết. |

Chặn stale write tại Redis **không tự ngăn lost update tại database**, và cũng không bảo đảm mọi lần đọc đều nhận bản mới nhất ngay sau khi database commit.

## 2. Quy tắc phiên bản cần định nghĩa trước khi viết code

Đối với từng aggregate, ví dụ mỗi sản phẩm hoặc mỗi giỏ hàng, đặt invariant:

```text
incoming.version > stored.version
    → chấp nhận trạng thái mới

incoming.version < stored.version
    → từ chối: bản cập nhật cũ

incoming.version == stored.version và nội dung + thao tác giống nhau
    → duplicate hợp lệ, không thay đổi TTL/trạng thái

incoming.version == stored.version nhưng nội dung hoặc thao tác khác nhau
    → xung đột: dữ liệu hoặc nguồn sinh phiên bản có lỗi
```

**Điều kiện so sánh phiên bản và ghi trạng thái phải nguyên tử.** Nếu Java gọi `HGET version` rồi sau đó `HSET` riêng biệt, hai request vẫn có thể chen vào giữa:

```text
A đọc version=10
B đọc version=10
B ghi version=12, state=B
A ghi version=11, state=A    ← dữ liệu đã đi lùi!
```

Các primitive có thể dùng là **Lua script**, **Redis Functions** hoặc transaction `WATCH`/`MULTI`/`EXEC` có xử lý retry khi tranh chấp. Các lệnh riêng biệt, ngay cả được đưa vào pipeline, **không tạo được compare-and-set nguyên tử**.

### 2.1. Nguồn sinh phiên bản phải là nguồn đáng tin cậy

Các lựa chọn:

| Nguồn version | Khi nào phù hợp | Lưu ý |
|---|---|---|
| **Revision tăng tại database** (theo aggregate) | Database là nguồn dữ liệu nghiệp vụ chính. | Thường dễ hiểu và đủ mạnh, miễn mỗi commit cập nhật revision đúng cách. |
| **Sequence/LSN/offset do nguồn sự kiện bảo đảm thứ tự** | CDC hoặc một log có hợp đồng thứ tự rõ ràng. | Phải xác định phạm vi so sánh: mỗi aggregate, partition hay stream. Không so sánh tùy ý offset của hai partition. |
| **Fencing token cấp phát bởi một thành phần điều phối bền vững** | Cần chặn writer cũ sau khi mất quyền sở hữu lock/lease. | Nơi thực thi ghi phải kiểm tra token; token chỉ có giá trị nếu tăng đơn điệu và không bị rollback. |
| **Timestamp** | Chỉ khi có hợp đồng thứ tự và cơ chế xử lý trùng/clock skew rõ ràng. | Đồng hồ lệch, độ phân giải không đủ, timestamp trùng; không nên coi `System.currentTimeMillis()` trên nhiều máy là revision. |
| **UUID ngẫu nhiên** | Định danh duy nhất request/event. | Hữu ích để khử trùng lặp nhưng không tự cho biết event nào mới hơn. |

Ví dụ **PostgreSQL** với optimistic locking. Ứng dụng đã đọc revision 12 và muốn sửa sản phẩm:

```sql
UPDATE products
SET price = 150,
    revision = revision + 1
WHERE id = 42
  AND revision = 12
RETURNING revision;
```

Nếu có một row trả về với revision 13, cập nhật đã được chấp nhận. Nếu không có row, request đang dùng revision cũ: ứng dụng cần trả conflict hoặc đọc lại rồi áp dụng quy tắc nghiệp vụ, **không tự ghi đè**. Khi phát sự kiện đồng bộ Redis, nên ghi vào **outbox trong cùng transaction database** với thay đổi sản phẩm, sau đó consumer lấy sự kiện đưa vào Redis. Việc ghi outbox cùng commit giúp tránh khoảng trống “database commit rồi process chết trước khi publish”.

Sự kiện có thể mang:

```json
{
  "eventId": "0ab3e4f0-0bea-48f1-8186-d63d98428ddd",
  "productId": 42,
  "revision": 13,
  "operation": "PUT",
  "payload": "{\"id\":42,\"price\":150}"
}
```

`eventId` dành cho theo dõi/khử trùng lặp; `revision` quyết định **mới hay cũ**. Mỗi lần thay đổi có ý nghĩa của cùng `productId` phải có revision cao hơn lần trước. Nếu hai writer cùng tạo revision 13 với payload khác nhau, đây là lỗi hợp đồng nguồn ghi, không phải tình huống Redis nên tùy tiện chọn một bên.

## 3. Mô hình lưu version cùng dữ liệu trong Redis

Với cache của sản phẩm 42, dùng **một Hash**:

| Key | Field | Value |
|---|---|---|
| `product:cache:{42}` | `version` | `13` |
| `product:cache:{42}` | `operation` | `PUT` |
| `product:cache:{42}` | `payload` | `{"id":42,"price":150}` |

Khi xóa, **không xóa Hash ngay**: có thể lưu một **tombstone**:

| Key | Field | Value |
|---|---|---|
| `product:cache:{42}` | `version` | `14` |
| `product:cache:{42}` | `operation` | `DELETE` |
| `product:cache:{42}` | `payload` | chuỗi rỗng |

Tombstone nói rằng sản phẩm đã bị xóa ở revision 14. Nếu sự kiện `PUT revision=13` đến muộn, version guard sẽ từ chối và sản phẩm không bị “hồi sinh”. Nếu chỉ dùng `DEL`, version biến mất cùng giá trị; một sự kiện cũ đến sau sẽ nhìn thấy key rỗng và có thể tạo lại giá trị đã xóa.

Chọn `product:cache:{42}` làm key giúp giữ cả trạng thái và version trong một Redis key. Trong Redis Cluster, một script chỉ sửa key này sẽ thực thi trên node sở hữu slot tương ứng, không cần giao dịch qua các shard. Hash tag `{42}` hữu ích nếu về sau có thêm key liên quan cần cùng slot, nhưng không tự làm cho nhiều key trở thành atomic.

### 3.1. Không trộn nhiều writer với các quy tắc khác nhau

Nếu consumer dùng version guard nhưng một API khác vẫn chạy:

```redis
HSET product:cache:{42} version 3 payload "{\"price\":100}"
```

thì API đó **bỏ qua bảo vệ phiên bản**. Tất cả đường ghi cùng một cache key phải tuân thủ **cùng một giao thức** hoặc được thiết kế tách vùng key. Bao gồm job làm nóng cache, refill khi cache miss, logic cập nhật sau khi ghi database, consumer và script bảo trì.

Người đọc cũng cần thống nhất ngữ nghĩa: `operation=DELETE` là **không có sản phẩm**, không phải payload rỗng; thiếu toàn bộ key có thể là **cache miss**, chứ không chứng minh database không còn bản ghi.

## 4. Cập nhật có điều kiện bằng Lua: kiểm tra và ghi trong một bước

Redis thực thi một Lua script như **một thao tác nguyên tử trên node thực hiện script**: không có lệnh khác chen vào giữa các lệnh Redis do script gọi. Ví dụ dưới đây hỗ trợ `PUT` và `DELETE`, với version là **số nguyên dương không vượt quá 2^53 − 1** để có thể so sánh chính xác bằng số Lua.

Tham số:

```text
KEYS[1]  = product:cache:{42}
ARGV[1]  = incoming version, dạng chuỗi số nguyên dương
ARGV[2]  = payload chuỗi (rỗng nếu DELETE)
ARGV[3]  = operation: PUT hoặc DELETE
ARGV[4]  = TTL bằng mili giây, số nguyên dương
```

Script `apply-version.lua` (được minh họa để nhúng vào Java ở phần sau):

```lua
local key = KEYS[1]
local versionRaw = ARGV[1]
local payload = ARGV[2]
local operation = ARGV[3]
local ttlRaw = ARGV[4]

local incoming = tonumber(versionRaw)
local ttlMs = tonumber(ttlRaw)
local maxExact = 9007199254740991 -- 2^53 - 1

if not incoming or incoming <= 0 or incoming > maxExact
   or incoming % 1 ~= 0 then
    return redis.error_reply("INVALID_VERSION")
end
if not ttlMs or ttlMs <= 0 or ttlMs > maxExact
   or ttlMs % 1 ~= 0 then
    return redis.error_reply("INVALID_TTL")
end
if operation ~= "PUT" and operation ~= "DELETE" then
    return redis.error_reply("INVALID_OPERATION")
end
if operation == "DELETE" and payload ~= "" then
    return redis.error_reply("INVALID_DELETE_PAYLOAD")
end

local currentRaw = redis.call("HGET", key, "version")
if currentRaw then
    local current = tonumber(currentRaw)
    if not current then
        return redis.error_reply("INVALID_STORED_VERSION")
    end
    if incoming < current then
        return -1  -- STALE: bản cũ, bỏ qua
    end
    if incoming == current then
        local currentOperation = redis.call("HGET", key, "operation")
        local currentPayload = redis.call("HGET", key, "payload")
        if currentOperation == operation and currentPayload == payload then
            return 0  -- DUPLICATE: không đổi dữ liệu và TTL
        end
        return -2     -- CONFLICT: cùng version, nội dung khác
    end
end

redis.call("HSET", key,
    "version", versionRaw,
    "operation", operation,
    "payload", payload)
redis.call("PEXPIRE", key, ttlMs)
return 1  -- APPLIED
```

Mã trả về có ý nghĩa:

| Kết quả | Ý nghĩa | Consumer nên làm gì? |
|---|---|---|
| `1` | Áp dụng version mới. | ACK sự kiện; ghi metric cập nhật thành công. |
| `0` | Trùng đúng version và payload/operation. | ACK an toàn; không gia hạn TTL chỉ vì event được gửi lại. |
| `-1` | Event cũ hơn trạng thái hiện tại. | Bỏ qua, ACK có kiểm soát; tăng metric stale event. |
| `-2` | Cùng version nhưng dữ liệu khác nhau. | Báo lỗi dữ liệu, điều tra nguồn; không chọn ngẫu nhiên một bên. |
| Redis error | Tham số không hợp lệ, kiểu dữ liệu sai, node lỗi hoặc script lỗi. | Không ACK như thành công; phân loại retry hay đưa vào hàng xử lý lỗi. |

Lưu ý: mã ví dụ giả định key hoặc **không tồn tại**, hoặc là Hash đúng schema. Nếu `product:cache:{42}` đã bị một đường ghi khác đặt thành String, `HGET` trả `WRONGTYPE`. Việc di trú dữ liệu/schema cần quy trình riêng, không tự động xóa key sai kiểu trên production.

Script trên tránh version **thấp hơn hoặc bằng** ghi đè khi version đang hiện diện. Nó không tạo cam kết bền vững nếu Redis mất key, bị eviction, hết TTL hoặc failover mất phần dữ liệu chưa replicate. Những giới hạn này phải được xử lý ở tầng kiến trúc.

### 4.1. Vì sao không chỉ dùng `WATCH`?

`WATCH` cũng có thể tạo optimistic transaction:

```text
WATCH key
HGET key version
Nếu incoming <= current: UNWATCH, bỏ qua
Nếu incoming > current:
    MULTI
    HSET key ...
    PEXPIRE key ...
    EXEC
Nếu EXEC trả nil: có thay đổi chen vào, đọc lại và retry hữu hạn
```

`WATCH` thích hợp nếu logic đơn giản và client dễ quản lý vòng đời transaction, nhưng cần xử lý abort/retry, cùng một kết nối và timeout. Lua gom việc so sánh và ghi trong một lần gọi; phải giữ script **ngắn**, không làm vòng lặp/tác vụ nặng gây chặn Redis. Trong Redis Cluster, thao tác đa key phải tuân thủ giới hạn cùng hash slot; không có transaction nguyên tử tự động giữa hai shard.

## 5. Gọi Lua từ ứng dụng Java với Spring Data Redis

Ví dụ dưới đây phù hợp với ứng dụng Spring Boot 3.x dùng `spring-boot-starter-data-redis` và Java 17+. Để bài học tự chứa, code nhúng script vào Java text block. Trong dự án thật, có thể tách script thành resource và kiểm thử riêng; khi đó cần kiểm soát version triển khai script.

```java
import java.time.Duration;
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class ProductProjectionWriter {
    private static final long MAX_EXACT_VERSION = 9_007_199_254_740_991L;

    private static final DefaultRedisScript<Long> SCRIPT = new DefaultRedisScript<>();

    static {
        SCRIPT.setResultType(Long.class);
        SCRIPT.setScriptText("""
            local key = KEYS[1]
            local versionRaw = ARGV[1]
            local payload = ARGV[2]
            local operation = ARGV[3]
            local ttlMs = tonumber(ARGV[4])
            local version = tonumber(versionRaw)
            local maxExact = 9007199254740991

            if not version or version <= 0 or version > maxExact
               or version % 1 ~= 0 then
                return redis.error_reply("INVALID_VERSION")
            end
            if not ttlMs or ttlMs <= 0 or ttlMs > maxExact
               or ttlMs % 1 ~= 0 then
                return redis.error_reply("INVALID_TTL")
            end
            if operation ~= "PUT" and operation ~= "DELETE" then
                return redis.error_reply("INVALID_OPERATION")
            end
            if operation == "DELETE" and payload ~= "" then
                return redis.error_reply("INVALID_DELETE_PAYLOAD")
            end

            local currentRaw = redis.call("HGET", key, "version")
            if currentRaw then
                local current = tonumber(currentRaw)
                if not current then
                    return redis.error_reply("INVALID_STORED_VERSION")
                end
                if version < current then return -1 end
                if version == current then
                    if redis.call("HGET", key, "operation") == operation
                        and redis.call("HGET", key, "payload") == payload then
                        return 0
                    end
                    return -2
                end
            end

            redis.call("HSET", key, "version", versionRaw,
                       "operation", operation, "payload", payload)
            redis.call("PEXPIRE", key, ttlMs)
            return 1
            """);
    }

    private final StringRedisTemplate redis;

    public ProductProjectionWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public ApplyResult apply(ProductEvent event) {
        if (event.revision() <= 0 ||
            event.revision() > MAX_EXACT_VERSION) {
            throw new IllegalArgumentException("Invalid revision");
        }

        String operation = event.deleted() ? "DELETE" : "PUT";
        String payload = event.deleted() ? "" : event.payload();
        if (payload == null) {
            throw new IllegalArgumentException("Payload is required");
        }

        // Giữ tombstone đủ lâu để chặn event cũ trong cửa sổ giao lại.
        Duration ttl = event.deleted()
                ? Duration.ofDays(7)
                : Duration.ofMinutes(30);
        String key = "product:cache:{" + event.productId() + "}";

        Long result = redis.execute(
                SCRIPT, List.of(key),
                Long.toString(event.revision()),
                payload,
                operation,
                Long.toString(ttl.toMillis()));

        if (result == null) {
            throw new IllegalStateException("Missing Redis script result");
        }
        return switch (result.intValue()) {
            case 1 -> ApplyResult.APPLIED;
            case 0 -> ApplyResult.DUPLICATE;
            case -1 -> ApplyResult.STALE;
            case -2 -> ApplyResult.CONFLICT;
            default -> throw new IllegalStateException("Unexpected result: " + result);
        };
    }

    public record ProductEvent(
            long productId, long revision, boolean deleted, String payload) {}

    public enum ApplyResult { APPLIED, DUPLICATE, STALE, CONFLICT }
}
```

**Ngữ nghĩa cần giữ ở tầng consumer:**

1. Xác thực cấu trúc event, nguồn dữ liệu và version trước khi gọi Redis.
2. Với `APPLIED`, `DUPLICATE` và `STALE`, có thể ACK sau khi đã ghi nhận theo chính sách nghiệp vụ. Với `CONFLICT`, cần cảnh báo và phân tích sự kiện tạo version; không coi là retry bình thường.
3. Nếu timeout hoặc mất kết nối làm kết quả script **không rõ đã áp dụng hay chưa**, có thể thử lại **chính event đó** với version/payload không đổi. Khi Redis còn giữ trạng thái, script trả `DUPLICATE` hoặc `STALE` nếu version mới hơn đã đến.
4. Áp dụng retry **có giới hạn, backoff và jitter** cho lỗi tạm thời; tránh làm nghẽn Redis và consumer group. Không ACK sự kiện chưa xử lý nếu ứng dụng cần bảo đảm đưa được projection đến Redis.
5. Nếu cùng version có JSON serialization thay đổi thứ tự field hoặc định dạng số, so sánh byte payload có thể báo `CONFLICT` dù dữ liệu logic tương đương. Hãy **chuẩn hóa payload** hoặc dùng fingerprint/content hash được tạo nhất quán ở nguồn.

Ví dụ sử dụng Redis như một **projection/cache** của database. Quy tắc TTL 30 phút và tombstone 7 ngày là ví dụ; phải chọn theo thời gian trễ tối đa của sự kiện, khả năng replay, retention của broker và yêu cầu lưu giữ/xóa dữ liệu. Nếu hệ thống yêu cầu **tombstone vĩnh viễn**, phải có nơi bền vững để giữ high-water mark, không trông chờ Redis cache với eviction/TTL.

## 6. Kiểm soát vòng đời version khi dữ liệu bị xóa hoặc hết TTL

Đây là phần quyết định mức bảo đảm thật sự của thiết kế.

### 6.1. Vì sao xóa hoàn toàn key dễ làm dữ liệu cũ hồi sinh?

```text
v20: PUT  product=active     → Redis lưu v20
v21: DELETE product         → DEL toàn bộ key
v19: PUT  product=old       → Redis không còn version guard
                                  → sai: dữ liệu cũ được tạo lại
```

Nếu lưu tombstone `version=21, operation=DELETE` thì `v19` bị bỏ qua. Nhưng nếu tombstone hết TTL trước khi v19 đến, lỗi vẫn xảy ra.

### 6.2. Lựa chọn mức bảo đảm

| Mức bảo đảm | Thiết kế | Giới hạn |
|---|---|---|
| **Best-effort cache** | Giữ version và payload cùng key, đặt TTL ngắn, refill từ database trên miss. | Sau cache miss, event cũ vẫn có thể trở thành nội dung tạm thời nếu consumer không đối chiếu nguồn. |
| **Tombstone có hạn** | Lưu version của lần xóa với TTL bao trùm cửa sổ event đến muộn. | Không bảo vệ sự kiện cũ nằm ngoài cửa sổ, hoặc khi tombstone bị eviction/mất vì failover. |
| **High-water mark riêng** | Lưu revision lớn nhất từng thấy; cập nhật state chỉ khi vượt watermark. | Nếu high-water mark chỉ nằm trong Redis, nó vẫn có thể mất do sự cố/eviction; cần chính sách persistence và phục hồi. |
| **Nguồn version bền vững** | Kiểm tra revision với database/log authoritative khi cache miss hoặc trước khi khôi phục. | Tốn thêm I/O nhưng có thể cung cấp ranh giới bảo đảm rõ hơn. |

Khi key vắng mặt, đừng đồng nhất “chưa từng tồn tại” với “đã xóa”. Nếu không có version guard đáng tin, một phương án an toàn là **từ chối việc dựng trạng thái từ sự kiện cũ không xác minh được** và nạp lại snapshot hiện hành từ nguồn. Việc refill snapshot cũng phải dùng version guard, đặc biệt nếu nhiều luồng cùng nạp và cập nhật.

Với dữ liệu thuộc diện cần xóa theo chính sách riêng tư, tombstone nên chỉ giữ **ID nội bộ + revision + trạng thái đã xóa**, không giữ payload đã bị yêu cầu xóa. Thời gian retention của tombstone phải được đánh giá trong chính sách dữ liệu.

## 7. Những giới hạn khác cần biết

### 7.1. Redis replication và failover không đồng nghĩa version bất biến

Giả sử primary A đã nhận `v25` nhưng replica B mới có `v24`. Khi A mất trước khi B nhận hết lệnh, B có thể được promote với trạng thái `v24`. Lúc này:

- Phiên bản tối đa **trong Redis** đã lùi từ v25 về v24.
- Một sự kiện v24 đến lại có thể được coi là duplicate hợp lệ, dù bên gửi từng thấy v25 thành công.
- Chỉ Redis CAS không thể khôi phục version v25 đã mất; cần replay/reconcile từ database/outbox/log bền vững.

`WAIT` có thể giúp đợi một số replica xác nhận đã nhận write, nhưng không biến Redis thành hệ thống đồng thuận hoặc bảo đảm mọi write không mất dưới mọi kịch bản failover. Nếu yêu cầu phiên bản tuyệt đối không giảm, phải đặt **nguồn version ở hệ thống có độ bền và nhất quán tương ứng**.

### 7.2. Redis Cluster và thao tác nhiều key

Ví dụ trên chỉ có **một key**, vì vậy script chạy trên một slot. Nếu version nằm ở `product:version:42` và payload nằm ở `product:cache:42`, hai key có thể thuộc hai slot khác nhau. Redis Cluster **không thực thi script nguyên tử trên nhiều slot**. Nếu bắt buộc dùng nhiều key trong một thao tác nguyên tử, đặt chúng cùng hash tag, ví dụ:

```text
product:version:{42}
product:cache:{42}
```

Ngay cả khi hai key cùng slot, mục tiêu nhất quán vẫn phải được định nghĩa: Redis script chỉ atomic đối với các key trên Redis node đó, không atomic với commit database hay phát message từ broker. Redis Cluster có thể chuyển slot trong quá trình reshard/failover; client phải hiểu `MOVED`/`ASK` và thử lại an toàn.

### 7.3. Dữ liệu nhiều phần và các kiểu Redis khác

| Kiểu dữ liệu | Chỗ phát sinh stale write | Hướng kiểm soát |
|---|---|---|
| **String JSON** | `SET` toàn bộ document từ event cũ. | Lưu version cùng document trong envelope hoặc key version, update bằng script. |
| **Hash** | Consumer cũ `HSET` một field đã bị thay bằng phiên bản mới hơn. | Version **theo aggregate** nếu cập nhật cả object; hoặc version theo từng field nếu các field có luồng cập nhật độc lập được định nghĩa rõ. |
| **Set** | Event thêm/bớt thành viên đến sai thứ tự, tạo membership sai. | Version hóa quan hệ/membership, hoặc tính lại Set từ nguồn authoritative; không giả định `SADD`/`SREM` luôn giao hoán. |
| **Sorted Set** | Điểm cũ qua `ZADD` ghi đè điểm mới. | Đánh giá snapshot/version theo member; `ZADD GT` chỉ bảo vệ điểm tăng đơn điệu, **không** chứng minh update mới hơn nếu điểm có thể giảm. |
| **Streams** | Consumer xử lý lại hoặc nhận sự kiện không theo thứ tự nghiệp vụ. | Dùng revision theo aggregate và consumer idempotent; Stream ID không tự thay thế revision nghiệp vụ của nguồn bên ngoài. |
| **TTL** | Update cũ làm mới expire, kéo dài tuổi trạng thái lỗi thời. | Chỉ đặt/đổi TTL khi update được chấp nhận; duplicate không tự refresh TTL. |

Ví dụ bảng xếp hạng: điểm người dùng thay đổi `900 → 700` sau khi bị trừ điểm. Lệnh `ZADD GT` sẽ từ chối điểm thấp hơn dù đó là sự kiện hợp lệ, mới hơn. Cần so sánh **revision của phép thay đổi**, không dùng thứ tự giá trị điểm làm đại diện cho thời gian.

### 7.4. Không trộn phiên bản nghiệp vụ với mốc TTL

TTL trả lời câu hỏi “cache còn hiệu lực để phục vụ trong bao lâu?”; revision trả lời “bản ghi này có mới hơn bản ghi đã lưu không?”. Hai thứ liên quan nhưng không thay thế nhau.

- Bản v31 có TTL 1 giây vẫn **mới hơn** v30 có TTL 1 giờ.
- Một event v30 đến trễ **không được** kéo dài TTL để đánh bại v31.
- Khi key hết hạn, Redis không còn version guard; nguồn authoritative hoặc watermark là cần thiết nếu muốn bảo đảm tuyệt đối.
- Nếu có nhiều điều kiện hết hạn nghiệp vụ (ví dụ quyền truy cập hết hiệu lực lúc 10:00 UTC), ứng dụng phải kiểm tra **hạn nghiệp vụ** riêng, không suy ra từ thời điểm event đến.

## 8. Bài kiểm thử race condition có thể thực hiện

Trong staging, một Redis riêng biệt có thể được kiểm thử bằng event giả lập với cùng `productId=42`. Theo dõi `HGETALL product:cache:{42}` và kết quả trả về của Lua.

| Bước | Event/điều kiện | Kỳ vọng |
|---|---|---|
| 1 | Nhận PUT v10, payload A | `APPLIED`, Redis lưu v10/A. |
| 2 | Nhận PUT v12, payload C | `APPLIED`, Redis lưu v12/C. |
| 3 | Nhận PUT v11, payload B | `STALE`, Redis vẫn lưu v12/C. |
| 4 | Phát lại đúng PUT v12, payload C | `DUPLICATE`, không thay đổi TTL. |
| 5 | PUT v12, payload khác C | `CONFLICT`, trạng thái vẫn là v12/C. |
| 6 | DELETE v13 | `APPLIED`, Redis lưu tombstone v13. |
| 7 | PUT v12, payload C sau DELETE | `STALE`, tombstone không bị thay thế. |
| 8 | PUT v14, payload D | `APPLIED`, Redis lưu v14/D nếu nghiệp vụ cho phép tạo lại. |
| 9 | Mô phỏng key bị xóa/expire rồi phát lại PUT v10 | Quan sát rủi ro: script có thể nhận v10 vì không còn guard. Phải xác nhận cơ chế refill/reconcile từ nguồn. |
| 10 | Kết nối mất sau khi script v15 đã chạy; retry cùng event v15 | Khi trạng thái được giữ, lần retry trả `DUPLICATE`; không phát sinh ghi kép. |

### Thử với nhiều consumer

1. Chuẩn bị database/outbox có revision liên tục v100–v130 cho cùng một sản phẩm.
2. Phát sự kiện song song, **cố tình đảo thứ tự**, thêm duplicate và ngắt kết nối Redis giữa chừng.
3. Đo số event `APPLIED`/`STALE`/`DUPLICATE`/`CONFLICT`; `CONFLICT` cùng revision là tín hiệu bất thường cần điều tra.
4. Chờ consumer xử lý hết backlog rồi so sánh Redis với database authoritative theo cùng product ID/revision.
5. Lặp lại khi đang failover Redis hoặc hết TTL/tombstone, kiểm tra quy trình **replay/rebuild**, không chỉ kết quả script.

Các metric vận hành nên có: `redis_projection_applied_total`, `redis_projection_stale_total`, `redis_projection_duplicate_total`, `redis_projection_conflict_total`, độ trễ sự kiện so với lúc commit, revision lag theo aggregate, số lần phải rebuild và số lần restore sau failover. Không đưa trực tiếp toàn bộ product ID vào nhãn Prometheus nếu cardinality quá lớn; dùng phân nhóm, sampling hoặc phân tích riêng có giới hạn.

## 9. Những lỗi thiết kế dễ gặp

| Lỗi | Hệ quả | Điều chỉnh |
|---|---|---|
| Dùng thời điểm nhận message làm version | Event đến muộn được coi là mới. | Revision phải sinh tại nguồn thay đổi có thứ tự đáng tin. |
| `HGET` rồi `HSET` tách rời | Hai consumer có thể chen ngang; version cũ ghi đè. | Lua/Functions hoặc `WATCH` + retry đúng cách. |
| Chỉ so version nhưng không so payload khi bằng nhau | Hai sự kiện khác nhau cùng revision bị xem là duplicate. | So cả operation và payload/fingerprint, phát cảnh báo conflict. |
| Xóa cache bằng `DEL` và quên version | Event cũ tạo lại dữ liệu đã xóa. | Tombstone hoặc watermark bền vững; kiểm tra nguồn khi miss. |
| Cho phép một đường ghi cache bỏ qua version guard | Bảo vệ bị vô hiệu hóa. | Chuẩn hóa mọi writer chung một hợp đồng. |
| Dùng TTL vô hạn với dữ liệu cache nhạy cảm | Stale/lỗi có thể tồn tại quá lâu. | Chọn TTL theo hợp đồng dữ liệu, giám sát độ cũ. |
| Giả định failover Redis không mất revision đã ACK | Projection có thể rollback do replication bất đồng bộ. | Replay/outbox + đối chiếu DB; bảo đảm độ bền ở nguồn authoritative. |
| So version bằng `tonumber` với số quá 2^53 | So sánh sai do giới hạn chính xác của Lua number. | Giới hạn miền số hoặc triển khai so sánh chuỗi số nguyên đã chuẩn hóa. |
| Dùng Redis `INCR` để cấp fencing token rồi tin rằng token không bao giờ giảm | Redis có thể mất state trong failover hoặc reset/restore. | Cấp token ở nguồn có hợp đồng tăng đơn điệu phù hợp. |

## 10. Bài tập áp dụng

Một dịch vụ thương mại điện tử có database làm nguồn dữ liệu chính. Khi sản phẩm thay đổi giá hoặc bị xóa, ứng dụng ghi outbox và các consumer Java cập nhật Redis Cluster. Đôi khi hệ thống nhận cùng event nhiều lần, event v52 đến trước v51 và request Redis timeout sau khi đã ghi. Redis cache có TTL 20 phút; sản phẩm đã xóa phải tránh bị hồi sinh bởi event cũ.

Hãy đưa ra thiết kế trả lời được:

1. Revision được sinh ở đâu, có tăng **theo từng sản phẩm** và được ghi cùng transaction cập nhật giá/xóa không?
2. Redis lưu version, payload và tombstone theo schema nào; dùng key/hash tag ra sao trong Cluster?
3. Consumer xử lý v52 → v51 → v52 (retry) như thế nào? Event cùng version nhưng giá khác nhau được phân loại ra sao?
4. Nếu tombstone hết hạn sau 7 ngày mà broker replay event cũ từ 30 ngày trước, hệ thống ngăn hồi sinh bằng cách nào?
5. Nếu primary Redis failover khiến projection lùi về v50 dù database đã có v52, làm sao phát hiện và rebuild đúng mốc?
6. Kiểm thử nào chứng minh lệnh **so sánh + ghi là nguyên tử** và khi mất phản hồi có thể retry an toàn?

Một lời giải hợp lý là: database cấp revision tăng theo sản phẩm; outbox phát sự kiện chứa revision và payload chuẩn hóa; Redis script chỉ áp dụng version cao hơn; DELETE tạo tombstone; khi cache miss hoặc nguồn bảo vệ version không còn đáng tin, nạp snapshot hiện hành từ database; quá trình replay có kiểm soát giúp khôi phục Redis sau failover. Các lần retry cùng event là idempotent theo nội dung/version, còn bất đồng cùng version phải báo lỗi.

**Tiêu chí đạt:** Sau khi mọi event hợp lệ được xử lý và quá trình reconcile hoàn tất, Redis chứa revision mới nhất theo nguồn authoritative hoặc tombstone tương ứng; event cũ không thể ghi đè khi version guard còn hiệu lực. Thiết kế phải nêu rõ giới hạn khi Redis mất guard/rollback, thời gian tồn tại của dữ liệu cũ và cách phát hiện/khắc phục.

## Tài liệu tham khảo

- [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/): ngữ nghĩa nguyên tử của script và giới hạn khi thực thi.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): truyền `KEYS`/`ARGV` và thực thi script.
- [Redis — WATCH](https://redis.io/docs/latest/commands/watch/): optimistic locking khi dùng transaction.
- [Redis — Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/): `MULTI`, `EXEC` và các lưu ý khi tranh chấp.
- [Spring Data Redis — Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html): `DefaultRedisScript` và `RedisTemplate.execute`.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): giới hạn bất đồng bộ và failover.
