# Cô lập số lời gọi đồng thời theo hệ thống phụ thuộc

Giả sử một ứng dụng đặt hàng gọi ba dịch vụ bên ngoài: **Inventory** để kiểm tra tồn kho, **Pricing** để tính giá và **Payment** để thu tiền. Bình thường mỗi lời gọi Inventory mất 100–150 ms. Khi Inventory chậm lên 3 giây, hàng trăm request cùng chờ, các thread/connection bị giữ lâu, các lần retry lại phát sinh thêm request và cuối cùng cả Pricing lẫn Payment cũng bị ảnh hưởng, dù chúng vẫn hoạt động bình thường.

Một cách phòng vệ là **cô lập số lời gọi đang thực hiện đồng thời tới từng hệ thống phụ thuộc** (per-dependency concurrency isolation), thường được gọi là **bulkhead**. Ý tưởng: Inventory chỉ được chiếm một lượng tài nguyên nhất định; Inventory chậm thì những yêu cầu vượt ngưỡng phải chờ có giới hạn hoặc bị từ chối nhanh, **không được chiếm hết năng lực của toàn OrderService**.

Bài thuộc chương **Ngắt mạch và cô lập** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Ta sẽ xây dựng chính sách isolation phù hợp với Java 21, Spring Framework 6.1 và Spring Boot 3.3, thực hành qua `RestClient`, `WebClient`, JDK HttpClient và Resilience4j, đồng thời liên hệ URI, header, timeout, retry, connection pool, xử lý lỗi, quan sát và kiểm thử mạng bất thường.

**Ý chính:** bulkhead giới hạn **số công việc được phép đồng thời tiến vào một phụ thuộc**, không tự làm cho upstream nhanh hơn, không tự hủy giao dịch, và không thay thế connection pool, circuit breaker, timeout hay rate limiter.

## 1. Tại sao phải cô lập theo hệ thống phụ thuộc?

Một `OrderService` có thể nhận hàng nghìn request từ người dùng và gọi nhiều upstream. Khi một upstream chậm, tài nguyên bị giữ lâu hơn:

```mermaid
flowchart TD
    U["Lưu lượng tới OrderService"] --> O["OrderService"]
    O --> I["Inventory API: đột ngột chậm"]
    O --> P["Pricing API: vẫn khỏe"]
    O --> M["Payment API: vẫn khỏe"]
    I --> Q["Nhiều HTTP calls đang chờ"]
    Q --> T["Thread / connection / memory bị giữ"]
    T --> R["Cạn tài nguyên chung"]
    R -.-> P
    R -.-> M
```

Trong hệ không được giới hạn, những yêu cầu mới tiếp tục đổ vào Inventory dù nó không còn xử lý kịp. Hệ quả có thể là:

- Số request *in-flight* tăng dần.
- Connection pool của Inventory đạt giới hạn, hàng đợi acquisition tăng.
- Nhiều servlet threads hoặc virtual threads vẫn chờ HTTP response.
- Các phép retry làm lưu lượng tăng thêm.
- Bộ nhớ giữ context, request body và các tác vụ chờ.
- Tài nguyên CPU/logging/tracing của ứng dụng bị tiêu hao.
- Những API khác cũng bị chậm hoặc timeout do chia sẻ quá nhiều tài nguyên.

Bulkhead đặt một **ranh giới chấp nhận công việc** trước khi lời gọi tới downstream được tiến hành.

```mermaid
flowchart LR
    O["OrderService"] --> I["Inventory bulkhead<br/>tối đa 12 in-flight"]
    O --> P["Pricing bulkhead<br/>tối đa 20 in-flight"]
    O --> M["Payment bulkhead<br/>tối đa 8 in-flight"]
    I --> IA["Inventory API"]
    P --> PA["Pricing API"]
    M --> MA["Payment API"]
    X["Inventory request vượt ngưỡng"] -.->|"rejected nhanh"| I
```

Khi Inventory đã đủ 12 request đồng thời, request thứ 13 **không chiếm thêm slot Inventory**. Pricing và Payment tiếp tục sử dụng giới hạn riêng, trừ các tài nguyên toàn cục khác như CPU/heap/network vẫn bị giới hạn chung.

**Phân biệt:** bulkhead giúp *hạn chế lan truyền ảnh hưởng*, nhưng không bảo đảm cách ly tuyệt đối nếu tất cả downstream cùng dùng một executor, một connection manager tổng quá nhỏ hoặc một database chung.

## 2. “Concurrent calls” là gì?

**Một lời gọi đang chạy (in-flight call)** thường được tính từ lúc nó được chấp nhận vào vùng bảo vệ cho tới khi kết quả hoàn thành, phát lỗi hoặc bị hủy theo cơ chế đã lựa chọn.

Ví dụ:

```text
Inventory bulkhead:
    maxConcurrentCalls = 3
    maxWaitDuration     = 0 ms

Tại T0: Request A được cấp permit ──┐
Tại T1: Request B được cấp permit ──┼── 3 calls in flight
Tại T2: Request C được cấp permit ──┘
Tại T3: Request D cần permit → REJECTED ngay
Tại T4: B hoàn tất → release permit
Tại T5: Request E có thể được chấp nhận
```

**Permit** là quyền tiến vào vùng gọi downstream. Nó không nhất thiết là một TCP connection. Nếu một request đang chờ connection pool sau khi đã lấy permit, nó vẫn có thể đang chiếm một suất của bulkhead.

Giới hạn đồng thời thường đo:

\[
C_{\text{inflight}} \le C_{\text{bulkhead}}
\]

trong phạm vi một bulkhead instance, khi mọi lời gọi liên quan đều thực sự đi qua cùng bulkhead.

### Bulkhead kiểm soát điều gì, không kiểm soát điều gì?

| Tình huống | Có thuộc giới hạn bulkhead? | Lưu ý |
|---|---|---|
| Nhiều GET Inventory cùng lúc | Có, nếu cùng dùng Inventory bulkhead | Đếm in-flight operations |
| Nhiều request tới Pricing | Không chiếm Inventory permits nếu có bulkhead riêng | Cô lập theo downstream |
| TCP connection đang idle | Không phải một request in-flight | Pool vẫn có thể giữ socket |
| Một request đang chờ HTTP response | Có nếu phạm vi bulkhead bao quanh toàn exchange | Phải giữ permit tới khi hoàn tất |
| Thời gian giữa hai attempts khi backoff | Phụ thuộc vị trí bulkhead và retry | Nên cân nhắc release permit trong lúc chờ |
| Request đã được từ chối | Không vào protected operation | Không nên khởi tạo HTTP exchange |
| Tổng số request trên mọi replica | Không tự được giới hạn toàn cụm | Mỗi instance có counter riêng |
| Số request mỗi giây | Không trực tiếp | Đó là rate limiting, không phải concurrency limit |

Nếu một request đã nhận headers nhưng ứng dụng vẫn đọc response body dạng stream, cần quyết định **khi nào công việc thật sự kết thúc**. Release permit ngay khi nhận headers có thể khiến nhiều stream dài cùng tồn tại, vượt ý định bảo vệ tài nguyên.

## 3. Bulkhead khác circuit breaker, rate limiter và connection pool

Bốn cơ chế thường được đặt cạnh nhau nhưng trả lời những câu hỏi khác nhau.

| Cơ chế | Câu hỏi chính | Nguyên lý | Khi gặp ngưỡng |
|---|---|---|---|
| **Bulkhead** | Có bao nhiêu operation được chạy cùng lúc tới downstream? | Giới hạn permits hoặc executor concurrency | Không cấp slot, chờ ngắn hoặc từ chối |
| **Circuit breaker** | Có nên tạm ngừng gọi một downstream đang lỗi/chậm không? | Theo dõi outcome/rate và chuyển trạng thái CLOSED/OPEN/HALF_OPEN | OPEN: chặn lời gọi theo policy |
| **Rate limiter** | Cho phép bao nhiêu request trong một đơn vị thời gian? | Token bucket, fixed/sliding window… | Chờ hoặc từ chối khi hết quota |
| **Connection pool** | Có bao nhiêu HTTP connection được giữ/mượn theo route? | Reuse/lease physical connections | Request chờ connection hoặc gặp acquire timeout |
| **Timeout/deadline** | Công việc được phép chờ bao lâu? | Giới hạn thời gian theo pha/operation | Hết thời gian, báo timeout/hủy theo transport |
| **Retry** | Có thử lại lỗi tạm thời được không? | Gửi lại attempts theo điều kiện | Có thể tăng tải; phải có budget |

**Ví dụ phân biệt:**

- Circuit breaker OPEN: policy có thể từ chối dù không có request nào đang chạy.
- Bulkhead đầy: các request mới có thể bị từ chối dù downstream chưa phát sinh một HTTP error nào.
- Rate limit đã hết: có thể bị từ chối ngay cả khi `inflight=0`.
- Pool đầy: request có thể bị giữ ở hàng đợi cấp connection, dù bulkhead vẫn còn permit nếu giới hạn được đặt sai thứ tự/kích thước.
- Timeout: chỉ giới hạn thời gian, không ngăn hàng nghìn request được nhận cùng lúc trước khi chúng timeout.

