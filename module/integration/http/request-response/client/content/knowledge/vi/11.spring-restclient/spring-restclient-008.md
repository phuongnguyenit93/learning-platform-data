# Interceptor, initializer và ClientHttpRequestFactory

Khi ứng dụng dùng **Spring RestClient** để gọi một dịch vụ khác, câu lệnh `client.get().uri(...).retrieve().body(...)` chỉ mô tả phần nhìn thấy ở tầng nghiệp vụ. Phía dưới còn ba điểm mở rộng dễ bị nhầm lẫn: **`ClientHttpRequestInitializer`** chuẩn bị request, **`ClientHttpRequestInterceptor`** can thiệp chuỗi thực thi, còn **`ClientHttpRequestFactory`** quyết định cách tạo request và sử dụng HTTP transport. Hiểu ranh giới của chúng giúp đặt header và xác thực đúng chỗ, đo độ trễ chính xác, giới hạn kết nối, thiết lập timeout và tránh ghi log bí mật hoặc gây tác dụng phụ ngoài ý muốn.

Bài thuộc chương **Spring RestClient** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Theo mục tiêu thiết kế HTTP client tin cậy, ta sẽ dùng ba thành phần này cùng URI, phương thức, header, response, TLS, retry, quan sát và kiểm thử lỗi mạng. Ví dụ chính dùng Spring Framework **6.1+**, Java 17+; cần đối chiếu API cụ thể nếu dự án dùng Spring 7 hoặc request factory/transport khác.

## 1. Bối cảnh: gọi Inventory API từ dịch vụ đặt hàng

Giả sử ứng dụng gọi dịch vụ kho để xem số lượng sản phẩm còn lại:

~~~http
GET /api/stocks?sku=SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
X-Correlation-ID: order-682-trace-1
X-Client-Name: order-service
~~~

Server có thể trả 200 với JSON, 401 khi token sai, 429 khi bị giới hạn tải, 503 khi quá tải, hoặc ngắt kết nối trước khi gửi body. Một tích hợp có khả năng vận hành phải giải quyết đồng thời:

- **Header chung** của ứng dụng: tên client, loại nội dung chấp nhận, một số metadata không nhạy cảm.
- **Header theo từng lời gọi**: bearer token, correlation ID, idempotency key và trạng thái nghiệp vụ.
- **Theo dõi lời gọi**: thời gian chờ, mã HTTP, nhóm lỗi, trace/span mà không log token hoặc dữ liệu riêng tư.
- **Hạ tầng kết nối**: DNS/TCP/TLS, proxy, connection reuse/pool, connect/response timeout và chính sách bảo mật.

Nếu đặt cả bốn nhu cầu vào một interceptor duy nhất, code khó kiểm soát, có thể đệm body lớn trong RAM và dễ che giấu thời gian chờ kết nối. Cách thiết kế tốt hơn là đặt từng trách nhiệm ở đúng tầng.

## 2. Sơ đồ: ba điểm mở rộng nằm ở đâu?

~~~mermaid
flowchart TD
    A["Ứng dụng gọi RestClient GET/POST"] --> B["RestClient chuẩn bị method, URI, headers và body"]
    B --> C["ClientHttpRequestFactory tạo HTTP request"]
    C --> D["ClientHttpRequestInitializer tùy chỉnh request"]
    D --> E["Chuỗi ClientHttpRequestInterceptor"]
    E --> F["HTTP transport thực thi I/O"]
    F --> G["Dịch vụ đích"]
    G --> F
    F --> E
    E --> H["RestClient xử lý status và HttpMessageConverter"]
    H --> I["DTO, ResponseEntity hoặc exception"]
~~~

Sơ đồ là **mô hình khái niệm**. Chi tiết bọc factory, viết request body và gọi initializer/interceptor tùy phiên bản implementation; không nên suy ra mọi callback nhìn thấy cùng một trạng thái của request tại mọi thời điểm. Điều cần nhớ là **factory cung cấp request/transport, initializer tùy chỉnh request trước khi dùng, interceptor bao quanh việc thực thi**.

| Điểm mở rộng | Interface Spring | Thao tác thường làm | Điều không nên kỳ vọng |
| --- | --- | --- | --- |
| **Initializer** | `ClientHttpRequestInitializer` | Đặt header mặc định, cấu hình thuộc tính request trước khi dùng | Không có `ClientHttpResponse`, không phải điểm xử lý retry/status |
| **Interceptor** | `ClientHttpRequestInterceptor` | Bổ sung trace header, đo/log metadata, thay đổi hoặc chặn request, kiểm soát chuỗi thực thi | Không phải bộ quản lý pool/TLS; có thể gây buffer request body |
| **Request factory** | `ClientHttpRequestFactory` | Tạo `ClientHttpRequest` bằng JDK/Apache/Jetty hoặc transport phù hợp | Không hiểu quy tắc idempotency, nghiệp vụ hay JSON schema |

`RestClient` **vẫn là API đồng bộ** dù chọn request factory dựa trên HTTP client có I/O bất đồng bộ bên dưới. Một lời gọi `retrieve().body(...)` vẫn chờ kết quả tại thread gọi. Muốn luồng reactive end-to-end, cân nhắc `WebClient` và connector tương ứng, không kỳ vọng một factory tự làm `RestClient` non-blocking.

## 3. Phân biệt hợp đồng Java của ba interface

### 3.1. ClientHttpRequestInitializer

Initializer nhận một `ClientHttpRequest`, thay đổi các trường hợp lệ và **không trả response**:

~~~java
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpRequestInitializer;

ClientHttpRequestInitializer commonHeaders = request -> {
    request.getHeaders().set("X-Client-Name", "order-service");
    request.getHeaders().setAccept(List.of(MediaType.APPLICATION_JSON));
};
~~~

Một initializer **không** có tham số `byte[] body` hoặc `ClientHttpRequestExecution`. Vì vậy nó phù hợp với thao tác nhẹ trước khi request được thực thi, nhất là khi không cần đọc toàn bộ body. Nếu header có thể thay đổi theo thao tác, xác định rõ chỗ nào được ưu tiên; không lén ghi đè `Authorization` hoặc `Idempotency-Key` do caller đặt.

### 3.2. ClientHttpRequestInterceptor

Một interceptor nhận request, request body ở dạng `byte[]` và một đối tượng cho phép tiếp tục chuỗi:

~~~java
import java.io.IOException;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class CorrelationInterceptor
        implements ClientHttpRequestInterceptor {

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        // Không tạo ID mới khi request đã mang ID từ tầng nghiệp vụ.
        if (!request.getHeaders().containsKey("X-Correlation-ID")) {
            request.getHeaders().set("X-Correlation-ID", "generated-trace-id");
        }

        return execution.execute(request, body);
    }
}
~~~

