# Đảm bảo tính nguyên tử và chi phí chặn máy chủ trong Redis Lua và Functions

## 1. Từ một lệnh nguyên tử đến một quy trình nghiệp vụ nguyên tử

Redis là hệ thống dữ liệu khóa–giá trị tốc độ cao, hỗ trợ String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, clustering và tích hợp Java. Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, khi hệ thống chỉ cần tăng một bộ đếm, một lệnh `INCR` thường là đủ. Nhưng một quy trình thực tế có thể cần:

- Kiểm tra số dư hạn mức rồi trừ hạn mức nếu còn đủ.
- Kiểm tra chủ sở hữu khóa trước khi xóa một distributed lock.
- Đặt giá trị mới **và** thiết lập TTL trong cùng một đơn vị xử lý.
- Cập nhật một vài field trong cùng Hash theo điều kiện.
- Đảm bảo một event đã xử lý không bị cộng vào bộ đếm lần thứ hai.

Nếu ứng dụng Java gửi nhiều lệnh tách rời, giữa các lệnh đó Redis có thể xử lý lệnh của client khác, tạo race condition. Lua scripting và Redis Functions giúp đưa nhiều bước kiểm tra–cập nhật vào **một lần thực thi trên Redis**.

Tuy nhiên, vì script/function giữ quyền thực thi liên tục đối với các lệnh Redis liên quan, một vòng lặp dài, quét hàng triệu key hoặc xử lý quá nhiều phần tử có thể **làm chậm mọi client khác được phục vụ trên cùng Redis server/shard**.

> Bài học trung tâm: **Redis Lua bảo đảm các lệnh trong một script không bị lệnh khác xen vào giữa; nó không bảo đảm mọi ghi được rollback khi script lỗi và không miễn phí về CPU/latency.**

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt atomicity, isolation, rollback, durability và idempotency.
2. Giải thích vì sao `GET` rồi `SET` từ Java có race, trong khi một lệnh `INCR` hoặc script phù hợp có thể tránh race.
3. Dùng `EVAL`, `EVALSHA`, `SCRIPT LOAD`, `FCALL` và `FUNCTION LOAD` đúng hợp đồng.
4. Tổ chức `KEYS`, `ARGV`, `redis.call` và `redis.pcall`, kiểm tra lỗi trước khi ghi.
5. Hiểu script bị lỗi **không tự rollback** các ghi trước đó.
6. Nhận biết chi phí chặn server, `lua-time-limit`, `BUSY`, `SCRIPT KILL` và `FUNCTION KILL`.
7. Thiết kế script có công việc hữu hạn, giới hạn input, giảm số Redis commands bên trong.
8. Áp dụng với Java, retry/idempotency, Redis Cluster, TTL và failover.

## 2. Những thuật ngữ dễ nhầm

| Thuật ngữ | Câu hỏi nó trả lời | Redis Lua/Functions hỗ trợ thế nào? |
|---|---|---|
| **Atomic execution** | Client khác có thấy trạng thái giữa các bước không? | Không; script chạy liền mạch trên server thực thi |
| **Isolation giữa commands** | Command khác có xen vào script không? | Không trong một lần chạy script |
| **Rollback** | Nếu lỗi giữa chừng, các write trước đó có được khôi phục? | **Không tự động** |
| **Durability** | Write có chắc còn sau mất điện/failover? | Phụ thuộc AOF/RDB/replication và triển khai |
| **Idempotency** | Retry cùng request có gây tác động lặp? | Phải thiết kế riêng |
| **Liveness/latency** | Server có phục vụ client khác kịp thời không? | Script dài **có thể chặn** |
| **Distributed atomicity** | Cập nhật nhiều shard/db có cùng transaction? | Một script không tự giải quyết |

Như vậy, lời hứa “Lua là transaction” chỉ đúng nếu hiểu là **không xen lệnh và đọc/ghi nguyên tử tại Redis trong một lần thực thi**. Nó **không** có đầy đủ tính chất ACID của database quan hệ, đặc biệt ở khía cạnh rollback.

### 2.1. Redis command đơn cũng đã nguyên tử

```bash
redis-cli SET lab:lua:views 0
redis-cli INCR lab:lua:views
redis-cli INCRBY lab:lua:views 5
redis-cli GET lab:lua:views
```

`INCR` đã là một lệnh tăng nguyên tử. Không viết script chỉ để bọc một `INCR` nếu không có logic bổ sung. Tương tự, `SET key value NX PX milliseconds` có thể giải quyết phần lớn nhu cầu “chỉ đặt nếu chưa tồn tại, kèm TTL” trong **một command**, không cần Lua.

### 2.2. Race với chuỗi GET/SET ngoài ứng dụng

Giả sử `lab:lua:stock=1`, hai worker cùng muốn đặt một đơn hàng:

```text
Worker A                         Redis                           Worker B
   |                              |                               |
   |-------- GET stock ---------->|                               |
   |<------------- 1 -------------|                               |
   |                              |<---------- GET stock ---------|
   |                              |------------- 1 -------------->|
   |   A quyết định còn hàng      |        B quyết định còn hàng   |
   |-------- SET stock 0 -------->|                               |
   |                              |<--------- SET stock 0 --------|
   |                              |                               |

Hai worker đều tin đơn được xác nhận, nhưng stock cuối chỉ là 0.
```

Kết quả stock không âm **không chứng minh** đúng: hai đơn đã được nhận trong khi chỉ có một sản phẩm. Phải đưa điều kiện kiểm tra và trừ số lượng vào một thao tác nguyên tử, ví dụ Lua kiểm tra–trừ hoặc transaction/constraint ở nguồn dữ liệu chính.

## 3. So sánh lệnh đơn, MULTI/EXEC, WATCH, Lua và Functions

| Cơ chế | Có thể đọc rồi kiểm tra điều kiện trong cùng logic? | Một client khác có chen giữa các bước? | Rollback tự động khi runtime error? | Chú ý |
|---|---|---|---|---|
| Một lệnh `INCR`, `SET NX PX` | Theo điều kiện lệnh có sẵn | Không | Không áp dụng cho nhiều bước | Đơn giản và thường nhanh nhất |
| `MULTI` / `EXEC` | Không đưa logic nhánh phía client vào giữa các lệnh được xếp hàng | Các lệnh EXEC chạy liên tục | **Không** | Lệnh lỗi runtime không hoàn tác lệnh thành công |
| `WATCH` + `MULTI/EXEC` | Có, logic ở client với optimistic concurrency | Có trước EXEC, nhưng WATCH phát hiện thay đổi key đã theo dõi | **Không** | Cần retry có giới hạn khi transaction abort |
| `EVAL` / `EVALSHA` | Có, điều kiện trong Lua | **Không** khi script đang thực thi | **Không** | Script quá dài chặn server |
| Redis Functions `FCALL` | Có, logic server-side | **Không** khi function đang thực thi | **Không** | Thư viện function được quản lý/persist; vẫn chặn nếu lâu |

### 3.1. MULTI/EXEC không phải if-else trên server

```redis
MULTI
INCR lab:lua:counter
EXPIRE lab:lua:counter 60
EXEC
```

Các lệnh được queue và thực hiện cùng một transaction khi `EXEC`. Client khác không xen vào giữa các lệnh trong EXEC. Nhưng client không thể đọc kết quả `INCR` **giữa hai lệnh queue** rồi quyết định có enqueue EXPIRE hay không theo kết quả đó; logic phụ thuộc phản hồi cần phương án khác.

Redis không rollback write thành công nếu một lệnh trong EXEC lỗi runtime (ví dụ `WRONGTYPE`). Đừng nhầm việc queue/EXEC là cùng một giao dịch với tính năng undo.

### 3.2. WATCH là optimistic check

Với `WATCH lab:lua:stock`, client có thể đọc stock, tính toán, rồi `MULTI`/`EXEC`. Nếu một client khác sửa key đã WATCH trước `EXEC`, transaction bị abort; ứng dụng retry theo policy.

Điểm yếu: nhiều round-trip và nhiều retry khi contention lớn. Lua gom logic trên server và tránh vòng read–compare–write ở client; đổi lại phải giữ script thật ngắn.

### 3.3. Redis Functions không tự tăng độ nguyên tử

Redis Functions (hỗ trợ từ Redis 7.0) đóng gói logic thành thư viện Lua được nạp và gọi theo tên. `FCALL` được thực thi nguyên tử theo cùng ý nghĩa script, **không “nguyên tử hơn”** `EVAL`. Chọn Functions khi cần quản lý code, rollout và version tốt hơn, chứ không phải để một vòng lặp chặn máy chủ trở nên an toàn.

## 4. EVAL và cấu trúc một Redis Lua script

Cú pháp:

```text
EVAL script numkeys [key ...] [arg ...]
EVALSHA sha1 numkeys [key ...] [arg ...]
```

- `script`: source Lua gửi server.
- `numkeys`: số key được liệt kê ngay sau nó.
- `KEYS[1]`, `KEYS[2]`…: danh sách key Redis được khai báo.
- `ARGV[1]`, `ARGV[2]`…: dữ liệu không phải tên key: số lượng, mã request, timestamp...
- `redis.call(command, ...)`: chạy Redis command, phát sinh Lua error nếu command lỗi.
- `redis.pcall(command, ...)`: chạy command và trả lỗi dưới dạng value để script tự xử lý.

Ví dụ đơn giản:

```bash
redis-cli EVAL "return redis.call('INCR', KEYS[1])" 1 lab:lua:counter
```

Đoạn Lua tương đương:

```lua
-- KEYS[1] = tên key counter
return redis.call('INCR', KEYS[1])
```

### 4.1. Đừng giấu key trong ARGV

**Không nên:**

```lua
-- ARGV[1] là một tên Redis key: vi phạm hợp đồng quản lý key script.
return redis.call('GET', ARGV[1])
```

**Nên:**

```lua
-- KEY[1] đã được EVAL liệt kê trong numkeys.
return redis.call('GET', KEYS[1])
```

Redis cần biết các key mà script đụng tới để kiểm tra slot, định tuyến và tuân thủ hợp đồng script. Trong Redis Cluster, khai báo đúng KEYS **chưa đủ** nếu các key nằm ở nhiều hash slot mà command/script không hỗ trợ; cần thiết kế cùng slot.

### 4.2. Index của Lua bắt đầu từ 1

Lua table dùng index 1 cho danh sách:

```lua
local key = KEYS[1]
local quantityText = ARGV[1]
```

Đừng dùng `KEYS[0]` hoặc `ARGV[0]` vì quen với Java arrays. Thứ tự key/argument là một phần API contract và cần có unit test.

