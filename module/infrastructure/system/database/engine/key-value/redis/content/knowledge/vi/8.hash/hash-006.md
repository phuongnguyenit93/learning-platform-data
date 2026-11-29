# Phân biệt trường không tồn tại và khóa không tồn tại trong Redis Hash

## 1. Vì sao phải phân biệt hai kiểu “không tìm thấy”?

Redis là hệ thống dữ liệu khóa–giá trị với các cấu trúc String, Hash, Set, Sorted Set, Streams và các cơ chế TTL, persistence, replication, clustering. Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, khi thiết kế một đối tượng nghiệp vụ bằng **Redis Hash**, phải hiểu rõ hai cấp định danh:

- **Redis key**: tên khóa trong keyspace, ví dụ `customer:42:profile`.
- **Hash field**: tên trường bên trong Hash ấy, ví dụ `nickname`, `email` hoặc `status`.

Nếu gọi `HGET customer:42:profile nickname` và nhận phản hồi null, có ít nhất **hai khả năng**: key `customer:42:profile` chưa tồn tại, hoặc key này đang là một Hash nhưng chưa có field `nickname`. Hai khả năng có thể mang ý nghĩa nghiệp vụ khác nhau: “chưa tạo hồ sơ khách hàng” khác với “đã có hồ sơ nhưng người dùng chưa nhập biệt danh”.

Một tình huống thứ ba cũng rất quan trọng: field `nickname` **có tồn tại** nhưng chứa chuỗi rỗng `""`. Trường hợp này không phải null và không phải thiếu field. Nếu Java code dùng `isEmpty()` để suy ra “field không tồn tại”, nó có thể ghi đè dữ liệu hợp lệ hoặc tạo các cache miss không cần thiết.

Bài học này giúp bạn:

1. Dự đoán phản hồi của `HGET`, `HEXISTS`, `EXISTS`, `TYPE`, `HLEN`, `HMGET` và `HGETALL`.
2. Phân biệt **key thiếu**, **Hash có nhưng field thiếu**, **field tồn tại chứa String rỗng**, và **key có kiểu dữ liệu khác Hash**.
3. Ánh xạ RESP null, empty bulk string và các kết quả rỗng sang Java/Lettuce.
4. Hiểu sự thay đổi trạng thái khi `HSET`, `HDEL`, `DEL` hoặc TTL làm dữ liệu biến mất.
5. Biết khi nào kết hợp nhiều lệnh chỉ đủ cho quan sát gần đúng và khi nào cần thao tác nguyên tử.

## 2. Mô hình dữ liệu: một Hash được lưu dưới một Redis key

Xem đối tượng khách hàng được mô tả như sau:

```text
Redis key: customer:42:profile         TYPE = hash
          |
          +-- field "name"     -> "Nguyễn An"
          +-- field "email"    -> "an@example.test"
          +-- field "nickname" -> ""                  (0 byte)

Redis key: customer:43:profile         <không tồn tại>
```

Các trường `name`, `email` và `nickname` **không phải** ba Redis key độc lập. `EXISTS customer:42:profile` chỉ xét sự hiện diện của **toàn bộ Hash key**. Để xét một field bên trong nó phải dùng `HEXISTS customer:42:profile nickname`, hoặc quan sát kết quả `HGET` trong đúng điều kiện.

| Lớp | Câu hỏi | Lệnh phù hợp | Ví dụ kết quả |
|---|---|---|---|
| Keyspace | Key `customer:42:profile` có tồn tại không? | `EXISTS customer:42:profile` | `1` nếu có, `0` nếu không |
| Kiểu key | Key hiện có là Hash hay kiểu khác? | `TYPE customer:42:profile` | `hash`, `none`, `string`… |
| Hash | Hash có bao nhiêu field? | `HLEN customer:42:profile` | `3` ở ví dụ trên |
| Field | Hash có field `nickname` không? | `HEXISTS customer:42:profile nickname` | `1` dù nickname rỗng |
| Field value | Giá trị của `nickname` là gì? | `HGET customer:42:profile nickname` | Empty String `""` |

Redis Hash là một cấu trúc ánh xạ **field → value**; tên field và value đều là chuỗi byte, không nhất thiết là một đối tượng JSON có schema. Dấu hai chấm trong tên key chỉ là quy ước đặt tên. Key và field phải được xây dựng theo schema thống nhất để các service Java không vô tình dùng một key cho hai kiểu Redis khác nhau.

## 3. Bốn trạng thái cần nhận biết

### 3.1. So sánh hành vi theo từng trạng thái

Giả sử chúng ta luôn truy vấn field `nickname`:

| Trạng thái ban đầu | `TYPE h` | `EXISTS h` | `HGET h nickname` | `HEXISTS h nickname` |
|---|---|---|---|---|
| **A. Key h không tồn tại** | `none` | `0` | Null reply | `0` |
| **B. Key h là Hash nhưng thiếu nickname** | `hash` | `1` | Null reply | `0` |
| **C. Key h là Hash, nickname = `""`** | `hash` | `1` | Empty bulk string `""` | `1` |
| **D. Key h là String/List/Set, không phải Hash** | `string`/`list`/… | `1` | Lỗi `WRONGTYPE` | Lỗi `WRONGTYPE` |

Kết luận trực tiếp:

- **Chỉ riêng `HGET` không phân biệt được A và B.** Cả hai đều trả null vì không có giá trị ở cặp `(h, nickname)`.
- **Chỉ riêng `HEXISTS` cũng không phân biệt được A và B.** Cả hai đều trả `0`.
- Để phân biệt, cần biết **key tồn tại hay không** bằng `EXISTS` hoặc `TYPE`, và kết hợp với thông tin field.
- Nếu `HGET` trả String `""` thì field **thật sự đang tồn tại và chứa giá trị rỗng** tại thời điểm lệnh được xử lý.
- Nếu key có kiểu dữ liệu khác Hash, các lệnh Hash không âm thầm coi đó là Hash rỗng; chúng thường trả lỗi `WRONGTYPE`.

