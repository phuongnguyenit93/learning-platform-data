# Đánh giá blocking, virtual thread và reactive trong cùng bài toán

Một dịch vụ tích hợp cần gọi HTTP API của nhà cung cấp để lấy tồn kho theo mã sản phẩm. Ở mức tải thấp, ba cách triển khai có vẻ tương đương: dùng **blocking client** trên platform thread, dùng cùng blocking client nhưng thực thi trên **virtual thread**, hoặc dùng **reactive client** với pipeline không chặn. Cả ba đều nhận được JSON, xác minh trạng thái và trả về dữ liệu. Khi có hàng trăm đến hàng nghìn yêu cầu đang chờ mạng, kết quả khác nhau về số luồng hệ điều hành, bộ nhớ, hàng chờ, điều phối, cơ chế backpressure và độ phức tạp xử lý lỗi.

Câu hỏi hiệu năng không phải “reactive luôn nhanh hơn virtual thread?” hay “virtual thread thay thế mọi blocking thread?”. Câu hỏi đúng là: **Với cùng một hợp đồng HTTP, cùng khối lượng công việc, cùng ngân sách kết nối, cùng yêu cầu SLA và cùng cấu hình tài nguyên, mô hình nào đạt throughput, tail latency, độ ổn định và chi phí vận hành phù hợp nhất?**

Bài học thuộc chương **Hiệu năng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, chuyên thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: từ URI, header, HTTP methods và response đến authentication, timeout, retry, connection management, observability và kiểm thử mạng bất thường. Trọng tâm là **đánh giá blocking, virtual thread và reactive trong cùng một bài toán HTTP outbound**, không trộn các kiến trúc hoặc workload khác nhau để tạo một so sánh sai lệch.

Sau khi học, bạn có thể:

1. Giải thích **blocking I/O**, platform thread, **virtual thread** và **reactive non-blocking I/O** theo cách có thể đo lường.
2. Thiết kế một **cùng bài toán, cùng contract, cùng tải** cho ba implementation.
3. Dùng **Little's Law**, throughput, concurrency, latency và queueing để lập kế hoạch tải.
4. Viết client JDK HttpClient blocking với **fixed platform thread pool** và với **virtual-thread-per-task executor** trên Java 21+.
5. Viết pipeline **Spring WebClient/Reactor** có concurrency limit, response validation và cancellation.
6. Phân biệt giới hạn thread, connection pool, HTTP/2 streams, in-flight requests, upstream quota và CPU.
7. Tổ chức benchmark tránh **coordinated omission**, warmup sai, không công bằng về transport hoặc response decoding.
8. Đo throughput, p95/p99, CPU, heap, GC, threads, vthreads, queue wait và pool acquisition.
9. Nhận ra blocking lẫn trong reactive, virtual-thread pinning, unbounded queue, retry amplification và race/cancellation.
10. Lựa chọn kiến trúc dựa trên **kết quả đo, team expertise và tính đúng đắn**, không dựa trên nhãn công nghệ.

> **Phạm vi và phiên bản:** Java **21+** để dùng virtual threads như tính năng chính thức; JDK HttpClient, Spring RestClient và Spring WebClient. Các đoạn mã Java dùng Java 21, ví dụ WebClient dùng Spring Framework 6.x và Reactor Core 3.x, Jackson databind. Hành vi pinning của virtual threads, connector mặc định và tiện ích quan sát có thể thay đổi theo JDK/Spring phiên bản: luôn ghi phiên bản cụ thể trong báo cáo benchmark. Số liệu độ trễ/tải trong bài là **giả định minh họa**, không phải kết quả benchmark thực tế hay lời hứa về hiệu năng.

## 1. Ba mô hình thực thi: cùng HTTP, khác cách đợi

### 1.1. Blocking trên platform thread

Với JDK HttpClient đồng bộ:

~~~java
HttpResponse<String> response = http.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

Thread gọi **send** bị chặn cho đến khi phương thức trả response theo body handler đã chọn hoặc ném exception. Nếu ứng dụng dùng platform threads truyền thống và một request giữ một worker trong phần lớn thời gian chờ network, số requests chờ đồng thời thường bị giới hạn bởi kích thước **thread pool**, memory stacks, scheduler và queue.

Điểm mạnh:

- Code tuần tự, dễ đọc, debug và quản lý transaction context.
- Tích hợp thuận với thư viện blocking, JDBC và service logic hiện có.
- Hiệu quả ở tải vừa, với số worker có giới hạn và HTTP connection pooling tốt.

Giới hạn:

- Khi yêu cầu cùng chờ I/O nhiều, tăng platform threads lớn có chi phí stack, native resources và context switching.
- Một fixed thread pool quá nhỏ tạo **executor queue wait** dù upstream chưa quá tải.
- Tăng threads không giải quyết được upstream rate limit, DNS, TLS, pool acquisition hoặc database bottleneck.

### 1.2. Blocking code chạy trên virtual thread

Virtual threads là tính năng chính thức của **Java 21 (JEP 444)**. Một virtual thread không chiếm một platform thread riêng suốt vòng đời. Khi thực hiện các thao tác **blocking tương thích**, virtual thread có thể được **unmount** khỏi carrier platform thread và nhường carrier cho công việc khác.

~~~java
try (var executor =
        java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(
            () -> http.send(request,
                    HttpResponse.BodyHandlers.ofString()));
    HttpResponse<String> response = future.get();
}
~~~

Vì vậy, cùng phong cách code tuần tự có thể phục vụ nhiều tác vụ đang chờ mạng hơn mà không cần tạo số platform threads tương ứng. Nhưng **virtual threads không khiến network latency biến mất**, không làm HTTP API trả dữ liệu nhanh hơn và không biến mọi thư viện blocking thành implementation không chặn carrier.

Điểm mạnh:

- Đơn giản hóa concurrent I/O với code dạng tuần tự, exceptions và stack traces quen thuộc.
- Phù hợp với phần lớn ứng dụng Java có thư viện blocking và nhiều outbound calls.
- Giảm nhu cầu cấu hình worker thread pool rất lớn chỉ để chờ mạng.

Giới hạn:

- Không tạo ra **backpressure** hoặc giới hạn tổng số outbound requests một cách tự động.
- Mỗi virtual thread vẫn dùng heap/continuation stack và các tài nguyên khác.
- Carrier thread có thể bị chiếm bởi **pinning** hoặc native/blocking code không unmount được; mức độ phụ thuộc JDK/runtime.
- Blocking database, locks, synchronized và các thư viện không được thiết kế tốt vẫn gây contention/tail latency.

### 1.3. Reactive, event-loop và non-blocking I/O

Reactive client như **Spring WebClient** dựa trên publisher **Mono/Flux** và HTTP connector hỗ trợ I/O bất đồng bộ. Một request không giữ một thread riêng trong lúc chờ response. Khi bytes hoặc tín hiệu đến, event loop và reactive operators xử lý chúng.

~~~java
Mono<String> response = webClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .retrieve()
        .bodyToMono(String.class);
~~~

Đoạn trên **chỉ định nghĩa publisher**, chưa tự thực hiện HTTP call cho tới khi có subscription. Một subscription có thể được thực hiện bởi server reactive request, StepVerifier, subscribe() hoặc terminal operator phù hợp. Trong WebFlux server, không gọi **block()** trên event loop để “đợi kết quả”.

Điểm mạnh:

- I/O concurrency cao với số event-loop threads nhỏ nếu pipeline thực sự non-blocking.
- Hỗ trợ composition, cancellation, backpressure theo Reactive Streams và streaming body.
- Phù hợp khi HTTP, database, queues và các xử lý downstream đều reactive/non-blocking.

Giới hạn:

- Code/data flow phức tạp hơn với operators, subscriptions, context propagation và error signals.
- Một thao tác **blocking** trên event loop có thể ảnh hưởng nhiều requests.
- Backpressure của Flux không đồng nghĩa upstream HTTP server luôn tôn trọng nhu cầu ở cấp application.
- Codec buffering, connection pool, scheduler, heap, DB và quota vẫn có giới hạn hữu hạn.

### 1.4. Bảng so sánh bản chất

| Tiêu chí | Blocking + platform threads | Blocking + virtual threads | Reactive + non-blocking HTTP |
| --- | --- | --- | --- |
| **Phong cách code** | Tuần tự, blocking. | Tuần tự, blocking ở mức code. | Publisher/operators, async signals. |
| **Một lời gọi đang chờ mạng** | Thường giữ một platform worker. | Có thể unmount virtual thread; giải phóng carrier. | Không giữ worker riêng nếu I/O non-blocking. |
| **Concurrency lớn với I/O dài** | Cần nhiều platform workers/queue tuning. | Nhiều virtual threads, vẫn cần admission control. | Nhiều in-flight operations, cần concurrency/backpressure. |
| **CPU-bound work** | Cần CPU cores, không được miễn phí. | Cần CPU cores, không được miễn phí. | Cần CPU cores, không được miễn phí. |
| **Giới hạn gọi upstream** | Bounded executor/semaphore/pool. | Semaphore/bulkhead/rate limiter, không đếm virtual threads như quota. | flatMap concurrency/bulkhead/rate limiter. |
| **Blocking thư viện cũ** | Tự nhiên. | Thường tự nhiên, kiểm tra pinning/compatibility. | Cần isolate blocking hoặc chọn reactive driver. |
| **Streaming/backpressure** | Streams/iterators với quản lý thủ công. | Streams/iterators với quản lý thủ công. | Flux/backpressure mạnh hơn trong pipeline đúng thiết kế. |
| **Debugging** | Stack tuần tự quen thuộc. | Stack tuần tự, nhiều virtual threads. | Async call chains, cần tracing/context. |
| **Khi upstream bị chậm** | Worker occupancy/queue tăng. | In-flight tasks/heap/pool wait tăng. | In-flight subscriptions/buffers/queue tăng. |
| **Có tự giải quyết retry/timeout không?** | Không. | Không. | Không. |

**Cần nhớ:** “Blocking” mô tả hành vi lời gọi ở mức API; “virtual thread” mô tả cách JVM lập lịch thread; “reactive” mô tả mô hình xử lý bất đồng bộ và tín hiệu dữ liệu. Chúng không cùng một trục phân loại, nhưng có thể đem so sánh như **ba cấu hình kiến trúc hoàn chỉnh** phục vụ cùng use case.

## 2. Cùng một bài toán: truy vấn tồn kho từ HTTP API

### 2.1. Hợp đồng nghiệp vụ dùng cho cả ba cách

Một logical operation:

~~~http
GET /v1/inventory/SKU-001 HTTP/1.1
Host: inventory.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-001","availableUnits":42}
~~~

Phản hồi lỗi mẫu:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/problem+json

{"title":"Inventory service unavailable","status":503}
~~~

Đây là API **giả định dùng trong benchmark**; hostname không phải endpoint thực. Mỗi logical operation gửi **một GET** và mong một JSON record với sku hợp lệ và availableUnits không âm. Không thêm fan-out, cache hoặc retry ẩn chỉ cho một implementation.

### 2.2. Những điều phải giữ giống nhau

| Thành phần workload | Quy tắc so sánh công bằng |
| --- | --- |
| Endpoint/method | Cùng GET, path template, query và headers. |
| Payload | Cùng JSON schema, số bytes và validation. |
| Authentication | Cùng bearer/API key nếu cần, không riêng một phương án. |
| Server think time | Cùng phân phối delay và error injection. |
| Logical operations | Cùng số lượng/lượng arrivals, không nhân request ngầm. |
| Timeout | Cùng connect/response/overall budgets theo SLA. |
| Retry | Tắt hết trong phép đo baseline hoặc đồng nhất policy. |
| Connection reuse | Dùng client singleton và pool/HTTP version tương đương. |
| In-flight limit | Cùng mức concurrency admission để so một cấu hình. |
| Response decoding | Cùng JSON fields và schema check; ghi rõ libraries/overhead. |
| Hardware/JVM | Cùng CPU quota, RAM limit, heap, JDK build và GC settings. |
| Client/server placement | Cùng topology và network conditions. |
| Measurement | Cùng load model, warmup, thời lượng, percentiles và sampling. |

Đặc biệt, **không** so một blocking client chạy hai calls tuần tự với một reactive client gộp chúng song song; kết quả đó chủ yếu đo **fan-out concurrency**, không đo executor model. Với bài thực tế có nhiều upstreams, thiết kế một scenario riêng, nêu rõ critical path và cho cả ba mô hình cùng số calls và cơ chế concurrency tương đương.

### 2.3. Thiết kế dữ liệu và lỗi chuẩn cho benchmark

~~~java
public record InventoryDto(String sku, Long availableUnits) {
    public void validate() {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Missing sku");
        }
        if (availableUnits == null || availableUnits < 0) {
            throw new IllegalArgumentException(
                    "availableUnits must be nonnegative");
        }
    }
}
~~~

Dùng Long thay cho long để Jackson không biến field thiếu thành giá trị primitive mặc định 0 rồi ngầm coi như dữ liệu hợp lệ. Với bài đo latency, validation này phải chạy trong cả ba implementation. Khi có lỗi HTTP hoặc JSON, nên giữ actual status và báo failure, **không trả InventoryDto giả**.

### 2.4. Ba workloads nên đo

1. **I/O-bound happy path:** 200 JSON nhỏ, upstream delay lần lượt 20, 100, 300 ms.
2. **Mixed error path:** 95% thành công, 3% HTTP 503 và 2% timeout, không retry trong baseline.
3. **CPU-heavy transform:** JSON hoặc transform lớn hơn, ví dụ kiểm tra 2–5 ms CPU mỗi response; có thể thêm 4xx/large body để thấy giới hạn decode.

Các tỷ lệ và delays trên là **dữ liệu giả thiết để tổ chức thử nghiệm**, không phải tiêu chuẩn benchmark. Thực tế cần thiết kế thêm warm connection vs cold TLS, 1KB/32KB/256KB payload, HTTP/1.1 vs HTTP/2 và cách server xử lý nhiều requests đồng thời.

### 2.5. Đo client và upstream tách biệt

~~~mermaid
flowchart LR
    L["Load generator"] --> S["Ứng dụng dưới test"]
    S --> A["Outbound HTTP client"]
    A --> Q["Connection/pool/stream budget"]
    Q --> U["Controlled upstream"]
    U --> Q
    Q --> A
    A --> S
    S --> L
~~~

Nếu load generator, application và upstream chạy trên cùng một máy nhỏ, benchmark có thể chỉ đo CPU contention do ba tiến trình tranh nhau, không phản ánh thiết kế client. Ưu tiên tách máy/containers có CPU quotas rõ và thu metrics của **cả client và upstream**. Với môi trường local, phải báo rõ hạn chế.

## 3. Tính toán trước khi đo: latency, concurrency và throughput

### 3.1. Little's Law

Trong một hệ thống ổn định về thống kê, Little's Law:

\[
L = \lambda W
\]

Trong đó:

- **L**: số logical operations trung bình đang ở trong hệ thống.
- **\(\lambda\)**: throughput/arrival rate trung bình (operations/second) tại điều kiện cân bằng.
- **W**: thời gian trung bình một operation ở trong hệ thống (seconds).

Ví dụ ứng dụng muốn đạt **500 GET/giây**, response time trung bình **0,2 giây** thì cần khoảng:

\[
L = 500 \times 0{,}2 = 100
\]

logical operations đang đồng thời trong hệ thống. Nếu upstream p99 rất cao và response time trung bình tăng lên **0,5 giây** ở cùng throughput, số đang tồn tại trung bình tăng khoảng **250**. Đây không phải yêu cầu tạo 250 platform threads cho reactive hay virtual-thread, mà là **concurrency demand** cần được kiểm soát.

### 3.2. Khi nào không áp dụng máy móc

Little's Law liên quan đến averages trong hệ thống ổn định. Khi tải vượt capacity, queue tăng không giới hạn hoặc hệ thống chưa đạt steady state, không thể lấy W đo tại tải thấp để dự đoán chính xác p99 ở tải cao. Vì W gồm **queue wait + service time**, queue thường làm response time tăng mạnh gần điểm bão hòa.

### 3.3. Giới hạn throughput gần đúng từ concurrency budget

Với tối đa **C in-flight HTTP operations** và mỗi operation chiếm capacity trung bình **S giây**:

\[
\text{throughput tối đa do concurrency} \approx \frac{C}{S}
\]

Nếu C=100 và S=0,2 giây thì khoảng **500 operations/s** ở điều kiện lý tưởng. Nếu upstream quota thực tế là 300 requests/s, throughput bền vững vẫn không thể tự vượt 300 bằng cách tạo thêm threads. Khi S tăng do network, C trở thành giới hạn rõ ràng hơn.

Đây chỉ là **xấp xỉ cấu trúc**, không phải cam kết SLA: pool acquire, retry, rate limit, p99, CPU và server capacity làm con số giảm.

### 3.4. Concurrency, parallelism và throughput không đồng nghĩa

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Concurrency** | Nhiều operations cùng đang diễn ra/chờ. | 500 GET đang chờ response. |
| **Parallelism** | Nhiều operations thực sự chạy CPU đồng thời. | 8 cores xử lý JSON/crypto. |
| **Throughput** | Số operations hoàn thành mỗi giây. | 320 GET/s. |
| **Latency** | Thời gian một operation từ start đến completion. | p95=280 ms. |
| **Queue wait** | Thời gian chờ được nhận vào executor/pool/bulkhead. | 150 ms trước khi connect. |
| **Service time** | Thời gian xử lý sau khi được nhận vào một resource. | 100 ms HTTP response. |

Một virtual thread đang park vì I/O vẫn được tính là **operation in-flight**, nhưng không tiêu tốn một CPU core riêng khi chờ. Một reactive publisher được subscribe và đang chờ network cũng là in-flight. Vì vậy, tăng concurrency không phải luôn tăng parallelism hay throughput.

### 3.5. Tail latency quyết định trải nghiệm

Một workload có:

~~~text
p50 = 70 ms
p95 = 300 ms
p99 = 1500 ms
mean = 110 ms
~~~

có thể trông ổn nếu chỉ nhìn mean, nhưng 1% requests chậm tới 1,5 giây. Trong hệ thống có fan-out, xác suất ít nhất một downstream call chậm thường tăng theo số calls. Nên đo **p50/p90/p95/p99/p99.9**, timeout rate, queue wait và tỷ lệ lỗi, với sample count đủ lớn để các tail percentiles có ý nghĩa.

## 4. Cố định HTTP transport và response contract

### 4.1. Tạo một JDK HttpClient dùng lại cho cả hai blocking models

Không xây **một HttpClient mới cho mỗi request**. Việc đó có thể khiến benchmark đo connection initialization, TLS/DNS và resource churn chứ không còn so đúng concurrency model. Dùng một instance được chia sẻ và cấu hình rõ.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient sharedJdkClient = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(2))
        .build();
~~~

**HTTP/1.1** được chọn trong một nhánh benchmark đầu tiên để dễ quan sát connection behavior. Thực hiện một nhánh riêng cho **HTTP/2** nếu provider và connector hỗ trợ; không để blocking dùng HTTP/1.1 nhưng reactive dùng HTTP/2 rồi quy chênh lệch throughput cho reactive.

JDK HttpClient có thể reuse connections. Nhưng **connectTimeout** chỉ liên quan giai đoạn kết nối; timeout lấy response/body, HTTP connection pool, DNS và tổng business deadline cần quan sát riêng. JDK HttpClient public API không cung cấp mọi connection-pool tuning knob giống Apache HttpClient hoặc Reactor Netty; ghi rõ giới hạn kiểm soát của transport này.

### 4.2. Một blocking fetcher cho platform và virtual threads

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class InventoryBlockingFetcher {
    private static final int MAX_BODY_BYTES = 32 * 1024;
    private final HttpClient http;
    private final ObjectMapper json;

    public InventoryBlockingFetcher(
            HttpClient http, ObjectMapper json) {
        this.http = http;
        this.json = json;
    }

    public InventoryDto fetch(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Inventory status " + response.statusCode());
            }
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (!contentType.toLowerCase(Locale.ROOT)
                    .startsWith("application/json")) {
                throw new IllegalStateException(
                        "Unexpected inventory media type");
            }

            byte[] payload = body.readNBytes(MAX_BODY_BYTES + 1);
            if (payload.length > MAX_BODY_BYTES) {
                throw new IOException("Inventory response too large");
            }
            if (payload.length == 0) {
                throw new IOException("Missing inventory JSON");
            }
            InventoryDto result = json.readValue(
                    payload, InventoryDto.class);
            if (result == null) {
                throw new IOException("Inventory JSON null");
            }
            result.validate();
            return result;
        }
    }
}
~~~

**ObjectMapper** có thể được dùng đồng thời bởi nhiều threads khi đã cấu hình xong và không bị sửa configuration trong lúc dùng. Một instance chung giúp tránh startup/allocation noise. Không chia sẻ mutable DTO hoặc SimpleDateFormat không thread-safe giữa các workers.

**Đây là baseline với body nhỏ được kiểm soát**. Phương thức readNBytes với giới hạn MAX_BODY_BYTES+1 giới hạn lượng bytes giữ trong memory và try-with-resources đóng body. **HttpRequest.timeout kết hợp BodyHandlers.ofInputStream không bảo đảm mọi thời gian đọc InputStream sau khi send trả response đều bị cắt đúng deadline**; production cần watchdog/read timeout/cancellation bao body consumption. Trong benchmark phải kiểm tra transport không bị treo vô hạn khi upstream chậm body.

Một response lỗi 503 không được biến thành InventoryDto rỗng. Đo riêng **error status handling overhead** bằng workload lỗi; với baseline chỉ thành công, số logical requests và JSON validations phải giống nhau.

### 4.3. Công bằng không nghĩa là mọi implementation có cùng internal code path

Blocking fetcher tự đọc bytes và gọi Jackson. WebClient có thể dùng HTTP message readers/codecs. Hai đường decode sẽ có allocation khác nhau, nên một phép đo thực tế về **architecture end-to-end** bao gồm cả overhead này. Nếu mục tiêu là đo riêng **concurrency scheduling**, có thể tạo benchmark phụ:

- Chạy cùng **JDK HttpClient** cho platform threads và virtual threads.
- Cho reactive chạy WebClient với **JdkClientHttpConnector** dùng cùng loại JDK HttpClient.
- Thực hiện benchmark tiếp với **Reactor Netty** để đánh giá cấu hình reactive thường dùng trong Spring.
- Đo riêng JSON decoding và transform ở cùng thread/scheduler nếu cần phân rã.

Không tuyên bố chênh lệch từ WebClient+Reactor Netty với JDK blocking là “do reactive” mà bỏ qua HTTP connector, pool, codecs, compression và negotiated protocol.

### 4.4. Tách cold-start khỏi steady state

Lần gọi đầu có thể gồm DNS resolution, TCP/TLS establishment, JIT warmup, lazy class loading hoặc Jackson serializer/deserializer initialization. Nên đo:

- **Cold request latency:** trải nghiệm khởi tạo client/connection mới.
- **Warm steady-state:** client/pool đã warm, đo throughput/latency khi tải ổn định.
- **Connection churn:** upstream đóng idle connections, DNS rotate hoặc TLS handshakes tăng.

Không trộn cold và warm measurements thành một p95 rồi suy diễn cho production long-lived service.

## 5. Platform-thread blocking: executor có giới hạn

### 5.1. Vì sao cần giới hạn số tasks được gửi vào pool?

~~~java
ExecutorService pool = Executors.newFixedThreadPool(100);
for (URI uri : urls) {
    pool.submit(() -> fetcher.fetch(uri));
}
~~~

Đây **không phải** pattern throughput an toàn nếu urls rất lớn. newFixedThreadPool dùng một **unbounded work queue** mặc định; submit hàng triệu tasks có thể làm memory tăng, requests chờ rất lâu hoặc client báo còn nhiều task “đang xử lý” dù thực tế chưa bắt đầu HTTP.

Với benchmark, dùng **sliding window** có tối đa C tasks đã được submit nhưng chưa hoàn tất. Như vậy, cả platform và virtual-thread variants có thể chạy cùng giới hạn **logical in-flight**.

### 5.2. Một bounded batch runner dùng chung

~~~java
import java.net.URI;
import java.util.List;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ExecutionException;

@FunctionalInterface
interface InventoryFetch {
    InventoryDto fetch(URI uri) throws Exception;
}

record InventoryBatchSummary(
        int completed, long totalAvailableUnits) {}

public final class InventoryBlockingBatch {
    private InventoryBlockingBatch() {}

    public static InventoryBatchSummary run(
            List<URI> urls, ExecutorService executor,
            InventoryFetch fetch, int maxInFlight)
            throws InterruptedException, ExecutionException {
        if (maxInFlight < 1) {
            throw new IllegalArgumentException("maxInFlight must be > 0");
        }

        CompletionService<InventoryDto> completions =
                new ExecutorCompletionService<>(executor);
        int submitted = 0;
        int completed = 0;
        int inFlight = 0;
        long totalUnits = 0L;

        while (submitted < urls.size() && inFlight < maxInFlight) {
            URI uri = urls.get(submitted++);
            completions.submit(() -> fetch.fetch(uri));
            inFlight++;
        }

        while (completed < urls.size()) {
            InventoryDto inventory = completions.take().get();
            totalUnits = Math.addExact(
                    totalUnits, inventory.availableUnits());
            completed++;
            inFlight--;
            if (submitted < urls.size()) {
                URI uri = urls.get(submitted++);
                completions.submit(() -> fetch.fetch(uri));
                inFlight++;
            }
        }
        return new InventoryBatchSummary(completed, totalUnits);
    }
}
~~~

Đây là **runner cho happy-path benchmark với finite input List**, không phải production load-shedder hoàn chỉnh. Nếu một task ném exception, get() ném ExecutionException và runner thoát; các tasks đã submit có thể vẫn chạy. Production phải thu thập outcomes theo từng operation, cancel/close outstanding tasks theo policy và ghi failures. Với dữ liệu lớn không tạo List hàng triệu URIs nếu có thể dùng iterator/stream bounded producer.

Lợi ích của thiết kế:

- Không có hơn **maxInFlight** outstanding tasks do runner tạo.
- Thread pool có thể có tối đa số platform workers được chỉ định.
- Một task hoàn thành mới cho phép submit thêm một task.
- Cùng logic aggregation và submission được dùng cho virtual-thread variant.

### 5.3. Chạy bằng fixed platform threads

~~~java
int concurrency = 100;
InventoryBlockingFetcher fetcher =
        new InventoryBlockingFetcher(
                sharedJdkClient, new ObjectMapper());

try (var pool = java.util.concurrent.Executors
        .newFixedThreadPool(concurrency)) {
    InventoryBatchSummary result = InventoryBlockingBatch.run(
            urls, pool, fetcher::fetch, concurrency);
    System.out.println(result);
}
~~~

**urls** là danh sách các URI đã được tạo/duyệt hợp lệ, cùng inputs cho tất cả variants. Tạo **trước vùng đo** nếu không muốn chi phí URI generation làm nhiễu. Không dùng System.out.println trong loop request benchmark vì console I/O làm méo latency.

### 5.4. Quan sát queue và workers

Với fixed pool 100 và maxInFlight 100, requests do runner submit thường bắt đầu nhanh khi workers rảnh, nhưng vẫn có queue wait nếu có shared executor hoặc tasks khác. Nếu maxInFlight=500 nhưng pool chỉ 100 threads, có thêm **executor queue**; cần đo hai cấu hình riêng chứ không giả vờ concurrency đã bằng 500 ở network layer.

Với HTTP pool có giới hạn nhỏ hơn workers, 100 threads có thể cùng bị chặn vì chờ connection, làm CPU thấp nhưng p99 tăng. Không tăng platform thread count trước khi đo **HTTP connection acquisition wait**.

### 5.5. Điểm mạnh thực tế của mô hình platform thread

Nếu application chỉ có 20–100 concurrent outbound operations, upstream nhanh, pool đủ lớn và load có giới hạn, fixed platform threads có thể đạt SLA rất tốt với code đơn giản. Không có lý do bắt buộc đổi kiến trúc chỉ vì reactive/virtual threads tồn tại.

## 6. Virtual threads: giữ blocking API, thay cơ chế thực thi

### 6.1. Chỉ đổi executor, giữ toàn bộ HTTP behavior

~~~java
int concurrency = 100;

try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {
    InventoryBatchSummary result = InventoryBlockingBatch.run(
            urls, executor, fetcher::fetch, concurrency);
    System.out.println(result);
}
~~~

Đây là phép so sánh **khá sạch** giữa platform và virtual threads: cùng InventoryBlockingFetcher, cùng JDK HttpClient instance/configuration, cùng JSON decoding, cùng input URLs, cùng maxInFlight, chỉ thay executor.

Để thấy virtual threads có lợi khi nhiều requests cùng chờ network, phải **quét concurrency nhiều mức**, ví dụ 20, 100, 300, 1000, rồi quan sát throughput, p99, CPU và memory. Với concurrency thấp và upstream nhanh, khác biệt có thể nhỏ hoặc chi phí tạo virtual thread không đáng kể so với network.

### 6.2. Không dùng virtual-thread count làm rate limiter

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (URI uri : millionsOfUrls) {
        executor.submit(() -> fetcher.fetch(uri));
    }
}
~~~

Virtual threads nhẹ hơn platform threads về chi phí chờ I/O nhưng **không miễn phí**. Cách submit không giới hạn vẫn có thể tạo rất nhiều virtual threads, outstanding HTTP requests, heap allocations, sockets hoặc tasks chờ pool. Cần **bounded submission**, semaphore, bulkhead, upstream rate limiter và **overall deadline**.

### 6.3. Semaphore đúng vai trò, không nhầm với executor

Một pattern đơn giản:

~~~java
java.util.concurrent.Semaphore permits =
        new java.util.concurrent.Semaphore(100);

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() -> {
        permits.acquire();
        try {
            return fetcher.fetch(uri);
        } finally {
            permits.release();
        }
    });
    InventoryDto result = future.get();
}
~~~

Semaphore giới hạn phần HTTP critical section; **nhưng code chỉ có một future để minh họa cơ chế**, không phải benchmark throughput. Nếu submit một triệu virtual threads rồi cho tất cả đợi Semaphore, vẫn có thể giữ một triệu tasks trong memory. Vì vậy **admission control trước submission** hoặc bounded producer tốt hơn khi input là dòng lớn. Với production, dùng tryAcquire(timeout) và error/interrupt policy phù hợp để không chờ permit vô hạn.

