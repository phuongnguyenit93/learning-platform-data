# Kiểu dữ liệu trả về giữa Lua và RESP trong Redis

Khi dùng `EVAL`, `EVALSHA` hoặc **Redis Functions** (`FCALL`), ứng dụng gửi một chương trình Lua đến Redis. Chương trình này gọi những lệnh Redis như `GET`, `HGETALL`, `SMEMBERS`, `INCR`, xử lý kết quả trong Lua rồi trả một giá trị về client. Có ít nhất **hai lần chuyển đổi kiểu dữ liệu** trên đường đi, và chúng không nhất thiết sử dụng cùng phiên bản giao thức.

Đó là nguồn gốc của những lỗi rất thực tế: một field không tồn tại được chuyển thành `false` thay vì `nil` trong Lua; `0` lại được đánh giá là **truthy**; số thập phân trả trực tiếp bị cắt phần lẻ; một Lua table có field đặt tên không biến thành JSON object; một mảng chứa lỗ `nil` bị cắt; hoặc cùng một script có thể được Java client diễn giải khác nhau khi dùng RESP2 và RESP3.

Bài thuộc chương **Lua và Functions** của mô-đun Redis, phục vụ việc thiết kế giao dịch nguyên tử, access control, cache, đồng thời, Redis Cluster và ứng dụng Java. Trọng tâm là **giao kèo dữ liệu đầu ra** giữa Redis command, Lua runtime, RESP và client, thay vì chỉ học cú pháp Lua.

> **Phạm vi phiên bản:** Các quy tắc cơ bản áp dụng cho scripting Lua của Redis. RESP3 và `redis.setresp(3)` có từ Redis 6.0; một số kiểu phản hồi nâng cao như big number/verbatim string được hỗ trợ trong Lua từ Redis 7.0. Redis Functions (`FUNCTION LOAD`/`FCALL`) xuất hiện từ Redis 7.0. Cần kiểm tra phiên bản Redis và driver Java thật trong dự án trước khi dùng ví dụ nâng cao.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ được luồng **Redis command → RESP → Lua → RESP → Java/CLI**, chỉ rõ điểm chuyển kiểu.
2. Phân biệt **RESP2** và **RESP3**, cũng như hai vai trò riêng của `redis.setresp(3)` và `HELLO 3`/`redis-cli -3`.
3. Đọc đúng các kiểu Lua nhận từ `redis.call()`/`redis.pcall()`: number, string, table, false/nil, status và error.
4. Dự đoán kết quả khi Lua trả number thập phân, boolean, table dạng mảng, table có key đặt tên hoặc table chứa `nil`.
5. Trả về **status**, **error**, **array**, **map**, **set**, **double** và **JSON string** theo mục đích ứng dụng.
6. Tránh những sai lầm như `if redis.call('EXISTS', key) then` hoặc xem Lua table là JSON object.
7. Biết lúc nào cần `redis.setresp(3)` để nhận RESP3 map/set/double **trong Lua**, và khi nào client phải dùng RESP3 để bảo toàn kiểu phản hồi ra ngoài.
8. Thiết kế hợp đồng response ổn định cho Lua/Functions được gọi từ Java Lettuce/Jedis.
9. Nhận biết giới hạn nguyên tử, lỗi runtime, Redis Cluster, hiệu năng và các trường hợp cần benchmark/kiểm thử tích hợp.

## 2. RESP là gì, và chuyển kiểu xảy ra ở đâu?

**Redis Serialization Protocol (RESP)** là giao thức Redis dùng để biểu diễn command và reply trên kết nối mạng. RESP2 có integer, bulk string, status, error, array và null. RESP3 mở rộng thêm Boolean, Double, Map, Set, Big Number, Verbatim String và các kiểu phản hồi khác.

Trong một lệnh thông thường:

```text
Java client  -- GET key -->  Redis
Java client  <-- RESP reply -- Redis
```

Trong một Lua script:

```mermaid
flowchart LR
    Client["Java / redis-cli<br/>EVAL hoặc FCALL"] --> Redis["Redis runtime"]
    Redis --> Internal["redis.call(command)"]
    Internal --> R1["Redis command reply<br/>RESP2 mặc định; có thể RESP3"]
    R1 --> Lua["Chuyển thành giá trị Lua"]
    Lua --> Ret["return value<br/>Lua → Redis reply"]
    Ret --> R2["RESP2 hoặc RESP3<br/>theo kết nối client"]
    R2 --> Client
```

**Có hai chiều chuyển đổi khác nhau:**

1. **Redis reply → Lua:** một lệnh được gọi bằng `redis.call()` hoặc `redis.pcall()` trả về giá trị Lua. Lua script mặc định dùng **quy tắc RESP2** cho phản hồi nội bộ, có thể đổi bằng `redis.setresp(3)`.
2. **Lua return → client reply:** khi script thực hiện `return`, Redis mã hóa giá trị thành RESP theo **phiên bản mà kết nối client sử dụng** (RESP2 hay RESP3). Không phải cứ gọi `redis.setresp(3)` trong script thì client lập tức được chuyển sang RESP3.

Hai việc chọn phiên bản này độc lập về mặt ý nghĩa. Một client RESP3 vẫn có thể gọi script đang nhận phản hồi nội bộ theo RESP2 mặc định.

### 2.1. Nhận diện vài kiểu trên dây

| Kiểu reply | RESP2 | RESP3 | Ví dụ ý nghĩa |
| --- | --- | --- | --- |
| Integer | Có | Có | `INCR` trả số nguyên |
| Bulk string | Có | Có | `GET` trả chuỗi |
| Simple status | Có | Có | `SET` trả trạng thái `OK` |
| Error | Có | Có, thêm loại lỗi khác | `WRONGTYPE` |
| Array | Có | Có | `LRANGE` |
| Null | Có dạng null bulk/array | Có null riêng | Key không tồn tại |
| Boolean | Không có kiểu boolean riêng | Có | `true`/`false` |
| Double | Không có kiểu double riêng | Có | Số thực có type riêng |
| Map | Không có kiểu map riêng | Có | `HGETALL` ở RESP3 |
| Set | Không có kiểu set riêng | Có | `SMEMBERS` ở RESP3 |
| Big number/verbatim | Không có kiểu riêng | Có | Một số reply nâng cao |

Cú pháp giao thức thô có ký tự tiền tố như `:` cho integer, `$` cho bulk string, `*` cho array, `%` cho map và `~` cho set. Trong bài lab, **không cần tự ghép các byte RESP**: `redis-cli` và thư viện client thực hiện phần mã hóa/giải mã.

## 3. Redis command → Lua: quy tắc RESP2 mặc định

Khi script không gọi `redis.setresp(3)`, Lua nhận phản hồi lệnh Redis theo quy tắc RESP2.

| Phản hồi command trong RESP2 | Kiểu Lua nhận được | Ví dụ |
| --- | --- | --- |
| Integer | `number` | `INCR`, `EXISTS`, `SISMEMBER` |
| Bulk string | `string` | `GET`, `HGET`, `ZSCORE` |
| Array | `table` kiểu sequence | `LRANGE`, `SMEMBERS`, `HGETALL` |
| Status | `table` với field `ok` | `SET` → `{ok='OK'}` |
| Error qua `redis.pcall` | `table` với field `err` | `{err='WRONGTYPE ...'}` |
| Null bulk/array | Lua Boolean `false` | `GET` một key không tồn tại |