Circuit breaker **không phải một concurrency limiter**. Ở trạng thái CLOSED, nó thường cho các request đi qua để đo outcome; nếu lưu lượng tăng gấp 100 lần trong thời gian ngắn, circuit breaker không có tác dụng đặt maxConcurrentCalls cố định.

## 4. Giới hạn theo upstream, không chỉ theo endpoint

Giả sử Inventory cung cấp:

- `GET /v1/stock?sku=...`: tra cứu tồn kho.
- `POST /v1/reservations`: giữ hàng.
- `GET /v1/warehouses`: danh mục kho.

Nếu ba endpoint cùng dùng **một tài nguyên upstream bị giới hạn**, việc tạo mỗi endpoint một bulkhead 12 permits có thể cho tới 36 lời gọi cùng chạy, vượt quá quota 12 của Inventory.

Cần quyết định **đơn vị cô lập**:

| Cách nhóm | Ví dụ | Khi phù hợp |
|---|---|---|
| Theo downstream service | Một `inventoryBulkhead` cho mọi endpoint Inventory | Upstream chia sẻ capacity/quota |
| Theo nhóm operation | `inventoryRead`, `inventoryWrite` | Read/write có workload và quota khác nhau, tổng capacity vẫn cần giới hạn |
| Theo tenant/quota tier | Giới hạn bổ sung ở tầng admission | Upstream áp quota riêng từng tenant |
| Theo HTTP route/host | Một giới hạn theo upstream route | Rất nhiều endpoint đi chung hạ tầng |
| Theo loại tài nguyên | CPU-bound enrichment vs HTTP I/O | Cần tách compute và network constraints |

Một service có thể cần **bulkhead tổng** và **bulkhead theo operation** ở hai cấp khi muốn bảo vệ quota toàn upstream và phân bổ ưu tiên nội bộ. Nhưng đặt nhiều cấp sẽ tăng độ phức tạp, khả năng deadlock và việc giữ permit; phải có thứ tự acquire/release thống nhất, có timeout cho mọi hàng đợi và kiểm thử kỹ.

**Không tạo một bulkhead mới trong mỗi request.** Khi đó mỗi request tự sở hữu counter=0, mọi request đều được chấp nhận và isolation thực tế bị vô hiệu.

## 5. Chọn giới hạn bằng throughput, latency và năng lực upstream

Một ước lượng ban đầu có thể dùng định luật Little ở trạng thái ổn định:

\[
L \approx \lambda W
\]

Trong đó:

- \(L\) là số công việc trung bình đang thực hiện.
- \(\lambda\) là throughput trung bình, tính bằng operations/giây.
- \(W\) là thời gian một operation giữ tài nguyên, tính bằng giây.

Giả sử Inventory bình thường có 80 request/giây và mỗi request mất 150 ms:

\[
L \approx 80 \times 0{,}15 = 12
\]

Tức tải trung bình cần khoảng 12 operation đồng thời. Chọn giới hạn 12 sát nhu cầu trung bình có thể tạo rejections khi có burst; chọn 16 hoặc 20 có thể là một **giả thiết cần load test**, không phải đáp án mặc định.

Nếu Inventory chậm từ 150 ms lên 1 giây, để giữ nguyên 80 rps có thể cần trung bình:

\[
L \approx 80 \times 1 = 80
\]

Một bulkhead `maxConcurrentCalls=16` sẽ không nhận 80 request đồng thời; các request dư phải được điều tiết, chờ theo giới hạn hoặc fail fast. Đây chính là mục tiêu cô lập: **không để downstream chậm làm số công việc in-flight tăng vô hạn**.

Nhưng throughput tối đa của một bulkhead không đơn giản lúc nào cũng bằng \(C/W\), vì workload có độ trễ biến thiên, burst, rate limit, nhiều pha I/O và dependency capacity. Dùng công thức làm **ước lượng**, sau đó kiểm tra latency p95/p99, reject rate và SLA.

### Các giới hạn cần dùng cùng nhau

Một bộ policy production phải xem:

1. **Downstream capacity** và quota do đối tác cho phép.
2. **Số replica của client:** bulkhead thường chạy **trong từng instance**.
3. **Tải trung bình, đỉnh và burst**, không chỉ rps trung bình.
4. **p95/p99 response time** và thời gian giữ permit.
5. **HTTP connection pool max per route / total**.
6. **Timeout, retry và fan-out** của workflow.
7. **Mức ưu tiên nghiệp vụ:** Inventory đọc dữ liệu và Payment tạo giao dịch có thể có SLA khác.
8. **Khả năng degrade/fallback hợp lệ** khi bị từ chối.

Nếu có 10 replica, mỗi replica cho phép 20 calls đồng thời, **toàn cụm có thể tạo tới xấp xỉ 200 calls in flight** nếu tất cả replica đều tải cao. Muốn giới hạn đồng thời toàn cụm, cần một cơ chế coordination/quota phía gateway/service hoặc một thiết kế phân tán phù hợp; **bulkhead in-process không tự đồng bộ với các replica khác**.

## 6. Semaphore bulkhead: giới hạn đồng thời, không tạo thêm thread

**Semaphore bulkhead** dùng một bộ đếm permits. Caller được tiếp tục khi lấy được permit, và phải trả lại permit khi protected operation kết thúc.

```text
Permit inventory = 3

Request A: acquire ✓ → HTTP call → release
Request B: acquire ✓ → HTTP call → release
Request C: acquire ✓ → HTTP call → release
Request D: acquire ✗ → reject/short wait, KHÔNG gửi request
```

Ưu điểm:

- Ít overhead hơn tạo một thread pool riêng nếu chỉ cần admission limit.
- Phù hợp với cả blocking RestClient/JDK HttpClient lẫn reactive WebClient (khi có operator phù hợp).
- Rõ ràng về số calls được phép đồng thời.
- Có thể fail fast với thời gian chờ permit bằng 0.
- Tránh đẩy quá nhiều requests vào connection pool đang bận.

Nhược điểm và lưu ý:

- Với **blocking caller**, request vẫn sử dụng thread của caller trong thời gian chờ HTTP.
- Với **blocking wait để lấy semaphore**, thread của caller có thể bị giữ; không nên chờ dài.
- Nếu quên release permit ở một nhánh lỗi hoặc cancellation, bulkhead sẽ bị **leak slot**.
- Semaphore không tự xử lý response status, connection pooling, retry hay idempotency.

**Một permit không phải một TCP connection.** Nếu bulkhead cho phép 12 calls, HTTP transport có thể sử dụng HTTP/2 multiplexing hoặc pool HTTP/1.1 với giới hạn khác.

## 7. Thread-pool bulkhead: thêm giới hạn worker và queue

Một lựa chọn khác là **thread-pool bulkhead**, thường có executor riêng cho một downstream và hàng đợi hữu hạn. Nó có hai lớp bảo vệ:

1. Số worker thread đang chạy đồng thời.
2. Số task được phép nằm trong queue chờ worker.

```mermaid
flowchart LR
    A["Request tới Inventory"] --> B{"Worker còn slot?"}
    B -->|"Có"| C["Inventory worker pool<br/>size 8"]
    B -->|"Không"| D{"Queue còn chỗ?"}
    D -->|"Có"| E["Queue tối đa 16"]
    D -->|"Không"| F["Reject sớm"]
    E --> C
    C --> G["Inventory HTTP client"]
    G --> H["Inventory API"]
```

Với `worker=8`, `queue=16`, tại một thời điểm hệ có thể có 8 task đang chạy và tối đa 16 task xếp hàng, nhưng **không được gọi 24 là số HTTP calls in flight**: chỉ những task đã bắt đầu gọi HTTP mới nằm trên transport; 16 task còn ở queue chưa chắc đã gửi request.

Ưu điểm:

- Cô lập blocking work trên executor riêng.
- Bảo vệ những caller threads khác trong một số mô hình kiến trúc.
- Có thể đặt giới hạn queue rõ ràng.

Đổi lại:

- Tốn thread, context switching, memory và độ trễ queueing.
- Queue che giấu lỗi nếu quá dài.
- Cancellation/timeout của task chưa chắc ngắt được I/O transport.
- Cần context propagation cho tracing, security và request metadata.
- Thêm executor vào pipeline reactive có thể làm mất lợi ích non-blocking nếu dùng không đúng.

**Chọn semaphore trước** khi mục tiêu chỉ là giới hạn HTTP calls đồng thời, đặc biệt trong hệ dùng WebClient reactive. Thread-pool bulkhead phù hợp hơn khi có **blocking operations** cần tách hẳn worker resources. Đây là lựa chọn kiến trúc, không phải quy tắc bắt buộc mọi hệ.

### Java 21 virtual threads có thay thế bulkhead không?

