# Tạo và tái sử dụng HttpClient theo cấu hình của hệ thống đích

Một ứng dụng tích hợp hiếm khi chỉ gọi một endpoint. Dịch vụ kho có thể yêu cầu HTTPS và Bearer token, cổng thanh toán có thể bắt buộc mutual TLS (mTLS), còn đối tác bên ngoài chỉ truy cập được qua proxy. Nếu tạo `HttpClient` mới cho mỗi request, ứng dụng lặp lại nhiều chi phí thiết lập kết nối và khó quản lý tài nguyên. Nếu chia sẻ một client mà không xét cấu hình của từng hệ thống đích, ứng dụng có thể dùng sai proxy, sai chứng chỉ, sai cơ chế xác thực hoặc chính sách timeout.

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, mục tiêu là thiết kế HTTP client tin cậy cho tích hợp dịch vụ: tạo URI, method, header, body, đọc phản hồi và quản lý xác thực, timeout, retry, kết nối, quan sát cùng kiểm thử lỗi mạng. Bài thuộc chương **JDK HttpClient** này tập trung vào một quyết định kiến trúc: **điều gì nên cấu hình một lần khi tạo `HttpClient`, điều gì phải tạo theo từng `HttpRequest`, và khi nào các lời gọi có thể chia sẻ cùng một client?**

## 1. Tình huống: một ứng dụng, ba hệ thống đích

Giả sử ứng dụng xử lý đơn hàng cần gọi:

| Hệ thống đích | Đặc điểm kết nối | Yêu cầu chính | Gợi ý thiết kế |
| --- | --- | --- | --- |
| **Inventory API** tại `https://inventory.example` | Nội bộ, gọi GET thường xuyên | HTTPS, Bearer token, thời gian phản hồi ngắn | Một client được tái sử dụng; token và timeout request đặt theo lời gọi |
| **Payment API** tại `https://payment.example` | Nhạy cảm và có tác dụng phụ | mTLS, quản lý chứng chỉ, kết quả POST cần idempotency | Client riêng nếu cấu hình TLS khác; không retry POST tùy tiện |
| **Partner API** tại `https://partner.example` | Truy cập qua proxy của doanh nghiệp | Proxy, xác thực phù hợp, latency cao hơn | Client riêng theo proxy/transport policy; kiểm soát redirect và timeout |

Các domain `.example` chỉ dùng để minh họa và không phải dịch vụ hoạt động. Con số timeout trong bài là mẫu để người học hiểu điểm cấu hình; khi triển khai phải đo độ trễ, mục tiêu thời gian đáp ứng và giới hạn của từng dịch vụ thật.

Một ứng dụng có thể gọi nhiều host qua **cùng một `HttpClient`** nếu các host chia sẻ chính sách cấp client. Ngược lại, các API trên cùng host vẫn có thể cần các **client riêng** khi cách thiết lập TLS, proxy, authenticator hoặc cơ chế quản lý tài nguyên khác nhau. Không áp dụng quy tắc cứng “một host bằng một client”.

## 2. Hiểu đúng ba cấp cấu hình

Với Java 11+, JDK cung cấp `java.net.http.HttpClient`. Ba đối tượng cốt lõi có vai trò khác nhau:

| Cấp | Đối tượng | Ví dụ thông tin đặt tại đây | Vòng đời |
| --- | --- | --- | --- |
| Cấp kết nối/transport | `HttpClient` | Connect timeout, phiên bản HTTP ưu tiên, proxy, TLS, redirect policy, executor, authenticator/cookie policy nếu cần | Tạo và dùng lại theo chính sách hệ thống đích |
| Cấp từng yêu cầu | `HttpRequest` | URI, method, headers, body, request timeout | Tạo mới cho mỗi yêu cầu hoặc thao tác bất biến được chủ động dùng lại |
| Cấp kết quả | `HttpResponse<T>` | Status, response headers, body đã được body handler xử lý, HTTP version thực tế | Mỗi lần gửi nhận một response hoặc exception |

`HttpClient` được cấu hình bằng builder rồi trở thành đối tượng **không thể sửa cấu hình trực tiếp** sau khi `build()`. Nó được thiết kế để sử dụng đồng thời từ nhiều luồng. `HttpRequest` cũng là đối tượng bất biến sau khi xây dựng; có thể tái sử dụng khi mọi thông tin thật sự giống nhau, nhưng với URI, token, correlation ID hoặc body thay đổi theo lần gọi, cách an toàn và rõ ràng hơn là **tạo request mới**.

~~~mermaid
flowchart LR
    C["Client dùng chung<br/>TLS / proxy / connect timeout / HTTP version"] --> R1["Request A<br/>GET + URI + Bearer A + timeout"]
    C --> R2["Request B<br/>GET + URI + Bearer B + timeout"]
    C --> R3["Request C<br/>POST + JSON + idempotency key"]
    R1 --> T["HTTP transport và kết nối tái sử dụng"]
    R2 --> T
    R3 --> T
    T --> S["Dịch vụ đích"]
    S --> H["Mỗi lần gửi trả response hoặc lỗi"]
~~~

