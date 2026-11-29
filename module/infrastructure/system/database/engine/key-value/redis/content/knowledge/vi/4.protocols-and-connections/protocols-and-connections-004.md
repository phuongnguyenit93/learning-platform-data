# Phân biệt chuỗi rỗng, giá trị null và khóa không tồn tại trong Redis

## 1. Vì sao đây là vấn đề của cả dữ liệu lẫn giao thức?

Redis lưu dữ liệu khóa–giá trị và cung cấp lệnh truy cập qua giao thức RESP (*Redis Serialization Protocol*). Khi một ứng dụng Java gọi `GET`, kết quả có thể là chuỗi rỗng `""` hoặc giá trị Java `null`. Hai kết quả này **không có cùng ý nghĩa**. Đồng thời, một phản hồi null trên đường truyền cũng không phải lúc nào có nghĩa khóa được hỏi không tồn tại: mỗi lệnh có quy ước trả kết quả riêng.

Đây là kiến thức nền cho module `DATABASE_ENGINE_KEY_VALUE_REDIS`: làm việc với String, Hash, Set, Sorted Set, Streams, TTL, cache, transaction và Java client. Chỉ cần nhầm một chuỗi rỗng với khóa không tồn tại, ứng dụng có thể bỏ qua dữ liệu hợp lệ, ghi đè cache, áp dụng sai giá trị mặc định hoặc xử lý sai điều kiện tạo khóa.

Sau bài học, bạn cần:

- Phân biệt **khóa tồn tại với chuỗi rỗng**, **khóa không tồn tại** và **phản hồi null** của Redis.
- Nhận dạng RESP2 null bulk string, RESP3 null và empty bulk string.
- Biết cách kiểm tra trạng thái qua `GET`, `EXISTS`, `TYPE`, `TTL` và các lệnh trên Hash.
- Hiểu vì sao null có thể là **kết quả của lệnh**, không nhất thiết là một giá trị đã lưu.
- Ánh xạ chính xác kết quả sang Java/Lettuce và thiết kế cache tránh race condition.

## 2. Ba khái niệm thường bị trộn lẫn

Xét khóa `profile:42:nickname` và lệnh `GET profile:42:nickname`:

| Tình huống | Trạng thái thực tế trong Redis | Phản hồi từ `GET` | Ý nghĩa |
|---|---|---|---|
| **Khóa tồn tại, giá trị rỗng** | Có key kiểu String, chứa **0 byte** | Empty bulk string | Dữ liệu có tồn tại, nội dung hợp lệ là chuỗi rỗng |
| **Khóa không tồn tại** | Không có key ở thời điểm lệnh đọc; có thể chưa từng tạo, đã xóa hoặc đã hết hạn | Null reply | Không tìm thấy giá trị String tương ứng |
| **Ứng dụng muốn lưu “null”** | Redis String **không có một giá trị null riêng** để lưu bằng `SET` | Tùy cách ứng dụng mã hóa | Phải quyết định xóa key hoặc lưu một quy ước dữ liệu khác |

Hai trạng thái đầu khác nhau ngay ở phía server:

```text
Key: profile:42:nickname
    |
    +-- Có key ----> Type: string, length: 0 ----> GET trả chuỗi ""
    |
    +-- Không có key ---------------------------> GET trả null reply
```

**Nguyên tắc quan trọng:** Redis không lưu “giá trị null” như một kiểu String độc lập. “Null” trong RESP thường là **tín hiệu không có kết quả tương ứng** do một lệnh trả về. Một giá trị kiểu JSON null (nếu dùng RedisJSON) hoặc chuỗi ký tự `"null"` là các dạng dữ liệu khác, cần xét riêng.

### 2.1. Chuỗi rỗng vẫn là dữ liệu có thật

Ví dụ:

```redis
SET profile:42:nickname ""
GET profile:42:nickname
EXISTS profile:42:nickname
TYPE profile:42:nickname
STRLEN profile:42:nickname
```

Redis lưu một **String có độ dài 0**. `GET` trả chuỗi rỗng, `EXISTS` trả `1`, `TYPE` trả `string`, `STRLEN` trả `0`. Chuỗi rỗng có thể mang nghĩa nghiệp vụ cụ thể, chẳng hạn người dùng chủ động xóa biệt danh trong biểu mẫu nhưng bản ghi cache vẫn tồn tại.

Không nên dùng phép kiểm tra “giá trị có ký tự không?” để thay thế “key có tồn tại không?”. Một String rỗng vẫn chiếm một key trong Redis, có thể được cấu hình TTL và chịu tác động của eviction.

### 2.2. Khóa không tồn tại là trạng thái của keyspace

