# Đối chiếu ý nghĩa timeout giữa JDK, Apache, OkHttp và Reactor Netty

Một HTTP client có thể được cấu hình `timeout = 5 giây` nhưng vẫn mất hơn 5 giây mới trả kết quả. Lý do là **timeout không phải một khái niệm duy nhất**: có timeout dành cho việc mở TCP connection, timeout chờ lấy kết nối từ pool, timeout chờ đọc hoặc ghi một đoạn dữ liệu, timeout bắt tay TLS, và một **deadline** giới hạn tổng thời gian của cả thao tác. Bốn thư viện thường gặp trong ứng dụng Java — **JDK HttpClient**, **Apache HttpClient 5**, **OkHttp** và **Reactor Netty** — đặt tên và áp dụng các giới hạn đó theo những cách khác nhau.

Bài thuộc chương **Timeout và hủy** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu là thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: hiểu đúng từng timeout, xử lý hủy tác vụ, retry, response stream, pool và các tình huống mạng bất thường. Các ví dụ chủ yếu dùng Java 11+; những API theo phiên bản thư viện ngoài JDK cần được đối chiếu với dependency thực tế của dự án.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **connect**, **pool acquire**, **read/write inactivity**, **response**, **TLS handshake** và **end-to-end call timeout**.
2. Tra được API tương ứng trong JDK HttpClient, Apache HttpClient 5, OkHttp và Reactor Netty mà không ánh xạ sai ngữ nghĩa.
3. Giải thích vì sao một response gửi chậm từng phần có thể vượt quá read timeout mà không bị cắt.
4. Hiểu ảnh hưởng của timeout khi tái sử dụng connection, chuyển hướng, retry và đọc body theo stream.
5. Đặt tổng ngân sách thời gian cho thao tác nghiệp vụ thay vì nhân vô hạn timeout của mỗi lần thử.
6. Hủy đúng một lời gọi, giải phóng response body và không kết luận sai rằng server chưa xử lý request.
7. Thiết kế kiểm thử mô phỏng DNS, TCP, TLS, pool exhaustion, slow headers, slow body và cancellation.

## 2. Timeline của một HTTP call: timeout áp dụng ở giai đoạn nào?

Hãy nhìn toàn bộ thời gian từ khi ứng dụng yêu cầu gọi API đến lúc DTO có thể được trả về:

~~~text
Caller bắt đầu
      |
      v
  [1] Chờ admission/semaphore ở ứng dụng
      |
  [2] Chờ connection/stream trong pool
      |
  [3] DNS resolution (nếu cần)
      |
  [4] TCP connect tới server hoặc proxy (nếu tạo kết nối mới)
      |
  [5] Proxy CONNECT / TLS handshake / ALPN (tùy route)
      |
  [6] Gửi request headers và request body
      |
  [7] Server xử lý, chờ response headers / first byte
      |
  [8] Đọc response body, decode JSON/file/stream
      |
  [9] Ánh xạ thành kết quả nghiệp vụ
      |
      v
Caller kết thúc
~~~

**Một timeout có thể chỉ bao phủ một ô trong timeline.** Ví dụ, connect timeout thường không có tác dụng khi pool tái sử dụng TCP connection; read timeout chỉ bảo vệ khoảng chờ giữa các lần đọc dữ liệu; và timeout ở tầng HTTP transport thường không tính thời gian gọi database hoặc chuyển đổi DTO sau đó.

### Sáu thuật ngữ quan trọng

| Thuật ngữ | Giới hạn điều gì? | Thường không bảo đảm |
| --- | --- | --- |
| **Pool acquire timeout** | Thời gian chờ một connection hoặc quyền sử dụng tài nguyên từ pool | Không giới hạn việc server xử lý sau khi có connection |
| **Connect timeout** | Giai đoạn thiết lập một TCP connection mới | Không phải deadline của cả request, có thể không bao trùm DNS/TLS |
| **TLS handshake timeout** | Thời gian thương lượng TLS khi tạo secure connection | Không giới hạn việc đọc response body sau TLS |
| **Read/response inactivity timeout** | Khoảng chờ quá lâu mà không nhận được dữ liệu mạng mong đợi | Không giới hạn tổng thời gian tải nếu dữ liệu vẫn đến |
| **Write timeout** | Một thao tác ghi request body bị nghẽn quá lâu | Không giới hạn thời gian chờ server tính toán kết quả |
| **Overall deadline / call timeout** | Tổng thời gian của thao tác logic, theo phạm vi API hoặc tầng điều phối | Không bảo đảm server đã hủy tác dụng phụ khi client dừng |

Phải tách **timeout** khỏi **HTTP status**: HTTP 408/504 là response do server hoặc gateway gửi, trong khi connect/read/call timeout là lỗi do client tự phát hiện. Một request đã nhận HTTP 504 có thể chưa hề vi phạm timeout local của client.

## 3. Bảng đối chiếu nhanh bốn thư viện

| Nhu cầu | JDK HttpClient (Java 11+) | Apache HttpClient 5 (classic) | OkHttp | Reactor Netty HTTP client |
| --- | --- | --- | --- | --- |
| **Connect TCP** | `HttpClient.Builder.connectTimeout(Duration)` | `ConnectionConfig.Builder.setConnectTimeout(Timeout)` | `OkHttpClient.Builder.connectTimeout(...)` | `ChannelOption.CONNECT_TIMEOUT_MILLIS` |
| **Chờ pool** | Không có API public portable tương đương trong HttpClient.Builder | `RequestConfig.Builder.setConnectionRequestTimeout(Timeout)` | Không có cùng khái niệm public với pool classic; dispatcher queue là chuyện khác | `ConnectionProvider.Builder.pendingAcquireTimeout(Duration)` |
| **Chờ response** | `HttpRequest.Builder.timeout(Duration)` — request timeout, không đồng nhất read inactivity | `RequestConfig.Builder.setResponseTimeout(Timeout)` | `readTimeout(...)` — khoảng chờ đọc | `HttpClient.responseTimeout(Duration)` — khoảng cách giữa các network reads của response |
| **Chờ ghi body** | Không có write-timeout setter riêng trong API public này | I/O/socket timeout; cần xem transport/implementation | `writeTimeout(...)` | Cơ chế write timeout riêng tại Netty pipeline nếu cần; không có setter `writeTimeout` tương đương OkHttp trên HttpClient phổ thông |
| **TLS handshake** | Không có setter TLS-handshake-timeout riêng trong HttpClient.Builder chuẩn | `TlsConfig.Builder.setHandshakeTimeout(Timeout)` | Kết hợp connect/call timeout và hành vi transport; không có setter handshake riêng cùng tên trong Builder | `secure(spec -> spec.handshakeTimeout(Duration))` |
| **Deadline của toàn call** | Không có `callTimeout` độc lập tương đương OkHttp; request timeout có phạm vi do JDK quy định | Không có một call deadline thống nhất mặc định; cần tầng điều phối | `OkHttpClient.Builder.callTimeout(...)` | Reactor `Mono.timeout(Duration)` đặt ngoài toàn chuỗi thao tác |
| **Hủy** | Interrupt khi `send`, `CompletableFuture.cancel` với `sendAsync` | Phụ thuộc API classic/async, thực thi và lifecycle response | `Call.cancel()` | Cancellation của `Mono`/`Flux` subscription |