### 6.4. Virtual thread không phải “thread pool rất lớn”

Java thiết kế mô hình **virtual-thread-per-task**, không cần pool virtual threads để reuse như platform workers. Một virtual thread đại diện một task logical; khi kết thúc, nó hết vòng đời. Concurrency nên điều khiển theo **resource budgets**, không bằng cách tái sử dụng một số ít virtual threads.

### 6.5. Carrier threads và giới hạn CPU

Virtual threads được lên lịch trên carrier platform threads. Khi một virtual thread chạy CPU-bound JSON transform, nó vẫn cần carrier và CPU time. Với 8 cores, tạo 10.000 virtual threads để xử lý 10.000 lần hashing/JSON nặng không cho phép chạy thực sự 10.000 CPU tasks đồng thời. Khi workload CPU-bound, tối ưu thuật toán, batching, allocation, CPU resources và rate/queue control quan trọng hơn đổi thread model.

### 6.6. Pinning và sự khác nhau giữa JDK versions

Ở **Java 21**, virtual thread có thể bị **pinned** trên carrier trong một số tình huống như blocking khi đang giữ monitor qua synchronized hoặc native code; pinning kéo dài làm mất lợi ích unmount. JDK có Java Flight Recorder (JFR) events để quan sát virtual-thread pinning và một số phiên bản có tracing diagnostics tương ứng.

**JDK 24/JEP 491** đã thay đổi cơ chế monitor để virtual threads có thể block trong synchronized mà không bị pinning theo cách từng xảy ra trước đó. Điều này **không có nghĩa mọi native/blocking call đều unmount an toàn trên mọi JDK**, và lock contention vẫn gây chậm. Khi benchmark, ghi rõ **JDK build**, dùng JFR/thread diagnostics thích hợp và kiểm tra các thư viện sử dụng thực tế. Không sửa mọi synchronized thành ReentrantLock chỉ dựa trên tài liệu cũ.

### 6.7. ThreadLocal, context và resource ownership

Virtual threads hỗ trợ ThreadLocal nhưng không nên giữ dữ liệu lớn trong ThreadLocal của mỗi task. Trong hệ thống có hàng nghìn virtual threads, context copies/large per-thread allocations có thể làm heap tăng. Luôn:

- Dọn ThreadLocal/context sau operation; không để references sống vô hạn.
- Không chia sẻ mutable request state/HTTP headers giữa các tasks.
- Giữ đúng credentials/tenant context mỗi request.
- Khi task bị interrupt/cancel, dừng tạo thêm HTTP work và release permit.
- Đo cả **virtual threads tồn tại**, **carrier occupancy** và **heap live objects**, không chỉ platform thread count.

### 6.8. Khi nào virtual threads phát huy rõ nhất?

Khi service đã dùng blocking HTTP/JDBC libraries, có nhiều requests độc lập cùng chờ I/O, nhưng codebase chưa thích hợp với reactive end-to-end, virtual threads thường là hướng đơn giản để cải thiện **concurrency efficiency**. Vẫn phải kiểm chứng API/provider rate limit, connection pool, thread-local memory, database capacity và JDK/runtime compatibility.

## 7. Reactive WebClient: bất đồng bộ với concurrency có giới hạn

### 7.1. Giữ JDK transport làm nhánh kiểm chứng công bằng

Trong nhánh so sánh API/concurrency, WebClient có thể được cấu hình với **JdkClientHttpConnector** trên JDK HttpClient cùng cấu hình. Khi đo thực tế, tạo một client/connector tương đương cho mỗi lượt đo, không cho hai workloads cùng tranh pool.

~~~java
import org.springframework.http.client.reactive.JdkClientHttpConnector;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;

ExchangeStrategies codecLimits = ExchangeStrategies.builder()
        .codecs(config -> config.defaultCodecs()
                .maxInMemorySize(32 * 1024))
        .build();

WebClient webClient = WebClient.builder()
        .clientConnector(
                new JdkClientHttpConnector(sharedJdkClient))
        .exchangeStrategies(codecLimits)
        .build();
~~~

Việc dùng cùng **loại transport/JDK HttpClient configuration** giúp giảm một biến nhiễu. Tuy nhiên, WebClient vẫn có Reactor pipeline và Spring codecs trong khi blocking fetcher tự parse Jackson; đây là **architecture-level comparison**, không hoàn toàn thuần túy benchmark scheduler. Giữ cả payload/schema/validation và failure policy giống nhau, ghi rõ khác biệt còn lại.

### 7.2. Reactive fetcher kiểm tra status và body

~~~java
import java.net.URI;
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class InventoryReactiveFetcher {
    private final WebClient client;

    public InventoryReactiveFetcher(WebClient client) {
        this.client = client;
    }

    public Mono<InventoryDto> fetch(URI uri) {
        return client.get()
                .uri(uri)
                .accept(MediaType.APPLICATION_JSON)
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();
                    if (status != 200) {
                        return response.releaseBody().then(
                                Mono.<InventoryDto>error(
                                    new IllegalStateException(
                                        "Inventory status " + status)));
                    }
                    MediaType contentType = response.headers()
                            .contentType().orElse(null);
                    if (contentType == null
                            || !MediaType.APPLICATION_JSON
                                    .isCompatibleWith(contentType)) {
                        return response.releaseBody().then(
                                Mono.<InventoryDto>error(
                                    new IllegalStateException(
                                        "Unexpected inventory media type")));
                    }
                    return response.bodyToMono(InventoryDto.class)
                            .switchIfEmpty(Mono.error(
                                    new IllegalStateException(
                                        "Missing inventory JSON")))
                            .doOnNext(InventoryDto::validate);
                })
                .timeout(Duration.ofSeconds(3));
    }
}
~~~

Với WebClient, publisher chỉ được thực thi khi có subscription. **exchangeToMono** cho phép kiểm tra status trước khi decoder làm việc. Đường không dùng body gọi **releaseBody**, còn đường bodyToMono tiêu thụ body. Đoạn code dùng timeout ở reactive pipeline, nhưng phải xác minh request/connection/body cancellation thực tế theo connector; không cho rằng timeout ứng dụng có thể ngắt mọi blocking sink khác bên ngoài publisher.

JDK blocking code giới hạn response bằng 32 KiB. WebClient codec sử dụng **maxInMemorySize=32KiB** để kiểm soát buffering cho các readers áp dụng; thêm limits cho headers, decompression, JSON nesting và input size nếu provider không đáng tin. Nếu JSON body invalid, Reactive fetcher phát lỗi và baseline benchmark thành công phải loại các failures khỏi số successful operations.

### 7.3. Reactive batch với flatMap concurrency có giới hạn

~~~java
import java.net.URI;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class InventoryReactiveBatch {
    private final InventoryReactiveFetcher fetcher;

    public InventoryReactiveBatch(InventoryReactiveFetcher fetcher) {
        this.fetcher = fetcher;
    }

    public Mono<InventoryBatchSummary> run(
            List<URI> urls, int maxInFlight) {
        if (maxInFlight < 1) {
            return Mono.error(
                    new IllegalArgumentException("maxInFlight must be > 0"));
        }
        return Flux.fromIterable(urls)
                .flatMap(fetcher::fetch, maxInFlight)
                .reduce(
                    new InventoryBatchSummary(0, 0L),
                    (summary, item) -> new InventoryBatchSummary(
                        summary.completed() + 1,
                        Math.addExact(
                            summary.totalAvailableUnits(),
                            item.availableUnits())));
    }
}
~~~

Đặt **maxInFlight=100** cho phép tối đa khoảng 100 asynchronous inventory fetch Monos đang được subscribe tại một thời điểm do flatMap điều phối (với mỗi inner publisher chỉ sinh một DTO). Không viết flatMap không bounds cho nguồn cực lớn. Với dữ liệu vô hạn, upstream source cũng cần backpressure và queue cap; chỉ giới hạn flatMap chưa đủ nếu có operator buffer vô hạn trước đó.

Chạy trong **standalone test/benchmark harness**:

~~~java
InventoryReactiveBatch reactive = new InventoryReactiveBatch(
        new InventoryReactiveFetcher(webClient));

InventoryBatchSummary result = reactive.run(urls, 100)
        .block(Duration.ofSeconds(90));
System.out.println(result);
~~~

**Không gọi block() cho từng HTTP operation.** Một lần block ở rìa **standalone harness** chỉ chờ cả batch hoàn thành; nó không biến mỗi request trong flatMap thành synchronous GET. Trong WebFlux application request handler, trả thẳng **Mono/Flux** thay vì gọi block trên event loop.

### 7.4. Reactor Netty là một benchmark axis khác

Một cấu hình reactive thường dùng trong Spring:

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.resources.ConnectionProvider;
import reactor.netty.http.client.HttpClient;

ConnectionProvider provider = ConnectionProvider.builder(
        "inventory-benchmark")
        .maxConnections(100)
        .pendingAcquireMaxCount(200)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

HttpClient nettyHttp = HttpClient.create(provider)
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(3));

WebClient nettyClient = WebClient.builder()
        .clientConnector(
                new ReactorClientHttpConnector(nettyHttp))
        .exchangeStrategies(codecLimits)
        .build();

// Sau khi benchmark hoàn tất và không còn active subscriptions:
provider.dispose();
~~~

Đây là **nhánh WebClient + Reactor Netty**, không phải cùng transport như JDK blocking. Ghi rõ mỗi run dùng connector nào. Nếu dùng connection provider tùy chỉnh, quản lý lifecycle cleanup. **maxConnections** và **pendingAcquireMaxCount** tác động tới pool admission/queue; **flatMap concurrency** giới hạn logical subscribed calls. Hai giới hạn này cần điều chỉnh cùng nhau. Với HTTP/2, số streams không thể suy đơn giản từ số TCP connections.

### 7.5. Blocking chen vào reactive event loop làm sai kết luận

~~~java
// Không nên làm trên event loop nếu method gọi DB blocking:
return webClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .retrieve()
        .bodyToMono(InventoryDto.class)
        .map(dto -> blockingJdbcRepository.saveAndReturn(dto));
~~~

Nếu JDBC chậm 200 ms và map chạy trên event loop, một số ít event-loop threads có thể bị chiếm, kéo tail latency của nhiều requests lên cao. Cần reactive DB driver, hoặc cô lập blocking operation qua scheduler/worker pool có bounds:

~~~java
return inventoryReactiveFetcher.fetch(uri)
        .flatMap(dto -> Mono.fromCallable(
                        () -> blockingJdbcRepository.saveAndReturn(dto))
                .subscribeOn(reactor.core.scheduler.Schedulers
                        .boundedElastic()));
~~~

Trong sản xuất, **boundedElastic không phải tài nguyên vô hạn**: có thread/queue limits, cần xem các limits và dữ liệu downstream. Java runtime và Reactor version cũng ảnh hưởng chiến lược thực thi boundedElastic; khi đo benchmark phải ghi scheduler configuration, không dùng một pipeline với DB blocking cho reactive còn hai blocking variants chỉ parse JSON.

### 7.6. Khi nào reactive có lợi rõ ràng?

Reactive thường phù hợp khi ứng dụng cần kết hợp nhiều I/O streams, có pipeline non-blocking end-to-end, xử lý streaming responses và muốn thể hiện **cancellation/backpressure** trong dataflow. Lợi ích thực tế phụ thuộc vào việc toàn bộ chain không block event loop và có **bounded resources**. Không chỉ thay RestClient thành WebClient rồi kết luận CPU giảm hoặc latency cải thiện.

## 8. HTTP client, connection pooling và HTTP/2: các giới hạn chung

### 8.1. Thay mô hình thread không đồng nghĩa thay capacity upstream

~~~mermaid
flowchart LR
    A["Logical operations"] --> B["Admission / bulkhead"]
    B --> C["Platform / virtual / reactive execution"]
    C --> D["HTTP pool / stream acquisition"]
    D --> E["DNS + connect + TLS"]
    E --> F["Provider HTTP API"]
    F --> E
    E --> D
    D --> C
~~~

Nếu upstream chỉ chấp nhận 100 concurrent requests, việc tạo 10.000 virtual threads hoặc subscriptions không làm server xử lý 10.000 requests đồng thời. Phần vượt limit sẽ bị queue tại client, proxy, kernel hoặc provider, hoặc nhận 429/503/reset. Việc chuyển backlog từ executor queue sang HTTP pool queue có thể khiến biểu đồ “threads waiting” đẹp hơn nhưng không cải thiện **end-to-end latency**.

### 8.2. Các bộ giới hạn không thay thế nhau

| Bộ giới hạn | Bảo vệ điều gì? | Cách quan sát |
| --- | --- | --- |
| **Platform worker pool** | Số OS threads thực thi blocking tasks. | Active workers, executor queue wait. |
| **Virtual-thread admission budget** | Số logical tasks được nhận. | Virtual threads active, queued submissions. |
| **Reactive flatMap concurrency** | Số inner publishers đang subscribe. | Active subscriptions, downstream demand. |
| **HTTP connection pool** | Số TCP connections/client resources. | Active/idle connections, acquire wait. |
| **HTTP/2 stream limit** | Số streams trên HTTP/2 connections. | Stream concurrency, refused/reset streams. |
| **Upstream rate limit** | Requests/second, minute hoặc token quota. | 429, Retry-After, quota remaining. |
| **Bulkhead** | Concurrency của một dependency/operation. | Accepted/rejected/queue duration. |
| **CPU/GC/memory budget** | Local compute and allocation capacity. | CPU saturation, GC pause, heap usage. |

Nếu có nhiều service instances, limit **100 mỗi instance** tạo tổng **100 × replicas** upstream requests. Với quota chung theo API key/account, cần rate limiter/coordination chia sẻ, không chỉ semaphore cục bộ.

### 8.3. HTTP/1.1 và HTTP/2 phải được test riêng

HTTP/1.1 thường không multiplex nhiều concurrent requests trong cùng connection như HTTP/2. HTTP/2 có thể mở nhiều streams trên một TCP connection, nên một cấu hình maxConnections thấp không đồng nghĩa ít in-flight calls. **Server-advertised SETTINGS_MAX_CONCURRENT_STREAMS**, connection/window flow control và client pooling có thể quyết định throughput.

Để so sánh:

- Ghi **negotiated protocol** của từng run.
- Dùng cùng HTTP version ở cả ba variants trong nhánh so sánh chính.
- Đo số TCP connections **và** active HTTP/2 streams.
- Phân biệt HTTP/2 multiplexing gains với reactive/virtual-thread scheduling gains.
- Test HTTP/2 stream reset, GOAWAY và reconnect khi có overload.

Không giả định chỉ vì đặt preferred HTTP/2 thì request đã thực sự dùng HTTP/2; negotiated protocol, TLS ALPN và proxy support cần kiểm tra.

### 8.4. DNS, TLS và keep-alive

Nếu mỗi request tạo TCP/TLS connection, handshake latency sẽ che mọi khác biệt giữa thread models. So warm keep-alive một cách tương đương; rồi mới chạy scenario connection churn riêng:

~~~text
warm keep-alive            -> steady-state concurrency
new TLS connection/request -> handshake + network overhead
DNS rotation               -> resolver/cache + connection lifecycle
idle timeout close         -> retry/new connection behavior
HTTP 429/503                -> backpressure/retry behavior
~~~

Không tắt TLS hostname verification, chấp nhận mọi certificate hoặc tắt security validation chỉ để benchmark đạt numbers đẹp. Môi trường loopback HTTP có thể dùng để đo behavior chức năng, còn performance gần production nên dùng network/TLS topology đại diện.

### 8.5. Connection acquisition wait là metric bắt buộc

Khi CPU thấp và p99 cao, hãy đo **pool pending-acquire wait**, HTTP request service time, upstream response time và executor/bulkhead queue. Có thể pool quá nhỏ. Nhưng tăng maxConnections không giúp nếu upstream không chịu được thêm load; phải đo error/429 rate cùng lúc.

### 8.6. Response body và pool reuse

JDK BodyHandlers.ofInputStream, RestClient response stream và WebClient DataBuffers đều phải được consume/release/close theo API semantics. Nếu code ném exception sau headers nhưng không release body, pool có thể cạn dù app sử dụng virtual threads/reactive. Trong benchmark, assert **sau một loạt 404/503/JSON malformed, request tiếp theo vẫn được phục vụ** trong deadline; không chỉ đo happy path.

### 8.7. Queue chính là một nơi lưu công việc chưa hoàn tất

Một hệ thống có thể có nhiều queues:

~~~text
Ingress waiting requests
  -> worker/executor queue
  -> bulkhead queue
  -> HTTP connection acquire queue
  -> proxy/upstream queue
  -> DB queue
~~~

Nếu mọi queue đều dài nhưng không có một **overall deadline**, người dùng có thể chờ lâu hơn SLA nhiều lần mà không biết đang đợi ở đâu. Mỗi request nên có budget và cancellation policy. Không đặt nhiều hàng chờ unbounded liên tiếp rồi tin rằng hệ thống “chịu tải tốt” vì không báo lỗi.

## 9. Thiết kế benchmark công bằng và có thể tái hiện

Một biểu đồ throughput không đủ để khẳng định công nghệ nào tốt hơn. Benchmark phải có **câu hỏi kiểm chứng, phép đo chính, kiểm soát biến nhiễu và điều kiện kết thúc**. Nếu chỉ chạy một lần trên máy cá nhân với connection pool mặc định, kết quả là quan sát thử nghiệm cục bộ, không phải kết luận phổ quát.

### 9.1. Bắt đầu từ giả thuyết cụ thể

Ví dụ ba giả thuyết:

1. Với **100% I/O-bound requests** và mức concurrency cao, virtual-thread blocking sẽ cần ít platform workers hơn fixed-thread blocking để giữ cùng throughput.
2. Reactive WebClient có thể có memory/thread characteristics tốt khi toàn pipeline thực sự non-blocking, nhưng có thêm operator/codec overhead ở tải rất thấp.
3. Khi upstream đã bão hòa hoặc rate limited, tăng concurrency vượt điểm phù hợp sẽ **không cải thiện successful throughput** mà chỉ tăng queue wait, error rate và p99.

Benchmark nên đo đủ để **bác bỏ hoặc ủng hộ** từng giả thuyết, không đặt mục tiêu chứng minh trước rằng một mô hình thắng.

### 9.2. Biến độc lập, biến kiểm soát và biến phụ thuộc

| Vai trò | Biến |
| --- | --- |
| **Biến độc lập chính** | Platform-thread blocking, virtual-thread blocking, reactive pipeline. |
| **Biến độc lập phụ** | Concurrency cap, server response delay, payload size, error rate, HTTP version. |
| **Biến kiểm soát** | CPU quota, JDK/Spring versions, TLS, client lifecycle, endpoint, JSON schema, auth, retries, network topology. |
| **Kết quả đo** | Successful RPS, failure rate, p50/p95/p99, CPU, allocation, heap, GC, thread count, queue/pool waits. |
| **Biến nhiễu** | DNS cache, JIT warmup, OS scheduling, noisy neighbors, connection churn, client/server saturation. |

Định nghĩa **một yếu tố thay đổi tại một thời điểm** cho micro-experiment đơn giản; với benchmark tổng thể có nhiều yếu tố, ghi rõ ma trận và tương tác. Ví dụ HTTP/2 có thể thay đổi bottleneck pool so với HTTP/1.1, nên phải gắn nhãn theo protocol.

### 9.3. Ma trận workloads đề xuất

| Scenario | Upstream latency | Response size | Injected failures | Mục tiêu |
| --- | --- | --- | --- | --- |
| **A — short I/O** | 20 ms | 1 KiB | 0% | Đo overhead khi network ngắn. |
| **B — medium I/O** | 100 ms | 1 KiB | 0% | Đo khả năng giữ 100–1000 in-flight. |
| **C — long I/O** | 300 ms | 1 KiB | 0% | Bộc lộ platform worker occupancy. |
| **D — decode heavy** | 50 ms | 64 KiB | 0% | Đo CPU/JSON allocations. |
| **E — availability errors** | 100 ms | 1 KiB | 3% 503, 2% timeout | Kiểm tra failed operations và cleanup. |
| **F — quota pressure** | 100 ms | 1 KiB | 429 khi vượt quota | Đánh giá rate limiter, không so RPS lỗi. |
| **G — cold/churn** | Biến thiên | 1 KiB | Đóng connection định kỳ | Đo TLS/connection overhead. |
| **H — CPU work** | 20 ms | 1 KiB | 0%; thêm transform CPU | Xác định CPU-bound crossover. |

Tất cả các con số trong bảng là **cấu hình thí nghiệm đề xuất**, không phải kết quả thu được. Với server delay, cần phân phối có variance: fixed delay giúp soi bottleneck cơ bản; latency distribution như 90% nhanh, 9% trung bình, 1% chậm giúp thấy tail và queueing.

### 9.4. Quét concurrency thay vì chọn một điểm

Ví dụ thử:

~~~text
maxInFlight = 10, 25, 50, 100, 200, 500, 1000
~~~

Với mỗi mức:

1. Warmup đủ để JIT, HTTP pool và JSON decoder ổn định.
2. Chạy steady-state đủ lâu để đo p99 có số mẫu hữu ích.
3. Ghi successful RPS, failed RPS, p95/p99 và queue/pool waits.
4. Ghi CPU, heap và GC đồng thời với throughput.
5. Lặp lại nhiều lượt để thấy variance.
6. Dừng tăng tải khi vượt SLO/error budget hoặc có dấu hiệu resource exhaustion.

Không chỉ báo **max RPS**; một cấu hình đạt RPS cao nhưng p99=8 giây và 20% 429 có thể tệ hơn cấu hình throughput thấp hơn một chút nhưng ổn định.

### 9.5. Có hai lớp benchmark khác nhau

**Client-in-isolation benchmark:** Một harness trực tiếp gọi InventoryBlockingFetcher hoặc InventoryReactiveFetcher tới controlled upstream. Cách này giúp soi scheduler/HTTP client/codec overhead nhưng không phản ánh toàn service.

**End-to-end service benchmark:** Load generator gửi HTTP requests tới application, application gọi upstream. Cách này bao gồm ingress server model (Servlet/WebFlux), serialization response, authentication filters, application context, telemetry và downstream path. Nếu so nền tảng Servlet worker vs WebFlux server, ghi rõ đây là **so sánh cả server architecture**, không còn chỉ outbound HTTP client.

Nên làm cả hai khi quyết định migration lớn, và tránh trộn kết quả thành một con số.

### 9.6. Warmup, measurement và repetition

Một quy trình tham khảo:

~~~text
Prepare isolated environment
  -> Verify server health and deterministic JSON
  -> Start JVM, load classes, warm client/connection pool
  -> Warmup at moderate load
  -> Measure steady state with fixed duration
  -> Record CPU/memory/GC/latency/RPS/errors
  -> Cool down/reset upstream state
  -> Repeat 3–5+ independent runs
  -> Report median + variation/confidence interval
~~~

Không có một thời lượng warmup universal. JIT/GC/network/caches có thể cần thời gian khác nhau; chọn theo biểu đồ warmup convergence, không chỉ đồng hồ. Nếu một lần đo 30 giây chỉ có vài nghìn samples, p99.9 có thể không đáng tin.

### 9.7. Ngẫu nhiên hóa thứ tự runs

Nếu luôn chạy platform trước, virtual thứ hai, reactive cuối, các yếu tố như host nhiệt độ, OS cache, upstream autoscaling hoặc JVM GC state có thể tác động theo thứ tự. Cân nhắc:

~~~text
Run 1: virtual -> reactive -> platform
Run 2: platform -> virtual -> reactive
Run 3: reactive -> platform -> virtual
~~~

Khởi động/teardown client, kết nối và workload state theo cùng quy tắc. Nếu reuse JVM để giảm cold-start noise, ghi rõ thứ tự và làm sạch state giữa variants; nếu start JVM mới cho mỗi run, ghi chi phí process startup riêng.

### 9.8. Không dùng JMH như công cụ đo HTTP end-to-end duy nhất

**JMH** phù hợp cho benchmark Java microoperations như JSON serialization, CPU transform hoặc allocation trong JVM khi thiết kế đúng. Nhưng đo network I/O, HTTP pool, concurrency và upstream rate limiting bằng một method JMH đơn lẻ dễ bị sai do sampling/warmup/infra bottlenecks. Dùng **load generator** (ví dụ k6/Gatling/JMeter hoặc một harness có kiểm chứng) để đo service end-to-end, đồng thời có thể dùng JMH cho các thành phần CPU riêng.

## 10. Closed-loop, open-loop và coordinated omission

### 10.1. Closed-loop load

Trong closed-loop:

~~~text
N clients:
  send request -> wait response -> send next request
~~~

Khi upstream chậm, clients tự gửi **ít requests hơn**. Vì vậy throughput giảm và latency có thể trông “ổn” hơn thực tế của một hệ thống nơi arrivals vẫn tiếp tục. Closed-loop hữu ích để xác định maximum completion throughput với N clients cố định, nhưng không mô phỏng áp lực arrivals độc lập với response time.

### 10.2. Open-loop load

Trong open-loop:

~~~text
Target arrivals:
  100 req/s -> 200 req/s -> 400 req/s ...
  independent of when previous requests finish
~~~

Đây là mô hình phù hợp hơn khi arrivals ngoài đời không tự chậm lại vì service phản hồi chậm. Cần **bounded generator queue** và ghi lại **offered load vs achieved load**; nếu generator không phát được đúng arrivals do bị nghẽn, kết quả phải chỉ rõ đó là lỗi load generator.

### 10.3. Coordinated omission là gì?

Giả sử bình thường server trả response trong 50 ms nhưng có một đợt stall 5 giây. Client closed-loop gửi request, chờ xong mới gửi tiếp; trong 5 giây đó nó **không gửi** các requests đáng lẽ sẽ đến nếu arrival rate vẫn duy trì. Biểu đồ percentile của requests thật sự được gửi có thể không ghi đủ tác động tới các arrivals bị bỏ lỡ.

Đó là **coordinated omission**: đo theo một lịch gửi bị phụ thuộc vào hệ thống dưới test có thể đánh giá thấp latency dưới tải thực. Dùng generator open-loop hoặc recorder biết **intended/scheduled start time** và áp phương pháp hiệu chỉnh latency phù hợp. Không chỉ báo con số percentiles từ closed-loop và mặc định chúng phản ánh mọi arrivals của production.

### 10.4. Tách thời gian chờ trước khi request được gửi

Một load generator có thể có:

~~~text
scheduled arrival at t=0
waited 120 ms in client admission queue
HTTP send began at t=120 ms
HTTP response completed at t=250 ms
~~~

Nếu timer bắt đầu ở **HTTP send**, báo **130 ms**; nhưng người dùng từ lúc arrival đã chờ **250 ms**. Cần đo:

\[
W_{\text{end-to-end}} =
W_{\text{admission queue}} +
W_{\text{pool acquire}} +
W_{\text{network/provider}} +
W_{\text{decode/processing}}
\]

Cấu trúc này minh họa các thành phần có thể chồng lắp tùy instrumentation; không cộng các timer con có overlap rồi nghĩ bằng total. Quan trọng nhất là **start timing từ logical arrival** nếu so SLA của caller.

### 10.5. Load generator cũng có giới hạn CPU và network

Nếu chính load generator đạt 100% CPU, không gửi được đúng target arrivals hoặc sử dụng cùng thread pool với client đang đo, kết quả có thể phản ánh generator saturation. Tách generator ra host/CPU quota khác, theo dõi generator CPU, socket errors, dropped scheduled requests và real achieved arrival rate.

### 10.6. Quét theo offered RPS và theo concurrency

Hai phép đo bổ sung:

- **Concurrency sweep:** giữ tối đa in-flight C, xem maximum completion throughput và latency theo C.
- **Offered-rate sweep:** gửi 50, 100, 200, 400, 800 arrivals/s độc lập để xem saturation/queue/failure và SLO.

Không vẽ hai bộ results trên cùng trục “RPS” mà bỏ qua load model. Trong báo cáo phải nêu closed-loop/open-loop, arrival schedule, request timeout, queue policy và số samples.

## 11. Thu thập metrics và telemetry đúng tầng

### 11.1. Các nhóm chỉ số tối thiểu

| Nhóm | Metrics | Câu hỏi |
| --- | --- | --- |
| **Business throughput** | Logical operations attempted/succeeded/failed per second. | Có thật sự hoàn thành nghiệp vụ không? |
| **Latency** | End-to-end p50/p95/p99, max, timeout rate. | Caller chờ bao lâu? |
| **Execution** | Platform workers active, virtual threads active, event-loop utilization. | Ai đang giữ execution capacity? |
| **Admission** | Rejected requests, queued count/age, bulkhead wait. | Có dồn backlog không? |
| **Network/pool** | Connections active/idle, pending acquires, HTTP/2 active streams. | Pool hay server là nút thắt? |
| **CPU** | Process CPU utilization, cores/quota, profiling flamegraph. | CPU đã bão hòa chưa? |
| **Memory/GC** | Heap used/committed, allocation rate, GC pause, object churn. | Có tạo quá nhiều objects/tasks không? |
| **Correctness** | JSON invalid, wrong status, mismatched DTO, response body too large. | Có mất dữ liệu/che lỗi không? |
| **Resilience** | 429/503, retries, circuit rejections, cancellations, timeouts. | Tải có đang tự nhân lên không? |

Tên metrics cụ thể phụ thuộc Micrometer, JFR, Spring/Netty và instrumentation của ứng dụng. Không khẳng định **JDK HttpClient** tự cung cấp chính xác cùng metrics như Reactor Netty connection pool.

### 11.2. Java Flight Recorder và JDK tools

**Java Flight Recorder (JFR)** giúp quan sát CPU, GC, allocation, lock contention, thread states và một số virtual thread events theo JDK. Có thể thu recording trong một khoảng load đại diện và kiểm tra:

- Platform threads runnable, waiting, parked.
- Virtual thread lifecycle/parking/pinning events nếu JDK phát và cấu hình ghi nhận.
- Heap allocation hot spots, Jackson decoding và HTTP client internals.
- GC pause và allocation rate.
- Synchronized/lock contention, blocking code chiếm carrier hoặc event loop.

