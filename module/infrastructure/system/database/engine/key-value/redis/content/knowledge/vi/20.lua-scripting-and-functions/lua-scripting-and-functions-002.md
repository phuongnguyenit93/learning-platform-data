# EVAL, EVALSHA và bộ nhớ đệm script trong Redis

Redis thực thi từng lệnh như `GET`, `SET`, `INCR` hoặc `SADD` một cách nguyên tử ở phạm vi lệnh, nhưng nghiệp vụ thường gồm **đọc điều kiện rồi cập nhật nhiều giá trị**. Nếu Java gửi `GET`, tự kiểm tra kết quả và sau đó gọi `SET` hay `INCR`, hai request đồng thời có thể nhìn thấy cùng trạng thái cũ và ghi đè lẫn nhau. Lua scripting cung cấp một cách thực hiện nhiều bước **trên Redis server trong một lần gọi**, không để lệnh từ client khác xen vào giữa.

Ba khái niệm trọng tâm của bài là:

- **`EVAL`:** gửi **nguyên nội dung Lua script** cho Redis và thực thi ngay.
- **`EVALSHA`:** gửi **SHA1 của script** đã có trong bộ nhớ đệm ở Redis, tránh gửi lại toàn bộ mã Lua.
- **Script cache:** vùng nhớ Redis dùng để nhận diện và giữ các script đã nạp; cache **có thể mất hoặc thay đổi**, vì vậy ứng dụng phải xử lý `NOSCRIPT`.

Bài nằm trong chương **Lua và Functions** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung liên hệ với counter, Hash/Set, TTL, giao dịch, Redis Cluster, Java client, persistence/replication và chẩn đoán hiệu năng. Sau bài, bạn cần biết viết một script đơn giản, truyền key và tham số đúng, sử dụng `SCRIPT LOAD`/`EVALSHA`, hiểu ý nghĩa của cache và thiết kế fallback/retry an toàn.

## 1. Vì sao dùng Lua khi Redis đã có MULTI/EXEC?

Giả sử hệ thống giữ số chỗ còn lại của khóa học ở key `edu:course:42:seats`. Nghiệp vụ là **chỉ giảm số chỗ khi giá trị vẫn lớn hơn 0**:

```text
Client A                         Redis                         Client B
   |-- GET seats --------------->|<---------------- GET seats --|
   |<--------- 1 ---------------|---------------- 1 --------->|
   |-- DECR seats -------------->|<---------------- DECR seats -|
   |<--------- 0 ---------------|--------------- -1 --------->|
```

Đây là minh họa race condition của chuỗi lệnh **không được bảo vệ**: cả hai client đọc thấy 1, rồi cùng giảm, dẫn đến âm. `MULTI/EXEC` cho phép xếp nhiều lệnh chạy liên tiếp nhưng **không tự cho Java lấy kết quả `GET` rồi rẽ nhánh trong lúc các lệnh đang queue**. `WATCH` có thể giải quyết bằng optimistic locking và retry; Lua script là lựa chọn khác khi logic ngắn gọn, thao tác trên các key hợp lệ và cần ra quyết định ngay trong Redis.

Ví dụ Lua:

```lua
local remaining = tonumber(redis.call('GET', KEYS[1]) or '0')
if remaining <= 0 then
    return 0
end
return redis.call('DECR', KEYS[1])
```

Redis thực thi đoạn mã như **một script**, không xen `DECR` của client khác vào giữa bước đọc–kiểm tra–ghi. Tuy nhiên, mã trên chỉ là ý tưởng: nếu key chứa chuỗi không phải số, `tonumber` trả nil và phép so sánh sẽ lỗi. Phần sau sẽ bổ sung kiểm tra đầu vào và kiểu dữ liệu.

| Cơ chế | Điểm mạnh | Giới hạn cần nhớ |
| --- | --- | --- |
| Lệnh Redis riêng lẻ | Đơn giản, thường tối ưu khi đã có lệnh đúng nhu cầu | Không bảo vệ nhiều bước đọc–sửa–ghi ở client |
| `MULTI/EXEC` | Chạy các lệnh queue theo thứ tự, không bị xen giữa | Không tự rollback lỗi runtime; không rẽ nhánh theo kết quả queue |
| `WATCH` + `MULTI/EXEC` | Kiểm tra thay đổi trước commit, retry khi xung đột | Thêm round trip và logic retry; contention có thể cao |
| **Lua `EVAL`/`EVALSHA`** | Đọc, kiểm tra, ghi trong một lần xử lý server-side | Phải quản lý mã, cache, thời gian chạy, lỗi, slot Cluster |
| Redis Functions `FCALL` | Logic server-side được quản lý như thư viện function | Vòng đời/triển khai khác script cache; không phải thay thế tức thời mọi script |

Chọn Lua khi logic cần nhiều bước nhưng vẫn **ngắn, có độ trễ dự đoán được, dữ liệu và key phù hợp**. Không đưa truy vấn mạng ngoài Redis, xử lý file hoặc công việc CPU nặng vào Lua chỉ để giảm số lượt gọi Java.

## 2. Cú pháp EVAL, EVALSHA và thứ tự tham số

Hai lệnh có cú pháp:

```text
EVAL    script numkeys [key ...] [arg ...]
EVALSHA sha1   numkeys [key ...] [arg ...]
```

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `script` | Nội dung mã Lua gửi tới server | `"return 1 + 2"` |
| `sha1` | Chuỗi SHA1 định danh nội dung script đã cache | Giá trị Redis trả từ `SCRIPT LOAD` |
| `numkeys` | Số đối số tiếp theo được đưa vào `KEYS` | `1`, `2` hoặc `0` |
| `key` | Key Redis script cần truy cập, truyền riêng biệt | `lab:lua:counter` |
| `arg` | Tham số nghiệp vụ, **không phải Redis key** | `5`, `active` |

Ví dụ chỉ trả một số, không truy cập key:

```redis
EVAL "return 1 + 2" 0
```

Redis trả số nguyên **3**. Số `0` cho biết không có key, chứ không phải chỉ định database hay TTL.

Ví dụ nhận một key và hai tham số:

```redis
EVAL "return {KEYS[1],ARGV[1],ARGV[2]}" 1 lab:lua:counter 5 source-a
```

Kết quả có ba phần tử tương ứng:

```text
KEYS[1] = "lab:lua:counter"
ARGV[1] = "5"
ARGV[2] = "source-a"
```

Redis Lua dùng **chỉ số mảng bắt đầu từ 1**. `ARGV[1]` là **chuỗi** `"5"`, không phải số 5 cho tới khi Lua gọi `tonumber(ARGV[1])`. Đây là lỗi phổ biến khi dùng phép tính số học hoặc so sánh.

