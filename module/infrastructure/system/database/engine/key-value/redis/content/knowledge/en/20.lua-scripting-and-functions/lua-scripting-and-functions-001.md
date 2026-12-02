# Bài toán cần thực thi logic gần dữ liệu

## 1. Bối cảnh: tại sao đôi khi một chuỗi lệnh Redis vẫn chưa đủ?

Redis nổi bật với những thao tác nhanh trên String, Hash, Set, Sorted Set, Streams và các cấu trúc dữ liệu chuyên biệt. Trong ứng dụng Java, các lệnh như `GET`, `SET`, `INCR`, `HSET`, `ZADD` và `EXPIRE` thường đủ để xử lý những thao tác đơn giản. Nhưng nhiều yêu cầu nghiệp vụ có dạng **đọc trạng thái → kiểm tra điều kiện → cập nhật một hoặc nhiều khóa → trả kết quả**.

Ví dụ một dịch vụ đặt hàng muốn bán đúng một vé còn tồn kho:

~~~text
Đọc số vé còn: GET event:42:stock
Nếu số vé > 0:
    DECR event:42:stock
    trả thành công
Ngược lại:
    trả hết vé
~~~

Nếu hai tiến trình Java cùng thực hiện chuỗi trên, cả hai có thể đọc thấy còn một vé. Sau đó cả hai cùng giảm bộ đếm, khiến tồn kho thành `-1`. Từng lệnh Redis đơn lẻ đã thực thi nguyên tử, nhưng **toàn bộ quyết định gồm nhiều lệnh chưa nguyên tử**.

Một số bài toán khác:

- Chỉ tăng bộ đếm nếu chưa vượt quota, và đặt TTL đúng khi tạo cửa sổ.
- Chỉ xóa khóa khóa phân tán nếu token sở hữu còn khớp.
- Chuyển một đơn vị hạn mức từ khóa nguồn sang khóa đích nếu đủ số dư.
- Cập nhật nhiều cấu trúc Redis cùng lúc sao cho không ai nhìn thấy trạng thái giữa chừng.
- Thực hiện kiểm tra phiên bản rồi ghi dữ liệu để tránh lost update.

Redis cung cấp **Lua scripting** và **Redis Functions** để đặt một phần logic ngắn, có giới hạn, **gần nơi dữ liệu nằm**. Bài này tập trung vào câu hỏi **khi nào cần làm như vậy, được lợi gì và giới hạn ở đâu**, thay vì cho rằng mọi xử lý nghiệp vụ đều nên chuyển vào Redis.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện thao tác *check-then-act* bị race condition nếu tách thành nhiều lệnh.
2. Phân biệt tính nguyên tử của một lệnh, pipelining, transaction và Lua/Functions.
3. Viết script Lua ngắn với `KEYS`, `ARGV`, `redis.call` và `EVAL`.
4. Dùng ví dụ tồn kho, quota và release lock để quyết định khi nào nên thực thi gần dữ liệu.
5. Hiểu tại sao script nguyên tử **không** tự rollback, không biến Redis thành transaction coordinator với hệ thống ngoài.
6. Biết vai trò của `EVALSHA`, `SCRIPT LOAD`, `FUNCTION LOAD` và `FCALL`.
7. Thiết kế key cùng hash slot, giám sát thời gian chạy, ACL và xử lý retry với Java.

## 2. Logic gần dữ liệu nghĩa là gì?

*Logic gần dữ liệu* (*data-local logic*) là đặt đoạn xử lý có tương tác với những khóa Redis **bên phía server Redis**, thay vì gửi nhiều lệnh độc lập qua mạng rồi quyết định tại JVM.

So sánh:

~~~text
Cách A — Java điều phối từng lệnh:

Java service                 Redis
     | ---- GET stock ------> |
     | <--- "1" ------------- |
     | [Java kiểm tra > 0]    |
     | ---- DECR stock -----> |
     | <--- 0 --------------- |

Cách B — Redis thực hiện check-and-update:

Java service                 Redis
     | ---- EVAL ----------- >|
     |                        | GET stock
     |                        | kiểm tra điều kiện
     |                        | DECRBY stock
     | <--- result ----------- |
~~~

Trong cách B, Java gửi tham số và nhận kết quả cuối; Redis thực thi đoạn logic nội bộ như một thao tác không bị lệnh Redis thông thường của client khác xen vào giữa.

### Hai lợi ích chính

**1. Nguyên tử đối với trạng thái Redis liên quan.** Những quyết định phụ thuộc vào trạng thái hiện tại có thể được kiểm tra và cập nhật trong một lần thực thi server-side.

**2. Giảm round trip.** Một lời gọi tới Redis có thể thay nhiều vòng gửi lệnh–chờ phản hồi giữa ứng dụng và Redis.

### Những thứ không tự được cải thiện

- Script chạy lâu có thể **làm Redis chậm hơn**, không nhanh hơn.
- Logic khó kiểm thử/debug vẫn khó dù chạy bên Redis.
- Tác động sang HTTP, SQL, Kafka hay dịch vụ thanh toán **không tự trở thành nguyên tử**.
- Việc gọi script thành công không đồng nghĩa dữ liệu đã bền vững trên mọi replica.
- Script không thay thế thiết kế key, giới hạn tài nguyên, kiểm tra ACL hoặc xử lý idempotency.

## 3. Nguyên tử của một lệnh khác nguyên tử của nhiều lệnh

Trong Redis, một lệnh như:

~~~redis
INCR counter:requests
~~~

được server thực hiện như một lệnh nguyên tử đối với các tác vụ Redis khác. Hai client cùng `INCR` một key sẽ không bị mất một lần tăng do read–modify–write phía Java.

Ngược lại:

~~~text
GET counter:requests
if value < limit:
    INCR counter:requests
~~~

không nguyên tử vì hai lệnh là hai yêu cầu độc lập.

Ví dụ hai client:

| Thời điểm | Client A | Client B | Tồn tại Redis |
|---|---|---|---:|
| T0 | `GET quota` → 9 | | 9 |
| T1 | | `GET quota` → 9 | 9 |
| T2 | Kiểm tra 9 < 10 | Kiểm tra 9 < 10 | 9 |
| T3 | `INCR quota` → 10 | | 10 |
| T4 | | `INCR quota` → 11 | 11 |

Quota được đặt 10 nhưng hai client đều cho phép request. Lỗi xảy ra **không phải vì INCR không nguyên tử**, mà vì điều kiện kiểm tra đã được thực hiện **ngoài cùng một vùng nguyên tử** với hành động tăng.

### Nhận diện một thao tác cần check-and-act

Nếu yêu cầu có dạng:

~~~text
Nếu [đọc một hoặc nhiều key] thỏa [điều kiện nghiệp vụ],
thì [ghi một hoặc nhiều key],
nếu không [trả trạng thái từ chối].
~~~

hỏi ngay: *Có client khác có thể sửa những key này giữa lúc đọc và ghi hay không?* Nếu có, phải xem xét lệnh Redis nguyên tử chuyên dụng, transaction với điều kiện hoặc Lua/Functions.

## 4. Không phải mọi bài toán đều cần Lua

Trước khi viết script, hãy tìm **lệnh Redis có sẵn** cho cùng ý định:

| Yêu cầu | Có thể dùng ngay | Có cần Lua? |
|---|---|---|
| Tăng bộ đếm 1 đơn vị | `INCR` | Thường không |
| Thêm member nếu chưa có | `SADD` | Thường không |
| Tạo lock token nếu khóa chưa tồn tại và có TTL | `SET key token NX PX ttl` | Thường không |
| Chỉ cập nhật String khi thỏa điều kiện NX/XX | `SET ... NX/XX` | Thường không |
| Chuyển member giữa hai Set | `SMOVE` | Thường không |
| Tăng score của member | `ZINCRBY` | Thường không |
| Xóa key bằng token nếu server có lệnh so sánh rồi xóa phù hợp | API native theo version | Cân nhắc native trước |
| Nếu stock đủ thì giảm và ghi idempotency marker | Check-and-update nhiều bước | Lua/Function có thể phù hợp |
| Chỉ tăng quota khi chưa đạt hạn mức, kèm TTL | Nhiều bước phụ thuộc nhau | Lua/Function có thể phù hợp |
| Trừ số dư ở A, cộng vào B nếu A đủ | Nhiều key và điều kiện | Lua/Function hoặc giải pháp chuyên biệt |
| Gọi HTTP thanh toán rồi cập nhật Redis/SQL | Nhiều hệ thống độc lập | Không thể giải quyết toàn bộ bằng Lua Redis |

**Quy tắc:** lệnh built-in càng đơn giản, được Redis tối ưu sẵn và có ngữ nghĩa đúng thì càng nên ưu tiên nó. Viết script cho một `INCR` thường chỉ tăng chi phí bảo trì.

## 5. Lua scripting và Redis Functions khác nhau ở vòng đời mã

Redis có hai hướng chủ đạo chạy mã Lua phía server:

### Lua scripting

Ứng dụng gửi source Lua qua `EVAL`, hoặc gọi script đã được nạp/cached theo SHA1 bằng `EVALSHA`. Script thường thuộc về code triển khai của ứng dụng.

~~~text
EVAL script numkeys [key ...] [arg ...]
EVALSHA sha1 numkeys [key ...] [arg ...]
~~~

