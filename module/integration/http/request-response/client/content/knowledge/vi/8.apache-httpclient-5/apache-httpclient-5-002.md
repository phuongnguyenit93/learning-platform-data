# CloseableHttpClient, request và response handler

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client phải tạo đúng URI, header, phương thức và body; đọc phản hồi chính xác; kiểm soát timeout, retry và kết nối; đồng thời xử lý rõ ràng lỗi HTTP và sự cố mạng. Khi dùng **Apache HttpClient 5**, ba thành phần quan trọng của API classic là **`CloseableHttpClient`**, **request** và **`HttpClientResponseHandler`**.

Bài thuộc chương **Apache HttpClient 5**, giải thích cách tạo, tái sử dụng và đóng client; cách biểu diễn request bằng `HttpGet`, `HttpPost` và `HttpEntity`; cách xử lý response trong handler để tránh giữ tài nguyên mạng quá lâu. Ví dụ sử dụng Java 17+ và Apache HttpClient 5.x; địa chỉ `api.partner.example` chỉ để minh họa.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **client**, **request**, **response**, **entity** và **response handler** trong API classic.
2. Tạo `CloseableHttpClient` có lifecycle rõ ràng, dùng chung cho nhiều request và quản lý connection pool.
3. Tạo GET/POST/PUT/PATCH/DELETE với URI, header, JSON/text/binary body phù hợp.
4. Dùng `HttpClientResponseHandler<T>` để chuyển response thành dữ liệu nghiệp vụ và giải phóng connection đúng cách.
5. Phân biệt response status 2xx/3xx/4xx/5xx với lỗi DNS/TCP/TLS/timeout.
6. Nhận ra giới hạn của `BasicHttpClientResponseHandler` và lúc cần handler tùy chỉnh.
7. Cấu hình timeout, redirect, retry, observability và kiểm thử tình huống upstream chậm hoặc cắt kết nối.

## 2. Bản đồ các thành phần

Apache HttpClient 5 có các API **classic (đồng bộ)** và **async**. Bài này sử dụng API classic trong các package `org.apache.hc.client5.http.*` và `org.apache.hc.core5.http.*`. Các package `org.apache.http.*` là nhánh HttpClient 4.x cũ, không nên trộn vào ví dụ HttpClient 5.

| Thành phần | Vai trò | Kiểu/API tiêu biểu |
| --- | --- | --- |
| **HTTP client** | Thực thi HTTP exchange, quản lý thiết lập/tái sử dụng kết nối, redirect, retry ở tầng client theo cấu hình | `CloseableHttpClient`, `HttpClients.custom()` |
| **Request** | Chứa method, URI, headers, entity nếu có | `HttpGet`, `HttpPost`, `HttpPut`, `HttpPatch`, `HttpDelete` |
| **Request body entity** | Cung cấp byte của body và metadata như content type/length | `HttpEntity`, `StringEntity`, `ByteArrayEntity`, `FileEntity` |
| **Response** | Status line/code, headers và response entity | `ClassicHttpResponse` |
| **Response handler** | Đọc response rồi trả dữ liệu ứng dụng, đồng thời để execute API quản lý giải phóng tài nguyên | `HttpClientResponseHandler<T>` |
| **Connection manager** | Quản lý pool, giới hạn connection tổng/per-route và vòng đời kết nối | `PoolingHttpClientConnectionManager` |
| **Request config** | Thiết lập thông số như thời gian chờ connection từ pool và thời gian chờ response | `RequestConfig` |

Sơ đồ tổng quát:

~~~mermaid
flowchart TD
  A["Mã nghiệp vụ"] --> B["HttpGet / HttpPost + URI, headers, entity"]
  B --> C["CloseableHttpClient.execute(request, handler)"]
  C --> D["Connection manager / HTTP transport"]
  D --> E["HTTP server hoặc proxy"]
  E --> F["ClassicHttpResponse: code, headers, entity"]
  F --> G["HttpClientResponseHandler<T>"]
  G --> H["DTO / kết quả / exception nghiệp vụ"]
  H --> A
  G -. "Hoàn tất xử lý, giải phóng tài nguyên" .-> D
~~~

**Điểm khác với JDK HttpClient:** JDK dùng `HttpRequest.BodyPublisher` để cấp request body; Apache HttpClient 5 classic dùng **`HttpEntity`**. Hai API không thay thế trực tiếp cho nhau, dù đều có thể gửi JSON bytes, văn bản hoặc file. `CloseableHttpClient` ở đây là **client đồng bộ**; khi cần luồng async và các lựa chọn HTTP/2 của Apache HttpClient 5, hãy xem API async/transport tương ứng, không suy ra classic client tự động tương đương HTTP/2 multiplexing.

## 3. Thêm thư viện và hiểu package

Tùy dự án, khai báo dependency Maven:

~~~xml
<dependency>
    <groupId>org.apache.httpcomponents.client5</groupId>
    <artifactId>httpclient5</artifactId>
    <version><!-- Phiên bản 5.x được dự án quản lý --></version>
</dependency>
~~~

Hoặc Gradle:

~~~groovy
dependencies {
    implementation("org.apache.httpcomponents.client5:httpclient5:<version-5.x>")
}
~~~