**Lưu ý quyết định:** RESP2 null khi chuyển **vào Lua** là `false`, **không phải `nil`**. Một biến Lua có thể là `false` do Redis `GET` trả null, còn `nil` trong Lua mang ý nghĩa biến/table slot chưa có hoặc không được đặt.

### 3.1. `GET` cho key không tồn tại

```bash
redis-cli -2 EVAL "local v=redis.call('GET',KEYS[1]); return {type(v), v == false and 1 or 0}" 1 demo:lua:missing:12345
```

Giả sử key lab này chưa tồn tại, kết quả gồm:

```text
1) "boolean"
2) (integer) 1
```

`type(v)` là `boolean`, `v == false` là true, và biểu thức chọn giá trị số `1`. Vì thế, ở chế độ mặc định, kiểm tra:

```lua
local v = redis.call('GET', KEYS[1])

if v == false then
    return {err = 'missing key'}
end

return v
```

là cách diễn giải đúng **cho trường hợp GET null qua RESP2**. Nếu script đã gọi `redis.setresp(3)`, quy tắc sẽ khác: RESP3 null được chuyển thành Lua `nil`.

### 3.2. `SET` trả status, không phải string Lua

```bash
redis-cli -2 EVAL "local r=redis.call('SET',KEYS[1],ARGV[1]); return {type(r),r.ok}" 1 demo:lua:status hello
```

Kết quả logic:

```text
1) "table"
2) "OK"
```

`r` là bảng dạng `{ok='OK'}`. Nếu code Lua viết `if r == 'OK' then`, so sánh ấy sẽ **sai** dù lệnh SET thành công. Muốn đọc status, kiểm tra `r.ok`; muốn trả status cho client, có thể trực tiếp `return redis.call('SET',...)` hoặc dùng `redis.status_reply('OK')` sau khi đã xử lý nghiệp vụ đúng.

### 3.3. `HGETALL` trong RESP2 là một mảng phẳng

Chuẩn bị:

```bash
redis-cli HSET demo:lua:profile username linh level 7
redis-cli -2 EVAL "local a=redis.call('HGETALL',KEYS[1]); return {type(a),#a}" 1 demo:lua:profile
```

Nếu Hash có hai field, `HGETALL` ở RESP2 trở thành Lua table có **bốn phần tử**: tên field, value, tên field, value. Thứ tự các cặp không phải thứ tự nghiệp vụ được bảo đảm.

Do đó:

```lua
local flat = redis.call('HGETALL', KEYS[1])

for i = 1, #flat, 2 do
    local field = flat[i]
    local value = flat[i + 1]
    -- xử lý field và value
end
```

`flat.username` không tự hoạt động vì table được trả về **không phải map** ở RESP2.

## 4. Lua → RESP2: bảng chuyển đổi khi return

Khi client dùng RESP2 (ví dụ `redis-cli -2`), Redis mã hóa giá trị trả của Lua như sau:

| Giá trị Lua trả về | Kiểu RESP2 client nhận | Điều cần nhớ |
| --- | --- | --- |
| `return 10` | Integer 10 | Không phải String |
| `return 3.75` | Integer 3 | **Mất phần thập phân** |
| `return 'hello'` | Bulk string | Client có thể giải thành String |
| `return {1, 'x', 3}` | Array | Mảng giữ thứ tự theo chỉ số Lua |
| `return true` | Integer 1 | RESP2 không có Boolean riêng |
| `return false` | Null | Không phải Integer 0 |
| `return nil` | Null | Trường hợp không có giá trị |
| `return {ok='READY'}` | Status reply | Không là map thông thường |
| `return {err='INVALID_INPUT'}` | Error reply | Client có thể ném exception |
| `return {name='Linh', score=10}` | Array rỗng | Field string-key thông thường **không tự được serialize** |

Một số quy tắc quan trọng:

- Lua dùng kiểu `number` cho số, nhưng **Lua number thông thường được chuyển thành integer reply**, loại bỏ phần thập phân nếu dùng đường chuyển kiểu mặc định.
- Một table dạng sequence chỉ được chuyển cho các **phần tử liên tiếp** từ chỉ số 1.
- Key có tên như `name`, `score` không tự xuất hiện trong RESP2 array.
- Table đặc biệt với một field `ok` hoặc `err` có ý nghĩa status/error, khác table object thông thường.

### 4.1. Thử số, chuỗi, boolean và null

```bash
redis-cli -2 EVAL "return 10" 0
redis-cli -2 EVAL "return 3.75" 0
redis-cli -2 EVAL "return '3.75'" 0
redis-cli -2 EVAL "return true" 0
redis-cli -2 EVAL "return false" 0
redis-cli -2 EVAL "return nil" 0
```

Kết quả mong đợi theo kiểu:

```text
10        -> (integer) 10
3.75      -> (integer) 3
'3.75'    -> "3.75"
true      -> (integer) 1
false     -> (nil)
nil       -> (nil)
```

Chú ý `false` và `nil` đều có thể hiện ra là null ở client RESP2, nhưng **đây là hai giá trị Lua khác nhau**. Redis driver có thể chuyển null thành `null` của Java, Optional rỗng hoặc đại diện khác tùy API.

### 4.2. Return status/error có chủ đích

```bash
redis-cli -2 EVAL "return {ok='READY'}" 0
redis-cli -2 EVAL "return {err='INVALID_INPUT'}" 0
```

Có thể dùng helper tương đương:

```lua
return redis.status_reply('READY')
-- hoặc, ở nhánh báo lỗi:
-- return redis.error_reply('INVALID_INPUT')
```

Hai cách tạo `{ok=...}`/`{err=...}` và helper trên phục vụ **hợp đồng status/error**; không dùng để biểu diễn một đối tượng JSON có field `ok`/`err`. Error reply thường được client Java xử lý theo **đường lỗi/exception**, khác với một String bình thường.

## 5. Mảng Lua: chỉ số bắt đầu từ 1, lỗ nil và key đặt tên

Lua table vừa có thể chứa phần tử mảng (`t[1]`, `t[2]`), vừa có thể chứa key đặt tên (`t.name`). Nhưng khi chuyển table dạng array sang RESP2, Redis chủ yếu duyệt **dãy chỉ số từ 1 cho tới vị trí nil đầu tiên**.

### 5.1. Phần tử nil làm mảng bị cắt

```bash
redis-cli -2 EVAL "return {10,'A',nil,'C'}" 0
```

Kết quả chỉ có:

```text
1) (integer) 10
2) "A"
```

Vì ô thứ ba là `nil`, Redis dừng việc chuyển sequence. `'C'` ở vị trí sau **không đi qua** RESP array, dù table Lua có thể giữ nó. Không nên dùng `nil` làm giá trị “placeholder” trong mảng trả về.

Nếu client cần placeholder ở giữa:

```bash
redis-cli -2 EVAL "return {10,'A',false,'C'}" 0
```