### 4.3. Cách lệnh con trả lỗi

```lua
local a = redis.call('GET', KEYS[1]) -- lỗi sẽ ném Lua error
local b = redis.pcall('GET', KEYS[2]) -- lỗi trả về object lỗi Lua
if type(b) == 'table' and b.err then
    return redis.error_reply('second GET failed: ' .. b.err)
end
return a
```

`redis.pcall` **không** giúp rollback; nó chỉ giúp nhận diện và xử lý một lỗi Redis mà không lập tức dừng Lua script. Khi một command đã ghi thành công rồi command sau lỗi, việc tiếp tục hay return error phải được thiết kế rõ.

## 5. Ví dụ chuẩn: trừ quota nguyên tử với điều kiện đủ

Bài toán: Mỗi user có số lượt sử dụng còn lại. Request tiêu thụ `amount` chỉ được chấp nhận nếu số dư quota lớn hơn hoặc bằng amount.

**Hợp đồng:**

- `KEYS[1]`: Redis String chứa số dư quota dưới dạng số nguyên không âm.
- `ARGV[1]`: amount, số nguyên dương có giới hạn.
- Trả `-1` nếu thiếu quota.
- Trả quota **còn lại** nếu thành công.
- Nếu key thiếu, sai kiểu hoặc amount không hợp lệ, trả error, **không ghi**.

Script:

```lua
-- consume_quota.lua (nội dung minh họa, không yêu cầu tạo file riêng)
local key = KEYS[1]
local amount = tonumber(ARGV[1])

-- Giới hạn amount để minh họa an toàn trong Lua numeric range.
if not amount or amount < 1 or amount > 1000000
   or amount % 1 ~= 0 then
    return redis.error_reply('ERR invalid amount')
end

-- Kiểm tra kiểu và dữ liệu trước thao tác ghi.
local keyType = redis.call('TYPE', key).ok
if keyType ~= 'string' then
    return redis.error_reply('ERR quota key must be string')
end

local raw = redis.call('GET', key)
local current = tonumber(raw)
if not current or current < 0 or current % 1 ~= 0
   or current > 1000000000 then
    return redis.error_reply('ERR invalid quota state')
end

if current < amount then
    return -1
end

local remaining = current - amount
redis.call('SET', key, tostring(remaining), 'KEEPTTL')
return remaining
```

**Ghi chú:** script yêu cầu key tồn tại và TYPE string; đây là chính sách **fail closed**, không tự giả định key vắng mặt có quota 0. `SET ... KEEPTTL` giữ TTL cũ nếu có; khi muốn key tồn tại vĩnh viễn hoặc có TTL cụ thể, phải định nghĩa trong domain thay vì vô tình xóa TTL.

### 5.1. Đường thực thi

```text
quota:alice = "2"
request A amount=2
request B amount=1

A bắt đầu script:
  read 2 -> 2 >= 2 -> set 0 -> return 0
B chạy sau:
  read 0 -> 0 < 1 -> return -1

Không có trường hợp cả hai cùng đọc giá trị 2 ở giữa lệnh script của A.
```

Nếu B chạy trước, B có thể tiêu thụ 1, A sau đó thiếu 2 và thất bại. **Thứ tự xử lý** quyết định request nào thành công, nhưng tổng quota không bị sử dụng vượt giới hạn nếu mọi write đi qua cùng contract.

### 5.2. Chạy một bản demo trực tiếp

Để không phải tạo thêm file, có thể dùng một Lua script ngắn hơn trên key lab:

```bash
redis-cli SET lab:lua:quota:alice 2
redis-cli EVAL "local n=tonumber(redis.call('GET',KEYS[1]));local a=tonumber(ARGV[1]);if not n or not a or a<1 or n<a then return -1 end;return redis.call('DECRBY',KEYS[1],a)" 1 lab:lua:quota:alice 2
redis-cli GET lab:lua:quota:alice
redis-cli EVAL "local n=tonumber(redis.call('GET',KEYS[1]));local a=tonumber(ARGV[1]);if not n or not a or a<1 or n<a then return -1 end;return redis.call('DECRBY',KEYS[1],a)" 1 lab:lua:quota:alice 1
```

Kết quả logic: lần trừ 2 trả 0, GET là `"0"`, lần trừ 1 trả `-1`. Đây là **demo rút gọn**: không validate đầy đủ kiểu và miền amount, không đặt TTL; production nên dùng hợp đồng rõ như script ở phần 5 và kiểm soát idempotency.

### 5.3. Lưu ý miền số của Lua

Lua runtime của Redis có ngữ nghĩa số cần được kiểm tra theo phiên bản. Trong thiết kế Lua phổ biến, `tonumber` và tính toán số lớn có thể bị giới hạn bởi độ chính xác số thực/giới hạn integer. Với các bộ đếm 64-bit vượt miền biểu diễn chính xác, **không chuyển tất cả thành Lua number rồi tính tùy tiện**. Ưu tiên các lệnh integer của Redis như `INCRBY`/`DECRBY` kèm validation phù hợp hoặc đặt phép kiểm tra ở kho dữ liệu chuyên dụng; nếu cần giữ số nguyên rất lớn, kiểm tra toàn bộ đường chuyển đổi.

## 6. Ví dụ chống race khi giải phóng distributed lock

Lệnh `DEL key` không kiểm tra ai đang sở hữu lock. Nếu worker A hết hạn lock rồi worker B lấy lock mới, việc A gọi `DEL` muộn có thể xóa lock của B.

Quy trình lấy lock thường bắt đầu bằng:

```redis
SET lab:lua:lock:job-42 token-A NX PX 30000
```

Lệnh `SET NX PX` nguyên tử: chỉ đặt lock nếu chưa tồn tại và gắn TTL 30 giây trong cùng command. Mỗi lần cấp lock cần một token **khó đoán và duy nhất**.

### 6.1. Xóa chỉ khi token khớp

```lua
-- KEYS[1]: lock key
-- ARGV[1]: token của chủ sở hữu hiện tại
local current = redis.call('GET', KEYS[1])
if current == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Demo:

```bash
redis-cli SET lab:lua:lock:job-42 token-B PX 30000
redis-cli EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lab:lua:lock:job-42 token-A
redis-cli GET lab:lua:lock:job-42
redis-cli EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lab:lua:lock:job-42 token-B
```

Kết quả: token-A không xóa được lock của token-B; token-B xóa được nếu lock còn tồn tại. Đây là mẫu phổ biến của compare-and-delete nguyên tử.

**Giới hạn quan trọng:** TTL lock chỉ là lease. Khi một worker giữ lock quá lâu, lock hết hạn rồi worker khác có thể nhận lease mới. Script xóa đúng token **không ngăn stale worker A ghi vào database bên ngoài** sau khi lease hết hạn. Các thao tác có rủi ro phải xem xét fencing token, version/conditional update và hệ thống có bảo đảm phù hợp. Ngoài ra, Redis phiên bản mới có thể bổ sung lệnh điều kiện giúp tránh Lua trong một số trường hợp; luôn ưu tiên lệnh core nếu đáp ứng yêu cầu.

## 7. Script lỗi sau khi ghi: tính nguyên tử không có rollback

Đây là hiểu lầm quan trọng nhất khi học Lua trong Redis: một script gồm nhiều thao tác được **chạy không bị xen giữa**, nhưng nếu một thao tác sau bị lỗi thì những thao tác ghi thành công trước đó **vẫn có thể đã thay đổi dữ liệu**.

### 7.1. Thí nghiệm an toàn trên key lab

```bash
redis-cli DEL lab:lua:partial
redis-cli EVAL "redis.call('SET',KEYS[1],'updated');return redis.call('LPUSH',KEYS[1],'oops')" 1 lab:lua:partial
redis-cli TYPE lab:lua:partial
redis-cli GET lab:lua:partial
```

Kết quả dự kiến:

1. `SET` đầu tiên tạo String có giá trị `updated`.
2. `LPUSH` trên **chính key String đó** báo `WRONGTYPE`.
3. Script trả lỗi ra client; **không hủy SET trước đó**.
4. `TYPE` vẫn là `string` và `GET` vẫn là `updated`.

**Đừng dùng response ERROR để suy ra “không ghi gì xảy ra”.** Điều này có hậu quả đặc biệt lớn nếu client retry toàn bộ script sau lỗi mạng hoặc lỗi runtime.

### 7.2. Vì sao nên validate trước khi ghi?

**Thứ tự không an toàn:**

```lua
redis.call('INCR', KEYS[1])      -- Đã ghi
local x = tonumber(ARGV[1])
if not x then
    return redis.error_reply('invalid input')
end
-- Client nhìn thấy lỗi nhưng counter đã tăng.
```

**Thứ tự tốt hơn:**

```lua
local increment = tonumber(ARGV[1])
if not increment or increment < 1 or increment % 1 ~= 0 then
    return redis.error_reply('invalid increment')
end
local keyType = redis.call('TYPE', KEYS[1]).ok
if keyType ~= 'none' and keyType ~= 'string' then
    return redis.error_reply('invalid counter type')
end
return redis.call('INCRBY', KEYS[1], increment)
```

Với những thao tác có thể thất bại sau validation (out-of-memory, overflow, schema race với dữ liệu bên ngoài Redis, lỗi runtime của lệnh sau), vẫn cần thiết kế code sao cho **mọi lỗi dự kiến được phát hiện trước lần ghi đầu tiên**, sau đó chỉ sử dụng các lệnh có miền giá trị đã kiểm chứng.

### 7.3. Một script có nhiều thao tác không nhất thiết “all-or-nothing”

```text
Script:
  validate A
  WRITE A
  validate B -> ERROR

Kết quả:
  A có thể đã ghi; B chưa ghi.
  Client nhận lỗi.

Điều đúng: không có command client khác chen vào giữa.
Điều sai: giả định Redis tự rollback A.
```

Khi quy tắc nghiệp vụ thực sự yêu cầu mọi field cùng thành công, **chuẩn bị và kiểm tra trước toàn bộ input/schema/invariant**, rồi mới thực hiện các writes. Nếu cần rollback/constraint phức tạp xuyên nhiều hệ thống, dùng database giao dịch hoặc một workflow bù trừ với source of truth.

### 7.4. redis.pcall không làm giao dịch “an toàn hơn” về rollback

```lua
redis.call('SET', KEYS[1], 'ok')
local response = redis.pcall('LPUSH', KEYS[1], 'x')
if type(response) == 'table' and response.err then
    -- Việc return error không đảo ngược SET trước đó.
    return redis.error_reply('WRONGTYPE after first write')
