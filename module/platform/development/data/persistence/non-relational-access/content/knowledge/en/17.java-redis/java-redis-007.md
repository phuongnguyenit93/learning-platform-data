# Lua script cho thao tác nguyên tử và giới hạn tài nguyên thực thi

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **vì sao Redis Lua script có thể ghép nhiều lệnh thành một thao tác không bị lệnh khác xen vào**, và phân biệt điều đó với rollback, durability, replication và transaction xuyên hệ thống.
- Dùng `EVAL`, `EVALSHA`, `SCRIPT LOAD`, `KEYS`, `ARGV`, `redis.call` và kiểu kết quả trả về để thiết kế script được tham số hóa.
- Viết script **compare-and-set (CAS)** theo version/trạng thái, một **fixed-window rate limiter** và hiểu giới hạn idempotency khi có timeout.
- Xác định phạm vi nguyên tử trên **một Redis instance**, ràng buộc **hash slot** của Redis Cluster, và các trường hợp không thể bảo vệ bất biến xuyên MongoDB/Cassandra/Neo4j.
- Áp dụng **giới hạn CPU, thời gian, bộ nhớ, kích thước collection và số lệnh** để script không làm Redis bị nghẽn; biết cách quan sát và xử lý script chạy quá lâu.
- Gọi script từ Java bằng **Lettuce** và **Spring Data Redis**, ánh xạ kết quả thành kiểu ứng dụng, đồng thời xử lý `NOSCRIPT`, kết quả chưa rõ và retry.
- Kiểm thử script trên Redis thật: atomicity, xung đột, TTL, key type, multi-key, lỗi giữa script và failover.

## 1. Bối cảnh: vì sao cần Lua khi đã có lệnh Redis nguyên tử?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các mô hình NoSQL khác nhau: document bằng MongoDB, key-value bằng Redis, wide-column bằng Cassandra và graph bằng Neo4j. Bài thuộc chương **Java và Redis**, tập trung vào một kỹ thuật đặc thù: dùng **Lua script chạy tại Redis** khi một yêu cầu nghiệp vụ cần đọc điều kiện rồi cập nhật dữ liệu liên quan một cách nguyên tử.

Ví dụ: hệ thống giám sát thiết bị có một Redis Hash:

~~~redis
HSET device:factory-a:pump-07 status ACTIVE version 7
~~~

Người quản trị A muốn đổi `ACTIVE -> MAINTENANCE`, trong khi B muốn đổi `ACTIVE -> DISABLED`. Nếu mỗi Java instance làm:

~~~text
A: HGET version -> 7          B: HGET version -> 7
A: HGET status  -> ACTIVE     B: HGET status  -> ACTIVE
A: kiểm tra ở Java           B: kiểm tra ở Java
A: HSET status MAINTENANCE
A: HINCRBY version 1
                               B: HSET status DISABLED
                               B: HINCRBY version 1
~~~

thì hai request có thể cùng cho rằng mình sửa thành công. `version` thành 9, nhưng trạng thái cuối không phản ánh việc B đã dựa vào bản chụp cũ. Nếu Java tiến hành một chuỗi lệnh không được bảo vệ, nhiều lệnh Redis **riêng lẻ nguyên tử** vẫn không làm **cả chuỗi** nguyên tử.

### 1.1. Ba cách diễn đạt cùng một ý định

| Cách làm | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| `HGET` → kiểm tra trong Java → `HSET` | Dễ viết, dễ debug | Có cửa sổ race giữa đọc và ghi |
| `WATCH` + `MULTI/EXEC` | Optimistic concurrency với điều kiện watched key chưa đổi | Phải dùng đúng connection; có round-trip và retry do conflict |
| Lua `EVAL` một script ngắn | Đọc điều kiện và ghi trong cùng lượt thực thi trên Redis | Script chạy chặn những lệnh khác trên cùng event loop; không rollback lỗi runtime |

Nếu chỉ cần **một thao tác đã có lệnh nguyên tử**, thường không cần Lua:

~~~redis
INCRBY heartbeat:factory-a:pump-07:count 1
HINCRBY device:factory-a:pump-07 heartbeatCount 1
SET claim:factory-a:pump-07 op-117 NX EX 30
~~~

Không dùng script chỉ vì “Lua có vẻ mạnh hơn”. Chọn script khi phải ghép **kiểm tra điều kiện + nhiều thao tác** mà không có một lệnh Redis sẵn có phù hợp.

### 1.2. Điều Lua script bảo đảm và không bảo đảm

~~~mermaid
flowchart LR
    A[Client Java A] --> Q[Redis event loop]
    B[Client Java B] --> Q
    Q --> S[Script A: đọc, kiểm tra, ghi]
    S --> C[Lệnh B chỉ được xử lý sau script A]
~~~

Trong phạm vi một Redis instance, khi script đang chạy, các lệnh khác **không xen vào giữa các lệnh Redis mà script gọi**. Đây là tính *isolation/atomic execution* rất hữu ích.

Tuy nhiên, **nguyên tử về lịch thực thi không đồng nghĩa transaction có rollback**. Nếu script đã ghi một key rồi phát sinh lỗi runtime khi ghi key khác, thay đổi đã xảy ra trước lỗi **không mặc nhiên bị đảo ngược**. Script cũng không tự cung cấp:

- Fsync lên đĩa hay độ bền sau mọi loại crash.
- ACK từ tất cả replica hoặc read-your-writes trên mọi replica.
- Atomicity xuyên **nhiều Redis Cluster hash slot**.
- Atomicity giữa Redis và MongoDB, Cassandra, Neo4j, HTTP hoặc message broker.
- Chính sách idempotency cho cùng operation được gửi lại sau timeout.
- Khả năng mở rộng vô hạn khi chạy thuật toán tốn CPU.

Đây là ranh giới thiết kế quan trọng nhất của bài học.

## 2. Cơ chế thực thi Lua trong Redis

### 2.1. `EVAL` và cấu trúc tham số

Lệnh tổng quát:

~~~text
EVAL <script> <numkeys> <key1> ... <keyN> <arg1> ... <argM>
~~~

Trong Lua:

- `KEYS[1]` đến `KEYS[N]` chứa **tên key** đã khai báo ở vị trí `numkeys`.
- `ARGV[1]` trở đi chứa **giá trị tham số**, không nên dùng làm nguồn tên key ẩn.
- `redis.call("COMMAND", ...)` gọi lệnh Redis và phát lỗi Lua nếu Redis báo lỗi.
- `redis.pcall("COMMAND", ...)` trả object lỗi để script **có thể tự kiểm tra**, nhưng không xóa những thay đổi trước đó.
- `return` chuyển một kết quả Lua hợp lệ thành RESP reply trả về client.

Ví dụ script chỉ đọc:

~~~redis
EVAL "return redis.call('GET', KEYS[1])" 1 greeting:factory-a
~~~

Nạp dữ liệu rồi gọi:

~~~redis
SET greeting:factory-a "Xin chao"
EVAL "return redis.call('GET', KEYS[1])" 1 greeting:factory-a
~~~

`1` ngay sau script nghĩa là **có một key**, chứ không phải số lượng argument. Trong Lua, `KEYS[1]` là `greeting:factory-a`. Không được vô tình đặt tên key vào `ARGV` rồi cho rằng Redis Cluster sẽ biết script đụng tới những key nào.

### 2.2. Phân biệt key và dữ liệu nghiệp vụ

Ví dụ:

~~~text
KEYS[1] = device:factory-a:pump-07
ARGV[1] = 7
ARGV[2] = ACTIVE
ARGV[3] = MAINTENANCE
~~~

**Tên key** là phạm vi tài nguyên Redis phải biết trước khi chạy, đặc biệt khi dùng Redis Cluster. **Các giá trị** gồm version, status, TTL, số lượng hoặc operation ID nằm trong `ARGV`.

Không nên:

~~~lua
-- Phản ví dụ: lấy tên key từ payload rồi tự dựng động.
local targetKey = "device:" .. ARGV[1] .. ":" .. ARGV[2]
return redis.call("HGET", targetKey, "status")
~~~

Cách trên gây khó xác định phạm vi key, có thể làm hỏng khả năng routing trong Cluster và mở đường truy cập nhầm namespace. Tên key phải được Java adapter dựng và xác thực theo tenant, rồi truyền qua `KEYS`.

### 2.3. Lua không phải môi trường ứng dụng Java thu nhỏ

Script Redis chạy trong môi trường Lua được Redis cung cấp, với thư viện và API bị giới hạn. Không thiết kế script gọi HTTP, truy cập file, ngủ theo ý muốn, chạy thread hoặc mở kết nối đến database khác. Mọi I/O nghiệp vụ bên ngoài phải ở **Java/service layer**.

Các Redis version phổ biến sử dụng môi trường tương thích Lua 5.1 cho scripting; cần tra khả năng thực tế trên phiên bản đang triển khai thay vì dựa vào một tính năng của Lua interpreter độc lập hiện đại. Không đưa vào thư viện Lua bên ngoài rồi kỳ vọng Redis tự tải nó.

