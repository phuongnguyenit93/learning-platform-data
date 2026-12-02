# Giới hạn thời gian, lỗi script và SCRIPT KILL trong Redis

> **Chương:** Lua và Functions  
> **Chủ đề:** Giới hạn thời gian thực thi Lua/Redis Functions, trạng thái `BUSY`, cơ chế dừng bằng `SCRIPT KILL` hoặc `FUNCTION KILL`, lỗi runtime và tính nguyên tử, phòng ngừa script chạy lâu, quan sát sự cố và tích hợp Java Jedis.  
> **Bối cảnh:** Module `DATABASE_ENGINE_KEY_VALUE_REDIS` học Redis như kho khóa–giá trị và các cấu trúc String, Hash, Set, Sorted Set, Streams, TTL, replication, clustering, client Java và chẩn đoán hiệu năng. Bài này làm rõ giới hạn khi đưa logic nhiều lệnh vào một script chạy phía Redis.

Redis Lua scripting cho phép gửi một đoạn chương trình tới server thông qua `EVAL`/`EVALSHA` hoặc triển khai Redis Functions rồi gọi bằng `FCALL`. Nhờ đó, các bước đọc, kiểm tra điều kiện và ghi có thể được thực thi như **một đơn vị không bị lệnh từ client khác chen vào giữa**. Đây là cách rất hữu ích để đặt quota, giữ tồn kho, cập nhật bộ đếm có điều kiện và xử lý race condition mà chuỗi `GET → SET` riêng lẻ không giải quyết được.

Nhưng lợi thế đó cũng tạo nguy cơ: **trong lúc script đang chạy, Redis không xử lý lệnh bình thường từ client khác**. Nếu script vô tình thực hiện hàng triệu vòng lặp, quét một collection quá lớn hoặc không có điều kiện dừng, toàn bộ Redis instance chịu ảnh hưởng. Khi vượt ngưỡng cảnh báo thời gian, Redis có thể trả lỗi `BUSY` cho các kết nối khác, nhưng **không tự động kết thúc script**. Một script đã ghi dữ liệu cũng **không thể bị `SCRIPT KILL` dừng một cách an toàn**.

Đây là bài học về **tính đúng đắn và xử lý sự cố**, không phải hướng dẫn tạo script gây treo server. Các bài thực hành ở cuối **không tạo vòng lặp vô hạn, không chạy script kéo dài, không thay cấu hình toàn cục và không thực thi `SHUTDOWN NOSAVE`**.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích Redis scripting/Functions thực thi nguyên tử theo nghĩa **cô lập**, nhưng **không tự rollback** khi script đã ghi dữ liệu rồi gặp lỗi.
2. Hiểu ngưỡng `busy-reply-threshold` mặc định khoảng 5.000 ms và ý nghĩa của lỗi `BUSY`.
3. Phân biệt **timeout phía Java**, **Redis busy threshold** và **thời gian xử lý thực tế** của script.
4. Xác định khi nào `SCRIPT KILL` thành công, khi nào nhận `NOTBUSY` hoặc `UNKILLABLE`.
5. Phân biệt `SCRIPT KILL` cho `EVAL`/`EVALSHA` với `FUNCTION KILL` cho `FCALL` (Redis 7.0+).
6. Giải thích khác biệt `redis.call`, `redis.pcall`, lỗi biên dịch và lỗi runtime.
7. Thiết kế script có giới hạn input, kiểm tra đầy đủ trước ghi và chi phí tính toán có thể dự đoán.
8. Xây runbook phản ứng khi Redis `BUSY` mà không vô tình làm mất dữ liệu.
9. Vận dụng `KEYS`/`ARGV`, Redis Cluster same-slot, ACL, persistence và monitoring.
10. Viết ứng dụng Java Jedis có giới hạn thời gian, phân loại lỗi và idempotency cho trạng thái kết quả không rõ ràng.

## 2. Lua script chạy ở đâu và vì sao nó có thể chặn Redis?

Redis chạy script bên trong server, nơi các lệnh Redis được thực thi. Một lần `EVAL` có thể gọi nhiều lệnh qua `redis.call`:

```lua
local value = redis.call('GET', KEYS[1])
if not value then
    return 0
end
return tonumber(value)
```

Đó là **một lệnh EVAL từ phía client** nhưng có thể bao gồm nhiều thao tác đọc/ghi nội bộ.

### 2.1. Atomicity theo nghĩa không chen lệnh

Ví dụ client A chạy:

```text
EVAL:
    GET stock
    if stock >= qty then
        DECRBY stock qty
        INCRBY reserved qty
    end
```

Trong lúc script A thực thi, client B không thể thực thi một lệnh Redis bình thường xen vào giữa hai lệnh `DECRBY` và `INCRBY`. Do đó script có thể loại bỏ race condition giữa hai thao tác khi **tất cả điều kiện và cập nhật liên quan đều nằm trong script**.

### 2.2. Mặt trái: mọi client khác phải đợi

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: EVAL script dài
    Note over R: Thực thi Lua, không xử lý lệnh bình thường khác
    B->>R: GET session
    Note over B,R: GET phải chờ
    Note over R: Vượt busy-reply-threshold
    R-->>B: BUSY (thay vì kết quả GET)
    Note over R: Script vẫn đang chạy
    R-->>A: Kết quả EVAL hoặc lỗi khi script kết thúc
