# Giới hạn thread, connection và số request đang xử lý độc lập nhau

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, thiết kế một HTTP client tin cậy đòi hỏi gửi đúng URI, method, headers và body; xác thực, phân loại response/lỗi, đặt timeout, retry, quản lý kết nối và kiểm thử những trạng thái mạng bất thường. Khi có nhiều lời gọi đồng thời, ba câu hỏi thường bị gộp làm một: **ứng dụng có bao nhiêu thread?**, **transport có bao nhiêu HTTP connections?**, và **đang có bao nhiêu logical requests chưa hoàn tất?**

Bài thuộc chương **Đồng thời và tải**, tập trung vào việc **giới hạn thread, connection và số request đang xử lý một cách độc lập**. Ba giới hạn liên quan nhau nhưng **không tương đương**. Một HTTP/2 connection có thể chứa nhiều concurrent streams; một HTTP/1.1 request chậm có thể chiếm connection mà thread đang chờ; một WebClient reactive có thể có hàng nghìn requests đang chờ dù rất ít event-loop threads. Nếu chỉ tăng số threads hoặc số connections mà không có giới hạn in-flight, sự cố tải có thể chuyển từ chỗ nghẽn này sang chỗ nghẽn khác.

Bài sử dụng Java 17+, JDK `HttpClient`, Apache HttpClient 5, Spring `RestClient`/`WebClient`, Reactor Netty, OkHttp 4.x và Resilience4j 2.x theo các ví dụ minh họa. Các API phụ thuộc phiên bản phải được kiểm tra trên build của dự án. URL `https://api.partner.example` chỉ dùng để giải thích, không phải endpoint thật.

> **Nguyên tắc:** **Thread limit** kiểm soát năng lực thực thi và số việc blocking; **connection limit** kiểm soát tài nguyên transport; **in-flight limit** kiểm soát số yêu cầu logic đang được phục vụ hoặc đang chờ hoàn tất. Muốn hệ thống chịu tải ổn định phải chọn **cả ba ngân sách**, cộng bounded queue, deadline, retry policy và phạm vi cô lập per-upstream.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt worker thread, event loop, TCP/TLS connection, HTTP/2 stream, queued task và in-flight HTTP request.
2. Giải thích tại sao `maxThreads=100`, `maxConnections=20` và `maxConcurrentCalls=10` là ba thông số không thay thế nhau.
3. Tính xấp xỉ concurrency trung bình từ throughput và latency bằng **định luật Little**, đồng thời nhận diện giới hạn của phép tính.
4. Hiểu khi nào thread chờ pool, chờ I/O, chạy CPU và khi nào reactive không cần một thread riêng cho mỗi request.
5. Cấu hình Apache HttpClient 5 connection limits/lease timeout riêng với Java executor và semaphore.
6. Cấu hình Reactor Netty `ConnectionProvider` khác với concurrency operator `flatMap(..., concurrency)` hoặc reactive bulkhead.
7. Tránh hiểu nhầm OkHttp `ConnectionPool` là hard limit active calls và `Dispatcher` điều khiển cả synchronous calls.
8. Tổ chức JDK `HttpClient` với semaphore hoặc bộ giới hạn concurrency có vòng đời đúng.
9. Chọn bounded queue, fail-fast, timeout và giới hạn in-flight theo **logical dependency**.
10. Kiểm thử bằng HTTP server loopback: một request đang treo, request kế tiếp bị giới hạn dù còn khả năng tạo thread; và upstream khác vẫn hoạt động nếu có ngân sách riêng.
11. Đọc số liệu pool leased/available/pending, executor active/queue, in-flight calls và HTTP/2 streams để phân biệt nghẽn.
12. Phát hiện retry storm, leak response body, cancellation không trả permit và các giới hạn khi scale nhiều replicas.

## 2. Ba loại giới hạn và tài nguyên mà chúng bảo vệ

| Giới hạn | Đơn vị | Câu hỏi trả lời | Ví dụ | Không tự bảo đảm |
| --- | --- | --- | --- | --- |
| **Thread limit** | Số OS/platform threads hoặc concurrency của executor | Bao nhiêu tác vụ có thể chạy/chờ blocking trên thread cùng lúc? | Executor 16 worker threads | Không giới hạn số connection nếu có async calls; không giới hạn số in-flight reactive requests |
| **Connection limit** | TCP/TLS connections hoặc connection slots theo engine/route | Có bao nhiêu kết nối mạng có thể giữ/mở trong pool? | Apache HC5 `maxConnTotal=24` | Không tương đương số request khi HTTP/2 multiplex; không giới hạn logical tasks đang chờ |
| **In-flight request limit** | Số lời gọi logic chưa hoàn tất (concurrency permits) | Có tối đa bao nhiêu lời gọi tới upstream đang được cho phép? | Semaphore hoặc Bulkhead 12 permits | Không tự giới hạn sockets nếu một call tạo nhiều HTTP exchanges/connections |
| **Queue bound** | Số tác vụ chờ | Bao nhiêu việc được đợi slot trước khi từ chối? | `ArrayBlockingQueue<>(20)` | Không giới hạn thời gian chờ nếu thiếu deadline |
| **Rate limit** | Số attempts mỗi đơn vị thời gian | Downstream nhận tối đa bao nhiêu requests/giây? | 100 requests/s | Không chặn các calls kéo dài khiến in-flight tăng |
| **Business deadline** | Thời gian cho cả workflow | Bao lâu trước khi caller ngừng chờ/thử lại? | 3 giây | Không xác nhận server đã rollback khi hết hạn |

**Số request đang xử lý** có thể được định nghĩa ở nhiều ranh giới. Trong bài, *in-flight logical call* là lời gọi đã được bộ giới hạn cho phép nhưng chưa kết thúc ở ranh giới đã chọn (ví dụ **nhận và xử lý xong response body**). Nếu ứng dụng chỉ giữ permit đến khi nhận response headers, một download còn kéo dài vẫn có thể giữ connection/stream mà không được tính vào in-flight limit. Vì vậy phải định nghĩa **điểm bắt đầu và điểm kết thúc** trước khi đo hoặc áp hạn mức.

### 2.1. Một HTTP call sử dụng những tài nguyên nào?

~~~mermaid
flowchart TD
    A["Task được tạo / request vào ứng dụng"] --> B["Hàng đợi executor"]
    B --> C["Worker thread hoặc reactive subscription"]
    C --> D["Lấy in-flight permit"]
    D --> E["Đợi connection/stream từ HTTP transport"]
    E --> F["DNS/TCP/TLS hoặc reuse connection"]
    F --> G["Gửi request, chờ headers/body"]
    G --> H["Decode/consume response"]
    H --> I["Thả permit, giải phóng body/connection"]
    D -- "Không có permit" --> J["Reject / bounded waiting"]
    E -- "Pool acquire timeout" --> K["Fail-fast / phân loại lỗi"]
~~~

Thứ tự trên là sơ đồ học thuật. Trong một hệ thống reactive, subscription/permit có thể xảy ra **trước** khi có bất kỳ thread được giữ riêng. Trong hệ thống blocking, một worker thread có thể bị chiếm trong lúc chờ lấy connection từ pool.

### 2.2. Thread không đồng nghĩa connection

Một thread có thể:

- Chạy mã CPU khi chưa gửi request.
- Bị block đợi semaphore hoặc queue.
- Bị block chờ một connection từ pool.
- Chờ response trên connection đã được cấp.
- Sau khi hoàn tất, xử lý nhiều request khác nhau trên cùng thread theo thời gian.

Một connection có thể:

- Idle trong pool, **không** có thread nào đang block vì nó.
- Phục vụ một HTTP/1.1 request/response tại một thời điểm trong cách dùng phổ biến.
- Phục vụ **nhiều HTTP/2 streams** đồng thời.
- Bị giữ bởi response body chưa được đóng/tiêu thụ.
- Sử dụng nhiều lần bởi các logical requests tuần tự.

Vì vậy, không dùng đẳng thức `threads = connections = in-flight requests`.

### 2.3. Connection không đồng nghĩa một request

Trong HTTP/1.1, thường một connection phục vụ một request/response đang hoạt động; 20 active connections thường là một giới hạn gần đúng cho **đồng thời ở tầng transport đó**. Nhưng còn các requests **chờ pool**, queued tasks, retries và redirects.

Trong HTTP/2, nhiều streams có thể chung một TCP connection. Client cấu hình một hoặc vài connections vẫn có thể xử lý nhiều HTTP requests đồng thời. Số concurrent streams phụ thuộc server `SETTINGS_MAX_CONCURRENT_STREAMS`, flow control và behavior của HTTP engine; connection count **không phải** hard cap request concurrency.

### 2.4. Một thread có thể xử lý nhiều requests

Spring WebFlux/Reactor Netty có các **event-loop threads** xử lý non-blocking I/O cho nhiều connections và subscriptions. Một số ít event loops có thể phục vụ rất nhiều requests; điều đó **không có nghĩa** không cần giới hạn in-flight/pending/body memory.

Ngược lại, ứng dụng blocking kiểu worker-per-request có thể chiếm một platform thread cho mỗi call đang chờ. Tăng threads cho phép chờ nhiều hơn nhưng cũng có thể tăng heap, stack memory, context switching và tải dồn xuống upstream.

## 3. Ba con số minh họa: 16 threads, 8 connections, 40 in-flight calls

Giả sử service đồng bộ có:

- Executor: tối đa **16 worker threads**.
- HTTP/1.1 pool: tối đa **8 connections** tới Orders.
- Concurrency gate: tối đa **40 logical calls** đang được phép, tính cả lúc chờ pool.
- Queue executor: tối đa **100 tasks** đang đợi worker.

Hệ quả có thể xảy ra:

1. 8 threads đang dùng 8 HTTP connections và chờ response.
2. 8 threads còn lại đang **đợi connection từ pool**, chưa thực hiện HTTP exchange mới.
3. 24 in-flight permits vẫn còn nhưng **không có worker thread** để thực sự chạy.
4. 100 tasks tiếp tục ở queue executor nếu upstream chậm.
5. Nếu caller tiếp tục gửi, executor queue có thể đầy và reject.

Cấu hình `maxInFlight=40` **không tạo thêm 40 threads**, cũng không biến 8 HTTP/1.1 connections thành 40 active connections. Nó chỉ đặt một **trần khác** trên số logical operations trong phạm vi gate. Một limit lớn hơn giới hạn tài nguyên thực tế vẫn có thể hữu ích để chứa một bounded wait nhỏ, nhưng nếu quá lớn sẽ làm latency p99 và memory tăng.

Đảo chiều: một WebClient reactive có **8 event-loop threads**, provider cho tối đa **16 connections**, và upstream hỗ trợ HTTP/2. 100 subscriptions có thể vẫn đang in-flight vì nhiều streams cùng một connection, không hề yêu cầu 100 Java threads. Nếu bạn muốn **tối đa 20 logical calls tới Payments** thì phải có bộ giới hạn in-flight/bulkhead tương ứng.

## 4. Thread pool, executor queue và request admission

Trong ứng dụng đồng bộ, executor quản lý **thread để thực thi tasks**, thường có worker count và task queue. Không phải mọi thread dùng bởi JVM đều thuộc executor bạn khai báo: HTTP engine, DNS, event loop, scheduler, servlet container và GC có thể có threads khác.

### 4.1. Bẫy Executors.newFixedThreadPool

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService workers = Executors.newFixedThreadPool(16);
~~~

`newFixedThreadPool(16)` giới hạn số **worker threads** xấp xỉ 16 cho executor, nhưng dùng **queue không giới hạn theo kích thước cố định** trong triển khai thông thường. Nếu upstream treo và hàng nghìn tasks được submit, queue có thể tăng rất lớn, kéo theo latency, heap pressure và shutdown chậm.

**Kết luận:** “max threads = 16” **không đồng nghĩa** “tối đa 16 requests đang chờ/xử lý”, vì tasks có thể dồn trong queue.

### 4.2. Bounded ThreadPoolExecutor

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,                           // corePoolSize
        8,                           // maximumPoolSize
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(24), // queue có giới hạn
        new ThreadPoolExecutor.AbortPolicy());

try {
    executor.execute(() -> callOrdersService());
} catch (java.util.concurrent.RejectedExecutionException rejected) {
    // Trả lỗi overload rõ ràng; không retry vô hạn ngay.
}
~~~

`callOrdersService()` là hàm ứng dụng minh họa. Một queue tối đa 24 không có nghĩa cả hệ thống tối đa 32 network calls: những nơi khác vẫn có thể gọi client, và một task có thể tạo nhiều calls. Muốn giới hạn **tổng in-flight per-upstream**, cần bộ giới hạn nằm ở **HTTP call boundary**, không chỉ ở một executor producer.

Không dùng mặc định `CallerRunsPolicy` khi bạn không chủ ý cho thread của caller thực hiện task; policy đó có thể làm block event-loop hoặc thread phục vụ request đầu vào và tạo lan truyền quá tải.

### 4.3. Executor được tạo per-upstream hay dùng chung?

- **Executor chung:** ít thread idle, dễ quản lý hơn nhưng upstream A chậm có thể giữ hết worker threads.
- **Executor riêng:** bảo vệ worker budget cho upstream quan trọng, song tăng tổng threads/memory.
- **Semaphore per-upstream trên executor chung:** bảo vệ in-flight calls từng downstream nhưng một task đang chờ permit có thể vẫn giữ worker thread. Nên lấy admission sớm, fail-fast hoặc tổ chức async queues phù hợp.
- **Reactive WebClient:** không tạo executor blocking-per-request chỉ để HTTP; ưu tiên non-blocking pipeline với bulkhead phù hợp.

Tách executor không thay thế connection pool separation; cả hai còn chia sẻ CPU, process memory, file descriptors và network.

## 5. In-flight limit là lớp bảo vệ nghiệp vụ theo upstream

Một **in-flight permit** đại diện quyền thực hiện một logical HTTP operation đang mở. Nó ngăn việc một upstream chậm nhận lượng calls cao hơn khả năng chịu đựng, bất kể số socket hay threads được cấp.

Ví dụ:

- Orders GET: tối đa 12 logical calls in-flight.
- Payments POST: tối đa 8 logical calls in-flight.
- Documents streaming: tối đa 3 streams in-flight.

Nếu Documents giữ ba download lâu, Orders vẫn có ngân sách 12 permits riêng. **Không dùng một semaphore chung** khi mục tiêu là ngăn một upstream chiếm toàn bộ slots của upstream khác.