### 2.4. Kiểu dữ liệu Lua và RESP reply

Một script có thể trả:

~~~lua
return {1, 8, "APPLIED"}
~~~

Java client có thể nhận array với phần tử integer/string tùy codec và `ScriptOutputType`. Một script trả `nil` có thể chuyển thành null reply; một `redis.error_reply(...)` sẽ khiến client nhận **lỗi Redis**, không phải một giá trị thành công.

Nên định nghĩa **response contract cố định** thay vì trả khi thì số, khi thì chuỗi JSON, khi thì array nhiều phần tử không nhất quán:

| Code | Ý nghĩa theo contract của script CAS bên dưới |
| --- | --- |
| `1` | Đã cập nhật; phần tử thứ hai là version mới |
| `0` | Version hoặc trạng thái không khớp; phần tử thứ hai có thể là version quan sát |
| `-1` | Key thiết bị chưa tồn tại |
| `-2` | Hash tồn tại nhưng thiếu field bắt buộc |

Đây là **quy ước ứng dụng**, không phải bảng error code có sẵn của Redis. Java phải kiểm tra đúng số phần tử, kiểu trả về và không bỏ qua những code chưa biết.

## 3. Bài toán thực hành 1: CAS trạng thái của một Redis Hash

### 3.1. Điều kiện nghiệp vụ

Hash thiết bị:

~~~redis
HSET device:factory-a:pump-07 status ACTIVE version 7 siteId site-2
~~~

Yêu cầu:

1. Chỉ đổi trạng thái khi `version=7` **và** `status=ACTIVE`.
2. Nếu thành công, cập nhật `status=MAINTENANCE` và tăng version lên 8 trong cùng script.
3. Hai request đồng thời dùng expectedVersion 7 **không được cùng thắng**.
4. Không tạo Hash mới khi key không tồn tại.
5. Không giả kết quả timeout là “chắc chắn thất bại”.

### 3.2. Script `cas_device_status.lua`

~~~lua
-- KEYS[1]: device Hash key
-- ARGV[1]: expectedVersion, chuỗi số nguyên không âm
-- ARGV[2]: expectedStatus
-- ARGV[3]: nextStatus
--
-- Trả {1, newVersion}, {0, observedVersion}, {-1, 0}, {-2, 0}

if #KEYS ~= 1 or #ARGV ~= 3 then
    return redis.error_reply("ERR invalid script arguments")
end

if ARGV[2] == "" or ARGV[3] == "" then
    return redis.error_reply("ERR missing status")
end

local keyType = redis.call("TYPE", KEYS[1]).ok
if keyType == "none" then
    return {-1, 0}
end
if keyType ~= "hash" then
    return redis.error_reply("WRONGTYPE expected hash")
end

local currentVersion = redis.call("HGET", KEYS[1], "version")
local currentStatus = redis.call("HGET", KEYS[1], "status")
if not currentVersion or not currentStatus then
    return {-2, 0}
end

-- Kiểm tra trước khi ghi để tránh HINCRBY lỗi kiểu hoặc overflow.
if not string.match(currentVersion, "^%d+$") then
    return redis.error_reply("ERR invalid stored version")
end

local numericVersion = tonumber(currentVersion)
if not numericVersion or numericVersion >= 9007199254740991 then
    return redis.error_reply("ERR version out of safe Lua range")
end

if currentVersion ~= ARGV[1] or currentStatus ~= ARGV[2] then
    return {0, numericVersion}
end

local nextVersion = redis.call("HINCRBY", KEYS[1], "version", 1)
redis.call("HSET", KEYS[1], "status", ARGV[3])
return {1, nextVersion}
~~~

Thiết kế chủ đích:

- `TYPE` giúp phát hiện key sai kiểu trước khi sửa.
- `HGET` và so sánh thực hiện **ngay trong script**, không phải ở Java.
- `version` và `status` được kiểm tra đồng thời trước khi ghi.
- `HINCRBY` tăng số nguyên tại Redis; `HSET` chỉ đổi một field, giữ những field khác của Hash.
- Giới hạn phiên bản minh họa dưới \(2^{53}\) giúp tránh diễn giải sai số nguyên khi Lua sử dụng số thực double. Redis có khả năng xử lý số nguyên 64-bit ở một số lệnh, nhưng Lua/JSON/client có giới hạn biểu diễn khác; nên thiết kế version thực tế phù hợp.

Script **không** tự xác định `MAINTENANCE` có phải bước chuyển trạng thái hợp lệ trong domain hay không. Java phải validate transition hoặc truyền các trạng thái cho phép từ một state machine đáng tin cậy; không nhận `nextStatus` tùy ý rồi coi CAS là đủ authorization.

### 3.3. Cách gọi bằng `EVAL` minh họa

~~~text
EVAL "<nội dung script CAS ở trên>" 1
     device:factory-a:pump-07
     7 ACTIVE MAINTENANCE
~~~

Đây là **minh họa cấu trúc lệnh**, không phải dòng shell có thể copy y nguyên với ký hiệu `<nội dung ...>`. Trong Java, ta gửi nguyên chuỗi script ở bước sau.

Khi thành công:

~~~text
Reply: [1, 8]
Hash:
  status = MAINTENANCE
  version = 8
~~~

Request B cùng dùng `7 ACTIVE DISABLED`:

~~~text
Reply: [0, 8]
Hash vẫn:
  status = MAINTENANCE
  version = 8
~~~

**Quan trọng:** xung đột thứ hai chỉ chứng minh điều kiện cũ không còn đúng. Nếu request đầu timeout rồi được gửi lại, conflict ở lần gửi sau **không chứng minh** request đầu chưa chạy; chính request đầu có thể đã cập nhật.

### 3.4. Script chống lost update, chưa đủ idempotency

Giả sử request A thay status và Redis trả `[1,8]` nhưng phản hồi bị mất. Java không biết lần ghi có thực hiện hay không, nên định danh operation như `op-117` là cần thiết cho một use case quan trọng.

CAS với expectedVersion 7 sẽ khiến retry lần sau trả conflict khi version đã thành 8. Nhưng cùng kết quả này cũng xảy ra nếu **request khác** vừa thắng. Một ứng dụng yêu cầu biết “operation A đã thành công hay chưa” cần **bản ghi operation** hoặc bằng chứng có thể đối soát, không chỉ nhìn version hiện tại.

## 4. Bài toán thực hành 2: giới hạn số request trong một cửa sổ

### 4.1. Vì sao `INCR` rồi `EXPIRE` rời rạc có lỗ hổng?

Một fixed-window rate limiter muốn tối đa 100 request mỗi phút cho một actor. Cách làm sơ sài:

~~~redis
INCR ratelimit:factory-a:user-17:bucket
EXPIRE ratelimit:factory-a:user-17:bucket 60
~~~

Nếu process dừng sau `INCR` và trước `EXPIRE`, key có thể **không hết hạn**. Nếu cứ `EXPIRE 60` lại sau mỗi request, cửa sổ hết hạn có thể liên tục bị kéo dài theo truy cập, khác semantics fixed window mong muốn.

Một script ngắn có thể kiểm tra hạn mức, tăng số và đặt TTL **chỉ khi key được tạo** mà không để một client khác xen giữa.

### 4.2. Script fixed-window không tăng bộ đếm khi từ chối

~~~lua
-- KEYS[1]: một key rate-limit cho đúng tenant/actor/time-bucket
-- ARGV[1]: số request tối đa trong bucket
-- ARGV[2]: TTL mili giây
-- Reply: {allowed(1/0), used, pttlMillis}

if #KEYS ~= 1 or #ARGV ~= 2 then
    return redis.error_reply("ERR invalid script arguments")
end

local limit = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])

if not limit or limit < 1 or limit > 1000000
        or limit % 1 ~= 0 then
    return redis.error_reply("ERR invalid request limit")
end

if not windowMs or windowMs < 1
        or windowMs > 86400000 or windowMs % 1 ~= 0 then
    return redis.error_reply("ERR invalid window duration")
end

local raw = redis.call("GET", KEYS[1])
if raw then
    local used = tonumber(raw)
    if not used or used < 0 or used % 1 ~= 0 then
        return redis.error_reply("ERR invalid stored counter")
    end

    local ttl = redis.call("PTTL", KEYS[1])
    if ttl == -1 then
        return redis.error_reply("ERR rate-limit key has no TTL")
    end
    if used >= limit then
        return {0, used, ttl}
    end
end

local used = redis.call("INCR", KEYS[1])
if used == 1 then
    redis.call("PEXPIRE", KEYS[1], windowMs)
end

return {1, used, redis.call("PTTL", KEYS[1])}
~~~

Ví dụ key:

~~~text
ratelimit:factory-a:user-17:20261129T0900
~~~