### Redis Functions

Ứng dụng/đơn vị vận hành nạp một **function library** có tên bằng `FUNCTION LOAD`; client gọi function đã đăng ký bằng `FCALL` hoặc `FCALL_RO` khi phù hợp. Redis Functions được giới thiệu từ **Redis 7.0**, có vòng đời quản lý, lưu bền và triển khai khác script cache.

~~~text
FUNCTION LOAD [REPLACE] <library-source>
FCALL function numkeys [key ...] [arg ...]
FCALL_RO function numkeys [key ...] [arg ...]
~~~

| Tiêu chí | Lua qua EVAL/EVALSHA | Redis Functions |
|---|---|---|
| Định danh mã | Source hoặc SHA1 của script | Tên function trong library |
| Triển khai mã | Ứng dụng có thể gửi cùng request; cache script không bền vững | Nạp/cập nhật library có quản lý |
| Gọi từ Java | `EVAL` hoặc `EVALSHA` | `FCALL` |
| Khả năng lưu sau restart | Không được dựa vào script cache như kho mã bền vững | Function library là một phần trạng thái Redis và được persistence/replication phù hợp |
| Vấn đề khi rollout | Phải xử lý mã script và `NOSCRIPT` | Quản lý version library và rollout đồng bộ |
| Atomicity của lần gọi | Có | Có |

**Không hiểu Functions như một cách đưa toàn bộ backend Java lên Redis.** Nó thích hợp cho những thao tác server-side tương đối ngắn, rõ ràng, tập trung vào dữ liệu của Redis.

## 6. Cú pháp EVAL và vai trò của KEYS/ARGV

Lời gọi cơ bản:

~~~text
EVAL "<Lua script>" numkeys key1 ... keyN arg1 ... argM
~~~

Trong Lua:

- `KEYS[1]` ... `KEYS[N]` chứa **danh sách tên khóa Redis** được khai báo ở vị trí `key`.
- `ARGV[1]` ... `ARGV[M]` chứa **tham số dữ liệu** của lời gọi.
- Chỉ số bảng Lua **bắt đầu từ 1**, không từ 0.
- `numkeys` là **số key được truyền**, không phải tổng số tham số và không phải số field.

Ví dụ một script trả thông tin đầu vào:

~~~redis
EVAL "return {KEYS[1], ARGV[1], ARGV[2]}" 1 lab:lua:demo "hello" "42"
~~~

Kết quả có ba phần theo thứ tự: tên key `lab:lua:demo`, String `hello` và String `42`.

### Vì sao Redis tách KEYS và ARGV?

Redis cần biết **những key mà script sẽ truy cập**. Điều này đặc biệt quan trọng với Redis Cluster, nơi key thuộc các hash slot và lệnh liên quan nhiều key thường cần cùng slot.

Không giấu tên key trong `ARGV` chỉ vì tiện ghép chuỗi:

~~~lua
-- Không nên: tự suy ra tên key từ dữ liệu tùy ý.
local key = "cart:" .. ARGV[1]
return redis.call("GET", key)
~~~

Thay bằng:

~~~lua
-- Tốt hơn: tên key được caller khai báo tường minh.
local key = KEYS[1]
return redis.call("GET", key)
~~~

Ứng dụng xác định đúng key, quyền truy cập và khả năng cùng hash slot **trước khi gọi**. `ARGV` chỉ nên mang số lượng, giới hạn, token hoặc tham số nghiệp vụ.

## 7. redis.call và redis.pcall

Script Lua gọi Redis thông qua API server-side:

~~~lua
local value = redis.call("GET", KEYS[1])
return value
~~~

`redis.call` thực hiện lệnh và **đưa lỗi Redis thành lỗi của script**, nếu không được xử lý. `redis.pcall` trả lỗi dưới dạng giá trị mà Lua có thể kiểm tra:

~~~lua
local reply = redis.pcall("GET", KEYS[1])
if type(reply) == "table" and reply.err then
    return redis.error_reply(reply.err)
end
return reply
~~~

### Khi nào dùng mỗi API?

- `redis.call`: mặc định khi lỗi phải làm thao tác thất bại; code ngắn, rõ.
- `redis.pcall`: khi có chính sách xử lý một lỗi Redis cụ thể và trả kết quả có cấu trúc.

**Không dùng pcall để nuốt mọi lỗi**. Nếu một lệnh ghi dữ liệu lỗi sau khi script đã ghi key khác, việc trả thành công giả làm che mất trạng thái không nhất quán. Cần validate đầu vào và điều kiện trước khi ghi.

### Giá trị trả về của Redis và Lua

Redis Lua có quy tắc chuyển đổi giữa phản hồi Redis và kiểu Lua. Ví dụ `GET` trên key thiếu trả dạng `false` trong script theo phiên bản thường gặp; nó khác với String `"false"`. Các số truyền vào qua `ARGV` là **String**, phải dùng `tonumber` rồi kiểm tra.

~~~lua
local quantity = tonumber(ARGV[1])
if not quantity or quantity ~= math.floor(quantity) or quantity <= 0 then
    return redis.error_reply("ERR quantity must be a positive integer")
end
~~~

Không mặc định `ARGV[1]` là Lua number chỉ vì Java đã truyền `"5"`.

## 8. Case study 1: trừ tồn kho an toàn khi nhiều client cùng mua

Giả sử Redis lưu số vé còn lại ở String:

~~~redis
SET lab:lua:event:42:stock 2
~~~

Yêu cầu nghiệp vụ:

1. Nếu stock không tồn tại: trả trạng thái cấu hình thiếu.
2. Nếu quantity không hợp lệ: từ chối.
3. Nếu stock ít hơn quantity: không thay đổi.
4. Nếu stock đủ: trừ một lần và trả stock mới.

Một script ngắn:

~~~lua
-- KEYS[1]: key tồn kho.
-- ARGV[1]: số lượng cần trừ (chuỗi số nguyên dương).
local quantity = tonumber(ARGV[1])
if not quantity or quantity ~= math.floor(quantity) or quantity <= 0 then
    return redis.error_reply("ERR invalid quantity")
end

local raw = redis.call("GET", KEYS[1])
if not raw then
    return {-1, -1} -- key tồn kho chưa có
end

local stock = tonumber(raw)
if not stock or stock ~= math.floor(stock) or stock < 0 then
    return redis.error_reply("ERR invalid stock value")
end
if stock < quantity then
    return {0, stock} -- không đủ; không ghi
end

local newStock = redis.call("DECRBY", KEYS[1], quantity)
return {1, newStock} -- trừ thành công
~~~

Trong Redis, cần truyền **nguyên source script** làm một đối số `EVAL` (hoặc nạp script rồi gọi `EVALSHA`). Ví dụ CLI rút gọn dùng cùng logic cho một vé:

~~~redis
EVAL "local n=tonumber(ARGV[1]); if not n or n<=0 or n~=math.floor(n) then return redis.error_reply('ERR bad quantity') end; local raw=redis.call('GET',KEYS[1]); if not raw then return {-1,-1} end; local stock=tonumber(raw); if not stock or stock<0 or stock~=math.floor(stock) then return redis.error_reply('ERR bad stock') end; if stock<n then return {0,stock} end; return {1,redis.call('DECRBY',KEYS[1],n)}" 1 lab:lua:event:42:stock 1
~~~

Đáp án của script:

| Mã phần tử đầu | Ý nghĩa | Phần tử thứ hai |
|---:|---|---|
| `1` | Trừ thành công | Stock mới |
| `0` | Không đủ tồn kho | Stock hiện có |
| `-1` | Không có key tồn kho | `-1` |

### Vì sao ví dụ này an toàn hơn GET rồi DECRBY từ Java?

Trong một lần EVAL, Redis thực hiện **đọc, kiểm tra và giảm tồn kho** mà không xen lệnh client khác vào giữa. Hai client đồng thời muốn mua khi còn một vé: chỉ một lần giảm có thể thỏa điều kiện; lần còn lại nhìn thấy stock đã thay đổi và bị từ chối.

**Giới hạn:** mã nguồn/script phải được triển khai đáng tin, key đúng loại và giá trị nằm trong miền số nguyên phù hợp. Redis dùng số nguyên có dấu 64-bit cho các lệnh như `DECRBY`, trong khi Lua dùng number theo quy tắc runtime Lua; với số cực lớn cần kiểm tra giới hạn chặt, tránh rounding/sai số và lỗi overflow khi ghi.

## 9. Atomicity không bao gồm thanh toán và database ngoài Redis

Trừ tồn kho Redis thành công không có nghĩa khách đã trả tiền thành công:

~~~text
Redis: giảm tồn kho từ 2 xuống 1
       |
       v
Payment API: timeout, không rõ đã trừ tiền hay chưa
       |
       v
Java: không thể "rollback" toàn bộ hệ thống bằng EVAL
~~~

Script Redis có thể nguyên tử đối với trạng thái Redis mà nó truy cập, nhưng **không phải distributed transaction** giữa Redis, SQL, Kafka và nhà cung cấp thanh toán.

Khi tồn kho là dữ liệu có thẩm quyền, cân nhắc mô hình:

- Database transaction có ràng buộc tồn kho.
- Reservation có TTL và trạng thái bù (*compensating action*).
- Outbox/inbox cho thông điệp và retry có idempotency.
- Redis làm bộ tăng tốc, pre-check hoặc cache thay vì nguồn duy nhất khi yêu cầu độ bền/kiểm toán cao.

Chuyển logic check-and-update sang Lua xử lý **một race condition ở Redis**, không chứng minh cả quy trình đặt hàng chính xác từ đầu đến cuối.

## 10. Case study 2: giới hạn số request trong một cửa sổ

Giả sử API cho phép tối đa 10 request/phút cho mỗi user. Logic Java ngây thơ:

~~~text
count = GET rate:user:42:minute:123
if count < 10:
    INCR key
    if count == 0: EXPIRE key 60
    allow
else:
    deny
~~~

Hai vấn đề:

1. Nhiều client cùng đọc count trước khi INCR có thể cùng cho phép vượt quota.
2. `INCR` thành công nhưng ứng dụng chết trước `EXPIRE`, key có thể **không bao giờ hết hạn**.

Script có thể gộp logic:

~~~lua
-- KEYS[1] = khóa quota cho đúng user/cửa sổ.
-- ARGV[1] = limit dương.
-- ARGV[2] = TTL (giây) dương.
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])

if not limit or limit < 1 or limit ~= math.floor(limit)
   or not ttl or ttl < 1 or ttl ~= math.floor(ttl) then
    return redis.error_reply("ERR invalid limit or ttl")
end

local usedRaw = redis.call("GET", KEYS[1])
local used = tonumber(usedRaw or "0")
if not used or used < 0 or used ~= math.floor(used) then
    return redis.error_reply("ERR invalid counter")
end

if used >= limit then
    return {0, used, redis.call("TTL", KEYS[1])}
end

local newUsed = redis.call("INCR", KEYS[1])
local remainingTtl = redis.call("TTL", KEYS[1])
if remainingTtl == -1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end

return {1, newUsed, redis.call("TTL", KEYS[1])}
~~~

Phản hồi biểu diễn:

~~~text
{allowFlag, counter, remainingTTL}
~~~

Lợi ích là cùng một lần thực thi có thể **kiểm tra giới hạn, cập nhật bộ đếm và bảo đảm key có TTL**. Đây là ví dụ fixed-window, không phải sliding window chuẩn; window phải được xác định rõ ở tên khóa (ví dụ theo phút UTC) và có thời gian hết hạn hợp lý.

### Những giới hạn còn lại

- Nếu request được cho phép nhưng client timeout rồi retry, script có thể **đếm request hai lần**. Cần idempotency riêng nếu mỗi logical request chỉ được phép tính một lần.
- Fixed-window có thể xuất hiện burst ở ranh giới hai cửa sổ; có thể cần token bucket/sliding window tùy SLA.
- Lua không thể ngăn mọi loại tấn công DDoS; rate limit nên đặt cả ở gateway và các tầng bảo vệ hạ tầng.
- Nếu đồng hồ các app không nhất quán, key cửa sổ có thể khác nhau; quy định nguồn thời gian và múi giờ.
- Nếu counter là dữ liệu có thẩm quyền, mất key do eviction/failover ảnh hưởng khả năng áp hạn mức.

**Không dùng script phức tạp nếu Redis/native rate limiter được chọn hoặc một gateway chuyên dụng đã đáp ứng đúng yêu cầu.**

## 11. Case study 3: chỉ giải phóng khóa phân tán khi token còn khớp

Để giữ khóa tạm:

~~~redis
SET lab:lua:lock:resource-a "token-abc" NX PX 30000
~~~

`SET ... NX PX` vốn đã nguyên tử cho bước tạo khóa và gán TTL, không cần Lua.

Nhưng khi giải phóng khóa, không nên viết:

~~~text
GET lockKey
if value == myToken:
    DEL lockKey
~~~

Giữa `GET` và `DEL`, lock có thể hết hạn, client khác có token mới và `DEL` từ client cũ sẽ **xóa nhầm khóa mới**.

Script compare-and-delete:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Ví dụ qua EVAL:

~~~redis
EVAL "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lab:lua:lock:resource-a token-abc
~~~

Kết quả `1` nghĩa là script đã xóa một khóa mang token tương ứng; `0` nghĩa là không xóa.

### Quan trọng: compare-and-delete không tự làm distributed lock hoàn hảo

Ngay cả khi release đúng:

- Lock có thể hết hạn trong lúc worker đang xử lý công việc.
- Worker cũ có thể tiếp tục ghi vào database sau khi worker mới đã giữ lock.
- Một số bài toán cần **fencing token tăng đơn điệu** và bên nhận side effect phải kiểm tra token.
- Khi failover/asynchronous replication, mô hình khóa cần được đánh giá thêm nếu yêu cầu an toàn rất cao.

Trên Redis phiên bản mới có lệnh native hỗ trợ xóa so sánh giá trị, nên ưu tiên API phù hợp của server mục tiêu nếu đáp ứng chính xác ngữ nghĩa cần thiết. Mục đích ví dụ là hiểu **vì sao compare-and-delete phải nguyên tử**.

## 12. Những kiểu race mà script có thể xử lý

| Kiểu race | Chuỗi dễ lỗi | Cách tiếp cận gần dữ liệu |
|---|---|---|
| Check-then-decrement | `GET stock` rồi `DECRBY` | Kiểm tra và trừ trong cùng script |
| Check-then-increment | `GET used` rồi `INCR` | Kiểm tra quota và tăng trong cùng script |
| Compare-and-delete | `GET lock` rồi `DEL` | So sánh token và xóa trong cùng script |
| Conditional set nhiều field | `HGET status` rồi `HSET` nhiều field | Kiểm tra trạng thái/version rồi cập nhật |
| Đọc/ghi nhiều key phụ thuộc nhau | `GET A`, `GET B` rồi `SET A/B` | Script hoặc `WATCH` + transaction |
| Tạo TTL cùng cập nhật | `INCR` rồi `EXPIRE` | Gộp trong script hoặc dùng lệnh có TTL built-in |

**Không coi script là giải pháp duy nhất.** Với update lạc quan hoặc giao dịch mang điều kiện, `WATCH` + `MULTI/EXEC` có thể phù hợp và giúp giữ phần tính toán ở Java; lựa chọn phụ thuộc số khóa, lượng dữ liệu, tần suất xung đột và mức độ đơn giản của logic.

## 13. MULTI/EXEC và pipelining không tự thay thế script

### Pipelining

Pipelining cho phép client gửi nhiều lệnh mà không phải đợi phản hồi từng lệnh:

~~~text
client -> SET A ... ; INCR B ; EXPIRE C ...
~~~

Nó giảm round trip nhưng **không** cho phép giá trị của `GET` ở giữa pipeline quyết định có nên thực hiện lệnh thứ ba hay không ở phía server. Pipeline cũng không tự thiết lập transaction với điều kiện.

### MULTI/EXEC

~~~redis
MULTI
INCR lab:lua:counter
EXPIRE lab:lua:counter 60
EXEC
~~~

Các lệnh trong transaction được thực thi liên tục mà không có lệnh client khác xen giữa. Nhưng các lệnh đã được queue **trước khi biết phản hồi**; bản thân `MULTI/EXEC` không cho phép viết `if GET stock >= qty then DECRBY stock` theo logic server-side tùy ý.

### WATCH + MULTI/EXEC

`WATCH` cho phép optimistic concurrency control:

~~~text
WATCH stock
GET stock
kiểm tra phía Java
MULTI
DECRBY stock qty
EXEC
~~~

Nếu key watched bị sửa trước `EXEC`, transaction có thể bị hủy và ứng dụng phải **retry**. Đây là một lựa chọn có thể đúng nếu logic phụ thuộc dữ liệu phức tạp và số xung đột thấp.

| Tính chất | Pipeline | MULTI/EXEC | WATCH + MULTI/EXEC | Lua/Function |
|---|---|---|---|---|
| Giảm round trip | Có | Một phần | Không phải mục tiêu chính | Có |
| Nhóm ghi không bị xen lệnh khác | Không bảo đảm toàn nhóm | Có khi EXEC | Có khi EXEC thành công | Có |
| Quyết định dựa trên giá trị vừa đọc ở server | Không | Không trực tiếp | Java quyết định, kiểm tra conflict | Có |
| Xử lý xung đột | Tùy ứng dụng | Không tự giải quyết | Retry khi EXEC abort | Không có xen lệnh trong script |
| Tự rollback lỗi runtime | Không | Không | Không | **Không** |

## 14. Script nguyên tử không có nghĩa rollback tự động

Một hiểu nhầm nguy hiểm là “Lua chạy nguyên tử nên mọi lỗi sẽ rollback các lệnh trước đó”.

Trong Redis, script nguyên tử chủ yếu nghĩa là **không có lệnh Redis thông thường của client khác được xen vào giữa lúc script chạy**. Redis không tạo transaction rollback theo kiểu database quan hệ khi một thao tác trong script bị lỗi.

Ví dụ:

~~~lua
redis.call("INCR", KEYS[1])
redis.call("LPUSH", KEYS[2], "x") -- có thể WRONGTYPE
return 1
~~~

Nếu `KEYS[2]` đang là String, `LPUSH` trả lỗi `WRONGTYPE`, nhưng `INCR KEYS[1]` đã thực hiện trước đó **không tự bị hoàn tác**.