### 3.2. Tạo ba tình huống có thể thực hành

Trong Redis lab, chạy các lệnh sau. Prefix `lesson:hash:` giúp tránh đụng dữ liệu thật:

```bash
redis-cli DEL lesson:hash:missing lesson:hash:no-nickname lesson:hash:empty-nickname

# B: key là Hash, nhưng chưa có field nickname
redis-cli HSET lesson:hash:no-nickname name "An"

# C: key là Hash, field nickname tồn tại và là String rỗng
redis-cli HSET lesson:hash:empty-nickname nickname ""
```

Kiểm tra:

```bash
redis-cli --no-raw HGET lesson:hash:missing nickname
redis-cli --no-raw HGET lesson:hash:no-nickname nickname
redis-cli --no-raw HGET lesson:hash:empty-nickname nickname

redis-cli HEXISTS lesson:hash:missing nickname
redis-cli HEXISTS lesson:hash:no-nickname nickname
redis-cli HEXISTS lesson:hash:empty-nickname nickname
```

Kết quả logic theo thứ tự:

| Lệnh | Kết quả | Cách hiểu |
|---|---|---|
| `HGET ...:missing nickname` | Null / `(nil)` | Key thiếu |
| `HGET ...:no-nickname nickname` | Null / `(nil)` | Hash có nhưng thiếu field |
| `HGET ...:empty-nickname nickname` | `""` | Field tồn tại, value rỗng |
| `HEXISTS ...:missing nickname` | `0` | Không có field |
| `HEXISTS ...:no-nickname nickname` | `0` | Không có field |
| `HEXISTS ...:empty-nickname nickname` | `1` | Field có thật |

Nếu dùng `redis-cli --raw`, cả null và empty String có thể trông giống một dòng trắng; đầu ra đã được định dạng không thể thay thế hiểu biết về kiểu RESP. Để kiểm tra thủ công, dùng `--no-raw` hoặc client biết phân biệt kiểu phản hồi.

### 3.3. Kiểm tra ở cấp key

Tiếp tục với các key vừa tạo:

```bash
redis-cli TYPE lesson:hash:missing
redis-cli TYPE lesson:hash:no-nickname
redis-cli TYPE lesson:hash:empty-nickname

redis-cli EXISTS lesson:hash:missing
redis-cli EXISTS lesson:hash:no-nickname
redis-cli EXISTS lesson:hash:empty-nickname
```

`TYPE` lần lượt trả `none`, `hash`, `hash`; `EXISTS` lần lượt trả `0`, `1`, `1`. Đây là cách xác nhận trường hợp A với B ở **thời điểm các lệnh kiểm tra được xử lý**. Các lệnh riêng rẽ không đảm bảo quan sát cùng một snapshot nếu có nhiều client đồng thời sửa hoặc xóa key.

## 4. RESP: null, chuỗi rỗng và chuỗi ký tự “null”

Redis truyền kết quả bằng giao thức RESP. Trong RESP2, kết quả của `HGET` khi không có giá trị là **null bulk string**; khi field có tồn tại nhưng chứa 0 byte là **empty bulk string**.

| Ý nghĩa | RESP2 trên đường truyền | RESP3 | Giá trị Java với String codec thông thường |
|---|---|---|---|
| Field không có giá trị trả về | `$-1\r\n` | Null: `_\r\n` | `null` |
| Field có value rỗng | `$0\r\n\r\n` | Bulk string dài 0 | `""` |
| Field có value là chữ `null` | `$4\r\nnull\r\n` | Bulk string dài 4 | `"null"` |

Trong bảng, chuỗi `\r\n` mô tả hai byte CR và LF, không phải bốn ký tự gạch chéo và chữ `r`, `n` trên kết nối TCP. Redis String và Hash value có thể chứa dữ liệu nhị phân, bao gồm byte zero `0x00`, nên phải giải mã bằng **độ dài frame**, không đoán từ ký tự hiển thị.

Ví dụ:

```bash
redis-cli HSET lesson:hash:no-nickname nickname null
redis-cli --no-raw HGET lesson:hash:no-nickname nickname
redis-cli HSTRLEN lesson:hash:no-nickname nickname
```

Kết quả `HGET` là chuỗi literal `"null"` và `HSTRLEN` là `4`. Đây là **giá trị đã lưu**, hoàn toàn khác null reply khi field không tồn tại. Nếu value chứa JSON text `null` và Java deserialize thành JSON null, sự chuyển đổi ấy xảy ra ở tầng application/serializer, không có nghĩa Redis đã lưu một giá trị null đặc biệt của Hash.

**Chú ý:** Redis Hash field không có kiểu “null value” độc lập theo nghĩa Java `null`. Muốn biểu diễn “không có giá trị”, ứng dụng phải xác định rõ: xóa field bằng `HDEL`, dùng String rỗng nếu đó là giá trị hợp lệ, hoặc lưu một envelope/sentinel được định nghĩa trong schema.

## 5. Không suy ra sự tồn tại chỉ bằng kích thước hoặc kết quả collection

### 5.1. HLEN và HSTRLEN

```bash
redis-cli HLEN lesson:hash:missing
redis-cli HLEN lesson:hash:no-nickname
redis-cli HSTRLEN lesson:hash:missing nickname
redis-cli HSTRLEN lesson:hash:no-nickname nickname
redis-cli HSTRLEN lesson:hash:empty-nickname nickname
```