**Đừng coi các ô trên là phép thay thế 1:1.** Trong JDK, `request.timeout` không có cùng ngữ nghĩa với `readTimeout` của OkHttp; trong Apache, `responseTimeout` không phải deadline tổng; trong Reactor Netty, `responseTimeout` gần với **network-read inactivity limit** hơn là “thời gian hoàn thành response”.

## 4. JDK HttpClient: connectTimeout khác HttpRequest.timeout

JDK cung cấp HTTP client chuẩn qua package `java.net.http`, với thiết lập ở hai cấp:

- **HttpClient.Builder.connectTimeout(Duration):** giới hạn thiết lập **kết nối mới**. Nếu một connection có thể được tái sử dụng, bước connect không diễn ra và giới hạn này không phải một timer tổng cho request.
- **HttpRequest.Builder.timeout(Duration):** giới hạn thực thi của request theo hợp đồng `HttpRequest`, khi không nhận response trong thời gian đã cho thì có thể phát `HttpTimeoutException`. Phạm vi tối thiểu theo tài liệu bao gồm từ lúc bắt đầu request tới khi response được tạo; việc theo dõi body còn tùy phiên bản/implementation và BodyHandler.

### Ví dụ Java 11+ với GET

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkTimeoutExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/products/42"))
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString());

        System.out.println(response.statusCode());
        System.out.println(response.body());
    }
}
~~~

Ý nghĩa của 3 giây và 8 giây **khác nhau**: 3 giây nhắm vào tạo kết nối mới; 8 giây là timeout request JDK. Không diễn giải thành “mỗi lần đọc response body phải có dữ liệu trong vòng 8 giây”. Ví dụ dùng `ofString()` chỉ thích hợp nếu kích thước response đã được kiểm soát; response rất lớn nên dùng xử lý streaming có giới hạn.

### HTTP timeout là exception, không phải status

~~~java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

try {
    client.send(request, HttpResponse.BodyHandlers.discarding());
} catch (HttpConnectTimeoutException e) {
    // Quá giới hạn thiết lập kết nối mới.
    throw new IOException("Connect timeout", e);
} catch (HttpTimeoutException e) {
    // Request vượt giới hạn thời gian theo JDK.
    throw new IOException("HTTP request timeout", e);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Lời gọi bị ngắt", e);
}
~~~

Thứ tự catch quan trọng vì `HttpConnectTimeoutException` là subclass của `HttpTimeoutException`. `send()` cũng có thể ném IOException do DNS, TLS hoặc connection reset; không ép mọi IOException thành timeout.

### sendAsync và cancellation

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

// Khi caller không còn cần kết quả:
boolean cancellationRequested = future.cancel(true);
~~~

Hủy future yêu cầu dừng trao đổi và có thể khiến kết nối hoặc HTTP/2 stream bị đóng/hủy theo implementation. **Không bảo đảm việc hủy tức thời**, cũng không chứng minh server chưa xử lý request. Tham số `true` trong `cancel(true)` không nên được hiểu như cơ chế interrupt một worker thread dành riêng cho mỗi exchange.

### Trường hợp nguy hiểm: BodyHandlers.ofInputStream()

~~~java
import java.io.InputStream;

HttpResponse<InputStream> streaming = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = streaming.body()) {
    byte[] firstBytes = body.readNBytes(1_024);
    System.out.println("Đã đọc " + firstBytes.length + " bytes");
}
~~~

Với `ofInputStream()`, HttpResponse có thể được trả về **khi mới nhận headers**, trong lúc body chưa đến hết. Sau đó code ứng dụng tự đọc InputStream. Vì vậy không được dùng `HttpRequest.timeout` làm thay thế duy nhất cho một **deadline bao trùm toàn bộ vòng đời stream**: cần chính sách đọc, hủy, giới hạn bytes và deadline cấp ứng dụng phù hợp. Khi đóng sớm, connection có thể không được tái sử dụng nguyên vẹn.

**Lưu ý phiên bản:** API JDK ở các phiên bản sau Java 21 bổ sung làm rõ yêu cầu áp dụng timeout từ lúc request bắt đầu ít nhất đến lúc HttpResponse được tạo; implementation tích hợp của JDK có thể tiếp tục timer đến khi BodySubscriber hoàn tất. Việc gọi `ofInputStream()` hoàn tất BodySubscriber khi stream được bàn giao **không có nghĩa caller đã đọc hết body**. Không suy ra deadline stream từ một chi tiết implementation không được bảo đảm bởi API portable.

## 5. Apache HttpClient 5 classic: pool acquire, connect, socket và response

Apache HttpClient 5 phân chia cấu hình rõ thành **RequestConfig** và **ConnectionConfig**:

| Tên | Đặt tại | Ý nghĩa |
| --- | --- | --- |
| `connectionRequestTimeout` | `RequestConfig` | Chờ thuê một connection từ manager/pool |
| `connectTimeout` | `ConnectionConfig` | Thiết lập kết nối mới; phân biệt với TLS handshake theo implementation |
| `socketTimeout` | `ConnectionConfig` | SO_TIMEOUT/giới hạn chờ I/O của socket |
| `responseTimeout` | `RequestConfig` | Chờ response từ peer, thường áp dụng để điều chỉnh network read timeout trong một exchange |
| `handshakeTimeout` | `TlsConfig` | Chờ bắt tay TLS |

**Phân biệt:** `RequestConfig.Builder.setConnectTimeout(...)` đã bị deprecate trong các phiên bản Apache HttpClient 5 hiện đại. Đặt connect timeout ở `ConnectionConfig.Builder.setConnectTimeout(...)` khi sử dụng API mới.

### Ví dụ cấu hình classic client và connection pool

~~~java
import java.nio.charset.StandardCharsets;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(3))
        .setSocketTimeout(Timeout.ofSeconds(5))
        .build();

PoolingHttpClientConnectionManager pool =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setDefaultConnectionConfig(connectionConfig)
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(20)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(2))
        .setResponseTimeout(Timeout.ofSeconds(5))
        .build();

try (CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(pool)
        .setDefaultRequestConfig(requestConfig)
        .disableAutomaticRetries()
        .build()) {

    HttpGet request = new HttpGet(
            "https://api.example.com/v1/products/42");

    String result = client.execute(request, response -> {
        if (response.getCode() >= 400) {
            throw new java.io.IOException(
                    "HTTP " + response.getCode());
        }
        return response.getEntity() == null
                ? ""
                : EntityUtils.toString(
                        response.getEntity(), StandardCharsets.UTF_8);
    });
    System.out.println(result);
}
~~~

Các timeout trong ví dụ không cộng thành một hạn chót tự động. Giả sử một request đợi pool 1,5 giây, kết nối mới trong 2 giây, rồi một response chậm vẫn gửi dữ liệu từng phần. Việc từng bước không vượt giới hạn **không chứng minh** tổng elapsed time nằm trong 5 giây.

### Response timeout không phải end-to-end deadline