```

Vì vậy, “đẩy toàn bộ xử lý sang Lua” không phải giải pháp tăng throughput vô hạn. **Các script ngắn, có giới hạn** thường hữu ích; **vòng lặp dài, tính toán nặng hoặc quét vô hạn** là rủi ro availability nghiêm trọng.

## 3. Ba loại “timeout” không được nhầm lẫn

| Cơ chế | Nơi phát hiện | Hậu quả | Có dừng script trên server? |
| --- | --- | --- | --- |
| Command/socket timeout ở Jedis | Client Java | Client có thể bỏ kết nối hoặc báo timeout | **Không mặc định** |
| `busy-reply-threshold` | Redis server | Ghi log cảnh báo và trả `BUSY` cho đa số lệnh khác khi vượt ngưỡng | **Không** |
| `SCRIPT KILL`/`FUNCTION KILL` | Redis server qua lệnh quản trị | Cố dừng script/function đang chạy khi **chưa ghi dữ liệu** | **Có điều kiện** |
| `SHUTDOWN NOSAVE` | Redis server | Dừng server mà không chạy quy trình lưu snapshot bình thường | Dừng cả Redis; rất nguy hiểm |

**Không có nghĩa:** thiết lập ngưỡng 5 giây tức Redis bảo đảm bất cứ `EVAL` nào cũng kết thúc trong 5 giây. Ngưỡng này là cơ chế **phát hiện/cho phép xử lý tình huống busy**, không phải đồng hồ tự rollback.

### 3.1. Ví dụ timeout client không biết kết quả

```text
T = 0 ms: Java gửi EVAL giữ stock.
T = 900 ms: Redis hoàn tất ghi stock.
T = 1000 ms: Client mất kết nối/trả timeout trước khi đọc kết quả.
T = 1200 ms: Ứng dụng định retry.
```

Ứng dụng không thể suy ra “Redis chưa làm gì” từ timeout. Nếu script đã thành công, retry mà không có idempotency có thể giữ hàng **lần thứ hai**.

Trong tình huống đó, error type nên là **EXECUTION_OUTCOME_UNKNOWN**, không tự động xem như business conflict.

## 4. Cấu hình busy-reply-threshold và lịch sử tên gọi

Redis hiện hành dùng tham số cấu hình:

```redis
CONFIG GET busy-reply-threshold
```

Giá trị mặc định phổ biến theo tài liệu Redis là **5.000 milliseconds (5 giây)**.

Những tài liệu cũ có thể nói tới `lua-time-limit`; khi vận hành cần kiểm tra **tên cấu hình mà đúng phiên bản/edition đang chạy hỗ trợ**. Trên một số hệ thống managed Redis, `CONFIG GET` hoặc `CONFIG SET` bị hạn chế theo policy — user ứng dụng không nên được cấp quyền quản trị chỉ để đo timeout.

### 4.1. Điều gì xảy ra khi vượt ngưỡng?

Khi script chạy lâu hơn ngưỡng:

1. Redis ghi thông tin cảnh báo script chậm vào log.
2. Redis chuyển sang phục vụ một số yêu cầu điều khiển khẩn cấp.
3. Đa số lệnh Redis khác, kể cả các lệnh đọc thường ngày, có thể nhận `BUSY`.
4. Script đang chạy **tiếp tục chạy**, không tự bị hủy.
5. Nếu script kết thúc bình thường, Redis thoát trạng thái busy và xử lý lệnh trở lại.

Một thông báo thường gặp:

```text
BUSY Redis is busy running a script.
You can only call SCRIPT KILL or SHUTDOWN NOSAVE.
```

Với Redis Function, thông báo có thể nêu `FUNCTION KILL` thay cho `SCRIPT KILL`.

### 4.2. Tăng ngưỡng không chữa script bị treo

Nâng ngưỡng từ 5.000 lên 60.000 ms chỉ khiến các client phải đợi lâu hơn trước khi thấy lỗi `BUSY`. Nó không loại bỏ vòng lặp vô hạn hoặc giảm chi phí CPU.

Giảm ngưỡng cũng không làm Redis tự cưỡng bức hủy script; chỉ thay đổi khi nào Redis báo tình trạng script chậm. Hãy tối ưu giới hạn công việc, partition và thời gian thực thi **ở thiết kế script** trước khi cân nhắc đổi cấu hình hệ thống.

**Không tự thực hiện `CONFIG SET` trong bài thực hành**: đây là thay đổi ảnh hưởng toàn Redis instance và cần chính sách quản trị riêng.

## 5. SCRIPT KILL: cú pháp và phạm vi

Cú pháp:

```redis
SCRIPT KILL
```

Đây là lệnh điều khiển script Lua đang thực thi qua `EVAL`, `EVALSHA` và biến thể có hỗ trợ tương ứng. Nó không nhận SHA, ID script hay tên key làm tham số.

`SCRIPT KILL` có từ Redis 2.6, thuộc nhóm lệnh scripting. Trong điều kiện cho phép, nó dừng script đang chạy lâu mà **chưa thực hiện bất kỳ thao tác ghi dữ liệu nào**.

### 5.1. Tại sao chỉ dừng trước khi script ghi?

Một script có thể đã thực hiện:

```lua
redis.call('SET', KEYS[1], 'reserved')
-- Sau đó vô tình rơi vào tác vụ rất dài.
```

Nếu Redis hủy nó ngay lập tức, client khác có thể thấy trạng thái chỉ được viết **một phần** của logic nhiều bước. Redis bảo vệ hợp đồng không cho lệnh từ client khác chen vào giữa các bước script bằng cách **từ chối kill an toàn sau khi đã ghi**.

Do đó:

- Script **chưa thực hiện ghi**: thường có thể `SCRIPT KILL` khi đang trong trạng thái có thể kill.
- Script đã thực hiện **một thao tác ghi**: `SCRIPT KILL` từ chối.
- Script được gọi bằng phiên bản chỉ đọc `EVAL_RO` trên bản hỗ trợ: nếu script tuân thủ read-only, nó không thể ghi, nên khả năng kill an toàn rõ ràng hơn.
- Dừng Redis bằng `SHUTDOWN NOSAVE` là tình huống khẩn cấp hoàn toàn khác, **không phải một cách rollback script**.

### 5.2. Một lệnh SCRIPT KILL không nhắm tùy ý một client

Redis thực thi một script đang chạy tại một thời điểm trên node tương ứng. `SCRIPT KILL` tác động tới **script đang thực thi trên node được kết nối**, không cho phép chỉ định “kill script theo orderId” hay “kill script của tenant X” bằng đối số.

Với Redis Cluster, cần xác định **đúng node/shard** đang bị busy; gửi `SCRIPT KILL` tới một node khác có thể nhận `NOTBUSY` dù một shard đang quá tải.

## 6. Các kết quả của SCRIPT KILL: OK, NOTBUSY và UNKILLABLE

| Kết quả | Ý nghĩa | Hành động đề xuất |
| --- | --- | --- |
| `OK` | Đã dừng script đang chạy và đủ điều kiện dừng | Đối soát request đã thất bại; sửa script trước khi chạy lại |
| `NOTBUSY` | Không có script/function nào đang thực thi trên node đó | Kiểm tra node, thời điểm và trạng thái; có thể script đã kết thúc |
| `UNKILLABLE` | Script đã ghi dữ liệu, hoặc điều kiện replication khiến không thể dừng an toàn | Không lặp kill vô hạn; thực hiện runbook quản trị |
| `NOPERM` | Tài khoản thiếu quyền gọi lệnh | Chuyển cho operator có quyền, không cấp quyền tùy tiện |
| Kết nối lỗi/timeout | Không biết phản hồi lệnh có được xử lý không | Kiểm tra Redis health/log khi an toàn |

### 6.1. NOTBUSY không phải dấu “hệ thống không có lỗi”

Có thể script chậm đã vừa kết thúc trước khi operator kịp gửi `SCRIPT KILL`:

```text
08:00:00  EVAL bắt đầu
08:00:05  Redis vào trạng thái BUSY
08:00:07  EVAL kết thúc bình thường
08:00:08  Operator gửi SCRIPT KILL → NOTBUSY
```

`NOTBUSY` chỉ cho biết **không còn script đang chạy tại thời điểm lệnh đến node đó**. Nó không chứng minh request trước đó thành công, không có ghi dữ liệu, hay không có tác động latency.

### 6.2. UNKILLABLE là dấu hiệu cần nâng mức xử lý

Thông báo thường gặp:

```text
UNKILLABLE Sorry the script already executed write commands
against the dataset. You can either wait the script termination
or kill the server in a hard way using the SHUTDOWN NOSAVE command.
```

Hãy xem đây là **một cảnh báo sự cố mức cao**, không phải hướng dẫn tự động chạy `SHUTDOWN NOSAVE`. Nếu tiến trình dừng đột ngột, các ghi chưa được persist có thể mất; khả năng phục hồi/replication còn phụ thuộc cấu hình và topology. Quyết định dừng server cần thẩm quyền vận hành, đánh giá data loss, HA/failover và tình trạng backup.

Trên replica, một script thực thi trong ngữ cảnh replication từ primary cũng có thể không được phép kill; xem log và thông tin role/replication thay vì đoán rằng mọi `UNKILLABLE` chỉ do ghi dữ liệu tại node đó.

## 7. Khi nào cần FUNCTION KILL thay vì SCRIPT KILL?

Redis 7.0 giới thiệu **Redis Functions**: code được nạp như library trên server và gọi qua `FCALL` hoặc `FCALL_RO`.

| API thực thi | Lệnh gọi | Lệnh cố dừng |
| --- | --- | --- |
| Eval script | `EVAL`, `EVALSHA` | `SCRIPT KILL` |
| Eval read-only script | `EVAL_RO`, `EVALSHA_RO` | `SCRIPT KILL` |
| Redis Function | `FCALL` | `FUNCTION KILL` |
| Redis Function read-only | `FCALL_RO` | `FUNCTION KILL` |

Cú pháp:

```redis
FUNCTION KILL
```

Tương tự `SCRIPT KILL`, nó chỉ có thể dừng function đang chạy **nếu chưa có ghi dữ liệu**, nhằm bảo toàn tính cô lập. Một function dài có thể gây `BUSY`, và `FUNCTION KILL` là đường xử lý cho trường hợp đó.

Để xem thông tin function khi Redis đã phục vụ lệnh bình thường trở lại:

```redis
FUNCTION STATS
FUNCTION LIST
```

`FUNCTION STATS` có thể hiển thị thông tin function đang chạy và thời gian thực thi tùy trạng thái/phiên bản. Nhưng khi node vẫn ở trạng thái `BUSY`, các lệnh kiểm tra thông thường cũng có thể bị từ chối; **không dựa vào việc có thể chạy FUNCTION STATS giữa lúc node đang treo**.

### 7.1. Functions được lưu quản lý khác script cache

`EVAL`/`EVALSHA` sử dụng script cache theo SHA và ứng dụng cần xử lý `NOSCRIPT` nếu cache mất khi restart/failover/flush (Redis 7.4+ còn có cơ chế eviction cho script tải qua EVAL). Redis Functions được quản lý theo library và có vòng đời/persistence khác; không dùng `SCRIPT FLUSH` làm biện pháp dừng `FCALL` đang chạy.

**Phân biệt:** `SCRIPT FLUSH` xóa cache script, `FUNCTION FLUSH` xóa function libraries; cả hai **không phải thao tác thay thế `SCRIPT KILL` hoặc `FUNCTION KILL` khi xử lý BUSY**, và có thể phá vỡ các ứng dụng đang dùng.

## 8. Lỗi Lua: lỗi biên dịch, lỗi runtime và lỗi lệnh Redis

Không phải mọi thông báo lỗi từ `EVAL` đều có cùng hậu quả lên dữ liệu.

| Loại | Ví dụ | Có thể đã sửa dữ liệu? |
| --- | --- | --- |
| Lỗi cú pháp Lua trước thực thi | Thiếu `end`, cấu trúc Lua sai | Không thực thi phần thân script |
| Lỗi gọi lệnh Redis trước ghi | `GET` trên key sai kiểu | Thường chưa ghi nếu chưa có bước ghi khác |
| Lỗi sau một số lệnh ghi | `SET` thành công rồi `INCR` sai kiểu | **Có**, dữ liệu đã ghi vẫn tồn tại |
| `redis.pcall` bắt lỗi | Command trả lỗi nhưng script tiếp tục quyết định | Có thể có ghi từ trước hoặc sau lỗi |
| Script chạy quá ngưỡng BUSY | Vẫn đang chạy | Không thể kết luận chưa ghi |
| `SCRIPT KILL` thành công | Script chưa ghi trước khi bị dừng | Không có ghi từ script bị kill |
| Timeout ở Java | Client không nhận phản hồi | **Không thể biết** nếu không kiểm tra trạng thái |

### 8.1. redis.call và redis.pcall

Hai API gọi Redis command từ Lua:

```lua
local value = redis.call('GET', KEYS[1])
```

`redis.call` trả reply khi command thành công; nếu Redis command gặp lỗi runtime, nó làm **script phát sinh lỗi** trả cho client (trừ khi code Lua sử dụng cơ chế bắt lỗi phù hợp).

```lua
local reply = redis.pcall('INCR', KEYS[1])
if type(reply) == 'table' and reply.err then
    return redis.error_reply('ERR invalid counter')