Bốn vị trí vẫn được trả theo ngữ nghĩa RESP2, với phần tử thứ ba là **null**. Đây là ví dụ một vị trí `false` **khác `nil` trong cách lưu table**, dù lúc đi ra RESP2 cả hai có thể liên quan đến null.

### 5.2. Map Lua thường không tự được serialize

```bash
redis-cli -2 EVAL "return {name='linh',active=true,score=7}" 0
```

Kết quả là **array rỗng** ở dạng trả RESP2 thông thường, vì table không có chuỗi chỉ số liên tiếp `1,2,...`. Redis không tự coi mọi Lua table có string keys là JSON object.

**Ba cách biểu diễn một object có chủ đích:**

1. **Array với schema vị trí cố định**: `{'linh', true, 7}` — gọn, nhưng Java phải hiểu thứ tự.
2. **JSON string**: `cjson.encode({name='linh',active=true,score=7})` — client nhận một String và parse JSON.
3. **RESP3 map**: `{map={name='linh',active=true,score=7}}` — cần cân nhắc cách client RESP2/RESP3 nhận kết quả và kiểu nested value.

### 5.3. Thứ tự mảng là hợp đồng API

```lua
return {
    'FOUND',
    'order-1001',
    3
}
```

Client phải biết:

- phần tử 1 là status,
- phần tử 2 là order ID,
- phần tử 3 là count.

Nếu sau này chèn thêm trường tại vị trí 2, API Java cũ có thể đọc sai mà không báo lỗi. Với hợp đồng dài hạn, hãy version hóa schema hoặc trả JSON string/RESP3 map có tên field, sau đó kiểm thử driver theo phiên bản giao thức.

## 6. Hai bẫy về điều kiện: Lua coi `0` là true và RESP2 null thành false

Lua khác nhiều ngôn ngữ ở một điểm cực quan trọng: **chỉ `false` và `nil` là falsy**. Các giá trị sau đều là **truthy**:

- Số `0`.
- Chuỗi rỗng `''`.
- Table rỗng `{}`.

### 6.1. Sai: dùng `EXISTS` trực tiếp làm điều kiện

```lua
if redis.call('EXISTS', KEYS[1]) then
    return 'EXISTS'
end
return 'MISSING'
```

`EXISTS` trả **0 hoặc 1** dưới dạng Lua number trong RESP2. Cả `0` và `1` đều truthy, nên đoạn mã **luôn trả `EXISTS`** nếu lệnh chạy hợp lệ.

Cách đúng:

```lua
if redis.call('EXISTS', KEYS[1]) == 1 then
    return 'EXISTS'
end
return 'MISSING'
```

### 6.2. Sai tương tự với `SISMEMBER`

```lua
local isMember = redis.call('SISMEMBER', KEYS[1], ARGV[1])

-- Sai: 0 vẫn truthy trong Lua!
if isMember then
    return 'YES'
end
```

Cách đúng:

```lua
if isMember == 1 then
    return 'YES'
end

return 'NO'
```

### 6.3. Đọc `GET` khi có/không có key

```lua
local value = redis.call('GET', KEYS[1])

if not value then
    return 'MISSING'
end

return value
```

Với mặc định RESP2, `GET` của key không tồn tại thành Lua `false`. `if not value` xử lý đúng. Nếu script dùng RESP3 bên trong, null sẽ thành `nil` và biểu thức `if not value` **vẫn đúng**.

Tuy nhiên, nếu muốn phân biệt chính xác `nil` với `false` trong một API có nhiều nguồn dữ liệu, phải kiểm tra kiểu/giá trị và phiên bản RESP, không mặc định chúng tương đương mọi tình huống.

## 7. Số thực: `3.75` thành `3`, nhưng `ZSCORE` thường là string

Giả sử Redis lưu điểm số dạng String:

```bash
redis-cli SET demo:lua:amount 3.75
redis-cli -2 EVAL "local v=redis.call('GET',KEYS[1]); return tonumber(v)" 1 demo:lua:amount
redis-cli -2 EVAL "return redis.call('GET',KEYS[1])" 1 demo:lua:amount
```

Kết quả:

- `tonumber('3.75')` là Lua number 3.75, khi return mặc định qua RESP2 trở thành **integer 3**.
- `return redis.call('GET',...)` giữ giá trị dạng **bulk string `'3.75'`**.

Tương tự, nhiều lệnh Redis có dữ liệu thập phân như `ZSCORE` trả text thể hiện số, không phải tự trả typed double ở RESP2.

### 7.1. Giữ phần thập phân bằng String

```lua
local n = 3.75
return tostring(n)
```

Phản hồi là bulk string. Client Java phải parse thành `BigDecimal`/`Double` phù hợp với ngữ nghĩa. `tostring` là minh họa; với tiền hoặc giá trị cần chính xác, chọn biểu diễn decimal/string và quy tắc làm tròn, không phụ thuộc số thực binary floating point để tính tiền.

### 7.2. Giữ typed Double bằng RESP3

Khi client dùng RESP3:

```bash
redis-cli -3 EVAL "return {double=3.75}" 0
```

Lua table đặc biệt `{double=...}` biểu diễn RESP3 Double. Kiểu dữ liệu client nhìn thấy phụ thuộc driver, nhưng khác về giao thức so với bulk string.

**Nếu client dùng RESP2**, Redis phải chuyển typed RESP3 Double sang representation mà RESP2 hỗ trợ. Đừng dựa vào cách hiển thị ấy để suy đoán client nào cũng sẽ nhận một đối tượng số thực giống nhau.

### 7.3. Nguyên tắc với số nguyên lớn

RESP2 integer có giới hạn miền số nguyên của giao thức, trong khi Lua thường dùng `number` dạng số thực nhị phân. Những định danh số nguyên có độ lớn vượt khả năng biểu diễn chính xác của number có nguy cơ bị làm tròn ngay **trong Lua**.

Khi cần bảo toàn ID lớn, version hoặc mã số chính xác:

- Truyền/giữ dạng **string** khi có thể.
- Không tự ép `tonumber` cho một ID chỉ vì nó trông giống chữ số.
- Nếu thật sự cần Big Number typed RESP3, kiểm tra Redis version và loại wrapper tương ứng thay vì dựa vào Lua floating number.

## 8. `redis.call()`, `redis.pcall()` và lỗi trả về

Cả hai hàm dùng để gọi command Redis trong script/Function:

- `redis.call(...)`: khi command lỗi, lỗi được phát lên script/client và có thể làm luồng thực thi dừng theo cách Redis xử lý.
- `redis.pcall(...)`: khi command lỗi, lỗi được trả **vào Lua** dưới dạng table có field `err` để script tự xử lý.

### 8.1. Thử với key sai kiểu

```bash
redis-cli SET demo:lua:not-list text
redis-cli -2 EVAL "return redis.call('LPUSH',KEYS[1],'x')" 1 demo:lua:not-list
```

`LPUSH` lỗi `WRONGTYPE` vì key đang là String. Ở `redis.call`, script không thể tiếp tục xử lý kết quả lỗi như một giá trị thông thường nếu không có cơ chế bắt lỗi thích hợp.

Trong khi đó:

```bash
redis-cli -2 EVAL "local r=redis.pcall('LPUSH',KEYS[1],'x'); if r.err then return {'FAILED',r.err} end; return {'OK',r}" 1 demo:lua:not-list
```

Trả một array gồm status và văn bản lỗi. Đây là **một kết quả dữ liệu bình thường** nếu bạn chọn cách trả mảng String, khác với việc `return r` trực tiếp để Redis phát ra **error reply**.

### 8.2. Dùng error reply khi muốn client xử lý đường lỗi

```lua
local result = redis.pcall('LPUSH', KEYS[1], ARGV[1])

if result.err then
    return redis.error_reply('APP_WRITE_FAILED: ' .. result.err)
end

return redis.status_reply('OK')
```

Trong ứng dụng Java, một error reply có thể được driver chuyển thành exception. Đừng dùng `return {err='...'}` cho một nhánh lỗi rồi ở Java lại cố parse nó như JSON object hay array thành công.

### 8.3. Không có rollback tự động với lỗi runtime

Lua script/Function thực thi nguyên tử đối với lệnh từ client khác trong thời gian chạy, **nhưng Redis không rollback những thay đổi đã thực hiện nếu script gặp lỗi sau đó**.

```lua
redis.call('INCR', KEYS[1])
redis.call('LPUSH', KEYS[2], 'event')  -- có thể WRONGTYPE
return 'DONE'
```

Nếu `INCR` thành công và `LPUSH` lỗi, thay đổi của `INCR` có thể đã xảy ra. Vì vậy:

1. Validate input và kiểu dữ liệu **trước khi ghi** khi có thể.
2. Dùng `redis.pcall` có chủ đích khi muốn xử lý lỗi, nhưng không nhầm nó với cơ chế rollback.
3. Thiết kế tác động nghiệp vụ có thể retry/idempotent.
4. Trong Cluster, khai báo các key qua `KEYS` và đảm bảo ràng buộc slot.

## 9. RESP3 ở chiều Redis → Lua: `redis.setresp(3)`

Lua script mặc định nhận reply lệnh Redis theo RESP2, ngay cả khi client đang dùng RESP3. Muốn lệnh `redis.call()`/`redis.pcall()` **trong script** nhận mapping RESP3, gọi:

```lua
redis.setresp(3)
```

Sau đó, các lệnh trả RESP3 Map, Set, Double, Boolean hoặc Null có mapping Lua tương ứng.

| Reply RESP3 từ command | Lua nhận được |
| --- | --- |
| Integer | `number` |
| String | `string` |
| Array | Table dạng array |
| Map | `{map = {...}}` |
| Set | `{set = {...}}`, trong đó phần tử của Set được biểu diễn bằng **key** có giá trị true |
| Null | `nil` |
| Boolean true/false | Lua `true`/`false` |
| Double | `{double = number}` |
| Big Number | `{big_number = string}` |
| Verbatim String | `{verbatim_string = {string=..., format=...}}` |

Redis 7+ mới hỗ trợ các mapping Big Number/Verbatim String đã nêu trong Lua API; cần kiểm tra version khi dùng. Những kiểu RESP3 khác như attributes hoặc streamed aggregate **không phải đều được Redis Lua API hỗ trợ**.

### 9.1. `HGETALL`: mảng RESP2 thành map RESP3

```bash
redis-cli -3 EVAL "redis.setresp(3); local r=redis.call('HGETALL',KEYS[1]); return {type(r),type(r.map),r.map.username}" 1 demo:lua:profile
```

Với Hash đã tạo ở mục 3, kết quả về mặt giá trị gồm:

```text
"table"
"table"
"linh"
```

Lý do: ở RESP3, `HGETALL` trả Map; Lua nhận một table đặc biệt với field `map` chứa ánh xạ tên field → value. Bây giờ `r.map.username` có nghĩa, trong khi `r.username` vẫn không phải cách truy cập đúng đối với wrapper này.

### 9.2. `SMEMBERS`: mảng RESP2 thành Set RESP3

Chuẩn bị:

```bash
redis-cli SADD demo:lua:roles editor reviewer
redis-cli -3 EVAL "redis.setresp(3); local r=redis.call('SMEMBERS',KEYS[1]); return {type(r),type(r.set),r.set.editor == true}" 1 demo:lua:roles
```

Kết quả về nội dung:

```text
"table"
"table"
true   (Boolean RESP3 trong client RESP3)
```

Với `redis.setresp(3)`, phần tử Set trở thành **key trong table `r.set`** với value Boolean true. Không dùng `#r.set` để đếm Set đó: toán tử độ dài `#` trong Lua dành cho sequence, không đếm số field của map.

Dùng:

```lua
local reply = redis.call('SMEMBERS', KEYS[1])
local memberCount = 0

for _ in pairs(reply.set) do
    memberCount = memberCount + 1
end

return memberCount
```

Hoặc tốt hơn, nếu chỉ cần số member của Set, gọi thẳng `SCARD`; nếu chỉ cần kiểm tra một member, gọi `SISMEMBER`.

### 9.3. RESP3 null đi vào Lua dưới dạng `nil`

```bash
redis-cli -3 EVAL "redis.setresp(3); local v=redis.call('GET',KEYS[1]); return type(v)" 1 demo:lua:missing:12345
```

Khi key không tồn tại, kết quả là String `"nil"` vì `type(v)` trả tên kiểu Lua. So với mục 3.1: **mặc định RESP2 → Lua false**, còn **`redis.setresp(3)` → Lua nil**.

Đó là khác biệt ảnh hưởng tới code viết `if value == false`. Muốn hỗ trợ cả hai, có thể dùng `if not value` nếu biết giá trị hợp lệ của command không phải boolean false có ý nghĩa nghiệp vụ.

## 10. Lua → RESP3: Boolean, Map, Set, Double và Null

Đường **Lua return → client** phụ thuộc giao thức **kết nối của caller**. Để thử RESP3 từ CLI, dùng `redis-cli -3` (trên bản CLI hỗ trợ); không chỉ gọi `redis.setresp(3)` trong script rồi mặc định caller đã đổi protocol.

| Lua return | Client RESP3 nhận | Lưu ý |
| --- | --- | --- |
| `true` / `false` | Boolean true / false | Khác RESP2: 1 / null |
| `nil` | Null | Không có giá trị |
| `{double = 3.75}` | Double 3.75 | Không phải table object |
| `{map = {name='linh', level='7'}}` | Map | Giá trị phải serializable và phù hợp type |
| `{set = {editor=true, reviewer=true}}` | Set | Dùng key table làm member Set |
| `{1, 2, 3}` | Array | Trật tự được bảo toàn theo chỉ số |
| `{ok='DONE'}` | Status | Không biến thành map chỉ vì có field tên `ok` |
| `{err='INVALID'}` | Error | Client xử lý đường lỗi |

### 10.1. So sánh Boolean trong RESP2 và RESP3

```bash
redis-cli -2 EVAL "return {true,false}" 0
redis-cli -3 EVAL "return {true,false}" 0
```

Phản hồi theo giá trị:

```text
RESP2: [integer 1, null]
RESP3: [Boolean true, Boolean false]
```

