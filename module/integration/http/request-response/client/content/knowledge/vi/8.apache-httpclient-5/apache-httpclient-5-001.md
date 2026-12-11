# Phân biệt Classic client, Async client và kiểu xử lý I/O

Khi triển khai HTTP client, hai lời gọi có cùng URI, phương thức và header chưa chắc tiêu thụ tài nguyên giống nhau. Trong **Apache HttpClient 5**, **Classic client** và **Async client** cùng gửi/nhận HTTP nhưng dựa trên hai mô hình I/O khác nhau. Classic sử dụng lời gọi **đồng bộ (blocking)**, thường giữ thread gọi trong lúc chờ response. Async sử dụng **non-blocking I/O và I/O reactor**, trả kết quả qua Future/callback và không yêu cầu giữ một caller thread chỉ để đợi socket.

Bài thuộc chương **Apache HttpClient 5** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trong phạm vi thiết kế HTTP client đáng tin cậy — URI, header, method, response, xác thực, timeout, retry, connection pooling, quan sát và kiểm thử lỗi mạng — hiểu mô hình I/O giúp người học chọn client đúng với kiến trúc ứng dụng, giới hạn tài nguyên và đo được nguyên nhân chậm.

**Thông điệp chính:** Async không mặc nhiên nhanh hơn Classic, và non-blocking không có nghĩa “không dùng thread” hoặc “không bao giờ quá tải”.

## 1. Tình huống thực tế: 400 lời gọi tồn kho đồng thời

Ứng dụng đặt hàng cần truy vấn số lượng hàng còn lại:

~~~http
GET /api/stocks?sku=ABC-001 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
~~~

Khi dịch vụ kho trả sau 80 ms, cả hai client có thể phục vụ tốt. Nhưng nếu kho chậm 2 giây, ứng dụng nhận 400 yêu cầu đồng thời:

- Với **Classic**, mỗi công việc gọi `execute(...)` theo kiểu đồng bộ và thường giữ một caller thread đến lúc hoàn tất hoặc timeout.
- Với **Async**, `execute(...)` trả `Future`; non-blocking transport điều phối socket, còn ứng dụng có thể xử lý công việc khác trước khi kết quả đến.
- Cả hai đều phải dùng kết nối, buffer, quota và tài nguyên phía kho. Nếu caller Async lập tức gọi `future.get()`, thread đó vẫn đứng chờ.

Các tên miền `.example` trong bài chỉ phục vụ minh họa.

## 2. Apache HttpComponents 5 gồm những gì?

Apache HttpClient 5 được xây trên Apache HttpCore 5. Cần phân biệt tầng HTTP và kiểu xử lý I/O:

| Thành phần | Vai trò |
| --- | --- |
| **HttpCore 5 Classic I/O** | Hạ tầng HTTP dựa trên stream blocking như `InputStream`/`OutputStream` |
| **HttpCore 5 NIO** | Non-blocking I/O, I/O reactor, xử lý sự kiện đọc/ghi và producer/consumer |
| **HttpClient 5 Classic** | API client đồng bộ, routing, authentication, redirect và connection manager cho blocking I/O |
| **HttpClient 5 Async** | API client bất đồng bộ, `Future`/callback, async connection manager và streaming |
| **Spring RestClient/WebClient** | API cấp cao; transport thực tế tùy request factory/connector được chọn |

Hai nhóm class thường gặp:

~~~text
org.apache.hc.client5.http.impl.classic
    HttpClients, CloseableHttpClient
org.apache.hc.client5.http.impl.async
    HttpAsyncClients, CloseableHttpAsyncClient
org.apache.hc.client5.http.impl.io
    PoolingHttpClientConnectionManager
org.apache.hc.client5.http.impl.nio
    PoolingAsyncClientConnectionManager
org.apache.hc.core5
    Timeout, FutureCallback, HttpEntity và I/O primitives
~~~

Không dùng lẫn API **HttpClient 4.x** có package `org.apache.http.*` với HttpClient **5.x** dùng `org.apache.hc.*`. Ví dụ cũ và mới có thể cùng tên lớp nhưng khác import và vòng đời response. Trong Maven, artifact chính là `org.apache.httpcomponents.client5:httpclient5`; cố định một phiên bản 5.x phù hợp dependency management của dự án và kiểm tra dependency HttpCore 5 tương ứng.

## 3. Classic: một lời gọi blocking giữ caller thread

~~~mermaid
sequenceDiagram
    participant B as Business thread
    participant C as Classic client
    participant P as Classic connection pool
    participant S as Inventory API
    B->>C: execute(GET, responseHandler)
    C->>P: Lease connection
    Note over B: Caller đang bị chặn trong execute()
    P-->>C: Cấp connection
    C->>S: Gửi request qua network
    S-->>C: Status, header, body
    C->>P: Release/reuse connection
    C-->>B: Return value hoặc exception
    B->>B: Tiếp tục nghiệp vụ