**Không.** Virtual threads giảm chi phí chờ I/O trên JVM nhưng không tạo thêm capacity cho Inventory API, connection pool hay quota bên ngoài.

Nếu tạo 10.000 virtual threads cùng gọi một upstream, application có thể vẫn tạo 10.000 tác vụ in-flight/pending, làm heap, socket, proxy và server quá tải. Semaphore bulkhead tiếp tục hữu ích để giới hạn **concurrency của phụ thuộc**, ngay cả khi mỗi lời gọi dùng virtual thread.

## 8. Thực hành Java 21: Semaphore bảo vệ JDK HttpClient

Một cách triển khai độc lập với thư viện resilience là dùng `java.util.concurrent.Semaphore`.

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedInventoryHttpClient {
    private final HttpClient client;
    private final Semaphore permits = new Semaphore(12, true);

    public BoundedInventoryHttpClient(HttpClient client) {
        this.client = client;
    }

    public HttpResponse<String> send(HttpRequest request)
            throws IOException, InterruptedException {

        // Không chờ vô hạn khi Inventory đang bận.
        boolean acquired = permits.tryAcquire(
                50, TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new InventoryCapacityException(
                    "Inventory is at its concurrency limit");
        }

        try {
            return client.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } finally {
            permits.release();
        }
    }

    public int availablePermits() {
        return permits.availablePermits();
    }
}

public final class InventoryCapacityException
        extends RuntimeException {
    public InventoryCapacityException(String message) {
        super(message);
    }
}
```

Đoạn mã minh họa hai class Java riêng có thể đặt vào file tương ứng; một file Java thông thường không chứa hai `public top-level class` nếu giữ nguyên cấu trúc như trên.

**Các điểm quan trọng:**

- `Semaphore(12, true)` tạo 12 permits với chế độ fairness theo cơ chế Java; fairness không bảo đảm latency công bằng tuyệt đối hoặc phân bổ theo tenant.
- `tryAcquire(50, MILLISECONDS)` là **admission wait tối đa 50 ms**, không phải TCP connect timeout.
- `acquired=false` có nghĩa request **chưa được gửi từ method này**, do chưa tiến vào `client.send`.
- `finally` bảo đảm trả permit nếu `send` thành công hoặc ném exception.
- `BodyHandlers.ofString()` tiêu thụ body thành chuỗi trước khi `send` hoàn tất, nên phù hợp với phạm vi permit trong ví dụ.
- Với `BodyHandlers.ofInputStream()` hoặc streaming, **không thể release permit ngay khi `send` trả về nếu body còn đang đọc**; phải giữ permit đến lúc đóng stream hoặc kết thúc xử lý body.
- `HttpClient` cần được tạo và tái sử dụng ở phạm vi ứng dụng; không tạo trên mỗi request.

### Bắt InterruptedException ở tầng gọi

Nếu caller đang chờ permit hoặc HTTP send mà bị interrupt:

```java
try {
    HttpResponse<String> response =
            boundedInventoryHttpClient.send(request);
    // Parse và validate response theo contract.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
            "Inventory call interrupted", ex);
}
```

Nếu thread bị interrupt khi đang chờ permit, lời gọi bị dừng và không được release permit **vì chưa acquire thành công**. Trong ví dụ `acquired` chỉ được sử dụng sau `tryAcquire` trả thành công. Nếu đã acquire rồi, finally trả permit.

### Hạn chế của ví dụ semaphore

- 12 permits là giới hạn **của một instance `BoundedInventoryHttpClient`**.
- Nếu ứng dụng tạo 10 instances độc lập, tổng giới hạn có thể thành 120. Dùng singleton bean/đúng ownership.
- Lớp không tự hỗ trợ rate limiting, circuit breaker, retry budget hay metrics đầy đủ.
- Nếu HTTP request đã gửi và bị timeout, client không thể suy ra upstream chưa xử lý; đặc biệt quan trọng với `POST`.
- Caller phải validate `Content-Type`, HTTP status và body thay vì coi có response là thành công.

## 9. Một ví dụ lỗi: release permit quá sớm với asynchronous call

Với JDK `sendAsync(...)`, không được lấy permit rồi trả ngay sau khi future được tạo:

```java
// SAI: sendAsync trả về trước khi HTTP exchange hoàn tất.
if (permits.tryAcquire()) {
    try {
        return client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
    } finally {
        permits.release(); // Release quá sớm!
    }
}
```

Khi `sendAsync` trả về, HTTP request có thể vẫn đang chạy. Nếu trả permit ngay, hàng trăm lời gọi tiếp theo có thể được chấp nhận dù giới hạn đặt là 12.

Một mô hình cơ bản là giữ permit tới khi future hoàn thành (thành công hoặc lỗi) rồi release đúng một lần. Nhưng **cancellation cần xem kỹ**: `CompletableFuture.cancel(true)` của JDK HttpClient 21 có cơ chế cố hủy exchange theo kiểu *best effort*; future có thể chuyển trạng thái canceled trước khi underlying connection đã được dọn hoàn toàn. Không giả định “future đã canceled” đồng nghĩa “toàn bộ network I/O đã dừng tức thì”. Connection pool vẫn là một giới hạn độc lập ở transport.

Với asynchronous code, nên dùng thư viện bulkhead hỗ trợ completion/cancellation lifecycle rõ ràng hoặc một adapter tự quản lý state có kiểm thử race conditions; không chỉ chuyển máy móc mẫu sync `try/finally` sang async.

## 10. Resilience4j Bulkhead: cấu hình đúng từng đối tác

**Resilience4j** cung cấp `Bulkhead` dựa trên semaphore và `ThreadPoolBulkhead` dựa trên thread pool. Trong hệ Spring Boot 3.3, chọn phiên bản Resilience4j 2.x tương thích với Java 21 và các dependency của dự án; nếu cần auto-config/annotations, thường sử dụng module Spring Boot 3 tương ứng.

Ví dụ Gradle khi dùng Resilience4j với Spring Boot 3:

```groovy
dependencies {
    implementation "io.github.resilience4j:resilience4j-spring-boot3"

    // Khi dùng Reactor operators cho WebClient:
    implementation "io.github.resilience4j:resilience4j-reactor"
}
```

Cần có dependency management/version rõ ràng tương thích với Spring Boot 3.3. **Đừng mặc định Spring Boot BOM tự quản lý mọi phiên bản Resilience4j** nếu dự án chưa import BOM/khai version phù hợp. Với code dưới đây chỉ sử dụng `Bulkhead` core, module `resilience4j-bulkhead` là thành phần cần thiết; Spring starter thuận tiện khi muốn binding/Actuator/AOP.

### Bean riêng cho Inventory và Payment

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DownstreamBulkheadConfig {

    @Bean("inventoryBulkhead")
    Bulkhead inventoryBulkhead() {
        BulkheadConfig config = BulkheadConfig.custom()
                .maxConcurrentCalls(12)
                .maxWaitDuration(Duration.ZERO)
                .build();

        return Bulkhead.of("inventory", config);
    }

    @Bean("paymentBulkhead")
    Bulkhead paymentBulkhead() {
        BulkheadConfig config = BulkheadConfig.custom()
                .maxConcurrentCalls(8)
                .maxWaitDuration(Duration.ZERO)
                .build();

        return Bulkhead.of("payment", config);
    }
}
```

Ở đây:

- `maxConcurrentCalls` giới hạn số lời gọi đồng thời được phép vào mỗi bulkhead.
- `maxWaitDuration(Duration.ZERO)` là **fail fast**: khi hết permits, không đợi để được cấp.
- Hai bulkhead có thể dùng cùng type `Bulkhead` nhưng là **hai instances khác nhau với giới hạn khác nhau**.
- Tên `inventory`/`payment` là định danh policy và metrics, không phải host DNS.
- Các bean được tạo khi ứng dụng khởi động và dùng chung cho mọi request của adapter tương ứng.

**Không tạo mới `Bulkhead.of("inventory", ...)` ngay trong mỗi method gọi API**. Cùng một tên chuỗi nhưng tạo instance mới không tự biến chúng thành một semaphore dùng chung. Nếu dùng `BulkheadRegistry`, phải lấy cùng instance theo key/policy đã cấu hình.

### YAML khi dùng auto-configuration

Khi tích hợp module Resilience4j Spring Boot tương ứng, cấu hình dạng:

```yaml
resilience4j:
  bulkhead:
    instances:
      inventory:
        maxConcurrentCalls: 12
        maxWaitDuration: 0
      payment:
        maxConcurrentCalls: 8
        maxWaitDuration: 0
```

Các khóa này thuộc **Resilience4j Spring Boot integration**, không phải property core của Spring Boot hay HTTP connection pool. Cách bind và đơn vị của `maxWaitDuration` cần được kiểm tra theo version integration thực tế; có thể dùng duration string tường minh nếu được version đó hỗ trợ. Chọn **một nguồn cấu hình chủ đạo**: nếu vừa tạo bean thủ công, vừa khai auto-config instance cùng tên, phải xác định rõ instance nào mà adapter thực sự dùng.

