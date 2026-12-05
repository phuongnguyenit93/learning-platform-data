# Quản lý executor, event loop và shutdown của HTTP client

## 1. Vì sao HTTP client cần lifecycle rõ ràng?

HTTP client không chỉ là một object dùng để gửi request. Một client hiện đại có thể quản lý connection pool, TCP/TLS connection, bộ điều phối I/O, executor cho tác vụ bất đồng bộ, timer, response body và các callback hoàn tất request.

Nếu tạo client mới cho từng request, ứng dụng có thể tạo nhiều pool và nhiều nhóm thread không cần thiết, làm tăng socket, TLS handshake, memory và connection churn. Nếu dùng một client lâu dài nhưng không quản lý shutdown, connection và task có thể còn tồn tại sau khi service ngừng nhận traffic. Nếu đóng executor quá sớm, các request đang chạy có thể không hoàn tất callback hoặc cleanup.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần coi HTTP client là một resource owner có lifecycle. Phải biết:

- Client nào sở hữu connection pool và internal I/O resources.
- Executor nào do ứng dụng cung cấp và ai chịu trách nhiệm shutdown.
- Callback nào chạy trên executor nào.
- Response body/stream thuộc owner nào và ai phải consume hoặc close.
- Request nào đang in-flight khi bắt đầu shutdown.
- Grace period, cancellation policy và điều kiện xác nhận termination.

Một HTTP client thường được tái sử dụng trong suốt vòng đời một service hoặc một cấu hình kết nối. Client nên được tạo ở composition root hoặc component owner, inject vào các consumer và đóng khi owner kết thúc.

## 2. Các thành phần trong vòng đời HTTP client

Một request bất đồng bộ thường đi qua các thành phần:

~~~mermaid
flowchart TD
    A[Application tạo HttpRequest] --> B[HttpClient.sendAsync]
    B --> C[Client request coordination]
    C --> D[Internal I/O selector]
    D --> E[TCP/TLS connection]
    E --> F[Remote HTTP server]
    F --> G[Response headers/body]
    G --> H[BodyHandler / BodySubscriber]
    H --> I[CompletableFuture completion]
    I --> J[Application callback]
    J --> K[Consume hoặc close response resource]
~~~

Các khái niệm cần tách riêng:

| Thành phần | Vai trò | Lifecycle owner |
|---|---|---|
| HttpClient | Cấu hình, gửi request, tái sử dụng connection | Component tạo client |
| Connection pool | Giữ physical connection để reuse | HTTP client implementation |
| Internal I/O selector | Theo dõi socket readiness và điều phối I/O | HTTP client implementation |
| Executor được cấu hình | Chạy một số tác vụ async/dependent theo contract client | Thường là application nếu app tạo executor |
| CompletableFuture | Biểu diễn completion của request/stage | Caller giữ handle và xử lý cancellation |
| Response body | Dữ liệu trả về, có thể là stream/file | Consumer nhận body |
| Event loop framework | Chạy callback/I/O trong framework như Netty | Framework runtime hoặc application owner |

Không phải mọi HTTP client đều có cùng kiến trúc. Java **java.net.http.HttpClient** có internal I/O machinery riêng. Netty, Reactor Netty và Vert.x cung cấp event-loop/resource group theo abstraction của framework. Không suy luận lifecycle của framework này từ API của framework khác.

## 3. Tái sử dụng client thay vì tạo client theo request

HttpClient thường là object bất biến sau khi build và được thiết kế để tái sử dụng. Tạo client mới cho mỗi request có thể làm mất lợi ích connection pooling và tăng:

- TCP connect và TLS handshake.
- Số socket và file descriptor.
- TIME_WAIT/connection churn.
- Thread và executor overhead.
- Heap dùng cho connection state và callback.
- Áp lực lên remote server và load balancer.

Ví dụ tạo một client dùng chung cho component:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

final class PartnerApi {
    private final HttpClient client;

    PartnerApi() {
        this.client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .version(HttpClient.Version.HTTP_2)
            .build();
    }

    HttpClient client() {
        return client;
    }
}
~~~

Trong ứng dụng thực tế, client nên được inject vào service thay vì tạo lại trong từng method. Nếu có nhiều trust store, proxy, authentication identity hoặc network policy khác nhau, có thể cần nhiều client; mỗi client cần một owner và lifecycle riêng.

Không tạo một static global client rồi để mọi test/service tự đóng. Một consumer dùng chung client không sở hữu quyền shutdown toàn bộ client. Owner duy nhất nên quyết định khi nào client ngừng nhận request và kết thúc.

## 4. Java HttpClient: executor và internal selector không phải một thứ

Java **java.net.http.HttpClient** sử dụng cơ chế I/O bất đồng bộ và có internal machinery để theo dõi socket readiness. Implementation OpenJDK dùng selector manager để điều phối network I/O. Đây là chi tiết triển khai; API công khai không cho ứng dụng cấu hình hoặc shutdown riêng selector thread.

