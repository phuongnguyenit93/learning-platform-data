# Lưu phiên đăng nhập, giỏ hàng và dữ liệu tạm thời bằng Redis

## 1. Bài toán: dữ liệu sống ngắn nhưng tác động trực tiếp đến người dùng

Giả sử một ứng dụng thương mại điện tử viết bằng Java có ba yêu cầu:

- Người dùng đăng nhập một lần, chuyển qua nhiều instance ứng dụng mà vẫn giữ được phiên. Sau 30 phút không hoạt động, phiên phải hết hạn; người dùng cũng có thể đăng xuất hoặc bị thu hồi quyền truy cập.
- Khách hàng thêm sản phẩm vào giỏ hàng, thay đổi số lượng trên nhiều thiết bị và quay lại sau vài giờ. Giỏ hàng phải phản hồi nhanh nhưng bước thanh toán phải kiểm tra tồn kho và giá chính thức.
- Một số dữ liệu chỉ cần tồn tại trong vài phút: mã xác minh, kết quả tác vụ đang xử lý, giới hạn tần suất hoặc trạng thái tạm của một quy trình nhiều bước.

Redis phù hợp với các mẫu trên nhờ thao tác trên bộ nhớ, các cấu trúc String, Hash, Set, Sorted Set, Streams và khả năng đặt thời gian sống cho **key**. Tuy nhiên, chọn Redis không tự giải quyết những câu hỏi quan trọng: khi key hết TTL thì điều gì xảy ra, ghi đồng thời có mất cập nhật không, Redis khởi động lại có làm người dùng mất giỏ hàng không, hoặc một mã xác minh đã sử dụng có thể bị dùng lần hai không?

Bài này thuộc chương **Mẫu ứng dụng** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Người học sẽ:

1. Chọn cấu trúc key, TTL và chính sách lưu bền cho session, cart và dữ liệu tạm.
2. Thiết kế tạo, đọc, gia hạn, thu hồi session; phân biệt thời hạn không hoạt động với thời hạn tuyệt đối.
3. Thực hiện cập nhật giỏ hàng nguyên tử, kiểm soát số lượng và chống thực thi lặp khi client retry.
4. Thiết kế mã một lần, trạng thái tác vụ và hạn giữ chỗ có xét đến độ tin cậy của TTL.
5. Kiểm tra các tình huống mất Redis, failover, eviction, race condition và bảo mật dữ liệu.

Các ví dụ Redis CLI dùng địa chỉ thử nghiệm `127.0.0.1:6380`; chỉ thực hiện trên instance mà bạn được phép thao tác. Những token, ID và số liệu minh họa không phải thông tin người dùng thật.

## 2. Chọn Redis làm cache hay nơi lưu trạng thái tạm?

Trước khi viết lệnh, cần biết dữ liệu đó có thể được tạo lại hay không.

| Dữ liệu | Vai trò của Redis | Nguồn sự thật và cách khôi phục | Hậu quả khi mất Redis |
| --- | --- | --- | --- |
| Phiên đăng nhập phía server | Kho trạng thái phiên có TTL | Identity provider hoặc database tài khoản là nguồn định danh; người dùng có thể phải đăng nhập lại | Phiên bị mất; tăng số lần đăng nhập |
| Giỏ hàng chưa thanh toán | Kho tạm có thể ghi trực tiếp hoặc cache của cart trong DB | Tùy SLA: DB chứa cart bền vững hoặc chấp nhận mất giỏ tạm | Mất thay đổi giỏ hàng chưa đồng bộ |
| Giữ chỗ hàng tồn kho | Bộ đếm hoặc tín hiệu phụ trợ | Database giao dịch/đơn hàng là nơi quyết định quyền sở hữu thực tế | Có thể bỏ sót hoặc cấp trùng chỗ nếu chỉ dựa Redis |
| Mã xác minh, token thao tác một lần | Kho ngắn hạn, có cơ chế tiêu thụ một lần | Quy trình xác thực và chính sách bảo mật quyết định tính hợp lệ | Mã tạm không sử dụng được, phải phát lại |
| Cache kết quả tính toán | Cache-aside có TTL | Hệ thống tính toán hoặc database gốc | Cache miss, tăng tải tính toán |
| Trạng thái job đang chạy | Tình trạng tiến độ, cập nhật nhanh | Job database/queue bền vững nếu công việc phải hoàn thành | Mất khả năng quan sát hoặc mất job nếu Redis là queue duy nhất |

**Nguyên tắc thiết kế:** dữ liệu có thể tái tạo nên có TTL và chấp nhận cache miss; dữ liệu ảnh hưởng đến tiền, đơn hàng, quyền sở hữu tài sản hoặc hoàn tất tác vụ quan trọng phải có một cơ chế lưu bền và đối soát phù hợp.

Redis hỗ trợ RDB/AOF, replication và Cluster nhưng đây là các cơ chế có ràng buộc riêng về durability và nhất quán. Một lệnh Redis trả `OK` không mặc nhiên chứng minh đã được ghi an toàn trên nhiều máy hoặc có thể phục hồi sau mọi failover.

## 3. Quy ước thiết kế key và thời gian sống

Một thiết kế key dễ hiểu giúp kiểm soát cardinality, TTL và quyền thao tác:

```text
session:<opaque-token-digest>        # phiên đăng nhập
user:{u42}:sessions                 # chỉ mục những phiên của người dùng u42
cart:{u42}:items                    # Hash: sku -> quantity
cart:{u42}:meta                     # Hash: version, updatedAt...
cart:{u42}:op:<request-id>          # kết quả idempotency theo request
otp:<purpose>:<challenge-id>        # mã dùng một lần, lưu dạng digest
job:<job-id>:state                  # Hash hoặc String trạng thái job
rate:{u42}:login:<time-window>      # bộ đếm giới hạn tần suất
```

**Cẩn trọng:** ví dụ `u42` là định danh nội bộ. Không đưa email, số điện thoại, access token, cookie session thô hoặc dữ liệu nhạy cảm vào **tên key**, vì key có thể xuất hiện trong log, metric, snapshot và công cụ hỗ trợ vận hành.

Trong Redis Cluster, `{u42}` là **hash tag**: các key cùng phần trong `{}` được đưa về cùng hash slot, tạo điều kiện cho thao tác nhiều key nguyên tử bằng Lua/transaction khi thực sự cần. Không dùng một tag chung như `{all-users}` vì sẽ dồn toàn bộ tải lên một primary.

TTL được gắn ở **cấp key**; một Hash như `cart:{u42}:items` không mặc nhiên cho mỗi field SKU một TTL độc lập theo mô hình lệnh phổ thông. Nếu từng phần tử cần thời gian sống khác nhau, xem xét key riêng, các lệnh field expiration trên phiên bản Redis hỗ trợ hoặc bảng trạng thái có thời gian hết hạn rõ ràng. Không dựa vào tính năng phiên bản mới khi môi trường chưa xác nhận hỗ trợ.

### Các lệnh TTL quan trọng