Đây là lý do không nên thiết kế một Java decoder mặc định **mọi giá trị trong mảng đều là String**. RESP3 Boolean có thể thành kiểu boolean Java; RESP2 false thường biến thành null ở vị trí tương ứng.

### 10.2. Map có tên field khi dùng RESP3

```bash
redis-cli -3 EVAL "return {map={name='linh',count=2,active=true}}" 0
```

Phản hồi là một RESP3 Map. Redis không bảo đảm client in Map theo thứ tự field được viết trong Lua, vì Lua table với key đặt tên không có thứ tự tuần tự như array.

Nếu caller đang dùng RESP2:

```bash
redis-cli -2 EVAL "return {map={name='linh',count=2,active=true}}" 0
```

Redis có thể chuyển phản hồi Map thành **array phẳng xen kẽ key/value** để phù hợp RESP2. Một driver đang mong `Map<String,Object>` thật có thể nhận một collection theo cặp, nên phải kiểm thử với giao thức đã chọn.

### 10.3. Tạo Set RESP3

```bash
redis-cli -3 EVAL "return {set={apple=true,orange=true}}" 0
```

Client RESP3 nhận Set hai phần tử; thứ tự không được bảo đảm. Giá trị Lua của key bên trong `set` có thể bị bỏ qua khi mã hóa Set; chính **key** đại diện member.

Nếu mục tiêu của Java là một **danh sách có thứ tự xác định**, không trả Set rồi suy luận thứ tự. Dùng array đã sort hoặc trả JSON với thứ tự được định nghĩa.

### 10.4. `redis.setresp(3)` không tự đổi phiên bản client

Phân biệt hai lệnh thử nghiệm:

```bash
redis-cli -2 EVAL "redis.setresp(3); return true" 0
redis-cli -3 EVAL "return true" 0
```

- Lệnh 1: **script nhận command replies theo RESP3**, nhưng return Boolean true được trả cho **client RESP2** ⇒ integer 1.
- Lệnh 2: script không cần `redis.setresp(3)`, nhưng **client dùng RESP3** ⇒ Boolean true.

Vì thế, quy tắc ngắn gọn là **`redis.setresp` điều khiển Lua nhận gì; `HELLO`/client protocol điều khiển caller nhận gì**.

## 11. Sự khác nhau giữa typed RESP và JSON String

Redis scripting có sẵn thư viện JSON thông qua `cjson`. Khi cần trả một đối tượng có schema tự mô tả và client hỗ trợ parse JSON, có thể mã hóa thành String:

```bash
redis-cli -2 EVAL "return cjson.encode({name='linh',count=2,active=true})" 0
```

Kết quả là **bulk string chứa JSON text**, chẳng hạn:

```json
{"active":true,"count":2,"name":"linh"}
```

Thứ tự field có thể khác; JSON object **không được bảo đảm thứ tự field**. Client nhận **String**, sau đó tự parse JSON; Redis không phát RESP3 Map chỉ vì nội dung String có dạng JSON.

### 11.1. Không nhầm `cjson.null` với Lua nil/false

Trong Lua `cjson`, JSON `null` có thể được đại diện bằng một **giá trị sentinel riêng** như `cjson.null` khi decode. Nó không giống Lua `nil` hoặc `false` theo mọi phép so sánh. Nếu cần giữ field JSON null:

```lua
local document = {
    id = 'order-1001',
    location = cjson.null,
    active = false
}

return cjson.encode(document)
```

Kết quả là JSON text có các field `location: null` và `active: false`, thay vì bị mất field do gán Lua `nil`.

### 11.2. Tránh dùng `cjson.encode` để che lấp thiết kế API

Chuyển mọi response sang JSON String mang một số chi phí:

- Thêm bước serialize ở Redis, parse ở Java.
- Có overhead số byte (tên field, dấu ngoặc và ký tự escape).
- Mất lợi ích typed RESP3 Map/Set/Double ở tầng giao thức.
- Phải quản lý version của schema JSON và quy tắc null/number.

Đổi lại JSON String có thể dễ tích hợp với những client chỉ quen String. Hãy chọn **một hợp đồng ổn định** và đo chi phí theo payload thật, không chuyển đổi qua lại chỉ để né xử lý type.

## 12. Redis Functions dùng cùng quy tắc Lua/RESP

Từ Redis 7.0, **Redis Functions** cho phép đăng ký hàm Lua trong thư viện được quản lý ở server. Thay vì gửi mã mỗi lần qua `EVAL`, client gọi tên hàm bằng `FCALL` hoặc `FCALL_RO` khi phù hợp.

**Quan trọng:** Cùng runtime Lua/Redis API thì cùng phải chú ý tới chuyển đổi RESP2/RESP3. `FCALL` không tự biến Lua table thành JSON và không tự trả float đúng kiểu nếu code return một Lua number thông thường.

### 12.1. Ví dụ thư viện chức năng đơn giản

Mã thư viện (minh họa nội dung một file .lua, chưa ghi file riêng):

```lua
#!lua name=lesson_reply_types

redis.register_function('read_profile', function(keys, args)
    -- Redis 6+/Functions Redis 7+: nhận HGETALL ở dạng RESP3 map.
    redis.setresp(3)

    local reply = redis.call('HGETALL', keys[1])
    return reply
end)

redis.register_function('check_key', function(keys, args)
    if redis.call('EXISTS', keys[1]) == 1 then
        return true
    end
    return false
end)
```

Nếu thư viện được nạp thành công vào Redis 7+ theo quy trình `FUNCTION LOAD`, có thể gọi:

```bash
redis-cli -3 FCALL read_profile 1 demo:lua:profile
redis-cli -3 FCALL check_key 1 demo:lua:profile
```

Kết quả `read_profile` là Map tương ứng ở client RESP3 khi Hash có dữ liệu; `check_key` là Boolean. **Trên client RESP2**, các kiểu nâng cao sẽ được chuyển đổi theo khả năng giao thức, có thể khác hình dạng mà ứng dụng mong muốn.

### 12.2. Nạp Functions trong lab

Khi có file thư viện `lesson_reply_types.lua` chứa mã trên, trên shell Bash có thể nạp từ stdin:

```bash
redis-cli -x FUNCTION LOAD < lesson_reply_types.lua
```

Đây là hướng dẫn triển khai **nếu người học tự tạo file lab trong môi trường riêng**, không yêu cầu sửa bất kỳ file nào ngoài phạm vi bài học hiện tại. Với môi trường dùng chung, việc nạp thư viện Function có thể ảnh hưởng namespace và quyền; cần xác nhận tên thư viện, ACL và kế hoạch cập nhật bằng `FUNCTION LOAD REPLACE` nếu được phép.

### 12.3. `redis.setresp(3)` áp dụng cho cả EVAL và Functions

Chuyển phiên bản phản hồi nội bộ có thể được dùng trong cả script lẫn Function. Tuy nhiên, **caller vẫn quyết định RESP2/RESP3 ở kết nối**, nên việc cùng một Function được gọi bởi Java app cũ RESP2 và Java app mới RESP3 có thể tạo ra các kiểu phản hồi khác nhau ở client.

Cần có **contract tests** với cả hai phiên bản protocol nếu hệ thống đang chuyển đổi driver.

