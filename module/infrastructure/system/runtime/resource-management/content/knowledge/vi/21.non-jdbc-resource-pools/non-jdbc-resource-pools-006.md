# Loại bỏ tài nguyên hỏng và bổ sung lại có giới hạn

Một resource pool ngoài JDBC có thể quản lý HTTP connection, socket, channel, client session, buffer, worker hoặc một handle đắt đỏ khác. Pool giúp tái sử dụng tài nguyên và giới hạn số lượng được cấp phát. Nhưng resource có thể trở nên không hợp lệ sau khi được tạo: peer đóng socket, server reset kết nối, TLS session hết hạn, channel bị lỗi, buffer bị corrupt hoặc backend không còn đáp ứng.

Khi borrower phát hiện lỗi, pool cần ngừng cấp resource đó cho lần mượn tiếp theo, loại bỏ hoặc cách ly nó, rồi bổ sung resource thay thế nếu còn capacity. Nếu không loại bỏ, lỗi sẽ lặp lại ở nhiều request. Nếu tạo lại ngay lập tức không giới hạn, một outage ở backend có thể khiến mọi instance cùng retry, tạo connection storm, thread storm và áp lực CPU/memory/network lớn hơn.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm là giữ pool ở trạng thái nhất quán khi resource hỏng và khôi phục capacity theo ngân sách có giới hạn.

## 1. Resource pool ngoài JDBC là gì?

Resource pool quản lý một tập tài nguyên có thể tái sử dụng. Borrower nhận một lease/handle để sử dụng resource trong một khoảng thời gian; sau đó trả lại lease để pool quyết định tái sử dụng hay loại bỏ resource.

Ví dụ:

| Pool | Resource vật lý | Dấu hiệu hỏng thường gặp |
|---|---|---|
| HTTP connection pool | TCP/TLS connection và protocol state | Peer reset, stale keep-alive, TLS/socket error |
| Socket/channel pool | Socket hoặc channel đã kết nối | EOF bất ngờ, broken pipe, I/O exception |
| Messaging client pool | Session/channel/producer | Broker disconnect, channel closed, protocol error |
| Buffer pool | Heap/direct buffer | Corruption, invalid state, reference count sai |
| Worker pool | Worker/process hoặc execution slot | Worker chết, stuck, không heartbeat |
| SDK client pool | Client/session có state nội bộ | Credential/session hết hạn, transport lỗi |

Không phải mọi tài nguyên đều có thể tái sử dụng sau cùng một kiểu kiểm tra. Một buffer có thể được reset và trả về pool; một socket có thể cần probe protocol; một worker bị treo có thể phải terminate và tạo process mới. Pool phải định nghĩa contract riêng cho từng loại resource.

## 2. Phân biệt lease, resource và pool

Ba vòng đời cần được tách:

- **Pool:** component sở hữu capacity, tạo resource, cấp lease, evict và shutdown.
- **Resource:** socket/channel/buffer/worker vật lý do pool quản lý.
- **Lease/borrow handle:** quyền sử dụng resource trong một lần mượn.

Khi borrower gọi `close()` trên lease, điều đó thường có nghĩa trả resource về pool. Pool có thể reset rồi đưa về idle, hoặc loại resource nếu nó đã bị đánh dấu broken. Không để borrower tự đóng resource vật lý dùng chung nếu pool vẫn đang quản lý nó.

Một resource không nên được cấp cho borrower mới sau khi đã bị đánh dấu broken. Nếu một borrower phát hiện lỗi trong lúc đang sử dụng, nó cần báo pool qua API invalidate/discard tương ứng, rồi kết thúc lease đúng một lần.

### 2.1. State machine cho resource

~~~text
             create success
  CREATING --------------------> IDLE
                                  |
                                  | acquire
                                  v
                               IN_USE
                                  |
                   +--------------+--------------+
                   |                             |
                release                       mark broken
                   |                             |
                   v                             v
              VALIDATING                     EVICTING
                /     \                          |
             valid   invalid                     | close/dispose
               |        |                        v
               v        +--------------------> DISPOSED
              IDLE
~~~

State machine cần thêm các trạng thái như `CLOSING` hoặc `CREATE_FAILED` tùy implementation. Điểm cốt yếu là mỗi resource chỉ có một transition owner tại một thời điểm; không thể vừa được cấp cho borrower mới vừa đang bị evict.

## 3. Nhận diện resource hỏng