`20261129T0900` là bucket phút được tạo bởi một thành phần đáng tin cậy ở server, không phải một string bucket tùy ý do client gửi để tự lách rate limit. Trong triển khai nhiều Java instance, cần thống nhất cách tính thời gian/bucket và cân nhắc sai lệch đồng hồ.

### 4.3. Mẫu tính toán kết quả

Giả sử `limit=3`, một key mới chưa tồn tại:

| Request trong cùng bucket | Reply ví dụ | Quyết định |
| --- | --- | --- |
| 1 | `{1,1,60000}` | Cho phép |
| 2 | `{1,2,53000}` | Cho phép |
| 3 | `{1,3,42000}` | Cho phép |
| 4 | `{0,3,37000}` | Từ chối, không tăng count |
| 5 | `{0,3,31000}` | Vẫn từ chối |

`pttlMillis` là giá trị động tùy thời điểm thực thi, nên các con số là ví dụ. Khi bucket tiếp theo bắt đầu, Java dùng **key bucket mới**, và hệ bắt đầu đếm lại.

**Fixed window** có đặc tính burst ở ranh giới: người dùng có thể gửi 3 request cuối phút và 3 request đầu phút tiếp theo trong khoảng thời gian rất ngắn. Khi phải giới hạn trượt theo từng giây chính xác hoặc chia token liên tục, cân nhắc sliding-window/token-bucket implementation được kiểm chứng, có giới hạn số phần tử và độ phức tạp rõ.

### 4.4. Hạn chế thiết kế của script rate limiter

- Không dùng một key global cho toàn bộ hàng triệu người dùng nếu có thể chia theo actor/tenant.
- Dữ liệu của `GET` phải là String chứa số nguyên; key sai kiểu khiến script lỗi, không được tự xóa key của ứng dụng khác.
- Nếu key đã tồn tại mà không có TTL, script chủ động từ chối và báo schema bất thường.
- Các lệnh `INCR`/`PEXPIRE` không được tự coi là rollback khi có lỗi runtime hoặc Redis hết bộ nhớ.
- Chính sách `maxmemory` và eviction có thể khiến key biến mất **trước hạn**, cho phép nhiều request hơn dự kiến.
- Redis replica lag/failover có thể làm giới hạn áp dụng không giống kỳ vọng trên mọi cấu hình.
- Khi việc hạn chế request là ranh giới bảo mật cứng hoặc liên quan thanh toán, cần đánh giá độ bền, fail-closed và các kịch bản lỗi, không chỉ benchmark script thành công.

## 5. `redis.call`, `redis.pcall` và sự thật về rollback

### 5.1. Phân biệt lỗi có kiểm soát với lỗi runtime

~~~lua
local reply = redis.pcall("HINCRBY", KEYS[1], "counter", 1)
if type(reply) == "table" and reply.err then
    return redis.error_reply("ERR invalid counter field")
end
return reply
~~~

`redis.pcall` giúp xử lý **error reply** từ lệnh Redis trong Lua. Nhưng nó **không** làm lệnh nguyên tử theo nghĩa có undo và không biến script thành một transaction rollback được.

Ví dụ nguy hiểm:

~~~lua
redis.call("INCR", KEYS[1])
redis.call("HSET", KEYS[2], "status", "DONE")
return 1
~~~

Nếu `KEYS[2]` đang chứa String thay vì Hash, `HSET` trả `WRONGTYPE`. **Lệnh `INCR` trước đó có thể đã thành công và không tự được hoàn tác**. Java nhận exception nhưng dữ liệu vẫn có thể đã đổi.

### 5.2. Nguyên tắc *validate before mutate*

Trước lệnh ghi đầu tiên:

1. Kiểm tra số `KEYS`, `ARGV`, định dạng và khoảng giá trị được phép.
2. Kiểm tra những key bắt buộc tồn tại, type đang dùng, version/schema.
3. Kiểm tra mọi điều kiện nghiệp vụ có thể quyết định trước khi sửa.
4. Chỉ sau đó thực hiện nhóm lệnh ghi ngắn, có thể dự đoán.

Ví dụ preflight:

~~~lua
local aType = redis.call("TYPE", KEYS[1]).ok
local bType = redis.call("TYPE", KEYS[2]).ok

if aType ~= "hash" then
    return redis.error_reply("ERR source must be a hash")
end
if bType ~= "set" and bType ~= "none" then
    return redis.error_reply("ERR index must be a set")
end

-- Kiểm tra version/trạng thái rồi mới bắt đầu ghi.
~~~

**Validate-before-mutate làm giảm lỗi**, nhưng không tạo rollback tuyệt đối: OOM, write error, bug trong phần sau script hoặc sự cố khác vẫn có thể xảy ra. Với invariant nghiêm ngặt, nên tận dụng **một lệnh Redis sẵn có** nếu đủ, hoặc thiết kế thao tác có thể đối soát/sửa sai và dùng nguồn phù hợp với yêu cầu độ bền.

### 5.3. Không catch tất cả lỗi rồi trả “thành công”

~~~lua
-- Phản ví dụ: che thất bại bằng mã thành công.
local r = redis.pcall("HINCRBY", KEYS[1], "version", 1)
if type(r) == "table" and r.err then
    return 1
end
return 1
~~~

Java sẽ không biết operation bị lỗi. Khi chuyển `redis.pcall` sang outcome ứng dụng, cần **mã thất bại tường minh**, log nội bộ an toàn và không để client hiểu nhầm.

## 6. Giới hạn tài nguyên: một script dài có thể chặn Redis

### 6.1. Atomic execution đồng nghĩa không được xen lệnh

Khi script chạy, Redis không phục vụ những lệnh khác xen giữa các Redis command mà script thực hiện. Vì vậy script dài có thể tăng độ trễ của **mọi client sử dụng cùng Redis execution thread/instance**, không chỉ client gọi script.

~~~text
Client A gửi script mất 1.500 ms
            |------------------------------------|
Client B GET nhỏ       chờ ...
Client C INCR nhỏ          chờ ...
Client D PING                         chờ ...
~~~

Không nên dùng Lua để xử lý một triệu document, tính toán thuật toán phức tạp hoặc quét cả keyspace. Script nên làm **phần tối thiểu cần nguyên tử**, còn phần xử lý dữ liệu lớn ở Java, worker hoặc nền tảng xử lý phù hợp.

### 6.2. `lua-time-limit` không phải auto-timeout dừng script

Redis có cấu hình `lua-time-limit` (thường mặc định khoảng **5.000 ms** trong những phiên bản/cấu hình phổ biến). Khi script chạy quá ngưỡng, Redis có thể ghi nhận *slow/busy script* và thay đổi cách xử lý request/công cụ quản trị.

**Không suy ra script sẽ tự bị kill sau 5 giây và mọi thay đổi được rollback.** Lua script chạy quá lâu có thể tiếp tục chiếm event loop. Cấu hình và cách phát hiện phụ thuộc Redis version/deployment.

Trong tình huống sự cố, `SCRIPT KILL` chỉ có thể chấm dứt script **chưa thực hiện lệnh ghi** theo ràng buộc an toàn của Redis. Khi script đã ghi dữ liệu, Redis không thể tùy tiện kill mà giữ nguyên những cam kết về atomic execution. Những thủ tục khẩn cấp như dừng server không lưu dữ liệu là vấn đề vận hành nghiêm trọng, **không phải chiến lược timeout hoặc retry của ứng dụng**.

### 6.3. Bảng phân biệt các ngân sách

| Ngân sách | Thuộc về | Điều cần hiểu |
| --- | --- | --- |
| Client request deadline | HTTP/API Java | Hết deadline không có nghĩa script ngừng chạy ở Redis |
| Lettuce command timeout | Driver | Timeout client không chứng minh script chưa ghi |
| `lua-time-limit` | Redis server | Ngưỡng quản trị/dấu hiệu script chậm, không phải rollback timer |
| Số lệnh Redis trong script | Thiết kế thuật toán | Nhiều lệnh làm kéo dài thời gian chặn |
| Kích thước key/collection | Redis data model | `SMEMBERS`/`HGETALL` có thể tốn O(N) |
| Payload `KEYS`/`ARGV` và reply | Client/server/network | Dữ liệu lớn gây allocate/serialize/transport |
| Memory/maxmemory | Redis instance | OOM/eviction có thể làm lệnh lỗi hoặc dữ liệu mất theo chính sách |
| Cluster hash slot | Redis Cluster | Multi-key script phải tuân thủ locality/routing |

### 6.4. Tránh quét dữ liệu không giới hạn trong script

Các mẫu nguy hiểm:

~~~lua
-- Phản ví dụ 1: một Set rất lớn được tải toàn bộ vào Lua.
local ids = redis.call("SMEMBERS", KEYS[1])
for _, id in ipairs(ids) do
    -- Xử lý từng ID với độ phức tạp phụ thuộc toàn bộ Set.
end
~~~

~~~lua
-- Phản ví dụ 2: quét cả keyspace, có thể chặn rất lâu.
local keys = redis.call("KEYS", "device:*")
return #keys
~~~

