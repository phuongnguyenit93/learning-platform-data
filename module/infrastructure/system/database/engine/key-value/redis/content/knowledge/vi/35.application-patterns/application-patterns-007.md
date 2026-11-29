# Gia hạn và giải phóng khóa Redis bằng kiểm tra chủ sở hữu

## 1. Vấn đề: khóa hết hạn không có nghĩa worker đã dừng

Redis thường được dùng trong các mẫu ứng dụng để điều phối công việc giữa nhiều instance Java: chỉ một worker xử lý một đơn hàng, chạy một tác vụ tổng hợp, gửi một lô thông báo hoặc tạo báo cáo cho cùng tài nguyên. Một cách tiếp cận là **khóa phân tán có thời hạn** (*distributed lease lock*).

Khác với mutex trong một tiến trình, Redis lock hoạt động qua mạng và phải xử lý tiến trình chết, kết nối lỗi, độ trễ, Redis failover và việc khóa hết hạn trong khi tác vụ cũ vẫn còn chạy. Hai yêu cầu dễ bị bỏ sót là:

1. **Gia hạn đúng chủ:** chỉ worker đang giữ đúng khóa mới được kéo dài thời gian sống (*renew lease*).
2. **Giải phóng đúng chủ:** một worker không được xóa khóa mà worker khác đã chiếm sau khi khóa của mình hết hạn (*safe release*).

Một lệnh `EXPIRE key 30` hoặc `DEL key` đơn lẻ **không có điều kiện nhận diện chủ sở hữu**. Nếu worker A tạm dừng quá lâu, khóa A hết hạn và worker B lấy được khóa mới, sau đó A tỉnh lại và chạy `DEL`, A có thể xóa nhầm khóa B.

Chủ đề này thuộc chương **Mẫu ứng dụng** trong module Redis. Redis cung cấp các cấu trúc String, Hash, Set, Sorted Set, Streams, TTL và các cơ chế lưu bền, nhưng ví dụ khóa dưới đây chỉ cần **một String chứa token chủ sở hữu cùng TTL**. Các cấu trúc khác có thể hỗ trợ hàng đợi hoặc trạng thái nghiệp vụ, không tự thay thế kiểm tra quyền sở hữu khóa.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Tạo khóa với `SET key token NX PX ttlMillis` và hiểu ý nghĩa của từng tham số.
- Viết Lua script gia hạn bằng so sánh token rồi `PEXPIRE` và giải phóng bằng so sánh token rồi `DEL`.
- Nhận diện kết quả `OK`, `nil`, `0`, timeout và trạng thái **không biết kết quả**.
- Tổ chức vòng heartbeat gia hạn, phát hiện mất lease và dừng phần công việc chưa an toàn.
- Giải thích vì sao token chủ sở hữu không ngăn hoàn toàn *stale worker* gây thay đổi và khi nào cần *fencing token*.
- Đánh giá yêu cầu nhất quán khi Redis bị failover, replica trễ hoặc khóa bị mất sau sự cố.
- Thử các tình huống race, pause, timeout và thay đổi chủ bằng bài kiểm tra có thể tái lập.

> **Phạm vi bảo đảm:** khóa một Redis primary với TTL và Lua là mẫu phối hợp hữu ích cho nhiều công việc có thể retry. Nó không tự tạo bảo đảm loại trừ tuyệt đối trong mọi tình huống lỗi mạng, mất dữ liệu khi failover hoặc worker cũ tiếp tục thao tác sau khi lease hết hạn. Với thao tác gây hậu quả không thể đảo ngược, cần kiểm soát thêm tại tài nguyên đích.

## 2. Từ mutex đến lease có chủ sở hữu

Một **mutex nội bộ** thường khóa và mở khóa trong cùng tiến trình. Một **Redis lease** là quyền tạm thời được biểu diễn bằng một key, giá trị và thời hạn sống. Worker chỉ được xem là đang giữ lease khi thao tác lấy khóa được Redis xác nhận thành công, lease chưa hết hạn và chưa có bằng chứng nó đã mất quyền.

Giả sử hai instance `worker-A` và `worker-B` cùng muốn xử lý job `invoice:482`. Chúng dùng key:

```text
lock:invoice:{482}
```

Với Redis Cluster, phần `{482}` là hash tag giúp các key cùng tag (nếu có) thuộc cùng hash slot; đối với ví dụ một key thì không bắt buộc. Không đặt dữ liệu nhạy cảm hay ID khó kiểm soát vào tên key.

Mỗi **lần lấy khóa** sinh một token ngẫu nhiên, ví dụ UUID v4, và ghi token vào String value:

```text
KEY   = lock:invoice:{482}
VALUE = 9621bd1c-7e23-4c7b-a428-7f4e2c742314
TTL   = 30.000 ms
```

Token này là **định danh của lần chiếm khóa**, khác với ID worker, tên máy hoặc ID job. Nếu worker A lấy khóa một lần, để hết hạn rồi lấy lại cùng key, lần lấy sau phải dùng token **mới**. Worker không được sử dụng chung một token cho nhiều lần acquire hoặc cho nhiều tiến trình.

### 2.1. Các trạng thái cần phân biệt

| Trạng thái | Diễn giải | Worker được phép làm gì? |
|---|---|---|
| `NOT_HELD` | Chưa lấy khóa hoặc đã giải phóng | Không thao tác tài nguyên yêu cầu khóa |
| `ACQUIRING` | Đang gửi lệnh lấy khóa | Chưa được coi là chủ |
| `HELD` | `SET NX PX` trả `OK` và lease còn hiệu lực theo các kiểm tra phù hợp | Thực hiện phần công việc được phép trong thời hạn |
| `RENEWING` | Đang cố gia hạn | Không được suy diễn kết quả khi chưa có ACK |
| `LOST` | Token không còn khớp, khóa đã hết hạn, hoặc không thể xác nhận quyền đúng thời hạn | Ngừng thao tác có hậu quả, không tiếp tục như chủ |
| `RELEASED` | Compare-and-delete trả thành công | Không còn giữ khóa |
| `UNKNOWN` | Timeout/mất kết nối khiến kết quả không rõ | Xử lý thận trọng như chưa có quyền/đã mất quyền cho thao tác mới |

Điều kiện `HELD` chỉ là **trạng thái ứng dụng tin rằng đang giữ lease**. Trong một khoảng pause dài, thời gian của Redis vẫn tiến triển, vì vậy biến boolean local không đủ để làm bằng chứng quyền sở hữu ở mọi thời điểm.