**Không nên đặt token của từng người dùng hoặc dữ liệu một giao dịch vào một client dùng chung.** Bearer token thường thuộc request; kết nối và cấu hình TLS/proxy thuộc client. Phân tách này giúp tái sử dụng kết nối mà không trộn thông tin xác thực của các giao dịch.

## 3. Tại sao nên tạo ít HttpClient và dùng lâu?

Mỗi kết nối mới có thể phải trải qua DNS, TCP handshake và TLS handshake trước khi truyền HTTP. HTTP client còn cần quản lý socket, bộ đệm, bộ thực thi tác vụ và các trạng thái kết nối. Khi tạo client mới cho mỗi request, ứng dụng làm giảm cơ hội tái sử dụng kết nối và dễ tăng chi phí mạng, số socket, file descriptor hay số kết nối ở trạng thái chờ đóng.

~~~text
Không nên:
  Request #1 -> HttpClient mới -> kết nối mới -> API
  Request #2 -> HttpClient mới -> kết nối mới -> API
  Request #3 -> HttpClient mới -> kết nối mới -> API

Nên:
  Khởi động ứng dụng -> HttpClient dùng chung
                          |-> Request #1 -> API
                          |-> Request #2 -> API
                          |-> Request #3 -> API
                     (transport có thể dùng lại kết nối)
~~~

“Có thể” ở đây là điều kiện quan trọng: kết nối chỉ được tái sử dụng khi phù hợp với origin, giao thức, trạng thái socket và chính sách của implementation; server có thể đóng kết nối, proxy có thể ảnh hưởng đường đi, và request tiếp theo vẫn có thể cần kết nối mới. Tái sử dụng client **không bảo đảm mọi request dùng đúng một socket**.

Với HTTP/1.1, kết nối keep-alive thường giúp các request lần lượt dùng lại socket; với HTTP/2, nhiều request có thể trao đổi qua các stream đồng thời trên cùng một kết nối nếu hai đầu hỗ trợ và giới hạn stream cho phép. `HttpClient.Version.HTTP_2` là **phiên bản ưu tiên**, không bảo đảm server cuối cùng dùng HTTP/2; cần kiểm tra `HttpResponse.version()`.

### Chọn ranh giới chia sẻ

Nên nhóm các lời gọi theo **cấu hình vận chuyển giống nhau**:

- Chia sẻ client khi cùng chính sách TLS/trust store, proxy, redirect, executor và cơ chế kết nối; nhiều endpoint GET/POST có thể dùng chung.
- Tạo client khác khi cần SSLContext/mTLS riêng, proxy riêng, hoặc authenticator và cookie policy có thể gây rò rỉ phạm vi giữa các bên.
- Với nhiều tenant, không giả định tài nguyên/cookie/authenticator cấp client được phép chia sẻ; chọn chính sách cách ly theo yêu cầu bảo mật.
- Với các dịch vụ chịu mức tải khác nhau, cân nhắc quota đồng thời riêng ở tầng ứng dụng, ngay cả khi vẫn dùng chung transport.

**Điểm phân biệt:** dùng cùng một client để tiết kiệm kết nối không tương đương với cho phép mọi hệ thống đích dùng cùng chính sách bảo mật hay cùng giới hạn đồng thời.

## 4. Tạo HttpClient một lần với cấu hình tường minh

Ví dụ Java 11+ cho dịch vụ kho:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

public final class InventoryHttpClientFactory {
    private InventoryHttpClientFactory() {}

    public static HttpClient create() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .version(HttpClient.Version.HTTP_2)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
~~~

Các quyết định trong ví dụ:

| Cấu hình | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| `connectTimeout(1s)` | Giới hạn thời gian thiết lập **kết nối mới** | Không thay thế request timeout; kết nối tái sử dụng thường không trải qua pha connect mới |
| `version(HTTP_2)` | Ưu tiên HTTP/2 khi được hỗ trợ | Có thể đàm phán hoặc sử dụng HTTP/1.1; kiểm tra version của response |
| `followRedirects(NEVER)` | Không tự động đi theo 3xx | Ứng dụng chủ động xác minh đích mới, nhất là request có credential |
| `build()` | Chốt cấu hình client | Giữ object đã tạo để dùng lại; không tạo lại trong từng method xử lý request |

`HttpClient.newHttpClient()` cũng tạo một client với cấu hình mặc định và phù hợp cho thử nghiệm đơn giản. Tuy nhiên, với tích hợp vận hành thật, builder giúp làm rõ những quyết định phụ thuộc vào hệ thống đích, thay vì mặc nhiên dựa vào default của môi trường.

**Quan trọng:** `connectTimeout` chỉ kiểm soát pha kết nối theo ngữ nghĩa của JDK. Để giới hạn thời gian request, đặt `HttpRequest.Builder.timeout(...)` ở cấp request, đồng thời có ngân sách tổng thể cho chuỗi retry và các bước nghiệp vụ khác.

## 5. Giữ client dùng chung, tạo HttpRequest theo từng lời gọi

Một gateway là nơi thuận tiện để giữ client đã cấu hình và xây dựng request theo từng giao dịch. Ví dụ sau có thể biên dịch với Java 11; nó trả raw JSON để tập trung vào thiết kế HTTP. Bước ánh xạ sang DTO và phân loại lỗi được trình bày ở phần tiếp theo.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;
import java.util.function.Supplier;

public final class InventoryGateway {
    private final HttpClient client;
    private final URI origin;
    private final Supplier<String> accessTokenSupplier;