| Lệnh | Tác dụng | Lưu ý |
| --- | --- | --- |
| `SET key value EX seconds` | Ghi String kèm TTL | Ghi lại bằng `SET` không chỉ định expiry thường xóa TTL trước đó |
| `EXPIRE key seconds` | Đặt TTL theo giây cho key hiện có | Trả 0 nếu key không tồn tại |
| `PEXPIRE key milliseconds` | Đặt TTL theo mili giây | Hữu ích cho khóa và tác vụ ngắn hạn |
| `TTL key` | Xem số giây còn sống | `-2` là không có key, `-1` là key tồn tại nhưng không có TTL |
| `PTTL key` | Xem thời gian sống theo mili giây | Tương tự `TTL` |
| `GETEX key EX seconds` | Đọc String đồng thời gia hạn TTL (Redis 6.2+) | Chỉ phù hợp khi cố ý dùng sliding TTL và key kiểu String |
| `GETDEL key` | Lấy và xóa String trong một lệnh (Redis 6.2+) | Chỉ nên dùng khi điều kiện tiêu thụ không yêu cầu kiểm tra thêm |
| `EXPIREAT key timestamp` | Hạn tuyệt đối theo Unix timestamp (giây) | Dùng được khi hệ thống quản lý một mốc hết hạn cố định |

Redis chủ động và thụ động xóa key hết hạn; **không có bảo đảm một callback sẽ chạy chính xác tại mili giây TTL chạm 0**. Khi ứng dụng cần thực hiện nghĩa vụ nghiệp vụ lúc một thời hạn tới, cần scheduler/queue/trạng thái bền vững bên ngoài cơ chế expiration.

## 4. Mẫu 1: quản lý phiên đăng nhập phía server

### 4.1. Kiến trúc session store

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant A as Java API (Instance A)
    participant R as Redis session store
    participant B as Java API (Instance B)
    U->>A: POST /login (thông tin đăng nhập)
    A->>A: Xác thực với identity/database
    A->>A: Sinh token ngẫu nhiên mạnh
    A->>R: Tạo session theo digest, đặt TTL
    A-->>U: Set-Cookie: sid=...; HttpOnly; Secure
    U->>B: GET /account, gửi cookie sid
    B->>B: Tính digest từ sid
    B->>R: Tra cứu và kiểm tra session
    R-->>B: userId, expiry, security metadata
    B-->>U: Dữ liệu tài khoản
```

Session lưu phía server giúp thay đổi node ứng dụng mà không cần sticky session ở load balancer; cả hai node có thể tra cứu cùng kho Redis. Token trả về trong cookie là **bí mật xác thực**. Redis nên lưu trạng thái ứng với **digest của token** (ví dụ HMAC-SHA-256 với khóa server riêng) để tránh lộ trực tiếp token qua key.

Trong thiết kế thực tế:

- Sinh session ID từ bộ tạo số ngẫu nhiên mật mã (CSPRNG), có đủ entropy, chẳng hạn 128–256 bit, mã hóa dạng URL-safe.
- Chỉ gửi cookie qua HTTPS với `Secure`, `HttpOnly`, `SameSite` theo luồng đăng nhập; thiết lập `Path` và `Domain` hẹp phù hợp. Nếu luồng cross-site thực sự cần `SameSite=None`, cookie phải `Secure` và có biện pháp chống CSRF phù hợp.
- **Đổi session ID sau khi đăng nhập hoặc nâng quyền** để giảm nguy cơ session fixation; khi đăng xuất/thu hồi thì xóa session phía Redis và xử lý cookie phía client.
- Lưu user ID, thời điểm tạo, thời hạn tuyệt đối, phiên bản xác thực/authorization và metadata tối thiểu. Tránh lưu mật khẩu, access token bên thứ ba, thông tin thẻ hoặc dữ liệu cá nhân không cần thiết.
- Thiết lập Redis ACL/TLS, hạn chế truy cập mạng và quyền đọc/ghi namespace. `HttpOnly` ngăn JavaScript đọc cookie, **không** thay thế biện pháp chống XSS/CSRF.

### 4.2. Hai loại thời hạn: idle và absolute

Giả sử chính sách yêu cầu:

- **Idle timeout:** 30 phút kể từ hoạt động hợp lệ gần nhất.
- **Absolute timeout:** tối đa 8 giờ từ lúc xác thực, kể cả người dùng hoạt động liên tục.

Chỉ chạy `GETEX sid EX 1800` cho mỗi request sẽ gia hạn **vô hạn** nếu người dùng tiếp tục hoạt động. Phải chặn gia hạn vượt mốc tuyệt đối.

Đặt:

\[
T_{\mathrm{expires}}=\min(T_{\mathrm{lastActivity}}+T_{\mathrm{idle}},\ T_{\mathrm{created}}+T_{\mathrm{absolute}}).
\]

Vì nhiều instance có thể xử lý request đồng thời, tính toán TTL và đọc session nên thực hiện theo giao thức nhất quán. Một cách là Lua trên **một key session**, dùng đồng hồ Redis để kiểm tra absolute expiration rồi mới cập nhật thời hạn.

```lua
-- Script ví dụ: đọc + gia hạn session Hash trên cùng Redis node.
-- KEYS[1]: key session đã được tính từ digest token
-- ARGV[1]: idle timeout (giây), ví dụ 1800
-- Session chứa field absoluteExp là Unix timestamp (giây).
local key = KEYS[1]
if redis.call("EXISTS", key) == 0 then
    return {}  -- Không có session
end

local absoluteExp = tonumber(redis.call("HGET", key, "absoluteExp"))
local idleSeconds = tonumber(ARGV[1])
if not absoluteExp or not idleSeconds or idleSeconds <= 0 then
    return redis.error_reply("invalid session metadata")
end

local now = tonumber(redis.call("TIME")[1])
if now >= absoluteExp then
    redis.call("DEL", key)
    return {}
end

local expiresAt = math.min(now + idleSeconds, absoluteExp)
redis.call("EXPIREAT", key, expiresAt)
return redis.call("HGETALL", key)
```

Script trên dùng **Hash** nhỏ, không phải một session chứa hàng nghìn thuộc tính. Nó cho thấy cách đóng ranh giới TTL trên Redis; ở tầng Java vẫn phải kiểm tra phiên đăng nhập có bị thu hồi, user có bị khóa, quyền đã bị thay đổi và phiên bản dữ liệu auth còn hợp lệ hay không.

**Cẩn trọng về tạo phiên:** khi viết nhiều field bằng `HSET` và đặt TTL bằng `EXPIRE`, hai lệnh độc lập có một khoảng mà session chưa có TTL. Trong production, dùng Lua hoặc `MULTI`/`EXEC` (trong phạm vi cùng instance/slot) để tạo Hash và đặt expiry như một thao tác nhất quán. Nếu thao tác tạo session thất bại, không phát cookie coi như đăng nhập hoàn tất.

### 4.3. Thử thao tác đơn giản trên một Redis kiểm thử

```bash
# Dữ liệu minh họa, không dùng token thật; instance kiểm thử cổng 6380.
redis-cli -p 6380 SET session:demo42 '{"userId":"u42","role":"buyer"}' EX 1800 NX
redis-cli -p 6380 GET session:demo42
redis-cli -p 6380 TTL session:demo42