~~~lua
-- Phản ví dụ 3: lặp phụ thuộc dữ liệu không có cận rõ.
local n = tonumber(ARGV[1])
for i = 1, n do
    redis.call("INCR", KEYS[1])
end
~~~

Thay bằng:

- Một lệnh nguyên tử `INCRBY key n` thay vòng lặp `INCR n lần`.
- `SISMEMBER` thay `SMEMBERS` rồi tìm trong Lua, nếu chỉ kiểm tra một ID.
- Java chia batch và gọi nhiều lệnh nhỏ có giới hạn nếu cần duyệt.
- Redis `SCAN`/`SSCAN`/`HSCAN` dùng ở **worker có cursor**, không gom vòng quét toàn keyspace vào script phải chạy nguyên tử.
- Thiết kế secondary index/materialized view hoặc dùng query engine cho bài toán lọc nhiều field.

**SCAN cũng không cung cấp snapshot** khi dữ liệu đang đổi; nó chỉ giảm việc khóa toàn bộ keyspace trong một lượt thao tác.

### 6.5. Giới hạn thuật toán phải kiểm tra trước khi thực thi

Một script hợp lý nên có **O(1)** hoặc mức công việc có cận rõ theo số key/field nhỏ. Nếu bắt buộc O(log N), ví dụ cập nhật một Sorted Set với `ZADD`, cần kiểm soát N và hot key. Không đặt `for i=1,ARGV[1]` khi caller có thể truyền `999999999`.

Ví dụ validate:

~~~lua
local count = tonumber(ARGV[1])
if not count or count < 1 or count > 100
        or count % 1 ~= 0 then
    return redis.error_reply("ERR count out of range")
end
~~~

Java cũng cần **hạn chế số key trong một lệnh `EVAL`**, tổng byte input, kích thước reply, số request đồng thời và deadline. Giới hạn phía Java không thay validation phía script nếu nhiều client có thể gọi Redis.

### 6.6. Script không nên trả payload quá lớn

~~~lua
-- Phản ví dụ: trả nguyên Hash có thể rất lớn.
return redis.call("HGETALL", KEYS[1])
~~~

Nếu API chỉ cần `{status,version}`, hãy dùng:

~~~lua
return redis.call("HMGET", KEYS[1], "status", "version")
~~~

Response size ảnh hưởng memory, codec và network latency dù Redis xử lý nhanh. Giữ output nhỏ và cấu trúc phản hồi có version rõ.

## 7. Multi-key script và Redis Cluster

### 7.1. Một Redis instance khác một Cluster nhiều slot

Trong Redis chạy đơn instance, script có thể gọi nhiều key trên cùng instance:

~~~text
KEYS[1] = device:factory-a:pump-07
KEYS[2] = devices:factory-a:status:ACTIVE
KEYS[3] = devices:factory-a:status:MAINTENANCE
~~~

Nhưng trong **Redis Cluster**, một script chứa thao tác nhiều key phải tuân thủ quy tắc **các key thuộc cùng hash slot** theo khả năng và quy tắc lệnh. Không thể dùng Lua để tạo một transaction xuyên hai shard khác slot.

Ví dụ hash tag:

~~~text
device:{factory-a}:pump-07
devices:{factory-a}:status:ACTIVE
devices:{factory-a}:status:MAINTENANCE
~~~

Ba key có cùng phần `{factory-a}`, nên Redis Cluster hash theo cùng tag và đưa chúng vào một slot. Tuy nhiên **gom mọi key của một tenant lớn vào một slot** có thể làm hot slot, gây bottleneck. Đừng dùng một hash tag chung toàn hệ chỉ để script có thể ghi nhiều key.

### 7.2. Script duy trì Hash và index phụ

Một kịch bản: đổi status thiết bị và chuyển member giữa hai Set index.

~~~lua
-- KEYS[1] = device Hash
-- KEYS[2] = Set trạng thái cũ
-- KEYS[3] = Set trạng thái mới
-- ARGV[1] = expectedVersion
-- ARGV[2] = expectedStatus
-- ARGV[3] = nextStatus
-- ARGV[4] = deviceId

if #KEYS ~= 3 or #ARGV ~= 4 then
    return redis.error_reply("ERR invalid arguments")
end

local t1 = redis.call("TYPE", KEYS[1]).ok
local t2 = redis.call("TYPE", KEYS[2]).ok
local t3 = redis.call("TYPE", KEYS[3]).ok

if t1 ~= "hash" then
    return redis.error_reply("ERR missing or invalid device hash")
end
if (t2 ~= "set" and t2 ~= "none")
        or (t3 ~= "set" and t3 ~= "none") then
    return redis.error_reply("ERR invalid index set type")
end

local v = redis.call("HGET", KEYS[1], "version")
local s = redis.call("HGET", KEYS[1], "status")
if not v or not s then
    return {-2, 0}
end

if not string.match(v, "^%d+$") then
    return redis.error_reply("ERR invalid version")
end
local version = tonumber(v)
if not version or version >= 9007199254740991 then
    return redis.error_reply("ERR version out of range")
end

if v ~= ARGV[1] or s ~= ARGV[2] then
    return {0, version}
end

local newVersion = redis.call(
        "HINCRBY", KEYS[1], "version", 1)
redis.call("HSET", KEYS[1], "status", ARGV[3])
redis.call("SREM", KEYS[2], ARGV[4])
redis.call("SADD", KEYS[3], ARGV[4])
return {1, newVersion}
~~~

Đây là **ví dụ phục vụ học tập**, phù hợp khi ta kiểm soát schema và các key thuộc cùng slot. Nó có giới hạn:

- Cần xác thực `tenantId`, `deviceId`, status transition và tên key **ở Java**, không để client truyền raw key bất kỳ.
- Nếu source Hash chỉ có `version` nhưng các Set index đã bị lệch trước đó, script không tự sửa mọi dữ liệu stale.
- Nếu Redis gặp OOM hoặc một lệnh ghi lỗi sau khi lệnh trước đã thay dữ liệu, **không có rollback toàn bộ**; phải có metric và reconciliation.
- Nếu trạng thái cũ và mới giống nhau, nên trả no-op hoặc điều kiện riêng, không mặc nhiên tăng version rồi xóa/thêm member ở cùng Set.
- Không bảo đảm thay đổi đã đồng bộ đến MongoDB/Cassandra/Neo4j hoặc mọi Redis replica.

### 7.3. Khi nào phải thay đổi kiến trúc?

Nếu toàn bộ thiết bị thuộc tenant lớn phải gom vào cùng slot chỉ để đổi index nguyên tử, thiết kế có thể không mở rộng tốt. Cân nhắc:

1. Nguồn có thẩm quyền (ví dụ MongoDB) bảo vệ trạng thái bằng version/CAS.
2. Phát sự kiện có `entityId`, `generation`, `version`, `operationId` bằng outbox/CDC.
3. Consumer cập nhật Redis Hash/Set/ZSet idempotent và theo đúng thứ tự phiên bản.
4. Đo projection lag; rebuild/reconcile khi có event thiếu hoặc sai thứ tự.
5. Đường đọc quan trọng không dùng stale cache làm nguồn quyết định nghiệp vụ.

Đổi lại, Redis projection **có thể chậm hơn nguồn**. Đây là một trade-off rõ ràng giữa atomicity cục bộ, khả năng phân tán tải và consistency toàn hệ.

## 8. `EVALSHA`, script cache và Redis Functions

### 8.1. Vì sao không muốn gửi nguyên script ở mọi request?

`EVAL` gửi nguyên Lua source cho mỗi lần gọi. Với một script tĩnh được gọi nhiều lần, Redis hỗ trợ lưu script và gọi bằng **SHA1 digest**:

~~~text
SCRIPT LOAD "<Lua source>"
=> SHA1 digest

EVALSHA <sha1> 1 device:factory-a:pump-07 7 ACTIVE MAINTENANCE
~~~

Đây là mô hình minh họa. SHA1 ở đây là **định danh script trong cache**, không phải chữ ký bảo mật để xác thực caller hay mã hóa nội dung.

### 8.2. `NOSCRIPT` là tình huống phải có đường khôi phục

Script cache có thể không chứa script, ví dụ sau restart/failover, `SCRIPT FLUSH`, một số cơ chế cache eviction theo phiên bản, hoặc khi client chuyển sang node khác. Khi đó `EVALSHA` có thể trả `NOSCRIPT`.

Chiến lược:

~~~text
Load script tại lúc khởi tạo/warm-up trên endpoint phù hợp.

Khi gọi:
  EVALSHA(sha, keys, args)
  nếu NOSCRIPT -> EVAL(originalScript, keys, args)
  nếu lỗi khác -> phân loại theo thao tác và bằng chứng.
~~~

Điểm tinh tế: `NOSCRIPT` là câu trả lời cho biết node được gọi **không biết script SHA đó**, nên có thể fallback sang `EVAL` cho **lần gọi cụ thể**. Nhưng **timeout/connection reset khi `EVALSHA` đã gửi** không phải `NOSCRIPT`; fallback/retry vô điều kiện có thể chạy operation hai lần.

