# Giới hạn tốc độ theo cửa sổ trượt và token bucket bằng Redis

## 1. Vì sao ứng dụng cần rate limiting?

Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, Redis được sử dụng như hệ thống dữ liệu khóa–giá trị tốc độ cao với `String`, `Hash`, `Set`, `Sorted Set`, `Streams`, TTL, persistence, replication và clustering. Ngoài cache, Redis rất phù hợp để **điều phối hạn mức yêu cầu giữa nhiều instance ứng dụng**. Một API Java/Spring có thể chạy sau load balancer với hàng chục replica; mỗi instance tự đếm trong bộ nhớ sẽ không nhìn thấy các yêu cầu do instance khác phục vụ. Redis cho phép các instance cập nhật trạng thái hạn mức tập trung bằng thao tác nguyên tử.

Ví dụ một API tìm kiếm có ngưỡng 60 yêu cầu/phút/người dùng, còn API gửi OTP chỉ cho phép 5 lần/10 phút/tài khoản. Khi lượng request vượt ngưỡng, hệ thống cần trả lời sớm, tránh tiếp tục gọi database hoặc dịch vụ gửi tin tốn phí.

**Rate limiting** là quyết định *có nhận thêm một lượng công việc tại thời điểm hiện tại hay không* theo một chính sách hạn mức. Mục tiêu có thể gồm:

- Bảo vệ database, Redis, API bên ngoài và worker khỏi tải đột biến.
- Bảo đảm công bằng giữa người dùng, tenant hoặc nhóm sử dụng dịch vụ.
- Giảm tình trạng thử mật khẩu, spam OTP, lạm dụng tài nguyên hoặc phát sinh phí lớn.
- Thực thi quota tạm thời theo endpoint, tenant, IP hoặc mức độ tiêu tốn tài nguyên.
- Giữ độ trễ và tỉ lệ lỗi của dịch vụ trong giới hạn khi có nhiều người truy cập.

Hai thuật toán phổ biến có đặc tính khác nhau:

1. **Sliding window (cửa sổ trượt):** giới hạn số yêu cầu trong *bất kỳ khoảng thời gian liên tục* dài `W`.
2. **Token bucket (thùng token):** cho phép burst tối đa `B` token, đồng thời nạp lại token theo tốc độ `r`.

Sau bài này, người học có thể chọn thuật toán theo nghiệp vụ, xây Redis key đúng phạm vi, dùng Lua để kiểm tra và cập nhật nguyên tử, tích hợp Java client, trả HTTP `429` phù hợp, đồng thời kiểm thử tải, race condition, replication và failover.

## 2. Phát biểu chính sách trước khi viết thuật toán

Trước khi chọn Redis command, cần xác định đầy đủ:

| Thành phần | Câu hỏi thiết kế | Ví dụ |
|---|---|---|
| **Chủ thể (identity)** | Đếm cho ai? | Người dùng đã xác thực, tenant, API key, IP từ proxy tin cậy |
| **Phạm vi (scope)** | Gộp những API nào? | `POST /orders`, tất cả endpoint tìm kiếm, toàn tenant |
| **Đơn vị chi phí (cost)** | Mỗi request tốn mấy đơn vị? | Đọc nhẹ = 1 token, truy vấn nặng = 5 token |
| **Ngưỡng** | Bao nhiêu request hoặc token? | 60 request/60 giây; bucket 10 token |
| **Hành vi khi hết hạn mức** | Trả gì và cho thử lại khi nào? | `429 Too Many Requests` cùng `Retry-After` |
| **Phạm vi nhất quán** | Mọi instance cùng áp dụng một hạn mức hay quota địa phương? | Toàn khu vực triển khai, từng tenant, mỗi cluster |
| **Khi Redis lỗi** | Tạm cho phép, tạm từ chối hay dùng bộ đếm dự phòng? | Quyết định theo mức rủi ro của endpoint |

Rate limit cho IP cần cân nhắc NAT: nhiều người dùng dùng chung một IP có thể ảnh hưởng nhau. Nếu đọc `X-Forwarded-For`, chỉ tin header do reverse proxy/gateway đã xác thực và cấu hình tin cậy cung cấp; client trực tiếp có thể giả mạo header này.

Không đặt raw access token, email, số điện thoại hay dữ liệu cá nhân vào tên key/metrics. Với tenant hoặc principal ID, dùng định danh nội bộ đã xác thực, có thể kết hợp prefix và hash khi cần.

Ví dụ tên khóa, chủ ý khác namespace giữa hai thuật toán:

~~~text
rl:sw:v1:tenant-17:user-42:search
rl:tb:v1:tenant-17:user-42:checkout
rl:sw:v1:tenant-17:ip-hash-9a8b:login
~~~

Các khóa của những tenant hoặc user độc lập nên được phân bố đều trên Redis Cluster. Không thêm Redis Cluster hash tag `{tenant-17}` cho mọi key cùng tenant nếu không cần thao tác đa khóa nguyên tử: làm vậy có thể dồn toàn bộ hạn mức của tenant lớn lên một shard.

## 3. Cửa sổ cố định và hạn chế tại ranh giới

Một cách đếm đơn giản là `INCR` trên key chứa bucket thời gian:

~~~text
rl:fixed:user-42:minute-100  -> 60
rl:fixed:user-42:minute-101  -> 1
~~~

Khi yêu cầu đầu của mỗi phút tới, tạo bucket mới với TTL. Cách làm này tiết kiệm bộ nhớ nhưng tạo vấn đề **boundary burst**. Nếu giới hạn là 60 yêu cầu/phút:

~~~text
12:00:59.900   nhận 60 yêu cầu trong cuối phút 12:00
12:01:00.100   nhận 60 yêu cầu trong đầu phút 12:01
               └─> 120 yêu cầu chỉ cách nhau khoảng 200 ms
~~~

Mỗi phút lịch riêng đều “hợp lệ” nhưng mục tiêu kiểm soát **tốc độ ở mọi khoảng 60 giây** không đạt. Với tác vụ cần giới hạn nghiêm ngặt theo khoảng thời gian lăn, cần **sliding window log**; với luồng được phép burst theo dung lượng định sẵn, dùng **token bucket**.

## 4. Sliding window: đếm yêu cầu trong khoảng thời gian liên tục

### 4.1. Định nghĩa và công thức

Đặt:

- `N`: số request tối đa.
- `W`: chiều dài cửa sổ tính bằng mili giây.
- `t`: thời điểm request đang được kiểm tra.

Xét các request đã **được chấp nhận** có timestamp nằm trong khoảng:

\[
(t-W,\;t]
\]

Request mới chỉ được chấp nhận khi:

\[
\operatorname{count}(t-W,\;t] < N
\]

Ví dụ: `N = 5`, `W = 10 giây`. Năm yêu cầu đã được chấp nhận tại các mốc `0s, 1s, 2s, 3s, 9s`. Request tại `9,5s` bị từ chối, vì có đủ năm yêu cầu trong 10 giây vừa qua. Đến đúng `10s`, request tại `0s` không còn thuộc cửa sổ `(0s, 10s]` nên một request mới có thể được nhận.