Dùng **một phiên bản ổn định do dự án/BOM quản lý**, đồng bộ với `httpcore5` transitively tương thích. Các ví dụ dưới đây sử dụng những API classic thông dụng của HttpClient 5; cấu hình TLS, timeout chi tiết và các API đã deprecated có thể thay đổi theo phiên bản 5.x đang dùng. Không đưa dependency HttpClient 4.x vào chỉ vì tên lớp nghe giống.

Một số import thường gặp:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.classic.methods.HttpPost;
import org.apache.hc.core5.http.ClassicHttpResponse;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.http.io.entity.StringEntity;
~~~

## 4. Vòng đời CloseableHttpClient

### 4.1. Dùng try-with-resources khi chạy tác vụ ngắn

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.BasicHttpClientResponseHandler;

public class QuickFetch {
    public static void main(String[] args) throws Exception {
        try (CloseableHttpClient client = HttpClients.createDefault()) {
            HttpGet request = new HttpGet(
                    "https://api.partner.example/v1/health");

            String body = client.execute(
                    request, new BasicHttpClientResponseHandler());

            System.out.println(body);
        }
    }
}
~~~

`HttpClients.createDefault()` tạo client có cấu hình mặc định của thư viện. `CloseableHttpClient` là tài nguyên **cần đóng** sau khi không còn sử dụng. Trong tác vụ ngắn, `try-with-resources` giúp giải phóng connection manager và tài nguyên sở hữu khi kết thúc.

**Trong ứng dụng server chạy lâu dài**, không đặt `try (CloseableHttpClient ...)` *bên trong mỗi method gọi API*. Việc đó tạo rồi đóng pool liên tục, làm giảm tái sử dụng kết nối. Thay vào đó, tạo một client trong phạm vi component/service, dùng lại giữa các request và đóng khi ứng dụng shutdown. Lifecycle của pool phụ thuộc việc client có **sở hữu** manager hay cấu hình dùng chung manager.

### 4.2. Cấu hình connection pool và timeout

Ví dụ cấu hình client dùng chung với pool; các con số chỉ để học, cần đo workload trước khi áp dụng:

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

var connectionManager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(2))
        .setResponseTimeout(Timeout.ofSeconds(5))
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(connectionManager)
        .setDefaultRequestConfig(requestConfig)
        .disableRedirectHandling()
        .build();

// Giữ client dùng chung trong ứng dụng; gọi client.close() khi shutdown.
~~~

- `setMaxConnTotal(100)` là giới hạn tổng connection của manager; `setMaxConnPerRoute(20)` giới hạn theo route. *Route* có thể bao gồm đích, proxy và cấu hình tương ứng, không đơn thuần là mỗi path URI.
- `setConnectionRequestTimeout(...)` giới hạn thời gian **đợi lấy connection từ pool**. Nó **không phải** connect timeout cho TCP.
- `setResponseTimeout(...)` kiểm soát thời gian chờ phản hồi theo semantics của phiên bản/transport. Nó **không mặc nhiên giới hạn toàn bộ thao tác** có redirect, retry, upload dài và xử lý ứng dụng.
- **Connect timeout** cho việc thiết lập kết nối cần được cấu hình ở lớp kết nối/connection manager phù hợp với phiên bản HttpClient 5 đang dùng. Đừng đánh đồng với pool acquire timeout.
- `disableRedirectHandling()` giúp các ví dụ kiểm tra 3xx như một response riêng; nếu bật redirect, method/body/credential của request tiếp theo cần được kiểm chứng.
- Tăng pool không tự làm service nhanh hơn: nếu downstream bão hòa, tăng concurrent connections có thể khiến latency và lỗi tăng.

Khi quản lý trong Spring, có thể tạo `CloseableHttpClient` thành bean với lifecycle đóng khi context kết thúc. Nếu manager được chia sẻ và quản lý độc lập, cần quyết định rõ **ai chịu trách nhiệm đóng** manager để tránh đóng sớm hoặc rò rỉ socket.

### 4.3. Chọn thời điểm tạo request

Một `CloseableHttpClient` có thể tái sử dụng qua nhiều lời gọi. Mỗi exchange nên có **request instance riêng** chứa URI, headers và entity tương ứng, nhất là khi chạy đa luồng. Không dùng một `HttpPost` mutable rồi đồng thời sửa header/body từ nhiều thread. Không tạo client mới để “tạo request mới”; lifecycle client và lifecycle request là hai thứ khác nhau.

## 5. Tạo request GET và URI an toàn

~~~java
import java.net.URI;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.net.URIBuilder;

URI uri = new URIBuilder("https://api.partner.example/v1/orders")
        .addParameter("page", "1")
        .addParameter("size", "20")
        .addParameter("keyword", "cà phê & trà")
        .build();

HttpGet request = new HttpGet(uri);
request.setHeader("Accept", "application/json");
request.setHeader("X-Correlation-Id", "req-84a2");
~~~

**URIBuilder** giúp thêm query values như dữ liệu, tránh ghép `"?keyword=" + userInput` khiến dấu `&`/`#`/`+` bị diễn giải sai. Khi có path variables hoặc host do đầu vào ảnh hưởng, cần validate trước, xây URI theo thành phần và áp dụng allowlist scheme/host; encoding không thay thế validation hay phòng SSRF.

### 5.1. `setHeader` và `addHeader`

~~~java
HttpGet request = new HttpGet(uri);

// Thêm nhiều giá trị khi header đó cho phép.
request.addHeader("Accept", "application/json");
request.addHeader("Accept", "application/problem+json");

