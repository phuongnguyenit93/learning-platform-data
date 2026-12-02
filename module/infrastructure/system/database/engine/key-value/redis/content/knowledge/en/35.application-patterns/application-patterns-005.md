# Tính nguyên tử, TTL và xử lý tranh chấp trong rate limiter với Redis

## 1. Bài toán: một hạn mức, nhiều request đồng thời

Giả sử API cho phép mỗi người dùng gửi tối đa **100 yêu cầu trong 60 giây**. Hệ thống có tám instance Java chạy sau load balancer. Khi một người dùng gửi 1.000 yêu cầu cùng lúc, cả tám instance đều phải thống nhất quyết định yêu cầu nào được phép. Một bộ đếm trong bộ nhớ JVM không đủ vì mỗi instance chỉ nhìn thấy một phần lưu lượng.

Redis thường được dùng làm nơi lưu trạng thái rate limiter vì thao tác trên String, Hash, Sorted Set có độ trễ thấp và một command được thực thi nguyên tử tại node sở hữu key. Tuy nhiên, ghép nhiều command, dùng TTL không đúng, lựa chọn mô hình cửa sổ sai hoặc giả định replica đã bắt kịp có thể dẫn đến **cấp vượt hạn mức, chặn nhầm, lưu key mãi mãi, đếm trùng khi retry**.

Một rate limiter đáng tin phải trả lời đồng thời bốn câu hỏi:

1. **Đúng về cạnh tranh:** 1.000 request đồng thời có thể vượt hạn mức 100 không?
2. **Đúng về thời gian:** cửa sổ bắt đầu/kết thúc lúc nào, TTL có làm bộ đếm hết hạn đúng lúc không?
3. **Đúng về ngữ nghĩa:** một request gửi lại vì timeout có bị tính hai lần không; request bị từ chối có tiêu thụ hạn mức không?
4. **Đúng khi có sự cố:** nếu Redis quá tải, chuyển primary hoặc mất kết nối, API cho qua, từ chối hay dùng giới hạn dự phòng?

Bài thuộc chương **Mẫu ứng dụng**, trong module **DATABASE_ENGINE_KEY_VALUE_REDIS**. Các kỹ thuật áp dụng trực tiếp cho Java client, Redis String/Hash/Sorted Set, TTL, script, replication, Sentinel và Redis Cluster. Redis Streams có thể dùng cho sự kiện, đo lường hoặc cấp hạn mức bất đồng bộ trong các kiến trúc riêng, nhưng không tự thay thế việc kiểm tra và cấp phép nguyên tử trên đường request.

Sau bài học, bạn có thể thiết kế, hiện thực, giải thích và kiểm thử một rate limiter phân tán với yêu cầu rõ ràng về throughput, fairness, bảo vệ dữ liệu, tính sẵn sàng và độ chính xác.

## 2. Trước tiên hãy định nghĩa chính xác “100 yêu cầu trong 60 giây”

Câu nói trên có nhiều cách hiểu:

| Mô hình | “100 yêu cầu trong 60 giây” nghĩa là gì? | Đặc điểm |
|---|---|---|
| Fixed window theo đồng hồ | Mỗi khoảng 12:00:00–12:00:59, 12:01:00–12:01:59 có tối đa 100 lượt | Đơn giản, nhưng có thể burst ở ranh giới |
| Fixed window từ lượt đầu | Cửa sổ 60 giây bắt đầu khi key chưa tồn tại và request đầu tiên đến | Dễ dùng INCR/EXPIRE, nhưng không trùng cửa sổ đồng hồ |
| Sliding window log | Trong **bất kỳ** 60 giây liên tục, không quá 100 sự kiện được nhận | Chính xác theo sự kiện lưu, chi phí bộ nhớ cao hơn |
| Sliding window counter | Ước lượng cửa sổ trượt từ các bucket và trọng số | Nhẹ hơn log nhưng là xấp xỉ |
| Token bucket | Có tối đa C token; token được bổ sung theo tốc độ r, mỗi yêu cầu tiêu thụ token | Cho phép burst có kiểm soát |
| Leaky bucket / pacing | Yêu cầu được giải phóng với nhịp đều hoặc đưa vào hàng đợi | Làm mượt tải, có thể tăng latency và tạo backlog |

Ví dụ fixed window giới hạn 5 lượt/phút: client có thể gửi 5 lượt ở **12:00:59.900** và 5 lượt ở **12:01:00.100**. Như vậy 10 lượt chỉ cách nhau 200 ms nhưng mỗi phút theo đồng hồ vẫn hợp lệ. Nếu hệ thống không chấp nhận burst này, nên chọn sliding window hoặc token bucket có burst capacity phù hợp.

**Một rate limiter trước hết là hợp đồng nghiệp vụ**, sau đó mới là các lệnh Redis. Cần thống nhất thêm: tính theo user, IP, API key, tenant hay theo route; tính request nhận vào hay nghiệp vụ xử lý thành công; retry có tính thêm không; cửa sổ theo UTC hay đồng hồ nào; khi lỗi Redis thì fail-open hay fail-closed.

## 3. Vì sao một thao tác Redis nguyên tử chưa đủ cho cả quy trình?

### 3.1. Race condition với GET rồi SET

Giả sử key đang chứa 99, giới hạn là 100. Hai request A và B cùng thực thi:

~~~text
A: GET rl:user42 -> 99
B: GET rl:user42 -> 99
A: Vì 99 < 100 nên SET 100; cho phép
B: Vì 99 < 100 nên SET 100; cho phép
Kết quả: cả hai được phép, Redis chỉ ghi nhận 100
~~~

Lỗi gọi là **lost update**. Mỗi GET hoặc SET có thể nguyên tử riêng, nhưng cặp GET–SET không tạo thành một thao tác đọc–kiểm tra–ghi nguyên tử.

### 3.2. INCR nguyên tử vẫn có cửa sổ lỗi TTL

Cách sửa thường gặp:

~~~redis
INCR rl:user42
EXPIRE rl:user42 60
~~~

INCR là nguyên tử, nên hai request không nhận cùng kết quả tăng. Tuy nhiên, hai lệnh là hai thao tác độc lập. Nếu Redis đã xử lý INCR nhưng Java client chết trước EXPIRE, key có thể trở thành key **không có TTL**. Nếu EXPIRE 60 được gọi ở mọi request, thời hạn của key lại được gia hạn liên tục; một người dùng gửi đều có thể không bao giờ thấy cửa sổ reset.

Một biến thể cũng dễ mắc lỗi:

~~~text
count = INCR key
if count == 1:
    EXPIRE key 60
~~~

Biến thể này chỉ đặt TTL ở lần tăng đầu tiên nhưng **vẫn có khoảng lỗi** giữa INCR và EXPIRE. Không có bảo đảm an toàn trước crash chỉ vì câu lệnh EXPIRE nằm trong nhánh count == 1.

### 3.3. Kiểm quota và cấp quota phải cùng một điểm quyết định

Không nên thực hiện:

~~~text
count = GET key
if count < limit:
    INCR key
    allow()
~~~

Ngay cả khi INCR riêng lẻ nguyên tử, nhiều request đều đọc dưới limit trước khi increment, khiến quota bị vượt. Cách đúng là thực thi **điều kiện và cập nhật** trong một đơn vị nguyên tử như Lua script hoặc Redis Function trên cùng primary/shard.

~~~mermaid
flowchart LR
    A[Request A] --> P[Primary Redis]
    B[Request B] --> P
    C[Request C] --> P
    P --> S[Lua: đọc trạng thái, kiểm hạn mức, cập nhật và TTL]
    S --> O[Trả quyết định duy nhất cho mỗi request]
~~~

### 3.4. Phạm vi nguyên tử của Redis

- Một lệnh như INCR, HINCRBY, ZADD hoặc HSET được thực thi nguyên tử trên node xử lý lệnh.
- Lua script/Redis Function có thể kiểm và thay đổi nhiều key trên cùng node mà không bị command của client khác xen vào giữa khi đang chạy.
- MULTI/EXEC chạy nhóm lệnh liên tiếp và WATCH hỗ trợ optimistic transaction, nhưng **MULTI/EXEC không tự rollback những lệnh đã thành công nếu một lệnh khác lỗi khi thực thi**.
- Trong Redis Cluster, các key của một script hoặc transaction đa key cần tuân thủ quy tắc **cùng hash slot**; không thể dùng Lua làm transaction toàn cụm giữa các shard khác nhau.
- Tính nguyên tử của script không có nghĩa kết quả đã được lưu bền sau crash, nhân bản đến mọi replica, hoặc nhất quán với database nghiệp vụ khác.

Một script dùng nhiều lệnh nên **kiểm tra tham số và kiểu dữ liệu trước lệnh ghi đầu tiên**, vì script lỗi giữa chừng có thể để lại các lệnh ghi đã thực thi.

## 4. Mô hình fixed window nguyên tử với String và Lua

### 4.1. Chọn bucket theo thời gian

Giả sử giới hạn là 5 yêu cầu mỗi phút UTC, key:

~~~text
rl:{user42}:login:bucket:28400000
~~~

Trong đó:

- **rl** là namespace của rate limiter.
- **{user42}** là hash tag Redis Cluster, để các key liên quan cùng user có thể được đặt cùng slot nếu cần.
- **login** là route hoặc loại thao tác.
- **28400000** minh họa chỉ số bucket theo công thức floor(epochMillis / 60000). Giá trị minh họa không đại diện một ngày giờ cụ thể.

Nếu các Java instance cùng thống nhất cách tính bucket, mọi request của user42 trong một phút sẽ truy cập cùng key trên Redis. Khi sang phút kế tiếp, key đổi, bộ đếm bắt đầu từ 0.

Lưu ý: Java instance dùng đồng hồ lệch có thể tính bucket khác nhau gần ranh giới. Cần đồng bộ thời gian của các máy tin cậy hoặc dùng nguồn thời gian thống nhất trong thiết kế. Không nhận trực tiếp timestamp hoặc bucket do client không đáng tin cung cấp.

### 4.2. Tạo quyết định nguyên tử

Script sau xử lý **một key**, một giới hạn và một TTL. Với key chưa tồn tại, script tạo String đếm = 1 kèm PX ngay trong lệnh SET. Với key tồn tại, script kiểm quota trước khi INCR; request bị từ chối không làm bộ đếm tăng.

~~~lua
-- KEYS[1]: key bucket đã được Java tính sẵn.
-- ARGV[1]: limit, số nguyên dương, ví dụ 5.
-- ARGV[2]: ttlMs, mili giây còn phải giữ bucket, > 0.
-- Return: {allowed, remaining, pttlMs}, allowed = 1 hoặc 0.

local key = KEYS[1]
local limit = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[2])

-- Giới hạn minh họa để tránh số quá lớn, tràn counter và sai số.
if not limit or limit % 1 ~= 0 or limit < 1 or limit > 1000000 then
    return redis.error_reply('INVALID_LIMIT')
end
if not ttlMs or ttlMs % 1 ~= 0 or ttlMs < 1 then
    return redis.error_reply('INVALID_TTL')
end

local kind = redis.call('TYPE', key).ok
if kind ~= 'none' and kind ~= 'string' then
    return redis.error_reply('INVALID_KEY_TYPE')
end

local raw = redis.call('GET', key)
if not raw then
    redis.call('SET', key, '1', 'PX', ttlMs)
    return {1, limit - 1, ttlMs}
end

local count = tonumber(raw)
local pttl = redis.call('PTTL', key)

if not count or count % 1 ~= 0 or count < 0 or pttl < 0 then
    return redis.error_reply('CORRUPT_LIMITER_STATE')
end

if count >= limit then
    return {0, 0, pttl}
end

local nextCount = redis.call('INCR', key)
return {1, limit - nextCount, redis.call('PTTL', key)}
~~~

**Điểm được bảo đảm trong điều kiện một primary ổn định:** các lời gọi script đến cùng key được Redis tuần tự hóa; tối đa **limit** lời gọi được trả allowed = 1 trong vòng đời của bucket, với giả định không ai sửa/xóa key ngoài giao thức. Script không tạo khoảng trống giữa INCR và EXPIRE.

**Điểm chưa được bảo đảm:** request HTTP cuối cùng có thành công hay không, không mất counter sau failover, hay chỉ được phép đúng một lần khi client không nhận response. Những vấn đề đó cần giao thức riêng.

### 4.3. TTL của bucket phải gắn với ranh giới cửa sổ

Với fixed window theo phút:

~~~java
long windowMs = 60_000L;
long nowMs = clock.millis();  // Thời gian đáng tin của phía server.
long bucket = Math.floorDiv(nowMs, windowMs);
long windowEnd = Math.multiplyExact(bucket + 1L, windowMs);

// Thêm 1 giây grace để kiểm tra trạng thái hoặc chịu trễ vận chuyển;
// bucket cũ không được tái sử dụng vì key có chỉ số bucket.
long ttlMs = (windowEnd - nowMs) + 1_000L;
String key = "rl:{user42}:login:bucket:" + bucket;
~~~

TTL nên đủ để key sống đến cuối cửa sổ tương ứng. Nếu đặt cố định **60 giây kể từ request đầu**, ta đang dùng một mô hình cửa sổ bắt đầu từ request đầu, **không còn là fixed window căn theo phút**.

Grace không kéo dài quyền dùng quota sang phút mới vì key phút mới khác key phút cũ. Tuy nhiên, nếu đồng hồ lệch lớn hoặc request đã được phân bucket từ lâu mới đến Redis, có thể xảy ra quyết định thiếu chính xác. Với yêu cầu thời gian chặt, phải thiết kế nguồn thời gian và điểm nhận request có thẩm quyền.

### 4.4. Phân tích kết quả và Retry-After

Giả sử script trả **{0, 0, 1500}**: request bị từ chối, bucket còn TTL 1,5 giây. Nhưng nếu TTL có **grace 1 giây**, thời gian reset quota thực tế là **windowEnd − now**, không nhất thiết bằng PTTL. Ứng dụng nên tính **Retry-After** từ ranh giới cửa sổ, làm tròn lên giây và không cho âm:

~~~text
resetMs = max(0, windowEnd - nowMs)
retryAfterSeconds = max(1, ceil(resetMs / 1000))
~~~

Header HTTP phù hợp:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/json

{"code":"RATE_LIMITED","message":"Please retry later"}
~~~

Nếu đã cạn quota, request có thể bị từ chối mà **không tăng counter**. Đây là lựa chọn có chủ đích; một chiến lược khác có thể đếm cả các request bị từ chối để xử lý abuse, nhưng khi đó cần phân biệt metric số lượt tới và quota được cấp.

### 4.5. Kiểm tra TTL và lỗi trạng thái

Sử dụng các lệnh đọc:

~~~redis
GET rl:{user42}:login:bucket:28400000
PTTL rl:{user42}:login:bucket:28400000
TYPE rl:{user42}:login:bucket:28400000
~~~

PTTL trả:

- **-2**: key không tồn tại.
- **-1**: key tồn tại nhưng không có thời hạn.
- **0 hoặc số dương**: thời gian còn lại theo mili giây.

Nếu bucket đang được dùng mà PTTL = -1, đó có thể là bug từ đường ghi khác hoặc dữ liệu cũ chưa áp dụng TTL. Script ở trên trả lỗi **CORRUPT_LIMITER_STATE** để vận hành phát hiện. Không nên tự gán một TTL tùy ý cho key hỏng vì có thể vô tình cấp thêm quota hoặc kéo dài việc chặn người dùng.

## 5. Sliding window log: chính xác hơn tại ranh giới, tốn bộ nhớ hơn

Fixed window cho phép hai burst ở hai bên ranh giới. Nếu chính sách yêu cầu “trong bất kỳ 60 giây liên tục không quá 5 sự kiện”, dùng **Sorted Set** lưu thời điểm từng request được chấp nhận.

### 5.1. Mô hình dữ liệu

~~~text
Key    : rl:{user42}:login:sliding
Score  : timestamp theo mili giây của request đã chấp nhận
Member : requestId duy nhất trong phạm vi cần chống lặp
~~~

Ví dụ:

~~~redis
ZADD rl:{user42}:login:sliding 1700000000100 req-a
ZADD rl:{user42}:login:sliding 1700000000200 req-b
ZCARD rl:{user42}:login:sliding
~~~

Một quyết định phải thực hiện nguyên tử: **loại sự kiện ngoài cửa sổ → kiểm requestId đã có hay chưa → đếm → chấp nhận/thêm hoặc từ chối → đặt TTL**. Nếu tách ra ở Java, request đồng thời có thể cùng thấy ZCARD < limit rồi cùng ZADD.

### 5.2. Lua script cho sliding log

~~~lua
-- KEYS[1]: một Sorted Set trên primary.
-- ARGV[1]: nowMs từ nguồn thời gian server tin cậy.
-- ARGV[2]: windowMs (ví dụ 60000).
-- ARGV[3]: limit (ví dụ 5).
-- ARGV[4]: requestId duy nhất; không được rỗng.
-- Return {allowed, remaining, pttlMs, repeated}.

local key = KEYS[1]
local nowMs = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local requestId = ARGV[4]

if not nowMs or nowMs % 1 ~= 0 or
   not windowMs or windowMs % 1 ~= 0 or windowMs < 1 or
   not limit or limit % 1 ~= 0 or limit < 1 or limit > 1000000 or
   not requestId or requestId == '' then
    return redis.error_reply('INVALID_ARGS')
end

local kind = redis.call('TYPE', key).ok
if kind ~= 'none' and kind ~= 'zset' then
    return redis.error_reply('INVALID_KEY_TYPE')
end

-- Chọn cửa sổ mở bên trái: (nowMs - windowMs, nowMs].
local cutoff = nowMs - windowMs
redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)

-- Một request đã được cấp trước đó không tiêu hao quota lần nữa.
if redis.call('ZSCORE', key, requestId) then
    local n = redis.call('ZCARD', key)
    return {1, math.max(0, limit - n), redis.call('PTTL', key), 1}