Nếu quyết định từ chối lúc `9,5s`, thời gian chờ sớm nhất tính từ timestamp của request cũ nhất còn trong cửa sổ là `10 - 9,5 = 0,5 giây`. Đó là cơ sở tính `Retry-After`.

### 4.2. Dùng Redis Sorted Set để lưu sliding-window log

Một key `Sorted Set` lưu **một member cho mỗi request được nhận**:

| Thuộc tính | Redis biểu diễn | Ý nghĩa |
|---|---|---|
| Key | `rl:sw:v1:tenant-17:user-42:search` | Chủ thể + scope |
| Score | Timestamp mili giây | Thời điểm được nhận vào cửa sổ |
| Member | Attempt ID duy nhất | Phân biệt các request cùng mili giây |
| TTL của key | Khoảng `W` cộng biên nhỏ từ lần chấp nhận cuối | Dọn trạng thái sau một thời gian không có yêu cầu được nhận |

Các thao tác tương ứng:

1. `ZREMRANGEBYSCORE key -inf (t-W)`: bỏ các request đã rời cửa sổ; trong Lua có thể dùng khoảng đóng `-inf` đến `t-W` để xóa mốc đúng biên.
2. `ZCARD key`: đếm những request còn hiệu lực.
3. Nếu `count < N`, `ZADD key NX t uniqueAttemptId`: ghi dấu một request mới.
4. `PEXPIRE key ...`: dọn key sau khi không còn request được nhận; nếu bị từ chối, không cần kéo dài TTL.

Điểm then chốt là **kiểm tra và cập nhật phải nguyên tử**. Nếu Java instance A và B cùng `ZCARD` được `4` rồi đều `ZADD`, cả hai có thể được nhận dù limit = 5. Lua script thực thi trọn chuỗi thao tác trên một Redis node, tránh race này.

### 4.3. Lua sliding window: quyết định và ghi dấu nguyên tử

Script sau nhận duy nhất một `KEYS[1]` nên phù hợp với Redis standalone và Redis Cluster (route script đến primary sở hữu slot). Thời gian lấy từ lệnh `TIME` trên Redis để giảm lệch đồng hồ giữa các instance Java.

~~~lua
-- KEYS[1]: key ZSET của principal + scope
-- ARGV[1]: limit N, số nguyên dương
-- ARGV[2]: windowMs W, số nguyên dương
-- ARGV[3]: attemptId, duy nhất với mỗi lần đánh giá
-- Output: {allowed, remaining, retryAfterMs}
-- allowed = 1 nhận, 0 vượt hạn mức, -1 attemptId đã tồn tại.

local key = KEYS[1]
local limit = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])
local attemptId = ARGV[3]

if not limit or limit < 1 or limit ~= math.floor(limit)
   or not windowMs or windowMs < 1 or windowMs ~= math.floor(windowMs)
   or not attemptId or attemptId == "" then
  return redis.error_reply("INVALID_RATE_LIMIT_ARGUMENTS")
end

local currentTime = redis.call("TIME")
local nowMs = tonumber(currentTime[1]) * 1000
  + math.floor(tonumber(currentTime[2]) / 1000)
local cutoff = nowMs - windowMs

-- Cửa sổ được định nghĩa là (now-W, now].
redis.call("ZREMRANGEBYSCORE", key, "-inf", cutoff)

local count = redis.call("ZCARD", key)
if count >= limit then
  local earliest = redis.call("ZRANGE", key, 0, 0, "WITHSCORES")
  local firstMs = tonumber(earliest[2])
  local retryMs = math.max(1, firstMs + windowMs - nowMs)
  return {0, 0, retryMs}
end

local added = redis.call("ZADD", key, "NX", nowMs, attemptId)
if added ~= 1 then
  -- Không tính lại một attempt ID đã tồn tại.
  -- Ứng dụng cần xử lý kết quả lần gọi trước theo protocol riêng.
  return {-1, limit - count, 0}
end

-- Giữ key tới sau khi request mới nhất rời cửa sổ.
redis.call("PEXPIRE", key, windowMs + 1000)
return {1, limit - count - 1, 0}
~~~

Ví dụ gọi từ `redis-cli` để kiểm tra cú pháp và kết quả trong môi trường thử nghiệm (thay script bằng nội dung bên trên hoặc sử dụng `EVALSHA` do Java client quản lý):

~~~text
EVAL "<Lua script sliding window>" 1 rl:sw:v1:user-42:search 5 10000 attempt-001
-- -> {1, 4, 0}: nhận request, còn 4 lượt trong cửa sổ
~~~

Đây là **cú pháp minh họa**, chuỗi `<Lua script sliding window>` phải được thay bằng code Lua thực tế; không chạy nguyên văn chuỗi placeholder trên production.

**Đọc kết quả:** `allowed=1` cho phép xử lý; `0` trả `429` với `retryAfterMs`; `-1` là attempt ID trùng, cần quyết định theo kết quả đã lưu ở tầng idempotency hoặc báo lỗi nội bộ. Không coi `-1` là một request mới được phép thực thi.

**Giới hạn và giả định:**

- Java phải tạo attempt ID phân biệt các lần gọi. Không chỉ dùng `nowMs` làm member: nhiều request cùng mili giây sẽ ghi đè member, khiến phép đếm sai.
- Nếu client timeout sau khi script đã chạy và gọi lại với attempt ID **mới**, hạn mức có thể bị tính **hai lần**. Nếu cần tính đúng một logical operation, dùng idempotency key và lưu outcome riêng; rate limit không thay thế idempotency.
- Giả định đồng hồ Redis chạy tương đối ổn định; khi đồng hồ node nhảy hoặc failover sang node có thời gian khác, cửa sổ có thể lệch. Đồng bộ NTP, kiểm thử time skew và monitoring là cần thiết.
- Redis trả kết quả nguyên tử ở **primary sở hữu key**, nhưng marker mới có thể chưa kịp nhân bản khi failover; không thể dùng mỗi script này làm bằng chứng hạn mức tuyệt đối qua mọi sự cố.
- Không cho client tự cung cấp `limit`/`windowMs` tuỳ ý từ HTTP. Các giá trị này do server lấy từ policy tin cậy; nếu cấu hình thay đổi, cần quy định chuyển trạng thái hoặc dùng key có version chính sách.

### 4.4. Bộ nhớ, thời gian xử lý và biến thể xấp xỉ

Với sliding-window log, mỗi request được nhận chiếm một member trong ZSET. Nếu `N = 100` và `W = 60 giây`, một key chủ thể có thể giữ tối đa khoảng 100 members đang hoạt động. Khi có 1 triệu người dùng độc lập, tổng số key, member và Redis overhead có thể lớn.

Độ phức tạp điển hình:

| Phép toán | Độ phức tạp ước lượng |
|---|---|
| `ZADD` | `O(log N)` |
| `ZCARD` | `O(1)` |
| `ZREMRANGEBYSCORE` | `O(log N + M)` với `M` phần tử bị xóa |
| Bộ nhớ | `O(N)` trên một key hạn mức nếu chỉ ghi request được nhận |

Nếu cần tiết kiệm bộ nhớ, có thể dùng **sliding-window counter xấp xỉ**, lưu bộ đếm ở hai bucket liên tiếp rồi nội suy theo phần thời gian còn lại:

\[
\widehat{c} = c_{\text{current}}
  + c_{\text{previous}}\left(1-\frac{\text{elapsed}}{W}\right)
\]

Thuật toán này chỉ **ước lượng** số request thực nằm trong cửa sổ, có thể cho phép hoặc từ chối lệch so với giới hạn chính xác khi lưu lượng tập trung gần ranh giới. Không lựa chọn phương án xấp xỉ nếu cần khẳng định cứng “không quá N lần trong mọi cửa sổ W”.

## 5. Token bucket: burst có kiểm soát và tốc độ duy trì

### 5.1. Mô hình

Một bucket có:

- **Capacity `B`:** số token tối đa khi bucket đầy.
- **Refill rate `r`:** tốc độ nạp token, đơn vị *token/giây*.
- **Cost `c`:** token cần tiêu thụ cho một request.
- **Balance `b`:** số token đang còn.
- **Last refill time:** mốc để tính lượng token đã được nạp kể từ lần đánh giá trước.

Tại thời điểm `t`, sau `Δt` giây:

\[
b_{\text{refilled}}=\min(B,\; b_{\text{previous}} + r\Delta t)
\]

Quyết định:

\[
\text{allow} \iff b_{\text{refilled}}\ge c
\]

Nếu cho phép, số token còn lại là `b_{\text{new}} = b_{\text{refilled}} - c`. Nếu không, giữ nguyên số token đã refill (không trừ `c`) và tính thời gian tối thiểu đến lúc đủ:

\[
\text{retryAfterSeconds}
  =\frac{c-b_{\text{refilled}}}{r}
\quad \text{khi } b_{\text{refilled}} < c
\]

Ví dụ `B = 5 token`, `r = 1 token/giây`, mỗi request tốn `c = 1`:

~~~text
0s:  bucket đầy 5 token, nhận 5 request -> còn 0
0s:  request thứ 6 -> từ chối, thử lại sớm nhất sau 1 giây
1s:  nạp thêm 1 token -> nhận 1 request
3s:  nếu không có request giữa 1s và 3s, có 2 token -> nhận tối đa 2 request
8s:  nếu không dùng tiếp, bucket có thể đầy lại tới capacity 5
~~~

Điểm quan trọng: giới hạn burst là `B`. Sau burst ban đầu, tốc độ duy trì lâu dài xấp xỉ `r` token/giây. Nếu request có cost khác nhau, tốc độ số lượng request tương ứng phụ thuộc cost.

### 5.2. Vì sao token bucket khác sliding window?

Với cùng mục tiêu trung bình 1 request/giây:

- **Sliding window `N = 60, W = 60s`:** có thể nhận ngay 60 request nếu cửa sổ trước đó trống, sau đó không nhận thêm cho tới khi những request đầu rời cửa sổ.
- **Token bucket `B = 10, r = 1/s`:** chỉ nhận ngay 10 request nếu bucket đang đầy, rồi cho phép thêm khoảng 1 request mỗi giây.

Hai cấu hình có tốc độ trung bình dài hạn gần nhau nhưng **hình dạng burst rất khác**. Cửa sổ trượt diễn đạt chính xác “không quá N yêu cầu trong W”; token bucket diễn đạt “được tích lũy tối đa B đơn vị công việc và tiêu thụ với tốc độ nạp r”.

Token bucket thường phù hợp để làm mượt tải downstream và bảo vệ endpoint có chi phí khác nhau. Sliding window thích hợp cho chính sách dạng quota trong khoảng thời gian lăn, như “không quá năm lần yêu cầu OTP trong mười phút”.

## 6. Token bucket bằng Redis Hash và Lua

### 6.1. Biểu diễn trạng thái

Sử dụng một `Hash` cho mỗi principal/scope:

~~~text
Key: rl:tb:v1:tenant-17:user-42:search

tokens   = 7.5
last_ms  = 1793500000000
TTL      = thời gian idle đủ để bucket nạp đầy
~~~

Không cần tạo tác vụ cron nạp token. Thực hiện **lazy refill**: khi request đến, tính lượng token tương ứng thời gian trôi qua rồi cập nhật balance và mốc mới. Nếu không ai dùng bucket, key có thể tự hết hạn; lần truy cập sau đó khởi tạo bucket đầy.

**Điều kiện quan trọng:** TTL idle của Hash phải **không ngắn hơn thời gian nạp đầy** `B/r` (đổi sang mili giây). Nếu Redis xóa key trước khi đáng lẽ bucket đầy, lần request tiếp theo được nhận bucket đầy sớm hơn quy tắc.

### 6.2. Lua token bucket với một key

Ví dụ sau dùng số thực Lua cho token. Phù hợp để học thuật toán và các hạn mức thông thường; ứng dụng yêu cầu tính toán tài nguyên chính xác cao có thể dùng **đơn vị số nguyên cố định**, ví dụ microtoken, để hạn chế sai số dấu phẩy động.

~~~lua
-- KEYS[1]: Hash trạng thái bucket
-- ARGV[1]: capacity B (token)
-- ARGV[2]: refillPerSecond r (>0, token/giây)
-- ARGV[3]: cost c (>0 và <= B)
-- ARGV[4]: idleTtlMs (>= B/r * 1000)
-- Output: {allowed, remainingWholeTokens, retryAfterMs}

local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local ttlMs = tonumber(ARGV[4])

if not capacity or capacity <= 0
   or not refill or refill <= 0
   or not cost or cost <= 0 or cost > capacity
   or not ttlMs or ttlMs < math.ceil(capacity * 1000 / refill) then
  return redis.error_reply("INVALID_BUCKET_ARGUMENTS")
end

local currentTime = redis.call("TIME")
local nowMs = tonumber(currentTime[1]) * 1000
  + math.floor(tonumber(currentTime[2]) / 1000)

local existing = redis.call("HMGET", key, "tokens", "last_ms")
local tokens
local lastMs

if not existing[1] and not existing[2] then
  -- Bucket mới bắt đầu đầy.
  tokens = capacity
  lastMs = nowMs
elseif not existing[1] or not existing[2] then
  return redis.error_reply("CORRUPT_BUCKET_STATE")
else
  tokens = tonumber(existing[1])
  lastMs = tonumber(existing[2])
  if not tokens or not lastMs then
    return redis.error_reply("CORRUPT_BUCKET_STATE")
  end
end

-- Chặn delta âm nếu clock bị điều chỉnh ngược.
local elapsedMs = math.max(0, nowMs - lastMs)
tokens = math.min(capacity, tokens + elapsedMs * refill / 1000)
lastMs = math.max(nowMs, lastMs)