`HLEN` trả số field của Hash; với key không tồn tại, kết quả là `0`. `HSTRLEN` trả độ dài byte của value ở field, và trả `0` cả khi key/field không tồn tại **lẫn** khi field tồn tại chứa String rỗng. Vì vậy:

- `HLEN h == 0` không chứng minh h là một Hash đang tồn tại nhưng trống.
- `HSTRLEN h f == 0` không chứng minh field `f` có tồn tại.
- Nếu h chứa kiểu dữ liệu không phải Hash, các lệnh trên báo `WRONGTYPE` chứ không cho bạn số 0 để xử lý như trường hợp không tồn tại.

Ở Redis, các thao tác dữ liệu Hash thông thường không duy trì một Hash rỗng sau khi xóa field cuối. Do đó, khi mọi field bị xóa bằng `HDEL`, **Redis key Hash cũng biến mất**. Đây là lý do không nên thiết kế nghiệp vụ yêu cầu “Hash hiện diện nhưng có đúng 0 field” như một trạng thái được giữ nguyên bằng các lệnh Hash thông thường.

### 5.2. HGETALL trả tập hợp rỗng trong nhiều tình huống

```bash
redis-cli --no-raw HGETALL lesson:hash:missing
redis-cli --no-raw HGETALL lesson:hash:no-nickname
```

Với Hash không tồn tại, `HGETALL` trả **collection rỗng**, không phải một String null. Trong RESP2, kết quả là mảng rỗng; trong RESP3, Hash thường được biểu diễn bằng kiểu Map. Với Hash còn field `name` nhưng thiếu `nickname`, `HGETALL` trả các field hiện có, ví dụ `name`, và **không chứa** field `nickname`.

Trên Java, nếu dùng một `Map<String,String>`:

```java
Map<String, String> fields = redis.hgetall("lesson:hash:no-nickname");

boolean hasNickname = fields.containsKey("nickname");
String nickname = fields.get("nickname");
```

`containsKey("nickname")` biểu thị field có mặt trong **kết quả Hash**; `get("nickname") == null` có thể do map không chứa field. Nhưng một map rỗng do `HGETALL` trả về **không đủ** để khẳng định key đang tồn tại hoặc key từng tồn tại. Muốn phân biệt key thiếu, cần thông tin về key ở một thời điểm phù hợp.

Ngoài ra, `HGETALL` là lệnh có chi phí tăng theo số field/value phải trả về; với Hash lớn, tránh gọi chỉ để kiểm tra một field. Dùng `HGET`/`HEXISTS` khi chỉ quan tâm tới một field.

### 5.3. HMGET giữ vị trí nhưng vẫn nhập nhằng hai cấp “thiếu”

Giả sử:

```redis
HSET lesson:hash:sample name "An" nickname ""
HMGET lesson:hash:sample name nickname email
HMGET lesson:hash:missing name nickname email
```

`HMGET` trên Hash có thật trả mảng theo đúng thứ tự field yêu cầu, ví dụ:

```text
["An", "", null]
```

Nếu **toàn bộ Hash key không có**, từng vị trí field được hỏi cũng là null:

```text
[null, null, null]
```

Do đó, một mảng toàn null có thể là Hash không tồn tại **hoặc** Hash tồn tại nhưng thiếu toàn bộ các field bạn vừa hỏi. `HMGET` không tự thêm một cờ “key exists”. Đặc biệt, một phần tử `""` phải được giữ như một giá trị hợp lệ trong list kết quả.

## 6. HSET, HSETNX, HDEL và DEL thay đổi trạng thái thế nào?

### 6.1. HSET tạo key khi key chưa có

```redis
DEL lesson:hash:lifecycle
HSET lesson:hash:lifecycle name "An"
TYPE lesson:hash:lifecycle
HEXISTS lesson:hash:lifecycle nickname
HSET lesson:hash:lifecycle nickname ""
HEXISTS lesson:hash:lifecycle nickname
HGET lesson:hash:lifecycle nickname
```

Khi key vắng mặt, `HSET` tạo Hash và ghi field. Trên một Hash hiện có, nó thêm field hoặc cập nhật giá trị. `HSET` trả số **field mới được thêm**, vì vậy khi chỉ cập nhật field cũ, kết quả có thể là `0` dù giá trị đã thay đổi thành công. Không được hiểu `HSET` trả `0` là “lệnh thất bại” hoặc “key không tồn tại”.

Nếu ứng dụng cần đặt giá trị **chỉ khi field chưa có**, có thể dùng `HSETNX`:

```redis
HSETNX lesson:hash:lifecycle nickname "NewName"
HGET lesson:hash:lifecycle nickname
HSETNX lesson:hash:lifecycle preferred_language "vi"
```

Lệnh `HSETNX ... nickname` trả `0` vì field đã tồn tại **dù đang có value rỗng**. Lệnh `HSETNX ... preferred_language` trả `1` vì field chưa có. Trên key hoàn toàn thiếu, `HSETNX` có thể tạo key Hash và field mới. Điều kiện NX áp dụng cho **field**, khác với `SET key value NX` vốn xét sự hiện diện của Redis key.

### 6.2. HDEL xóa field, DEL xóa toàn bộ Hash

```redis
HSET lesson:hash:lifecycle name "An" nickname ""
HDEL lesson:hash:lifecycle nickname
EXISTS lesson:hash:lifecycle
TYPE lesson:hash:lifecycle
HEXISTS lesson:hash:lifecycle nickname
HDEL lesson:hash:lifecycle name
EXISTS lesson:hash:lifecycle
TYPE lesson:hash:lifecycle
```