## 13. Truyền `KEYS`, `ARGV` và phản hồi thành array ổn định

Một Lua script thường nhận:

```text
EVAL script numkeys key1 key2 ... arg1 arg2 ...
```

- `KEYS[1]`, `KEYS[2]` là tên key được caller khai báo.
- `ARGV[1]`, `ARGV[2]` là argument không phải key.
- Những giá trị truyền qua Redis protocol thường đến Lua dưới dạng **chuỗi**, kể cả khi người gọi nhìn chúng như số.

### 13.1. Chuyển số đầu vào có kiểm soát

```lua
local amount = tonumber(ARGV[1])

if not amount or amount < 1 or amount ~= math.floor(amount) then
    return redis.error_reply('INVALID_AMOUNT')
end

local nextValue = redis.call('INCRBY', KEYS[1], amount)

-- Trả hợp đồng array có schema vị trí rõ ràng.
return {'OK', tostring(nextValue)}
```

Vì `tonumber` có thể trả `nil`, phải validate **trước khi gọi `INCRBY`**. Ở đây `tostring(nextValue)` giúp phần tử thứ hai luôn là String, phù hợp Java consumer đã thỏa thuận đọc hai String.

Đây là lựa chọn schema response, **không bắt buộc**: nếu client có typed decoder ổn định, có thể trả `{'OK', nextValue}` và xử lý phần tử 2 là Integer.

### 13.2. Không gửi key ẩn trong ARGV

Trong Redis Cluster, script/Function phải được gọi với các key thích hợp được khai báo và nằm trên các slot được phép. Không tự tạo tên key động từ `ARGV` để lách quy tắc định tuyến. Khi script truy cập nhiều key cần cùng hash slot, thiết kế tag rõ ràng:

```text
cache:{user42}:value
cache:{user42}:lock
cache:{user42}:metadata
```

Ràng buộc này độc lập với việc Lua trả String, Array hay Map: **response type không thay đổi luật phân phối key**.

## 14. Java Lettuce: chọn kiểu `ScriptOutputType` đúng hợp đồng

Khi Java gọi Lua qua Lettuce, thư viện cần biết kiểu kết quả dự kiến để giải mã. Các phiên bản Lettuce cung cấp cơ chế như `ScriptOutputType` với lựa chọn `INTEGER`, `VALUE`, `MULTI`, `STATUS`, `BOOLEAN` tùy API.

Điều quan trọng là **khớp loại response với giá trị script thật sự trả về**. Nếu Lua trả array mà Java decoder đòi một Integer, kết quả có thể sai kiểu hoặc gây exception.

### 14.1. Ví dụ trả hai String để tránh nhập nhằng RESP2/RESP3

Mã Java 17/Lettuce minh họa API đồng bộ:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;

public final class LuaReplyTypesExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "demo:lua:java:counter";
            redis.set(key, "5");

            String lua = """
                    local raw = redis.call('GET', KEYS[1])
                    if not raw then
                        return {'MISSING', '0'}
                    end
                    return {'FOUND', raw}
                    """;

            // Lua trả array gồm hai bulk strings, phù hợp MULTI.
            List<Object> reply = redis.eval(
                    lua, ScriptOutputType.MULTI, new String[]{key}
            );

            if (reply == null || reply.size() != 2) {
                throw new IllegalStateException("Unexpected Lua reply");
            }

            String status = String.valueOf(reply.get(0));
            String value = String.valueOf(reply.get(1));

            System.out.println(status + ": " + value);
        } finally {
            client.shutdown();
        }
    }
}
```

**Ý tưởng cốt lõi:** Lua trả array theo vị trí `['FOUND','5']`; phía Java phải kiểm tra kích thước, thứ tự và kiểu phần tử. Đây là ví dụ **đọc String**; ở ứng dụng có codec nhị phân, phản hồi có thể được giải mã ra `byte[]` hoặc kiểu khác tùy client API.

### 14.2. Hợp đồng kết quả phải chỉ rõ kiểu và trường hợp null

| Lua/script return | Dạng reply | Java cần chuẩn bị |
| --- | --- | --- |
| `return 42` | Integer | Long/Integer theo API decoder |
| `return '42'` | Bulk string | String |
| `return {42,'ok'}` | Array | List/collection với phần tử khác kiểu |
| `return false` ở RESP2 | Null | Null check |
| `return true` ở RESP3 | Boolean | Boolean decoder |
| `return {ok='DONE'}` | Status | Status String hoặc wrapper của client |
| `return {err='INVALID'}` | Error | Exception/error handling |
| `return {map={...}}` ở RESP3 | Map | Decoder Map, kiểu field/value |
| `return cjson.encode({...})` | Bulk string JSON | Parse bằng Jackson/Gson |
| `return {double=3.75}` ở RESP3 | Double | Decoder hỗ trợ kiểu Double |

Đừng suy đoán kiểu từ output văn bản của `redis-cli` rồi hard-code Java cast. RESP2/RESP3, codec và client version đều ảnh hưởng cách đối tượng được biểu diễn trong Java.

### 14.3. Kiểm thử nhất quán với Java server/API

Khi thay protocol version hoặc Redis client:

1. Kiểm tra `EVAL` trả scalar String/Integer.
2. Kiểm tra array nhiều kiểu (Integer, String, null).
3. Kiểm tra status và error reply qua driver.
4. Kiểm tra map/set/double nếu dùng RESP3.
5. Kiểm tra null vs false khi key không tồn tại.
6. Kiểm tra Lua error sau một Redis write: không giả định rollback.
7. Kiểm tra timeout, retry và phản hồi bị mất.
8. Kiểm tra Unicode tiếng Việt và dữ liệu binary.
9. Kiểm tra cả `FCALL` nếu ứng dụng dùng Functions.
10. Kiểm tra execution trên Redis Cluster nếu khai báo nhiều key.

## 15. Những lỗi liên quan kiểu dữ liệu trong Lua và cách tránh

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `GET` key thiếu nhưng `value == nil` false | RESP2 null → Lua Boolean false | Dùng `if not value` hoặc xử lý rõ quy tắc RESP |
| `EXISTS` trả 0 mà `if ... then` vẫn vào nhánh đúng | Số 0 là truthy trong Lua | So sánh `== 1` hoặc `== 0` |
| `return 3.75` nhưng client nhận 3 | Lua number → integer reply | Trả String hoặc RESP3 `{double=...}` |
| `return {x=1,y=2}` thành array rỗng | Table associative không tự thành map RESP2 | Dùng JSON string hoặc RESP3 map wrapper |
| Mảng `{1,nil,3}` chỉ trả 1 | Lua sequence bị cắt tại ô nil | Dùng placeholder `false` hoặc cấu trúc có schema khác |
| `SMEMBERS` trả table nhưng `#result.set` bằng 0 | RESP3 Set được biểu diễn qua key table | Dùng membership/pairs hoặc `SCARD` |
| `HGETALL` không có `result.username` | RESP2 là array phẳng, RESP3 là `result.map.username` | Chọn protocol và access shape đúng |
| `SET` trả `{ok='OK'}` nên so sánh bằng String sai | Status reply → Lua table với field `ok` | Đọc `result.ok` |
| `redis.pcall` trả lỗi nhưng script vẫn xử lý như thành công | Không kiểm tra `result.err` | Kiểm tra error table, trả lỗi/nhánh xử lý rõ |
| Java nhận nil thành null rồi dereference | RESP null được driver map sang null | Null-check và version contract |
| Java mong RESP3 map nhưng caller đang RESP2 | Giao thức caller vẫn là RESP2 | Bật RESP3 phù hợp và kiểm thử hoặc chọn JSON |
| `redis.setresp(3)` không làm client nhận Map | Nó chỉ đổi **phản hồi command trong script** | Chọn protocol caller bằng driver/HELLO |
| Array RESP2 chứa phần tử khác kiểu | Script trả mixed-type sequence | Xác định schema và Java decoder đúng |
| JSON encode table rỗng sai kỳ vọng | Lua table rỗng mơ hồ array/object theo library | Tránh dựa vào inference; test `cjson` và schema |
| ID lớn bị mất chính xác | Ép số nguyên rất lớn qua Lua number | Dùng String, kiểm soát ngưỡng |
| Script lỗi sau INCR làm counter vẫn tăng | Script không rollback side effects đã chạy | Validate trước ghi và idempotency |
| Cùng Function trả kiểu khác với hai client | Một caller RESP2, một caller RESP3 | Contract test và versioning |
| Lua trả payload khổng lồ làm server chậm | Tạo array/JSON lớn, tốn RAM và network | Giới hạn response/pagination, đo latency |