```mermaid
stateDiagram-v2
    [*] --> NOT_HELD
    NOT_HELD --> ACQUIRING: yêu cầu lấy khóa
    ACQUIRING --> HELD: SET NX PX trả OK
    ACQUIRING --> NOT_HELD: key đang có chủ
    ACQUIRING --> UNKNOWN: timeout/đứt mạng
    HELD --> RENEWING: đến lịch heartbeat
    RENEWING --> HELD: token khớp và PEXPIRE thành công
    RENEWING --> LOST: token khác/khóa hết hạn
    RENEWING --> UNKNOWN: không có ACK kịp thời
    HELD --> RELEASED: compare-and-DEL trả 1
    HELD --> LOST: lease đã hết thời hạn
    UNKNOWN --> LOST: không thể xác nhận quyền
    LOST --> NOT_HELD: dọn dẹp và bắt đầu phiên mới
    RELEASED --> [*]
```

## 3. Lấy khóa an toàn với SET NX PX

Redis hỗ trợ cú pháp:

```redis
SET key value NX PX milliseconds
```

Trong đó:

- `NX`: chỉ ghi nếu key chưa tồn tại.
- `PX milliseconds`: đặt hạn tồn tại theo mili giây trong **cùng thao tác atomic**.
- `value`: token duy nhất cho lần chiếm khóa.
- Kết quả `OK`: Redis đã chấp nhận tạo khóa.
- Kết quả nil: key đã tồn tại, instance chưa có khóa.

Ví dụ trong Redis sandbox, ở shell Linux:

```bash
LOCK_KEY='lock:invoice:{482}'
TOKEN="$(uuidgen)"
LEASE_MS=30000

redis-cli SET "$LOCK_KEY" "$TOKEN" NX PX "$LEASE_MS"
redis-cli PTTL "$LOCK_KEY"
```

Cần phân biệt việc `redis-cli` hiển thị `(nil)` khi lock đang có chủ với một timeout/lỗi kết nối. Một timeout lúc acquire có thể nghĩa là Redis **đã** tạo key nhưng ACK bị mất. Worker không được bắt đầu xử lý chỉ vì “có lẽ mình đã lấy được”; có thể chờ lease hết hạn hoặc kiểm tra token và tình trạng theo chính sách, nhưng việc kiểm tra lại vẫn chịu điều kiện thời gian và failover.

### 3.1. Vì sao phải đặt TTL ngay khi acquire?

Cách cũ gồm hai lệnh:

```text
SETNX lock:invoice:482 token
PEXPIRE lock:invoice:482 30000
```

Nếu chương trình chết giữa `SETNX` và `PEXPIRE`, khóa có thể tồn tại **không có hạn** và chặn tất cả worker khác. Vì vậy dùng một lệnh `SET ... NX PX ...`.

Các lệnh kiểm tra:

```bash
redis-cli GET "$LOCK_KEY"
redis-cli PTTL "$LOCK_KEY"
```

`PTTL` trả số mili giây sống còn lại; `-2` nếu key không tồn tại, `-1` nếu key tồn tại nhưng **không có expiration**. Khóa không có TTL là tín hiệu nguy hiểm cần cảnh báo và xử lý theo runbook, không tự ý `DEL` nếu chưa biết chủ sở hữu.

### 3.2. Vì sao token phải riêng cho từng lần chiếm?

Ví dụ token chỉ là chuỗi `worker-A`. A lấy khóa, bị pause đến khi hết TTL; B lấy khóa rồi nhả; A lấy khóa lại với giá trị `worker-A`. Một callback release cũ còn tồn tại có thể thấy token trùng và xóa nhầm **phiên A mới**. Việc tạo token mới mỗi lần acquire ngăn kiểu nhầm lẫn này.

Dùng token được sinh từ nguồn ngẫu nhiên đủ mạnh, ví dụ UUID ngẫu nhiên trong Java. Token không cần thể hiện thời gian hay thông tin người dùng. Không dùng riêng hostname, PID, thread ID, timestamp hay giá trị dễ đoán làm định danh chủ sở hữu.

## 4. Lỗi điển hình khi giải phóng khóa bằng GET rồi DEL

Một triển khai không an toàn:

```text
if redis.GET(key) == myToken:
    redis.DEL(key)
```

Hai lệnh riêng biệt không atomic. Lịch sự kiện có thể xảy ra:

```text
t0  A giữ lock token=A, PTTL còn 2 ms
t1  A gọi GET -> thấy "A"
t2  Khóa A hết hạn
t3  B gọi SET key "B" NX PX 30000 -> OK
t4  A gọi DEL key -> xóa nhầm khóa B
t5  C có thể lấy lock trong lúc B vẫn chạy
```

Dù A có kiểm tra token, điều kiện chỉ đúng ở **t1**, không còn chắc đúng tại **t4**. Cần thực thi so sánh và xóa **trong cùng một thao tác nguyên tử tại Redis**.

Cũng không dùng `DEL key` trong khối `finally` mà không kiểm tra token. `finally` chỉ bảo đảm code được gọi khi kết thúc, không bảo đảm lease vẫn thuộc tiến trình hiện tại.

## 5. Giải phóng khóa an toàn bằng Lua compare-and-delete

Script Redis:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = token của lần acquire
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Tất cả các thao tác của một Lua script Redis chạy như một đơn vị atomic đối với các client khác trên node thực thi. Redis không thể chen một lệnh `SET` của worker B **giữa** `GET` và `DEL` của chính script. Khi script thấy token khác hoặc key không tồn tại, nó không xóa.

Kết quả:

| Trả về | Ý nghĩa | Hành động |
|---|---|---|
| `1` | Token khớp và key đã được xóa | Ghi nhận release thành công |
| `0` | Key vắng mặt hoặc token không khớp | Không còn sở hữu; không thử `DEL` không điều kiện |
| Timeout/lỗi kết nối | Có thể script đã chạy nhưng ACK mất | Không kết luận chắc release thành công; retry cùng token có thể an toàn |

Ví dụ CLI kiểm thử, dùng đúng `TOKEN` đã sinh khi acquire:

```bash
redis-cli EVAL \
  "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) else return 0 end" \
  1 "$LOCK_KEY" "$TOKEN"
```

Trong lệnh `EVAL`, số `1` cho biết có một key trong danh sách `KEYS`. Token truyền qua `ARGV` để script không phải nhúng trực tiếp vào nguồn. Khi Redis Cluster, các key được Lua truy cập phải được khai báo đúng và đáp ứng ràng buộc hash slot; mẫu này chỉ dùng **một** key.

### 5.1. Nếu timeout sau release thì sao?

Release đã có thể thực hiện, nhưng client không nhận ACK. Có thể retry **cùng key và token cũ** bằng chính script:

- Nếu khóa đã bị xóa, script trả `0`.
- Nếu khóa đã hết hạn và B có token khác, script trả `0` và không xóa B.
- Nếu khóa vẫn thuộc A, script có thể xóa.
- Nếu key bị xóa rồi một lần acquire khác dùng lại **đúng token cũ**, điều kiện có thể nhầm; vì vậy mỗi lần acquire cần token mới.