~~~

Đối với Classic, thread gọi có thể đang chờ **lấy connection từ pool**, **thiết lập TCP/TLS**, **đợi server** hoặc **đọc body**. Không phải lúc nào CPU cũng bận, nhưng thread vẫn chiếm một slot trong worker pool truyền thống.

Ví dụ servlet thread pool có 100 threads và 100 incoming requests đều gọi dịch vụ kho chậm bằng Classic `execute`: mọi thread có thể bị giữ, khiến các request tiếp theo phải xếp hàng. Tăng số thread giúp nhận thêm công việc đang chờ, nhưng không làm kho phản hồi nhanh hơn và có thể tạo áp lực lớn hơn lên upstream.

### 3.1. Code Classic sử dụng response handler

Các phiên bản HttpClient 5.x hiện đại khuyến nghị overload `execute(request, responseHandler)` vì client quản lý giải phóng entity/connection sau khi handler xử lý xong.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

public final class ClassicExample {
    public static void main(String[] args) throws IOException {
        // Chỉ tạo/đóng client tại biên của demo.
        // Ứng dụng thật cần tái sử dụng client theo vòng đời ứng dụng.
        try (CloseableHttpClient client = HttpClients.createDefault()) {
            HttpGet request = new HttpGet(
                    "https://inventory.example/api/stocks?sku=ABC-001");
            request.setHeader("Accept", "application/json");

            String json = client.execute(request, response -> {
                if (response.getCode() != 200) {
                    throw new IOException(
                            "Inventory HTTP " + response.getCode());
                }
                HttpEntity entity = response.getEntity();
                if (entity == null) {
                    throw new IOException("Missing response body");
                }
                return EntityUtils.toString(
                        entity, StandardCharsets.UTF_8);
            });
            System.out.println(json);
        }
    }
}
~~~

Đây là ví dụ API, domain `inventory.example` không phải endpoint thật. `EntityUtils.toString` thu toàn body vào memory: phù hợp JSON nhỏ, không phù hợp tải file lớn hoặc body không giới hạn. Sản phẩm thực tế phải thêm Bearer token theo request, kiểm tra JSON schema, phân loại 4xx/5xx và giới hạn timeout.

**Vì sao không ưu tiên `client.execute(request)` trả response trực tiếp?** Các overload trả `CloseableHttpResponse` trực tiếp đã được đánh dấu deprecated ở những phiên bản 5.x mới; Apache khuyến nghị response handler để tự động tiêu thụ entity và trả connection về pool. Khi dùng `executeOpen` hay streaming, người viết code chịu trách nhiệm đóng/tiêu thụ response đúng cách.

### 3.2. Khi nào Classic hợp lý?

- Ứng dụng Spring MVC/servlet, batch job hoặc xử lý nghiệp vụ tuần tự.
- Phần còn lại của hệ thống vốn dùng API blocking như JDBC truyền thống.
- Lưu lượng đồng thời được giới hạn rõ, latency upstream ổn định.
- Đội ngũ cần luồng code dễ đọc với return value và exception.

Classic là lựa chọn tốt khi quản lý thread, pool, timeout và giới hạn tải đúng cách.

## 4. Async: non-blocking I/O và completion

Async client dùng hạ tầng **non-blocking I/O**: I/O reactor đăng ký các socket, xử lý sự kiện khi có thể đọc/ghi rồi thông báo completion. Caller có thể nhận một `Future` trước khi HTTP response đến.

~~~mermaid
sequenceDiagram
    participant A as Caller
    participant C as Async client
    participant R as I/O reactor
    participant S as Inventory API
    A->>C: execute(request, callback)
    C-->>A: Trả về Future ngay
    A->>A: Tiếp tục công việc khác
    C->>R: Đăng ký xử lý I/O
    R->>S: Gửi request
    Note over R: Reactor phục vụ các socket khác
    S-->>R: Dữ liệu response sẵn sàng
    R->>C: Hoàn tất trao đổi
    C-->>A: Callback / Future completion
~~~

**Vẫn có thread**: I/O reactor, callback và logic parse/validate cần thread để chạy. Khác biệt là reactor không phải giữ một thread để ngồi chờ từng socket. Một callback blocking có thể làm ảnh hưởng nhiều request khác nếu chạy trên thread xử lý I/O/completion.

### 4.1. Code Async với Simple API và FutureCallback

Vòng đời chuẩn: **tạo client → `start()` → gửi request → xử lý Future/callback → đóng khi không còn công việc**.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.apache.hc.client5.http.async.methods.SimpleHttpResponse;
import org.apache.hc.client5.http.async.methods.SimpleRequestBuilder;
import org.apache.hc.client5.http.impl.async.CloseableHttpAsyncClient;
import org.apache.hc.client5.http.impl.async.HttpAsyncClients;
import org.apache.hc.core5.concurrent.FutureCallback;