`"generated-trace-id"` chỉ là placeholder để minh họa API; bản production phải lấy trace/correlation ID từ context đúng của lời gọi hoặc một bộ sinh ID đủ tính duy nhất, tránh dùng hằng số. `execution.execute(request, body)` chuyển việc sang interceptor kế tiếp hoặc transport. Nếu không gọi nó, interceptor có thể **short-circuit** lời gọi nhưng phải tự đảm bảo kết quả hoặc lỗi phù hợp với contract.

**Điểm dễ bỏ qua:** giao diện này có tham số `byte[] body`. Việc bật interceptors có thể khiến pipeline HTTP phải đệm request body vào memory thay vì truyền hoàn toàn theo luồng, tùy phiên bản Spring/request factory. Với upload file lớn, cần cân nhắc kỹ tác động tài nguyên; initializer thường phù hợp hơn nếu chỉ đặt header.

### 3.3. ClientHttpRequestFactory

Factory cung cấp request có thể được viết và gửi qua transport:

~~~java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.HttpMethod;
import org.springframework.http.client.ClientHttpRequest;
import org.springframework.http.client.ClientHttpRequestFactory;

// Hình thức hợp đồng cốt lõi của interface:
// ClientHttpRequest createRequest(URI uri, HttpMethod method) throws IOException;
~~~

Thông thường không tự viết `ClientHttpRequestFactory` nếu JDK/Apache đã đáp ứng yêu cầu. Dùng implementation có sẵn để cấu hình kết nối, proxy, TLS, timeout và tái sử dụng socket. Khi viết factory tùy biến, phải đặc biệt cẩn thận về resource ownership, streaming, xử lý lỗi và tương thích với interceptors.

## 4. Cấu hình hoàn chỉnh với RestClient.Builder

Ví dụ sau chỉ tạo **một** `RestClient` dùng chung cho Inventory API. Chọn rõ JDK HttpClient để hành vi transport không vô tình đổi khi thêm dependency khác vào classpath:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpRequestInitializer;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

public final class InventoryRestClientFactory {
    private InventoryRestClientFactory() {}

    public static RestClient create() {
        HttpClient jdkClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(jdkClient);
        factory.setReadTimeout(Duration.ofSeconds(3));

        ClientHttpRequestInitializer initializer = request -> {
            request.getHeaders().set("X-Client-Name", "order-service");
            request.getHeaders().setAccept(List.of(MediaType.APPLICATION_JSON));
        };

        ClientHttpRequestInterceptor interceptor =
                (request, body, execution) -> {
                    // Chỉ dùng route, method; không log query/token/body.
                    String method = request.getMethod().name();
                    String path = request.getURI().getPath();
                    long started = System.nanoTime();
                    try {
                        return execution.execute(request, body);
                    } finally {
                        long elapsedNanos = System.nanoTime() - started;
                        recordExchangeTime(method, path, elapsedNanos);
                    }
                };

        return RestClient.builder()
                .baseUrl("https://inventory.example")
                .requestFactory(factory)
                .requestInitializer(initializer)
                .requestInterceptor(interceptor)
                .build();
    }

    // Hook minh họa; thay bằng metric/observation API thực tế.
    private static void recordExchangeTime(
            String method, String path, long elapsedNanos) {
        // Ghi duration với route mẫu, không dùng raw user data làm tag.
    }
}
~~~

Các timeout **1 giây** và **3 giây** chỉ để minh họa, không phải khuyến nghị cố định. `connectTimeout` cấu hình JDK cho kết nối mới; `setReadTimeout` của JDK factory có semantics theo `HttpRequest.Builder.timeout(...)`, không đồng nghĩa deadline tổng thể của nghiệp vụ. `RestClient` và factory nên được khởi tạo trong cấu hình ứng dụng (ví dụ singleton bean) rồi dùng lại, không tạo lại mỗi lần gọi.

Ví dụ interceptor đo khoảng thời gian `execution.execute(...)` thực thi, **không mặc nhiên đo toàn bộ thời gian ứng dụng đọc và giải mã response body**. Với `retrieve().body(...)`, deserialization có thể xảy ra sau khi interceptor trả `ClientHttpResponse`. Muốn đo SLA end-to-end, đặt timer ở tầng gateway hoặc sử dụng Micrometer Observation của Spring.

### 4.1. Gọi API bằng client đã cấu hình

~~~java
public record StockDto(String sku, int available) {}

public StockDto getStock(RestClient client, String sku, String accessToken) {
    StockDto stock = client.get()
            .uri(uriBuilder -> uriBuilder
                    .path("/api/stocks")
                    .queryParam("sku", sku)
                    .build())
            .header("Authorization", "Bearer " + accessToken)
            .retrieve()
            .body(StockDto.class);

    if (stock == null) {
        throw new IllegalStateException("Missing inventory response body");
    }
    if (stock.available() < 0) {
        throw new IllegalStateException("Invalid stock quantity");
    }
    return stock;
}
~~~

Ở đây `StockDto`, method `getStock` là ví dụ sử dụng trong một lớp Java; `accessToken` phải lấy từ nguồn xác thực phù hợp với yêu cầu hiện tại. Không lưu một token mutable dùng chung cho mọi người dùng trong singleton `RestClient`. Dữ liệu đầu vào phải được kiểm tra, URI phải tuân thủ allowlist hoặc base URL cố định và không cho caller tùy tiện đưa URL ra ngoài.

## 5. Initializer nên xử lý việc gì?

`ClientHttpRequestInitializer.initialize(request)` được gọi cho request được tạo ra, trước khi request đó được sử dụng. Nó không nhận response hoặc byte array body và có thể dùng để:

- Đặt header xác định **danh tính ứng dụng** như `X-Client-Name`.
- Đặt `Accept` khi mọi endpoint của client cùng mong muốn JSON.
- Thiết lập metadata nhẹ áp dụng cho mọi request, với điều kiện không ghi đè dữ liệu chuyên biệt đã được caller cung cấp.
- Chuẩn hóa các thiết lập request mà interface `ClientHttpRequest` hỗ trợ.

### 5.1. Ví dụ không ghi đè header của caller

~~~java
ClientHttpRequestInitializer initializer = request -> {
    if (!request.getHeaders().containsKey("X-Client-Name")) {
        request.getHeaders().set("X-Client-Name", "order-service");
    }
};
~~~

Nếu caller đặt `X-Client-Name` cho mục đích khác, cần quyết định theo **contract và chính sách bảo mật** liệu có cho phép override hay không. “Không ghi đè” là lựa chọn ví dụ, không phải chính sách bắt buộc. Với header nhạy cảm hay tin cậy cao, có thể cần **cấm override** từ tầng nghiệp vụ và cố định giá trị đúng tại boundary.

### 5.2. Khi không cần initializer

Nếu chỉ muốn header mặc định đơn giản, `RestClient.Builder.defaultHeader(...)` hoặc `defaultRequest(...)` có thể ngắn gọn hơn:

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example")
        .defaultHeader("X-Client-Name", "order-service")
        .build();