Builder có thể nhận executor:

~~~java
HttpClient client = HttpClient.newBuilder()
    .executor(applicationExecutor)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
~~~

Executor được cấu hình dùng cho các tác vụ bất đồng bộ và dependent tasks theo contract của HttpClient. Nó không đồng nghĩa toàn bộ network I/O hoặc selector loop đều chạy trên executor này.

Một số điểm:

- Nếu không cấu hình executor, client sử dụng executor mặc định của implementation.
- **HttpClient.executor()** trả về Optional chứa executor được cấu hình hoặc Optional rỗng nếu builder không đặt executor; Optional rỗng không có nghĩa client không dùng bất kỳ thread nào.
- Không dựa vào tên thread nội bộ, số thread hoặc selector implementation như một API ổn định.
- Không cố shutdown internal selector bằng cách tìm thread name hoặc gọi API nội bộ.
- Nếu cần quan sát executor do ứng dụng cung cấp, instrument executor đó ở tầng ứng dụng.

Không nhầm executor với connection pool. Executor chạy task; connection pool quản lý physical connection. Tăng worker thread không tự động tăng số connection hoặc năng lực của remote server.

## 5. Chọn executor cho HTTP client

Executor cần phù hợp với loại task mà client thực thi và callback mà ứng dụng gắn vào completion stage.

### 5.1. Executor mặc định

Nếu không đặt executor, HttpClient sử dụng executor mặc định của implementation. Điều này giúp cấu hình đơn giản, nhưng ứng dụng không trực tiếp điều chỉnh queue, thread factory hoặc metric của executor đó qua builder.

Nếu workload nhẹ và không cần kiểm soát executor, mặc định có thể phù hợp. Nếu callback có công việc nặng, blocking hoặc cần cách ly theo service, hãy chuyển công việc đó sang executor riêng thay vì giả định executor mặc định là nơi phù hợp để chạy mọi business logic.

### 5.2. Executor do ứng dụng cung cấp

Ứng dụng có thể tạo executor có tên thread và metric rõ ràng:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;
import java.net.http.HttpClient;
import java.time.Duration;

ThreadFactory factory = new ThreadFactory() {
    private final AtomicInteger sequence = new AtomicInteger();

    @Override
    public Thread newThread(Runnable task) {
        return new Thread(
            task,
            "partner-http-" + sequence.incrementAndGet());
    }
};

ExecutorService httpExecutor =
    Executors.newFixedThreadPool(8, factory);

HttpClient client = HttpClient.newBuilder()
    .executor(httpExecutor)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
~~~

Ví dụ dùng fixed pool để minh họa ownership và đặt tên thread. **Executors.newFixedThreadPool()** sử dụng queue không giới hạn; nếu task bị chặn hoặc producer nhanh hơn consumer, queue có thể tăng và giữ nhiều object/request context trên heap.

Trong production, chọn queue/concurrency theo workload và có admission control. Nếu dùng queue bounded, cần hiểu hành vi rejection của executor và bảo đảm client/caller có thể xử lý tình huống bị từ chối. Không dùng CallerRunsPolicy một cách máy móc vì task có thể chạy ngay trên thread gửi request hoặc thread framework đang cần giải phóng nhanh.

### 5.3. Không dùng executor một thread cho chuỗi phụ thuộc blocking

Một executor chỉ có một worker có thể bị starvation nếu callback chạy trên worker đó rồi block chờ một request khác cần cùng executor.

Ví dụ nguy hiểm:

~~~java
client.sendAsync(requestA, handler)
    .thenApply(response -> {
        // Block chờ một request khác.
        return client.sendAsync(requestB, handler).join();
    });
~~~

Nếu callback chiếm worker duy nhất trong lúc request B cần executor đó để tiến triển, hệ thống có thể không hoàn thành. Ngay cả khi không deadlock, blocking callback cũng làm giảm throughput và tăng queue wait.

Ưu tiên ghép stage bất đồng bộ:

~~~java
CompletableFuture<Result> result =
    client.sendAsync(requestA, handler)
        .thenCompose(responseA ->
            client.sendAsync(buildRequestB(responseA), handler)
                .thenApply(this::mapResponse));
~~~

Dùng composition để tránh giữ worker chỉ nhằm chờ một Future khác. Nếu có thao tác blocking bắt buộc, chuyển nó sang executor riêng có capacity và timeout phù hợp.

## 6. Tách network completion và business callback

Callback sau request có thể làm nhiều việc khác nhau:

- Parse JSON nhỏ.
- Validate response.
- Ghi database.
- Ghi file.
- Gọi service khác.
- Chuyển dữ liệu lớn hoặc chạy thuật toán CPU-bound.