### Thiết kế giảm rủi ro ghi một phần

1. Xác thực tham số và giới hạn giá trị **trước thao tác ghi**.
2. Kiểm tra kiểu của tất cả key liên quan, nếu có thể, trước khi thay đổi.
3. Xác định liệu key có thể bị thiếu, hết hạn hoặc có kiểu ngoài dự kiến.
4. Chọn thứ tự cập nhật có tác động khi thất bại rõ ràng.
5. Dùng `redis.call` để lỗi lộ ra; không “nuốt” lỗi không được giải quyết.
6. Khi yêu cầu rollback phức tạp, cân nhắc nguồn dữ liệu có transaction thật hoặc một mô hình trạng thái khác.

Không thể đảm bảo mọi lỗi (thiếu RAM, kiểu sai, giới hạn nội bộ, script bug) đều được xử lý hoàn toàn chỉ bằng một vài `TYPE` trước đó. Phải có kiểm thử lỗi và giám sát.

## 15. Script chạy trên server nên phải rất ngắn và có giới hạn

Redis xử lý script như một thao tác nguyên tử đối với các lệnh khác, nên script chạy lâu có thể **chặn xử lý nhiều công việc khác** trên Redis. Đây là lợi ích nguyên tử đồng thời là một rủi ro latency.

### Không nên đưa vào script

- Vòng lặp qua hàng triệu key chỉ để “dọn dẹp toàn bộ Redis”.
- Tính toán mã hóa nặng hoặc thuật toán có độ phức tạp tăng không giới hạn theo input.
- Xử lý JSON rất lớn mà Redis chưa có công cụ dữ liệu phù hợp.
- Quét `KEYS *` hoặc duyệt nhiều key không được khai báo.
- Thao tác với dịch vụ HTTP, SQL, filesystem hoặc mạng bên ngoài.
- Vòng lặp vô hạn, sleep hoặc chờ lock như một worker nền.

Lua sandbox trong Redis chỉ cho phép các API được hỗ trợ, **không** phải runtime Lua đa dụng có quyền tùy ý tới hệ điều hành hoặc network.

### Giới hạn thời gian và SCRIPT KILL

Redis có cấu hình giới hạn thời gian cảnh báo cho script chạy lâu (thường liên quan `lua-time-limit`), nhưng **đừng hiểu nó là timeout tự động rollback mọi script**. Một script dài có thể làm các client khác phải chờ. `SCRIPT KILL` chỉ có thể dừng script trong những điều kiện nhất định, đặc biệt khi nó **chưa thực hiện thao tác ghi**; nếu script đã thay đổi dataset, việc buộc dừng không đơn giản như rollback.

Vì vậy, cách bảo vệ đúng là **review code trước, giới hạn input, benchmark và theo dõi p95/p99 latency**. Đừng dựa vào watchdog để “cứu” những script có thuật toán không có cận.

## 16. Redis Cluster: các key của một script phải cùng hash slot

Trong Redis Cluster, script muốn truy cập nhiều key cần tuân thủ ràng buộc key cùng **hash slot**, trừ những khả năng chuyên biệt được server cho phép. Thiết kế thực tế an toàn là khai báo mọi key qua `KEYS` và đặt chúng cùng slot.

Ví dụ:

~~~text
stock:event42
reservation:user17
~~~

không mặc định cùng slot, ngay cả khi nghiệp vụ nói chúng liên quan.

Dùng **hash tag** khi phù hợp:

~~~text
stock:{event42}
reservation:{event42}:request-abc
~~~

Hai key có cùng chuỗi trong `{...}` sẽ được Redis Cluster tính vào cùng hash slot.

~~~text
EVAL <script> 2 stock:{event42} reservation:{event42}:request-abc <args...>
~~~

### Lưu ý về thiết kế slot

- Không dồn tất cả sản phẩm/tenant vào một tag duy nhất; có thể tạo **hot shard**.
- Không tự suy tên key ở Lua từ `ARGV` rồi truy cập key chưa khai báo.
- Redis Cluster không tạo giao dịch chéo shard chỉ vì script chạy bên server.
- Nếu yêu cầu chuyển tài nguyên giữa hai chủ thể thuộc shard khác nhau, cần kiến trúc điều phối hoặc thay đổi key schema.

Những quy tắc này cũng có ý nghĩa với `FCALL` khi function dùng nhiều key.

## 17. Để KEYS chỉ chứa tên key, ARGV chỉ chứa dữ liệu

Ví dụ một operation với hai key và ba tham số:

~~~text
KEYS[1] = stock:{event42}
KEYS[2] = reservation:{event42}:request-abc

ARGV[1] = "2"          -- số lượng
ARGV[2] = "1800"       -- TTL marker, giây
ARGV[3] = "request-abc"
~~~

Một key trong Redis Cluster chịu ACL theo key pattern; truyền key vào `KEYS` giúp server và người review hiểu phạm vi truy cập. Không nhét token/id chứa ký tự điều khiển vào tên key không được validate. Nếu request ID được dùng để xây key, Java cần chuẩn hóa và giới hạn độ dài trước khi xây.

### Đừng nhầm số key với số arg

~~~redis
EVAL "return {#KEYS,#ARGV}" 2 key:A key:B 12 34 56
~~~

Kết quả logic là `2` và `3`. Nếu viết `numkeys=3`, Redis sẽ xem `12` là **tên key thứ ba**, làm thay đổi ràng buộc key/slot và cách Lua đọc `ARGV`.

## 18. Idempotency: một script thành công rồi client timeout vẫn là vấn đề

Giả sử Java gọi script giảm tồn kho:

~~~text
T0: Java gửi EVAL stock-decrement
T1: Redis thực hiện giảm từ 3 xuống 2
T2: Đường mạng mất phản hồi
T3: Java nhận timeout
T4: Java retry cùng yêu cầu
T5: Redis giảm từ 2 xuống 1
~~~

Script chạy nguyên tử **hai lần**, nhưng nghiệp vụ chỉ có **một** đơn hàng. Đây là lý do nguyên tử không tự đồng nghĩa **exactly-once** hoặc **idempotency**.

Một hướng thiết kế là dùng marker có request ID:

~~~text
stock:{event42}
reserve:{event42}:req-123
~~~

Trong một script:

1. Kiểm tra marker request đã xử lý chưa.
2. Nếu đã xử lý, trả lại kết quả đã ghi.
3. Nếu chưa, kiểm tra stock và trừ nếu đủ.
4. Ghi marker với TTL phù hợp trong cùng lần thực thi.

Tất cả key phải tuân thủ giới hạn slot; TTL marker phải dài đủ cho khoảng retry. Khi marker hết hạn, **cùng request ID có thể được xử lý lại**, nên TTL/dedup store phải phù hợp hợp đồng nghiệp vụ và nguồn dữ liệu chính.

### Không xây idempotency từ token client không tin cậy

Request ID cần gắn với tenant/user/operation, được xác thực và chống đụng ID; nếu không, người gọi có thể tái dùng một marker của người khác hoặc khiến hệ thống nhầm giữa hai loại thao tác.

## 19. Ví dụ check-and-decrement kèm idempotency marker

Đây là **mẫu khái niệm** dành cho lab, không phải quy trình thanh toán hoàn chỉnh:

~~~lua
-- KEYS[1]: stock:{event42}
-- KEYS[2]: reserve:{event42}:req-123
-- ARGV[1]: qty (số nguyên dương)
-- ARGV[2]: marker TTL (giây)
local qty = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not qty or qty <= 0 or qty ~= math.floor(qty) or
   not ttl or ttl <= 0 or ttl ~= math.floor(ttl) then
    return redis.error_reply("ERR invalid qty or ttl")
end

local marker = redis.call("GET", KEYS[2])
if marker then
    return {2, tonumber(marker)} -- replay: kết quả đã ghi
end

local raw = redis.call("GET", KEYS[1])
if not raw then
    return {-1, -1}
end

local stock = tonumber(raw)
if not stock or stock < 0 or stock ~= math.floor(stock) then
    return redis.error_reply("ERR invalid stock")
end
if stock < qty then
    return {0, stock}
end

local newStock = redis.call("DECRBY", KEYS[1], qty)
redis.call("SET", KEYS[2], tostring(newStock), "EX", ttl)
return {1, newStock}
~~~

Mã trả `2` khi nhận lại request có marker, `1` khi giảm stock lần đầu, `0` khi thiếu stock và `-1` khi stock chưa được khởi tạo. Marker lưu **stock sau khi trừ**, phục vụ demo replay.

### Những chỗ cần củng cố ở production

- Validate và giới hạn `qty`, `ttl` và `stock` theo **miền số nguyên Redis**; ví dụ Lua đơn giản không thay thế kiểm tra overflow chặt ở biên 64-bit.
- Bảo đảm marker key có kiểu hợp lệ trước khi ghi, để không che lấp dữ liệu sai schema.
- Giữ request ID/ownership và kết quả bền vững trong hệ thống có thẩm quyền khi reservation ảnh hưởng tiền hoặc tài sản.
- Quy định cơ chế hủy reservation, trả tồn kho, marker hết hạn và retry.
- Không để TTL marker ngắn hơn khoảng có thể nhận lại một logical request.
- Không xem marker ở Redis là transaction ledger chịu kiểm toán nếu Redis không được thiết kế với độ bền tương ứng.