Retry compare-and-delete an toàn hơn một lệnh `DEL` trần, nhưng không cần cố release vô hạn khi Redis down. TTL là cơ chế giải phóng cuối cùng, kết hợp giám sát và giới hạn thời gian xử lý.

## 6. Gia hạn lease: kiểm tra token và PEXPIRE trong cùng script

Nếu một công việc chạy lâu hơn TTL, worker cần **gia hạn trước khi khóa hết hạn**. Lệnh đơn giản:

```redis
PEXPIRE lock:invoice:{482} 30000
```

là không an toàn: A hết hạn, B lấy khóa rồi A chạy `PEXPIRE` sẽ gia hạn khóa của B. Cũng như release, phải kiểm tra token cùng với thao tác thay đổi TTL.

Lua *compare-and-renew*:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = token của lần acquire
-- ARGV[2] = TTL gia hạn (mili giây, số dương)
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('PEXPIRE', KEYS[1], ARGV[2])
end
return 0
```

Một kết quả `1` nghĩa là **vào thời điểm script chạy tại Redis**, khóa còn tồn tại với đúng token và Redis đã đặt lại TTL theo yêu cầu. Kết quả `0` nghĩa là token không còn khớp hoặc key không còn, worker phải xem như **mất lease**. Nếu timeout, kết quả là **không chắc chắn**, không được mặc nhiên tiếp tục như một chủ sở hữu hợp lệ.

Ví dụ CLI:

```bash
redis-cli EVAL \
  "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('PEXPIRE', KEYS[1], ARGV[2]) else return 0 end" \
  1 "$LOCK_KEY" "$TOKEN" "$LEASE_MS"

