# Giới hạn tốc độ theo cửa sổ cố định

## Mục tiêu bài học

**Giới hạn tốc độ theo cửa sổ cố định** (*fixed-window rate limiting*) là một mẫu ứng dụng dùng Redis để giới hạn số yêu cầu của một đối tượng trong các khoảng thời gian xác định. Ví dụ, một API cho phép tối đa **5 yêu cầu mỗi 60 giây** trên mỗi API key; yêu cầu thứ sáu trong cùng cửa sổ nhận HTTP `429 Too Many Requests`.

Bài nằm trong chương **Mẫu ứng dụng** của module **DATABASE_ENGINE_KEY_VALUE_REDIS**. Redis được sử dụng như hệ thống dữ liệu khóa–giá trị có String, Hash, Set, Sorted Set, Streams, TTL, lưu bền, replication và clustering; ở đây ta dùng **String chứa bộ đếm**, thao tác nguyên tử bằng Lua và **TTL** để tự dọn trạng thái. Ví dụ Java sử dụng Spring Data Redis; phần vận hành đề cập cả Redis Cluster, failover và số liệu hiệu năng.

Học xong, bạn có thể:

1. Giải thích cách chia thời gian thành bucket, tính key, đếm request và xác định thời gian mở lại quota.
2. Nhận diện lỗi khi dùng `GET`/`INCR`/`EXPIRE` trong nhiều lệnh riêng và xây dựng thao tác **nguyên tử**.
3. Triển khai limiter cố định bằng Lua, Redis String và Java client.
4. Phân tích nhược điểm **boundary burst** và sự khác biệt với sliding window hoặc token bucket.
5. Chọn identity, scope, key, TTL, chiến lược xử lý lỗi Redis, HTTP `429` và metric phù hợp.
6. Kiểm thử cạnh tranh đồng thời, điểm chuyển cửa sổ, trôi đồng hồ và Redis failover trước khi dùng trên production.

## 1. Fixed window là gì?

Giả sử hệ thống có chính sách:

> Mỗi người dùng được gửi tối đa **5** yêu cầu tới endpoint gửi OTP trong **mỗi phút UTC**.

Thời gian được chia thành các cửa sổ liên tiếp, **căn theo đồng hồ chung**: 12:00:00–12:00:59.999, 12:01:00–12:01:59.999, v.v. Trong mỗi cửa sổ, ứng dụng giữ một bộ đếm độc lập cho một identity và một chính sách.

```text
Cửa sổ A: 12:00:00.000 → 12:00:59.999      quota = 5
  12:00:10  request 1  → cho qua, count=1
  12:00:20  request 2  → cho qua, count=2
  12:00:30  request 3  → cho qua, count=3
  12:00:40  request 4  → cho qua, count=4
  12:00:50  request 5  → cho qua, count=5
  12:00:55  request 6  → từ chối, HTTP 429

Cửa sổ B: 12:01:00.000 → 12:01:59.999      quota = 5
  12:01:01  request 1  → cho qua, count=1
```

Với thời điểm Unix epoch ở đơn vị millisecond và độ dài cửa sổ `W` (ms):

\[
\text{windowId}=\left\lfloor\frac{\text{epochMillis}}{W}\right\rfloor
\]

\[
\text{windowStart}=\text{windowId}\cdot W,\qquad
\text{windowEnd}=(\text{windowId}+1)\cdot W
\]

Key Redis có thể là `rl:v1:otp:actor-27:29832001`, trong đó các thành phần lần lượt là namespace, version chính sách, nhóm endpoint, mã actor ổn định và `windowId`. Mỗi cửa sổ dùng **key mới**, nên không phải đặt lại bộ đếm của cửa sổ cũ vào đúng thời điểm chuyển phút. TTL giúp tự dọn các key không còn cần thiết.

**Cẩn thận với hai thuật toán dễ lẫn:**

- **Fixed window căn theo epoch:** các cửa sổ 12:00:00–12:00:59.999 và 12:01:00–12:01:59.999 được xác định trước. Đây là thuật toán của bài này.
- **Window tính từ request đầu tiên:** khi key chưa có, đặt TTL đúng 60 giây và coi khoảng 60 giây sau request đầu là một chu kỳ. Cách này cũng dùng counter + TTL nhưng **không** có ranh giới cửa sổ căn theo epoch; cần gọi tên và kiểm thử theo đúng quy tắc đã chọn.

### 1.1. Quy tắc chấp nhận yêu cầu

Cho `L` là quota tối đa. Trong một bucket có bộ đếm `c`:

- Nếu `c < L`: tăng bộ đếm lên `c + 1`, **cho qua** request và báo remaining bằng `L - (c + 1)`.
- Nếu `c >= L`: **từ chối**, không tăng bộ đếm và giữ nguyên TTL.
- Khi thời gian sang bucket mới: tính **key khác**, bắt đầu đếm từ không.

Chính sách từ chối nhưng vẫn tăng counter cũng tồn tại để đo số attempt; tuy nhiên nó có thể làm số quá lớn khi bị spam. Ví dụ trong bài chọn **không tăng counter cho request bị chặn** và đo số lần chặn bằng metric riêng.