### 5.1. Semaphore cho blocking HTTP call

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class InFlightGate {
    private final Semaphore permits;

    public InFlightGate(int maxConcurrent) {
        if (maxConcurrent <= 0) {
            throw new IllegalArgumentException("maxConcurrent phải > 0");
        }
        // Fair=true giảm nguy cơ starvation giữa threads đợi,
        // nhưng có thể có throughput overhead.
        this.permits = new Semaphore(maxConcurrent, true);
    }

    public <T> T execute(Callable<T> operation) throws Exception {
        if (!permits.tryAcquire(150, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException(
                    "Upstream in-flight limit đã đầy");
        }

        try {
            return operation.call();
        } finally {
            permits.release();
        }
    }

    public int availablePermits() {
        return permits.availablePermits();
    }
}
~~~

Dùng cùng một `InFlightGate` per-downstream, không tạo mới bên trong mỗi lần gọi:

~~~java
InFlightGate ordersGate = new InFlightGate(12);
InFlightGate paymentsGate = new InFlightGate(8);

String json = ordersGate.execute(() ->
        ordersRestClient.get()
                .uri("/v1/orders/{id}", "A-42")
                .retrieve()
                .body(String.class));
~~~

`ordersRestClient` là bean RestClient đã được cấu hình ở tầng transport. Gate bảo vệ toàn bộ `retrieve().body(...)`; với JSON body nhỏ, khi method hoàn tất, response đã được đọc/giải mã theo API. Nếu trả raw stream cho caller, **không được** thả permit ngay: stream vẫn có thể giữ HTTP resource.

**Không dùng `tryAcquire` blocking trên Reactor Netty event-loop.** Đoạn này dành cho lời gọi đồng bộ chạy trên thread được phép block.

### 5.2. Chọn nơi lấy permit trước hay sau queue

Nếu lấy permit **sau khi** task đã vào thread pool rồi block 150 ms, nhiều tasks có thể làm cạn worker threads chỉ vì chờ gate. Nếu lấy permit **trước khi** submit task, bạn có thể reject sớm, nhưng phải đảm bảo trả permit khi task bị reject/cancel **trước khi được chạy**.

Không có một bố trí tuyệt đối đúng. Hãy ưu tiên:

1. Một admission boundary rõ ràng.
2. Bounded waiting hoặc fail fast.
3. Permit được thả **chính xác một lần** ở mọi nhánh completion/error/cancel.
4. Không giữ permit khi chỉ nằm trong một queue rất dài, trừ khi policy cố ý tính queue vào concurrency.
5. Dùng thư viện bulkhead đã được kiểm thử khi ứng dụng có nhiều race conditions.

### 5.3. Một retry có thể tạo nhiều physical requests

Nếu `operation.call()` ở trên bên trong chứa Resilience4j Retry hoặc Feign Retryer, **một permit** có thể cho phép **nhiều HTTP attempts tuần tự**. Gate giới hạn số **logical operations**, không tự giới hạn số attempts mỗi giây. Cần thêm retry budget/rate limiter đặt đúng tầng và đo actual request count.

Nếu HTTP transport phát nhiều requests đồng thời từ một logical call (fan-out, hedged requests), một permit vẫn không phải hard cap physical requests.

## 6. HTTP/1.1 và HTTP/2: vì sao số connection không giới hạn request giống nhau

### 6.1. HTTP/1.1

Trong cách dùng client phổ biến, một HTTP/1.1 connection phục vụ một exchange đang hoạt động, rồi được trả về pool khi response body được tiêu thụ/đóng. Giả sử pool max 8 connections, 20 threads gọi đồng thời:

- Tối đa khoảng 8 exchanges HTTP/1.1 dùng connection tại cùng thời điểm trong route đó.
- Những calls còn lại có thể **đợi pool**, chiếm threads nếu client blocking.
- Nếu queue chờ pool không bị giới hạn, số task chờ vẫn có thể tăng.
- Khi body không được đóng, leased connections có thể không quay về pool dù server đã gửi headers.

### 6.2. HTTP/2

HTTP/2 cho phép multiplexing nhiều streams trong một connection. Vì vậy:

- `maxConnections=1` **không đồng nghĩa** chỉ có một request in-flight.
- Concurrent streams bị giới hạn bởi protocol settings và implementation, không chỉ connection cap.
- Flow control có thể làm stream này ảnh hưởng latency/memory của stream khác dù cùng TCP socket.
- Khi một stream bị cancel, server có thể thấy `RST_STREAM`; điều đó không tự rollback business transaction đã hoàn tất.
- Một provider có thể mở thêm connections theo hành vi/sức chứa của nó; phải xem engine và version thực tế.

Do đó, muốn “Payments tối đa 10 lời gọi đang xử lý” thì **in-flight gate 10** mới diễn đạt đúng mục tiêu, không phải “đặt HTTP/2 connections=10”.

### 6.3. HTTP keep-alive và idle connections

Connection idle vẫn có thể tiêu thụ socket/file descriptor nhưng **không** tương ứng một request đang chạy. Ngược lại, nếu 100 GET sử dụng cùng vài HTTP/2 connections, số in-flight có thể rất lớn dù socket count nhỏ.

Một dashboard chỉ hiển thị “pool active connections = 3” không thể kết luận dependency chỉ nhận ba requests đồng thời.

## 7. Apache HttpClient 5: connection manager và thread pool độc lập

Apache HttpClient 5 classic có connection manager cho HTTP connections, nhưng nó **không tạo một giới hạn worker threads chung cho mọi caller**. Nếu 100 application threads gọi `CloseableHttpClient.execute(...)`, một số có thể đợi pool.

### 7.1. Tạo connection pool với các giới hạn

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(12)
                .setMaxConnPerRoute(8)
                .build();

RequestConfig config = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(config)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

// Apache classic giới hạn connections; nó không giới hạn số
// Java threads có thể đang cố gọi apache.execute(...).
~~~

**Ý nghĩa:**

- `setMaxConnTotal(12)` giới hạn số connections của **manager này**, không phải tổng tất cả HTTP clients/JVM.
- `setMaxConnPerRoute(8)` giới hạn mỗi route trong manager, không cấp cứng “8 slot dự trữ” cho mọi upstream.
- `setConnectionRequestTimeout(300ms)` giới hạn thời gian chờ lấy connection từ pool, **khác TCP connect timeout**.
- `setResponseTimeout(3s)` điều khiển chờ response theo Apache implementation, không phải deadline xuyên retries.
- `disableAutomaticRetries()` giúp tầng ứng dụng nắm retry budget; nếu không, một supplier invocation có thể tạo thêm transport attempts.
- `disableRedirectHandling()` tránh follow cross-origin Location ngoài chính sách bảo mật.

Khi thiết lập TCP connect timeout với Apache HttpClient 5, hãy dùng connection configuration/request factory API đúng **minor version**. Không suy rằng connection-request timeout cũng giới hạn TCP connect.

### 7.2. Đọc thống kê pool

~~~java
var stats = manager.getTotalStats();
int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();

System.out.printf(
        "pool leased=%d available=%d pending=%d max=%d%n",
        leased, available, pending, max);
~~~

Nếu `leased=8`, `pending=30`, thì ít nhất đang có sự cạnh tranh connection resource. Tăng `maxConnPerRoute` có thể giúp khi upstream còn capacity, nhưng cũng có thể **khiến upstream đang chậm chịu thêm tải**. Phải kiểm tra response latency, threads, pending wait và retry amplification trước khi thay limit.

### 7.3. Gắn vào Spring RestClient

~~~java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient ordersRestClient = RestClient.builder()
        .baseUrl("https://orders.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();

// Pool manager là tài nguyên shared; đóng khi application shutdown.
~~~

Spring `RestClient` không tự giới hạn số threads gọi nó, cũng không tự tạo global in-flight gate cho toàn bean. Nếu cần cùng lúc max 10 calls tới Orders, dùng `InFlightGate` hoặc Bulkhead bao đúng method HTTP, **ngoài** cấu hình connection pool.

### 7.4. Hai RestClient không chắc có hai pools

Nếu hai `RestClient` cùng dùng một `HttpComponentsClientHttpRequestFactory`/`CloseableHttpClient` và cùng manager, chúng **chia sẻ connection budget**. Khi Payments giữ nhiều connection, Orders có thể bị ảnh hưởng bởi maxTotal chung. Muốn cô lập upstream, tạo **dedicated manager** theo logical service và bộ giới hạn in-flight tương ứng.

Ngược lại, tạo mới một manager **cho mỗi request** là anti-pattern vì mất connection reuse, tăng TCP/TLS handshake, file descriptors và nguy cơ leak. Pool phải dùng chung theo dependency trong suốt lifecycle ứng dụng.

## 8. Reactor Netty ConnectionProvider không phải global request limiter

Spring `WebClient` với Reactor Netty có thể dùng `ConnectionProvider` để quản lý connections và pending-acquire queue.

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider ordersProvider =
        ConnectionProvider.builder("orders")
                .maxConnections(12)
                .pendingAcquireMaxCount(24)
                .pendingAcquireTimeout(Duration.ofMillis(400))
                .maxIdleTime(Duration.ofSeconds(30))
                .build();

HttpClient ordersHttp = HttpClient.create(ordersProvider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(3));
~~~

Giải thích:

- `maxConnections(12)` thường áp dụng **cho pool theo remote address/route** của provider. Không nhất thiết có nghĩa tổng mọi remote hosts mà provider kết nối chỉ có 12 sockets.
- `pendingAcquireMaxCount(24)` giới hạn số pending acquires của pool tương ứng, **không phải global WebClient request queue**.
- `pendingAcquireTimeout(400ms)` giới hạn đợi connection, không phải response timeout.
- `maxIdleTime` giúp quản lý idle connections, không giới hạn số logical operations.
- `CONNECT_TIMEOUT_MILLIS` giới hạn TCP connect khi cần mở kết nối mới.
- `responseTimeout` giới hạn chờ response I/O theo Reactor Netty, không tự giới hạn toàn workflow retry.

Với HTTP/2 multiplexing, quan hệ giữa active connections và active requests càng khác. Nếu WebClient gọi nhiều downstream addresses, phải đo từng pool/destination và thêm **concurrency bulkhead per logical dependency**.

### 8.1. Gắn provider vào WebClient

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

WebClient ordersWebClient = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .clientConnector(new ReactorClientHttpConnector(ordersHttp))
        .build();

// ordersProvider được dispose theo application lifecycle;
// KHÔNG dispose sau mỗi subscription/request.
~~~

Tạo một `WebClient` mới **không bảo đảm** nó sử dụng pool mới: nhiều clients có thể chia sẻ connector/provider/global Reactor Netty resources. Khi cần cô lập, tạo/tiêm provider riêng và xác minh bằng metrics/test thực tế.

### 8.2. flatMap(..., concurrency) giới hạn trong **một pipeline**

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<OrderView> results = Flux.range(1, 100)
        .flatMap(i ->
                ordersWebClient.get()
                        .uri("/v1/orders/{id}", "A-" + i)
                        .retrieve()
                        .bodyToMono(OrderView.class),
                8); // Tối đa 8 inner subscriptions của pipeline này.
~~~

Giới hạn `8` ở `flatMap` chỉ điều khiển **số inner publishers được subscribe đồng thời trong Flux đó**, **không phải** hard global max 8 across tất cả HTTP requests trong ứng dụng. Nếu có 20 pipelines giống nhau cùng chạy, tổng requests có thể tới khoảng 160 inner subscriptions (tùy tốc độ/termination), trước khi tính retry/fan-out.

**Không hiểu nhầm `parallel(8)` hoặc `publishOn(...)` là global HTTP connection/request limiter.** Chúng điều khiển scheduling/parallel rails, không xác định số physical requests toàn hệ thống.

### 8.3. Reactive Bulkhead cho global in-flight calls

Với Resilience4j Reactor integration, có thể sử dụng semaphore bulkhead qua operator:

~~~java
import java.time.Duration;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import reactor.core.publisher.Mono;

Bulkhead ordersBulkhead = Bulkhead.of(
        "orders-http",
        BulkheadConfig.custom()
                .maxConcurrentCalls(8)
                .maxWaitDuration(Duration.ZERO)
                .build());

Mono<OrderView> limited = ordersWebClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .bodyToMono(OrderView.class)
        .transformDeferred(BulkheadOperator.of(ordersBulkhead));
~~~

Ví dụ yêu cầu module `resilience4j-bulkhead` và `resilience4j-reactor` **cùng phiên bản tương thích**. `maxWaitDuration(Duration.ZERO)` yêu cầu từ chối sớm khi hết permit, tránh block Reactor event loop để chờ.

Điểm khác `flatMap(..., 8)`:

- `flatMap` là limit **per stream/pipeline**.
- `ordersBulkhead` là object **dùng chung per logical dependency**, có thể áp dụng cho nhiều pipelines/subscriptions.
- Nếu tạo `Bulkhead.of(...)` **bên trong mỗi request**, sẽ không có giới hạn chung; phải reuse cùng bean/instance.
- Permit phải được giải phóng khi publisher complete/error/cancel theo implementation; test cancellation và streaming để kiểm tra không bị giữ mãi.
- Nếu publisher phát streaming vô hạn, permit sẽ được giữ lâu theo scope; có thể cần bulkhead riêng cho streaming traffic.

### 8.4. Không gọi Semaphore.acquire blocking trên event loop

Một `Semaphore.acquire()` sync trên Reactor Netty thread có thể block event loop và làm các requests không liên quan cùng chậm. Nếu buộc tương tác với APIs blocking, dùng scheduler/boundary đúng chức năng và bảo đảm không biến hàng chờ permit thành vô hạn.

Với reactive, ưu tiên operator bulkhead hoặc admission controller non-blocking, cancellation-aware, có bounded pending. Không tự viết `doFinally(permits::release)` mà không chứng minh permit thực sự đã được acquire chính xác một lần cho mỗi subscription; lỗi race có thể release quá nhiều hoặc leak khi không subscribe.

## 9. OkHttp: Dispatcher và ConnectionPool phục vụ mục đích khác

OkHttp có hai cấu hình dễ nhầm:

| Thành phần OkHttp | Giới hạn/chức năng | Không phải |
| --- | --- | --- |
| `ConnectionPool(maxIdleConnections, keepAliveDuration, ...)` | **Số idle connections được giữ** và chính sách keep-alive | Hard cap active HTTP connections |
| `Dispatcher.setMaxRequests(n)` | Số asynchronous calls chạy đồng thời qua Dispatcher | Hard cap số synchronous `Call.execute()` đang chạy |
| `Dispatcher.setMaxRequestsPerHost(n)` | Concurrency async theo host theo semantics Dispatcher | Bảo đảm mỗi logical upstream có quota riêng khi cùng hostname |
| `Call.timeout()/callTimeout` | Thời gian cho một Call | Total deadline cho nhiều Calls do ứng dụng retry |
| App semaphore/bulkhead | In-flight logical operations | Socket cap thực nếu có fan-out/redirect |

### 9.1. Cấu hình async dispatcher

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(24);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient ordersClient = new OkHttpClient.Builder()
        .dispatcher(dispatcher)
        .connectionPool(
                new ConnectionPool(5, 5, TimeUnit.MINUTES))
        .connectTimeout(1, TimeUnit.SECONDS)
        .readTimeout(3, TimeUnit.SECONDS)
        .callTimeout(5, TimeUnit.SECONDS)
        .build();
~~~

`ConnectionPool(5, ...)` **không** giới hạn active sockets còn 5; nó là mức **idle** giữ lại. `Dispatcher.maxRequests` điều khiển async `enqueue()` calls. Với synchronous `Call.execute()`, Dispatcher có thể ghi nhận running synchronous calls nhưng các giới hạn scheduling async này **không tự xếp hàng đồng bộ theo cùng cách**. Nếu cần hard max in-flight sync, thêm bulkhead riêng.

### 9.2. newBuilder không tạo isolation mặc định

~~~java
OkHttpClient base = new OkHttpClient.Builder().build();
OkHttpClient another = base.newBuilder().build();
~~~

`newBuilder()` trong OkHttp thông dụng **chia sẻ connection pool và dispatcher** từ client gốc, trừ khi thay tường minh. Tạo hai object không tự tạo hai ngân sách. Để tách logical upstreams, dùng `new OkHttpClient.Builder()` hoặc thiết lập explicit `new Dispatcher()` và `new ConnectionPool()` cho từng nhóm; kết hợp bulkhead per-upstream.

### 9.3. Một Call đồng bộ và async có vòng đời khác nhau

~~~java
import okhttp3.Call;
import okhttp3.Request;
import okhttp3.Response;

// Đoạn đồng bộ: caller thread bị block đến khi execute trả.
Request req = new Request.Builder()
        .url("https://orders.partner.example/v1/orders/A-42")
        .get()
        .build();

try (Response res = ordersClient.newCall(req).execute()) {
    if (!res.isSuccessful()) {
        throw new IllegalStateException("HTTP " + res.code());
    }
    // Đọc response body trong scope và đóng Response.
}

// Với enqueue(Callback), không giữ một worker thread riêng
// để chờ toàn bộ socket I/O theo cách execute() đồng bộ.
~~~

Đối với async `enqueue`, phải kết thúc call bằng callback, đọc/đóng response đúng vòng đời. Một Dispatcher có giới hạn 8 requests per host **không chứng minh** một POST bị timeout chưa được server xử lý; trạng thái nghiệp vụ cần idempotency và reconciliation.

## 10. JDK HttpClient: không có maxConnPerRoute public knob giống Apache

JDK `java.net.http.HttpClient` chia sẻ connection reuse theo client instance, có API `send`/`sendAsync` và executor tùy chọn. Java 17 **không có public method chuẩn** kiểu `setMaxConnTotal`/`setMaxConnPerRoute` tương đương Apache Pooling manager để biểu diễn mọi giới hạn socket.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient orders = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Không suy rằng “`HttpClient.Builder.executor(...)` = giới hạn số HTTP requests”. Executor giúp điều phối tasks cho client async theo implementation; connection reuse/HTTP/2 streams và in-flight subscriptions là các mặt khác. Khi cần hard concurrency budget, hãy dùng admission control ở tầng ứng dụng và kiểm thử theo JDK version.

### 10.1. Blocking send được giới hạn bằng Semaphore

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

InFlightGate ordersGate = new InFlightGate(10);

String body = ordersGate.execute(() -> {
    HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://orders.partner.example/v1/orders/A-42"))
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

    HttpResponse<String> response = orders.send(
            request, HttpResponse.BodyHandlers.ofString());

    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "HTTP " + response.statusCode());
    }
    return response.body();
});
~~~