Javadoc Apache HttpClient 5 hiện đại nêu hai điều dễ bị bỏ qua:

1. `responseTimeout` là timeout **chờ arrival của response** và có thể ghi đè socket timeout trong khoảng message exchange; nó **không phải deadline tổng**. Nếu có tự động thực thi lại request, tổng thời gian có thể vượt giá trị responseTimeout.
2. Timeout này **có thể không được một số HTTP transport hỗ trợ message multiplexing áp dụng**. Khi dùng async HTTP/2, phải kiểm tra hành vi của transport thay vì bê nguyên cấu hình classic sang.

Nếu API yêu cầu “chỉ tối đa 10 giây kể cả retry và đọc body”, nên đặt ngân sách tổng ở tầng điều phối/tác vụ cùng chính sách hủy rõ ràng; không dùng riêng `setResponseTimeout(Timeout.ofSeconds(10))` để cam kết điều đó.

### TLS handshake và pool là các giai đoạn riêng

~~~java
import org.apache.hc.client5.http.config.TlsConfig;
import org.apache.hc.core5.util.Timeout;

TlsConfig tlsConfig = TlsConfig.custom()
        .setHandshakeTimeout(Timeout.ofSeconds(4))
        .build();

PoolingHttpClientConnectionManager poolWithTls =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setDefaultConnectionConfig(connectionConfig)
                .setDefaultTlsConfig(tlsConfig)
                .build();
~~~

Đây là một **đoạn minh họa độc lập** cho giai đoạn cấu hình pool; trong ví dụ thực hãy chọn một pool và quản lý vòng đời của nó. Khi connection đã được tái sử dụng, không cần DNS/TCP/TLS handshake mới, nhưng request vẫn có thể chờ **pool acquire timeout** nếu pool hết tài nguyên.

**Lưu ý Apache async:** Các loại timeout và hỗ trợ HTTP/2 không hoàn toàn tương đương classic. Nếu dùng async client hoặc multiplexing, hãy đối chiếu chính xác transport, version và API của nó; tuyệt đối không giả định mọi tham số classic điều khiển async H2 theo cùng cách.

## 6. OkHttp: bốn timeout và callTimeout bao trùm nhiều giai đoạn

OkHttp nổi bật vì phân biệt rõ **connect**, **read**, **write** và **call timeout** trên `OkHttpClient.Builder`.

| API | Phạm vi | Mặc định thông dụng |
| --- | --- | --- |
| `connectTimeout` | Thiết lập TCP socket cho một route attempt | 10 giây |
| `readTimeout` | Thời gian chờ đọc dữ liệu từ socket | 10 giây |
| `writeTimeout` | Thời gian chờ thao tác ghi vào socket | 10 giây |
| `callTimeout` | **Toàn bộ call**: DNS, connect, gửi body, server xử lý, đọc response body, kể cả redirects/retries nội bộ | **0 = không có giới hạn tổng** |

Các giá trị trên là default thường gặp của OkHttp 4.x/5.x, không phải tiêu chuẩn chung của HTTP. Không dùng một default được nhớ từ thư viện này để suy ra hành vi Apache hoặc JDK.

### Ví dụ Java với bốn timeout

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class OkHttpTimeoutExample {
    public static void main(String[] args) throws IOException {
        OkHttpClient client = new OkHttpClient.Builder()
                .connectTimeout(3, TimeUnit.SECONDS)
                .readTimeout(5, TimeUnit.SECONDS)
                .writeTimeout(5, TimeUnit.SECONDS)
                .callTimeout(8, TimeUnit.SECONDS)
                .build();

        Request request = new Request.Builder()
                .url("https://api.example.com/v1/products/42")
                .get()
                .build();

        try (Response response =
                     client.newCall(request).execute()) {
            ResponseBody body = response.body();
            String text = body == null ? "" : body.string();
            System.out.println("HTTP " + response.code());
            System.out.println(text);
        }
    }
}
~~~

Với callTimeout 8 giây, OkHttp đặt một **giới hạn tổng cho một call**, trong đó các khoảng DNS, route attempts, redirect/retry nội bộ và việc đọc body phải nằm trong cùng ngân sách. Trong khi đó readTimeout 5 giây chủ yếu phát hiện một lần đọc chờ dữ liệu quá lâu. Call timeout có thể ngắt một tải file dù server gửi dữ liệu đều đặn nhưng tổng thời gian tải quá 8 giây.

**Cẩn thận với đoạn mã:** `body.string()` gom toàn bộ response vào memory và chỉ phù hợp response có kích thước hợp lý. Với file lớn, dùng stream/source, giới hạn byte và bảo đảm đóng response. `OkHttpClient` nên là object tái sử dụng; không tạo client mới cho mỗi request.

### Tại sao readTimeout không giới hạn tổng download?

Giả sử OkHttp readTimeout = **5 giây**, một server trả 1 KB **mỗi 4 giây** trong 10 phút:

- Khoảng chờ giữa các lần đọc luôn ít hơn 5 giây.
- Read timeout có thể **không bao giờ nổ** dù tổng thời gian rất dài.
- Nếu callTimeout = 20 giây, lời gọi sẽ bị giới hạn bởi tổng ngân sách khi đang đọc body.

Đây là ví dụ điển hình của **inactivity timeout** so với **absolute deadline**.

### Hủy riêng một Call

~~~java
import okhttp3.Call;

Call call = client.newCall(request);

// Có thể được gọi từ thread điều phối khi không còn cần kết quả.
call.cancel();
~~~

`cancel()` cố gắng hủy lời gọi đang chạy; với `execute()`, lỗi có thể xuất hiện dưới dạng IOException. Với `enqueue()`, callback `onFailure` nhận lỗi tương ứng. Call đã execute/enqueue **không được chạy lại cùng object**; mỗi lần thử mới cần một `Call` mới. Hủy client call không đồng nghĩa server rollback giao dịch.

### Tùy chỉnh call timeout cho một lời gọi

OkHttp cho phép thao tác với timeout riêng của `Call`:

~~~java
Call call = client.newCall(request);
call.timeout().timeout(12, TimeUnit.SECONDS);

try (Response response = call.execute()) {
    // Tiêu thụ body trong phạm vi try-with-resources.
    System.out.println(response.code());
}
~~~

Giới hạn riêng ở cấp call hữu ích khi endpoint tải báo cáo khác với endpoint kiểm tra health. Không nhầm `Call.timeout()` trả về timeout object với `OkHttpClient.Builder.callTimeout()` đặt mặc định cho toàn bộ call mới.

## 7. Reactor Netty và Spring WebClient: timeout transport khác timeout reactive

Reactor Netty dùng mô hình event-driven, với `HttpClient` của package `reactor.netty.http.client`. Spring WebClient có thể dùng Reactor Netty thông qua `ReactorClientHttpConnector`. Có ba nơi đặt giới hạn khác nhau:

1. **ConnectionProvider:** chờ acquire từ pool.
2. **Reactor Netty HttpClient:** TCP connect, TLS, response read inactivity.
3. **Reactor Core publisher:** `Mono.timeout()` cho một thao tác logic và cách phối hợp với retry.