Một key có thể vắng mặt vì chưa tạo, vừa `DEL`, hết TTL, bị eviction khi Redis cần bộ nhớ hoặc bị tác động bởi thao tác khác. Đối với `GET` tại thời điểm thực thi, các nguyên nhân này đều có thể cho **cùng một phản hồi null**.

```redis
DEL profile:42:nickname
GET profile:42:nickname
EXISTS profile:42:nickname
TYPE profile:42:nickname
```

Sau `DEL`, `GET` trả null, `EXISTS` trả `0` và `TYPE` trả `none`. Chính phản hồi `GET` **không nói rõ lý do** key vắng mặt, cũng không phân biệt key chưa từng tồn tại với key vừa hết hạn.

### 2.3. Chữ “null” không mặc nhiên là null của Redis

```redis
SET profile:42:nickname null
GET profile:42:nickname
STRLEN profile:42:nickname
```

Lệnh `SET ... null` trong `redis-cli` lưu **bốn ký tự** `n`, `u`, `l`, `l`. `GET` trả chuỗi `"null"`, còn `STRLEN` trả `4`. Cách viết `SET key ""` mới lưu chuỗi rỗng; `DEL key` mới đưa khóa về trạng thái không tồn tại.

Trong thư viện Java, truyền tham số `null` vào hàm `set(key, value)` **không phải** cách chuẩn để yêu cầu Redis xóa khóa hoặc lưu null: client/codec có thể từ chối tham số này. Hãy gọi `DEL` khi muốn xóa key, hoặc thống nhất một định dạng dữ liệu rõ ràng khi nghiệp vụ thực sự cần lưu trạng thái “chưa có giá trị”.

## 3. Redis biểu diễn empty string và null như thế nào trong RESP?

RESP cho phép Redis truyền thông tin kết quả qua TCP với định dạng phân loại rõ ràng. Đối với String được trả về bằng `GET`, **độ dài dữ liệu** là điều quyết định: dữ liệu 0 byte khác với một phản hồi null.

### 3.1. RESP2: null bulk string khác empty bulk string

Trong ví dụ sau, chuỗi ký tự `\r\n` biểu thị hai byte kết thúc dòng **CR LF** trên đường truyền; dấu gạch chéo được viết để dễ đọc:

| Trường hợp | Biểu diễn RESP2 | Diễn giải |
|---|---|---|
| `GET` trả String `"abc"` | `$3\r\nabc\r\n` | Bulk string dài 3 byte |
| `GET` trả String rỗng `""` | `$0\r\n\r\n` | Bulk string có **độ dài bằng 0** |
| `GET` trả không có giá trị | `$-1\r\n` | **Null bulk string**, không chứa dữ liệu |

Các khung phản hồi, với ký tự điều khiển đã được biểu diễn bằng chuỗi escape:

```text
Chuỗi "abc":
$3\r\nabc\r\n

Chuỗi "":
$0\r\n\r\n

Không có giá trị:
$-1\r\n
```

Ở đây, `$` là ký hiệu bulk string trong RESP2; `3` hay `0` là số byte dữ liệu theo sau, còn `-1` là dấu hiệu null. Không được coi `$0` và `$-1` là cùng một trạng thái. Redis String có thể chứa dữ liệu nhị phân, kể cả CR/LF hoặc byte 0; độ dài do giao thức khai báo, không được suy ra bằng cách cắt chuỗi tại ký tự xuống dòng trong phần dữ liệu.

### 3.2. RESP3: null là một kiểu phản hồi riêng

RESP3 (được hỗ trợ từ Redis 6) bổ sung kiểu **Null** độc lập, ký hiệu:

```text
Không có giá trị:
_\r\n

Chuỗi rỗng vẫn là:
$0\r\n\r\n
```

Với ví dụ `GET` trên một String thiếu, client sử dụng RESP3 sẽ nhận Null reply. Một String tồn tại nhưng rỗng vẫn có thể được biểu diễn là bulk string độ dài 0. RESP3 cũng có kiểu Map, Set, Boolean… nên **kiểu của toàn bộ phản hồi** phải được giải mã theo giao thức và theo lệnh, không ép tất cả thành text.

Có thể yêu cầu dùng RESP3 bằng `HELLO 3` trên kết nối hỗ trợ, hoặc dùng tùy chọn `-3` của `redis-cli`:

```bash
redis-cli -3 --no-raw GET profile:42:nickname
```

Giao thức mà client dùng có thể là RESP2 hoặc RESP3 tùy khả năng Redis server, client library và cấu hình kết nối. Phân biệt null/empty **vẫn phải được giữ nguyên** sau khi client giải mã.

### 3.3. Null array, empty array và empty collection là câu chuyện khác