end

local n = redis.call('ZCARD', key)
if n >= limit then
    return {0, 0, redis.call('PTTL', key), 0}
end

redis.call('ZADD', key, 'NX', nowMs, requestId)

-- Sự kiện cuối vẫn còn trong cửa sổ khi tồn tại <= windowMs.
-- Thêm grace để hỗ trợ kiểm tra / độ trễ dọn dẹp.
redis.call('PEXPIRE', key, windowMs + 1000)
return {1, limit - n - 1, redis.call('PTTL', key), 0}
~~~

Script sử dụng **requestId** làm member để xử lý idempotency trong thời gian sự kiện còn nằm trong Sorted Set. Nếu cùng ID được gửi lại, nó không tăng ZCARD và không tiêu tốn quota lần nữa.

Giới hạn quan trọng:

- RequestId cần được tạo ở phía tin cậy và không va chạm trong phạm vi chủ thể, route và thời gian chống lặp.
- Khi sự kiện bị ZREMRANGEBYSCORE hoặc key hết TTL, Redis không còn nhớ requestId cũ. Nếu hệ thống phải chống retry lâu hơn cửa sổ, cần lưu dedup riêng có TTL phù hợp hoặc log bền vững.
- Một script không biết request HTTP đã xử lý thành công sau khi được cấp phép. Trả lại allowed cho requestId cũ chỉ nói rằng rate limiter từng cấp quota cho ID đó.
- Nếu đồng hồ của nhiều Java instance lệch, score có thể không phản ánh đúng thứ tự thời gian. Cần chọn nguồn thời gian đáng tin, kiểm clock skew và tránh lấy timestamp tùy ý từ client.
- Khi đã có N sự kiện, bộ nhớ là **O(N)** trên mỗi key theo giới hạn N trong cửa sổ; chi phí xóa tập sự kiện cũ và cập nhật Sorted Set cao hơn một String counter.
- Từ chối request không tạo entry mới; nếu muốn giám sát số lượt abuse bị chặn, ghi metric riêng thay vì đưa tất cả sự kiện bị chặn vào tập quota.

### 5.3. Tính thời điểm mở lại quota

Với sliding log, khi đầy, lượt tiếp theo có thể được cấp sau khi **sự kiện cũ nhất còn trong cửa sổ rời khỏi cửa sổ**, nếu không có thay đổi khác. Một bản triển khai có thể dùng ZRANGE 0 0 WITHSCORES để lấy score cũ nhất và tính:

~~~text
waitMs = max(0, oldestAcceptedAt + windowMs - nowMs)
~~~

Giá trị này dựa vào cùng định nghĩa cửa sổ, thời gian tin cậy và thứ tự score; cần làm tròn trong response. **PTTL của toàn bộ Sorted Set không phải thời điểm reset hạn mức**, vì mỗi entry có một thời gian rời cửa sổ riêng.

### 5.4. Khi nào không nên dùng sliding log?

Nếu hệ thống có hàng chục triệu principal hoặc limit hàng chục nghìn request mỗi phút mỗi principal, số entry cần lưu có thể rất lớn. Cần dự toán memory, network, thời gian script và chi phí quét/xóa phần tử. Có thể chuyển sang sliding window counter xấp xỉ hoặc token bucket, tùy nhu cầu fairness.

## 6. Token bucket: giới hạn tốc độ trung bình và cho phép burst

Token bucket thường phù hợp cho API cần **burst ngắn nhưng phải tuân thủ tốc độ duy trì**.

Định nghĩa:

- **capacity C:** số token tối đa; ví dụ 10 token.
- **refill rate r:** tốc độ bổ sung; ví dụ 1 token/giây.
- **cost:** số token mỗi request cần tiêu thụ; ví dụ 1 token.
- **lastRefillTime:** thời điểm gần nhất đã tính bổ sung.
- **availableTokens:** số token còn lại tại thời điểm đó.

Công thức tại thời điểm mới:

\[
tokens_{\mathrm{refilled}} = \min(C,\ tokens_{\mathrm{old}} + \max(0,\Delta t)\times r)
\]

Nếu còn ít nhất cost token thì cho phép và trừ cost. Nếu không thì từ chối, trả thời gian dự kiến cần chờ để tích đủ token.

### 6.1. Vì sao phải tính refill và trừ token nguyên tử?

Nếu hai request cùng đọc availableTokens = 1, cùng tính rằng có đủ rồi cùng HSET 0, cả hai đã được cấp nhưng chỉ tiêu một token. Vì vậy cần chạy bước tính refill, kiểm cost, cập nhật tokens/lastRefillTime và TTL **trong một script**.

Để tránh trôi sai số thập phân khi tính lặp, có thể biểu diễn token bằng **đơn vị nguyên**, ví dụ 1 token = 1.000 unit. Khi đó:

~~~text
capacityUnits = 10000    (10 token)
costUnits     = 1000     (1 token / request)
refillUnitsMs = 1        (1 unit / ms = 1 token / giây)
~~~

Lưu ý đây là một mô hình minh họa có độ phân giải 1/1000 token. Chọn độ phân giải để tính toán luôn nằm trong miền số nguyên an toàn cho Lua/Redis, không tạo tràn số khi nhân khoảng thời gian với tốc độ.

### 6.2. Lua script cho token bucket với Hash

~~~lua
-- KEYS[1]: key Hash chứa tokens và last_ms.
-- ARGV[1]: nowMs, thời gian server tin cậy (ms).
-- ARGV[2]: capacityUnits, số nguyên dương.
-- ARGV[3]: refillUnitsPerMs, số nguyên dương.
-- ARGV[4]: costUnits, số nguyên dương <= capacityUnits.
-- ARGV[5]: ttlMs >= ceil(capacity/refill), đủ giữ state tới khi đầy.
-- Return {allowed, unitsRemaining, retryAfterMs}.

local key = KEYS[1]
local nowMs = tonumber(ARGV[1])
local capacity = tonumber(ARGV[2])
local refill = tonumber(ARGV[3])
local cost = tonumber(ARGV[4])
local ttlMs = tonumber(ARGV[5])

if not nowMs or nowMs % 1 ~= 0 or
   not capacity or capacity % 1 ~= 0 or capacity < 1 or
   not refill or refill % 1 ~= 0 or refill < 1 or
   not cost or cost % 1 ~= 0 or cost < 1 or cost > capacity or
   not ttlMs or ttlMs % 1 ~= 0 or
   ttlMs < math.ceil(capacity / refill) then
    return redis.error_reply('INVALID_ARGS')
end

-- Ứng dụng phải giới hạn capacity, refill và thời gian
-- để mọi phép nhân/cộng luôn trong miền nguyên an toàn.
local kind = redis.call('TYPE', key).ok
if kind ~= 'none' and kind ~= 'hash' then
    return redis.error_reply('INVALID_KEY_TYPE')
end

local data = redis.call('HMGET', key, 'tokens', 'last_ms')
local tokens = capacity
local lastMs = nowMs

if data[1] then
    tokens = tonumber(data[1])
    lastMs = tonumber(data[2])
    if not tokens or not lastMs then
        return redis.error_reply('CORRUPT_LIMITER_STATE')
    end
    if tokens < 0 or tokens > capacity or
       tokens % 1 ~= 0 or lastMs % 1 ~= 0 then
        return redis.error_reply('CORRUPT_LIMITER_STATE')
    end
end

local elapsed = math.max(0, nowMs - lastMs)
tokens = math.min(capacity, tokens + elapsed * refill)

local allowed = 0
local retryAfterMs = 0
if tokens >= cost then
    allowed = 1
    tokens = tokens - cost
else
    retryAfterMs = math.ceil((cost - tokens) / refill)
end

redis.call('HSET', key, 'tokens', tokens,
           'last_ms', math.max(nowMs, lastMs))
redis.call('PEXPIRE', key, ttlMs)
return {allowed, tokens, retryAfterMs}
~~~

Đây là một ví dụ có chủ đích sử dụng số nguyên và Hash. Trong production, cần thêm giới hạn số học cụ thể (ví dụ capacity và phép nhân không vượt miền số nguyên chính xác của Lua), kiểm thử phiên bản Redis và lựa chọn thời gian tin cậy. Nếu nowMs có thể nhảy xa về tương lai vì đồng hồ lỗi, token có thể được nạp quá nhanh. Nếu đồng hồ đi ngược, script dùng elapsed tối thiểu 0 và giữ lastMs không lùi, nhưng đó chỉ là giảm rủi ro chứ không khắc phục sai nguồn thời gian.

### 6.3. TTL không được làm “tặng” token sớm

Nếu capacity 10 token và refill 1 token/giây, khi bucket cạn cần 10 giây để nạp đầy. Nếu đặt TTL chỉ 1 giây, key biến mất quá sớm và request sau 1 giây lại được khởi tạo 10 token. Người dùng có thể vượt tốc độ dự kiến.

Điều kiện thiết kế đơn giản:

~~~text
TTL >= ceil(capacityUnits / refillUnitsPerMs)
~~~

Khi bucket không có hoạt động trong thời gian đủ dài để nạp đầy, xóa key rồi khởi tạo capacity mới là hợp lệ. Thêm grace nhỏ nếu hệ thống cần theo dõi trạng thái; không để TTL/eviction tự ý xóa key trước khi bucket thực sự hồi phục.

Dù TTL đúng, **maxmemory eviction vẫn có thể xóa state sớm**. Một rate limiter làm chức năng bảo vệ quan trọng cần lựa chọn memory policy, kiến trúc tách instance và fallback phù hợp để không biến sự kiện thiếu RAM thành việc cấp quota mới cho tất cả.

### 6.4. Token bucket so với sliding log

| Tiêu chí | Token bucket | Sliding window log |
|---|---|---|
| Dữ liệu lưu | Tokens và last timestamp | Một entry trên mỗi yêu cầu được chấp nhận còn hiệu lực |
| Bộ nhớ/key | Gần O(1) | O(số request được chấp nhận trong cửa sổ) |
| Burst | Cho phép tối đa capacity | Khống chế đúng số entry trong cửa sổ |
| Độ mượt trung bình | Tốt nhờ refill liên tục | Phụ thuộc phân bố request |
| Retry của cùng request | Cần dedup riêng nếu không muốn tiêu token lần hai | Có thể dùng requestId làm member trong thời gian giữ entry |
| TTL | Phải đủ dài để không reset trước khi bucket đầy | Phải giữ đủ lâu cho entry hoạt động; có thể cleanup các entry đã cũ |
| Chi phí CPU | Gần O(1) cho một quyết định đơn giản | Cần quản lý Sorted Set và xóa entry hết hạn |

## 7. Giới hạn đồng thời nhiều chiều: user, tenant và endpoint

Dịch vụ thực tế có thể đặt cùng lúc:

- **Mỗi user:** tối đa 10 yêu cầu/giây.
- **Mỗi tenant:** tối đa 1.000 yêu cầu/giây.
- **Mỗi endpoint đăng nhập:** tối đa 5 lần/phút cho mỗi danh tính.
- **Toàn hệ thống:** hạn mức để bảo vệ DB backend.

Nếu Java kiểm từng hạn mức ở các lệnh Redis riêng:

~~~text
Kiểm user -> đã trừ 1 quota
Kiểm tenant -> hết quota -> từ chối request
~~~

Ta đã tiêu quota user cho request không được chấp nhận vì tenant. Nếu yêu cầu **chỉ trừ quota khi mọi cấp đều cho phép**, cần kiểm tất cả rồi cùng cập nhật nguyên tử.

### 7.1. Cùng hash slot: có thể kiểm nhiều key trong một script

Ví dụ các key của user42 cùng hash tag:

~~~text
rl:{user42}:route:login:bucket:...
rl:{user42}:all-routes:bucket:...
~~~

Nếu cả hai có cùng slot và nằm trong phạm vi một Redis primary, Lua có thể:

1. Xác minh đầu vào, kiểu dữ liệu và TTL của mọi key.
2. Đọc bộ đếm của cả hai hạn mức.
3. Nếu **bất kỳ** hạn mức nào đã đầy, trả từ chối mà không tăng bên nào.
4. Nếu mọi điều kiện đạt, tăng tất cả cùng trong script; đặt TTL cho key mới.
5. Trả kết quả từng chiều và thời gian chờ dài nhất cần thiết.

Vẫn phải xác minh lỗi ở các lệnh có thể làm script dừng sau khi đã ghi một phần. Nên kiểm loại dữ liệu và điều kiện trước bước ghi đầu tiên; nếu nhiều key có khả năng sai trạng thái, kiểm đầy đủ trước khi cập nhật.

### 7.2. Khác hash slot: không có giao dịch Lua xuyên toàn Cluster

Hạn mức của **user42** và hạn mức toàn tenant **tenant7** thường dùng hash tag khác nhau. Redis Cluster không thể thực thi một script nguyên tử trên hai slot khác nhau.

Các lựa chọn kiến trúc:

- **Thiết kế phân vùng phù hợp:** nếu tất cả hạn mức liên quan cùng tenant, có thể đặt các key của tenant vào một slot, nhưng cần đánh giá khả năng tạo hot shard.
- **Hạn mức theo tầng:** một limiter toàn tenant ở gateway và limiter mỗi user ở service; chấp nhận việc trừ quota ở tầng trước dù tầng sau từ chối, nếu hợp đồng cho phép.
- **Reservation/commit/compensation:** giữ quota có thời hạn rồi xác nhận hoặc hoàn trả, nhưng làm giao thức phức tạp, cần xử lý timeout, retry và trạng thái reservation.
- **Bộ điều phối có thẩm quyền:** nếu cần tính nguyên tử toàn cục cho nhiều chiều, dùng kiến trúc phù hợp như một service phân phối quota hoặc một cơ chế transaction ở hệ thống khác.

Không dùng **MGET/GET nhiều shard rồi INCR từng shard** mà tuyên bố tất cả hạn mức được kiểm nguyên tử.

### 7.3. Hot key và phân phối tải

Một key toàn hệ thống có thể trở thành điểm nghẽn dù Redis Cluster có nhiều primary; mọi request của limiter đó cùng tranh một slot. Giải pháp tách quota thành nhiều shard có thể làm giảm độ chính xác vì các shard không chia sẻ một counter nguyên tử.

Cần lựa chọn giữa **độ chính xác toàn cục, throughput, độ trễ và phạm vi công bằng**. Nếu dùng quota theo shard, hãy ghi rõ phần over-admission có thể xảy ra và cách phân bổ lại quota. Không mô tả thuật toán gần đúng như giới hạn cứng.

## 8. Retry, idempotency và tình huống “đã cấp phép nhưng client timeout”

### 8.1. Timeout không đồng nghĩa quyết định thất bại

~~~mermaid
sequenceDiagram
    participant J as Java API
    participant R as Redis primary
    J->>R: EVAL rate limiter
    R->>R: Kiểm và tiêu 1 lượt
    R--xJ: Response bị mất trên mạng
    Note over J: Không biết request đã được cấp hay chưa
    J->>R: Retry EVAL cùng request
    R->>R: Có thể tiêu lượt thứ hai
~~~

Nếu rate limiter đơn giản chỉ đếm, **retry tiêu quota lần hai**. Nếu limit đã gần hết, retry có thể bị từ chối dù lần đầu đã được cấp. Điều đó tạo kết quả khó giải thích và dễ làm hỏng UX.

### 8.2. Phân biệt requestId và userId

- **userId/tenantId/IP:** dùng để xác định bucket hạn mức.
- **requestId hoặc idempotency key:** xác định *cùng một thao tác logic* được gửi lại nhiều lần.
- **correlationId/tracing ID:** dùng quan sát; chỉ có thể dùng làm idempotency key nếu được gán và bảo toàn theo đúng hợp đồng retry.

Một requestId mới cho mỗi lần retry không giúp chống trừ quota lặp. Ngược lại, dùng chung requestId cho các thao tác khác nhau có thể làm bỏ qua một yêu cầu mới hợp lệ.

### 8.3. Xử lý idempotency trong Redis

Với sliding window, requestId có thể được dùng làm Sorted Set member; script ở phần 5 trả **repeated = 1** khi đã được cấp trước đó và entry còn trong cửa sổ.

Với fixed window/token bucket, có thể tạo key riêng:

~~~text
rl:{user42}:login:bucket:<bucketId>
rl:{user42}:dedup:<requestId>
~~~

Hai key cùng hash tag và đặt trên cùng slot; dùng một Lua script để kiểm **dedup trước** rồi kiểm quota, chỉ khi được cấp mới ghi marker dedup và cập nhật bộ đếm. Cần đặt TTL marker **ít nhất bằng khoảng thời gian retry có thể xảy ra**, theo khả năng bộ nhớ và rủi ro bảo mật.

Marker nên lưu **quyết định ban đầu**, chẳng hạn accepted và metadata cần trả, để một request lặp nhận kết quả ổn định. Nếu cần giữ lại kết quả nghiệp vụ, đó là cơ chế idempotency của nghiệp vụ rộng hơn một limiter và có thể cần kho bền khác.

Giới hạn cần nhớ: Redis failover có thể mất cả counter lẫn marker chưa được nhân bản/lưu bền. Idempotency chỉ dựa trên Redis với durability không đủ mạnh **không phải bảo đảm exactly-once qua mọi sự cố**.

### 8.4. Cấp phép khác với thực hiện nghiệp vụ thành công

Rate limiter thường cấp quyền **trước khi** request vào logic nghiệp vụ. Nếu xử lý sau đó trả HTTP 500, quota có hoàn trả hay không?

Hai chính sách hợp lệ nhưng phải chọn trước:

- **Attempt-based:** đã đi qua limiter thì tiêu quota, dù nghiệp vụ thành công hay thất bại. Dễ thực hiện, phù hợp chống abuse/tải hệ thống.
- **Success-based:** chỉ tiêu quota khi nghiệp vụ hoàn tất. Cần reservation và xác nhận/hoàn trả có kiểm soát; nếu DB và Redis khác hệ thống, không có transaction nguyên tử mặc định giữa chúng.

Không nên tự động gọi DECR mỗi khi HTTP response lỗi, vì có thể hoàn trả hai lần, hoàn trả nhầm sau retry hoặc phá giới hạn khi xử lý nhiều bước. Nếu cần success-based, hãy xây dựng cơ chế reservation có ID, trạng thái, hạn chót và xử lý idempotent.

## 9. TTL và thời gian: nguồn sai lệch phổ biến

### 9.1. Đặt TTL theo thuật toán

| Thuật toán | Nguyên tắc TTL | Lỗi khi đặt sai |
|---|---|---|
| Fixed window theo đồng hồ | Giữ bucket tới hết cửa sổ, có thể thêm grace | Đặt 60 giây từ lượt đầu khiến bucket cũ sống sang cửa sổ sau nhưng key khác vẫn giải quyết được nếu bucket đúng; đặt quá ngắn có thể reset trong cùng cửa sổ |
| Fixed window từ lượt đầu | TTL = độ dài cửa sổ từ lúc tạo | EXPIRE ở mọi request có thể biến nó thành cửa sổ trượt kiểu không mong muốn |
| Sliding log | Giữ key cho tới khi các entry còn trong cửa sổ hết hiệu lực | TTL ngắn khiến mất những entry vẫn cần được đếm |
| Token bucket | TTL ít nhất bằng thời gian để bucket hồi đầy từ trạng thái cạn | Expire sớm cấp lại full capacity |
| Dedup marker | Giữ tối thiểu theo retry horizon/điều kiện hợp đồng | Expire sớm khiến retry bị tính lại |

### 9.2. Đồng hồ và ranh giới bucket

Nếu Java instance A nhanh 800 ms còn instance B chậm 800 ms, cùng một thời điểm thực tế có thể được tính sang hai bucket phút khác nhau. Cách giảm rủi ro gồm:

- Đồng bộ đồng hồ của các service tin cậy, theo dõi sai lệch và cảnh báo.
- Với yêu cầu nghiêm ngặt, đặt quyết định thời gian tại một gateway/coordinator hoặc dùng thời gian từ Redis primary khi kiến trúc và phiên bản Redis cho phép.
- Kiểm thử sát ranh giới cửa sổ, các lần điều chỉnh đồng hồ và khi dịch vụ chuyển host.
- Không tin timestamp tự khai báo từ trình duyệt/app để quyết định quota.

Các script minh họa nhận **nowMs hoặc bucket key** từ tầng Java được tin cậy. Nếu chọn lấy **TIME** tại Redis trong script, cần kiểm tra khả năng hỗ trợ và cách thiết kế key khi dùng Redis Cluster: script phải khai báo và chỉ truy cập các key được truyền qua **KEYS**, không tự sinh key ngoài danh sách để truy cập một hash slot chưa biết.

### 9.3. TTL có thể bị xóa hoặc giữ theo command

Không phải lệnh ghi nào cũng đặt lại TTL giống nhau. Ví dụ với String, **SET** thông thường có thể thay thế TTL hiện có nếu không kèm tùy chọn thích hợp; **INCR** của String đang có TTL thường giữ thời hạn. Với Hash, cập nhật field bằng **HSET** không mặc nhiên đặt lại TTL của cả key.

Hãy kiểm thử chính xác các command đang dùng thay vì suy ra từ tên lệnh. Nếu cần khởi tạo state và TTL đồng thời, sử dụng **SET ... PX** hoặc một script/transaction đã được kiểm chứng.

### 9.4. Eviction phá giới hạn dù TTL vẫn đúng

Khi Redis memory đầy và eviction policy cho phép loại bỏ key rate limiter, request tiếp theo có thể gặp trạng thái rỗng và được cấp hạn mức mới. Đây là over-admission do mất state, không phải lỗi so TTL.

Đối với limiter bảo vệ đăng nhập, OTP, chi phí cao hoặc an ninh, cần cân nhắc:

- Tách workload limiter khỏi cache có thể eviction để dùng memory policy phù hợp.
- Giới hạn số lượng principal/key được tạo bởi input không đáng tin.
- Theo dõi used_memory, evicted_keys, rejected_connections và tình trạng persistence.
- Thiết lập hành vi từ chối hoặc phương án dự phòng nếu không thể bảo toàn state.
- Chọn Redis có tài nguyên đủ cho cardinality và peak traffic, kiểm thử memory pressure.

## 10. Redis Cluster, Sentinel và replica: giới hạn nguyên tử theo topology

### 10.1. Tất cả quyết định cấp phép phải dựa trên state có thẩm quyền

Một replica Redis có thể chưa nhận INCR/HSET/ZADD vừa được primary xác nhận. Không nên chạy chu trình **đọc quota từ replica → quyết định allow → ghi primary**, vì nhiều request có thể đọc cùng trạng thái cũ và cùng được cấp.

Các thao tác ghi quota hoặc script quyết định phải được gửi tới **primary sở hữu key**, theo topology. Đọc replica có thể dùng cho báo cáo best-effort nếu chấp nhận trễ, nhưng không dùng để quyết định quota cứng.

### 10.2. Redis Cluster và hash tag

Với Redis Cluster:

~~~text
rl:{user42}:login:bucket:28400000
rl:{user42}:dedup:req-001
~~~

Hai key dùng hash tag **{user42}**, có thể nằm cùng slot và tham gia script đa key. Không gộp mọi user vào cùng tag **{allUsers}**, vì sẽ ép chúng về một shard duy nhất và tạo bottleneck.

Khi slot bị chuyển (resharding) hoặc failover, Java client cần xử lý MOVED/ASK, topology refresh và script cache tương ứng với primary mới. **EVALSHA có thể trả NOSCRIPT** nếu server đang xử lý chưa có script trong cache; client có thể gửi EVAL hoặc nạp lại script theo đường an toàn đã triển khai.

Không assume một instance Redis đơn lẻ đại diện cho mọi key trong Cluster; các key đa chiều phải được kiểm theo quy tắc slot.

### 10.3. Failover có thể làm mất bộ đếm đã ACK

Kịch bản:

1. Primary nhận script và tăng quota 99 lên 100, trả allowed.
2. Replica chưa nhận thay đổi.
3. Primary gặp sự cố, replica được promote.
4. State quay về 99; request mới có thể được cho phép thêm.

**Tính nguyên tử lúc script chạy không tạo cam kết không mất ghi sau failover.** Redis replication thông thường là bất đồng bộ. Các cơ chế chờ replica như **WAIT** giúp tăng khả năng đã nhận ghi theo ngữ nghĩa lệnh, nhưng không biến Redis thành hệ thống đồng thuận bảo đảm mọi ghi sống sót và không đồng nghĩa đã fsync bền vững.

Nếu yêu cầu là “không bao giờ cấp vượt 100 lượt, kể cả khi Redis mất primary”, cần đánh giá liệu Redis đơn thuần có đáp ứng được hay phải dùng mô hình quota có quyền quyết định/bảo đảm bền vững mạnh hơn. Với đa số API thông thường, ta chấp nhận một mức rủi ro over-admission có đo lường và thiết kế giảm thiểu phù hợp.

### 10.4. Chặn ghi khi replica không đủ là một biện pháp giảm rủi ro

Redis có các cấu hình liên quan số replica và độ trễ tối đa để primary từ chối ghi trong một số tình trạng thiếu replica. Chúng có thể giảm nguy cơ ghi khi nhân bản không khỏe, nhưng **không phải bảo đảm strong consistency**. Cần kiểm tra khả năng vẫn mất ghi trong failover và xác định hành vi của ứng dụng khi Redis từ chối ghi.

### 10.5. Rate limiter đa vùng địa lý

Hai region mỗi nơi có Redis độc lập mà cùng cấp “100 yêu cầu/phút toàn cầu” sẽ có thể cấp tới khoảng 200 nếu không chia quota hoặc đồng bộ. Những cách giải quyết cần nêu rõ tradeoff:

- Một coordinator/quota service toàn cầu: chính xác hơn nhưng tăng độ trễ và phụ thuộc mạng.
- Phân bổ quota mỗi region: hiệu năng tốt, nhưng người dùng có thể đổi region hoặc bỏ phí phần quota chưa dùng.
- Đồng bộ eventual hoặc CRDT counter: dễ scale hơn nhưng có thể over-admission trong giai đoạn phân kỳ nếu không có cơ chế hạn chế phù hợp.
- Redis Cluster **không tự tạo transaction xuyên các cluster/region độc lập**.

## 11. Tích hợp từ Java theo giao diện nhất quán

### 11.1. Thiết kế kết quả thay vì chỉ trả boolean

Một limiter nên trả:

~~~java
record RateDecision(
    boolean allowed,
    long remaining,
    long retryAfterMillis,
    String policyName
) {}
~~~