Đây là bước tiến từ **nguyên tử một thao tác** sang **tránh xử lý lặp**, nhưng không tự đảm bảo toàn bộ workflow exactly-once.

## 20. EVAL và EVALSHA: tối ưu truyền script, không biến cache thành nguồn mã bền

Mỗi lần gọi `EVAL` có thể gửi toàn bộ source Lua:

~~~redis
EVAL "return redis.call('INCR', KEYS[1])" 1 lab:lua:counter
~~~

Redis hỗ trợ cache script theo SHA1. Caller có thể:

~~~redis
SCRIPT LOAD "return redis.call('INCR', KEYS[1])"
# Trả SHA1 của nội dung script
~~~

Sau đó:

~~~text
EVALSHA <sha1-cua-script> 1 lab:lua:counter
~~~

### Khi nào EVALSHA có ích?

- Script dài hoặc được gọi rất thường xuyên.
- Muốn giảm số byte source phải truyền mỗi lần.
- Ứng dụng đã có cơ chế lưu source và xử lý nạp lại khi cần.

**Quan trọng:** script cache không phải một kho mã được bảo đảm tồn tại vĩnh viễn. Script có thể mất khỏi cache sau restart/failover, `SCRIPT FLUSH` hoặc chính sách eviction trên các bản Redis mới. Ứng dụng phải xử lý lỗi `NOSCRIPT` bằng cách nạp/gọi lại source phù hợp. Redis 7.4 còn bổ sung cơ chế loại script được tải qua `EVAL`/`EVAL_RO` theo LRU trong các trường hợp tương ứng; không dựa vào một SHA tồn tại mãi trên mọi node.

### Không tạo source script mới cho mỗi request

Sai:

~~~text
EVAL "return redis.call('INCR', 'counter:user-42') ..." 0
EVAL "return redis.call('INCR', 'counter:user-43') ..." 0
~~~

Chuỗi source thay đổi theo user làm cache có nhiều script gần như giống nhau và che giấu tên key khỏi `KEYS`. Đúng hơn:

~~~lua
return redis.call("INCR", KEYS[1])
~~~

Rồi truyền key ở `KEYS[1]`. Source mã phải **ổn định**, tách rời dữ liệu per-request.

## 21. Redis Functions: tổ chức logic server-side như thư viện có tên

Redis Functions cho phép định nghĩa một library:

~~~lua
#!lua name=counterlib

redis.register_function('incr_checked', function(keys, args)
    local amount = tonumber(args[1])
    if not amount or amount <= 0 or amount ~= math.floor(amount) then
        return redis.error_reply('ERR invalid amount')
    end
    return redis.call('INCRBY', keys[1], amount)
end)
~~~

Source bao gồm dòng shebang `#!lua name=counterlib` và lời gọi `redis.register_function`. Khi nạp bằng `FUNCTION LOAD`, Redis đăng ký function có tên `incr_checked` trong library `counterlib`.

### Gọi function

~~~text
FCALL incr_checked 1 lab:lua:counter 2
~~~

`1` là số key; `2` sau tên key là tham số amount. Sau một lần nạp library thành công, các client phù hợp có thể gọi function bằng tên mà không gửi source Lua mỗi lần.

### Nạp library đúng cách

`FUNCTION LOAD` nhận **toàn bộ source library làm một đối số**. Với CLI/shell, có thể dùng cách truyền file bằng stdin hoặc gọi API client để gửi chuỗi đa dòng. Không để phần shell biến `#!lua` thành comment hoặc tách source thành nhiều argument.

### Vòng đời library

- Library được Redis quản lý như thành phần trạng thái của server, có khả năng lưu bền/phục hồi qua cơ chế Redis phù hợp.
- Khi triển khai bản sửa, cần quản lý version và phụ thuộc các service dùng function.
- `FUNCTION LOAD REPLACE` có thể thay library hiện có; **không** dùng tùy tiện trên production nếu chưa kiểm tra hợp đồng giữa các phiên bản.
- Nên xem `FUNCTION LIST`/`FUNCTION STATS` khi có quyền để kiểm tra library và tình trạng thực thi.
- Redis Functions không tự gắn mọi business workflow thành transaction nhiều hệ thống.

## 22. Function đọc và function ghi

Các function chỉ đọc có thể được khai báo bằng flag phù hợp (ví dụ `no-writes`) để cho phép gọi trong ngữ cảnh read-only với `FCALL_RO` theo khả năng Redis.

~~~lua
#!lua name=readlib

redis.register_function{
    function_name = 'read_counter',
    callback = function(keys, args)
        return redis.call('GET', keys[1])
    end,
    flags = {'no-writes'}
}
~~~

Gọi:

~~~text
FCALL_RO read_counter 1 lab:lua:counter
~~~

**Không** khai báo `no-writes` cho function vẫn gọi `SET`/`INCR`; server có các hạn chế thực thi phù hợp với cờ đó. `FCALL_RO` không phải cách “lách” ACL hoặc ràng buộc replication; nó có ý nghĩa đọc thuần.

Nếu logic cần ghi, gọi `FCALL` trong ngữ cảnh cho phép. Một chức năng được gọi read-only sẽ không thể thực hiện các lệnh ghi tùy ý.

## 23. Chọn EVAL hay Functions trong dự án Java

| Đặc điểm ứng dụng | EVAL/EVALSHA | Redis Functions |
|---|---|---|
| Một vài script nhỏ sở hữu bởi một service | Dễ tích hợp | Có thể hơi nặng quy trình triển khai |
| Nhiều service cùng dùng một nghiệp vụ Redis | Dễ bị khác version script giữa service | Library có tên giúp quản lý tập trung |
| Muốn triển khai logic cùng artifact của Java | Phù hợp nếu quản lý source trong repo | Cần bước deploy library |
| Cần ổn định sau failover không phụ thuộc script cache | Phải có cơ chế nạp lại | Library thuộc trạng thái Redis, nhưng vẫn cần kiểm tra persistence/replication |
| Cần review và quản lý version rõ | Có thể quản lý SHA/source | Nên có version library, rollout/canary |
| Muốn thay code logic mà không thay client call | Có thể quản lý SHA trong registry của app | Function name ổn định nếu giữ hợp đồng |
| Redis server trước 7.0 | Lua scripting thường khả dụng | Functions không khả dụng |

Không có lựa chọn đúng cho mọi hệ thống. **Phạm vi logic, ownership, quy trình deploy, tính tương thích phiên bản và yêu cầu vận hành** quan trọng hơn việc API nào ngắn hơn.

## 24. Lua trong Redis không phải ứng dụng đa luồng hay service nền

Lua/Functions chạy theo lời gọi trên Redis, không phải một daemon nền nhận job độc lập như Java worker.

- Redis script không tự lắng nghe HTTP hay mở socket đến API ngoài.
- Script không có worker thread riêng để chạy phép tính tốn CPU dài mà không ảnh hưởng server.
- Không cần “lock trong Lua” để ngăn client Redis khác xen vào cùng lần chạy; nguyên tử của script đã xử lý điều đó.
- Không để script chờ event mới như một consumer liên tục; dùng Redis Streams, consumer group và worker Java khi thích hợp.
- Không kỳ vọng script truy cập trực tiếp filesystem hoặc thông tin runtime của ứng dụng.

### Đặt đúng ranh giới xử lý

~~~text
Java / application:
    authenticate user
    validate business request
    choose keys and argument values
    handle payment / SQL / external APIs
    retry with idempotency and audit

Redis Lua / Function:
    read relevant Redis keys
    check short deterministic conditions
    atomically update bounded Redis state
    return compact result
~~~

Cách chia này tận dụng thế mạnh của mỗi hệ thống: Java điều phối nghiệp vụ dài và tích hợp; Redis giữ những điều kiện ngắn gắn chặt với state của chính nó.

## 25. Độ nhất quán, replication và durability

Trong một lần `EVAL`/`FCALL`, các thay đổi Redis được thực thi theo thứ tự script. Nhưng **atomicity, consistency, isolation và durability** không nên bị đánh đồng:

| Khía cạnh | Script/Function Redis mang lại | Chưa tự bảo đảm |
|---|---|---|
| Atomicity với client commands | Không có client command khác xen giữa lần thực thi | Rollback nếu script lỗi sau khi đã ghi |
| Isolation đối với trạng thái Redis | Các lệnh ngoài không quan sát trạng thái trung gian của một lần chạy bình thường | Transaction với hệ thống ngoài Redis |
| Durability | Thực hiện các ghi theo cơ chế Redis | Fsync của AOF/backup trên mọi node ngay khi trả OK |
| Replication | Hiệu ứng ghi được Redis đưa vào quá trình replication | Mọi replica luôn đồng bộ tức thời |
| Exactly-once | Có thể xây idempotency với marker và key được thiết kế | Chống replay vô hạn nếu marker hết hạn hoặc mất |

Redis từ những phiên bản hiện đại dùng cơ chế replication các **hiệu ứng ghi** của script/function trong các cấu hình tương ứng; đây là chi tiết triển khai cần kiểm tra theo version, không phải lý do để code dựa vào trạng thái không xác định hay gọi các thao tác bị hạn chế.