### Cấu hình ở lớp transport

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("catalog")
        .maxConnections(40)
        .pendingAcquireTimeout(Duration.ofSeconds(2))
        .build();

HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
        .responseTimeout(Duration.ofSeconds(5))
        .secure(ssl -> ssl.handshakeTimeout(
                Duration.ofSeconds(4)));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

Ý nghĩa:

- `pendingAcquireTimeout(2s)` bảo vệ khoảng chờ pool cấp connection. Đây không phải connect timeout.
- `CONNECT_TIMEOUT_MILLIS=3000` bảo vệ TCP connect mới.
- `handshakeTimeout(4s)` áp dụng cho TLS handshake.
- `responseTimeout(5s)` áp dụng cho **khoảng chờ giữa các network-level read operations** trong quá trình nhận response; nó không phải timer tổng 5 giây kể từ lúc caller subscribe.

Javadoc Reactor Netty mô tả `responseTimeout(Duration)` bằng tham số `maxReadOperationInterval`. Trong implementation, một ReadTimeoutHandler được lắp cho giai đoạn response và tháo ra khi response đã nhận đủ. Do đó response gửi đều theo dòng có thể tồn tại lâu hơn giá trị response timeout mà không bị coi là bất hoạt.

### Tạo deadline ở tầng WebClient

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<String> result = webClient.get()
        .uri("/v1/products/{id}", 42)
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(8));
~~~

`timeout(Duration)` trên Mono ở đây bắt đầu khi **subscribe** và giới hạn thời gian cho đến khi Mono phát tín hiệu tiếp theo. Với một `bodyToMono(String.class)` thông thường (chỉ trả body sau khi đã được gom/decode), đây là một cách áp giới hạn tổng của **publisher** gồm phần transport và giải mã body trong chuỗi đó. Nhưng nếu ứng dụng mất thêm 5 giây xử lý DTO **ngoài publisher**, 8 giây này không bao trùm phần xử lý bên ngoài.

### Vị trí timeout và retry thay đổi ý nghĩa

~~~java
import reactor.util.retry.Retry;

// Giới hạn tổng thời gian cho retry + backoff + các lượt gửi.
Mono<String> bounded = webClient.get()
        .uri("/v1/products/{id}", 42)
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .filter(error -> isTransient(error)))
        .timeout(Duration.ofSeconds(8));
~~~

Hàm `isTransient(error)` là chính sách do ứng dụng định nghĩa. Ở ví dụ trên, toán tử `timeout` **nằm ngoài retry** nên ngân sách 8 giây bao trùm các lần thử và backoff trong pipeline. Nếu đặt `timeout` **trước** `retryWhen`, mỗi lượt thử có thể được cấp 8 giây mới, khiến tổng thời gian dài hơn nhiều.

**Trường hợp Flux:** `Flux.timeout(Duration)` theo mặc định phát timeout nếu khoảng cách chờ tín hiệu tiếp theo quá dài. Với stream liên tục gửi phần tử, toán tử này **không phải deadline tổng tuyệt đối của cả stream**. Nếu cần hard deadline cho stream, phải thiết kế cơ chế deadline/cancellation khác phù hợp với yêu cầu.

### Không block event loop

Không gọi `block()` trong một filter hoặc operator đang chạy trên event-loop của Reactor Netty. Lời gọi blocking có thể khiến chính event loop không xử lý I/O kịp, tạo timeout giả và làm giảm throughput. Nếu phải tích hợp thư viện blocking, dùng scheduler phù hợp và xác định rõ ranh giới thread, cancellation, backpressure.

## 8. Bảng đối chiếu theo từng tình huống mạng

| Tình huống | JDK HttpClient | Apache HttpClient 5 classic | OkHttp | Reactor Netty |
| --- | --- | --- | --- | --- |
| TCP không kết nối được trong thời gian cho phép | `connectTimeout`; có thể nhận `HttpConnectTimeoutException` | `ConnectionConfig.connectTimeout` | `connectTimeout` | `CONNECT_TIMEOUT_MILLIS` |
| Pool đầy, chờ lâu | Không có setter public tương đương để tách stage | `connectionRequestTimeout` | Dispatcher/pool tùy loại lời gọi; không có setter acquire giống Apache | `pendingAcquireTimeout` |
| Server chậm gửi headers | `HttpRequest.timeout` có thể phát timeout | `responseTimeout` và socket timeout theo trao đổi | `readTimeout`; `callTimeout` nếu tổng vượt | `responseTimeout` cho chờ read; `Mono.timeout` cho publisher |
| Server drip-feed một ít DATA định kỳ | Không thay `request.timeout` thành read-idle | Read/response inactivity có thể chưa nổ | `readTimeout` có thể chưa nổ; `callTimeout` sẽ giới hạn tổng | `responseTimeout` có thể chưa nổ; Mono deadline cần riêng |
| Upload lớn có socket write bị nghẽn | API public không có `writeTimeout` riêng | Phụ thuộc socket/I/O transport | `writeTimeout` | Netty write timeout handler nếu thật sự cần |
| TLS handshake quá lâu | Không có API handshake setter riêng | `TlsConfig.handshakeTimeout` | Không có setter handshake chuyên biệt kiểu Apache | `secure(...handshakeTimeout(...))` |
| Toàn bộ call gồm retry vượt SLA | Cần budget tầng ngoài (request timeout có phạm vi riêng) | Cần orchestration deadline | `callTimeout` có giới hạn bao trùm nội bộ | `timeout` đặt sau/ngoài `retryWhen` cho Mono |

**Một số lớp lỗi có thể xuất hiện trước khi có HTTP response**. Chúng không thể được phân loại bằng `statusCode()` hay `getCode()` vì request chưa nhận status.

## 9. Bốn giai đoạn thường bị nhầm với nhau

### 9.1. Chờ connection trong pool không phải chờ TCP connect

Giả sử 20 connection của pool Apache đều đang xử lý request, request thứ 21 phải đợi **một slot**. Nó có thể hết `connectionRequestTimeout` dù server và mạng hoàn toàn khỏe. Tăng `connectTimeout` sẽ không chữa hiện tượng thiếu pool capacity.

Tương tự, Reactor Netty có `pendingAcquireTimeout`. Nếu timer này hết, hãy xem **active connections**, **pending connections/streams**, thời gian đọc response body và việc đóng tài nguyên. Đừng kết luận DNS hoặc server socket không mở được.

### 9.2. Connect timeout không phải DNS timeout chung

Giai đoạn tên miền có thể trải qua nhiều lần phân giải DNS; một hostname có thể có nhiều địa chỉ IPv4/IPv6 hoặc nhiều route qua proxy. `connectTimeout(3s)` thường nhắm **một attempt TCP connect** chứ không cam kết toàn bộ chuỗi DNS và kết nối trong 3 giây.

Để có SLA end-to-end, cần một deadline đủ tổng quát. Khi cần kiểm soát DNS riêng, chọn resolver/option có hỗ trợ trong implementation cụ thể; đừng giả định mọi thư viện có cùng một setter `dnsTimeout`.

### 9.3. TLS handshake có thể thất bại sau TCP connect thành công