Không phải mọi exception đều có nghĩa resource vật lý hỏng. Một HTTP 404, validation error hoặc business exception không nhất thiết làm socket hỏng. Ngược lại, EOF, connection reset hoặc protocol decoder error có thể khiến resource không còn an toàn để tái sử dụng.

Phân loại lỗi theo contract của thư viện:

| Nhóm lỗi | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| Lỗi nghiệp vụ/request | HTTP 400/404, invalid input | Giữ resource nếu transport còn hợp lệ |
| Lỗi tạm thời của operation | Request timeout, retryable server response | Quyết định theo protocol; có thể giữ hoặc evict |
| Lỗi transport | Connection reset, broken pipe, unexpected EOF | Đánh dấu connection broken và evict |
| Lỗi protocol/state | Corrupt frame, unexpected protocol state | Evict vì state có thể không đồng bộ |
| Lỗi local resource | Closed channel, invalid buffer state | Kiểm tra ownership; evict hoặc quarantine |
| Lỗi authentication/configuration | Invalid credential, bad endpoint | Không tạo resource mới liên tục cho cùng cấu hình lỗi |

Không phân loại chỉ bằng message text của exception. Dùng exception type, cause chain, protocol status và API health signal. Một timeout có thể chỉ phản ánh server chậm trong khi connection vẫn khỏe; một số client library yêu cầu đóng connection sau timeout vì response stream không còn đồng bộ. Tuân theo contract cụ thể.

### 3.1. Health check không phải lúc nào cũng miễn phí

Probe trước mỗi lần borrow có thể tạo thêm network round trip và làm tăng latency. Một số socket chỉ có thể xác nhận lỗi khi thực hiện I/O thật; probe TCP connect không chứng minh ứng dụng phía bên kia sẵn sàng xử lý protocol request.

Chọn validation phù hợp:

- Validate khi resource idle quá lâu hoặc trước khi tái sử dụng theo policy.
- Dùng protocol-level ping/health request nếu backend hỗ trợ.
- Dựa vào passive error từ lần dùng gần nhất nếu contract đáng tin cậy.
- Đặt validation timeout ngắn và bounded.
- Không validate đồng thời toàn bộ idle pool sau một sự kiện mạng.

## 4. Ngừng cấp resource hỏng trước khi dispose

Khi phát hiện resource hỏng:

1. Đánh dấu resource là `BROKEN`/`EVICTING` trong state machine.
2. Không cho acquire mới nhận resource này.
3. Nếu đang có borrower, chờ lease kết thúc hoặc thực hiện abort theo API hỗ trợ.
4. Dispose resource vật lý đúng một lần.
5. Giải phóng bookkeeping, buffer và file descriptor.
6. Ghi nhận capacity bị mất và lên lịch replacement nếu pool còn ngân sách.

Không gọi dispose trực tiếp trên một resource còn được borrower khác sử dụng. Nếu pool cho phép share một physical connection giữa nhiều logical request, phải dùng protocol/reference count để biết khi nào không còn borrower. Với resource độc quyền theo lease, borrower đang giữ nó cần chịu trách nhiệm báo broken và trả lease; pool thực hiện dispose sau khi quyền sử dụng đã kết thúc.

### 4.1. Invalidate khác release bình thường

API nên thể hiện ý định:

- `release(lease)`: trả resource về pool; pool có thể validate/reset.
- `invalidate(lease, cause)`: resource không được tái sử dụng; pool evict.
- `abort(lease)`: yêu cầu dừng khẩn cấp theo semantics của resource.

Không giả định `close()` trên lease đồng nghĩa invalidate. Nhiều pool coi close là release bình thường. Nếu resource đã hỏng, borrower phải gọi API invalidate/discard hoặc đặt trạng thái broken để pool không đưa nó trở lại idle.

## 5. Dispose đúng cách và đúng một lần

Dispose có thể bao gồm:

- Đóng socket/channel/HTTP connection.
- Hủy subscription hoặc callback.
- Giải phóng direct buffer/reference-counted buffer.
- Dừng worker/process và chờ exit trong deadline.
- Xóa registration/listener.
- Hủy scheduled task và timeout handle.

Cleanup phải idempotent hoặc được bảo vệ bằng state transition để không gọi nhiều lần. Lỗi dispose cần được ghi nhận; không đưa resource dispose thất bại trở lại idle.

