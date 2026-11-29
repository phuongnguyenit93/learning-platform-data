# Khóa phân tán với SET NX PX và mã chủ sở hữu trong Redis

Khi một ứng dụng Java chạy nhiều instance, một đoạn `synchronized` hoặc `ReentrantLock` chỉ bảo vệ các thread **trong cùng một tiến trình**. Hai pod có thể cùng thực hiện một tác vụ lên một tài nguyên dù từng pod đều đã khóa cục bộ. Redis có thể làm điểm phối hợp đơn giản bằng cách lưu một khóa với thời hạn tự hết hạn, nhưng cần hiểu chính xác khóa này bảo đảm điều gì và thất bại ở đâu.

Bài học thuộc chương **Mẫu ứng dụng** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Kiến thức về String, TTL, các lệnh nguyên tử, Lua script, Java client, replication và Redis Cluster được kết hợp thành mẫu **lease-based distributed lock**: giành khóa bằng `SET key token NX PX milliseconds`; kết thúc bằng thao tác **so sánh token rồi mới xóa**; giới hạn thời gian sở hữu bằng TTL.

Sau bài học, người học có thể:

- Nêu sự khác nhau giữa mutex cục bộ, khóa phân tán và lease có thời hạn.
- Giải thích đúng ngữ nghĩa của `NX`, `PX`, mã chủ sở hữu (owner token) và thao tác giải phóng nguyên tử.
- Viết Java/Spring Data Redis để thử giành khóa, xử lý không giành được và giải phóng an toàn.
- Nhận diện các lỗi do timeout, xử lý lâu hơn TTL, pause JVM, Redis failover hoặc client mất kết nối.
- Đánh giá khi nào khóa Redis chỉ đủ làm cơ chế phối hợp best-effort và khi nào phải dùng **fencing token** hoặc cơ chế nhất quán mạnh hơn.

## 1. Bài toán: nhiều instance cùng xử lý một tài nguyên

Giả sử dịch vụ Java có bốn instance. Tất cả chạy job tính lại cache `catalog:summary` mỗi 30 giây. Nếu cùng chạy, mỗi instance đọc database, tính toán rồi ghi cùng một key Redis. Kết quả có thể vẫn đúng, nhưng hệ thống tốn gấp bốn lần I/O; trong trường hợp có bước gọi API tính phí hoặc thay đổi dữ liệu, chạy trùng còn có hậu quả nghiệp vụ.

```mermaid
flowchart TD
    A["Instance A"] -->|"SET lock NX PX"| R["Redis"]
    B["Instance B"] -->|"SET lock NX PX"| R
    C["Instance C"] -->|"SET lock NX PX"| R
    R -->|"OK: A giữ lease"| W["A thực hiện tác vụ"]
    R -->|"nil: B/C không được khóa"| S["B/C bỏ qua hoặc thử lại có giới hạn"]
    W --> U["So sánh owner token rồi DEL"]
    U --> R
```

Để đánh giá thiết kế, phân biệt ba mục tiêu:

| Mục tiêu | Ý nghĩa | Mức Redis lock một primary có thể hỗ trợ |
|---|---|---|
| **Mutual exclusion trong lúc lease còn hiệu lực** | Không có hai yêu cầu `SET ... NX` thành công đồng thời trên cùng key tại một primary. | Có, khi thao tác được xử lý trên cùng một primary và trạng thái không bị mất. |
| **Tự phục hồi khi chủ sở hữu chết** | Khi tiến trình giữ khóa ngừng hoạt động, khóa sẽ hết hạn để tiến trình khác giành được. | Có, nhờ TTL/lease; cần tính độ trễ và khả năng tiến trình cũ tiếp tục chạy. |
| **Không bao giờ có hai tác vụ tạo tác dụng phụ xung đột** | Dù pause JVM, đứt mạng, failover, rollback dữ liệu hay thao tác ngoài Redis. | **Không thể suy ra chỉ từ `SET NX PX`.** Cần biện pháp ở tài nguyên đích, chẳng hạn fencing/version hoặc transaction của nguồn authoritative. |

Redis lock phù hợp để **giảm chạy trùng công việc có thể thực hiện lại**. Với số dư, quyết toán, hàng tồn kho hay job làm thay đổi trạng thái không thể lặp, phải đặt bảo đảm chính xác tại hệ thống nghiệp vụ.

## 2. Cú pháp SET NX PX và ý nghĩa lease

Cú pháp trọng tâm:

```redis
SET lock:catalog:summary "unique-owner-token" NX PX 15000
```

| Thành phần | Vai trò |
|---|---|
| `lock:catalog:summary` | Tên key đại diện cho **một tài nguyên**, cần thống nhất giữa mọi instance. |
| `unique-owner-token` | Token ngẫu nhiên mới cho **mỗi lần thử giành khóa**, dùng để nhận diện đúng lần sở hữu. |
| `NX` | Chỉ đặt giá trị nếu key chưa tồn tại; tạo thao tác tranh quyền nguyên tử tại Redis. |
| `PX 15000` | Đặt hạn sống 15.000 mili giây cùng thao tác `SET`; hết hạn thì Redis có thể bỏ key. |