TCP socket đã kết nối nhưng việc thương lượng TLS có thể chờ certificate, key exchange, proxy inspection hoặc bước xác thực. Lỗi `SSLHandshakeException` khác với HTTP 503, và **không nên được sửa bằng cách tắt hostname verification**.

### 9.4. HTTP headers đến không có nghĩa body đã xong

Ở JDK `BodyHandlers.ofInputStream()` hoặc OkHttp `execute()`, caller có thể có response object trong lúc body còn đang truyền. Ở WebClient, `ClientResponse` cũng có thể sẵn sàng khi body chưa decode. Phải đo **thời gian hoàn thành body** riêng nếu SLA bao gồm việc đọc đầy đủ response.

## 10. Tình huống tính thời gian: vì sao từng timeout 5 giây vẫn ra 18 giây?

Giả sử client có các giới hạn thành phần mà library cho phép:

| Giai đoạn | Thời gian thực tế |
| --- | ---: |
| Chờ pool | 3 giây |
| DNS/TCP connect | 2 giây |
| TLS handshake | 3 giây |
| Gửi request body | 1 giây |
| Server xử lý đến response headers | 4 giây |
| Đọc response body | 5 giây |
| **Tổng** | **18 giây** |

Từng giai đoạn có thể không vượt giới hạn tương ứng, nhưng caller vẫn chờ 18 giây. Nếu deadline nghiệp vụ là **10 giây**, thì phải có một cơ chế **tổng ngân sách 10 giây** bao trùm tất cả giai đoạn cần thiết.

Trong OkHttp, `callTimeout(10s)` gần với ý định này nhất vì nó bao gồm DNS, connect, gửi request, server processing và đọc body cùng redirects/retries của một call.

Trong Reactor, đặt `Mono.timeout(10s)` **ngoài** pipeline cần tính và bảo đảm mọi bước quan trọng nằm trong publisher đó.

Trong JDK/Apache classic, một lớp điều phối có deadline và khả năng hủy có thể cần thiết; chỉ cấu hình request timeout/response timeout không tự tạo đúng cùng semantics với OkHttp callTimeout.

### Deadline tuyệt đối khi có nhiều service

Giả sử một API gateway nhận request với deadline còn **1,2 giây**. Nó cần gọi Catalog và Inventory. Nếu cấp cho mỗi client timeout 5 giây, tổng workflow có thể vượt deadline của caller.

Cách tốt hơn:

1. Xác định **deadline timepoint** từ yêu cầu cấp trên hoặc SLA.
2. Trước mỗi lời gọi, tính **remaining budget** từ đồng hồ monotonic.
3. Không gửi request mới nếu ngân sách còn quá ít để hoàn tất an toàn.
4. Mỗi attempt dùng giới hạn connect/read hợp lý **không vượt ngân sách còn lại**.
5. Nếu retry, phần backoff phải nằm trong cùng deadline.
6. Khi deadline hết, hủy downstream trong khả năng của transport và **không** gửi retry bổ sung.

**Đừng trộn đồng hồ thời gian hệ thống với đồng hồ monotonic** khi đo elapsed time: thay đổi NTP hoặc đồng hồ máy có thể làm sai thời gian chờ. Với Java, `System.nanoTime()` phù hợp để đo khoảng thời gian trên cùng process; khi truyền deadline qua hệ thống phân tán, cần quy ước timestamp và xử lý clock skew.

## 11. Retry làm timeout bị nhân lên như thế nào?

Giả sử một request có response timeout = **4 giây**, retry tối đa **2 lần** (tổng 3 attempts) và backoff giữa các lần thử lần lượt là **0,2 giây** và **0,5 giây**.

Nếu mỗi attempt đều có thể chờ đủ 4 giây, thời gian tổng gần đúng tối đa theo phần mô hình này là:

\[
T \approx 3 \times 4 + 0{,}2 + 0{,}5
   = 12{,}7 \text{ giây}
\]

Đây **chưa tính** mọi giai đoạn DNS/TLS/pool/serialization nếu timeout chỉ áp dụng cho response. Với các thư viện có retry ngầm, tổng thời gian thực tế có thể còn dài hơn.

Nếu đặt overall deadline = **8 giây**, attempt thứ ba chỉ được bắt đầu nếu còn đủ budget hợp lý. Đối với request ghi:

- **GET/HEAD** thông thường có thể cân nhắc retry lỗi tạm thời với backoff/jitter.
- **PUT/DELETE** có ngữ nghĩa idempotent theo HTTP nếu server tuân thủ hợp đồng, nhưng vẫn phải xét side effect và dữ liệu trạng thái.
- **POST thanh toán/tạo đơn** phải dùng idempotency key hoặc đối soát nghiệp vụ trước khi thử lại.
- **PATCH** không được mặc định an toàn để retry.
- Body publisher/stream phải **có thể phát lại** nếu muốn gửi request một lần nữa.

**Timeout không phải bằng chứng server chưa xử lý request.** Ví dụ server đã lưu đơn hàng nhưng mạng bị ngắt trước khi response đến client; retry thiếu idempotency có thể tạo đơn trùng.

## 12. Cancellation khác timeout

**Timeout** là chính sách phát hiện vượt giới hạn thời gian. **Cancellation** là thao tác yêu cầu dừng xử lý vì không cần kết quả nữa (người dùng thoát trang, workflow thất bại, deadline tổng hết, v.v.).

| Thư viện | Cách hủy điển hình | Cần chú ý |
| --- | --- | --- |
| **JDK HttpClient** | Interrupt với `send()` hoặc `CompletableFuture.cancel(...)` sau `sendAsync()` | Không chắc server ngừng xử lý; cancellation có thể tác động transport/connection |
| **Apache HttpClient 5 classic** | `HttpUriRequestBase.cancel()`/`abort()` tùy API và phiên bản | Hủy classic có thể làm đóng underlying connection; vẫn phải giải phóng response |
| **OkHttp** | `Call.cancel()` | Call object chỉ được execute/enqueue một lần; lỗi có thể qua IOException/onFailure |
| **Reactor Netty** | Cancel subscription (`Disposable.dispose()` hoặc propagation từ operator) | Tránh tự subscribe trong filter; cancellation phải được truyền tới HTTP transport |

**Không nhầm:** Gọi `cancel()` thành công chỉ xác nhận yêu cầu hủy ở phía client, **không** xác nhận transactional rollback ở phía server. Ở HTTP/2, hủy có thể dẫn đến RST_STREAM; ở HTTP/1.1, có thể phải hủy hoặc đóng connection. Cách thực thi cụ thể phụ thuộc thời điểm hủy, transport và version.

**Riêng Apache HttpClient 5:** `RequestConfig.setHardCancellationEnabled(...)` ảnh hưởng cách xử lý hủy trong **async client**; theo Javadoc, tùy chọn này không có hiệu lực đối với classic client, nơi việc cancel request có thể làm hủy underlying connection. Trên HTTP/2, cancellation theo cơ chế hủy stream, không phải quy tắc đóng socket của HTTP/1.1. Vì vậy không dùng `client.close()` hoặc đóng connection manager dùng chung như cách hủy một request.