Một call `send` blocking có thể chiếm một caller thread, dù HTTP/2 multiplex. `HttpRequest.timeout(...)` giới hạn một request, **không tự giới hạn** workflow retry ba requests liên tiếp.

### 10.2. Với sendAsync, không thả permit ngay khi nhận Future

Anti-pattern:

~~~java
permits.acquire();
try {
    return orders.sendAsync(
            request, HttpResponse.BodyHandlers.ofString());
} finally {
    permits.release(); // SAI: HTTP request có thể còn đang bay.
}
~~~

Đây là fragment anti-pattern, với `permits` và `request` giả định đã có. `sendAsync` thường trả ngay `CompletableFuture` trước khi HTTP exchange hoàn tất; permit phải sống **đến completion/error/cancellation thực tế**, theo đúng lifecycle.

Nếu triển khai một async limiter tự viết, phải xử lý race giữa acquire, subscription, future completion, cancellation và release-once. Dùng bounded concurrency API hoặc thư viện bulkhead đã kiểm thử thường dễ đúng hơn. Một `whenComplete((result,error) -> release())` có thể là một phần của giải pháp, nhưng vẫn cần giải quyết trường hợp future **bị cancel trước khi transport thực sự dừng**, và phân biệt body stream còn mở.

### 10.3. Java 21+ virtual threads có thay đổi bản chất không?

Virtual threads giúp chạy nhiều **blocking tasks** với chi phí platform thread thấp hơn trong nhiều trường hợp. Tuy nhiên:

- **Không** làm số upstream connections tự giảm.
- **Không** tạo concurrency admission/bulkhead tự động.
- **Không** bảo đảm HTTP/2 streams hay memory không tăng.
- **Không** làm retry POST trở nên an toàn.
- Vẫn cần max in-flight, bounded queue/deadline và resource budgeting.

Ví dụ chính của bài dùng Java 17, không yêu cầu virtual-thread API vốn được chuẩn hóa từ Java 21.

## 11. Mô hình tải: throughput, latency và concurrency

**Định luật Little** cho một hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- `L`: số operations trung bình đang ở trong hệ thống.
- `λ`: throughput trung bình (operations/giây).
- `W`: thời gian trung bình một operation lưu lại trong ranh giới được đo (giây).

Ví dụ: Orders nhận **80 calls/giây**, thời gian từ khi lấy permit tới response body hoàn tất trung bình **250 ms**.

\[
L \approx 80 \times 0{,}25 = 20 \text{ in-flight calls}
\]

Nếu Orders chậm lên **2 giây** khi vẫn giữ 80 calls/giây:

\[
L \approx 80 \times 2 = 160
\]

Nếu bạn đặt bulkhead max 24, hệ thống sẽ **không cho 160 operations cùng vào vùng bảo vệ**. Một phần calls phải chờ trong bounded queue hoặc bị từ chối. Đó là mục đích của backpressure/admission control: **bảo vệ tài nguyên bằng cách không nhận thêm tải không thể phục vụ đúng deadline**.

### 11.1. Không lấy Little's law làm pool sizing chính xác

Công thức nói về **trung bình ở trạng thái ổn định**, không trực tiếp tính p99 concurrency, traffic bursts, long tails hoặc số HTTP connections tối ưu. Cần bổ sung:

- Arrival bursts và tốc độ queue tích tụ.
- p50/p95/p99 latency, thời gian giữ connection và body streaming.
- Retry amplification.
- HTTP/1.1 vs HTTP/2 multiplexing.
- Số replicas và downstream quota.
- Time spent waiting for pool vs processing server.
- Tỷ lệ cache hits và fan-out nhiều downstream calls trong một logical request.

Không dùng trực tiếp `λ × p99_latency` rồi coi đó là phép dự đoán chuẩn của p99 concurrency. Đo concurrent in-flight thực tế bằng metrics/load test.

### 11.2. Nhìn một ví dụ capacity tổng

Một instance có:

| Upstream | Max logical in-flight | HTTP/1.1 connections | Queue cap | Mục tiêu |
| --- | ---: | ---: | ---: | --- |
| Orders | 16 | 12 | 16 | Tra cứu nhanh |
| Payments | 8 | 8 | 8 | Ghi dữ liệu, timeout chặt |
| Documents | 3 | 4 | 3 | Streaming dài |
| **Tổng cấu hình cục bộ** | **27** | **24** | **27** | Chưa tính threads/system resources |

