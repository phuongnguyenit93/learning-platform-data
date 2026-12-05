# Phân bổ ngân sách thời gian qua chuỗi lời gọi downstream

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Một request của ứng dụng thường đi qua nhiều bước: chờ queue, lấy connection, gọi một hoặc nhiều dịch vụ downstream, retry khi lỗi, parse kết quả rồi tạo response. Mỗi bước đều tiêu thụ thời gian và có thể giữ thread, connection, buffer hoặc task state.

Đặt timeout riêng cho từng lời gọi mà không có deadline tổng dễ làm request kéo dài hơn nhiều so với SLO. Ví dụ ba downstream lần lượt có timeout 2 giây; nếu chúng chạy tuần tự, caller có thể phải chờ gần 6 giây, chưa tính queue wait, retry và xử lý response. Thiết kế đúng bắt đầu từ **một ngân sách thời gian end-to-end**, truyền ngân sách còn lại xuống từng bước và dừng công việc khi không còn đủ thời gian hữu ích.

## 1. Timeout, deadline và retry budget

Ba khái niệm có liên quan nhưng không giống nhau:

| Khái niệm | Ý nghĩa | Phạm vi |
|---|---|---|
| Timeout | Thời gian tối đa cho một thao tác hoặc một pha | Pool acquire, connect, query, read, write hoặc một HTTP exchange |
| Deadline | Thời điểm muộn nhất mà toàn logical operation phải hoàn tất | Từ lúc nhận request đến khi trả kết quả hoặc dừng |
| Retry budget | Số lần thử hoặc lượng thời gian/tài nguyên được phép dùng cho retry | Một operation, dependency hoặc toàn service |

Ví dụ, request có deadline 1.500 ms. Lời gọi HTTP có timeout riêng 800 ms, nhưng nếu trước đó queue wait đã mất 900 ms thì chỉ còn 600 ms cho HTTP và response processing. Không được bắt đầu HTTP call với timeout 800 ms rồi để request vượt deadline.

Timeout là giới hạn cục bộ. Deadline là giới hạn chung được chia sẻ qua các bước. Retry budget ngăn việc sử dụng hết deadline bằng quá nhiều lần thử lại.

## 2. Mô hình thời gian end-to-end

Một request có thể tiêu thụ thời gian theo chuỗi:

```text
Ingress
  -> admission / queue wait
  -> acquire local resource or connection
  -> downstream A
  -> downstream B
  -> retry backoff / retry attempts
  -> map and serialize response
  -> return to caller
```

Tổng thời gian phải tính cả phần chờ và phần xử lý cục bộ. Một lời gọi downstream nhanh vẫn có thể làm request trễ nếu phải chờ executor, semaphore hoặc connection pool trước khi gửi.

Các thành phần thường bị bỏ quên:

- Queue wait và admission-control wait.
- Connection-pool acquisition hoặc chờ concurrency permit.
- DNS resolution, TCP connect, TLS handshake và proxy negotiation.
- Request write, server processing, response headers và body read.
- Retry backoff và các attempt trước đó.
- Mapping, decompression, validation, logging và response serialization.
- Cleanup, cancellation propagation và trả resource về pool.

## 3. Bắt đầu từ SLO của caller

Ngân sách thời gian phải xuất phát từ cam kết của endpoint hoặc caller. Nếu API cần trả trong 2 giây ở p99, không thể cấp đủ 2 giây cho downstream rồi cộng thêm thời gian xử lý cục bộ.

Ví dụ ngân sách tổng 2.000 ms:

| Giai đoạn | Budget minh họa |
|---|---:|
| Ingress, auth và admission | 100 ms |
| Queue và pool acquisition | 150 ms |
| Downstream A | 500 ms |
| Downstream B | 450 ms |
| Retry/backoff reserve | 250 ms |
| Mapping và serialize response | 200 ms |
| Safety margin / cleanup | 350 ms |
| **Tổng** | **2.000 ms** |

Đây là phân bổ ban đầu để thảo luận, không phải timeout mặc định. Cần dùng latency distribution thực tế, dependency SLO, fan-out topology và phần thời gian caller còn cần.

### Giữ lại thời gian cho caller

Không dùng hết deadline ở downstream cuối cùng. Cần reserve một phần cho parse response, mapping, commit hoặc rollback cục bộ, ghi metric, cleanup và gửi response. Nếu downstream trả kết quả đúng sát deadline nhưng ứng dụng không còn thời gian serialize, request vẫn thất bại từ góc nhìn caller.

## 4. Phân bổ ngân sách cho chuỗi tuần tự