end
return response
```

`redis.pcall` có ích để xử lý lỗi có dự kiến, nhưng không thay đổi ngữ nghĩa atomic execution và không phục hồi trạng thái cũ. Trường hợp cần dừng, hãy dừng **trước write** thay vì tự tin rằng `pcall` sẽ undo.

## 8. Script chặn máy chủ: vì sao atomicity có giá thành?

Redis phục vụ các lệnh trên một primary theo lịch thực thi tuần tự đối với dữ liệu do primary đó quản lý. Khi một script/function chạy, các lệnh Redis bên ngoài **không xen vào giữa**.

Điều này cho tính nguyên tử, nhưng nếu script mất 500 ms để quét/duyệt, các yêu cầu khác trên cùng server có thể phải **đợi**. Redis có thể sử dụng I/O threads cho đọc/ghi mạng tùy phiên bản/cấu hình, nhưng không có nghĩa Lua được chạy song song theo từng key để tránh block.

```text
Thời gian trên cùng Redis primary:
     0 ms           30 ms                            530 ms
       |             |                                 |
       v             v                                 v
  GET rất nhanh     EVAL chạy vòng lặp 500 ms       EVAL hoàn tất
                        |                              |
                        +--- INCR của client B xếp hàng-+
                        +--- PING của client C chờ -----+
                        +--- GET của client D chờ ------+

Atomicity của EVAL => không ai đọc được trạng thái giữa các bước.
Đánh đổi => các lệnh độc lập cũng phải đợi đến khi script nhường quyền.
```

### 8.1. Chặn *server/shard*, không tự động toàn bộ Cluster

Khi một script chạy lâu trên primary sở hữu các key được truy cập, server/primary đó bị ảnh hưởng. Các primary khác trong Cluster có thể vẫn xử lý request của chúng. Tuy nhiên, ứng dụng có thể thấy tác động trên toàn cụm do:

- Client phải chờ key nóng tại primary đang bận.
- Retry/timeout làm tăng QPS đột biến.
- Một lệnh quản trị/phân tán phụ thuộc node chậm.
- Replication lag hoặc failover khiến yêu cầu mất thời gian hơn.

Không nói tuyệt đối “EVAL khóa toàn bộ Redis Cluster”. Đơn vị ảnh hưởng chính là **Redis server đang thực thi script**.

### 8.2. Những pattern rất dễ chặn

| Pattern trong Lua | Nguy cơ | Cách thay thế |
|---|---|---|
| `for i=1,100000000 do ... end` | CPU loop chạy lâu | Giới hạn N, xử lý theo batch ngoài script |
| `KEYS *` trong script | Quét keyspace, có thể tốn nhiều CPU/memory | Dùng danh sách key cụ thể, lưu index, SCAN ngoài script |
| `SMEMBERS` của Set rất lớn | Trả toàn bộ members cho Lua và giữ memory | `SCARD`, `SISMEMBER` hoặc batch theo cursor ngoài script |
| `HGETALL` của Hash lớn | Duyệt toàn bộ field | `HGET`/`HMGET` các field cần thiết |
| `ZRANGE 0 -1` trên ZSet lớn | Đọc toàn bộ ZSet | Giới hạn phạm vi/count ở mức nhỏ |
| Duyệt từng member và nhiều `redis.call` | Tổng chi phí O(N) hoặc hơn | Dùng lệnh Redis sẵn có hoặc chia workload |
| Sinh/ghép chuỗi kết quả rất lớn | CPU/GC/memory network lớn | Chỉ trả trạng thái/kết quả nhỏ |
| Xử lý JSON hoặc dữ liệu binary cực lớn | Sao chép/parse payload, tốn CPU | Chuyển xử lý nặng ra worker/app |

**Không phải dùng `SCAN` trong Lua là “không chặn”**. SCAN chỉ giúp một lệnh quét từng phần, nhưng nếu script gọi SCAN liên tiếp trong một vòng lặp cho đến khi quét hết dữ liệu, **toàn bộ script vẫn chạy liên tục** và client khác phải đợi.

### 8.3. Chi phí thuật toán phải đo trên dữ liệu xấu nhất

Nếu một script:

```text
for each of K users:
    HGET profile:user
    ZADD leaderboard
```

thì chi phí tỷ lệ với K, thậm chí tăng theo log kích thước ZSet. Với K=3 có thể rất nhanh; với K=100.000 có thể gây sự cố. Tham số K nhận từ API phải có cận **ở gateway/app và trong script**, không chỉ ở UI.

Một script phù hợp với yêu cầu online thường xử lý số lượng nhỏ các key và commands, chi phí dự đoán được, trả kết quả gọn. Tác vụ nặng như backfill, xóa hàng triệu member, rebuild index hoặc tính report nên chia batch bên ngoài Redis Lua.

## 9. lua-time-limit và trạng thái BUSY

Redis có cấu hình `lua-time-limit`, đo theo **mili-giây**; giá trị mặc định thường là **5.000 ms** (5 giây) ở các bản Redis thông dụng.

**Điểm then chốt:** vượt ngưỡng này **không tự động kết thúc script** và không rollback các write. Redis có thể ghi log về script quá lâu và bắt đầu trả lỗi `BUSY` cho các command thông thường, đồng thời cho phép một số lệnh xử lý sự cố.

```text
EVAL bắt đầu
   |
   |  0..lua-time-limit ms: script chạy, các lệnh khác chờ
   v
Vượt ngưỡng
   |
   +--> Redis chuyển sang xử lý yêu cầu quản trị giới hạn
   |       để client có thể SCRIPT KILL / FUNCTION KILL
   |
   +--> Các command khác có thể nhận BUSY
   |
   +--> Script tiếp tục chạy nếu chưa bị kill hoặc tự kết thúc
```

### 9.1. Tại sao tăng lua-time-limit không phải cách tối ưu?

Đổi từ 5 giây lên 30 giây có thể làm server **chờ lâu hơn trước khi cho phép can thiệp** vào một script treo. Nó không làm script nhanh hơn và không tạo concurrency. Chỉ thay đổi cấu hình này sau khi hiểu rõ tác động và cơ chế giám sát, không dùng như biện pháp che giấu vòng lặp không giới hạn.

Một service có timeout HTTP 1 giây sẽ không được cứu bởi việc Redis Lua được phép chạy 30 giây. Client có thể bỏ cuộc trong khi server vẫn xử lý script; khi client retry, hậu quả có thể còn tệ hơn.

### 9.2. SCRIPT KILL và FUNCTION KILL

Lệnh thường dùng để xử lý:

```text
SCRIPT KILL
FUNCTION KILL
```

Chúng có thể dừng một script/function **đang chạy** nếu script/function **chưa thực hiện write**. Đây là biện pháp ngăn tạo trạng thái ghi dở dang bằng cách kill tùy tiện.

Nếu script **đã ghi dữ liệu**, Redis thường **từ chối kill bằng lệnh thông thường**; một lựa chọn khẩn cấp của quản trị là `SHUTDOWN NOSAVE` để dừng Redis mà không tạo snapshot mới, nhưng điều này rất nguy hiểm: có thể làm mất write, gián đoạn service, ảnh hưởng replication/failover và không được xem như thao tác thường lệ.

**Không chạy** `SHUTDOWN NOSAVE` trong lab chung hoặc production khi không có quy trình incident và quyền quản trị thích hợp. Không thiết kế script với ý nghĩ “nếu lỗi thì kill để rollback”.

### 9.3. SCRIPT KILL không phải hủy giao dịch đã thành công

Nếu script đã chạy xong và trả response, `SCRIPT KILL` không có gì để hủy. Nếu nó còn chạy nhưng đã ghi, việc kill bị giới hạn. Nếu nó chưa ghi mà bị kill, script không có write của chính nó để rollback; đây là khác biệt quan trọng giữa **script chưa ghi** và **script đã ghi**.

### 9.4. Hạn chế thử nghiệm nguy hiểm

Không tạo một vòng lặp vô hạn:

```lua
-- KHÔNG CHẠY:
while true do
end
```

trên Redis dùng chung chỉ để quan sát BUSY. Một script loại này có thể làm gián đoạn API và cần can thiệp quản trị. Bài thực hành nên **mô phỏng bằng sơ đồ/timeline** hoặc chạy thử vòng lặp nhỏ với cận nghiêm ngặt trên server lab riêng, dưới sự giám sát.

## 10. Thiết kế “bounded work”: công việc hữu hạn, kiểm soát được

Một script online an toàn cần có:

- Số key trong `KEYS` có giới hạn.
- Số lượng phần tử đọc/ghi có giới hạn.
- Không có vòng lặp phụ thuộc trực tiếp toàn bộ cardinality key.
- Không có input được phép nhân lên thành CPU/RAM vô hạn.
- Không trả payload quá lớn.
- Có trường hợp lỗi hợp lệ trước khi write.
- Có lựa chọn phục hồi nếu client timeout sau khi server đã thực thi.

### 10.1. Giới hạn batch trong script

Ví dụ cho một batch nhỏ cố định các Hash fields:

```lua
-- KEYS[1] = Hash chứa counter cho một đối tượng
-- ARGV[1] = số field được cập nhật
-- Sau đó: [field1, increment1, field2, increment2, ...]
local n = tonumber(ARGV[1])
if not n or n % 1 ~= 0 or n < 1 or n > 20 then
    return redis.error_reply('ERR batch size must be 1..20')
end
if #ARGV ~= 1 + 2 * n then
    return redis.error_reply('ERR argument count mismatch')
end

local keyType = redis.call('TYPE', KEYS[1]).ok
if keyType ~= 'none' and keyType ~= 'hash' then
    return redis.error_reply('ERR expected hash')
end

local fields = {}
local increments = {}
for i = 1, n do
    local field = ARGV[2 * i]
    local amount = tonumber(ARGV[2 * i + 1])
    if not field or field == '' or not amount
       or amount % 1 ~= 0 or amount < 0 or amount > 100 then
        return redis.error_reply('ERR invalid batch item')
    end
    fields[i] = field
    increments[i] = amount
end

-- Kiểm tra miền trước khi ghi: ví dụ đơn giản chỉ nhận dữ liệu nhỏ.
for i = 1, n do
    local old = tonumber(redis.call('HGET', KEYS[1], fields[i]) or '0')
    if not old or old < 0 or old > 1000000 then
        return redis.error_reply('ERR invalid counter state')
    end
end

local results = {}
for i = 1, n do
    results[i] = redis.call('HINCRBY', KEYS[1], fields[i], increments[i])