# GETEX gia hạn idle timeout cho String trên Redis 6.2+.
# Khi dùng thực tế vẫn phải chặn absolute timeout.
redis-cli -p 6380 GETEX session:demo42 EX 1800

# Đăng xuất hoặc thu hồi phiên:
redis-cli -p 6380 DEL session:demo42
redis-cli -p 6380 TTL session:demo42
```

`SET ... NX` chống ghi đè một key session đã tồn tại; không nên đặt niềm tin vào `NX` thay cho việc sinh token đủ ngẫu nhiên. Ở production nên dùng digest từ token và thao tác với key tương ứng.

### 4.4. Một tài khoản đăng nhập trên nhiều thiết bị

Để quản lý nhiều phiên, có thể lưu:

```text
session:<digest-A>       -> Hash session của thiết bị A
session:<digest-B>       -> Hash session của thiết bị B
user:{u42}:sessions     -> Set/ZSet các session ID hoặc digest
```

Chỉ mục `user:{u42}:sessions` cho phép hiển thị danh sách thiết bị hoặc thu hồi phiên theo người dùng. Tuy nhiên, key session có thể tự hết TTL mà phần tử trong Set/ZSet **không tự biến mất**; cần quy trình dọn chỉ mục, loại bỏ mục không còn tồn tại khi đọc hoặc dùng metadata session với thời hạn để quét dọn.

**Redis Cluster:** `session:<digest>` và `user:{u42}:sessions` có thể thuộc **khác slot**; đừng viết Lua hay `MULTI` giả định cập nhật cả hai key nguyên tử trừ khi đã thiết kế hash tag phù hợp. Nếu cần thu hồi toàn bộ phiên nhanh, một cách khác là lưu `userAuthVersion` ở nguồn tin cậy: khi đổi mật khẩu hoặc khóa tài khoản, tăng version và từ chối session cũ. Cơ chế này phải có chính sách làm mới/đọc version phù hợp; không mặc nhiên bảo đảm thu hồi tức thì nếu phiên bản quyền vẫn được cache cũ.

### 4.5. Lựa chọn Java/Spring

Với ứng dụng Spring, **Spring Session Data Redis** là một lựa chọn để sử dụng Redis làm backend cho session, tránh tự triển khai mọi cơ chế cookie, save/load và expiry. Nếu tự xây session store để hỗ trợ yêu cầu bảo mật hoặc dữ liệu đặc thù, phải kiểm thử ít nhất:

- Session ID được xoay khi xác thực; cookie và Redis được cấu hình thời hạn nhất quán.
- Thay đổi thuộc tính session từ các request song song có được xử lý đúng hay không.
- Logout, revoke, cập nhật quyền hoặc reset password có hiệu lực theo thời gian kỳ vọng.
- Redis restart/failover có thể làm mất session; luồng re-authentication không gây lỗi khó hiểu.
- Không xuất token session vào log HTTP, tracing hoặc Redis key scan.

Với authentication dựa trên JWT hoàn toàn stateless, Redis không nhất thiết là session store; chỉ dùng Redis làm blacklist/revocation store nếu chính sách yêu cầu. Khi đó phải gắn thời hạn bản ghi thu hồi ít nhất đến lúc token hết hiệu lực và hiểu giới hạn của việc mất dữ liệu Redis.

## 5. Mẫu 2: giỏ hàng trong Redis

### 5.1. Chọn mô hình dữ liệu

Giỏ hàng có đặc điểm: nhiều lần đọc, thay đổi một SKU tại một thời điểm, một số giỏ không được quay lại và cần thời hạn tự hết hạn. Hash phù hợp với biểu diễn số lượng theo SKU:

```text
cart:{u42}:items  (Hash)
  sku-1001 => "2"
  sku-1008 => "1"

cart:{u42}:meta   (Hash, nếu cần)
  currency  => "VND"
  updatedAt => "..."
  version   => "17"
```

**Không lưu giá thanh toán cuối cùng như nguồn sự thật trong cart.** Giá, khuyến mãi, tồn kho, quyền mua và phí vận chuyển cần được tính lại từ hệ thống có thẩm quyền khi checkout. Có thể lưu giá hiển thị để giảm tải nhưng phải coi đó là bản gợi ý đã có thời điểm chụp.

Các lựa chọn:

| Kiểu lưu | Ưu điểm | Hạn chế |
| --- | --- | --- |
| String JSON cả giỏ | Dễ truyền/serialize; một `GET` | Hai client cùng sửa rồi `SET` dễ ghi đè; mỗi thay đổi ghi lại cả giỏ |
| Hash `sku → quantity` | Dễ thao tác một mục; `HINCRBY` nguyên tử | TTL gắn ở key; metadata phức tạp có thể cần key khác |
| DB cart + Redis cache | Độ bền và truy xuất nhiều thiết bị tốt hơn | Cần invalidation, đối soát và quản lý consistency |
| Redis là kho giỏ tạm duy nhất | Đọc/ghi nhanh, tự hết hạn | Giỏ có thể mất do eviction, crash hoặc failover nếu không có cam kết lưu bền phù hợp |

Nếu SLA cho phép mất giỏ tạm, Redis có thể là nơi lưu trạng thái trước checkout. Nếu giỏ phải sống qua nhiều ngày, dùng được sau sự cố hạ tầng và đồng bộ với nhiều thiết bị, cần cân nhắc lưu cart bền vững trong DB và dùng Redis như cache/working set.

### 5.2. Lệnh cơ bản và vấn đề đồng thời

```bash
# Chạy trên Redis kiểm thử cổng 6380.
redis-cli -p 6380 HSET 'cart:{u42}:items' sku-1001 2 sku-1008 1
redis-cli -p 6380 EXPIRE 'cart:{u42}:items' 604800
redis-cli -p 6380 HGETALL 'cart:{u42}:items'

# Tăng số lượng SKU bằng lệnh nguyên tử.
redis-cli -p 6380 HINCRBY 'cart:{u42}:items' sku-1001 1
redis-cli -p 6380 HGET 'cart:{u42}:items' sku-1001
redis-cli -p 6380 TTL 'cart:{u42}:items'
```

`HINCRBY` nguyên tử đối với một field, tránh lỗi **lost update** nếu hai request cùng làm `HGET → tính +1 → HSET`. Tuy nhiên, không tự giải quyết:

- Số lượng âm hoặc vượt giới hạn sản phẩm.
- Client retry khi lần tăng trước đã thành công nhưng response bị timeout.
- Quy tắc làm mới TTL của giỏ (ví dụ mỗi thao tác hợp lệ kéo dài thêm 7 ngày).
- Tranh chấp giữa cập nhật giỏ và checkout đang tạo đơn.

Đừng viết chuỗi `HGET`, kiểm tra điều kiện và `HSET` ở hai request không có giao thức nguyên tử.

### 5.3. Lua: cập nhật số lượng và TTL một cách nguyên tử

Script sau giữ một Hash giỏ hàng, giới hạn `0 ≤ quantity ≤ maxQty`, gia hạn TTL trên thay đổi hợp lệ. Bởi script chạy nguyên tử trên **một Redis instance/slot**, các request đồng thời không thể xen ngang giữa kiểm tra và ghi.

```lua
-- KEYS[1] = cart:{u42}:items
-- ARGV[1] = SKU
-- ARGV[2] = delta (+1 / -1 ...)
-- ARGV[3] = maxQty cho SKU
-- ARGV[4] = TTL giỏ, giây
local sku = ARGV[1]
local delta = tonumber(ARGV[2])
local maxQty = tonumber(ARGV[3])
local ttl = tonumber(ARGV[4])