Với các lời gọi tuần tự, thời gian của từng hop cộng dồn:

```text
Request deadline: 1,500 ms

Local queue/acquire:   150 ms
Downstream A:          400 ms
Downstream B:          350 ms
Downstream C:          300 ms
Response processing:   150 ms
Safety reserve:        150 ms
                       -------
Total:                1,500 ms
```

Khi bắt đầu hop B, không còn 1.350 ms chỉ vì timeout cấu hình của B là 350 ms; phải tính deadline còn lại sau thời gian A thực sự tiêu thụ. Nếu A dùng 520 ms thay vì 400 ms, budget của B/C tự động giảm.

Không nên cấp một timeout cố định cho mọi hop rồi cộng chúng lại. Mỗi hop nhận `min(configuredHopCap, remainingDeadline - reserveForLaterWork)`.

## 5. Phân bổ ngân sách cho fan-out song song

Khi gọi nhiều downstream song song, thời gian chờ thường gần với hop chậm nhất thay vì tổng thời gian các hop, nhưng resource cost và failure surface tăng theo số nhánh.

```text
                 +--> Service A (300 ms) --+
Incoming request +--> Service B (450 ms) --+--> join / aggregate
                 +--> Service C (700 ms) --+
```

Nếu cả ba bắt đầu gần như cùng lúc, join có thể hoàn tất sau khoảng 700 ms cộng overhead. Tuy nhiên:

- Mỗi nhánh cần timeout không vượt deadline chung.
- Một nhánh chậm có thể giữ buffer/future/connection cho tới khi cancel hoặc kết thúc.
- Fan-out rộng có thể tạo connection burst và tải đồng thời lên nhiều dependency.
- Cần định nghĩa kết quả partial, fail-fast hay chờ tất cả nhánh.
- Khi một nhánh thất bại, không nhất thiết hủy nhánh khác nếu kết quả của nó vẫn hữu ích.

Không chia deadline thành ba phần bằng nhau một cách máy móc. Cấp ngân sách theo latency, tầm quan trọng và khả năng chạy song song của từng dependency; vẫn giữ global deadline cho toàn operation.

## 6. Deadline phải được truyền qua process boundary

Nếu service A nhận request còn 1.200 ms và gọi service B, B cần biết ngân sách còn lại. Nếu A chỉ gửi timeout mặc định của B là 1.000 ms, thời gian transit và thời gian A đã tiêu thụ có thể khiến tổng vượt deadline của caller.

Có hai cách biểu diễn phổ biến:

- **Relative timeout:** gửi thời lượng còn lại, ví dụ 700 ms. Dễ dùng giữa các host vì không so sánh clock tuyệt đối; transit time có thể chưa được trừ nên nên có margin hoặc cập nhật theo hop.
- **Absolute wall-clock deadline:** gửi thời điểm hết hạn theo epoch. Các host phải có clock đồng bộ và cần xử lý clock skew; downstream phải clamp giá trị tối đa được chấp nhận.

Không truyền `System.nanoTime()` qua mạng. Giá trị monotonic chỉ có ý nghĩa trong cùng process/JVM và không thể so sánh giữa máy khác nhau.

### Protocol và contract

gRPC có deadline/cancellation trong RPC API và hỗ trợ truyền deadline qua các outgoing RPC khi ứng dụng dùng context phù hợp. Với HTTP thông thường, không có một header deadline tổng quát được mọi server/client tự động hiểu giống nhau; hệ thống có thể định nghĩa header nội bộ hoặc dùng metadata riêng. Contract phải quy định đơn vị, cách trừ transit margin, giá trị tối đa và hành vi khi thiếu/sai header.

Không tin một deadline do client bên ngoài gửi tới mà không kiểm tra. Server nên đặt deadline mặc định nếu thiếu, clamp vào maximum service budget và không cho caller yêu cầu giữ resource vô hạn.

## 7. Dùng monotonic clock cho deadline nội bộ

`System.currentTimeMillis()` là wall clock và có thể nhảy do NTP hoặc điều chỉnh hệ thống. Đo elapsed time và deadline trong cùng JVM nên dùng `System.nanoTime()` vì nó phù hợp cho đo thời gian đơn điệu.

Ví dụ lớp deadline đơn giản:

```java
import java.time.Duration;

final class RequestDeadline {
    private final long endNanos;

    private RequestDeadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static RequestDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        long nanos;
        try {
            nanos = budget.toNanos();
        } catch (ArithmeticException tooLarge) {
            throw new IllegalArgumentException("budget is too large", tooLarge);
        }
        if (nanos <= 0 || nanos > Duration.ofDays(1).toNanos()) {
            throw new IllegalArgumentException("budget out of supported range");
        }
        return new RequestDeadline(System.nanoTime() + nanos);
    }

    long remainingNanos() {
        long remaining = endNanos - System.nanoTime();
        return Math.max(0L, remaining);
    }

    Duration remaining() {
        return Duration.ofNanos(remainingNanos());
    }

    boolean expired() {
        return remainingNanos() == 0L;
    }
}
```

Ví dụ giới hạn budget tối đa một ngày để phép cộng nanoTime luôn nằm trong miền an toàn của phép so sánh elapsed interval. Trong ứng dụng thực tế, giới hạn thường nhỏ hơn nhiều theo SLO. Không serialize `endNanos`; khi qua process boundary, truyền remaining duration hoặc một deadline wall-clock theo contract.

## 8. Tính timeout cho từng hop

Mỗi hop nên lấy timeout hiệu dụng từ deadline còn lại và cap cấu hình:

```java
long hopTimeoutNanos(RequestDeadline deadline, Duration hopCap,
                     Duration responseReserve) {
    long remaining = deadline.remainingNanos();
    long reserve = responseReserve.toNanos();
    long usable = remaining - reserve;
    if (usable <= 0) {
        throw new DeadlineExceededException();
    }
    return Math.min(usable, hopCap.toNanos());
}
```

`responseReserve` giữ lại thời gian cho bước sau. Cần validate `hopCap` dương và reserve không âm khi tạo cấu hình; production code cũng nên xử lý `Duration.toNanos()` overflow. Không bắt đầu call nếu phần budget còn lại thấp hơn thời gian tối thiểu có ích cho hop.

### Không reset deadline ở mỗi layer

Một anti-pattern phổ biến là mỗi service tạo deadline mới bằng `now + defaultTimeout`. Nếu A có 2 giây, B tạo lại 2 giây và C lại tạo 2 giây, request có thể kéo dài 6 giây hoặc hơn. Deadline phải được kế thừa; service chỉ được clamp chặt hơn theo policy, không tự gia hạn.

## 9. Queue wait là một phần của deadline

Task chờ trong executor hoặc broker đã tiêu thụ thời gian của caller. Nếu deadline còn 100 ms nhưng queue wait dự kiến 500 ms, nhận task vào queue chỉ tạo stale work.

Admission control nên kiểm tra:

- Deadline còn lại có đủ cho queue wait và xử lý tối thiểu không?
- Queue utilization và oldest task age có vượt ngưỡng không?
- Task có thể được defer sang durable workflow thay vì giữ request thread không?
- Có thể trả 429/503 sớm để caller retry sau không?

Khi worker dequeue, kiểm tra deadline lần nữa. Task hết hạn trong queue cần bị loại và cleanup payload/reservation; không gửi downstream request đã mất giá trị.

## 10. Connection pool acquisition cũng cần timeout

Một request có thể chờ connection pool lâu trước khi network timeout bắt đầu. Nếu pool acquire timeout là 2 giây trong khi deadline còn 300 ms, request có thể chờ quá hạn ngay ở bước mượn resource.

Đặt acquire timeout hiệu dụng là `min(poolAcquireCap, remainingDeadline - laterReserve)`. Nếu không có connection trước thời hạn, trả lỗi overload/timeout phù hợp. Không giữ thread vô hạn trong hàng chờ pool.

Khi acquire timeout xảy ra, chưa có connection lease để release. Nếu cancellation đến sau khi lease được cấp, caller phải trả lease đúng một lần và không để operation nền tiếp tục dùng nó.

## 11. Phân biệt timeout theo từng pha mạng

Một lời gọi mạng có nhiều pha và mỗi pha có failure mode riêng:

| Pha | Ví dụ giới hạn | Khi quá hạn |
|---|---|---|
| DNS resolution | Resolver timeout | Không tìm được địa chỉ trong thời gian cho phép |
| Pool acquire | Acquisition timeout | Không lấy được connection/stream slot |
| TCP connect | Connect timeout | Không thiết lập được socket |
| TLS handshake | Handshake timeout hoặc tổng request timeout | Không hoàn tất xác thực/negotiation |
| Request write | Write timeout hoặc transport deadline | Không gửi xong payload |
| Server processing | Server-side deadline | Server không xử lý kịp |
| Response read | Read/response timeout | Không nhận được dữ liệu tiếp theo |
| Body consumption | Overall deadline/body limit | Đọc body quá lâu hoặc quá lớn |