### Cancellation của WebClient có thể bị vô hiệu hóa nếu tự subscribe

~~~java
// Không nên: chạy HTTP request bên ngoài vòng đời caller.
webClient.get()
        .uri("/v1/products/42")
        .retrieve()
        .bodyToMono(String.class)
        .subscribe(body -> System.out.println(body));
~~~

Đoạn trên minh họa một lời gọi subscribe “fire-and-forget” không có quản lý vòng đời. Nếu workflow phía trên đã bị hủy, subscription này **không tự động bị hủy theo**. Trong service reactive, nên **trả Mono/Flux lên caller** hoặc gắn subscription vào chủ sở hữu có thể dispose đúng thời điểm.

~~~java
// Đúng hướng: trả publisher cho tầng gọi hoặc framework subscribe.
Mono<String> fetchProduct(WebClient webClient) {
    return webClient.get()
            .uri("/v1/products/42")
            .retrieve()
            .bodyToMono(String.class)
            .timeout(Duration.ofSeconds(8));
}
~~~

## 13. Streaming: timeout tổng và idle timeout phải có chủ đích

Streaming làm lộ sự khác biệt ngữ nghĩa rất rõ:

### Server-Sent Events (SSE)

Một endpoint SSE có thể hoạt động hàng giờ và mỗi 15 giây phát heartbeat. Nếu đặt overall call timeout 10 giây, stream sẽ luôn bị cắt dù đang khỏe. Trong trường hợp đó nên dùng:

- Connect/TLS timeout hợp lý để phát hiện không kết nối được.
- **Idle timeout** đủ dài để cho phép heartbeat hợp lệ.
- Một giới hạn vòng đời stream nếu nghiệp vụ yêu cầu tái kết nối.
- Cancellation khi client không còn subscriber.
- Backpressure, giới hạn buffer và xử lý reconnect riêng.

### Tải file lớn

Download 500 MB có thể mất hơn 2 phút nhưng vẫn liên tục nhận dữ liệu. Nếu yêu cầu nghiệp vụ cho phép, đặt read-inactivity timeout ngắn hơn nhưng overall deadline đủ rộng cho tốc độ mạng chậm; đồng thời đặt giới hạn kích thước file, disk quota và thời gian sống tối đa.

### JSON nhỏ phục vụ request tương tác

Với GET JSON 20 KB phục vụ màn hình người dùng, một **overall deadline ngắn** thường hợp lý hơn việc cho response “drip-feed” tồn tại vô hạn. Dùng connect timeout, read inactivity timeout và deadline tổng đồng thời giúp phân loại đúng nguyên nhân.

### Đóng body là nghĩa vụ độc lập với timeout

- JDK: đóng `InputStream` từ `BodyHandlers.ofInputStream()` hoặc stream trả bởi `ofLines()`.
- Apache classic: dùng response handler có tiêu thụ entity; nếu nhận raw response, đóng response/body theo hợp đồng.
- OkHttp: luôn đóng `Response` trong try-with-resources hoặc đóng response body.
- Reactor Netty/WebClient: để decoder tiêu thụ body hoặc dùng API release phù hợp; với `DataBuffer` tự quản lý, phải giải phóng ngay cả khi lỗi/cancel.

Một stream **không được đóng** có thể giữ connection/HTTP/2 stream slot, gây pending pool và timeout cho request khác dù mạng không chậm. Tăng maxConnections trong trường hợp này chỉ che triệu chứng.

## 14. HTTP/2, proxy và nhiều route làm ngữ nghĩa timeout phức tạp hơn

Một HTTP/2 connection có thể chở nhiều stream đồng thời. Do đó:

- **Một connect timeout** liên quan mở TCP/TLS connection, không nhân theo số stream nếu connection được tái sử dụng.
- Một **stream** bị chậm không nhất thiết có socket riêng; read inactivity ở tầng connection và response ở tầng stream cần được implementation xử lý chính xác.
- Các transport có message multiplexing có thể không hỗ trợ một số timeout của API classic; Apache ghi rõ caveat này cho `responseTimeout`.
- Proxy HTTP CONNECT thêm bước negotiation; DNS có thể được giải ở client hoặc proxy tùy route.
- Redirect có thể yêu cầu mở connection khác và bắt tay TLS lại.
- Nhiều địa chỉ IP hoặc route attempts có thể khiến tổng connect time vượt timeout của một attempt, nhất là khi không có overall deadline.

Nếu yêu cầu là “mỗi REST call hoàn tất trong 8 giây”, chỉ đặt TCP connect timeout 3 giây và max pool size 20 **không đủ**. Phải xác định deadline bao gồm redirect, retry, đọc body và decoding ở tầng đang sở hữu toàn bộ thao tác.

## 15. Phân loại lỗi đúng để đưa ra quyết định

| Dấu hiệu/lỗi | Nguồn phát hiện | Có HTTP status? | Cách ứng xử |
| --- | --- | --- | --- |
| `HttpConnectTimeoutException` | JDK connect timeout | Thường không | Kiểm tra route/connectivity, có thể retry GET theo budget |
| `HttpTimeoutException` | JDK request timeout | Thường không | Kiểm tra tổng thời gian; không suy ra server chưa xử lý |
| Apache pool lease timeout | Apache connection manager | Không | Kiểm tra active/pending pool và body leaks |
| Apache socket/response timeout | Apache transport | Thường không | Kiểm tra response inactivity và policy retry |
| `SocketTimeoutException` / `InterruptedIOException` | OkHttp hoặc I/O | Thường không | Xác định connect/read/write/call phase nếu có telemetry |
| Reactor Netty `PoolAcquireTimeoutException` | Connection pool | Không | Kiểm tra pending acquisitions và pool saturation |
| Netty `ReadTimeoutException` | Response/network read inactivity | Không | Xác định response bị stall hoặc body chưa được tiêu thụ |
| Reactor Core `TimeoutException` | `Mono.timeout`/`Flux.timeout` | Không | Xem vị trí operator và deadline |
| HTTP **408** | Server | Có, status 408 | Xử lý theo hợp đồng/rate/retry budget |
| HTTP **429** | Server/gateway | Có, status 429 | Xét Retry-After và rate limiting |
| HTTP **504** | Gateway | Có, status 504 | Xét upstream/proxy timeout; retry cẩn trọng |

Trong Spring WebClient, HTTP 4xx/5xx thường trở thành `WebClientResponseException` khi dùng `retrieve()`, trong khi lỗi transport trở thành `WebClientRequestException` hoặc cause bên dưới. Đừng phân loại toàn bộ exception thành “HTTP 500” khi thực tế chưa nhận response nào.

**Lưu ý:** Tên exception cụ thể ở Apache/Netty có thể khác nhau theo version và lớp bao lỗi. Tốt hơn nên đo **giai đoạn timeout** qua instrumentation thay vì xây retry policy chỉ dựa vào một chuỗi `getMessage()`.

## 16. Nguyên tắc cấu hình trên một client đáng tin cậy

Một chính sách timeout không nên chỉ là bốn con số copy từ ví dụ. Thay vào đó:

1. Xác định **SLA của caller**: API tương tác 2 giây khác batch job 2 phút.
2. Đo **P50/P95/P99** của DNS, connect, TLS, TTFB, body và pool acquire.
3. Đặt connect timeout đủ phát hiện endpoint mất kết nối nhưng không loại nhầm route hợp lệ.
4. Đặt pool acquire timeout để tránh request xếp hàng vô hạn khi upstream quá tải.
5. Đặt read/write inactivity timeout dựa trên kích thước payload và khả năng stream.
6. Đặt **overall deadline** bao gồm retry và backoff; nếu dùng OkHttp, xem xét callTimeout; nếu dùng Reactor Mono, đặt timeout ngoài toàn pipeline cần tính.
7. Xác định **cancellation** và giải phóng response ở mọi nhánh.
8. Thống nhất **idempotency**, retry budget và cách xử lý kết quả không rõ ràng.
9. Bảo đảm có đủ metric phân biệt timeout theo giai đoạn.
10. Kiểm tra behavior bằng một server/proxy giả lập, không chỉ bằng unit test builder.

### Ví dụ chính sách minh họa cho GET JSON nhỏ

Đây là **điểm khởi đầu để benchmark**, không phải giá trị chuẩn áp dụng cho mọi môi trường:

| Giới hạn | Giá trị ví dụ |
| --- | ---: |
| Admission / queue | 500 ms |
| Pool acquire | 1 giây |
| TCP connect | 2 giây |
| TLS handshake | 3 giây |
| Response/read idle | 3 giây |
| **Overall business deadline** | **6 giây** |

Các giá trị thành phần có thể **lớn hơn tổng deadline khi cộng lại**, vì chúng bảo vệ từng giai đoạn và chỉ kích hoạt nếu giai đoạn đó diễn ra. Deadline tổng 6 giây phải hủy công việc khi đến hạn, cho dù mỗi giai đoạn chưa vượt giới hạn riêng. Nếu có retry, tổng thời gian tất cả attempts và backoff vẫn nằm trong 6 giây.

## 17. Kiểm thử timeout và cancellation bằng các lỗi mạng có kiểm soát

Không nên chỉ dùng endpoint trả 200 nhanh. Mock HTTP server, proxy thử nghiệm hoặc test environment có thể mô phỏng những tình huống khác nhau. Trong mỗi case, kiểm tra **loại lỗi và bước bị giới hạn**, không assert số mili giây tuyệt đối vì scheduler/hệ điều hành có jitter.

| Kịch bản | Kỹ thuật mô phỏng | Điều cần xác nhận |
| --- | --- | --- |
| DNS không trả lời | Resolver kiểm soát/host thử nghiệm | Tổng deadline vẫn còn hiệu lực |
| TCP connect bị treo | Địa chỉ/route kiểm soát, không dùng public host tùy ý | Connect timeout hoạt động |
| TCP refused | Server không listen ở cổng thử nghiệm | Fail nhanh, khác timeout |
| Proxy chậm CONNECT | Proxy giả lập trì hoãn tunnel | Phân biệt proxy/TCP/TLS timing |
| TLS handshake bị trì hoãn | Mock TLS endpoint hoặc proxy test | Handshake timeout/tổng deadline |
| Pool hết connection | Giữ nhiều response mở | Pending acquire timeout và giải phóng body |
| Server giữ kết nối nhưng không gửi headers | Delay first byte | Response/read timeout phát sinh |
| Header đến, body không đến | Trì hoãn DATA sau headers | Response body read timeout khác TTFB |
| Body gửi 1 byte mỗi 4 giây | Throttle/mock server | Idle timeout 5 giây có thể chưa nổ; overall deadline vẫn cần |
| Body rất lớn | Trả payload có giới hạn test | Không đọc vô hạn vào heap |
| Redirect nhiều lần | Chuỗi 302/307 | Overall deadline tính cả redirect |
| Một call retry nhiều lần | Lỗi 503/rate limit có kiểm soát | Tổng retry budget không vượt SLA |
| Cancellation giữa lúc download | Hủy future/Call/subscription | Body/connection được cleanup đúng |
| Timeout sau khi server nhận POST | Server lưu trạng thái rồi mất response | Không nhân đôi giao dịch khi retry |
| HTTP 408, 429, 504 | Server trả status tương ứng | Phân biệt HTTP response với client timeout |

### Thử nghiệm hai kiểu “server chậm” khác nhau

**Case A — Slow first byte:** server chờ 7 giây rồi mới gửi response headers. Với read/response timeout 5 giây có thể timeout nếu transport đang chờ dữ liệu. Nếu có overall deadline 4 giây, operation phải dừng sớm hơn.

**Case B — Slow drip-feed:** server gửi response headers ngay, rồi mỗi 4 giây gửi một chunk nhỏ suốt 60 giây. Read-inactivity timeout 5 giây có thể không nổ vì dữ liệu đến đều; một overall deadline 10 giây sẽ ngắt thao tác. Hai case này là kiểm thử bắt buộc trước khi so sánh read timeout giữa các thư viện.

## 18. Observability: cần đo cái gì để biết timeout nào thật sự nổ?

Log duy nhất “request timeout” là không đủ. Cần thu:

- **Client library + version**: JDK, Apache classic/async, OkHttp, Reactor Netty.
- **Method/route đã chuẩn hóa**: không ghi query secrets hoặc raw URL chứa token.
- **Connection reuse**: connection mới hay có sẵn, cùng route hay redirect.
- **Time to acquire**, DNS resolution, TCP connect, TLS handshake, request write, TTFB, body read.
- **Overall elapsed time** và deadline còn lại tại lúc thất bại.
- **Retry attempt**, backoff, loại lỗi của từng attempt, số lần redirect.
- **Pool metrics**: active/idle/pending connections và streams khi dùng HTTP/2.
- **HTTP status** nếu server thực sự đã trả status, hoặc network exception category nếu chưa có response.
- **Cancellation reason**: client disconnected, deadline exceeded, shutdown, caller cancelled.

Đo latency theo **monotonic clock** trên từng process. Với JDK và Apache, có thể dùng wrapper instrumentation quanh từng phase khi implementation hỗ trợ. Với OkHttp, **EventListener** cung cấp callback cho các mốc DNS, connect, request/response. Với Reactor Netty và Spring, tận dụng metrics/observability sẵn có thay vì tự tạo các tag chứa ID động gây cardinality lớn.

Khi log, **che Authorization, Cookie, Proxy-Authorization, Set-Cookie** và dữ liệu cá nhân trong body. Timeout không phải lý do hợp lệ để bật body logging toàn phần trên production.