// Thay các giá trị trước đó cùng tên.
request.setHeader("Accept", "application/json");
~~~

`setHeader` thay giá trị cùng tên, còn `addHeader` bổ sung giá trị. Dùng `setHeader` cho các header cần một giá trị hiệu lực rõ ràng như `Authorization`, `Content-Type` hoặc correlation ID. Không tự ép `Content-Length`, `Host` hay `Transfer-Encoding` tùy tiện; transport cần quản lý framing và các header đặc biệt. Header lặp lại có thể có ý nghĩa khác nhau tùy đặc tả của từng header.

### 5.2. Authentication không nằm trong body

~~~java
request.setHeader("Authorization", "Bearer " + accessToken);
~~~

Token phải đến từ nguồn credential đáng tin cậy, đúng scope và audience. Không log nguyên `Authorization` hay query chứa token. Khi redirect sang origin khác, không tự copy credential sang đích mới nếu không được phép. Apache HttpClient có các cơ chế xác thực và credential providers riêng; ví dụ này chỉ minh họa bearer token do ứng dụng cung cấp.

## 6. Tạo POST với JSON và HttpEntity

Đối với Apache classic API, request body thường là một **`HttpEntity`**. Có thể dùng `StringEntity` khi đã có JSON text hợp lệ, `ByteArrayEntity` với bytes, `FileEntity` khi upload file. Dùng JSON serializer khi bắt đầu từ DTO để tránh lỗi escape.

### 6.1. POST JSON bằng Jackson và StringEntity

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.hc.client5.http.classic.methods.HttpPost;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.entity.StringEntity;

record CreateOrder(String sku, int quantity, String note) {}

ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(
        new CreateOrder("CA-PHE", 2, "Cà phê sữa \"ít đá\""));

HttpPost post = new HttpPost(
        "https://api.partner.example/v1/orders");

post.setHeader("Accept", "application/json");
post.setHeader("Idempotency-Key", "order-42-attempt-group");
post.setEntity(new StringEntity(json, ContentType.APPLICATION_JSON));
~~~

`StringEntity` sẽ chuyển chuỗi JSON thành bytes theo charset của `ContentType`; `ContentType.APPLICATION_JSON` biểu diễn JSON với encoding phù hợp của thư viện. Nếu cần kiểm soát chính xác bytes hoặc chữ ký request, có thể serialize **trực tiếp ra UTF-8 bytes** rồi dùng `ByteArrayEntity`. **Không** tạo JSON bằng `"{\"note\":\"" + input + "\"}"` vì dấu ngoặc kép, backslash và control characters khiến JSON sai.

Một entity và header `Content-Type: application/json` không chứng minh body hợp contract. Phải kiểm tra schema, kiểu dữ liệu, chính sách null, date/time, số thập phân và giới hạn kích thước.

### 6.2. POST bytes đã serialize

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.entity.ByteArrayEntity;

byte[] jsonBytes = json.getBytes(StandardCharsets.UTF_8);

HttpPost post = new HttpPost(
        "https://api.partner.example/v1/orders");

post.setEntity(new ByteArrayEntity(
        jsonBytes, ContentType.APPLICATION_JSON));
~~~

Entity chứa bytes có thể biết trước kích thước; HTTP transport quản lý độ dài và framing. **Không tính `Content-Length` bằng `String.length()`**: tiếng Việt và emoji thường chiếm nhiều bytes UTF-8 hơn số UTF-16 code units.

Để gửi text thuần, chọn `ContentType.TEXT_PLAIN.withCharset(StandardCharsets.UTF_8)`; để gửi file PDF, chọn `application/pdf` và giữ nguyên bytes. Không chuyển file binary thành `String` rồi encode lại.

### 6.3. Những method khác

Apache HttpClient 5 cung cấp các request classes như `HttpPut`, `HttpPatch`, `HttpDelete` và `HttpHead`. Ví dụ:

~~~java
import org.apache.hc.client5.http.classic.methods.HttpPatch;
import org.apache.hc.client5.http.classic.methods.HttpDelete;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.entity.StringEntity;

HttpPatch patch = new HttpPatch(
        "https://api.partner.example/v1/orders/42");

patch.setEntity(new StringEntity(
        "{\"status\":\"PAID\"}",
        ContentType.create("application/merge-patch+json")));

HttpDelete delete = new HttpDelete(
        "https://api.partner.example/v1/orders/42");
~~~

PATCH không mặc nhiên idempotent; DELETE là idempotent theo **hiệu ứng mong muốn** của HTTP nhưng response của lần gọi sau có thể khác lần đầu. Không gán một body cho GET/DELETE chỉ vì API cho phép kỹ thuật; cần kiểm tra semantics và tương thích với server, gateway, proxy.

## 7. Response handler giải quyết vấn đề gì?

Sau khi server trả response, client phải đọc status, headers và **response entity**. Entity có thể giữ dữ liệu đang đến từ socket hoặc nguồn stream. Nếu caller giữ response/stream mà không tiêu thụ hoặc đóng, connection có thể không được trả lại pool đúng lúc.

Apache HttpClient 5 khuyến khích dùng **`HttpClientResponseHandler<T>`** qua overload `client.execute(request, handler)`. Client sẽ gọi handler, sau đó xử lý tiêu thụ/giải phóng entity và tài nguyên theo hợp đồng API, kể cả khi handler kết thúc bằng exception phù hợp.

So sánh:

| Cách thực hiện | Ai xử lý response? | Cần làm gì với tài nguyên? | Lựa chọn |
| --- | --- | --- | --- |
| `execute(request, handler)` | Callback/handler trả dữ liệu `T` | Đọc và chuyển dữ liệu **bên trong handler**; execute API dọn tài nguyên | **Ưu tiên cho lời gọi thông thường** |
| API trả response mở/raw | Caller thao tác trực tiếp response | Caller chịu trách nhiệm đóng response và xử lý entity | Chỉ dùng khi cần kiểm soát streaming/lifecycle đặc biệt |
| `BasicHttpClientResponseHandler` | Handler có sẵn trả `String` | Thư viện xử lý entity; body được gom vào String | Tiện cho response text nhỏ; lỗi >=300 được ném exception |
| Handler tùy chỉnh | Ứng dụng xử lý status, headers, DTO, lỗi nghiệp vụ | Consume hoặc parse trong callback, không trả stream đang mở ra ngoài | Thích hợp cho API tích hợp thực tế |

**Không trả trực tiếp `InputStream` từ handler** để caller đọc sau. Khi `execute` kết thúc, connection/entity có thể đã được giải phóng; stream đó không còn được bảo đảm sử dụng. Nếu cần streaming thật, dùng API/lifecycle thích hợp và quản lý đóng tài nguyên có chủ đích.

### 7.1. BasicHttpClientResponseHandler

~~~java
import org.apache.hc.client5.http.impl.classic.BasicHttpClientResponseHandler;

String text = client.execute(
        new HttpGet("https://api.partner.example/v1/status"),
        new BasicHttpClientResponseHandler());
~~~

`BasicHttpClientResponseHandler` thuận tiện khi endpoint trả text và số lượng dữ liệu nhỏ. Với mã status **từ 300 trở lên**, handler này có thể ném `HttpResponseException` thay vì trả body bình thường; vậy nên các 3xx chưa follow cũng có thể bị coi là lỗi theo hành vi của handler có sẵn. Điều này **khác** việc đọc mọi response status bằng một custom handler.

Đừng chọn Basic handler khi cần phân tích body lỗi JSON có cấu trúc, cần giữ status/headers chi tiết, hoặc response nhị phân rất lớn. Vì nó trả `String`, client phải đọc dữ liệu vào bộ nhớ và decode text.

### 7.2. Handler tự kiểm tra status, headers và entity

~~~java
import org.apache.hc.core5.http.ClassicHttpResponse;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import java.nio.charset.StandardCharsets;

HttpClientResponseHandler<String> handler =
        (ClassicHttpResponse response) -> {
            int status = response.getCode();
            HttpEntity entity = response.getEntity();

            // Ví dụ hợp đồng response nhỏ, JSON/text UTF-8.
            String body = entity == null
                    ? ""
                    : EntityUtils.toString(entity, StandardCharsets.UTF_8);

            if (status >= 200 && status < 300) {
                return body;
            }

            if (status == 404) {
                throw new IllegalArgumentException("Không có đơn hàng");
            }
            if (status == 429 || status == 503) {
                throw new IllegalStateException(
                        "Upstream tạm bận: HTTP " + status);
            }

            throw new IllegalStateException(
                    "Upstream trả HTTP " + status);
        };

String body = client.execute(
        new HttpGet("https://api.partner.example/v1/orders/42"),
        handler);
~~~

Trong handler trên:

1. `response.getCode()` cung cấp HTTP status thực tế, kể cả 3xx/4xx/5xx nếu transport **không** tự follow hoặc chuyển đổi response.
2. `response.getEntity()` có thể là `null` (ví dụ 204 No Content). Không giả định mọi 2xx đều chứa JSON.
3. `EntityUtils.toString(...)` đọc **toàn bộ entity** thành String; chỉ thích hợp với body có giới hạn, biết là text và có charset phù hợp.
4. Ví dụ cố tình **không log body lỗi** vì nó có thể chứa dữ liệu nhạy cảm; ở hệ thống thật nên có exception phân loại rõ status và mã lỗi từ upstream.
5. Throw exception trong handler là cách chuyển lỗi HTTP thành lỗi ứng dụng. Nó không biến HTTP 503 thành lỗi network: status vẫn là tín hiệu HTTP.

`EntityUtils.toString(entity, StandardCharsets.UTF_8)` dùng charset mặc định khi content type không chỉ rõ charset; nếu response khai báo charset khác, hàm có thể áp dụng charset đó. Trong hệ thống yêu cầu JSON UTF-8 và schema rõ ràng, nên **kiểm tra `Content-Type` và giải mã theo contract**, không đọc mọi payload binary thành String.

### 7.3. Trả một DTO thay vì String

Với JSON response đã được kiểm tra media type, có thể parse ngay trong handler:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;

record OrderView(String id, String status) {}

ObjectMapper mapper = new ObjectMapper();

HttpClientResponseHandler<OrderView> jsonHandler = response -> {
    int status = response.getCode();

    if (status == 404) {
        throw new IllegalArgumentException("Order not found");
    }
    if (status < 200 || status >= 300) {
        throw new IllegalStateException(
                "Unexpected HTTP status " + status);
    }

    HttpEntity entity = response.getEntity();
    if (entity == null) {
        throw new IllegalStateException(
                "Response thành công nhưng thiếu JSON body");
    }

    // Parser đọc dữ liệu ngay khi handler còn giữ response.
    try (var input = entity.getContent()) {
        return mapper.readValue(input, OrderView.class);
    }
};