Các con số là **minh họa**. Nếu chạy 20 replicas, tổng trần connection slots riêng của ba upstream có thể là khoảng **480** (20 × 24) chỉ từ các pools này khi mọi replica tải cao, trước khi tính các kết nối khác. **Per-instance limit không đồng nghĩa global limit**.

Một downstream chỉ cho 100 connections toàn bộ cụm cần có budget phối hợp giữa replicas hoặc cấu hình số replica/hạn mức thích hợp. Không tùy tiện tăng `maxConnections` trong mọi pod khi upstream đang quá tải.

## 12. Khi tăng thread làm vấn đề xấu hơn

Tình huống:

1. Upstream Payments bình thường trả 100 ms.
2. Trong sự cố, latency tăng lên 5 giây.
3. 200 worker threads cùng gọi `RestClient.post(...)`.
4. Connection pool chỉ có 20 slots; 180 threads đợi pool/acquire hoặc các hàng chờ khác.
5. Caller timeout và retry; queue dài thêm.
6. CPU tăng vì context switching, stack/heap, logging và backoffs, dù upstream không phục vụ nhanh hơn.

**Tăng threads từ 200 lên 500** không sửa nguyên nhân Payments chậm. Nó thường cho phép **nhiều requests cùng bị chờ và timeout**, làm tail latency và load amplification nặng hơn.

Hướng xử lý tốt hơn:

- Giới hạn Payments in-flight, bounded queue và fail fast.
- Connect/response/pool acquire timeouts phù hợp.
- Tổng deadline cho logical operation.
- Retry có điều kiện, backoff/jitter và idempotency.
- Circuit breaker/RateLimiter khi upstream 429/503 hoặc chậm liên tục.
- Pool riêng cho Orders để Payments không chiếm hết tài nguyên khác.
- Giảm fan-out, tăng cache hoặc batch nếu hợp đồng cho phép.

### 12.1. Tăng connection cũng có rủi ro

Nếu downstream giới hạn 50 concurrent requests, tăng pool từ 20 lên 200 có thể tăng throughput trong một số tình huống, nhưng cũng có thể đẩy upstream tới overload/circuit-open. Cần đo upstream saturation, server processing time và queue time, không suy từ “pool pending cao” rằng chỉ cần tăng socket count.

Với HTTP/2, tăng connection không giải quyết mọi trường hợp khi vấn đề thực là server concurrent stream limit, flow control hoặc application-level concurrency.

### 12.2. Tăng in-flight cũng chưa chắc hữu ích

Nếu response time tăng vì downstream vốn đã bão hòa, tăng in-flight permit chỉ làm nhiều requests cùng chờ, kéo dài deadline và khiến retry storm. Nên dùng load tests/metrics để tìm vùng throughput ổn định, ưu tiên một **giới hạn có headroom** thay vì “tối đa có thể”.

## 13. Cô lập theo logical upstream: tránh hàng xóm ồn ào

Nếu Orders và Payments dùng chung executor/pool/gate không phân loại, Payments chậm có thể làm Orders bị từ chối hoặc timeout dù Orders server khỏe.

~~~mermaid
flowchart TD
    A["Ứng dụng tích hợp"] --> G["Gateway/Admission per downstream"]
    G --> O["Orders: gate 16, pool 12"]
    G --> P["Payments: gate 8, pool 8"]
    G --> D["Documents: gate 3, pool 4"]
    O --> OS["Orders API"]
    P --> PS["Payments API"]
    D --> DS["Documents API"]
    PS -. "chậm / retry" .-> P
    P -. "không chiếm gate Orders" .-> O
~~~

**Logical upstream không nhất thiết bằng hostname.** Ví dụ `https://api.example/v1/orders` và `/v1/reports/export` dùng cùng host nhưng có đặc tính tải rất khác nhau. Per-route connection limit có thể **không phân biệt path**; để cô lập theo nghiệp vụ, tạo các pool/gates riêng hoặc traffic-class bulkheads.

Một connection provider có thể được chia theo remote address; với service discovery nhiều addresses, một provider có thể có nhiều sub-pools. Vì vậy giới hạn transport theo route không phải global in-flight cap của logical service.

### 13.1. Các tài nguyên vẫn dùng chung

Ngay khi tạo pool/gate riêng, ứng dụng có thể vẫn chia sẻ:

- CPU/JVM heap/GC.
- File descriptors, ephemeral ports, NAT, proxy và network interface.
- Event-loop threads hoặc executor chung.
- DNS resolver/TLS handshake resources.
- Database pool, cache, metrics/logging pipeline.
- Upstream gateway hoặc rate limit theo tài khoản dùng chung.

Do đó pool/gate isolation là **bulkhead**, không phải bảo đảm tuyệt đối rằng upstream A không ảnh hưởng B. Cần kiểm tra shared bottlenecks dưới tải và có capacity reserve.

## 14. Hàng chờ: giới hạn số lượng và thời gian đều quan trọng

Giả sử bulkhead chỉ cho 8 in-flight và có **queue 10.000** tasks. Khi upstream chậm, requests tiếp tục dồn trong queue; một số callers chờ quá SLA trước khi được phục vụ, nhưng application vẫn giữ task object/body/trace. Hàng chờ rất dài chỉ **chuyển overload sang heap và latency**.

Phải có cả:

1. **Queue length bound:** tối đa bao nhiêu requests đợi.
2. **Queue waiting timeout:** đợi slot tối đa bao lâu.
3. **Request/business deadline:** khi tới lượt, có còn ngân sách để gọi upstream không?
4. **Cancellation removal:** caller hủy thì task đang đợi có được xóa khỏi queue không?
5. **Priority/fairness policy:** request critical không bị batch/download starve.
6. **Reject semantics:** overload được trả rõ ràng, không âm thầm retry vô hạn.

### 14.1. Fail fast khác “hệ thống sập”

Khi hệ thống không thể đáp ứng thêm request đúng deadline, từ chối sớm có thể là **hành vi tin cậy**. Ví dụ ứng dụng trả 503/429 nội bộ theo hợp đồng cho một read-only API, kèm metadata an toàn về retry/backoff nếu phù hợp. Với payment POST đã có thể được gửi trước đó, phải phân biệt “bị gate từ chối **trước khi gửi**” với “đã gửi nhưng client mất response”.

Không áp dụng cùng một exception cho hai tình huống này; một cái an toàn hơn để xét retry, cái còn lại có thể có side effect chưa xác định.

## 15. Timeout có nhiều lớp, không được gộp thành một

| Timeout/deadline | Đo từ lúc nào? | Ví dụ | Điều cần lưu ý |
| --- | --- | --- | --- |
| Queue wait | Task chờ executor/bulkhead | Bounded task queue + timer | Hết hạn **trước khi gửi** là overload cục bộ |
| Gate acquire | Chờ semaphore permit | `tryAcquire(150ms)` | Thread blocking; không dùng trên event loop |
| Pool acquire | Chờ HTTP connection | Apache `connectionRequestTimeout`, Netty `pendingAcquireTimeout` | Khác TCP connect timeout |
| TCP connect | Mở connection mới | JDK `connectTimeout`, Netty `CONNECT_TIMEOUT_MILLIS` | Không áp dụng nếu connection tái sử dụng |
| TLS handshake | Thiết lập phiên TLS | Connector/SSL config | Lỗi cert không nên retry mù |
| Response/read | Chờ response/chunks | Apache `responseTimeout`, OkHttp `readTimeout` | Không tự là deadline tổng |
| Per-call | Một HTTP call | JDK `HttpRequest.timeout`, OkHttp `callTimeout` | Nhiều retries là nhiều calls |
| Business deadline | Tổng orchestration | Service-level time budget | Bao gồm retries, backoff và queue wait |

Một ứng dụng có `readTimeout=5s` và retry ba lần có thể kéo dài **hơn 15 giây**. Một inbound request timeout có thể đã xảy ra trong khi server downstream vẫn tiếp tục xử lý. **Timeout/cancellation phía client không phải server rollback**.

Khi tính elapsed time trong JVM, `System.nanoTime()` là nguồn monotonic phù hợp; không dùng wall-clock có thể bị chỉnh để tính duration. Nếu truyền deadline qua nhiều services, xác thực header/nguồn, xử lý clock skew và không cho client không tin cậy yêu cầu chờ vô hạn.

## 16. Request body và resource release ảnh hưởng in-flight

Khi nào một request đã “hoàn tất” để release permit? Phụ thuộc API và body:

| API | Điểm hoàn tất hợp lý | Bẫy |
| --- | --- | --- |
| JDK `BodyHandlers.ofString` | Đã nhận/đọc body thành String | Body lớn có thể chiếm heap |
| JDK `BodyHandlers.ofInputStream` | Caller đọc hoặc đóng stream | Thả permit khi `send` trả là quá sớm |
| Apache `execute(request, handler)` | Response handler đã xử lý/đóng body | Raw response stream chưa đóng giữ connection |
| Spring RestClient `retrieve().body(DTO)` | DTO đã decode/response xử lý xong | Custom `exchange` có stream lifecycle riêng |
| Spring WebClient `bodyToMono(DTO)` | Publisher terminal/cancel theo semantics | Raw `DataBuffer` không release gây leak |
| Spring WebClient `bodyToFlux` (stream) | Stream complete/error/cancel | SSE/NDJSON có thể sống rất lâu |
| OkHttp synchronous `Response` | Body đã đọc/`Response.close()` | Chỉ nhận headers chưa trả connection về pool |