Không giữ lock quản lý pool trong khi gọi `close()`/dispose nếu thao tác có thể block hoặc callback ngược vào pool. Chuyển resource sang `EVICTING` dưới lock, tháo nó khỏi cấu trúc cấp phát, rồi dispose ngoài lock. Sau đó cập nhật metric và hoàn tất transition.

## 6. Bổ sung resource thay thế có giới hạn

Khi một resource bị evict, pool có thể cần tạo resource mới để duy trì capacity. Tuy nhiên, replacement phải tuân theo:

- `maxTotal`: tổng số resource vật lý đang được tạo, idle hoặc in-use không vượt giới hạn.
- `maxCreating`: số thao tác tạo đồng thời có giới hạn.
- `minIdle`: mục tiêu số resource idle để phục vụ burst; không phải lệnh tạo vô hạn khi backend lỗi.
- `maxWaiters`: số borrower chờ có giới hạn hoặc có admission control.
- `createTimeout`: thời gian tối đa cho một lần tạo.
- `retryBudget`: giới hạn số lần/thời gian thử lại.

Một pool không nên xem resource đang `EVICTING` như resource còn dùng được. Nhưng khi tính `maxTotal`, cần tính cả resource `CREATING` và `IN_USE`; nếu chỉ đếm idle, nhiều thread có thể đồng thời tạo vượt capacity.

### 6.1. Reserve capacity trước khi tạo

Trước khi schedule creation, pool phải reserve một slot bằng atomic counter hoặc lock:

~~~text
if total + creating < maxTotal:
    reserve creating slot
    schedule create task
else:
    do not create
~~~

Khi tạo thành công:

1. Chuyển slot từ `creating` sang resource `idle`.
2. Nếu pool đã shutdown trong lúc tạo, dispose resource mới thay vì thêm vào pool.
3. Nếu capacity không còn hợp lệ do race, dispose hoặc giữ theo state machine.

Khi tạo thất bại:

1. Release `creating` slot.
2. Ghi nhận cause và metric.
3. Áp dụng retry policy.
4. Không lặp lại ngay trong một vòng tight loop.

## 7. Retry với exponential backoff và jitter

Nếu backend đang down, mọi instance có thể đồng thời cố tạo lại resource. Retry tức thì khiến lượng connection attempt tăng đúng lúc backend ít khả năng chịu tải nhất.

Exponential backoff tăng dần khoảng chờ:

\[
d_n = \min(d_{max}, d_{base} \times 2^n)
\]

Thêm jitter để các instance không retry cùng thời điểm:

\[
d_{actual} \sim U(0, d_n)
\]

Trong đó `d_base` là thời gian chờ ban đầu, `d_max` là trần và `n` là số lần retry. Có thể dùng full jitter hoặc equal jitter tùy thư viện. Mục tiêu là phân tán retry theo thời gian, tránh synchronized retry.

Ví dụ: base 200 ms, max 10 s. Lần retry đầu có delay ngẫu nhiên từ 0 đến 200 ms; lần tiếp theo từ 0 đến 400 ms; các lần sau tăng dần nhưng không vượt 10 s. Thêm retry budget theo thời gian để một backend outage không giữ lịch retry vô hạn.

### 7.1. Giới hạn đồng thời và tốc độ tạo

Backoff cho mỗi task là chưa đủ nếu pool có hàng trăm resource cần thay thế. Cần thêm:

- Semaphore giới hạn số creation task đang chạy.
- Rate limiter giới hạn số connection/session mới mỗi giây.
- Global budget chia sẻ giữa các pool cùng backend.
- Circuit breaker tạm dừng thử mới khi lỗi liên tục.
- Jitter ở mỗi instance.

Không để mỗi borrower tự khởi chạy một creation attempt riêng. Pool nên có một replenishment coordinator hoặc cơ chế single-flight để nhiều borrower cùng chờ một lần bổ sung capacity thay vì tạo trùng.

## 8. Circuit breaker và trạng thái backend không khỏe

Khi nhiều lần tạo resource thất bại liên tiếp, pool có thể tạm chuyển sang trạng thái mở circuit:

~~~text
CLOSED -- failure threshold --> OPEN
  ^                              |
  |                              | cooldown elapsed
  |                              v
  +------ success ----------- HALF_OPEN
                                 |
                                 +-- failure --> OPEN
~~~