Trong RESP2, một **null array** có biểu diễn `*-1\r\n`, khác với **empty array** `*0\r\n`. Tương tự, ở RESP3, một kiểu tập hợp rỗng khác với Null. Điều này ảnh hưởng tới các lệnh trả danh sách/tập hợp:

- `LRANGE key 0 -1` trên danh sách không tồn tại thường trả **mảng rỗng**, không phải null bulk string.
- `HGETALL key` trên hash không tồn tại trả **kết quả tập hợp rỗng** (dạng mảng ở RESP2, map ở RESP3), không đồng nghĩa với `HGET` trả null.
- `BLPOP key timeout` hết thời gian chờ mà chưa lấy được phần tử có thể trả **null reply**; điều này phản ánh không có kết quả lấy phần tử trước deadline, không nhất thiết suy ra trạng thái key duy nhất hay nguyên nhân lịch sử.

Do đó, trước khi giải mã, luôn cần biết **lệnh đang gọi và kiểu phản hồi lệnh ấy quy định**.

## 4. Thực hành với redis-cli: nhìn thấy khác biệt

Ví dụ dưới đây dùng tên key có prefix `lesson:empty-null:` để không trộn với dữ liệu ứng dụng. Chỉ thực hành trong một Redis dành cho học tập:

```bash
redis-cli DEL lesson:empty-null:empty lesson:empty-null:missing lesson:empty-null:literal
redis-cli SET lesson:empty-null:empty ""
redis-cli SET lesson:empty-null:literal null

redis-cli --no-raw GET lesson:empty-null:empty
redis-cli --no-raw GET lesson:empty-null:missing
redis-cli --no-raw GET lesson:empty-null:literal

redis-cli EXISTS lesson:empty-null:empty
redis-cli EXISTS lesson:empty-null:missing
redis-cli STRLEN lesson:empty-null:empty
redis-cli STRLEN lesson:empty-null:missing
redis-cli TYPE lesson:empty-null:empty
redis-cli TYPE lesson:empty-null:missing
```

Kết quả logic mong đợi:

| Truy vấn | Kết quả | Kết luận |
|---|---|---|
| `GET ...:empty` | Chuỗi rỗng `""` | Có key, giá trị dài 0 byte |
| `GET ...:missing` | `(nil)` trên giao diện CLI | Không có giá trị String được trả về |
| `GET ...:literal` | `"null"` | Chuỗi gồm bốn ký tự |
| `EXISTS ...:empty` / `EXISTS ...:missing` | `1` / `0` | Chỉ kiểm tra sự hiện diện của key |
| `STRLEN ...:empty` / `STRLEN ...:missing` | `0` / `0` | **Cùng kết quả**, không phân biệt được key |
| `TYPE ...:empty` / `TYPE ...:missing` | `string` / `none` | Phân biệt kiểu key có thật và không có key |

Tùy chế độ hiển thị và phiên bản `redis-cli`, dấu ngoặc/ký hiệu in ra có thể khác. Chế độ `--raw` tối ưu cho xử lý đầu ra nhưng có thể khiến chuỗi rỗng và nil **đều khó quan sát bằng mắt** (chẳng hạn trông như dòng trắng). Khi cần phân tích chính xác, ưu tiên client hiểu kiểu RESP hoặc dùng `--no-raw`, không suy luận chỉ từ việc terminal in ra mấy ký tự.

**Đối chứng có chủ đích:**

```bash
redis-cli SET lesson:empty-null:empty "not-empty" NX
redis-cli --no-raw GET lesson:empty-null:empty
redis-cli EXISTS lesson:empty-null:empty
```

Vì key `...:empty` **đã tồn tại dù giá trị rỗng**, `SET ... NX` không ghi đè. Lệnh `SET ... NX` trong trường hợp điều kiện thất bại trả null (nếu không dùng tùy chọn làm thay đổi kiểu kết quả), nhưng `EXISTS` vẫn là `1`. Đây là ví dụ rõ ràng rằng **null reply không tự động có nghĩa khóa đích không tồn tại**: với `SET NX`, null lại biểu thị điều kiện “chỉ ghi khi chưa có key” đã không thỏa.

## 5. Đọc kết quả theo ngữ nghĩa của từng lệnh

Không thể có một quy tắc “gặp null nghĩa là khóa chưa tồn tại” áp dụng cho mọi lệnh Redis. Các nhóm lệnh có cách trả kết quả khác nhau.