Hệ thống cần biết lý do từ chối, hạn mức còn lại và thời gian thử lại; chúng giúp trả HTTP 429, đo metric và giải thích hành vi cho client. Nếu script trả PTTL, adapter phải phân biệt PTTL và thời điểm reset thuật toán, không lấy hai khái niệm này làm một.

### 11.2. Adapter Spring Data Redis minh họa

Đoạn sau minh họa gọi script **fixed window ở phần 4** qua StringRedisTemplate. Nội dung script được đưa vào biến LUA_FIXED_WINDOW từ tài nguyên ứng dụng; đoạn ví dụ chỉ tập trung phần tích hợp.

~~~java
import java.time.Clock;
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class FixedWindowLimiter {
    private final StringRedisTemplate redis;
    private final Clock clock;
    private final DefaultRedisScript<List> script;

    public FixedWindowLimiter(
            StringRedisTemplate redis,
            Clock clock,
            String luaFixedWindow) {
        this.redis = redis;
        this.clock = clock;
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(luaFixedWindow);
        this.script.setResultType(List.class);
    }

    public RateDecision allow(
            String trustedPrincipal,
            String route,
            long limit,
            long windowMs) {

        // Ví dụ đơn giản: chỉ chấp nhận principal và route đã
        // được lớp xác thực/ứng dụng chuẩn hóa.
        long now = clock.millis();
        long bucket = Math.floorDiv(now, windowMs);
        long end = Math.multiplyExact(bucket + 1L, windowMs);
        long ttl = Math.addExact(end - now, 1_000L);

        String key = "rl:{" + trustedPrincipal + "}:" +
                     route + ":bucket:" + bucket;
        List<?> parts = redis.execute(
            script,
            List.of(key),
            Long.toString(limit),
            Long.toString(ttl)
        );
        if (parts == null || parts.size() != 3) {
            throw new IllegalStateException("Invalid Redis limiter result");
        }

        boolean allowed = ((Number) parts.get(0)).longValue() == 1L;
        long remaining = ((Number) parts.get(1)).longValue();

        // Reset theo fixed window; PTTL của script đã có thêm grace.
        long retryAfter = allowed ? 0L : Math.max(0L, end - now);
        return new RateDecision(allowed, remaining, retryAfter, "fixed-window");
    }
}
~~~

Đoạn trên là ví dụ học thuật để đọc cấu trúc; áp dụng production cần thêm validation **windowMs > 0**, giới hạn chiều dài/charset của key, xử lý Redis exception, script serializer theo phiên bản thư viện, đồng hồ nhất quán và phép tính không tràn. Với ứng dụng phân tán, phải bảo đảm **trustedPrincipal** thực sự đến từ xác thực, không phải tham số tùy ý từ HTTP client.

**Vấn đề idempotency:** fixed window script ở phần 4 chưa nhận requestId. Nếu client retry khi không biết kết quả, request sẽ có thể bị trừ quota lại. Hãy triển khai bản mở rộng dedup ở phần 8 khi hợp đồng yêu cầu.

### 11.3. Lấy quyết định trong HTTP filter/gateway

Trong Spring Boot, rate limiting có thể đặt ở Filter, HandlerInterceptor, gateway hoặc service layer:

~~~java
RateDecision decision = limiter.allow(
    authenticatedUserId, "login", 5, 60_000
);

if (!decision.allowed()) {
    long seconds = Math.max(
        1L, (decision.retryAfterMillis() + 999L) / 1000L
    );
    response.setStatus(429);
    response.setHeader("Retry-After", Long.toString(seconds));
    return;
}

chain.doFilter(request, response);
~~~

Đây là pseudocode theo kiểu Servlet; tên biến và chữ ký filter thực tế phụ thuộc framework. Nếu một request phải đi qua nhiều policy, lớp gateway/service cần sắp thứ tự kiểm và quyết định có yêu cầu trừ quota nguyên tử trên nhiều policy hay không.

### 11.4. Cấu hình lỗi rõ ràng

Không dùng một nhánh catch chung trả **allowed = true** cho mọi lỗi Redis. Phân loại:

| Lỗi | Tác động | Phản ứng có thể chọn |
|---|---|---|
| Redis timeout, chưa biết script đã chạy chưa | Quyết định không chắc chắn; retry có thể trừ thêm | Dedup theo requestId, chặn/giảm tải theo policy |
| Script trả INVALID_ARGS | Lỗi gọi API hoặc cấu hình, không phải quá quota | Sửa bug, cảnh báo; không mặc nhiên cho qua |
| CORRUPT_LIMITER_STATE | Key sai kiểu, TTL mất hoặc trạng thái lỗi | Bảo vệ route theo policy, điều tra nguồn ghi khác |
| Primary failover / MOVED / NOSCRIPT | Thay topology hoặc script cache | Reconnect/reload theo quy tắc client, xét retry idempotent |
| Redis hết bộ nhớ hoặc từ chối ghi | Không thể ghi state limiter | Chọn fail-open/fail-closed phù hợp nghiệp vụ, bật cảnh báo |
| Replica lag | Báo cáo có thể stale | Không dùng replica làm nguồn quyết định cấp quyền |

## 12. Fail-open hay fail-closed khi Redis hỏng?

Không có lựa chọn đúng cho mọi endpoint.

**Fail-open:** cho request qua khi limiter không hoạt động. Cách này tăng tính sẵn sàng cho luồng ít rủi ro nhưng có thể làm backend quá tải hoặc bị abuse.

**Fail-closed:** từ chối hoặc yêu cầu retry khi không kiểm được quota. Cách này bảo vệ hạn mức nghiêm ngặt hơn nhưng có thể gây gián đoạn dịch vụ rộng nếu Redis lỗi.

Ví dụ lựa chọn theo rủi ro:

| Endpoint | Chính sách có thể phù hợp | Lý do |
|---|---|---|
| Đọc trang danh mục ít tốn tài nguyên | Fail-open có giới hạn tại gateway | Duy trì khả dụng, theo dõi tải backend |
| Đăng nhập, gửi OTP hoặc thử mã khôi phục | Thường fail-closed hoặc giới hạn dự phòng chặt | Tránh brute force và lạm dụng |
| Tạo báo cáo nặng | Fail-closed hoặc queue có kiểm soát | Bảo vệ CPU/DB |
| API tính phí mỗi lượt | Dựa vào nguồn quota/billing có thẩm quyền | Không được biến lỗi limiter thành cấp lượt miễn phí |
| API public thông thường | Kết hợp limiter Redis và giới hạn tại edge | Giảm rủi ro dồn tải khi Redis lỗi |

Nếu dùng limiter dự phòng trong JVM, nó chỉ biết lưu lượng của từng instance. Tám instance đều cấp quota riêng có thể làm tổng quota tăng theo số instance. Phải công bố rằng đây là giải pháp **giảm tải tạm thời**, không phải hạn mức toàn cục chính xác.

## 13. Xử lý abuse và thiết kế identity/key đúng

### 13.1. Ai là “một người dùng”?

- **User đã đăng nhập:** dùng ID đã xác thực.
- **API key:** dùng key identifier do gateway xác thực, không đưa raw secret vào tên key.
- **Tenant:** dùng tenant ID được hệ thống xác nhận.
- **Anonymous traffic:** có thể dùng IP đã được xác định qua trusted proxy, hoặc kết hợp device/session với giới hạn thích hợp.
- **Endpoint:** dùng route template đã chuẩn hóa, tránh tạo một bucket riêng cho từng URL chứa ID động.

Không tin trực tiếp header **X-Forwarded-For** từ Internet khi chưa cấu hình danh sách trusted reverse proxy; client có thể giả mạo IP để đổi bucket. Không chèn chuỗi nhận trực tiếp từ người dùng vào key mà không kiểm chiều dài, charset, normalization và mức cardinality.

### 13.2. Tránh key explosion

Attacker có thể gửi hàng triệu principal giả làm Redis tạo hàng triệu key. TTL không bảo vệ đủ khỏi bùng nổ memory tức thời.

Biện pháp:

- Giới hạn key cardinality bằng xác thực, normalization, hash định danh phù hợp và TTL hữu hạn.
- Dùng edge/WAF hoặc tầng chống abuse trước Redis khi cần.
- Tách quota anonymous khỏi authenticated và giới hạn số key mới theo thời gian.
- Bảo vệ Redis bằng ACL, TLS, giới hạn mạng và bảo vệ thông tin nội bộ.
- Không log raw token, session secret hoặc dữ liệu cá nhân nhạy cảm chỉ để chẩn đoán rate limiting.

### 13.3. Không cho client tự chọn limit hoặc TTL

Nếu client truyền limit = 1000000 hoặc ttlMs = 1, limiter có thể bị vô hiệu hóa về thực chất. Những tham số này nên lấy từ cấu hình đáng tin của service/gateway; input bất thường phải bị từ chối trước khi gọi Redis. Các script có kiểm tra kiểu/miền tham số chỉ là một lớp bảo vệ bổ sung.

## 14. Quan sát vận hành và bằng chứng về tính đúng

### 14.1. Metrics quan trọng