end
return results
```

**Đây là ví dụ minh họa giới hạn công việc, không phải mã production hoàn chỉnh.** Nếu cùng một field xuất hiện hai lần trong batch, có thể cộng nhiều lần; nếu cần cận tổng, validate tổng increment theo field trước khi ghi. Còn phải kiểm soát upper bound 64-bit, integer precision và retry. Ưu điểm của ví dụ là `n ≤ 20` và các vòng lặp có **cận rõ ràng**.

### 10.2. Dùng lệnh Redis đơn khi giải được bài toán

| Nhu cầu | Lệnh đơn có thể thay Lua |
|---|---|
| Tăng số nguyên | `INCR`, `INCRBY`, `HINCRBY` |
| Ghi nếu chưa tồn tại kèm TTL | `SET key val NX EX seconds` hoặc `PX millis` |
| Thêm member nếu chưa có | `SADD` trả số member thực sự thêm |
| Đổi score một member | `ZINCRBY` |
| Đọc nhiều field Hash | `HMGET` |
| Ghi nhiều field Hash | `HSET key field value ...` |
| Set TTL một key | `EXPIRE` hoặc `PEXPIRE` |

Lua phù hợp khi **kết hợp điều kiện và cập nhật** không thể diễn đạt đúng bằng một lệnh core. Nhiều script không cần thiết chỉ tăng cost triển khai và tạo khó khăn khi vận hành.

## 11. CPU time, network round-trip và latency tổng

Một script thường tiết kiệm số round-trip so với client gửi từng lệnh:

```text
Không Lua (app):
  RTT GET + app logic + RTT HSET + RTT EXPIRE ...

Có Lua:
  RTT EVAL + nhiều redis.call trong server + trả kết quả
```

Nhưng:

\[
\text{endToEndLatency}
\approx\text{networkRTT}
+\text{queueWait}
+\text{scriptCPU}
+\text{serialization}
+\text{clientProcessing}
\]

Script dài có thể giảm RTT của **request đang chạy**, nhưng tăng `queueWait` của hàng trăm request khác. Do đó tối ưu hóa phải nhìn **p95/p99 toàn service**, không chỉ thời gian của một EVAL.

### 11.1. Ví dụ đánh đổi

| Phương án | RTT | CPU/server work | Hệ quả |
|---|---:|---|---|
| 3 lệnh riêng | 3 nếu tuần tự | Mỗi lệnh nhỏ | Có race nếu cần điều kiện liên lệnh |
| 3 lệnh qua pipeline | Có thể 1 RTT gửi/nhận | Mỗi lệnh nhỏ | **Không tự là transaction** |
| `MULTI/EXEC` | Thường nhiều bước client | Các lệnh EXEC liên tiếp | Không branch theo kết quả giữa EXEC |
| `EVAL` ngắn | 1 RTT | Có thêm Lua logic nhỏ | Atomic và giảm race |
| `EVAL` 500 ms | 1 RTT | Giữ server bận 500 ms | Có thể làm queueWait lớn hơn nhiều lần |

**Không coi pipeline là atomicity.** Pipeline gửi nhiều lệnh hiệu quả hơn về mạng, nhưng giữa các lệnh server vẫn có thể xử lý command khác, trừ khi dùng cơ chế transaction/script phù hợp.

### 11.2. Chi phí không chỉ Redis server

Java client còn phải:

- Encode/decode `KEYS`/`ARGV`, dữ liệu UTF-8/binary.
- Parse kết quả Lua thành Long/String/List/null đúng kiểu.
- Giới hạn timeout, connection pooling và cancellation.
- Phát hiện `NOSCRIPT`, `BUSY`, error reply/WRONGTYPE.
- Không retry vô điều kiện khi không biết write đã diễn ra chưa.

Script thường rất nhanh khi xử lý vài key, nhưng chi phí truyền một response khổng lồ hoặc serializing hàng chục nghìn phần tử vẫn đáng kể. Hạn chế data trả về ở những field cần thiết.

## 12. EVALSHA và SCRIPT LOAD: giảm gửi source, không tăng atomicity

Có thể nạp script vào script cache:

```text
SCRIPT LOAD <script-source>  -> sha1 hex
EVALSHA <sha1> numkeys key... arg...
```

Demo trong CLI:

```bash
redis-cli SCRIPT LOAD "return redis.call('INCR',KEYS[1])"
```

Lệnh trả SHA1 của source. Dùng SHA đó cho:

```text
EVALSHA <sha-received> 1 lab:lua:counter
```

**Điều kiện:** SHA phải đúng với source, script đã được cache trên node xử lý request. `EVALSHA` chỉ tránh gửi lại source nhiều lần; không làm code chạy nhanh hơn chắc chắn ở mọi workload và không làm script không chặn.

### 12.1. NOSCRIPT khi cache trống

Sau restart, `SCRIPT FLUSH`, failover, hoặc khi script không nằm trong cache của node, `EVALSHA` có thể trả lỗi `NOSCRIPT`. Với Redis 7.4 trở lên, các script được tạo từ `EVAL`/`EVAL_RO` có thể bị loại khỏi cache theo cơ chế LRU khi tích lũy nhiều script.

Chiến lược Java client:

1. Biết source theo version của ứng dụng.
2. Thử `EVALSHA`.
3. Chỉ khi nhận **NOSCRIPT**, có thể gửi `EVAL` cùng source đã kiểm soát (hoặc `SCRIPT LOAD` rồi retry EVALSHA).
4. Không dùng fallback này cho mọi loại error.
5. Với tác vụ không idempotent, **không retry mù** sau timeout; `NOSCRIPT` là trường hợp server xác nhận script chưa chạy từ lệnh đó, còn timeout là trạng thái không rõ.

### 12.2. Không dựng source Lua mới cho từng request

**Không nên:**

```text
EVAL "return redis.call('INCRBY', 'counter', 1)" 0
EVAL "return redis.call('INCRBY', 'counter', 2)" 0
EVAL "return redis.call('INCRBY', 'counter', 3)" 0
```

Mỗi biến thể source có SHA khác nhau, có thể gây bùng cache script và vi phạm nguyên tắc khai báo key.

**Nên:** một source cố định, truyền key ở KEYS và số lượng ở ARGV:

```lua
return redis.call('INCRBY', KEYS[1], ARGV[1])
```

Mỗi request truyền những args khác nhau nhưng **source/sha giữ nguyên**.

## 13. Redis Functions: lưu logic ở server với FCALL

Redis Functions cho phép đóng gói các function vào **library** có tên, quản lý trên server. Thay vì gửi Lua source với mỗi lệnh `EVAL`, ứng dụng gọi function đã nạp qua `FCALL`.

Các lệnh chính:

```text
FUNCTION LOAD [REPLACE] <library-source>
FUNCTION LIST [WITHCODE]
FUNCTION STATS
FCALL function numkeys [key ...] [arg ...]
FCALL_RO function numkeys [key ...] [arg ...]
FUNCTION DELETE library
```

Library Lua sử dụng dòng khai báo:

```lua
#!lua name=quota_lib

redis.register_function('quota_take', function(keys, args)
    local quotaKey = keys[1]
    local amount = tonumber(args[1])
    if not quotaKey or not amount or amount < 1
       or amount > 1000000 or amount % 1 ~= 0 then
        return redis.error_reply('ERR invalid quota request')
    end
    local keyType = redis.call('TYPE', quotaKey).ok
    if keyType ~= 'string' then
        return redis.error_reply('ERR quota not initialized')
    end
    local raw = redis.call('GET', quotaKey)
    local available = tonumber(raw)
    if not available or available < 0 or available > 1000000000
       or available % 1 ~= 0 then
        return redis.error_reply('ERR invalid quota')
    end
    if available < amount then
        return -1
    end
    return redis.call('DECRBY', quotaKey, amount)
end)
```

Đây là toàn bộ **nội dung library source**, dùng khi `FUNCTION LOAD`. Sau khi thư viện được nạp thành công, ứng dụng gọi:

```text
FCALL quota_take 1 quota:{user42} 1
```

Trong Redis Functions, callback nhận `keys` và `args`, không sử dụng cặp global `KEYS`/`ARGV` như trong EVAL. Các tham số lệnh vẫn theo thứ tự: **tên function → numkeys → keys → args**.

### 13.1. Cách nạp, dùng và kiểm tra

Quy trình triển khai:

1. Giữ source library trong mã nguồn **ứng dụng/infra**, có version review.
2. Dùng cơ chế triển khai được kiểm soát để gọi `FUNCTION LOAD` trên Redis deployment.
3. Kiểm tra `FUNCTION LIST`, `FUNCTION STATS` và chức năng smoke test với key lab.
4. Chỉ khi đã nạp và kiểm tra, application gọi `FCALL quota_take...`.
5. Khi rollout thư viện mới, đánh giá tương thích API, rollback và thời điểm thay thế.

Không sử dụng `FUNCTION LOAD REPLACE` tùy tiện trong traffic production. Một version mới có thể thay đổi tên/signature/logic mà Java service cũ vẫn gọi, tạo lỗi hoặc thay đổi kết quả nghiệp vụ. Nên có lịch triển khai và hợp đồng phiên bản.

### 13.2. Function lifecycle khác EVALSHA script cache

| Thuộc tính | EVAL/EVALSHA | Redis Functions |
|---|---|---|
| Code được gửi | EVAL gửi source; EVALSHA dùng SHA cache | Nạp library rồi gọi tên function |
| Triển khai | Có thể theo ứng dụng | Quản lý code trên server |
| Bền vững qua restart | Script cache không nên giả định bền | Functions được lưu cùng cơ chế persistence/replication Redis |
| Khi thiếu code | EVALSHA trả NOSCRIPT | FCALL báo không có function |
| Thay đổi code | Source/SHA mới | FUNCTION LOAD REPLACE hoặc library/version mới |
| Nguyên tử khi chạy | Có | Có |
| Chi phí chặn server khi loop dài | Có | **Cũng có** |

Functions được xem như một phần trạng thái database và được Redis lưu/replicate theo cơ chế tương ứng, **không có nghĩa** mọi update đều được fsync đồng bộ hoặc không thể mất khi failover. Vẫn cần RPO/RTO, backup và kế hoạch khôi phục.

### 13.3. FCALL_RO cho function chỉ đọc

Có thể đăng ký callback với flag `no-writes` rồi gọi `FCALL_RO`:

```lua
#!lua name=quota_read_lib