local allowed = 0
local retryMs = 0
if tokens >= cost then
  allowed = 1
  tokens = tokens - cost
else
  retryMs = math.ceil((cost - tokens) * 1000 / refill)
end

redis.call("HSET", key,
  "tokens", string.format("%.9f", tokens),
  "last_ms", lastMs)
redis.call("PEXPIRE", key, ttlMs)

return {allowed, math.floor(tokens), retryMs}
~~~

Với `capacity=10`, `refill=2 token/giây`, `cost=1`, `idleTtlMs=60000`, bucket có thể cho burst 10 request. Sau khi hết token, request 11 cần chờ tối thiểu khoảng 500 ms nếu không có request khác dùng token trước.

**Lưu ý về ngữ nghĩa:**

- `retryAfterMs` chỉ là **ước lượng thời điểm sớm nhất** đủ token nếu không bị request khác tiêu thụ trước; không phải phiếu đặt chỗ bảo đảm request tiếp theo sẽ được nhận.
- `remainingWholeTokens` dùng `floor` để trả về số nguyên hiển thị; bucket có thể giữ 0,7 token, nhưng không đủ cho request cost = 1. Nếu muốn hiển thị đơn vị nhỏ hơn, quy định cách làm tròn riêng.
- `HSET` và `PEXPIRE` cùng nằm trong Lua nên quyết định, refill và ghi trạng thái không bị request khác chen giữa trên cùng Redis node.
- Trên path bị từ chối, script vẫn cập nhật `last_ms` và balance đã refill. TTL được làm mới theo hoạt động của key; đó là lý do policy idle TTL phải đủ dài.
- Số thực Lua và định dạng `%.9f` có giới hạn độ chính xác. Với cost rất nhỏ hoặc yêu cầu ràng buộc tài chính, chuyển sang biểu diễn integer fixed-point có kiểm tra overflow, không lấy script ví dụ làm bộ tính toán tài chính.
- Cấu hình rate/capacity thay đổi trong khi Hash còn sống có thể đổi ý nghĩa số token đã lưu; cần thiết kế version trong key hoặc kế hoạch chuyển trạng thái khi sửa policy.

### 6.3. Weighted token: request nặng dùng nhiều ngân sách hơn

Một endpoint đọc thông thường có thể tốn 1 token, tạo báo cáo lớn tốn 5 token, xuất dữ liệu hàng loạt tốn 10 token. Trong token bucket, truyền `cost` tương ứng vào Lua theo **đánh giá của server**. Không để client tự gửi cost thấp hơn để vượt hạn mức.

Nếu `cost > B` thì request **không bao giờ đủ token**. Script trên từ chối tham số như một lỗi cấu hình. Cần bảo đảm capacity ít nhất bằng cost lớn nhất mà endpoint hỗ trợ, hoặc chia nhỏ công việc có kiểm soát.

## 7. So sánh hai thuật toán và lựa chọn

| Tiêu chí | Sliding-window log (`ZSET`) | Token bucket (`Hash`) |
|---|---|---|
| Chính sách dễ diễn đạt | “Không quá N request trong bất kỳ W giây” | “Tối đa B token burst, nạp r token/giây” |
| Khả năng burst | Có thể nhận đến N request ngay khi cửa sổ trống | Giới hạn burst tại B và mức token hiện có |
| Tốc độ dài hạn | Khoảng N/W request/giây khi tải liên tục | Khoảng r/c request/giây nếu mỗi request cost c |
| Redis state trên một key | Tối đa khoảng N sorted-set members | Hai trường `tokens` và `last_ms` |
| Độ phức tạp | `O(log N + M)` cho xóa cũ, thêm vào | `O(1)` về số lệnh/field |
| Tính chính xác | Exact trong phạm vi một key/primary còn dữ liệu và đồng hồ hợp lệ | Tính theo refill, chịu sai số số thực nếu dùng floating point |
| Khi nhiều request đồng thời | Lua xử lý tuần tự, không over-admit trên cùng primary | Lua xử lý tuần tự, không chi vượt số token trên cùng primary |
| Khi trạng thái Redis bị mất | Cửa sổ có thể trở thành trống sớm, cho nhiều request | Bucket có thể được khởi tạo đầy sớm, cho burst mới |
| Tình huống nên ưu tiên | OTP, chính sách không quá X hành động/W | Giới hạn API tải cao, bảo vệ downstream, weighted request |

**Không có thuật toán nào bảo đảm quota tuyệt đối trên nhiều Redis primary hoặc nhiều region độc lập** nếu trạng thái không được phối hợp. Phạm vi “toàn cục” phải được xác định theo tuyến điều phối và nơi lưu key.

### 7.1. Có nên kết hợp nhiều hạn mức?

Đôi khi cần:

- `10 request/giây/người dùng` để kiểm soát burst.
- `500 request/phút/tenant` để phân bổ tài nguyên.
- `5 lần gửi OTP/10 phút/tài khoản` để giảm abuse.

Có thể dùng các limiter tuần tự tại API gateway và ứng dụng. Nhưng khi kiểm tra key user trước, rồi key tenant sau ở hai slot khác nhau, request bị từ chối ở bước sau có thể **đã tiêu tốn** quota của bước trước. Nếu hệ thống yêu cầu chấp nhận hoặc trừ đồng thời nhiều quota, phải thiết kế rõ tính nguyên tử: các key cùng Redis Cluster slot có thể được kiểm tra bằng một Lua script đa key, hoặc dùng cơ chế điều phối/phân vùng khác; không mặc định nhiều lời gọi Redis riêng là transaction toàn cục.

Với mỗi tầng, ghi rõ “đếm request đã **được chấp nhận tại tầng này**” hay “đếm **mọi attempt**”. Hai cách phục vụ mục tiêu khác nhau: hạn mức abuse thường đếm cả attempt bị lỗi, hạn mức chi phí xử lý chỉ nên trừ khi tác vụ thực sự được nhận.

## 8. Tích hợp vào Java/Spring với Redis client

### 8.1. Gọi Lua qua Spring Data Redis

Spring Data Redis cung cấp `RedisScript` để gọi Lua, và các client như Lettuce/Jedis có cơ chế gửi `EVAL`/`EVALSHA`. Có thể khai báo một bean `RedisScript<List>` từ văn bản Lua đã được kiểm thử và gọi qua `StringRedisTemplate`.

Ví dụ Java dưới đây là **đoạn minh họa phương thức**: `slidingWindowScript` chứa script ở mục 4; `tokenBucketScript` chứa script ở mục 6. Để tích hợp đầy đủ cần wiring bean, lựa chọn phiên bản Spring Data Redis và xử lý lỗi kết nối.

~~~java
record RateLimitDecision(boolean allowed, long remaining, long retryAfterMs) {}