if not delta or delta == 0 or not maxQty or maxQty < 0
   or not ttl or ttl <= 0 then
    return redis.error_reply("invalid arguments")
end

local current = tonumber(redis.call("HGET", KEYS[1], sku) or "0")
local nextQty = current + delta
if nextQty < 0 or nextQty > maxQty then
    return redis.error_reply("quantity out of range")
end

if nextQty == 0 then
    redis.call("HDEL", KEYS[1], sku)
else
    redis.call("HSET", KEYS[1], sku, nextQty)
end

if redis.call("EXISTS", KEYS[1]) == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
return nextQty
```

**Giới hạn:** script trên **chưa chống xử lý lặp do retry**. Nếu client gửi `+1`, Redis đã xử lý rồi nhưng network timeout khiến client gửi lại `+1`, kết quả tăng **hai lần**. Để bảo đảm một thao tác nghiệp vụ không bị thực thi trùng, cần thêm **idempotency key**.

### 5.4. Idempotency key cho thao tác thêm/bớt giỏ

Mỗi yêu cầu thay đổi giỏ mang một `requestId` duy nhất do client/server tạo. Server xác thực requestId thuộc user và payload, rồi trong một thao tác nguyên tử:

1. Kiểm tra đã xử lý `requestId` chưa.
2. Nếu đã xử lý, trả kết quả cũ.
3. Nếu chưa, áp dụng thay đổi, lưu kết quả theo requestId với TTL dài hơn khoảng retry có thể xảy ra.

```lua
-- KEYS[1] = cart:{u42}:items
-- KEYS[2] = cart:{u42}:op:req-9837
-- ARGV[1] = sku; [2] = delta; [3] = maxQty
-- ARGV[4] = cartTTLSeconds; [5] = requestTTLSeconds
local cachedResult = redis.call("GET", KEYS[2])
if cachedResult then
    return tonumber(cachedResult)
end

local delta = tonumber(ARGV[2])
local maxQty = tonumber(ARGV[3])
local cartTTL = tonumber(ARGV[4])
local requestTTL = tonumber(ARGV[5])
if not delta or delta == 0 or not maxQty or maxQty < 0
   or not cartTTL or cartTTL <= 0
   or not requestTTL or requestTTL <= 0 then
    return redis.error_reply("invalid arguments")
end

local current = tonumber(redis.call("HGET", KEYS[1], ARGV[1]) or "0")
local nextQty = current + delta
if nextQty < 0 or nextQty > maxQty then
    return redis.error_reply("quantity out of range")
end

if nextQty == 0 then
    redis.call("HDEL", KEYS[1], ARGV[1])
else
    redis.call("HSET", KEYS[1], ARGV[1], nextQty)
end

if redis.call("EXISTS", KEYS[1]) == 1 then
    redis.call("EXPIRE", KEYS[1], cartTTL)
end
redis.call("SET", KEYS[2], tostring(nextQty), "EX", requestTTL)
return nextQty
```

Hai key dùng chung hash tag `{u42}` để script hoạt động trong Redis Cluster. `requestTTLSeconds` phải phản ánh **cửa sổ mà client còn có thể retry**, không chỉ TTL giỏ. `requestId` phải gắn với **nội dung thao tác**: cùng ID mà payload khác cần bị từ chối; bản minh họa trả số lượng và chưa lưu fingerprint payload. Nếu yêu cầu có cam kết chống lặp bền vững qua mất Redis, phải đưa idempotency key xuống DB/transaction tạo đơn.

### 5.5. Tránh cập nhật sai khi nhiều thiết bị dùng cùng giỏ

Ví dụ thiết bị A đọc cart version 5, thiết bị B đổi số lượng thành version 6, rồi A gửi toàn bộ JSON giỏ từ version 5. Nếu server `SET` lại cả giỏ không kiểm tra version, cập nhật của B bị mất.

Các cách giải quyết theo yêu cầu:

- **Lệnh theo SKU** như `HINCRBY` hoặc script cho phép thao tác hạt nhỏ và không phải ghi đè cả giỏ.
- **Optimistic concurrency**: version giỏ tăng khi thay đổi; update toàn giỏ chỉ được chấp nhận nếu `expectedVersion == currentVersion`. Có thể dùng Lua cho một key hoặc `WATCH`/`MULTI` trong cùng Redis node/slot.
- **Định nghĩa quy tắc hợp nhất**: thay đổi số lượng trên hai thiết bị theo kiểu cộng, kiểu đặt giá trị cuối, hay dựa vào dấu thời gian nghiệp vụ? Mỗi cách mang ý nghĩa khác nhau; không mặc nhiên lấy request đến cuối làm đúng.

Nếu thao tác phải cập nhật đồng thời `cart:{u42}:items` và `cart:{u42}:meta`, dùng Lua hoặc `MULTI`/`EXEC` trên các key cùng slot; tránh lưu version trong một key xa slot rồi kỳ vọng transaction toàn Cluster.

## 6. Giỏ hàng và checkout: ranh giới giữa trạng thái tạm và giao dịch thật

Giỏ hàng không tương đương đơn hàng. Khi người dùng bấm **Thanh toán**, server cần:

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant A as Checkout API
    participant R as Redis Cart
    participant D as Database giao dịch
    participant P as Payment / Inventory
    U->>A: POST /checkout + idempotencyKey
    A->>R: Đọc cart hiện tại
    R-->>A: Danh sách SKU/số lượng
    A->>D: Xác thực SKU, giá, promo, tồn kho
    A->>D: Transaction tạo order + khóa/ghi inventory phù hợp
    D-->>A: Order được commit với orderId
    A->>P: Thanh toán theo trạng thái giao dịch
    A->>R: Xóa/đánh dấu cart tương ứng sau khi có điểm commit
    A-->>U: Kết quả theo trạng thái order đã lưu
```

Sơ đồ minh họa **các trách nhiệm**, không phải một transaction nguyên tử trải qua DB, Redis và nhà cung cấp thanh toán. Luồng thật phải thiết kế state machine/saga và idempotency của payment API; thanh toán có thể được xác nhận trước/sau các bước khác tùy hợp đồng nghiệp vụ.

Cần đáp ứng:

1. **Giá và tồn kho:** đọc lại nguồn có thẩm quyền, không lấy giá tĩnh trong giỏ làm giá chốt.
2. **Idempotency:** cùng yêu cầu checkout được xử lý lại phải tham chiếu cùng order/payment attempt trong DB, không sinh hai đơn khi client retry.
3. **Snapshot giỏ:** cart đang sửa trên thiết bị khác cần được snapshot/version tại mốc checkout, hoặc tạm khóa chỉnh sửa có giao thức rõ ràng. Lock Redis TTL **không** thay thế transaction kiểm tra tồn kho trong DB.
4. **Dọn giỏ:** chỉ xóa/sửa giỏ khi đạt trạng thái được quyết định; nếu checkout thất bại, có thể cần giữ giỏ. Việc xóa giỏ nên có bảo vệ version để không vô tình xóa thay đổi mới do thiết bị khác vừa thêm.
5. **Chuyển từ guest sang user:** phải định nghĩa merge giỏ và TTL; không nối hai giỏ với quy tắc “gộp số lượng” một cách mù quáng khi đã có giới hạn SKU.