Không nên chạy công việc nặng hoặc blocking trên thread đang cần xử lý completion của HTTP client. Dùng executor riêng cho business processing:

~~~java
CompletableFuture<Result> result =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApplyAsync(response -> parseAndValidate(response), businessExecutor);
~~~

**thenApplyAsync(..., businessExecutor)** chỉ rõ nơi chạy callback. Các overload không nhận executor có thể dùng default asynchronous facility của CompletableFuture; callback không có hậu tố Async có thể chạy trên thread hoàn tất stage trước đó hoặc thread đăng ký callback nếu stage đã hoàn tất.

Một quy tắc thực hành:

- Callback ngắn, không blocking có thể chạy inline nếu semantics và thread context cho phép.
- Parse lớn, CPU work hoặc I/O blocking nên chuyển sang executor riêng.
- Không gọi join/get bên trong event loop hoặc executor worker nếu Future phụ thuộc cùng pool.
- Đặt giới hạn concurrency cho business processing để không tích tụ response object và body trên heap.
- Bảo đảm exception của callback được quan sát qua completion stage hoặc error handler.

## 7. Event loop trong các framework HTTP client

Từ “event loop” được dùng trong nhiều framework nhưng không có cùng lifecycle ở mọi nơi.

| Client/runtime | I/O model | Resource cần quản lý |
|---|---|---|
| JDK HttpClient | Internal selector và async I/O | HttpClient lifecycle và executor ứng dụng cung cấp |
| Netty | EventLoopGroup và channel pipeline | EventLoopGroup, channel, Bootstrap/client owner |
| Reactor Netty | Netty event loops và connection provider | ConnectionProvider và LoopResources theo ownership |
| Vert.x WebClient | Vert.x event loop và shared client resources | Vertx instance hoặc shared runtime |
| Blocking HTTP client | Thread-per-call hoặc pooled dispatcher tùy implementation | Dispatcher/executor, connection manager và response body |

Với Java HttpClient, selector nội bộ không phải event loop công khai để ứng dụng tự đóng. Với Netty/Vert.x, event-loop group là resource rõ ràng hơn và cần shutdown theo API của framework.

### 7.1. Không block event loop

Trong framework event-loop, một hoặc ít thread xử lý nhiều channel. Nếu callback chạy trên event loop gọi database blocking, Thread.sleep, file I/O blocking hoặc Future.get(), event loop không thể xử lý các channel khác trong lúc chờ.

Hậu quả:

- Nhiều request cùng tăng latency.
- Socket readiness không được xử lý kịp.
- Timer và timeout callback bị trễ.
- Connection pool có thể trông như bị nghẽn dù remote server vẫn khỏe.
- Một callback chậm có thể ảnh hưởng nhiều connection.

Chuyển blocking work sang worker pool riêng. Không dùng event-loop thread để chờ kết quả từ task được schedule trên chính event loop đó.

### 7.2. Event loop và worker pool có ngân sách khác nhau

Event loop thường cần ít thread, latency thấp và callback ngắn. Worker pool dành cho blocking hoặc CPU work có giới hạn concurrency riêng.

Không tăng event-loop thread count để xử lý một callback blocking dài. Hãy tìm callback gây block và chuyển đúng loại công việc sang worker pool. Tăng số thread chỉ có thể che vấn đề và làm tăng context switching.

## 8. Request timeout, connect timeout và deadline tổng

Một request có nhiều giai đoạn:

1. Chờ admission hoặc executor queue.
2. DNS resolution.
3. TCP connect.
4. TLS handshake.
5. Gửi request headers/body.
6. Chờ response headers.
7. Đọc response body.
8. Parse và xử lý business result.

**Connect timeout** chỉ giới hạn việc thiết lập kết nối theo contract client. **HttpRequest.timeout()** đặt timeout cho request theo API. **Deadline tổng** của nghiệp vụ cần bao phủ cả queue wait, network, body consumption và xử lý sau response.

Ví dụ đặt timeout trong Java HttpClient:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/orders"))
    .timeout(Duration.ofSeconds(8))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

Một timeout riêng lẻ không tự động giới hạn mọi bước của workflow. Nếu response handler trả về InputStream, việc đọc stream có thể tiếp tục sau khi response object được trả về cho caller. Consumer phải có deadline/timeout riêng cho quá trình consume và phải đóng stream khi dừng.

Dùng deadline monotonic dựa trên System.nanoTime() để tính thời gian còn lại. Không cộng lại full timeout cho từng retry hoặc từng child request nếu tất cả cùng thuộc một request deadline.

## 9. Response body là resource có owner

HTTP response body có thể được materialize vào memory, ghi vào file hoặc trả về dạng stream. Mỗi loại có cost và ownership khác nhau.