**Đừng dùng permit release ở thời điểm nhận headers** nếu response streaming vẫn giữ network resource. Nếu bộ giới hạn cố ý đo riêng “time to headers” thì cần thêm một **stream concurrency gate** khác cho body lifecycle.

### 16.1. Download dài nên có traffic class riêng

Một SSE connection sống 30 phút không nên cạnh tranh chung bulkhead 10 permits với GET JSON 100 ms. Tách streaming clients/gates/pools, quy định max streams, idle timeout theo định dạng và backpressure. Cũng cần xác định cancellation để giải phóng body, stream và permit đúng cách.

### 16.2. HTTP/2 connection còn nhưng stream đã cancel

Một stream HTTP/2 có thể bị reset mà TCP connection vẫn sống để phục vụ stream khác. Vì vậy request terminal/cancel và connection lifecycle **không có cùng thời điểm**. Pool metrics sockets không thay thế event metrics của logical operations.

## 17. Retry amplification: một permit không đồng nghĩa một network attempt

Một logical GET có thể đi qua:

~~~mermaid
flowchart LR
    A["Gate: 1 logical permit"] --> B["Resilience4j Retry: 3 attempts"]
    B --> C["HTTP transport: có thể retry lỗi I/O"]
    C --> D["Gateway / Upstream"]
~~~

Nếu Retry cho 3 attempts và transport có thể tạo 2 exchanges trong mỗi attempt, một permit có thể dẫn đến tới **6 physical exchanges** trong trường hợp xấu. Nếu ngoài cùng application còn retry hai vòng, tới **12** exchanges là khả năng phải xét.

**Giới hạn in-flight** kiểm soát số logical operations còn mở; **RateLimiter** giới hạn attempts theo thời gian; **Retry budget** giới hạn số lần phát lại. Mỗi cơ chế trả lời câu hỏi khác nhau.

### 17.1. Chọn vị trí RateLimiter

- RateLimiter **ngoài Retry**: một logical operation lấy một permit dù có nhiều attempts, có thể **không phản ánh QPS upstream**.
- RateLimiter **trong Retry**: mỗi attempt xin permit, đo sát physical HTTP request hơn nhưng tăng latency.
- Transport retry nội bộ có thể vẫn tạo exchanges mà rate limiter bên ngoài không thấy.

Phải chọn theo ý nghĩa quota: upstream giới hạn số request vật lý hay số nghiệp vụ? Nếu upstream quy định HTTP request rate, rate-limit theo **mọi attempts thực** ở tầng nhìn thấy chúng.

### 17.2. Bulkhead và Retry cần biết nhau

- Bulkhead **ngoài Retry**: giữ một permit cho cả chuỗi retries/backoff, giảm lượng logical workflows đồng thời nhưng có thể giữ slot trong lúc ngủ.
- Bulkhead **trong Retry**: giữ permit từng attempt, giải phóng trong backoff; cần tổng budget và fairness để tránh ưu tiên vô hạn các requests retry.
- CircuitBreaker **trong Retry**: có thể ghi từng attempt, mở mạch giữa chuỗi.
- CircuitBreaker **ngoài Retry**: thấy kết quả tổng của chuỗi, có thể che lỗi trung gian và đo duration gồm backoff.

Không có một decorator order đúng cho mọi ứng dụng; phải xác định **từng limiter đo logical operation hay physical attempt** và kiểm thử.

### 17.3. POST payment: timeout không thể tự động retry

Nếu server đã nhận POST và commit thanh toán nhưng response bị mất, client thấy read timeout. **Một semaphore permit đã được thả không đồng nghĩa server rollback**. Nếu retry, phải dựa trên idempotency key được server thực thi hoặc status query/reconciliation.

Với thao tác ghi chưa có phản hồi chắc chắn, caller có thể lưu trạng thái `PENDING_VERIFICATION`/`OUTCOME_UNKNOWN` cùng một operation ID ổn định, rồi tra cứu trạng thái hoặc đối soát theo hợp đồng. Tránh coi request đã hoàn tất ở **in-flight gate** là giao dịch đã thất bại về **nghiệp vụ**; đây là hai vòng đời độc lập.

Chỉ cần tăng maxThreads/maxConnections/maxInFlight mà không sửa policy có thể **nhân giao dịch trùng** khi upstream phản hồi chậm.

## 18. Kiểm thử bằng HTTP server cục bộ: một request giữ permit, request thứ hai bị chặn

Ta sẽ tạo HTTP server loopback thật bằng JDK `HttpServer`. Request đầu tới `/hold` sẽ đợi latch trước khi trả body, trong khi client giữ **một permit**. Request thứ hai cũng muốn tới `/hold` bị từ chối **ở gate trước HTTP** dù executor còn worker threads và JDK HttpClient có thể mở thêm connection.

Ví dụ là **JUnit 5 test** cho Java 17+, không đòi Spring hay mạng Internet. Khi dùng Java modules, cần cấu hình `requires jdk.httpserver;` hoặc module tương ứng.