public final class AsyncExample {
    public static void main(String[] args) throws Exception {
        try (CloseableHttpAsyncClient client =
                     HttpAsyncClients.createDefault()) {
            client.start();

            CountDownLatch done = new CountDownLatch(1);
            Future<SimpleHttpResponse> pending = client.execute(
                    SimpleRequestBuilder
                            .get("https://inventory.example/api/stocks?sku=ABC-001")
                            .setHeader("Accept", "application/json")
                            .build(),
                    new FutureCallback<SimpleHttpResponse>() {
                        @Override
                        public void completed(SimpleHttpResponse response) {
                            try {
                                System.out.println(
                                        "HTTP status " + response.getCode());
                                System.out.println(response.getBodyText());
                            } finally {
                                done.countDown();
                            }
                        }

                        @Override
                        public void failed(Exception exception) {
                            try {
                                System.err.println(
                                        "Request failed: " + exception.getClass());
                            } finally {
                                done.countDown();
                            }
                        }

                        @Override
                        public void cancelled() {
                            done.countDown();
                        }
                    });

            // Chỉ block main để demo không thoát quá sớm.
            if (!done.await(5, TimeUnit.SECONDS)) {
                pending.cancel(true);
                throw new IllegalStateException("Demo deadline exceeded");
            }
        }
    }
}
~~~

`SimpleHttpResponse` là API **buffered** phù hợp response tương đối nhỏ. Callback `completed` có thể nhận HTTP 400/503 nếu trao đổi HTTP kết thúc bình thường; lỗi status là việc **ứng dụng phải phân loại**, không mặc định chuyển thành `failed`. `failed` báo lỗi thực thi request như kết nối hỏng, TLS lỗi hoặc timeout. `cancelled` là nhánh hủy.

Ví dụ dùng `CountDownLatch.await()` ở thread `main` để minh họa vòng đời, **không phải cách dùng Async bên trong event loop hoặc controller reactive**. Trong production, chuyển completion thành `CompletableFuture` hoặc tín hiệu bất đồng bộ phù hợp; không `get()`/`join()` ngay sau `execute(...)` nếu mục tiêu là giải phóng caller thread.

### 4.2. Simple API và streaming API

| API | Đặc điểm | Khi nào chọn |
| --- | --- | --- |
| `SimpleHttpRequest` + `SimpleHttpResponse` | Dễ sử dụng; body thường được buffer trong memory | REST JSON nhỏ/vừa, bắt đầu với Async |
| `AsyncRequestProducer` + `AsyncResponseConsumer<T>` | Cơ chế producer/consumer bất đồng bộ, có thể xử lý dữ liệu theo luồng | Tải file lớn, streaming, kiểm soát buffer/backpressure |
| `Future<T>` / `FutureCallback<T>` | Biểu diễn kết quả hoàn tất/thất bại/hủy | Điều phối nhiều HTTP calls không chặn caller |

**Không phải API nào có chữ Async cũng streaming.** Nếu mỗi request dùng Simple API và body 20 MB, 100 request đồng thời vẫn có thể tạo lượng dữ liệu buffered rất lớn.

## 5. Bảng so sánh Classic và Async

| Tiêu chí | Classic | Async |
| --- | --- | --- |
| Client chính | `CloseableHttpClient` | `CloseableHttpAsyncClient` |
| Tạo mặc định | `HttpClients.createDefault()` | `HttpAsyncClients.createDefault()` |
| Gọi request | `execute(request, handler)` | `execute(request, callback)` |
| Giá trị trả về | Kết quả đồng bộ / exception | `Future`; kết quả qua callback |
| Mô hình I/O | Blocking, stream-based | Non-blocking, I/O reactor |
| Caller khi mạng chậm | Thường bị giữ | Có thể tiếp tục công việc khác |
| Connection manager | `PoolingHttpClientConnectionManager` | `PoolingAsyncClientConnectionManager` |
| Body response | Handler, entity, stream blocking | Simple buffered hoặc async streaming |
| HTTP/2 | Classic thường dùng HTTP/1.1 | Async phù hợp HTTP/2 multiplexing khi cấu hình/hỗ trợ |
| Khi quá tải | Thiếu caller threads, pool connections | Nhiều Future in-flight, pool wait, buffer, reactor/worker lag |
| Độ phức tạp | Dễ theo dõi thứ tự xử lý | Phải quản lý callback, hủy, backpressure, concurrency |

**Không suy ra một async client luôn sử dụng HTTP/2 hoặc luôn ít socket hơn.** Với HTTP/1.1, nhiều request đồng thời có thể vẫn cần nhiều connection; HTTP/2 cho phép multiplex stream nhưng có giới hạn riêng.

## 6. Quan hệ giữa thread, request, Future và connection

Đây là bốn tài nguyên khác nhau:

- **Thread** chạy mã Java. Trong Classic, thread gọi thường block ở `execute`. Trong Async, I/O reactor theo dõi nhiều socket nhưng callback, parse JSON và xử lý nghiệp vụ vẫn cần thread.
- **Connection** là kết nối mạng do connection manager quản lý. Một kết nối HTTP/1.1 thường phục vụ một trao đổi đang chờ response trong cách dùng phổ biến; HTTP/2 có thể multiplex nhiều stream.
- **HTTP request** là thao tác logic gửi đến server. Một request có thể phải đợi connection; retry có thể tạo thêm một attempt cho cùng tác vụ nghiệp vụ.
- **Future/callback** đại diện cho kết quả sẽ đến. Hàng nghìn Future pending vẫn sử dụng memory, closure và các tài nguyên liên quan; không hề miễn phí.

~~~mermaid
flowchart TD
    A["N yêu cầu nghiệp vụ"] --> B["Admission / bulkhead / deadline"]
    B --> C{"Chọn client?"}
    C -->|Classic| D["Caller threads chạy execute() và có thể chờ I/O"]
    C -->|Async| E["Caller nhận Future; I/O reactor quản lý socket"]
    D --> F["Classic connection pool"]
    E --> G["Async connection pool"]
    F --> H["TCP/TLS và upstream"]
    G --> H
    H --> I["HTTP response hoặc lỗi"]
    I --> J["Decode / validation / business result"]
~~~

Một quan hệ gần đúng trong trạng thái ổn định là **Little's Law**:

\[
L \approx \lambda \times W
\]

Với `L` là số lời gọi đang ở hệ thống trung bình, `λ` là tốc độ lời gọi mỗi giây và `W` là thời gian trung bình của một lời gọi tính bằng giây.

| Trường hợp | Lưu lượng | Thời gian một lời gọi | Số lời gọi in-flight trung bình (xấp xỉ) |
| --- | ---: | ---: | ---: |
| Kho phản hồi nhanh | 200/s | 0,1 s | 20 |
| Kho chậm | 200/s | 0,5 s | 100 |
| Kho rất chậm | 200/s | 2,0 s | 400 |

Classic blocking có thể giữ khoảng một caller thread cho mỗi lời gọi đang chờ nếu ứng dụng sử dụng thread truyền thống theo mô hình một request/một thread. Async không nhất thiết tăng caller threads tương ứng, nhưng connection/stream, buffer, pending work và upstream concurrency vẫn tăng. Đây là lý do phải **giới hạn số công việc in-flight**, ngay cả với Async.

## 7. Connection pool của hai mô hình không dùng chung loại

~~~text
Classic:
  CloseableHttpClient
     -> PoolingHttpClientConnectionManager
     -> Blocking HTTP connections

Async:
  CloseableHttpAsyncClient
     -> PoolingAsyncClientConnectionManager
     -> Non-blocking connections / I/O reactor
~~~

Cả hai manager có cơ chế reuse connection khi còn hợp lệ, quản lý số kết nối **tổng** và **theo route**. Route có thể phụ thuộc đích, proxy và đường truyền, nên không luôn đồng nhất với tên host. Pool connection không phải pool thread và không phải cache response.

### 7.1. Ví dụ Classic pool với timeout tường minh

Ví dụ cấu hình Apache HttpClient 5.2+ (kiểm tra API khi sử dụng một nhánh phiên bản 5.x khác):

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(1))
        .setSocketTimeout(Timeout.ofSeconds(3))
        .build();

PoolingHttpClientConnectionManager pool =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(400))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(pool)
        .setDefaultRequestConfig(requestConfig)
        .disableRedirectHandling()
        .build();

// Trong ứng dụng thực: client là dependency sống lâu,
// dùng chung giữa các request; đóng lúc ứng dụng dừng.
~~~

Ba timeout không thay thế nhau:

1. `connectionRequestTimeout`: chờ **lease connection từ pool**.
2. `connectTimeout`: thiết lập **kết nối mới**, có các giai đoạn transport tùy implementation.
3. `responseTimeout` và socket timeout: kiểm soát những phần **chờ phản hồi hoặc đọc I/O**; ngữ nghĩa chính xác phụ thuộc client/HTTP protocol.

Ví dụ dùng `ConnectionConfig` cho connect timeout vì API `RequestConfig.Builder.setConnectTimeout` đã bị deprecated ở các nhánh HttpClient 5.x mới. Đối với HTTP/2 có multiplexing, một số response timeout có thể không được hỗ trợ giống HTTP/1.1; cần xem tài liệu của transport và vẫn đặt deadline nghiệp vụ ở tầng trên.

### 7.2. Async connection pool

~~~java
import org.apache.hc.client5.http.impl.nio.PoolingAsyncClientConnectionManager;
import org.apache.hc.client5.http.impl.nio.PoolingAsyncClientConnectionManagerBuilder;
import org.apache.hc.client5.http.impl.async.CloseableHttpAsyncClient;
import org.apache.hc.client5.http.impl.async.HttpAsyncClients;