### Vì sao phải phân biệt KEYS và ARGV?

Các key mà script truy cập cần được **khai báo như key arguments** và sử dụng qua `KEYS`. Redis Cluster, công cụ kiểm tra key và cơ chế routing dựa vào danh sách này. Không truyền một tên Redis key tùy ý trong `ARGV` rồi gọi `redis.call('GET', ARGV[1])`; server/client có thể không định tuyến hoặc kiểm tra slot chính xác, và script trở nên khó vận hành.

```text
EVAL <Lua> 2 edu:v1:{course42}:seats edu:v1:{course42}:members student:7
             └──────── KEYS[1] ─────┘ └────── KEYS[2] ──────┘ └─ ARGV[1] ┘
```

Ký hiệu `<Lua>` trong dòng minh họa là placeholder, không phải lệnh có thể chạy nguyên xi. Với Redis Cluster, hai key ví dụ có cùng hash tag `{course42}` nên rơi vào cùng slot.

## 3. redis.call, redis.pcall và kiểu phản hồi

Trong Lua Redis, dùng các hàm để gọi lệnh Redis:

```lua
local value = redis.call('GET', KEYS[1])
local count = redis.call('INCR', KEYS[2])
return {value, count}
```

- **`redis.call`:** khi lệnh Redis trả lỗi, Lua phát sinh lỗi và script dừng ở vị trí đó.
- **`redis.pcall`:** nhận lỗi dưới dạng một giá trị có thể kiểm tra, cho phép script quyết định xử lý tiếp.
- **`return`:** trả dữ liệu cho client, với quy tắc chuyển đổi giữa Lua và RESP của Redis.

Ví dụ kiểm tra lỗi mà không làm script crash:

```lua
local result = redis.pcall('INCR', KEYS[1])
if type(result) == 'table' and result.err then
    return redis.error_reply('ERR counter must be an integer')
end
return result
```

Nếu `KEYS[1]` đang chứa `abc`, `INCR` không thể chuyển nội dung thành số nguyên; `redis.pcall` giúp phát hiện. **`pcall` không làm Redis rollback các lệnh ghi trước đó**; nó chỉ thay đổi cách Lua tiếp nhận lỗi.

### Kiểu nil khi GET key vắng mặt

Với các phản hồi dạng bulk null trong Lua Redis, `redis.call('GET', key)` thường chuyển thành **`false`**, không phải chuỗi rỗng. Ví dụ:

```lua
local raw = redis.call('GET', KEYS[1])
if not raw then
    return 0
end
return tonumber(raw) or redis.error_reply('ERR invalid integer')
```

Kiểu kết quả và cơ chế chuyển đổi có chi tiết khác nhau giữa RESP2/RESP3 và kiểu dữ liệu; khi đưa sang Java, cần kiểm thử `nil`, số nguyên, String, mảng và error reply. Không mặc định Lua `nil`, Lua `false` và chuỗi `"false"` đều chuyển thành cùng một kiểu Java.

## 4. EVAL: gửi nội dung mã và chạy ngay

`EVAL` là điểm bắt đầu đơn giản nhất để thực hành, vì không cần biết SHA1 trước:

```redis
DEL lab:lua:counter
EVAL "return redis.call('INCR', KEYS[1])" 1 lab:lua:counter
EVAL "return redis.call('INCR', KEYS[1])" 1 lab:lua:counter
GET lab:lua:counter
```

Hai lần `EVAL` lần lượt trả **1** và **2**, còn `GET` trả chuỗi `"2"`. Script thực sự gọi `INCR` **trên server**; Java không cần tự gửi từng bước đọc và ghi.

Một script có thể nhận tham số gia tăng:

```redis
EVAL "return redis.call('INCRBY', KEYS[1], tonumber(ARGV[1]))" 1 lab:lua:counter 5
GET lab:lua:counter
```

Trong dữ liệu tiếp nối trên, `INCRBY` trả **7**, còn `GET` trả `"7"`. Đây là ví dụ khi `ARGV[1]` cần được chuyển số. Code production phải xác thực input và xử lý số vượt giới hạn; việc `tonumber` trả nil khi input không hợp lệ có thể khiến lỗi xuất hiện trong lúc thực thi.

### EVAL có tự cache script không?

Redis nhận diện script bằng **SHA1 của chính nội dung mã**. Trong các phiên bản Redis thích hợp, script đã được `EVAL` chạy có thể được lưu trong script cache để gọi lại qua `EVALSHA` mà không phải truyền mã lần nữa. Nhưng không nên xem cache là bộ nhớ bền vững: Redis 7.4 trở lên còn có cơ chế **loại bớt script nạp tự động bằng EVAL/EVAL_RO** theo chiến lược LRU khi số script tăng.

**Không tạo một mã Lua mới cho mỗi request** bằng cách nhúng ID học viên, số tiền hoặc timestamp trực tiếp vào source:

```text
Không nên:
EVAL "return redis.call('INCRBY','course:42:views',1)" 0
EVAL "return redis.call('INCRBY','course:43:views',1)" 0

Nên:
EVAL "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))" 1 course:42:views 1
EVAL "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))" 1 course:43:views 1
```

Hai ví dụ ở phần “Không nên” là lời gọi minh họa cách **source thay đổi theo key**; chúng không phải quy ước hợp lệ để đưa mọi Redis key vào mã. Cách “Nên” chỉ có **một mã Lua bất biến**, còn key và giá trị được truyền qua `KEYS`/`ARGV`. Điều đó làm SHA ổn định, cache dễ quản lý và Redis Cluster có cơ hội định tuyến đúng.

## 5. SCRIPT LOAD: nạp trước và lấy SHA1

`SCRIPT LOAD` đăng ký một script vào bộ nhớ đệm của Redis **mà không thực thi nó**, sau đó trả về SHA1:

```redis
SCRIPT LOAD "return redis.call('INCR', KEYS[1])"
```

Redis trả một chuỗi SHA1 dài **40 ký tự hexadecimal**, được tính từ **đúng các byte mã Lua**. SHA1 không chứa thông tin của `KEYS`/`ARGV`; các tham số được truyền ở lần gọi thực thi.

Sau `SCRIPT LOAD`, gọi:

```text
EVALSHA <sha1-thực-tế> 1 lab:lua:counter
```

Đây là **mẫu lệnh có placeholder**: thay `<sha1-thực-tế>` bằng chuỗi SHA1 Redis vừa trả; không đưa dấu `<`/`>` vào lệnh thật. Ví dụ nếu server trả `aaaaaaaa...`, phải copy **đúng 40 ký tự**, không tự rút gọn.

### SCRIPT EXISTS kiểm tra cache

