# Quản lý kết nối dùng lại và chi phí tạo client liên tục

## 1. Vì sao không nên tạo HTTP client cho từng request?

HTTP client là thành phần quản lý nhiều trạng thái và tài nguyên dùng chung giữa các request: cấu hình TLS, proxy, cookie/auth policy, executor, bộ quản lý kết nối, bộ đệm và cơ chế xử lý I/O. Tùy thư viện, một client có thể khởi tạo hoặc giữ selector, thread, connection pool, cache và trạng thái TLS. Việc tạo client mới cho mỗi request làm tăng chi phí cấp phát và khiến các request khó tận dụng kết nối đã thiết lập.

Một kết nối HTTP mới có thể cần:

- Phân giải DNS hoặc tra cứu địa chỉ đã cache.
- Thiết lập TCP handshake.
- Thương lượng TLS và xác thực chứng chỉ nếu dùng HTTPS.
- Thương lượng HTTP version/ALPN.
- Khởi tạo trạng thái connection và buffer.

Nếu mỗi request tạo một client mới, ứng dụng có thể liên tục tạo connection mới thay vì dùng lại connection đang khỏe mạnh. Điều này làm tăng latency, CPU cho TLS, số socket/file descriptor, ephemeral port usage, áp lực lên server downstream và lượng trạng thái runtime phải quản lý.

Thông thường, hãy tạo client ở lifecycle của ứng dụng hoặc một integration/service có cấu hình ổn định, sau đó dùng lại cho nhiều request. Tạo `HttpRequest` riêng cho từng operation; tái sử dụng client để chia sẻ cấu hình và khả năng quản lý connection.

## 2. Phân biệt client, request, response và connection

Các khái niệm này có lifecycle khác nhau:

| Thành phần | Vai trò | Lifecycle thường dùng |
|---|---|---|
| HTTP client | Cấu hình và điều phối việc gửi request, quản lý transport/resource theo implementation | Dài hạn, dùng chung cho nhiều request |
| HTTP request | Method, URI, header, body publisher và timeout của một lần gọi | Tạo theo từng operation; immutable sau khi build trong JDK HttpClient |
| HTTP response | Status, header và body của một lần gọi | Theo từng request; body phải được tiêu thụ/đóng đúng cách |
| TCP/TLS connection | Kênh vận chuyển giữa client và server/proxy | Có thể được tái sử dụng qua nhiều request nếu protocol và trạng thái cho phép |
| Connection pool | Quản lý connection idle/active và chính sách tái sử dụng | Thường thuộc client hoặc connection manager |
| Executor | Chạy một số tác vụ bất đồng bộ/callback | Theo ownership của client hoặc ứng dụng |

Tạo request mới không đồng nghĩa phải tạo client mới. Một client có thể gửi nhiều request đồng thời và tuần tự. Request/response có lifecycle ngắn, trong khi client và connection pool thường tồn tại xuyên suốt vòng đời service.

## 3. Connection reuse giảm chi phí như thế nào?

### 3.1. HTTP/1.1 persistent connection

HTTP/1.1 mặc định hỗ trợ persistent connection. Sau khi một response hoàn tất, connection có thể được giữ lại để gửi request tiếp theo thay vì đóng TCP socket ngay. Header `Connection: close`, server timeout, lỗi mạng hoặc trạng thái connection không an toàn có thể khiến connection bị đóng.

Khi dùng lại connection, request tiếp theo có thể tránh được một TCP handshake và, với HTTPS, một TLS handshake đầy đủ. TLS session resumption có thể giảm chi phí cho kết nối mới, nhưng vẫn có chi phí thiết lập transport và không thay thế connection reuse.

HTTP/1.1 connection thường chỉ phục vụ một request/response exchange tại một thời điểm theo mô hình client thông thường. Pool có thể giữ nhiều connection đến cùng host để phục vụ concurrency. Giới hạn connection theo route/host phụ thuộc thư viện và cấu hình.

### 3.2. HTTP/2 multiplexing

HTTP/2 cho phép nhiều stream request/response đồng thời trên một connection TCP. Điều này giúp một client xử lý nhiều request tới cùng origin mà không nhất thiết phải mở một socket cho từng request.

Tuy nhiên, multiplexing không làm concurrency vô hạn. Peer có thể giới hạn số stream đồng thời; flow control, băng thông, CPU, server capacity và connection-level congestion vẫn là giới hạn. Nếu một connection bị lỗi, nhiều stream trên connection đó có thể cùng bị ảnh hưởng.