| BodyHandler | Dạng kết quả | Resource cần quản lý |
|---|---|---|
| ofString() | String | Heap giữ toàn bộ body |
| ofByteArray() | byte[] | Heap giữ toàn bộ body |
| ofInputStream() | InputStream | Caller phải consume/close |
| ofLines() | Stream<String> | Caller phải đóng stream |
| ofFile(path) | Path | File được tạo/ghi bởi handler; caller quản lý sau completion |
| custom subscriber | Kiểu dữ liệu do ứng dụng định nghĩa | Subscriber chịu trách nhiệm backpressure và resource lifecycle |

Với body lớn, tránh materialize toàn bộ thành String hoặc byte[] nếu không cần. Streaming giảm áp lực heap nhưng kéo dài thời gian giữ socket/connection và yêu cầu cleanup rõ.

### 9.1. Consume và close InputStream

~~~java
HttpResponse<InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    body.transferTo(destination);
}
~~~

Caller sở hữu InputStream nhận từ response và phải consume hoặc close. Nếu caller bỏ qua body, connection có thể không được giải phóng hoặc tái sử dụng theo cách mong muốn của implementation.

Nếu việc ghi destination thất bại, try-with-resources vẫn đóng body. Không trả thành công cho workflow trước khi quá trình consume cần thiết hoàn tất.

### 9.2. ofString và body lớn

~~~java
HttpResponse<String> response =
    client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

Cách này tiện lợi với body nhỏ và có giới hạn. Nhưng toàn bộ body được giữ trong heap dưới dạng String; nếu response lớn hoặc nhiều response đồng thời, memory pressure có thể tăng nhanh.

Đặt giới hạn payload ở tầng protocol/application nếu có thể. Dùng streaming handler hoặc file handler cho body lớn và kiểm soát dung lượng đích.

### 9.3. Response file

~~~java
HttpResponse<Path> response =
    client.send(request, HttpResponse.BodyHandlers.ofFile(targetPath));

Path downloadedFile = response.body();
~~~

BodyHandlers.ofFile ghi response vào file theo contract của handler. Chỉ sử dụng file sau khi completion thành công. Caller chịu trách nhiệm retention, move, access control và xóa file khi không còn cần. Nếu download bị cancel hoặc thất bại, xác định file đích có thể chứa dữ liệu dở và cleanup theo policy.

## 10. Request body publisher cũng có lifecycle

Request body có thể được tạo từ byte array, String, file hoặc InputStream supplier. Với body lớn, tránh nạp toàn bộ payload vào heap.

Các điểm cần chú ý:

- BodyPublisher có thể được subscribe và tiêu thụ bất đồng bộ.
- File nguồn phải còn tồn tại và có quyền đọc cho tới khi publisher hoàn tất.
- InputStream supplier cần tạo stream hợp lệ cho lần subscription theo contract.
- Nếu request bị cancel, resource nguồn phải được đóng theo lifecycle của publisher hoặc wrapper mà ứng dụng sở hữu.
- Không xóa file upload staging ngay sau sendAsync nếu publisher vẫn đang đọc file.
- Retry có thể yêu cầu body publisher có khả năng phát lại; stream một lần không mặc nhiên replayable.

Nếu tạo InputStream bên ngoài rồi đưa vào một publisher custom, phải xác định rõ ai đóng stream khi thành công, lỗi, cancellation hoặc không bao giờ subscribe.

## 11. send() và sendAsync(): hai kiểu sử dụng

### 11.1. send() đồng bộ

**send()** block caller cho tới khi response handler hoàn tất theo semantics của handler. Nó phù hợp với code đồng bộ hoặc caller đang chạy trên virtual thread, nhưng không nên gọi từ event-loop thread.

Với virtual thread, blocking ở API có hỗ trợ có thể unmount virtual thread và nhường carrier. Tuy vậy, socket, connection, memory và downstream capacity vẫn hữu hạn. Không tạo request đồng thời không giới hạn chỉ vì dùng virtual thread.

### 11.2. sendAsync() bất đồng bộ

**sendAsync()** trả về CompletableFuture để caller ghép các bước mà không cần block thread chờ response.

~~~java
CompletableFuture<Order> order =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApply(response -> parseOrder(response.body()));
~~~

Future hoàn tất exceptional khi request hoặc callback lỗi. Caller phải quan sát exception và xác định cancellation policy. Không bỏ Future nếu cần theo dõi, cancel hoặc chờ task trong shutdown.

### 11.3. Không block ngay sau sendAsync

Mẫu sau không tận dụng bất đồng bộ:

~~~java
Order order = client.sendAsync(request, handler).join();
~~~

Nó gửi async rồi lập tức block chờ. Nếu caller là event-loop hoặc worker có capacity hạn chế, có thể gây starvation. Dùng send() nếu muốn semantics đồng bộ, hoặc compose CompletableFuture nếu muốn async end-to-end.
## 12. Cancellation và request đang in-flight

Cancellation có thể đến từ client disconnect, request deadline, parent task, service shutdown hoặc lỗi ở sibling task.

