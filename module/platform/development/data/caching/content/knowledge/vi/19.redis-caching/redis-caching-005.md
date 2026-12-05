# Phân biệt giá trị không tồn tại với giá trị rỗng

Trong Redis, một key **không tồn tại** và một key **tồn tại nhưng chứa giá trị rỗng** là hai trạng thái khác nhau. Ở tầng nghiệp vụ, chúng lại còn khác với việc **một sản phẩm không tồn tại trong database**, **một truy vấn thành công nhưng trả danh sách rỗng**, hoặc **Redis không thể trả lời vì timeout**.

Nhầm các trạng thái đó có thể gây hậu quả đáng kể: ứng dụng truy vấn PostgreSQL lặp đi lặp lại dù đã cache một kết quả rỗng hợp lệ; API trả `404 Not Found` cho người dùng khi thực ra Redis bị lỗi; negative cache che một bản ghi vừa được tạo; hoặc dữ liệu giữa hai tenant bị chia sẻ nhầm.

Bài **“Phân biệt giá trị không tồn tại với giá trị rỗng”** thuộc chương **Redis cho cache** của module **DATA_CACHING**. Nội dung tập trung vào cách Redis thể hiện giá trị thiếu/rỗng, cách Spring Data Redis và Spring Cache chuyển đổi dữ liệu, cách thiết kế negative caching, TTL, invalidation, cache key và chống cache stampede. Mục tiêu của module vẫn là **giảm độ trễ và tải nguồn** mà không đánh đổi **tính đúng đắn, độ mới và dung lượng**, rồi đo hiệu quả qua những chỉ số vận hành thực tế.

## 1. Tối thiểu phải phân biệt ba tầng trạng thái

Trước khi viết code, hãy phân biệt rõ:

| Tầng | Câu hỏi | Những trạng thái ví dụ |
| --- | --- | --- |
| **Redis storage** | Có key/field trong Redis hay không? | Key vắng mặt; key tồn tại với chuỗi `""`; key tồn tại với chuỗi không rỗng |
| **Cache protocol** | Lần đọc cache có thành công không? | `HIT`, `MISS`, `UNAVAILABLE`, `DESERIALIZATION_ERROR` |
| **Nghiệp vụ** | Nguồn có dữ liệu được phép nhìn thấy không? | `FOUND`, `NOT_FOUND`, truy vấn thành công với `[]`, `FORBIDDEN` |

Ví dụ:

```text
GET cache:product:42 -> Redis nil
    => Redis key không tồn tại (cache miss)
    => KHÔNG chứng minh DB không có sản phẩm 42

GET cache:description:42 -> ""
    => Redis key tồn tại, value là chuỗi 0 byte
    => Có thể là mô tả rỗng hợp lệ

GET cache:search:shoes -> "[]"
    => Redis key tồn tại, value là JSON array rỗng
    => Truy vấn trước đó có thể đã thành công và không có kết quả

GET cache:product:404 -> "{\"state\":\"NOT_FOUND\"}"
    => Redis key tồn tại, value biểu diễn một kết luận âm từ nguồn
    => Đây là negative cache hit, không phải Redis miss

GET cache:product:42 -> timeout
    => Không xác định được trạng thái key từ lần đọc này
    => KHÔNG được suy luận là miss hoặc NOT_FOUND
```

**Nguyên tắc quan trọng nhất:** một lệnh Redis trả không có key **chỉ nói về cache**, không trả lời thay cho nguồn dữ liệu có thẩm quyền. Ngược lại, Redis có key nhưng value rỗng vẫn có thể là một **cache hit hoàn toàn hợp lệ**.

## 2. Redis String: `nil` và chuỗi rỗng là hai kết quả khác nhau

Redis String là kiểu dữ liệu binary-safe; value có thể có độ dài **0 byte**. Hãy thử các lệnh:

```redis
DEL demo:absent demo:empty demo:text
SET demo:empty "" EX 60
SET demo:text "hello" EX 60

GET demo:absent
GET demo:empty
GET demo:text

EXISTS demo:absent
EXISTS demo:empty
EXISTS demo:text
```

Ý nghĩa kỳ vọng:

| Lệnh | Kết quả logic | Ý nghĩa |
| --- | --- | --- |
| `GET demo:absent` | Nil/null reply của Redis | Không có key |
| `GET demo:empty` | Bulk String độ dài 0 | Key có value rỗng |
| `GET demo:text` | Chuỗi `hello` | Key có value không rỗng |
| `EXISTS demo:absent` | `0` | Không có key |
| `EXISTS demo:empty` | `1` | Có key, dù value rỗng |
| `EXISTS demo:text` | `1` | Có key |

**Cách `redis-cli` hiển thị** giá trị nil, chuỗi rỗng và ký tự escape có thể khác theo chế độ hiển thị/phiên bản. Đừng xây parser từ chuỗi in trên terminal; ứng dụng phải dựa trên **kiểu trả lời mà Redis client đã giải mã**.

### Ở mức giao thức RESP2

Trong RESP2, có thể hiểu đại ý:

```text
GET key không tồn tại:
    $-1\r\n                 # Null Bulk String

GET key tồn tại và value 0 byte:
    $0\r\n\r\n               # Bulk String độ dài 0

GET key chứa "hello":
    $5\r\nhello\r\n
```

Đây là **sự khác biệt ở giao thức**, không chỉ khác cách hiển thị. RESP3 có kiểu null riêng; client được cấu hình phù hợp sẽ chuyển kết quả thành biểu diễn tương ứng của ngôn ngữ lập trình. Vấn đề xảy ra khi code ứng dụng **làm mất thông tin** bằng cách ép cả hai thành `""` hoặc `null`.

### Sai lầm với toán tử kiểm tra rỗng

Pseudocode sai:

```javascript
const value = await redis.get(key);

if (!value) {
  // Sai: "" là falsey nhưng có thể là một cache hit hợp lệ.
  return loadFromDatabase();
}
```

Đúng với một client JavaScript trả `null` khi key không tồn tại:

```javascript
const value = await redis.get(key);

if (value === null) {
  return loadFromDatabase();
}
// value === "" vẫn là cache hit.
return value;
```

**Lưu ý:** phải biết hợp đồng **client/serializer thực tế**. Có client trả byte array, optional wrapper hoặc một kiểu riêng thay vì chuỗi. Đừng sao chép logic `=== null` sang mọi ngôn ngữ/library mà không kiểm tra.

## 3. Độ dài bằng 0 không đủ kết luận key tồn tại

Một số lệnh có vẻ thuận tiện nhưng **không giúp phân biệt**:

```redis
STRLEN demo:absent
STRLEN demo:empty
```

Với Redis String, `STRLEN` trả **0** khi key không tồn tại, và cũng trả **0** khi key tồn tại với value rỗng. Do đó:

\[
\operatorname{STRLEN}(k)=0
\quad\not\Rightarrow\quad
k\text{ không tồn tại}
\]

Và cũng không suy ra key chắc chắn tồn tại.

Tương tự, `PTTL` có ngữ nghĩa riêng:

| `PTTL key` | Diễn giải |
| --- | --- |
| `-2` | Key không tồn tại tại thời điểm lệnh kiểm tra |
| `-1` | Key có tồn tại nhưng không có thời hạn hết hạn |
| Số không âm | Thời gian còn lại tính bằng millisecond theo kết quả Redis |

Không dùng `PTTL` để thay hoàn toàn `GET`: TTL không chứa value. Và nếu gọi `GET`, `EXISTS`, `PTTL` bằng **ba lệnh độc lập**, key có thể hết hạn hoặc bị sửa **giữa các lệnh**.

### Race giữa `GET` và `EXISTS`

```text
T0 Client GET k -> nil
T1 Worker khác SET k ""
T2 Client EXISTS k -> 1

Nếu ghép hai kết quả thành "GET trả nil nhưng key vẫn tồn tại":
    đó là hai snapshot thời gian khác nhau, không phải mâu thuẫn Redis.
```

Muốn đọc trạng thái atomically khi thật sự cần, dùng một thao tác/script trên **cùng key** và hiểu chi phí của nó. Đối với Redis String, phần lớn trường hợp **chỉ `GET` là đủ phân biệt nil và chuỗi rỗng**; thêm `EXISTS` cho mọi request thường chỉ tăng network QPS.