### 1.2. Một giới hạn quan trọng: boundary burst

Fixed window không giới hạn nghiêm ngặt số request trong **mọi khoảng trượt 60 giây**. Với `L = 5`, một actor có thể gửi 5 request vào cuối cửa sổ A và 5 request vào đầu cửa sổ B:

```text
12:00:58   ● ● ● ● ●   (5 request được phép ở cửa sổ A)
12:01:01   ● ● ● ● ●   (5 request được phép ở cửa sổ B)

             10 request trong khoảng ~3 giây
```

Đây là *boundary burst*, một nhược điểm **đúng theo thiết kế**, không phải Redis đếm sai. Trong khoảng rất ngắn qua ranh giới, lưu lượng có thể đạt gần `2L`. Nếu nghiệp vụ cần làm mượt lưu lượng, chọn sliding window, token bucket hoặc giới hạn bổ sung ngắn hạn.

## 2. Kiến trúc request và đường quyết định

```mermaid
flowchart TD
    C["Client"] --> G["API Gateway / Java API"]
    G --> ID["Xác định identity và policy"]
    ID --> KEY["Tính windowId và Redis key"]
    KEY --> LUA["Redis EVAL/Lua: kiểm tra + tăng bộ đếm"]
    LUA --> OK{"Allowed?"}
    OK -->|"Có"| S["Gửi request vào business handler"]
    OK -->|"Không"| R["HTTP 429 + Retry-After"]
    S --> RESP["HTTP response nghiệp vụ"]
```

**Limiter chỉ bảo vệ đúng nhóm được định nghĩa bởi key.** Ví dụ endpoint đăng nhập nên cân nhắc nhiều scope: theo account, theo IP/thiết bị, theo tenant hoặc theo tổng số request của một route. Một kiểm tra theo user ID không thể tự ngăn một đối tượng tạo hàng ngàn user ID khác nhau để tránh quota. Mỗi scope có thể cần **một policy riêng**.

Chọn identity một cách có kiểm soát:

| Identity | Thường dùng cho | Nguy cơ nếu chọn sai |
| --- | --- | --- |
| User ID đã xác thực | API người dùng | Chưa áp dụng được trước đăng nhập. |
| API key ID (mã định danh, không phải secret) | API đối tác | Đối tác tạo nhiều key để tránh quota nếu chính sách không gộp account. |
| Tenant ID | Giới hạn tổng tải khách hàng | Một người dùng có thể làm cạn quota của tenant. |
| IP từ reverse proxy tin cậy | Endpoint công khai/chưa đăng nhập | NAT chia sẻ IP; giả mạo `X-Forwarded-For` nếu tin header từ Internet. |
| Cặp tenant + route | Phân bổ tài nguyên theo nghiệp vụ | Cardinality key lớn nếu route lấy từ path có ID động. |

**Không** dùng địa chỉ IP từ header `X-Forwarded-For` không xác thực; chỉ diễn giải header này sau khi cấu hình đúng chuỗi proxy tin cậy. Không ghi API token, email hoặc dữ liệu nhạy cảm trực tiếp vào key Redis/log. Sử dụng mã actor đã chuẩn hóa hoặc định danh băm phù hợp. Route nên là **tên chính sách cố định** như `send-otp`, không phải raw path do client kiểm soát.

## 3. Vì sao tăng bộ đếm phải nguyên tử?

Một giải pháp ngây thơ:

```text
value = GET key            # thấy 4
if value < 5:
    SET key value + 1      # ghi 5
    allow()
else:
    deny()
```

Hai instance A và B có thể cùng đọc `4`, cùng ghi `5` và đều trả `allow`. Tổng request được phép tăng 2 dù quota chỉ còn 1.

Có thể thay bằng `INCR` vì **mỗi lệnh INCR riêng lẻ là nguyên tử**, nhưng làm hai lệnh riêng cũng còn khe lỗi:

```text
count = INCR key
if count == 1:
    EXPIRE key 60
return count <= limit
```

Nếu process chết sau `INCR` đầu tiên và trước `EXPIRE`, key có thể **không bao giờ tự hết hạn**. Nếu mỗi request lại `EXPIRE 60`, việc hết hạn trượt theo request cuối và không còn đúng chính sách. Hơn nữa, thời hạn `60` giây từ **request đầu tiên** không phải cửa sổ cố định căn theo phút.

`MULTI/EXEC` có thể nhóm lệnh Redis, nhưng một transaction đơn giản thiếu nhánh điều kiện theo giá trị hiện tại không dễ giải quyết cả điều kiện quota và TTL. `WATCH` + retry có thể triển khai optimistic transaction nhưng thêm round-trip và tranh chấp ở hot key. Với một key counter, **Lua** là lựa chọn gọn: đọc trạng thái, quyết định, tăng và đặt TTL trong một lần thực thi nguyên tử trên node Redis.