Nếu một giỏ chưa checkout phải được khôi phục sau Redis outage, lưu một bản bền vững ở DB hoặc có cơ chế snapshot/đồng bộ đã được kiểm chứng; RDB/AOF thuần Redis vẫn có cửa sổ mất dữ liệu tùy cấu hình.

## 7. Mẫu 3: dữ liệu tạm thời với TTL

### 7.1. Mã xác minh hoặc token dùng một lần

Một luồng đặt lại mật khẩu gửi link chứa một **token ngẫu nhiên**. Server không lưu token thô trong Redis; thay vào đó:

1. Sinh token bằng CSPRNG, gắn với user và mục đích sử dụng.
2. Tạo digest của token cùng ngữ cảnh bằng HMAC hoặc cơ chế phù hợp, lưu digest dưới key challenge có TTL ngắn.
3. Khi người dùng gửi token, tính digest rồi so sánh.
4. Chỉ khi digest khớp mới **tiêu thụ** challenge; trong cùng giao thức cần chống hai request thành công đồng thời.
5. Chặn đoán token bằng rate limit, giới hạn số lần thử và ghi nhận audit ở nơi phù hợp.

```mermaid
sequenceDiagram
    autonumber
    participant C as Người dùng
    participant S as Service
    participant R as Redis
    C->>S: Yêu cầu reset
    S->>S: Sinh random token + digest
    S->>R: SET otp:reset:challenge digest EX 300 NX
    S-->>C: Link chứa token (qua kênh riêng)
    C->>S: Xác nhận token
    S->>S: Tính digest và kiểm tra điều kiện
    S->>R: Lua: compare digest, DEL nếu khớp
    R-->>S: Đã tiêu thụ / sai / hết hạn
    S->>S: Thực hiện thao tác reset theo transaction phù hợp
```

Lệnh `GETDEL` đọc và xóa String nguyên tử nhưng **nếu lấy rồi so sánh sai trong Java**, người dùng gửi token sai có thể tiêu thụ challenge của người khác. Khi cần **so sánh có điều kiện rồi mới xóa**, dùng Lua:

```lua
-- KEYS[1]: key challenge
-- ARGV[1]: digest do application tính từ token được gửi
local stored = redis.call("GET", KEYS[1])
if not stored then
    return 0  -- Không tồn tại hoặc đã hết TTL
end
if stored ~= ARGV[1] then
    return 0  -- Sai, không tự xóa challenge
end
redis.call("DEL", KEYS[1])
return 1
```

Ở đây so sánh chuỗi bên Redis không được khẳng định là **constant-time**. Trong hệ thống đòi hỏi chống phân tích thời gian, thiết kế cách kiểm tra bằng phép so sánh hằng thời gian tại tầng bảo mật và dùng trạng thái tiêu thụ nguyên tử phù hợp. Với OTP ngắn như sáu chữ số, **bắt buộc giới hạn số lần thử**, vì entropy OTP thấp hơn token ngẫu nhiên dài. Thao tác reset mật khẩu ở DB phải có kiểm tra riêng; Redis và DB không tự nằm trong cùng một transaction. Nếu challenge đã tiêu thụ nhưng transaction DB thất bại, quy trình cần cho người dùng phát lại challenge hoặc cơ chế phục hồi phù hợp.

### 7.2. Lưu tiến độ một tác vụ nền

Ví dụ worker xử lý nhập dữ liệu, Redis lưu trạng thái phục vụ polling:

```bash
# Dữ liệu thử tại cổng 6380.
redis-cli -p 6380 HSET job:demo-58:state status running percent 15
redis-cli -p 6380 EXPIRE job:demo-58:state 3600
redis-cli -p 6380 HSET job:demo-58:state percent 50
redis-cli -p 6380 HGETALL job:demo-58:state
redis-cli -p 6380 TTL job:demo-58:state
```

Mỗi lần đổi trạng thái chỉ bằng `HSET`, TTL của key hiện hữu vẫn giữ nguyên trong điều kiện thông thường; không nên giả định `HSET` tự gia hạn thời gian sống. Nếu muốn key tồn tại **60 phút sau khi hoàn tất**, phải đặt lại TTL tại mốc hoàn tất. Nếu muốn job không kéo dài vô hạn, cần thêm absolute deadline.

Job quan trọng phải tồn tại ở queue hoặc DB bền vững. Key Redis chỉ đại diện **ảnh chiếu tiến độ**. Khi trạng thái tạm hết hạn, API có thể trả “không còn dữ liệu tiến độ” và tra trạng thái cuối từ DB. **Không lấy sự kiện key hết hạn làm tín hiệu chắc chắn rằng job đã kết thúc.**

Với Redis Streams, có thể dùng `XADD`, `XREADGROUP`, `XACK` cho hàng đợi worker; nhưng phải thiết kế persistence, retention, consumer recovery, pending messages và idempotency. Một Stream chỉ dùng trên node Redis không bền vững có thể mất dữ liệu và không phù hợp cho job không được phép mất.

### 7.3. Giới hạn tần suất đăng nhập hoặc gửi OTP

Giới hạn đơn giản: tối đa 5 lần thử trong cửa sổ cố định 60 giây. Tránh `INCR` và `EXPIRE` ở hai thao tác mà request có thể dừng giữa chừng, khiến key không có TTL.

```lua
-- KEYS[1] = rate:{u42}:login:<window-id>
-- ARGV[1] = ttlSeconds còn lại của cửa sổ cố định
local ttlSeconds = tonumber(ARGV[1])
if not ttlSeconds or ttlSeconds <= 0 then
    return redis.error_reply("invalid TTL")
end
local attempts = redis.call("INCR", KEYS[1])
if attempts == 1 then
    redis.call("EXPIRE", KEYS[1], ttlSeconds)
end
return attempts
```

Application từ chối khi `attempts > 5`. Cần tính `window-id` và TTL đến **ranh giới cửa sổ** nhất quán giữa các instance. Cửa sổ cố định có thể bị burst ở biên (5 lần cuối cửa sổ trước + 5 lần đầu cửa sổ sau), nên khi yêu cầu chính xác hơn, dùng sliding window hoặc token bucket với script nguyên tử và đo tài nguyên. Redis bị sự cố sẽ làm mất bộ đếm; chọn **fail-open hay fail-closed** theo nguy cơ bảo mật và tính sẵn sàng, ghi rõ hành vi này trong runbook.

### 7.4. Giữ chỗ tạm thời và lease

Một hệ thống đặt lịch có thể giữ tạm một slot:

```bash
redis-cli -p 6380 SET slot:demo-2026-11-29T11:00 hold-req-42 NX EX 120
redis-cli -p 6380 TTL slot:demo-2026-11-29T11:00
```