## 4. Lua: khi cần snapshot trạng thái key cùng TTL

Một script đơn-key có thể trả trạng thái tồn tại, value và TTL trong một lần thực thi nguyên tử:

```lua
-- KEYS[1]: Redis String key
local value = redis.call('GET', KEYS[1])

if not value then
    return {0, '', -2} -- không có key
end

return {1, value, redis.call('PTTL', KEYS[1])}
```

Ý nghĩa:

- Phần tử đầu `0/1` là **cờ tồn tại**.
- Phần tử thứ hai là **value**, có thể là chuỗi rỗng.
- Phần tử cuối là TTL theo millisecond hoặc `-1`.

Với key có kiểu khác String, `GET` có thể trả lỗi `WRONGTYPE`; script trên **không phải một reader đa kiểu**.

**Chú ý thực thi:** Lua script phải có giới hạn công việc và được gọi qua Redis client phù hợp. Trong Redis Cluster, thao tác theo một key như trên phải đi tới node sở hữu slot; nếu script dùng nhiều key, phải tuân thủ ràng buộc hash slot. Không dùng Lua cho mọi `GET` chỉ để bù một bug kiểm tra `null`: trước hết sửa logic client.

## 5. Với Redis Hash, “không có field” khác “field rỗng”

Hash là một tập field → value. Một field có thể tồn tại với chuỗi rỗng:

```redis
HSET product:42 description ""
HSET product:42 name "Balo"

HGET product:42 description
HGET product:42 missingField

HEXISTS product:42 description
HEXISTS product:42 missingField

HGETALL product:42
```

Kỳ vọng:

| Lệnh | Ý nghĩa |
| --- | --- |
| `HGET ... description` | Trả chuỗi rỗng (field có tồn tại) |
| `HGET ... missingField` | Trả nil (field không có) |
| `HEXISTS ... description` | `1` |
| `HEXISTS ... missingField` | `0` |
| `HGETALL ...` | Các field/value hiện còn trong hash |

Nếu **bản thân key hash không tồn tại**, `HGET` cũng trả nil. Nếu cần phân biệt “hash không tồn tại” với “hash tồn tại nhưng không có field X”, có thể dùng `EXISTS`/`TYPE`/`HEXISTS` theo hợp đồng, nhưng nhớ nguy cơ race giữa các lệnh.

### Vì sao `HGETALL` có thể gây mơ hồ?

Với một hash key không tồn tại, `HGETALL` trả một tập kết quả rỗng. Một số client chuyển nó thành `Map.empty`. Nếu code nghiệp vụ chỉ nhìn `Map.isEmpty()`, nó không biết:

- Redis key không tồn tại, hay
- Kết quả các field mà nó yêu cầu là trống.

Trong Redis, một hash đã bị xóa hết field thường **không còn key**; không nên dựa vào “hash tồn tại nhưng không có field” như một trạng thái bền cần lưu giữ. Nếu nghiệp vụ có ý nghĩa **“đã tính, nhưng không có thuộc tính nào”**, hãy lưu một **envelope/marker tường minh** thay vì mong Redis duy trì một hash rỗng.

## 6. Các kiểu collection: kết quả rỗng không chứng minh key có tồn tại

Một số lệnh Redis trả collection rỗng khi key không tồn tại:

```redis
LRANGE list:missing 0 -1
SMEMBERS set:missing
ZRANGE zset:missing 0 -1
HGETALL hash:missing
```

Ứng dụng có thể nhận:

```text
[]    # hoặc tập/map rỗng tương ứng
```

Các kết quả này **không tự có cờ “key đã tồn tại”**. Một collection trong Redis khi đã xóa phần tử cuối thường không còn key; để biểu diễn “đã truy vấn thành công nhưng không có phần tử”, có thể:

1. Lưu một **Redis String chứa JSON `[]`**.
2. Lưu một envelope có trường `state: FOUND` và `payload: []`.
3. Lưu metadata/marker có TTL riêng biểu diễn kết quả đã tính.

Lựa chọn phải xét chi phí lưu trữ, semantics expiry và nhu cầu thao tác collection ở Redis. Không phải mọi truy vấn rỗng cần một key riêng, nhưng **đừng ép trạng thái miss và empty-result thành cùng một `[]`** nếu việc phân biệt ảnh hưởng tải nguồn và logic API.

## 7. Redis String chứa `"null"` không phải Redis nil

Quan sát:

```redis
SET demo:jsonNull "null" EX 60
SET demo:jsonEmptyArray "[]" EX 60
SET demo:jsonEmptyObject "{}" EX 60
SET demo:literalEmpty "" EX 60
```

Tất cả bốn key đều **tồn tại**. Giá trị của chúng lần lượt là:

| Redis raw value | Ý nghĩa sau khi decode JSON (nếu áp dụng) |
| --- | --- |
| `null` (bốn ký tự) | JSON null |
| `[]` | Array rỗng |
| `{}` | Object rỗng |
| `""` (0 byte) | Chuỗi raw rỗng; **không phải một văn bản JSON hợp lệ độc lập** |

**Redis null reply** cho key không tồn tại khác **văn bản JSON `null`** đang được lưu.

Một nguy cơ:

```text
Redis GET k -> bytes "null"
JSON.deserialize(...) -> Java null
Ứng dụng kiểm tra if (value == null) -> coi là cache miss
```

Khi đó thông tin **key đã có** bị mất tại bước deserialize. Nếu dữ liệu `null` là kết quả nghiệp vụ hợp lệ hoặc marker đặc biệt, phải giữ trạng thái raw presence hoặc dùng envelope có nhãn.

### Giá trị “rỗng” còn có nhiều hình thái

```text
""       Chuỗi độ dài 0
" "      Chuỗi có một dấu cách
"\t"     Chuỗi có tab
"0"      Chuỗi ký tự số 0
"false"  Chuỗi chữ false
[]       Mảng rỗng (JSON)
{}       Object rỗng (JSON)
null     JSON null
false    Boolean false (sau decode)
0        Số 0 (sau decode)
```

Chúng **không đồng nghĩa**. Ví dụ, giá trị số dư bằng `0`, trạng thái boolean `false` và mô tả `""` đều có thể là dữ liệu hợp lệ. Đừng dùng `isBlank()`, `isEmpty()` hoặc truthiness làm tiêu chuẩn chung để xác định cache miss.

## 8. Ba kết quả thường bị gộp sai trong một API tìm kiếm

Giả sử API:

```text
GET /catalog/products?category=unknown
```

Có thể nhận:

**Trường hợp A — lần đầu:** Redis chưa có key cache cho truy vấn. Đây là **MISS**. Service phải đọc nguồn (hoặc áp một quy tắc fallback hợp lệ).

**Trường hợp B — đã truy vấn thành công:** DB trả danh sách 0 sản phẩm. Đây là một **kết quả nghiệp vụ thành công nhưng rỗng**. Redis có thể cache `FOUND([])` để lần sau **HIT**.

**Trường hợp C — nguồn xác nhận tài nguyên đơn không tồn tại:** API `GET /products/p-404` có thể trả 404. Ta có thể cache `NOT_FOUND` ngắn hạn, nhưng đây là **negative cache hit**, không phải Redis nil.

**Trường hợp D — Redis hoặc DB bị lỗi:** Không biết key/value có hợp lệ hay không; trả lỗi, degrade hoặc fallback trong giới hạn, **không tự trả `[]` và báo thành công**.

| Trường hợp | Redis state | Domain state | Kết quả API ví dụ |
| --- | --- | --- | --- |
| Cache chưa được điền | MISS | Chưa xác định | Đọc nguồn |
| Search thành công, 0 sản phẩm | HIT với `FOUND([])` | Thành công, danh sách rỗng | `200 []` |
| Product không có trong DB | HIT với `NOT_FOUND` | Không tìm thấy | `404` theo hợp đồng |
| Product có `description=""` | HIT với `FOUND` | Có sản phẩm, field rỗng | `200`, mô tả rỗng |
| Redis timeout | UNAVAILABLE | Chưa xác định | Fallback có giới hạn / `503` |
| Không có quyền | Không được tiết lộ tùy tiện | FORBIDDEN hoặc 404 che giấu theo policy | `403`/`404` có kiểm soát |

**Empty list là dữ liệu, còn Redis miss là trạng thái lưu trữ.** Hai điều khác nhau sẽ dẫn đến caching, monitoring và bảo vệ tải nguồn khác nhau.