~~~

Không nhất thiết tạo một initializer cho mỗi header. Chọn initializer khi cần làm việc với `ClientHttpRequest` trong giai đoạn chuẩn bị request, hoặc khi muốn dùng lại một đối tượng initializer giữa `RestTemplate` và `RestClient`.

**Đừng phụ thuộc vào một quy tắc ưu tiên header không được công bố.** Header có thể được chỉnh ở tầng request-spec, default request, initializer và interceptor. Nếu nhiều tầng cùng ghi một tên header, cần có chính sách rõ ràng (chẳng hạn tầng chuyên trách xác thực là nơi duy nhất ghi `Authorization`) và test thứ tự thực tế bằng Spring version đang chạy.

## 6. Interceptor hoạt động như một chuỗi bao quanh request

`ClientHttpRequestInterceptor.intercept(request, body, execution)` cung cấp **request đã chuẩn bị, body bytes và quyền gọi mắt xích kế tiếp**. Interceptor phù hợp cho hành vi xuyên suốt nhiều endpoint:

1. Đưa trace/correlation ID vào header nếu được phép.
2. Đo thời gian trao đổi HTTP và ghi log **metadata đã loại bỏ thông tin nhạy cảm**.
3. Bổ sung hoặc kiểm tra các header bắt buộc trước khi gửi.
4. Bao bọc response hoặc từ chối request khi vi phạm chính sách.
5. Phối hợp cơ chế circuit breaker/bulkhead ở phạm vi thích hợp, nhưng phải quản lý lỗi và thời gian rõ ràng.

### 6.1. Thứ tự interceptor ảnh hưởng hành vi

Một builder có thể đăng ký nhiều interceptor:

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example")
        .requestInterceptor(firstInterceptor)
        .requestInterceptor(secondInterceptor)
        .build();
~~~

Các biến `firstInterceptor` và `secondInterceptor` tượng trưng cho các implementation có sẵn. Builder bổ sung interceptor vào **cuối danh sách hiện có**. Khi thực thi chuỗi, interceptor phía ngoài đi vào trước và nhận response khi chuỗi bên trong kết thúc:

~~~text
Application
   |
   v
FirstInterceptor: trước execution
   |
   v
SecondInterceptor: trước execution
   |
   v
HTTP transport
   |
   v
SecondInterceptor: sau execution
   |
   v
FirstInterceptor: sau execution
   |
   v
Application
~~~

Nếu interceptor đo thời gian nằm trước interceptor thay đổi header, metric ghi khoảng thời gian của cả hai; nếu nằm sau interceptor quyết định không gửi request, metric có thể không được ghi. Với trace, auth, retry, circuit breaker và logging, **thứ tự là một phần của contract vận hành**.

Nếu cần thay đổi thứ tự một cách có chủ ý, builder có `requestInterceptors(Consumer<List<ClientHttpRequestInterceptor>>)` để thao tác trên danh sách interceptor; tương tự có `requestInitializers(...)`. Đừng mutate cấu hình builder sau khi đã xây và chia sẻ client một cách đồng thời. Dùng test để xác minh thứ tự và nội dung header ở version Spring triển khai.

### 6.2. Đo HTTP status mà không làm rò rỉ response

`execution.execute(...)` trả `ClientHttpResponse`. Một interceptor được phép đọc status và headers để đo metric, nhưng **không nên tự tiêu thụ body** nếu tầng trên còn phải deserialize JSON.

~~~java
import java.io.IOException;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class StatusObservationInterceptor
        implements ClientHttpRequestInterceptor {

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request, byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        long begin = System.nanoTime();
        ClientHttpResponse response = execution.execute(request, body);

        try {
            int statusCode = response.getStatusCode().value();
            long elapsedNanos = System.nanoTime() - begin;
            recordStatusAndLatency(
                    request.getMethod().name(),
                    request.getURI().getPath(),
                    statusCode,
                    elapsedNanos);
            return response;
        } catch (IOException | RuntimeException failure) {
            // Đã nhận response nhưng interceptor không thể trả lại:
            // chính interceptor phải đóng response để tránh rò rỉ.
            response.close();
            throw failure;
        }
    }

    private static void recordStatusAndLatency(
            String method, String path, int status, long nanos) {
        // Gửi vào hệ thống metrics thực tế; tuyệt đối không log token/body.
    }
}
~~~

Điểm quan trọng trong JavaDoc của interceptor: **nếu interceptor đã nhận response rồi lại ném exception, nó phải đóng response**. Ngược lại, sau khi trả response thành công cho RestClient, hãy để tầng xử lý body/response của RestClient sở hữu vòng đời thông thường. Tránh gọi `response.close()` trước khi `retrieve().body(StockDto.class)` đọc xong.

Nếu `execution.execute(...)` ném `IOException` trước khi trả response, không có response trong biến để đóng. Trong trường hợp đó có thể ghi metric lỗi riêng qua `catch`/`finally`, nhưng không coi lỗi DNS/TLS là HTTP 500. Nếu lớp metric tự ném exception, nó không nên phá hủy kết quả HTTP thành công; production nên dùng recorder chịu lỗi và có giới hạn tài nguyên.

### 6.3. Khi nào không nên dùng interceptor?

| Trách nhiệm | Lý do không nên nhồi vào interceptor | Nơi phù hợp hơn |
| --- | --- | --- |
| Chọn proxy, TLS, mTLS, pool | Thuộc cấu hình transport | `ClientHttpRequestFactory` hoặc HTTP engine bên dưới |
| Biến JSON thành `StockDto` | Interceptor không phải message converter | `HttpMessageConverter` / `retrieve().body(...)` |
| Quyết định POST có thể retry không | Cần contract, idempotency, deadline và trạng thái nghiệp vụ | Gateway/resilience layer |
| Đặt header đơn giản, không cần đọc body | Có thể tạo overhead do interception/buffering | `defaultHeader` hoặc initializer |
| Ghi toàn bộ body của request/response | Rủi ro bảo mật, bộ nhớ, phá streaming | Structured logging với nội dung đã giới hạn/redact |
| Thay HTTP error thành kết quả giả không kiểm soát | Làm sai ngữ nghĩa hợp đồng upstream | Explicit fallback ở tầng nghiệp vụ |

**Interceptor không tự xử lý retry an toàn.** Việc gọi `execution.execute(request, body)` nhiều lần trong một interceptor không phải hợp đồng retry tổng quát; body có thể không phát lại được, trình thực thi có trạng thái, response trước đó cần đóng và POST có thể đã được xử lý. Nên triển khai retry ở tầng gọi có giới hạn attempt, backoff, deadline và idempotency rõ ràng.

## 7. ClientHttpRequestFactory chọn HTTP engine và quản lý tài nguyên