```text
SCRIPT EXISTS <sha1-thực-tế>
```

Lệnh trả một số nguyên **1** nếu SHA hiện có trong cache trên Redis server được hỏi, **0** nếu không. `SCRIPT EXISTS` hỗ trợ kiểm tra nhiều SHA một lần; kết quả trả về theo đúng thứ tự danh sách SHA.

**Một điểm quan trọng:** `SCRIPT LOAD` chỉ chứng minh Redis đã lưu/biên dịch mã Lua; nó không chứng minh script chạy thành công trên mọi dữ liệu. Chẳng hạn `SCRIPT LOAD "return redis.call('INCR', KEYS[1])"` có thể thành công, nhưng `EVALSHA` vẫn lỗi nếu key chứa giá trị không phải số nguyên.

## 6. EVALSHA: gọi script bằng SHA1

Lệnh:

```text
EVALSHA sha1 numkeys [key ...] [arg ...]
```

Khi Redis đã có script tương ứng trong cache, `EVALSHA` thực hiện **chính mã Lua đó** như `EVAL`, nhưng request không phải gửi lại source Lua. Đó là lợi ích chính: giảm bytes truyền trên mạng và tránh parse/compile lại source trong những trường hợp cache hit.

Một quy trình ứng dụng:

```mermaid
flowchart TD
    A["Java giữ source Lua + SHA1"] --> B["EVALSHA sha keys args"]
    B --> C{"Redis có script trong cache?"}
    C -->|"Có"| D["Thực thi script"]
    C -->|"Không: NOSCRIPT"| E["SCRIPT LOAD source"]
    E --> F["Lấy lại SHA1 / kiểm tra"]
    F --> G["EVALSHA sha keys args lần nữa"]
    G --> D
    D --> H["Kiểm tra result và side effects"]
```

Có thể tải trước lúc khởi động ứng dụng hoặc thực hiện **lazy loading khi nhận `NOSCRIPT`**. Cần lưu ý một số yếu tố:

1. **SHA1 xác định bằng source byte-for-byte.** Thêm dấu cách, newline, đổi dấu quote hoặc chỉnh sửa comment có thể sinh SHA khác dù mục đích nghiệp vụ giống nhau.
2. **SHA1 không đồng nghĩa script được bảo đảm hiện diện trên mọi node Redis.**
3. **SCRIPT LOAD không có side effect nghiệp vụ** của chính nội dung script; nó chỉ nạp mã, nên thường phù hợp để retry khi `NOSCRIPT`.
4. **EVALSHA không thay đổi logic xử lý lỗi**: lỗi runtime của Lua vẫn có thể xảy ra; việc giảm payload không biến script thành rollback transaction.
5. **EVALSHA không thể được dùng với SHA bịa hoặc nội dung chưa từng có trên server**; khi thiếu, Redis trả lỗi `NOSCRIPT`.

### Vì sao không cần SCRIPT EXISTS trước mọi EVALSHA?

Lối viết:

```text
SCRIPT EXISTS sha
Nếu có thì EVALSHA sha ...
```

tạo thêm một round trip và vẫn có **race condition về vòng đời cache**: sau khi kiểm tra, script có thể bị xóa do `SCRIPT FLUSH`, failover hoặc thay đổi node. Vì thế trong đa số trường hợp, **gọi `EVALSHA` trước, bắt `NOSCRIPT` rồi nạp lại** đơn giản và hiệu quả hơn kiểm tra cache ở mọi request.

## 7. NOSCRIPT: mất cache và cách phục hồi an toàn

`NOSCRIPT No matching script. Please use EVAL.` báo rằng **script SHA đó chưa có trong cache của server đang phục vụ**. Nó không tự chứng minh source Lua sai; chỉ là **cache miss**.

Các nguyên nhân thực tế:

- Ứng dụng vừa deploy source Lua mới, Redis chưa được nạp SHA mới.
- Redis restart hoặc chuyển sang node khác sau failover.
- Có quản trị viên chạy `SCRIPT FLUSH`.
- Trong Cluster, request tới một node chưa từng nạp script đó.
- Redis có cơ chế eviction script được nạp qua `EVAL` ở các phiên bản mới.
- Java client đang dùng SHA của source khác phiên bản với mã đã được nạp.

### Quy trình fallback được đề xuất

```text
1. Java gửi EVALSHA của một script đã được đăng ký trong source control.
2. Nếu thành công -> dùng kết quả.
3. Nếu lỗi thật sự là NOSCRIPT:
     a. SCRIPT LOAD chính script source tương ứng với SHA đó.
     b. Nhận SHA1 từ Redis.
     c. Gửi lại EVALSHA với KEYS/ARGV ban đầu.
4. Nếu script trả lỗi khác NOSCRIPT:
     không mặc định load/retry, mà phân loại lỗi runtime/ACL/cluster.
```

**Không làm fallback `EVALSHA` → `EVAL` bừa bãi khi gặp mọi exception.** Nếu Redis đã nhận và chạy script rồi mạng mới mất phản hồi, client có thể không biết side effect đã xảy ra. Retry bằng `EVAL` có thể **tăng counter lần nữa** hoặc thực hiện công việc hai lần.

`NOSCRIPT` từ server cho biết lần gọi `EVALSHA` bị từ chối vì cache không có script, nên **nội dung script đó chưa chạy trong lần gọi này**. Đây là trường hợp riêng cho phép nạp lại rồi thử thực thi; không áp dụng cùng logic cho timeout.

### Preload hay lazy load?

| Chiến lược | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Preload bằng `SCRIPT LOAD` lúc deployment | Giảm cache miss ở request đầu tiên; biết SHA trước | Cần nạp đúng node/instance; sau failover vẫn có thể thiếu |
| Lazy load khi `NOSCRIPT` | Không cần quản lý nạp thủ công trên mọi node từ đầu | Request đầu sau cache miss thêm round trip; cần xử lý concurrent reload |
| Kết hợp preload và NOSCRIPT fallback | Khởi động nhanh cho hot path, vẫn chịu được đổi node/cache | Phức tạp code/observability hơn một chút |

Trong ứng dụng có nhiều instance Java, nhiều request cùng gặp cache miss có thể **cùng `SCRIPT LOAD`** một source. Vì load cùng source mang tính lặp được, thường không gây side effect nghiệp vụ; tuy vậy có thể giảm request thừa bằng cơ chế single-flight nội bộ theo node/script khi cần.

## 8. Bộ nhớ đệm script tồn tại bao lâu?

**Script cache không phải kho lưu trữ dữ liệu bền vững** và không có SLA rằng SHA sẽ luôn khả dụng. Vòng đời phải được hiểu theo **server** và **kiểu nạp**:

| Sự kiện | Tác động cần chuẩn bị |
| --- | --- |
| `EVAL` chạy source chưa có cache | Redis có thể đưa source vào cache để `EVALSHA` dùng lại |
| `SCRIPT LOAD` cùng source | Đưa source vào cache và trả SHA tương ứng |
| `SCRIPT EXISTS sha` | Cho biết **trạng thái hiện tại**, không phải cam kết về tương lai |
| `SCRIPT FLUSH` | Xóa script cache của server; `EVALSHA` có thể bắt đầu trả `NOSCRIPT` |
| Restart/replacement/failover | Ứng dụng phải chịu được việc node mới không có mã đã nạp |
| Redis 7.4+ eviction của mã được nạp tự động bằng `EVAL`/`EVAL_RO` | Có thể loại script không còn được dùng thường xuyên; xem chỉ số `evicted_scripts` khi phiên bản hỗ trợ |

Trong các phiên bản cũ hơn, các script nạp bằng `EVAL` có thể tích tụ nếu ứng dụng sinh source động cho từng request. Từ Redis 7.4, một số script loại này có thể được Redis eviction theo LRU khi số lượng tăng, nhưng **đó không phải lý do để tạo vô hạn script khác nhau**: mỗi source biến đổi vẫn gây parse, memory, chi phí cache churn và khó chẩn đoán.

**Đừng hiểu sai một điều quan trọng:** Redis có thể ghi lại **tác động ghi dữ liệu** của script qua cơ chế persistence/replication, nhưng **không vì thế mà nguồn Lua trong script cache trở thành một artifact triển khai bền vững**. Ứng dụng cần giữ script trong source control, package hoặc cơ chế deployment riêng.

Khi Redis có nhiều node, script cache là trạng thái gắn với nơi đã nạp. Trong Redis Cluster, kiểm thử `SCRIPT EXISTS` hoặc `SCRIPT LOAD` ở một node **không chứng minh** mọi node khác đã có SHA đó. Thiết kế Java client nên xử lý cache miss ở đúng đích được định tuyến.

## 9. Dùng script để kiểm tra và thay đổi trong một lần gọi

Ví dụ bài toán “tăng counter khi chưa vượt một giới hạn”. Để tránh sai kiểu và lỗi runtime sau side effect, ta **kiểm tra trước khi ghi**:

```lua
-- KEYS[1]: counter String, có thể chưa tồn tại.
-- ARGV[1]: step nguyên dương.
-- ARGV[2]: limit nguyên không âm.

local step = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
if not step or not limit
   or step <= 0 or limit < 0
   or step ~= math.floor(step) or limit ~= math.floor(limit)
   or step > 1000000 or limit > 1000000000 then
    return redis.error_reply('ERR invalid step or limit')
end

local key_type = redis.call('TYPE', KEYS[1]).ok
if key_type ~= 'none' and key_type ~= 'string' then
    return redis.error_reply('ERR expected String counter')
end

local raw = redis.call('GET', KEYS[1])
local current = 0
if raw then
    current = tonumber(raw)
end
if not current or current < 0 or current ~= math.floor(current)
   or current > 1000000000 then
    return redis.error_reply('ERR invalid counter')
end

if current + step > limit then
    return 0 -- không tăng vì vượt giới hạn
end

return redis.call('INCRBY', KEYS[1], step)
```

Những giới hạn mẫu (1.000.000 cho step, 1.000.000.000 cho counter/limit) cố ý nằm trong miền dễ tính toán để minh họa. Với hệ thống thực, phải chọn miền số phù hợp với lệnh `INCRBY` (số nguyên 64 bit), độ chính xác số của Lua và yêu cầu nghiệp vụ; không lấy con số ví dụ làm cấu hình mặc định.

### Thực hành bằng EVAL một dòng

Với `redis-cli`, script ngắn có thể viết ngay trên một dòng:

```redis
DEL lab:lua:bounded
EVAL "local x=tonumber(redis.call('GET',KEYS[1]) or '0'); local delta=tonumber(ARGV[1]); local max=tonumber(ARGV[2]); if not x or not delta or not max or delta<1 or x<0 or max<0 then return redis.error_reply('ERR invalid input') end; if x+delta>max then return 0 end; return redis.call('INCRBY',KEYS[1],delta)" 1 lab:lua:bounded 2 5
EVAL "local x=tonumber(redis.call('GET',KEYS[1]) or '0'); local delta=tonumber(ARGV[1]); local max=tonumber(ARGV[2]); if not x or not delta or not max or delta<1 or x<0 or max<0 then return redis.error_reply('ERR invalid input') end; if x+delta>max then return 0 end; return redis.call('INCRBY',KEYS[1],delta)" 1 lab:lua:bounded 2 5
EVAL "local x=tonumber(redis.call('GET',KEYS[1]) or '0'); local delta=tonumber(ARGV[1]); local max=tonumber(ARGV[2]); if not x or not delta or not max or delta<1 or x<0 or max<0 then return redis.error_reply('ERR invalid input') end; if x+delta>max then return 0 end; return redis.call('INCRBY',KEYS[1],delta)" 1 lab:lua:bounded 2 5
GET lab:lua:bounded
```

Kết quả lần lượt: **2**, **4**, **0**; `GET` trả **"4"**. Giá trị `0` ở đây được script sử dụng làm trạng thái **không cập nhật vì vượt giới hạn**, không phải lỗi Redis.

Khối lệnh một dòng chỉ nhằm thực hành nhanh; chưa xử lý đầy đủ số thập phân, sai kiểu Redis, overflow hay kiểm tra trước mọi lỗi có thể xảy ra. Khi dùng thực, đóng gói **một source ổn định** (ví dụ phiên bản Lua dài phía trên), tự kiểm thử và dùng `EVALSHA` để không lặp source trong request.

### Cần phân biệt kết quả lệnh với trạng thái nghiệp vụ

- Redis error reply: lỗi thực thi/cấu hình, không được tự coi là “hết hạn mức”.
- Script trả `0`: giá trị nghiệp vụ “không thay đổi” theo contract đã viết.
- Script trả số dương: giá trị counter mới.
- Timeout: **không biết chắc** Redis đã chạy script hay chưa; cần idempotency nếu muốn retry.

## 10. Script chạy nguyên tử nhưng KHÔNG tự rollback khi lỗi

Redis xử lý một Lua script như một đơn vị **không bị các lệnh client khác xen vào giữa** khi đang thực thi. Tuy nhiên, nếu script đã ghi một key rồi gặp lỗi ở lệnh sau, Redis **không tự đảo ngược các thay đổi đã ghi**.

Thí nghiệm trên Redis lab:

```redis
DEL lab:lua:partial:a lab:lua:partial:b
SET lab:lua:partial:b "hello"
EVAL "redis.call('SET',KEYS[1],'written'); redis.call('LPUSH',KEYS[2],'x'); return 1" 2 lab:lua:partial:a lab:lua:partial:b
GET lab:lua:partial:a
GET lab:lua:partial:b
```

`LPUSH` vào String `"hello"` báo lỗi `WRONGTYPE`. Nhưng `SET` phía trước đã chạy, vì vậy `GET lab:lua:partial:a` trả **"written"** và `GET lab:lua:partial:b` vẫn là **"hello"**.

| Thuộc tính | Lua script Redis |
| --- | --- |
| Không bị client khác xen vào giữa | **Có**, khi Redis thực thi script |
| Đọc–kiểm tra–ghi cùng một lần thực thi | **Có**, nếu script thiết kế đúng |
| Tự rollback mọi thay đổi khi lỗi runtime | **Không** |
| Giao dịch phân tán với database ngoài Redis | **Không** |
| Thực thi không giới hạn thời gian mà không ảnh hưởng Redis | **Không** |

**Cách xử lý:** kiểm tra dữ liệu đầu vào và kiểu key trước các lệnh ghi; hạn chế thao tác lỗi sau side effect; phân loại script error khác với `NOSCRIPT`; có cơ chế đối soát dữ liệu nếu script thực hiện nhiều tác vụ. Một lời gọi `redis.pcall` có thể bắt lỗi để script trả thông tin rõ hơn, **không tạo rollback**.

Lua/Redis Functions không thay thế việc thiết kế transaction nghiệp vụ khi đồng thời có SQL, Kafka, HTTP callback hoặc thanh toán.

## 11. SCRIPT EXISTS, SCRIPT FLUSH và SCRIPT KILL: thao tác quản trị

Các lệnh quản trị script cache:

| Lệnh | Mục đích | Cảnh báo |
| --- | --- | --- |
| `SCRIPT LOAD source` | Nạp source và lấy SHA1, **không chạy** | Không chứng minh script thành công trên dữ liệu thật |
| `SCRIPT EXISTS sha [sha ...]` | Kiểm tra SHA hiện có ở server đang hỏi | Kết quả có thể thay đổi khi cache bị flush/restart |
| `SCRIPT FLUSH` | Xóa script cache ở server; có thể có tùy chọn `ASYNC`/`SYNC` theo phiên bản | Có thể làm dịch vụ khác gặp `NOSCRIPT` |
| `SCRIPT KILL` | Cố gắng kết thúc script chạy lâu trong những điều kiện được Redis cho phép | Không dùng như cơ chế rollback |
| `INFO stats` | Đọc một số metric server, có thể gồm `evicted_scripts` ở phiên bản hỗ trợ | Không phải nhật ký script lỗi từng request |

`SCRIPT FLUSH` là thao tác **quản trị phạm vi server**, không chỉ xóa script của một client hay key. Không dùng trên production để kiểm thử cache miss. Trong lab container riêng có thể dùng để mô phỏng `NOSCRIPT`:

```redis
SCRIPT FLUSH
```

Sau đó mọi SHA đã nạp trước trên server đó cần được nạp lại nếu gọi `EVALSHA`. Các Redis Functions được quản lý qua `FUNCTION` là cơ chế khác, không nên coi `SCRIPT FLUSH` như lệnh triển khai/xóa Redis Functions.

### Script chạy lâu và SCRIPT KILL

Một script chạy lâu có thể làm Redis xử lý các request khác chậm hoặc bị chặn, vì Redis phải giữ tính nguyên tử. Redis có cơ chế ngưỡng thời gian script và các lệnh quản trị để điều tra. `SCRIPT KILL` chỉ có thể kết thúc script trong những trường hợp an toàn theo quy tắc Redis, thường là khi script **chưa thực hiện thao tác ghi**; nếu đã ghi, việc dừng tùy tiện có thể phá vỡ trạng thái. Không sử dụng `SHUTDOWN NOSAVE` hay biện pháp phá hủy dữ liệu như “cách sửa” cho bài lab bình thường.

Viết script **ngắn, có giới hạn dữ liệu, không quét hàng triệu key/member trong vòng lặp**. Script chạy nguyên tử nhưng **không phải được phép chiếm Redis CPU vô hạn**.

## 12. Redis Cluster: key declaration và cache theo node

Redis Cluster gán mỗi key vào một **hash slot**. Một script thao tác nhiều key cần tuân thủ ràng buộc định tuyến của Cluster; với những key khác slot, Redis có thể báo `CROSSSLOT` hoặc lỗi liên quan. Vì vậy:

1. Truyền tên key thông qua **`KEYS`**, đặt `numkeys` chính xác.
2. Trong một script đa key, nhóm những key cần thao tác cùng nhau vào **cùng hash slot**.
3. Không xây key tùy ý từ chuỗi `ARGV`/tên field rồi truy cập key không khai báo.
4. Chỉ gửi các tham số nghiệp vụ như số lượng hoặc ID cần ghi **làm `ARGV`**.
5. Có phương án handle `NOSCRIPT` trên **node được Redis Cluster client định tuyến đến**, không chỉ trên node mà ứng dụng preload lúc startup.

Ví dụ tên key cùng slot:

```text
edu:v1:tenant:acme:course:{42}:seats
edu:v1:tenant:acme:course:{42}:enrolled
edu:v1:tenant:acme:course:{42}:reservation
```

Hash tag `{42}` làm các key cùng slot. Tuy nhiên, trong hệ thống nhiều tenant, có thể cần tag chứa cả tenant và course, ví dụ `{acme:course42}`, để tránh hai tenant dùng chung một đơn vị phân vùng logic. **Không gom tất cả key của mọi course/tenant vào cùng một tag** chỉ để gọi Lua thuận tiện: một slot nóng có thể trở thành điểm nghẽn.

Cache script **không tự đồng bộ như một khóa dữ liệu người dùng** giữa mọi node; khi reshard/failover, script cần được xử lý lại ở node mới. Client nên xác định tính năng Cluster của phiên bản thư viện đang dùng trước khi chọn chiến lược preload hay lazy fallback.

## 13. Script cache, persistence, replica và failover

Cần phân biệt **mã lệnh** với **tác động của mã lên dữ liệu**:

| Thành phần | Đối tượng | Ý nghĩa với khôi phục |
| --- | --- | --- |
| Lua source trong repo/ứng dụng | Mã có phiên bản | Nơi đáng tin để nạp lại bằng `SCRIPT LOAD` |
| SHA1 ở Java | Định danh mã source | Có thể tính trước nhưng **không bảo đảm server cache hit** |
| Script cache Redis | Mã Lua server đang giữ | Có thể bị flush, eviction, restart, đổi node |
| Kết quả ghi Redis từ script | Dữ liệu Redis thường | Được bảo vệ theo persistence/replication **đã cấu hình** |
| Redis Functions | Thư viện được triển khai qua `FUNCTION LOAD` và gọi `FCALL` | Vòng đời khác script cache; phù hợp khi cần quản lý logic server-side có cấu trúc |

Trên Redis hiện đại, tác động ghi của script được truyền/ghi nhận theo cơ chế phù hợp với replication và persistence thay vì dựa vào giả định mọi replica luôn giữ cùng source trong cache. Vì thế **đừng đánh đồng việc dữ liệu đã được replicate với việc `EVALSHA` sẽ thành công ở mọi node**.

Khi Redis failover, có thể xảy ra hai vấn đề độc lập:

- **Code miss:** server mới thiếu script SHA → `NOSCRIPT` → có thể nạp lại source.
- **Data freshness/durability:** dữ liệu vừa ghi trên primary cũ có thể chưa được replica mới nhận hoặc lưu bền theo cấu hình → yêu cầu chính sách consistency, failover và retry **riêng**.

Việc nạp lại script chỉ giải quyết **code miss**, không tự giải quyết mất dữ liệu, read-after-write hoặc exactly-once trong nghiệp vụ.

## 14. Lua script và Redis Functions khác nhau như thế nào?

Chủ đề trực tiếp của bài là **EVAL/EVALSHA và script cache**. Redis Functions cung cấp cách đóng gói logic server-side thành **thư viện** với vòng đời riêng:

| Tiêu chí | `EVAL` / `EVALSHA` | Redis Functions |
| --- | --- | --- |
| Cách khai báo | Mã Lua dạng String | Function được đăng ký trong library |
| Cách gọi | `EVAL script...` hoặc `EVALSHA sha...` | `FCALL name numkeys ...` |
| Khả năng lưu mã | Script cache, không mặc định bền vững | Functions được quản lý như dữ liệu/logic server-side có thể lưu bền theo tính năng |
| Deploy | App giữ source, preload hoặc `NOSCRIPT` fallback | Triển khai library bằng `FUNCTION LOAD` |
| Sự cố thường gặp | `NOSCRIPT`, lệch SHA, cache miss | Function/library chưa được deploy hoặc thay đổi phiên bản |
| Quy tắc chạy | Nguyên tử nhưng không tự rollback lỗi runtime | Vẫn cần thiết kế side effect, thời gian chạy và key slot |

Functions có từ Redis 7.0 và phù hợp với những ứng dụng muốn quản lý tập hàm server-side với quy trình triển khai rõ ràng. Nhưng không có nghĩa “Functions luôn tốt hơn Lua script” trong mọi tình huống: một ứng dụng đã có script ổn định, nhỏ và fallback tốt có thể tiếp tục dùng `EVALSHA` hợp lý.

**Không gọi `EVALSHA` bằng tên Function**, và cũng không gọi `FCALL` bằng SHA1 script: đây là **hai cơ chế định danh khác nhau**.

## 15. Tích hợp Java: load, evalsha, fallback theo NOSCRIPT

Jedis, Lettuce và Spring Data Redis đều có những API liên quan đến scripting, nhưng **tên hàm, kiểu response, cách quản lý SHA và exception** thay đổi theo phiên bản. Ví dụ dưới đây là **pseudocode** minh họa kiến trúc, không phải mã Java có thể biên dịch nguyên xi.

```java
// Pseudocode: Script source nằm trong resource/version control,
// KHÔNG tạo bằng cách nối input của request vào mã Lua.
String source = scriptRegistry.read("bounded-counter-v1.lua");
String sha = sha1OfExactUtf8Source(source);

String counterKey = "edu:v1:tenant:acme:course:{42}:views";
List<String> keys = List.of(counterKey);
List<String> args = List.of("1", "100");

Object reply;
try {
    reply = redis.evalsha(sha, keys, args);
} catch (NoScriptException missing) {
    String serverSha = redis.scriptLoad(source);
    if (!serverSha.equalsIgnoreCase(sha)) {
        throw new IllegalStateException("script SHA mismatch");
    }
    reply = redis.evalsha(serverSha, keys, args);
}

long valueOrStatus = decodeRedisInteger(reply);
// 0 là trạng thái từ chối cập nhật theo contract script;
// số dương là counter mới.
```

`NoScriptException`, `scriptRegistry`, `decodeRedisInteger` và các hàm tên `evalsha`/`scriptLoad` là **placeholder kiến trúc**. Khi dùng Jedis thật, tùy phiên bản bạn có thể dùng class `JedisPooled` hoặc kết nối Cluster và API script khác; Lettuce/Spring Data Redis có contract của riêng chúng. Không copy pseudocode vào dự án mà bỏ qua dependency và behavior của từng bản SDK.

### Phân loại lỗi theo khả năng retry

| Tình huống | Script đã chạy chưa? | Retry ra sao? |
| --- | --- | --- |
| `NOSCRIPT` được Redis trả trực tiếp | **Chưa chạy nội dung Lua trong lần gọi đó** | Nạp bằng `SCRIPT LOAD`, gọi lại một lần |
| Lỗi parse Lua khi `SCRIPT LOAD` | **Chưa chạy** | Sửa source, không retry cùng mã vô hạn |
| Script báo `ERR invalid input` trước ghi | **Không có ghi nếu script được thiết kế đúng** | Sửa input, không coi là cache miss |
| Script gặp lỗi runtime sau một lệnh ghi | **Có thể đã ghi một phần** | Không retry mù quáng, đối soát/điều tra |
| Timeout/disconnect trong lúc `EVALSHA` | **Không rõ** script đã hoàn tất chưa | Xác minh trạng thái, idempotency trước khi retry |
| `CROSSSLOT`/ACL error | Lỗi routing/quyền | Sửa key slot/cấu hình quyền, không chỉ tải lại script |

Một script viết đúng phải có **contract trả về rõ ràng**, phân biệt trạng thái nghiệp vụ bình thường với lỗi hạ tầng. Trong ứng dụng Java nhiều instance, có thể ghi metric riêng cho `NOSCRIPT`, số lần `SCRIPT LOAD`, lỗi Lua runtime, timeout và latency p95/p99.

## 16. Một script đáng tin cần được kiểm thử ra sao?

Tối thiểu phải kiểm thử:

1. **Key tồn tại/không tồn tại:** xử lý giá trị GET nil/false đúng.
2. **Sai kiểu:** String/List/Hash/Set không bị đọc như kiểu khác khi đã có side effect.
3. **ARGV không hợp lệ:** chuỗi rỗng, số âm, số thập phân, overflow, Unicode và giá trị không tin cậy.
4. **Giới hạn đồng thời:** nhiều client cùng gọi script có bảo đảm điều kiện nghiệp vụ không?
5. **Cache miss:** sau `SCRIPT FLUSH` trong lab, `EVALSHA` nhận `NOSCRIPT` và reload đúng source.
6. **Failover/Cluster:** node khác chưa có SHA, các key trong script có cùng slot?
7. **Lỗi sau side effect:** có thể phát hiện và đối soát không? Không giả định rollback.
8. **Performance:** script chạy trên key rất lớn có gây block server?
9. **TTL:** script có dùng `SET`, `EXPIRE` hoặc lệnh ghi theo đúng chính sách TTL? Ví dụ `SET` có thể làm mất TTL key cũ nếu không dùng các tùy chọn phù hợp.
10. **Idempotency:** retry sau timeout có gây tăng counter/ghi event lặp?

### Không để một script tạo quá nhiều thay đổi chưa kiểm soát

Script có thể lặp `SADD`, `HSET`, `ZADD` hoặc `XADD` trong cùng một lời gọi. Mỗi vòng lặp có thể góp thêm chi phí CPU, memory và số lượng side effect. Đặt giới hạn kích thước đầu vào và số vòng lặp; nếu cần xử lý hàng triệu phần tử, cân nhắc phân batch ở tầng ứng dụng và cơ chế đảm bảo tiến độ.

Nếu cần gọi dịch vụ HTTP, truy cập file, tạo thread hoặc ngủ chờ bên ngoài trong script, **đó không phải workload phù hợp của Lua trong Redis**. Redis script chạy trong môi trường sandbox giới hạn, chủ yếu để thao tác dữ liệu Redis và tính toán ngắn.

## 17. Bài lab Redis CLI: EVAL → LOAD → EVALSHA → NOSCRIPT

Thực hành này **chỉ dành cho Redis riêng**. Có thể dùng container Redis 7.4:

```bash
docker pull redis:7.4
docker run --name redis-lua-cache-lab --rm -d redis:7.4
docker exec redis-lua-cache-lab redis-cli PING
docker exec -it redis-lua-cache-lab redis-cli
```

Không publish cổng Redis ra host; việc dùng image 7.4 giúp quan sát script eviction trên bản có khả năng hỗ trợ. Nếu container cùng tên đã tồn tại, xác minh nó là lab do bạn sở hữu trước khi dừng hoặc thay đổi. Sau dòng `docker exec -it... redis-cli`, các khối `redis` dưới đây chạy trong phiên CLI tương tác.

### Bài A — EVAL trực tiếp

```redis
DEL lab:lua:exercise:counter
EVAL "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))" 1 lab:lua:exercise:counter 3
EVAL "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))" 1 lab:lua:exercise:counter 2
GET lab:lua:exercise:counter
```

Kết quả: lần lượt **3**, **5** và `"5"`. Script text không thay đổi giữa hai lần; chỉ tham số `ARGV[1]` thay đổi.

### Bài B — SCRIPT LOAD và dùng SHA thật

```redis
SCRIPT LOAD "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))"
```

**Copy chính xác** chuỗi SHA1 40 ký tự trong kết quả. Sau đó thay placeholder:

```text
SCRIPT EXISTS <SHA1-vừa-nhận>
EVALSHA <SHA1-vừa-nhận> 1 lab:lua:exercise:counter 4
GET lab:lua:exercise:counter
```

Kỳ vọng `SCRIPT EXISTS` trả **1**, `EVALSHA` trả **9**, `GET` trả `"9"`. Ba dòng trên chứa placeholder, nên cần **thay bằng SHA thật** trước khi chạy.

### Bài C — Mô phỏng cache miss bằng SCRIPT FLUSH (CHỈ LAB)

Trên Redis lab riêng, ghi lại SHA ở bài B rồi chạy:

```redis
SCRIPT FLUSH
```

Sau đó:

```text
SCRIPT EXISTS <SHA1-vừa-nhận>
EVALSHA <SHA1-vừa-nhận> 1 lab:lua:exercise:counter 1
```

Kỳ vọng `SCRIPT EXISTS` trả **0** và `EVALSHA` báo **`NOSCRIPT`**. Vì lần EVALSHA này chưa chạy nội dung Lua, counter vẫn là **9**. Tiếp tục:

```redis
SCRIPT LOAD "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))"
```

Lệnh trả lại **cùng SHA1** do source không đổi. Chạy:

```text
EVALSHA <SHA1-vừa-nhận> 1 lab:lua:exercise:counter 1
GET lab:lua:exercise:counter
```

Kỳ vọng kết quả là **10** và `"10"`. `SCRIPT FLUSH` không xóa giá trị `lab:lua:exercise:counter`; nó chỉ xóa script cache. **Không chạy SCRIPT FLUSH trên Redis production/dùng chung.**

### Bài D — Script có lỗi sau một lần ghi

```redis
DEL lab:lua:exercise:partial-a lab:lua:exercise:partial-b
SET lab:lua:exercise:partial-b string-value
EVAL "redis.call('SET',KEYS[1],'written'); redis.call('LPUSH',KEYS[2],'item'); return 1" 2 lab:lua:exercise:partial-a lab:lua:exercise:partial-b
GET lab:lua:exercise:partial-a
GET lab:lua:exercise:partial-b
```

Kỳ vọng `EVAL` báo lỗi `WRONGTYPE` ở `LPUSH`; `partial-a` vẫn là `"written"` và `partial-b` là `"string-value"`. Bài này cho thấy **script không rollback thay đổi đã ghi**, dù script thực thi nguyên tử theo nghĩa không xen kẽ.

### Bài E — Bộ nhớ đệm và metric

```redis
INFO stats
SCRIPT LOAD "return 123"
SCRIPT LOAD "return 123"
```

Hai lần `SCRIPT LOAD` cùng nội dung trả **cùng SHA1**. `INFO stats` trên các Redis có hỗ trợ có thể cho biết số lượng script bị eviction (như `evicted_scripts`), nhưng chỉ số đó không nhất thiết tăng trong lab nhỏ này; không coi `0` là bằng chứng “cache luôn giữ mã mãi mãi”.

### Dọn key thực hành

```redis
UNLINK lab:lua:counter lab:lua:bounded lab:lua:partial:a lab:lua:partial:b lab:lua:exercise:counter lab:lua:exercise:partial-a lab:lua:exercise:partial-b
```

Chỉ gỡ các key lab được chỉ định. Không dùng `FLUSHALL`/`FLUSHDB`; không dùng lại `SCRIPT FLUSH` trên server khác vì cache có thể được ứng dụng khác chia sẻ. Thoát CLI bằng `exit`, sau đó dừng container lab bạn đã tạo bằng `docker stop redis-lua-cache-lab` từ terminal host.

