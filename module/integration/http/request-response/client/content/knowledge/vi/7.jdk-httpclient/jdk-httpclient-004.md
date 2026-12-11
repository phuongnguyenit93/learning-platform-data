# Gửi đồng bộ bằng `HttpClient.send()` và xử lý `InterruptedException`

## 1. Mục tiêu và bối cảnh

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, mục tiêu là thiết kế HTTP client tin cậy cho tích hợp dịch vụ: tạo URI/header/phương thức, nhận response, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Bài thuộc chương **JDK HttpClient**, tập trung vào một điểm dễ sai khi vận hành: **gọi đồng bộ bằng `send()` có thể bị gián đoạn, và `InterruptedException` phải được xử lý đúng hợp đồng hủy công việc của Java**.

Sau bài này, bạn có thể:

- Viết lời gọi HTTP đồng bộ bằng `java.net.http.HttpClient.send()` với request timeout và xử lý status code rõ ràng.
- Phân biệt HTTP status 4xx/5xx, lỗi mạng `IOException`, timeout và `InterruptedException`.
- Chọn giữa **truyền tiếp** `InterruptedException` và **khôi phục interrupt flag** khi đổi sang loại lỗi khác.
- Hiểu giới hạn của thao tác hủy: ngắt thread không đảm bảo request chưa tới server hoặc tác dụng phụ đã được hoàn tác.
- Kiểm thử trường hợp server phản hồi chậm và thread bị interrupt khi đang chờ `send()`.

API sử dụng trong bài có từ **Java 11** (`java.net.http`); các ví dụ tương thích với ứng dụng Java hiện đại, bao gồm Java 21.

## 2. `send()` thực sự làm gì?

Đường đi phổ biến của một HTTP call:

```mermaid
sequenceDiagram
    participant A as Luồng ứng dụng
    participant C as JDK HttpClient
    participant S as Dịch vụ HTTP
    A->>C: send(request, BodyHandler)
    Note over A,C: Luồng gọi bị chặn trong send()
    C->>S: Kết nối / gửi yêu cầu
    S-->>C: Status, headers, body
    C-->>A: HttpResponse<T>
    Note over A: Tiếp tục xử lý status và dữ liệu
```

Ví dụ chữ ký quan trọng:

```java
<T> HttpResponse<T> send(
        HttpRequest request,
        HttpResponse.BodyHandler<T> responseBodyHandler
) throws IOException, InterruptedException;
```

**`send()` là thao tác chặn (blocking).** Luồng đang gọi không tiếp tục câu lệnh sau `send()` cho đến khi phương thức trả về hoặc ném exception. Với `BodyHandlers.ofString()`, kết quả chỉ sẵn sàng khi body đã được đọc và chuyển thành chuỗi. Với `BodyHandlers.ofInputStream()`, `send()` có thể trả về khi có response headers trong lúc stream body vẫn còn đang được đọc ở giai đoạn sau; caller phải đóng stream đúng cách.

`HttpClient` nên được **tái sử dụng** cho nhiều yêu cầu để tận dụng connection pooling, keep-alive, TLS và kết nối HTTP/2 khi khả dụng. `HttpRequest` là mô tả bất biến của một request sau khi gọi `build()`. Một lần gọi `send()` có thể sử dụng một kết nối đã được mở trước đó, vì vậy connect timeout không bảo vệ được mọi giai đoạn của request.

Các trường hợp kết thúc cần phân biệt:

| Kết quả | Ý nghĩa với ứng dụng |
|---|---|
| Trả về `HttpResponse<T>`, status 2xx | Đã nhận được response HTTP; kiểm tra body theo hợp đồng API. |
| Trả về `HttpResponse<T>`, status 4xx/5xx | Server **đã trả HTTP response**; `send()` không tự động ném exception chỉ vì status không phải 2xx. |
| Ném `HttpTimeoutException` | Đã vượt giới hạn thời gian của request; đây là nhánh lỗi I/O, không phải status HTTP. |
| Ném `IOException` | Không hoàn thành trao đổi HTTP vì lỗi I/O, DNS, kết nối, TLS hoặc lỗi liên quan; cần giữ nguyên nguyên nhân cụ thể. |
| Ném `InterruptedException` | Luồng gọi bị interrupt trong lúc chờ; đây là tín hiệu **điều khiển/hủy công việc**, không phải bằng chứng server phản hồi lỗi. |