Redis trả:

- `OK`: khóa đã được giành trên primary nhận lệnh.
- `nil`: key đang tồn tại, chưa giành được; ứng dụng có thể bỏ qua hoặc thử lại có giới hạn.
- Lỗi kết nối/timeout: **chưa biết chắc lệnh có được áp dụng hay không**. Redis có thể đã nhận `SET` nhưng client mất phản hồi.

Không dùng trình tự `SETNX` rồi `PEXPIRE` thành hai lệnh độc lập:

```text
SETNX key owner  → thành công
Process chết ngay tại đây
PEXPIRE key 15000 → không được gọi
```

Khi ấy khóa có thể tồn tại vô thời hạn nếu không có tác nhân khác xóa. `SET key token NX PX ttl` kết hợp điều kiện tạo khóa và TTL trong **cùng lệnh nguyên tử**, tránh cửa sổ này.

### 2.1. Chọn token như thế nào?

Token phải **khó đoán và không bị dùng lại**, ví dụ UUID v4 được tạo mới trong từng lần `tryAcquire` bằng nguồn ngẫu nhiên phù hợp. Mục tiêu chính là tránh hai lần sở hữu có cùng value, từ đó ngăn một chủ sở hữu cũ vô tình xóa khóa mới.

Không dùng:

```text
"locked"
"worker-a"                 # tên instance có thể giành nhiều lease khác nhau
"job-1"                    # cùng tên job không định danh một lần sở hữu
System.currentTimeMillis()  # có thể trùng, dễ dự đoán
```

Một instance phải tạo **token khác** khi giành lại cùng key sau khi khóa hết hạn. Token được giữ cục bộ ở đối tượng handle và chỉ truyền đến thao tác release. Không dùng token owner như mật khẩu cho Redis, cũng không coi token ngẫu nhiên là **fencing token** có thứ tự.

### 2.2. TTL là lease, không phải lời hứa task đã dừng

Nếu đặt `PX 15000`, sau khoảng 15 giây Redis có thể xóa key, ngay cả khi thread Java đã giành khóa vẫn đang làm việc. JVM có thể bị stop-the-world GC, máy bị treo, mạng chậm, database trả về muộn hoặc công việc lâu hơn dự kiến.

Vì vậy:

> **Hết TTL nghĩa là quyền ưu tiên phối hợp trên Redis đã kết thúc; không có nghĩa tiến trình cũ bị dừng hay không thể tiếp tục ghi.**

Chọn TTL dựa trên p99/p99.9 của thao tác, các pause/runtime delay và biên an toàn, đồng thời theo dõi tỷ lệ tác vụ vượt TTL. TTL dài khiến lần phục hồi sau crash chậm; TTL ngắn khiến nhiều chủ sở hữu nối tiếp dễ cùng đang chạy nghiệp vụ.

## 3. Lỗi kinh điển: DEL không kiểm tra chủ sở hữu

Giả sử task của A chậm bất thường:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    A->>R: SET lock tokenA NX PX 5000
    R-->>A: OK
    Note over A: Tạm dừng hơn 5 giây
    Note over R: Khóa tokenA hết TTL
    B->>R: SET lock tokenB NX PX 5000
    R-->>B: OK
    Note over B: B đang làm việc
    A->>R: DEL lock (sai)
    Note over R: Đã xóa khóa của B!
```

Nếu A chạy `DEL lock` vô điều kiện, A **xóa nhầm khóa của B**. Khi ấy C có thể giành khóa trong lúc B vẫn làm việc. Đây là lỗi nghiêm trọng dù `SET NX PX` ban đầu được dùng đúng.

### 3.1. Release bằng Lua compare-and-delete

Đặt thao tác kiểm tra owner và xóa khóa trong **một script nguyên tử**:

```lua
-- KEYS[1]: lock key
-- ARGV[1]: owner token đã nhận lúc giành khóa
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Kết quả:

| Giá trị trả về | Diễn giải |
|---|---|
| `1` | Token đúng, script xóa khóa của lần sở hữu này. |
| `0` | Key không còn tồn tại hoặc value đã khác token; **không xóa** khóa mới. |
| Exception/timeout | Chưa biết chắc release đã thực thi; dùng metric, TTL và kiểm tra trạng thái khi cần. |

Không thay bằng `GET` rồi `DEL` ở hai round trip: khóa có thể hết hạn và người khác giành được **giữa** hai lệnh. Lua đảm bảo không có lệnh khác chen vào giữa `GET` và `DEL` trên Redis node thực thi script.