OrderView order = client.execute(
        new HttpGet("https://api.partner.example/v1/orders/42"),
        jsonHandler);
~~~

`mapper.readValue` parse JSON từ response stream **trong vòng đời handler**. Đoạn ví dụ dùng DTO đơn giản, lược bỏ kiểm tra `Content-Type` và giới hạn bytes để tập trung vào cách vận hành; ứng dụng thật cần thêm cả hai. Khi server trả 204, không ép deserialize thành DTO: xử lý như một trạng thái không có body theo hợp đồng.

`ObjectMapper` có thể được tái sử dụng sau khi cấu hình xong, tránh tạo mapper mới cho từng request. Các rule serialize/deserialize phải tương thích với API ngoài.

### 7.4. Đừng giữ dữ liệu streaming quá lâu

Nếu response body lớn hoặc stream không kết thúc sớm, cách đọc toàn bộ `EntityUtils.toString(...)` hoặc Jackson vào một DTO lớn có thể tiêu thụ nhiều RAM và giữ connection lâu. Cần đặt giới hạn số byte đọc, timeout, và chiến lược streaming xuống file/đích nhận phù hợp.

Một handler chỉ nên trả **kết quả đã hoàn tất**; nếu muốn trả stream cho người gọi, phải quản lý vòng đời response thô một cách tường minh và bảo đảm caller đóng nó. Không dùng handler rồi giữ stream sau khi `execute` trả về.

## 8. API trả response thô và giải phóng tài nguyên

Đôi khi bạn cần xử lý response chunk-by-chunk, đọc metadata đặc biệt hoặc điều khiển cách đóng response. Apache HttpClient 5 classic có API cấp thấp cho phép lấy response đang mở (ví dụ `executeOpen(...)` trong các phiên bản hỗ trợ). Với dạng này, caller phải đóng response và tiêu thụ/đóng entity đúng cách.

Ví dụ minh họa:

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpResponse;
import org.apache.hc.core5.http.io.entity.EntityUtils;

// Sử dụng khi cần quản lý response trực tiếp; API handler vẫn được ưu tiên.
HttpGet get = new HttpGet(
        "https://api.partner.example/v1/orders/42");

try (CloseableHttpResponse response =
             client.executeOpen(null, get, null)) {
    int status = response.getCode();

    if (response.getEntity() != null) {
        String body = EntityUtils.toString(response.getEntity());
        // Xử lý body trong phạm vi try trước khi response đóng.
    }

    System.out.println("Status: " + status);
}
~~~

Nếu dữ liệu chưa được đọc hết hoặc entity đang có stream, việc **đóng response** giải phóng tài nguyên nhưng có thể khiến connection không tái sử dụng được; điều này hợp lý để tránh giữ socket vô hạn. Khi cần tối ưu pooling, hãy thiết kế cách tiêu thụ entity đầy đủ trong giới hạn cho phép. Không dựa vào garbage collector để “tự đóng socket”.

Các overload `execute(...)` trả response trực tiếp có thể được đánh dấu deprecated ở những phiên bản 5.x; dùng **handler API** cho tác vụ thông thường và tham khảo API tương ứng của phiên bản khi buộc phải thao tác cấp thấp.

## 9. Phân biệt HTTP status và lỗi thực thi

**HTTP status** là phần của một response đã nhận. **Exception mạng** biểu thị vấn đề khi cố trao đổi request/response. Hai nhóm cần xử lý khác nhau.

| Tín hiệu | Ví dụ | Cách xử lý đúng |
| --- | --- | --- |
| **2xx** | 200 OK, 201 Created, 204 No Content | Xử lý body/status theo contract, không mặc định mọi 2xx đều có JSON |
| **3xx** | 301/302/303/307/308 | Xem redirect policy và `Location`; khi follow có thể đổi method/URI/body |
| **4xx** | 400, 401, 403, 404, 415 | Thường là input/auth/permission/media type; phân loại nghiệp vụ, tránh retry y nguyên |
| **429** | Too Many Requests | Xem `Retry-After`, giới hạn concurrency, retry budget |
| **5xx** | 500/502/503/504 | Có thể là lỗi tạm thời; retry có điều kiện và theo idempotency |
| **DNS/TCP/TLS** | Không resolve được host, connect fail, cert lỗi | Exception I/O/transport; không có status HTTP hợp lệ |
| **Pool chờ quá lâu** | Tất cả connection đã dùng | Timeout lấy connection; kiểm tra pool saturation |
| **Read/response timeout** | Upstream phản hồi chậm hoặc treo | Exception; không kết luận server chưa xử lý request |
| **Đứt kết nối sau POST** | Server đã nhận body nhưng client mất response | Trạng thái nghiệp vụ có thể không rõ; cần idempotency hoặc kiểm tra trạng thái |

Trong handler tùy chỉnh, `response.getCode()` giúp phân loại response. `HttpClientResponseHandler` có thể ném `IOException` hoặc `HttpException` (theo API). Khi chạy `execute`, network error cũng có thể phát sinh **trước khi handler được gọi**. Không cố “bắt mọi exception rồi chuyển thành HTTP 500”: như vậy đánh mất chẩn đoán giữa lỗi đối tác và lỗi mạng.

### 9.1. Retry không chỉ phụ thuộc status