Nếu ứng dụng dùng read replica, có thể nhìn thấy dữ liệu **cũ hơn** sau khi script chạy trên primary. Khi yêu cầu read-after-write nghiêm ngặt, chọn đường đọc và cơ chế consistency phù hợp; không kỳ vọng replica bất đồng bộ ngay lập tức trả dữ liệu mới.

## 26. Các lỗi dữ liệu hay gặp với script

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| `NOSCRIPT` | SHA không còn trong script cache trên node nhận lệnh | Nạp lại script/`EVAL`, cập nhật cache theo node |
| `WRONGTYPE` | Key có kiểu dữ liệu không phù hợp | Kiểm tra schema/`TYPE` trước ghi, xử lý dữ liệu sai |
| `CROSSSLOT` | Script/function truy cập key khác hash slot | Đặt key đúng hash tag hoặc đổi thiết kế |
| `NOAUTH` / `NOPERM` | Chưa xác thực/ACL thiếu quyền script hoặc lệnh/khóa | Sửa cấu hình quyền tối thiểu phù hợp |
| Lệnh script timeout ở Java | Script lâu, mạng lỗi hoặc client timeout | Phân biệt trạng thái không rõ; retry có idempotency |
| Counter âm | Check và write tách lệnh hoặc input sai | Gộp check-and-update, validate số |
| Tồn kho giảm hai lần | Request retry sau timeout | Marker/idempotency bền theo hợp đồng |
| Script hoàn thành nhưng khóa không có TTL | Logic quên EXPIRE hoặc thao tác sai nhánh | Đưa TTL vào thao tác có kiểm soát, test |
| Một key đã thay nhưng script báo lỗi | Lỗi runtime sau thao tác ghi | Không giả định rollback; review thứ tự/kiểu và đối soát |
| Redis tăng latency đột biến | Script duyệt lượng dữ liệu lớn | Giới hạn input, tối ưu/đẩy compute khỏi Redis |
| Sau restart function không khả dụng | Chưa deploy/persistence/failover theo đúng quy trình | Kiểm tra FUNCTION LIST và triển khai/backup |

Không xóa dữ liệu production để “chữa” `WRONGTYPE`; cần xác định key owner, nguyên nhân ghi sai kiểu, migration và cách phục hồi.

## 27. Java Lettuce: gọi EVAL với script cố định