Lệnh release vẫn có thể trả `0` khi A hết TTL và B đã giành khóa. Đó là kết quả **an toàn đối với khóa của B**, nhưng **không chứng minh công việc A đã an toàn**; A có thể đã xử lý quá thời hạn được cấp.

### 3.2. Gia hạn lease cũng phải kiểm tra token

Với task có thể chạy lâu hơn TTL, một cơ chế renewal (watchdog) có thể gia hạn:

```lua
-- KEYS[1]: lock key
-- ARGV[1]: owner token
-- ARGV[2]: TTL mới tính bằng mili giây, số nguyên dương
local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 or ttl % 1 ~= 0 then
    return redis.error_reply("INVALID_TTL")
end

if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ttl)
end
return 0
```

Renew trả `1` khi khóa hiện tại vẫn mang token tương ứng; trả `0` nếu owner không còn giữ key. Không dùng `PEXPIRE` vô điều kiện, vì có thể gia hạn khóa của chủ mới. Cơ chế tự gia hạn chỉ có ích nếu tiến trình còn chạy, kết nối ổn định và watchdog được CPU lên lịch kịp thời.

Nếu renew thất bại, ứng dụng phải **coi lease không còn hợp lệ**, hủy hoặc ngừng những bước có thể dừng, rồi đối chiếu trạng thái hệ thống; với side effect không thể hủy, vẫn cần hàng rào ở hệ thống đích. Renewal vô hạn còn có thể làm khóa bị giữ quá lâu khi công việc treo; cần giới hạn vòng đời và health check phù hợp.

## 4. Mẫu Java/Spring Data Redis: thử giành khóa và giải phóng

Ví dụ cho Java 17+, Spring Boot 3.x và `spring-boot-starter-data-redis` (Lettuce). `StringRedisTemplate` gửi `SET NX PX` thông qua `setIfAbsent(key, token, Duration)`; dùng `DefaultRedisScript` cho release.

```java
import java.time.Duration;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public final class RedisLeaseLock {
    private static final DefaultRedisScript<Long> RELEASE =
            new DefaultRedisScript<>();

    static {
        RELEASE.setResultType(Long.class);
        RELEASE.setScriptText("""
            if redis.call('GET', KEYS[1]) == ARGV[1] then
                return redis.call('DEL', KEYS[1])
            end
            return 0
            """);
    }

    private final StringRedisTemplate redis;

    public RedisLeaseLock(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public Optional<LockHandle> tryAcquire(
            String resourceId, Duration lease) {
        if (resourceId == null || !resourceId.matches("[a-zA-Z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid resourceId");
        }
        if (lease == null || lease.isNegative() || lease.isZero()
                || lease.toMillis() < 1) {
            throw new IllegalArgumentException("Lease must be positive");
        }

        String key = "lock:catalog:summary:" + resourceId;
        String token = UUID.randomUUID().toString(); // Mới mỗi lần thử

        // Spring Data Redis tạo lệnh SET với NX và expiration.
        Boolean acquired = redis.opsForValue()
                .setIfAbsent(key, token, lease);

        return Boolean.TRUE.equals(acquired)
                ? Optional.of(new LockHandle(key, token))
                : Optional.empty();
    }

    public boolean release(LockHandle handle) {
        Long result = redis.execute(
                RELEASE, List.of(handle.key()), handle.token());
        if (result == null) {
            throw new IllegalStateException("No Redis release result");
        }
        return result == 1L;
    }

    public record LockHandle(String key, String token) {}
}
```

Ví dụ ở tầng sử dụng, với một tác vụ cache **có thể thực hiện lại**:

```java
import java.time.Duration;
import java.util.Optional;

public void refreshCatalogSummary(String catalogId) {
    Optional<RedisLeaseLock.LockHandle> maybeLock =
            lock.tryAcquire(catalogId, Duration.ofSeconds(20));

    if (maybeLock.isEmpty()) {
        return; // Một worker khác đang refresh; có thể thử ở lịch kế tiếp.
    }

    RedisLeaseLock.LockHandle handle = maybeLock.get();
    try {
        // Chỉ dùng cho job ngắn, idempotent và có thời gian chạy giới hạn.
        calculateAndWriteCache(catalogId);
    } finally {
        // release() an toàn cho khóa của chủ mới nếu lease đã hết hạn.
        // Trên production cần log/metric khi release=false hoặc throw.
        if (!lock.release(handle)) {
            recordLockAlreadyLost(catalogId);
        }
    }
}
```

`lock` và các phương thức nghiệp vụ là dependency của lớp sử dụng; đoạn này minh họa vòng đời gọi. Trong production, nếu `calculateAndWriteCache` ném lỗi mà `release` cũng lỗi, exception từ `finally` có thể che lỗi nghiệp vụ ban đầu. Nên ghi nhận cả hai lỗi bằng cơ chế logging/exception handling đã thiết kế, bảo toàn nguyên nhân gốc.