Không phải thư viện nào cũng expose timeout riêng cho từng pha. Một số chỉ cung cấp connect timeout và request/response timeout tổng. Cần đọc contract của client và đo phase timing; không tự suy ra rằng `readTimeout` cũng giới hạn DNS hoặc pool wait.

## 12. HTTP client: timeout của request và deadline tổng

Với Java `HttpClient`, có thể cấu hình connect timeout ở client và timeout trên từng `HttpRequest`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(300))
    .build();

long remaining = deadline.remainingNanos();
if (remaining <= 0) throw new DeadlineExceededException();

HttpRequest request = HttpRequest.newBuilder(URI.create(endpoint))
    .timeout(Duration.ofNanos(remaining))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
```

Ví dụ dùng remaining deadline làm request timeout. `connectTimeout` chỉ cấu hình giới hạn connect theo contract của client; nó không thay thế request timeout hoặc deadline tổng. `BodyHandlers.ofString()` materialize response body vào heap, nên cần giới hạn body bytes hoặc dùng streaming handler cho response lớn.

Không đặt request timeout lớn hơn thời gian còn lại. Với response streaming, giữ deadline hoạt động trong lúc consumer đọc body; việc nhận response headers không có nghĩa logical operation đã hoàn tất.

## 13. JDBC: pool acquire, query timeout và network timeout

JDBC có các giới hạn khác nhau:

- Pool acquisition timeout: thời gian chờ mượn `Connection`; thường do pool implementation cấu hình.
- `Statement.setQueryTimeout(seconds)`: timeout statement theo driver/database contract.
- `Connection.setNetworkTimeout(executor, milliseconds)`: giới hạn chờ network response theo JDBC API; connection có thể bị đóng khi hết hạn.
- Transaction timeout: giới hạn thời gian transaction nếu framework/database hỗ trợ.
- Overall deadline: bao gồm queue, pool acquire, query, fetch, mapping và response.

`setQueryTimeout()` dùng đơn vị giây nên có thể không đủ độ phân giải cho budget nhỏ dưới một giây. Làm tròn lên có thể vượt deadline; nếu driver chỉ hỗ trợ giây, cần giữ reserve và deadline tổng ở tầng ứng dụng, đồng thời cân nhắc API cancellation phù hợp. Network timeout không thay thế query timeout.

Khi query timeout hoặc cancel, xác minh statement thực sự dừng và connection được trả pool hoặc evict nếu state không còn an toàn. Không trả connection về pool trong khi query/driver operation vẫn đang sử dụng nó.

## 14. gRPC deadline và cancellation

gRPC hỗ trợ deadline trên RPC. Với Java stub, có thể tạo stub có deadline dựa trên phần thời gian còn lại:

```java
import java.util.concurrent.TimeUnit;

long remaining = deadline.remainingNanos();
if (remaining <= 0) throw new DeadlineExceededException();

MyServiceGrpc.MyServiceBlockingStub boundedStub =
    stub.withDeadlineAfter(remaining, TimeUnit.NANOSECONDS);