## 9. Thiết kế envelope tường minh thay vì suy luận từ payload

Một định dạng ổn định nên có:

- `schemaVersion` để hỗ trợ đổi serializer.
- `state` cho kết quả nghiệp vụ.
- `payload` có thể là chuỗi rỗng, array rỗng hoặc object rỗng.
- `validatedAt` hoặc `observedAt` để diễn giải độ mới.
- `hardExpiresAt` nếu nhiều tầng cần giữ một hạn logic.
- `sourceRevision` hoặc generation khi nguồn có phiên bản phù hợp.

### Có dữ liệu và một field rỗng

```json
{
  "schemaVersion": 1,
  "state": "FOUND",
  "sourceRevision": 42,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "id": "p-42",
    "name": "Balo",
    "description": ""
  }
}
```

### Truy vấn thành công, danh sách kết quả rỗng

```json
{
  "schemaVersion": 1,
  "state": "FOUND",
  "observedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "payload": []
}
```

### Nguồn xác nhận một tài nguyên không tồn tại

```json
{
  "schemaVersion": 1,
  "state": "NOT_FOUND",
  "observedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:05Z",
  "payload": null
}
```

Nếu đối tượng đã bị **DELETE** và có revision tombstone, có thể mang revision tương ứng. Nếu đơn giản là “chưa từng thấy ID này”, **đừng bịa một sourceRevision** mà nguồn không hỗ trợ. `observedAt` thể hiện thời điểm nhận kết luận âm, không chứng minh tài nguyên sẽ mãi không tồn tại.

### Quy tắc đọc envelope

```text
Redis nil:
    => CACHE_MISS

Redis có value:
    decode envelope
    validate schema, tenant/key scope, deadline, revision
    state == FOUND:
        => CACHE_HIT_FOUND, payload có thể "", [] hoặc {}
    state == NOT_FOUND:
        => CACHE_HIT_NOT_FOUND, nếu vẫn trong hạn âm
    state không hợp lệ:
        => CACHE_PROTOCOL_ERROR / CORRUPT_ENTRY

Redis timeout/connection error:
    => CACHE_UNAVAILABLE, không được tạo NOT_FOUND
```

Dùng metadata tường minh giúp code tránh phân nhánh dựa trên `payload == null` mà vô tình trộn một sản phẩm không tồn tại với một field business được phép null.

## 10. Spring Data Redis: `StringRedisTemplate` có thể phân biệt nil và chuỗi rỗng

Với `StringRedisTemplate`, khi dùng `opsForValue().get(key)` và serializer String thông thường:

- **Key không tồn tại:** lời gọi thường trả `null`.
- **Key tồn tại chứa chuỗi rỗng:** lời gọi trả `""`.
- **Key chứa văn bản `null`:** trả chuỗi `"null"`.

Một adapter minh họa:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

enum RawReadKind { HIT_VALUE, HIT_EMPTY, MISS }

record RawCacheRead(RawReadKind kind, String raw) {}

class RawRedisReader {
    private final StringRedisTemplate redis;

    RawRedisReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    RawCacheRead get(String key) {
        try {
            String value = redis.opsForValue().get(key);

            if (value == null) {
                return new RawCacheRead(RawReadKind.MISS, null);
            }
            if (value.isEmpty()) {
                return new RawCacheRead(RawReadKind.HIT_EMPTY, "");
            }
            return new RawCacheRead(RawReadKind.HIT_VALUE, value);
        } catch (DataAccessException ex) {
            // CacheUnavailableException là exception nghiệp vụ tự định nghĩa.
            throw new CacheUnavailableException("Redis read failed", ex);
        }
    }
}
```

Mã ví dụ giả định lớp `CacheUnavailableException` được định nghĩa trong ứng dụng. Một số lỗi codec/driver có thể được bọc ở lớp exception khác; adapter production cần xử lý theo thư viện và loại lỗi thực tế.

**Không được viết:**

```java
String raw = redis.opsForValue().get(key);
if (raw == null || raw.isBlank()) {
    return loadFromDatabase();
}
```

Vì `""` hoặc `"   "` có thể là dữ liệu hợp lệ. Ngoài ra, adapter đọc **raw String** không nên tự suy luận JSON business null hoặc 404; bước decode và diễn giải nghiệp vụ là lớp khác.

## 11. Khi dùng serializer JSON, phải giữ thông tin hiện diện của key

Một `RedisTemplate<String, MyDto>` dùng JSON serializer có thể trả `null` khi key không tồn tại. Nhưng nếu Redis raw value biểu diễn JSON `null`, một số cách deserialize cũng tạo `null`. Kết quả Java `null` đơn lẻ khi đó **không còn thông tin key có tồn tại hay không**.

Có ba cách thiết kế:

1. **Không cho phép serialized JSON null làm một cache value độc lập:** luôn lưu envelope `FOUND`/`NOT_FOUND` tường minh.
2. **Đọc raw bytes hoặc trạng thái tồn tại ở tầng adapter** trước khi giải mã, nếu thiết kế đặc biệt thực sự cần null hợp lệ.
3. **Sử dụng type kết quả riêng** (`HIT`/`MISS`/`ERROR`) và serializer có hợp đồng rõ về null, thay vì trả trực tiếp `T|null` lên business layer.

Nếu code cần gọi `EXISTS` sau `GET` để phân biệt, hãy ghi nhận **race TOCTOU**. Hai lệnh riêng không phải snapshot nguyên tử. Với cache thông thường, **envelope + quy ước serialization rõ** đơn giản và đáng tin hơn.

### Tránh trộn serializer

```text
Service A:
    SET product:p-42 "" (raw String)
Service B:
    EXPECT product:p-42 là JSON object
Service C:
    EXPECT product:p-42 là Java-serialized object
```

Cùng key nhưng khác codec là lỗi thiết kế. Một entry rỗng có thể gây deserialization error, rồi bị xử lý nhầm thành cache miss hoặc business NOT_FOUND. Cần versioned key/cache region và thống nhất serializer:

```text
catalog:prod:productView:v3:t:tenant-A:id:p-42
```

**Lỗi decode phải được quan sát** và có phương án invalidation/rebuild phù hợp; đừng im lặng biến nó thành “không có sản phẩm”.

## 12. Spring Cache: `null`, `Optional.empty` và null caching

Spring Cache cung cấp abstraction `Cache`/`CacheManager` và annotation `@Cacheable`. Ở cấp abstraction, `cache.get(key) == null` thường được dùng để biểu diễn **không có cache entry**, trong khi một entry có cached null cần cơ chế wrapper/sentinel do provider hỗ trợ để phân biệt.

Spring Cache có kiểu `ValueWrapper`; tùy cách lấy cache, `get(key)` và `get(key, type)` có hợp đồng trả khác nhau. Do đó **đừng tự suy diễn** cách một `null` đã được serialize trong Redis từ việc chỉ nhìn Java method trả `null`.

### Ví dụ không cache null

```java
@Cacheable(
    cacheNames = "productByIdV3",
    key = "#tenantId + ':' + #productId",
    unless = "#result == null"
)
public ProductView find(UUID tenantId, UUID productId) {
    return repository.findView(tenantId, productId).orElse(null);
}
```

`unless = "#result == null"` dùng để ngăn ghi các kết quả null theo annotation, với điều kiện semantics expression và kiểu trả về phù hợp. Nếu không lưu null, một ID không tồn tại được đọc lặp sẽ **liên tục miss** (trừ khi có tầng khác xử lý negative caching).

### RedisCacheConfiguration

```java
RedisCacheConfiguration configuration =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(60))
        .disableCachingNullValues();
```

Cấu hình này yêu cầu Redis cache region **không lưu null** theo cơ chế của Spring Data Redis. Nếu ứng dụng muốn negative caching, không được chỉ bật null caching rồi giả định sẽ có một negative cache với **TTL ngắn, state tường minh và invalidation sau CREATE**. Cần định nghĩa và kiểm thử semantics.

### Với `Optional<ProductView>`

`Optional.empty()` có thể được Spring Cache abstraction xử lý đặc biệt trong các phiên bản hỗ trợ, chẳng hạn unwrap giá trị khi xét cache operation. Vì vậy, không mặc định:

```text
Optional.empty() = Redis key không tồn tại
```

cũng không mặc định:

```text
Optional.empty() = một negative cache hit
```

**Phải integration-test** Spring Boot, Spring Framework, Spring Data Redis, cache manager, serializer, TTL và annotation đang dùng. Khi cần ba trạng thái rõ ràng, nên trả/ghi **DTO phân biệt `Found` và `NotFound`**, thay vì dùng null/empty tùy ý.

## 13. Một kiểu kết quả cache nên mô tả đủ trạng thái

Một giao diện cache đơn giản nhưng rõ nghĩa:

```java
sealed interface CacheRead<T>
    permits CacheHit, CacheMiss, CacheUnavailable {}