- **CLOSED:** cho phép tạo resource theo rate/budget.
- **OPEN:** tạm dừng tạo mới; borrower nhận lỗi nhanh hoặc chờ theo policy.
- **HALF_OPEN:** cho một số probe nhỏ thử lại để kiểm tra backend đã phục hồi.

Circuit breaker nên có cooldown, probe concurrency thấp và reset policy rõ. Không dùng circuit breaker để che lỗi cấu hình vĩnh viễn như sai credential hoặc endpoint; các lỗi đó cần alert và can thiệp cấu hình thay vì retry mãi.

Khi circuit OPEN, pool vẫn phải xử lý resource healthy đang idle/in-use. Không đóng toàn bộ resource tốt chỉ vì một creation attempt thất bại, trừ khi có bằng chứng toàn bộ session đã mất hiệu lực.

## 9. Ví dụ replenishment coordinator có giới hạn

Đoạn code sau minh họa giới hạn số lần tạo đồng thời và backoff có jitter. Nó không phải một pool hoàn chỉnh; production cần kết hợp state machine, shutdown, cancellation, global rate limit và scheduler dùng chung.

~~~java
import java.time.Duration;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadLocalRandom;

final class Replenisher {
    private final Semaphore creationSlots;
    private final long baseDelayMillis;
    private final long maxDelayMillis;
    private final int maxAttempts;

    Replenisher(int maxConcurrentCreates,
                Duration baseDelay,
                Duration maxDelay,
                int maxAttempts) {
        if (maxConcurrentCreates <= 0 || maxAttempts <= 0 ||
                baseDelay.isNegative() || baseDelay.isZero() ||
                maxDelay.compareTo(baseDelay) < 0) {
            throw new IllegalArgumentException("Invalid replenishment limits");
        }
        long baseMillis = baseDelay.toMillis();
        long maxMillis = maxDelay.toMillis();
        if (baseMillis <= 0 || maxMillis <= 0) {
            throw new IllegalArgumentException("Delays must be at least one millisecond");
        }
        this.creationSlots = new Semaphore(maxConcurrentCreates);
        this.baseDelayMillis = baseMillis;
        this.maxDelayMillis = maxMillis;
        this.maxAttempts = maxAttempts;
    }

    boolean tryAcquireCreationSlot() {
        return creationSlots.tryAcquire();
    }

    void releaseCreationSlot() {
        creationSlots.release();
    }

    long delayMillis(int failedAttempt) {
        int exponent = Math.min(Math.max(failedAttempt, 0), 30);
        long ceiling;
        try {
            ceiling = Math.multiplyExact(baseDelayMillis, 1L << exponent);
        } catch (ArithmeticException overflow) {
            ceiling = maxDelayMillis;
        }
        ceiling = Math.min(ceiling, maxDelayMillis);
        if (ceiling == Long.MAX_VALUE) {
            return ThreadLocalRandom.current().nextLong() & Long.MAX_VALUE;
        }
        return ThreadLocalRandom.current().nextLong(ceiling + 1);
    }

    int maxAttempts() {
        return maxAttempts;
    }
}
~~~

Coordinator chỉ cấp creation slot; caller chịu trách nhiệm release slot trong `finally` sau khi create success/failure. `maxAttempts` cần được áp dụng bởi retry scheduler; không lặp trong vòng while vô hạn. Trong production, cần tránh overflow ở `ceiling + 1` nếu max delay cực lớn, dùng duration/monotonic clock phù hợp và không ngủ trực tiếp trên event-loop thread.

Ví dụ gọi:

~~~java
if (!replenisher.tryAcquireCreationSlot()) {
    recordCreationDeferred();
    return;
}

Runnable creationTask = () -> {
    long retryDelayMillis = -1;
    try {
        createAndRegisterResource();
    } catch (Exception failure) {
        recordCreateFailure(failure);
        retryDelayMillis = replenisher.delayMillis(attempt);
    } finally {
        replenisher.releaseCreationSlot();
    }
    if (retryDelayMillis >= 0) {
        scheduleRetry(retryDelayMillis, attempt + 1);
    }
};

try {
    creationExecutor.execute(creationTask);
} catch (RejectedExecutionException rejected) {
    // Task chưa chạy nên finally bên trong creationTask sẽ không được gọi.
    replenisher.releaseCreationSlot();
    recordCreationDeferred();
}
~~~

Nếu `createAndRegisterResource()` tạo được resource nhưng pool shutdown trước khi register, resource vừa tạo phải được dispose. Đây là các đường cleanup quan trọng để không leak creation permit hoặc resource vật lý.