`SET ... NX EX` tạo lease theo một key, hữu ích để ngăn thao tác trùng trong khoảng thời gian ngắn. **Đây không phải bằng chứng một chỗ đã được đặt bán thành công.** Trong failover có thể mất lease do replication bất đồng bộ; tiến trình giữ lease có thể bị dừng lâu hơn TTL rồi vẫn tiếp tục ghi. Để bảo vệ tồn kho/chỗ ngồi thực tế, dùng transaction DB và constraint kiểm tra số lượng, hoặc fencing token tăng đơn điệu được xác minh ở nguồn ghi. Các hệ thống thanh toán và booking không nên chỉ dựa vào lock Redis để bảo đảm không bán trùng.

## 8. Luồng Java: chỗ nào cần atomicity?

### 8.1. Phân biệt thao tác đơn lệnh và nhiều bước

| Yêu cầu | Thiết kế thường phù hợp | Lý do |
| --- | --- | --- |
| Tạo String tạm có TTL | `SET key value EX` | Giá trị + thời hạn trong một lệnh |
| Tăng số lượng SKU | `HINCRBY` | Một field được tăng nguyên tử |
| Giới hạn số lượng + TTL + idempotency | Lua/Redis Function trong cùng slot | Cần kiểm tra và ghi nhiều điều kiện nguyên tử |
| Session Hash có idle/absolute expiry | Lua hoặc transaction, theo chính sách | Không để lộ session không TTL hoặc gia hạn quá absolute |
| Tiêu thụ OTP nếu khớp | Lua conditional delete hoặc mô hình token đơn dụng phù hợp | Tránh hai request dùng lại hoặc sai token xóa challenge |
| Checkout và trừ kho | Transaction DB + idempotency ở nguồn | Redis không thể giao dịch nguyên tử với DB |
| Đổi trạng thái job có kiểm soát | Lua CAS/version hoặc DB state machine | Không cho worker cũ ghi đè trạng thái mới |

Trong Java với Lettuce/Jedis hoặc Spring Data Redis, các lệnh thường là network round-trip. Bảo đảm nguyên tử **không đến từ việc gọi hai lệnh liên tiếp trong cùng một method**. Nếu dùng Spring Data Redis, có thể gọi script đã chuẩn bị sẵn:

```java
// Ví dụ minh họa về cách gọi Lua bằng Spring Data Redis.
// cartChangeScript được cấu hình RedisScript<Long>
// chứa nội dung script số lượng/idempotency ở phần 5.4.
public long changeQuantity(
        String userId,
        String requestId,
        String sku,
        int delta,
        int maxQty) {

    String cartKey = "cart:{" + userId + "}:items";
    String requestKey = "cart:{" + userId + "}:op:" + requestId;
    Long result = stringRedisTemplate.execute(
        cartChangeScript,
        List.of(cartKey, requestKey),
        sku,
        Integer.toString(delta),
        Integer.toString(maxQty),
        "604800",  // TTL giỏ: 7 ngày
        "86400"    // TTL idempotency: 1 ngày
    );
    if (result == null) {
        throw new IllegalStateException("Redis script returned null");
    }
    return result;
}
```

Ví dụ giả định phía server đã xác thực `userId`, giới hạn độ dài `sku`/`requestId`, kiểm tra quyền cập nhật cart và xác nhận các key thuộc slot hợp lệ. Trước khi dùng production cần chọn codec/script serializer thích hợp, thiết lập timeout, metric và handling của Redis connection/client. Không tin trực tiếp `userId` hoặc `cartKey` do client tự chọn.

### 8.2. Retry và kết quả không chắc chắn

Khi Redis timeout, client thường **không biết lệnh đã được áp dụng hay chưa**. Điều này quan trọng với:

```text
INCR counter
HINCRBY cart sku 1
XADD jobs ...
```

Retry nguyên lệnh không có idempotency có thể áp dụng hai lần. Trong khi đó các thao tác như `DEL key` hoặc đặt một giá trị tuyệt đối `SET key value` có khả năng retry an toàn hơn về hiệu ứng cuối, miễn điều kiện nghiệp vụ và version vẫn phù hợp. Đừng áp dụng một retry policy chung cho mọi lệnh.

Trong Java, đo riêng timeout ở client, pool wait, network RTT và Redis execution; reconnect sau failover không bảo đảm lệnh ghi trước timeout chưa thành công. Với checkout, idempotency phải tồn tại trong nguồn có độ bền tương ứng với giao dịch nghiệp vụ.

## 9. Mất key do TTL, eviction và failover: ba hiện tượng khác nhau

**Hết TTL** là hành vi có chủ đích: khi key hết hạn, lần đọc tiếp theo coi như không tồn tại. **Eviction** xảy ra khi Redis đạt `maxmemory` theo eviction policy. **Failover/restart** có thể mất key hoặc đưa trạng thái về mốc cũ tùy persistence và replication.

| Hiện tượng | Ví dụ | Điều cần bảo đảm |
| --- | --- | --- |
| Session hết idle timeout | Người dùng không hoạt động 30 phút | Yêu cầu đăng nhập lại; không chấp nhận session quá hạn |
| Giỏ hàng hết TTL | Khách quay lại sau nhiều ngày | Thông báo rõ giỏ hết hạn; không tạo đơn từ dữ liệu thiếu |
| `allkeys-lru` evict session/cart | RAM áp lực | Chỉ dùng nếu chấp nhận tác động mất dữ liệu; cân nhắc tách cache với session/cart |
| Redis restart, chỉ có RDB định kỳ | Session/cart mới chưa nằm trong snapshot | Sẵn sàng cho việc mất phiên/giỏ; đánh giá RPO |
| AOF/replica không phản ánh lệnh mới nhất | Failover sát thời điểm cập nhật | Không suy ra lệnh đã ACK là luôn bền vững |
| Keyspace notification bị bỏ lỡ | Worker không nghe được lúc key hết hạn | Không dùng notification làm cơ chế duy nhất để bù tồn kho hoặc hoàn tất tác vụ |

### Chọn `maxmemory-policy` theo loại dữ liệu

- Với **cache có thể tái tạo**, `allkeys-lru`/`allkeys-lfu` có thể hữu ích khi bộ nhớ đầy; ứng dụng phải chấp nhận miss và tránh stampede.
- Với **session và cart cần giữ đến TTL**, chính sách `noeviction` có thể phù hợp hơn để tránh Redis tùy ý xóa key trước hạn. Khi đầy RAM, những lệnh ghi cần cấp phát bộ nhớ có thể trả lỗi; phải có monitor và phương án mở rộng.
- Khi dùng chính sách `volatile-*`, chỉ key có expiry mới là ứng viên eviction. **Có TTL không đồng nghĩa sẽ được giữ đến đúng hạn**, nếu policy cho phép evict sớm.

Nên phân tách instance/cluster theo **mức chấp nhận mất dữ liệu**: cache sản phẩm có thể evict, trong khi session/giỏ quan trọng có chính sách khác. `maxmemory` không phải giới hạn RAM vật lý tuyệt đối; tính thêm buffer, fragmentation, COW, persistence và RSS khi định cấu hình pod/container.