    public InventoryGateway(
            HttpClient client,
            URI origin,
            Supplier<String> accessTokenSupplier) {
        this.client = Objects.requireNonNull(client);
        this.origin = Objects.requireNonNull(origin);
        this.accessTokenSupplier = Objects.requireNonNull(accessTokenSupplier);

        // Bài tập dùng origin thuần, ví dụ https://inventory.example.
        if (!"https".equalsIgnoreCase(origin.getScheme())
                || origin.getHost() == null
                || (origin.getRawPath() != null
                    && !origin.getRawPath().isEmpty()
                    && !origin.getRawPath().equals("/"))
                || origin.getRawQuery() != null
                || origin.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "origin must be an HTTPS origin without path/query/fragment");
        }
    }

    public String getStockJson(String sku)
            throws IOException, InterruptedException {
        Objects.requireNonNull(sku);
        String encodedSku = URLEncoder.encode(
                sku, StandardCharsets.UTF_8);
        URI uri = origin.resolve(
                "/api/stocks?sku=" + encodedSku);

        String accessToken = Objects.requireNonNull(
                accessTokenSupplier.get(), "accessToken");
        if (accessToken.isBlank()) {
            throw new IllegalStateException("Missing access token");
        }

        // Tạo request mới: URI, token và timeout theo thao tác hiện tại.
        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken)
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (response.statusCode() != 200) {
            // Ví dụ tối giản; production cần phân loại từng nhóm lỗi.
            throw new IOException(
                    "Inventory returned HTTP " + response.statusCode());
        }
        return response.body();
    }
}
~~~

Lúc khởi tạo ứng dụng, tạo gateway với client dùng chung:

~~~java
// Ví dụ khởi tạo ở composition root / dependency injection.
HttpClient inventoryClient = InventoryHttpClientFactory.create();

InventoryGateway inventory = new InventoryGateway(
        inventoryClient,
        URI.create("https://inventory.example"),
        () -> tokenService.currentAccessToken());

// tokenService là dịch vụ quản lý token của ứng dụng;
// mỗi lần gọi sẽ lấy token hiện hành qua Supplier.
~~~

Trong ứng dụng Spring, có thể khai báo `HttpClient` và `InventoryGateway` như các singleton bean theo dependency. Với Java thuần, giữ chúng trong cấu hình khởi động hoặc dependency container của ứng dụng. Không đặt `InventoryHttpClientFactory.create()` bên trong `getStockJson`.

Ví dụ dùng `URLEncoder` **chỉ cho giá trị query parameter** theo quy tắc form encoding; không dùng `URLEncoder` mã hóa toàn bộ URI hoặc path. URI builder của Spring hỗ trợ tạo URI phức tạp dễ kiểm soát hơn. Tránh nhận toàn bộ URL từ người dùng rồi gọi trực tiếp; nên cố định origin hoặc dùng allowlist để hạn chế SSRF.

### Vì sao dùng Supplier cho token?

Access token có thể hết hạn hoặc thay đổi. Nếu lưu một token làm field cố định khi tạo singleton gateway, request trong nhiều giờ sau có thể vẫn gửi token cũ. `Supplier<String>` cho phép lấy token hiện hành trên mỗi lời gọi mà không phải tạo lại `HttpClient`.

Điều đó **không tự xây dựng cơ chế refresh token**: nơi cung cấp token phải quản lý thời hạn, đồng bộ refresh và lỗi xác thực phù hợp. Không log token, không ghi nó vào URI hay metric labels. Nếu các request thuộc nhiều người dùng, token supplier cần nhận ngữ cảnh xác thực đúng của **từng request**; không dùng một singleton lưu mutable “current user token”.

## 6. Đưa cấu hình của hệ thống đích vào đúng cấp

Một lỗi kiến trúc phổ biến là đặt mọi giá trị cấu hình vào builder của client, hoặc ngược lại cố gắng thay proxy/TLS cho từng request. Phân loại như sau:

| Quyết định | Cấp phù hợp | Vì sao |
| --- | --- | --- |
| TLS trust/mTLS identity | `HttpClient.Builder.sslContext` | Định nghĩa bối cảnh bảo mật của kết nối |
| Proxy | `HttpClient.Builder.proxy` | Quyết định đường mạng dùng cho kết nối |
| Connect timeout | `HttpClient.Builder.connectTimeout` | Thuộc thiết lập kết nối mới |
| HTTP version ưu tiên | `HttpClient.Builder.version` | Chính sách protocol dùng chung; request cũng có thể đề xuất version |
| Redirect policy | `HttpClient.Builder.followRedirects` | Chính sách client khi gặp response 3xx |
| Authenticator/HTTP cookies (nếu dùng) | Cấp `HttpClient` | Có thể giữ trạng thái và scope; phải xét cách ly |
| URI, method, query, body | `HttpRequest.Builder` | Gắn với thao tác nghiệp vụ cụ thể |
| Bearer token, correlation ID, idempotency key | Header của `HttpRequest` | Thay đổi theo giao dịch, quyền hoặc lần thử |
| Request timeout | `HttpRequest.Builder.timeout` | Có thể khác nhau giữa GET nhanh và truy vấn chậm |
| Retry, deadline, concurrency limit | Lớp gateway/resilience quanh client | Phụ thuộc nghiệp vụ và khả năng lặp an toàn |