`ClientHttpRequestFactory` là ranh giới giữa API đồng bộ `RestClient` và thư viện truyền HTTP thực sự. Spring có các implementation phổ biến:

| Request factory | HTTP engine bên dưới | Khi cân nhắc |
| --- | --- | --- |
| `JdkClientHttpRequestFactory` | JDK `java.net.http.HttpClient` | Dùng JDK hiện đại, chia sẻ client, cấu hình TLS/proxy/connect timeout bằng JDK |
| `HttpComponentsClientHttpRequestFactory` | Apache HttpClient 5 | Cần pooling, connection/request timeout, proxy, mTLS và chính sách connection chi tiết |
| `JettyClientHttpRequestFactory` | Jetty HTTP client | Dự án đã dùng Jetty hoặc cần chính sách transport tương ứng |
| `ReactorNettyClientRequestFactory` | Reactor Netty HTTP client | Tận dụng transport Reactor Netty trong kiến trúc phù hợp, nhưng RestClient vẫn gọi đồng bộ |
| `SimpleClientHttpRequestFactory` | JDK `HttpURLConnection` | Môi trường đơn giản; có hạn chế theo transport/method và cách xử lý status |

Nếu không chỉ định request factory, **Spring chọn dựa trên classpath/runtime**: Apache hoặc Jetty nếu có, tiếp đến JDK HttpClient khi module tương ứng khả dụng, rồi tới simple default. Vì vậy chỉ cần thay dependency có thể khiến transport thực tế khác trước. Với một tích hợp nhạy cảm về TLS, proxy, timeout hay hiệu năng, cấu hình factory **tường minh** và kiểm thử cùng bộ dependency cuối cùng.

### 7.1. JDK factory: phù hợp cho nhiều lời gọi JSON

Ví dụ cấu hình phần 4 đã:

1. Tạo một `java.net.http.HttpClient` có connect timeout và redirect policy.
2. Bọc trong `JdkClientHttpRequestFactory`; đặt read timeout cho request theo semantics JDK factory.
3. Đưa factory vào `RestClient.Builder.requestFactory(...)`.
4. Giữ `RestClient` và HTTP engine sống theo vòng đời ứng dụng.

Một instance `JdkClientHttpRequestFactory` dùng lại JDK HTTP client được truyền vào. Nó không tạo một `HttpClient` mới mỗi lần `RestClient.get()`. Dùng riêng factory cho upstream có cấu hình TLS/proxy khác và giữ credential tách biệt.

### 7.2. Apache HttpClient 5 factory: pool và nhiều loại timeout

Khi cần connection pool với quota tổng và per-route, có thể dùng Apache HttpClient 5. Đây là ví dụ **minh họa Spring 6.1+/Apache HttpClient 5.x**, không thay thế việc đo tải thực tế:

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

ConnectionConfig connections = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(1))
        .setSocketTimeout(Timeout.ofSeconds(3))
        .build();

PoolingHttpClientConnectionManager pool =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setDefaultConnectionConfig(connections)
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(500))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(pool)
        .setDefaultRequestConfig(requestConfig)
        .disableRedirectHandling()
        .build();

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apache);

RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://inventory.example")
        .requestFactory(factory)
        .build();

// Quản lý apache/factory như tài nguyên dùng chung và đóng lúc shutdown.
~~~

Các giới hạn 80 connection tổng và 20 trên route chỉ là ví dụ. Cần phân biệt:

- `connectionRequestTimeout`: thời gian **chờ lấy connection từ pool**.
- `connectTimeout`: thời gian **thiết lập kết nối mới**.
- `responseTimeout` hoặc socket timeout: bảo vệ các pha **chờ phản hồi/I/O** theo ngữ nghĩa cụ thể của Apache client.
- **Deadline end-to-end**: phải do ứng dụng quản lý nếu bao gồm queue nghiệp vụ, retry, backoff, deserialize và nhiều lần gọi.

Không suy ra một pool 20 connections luôn tương đương 20 request đồng thời trên mọi protocol. HTTP/2 có thể multiplex nhiều stream nếu transport/server hỗ trợ; cấu hình và hành vi của Apache Classic HTTP/1.1 khác Async HTTP/2.

**Resource ownership:** nếu `CloseableHttpClient` được chia sẻ, phải xác định ai đóng nó khi ứng dụng dừng. Đừng tạo và đóng client trong mỗi lời gọi hoặc đóng pool khi một gateway khác vẫn dùng nó. Nếu dùng Spring-managed bean, chọn phương thức destroy thích hợp và không cấu hình nhiều owner đóng cùng tài nguyên một cách khó dự đoán.

### 7.3. Factory không thay logic business

Khi client trả `HTTP 429` hoặc `503`, factory không thể biết có nên thử lại một `POST /reservations` hay không. Khi response có JSON sai schema, factory cũng không thể quyết định có được coi danh sách trống là thành công. Hãy để:

- **Factory/HTTP engine:** transport, connection pool, proxy, TLS, connect/read/write/response timeout tương ứng.
- **RestClient + message converter:** xây request, mã hóa body, đọc status/headers/body.
- **Gateway/resilience layer:** validation, mã lỗi nghiệp vụ, retry, idempotency, admission control, deadline và fallback.

## 8. Thiết kế header: cố định, mặc định và theo giao dịch

Không phải header nào cũng thuộc initializer hoặc interceptor. Một thiết kế dễ bảo trì thường phân loại:

| Header | Vòng đời | Đề xuất |
| --- | --- | --- |
| `Accept: application/json` | Giống nhau cho phần lớn endpoint | `defaultHeader` hoặc initializer; có cơ chế override có chủ đích |
| `X-Client-Name` | Gắn với ứng dụng | Initializer hoặc `defaultHeader` |
| `Authorization: Bearer ...` | Theo caller/tenant/service token, có thể hết hạn | Gateway/request-specific header, từ token provider đúng phạm vi |
| `X-Correlation-ID` / `traceparent` | Theo một request hoặc trace | Propagate từ tracing context bằng instrumentation phù hợp; có thể qua interceptor |
| `Idempotency-Key` | Một thao tác có tác dụng phụ, giữ nguyên qua retries | Gateway chịu trách nhiệm tạo và chuyển theo từng attempt |
| `Content-Type` | Phụ thuộc body gửi | Request `contentType(...)` hoặc converter tương ứng |
| `If-Match` / `If-None-Match` | Điều kiện cập nhật/cache theo resource | Tầng nghiệp vụ cung cấp khi cần |

### Header gắn với body

Ví dụ POST JSON:

~~~java
record ReservationRequest(String orderId, String sku, int quantity) {}
record ReservationResult(String reservationId, String status) {}

ReservationResult result = client.post()
        .uri("/api/reservations")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .header("Authorization", "Bearer " + accessToken)
        .header("Idempotency-Key", idempotencyKey)
        .body(new ReservationRequest("682", "SKU-42", 1))
        .retrieve()
        .body(ReservationResult.class);