## 11. Spring RestClient: dùng Bulkhead.decorateSupplier

Với Spring Framework 6.1 `RestClient`, có thể bọc thao tác blocking trong Resilience4j semaphore bulkhead.

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import java.util.function.Supplier;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class InventoryGateway {

    private final RestClient client;
    private final Bulkhead inventoryBulkhead;

    public InventoryGateway(
            @Qualifier("inventoryRestClient") RestClient client,
            @Qualifier("inventoryBulkhead") Bulkhead inventoryBulkhead) {
        this.client = client;
        this.inventoryBulkhead = inventoryBulkhead;
    }

    public StockResponse getStock(String sku) {
        Supplier<StockResponse> remoteCall =
                Bulkhead.decorateSupplier(inventoryBulkhead,
                        () -> client.get()
                                .uri("/v1/stock?sku={sku}", sku)
                                .retrieve()
                                .body(StockResponse.class));

        try {
            StockResponse response = remoteCall.get();
            if (response == null || response.available() == null
                    || response.available() < 0
                    || !sku.equals(response.sku())) {
                throw new IllegalStateException(
                        "Inventory response violates contract");
            }
            return response;
        } catch (BulkheadFullException ex) {
            throw new InventoryOverloadedException(
                    "Inventory concurrency budget exhausted", ex);
        }
    }

    public record StockResponse(String sku, Integer available) {}
}
```

Trong ví dụ `InventoryOverloadedException` là exception nghiệp vụ do ứng dụng tự định nghĩa, kế thừa `RuntimeException` và có constructor nhận `(String, Throwable)`. Quan trọng là không gộp `BulkheadFullException` vào “Inventory HTTP 503”, vì khi hết permits, **HTTP exchange chưa hề được tạo ở tầng được bảo vệ**.

Vị trí đặt bulkhead trong ví dụ bao quanh network + body decode. Validation DTO ở ngoài permit để tách khỏi giới hạn network; với JSON nhỏ điều này thường hợp lý. Nếu validation hoặc tiêu thụ body đắt/mất nhiều thời gian, cần quyết định lại phạm vi permit theo resource đang bảo vệ.

### Xử lý lỗi đúng taxonomy

| Sự kiện | Nguồn | Nên ghi nhận |
|---|---|---|
| Bulkhead hết permits | Chính client/application | `LOCAL_BULKHEAD_REJECTED`, **không có upstream HTTP status** |
| HTTP 503 | Upstream/gateway trả status | `UPSTREAM_HTTP_503` |
| Connect timeout | Transport không mở kết nối kịp | `CONNECT_TIMEOUT` |
| Pool acquire timeout | Chờ connection manager | `POOL_ACQUIRE_TIMEOUT` |
| Response timeout | Chờ upstream trả dữ liệu | `RESPONSE_TIMEOUT` |
| JSON sai schema | Decoder/contract validation | `CONTRACT_ERROR` |
| Circuit breaker OPEN | Local resilience policy | `LOCAL_CIRCUIT_OPEN` |

Ở API của OrderService, ứng dụng **có thể lựa chọn** ánh xạ local overload thành HTTP `503` hoặc `429` cho caller tùy contract, nhưng phải ghi rõ đây là **status do OrderService trả**, không phải status Inventory gửi đến. Nếu cấp `Retry-After` cho caller, cần chính sách chờ thực có căn cứ; không tự bịa một thời gian chắc chắn sẽ hồi phục.

### Đặc biệt với RestTemplate/OpenFeign

RestTemplate và Spring Cloud OpenFeign thông dụng là synchronous. Có thể áp dụng bulkhead xung quanh adapter method tương tự RestClient. RequestInterceptor của Feign không phải nơi giữ concurrency permit cho toàn bộ response lifecycle; nếu áp permit trong interceptor rồi release khi trả về, release xảy ra **trước** HTTP I/O, mất tác dụng. Dùng decorator/AOP quanh toàn operation hoặc request execution lifecycle phù hợp.

## 12. Spring WebClient: bulkhead phải giữ permit qua subscription

Với WebClient, lời gọi:

```java
Mono<StockResponse> result = client.get()
        .uri("/v1/stock?sku={sku}", sku)
        .retrieve()
        .bodyToMono(StockResponse.class);
```

thường mới tạo một **cold publisher**; HTTP exchange bắt đầu khi subscribe.

Nếu chỉ lấy permit khi **tạo Mono** rồi release ngay, không có tác dụng giới hạn network concurrency. Cần quản lý permit **theo lifecycle của subscription**.

Resilience4j cung cấp module `resilience4j-reactor` và operator thích hợp:

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class ReactiveInventoryGateway {
    private final WebClient client;
    private final Bulkhead bulkhead;

    public ReactiveInventoryGateway(
            @Qualifier("inventoryWebClient") WebClient client,
            @Qualifier("inventoryBulkhead") Bulkhead bulkhead) {
        this.client = client;
        this.bulkhead = bulkhead;
    }

    public Mono<Stock> getStock(String sku) {
        return Mono.defer(() -> client.get()
                .uri("/v1/stock?sku={sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class))
                .transformDeferred(BulkheadOperator.of(bulkhead));
    }

    public record Stock(String sku, Integer available) {}
}
```

Ý nghĩa:

1. `Mono.defer(...)` tạo HTTP publisher khi subscription xảy ra; mỗi subscription có một lần chuẩn bị exchange riêng.
2. `transformDeferred(BulkheadOperator.of(bulkhead))` dùng operator theo **subscription** thay vì chỉ chạy code tại thời điểm định nghĩa pipeline.
3. Khi thiếu permit, publisher có thể kết thúc bằng error signal tương ứng `BulkheadFullException` mà **không gửi request**.
4. Operator quản lý release permits khi publisher hoàn thành, lỗi hoặc cancel theo semantics Reactor/Resilience4j.
5. Cancellation của subscription không đồng nghĩa physical socket được đóng ngay. Resource cleanup trong transport có thể bất đồng bộ; connection pool và giới hạn transport vẫn cần cấu hình riêng.

**Quan trọng:** Với reactive event loop, tránh cơ chế **chờ semaphore theo kiểu blocking**. Cấu hình `maxWaitDuration=0` phù hợp với fail-fast non-blocking; nếu cần xếp hàng chờ, dùng kiến trúc reactive admission/queue có giới hạn rõ, không giữ event-loop thread bằng semaphore wait.

### Một publisher có thể được subscribe nhiều lần

Một `Mono` WebClient thông thường là cold. Hai subscription độc lập có thể tạo **hai HTTP requests** và mỗi subscription có một lần lấy permit. Với `POST` thanh toán, đây là nguy cơ tác dụng phụ trùng lặp nếu application tự subscribe hai lần, không có idempotency.

Bulkhead giới hạn số concurrent subscriptions nhưng **không khử trùng lặp giao dịch**.

## 13. Cấu hình đúng thứ tự: bulkhead, retry và timeout

Thứ tự các resilience operators **thay đổi khoảng thời gian giữ permit**.

### 13.1. Bulkhead theo từng retry attempt

```java
Mono<Stock> result = fetchStock()
        .transformDeferred(BulkheadOperator.of(inventoryBulkhead))
        .retryWhen(retryForTransientGet)
        .timeout(totalDeadline);
```

`fetchStock()` là Mono HTTP GET; `retryForTransientGet` là policy retry đã được xây dựng riêng (có classifier, jitter và giới hạn), `totalDeadline` là `Duration` của toàn operation.

Trong cách bố trí này:

- Mỗi attempt đi qua bulkhead.
- Sau khi attempt hoàn tất lỗi, permit được release trước backoff.
- Trong lúc chờ backoff, operation **không giữ permit** chỉ để ngủ.
- Attempt mới phải xin permit lại và có thể bị từ chối nếu downstream đang quá tải.
- `timeout(totalDeadline)` ở ngoài cùng nhằm giới hạn cả chuỗi retries/backoff.

**Không tự retry `BulkheadFullException` ngay lập tức**, vì làm vậy có thể biến policy fail-fast thành một vòng xếp hàng/retry liên tục, tăng tải CPU và chờ đợi.

### 13.2. Bulkhead bao quanh cả chuỗi retry

```java
Mono<Stock> result = fetchStock()
        .retryWhen(retryForTransientGet)
        .transformDeferred(BulkheadOperator.of(inventoryBulkhead))
        .timeout(totalDeadline);
```

Lúc này một permit có thể bị giữ trong **toàn bộ chuỗi retry và backoff**. Điều đó có thể hữu ích nếu bạn muốn giới hạn toàn bộ workflow, nhưng thường **lãng phí concurrency slots** khi đang chờ backoff để gửi attempt kế tiếp.