**Ranh giới nguyên tử:** Lua đảm bảo những thao tác Redis của script không bị lệnh Redis khác xen giữa trên cùng server. Nó **không** khiến HTTP request và business transaction cùng commit với Redis; nếu request được limiter cho qua nhưng service sau đó lỗi, token quota vẫn có thể đã được tính. Cần công bố rằng quota đo **attempt được chấp thuận**, không mặc nhiên là giao dịch nghiệp vụ đã thành công.

## 4. Thiết kế Redis String + Lua an toàn khi đồng thời

### 4.1. Chọn key và TTL

Với cửa sổ `W = 60.000 ms`:

```text
key = "rl:v1:send-otp:" + actorId + ":" + floor(epochMillis / 60000)
limit = 5
ttlWhenCreated = 120000 ms
```

**Vì sao TTL bằng `2 × W` thay vì `W`?** Bucket được tính theo thời điểm UTC, nên một request đầu tiên có thể đến ở giây thứ 55 của phút. Nếu TTL chỉ 1 giây hoặc 5 giây và key hết hạn **trước khi phút đó kết thúc**, bộ đếm có thể khởi tạo lại, cho phép vượt quota **trong chính cùng bucket**. Đặt TTL bằng `2W` kể từ lần tạo đầu tiên giữ key qua phần còn lại của cửa sổ ngay cả khi nó được tạo gần đầu cửa sổ, và dọn key muộn nhất khoảng một–hai cửa sổ sau.

TTL dài hơn độ dài cửa sổ **không làm tràn quota sang cửa sổ sau**, vì key đã chứa `windowId`. Số key sống đồng thời tăng lên, nên phải tính bộ nhớ. Điều kiện là các API instance có đồng hồ được đồng bộ và **không gửi request vào bucket đã quá cũ**. Nếu clock skew lớn hơn mức được dự tính, vẫn có thể vi phạm hoặc tách quota sai; phần 7 sẽ xử lý.

Có thể thay `2W` bằng thời điểm expiry tuyệt đối `endOfWindow + safetyBuffer` nếu có cùng chuẩn đồng hồ và cách tính hết hạn đáng tin cậy. Tuy nhiên, đặt TTL tương đối `2W` đơn giản, giảm phụ thuộc vào sai lệch thời gian giữa Redis và application trong lệnh hết hạn.

### 4.2. Lua script

Script dưới đây là **một phép quyết định hạn mức nguyên tử**. Client tính key của bucket trước; script nhận chính xác một Redis key, quota và TTL:

```lua
-- KEYS[1]: rl:v1:send-otp:<opaqueActorId>:<windowId>
-- ARGV[1]: limit (số nguyên dương)
-- ARGV[2]: ttlMs (>= 2 * windowMs)
local limit = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[2])

if not limit or limit < 1 or not ttlMs or ttlMs <= 0 then
    return redis.error_reply('invalid limiter configuration')
end

local current = tonumber(redis.call('GET', KEYS[1]) or '0')

if current >= limit then
    -- Không tăng counter và không kéo dài TTL khi đã hết quota.
    return {0, 0, current}
end

local nextCount = redis.call('INCR', KEYS[1])

if nextCount == 1 then
    redis.call('PEXPIRE', KEYS[1], ttlMs)
end

return {1, limit - nextCount, nextCount}
```

Giá trị trả về dạng `{allowed, remaining, count}`, trong đó `allowed = 1` nghĩa là được xử lý tiếp, `allowed = 0` nghĩa là bị chặn. Mỗi request vào Redis thực hiện script trên **đúng key của actor/policy/bucket**, bất kể gateway có bao nhiêu instance.

Ví dụ với `limit = 3`:

| Lần gọi trong bucket | Trước | Kết quả Lua | Counter sau | API |
| --- | ---: | --- | ---: | --- |
| 1 | Không có key | `{1, 2, 1}` | 1 | Cho qua |
| 2 | 1 | `{1, 1, 2}` | 2 | Cho qua |
| 3 | 2 | `{1, 0, 3}` | 3 | Cho qua |
| 4 | 3 | `{0, 0, 3}` | 3 | HTTP 429 |
| 5 | 3 | `{0, 0, 3}` | 3 | HTTP 429 |
| Đầu bucket mới | Key mới | `{1, 2, 1}` | 1 | Cho qua |

**Lưu ý vận hành:** chỉ có **một key** trong script, nên Redis Cluster có thể định tuyến đến shard chứa key. Nếu sau này mở rộng script tới nhiều key, tất cả key phải được khai báo trong `KEYS` và cùng hash slot; đừng dựa vào việc script tự tạo key động ngoài danh sách. Tránh ép mọi identity vào cùng hash tag vì sẽ dồn traffic lên một shard.

Script giả định namespace không bị dùng chung với dữ liệu không phải số. Nếu một tiến trình khác tạo cùng key bằng chuỗi không phải integer, `INCR` lỗi; cần coi đó là lỗi dữ liệu/cấu hình và báo metric. Các key phải do limiter độc quyền quản lý.

### 4.3. Chạy thử với redis-cli

Lưu script trên thành `fixed-window.lua` ở môi trường thực hành, sau đó:

```bash
# Các giá trị dưới đây chỉ là ví dụ cho một bucket cố định.
redis-cli --eval fixed-window.lua \
  rl:v1:send-otp:actor27:29832001 , 3 120000

# Chạy lại nhiều lần với cùng key để nhận allow/deny.
redis-cli --eval fixed-window.lua \
  rl:v1:send-otp:actor27:29832001 , 3 120000

# Quan sát giá trị và TTL.
redis-cli GET rl:v1:send-otp:actor27:29832001
redis-cli PTTL rl:v1:send-otp:actor27:29832001
```

Dấu phẩy trong cú pháp `redis-cli --eval` ngăn cách `KEYS` và `ARGV`. Chạy bằng CLI thế này giúp hiểu **cùng một bucket**; trong ứng dụng thật **không hardcode** `windowId` mà lấy từ thời gian UTC.

Trên Redis có cấu hình TLS/ACL, thêm tùy chọn xác thực tương ứng. Không hardcode mật khẩu vào lệnh shell hoặc file ví dụ. Với Spring Data Redis, script có thể được nạp và gọi qua `RedisScript`; ứng dụng không cần gửi toàn bộ nguồn Lua thành văn bản ở mỗi request nếu driver hỗ trợ cache SHA/script.

## 5. Triển khai Java với Spring Data Redis

Ví dụ Java 17+ và Spring Data Redis. Mọi API instance phải có cùng `limit` và `windowMs` theo policy, đồng hồ UTC được đồng bộ và cùng nguyên tắc tạo `actorId`. `actorId` trong ví dụ là **ID mờ đã được xác thực/chuẩn hóa**, không phải token bí mật hoặc email.

### 5.1. Service quyết định cho qua hay từ chối

```java
import java.time.Clock;
import java.util.List;
import java.util.Objects;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class FixedWindowRateLimiter {
    // Cùng nội dung với script Lua ở mục 4.2.
    private static final String LUA = """
        local limit = tonumber(ARGV[1])
        local ttlMs = tonumber(ARGV[2])
        if not limit or limit < 1 or not ttlMs or ttlMs <= 0 then
            return redis.error_reply('invalid limiter configuration')
        end
        local current = tonumber(redis.call('GET', KEYS[1]) or '0')
        if current >= limit then
            return {0, 0, current}
        end
        local nextCount = redis.call('INCR', KEYS[1])
        if nextCount == 1 then
            redis.call('PEXPIRE', KEYS[1], ttlMs)
        end
        return {1, limit - nextCount, nextCount}
        """;

    private static final long LIMIT = 5L;
    private static final long WINDOW_MS = 60_000L;
    private static final long COUNTER_TTL_MS = 2 * WINDOW_MS;

    private final StringRedisTemplate redis;
    private final Clock clock;
    private final DefaultRedisScript<List> script;

    public FixedWindowRateLimiter(StringRedisTemplate redis) {
        this.redis = redis;
        this.clock = Clock.systemUTC();
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(LUA);
        this.script.setResultType(List.class);
    }

    public RateLimitDecision checkSendOtp(String opaqueActorId) {
        Objects.requireNonNull(opaqueActorId, "opaqueActorId");
        // Trong ứng dụng thật: actorId phải xác thực và có format/length hữu hạn.
        long nowMs = clock.millis();
        long bucket = Math.floorDiv(nowMs, WINDOW_MS);
        long msUntilReset = WINDOW_MS - Math.floorMod(nowMs, WINDOW_MS);

        String key = "rl:v1:send-otp:" + opaqueActorId + ":" + bucket;
        List<?> result = redis.execute(
            script,
            List.of(key),
            Long.toString(LIMIT),
            Long.toString(COUNTER_TTL_MS)
        );

        if (result == null || result.size() != 3) {
            throw new IllegalStateException("Invalid Redis limiter response");
        }

        boolean allowed = ((Number) result.get(0)).longValue() == 1L;
        long remaining = ((Number) result.get(1)).longValue();
        long currentCount = ((Number) result.get(2)).longValue();

        return new RateLimitDecision(
            allowed, LIMIT, remaining, currentCount, msUntilReset
        );
    }

    public record RateLimitDecision(
        boolean allowed,
        long limit,
        long remaining,
        long count,
        long msUntilReset
    ) {
        public long retryAfterSeconds() {
            return Math.max(1L, (msUntilReset + 999L) / 1000L);
        }
    }
}
```

Ở một Spring Controller hoặc filter, lấy identity từ authentication context rồi gọi `checkSendOtp` **trước khi thực hiện hành động gửi OTP**. Không dựa trên ID do client tùy ý tự khai báo nếu chính sách phải chống abuse. Nếu bị từ chối, trả HTTP `429` và `Retry-After`; nếu được phép, cho request đi tiếp.

`msUntilReset` được tính theo **thời điểm bắt đầu kiểm tra**, không phải TTL của Redis key. Vì key được giữ thêm sau cửa sổ để dọn trễ, `PTTL` **không phải Retry-After**. Thời gian request có thể trôi qua vài ms khi xử lý; có thể tính lại remaining từ clock trước khi xuất response cho UX chính xác hơn.