redis.register_function{
    function_name = 'quota_get',
    callback = function(keys, args)
        return redis.call('GET', keys[1])
    end,
    flags = {'no-writes'}
}
```

Sau khi nạp:

```text
FCALL_RO quota_get 1 quota:{user42}
```

**Không cố gọi function có ghi bằng FCALL_RO**. Function có flag `no-writes` bị ràng buộc không được thực hiện các command ghi. Redis có thêm các cờ và quy tắc cho môi trường replica, OOM và scripts; cần đọc tài liệu theo phiên bản trước khi đăng ký những flags đặc biệt.

### 13.4. Đừng biến Function thành job scheduler

Thư viện function rất tiện tái sử dụng code giữa nhiều service, nhưng không phù hợp để chứa vòng lặp xử lý toàn bộ 1 triệu user. Việc function đã được nạp vào Redis **không tạo ra một background worker** chạy đồng thời và nhường quyền tự động cho những command khác.

Nếu cần xử lý batch lớn, hãy làm ngoài Redis bằng một worker Java xử lý theo từng lô, dùng Streams/queue, checkpoint, retry có idempotency rồi gọi một function ngắn cho mỗi đơn vị nghiệp vụ.

## 14. Idempotency: atomic không đồng nghĩa “chỉ thực thi một lần”

Giả sử application gửi:

```text
EVAL consume_quota 1 quota:{alice} 1
```

Redis xử lý thành công và trừ 1, nhưng kết nối đứt trước khi response đến Java. Java chỉ thấy **timeout**. Nếu retry mù, quota có thể bị trừ tiếp.

```text
Java                           Redis
  |--- request id=R1 ---------->|
  |                             | tiêu thụ quota: 3 -> 2
  X (mất kết nối)               | trả response nhưng response bị mất
  |                             |
  |--- retry id=R1 ------------>|
  |                             | tiêu thụ quota: 2 -> 1
  |<------- thành công ----------|

Một request nghiệp vụ R1 đã tác động hai lần.
```

### 14.1. Gộp check request ID với cập nhật trong cùng script

Mô hình gồm:

- `KEYS[1]`: quota.
- `KEYS[2]`: một key dedup cho request ID.
- `ARGV[1]`: amount.
- `ARGV[2]`: TTL của marker (mili-giây).

```lua
-- Chỉ để học; production cần cận dữ liệu và error policy riêng.
local quotaKey = KEYS[1]
local requestKey = KEYS[2]
local amount = tonumber(ARGV[1])
local markerTtlMs = tonumber(ARGV[2])

if not amount or amount < 1 or amount > 1000
   or amount % 1 ~= 0 then
    return redis.error_reply('ERR invalid amount')
end
if not markerTtlMs or markerTtlMs < 1000
   or markerTtlMs > 86400000 or markerTtlMs % 1 ~= 0 then
    return redis.error_reply('ERR invalid marker TTL')
end

local markerType = redis.call('TYPE', requestKey).ok
if markerType ~= 'none' and markerType ~= 'string' then
    return redis.error_reply('ERR invalid marker type')
end
if markerType == 'string' then
    -- Quy ước marker lưu kết quả quota ở lần xử lý đầu.
    return {0, tonumber(redis.call('GET', requestKey))}
end

if redis.call('TYPE', quotaKey).ok ~= 'string' then
    return redis.error_reply('ERR quota not initialized')
end
local available = tonumber(redis.call('GET', quotaKey))
if not available or available < 0 or available > 1000000
   or available % 1 ~= 0 then
    return redis.error_reply('ERR invalid quota state')
end
if available < amount then
    -- Tùy domain, có thể lưu marker cho lần bị từ chối để retry
    -- trả kết quả không thay đổi, hoặc cho phép đánh giá lại.
    return {-1, available}
end

local remaining = redis.call('DECRBY', quotaKey, amount)
redis.call('SET', requestKey, tostring(remaining), 'PX', markerTtlMs)
return {1, remaining}
```

Quy ước phản hồi:

| Mã | Ý nghĩa |
|---|---|
| `1` | Request mới đã tiêu thụ quota; phần tử thứ hai là số dư mới |
| `0` | Request đã được xử lý trước đó; trả lại kết quả đã ghi trong marker |
| `-1` | Quota không đủ; từ chối, không trừ |

**Cảnh báo cần đọc kỹ:**

1. Đây là minh họa cách kiểm tra dedup và quota **không bị client khác xen lệnh**.
2. Nếu `DECRBY` thành công nhưng `SET requestKey` sau đó lỗi (ví dụ OOM), script **không rollback quota**. Thiết kế yêu cầu độ tin cậy cao cần bảo đảm tài nguyên, kiểm tra lỗi và dùng nguồn transaction/idempotency chính đáng tin cậy.
3. Marker TTL 24 giờ có nghĩa retry sau thời hạn đó **không còn được nhận diện là trùng**. TTL phải dài hơn retry window và phù hợp SLA.
4. Script mẫu không lưu request fingerprint/payload để phát hiện cùng ID nhưng amount khác nhau. Production phải kiểm tra payload và policy reuse ID.
5. Trường hợp quota không đủ **không được ghi marker** trong ví dụ; retry sau khi quota nạp thêm có thể thành công. Đây là chính sách domain cần xác định.
6. Trong Redis Cluster, quotaKey và requestKey phải **cùng hash slot**.

### 14.2. Ví dụ naming cùng slot

```text
quota:{alice}
quota-request:{alice}:R1
quota-request:{alice}:R2
```

Cả ba key có hash tag `{alice}`, nên thuộc cùng slot. Tuy nhiên, nếu user có QPS cực lớn, toàn bộ hoạt động của user dồn về một slot; phải đánh giá contention, giới hạn request rate và cấu trúc dữ liệu dedup.

### 14.3. Nếu Redis không phải nguồn truth

Khi quota/tiền nằm ở database chính, không nên giả định script trên Redis có thể đảm bảo **exactly-once end-to-end** với database. Trạng thái có thể:

```text
Redis cập nhật xong, database chưa commit
hoặc
Database commit xong, Redis chưa cập nhật
```

Hướng bền vững hơn là idempotency key/unique constraint ở database, outbox để cập nhật Redis và reconciliation/replay có kiểm soát. Redis script vẫn hữu ích làm lớp tăng tốc atomic cho một shard, nhưng không thay transaction xuyên hệ thống.

## 15. Redis Cluster: key routing và atomicity có giới hạn

Một Redis script/function được thực thi trên **một server**. Trong Redis Cluster:

- Các key được truyền qua `KEYS` phải hợp lệ theo routing/slot.
- Các key mà lệnh bên trong truy cập cần tuân thủ giới hạn **cùng hash slot** của thao tác liên quan.
- Không được dùng `ARGV` chứa tên key giấu để vượt giới hạn định tuyến.
- Một script không thể tự khóa hay giao dịch nguyên tử giữa nhiều primary.

### 15.1. Khi hai key thuộc slot khác nhau

```text
quota:user:alice
request:operation:R1
```

Hai key này **có thể** rơi vào hai slot khác nhau. Nếu chạy script cập nhật cả hai, Redis Cluster có thể trả lỗi `CROSSSLOT` hoặc lỗi truy cập không hợp lệ theo giới hạn script. Không sửa bằng cách catch rồi tiếp tục ghi một key: đó sẽ làm hỏng tính nhất quán domain.

### 15.2. Khi dùng hash tag

```text
quota:{alice}
request:{alice}:R1
```

Tag `{alice}` giúp cùng slot. Nhưng:

- Nếu một worker phải đồng thời cập nhật quota của Alice và Bob, hai tag khác nhau vẫn không giao dịch nguyên tử bằng một script trên Cluster.
- Không dùng tag `{global}` cho mọi key vì dễ tạo hot shard.
- Ranh giới atomicity nên thiết kế theo entity/account/order sao cho những key cần bảo đảm cùng biến đổi nằm cùng slot mà không dồn quá tải.

### 15.3. Quản lý functions/scripts trên Cluster

Script cache và function library phải sẵn sàng ở những node có thể xử lý các key được định tuyến. Khi deployment có nhiều primary, **không suy luận** từ việc load thành công trên một node rằng mọi primary khác đều đã có cùng source/function theo đúng version.

Giải pháp triển khai cần xét orchestration, failover, resharding, client routing, replication và script/function distribution theo kiến trúc của Redis deployment. Kiểm tra thực tế bằng smoke test trên các slot đại diện.

## 16. Replication, persistence và tính nguyên tử nhìn từ failover

Giả sử script tiêu thụ quota đã trả thành công cho Java. Những câu hỏi còn lại:

1. Write đã được ghi vào AOF và fsync chưa?
2. Replica đã nhận các write chưa?
3. Nếu primary gặp sự cố ngay sau response, client kết nối primary mới có nhìn thấy write không?
4. Nếu request chưa nhận response, có cách biết script đã thực thi một phần/toàn phần không?

**Atomicity của script không trả lời được các câu hỏi này.**

### 16.1. Effects replication và các phiên bản Redis

Redis hiện đại (đặc biệt Redis 7.0+) sử dụng cơ chế replication cho **effects của script**: các thao tác ghi được thực hiện được biểu diễn phù hợp để replicate/AOF. Dù triển khai nội bộ thay đổi theo phiên bản, ý nghĩa nghiệp vụ vẫn là:

- Script được thực thi liền mạch trên primary.
- Replica/AOF/failover có cơ chế và độ trễ riêng.
- Server trả kết quả thành công **không tự nghĩa tất cả replicas đã bền vững nhận dữ liệu**.
- Những write đã thực hiện trước khi script lỗi có thể là trạng thái đã tồn tại, không tự rollback.

Không dùng các hàm Lua ngẫu nhiên, thời gian hệ thống hoặc nội dung không xác định để tạo logic nghiệp vụ thiếu quy tắc. Nếu cần timestamp, cân nhắc truyền timestamp có tính xác thực qua ARGV hoặc dùng lệnh TIME trong thiết kế kiểm soát bởi phiên bản; dù chọn cách nào vẫn phải xử lý retry và đồng bộ event-time.

### 16.2. WAIT/WAITAOF có phải transaction?

Redis có thể cung cấp các cơ chế chờ replication/persistence như `WAIT`/`WAITAOF` tùy phiên bản và kiến trúc. Chúng là **công cụ tăng bảo đảm đã được sao chép/ghi**, không tạo một giao dịch ACID xuyên Redis–database và không giải quyết duplicate request sau timeout.

Không dùng những lệnh chờ/blocking bên trong script khi server hạn chế loại command đó; nếu cần chờ replication/đĩa, thiết kế **ở luồng client** sau write với timeout/SLO rõ ràng và xem kỹ tài liệu phiên bản.

### 16.3. RPO/RTO và nguồn dữ liệu chính

| Dữ liệu | Gợi ý kiến trúc |
|---|---|
| Counter cache có thể tái tạo | Redis atomic script + AOF/RDB theo yêu cầu |
| View count thống kê không tuyệt đối | Redis counter/script, reconciliation theo batch |
| Quota dịch vụ cần chính xác theo hợp đồng | DB ledger/transaction hoặc giao thức phân tán được thiết kế, Redis tăng tốc |
| Tiền/tồn kho phải đối soát | Database transaction/unique constraint là nguồn truth |
| Lock/lease trong môi trường phân tán | Token, TTL, fencing/conditional updates khi cần |

**Không được coi “Lua là nguyên tử” là cam kết dữ liệu không mất qua mọi failover hoặc request không lặp lại.**

## 17. Security: script không phải nơi bỏ qua ACL và validation

Lua code được thực thi trên Redis server và có thể gọi nhiều Redis commands. Đây là code có quyền cao trong đường dữ liệu và phải được quản trị nghiêm túc:

1. Không nhận **script source** trực tiếp từ HTTP request/user.
2. Không nhận **Redis key name** tùy tiện nếu app có namespace/tenant riêng.
3. Validate `ARGV`, kiểu dữ liệu và kích thước input **trước khi ghi**.
4. Không cho user truyền một giá trị `n` không có giới hạn để lặp triệu lần.
5. Áp dụng ACL/TLS và cấp quyền `EVAL`/`FCALL`, `FUNCTION LOAD` theo nguyên tắc least privilege.
6. Không log token lock, ID nhạy cảm, PII hoặc toàn bộ Redis command chứa secret.
7. Không dùng Lua để thay cơ chế authorization của tầng API/domain.
8. Kiểm soát thay đổi thư viện Functions qua code review, release, rollback.
9. Cô lập key theo tenant nếu nhiều tổ chức cùng một Redis deployment.
10. Thử nghiệm lỗi/type mismatch trong Redis lab, không gây lỗi chủ ý trên production.

### 17.1. Chống key injection và thao tác vượt quyền

Ví dụ client truyền:

```text
userId = "../../admin"
```

Nếu ứng dụng nối chuỗi trực tiếp vào key và cho phép caller tùy ý điều khiển `KEYS`, không có một kiểm soát nào tự động bảo đảm script chỉ đụng vào tài nguyên được phép. Domain service phải xác định tenant/user được xác thực và namespace key cho phép, không tin cậy một ID trần do client gửi.

### 17.2. Không dùng Lua như môi trường tính toán tổng quát

Redis Lua chạy trong một môi trường kiểm soát/sandbox theo API Redis. Nó **không** phải thay thế cho application worker có khả năng chạy I/O mạng, filesystem, ML computation hoặc batch ETL trong background. Đưa logic xử lý nặng ra ngoài Redis và chỉ giữ **điều kiện–ghi nhỏ, bắt buộc nguyên tử** trong script.

## 18. Java/Lettuce: API tối thiểu và quản lý kết quả

Lettuce hỗ trợ các lệnh `EVAL`/`EVALSHA` và có thể gọi `FCALL` khi phiên bản client và Redis phù hợp. Ví dụ dùng API Java khái niệm, không phụ thuộc một overload cụ thể:

```java
interface AtomicQuotaPort {
    // Trả số dư quota còn lại, hoặc -1 nếu không đủ.
    long consume(String quotaKey, long amount);