### 4.1. Vì sao chỉ trả về Optional khi không giành được là chưa đủ?

Mẫu trên phân biệt thành công (`Boolean.TRUE`) và không giành được (`Boolean.FALSE`). **Nếu kết nối timeout hoặc Redis không trả phản hồi**, driver thường ném exception. Tình trạng lúc đó là **unknown**, không được gộp vào kết quả “không có khóa”.

Trường hợp:

```text
Ứng dụng gửi SET lock tokenA NX PX 20000
Redis áp dụng lệnh và trả OK
Đường mạng mất phản hồi
Ứng dụng nhận timeout, không biết đã có khóa tokenA
```

Ứng dụng không nên chạy tác vụ khi chưa thấy kết quả giành khóa. Một lần thử lại bằng **token mới** có thể thấy khóa tokenA còn tồn tại, gây chờ đến TTL; đây là chi phí về khả dụng. Nếu xây dựng giao thức xử lý kết quả không xác định, có thể thận trọng đọc lại owner bằng **chính token của lần thử**, nhưng việc đọc cũng có race với TTL/failover và không cho quyền tiếp tục làm việc nếu lease đã gần hết. Quyết định chạy chỉ nên dựa trên bằng chứng hợp lệ về sở hữu và thời hạn còn đủ.

Trong Java, thời gian timeout của command, thời gian chờ bên ngoài và TTL cần được tính cùng nhau. Không chọn TTL 1 giây rồi cho phép một request bị chặn 5 giây trước khi thực thi side effect.

### 4.2. Khóa tài nguyên theo namespace

Tên khóa phải định danh **đúng phạm vi xung đột**. Hai đơn hàng khác nhau có thể cần hai khóa khác nhau; cùng một job cron toàn hệ thống cần một khóa dùng chung cho toàn bộ instance.

```text
lock:job:daily-report:20261129
lock:catalog:summary:books
lock:inventory:sku:SKU-42
```

Không sử dụng raw input chưa chuẩn hóa làm key nếu có thể gây key collision, quá dài hoặc chèn namespace khác. Khi có nhiều tenant, đưa tenant ID vào tên tài nguyên theo cấu trúc đã xác thực.

## 5. Đợi khóa, retry và giới hạn tải

Trong các job cache hoặc cron, việc không giành được khóa thường chỉ cần **bỏ qua lượt chạy**. Với các tác vụ bắt buộc phải tiến hành, ứng dụng có thể thử lại nhưng phải có **deadline**, số lần thử và backoff kèm jitter.

```text
deadline = now + 2 giây
while now < deadline:
    thử SET key tokenMới NX PX lease
    nếu OK: chạy task, finally compare-and-delete
    nếu key đã tồn tại: ngủ ngẫu nhiên 30–100 ms (trong giới hạn deadline)
    nếu timeout: xử lý là trạng thái không xác định
hết deadline: trả "busy", đưa việc vào queue hoặc áp dụng fallback
```

Các nguyên tắc:

- Không spin bằng hàng nghìn lệnh `SET NX PX` mỗi giây khi một key đang bị giữ.
- Tạo **token mới cho mỗi attempt**; nếu muốn retry một attempt bị timeout bằng cùng token, cần thiết kế ngữ nghĩa xác minh riêng. `SET NX` lần hai với token cũ không tự trả `OK` khi key đã tồn tại.
- Phân biệt “không giành được vì người khác giữ” với “Redis unavailable” để có cảnh báo đúng.
- Không giữ thread HTTP vô hạn trong khi chờ khóa; với job dài, dùng queue và trả mã trạng thái nghiệp vụ phù hợp.
- Nếu tác vụ cần cập nhật nhiều tài nguyên, việc giữ nhiều khóa theo thứ tự khác nhau có thể tạo deadlock ở tầng ứng dụng; TTL chỉ làm deadlock tự hết sau một khoảng, không xóa được hậu quả của việc cùng làm việc quá hạn.

### 5.1. So sánh với semaphore, queue và rate limiter

| Cần đạt mục đích | Cơ chế phù hợp hơn |
|---|---|
| Chỉ một instance làm công việc có thể bỏ qua khi đang bận | Redis lease lock với `SET NX PX`. |
| Chỉ cho tối đa N tác vụ cùng lúc | Distributed semaphore với giao thức riêng; một key lock đơn không giải quyết được. |
| Mỗi công việc cần được xử lý ít nhất một lần | Queue/Redis Streams/worker có cơ chế pending và retry, cộng idempotency. |
| Giới hạn số request theo thời gian | Rate limiter dạng counter, sliding window hoặc token bucket. |
| Đảm bảo giao dịch ghi tài nguyên quan trọng không bị writer cũ ghi đè | Database transaction/optimistic locking hoặc fencing token được hệ thống đích kiểm tra. |