~~~

Các biến `client`, `accessToken`, `idempotencyKey` trong ví dụ là dữ liệu có sẵn ở tầng gọi. `ReservationRequest` và `ReservationResult` là DTO Java 17+; code minh họa cách tạo request, chưa có kiểm tra kết quả null/status nghiệp vụ. **Idempotency key chỉ có ý nghĩa nếu upstream cam kết lưu và xử lý key đúng contract**.

Một interceptor đăng ký toàn cục để gắn token phải hiểu cách lấy token theo request; không lấy mutable “current user token” từ field singleton. Nếu dựa vào ThreadLocal/security context, cần xem xét các đường gọi qua executor, scheduled job và context propagation; không giả định luôn có user hiện tại.

## 9. Status handler, interceptor và exception khác nhau thế nào?

RestClient có các bước độc lập khi nhận response:

1. HTTP transport trả status, headers và body hoặc ném lỗi I/O.
2. Interceptor phía ngoài có thể thấy `ClientHttpResponse` và đo status/metadata.
3. Tầng `retrieve()` áp dụng default/custom status handlers. Theo mặc định, lỗi 4xx/5xx thường được chuyển thành `RestClientResponseException` và các subtype.
4. Nếu được chấp nhận là success, message converter đọc body thành DTO.
5. Gateway kiểm tra DTO và các quy tắc nghiệp vụ.

### Xử lý 404 theo contract endpoint

Một endpoint có thể dùng 404 để biểu thị “không tìm thấy SKU”, nhưng endpoint khác cần coi 404 là sự cố cấu hình. Không đặt một status handler chung biến mọi 404 thành danh sách rỗng.

~~~java
StockDto stock = client.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new StockNotFoundException(sku);
                })
        .body(StockDto.class);
~~~

`StockNotFoundException` là exception ứng dụng tự định nghĩa. Có thể dùng `onStatus` ở scope của lời gọi hoặc `defaultStatusHandler` khi chính sách thực sự áp dụng cho mọi endpoint. Đừng dùng interceptor làm nơi duy nhất map status thành lỗi nghiệp vụ nếu từng API có contract khác nhau.

| Biểu hiện | Đi qua interceptor ra sao? | Phản ứng của tầng trên |
| --- | --- | --- |
| HTTP 200 + JSON hợp lệ | Nhận `ClientHttpResponse` thành công | `body(StockDto.class)` tạo DTO |
| HTTP 204 | Nhận response 204 | Body có thể `null`, xử lý theo contract |
| HTTP 400/401/403 | Interceptor vẫn có thể thấy response | Status handler mặc định có thể ném exception |
| HTTP 429/503 | Interceptor vẫn có thể thấy status | Retry hữu hạn ở gateway khi an toàn |
| TCP reset/DNS/TLS | `execution.execute` có thể ném `IOException` | RestClient bọc/biểu diễn lỗi transport phù hợp |
| 200 nhưng JSON lỗi | Interceptor đã thấy HTTP 200 | Message converter ném lỗi parse ở tầng sau |
| Interceptor ném sau khi nhận response | Interceptor phải đóng response | Gateway nhận exception |

Đây là lý do metric chỉ ghi “HTTP 200” **không có nghĩa** request cuối cùng thành công về mặt nghiệp vụ. Cần đo thêm kết quả parse/validate, số attempt và deadline ở gateway.

## 10. Timeout, deadline, pool và retry có liên quan ra sao?

Một lời gọi đến kho đi qua nhiều giai đoạn:

~~~text
Yêu cầu nghiệp vụ đến ứng dụng
   |
   +-- Chờ thread/được phép chạy (admission, bulkhead)
   +-- Chờ lấy connection từ pool (nếu transport có)
   +-- DNS, TCP, TLS
   +-- Gửi request headers/body
   +-- Chờ response headers/body
   +-- Decode JSON, validate DTO
   +-- Retry và backoff (nếu có)
   |
Trả kết quả hoặc lỗi
~~~

**Tùy chỉnh interceptor không tự thêm deadline tổng thể.** Một connect timeout 1 giây chỉ giới hạn việc thiết lập kết nối mới; một response/read timeout có thể không bao gồm thời gian xếp hàng đợi connection; một số request factory có semantics timeout riêng. Nếu cần SLA 2 giây, gateway phải quản lý ngân sách từ lúc nhận yêu cầu, kể cả mỗi attempt và backoff.

Ví dụ:

| Giai đoạn | Thời gian |
| --- | ---: |
| Chờ quota gọi kho | 200 ms |
| Chờ connection từ pool | 500 ms |
| Connect/TLS | 300 ms |
| Server trả response | 1.500 ms |
| Decode và validate | 100 ms |
| **Tổng** | **2.600 ms** |

Giả sử từng timeout giai đoạn đều là 2 giây thì vẫn có thể vượt SLA tổng 2 giây. Không có quy tắc “timeout trên mỗi request bằng SLA” bảo đảm kết thúc đúng hạn khi còn chờ admission hoặc retry.

### Retry phải tạo một attempt có quản lý

Không tự gọi lại `execution.execute(request, body)` trong interceptor như một vòng lặp tổng quát. Thay vào đó, gateway/resilience layer nên:

- Xác định lỗi nào có thể retry: một số 429/502/503/504 và lỗi I/O tạm thời.
- Phân biệt GET idempotent với POST tạo trạng thái; POST cần `Idempotency-Key` được upstream hỗ trợ hoặc đối soát trạng thái.
- Giới hạn tổng attempt, in-flight requests, backoff/jitter và deadline.
- Với mỗi attempt, tạo request đủ header/body hợp lệ và giữ idempotency key ổn định cho cùng thao tác nghiệp vụ.
- Tôn trọng `Retry-After` hợp lệ khi đủ thời gian; không gửi lại đồng loạt làm upstream quá tải.

**Timeout/cancel không chứng minh server chưa commit POST.** Ví dụ server đã giữ hàng thành công nhưng response bị mất; retry mù có thể giữ hàng hai lần. Đây là quyết định nghiệp vụ, không phải cấu hình factory hay interceptor có thể tự đoán.

## 11. Quan sát và bảo mật của interceptor

Đo đạc tốt phải trả lời: chậm ở queue, connect/TLS, upstream, decode hay retry? Spring hỗ trợ **Micrometer Observation** thông qua `RestClient.Builder.observationRegistry(...)` cùng các convention tương ứng khi hệ thống đã cấu hình registry. Đây thường là điểm xuất phát đáng ưu tiên trước khi tự viết một interceptor metric phức tạp.

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example")
        .observationRegistry(observationRegistry)
        .build();
~~~