## 16. Vận hành: kích thước reply và chi phí chuyển đổi

Dù Lua cho phép trả array, map hay JSON string, Redis phải:

1. Chạy các command trong script.
2. Chuyển kết quả command sang Lua theo protocol nội bộ.
3. Xây dựng những table/String mà script cần.
4. Chuyển kết quả `return` sang RESP cho caller.
5. Truyền payload về mạng; client Java giải mã đối tượng.
6. Giải phóng hoặc tái sử dụng bộ nhớ trung gian theo runtime.

Một script trả **hàng trăm nghìn member** có thể làm tăng CPU, độ trễ, output buffer và Java heap. Không cố khắc phục bằng cách chuyển array lớn thành một JSON string lớn: tổng số byte và chi phí serialize/parse vẫn có thể cao.

### 16.1. Quan sát ở Redis

```bash
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO memory
redis-cli INFO clients
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

Tùy cấu hình, `SLOWLOG` giúp xác định lệnh script chạy lâu; độ trễ mạng/parse tại Java phải đo thêm ở phía client. Redis script chạy nguyên tử và có thể chặn các lệnh client khác trong lúc chạy; tránh vòng lặp phức tạp và trả một khối dữ liệu không giới hạn.

### 16.2. Giới hạn nội dung trả về theo mục tiêu

Thay vì:

```lua
return redis.call('SMEMBERS', KEYS[1])
```

trên một Set có hàng triệu member, nếu API chỉ cần số lượng, nên dùng:

```lua
return redis.call('SCARD', KEYS[1])
```

Nếu API chỉ cần kiểm tra membership, dùng `SISMEMBER` và chuyển thành Boolean/Integer hợp đồng ổn định. Nếu cần phân trang/duyệt, dùng các lệnh phù hợp như `SSCAN` với cursor, thay vì một lần trả toàn bộ dữ liệu khổng lồ.

### 16.3. Bảo vệ trước lỗi parse và runtime

- Validate số và kích thước `ARGV`; không gọi `tonumber` rồi dùng kết quả `nil` mà không kiểm tra.
- Giới hạn số phần tử table trả về.
- Phân biệt error reply với giá trị dữ liệu đại diện lỗi.
- Không đặt thông tin nhạy cảm vào error String hoặc log payload đầy đủ.
- Thiết kế idempotency trước khi tự retry script sau timeout.
- Không coi Lua trả error đồng nghĩa Redis đã rollback các side effect.
- Trong Cluster, khai báo key đúng `KEYS` và tuân thủ hash slot.

## 17. Bài lab tổng hợp: một bảng kết quả dự đoán

Các lệnh sau độc lập; thực hiện trên Redis lab. Bảng giúp kiểm tra ngữ nghĩa mà không cần đoán theo kiểu hiển thị của một driver.

### Lab A — RESP2 và Lua kiểu scalar

```bash
redis-cli -2 EVAL "return 5" 0
redis-cli -2 EVAL "return 5.9" 0
redis-cli -2 EVAL "return '5.9'" 0
redis-cli -2 EVAL "return true" 0
redis-cli -2 EVAL "return false" 0
```

| Giá trị Lua | Phản hồi RESP2 mong đợi |
| --- | --- |
| `5` | Integer 5 |
| `5.9` | Integer 5 |
| `'5.9'` | Bulk string "5.9" |
| `true` | Integer 1 |
| `false` | Null |

### Lab B — Chỉ số liên tiếp và key đặt tên

```bash
redis-cli -2 EVAL "return {'a','b',nil,'d'}" 0
redis-cli -2 EVAL "return {name='linh'}" 0
redis-cli -2 EVAL "return {'a','b','c'}" 0
```

**Kỳ vọng:** mảng thứ nhất chỉ chứa a,b; table thứ hai chuyển thành array rỗng; mảng thứ ba chứa a,b,c.

### Lab C — Null đi vào Lua

```bash
redis-cli -2 EVAL "local v=redis.call('GET',KEYS[1]); return type(v)" 1 demo:lua:missing:12345
redis-cli -3 EVAL "redis.setresp(3); local v=redis.call('GET',KEYS[1]); return type(v)" 1 demo:lua:missing:12345
```

**Kỳ vọng:** command thứ nhất trả String `"boolean"`, command thứ hai trả String `"nil"`, giả sử key không tồn tại.

### Lab D — RESP3 Boolean, Double và Map

```bash
redis-cli -3 EVAL "return true" 0
redis-cli -3 EVAL "return {double=3.75}" 0
redis-cli -3 EVAL "return {map={id='order-1001',status='READY'}}" 0
```

**Kỳ vọng:** lần lượt typed Boolean, typed Double, typed Map. Nếu đổi sang `redis-cli -2`, kiểu Map/Double/Boolean phải được Redis chuyển thành kiểu RESP2 tương thích.

### Lab E — RESP3 nội bộ cho HGETALL

```bash
redis-cli HSET demo:lua:profile username linh level 7

redis-cli -2 EVAL "local r=redis.call('HGETALL',KEYS[1]); return #r" 1 demo:lua:profile