Không có thứ tự đúng cho mọi trường hợp. Cần nói rõ bạn đang bảo vệ **số HTTP attempts đồng thời** hay **số business operations đồng thời**. Nếu phải bảo vệ cả hai, có thể dùng hai bulkhead ở hai ranh giới khác nhau với ownership rõ.

### 13.3. Timeout trước hay sau bulkhead?

Nếu timeout của toàn operation đặt ở ngoài bulkhead, khi deadline hết, upstream nhận cancellation signal; Reactor bulkhead operator có thể release permit qua termination/cancel. Nhưng transport có thể vẫn đang giải phóng resource. Nếu timeout được đặt **chỉ** bên trong request và không có deadline tổng, một chuỗi retry có thể vượt SLA.

Do đó cần ít nhất:

- Connect/acquire/response timeout ở HTTP transport.
- Per-attempt timeout nếu contract cần.
- Tổng business deadline.
- Giới hạn số retry attempts và jitter.
- Bounded concurrency admission per downstream.
- Nhận diện cancellation/interrupt và ngừng các retries không còn cần thiết.

## 14. MaxConcurrentCalls không thay thế HTTP connection pool

Trong Apache HttpClient 5 classic, `PoolingHttpClientConnectionManager` có:

- `maxConnTotal`: giới hạn tổng số kết nối.
- `maxConnPerRoute`: giới hạn theo HTTP route.
- `leased`: kết nối đang được dùng.
- `available`: kết nối idle trong pool.
- `pending`: yêu cầu đang chờ cấp connection.

Còn bulkhead giữ **số protected operations đang chạy**. Cùng một giới hạn không có nghĩa các số đo giống nhau.

Ví dụ:

```text
Inventory bulkhead:           maxConcurrentCalls=12
Apache pool per route:        maxConnPerRoute=20
Tại thời điểm đo:
    bulkhead in-flight        12
    Apache leased             10
    Apache available           4
    Apache pending             2
```

Một số request đã được bulkhead chấp nhận nhưng đang chờ pool cấp connection, hoặc metric được đọc ở các thời điểm khác nhau. Trên HTTP/2, một physical connection có thể mang nhiều concurrent streams, nên việc so sánh `in-flight operations` với `active connections` càng phải cẩn trọng.

### Nếu bulkhead > pool capacity

Ví dụ bulkhead cho 100 calls, pool chỉ cho 10 HTTP/1.1 connections per route:

- 10 calls có thể đang dùng connections.
- 90 calls có thể chờ lease.
- Bulkhead vẫn coi cả 100 là accepted/in-flight.
- Request tiếp theo gặp bulkhead rejection.
- Nhiều calls đang chờ pool có thể hết acquisition timeout.

Đó không phải lỗi chắc chắn nếu bạn muốn cho một lượng queue có kiểm soát, nhưng dễ gây **double queue** và tăng tail latency. Thường nên bắt đầu với giới hạn bulkhead/phương án admission phù hợp với khả năng upstream và giới hạn pool, sau đó đo dưới tải.

### Nếu pool tổng bị chia sẻ

Inventory bulkhead riêng không ngăn Inventory chiếm toàn bộ `maxConnTotal` của một connection manager **chia sẻ** với Pricing nếu cấu hình per-route/total không cân đối. Có thể cần:

- Per-route pool limits.
- Pool/provider riêng khi cần cô lập mạnh.
- Bulkhead riêng cho từng downstream.
- Global resource budgets (threads, file descriptors, memory).

**Không tạo pool riêng chỉ vì có một bulkhead riêng.** Pool riêng tăng chi phí connection và event-loop/resource. Chọn theo yêu cầu cách ly, quota, TLS/credential và đo tải thực tế.

## 15. Bulkhead không phải rate limiter

Giả sử Inventory chỉ cho phép tối đa 100 request/giây nhưng mỗi request mất 20 ms. Một bulkhead giới hạn 12 concurrent calls vẫn có thể cho thông lượng trung bình lý thuyết rất cao (hàng trăm rps) vì mỗi slot giải phóng nhanh.

Ngược lại, một rate limiter 100 rps có thể cho 100 request cùng đi vào trong một burst ngắn (tùy thuật toán), làm nhiều calls đồng thời bị giữ.

| Yêu cầu | Chọn cơ chế |
|---|---|
| Không quá 12 calls đang chạy | Bulkhead |
| Không quá 100 requests/giây | Rate limiter |
| Cả hai giới hạn | Phối hợp rate limiter + bulkhead |
| Chặn upstream liên tục lỗi | Circuit breaker |
| Không giữ request quá 2 giây | Timeout/deadline |

**Nhiều replica:** mỗi pod/instance có thể cần rate limiter/bulkhead cục bộ, nhưng nếu upstream quota áp cho toàn account/cluster, phải có một tầng thực thi quota tổng hoặc điều phối phù hợp. Không lấy việc “mỗi instance đúng giới hạn” để kết luận toàn hệ thống đã đúng quota.

## 16. Kết hợp circuit breaker với bulkhead

Circuit breaker và bulkhead bổ trợ nhau:

- **Bulkhead** ngăn mức concurrency vượt khả năng đã đặt.
- **Circuit breaker** học từ tỷ lệ lỗi/slow calls và từ chối sớm khi downstream không khỏe.

Ví dụ:

```mermaid
flowchart TD
    A["OrderService cần gọi Inventory"] --> B{"Circuit breaker OPEN?"}
    B -->|"Có"| C["Reject: circuit open"]
    B -->|"Không"| D{"Bulkhead còn permit?"}
    D -->|"Không"| E["Reject: local capacity"]
    D -->|"Có"| F["HTTP attempt"]
    F --> G{"HTTP/transport outcome"}
    G -->|"Complete/error"| H["Release permit"]
    H --> I["Circuit breaker cập nhật outcome theo policy"]
```

Đây là sơ đồ khái niệm, **không áp đặt chính xác thứ tự AOP operators của mọi framework**. Vị trí decorator thực tế phải được kiểm tra vì nó quyết định exception nào đi qua circuit breaker và metric nào bị tính thành lỗi.

### Có nên tính BulkheadFullException là lỗi circuit breaker?

Thông thường, **không muốn coi local bulkhead rejection là bằng chứng downstream đã trả lỗi HTTP**. Nếu circuit breaker tính mọi `BulkheadFullException` thành thất bại upstream, nó có thể OPEN chỉ vì ứng dụng đặt concurrency limit thấp hoặc có burst traffic.

Có thể cấu hình record/ignore exception predicates để phân biệt:

- HTTP `503` hoặc response slow: tín hiệu về upstream.
- `BulkheadFullException`: tín hiệu local admission.
- `CallNotPermittedException`: circuit đang OPEN.
- HTTP `400`/schema error: thường là lỗi request/contract, không nhất thiết cho thấy upstream outage.
- Local cancellation do người dùng: không phải upstream failure theo mặc định.

**Quan trọng:** một bulkhead đầy và một circuit breaker OPEN có thể cùng xảy ra. Quan sát và phân loại cần giữ nguyên sự khác biệt để chọn biện pháp sửa đúng.

## 17. Fail fast hay đợi trong queue?

Có hai chính sách chính khi bulkhead đầy:

1. **Fail fast:** không cấp permit, trả lỗi ngay.
2. **Wait bounded:** chờ permit trong một thời gian ngắn, rồi từ chối nếu vẫn đầy.

Không nên chờ vô hạn. Chờ càng lâu:

- Càng tốn thread/request context hoặc queue memory.
- Càng gần hết business deadline.
- Càng làm tail latency tăng.
- Càng có nguy cơ request hết deadline **trước khi kịp được gửi**.

**Ví dụ quyết định:**

| Bối cảnh | Hướng tiếp cận |
|---|---|
| API tương tác SLA thấp | Fail fast hoặc wait rất ngắn, có deadline |
| Background batch có queue bền vững | Queue công việc ở tầng workflow, không phải đợi permit vô hạn |
| Payment POST đã được ghi nhận như ý định nghiệp vụ | Không gộp fail-fast HTTP với kết quả giao dịch; quản lý trạng thái bền vững |
| WebClient reactive trên event loop | Fail fast/non-blocking admission; tránh semaphore wait blocking |
| Đọc cache/dữ liệu không tối quan trọng | Có thể dùng fallback có điều kiện rõ |
| Downstream quota giới hạn nghiêm ngặt | Phối hợp rate limiter và concurrency limit |

### Local rejection phải đi đâu?

Ở tầng gateway, một `BulkheadFullException` có thể được ánh xạ thành `DependencyCapacityException` hoặc `InventoryTemporarilyUnavailable`. Ở controller, ứng dụng chọn status trả cho **caller của chính ứng dụng**, có thể là `503` với lỗi tạm thời hoặc `429` theo contract admission/rate limit.

Nhưng tuyệt đối không viết log “Inventory returned HTTP 503” khi **không hề có request tới Inventory**.

Nếu không có fallback hợp lệ, trả lỗi có thông tin chẩn đoán phù hợp thay vì giả một giá trị thành công như `stock.available=0`. “Không đủ capacity để tra tồn kho” **không tương đương** “hết hàng”.