record CacheHit<T>(T value) implements CacheRead<T> {}
record CacheMiss<T>() implements CacheRead<T> {}
record CacheUnavailable<T>(String reason) implements CacheRead<T> {}
```

Ở đây, `CacheHit` chỉ diễn giải việc **lệnh cache trả một value hợp lệ**. Value có thể chứa:

```java
sealed interface DomainLookup<T>
    permits Found, NotFound {}

record Found<T>(T value) implements DomainLookup<T> {}
record NotFound<T>() implements DomainLookup<T> {}
```

Ý tưởng về mặt kiểu:

```text
CacheRead<DomainLookup<ProductView>>

CacheMiss
    => Redis không có entry

CacheHit(Found(productWithEmptyDescription))
    => Có object, description rỗng

CacheHit(NotFound())
    => Negative cache hit được source xác nhận trước đó

CacheUnavailable("timeout")
    => Chưa biết cache có entry hay không
```

Mẫu trên minh họa **hai lớp trạng thái độc lập**. Code Java cụ thể cần áp type/generic/import theo phiên bản Java của dự án. Một kiến trúc muốn phân biệt `HIT_EMPTY_COLLECTION` có thể kiểm tra `Found(List.of())` tại lớp nghiệp vụ, **không cần coi nó là cache miss**.

### State machine đường đọc

```mermaid
flowchart TD
    A[GET Redis cache key] --> B{Cache protocol outcome}
    B -->|Missing key| C[Cache MISS]
    B -->|Value present| D[Decode envelope]
    B -->|Timeout/error| E[Cache UNAVAILABLE]
    D --> F{Schema, deadline, scope hợp lệ?}
    F -->|Không| G[Corrupt/stale entry policy]
    F -->|Có| H{Domain state}
    H -->|FOUND| I[Trả payload: có thể rỗng]
    H -->|NOT_FOUND| J[Trả kết luận âm còn hạn]
    C --> K[Đọc nguồn có giới hạn tải]
    G --> K
    E --> L{Cho phép fallback?}
    L -->|Có, còn budget| K
    L -->|Không| M[Degraded/error, không giả NOT_FOUND]
    K --> N[Chuyển thành FOUND hoặc NOT_FOUND]
    N --> O[Cache admission/TTL/version guard]
    O --> P[Trả kết quả hợp đồng API]
```

**Không phải mọi lỗi schema đều nên xóa key ngay vô điều kiện:** nếu nhiều phiên bản service dùng serializer khác nhau, xóa bằng client cũ có thể làm rơi giá trị đúng của client mới. Cần namespace/schema version và chiến lược migration.

## 14. Cache-aside: xử lý “đã tìm nhưng trống” đúng cách

Giả sử tìm sản phẩm thuộc một danh mục:

```text
GET /catalog/categories/c-9/products
```

Lần đầu Redis miss, PostgreSQL trả **0 dòng**. Nếu code lưu `[]` như một kết quả hợp lệ, lượt sau không phải chạy lại query.

Pseudocode:

```text
listProducts(tenant, category):
    authorizeQuery(tenant, category)

    key = buildKey(tenant, category, viewVersion)
    cacheRead = readEnvelopeFromRedis(key)

    if cacheRead is HIT(FOUND(payload)):
        return payload      # payload có thể là []

    if cacheRead is HIT(NOT_FOUND):
        # Chỉ hợp lý nếu domain của endpoint thực sự có khái niệm này.
        return domainNotFound()

    if cacheRead is MISS:
        rows = repository.queryProducts(tenant, category)
        envelope = FOUND(rows)  # kể cả khi rows.length == 0
        maybeCacheWithTTLAndRevision(key, envelope)
        return rows

    if cacheRead is UNAVAILABLE:
        return boundedFallbackOrError()
```

### Vì sao không phải lúc nào empty list cũng là negative cache?

Một endpoint tìm kiếm hợp lệ trả 0 kết quả thường có nghĩa **“truy vấn thành công nhưng tập kết quả rỗng”**, không phải **“tài nguyên truy vấn không tồn tại”**.

- `GET /products/p-404` có thể dùng `NOT_FOUND`.
- `GET /categories/c-9/products` với danh mục tồn tại có thể dùng `FOUND([])`.
- Nếu danh mục `c-9` thật sự không tồn tại, policy API có thể trả 404 hoặc kết quả khác, **khác với danh mục tồn tại nhưng chưa có sản phẩm**.

Chọn state theo **hợp đồng endpoint**, không lấy việc `rows.isEmpty()` làm dấu “key vắng mặt”.

## 15. Negative caching: cache kết luận `NOT_FOUND` một cách có kiểm soát

**Negative cache** là lưu một kết quả âm hợp lệ tại nguồn để tránh truy vấn nguồn lặp lại cho cùng trường hợp vắng mặt.

Ví dụ một ID không tồn tại bị hỏi 5.000 lần/giây:

```text
Không negative caching:
  Nếu mỗi miss đều gọi nguồn: có thể tới 5.000 query/s

Negative caching:
  Lần đầu xác nhận NOT_FOUND
  Redis lưu marker có TTL ngắn
  Lượt sau đọc marker và trả 404 theo policy
```

Nhưng giá trị âm dễ trở nên **lỗi thời**: một bản ghi có thể được tạo ngay sau lần kiểm tra.

### Không dùng chuỗi rỗng làm sentinel `NOT_FOUND` nếu nó cũng hợp lệ

Sai:

```text
Redis value "":
    có khi nghĩa là product.description rỗng
    có khi nghĩa là product không tồn tại
```

Đúng hơn:

```json
{
  "schemaVersion": 1,
  "state": "NOT_FOUND",
  "observedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:05Z"
}
```

### TTL dương và TTL âm không nên mặc định bằng nhau

Giả sử:

- Positive cache TTL: 60 giây.
- Negative cache TTL: 5 giây.
- Khi CREATE thành công: invalidate negative key sau commit.

Đây là **ví dụ để thử nghiệm**, không phải giá trị chuẩn. TTL âm phải xuất phát từ yêu cầu “bản ghi mới được nhìn thấy sau bao lâu”, chi phí miss và tải nguồn.

| Loại dữ liệu | Hướng chính sách |
| --- | --- |
| `FOUND`, ít thay đổi | TTL dài hơn nếu freshness SLO cho phép |
| `FOUND([])` của truy vấn biến động | TTL phù hợp việc danh sách có thể đổi |
| `NOT_FOUND` của ID thường được tạo sau đó | TTL âm ngắn và invalidate khi CREATE |
| `FORBIDDEN` do quyền | Không negative-cache chung một cách vô điều kiện |
| Timeout, Redis lỗi, DB lỗi | **Không cache `NOT_FOUND`** |

### Negative cache có thể bị tấn công cardinality

Nếu client gửi hàng triệu ID ngẫu nhiên, cache mỗi `NOT_FOUND` trong 5 giây vẫn có thể tạo hàng trăm nghìn key, làm eviction những entry giá trị. Cần:

- Admission control theo khả năng đọc lại.
- Giới hạn key cardinality và TTL.
- Rate limiting cho request ID sai.
- Metrics cho negative-hit/negative-write và eviction.
- Tenant scope và quyền đúng.

**Giảm truy vấn nguồn không phải lý do để cache mọi lỗi hoặc mọi ID vắng mặt vô hạn.**

## 16. Cache key phải phản ánh phạm vi của kết quả rỗng và âm

Một negative cache chỉ an toàn nếu key phân biệt những điều kiện ảnh hưởng việc một đối tượng có được tìm thấy/nhìn thấy hay không.

Ví dụ nguy hiểm:

```text
product:42
```

Nếu tenant A có sản phẩm 42 nhưng tenant B không có, cache `NOT_FOUND` dùng chung có thể che sản phẩm của A, hoặc ngược lại gây rò rỉ thông tin.

Key có cấu trúc:

```text
catalog:prod:productById:v3:t:tenant-A:id:p-42
catalog:prod:productById:v3:t:tenant-B:id:p-42
```

Với query result:

```text
catalog:prod:categoryProducts:v2:t:tenant-A:c:c-9:lang:vi:page:1:filterHash:abc
```

Cần chứa các chiều ảnh hưởng **dữ liệu trả về**: tenant, visibility, locale, filter, sort, pagination, schema/representation version. Nếu kết quả phụ thuộc actor hoặc quyền thay đổi nhanh, phải có chiến lược riêng; không đơn giản đưa token/PII thô vào key.

### `FORBIDDEN` không phải `NOT_FOUND`

Một số API cố tình trả 404 cho tài nguyên mà người gọi không được phép biết tồn tại. Đây là **quyết định bảo mật ở lớp API**, không có nghĩa Redis được cache một `NOT_FOUND` dùng chung cho mọi actor.

Một negative cache được tạo dưới quyền actor A có thể không hợp lệ cho actor B. **Authorization phải chạy trước việc sử dụng cache hit**, đặc biệt khi Spring `@Cacheable` có thể không chạy thân method nếu hit.

## 17. CREATE, UPDATE, DELETE và invalidation của kết quả âm

Nếu một product chưa tồn tại được cache là `NOT_FOUND` lúc 10:00:00 với TTL 30 giây, sau đó được tạo trong DB lúc 10:00:03, người dùng có thể tiếp tục nhận 404 tới 10:00:30 nếu không invalidation.

```mermaid
sequenceDiagram
    participant R as Reader
    participant C as Redis
    participant DB as Database
    participant W as Writer
    R->>C: GET product:p-42
    C-->>R: MISS
    R->>DB: SELECT p-42
    DB-->>R: Không có hàng
    R->>C: SET NOT_FOUND EX 30
    W->>DB: INSERT p-42; COMMIT
    W->>C: Invalidate key
    R->>C: GET product:p-42
    C-->>R: MISS -> có thể đọc bản mới