Không dùng Redis lock như vật thay thế cho queue hoặc database transaction chỉ vì mọi thứ đều có thể viết bằng một String key.

## 6. Giới hạn quan trọng: client giữ khóa quá thời hạn

Xét lịch sau:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    participant DB as Database
    A->>R: SET lock tokenA NX PX 5000
    R-->>A: OK
    Note over A: JVM pause 8 giây
    Note over R: tokenA hết TTL
    B->>R: SET lock tokenB NX PX 5000
    R-->>B: OK
    B->>DB: Ghi trạng thái mới
    Note over A: JVM chạy trở lại
    A->>DB: Ghi trạng thái cũ!
    Note over DB: Owner token không được DB kiểm tra
```

Trong ví dụ này, script compare-and-delete ngăn A xóa khóa B khi release, nhưng **không ngăn A ghi dữ liệu cũ vào database**. Đây là điểm giới hạn cốt lõi của khóa dựa trên TTL.

### 6.1. Fencing token là gì?

**Fencing token** là số thứ tự tăng đơn điệu mỗi khi quyền sở hữu được cấp, ví dụ 51 rồi 52. Hệ thống đích lưu watermark cao nhất và **từ chối thao tác mang token thấp hơn**. Khác với owner token ngẫu nhiên dùng để giải phóng Redis lock, fencing token phải thể hiện thứ tự.

```text
Worker A giữ fencing token = 51, bị pause
Lease của A hết; Worker B có fencing token = 52
B ghi tài nguyên với 52 => được chấp nhận, watermark = 52
A chạy lại, gửi ghi với 51 => bị từ chối
```

Để hữu ích, nơi kiểm tra token phải **có độ bền và tính nguyên tử phù hợp**. Ví dụ ở database:

```sql
UPDATE protected_resource
SET payload = :new_payload,
    last_fence = :fence
WHERE id = :resource_id
  AND last_fence < :fence;