| Metric | Mục đích |
|---|---|
| limiter_requests_total{policy,decision} | Tỷ lệ được cấp và bị chặn |
| limiter_script_errors_total{policy,type} | Lỗi script, trạng thái key hoặc cấu hình |
| limiter_latency_seconds{policy} | Độ trễ p50/p95/p99 của quyết định |
| limiter_timeouts_total | Trường hợp không biết script đã thực thi chưa |
| limiter_dedup_hits_total | Số lần retry dùng requestId đã có |
| limiter_backend_fallback_total{policy} | Tần suất fail-open/fail-closed hoặc limiter dự phòng |
| limiter_ttl_invalid_total | Phát hiện bucket có TTL = -1 hoặc giá trị không hợp lệ |
| limiter_allowed_over_limit_total | Số vi phạm đo được khi có workload/test có truth set |
| redis_evicted_keys / used_memory | Rủi ro mất state sớm do memory |
| redis_replication_health | Failover, link status và lag có thể ảnh hưởng quota |
| limiter_hot_keys / key_cardinality | Phát hiện skew và tấn công key explosion |

Không đưa **userId, IP hoặc requestId** trực tiếp làm label metric độ cardinality cao. Dùng policy/route/tenant tier hoặc nhóm đã ẩn danh và có độ cardinality giới hạn.

### 14.2. Một “đếm đúng” cần phép thử đối chiếu

Lấy một key limiter không tồn tại trước test, gửi 1.000 request đồng thời với limit 100, TTL đủ dài và Redis primary ổn định. Trong chính sách mỗi request được chấp nhận tối đa một lần, không retry và không có thất bại, mong đợi:

~~~text
accepted = 100
rejected = 900
GET bucket = 100
PTTL bucket > 0
~~~

Nếu dùng policy đếm cả request bị từ chối, giá trị counter có thể khác và phải thay điều kiện kiểm. Nếu đồng hồ hoặc TTL làm bucket đổi giữa lúc test, không thể kết luận từ một key duy nhất; cần cố định cửa sổ hoặc ghi lại bucket của từng request.

Mỗi thử nghiệm phải báo **điều kiện trước**, **số request duy nhất**, **decision được nhận** và **số phép gọi không biết kết quả**. Không cộng các timeout vào rejected rồi kết luận hệ thống an toàn.

## 15. Kịch bản kiểm thử cạnh tranh, TTL và sự cố

| Kịch bản | Cách tạo tình huống | Điều cần xác minh |
|---|---|---|
| 1.000 request cùng lúc | Nhiều Java thread/process cùng đánh một key | Không có hơn limit lần allowed trong cùng bucket khi primary ổn định |
| Biên fixed window | Gửi burst ở hai bên ranh giới phút | Hiểu khả năng burst gấp đôi và chọn đúng mô hình |
| Crash giữa INCR và EXPIRE | Thử phiên bản hai lệnh cũ | Có thể tạo key không TTL; script mới khắc phục |
| TTL bất thường | Tạo key sai kiểu hoặc không TTL | Script trả lỗi có kiểm soát và bật cảnh báo |
| Request retry cùng requestId | Lặp lại sau timeout giả lập | Với dedup, không tiêu quota lần hai trong phạm vi cam kết |
| Token bucket refill | Cạn bucket rồi mô phỏng thời gian trôi | Token tăng đúng tốc độ và không vượt capacity |
| Token bucket key expire | Để key hết TTL sau khi đã nạp đầy | Tạo lại full capacity là hợp lệ |
| Sliding window cạnh tranh | Request tới cùng thời điểm và sát cutoff | ZCARD và số accepted không vượt giới hạn cửa sổ |
| Redis primary failover | Gián đoạn node trong môi trường thử nghiệm | Đo khả năng mất counter và chính sách lỗi |
| Replica lag | Chặn hoặc làm chậm replication trong test | Quyết định vẫn thực hiện trên primary |
| Redis Cluster resharding | Di chuyển slot ở môi trường lab | Client xử lý MOVED/ASK, script đúng slot, không ghi sai node |
| Hot key / memory pressure | Tăng QPS vào một tenant, giới hạn memory lab | Phát hiện p99, eviction, backpressure và hiệu ứng toàn hệ thống |
| Sai đồng hồ | Cho hai Java instance lệch ranh giới | Kiểm tra sai bucket; cập nhật quy tắc nguồn thời gian |
| DB downstream lỗi | Cho limiter cấp quota nhưng nghiệp vụ thất bại | Policy attempt-based/success-based nhất quán, không hoàn trả tùy tiện |

Chỉ thực hiện các thử nghiệm phá hoại trên **môi trường lab được phép** vì thay đổi network, kill primary hoặc memory stress ảnh hưởng lưu lượng thực. Chỉ cần những phép thử phù hợp mục tiêu STEP này; vòng Content QA học thuật và bài tập nâng cao có thể tiếp tục ở giai đoạn sau.

### 15.1. Kiểm thử đa instance Java

Tạo hai hoặc nhiều instance dùng cùng Redis, cùng identity, route và policy. Đặt giới hạn 50/giây, cho mỗi instance gửi 100 request trong cùng cửa sổ. Trong điều kiện script không lỗi, chỉ có tối đa 50 lượt cấp phép tổng cộng; điều này chứng minh state được chia sẻ và thao tác nguyên tử tại Redis.

Nếu mỗi instance trả 50 lượt (tổng 100), rất có thể rate limiter đang nằm trong local memory, key không thống nhất, route/bucket khác nhau, hoặc policy chưa chia sẻ đúng nguồn trạng thái.

### 15.2. Kiểm thử kết quả mơ hồ

Cho Redis thực thi script nhưng chặn response trước khi Java nhận. Sau đó gửi lại cùng requestId. Với sliding log hoặc cơ chế dedup, phép thử phải xác nhận chỉ một lần tiêu quota trong thời gian giữ marker, kể cả khi client gọi hai lần.

Nếu Java không mang requestId ổn định giữa các lần retry, cần ghi nhận **giới hạn còn lại của thiết kế** thay vì khẳng định chống lặp.

## 16. Tình huống thực tế: bảo vệ API đăng nhập

Một dịch vụ Java có tám instance, Redis Cluster và ba quy tắc:

1. Tối đa **5 lần thử đăng nhập/phút** theo account đã chuẩn hóa.
2. Tối đa **30 lần thử/phút** theo IP do trusted proxy xác định.
3. Tối đa **500 lần thử/phút** trên toàn gateway để bảo vệ backend xác thực.

### 16.1. Phân tích thiết kế

**Hạn mức account** dùng fixed window nguyên tử hoặc sliding log tùy yêu cầu chống burst. Tạo key theo ID/account chuẩn hóa, không dùng password, token hoặc chuỗi tùy ý dài làm key.

**Hạn mức IP** dùng một key khác; không thể mặc định account key và IP key nằm cùng hash slot. Nếu kiểm hai limiter nối tiếp, một request có thể tiêu quota IP rồi bị account limit từ chối (hoặc ngược lại). Đây là lựa chọn **attempt-based** hợp lệ nếu được công bố; để có “chỉ trừ mọi quota khi tất cả cùng cho phép”, cần thiết kế transaction/phân vùng khác.

**Hạn mức toàn gateway** là hot key; đặt duy nhất một key trong Cluster có thể tạo bottleneck. Có thể dùng một limiter tầng gateway riêng hoặc chia quota theo gateway instance/region với mức chính xác đã định.

**Lỗi Redis:** với đăng nhập, ưu tiên chính sách chặt như fail-closed hoặc limiter dự phòng ở edge; không âm thầm bỏ giới hạn vì Redis timeout. Cần chú ý tránh biến lỗi toàn Redis thành khóa đăng nhập của mọi khách hàng mà không có phương án phục hồi/suy giảm.

### 16.2. Thứ tự xử lý request

~~~mermaid
flowchart TD
    A[Request login] --> B[Chuẩn hóa identity/IP từ nguồn tin cậy]
    B --> C[Kiểm limiter edge / IP]
    C -->|Từ chối| X[HTTP 429 + Retry-After]
    C -->|Qua| D[Kiểm limiter account trên Redis primary]
    D -->|Từ chối| X
    D -->|Qua| E[Thực hiện xác thực]
    E --> F[Trả kết quả; ghi metrics]
    D -->|Redis lỗi| G{Policy khi lỗi?}
    G -->|Fail-closed| H[503 hoặc mã lỗi vận hành phù hợp]
    G -->|Fallback| I[Limiter dự phòng có giới hạn]
~~~

Nếu Redis lỗi, trả **503 Service Unavailable** có thể phù hợp khi không thể xác định quota; HTTP **429** nên thể hiện quyết định thật sự rằng request đã vượt hạn mức. Tránh trả 429 chỉ vì Redis hỏng khiến client hiểu sai nguyên nhân. Có thể kèm Retry-After cho 503 theo chính sách retry của hệ thống, nhưng không khẳng định đây là một hạn mức đã được xác định.

### 16.3. Ba ca tranh chấp đáng chú ý