### 18.1. Mã kiểm thử in-flight gate

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class InFlightGateIntegrationTest {

    @Test
    void secondCallIsRejectedBeforeItReachesServer()
            throws Exception {
        CountDownLatch firstArrived = new CountDownLatch(1);
        CountDownLatch allowReply = new CountDownLatch(1);
        AtomicInteger received = new AtomicInteger();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService serverWorkers =
                Executors.newCachedThreadPool();
        server.setExecutor(serverWorkers);

        server.createContext("/hold", exchange -> {
            try {
                received.incrementAndGet();
                firstArrived.countDown();
                if (!allowReply.await(5, TimeUnit.SECONDS)) {
                    exchange.close();
                    return;
                }
                byte[] body = "OK".getBytes(StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                exchange.close();
            }
        });

        server.start();
        ExecutorService callers = Executors.newFixedThreadPool(2);

        try {
            InFlightGate gate = new InFlightGate(1);
            HttpClient client = HttpClient.newHttpClient();
            URI url = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/hold");

            HttpRequest request = HttpRequest.newBuilder(url)
                    .timeout(Duration.ofSeconds(4))
                    .GET()
                    .build();

            Future<String> first = callers.submit(() ->
                    gate.execute(() -> client.send(
                            request,
                            HttpResponse.BodyHandlers.ofString())
                            .body()));

            assertTrue(firstArrived.await(2, TimeUnit.SECONDS),
                    "Server phải nhận request đầu");

            // Gate max=1. Call đầu giữ permit đến khi body xong.
            // Call thứ hai bị reject trong ~150ms ở tầng local.
            assertThrows(RejectedExecutionException.class, () ->
                    gate.execute(() -> client.send(
                            request,
                            HttpResponse.BodyHandlers.ofString())
                            .body()));

            assertEquals(1, received.get(),
                    "Không gửi HTTP request thứ hai");
            assertEquals(0, gate.availablePermits());

            allowReply.countDown();
            assertEquals("OK", first.get(3, TimeUnit.SECONDS));
            assertEquals(1, gate.availablePermits());

        } finally {
            allowReply.countDown();
            callers.shutdownNow();
            server.stop(0);
            serverWorkers.shutdownNow();
        }
    }
}
~~~

**Điều test chứng minh:** mặc dù executor có **hai worker threads** và HTTP engine có thể tạo thêm socket, **in-flight gate max=1** đã từ chối lời gọi thứ hai trước khi gửi HTTP. Request count trên server vẫn bằng 1; sau khi request đầu hoàn tất, permit được trả.

Test này không chứng minh JDK HttpClient có một connection cap nhất định, cũng không đo giới hạn OS threads. Nó cố ý tách **admission policy** khỏi transport và executor. Trong CI tải nặng, tăng timeout cho latch và HTTP request để tránh flaky; dùng barrier/latch thay vì sleep đoán thời điểm server đã nhận.

### 18.2. Negative test: nếu không có gate?

Loại bỏ `InFlightGate` nhưng vẫn dùng hai worker threads và gửi hai GET song song. Server test cần cho phép hai requests đồng thời. Nếu cả hai handler đều đợi cùng latch, chúng đều có thể cùng tồn tại in-flight (phụ thuộc transport), dù một test có thể vẫn bị tác động bởi connection reuse/scheduling.

Không nên dựa vào `Thread.sleep(50)` rồi kết luận “chắc chắn có hai requests”. Dùng `CountDownLatch(2)` để chờ cả hai handlers vào vùng xử lý, rồi kiểm tra `received==2`. Điều này chứng minh **nếu không có gate**, một executor có worker và transport đủ khả năng không tự áp trần một request.

### 18.3. Test connection pool max=1 độc lập với worker count

Với Apache HC5, tạo manager `maxConnTotal=1` và `maxConnPerRoute=1`. Cho server giữ response của request đầu, rồi gửi GET thứ hai từ **thread khác**. Caller thứ hai có thể:

- Vẫn đang chiếm worker thread.
- Đợi connection pool acquire.
- Bị `ConnectionRequestTimeoutException` hoặc exception tương ứng khi hết acquisition timeout.

Đây là trường hợp **connection limit=1 nhưng số Java callers=2**. Không cần in-flight gate để tái hiện pool wait; ngược lại, **connection cap không ngăn threads chờ**.

Test nên assert số requests server nhận (thường 1 trước khi release đầu), pool `leased=1` và pending/timeout tương ứng, đồng thời đóng body/response đúng cách. Không tự suy cấu hình Apache `connectionRequestTimeout` là TCP connect timeout.

### 18.4. Test upstream A chậm nhưng B vẫn được gọi

Tạo hai `InFlightGate` và hai HTTP client/pool instances: A max1, B max1. Cho A giữ một permit bằng request chậm; gọi B bằng gate riêng và assert nhận 200 trước khi release A.

Điều này chứng minh **isolation theo logical upstream** ở mức gate. Nếu A và B cùng dùng một executor tối đa một worker thread, B vẫn có thể bị block: đó là ví dụ vì sao **thread isolation là chiều riêng**, phải kiểm tra cả executor boundaries khi thiết kế chống ảnh hưởng dây chuyền.

## 19. Kiểm thử reactive: local flatMap limit khác global bulkhead

Một test reactive cần phân biệt:

- **Per-pipeline limit:** `Flux.range(...).flatMap(source, 4)`.
- **Global bulkhead:** một bean `Bulkhead(maxConcurrentCalls=4)` được chia sẻ.
- **ConnectionProvider maxConnections:** không phải global requests; HTTP/2/remote pools khác.
- **Reactor event-loop threads:** có thể rất ít dù đang có nhiều subscriptions.

### 19.1. Kiểm tra peak concurrency trong một pipeline

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveConcurrencyProbe {

    @Test
    void assertPeakNoMoreThanFour() {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        Flux<Integer> source = Flux.range(1, 30)
                .flatMap(value ->
                        Mono.defer(() -> {
                            int now = active.incrementAndGet();
                            peak.accumulateAndGet(now, Math::max);
                            return Mono.delay(Duration.ofMillis(30))
                                    .thenReturn(value)
                                    .doFinally(signal ->
                                            active.decrementAndGet());
                        }),
                        4);

        StepVerifier.create(source)
                .expectNextCount(30)
                .verifyComplete();

        assertTrue(peak.get() <= 4);
        assertEquals(0, active.get());
    }
}
~~~

Đây là phép đo **concurrent inner publishers trong một Flux**, không phải số HTTP connections. `Mono.delay` không cần mở socket; mục tiêu là chỉ ra ý nghĩa giới hạn concurrency của `flatMap`. Khi nhiều pipelines tương tự chạy song song, mỗi pipeline có quota riêng; muốn global cap, dùng một bulkhead object shared.

### 19.2. Test error/cancel release permit

Với Resilience4j `BulkheadOperator`, cần test:

1. Bốn subscriptions được phép.
2. Subscription thứ năm bị từ chối khi hết permits.
3. Một source hoàn tất thì permits lại sẵn sàng.
4. Source `Mono.error(...)` không leak permit.
5. Caller `cancel()` cũng giải phóng permit theo operator lifecycle.
6. Streaming `Flux.never()` giữ permit đến khi cancel; timeout ở ngoài/inside operator ảnh hưởng thứ tự release.
7. Nếu không subscribe, không có network exchange/permit active theo mô hình cold publisher.

Không chỉ assert kết quả cuối; đọc metrics bulkhead available concurrent calls, request count ở test server và kiểm tra không bị permit leak qua nhiều vòng.

## 20. Observability: ba dashboard phải nhìn cùng lúc

### 20.1. Thread/executor metrics

| Chỉ số | Câu hỏi | Triệu chứng |
| --- | --- | --- |
| `executor.active.threads` | Bao nhiêu workers đang chạy? | Chạm max lâu có thể bão hòa |
| `executor.pool.size` | Có bao nhiêu worker threads được tạo? | Không phản ánh số in-flight reactive requests |
| `executor.queue.size` | Bao nhiêu tasks đang chờ? | Tăng đều khi upstream chậm |
| `executor.rejected.tasks` | Bao nhiêu submissions bị từ chối? | Cần admission/load shedding |
| Thread dump WAITING/BLOCKED | Workers đang đợi gì? | Pool acquire/semaphore/I/O/locks |
| Event-loop latency | I/O loops bị block không? | Reactor Netty xử lý mọi requests chậm |

### 20.2. HTTP connection/pool metrics

| Chỉ số | Câu hỏi | Triệu chứng |
| --- | --- | --- |
| `pool.leased/active` | Bao nhiêu connections đang dùng? | Gần max + pending cao |
| `pool.available/idle` | Bao nhiêu connections còn dùng lại? | Idle nhiều nhưng nghẽn có thể do route-specific pool |
| `pool.pending` | Bao nhiêu requests chờ connection? | Saturation hoặc slow response |
| `pool.acquire.duration` | Đợi slot mất bao lâu? | Có thể chiếm thread mà chưa gửi HTTP |
| `pool.max` | Tổng hoặc per-route cap đúng không? | Cần đọc semantics per engine |
| TCP connection opens/closes | Churn hay reuse ổn? | Quá nhiều handshakes/FD pressure |
| HTTP/2 active streams | Có bao nhiêu streams trên connections? | Quan trọng hơn socket count khi h2 |

### 20.3. In-flight và business metrics

| Chỉ số | Câu hỏi | Triệu chứng |
| --- | --- | --- |
| `http.client.inflight` | Bao nhiêu logical calls đang được phép? | Chạm gate max |
| `bulkhead.available.permits` | Còn capacity không? | Gần 0 kéo dài |
| `bulkhead.rejected` | Bao nhiêu calls bị từ chối cục bộ? | Overload/limit quá thấp |
| `queue.wait.duration` | Caller mất bao lâu trước khi gửi? | Có thể vượt SLA trước HTTP |
| `http.client.duration` p50/p95/p99 | Upstream latency và tail thế nào? | Slow calls, timeout |
| `http.client.attempts` | Có retry amplification không? | Attempts tăng nhưng logical throughput không tăng |
| `rate_limited`/`429` | Có vượt quota? | Cần rate limiter/jitter |
| `outcome_unknown` | Có POST timeout sau khi gửi body? | Cần status query/reconciliation |

Tên metrics là **quy ước minh họa**, không phải tất cả tự động tồn tại. Apache, Reactor Netty, OkHttp, JDK và Micrometer có nomenclature/version khác nhau. Phải xác minh instrumentation thực của dự án.

**Tránh cardinality cao:** tags nên dùng `downstream=orders`, `operation=get-order`, `method=GET`, URI template, status class. Không gắn raw user ID, full URI có token, order ID hay idempotency key vào metric labels.

### 20.4. Bốn mẫu chẩn đoán

**Executor active=max, queue tăng, pool leased thấp:** worker có thể block ở lock/semaphore/CPU hoặc task khác; **không** vội tăng connection cap.

**Pool leased=max, pending tăng, executor còn worker:** connections là bottleneck hoặc response giữ body quá lâu. Xem server latency, streaming, leak và pool acquire timeout.

**Event-loop threads ít, in-flight cao, connections thấp:** có thể bình thường với HTTP/2/reactive, nhưng xem active streams, pending, memory và backpressure.

**In-flight=max, bulkhead rejected cao, upstream 200 nhanh:** có thể admission cap quá thấp so với tải thực; đo latency/throughput và điều chỉnh theo SLA/upstream quota, không tự coi upstream outage.

## 21. Những sai lầm thường gặp

**“16 threads nghĩa tối đa 16 HTTP requests in-flight.”** Không. Queue tasks/async requests có thể nhiều hơn; thread và in-flight không đồng nghĩa.

**“HTTP/2 một connection chỉ cho một request.”** Sai. Một connection có thể có nhiều streams đồng thời.

**“Connection pool max=10 nghĩa chỉ có 10 Java threads gọi được.”** Sai. Nhiều threads có thể chờ pool, gây queue/latency.

**“WebClient non-blocking nghĩa không thể quá tải.”** Sai. Nhiều subscriptions có thể chiếm memory/streams/upstream capacity và pending queue.

**“Số event-loop threads bằng số concurrent WebClient requests.”** Sai. Một event loop phục vụ nhiều I/O exchanges.

**“OkHttp ConnectionPool(10, ...) giới hạn 10 active calls.”** Sai. Đó là idle pool retention.

**“OkHttp Dispatcher maxRequests giới hạn mọi synchronous execute.”** Không. Dispatcher chủ yếu điều phối async enqueued calls; sync cần bulkhead riêng.

**“Reactor Netty maxConnections(12) là tổng sockets của mọi hosts và mọi clients.”** Không mặc nhiên. Provider có pools theo remote destination, nhiều providers/clients tồn tại.

**“flatMap(..., 8) giới hạn HTTP calls toàn JVM bằng 8.”** Sai. Đó là concurrency trong pipeline đang dùng.

**“Tạo mới Bulkhead cho mỗi request vẫn giới hạn toàn hệ thống.”** Sai. Mỗi instance có state riêng; cần reuse per-upstream.

**“Tăng threads là cách sửa pool pending cao.”** Thường không. Nó có thể tạo thêm threads chờ connection.

**“Tăng connections chắc chắn tăng throughput.”** Không. Upstream có thể đã bão hòa hoặc phải chịu quota.

**“Executor.newFixedThreadPool dùng queue hữu hạn.”** Không trong triển khai thông thường; task queue có thể phình to.

**“Response headers đến là có thể release permit.”** Không với body streaming/long-lived requests.

**“Timeout rồi retry POST là an toàn vì permit đã thả.”** Không. Server có thể đã commit và client mất response.

**“Per-instance in-flight=20 nghĩa cả cụm tối đa 20.”** Không. Phải nhân với replicas, chưa tính internal fan-out.

**“Circuit breaker OPEN là thay thế concurrency bulkhead.”** Không. Breaker đo health, bulkhead giới hạn số calls đồng thời.

**“Queue càng lớn càng ít lỗi.”** Không. Queue quá dài thường chỉ làm nhiều requests trễ và tốn memory.

**“Cùng một pool cho mọi upstream luôn tiết kiệm hơn và đủ an toàn.”** Không. Upstream chậm có thể chiếm tổng slots, cần isolation cho các luồng critical.

## 22. Checklist triển khai thực tế

- [ ] Xác định logical upstream và traffic class (GET ngắn, POST side effect, streaming).
- [ ] Đo arrival rate, latency, burst, in-flight, body hold time và retry attempts.
- [ ] Định nghĩa **thread budget**, **connection budget**, **in-flight budget** độc lập.
- [ ] Biết synchronous/async/reactive semantics của HTTP client đang dùng.
- [ ] Khi dùng HTTP/2, theo dõi streams và request concurrency, không chỉ sockets.
- [ ] Có bounded task queue/HTTP pending acquire queue và thời gian chờ giới hạn.
- [ ] Không dùng `newFixedThreadPool` mặc định khi không kiểm soát queue growth.
- [ ] Không block Reactor event-loop bằng semaphore/thread sleep/JDBC đồng bộ.
- [ ] Dùng một bulkhead instance per-upstream, không tạo per-call.
- [ ] Với WebClient, không lầm per-pipeline `flatMap` limit với global bulkhead.
- [ ] Apache HC5: kiểm tra maxTotal/perRoute/connectionRequestTimeout, đóng response body.
- [ ] Reactor Netty: kiểm tra provider maxConnections theo remote pool và pendingAcquire.
- [ ] OkHttp: phân biệt idle ConnectionPool với async Dispatcher limits.
- [ ] JDK HttpClient: kết hợp public API với application concurrency gate đúng lifecycle.
- [ ] Thả permit sau response body completion/error/cancel, đặc biệt với streaming.
- [ ] Tách gates/pools cho upstream critical và long-running downloads.
- [ ] Kiểm tra tài nguyên chung: CPU, FD, event loops, proxy, NAT, memory.
- [ ] Có connect/read/pool/queue/call timeout và **business deadline tổng**.
- [ ] Retry có attempts/backoff/jitter/`Retry-After` và idempotency policy.
- [ ] Với POST, timeout không tự biến thành business FAILED hoặc cho retry mù.
- [ ] Đo metrics executor, pool, in-flight, slow calls và rejections cùng lúc.
- [ ] Có load test khi upstream tăng latency gấp 5–10 lần.
- [ ] Kiểm thử request thứ hai bị reject bởi gate khi first call vẫn giữ permit.
- [ ] Kiểm thử pool max1 với hai threads khác nhau để chứng minh pool wait.
- [ ] Kiểm thử A chậm nhưng B vẫn trả khi dùng gates/pools riêng.
- [ ] Kiểm thử reactive cancel/error không leak permit/body/connection.
- [ ] Tính budgets trên **toàn bộ replicas** và theo quota thật của upstream.
- [ ] Metrics/logs không làm lộ token, PII, raw URI hoặc secret headers.

## 23. Bài tập tổng hợp

Bạn có ba đối tác Orders, Payments và Documents, chạy trong một ứng dụng Java/Spring với HTTP/1.1 và HTTP/2 tùy phía server.

1. Giải thích bằng sơ đồ vì sao `maxThreads=16`, `maxConnections=8` và `maxInFlight=12` là ba knobs riêng.
2. Tạo `ThreadPoolExecutor(8,8,queue=24)`, so sánh với `Executors.newFixedThreadPool(8)` dưới tải 1.000 tasks.
3. Tạo Apache HC5 manager maxTotal=12/perRoute=8. Dùng 20 caller threads và server giữ response, quan sát pool leased/pending và worker states.
4. Đưa manager đó vào Spring RestClient. Thêm `InFlightGate(6)` và chứng minh request thứ bảy bị từ chối trước HTTP khi sáu requests còn mở.
5. Tạo Reactor Netty `ConnectionProvider` riêng với maxConnections=12/pendingAcquireMaxCount=24, gắn vào WebClient và theo dõi active/idle/pending.
6. Dùng `Flux.range(1,100).flatMap(httpCall,8)`; chạy hai pipelines đồng thời và chứng minh 8 **không là global**.
7. Thêm shared `Bulkhead(maxConcurrentCalls=8)` cho mọi subscriptions tới Orders và test completion/error/cancel release permits.
8. Cấu hình OkHttp Dispatcher maxRequests=16/maxPerHost=8; so sánh async `enqueue` với sync `execute`; giải thích vì sao `ConnectionPool(maxIdle=5)` không giới hạn active calls.
9. Với JDK HttpClient, dùng gate để bảo vệ `send`; khi đổi sang `sendAsync`, thiết kế release-on-completion/cancel không leak permit.
10. Dùng test `InFlightGateIntegrationTest` ở phần 18: request đầu giữ permit, request thứ hai bị reject, server nhận đúng một request.
11. Dựng thêm negative test Apache pool max1 với hai threads để minh họa caller thứ hai chờ connection dù thread còn.
12. Mô phỏng Payments chậm/503, bật retry Resilience4j và transport; đếm physical attempts, kiểm tra không vượt ngân sách.
13. Cho Documents chạy SSE dài, xác nhận nó có gate/pool riêng và không chiếm all Orders slots.
14. Scale ứng dụng lên 10 replicas, tính tổng connection cap và in-flight cap mà upstream có thể gặp.
15. Viết dashboard có executor active/queue, pool leased/pending, logical in-flight, bulkhead rejected, HTTP attempts và p95/p99 latency; nhận diện bottleneck khi từng chỉ số tăng.

### Câu hỏi tự kiểm tra

**Câu 1.** Thread limit và connection limit khác nhau thế nào?  
**Đáp án:** Thread limit kiểm soát worker/scheduling, connection limit kiểm soát sockets/transport slots; nhiều threads có thể đợi pool, còn một connection có thể được tái sử dụng qua nhiều requests.

**Câu 2.** Nếu HTTP/2 chỉ có một TCP connection, có nghĩa chỉ một request đang chạy không?  
**Đáp án:** Không. HTTP/2 multiplex nhiều streams trên một connection.

**Câu 3.** `flatMap(..., 8)` giới hạn toàn bộ WebClient calls trong JVM ở mức tám không?  
**Đáp án:** Không. Nó chỉ giới hạn concurrent inner subscriptions của pipeline đó; dùng shared bulkhead để giới hạn across pipelines.

**Câu 4.** Vì sao `newFixedThreadPool(16)` có thể dẫn đến memory pressure dù chỉ 16 threads?  
**Đáp án:** Task queue mặc định có thể tăng không giới hạn số phần tử hữu hạn cứng, chứa nhiều tác vụ đang chờ.

**Câu 5.** OkHttp `ConnectionPool(10, ...)` có giới hạn 10 active HTTP requests không?  
**Đáp án:** Không. Nó chủ yếu xác định số idle connections được giữ; async Dispatcher và application bulkhead có chức năng khác.

**Câu 6.** Khi JDK `sendAsync` trả về future, có thể thả semaphore permit ngay không?  
**Đáp án:** Không. HTTP exchange có thể chưa hoàn tất; phải release khi hoàn thành/lỗi/hủy theo lifecycle hợp lệ, tránh race.

**Câu 7.** Tại sao pool acquire timeout không phải TCP connect timeout?  
**Đáp án:** Acquire timeout đo thời gian chờ slot pool cục bộ; connect timeout đo thời gian mở TCP tới đích khi cần connection mới.

**Câu 8.** Nếu executor active=max nhưng HTTP pool leased rất thấp, có nên tăng maxConnections không?  
**Đáp án:** Chưa đủ căn cứ. Threads có thể đang block ở semaphore/lock/CPU hoặc task khác; phải xem thread dump, queue và wait metrics.

**Câu 9.** Tại sao gate max=8 không có nghĩa upstream chỉ nhận tối đa tám requests trong cả một giây?  
**Đáp án:** Gate giới hạn **đồng thời**, các calls hoàn tất nhanh có thể thay phiên nhau nhiều lần trong một giây; muốn giới hạn requests/giây dùng RateLimiter.

**Câu 10.** Server trả 503 sau POST timeout thì có thể tự retry nếu permit đã release không?  
**Đáp án:** Không. Permit release chỉ phản ánh client workflow; server có thể đã xử lý side effect. Cần idempotency/status query/reconciliation.

> **Ghi nhớ:** **Threads**, **connections** và **in-flight requests** là ba tài nguyên/giới hạn khác nhau. Thread pool quản lý execution; HTTP connection pool quản lý sockets/streams theo giao thức và engine; concurrency gate/bulkhead quản lý lượng công việc được phép tồn tại cùng lúc. Hãy cấu hình **riêng từng giới hạn**, bounded queue/deadline, cô lập per-upstream và kiểm thử bằng **HTTP requests thật** để bảo vệ throughput mà không tạo hàng chờ, retry storm hoặc side effect trùng.