```

Truy vấn này là minh họa điều kiện bảo vệ một lần cập nhật. Trong hệ thống thật, cần xét thêm nghiệp vụ idempotency, trường hợp resource chưa có, khả năng xử lý nhiều thao tác trong cùng lease (có thể dùng `<=` với thứ tự lệnh hoặc version riêng), transaction và cách trả conflict. Điểm quan trọng: **so sánh watermark và ghi dữ liệu cùng một transaction tại hệ thống đích**.

Không thể lấy UUID ngẫu nhiên làm fencing token: hai UUID không cho biết owner nào được cấp lease sau. Cũng không mặc định `INCR lock:fence:seq` trên một Redis primary là bộ cấp token **tăng vĩnh viễn**: nếu primary mất state chưa replicate, restore bản cũ hoặc counter bị xóa, số có thể lùi. Để yêu cầu chống stale writer nghiêm ngặt, hãy cấp token qua một hệ thống có cam kết tăng/không rollback phù hợp, hoặc dùng trực tiếp optimistic locking/transaction của nguồn dữ liệu.

### 6.2. Khi chỉ cần owner token và khi nào cần fencing

| Tình huống | Owner token + TTL đủ cho mục tiêu? | Giải thích |
|---|---|---|
| Chỉ một instance rebuild cache, công việc có thể tính lại | Thường đủ nếu chấp nhận duplicate hiếm và stale ngắn | Cache có thể tự sửa; thêm version vào cache nếu cần tránh ghi lùi. |
| Giảm số lần gọi một tác vụ dọn dẹp có tính idempotent | Thường phù hợp | Cần đo tác vụ quá hạn, xử lý lỗi và thử lại. |
| Trừ tồn kho, ghi số dư, phát thưởng đúng một lần | Không đủ | Cần bảo đảm tại nguồn authoritative, idempotency và/hoặc fencing/transaction. |
| Thực thi một migration schema duy nhất | Không nên chỉ dựa vào khóa Redis | Cần quy trình migration có khóa/transaction được database cung cấp hoặc điều phối bảo đảm mạnh. |
| Ghi file vào object storage có version/conditional write | Có thể dùng lock để giảm tranh chấp; vẫn cần điều kiện ghi | Kiểm tra version/ETag hoặc điều kiện ở nơi lưu trữ. |

## 7. Redis replication, failover và Cluster ảnh hưởng đến khóa ra sao?

### 7.1. Primary có thể được thay khi trạng thái chưa replicate

Redis replication thường bất đồng bộ:

```text
A SET lock=tokenA NX PX 20000 trên primary P → OK
P chết trước khi replica R nhận được khóa
R được promote làm primary
B SET lock=tokenB NX PX 20000 trên R → OK
```

Theo góc nhìn từng primary, cả hai `SET NX` đều thành công tại thời điểm riêng. Hai worker A và B có thể đều cho rằng mình giữ quyền xử lý. **Khóa trên một primary Redis không phải hệ thống đồng thuận chống split-brain**.

`WAIT` giúp đợi replica xác nhận đã nhận write trong một số tình huống, nhưng không biến Redis thành hệ thống đồng thuận và không bảo đảm bảo toàn lock dưới mọi loại failover. AOF/RDB giúp khôi phục dữ liệu theo cấu hình bền vững; bản thân chúng cũng không thay thế hợp đồng nhất quán của hệ thống đích.

### 7.2. Redis Cluster

Một lock key thuộc **một trong 16.384 hash slot** và được node primary quản lý slot đó xử lý. Cluster hỗ trợ định tuyến/khám phá topology, nhưng không thay đổi giới hạn lock mất khi failover replica chưa nhận đủ trạng thái.

Với lock **một key**, ứng dụng dùng cluster-aware Java client như Lettuce để xử lý `MOVED`/`ASK` khi reshard. Với script xử lý nhiều key liên quan, tất cả key phải thuộc **cùng hash slot**; dùng hash tag có kiểm soát:

```text
lock:inventory:{sku-42}
lock:inventory:{sku-43}
```

Ở đây mỗi SKU có hash tag khác nhau, có thể phân tán qua các slot. Không gán mọi lock vào cùng tag `{locks}` vì sẽ dồn toàn bộ lưu lượng và tạo hot slot.

### 7.3. Redis Sentinel

Sentinel có thể tự promote replica và client Sentinel-aware sẽ tìm primary mới. Discovery đúng primary giúp ứng dụng tiếp tục kết nối, **không** khôi phục các lệnh đã bị mất khi failover. Trong giai đoạn chuyển vai trò, một lần `SET`/`EVAL` có thể timeout hoặc báo lỗi; ứng dụng phải chấp nhận trạng thái chưa rõ và xử lý không cho một worker tiếp tục side effect khi không còn bằng chứng về quyền sở hữu.

### 7.4. Redlock và hệ thống điều phối khác

**Redlock** là thuật toán phân tán khóa qua một số Redis instance **độc lập**, giành khóa theo đa số trong giới hạn thời gian nhất định. Thuật toán có giả định về đồng hồ, độ trễ, thời hạn lease và các kiểu sự cố; đã có nhiều phân tích và tranh luận về bảo đảm của nó.

Điểm thực tế cho người thiết kế: dùng nhiều instance và đa số **không tự động khiến tác vụ bên ngoài Redis an toàn** khi client bị pause hoặc lease hết. Với tài nguyên cần tránh stale writer tuyệt đối, vẫn nên có fencing/kiểm tra phiên bản ở đích. Các hệ thống điều phối dùng cơ chế đồng thuận như etcd hoặc ZooKeeper, hay transaction/advisory lock phù hợp trong database, có thể thích hợp hơn tùy mức bảo đảm và chi phí vận hành. Cần đánh giá hợp đồng và failure model cụ thể thay vì chỉ so số lượng node.

## 8. Kết hợp khóa với tác vụ nghiệp vụ

### 8.1. Job có thể thực hiện lại: refresh cache

Mục tiêu là giảm việc nhiều instance cùng gọi database. Có thể dùng:

1. Giành `lock:catalog:summary:books` với lease 20 giây.
2. Nếu không giành được, bỏ qua hoặc phục vụ bản cache còn đủ mới.
3. Sau khi giành, tính dữ liệu và ghi với **version/createdAt** nếu có nguy cơ task cũ hoàn thành muộn.
4. Release bằng compare-and-delete, ghi metric nếu đã mất ownership.

Trong trường hợp tác vụ cập nhật cache có thể hoàn thành muộn, nên dùng **version guard** hoặc cách ghi có điều kiện để tránh kết quả tính trên dữ liệu cũ ghi đè cache mới. Lock chỉ tối ưu việc tranh quyền; tính đúng đắn của cache còn phụ thuộc logic cập nhật.

### 8.2. Tạo đơn hàng hoặc thanh toán: idempotency tại nguồn

Nếu hai request cùng `orderId`, cách đúng đắn hơn thường là ràng buộc unique và transaction tại database:

```sql
INSERT INTO payment_requests (request_id, order_id, status)
VALUES (:request_id, :order_id, 'PENDING')
ON CONFLICT (request_id) DO NOTHING;
```

Hệ thống cần kiểm tra bản ghi hiện có, trạng thái xử lý và kết quả trước khi quyết định gọi nhà cung cấp thanh toán. Redis lock có thể giảm công việc đồng thời, nhưng không thay thế unique constraint, idempotency key và quy trình đối soát khi phản hồi từ bên ngoài bị mất.

### 8.3. Công việc dài: queue với trạng thái được xác nhận

Nếu job chạy hàng giờ, liên quan retry, restart hoặc cần đảm bảo không bỏ sót, nên dùng **queue/Redis Streams** với consumer group hoặc nền tảng hàng đợi tương ứng. Consumer có thể lease việc xử lý nhưng cần ACK, cơ chế reclaim và idempotency. Redis Streams cũng có giới hạn persistence/failover và không tự mang đến exactly-once cho side effect ở database.

## 9. Quan sát và vận hành

Một khóa “thường chạy được” chưa đủ. Để chẩn đoán lúc xảy ra sự cố cần đo:

| Metric/log | Cần hiểu |
|---|---|
| `lock_acquire_success_total` | Bao nhiêu lần `SET NX PX` giành được. |
| `lock_acquire_contended_total` | Số lần không giành được do key đang tồn tại. |
| `lock_acquire_error_total` | Lỗi timeout, DNS, ACL, kết nối hay failover. |
| `lock_wait_duration_seconds` | Phân phối thời gian chờ để giành khóa. |
| `lock_hold_duration_seconds` | Thời gian từ giành đến lúc xong tác vụ/release. |
| `lock_release_not_owner_total` | Release trả `0`: đã hết hạn, key bị thay thế hoặc không còn. |
| `lock_renew_failure_total` | Gia hạn thất bại hoặc đã mất owner. |
| `lock_task_after_lease_total` | Task tiếp tục hoạt động sau khi lease hết/mất, nếu hệ thống có thể quan sát. |

Tại Redis, quan sát thêm timeout/latency, CPU, số connection, replica lag, `INFO replication`, command errors và số lần failover. Không log nguyên owner token ở mức log có thể truy cập rộng nếu token được dùng làm thông tin sở hữu; có thể log dạng rút gọn/hash để đối chiếu mà tránh lộ token.

Khi nghi ngờ khóa “kẹt”:

```redis
PTTL lock:catalog:summary:books
GET lock:catalog:summary:books
```

`PTTL` trả số mili giây còn lại, `-2` khi key không tồn tại và `-1` nếu key tồn tại mà không có TTL. `-1` là tín hiệu bất thường đối với một lease được thiết kế luôn có TTL. Không xóa thẳng key đang ở production chỉ vì thấy một token lạ; cần xác định tác vụ nào đang chạy, phạm vi tác động và thao tác an toàn theo quy trình vận hành.

## 10. Kiểm thử quan trọng

Thử nghiệm nên chạy trên Redis riêng hoặc staging, với ít nhất hai worker độc lập, không chỉ hai thread cùng một process. Có thể dùng fake clock ở logic ứng dụng, nhưng TTL thực sự là thời gian Redis quản lý nên bài thử failover/expire phải quan sát Redis thật.

| Kịch bản | Hành động | Kết quả kỳ vọng |
|---|---|---|
| Hai worker giành cùng lock | A và B đồng thời chạy `SET NX PX` | Chỉ một lệnh nhận `OK` trên một primary ổn định khi key chưa hết hạn. |
| Owner release đúng | A giành và gọi script với token A | Kết quả `1`, key bị xóa. |
| Token sai release | B gọi script với token khác | Kết quả `0`, khóa của A còn. |
| Khóa A hết TTL, B giành | A pause quá TTL; B nhận khóa mới | A release trả `0`; không xóa khóa B. |
| Worker chết | A giành khóa rồi process bị dừng | Khóa hết TTL; worker khác có thể giành sau đó. |
| Timeout ngay sau SET | Ngắt mạng sau khi Redis nhận lệnh | Ứng dụng không chạy task dựa trên kết quả chưa xác định; có xử lý retry/busy. |
| Task chạy quá TTL | A chạy lâu, B có khóa khi TTL hết | Phát hiện side effect trùng; chứng minh fencing/version ở đích có hiệu lực nếu nghiệp vụ yêu cầu. |
| Renewal đúng owner | A gia hạn trước hạn | `PEXPIRE` thành công, TTL kéo dài. |
| Renewal token cũ | B đã giành khóa, A thử gia hạn | Trả `0`, không gia hạn khóa B. |
| Redis failover | Kill primary có kiểm soát trong staging | Đo nguy cơ mất lock, lỗi client, nhu cầu reconcile/idempotency. |
| Cluster reshard | Chuyển slot chứa key lock | Driver định tuyến lại đúng; release an toàn cho owner hợp lệ hoặc trả lỗi có thể xử lý. |

### 10.1. Bài kiểm thử lỗi trực quan

Trong staging:

1. Worker A giành `lock:job:daily-report` với token A, TTL 5 giây.
2. Tạm dừng A 8 giây trước khi nó release.
3. Worker B giành cùng key bằng token B và bắt đầu xử lý.
4. Cho A chạy tiếp; kiểm tra script release của A trả `0` và key vẫn chứa token B.
5. Thử thay script bằng `DEL` vô điều kiện trong **mô phỏng cô lập** để nhận diện vì sao cách làm sai xóa khóa B.
6. Thêm một bước ghi database từ A sau khi pause. Kiểm tra rằng owner token đơn thuần **không ngăn** stale write; sau đó thêm fencing/optimistic version và lặp lại.

Nếu chỉ test rằng “A và B không cùng nhận `OK` ngay lúc bắt đầu”, bài test chưa chạm đến lỗi nguy hiểm nhất: **tiến trình cũ tiếp tục hoạt động sau khi lease hết hạn**.

## 11. Checklist thiết kế trước khi triển khai

- **Định danh tài nguyên:** cùng một tài nguyên luôn ánh xạ tới cùng lock key; validate namespace, tenant và ID.
- **Giành khóa:** dùng một lệnh `SET key token NX PX ttl`; token mới, khó trùng cho mỗi lần thử; phân biệt `OK`, `nil` và timeout chưa rõ kết quả.
- **Thời hạn:** TTL có biên an toàn và tác vụ có deadline; đo thời gian chạy thực tế, xác định việc cần làm khi quá hạn.
- **Giải phóng/gia hạn:** luôn so sánh token với value hiện tại **trong cùng script nguyên tử**; không `DEL` hoặc `PEXPIRE` vô điều kiện.
- **Lỗi và retry:** backoff/jitter, tổng thời gian chờ hữu hạn, không tự chạy task khi chưa có bằng chứng sở hữu hợp lệ.
- **Tác dụng phụ:** side effect quan trọng được bảo vệ bằng transaction, idempotency, version hoặc fencing token tại đích.
- **Hạ tầng:** hiểu replication bất đồng bộ, nguy cơ mất khóa khi failover, Redis Cluster slot routing, ACL/TLS và monitoring.
- **Diễn tập:** có kiểm thử worker chết, timeout sau `SET`, pause vượt TTL, stale release, failover và rebuild/reconcile.

## 12. Bài tập áp dụng

Một nền tảng học trực tuyến có sáu instance Spring Boot. Mỗi phút, tất cả instance đều chạy job làm mới bảng xếp hạng học viên lưu trong Redis Sorted Set. Việc tổng hợp từ database mất trung bình 4 giây, nhưng đôi khi mất 25 giây. Redis chạy theo kiến trúc primary/replica với Sentinel. Dữ liệu bảng xếp hạng có thể làm lại; tuy nhiên job cũng có bước gửi thông báo trao thưởng và **không được gửi trùng**.

Hãy thiết kế và giải thích:

1. Chọn lock key, cơ chế `SET NX PX`, cách tạo mã owner và khi nào bỏ qua hay chờ khóa.
2. Nếu đặt TTL 10 giây nhưng job mất 25 giây, mô tả timeline A → hết lease → B → A chạy lại. Vì sao compare-and-delete chỉ bảo vệ khóa mà không tự bảo vệ thao tác trao thưởng?
3. Đề xuất cách tách phần refresh leaderboard (có thể thực hiện lại) khỏi phần trao thưởng (phải idempotent), cùng nguồn dữ liệu authoritative.
4. Thiết kế renewal có giới hạn hay deadline cho job; nêu hành vi khi renew thất bại.
5. Giải thích chuyện gì có thể xảy ra nếu primary chết ngay sau khi xác nhận `SET` nhưng replica chưa nhận khóa.
6. Lập kế hoạch kiểm thử concurrency, pause, timeout, failover và kiểm tra **không có phần thưởng gửi trùng**.

Một phương án hợp lý là dùng Redis lease lock để **giảm việc tính leaderboard lặp**, ghi cache bằng version/chốt thời điểm để tránh kết quả cũ ghi đè. Việc phát thưởng dùng idempotency key theo `campaignId + learnerId + rewardType`, unique constraint tại database và quy trình outbox/đối soát từ nguồn có độ bền phù hợp; Redis lock không quyết định “phần thưởng đã phát hay chưa”.

**Tiêu chí đạt:** dưới cạnh tranh bình thường, chỉ một worker giành lease tại một thời điểm trên cùng primary; release của owner cũ không xóa khóa owner mới; timeout/failover được xử lý như tình trạng có thể không chắc chắn; tác vụ vượt TTL không thể gây ghi trạng thái nghiệp vụ cũ hoặc phát thưởng trùng nhờ biện pháp bảo vệ tại đích.

## Tài liệu tham khảo

- [Redis — Distributed Locks with Redis](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/): cơ chế `SET NX PX`, token và compare-and-delete, Redlock.
- [Redis — SET](https://redis.io/docs/latest/commands/set/): các tùy chọn `NX` và `PX`.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): script Lua nguyên tử khi thực thi.
- [Redis — PTTL](https://redis.io/docs/latest/commands/pttl/): thời gian sống và ý nghĩa các giá trị trả về.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): replication bất đồng bộ và giới hạn khi failover.
- [Spring Data Redis — RedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html): thao tác Redis trong Java.
- [Spring Data Redis — Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html): chạy `DefaultRedisScript`.