PoolingAsyncClientConnectionManager asyncPool =
        PoolingAsyncClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

CloseableHttpAsyncClient asyncClient = HttpAsyncClients.custom()
        .setConnectionManager(asyncPool)
        .disableRedirectHandling()
        .build();

asyncClient.start();

// Chia sẻ asyncClient; chờ/hủy in-flight theo policy
// và đóng client khi ứng dụng shutdown.
~~~

Chỉ tạo Classic hoặc Async pool theo nhu cầu kiến trúc, không cần tạo cả hai cho một endpoint. Các giá trị **80** kết nối tổng và **20** kết nối mỗi route chỉ để minh họa API: không phải cấu hình mặc định hay khuyến nghị chung. Nếu dùng HTTP/2, **số connection không đồng nhất với số request đồng thời** do multiplexing.

### 7.3. Cần thêm giới hạn in-flight ngoài pool

Giới hạn connection pool không nhất thiết hạn chế số Future pending, số request đã được tạo hoặc chiều dài hàng chờ của ứng dụng. Một gateway có thể nhận 10.000 request và để chúng cùng chờ pool, gây tăng memory và deadline vượt mức.

Nên giới hạn:

- Số lời gọi **đang xử lý** tới từng dependency (bulkhead/semaphore hoặc cơ chế admission control).
- Chiều dài và thời gian chờ trước khi được phép thực thi; từ chối sớm khi không có năng lực.
- Số lần retry, backoff/jitter và deadline tổng.
- Rate limit theo quota upstream, tách khỏi giới hạn số kết nối.
- Với Async, cơ chế acquire quota **không blocking**: không gọi `Semaphore.acquire()` hoặc `Thread.sleep()` ngay trong I/O callback.

## 8. HTTP/1.1 và HTTP/2 có ảnh hưởng thế nào?

**HTTP/1.1** dùng keep-alive để tái sử dụng kết nối giữa các request. Thông thường một HTTP/1.1 connection phục vụ một request đang đợi response tại một thời điểm; pipelining có thể tồn tại nhưng không phải cách dùng mặc định cho mọi client.

**HTTP/2** chia một TCP connection thành nhiều stream logic. Nó cho phép multiplex nhiều request/response cùng lúc, nhưng vẫn chịu giới hạn concurrent streams, flow control, năng lực server và các vấn đề truyền tải ở tầng TCP.

Apache HttpClient 5 **Async/NIO** là nền tảng cho HTTP/2 và streaming/multiplexing; Classic chủ yếu được sử dụng cho HTTP/1.1 blocking. Khi cần HTTP/2, phải cấu hình transport thích hợp và bảo đảm dependency, TLS/ALPN, proxy và server hỗ trợ. Không mặc nhiên nghĩ `HttpAsyncClients.createDefault()` luôn đàm phán HTTP/2 trong mọi môi trường.

| Nhận định | Đánh giá | Lý do |
| --- | --- | --- |
| “Async luôn dùng HTTP/2” | Sai | Async có thể hoạt động bằng HTTP/1.1 tùy cấu hình |
| “Classic luôn tạo thread riêng cho mỗi socket” | Sai | Thread gọi thực thi blocking request; thread/connection không cố định 1:1 |
| “HTTP/2 có thể mang nhiều request trên một connection” | Đúng, có giới hạn | Multiplexing chịu giới hạn stream và flow control |
| “HTTP/2 loại bỏ tất cả nghẽn mạng” | Sai | Server, TCP packet loss và flow control vẫn tác động |
| “Non-blocking I/O khiến JSON parsing không tốn CPU” | Sai | Decode và validation vẫn chạy trên thread |

## 9. Vì sao callback blocking nguy hiểm với Async?

Một lỗi thường gặp: nhận callback HTTP rồi thực hiện JDBC đồng bộ hoặc xử lý CPU nặng ngay ở đó.

~~~java
// Ví dụ ANTI-PATTERN: client, request và
// legacyJdbcCall là các biến/hàm giả định đã tồn tại.
client.execute(request, new FutureCallback<SimpleHttpResponse>() {
    @Override
    public void completed(SimpleHttpResponse response) {
        legacyJdbcCall(response.getBodyText()); // Có thể block 1 giây!
    }

    @Override
    public void failed(Exception ex) {
        // Ghi nhận lỗi và hoàn tất workflow phù hợp.
    }

    @Override
    public void cancelled() {
        // Dọn trạng thái workflow phù hợp.
    }
});
~~~

Callback có thể thực thi trên thread hoàn tất giao dịch hoặc liên quan đến I/O dispatch; không được giả định có thể block vô hạn. Nếu chạy trên I/O dispatch thread, một lời gọi JDBC chậm có thể trì hoãn việc xử lý sự kiện của nhiều socket khác.