Sau khi xóa `nickname`, Hash vẫn tồn tại vì còn `name`; `EXISTS` trả `1` và `TYPE` trả `hash`. Khi xóa nốt `name` (giả sử không còn field nào khác), Hash key biến mất; `EXISTS` trả `0`, `TYPE` trả `none`.

`HDEL h missingField` trả `0` nếu field không có; điều này **không phân biệt** h thiếu hay h tồn tại nhưng thiếu field. `DEL h`, ngược lại, xóa toàn bộ Redis key, bao gồm mọi field, và trả số key được xóa (thường 1 hoặc 0 khi chỉ truyền một key). Hai lệnh có phạm vi tác động khác nhau.

### 6.3. Lỗi WRONGTYPE cũng là một tín hiệu riêng

```bash
redis-cli SET lesson:hash:wrongtype "just a string"
redis-cli TYPE lesson:hash:wrongtype
redis-cli HGET lesson:hash:wrongtype nickname
redis-cli HEXISTS lesson:hash:wrongtype nickname
```

`TYPE` trả `string`; cả `HGET` và `HEXISTS` đều báo `WRONGTYPE`. Mã Java cần tách trường hợp này khỏi cache miss hoặc “field rỗng”. Bắt mọi exception rồi trả `null` có thể che giấu lỗi schema, quyền truy cập hoặc mạng.

## 7. TTL: key hết hạn và field hết hạn

TTL là một nguyên nhân quan trọng khiến một Hash đang tồn tại có thể biến mất trước khi chương trình đọc. Redis truyền thống hỗ trợ TTL **ở cấp key**, ví dụ:

```redis
HSET lesson:hash:ttl nickname "An" email "an@example.test"
EXPIRE lesson:hash:ttl 60
TTL lesson:hash:ttl
HGET lesson:hash:ttl nickname
```

Khi TTL của key hết, toàn bộ Hash và các field bên trong đều không còn. `HGET` lúc đó trả null như khi key chưa từng được tạo. Kết quả `TTL h` có ý nghĩa:

| `TTL h` | Ý nghĩa tại thời điểm lệnh |
|---|---|
| `-2` | Key không tồn tại |
| `-1` | Key đang tồn tại và không có thời hạn cấp key |
| Số không âm | Key đang có TTL, đơn vị giây; `0` có thể là còn dưới một giây |

Các thao tác cập nhật Hash thông thường như `HSET` không mặc nhiên xóa TTL **cấp key** của Hash đã tồn tại. Nhưng khi key hết hạn và được tạo mới bằng `HSET`, đó là một key mới, sẽ không tự nhận lại TTL cũ. Khi đưa Hash vào cache, cần có quy tắc rõ ràng cho việc thiết lập hoặc làm mới thời hạn.

**Hash field expiration theo phiên bản:** từ Redis 7.4, Redis bổ sung các lệnh hết hạn theo từng Hash field, ví dụ `HEXPIRE` và `HTTL`. Khi tính năng này được dùng, một field có thể tự biến mất **trong khi các field khác của Hash vẫn còn**, nên `HGET` có thể chuyển từ có giá trị sang null ngay cả khi `EXISTS h` vẫn là `1`. Tập lệnh, cách thức cập nhật expiry và quyền dùng trên managed service phải được kiểm tra theo phiên bản server thực tế.

Không dùng `TTL key` để kết luận một field cụ thể còn hạn bao lâu nếu hệ thống đang sử dụng field-level expiration. Đối với Redis phiên bản có hỗ trợ, `HTTL key FIELDS 1 fieldName` là lệnh phù hợp để kiểm tra TTL cấp field. Khi có nhiều cấp TTL, cần xác định rõ cả hai: key có thể hết hạn trước field, hoặc một field hết hạn khi Hash vẫn tồn tại.

## 8. Vấn đề concurrency: phân biệt bằng hai lệnh chưa chắc nguyên tử

Một cách debug phổ biến là:

```text
HGET h field
  ├── có String -> field tồn tại
  └── null
        └── EXISTS h
               ├── 0 -> key không tồn tại
               └── 1 -> key tồn tại, field không tồn tại
```

Phân loại này **hữu ích tại thời điểm quan sát**, nhưng khi có client khác ghi/xóa, `HGET` và `EXISTS` có thể phản ánh **hai trạng thái khác nhau**.

### 8.1. Race condition do key bị xóa

```text
Thời gian       Client A                              Client B
t1             HGET h nickname -> null
t2                                                   DEL h
t3             EXISTS h -> 0
```

Client A có thể kết luận “key thiếu”. Nhưng tại t1, h vẫn có thể là một Hash còn field `name` và thiếu `nickname`; chỉ đến t2 toàn bộ key mới bị xóa. Phân loại bằng hai lệnh không phải snapshot tại một thời điểm.

### 8.2. Race condition do field được thêm sau HGET

```text
Thời gian       Client A                              Client B
t1             HGET h nickname -> null
t2                                                   HSET h nickname "Ann"
t3             EXISTS h -> 1
```

Client A có thể kết luận “Hash tồn tại nhưng thiếu nickname”, trong khi ở t3 field đã tồn tại. Đây là lý do một cặp `HGET` + `EXISTS` không đủ để triển khai business rule “nếu thiếu field thì tạo giá trị” khi nhiều service cùng ghi.

### 8.3. Trường hợp cần snapshot nhất quán: Lua script

Với yêu cầu **phân loại và lấy value từ cùng một trạng thái Redis**, có thể dùng một script ngắn trên một key. Ví dụ script trả một mảng gồm **mã trạng thái và value**:

- `0`: key không tồn tại.
- `1`: key là Hash nhưng thiếu field yêu cầu.
- `2`: field tồn tại, phần tử thứ hai là String value, kể cả `""`.
- Nếu key tồn tại nhưng không phải Hash: trả lỗi `WRONGTYPE`.

```lua
-- KEYS[1] = Redis key của Hash
-- ARGV[1] = tên field cần đọc
local kind = redis.call('TYPE', KEYS[1]).ok

if kind == 'none' then
    return {0, ''}
end

if kind ~= 'hash' then
    return redis.error_reply('WRONGTYPE expected a hash')
end

local value = redis.call('HGET', KEYS[1], ARGV[1])
if value == false then
    return {1, ''}
end

return {2, value}
```

Một lần chạy ví dụ (script được viết trên một dòng để thử nhanh):

```bash
redis-cli EVAL "local t=redis.call('TYPE',KEYS[1]).ok; if t=='none' then return {0,''} end; if t~='hash' then return redis.error_reply('WRONGTYPE expected a hash') end; local v=redis.call('HGET',KEYS[1],ARGV[1]); if v==false then return {1,''} end; return {2,v}" 1 lesson:hash:no-nickname nickname
```

Với Redis Lua mặc định, null bulk reply của `HGET` được biểu diễn bằng `false` trong Lua. **Chuỗi rỗng vẫn là một String**, và trong Lua chuỗi rỗng là giá trị truthy, vì thế so sánh với `false` giữ được ranh giới cần thiết. Script chạy đồng bộ trên một Redis server nên các lệnh khác không chen vào giữa bước `TYPE` và `HGET`. Không dùng script dài hoặc quét Hash lớn vì script có thể chặn việc xử lý lệnh khác.

**Điều cần nhớ:** kết quả script phản ánh một trạng thái tại **thời điểm script chạy**, không bảo đảm field tiếp tục tồn tại sau khi script trả về. Nếu yêu cầu nghiệp vụ là “chỉ ghi field khi thiếu”, ưu tiên lệnh nguyên tử `HSETNX`. Nếu cần kiểm tra phức tạp rồi thay đổi nhiều field, có thể đặt cả điều kiện và cập nhật trong script/Redis Function hoặc dùng optimistic transaction với `WATCH`/`MULTI`/`EXEC` và retry có giới hạn. Script một key tương thích hơn với ràng buộc hash slot trong Redis Cluster.

## 9. Java client: giữ nguyên ngữ nghĩa null và String rỗng

### 9.1. Lettuce trả gì cho HGET và HEXISTS?

Với Lettuce dùng String codec và `RedisCommands<String, String> redis`:

| Redis | Java result phổ biến | Cách xử lý |
|---|---|---|
| `HGET h f` khi field không có hoặc Hash không có | `null` | Chưa đủ thông tin để phân biệt hai trường hợp |
| `HGET h f` khi value rỗng | `""` | Giá trị String hợp lệ |
| `HGET h f` khi value là literal “null” | `"null"` | String có 4 ký tự |
| `HEXISTS h f` khi field có | `Boolean.TRUE` | Field tồn tại |
| `HEXISTS h f` khi field hoặc key thiếu | `Boolean.FALSE` | Không phân biệt hai trường hợp |
| `EXISTS h` khi key có | `1L` (truy vấn một key) | Key tồn tại, chưa xác định có phải Hash không |
| `TYPE h` khi key thiếu | `"none"` | Không có key tại thời điểm truy vấn |
| `HGET` trên key kiểu khác Hash | Exception từ Redis | Xử lý lỗi schema khác với thiếu field |

### 9.2. Ví dụ chạy trực tiếp với Lettuce

Ví dụ cần dependency Lettuce tương thích và Redis lab chạy trên `127.0.0.1:6379`:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisHashMissingDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String missingKey = "lesson:java:hash:missing";
            String hashKey = "lesson:java:hash:profile";

            redis.del(missingKey, hashKey);
            redis.hset(hashKey, "name", "An");       // Hash có, nickname thiếu

            String fromMissingHash = redis.hget(missingKey, "nickname");
            String fromMissingField = redis.hget(hashKey, "nickname");

            System.out.println(fromMissingHash == null);  // true
            System.out.println(fromMissingField == null); // true
            System.out.println(redis.exists(missingKey)); // 0
            System.out.println(redis.exists(hashKey));    // 1

            redis.hset(hashKey, "nickname", "");
            String emptyNickname = redis.hget(hashKey, "nickname");
            System.out.println(emptyNickname != null
                               && emptyNickname.isEmpty()); // true
            System.out.println(redis.hexists(hashKey, "nickname")); // true
        } finally {
            client.shutdown();
        }
    }
}
```

Ví dụ chỉ dùng các key trong namespace `lesson:java:` và không thao tác lên dữ liệu production. Trong hệ thống thực, kết nối phải có ACL/TLS và chính sách timeout/retry phù hợp; một Redis exception không nên bị biến thành `null` vì sẽ làm lỗi hạ tầng trông giống thiếu dữ liệu.

### 9.3. Thiết kế kiểu kết quả cho tầng nghiệp vụ

Nếu API phải phân biệt key thiếu, field thiếu và field có dữ liệu, hãy biểu diễn trạng thái tường minh:

```java
enum HashLookupStatus {
    HASH_MISSING,
    FIELD_MISSING,
    FOUND
}

record HashLookup(HashLookupStatus status, String value) {}