Ví dụ trên giả định `observationRegistry` là bean do hệ thống cung cấp, đã có Micrometer Observation trên classpath. Nó không thay thế request factory, giới hạn timeout hoặc metric chuyên biệt ở tầng nghiệp vụ. Khi dùng instrumentation tự động, tránh tự tạo thêm span/metric trùng lặp mà không xác định purpose của từng cái.

### Những dữ liệu nên và không nên log

| Nên | Không nên |
| --- | --- |
| Tên dependency như `inventory` | Bearer token, cookie, API key |
| Method: GET/POST | Body thanh toán/thông tin cá nhân |
| Route mẫu: `/api/stocks/{sku}` | Full URL kèm query nhạy cảm hoặc từng SKU làm metric tag |
| Status/nhóm exception | Raw header `Authorization` hoặc `Set-Cookie` |
| Thời gian trao đổi và tổng thời gian nghiệp vụ | Private key, cert password, proxy secret |
| Attempt count và trace ID được kiểm soát | Stack trace chứa nội dung request bí mật |

### Nguy cơ khi log body ở interceptor

Do interceptor có `byte[] body`, log raw body vừa nguy hiểm vừa tạo chi phí memory/CPU, đặc biệt với upload hoặc request số lượng lớn. Đọc response body trong interceptor cũng có thể làm message converter **không còn dữ liệu để đọc** nếu không có cơ chế buffering/wrapping phù hợp.

Spring có `BufferingClientHttpRequestFactory` để hỗ trợ một số kịch bản đọc lại body, nhưng bật buffering không phải lựa chọn mặc định cho tất cả endpoint: response lớn hoặc nhiều request đồng thời có thể tăng heap rất mạnh. Nếu cần chẩn đoán một request đặc biệt, giới hạn số bytes, ẩn dữ liệu nhạy cảm và dùng chính sách sampling có kiểm soát.

**Bảo mật transport** thuộc factory/HTTP engine: luôn xác minh TLS certificate và hostname, chỉ dùng proxy/mTLS identity được cấp cho upstream, không tắt kiểm tra chứng chỉ để xử lý lỗi môi trường. Khi redirect sang host khác, cần chính sách ngăn chuyển tiếp credential ngoài chủ đích. Với URL đầu vào từ bên ngoài, kiểm soát scheme/host/port để tránh SSRF.

## 12. Quản lý vòng đời và tính an toàn khi dùng chung

Một `RestClient` đã xây dựng được thiết kế để chia sẻ giữa các thread, tương tự một gateway singleton trong ứng dụng Spring. Phần cần phân biệt:

- **`RestClient.Builder`** là đối tượng cấu hình; hãy hoàn tất đăng ký interceptors, initializers, factory và converter **trước** khi `build()`. Không chia sẻ một mutable builder cho nhiều thread tùy tiện.
- **`RestClient`** là API dùng chung; mỗi lời gọi tạo request mới với URI, method, header/body thuộc giao dịch hiện tại.
- **Request factory/HTTP engine** có thể giữ connection pool, executor và socket; chúng cần vòng đời dài và được đóng theo chính sách container khi ứng dụng dừng.
- **Interceptor/initializer** có thể được dùng chung giữa các thread; tránh lưu dữ liệu riêng của một request vào field mutable của instance dùng chung.
- **Response** phải được đọc/đóng theo hợp đồng của `RestClient` hoặc `exchange(...)` callback; khi tự thao tác response stream, xác định ownership và cleanup rõ ràng.

Một mẫu cấu hình Spring đơn giản:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryHttpConfiguration {

    @Bean
    RestClient inventoryRestClient() {
        return InventoryRestClientFactory.create();
    }
}
~~~

`InventoryRestClientFactory` là class minh họa trong phần 4. Trong dự án thực, truyền các giá trị base URL, timeout, proxy, TLS và token provider từ cấu hình được quản lý thay vì hard-code domain hoặc secret; nếu có nhiều RestClient beans, dùng qualifier để chọn đúng upstream. Với transport/executor do ứng dụng tạo, bổ sung bean quản lý lifecycle của chính tài nguyên đó.

### RestClient không phải WebClient

| Câu hỏi | RestClient | WebClient |
| --- | --- | --- |
| API ứng dụng | Đồng bộ/fluent | Reactive/fluent |
| Caller cần đợi `body(...)`? | Có | `Mono`/`Flux` có thể hoạt động bất đồng bộ khi subscribe |
| Interceptor trong ví dụ | `ClientHttpRequestInterceptor` | `ExchangeFilterFunction` cho WebClient |
| Tầng HTTP | `ClientHttpRequestFactory` | `ClientHttpConnector` |
| Làm blocking ngay trên event loop có an toàn không? | Không | Không |

Không gắn trực tiếp `ClientHttpRequestInterceptor` vào `WebClient` như thể chúng là cùng extension point. Hai API có cơ chế filter, threading, hủy và pooling khác nhau.

## 13. Kiểm thử initializer và interceptor với MockRestServiceServer

`MockRestServiceServer` trong `spring-test` có thể gắn với `RestClient.Builder`, từ đó xác minh request được tạo đúng method, URI và headers mà **không gọi mạng thật**. Điểm thiết lập quan trọng là **bind mock server trước khi `build()` RestClient** để mock request factory được đưa vào builder đang kiểm thử.

### 13.1. Test hai extension points cùng chạy

Ví dụ JUnit 5 với Spring Framework 6.1+, `spring-test` và Jackson converter phù hợp trên classpath:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class InventoryRestClientTest {
    record StockDto(String sku, int available) {}

    @Test
    void appliesInitializerAndInterceptor() {
        AtomicInteger interceptCalls = new AtomicInteger();

        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example")
                .requestInitializer(request ->
                        request.getHeaders().set(
                                "X-Client-Name", "order-service"))
                .requestInterceptor((request, body, execution) -> {
                    interceptCalls.incrementAndGet();
                    request.getHeaders().set(
                            "X-Correlation-ID", "trace-test-1");
                    return execution.execute(request, body);
                });

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        server.expect(requestTo(
                        "https://inventory.example/api/stocks?sku=SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Client-Name", "order-service"))
                .andExpect(header("X-Correlation-ID", "trace-test-1"))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-42\",\"available\":7}",
                        MediaType.APPLICATION_JSON));

        RestClient client = builder.build();
        StockDto stock = client.get()
                .uri(uriBuilder -> uriBuilder
                        .path("/api/stocks")
                        .queryParam("sku", "SKU-42")
                        .build())
                .retrieve()
                .body(StockDto.class);

        assertNotNull(stock);
        assertEquals("SKU-42", stock.sku());
        assertEquals(7, stock.available());
        assertEquals(1, interceptCalls.get());
        server.verify();
    }
}
~~~

Test chứng minh initializer và interceptor đều được áp dụng khi chuẩn bị request, có thể đọc body bằng converter và interceptor được gọi một lần với một logical request. Vì request factory đã được thay bằng mock, **test này không chứng minh timeout, pooling, TLS hoặc proxy của JDK/Apache engine**. Cần integration test riêng qua socket thật cho các đặc tính đó.