| Lệnh / thao tác | Khi dữ liệu cần đọc không có | Khi tồn tại nhưng String/field rỗng | Lưu ý |
|---|---|---|---|
| `GET k` | Null reply nếu key String không tồn tại | Trả `""` | Nếu `k` là loại dữ liệu không phải String, trả lỗi `WRONGTYPE` |
| `MGET k1 k2 ...` | Một phần tử null ở đúng vị trí key thiếu | Phần tử `""` tương ứng | **Key không phải String cũng cho phần tử null**, không thể suy ra nó vắng mặt |
| `EXISTS k` | Số `0` | Số `1` | Chỉ xét hiện diện, không xét nội dung rỗng |
| `TYPE k` | `none` | `string` | Có thể trả `hash`, `list`… cho kiểu khác |
| `STRLEN k` | Số `0` | Số `0` | Không đủ để kiểm tra tồn tại |
| `HGET h field` | Null nếu hash/field không có | `""` nếu field lưu chuỗi rỗng | Không phân biệt hash thiếu hay field thiếu chỉ từ `HGET` |
| `HEXISTS h field` | Số `0` | Số `1` | Kiểm tra field; hash không có cũng trả `0` |
| `ZSCORE z member` | Null nếu member không có | Không áp dụng chuỗi rỗng theo nghĩa giá trị String | Score là số được biểu diễn bằng kết quả của lệnh |
| `SISMEMBER s member` | Số `0` nếu member vắng mặt | Không áp dụng | Không trả null cho trường hợp member không có |
| `SET k v NX` | Nếu key chưa có: ghi và trả `OK` | Nếu key đã có: không ghi và trả null | Null là **kết quả điều kiện thất bại**, không phải kết quả `GET` |

### 5.1. Một điểm bất ngờ của MGET

Với các key:

```redis
SET lesson:multi:empty ""
LPUSH lesson:multi:list "a"
MGET lesson:multi:empty lesson:multi:missing lesson:multi:list
```

`MGET` trả một mảng có ba phần tử: chuỗi rỗng, null và null. Phần tử thứ ba null là vì `lesson:multi:list` là **List**, không phải String. Redis quy ước `MGET` trả null cho key thiếu **hoặc** key có kiểu không phải String, thay vì trả lỗi cả lệnh như `GET` trên một List.

Vì vậy, nếu dùng `MGET` trong cache, hãy thống nhất schema key và namespace, kiểm tra kiểu tại môi trường debug khi có kết quả bất ngờ. Đừng chỉ đếm các phần tử null rồi khẳng định đó là số key không tồn tại.

### 5.2. Hash: thiếu field và thiếu hash có cùng kết quả HGET

```bash
redis-cli DEL lesson:user:42
redis-cli HGET lesson:user:42 nickname

redis-cli HSET lesson:user:42 nickname ""
redis-cli --no-raw HGET lesson:user:42 nickname
redis-cli HEXISTS lesson:user:42 nickname

redis-cli HDEL lesson:user:42 nickname
redis-cli HGET lesson:user:42 nickname
redis-cli HEXISTS lesson:user:42 nickname
```

Khi `nickname` đang lưu chuỗi rỗng, `HGET` trả `""` và `HEXISTS` trả `1`. Khi field không còn, `HGET` trả null, `HEXISTS` trả `0`. Redis có thể xóa luôn key hash khi field cuối cùng bị xóa, vì cấu trúc rỗng không tồn tại như một hash độc lập theo cách mô hình dữ liệu thông thường.

Nếu cần biết “hash tồn tại nhưng field thiếu” khác “toàn bộ hash thiếu”, cần kiểm tra thêm trạng thái key (chẳng hạn `EXISTS` hoặc `TYPE`) **tại thời điểm phù hợp**, và hiểu rằng nhiều lệnh riêng biệt không tạo ra một snapshot nguyên tử.

### 5.3. Empty collection không phải null

Ví dụ `HGETALL lesson:user:missing` trả một collection/map rỗng; `SMEMBERS lesson:set:missing` thường trả một tập kết quả rỗng. Trong mô hình dữ liệu Redis, key container rỗng thông thường không được giữ lại sau khi phần tử cuối bị xóa. Kết quả collection rỗng chỉ mô tả kết quả truy vấn, **không phải một chuỗi rỗng đã lưu ở key ấy**.

## 6. TTL, expiration và sự thay đổi giữa các lần đọc

Trạng thái “key tồn tại hay không” luôn gắn với **thời điểm lệnh được thực thi**. Một key có thể đã tồn tại cách đây một mili-giây nhưng hết hạn khi client gọi `GET`.

Với key kiểu String:

```bash
redis-cli SET lesson:ttl:empty ""
redis-cli TTL lesson:ttl:empty
redis-cli EXPIRE lesson:ttl:empty 60
redis-cli TTL lesson:ttl:empty
redis-cli PTTL lesson:ttl:empty
redis-cli DEL lesson:ttl:empty
redis-cli TTL lesson:ttl:empty
```