end
return reply
```

`redis.pcall` trả về một **error reply object** để script tự xử lý, thay vì tự ném lỗi như `redis.call`. **Bắt lỗi không hoàn tác** những lệnh ghi đã chạy trước đó.

### 8.2. Script có tính nguyên tử cô lập, không phải rollback như SQL

Đây là khác biệt rất quan trọng:

```lua
redis.call('SET', KEYS[1], 'done')       -- Ghi đã thành công.
redis.call('INCR', KEYS[2])             -- Có thể lỗi nếu key không phải integer.
return 1
```

Nếu `INCR` lỗi, client nhận lỗi `EVAL` nhưng `KEYS[1]` **vẫn có giá trị done**. Redis không tự rollback `SET` chỉ vì script kết thúc với lỗi.

**Kết luận:** `EVAL` có tính nguyên tử theo nghĩa **không interleave với client khác**; nó **không phải transaction có rollback toàn bộ các thay đổi nếu gặp runtime error**.

### 8.3. Sai lầm phổ biến

```text
try {
    eval(script);
} catch (Exception e) {
    // SAI: mặc định cho rằng không có gì đã được ghi.
    retryWithoutChecking();
}
```

Điều đúng hơn là phân loại **lỗi trước ghi có chứng cứ**, **lỗi sau ghi có thể xảy ra**, **không rõ đã thực thi hay chưa**, rồi thực hiện reconciliation/idempotency tương ứng.

## 9. Bài thực hành an toàn: chứng minh lỗi sau ghi không rollback

Thí nghiệm này chạy nhanh, chỉ ghi key có tiền tố `lab:lua:006:` và không có vòng lặp kéo dài.

### 9.1. Chuẩn bị một key sẽ gây lỗi INCR

```redis
SET lab:lua:006:bad-counter "not-a-number"
DEL lab:lua:006:marker
```

### 9.2. Chạy script có hai thao tác

```redis
EVAL "redis.call('SET', KEYS[1], 'done'); return redis.call('INCR', KEYS[2])" 2 lab:lua:006:marker lab:lua:006:bad-counter
```

Kết quả: script trả lỗi kiểu **value is not an integer or out of range** khi `INCR`, nhưng câu lệnh `SET` trước nó đã chạy.

### 9.3. Đọc lại kết quả

```redis
GET lab:lua:006:marker
GET lab:lua:006:bad-counter
```

Kỳ vọng:

```text
marker      = "done"
bad-counter = "not-a-number"
```

Nếu giả định “script Redis bị lỗi thì không có ghi nào được thực hiện”, bạn đã có một bug có thể gây sai nghiệp vụ.

**Bài học thiết kế:** đọc/validate hết dữ liệu và các điều kiện có thể thất bại trước khi thực hiện lệnh ghi đầu tiên.

## 10. Validate-first: giảm rủi ro ghi một phần

Thiết kế script nên tách hai giai đoạn logic:

```text
Giai đoạn 1: Xác thực KEYS, ARGV, kiểu dữ liệu, miền giá trị, điều kiện.
Giai đoạn 2: Thực hiện các ghi ngắn, đã biết trước và trả kết quả.
```

Ví dụ giữ tồn kho:

```lua
-- KEYS[1] = stock; KEYS[2] = reserved
-- ARGV[1] = quantity (số nguyên dương, giới hạn bởi ứng dụng)
if #KEYS ~= 2 or #ARGV ~= 1 then
    return redis.error_reply('ERR INVALID_ARGUMENT_COUNT')
end

local qty = tonumber(ARGV[1])
if not qty or qty <= 0 or qty > 1000000 or qty ~= math.floor(qty) then
    return redis.error_reply('ERR INVALID_QUANTITY')
end

local stockRaw = redis.call('GET', KEYS[1])
local reservedRaw = redis.call('GET', KEYS[2])

-- Nếu stock không tồn tại, không tự tạo stock với giá trị 0.
if not stockRaw or not string.match(stockRaw, '^%d+$') then
    return redis.error_reply('ERR INVALID_STOCK')
end

local reserveText = reservedRaw or '0'
if not string.match(reserveText, '^%d+$') then
    return redis.error_reply('ERR INVALID_RESERVED')
end

local stock = tonumber(stockRaw)
local reserved = tonumber(reserveText)

-- Giới hạn để tránh mất độ chính xác của Lua number và tràn số.
if not stock or not reserved or
   stock > 1000000000 or reserved > 1000000000 then
    return redis.error_reply('ERR VALUE_OUT_OF_RANGE')
end

if stock < qty then
    return 0 -- Không đủ hàng; chưa ghi dữ liệu.
end

-- Mọi input cần kiểm tra đã được kiểm tra trước ghi đầu tiên.
redis.call('DECRBY', KEYS[1], qty)
redis.call('INCRBY', KEYS[2], qty)
return 1
```

Điểm mạnh:
- Không lặp qua tập dữ liệu lớn.
- Kiểm tra count/format/range trước thao tác ghi.
- Dùng `DECRBY` và `INCRBY` nguyên tử tại server.
- Hai key được truyền rõ qua `KEYS`.
- Trả `0` cho điều kiện không đủ hàng, khác lỗi validation.

**Giới hạn:** script trên chỉ minh họa một điều kiện tồn kho trong Redis. Nó chưa có `reservationId`/idempotency, không xử lý database ngoài Redis và không cam kết durability tuyệt đối qua failover. Không dùng nó cho nghiệp vụ thanh toán khi chưa thiết kế transaction, ownership và reconciliation.

### 10.1. Lua number và độ chính xác

Lua 5.1 trong Redis sử dụng kiểu `number` mà nhiều phép tính đại diện bằng double; số nguyên quá lớn có thể mất độ chính xác. Đừng `tonumber` trên amount/ID 64-bit rồi tự cộng trừ và cho rằng luôn chính xác đến từng đơn vị. Với counter Redis số nguyên, dùng lệnh `INCRBY`/`DECRBY` và xác thực miền giá trị an toàn; với tiền cần nguồn dữ liệu có giao dịch và kiểu số chính xác.

### 10.2. Validate-first giảm rủi ro, không bảo đảm rollback

Ngay cả khi kiểm tra toàn bộ input, vẫn có những nguyên nhân môi trường làm ghi thất bại: ACL, OOM, hết quota, failover, error của một command, thay đổi phiên bản hoặc lỗi code. Nếu có nhiều ghi và một lệnh muộn bất ngờ lỗi, Redis không rollback các lệnh sớm. Bản thân code Lua cần được kiểm thử và giữ phạm vi giao dịch nhỏ.

## 11. Vì sao script dài thường xuất hiện?

Một số anti-pattern:

| Anti-pattern | Cách gây nghẽn | Cách sửa |
| --- | --- | --- |
| `while true do ... end` | Không có điều kiện kết thúc | Cấm vòng lặp không hữu hạn; có budget |
| Duyệt mọi phần tử của Set khổng lồ | Số phần tử lớn hơn dự đoán | Phân trang ở client, dùng batch giới hạn |
| `KEYS *` trong script | Quét keyspace, chặn Redis | Dùng key được định danh rõ, cấu trúc index phù hợp |
| `HGETALL` trên Hash rất lớn | Materialize nhiều dữ liệu vào Lua | `HMGET` field cần, hoặc chia Hash |
| `SMEMBERS` rồi xử lý từng member | Lua CPU/bộ nhớ tỷ lệ số member | Bounded slices, cấu trúc chỉ mục |
| Script có vòng lặp theo tham số người dùng | Người dùng có thể yêu cầu 1 tỷ lần lặp | Giới hạn số lượng và deadline |
| Dồn việc của cả ngày vào một `EVAL` | Thời gian chạy/CPU quá lớn | Chia thành các job nhỏ ở application |
| Gọi lệnh nhiều lần bên trong Lua | Chi phí nội bộ cộng dồn | Dùng Redis command phù hợp hoặc batch |
| Xử lý chuỗi lớn trong Lua | CPU, bộ nhớ và GC | Xử lý bên ngoài Redis hoặc stream/chunk |

### 11.1. Redis script không phải background worker

Mọi tính toán Lua trong `EVAL`/`FCALL` nằm trên đường xử lý lệnh Redis. Nếu cần tổng hợp dữ liệu hàng triệu dòng, gọi HTTP, xử lý ML embedding hoặc tạo báo cáo nặng, hãy dùng worker ngoài Redis rồi ghi kết quả tóm tắt/command ngắn vào Redis.

Redis scripting phù hợp cho **logic quyết định nhỏ, nguyên tử**, không phải nơi chứa cả một pipeline xử lý dữ liệu dài.

### 11.2. Batch và cursor cũng cần được thiết kế đúng

Nếu phải xử lý 100.000 member, thay một script duyệt 100.000 member bằng nhiều lượt **mỗi lượt giới hạn 100 hoặc 1.000 phần tử**, kèm checkpoint ở application là một hướng thường phù hợp. Tuy nhiên, chia thành nhiều script nghĩa là **toàn bộ batch lớn không còn nguyên tử như một đơn vị**; cần idempotency và xử lý state giữa các batch.

`SCAN`/`HSCAN`/`SSCAN` giúp duyệt nhiều vòng nhưng không cung cấp snapshot bất biến khi collection thay đổi; ứng dụng phải chịu được phần tử lặp/thiếu theo contract và dùng cơ chế checkpoint phù hợp.

## 12. Thiết kế giới hạn thời gian bằng giới hạn công việc

Lý tưởng không phải “Redis tự kill script sau 5 giây”, mà là **script không có đường đi nào tiêu thụ quá nhiều công việc**.

Ví dụ budget theo input:

```lua
local maxItems = 200
local count = tonumber(ARGV[1])
if not count or count < 0 or count > maxItems or
   count ~= math.floor(count) then
    return redis.error_reply('ERR TOO_MANY_ITEMS')