RateLimitDecision slidingWindow(
        String principalKey, int limit, Duration window) {
    String attemptId = UUID.randomUUID().toString();

    List<?> raw = redisTemplate.execute(
        slidingWindowScript,
        List.of(principalKey),
        String.valueOf(limit),
        String.valueOf(window.toMillis()),
        attemptId
    );

    if (raw == null || raw.size() != 3) {
        throw new IllegalStateException("Missing rate-limit result");
    }
    long code = ((Number) raw.get(0)).longValue();
    long remaining = ((Number) raw.get(1)).longValue();
    long retryMs = ((Number) raw.get(2)).longValue();

    if (code == -1) {
        throw new IllegalStateException("Duplicate evaluation attempt ID");
    }
    return new RateLimitDecision(code == 1, remaining, retryMs);
}

RateLimitDecision tokenBucket(
        String principalKey,
        int capacity,
        double refillPerSecond,
        int cost,
        Duration idleTtl) {
    List<?> raw = redisTemplate.execute(
        tokenBucketScript,
        List.of(principalKey),
        String.valueOf(capacity),
        String.valueOf(refillPerSecond),
        String.valueOf(cost),
        String.valueOf(idleTtl.toMillis())
    );

    if (raw == null || raw.size() != 3) {
        throw new IllegalStateException("Missing token-bucket result");
    }
    return new RateLimitDecision(
        ((Number) raw.get(0)).longValue() == 1,
        ((Number) raw.get(1)).longValue(),
        ((Number) raw.get(2)).longValue()
    );
}
~~~

Đảm bảo `RedisTemplate` dùng serializer thích hợp cho key và arguments, `RedisScript` khai báo result type là `List.class` và nơi gọi xử lý đúng kiểu số nguyên mà client trả về. Với mã giả trên, `redisTemplate` là một `StringRedisTemplate` đã inject; các imports, class, bean chưa được hiển thị để giữ ví dụ tập trung vào thuật toán.

Khi dùng Redis Cluster, script một key có thể route đến node sở hữu hash slot; **không tự ghép thêm một key nằm ở slot khác** vào script. Cấu hình timeouts, connection pool và topology refresh trong Java client phải phù hợp tải và cơ chế failover.

### 8.2. Đặt limiter ở đâu trong HTTP pipeline?

~~~mermaid
flowchart TD
    R["HTTP request"] --> P["Xác định IP tin cậy / xác thực người dùng"]
    P --> Q["Chọn policy theo principal, tenant và endpoint"]
    Q --> L["Lua rate limit trên Redis"]
    L --> A{"Được chấp nhận?"}
    A -- "Không" --> X["HTTP 429 + Retry-After"]
    A -- "Có" --> S["Validate nghiệp vụ, idempotency nếu cần, xử lý request"]
    S --> B["Kết quả HTTP + metrics"]
    L --> E{"Redis gặp lỗi?"}
    E -- "Có" --> F["Fail-open có giới hạn hoặc fail-closed theo policy"]
~~~

Đối với endpoint đăng nhập chưa xác thực, cần tầng limiter trước đăng nhập dựa trên IP tin cậy hoặc thông tin chống lạm dụng khác, và có thể thêm limiter theo principal sau khi nhận biết tài khoản. Với endpoint đã xác thực, principal/tenant lấy từ security context của server, không tin giá trị `userId` người gọi tự gửi.

Nếu request có `Idempotency-Key` và chỉ là một lần retry sau timeout, ứng dụng cần quy định limiter xử lý ra sao: đếm **attempt** để chống abuse, hay tra cứu kết quả đã hoàn tất trước để không tính thêm chi phí nghiệp vụ. Có thể tách tầng giới hạn mạng/attempt khỏi tầng giới hạn xử lý tác vụ mới. **Không dùng token bucket như cơ chế duy nhất đảm bảo idempotency**.

### 8.3. Trả HTTP 429 và Retry-After

Một phản hồi minh họa:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Cache-Control: no-store
Content-Type: application/json

{"code":"RATE_LIMITED","retryAfterMs":2500}
~~~

`Retry-After` theo dạng số giây nên lấy `ceil(retryAfterMs / 1000)`; ở ví dụ, 2.500 ms làm tròn thành 3 giây. Giá trị này chỉ là dự kiến có thể thử lại; request vẫn có thể bị từ chối nếu hạn mức tiếp tục bị tiêu thụ.

Tùy hợp đồng API, có thể bổ sung header thông báo limit, remaining và thời điểm reset. Không công khai principal key, internal Redis key, thông tin tenant khác hoặc chi tiết hạ tầng không cần thiết. Response status `429` nên được phân biệt với `503` do Redis unavailable hoặc nguồn nghiệp vụ quá tải, để client backoff đúng trường hợp.

### 8.4. Khi Redis không phản hồi

Không mặc định mọi endpoint đều có cùng chiến lược:

| Trường hợp | Hướng xử lý |
|---|---|
| API đọc công khai, ít rủi ro | Có thể fail-open **có chặn bằng local fallback**, giới hạn concurrency và giám sát để tránh làm quá tải downstream |
| Gửi OTP, thử đăng nhập, thao tác nhạy cảm | Có thể fail-closed hoặc chuyển sang limiter dự phòng có bảo đảm phù hợp; tránh mở cửa không giới hạn khi Redis chết |
| API giao dịch có idempotency | Giữ invariant giao dịch tại nguồn bền vững; quyết định rate-limit failure theo hợp đồng, không bỏ qua kiểm soát chống trùng |
| Redis Cluster đang failover | Retry script có giới hạn với timeout/jitter; ghi metrics và nhận thức kết quả lần gọi trước có thể không rõ |

Local fallback ở từng Java instance **không còn là hạn mức toàn cụm**. Nếu có 10 instance và mỗi instance cho phép 10 request, tổng có thể thành 100 request trong cùng khoảng. Cần ghi rõ chế độ giảm cấp và giới hạn tạm thời tương ứng.

## 9. Tính nhất quán, replication, persistence và Redis Cluster

### 9.1. Nguyên tử ở một primary không đồng nghĩa bền vững tuyệt đối

Lua script bảo đảm không có hai request cùng sửa key xen kẽ trên một primary Redis. Tuy nhiên:

1. Redis primary thực thi script và trả “allowed”.
2. Primary lỗi trước khi write state được replica nhận hoặc lưu bền.
3. Replica được bầu làm primary có trạng thái hạn mức cũ.
4. Request mới có thể được nhận vượt tổng số request mà hệ thống trước đó đã cho phép.

Redis replication mặc định là **bất đồng bộ**; AOF/RDB và `WAIT` có những vai trò về độ bền hoặc đồng bộ nhưng không biến mọi lần chấp nhận thành transaction bền vững toàn hệ thống. Nếu yêu cầu chính sách hạn mức là bất biến an toàn tuyệt đối xuyên failover/region, phải thiết kế nơi điều phối có bảo đảm thích hợp hơn và chấp nhận đánh đổi latency/availability.

### 9.2. Đọc/ghi vào primary đúng slot