~~~text
Async HTTP completion
       |
       +-- Kiểm tra status, kích hoạt completion ngắn gọn
       |
       +-- Đưa tác vụ CPU/blocking sang bounded worker executor
               |
               +-- JSON mapping lớn / JDBC / business logic
               |
               +-- Trả kết quả về application flow
~~~

Khi phải chuyển công việc, dùng executor có giới hạn thread, queue và thời gian chờ. `CompletableFuture.thenApplyAsync(..., executor)` có thể giúp tách bước xử lý; không tạo thread mới vô hạn trong mỗi callback. Nếu hệ thống đích hỗ trợ async API thật, ưu tiên tránh blocking ngay từ thiết kế thay vì chuyển mọi vấn đề sang pool khác.

**Backpressure** cũng không tự xuất hiện chỉ vì dùng Async. Simple API buffer toàn response; streaming API giúp ứng dụng kiểm soát tốc độ tiêu thụ dữ liệu. Giới hạn số request in-flight và kích thước body vẫn là việc riêng cần thiết.

## 10. Timeout, cancellation và retry phải được thiết kế ở tầng nghiệp vụ

Cả Classic và Async đều có thể gặp DNS lỗi, TCP reset, TLS handshake lỗi, HTTP 429/503 và server chậm. Khác nhau chủ yếu là **cách báo kết quả**:

| Tình huống | Classic | Async | Quy tắc chung |
| --- | --- | --- | --- |
| HTTP 200 + body hợp lệ | Handler nhận response và return | Callback completed / Future hoàn tất | Parse/validate và trả dữ liệu |
| HTTP 400/401 | Handler nhận status lỗi | Có thể callback completed với HTTP response | Không coi status thành exception mạng |
| HTTP 429/503 | Có HTTP response | Có HTTP response | Retry chỉ khi an toàn, có ngân sách, theo `Retry-After` nếu hợp lệ |
| TLS/connection error | `IOException` trong `execute` | Future exceptional / callback `failed` | Báo đúng nguyên nhân và pha lỗi |
| Timeout | Exception trên caller | Future/callback nhận lỗi hoặc hủy | Dừng đúng hạn; có thể chưa biết server đã xử lý chưa |
| Caller hủy | Interrupt/cancel tùy cách dùng | `Future.cancel` / callback cancelled theo implementation | Dọn resource; không bảo đảm server rollback |

### 10.1. Một deadline tổng thể

Ví dụ nghiệp vụ chỉ có 4 giây:

~~~text
0,0s  Nhận yêu cầu
0,3s  Lấy suất gọi upstream và chờ connection
1,8s  Attempt #1 -> HTTP 503
2,1s  Backoff 0,3 giây
3,5s  Attempt #2 -> HTTP 200
3,8s  Decode và validation hoàn thành
4,0s  Hạn cuối trả kết quả
~~~

Đặt response timeout 3 giây cho **mỗi** attempt không tự đảm bảo nghiệp vụ xong trong 4 giây. Deadline phải bao gồm chờ admission/connection, connect, response, decode, backoff và toàn bộ retry. Trước mỗi lần thử phải tính lại thời gian còn lại, và dừng nếu không đủ ngân sách.

### 10.2. POST timeout: kết quả không xác định

~~~text
Client gửi POST /reservations
           |
           v
Server nhận request và commit reservation
           |
           v
Response bị mất / socket reset
           |
           v
Client nhận timeout nhưng server đã tạo reservation
~~~

**Timeout không chứng minh server chưa thực hiện request.** Với GET thuần đọc, retry hữu hạn có thể hợp lý. Với POST có tác dụng phụ, chỉ gửi lại khi server hỗ trợ `Idempotency-Key` với cam kết rõ ràng, hoặc ứng dụng có quy trình tra cứu/đối soát trạng thái trước khi thử lại. Với mỗi thao tác nghiệp vụ, dùng **cùng idempotency key qua các attempt** nếu contract cho phép.

Retry không điều khiển sẽ tạo thêm HTTP attempts đúng lúc upstream đang lỗi, làm tăng connection pool contention, pending Futures hoặc threads chờ. Cần exponential backoff có trần, jitter, max attempts, limit in-flight và circuit breaker/bulkhead khi phù hợp.

## 11. Vòng đời client và giải phóng tài nguyên

**Classic:** tạo `CloseableHttpClient` một lần trong scope của ứng dụng hoặc dependency; chia sẻ giữa nhiều request. Handler `execute(..., HttpClientResponseHandler)` giúp tiêu thụ entity và trả connection. Khi cần streaming thủ công, đọc/đóng response stream đúng cách và không giữ connection vô hạn. Đóng client sau khi ứng dụng không còn request sử dụng.

**Async:** tạo `CloseableHttpAsyncClient` một lần; thường phải gọi `start()` trước khi gửi. Khi shutdown, ngừng nhận công việc mới, cho Future/callback in-flight hoàn tất hoặc hủy theo deadline, rồi `close()` client và resource mà ứng dụng thực sự sở hữu.