### 3.3. Connection reuse không được bảo đảm tuyệt đối

Client chỉ có thể tái sử dụng connection khi connection còn hợp lệ và protocol cho phép. Các nguyên nhân khiến connection không được dùng lại gồm:

- Server hoặc proxy đã đóng connection idle.
- Response body chưa được đọc hết hoặc chưa được đóng.
- Server/proxy HTTP/1.1 gửi `Connection: close`; TCP peer gửi FIN/RST; hoặc peer HTTP/2 gửi GOAWAY theo protocol.
- Connection gặp lỗi I/O, TLS hoặc timeout.
- Chính sách pool đã loại connection quá tuổi hoặc quá thời gian idle.
- Request cần cấu hình transport/security khác với connection hiện có.

Ứng dụng nên để HTTP client library quản lý connection health và reuse. Không lưu raw socket hoặc cố tái sử dụng connection đã half-close ở tầng ứng dụng.

## 4. Mô hình client dùng chung theo lifecycle service

Với một service gọi cùng một nhóm downstream bằng cấu hình ổn định, có thể tạo client một lần và inject vào các component cần sử dụng.

```mermaid
flowchart TD
    A[Application startup] --> B[Build shared HTTP client]
    B --> C[Service A]
    B --> D[Service B]
    B --> E[Background worker]
    C --> F[Request 1]
    C --> G[Request 2]
    D --> H[Request 3]
    E --> I[Request 4]
    F --> J[Shared connection management]
    G --> J
    H --> J
    I --> J
    J --> K[Downstream endpoints]
    K --> L[Application shutdown]
```

Client được tạo sau khi cấu hình đã sẵn sàng và được chia sẻ trong phạm vi service. Khi shutdown, application ngừng nhận công việc mới, chờ/cancel request đang chạy theo deadline, sau đó đóng client/executor theo API và ownership của thư viện.

Không cần tạo một client toàn cục cho mọi loại traffic. Có thể cần client riêng cho các cấu hình thực sự khác nhau, ví dụ proxy khác, `SSLContext`/client certificate khác, cookie policy khác hoặc trust boundary khác. Số client phải có giới hạn và lifecycle rõ ràng.

## 5. Ví dụ dùng lại `java.net.http.HttpClient`

JDK cung cấp `java.net.http.HttpClient` từ Java 11. Client được build từ `HttpClient.Builder`, có cấu hình bất biến sau khi build và có thể gửi nhiều request.

```java
final class PartnerApiClient {
    private final HttpClient httpClient;

    PartnerApiClient() {
        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .version(HttpClient.Version.HTTP_2)
                .build();
    }

    HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        return httpClient.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }
}
```

Trong ví dụ, `PartnerApiClient` giữ một `HttpClient` để dùng lại. Mỗi lần gọi `get()` tạo một `HttpRequest` mới vì URI, header và timeout có thể khác nhau. `BodyHandlers.ofString()` tiêu thụ body vào một String nên phù hợp với response nhỏ có giới hạn kích thước; không dùng cách này cho body lớn không kiểm soát vì toàn bộ nội dung sẽ được giữ trong heap.

`HttpClient` có thể gửi request đồng thời. Không cần đồng bộ hóa toàn bộ lời gọi chỉ vì nhiều thread dùng chung client. Tuy nhiên, các object builder và state nghiệp vụ do ứng dụng quản lý vẫn cần tuân thủ thread-safety riêng.

### 5.1. Dùng response body dạng stream

Với body lớn hoặc cần streaming, `BodyHandlers.ofInputStream()` trả `InputStream`. Ứng dụng phải đóng stream sau khi dùng:

```java
long download(URI uri, Path target) throws IOException, InterruptedException {
    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(30))
            .GET()
            .build();

    HttpResponse<InputStream> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofInputStream());

    if (response.statusCode() < 200 || response.statusCode() >= 300) {
        try (InputStream ignored = response.body()) {
            // Đóng body ngay cả khi status không thành công.
        }
        throw new IOException("Unexpected HTTP status: " + response.statusCode());
    }

    try (InputStream body = response.body();
         OutputStream output = Files.newOutputStream(target)) {
        return body.transferTo(output);
    }
}
```