**jcmd**, JVM thread dumps, Java Mission Control và profiler phù hợp giúp phân tích sâu hơn. Khi benchmark, đừng bật mọi loại logging/JFR stack tracing ở mức cực nặng nếu nó làm thay đổi tải; đo overhead của observability và chạy cả baseline với instrumentation tương đương.

### 11.3. Reactive event-loop diagnostics

Khi reactive p99 xấu bất thường:

1. Kiểm tra có **block(), Thread.sleep(), synchronized contention, JDBC, synchronous file I/O** chạy trong event loop không.
2. Đo event loop task execution duration và pending tasks.
3. Quan sát boundedElastic queue/active workers khi có blocking bridge.
4. Kiểm tra large JSON decoding/cpu transforms có chiếm event loop không.
5. Quan sát Netty pool acquire wait/active connections và DataBuffer memory.
6. Đo dropped/cancelled subscriptions, retryWhen attempts và backpressure demand.

BlockHound có thể hỗ trợ tìm một số blocking operations trong reactive threads trong môi trường phù hợp, nhưng compatibility phụ thuộc JVM/agent/library versions; đừng coi nó là bằng chứng hoàn chỉnh rằng không còn bất kỳ blocking nào.

### 11.4. Virtual-thread diagnostics

Nếu virtual-thread variant không scale:

1. Kiểm tra **JDK build** và runtime virtual-thread support.
2. Đo carrier utilization/pinning qua JFR hoặc diagnostics tương ứng.
3. Kiểm tra block trong native calls, synchronized (JDK cũ), locks và ThreadLocal overhead.
4. Kiểm tra HTTP pool acquisition queue và upstream quota.
5. Đếm active logical tasks, heap live objects và completed tasks/s.
6. Phân biệt task đang park chờ I/O với task tiêu CPU thực sự.

Không kết luận “virtual threads không hoạt động” chỉ vì platform thread count không đổi; giảm platform thread occupancy chính là một trong những mục tiêu của virtual threads khi chờ I/O.

### 11.5. Platform-thread diagnostics

Khi fixed platform pool bão hòa:

- Active thread count và executor queue length/queue age.
- Thread states: blocking HTTP read, pending pool acquire, waiting locks.
- Stack memory, CPU context switching, long GC pauses.
- RejectedExecution/timeout và admission policy.
- Số requests đang chờ upstream so với số worker threads có thể dùng.

Nếu queue wait chiếm phần lớn p99 nhưng upstream response time vẫn tốt, cần xem lại worker count/admission/load shedding; nếu upstream đang rate-limited, không giải quyết bằng thêm threads.

### 11.6. Metrics high-cardinality có thể làm benchmark sai

Không đưa SKU, raw URL query, user ID, request ID hoặc random generated correlation ID vào metric labels. Hàng nghìn unique series gây CPU/memory overhead và làm chính benchmark bị nhiễu. Dùng **operation name**, route template, HTTP status family, dependency name, execution model và failure category là các chiều thường có cardinality thấp.

## 12. Đọc kết quả: nguyên lý capacity quan trọng hơn nhãn công nghệ

### 12.1. Bảng tính toán lý tưởng, không phải benchmark thật

Giả sử mọi GET đều trả 200, thời gian chiếm một request slot trung bình W và không có rate limit/CPU/transport bottleneck khác. Khi giữ đồng thời tối đa C requests, tốc độ hoàn thành lý tưởng có thể ước lượng như sau:

| C — giới hạn in-flight | W — trung bình | C / W — phép tính minh họa |
| ---: | ---: | ---: |
| 50 | 0,1 giây | 500 GET/s |
| 100 | 0,1 giây | 1.000 GET/s |
| 100 | 0,5 giây | 200 GET/s |
| 300 | 0,3 giây | 1.000 GET/s |
| 500 | 0,5 giây | 1.000 GET/s |
| 1.000 | 0,1 giây | 10.000 GET/s |

**Đây là kết quả tính toán theo mô hình hàng chờ lý tưởng, không phải số liệu đo được.** Khi C và W giống nhau, cả ba kiến trúc chịu cùng một ràng buộc capacity cơ bản. Khác biệt là **chi phí để duy trì C operations**, cách điều phối CPU, memory, queue, timeout và các giới hạn connector thực tế.

Nếu upstream quota chỉ **600 GET/s**, thêm concurrency để đạt 1.000 GET/s trong bảng sẽ không tự tạo thêm 400 GET thành công/giây. Bạn có thể nhận 429 hoặc kéo latency tăng mạnh.

### 12.2. Dấu hiệu platform-thread saturation

~~~text
Active platform workers == pool size
Executor queue wait tăng theo offered load
CPU ứng dụng chưa bão hòa
HTTP upstream vẫn phản hồi nhanh khi thực sự gửi request
~~~

Đây là dấu hiệu khả dĩ pool threads đang giới hạn số GET in-flight. Có thể tăng pool size trong bounds, hoặc thử virtual threads/reactive. Nhưng nếu queue tăng vì HTTP pool acquire hoặc upstream quota, chỉ đổi executor có thể chuyển điểm nghẽn sang chỗ khác.

### 12.3. Dấu hiệu virtual-thread scaling tốt

~~~text
Logical in-flight requests tăng trong giới hạn cho phép
Platform carrier threads tăng ít hoặc ổn định
CPU không bị scheduler contention nghiêm trọng
Heap/GC và HTTP pool wait ở mức chấp nhận
Successful throughput tăng trước khi upstream bão hòa
~~~

Không phải mỗi virtual thread phải dùng 0 bytes; benchmark phải đo **heap, live tasks, pinned carrier events và memory per successful operation**. Một triệu virtual threads tồn tại có thể ngốn heap đáng kể dù số carrier platform threads nhỏ.

### 12.4. Dấu hiệu reactive pipeline khỏe

~~~text
Event loops không bị chặn bởi JDBC/sleep/CPU transform dài
Active subscriptions <= concurrency budget
Pool pending acquires và DataBuffer memory có bounds
Downstream demand được tôn trọng trong streaming scenario
Cancellation không còn phát request mới ngoài ý muốn
Successful throughput và tail latency đáp ứng SLA
~~~

Nếu p99 xấu nhưng event loop CPU cao và BlockHound/JFR thấy JDBC blocking, vấn đề không phải “reactive kém” mà do pipeline phá vỡ non-blocking assumption. Nếu Reactor Netty pool nhỏ hơn blocking JDK effective capacity, cần điều chỉnh pool trước khi so kết quả.

### 12.5. Dấu hiệu upstream đã bão hòa

~~~text
Offered RPS tăng nhưng successful RPS gần như không tăng
429/503/timeout tăng
Server-side queue wait / active threads / DB locks tăng
Client queue/pool wait tăng
End-to-end p99 xấu dần
~~~

Ở vùng này, mọi mô hình client đều cần **admission control, rate limiting, load shedding và timeouts**, không phải thêm vô hạn threads hoặc sockets.

### 12.6. Khi arrivals vượt capacity trong một khoảng dài

Ví dụ target load là 800 requests/s nhưng hệ thống chỉ hoàn tất bền vững 500 requests/s. Nếu không reject, không hạn chế queue và không giảm arrivals, backlog có thể tăng xấp xỉ **300 requests/giây** trong điều kiện đơn giản. Sau 10 giây có thể có gần **3.000 requests chưa hoàn tất tăng thêm**. Queue không miễn phí: nó tiêu memory và tạo latency; deadline sẽ khiến nhiều operations thất bại sau khi chờ lâu.

**Backpressure** có nghĩa hệ thống kiểm soát hoặc truyền tín hiệu nhu cầu; khi arrivals là từ clients bên ngoài không phối hợp, cần **reject/429/503** theo API semantics hoặc load shedding thay vì tin rằng một Flux tự làm clients gửi ít requests hơn.

### 12.7. Đánh đổi latency và resource cost

Một mô hình có thể đạt cùng throughput nhưng khác:

- CPU cycles per successful request.
- Allocated bytes per request.
- Live heap tại cùng in-flight concurrency.
- Number of OS threads/context switches.
- P99 tại offered load gần capacity.
- Error recovery tail và cancellation latency.
- Deployment complexity, debugging/operational burden.

**Không công bố “nhanh hơn 3 lần”** chỉ vì so RPS từ hai cấu hình có khác maxInFlight, HTTP/2, retries hoặc test harness. Báo con số cùng điều kiện và kèm uncertainty.

### 12.8. Khi nào p50 tốt nhưng p99 tệ?

Một vài nguyên nhân:

- HTTP pool có 20 connections nhưng 200 requests in-flight, tạo pending-acquire queue.
- Retry 503 có synchronized backoff cùng lúc, sinh burst.
- Một GC pause lớn hoặc large allocation spike khi JSON lớn.
- Reactor event loop bị blocking một lúc.
- Virtual-thread carrier bị pinning dài trên JDK cũ.
- Upstream có tail latency; fan-out kéo p99 logical operation lên.
- TLS renegotiation/connection churn hoặc DNS intermittent failures.

Đọc **latency breakdown + workload traces + JFR/server-side metrics** trước khi tối ưu thread count.

## 13. CPU-heavy work, streaming và phân bổ memory

### 13.1. Virtual/reactive không miễn phí cho JSON decoding

Jackson JSON parsing, TLS crypto, compression và business transformation đều cần CPU. Nếu mỗi response gồm 256 KiB JSON với nhiều fields, thay đổi execution model không làm byte[] parsing tốn ít instruction hơn một cách tự động. So sánh:

1. **HTTP wait time**.
2. **Body buffering**.
3. **JSON decoding CPU**.
4. **Business transform CPU**.
5. **Downstream persistence**.

Nếu application CPU-bound, tối ưu JSON schema/streaming/allocations, caching hợp lý hoặc tăng CPU capacity trước khi kỳ vọng concurrency model sẽ giải quyết.

### 13.2. Ước lượng memory khi buffer body

Nếu C requests cùng giữ một decoded response body trung bình B bytes, phần body buffers tối thiểu có thể gần:

\[
M_{\text{buffers}} \approx C \times B
\]

Ví dụ **1.000 in-flight × 256 KiB ≈ 250 MiB** chỉ tính một bản body mỗi request, chưa gồm Java objects, strings, decoder intermediate buffers, virtual thread stacks, Reactor operators hoặc GC overhead. Nếu thực tế có **nhiều copies** (compressed bytes, decompressed bytes, byte[], String, DTO), peak memory cao hơn.

**Đây là phép tính capacity sơ bộ**, không phải measured heap size. Cần đo live object graph, allocation rate và peak RSS trong runtime thật.

### 13.3. Không dùng collectList cho dataset không giới hạn

~~~java
// Có thể giữ toàn bộ dữ liệu trong memory:
return fetchPagesAsFlux()
        .collectList();
~~~

Reactive backpressure không cứu một pipeline cố ý giữ tất cả items trong list. Tương tự, blocking code tạo một ArrayList chứa mọi pages cũng có rủi ro OOM. Với dataset lớn, dùng **bounded batches, streaming aggregation, incremental writes** và tổng số records/bytes limits.

### 13.4. Streaming có thể là lợi thế kiến trúc riêng

Nếu API trả NDJSON hoặc stream có rất nhiều records, một pipeline Flux có thể:

~~~text
network chunks -> frame decoder -> records -> bounded transform
              -> bounded sink -> backpressure/cancellation
~~~

Blocking InputStream cũng có thể được xử lý streaming an toàn nếu lập trình resource management và bounded readers đúng. Điểm mạnh reactive là mô hình **nội tại về demand/cancellation/composition**, không phải độc quyền khả năng streaming. Với HTTP server không tôn trọng flow control ở tầng business, vẫn có thể cần TCP/HTTP2 flow control, buffers và timeout policy.

### 13.5. CPU-bound stage phải có scheduler/parallelism phù hợp

Trong Reactor, một transform tính toán lâu chạy trong map trên event loop sẽ chặn event loop. Có thể offload CPU work sang **Schedulers.parallel()** với concurrency/bounds hoặc tách CPU worker pipeline; tránh đặt mọi blocking I/O vào parallel scheduler. Với virtual threads, tasks CPU-bound cũng phải tranh carrier/CPU cores; đừng dùng virtual-thread count làm CPU worker count.

Một **CPU budget rõ ràng** giúp tránh p99 xấu do oversubscription. Nếu pipeline gồm network-heavy và CPU-heavy phases, tách limits/capacity cho từng phase và đo queue wait.

### 13.6. Byte limits, decompression và GC

Trên cả ba mô hình, cần:

- Giới hạn HTTP response size/decoded object sizes.
- Kiểm soát compression ratio và decompressed bytes.
- Không log raw response body trong hot path.
- Dùng mapper/codecs reuse, hạn chế tạo nhiều byte arrays/copies.
- Theo dõi GC pauses và allocation spikes khi tăng concurrency.
- Dọn response bodies khi downstream error/cancel.

Nếu performance gain đến từ việc **bỏ validation/body limits/TLS security**, đó là so sánh không công bằng và không nên triển khai.

## 14. Tình huống lỗi, retry và cancellation trong ba mô hình

### 14.1. Cùng HTTP 503, không nhất thiết cùng exception class

Trong JDK HttpClient synchronous, status 503 được trả dưới dạng HttpResponse; code ứng dụng quyết định ném application exception. Trong WebClient, retrieve() thường có default 4xx/5xx error mapping, còn exchangeToMono cho quyền xử lý trực tiếp. **Đừng benchmark số exception thrown/s chỉ bằng exception subclass**; map các variants về cùng taxonomy:

~~~text
UPSTREAM_HTTP_ERROR(503)
UPSTREAM_RATE_LIMITED(429)
UPSTREAM_TIMEOUT
UPSTREAM_DECODE_ERROR
UPSTREAM_TRANSPORT_ERROR
UPSTREAM_CANCELLED
~~~

Với mỗi logical operation, đếm **thành công, thất bại, retried attempts** nhất quán, không để một variant nuốt lỗi thành empty success.

### 14.2. Retry amplification có thể đảo ngược kết quả

Nếu một variant dùng mặc định 2 retries còn hai variants tắt retry, cùng 1.000 logical operations có thể sinh số network requests khác nhau. Một hệ thống có 10% 503 và retry có thể tiêu nhiều network capacity hơn, nâng RPS attempts nhưng không nhất thiết nâng **successful business RPS**.

Trong benchmark baseline, **tắt automatic application retries ở cả ba**. Ở scenario resiliency, bật một retry policy **giống nhau** theo method, provider code, idempotency và budget, đo:

- Logical attempts vs actual HTTP attempts.
- Retry count per operation.
- Backoff/Retry-After wait và timeout.
- Successful operations/s sau retry.
- Upstream 429/503 rate và tác động tới các requests khác.

### 14.3. Timeout có nhiều tầng

| Timeout | Khi nào xảy ra? | Điều phải đo |
| --- | --- | --- |
| **Admission/bulkhead wait** | Chờ được nhận vào work execution. | Time in queue, rejection. |
| **Pool acquire** | Chờ HTTP connection/stream slot. | Pending acquire wait. |
| **Connect/TLS** | Chưa có channel sẵn. | Connect failure/time. |
| **Response headers** | Server chậm trả status. | Time-to-first-byte. |
| **Body read** | Stream bị stall hoặc body rất lớn. | Full body time/cancellation. |
| **Overall logical operation** | Tổng các bước vượt SLA. | End-to-end deadline. |