Lettuce cho phép gọi script Lua trực tiếp. Ví dụ sau chỉ minh họa **atomic check-and-decrement** trên một key thử nghiệm, không xử lý thanh toán:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisAtomicStockDemo {
    // Không ghép request ID/user input thành source script.
    private static final String DECREMENT_IF_ENOUGH =
        "local qty=tonumber(ARGV[1]); " +
        "if not qty or qty<=0 or qty~=math.floor(qty) then " +
        "  return redis.error_reply('ERR invalid qty') end; " +
        "local raw=redis.call('GET',KEYS[1]); " +
        "if not raw then return -1 end; " +
        "local stock=tonumber(raw); " +
        "if not stock or stock<0 or stock~=math.floor(stock) then " +
        "  return redis.error_reply('ERR invalid stock') end; " +
        "if stock<qty then return 0 end; " +
        "redis.call('DECRBY',KEYS[1],qty); return 1;";

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        String stockKey = "lab:lua:java:event42:stock";

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // Chỉ dùng trên key lab mà ví dụ sở hữu.
            redis.set(stockKey, "2");

            Long first = redis.eval(
                DECREMENT_IF_ENOUGH,
                ScriptOutputType.INTEGER,
                new String[] {stockKey},
                "1"
            );
            Long second = redis.eval(
                DECREMENT_IF_ENOUGH,
                ScriptOutputType.INTEGER,
                new String[] {stockKey},
                "1"
            );
            Long third = redis.eval(
                DECREMENT_IF_ENOUGH,
                ScriptOutputType.INTEGER,
                new String[] {stockKey},
                "1"
            );

            System.out.println("first=" + first);   // 1
            System.out.println("second=" + second); // 1
            System.out.println("third=" + third);   // 0, không còn đủ
            System.out.println("stock=" + redis.get(stockKey)); // "0"
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Cách đọc ví dụ

- `ScriptOutputType.INTEGER` nói với Lettuce phải giải mã kết quả Lua thành số nguyên.
- Danh sách `new String[]{stockKey}` là `KEYS`; `"1"` phía sau là `ARGV[1]`.
- Script source là hằng và không chứa dữ liệu yêu cầu.
- `redis.eval` là **một lời gọi** tới Redis dù script thực hiện nhiều thao tác bên trong.
- Các điều kiện `qty`/`stock` cần được giới hạn số lớn hơn trong production để tránh sai số Lua/overflow số nguyên Redis ở rìa.

Thực tế cần kết nối bằng ACL/TLS, timeout, retry theo idempotency, xử lý failover và phân biệt lỗi Redis với kết quả từ chối nghiệp vụ.

## 28. Java Lettuce: phân biệt kết quả nghiệp vụ với lỗi gọi Redis

Trong hệ thống thật, method gọi script nên trả một kiểu kết quả rõ:

~~~java
enum StockStatus {
    OK,
    OUT_OF_STOCK,
    NOT_INITIALIZED
}

record StockResult(StockStatus status) {}

static StockResult fromLuaCode(long code) {
    return switch ((int) code) {
        case 1  -> new StockResult(StockStatus.OK);
        case 0  -> new StockResult(StockStatus.OUT_OF_STOCK);
        case -1 -> new StockResult(StockStatus.NOT_INITIALIZED);
        default -> throw new IllegalStateException("Unknown Lua result: " + code);
    };
}
~~~

Đây là ví dụ Java hiện đại (cần Java hỗ trợ `record` và switch expression). Không gộp các nhóm lỗi:

- `0` từ script có thể nghĩa là **từ chối hợp lệ theo nghiệp vụ**.
- Redis exception do `NOPERM`, `WRONGTYPE`, timeout, mạng hỏng hoặc script bug nghĩa là **không hoàn tất như mong đợi**.
- Sau timeout, kết quả thực thi có thể **không rõ** vì server có thể đã ghi xong trong khi phản hồi bị mất.

Khi API trả HTTP, không biến mọi Redis error thành HTTP 400 “hết hàng”. Phải có policy error mapping, logging an toàn và cơ chế đối soát trạng thái.

## 29. Lua source nên được lưu ở đâu trong quy trình triển khai?

Mặc dù bài này chỉ viết tài liệu Markdown, một dự án thực tế thường lưu Lua source trong **repository mã ứng dụng** với:

- Tên và phiên bản script/library rõ ràng.
- Test các trường hợp thành công, lỗi, key thiếu, sai kiểu, boundary, retry.
- Contract cố định cho `KEYS`, `ARGV` và mã kết quả.
- Review ACL/keyspace/Cluster.
- Script benchmark ở phân phối dữ liệu representative.
- Kế hoạch upgrade/migrate.

Đừng để script chỉ tồn tại trong một command shell ở production. Với Redis Functions, cần deployment step có kiểm soát `FUNCTION LOAD`, trạng thái version và hỗ trợ rollback.

### Contract mẫu cho script

~~~text
Operation: reserveTicketV1
KEYS[1]: event stock key
ARGV[1]: quantity (positive integer; 1..100)
Reply:
  1  -> reserved
  0  -> insufficient stock
 -1  -> stock key missing
Errors:
  invalid args, wrong type, numeric overflow, ACL/connection
Atomic boundary:
  only Redis state for declared keys on same node/slot
Idempotency:
  NOT PROVIDED by V1; caller must avoid blind retry
~~~

Một contract như vậy khiến Java caller và Redis code có thể được kiểm thử độc lập, tránh tình trạng “trả `0` nhưng mỗi phiên bản service hiểu khác nhau”.

## 30. Kiểm thử cạnh tranh là bắt buộc cho check-and-act

Một test đơn luồng:

~~~text
stock=1
call reserve -> success
call reserve -> reject
~~~

chưa chứng minh script giải quyết race. Nên có test đồng thời:

~~~text
stock = 100
N = 500 concurrent attempts, mỗi attempt xin 1 vé

Expected:
  exactly 100 successes
  400 valid rejections
  final stock = 0
~~~

Nếu không có lỗi hạ tầng, kết quả từ một script đúng cho phép kiểm tra những invariant đó. Tương tự với quota, test số request được chấp nhận không vượt limit trong một window; với compare-and-delete, test token cũ không được xóa khóa mới.

### Trường hợp lỗi cần test thêm

1. Key thiếu, key sai kiểu.
2. `qty = 0`, âm, không phải số, giá trị vượt miền.
3. Client timeout **sau khi** Redis có thể đã xử lý.
4. Redis failover/restart và script cache mất (`NOSCRIPT`).
5. Hai key cùng slot so với khác slot trong Redis Cluster.
6. Script đang cập nhật thì một lệnh Redis bên ngoài cố đọc; không được thấy trạng thái giữa script.
7. Một lệnh ghi trong script lỗi sau khi lệnh trước đã ghi: không giả định rollback.
8. Số lượng key/entry tăng lớn: script có bị chậm vượt ngân sách latency?

Không thực thi test tải nặng trên Redis đang phục vụ người dùng thật.

## 31. Quan sát hiệu năng và vấn đề script chặn Redis

Các chỉ số vận hành quan trọng:

| Chỉ số | Mục đích |
|---|---|
| p50/p95/p99 latency mỗi script/function | Phát hiện thay đổi hiệu năng |
| Số lần gọi, tỷ lệ từ chối nghiệp vụ | Hiểu tải và invariant |
| Error rate theo `NOSCRIPT`/`WRONGTYPE`/`CROSSSLOT`/`NOPERM` | Phân loại lỗi triển khai và schema |
| Số lượng key liên quan, kích thước dữ liệu | Ước lượng công việc của script |
| CPU/Redis latency spike | Phát hiện script quá nặng |
| Client timeout và reconnect | Phát hiện trạng thái xử lý không rõ |
| Failover, replication lag, persistence | Đánh giá dữ liệu sau sự cố |
| Tần suất nạp library/function | Theo dõi rollout và version |

Trên môi trường được cấp quyền:

~~~redis
INFO stats
INFO commandstats
SLOWLOG GET 10
LATENCY LATEST
FUNCTION STATS
~~~

Một số lệnh quan sát có thể không khả dụng hoặc bị ACL giới hạn theo phiên bản; đừng thay cấu hình production chỉ để lấy thêm debug. `SLOWLOG` thường đo thời gian chạy server-side vượt threshold, không bao gồm toàn bộ round trip mạng hoặc thời gian Java chờ trong pool.

### Không dùng SCRIPT KILL như công cụ vận hành bình thường

Nếu script thường xuyên chạy quá thời gian mong muốn, phải sửa logic hoặc giới hạn input. `SCRIPT KILL` là xử lý sự cố đặc biệt với điều kiện hạn chế, không phải cơ chế cancel chuẩn cho mọi script đã bắt đầu ghi.

## 32. ACL và bảo mật cho script/function

Khi dùng Lua hoặc Functions, lệnh được thực thi có khả năng truy cập **dữ liệu Redis thật** theo key và quyền của ngữ cảnh gọi. Một kênh gọi script được mở quá rộng có thể trở thành đường đi để thực hiện thao tác mà ứng dụng bình thường không nên làm.

Nguyên tắc:

1. Dùng **ACL quyền tối thiểu** trên command và key patterns.
2. Chỉ cho phép các caller được ủy quyền chạy các script/function được quản lý.
3. Không tự động chấp nhận Lua source do người dùng HTTP gửi vào.
4. Không cho dữ liệu đầu vào chọn tên key/tenant một cách tùy ý.
5. Validate số lượng, timeout, kích thước chuỗi và loại thao tác.
6. Không in token lock, ID nhạy cảm hoặc dữ liệu user đầy đủ vào log.
7. Bảo vệ đường truyền bằng TLS/secret phù hợp deployment.
8. Kiểm soát triển khai `FUNCTION LOAD REPLACE` vì nó thay code có thể được nhiều service dùng chung.

### Script injection khác query injection

Nếu Java ghép source Lua trực tiếp từ giá trị do người dùng cung cấp:

~~~text
lua = "return redis.call('SET','" + userKey + "', '" + value + "')"
~~~

người dùng có thể ảnh hưởng **mã Lua** thay vì chỉ dữ liệu. Cách đúng là giữ source không đổi:

~~~lua
return redis.call("SET", KEYS[1], ARGV[1])
~~~

và truyền key/value qua `KEYS`/`ARGV` sau khi validate. Điều này còn giúp cache script hiệu quả và dễ review quyền truy cập.

## 33. Khi nào không nên đặt logic gần dữ liệu?

Lua/Functions thường **không phù hợp** nếu:

- Phải gọi nhiều API ngoài Redis hoặc điều phối workflow nhiều phút.
- Xử lý CPU nặng như machine learning inference hoặc xử lý ảnh.
- Cần duyệt toàn bộ hàng triệu key, đặc biệt ở Redis Cluster nhiều shard.
- Nghiệp vụ cần transaction rollback chính xác trên SQL và Redis trong cùng một đơn vị.
- Phải xử lý lỗi dài, gửi email, gọi thanh toán, ghi object storage.
- Thao tác đã có built-in command đủ nguyên tử và đơn giản.
- Phải chạy code liên tục như daemon/event consumer.
- Đường ghi có số lượng key rất lớn khiến một lần gọi chặn Redis quá lâu.
- Cần audit/replay từng bước và rollback phức tạp vượt giới hạn của Redis.

Ở những trường hợp này, chọn Java service, message consumer, database transaction, Redis Streams, job worker hoặc hệ thống analytics phù hợp.

### Ví dụ không nên đưa vào Lua

~~~text
1. Đọc 100.000 đơn hàng từ Redis.
2. Gọi payment API cho từng đơn.
3. Cập nhật SQL sau từng payment.
4. Nếu lỗi thì sleep 30 giây rồi retry.
~~~

Đây là workflow của **ứng dụng/worker**, không phải script Redis. Có thể dùng một script nhỏ bên trong workflow (ví dụ check-and-reserve) nhưng không đưa toàn bộ workflow vào Redis.

## 34. Bài thực hành A — nhận diện race condition

Cho hai client cùng thực hiện:

~~~text
GET lab:lua:stock
if stock > 0:
    DECR lab:lua:stock
~~~

Ban đầu:

~~~redis
SET lab:lua:stock 1
~~~

**Câu hỏi:** hai client có thể cùng cho phép mua và làm stock âm không?

**Đáp án:** có, vì cả hai có thể đọc `1` trước khi một client giảm. Hãy diễn đạt logic theo `EVAL` với một `KEYS[1]` và số lượng từ `ARGV[1]`. Kiểm tra và giảm phải nằm trong **cùng script**.

## 35. Bài thực hành B — khi nào chỉ cần lệnh native?

Với ba nhu cầu:

1. Tăng lượt xem một sản phẩm.
2. Tạo token lock nếu key chưa có và hết hạn sau 30 giây.
3. Xóa lock chỉ nếu token hiện tại trùng token của worker.

**Đáp án gợi ý:**

1. Dùng `INCR`, không cần Lua.
2. Dùng `SET key token NX PX 30000`, không cần Lua.
3. Dùng compare-and-delete nguyên tử: script Lua hoặc lệnh native có ngữ nghĩa tương đương nếu phiên bản Redis đang chạy hỗ trợ.

Giải thích vì sao làm mọi thứ bằng script có thể chỉ làm tăng độ phức tạp mà không thêm lợi ích.

## 36. Bài thực hành C — KEYS, ARGV và số lượng key

Chạy trên lab:

~~~redis
EVAL "return {KEYS[1],ARGV[1],ARGV[2]}" 1 lab:lua:sample hello 42
~~~

**Kỳ vọng:** mảng phản hồi có ba phần: tên key, `hello`, `42`.

**Câu hỏi:** nếu thay `1` thành `2` mà không đổi danh sách còn lại, Redis sẽ hiểu gì?

**Đáp án:** `hello` trở thành key thứ hai, `42` là `ARGV[1]`. Vì vậy đếm `numkeys` sai có thể làm contract key/arg bị lệch và gây lỗi khi chạy trên Redis Cluster.

## 37. Bài thực hành D — script nguyên tử nhưng không rollback

Trên Redis lab:

~~~redis
SET lab:lua:rollback:count 0
SET lab:lua:rollback:wrongtype text
~~~

Sau đó:

~~~redis
EVAL "redis.call('INCR',KEYS[1]); redis.call('LPUSH',KEYS[2],'x'); return 1" 2 lab:lua:rollback:count lab:lua:rollback:wrongtype
~~~

**Kỳ vọng:** script báo lỗi `WRONGTYPE` ở `LPUSH`, nhưng counter trước đó **đã tăng**. Dùng:

~~~redis
GET lab:lua:rollback:count
~~~

để xác nhận. Không chạy bài tập này trên dữ liệu production.

**Bài học:** nguyên tử không đồng nghĩa với rollback. Hãy kiểm tra kiểu dữ liệu và tham số trước khi sửa nhiều key.

## 38. Bài thực hành E — fixed-window rate limiter

Thiết kế script với:

~~~text
KEYS[1] = lab:lua:rate:user42:minute-001
ARGV[1] = "3"   -- tối đa ba request
ARGV[2] = "60"  -- TTL 60 giây
~~~

Gọi script bốn lần trong một cửa sổ:

~~~text
Lần 1: allow=1, counter=1
Lần 2: allow=1, counter=2
Lần 3: allow=1, counter=3
Lần 4: allow=0, counter=3
~~~

**Câu hỏi:** nếu dùng hai lệnh độc lập `INCR` rồi `EXPIRE`, có nguy cơ gì khi Java chết giữa hai lệnh?

**Đáp án:** key có thể không có TTL. Khi dùng script, có thể gộp kiểm tra quota, ghi và thiết lập TTL trong một lần thực thi.

## 39. Bài thực hành F — Redis Cluster và hash tag

Giả sử script muốn cập nhật:

~~~text
stock:event42
reservation:req123
~~~

Hai key có chắc chắn cùng slot không?

**Đáp án:** không. Đề xuất key:

~~~text
stock:{event42}
reservation:{event42}:req123
~~~

Sau đó truyền **cả hai key** qua `KEYS`. Giải thích vì sao không nên gom tất cả event vào tag `{all-events}`: có thể tạo hot shard.

## 40. Bài thực hành G — retry và idempotency

Tình huống:

~~~text
Stock = 5
Java gửi script trừ 1
Redis đã trừ còn 4
Mạng mất phản hồi, Java timeout
Java retry script giống hệt
Stock còn 3
~~~

**Câu hỏi:** script đã nguyên tử chưa? Có bảo đảm một đơn hàng chỉ trừ một lần chưa?

**Đáp án:** mỗi lần chạy đều nguyên tử, nhưng **logical request đã chạy hai lần**. Hãy thiết kế một marker gắn request ID và check marker cùng stock trong một lần script. Nêu rõ TTL marker, điều kiện key cùng slot và giới hạn nếu marker hết hạn.

## 41. Bài thực hành H — Functions và contract triển khai

Định nghĩa function:

~~~lua
#!lua name=labmath
redis.register_function('read_plus_one', function(keys, args)
    local n = tonumber(redis.call('GET', keys[1]) or '0')
    if not n then return redis.error_reply('ERR not numeric') end
    return n + 1
end)
~~~

**Nhiệm vụ:**

1. Nêu cách truyền toàn bộ source làm một đối số `FUNCTION LOAD`.
2. Nêu lời gọi `FCALL read_plus_one 1 lab:lua:number`.
3. Giải thích vì sao function chỉ đọc nên có thể được thiết kế với cờ `no-writes` và `FCALL_RO` ở phiên bản phù hợp.
4. Mô tả cách triển khai library lên môi trường mới và cách theo dõi version.

Không để source function chỉ tồn tại trong một phiên terminal không có quy trình version/rollback.

## 42. Bài thực hành I — thiết kế transaction nhiều hệ thống

Yêu cầu:

~~~text
Giữ chỗ 1 vé trong Redis
Gọi payment gateway
Ghi đơn hàng vào PostgreSQL
Phát sự kiện order-confirmed
~~~

**Câu hỏi:** đưa toàn bộ các bước vào Lua Redis có được không?

**Đáp án:** không. Lua không phải cơ chế gọi/tổ chức HTTP, SQL hoặc Kafka từ Redis theo cách bảo đảm một transaction đa hệ thống. Hãy tách check-and-reserve ngắn ở Redis, điều phối bằng Java/service, dùng idempotency, trạng thái reservation, transaction DB/outbox và compensating action theo yêu cầu.

## 43. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mỗi lệnh Redis nguyên tử nên mọi chuỗi GET rồi SET đều nguyên tử.” | Chỉ mỗi lệnh riêng nguyên tử; kiểm tra rồi ghi có race giữa hai lệnh. |
| “Pipeline giống transaction.” | Pipeline tối ưu truyền lệnh; không tự cung cấp check-and-act nguyên tử. |
| “MULTI/EXEC tự viết được if/else dựa vào GET trong cùng transaction.” | Các lệnh được queue trước; muốn điều kiện, dùng WATCH/retry hoặc script. |
| “Script lỗi thì Redis rollback các lệnh đã chạy.” | Không có rollback tự động cho ghi trước lỗi. |
| “Lua thực thi gần dữ liệu nên luôn nhanh.” | Script dài có thể chặn Redis, tăng latency toàn hệ thống. |
| “SCRIPT KILL luôn dừng và rollback được mọi script.” | Có giới hạn, đặc biệt khi script đã ghi dữ liệu. |
| “ARGV được Redis hiểu là number nếu Java gửi số.” | Tham số thường là chuỗi; Lua phải parse và validate. |
| “Có thể giấu tên key trong ARGV để tránh CROSSSLOT.” | Vi phạm contract key, không giải quyết ràng buộc slot. |
| “Mọi key dùng trong Lua đều tự đi qua các shard.” | Redis Cluster có yêu cầu cùng hash slot với thao tác đa-key. |
| “EVALSHA nghĩa là script luôn còn sau restart.” | Script cache có thể bị mất hoặc evict; xử lý NOSCRIPT. |
| “Functions giống script cache SHA nhưng tên dễ đọc hơn.” | Function library có vòng đời quản lý/persistence riêng. |
| “Script thành công nghĩa là đã fsync lên mọi replica.” | Nguyên tử khác durability và replication. |
| “Retry một script nguyên tử luôn an toàn.” | Một logical request có thể tác động hai lần; cần idempotency. |
| “SET NX PX cần Lua mới nguyên tử.” | Redis đã có thao tác native cho điều kiện và TTL. |
| “Compare-and-delete lock có nghĩa worker luôn sở hữu tài nguyên.” | Lock có thể hết hạn; có thể cần fencing token/kiểm soát side effect. |
| “Redis Lua có thể gọi API thanh toán rồi rollback SQL.” | Không phải runtime/network/transaction coordinator cho hệ thống ngoài. |
| “Script cache là nơi duy nhất cần lưu source Lua.” | Source phải được quản lý và version trong quy trình triển khai ứng dụng. |
| “Khi có Functions, mọi nghiệp vụ Java nên đặt ở Redis.” | Chỉ nên đưa logic ngắn gắn chặt trạng thái Redis sang server. |

## 44. Checklist trước khi đưa Lua/Functions vào production

- [ ] Có **lệnh Redis built-in** nào đã thực hiện đúng thao tác nguyên tử cần thiết không?
- [ ] Thao tác có thực sự là read–check–write trên Redis, hay là workflow đa hệ thống?
- [ ] Đã định nghĩa rõ invariant, các nhánh thành công/từ chối/lỗi?
- [ ] Từng key Redis được truyền qua `KEYS`, từng tham số qua `ARGV`?
- [ ] Có kiểm tra kiểu, số lượng, miền giá trị và overflow trước khi ghi?
- [ ] Script có giới hạn CPU, số key/entry và kích thước dữ liệu?
- [ ] Có chấp nhận rằng lỗi sau thao tác ghi không tự rollback?
- [ ] Redis Cluster có đảm bảo tất cả key liên quan cùng hash slot?
- [ ] Có test cạnh tranh với nhiều client cùng thực thi?
- [ ] Có xử lý timeout không rõ kết quả và retry theo idempotency?
- [ ] Có tránh double-count/double-decrement khi callback/replay?
- [ ] Có xử lý `NOSCRIPT` sau failover/restart/eviction nếu dùng EVALSHA?
- [ ] Với Functions, library có tên/version, deploy, rollback và kiểm tra tồn tại?
- [ ] Có chính sách ACL/TLS và không nhận raw Lua source từ user HTTP?
- [ ] Có log code kết quả nhưng không log secret/token nhạy cảm?
- [ ] Có đo latency p95/p99, SLOWLOG, CPU và tải shard?
- [ ] TTL, retention, eviction và persistence có phù hợp với dữ liệu được cập nhật?
- [ ] Nếu có SQL/Kafka/payment, đã có transaction/idempotency/outbox/saga hoặc cơ chế bù?
- [ ] Có phân biệt read replica lag với giá trị trên primary?
- [ ] Có tài liệu contract cho `KEYS`, `ARGV`, reply codes và trạng thái lỗi?

## 45. Tổng kết

Logic gần dữ liệu trong Redis giải quyết một lớp bài toán quan trọng: **nhiều lệnh có điều kiện phụ thuộc vào trạng thái hiện tại mà phải thực thi như một đơn vị**. Nếu ứng dụng Java đọc stock/quota/lock rồi quyết định ghi bằng lệnh khác, nhiều client có thể tạo race condition. Lua qua `EVAL`/`EVALSHA` hoặc Redis Functions qua `FCALL` cho phép đưa phần **kiểm tra ngắn và cập nhật dữ liệu Redis** vào một lần xử lý phía server.

Lợi ích chính là **atomicity đối với trạng thái Redis** và giảm round trip; còn giới hạn là **không rollback khi script đã ghi rồi lỗi**, có thể chặn Redis khi chạy lâu, không thực hiện transaction với SQL/HTTP/Kafka và không tự giải quyết retry/exactly-once. Redis Cluster đặt yêu cầu về hash slot; TTL, ACL, replication, persistence và lỗi `NOSCRIPT` cũng phải được tính vào thiết kế.

Nguyên tắc lựa chọn là **dùng lệnh built-in nếu đã đủ; dùng WATCH/MULTI khi optimistic concurrency phù hợp; dùng Lua/Functions cho check-and-act ngắn, có cận, được kiểm thử; để Java và các hệ thống giao dịch chuyên dụng điều phối workflow dài**. Sự phân chia này giúp giữ tính đúng đắn ở nơi dữ liệu được bảo vệ mà không biến Redis thành nơi chứa toàn bộ logic nghiệp vụ.

## Tài liệu tham khảo

- [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/) — EVAL, KEYS/ARGV, atomicity và scripting.
- [Redis — Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/) — function libraries, FCALL và vòng đời mã.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/) — cú pháp và yêu cầu key.
- [Redis — EVALSHA](https://redis.io/docs/latest/commands/evalsha/) — cache script và NOSCRIPT.
- [Redis — FCALL](https://redis.io/docs/latest/commands/fcall/) — gọi function đã đăng ký.
- [Redis — Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — MULTI/EXEC và WATCH.
- [Redis — Distributed locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/) — token sở hữu, release nguyên tử và giới hạn khóa.