### 13.2. Kiểm thử thứ tự interceptor

Nếu chính sách đòi thứ tự cụ thể, có thể gắn hai interceptor vào builder và dùng danh sách sự kiện:

~~~java
List<String> events = new java.util.concurrent.CopyOnWriteArrayList<>();

ClientHttpRequestInterceptor first = (request, body, next) -> {
    events.add("first-before");
    var response = next.execute(request, body);
    events.add("first-after");
    return response;
};

ClientHttpRequestInterceptor second = (request, body, next) -> {
    events.add("second-before");
    var response = next.execute(request, body);
    events.add("second-after");
    return response;
};

// Đăng ký first rồi second; chạy test với mock server thành công.
// Kỳ vọng:
// first-before, second-before, second-after, first-after
~~~

Đoạn này là phần code minh họa; trong test hoàn chỉnh cần gắn vào builder, tạo server/response rồi assert `events`. Nếu interceptor ở giữa ném exception, phần “after” viết sau `next.execute(...)` sẽ không chạy; muốn ghi metric cho cả đường lỗi cần `try/finally` hoặc `catch` phù hợp. Đặc biệt khi đã có response nhưng chưa trả ra được, interceptor phải đóng nó.

### 13.3. Ma trận kiểm thử hành vi

| Ca thử | Mô phỏng | Điều phải chứng minh |
| --- | --- | --- |
| Header mặc định | Một GET thông thường | Initializer/defaultHeader đặt đúng, không trộn token giữa các caller |
| Header thay đổi theo request | Hai caller có correlation ID khác nhau | Interceptor propagate ID đúng; không dùng mutable field chung |
| Hai interceptor | Ghi nhận before/after | Thứ tự bao quanh chain đúng theo cấu hình |
| HTTP 200 | JSON hợp lệ | Converter tạo DTO, interceptor thấy status |
| HTTP 204 | Không có body | Gateway xử lý body null theo contract |
| HTTP 401/403 | Status lỗi | Không rò rỉ Authorization trong log; lỗi được phân loại |
| HTTP 429/503 | Status lỗi | Status handler và retry policy phản ứng đúng, không lặp vô hạn |
| HTTP 200 nhưng JSON hỏng | Parser ném lỗi | Metric HTTP riêng với metric nghiệp vụ; exception được xử lý |
| Interceptor ném sau khi có response | Chủ động gây lỗi recorder | Response được đóng để không leak |
| Upload lớn | Body nhiều MB | Đánh giá tác động buffering khi bật interceptors |
| DNS/TCP/TLS lỗi | Mock server qua socket, proxy hoặc TLS test | Factory/transport xử lý lỗi đúng |
| Connection pool đầy | Quota pool nhỏ và nhiều request song song | Timeout chờ pool và giới hạn tải hoạt động |
| POST mất response | Server đã commit rồi ngắt kết nối | Không tạo tác dụng phụ trùng khi retry |
| Shutdown còn in-flight | Dừng gateway/HTTP engine | Cleanup theo chính sách, không đóng shared pool quá sớm |

`MockRestServiceServer` phù hợp cho phần đầu của ma trận: request construction, headers, converter và status handling. Với socket reset, mTLS, TLS handshake, proxy hoặc keep-alive thật, sử dụng server thử nghiệm có transport thực tế như WireMock/MockWebServer và thiết lập giới hạn thời gian.

## 14. Những anti-pattern thường gặp

| Anti-pattern | Vì sao gây lỗi | Cách thay |
| --- | --- | --- |
| Dùng interceptor để chọn proxy/TLS cho mỗi request | Proxy/TLS thuộc transport và không thể thay an toàn qua một header | Cấu hình factory/client riêng theo transport policy |
| Tạo `RestClient` trong mọi service method | Có thể nhân bản HTTP engine, pool và tài nguyên | Khởi tạo singleton theo upstream/policy |
| Log body và mọi header trong interceptor | Lộ token, tăng memory, mất streaming | Structured logging/redaction, giới hạn sampling |
| Đọc `response.getBody()` trong interceptor rồi trả response gốc | Converter sau đó không còn body để đọc | Không đọc body; nếu bắt buộc phải có buffering/wrapping thích hợp |
| Ghi một “currentToken” vào interceptor singleton | Race condition và rò rỉ quyền giữa users | Token từ request context/provider đúng phạm vi |
| Dùng initializer cho retry | Initializer không có response/execution context | Retry tại gateway với deadline/idempotency |
| Gọi `execution.execute` lặp vô hạn trong interceptor | Không kiểm soát resource, state, body repeatability | Policy attempts hữu hạn ngoài interceptor |
| Bỏ qua việc đóng response khi interceptor ném lỗi | Leak socket/connection | `response.close()` trên đường lỗi sau khi đã nhận response |
| Cho rằng factory có “timeout chung 3 giây” | Từng timeout áp vào pha khác nhau | Deadline end-to-end + timeout theo transport |
| Tăng pool mà không đo upstream | Có thể khiến upstream 429/503 nhiều hơn | Admission control, đo latency và capacity |
| Dựa vào factory mặc định của classpath | Transport có thể đổi khi thêm dependency | Khai báo factory rõ ràng, test deployment |
| Coi HTTP 200 là thành công nghiệp vụ | Body có thể sai schema hoặc sai quy tắc | Validate DTO và đo outcome ở gateway |

### Chẩn đoán triệu chứng khi vận hành

| Triệu chứng | Kiểm tra trước | Hướng khắc phục |
| --- | --- | --- |
| Một số request thiếu trace header | Thứ tự interceptor, context propagation, header override | Test request của nhiều caller; dùng tracing instrumentation chuẩn |
| CPU thấp nhưng servlet threads đầy | Thread dump, thời gian chờ upstream | Giới hạn in-flight và timeout; cân nhắc kiến trúc non-blocking nếu cần |
| Pending connection lớn | Pool leased/available, upstream latency | Phân bổ quota, xem năng lực server trước khi tăng pool |
| Tracing ghi hai span HTTP giống nhau | Observation và custom interceptor cùng tạo span | Phân công instrumentation rõ ràng |
| 503 tăng sau khi bật retry | Retry count, attempt concurrency, backoff | Giảm retries, jitter, circuit breaker, admission control |
| Sau khi bật log body, heap tăng mạnh | Buffering, body size, số calls đồng thời | Tắt/giới hạn body logging, dùng streaming |
| Sau khi thêm dependency, timeout thay đổi | Factory được tự chọn theo classpath | Chọn explicit request factory và kiểm thử |
| Một interceptor che mất lỗi upstream | Short-circuit/mapping exception không phù hợp | Chỉ fallback có hợp đồng, giữ trace và cause |