Nếu nhiều client được cấu hình chia sẻ cùng connection manager, cần xác định rõ **ai sở hữu manager**; đóng manager khi client khác còn dùng có thể làm hỏng request đang chạy. Tương tự, executor dùng chung không nên bị shutdown bởi một gateway đã kết thúc trước những gateway khác.

## 12. Liên hệ với Spring RestClient và WebClient

- **Spring RestClient** là API đồng bộ; khi chọn `HttpComponentsClientHttpRequestFactory` với Apache HttpClient 5, tầng transport thường dựa vào **Classic**. Dù có pooling, thread gọi `RestClient.retrieve()` vẫn đợi kết quả.
- **Spring WebClient** là API reactive; nhiều cấu hình Spring dùng **Reactor Netty** làm transport. Chọn WebClient không tự động có nghĩa đang sử dụng Apache Async client.
- Một ứng dụng Spring MVC có thể sử dụng Apache Async client trực tiếp; nếu controller gọi `future.get()` để trả kết quả thì servlet thread vẫn bị giữ.
- Một ứng dụng WebFlux có thể bị nghẽn nếu chạy Apache Classic `execute` trên event-loop thread. Phải đưa tác vụ blocking sang scheduler phù hợp hoặc chọn async transport.

Chọn thư viện theo **mô hình thực thi và cách tầng ứng dụng nhận kết quả**, thay vì chỉ dựa vào tên hoặc cú pháp API. Trường hợp nghiệp vụ đồng bộ và tải có giới hạn không nhất thiết phải chuyển sang Async; trường hợp nhiều kết nối chờ lâu có thể hưởng lợi từ non-blocking I/O nếu giới hạn và callbacks được quản lý đúng.

## 13. Quan sát để biết nút thắt ở đâu

Chỉ đo tổng thời gian gọi API sẽ khó phân biệt nghẽn thread, chờ pool, mạng chậm hay callback bị block.

| Tín hiệu | Classic thường cần | Async thường cần |
| --- | --- | --- |
| Thread | Active caller threads, thread dump, executor queue | I/O reactor lag, blocked callback, worker executor queue |
| Connection pool | Leased, available, pending, max per route | Active/idle/pending, multiplexing nếu HTTP/2 |
| Timing | Chờ lease, connect, response, decode | Chờ lease, connect, response, completion, decode |
| HTTP | Status 2xx/4xx/5xx, IOException, timeouts | Status, failed/cancelled Future, timeouts |
| Retry | Số attempts và threads chờ | Số attempts và pending Futures |
| Memory | Response buffering, thread stacks | Buffered body, pending requests/callback closures |

Ghi log/metric theo **dependency, method, route mẫu, status hoặc nhóm lỗi, attempt, thời gian**; không gắn từng SKU/user ID vào nhãn metric có cardinality cao. Không đưa Bearer token, cookie, body nhạy cảm hoặc full URI chứa thông tin riêng tư vào logs/traces.

Một trace minh họa:

~~~text
order.place                       0.0–2.8s
  inventory.pool_acquire          0.0–0.4s
  inventory.http attempt=1        0.4–1.6s  -> 503
  inventory.backoff               1.6–1.8s
  inventory.http attempt=2        1.8–2.6s  -> 200
  inventory.decode                2.6–2.8s
~~~

Nếu chờ pool 400 ms, tăng pool có thể giảm thời gian chờ **chỉ khi upstream đủ năng lực**. Nếu upstream đang chậm hoặc trả 503, tăng concurrency có thể làm lỗi nặng hơn. Cần đối chiếu pool metrics với throughput, upstream latency và error rate.

## 14. Ma trận kiểm thử dưới tải và mạng bất thường

Dùng mock HTTP server hoặc môi trường thử nghiệm có kiểm soát phản hồi, độ trễ, đóng kết nối và lỗi TLS. Khi đo pool hay I/O reactor, cần integration test qua HTTP transport thật; unit test giả lập completion không chứng minh đặc tính mạng.

| Ca thử | Giả lập | Điều cần chứng minh |
| --- | --- | --- |
| GET cơ bản | 200 JSON hợp lệ | Classic trả kết quả, Async completed; body được parse/validate |
| Server chậm | 200 sau 2 giây | Classic caller chờ; Async caller có thể tiếp tục |
| 404 | Server trả HTTP response 404 | 404 là status, không mặc định là lỗi kết nối |
| 503 rồi 200 | Hai response kế tiếp | Retry hữu hạn, có backoff/deadline |
| Pool bão hòa | Giảm pool, tăng request song song | Classic thread chờ lease; Async pending request được giới hạn |
| Callback blocking | Gọi JDBC giả lập trong callback | Phát hiện reactor/completion lag; cải thiện khi chuyển executor |
| Body lớn | Trả response nhiều MB | Không buffer vô hạn; chọn streaming đúng cơ chế |
| Socket reset | Đóng TCP giữa response | Classic exception; Async failed/exceptional completion |
| Timeout | Server không gửi dữ liệu đúng hạn | Không giữ thread/connection/Future vô hạn |
| TLS lỗi | Chứng chỉ test không tin cậy | Client từ chối; không tắt TLS verification |
| POST mất response | Commit rồi ngắt kết nối | Không tạo thao tác trùng khi retry theo contract |
| HTTP/2 | Server có khả năng multiplex | Kiểm tra giao thức thực, không suy luận từ tên client |
| Shutdown | Dừng lúc có in-flight | Client/resource được giải phóng đúng; cancellation được xử lý |