    // Xóa lock nếu token đang sở hữu, 1 nếu xóa được, 0 nếu không.
    long releaseLock(String lockKey, String token);
}
```

Một service:

```java
public final class LessonQuotaService {
    private final AtomicQuotaPort quota;

    public LessonQuotaService(AtomicQuotaPort quota) {
        this.quota = quota;
    }

    public boolean tryConsume(String userId, long amount) {
        if (userId == null || userId.isBlank()
                || amount < 1 || amount > 1000) {
            throw new IllegalArgumentException("invalid quota request");
        }

        // userId phải được lấy từ identity đã xác thực và encode an toàn.
        String key = "quota:{" + userId + "}";
        long remaining = quota.consume(key, amount);
        if (remaining == -1) {
            return false;
        }
        return true;
    }
}
```

**Lưu ý:** Java `String.isBlank()` cần Java 11+. Đây là domain service dùng adapter của dự án, **không phải implementation trực tiếp của Lettuce**.

### 18.1. Gọi EVAL trong Lettuce

Với `RedisCommands<String,String>`, một cách gọi thường thấy là:

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

public final class LuaCounterAdapter {
    private final RedisCommands<String, String> redis;
    private static final String SCRIPT =
            "return redis.call('INCRBY', KEYS[1], ARGV[1])";

    public LuaCounterAdapter(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    public long add(String key, long amount) {
        if (amount < 1 || amount > 1000) {
            throw new IllegalArgumentException("invalid amount");
        }
        Long value = redis.eval(
                SCRIPT,
                ScriptOutputType.INTEGER,
                new String[] {key},
                Long.toString(amount));
        if (value == null) {
            throw new IllegalStateException("unexpected null reply");
        }
        return value;
    }
}
```

Đây là ví dụ hợp lệ với một số phiên bản Lettuce có API eval tương ứng; kiểm tra chính xác dependency, generic codec và các overload trong dự án. Script đơn tăng counter ở đây có thể thay bằng `redis.incrby(key, amount)` cho đơn giản; ví dụ chỉ minh họa cách gửi KEYS và ARGV.

### 18.2. Các kiểu kết quả Redis Lua trả về

Một script có thể trả:

| Lua/Redis return | Kiểu bên client cần xử lý |
|---|---|
| Redis integer reply | `Long` hoặc kiểu numeric tương ứng |
| Simple/bulk string reply | String hoặc byte[] |
| Array reply | List hoặc aggregate theo codec |
| Nil/null | null/Optional theo API |
| Error reply | Exception/error type |

Đặc biệt:

```lua
return {1, 0, -1}
```

có thể trả một mảng số. Không dùng `ScriptOutputType.INTEGER` rồi kỳ vọng client tự gộp nó thành một Long; cần chọn output type phù hợp và kiểm tra mapping. Redis Lua và RESP2/RESP3 có quy tắc chuyển đổi riêng cho boolean, nil và các aggregate; tránh hardcode parser không tương thích.

### 18.3. Timeout không đồng nghĩa không thực thi

Một Java timeout có thể xảy ra:

- Request chưa tới Redis.
- Request đã tới nhưng script chưa chạy vì hàng đợi.
- Script đang chạy.
- Script hoàn tất, write đã thực hiện, nhưng response mất.

**Ứng dụng không thể suy chính xác tình huống chỉ từ một timeout.** Vì vậy:

```text
NOSCRIPT:
  biết script SHA thiếu -> có thể load source rồi thử lại an toàn cho request đó

Timeout/connection reset:
  trạng thái không biết -> phải dùng request ID/idempotency

BUSY:
  Redis đang có script dài -> backoff, cảnh báo, không retry storm

WRONGTYPE / invalid input:
  lỗi contract/schema -> sửa dữ liệu hoặc code, không retry vô hạn
```

Đặt timeout theo SLO và giới hạn số retry. Một client liên tục retry EVAL khi server đang BUSY có thể làm queue thêm tệ. Tách retry có kiểm soát với circuit breaker và metrics, không dùng retry mặc định cho mọi lỗi.

## 19. Chẩn đoán: script ngắn hay dài phải được đo

Không có con số thời gian chạy “an toàn cho mọi Redis”. Một script 2 ms có thể không đáng kể nếu tải thấp, nhưng nếu có hàng nghìn lượt gọi/giây lên cùng server nó vẫn gây áp lực CPU. Một script 100 ms có thể làm p99 latency hỏng ngay cả khi chỉ xảy ra thỉnh thoảng.

### 19.1. Quan sát trên Redis

```bash
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO memory
redis-cli INFO stats
redis-cli SLOWLOG GET 10
redis-cli LATENCY DOCTOR
redis-cli FUNCTION STATS
redis-cli CONFIG GET lua-time-limit
```

| Quan sát | Giúp trả lời | Giới hạn |
|---|---|---|
| `INFO commandstats` | EVAL/EVALSHA/FCALL có bị gọi nhiều không, thời gian command trung bình | Tùy bản Redis, không trực tiếp giải thích toàn bộ tail |
| `INFO cpu` | Server đang tiêu tốn CPU bao nhiêu | Không chỉ rõ script/command nào |
| `SLOWLOG` | Những command mất nhiều thời gian xử lý tại server | Không gồm tất cả thời gian network/queue |
| `LATENCY DOCTOR` | Có sự kiện latency mà Redis theo dõi không | Cần cấu hình theo dõi phù hợp |
| `FUNCTION STATS` | Trạng thái engine/function đang chạy theo phiên bản | Không thay metrics business |
| `CONFIG GET lua-time-limit` | Ngưỡng script dài | Không phải SLO của ứng dụng |
| Java tracing | p95/p99 và lỗi của từng lời gọi script | Phụ thuộc đo lường tại client |

**Không bật cấu hình tracing quá nặng trên production chỉ để debug Lua.** Lệnh `MONITOR` có thể xuất dữ liệu nhạy cảm và thêm chi phí cao; chỉ cân nhắc trong môi trường cô lập, có kiểm soát quyền và thời gian.

### 19.2. Các metric nên đưa lên dashboard

```text
redis_lua_invocation_total{script="quota_take",outcome="success"}
redis_lua_invocation_total{script="quota_take",outcome="rejected"}
redis_lua_invocation_total{script="quota_take",outcome="error"}
redis_lua_duration_seconds{script="quota_take"}     // histogram
redis_lua_busy_responses_total
redis_lua_noscript_responses_total
redis_lua_timeout_total
redis_lua_request_duplicate_total
redis_lua_input_batch_size                        // histogram
```

*Các tên metric là đề xuất ví dụ, không phải metric Redis tự xuất sẵn.* Tracing không nên gắn label `userId` hoặc `requestId` trên mỗi metric vì gây high cardinality và rò rỉ dữ liệu.

Đo đồng thời:

1. Latency Redis command `EVAL`/`FCALL`.
2. Queue wait/time-to-first-byte và round-trip tại Java.
3. p95/p99 của **các command không liên quan** chạy cùng server.
4. CPU, connected clients, network traffic, backlog và replication lag.
5. Mức contention trên key/business entity.

Một script tốt không chỉ nhanh khi chạy độc lập; nó không được làm **các lệnh bình thường** bị chậm quá SLO.