**Ca A — 20 request cùng account vào sát ranh giới:** fixed window có thể cấp tổng 10 lượt qua hai cửa sổ liên tiếp. Nếu yêu cầu an ninh không chấp nhận burst đó, dùng sliding log hoặc token bucket với capacity = 5 và refill phù hợp.

**Ca B — Java timeout sau khi Redis đã cấp quota:** retry cùng requestId nếu giao thức yêu cầu chỉ tính một lần. Nếu attempt-based muốn tính mỗi lần truy cập thực tế thì phải định nghĩa rõ việc replay có phải một attempt mới hay không.

**Ca C — Redis failover mất bộ đếm:** có thể cấp thêm một số lượt so với hạn mức dự kiến. Nếu không chấp nhận, cần tăng độ tin cậy của cơ chế state/quyền quyết định hoặc bổ sung giới hạn ở nơi có bảo đảm bền vững phù hợp. Không coi Lua nguyên tử là lời giải cho mất state sau failover.

## 17. Những lỗi thường gặp và cách nhận diện

1. **GET rồi SET để tăng counter.** Hai request có thể cùng đọc giá trị cũ, làm mất cập nhật.
2. **INCR rồi EXPIRE bằng hai lệnh riêng và gọi là hoàn toàn nguyên tử.** Crash ở giữa có thể tạo key không TTL.
3. **EXPIRE lại sau mọi request trong fixed window.** Người dùng gửi đều có thể bị chặn dài hơn dự kiến vì hạn không bao giờ hết.
4. **Chỉ kiểm count trước khi INCR.** Nhiều request có thể vượt quota vì đọc một trạng thái cũ.
5. **Fixed window được quảng cáo như giới hạn mọi 60 giây liên tục.** Không đúng tại ranh giới bucket.
6. **Token bucket có TTL ngắn hơn thời gian nạp đầy.** Key expire sẽ tái tạo full quota quá sớm.
7. **Sliding log quên xóa entry đã ra khỏi cửa sổ.** Quota không được trả lại đúng thời điểm và bộ nhớ tăng.
8. **Dùng cùng requestId cho hai thao tác độc lập.** Dedup có thể bỏ qua một thao tác hợp lệ.
9. **Retry sau timeout mà không nhận diện kết quả đã cấp.** Có thể tiêu quota hai lần.
10. **Đọc replica để quyết định allow.** Replica lag khiến nhiều request nhìn thấy counter cũ.
11. **Dùng Lua đa key khác hash slot trong Redis Cluster.** Không thỏa điều kiện thực thi script theo topology.
12. **Cho rằng MULTI/EXEC rollback mọi lỗi.** Những lệnh trước có thể đã ghi thành công.
13. **Cho rằng WAIT hoặc AOF bảo đảm không mất counter trong mọi failover.** Cần đánh giá ACK, fsync, replication, chính sách failover và RPO.
14. **Tự động DECR khi nghiệp vụ thất bại.** Có thể hoàn trả trùng hoặc làm quota tăng sai.
15. **Tất cả loại request được fail-open khi Redis lỗi.** Có thể mất bảo vệ brute force hoặc làm quá tải DB.
16. **Đếm quota theo X-Forwarded-For chưa xác thực.** Client giả mạo header có thể đổi bucket liên tục.
17. **Nhúng userId vào label metrics.** Cardinality metric có thể bùng nổ.
18. **Chỉ nhìn tỷ lệ HTTP 429.** Một limiter có thể ít trả 429 vì state liên tục bị eviction, chứ không phải vì tải thấp.

## 18. Câu hỏi tự kiểm tra

1. Vì sao INCR nguyên tử chưa giải quyết việc thiếu TTL nếu EXPIRE chạy ở command riêng?
2. Khi hai request đồng thời thấy count = limit − 1, cấu trúc GET → if → INCR có thể cấp bao nhiêu lượt? Làm sao khắc phục?
3. Fixed window 5 lần/phút cho phép bao nhiêu request trong 200 ms bao quanh ranh giới hai phút? Vì sao?
4. Nếu bucket có 10 token, refill 1 token/giây và TTL 2 giây, sai lệch nào có thể xuất hiện sau khi cạn token?
5. Vì sao sliding window log cần requestId duy nhất, và nó giải quyết retry trong phạm vi thời gian nào?
6. Những điều kiện nào khiến một Lua script trên Redis Cluster không thể cập nhật hai limiter key cùng lúc?
7. Nếu Redis primary ACK script tăng counter nhưng replica chưa kịp nhận trước failover, chuyện gì có thể xảy ra?
8. Vì sao đọc quota từ replica thường không phù hợp cho một hard limit?
9. Tại sao không được xem Retry-After bằng PTTL nếu fixed window key có grace sau cuối cửa sổ?
10. Nếu Java client timeout sau EVAL, có thể kết luận request đã bị từ chối không? Cần kiểm tra điều gì?
11. Hạn mức account và IP nằm trên hai shard: có thể bảo đảm trừ cả hai hoặc không trừ bên nào chỉ bằng hai EVAL độc lập không?
12. Khi nào nên fail-open và khi nào nên fail-closed? Hãy áp dụng cho đọc sản phẩm, đăng nhập và thanh toán.

### Bài tập áp dụng

Thiết kế một hệ thống rate limiter Java cho API xuất báo cáo với yêu cầu: tối đa 20 request/phút/tenant, không quá 3 job chạy đồng thời mỗi tenant và Redis Cluster có hai primary. Hãy mô tả:

- **Giới hạn theo thời gian** (fixed window, sliding log hoặc token bucket) và lý do chọn.
- **Giới hạn số job đang chạy** là một bài toán khác với giới hạn số request đến; cần permit/lease có hạn, cơ chế thu hồi khi job kết thúc hoặc worker chết và fencing nếu thao tác ngoài Redis còn tiếp tục.
- Hash tag để các key cần cập nhật nguyên tử nằm cùng slot, hoặc giao thức phối hợp nếu chia khác slot.
- Java adapter trả được phép/từ chối, TTL, thời gian chờ và xử lý retry khi kết quả Redis không chắc chắn.
- Chính sách nếu Redis bị restart, replica chậm hoặc failover trong lúc các job vẫn chạy.
- Phép thử với 200 request đồng thời và diễn tập crash ở từng điểm trước/sau khi nhận permit.

Viết các tiêu chí chấp nhận đo được. Ví dụ, trong điều kiện primary ổn định và không có lỗi ngoài mô hình, số request được nhận trong một bucket không vượt 20; số job còn giữ permit hợp lệ không vượt 3. Nêu rõ giới hạn nào còn có thể vi phạm khi failover hoặc worker bị treo.

## 19. Checklist triển khai rate limiter dùng Redis

- [ ] Policy mô tả rõ identity, route, time window, burst, giới hạn và cách đếm request.
- [ ] Đã chọn đúng thuật toán fixed window, sliding log/counter hay token bucket theo fairness cần có.
- [ ] Mọi quyết định đọc–kiểm–cập nhật trên một limiter được thực hiện nguyên tử tại primary.
- [ ] Các script kiểm đầu vào và trạng thái trước khi ghi, xử lý lỗi kiểu dữ liệu và TTL.
- [ ] TTL được tính theo thuật toán; bucket không tự reset sớm hoặc bị giữ quá hạn mong muốn.
- [ ] Đồng hồ/bucket do phía tin cậy xác định; có kiểm soát clock skew.
- [ ] Retry sau timeout có chính sách idempotency hoặc được tính là attempt mới một cách chủ đích.
- [ ] Nếu kiểm nhiều quota, đã biết phạm vi transaction theo hash slot và hành vi khi quota tầng sau từ chối.
- [ ] Không dùng replica chưa có bảo đảm freshness để cấp quota.
- [ ] Đã đánh giá mất counter/dedup marker khi failover, persistence và eviction.
- [ ] Java client có timeout, topology refresh, xử lý NOSCRIPT/MOVED/ASK và phản hồi HTTP 429 hợp lý.
- [ ] Fail-open/fail-closed được quyết định theo từng endpoint và nguy cơ nghiệp vụ.
- [ ] Principal/IP/route được chuẩn hóa và xác thực; không tạo key vô hạn từ input tùy ý.
- [ ] Có metrics cho allowed/rejected, dedup, script lỗi, timeout, TTL, evictions và latency.
- [ ] Đã test tải đồng thời, ranh giới cửa sổ, TTL, retry mơ hồ, Redis failover và Cluster resharding.
- [ ] Đã lưu runbook, giới hạn RPO, cách cô lập sự cố và tiêu chí nghiệm thu theo môi trường thật.

**Ghi nhớ:** Một rate limiter đúng cần đồng thời giữ **tính nguyên tử của quyết định cấp quota**, **ngữ nghĩa thời gian và TTL**, và **quy tắc cho retry, lỗi mạng và failover**. Redis giúp thực hiện quyết định rất nhanh trên một primary hoặc hash slot, nhưng không tự mang lại transaction xuyên nhiều shard, idempotency nghiệp vụ hay bảo đảm không mất trạng thái sau mọi sự cố.