static HashLookup lookupForInspection(
        RedisCommands<String, String> redis,
        String hashKey,
        String field) {
    String value = redis.hget(hashKey, field);
    if (value != null) {
        return new HashLookup(HashLookupStatus.FOUND, value);
    }
    if (redis.exists(hashKey) == 0L) {
        return new HashLookup(HashLookupStatus.HASH_MISSING, null);
    }
    return new HashLookup(HashLookupStatus.FIELD_MISSING, null);
}
```

Hàm trên **chỉ minh họa phân loại để quan sát**: nó không đảm bảo kết quả được chụp nguyên tử giữa `HGET` và `EXISTS`. Nó cũng giả định namespace chỉ chứa Hash. Nếu key bị tạo thành kiểu String/List, `HGET` sẽ phát sinh exception; cần xử lý theo schema của ứng dụng. Khi logic phân loại ảnh hưởng đến quyền truy cập, cập nhật tồn kho hoặc yêu cầu nhất quán khác, hãy dùng script ở mục 8.3 hoặc một quy trình transaction phù hợp.

### 9.4. Khi dùng Map hoặc Optional

Java `Map.get(field)` trả `null` khi key không có; `Map.containsKey(field)` dùng để kiểm tra field trong map. Một Redis Hash value rỗng được String codec giải mã thành `""` và phải được giữ nguyên:

```java
var profile = redis.hgetall("lesson:java:hash:profile");
boolean nicknamePresent = profile.containsKey("nickname");
String nickname = profile.get("nickname");
```

`Optional.ofNullable(redis.hget(h, f))` có thể biểu diễn “không trả về value” bằng `Optional.empty()` và field có value `""` bằng `Optional.of("")`. Tuy nhiên, **Optional riêng lẻ không phân biệt** key thiếu với field thiếu vì `HGET` đã gộp hai trạng thái đó.

Không viết điều kiện `value == null || value.isBlank()` nếu String rỗng hoặc khoảng trắng là một giá trị nghiệp vụ hợp lệ. `isBlank()` phản ánh nội dung văn bản, **không phản ánh** key hoặc field có tồn tại trong Redis hay không.

## 10. Ứng dụng thực tế: hồ sơ người dùng, cache và schema

### 10.1. Định nghĩa ba trạng thái ở domain

Một API trả hồ sơ người dùng có thể gặp:

| Tình huống Redis | Ý nghĩa domain ví dụ | Phản ứng có thể phù hợp |
|---|---|---|
| Hash `user:42:profile` không có | Chưa tạo hồ sơ hoặc cache miss của cả profile | Load cả profile từ nguồn dữ liệu chính, nếu thiết kế cache yêu cầu |
| Hash có, thiếu field `nickname` | Hồ sơ có nhưng nickname chưa được đặt, hoặc cache chỉ nạp một phần | Trả trạng thái field chưa khai báo; quyết định fallback theo schema |
| Field `nickname` tồn tại và bằng `""` | Người dùng đã chủ động để trống nickname | Trả chuỗi rỗng, không tự load lại |
| Field `nickname` có chuỗi `"null"` | Literal dữ liệu hoặc JSON text được mã hóa | Decode theo schema; không suy diễn là Hash field vắng mặt |
| Key là String thay vì Hash | Lỗi xung đột schema/key namespace | Ghi nhận lỗi vận hành; không trả “không có profile” một cách âm thầm |

Đây là các **quy ước nghiệp vụ cần được viết rõ**, không phải Redis tự biết điều gì là “hồ sơ chưa tạo” hay “nickname chưa nhập”. Nếu Redis chỉ là cache, key bị eviction hoặc hết TTL cũng tạo trạng thái thiếu; không được đồng nhất “key Redis không có” với “bản ghi ở database nguồn không tồn tại”.

### 10.2. HSETNX phù hợp hơn HGET rồi HSET khi khởi tạo mặc định

Giả sử nhiều service Java đồng thời muốn đặt nickname mặc định `Guest` nhưng không được ghi đè nickname do người dùng nhập. Cách không an toàn:

```text
HGET user:42:profile nickname -> null
... client khác vừa HSET nickname "An" ...
HSET user:42:profile nickname "Guest"
```

Hành vi cuối cùng ghi đè giá trị mới. Thay bằng một lệnh:

```redis
HSETNX user:42:profile nickname "Guest"
```

Redis kiểm tra và thêm field trong **một lệnh nguyên tử**. Nếu field đã tồn tại, kể cả value rỗng, lệnh không ghi đè và trả `0`. Nếu field chưa có, lệnh đặt value và trả `1`. Khi key ban đầu thiếu, Hash có thể được tạo và field mặc định được ghi; vì vậy nếu nghiệp vụ tuyệt đối cấm tạo Hash khi chưa có hồ sơ, phải thêm điều kiện **key đã có** vào một script/transaction có thiết kế cụ thể.

### 10.3. Tránh Hash quá lớn và kiểm tra toàn bộ dữ liệu

Đối với hồ sơ theo user, key `user:{id}:profile` thường dễ quản lý hơn một Hash toàn hệ thống `all-users` với hàng triệu field. Nhưng quyết định phụ thuộc pattern truy cập, lượng dữ liệu và Redis Cluster. Dùng `HGET`/`HMGET` cho field cần thiết; không gọi `HGETALL` trên mỗi request khi Hash có thể rất lớn.

Hash key có thể được phân bổ theo slot trong Redis Cluster; nếu nhiều key cần thao tác nguyên tử cùng nhau, phải cân nhắc hash tag và ràng buộc cross-slot. Một Hash key duy nhất nằm trên một primary; thêm node không tự chia một Hash khổng lồ ra nhiều primary.

### 10.4. Giữ trạng thái “hồ sơ đã tạo nhưng chưa có thông tin”

Vì Redis không giữ Hash rỗng theo thao tác thông thường, nếu domain cần lưu “hồ sơ đã được tạo” ngay cả khi chưa có field nghiệp vụ nào, có thể dùng một field marker có chủ đích:

```redis
HSET user:42:profile _initialized "1"
```

Khi ấy Hash có ít nhất một field, nên có thể tồn tại trong khi `nickname` chưa có. Nhưng marker cũng là dữ liệu: cần quy định schema, TTL, quyền cập nhật và cách xóa; không tùy tiện giữ marker chỉ để né việc mô hình hóa domain. Một lựa chọn khác là lưu sự tồn tại của hồ sơ trong database nguồn và coi Redis Hash là cache có thể bị evict.

## 11. Chẩn đoán các lỗi hay gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `HGET` trả null, không rõ thiếu key hay field | Cả hai đều cùng trả null | `TYPE`/`EXISTS` để quan sát; script nếu cần snapshot nguyên tử |
| `HEXISTS` trả 0 nhưng `EXISTS` trả 1 | Hash có nhưng thiếu field; hoặc key vừa đổi giữa lệnh | Kiểm tra `TYPE` và race condition |
| `HSTRLEN` trả 0 | Field rỗng **hoặc** field/key thiếu | `HGET` hoặc `HEXISTS` để phân biệt tại thời điểm thực thi |
| `HGETALL` trả map rỗng | Key thiếu, không có field trả về | Dùng `TYPE`; lưu ý Hash rỗng không tồn tại bền như một trạng thái thông thường |
| `HSET` trả 0 | Field cũ được cập nhật, không có field mới thêm | Đọc lại value nếu cần, không coi 0 là lỗi |
| `HSETNX` trả 0 | Field đã có, kể cả value = `""` | `HEXISTS`/`HGET` để hiểu trạng thái |
| `HDEL` field cuối rồi `EXISTS` trả 0 | Redis xóa Hash key khi không còn field | Kiểm tra vòng đời schema, cân nhắc marker nếu nghiệp vụ cần |
| `WRONGTYPE` | Key bị dùng cho String/List/Set khác | `TYPE` và namespace key |
| Field biến mất dù key còn | Field bị `HDEL`, thay đổi bởi client khác hoặc hết field TTL trên Redis hỗ trợ | Kiểm tra quyền ghi, audit, cấu hình field expiration |
| Java gọi database liên tục dù nickname rỗng | Code coi `""` là missing | Kiểm tra null thay cho `isEmpty()`/`isBlank()` |
| Thỉnh thoảng phân loại key/field thiếu sai | `HGET` và `EXISTS` không chạy trong cùng snapshot | Script/transaction phù hợp nếu cần đúng tại một thời điểm |

Các lệnh hỗ trợ quan sát:

```bash
redis-cli TYPE user:42:profile
redis-cli EXISTS user:42:profile
redis-cli HEXISTS user:42:profile nickname
redis-cli --no-raw HGET user:42:profile nickname
redis-cli HLEN user:42:profile
redis-cli TTL user:42:profile
```

Không dựa vào log text “null” hoặc kết quả in trống của `redis-cli --raw` để kết luận. Cần xem **kiểu phản hồi** và lệnh nguồn; lỗi mạng, ACL, timeout hoặc `WRONGTYPE` phải tách khỏi trạng thái key/field thiếu.

## 12. Bài tập thực hành có lời giải định hướng

### Bài 1 — Nhận diện ba trạng thái

```redis
DEL lab:hash:a lab:hash:b lab:hash:c
HSET lab:hash:b name "Mai"
HSET lab:hash:c nickname ""
HGET lab:hash:a nickname
HGET lab:hash:b nickname
HGET lab:hash:c nickname
HEXISTS lab:hash:a nickname
HEXISTS lab:hash:b nickname
HEXISTS lab:hash:c nickname
```

**Yêu cầu:** ghi lại giá trị `HGET` và `HEXISTS`, rồi dùng `TYPE`/`EXISTS` để phân biệt ba trường hợp.

**Đáp án định hướng:** a thiếu key nên `HGET = null`, `HEXISTS = 0` và `TYPE = none`; b có Hash nhưng thiếu field nên `HGET = null`, `HEXISTS = 0` và `TYPE = hash`; c chứa value rỗng nên `HGET = ""`, `HEXISTS = 1` và `TYPE = hash`.

### Bài 2 — Xóa field cuối

```redis
HSET lab:hash:only nickname ""
EXISTS lab:hash:only
HDEL lab:hash:only nickname
EXISTS lab:hash:only
TYPE lab:hash:only
HLEN lab:hash:only
```

**Đáp án định hướng:** trước `HDEL` key tồn tại; sau khi xóa field cuối, key biến mất. `TYPE` trả `none` và `HLEN` trả `0`. Giải thích tại sao không thể coi `HLEN = 0` là bằng chứng một Hash rỗng đang tồn tại.

### Bài 3 — HSETNX với chuỗi rỗng

```redis
HSET lab:hash:nx nickname ""
HSETNX lab:hash:nx nickname "Guest"
HGET lab:hash:nx nickname
HSETNX lab:hash:nx status "new"
```

**Đáp án định hướng:** `HSETNX nickname` trả `0` và nickname vẫn là `""`; `HSETNX status` trả `1`. Bởi vì điều kiện NX xét **sự hiện diện của field**, không kiểm tra độ dài String.

### Bài 4 — Đọc nhiều field

```redis
HSET lab:hash:multi name "Linh" nickname ""
HMGET lab:hash:multi name nickname status
HMGET lab:hash:missing name nickname status
```

**Yêu cầu:** giải thích sự khác nhau giữa các phần tử `"Linh"`, `""`, null và lý do `HMGET` trên key thiếu trả nhiều phần tử null mà không cho biết nguyên nhân từng phần tử. Phân tích tại sao việc gọi `HGETALL` để giải quyết nghi vấn có thể tốn kém với Hash lớn.

### Bài 5 — Tránh race condition khi khởi tạo

Hai service đồng thời xử lý thông tin nickname của cùng user. Service A muốn đặt mặc định `Guest` nếu nickname chưa có; Service B nhận tên thật `Mai` từ người dùng. Hãy:

1. Viết một lịch thực thi `HGET` rồi `HSET` khiến A ghi đè tên thật.
2. Chuyển thao tác của A thành `HSETNX`.
3. Nêu khác biệt nếu toàn bộ Hash key chưa tồn tại và nghiệp vụ **không cho phép tự tạo hồ sơ mới**.
4. Đề xuất cách kiểm tra tồn tại key + thiếu field + ghi mặc định trong **một script nguyên tử**.

## 13. Câu hỏi tự kiểm tra

1. `HGET h f` trả null có chứng minh Redis key `h` không tồn tại không? Vì sao?
2. `HEXISTS h f` trả `0` phân biệt được key thiếu và field thiếu không?
3. Cần dùng lệnh nào để biết `h` là Hash, String hay key không tồn tại?
4. Vì sao một field có String rỗng `""` vẫn làm `HEXISTS h f` trả `1`?
5. `HSTRLEN h f` bằng `0` có bao nhiêu cách giải thích thông thường?
6. `HGETALL` trên key thiếu trả collection rỗng hay null bulk string?
7. `HMGET` trả nhiều null có đủ chứng minh Hash key thiếu không?
8. `HSET` trả `0` có đồng nghĩa ghi thất bại không?
9. Khi xóa field cuối cùng bằng `HDEL`, Redis key Hash sẽ thế nào?
10. `HSETNX h f v` khác `SET h v NX` ở cấp kiểm tra nào?
11. TTL của Redis key và TTL của Hash field khác nhau ra sao trên phiên bản hỗ trợ field expiration?
12. Tại sao `HGET` rồi `EXISTS` có thể cho kết luận sai khi nhiều client cùng ghi?
13. Nếu Redis `HGET` trả null nhưng tầng Java trả chuỗi `"null"`, cần kiểm tra những bước chuyển đổi nào?
14. Khi nào bạn nên dùng một Lua script thay vì kết hợp `TYPE` và `HGET` qua hai lần gọi từ Java?

## 14. Nguyên tắc cần nhớ

| Câu hỏi | Kiểm tra trực tiếp | Giới hạn cần nhớ |
|---|---|---|
| Key có tồn tại không? | `EXISTS h` hoặc `TYPE h` | Kết quả chỉ đúng tại thời điểm lệnh; không nói field nào có |
| Key có phải Hash không? | `TYPE h` | Key kiểu khác gây `WRONGTYPE` khi dùng lệnh Hash |
| Field có tồn tại không? | `HEXISTS h f` | Trả `0` cả khi key thiếu |
| Giá trị field là gì? | `HGET h f` | Null không phân biệt key thiếu/field thiếu |
| Field có String rỗng không? | `HGET` trả `""`, hoặc `HEXISTS = 1` và `HSTRLEN = 0` | Tránh tách các lệnh khi cần snapshot nguyên tử |
| Hash còn bao nhiêu field? | `HLEN h` | Bằng `0` trên key thiếu; không chứng minh có Hash rỗng |
| Tạo field mặc định an toàn? | `HSETNX h f value` | Có thể tạo cả Hash nếu key ban đầu thiếu |
| Cần phân loại key và field trong cùng trạng thái? | Lua script/Redis Function ngắn trên cùng key | Không tự bảo đảm trạng thái vẫn như thế sau khi trả kết quả |

**Kết luận:** `HGET` và `HEXISTS` trả kết quả “không tìm thấy field” giống nhau khi **Hash key thiếu** hoặc **field thiếu trong một Hash hiện có**. Muốn hiểu đầy đủ trạng thái phải quan sát thêm cấp key; muốn quyết định nghiệp vụ đúng trước concurrency, dùng primitive nguyên tử hoặc một nhóm thao tác có bảo đảm nhất quán phù hợp. Giữ rõ ranh giới giữa **null reply**, **String rỗng**, **giá trị literal “null”** và **lỗi giao thức/kiểu dữ liệu** khi lập trình Redis bằng Java.

### Tài liệu tham khảo

- [Redis HGET](https://redis.io/docs/latest/commands/hget/) — kết quả khi field không tồn tại.
- [Redis HEXISTS](https://redis.io/docs/latest/commands/hexists/) — kiểm tra sự hiện diện của field.
- [Redis HSET](https://redis.io/docs/latest/commands/hset/) và [HSETNX](https://redis.io/docs/latest/commands/hsetnx/) — ghi và tạo field có điều kiện.
- [Redis HDEL](https://redis.io/docs/latest/commands/hdel/) — xóa field, bao gồm trường hợp field cuối.
- [Redis HGETALL](https://redis.io/docs/latest/commands/hgetall/) và [HMGET](https://redis.io/docs/latest/commands/hmget/) — phản hồi collection và nhiều field.
- [Redis HLEN](https://redis.io/docs/latest/commands/hlen/), [HSTRLEN](https://redis.io/docs/latest/commands/hstrlen/), [TYPE](https://redis.io/docs/latest/commands/type/) và [EXISTS](https://redis.io/docs/latest/commands/exists/).
- [Redis HEXPIRE](https://redis.io/docs/latest/commands/hexpire/) và [HTTL](https://redis.io/docs/latest/commands/httl/) — tham khảo khi sử dụng TTL cấp field trên Redis hỗ trợ.