```

Điều quan trọng: **invalidation sau commit**, không xóa key quá sớm trước khi transaction thực sự hoàn tất.

### Cần invalidation những gì?

Khi tạo một sản phẩm:

- Negative cache của `productById`.
- Danh sách sản phẩm thuộc category có thể từ `FOUND([])` thành `FOUND([p-42])`.
- Bộ đếm/tổng hợp và search result liên quan.
- Caffeine L1 nếu cùng key có mặt ở nhiều JVM.
- Metadata/generation nếu chính sách consistency yêu cầu.

Một lệnh `DEL productById:p-42` ở Redis **không tự cập nhật** cache `categoryProducts:c-9` hoặc những bản Caffeine ở các instance khác.

### DELETE có thể tạo negative cache, nhưng phải chặn hồi sinh

Sau DELETE, một reader cũ đã đọc bản `FOUND` trước commit có thể ghi lại giá trị dương sau invalidation. Nếu hợp đồng yêu cầu chặn, dùng tombstone/source revision/generation đủ bền hoặc một đường kiểm tra nguồn phù hợp.

## 18. Race nguy hiểm: negative cache stale fill sau CREATE

Chỉ invalidation chưa đủ trong mọi tình huống:

```mermaid
sequenceDiagram
    participant R as Reader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis cache
    R->>DB: SELECT p-42
    DB-->>R: Không tồn tại (trước CREATE)
    W->>DB: INSERT p-42; COMMIT revision=18
    W->>C: DEL negative cache key
    R->>C: SET NOT_FOUND (về muộn)
    Note over C: Negative cache hồi sinh sau invalidation
```

Hậu quả: một người dùng vừa tạo sản phẩm có thể nhận 404 cho chính sản phẩm đó.

### Những mức bảo vệ có thể chọn

**Mức đơn giản — eventual consistency có hạn:** negative TTL ngắn, invalidation sau commit và đo độ trễ hiển thị. Chấp nhận một cửa sổ stale được mô tả rõ.

**Mức trung bình — phiên bản thế hệ:** các lượt load ghi theo một generation; CREATE nâng generation để loader từ generation trước không còn được chấp nhận. Cần nguồn lưu generation đủ tin cậy.

**Mức chặt — revision floor/tombstone/CAS:** sau commit, lưu mốc tối thiểu mà candidate phải đáp ứng; cache put so sánh nguyên tử và từ chối kết quả cũ. Với một đối tượng **chưa từng tồn tại**, nguồn không nhất thiết có revision riêng cho lần “không tìm thấy”; có thể dùng revision của tập dữ liệu/tenant/partition hoặc một token/epoch do hệ thống tạo với hợp đồng rõ ràng.

**Không giả định một `NOT_FOUND` luôn có `sourceRevision` tăng đơn điệu** nếu nguồn không thực sự cung cấp thông tin ấy.

### Một key đã bị xóa không chứa lịch sử

Giả sử reader cũ mang revision 17, consumer đã `DEL` value rev17 sau khi rev18 commit. Cache đang trống; chỉ so candidate với value hiện có không nhận ra rev17 đã cũ. Nếu cần bảo vệ mạnh, phải có **version floor còn tồn tại sau DEL** hoặc kiểm tra nguồn.

Với Redis Cluster, nhiều key tham gia một Lua/CAS phải cùng hash slot theo đúng hợp đồng key; và nếu version floor bị eviction/failover mất, cần phương án phục hồi từ nguồn đáng tin.

## 19. Đọc nhiều tầng: Redis miss khác Caffeine miss

Trong hệ thống:

```text
Request -> Caffeine L1 -> Redis L2 -> PostgreSQL
```

cần phân biệt:

- **Caffeine L1 miss:** không có entry hợp lệ **trong JVM này**.
- **Redis L2 miss:** không có entry hợp lệ tại vùng cache dùng chung.
- **Nguồn NOT_FOUND:** đối tượng thực sự không tồn tại theo query/authorization đã được xác minh.

Một flow hợp lệ:

```text
L1 miss -> L2 hit FOUND("")
    => trả chuỗi rỗng hợp lệ, có thể promote L1

L1 miss -> L2 hit FOUND([])
    => trả danh sách rỗng hợp lệ, không gọi DB

L1 miss -> L2 hit NOT_FOUND
    => negative cache hit; không gọi DB khi còn hạn và đúng scope

L1 miss -> L2 miss
    => đọc DB có giới hạn tải

L1 miss -> L2 timeout
    => CACHE_UNAVAILABLE; fallback theo policy, không coi là NOT_FOUND