## 10. Không để replacement vượt maxTotal

Giả sử `maxTotal = 50`, trong đó có 40 resource đang in-use, 5 idle và 5 đang creating. Nếu 5 resource idle cùng bị phát hiện broken và pool tạo thêm 5 mà không tính resource đang creating, total có thể vượt 50.

Counter capacity phải tính nhất quán:

\[
\text{totalTracked}
=
\text{creating}+\text{idle}+\text{inUse}+\text{evicting}
\]

Một số pool loại `evicting` khỏi capacity sau khi resource được tháo khỏi pool nhưng trước khi dispose vật lý hoàn tất. Dù chọn quy ước nào, phải thống nhất khi reserve slot và bảo đảm số socket/process thực tế không vượt giới hạn do race.

Khi backend down, không cố lấp đầy `minIdle` bằng retry vô hạn. `minIdle` là mục tiêu khi backend khỏe; replenishment phải tôn trọng circuit, retry budget và global capacity.

## 11. Validation khi trả resource về pool

Resource không hỏng lúc borrow vẫn có thể hỏng khi borrower release. Ví dụ borrower dùng socket gặp timeout, bỏ dở protocol frame hoặc để client state không đồng bộ.

Khi release:

1. Kiểm tra borrower đã hoàn tất operation và không còn sử dụng resource.
2. Reset state cần thiết.
3. Validate theo policy nếu resource idle lâu hoặc có dấu hiệu lỗi.
4. Nếu reset/validation thất bại, evict.
5. Nếu hợp lệ, chuyển về idle và đánh thức waiter.

Không chạy validation nặng dưới pool lock. Đặt validation timeout; nếu validation bị block, nó cũng có thể làm giảm pool capacity. Với resource có state riêng cho từng borrower, reset phải khôi phục đầy đủ hoặc tạo resource mới.

## 12. Borrower và pool phối hợp khi gặp lỗi

Borrower thường là nơi thấy lỗi đầu tiên. Pool là nơi quyết định lifecycle vật lý. API nên chuyển thông tin giữa hai bên mà không để borrower tự ý sửa cấu trúc nội bộ pool.

Một contract hợp lý:

- Borrower báo `invalidate(lease, cause)` khi biết resource không còn an toàn.
- Pool đánh dấu lease/resource ở trạng thái evicting và không cấp lại.
- Borrower không dùng resource sau khi invalidate.
- Pool dispose resource và release capacity accounting.
- Replenishment coordinator lên lịch thay thế trong giới hạn.

Nếu lỗi chỉ thuộc operation, không thuộc transport/resource, borrower không nên invalidate. Ví dụ HTTP 400 không làm TCP connection hỏng; một validation exception trong xử lý payload không nhất thiết yêu cầu evict client.

## 13. Shutdown trong lúc đang bổ sung resource

Pool có thể shutdown trong khi creation task đang chạy hoặc retry đã được schedule. Cần state `CLOSING/CLOSED` và quy tắc:

1. Ngừng nhận borrow mới.
2. Ngừng schedule replacement/retry.
3. Cancel retry task chưa bắt đầu.
4. Creation task đang chạy được chờ trong deadline.
5. Nếu creation hoàn tất sau khi pool đóng, dispose resource vừa tạo thay vì register.
6. Dispose idle resource và xử lý in-use lease theo shutdown policy.
7. Không để scheduled task tiếp tục tạo socket sau shutdown.

Không chờ vô hạn creation task đang kẹt trong DNS, TCP connect hoặc TLS handshake. Đặt connect/handshake timeout và shutdown deadline. Nếu resource không thể dispose trong deadline, ghi nhận pending cleanup và metric.

## 14. Metrics cần theo dõi

| Nhóm | Metric |
|---|---|
| Capacity | Total, idle, in-use, creating, evicting |
| Borrowing | Waiters, acquire latency, acquire timeout |
| Health | Validation success/failure, broken resource count |
| Eviction | Eviction count theo cause, dispose failure, dispose duration |
| Replenishment | Create attempts, success/failure, concurrent creates, deferred attempts |
| Retry | Attempt number, backoff delay, retry budget remaining |
| Backend | Connect latency, handshake latency, health/circuit state |
| Resource | Open sockets/FD, direct memory/buffer bytes, worker count |
| Shutdown | Pending creates, active leases, resources left to dispose |