| Kết quả `TTL k` / `PTTL k` | Ý nghĩa |
|---|---|
| `-2` | Key không tồn tại ở thời điểm truy vấn |
| `-1` | Key tồn tại nhưng không có thời hạn hết hạn |
| `0` hoặc số dương | Key có TTL; thời gian còn lại theo độ phân giải của lệnh (giây với `TTL`, mili-giây với `PTTL`) |

`TTL` có thể trả `0` khi còn ít hơn một giây; đó **không phải** dấu hiệu key đã mất. Một key chứa chuỗi rỗng cũng hoàn toàn có thể có TTL. Khi hết hạn, `GET` trả null như đối với key chưa từng có. Trong trường hợp Redis cấu hình eviction vì áp lực bộ nhớ, key có thể biến mất trước TTL dự kiến.

### 6.1. Vì sao EXISTS rồi GET không phải một phép đọc nguyên tử?

Xem hai client:

```text
Thời điểm   Client A                           Client B
t1          EXISTS user:42 -> 1
t2                                              DEL user:42
t3          GET user:42 -> null
```

Không có mâu thuẫn: `EXISTS` và `GET` là **hai lệnh riêng**, Redis có thể xử lý lệnh từ client khác ở giữa. Tương tự, A có thể `GET` thấy null rồi B tạo key trước khi A xử lý fallback và ghi.

Do đó:

- Nếu chỉ cần phân biệt chuỗi rỗng với key không có, **một lệnh `GET` là đủ**: kiểm tra kết quả null hay String `""`.
- Nếu cần **kiểm tra rồi thay đổi** theo điều kiện, dùng lệnh nguyên tử phù hợp (ví dụ `SET ... NX EX ...`), `WATCH` kết hợp `MULTI/EXEC`, hoặc script/function thực thi ngắn trên cùng server.
- Không coi kết quả `EXISTS` trước đó là đảm bảo rằng `GET` hoặc `SET` tiếp theo nhìn thấy cùng một trạng thái.

## 7. Ánh xạ sang Java client: null khác empty string

Các thư viện Java như Lettuce hay Jedis giải mã phản hồi RESP thành kiểu Java. Với `GET` cho String, cách ánh xạ phổ biến là:

| Redis / RESP | Java String | Điều kiện kiểm tra |
|---|---|---|
| Key hiện có, value rỗng | `""` | `value != null && value.isEmpty()` |
| Key không tồn tại, GET trả null reply | `null` | `value == null` |
| Key có literal `"null"` | `"null"` | `"null".equals(value)` |
| Lỗi mạng, timeout, ACL, WRONGTYPE | Exception / error result, tùy client | Xử lý riêng, **không** biến lỗi thành “cache miss” một cách âm thầm |

### 7.1. Ví dụ đầy đủ với Lettuce (RedisCommands)

Ví dụ minh họa dành cho một server Redis thử nghiệm trên máy local; yêu cầu dự án Java đã có dependency Lettuce:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisEmptyNullDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            redis.del("lesson:java:empty", "lesson:java:missing", "lesson:java:literal");
            redis.set("lesson:java:empty", "");
            redis.set("lesson:java:literal", "null");

            String empty = redis.get("lesson:java:empty");
            String missing = redis.get("lesson:java:missing");
            String literal = redis.get("lesson:java:literal");

            System.out.println(empty != null && empty.isEmpty()); // true
            System.out.println(missing == null);                 // true
            System.out.println("null".equals(literal));          // true
            System.out.println(redis.exists("lesson:java:empty")); // 1
            System.out.println(redis.exists("lesson:java:missing")); // 0
        } finally {
            client.shutdown();
        }
    }
}
```

Trong ví dụ, `redis.get("lesson:java:empty")` trả một đối tượng `String` hợp lệ có độ dài 0, còn `redis.get("lesson:java:missing")` trả Java `null` do server trả null reply. Chuỗi `"null"` được lưu như dữ liệu thông thường.

Chỉ số và kiểu trả về ở những API khác (`MGET`, Hash, JSON, Redis Streams) cần đọc contract của client vì chúng có thể sử dụng `List`, `KeyValue`, `Map` hoặc object ánh xạ; không áp dụng máy móc `String == null` cho mọi command.

### 7.2. Viết logic cache không làm mất dữ liệu rỗng

**Sai**, vì có thể coi chuỗi rỗng là cache miss:

```java
String cached = redis.get(cacheKey);
if (cached == null || cached.isEmpty()) {
    return loadFromDatabase();
}
return cached;
```

Nếu dữ liệu rỗng là kết quả hợp lệ (ví dụ nickname người dùng để trống), đoạn mã trên truy vấn cơ sở dữ liệu lặp lại dù cache **đang có key**.

**Đúng** khi cache cho phép lưu String rỗng:

```java
String cached = redis.get(cacheKey);
if (cached != null) {
    return cached; // Kể cả ""
}
return loadFromDatabase();
```

Nếu ứng dụng cần ba trạng thái ở tầng domain — “không có key”, “có key với value rỗng”, “có key với value khác rỗng” — hãy biểu diễn rõ bằng kiểu trả về:

```java
record CacheLookup(boolean found, String value) {}