Đóng response body là một phần của lifecycle request. Nếu không đọc/đóng body, client có thể không giải phóng stream hoặc connection đúng lúc; điều này làm giảm khả năng reuse, giữ socket/buffer và gây áp lực lên pool. Khi body được đọc hết, client có cơ hội tái sử dụng connection nếu protocol và trạng thái peer cho phép.

Ví dụ dùng `transferTo()` để stream ra file, tránh giữ toàn bộ body trong heap. Production code vẫn nên áp dụng giới hạn byte, kiểm tra content type/status, ghi file tạm rồi publish an toàn, và xử lý xóa file nếu download thất bại.

## 6. Chi phí của việc tạo client liên tục

Việc tạo client theo từng request có thể gây ra nhiều dạng churn:

### 6.1. Mất cơ hội tái sử dụng connection

Client mới thường không dùng được connection pool/state của client cũ. Request phải thiết lập connection mới thường xuyên hơn, dẫn tới thêm DNS/TCP/TLS work, tăng latency và CPU.

### 6.2. Tăng socket và file descriptor

Trong giai đoạn connection cũ chưa đóng hoàn toàn, connection mới liên tục được tạo. Số socket và FD có thể tăng, TIME_WAIT có thể xuất hiện nhiều hơn ở một số mô hình đóng kết nối, và ephemeral port có thể chịu áp lực khi tốc độ tạo connection cao.

Không phải mọi client mới đều lập tức tạo socket; nhiều implementation khởi tạo transport lazy. Tuy vậy, tạo client liên tục vẫn làm tăng object churn và ngăn các request chia sẻ ổn định trạng thái connection khi cần.

### 6.3. Tăng thread, selector và executor churn

Một số client library quản lý dispatcher, selector hoặc executor riêng. Tạo nhiều client có thể tạo thêm thread hoặc cấu trúc quản lý I/O. Nếu không đóng hoặc để lifecycle kết thúc rõ ràng, thread/resource có thể tồn tại lâu hơn request.

### 6.4. Tăng bộ nhớ và GC pressure

Client có thể giữ cấu hình TLS, cache, pool metadata, buffer, task queue và object quản lý kết nối. Tạo mới cho từng request làm tăng allocation rate và tạo nhiều object ngắn hạn; nếu client/pool còn được tham chiếu, trạng thái của chúng còn có thể giữ memory lâu hơn dự kiến.

### 6.5. Tăng tải cho downstream

TCP/TLS handshake mới, xác thực, connection setup và warm-up lặp lại tiêu thụ tài nguyên cả phía client lẫn server. Khi traffic tăng, downstream có thể nhận nhiều connection mới và chịu áp lực accept queue, TLS CPU và connection limit.

## 7. Chọn phạm vi tái sử dụng client

Không nên tạo client theo từng request. Cũng không nhất thiết phải ép mọi request của toàn hệ thống dùng cùng một client nếu cấu hình bảo mật hoặc routing khác nhau.

| Phạm vi | Khi phù hợp | Lưu ý |
|---|---|---|
| Application/service singleton | Nhiều request dùng chung endpoint/configuration/security policy | Thường là lựa chọn mặc định |
| Client theo downstream/integration | Mỗi dependency có timeout, proxy, TLS hoặc auth khác nhau | Giữ số client hữu hạn |
| Client theo tenant | Chỉ khi tenant thực sự cần trust/auth/egress isolation riêng | Tránh tạo client cho mọi tenant không giới hạn |
| Client theo request | Hầu như không phù hợp với request thông thường | Mất reuse và tăng churn |
| Client theo batch/job | Có thể phù hợp nếu job có cấu hình riêng và lifecycle rõ | Không tạo một client cho từng file/task trong batch |

Nếu có nhiều cấu hình động, dùng registry/cache có giới hạn và eviction rõ ràng. Không dùng map giữ client theo arbitrary URL, user ID hoặc tenant ID mà không có quota; registry đó có thể trở thành nguồn leak client, pool và thread.

## 8. Response body phải được tiêu thụ hoặc đóng

Tái sử dụng client không đủ nếu response body bị bỏ quên. Body có thể giữ socket/stream, buffer và trạng thái giao thức.

Với JDK `HttpClient`:

- `BodyHandlers.ofString()` và `ofByteArray()` tiêu thụ body vào memory; chỉ dùng khi kích thước response được giới hạn hợp lý.
- `BodyHandlers.ofInputStream()` trả stream; caller phải đóng stream.
- Các body subscriber/custom handler cần thực hiện đúng giao thức subscription và cleanup khi cancel/lỗi.

Với thư viện khác:

- OkHttp: đóng `Response`/`ResponseBody`, thường bằng try-with-resources cho `Response`.
- Apache HttpClient classic: đóng `CloseableHttpResponse` hoặc dùng response handler tiêu thụ body trong scope quản lý.
- Với reactive client: consume, release hoặc cancel body theo contract của publisher/client.

Không chỉ đóng request stream phía gửi; phải xử lý response body ở mọi status code, kể cả 4xx/5xx. Nếu code chỉ đọc body ở nhánh thành công mà bỏ qua body lỗi, connection có thể không được giải phóng như mong đợi.

Request body dạng stream cũng cần ownership rõ ràng. Với `BodyPublishers.ofInputStream()`, supplier phải tạo một `InputStream` mới cho mỗi lần được gọi; không chia sẻ một stream đã tiêu thụ giữa các request. JDK HttpClient quản lý việc đọc và đóng stream được cung cấp theo contract của publisher. Với custom `BodyPublisher` đọc từ file/socket, publisher hoặc component được chỉ định làm owner phải đóng source trong mọi đường completion, lỗi và cancellation. Với retry, chỉ tạo lại body nếu nguồn dữ liệu có thể đọc lại và operation an toàn để gửi lại.

## 9. Keep-alive, pool và thời gian sống connection

Connection pool thường có các khái niệm:

- **Active/in-use:** connection đang phục vụ request/response.
- **Idle/available:** connection đã hoàn tất exchange và có thể được dùng lại.
- **Pending/acquire wait:** request đang chờ một connection khả dụng hoặc chờ capacity.
- **Evicted/closed:** connection bị loại do idle timeout, max lifetime, lỗi hoặc shutdown.

Các chính sách quan trọng gồm:

- Maximum connections tổng hoặc theo route/host.
- Maximum idle connections.
- Idle timeout/keep-alive duration.
- Maximum connection lifetime nếu thư viện hỗ trợ.
- Validate stale connection trước khi reuse nếu cần.
- Connection acquisition timeout.

Không phải mọi HTTP client expose tất cả cấu hình này. JDK `HttpClient` cung cấp abstraction quản lý connection nhưng không có API portable để đặt mọi giới hạn pool như một số thư viện chuyên dụng. Nếu cần cấu hình chi tiết per-route, idle eviction hoặc metrics pool, chọn thư viện có hỗ trợ và quản lý connection manager theo lifecycle.

Server có thể đóng connection idle bất cứ lúc nào theo policy. Client phải xử lý lỗi khi connection stale hoặc peer đóng bất ngờ. Không tự retry mọi request sau lỗi connection: retry một GET idempotent khác với retry POST đã có thể tạo side effect ở server.

## 10. HTTP/2 không loại bỏ giới hạn connection và tải

HTTP/2 multiplex nhiều stream trên cùng connection, giảm nhu cầu mở nhiều socket cho cùng origin. Nhưng peer có thể giới hạn concurrent streams, flow control giới hạn lượng dữ liệu đang truyền và connection-level failure có thể ảnh hưởng nhiều request cùng lúc.

Khi dùng HTTP/2:

- Kiểm tra version thực tế được thương lượng; cấu hình preference không đảm bảo peer hỗ trợ.
- Giới hạn số request in-flight theo năng lực downstream.
- Theo dõi stream reset, GOAWAY, connection errors và request latency.
- Không giả định một connection duy nhất có thể phục vụ vô hạn request.
- Đặt deadline và cancellation cho từng request/stream.

HTTP/2 cũng không biến một client được tạo mới cho mỗi request thành thiết kế tốt. Reuse client vẫn cần thiết để chia sẻ cấu hình và transport state.

## 11. Timeout và deadline ở đúng tầng

Một HTTP operation có nhiều giai đoạn chờ khác nhau:

| Timeout | Phạm vi |
|---|---|
| DNS resolution | Phân giải tên; cơ chế timeout/cache phụ thuộc resolver/runtime |
| Connect timeout | Thiết lập TCP connection |
| TLS handshake timeout | Thương lượng TLS; cách cấu hình phụ thuộc client |
| Connection pool acquisition timeout | Chờ lấy connection từ pool nếu thư viện có pool API |
| Request/response timeout | Thời gian chờ response theo semantics của client |
| Read/body timeout | Thời gian đọc body hoặc giữa các lần đọc, tùy API |
| Overall deadline | Ngân sách tổng từ lúc nhận request đến khi hoàn tất |