## 18. Tác dụng của cancellation và timeout lên permit

Khi caller hủy HTTP request, bulkhead phải tránh giữ permit vĩnh viễn.

### Đồng bộ

Với Java `Semaphore` hoặc Resilience4j `Bulkhead.decorateSupplier` bao quanh một lời gọi đồng bộ, `finally`/decorator cần release permit khi method kết thúc, kể cả exception. Tuy nhiên, nếu thread I/O bị kẹt và transport không phản ứng đúng với interrupt, **method có thể chưa kết thúc** và permit còn bị giữ đến khi timeout thực sự có tác dụng.

Do đó cần các transport timeouts độc lập.

### Reactive

Với Resilience4j `BulkheadOperator`, release được thực hiện theo lifecycle subscription qua complete/error/cancel. Nhưng cancellation từ `Mono.timeout` có thể được phát trước khi socket/connection được giải phóng hoàn toàn; **không dùng available permits như bằng chứng mọi HTTP resource đã dọn xong**.

### Bất đồng bộ CompletableFuture

Khi code tự bao quanh `sendAsync`, nếu hoàn thành future hoặc cancellation callback release permit, cần kiểm tra:

- Future nào là owner của HTTP exchange gốc?
- Cancel future tổng hợp có truyền xuống child requests không?
- Callback có thể chạy đồng thời/race và release hai lần không?
- HTTP transport đã dừng thực sự hay chỉ best-effort cancel?
- Response body dạng stream đã được đóng chưa?

Dùng resource-aware operator/decorator nếu có, test concurrency và cancellation trước khi triển khai một lớp async bulkhead tự viết.

## 19. Fallback: giảm chất lượng có kiểm soát, không làm sai nghiệp vụ

Bulkhead rejection thường mở ra câu hỏi: “Nếu Inventory quá tải, có thể trả giá trị mặc định được không?”

Cần phân biệt **fallback an toàn về nghiệp vụ** với **che giấu lỗi**:

| Operation | Fallback có thể chấp nhận? | Điều kiện |
|---|---|---|
| Đọc danh sách sản phẩm gợi ý | Cache cũ có nhãn stale | Business cho phép hiển thị dữ liệu cũ |
| Đọc giá tham khảo | Cache có TTL và timestamp | Không dùng giá cũ để thanh toán nếu contract cấm |
| Kiểm tra số lượng tồn kho trước đặt hàng | Thường không nên trả 0 hoặc số bịa | Trả “tạm thời không xác minh được” |
| Xác minh token/quyền | Không được mặc định cấp quyền | Fail closed theo security policy |
| Tạo thanh toán | Không được trả “thành công giả” | Durable operation + idempotency/reconciliation |
| Ghi log phụ trợ | Có thể chuyển sang queue giới hạn | Không mất dữ liệu bắt buộc/tuân thủ |

Một fallback phải rõ trong API contract: `status=STALE` hoặc `availability=UNKNOWN` khác `availability=ZERO`. Nếu không có fallback an toàn, fail fast minh bạch tốt hơn báo thành công sai.

## 20. Quan sát bulkhead theo hệ thống phụ thuộc

Một policy đúng cần có metric để kiểm tra cả khi bình thường và khi downstream bị chậm.

Resilience4j `Bulkhead` cung cấp snapshot metrics như:

```java
import io.github.resilience4j.bulkhead.Bulkhead;

public final class InventoryBulkheadMetrics {
    public static void print(Bulkhead bulkhead) {
        Bulkhead.Metrics metrics = bulkhead.getMetrics();

        int max = metrics.getMaxAllowedConcurrentCalls();
        int available = metrics.getAvailableConcurrentCalls();
        int inFlightEstimate = max - available;

        System.out.printf(
                "bulkhead=%s max=%d available=%d inFlight=%d%n",
                bulkhead.getName(), max, available,
                inFlightEstimate);
    }
}
```

Đây là snapshot quan sát. `max - available` là **số permits đã cấp** tại thời điểm đo, không nhất thiết chính xác bằng số TCP connections đang sử dụng hoặc số HTTP requests đã tới server. Nếu metrics được scrape không đồng bộ, các số có thể thay đổi giữa lần đọc.

Bảng chỉ số nên có:

| Metric/thuộc tính | Ví dụ | Cần hiểu gì? |
|---|---|---|
| `bulkhead.max_concurrent_calls` | 12 | Giới hạn policy |
| `bulkhead.available_permits` | 2 | Còn khả năng nhận thêm không |
| `bulkhead.calls_in_flight` | 10 | Số calls đã được chấp nhận |
| `bulkhead.rejected.count` | 45/phút | Bao nhiêu calls bị local rejection |
| `bulkhead.wait.duration` | p95=20ms | Chỉ có ý nghĩa nếu policy cho chờ |
| `http.client.duration` | p95/p99 | Độ trễ HTTP attempts |
| `pool.leased/available/pending` | Theo route | Sức ép connection pool |
| `circuit.state` | CLOSED/OPEN/HALF_OPEN | Tình trạng mạch |
| `retry.attempts` | 1,2,3 | Retry amplification |
| `downstream.service` | inventory | Phân biệt phụ thuộc |
| `failure.kind` | BULKHEAD_REJECTED / CONNECT / RESPONSE | Phân loại lỗi |

Tên metric trong bảng mang tính **minh họa**. Metric thật do Resilience4j/Micrometer/Actuator/registry và version quyết định; cần đối chiếu endpoint metrics của ứng dụng, không mặc định Prometheus có đúng tên biểu diễn trên.

### Không để label gây nổ cardinality

Tag theo tên downstream và loại operation có kiểm soát. Tránh gắn raw URI chứa SKU/order ID, token, tenant ID có số lượng lớn hoặc body vào metric. Dùng URI template như `/v1/stock?sku={sku}` và các chiều thấp-cardinality.

### Những dấu hiệu cần cảnh báo

- Bulkhead rejection tăng trong nhiều cửa sổ thời gian liên tiếp.
- Available permits thường xuyên bằng 0 cùng với p95/p99 HTTP latency tăng.
- Pool pending tăng dù bulkhead đã giới hạn: cần xem route sizing hoặc phạm vi giới hạn có bao cả thời gian chờ lease không.
- Retry attempts tăng cùng rejected count: policy retry có thể đang khuếch đại tải.
- Inventory rejection tăng nhưng Payment latency không đổi: isolation có thể đang làm đúng vai trò.
- Payment latency cũng tăng: còn có shared bottleneck chưa được cô lập như CPU/DB/network/connection manager.

**Mục tiêu không phải luôn giữ rejection count bằng 0 bằng cách tăng permits vô hạn.** Một số rejections có thể là hành vi đúng để giữ hệ thống còn hoạt động.

## 21. Kiểm thử unit: đúng concurrency limit và release

Test bulkhead phải tạo điều kiện nhiều lời gọi **thật sự chạy chồng lấn**, không chỉ gọi method tuần tự.

Ví dụ JUnit 5 cho Resilience4j semaphore bulkhead:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class InventoryBulkheadTest {

    @Test
    void rejectsSecondCallWhileFirstHoldsPermit()
            throws Exception {
        Bulkhead bulkhead = Bulkhead.of(
                "inventory-test",
                BulkheadConfig.custom()
                        .maxConcurrentCalls(1)
                        .maxWaitDuration(Duration.ZERO)
                        .build());

        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        Future<?> first = null;
        try {
            first = executor.submit(
                    Bulkhead.decorateRunnable(bulkhead, () -> {
                        entered.countDown();
                        try {
                            if (!release.await(3, TimeUnit.SECONDS)) {
                                throw new IllegalStateException(
                                        "Test latch timeout");
                            }
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(ex);
                        }
                    }));

            assertTrue(entered.await(2, TimeUnit.SECONDS));
            assertEquals(0, bulkhead.getMetrics()
                    .getAvailableConcurrentCalls());

            assertThrows(BulkheadFullException.class,
                    () -> Bulkhead.decorateRunnable(
                            bulkhead, () -> {}).run());

        } finally {
            release.countDown();
            if (first != null) {
                first.get(4, TimeUnit.SECONDS);
            }
            executor.shutdownNow();
        }

        assertEquals(1, bulkhead.getMetrics()
                .getAvailableConcurrentCalls());
    }
}
```

Test dùng latch thay vì phụ thuộc vào `Thread.sleep()` để xác định thứ tự. Cần cleanup trong mọi nhánh. Trong test thực tế, nên bảo đảm `executor.shutdownNow()` xảy ra **kể cả khi `first.get(...)` ném exception** bằng finally lồng nhau; mẫu trên minh họa cấu trúc chính của việc giữ permit và từ chối caller thứ hai.

**Những assertion quan trọng:** request thứ hai không chạy protected body, không có permit leak, request sau tiếp tục được chấp nhận khi phép tính hoàn thành.

### Thêm test khi operation ném exception

```java
assertThrows(IllegalStateException.class,
        () -> Bulkhead.decorateRunnable(
                bulkhead,
                () -> { throw new IllegalStateException("boom"); })
                .run());