static CacheLookup lookup(RedisCommands<String, String> redis, String key) {
    String value = redis.get(key);
    return value == null
        ? new CacheLookup(false, null)
        : new CacheLookup(true, value);
}
```

Ở đây `found = true` với `value = ""` là trạng thái khác `found = false`. Khi sử dụng `Optional.ofNullable(value)`, Java cũng giữ được chuỗi rỗng dưới dạng `Optional.of("")` và biểu diễn kết quả GET thiếu là `Optional.empty()`, miễn không lọc bỏ String rỗng ở bước sau.

**Lưu ý:** không dùng `trim()`, `isBlank()`, `StringUtils.hasText()` hoặc bộ chuẩn hóa chuỗi để xác định Redis key có tồn tại. Những hàm đó đo nội dung ký tự theo quy tắc ứng dụng, không đo sự hiện diện của key trong Redis.

## 8. Null ở tầng giao thức khác null ở tầng dữ liệu nghiệp vụ

Redis String có thể chứa bất kỳ chuỗi byte hợp lệ theo codec. Ứng dụng có thể lựa chọn lưu dữ liệu được tuần tự hóa (ví dụ JSON), nhưng tầng dữ liệu có định nghĩa riêng:

| Nội dung của Redis String | Phản hồi `GET` | Ý nghĩa sau khi ứng dụng giải mã |
|---|---|---|
| Không có key | RESP null reply | Không tìm thấy dữ liệu Redis |
| `""` (0 byte) | Empty bulk string | Giá trị chuỗi rỗng |
| `"null"` (4 byte) | Bulk string chứa chữ `null` | Có thể được JSON parser diễn giải thành **JSON null**, nếu đã chọn định dạng JSON |
| `"{\"value\":null}"` | Bulk string chứa JSON object | Object có trường `value` mang giá trị JSON null |
| `"{\"value\":\"\"}"` | Bulk string chứa JSON object | Object có trường `value` là chuỗi rỗng |

Ví dụ `SET cache:user:42 "null"` tạo một **key thật**. Nếu mã ứng dụng `JSON.parse` hoặc Jackson đọc dữ liệu này thành một đối tượng null, đây là kết quả của **bước deserialize ở client**, không phải Redis trả null reply.

RedisJSON (khi server/phân phối hỗ trợ) lại có kiểu dữ liệu JSON, bao gồm giá trị JSON null. Các lệnh như `JSON.GET` có quy tắc trả dữ liệu riêng. Không dùng mô hình của `GET` cho String để suy luận toàn bộ phản hồi JSON; hãy phân biệt **key thiếu**, **JSON null** và **chuỗi JSON rỗng** ở đúng lớp xử lý.

### 8.1. Khi cần cache cả “không tìm thấy trong database”

Giả sử tra cứu sản phẩm có ba tình huống:

1. Cache **chưa có key**: chưa có kết quả cache.
2. Cache có String rỗng: sản phẩm có một trường nội dung rỗng hợp lệ.
3. Database **không có sản phẩm**: bạn có thể muốn lưu kết quả phủ định (*negative caching*) trong một thời gian ngắn để tránh lặp lại truy vấn.

Không nên dùng String rỗng làm dấu “không tìm thấy” nếu String rỗng cũng hợp lệ. Thay vào đó, chọn một envelope có schema, chẳng hạn:

```json
{"kind":"NOT_FOUND"}
```

và:

```json
{"kind":"FOUND","value":""}
```

Khi lưu dạng Redis String, hai JSON text này vẫn là các bulk string bình thường. Ứng dụng phải parse `kind` để phân biệt; Redis không tự hiểu `NOT_FOUND`. Đặt TTL phù hợp cho negative cache để không giữ trạng thái “không tồn tại ở database” quá lâu sau khi dữ liệu được tạo. Nếu sử dụng sentinel string, phải bảo đảm nó không đụng với dữ liệu hợp lệ và được quy định trong schema.

### 8.2. Tránh làm mất thông tin qua serializer và API

Các lớp Spring Data Redis, Lettuce/Jedis, custom codec, Jackson hoặc API HTTP có thể biến đổi dữ liệu nhiều lần:

```text
Redis keyspace
   -> RESP frame (empty bulk / null)
   -> Java codec (String "" / Java null)
   -> Cache adapter (found / missing)
   -> API/domain (empty text / not found / JSON null)