JDK `HttpClient.Builder.connectTimeout()` đặt thời gian chờ kết nối mới; `HttpRequest.Builder.timeout()` đặt timeout cho request. Timeout chi tiết của body streaming hoặc connection pool phụ thuộc API và cần được quản lý riêng khi cần.

Hãy truyền deadline tổng xuống các bước và tính remaining budget bằng `System.nanoTime()`. Không đặt mỗi giai đoạn timeout độc lập bằng toàn bộ request budget, vì tổng thời gian có thể vượt SLA.

Timeout không tự bảo đảm request đã bị hủy ở server. Nếu client ngừng chờ, server có thể vẫn xử lý request. Với operation có side effect, cần idempotency key hoặc trạng thái operation để retry an toàn.

## 12. Async executor và ownership

JDK `HttpClient.sendAsync()` trả `CompletableFuture`. Client có thể dùng executor do builder cung cấp cho một số tác vụ bất đồng bộ; nếu ứng dụng truyền executor riêng, phải quản lý lifecycle của executor đó.

```java
ExecutorService httpExecutor = Executors.newFixedThreadPool(16);
HttpClient client = HttpClient.newBuilder()
        .executor(httpExecutor)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

CompletableFuture<HttpResponse<String>> response =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString());
```

Trong ví dụ, executor được tạo bởi ứng dụng nên ứng dụng sở hữu và phải shutdown theo lifecycle. Không shutdown executor dùng chung khi client hoặc request còn cần nó. Ngược lại, không để executor sống vô hạn sau khi integration đã ngừng hoạt động.

`CompletableFuture.cancel(true)` không bảo đảm interrupt thread đang thực hiện supplier/operation underlying. Với HTTP request, dùng cancellation semantics của `sendAsync()`/client và kiểm tra tài liệu JDK version; vẫn cần xử lý response body, callback và trạng thái side effect đúng cách.

Không block event loop hoặc callback executor bằng `join()`/`get()` nếu executor đó cần chạy chính callback để hoàn tất operation. Tránh tạo dependency vòng giữa executor, callback và request completion.

## 13. Vòng đời và shutdown của HTTP client

Client dùng chung cần có owner rõ ràng: application container, dependency injection scope hoặc integration service. Owner chịu trách nhiệm ngừng submit request mới, chờ request đang chạy và đóng client/executor theo contract.

Với JDK `HttpClient`:

- Java 11 đến Java 20: API `HttpClient` không có public `close()`/`shutdown()` lifecycle methods; thiết kế client dài hạn và quản lý các executor do ứng dụng cung cấp riêng.
- Java 21 trở lên: `HttpClient` có lifecycle methods như `shutdown()`, `shutdownNow()`, `awaitTermination(...)`, `isTerminated()` và `close()`; có thể dùng try-with-resources hoặc lifecycle callback của service.
- Chọn shutdown graceful khi có thể để request đang chạy hoàn tất trong grace period.
- Dùng shutdownNow khi cần yêu cầu dừng sớm, nhưng không coi đây là bảo đảm mọi operation đã cleanup ngay.

Ví dụ với JDK 21+:

```java
final class PartnerClient implements AutoCloseable {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
        return client.send(request,
                HttpResponse.BodyHandlers.ofString());
    }

    @Override
    public void close() {
        client.close();
    }
}
```

Đây là ví dụ cho JDK 21+. Với service chạy lâu, framework thường gọi `close()` khi application context dừng thay vì đóng client sau mỗi request.

Với Apache HttpClient hoặc OkHttp, đóng/evict connection manager, dispatcher hoặc executor theo API của phiên bản đang dùng. Đừng đóng pool dùng chung chỉ vì một request kết thúc.

## 14. Khi nào cần nhiều client?

Tạo nhiều client có thể hợp lý nếu mỗi nhóm request có boundary bảo mật hoặc transport khác nhau:

- Client certificate hoặc trust store khác nhau.
- Proxy hoặc network route khác nhau.
- Cookie/authentication policy khác nhau.
- Chính sách redirect hoặc protocol version khác nhau.
- Executor hoặc resource budget tách biệt cho workload quan trọng.
- Cô lập một downstream không ổn định khỏi các dependency khác.