Response response = boundedStub.getData(request);
```

Khi deadline hết, gRPC có thể hủy RPC và trả trạng thái `DEADLINE_EXCEEDED`; cancellation có thể được truyền tới server handler. Server vẫn phải kiểm tra cancellation/deadline trong code và dừng công việc có thể dừng. Không giả định mọi database query hoặc native call tự hủy ngay lập tức.

Không tạo deadline mới dài hơn ở mỗi outgoing RPC. Truyền context/deadline hiện tại hoặc tính thời gian còn lại rồi clamp theo policy của downstream.

## 15. Retry phải dùng phần deadline còn lại

Retry tiêu thụ cả thời gian backoff và thời gian của attempt mới. Một retry policy hợp lý cần:

- Chỉ retry lỗi transient và operation an toàn/idempotent hoặc có idempotency key.
- Có `maxAttempts` hữu hạn, tính cả attempt đầu tiên theo contract đã chọn.
- Dùng exponential backoff có jitter và tôn trọng `Retry-After` nếu API cung cấp.
- Kiểm tra deadline trước khi chờ và trước khi bắt đầu attempt mới.
- Giữ lại response reserve và cleanup budget.
- Không retry khi lỗi certificate, validation, authorization hoặc request không thể replay.

Trước mỗi retry, tính `remaining = deadline - now`. Nếu `backoff + minimumUsefulAttempt + responseReserve > remaining`, dừng retry và trả lỗi hiện tại. Không reset timeout về giá trị ban đầu.

## 16. Ví dụ retry có deadline và backoff

```java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    long remaining = deadline.remainingNanos();
    long usable = remaining - responseReserve.toNanos();
    if (usable <= minimumAttempt.toNanos()) {
        throw new DeadlineExceededException();
    }

    Duration attemptTimeout = Duration.ofNanos(
        Math.min(usable, perAttemptCap.toNanos()));

    try {
        return callDownstream(attemptTimeout);
    } catch (TransientFailure failure) {
        if (attempt == maxAttempts) throw failure;

        Duration delay = backoffWithJitter(attempt);
        long afterDelay = deadline.remainingNanos() - delay.toNanos();
        if (afterDelay <= responseReserve.toNanos()
                + minimumAttempt.toNanos()) {
            throw failure;
        }
        sleepInterruptibly(delay);
    }
}
throw new IllegalStateException("unreachable");
```

Đây là pseudocode: `callDownstream()` phải áp timeout thực tế vào client; `sleepInterruptibly()` phải tôn trọng interrupt/cancellation; backoff cần cap và xử lý duration overflow. Trong async/reactive code, schedule retry bằng timer thay vì block event loop hoặc giữ platform thread ngủ.

## 17. Retry budget khác maxAttempts

`maxAttempts` giới hạn số lần một operation được thử. Retry budget có thể giới hạn tổng retry trên một service hoặc dependency trong một khoảng thời gian, ví dụ chỉ cho phép một tỷ lệ nhỏ retry so với request gốc.

Các tầng budget hữu ích:

- Per-operation: tối đa bao nhiêu attempt cho request hiện tại.
- Per-destination: giới hạn retry traffic tới một dependency đang lỗi.
- Per-tenant: ngăn một tenant chiếm hết retry capacity.
- Service-wide: giới hạn retry amplification trong outage.
- Fleet-wide: giới hạn aggregate retry trên tất cả replica khi dependency có quota chung.

Khi retry budget cạn, fail fast hoặc trả lỗi có thể retry từ caller theo contract; không tiếp tục enqueue retry vô hạn. Per-process token bucket nhân theo số replica nên không tự tạo fleet-wide cap.

## 18. Nhiều tầng retry làm deadline và tải bị nhân lên

Giả sử caller retry 2 lần, API gateway retry 2 lần và HTTP client retry 2 lần. Nếu mỗi tầng tính số attempt độc lập, một logical operation có thể tạo nhiều network exchanges hơn dự kiến. Backoff của mỗi tầng cũng cộng dồn và deadline có thể bị reset ngoài ý muốn.

Biện pháp:

- Chọn một tầng chủ đạo chịu trách nhiệm retry cho mỗi dependency.
- Truyền deadline và attempt/retry metadata theo contract nội bộ.
- Tắt hoặc giảm retry ẩn trong SDK/service mesh khi tầng ứng dụng đã retry.
- Tính cả redirect, retry và transport retry nếu thư viện tự thực hiện.
- Theo dõi logical request count so với physical attempt count.
- Không retry lỗi đã được tầng dưới retry đủ lần.

Không phải mọi transport retransmission đều là application retry. TCP retransmit packet là cơ chế transport; retry HTTP/RPC là một lần thực hiện operation mới. Metric cần phân biệt hai lớp.

## 19. Cancellation: timeout không đồng nghĩa công việc đã dừng

Khi caller timeout, caller có thể ngừng chờ nhưng downstream vẫn tiếp tục chạy nếu cancellation không được truyền hoặc không được xử lý. Khi đó hệ thống vừa bỏ kết quả vừa tiếp tục tiêu thụ CPU, connection, DB slot và memory.

Cần:

- Truyền cancellation token/context tới outgoing calls.
- Cancel future/RPC khi deadline hết hoặc caller disconnect.
- Kiểm tra cancellation giữa các bước CPU dài và vòng lặp xử lý batch.
- Gọi statement cancel nếu driver hỗ trợ, rồi xác minh query đã dừng.
- Không release buffer/connection khi operation nền vẫn còn dùng.
- Có grace period cho cleanup và metric cancellation completion.

`CompletableFuture.orTimeout()` làm future hoàn tất exceptional khi hết thời gian nhưng không bảo đảm thread hoặc I/O nền bị interrupt. Cần gọi API cancellation của transport/client và thiết kế cooperative cancellation trong worker.

## 20. Cleanup và resource lifecycle khi deadline hết

Timeout có thể xảy ra ở bất kỳ giai đoạn nào. Mỗi owner phải biết cleanup gì:

| Resource | Khi timeout/cancel |
|---|---|
| Queue reservation | Release nếu task bị reject/expire và chưa chạy |
| Semaphore permit | Release khi operation thực sự kết thúc |
| HTTP response body | Close/cancel stream; không giữ body trong lúc retry |
| JDBC ResultSet/Statement | Close/cancel theo driver contract |
| Connection lease | Trả pool sau khi operation dừng; evict nếu protocol state không an toàn |
| ByteBuf/direct buffer | Release đúng ownership, không release khi consumer còn dùng |
| Temporary file | Xóa nếu operation chưa commit hoặc không còn cần |
| Timer/future/task | Cancel timer và cleanup callback/reference |

Không release resource chỉ vì deadline đã qua nếu code nền vẫn đang sử dụng. Deadline yêu cầu dừng; ownership chỉ kết thúc khi consumer đã dừng thật sự.

## 21. Deadline-aware admission control

Trước khi nhận task hoặc bắt đầu downstream call, kiểm tra thời gian còn lại và dự đoán tối thiểu:

- Queue wait dự kiến.
- Pool acquisition time.
- Minimum useful service time.
- Response/cleanup reserve.

Nếu không đủ thời gian, từ chối sớm. Đây là cách tránh tiêu tốn tài nguyên cho công việc chắc chắn không thể hoàn thành đúng hạn.

Ví dụ, request còn 80 ms nhưng downstream p95 là 250 ms. Bắt đầu call có thể làm tăng connection/queue load mà xác suất thành công rất thấp. Tùy semantics, trả deadline exceeded hoặc defer sang async workflow.

## 22. Hedged requests và speculative execution

Một số hệ thống gửi request thứ hai tới replica khác khi request đầu chậm hơn ngưỡng hedge, rồi dùng kết quả đầu tiên. Cách này có thể giảm tail latency nhưng tạo thêm tải và connection usage.

Chỉ cân nhắc khi:

- Operation idempotent/read-only hoặc có deduplication.
- Có deadline chung và giới hạn số hedge.
- Có per-destination concurrency/rate budget.
- Cancel nhánh thua ngay khi có kết quả hợp lệ.
- Theo dõi hedge rate và duplicate work.

Hedge không phải retry miễn phí. Nếu tất cả request đều chậm vì dependency quá tải, nhân đôi request có thể làm sự cố nặng hơn. Chỉ hedge khi tail latency do biến động replica và dependency còn headroom.

## 23. Timeout của client, server và proxy phải tương thích

Một request có thể đi qua client, gateway, service A, service B, load balancer và database. Nếu timeout không được phối hợp, lớp ngoài có thể đóng connection trước khi lớp trong dừng xử lý.

Nguyên tắc:

- Deadline caller là giới hạn cao nhất của logical operation.
- Mỗi service dùng timeout nhỏ hơn hoặc bằng phần deadline còn lại.
- Proxy/load balancer idle/request timeout phải phù hợp với service contract.
- Server nên dừng xử lý khi client đã hủy nếu semantics cho phép.
- Không để server timeout dài hơn nhiều so với caller, khiến công việc mồ côi tiếp tục.
- Dành thời gian cleanup và gửi lỗi trước deadline ngoài.

Không cấu hình mọi layer cùng một timeout cố định mà không xét overhead. Timeout cần có thứ tự hợp lý theo phạm vi, nhưng deadline propagation mới là hàng rào tổng.

## 24. Deadline khi có streaming response

Nhận response headers không đồng nghĩa response body đã được tiêu thụ xong. Với streaming, deadline phải tiếp tục áp dụng trong lúc đọc body và downstream processing.

Đặt giới hạn riêng:

- Thời gian chờ headers.
- Thời gian idle giữa các chunk nếu client hỗ trợ.
- Tổng thời gian đọc body.
- Tổng bytes và expanded/decoded bytes.
- Thời gian consumer xử lý mỗi chunk và tổng operation.

Không reset idle timeout sau mỗi chunk mà quên tổng deadline; server có thể gửi một byte nhỏ định kỳ để giữ stream sống vô hạn. Tổng deadline vẫn phải kết thúc operation.

## 25. Clock skew và deadline qua nhiều máy

Absolute epoch deadline phụ thuộc đồng hồ các máy. Nếu clock downstream nhanh hơn, nó có thể coi deadline đã hết sớm; nếu chậm hơn, nó có thể chạy quá hạn. NTP giảm skew nhưng không loại bỏ hoàn toàn.

Với relative timeout propagation, mỗi hop nhận thời lượng còn lại và bắt đầu monotonic timer cục bộ. Transit time không tự bị trừ nếu sender chỉ gửi duration tại thời điểm gửi; có thể trừ safety margin, hoặc dùng protocol như gRPC quản lý deadline propagation. Không truyền monotonic timestamp giữa host.

Ở trust boundary, clamp deadline theo maximum service budget và không cho một header bên ngoài mở rộng deadline. Ghi nhận deadline source (client, gateway, service default) mà không log dữ liệu nhạy cảm.

## 26. Observability cho deadline và downstream chain

Theo dõi logical request và từng hop:

| Metric | Ý nghĩa |
|---|---|
| End-to-end duration | Tổng thời gian request |
| Deadline remaining at hop start | Budget còn lại khi bắt đầu mỗi dependency |
| Queue wait / pool acquire wait | Thời gian chờ trước khi thực hiện |
| Per-hop duration | Latency của từng downstream |
| Timeout count by phase | DNS/connect/TLS/read/query/pool timeout |
| Deadline exceeded count | Request hết deadline tổng |
| Retry attempts and backoff | Số attempt và thời gian chờ |
| Retry budget exhausted | Dừng do hết retry budget |
| Cancellation requested/completed | Phân biệt gửi cancel và thực sự dừng |
| Orphaned work after caller timeout | Công việc vẫn chạy sau khi caller bỏ chờ |
| Pool pending/active | Áp lực resource khi chờ downstream |
| Response/body processing time | Thời gian sau khi nhận headers |

Trace mỗi logical operation thành span cha và span con theo dependency. Ghi deadline remaining, attempt number, timeout phase và cancellation reason dưới dạng attribute có cardinality kiểm soát. Không log raw payload, token hoặc secret.

### Cảnh báo nên có

- Deadline exceeded tăng dù per-hop latency chưa vượt timeout cấu hình.
- Queue/pool wait chiếm phần lớn end-to-end duration.
- Retry attempts tăng cùng downstream 429/503/timeout.
- Cancellation requested cao nhưng completion thấp.
- Orphaned work tiếp tục giữ connection/thread sau caller timeout.
- Một downstream tiêu thụ phần lớn deadline của nhiều endpoint.
- p99 end-to-end xấu đi do fan-out hoặc response processing.

## 27. Quy trình điều tra request vượt deadline

1. Xác định deadline tổng và nguồn cấp deadline.
2. Xem trace để tách ingress, queue, pool wait, từng downstream và response processing.
3. Kiểm tra deadline remaining tại đầu mỗi hop; xác định hop nào nhận quá nhiều budget.
4. Tách timeout theo DNS, connect, TLS, server, read, pool và query.
5. Đếm retry/redirect/hedge và kiểm tra retry nhiều tầng.
6. Kiểm tra fan-out: nhánh chậm nhất, partial-result policy và cancellation.
7. Xác minh timeout có thực sự dừng worker/transport/database operation không.
8. Kiểm tra queue/pool occupancy và resource bị giữ sau timeout.
9. Điều chỉnh per-hop cap, reserve, concurrency, retry budget và admission control.
10. Load test lại ở p95/p99 và trong điều kiện downstream degraded.

Không tăng timeout tổng chỉ để giảm số lỗi timeout nếu nguyên nhân là queue backlog hoặc retry storm. Tăng timeout có thể giữ thread, connection và memory lâu hơn, làm overload lan rộng.

## 28. Kiểm thử deadline và cancellation

Test nên bao gồm:

1. Một downstream tuần tự nhanh, chậm và timeout.
2. Fan-out song song với một nhánh chậm và một nhánh lỗi.
3. Queue wait và pool acquire tiêu thụ gần hết deadline.
4. Deadline còn ít hơn minimum useful attempt.
5. Backoff lớn hơn thời gian còn lại nên retry bị bỏ.
6. Retry thành công nhưng response reserve vẫn được giữ.
7. Nhiều tầng retry để xác minh attempt amplification.
8. Deadline được truyền qua hai hoặc nhiều process.
9. Clock skew và deadline propagation qua relative timeout.
10. Caller disconnect và cancellation propagation.
11. HTTP streaming body chậm nhưng gửi chunk định kỳ.
12. JDBC query timeout/cancel và connection pool return.
13. Async future timeout nhưng task nền vẫn chạy.
14. Shutdown/cancel trong khi buffer/connection đang được sử dụng.
15. Deadline header thiếu, sai định dạng hoặc vượt maximum policy.

Đo end-to-end duration, per-hop remaining budget, resource hold time, cancellation completion và orphaned work. Test phải xác minh không chỉ response timeout mà cả công việc nền đã dừng và resource đã được cleanup.

## 29. Ví dụ tổng hợp: API gọi ba downstream

Một API có deadline 1.800 ms. Nó cần lấy profile, inventory và pricing. Profile chạy tuần tự trước; inventory và pricing chạy song song sau đó.

```text
Deadline: 1,800 ms
  ingress + queue + pool:       200 ms
  profile (sequential):         350 ms
  inventory (parallel):         500 ms
  pricing (parallel):           650 ms
  join + mapping + response:    200 ms
  safety reserve:               100 ms
                                ------
  Total budget:                1,800 ms