assertEquals(1,
        bulkhead.getMetrics().getAvailableConcurrentCalls());
```

Điều này kiểm tra permit được trả khi operation kết thúc lỗi. Với reactive, còn cần test termination bằng `CANCEL`.

## 22. Kiểm thử reactive cancellation với StepVerifier

Một Test Reactor có thể xác nhận bulkhead không giữ permit sau khi publisher bị cancel:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveBulkheadTest {
    @Test
    void releasesPermitWhenSubscriptionCancelled() {
        Bulkhead bulkhead = Bulkhead.of(
                "reactive-inventory",
                BulkheadConfig.custom()
                        .maxConcurrentCalls(1)
                        .maxWaitDuration(Duration.ZERO)
                        .build());

        Mono<String> never = Mono.<String>never()
                .transformDeferred(BulkheadOperator.of(bulkhead));

        StepVerifier.create(never)
                .then(() -> assertEquals(0, bulkhead.getMetrics()
                        .getAvailableConcurrentCalls()))
                .thenCancel()
                .verify();

        assertEquals(1, bulkhead.getMetrics()
                .getAvailableConcurrentCalls());
    }
}
```

Đây là **test lifecycle của Reactor operator**, không chứng minh Netty socket đã dừng truyền dữ liệu. Muốn xác nhận network cleanup, cần WebClient qua HTTP mock server, đo request count, connection provider và trạng thái khi cancel body stream. Nếu cleanup bất đồng bộ, chờ một điều kiện có timeout test hợp lý thay vì assert tại một mili giây cố định.

### Reactor retry test phải đếm subscriptions/attempts

Khi bulkhead nằm **trong** retry operator, mỗi retry xin permit mới. Một test nên dùng `AtomicInteger` đếm subscriptions từ mock publisher hoặc HTTP mock server và xác minh:

1. GET tạm thời lỗi rồi thành công chỉ thử đúng số lần cho phép.
2. Nếu bulkhead đầy, không tạo thêm HTTP request trong attempt bị từ chối.
3. Nếu caller cancel trong thời gian backoff, không có attempt tiếp theo.
4. Backoff diễn ra khi permit đã được release theo policy.
5. Tổng deadline được tôn trọng, không reset ở mỗi retry.

## 23. Integration test với HTTP mock server và lỗi mạng bất thường

Unit test semaphore không chứng minh cách RestClient/WebClient thực sự sử dụng pool, TLS hoặc timeout. Cần thêm HTTP mock server (WireMock, MockWebServer hoặc server test phù hợp) và fault injection.

| Kịch bản | Thiết lập | Điều phải chứng minh |
|---|---|---|
| Inventory chậm, Pricing khỏe | Hai mock server; Inventory giữ response | Inventory bị giới hạn, Pricing vẫn tiến triển |
| Max concurrent=1 | A giữ response, B gọi cùng gateway | B rejected trước khi tới mock |
| HTTP `503` lặp lại | Mock trả 503 nhiều lần | Circuit/retry policy hoạt động đúng, không mở vô hạn |
| Bulkhead fail-fast | Không còn permits | Không có upstream HTTP status; request bị local rejection |
| Max wait ngắn | B chờ một ít rồi hết | Không vượt business deadline hoặc giữ caller vô hạn |
| Pool max per-route nhỏ | Nhiều connections bị leased | Phân biệt bulkhead rejection với pool acquisition timeout |
| TCP connect stall | Fault injection trong connect phase | Connect timeout được phân loại riêng |
| Server accept rồi không trả headers | Mock giữ response | Response timeout, không nhầm connect timeout |
| HTTP gateway trả 504 | Mock trả HTTP 504 hoàn chỉnh | Ghi nhận HTTP status thực |
| JSON sai schema | Mock `200` với dữ liệu hỏng | Contract error; permit được release |
| Stream body lớn | Giữ response stream/không hoàn tất | Permit giữ theo đúng lifecycle, cancel cleanup |
| Reactive cancellation | Subscriber dispose trong lúc body đang gửi | Permit không leak, connection resources hồi phục |
| Retry storm | Nhiều GET 503 cùng lúc | Tối đa allowed concurrency/attempts, backoff jitter |
| POST mất response | Mock ghi payment rồi cắt socket | Không retry tạo giao dịch trùng |
| Nhiều replicas | Load test trên nhiều app instances | Nhìn thấy giới hạn **theo instance**, không giả global cap |
| Shutdown có in-flight calls | Dừng app khi đang chờ | Graceful shutdown và resource release đúng |

**Không dùng handler ngủ sau khi accept connection để kết luận đã test connect timeout.** Nó đang kiểm tra response timeout. Connect stall cần proxy/network fault injection thực sự. Cũng không coi một `BulkheadFullException` là lỗi do server trả 503: trong tình huống fail-fast, mock server không nhận request đó.

### Kiểm thử tính cách ly, không chỉ rejection count

Một test có giá trị cao là **giữ Inventory bị chậm liên tục**, sau đó gọi Pricing/Payment với SLA riêng:

```text
T0: 12 Inventory calls giữ permits và HTTP responses chậm
T1: Inventory call #13 → local bulkhead rejection
T2: Pricing GET → response 200 nhanh
T3: Payment operation → vẫn có thể tiến triển theo policy riêng
T4: Giải phóng các Inventory responses
T5: Inventory calls mới được chấp nhận trở lại
```

Nếu Pricing/Payment cũng bị nghẽn, test đã phơi bày **resource chia sẻ** chưa được cô lập: executor chung cạn thread, pool tổng quá nhỏ, CPU saturation, connection provider dùng chung không cân đối, hoặc DB shared bottleneck.

## 24. Cancellation, retry và idempotency trong thanh toán

Payment API khác đọc tồn kho vì thường có tác dụng phụ. Một local bulkhead rejection trước khi gửi HTTP **không phải giao dịch đã thất bại ở server**; nó là **lời gọi chưa được phép bắt đầu** từ adapter này.

Nhưng nếu Payment được bulkhead chấp nhận, request đã gửi rồi mất response:

```mermaid
sequenceDiagram
    participant O as OrderService
    participant B as Payment Bulkhead
    participant P as Payment API
    O->>B: Xin permit
    B-->>O: Cấp permit
    O->>P: POST /payments + Idempotency-Key
    P->>P: Có thể lưu giao dịch
    Note over O,P: Response bị mất hoặc timeout
    O->>B: Release permit khi local operation kết thúc
    Note over O: Remote outcome vẫn UNKNOWN
    O->>P: Đối soát trạng thái theo operation key
    P-->>O: Trạng thái thực
```

**Release permit không chứng minh Payment thất bại hoặc rollback**. Bulkhead chỉ điều khiển concurrency, không quản lý tính chính xác của giao dịch phân tán.

Với retry:

- Không tự retry mọi `BulkheadFullException` nếu local capacity đang cạn.
- Không retry POST có tác dụng phụ với idempotency key mới.
- Nếu upstream hỗ trợ idempotency, giữ **cùng key cho một ý định giao dịch** theo contract.
- Một retry có thể là một attempt mới, cần xin permit; nên release permit trong thời gian chờ backoff nếu đang bảo vệ in-flight HTTP attempts.
- Retry budget và deadline phải tính trên **toàn operation**, không chỉ từng request.
- Khi không biết kết quả Payment, dùng query/status webhook/durable operation để đối soát.

Điều này giúp tránh tình huống bulkhead “bảo vệ hiệu năng” nhưng retry thiếu kiểm soát lại làm sai nghiệp vụ.