```

**Không cho một wrapper Caffeine `Optional.empty` nuốt sự khác biệt giữa “Redis không có key” và “Redis có negative value”.** Nếu cần, cache type `DomainLookup` rõ ràng thay vì một `Optional<Product>` không có metadata.

### Giữ hard deadline từ nguồn

Nếu Redis L2 chứa `NOT_FOUND` được xác nhận 4 giây trước với hard deadline 5 giây, L1 không được promote nó và đặt TTL 30 giây rồi trả 404 thêm nửa phút. Giữ `hardExpiresAt` hoặc giới hạn thời gian cư trú L1 theo **thời gian còn lại**.

Tương tự, một `FOUND([])` vừa copy từ L2 **không phải** được xác minh lại ở DB. Không đặt lại thời điểm nguồn được xác nhận chỉ vì copy qua tầng.

## 20. Redis Cluster, failover và lỗi mạng không được biến thành rỗng

Ứng dụng có thể gặp:

- `MOVED`: slot đã đổi owner.
- `ASK`: redirect tạm khi di chuyển slot.
- `TRYAGAIN`: tình huống tạm thời cần retry có giới hạn.
- `CLUSTERDOWN`: cluster không sẵn sàng phục vụ theo trạng thái cluster.
- `READONLY`, connection reset, timeout sau failover.
- `WRONGTYPE` khi dùng nhầm lệnh cho kiểu key.
- Deserialization error khi key schema đổi.
- Redis trả nil hợp lệ khi key thực sự vắng mặt.

Chỉ trường hợp cuối mới là **cache miss thông thường**. Một Cluster-aware client nên xử lý routing/redirect phù hợp trong **timeout và retry budget**. Khi hết ngân sách, báo `CACHE_UNAVAILABLE` thay vì return `null` chung.

### Vì sao fallback cần giới hạn?

Giả sử 12.000 GET/s, phần cache hit tại Caffeine là 80%. Redis L2 nhận khoảng:

\[
12.000\times(1-0{,}80)=2.400\ \text{GET/s}
\]

Nếu Redis outage và ứng dụng coi tất cả là miss rồi gửi DB 2.400 request/s, nhưng DB chỉ chịu an toàn 300 load/s, nguồn có nguy cơ bị quá tải gấp nhiều lần.

Cần:

- Timeout ngắn phù hợp SLO.
- Single-flight theo key.
- Bulkhead/concurrency limiter cho nguồn.
- Queue hữu hạn, rate limit và retry với backoff/jitter.
- Chỉ trả dữ liệu stale **trong giới hạn được phép**.
- Trả lỗi/degraded response khi không thể xác minh nguồn và hợp đồng không cho phép stale.

**Redis lỗi là một trạng thái hạ tầng, không phải một giá trị nghiệp vụ.**

## 21. `MGET` và pipeline: phân biệt từng phần tử kết quả

Khi đọc nhiều key String:

```redis
MGET demo:absent demo:empty demo:text
```

Kết quả theo thứ tự tương ứng có ba trạng thái:

```text
[ nil, "", "hello" ]
```

Một adapter batch phải giữ **vị trí key** và giữ nil/empty khác nhau. Nếu chuyển tất cả bằng:

```java
String normalized = value == null ? "" : value;
```

thì mất khả năng phân biệt miss và empty. Nếu chuyển các kết quả vào `Map` nhưng bỏ phần tử nil, cần xác định rõ **key bị bỏ qua là miss**, không đồng nghĩa đã có value rỗng.

### Với Redis Cluster

Các key trong `MGET` có thể thuộc **khác hash slot**. Lệnh nhiều key gửi nguyên như một thao tác Redis Cluster tiêu chuẩn phải tuân thủ ràng buộc cùng slot; một số client có thể **tách nhóm request per slot**, nhưng không được suy ra đó là một phép đọc snapshot nguyên tử trên toàn cụm.

Nếu các key không cùng slot, có thể chọn **GET song song có giới hạn** hoặc API batch của driver với semantics được kiểm chứng. Đừng dùng `CROSSSLOT`/redirect failure như tín hiệu “tất cả key đều vắng mặt”.

### Pipeline và lỗi từng lệnh

Một pipeline có thể trả kết quả không đồng nhất: value, nil, lỗi cho từng command. Khi Redis/network lỗi giữa chừng, không được bù những phần chưa có phản hồi thành `""` hoặc `NOT_FOUND`; cần biểu diễn **UNAVAILABLE/UNKNOWN** theo lệnh hoặc toàn batch tùy hợp đồng.

## 22. Cache stampede với kết quả rỗng và negative result

Một hot query luôn trả `[]` có thể gây DB overload nếu code viết:

```text
cachedRows = redis.get(queryKey)
if cachedRows is null or cachedRows is empty:
    return db.query(query)