end

-- Ví dụ minh họa vòng lặp hữu hạn, không truy cập Redis.
local sum = 0
for i = 1, count do
    sum = sum + i
end
return sum
```

Tuy vậy, giới hạn theo **số vòng lặp** chưa đủ nếu mỗi vòng gọi một lệnh `O(N)` hoặc xử lý payload lớn. Budget nên xét:

1. Giới hạn số key được truyền.
2. Giới hạn số phần tử/field đọc.
3. Giới hạn độ dài String/payload.
4. Giới hạn số lệnh Redis bên trong script.
5. Độ phức tạp từng lệnh Redis được gọi.
6. Giới hạn số lần gọi script đồng thời ở tầng ứng dụng.
7. Deadline tổng của một request và giới hạn retry.
8. Benchmark theo dữ liệu lớn nhất chứ không chỉ dữ liệu demo.

### 12.1. Đặt guard trước khi thực hiện thao tác đắt

```lua
local count = redis.call('SCARD', KEYS[1])
if count > 500 then
    return redis.error_reply('ERR SET_TOO_LARGE')
end
-- Chỉ từ đây mới cân nhắc đọc member và xử lý.
```

`SCARD` đọc cardinality nhanh giúp tránh `SMEMBERS` khi Set quá lớn. Nhưng giữa guard và lệnh đọc trong **cùng script**, không có client khác chen vào; đó là lợi thế của tính cô lập Lua. Script vẫn phải giới hạn nội dung xử lý và bộ nhớ.

## 13. Read-only scripts và EVAL_RO

Redis 7.0+ cung cấp `EVAL_RO`/`EVALSHA_RO` để thực thi script với hợp đồng **không ghi dữ liệu**:

```redis
EVAL_RO "return redis.call('GET', KEYS[1])" 1 lab:lua:006:marker
```

Ưu điểm:
- Nếu script cố ghi, Redis trả lỗi vì lệnh ghi không được phép trong read-only script.
- Script read-only không làm thay đổi dataset, nên nếu bị chậm/busy, có thể được dừng an toàn bằng `SCRIPT KILL` theo ngữ nghĩa tương ứng.
- Tùy cấu hình Redis, read-only script có thể được gọi ở replica.

**Không suy ra** read-only script luôn rẻ: một script chỉ đọc nhưng quét triệu phần tử vẫn có thể làm Redis `BUSY` và ảnh hưởng availability.

### 13.1. Vì sao không chỉ “cam kết code không ghi”?

Với `EVAL`, một refactor vô tình thêm lệnh `SET` có thể khiến script trước đây an toàn để kill trở thành `UNKILLABLE` nếu chạy quá lâu sau lần ghi. Dùng `EVAL_RO`/`FCALL_RO` giúp server **kiểm tra hợp đồng chỉ đọc** thay vì hoàn toàn dựa vào quy ước nhóm.

Cần xác minh đúng version, ACL và flag của script/function trên server mục tiêu. Một function được đánh dấu `no-writes` cũng có ràng buộc tương ứng.

## 14. SCRIPT KILL không thay thế cancel request trong Java

Một endpoint Java có thể có request timeout 2 giây nhưng script chạy 8 giây. Nếu client tự hủy Future/connection tại giây 2, Redis không nhất thiết được yêu cầu kill. Script vẫn chạy cho đến khi hoàn tất hoặc có sự cố/điều khiển khác.

```text
HTTP request timeout = 2 s
Redis busy threshold = 5 s
Lua script runtime = 8 s

HTTP có thể trả timeout trước khi Redis vào BUSY.
Script Redis có thể vẫn tiếp tục 6 s sau khi HTTP đã trả lỗi.
```

Không gắn `SCRIPT KILL` tự động vào mỗi lỗi timeout client, vì:

- Script đang chạy có thể đã ghi dữ liệu → không kill được.
- Một Redis node phục vụ nhiều ứng dụng, lệnh có thể nhắm vào script của request/ứng dụng khác.
- Timeout có thể xảy ra do mạng hoặc connection pool, không phải vì Redis đang chạy Lua chậm.
- KILL theo yêu cầu người dùng cuối có thể biến thành vấn đề bảo mật/availability.
- Retry sau timeout có thể tạo side effect trùng.

Tốt hơn: thiết kế script bounded, deadline hợp lý, rate limit, idempotency và quan sát được trạng thái nghiệp vụ.

## 15. Runbook ứng phó khi Redis trả BUSY

Một runbook production nên có **thứ tự xử lý và thẩm quyền** rõ ràng.

### 15.1. Nhận biết sự cố

Dấu hiệu:
- Application bắt đầu thấy `BUSY Redis is busy running a script` hoặc tên function.
- Latency Redis tăng, request timeout, p99 tăng mạnh.
- Redis log có thông báo script vượt ngưỡng.
- Một node/shard của Cluster không trả các lệnh thông thường.

Xác minh **đúng node**, **môi trường**, **role primary/replica**, **loại script/function** và khoảng thời gian xảy ra sự cố bằng log/metrics có sẵn. Đừng spam `PING` hoặc `INFO` khi Redis đang busy; phần lớn lệnh thông thường có thể chỉ trả `BUSY`.

### 15.2. Chọn phương án ít nguy hiểm nhất

```mermaid
flowchart TD
    A[Redis trả BUSY do Lua hoặc Function] --> B{Script hay Function?}
    B -->|EVAL/EVALSHA| C[Operator cân nhắc SCRIPT KILL]
    B -->|FCALL| D[Operator cân nhắc FUNCTION KILL]
    C --> E{Kết quả?}
    D --> E
    E -->|OK| F[Kiểm tra ứng dụng, sửa script, đối soát]
    E -->|NOTBUSY| G[Kiểm tra node, log và script đã kết thúc]
    E -->|UNKILLABLE| H[Chuyển incident commander/DBA]
    H --> I{Có thể chờ script tự kết thúc?}
    I -->|Có| J[Giảm tải, giám sát và chờ theo runbook]
    I -->|Không, sự cố nghiêm trọng| K[Đánh giá HA, AOF/RDB, failover, data loss]
    K --> L[Quyết định hạ tầng cấp cao theo quy trình]