### Bài thực hành

**Đề bài:** xây dựng `InventoryGatewayClassic` và `InventoryGatewayAsync` cùng thực hiện `getAvailableStock(sku)`. Giữ nguyên HTTP contract, JSON schema, xác thực và quy tắc lỗi để so sánh **mô hình I/O**.

1. Tạo Classic client dùng chung với pooling manager và response handler; không tạo client mới cho mỗi request.
2. Tạo Async client dùng chung, gọi `start()` theo vòng đời; cung cấp phương thức trả `Future` hoặc abstraction async mà tầng gọi không cần chặn.
3. Gửi 20, 100 và 300 GET đồng thời với server mock có độ trễ 50 ms, 500 ms và 2 giây.
4. Đo p50/p95 latency, active caller threads, số request đang chờ, pool leased/available/pending, CPU và memory.
5. Tạo một callback blocking giả lập trong môi trường test, so sánh trước/sau khi chuyển sang executor có giới hạn.
6. Thử JSON lớn để so sánh Async Simple API với streaming API phù hợp.
7. Kiểm thử 429, 503, connection reset và timeout; chứng minh deadline và retry không khuếch đại quá tải.
8. Thêm POST giữ hàng với idempotency key nếu upstream hỗ trợ; giả lập response bị mất sau commit và xác minh không tạo dữ liệu trùng.
9. Dừng client khi còn in-flight requests để kiểm tra cleanup.

| Kịch bản | Client | Đồng thời | Caller threads chờ | Pool pending | p95 latency | Lỗi/timeout |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Nhanh | Classic | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* |
| Nhanh | Async | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* |
| Chậm | Classic | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* |
| Chậm | Async | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* |
| Pool bão hòa | Classic | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* |
| Pool bão hòa | Async | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* |

**Tiêu chí hoàn thành:** giải thích được vì sao Classic giữ caller thread, Async cho phép caller tiếp tục khi transport theo dõi socket, và vì sao cả hai vẫn cần pooling, timeout, deadline, retry an toàn, giới hạn đồng thời và quan sát. So sánh bằng số liệu đo thay vì khẳng định Async mặc định nhanh hơn.

## 15. Câu hỏi tự kiểm tra

1. Vì sao một request Async đang chờ 2 giây vẫn tiêu thụ tài nguyên dù caller thread không đứng chờ?
2. `future.get()` ngay sau `execute(...)` làm thay đổi hành vi của thread gọi như thế nào?
3. Classic và Async có thể sử dụng cùng instance `PoolingHttpClientConnectionManager` không? Vì sao?
4. Callback `completed` nhận HTTP 503 có đồng nghĩa thư viện bị lỗi I/O không?
5. Có thể có nhiều request đồng thời trên một kết nối HTTP/2 không? Giới hạn nào còn tồn tại?
6. Vì sao callback chạy JDBC đồng bộ gây nguy cơ chậm lan truyền?
7. Tại sao pool 20 connections không đồng nghĩa hệ thống chỉ có 20 Future in-flight?
8. Kết nối bị reset sau POST có chứng minh server chưa thực hiện thao tác không?
9. Khi nào Classic phù hợp hơn và khi nào Async có lợi thế thực chất?
10. Vì sao tăng `maxConnTotal` mà không đo upstream capacity có thể làm tăng 429/503?

## 16. Nguồn tham khảo chính thức

- [Apache HttpClient 5 — Async examples](https://hc.apache.org/httpcomponents-client-5.6.x/examples-async.html): ví dụ Async, streaming, HTTP/1.1 và HTTP/2.
- [Apache HttpClient 5 — Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): pool Classic/Async, per-route và total limits.
- [Apache HttpClient 5 — CloseableHttpClient API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/CloseableHttpClient.html): response handler và giải phóng connection.
- [Apache HttpClient 5 — CloseableHttpAsyncClient API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/async/CloseableHttpAsyncClient.html): Future, callback và async producer/consumer.
- [Apache HttpClient 5 — RequestConfig.Builder](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html): các loại timeout.

Các liên kết thuộc nhánh tài liệu 5.6.x; khi áp dụng ví dụ vào dự án dùng nhánh 5.x khác, cần đối chiếu version và API chính xác của dependency.