Với script chứa dữ liệu trạng thái quan trọng, cần mã script version, test backward compatibility và giữ source tĩnh được quản lý cùng code Java. Script SHA không thay migration schema.

### 8.3. Script cache và khả năng triển khai theo version

Trong các phiên bản Redis mới, một số script nạp bằng `EVAL`/`EVAL_RO` có thể được quản lý cache khác với script đã load tường minh; việc tồn tại của script sau deploy/failover không nên được giả định tuyệt đối.

Nếu hệ phân tán nhiều Java instance, mỗi instance phải chịu được cache miss khi đổi node Redis. Không chỉ nạp script một lần trong một instance Java rồi cho rằng mọi shard/replica đều biết nó.

### 8.4. Redis Functions

Redis hỗ trợ **Functions** trong các phiên bản phù hợp, cho phép quản lý thư viện function và gọi bằng `FCALL`/`FCALL_RO` theo giao diện riêng. Functions có lifecycle, cách triển khai, replication/persistence và quyền tương tác khác script cache `EVALSHA`.

| Cơ chế | Phù hợp khi | Cần lưu ý |
| --- | --- | --- |
| `EVAL` | Script ngắn, demo, fallback khi cache miss | Gửi source ở mỗi lần gọi |
| `SCRIPT LOAD` + `EVALSHA` | Nhiều lần gọi script tĩnh | Handle `NOSCRIPT`, version/deploy |
| Redis Functions | Bộ thao tác server-side được quản lý như một thư viện | Triển khai library, version, permissions và compatibility |
| `MULTI/EXEC` | Chuỗi lệnh định sẵn không cần logic điều kiện phức tạp trong server | Không có rollback đầy đủ khi runtime error; cần `WATCH` nếu dùng OCC |
| `WATCH` + `MULTI/EXEC` | OCC trên key, logic chuẩn bị ở client | Round-trip và conflict retry |

Không đổi sang Functions chỉ để tăng độ dài code server-side: vẫn cần ngân sách CPU, key slot, tính đúng đắn, giám sát và cơ chế retry phù hợp.

### 8.5. Script read-only

Khi một script **chỉ đọc**, các Redis version hỗ trợ `EVAL_RO`/`EVALSHA_RO` có thể cho phép khai báo đúng tính chất read-only. Điều này hữu ích cho routing/quyền và tránh vô tình gửi script ghi vào nơi chỉ phục vụ đọc.

Tuy nhiên, script chỉ đọc trên **replica chậm** vẫn có thể trả dữ liệu cũ. “Không ghi” khác “đọc mới nhất”, và read-only flag không biến replica thành nguồn nhất quán mạnh.

## 9. Java Lettuce: thực thi CAS và giải mã reply

### 9.1. Dùng script tĩnh, không ghép Lua từ input

Ví dụ Java 17 với Lettuce Sync API; trong một lớp riêng, lưu source CAS từ mục 3 dưới dạng hằng chuỗi hoặc resource được đóng gói cùng ứng dụng. Theo giới hạn bài, đoạn sau rút gọn script nhưng giữ **logic cốt lõi**:

~~~java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

record CasApplied(long newVersion) implements CasOutcome {}
record CasConflict(long observedVersion) implements CasOutcome {}
record CasMissing() implements CasOutcome {}
record CasMalformed() implements CasOutcome {}

sealed interface CasOutcome
        permits CasApplied, CasConflict, CasMissing, CasMalformed {}

final class DeviceCasWriter {
    private static final String SCRIPT = """
        local t = redis.call('TYPE', KEYS[1]).ok
        if t == 'none' then return {-1, 0} end
        if t ~= 'hash' then
            return redis.error_reply('WRONGTYPE expected hash')
        end
        local v = redis.call('HGET', KEYS[1], 'version')
        local s = redis.call('HGET', KEYS[1], 'status')
        if not v or not s then return {-2, 0} end
        if not string.match(v, '^%d+$') then
            return redis.error_reply('ERR invalid version')
        end
        local n = tonumber(v)
        if not n or n >= 9007199254740991 then
            return redis.error_reply('ERR version too large')
        end
        if v ~= ARGV[1] or s ~= ARGV[2] then
            return {0, n}
        end
        local next = redis.call('HINCRBY', KEYS[1], 'version', 1)
        redis.call('HSET', KEYS[1], 'status', ARGV[3])
        return {1, next}
        """;

    private final RedisCommands<String, String> redis;