redis-cli PTTL "$LOCK_KEY"
```

Không cần gửi giá trị âm hoặc bằng 0 cho TTL. Ở lớp Java nên validate khoảng thời gian hợp lệ trước khi gọi Redis.

### 6.1. Renewal là cấp thêm lease, không phải chứng thực vô hạn

Ví dụ: TTL 30 giây; heartbeat tại giây 8, 16, 24 và tiếp tục đều đặn. Khi mỗi lần renewal trả `1`, TTL được đặt lại thành khoảng 30 giây tại thời điểm Redis thực thi.

Nhưng nếu worker bị *stop-the-world GC pause* kéo dài 45 giây, thì:

1. Redis vẫn tính thời gian hết hạn, khóa A có thể tự mất ở giây 30.
2. Worker B lấy khóa mới với token B.
3. A tỉnh lại, gửi renew với token A, Redis trả `0`.
4. Nếu A vẫn tiếp tục ghi vào database hoặc gọi API bên ngoài, hai worker có thể cùng tạo hiệu ứng nghiệp vụ.

Vì vậy **không được thiết kế “renew thất bại thì chỉ log và tiếp tục chạy”**. Ứng dụng phải có tín hiệu mất lease, cơ chế hủy công việc và ràng buộc tại tài nguyên đích nếu hậu quả của worker cũ là không chấp nhận được.

## 7. Chọn TTL và chu kỳ gia hạn

Không có một TTL phù hợp cho mọi workload. Chọn dựa trên thời gian tác vụ, độ trễ mạng/client, biến động scheduler/GC, Redis failover và tốc độ yêu cầu worker khác nhận công việc sau lỗi.

Một điểm bắt đầu minh họa:

| Tham số | Giá trị minh họa | Lý do |
|---|---:|---|
| Lease TTL | 30 giây | Cho phép worker chết thì khóa tự hết hạn trong thời gian có giới hạn |
| Renewal interval | 8 giây | Tạo nhiều cơ hội gia hạn trước deadline |
| Redis command timeout | 1 giây | Nhận biết thất bại nhanh, tùy mạng thực |
| Safety margin | 5 giây | Ngừng thao tác trước deadline khi không xác nhận được |
| Max wait to acquire | 10 giây | Tránh chờ khóa mãi |
| Retry jitter | 50–150 ms | Giảm nhiều worker thử lấy cùng thời điểm |

Các giá trị là **ví dụ**, không phải SLA hoặc mặc định Redis. Đo p99/p99.9 client round-trip time, thời gian pause dài nhất có thể chấp nhận, độ trễ scheduler và khả năng Redis chuyển primary. Nếu tác vụ có thể treo không giới hạn hoặc phải mất vài phút mới dừng được, tăng TTL đơn thuần chưa giải quyết an toàn; cần khả năng hủy tác vụ và/hoặc fencing.

### 7.1. Theo dõi thời gian bằng đồng hồ monotonic

Ở worker, nên dùng `System.nanoTime()` để đo khoảng thời gian đã trôi qua trong tiến trình; không lấy `System.currentTimeMillis()` để tính elapsed duration vì đồng hồ tường có thể chỉnh. Redis quản lý expiration theo cơ chế thời gian của server, nên không có đồng hồ monotonic chung để worker chứng minh chính xác lease còn hiệu lực qua mạng.

Một quy tắc bảo thủ: sau khi gửi acquire/renew, nếu thời gian round trip quá lâu hoặc quá sát thời điểm ước tính hết hạn, **không coi ACK muộn là bảo đảm vẫn còn đủ thời gian an toàn**. Xác nhận quyền trước phần việc quan trọng và thiết kế tác vụ có thể bị hủy ngay khi mất lease.

### 7.2. Tại sao gia hạn liên tục cũng có chi phí?

Heartbeat gửi nhiều lệnh Lua và giữ các key sống. Với 100.000 khóa đồng thời và chu kỳ 5 giây, riêng renew đã khoảng 20.000 ops/giây, chưa kể acquire/release và các ứng dụng khác. Trước khi dùng nhiều lease cho các công việc rất nhỏ, cân nhắc phân vùng queue, single consumer theo partition hoặc cơ chế cạnh tranh thấp hơn.

Nên đo **số khóa giữ đồng thời, renew/s, Redis CPU/latency, keyspace, timeout và thời gian chờ acquire**. Không dùng token hoặc resource ID thô làm label metrics.

## 8. Java với Spring Data Redis: acquire, renew và release

Ví dụ sau dùng `StringRedisTemplate` và `DefaultRedisScript<Long>`. Tập trung vào primitive truy cập Redis; ứng dụng phải bổ sung quản lý vòng đời heartbeat, deadline, cancellation và bảo vệ tài nguyên đích.

### 8.1. Lớp thao tác Redis

```java
import java.time.Duration;
import java.util.Collections;
import java.util.UUID;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class RedisLeaseLock {
    private static final String RENEW_LUA =
        "if redis.call('GET', KEYS[1]) == ARGV[1] " +
        "then return redis.call('PEXPIRE', KEYS[1], ARGV[2]) " +
        "else return 0 end";

    private static final String RELEASE_LUA =
        "if redis.call('GET', KEYS[1]) == ARGV[1] " +
        "then return redis.call('DEL', KEYS[1]) " +
        "else return 0 end";

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> renewScript = script(RENEW_LUA);
    private final DefaultRedisScript<Long> releaseScript = script(RELEASE_LUA);

    public RedisLeaseLock(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static DefaultRedisScript<Long> script(String text) {
        DefaultRedisScript<Long> result = new DefaultRedisScript<>();
        result.setScriptText(text);
        result.setResultType(Long.class);
        return result;
    }

    public String newToken() {
        return UUID.randomUUID().toString();
    }

    public boolean tryAcquire(String key, String token, Duration lease) {
        validate(key, token, lease);
        Boolean accepted = redis.opsForValue()
                .setIfAbsent(key, token, lease); // SET key token NX PX/EX
        return Boolean.TRUE.equals(accepted);
    }

    public boolean renew(String key, String token, Duration lease) {
        validate(key, token, lease);
        Long result = redis.execute(renewScript,
                Collections.singletonList(key),
                token, Long.toString(lease.toMillis()));
        return Long.valueOf(1L).equals(result);
    }

    public boolean release(String key, String token) {
        if (key == null || key.isBlank()
                || token == null || token.isBlank()) {
            throw new IllegalArgumentException("Missing lock identity");
        }
        Long result = redis.execute(releaseScript,
                Collections.singletonList(key), token);
        return Long.valueOf(1L).equals(result);
    }

    private static void validate(String key, String token, Duration lease) {
        if (key == null || key.isBlank()
                || token == null || token.isBlank()
                || lease == null
                || lease.toMillis() <= 0) {
            throw new IllegalArgumentException("Invalid lease parameters");
        }
    }
}
```

Phân biệt ba kết quả khi gọi phương thức:

- `tryAcquire(...) == true`: Redis xác nhận acquire thành công.
- `renew(...) == false`: script trả `0` (không còn là chủ) trong chế độ gọi bình thường. Worker phải chuyển trạng thái `LOST`.
- Exception như Redis timeout, kết nối lỗi, serialization hoặc script lỗi: **không phải cùng nghĩa** với `false`. Cần ghi nhận `UNKNOWN`/failure và ngừng các thao tác quan trọng trong lúc xác nhận không đủ.

Ví dụ rút gọn dùng API Spring Data Redis phổ biến. Tùy phiên bản Spring, Redis client và cấu hình serializer, cần kiểm thử kiểu trả về và timeout. `Boolean.TRUE.equals(null)` trả `false`; khi pipeline/transaction làm lệnh trả `null`, không được coi đó là bằng chứng “khóa đang được worker khác giữ” nếu thực ra chưa biết kết quả. Không sử dụng thao tác lease trong pipeline/transaction ứng dụng thiếu xác nhận độc lập.

### 8.2. Điều phối heartbeat và hủy công việc

Một phác thảo sử dụng `ScheduledExecutorService`:

```java
String key = "lock:invoice:{482}";
Duration ttl = Duration.ofSeconds(30);
String token = leaseLock.newToken();

if (!leaseLock.tryAcquire(key, token, ttl)) {
    return; // Công việc sẽ thử lại theo scheduler của ứng dụng.
}

AtomicBoolean leaseLost = new AtomicBoolean(false);

ScheduledFuture<?> heartBeat = scheduler.scheduleAtFixedRate(() -> {
    if (leaseLost.get()) return;
    try {
        if (!leaseLock.renew(key, token, ttl)) {
            leaseLost.set(true);
            workCancellation.requestStop(); // hợp đồng hủy của ứng dụng
        }
    } catch (RuntimeException e) {
        leaseLost.set(true); // fail closed với thao tác quan trọng
        workCancellation.requestStop();
        metrics.renewFailure("invoice");
    }
}, 8, 8, TimeUnit.SECONDS);

try {
    workCancellation.throwIfStopped();
    // Xử lý có thể hủy được; trước mỗi bước có side effect,
    // xác minh quyền ở tầng có thẩm quyền hoặc dùng fencing.
    processInvoiceWithIdempotencyAndFence(482, workCancellation);
} finally {
    leaseLost.set(true);
    heartBeat.cancel(false);
    try {
        leaseLock.release(key, token);
    } catch (RuntimeException e) {
        metrics.releaseFailure("invoice");
        // Không DEL key trực tiếp; TTL sẽ giải phóng khi đến hạn.
    }
}
```

Đây là **phác thảo tích hợp**, không phải chương trình độc lập chạy ngay: `scheduler`, `workCancellation`, `metrics` và `processInvoiceWithIdempotencyAndFence` là thành phần ứng dụng cần xây dựng. Ngoài ra:

1. `scheduleAtFixedRate` có thể bị trễ khi pool bận hoặc JVM pause; cần đo lịch thực và thời điểm ACK cuối cùng, không giả định callback luôn chạy mỗi 8 giây.
2. `cancel(false)` không đợi callback đang chạy kết thúc. Tín hiệu `leaseLost` phải chặn mọi renew mới; callback đang chạy hoặc request đã bay vẫn có thể đến Redis. Token riêng và so sánh tại server giúp hạn chế tác động nhầm, nhưng phải quản lý đóng vòng đời thật.
3. Kiểm tra `leaseLost` ở Java là cơ chế **phát hiện sớm**, không phải rào chắn atomic với transaction database; worker có thể mất lease ngay sau kiểm tra.
4. Nếu cần thao tác bên ngoài không thể hủy (gửi tiền, gọi API chuyển trạng thái), cần idempotency, fencing hoặc cơ chế loại trừ tại tài nguyên có thẩm quyền.
5. Worker không được im lặng tiếp tục xử lý sau khi heartbeat báo thất bại. Tùy hợp đồng, trả lại job để retry hoặc dừng ở checkpoint an toàn.

### 8.3. Quy tắc cho worker mới

Worker B chỉ nhận job khi `SET NX PX` thành công. Worker B cần có **token mới**, ngay cả khi cùng JVM hoặc cùng tên máy với A. Nếu B được yêu cầu xử lý một job có thể đã chạy nửa chừng, công việc phải an toàn khi retry, ví dụ ghi idempotency key vào database hoặc kiểm tra trạng thái job trước khi gửi side effect.

Không dùng Redis lock làm bằng chứng duy nhất rằng một email chỉ được gửi một lần hoặc một khoản tiền chỉ được ghi nhận một lần. Các hiệu ứng này cần cơ chế idempotency/unique constraint ở nguồn nghiệp vụ.

## 9. Timeline nguy hiểm: chủ cũ tỉnh lại sau khi lease hết hạn

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    participant D as Database
    A->>R: SET lock token=A NX PX 30000
    R-->>A: OK
    A->>D: Bắt đầu tính toán
    Note over A: GC pause hơn 30 giây
    Note over R: TTL hết hạn, key bị loại bỏ
    B->>R: SET lock token=B NX PX 30000
    R-->>B: OK
    B->>D: Thao tác với tài nguyên
    Note over A: A tiếp tục từ điểm pause
    A->>R: compare-and-renew token=A
    R-->>A: 0 (không còn là chủ)
    A->>R: compare-and-DEL token=A
    R-->>A: 0 (không xóa khóa B)
    Note over A,D: A vẫn có thể gây side effect nếu code không dừng đúng
```

Các Lua script trên bảo vệ key Redis của B không bị A kéo dài TTL hoặc xóa nhầm. Nhưng chúng **không tự hủy** các request DB/API mà A đã gửi hoặc vẫn chuẩn bị gửi. A có thể đọc xong dữ liệu, bị pause, rồi tỉnh lại và commit trong khi B đang xử lý.

Đây là ranh giới quan trọng:

- **Owner token** trả lời: “Ai được phép sửa/xóa key khóa tại Redis ngay lúc lệnh chạy?”
- **Fencing token** trả lời: “Thao tác của phiên khóa này có mới hơn mọi phiên đã được chấp nhận trước đó tại tài nguyên cần bảo vệ hay không?”

Hai token giải quyết hai lớp vấn đề khác nhau; token ngẫu nhiên **không mang thứ tự** nên không thể tự đóng vai trò fencing token.

## 10. Fencing token cho công việc cần tính đúng đắn mạnh hơn

### 10.1. Ý tưởng

Mỗi lần chiếm quyền được cấp một **số thứ tự tăng đơn điệu** từ hệ thống có thẩm quyền. Ví dụ:

```text
Worker A lấy lock → fence = 101
Lease A hết hạn.
Worker B lấy lock → fence = 102
Database chấp nhận thao tác từ B ở fence 102.
A tỉnh lại, gửi lệnh gắn fence 101 → database từ chối.
```

Tài nguyên đích phải **thực thi kiểm tra fence**. Nếu chỉ tạo một số thứ tự nhưng database/API không kiểm tra, fencing không giúp gì.

Ví dụ một bảng có phiên bản quyền thao tác:

```sql
CREATE TABLE report_state (
    report_id BIGINT PRIMARY KEY,
    highest_fence BIGINT NOT NULL DEFAULT 0,
    result_json JSONB
);
```

Một điều kiện minh họa cho thao tác ghi:

```sql
UPDATE report_state
SET result_json = :result,
    highest_fence = :incoming_fence
WHERE report_id = :report_id
  AND highest_fence <= :incoming_fence;
```

Nếu record đã chấp nhận fence 102, thao tác với fence 101 có `affected_rows = 0` và bị loại. Dấu `<=` cho phép thao tác lặp trong **cùng phiên** nếu hợp đồng cho phép; muốn ngăn side effect lặp hoặc ghi theo thứ tự bên trong một phiên phải bổ sung operation ID/version và ràng buộc nghiệp vụ. Nếu dùng `<` thay vì `<=`, chỉ ghi một lần trên cùng fence; phải phù hợp cách chia thao tác.

**Giới hạn rất quan trọng:** ví dụ SQL chỉ từ chối A **sau khi** fence 102 đã được ghi vào `highest_fence`. Nếu B vừa lấy lock nhưng chưa đăng ký fence 102 ở nguồn, thao tác cũ với fence 101 có thể vẫn được chấp nhận. Hệ thống cần thiết kế bước **đăng ký/cấp fence có thẩm quyền** trước khi cho phép các thao tác được bảo vệ, hoặc dùng transaction/row lock ở database để đảm bảo trình tự tương ứng. Fencing không phải một dòng `WHERE` thần kỳ cho mọi race.

### 10.2. Lấy fencing token ở đâu?

- Database sequence hoặc transaction tại nguồn có thẩm quyền có thể cung cấp thứ tự tăng bền vững.
- Một dịch vụ cấp thứ tự có bảo đảm nhất quán phù hợp có thể cấp fence.
- Redis `INCR` trên **một primary hoạt động bình thường** tạo số tăng cho lệnh đó, nhưng khi failover từ replication bất đồng bộ, trạng thái counter có thể chưa được copy sang primary mới. **Không tự coi Redis `INCR` + failover là sequence tăng bền vững toàn hệ thống.**
- Phải liên kết đúng fence với lần acquire được xác nhận, không lấy số thứ tự trước khi chắc chắn giữ quyền rồi suy diễn rằng quyền đó được cấp.

Trong hệ thống mà quyết định quan trọng đã nằm trong một database, dùng constraint, optimistic locking, transaction hoặc row-level lock trực tiếp ở database thường rõ và dễ kiểm chứng hơn việc tạo thêm một giao thức Redis lock + fence phức tạp.

## 11. Lỗi mạng, failover và giới hạn bảo đảm của Redis lock

### 11.1. Acquire timeout: có thể đã lấy khóa nhưng không có ACK

```text
A: gửi SET NX PX
Redis: ghi khóa thành công
Mạng: làm mất response
A: nhận timeout
```

A không được bắt đầu công việc, vì không có xác nhận acquire đáng tin. Redis có thể giữ một key mồ côi đến hết TTL; đây là đánh đổi giữa an toàn và khả dụng. Việc A tự kiểm tra `GET` thấy token có thể giúp chẩn đoán, nhưng sau kiểm tra lease vẫn có thể hết hạn hoặc failover; với thao tác quan trọng, nên yêu cầu một phiên acquire mới có xác nhận và áp các biện pháp bảo vệ bổ sung.

### 11.2. Renew timeout: không biết liệu lease đã được kéo dài

```text
A: gửi Lua compare-and-renew
Redis: có thể đã đặt lại TTL
Mạng: mất response
A: không biết kết quả
```

Để bảo vệ thao tác quan trọng, A nên chuyển sang trạng thái không chắc quyền, hủy/hoãn các side effect chưa commit và chỉ tiếp tục theo cơ chế xác nhận được thiết kế rõ. Retry với cùng token bằng script có thể an toàn với khóa Redis, nhưng **không xóa** khoảng thời gian A không biết mình còn giữ quyền hay không.

### 11.3. Release timeout: không được dùng DEL trần để “dọn”

Script release có thể đã chạy. Nếu không nhận ACK, có thể retry bằng **cùng token cũ** khi hợp đồng và ngân sách thời gian cho phép; Redis chỉ xóa nếu token còn khớp. Không tự chuyển sang `DEL key` hoặc admin flush để “chắc chắn giải phóng”.

### 11.4. Redis replication và failover có thể làm mất lock

Redis replication thông thường là bất đồng bộ. Một lệnh acquire được primary xác nhận nhưng chưa tới replica có thể bị mất nếu primary chết và replica chưa có lệnh đó được nâng lên. Một worker khác có thể lấy key trên primary mới trong khi worker cũ vẫn tin mình giữ lease. Cả hai có thể chạy đồng thời.

Redis AOF/RDB, Sentinel hoặc Cluster hỗ trợ vận hành/khả năng phục hồi theo cấu hình nhưng không đồng nghĩa có bảo đảm khóa nhất quán mạnh trong mọi failure scenario. Redis `WAIT` hoặc `WAITAOF` có thể tăng mức xác nhận theo phiên bản và thiết lập, nhưng không biến mô hình replication bất đồng bộ thành một giao thức đồng thuận có bảo đảm linearizability tổng quát.

**Khi cần bảo đảm chặt:** cân nhắc locking/transaction tại database có thẩm quyền, một hệ thống coordination có ngữ nghĩa lease/consensus phù hợp, hoặc resource-level fencing thật sự. Các lựa chọn đều cần đánh giá trade-off, giả định lỗi, tính sẵn sàng và chi phí vận hành.

### 11.5. Phân biệt Redlock với primitive của bài

Redlock là một thuật toán dùng nhiều Redis instance độc lập nhằm đạt một số mục tiêu coordination trong mô hình lỗi nhất định. Bài này trình bày **một primary Redis** với token và Lua. Không được tuyên bố an toàn tương đương Redlock hoặc một consensus service chỉ vì đã có TTL và compare-and-delete.

Bất kỳ lựa chọn nào cho thao tác có hậu quả lớn đều phải có phân tích về clock, network partition, pause và failover; nếu không chấp nhận stale worker ghi đè thì cần fencing/kiểm soát tại nguồn.

## 12. Các phép thử thực hành trong sandbox

Bài kiểm tra nên chạy trên Redis sandbox. Ví dụ lệnh shell giúp quan sát primitive; không dùng dữ liệu production.

### 12.1. Kiểm tra A không thể release khóa B

Hai phiên giả lập dùng cùng key nhưng token khác:

```bash
KEY='lock:demo:{invoice-482}'
A="$(uuidgen)"
B="$(uuidgen)"

# A lấy lease 1,5 giây.
redis-cli SET "$KEY" "$A" NX PX 1500
# Kỳ vọng: OK.

# Mô phỏng A bị pause quá TTL.
sleep 2

# B lấy lease mới.
redis-cli SET "$KEY" "$B" NX PX 30000
# Kỳ vọng: OK.

# A cố giải phóng: phải trả 0, không ảnh hưởng B.
redis-cli EVAL \
  "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" \
  1 "$KEY" "$A"

# Kiểm chứng khóa vẫn thuộc B.
redis-cli GET "$KEY"

# B giải phóng: trả 1.
redis-cli EVAL \
  "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" \
  1 "$KEY" "$B"
```

Kết quả mong muốn: A release trả `0`, `GET` trả đúng token B trước khi B release, sau khi B release thì `GET` trả nil. Nếu tại bước `SET` của B không nhận `OK`, kiểm tra môi trường đã có key từ lần test cũ hay chưa; dùng key sandbox mới và không chạy `FLUSHALL`.

### 12.2. Kiểm tra A không thể gia hạn khóa B

```bash
KEY='lock:demo:{renew-482}'
A="$(uuidgen)"
B="$(uuidgen)"

redis-cli SET "$KEY" "$A" NX PX 1200
sleep 2
redis-cli SET "$KEY" "$B" NX PX 30000

# Token cũ của A không được kéo dài lease B.
redis-cli EVAL \
  "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('PEXPIRE',KEYS[1],ARGV[2]) else return 0 end" \
  1 "$KEY" "$A" 60000

redis-cli GET "$KEY"
redis-cli PTTL "$KEY"
```

Kết quả kỳ vọng: renew của A trả `0`, owner vẫn là B; TTL không bị đổi thành 60 giây bởi A. Do thời gian chạy lệnh có biến động, không kiểm thử bằng cách yêu cầu PTTL bằng đúng một số tuyệt đối; đo ngưỡng phù hợp.

### 12.3. Kiểm tra renew của chủ hợp lệ

```bash
KEY='lock:demo:{renew-owner}'
A="$(uuidgen)"
redis-cli SET "$KEY" "$A" NX PX 10000
sleep 2

redis-cli EVAL \
  "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('PEXPIRE',KEYS[1],ARGV[2]) else return 0 end" \
  1 "$KEY" "$A" 30000

redis-cli PTTL "$KEY"
```

Script phải trả `1` nếu lease A còn sống; `PTTL` gần 30.000 ms nhưng sẽ giảm theo thời gian. Nếu trả `0`, đã mất lease hoặc dùng sai token; không tiếp tục xem mình là chủ.

### 12.4. Thử lỗi mạng, pause và restart

Trong môi trường Docker/testcontainers dành riêng cho test, dựng hai worker độc lập và bộ kiểm thử tiêm lỗi:

| Kịch bản | Cách tạo | Kết quả đúng |
|---|---|---|
| A bị pause dài hơn lease | Chặn luồng hoặc pause process test | B có thể acquire sau TTL; A renew/release không đụng B |
| Redis timeout lúc acquire | Chặn response sau khi lệnh tới server | A không bắt đầu công việc khi chưa có ACK |
| Redis timeout lúc renew | Chặn response heartbeat | A đánh dấu UNKNOWN/LOST theo deadline, ngừng side effect |
| Redis timeout lúc release | Mất ACK | Retry compare-and-delete cùng token không xóa owner khác |
| B lấy khóa sau A | Chờ A hết TTL rồi B acquire | Token mới B duy trì quyền riêng |
| Restart Redis không lưu key | Restart sandbox với persistence tùy test | Hệ thống nhận diện mất lock, không tự tin giữ lease cũ |
| Failover Redis có replication lag | Thử cluster staging | Phát hiện khả năng duplicate owner, fencing bảo vệ nguồn |
| Tác vụ DB dài hơn lease | Giữ transaction/công việc lâu | Từ chối stale writer hoặc có rollback/compensation phù hợp |
| Nhiều renew đồng thời | Cố ý tạo callback overlap | Điều phối không cho stale callback kéo dài session khác |

**Không** cố tình phá kết nối hoặc failover Redis production trong bài tập. Một test PASS phải bao gồm kiểm tra dữ liệu mục tiêu cuối cùng, không chỉ kết quả của lệnh Redis.

## 13. Tiêu chí kiểm thử trong Java

Các test có thể dùng `CountDownLatch`, `CyclicBarrier` hoặc một fake clock ở lớp ứng dụng kết hợp Redis thật cho primitive. TTL Redis vẫn chạy theo đồng hồ server nên một test kiểm tra hết hạn cần chấp nhận biến động nhỏ hoặc kiểm soát thời điểm.

Ví dụ bài test kết hợp:

```text
Given:
  Worker A có token A, giữ lock với TTL ngắn.
When:
  A bị pause cho tới khi key hết TTL.
  Worker B acquire thành công với token B.
  A gọi renew(key, token A) và release(key, token A).
Then:
  Cả renew và release của A đều trả false/0.
  Redis vẫn chứa token B.
  B có thể renew và release key bình thường.
  A không commit thêm công việc được bảo vệ.
```

Bài test đầu tiên chỉ chứng minh compare-and-* ở Redis. Bài test tiếp theo cần mô phỏng A đã bắt đầu một database transaction, bị pause, B giành quyền và commit thao tác mới; kiểm tra transaction/cơ chế fencing của A bị từ chối. Nếu nguồn không có điều kiện version/fence, test có thể cho thấy dữ liệu bị ghi đè, và đó là lỗi thiết kế cần giải quyết.

### Các assertion quan trọng

- `SET NX PX` chỉ cho **một** token nhận `OK` trong điều kiện Redis primary khỏe.
- Renew/release bằng token sai luôn trả `0` và không sửa TTL/value của chủ hiện tại.
- Renew đúng chủ khi còn hạn trả `1` và kéo dài TTL tương ứng.
- Khóa cũ hết hạn không làm worker cũ có quyền tiếp tục.
- Không có side effect nghiệp vụ trùng lặp khi retry job.
- Timeout Redis và nil/mismatch được phân biệt trong telemetry.
- Key khóa không bao giờ tồn tại mãi không TTL do code acquire bình thường.
- Cơ chế cancellation/fencing ngăn thao tác muộn hoặc phát hiện nó theo policy.

## 14. Quan sát trong vận hành và runbook xử lý sự cố

Một số metric nên có ở Java:

| Metric | Phép đo | Ý nghĩa |
|---|---|---|
| `lock_acquire_attempt_total` | Số lần thử acquire theo nhóm job | Mức cạnh tranh |
| `lock_acquire_success_total` | Số lần nhận `OK` | Công việc nhận được quyền |
| `lock_acquire_timeout_total` | Lỗi/timeout lúc acquire | Khả năng tiếp cận Redis |
| `lock_wait_duration_seconds` | Histogram thời gian đợi khóa | Tail latency chờ |
| `lock_renew_total{outcome}` | `SUCCESS` / `OWNER_MISMATCH` / `ERROR` | Lease có ổn định không |
| `lock_lease_lost_total` | Số phiên bị coi là mất quyền | Rủi ro stale worker |
| `lock_release_total{outcome}` | `DELETED` / `NOT_OWNER` / `ERROR` | Hiệu quả dọn lock |
| `lock_held_duration_seconds` | Thời gian ứng dụng giữ lease | So với TTL và thời gian job |
| `lock_work_cancel_total` | Tác vụ bị dừng do mất lease | Khả năng hủy đúng |
| `protected_write_rejected_total` | Ghi bị từ chối do version/fence | Stale writer được chặn |

Dùng label `job_type`, `service` và `outcome` với tập giá trị nhỏ; không đưa token, job ID, user ID hoặc lock key thô vào nhãn metric. Log chi tiết có thể chứa mã correlation đã giảm nhạy cảm theo chính sách truy vết.

Redis `INFO stats`, `INFO memory` và `LATENCY LATEST` giúp nhận biết áp lực tổng thể nhưng **không cho biết worker cụ thể đang giữ một khóa**. Nếu cần điều tra, xem `GET`/`PTTL` của đúng key tại môi trường được phép, kết hợp log từ chủ sở hữu. Không quét `KEYS lock:*` trên Redis production có keyspace lớn.

### Runbook khi công việc bị treo hoặc khóa liên tục bị tranh chấp

1. **Xác định tài nguyên:** job key, service và lần acquire gần nhất; quan sát số worker đang thử.
2. **Kiểm tra TTL và chủ:** trên key cụ thể xem `PTTL` và token (không lộ token ra log công khai); `PTTL=-1` là dấu hiệu thiếu expiration.
3. **Xác nhận trạng thái worker:** có pause, GC, network timeout hoặc callback heartbeat ngừng không; xem metric renew và timestamp ACK cuối.
4. **Bảo vệ dữ liệu nguồn:** nếu xuất hiện hai worker cùng thao tác, tạm dừng job, kiểm tra idempotency và trạng thái transaction/side effect.
5. **Phục hồi có kiểm soát:** cho lease hết hạn hoặc dùng cơ chế administrative recovery đã được thiết kế. Tránh `DEL` thủ công trên production khi chưa biết chủ; việc ép xóa có thể mở cửa cho worker thứ ba chạy đồng thời.
6. **Đối soát:** kiểm tra output job, event gửi, database version/fence và các thao tác được retry.
7. **Khắc phục:** điều chỉnh TTL/renew interval, resource fencing, cancellation, số worker, timeout và bổ sung test tái lập.

Không nên tự động tăng TTL vô hạn để “chữa” các lock bị mất. TTL dài khiến job bị treo khó nhận lại; TTL ngắn khiến worker dễ mất quyền khi pause. Thiết kế phải dựa trên đo đạc và yêu cầu thời gian recovery.

## 15. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| `SETNX` rồi `EXPIRE` tách rời | Crash giữa hai lệnh để lại khóa không TTL | `SET key token NX PX ttl` |
| Dùng hostname/PID làm token | Dễ trùng giữa nhiều lần acquire | Token ngẫu nhiên mới cho **mỗi** lease |
| `GET` rồi `DEL` | Race xóa nhầm khóa của chủ mới | Lua compare-and-delete atomic |
| `PEXPIRE` trần | Chủ cũ gia hạn khóa chủ mới | Lua compare-and-pexpire |
| Xem timeout là false chắc chắn | Lệnh có thể đã thành công nhưng mất ACK | Trạng thái UNKNOWN, fail closed |
| Renew `0` nhưng vẫn xử lý | Worker tiếp tục sau khi mất quyền | Đánh dấu LOST, cancel và chặn side effect |
| Tin rằng boolean `held` ở Java luôn đúng | JVM pause, TTL hết và worker khác acquire | Theo dõi deadline + fencing ở nguồn khi cần |
| Dùng token UUID làm fencing number | Token không có thứ tự | Cấp số tăng đơn điệu ở nguồn đáng tin |
| Dùng `INCR` rồi giả định failover vẫn monotonic | Replication bất đồng bộ có thể mất counter | Nguồn fence có bảo đảm phù hợp |
| Kiểm tra fence nhưng không lưu tại tài nguyên | Không ngăn stale write | Áp điều kiện atomic ở database/resource |
| Khóa Redis thay cho idempotency API | Retry job vẫn có thể tạo side effect lặp | Unique operation ID/constraint/transaction |
| Tất cả job dùng chung key | Tranh chấp vô ích và throughput thấp | Key theo tài nguyên thực sự cần loại trừ |
| Reentrant lock không có thiết kế | Cùng thread lấy lại tạo deadlock hoặc nhầm chủ | Nếu cần reentrancy, thiết kế rõ count/owner/session |
| Tăng TTL vô hạn khi job chạy lâu | Khóa treo lâu sau crash | Renewal có deadline và recovery |
| Dùng `FLUSHALL` khi khóa bị kẹt | Xóa dữ liệu khác, tạo tác vụ chạy trùng | Runbook kiểm tra phạm vi, owner và tác động |

## 16. Bài tập thực hành

### Bài tập A — Phân tích race khi giải phóng

Một khóa TTL 5 giây do A giữ. Ở giây 4,99 A thực hiện `GET` và thấy token A. Đúng giây 5 khóa hết hạn. B lấy khóa mới; sau đó A gọi `DEL`.

Hãy mô tả kết quả với GET-then-DEL và với Lua compare-and-delete. Tại sao so sánh trước khi gửi lệnh `DEL` là không đủ? Nếu A không nhận ACK của script release, cách retry nào phù hợp?

### Bài tập B — Gia hạn theo chủ

Thiết kế test với `LEASE_MS=3000`:

1. A acquire với token A.
2. Sau 1 giây, A renew; quan sát `PTTL`.
3. Cho A ngừng renew đến khi khóa hết hạn.
4. B acquire với token B.
5. A renew bằng token cũ, xác nhận trả `0` và `PTTL` của B không bị đặt lại bởi A.
6. B release, A release lần nữa; cả hai không được xóa sai phiên lock.

Ghi rõ các phép đo có thể dao động theo thời gian, và các điều kiện nào không được giả định tuyệt đối.

### Bài tập C — Tác vụ dài hơn TTL và fencing

Hai worker cùng xử lý báo cáo của một khách hàng. A có lease TTL 20 giây và fence 41, bị pause 30 giây. B có fence 42, hoàn thành báo cáo và cập nhật DB. A tỉnh lại và định ghi kết quả cũ.

Hãy thiết kế bảng dữ liệu, điểm tạo fence có thẩm quyền, điều kiện atomic ngăn A ghi đè, cùng trường hợp B mới acquire nhưng **chưa** cập nhật fence tại DB. Đưa ra một test chứng minh xử lý đúng cả hai lịch sự kiện.

### Bài tập D — Tính tải heartbeat

Một hệ thống có 50.000 khóa đồng thời, TTL 30 giây, renew mỗi 10 giây. Tính số renew/s trung bình do heartbeat trong trạng thái ổn định, chưa tính retry. Nếu mỗi lần renew là một Redis script, hãy giải thích vì sao cần đo cả Redis CPU, round-trip p99, đường mạng và thời gian queue ở Java.

*Kết quả kiểm tra:* `50.000 / 10 = 5.000 renew/s` trung bình, có thể burst cao hơn nhiều nếu các worker căn lịch đồng thời.

### Bài tập E — Chọn kiến trúc

So sánh ba cách cho job tính toán lại thống kê không quá quan trọng và một job phát hành khoản hoàn tiền:

- Redis lease + compare-and-release và retry.
- Redis lease + fencing/version ở database.
- Claim/row lock/transaction và unique constraint ở database.

Với mỗi loại job, hãy nêu failure model, yêu cầu thứ tự, tác động của một worker cũ sau TTL và bằng chứng test cần có trước khi dùng production.

## 17. Câu hỏi tự kiểm tra

1. Vì sao `SET key token NX PX ttl` tốt hơn `SETNX` rồi `PEXPIRE`?
2. Token nhận diện chủ sở hữu nên sinh theo worker ID hay mỗi lần acquire?
3. Tại sao `GET` rồi `DEL` vẫn có thể xóa nhầm khóa?
4. Lua compare-and-delete trả `0` có nghĩa gì?
5. Vì sao `PEXPIRE` trần là một sai lầm khi lease đã chuyển chủ?
6. Khi renew timeout, worker có được coi lease còn hiệu lực chắc chắn không?
7. Có phải cứ renew trước 1/3 TTL là sẽ không bao giờ mất lease?
8. Vì sao `AtomicBoolean leaseLost` không chặn được mọi stale write ở database?
9. Fencing token khác owner token ở điểm nào?
10. Vì sao fencing cần được **tài nguyên đích** kiểm tra và lưu lại?
11. Một Redis `INCR` có bảo đảm số tăng xuyên mọi failover không?
12. Redis replication/AOF/Sentinel giải quyết được loại lỗi nào và không giải quyết loại nào?
13. Những trường hợp nào nên dùng transaction/row lock ở database thay cho Redis lock?
14. Vì sao cần idempotency ngay cả khi chỉ một worker có thể giữ lease tại một thời điểm trong điều kiện khỏe?
15. Tại sao cần tính tổng tải heartbeat của nhiều khóa, không chỉ latency của một lệnh Lua?

## Tài liệu tham khảo

- Redis, *SET*: https://redis.io/docs/latest/commands/set/
- Redis, *PEXPIRE*: https://redis.io/docs/latest/commands/pexpire/
- Redis, *DEL*: https://redis.io/docs/latest/commands/del/
- Redis, *EVAL*: https://redis.io/docs/latest/commands/eval/
- Redis, *PTTL*: https://redis.io/docs/latest/commands/pttl/
- Redis, *Distributed locks with Redis*: https://redis.io/docs/latest/develop/use/patterns/distributed-locks/
- Redis, *Replication*: https://redis.io/docs/latest/operate/oss_and_stack/management/replication/
- Spring Data Redis, *Redis scripting*: https://docs.spring.io/spring-data/redis/reference/redis/scripting.html/

> **Điểm cần nhớ:** Mỗi lần lấy lease phải có token riêng và TTL được đặt nguyên tử. Gia hạn dùng **so sánh token rồi `PEXPIRE`**, giải phóng dùng **so sánh token rồi `DEL`** trong cùng Lua script. Hai thao tác đó giữ an toàn cho **key khóa** khi owner thay đổi, nhưng muốn ngăn worker cũ gây side effect sau khi TTL hết cần thêm cancellation, idempotency và khi phù hợp là fencing được kiểm tra ở tài nguyên có thẩm quyền.