Metric label nên có pool name và error class ổn định; tránh label theo endpoint động, exception message, resource ID hoặc user ID. Log có thể chứa resource identifier đã được mask/sampling để điều tra cụ thể.

## 15. Quy trình xử lý pool có nhiều resource hỏng

1. Xác định resource type và pool nào tăng lỗi.
2. Phân loại lỗi nghiệp vụ, operation, transport, protocol hay configuration.
3. Kiểm tra backend health, DNS, TLS, network và server-side limits.
4. Đảm bảo resource lỗi được invalidate và không quay lại idle.
5. Xác minh borrower đã ngừng sử dụng trước khi dispose.
6. Đếm total/creating/in-use/idle/evicting để kiểm tra capacity invariant.
7. Kiểm tra creation concurrency, rate limit và retry budget.
8. Bật backoff+jitter và circuit breaker nếu lỗi lặp lại.
9. Giữ resource healthy đang idle/in-use nếu chúng còn hợp lệ.
10. Kiểm tra executor rejection và shutdown race không làm mất creation permit.
11. Theo dõi pool phục hồi từ từ khi backend khỏe lại.
12. Xác nhận acquisition latency, error rate và resource count trở về baseline.

Không xóa toàn bộ pool chỉ vì một resource hỏng. Không tăng maxTotal hoặc retry rate một cách tự động khi backend đang quá tải.

## 16. Những sai lầm thường gặp

1. **Trả resource hỏng về idle:** request tiếp theo nhận lại lỗi cũ.
2. **Invalidate mọi exception:** lỗi nghiệp vụ làm pool churn không cần thiết.
3. **Dispose khi borrower khác còn dùng:** gây use-after-close và race.
4. **Tạo replacement ngay lập tức:** nhiều instance tạo connection storm.
5. **Retry không giới hạn:** backend down kéo theo CPU/thread/network storm.
6. **Chỉ dùng backoff, không có jitter:** các instance retry đồng bộ.
7. **Không giới hạn concurrent create:** nhiều waiter tạo trùng resource.
8. **Không tính resource đang creating vào maxTotal:** pool vượt capacity.
9. **Không xử lý executor rejection:** creation permit bị leak.
10. **Không dispose resource tạo xong sau shutdown:** socket/handle bị leak.
11. **Validate mọi lần borrow bằng probe nặng:** tăng latency và tải backend.
12. **Giữ lock khi dispose:** pool bị block bởi close operation chậm.
13. **Dùng minIdle như mục tiêu bắt buộc khi backend down:** retry vô hạn.
14. **Không theo dõi dispose failure:** resource vật lý có thể vẫn giữ FD/socket.
15. **Không có circuit breaker:** tiếp tục tạo request vào backend đang lỗi.

## 17. Checklist loại bỏ và bổ sung resource an toàn

- Có state machine phân biệt idle, in-use, broken, evicting và disposed.
- Borrower có API invalidate/discard rõ ràng.
- Resource broken không được cấp lại.
- Resource chỉ dispose sau khi lease/borrower không còn sử dụng, trừ abort được API hỗ trợ.
- Dispose được thực hiện đúng một lần và lỗi dispose được ghi nhận.
- `maxTotal` tính cả resource đang tạo và các trạng thái được pool quản lý.
- `maxCreating` và creation rate có giới hạn.
- Replacement có retry budget, exponential backoff và jitter.
- Circuit breaker có cooldown và half-open probe giới hạn.
- Nhiều borrower cùng chờ được gom vào một replenishment coordinator/single-flight.
- Executor rejection và shutdown race release creation permit đúng cách.
- Connect/validation timeout và shutdown deadline được cấu hình.
- Pool metrics gồm capacity, waiters, eviction, create failure và retry.
- Load test có backend outage, network reset, stale resource và recovery burst.
- Xác minh pool phục hồi mà không vượt maxTotal hoặc tạo storm.

Loại bỏ resource hỏng và bổ sung lại có giới hạn là một bài toán lifecycle và capacity control. Khi resource bị đánh dấu hỏng trước khi cấp lại, borrower kết thúc lease đúng cách, pool dispose đúng một lần, creation được reserve trong maxTotal và retry được điều tiết bằng backoff, jitter, rate limit cùng circuit breaker, ứng dụng có thể phục hồi pool mà không biến sự cố backend thành một đợt cạn CPU, thread, socket hoặc memory của chính nó.