Hai Lua script trên cập nhật state, nên phải chạy trên **primary** sở hữu key. Không chuyển các kiểm tra hạn mức sang read replica chỉ để giảm tải: lag có thể cho quyết định sai. Với Redis Cluster:

- Dùng client hỗ trợ slot routing, `MOVED` và `ASK`.
- Đặt mỗi limiter trong **một key** giúp script chạy gọn trên một slot.
- Chia key theo principal/tenant/scope để phân bổ tải; một global key chung dễ thành **hot key** và không scale theo số shard.
- Hạn mức global giữa nhiều region cần một điểm điều phối chung hoặc thuật toán phân bổ quota theo region; chỉ dùng cluster riêng ở từng region sẽ nhân tổng hạn mức theo số vùng hoạt động.

### 9.3. Eviction và TTL ảnh hưởng trực tiếp đến quota

Khi Redis xóa một key limiter trước thời hạn do `maxmemory-policy` hoặc lỗi:

- Sliding window coi như không có request lịch sử.
- Token bucket khởi tạo đầy.

Hai trường hợp đều có thể **cho phép nhiều hơn dự kiến**. Vì vậy cần theo dõi `evicted_keys`, memory, chính sách `maxmemory-policy`, số key active và hiệu quả TTL. Với hạn mức nhạy cảm, xem xét Redis deployment riêng và policy tránh eviction dữ liệu limiter (cùng kiểm soát memory/backpressure phù hợp).

Đối với token bucket, `PEXPIRE` theo idle TTL sẽ xóa key khi đủ thời gian để bucket có thể đầy. Nếu eviction xảy ra **trước** mốc đầy, trạng thái bị reset sai. Với sliding window, TTL theo request **được nhận gần nhất** bảo toàn thời gian cần giữ danh sách; request bị từ chối không cần khiến key sống mãi.

### 9.4. Quản lý thời gian

Thời gian từ `TIME` trên server Redis làm giảm clock skew giữa Java instances, nhưng không bảo đảm đồng hồ không bao giờ bị điều chỉnh ngược hoặc tiến nhanh. Các triển khai thật cần:

- Đồng bộ thời gian cho Redis nodes, theo dõi drift/clock adjustments.
- Xác định biên rõ ràng: trong sliding window `(t-W, t]`, event đúng `t-W` đã ra khỏi cửa sổ.
- Kiểm thử lệch thời gian khi failover hoặc restore.
- Dùng timestamp 64-bit milliseconds trong Java; không ép vào `int`.
- Không xem mốc thời gian do client không tin cậy gửi làm quyết định quota.

## 10. Hiệu năng và khả năng mở rộng

### 10.1. Mỗi request thêm một round trip Redis

Rate limiter chạy trước nghiệp vụ có thể trở thành thành phần ảnh hưởng latency của **mọi** request. Lua giúp gộp nhiều bước vào một round trip; tuy nhiên Lua vẫn chiếm thời gian thực thi trên Redis, và script quá lâu có thể làm tăng latency của các lệnh khác.

Đo các thông số:

- p50/p95/p99 latency của Redis `EVALSHA`, bao gồm network.
- QPS của script theo thuật toán, scope và tỷ lệ accept/reject.
- CPU, memory, network và latency spike của Redis primary.
- Size của ZSET theo key nóng, số phần tử xóa mỗi lần và các trường hợp window rất lớn.
- Số active principal/scope và overhead key/TTL; số key thường quan trọng không kém số request.

Nếu cần hàng triệu quyết định/giây, đánh giá rate limiting tại gateway, giới hạn cục bộ có quota cấp phát trước, shard hợp lý hoặc giải pháp chuyên dụng. Các phương án này đổi lấy tính chặt chẽ của hạn mức toàn cục; phải ghi rõ độ lệch cho phép.

### 10.2. Chọn tham số tránh quá tải Redis

Với sliding window:

- Không đặt `N` rất lớn cho từng user nếu không có đủ RAM để giữ ZSET.
- Lựa chọn `W` theo nghiệp vụ; cửa sổ nhiều ngày với log từng request thường rất tốn bộ nhớ.
- Nếu chỉ cần quota xấp xỉ, cân nhắc sliding-window counter có bucket thay vì từng event.

Với token bucket:

- Capacity `B` giới hạn burst tối đa xuống backend.
- Refill `r` phải nhỏ hơn hoặc bằng tốc độ downstream có thể duy trì **trên phạm vi chia sẻ**.
- Cost `c` phản ánh áp lực tài nguyên; chỉ dùng số nguyên hoặc fixed point khi cần tránh sai số.
- TTL idle ≥ thời gian nạp đầy; theo dõi cardinality của key và thay đổi policy.

Không biến Redis key thành “bản ghi lịch sử vô thời hạn”; Redis phù hợp để giữ trạng thái giới hạn tốc độ có TTL, còn audit lâu dài nếu cần phải lưu trong hệ thống thích hợp.

## 11. Metrics, cảnh báo và chính sách vận hành

| Tên metric gợi ý | Diễn giải | Dấu hiệu cần điều tra |
|---|---|---|
| `rate_limit_decisions_total{algorithm,outcome,scope}` | Tỷ lệ accept/reject/error | Reject tăng đột biến sau deploy hoặc mất cân bằng scope |
| `rate_limit_duration_seconds` | Thời gian một lần kiểm tra quota | p95/p99 tăng, Redis gần giới hạn năng lực |
| `rate_limit_retry_after_seconds` | Khoảng chờ được đề xuất khi reject | Spike có thể do lưu lượng abuse hoặc cấu hình ngưỡng |
| `rate_limit_policy_version` | Phiên bản policy đang áp dụng | Nhiều instance dùng cấu hình khác nhau |
| `rate_limit_backend_errors_total` | Lỗi Redis, timeout, MOVED/ASK retry vượt giới hạn | Có nguy cơ áp sai hạn mức hoặc vào fallback |
| `rate_limit_fallback_total{mode}` | Số lần fail-open/fail-closed/local fallback | Redis gặp lỗi nhưng API vẫn chạy khác bình thường |
| `rate_limit_active_keys` | Số principal/scope đang hoạt động, ước tính từ monitoring | Cardinality tăng nhanh, nguy cơ đầy RAM |
| `redis_evicted_keys`, `redis_used_memory_bytes` | Trạng thái bộ nhớ Redis | Eviction làm reset lịch sử limiter |
| `rate_limit_hot_key_alerts` | Key có tần suất đánh giá cao | Một principal/global scope gây tắc nghẽn shard |

Metric labels nên là `algorithm`, `scope` và `outcome` có tập giá trị giới hạn; không dùng user ID, IP, raw API key hay tenant ID quá nhiều loại làm label vì gây cardinality lớn và có thể lộ thông tin.

Cảnh báo cần phân biệt **lưu lượng hợp lệ cao** với **tấn công/abuse**. Tỷ lệ 429 cao có thể là hoạt động của limiter đúng theo chính sách; sự kiện đáng chú ý hơn là Redis error, fail-open kéo dài, downstream quá tải dù limiter có mặt, hoặc sai lệch quota sau failover.