## 3. Ví dụ gọi đồng bộ: tạo client, request và đọc phản hồi

Đoạn mã dùng `GET /orders/42` để minh họa. URL là địa chỉ mẫu; khi triển khai, thay bằng upstream thật và tạo/encode URI từ dữ liệu tin cậy. Tầng giao tiếp trả về cả status lẫn body để tầng nghiệp vụ tự phân loại.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class OrderHttpGateway {
    // Tái sử dụng client trong suốt vòng đời ứng dụng.
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public record RawResult(int statusCode, String body) {}

    public RawResult getOrder(URI uri, String bearerToken)
            throws IOException, InterruptedException {
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("Upstream must use HTTPS");
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + bearerToken)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        return new RawResult(response.statusCode(), response.body());
    }
}
```

Những lựa chọn có chủ đích trong ví dụ:

1. `connectTimeout(2s)` giới hạn giai đoạn kết nối mới; `request.timeout(5s)` giới hạn thời gian cho request theo semantics của JDK. Với nhiều attempt/retry, ứng dụng vẫn cần **deadline tổng**.
2. `followRedirects(NEVER)` giúp chương trình chủ động quyết định khi upstream trả 3xx, tránh tự động chuyển Authorization sang đích khác mà chưa đánh giá chính sách bảo mật.
3. `send()` được gọi trong phương thức khai báo `throws IOException, InterruptedException`. Đây là cách đơn giản và đúng nếu caller có khả năng xử lý hủy công việc.
4. `RawResult` giữ nguyên status: HTTP 404 hoặc 503 là response hợp lệ về mặt giao thức; quy tắc retry, mapping lỗi phải được áp dụng riêng.
5. Token được truyền qua header của request; **không in token ra log**. Trong thực tế, cần kiểm tra host cho phép (allowlist) và không ghép URI thô từ input chưa encode.

**Lưu ý về bộ nhớ:** `ofString()` giữ body trong bộ nhớ. Với response lớn hoặc streaming, sử dụng `BodyHandlers.ofInputStream()` / `ofFile()` và xử lý đóng stream/tài nguyên; khi đã rời khỏi `send()`, hoạt động đọc stream có thể có lỗi riêng và không còn là cùng đoạn chờ mà `send()` kiểm soát.

## 4. `InterruptedException` là gì và xuất hiện khi nào?

Mỗi `Thread` trong Java có một **interrupt flag**. Một thread khác có thể gọi `thread.interrupt()` để yêu cầu thread đang chạy dừng hoặc rời khỏi một thao tác có khả năng chặn. Các API blocking như `Thread.sleep()`, `Object.wait()` và `HttpClient.send()` có thể báo sự kiện này bằng `InterruptedException`.

Ví dụ trong ứng dụng tích hợp:

- Một tác vụ trong `ExecutorService` bị hủy bằng `Future.cancel(true)`; thread chạy tác vụ được yêu cầu interrupt.
- Ứng dụng shutdown và yêu cầu các worker ngừng chờ I/O.
- Timeout/deadline ở một tầng điều phối khiến luồng gọi phải kết thúc.
- Luồng bị interrupt trước hoặc trong khi `send()` đang đợi hoàn thành.

Ngắt **không phải lệnh “kill thread”** và không phải rollback ở dịch vụ đích. Nó là tín hiệu hợp tác; code xử lý phải dừng đúng cách hoặc truyền tín hiệu cho tầng trên. Một lần gọi HTTP đang ở giai đoạn gửi body/đợi response có thể đã tạo tác dụng phụ ở server trước khi thread nhận `InterruptedException`.

Theo hợp đồng của JDK HttpClient, khi `send()` bị interrupt, implementation mặc định **cố gắng hủy HTTP exchange** và ném `InterruptedException`. Việc hủy có thể không tức thời; kết nối có thể bị đóng hoặc stream HTTP/2 có thể bị reset, tùy tình huống. **Không được suy luận rằng request chắc chắn chưa được server xử lý.**

### 4.1. Vì sao cần quan tâm interrupt flag?

Hai API khác nhau rõ rệt:

```java
Thread.currentThread().isInterrupted(); // Chỉ đọc flag; không xóa.
Thread.interrupted();                   // Đọc VÀ xóa flag của thread hiện tại.
Thread.currentThread().interrupt();     // Đặt lại flag của thread hiện tại.
```

Nhiều thao tác blocking **xóa interrupt flag khi ném `InterruptedException`**. Nếu ứng dụng bắt exception, không truyền tiếp và không đặt lại flag, tầng điều phối có thể mất tín hiệu dừng. Ví dụ một worker trong pool có thể tiếp tục xử lý request kế tiếp dù tác vụ hiện tại đã được yêu cầu hủy.

**Quy tắc thực hành:** Nếu bắt `InterruptedException` và không truyền nó tiếp theo đúng chữ ký, hãy gọi `Thread.currentThread().interrupt()` trước khi kết thúc nhánh xử lý hoặc chuyển sang exception khác. Không dùng `Thread.interrupted()` chỉ để “kiểm tra xem có bị interrupt không”, vì lệnh đó xóa flag.

### 4.2. Hai cách xử lý đúng: truyền tiếp hoặc khôi phục flag

**Cách A — Truyền tiếp cho caller:** Dùng khi tầng hiện tại khai báo `throws InterruptedException`, như `getOrder()` ở trên.

```java
public OrderHttpGateway.RawResult readOrder(
        OrderHttpGateway gateway, URI uri, String token
) throws IOException, InterruptedException {
    // Không bắt rồi nuốt InterruptedException.
    return gateway.getOrder(uri, token);
}
```

Caller quyết định dừng công việc, ghi nhận sự kiện hủy và xử lý lifecycle. Đã truyền tiếp đúng exception thì không bắt buộc catch chỉ để đặt lại flag ở mọi tầng; người bắt và chuyển đổi cuối cùng phải giữ hợp đồng interrupt phù hợp.

**Cách B — Bắt và chuyển đổi thành lỗi của ứng dụng:** Dùng khi boundary không được khai báo checked exception hoặc cần cung cấp loại lỗi miền nghiệp vụ.

```java
import java.io.IOException;
import java.net.URI;