Với sendAsync, caller giữ CompletableFuture và có thể yêu cầu cancel. Tuy nhiên, cancel Future không phải bằng chứng server chưa nhận request hoặc mọi network resource đã được giải phóng ngay lập tức. Request có thể đã được gửi; server có thể tiếp tục xử lý dù client ngừng chờ.

Khi cancellation xảy ra:

- Dừng tạo stage/child request mới.
- Đóng response body nếu body đã được giao cho caller.
- Để BodySubscriber/custom publisher thực hiện cleanup theo contract.
- Không trả buffer/file lease về pool khi callback khác vẫn sử dụng.
- Ghi nhận cancellation reason và thời gian cleanup.
- Phân biệt cancel requested với request execution/resource termination.

Nếu một callback đang parse response hoặc ghi file, cần cancellation cooperation ở callback đó. CompletableFuture cancellation không tự động dừng mọi công việc tùy biến đã được submit vào executor khác.

## 13. Graceful shutdown: thứ tự dừng đúng

Shutdown của HTTP client nên diễn ra theo các bước có thứ tự:

~~~mermaid
flowchart TD
    A[Service nhận tín hiệu shutdown] --> B[Đóng admission: không nhận request mới]
    B --> C[Đợi in-flight request trong grace period]
    C --> D{Đã drain?}
    D -->|Có| E[Đóng response body và stream còn sở hữu]
    D -->|Không| F[Cancel request quá deadline]
    F --> G[Chờ cleanup acknowledgement]
    G --> E
    E --> H[Shutdown HttpClient]
    H --> I[Chờ client termination]
    I --> J[Shutdown executor do app sở hữu]
    J --> K[Chờ executor termination]
    K --> L[Release connection/runtime resources]
~~~

Một trình tự thực tế:

1. Đánh dấu component closing và từ chối request mới.
2. Dừng producer/scheduler tạo request mới.
3. Chờ in-flight request hoàn tất trong grace period.
4. Hủy request còn lại khi deadline hết theo policy.
5. Đóng response body/stream mà component còn sở hữu.
6. Shutdown HttpClient nếu JDK/API hỗ trợ.
7. Chờ client termination.
8. Shutdown executor do component sở hữu sau khi client không còn cần executor đó.
9. Chờ executor termination; nếu quá hạn, gọi shutdownNow và ghi nhận task chưa kết thúc.
10. Báo trạng thái shutdown thực tế, không tuyên bố sạch nếu task/resource vẫn còn.

Nếu executor được chia sẻ với component khác, owner của executor mới được shutdown nó. Một HTTP client consumer không được dừng shared executor chỉ vì client của nó đã đóng.

## 14. Lifecycle API của Java HttpClient theo JDK

API lifecycle của Java HttpClient thay đổi theo phiên bản JDK.

| JDK | Lifecycle API công khai |
|---|---|
| JDK 11–20 | Không có close/shutdown/awaitTermination lifecycle API trên HttpClient |
| JDK 21 trở lên | HttpClient có shutdown(), shutdownNow(), awaitTermination(), isTerminated() và close() |

### 14.1. JDK 21 trở lên

Từ JDK 21, HttpClient hỗ trợ AutoCloseable và lifecycle methods:

- **shutdown():** ngừng nhận request mới và cho request đã submit tiếp tục.
- **shutdownNow():** best-effort yêu cầu dừng các hoạt động đang chạy và dừng xử lý task đang chờ.
- **awaitTermination(Duration):** chờ client kết thúc trong thời gian giới hạn.
- **isTerminated():** kiểm tra client đã kết thúc hay chưa.
- **close():** khởi động orderly shutdown và chờ termination theo contract của API.

Ví dụ:

~~~java
client.shutdown();

if (!client.awaitTermination(Duration.ofSeconds(10))) {
    client.shutdownNow();

    if (!client.awaitTermination(Duration.ofSeconds(5))) {
        recordClientShutdownTimeout();
    }
}
~~~

Không gọi shutdown trước khi đã ngừng admission ở tầng ứng dụng. Nếu vẫn có code submit request mới, request đó có thể bị từ chối.

**close()** tiện lợi khi owner muốn đóng client theo try-with-resources, nhưng cần hiểu rằng close có thể chờ các request đã submit. Đặt shutdown grace period ở tầng service và chọn thời điểm close phù hợp với deadline tổng.

### 14.2. JDK 11–20

Các phiên bản này không có public HttpClient shutdown/close lifecycle API như JDK 21+. Ứng dụng cần:

- Ngừng tạo request mới.
- Theo dõi và chờ các CompletableFuture đang in-flight.
- Cancel request còn lại theo deadline.
- Consume/close response body.
- Shutdown executor do ứng dụng cung cấp và sở hữu.
- Không dựa vào GC hoặc daemon thread để làm lifecycle thay cho ứng dụng.