```

Khi profile hoàn tất sau 500 ms thay vì 350 ms, phần còn lại không được giữ nguyên. Inventory và pricing nhận budget dựa trên deadline còn lại, tối đa theo cap của từng service. Nếu pricing cần tối thiểu 300 ms nhưng chỉ còn 250 ms sau response reserve, API nên bỏ nhánh theo partial-result policy hoặc fail fast; không gửi request chắc chắn không thể hoàn thành.

Retry chỉ được thực hiện nếu operation idempotent, retry budget còn và `backoff + attempt + response reserve` vừa deadline. Khi deadline hết, cancel các nhánh còn chạy và chỉ release connection/buffer sau khi mỗi nhánh thực sự dừng.

## 30. Checklist review

Khi review timeout/deadline policy, hãy kiểm tra:

1. Có một end-to-end deadline cho mỗi logical operation không?
2. Deadline có được truyền qua outgoing RPC/HTTP theo contract không?
3. Có dùng monotonic clock trong process và tránh truyền `nanoTime` qua mạng không?
4. Deadline từ bên ngoài có được validate và clamp không?
5. Queue wait và pool acquisition có nằm trong deadline không?
6. Per-hop timeout có lấy `min(cap, remaining - reserve)` không?
7. Sequential và parallel fan-out có được phân bổ đúng semantics không?
8. Có reserve thời gian cho mapping, response, cleanup và caller không?
9. DNS/connect/TLS/write/read/query/body timeout có đúng phạm vi API không?
10. Retry có idempotency, max attempts, backoff, jitter và remaining-budget check không?
11. Retry nhiều tầng và transport retry ẩn có được tính không?
12. Cancellation có truyền tới downstream và xác minh task thực sự dừng không?
13. Resource chỉ được release sau khi consumer không còn sử dụng không?
14. Streaming có tổng deadline, idle timeout và byte limit không?
15. Có metric/tracing cho per-hop duration, remaining budget, timeout phase và orphaned work không?

## 31. Những điểm cần ghi nhớ

- Timeout giới hạn một thao tác/pha; deadline giới hạn toàn logical operation; retry budget giới hạn số lần hoặc lượng retry.
- Tổng deadline phải bao gồm ingress, queue, pool acquire, DNS/connect/TLS, downstream, retry, response processing và cleanup.
- Với chuỗi tuần tự, thời gian các hop cộng dồn; với fan-out, join thường chờ nhánh chậm nhất nhưng resource cost tăng theo số nhánh.
- Không cấp timeout cố định độc lập rồi để tổng vượt SLO; mỗi hop dùng phần deadline còn lại sau reserve.
- Dùng `System.nanoTime()` cho elapsed/deadline nội bộ; không truyền monotonic timestamp qua process boundary.
- Qua process boundary, truyền remaining timeout hoặc absolute deadline theo contract; xử lý transit time, clock skew, trust và maximum cap.
- Queue wait và pool acquisition là một phần của deadline; reject sớm nếu không còn thời gian hữu ích.
- HTTP/JDBC/gRPC có timeout semantics khác nhau; không giả định một timeout bao phủ mọi phase.
- Retry chỉ khi operation an toàn, có attempt cap, backoff/jitter và đủ remaining budget.
- Timeout không tự bảo đảm công việc nền dừng; propagate cancellation và xác minh cleanup.
- Không release connection, buffer hoặc permit khi worker vẫn đang sử dụng; ownership kết thúc khi operation thực sự dừng.
- Theo dõi deadline remaining ở từng hop, queue/pool wait, retry, cancellation completion và orphaned work.

Phân bổ ngân sách thời gian qua chuỗi downstream giúp request kết thúc trong SLO và ngăn công việc đã hết giá trị tiếp tục giữ thread, socket, connection pool hoặc buffer. Khi một deadline được truyền xuyên suốt, mỗi hop chỉ dùng phần còn lại, retry có budget riêng và cancellation gắn với lifecycle thật của resource, ứng dụng có thể xử lý lỗi downstream mà không khuếch đại tải hoặc để lại công việc mồ côi.