Tuy nhiên, nhiều client cũng đồng nghĩa nhiều pool/transport state và có thể nhiều executor. Hãy giữ số lượng client hữu hạn, cấu hình rõ ràng và quan sát tổng connection/FD. Không tạo client theo request ID, URL tùy ý hoặc tenant không giới hạn.

Nếu chỉ cần thay header, URI, body hoặc timeout request, hãy tạo `HttpRequest` mới trên client hiện có. Không cần build client mới chỉ để thay header `Authorization` cho một request; truyền header vào request và quản lý token theo cơ chế an toàn.

## 15. Thư viện phổ biến và cách reuse

| Thư viện | Cách tái sử dụng thường dùng | Resource cần quản lý |
|---|---|---|
| JDK `java.net.http.HttpClient` | Build một client cho cấu hình ổn định và gửi nhiều request | Response body stream, executor do ứng dụng cung cấp, lifecycle theo JDK version |
| OkHttp | Tái sử dụng một `OkHttpClient`; client giữ connection pool và dispatcher | Đóng `Response`/body; quản lý dispatcher/executor và pool theo service lifecycle |
| Apache HttpClient | Tái sử dụng client cùng pooling connection manager | Đóng response; đóng client/connection manager khi owner shutdown |
| Spring `WebClient` | Tái sử dụng bean client và underlying connector | Consume/release body; quản lý connector/event-loop theo framework lifecycle |

Chi tiết API và default có thể thay đổi theo phiên bản. Đọc tài liệu của đúng phiên bản dependency, nhất là các thay đổi về close/shutdown, pool eviction, timeout và body release.

## 16. Metrics và chẩn đoán client churn

Để xác định client có đang được tạo quá thường xuyên hoặc pool có đang nghẽn, theo dõi:

| Metric | Ý nghĩa |
|---|---|
| `http_client_instances` | Số client instance đang sống nếu ứng dụng instrument được |
| `http_requests_total` | Số request đã gửi theo route/operation có cardinality hữu hạn |
| `http_request_duration` | Thời gian request tổng thể |
| `http_connect_duration` | Thời gian thiết lập connection mới |
| `tls_handshake_duration` | Thời gian TLS handshake nếu đo được |
| `connections_created_total` | Số connection mới được tạo |
| `connections_reused_total` | Số lần connection được tái sử dụng nếu thư viện cung cấp |
| `pool_active` / `pool_idle` | Connection đang dùng và đang rảnh |
| `pool_pending` | Request đang chờ connection |
| `response_body_duration` | Thời gian consume/close response body |
| `response_body_abandoned_total` | Số response body bị bỏ hoặc cancel sớm nếu đo được |
| `socket_open_count` | Số socket/FD liên quan tới HTTP client |
| `request_timeout_total` | Số request timeout |
| `connection_error_total` | Số lỗi connect/reset/TLS |

Không phải mọi client expose pool metrics hoặc connection reuse counter. Có thể instrument ở wrapper, listener, event hook hoặc connection manager. Tránh tạo metric label theo full URL, user ID hoặc connection ID vì cardinality tăng không giới hạn.

Dấu hiệu client churn gồm connection-created rate gần bằng request rate, TLS handshake tăng cao, số socket/TIME_WAIT tăng, latency connect chiếm tỷ lệ lớn và nhiều client instance sống đồng thời. Dấu hiệu pool contention gồm pending borrower tăng, pool active chạm max, request latency tăng dù downstream chưa bão hòa.

## 17. Kiểm thử khả năng reuse và lifecycle

Một bộ kiểm thử nên xác minh hành vi qua nhiều request trên cùng client:

1. Gửi nhiều request tuần tự tới cùng server và kiểm tra connection reuse bằng server log/metrics hoặc instrumentation phù hợp.
2. Gửi nhiều request đồng thời và đo số connection, pool wait, latency và response correctness.
3. Đóng response body đầy đủ và so sánh với trường hợp body bị bỏ dở để phát hiện connection không được giải phóng.
4. Cho server đóng idle connection và xác nhận client xử lý stale connection, retry theo semantics an toàn.
5. Kiểm tra HTTP/1.1 và HTTP/2 nếu cả hai được hỗ trợ; xác nhận version thực tế được thương lượng.
6. Tạo timeout ở connect, request và body read; xác nhận resource được giải phóng.
7. Shutdown service trong khi request đang chạy; xác nhận graceful period, cancellation và executor lifecycle.
8. So sánh số client instance, socket/FD, thread và allocation khi reuse một client với tạo client liên tục.
9. Kiểm tra registry client động có giới hạn cardinality và eviction đúng không.
10. Kiểm tra retry POST/side effect có idempotency key hoặc trạng thái operation.