    DeviceCasWriter(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    CasOutcome changeStatus(
            String key,
            long expectedVersion,
            String expectedStatus,
            String nextStatus) {

        if (expectedVersion < 0
                || expectedVersion >= 9007199254740991L) {
            throw new IllegalArgumentException("Invalid version");
        }

        List<Object> raw = redis.eval(
                SCRIPT,
                ScriptOutputType.MULTI,
                new String[] {key},
                Long.toString(expectedVersion),
                expectedStatus,
                nextStatus);

        if (raw == null || raw.size() != 2) {
            throw new IllegalStateException(
                    "Invalid Redis script reply");
        }

        int code = ((Number) raw.get(0)).intValue();
        long value = ((Number) raw.get(1)).longValue();

        return switch (code) {
            case 1 -> new CasApplied(value);
            case 0 -> new CasConflict(value);
            case -1 -> new CasMissing();
            case -2 -> new CasMalformed();
            default -> throw new IllegalStateException(
                    "Unknown Redis script reply code");
        };
    }
}
~~~

Giả định:

- Key đã được application dựng với `tenantId` và `deviceId` đã xác thực.
- `expectedStatus`/`nextStatus` đã được validate theo domain state machine.
- Redis data type và field `version` có schema ổn định.
- Đoạn code dùng `ScriptOutputType.MULTI` tương ứng Lua trả array hai số; driver/codec có thể thay đổi kiểu Java đại diện, nên integration test phải kiểm tra mapping thực.
- `CasMissing` nghĩa key chưa tồn tại tại Redis được gọi; nếu Redis chỉ là cache, **không tự suy rằng entity nguồn không tồn tại**.

Code minh họa dùng `EVAL` để đơn giản hóa quy trình. Khi tối ưu bằng `EVALSHA`, phải có đường xử lý `NOSCRIPT` theo mục 8; không bắt mọi `RedisCommandExecutionException` rồi chạy lại `EVAL` như một fallback.

### 9.2. Quản lý client và connection đúng cách

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

final class RedisScriptBootstrap {
    static void runOncePerApplicationLifecycle(
            String redisUri) {
        RedisClient client = RedisClient.create(redisUri);
        try (StatefulRedisConnection<String, String> connection =
                client.connect()) {
            DeviceCasWriter writer =
                    new DeviceCasWriter(connection.sync());

            CasOutcome outcome = writer.changeStatus(
                    "device:factory-a:pump-07",
                    7, "ACTIVE", "MAINTENANCE");

            System.out.println(outcome);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Đây là **demo một lượt chạy**, không phải gợi ý tạo `RedisClient` mới cho mỗi HTTP request. Trong Spring hoặc server Java, tạo client/connection theo lifecycle của ứng dụng và cấu hình rõ:

- TLS/ACL và secret từ môi trường an toàn.
- Redis standalone/Sentinel/Cluster tương ứng topology thật.
- Client command timeout và deadline toàn request.
- Số concurrent requests, event loop và connection usage.
- Metrics, tracing, retry policy được kiểm soát.

Lệnh blocking như `BLPOP` không nên chia sẻ connection theo cách làm nghẽn luồng lệnh ngắn; Lua script cũng phải được giữ ngắn vì nó **chặn Redis server**, không chỉ một thread Java.

### 9.3. Khi `EVAL` ném exception

Các nhóm tình huống cần phân biệt:

~~~text
EVAL reply {1,newVersion}     -> APPLIED
EVAL reply {0,currentVersion} -> CONFLICT
EVAL reply {-1,0}             -> KEY_MISSING
EVAL lỗi WRONGTYPE           -> SCHEMA/KEY_TYPE_ERROR
EVAL lỗi OOM/runtime         -> Có thể có partial write nếu script đã sửa trước đó
EVAL timeout sau khi gửi     -> WRITE_OUTCOME_UNKNOWN
EVAL ở slot không hợp lệ      -> CONFIGURATION/ROUTING_ERROR
~~~

**Không** tự động chuyển mọi lỗi `EVAL` thành `false` hoặc `Optional.empty()`. Một exception runtime sau khi script đã ghi dữ liệu có thể đòi **đối soát**, không phải “điều kiện không đạt”.

## 10. Spring Data Redis: dùng `RedisScript` thay vì raw command

### 10.1. `DefaultRedisScript` trong một adapter

Spring Data Redis hỗ trợ thực thi Lua script qua `RedisTemplate`/`StringRedisTemplate`:

~~~java
import java.util.List;
import java.util.Objects;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

final class SpringDeviceCasAdapter {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<List> script;

    SpringDeviceCasAdapter(
            StringRedisTemplate redis,
            String luaSource) {
        this.redis = Objects.requireNonNull(redis);
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(luaSource);
        this.script.setResultType(List.class);
    }

    @SuppressWarnings("unchecked")
    List<?> executeRaw(
            String scopedDeviceKey,
            long expectedVersion,
            String expectedStatus,
            String nextStatus) {
        List<?> reply = redis.execute(
                script,
                List.of(scopedDeviceKey),
                Long.toString(expectedVersion),
                expectedStatus,
                nextStatus);

        if (reply == null || reply.size() != 2) {
            throw new IllegalStateException(
                    "Invalid or missing script response");
        }
        return reply;
    }
}
~~~

`luaSource` phải là một **resource tĩnh được ứng dụng kiểm soát**, không phải đoạn Lua người dùng gửi vào HTTP. Phần mapping `{code,version}` thành `CasOutcome` có thể dùng logic ở mục Lettuce; không đưa raw `List<?>` lên controller.

`StringRedisTemplate` dùng String serializers cho key và arguments. Khi dùng `RedisTemplate<K,V>` với serializer khác, nội dung byte của key/ARGV có thể khác kỳ vọng Lua. **Serializer là một phần của schema truy cập Redis**, phải có integration test.

### 10.2. Lưu ý về `RedisScriptExecutor`

Cơ chế Spring Data Redis thường có thể dùng SHA và fallback sang script source khi cần trong implementation, nhưng application **vẫn phải hiểu phân loại lỗi** và không tự xây vòng retry bao quanh mọi exception. Khi thay phiên bản Spring Data/driver hoặc sử dụng Redis Cluster, kiểm chứng đường thực thi, cách map reply và routing trong môi trường thật.

Trong pipeline hoặc transaction, một số Redis operations ở Spring có thể trả kết quả đặc biệt/null ở thời điểm queue lệnh; không giả định callback script luôn trả ngay `List` như lệnh synchronous độc lập.

### 10.3. Lua không thay repository abstraction đúng domain

Ứng dụng không nên gọi:

~~~java
redisTemplate.execute(arbitraryScriptFromRequest, keys, args);
~~~

Thay vào đó, thiết kế port:

~~~java
interface DeviceStatusPort {
    CasOutcome changeIfUnmodified(
            String tenantId,
            String deviceId,
            long expectedVersion,
            String expectedStatus,
            String nextStatus);
}
~~~

Adapter chịu trách nhiệm:

- Định dạng key namespace, version và codec.
- Gọi Lua script có resource/version rõ.
- Map kết quả và exception.
- Giới hạn kích thước request và deadline.
- Ghi metric/trace không lộ key nhạy cảm.

Use case chịu trách nhiệm authorization, state machine và idempotency của nghiệp vụ.

## 11. Retry, idempotency và kết quả chưa xác định

### 11.1. Timeout của client không dừng script đã bắt đầu

~~~mermaid
sequenceDiagram
    participant J as Java service
    participant R as Redis
    J->>R: EVAL CAS(expected=7, op-117)
    R->>R: version=8, status=MAINTENANCE
    R--xJ: Response bị mất
    Note over J: Timeout; không biết đã áp dụng hay chưa
    J->>R: Retry EVAL CAS(expected=7)
    R-->>J: Conflict, observed version=8
    Note over J: Conflict không chứng minh lần đầu thất bại
~~~

Với script rate limiter, retry một operation sau timeout có thể làm **tăng bộ đếm lần thứ hai**, khiến user bị từ chối sớm. Với script `LPOP`, retry có thể lấy **job khác**. Không thể đưa ra một quy tắc retry chung cho tất cả script.

### 11.2. Ba dạng xử lý

| Dạng thao tác | Ví dụ | Retry sau timeout |
| --- | --- | --- |
| Chỉ đọc | Script `HMGET` nhiều field | Có thể retry giới hạn nếu đáp ứng deadline và dữ liệu được phép stale |
| Idempotent theo cùng tham số và trạng thái | `SET` một giá trị xác định trong điều kiện phù hợp | Có thể retry với quy tắc version/TTL đã kiểm chứng |
| Non-idempotent | `INCRBY`, `ZINCRBY`, pop job, cấp phát tài nguyên | **Không** retry mù quáng; cần operation ID, dedup, đối soát |
| Conditional CAS | Đổi status/version khi expectedVersion khớp | Retry có thể trả conflict; cần xác định operation nào thắng |

Không đánh đồng “cùng một Lua script” với “cùng một operation” ở cấp nghiệp vụ. Một script có thể chạy nhiều lần hợp lệ với những operation ID khác nhau, nhưng cùng operation ID không được áp lặp nếu hợp đồng yêu cầu exactly-once effect.

### 11.3. Operation ID và receipt

Một phương án cho thao tác nhạy cảm là tạo `operationId` ổn định và lưu một receipt:

~~~text
operationId: reserve-factory-a-pump-07-req-117
payloadFingerprint: canonical hash của (tenant,device,action,quantity)
outcome: APPLIED/REJECTED
resourceVersion: 8
~~~

Khi request có cùng ID được gửi lại:

1. Kiểm tra receipt tại nguồn có thẩm quyền.
2. Nếu cùng fingerprint và đã hoàn tất, trả lại outcome trước.
3. Nếu cùng ID nhưng payload khác, từ chối.
4. Nếu receipt chưa rõ, đối soát bằng version/trạng thái và operation log.
5. Nếu receipt hết hạn hoặc bị evict, không được ngầm coi operation chưa từng diễn ra nếu nghiệp vụ cấm lặp.

Redis key TTL ngắn có thể phù hợp với dedup của rate limit hoặc tác vụ tạm thời; với thanh toán, sổ tồn kho hoặc giao dịch cần độ bền cao, cần thiết kế **nguồn có thẩm quyền và retention** theo yêu cầu, không tin dedup key cache có eviction làm bằng chứng vĩnh viễn.

### 11.4. Lỗi sau khi đã ghi một phần

Script **không có rollback tự động** nếu lệnh sau lỗi. Nếu script cập nhật hai key mà bước thứ hai gặp lỗi, client có thể nhận error, dữ liệu chỉ mới cập nhật một phần.

Hướng xử lý:

- Giảm số lệnh ghi và prevalidate tất cả điều kiện có thể.
- Ghi event/operation receipt đủ để **đối soát** theo version.
- Cấu hình memory, ACL, key type và schema có kiểm soát.
- Thiết kế job sửa chênh lệch khi index phụ bị lệch.
- Với invariant nhiều thực thể không thể chịu partial effect, chọn backend/transaction có bảo đảm thích hợp thay vì mặc định Lua sẽ rollback.

## 12. Bảo mật và giới hạn quyền dùng script

### 12.1. Không nhận Lua source từ caller bên ngoài

Redis Lua có quyền thao tác với các key/lệnh theo ACL của connection gọi nó. Cho phép user truyền raw Lua làm thành phần của API có thể mở đường đọc/ghi ngoài mục đích, tiêu tốn CPU hoặc thao tác key không được phép.

Nguyên tắc:

- Script được **review, version control và đóng gói** cùng ứng dụng.
- Caller chỉ được truyền **tham số nghiệp vụ đã validate**, không truyền tên lệnh Redis hoặc Lua expression tùy ý.
- `KEYS` được tạo từ namespace và tenant đáng tin cậy ở server.
- Áp Redis ACL tối thiểu; dùng TLS và secrets management.
- Có audit/metric script invocation theo tên operation, không log raw secret token hay payload nhạy cảm.
- Hạn chế độ dài `ARGV`, số key, số request đồng thời và script result size.

### 12.2. Tenant scoping phải nằm trong key construction

~~~java
static String keyForDevice(String tenantId, String deviceId) {
    if (!tenantId.matches("[a-z0-9-]{1,40}")
            || !deviceId.matches("[a-zA-Z0-9-]{1,80}")) {
        throw new IllegalArgumentException("Invalid identifier");
    }
    return "device:" + tenantId + ":" + deviceId;
}
~~~

Đây chỉ là **minh họa validate cú pháp**; trong production, tenant được lấy từ security context chứ không lấy trực tiếp từ trường `tenantId` mà client có thể giả mạo. Nếu ID cho phép Unicode hoặc dấu phân cách, cần thiết kế encoding/escaping không tạo key collision.

Khi sử dụng hash tag trong Cluster, không dùng dấu ngoặc nhọn `{...}` từ input chưa được kiểm soát để tránh thay đổi slot ngoài dự kiến.

### 12.3. Lua script không bypass được nhu cầu authorization

Script CAS chỉ biết version và status; nó không biết người gọi có quyền đổi từ `ACTIVE` sang `DISABLED` hay không, trừ khi application đã kiểm tra và/hoặc đưa điều kiện truy cập có thể xác minh vào mô hình nguồn.

Không đưa `userId` trong `ARGV` rồi mặc nhiên coi là quyền hợp lệ: client có thể làm giả nếu Java không xác thực. Với thao tác an toàn quan trọng, quyết định authorization cần dựa trên nguồn đủ mới, không phải một Redis cache đang trễ.

## 13. Quan sát hiệu năng và xử lý script chậm

### 13.1. Đo cả script và backend

Một Java API chỉ đo thời gian `EVAL` có thể bỏ sót việc phần lớn thời gian là chờ connection hoặc mạng. Cần nhìn từ nhiều phía:

| Chỉ số | Mục đích |
| --- | --- |
| Script duration ở client p50/p95/p99 | Trải nghiệm latency của API |
| Redis SLOWLOG | Lệnh nào chạy chậm phía server |
| Redis LATENCY/monitoring phù hợp | Phát hiện event loop bị chặn |
| Client command timeout count | Đếm những yêu cầu không có reply đúng hạn |
| Redis CPU và memory | Phát hiện script CPU-bound hoặc OOM |
| Command throughput theo loại script | Phân bố tải |
| `NOSCRIPT` count | Script cache miss, deploy/failover |
| Business conflict count | Xung đột CAS không phải lỗi server |
| Unknown write outcome count | Nhu cầu đối soát sau timeout |
| Replica lag/Cluster slot load | Stale reads và hot slot |

Không dùng raw `deviceId`, tenant ID, Redis key hay script payload làm metric label cardinality cao. Gắn nhãn theo `scriptName`, `scriptVersion`, `operationType`, `outcomeKind` và backend/cluster group phù hợp.

### 13.2. Lệnh chẩn đoán có kiểm soát

~~~redis
SLOWLOG GET 10
INFO commandstats
INFO memory
INFO replication
~~~

Các lệnh này cung cấp thông tin quan sát tùy version/quyền ACL. Không dùng `MONITOR` liên tục trong production chỉ để debug script: nó có thể tạo tải và làm lộ nội dung lệnh/đối số. Chọn telemetry và sampling phù hợp với chính sách dữ liệu.

### 13.3. Khi script bị báo busy

Quy trình vận hành:

1. Nhận diện script/version và client workload gây nghẽn qua telemetry.
2. Xác định script **chỉ đọc** hay đã thực hiện lệnh ghi; không đưa ra hành động kill mù quáng.
3. Áp dụng runbook Redis tương ứng để phục hồi dịch vụ, có cân nhắc mất dữ liệu và replication.
4. Sau phục hồi, **đối soát outcome của các thao tác ghi có thể chưa rõ**.
5. Sửa nguyên nhân: thuật toán O(N), input không giới hạn, hot key, `HGETALL`/`SMEMBERS`, thiếu cận thời gian.
6. Cập nhật SLO, test stress và circuit breaker ở Java.

Điểm quan trọng: nâng client timeout không chữa được script có vòng lặp vô hạn; nó chỉ khiến client chờ lâu hơn trong khi Redis vẫn bị chặn.

## 14. Kiểm thử Lua script trên Redis thật

### 14.1. Ma trận hành vi tối thiểu

| Kịch bản | Kỳ vọng |
| --- | --- |
| CAS version đúng + trạng thái đúng | Reply applied; version tăng đúng 1; status mới |
| Hai client cùng expectedVersion | Chỉ một thao tác applied |
| CAS version stale | Conflict, không ghi đè |
| Hash không tồn tại | Missing, không tự tạo Hash |
| Hash thiếu version/status | Malformed, không sửa |
| Key cùng tên nhưng sai Redis type | Error rõ; không giả conflict |
| Lua version quá lớn/sai định dạng | Error trước khi ghi |
| Script rate limit dưới ngưỡng | Allowed, counter tăng, TTL có |
| Rate limit vượt ngưỡng | Rejected, counter không tăng |
| Bucket mới | Hạn mức bắt đầu lại theo policy |
| Key rate limit có sai type/không TTL | Schema error, không tự xóa |
| Hai key khác slot trong Cluster | Không tự chạy transaction xuyên slot |
| `NOSCRIPT` sau flush/failover test | Load/fallback có kiểm soát |
| Client timeout sau khi EVAL đã thực hiện | Outcome unknown, không retry mù |
| Script lỗi sau một lệnh ghi | Xác nhận **không có rollback tự động** |
| Script gọi `SMEMBERS` trên big Set | Benchmark/guard chỉ trong test cô lập |
| Lua CAS có `KEYS` của tenant khác | Bị chặn ở authorization/key construction |

### 14.2. Integration test cần Redis thật

Unit test mock `redis.eval(...)` có thể giúp kiểm tra mapper reply `[1,8] -> Applied(8)`, nhưng **không chứng minh** script atomic, xử lý key type, TTL, Redis Cluster routing, error-after-write hoặc thời gian bị chặn.

Chạy test với Redis instance/container cô lập:

1. Tạo key theo namespace riêng của từng test.
2. Nạp script thật, gọi qua client Java thực.
3. Assert **trạng thái Redis cuối** chứ không chỉ mã reply.
4. Có test hai connection cùng gửi CAS version 7.
5. Test `EVALSHA` khi cache chứa và khi script chưa được load.
6. Test TTL và hết hạn theo khoảng thời gian có buffer hợp lý.
7. Nếu production có Redis Cluster, chạy thêm test same-slot/cross-slot trên topology tương ứng.
8. Dọn đúng key test; không gọi `FLUSHALL`/`FLUSHDB` trên Redis dùng chung.

### 14.3. Phác thảo JUnit cạnh tranh

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

interface DeviceCasFixture {
    void seed(String key, String status, long version);
    CasOutcome change(
            String key, long expectedVersion,
            String expectedStatus, String nextStatus);
    long currentVersion(String key);
    void cleanupOwnKeys();
}

abstract class RedisCasContractTest {
    protected abstract DeviceCasFixture fixture();

    @Test
    void exactlyOneOfTwoConcurrentWritersWins() throws Exception {
        DeviceCasFixture redis = fixture();
        String key = "test:redis-cas:device-117";
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger wins = new AtomicInteger();

        try {
            redis.seed(key, "ACTIVE", 7L);
            Callable<Void> changeToMaintenance = () -> {
                ready.countDown();
                start.await();
                if (redis.change(key, 7L, "ACTIVE", "MAINTENANCE")
                        instanceof CasApplied) {
                    wins.incrementAndGet();
                }
                return null;
            };
            Callable<Void> changeToDisabled = () -> {
                ready.countDown();
                start.await();
                if (redis.change(key, 7L, "ACTIVE", "DISABLED")
                        instanceof CasApplied) {
                    wins.incrementAndGet();
                }
                return null;
            };

            Future<Void> a = pool.submit(changeToMaintenance);
            Future<Void> b = pool.submit(changeToDisabled);
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            a.get(10, TimeUnit.SECONDS);
            b.get(10, TimeUnit.SECONDS);
            assertEquals(1, wins.get());
            assertEquals(8L, redis.currentVersion(key));
        } finally {
            start.countDown();
            pool.shutdownNow();
            redis.cleanupOwnKeys();
        }
    }
}
~~~

Đây là **abstract integration contract test**: cần subclass cung cấp fixture Redis riêng và connection thật. Nó kiểm tra hai write cạnh tranh trên cùng version, không giả lập hai request cùng đọc một snapshot ở Java vì script làm điều kiện kiểm tra **trực tiếp tại Redis**.

### 14.4. Kiểm thử hiệu năng một cách an toàn

Không đưa script chứa vòng lặp vô hạn lên production để “thử `lua-time-limit`”. Trong môi trường test cô lập, đo:

- Script CAS một key khi có nhiều request cạnh tranh.
- Script multi-key với số key **hữu hạn**.
- Thời gian p95/p99 và throughput khi tăng concurrency.
- Tác động lên một lệnh `PING`/`GET` nhỏ đồng thời với script chậm nhưng có cận.
- Memory usage khi payload và collection kích thước tăng.

Kỳ vọng script giữ một **ngân sách thực thi nhỏ** tương ứng SLO của Redis. Không đặt con số mục tiêu cố định cho mọi hệ; nó phụ thuộc kích thước key, CPU, topology, lượng traffic và latency budget.

## 15. Tình huống tổng hợp: đồng thời cập nhật thiết bị và chỉ mục cảnh báo

Ứng dụng Java quản lý 100.000 thiết bị:

- MongoDB là nguồn hồ sơ và version có thẩm quyền.
- Redis Hash chứa trạng thái thiết bị gần thời gian thực.
- Redis Set lưu ID thiết bị đang cảnh báo.
- Redis Sorted Set lưu `lastHeartbeatAt` theo epoch milliseconds.
- Cassandra lưu telemetry dài hạn.
- Neo4j lưu quan hệ thiết bị–khu vực–nhân viên bảo trì.

Yêu cầu:

1. Khi thiết bị chuyển từ `ACTIVE` sang `MAINTENANCE`, hai Java instance không được cùng ghi đè trạng thái từ version cũ.
2. Redis Set cảnh báo phải được cập nhật tương ứng nếu chọn duy trì index cùng Hash.
3. Script phải có giới hạn về số key, CPU và memory.
4. Timeout không được làm dịch vụ tự tăng version hoặc gửi command hai lần.
5. MongoDB và Redis có thể không cập nhật cùng lúc; thao tác điều khiển quan trọng không được dựa vào cache stale.

### 15.1. Cách chọn cơ chế

| Nhu cầu | Cơ chế |
| --- | --- |
| Đổi một status nếu version còn khớp | Lua CAS một Hash hoặc native conditional design phù hợp |
| Đổi Hash và membership Set cùng slot | Lua multi-key với prevalidation, hoặc WATCH/MULTI |
| Một key tăng counter | `INCRBY`/`HINCRBY` trực tiếp, không cần Lua |
| Rate limit gắn TTL tại lần tạo key | Lua fixed-window ngắn có cận, hoặc lệnh/giải pháp tương đương đã kiểm chứng |
| Lưu trạng thái nguồn vào MongoDB rồi cập nhật Redis | Source CAS + outbox/event consumer, chấp nhận projection lag |
| Đồng bộ MongoDB/Cassandra/Neo4j theo cùng một transaction | Không thể được Lua ở Redis bảo đảm; cần kiến trúc transaction/workflow khác |
| Xử lý job có ACK/pending/recovery | Cân nhắc Redis Streams hoặc broker phù hợp thay List pop thô |

### 15.2. Luồng thiết kế khi MongoDB là nguồn

~~~mermaid
flowchart LR
    J[Java application] --> M[(MongoDB source)]
    M --> O[Outbox / change events]
    O --> C[Version-aware consumer]
    C --> H[(Redis Hash)]
    C --> S[(Redis Set)]
    C --> Z[(Redis ZSet)]
    O --> D[(Cassandra telemetry)]
    O --> N[(Neo4j graph)]
~~~

Khi MongoDB chịu trách nhiệm bảo vệ invariant, việc dùng Lua Redis để sửa một projection **không biến Redis thành nguồn sự thật**. Consumer cần `entityId`, `tenantId`, version/generation và idempotency để không áp lại sự kiện cũ. Nếu `DeviceDeleted(v12)` đến trước `DeviceUpdated(v11)`, cần tombstone/version hoặc rebuild để không tạo lại thiết bị đã xóa.

### 15.3. Câu hỏi vận dụng

1. Vì sao `HGET version` trong Java rồi `HSET status` vẫn có lost update dù mỗi lệnh Redis nguyên tử?
2. Script CAS trả conflict sau khi caller đã timeout lần trước: có chứng minh lần trước thất bại không?
3. Một script `INCR counter` rồi `HSET hash` gặp `WRONGTYPE` ở lệnh sau: counter có được rollback không?
4. Tại sao `lua-time-limit=5000` không phải cam kết script tự dừng ở đúng 5 giây?
5. Vì sao script Lua phải biết danh sách key qua `KEYS`, đặc biệt khi sử dụng Redis Cluster?
6. Hash tag `{factory-a}` giúp gì và gây rủi ro gì cho tenant lớn?
7. Tại sao rate limiter nên có TTL gắn với key bucket và cần xử lý eviction?
8. Sự khác nhau giữa lỗi `NOSCRIPT` và timeout sau khi gửi `EVALSHA` là gì?
9. Script Lua có thể gọi MongoDB để cập nhật hồ sơ trong cùng transaction không?
10. Tại sao `SMEMBERS` trong một script có nguy cơ lớn hơn `SISMEMBER`?
11. Khi nào nên dùng Redis Functions thay `EVALSHA`, và giới hạn tài nguyên có thay đổi về bản chất không?
12. Dùng unit test mock trả `[1,8]` có đủ chứng minh atomicity của CAS hay không?

### 15.4. Đáp án gợi ý

- **Câu 1:** hai request có thể cùng đọc phiên bản cũ rồi cùng ghi; script kiểm tra và sửa tại Redis trong một lượt thực thi không bị xen lệnh.
- **Câu 2:** không. Có thể chính request timeout trước đã được áp dụng. Cần operation ID/receipt hoặc đối soát nguồn.
- **Câu 3:** không tự động. Script không rollback đầy đủ khi lệnh sau gặp runtime error.
- **Câu 4:** đó là ngưỡng quản trị/cảnh báo busy-script theo Redis, không phải timer rollback và kill tự động an toàn mọi trường hợp.
- **Câu 5:** để định nghĩa phạm vi key cho routing/Cluster và tránh truy cập key động ngoài hợp đồng.
- **Câu 6:** cùng slot cho multi-key operation; đổi lại có thể gây hot slot, giảm phân tán tải.
- **Câu 7:** TTL giới hạn vòng đời bucket; eviction sớm có thể làm mất counter và cho phép thêm request.
- **Câu 8:** `NOSCRIPT` cho biết node chưa có script đã định danh, có thể fallback source có kiểm soát; timeout thì không biết đã chạy/ghi chưa.
- **Câu 9:** không. Lua chạy ở Redis, không tạo transaction ACID xuyên MongoDB/Cassandra/Neo4j.
- **Câu 10:** `SMEMBERS` tải toàn tập O(N), chiếm CPU/memory và chặn Redis lâu; `SISMEMBER` kiểm tra trực tiếp một member.
- **Câu 11:** Functions hữu ích khi cần quản lý thư viện server-side, nhưng vẫn chịu giới hạn CPU, memory, key slot và semantics atomic/error.
- **Câu 12:** không. Cần integration test trên Redis thật, hai connection đồng thời và kiểm tra dữ liệu cuối.

## 16. Checklist trước khi đưa Lua script vào production

1. **Xác định invariant** và lý do một lệnh Redis đơn lẻ chưa đủ.
2. **Giữ script nhỏ**; ưu tiên O(1) hoặc số thao tác có cận rõ.
3. **Truyền tất cả tên key qua `KEYS`**, giá trị qua `ARGV`; không tự tạo key động từ dữ liệu caller.
4. **Validate input trước khi ghi**: số đối số, schema, kiểu key, version, range, status.
5. **Không giả định rollback** khi script gặp runtime error sau một lệnh ghi.
6. **Không dùng vòng lặp vô hạn/không cận**, `KEYS`, `SMEMBERS`, `HGETALL` trên big key trong script.
7. **Giới hạn request size, reply size, số key, memory và concurrency** ở Java.
8. **Hiểu `lua-time-limit`**, timeout client và sự khác biệt với kill/rollback.
9. **Đảm bảo các key multi-key nằm cùng Redis Cluster hash slot**; đo hot slot.
10. **Quản lý script source/version** tĩnh cùng ứng dụng, không chấp nhận Lua source tùy ý qua API.
11. **Dùng `EVALSHA` với đường khôi phục `NOSCRIPT`** nếu áp dụng script cache.
12. **Giữ response contract cố định**, ánh xạ applied/conflict/missing/schema-error.
13. **Không retry script non-idempotent mù quáng** sau timeout; có operation ID và cơ chế đối soát.
14. **Tách Redis cache/projection khỏi nguồn có thẩm quyền** khi nghiệp vụ cần độ bền mạnh.
15. **Áp tenant scoping, ACL và TLS**, không log secrets hoặc raw payload nhạy cảm.
16. **Quan sát p95/p99, SLOWLOG, CPU, memory, replica lag và conflict metrics**.
17. **Test với Redis thật** cho concurrency, wrongtype, TTL, error-after-write và script cache miss.
18. **Nếu có Cluster**, test cross-slot và failover với topology tương ứng production.
19. **Có runbook cho busy script** và kế hoạch đối soát write outcome chưa rõ.
20. **Xem xét kiến trúc khác** nếu cần rollback mạnh, giao dịch xuyên kho hoặc xử lý tác vụ dài.

## Kết luận

Lua script là công cụ mạnh của Redis để **kiểm tra điều kiện và thực hiện một nhóm lệnh không bị request khác xen vào**. Trong Java, nó hữu ích cho CAS theo version, cập nhật một Hash cùng index phụ hoặc gắn bộ đếm rate limit với TTL. Nhưng **nguyên tử về lịch thực thi không phải rollback khi gặp lỗi**, không đồng nghĩa dữ liệu bền trên mọi replica, và không tạo giao dịch xuyên Redis–MongoDB–Cassandra–Neo4j. Mỗi script phải có phạm vi `KEYS` rõ, tham số `ARGV` hợp lệ, thuật toán có cận nhỏ, response contract kiểm thử được và chính sách retry/idempotency an toàn. Chọn `EVAL`/`EVALSHA` hoặc Redis Functions dựa trên nhu cầu triển khai, nhưng luôn kiểm soát CPU, memory, timeout, Cluster hash slot và khả năng đối soát. **Chỉ dùng Lua cho phần thật sự cần nguyên tử tại Redis; giữ phần xử lý nặng, authorization và phối hợp nhiều kho ở đúng tầng kiến trúc.**