## 19. Các hiểu nhầm cần tránh

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “connectTimeout=3s thì mọi request xong trong 3s” | Chỉ bảo vệ việc tạo kết nối mới, không phải toàn call |
| “readTimeout=5s nghĩa là download tối đa 5s” | Thường là khoảng chờ đọc; download có thể kéo dài nếu dữ liệu tiếp tục đến |
| “Apache responseTimeout=5s là SLA 5s” | Không phải deadline, có thể vượt khi re-execution hoặc stream |
| “JDK request.timeout chính là OkHttp callTimeout” | Hai API có phạm vi và lifecycle BodyHandler khác nhau |
| “OkHttp callTimeout chỉ đo tới lúc nhận response headers” | Bao trùm cả đọc response body và retry/redirect của call |
| “Reactor responseTimeout đo toàn bộ Mono” | Đây là timeout khoảng cách network-read, không bao trùm mọi stage |
| “Mono.timeout luôn là deadline cho Flux vô hạn” | Flux.timeout theo khoảng cách tín hiệu; stream liên tục có thể không kết thúc |
| “Pool timeout nghĩa là upstream TCP không kết nối được” | Có thể pool hết slots vì slow response/body leak |
| “Có 504 nghĩa là client socket timeout” | 504 là status của gateway |
| “Timeout chứng minh POST chưa được server lưu” | Không chứng minh; phải dùng idempotency hoặc đối soát |
| “Cancel future đồng nghĩa server đã rollback” | Cancellation là yêu cầu phía client, không phải cam kết transactional |
| “Retry thêm vài lần không ảnh hưởng tổng timeout” | Mỗi attempt/backoff có thể làm tổng thời gian tăng mạnh |
| “Tắt TLS verification giúp tránh timeout” | Làm mất an toàn, không giải quyết đúng lỗi giao thức hoặc mạng |

## 20. Checklist dành cho reviewer và người vận hành

- [ ] Biết API HTTP client đang dùng và chính xác phiên bản/transport.
- [ ] Đã tách connect timeout, pool acquire, TLS, read/write và overall deadline.
- [ ] Không sao chép cùng tên timeout giữa bốn thư viện mà không đối chiếu ngữ nghĩa.
- [ ] Chỉ rõ điều gì xảy ra khi kết nối được tái sử dụng và không cần TCP/TLS handshake.
- [ ] Có giới hạn tổng cho một thao tác nghiệp vụ gồm retry, redirect, body decode.
- [ ] Với stream dài, có chính sách idle timeout và cancellation thay vì deadline ngắn áp bừa.
- [ ] Request body có side effect có idempotency key hoặc kế hoạch đối soát khi mất response.
- [ ] Body được tiêu thụ/đóng/release đúng khi thành công, lỗi và cancel.
- [ ] Retry không làm số attempt vượt budget, có backoff/jitter và kiểm tra Retry-After khi phù hợp.
- [ ] Monitoring phân biệt HTTP 408/429/504 với exception timeout phía client.
- [ ] Có telemetry để nhìn thấy pool wait, connect, TLS, TTFB và thời gian đọc body.
- [ ] Có test slow first byte, drip-feed, reset connection, pool exhaustion và cancellation.
- [ ] Không log token, cookie, secret hoặc body nhạy cảm khi chẩn đoán.
- [ ] Thông số timeout được kiểm định bằng số liệu P95/P99 và SLA thực tế.

## 21. Câu hỏi tự kiểm tra

1. Connect timeout 3 giây có áp dụng khi client dùng connection đã có sẵn trong pool không?
2. Vì sao response gửi một chunk mỗi 4 giây có thể không bị read timeout 5 giây ngắt?
3. `HttpRequest.Builder.timeout` của JDK có giống hoàn toàn `OkHttpClient.Builder.readTimeout` không?
4. Trong Apache HttpClient 5, `connectionRequestTimeout` bảo vệ giai đoạn nào và đặt ở config nào?
5. Vì sao các phiên bản Apache hiện đại khuyến nghị `ConnectionConfig.setConnectTimeout` thay vì đặt trong RequestConfig?
6. OkHttp `callTimeout` bao gồm redirect và retry nội bộ không?
7. Reactor Netty `responseTimeout(Duration)` đo tổng thời gian tải body hay khoảng chờ network-read?
8. Cách đặt `Mono.timeout` trước và sau `retryWhen` khác nhau thế nào?
9. `Flux.timeout(Duration)` có tự đảm bảo toàn bộ stream kết thúc trong Duration đó không?
10. Khi đã gọi `CompletableFuture.cancel(true)` hoặc `Call.cancel()`, có thể kết luận server chưa tạo đơn hàng không?
11. Một HTTP 504 từ gateway và `SocketTimeoutException` khác nhau ở điểm nào?
12. Vì sao một response body không được đóng có thể khiến request khác gặp pool acquire timeout?
13. Khi có read timeout 5 giây, connect timeout 3 giây và ba lần retry, vì sao tổng vẫn có thể vượt 8 giây?
14. Có thể kiểm thử ngữ nghĩa timeout mà không dựa vào thời gian chờ thực tế của Internet như thế nào?

**Đáp án gợi ý:** (1) Không, connect timeout chỉ gắn với kết nối mới. (2) Mỗi lần đọc chờ dưới 5 giây, nên chưa vi phạm idle-read limit. (3) Không. (4) Chờ lease connection từ pool, đặt ở RequestConfig. (5) Vì API connect timeout ở RequestConfig đã deprecated; transport connection do ConnectionConfig điều khiển. (6) Có, theo phạm vi một call. (7) Khoảng chờ giữa các network reads của response. (8) Trước retry thường giới hạn mỗi attempt, sau retry bao trùm toàn pipeline. (9) Không với Flux có tín hiệu liên tục. (10) Không. (11) Một cái là HTTP status; một cái là lỗi I/O phía client. (12) Body giữ connection hoặc stream slot. (13) Timeout thành phần và backoff cộng dồn, không có overall deadline. (14) Dùng mock HTTP server/proxy có delay, throttle, giữ pool, reset stream và kiểm tra exception/cancellation.

## 22. Tài liệu tham khảo chính thức

- [JDK 21 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): connectTimeout và cấu hình dùng chung.
- [JDK 21 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): timeout cho từng request.
- [JDK 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): vòng đời body, đặc biệt ofInputStream().
- [Apache HttpClient 5.6 — RequestConfig.Builder](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html): connection lease timeout, responseTimeout và caveat về deadline/multiplexing.
- [Apache HttpClient 5.6 — ConnectionConfig](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.html): connect/socket timeout.
- [OkHttp — OkHttpClient.Builder API](https://javadoc.io/doc/com.squareup.okhttp3/okhttp/latest/okhttp3/OkHttpClient.Builder.html): connect/read/write/call timeout.
- [Reactor Netty — HTTP Client Reference, Timeout Configuration](https://projectreactor.io/docs/netty/release/reference/http-client.html): pool acquire, connect, response, TLS và proxy timeout.
- [Reactor Netty — HttpClient.responseTimeout Javadoc](https://projectreactor.io/docs/netty/release/api/reactor/netty/http/client/HttpClient.html): maxReadOperationInterval.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): retry, timeout và propagation của lỗi.

**Ghi nhớ:** Tên giống nhau không bảo đảm **ngữ nghĩa timeout giống nhau**. JDK có connect và request timeout; Apache classic chia pool, connection và response timeout; OkHttp có callTimeout bao trùm toàn bộ call; Reactor Netty kết hợp timeout transport với deadline ở publisher. Một HTTP client tin cậy phải tách **inactivity** khỏi **overall deadline**, hủy và giải phóng body đúng cách, đồng thời không tự retry những request có thể đã được server xử lý.