```

Dù Redis đang lưu `[]` hợp lệ, ứng dụng vẫn truy vấn DB ở **mọi request**.

Nếu 5.000 request/giây cùng query rỗng, đó là **5.000 lượt load vô ích**. Cache đúng `FOUND([])` với TTL và invalidation phù hợp có thể giảm nguồn xuống chỉ những lần thật sự cần xác minh lại.

### Khi key thực sự miss

Trong một JVM, Caffeine `cache.get(key, loader)` hoặc `LoadingCache` có thể gộp nạp cùng key. Trong nhiều JVM, vẫn có thể có một leader mỗi JVM. Redis L2 giúp chia sẻ kết quả sau khi một leader ghi, nhưng **không tự gộp những cache miss xảy ra đồng thời**.

Phương án tùy chi phí:

- Local single-flight khi nhiều thread cùng key trên một JVM.
- Redis shared negative cache/empty-hit để tăng reuse toàn cụm.
- Distributed single-flight khi nguồn rất đắt hoặc nhiều JVM đồng thời miss.
- TTL jitter nếu nhiều key hết hạn cùng lúc.
- Refresh trước hạn nếu nghiệp vụ cho phép và có hard deadline.
- Backpressure khi nguồn lỗi hoặc query cache bị bypass.

**Không phải cứ negative caching thì TTL càng dài càng tốt.** Một `NOT_FOUND` cũ có thể làm người dùng không thấy sản phẩm mới; phải cân bằng source load với freshness SLO.

## 23. Cách kiểm tra trạng thái trong test và công cụ debug

Một bảng test nhỏ có thể chuẩn bị bằng Redis:

```redis
DEL test:missing test:empty test:spaces test:zero test:false test:jsonNull test:emptyArray
SET test:empty "" EX 60
SET test:spaces " " EX 60
SET test:zero "0" EX 60
SET test:false "false" EX 60
SET test:jsonNull "null" EX 60
SET test:emptyArray "[]" EX 60
```

Kiểm tra:

| Key | Có Redis key? | Raw `GET` | Hành vi adapter |
| --- | --- | --- | --- |
| `test:missing` | Không | nil | MISS |
| `test:empty` | Có | `""` | HIT_EMPTY |
| `test:spaces` | Có | `" "` | HIT_VALUE, không tự coi là missing |
| `test:zero` | Có | `"0"` | HIT_VALUE |
| `test:false` | Có | `"false"` | HIT_VALUE |
| `test:jsonNull` | Có | `"null"` | HIT_VALUE raw; bước JSON decode riêng |
| `test:emptyArray` | Có | `"[]"` | HIT_VALUE; nếu giải mã JSON thì array rỗng |

### Test TTL và eviction

- Với `PTTL` gần 0, xác minh rằng entry có thể hết hạn ngay giữa hai lệnh.
- Với `PTTL=-1`, tìm đường ghi thiếu TTL và sửa theo policy; không tự cho rằng value tồn tại mãi là hợp lệ.
- Dưới `maxmemory`/eviction, một key từng có value rỗng có thể biến thành **MISS** trước TTL.
- Khi value rỗng được viết lại với `SET`, kiểm tra TTL có bị reset/bỏ mất không.

### Test Redis Hash

```redis
HSET test:hash field ""
HGET test:hash field
HEXISTS test:hash field
HGET test:hash absent
HEXISTS test:hash absent
HGETALL test:missingHash
```

Xác minh kết quả `HGET` field rỗng khác nil, nhưng `HGETALL` cho key vắng mặt không chứa một marker riêng “key missing”.

### Test adapter không dựa vào cách in terminal

Test nên so kiểu/value từ **Redis client thật** (hoặc test integration với Redis) chứ không dựa vào chuỗi `redis-cli` hiển thị `(nil)`, `""` hoặc dòng trống. Những biểu diễn hiển thị không phải là API contract của ứng dụng.

## 24. JUnit kiểm tra StringRedisTemplate với Redis thật

Một integration test có thể chạy với Redis Testcontainers hoặc Redis thử nghiệm có cấu hình rõ, sau đó gọi `StringRedisTemplate`:

```java
@Test
void distinguishesAbsentKeyFromEmptyString() {
    String absent = "test:absent:" + UUID.randomUUID();
    String empty = "test:empty:" + UUID.randomUUID();

    try {
        redis.delete(absent);
        redis.opsForValue().set(empty, "", Duration.ofSeconds(30));

        assertNull(redis.opsForValue().get(absent));
        assertEquals("", redis.opsForValue().get(empty));

        assertEquals(Boolean.FALSE, redis.hasKey(absent));
        assertEquals(Boolean.TRUE, redis.hasKey(empty));
    } finally {
        redis.delete(List.of(absent, empty));
    }
}
```

Đoạn code cần imports/JUnit, `redis` là `StringRedisTemplate` được injection vào test, và môi trường Redis thực tế. Hai phép `GET`/`hasKey` chỉ chứng minh trạng thái trong test ổn định, **không tạo snapshot nguyên tử** nếu có writer đồng thời.

Một test khác nên bảo đảm **JSON null không bị coi là miss** nếu ứng dụng cho phép nó:

```java
@Test
void literalJsonNullIsNotRedisNil() {
    String key = "test:json-null:" + UUID.randomUUID();
    try {
        redis.opsForValue().set(key, "null", Duration.ofSeconds(30));
        String raw = redis.opsForValue().get(key);

        assertNotNull(raw);       // Redis key có tồn tại
        assertEquals("null", raw); // raw string có bốn ký tự
    } finally {
        redis.delete(key);
    }
}
```

Không cần test tuần tự `Thread.sleep(60_000)` để kiểm TTL: dùng TTL ngắn có kiểm soát, clock/test fixture phù hợp hoặc chương trình fault injection cho deadline logic. Các test về concurrency nên dùng latch/barrier để ép các thời điểm đọc, CREATE, invalidation và stale fill.

## 25. Quan sát: cần tách hit rỗng, hit âm và lỗi

Nếu chỉ có một metric `cache_hit_rate`, hệ thống có thể che giấu các vấn đề:

- Hit của `FOUND([])` có thể là thành công giúp tránh query DB.
- Hit của `NOT_FOUND` có thể là thành công tối ưu, nhưng TTL quá dài khiến 404 sai sau CREATE.
- Redis timeout bị log như miss sẽ **làm sai hit rate** và không thể phân biệt cache outage.
- Invalid JSON bị coi như empty có thể gây sai response mà hit rate vẫn đẹp.

Metrics nên có:

| Metric | Ý nghĩa |
| --- | --- |
| `redis_cache_lookup_total{outcome="hit_found"}` | Hit chứa giá trị nghiệp vụ hợp lệ |
| `redis_cache_lookup_total{outcome="hit_empty"}` | Hit value rỗng/collection rỗng theo định nghĩa region |
| `redis_cache_lookup_total{outcome="hit_not_found"}` | Negative cache hit |
| `redis_cache_lookup_total{outcome="miss"}` | Redis không có entry hợp lệ |
| `redis_cache_lookup_total{outcome="unavailable"}` | Timeout/connection/cluster failure sau budget |
| `redis_cache_decode_failure_total` | Value tồn tại nhưng không giải mã/validate được |
| `cache_negative_write_total` | Negative entries được ghi |
| `cache_negative_stale_detected_total` | Đối chiếu thấy NOT_FOUND nhưng nguồn nay FOUND |
| `cache_load_total{result="found/empty/not_found/error"}` | Load nguồn theo kết quả nghiệp vụ |
| `cache_load_duration_seconds` p95/p99 | Chi phí nạp nguồn |
| `source_query_qps` | Tải nguồn sau thay đổi logic cache |
| `redis_evicted_keys` / memory | Key rơi do dung lượng |
| `commit_to_visible_lag` | Thời gian sau commit để người dùng nhìn thấy bản mới |

**Không lấy raw key, tenantId hoặc actorId làm nhãn metric vô hạn**. Phân nhóm theo cache region, trạng thái và endpoint; chỉ top-K sampling giới hạn khi cần điều tra hot key.

### Hai tỷ lệ cần tính riêng

\[
\text{CacheHitRate}
=\frac{H_{\text{found}}+H_{\text{empty}}+H_{\text{not-found}}}
{H_{\text{found}}+H_{\text{empty}}+H_{\text{not-found}}+M}
\]

Đây là hit rate cho các lần đọc **có kết quả xác định** trong một cache region. Các lần `UNAVAILABLE`/decode error nên được báo riêng; không âm thầm cộng vào `M`.

\[
\text{NegativeHitShare}
=\frac{H_{\text{not-found}}}
{H_{\text{found}}+H_{\text{empty}}+H_{\text{not-found}}}
\]

Tỷ lệ negative-hit cao có thể đúng với workload kiểm tra ID không tồn tại, hoặc là dấu hiệu bot/scan/namespace sai. Cần kết hợp **freshness SLO** và nguồn truy cập.

## 26. Các anti-pattern thường gặp

### Anti-pattern A — dùng `null` cho quá nhiều ý nghĩa

```java
ProductView find(String key) {
    try {
        return redisRead(key); // null nghĩa là miss?
    } catch (Exception ex) {
        return null;           // null nghĩa là lỗi nữa?
    }
}
```

Code gọi không biết `null` là **Redis miss, source not found, JSON null hay Redis unavailable**. Sửa bằng outcome type và domain state tường minh.

### Anti-pattern B — trả `[]` khi Redis lỗi

```text
GET cache -> timeout
catch -> return []
API trả 200 []
```

Hệ thống đã báo một kết quả nghiệp vụ **có vẻ đúng nhưng có thể sai**. Nếu contract không cho phép degraded empty response được đánh dấu tường minh, phải fallback trong giới hạn hoặc trả lỗi.

### Anti-pattern C — `value.isBlank()` ⇒ miss

Một mô tả sản phẩm `""` hoặc `" "` có thể hợp lệ. Phân biệt **raw presence** với **business validation**; không dùng `isBlank()` cho cả hai.

### Anti-pattern D — empty list luôn là NOT_FOUND

Truy vấn danh sách thành công và không có phần tử thường trả `200 []`. Mã hóa nó thành `NOT_FOUND` có thể khiến API trả nhầm `404` và làm sai metrics.

### Anti-pattern E — dùng chung negative cache cho mọi tenant

Một người dùng không thấy dữ liệu không có nghĩa mọi người dùng đều không thấy. Phân tách scope và kiểm tra quyền.

### Anti-pattern F — cache lỗi DB như negative entry

DB timeout chưa xác nhận không tồn tại. Negative caching chỉ được thực hiện từ **kết quả nguồn hợp lệ**.

### Anti-pattern G — TTL âm quá dài và không invalidation

Sau CREATE, cached `NOT_FOUND` che dữ liệu mới. Chọn negative TTL có căn cứ, invalidate sau commit, đo commit-to-visible.

### Anti-pattern H — dùng `EXISTS` sau `GET` để “sửa” mọi null

Thêm network round-trip và vẫn có race. Nếu serializer làm mất sự phân biệt, sửa **hợp đồng serialization/envelope**.

### Anti-pattern I — coi giá trị rỗng là vô giá trị nên không cache

Một `FOUND([])` có thể là kết quả truy vấn tốn 200 ms và được hỏi hàng nghìn lần/giây. Không cache nó có thể gây stampede.

### Anti-pattern J — quên trạng thái Redis Cluster

`MOVED`, `ASK`, timeout và lỗi serializer không đồng nghĩa Redis nil. Dùng client đúng topology và phân loại failure.

## 27. Ma trận kiểm thử tính đúng đắn

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Redis key chưa từng được tạo | Cache MISS |
| Redis key chứa `""` | Cache HIT_EMPTY hoặc HIT_VALUE chứa chuỗi rỗng, không gọi DB vì “rỗng” |
| Redis key chứa `" "` | Có value; không tự coi là miss |
| Redis key chứa `"0"` | Có value; số 0 là dữ liệu hợp lệ |
| Redis key chứa `"false"` | Có value, khác Redis nil |
| Redis key chứa `"null"` | Có key; decode JSON null không được tự biến thành miss |
| Redis key chứa `"[]"` | Có key; empty list result hợp lệ |
| Redis key chứa `"{}"` | Có key; empty object khác key vắng mặt |
| `STRLEN` trả 0 | Không suy ra sự tồn tại của key |
| `HGET` field rỗng | Trả chuỗi rỗng, `HEXISTS` trả 1 |
| `HGET` field không tồn tại | Trả nil, `HEXISTS` trả 0 |
| `HGETALL` key vắng mặt | Kết quả rỗng, không tự biết business state |
| `PTTL` trả -2 | Key không tồn tại tại thời điểm kiểm tra |
| `PTTL` trả -1 | Key tồn tại không TTL; điều tra policy |
| Key hết hạn ngay sau `GET` | Đường đọc xử lý theo freshness/hard deadline |
| Redis connection timeout | UNAVAILABLE, không phải NOT_FOUND |
| `WRONGTYPE` | Error/bug schema, không phải empty result |
| JSON deserialize lỗi | Decode failure; không mạo nhận business NOT_FOUND |
| Spring `@Cacheable` trả `null` | Kiểm chứng cache-null policy thực tế |
| Spring `Optional.empty()` | Kiểm chứng unwrapping/serializer và negative semantics |
| Redis negative cache sau CREATE | Invalidate hoặc TTL bảo đảm freshness SLO |
| Loader cũ điền NOT_FOUND sau CREATE | Stale-fill guard hoặc hợp đồng stale giới hạn |
| Caffeine L1 promote negative gần hết hạn | Không kéo dài hard deadline |
| Hai tenant có cùng product ID | Không lẫn negative/positive cache |
| Quyền user bị thu hồi | Authorization vẫn chạy trước cache hit |
| Nhiều JVM cùng miss negative hot key | Single-flight/backpressure bảo vệ nguồn |
| Redis eviction trước TTL | Cache miss, không tự trả 404 |
| MGET chứa nil và empty | Adapter giữ vị trí và phân biệt từng phần tử |
| Redis Cluster CROSSSLOT/redirect | Không mạo nhận nil cho các key |
| Cache value hợp lệ nhưng source revision cũ | Freshness/version policy xử lý đúng |

Nên có integration test **đọc dữ liệu thật qua Redis và serializer thật**, cộng test race bằng latch/barrier. Một unit test chỉ mock `redis.get` trả `null` không chứng minh đường JSON null, negative cache hoặc Redis Cluster hoạt động đúng.

## 28. Bài tập: API catalog có giá trị rỗng, sản phẩm mới và Redis outage

Một API có:

```text
12 Spring Boot instances
Caffeine L1: TTL=10s
Redis L2: TTL positive=60s
PostgreSQL: authoritative source