## 18. Lỗi thường gặp và hướng khắc phục

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `ERR unknown command 'EVAL'` | Redis server/tài khoản không hỗ trợ hoặc không cho phép lệnh | Kiểm tra phiên bản, `COMMAND INFO EVAL` và ACL |
| `NOSCRIPT No matching script` | SHA chưa có ở node hiện tại | Nạp lại source chính xác bằng `SCRIPT LOAD` |
| SHA khác nhau dù logic trông giống nhau | Khác whitespace/newline/comment/encoding của source | So sánh **byte source**, chuẩn hóa resource Lua |
| `EVAL` báo lỗi thiếu key | `numkeys` không khớp danh sách key truyền vào | Kiểm tra vị trí KEYS/ARGV và cú pháp |
| `ARGV[1]` tính toán sai | ARGV là chuỗi, input không convert/validate | `tonumber`, kiểm tra nil, miền giá trị |
| `WRONGTYPE` trong Lua | Key đang chứa kiểu khác | Kiểm tra `TYPE` trước ghi, schema và namespace |
| Có key đã ghi dù script báo lỗi | Script không có rollback runtime | Đối soát, viết lại thứ tự validate trước side effect |
| Script lỗi `CROSSSLOT` | Đọc/ghi nhiều key khác hash slot trong Cluster | Chọn key cùng tag/slot, khai báo KEYS |
| Sau failover liên tục bị NOSCRIPT | Server mới chưa có cache hoặc source/SHA không nhất quán | Fallback theo node, preload có kiểm soát |
| Timeout EVALSHA rồi retry tăng counter hai lần | Lần đầu có thể đã chạy thành công | Idempotency, truy vấn trạng thái nghiệp vụ |
| Redis chậm khi chạy script | Script dài, vòng lặp lớn, key quá lớn | Rút ngắn, giới hạn input, đo p95/p99 |
| Cache tăng do mỗi request một source khác nhau | Nhúng dữ liệu vào Lua text | Giữ script ổn định, truyền KEYS/ARGV |
| SCRIPT EXISTS trả 1 nhưng EVALSHA vẫn lỗi NOSCRIPT | Cache bị thay đổi/đổi node sau kiểm tra | Bắt NOSCRIPT ngay ở EVALSHA, không dựa vào precheck |
| Không tìm thấy mã sau restart | Script cache không phải persistent deployment | Giữ source trong repo, tải lại |

## 19. Câu hỏi tự kiểm tra và bài tập

1. `EVAL` khác `EVALSHA` ở đối số đầu tiên như thế nào? Hai lệnh khác nhau về khả năng thực hiện thao tác Redis trong script không?
2. Trong `EVAL script 2 key1 key2 5`, `KEYS[1]`, `KEYS[2]` và `ARGV[1]` nhận những giá trị gì?
3. Vì sao nên dùng `KEYS` thay vì nhét tên Redis key vào `ARGV` hoặc hard-code trong source Lua?
4. `SCRIPT LOAD` có chạy các lệnh `INCR` chứa trong source hay không? Lệnh này trả về gì?
5. Vì sao thay một ký tự comment hoặc dấu xuống dòng trong script có thể sinh SHA khác?
6. Nếu `SCRIPT EXISTS` trả 1, có thể bảo đảm `EVALSHA` sau đó luôn chạy thành công không? Tại sao?
7. Khi `EVALSHA` trả `NOSCRIPT`, ứng dụng nên nạp lại như thế nào? Trường hợp nào không được fallback cùng cách?
8. Sau khi Java timeout chờ `EVALSHA` với `INCRBY`, tại sao retry ngay có thể khiến counter tăng hai lần?
9. Script gọi `SET key1 value` rồi `LPUSH key2 item` bị `WRONGTYPE`. Redis có rollback `SET` không?
10. `redis.call` và `redis.pcall` xử lý lỗi khác nhau thế nào? `pcall` có tự rollback không?
11. Nếu một script cần ghi hai key trên Redis Cluster, bạn kiểm tra điều gì về hash slot và `numkeys`?
12. Vì sao source Lua không nên được xây bằng cách nối giá trị request vào mã, mà nên dùng `KEYS`/`ARGV`?
13. Script cache và Redis Functions khác nhau về cách gọi, vòng đời và cách triển khai thế nào?
14. Một script chạy 500 ms trên hot key có thể ảnh hưởng latency của request Redis khác như thế nào?
15. Hãy đề xuất contract trả về cho script “đặt chỗ nếu còn chỗ”: phân biệt thành công, hết chỗ, lỗi sai kiểu, timeout và retry.
16. Vì sao Redis 7.4 có eviction script nạp bằng EVAL không đồng nghĩa Java được bỏ xử lý `NOSCRIPT`?

**Ghi nhớ:** `EVAL` gửi **source Lua và thực thi**, còn `EVALSHA` gọi lại **bằng SHA1** khi source đã có trong **script cache Redis**. `SCRIPT LOAD` nạp trước và trả SHA; `SCRIPT EXISTS` kiểm tra trạng thái hiện tại; `NOSCRIPT` nghĩa là cache thiếu mã và có thể nạp lại. Mã Lua phải **ổn định**, dùng `KEYS` cho key và `ARGV` cho giá trị, chú ý Redis Cluster cùng slot. Script xử lý nhiều bước **không bị lệnh khác xen vào**, nhưng **không tự rollback nếu lỗi sau khi đã ghi**. Ứng dụng Java cần phân biệt cache miss với lỗi runtime/timeout, kiểm tra input trước ghi, dùng idempotency khi retry và coi source Lua trong repo là bản quản lý lâu dài, không coi script cache là nơi lưu bền vững.

### Tài liệu tham khảo chính thức

- [Redis programmability — giới thiệu Lua và Functions](https://redis.io/docs/latest/develop/programmability/).
- [EVAL — cú pháp, KEYS và ARGV](https://redis.io/docs/latest/commands/eval/).
- [EVALSHA — gọi script đã cache](https://redis.io/docs/latest/commands/evalsha/).
- [SCRIPT LOAD — nạp script và tính SHA1](https://redis.io/docs/latest/commands/script-load/).
- [SCRIPT EXISTS — kiểm tra script cache](https://redis.io/docs/latest/commands/script-exists/).
- [SCRIPT FLUSH — xóa bộ nhớ đệm script](https://redis.io/docs/latest/commands/script-flush/).
- [Scripting with Lua — logic server-side và điều kiện vận hành](https://redis.io/docs/latest/develop/programmability/eval-intro/).