Internal implementation có thể dùng daemon threads, nhưng đó không phải contract để bỏ qua resource ownership. Không dùng reflection hoặc API nội bộ để tìm và dừng selector thread.

## 15. Quản lý executor trong shutdown

Executor cần shutdown sau khi component không còn submit task và client không còn cần nó để hoàn tất request/callback.

Với executor riêng chỉ phục vụ một client:

1. Ngừng nhận request mới.
2. Drain/cancel request.
3. Chờ HttpClient hoàn tất.
4. Gọi executor.shutdown().
5. Chờ executor.awaitTermination().
6. Nếu quá grace period, gọi shutdownNow().
7. Ghi nhận task không hợp tác.

Ví dụ phần executor:

~~~java
httpExecutor.shutdown();

if (!httpExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
    List<Runnable> neverStarted = httpExecutor.shutdownNow();
    recordTasksNotStarted(neverStarted.size());

    if (!httpExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
        recordExecutorShutdownTimeout();
    }
}
~~~

Đây là bước dành cho executor do ứng dụng sở hữu. Không áp dụng cho common pool, executor dùng chung hoặc executor do framework quản lý nếu component hiện tại không có quyền shutdown.

Nếu executor là shared resource, component chỉ dừng submit task và release reference/registration của mình. Runtime owner sẽ shutdown executor khi mọi consumer đã drain.

### 15.1. Không shutdown executor quá sớm

Nếu gọi executor.shutdown() trước khi request đang chạy hoàn tất, client có thể không submit được các task cần thiết cho response processing hoặc completion. Điều này phụ thuộc implementation và contract, nhưng thứ tự an toàn là drain client trước rồi mới dừng executor mà client dùng.

Với framework event loop, không đóng event-loop group khi còn channel/client khác sử dụng. Shared event loop cần owner ở tầng runtime hoặc application bootstrap.

## 16. Ví dụ owner quản lý cả HttpClient và executor

Ví dụ dưới đây yêu cầu JDK 21+ để dùng HttpClient lifecycle API. Executor được tạo riêng cho owner này nên owner có trách nhiệm shutdown nó.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

final class PartnerHttpRuntime implements AutoCloseable {
    private final ExecutorService executor =
        Executors.newFixedThreadPool(8);

    private final HttpClient client =
        HttpClient.newBuilder()
            .executor(executor)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    HttpClient client() {
        return client;
    }