## 25. Các anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Một bulkhead chung cho tất cả upstream | Inventory chậm chiếm hết permits của Payment | Tách theo downstream/capacity domain |
| Tạo bulkhead mới trên mỗi request | Mỗi request có permits riêng, không giới hạn thực | Singleton bean/registry dùng chung |
| Coi bulkhead là circuit breaker | Không giới hạn in-flight khi mạch CLOSED | Áp dụng đúng cả hai khi cần |
| Coi bulkhead là rate limiter | Có thể vượt quota rps | Thêm rate limiter phù hợp |
| Coi bulkhead là connection pool | Không hiểu idle/pending/leased | Đo cả pool và bulkhead |
| maxConcurrentCalls cao hơn nhiều so với pool | Nhiều calls chờ lease, tail latency tăng | Cân đối các giới hạn và đo |
| maxWaitDuration vô hạn | Giữ request/thread/heap lâu | Fail fast hoặc bounded wait |
| Chờ semaphore blocking trên Reactor event loop | Nghẽn non-blocking I/O | Reactor-aware operator/fail-fast |
| Release permit ngay sau `sendAsync` | Thực tế còn vô số HTTP requests chạy | Release theo completion/lifecycle |
| Không release khi exception | Permits bị leak, bulkhead vĩnh viễn đầy | `finally`/decorator chuẩn |
| Release permit khi nhận response headers dù stream còn mở | Vượt giới hạn streaming concurrency | Giữ permit đến khi body hoàn tất/đóng |
| Retry bulkhead rejection ngay lập tức | Tạo local retry storm | Bounded backoff/budget hoặc fail-fast |
| Tính rejection là HTTP 503 của upstream | Sai taxonomy và giám sát | Ghi local overload riêng |
| Circuit breaker đếm mọi local rejection là upstream failure | Mạch có thể OPEN vì policy nội bộ | Cấu hình classifier/exceptions |
| Trả tồn kho bằng 0 khi bulkhead đầy | Biến thiếu dữ liệu thành “hết hàng” | Trả unknown/unavailable theo contract |
| Fail-open khi kiểm tra quyền/token | Rủi ro bảo mật | Fail closed khi bảo vệ xác thực |
| Tin bulkhead local giới hạn cả cluster | N replica có thể nhân số calls | Capacity planning/quota tổng |
| Đóng pool để hủy một request | Phá các requests khác | Hủy theo handle, quản lý pool lifecycle |
| Chỉ unit test semaphore | Không thấy pool/TLS/timeout/response leak | Integration tests có mock server |
| Tăng permits để xóa mọi rejection | Có thể dồn tải làm upstream tệ hơn | Theo SLA/capacity và đo reject rate |

## 26. Checklist triển khai theo từng đối tác

Có thể dùng checklist sau trong thiết kế một HTTP adapter:

- [ ] Đã xác định **downstream/capacity domain** cần cô lập (Inventory, Pricing, Payment...).
- [ ] Đã biết concurrency/quota mà upstream cho phép hoặc có đo tải để ước lượng.
- [ ] Bulkhead được tạo **một lần** theo application context, không tạo mỗi request.
- [ ] Tách chính sách theo các phụ thuộc, đồng thời kiểm tra tài nguyên toàn cục còn chia sẻ.
- [ ] Đã quyết định semaphore hay thread-pool bulkhead và giải thích lý do.
- [ ] Đã giới hạn thời gian chờ permit/queue, không chờ vô hạn.
- [ ] Đã cấu hình connect, pool acquire, response timeout và business deadline riêng.
- [ ] Đã làm rõ phạm vi permit: đến hết HTTP response body, không release sớm.
- [ ] Với WebClient, permit được quản lý theo **subscription lifecycle**, không theo thời điểm tạo Mono.
- [ ] Với async JDK HttpClient, callback/cancellation không release permits sai hoặc hai lần.
- [ ] Retry không giữ permit qua backoff ngoài ý muốn và không retry local rejection thành storm.
- [ ] Circuit breaker không nhầm local rejection với upstream failure.
- [ ] Đã giữ đúng idempotency/đối soát cho POST có tác dụng phụ.
- [ ] Local overload được ánh xạ thành domain/API error minh bạch, không giả response thành công.
- [ ] Metrics có available/inflight/rejected và correlation với HTTP latency/pool stats.
- [ ] Đã kiểm thử concurrent calls, exception, timeout, cancellation và shutdown.
- [ ] Đã xác nhận hành vi khi scale nhiều replicas và giới hạn tổng từ upstream.

## 27. Câu hỏi tự kiểm tra

1. Vì sao Inventory API chậm có thể làm Pricing/Payment chậm dù hai dịch vụ kia vẫn khỏe?
2. Bulkhead khác circuit breaker, rate limiter và connection pool như thế nào?
3. `maxConcurrentCalls=12` đếm 12 TCP connections hay 12 protected operations?
4. Tại sao một connection idle không phải một bulkhead in-flight call?
5. Chọn bulkhead theo mỗi endpoint hay theo downstream service khi nhiều endpoint chia sẻ cùng quota?
6. Vì sao tạo `Bulkhead.of("inventory")` trong mỗi request làm hỏng cơ chế cô lập?
7. Dùng định luật Little để ước lượng concurrency trung bình thế nào?
8. Nếu có 10 replicas, mỗi replica maxConcurrentCalls=20, tổng concurrency tiềm năng là bao nhiêu?
9. Vì sao tăng maxConcurrentCalls không nhất thiết làm tăng throughput của upstream đã quá tải?
10. Semaphore bulkhead khác thread-pool bulkhead ở overhead và queueing thế nào?
11. Virtual threads Java 21 có làm cho bulkhead không còn cần thiết không?
12. Vì sao `tryAcquire(50ms)` không phải TCP connect timeout?
13. Khi một `Semaphore.tryAcquire` thất bại, có nên gọi `release()` không?
14. Vì sao `finally` trong code blocking bảo vệ khỏi permit leak?
15. Với streaming body, release permit tại thời điểm nào mới đúng?
16. Vì sao release ngay sau `sendAsync` làm vượt concurrency limit?
17. `Bulkhead.decorateSupplier` của Resilience4j giúp gì cho RestClient?
18. Khi nào `BulkheadFullException` xuất hiện và có nghĩa upstream đã trả HTTP status không?
19. Vì sao WebClient cold Mono cần bulkhead được áp theo subscription thay vì tạo Mono?
20. `BulkheadOperator` trong Reactor phải xử lý những terminal signals nào?
21. Nếu đặt bulkhead bên trong retry, permit có bị giữ trong thời gian backoff không?
22. Nếu đặt bulkhead bao quanh retry, điều gì thay đổi về phạm vi concurrency?
23. Tại sao retry bulkhead rejection ngay lập tức thường không nên?
24. HTTP/2 multiplexing làm thay đổi cách liên hệ concurrent requests và physical connections thế nào?
25. Nếu bulkhead max=100 nhưng Apache pool max per route=10, hiện tượng gì có thể xảy ra?
26. Tại sao rate limiter 100 rps không bảo đảm tối đa 12 calls đang chạy?
27. Circuit breaker có nên coi mọi BulkheadFullException là lỗi upstream không?
28. Có nên trả `available=0` khi không gọi được Inventory do local overload không?
29. Vì sao release Payment permit không chứng minh thanh toán rollback?
30. Test dùng latch có lợi gì so với chỉ `Thread.sleep()`?
31. Test nào chứng minh Inventory bị cô lập nhưng Pricing vẫn có thể trả lời?
32. Vì sao cần test cancellation của WebClient và resource cleanup qua HTTP mock server?
33. Nếu bulkhead metrics cho thấy permits rảnh nhưng pool pending cao, cần kiểm tra những gì?
34. Những metric nào phải phân biệt local rejection, HTTP error và transport timeout?
35. Khi nào cần giới hạn toàn cluster thay vì chỉ dùng bulkhead per instance?

## 28. Tài liệu tham khảo theo công nghệ

- **Resilience4j Bulkhead**: [Tài liệu chính thức](https://resilience4j.readme.io/docs/bulkhead) về semaphore bulkhead, thread-pool bulkhead và cấu hình giới hạn.
- **Resilience4j Spring Boot 3**: [Tích hợp Spring Boot](https://resilience4j.readme.io/docs/getting-started-3), gồm các module và cấu hình theo instance.
- **Resilience4j Reactor**: tài liệu/reference về `BulkheadOperator` trong module `resilience4j-reactor`, kiểm tra version và package khi dùng.
- **Java SE 21**: [Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html) và [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html).
- **Spring Framework 6.1**: [REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) (RestClient/WebClient), HTTP request factories và reactive connectors.
- **Apache HttpClient 5**: Javadoc của `PoolingHttpClientConnectionManager` và `PoolStats` để phân biệt leased/available/pending với bulkhead permits.
- **Project Reactor**: `Mono`/`Flux`, `transformDeferred`, `timeout`, `retryWhen`, cancellation và `StepVerifier`.

Khi triển khai thực tế, kiểm tra dependency versions do dự án quản lý và kiểm thử đường truyền thật; tài liệu mới nhất của một thư viện có thể khác chi tiết API trong Spring Boot 3.3.

**Ghi nhớ:** **Cô lập số lời gọi đồng thời theo hệ thống phụ thuộc** là giới hạn số operations *in-flight* mà mỗi downstream được phép nhận từ một ứng dụng. Dùng semaphore hoặc thread-pool bulkhead với scope theo capacity domain, tạo instance dùng chung và giữ permit suốt vòng đời công việc thực sự. Bulkhead khác circuit breaker, rate limiter, connection pool và timeout; muốn hệ thống tin cậy cần phối hợp chúng nhưng không chồng queue/retry vô tội vạ. Với RestClient, bảo vệ lời gọi blocking qua decorator; với WebClient, bảo vệ **subscription lifecycle** và xử lý cancel; với JDK HttpClient async, không release permit ngay khi future được tạo. Đo rejection, in-flight, latency, pool pressure, giữ đúng deadline/idempotency và kiểm thử dưới lỗi mạng để Inventory chậm không kéo sập Pricing, Payment hay toàn OrderService.