redis-cli -3 EVAL "redis.setresp(3); local r=redis.call('HGETALL',KEYS[1]); return r.map.username" 1 demo:lua:profile
```

**Kỳ vọng:** lệnh đầu trả integer 4 (2 cặp field/value), lệnh sau trả bulk string `"linh"`. Với `redis.setresp(3)`, code Lua dùng `r.map.username`, không dùng `r.username`.

### Lab F — Status và error

```bash
redis-cli -2 EVAL "return {ok='READY'}" 0
redis-cli -2 EVAL "return {err='INVALID_INPUT'}" 0
```

Lệnh thứ nhất phát status reply; lệnh thứ hai phát error reply, không phải một JSON object. Trong Java, không parse lỗi như kết quả thành công.

## 18. Câu hỏi vận dụng có đáp án

**Câu 1.** Trong RESP2 mặc định, `redis.call('GET', keyMissing)` trả Lua `nil` hay `false`?

**Đáp án:** `false`. Null bulk/array RESP2 được chuyển thành Lua Boolean false. Sau `redis.setresp(3)`, RESP3 null được chuyển thành Lua nil.

**Câu 2.** `if redis.call('EXISTS', KEYS[1]) then` có đúng không?

**Đáp án:** Không. `EXISTS` trả số 0 hoặc 1 và **0 là truthy** trong Lua. Dùng `== 1`.

**Câu 3.** Vì sao `return 3.14` ở client RESP2 cho integer 3?

**Đáp án:** Redis chuyển Lua number thông thường thành integer reply, loại bỏ phần thập phân. Trả String `'3.14'` hoặc RESP3 typed Double `{double=3.14}` khi contract yêu cầu.

**Câu 4.** `return {a=1,b=2}` có tự tạo Map ở RESP2 không?

**Đáp án:** Không. Lua table chỉ có string-key không tự thành Map; dạng RESP2 thường là array rỗng. Dùng JSON string hoặc wrapper RESP3 `{map={...}}`.

**Câu 5.** Vì sao `return {'a',nil,'c'}` không trả đủ ba phần tử?

**Đáp án:** `nil` làm sequence có lỗ; Redis dừng chuyển array tại nil đầu tiên. Dùng placeholder không phải nil hoặc một schema khác.

**Câu 6.** Khi dùng `redis.setresp(3)`, `HGETALL` trở thành kiểu gì trong Lua?

**Đáp án:** Table wrapper `{map={field=value,...}}`. Muốn lấy field username, dùng `reply.map.username`.

**Câu 7.** Client vẫn dùng RESP2 nhưng script đã gọi `redis.setresp(3)`. Client có tự nhận Map thật không?

**Đáp án:** Không. `redis.setresp(3)` điều khiển **lệnh Redis trả gì vào Lua**, còn RESP2/RESP3 của client quyết định **script trả gì ra ngoài**. Map cần được chuyển thành representation RESP2 phù hợp.

**Câu 8.** `redis.call('SET',key,value)` bên trong Lua trả String `'OK'` không?

**Đáp án:** Không ở mapping RESP2 mặc định; status reply trở thành table với field `ok`, ví dụ `{ok='OK'}`.

**Câu 9.** `redis.pcall` gặp `WRONGTYPE` có tự rollback `INCR` đã thực hiện trước đó không?

**Đáp án:** Không. `pcall` giúp xử lý error reply trong Lua; Redis không tự rollback lệnh ghi đã chạy trước lỗi runtime.

**Câu 10.** Một Lua script trả `cjson.encode({count=2})`, Java nhận Map hay String?

**Đáp án:** String chứa JSON text. Java phải parse JSON nếu cần object; không mặc định đó là RESP3 Map.

**Câu 11.** Tại sao trong Redis Cluster không nên tạo tên key từ `ARGV` rồi thao tác tùy ý?

**Đáp án:** Key được script sử dụng phải được khai báo đúng để Redis định tuyến/kiểm tra slot; với nhiều key, cần thỏa ràng buộc cùng hash slot. `ARGV` dùng cho argument không phải key.

**Câu 12.** Một script trả 100.000 member, có nên bọc chúng trong `cjson.encode` để “nhẹ hơn” không?

**Đáp án:** Không thể kết luận nhẹ hơn. JSON string thêm công việc serialize/parse và vẫn truyền một payload lớn. Cần giới hạn kết quả hoặc chọn cấu trúc/lệnh đúng nhu cầu.

## 19. Checklist và ghi nhớ

Trước khi dùng Lua/EVAL/FCALL trong ứng dụng Java:

1. **Caller RESP2 hay RESP3?** Xác định bằng client config hoặc CLI `-2`/`-3` khi kiểm thử.
2. **Script có gọi `redis.setresp(3)` không?** Điều đó thay đổi kiểu dữ liệu Lua nhận từ `redis.call`.
3. **Null được hiểu thế nào?** RESP2 null → false; RESP3 null → nil.
4. **Dùng kiểu số đúng chưa?** Lua number thường thành integer; float cần String hoặc RESP3 Double wrapper.
5. **Array có nil-hole không?** Nếu có, có thể bị cắt khi mã hóa RESP array.
6. **Table có key đặt tên có schema rõ không?** Dùng array theo vị trí, JSON text hoặc RESP3 Map wrapper.
7. **Status/error có được xử lý riêng?** `{ok=...}`/`{err=...}` không phải object thường.
8. **Kiểm tra 0/1 theo Lua truthiness chưa?** `0` không phải false.
9. **Java decoder khớp kiểu reply chưa?** `ScriptOutputType`/codec/RESP version cần hợp đồng và test.
10. **Function và EVAL có cùng contract không?** Cả hai dùng quy tắc Lua/RESP, nhưng client version có thể khác.
11. **Retry có an toàn không?** Script lỗi runtime không rollback và timeout có thể làm trạng thái thực thi không xác định.
12. **Đã khai báo KEYS đúng chưa?** Cần tuân thủ quy tắc Redis Cluster.
13. **Reply có giới hạn kích thước không?** Tránh tạo table/JSON khổng lồ, đo p95/p99 và memory.
14. **Có test các tình huống khó?** Missing key, false/nil, 0/1, float, map/set, error, Unicode và mixed arrays.

### Tóm tắt cuối bài

- **RESP2 mặc định khi Redis command trả vào Lua**: integer → number; string → string; array → table; status/error → `{ok}`/`{err}`; null → `false`.
- **Lua return qua RESP2**: number → integer (mất phần lẻ); true → 1; false/nil → null; table sequence → array; table string-key thường không tự được serialize.
- **RESP3 bổ sung** Boolean, Double, Map, Set, Null, Big Number và các kiểu khác. Redis Lua API dùng những wrapper đặc biệt như `{map=...}`, `{set=...}`, `{double=...}`.
- **`redis.setresp(3)` đổi chiều Redis command → Lua; protocol của client đổi chiều Lua → caller**.
- **`redis.pcall` giúp xử lý lỗi có chủ đích**, không đảm bảo rollback.
- **Lettuce/Jedis cần decoder phù hợp**, kiểm thử chính thức với RESP2/RESP3 và version Redis thực tế.

Hiểu rõ hai chiều chuyển đổi giúp xây dựng Lua script và Redis Functions có kết quả dễ dự đoán, hạn chế lỗi ép kiểu trong Java, giữ nguyên ý nghĩa null/boolean/number và bảo đảm contract hoạt động ổn định khi nâng cấp Redis hoặc client.

### Tài liệu tham khảo chính thức

- [Redis Lua API: Data type conversion](https://redis.io/docs/latest/develop/programmability/lua-api/)
- [Redis Serialization Protocol specification](https://redis.io/docs/latest/develop/reference/protocol-spec/)
- [Redis Functions overview](https://redis.io/docs/latest/develop/programmability/functions-intro/)