    @Override
    public void close() throws InterruptedException {
        client.shutdown();

        boolean clientStopped =
            client.awaitTermination(Duration.ofSeconds(10));

        if (!clientStopped) {
            client.shutdownNow();
            client.awaitTermination(Duration.ofSeconds(5));
        }

        executor.shutdown();

        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

Ví dụ thể hiện ownership đơn giản: cùng một owner tạo client và executor, nên owner chịu trách nhiệm đóng cả hai. Trong production, cần bổ sung handling cho InterruptedException, log/metric khi termination timeout và chính sách xử lý task chưa dừng.

Nếu executor được chia sẻ, không đặt nó thành field sở hữu riêng như ví dụ. Truyền executor vào từ một owner cao hơn và để owner đó quyết định thời điểm shutdown.

## 17. Framework event loop: shutdown theo owner của framework

### 17.1. Netty

Netty client có thể dùng EventLoopGroup để xử lý channel I/O. Component tạo group cần shutdown graceful khi không còn channel/client dùng nó. Một client chỉ mượn shared EventLoopGroup không được tự shutdown group.

Graceful shutdown cần cho channel đang hoạt động có thời gian đóng, dừng task mới và chờ event loop hoàn tất. Không block event-loop thread khi chờ shutdown của chính group đó; gọi lifecycle từ management thread.

### 17.2. Reactor Netty

Reactor Netty có connection provider và loop resources. Nếu dùng global/shared resources, không dispose chúng từ một service consumer riêng. Nếu tạo dedicated ConnectionProvider hoặc LoopResources, component owner phải dispose khi không còn request và stream.

Phân biệt connection pool disposal với event-loop disposal. Hai resource có lifecycle khác nhau và có thể được chia sẻ ở phạm vi khác nhau.

### 17.3. Vert.x

Vert.x WebClient thường dùng Vertx instance và shared event loop. Đóng một WebClient không đồng nghĩa đóng toàn bộ Vertx instance nếu nhiều component cùng sử dụng. Owner của Vertx runtime chịu trách nhiệm close sau khi consumer đã dừng.

Tên method và semantics cụ thể thay đổi theo version framework. Dùng đúng API của version trong dự án; nguyên tắc ownership và không block event loop vẫn giữ nguyên.

## 18. Connection pool và client shutdown

HTTP client có thể giữ persistent connection để tái sử dụng. Khi shutdown:

- Không nhận request mới.
- Cho request đang chạy hoàn tất hoặc cancel theo deadline.
- Hoàn tất/đóng response body và stream.
- Đóng connection/runtime resources theo lifecycle API của client.
- Không giả định pool có public API để đóng từng socket riêng.
- Không tự đóng socket vật lý do client pool quản lý.

Với HTTP/1.1, một connection thường phục vụ một exchange tại một thời điểm theo cách triển khai/pooling. HTTP/2 có thể multiplex nhiều stream trên một connection. Một connection chưa đóng có thể còn stream đang chạy; cần drain stream trước khi shutdown nếu muốn graceful completion.

Nếu server hỗ trợ graceful close/GOAWAY, client/framework có thể dùng protocol-specific behavior. Không tự gửi TCP close thô khi client library còn quản lý exchange vì có thể làm hỏng response đang đọc.

## 19. Quan sát executor, event loop và request lifecycle

Cần metric ở cả tầng request và runtime:

| Metric | Ý nghĩa |
|---|---|
| http_requests_in_flight | Request đang được xử lý |
| http_request_duration | Thời gian request end-to-end |
| http_connect_duration | Thời gian thiết lập connection |
| http_response_headers_duration | Thời gian tới response headers |
| http_body_consume_duration | Thời gian consume response body |
| http_request_timeout_total | Request timeout |
| http_request_cancel_total | Request bị cancel |
| http_response_body_open | Body stream đã giao cho caller nhưng chưa đóng |
| http_client_shutdown_duration | Thời gian drain/shutdown client |
| executor_active_threads | Worker đang chạy |
| executor_queue_depth | Task đang chờ |
| executor_rejected_total | Task bị từ chối |
| executor_task_duration | Thời gian chạy task |
| event_loop_blocked_duration | Thời gian event loop bị block nếu framework cung cấp |
| connection_pool_active | Physical connection đang dùng |
| connection_pool_idle | Connection pool idle |
| connection_pool_pending | Caller đang chờ connection |

Java HttpClient chuẩn không cung cấp public API đầy đủ để đọc mọi metric của connection pool hoặc internal selector. Có thể instrument ở tầng ứng dụng, executor do ứng dụng sở hữu, JFR, network telemetry hoặc dùng client/framework có metric integration phù hợp.

Không tạo metric label theo URL đầy đủ, query string, request ID, connection ID hoặc remote ephemeral port. Dùng label bounded như dependency, route template, method, status class và client name.

### 19.1. Phân biệt queue wait và network latency

Request chậm có thể do:

- Chờ executor worker.
- Chờ connection pool.
- DNS/connect/TLS.
- Remote server xử lý.
- Response body chậm.
- Callback parse hoặc ghi file.
- Event loop bị block.

Chỉ nhìn tổng request latency không đủ. Ghi timestamp hoặc span cho từng phase để biết resource nào đang bị giữ và chờ ở đâu.

### 19.2. JFR và thread dump

JFR có thể giúp quan sát thread execution, socket I/O, blocking và CPU sample. Thread dump có thể cho thấy callback đang block, worker chờ Future hoặc event-loop thread thực hiện công việc không nên block.

Chụp nhiều snapshot theo thời gian để phân biệt wait bình thường với task bị kẹt. Không dựa vào thread name nội bộ của JDK HttpClient như contract ổn định.

## 20. Quy trình điều tra HTTP client không shutdown

Khi service không kết thúc hoặc còn socket sau shutdown:

1. Xác định component nào tạo HttpClient và executor.
2. Kiểm tra component đã ngừng admission và producer chưa.
3. Đếm request in-flight và Future chưa hoàn tất.
4. Kiểm tra response body/stream nào còn mở.
5. Kiểm tra executor queue, active thread và rejected task.
6. Chụp thread dump để tìm callback blocking, Future.get/join hoặc I/O không timeout.
7. Kiểm tra connection pool, HTTP/2 stream và request deadline.
8. Kiểm tra JDK version có lifecycle API hay không.
9. Xác định client đang dùng default executor, custom executor hay shared executor.
10. Drain/cancel request theo deadline rồi shutdown resource theo ownership.
11. Xác minh client/executor terminated và FD/socket count giảm theo baseline.

Nếu executor đã shutdown nhưng client vẫn có request chưa hoàn tất, cần kiểm tra xem executor có bị dừng quá sớm hay request đang block ở response body. Nếu client đã terminated nhưng service vẫn sống, tìm thread/resource khác thay vì tiếp tục dừng thread nội bộ.

## 21. Những sai lầm thường gặp

- **Tạo HttpClient cho mỗi request:** mất connection reuse và tăng thread/socket churn.
- **Gọi executor là event loop:** executor ứng dụng và internal selector có vai trò khác nhau.
- **Giả định custom executor xử lý toàn bộ socket I/O:** Java HttpClient vẫn có internal I/O machinery.
- **Không quản lý executor do ứng dụng tạo:** worker có thể sống sau khi component kết thúc.
- **Shutdown shared executor từ một consumer:** ảnh hưởng các component khác.
- **Shutdown executor trước khi drain client:** request/callback còn cần worker có thể không hoàn tất.
- **Block event-loop thread:** làm chậm nhiều channel cùng lúc.
- **Dùng một worker cho callback rồi join request phụ thuộc cùng pool:** có thể starvation/deadlock.
- **Dùng fixed thread pool không giới hạn queue:** backlog có thể giữ nhiều request context trên heap.
- **Không chỉ rõ executor cho callback nặng:** có thể chạy trên completion thread hoặc default async facility không phù hợp.
- **Coi HttpRequest.timeout là deadline cho mọi xử lý sau response:** body stream có thể được consume sau khi response object được trả.
- **Bỏ quên InputStream/Stream response body:** connection và resource có thể bị giữ.
- **Materialize body lớn thành byte[]/String:** tăng heap và GC pressure.
- **Cancel CompletableFuture rồi coi server đã dừng:** cancellation phía client không rollback request đã tới server.
- **Dùng API shutdown của JDK 21 trên runtime cũ:** lifecycle API không có trong JDK 11–20.
- **Tự tìm và kill selector thread:** phụ thuộc implementation, có thể phá hỏng client.
- **Đóng event-loop group dùng chung:** làm hỏng client khác còn hoạt động.
- **Chỉ đợi shutdown không có deadline:** một task không hợp tác có thể kéo dài shutdown vô hạn.

## 22. Checklist quản lý HTTP client lifecycle

- [ ] Tạo HttpClient ở component owner và tái sử dụng cho nhiều request.
- [ ] Mỗi client có owner rõ ràng và configuration scope phù hợp.
- [ ] Phân biệt internal selector, application executor và framework event loop.
- [ ] Nếu cấu hình executor, xác định ai tạo và ai shutdown executor.
- [ ] Không block event loop hoặc callback thread đang cần cho request tiến triển.
- [ ] Dùng async composition thay vì join/get trong callback.
- [ ] Chuyển CPU/blocking business work sang executor riêng.
- [ ] Giới hạn queue/concurrency và xử lý executor rejection.
- [ ] Đặt connect timeout, request timeout và deadline tổng.
- [ ] Consume hoặc close mọi response body/stream.
- [ ] Không giữ file source cho request body sau khi publisher đã hoàn tất.
- [ ] Dừng admission và producer trước khi shutdown client.
- [ ] Drain in-flight request trong grace period.
- [ ] Cancel request còn lại và chờ cleanup acknowledgement.
- [ ] Dùng HttpClient shutdown/close API trên JDK 21+.
- [ ] Trên JDK 11–20, quản lý Future/body/executor theo lifecycle của ứng dụng.
- [ ] Chỉ shutdown executor/event-loop group mà component thực sự sở hữu.
- [ ] Đóng executor sau khi client không còn cần nó.
- [ ] Theo dõi request in-flight, executor queue, body open và shutdown duration.
- [ ] Kiểm thử shutdown khi có request chậm, body streaming, callback blocking và cancellation.

## 23. Nguyên tắc áp dụng

- HttpClient là resource owner lâu dài; tạo một lần theo cấu hình và tái sử dụng.
- Internal selector/I/O machinery của Java HttpClient khác executor được cấu hình trên builder.
- Custom executor phục vụ async/dependent tasks theo contract; không đồng nghĩa thay thế toàn bộ event loop.
- Event loop framework phải chạy callback ngắn, không blocking.
- Response body dạng stream phải được consumer đóng; body lớn nên stream thay vì materialize toàn bộ.
- Callback nặng hoặc blocking cần executor riêng, có capacity và metric.
- Request timeout, connect timeout và deadline tổng giải quyết các khoảng thời gian khác nhau.
- Cancellation là yêu cầu dừng; phải chờ task và resource cleanup theo lifecycle thực tế.
- JDK 21+ có lifecycle API cho HttpClient; JDK 11–20 cần quản lý request, body và executor theo ownership của ứng dụng.
- Shutdown theo thứ tự: ngừng admission, drain/cancel request, đóng body, shutdown client, chờ termination, rồi mới shutdown executor do ứng dụng sở hữu.
- Không đóng shared executor hoặc event-loop group từ một consumer.
- Xác minh shutdown bằng in-flight count, executor termination, body cleanup và socket/FD baseline.

Quản lý executor, event loop và shutdown của HTTP client là quản lý vòng đời của nhiều resource liên kết với nhau. Khi tách đúng I/O selector, executor, connection pool và response body; xác định owner; rồi drain request trước khi dừng worker, service có thể kết thúc gọn gàng mà không bỏ sót response, giữ socket hoặc để thread chạy sau shutdown deadline.