### Hai hệ thống đích dùng hai client khác cấu hình

~~~java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;
import javax.net.ssl.SSLContext;

HttpClient inventoryClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

// mTlsContext cần được khởi tạo từ key/trust material tin cậy,
// không sử dụng TrustManager bỏ qua xác minh chứng chỉ.
SSLContext mTlsContext = obtainConfiguredMtlsContext();

HttpClient paymentClient = HttpClient.newBuilder()
        .sslContext(mTlsContext)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpClient partnerClient = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.internal.example", 8080)))
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Đây là **đoạn cấu hình minh họa**, không phải chương trình độc lập có thể chạy ngay: `obtainConfiguredMtlsContext()` tượng trưng cho logic tải key store/trust store bảo mật của hệ thống. Không dùng ví dụ này để tắt hostname verification hoặc tin mọi chứng chỉ. Nếu proxy yêu cầu xác thực, cần cấu hình cơ chế xác thực proxy tương ứng và bảo vệ credential.

Các giá trị mTLS và proxy là **tài nguyên nhạy cảm**: lưu đường dẫn/chứng chỉ/secret trong cơ chế cấu hình phù hợp, quản lý vòng đời khóa, tránh đưa private key hay mật khẩu vào source code. Một `SSLContext` phục vụ mTLS phải được tạo từ chính sách tin cậy và định danh client chính xác của hệ thống đích.

### Đừng nhân bản client chỉ vì timeout request khác nhau

Ví dụ `GET /api/stocks` cần timeout 2 giây, còn `GET /api/reports` cho phép 10 giây. Nếu cả hai dùng cùng TLS, proxy và chính sách kết nối, chúng có thể dùng chung client:

~~~java
HttpRequest quickRequest = HttpRequest.newBuilder(stockUri)
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

HttpRequest reportRequest = HttpRequest.newBuilder(reportUri)
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();

// Cả hai có thể gửi qua cùng một HttpClient cấu hình chung.
~~~

Tách client chỉ để đặt hai request timeout khác nhau sẽ tạo thêm ranh giới transport không cần thiết. Ngược lại, nếu hai API đòi hỏi mTLS/proxy khác nhau thì request timeout riêng **không giải quyết** sự khác biệt đó.

## 7. Tái sử dụng kết nối, pooling và giới hạn đồng thời

JDK `HttpClient` tự quản lý việc tái sử dụng kết nối. Trong API chuẩn Java 11, không có builder public tương đương `ConnectionProvider.maxConnections(...)` hay `pendingAcquireMaxCount(...)` của Reactor Netty để cấu hình pool riêng cho từng client theo cùng cách. Một số tùy chỉnh implementation có thể tồn tại qua system properties, nhưng không nên coi chúng là hợp đồng portable cho chính sách giới hạn tải của ứng dụng.

**Tái sử dụng client không tự giới hạn số lời gọi đang thực hiện.** Dù nhiều kết nối/stream có thể được sử dụng, việc gửi đồng loạt hàng nghìn GET vẫn có thể tạo sức ép lên bộ nhớ, socket, hàng chờ và dịch vụ đích. Do đó nên có quota đồng thời ở tầng gateway, được chia sẻ bởi các caller cùng gọi một dependency.

Ví dụ giới hạn **20 lời gọi đồng bộ** cùng lúc:

~~~java
import java.io.IOException;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class LimitedInventoryGateway {
    private final InventoryGateway delegate;
    private final Semaphore slots = new Semaphore(20);

    public LimitedInventoryGateway(InventoryGateway delegate) {
        this.delegate = delegate;
    }

    public String getStockJson(String sku)
            throws IOException, InterruptedException {
        if (!slots.tryAcquire(250, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException(
                    "Inventory concurrency limit reached");
        }
        try {
            return delegate.getStockJson(sku);
        } finally {
            slots.release();
        }
    }
}
~~~

Mọi caller phải dùng **cùng instance** `LimitedInventoryGateway` thì giới hạn 20 mới áp dụng cho nhóm đó. `tryAcquire` có thời gian chờ hữu hạn; nếu không có suất, ứng dụng báo lỗi quá tải sớm. Đây là mẫu **blocking**, phù hợp môi trường đồng bộ với số thread được quản lý. Không chặn event-loop thread để đợi `Semaphore` trong ứng dụng reactive; ở đó nên dùng bulkhead không chặn hoặc cơ chế giới hạn publisher.

Khoảng 250 ms chờ slot, 1 giây connect timeout và 2 giây request timeout trong các ví dụ **không tự động hợp thành deadline 2 giây**. Nếu yêu cầu nghiệp vụ phải xong trong 2,5 giây, gateway cần giữ **deadline tổng thể**, trừ thời gian đã chờ ở mỗi bước và giới hạn thời gian cho mọi attempt còn lại.

### HTTP/1.1 và HTTP/2 thay đổi cách hiểu giới hạn kết nối

- **HTTP/1.1:** các kết nối keep-alive có thể dùng lại cho các request tiếp theo; cách dùng phổ biến không đưa nhiều response đang xử lý song song lên cùng một socket.
- **HTTP/2:** có thể multiplex nhiều stream trên một socket, nhưng vẫn có giới hạn stream và flow control. Một socket không có nghĩa chỉ một request in-flight.
- **Connection pool:** là tập tài nguyên truyền thông, không phải cache response hoặc hàng đợi nghiệp vụ.
- **Thread pool:** thực thi mã Java; số thread không nhất thiết bằng số socket hoặc số request. Với `sendAsync`, caller thread không phải chặn để chờ response như `send`.

Khi đánh giá hiệu năng, đo throughput, latency, timeout, số request in-flight và sức khỏe upstream. Đừng suy ra cần tăng socket chỉ từ việc số lời gọi tăng.

## 8. Đồng bộ và bất đồng bộ đều dùng cùng một client

### Gọi đồng bộ với send

~~~java
HttpResponse<String> response = inventoryClient.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

`send` chặn caller thread cho đến khi có phản hồi theo body handler hoặc gặp exception. Phù hợp với luồng ứng dụng blocking (ví dụ controller servlet hoặc tác vụ nền đồng bộ), nhưng cần tính đủ số thread bị giữ khi upstream chậm.

### Gọi bất đồng bộ với sendAsync

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> jsonFuture =
        inventoryClient.sendAsync(
                request, HttpResponse.BodyHandlers.ofString())
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Inventory HTTP " + response.statusCode());
            }
            return response.body();
        });