public final class OrderService {
    private final OrderHttpGateway gateway;

    public OrderService(OrderHttpGateway gateway) {
        this.gateway = gateway;
    }

    public OrderHttpGateway.RawResult load(URI uri, String token)
            throws IOException {
        try {
            return gateway.getOrder(uri, token);
        } catch (InterruptedException e) {
            // Giữ tín hiệu hủy để tầng điều phối vẫn quan sát được.
            Thread.currentThread().interrupt();
            throw new OrderCallInterruptedException(
                    "Order HTTP call interrupted", e);
        }
    }

    public static final class OrderCallInterruptedException
            extends RuntimeException {
        public OrderCallInterruptedException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Ở đây, ngoại lệ chuyển đổi giúp phân biệt **hủy do interrupt** với lỗi kết nối. Việc restore flag xảy ra ngay ở nơi `InterruptedException` được bắt và không truyền theo kiểu checked exception. Không tiếp tục retry hay trả về dữ liệu giả như thể request thành công.

Không nên “xử lý” bằng cách bỏ qua:

```java
// Sai: nuốt tín hiệu dừng và tiếp tục quy trình.
try {
    client.send(request, HttpResponse.BodyHandlers.ofString());
} catch (InterruptedException e) {
    // bỏ qua
} catch (IOException e) {
    // xử lý như mọi lỗi khác
}
```

Cũng không nên gom interrupt vào xử lý retry thông thường:

```java
// Sai về chính sách: interrupted vẫn có thể bị thử lại.
catch (Exception e) {
    retrySameRequest();
}
```

## 5. Thực tế khi request đang gửi: state và race condition

Một lần gọi đồng bộ có thể bị interrupt tại nhiều thời điểm. Đó là lý do handler không được giả định điều gì đã xảy ra ở đầu bên kia.

```mermaid
flowchart TD
    A[send bắt đầu] --> B[DNS / kết nối / TLS]
    B --> C[Gửi request]
    C --> D[Chờ response]
    D --> E[Đọc body bằng BodyHandler]
    E --> F[Trả HttpResponse]
    B --> I[Nhận interrupt]
    C --> I
    D --> I
    E --> I
    I --> J[Client cố gắng hủy HTTP exchange]
    J --> K[Ném InterruptedException]
    K --> L[Caller truyền tiếp hoặc restore flag]
    L --> M[Không retry tự động sau interrupt]
```

Nếu ứng dụng gửi **POST /payments**, sau đó bị interrupt khi đang chờ response, server có thể đã ghi thanh toán thành công. Retry “vì chưa nhận được status 200” có thể tạo giao dịch trùng. Cần hợp đồng chống lặp như **idempotency key** được server hỗ trợ, hoặc cơ chế tra cứu/reconcile kết quả. Quy tắc này cũng đúng với connection reset và request timeout: **không nhìn thấy phản hồi không đồng nghĩa thao tác chưa được thực hiện**.

Khi muốn triển khai cancellation từ API/web request của tầng trên, cần đảm bảo nó thực sự tới luồng đang `send()`; việc chỉ ghi một biến `cancelled=true` mà không kiểm tra biến hoặc interrupt thread không khiến blocking call kết thúc ngay. Với code dùng `sendAsync()`, cơ chế cancellation là riêng: tác vụ trả `CompletableFuture` và cần kiểm tra hành vi hủy của API/phiên bản JDK; không xem `future.cancel(true)` tương đương trực tiếp với interrupt một thread đang gọi `send()`.

## 6. Phân biệt interrupt, timeout, lỗi I/O và HTTP error

Lỗi khác nhau dẫn đến hành động khác nhau. Việc phân loại đúng là nền tảng cho timeout, retry và monitoring của HTTP client tin cậy.

| Tín hiệu | Ví dụ | Hành động phù hợp |
|---|---|---|
| `InterruptedException` | Worker bị `cancel(true)` hoặc shutdown | Dừng tác vụ, truyền tiếp hoặc restore flag; **không retry**. |
| `HttpConnectTimeoutException` | Không kết nối được tới upstream đúng thời hạn | Theo dõi connect timeout; đánh giá retry có giới hạn và deadline còn lại. |
| `HttpTimeoutException` | Request vượt timeout | Ghi metric timeout; chỉ retry nếu request an toàn/idempotent và còn ngân sách thời gian. |
| `IOException` khác | DNS lỗi, connection reset, TLS handshake fail | Phân loại nguyên nhân và chính sách retry; thường không retry lỗi chứng chỉ. |
| Response HTTP 429 | Upstream throttling | Tôn trọng `Retry-After` nếu chính sách retry cho phép. |
| Response HTTP 500/503 | Server trả lỗi | Xử lý status, retry có chọn lọc; đây không phải `IOException` mặc định. |
| Response HTTP 401/403 | Xác thực/phân quyền thất bại | Kiểm tra credential và scope; không retry mù quáng. |

`HttpConnectTimeoutException` là một loại `HttpTimeoutException`, còn `HttpTimeoutException` là một loại `IOException`. Vì thế, nếu catch cụ thể thì thứ tự là **timeout trước, IOException sau**:

```java
try {
    var response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    handleStatus(response.statusCode(), response.body());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new CallCancelledException("HTTP call was interrupted", e);
} catch (java.net.http.HttpConnectTimeoutException e) {
    recordMetric("connect_timeout");
    throw e;
} catch (java.net.http.HttpTimeoutException e) {
    recordMetric("request_timeout");
    throw e;
} catch (IOException e) {
    recordMetric("io_failure");
    throw e;
}
```

Trong đoạn trên, `handleStatus`, `recordMetric` và `CallCancelledException` là các hàm/lớp minh họa của ứng dụng, không thuộc JDK. Trong project thật, hãy thay bằng adapter/metric/error mapping của bạn; ví dụ tập trung vào **thứ tự và ý nghĩa của catch**.

### 6.1. Timeout không thay thế interrupt

`HttpClient.Builder.connectTimeout(...)` có hiệu lực với **việc thiết lập kết nối mới**. Một kết nối được tái sử dụng có thể bỏ qua giai đoạn này. `HttpRequest.Builder.timeout(...)` đặt timeout cho một lần request; cách hoàn tất phụ thuộc `BodyHandler` và dữ liệu được tiêu thụ. Khi download theo stream, hãy thiết kế thêm chính sách cho vòng đời đọc stream.

Một thao tác nghiệp vụ thường có **deadline tổng** bao gồm chờ tài nguyên, kết nối, đọc response và retry. Ví dụ deadline 4 giây nhưng request timeout 3 giây *mỗi attempt*, thử lại 3 lần có thể vượt 4 giây nếu không kiểm soát riêng. Trước mỗi retry phải tính thời gian còn lại; không dùng interrupt như một “timeout thủ công” thay cho thiết kế deadline.

## 7. Ràng buộc thread, executor, virtual thread và retry

### 7.1. Blocking call và giới hạn đồng thời

Mỗi `send()` chiếm luồng gọi cho đến khi hoàn tất/throw, dù kết nối dưới tầng HTTP được tái sử dụng. Với thread pool có 20 luồng và upstream chậm 30 giây, 20 công việc có thể cùng chờ và gây nghẽn các yêu cầu khác. Vì vậy:

- Giới hạn số call đồng thời theo upstream, không dựa riêng vào số lượng thread trong pool.
- Đặt timeout và deadline, tránh chờ vô thời hạn khi một server không phản hồi.
- Dùng metrics cho số call đang chờ, latency p95/p99, timeout, interrupt và pool saturation nếu có.
- Nếu dùng **virtual threads** (Java 21+), vẫn giới hạn số call và kết nối phù hợp; chi phí thread thấp hơn không làm upstream có vô hạn tài nguyên.

### 7.2. `ExecutorService` và `Future.cancel(true)`

Ví dụ mô tả cơ chế: một công việc đang gọi `send()` có thể nhận interrupt khi tầng điều phối hủy future.

```java
import java.net.URI;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService pool = Executors.newFixedThreadPool(4)) {
    OrderHttpGateway gateway = new OrderHttpGateway();

    Future<?> future = pool.submit(() -> {
        try {
            gateway.getOrder(
                    URI.create("https://api.example.com/orders/42"),
                    "token-from-secure-provider"
            );
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // Kết thúc công việc: không retry sau khi đã bị hủy.
        } catch (java.io.IOException e) {
            // Báo lỗi I/O theo chính sách ứng dụng.
        }
    });

    // Minh họa một yêu cầu hủy do tầng điều phối quyết định:
    future.cancel(true);
}
```

`try`-with-resources cho `ExecutorService` khả dụng từ **Java 19** trở lên, do đó ví dụ này giả định Java 21. `cancel(true)` gửi yêu cầu interrupt nếu tác vụ đang chạy; không khẳng định server chưa nhận được request. Trong thực tế, tầng điều phối chỉ gọi `cancel(true)` khi có lý do hợp lệ (user cancel, deadline, shutdown), không hủy ngay sau khi tạo future như ví dụ minh họa.

**Chú ý:** Khi dùng `Future.get()` để chờ kết quả, caller cũng có thể bị ném `InterruptedException`. Đây là interrupt của **thread đang đợi future**, không nhất thiết là interrupt của thread đang chạy HTTP call. Phải thiết kế propagation/cancellation rõ giữa các tầng, đặc biệt khi dùng nhiều executor.

### 7.3. Retry và interrupted

Lặp lại request sau một `InterruptedException` gần như luôn vi phạm ý định hủy công việc. Với `IOException` hoặc HTTP 429/503, retry chỉ hợp lý khi:

1. API cho phép phát lại an toàn (`GET` hoặc request có idempotency key được upstream hỗ trợ).
2. Còn đủ ngân sách deadline và chưa vượt giới hạn tổng attempt.
3. Có backoff/jitter hoặc tuân thủ `Retry-After` khi cần.
4. Không có interrupt/cancellation đang chờ; việc ngủ giữa các attempt cũng phải xử lý `InterruptedException` đúng cách.

Nếu retry wrapper gọi `Thread.sleep(backoff)` và bị interrupt, wrapper phải dừng, không được dùng catch rộng để tiếp tục attempt kế tiếp.

## 8. Kiểm thử gián đoạn bằng server chậm trên máy local

Để kiểm chứng mà không phụ thuộc dịch vụ thật, có thể dùng `com.sun.net.httpserver.HttpServer` (module `jdk.httpserver` của JDK) tạo endpoint cố tình đợi trước khi phản hồi. Bài test sau chứng minh thread đang chờ `send()` có thể nhận interrupt; test ghi nhận cờ interrupt **sau khi bắt và khôi phục**. Chạy như một chương trình Java riêng, không cần thư viện HTTP test bên ngoài.

```java
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public final class SendInterruptedDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch reachedServer = new CountDownLatch(1);
        CountDownLatch releaseServer = new CountDownLatch(1);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        var serverExecutor = Executors.newCachedThreadPool();
        server.setExecutor(serverExecutor);

        server.createContext("/slow", exchange -> {
            reachedServer.countDown();
            try {
                releaseServer.await(5, TimeUnit.SECONDS);
                exchange.sendResponseHeaders(200, -1);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (IOException ignored) {
                // Client có thể đã hủy kết nối: lỗi ghi phản hồi là dự kiến.
            } finally {
                exchange.close();
            }
        });
        server.start();

        HttpClient client = HttpClient.newHttpClient();
        URI uri = URI.create(
                "http://127.0.0.1:" + server.getAddress().getPort() + "/slow");
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        AtomicBoolean flagRestored = new AtomicBoolean();
        AtomicReference<Throwable> unexpected = new AtomicReference<>();

        Thread caller = new Thread(() -> {
            try {
                client.send(request, HttpResponse.BodyHandlers.ofString());
                unexpected.set(new AssertionError("Expected interrupt"));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                flagRestored.set(Thread.currentThread().isInterrupted());
            } catch (IOException e) {
                unexpected.set(e);
            }
        }, "http-send-test");

        try {
            caller.start();
            if (!reachedServer.await(3, TimeUnit.SECONDS)) {
                throw new AssertionError("Request did not reach server");
            }

            caller.interrupt();
            caller.join(3_000);

            if (caller.isAlive()) {
                throw new AssertionError("Caller did not stop");
            }
            if (unexpected.get() != null) {
                throw new AssertionError("Unexpected outcome", unexpected.get());
            }
            if (!flagRestored.get()) {
                throw new AssertionError("Interrupt flag was not restored");
            }
            System.out.println("PASS: interruption handled");
        } finally {
            releaseServer.countDown();
            caller.interrupt();
            caller.join(1_000);
            server.stop(0);
            serverExecutor.shutdownNow();
        }
    }
}
```

**Vì sao dùng `CountDownLatch` thay vì `Thread.sleep(100)`?** Test chỉ ra lệnh interrupt **sau khi server xác nhận đã nhận request**, giảm race condition khiến interrupt xảy ra trước lúc `send()` thực sự chờ. Trên CI rất chậm, ngưỡng 3 giây có thể phải điều chỉnh; đừng biến test thành phép đo hiệu năng.

Các tình huống nên bổ sung trong hệ thống tích hợp:

| Tình huống | Kỳ vọng kiểm chứng |
|---|---|
| Server trả 200 ngay | `send()` trả `HttpResponse`, body đúng, không có interrupt. |
| Server trả 404/503 | Vẫn nhận `HttpResponse`; caller xử lý status riêng. |
| Server chậm hơn request timeout | Ném `HttpTimeoutException`; phân loại timeout. |
| Thread bị interrupt khi đang chờ response | Bắt `InterruptedException`, dừng và propagate hoặc restore flag. |
| Server đã xử lý POST nhưng response mất | Không retry gây trùng giao dịch khi chưa có cơ chế idempotency. |
| Body lớn hoặc stream chưa đọc hết | Quản lý giới hạn bộ nhớ và đóng stream để giải phóng kết nối. |
| Shutdown executor khi còn call | Tác vụ kết thúc có kiểm soát, resource được giải phóng và không log secret. |

**Giới hạn test:** Việc thread nhận interrupt và `send()` báo `InterruptedException` không chứng minh server đã hoàn tác request. Cần kiểm thử hành vi upstream/idempotency riêng, nếu đây là thao tác tạo hoặc cập nhật dữ liệu.

## 9. Quan sát, bảo mật và những lỗi phổ biến

Ghi nhận ít nhất các tín hiệu sau tại điểm gọi:

- `upstream`, method, endpoint template, HTTP status nếu đã nhận được, tổng thời gian chờ.
- Loại kết quả: `success`, `http_error`, `io_error`, `timeout` hoặc `interrupted`; đếm riêng request bị hủy.
- Số attempt/retry và deadline còn lại, để phát hiện retry storm hoặc thao tác bị chờ quá lâu.
- Correlation ID/trace context qua request và log; chỉ log URI sau khi che thông tin nhạy cảm.

Không ghi bearer token, cookie, credentials hay body chứa dữ liệu cá nhân. Tránh đưa token trong URL/query string vì URL thường bị log ở nhiều lớp. HTTP status không chứa đủ thông tin để xác định lỗi mạng; trái lại, `InterruptedException` có nghĩa ứng dụng nhận yêu cầu dừng chứ không chứng tỏ dịch vụ đối tác bị lỗi.

Những anti-pattern cần tránh:

- **`catch (Exception) { return defaultValue; }`:** che mất interrupted và khiến caller tưởng đã có kết quả hợp lệ.
- **`catch (InterruptedException) { log.warn(...); }`:** nuốt interrupt; công việc tiếp tục ngoài ý định người điều phối.
- **Retry sau interrupt:** biến việc hủy thành nhiều request mới, có thể tạo tác dụng phụ.
- **Coi 503 là `IOException` mặc định:** bỏ qua `response.statusCode()` và chính sách status.
- **Chỉ cấu hình connect timeout:** không giới hạn thời gian chờ phản hồi hoặc nhiều attempt.
- **Mỗi request tạo một `HttpClient`:** giảm hiệu quả tái sử dụng kết nối và tăng chi phí tài nguyên.
- **Kết luận request “chưa đến server” vì bị interrupt:** không đúng trong điều kiện mạng thực, đặc biệt với POST.

## 10. Bài tập áp dụng

**Bối cảnh:** Dịch vụ đặt chỗ gọi `POST /reservations` bằng `HttpClient.send()` trong một executor. Tầng điều phối có deadline 2 giây, đối tác đôi khi xử lý xong nhưng trả response chậm. Khi deadline đến, tầng điều phối hủy future.

Hãy thiết kế và giải thích:

1. Khi worker bắt `InterruptedException`, nên làm gì với interrupt flag? Vì sao không retry ngay?
2. Làm thế nào bảo đảm một yêu cầu đặt chỗ không bị tạo trùng khi caller không biết POST đã thành công hay chưa?
3. Nếu server trả `503 Retry-After: 2` nhưng deadline chỉ còn 500 ms, có nên retry?
4. Cần quan sát tối thiểu metric/trace nào để phân biệt timeout, interrupt và HTTP 503?
5. Viết test local tái hiện 200, 503, timeout và interrupt; chứng minh response/stream được đóng và lượng request đồng thời bị giới hạn.

**Tiêu chí hoàn thành:** Có hướng xử lý riêng cho `InterruptedException`, không mất tín hiệu hủy, không retry POST mù quáng; giữ được status, phân loại timeout/lỗi I/O và đảm bảo deadline xuyên suốt các attempt.

## 11. Ghi nhớ

- `HttpClient.send()` gọi HTTP **đồng bộ, chặn luồng** và trả `HttpResponse<T>` hoặc ném exception; 4xx/5xx là HTTP response bình thường ở tầng transport.
- `InterruptedException` là **tín hiệu điều khiển công việc**. Truyền tiếp nếu API cho phép; nếu bắt và chuyển đổi lỗi, **khôi phục `Thread.currentThread().interrupt()`**.
- Hủy trong lúc gửi/chờ không đảm bảo server chưa xử lý yêu cầu. Sử dụng idempotency và reconciliation cho nghiệp vụ có tác dụng phụ.
- Timeout, retry, connection lifecycle, giới hạn đồng thời, auth, observability và kiểm thử mạng bất thường mới tạo nên HTTP client tin cậy, dù dùng JDK HttpClient hay adapter Spring RestClient/WebClient ở lớp cao hơn.

**Câu hỏi tự kiểm tra:** Vì sao `Thread.interrupted()` có thể làm mất tín hiệu hủy? Khi một GET bị timeout, bạn có thể retry trong điều kiện nào? Nếu `send()` trả HTTP 500, bạn sẽ bắt `IOException` hay kiểm tra `statusCode()`?