### 19.3. Thí nghiệm hiệu năng an toàn

Trên Redis **lab riêng**:

1. Tạo một script `EVAL` chỉ làm `INCR`, đo latency cơ sở.
2. Tạo một script có vòng lặp nhỏ giới hạn `n ≤ 1000`, không truy vấn keyspace lớn.
3. Tăng n theo các nấc 10, 100, 1000, nhưng **không** chạy vòng lặp vô hạn.
4. Đồng thời chạy một workload `GET`/`PING` nền để quan sát ảnh hưởng queue.
5. Ghi p95/p99 client latency, SLOWLOG, CPU.
6. Dừng khi vượt SLO đã đặt, không cố tình ép tới ngưỡng BUSY trên Redis dùng chung.

Ví dụ cú pháp với vòng lặp nhỏ để học (không đo bằng cách tự chạy hàng triệu lần):

```bash
redis-cli EVAL "local n=tonumber(ARGV[1]);if not n or n<0 or n>1000 or n%1~=0 then return redis.error_reply('invalid n') end;local x=0;for i=1,n do x=x+i end;return x" 0 10
```

Với `n=10`, script trả `55`. Đây là vòng lặp CPU hữu hạn, không ghi Redis. Nó chỉ minh họa cách cài **giới hạn nội tại**, không phải benchmark chuẩn của server.

### 19.4. Định nghĩa budget theo SLO thay vì lua-time-limit

Một API có SLO p99 50 ms thường không nên cho phép một script mất vài giây chỉ vì `lua-time-limit` mặc định là 5.000 ms. Thay vào đó:

```text
Request budget:       50 ms    (ví dụ)
Java encode/network:  10 ms
Redis queue:          10 ms
Lua/FCALL CPU:         5 ms
Response/decode:       5 ms
Phần đệm:              20 ms
```

Đây là **budget minh họa**, cần đo thật. Nếu một lệnh Lua vẫn tiêu tốn 200 ms vì cardinality lớn, hãy chuyển một phần xử lý ra worker hoặc thay bằng một lệnh Redis thích hợp.

## 20. Tình huống thiết kế: giới hạn số lượt gọi API

Ứng dụng cần giới hạn tối đa 100 request mỗi phút trên một tài khoản. Có thể dùng fixed-window counter với TTL:

```text
Key: rate:{account42}:202611290800
Window: một phút theo UTC hoặc timezone đã quy định
Limit: 100
Value: số lượt đã được chấp nhận
TTL: cửa sổ + độ trễ cho phép, không vô hạn
```

### 20.1. Script kiểm tra và tăng

```lua
-- KEYS[1] = key counter cho một time window
-- ARGV[1] = limit
-- ARGV[2] = TTL window tính theo mili-giây

local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not limit or limit < 1 or limit > 10000 or limit % 1 ~= 0 then
    return redis.error_reply('ERR invalid limit')
end
if not ttl or ttl < 1000 or ttl > 120000 or ttl % 1 ~= 0 then
    return redis.error_reply('ERR invalid ttl')
end

local keyType = redis.call('TYPE', KEYS[1]).ok
if keyType ~= 'none' and keyType ~= 'string' then
    return redis.error_reply('ERR invalid counter type')
end
local raw = redis.call('GET', KEYS[1])
local count = tonumber(raw or '0')
if not count or count < 0 or count > 1000000
   or count % 1 ~= 0 then
    return redis.error_reply('ERR invalid counter state')
end

if count >= limit then
    return {0, count} -- từ chối, không tăng
end

local nextCount = redis.call('INCR', KEYS[1])
if nextCount == 1 then
    redis.call('PEXPIRE', KEYS[1], ttl)
end
return {1, nextCount}
```

Phản hồi:

| Phần tử 1 | Phần tử 2 | Ý nghĩa |
|---:|---:|---|
| 1 | 1..limit | Cho phép request, đã tăng counter |
| 0 | limit hoặc lớn hơn | Từ chối, không tăng |

Vì check và `INCR` nằm cùng script, hai request đồng thời ở ngưỡng 99 không thể **cùng đọc 99 rồi đều được cấp vượt 100**. Nhưng còn vấn đề **window time boundary** và TTL:

- Script trên dùng TTL từ **lần tăng đầu tiên**, không tự căn đúng đầu/cuối phút. Nếu key gắn với phút calendar nhưng request đầu tới muộn, TTL có thể để key tồn tại qua ranh giới lịch; không gây vượt quota trong cùng key, nhưng cần tính rõ retention.
- Nếu key đã có mà bị mất TTL do thao tác ngoài script, counter có thể tồn tại quá lâu; cần kiểm tra TTL và remediation phù hợp.
- `PEXPIRE` sau `INCR` có khả năng lỗi runtime/OOM hoặc điều kiện bất thường; Redis không rollback count. Có thể dùng `SET ... NX PX` hoặc script validation mạnh hơn để giới hạn cửa sổ nhưng vẫn phải hiểu phần nào được ghi trước.
- Fixed-window có thể cho burst gần ranh giới hai phút; nếu sản phẩm yêu cầu hạn mức chính xác theo sliding window, cần thuật toán khác (Sorted Set token bucket/sliding window) và phải benchmark chi phí.

### 20.2. Vấn đề time-of-check và retry

Rate limit chấp nhận một lượt truy vấn không có nghĩa request business tiếp theo chắc chắn thành công. Nếu nghiệp vụ tính phí theo thành công, cần xử lý hoàn/quyết toán khi downstream lỗi. Nếu client retry do timeout sau khi script đã tăng, counter có thể tăng thêm — cần idempotency key nếu quota phải tính theo **request nghiệp vụ duy nhất**.

### 20.3. Lua hay Redis module/command chuyên dụng?

Redis có nhiều cách rate limiting tùy độ chính xác cần thiết: fixed-window counter, Sorted Set sliding window, token bucket và các giải pháp dịch vụ/ingress gateway chuyên biệt. Lua có ích khi cần điều kiện–ghi trong một key, nhưng không nên viết một script hàng nghìn dòng để xử lý chính sách phức tạp nếu có gateway/service phù hợp.

## 21. Bài thực hành

Tất cả bài tập dùng prefix `lab:lua:` và cần Redis **lab**; không chạy vòng lặp vô hạn, `SHUTDOWN NOSAVE` hay thao tác gây BUSY trên Redis dùng chung.

### Bài 1 — Phát hiện race của GET/SET

Giả sử quota bằng 1. Hai worker A/B đều chạy:

```text
GET quota
if quota >= 1:
   SET quota 0
   confirmOrder()
```

**Yêu cầu:** mô tả lịch xen kẽ làm cả A và B xác nhận đơn. Vì sao Redis từng lệnh nguyên tử vẫn chưa đủ?

**Đáp án:** A/B cùng đọc 1 trước khi một worker ghi; cả hai xác nhận. Cần một lệnh có điều kiện hoặc script kiểm tra–ghi nguyên tử.

### Bài 2 — Viết lệnh đơn thay Lua

```bash
redis-cli SET lab:lua:counter:ex2 0
redis-cli INCR lab:lua:counter:ex2
redis-cli INCRBY lab:lua:counter:ex2 5
redis-cli GET lab:lua:counter:ex2
```

**Đáp án:** cuối cùng 6. Không cần Lua vì `INCR/INCRBY` vốn nguyên tử.

### Bài 3 — EVAL nhận key và argument

```bash
redis-cli SET lab:lua:ex3 8
redis-cli EVAL "local n=tonumber(redis.call('GET',KEYS[1]));local delta=tonumber(ARGV[1]);if not n or not delta then return redis.error_reply('bad input') end;return redis.call('INCRBY',KEYS[1],delta)" 1 lab:lua:ex3 2
redis-cli GET lab:lua:ex3
```

**Đáp án:** EVAL trả 10, GET là `"10"`. `numkeys=1` nên key được đặt trong `KEYS[1]`; số 2 ở `ARGV[1]`. Thảo luận cách kiểm tra integer/range trước lệnh INCRBY.

### Bài 4 — Kiểm chứng “lỗi không rollback”

```bash
redis-cli DEL lab:lua:ex4
redis-cli EVAL "redis.call('SET',KEYS[1],'hello');return redis.call('LPUSH',KEYS[1],'oops')" 1 lab:lua:ex4
redis-cli GET lab:lua:ex4
```

**Đáp án:** lệnh EVAL báo WRONGTYPE vì LPUSH trên String, nhưng GET vẫn trả `hello` do SET trước đó đã thành công. Giải thích tại sao đây không mâu thuẫn với atomic execution.

### Bài 5 — Release lock theo token

```bash
redis-cli SET lab:lua:ex5 token-B PX 30000
redis-cli EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lab:lua:ex5 token-A
redis-cli GET lab:lua:ex5
redis-cli EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lab:lua:ex5 token-B
```

**Đáp án:** token-A không xóa được, token-B được phép xóa nếu TTL còn. Nếu key đã hết TTL giữa các lệnh lab, kết quả phụ thuộc thời điểm; thảo luận tại sao token không thay fencing.

### Bài 6 — Đánh giá script có vòng lặp

```bash
redis-cli EVAL "local n=tonumber(ARGV[1]);if not n or n<0 or n>1000 or n%1~=0 then return redis.error_reply('n out of bounds') end;local s=0;for i=1,n do s=s+i end;return s" 0 100
```

**Đáp án:** tổng 1+2+...+100 = 5050. Lệnh an toàn hơn vòng lặp vô hạn vì n có cận. Hãy đề xuất cách đo p95/p99 GET/PING nền; không đẩy n lên hàng triệu trên server dùng chung.

### Bài 7 — SCRIPT LOAD và NOSCRIPT

```bash
redis-cli SCRIPT LOAD "return redis.call('INCR',KEYS[1])"
```

**Yêu cầu:** lấy SHA trả về và dùng `EVALSHA <sha> 1 lab:lua:ex7`. Nếu client nhận `NOSCRIPT`, cách khôi phục hợp lệ là gì? Tại sao timeout không thể được xử lý giống NOSCRIPT?

**Đáp án:** load hoặc EVAL source chuẩn rồi retry; NOSCRIPT xác nhận script theo SHA chưa chạy ở request đó, còn timeout không nói được script đã chạy hay chưa.

### Bài 8 — Redis Functions (Redis 7.0+)

Viết một library `#!lua name=counter_lib`, đăng ký function `counter_add` nhận `keys[1]` và `args[1]`, kiểm tra increment từ 1 đến 100 rồi gọi `INCRBY`.