~~~

`sendAsync` trả `CompletableFuture` để phần còn lại của ứng dụng có thể tiếp tục công việc, nhưng **không khiến HTTP request miễn phí**: socket, body buffers, số request đang chờ và thread thực thi callback vẫn tiêu thụ tài nguyên. `thenApply` có thể thực thi trên thread hoàn tất future; tránh chạy thao tác chặn kéo dài trong callback. Nếu cần tách việc CPU nặng hoặc blocking, dùng `thenApplyAsync(..., executor)` với executor được giới hạn và quản lý vòng đời.

Không gọi `join()` ngay sau `sendAsync` nếu mục tiêu là giải phóng caller thread; hành động đó khiến luồng gọi vẫn đứng chờ. Mỗi lần gửi có thể dùng **cùng một instance** `inventoryClient`, bất kể caller chọn `send` hay `sendAsync`.

### Có cần cung cấp executor riêng cho HttpClient?

`HttpClient.Builder.executor(Executor)` cho phép truyền executor thực thi công việc bất đồng bộ theo thiết kế JDK. Đây là cấu hình tùy chọn; client vẫn có cơ chế executor mặc định khi không cung cấp. Nếu dùng executor riêng:

1. Không trộn tác vụ có thể chặn lâu với executor đang chịu trách nhiệm các callback/I/O quan trọng mà không hiểu hậu quả.
2. Quan sát queue, thread và rejection policy; đừng tạo queue vô hạn che dấu quá tải.
3. Quản lý executor như tài nguyên sống lâu cùng client; đừng shutdown ngay sau mỗi request khi vẫn có công việc đang chạy.

Không nên tự giả định JDK `HttpClient` có mô hình event loop, thread pool hoặc API pooling giống Reactor Netty chỉ vì cả hai đều có giao diện bất đồng bộ.

## 9. Vòng đời của HttpClient khi ứng dụng khởi động và dừng

Quy trình vận hành nên là:

~~~mermaid
flowchart TD
    A["Đọc cấu hình hệ thống đích và secret reference"] --> B["Tạo HttpClient theo nhóm transport policy"]
    B --> C["Tạo gateway/service dùng chung client"]
    C --> D["Nhận các lời gọi nghiệp vụ"]
    D --> E["Tạo HttpRequest riêng cho lần gọi"]
    E --> F["send hoặc sendAsync trên client dùng chung"]
    F --> G["Đọc/đóng body, phân loại response hoặc lỗi"]
    G --> D
    D --> H["Ứng dụng ngừng tiếp nhận công việc"]
    H --> I["Chờ hoặc hủy request còn chạy theo chính sách"]
    I --> J["Giải phóng tài nguyên thuộc vòng đời ứng dụng"]
~~~

**JDK version có ảnh hưởng tới API đóng client:** các bản JDK mới hơn, từ Java 21, cung cấp thêm cơ chế shutdown/close cho `HttpClient`; API Java 11 ban đầu không có cùng tập phương thức quản lý vòng đời đó. Vì vậy, trong mã phải chọn cách quản lý tài nguyên tương ứng với phiên bản JDK sử dụng. Không tạo `HttpClient` trong khối `try-with-resources` mỗi request trên JDK mới rồi đóng ngay, vì như vậy triệt tiêu lợi ích chia sẻ.

Việc giải phóng body có liên quan trực tiếp đến reuse:

| Body handler | Đặc điểm | Trách nhiệm |
| --- | --- | --- |
| `BodyHandlers.ofString()` | Thu nhận nội dung response thành chuỗi | Tránh response quá lớn gây ngốn bộ nhớ |
| `BodyHandlers.ofByteArray()` | Thu toàn bộ body vào byte array | Kiểm soát kích thước payload |
| `BodyHandlers.ofInputStream()` | Đọc body dạng stream | Đọc hết hoặc đóng stream đúng cách |
| `BodyHandlers.discarding()` | Loại bỏ body khi không cần sử dụng | Tiện khi chỉ cần status; vẫn xử lý vòng đời response |
| Subscriber/handler tự xây dựng | Phục vụ streaming hoặc kiểm soát bộ nhớ | Quản lý backpressure, hủy, hoàn tất và cleanup |

Nếu dùng streaming handler mà không tiêu thụ hoặc không đóng luồng, tài nguyên kết nối có thể không được hoàn trả/reuse như mong đợi. Khi shutdown ứng dụng, nên ngừng tiếp nhận yêu cầu mới, xử lý các in-flight request trong một khoảng ngân sách, rồi giải phóng tài nguyên mà ứng dụng thực sự sở hữu. Đừng đóng executor hoặc SSL-related resource dùng chung khi thành phần khác vẫn cần chúng.

## 10. Xử lý timeout, lỗi và retry mà không đánh mất an toàn

Giữ client lâu dài mới chỉ giải quyết vòng đời transport. Mỗi lời gọi vẫn phải đối mặt với DNS, TCP, TLS, timeout, HTTP 4xx/5xx, response body sai và tình huống server đã xử lý nhưng response không đến client.

**Ba lớp giới hạn thời gian cần phân biệt:**

1. **Connect timeout:** dùng khi tạo kết nối; không bao gồm thời gian request chờ slot của gateway và không thay thế thời gian đọc response.
2. **Request timeout:** đặt tại `HttpRequest`, giới hạn quá trình chờ phản hồi theo ngữ nghĩa JDK; phải xét cách đọc body và xử lý bất đồng bộ cụ thể.
3. **Deadline nghiệp vụ:** giới hạn tổng của admission queue, mọi attempt, backoff, decode và phần xử lý ứng dụng. Phải tự điều phối khi có retry.

Một cách phân loại lỗi thực tế:

| Trường hợp | Dấu hiệu Java/HTTP | Phản ứng đề xuất |
| --- | --- | --- |
| Kết nối mới quá chậm | `HttpConnectTimeoutException` | Kiểm tra host/proxy/TLS/network; retry chỉ khi an toàn và còn ngân sách |
| Request vượt thời gian | `HttpTimeoutException` | Ghi timeout và trạng thái kết quả có thể chưa biết |
| Lỗi mạng khác | `IOException` và các subtype | Phân loại DNS/TLS/reset, không coi là HTTP 500 |
| Caller bị ngắt | `InterruptedException` | Tôn trọng hủy; nếu bắt để chuyển lỗi, khôi phục interrupt flag |
| HTTP 401/403 | Có response, status báo lỗi auth/permission | Xem token, quyền; không retry nguyên request vô hạn |
| HTTP 429 hoặc 503 | Có response, upstream có thể tạm quá tải | Có thể retry hữu hạn với backoff/jitter và `Retry-After` |
| HTTP 200 nhưng JSON không hợp lệ | HTTP thành công, dữ liệu sai contract | Báo lỗi parse/schema riêng |

Khi bắt timeout, thứ tự bắt subtype phải phù hợp:

~~~java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

try {
    String json = inventory.getStockJson("SKU-42");
    // Parse JSON và kiểm tra schema tại đây.
} catch (HttpConnectTimeoutException e) {
    // Timeout khi thiết lập kết nối.
} catch (HttpTimeoutException e) {
    // Timeout khi chờ request/response.
} catch (IOException e) {
    // Lỗi I/O khác hoặc lỗi HTTP được gateway ví dụ chuyển thành IOException.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Dừng xử lý theo chính sách của luồng gọi.
}
~~~

JDK `HttpClient` không cung cấp một bộ chính sách retry nghiệp vụ tự động và đa năng cho 429, 503, backoff, idempotency và deadline. Một số hành vi thử lại bên trong transport có thể phụ thuộc implementation; **không dựa vào chúng** để giải quyết retry nghiệp vụ. Hãy viết hoặc dùng một lớp điều phối retry rõ ràng, có số attempt tối đa và kiểm thử được.

Đặc biệt, `POST /payments` hoặc `POST /reservations` bị timeout **không chứng minh server chưa xử lý request**. Nếu API hỗ trợ `Idempotency-Key` thì key phải ổn định cho cùng thao tác qua các lần thử và server cần thực sự đảm bảo xử lý idempotent. Nếu không hỗ trợ, phải tra cứu hoặc đối soát trạng thái trước khi tạo lại tác dụng phụ.

## 11. Bảo mật: tính dùng chung không đồng nghĩa chia sẻ credential

Mỗi hệ thống đích có boundary bảo mật riêng. Khi cấu hình client:

- Luôn ưu tiên HTTPS; giữ kiểm tra chứng chỉ và hostname. Không dùng `TrustManager` “tin mọi chứng chỉ” để chữa lỗi TLS.
- Chỉ sử dụng trust store, client key và mTLS identity tương ứng với upstream được phép; có chính sách thay đổi chứng chỉ khi xoay vòng.
- Dùng Bearer token trong header từng request, lấy từ nguồn quản lý secret/token; không log hoặc đưa token vào query string.
- Nếu dùng `HttpClient.Builder.authenticator(...)` hoặc `cookieHandler(...)`, xem chúng là state/phạm vi cấp client và đánh giá khả năng chia sẻ giữa host hoặc tenant.
- Cố định đích hoặc kiểm soát danh sách host/scheme được phép; không gửi client có credential đến URL do người dùng kiểm soát.
- Theo dõi response 3xx nhưng kiểm tra `Location` trước khi tự động gọi theo; chính sách `Redirect.NEVER` trong ví dụ giúp tránh chuyển tiếp credential ngoài ý muốn.
- Không ghi raw header `Authorization`, private key, full query chứa dữ liệu cá nhân hoặc body nhạy cảm vào log/trace.

Một gateway nên làm lộ ra **API nghiệp vụ** như `inventory.getAvailableStock(sku)`, không cho mọi caller tự ghép URL và header nhạy cảm. Cấu hình transport được tập trung, dễ audit và dễ kiểm thử.

## 12. Quan sát hiệu quả tái sử dụng client

Chỉ số “đã dùng singleton” chưa đủ để kết luận tích hợp vận hành tốt. Cần quan sát độ trễ, lỗi và tải thực tế:

| Tín hiệu | Mục đích | Lưu ý |
| --- | --- | --- |
| Thời gian tổng một thao tác | Thấy độ trễ mà nghiệp vụ chịu | Bao gồm cả chờ quota, attempt, retry, parse |
| Thời gian mỗi HTTP attempt | Biết request nào gây chậm | Ghi attempt number và dependency |
| Số request đang in-flight | Phát hiện upstream bị dồn tải | Đặt giới hạn theo dependency |
| Connect timeout, request timeout | Phân biệt lỗi kết nối và phản hồi | Không gộp mọi timeout thành một lỗi |
| Số HTTP 429/5xx | Phát hiện rate limit/sự cố upstream | Phân loại theo method và route mẫu |
| HTTP version thực tế | Kiểm chứng HTTP/2 negotiation | Lấy từ `HttpResponse.version()` |
| Retry count, backoff, final outcome | Biết retry có cải thiện hay khuếch đại tải | Đếm cả request cuối cùng thất bại |
| CPU/thread/socket và tài nguyên mạng | Phát hiện cấu hình có chi phí bất thường | Dùng JFR, OS metric, APM phù hợp |

JDK `HttpClient` không có cùng tập metric pool public như mọi HTTP client bên ngoài. Có thể instrument ở tầng gateway, sử dụng các công cụ runtime/JFR/OS có sẵn và đo phía server/proxy; không khẳng định lấy được `activeConnections` hay `pendingAcquire` trực tiếp từ một API portable của `HttpClient`.

Ví dụ log có cấu trúc khi một GET thất bại:

~~~json
{
  "dependency": "inventory",
  "method": "GET",
  "route": "/api/stocks",
  "status": 503,
  "attempt": 2,
  "elapsed_ms": 740,
  "http_version": "HTTP_2",
  "outcome": "upstream_unavailable",
  "trace_id": "4d1e...a91b"
}
~~~

Log minh họa không chứa token, cookie, SKU hoặc JSON body. Nếu cần correlation ID trong header để nối trace, tạo theo phạm vi thao tác và truyền qua request; bảo vệ thông tin có thể định danh người dùng.

## 13. Kiểm thử cấu hình và vòng đời với lỗi mạng bất thường

Nên dùng mock HTTP server hoặc môi trường kiểm thử kiểm soát được response, độ trễ và lỗi kết nối. Các bài thử cần kiểm chứng **hành vi**, không chỉ kiểm tra identity của object `HttpClient`.

| Kịch bản | Cách mô phỏng | Điều cần chứng minh |
| --- | --- | --- |
| Nhiều GET liên tiếp | Trả 200 JSON nhanh | Gateway giữ một client dùng chung; request và token đúng từng lần |
| Nhiều GET song song | Gửi đồng thời, server xử lý có trễ | Không trộn token/correlation ID; giới hạn concurrency thực sự có tác dụng |
| Token được xoay vòng | Supplier trả token mới sau lần gọi trước | Request mới dùng token mới mà không tạo client mới |
| Response HTTP/1.1 | Mock server chỉ hỗ trợ 1.1 | Client ưu tiên 2 nhưng xử lý response 1.1 bình thường |
| Redirect sang host khác | 302 + `Location` bên ngoài allowlist | Không tự chuyển Bearer token tới host khác |
| Proxy lỗi hoặc không truy cập được | Proxy giả lập từ chối/ngắt | Lỗi được phân loại đúng; connect timeout hợp lý |
| Chứng chỉ TLS sai | Mock TLS server cert không hợp lệ | Client từ chối kết nối; không bỏ qua xác minh |
| Phản hồi chậm | Delay vượt request timeout | Giao dịch dừng đúng ngân sách; metric ghi timeout |
| 503 rồi 200 | Mock trả lỗi tạm rồi thành công | Retry hữu hạn, backoff/jitter và deadline được giữ |
| Response body lớn | Trả payload vượt giới hạn | Không giữ body vô hạn trong bộ nhớ hoặc thiếu kiểm soát |
| Stream không đọc hết | Sử dụng `ofInputStream` và hủy giữa chừng | Stream được đóng; không giữ socket mãi |
| POST đã xử lý nhưng mất response | Server lưu giao dịch rồi ngắt kết nối | Retry không gây giao dịch trùng khi đã thiết kế idempotency |
| Gateway bị quá tải | Nhiều caller vượt quota | Trả lỗi quá tải sớm; không tạo số request vô hạn |