Không so **JDK HttpRequest.timeout=3s** với **Reactive Mono.timeout=3s** rồi tự tin rằng chúng phủ chính xác cùng các giai đoạn; kiểm tra semantics theo body handler/connector và test slow headers/body riêng. Cần một **overall deadline do application quản lý** bao thời gian chờ trước khi HTTP request được gửi.

### 14.4. Caller cancellation

Trong blocking platform/virtual:

- Interruption/Future.cancel có thể truyền tín hiệu hủy tới task.
- HTTP library và body handler có semantics cancellation riêng; không suy hủy đồng nghĩa server không thực hiện operation.
- Nếu dùng Semaphore, phải release permit trong finally.
- Với virtual threads, không dùng Thread.stop hoặc ép kill carrier.

Trong reactive:

- Publisher cancellation có thể hủy in-flight HTTP operation và giải phóng connector resources.
- Không phát thêm requests trên cancelled chain nếu upstream source/retry logic đúng.
- Blocking worker được offload ra scheduler có thể cần cancellation/interrupt semantics riêng.

**Test phải quan sát kết quả thực**: ngắt khi server chậm, xác nhận task/publisher không hoàn thành như success, permits/pool resources không leak và không có retry sau cancel.

### 14.5. POST có side effect khác GET benchmark

Benchmark GET read-only không chứng minh POST payment an toàn. Một POST có thể được provider xử lý nhưng response bị mất; client nhận timeout và không biết side effect đã xảy ra hay chưa. Trước khi retry:

- Sử dụng **idempotency key** nếu provider hỗ trợ và ràng buộc đúng logical operation.
- Kiểm tra trạng thái qua query/reconciliation.
- Không đổi trạng thái **UNKNOWN** thành FAILED rồi gửi POST mới tùy tiện.
- Giữ same retry/backoff policy cho cả ba implementations khi đo production case.

### 14.6. Circuit breaker, bulkhead và rate limiter là kiến trúc chung

Blocking, virtual threads và reactive đều cần:

~~~text
Logical operation deadline
  -> admission / bulkhead
  -> rate limiter
  -> bounded retry / circuit breaker policy
  -> HTTP client
  -> response validation
  -> business result
~~~

Thứ tự decorators có thể thay đổi ngữ nghĩa retry/limiting, nhưng không nên cho một implementation **bypass rate limiter hoặc breaker** vì cú pháp dễ viết hơn. Một local bulkhead rejection không phải HTTP 503 từ provider; phân loại đúng để không tăng sai upstream error rate.

## 15. Kiểm thử ba cách triển khai với cùng server và cùng dữ liệu

Trước khi đo performance, cần **kiểm tra tính đúng đắn**: cả ba variants có trả kết quả nghiệp vụ như nhau khi nhận response hợp lệ không? Với status lỗi, body rỗng và JSON malformed, chúng có cùng **error classification ở application boundary** không? Một implementation trả dữ liệu sai nhưng “nhanh hơn” không có giá trị.

### 15.1. Dùng MockWebServer để kiểm tra cùng kết quả

Ví dụ JUnit 5 + MockWebServer 4.x, Jackson và WebClient:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.JdkClientHttpConnector;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;

class InventoryExecutionParityTest {
    @Test
    void sameHttpWorkloadProducesSameResults() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            final int n = 8;
            final int concurrency = 4;
            final String payload =
                    "{\"sku\":\"SKU-001\",\"availableUnits\":42}";

            for (int i = 0; i < n * 3; i++) {
                server.enqueue(new MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBody(payload));
            }

            URI uri = server.url("/v1/inventory/SKU-001").uri();
            List<URI> urls = Collections.nCopies(n, uri);
            HttpClient transport = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            InventoryBlockingFetcher blocking =
                    new InventoryBlockingFetcher(
                            transport, new ObjectMapper());

            InventoryBatchSummary platform;
            try (var executor =
                    Executors.newFixedThreadPool(concurrency)) {
                platform = InventoryBlockingBatch.run(
                        urls, executor, blocking::fetch, concurrency);
            }

            InventoryBatchSummary virtual;
            try (var executor =
                    Executors.newVirtualThreadPerTaskExecutor()) {
                virtual = InventoryBlockingBatch.run(
                        urls, executor, blocking::fetch, concurrency);
            }

            ExchangeStrategies limits = ExchangeStrategies.builder()
                    .codecs(c -> c.defaultCodecs()
                            .maxInMemorySize(32 * 1024))
                    .build();
            WebClient client = WebClient.builder()
                    .clientConnector(
                            new JdkClientHttpConnector(transport))
                    .exchangeStrategies(limits)
                    .build();
            InventoryReactiveBatch reactive =
                    new InventoryReactiveBatch(
                            new InventoryReactiveFetcher(client));
            InventoryBatchSummary reactiveResult =
                    reactive.run(urls, concurrency)
                            .block(Duration.ofSeconds(15));

            assertEquals(new InventoryBatchSummary(n, 42L * n),
                    platform);
            assertEquals(platform, virtual);
            assertEquals(platform, reactiveResult);
            assertEquals(n * 3, server.getRequestCount());

            RecordedRequest first = server.takeRequest(
                    2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertEquals("GET", first.getMethod());
            assertEquals("/v1/inventory/SKU-001", first.getPath());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Test này kiểm tra **kết quả và số HTTP requests**, không assert model nào nhanh hơn. Mỗi lượt xử lý **8 GET**, tổng số response đã enqueue là **24**, và các phases chạy nối tiếp để không tranh cùng queue. Dữ liệu giống nhau nên thứ tự response completion không ảnh hưởng tổng.

**Giới hạn:** Đây là loopback HTTP test và chỉ có happy path. Không chứng minh production TLS, HTTP/2 pool limits, p99 hoặc response-body deadline; những thứ đó cần tests/benchmark riêng. Trong dự án thật, classes/records ở các code snippets được đặt vào các source files/packages phù hợp và import đầy đủ. Các snippets của bài chưa phải một build đã được chạy.

### 15.2. Vì sao cùng kết quả không có nghĩa cùng performance?

JDK blocking fetcher tự đọc byte[] rồi gọi Jackson; WebClient dùng Spring codecs. Test parity khẳng định **nghĩa nghiệp vụ**, không xóa sự khác biệt allocation/call-stack. Để đo phần overhead riêng, thực hiện thêm JSON microbenchmark và async transport control theo mục tiêu, nhưng **không thay nghĩa response/validation** giữa các variants.

### 15.3. Test lỗi 503 cho từng variant

Một HTTP response:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"code":"WAREHOUSE_BUSY"}
~~~

Phải làm cả ba methods **không trả InventoryDto thành công**. Trong code minh họa:

- Blocking fetcher ném IllegalStateException mang actual status; khi chạy qua CompletionService, Future.get ném ExecutionException có cause tương ứng.
- Virtual-thread variant dùng **cùng fetcher**, nên cùng behavior khi truy cập Future.
- WebClient exchangeToMono trả Mono.error khi status khác 200; Reactor error signal có thể được wrap tại terminal boundary.

**Đừng assert exact exception subclass giống nhau trên ba frameworks.** Application adapter nên ánh xạ các nguồn này sang cùng **UPSTREAM_UNAVAILABLE(503)** và test taxonomy ở tầng ứng dụng. Với error-body malformed, giữ status 503 và diagnostic decode cause.

### 15.4. Test 200 body rỗng hoặc JSON không hợp lệ

~~~text
200 Content-Type application/json, body zero bytes
  -> UPSTREAM_RESPONSE_INVALID, không success.

200 Content-Type application/json, body '{"sku":'
  -> JSON decode error với actual status 200.

200 Content-Type text/html, body '<html>Login</html>'
  -> Unexpected media type; không InventoryDto.
~~~

JDK readNBytes + Jackson và WebClient codec có thể phát different library exceptions. Chỉ khi **mapping cùng taxonomy** mới báo kết quả parity hợp lệ. Không cho một variant mặc định empty data, vì kết quả “nhanh” đó đã bỏ qua công việc/lỗi cần xử lý.

### 15.5. HTTP test server để fault injection

MockWebServer hoặc WireMock có thể mô phỏng:

- Delay response headers/body.
- Connection reset/disconnect before headers hoặc giữa body.
- 429 Retry-After, 503 empty/malformed JSON.
- Redirect sang URI ngoài allowlist.
- Response lớn hơn maxInMemorySize/byte limit.
- HTTP/2 stream reset với environment hỗ trợ.

Không kết luận một fixture **setBodyDelay** đã chứng minh hard deadline cho JDK BodyHandlers.ofInputStream nếu test chỉ đo thời gian send trả headers; phải đo cả **body consumption**. Với socket reset, exception types phụ thuộc transport, nên assert taxonomy và cleanup thay vì string message.

### 15.6. Test không có leak khi lỗi liên tiếp

Một mô hình kiểm thử:

~~~text
First 50 calls:   HTTP 503, body present or empty
Next 50 calls:    HTTP 200, malformed JSON
Final 10 calls:   HTTP 200, valid JSON

Assertions:
  failures correctly classified
  final calls complete within deadline
  in-flight counters return to zero
  permits released even on exception/cancel
  no unbounded HTTP pool pending-acquire growth
~~~

Nếu connection pool cạn ở lượt cuối, đó có thể là body/resource lifecycle bug chung, không nhất thiết do blocking, virtual hay reactive “không scale”.

### 15.7. Kiểm thử giới hạn concurrency

Một fake server có thể dùng latch để **giữ các responses** cho tới khi test giải phóng. Theo dõi số active requests ở server; với maxInFlight=C, số application-initiated in-flight requests không nên vượt C. Chọn timeout test hữu hạn và cleanup trong finally để tránh deadlock. Với virtual threads, không test bằng cách đếm số carrier threads thay cho số logical HTTP requests.

### 15.8. Kiểm thử cancellation trước và sau headers

Nên có hai test khác nhau:

1. **Cancel trước HTTP response headers:** không có success value, task/publisher bị hủy và không tự retry.
2. **Cancel trong lúc đọc body:** stream/connection resources được release theo connector semantics; không decode partial body thành InventoryDto.

Đừng giả định cancel đồng nghĩa provider chưa nhận request. Test idempotency/reconciliation riêng nếu operation có side effect.

## 16. Benchmark một service thật: ingress và outbound là hai lựa chọn khác nhau

### 16.1. Một service Servlet có thể dùng virtual threads

Trong ứng dụng Servlet/Spring MVC, người dùng có thể gửi một request vào server, application xử lý blocking logic và gọi JDK HttpClient/RestClient. Dùng virtual threads cho **incoming request execution** có thể giảm số platform workers bị chiếm khi chờ I/O, nếu server/framework/JDK configuration hỗ trợ. Nhưng các giới hạn outbound HTTP pool, database và upstream quota vẫn giữ nguyên.

Việc đưa virtual-thread-per-task executor vào một batch harness không **tự động** chuyển toàn bộ servlet container sang virtual threads. Cần kiểm tra cấu hình server/Boot version và measurement tại ingress, không chỉ outbound code.

### 16.2. WebFlux server và WebClient

WebFlux dùng reactive request/response processing. Nếu handler trả Mono/Flux mà toàn pipeline non-blocking, event loops có thể xử lý nhiều connections. Nhưng nếu adapter gọi blocking HttpClient.send() hoặc JDBC trong map mà không isolate, event loop bị chặn và mất lợi ích reactive.

Do đó cần so **hai lớp riêng**:

~~~text
Ingress server execution: Servlet platform / Servlet virtual / WebFlux
Outbound HTTP client:     JDK sync / RestClient / WebClient async
Downstream persistence:   JDBC / reactive driver / queue
~~~

Một báo cáo “WebFlux nhanh hơn Spring MVC” có thể phản ánh tổng kiến trúc ingress+outbound+DB, không chứng minh chỉ riêng outbound WebClient nhanh hơn. Định rõ mục tiêu đo trước.

### 16.3. Fan-out hai upstreams là một scenario khác

Giả sử một request cần cả Inventory và Pricing:

~~~mermaid
flowchart TD
    A["GET /checkout-quote"] --> B["Application"]
    B --> C["Inventory GET"]
    B --> D["Pricing GET"]
    C --> E["Combine quote"]
    D --> E
    E --> F["Response to caller"]
~~~

Nếu cả hai GET độc lập, một implementation có thể **gọi song song**:

- Platform blocking: dùng hai tasks trong bounded executor hoặc async I/O.
- Virtual thread: tạo hai virtual-thread tasks với bounded admission.
- Reactive: Mono.zip hai Monos, cùng concurrency/error policy.

**Không** so virtual/reactive song song với platform blocking gọi Inventory rồi Pricing tuần tự và gán chênh lệch latency cho thread model. So cùng fan-out width và critical path.

### 16.4. Mono.zip không tự giải quyết quota và partial failures

~~~java
Mono<InventoryDto> inventory = inventoryFetcher.fetch(inventoryUri);
Mono<PriceDto> price = priceFetcher.fetch(priceUri);

return Mono.zip(inventory, price)
        .map(tuple -> quoteFrom(
                tuple.getT1(), tuple.getT2()));
~~~

**PriceDto, priceFetcher và quoteFrom** là application components giả định. Mono.zip subscription tới hai sources có thể chạy HTTP requests đồng thời, nhưng vẫn cần limits theo từng upstream. Khi một source error/empty, behavior của zip cần được xử lý theo business contract; không coi partial data là quote hợp lệ khi pricing thiếu.

### 16.5. Fan-out, deadline và tail latency

Nếu hai calls cùng mất trung bình 100 ms và thực sự chạy song song, logical operation gần **maximum latency của hai calls** cộng processing/queue, chứ không bằng tổng hai means. Tuy nhiên tail latency có thể xấu hơn một call đơn vì chỉ cần **một** dependency bị chậm là cả quote chậm. Đo p99 của **logical request** và từng dependency, không suy từ p50 riêng lẻ.

### 16.6. Synchronous endpoint kéo cả dataset là anti-pattern

Nếu UI có SLA 500 ms nhưng endpoint cần 200 GET pages tuần tự, dù dùng virtual/reactive, network round trips vẫn khiến deadline khó đạt. Cân nhắc server-side aggregation, cache/materialized view, background sync hoặc export job, thay vì dùng thêm threads làm giả hiệu năng. Concurrency model không thể bỏ qua dependency chain.

## 17. Quy trình benchmark end-to-end có thể tái hiện

### 17.1. Chuẩn hóa app endpoint cho cả ba deployments

Tạo ba deployments/cấu hình của cùng ứng dụng với một route:

~~~text
GET /bench/inventory/SKU-001

Deployment A: blocking platform-thread execution
Deployment B: blocking virtual-thread execution
Deployment C: WebClient reactive execution
~~~

Tất cả trả **cùng application response**, headers, status mapping và JSON schema. Không dùng ba URL với business logic khác nhau. Đảm bảo:

- Các phiên bản code có cùng DTO/validation và outbound API contract.
- Mỗi deployment cùng CPU/memory limits và tương đương số replicas.
- Không có cache một nhánh bật, nhánh khác tắt.
- Retry, timeouts, authentication, pool và rate limits được ghi rõ.
- Nếu ingress server model khác nhau, nhãn kết luận là **end-to-end stack**, không riêng outbound client.

### 17.2. Ví dụ k6 constant-arrival-rate

Khi dùng k6 cho service-level measurement, một kịch bản arrival-rate đơn giản:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    inventory: {
      executor: 'constant-arrival-rate',
      rate: 200,
      timeUnit: '1s',
      duration: '2m',
      preAllocatedVUs: 200,
      maxVUs: 1000,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
  },
};