## 12. Kịch bản thiết kế thực tế: API tìm kiếm và OTP

Giả sử một nền tảng Java có:

- `GET /api/search` gọi dịch vụ tìm kiếm, tải cao và có thể chấp nhận một burst nhỏ.
- `POST /api/otp/send` gọi dịch vụ SMS tính phí, cần không quá 5 lần gửi được chấp nhận trong bất kỳ 10 phút nào cho mỗi tài khoản.
- Nhiều Spring Boot instance cùng kết nối Redis Cluster.

### 12.1. Chọn thuật toán

| API | Thuật toán | Chính sách minh họa | Redis key |
|---|---|---|---|
| Search | Token bucket | B = 10, r = 2 token/giây, cost = 1 | `rl:tb:v1:tenant:user:search` |
| OTP send | Sliding-window log | N = 5, W = 600.000 ms | `rl:sw:v1:tenant:account:otp` |

Hai chính sách chỉ minh họa kỹ thuật, phải điều chỉnh theo nhu cầu thật. Với OTP, cần thêm bảo vệ tại gateway/IP, theo thiết bị hoặc hành vi bất thường; chỉ rate limit theo tài khoản có thể bị lợi dụng để gây từ chối dịch vụ cho người khác. Cũng cần quy định rõ **request được nhận** có đồng nghĩa với **SMS đã gửi** hay không. Nếu dịch vụ gửi SMS báo lỗi sau khi đã ghi dấu limiter, hệ thống phải quyết định có hoàn quota hay không; hoàn quota phải có cơ chế chống hoàn lặp và chống abuse.

### 12.2. Dòng thời gian cho token bucket

Giả sử search bucket bắt đầu đầy `B=10`, refill `r=2/s`, mỗi request tốn 1 token:

| Thời điểm | Sự kiện | Token trước quyết định | Kết quả | Token còn |
|---|---|---:|---|---:|
| 12:00:00.000 | 10 request đồng thời, Lua xử lý tuần tự | 10 đến 1 | Cả 10 được nhận | 0 |
| 12:00:00.000 | Request thứ 11 | 0 | Từ chối; chờ ít nhất khoảng 500 ms | 0 |
| 12:00:01.000 | 1 request | 2 | Nhận | 1 |
| 12:00:01.100 | 2 request gần nhau | 1,2 token; request đầu dùng 1 | Nhận request đầu; request sau có thể bị từ chối vì còn 0,2 | 0,2 |
| 12:00:06.000 | Không có request từ 12:00:01.100 đến lúc này | Đã nạp gần đầy (giới hạn B=10) | Có thể nhận burst mới theo balance thực | Tùy số request |

Giữa 12:00:01.000 và 12:00:01.100, bucket nạp thêm 0,2 token: từ 1 lên 1,2, sau request đầu còn 0,2. Dòng trên giả định quyết định theo đúng thứ tự thời gian và không có request khác chen vào.

### 12.3. Dòng thời gian cho sliding window OTP

Năm request OTP được nhận lúc:

~~~text
09:00:00
09:00:02
09:00:10
09:02:00
09:09:59
~~~

Request thứ sáu lúc `09:09:59.500` bị từ chối: còn đủ năm mốc trong cửa sổ 10 phút. Đến `09:10:00.000`, mốc `09:00:00` vừa ra khỏi khoảng `(09:00, 09:10]` nên một request có thể được nhận.

Đây là điểm khác với fixed window: hệ thống không tự cấp lại năm request chỉ vì bước sang phút 09:10.

## 13. Kiểm thử concurrency, boundary và failure

| Ca kiểm thử | Input/kịch bản | Kết quả mong đợi |
|---|---|---|
| SW: dưới ngưỡng | 4 request, N=5/W=10s | Cả 4 được nhận; remaining giảm dần |
| SW: đúng ngưỡng | 5 request trong cùng cửa sổ | Đúng 5 được nhận, request thứ 6 bị từ chối |
| SW: đúng ranh giới | Một request tại t=0, request mới tại t=W | Request t=0 được loại khỏi cửa sổ trước khi đếm |
| SW: request đồng thời | 100 Java threads/instances, N=10 | Không hơn 10 quyết định allowed trên primary còn trạng thái |
| SW: request cùng mili giây | Các attempt ID khác nhau, timestamp trùng | Mỗi request chiếm một member, không bị overwrite |
| SW: attempt ID trùng | Gọi lại cùng marker | Script trả mã trùng, không âm thầm cấp thêm lượt |
| TB: bucket đầy | B=5, r=1/s, gửi 6 request tức thời | Nhận 5, từ chối 1, retry gần 1s |
| TB: refill một phần | B=5, sau 500ms còn 0,5 token | Cost=1 chưa đủ; retry khoảng 500ms |
| TB: idle quá lâu | Không có request trong thời gian ≥ B/r | Bucket tối đa B, không tăng vô hạn |
| TB: weighted cost | B=10, request cost=6 | Sau nhận còn 4; request cost=6 tiếp theo bị từ chối |
| Tranh chấp giữa nhiều JVM | Cùng principal, nhiều replica ứng dụng | Lua quyết định tuần tự, tổng allowed khớp policy |
| Redis eviction hoặc mất key | Xóa trạng thái hạn mức khi đang hoạt động | Kiểm thử chỉ ra rủi ro reset và thực thi fallback/policy |
| Redis failover ngay sau allowed | Primary chết trước khi replica nhận write | Đánh giá khả năng mất marker, độ lệch quota và cảnh báo |
| Redis timeout | Script có thể đã thực thi dù Java chưa nhận response | Xử lý unknown outcome; retry không mặc định có cùng nghĩa |
| Thay đổi policy khi key đang tồn tại | N, W hoặc B, r thay đổi | Chuyển trạng thái theo version hoặc quy tắc đã định |
| 2 region dùng cluster riêng | Một principal gửi đồng thời ở cả hai region | Đo được hạn mức tổng có thể vượt policy toàn cầu nếu không điều phối |
| Đồng hồ node bị chỉnh | TIME nhảy tiến/lùi | Thu thập sai lệch, policy không âm thời gian, cảnh báo |

Với kiểm thử tải, ghi nhận cả **số request thật được nhận**, **số lệnh Redis thành công**, **latency**, **số lần retry**, **tỉ lệ bị từ chối** và **tải downstream**. Một bộ đếm allowed chính xác nhưng latency Redis tăng quá cao vẫn có thể làm toàn hệ thống không đáp ứng SLO.

### 13.1. Kiểm tra trạng thái Redis trên môi trường thử

~~~bash
# Sliding-window log của một principal; xem số member còn lại.
redis-cli -h redis.internal -p 6379 ZCARD rl:sw:v1:tenant-17:user-42:search
redis-cli -h redis.internal -p 6379 ZRANGE rl:sw:v1:tenant-17:user-42:search 0 -1 WITHSCORES