```

Vấn đề xảy ra khi tầng trung gian **gộp nhiều trạng thái** thành một trạng thái duy nhất: ví dụ `StringUtils.hasText("") == false` nên mã cache trả về “missing”, hoặc `catch (Exception) { return null; }` khiến lỗi mạng trông giống cache miss. Trong hàm nghiệp vụ, nên phân biệt cache miss, data-empty và lỗi hạ tầng bằng cấu trúc dữ liệu rõ ràng, thống nhất với contract của client đang dùng.

## 9. Thiết kế thao tác ghi để giữ đúng ý nghĩa

| Ý định nghiệp vụ | Lệnh nên cân nhắc | Trạng thái sau thao tác |
|---|---|---|
| Có key với String rỗng | `SET k ""` | Key tồn tại, String dài 0 |
| Có key với chữ `null` | `SET k "null"` | Key tồn tại, String dài 4 |
| Xóa hoàn toàn key | `DEL k` | Key không tồn tại |
| Chỉ tạo key nếu chưa có | `SET k v NX` | Ghi nếu vắng mặt, kể cả key cũ chứa chuỗi rỗng thì **không ghi** |
| Chỉ ghi khi key đã tồn tại | `SET k v XX` | Không ghi nếu key vắng mặt |
| Ghi một lần và đặt TTL | `SET k v EX 60` | Có key, có expiration; v có thể là String rỗng |
| Ghi nếu chưa có và đặt TTL trong cùng lệnh | `SET k v NX EX 60` | Kiểm tra hiện diện và ghi/TTL một cách nguyên tử |

Ví dụ xây khóa đánh dấu lần xử lý đầu tiên:

```bash
redis-cli SET lesson:job:42 "" NX EX 60
redis-cli EXISTS lesson:job:42
redis-cli SET lesson:job:42 "done" NX EX 60
```

Lệnh thứ hai trả `1`; lệnh `SET ... NX` cuối cùng không ghi đè và có thể trả null, **mặc dù key đang lưu chuỗi rỗng**. Redis xét **key có tồn tại**, không xét value có rỗng hay truthy theo ngôn ngữ lập trình.

Với các thao tác phụ thuộc nhiều bước như “chỉ cập nhật nếu đọc thấy giá trị cụ thể”, `GET` rồi `SET` tách riêng có thể gặp race condition. Cần thiết kế atomic update bằng primitive Redis phù hợp, `WATCH`/`MULTI`/`EXEC` hoặc Lua script/Redis Function nếu nghiệp vụ đòi hỏi kiểm tra và ghi trên cùng snapshot.

## 10. Những lỗi phổ biến khi debug

| Hiện tượng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Terminal trông như in một dòng trắng | Client đang ở chế độ raw, giá trị rỗng hoặc null khó nhìn | Dùng `redis-cli --no-raw GET k`, kiểm tra `EXISTS` / `TYPE` |
| `STRLEN k == 0` nhưng không rõ key có hay không | STRLEN trả 0 cho cả String rỗng lẫn key thiếu | `GET` phân biệt; `EXISTS` xác định hiện diện tại thời điểm lệnh |
| `SET ... NX` trả null trong khi key vẫn tồn tại | Điều kiện NX thất bại | `EXISTS` rồi kiểm tra logic; nhớ khả năng dữ liệu thay đổi giữa hai lệnh |
| `MGET` có phần tử null dù `EXISTS` là 1 | Key thuộc kiểu không phải String, hoặc trạng thái thay đổi | `TYPE` key, kiểm tra schema namespace |
| `HGET` trả null, không rõ hash hay field thiếu | Cả hai đều dẫn đến nil | `HEXISTS` và `TYPE`; cần atomicity nếu đưa ra quyết định |
| Key từng có mà `GET` giờ trả null | TTL hết hạn, `DEL`, eviction, thao tác client khác | Kiểm tra cấu hình TTL/eviction và log/metrics; `TTL = -2` xác nhận hiện tại key vắng mặt |
| Java fallback database dù cache lưu `""` | Code dùng `isEmpty()` hoặc `isBlank()` như cache miss | Kiểm tra `value == null` và contract của cache |
| Java coi cache miss và timeout là một | Exception bị catch rồi đổi thành null | Tách nhánh lỗi khỏi nhánh kết quả null |

Nếu nghi dữ liệu nhị phân hoặc serializer có vấn đề, ưu tiên kiểm tra byte length, mã hóa, codec và dạng RESP đã nhận, thay vì dựa vào chuỗi log hiển thị. Một byte zero `0x00` trong giá trị nhị phân **không phải** Redis null.

## 11. Bài tập thực hành

### Bài 1 — Ba giá trị và kết quả GET

Chạy:

```bash
redis-cli DEL lesson:practice:a lesson:practice:b lesson:practice:c
redis-cli SET lesson:practice:a ""
redis-cli SET lesson:practice:b "null"
redis-cli --no-raw MGET lesson:practice:a lesson:practice:b lesson:practice:c
redis-cli EXISTS lesson:practice:a lesson:practice:b lesson:practice:c
```

**Dự đoán:** `MGET` trả chuỗi rỗng, chuỗi `"null"` và null ở ba vị trí tương ứng; `EXISTS` với ba key trả tổng số key đang tồn tại là `2`. Thêm `STRLEN` cho từng key và giải thích tại sao kết quả 0 của `STRLEN` không đủ để phân biệt a với c.

### Bài 2 — Hash field trống

Tạo một Hash có field `nickname` bằng chuỗi rỗng, dùng `HGET`/`HEXISTS`; sau đó xóa field bằng `HDEL` và chạy lại. So sánh phản hồi null với empty bulk string. Giải thích vì sao cần kiểm tra thêm `TYPE` nếu muốn tách “hash không tồn tại” khỏi “field không tồn tại”.

### Bài 3 — Sửa code cache trong Java

Đoạn mã sau có vấn đề gì nếu nickname rỗng là một giá trị hợp lệ?

```java
String nickname = redis.get("cache:nickname:42");
if (nickname == null || nickname.isBlank()) {
    nickname = repository.loadNickname(42L);
}
return nickname;
```

**Hướng giải:** chỉ coi `nickname == null` là cache miss. Nếu domain cần tách thêm “biệt danh rỗng”, “người dùng không tồn tại” và “lỗi Redis”, thiết kế kiểu kết quả hoặc envelope có trạng thái rõ ràng; không ép cả ba tình huống về Java `null`.

### Bài 4 — Khảo sát protocol

Chuyển `redis-cli` sang RESP3 (ví dụ `-3`) rồi thử đọc key rỗng và key thiếu. So sánh với bảng khung RESP2/RESP3 ở mục 3. Giải thích vì sao chương trình chỉ đọc output dạng text có thể đánh mất thông tin mà một RESP parser vẫn giữ được.

## 12. Câu hỏi tự kiểm tra

1. Tại sao `SET k ""` không giống `DEL k`?
2. Trong RESP2, `$0\r\n\r\n` và `$-1\r\n` khác nhau ở điểm nào? RESP3 biểu diễn Null ra sao?
3. Vì sao `STRLEN k = 0` không đủ chứng minh key tồn tại?
4. Một `MGET` trả null tại vị trí thứ hai. Có chắc key thứ hai đang vắng mặt không?
5. `HGET h f` null có chứng minh hash `h` không tồn tại không?
6. Vì sao `SET k v NX` có thể trả null trong khi `EXISTS k` là 1?
7. Java client nên xử lý `""`, `null`, `"null"` và Redis timeout như bốn tình huống nào?
8. Khi key hết TTL giữa `EXISTS` và `GET`, hai lệnh có thể quan sát kết quả gì?
9. Tại sao JSON null được deserialize từ Redis String `"null"` không phải RESP null?
10. Khi nào cần `SET NX` hoặc transaction/script thay vì chỉ kiểm tra `EXISTS` rồi gọi `SET`?

## 13. Ghi nhớ khi áp dụng

- **Chuỗi rỗng `""`** là một giá trị String hợp lệ, độ dài **0 byte**, thuộc về một key đang tồn tại.
- **Khóa không tồn tại** được `GET` biểu thị bằng null reply; trong RESP2 là `$-1\r\n` và trong RESP3 là kiểu Null `_\r\n`.
- **“Giá trị null”** không phải loại giá trị của Redis String: đó có thể là phản hồi giao thức, literal `"null"`, JSON null hoặc biểu diễn Java null, tùy lớp xử lý.
- **Ngữ nghĩa của lệnh quyết định ngữ nghĩa của null**: `GET` thiếu key, `MGET` gặp sai kiểu, `HGET` thiếu field, `BLPOP` timeout và `SET NX` thất bại là các tình huống khác nhau.
- **Trạng thái key thay đổi theo thời gian**: TTL, eviction và các client khác làm kết quả `EXISTS` và `GET` ở hai thời điểm có thể khác nhau.

Khi xây dựng ứng dụng Redis bằng Java, hãy giữ nguyên ba thông tin: **key có tồn tại hay không**, **value có rỗng hay không** và **lệnh có thành công hay lỗi hay không**. Thiết kế API và cache dựa trên sự phân biệt này để không làm mất dữ liệu và không che giấu lỗi vận hành.