export default function () {
  const base = __ENV.BASE_URL;
  if (!base) {
    throw new Error('BASE_URL is required');
  }
  const response = http.get(
    base + '/bench/inventory/SKU-001',
    { timeout: '5s' }
  );
  check(response, {
    'inventory HTTP 200': (r) => r.status === 200,
  });
}
~~~

Đây là **mẫu kịch bản tham khảo**, chưa phải kết quả đã chạy. Tham số rate, VUs và thresholds phải điều chỉnh theo SLA/tài nguyên thực. **http_req_duration** là metric HTTP của generator; thời gian chờ trước outbound send trong application thuộc endpoint response time. Nếu arrivals bị **dropped_iterations** do thiếu k6 VUs thì offered load thực tế không đạt kế hoạch. Ghi actual RPS, dropped iterations và generator CPU.

Không chạy cùng một instance k6 ở bên trong ứng dụng đang đo. Các thresholds ở đây chỉ mang tính minh họa; khi lỗi 429/503 là tình huống cố ý của stress test, cần phân biệt failure scenario với SLA của happy-path measurement.

### 17.3. Test từng tải thay vì một con số

Ví dụ:

~~~text
Step A: 50 offered requests/second
Step B: 100 offered requests/second
Step C: 200 offered requests/second
Step D: 400 offered requests/second
Step E: 800 offered requests/second
~~~

Đây là **lịch thí nghiệm đề xuất**. Đối với mỗi step, chạy warmup/steady-state, đo p95/p99/failure ratio và xác nhận upstream không bão hòa ngoài ý muốn. Nếu offered load nhắm 800 nhưng generator chỉ đạt 500, phải báo **actual arrivals** chứ không ghi 800 vào bảng thành tích.

### 17.4. Tạo server response time có phân phối

Một controlled upstream có thể phát:

~~~text
90% requests: server delay 50 ms
 9% requests: server delay 200 ms
 1% requests: server delay 1500 ms
~~~

Phân phối giả định này giúp thấy tail latency của executor/pool queue. Dùng seed ngẫu nhiên cố định hoặc deterministic sequence để các variants gặp **tương đương độ khó**, tránh một biến thể ngẫu nhiên gặp nhiều slow requests hơn. Với open-loop, bảo đảm controlled upstream có capacity đủ hoặc cố ý giới hạn và ghi rõ.

### 17.5. Một mẫu bảng báo cáo kết quả

| Trường bắt buộc | Platform | Virtual | Reactive |
| --- | --- | --- | --- |
| JDK build / framework | Điền sau đo | Điền sau đo | Điền sau đo |
| Transport / HTTP version | JDK HTTP / xác nhận | JDK HTTP / xác nhận | JDK connector hoặc Netty / xác nhận |
| CPU / heap / replicas | Điền sau đo | Điền sau đo | Điền sau đo |
| Offered RPS / achieved RPS | Điền sau đo | Điền sau đo | Điền sau đo |
| Successful RPS | Điền sau đo | Điền sau đo | Điền sau đo |
| Error/timeout ratio | Điền sau đo | Điền sau đo | Điền sau đo |
| End-to-end p50/p95/p99 | Điền sau đo | Điền sau đo | Điền sau đo |
| Admission + pool wait p95 | Điền sau đo | Điền sau đo | Điền sau đo |
| CPU used and CPU quota | Điền sau đo | Điền sau đo | Điền sau đo |
| Heap / RSS / allocated bytes per op | Điền sau đo | Điền sau đo | Điền sau đo |
| GC pauses | Điền sau đo | Điền sau đo | Điền sau đo |
| Active platform/virtual/event-loop threads | Điền sau đo | Điền sau đo | Điền sau đo |
| Connection pool / HTTP2 active streams | Điền sau đo | Điền sau đo | Điền sau đo |
| Retries / cancellations / 429s | Điền sau đo | Điền sau đo | Điền sau đo |

**Các ô “Điền sau đo” là template, không phải số liệu thực nghiệm.** Không thay bằng kết quả tưởng tượng. Một bảng so sánh thiếu offered load, CPU quota hoặc HTTP connector có thể đánh lừa người đọc dù các con số RPS chính xác.

### 17.6. Tính uncertainty và kiểm tra consistency

- Ghi số samples, duration và số independent runs.
- Báo **median qua runs** và độ phân tán hoặc confidence intervals khi có cơ sở thống kê.
- Không lấy một lần p99 đẹp nhất làm kết quả chính.
- Quan sát time series: steady-state hay memory/queue vẫn tăng?
- Nếu kết quả khác nhiều giữa runs, điều tra shared infrastructure/noisy neighbors.
- Lưu version JDK, Spring, Reactor, JVM flags, OS, kernel, CPU limits và server build.

Một service có throughput tốt trong 30 giây nhưng queue/heap tăng liên tục trong 10 phút có thể **chưa ổn định**, không được coi là đã vượt stress test.

### 17.7. Benchmark phải có stop conditions

Ví dụ:

~~~text
Stop increasing load if any:
  5xx/timeout ratio > configured error budget
  p99 > SLA threshold for sustained interval
  CPU or memory exceeds guardrail
  HTTP queue increases without recovery
  upstream protection/rate quota triggers excessive 429
  open-loop generator drops too many scheduled arrivals
~~~

Những ngưỡng cụ thể phải lấy từ SLO và hạ tầng thật; không dùng một ngưỡng chung cho mọi dự án. Mục tiêu là tìm **sustainable capacity**, không cố tạo số RPS cao nhất bất chấp lỗi dữ liệu.

### 17.8. Đọc flamegraph và metrics theo tầng

Nếu flamegraph cho thấy Jackson parsing chiếm 55% CPU, thay thread model có thể ít tác dụng cho throughput tối đa. Nếu platform workers chủ yếu park trong HTTP read nhưng CPU thấp, virtual threads hoặc reactive có thể giúp concurrency efficiency. Nếu cả ba bị pool pending acquire 500 ms, ưu tiên điều chỉnh connection/admission constraints. Nếu server-side DB queue chiếm phần lớn time, cần kiểm tra upstream trước khi tuning client.

## 18. Quyết định kiến trúc theo bối cảnh thực tế

### 18.1. Bảng hướng dẫn lựa chọn

| Bối cảnh | Hướng đánh giá ưu tiên | Lý do |
| --- | --- | --- |
| Java app hiện có dùng RestClient/JDBC blocking, concurrency vừa | **Giữ platform threads** nếu đã đạt SLO | Ít phức tạp, có thể đủ. |
| Blocking service nhiều outbound calls chờ I/O, muốn giữ code tuần tự | **Virtual threads trên JDK phù hợp** | Giảm platform-thread occupancy, migration ít hơn. |
| Reactive WebFlux app với reactive database và streaming | **WebClient + reactive pipeline** | Non-blocking end-to-end, backpressure/cancellation. |
| API response lớn/streaming | **Đo streaming và memory bounds của cả ba** | Không chọn chỉ theo thread model. |
| CPU-bound transform/serialization là bottleneck | **CPU/algorithm/allocations trước** | Không có thread model nào tạo thêm cores. |
| Provider quota/capacity thấp | **Rate limiter/bulkhead và caching phù hợp trước** | Threads/subscriptions không tăng provider quota. |
| Nhiều 429/503 do retry storm | **Retry/admission policy trước** | Concurrency cao có thể làm sự cố nặng hơn. |
| Nhiều thư viện blocking không có reactive driver | **Virtual threads hoặc isolated blocking workers** | Tránh chặn event loop bằng legacy I/O. |
| Team đã vận hành Reactor tốt, cần composition phức tạp | **Reactive có lợi về tổ chức dataflow** | Khai thác Mono/Flux thay vì ép blocking semantics. |
| JDK/runtime cũ chưa hỗ trợ virtual threads ổn định | **Platform/reactive phù hợp compatibility** | Không chọn virtual khi runtime không đáp ứng. |

Không có hàng “reactive luôn nhất” hoặc “virtual threads luôn nhất”. Cần benchmark trên **cùng SLA, same downstream semantics và cùng failure policy**.

### 18.2. Decision tree thực dụng

~~~mermaid
flowchart TD
    A["Cần tăng throughput hoặc giảm p99 HTTP client?"] --> B{"Bottleneck thực sự?"}
    B -->|"CPU / JSON / DB"| C["Tối ưu CPU, schema, DB, allocations"]
    B -->|"Upstream quota / network"| D["Rate limit, caching, batching, upstream capacity"]
    B -->|"Threads/queue chờ I/O"| E{"Application reactive end-to-end?"}
    E -->|Có| F["Đo WebClient non-blocking với bounded concurrency"]
    E -->|Không| G{"Có Java 21+ và thư viện tương thích?"}
    G -->|Có| H["Đo virtual-thread-per-task với admission limit"]
    G -->|Không| I["Tuning fixed platform pool và resource budgets"]
    C --> J["Benchmark lại: RPS, p99, CPU, errors"]
    D --> J
    F --> J
    H --> J
    I --> J
~~~

Đây là luồng lựa chọn **để thử nghiệm**, không phải quyết định dựa vào slogan. Sau mỗi thay đổi, benchmark lại cả functional correctness, load behavior và production fault scenarios.

### 18.3. Không migration chỉ để giảm số threads

Giảm 1.000 platform threads xuống 30 carrier/event-loop threads có thể hữu ích, nhưng nếu successful RPS không tăng, p99 không giảm và heap/operation costs tăng, business benefit chưa chắc đủ cho migration. Thước đo nên có **latency, capacity, resource cost, reliability và engineering complexity**.

### 18.4. Điều kiện cần để migration an toàn

1. Có baseline metrics và reproducible benchmark.
2. Có contract/parity tests cho success/HTTP errors/empty/invalid JSON.
3. Có limits cho in-flight requests, connection pool, quota, retry và body.
4. Có cancellation/timeout/cleanup tests.
5. Có monitoring về pool, event loop hoặc virtual threads/pinning.
6. Có canary rollout/rollback và production SLO guardrails.
7. Có runbook khi upstream 429/503 hoặc latency tăng.

Không chuyển toàn service sang reactive chỉ vì một endpoint nhiều I/O trong khi các thư viện còn lại đều blocking mà chưa đánh giá isolation cost. Ngược lại, không dùng virtual threads như cách né vấn đề **unbounded queue** mà không đặt admission control.

## 19. Anti-patterns khi so sánh blocking, virtual thread và reactive

| Anti-pattern | Kết luận sai/rủi ro | Cách sửa |
| --- | --- | --- |
| **Chỉ đo RPS cao nhất.** | Che p99, 429/503 và memory leak. | Báo successful RPS, p99, error ratio và resources. |
| **So 100 platform workers với 10.000 virtual requests.** | Thay đổi concurrency cùng lúc. | So cùng maxInFlight trước rồi quét C riêng. |
| **Platform gọi hai HTTP API tuần tự, reactive gọi song song.** | Đo fan-out, không đo thread model. | Cùng số calls và concurrency semantics. |
| **Blocking dùng JDK HTTP/1.1, reactive dùng Netty HTTP/2.** | HTTP stack/protocol là biến nhiễu lớn. | Benchmark JDK connector control và separate Netty axis. |
| **Mỗi blocking request tạo HttpClient mới.** | Connection churn/TLS chiếm measurements. | Reuse shared configured client. |
| **Một variant bật retry, variant khác tắt.** | Request amplification làm RPS không so được. | Same retry policy và đếm HTTP attempts. |
| **Một variant bỏ JSON validation.** | Nhanh vì bỏ công việc cần làm. | Cùng DTO/schema/semantic checks. |
| **Một variant cache kết quả.** | Bỏ downstream work nên nhanh giả. | Cache policy đồng nhất hoặc scenario riêng. |
| **Chạy benchmark một lần ở localhost.** | Kết quả phụ thuộc OS/scheduling/noisy neighbors. | Repeats, isolated environment, report limitations. |
| **Dùng k6 trên cùng máy đã hết CPU.** | Đo load-generator bottleneck. | Separate generator host/quota, monitor dropped iterations. |
| **Closed-loop latency được coi như open-loop SLO.** | Coordinated omission che stalls. | Offered-rate tests và scheduled-arrival timing. |
| **Đo timer từ lúc HTTP send, bỏ queue wait.** | Undercount end-to-end latency. | Measure từ logical arrival và breakdown. |
| **Tăng threads mà không đo HTTP pool.** | Pool acquire queue vẫn bottleneck. | Pool metrics và upstream saturation. |
| **maxConnections=50 nghĩa tối đa 50 requests với HTTP/2.** | Bỏ qua multiplexed streams. | Đo active streams và server limits. |
| **Tạo triệu virtual threads không giới hạn.** | Heap/in-flight/quota overload. | Bounded admission trước submission. |
| **Semaphore permit thay thế admission queue limit.** | Tasks vẫn được tạo vô hạn rồi chờ permit. | Bounded producer/submit + finite permit wait. |
| **Virtual threads được coi là miễn phí.** | Heap/GC/thread-local overhead tăng. | Measure live tasks, carrier occupancy và memory. |
| **Virtual threads tự làm CPU code nhanh hơn.** | CPU cores vẫn giới hạn. | Profile CPU, optimize transform/allocations. |
| **Không kiểm tra virtual-thread pinning/JDK build.** | Carrier bị giữ làm scale kém. | JFR + runtime-version-aware diagnosis. |
| **Đổi mọi synchronized thành lock khác theo mẹo chung.** | Complexity tăng mà không sửa bottleneck. | Kiểm tra JDK 21 vs 24 và profile thật. |
| **WebClient gọi block() trong event loop.** | Event-loop starvation và p99 tăng. | Trả Mono/Flux hoặc isolate blocking. |
| **Reactive pipeline gọi JDBC blocking trong map.** | Event-loop threads bị chặn. | Reactive driver hoặc bounded offloading. |
| **flatMap không concurrency limit.** | HTTP calls quá quota/pool. | flatMap(..., C) và bulkhead/rate limiter. |
| **collectList dữ liệu không giới hạn.** | OOM dù HTTP path reactive. | Streaming/bounded aggregation. |
| **BodyHandlers.ofString cho payload lớn bất kỳ.** | Heap pressure/GC. | Bounded body stream/codec limits. |
| **Bỏ close/release body khi nhận 503.** | Pool connection leak, tail tăng. | try-with-resources/releaseBody. |
| **Chỉ nhìn CPU thấp để kết luận đủ capacity.** | Có thể nghẽn threads/pool/queue/upstream. | Latency breakdown, queue, concurrency, quota. |
| **Chỉ nhìn platform thread count giảm là thành công.** | Throughput/latency/cost có thể không đổi. | SLO + resource cost per successful op. |
| **Dùng một timeout đại diện mọi giai đoạn.** | Body/pool/admission có thể treo. | End-to-end deadline + per-stage timeouts. |
| **Tăng virtual threads khi upstream đã 429.** | Provider overload nặng hơn. | Rate limiter, retry budget, quota coordinator. |
| **Khi một task lỗi, batch dừng nhưng vẫn tính toàn bộ N là success.** | Throughput/latency sai mẫu. | Theo dõi attempted/completed/failed/cancelled. |
| **Không tính offered arrivals bị drop.** | Target RPS cao hơn actual workload. | Ghi dropped iterations/rejections. |
| **Chạy hai variants đồng thời trên một HTTP pool.** | Resource contention và số liệu sai. | Isolation, sequential independent runs. |
| **So metrics khi JDK versions khác nhau mà không ghi.** | Scheduler/GC/pinning/HTTP khác. | Pin version và thử version matrix riêng. |
| **Gộp ingress server và outbound client thành một kết luận.** | Không biết bottleneck thuộc đâu. | Phân biệt client-isolation và end-to-end stack. |
| **Dùng GET benchmark để bảo đảm POST payment retry an toàn.** | Duplicate side effects. | Idempotency/reconciliation tests riêng. |
| **Virtual time được dùng để giả lập TCP socket.** | Test timing không đúng thực tế. | Virtual time cho scheduler, real socket faults riêng. |