Spring Data Redis có thể gửi mã script một cách tối ưu bằng SHA khi thích hợp. Nếu Redis restart hoặc chuyển node và mất script cache, client cần tải lại; mã mẫu dùng API `RedisScript` thay vì gọi thủ công `EVALSHA` mà không có fallback.

### 5.2. Xây phản hồi HTTP

Minh họa giới hạn 5/phút với request thứ sáu:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 12
Cache-Control: no-store

{"error":"rate_limit_exceeded","message":"Too many requests"}
```

`Retry-After` có thể là số giây phải chờ (số nguyên dương được làm tròn lên), hoặc định dạng ngày HTTP hợp lệ. Một số API còn dùng các header mô tả limit/remaining/reset theo contract đã công bố. Nên nhất quán ý nghĩa của quota, route, scope và reset; không xuất actor ID, token hay thông tin nội bộ trong header hoặc body.

**Phân biệt lỗi nghiệp vụ:** HTTP `429` có nghĩa là **đã xác định vượt quota**. Nếu Redis timeout hoặc script lỗi, chưa thể kết luận người gọi đã vượt giới hạn; chính sách sẽ quyết định xử lý lỗi hạ tầng (phần 7), thường nên có telemetry riêng hoặc HTTP `503 Service Unavailable` trong chế độ fail-closed.

### 5.3. Nhiều giới hạn trên cùng request

Một endpoint nhạy cảm có thể cần các chính sách đồng thời: `5/phút theo user`, `30/phút theo IP` và `1000/phút theo tenant`. Nếu chạy ba Lua script độc lập:

- Một policy có thể trừ quota thành công rồi policy khác từ chối.
- Đây là thiết kế **best effort**; không hứa “không trừ quota ở các policy khác nếu request cuối cùng bị chặn”.

Nếu yêu cầu **all-or-nothing**, phải thiết kế thao tác nguyên tử trên toàn bộ policy liên quan (Lua với mọi key cùng hash slot, hoặc cơ chế điều phối/thiết kế khác). Redis Cluster **không hỗ trợ giao dịch Lua nguyên tử xuyên nhiều hash slot**, nên tránh cam kết atomic đa chiều khi các key nằm trên nhiều shard. Trên thực tế nhiều gateway chấp nhận trừ quota độc lập và giải thích rõ cách tính.

## 6. So sánh với các thuật toán giới hạn tốc độ khác

| Thuật toán | Bộ nhớ và tính toán | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Fixed window counter** | Một key counter cho mỗi scope/bucket; O(1) mỗi request | Đơn giản, nhanh, chi phí thấp | Burst gần `2L` ở ranh giới; phụ thuộc đồng hồ/bucket |
| Sliding window log | Lưu timestamp từng request, thường Sorted Set | Chính xác hơn theo mỗi khoảng trượt | Tốn bộ nhớ và thao tác hơn; cần trim timestamp |
| Sliding window counter | Kết hợp số đếm cửa sổ hiện tại/trước theo trọng số | Mượt hơn fixed window, bộ nhớ nhỏ | Xấp xỉ, có sai số ở ranh giới |
| Token bucket | Lưu số token và mốc thời gian bổ sung | Cho phép burst có kiểm soát, cấp token dần | Cần tính toán thời gian, tham số refill/capacity |
| Leaky bucket | Mô phỏng nhịp thoát/hàng đợi | Làm đều tốc độ xử lý | Có thêm độ trễ, backlog và chính sách drop |

**Khi nào fixed window phù hợp?** Chính sách quota đơn giản như số request theo phút/giờ, burst ở biên được chấp nhận, cần ít trạng thái và dễ quan sát. Nếu mục tiêu là không vượt quá 100 request trong **bất kỳ** 60 giây nào, chọn cơ chế cửa sổ trượt hoặc thuật toán khác cung cấp bảo đảm đúng mức yêu cầu.

Với giới hạn nhiều khoảng, ví dụ 5 request/giây **và** 100 request/phút, phối hợp các policy giúp giảm boundary burst nhưng phải công bố chính xác thứ tự kiểm tra và khả năng trừ quota độc lập.

## 7. Tính đúng khi nhiều instance, clock skew và Redis lỗi

### 7.1. Phân tán ứng dụng và độ lệch đồng hồ

Tất cả instance cùng actor + policy + `windowId` phải sử dụng **cùng key** trong Redis. Redis nguyên tử hóa script trên primary sở hữu key, nên 100 instance không tự tạo 100 bộ đếm riêng như bộ nhớ local.

Tuy nhiên, nếu app A cho rằng thời gian là **12:00:59.900** trong khi app B đã là **12:01:00.200**, hai instance đang dùng hai bucket khác nhau cho request thực tế gần như cùng lúc. Điều này có thể tạo cửa sổ cho burst vượt dự kiến. Vì vậy:

- Đồng bộ đồng hồ app/server bằng cơ chế thời gian chuẩn (NTP hoặc tương đương) và theo dõi lệch giờ.
- Dùng epoch UTC và phép chia số nguyên; không dùng local timezone, chuyển giờ mùa hè hoặc định dạng thời gian không ổn định để tạo bucket.
- Giữ cấu hình `WINDOW_MS` và policy version đồng nhất khi rollout. Thay quota/độ dài cửa sổ giữa một kỳ phải có kế hoạch migration.
- Khi cần một nguồn thời gian tập trung, cân nhắc Redis `TIME`/một gateway clock chuẩn; nhưng tăng round-trip hoặc phải thay đổi giao thức tính key và thiết kế Redis Cluster. Không gọi nguồn thời gian ngoài rồi vẫn mặc nhiên cho rằng mọi request có thời điểm chung tuyệt đối.

### 7.2. Failover, replication và độ bền quota

Redis có replication và Redis Cluster/Sentinel để tăng sẵn sàng, nhưng replication nhiều cấu hình là **bất đồng bộ**. Nếu primary đã chấp nhận một số counter update nhưng replica chưa nhận đủ trước failover, primary mới có thể thiếu một số lượt đếm, từ đó **cho qua quá quota** trong cửa sổ hiện tại.

Một script Lua nguyên tử **không** bảo đảm counter không mất qua mọi sự cố, và TTL/RDB/AOF không đồng nghĩa số đếm được commit bền vững ngay sau mỗi response. `WAIT` trong Redis có thể hỗ trợ chờ replica xác nhận đã nhận ghi trong một số tình huống, nhưng không tự biến hệ thống thành strongly consistent hay xóa mọi trường hợp mất dữ liệu.

Nếu rate limit chỉ là lớp bảo vệ tải thông thường, lệch quota ngắn khi failover có thể chấp nhận. Nếu hạn mức gắn với tiền, hợp đồng hoặc bảo đảm pháp lý, **Redis fixed-window best-effort** cần được thay hoặc bổ sung bằng một cơ chế ghi bền vững và nhất quán phù hợp hơn.

### 7.3. Mất kết nối Redis: fail-open hay fail-closed?

| Chiến lược | Hành vi | Phù hợp với |
| --- | --- | --- |
| **Fail-open** | Redis lỗi vẫn cho request tiếp | Endpoint thông thường, ưu tiên khả dụng; phải có giới hạn bảo vệ DB khác |
| **Fail-closed** | Redis lỗi thì từ chối/`503` | Endpoint nhạy cảm, abuse có hậu quả cao; chấp nhận giảm khả dụng |
| **Local fallback tạm** | Mỗi instance đếm trong bộ nhớ riêng | Duy trì giới hạn tương đối; quota không còn global khi nhiều instance |

Không âm thầm biến mọi lỗi Redis thành `429` vì hệ thống không chứng minh được đã hết quota. Với fail-open, phải bảo vệ backend bằng timeout, circuit breaker, concurrency cap, queue/backpressure hoặc WAF/gateway. Với fail-closed, người dùng hợp lệ có thể bị ảnh hưởng khi Redis lỗi; cần chọn theo mục tiêu sản phẩm.

### 7.4. Key cardinality và bộ nhớ

Mỗi actor-policy có thể tạo tối đa khoảng hai key gần nhau trong trạng thái ổn định khi TTL bằng `2W` và tần suất sử dụng thường xuyên. Số lượng key tỷ lệ với số identity/policy đang hoạt động, nên một attacker gửi identity ngẫu nhiên có thể làm đầy Redis dù mỗi key chỉ giữ một integer nhỏ.

Biện pháp vận hành:

- Chỉ tạo key cho identity đã được xác thực hoặc đã qua lớp hạn chế abuse thích hợp; chuẩn hóa giá trị key.
- Có chính sách `maxmemory` và giám sát `used_memory`, `evicted_keys`, rejected connections; không dùng `allkeys-lru` một cách máy móc nếu mất counter gây vượt quota.
- Cân nhắc Redis riêng cho limiter để không eviction dữ liệu session, Streams hoặc state nghiệp vụ.
- Hạn chế chiều dài actor ID, số policy và cardinality theo route; không tạo policy mới từ URL path thô.
- Nếu key bị eviction sớm hoặc mất TTL, limiter có thể tạo mới counter trong cùng bucket, từ đó cho thêm request; đây là sai lệch cần được báo động.

Trong Redis Cluster, một key thuộc về một slot; việc gom các identity vào một hash tag chung có thể làm quá tải shard dù cluster còn nhiều node khác. Một actor cực nóng vẫn tập trung trên một counter key, chịu serialization của script và độ trễ node; cần stress test theo phân bố identity thực.

### 7.5. Timeout sau khi đã thực thi script

Tình huống: client gửi script, Redis đã tăng counter và trả allowed, nhưng kết nối đứt trước khi client nhận response. Nếu client retry script, **cùng một HTTP request có thể bị trừ quota hai lần**. Đây không phải lỗi của `INCR`; Redis không thể biết hai lần gọi đại diện cho cùng request nghiệp vụ.

Nếu yêu cầu mỗi request ID chỉ tốn một quota, cần thiết kế **idempotency**: lưu dấu request ID cùng thao tác check-and-increment nguyên tử (trong một slot trên Cluster) và TTL phù hợp, xem xét retry, bộ nhớ bổ sung và nguy cơ replay. Đừng mặc nhiên replay Lua khi timeout mà coi kết quả vẫn chính xác. Với limiter best-effort, có thể chấp nhận một số trường hợp tính thừa và đo metric retry.

## 8. Quan sát hiệu năng và tính đúng

Trước khi rollout, thiết lập dashboard và log có **policy ID, cửa sổ, kết quả allow/deny, thời gian Redis và error type**, hạn chế ghi identity nhạy cảm.

| Metric | Điều cần theo dõi |
| --- | --- |
| `rate_limit_allowed_total` | Bao nhiêu yêu cầu được cho qua, theo policy/route |
| `rate_limit_denied_total` | Tỷ lệ 429 theo policy, xu hướng abuse |
| `rate_limit_redis_errors_total` | Timeout/script/connection error và nhánh fail-open/closed |
| `rate_limit_check_duration_seconds` | p50/p95/p99 latency check |
| `rate_limit_fallback_total` | Tần suất fallback local/cho qua do Redis lỗi |
| `rate_limit_clock_skew_ms` | Độ lệch thời gian giữa các node |
| `used_memory` / `evicted_keys` | Rủi ro key bị eviction trước khi bucket kết thúc |
| `connected_clients` / `rejected_connections` | Sức chịu tải và kết nối Redis |
| Redis `INFO commandstats` | Tải command/script theo loại trong phạm vi có sẵn |
| Backend QPS / error / saturation | Limiter có giảm áp lực lên backend hay không |

Phân biệt số request bị chặn **đúng chính sách** với lỗi hạ tầng. Tỷ lệ 429 tăng không nhất thiết là sự cố nếu API bị abuse; nhưng 429 tăng bất thường sau đổi config có thể là sai key hoặc đồng hồ.

Không dùng `KEYS *` để lấy tất cả rate-limit key trên production. Nếu cần mẫu key để điều tra, dùng `SCAN` có giới hạn và biết rằng kết quả không phải snapshot nhất quán khi key thay đổi.

### 8.1. Sổ tay xử lý sự cố

**429 liên tục dù qua phút mới:** Kiểm tra key có `windowId` mới hay không, timestamp UTC, policy version, clock skew, có phải dùng TTL trượt theo request đầu tiên thay vì epoch bucket không.

**Cùng actor được cho qua nhiều hơn quota trong một bucket:** Kiểm tra mọi instance có dùng chung Redis và identity không, script có nguyên tử không, key có bị eviction/expire sớm không, có failover làm mất counter hay không, có nhiều cluster độc lập không.

**Redis chậm khi traffic tăng:** Xác minh hot identity, network RTT, CPU single-thread execution trên node sở hữu key, kích thước script, key cardinality, TLS/client pool và Redis `SLOWLOG` theo runbook. Đừng sửa bằng cách bỏ nguyên tử hoặc chuyển counter sang local mà không thay đổi contract.

**Các request hợp lệ bị từ chối sau timeout:** Kiểm tra có retry script cùng request không; cân nhắc request idempotency hoặc giải thích quota tính theo attempt đã nhận ở Redis.

**Tăng bộ nhớ:** Đo số identity và bucket còn sống; xác nhận TTL `2W` chỉ đặt lần tạo và không được làm mới vô hạn, cân nhắc policy cardinality và mã định danh.

## 9. Kiểm thử độc lập cho thuật toán

Một bộ kiểm tra nhỏ phải bao phủ cả điều kiện bình thường lẫn cạnh tranh:

| Trường hợp | Cách kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| 1 request | Key chưa tồn tại | Allowed, counter=1, remaining=L−1, TTL được đặt |
| Đúng hạn mức | Gọi đủ L lần cùng key | Tất cả L được allow, remaining cuối=0 |
| Vượt hạn mức | Gọi lần L+1 | Denied, counter giữ L, TTL **không đổi** |
| Đồng thời | 100–1000 request cùng actor/bucket từ nhiều instance | **Không quá L** được allow nếu Redis hoạt động bình thường, cùng key và không mất counter |
| Identity khác | Hai actor khác nhau, cùng policy/bucket | Hai bộ đếm tách biệt |
| Policy khác | Cùng actor, policy khác | Quota riêng nếu thiết kế như vậy |
| Chuyển bucket | Giữ actor, chuyển từ cuối phút sang đầu phút kế | Request đầu bucket mới được allow |
| Boundary burst | Gửi L lần cuối bucket A, L lần đầu B | Có thể allow gần 2L trong vài giây; tài liệu ghi rõ |
| TTL | Tạo key ở đầu, giữa và cuối bucket | Không expire giữa bucket hợp lệ; key cũ được dọn trễ |
| Clock skew | Cho hai instance lệch giờ qua biên | Phát hiện split-bucket; đo và sửa đồng bộ thời gian |
| Redis mất kết nối | Ngắt Redis trong staging | Fail-open/closed theo policy đã công bố, không giả 429 |
| Failover | Chuyển primary trong staging | Đo lỗi, trễ, mất counter và giới hạn bảo đảm |
| Timeout/retry | Ngắt kết nối sau khi Redis áp dụng script | Nhận diện khả năng trừ quota trùng |
| Cardinality cao | Nhiều identity mới | Đo memory, latency và cơ chế bảo vệ abuse |

Lưu ý **không chạy thử tải cao trên production**. Những phép kiểm thử lỗi/failover phải thực hiện ở staging hoặc môi trường được phép với dữ liệu không nhạy cảm.

### 9.1. Bài thực hành theo từng bước

**Bối cảnh:** Thiết kế hạn mức `L = 10` request mỗi `W = 60` giây cho `POST /api/otp/send`. Ứng dụng có hai instance Java dùng chung Redis và một reverse proxy phía trước.

1. Xác định identity đáng tin cậy (account ID đã xác thực hoặc chính sách bổ sung cho IP trước login), route policy và key namespace. Giải thích vì sao không dùng `X-Forwarded-For` không kiểm chứng.
2. Tính `windowId` bằng Unix epoch milliseconds. Tạo script Lua ở mục 4, gọi qua `RedisScript`. Dùng `PX/PEXPIRE` theo `2W` để tự dọn bucket.
3. Cho 10 request trong cùng bucket: ghi lại `allowed` và `remaining`. Gọi lần 11: nhận 429 và `Retry-After` đến ranh giới cửa sổ.
4. Cho 100 request đồng thời từ hai instance tới **cùng actor và bucket**. Chứng minh số request được allow không vượt 10 trong điều kiện không có sự cố Redis.
5. Gửi 10 request vào 2 giây cuối một phút và 10 request vào 2 giây đầu phút tiếp theo. Quan sát **boundary burst** và giải thích vì sao thuật toán vẫn đúng.
6. Giả lập Redis timeout rồi kiểm chứng fail-open/closed đã chọn, đo tác động đến backend. Giả lập retry cùng HTTP request để thấy rủi ro trừ quota hai lần.
7. Đo `used_memory`, `evicted_keys`, latency Redis và 429 khi có nhiều actor; ghi lại ngưỡng cảnh báo và khả năng thay thuật toán khi yêu cầu chống burst nghiêm hơn.

**Tiêu chí đạt:** key phản ánh actor/policy/bucket; 10 request đầu được allow, lần 11 bị deny; kiểm thử đồng thời không vượt quota trong một bucket; TTL tồn tại và không bị kéo dài khi denied; Retry-After tính theo thời điểm reset, không dùng PTTL; biết tác động của clock skew, boundary burst, Redis failure và failover.

### 9.2. Câu hỏi tự kiểm tra

1. Tại sao `INCR` nguyên tử vẫn chưa đủ khi `EXPIRE` ở lệnh riêng?
2. Nếu cùng key được tạo ở giây 55 của phút, TTL 5 giây khác TTL 120 giây thế nào?
3. Vì sao cần `windowId` trong key nếu đã có TTL?
4. Khi trả 429, vì sao `PTTL` của key không phải thời gian đến quota mới?
5. Hai instance cùng nhận counter=4 và quota=5; vì sao cách GET rồi SET có thể cho qua cả hai?
6. Boundary burst có thể khiến bao nhiêu request được allow gần ranh giới hai bucket khi hạn mức là L?
7. Điều gì thay đổi khi hai API instance lệch đồng hồ vài giây?
8. Khi Redis failover mất một vài counter update, có thể còn cam kết quota tuyệt đối không?
9. Phân biệt fail-open và fail-closed; endpoint nào nên cân nhắc mỗi lựa chọn?
10. Khi gọi lại script sau timeout, tại sao một HTTP request có thể tốn hai lượt quota?
11. Cần bổ sung gì nếu một request phải đồng thời tuân thủ quota theo user và tenant?
12. Khi nào sliding window hoặc token bucket phù hợp hơn fixed window?

## Tài liệu tham khảo

- [Redis — INCR](https://redis.io/docs/latest/commands/incr/): bộ đếm nguyên tử và mẫu rate limiter, cùng các rủi ro TTL.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/) và [PEXPIRE](https://redis.io/docs/latest/commands/pexpire/): thời hạn key và đơn vị thời gian.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): Lua scripting, script keys và atomic execution.
- [Redis — Redis programmability](https://redis.io/docs/latest/develop/programmability/): Lua scripts, functions và cách thực thi.
- [Redis — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slots, key tagging và giới hạn multi-key.
- [Redis — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/): tác động của `maxmemory`/eviction lên counter.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): bản sao bất đồng bộ và những điều kiện failover.
- [Spring Data Redis — Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html): tích hợp `RedisScript`/Lua trong ứng dụng Java.
- [MDN — 429 Too Many Requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/429): ý nghĩa HTTP 429 và `Retry-After`.