## 15. Bài thực hành: xây InventoryRestClient có khả năng vận hành

**Yêu cầu:** ứng dụng đặt hàng dùng Spring RestClient gọi hai endpoint:

- `GET /api/stocks?sku=...`: đọc tồn kho, cần trả kết quả nhanh.
- `POST /api/reservations`: giữ hàng, có tác dụng phụ, cần idempotency key do API đích hỗ trợ hoặc cơ chế đối soát.

Thực hiện theo các chặng:

1. **Thiết kế cấu hình:** dùng `RestClient.Builder` với base URL cố định, một `ClientHttpRequestFactory` được chọn tường minh; ghi rõ connect/read/response/pool timeout thuộc engine nào.
2. **Initializer:** đặt `X-Client-Name` và `Accept` mặc định. Chứng minh không làm mất header do một endpoint chủ động đặt.
3. **Interceptor:** thêm trace/correlation ID đúng cho mỗi giao dịch; đo metadata, không đọc raw response body, không ghi token/body vào log.
4. **Chuỗi interceptor:** đăng ký tối thiểu hai interceptor và test thứ tự vào/ra của request.
5. **Gateway:** xử lý DTO của GET, response POST, 204/null, JSON sai, 400/401/403/429/503; không nhầm lỗi dữ liệu với lỗi transport.
6. **Timeout và quota:** giới hạn số calls in-flight tới kho; có deadline tổng thể và từ chối sớm khi quá tải.
7. **Retry:** chỉ thử lại lỗi tạm thời được phép; với POST giữ nguyên idempotency key qua attempts nếu contract hỗ trợ.
8. **Kiểm thử:** dùng `MockRestServiceServer.bindTo(RestClient.Builder)` xác minh header/thứ tự/status, rồi dùng HTTP server thử nghiệm thật để mô phỏng socket reset, TLS, timeout và pool saturation.
9. **Quan sát:** so sánh thời gian HTTP transport, thời gian deserialize và tổng thời gian nghiệp vụ. Tránh đo trùng nếu đã dùng Micrometer Observation.
10. **Shutdown:** xác định ai sở hữu HTTP engine, connection manager và executor; bảo đảm không đóng tài nguyên trước khi các request còn in-flight kết thúc/hủy.

Mẫu ghi kết quả:

| Tình huống | Factory | Initializer áp dụng? | Interceptor áp dụng? | HTTP status / lỗi | p95 end-to-end | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| GET thành công | *(điền)* | *(kiểm)* | *(kiểm)* | *(đo)* | *(đo)* | *(điền)* |
| GET 503 rồi 200 | *(điền)* | *(kiểm)* | *(kiểm)* | *(đo)* | *(đo)* | *(điền)* |
| GET JSON sai | *(điền)* | *(kiểm)* | *(kiểm)* | *(đo)* | *(đo)* | *(điền)* |
| POST mất response | *(điền)* | *(kiểm)* | *(kiểm)* | *(đo)* | *(đo)* | *(điền)* |
| Pool bão hòa | *(điền)* | *(kiểm)* | *(kiểm)* | *(đo)* | *(đo)* | *(điền)* |
| TLS handshake lỗi | *(điền)* | *(kiểm)* | *(kiểm)* | *(đo)* | *(đo)* | *(điền)* |

**Tiêu chí hoàn thành:** người học chỉ ra được từng chính sách đặt tại initializer/interceptor/factory/gateway; kiểm chứng thứ tự callback bằng test; chứng minh lỗi HTTP và lỗi parse được phân biệt; không làm lộ secret; không retry POST gây trùng; và đo được nút thắt khi mạng chậm.

## 16. Câu hỏi tự kiểm tra

1. `ClientHttpRequestInitializer` nhận những gì và vì sao không phù hợp để xử lý HTTP response?
2. `ClientHttpRequestInterceptor` khác initializer ở tham số `byte[] body` và `execution` như thế nào?
3. Khi nào nên dùng `defaultHeader` thay vì viết initializer?
4. Vì sao interceptor ghi log toàn body có thể gây tăng memory khi upload lớn?
5. Nếu interceptor đã nhận `ClientHttpResponse` nhưng ghi metric thất bại và ném exception, ai phải đóng response?
6. Thứ tự trước/sau của hai interceptor khi chúng cùng gọi `execution.execute(...)` là gì?
7. `ClientHttpRequestFactory` nào dùng JDK HttpClient và factory nào dùng Apache HttpClient 5?
8. Vì sao thêm một dependency HTTP client có thể thay đổi transport của `RestClient` nếu không cấu hình factory?
9. `connectionRequestTimeout`, `connectTimeout` và `responseTimeout` có thể được coi là một timeout duy nhất không?
10. Vì sao `RestClient` dùng Reactor Netty request factory vẫn là API đồng bộ ở caller?
11. Tại sao interceptor thấy HTTP 200 nhưng gateway vẫn có thể thất bại khi parse JSON?
12. Vì sao retry `POST /reservations` không thể quyết định chỉ từ HTTP status hoặc `IOException`?
13. Muốn kiểm tra initializer và interceptor bằng `MockRestServiceServer`, phải bind với builder trước hay sau `build()`?
14. `MockRestServiceServer` có chứng minh được việc tái sử dụng socket và TLS certificate validation thực tế không?
15. Những dữ liệu nào được phép đưa vào metric tag, và vì sao raw SKU/token/query không phù hợp?
16. Nếu hai upstream có chính sách proxy/mTLS khác nhau, nên chọn client/factory dùng chung hay tách theo transport policy?

## 17. Tài liệu tham khảo chính thức

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): cách cấu hình RestClient, factories, interceptors và initializers.
- [Spring Framework 6.1 — RestClient.Builder](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html): `requestInterceptor`, `requestInitializer`, `requestFactory`, `observationRegistry`.
- [Spring Framework — ClientHttpRequestInitializer](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/http/client/ClientHttpRequestInitializer.html): callback khởi tạo request và sự khác nhau với interceptor.
- [Spring Framework — ClientHttpRequestInterceptor](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/client/ClientHttpRequestInterceptor.html): tham số request/body/execution và trách nhiệm đóng response khi ném lỗi.
- [Spring Framework — JdkClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html): kết nối JDK HttpClient và cấu hình read timeout.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html): bind vào `RestClient.Builder` và kiểm thử HTTP client.

Các ví dụ tập trung API Spring Framework 6.1/6.2. Khi áp dụng với Spring 7 hoặc nhánh mới hơn, cần đối chiếu thay đổi ở request factory, message converters, observability và Apache/JDK HTTP engine. **Nguyên tắc xuyên suốt:** initializer chuẩn bị request, interceptor tham gia vào chuỗi thực thi, factory quyết định transport; timeout tổng thể, idempotency và quy tắc nghiệp vụ vẫn cần được thiết kế ở tầng gateway.