**Yêu cầu:** nạp qua `FUNCTION LOAD` trên Redis lab hỗ trợ Functions, xác minh bằng `FUNCTION LIST`, gọi `FCALL counter_add 1 lab:lua:ex8 3`. Có thể dùng `FCALL_RO` cho function này không? Vì sao?

**Đáp án:** không, vì function có write. Nếu có read-only function với flag `no-writes`, mới cân nhắc `FCALL_RO`.

### Bài 9 — Redis Cluster và hash tag

Các key:

```text
quota:{alice}
request:{alice}:R1
quota:{bob}
request:{bob}:R2
```

**Yêu cầu:** cặp key nào ở cùng slot? Có thể dùng một script trên cluster cập nhật quota Alice và Bob trong một lần FCALL không?

**Đáp án:** cặp Alice cùng slot, cặp Bob cùng slot; Alice/Bob không cùng hash tag nên không thể mặc nhiên giao dịch nguyên tử trên hai primary bằng một script.

### Bài 10 — Retry sau timeout

Redis đã trừ quota 3 → 2 và response bị mất. Client retry lại cùng yêu cầu R1.

**Yêu cầu:** giải thích rủi ro, đề xuất request ID marker, TTL marker, payload fingerprint, cách kiểm tra trạng thái sau timeout và chiến lược khi nguồn truth là database.

**Đáp án:** retry mù có thể trừ 2 → 1; dùng idempotency marker kiểm tra và cập nhật cùng script trên cùng slot nếu Redis giữ state. Với tiền/quota chính xác xuyên hệ thống, cần transaction/ledger ở nguồn dữ liệu chính.

### Bài 11 — Kiểm tra script bị lỗi trước/sau write

Viết hai script:

1. Script A validate ARGV không hợp lệ **trước** gọi HINCRBY.
2. Script B gọi HINCRBY thành công rồi mới validate ARGV và trả error.

**Yêu cầu:** chạy với key lab, đối chiếu state cuối, giải thích vì sao “error reply” không chứng minh không có side effect.

**Đáp án:** A có thể không ghi khi validation fail; B đã tăng trước khi trả error. Di chuyển các kiểm tra và các lệnh có khả năng lỗi lên trước write.

### Bài 12 — Thiết kế chi phí bounded work

Một script đang dùng:

```lua
-- PSEUDOCODE: KHÔNG chạy trực tiếp với dữ liệu production.
local all = redis.call('SMEMBERS', KEYS[1])
for _, id in ipairs(all) do
    -- nhiều redis.call cho từng id
end
```

**Yêu cầu:** phân tích vì sao O(N) và có thể chặn server lâu; thiết kế worker Java theo batch 100–1000 phần tử, cursor/checkpoint, idempotency và một function ngắn cho từng batch. Nếu dùng `SSCAN` **trong một Lua loop cho đến hết**, còn block không?

**Đáp án:** có; toàn bộ script vẫn chiếm thời gian thực thi liên tục. Chia workload sang nhiều requests bên ngoài Redis Lua để có điểm nhường cho các command khác và kiểm soát timeout.

## 22. Câu hỏi tự kiểm tra

1. Vì sao `INCR` đơn lẻ là nguyên tử nhưng `GET` + `SET` từ Java có race?
2. Redis Lua đảm bảo isolation giữa các lệnh theo ý nghĩa nào?
3. Lua script lỗi sau một lần SET có tự rollback SET không?
4. `MULTI/EXEC` khác `WATCH` về kiểm tra điều kiện và retry thế nào?
5. `EVAL` khác `EVALSHA` ở cách gửi source/code cache?
6. Vì sao tham số key phải đưa vào `KEYS` thay vì giấu trong `ARGV`?
7. Chỉ số Lua cho `KEYS`/`ARGV` bắt đầu ở 0 hay 1?
8. `redis.call` và `redis.pcall` khác nhau về xử lý error thế nào?
9. Có phải redis.pcall làm rollback khi một lệnh sau lỗi không?
10. `SET KEEPTTL` có vai trò gì khi một script cập nhật String?
11. Vì sao `SET NX PX` có thể thay Lua trong bài toán lock đơn giản?
12. Tại sao token compare-delete không ngăn stale worker ghi DB sau khi lease hết hạn?
13. Vì sao script loop 500 ms ảnh hưởng p99 của lệnh GET không liên quan?
14. Khi `lua-time-limit` bị vượt, Redis có tự kill script và rollback không?
15. Trường hợp nào `SCRIPT KILL`/`FUNCTION KILL` được cho phép?
16. Vì sao `SHUTDOWN NOSAVE` không phải phương án khôi phục bình thường?
17. Tại sao `SCAN` trong vòng lặp Lua không làm cả script trở nên non-blocking?
18. Tại sao cần giới hạn số phần tử trong `KEYS`/`ARGV` và batch size?
19. Vì sao `SCRIPT LOAD`/`EVALSHA` không xóa chi phí CPU thực thi Lua?
20. Khi nào client nên fallback từ EVALSHA sang EVAL?
21. Redis Functions có tự làm script không chặn server không?
22. Khác nhau về lifecycle giữa EVAL cache và FUNCTION LOAD?
23. Khi nào có thể dùng `FCALL_RO`?
24. Hai key cùng hash tag nghĩa gì trong Redis Cluster?
25. Vì sao một script không tự tạo transaction trên hai primary?
26. Timeout Java có chứng minh Redis script chưa chạy không?
27. Vì sao request ID và TTL marker là một phần của idempotency?
28. Redis command atomic có chứng minh write bền qua failover không?
29. Vì sao p95/p99 Redis command không đủ mô tả p99 HTTP của cả service?
30. Khi nào nên thay Redis Lua bằng database transaction/outbox?

## 23. Checklist triển khai và tổng kết

| Hạng mục | Cần xác minh |
|---|---|
| **Tính cần thiết** | Có lệnh đơn hoặc MULTI/EXEC/WATCH giải quyết tốt hơn không? |
| **Atomicity** | Đúng ranh giới key/server; không có command khác xen vào |
| **Rollback** | Không tự có; validate mọi điều kiện dự kiến trước write |
| **Input** | KEYS/ARGV đúng thứ tự, integer/range, namespace và quyền |
| **Chi phí** | Số key/lệnh/vòng lặp giới hạn, không quét toàn bộ keyspace |
| **Busy/liveness** | Hiểu lua-time-limit, BUSY, SCRIPT KILL/FUNCTION KILL |
| **Client** | Timeout, NOSCRIPT, response type, backoff và circuit breaker |
| **Idempotency** | Request ID, TTL marker, payload fingerprint và retry window |
| **Cluster** | Cùng slot nếu nhiều key; không lạm dụng global hash tag |
| **Functions** | Library source/version, FUNCTION LOAD, FCALL/FCALL_RO, rollout |
| **Durability** | AOF/RDB, replication/failover, source of truth/rebuild |
| **Security** | ACL/TLS, không raw Lua/KEYS từ user, không log secrets |
| **Performance** | CPU, queue wait, p95/p99 lệnh thường và script, memory |
| **Operations** | Runbook script dài, không dùng SHUTDOWN NOSAVE thường lệ |
| **Validation** | Lab race/error/timeout, load test bounded, không gây BUSY thật |

### Bảng ghi nhớ nhanh

| Công cụ | Khi nào chọn | Điều cần tránh |
|---|---|---|
| `INCR/INCRBY/HINCRBY` | Counter nguyên tử đơn giản | Lua không cần thiết |
| `SET NX PX` | Tạo lock/lease đơn | Lấy lock xong rồi quên TTL |
| `MULTI/EXEC` | Nhiều command cố định chạy liên tiếp | Nghĩ rằng có rollback runtime |
| `WATCH` | Kiểm tra optimistic từ client | Retry vô hạn khi contention lớn |
| `EVAL` | Logic điều kiện–ghi ngắn ở server | Ghép dynamic source mỗi request |
| `EVALSHA` | Tái dùng script cache | Giả định cache không bao giờ mất |
| `redis.call` | Redis command và lỗi trực tiếp | Ghi trước rồi mới validate |
| `redis.pcall` | Xử lý lỗi command có dự kiến | Hiểu nhầm là rollback |
| `FCALL` | Logic tái dùng, quản trị bằng Redis Functions | Hàm quá dài gây block |
| `FCALL_RO` | Function đã khai báo no-writes | Gọi function có write |
| Lua bounded batch | Ít key/phần tử, atomicity cần thiết | Quét toàn keyspace bên trong |
| Java worker + Streams | ETL/batch dài, retry/checkpoint | Dùng EVAL như background job |
| Database transaction | Tiền, tồn kho, tính đúng xuyên hệ thống | Dựa chỉ vào atomic Redis script |

**Kết luận:** sức mạnh của Lua và Redis Functions nằm ở việc đưa một bước **kiểm tra–cập nhật nhỏ và có giới hạn** về gần dữ liệu, để client khác không thể xen lệnh giữa các bước. Cái giá là script/function **giữ server bận trong suốt thời gian chạy**. Để dùng an toàn, phải kiểm tra hết điều kiện trước khi ghi, không ngộ nhận rollback, giới hạn CPU/response, đo p95/p99 và thiết kế idempotency/durability phù hợp. Với giao dịch quan trọng vượt phạm vi một Redis server hoặc xuyên database, cần ranh giới transaction có thẩm quyền thay vì dựa vào Lua như một phép màu.

### Tài liệu Redis chính thức

- [Redis programmability — Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/) — EVAL, script cache và nguyên tắc thực thi.
- [EVAL](https://redis.io/docs/latest/commands/eval/) và [EVALSHA](https://redis.io/docs/latest/commands/evalsha/) — truyền KEYS/ARGV và gọi script.
- [SCRIPT LOAD](https://redis.io/docs/latest/commands/script-load/) và [SCRIPT KILL](https://redis.io/docs/latest/commands/script-kill/) — cache/kill script.
- [Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/) — library, register function, FCALL.
- [FUNCTION LOAD](https://redis.io/docs/latest/commands/function-load/), [FCALL](https://redis.io/docs/latest/commands/fcall/), [FCALL_RO](https://redis.io/docs/latest/commands/fcall_ro/) và [FUNCTION KILL](https://redis.io/docs/latest/commands/function-kill/).
- [MULTI](https://redis.io/docs/latest/commands/multi/), [EXEC](https://redis.io/docs/latest/commands/exec/), [WATCH](https://redis.io/docs/latest/commands/watch/) — transaction/optimistic concurrency.
- [Redis distributed locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/) — token và lock safety.
- [Redis latency troubleshooting](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/) — chẩn đoán latency, slow commands và runtime.