### Thử nghiệm A/B về vòng đời client

Trong môi trường benchmark riêng, giữ cùng lượng tải và cùng upstream để so sánh:

1. Cách A: tạo `HttpClient` mới bên trong mỗi lời gọi.
2. Cách B: khởi tạo `HttpClient` một lần rồi dùng cho mọi lời gọi tương thích.
3. Đo p50/p95 latency, throughput, CPU, số kết nối mới và số lần bắt tay TLS nếu công cụ quan sát hỗ trợ.
4. Lặp lại sau khi tăng concurrency và latency của mock server.

Kết quả phụ thuộc môi trường, giao thức, thời gian giữ kết nối và năng lực upstream. Không tự đưa ra tỷ lệ cải thiện cố định. Nếu dùng HTTP/2, giải thích vì sao số kết nối thấp vẫn có thể phục vụ nhiều request đang chạy.

## 14. Bài thực hành: thiết kế ClientRegistry cho ba upstream

**Đề bài:** xây dựng `ClientRegistry` hoặc cấu hình dependency injection để cung cấp client cho inventory, payment và partner. Chỉ xây dựng những cấu hình transport thật sự khác nhau; giữ request-specific fields ở gateway.

Yêu cầu:

1. Vẽ ma trận policy cho từng upstream: origin, TLS/mTLS, proxy, connect timeout, HTTP version, redirect, credential scope và giới hạn in-flight.
2. Khởi tạo client lúc ứng dụng bắt đầu; chứng minh các lời gọi đồng thời tới cùng upstream tái sử dụng cùng instance.
3. Đặt timeout request riêng cho `GET /api/stocks` và một báo cáo dài hơn; không nhân bản client chỉ vì timeout khác.
4. Lấy access token qua cơ chế cung cấp token trên mỗi lần gọi; không hard-code token hoặc lưu mutable token của người dùng vào singleton client.
5. Giới hạn tổng lời gọi đồng thời tới inventory; có deadline end-to-end bao gồm thời gian chờ quota.
6. Giải mã HTTP status, headers/body và phân loại 401, 429, 503, timeout, SSL lỗi, dữ liệu không hợp lệ.
7. Thiết kế retry chỉ cho trường hợp an toàn; với POST thanh toán, minh họa idempotency key/đối soát.
8. Xử lý shutdown và đóng streaming body đúng cách theo phiên bản JDK đang sử dụng.
9. Chạy bảng kiểm thử lỗi mạng, ghi số liệu độ trễ, timeout và retry; chứng minh không có credential xuất hiện trong log.

Mẫu kết quả:

| Hệ thống | Policy TLS/proxy | Client chia sẻ ở đâu? | Timeout connect/request | Max in-flight | Phương án lỗi |
| --- | --- | --- | --- | --- | --- |
| Inventory | *(điền)* | *(điền)* | *(điền)* | *(điền)* | *(điền)* |
| Payment | *(điền)* | *(điền)* | *(điền)* | *(điền)* | *(điền)* |
| Partner | *(điền)* | *(điền)* | *(điền)* | *(điền)* | *(điền)* |

### Câu hỏi tự kiểm tra

1. Vì sao tạo một `HttpClient` mới mỗi lần gọi API thường làm tăng chi phí kết nối, kể cả khi endpoint không đổi?
2. Có thể dùng cùng một `HttpClient` gọi hai host khác nhau không? Khi nào cần tách?
3. Vì sao `HttpRequest` chứa token theo request nhưng `HttpClient` chứa proxy/TLS policy?
4. Connect timeout 1 giây có bảo đảm request hoàn thành sau 1 giây không?
5. Vì sao `version(HTTP_2)` không đồng nghĩa mọi response đều sử dụng HTTP/2?
6. Tại sao cùng một client không bảo đảm số lượng request in-flight được giới hạn?
7. Khi dùng `BodyHandlers.ofInputStream()`, hành động nào cần làm để tránh giữ tài nguyên lâu?
8. Vì sao timeout sau POST không chứng minh phía server chưa thực hiện giao dịch?
9. Nếu toàn hệ thống dùng Bearer token riêng cho mỗi người dùng, có nên lưu token hiện tại vào field mutable của singleton gateway không?
10. Khi chuyển từ `send` sang `sendAsync`, những tài nguyên nào vẫn cần giới hạn và quan sát?

**Tiêu chí hoàn thành:** người học phân biệt được cấu hình **thuộc client** với dữ liệu **thuộc request**, tạo client ở vòng đời ứng dụng, chia sẻ có chủ đích theo transport policy của hệ thống đích, quản lý được timeout và đồng thời, giữ an toàn credential, biết quan sát lỗi và chứng minh hành vi bằng kiểm thử. Đây là nền tảng để triển khai một HTTP client tích hợp có khả năng vận hành, dù phía trên nó là Java thuần, Spring `RestClient` hay `WebClient`.