### 19.1. Dấu hiệu một kết luận benchmark chưa đủ cơ sở

Cảnh báo nếu báo cáo viết “mô hình X nhanh hơn 5 lần” nhưng không có:

- JDK/Spring/HTTP connector và HTTP version.
- Offered vs successful requests per second.
- Concurrency/admission/pool limits.
- Latency percentile và error/timeout rate.
- CPU/heap/GC/thread metrics.
- Load generator model (open-loop/closed-loop).
- Warmup, duration, repetitions và variance.
- Response size, JSON validation, TLS, auth, retry policies.

Nếu thiếu các thông tin này, chỉ có thể nói **một cấu hình trong một thử nghiệm cụ thể đạt kết quả như vậy**, chưa đủ khái quát.

### 19.2. Phân tích khi throughput tăng nhưng p99 xấu đi

1. Tăng maxInFlight có làm pool-acquire queue dài hơn không?
2. Upstream đã đạt quota hoặc DB/threads capacity chưa?
3. CPU/GC có đạt saturation threshold không?
4. Virtual threads có carrier pinning/lock contention không?
5. Reactive event loop có blocking work hoặc codec CPU spikes không?
6. Retry traffic có tăng và chiếm capacity của successful requests không?
7. Có response body leak khi lỗi/timeout/cancel không?
8. Benchmark có tính thời gian chờ trước HTTP send không?

**Chỉ tăng C thêm nữa** hiếm khi giải quyết đúng vấn đề nếu hệ thống đã ở gần saturation.

### 19.3. Phân tích khi reactive chậm hơn blocking

Không vội kết luận reactive luôn chậm hơn. Kiểm tra:

- Workload quá nhỏ và concurrency thấp, chủ yếu đo operator/codec overhead?
- Blocking dùng JDK HttpClient với pool warm, reactive dùng connector/protocol khác?
- Có block() trên event loop hoặc blocking calls trong reactive map không?
- Reactive maxInMemorySize/body limits có thấp hơn khiến failures tăng?
- Reactor Netty connection provider có queue/pendingAcquire nhỏ hơn không?
- Subscriber context/metrics/logging có extra work không?
- Có so cùng authentication/TLS/JSON validation không?

Ngược lại, nếu blocking chậm hơn, kiểm tra executor size/queue trước khi quy ngay cho platform threads.

### 19.4. Phân tích khi virtual-thread memory tăng

Virtual threads không giữ mỗi OS stack riêng nhưng task objects, continuations, captured closures, request/response DTOs, ThreadLocal values và HTTP bodies vẫn chiếm heap. Kiểm tra:

- Có submit unlimited tasks trước semaphore không?
- Có giữ references tới Future/completed results trong List không?
- ThreadLocal/context có giữ large objects theo từng request không?
- Body buffers/JSON objects/HTTP responses được giải phóng khi xong không?
- Retry queue/timeout tasks/cancellation có tích tụ không?

Giải pháp thường là **bounded admission, processing và memory lifecycle**, không phải giới hạn virtual threads bằng một fake virtual-thread pool.

## 20. Checklist triển khai, bài tập và câu hỏi tự kiểm tra

### 20.1. Checklist tổ chức thí nghiệm

1. **Chọn một operation GET cụ thể**, cùng request URI/path/headers và response schema.
2. **Giữ method/idempotency giống nhau**, không trộn GET và POST khi baseline.
3. **Giữ success payload/body size giống nhau** giữa variants.
4. **Kiểm tra status/Content-Type/body/DTO validation** trong cả ba.
5. **Không có cache hoặc retry riêng cho một implementation**.
6. **Dùng JDK HttpClient singleton** cho blocking platform và virtual-thread comparison.
7. **Giới hạn outstanding tasks** bằng sliding window hoặc admission semaphore + bounded producer.
8. **Dùng virtual-thread-per-task trên Java 21+**, không giả lập virtual thread bằng platform pool.
9. **Reactive flatMap concurrency có bound**, không biến toàn bộ input thành unlimited HTTP calls.
10. **Có WebClient + JdkClientHttpConnector control** nếu muốn giảm transport biến nhiễu.
11. **Có nhánh Reactor Netty riêng** và ghi cấu hình pool, codec limits, protocol.
12. **Chốt HTTP/1.1 hoặc HTTP/2 negotiated protocol** trong từng phép đo.
13. **Chốt CPU quota, heap, JVM flags, GC và replicas**.
14. **Warmup/JIT/pool readiness trước steady-state measurement**.
15. **Phân biệt cold-start và long-lived client measurements**.
16. **Test concurrency sweep và offered-arrival-rate sweep**.
17. **Tránh coordinated omission**, ghi scheduled vs actual arrivals.
18. **Đo end-to-end latency từ logical arrival**, không chỉ HTTP send.
19. **Báo successful RPS, error ratio, p95/p99, timeouts và cancellations**.
20. **Đo executor/bulkhead/pool queue wait**, không chỉ thread count.
21. **Đo CPU, RSS/heap, allocation rate và GC**.
22. **Theo dõi platform workers, virtual threads/carrier pinning và reactive event loops**.
23. **Theo dõi upstream quota, 429, 503 và retry attempts**.
24. **Giữ body size/JSON decode limits và TLS/auth security** ngang nhau.
25. **Kiểm thử cancellation, slow headers/body, malformed JSON và connection reset**.
26. **Bảo đảm response stream/connection/DataBuffer cleanup** trong các failure paths.
27. **Kiểm thử POST/idempotency riêng**, không lấy GET benchmark làm bảo chứng.
28. **Chạy nhiều independent runs**, ghi uncertainty và môi trường.
29. **Ghi kết quả là observation, không phải guarantee** cho workload khác.
30. **Chọn mô hình theo SLA, resource cost và vận hành**, không theo nhãn công nghệ.

### 20.2. Checklist trước khi đưa cấu hình vào production

1. Biết **maximum accepted in-flight logical operations** trên mỗi instance.
2. Biết upstream **per-tenant/API-key quota** và replicas multiplier.
3. Có **bounded queue**, rejection/load-shedding policy và overload response.
4. Có **pool acquire, connect, response/body và overall deadlines**.
5. Có **rate limiter, retry budget, circuit breaker/bulkhead** theo operation.
6. Có **idempotency/reconciliation** cho side-effecting requests.
7. Có **cancellation và cleanup** được kiểm thử bằng network faults.
8. Có SLO dashboard cho **successful RPS, p99, error ratio, queue wait và memory**.
9. Có alerts cho **429/503, pool saturation, pinned carriers/event-loop blocking** theo runtime.
10. Có canary rollout, rollback và runbook khi performance regress.

### 20.3. Bài tập A — hai blocking executors, một fetcher

Chạy InventoryBlockingBatch với cùng list 100 URI và maxInFlight 10, 50, 100. Mỗi lượt:

- Platform executor **newFixedThreadPool(C)**.
- Virtual executor **newVirtualThreadPerTaskExecutor()**.
- Cùng InventoryBlockingFetcher/JDK HttpClient và JSON schema.
- So summary result, attempted calls và failure rate.

Không đo thời gian bằng một run đơn lẻ để công bố kết luận; benchmark lặp lại sau warmup và ghi CPU/heap.

### 20.4. Bài tập B — reactive và HTTP connector

Dùng cùng list 100 URIs và concurrency cap; chạy:

1. WebClient + JdkClientHttpConnector.
2. WebClient + Reactor Netty connector.

Kiểm tra response parity. Đo pool acquires, negotiated HTTP version, allocation và p99. Thử chèn một blocking JDBC call trong reactive map để thấy tác động lên event-loop latency (**chỉ trong sandbox test**, không chạy trên production).

### 20.5. Bài tập C — open-loop overload

Controlled upstream có service capacity hữu hạn; generator tăng offered rate qua saturation point. Ghi:

~~~text
offered arrivals/s
completed success/s
429/503/timeouts/s
admission and pool queue wait
p95/p99 end-to-end
CPU/heap/GC
~~~

Sau đó đặt bounded bulkhead/queue và so tỷ lệ rejection sớm với tail latency. Mục tiêu là xác định **sustainable throughput**, không đạt số attempted RPS cao nhất.

### 20.6. Bài tập D — retry storm

Controlled upstream trả 503 cho 20% requests. So:

- Không retry.
- Retry tối đa hai lần với backoff/jitter và overall deadline.
- Retry cùng quota/rate limiter áp trước mỗi attempt.

Đo **logical successful RPS** và **HTTP attempts/s**, p99 và upstream error rate. Quan sát việc retry có thể làm hệ thống xấu đi khi upstream đang quá tải.

### 20.7. Bài tập E — pinning và event-loop blocking

Trên Java 21, tạo một workload virtual-thread có đoạn synchronized blocking được kiểm soát trong test sandbox; đo carrier pinning bằng JFR. Lặp lại trên JDK có JEP 491 và so theo phiên bản. Trên WebClient, tạo blocking transform trong event loop test để quan sát p99 tăng; sau đó isolate blocking trên bounded scheduler/worker pool. Đừng dùng kết quả một ví dụ cố tình lỗi để kết luận công nghệ nói chung kém.

### 20.8. Câu hỏi tự kiểm tra

1. Blocking, virtual threads và reactive nằm trên cùng một trục phân loại hay không?
2. Vì sao virtual threads có thể giảm platform worker occupancy nhưng không giảm upstream network latency?
3. Little's Law giúp ước lượng số in-flight operations ra sao?
4. 500 requests/s với W=0,2 giây cần khoảng bao nhiêu operations đồng thời?
5. Tại sao C=100 và W=0,5 giây cho ceiling xấp xỉ 200 req/s dù dùng reactive?
6. Concurrency khác CPU parallelism như thế nào?
7. Khi nào p99 quan trọng hơn mean?
8. Vì sao **newFixedThreadPool** mặc định có nguy cơ unbounded queue?
9. Tại sao virtual-thread-per-task vẫn cần bounded submission?
10. Semaphore với một triệu virtual threads đang chờ có thật sự giới hạn memory không?
11. Carrier thread và virtual thread khác nhau thế nào?
12. Java 21 và JDK 24 khác nhau ở khía cạnh synchronized pinning nào?
13. Vì sao không nên tạo một HttpClient mới cho mỗi GET?
14. HTTP/2 multiplexing ảnh hưởng ý nghĩa maxConnections như thế nào?
15. JdkClientHttpConnector giúp phép so sánh reactive và blocking như thế nào?
16. Dùng WebClient+Netty khác JDK blocking tại những biến nào ngoài execution model?
17. Reactor flatMap concurrency limit có tự giới hạn upstream external arrival rate không?
18. Vì sao gọi block() hoặc JDBC blocking trên Netty event loop có thể phá p99?
19. Tại sao reactive backpressure không bảo đảm external HTTP callers tự giảm gửi requests?
20. Closed-loop và open-loop tạo offered load khác nhau thế nào?
21. Coordinated omission có thể làm latency percentiles bị đánh giá sai ra sao?
22. Vì sao phải đo queue wait từ logical arrival thay vì chỉ khi HTTP send?
23. JMH phù hợp đo JSON parser hay toàn bộ end-to-end HTTP load hơn?
24. Một HTTP 503 có JSON lỗi hợp lệ có được tính là successful business request không?
25. Retry có thể tăng HTTP attempt RPS nhưng giảm successful RPS vì sao?
26. Vì sao response body limits/TLS validation phải giữ trong mọi variant?
27. Cách kiểm tra pool/resource leak sau error và cancellation là gì?
28. Với CPU-bound JSON transform, thêm virtual threads có tạo thêm CPU cores không?
29. Nếu offered RPS cao hơn achieved RPS, cần xem metrics nào của generator?
30. Trong báo cáo migration, vì sao phải ghi JDK version, HTTP version và error budgets?

**Kết luận:** Với cùng một GET tới provider, cả blocking platform-thread, blocking virtual-thread và reactive WebClient đều phụ thuộc vào **network latency, HTTP pool/stream capacity, upstream quota và CPU/heap budgets**. Platform threads đơn giản và có thể đáp ứng tốt khi concurrency vừa; virtual threads giữ code blocking tuần tự nhưng giảm chi phí giữ platform worker khi chờ I/O; reactive phù hợp pipeline non-blocking/streaming và composition với backpressure rõ ràng. Không cách nào tự giải quyết **unbounded queues, retry storm, CPU bottleneck, body buffering hoặc lỗi provider**. Phương pháp lựa chọn là kiểm thử **cùng contract và dữ liệu**, khống chế biến nhiễu của HTTP connector, đo open-loop/closed-loop thích hợp, p99, successful throughput, CPU/heap/pool/queue và đặt **admission control** để đạt sustainable capacity. Kết quả benchmark chỉ có giá trị khi kèm bối cảnh và được xác minh trong workload tương tự production.

### Tài liệu tham khảo

- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444) — virtual threads chính thức trong Java 21 và mô hình thread-per-task.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — thay đổi monitor/pinning ở JDK 24.
- [Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) — Java virtual thread usage và troubleshooting.
- [Java 21 — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html) — newFixedThreadPool và newVirtualThreadPerTaskExecutor.
- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HTTP transport, versions, redirects và connection reuse.
- [Java 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) — request construction và timeout behavior.
- [Java 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — synchronous/asynchronous body handling.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient và request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP client, exchangeToMono, codecs và connectors.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection provider, TLS, timeouts và HTTP/2.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/) — Reactor operators, backpressure, cancellation và schedulers.
- [Reactive Streams Specification](https://www.reactive-streams.org/) — nonblocking demand và asynchronous stream semantics.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods, status, Retry-After và resource semantics.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — multiplexing, stream limits và flow control.
- [OpenJDK JMH](https://github.com/openjdk/jmh) — Java microbenchmark harness cho CPU/JVM-level experiments.
- [Grafana k6 — Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/) — open-loop arrival-rate load generation.
- [HdrHistogram](https://github.com/HdrHistogram/HdrHistogram) — histogram recording/latency percentiles và coordinated omission concepts.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/java-flight-recorder-api.html) — JFR profiling, events và recording APIs.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — mock HTTP server cho parity/fault injection tests.