Sản phẩm p-10:
    Tồn tại, description=""

Truy vấn category c-9:
    Thành công, trả [] vì chưa có sản phẩm

Sản phẩm p-404:
    Chưa tồn tại tại T=0
    Được tạo ở T=3s

Redis:
    Có lúc timeout 200ms trên một số shard

Traffic:
    GET /products/p-404: 4.000 req/s
    GET /categories/c-9/products: 2.000 req/s

Yêu cầu:
    Không trả 404 sai quá giới hạn freshness nghiệp vụ
    Không chuyển Redis failure thành NOT_FOUND
    Không để negative miss làm PostgreSQL quá tải
```

### Câu hỏi

1. Redis `GET` một key chưa tồn tại khác `GET` key chứa `""` như thế nào ở RESP2?
2. Mô tả `""` của p-10 có phải cache miss không? Nếu code dùng `isBlank()` thì có nguy cơ gì?
3. Query c-9 trả `[]` nên biểu diễn `FOUND([])` hay `NOT_FOUND`? Vì sao?
4. Nếu p-404 hiện chưa có ở DB, nên lưu negative cache như thế nào? TTL nên cân nhắc gì?
5. Khi p-404 được CREATE ở T=3s, cần invalidation những key nào ngoài `productById`?
6. Nếu một reader đã nhận `NOT_FOUND` từ DB trước T=3s nhưng ghi vào Redis sau event invalidation, xử lý ra sao?
7. Nếu Redis timeout, vì sao `catch(Exception) { return null; }` nguy hiểm?
8. Nếu `StringRedisTemplate` đọc chuỗi `"null"`, Java nhận gì trước bước JSON deserialize?
9. Với Spring `@Cacheable(unless="#result == null")`, liệu mặc định đã có negative caching hữu hạn TTL chưa?
10. `HGETALL` trả map rỗng có chứng minh hash key tồn tại nhưng không có field không?
11. Nếu 4.000 request/s cùng hỏi p-404 và DB load 100 ms, khoảng bao nhiêu request có thể đến trước khi một loader hoàn tất?
12. Nếu 12 JVM mỗi JVM có single-flight nhưng không có coordination toàn cụm, vẫn có thể có bao nhiêu loader cho một wave miss cùng key?
13. Nếu Redis L2 chứa `NOT_FOUND` còn 2 giây TTL, Caffeine L1 có thể cache kết quả âm 10 giây mới được không?
14. Cần theo dõi những metric nào để phân biệt negative-hit rate tăng vì bot với Redis availability giảm?

### Hướng giải gợi ý

**Raw Redis:** `GET missing` trả nil, `GET empty` trả String độ dài 0; hai trạng thái khác nhau. `STRLEN=0` không phân biệt được chúng. JSON `[]`, `{}` và `null` là những văn bản/value có mặt trong Redis khi được lưu như String.

**Nghiệp vụ:** p-10 là `FOUND` với mô tả rỗng, c-9 là `FOUND([])`, p-404 có thể là `NOT_FOUND` ngắn hạn nếu source xác nhận. CREATE p-404 làm invalidation bản âm, các danh sách dẫn xuất và những bản sao L1. Không biến timeout thành negative value.

**Tải nguồn:** với 4.000 req/s và 100 ms, ước lượng khoảng:

\[
4.000\times0{,}1=400\text{ request}
\]

đến trước khi một load hoàn tất. Local single-flight ở 12 JVM có thể giảm còn khoảng **12 lượt load** cho một wave lý tưởng, nhưng không bảo đảm một lượt load toàn cụm; Redis L2/shared marker hoặc distributed coalescing có thể giảm thêm nếu cần.

**TTL hai tầng:** bản `NOT_FOUND` ở L2 còn 2 giây thì L1 không được đặt lại hard freshness thành 10 giây. Giữ `hardExpiresAt` từ nguồn/lần xác nhận âm.

**Metrics:** hit_found/hit_empty/hit_not_found, miss, unavailable, decode error, source QPS, negative stale, cache eviction, p95/p99, commit-to-visible; tất cả nên được quan sát theo region và workload với label cardinality hữu hạn.

### Checklist triển khai

- [ ] Phân biệt Redis nil với chuỗi rỗng 0 byte theo client protocol.
- [ ] Phân biệt `FOUND("")`, `FOUND([])`, `NOT_FOUND` và `MISS`.
- [ ] Không dùng `STRLEN=0` hoặc truthiness làm kiểm tra miss.
- [ ] Không nhầm JSON `null` với Redis nil sau serialization.
- [ ] Hash field không tồn tại khác field có value rỗng; hiểu giới hạn `HGETALL`.
- [ ] Có envelope/version/schema và serializer thống nhất khi nghiệp vụ cần nhiều trạng thái.
- [ ] Spring null caching/`Optional.empty` được kiểm thử với cache manager thật.
- [ ] Negative cache TTL ngắn có căn cứ và invalidation sau CREATE/DELETE.
- [ ] Có cơ chế xử lý stale fill nếu freshness SLO yêu cầu.
- [ ] Cache key gồm tenant và các chiều ảnh hưởng kết quả.
- [ ] Authorization không bị bỏ qua vì cache hit.
- [ ] Redis unavailable/WRONGTYPE/decode failure không bị biến thành `NOT_FOUND`.
- [ ] Có single-flight/backpressure cho negative hot keys.
- [ ] L1 không kéo dài hard deadline của giá trị rỗng/âm lấy từ L2.
- [ ] Theo dõi riêng hit_empty, hit_not_found, miss, unavailable và source QPS.
- [ ] Đã test key thiếu/rỗng/JSON null, Redis outage, CREATE race và multi-instance.

## Kết luận

**Không tồn tại trong Redis, tồn tại với giá trị rỗng và không tồn tại trong nghiệp vụ là ba khái niệm khác nhau.** `GET` một key vắng mặt trả nil, còn `GET` một key chứa `""` trả giá trị có độ dài 0; `[]`, `{}`, `"null"`, `0` và `false` đều có thể là dữ liệu hợp lệ. Redis chỉ cho biết **trạng thái lưu trữ**. Việc đối tượng có thật trong database, truy vấn thành công nhưng không có kết quả hoặc user không được phép truy cập phải được quyết định ở tầng nghiệp vụ.

Một thiết kế cache đáng tin cần giữ riêng **HIT_FOUND, HIT_EMPTY, HIT_NOT_FOUND, MISS, UNAVAILABLE**; sử dụng envelope/serializer có hợp đồng rõ, negative TTL/invalidation phù hợp, key đúng tenant và kiểm tra quyền bắt buộc. Khi có nhiều JVM hoặc Redis L2/Caffeine L1, phải giữ hard deadline, chặn stale fill khi cần và bảo vệ nguồn bằng single-flight/backpressure. Đánh giá bằng **tải nguồn, p95/p99, hit/miss/negative-hit, lỗi Redis và độ trễ phản ánh thay đổi**, thay vì coi mọi `null` hoặc chuỗi rỗng là một câu trả lời giống nhau.