Với `GET` idempotent, retry một số lỗi tạm thời có thể hợp lý trong budget. Với `POST /payments`, timeout xảy ra sau khi body đã tới server có thể dẫn tới thanh toán thành công ở upstream dù client không nhận response. Việc gửi lại có nguy cơ tạo giao dịch thứ hai.

- Dùng `Idempotency-Key` **chỉ khi API đối tác hỗ trợ và định nghĩa semantics**.
- Hạn chế số lần thử, thời gian backoff và tổng deadline.
- Phân biệt tự động retry của HTTP engine với retry ở lớp ứng dụng; nếu cả hai cùng hoạt động không kiểm soát, số request thực tế có thể vượt kỳ vọng.
- Body entity phải có khả năng replay khi cần phát lại; stream chỉ dùng một lần không an toàn để resend.
- `429`/`503` có thể có `Retry-After` là delta-seconds hoặc HTTP-date; không giả định luôn là một số nguyên.

`HttpClients.custom().disableAutomaticRetries().build()` là lựa chọn khi muốn **chủ động** thực hiện chính sách retry tại tầng nghiệp vụ. Không tự động bật lại mọi loại retry trong lúc xử lý post có side effect.

## 10. Redirect, authentication và dữ liệu nhạy cảm

Nếu bật redirect handling, một phản hồi 3xx có thể dẫn tới request mới ở URI khác. Với `301/302`, `POST` có thể trở thành `GET` theo chính sách client; `303` hướng tới GET để truy xuất kết quả; `307/308` yêu cầu giữ method/body khi follow.

Trong môi trường nhiều service hoặc multi-tenant, hãy kiểm tra:

1. `Location` có chuyển sang scheme, hostname hoặc port mới không?
2. Có thể gửi credential tới target mới không, hay phải bỏ/tạo lại?
3. Body stream có thể phát lại không? POST đã có side effect chưa?
4. Có chặn chuyển HTTPS → HTTP không?
5. Có giới hạn redirect hop, budget và allowlist host không?
6. Proxy/cookie có làm thay đổi origin thực tế hoặc phạm vi credential không?

Đoạn ví dụ cấu hình `disableRedirectHandling()` để response handler nhìn được status 3xx. Với tích hợp service có dữ liệu nhạy cảm, thường nên kiểm tra target trước khi follow, thay vì tin `Location` tùy ý.

Không log bearer token, cookie, nội dung response nhạy cảm hoặc URL chứa query bí mật. Tracing nên dùng URI template, status, tên dependency, thời gian và correlation ID; tránh đưa toàn URL hoặc raw body thành nhãn metric.

## 11. Dùng Apache HttpClient 5 bên dưới Spring RestClient

Một điểm mạnh khi chọn Apache HttpClient 5 là có thể dùng làm transport cho **Spring RestClient**, thông qua `HttpComponentsClientHttpRequestFactory`. Spring vẫn cung cấp API URI, converters và status handling; Apache vẫn quản lý connection/pool/transport theo cấu hình.

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CloseableHttpClient apache = HttpClients.custom()
        .disableRedirectHandling()
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(new HttpComponentsClientHttpRequestFactory(apache))
        .build();

String json = restClient.get()
        .uri("/v1/orders/{id}", 42)
        .retrieve()
        .body(String.class);

// Trong ứng dụng thật: quản lý vòng đời bean apache/factory khi shutdown.
~~~

**Không trộn cơ chế xử lý response của hai tầng:** Nếu gọi `RestClient.retrieve()`, Spring tự chọn message converter và ánh xạ mặc định 4xx/5xx thành exception. Bạn **không** truyền `HttpClientResponseHandler` trực tiếp cho `RestClient`. Response handler Apache dùng khi gọi **`CloseableHttpClient.execute(...)`**; handler của Spring nằm ở API Spring (`retrieve()`, `onStatus(...)` hoặc `exchange(...)`).

Nếu ứng dụng Spring chỉ cần REST API đồng bộ, `RestClient` có thể giảm code thao tác status/JSON, còn `HttpComponentsClientHttpRequestFactory` vẫn cho phép cấu hình pool và proxy ở transport. Chọn lớp thích hợp để tránh lặp retry, redirect và xử lý lỗi ở cả hai tầng.

## 12. Quan sát vận hành: pool, latency và lỗi

Một response handler viết đúng giúp giảm nguy cơ giữ connection sau khi xử lý response. Tuy nhiên, hiệu quả vẫn phụ thuộc lưu lượng, số connection, body size và thời gian xử lý trong handler.

Ví dụ các thước đo cần theo dõi:

| Thước đo | Ý nghĩa vận hành | Tín hiệu cần phân biệt |
| --- | --- | --- |
| Connection leased/available/pending | Đang dùng, rảnh và đang chờ pool | Pending cao kéo dài có thể do pool nhỏ, body đọc chậm hoặc downstream chậm |
| Thời gian đợi pool | Latency trước khi có connection | Không phải connect timeout |
| Thời gian kết nối/TLS | Chi phí tạo connection mới | Keep-alive và connection reuse có thể giảm chi phí này |
| Response latency | Thời gian chờ/nhận response | Cần xem semantics cụ thể của timeout |
| 4xx/429/5xx theo upstream | Hợp đồng sai, throttling, lỗi đối tác | Phân loại để không retry 400/401 mù |
| Exceptions DNS/TCP/TLS | Lỗi tầng kết nối | Có thể không có HTTP status |
| Số redirect/retry | Request phát sinh thêm so với gọi nghiệp vụ | Có thể nhân tải lên upstream |
| Body bytes / duration | Kích thước upload/download và thời gian sử dụng connection | Body lớn/streaming có thể giữ connection lâu |