### Persistence và RPO/RTO cho session/cart

Nếu giỏ hàng chỉ là tiện ích có thể mất, có thể chọn persistence nhẹ tùy SLA. Nếu mất giỏ làm ảnh hưởng doanh thu hoặc trải nghiệm đáng kể, cần đánh giá AOF, backup, replica, storage và cả khả năng lưu bền cart ở DB. Bật AOF không làm Redis tự trở thành cơ sở dữ liệu transaction mạnh giữa nhiều hệ thống.

Khi Redis gặp sự cố:

- Session có thể bị vô hiệu → thông báo người dùng đăng nhập lại.
- Cart lưu tạm có thể phải được dựng từ bản copy bền vững → xử lý trùng/thiếu item theo version.
- OTP/lease không còn → phát lại challenge hoặc yêu cầu bắt đầu lại luồng; tránh coi việc mất key là thao tác thành công.
- Job quan trọng → đọc trạng thái/queue bền vững và chạy recovery thay vì suy từ việc key Redis đã mất.

## 10. Bảo mật và riêng tư

Redis không nên được phơi bày trực tiếp ra Internet để client di động/web thao tác với session hoặc giỏ hàng. Ứng dụng backend xác thực người dùng, tính khóa Redis và giới hạn các lệnh cho phép.

| Rủi ro | Biện pháp |
| --- | --- |
| Đoán hoặc đánh cắp session ID | Token entropy cao, TLS, cookie Secure/HttpOnly/SameSite, xoay session ID khi đăng nhập |
| Session fixation và sử dụng token cũ | Cấp ID mới sau xác thực/nâng quyền, thu hồi session cũ |
| Thay đổi `userId`/`cartId` để xem giỏ người khác | Lấy user ID từ authentication context, xác thực sở hữu; không lấy trực tiếp key Redis từ request |
| Lộ thông tin qua key hoặc log | Dùng định danh nội bộ/digest; không log token/cookie/mã OTP |
| OTP brute force | Rate limit theo tài khoản/IP/challenge, thời hạn ngắn, giới hạn số lần thử, audit |
| Redis bị truy cập trái phép | ACL tối thiểu, TLS khi truyền, private network, quyền đọc/ghi theo ứng dụng, kiểm tra backup |
| Phục hồi backup chứa session còn hiệu lực | Giới hạn quyền truy cập/mã hóa backup, đánh giá việc thu hồi hoặc rotate session secrets sau incident |
| Cache chứa dữ liệu cá nhân quá lâu | TTL có cơ sở nghiệp vụ, hạn chế field, chính sách xóa/giữ dữ liệu phù hợp |

Đối với quyền truy cập nhạy cảm, quyền cấp ở đầu phiên có thể bị thay đổi trước khi phiên hết hạn. Có thể lưu `authVersion` hoặc thời điểm cập nhật chính sách để tái xác minh; nếu cần thu hồi quyền tức thì, thiết kế kiểm tra tại nguồn hoặc có giao thức phát sự kiện thu hồi đáng tin cậy.

## 11. Vận hành và giám sát

Những chỉ số nên giám sát cùng nhau:

| Nhóm | Chỉ số/quan sát | Ý nghĩa |
| --- | --- | --- |
| Số key và TTL | Cardinality theo namespace, mẫu `TTL`/`PTTL`, key không có expiry | Phát hiện memory leak và TTL bị xóa vô ý |
| Bộ nhớ | `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict`, fragmentation | Xác định áp lực dữ liệu và chi phí ngoài dataset |
| Cache | `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys` | Tách expiration bình thường khỏi eviction do thiếu RAM |
| Kết nối/độ trễ | `connected_clients`, `rejected_connections`, p95/p99 client, timeout, SLOWLOG | Phát hiện bottleneck client/Redis/network |
| Session | Số session được tạo, gia hạn, hết hạn, bị thu hồi, xác thực thất bại | Đối chiếu chính sách đăng nhập và sự cố |
| Cart | Số giỏ, kích cỡ/giỏ, request idempotency bị retry, checkout conflict | Tìm hot user và lỗi cập nhật đồng thời |
| Dữ liệu tạm | OTP fail rate, rate limit rejects, job không tiến triển, challenge hết hạn | Theo dõi rủi ro nghiệp vụ và abuse |
| Độ bền | `INFO persistence`, replica lag, last backup restore test | Đánh giá khả năng phục hồi |

Lệnh khảo sát chỉ đọc:

```bash
redis-cli -p 6380 INFO memory
redis-cli -p 6380 INFO keyspace
redis-cli -p 6380 INFO stats
redis-cli -p 6380 INFO clients
redis-cli -p 6380 INFO persistence
redis-cli -p 6380 INFO replication
redis-cli -p 6380 MEMORY USAGE 'cart:{u42}:items'
redis-cli -p 6380 TTL 'cart:{u42}:items'
```

Không dùng `KEYS *` trên production để liệt kê toàn bộ session. Nếu cần lấy mẫu, dùng `SCAN` có kiểm soát hoặc thống kê ở tầng ứng dụng. `SCAN` không tạo snapshot nguyên tử; số lượng có thể thay đổi trong lúc quét. Tránh xuất dữ liệu session/cart nhạy cảm vào dashboard.

Kế hoạch capacity nên ước lượng:

\[
M_{\mathrm{dataset}}\approx
N_{\mathrm{sessions}}\times B_{\mathrm{session}}+
N_{\mathrm{carts}}\times B_{\mathrm{cart}}+
N_{\mathrm{temporary}}\times B_{\mathrm{temporary}}.
\]

Các hệ số `B` phải **được đo với dữ liệu đại diện** (chẳng hạn bằng `MEMORY USAGE`, bao gồm overhead), rồi cộng ngân sách buffer, allocator, COW, replication và headroom. Không lấy một JSON mẫu 100 byte rồi giả định mỗi Redis key chỉ tiêu tốn đúng 100 byte. Dự báo peak login/cart, số request đồng thời và TTL cùng với RAM, CPU, disk và network.

## 12. Kiểm thử chức năng, đồng thời và lỗi

### 12.1. Kiểm thử session

1. Tạo session, kiểm tra cookie flags và key Redis có TTL.
2. Truy cập hợp lệ nhiều lần; idle TTL được gia hạn nhưng không vượt absolute expiry.
3. Đăng xuất khi có request song song; không request mới nào được dùng lại session đã bị thu hồi sau ranh giới bảo đảm của hệ thống.
4. Người dùng đổi mật khẩu/nâng quyền: xác minh session ID rotation và chính sách thu hồi phiên.
5. Redis restart hoặc failover giữa request: dịch vụ phản hồi có kiểm soát, không tạo phiên “ma”.
6. Kiểm tra session có trường dữ liệu thiếu/giả mạo, key không có TTL, cookie đã bị xóa phía client.

### 12.2. Kiểm thử giỏ hàng