# Token bucket: hai trường balance và timestamp.
redis-cli -h redis.internal -p 6379 HGETALL rl:tb:v1:tenant-17:user-42:checkout

# Cả hai key cần có TTL phù hợp chính sách.
redis-cli -h redis.internal -p 6379 PTTL rl:sw:v1:tenant-17:user-42:search
redis-cli -h redis.internal -p 6379 PTTL rl:tb:v1:tenant-17:user-42:checkout

# Kiểm tra tình trạng bộ nhớ và eviction.
redis-cli -h redis.internal -p 6379 INFO memory
redis-cli -h redis.internal -p 6379 INFO stats
~~~

`PTTL = -2` nghĩa key không tồn tại; `-1` nghĩa key không có thời hạn. Với limiter dùng TTL, `-1` có thể là dấu hiệu code ghi trạng thái thiếu `PEXPIRE`. Các lệnh trên đọc trạng thái tại một thời điểm; không thay thế phép thử end-to-end xuyên nhiều Java instance.

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| `GET`/`INCR`/`EXPIRE` hoặc `ZCARD`/`ZADD` rời rạc, không nguyên tử | Nhiều request song song cùng được nhận vượt ngưỡng | Lua trên một key hoặc cơ chế atomic tương đương |
| Dùng fixed window nhưng tưởng là sliding window | Burst lớn ngay tại ranh giới | Dùng ZSET log hoặc counter trượt với độ lệch được công bố |
| ZSET member chỉ là timestamp | Request cùng mili giây ghi đè nhau | Dùng attempt ID duy nhất |
| Không đặt TTL / đặt TTL quá ngắn | Rò rỉ RAM hoặc reset quota sớm | TTL theo W hoặc thời gian bucket đầy |
| Mọi limiter cùng một Redis key global | Hot key, cổ chai trên một shard | Chọn scope và phân vùng phù hợp, đánh giá hạn mức global riêng |
| Tin dữ liệu rate limit từ replica đọc | Replication lag, trạng thái cũ | Thực hiện quyết định atomic trên primary |
| Tự coi failover không mất quota | Primary có thể mất ghi chưa nhân bản | Thiết kế mức sai lệch chấp nhận và fallback |
| Cho client truyền limit, cost, tenant tùy ý | Bypass chính sách | Xác thực scope; tham số lấy từ server policy |
| Fail-open không giới hạn khi Redis lỗi | Downstream bị quá tải hoặc lớp chống abuse mất tác dụng | Fail-open có giới hạn hoặc fail-closed theo độ nhạy |
| Token bucket capacity rất lớn nhưng refill nhỏ | Burst gây nghẽn backend | Chọn B theo burst thực tế downstream chịu được |
| Kết quả Lua allowed là bằng chứng nghiệp vụ hoàn tất | Retry có thể tạo side effect trùng | Idempotency/transaction độc lập với rate limit |
| Thống kê bằng label user ID/API key | Metrics cardinality và rò rỉ dữ liệu | Label theo policy/scope/outcome có giá trị hữu hạn |

## 15. Bài tập thực hành

Một dịch vụ Java chạy 8 replica dùng Redis Cluster. API `GET /search` cần trung bình không quá 3 request/giây/người dùng và được phép burst 9 request. API `POST /otp/send` không được chấp nhận quá 4 lần trong **bất kỳ 5 phút nào**. Redis có khả năng bị failover và ứng dụng cần phản hồi `429` có thời gian thử lại.

**Yêu cầu:**

1. Chọn thuật toán cho mỗi endpoint, nêu `B`, `r` hoặc `N`, `W` và Redis data type tương ứng.
2. Với search bucket đầy ở t=0, gửi 12 request tức thời. Có bao nhiêu request được nhận? Nếu không có request khác, bao lâu sau request tiếp theo có thể được chấp nhận?
3. Với OTP, bốn yêu cầu được nhận lúc `08:00:00`, `08:00:01`, `08:02:00`, `08:04:59`. Request tiếp theo lúc `08:04:59.500` có được nhận không? Thời điểm sớm nhất để nhận thêm một request là khi nào?
4. Hai API instance cùng nhìn thấy chỉ còn một lượt trong cửa sổ. Vì sao `ZCARD` rồi `ZADD` thành hai lệnh không an toàn? Lua xử lý thế nào?
5. Nếu token-bucket key bị Redis eviction sau khi vừa tiêu hết token, chuyện gì xảy ra? Phải cấu hình vận hành và fallback ra sao cho endpoint nhạy cảm?
6. Giả sử doanh nghiệp bổ sung giới hạn 200 request/phút cho toàn tenant. Nếu kiểm tra quota user và quota tenant ở hai Redis Cluster slot khác nhau, có thể trừ nguyên tử cả hai bằng một script không? Hãy đề xuất cách giải quyết và nêu đánh đổi.

**Gợi ý đáp án:**

- Search dùng token bucket `B=9`, `r=3 token/giây`, `cost=1`; 9 request đầu được nhận, 3 request còn lại bị từ chối; nếu bucket cạn, request tiếp theo đủ một token sau khoảng `1/3 giây`.
- OTP dùng sliding-window log, `N=4`, `W=300.000ms`; request `08:04:59.500` bị từ chối, mốc sớm nhất có thêm một lượt là `08:05:00` khi request `08:00:00` ra khỏi cửa sổ.
- Lua nguyên tử kiểm tra/ghi trạng thái trên một primary; đọc và cập nhật riêng lẻ có race.
- Eviction làm mất số liệu lịch sử hoặc tạo lại bucket đầy; cần memory/persistence policy phù hợp, cảnh báo, và fallback có chủ đích theo rủi ro.
- Hai key ở hai slot không được gộp vào một Redis Cluster Lua script đa key nguyên tử; có thể sắp xếp cùng slot nếu chấp nhận tập trung tải, dùng một điểm điều phối riêng, hoặc chấp nhận tính gần đúng khi kiểm tra phân tầng.

## 16. Những điều cần ghi nhớ

- **Sliding window** giới hạn số request trong mọi khoảng `W` liên tục; có thể lưu log chính xác bằng Redis `Sorted Set` và Lua, đổi lấy bộ nhớ theo số request.
- **Token bucket** cho phép burst đến `B` và nạp lại với tốc độ `r`; dùng Redis `Hash` với số token và timestamp, cập nhật nguyên tử bằng Lua.
- **Một key trên một primary** giúp script không bị race giữa nhiều Java instance. Điều này không tự bảo đảm trạng thái quota không mất khi Redis failover, eviction hoặc khi dùng nhiều region riêng biệt.
- **Rate limit và idempotency giải quyết hai mục tiêu khác nhau**: một bên kiểm soát tần suất tài nguyên, một bên bảo vệ hiệu ứng nghiệp vụ khi retry.
- Chính sách phải định danh rõ principal, scope, cost, TTL, retry, đường fallback và cách đo; xác minh bằng kiểm thử đồng thời, boundary, latency, failover và tải thật.