Không chỉ benchmark một request đơn lẻ. Chạy warm-up, tải ổn định, burst và soak test đủ lâu để phát hiện socket, thread hoặc pool state tăng theo thời gian.

## 18. Những sai lầm thường gặp

- **Tạo client trong mỗi method/request:** mất khả năng chia sẻ pool và tăng churn. Inject client có lifecycle dài.
- **Tái sử dụng response hoặc request builder mutable giữa thread:** có thể tạo race. Tạo request/builder riêng cho mỗi operation.
- **Không đóng response body:** giữ stream/connection và làm pool giảm capacity. Consume hoặc close ở mọi status.
- **Dùng `ofString()`/`ofByteArray()` cho body không giới hạn:** toàn bộ body vào heap. Dùng streaming và maximum bytes.
- **Cho rằng HTTP/2 không cần giới hạn concurrency:** stream và downstream vẫn có quota. Dùng admission control.
- **Tạo client theo tenant không giới hạn:** registry giữ pool/executor. Giới hạn số client và eviction theo lifecycle.
- **Đóng client sau mỗi request:** phá reuse và gây connection churn. Đóng khi owner/service shutdown.
- **Không quản lý executor custom:** executor bị shutdown quá sớm hoặc sống vô hạn. Quy định owner và thứ tự shutdown.
- **Retry mọi lỗi connection:** có thể lặp side effect. Chỉ retry operation an toàn/idempotent hoặc dùng idempotency key.
- **Cho rằng request timeout dừng server:** client hết thời gian chờ không chứng minh server đã dừng. Dùng cancellation protocol hoặc operation status khi cần.
- **Dùng `isConnected()` hoặc một socket count làm health check duy nhất:** không phản ánh pool wait, stale connection hay response body chưa consume. Theo dõi nhiều tầng.

## 19. Checklist triển khai

- Client có được tạo theo lifecycle service/integration thay vì mỗi request không?
- Các request cùng cấu hình có dùng chung client không?
- Các client riêng biệt có lý do rõ ràng về TLS, proxy, auth hoặc isolation không?
- Số client động có giới hạn và eviction không?
- Request builder có được tạo riêng cho từng operation không?
- Response body có được consume/close ở mọi status code không?
- Body lớn có streaming và maximum bytes không?
- HTTP/1.1 keep-alive/HTTP2 multiplexing có được hiểu đúng theo client/server không?
- Connection pool có limit, idle timeout và acquisition timeout phù hợp không?
- Connect/request/body timeout có nằm trong deadline tổng không?
- Retry có idempotency và backoff không?
- Executor custom có owner và lifecycle rõ ràng không?
- Shutdown có dừng nhận task, drain request rồi đóng client/pool đúng thứ tự không?
- Có metrics cho client count, connection creation/reuse, pool pending, body duration và socket/FD không?
- Đã chạy load/soak test so sánh reuse với client-per-request chưa?

## 20. Kết luận

HTTP client nên được quản lý như một tài nguyên dài hạn của application hoặc integration. Tạo client liên tục có thể làm tăng object/thread/pool churn, mất cơ hội tái sử dụng TCP/TLS connection, tăng socket/FD và tạo thêm tải cho downstream. Hãy dùng một client cho mỗi nhóm cấu hình ổn định, tạo request riêng cho từng operation, consume/close response body và giới hạn concurrency theo năng lực dependency.

Connection reuse phụ thuộc protocol, server và implementation; HTTP/1.1 keep-alive và HTTP/2 multiplexing giúp giảm chi phí nhưng không loại bỏ timeout, pool limit hay resource budget. Đặt deadline, quản lý executor/client theo ownership, shutdown theo lifecycle và đo connection creation/reuse cùng pool wait. Cách tổ chức này giữ chi phí kết nối ổn định khi request rate tăng và giúp service tránh tạo socket, thread hoặc client instance không cần thiết.