1. Hai request cùng tăng SKU từ 2 lên 3: kết quả cuối phải 4 với hai thao tác hợp lệ và không thất thoát cập nhật.
2. Gửi lại cùng `requestId` sau khi response timeout: số lượng không được tăng thêm lần nữa trong cửa sổ idempotency.
3. Thử số lượng âm, lớn hơn `maxQty` hoặc SKU không hợp lệ: script phải từ chối trước khi ghi.
4. Một thiết bị sửa giỏ trong lúc thiết bị khác checkout: kiểm tra snapshot/version và tránh xóa thay đổi mới.
5. Giỏ hết TTL giữa phiên xem trang; API phải có đường xử lý giỏ rỗng và thông báo rõ.
6. Redis khởi động lại hoặc eviction: đánh giá dữ liệu có thể mất và hành vi khôi phục theo SLA.

### 12.3. Kiểm thử dữ liệu tạm

1. OTP hết hạn, OTP sai, OTP đúng và hai request cùng dùng OTP: chỉ một yêu cầu được tiêu thụ thành công trong phạm vi giao thức.
2. OTP sai không được tự động xóa challenge hợp lệ, trừ khi chính sách giới hạn số lần thử yêu cầu.
3. Gửi >5 yêu cầu trong cửa sổ rate limit cố định: kiểm tra giới hạn và hành vi tại ranh giới hai cửa sổ.
4. Lease hết hạn trước khi worker hoàn tất: database vẫn phải từ chối thao tác không có quyền ghi/hết hiệu lực.
5. Key job bị xóa nhưng job vẫn chạy: UI không suy diễn job đã hoàn tất hoặc đã thất bại chỉ từ cache miss.

### 12.4. Load test và fault injection

Chọn workload đại diện: số phiên đồng thời, tỷ lệ request có cookie hợp lệ, hit/miss, số sản phẩm/giỏ, số mutation/giỏ và tốc độ phát challenge. Đo p95/p99 từ Java, Redis CPU/RSS, eviction, latency khi AOF rewrite, replica failover và backend DB checkout.

Trong lab, chủ động thử Redis timeout, mất kết nối, failover, memory pressure và client retry. Khi chỉ dùng Redis làm cache, một lần lỗi có thể bypass và đọc nguồn; khi Redis là session store/OTP store, cần chính sách rõ: yêu cầu đăng nhập lại, thông báo retry, hoặc tạm ngừng thao tác nhạy cảm. Không để lỗi Redis vô tình biến thành “xác thực thành công” hoặc “checkout thành công”.

## 13. Runbook triển khai mẫu

```mermaid
flowchart TD
    A[Xác định dữ liệu và nguồn sự thật] --> B{Mất key có chấp nhận được?}
    B -->|Có, tái tạo được| C[Cache hoặc trạng thái tạm có TTL]
    B -->|Không| D[DB/queue bền vững + Redis nếu cần]
    C --> E[Chọn String, Hash, Set, Stream]
    D --> E
    E --> F[Thiết kế TTL, absolute limit và namespace]
    F --> G[Thiết kế atomicity và idempotency]
    G --> H[Kiểm soát xác thực, ACL, dữ liệu nhạy cảm]
    H --> I[Kiểm thử retry, crash, eviction, failover]
    I --> J{Đạt tiêu chí nghiệp vụ và hiệu năng?}
    J -->|Không| G
    J -->|Có| K[Triển khai theo đợt, giám sát và diễn tập restore]
```

Checklist trước khi nhận traffic production:

- [ ] Session ID đủ ngẫu nhiên, cookie an toàn; token thô không xuất hiện trong Redis key hay log.
- [ ] Session có idle timeout, absolute timeout, logout/revoke, session rotation và chính sách quyền thay đổi.
- [ ] Tất cả key tạm có TTL phù hợp; phân biệt missing key, key không TTL và key bị evict.
- [ ] Giỏ hàng dùng thao tác nguyên tử, giới hạn quantity và idempotency khi request có thể retry.
- [ ] Giá, khuyến mãi, tồn kho và thanh toán được xác minh tại nguồn giao dịch; cart không được coi là đơn hàng.
- [ ] Key đa thao tác trong Lua/transaction được đặt cùng slot khi triển khai Cluster.
- [ ] Mã xác minh có thời hạn, giới hạn thử, cơ chế tiêu thụ một lần và xử lý khi Redis không khả dụng.
- [ ] Job/booking quan trọng có trạng thái bền vững và recovery ngoài Redis TTL.
- [ ] Redis `maxmemory-policy`, persistence, replica, RPO/RTO và khả năng restore phù hợp với mỗi nhóm dữ liệu.
- [ ] Có metric về TTL, eviction, latency, idempotency retry, session revocation, cart mutation và các lỗi Redis.
- [ ] Đã kiểm thử đồng thời, crash/failover, mất key, lộ token trong log và đường xử lý lỗi phía Java.

## 14. Bài tập vận dụng

**Bài 1 – Session idle và absolute.** Người dùng đăng nhập lúc 09:00, idle timeout 30 phút, absolute timeout 8 giờ. Truy cập lúc 09:20, 09:45, 16:50 và 17:05. Xác định thời điểm có thể gia hạn TTL và request nào phải đăng nhập lại; chú ý lần 16:50 chỉ hợp lệ nếu không có một khoảng idle 30 phút trước đó.

**Bài 2 – Cart concurrency.** Giỏ có `sku-1001=2`. Hai request cùng muốn `+1`, sau đó một request bị timeout và retry. So sánh `HGET → HSET`, `HINCRBY` và script có idempotency key. Nêu kết quả kỳ vọng và lý do.

**Bài 3 – Redis làm nguồn dữ liệu duy nhất.** Sản phẩm yêu cầu khách có thể quay lại sau 14 ngày và không được mất giỏ khi một Redis primary hỏng. Chọn cách lưu cart, persistence, replication và cơ chế khôi phục; đánh giá vì sao chỉ tăng TTL không đủ.

**Bài 4 – OTP dùng một lần.** Thiết kế challenge reset password có TTL 5 phút, tối đa 5 lần thử. Viết luồng tạo, xác minh, tiêu thụ, retry và xử lý khi database update thất bại; chỉ rõ dữ liệu nào không được log.

**Bài 5 – Job tạm và sự kiện hết hạn.** Một job xuất báo cáo mất 20 phút, nhưng Redis lưu progress với TTL 10 phút. Giải thích vì sao key progress hết hạn không chứng minh job thất bại và cách thiết kế nguồn trạng thái bền vững cùng cơ chế polling.

## Tài liệu tham khảo

- [Redis — EXPIRE, TTL và key expiration](https://redis.io/docs/latest/commands/expire/)
- [Redis — SET với NX/EX/PX](https://redis.io/docs/latest/commands/set/)
- [Redis — GETEX](https://redis.io/docs/latest/commands/getex/)
- [Redis — GETDEL](https://redis.io/docs/latest/commands/getdel/)
- [Redis — HINCRBY](https://redis.io/docs/latest/commands/hincrby/)
- [Redis — Transactions và WATCH](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis — Scripting với Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis — Key eviction policies](https://redis.io/docs/latest/reference/eviction/)
- [Redis — Keyspace notifications và giới hạn delivery](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Spring Session — Spring Session Data Redis](https://docs.spring.io/spring-session/reference/configuration/redis.html)