```

Không lấy sơ đồ làm giấy phép cho thao tác phá hủy. `SHUTDOWN NOSAVE` phải là **lựa chọn cuối cùng được phê duyệt** khi đã hiểu hậu quả; bài học không cung cấp phiên chạy thực hành cho lệnh đó.

### 15.3. Sau khi dịch vụ hồi phục

1. Truy vết script body hoặc SHA/function version đã gây sự cố.
2. Xác định input, cardinality, số thao tác và đường đi dẫn đến chi phí cao.
3. Đối soát những business requests có timeout hoặc kết quả không rõ.
4. Kiểm tra khả năng duplicate side effect; không retry hàng loạt một cách mù quáng.
5. Chỉnh script để bounded hoặc chuyển xử lý nặng ra worker.
6. Bổ sung test với dữ liệu worst-case, cảnh báo và canary rollout.
7. Cập nhật runbook và phân quyền ai được gọi `SCRIPT KILL`/`FUNCTION KILL`.

## 16. SHUTDOWN NOSAVE: biết ý nghĩa, không dùng tùy tiện

Redis liệt kê `SHUTDOWN NOSAVE` như lựa chọn cuối cùng khi script đã ghi khiến `SCRIPT KILL` không an toàn. Lệnh này **dừng cả Redis process** mà không lưu snapshot thông thường theo chế độ shutdown; dữ liệu chưa được ghi bền có thể mất. Với replica/cluster, việc dừng process còn gây failover, thay đổi tính sẵn sàng và các quyết định khôi phục phức tạp.

### 16.1. Điều nó KHÔNG bảo đảm

- Không phải một rollback transaction cho script.
- Không bảo đảm mọi write vừa thực hiện đều bị xóa khỏi AOF/replica.
- Không bảo đảm hệ thống ngoài Redis (HTTP, PostgreSQL, email) được hoàn tác.
- Không bảo đảm failover diễn ra ngay hoặc không mất dữ liệu.
- Không tự giải quyết nguyên nhân khiến script treo.

**Không được thử lệnh này trên instance thật chỉ để “học SCRIPT KILL”.** Các thí nghiệm trong bài dùng tình huống mô phỏng và các script kết thúc nhanh; việc nghiên cứu force shutdown cần lab hoàn toàn cô lập, backup và quy trình riêng của quản trị viên.

## 17. Scripting trong Redis Cluster: KEYS, ARGV và hash slot

Trong Redis Cluster, script nhận danh sách key thông qua `KEYS`; các key mà script thao tác phải được khai báo phù hợp contract của Redis scripting và đáp ứng quy tắc định tuyến. Khi một script cần nhiều key, các key phải nằm ở **cùng hash slot** cho thao tác một node trên Cluster.

Ví dụ:

```text
stock:{sku17}
reserved:{sku17}
```

Hai key có cùng hash tag `{sku17}`. Còn:

```text
stock:sku17
reserved:sku17
```

không bảo đảm cùng slot chỉ vì có hậu tố giống nhau.

### 17.1. EVAL và numkeys

Cú pháp:

```redis
EVAL "<script-body>" numkeys key1 key2 ... arg1 arg2 ...
```

Ví dụ read-only:

```redis
EVAL "return redis.call('GET', KEYS[1])" 1 lab:lua:006:marker
```

- `1` nghĩa là một key được khai báo.
- `KEYS[1]` là key name.
- `ARGV` chứa các tham số thường, không phải key.
- Không tạo tên key bằng cách ghép `ARGV[1]` hay đọc từ một field rồi mặc định truy cập được một key bất kỳ trong Cluster.

Đưa key name vào `KEYS` giúp Redis kiểm tra và định tuyến thích hợp; với dữ liệu đa tenant, cũng phải xác minh quyền truy cập và không tin key do client tự chỉ định.

### 17.2. Vì sao hot script không được giải quyết chỉ bằng thêm node?

Một Redis script được thực thi trên node sở hữu các key liên quan. Nếu toàn bộ quota của tenant lớn nằm trong một key/hot slot, thêm node vào cluster **không tự chia một script dài thành nhiều công việc song song**. Cần phân vùng theo key/tenant/aggregate, giới hạn script runtime và thiết kế thao tác đa shard (saga/workflow) khi cần.

## 18. Java Jedis: gọi script ngắn với input có giới hạn

Ví dụ Java dùng `JedisPool` và `eval(script, keys, args)` theo nhóm API phổ biến của Jedis. Ứng dụng giả định đã có một script ngắn để đặt quota; trình bày rõ cách truyền `KEYS` và `ARGV`, deadline và phân loại kết quả.

```java
import java.util.List;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class QuotaLimiter {
    private static final String QUOTA_KEY = "quota:{tenant42}:used";

    private static final String LUA = """
        local amount = tonumber(ARGV[1])
        local limit = tonumber(ARGV[2])
        if not amount or not limit or
           amount <= 0 or amount > 1000 or
           limit <= 0 or limit > 1000000 or
           amount ~= math.floor(amount) or
           limit ~= math.floor(limit) then
            return redis.error_reply('ERR INVALID_INPUT')
        end

        local raw = redis.call('GET', KEYS[1])
        local current = 0
        if raw then
            if not string.match(raw, '^%d+$') then
                return redis.error_reply('ERR INVALID_QUOTA_VALUE')
            end
            current = tonumber(raw)
            if not current or current < 0 or current > 1000000 then
                return redis.error_reply('ERR INVALID_QUOTA_VALUE')
            end
        end

        if current + amount > limit then
            return 0
        end
        redis.call('INCRBY', KEYS[1], amount)
        return 1
        """;

    private final JedisPool pool;

    public QuotaLimiter(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public boolean tryConsume(long amount, long limit) {
        if (amount < 1 || amount > 1000 ||
            limit < 1 || limit > 1_000_000) {
            throw new IllegalArgumentException("Invalid quota input");
        }

        try (Jedis jedis = pool.getResource()) {
            Object reply = jedis.eval(
                    LUA,
                    List.of(QUOTA_KEY),
                    List.of(Long.toString(amount), Long.toString(limit))
            );

            long accepted = ((Number) reply).longValue();
            if (accepted == 1L) return true;
            if (accepted == 0L) return false;
            throw new IllegalStateException("Unexpected script response");
        }
    }
}
```

**Phạm vi ví dụ:** đây là quota theo tổng số `used`, chưa tự reset theo thời gian. Nếu cần quota theo kỳ, thiết kế TTL/vòng đời key và xử lý race tạo key. Nếu một request lặp lại sau timeout, `INCRBY` có thể chạy hai lần; phải thêm idempotency key nếu nghiệp vụ không cho tiêu thụ quota hai lần.

### 18.1. Java text block và version

Ví dụ dùng Java text block `"""` (Java 15+). Với Java cũ, đưa source Lua vào một hằng String/Resource do ứng dụng quản lý theo cơ chế build; không tạo script khác nhau bằng cách nối ID/giá trị người dùng vào code Lua. Tham số động phải truyền qua `KEYS` và `ARGV`.

### 18.2. Không gọi SCRIPT KILL từ every catch block

Ví dụ **sai**:

```java
try {
    jedis.eval(LUA, keys, args);
} catch (Exception timeout) {
    jedis.scriptKill(); // SAI: có thể giết script của client khác.
}
```

Một script có thể đã ghi dữ liệu, `SCRIPT KILL` sẽ từ chối. Ngay cả khi kill được, đó có thể là script của request khác trên node. Quyền kill nên dành cho **operator/runbook**, không phải request handler bình thường.

### 18.3. Connection pool và timeout

- Chọn socket/command timeout phù hợp script **đã được benchmark ngắn**; đừng tăng tới nhiều phút để che giấu script quá lâu.
- Giám sát pool wait, số connection đang dùng và p95/p99 `EVAL`.
- Timeout/connection reset không phải bằng chứng Redis chưa chạy; cần idempotency/đối soát.
- Nếu Redis `BUSY` do script khác, nhiều request có thể cùng thất bại; dùng circuit breaker/backoff và không retry đồng loạt.
- Kết nối Redis dùng TLS/ACL theo quyền tối thiểu; tài khoản API không nên có quyền `SHUTDOWN`, `CONFIG SET` hoặc `SCRIPT KILL` trong thông lệ.

## 19. EVALSHA, NOSCRIPT và cache: đừng nhầm với lỗi runtime

Có hai cách gọi Lua script phổ biến:

```redis
EVAL "return ARGV[1]" 0 hello
```

Và:

```redis
SCRIPT LOAD "return ARGV[1]"
```

Lệnh `SCRIPT LOAD` trả SHA1. Sau đó ứng dụng có thể gọi:

```text
EVALSHA <SHA1-returned-by-SCRIPT-LOAD> 0 hello
```

Khi server không còn script cache tương ứng, `EVALSHA` có thể trả:

```text
NOSCRIPT No matching script. Please use EVAL.
```

Đây là **lỗi thiếu script đã nạp**, khác `BUSY` và khác runtime error sau ghi. Ứng dụng cần tải lại script từ source được version quản lý và thử lại phù hợp.

### 19.1. Không tự sinh source script cho mỗi request

Sai:

```text
EVAL "return redis.call('GET','user:123')" 0
EVAL "return redis.call('GET','user:124')" 0
EVAL "return redis.call('GET','user:125')" 0
```

Đúng hướng hơn:

```redis
EVAL "return redis.call('GET',KEYS[1])" 1 user:123
EVAL "return redis.call('GET',KEYS[1])" 1 user:124
```

Script body ổn định giúp cache/tối ưu, đồng thời làm các giá trị động đi qua `KEYS`/`ARGV` đúng cách. Redis 7.4+ có cơ chế eviction các script được tải qua `EVAL`; ứng dụng vẫn phải chịu được `NOSCRIPT`, restart/failover và điều kiện tải script lại.

**Lưu ý:** `NOSCRIPT` khi gọi `EVALSHA` thường xảy ra trước khi script được thực thi, nhưng với lỗi mạng quanh việc tải/gọi lại, vẫn cần kiểm soát idempotency của hành động nghiệp vụ.

## 20. Quyền ACL và an toàn khi cho phép scripting

Lua scripting đem tới khả năng thực hiện nhiều lệnh dưới quyền của client, nên có thể mở rộng rủi ro nếu ứng dụng cho người dùng cuối tự gửi script hoặc key.

### 20.1. Nguyên tắc bảo vệ

1. Không chấp nhận Lua source tự do từ request Internet rồi đưa vào `EVAL`.
2. Đưa script vào source code được review, version và test.
3. Chỉ cho phép `KEYS` thuộc namespace/tenant hợp lệ.
4. Kiểm tra `ARGV` theo kiểu, độ dài, miền giá trị.
5. Hạn chế lệnh scripting và key pattern qua ACL theo quyền tối thiểu.
6. Tài khoản operator có quyền kill/config/shutdown phải được quản lý riêng.
7. Không log thông tin bí mật trong Lua/script payload hoặc lỗi.
8. Không chạy script bất kỳ được tải từ nguồn không tin cậy.

### 20.2. Script không vượt qua ACL một cách hợp pháp

Scripting phải tuân theo điều kiện quyền của Redis client đối với các lệnh/key được truy cập. Nếu bị `NOPERM`, đừng giải quyết bằng cách cấp `+@all` hoặc quyền admin vô điều kiện; điều chỉnh contract và ACL đúng nhu cầu.

### 20.3. Tenant isolation

Một script nhận `KEYS[1]` từ user input có thể đọc key tenant khác nếu ứng dụng không xác thực phạm vi. Redis ACL key patterns có thể giúp giảm rủi ro nhưng **authorization của người dùng cuối** vẫn thuộc trách nhiệm service. Lấy tenant từ token/session đã kiểm tra, không chỉ từ query parameter chưa xác thực.

## 21. Quan sát script chậm và nguyên nhân gốc

Các chỉ số nên theo dõi:

| Metric/công cụ | Đọc được gì? | Giới hạn |
| --- | --- | --- |
| Latency của `EVAL`/`EVALSHA`/`FCALL` ở Java | p50/p95/p99 và timeout | Bao gồm cả network/pool wait |
| Redis logs | Cảnh báo script vượt busy threshold | Phải có hệ thống thu log ngoài Redis để đọc khi BUSY |
| `SLOWLOG GET` | Lệnh xử lý chậm phía server | Có thể chỉ truy vấn sau khi Redis hết BUSY |
| `INFO commandstats` | Thời gian/số lượt lệnh theo command | Không gắn tự động với business request |
| `LATENCY DOCTOR` | Sự kiện latency được theo dõi theo cấu hình | Không thay distributed tracing |
| `FUNCTION STATS` | Thông tin function đang chạy, thời lượng | Chỉ khi server chấp nhận lệnh |
| `INFO memory` | Memory pressure và script-cache metrics | Không thay đo peak bên Java |
| `used_memory_scripts_eval`, `number_of_cached_scripts` | Script cache nếu phiên bản có trường | Không tự chỉ ra script nào đang chạy |
| `evicted_scripts` | Eviction cache trên phiên bản hỗ trợ | Không đo runtime script |
| Application outcome log | requestId, eventId, outcome, idempotency | Cần tránh log PII/secrets |

Trên Redis **đang hoạt động bình thường**:

```redis
SLOWLOG GET 10
INFO commandstats
INFO memory
LATENCY DOCTOR
```

Với Functions (khi được phép):

```redis
FUNCTION STATS
```

Nếu Redis đang `BUSY`, đừng giả định các lệnh này luôn hoạt động. Sử dụng exporter/log từ ngoài, panel theo node và dữ liệu đã thu thập trước sự cố.

### 21.1. Phân tách lỗi máy chủ và lỗi ứng dụng

```text
Application request timeout
    ├── Pool hết connection?
    ├── Network/TLS latency?
    ├── Redis CPU/memory pressure?
    ├── Redis BUSY vì script?
    ├── Script runtime error?
    └── Side effect đã commit nhưng response mất?
```

Thấy timeout không có nghĩa nguyên nhân chắc chắn ở Redis Lua; cần nhìn correlation của log, trace, command metrics, instance role và thời điểm.

## 22. Redis persistence, replication và SCRIPT KILL

Redis scripting khi ghi dữ liệu phải phối hợp với replication/persistence theo cơ chế của bản Redis. Nhưng các mức bảo đảm vẫn khác giao dịch bền vững nhiều hệ thống.

- `EVAL` thành công không có nghĩa mọi replica và file AOF/RDB đã có dữ liệu đồng bộ theo một cam kết tuyệt đối.
- Failover/restart có thể làm client mất phản hồi và cần reconcile trạng thái.
- `SCRIPT KILL` thành công trên script chưa ghi nghĩa là script đó không tạo side effect Redis trước thời điểm bị dừng, **không** tự nói gì về các thao tác của request trước/sau hoặc ở hệ khác.
- Nếu script đã ghi và bị `UNKILLABLE`, **không** cố restart/force shutdown để “rollback” nếu chưa hiểu retention, AOF, replica và khả năng mất dữ liệu.
- Một script được primary gửi trong ngữ cảnh replication tới replica có thể có giới hạn kill riêng; cần kiểm tra thông báo lỗi thực tế.

### 22.1. Ưu tiên dữ liệu có thẩm quyền và idempotency

Với các nghiệp vụ cần đúng một lần như thanh toán, đặt hàng, chuyển quyền truy cập:
- Gắn ID nghiệp vụ ổn định.
- Lưu dấu đã xử lý và kết quả trong cùng cơ chế nguyên tử khả thi.
- Trước khi retry sau timeout, tra cứu trạng thái theo ID đó.
- Xác nhận lại nguồn dữ liệu bền vững nếu Redis là cache.
- Nếu phải phối hợp PostgreSQL/Redis/hệ ngoài, dùng outbox/saga/reconciliation, không kỳ vọng Lua làm transaction phân tán.

## 23. Giám sát giới hạn thời gian trong Redis Functions

Redis Functions hữu ích khi một đoạn logic server-side được dùng thường xuyên, muốn quản lý library và version rõ hơn `EVALSHA`. Nhưng Functions **không loại bỏ** nguy cơ script dài:

```text
FCALL my_function 1 some:key ...
    |
    +-- Lua loop rất dài
    |
    +-- Redis chặn lệnh bình thường
    |
    +-- vượt busy-reply-threshold → BUSY
    |
    +-- FUNCTION KILL chỉ thành công trước khi ghi
```

### 23.1. Function flags no-writes

Khi function được đăng ký với flag chỉ đọc (theo API/phiên bản hỗ trợ), server có thể chặn thao tác ghi và cho phép gọi bằng `FCALL_RO`. Việc này giúp biểu đạt hợp đồng read-only một cách rõ hơn, đồng thời khiến khả năng dừng an toàn có căn cứ hơn.

Không nhầm **“function được đăng ký no-writes”** với **“function tự có giới hạn CPU 5 giây”**: function vẫn cần bounded logic và benchmark.

### 23.2. Kiểm soát thay đổi library

Quy trình deploy tốt:
1. Review code, test với dữ liệu lớn và lỗi kiểu dữ liệu.
2. Version library/source và xác định signature function.
3. Đánh giá migration state và backward compatibility của client.
4. Triển khai staging, đo p99, chạy canary.
5. Quan sát `FCALL` errors, `FUNCTION STATS` và logs.
6. Có rollback/runbook, tránh `FUNCTION FLUSH` toàn instance như một cách đổi code vội.

## 24. Bài thực hành an toàn trên Redis riêng

**Điều kiện:** Redis standalone test được phép ghi vào namespace `lab:lua:006:`. Các bài chỉ dùng script **kết thúc nhanh**, không chạy `CONFIG SET`, `SHUTDOWN NOSAVE`, `SCRIPT FLUSH` hay `FUNCTION FLUSH`. Không chạy thao tác nào trên production chỉ để minh họa lỗi.

### 24.1. Đọc threshold khi có quyền

```redis
PING
INFO server
CONFIG GET busy-reply-threshold
```

Quan sát Redis server version. Nếu managed service chặn `CONFIG GET`, ghi rõ `NOT_ALLOWED_BY_POLICY` và nhờ operator cung cấp giá trị; không nâng quyền cho tài khoản ứng dụng.

### 24.2. EVAL chỉ đọc và không tạo side effect

```redis
SET lab:lua:006:demo 42
EVAL "return redis.call('GET', KEYS[1])" 1 lab:lua:006:demo
GET lab:lua:006:demo
```

Kỳ vọng cả hai lệnh đọc trả 42. Với Redis 7.0+ có thể thử:

```redis
EVAL_RO "return redis.call('GET', KEYS[1])" 1 lab:lua:006:demo
```

Chỉ thay bằng `EVAL_RO` nếu server hỗ trợ; nó không biến một script ghi thành script chỉ đọc.

### 24.3. SCRIPT KILL khi không có script nào đang chạy

```redis
SCRIPT KILL
```

Trong môi trường thử nghiệm **không có script đang chạy**, lệnh thường trả `NOTBUSY No scripts in execution right now`. Đây là **một kiểm tra an toàn** về phản hồi `NOTBUSY`, không phải bài thử kill script chậm.

**Không tự tạo loop vô hạn để tìm cách khiến SCRIPT KILL trả OK.** Một script bị treo có thể làm Redis không sẵn sàng; kịch bản kill thực sự nên diễn tập chỉ trong lab hạ tầng dùng một lần, có supervisor và kế hoạch khôi phục.

### 24.4. Lỗi trước khi ghi

```redis
SET lab:lua:006:bad-numeric abc
DEL lab:lua:006:precheck-marker
EVAL "local n=tonumber(redis.call('GET',KEYS[1])); if not n then return redis.error_reply('ERR INVALID_NUMBER') end; return redis.call('SET',KEYS[2],n)" 2 lab:lua:006:bad-numeric lab:lua:006:precheck-marker
EXISTS lab:lua:006:precheck-marker
```

Kỳ vọng `EVAL` trả lỗi `INVALID_NUMBER`; `EXISTS` trả `0` vì script đã validate trước lệnh ghi. Đây là **mẫu an toàn hơn** so với ghi rồi mới kiểm tra.

### 24.5. Lỗi sau khi đã ghi

```redis
SET lab:lua:006:bad-numeric abc
DEL lab:lua:006:postwrite-marker
EVAL "redis.call('SET',KEYS[1],'written'); return redis.call('INCR',KEYS[2])" 2 lab:lua:006:postwrite-marker lab:lua:006:bad-numeric
GET lab:lua:006:postwrite-marker
```

Kỳ vọng `EVAL` báo lỗi `INCR`, nhưng `postwrite-marker` vẫn là `"written"`. Ghi vào bảng so sánh với câu 24.4 để ghi nhớ **Lua không rollback các ghi trước runtime error**.

### 24.6. redis.pcall cho một lỗi được xử lý

```redis
EVAL "local r=redis.pcall('INCR',KEYS[1]); if type(r)=='table' and r.err then return 'bad-number' end; return r" 1 lab:lua:006:bad-numeric
```

Kỳ vọng trả chuỗi `bad-number`, không làm nội dung key `bad-numeric` thay đổi. Điều này minh họa bắt lỗi bằng `redis.pcall`; nó không tạo transaction rollback.

### 24.7. Lặp hữu hạn với input được giới hạn

```redis
EVAL "local n=tonumber(ARGV[1]); if not n or n<0 or n>100 or n~=math.floor(n) then return redis.error_reply('ERR LIMIT') end; local s=0; for i=1,n do s=s+i end; return s" 0 10
```

Kỳ vọng kết quả `55`. Đây là vòng lặp tối đa 100 lần, **không** phải thử nghiệm timeout và không thay đổi dataset.

### 24.8. Xác minh script cache không cần xóa cache

```redis
SCRIPT LOAD "return ARGV[1]"
```

Lưu SHA1 nhận được, sau đó gọi:

```text
SCRIPT EXISTS <SHA1-from-load>
EVALSHA <SHA1-from-load> 0 hello
```

Đây là **cú pháp minh họa**: thay placeholder bằng SHA1 thật của môi trường. Kỳ vọng `SCRIPT EXISTS` báo present, `EVALSHA` trả hello.

Không dùng `SCRIPT FLUSH` để thử `NOSCRIPT` trên Redis dùng chung, vì nó xóa toàn bộ script cache của nhiều ứng dụng.

### 24.9. Dọn đúng các key học tập

```redis
UNLINK lab:lua:006:demo
UNLINK lab:lua:006:marker lab:lua:006:bad-counter
UNLINK lab:lua:006:bad-numeric lab:lua:006:precheck-marker
UNLINK lab:lua:006:postwrite-marker
```

Chỉ xóa các key thực sự thuộc bài học trên Redis test đã xác nhận quyền sở hữu. Không dùng `FLUSHALL`/`FLUSHDB`, không xóa cache script toàn hệ thống, không tác động tới key/service khác.

## 25. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi `busy-reply-threshold` là hard timeout | Script vẫn chạy, Redis chặn request | Bounded script + giám sát, runbook |
| Script lặp không giới hạn | Redis BUSY/hung | Kiểm soát số vòng, dữ liệu, độ phức tạp |
| `SCRIPT KILL` sau script đã ghi | `UNKILLABLE` | Thiết kế đọc/validate trước ghi; xử lý sự cố theo runbook |
| Tự gọi `SHUTDOWN NOSAVE` khi thấy BUSY | Dừng server và nguy cơ mất dữ liệu | Chỉ operator/incident commander quyết định |
| Cho rằng runtime error rollback các ghi | Dữ liệu một phần | Validate-first, kiểm tra lỗi, idempotency |
| Dùng `redis.pcall` rồi giả định đã hoàn tác | Dữ liệu trước đó vẫn tồn tại | Xử lý error và side effect rõ ràng |
| Retry EVAL ngay sau timeout client | Tác dụng nghiệp vụ có thể bị lặp | Outcome unknown, idempotency và reconcile |
| Gọi `SCRIPT KILL` mỗi khi HTTP timeout | Có thể tác động script của request khác | Tách quyền/operator runbook |
| Nhầm `SCRIPT KILL` với `FUNCTION KILL` | Không dừng đúng loại thực thi | Phân biệt EVAL và FCALL |
| Nhầm `SCRIPT FLUSH` với kill | Xóa cache của nhiều app | Không dùng FLUSH trong incident BUSY |
| Bỏ kiểm tra Cluster hash slot | `CROSSSLOT` hoặc routing fail | KEYS explicit, cùng hash tag |
| Nhét key name vào `ARGV` | Scripting contract/ACL/routing không đúng | Truyền key qua KEYS |
| Dùng tài khoản API có quyền admin | Rủi ro phá availability toàn instance | Least privilege/ACL |
| Gọi `KEYS *`, `SMEMBERS` không giới hạn trong Lua | CPU/memory blow-up | Data model và giới hạn batch |
| Tăng `CONFIG SET` threshold để che bug | P99 và thời gian kẹt lâu hơn | Sửa script và đo worst-case |
| Coi `NOTBUSY` là chưa có lỗi | Script có thể đã kết thúc và để lại dữ liệu | Log, trạng thái và đối soát |
| Không theo dõi incident sau hồi phục | Lỗi lặp lại khi gặp input tương tự | Metrics, test, rollout và runbook |

## 26. Câu hỏi tự kiểm tra

**Câu 1.** Redis bảo đảm điều gì khi chạy một script Lua có hai lệnh ghi? Nó có tự rollback nếu lệnh thứ hai lỗi không?

**Câu 2.** `busy-reply-threshold = 5000` có nghĩa Redis tự dừng `EVAL` sau đúng 5 giây không? Giải thích.

**Câu 3.** Khi Redis `BUSY`, client khác gọi `PING` hoặc `GET` có được phản hồi bình thường không? Vì sao?

**Câu 4.** Khi nào `SCRIPT KILL` có thể thành công? Tại sao không kill script đã ghi dữ liệu?

**Câu 5.** `NOTBUSY` khác `UNKILLABLE` thế nào? Mỗi trường hợp nên xử lý ra sao?

**Câu 6.** Tại sao `SHUTDOWN NOSAVE` không được xem như một cách rollback hoặc một bước xử lý mặc định?

**Câu 7.** Một Redis Function chạy chậm bằng `FCALL`. Lệnh nào tương ứng để cố dừng nó? Điều kiện có giống `SCRIPT KILL` không?

**Câu 8.** `redis.call` khác `redis.pcall` thế nào khi Redis command phát sinh lỗi? `pcall` có undo các ghi đã thực hiện không?

**Câu 9.** Script thực hiện `SET marker done` rồi `INCR badCounter`, trong đó badCounter chứa chữ. Sau lỗi, marker có thể còn là done không?

**Câu 10.** Java timeout sau `EVAL`. Có thể kết luận script chưa ghi gì không? Cần gì để retry an toàn?

**Câu 11.** Vì sao `SCRIPT KILL` không nên được gọi từ mọi request handler khi gặp timeout?

**Câu 12.** Một script có vòng lặp 100 lần nhưng mỗi lần gọi `HGETALL` trên Hash cực lớn. Script có luôn nhanh không?

**Câu 13.** Từ Java, tại sao tên key cần truyền qua `KEYS` còn tham số số qua `ARGV`? Điều gì cần quan tâm trong Cluster?

**Câu 14.** `EVAL_RO` giúp giải quyết vấn đề gì? Nó có bảo đảm script chỉ đọc luôn chạy dưới 5 giây không?

**Câu 15.** Redis 7.4+ có thể evict script trong cache. Lỗi `NOSCRIPT` là gì, xử lý khác `BUSY` thế nào?

**Câu 16.** Việc tăng `busy-reply-threshold` có làm script vô hạn trở thành hữu hạn không? Nêu hai giải pháp tận gốc.

**Câu 17.** Có nên dùng Lua script thay cho transaction PostgreSQL và thanh toán bên ngoài để bảo đảm exactly-once không?

**Câu 18.** Sau `SCRIPT KILL` trả `OK`, operator cần kiểm tra gì trước khi ứng dụng tiếp tục?

**Câu 19.** Một node trong Cluster `BUSY`, node khác trả `NOTBUSY` khi gọi `SCRIPT KILL`. Tình huống này nói lên điều gì?

**Câu 20.** Một function có flag `no-writes` có thể gây BUSY không? Vì sao?

### Đáp án gợi ý

1. **Cô lập thao tác**, không interleave; không rollback khi runtime error sau ghi.
2. Không; đây là ngưỡng báo trạng thái busy, script vẫn chạy.
3. Sau ngưỡng, phần lớn lệnh thường nhận `BUSY`; Redis dành đường điều khiển khẩn cấp.
4. Khi script chưa ghi; kill sau ghi sẽ để lại thao tác một phần và phá hợp đồng atomicity.
5. `NOTBUSY`: không có script đang chạy; `UNKILLABLE`: không đủ điều kiện kill, cần runbook DBA/incident.
6. Nó dừng server, có nguy cơ mất dữ liệu, không hoàn tác hệ thống ngoài Redis.
7. `FUNCTION KILL`, cũng chỉ dừng an toàn khi chưa ghi.
8. `call` phát sinh exception, `pcall` trả error reply; không rollback.
9. Có, marker vẫn `done`.
10. Không; outcome unknown, cần business ID và idempotency/reconciliation.
11. Nó nhắm script đang chạy trên node, có thể ảnh hưởng request khác và không chứng minh nguyên nhân timeout.
12. Không; số vòng nhỏ nhưng chi phí mỗi vòng có thể rất lớn.
13. KEYS cho routing/ACL/contract, ARGV cho dữ liệu; các key đa key cần tương thích hash slot.
14. Enforce read-only, hỗ trợ kill an toàn; không có hard CPU timeout.
15. Thiếu SHA trong cache, reload source và gọi lại phù hợp; không phải script đang chặn server.
16. Không; giới hạn công việc/input và chuyển batch nặng ra worker.
17. Không; cần DB transaction, outbox/saga, idempotency và nguồn sự thật.
18. Xác minh Redis health, sửa nguyên nhân script, đối soát các request có kết quả không rõ và giám sát.
19. Đang nhắm sai node hoặc trạng thái khác nhau theo node; phải xác định shard thật.
20. Có; đọc/quét/calculate lâu vẫn chặn Redis dù không có ghi.

## 27. Checklist trước khi đưa script vào production

| Nhóm | Kiểm tra bắt buộc | Bằng chứng |
| --- | --- | --- |
| Correctness | Validate trước write; runtime error không tạo trạng thái sai | Unit/integration test kịch bản lỗi |
| Boundedness | Loop, key count, payload, cardinality đều có giới hạn | Static review và worst-case test |
| Atomicity | Tất cả điều kiện quyết định trong script | Concurrency tests |
| Idempotency | Retry sau timeout không áp effect hai lần | Business ID và dedup test |
| Performance | p95/p99, CPU, contention, slowlog | Benchmark với dữ liệu lớn |
| Client | Socket timeout, pool, circuit breaker | Load/failure tests |
| Cluster | KEYS cùng slot, route đúng node | Cluster integration test |
| ACL | Chỉ những command/key cần thiết | Least-privilege review |
| Persistence | Khả năng mất dữ liệu/failover | Recovery test và backup |
| Operations | BUSY runbook, kill quyền operator, không auto shutdown | Drill tách biệt và alert |
| Rollout | Version script/function, canary, rollback | Release checklist |
| Observability | Script SHA/function version, request ID, errors | Metrics/traces/logs không chứa PII |

Nếu không thể chứng minh script có **cận trên hợp lý cho CPU và dữ liệu**, chưa nên đưa vào hot path Redis production — ngay cả khi demo vài phần tử có latency rất thấp.

## Tài liệu tham khảo

- [Redis Programmability — atomicity, slow scripts và busy-reply-threshold](https://redis.io/docs/latest/develop/interact/programmability/)
- [Redis BUSY error — ngưỡng 5 giây và cách xử lý](https://redis.io/docs/latest/develop/reference/errors/common/busy/)
- [Redis SCRIPT KILL — điều kiện được phép dừng](https://redis.io/docs/latest/commands/script-kill/)
- [Redis FUNCTION KILL — dừng function chưa ghi](https://redis.io/docs/latest/commands/function-kill/)
- [Redis Lua API reference — redis.call và redis.pcall](https://redis.io/docs/latest/develop/programmability/lua-api/)
- [Redis scripting with Lua — EVAL, caching, lỗi và debug](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis Functions — lifecycle và FCALL](https://redis.io/docs/latest/develop/programmability/functions-intro/)
- [Redis EVAL — KEYS/ARGV và version cache](https://redis.io/docs/latest/commands/eval/)
- [Redis EVAL_RO — read-only eval](https://redis.io/docs/latest/commands/eval_ro/)
- [Redis SCRIPT LOAD — quản lý cache script](https://redis.io/docs/latest/commands/script-load/)
- [Redis SCRIPT EXISTS — xem SHA trong cache](https://redis.io/docs/latest/commands/script-exists/)
- [Redis FUNCTION STATS — quan sát function](https://redis.io/docs/latest/commands/function-stats/)
- [Redis server errors — BUSY, UNKILLABLE và NOTBUSY](https://redis.io/docs/latest/develop/reference/errors/all/redis/)
- [Redis Cluster specification — hash slots và multi-key](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis — chạy Lua scripts với Java](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis persistence — RDB/AOF và failover](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)

**Ghi nhớ:** `busy-reply-threshold` là **ngưỡng cảnh báo/BUSY**, không phải hard timeout. `SCRIPT KILL` và `FUNCTION KILL` chỉ dừng an toàn script/function **chưa ghi dữ liệu**; `UNKILLABLE` không được “giải quyết” bằng shutdown tự động. Lua mang lại **tính cô lập** khi thực thi nhiều lệnh nhưng **không rollback các ghi đã thực hiện nếu lỗi runtime**. Thiết kế script đủ nhỏ, validate trước ghi, giới hạn input, bảo đảm idempotency khi timeout và có runbook vận hành là điều kiện để sử dụng scripting an toàn trong hệ thống Redis thật.