Đừng dùng nguyên URI query, token hoặc giá trị user ID làm metric tags có cardinality lớn. Dùng service name, method, status class, URI template và lỗi đã phân loại.

Nếu service thường xuyên hết pool, hãy điều tra **handler có tiêu thụ body đúng không**, response stream có bị giữ lâu không, timeout có quá dài không và concurrency có vượt khả năng upstream không. Không nên tăng `maxConnTotal` liên tục mà bỏ qua nguyên nhân.

## 13. Kiểm thử với HTTP server cục bộ

Một unit test mock handler có thể xác nhận mapping status, nhưng **không chứng minh** method, header và body thực sự được gửi ra mạng. Dùng test server loopback để quan sát request và chạy handler trên response thật.

Ví dụ Java 17+ dùng `jdk.httpserver` (với Java module system có thể cần `requires jdk.httpserver;`):

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import org.apache.hc.client5.http.classic.methods.HttpPost;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.http.io.entity.StringEntity;

public class ApacheClientProbe {
    public static void main(String[] args) throws Exception {
        AtomicReference<String> method = new AtomicReference<>();
        AtomicReference<String> contentType = new AtomicReference<>();
        AtomicReference<byte[]> receivedBody = new AtomicReference<>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/orders", exchange -> {
            method.set(exchange.getRequestMethod());
            contentType.set(exchange.getRequestHeaders()
                    .getFirst("Content-Type"));
            receivedBody.set(exchange.getRequestBody().readAllBytes());

            byte[] reply = "{\"id\":\"A-42\"}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json; charset=UTF-8");
            exchange.sendResponseHeaders(201, reply.length);
            try (var out = exchange.getResponseBody()) {
                out.write(reply);
            }
        });
        server.start();

        try (CloseableHttpClient client = HttpClients.custom()
                .disableRedirectHandling()
                .build()) {

            String json = "{\"note\":\"Cà phê sữa\"}";
            HttpPost post = new HttpPost("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/orders");

            post.setHeader("Accept", "application/json");
            post.setEntity(new StringEntity(
                    json, ContentType.APPLICATION_JSON));

            HttpClientResponseHandler<String> handler = response -> {
                if (response.getCode() != 201) {
                    throw new IllegalStateException(
                            "Unexpected status: " + response.getCode());
                }
                return EntityUtils.toString(
                        response.getEntity(), StandardCharsets.UTF_8);
            };

            String response = client.execute(post, handler);

            if (!"POST".equals(method.get())) {
                throw new AssertionError("Sai HTTP method");
            }
            if (contentType.get() == null
                    || !contentType.get().startsWith("application/json")) {
                throw new AssertionError("Sai Content-Type");
            }
            byte[] expected = json.getBytes(StandardCharsets.UTF_8);
            if (!java.util.Arrays.equals(
                    expected, receivedBody.get())) {
                throw new AssertionError("Request body đã bị thay đổi");
            }
            if (!"{\"id\":\"A-42\"}".equals(response)) {
                throw new AssertionError("Sai response");
            }

            System.out.println("PASS");
        } finally {
            server.stop(0);
        }
    }
}
~~~

Test này kiểm tra **POST, Content-Type, raw UTF-8 bytes và response handler**. Cần có dependency Apache HttpClient 5 tương thích; server loopback là test riêng, không gọi host thật. Với test nâng cao, thêm thread pool và test nhiều request để xác nhận khả năng reuse và giới hạn pool, nhưng không cần benchmark giả tạo bằng một server quá đơn giản.

### 13.1. Ma trận kiểm thử lỗi và lifecycle

| Kịch bản | Cấu hình test server | Điều cần xác minh |
| --- | --- | --- |
| 200 JSON | Trả body JSON đúng | Handler parse thành DTO, đóng tài nguyên |
| 204 No Content | Không có entity | Handler trả kết quả phù hợp, không dereference `null` |
| 400 JSON lỗi | Trả 400 kèm mã lỗi | Phân loại validation, không retry vô ích |
| 404 | Tài nguyên không tồn tại | Có thể chuyển thành `Optional.empty()` theo hợp đồng |
| 429/503 | Trả status và `Retry-After` | Chính sách retry có giới hạn, backoff và idempotency |
| 3xx | Trả 307/308 với `Location` | Handler thấy 3xx khi redirect bị tắt; bật follow thì kiểm tra request đích |
| Response chậm | Delay trước header/body | Timeout đúng pha, pool được giải phóng |
| Connection reset | Đóng socket giữa chừng | Exception được phân loại, request có thể đã tới server |
| Body lớn | Trả nhiều MB | Không dùng `EntityUtils.toString` không giới hạn |
| Pool nhỏ | Nhiều request đồng thời, ít connections | Thấy pending, connection acquire timeout rõ ràng |
| Response handler ném exception | Handler cố tình throw | Resources được dọn theo handler execute API |
| POST body không replay | Sử dụng stream chỉ đọc một lần | Retry/redirect không làm body trống hoặc side effect trùng |

Với lỗi mạng thực sự, nên có HTTP test server/proxy cho phép mô phỏng timeout, slow body, half-close/reset. Mock phương thức `client.execute(...)` đơn thuần không kiểm tra được connection pool hoặc socket.

## 14. Sai lầm thường gặp

**“Mỗi request cần tạo `CloseableHttpClient` mới.”** Client là đối tượng sở hữu cấu hình và kết nối; nên tái sử dụng qua nhiều exchange và đóng ở cuối lifecycle.

**“Response handler chỉ là callback tiện cú pháp.”** Handler còn tạo **ranh giới sở hữu response**: xử lý xong và trả giá trị đã hoàn tất, sau đó execute API có thể dọn tài nguyên.

**“Dùng `BasicHttpClientResponseHandler` thì mọi 3xx/4xx/5xx đều trả String.”** Không. Handler này ném lỗi cho status không thành công theo quy tắc của nó; dùng handler tùy chỉnh khi cần phân loại chi tiết.

**“`EntityUtils.toString` phù hợp mọi response.”** Không. Nó đọc toàn bộ body và decode text, không phù hợp file nhị phân/stream lớn hoặc content type khác.

**“HTTP 503 tự động là IOException.”** 503 là response status; IOException biểu thị vấn đề thực thi HTTP exchange. Handler có thể chủ động chuyển status 503 thành exception nghiệp vụ.

**“Chỉ cần đóng client, không cần quan tâm body.”** Đóng client cuối ứng dụng không thay thế tiêu thụ/đóng entity trong từng exchange. Response giữ tài nguyên lâu có thể làm cạn pool.

**“Tăng maxConnTotal là sửa được mọi timeout.”** Không. Phải phân biệt chờ pool, connect, TLS, response delay, throughput, body lớn và quá tải downstream.

**“Apache HttpClient 5 chính là HttpClient 4 với package khác.”** Cấu trúc class/package, timeout API, connection manager và response handler có thay đổi. Dùng ví dụ đúng 5.x và tránh trộn import `org.apache.http.*` của 4.x.

## 15. Bài thực hành

Bạn đang xây client tích hợp đơn hàng với đối tác:

1. Tạo một `CloseableHttpClient` dùng chung, pool tối đa 40 connections, tối đa 10 mỗi route, timeout chờ pool 1 giây và response 5 giây. Chọn policy redirect tường minh.
2. Tạo `GET /v1/orders/{id}` bằng `HttpGet` và `URIBuilder` khi có query, đặt `Accept` và correlation ID.
3. Tạo `POST /v1/orders` với DTO được JSON serializer chuyển thành UTF-8; gắn `StringEntity`/`ByteArrayEntity` và `Content-Type` phù hợp.
4. Viết `HttpClientResponseHandler<OrderView>`: 200 trả DTO, 204 xử lý không body theo hợp đồng, 404 trả trạng thái not found, 429/503 tạo lỗi có thể cân nhắc retry; các lỗi còn lại có mã rõ ràng.
5. Viết local HTTP server nhận request thật, trả lần lượt 200, 204, 400, 429, 503; thêm response chậm, lỗi kết nối giữa chừng và body lớn.
6. Đo pool leased/pending, phân biệt response status với exception và chứng minh response đã xử lý xong không giữ socket.
7. Đưa client vào Spring RestClient qua `HttpComponentsClientHttpRequestFactory`, rồi so sánh: ở đâu Jackson/status mapping do Spring xử lý, ở đâu Apache quản lý connection.

**Câu hỏi tự kiểm tra**

**Câu 1.** `CloseableHttpClient` nên tạo cho mỗi request hay dùng chung?  
**Đáp án:** Thường dùng chung trong phạm vi ứng dụng/service và đóng khi shutdown, để tái sử dụng pool kết nối.

**Câu 2.** `HttpClientResponseHandler<T>` khác gì việc caller giữ `CloseableHttpResponse`?  
**Đáp án:** Handler xử lý response và trả dữ liệu hoàn chỉnh trong phạm vi `execute`; execute API quản lý việc dọn entity/connection. Với response thô, caller phải tự đóng đúng lúc.

**Câu 3.** Server trả 404, `execute(request, customHandler)` có mặc nhiên ném `IOException` không?  
**Đáp án:** Không. Đây là HTTP response; handler đọc status và quyết định trả dữ liệu hay ném lỗi nghiệp vụ. Basic handler có chính sách ném exception riêng.

**Câu 4.** `setConnectionRequestTimeout(2s)` có giống TCP connect timeout không?  
**Đáp án:** Không. Nó giới hạn thời gian đợi connection từ pool; TCP connect timeout là giới hạn ở bước thiết lập kết nối.

**Câu 5.** Vì sao không trả `entity.getContent()` ra ngoài handler?  
**Đáp án:** Khi `execute` kết thúc, tài nguyên response có thể đã được giải phóng; stream không còn được bảo đảm dùng được. Cần parse hoặc consume dữ liệu trong handler, hoặc quản lý response thô khi cần streaming.

> **Ghi nhớ:** `CloseableHttpClient` sở hữu hoạt động HTTP và vòng đời kết nối; request xác định **URI, method, headers và entity**; `HttpClientResponseHandler` là nơi **đọc status, giải mã body, ánh xạ lỗi và kết thúc sở hữu response**. Thiết kế tốt cần tái sử dụng client, giới hạn tài nguyên và kiểm thử yêu cầu/phản hồi trên kết nối thật.
