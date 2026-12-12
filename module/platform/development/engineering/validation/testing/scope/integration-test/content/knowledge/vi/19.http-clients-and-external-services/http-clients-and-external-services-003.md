# Xác minh URL, method, header, query và request body

## 1. Vì sao phải kiểm chứng HTTP request thực sự được gửi?

Trong chương **HTTP client và dịch vụ ngoài** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và những phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp xây dựng bộ test ổn định trong CI. Ở ranh giới giữa ứng dụng và dịch vụ bên ngoài, điều cần kiểm chứng không chỉ là “service gọi client”, mà là **client đã phát đi HTTP request đúng hợp đồng**.

Ví dụ hệ thống đặt hàng gọi API đối tác:

```http
GET /v1/orders?customer=CUST%2042%20%26%20VIP&tag=new&tag=priority%2Bvip&page=2 HTTP/1.1
Host: api.partner.example
Accept: application/json
X-Api-Key: <secret>
X-Correlation-Id: trace-get-001
```

Phía đối tác trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"ids":["EXT-101","EXT-102"]}
```

Một unit test kiểu:

```java
verify(partnerOrdersClient).findOrders(...);
```

chỉ xác nhận mock method Java được gọi. Nó **không** chứng minh:

- URL có đúng scheme, host, port, path và phiên bản API không.
- Client dùng `GET`, `POST`, `PUT` hay `PATCH` đúng hợp đồng.
- Giá trị query có dấu `&`, `+`, `%`, khoảng trắng hoặc tiếng Việt được mã hóa đúng.
- `Accept`, `Content-Type`, authentication và correlation headers có tên/giá trị đúng.
- Request body thực sự được serialize thành JSON đúng trường, kiểu dữ liệu và đơn vị.
- HTTP client gọi đúng mock server của CI thay vì endpoint production.
- Khi retry, request không vô tình đổi idempotency key hoặc body.

**Mục tiêu bài học:** ghi nhận request đã được transport gửi tới một HTTP mock server chạy trên localhost; assert chính xác URL, method, header, query và body; phân tích các failure mode; rồi tích hợp với Spring TestContext mà không nhầm stub provider với mock của chính client adapter.

> **Quy tắc:** kiểm thử outbound HTTP phải quan sát request **tại ranh giới phía đối tác nhận**, không suy ra request từ tên method Java hay DTO đầu vào.

## 2. Ranh giới tích hợp: client thật, provider giả lập

```mermaid
flowchart LR
    T["JUnit test"] --> S["Order service hoặc HTTP adapter thật"]
    S --> C["RestClient / WebClient thật"]
    C --> J["URI builder, headers, JSON codec"]
    J --> H["HTTP transport qua localhost socket"]
    H --> M["MockWebServer / WireMock"]
    M --> R["RecordedRequest: URL, method, headers, body"]
    M --> P["Response fixture: 200 / 422 / 503 / delay"]
    P --> C
    R --> A["JUnit contract assertions"]
```

Với thiết kế này, ta giữ **code dựng request và HTTP transport** thực; chỉ thay **hệ thống đối tác** bằng mock HTTP server có kiểm soát. Bài test chạy một HTTP request qua socket localhost, không cần credentials production, không phụ thuộc dữ liệu/rate limit của provider thật.

| Cách kiểm tra | Thành phần bị thay thế | Có thể kết luận | Không thể kết luận |
| --- | --- | --- | --- |
| Mockito mock `PartnerOrdersClient` | Chính HTTP adapter | Service gọi adapter đúng tham số | Không biết method, URL, header, JSON wire body. |
| Mock request factory/transport | Phần transport | Client dựng request theo cấu hình framework | Không chứng minh socket thực được dùng. |
| HTTP stub server ở localhost | Provider bên ngoài | Client thật gửi request qua HTTP, stub ghi nhận các thành phần | Provider live/TLS/proxy production chấp nhận request. |
| Provider contract verification | Hợp đồng được đối chiếu tại provider | Contract đã được phía provider xác minh ở phiên bản cụ thể | Không bảo đảm môi trường production không đổi về sau. |
| Sandbox/provider integration test | Ít hoặc không thay provider | Dịch vụ thật chấp nhận request với tài khoản/môi trường test | Không bảo đảm mọi request/failure future đều thành công. |

Không cần mọi test đều gọi sandbox. Thông thường nên có nhiều test mock-server xác định ở PR, contract verification theo cadence/gate phù hợp và một tập sandbox smoke có kiểm soát.

### 2.1. “HTTP thật” ở đây có nghĩa gì?

MockWebServer/WireMock mở socket trên localhost; client thực hiện HTTP request tới socket ấy. Vì vậy test có thể kiểm tra method, path, query, headers và body **đã gửi**, không chỉ object Java. Nhưng nó chưa đi qua DNS/TLS/reverse proxy production, chưa xác minh OAuth token provider cấp, và chưa chứng minh đối tác có xử lý business operation.

Khi kết luận, hãy nói: **“Adapter gửi request đúng hợp đồng đã định nghĩa tới stub server qua HTTP”**, không nói: **“Toàn bộ tích hợp provider production đã được xác minh.”**

## 3. Đọc đúng năm phần cần kiểm chứng

Một request có thể được mô tả bằng contract:

| Thành phần | Ví dụ | Assertion quan trọng |
| --- | --- | --- |
| URL | `https://api.partner.example/v1/orders` | Host/scheme theo environment, path version, base URL prefix và port test. |
| Method | `GET` để tìm, `POST` để tạo | Đúng chữ method, không suy từ tên operation. |
| Headers | `Accept`, `Content-Type`, `X-Api-Key`, `X-Correlation-Id` | Tên/giá trị/số lần xuất hiện; không rò rỉ token. |
| Query | `customer`, `tag` lặp, `page` | Key, giá trị sau decode, cardinality và policy null/empty. |
| Body | JSON có `amountMinor`, `currency`, `itemCodes` | Trường, kiểu, giá trị, đơn vị và field không được gửi. |

Ngoài năm phần đó, response status/body và số request thực tế là bằng chứng bổ sung cần thiết khi kiểm tra client behavior, retry hoặc error mapping.

### 3.1. Path và query không thể dùng thay nhau

```text
https://partner.example:443/v1/customers/C-17/orders?status=PAID&page=2
|scheme|       host   |port|----------- path --------|----- query ----|
```

Path variable nhận một tài nguyên; query parameter thường diễn đạt lọc/sort/paging. Giá trị `C-17` trong path không nhất thiết mã hóa cùng cách với giá trị trong query. Fragment `#...` không được gửi như một phần request target HTTP thông thường.

Chọn mức assertion theo hợp đồng: với API thường, nên so các query value **sau decode**; với API ký HMAC trên canonical URL, phải kiểm tra encoded query, thứ tự và byte representation theo specification thực.

## 4. Công cụ: MockWebServer và WireMock

| Công cụ | Phương pháp | Điểm mạnh |
| --- | --- | --- |
| **OkHttp MockWebServer** | `enqueue(MockResponse)`, `takeRequest()` | Ghi toàn bộ HTTP request, dễ kiểm tra URL, method, header, body và thứ tự attempts. |
| **WireMock** | Stub mapping, request matcher và verification journal | Matching URL/query/headers/JSON, scenario, delay/fault linh hoạt. |

Bài này chọn **MockWebServer với API OkHttp 4.x** cho các ví dụ có thể đọc độc lập. Với OkHttp 5 hoặc WireMock phiên bản khác, package/dependency có thể khác: khi áp dụng, dùng phiên bản phù hợp dependency management của dự án.

### 4.1. Tại sao dùng dynamic port?

Hardcode `localhost:8089` có thể xung đột với service trên máy phát triển hoặc test class khác chạy song song. `server.start()` trên một `MockWebServer` mới dùng cổng động theo API, và `server.url("/")` trả URL chính xác. Test cần đưa URL đó vào adapter **trước khi adapter được tạo**.

Không nên chờ một test khác dọn queue/server mới chạy; mỗi test nên có fixture riêng hoặc cơ chế reset rõ, tránh phụ thuộc thứ tự.

## 5. Hợp đồng API minh họa

Giả sử đối tác có hai operation:

```text
GET /v1/orders
  Query: customer=<string>, page=<integer>, tag=<string> lặp 0..N lần
  Headers: X-Api-Key, X-Correlation-Id, Accept: application/json
  200 JSON: {"ids":["EXT-101","EXT-102"]}

POST /v1/orders
  Headers: X-Api-Key, X-Correlation-Id, Idempotency-Key,
           Accept: application/json, Content-Type: application/json
  Body: {"customerId":"CUST-42","amountMinor":1999,
         "currency":"USD","itemCodes":["SKU-1","SKU-2"]}
  201 JSON: {"orderId":"EXT-303","status":"ACCEPTED"}
```

Đây là **hợp đồng giả định để thực hành**, không phải endpoint của một provider cụ thể. `amountMinor = 1999` biểu thị 1.999 đơn vị nhỏ nhất, không phải 1.999 USD theo cách đọc dấu phân cách hàng nghìn; với USD, đó tương ứng 19,99 USD. Quy tắc currency/rounding của hệ thống thực phải được định nghĩa chính xác hơn.

### 5.1. DTO dùng Java record

```java
import java.util.List;

public record PartnerOrdersPage(List<String> ids) {}

public record CreatePartnerOrderRequest(
        String customerId,
        long amountMinor,
        String currency,
        List<String> itemCodes) {}

public record CreatedPartnerOrder(
        String orderId,
        String status) {}
```

Trong code thực, các record được đặt trong file/type visibility phù hợp với Java, ví dụ ba file public riêng hoặc nested types. Ví dụ assume Java 17+ và Jackson converter có thể deserialize record. Nếu provider dùng `snake_case`, `@JsonProperty`/naming strategy phải được cấu hình đúng và test raw JSON body theo **wire field name**.

### 5.2. Client thật dùng Spring `RestClient`

`RestClient` có trong Spring Framework 6.1+; dự án cần Spring Web và converter JSON (thường qua Spring Boot starter phù hợp). Client dưới đây dùng URI template variables thay vì nối chuỗi query thủ công.

```java
import java.net.URI;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class PartnerOrdersClient {

    private final RestClient http;

    public PartnerOrdersClient(
            RestClient.Builder builder,
            URI baseUrl,
            String apiKey) {

        Objects.requireNonNull(builder);
        Objects.requireNonNull(baseUrl);
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException("API key required");
        }

        this.http = builder
                .baseUrl(baseUrl.toString())
                .defaultHeader("X-Api-Key", apiKey)
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .build();
    }

    public PartnerOrdersPage findOrders(
            String customerCode,
            List<String> tags,
            int page,
            String correlationId) {

        Objects.requireNonNull(customerCode);
        Objects.requireNonNull(tags);
        if (page < 0) {
            throw new IllegalArgumentException("page must be >= 0");
        }

        return http.get()
                .uri(builder -> {
                    var uri = builder.path("/v1/orders")
                            .queryParam("customer", "{customer}")
                            .queryParam("page", "{page}");

                    Map<String, Object> variables = new HashMap<>();
                    variables.put("customer", customerCode);
                    variables.put("page", page);

                    for (int i = 0; i < tags.size(); i++) {
                        String name = "tag" + i;
                        uri.queryParam("tag", "{" + name + "}");
                        variables.put(name, tags.get(i));
                    }
                    return uri.build(variables);
                })
                .header("X-Correlation-Id", correlationId)
                .retrieve()
                .body(PartnerOrdersPage.class);
    }

    public CreatedPartnerOrder createOrder(
            CreatePartnerOrderRequest request,
            String correlationId,
            String idempotencyKey) {

        Objects.requireNonNull(request);
        return http.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .header("X-Correlation-Id", correlationId)
                .header("Idempotency-Key", idempotencyKey)
                .body(request)
                .retrieve()
                .body(CreatedPartnerOrder.class);
    }
}
```

Đoạn này minh họa trách nhiệm của adapter:

1. Chọn `GET` hoặc `POST` đúng operation.
2. Dùng `path("/v1/orders")` thay vì nối path và query vào một string.
3. Bind query value qua **URI template variable**, giúp mã hóa dữ liệu đặc biệt như dấu cách, `&` và `+`, thay vì coi chúng là cú pháp URL.
4. Gửi `Accept` cho response, và `Content-Type` riêng khi có JSON request body.
5. Gắn `X-Correlation-Id`, `Idempotency-Key` đúng vòng đời operation.
6. Serialize DTO bằng HTTP message converter thực và parse response JSON.

**Phạm vi ví dụ:** chưa có policy retry, timeout, redirect, auth token refresh, validation mọi trường hoặc xử lý lỗi domain tùy biến. Không tự suy từ `RestClient` rằng ứng dụng đã có các bảo đảm đó. API key production phải lấy từ secret storage/configuration được phép, không hardcode trong source.

### 5.3. Vì sao bind query qua template variable?

Nếu viết:

```java
String url = "/v1/orders?customer=" + customerCode
        + "&page=" + page;
```

với `customerCode = "CUST 42 & VIP"`, ký tự `&` có thể bị hiểu là dấu phân cách query. Dấu `+` có thể bị giải thành dấu cách trong form-style decoding. Nối chuỗi còn dễ gây double encoding khi code gọi `URLEncoder` rồi builder lại encode thêm.

Hãy xác định **một nơi chịu trách nhiệm mã hóa**, sau đó kiểm tra request thực trong MockWebServer bằng cả giá trị đã decode và encoded representation nếu hợp đồng yêu cầu.

## 6. JUnit 5 + MockWebServer: ghi lại HTTP request đã gửi

Ví dụ dưới đây dùng OkHttp MockWebServer 4.x, JUnit Jupiter, AssertJ, Jackson và Spring RestClient. Stub **không mock** `PartnerOrdersClient`; adapter được dựng thật và gửi HTTP tới localhost.

### 6.1. Lifecycle độc lập của server

```java
import java.io.IOException;
import java.net.URI;
import java.util.List;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import okhttp3.HttpUrl;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class PartnerOrdersClientIT {

    private MockWebServer server;
    private PartnerOrdersClient client;
    private final ObjectMapper mapper = new ObjectMapper();

    @BeforeEach
    void startServer() throws IOException {
        server = new MockWebServer();
        server.start();

        URI baseUrl = server.url("/").uri();
        client = new PartnerOrdersClient(
                RestClient.builder(),
                baseUrl,
                "local-test-key-not-a-real-secret"
        );
    }

    @AfterEach
    void stopServer() throws IOException {
        if (server != null) {
            server.shutdown();
        }
    }

    // Các @Test bên dưới được đặt trong class này.
}
```

Mỗi test method có mock server và response queue riêng, nhờ đó một test không thể vô tình nhận response do test trước enqueue. `server.url("/")` cung cấp scheme/port động, không phụ thuộc số cổng cố định.

### 6.2. GET: method, path, query và header chính xác

```java
@Test
void sendsCorrectGetUrlQueryAndHeaders() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"ids":["EXT-101","EXT-102"]}
                    """));

    PartnerOrdersPage result = client.findOrders(
            "CUST 42 & VIP",
            List.of("new", "priority+vip"),
            2,
            "trace-get-001"
    );

    assertThat(result.ids())
            .containsExactly("EXT-101", "EXT-102");

    RecordedRequest request =
            server.takeRequest(3, TimeUnit.SECONDS);
    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("GET");

    HttpUrl url = request.getRequestUrl();
    assertThat(url).isNotNull();
    assertThat(url.encodedPath()).isEqualTo("/v1/orders");
    assertThat(url.port()).isEqualTo(server.getPort());

    // Url decoder trả về dữ liệu gốc theo hợp đồng:
    assertThat(url.queryParameter("customer"))
            .isEqualTo("CUST 42 & VIP");
    assertThat(url.queryParameter("page"))
            .isEqualTo("2");
    assertThat(url.queryParameterValues("tag"))
            .containsExactly("new", "priority+vip");
    assertThat(url.queryParameterNames())
            .containsExactlyInAnyOrder("customer", "page", "tag");

    assertThat(request.getHeader("Accept"))
            .contains("application/json");
    assertThat(request.getHeader("X-Api-Key"))
            .isEqualTo("local-test-key-not-a-real-secret");
    assertThat(request.getHeader("X-Correlation-Id"))
            .isEqualTo("trace-get-001");

    assertThat(request.getBody().size()).isZero();
    assertThat(server.getRequestCount()).isEqualTo(1);
}
```

Test này chứng minh adapter gửi đúng GET vào localhost stub, giữ nguyên dữ liệu query có dấu cách, `&` và `+`; gửi header cần thiết và không có body. Nếu chỉ assert status 200, một stub quá rộng có thể trả 200 dù path/query sai. Nếu chỉ assert `queryParameter("tag")`, test có thể bỏ lọt tag thứ hai; dùng `queryParameterValues` để xác minh lặp.

### 6.3. POST: body JSON được gửi, không chỉ DTO trong JVM

```java
@Test
void sendsCorrectPostJsonBodyAndIdempotencyHeader()
        throws Exception {

    server.enqueue(new MockResponse()
            .setResponseCode(201)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"orderId":"EXT-303","status":"ACCEPTED"}
                    """));

    CreatePartnerOrderRequest payload =
            new CreatePartnerOrderRequest(
                    "CUST-42",
                    1999L,
                    "USD",
                    List.of("SKU-1", "SKU-2")
            );

    CreatedPartnerOrder response = client.createOrder(
            payload, "trace-post-001", "idem-order-42"
    );

    assertThat(response.orderId()).isEqualTo("EXT-303");
    assertThat(response.status()).isEqualTo("ACCEPTED");

    RecordedRequest request =
            server.takeRequest(3, TimeUnit.SECONDS);
    assertThat(request).isNotNull();

    assertThat(request.getMethod()).isEqualTo("POST");
    assertThat(request.getRequestUrl().encodedPath())
            .isEqualTo("/v1/orders");
    assertThat(request.getRequestUrl().query())
            .isNull();

    assertThat(request.getHeader("Content-Type"))
            .startsWith("application/json");
    assertThat(request.getHeader("Accept"))
            .contains("application/json");
    assertThat(request.getHeader("Idempotency-Key"))
            .isEqualTo("idem-order-42");
    assertThat(request.getHeader("X-Correlation-Id"))
            .isEqualTo("trace-post-001");
    assertThat(request.getHeader("X-Api-Key"))
            .isEqualTo("local-test-key-not-a-real-secret");

    JsonNode actualJson = mapper.readTree(
            request.getBody().readUtf8()
    );
    assertThat(actualJson.path("customerId").asText())
            .isEqualTo("CUST-42");
    assertThat(actualJson.path("amountMinor").isIntegralNumber())
            .isTrue();
    assertThat(actualJson.path("amountMinor").asLong())
            .isEqualTo(1999L);
    assertThat(actualJson.path("currency").asText())
            .isEqualTo("USD");
    assertThat(actualJson.path("itemCodes").isArray())
            .isTrue();
    assertThat(actualJson.path("itemCodes").size())
            .isEqualTo(2);
    assertThat(actualJson.path("itemCodes").get(0).asText())
            .isEqualTo("SKU-1");
    assertThat(actualJson.path("itemCodes").get(1).asText())
            .isEqualTo("SKU-2");

    assertThat(server.getRequestCount()).isEqualTo(1);
}
```

**Điểm cần ghi nhớ:** JSON object không có cam kết thứ tự field trong hầu hết hợp đồng API. `JsonNode` cho phép so tên/kiểu/giá trị mà không làm test giòn vì whitespace hoặc thứ tự key. Trong trường hợp provider yêu cầu **chữ ký trên raw body**, nội dung byte và canonicalization lại là một phần hợp đồng, cần test raw bytes/signature chứ không chỉ parse JSON.

### 6.4. Negative assertion: field không được phép gửi

Một client có thể vô tình serialize object nội bộ chứa cost/secret. Bổ sung assertion:

```java
// Tái sử dụng JsonNode actualJson đã parse ở trên:
assertThat(actualJson.has("internalCost")).isFalse();
assertThat(actualJson.has("password")).isFalse();
assertThat(actualJson.has("debugMetadata")).isFalse();
assertThat(actualJson.size()).isEqualTo(4);
```

Không đọc `request.getBody().readUtf8()` lần hai vì thao tác đọc buffer có thể tiêu thụ bytes; parse một lần và tái sử dụng `JsonNode`. Nếu provider cho phép extension fields, không nhất thiết assert tổng số key bằng bốn; hãy chọn mức chặt theo hợp đồng, đặc biệt với dữ liệu nhạy cảm.

## 7. URL: prefix, path variable, encoding và SSRF

### 7.1. Base URL không phải endpoint hoàn chỉnh

```text
baseUrl = https://api.partner.example
path    = /v1/orders
=> mục tiêu: https://api.partner.example/v1/orders

baseUrl = https://api.partner.example/partner-api
path    = /v1/orders
=> mục tiêu: https://api.partner.example/partner-api/v1/orders
```

Điểm cần test không chỉ là `host`: path prefix, dấu slash cuối và URI builder có thể khiến request đi vào route khác với dự kiến. Cách nối base URL có thể phụ thuộc framework/client configuration; **capture actual request** với cấu hình base URL đại diện là bằng chứng tốt nhất.

### 7.2. Path variable

```java
http.get()
    .uri("/v1/orders/{orderId}", orderId)
    .retrieve()
    .body(CreatedPartnerOrder.class);
```

Tránh `"/v1/orders/" + rawUserInput` khi ID có dấu `/`, `?`, `%` hoặc ký tự reserved. URI template và input validation giúp giới hạn giá trị đầu vào thành **dữ liệu**, thay vì tự ghép cấu trúc URL. Nếu path ID có thể chứa dấu slash như một ký tự dữ liệu, cần xác định encoding và route behavior đúng contract; không giả định mọi proxy/server xử lý encoded slash như nhau.

### 7.3. Các giá trị query cần có fixture

| Input | Rủi ro | Assertion |
| --- | --- | --- |
| `CUST 42` | Dấu cách không encode hoặc bị bỏ | Decoded query bằng giá trị gốc. |
| `A&B` | `&` tách thành key khác | Chỉ có key hợp lệ, giá trị `A&B`. |
| `a+b` | `+` bị giải thành dấu cách | Decoded value bằng `a+b`. |
| `50%` | Percent escape sai/double encoding | Giá trị sau decode `50%`. |
| `Hà Nội` | Encoding Unicode không đúng | Decoded value giữ nguyên dấu. |
| `tag=new&tag=urgent` | Chỉ giữ một tag hoặc nối bằng dấu phẩy | Danh sách repeated query values đúng. |
| `tag=` hoặc không có `tag` | Empty value khác absent key | Policy được định nghĩa và kiểm tra. |

**Không nối input vào query string** hoặc tự gọi `URLEncoder` rồi lại đưa vào builder có encode nếu chưa phân biệt rõ form encoding và URI encoding. Chỉ một điểm chịu trách nhiệm encode giúp tránh `%26` bị biến thành `%2526`.

### 7.4. Raw encoded URL và canonical signature

Với API bình thường, `a=1&b=2` và `b=2&a=1` thường tương đương về ý nghĩa. Với request signing, provider có thể yêu cầu canonical query theo thứ tự và cách percent-encode cố định. Khi đó:

1. Dựng canonical representation theo tài liệu provider.
2. Test sorting, repeated keys, ký tự `+`/`%`/Unicode và whitespace.
3. So raw request target/chữ ký với test vector đã công bố.
4. Không dùng việc các query value đã decode đúng làm **bằng chứng duy nhất** cho signature.

### 7.5. Base URL lấy từ nguồn đáng tin

Không cho user-controlled URL tự do trở thành host mà adapter gọi nếu nghiệp vụ không yêu cầu. Rủi ro **SSRF** xuất hiện khi ứng dụng có thể bị điều khiển gọi localhost, metadata IP hoặc private resources. Nếu cần URL động, phải thiết kế allowlist host/scheme/port và kiểm soát redirect theo threat model.

API key trong `Authorization` hoặc `X-Api-Key` không được vô tình gửi sang host lạ sau redirect. Mock server có thể giúp kiểm thử một số redirect behavior, nhưng không thay thế chính sách egress/proxy/TLS production.

## 8. HTTP method và ngữ nghĩa nghiệp vụ

| Method | Ngữ nghĩa thường dùng | Lỗi cần phát hiện |
| --- | --- | --- |
| `GET` | Đọc danh sách/tài nguyên | Sai method, path/query hoặc vô tình gửi body. |
| `POST` | Tạo tài nguyên/kích hoạt action | Thiếu body/idempotency key, retry không an toàn. |
| `PUT` | Tạo hoặc thay thế trạng thái resource theo contract | Nhầm `PATCH`, gửi representation thiếu field. |
| `PATCH` | Cập nhật một phần theo patch format | Sai `Content-Type` như JSON Patch/Merge Patch. |
| `DELETE` | Xóa resource theo hợp đồng | Sai ID/path, thiếu `If-Match` nếu API dùng optimistic concurrency. |

Tên Java method `createOrder` không chứng minh wire method là POST. Test phải assert:

```java
assertThat(request.getMethod()).isEqualTo("POST");
```

**Idempotency** là thuộc tính quan trọng khi retry. `PUT` thường được mô tả idempotent theo HTTP semantics, nhưng behavior thực của provider vẫn cần xác minh. Với POST, provider có thể hỗ trợ `Idempotency-Key`; cùng business operation phải giữ key ổn định qua retry để tránh tạo hai order do response timeout.

```text
Attempt 1: POST /v1/orders, Idempotency-Key: order-42
Attempt 2: POST /v1/orders, Idempotency-Key: order-42
```

Một test retry cần capture **cả hai request**, kiểm tra method, path, body và key không đổi. Nhưng adapter minh họa ở mục 5 chưa được cấu hình retry, vì vậy không được giả định nó phát hai request trong test bình thường.

## 9. Headers: phân biệt request representation với response preference

```http
Accept: application/json
Content-Type: application/json
X-Correlation-Id: trace-post-001
Idempotency-Key: order-42
Authorization: Bearer <token>
```

- `Accept` cho biết client mong muốn media type nào ở **response**.
- `Content-Type` mô tả media type của **request body**.
- `Authorization`/`X-Api-Key` mang thông tin xác thực; dùng **secret giả** trong test và che giá trị trong CI logs.
- `X-Correlation-Id` cho phép liên kết API inbound, service và request outbound.
- `Idempotency-Key` bảo vệ một operation trước những lần gửi lại theo protocol provider.

Một request GET không có body thường không cần `Content-Type`; một POST JSON thường cần `application/json`, không thể chỉ dùng `Accept` thay thế.

### 9.1. Tên header không phân biệt hoa/thường

HTTP header names là case-insensitive. Test có thể dùng:

```java
assertThat(request.getHeader("X-Correlation-Id"))
        .isEqualTo("trace-post-001");

assertThat(request.getHeaders().values("X-Correlation-Id"))
        .containsExactly("trace-post-001");
```

Kiểm tra danh sách `values` hữu ích khi muốn phát hiện một header bị thêm trùng bởi hai interceptor. Đừng bắt buộc casing nguyên văn của header name nếu protocol không yêu cầu.

### 9.2. Authentication và bảo mật logs

Không in raw `Authorization`, JWT, `X-Api-Key`, cookies hay request body có dữ liệu khách hàng vào artifact CI công khai. Khi cần debug, lưu thông tin “header present” hoặc giá trị đã mask. Dùng token giả trong fixtures:

```java
assertThat(request.getRequestUrl().queryParameterNames())
        .doesNotContain(
                "password", "api_key", "access_token");
```

Test trên localhost không cần tài khoản provider thật. Truyền production API key vào mock server chỉ khiến dữ liệu nhạy cảm xuất hiện trong request journal mà không tạo thêm bằng chứng.

## 10. Query parameters: repeated key, absent key, pagination và sort

Các dạng sau có thể có ý nghĩa khác nhau với provider:

```text
GET /v1/orders
GET /v1/orders?tag
GET /v1/orders?tag=
GET /v1/orders?tag=new
GET /v1/orders?tag=new&tag=urgent
```

Provider có thể hiểu “không có tag” là không lọc, còn `tag=` là một giá trị rỗng không hợp lệ. Đừng dựa vào behavior của URI builder khi nhận `null` hay collection rỗng mà chưa định nghĩa policy.

### 10.1. Query key lặp

```java
HttpUrl url = request.getRequestUrl();

assertThat(url.queryParameterValues("tag"))
        .containsExactly("new", "urgent");
```

`queryParameter("tag")` chỉ trả một giá trị và không thể chứng minh cả hai tag được gửi. Nếu provider không quan tâm thứ tự, so đúng tập giá trị theo policy; nếu thứ tự quan trọng, giữ `containsExactly`.

### 10.2. Pagination

`page=0` và `page=1` có thể đều là trang đầu trong hai API khác nhau. Client phải diễn dịch đúng convention của provider. Một validation test có thể kiểm tra input âm bị từ chối **trước khi gọi HTTP**:

```java
assertThatThrownBy(() -> client.findOrders(
        "CUST-42", List.of(), -1, "trace-invalid"
)).isInstanceOf(IllegalArgumentException.class);

assertThat(server.getRequestCount()).isZero();
```

Đoạn trên phải chạy trong một test mới với server mới, để request count ban đầu bằng 0. Nếu API còn có `size`, `sort`, cursor hoặc offset, kiểm thử cả boundary và giới hạn tránh kéo quá nhiều dữ liệu từ provider.

### 10.3. Null/empty filter

Policy rõ ràng hơn default không được kiểm chứng:

```java
if (status != null) {
    uriBuilder.queryParam("status", "{status}");
    variables.put("status", status);
}
```

Nếu null nghĩa là **bỏ lọc**, query không có `status`. Nếu provider quy định `status=` nghĩa “mọi trạng thái”, cần gửi dạng ấy tường minh và assert request. Tương tự, khi tags rỗng trong adapter minh họa, không có `tag` nào được thêm.

### 10.4. Query value an toàn không thay được cấu trúc URL

Đừng cho input người dùng quyết định tên query key, tên host hoặc một fragment raw URL tùy ý. Các lựa chọn `sortBy`/`direction` nên được kiểm tra bằng allowlist. URI encoding giải quyết sự mơ hồ ký tự, **không thay thế authorization** hoặc các biện pháp phòng SSRF.

## 11. Request body: JSON đúng cú pháp chưa chắc đúng nghiệp vụ

Một HTTP body có thể parse được nhưng vẫn sai hợp đồng:

```json
{"amountMinor":1999,"currency":"USD"}
```

khác với:

```json
{"amountMinor":"19.99","currency":"USD"}
```

Body đầu có **integer minor units**, body sau chứa string decimal major units. Nếu provider đòi số nguyên, phải assert kiểu và giá trị, không chỉ field tồn tại. Với tiền, tránh dùng `double` tùy tiện nếu nghiệp vụ yêu cầu chính xác; dùng integer minor units hoặc `BigDecimal` cùng quy tắc scale/rounding.

| Thuộc tính | Lỗi thường gặp | Điều cần assert |
| --- | --- | --- |
| Tên field | `amountMinor` thay cho `amount_minor` | Tên wire field theo hợp đồng provider. |
| Number type | `"1999"` (string) thay cho `1999` (number) | `JsonNode.isIntegralNumber()` và giá trị. |
| Enum | `"paid"` thay cho `"PAID"` | Case/giá trị chính xác của wire enum. |
| Null/absent | `"note": null` thay cho không có `note` | `has` và `isNull` đúng chính sách. |
| Collection | Bỏ `itemCodes` thay cho `[]` | Field có mặt, kiểu array và số item. |
| Timestamp | Thời gian local thay vì ISO-8601 UTC | Timezone/format/precision. |
| Unicode | Chuỗi tiếng Việt bị hỏng | So giá trị Unicode sau deserialize. |
| Extra fields | Lộ `internalCost`, `password` | Negative assertions trên JSON body. |

### 11.1. Parse request body một lần rồi kiểm tra có chủ đích

```java
String rawBody = request.getBody().readUtf8();
JsonNode json = mapper.readTree(rawBody);

assertThat(json.path("amountMinor").isIntegralNumber())
        .isTrue();
assertThat(json.path("amountMinor").asLong())
        .isEqualTo(1999L);
assertThat(json.path("currency").asText())
        .isEqualTo("USD");
assertThat(json.has("internalCost")).isFalse();
```

`readUtf8()` có thể tiêu thụ buffer của `RecordedRequest`; không đọc lặp rồi ngạc nhiên khi lần thứ hai không còn body. Đối với JSON object, không nên bắt buộc whitespace hoặc thứ tự các key nếu provider không yêu cầu; đối với JSON array, thứ tự **có thể** là một phần hợp đồng. Với request signing trên raw body, test phải so byte/chữ ký/canonical JSON theo protocol, không chỉ cây JSON.

### 11.2. Validation trước HTTP và provider rejection là hai loại test

Nếu application cấm amount không dương, có thể từ chối ngay:

```java
if (request.amountMinor() <= 0) {
    throw new IllegalArgumentException(
            "amountMinor must be positive");
}
```

Test validation phải assert lỗi và **request count = 0**; một test khác có thể cho mock provider trả HTTP 400/422 để kiểm tra cách client xử lý rejection thực. Đừng thay hai trường hợp này bằng một test chỉ khẳng định service ném exception.

## 12. HTTP lỗi: request vẫn phải đúng khi provider không trả 2xx

`RestClient.retrieve()` trong cấu hình mặc định có thể ném `RestClientResponseException` cho 4xx/5xx; test nên kiểm tra cả request và chính sách xử lý response lỗi:

```java
@Test
void on503PreservesRequestAndSurfacesError()
        throws Exception {

    server.enqueue(new MockResponse()
            .setResponseCode(503)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"code\":\"UPSTREAM_UNAVAILABLE\"}"));

    assertThatThrownBy(() -> client.findOrders(
            "CUST-42", List.of("new"), 0, "trace-error-001"
    ))
            .isInstanceOf(RestClientResponseException.class)
            .satisfies(error -> {
                RestClientResponseException exception =
                        (RestClientResponseException) error;
                assertThat(exception.getStatusCode().value())
                        .isEqualTo(503);
            });

    RecordedRequest request =
            server.takeRequest(3, TimeUnit.SECONDS);
    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("GET");
    assertThat(request.getRequestUrl().encodedPath())
            .isEqualTo("/v1/orders");
    assertThat(request.getHeader("X-Correlation-Id"))
            .isEqualTo("trace-error-001");

    // Client ví dụ không cấu hình retry tự động.
    assertThat(server.getRequestCount()).isEqualTo(1);
}
```

Test chứng minh request được phát đúng và response 503 không bị biến thành success giả. Nó **không chứng minh retry, circuit breaker hoặc fallback**, vì adapter ví dụ chưa có các policy đó.

### 12.1. Ma trận status và transport error

| Lỗi | Điều cần test | Lưu ý |
| --- | --- | --- |
| `400 Bad Request` | Provider reject request; client giữ error context theo policy | Không retry vô điều kiện validation cố định. |
| `401 Unauthorized` | Authentication failure/refresh policy | Không log raw token. |
| `403 Forbidden` | Quyền/scope theo provider | Không tự coi lỗi quyền là transient. |
| `404 Not Found` | Trả not-found domain hay lỗi route theo contract | Resource 404 khác path sai 404. |
| `409 Conflict` | Idempotency/business conflict mapping | Không tạo key mới khi retry cùng operation. |
| `422 Unprocessable Entity` | Body đúng syntax nhưng sai business rule | Kiểm tra code/field mapping. |
| `429 Too Many Requests` | Backoff/`Retry-After` nếu policy cho phép | Không sleep cố định trong mọi test. |
| `500`/`503` | Transient error, retry có giới hạn nếu an toàn | Retry POST cần thiết kế idempotency. |
| Connection refused/reset | Không có HTTP response status | Phân biệt network error với 503. |
| Read timeout | Outcome provider có thể không xác định | Cần reconciliation/idempotency khi tạo tài nguyên. |

**Timeout của test không phải timeout của client.** `server.takeRequest(3, TimeUnit.SECONDS)` chỉ giới hạn thời gian JUnit chờ request xuất hiện; nó không tự cài connect/read timeout vào RestClient. Cần đặt deadline trong request factory/transport client theo chính sách triển khai. Tương tự, `StepVerifier.verify(5s)` giới hạn bài test reactive, không tự thay mọi network timeout.

## 13. Spring TestContext: dynamic base URL trước khi tạo bean

Các ví dụ trước tự tạo `PartnerOrdersClient` bằng constructor. Trong ứng dụng Spring Boot, client thường được tạo như bean và nhận URL/API key từ configuration:

```java
import java.net.URI;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerHttpClientConfiguration {

    @Bean
    PartnerOrdersClient partnerOrdersClient(
            RestClient.Builder builder,
            Environment environment) {

        URI baseUrl = URI.create(
                environment.getRequiredProperty("partner.base-url")
        );
        String apiKey = environment.getRequiredProperty(
                "partner.api-key"
        );
        return new PartnerOrdersClient(
                builder, baseUrl, apiKey
        );
    }
}
```

Ví dụ dùng `Environment` để đọc property hiệu lực lúc tạo bean. Trong production, base URL lấy từ cấu hình đáng tin và key lấy từ secret manager. Trong test, ta cấp URL động của mock server và key **giả**, không thay HTTP adapter bằng Mockito.

### 13.1. Dùng `@DynamicPropertySource` với MockWebServer

```java
import java.io.IOException;
import java.util.List;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class PartnerClientSpringWiringIT {

    private static final MockWebServer server =
            new MockWebServer();

    @BeforeAll
    static void start() throws IOException {
        server.start();
    }

    @AfterAll
    static void stop() throws IOException {
        server.shutdown();
    }

    @DynamicPropertySource
    static void partnerProperties(DynamicPropertyRegistry registry) {
        registry.add(
                "partner.base-url",
                () -> server.url("/").toString()
        );
        registry.add("partner.api-key", () -> "fake-it-key");
    }

    @Autowired PartnerOrdersClient client;

    @Test
    void clientBeanCallsConfiguredStubEndpoint()
            throws Exception {

        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"ids\":[]}"));

        PartnerOrdersPage result = client.findOrders(
                "CUSTOMER-1", List.of(), 0, "trace-spring"
        );
        assertThat(result.ids()).isEmpty();

        var request = server.takeRequest(3, TimeUnit.SECONDS);
        assertThat(request).isNotNull();
        assertThat(request.getRequestUrl().port())
                .isEqualTo(server.getPort());
        assertThat(request.getHeader("X-Api-Key"))
                .isEqualTo("fake-it-key");
    }
}
```

**Giả định:** có Spring Boot application được phát hiện, `PartnerHttpClientConfiguration` được scan/import, và những dependency mà application context cần được cấp đầy đủ. Nếu ứng dụng bắt buộc PostgreSQL/Kafka ngay lúc start, `@SpringBootTest` có thể cần Testcontainers/stub bổ sung; không nên mock chính client adapter để làm context xanh.

Đảm bảo `server.start()` xảy ra trước khi Spring giải quyết `partner.base-url` để tạo bean. Với JUnit Jupiter lifecycle mặc định, `@BeforeAll` có thể chuẩn bị server trước context được tạo cho test method. Nếu thay lifecycle hoặc dùng test framework khác, xác minh thứ tự thật, không suy đoán.

### 13.2. Cẩn thận với Spring TestContext cache

Spring cache ApplicationContext để tăng tốc suite. Nếu class A và B có metadata context tương tự nhưng tạo mock server cổng khác nhau, bean client đã cache có thể giữ URL của server A **đã shutdown**. `@DirtiesContext(AFTER_CLASS)` trong ví dụ tránh tái sử dụng context sau class; dùng nó có chủ đích vì context recreation tốn thời gian. Một lựa chọn khác là server dùng chung theo lifecycle ổn định hoặc tạo context key phù hợp cho từng cấu hình.

### 13.3. Client wiring và full use-case flow là hai bằng chứng

Test trực tiếp constructor chứng minh adapter lắp request; test `@SpringBootTest` chứng minh Spring tạo/inject bean đúng property. Một test rộng hơn có thể gọi API/service, ghi PostgreSQL thật rồi gọi partner client tới mock server và assert trạng thái/outbox. **Chỉ đưa Testcontainers vào khi phép thử cần DB/broker thật**, không dùng Docker cho mọi phép kiểm tra query encoding.

## 14. WebClient/reactive: không subscribe thì có thể chưa có HTTP request

Spring `WebClient` thường trả `Mono<T>`/`Flux<T>` theo mô hình lazy. Việc có một publisher object không tự chứng minh request được gửi.

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactivePartnerOrdersClient {

    private final WebClient client;

    public ReactivePartnerOrdersClient(String baseUrl) {
        this.client = WebClient.builder()
                .baseUrl(baseUrl)
                .build();
    }

    public Mono<PartnerOrdersPage> findOrders(String customerId) {
        return client.get()
                .uri(builder -> builder
                        .path("/v1/orders")
                        .queryParam("customer", "{customer}")
                        .build(customerId))
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(PartnerOrdersPage.class);
    }
}
```

Test với MockWebServer:

```java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"ids\":[]}"));

var reactive = new ReactivePartnerOrdersClient(
        server.url("/").toString()
);

reactor.test.StepVerifier
        .create(reactive.findOrders("CUST-42"))
        .assertNext(page ->
                assertThat(page.ids()).isEmpty())
        .expectComplete()
        .verify(java.time.Duration.ofSeconds(5));

RecordedRequest request =
        server.takeRequest(3, TimeUnit.SECONDS);
assertThat(request).isNotNull();
assertThat(request.getMethod()).isEqualTo("GET");
assertThat(request.getRequestUrl().queryParameter("customer"))
        .isEqualTo("CUST-42");
```

Ví dụ giả định project có Spring WebFlux, reactor-test và mock server đã start trong test. `StepVerifier` subscribe và đặt deadline. Không dùng `Thread.sleep` để ước lượng lúc request được phát. Khi pipeline có `retry` hoặc nhiều subscription, **một lần tạo publisher có thể dẫn đến nhiều HTTP requests**: phải assert request count và các attempts theo contract.

## 15. WireMock: dùng request matching để bảo vệ contract

Nếu dự án đã dùng WireMock, có thể viết matcher thay vì đọc `RecordedRequest` trực tiếp:

```java
wireMockServer.stubFor(
        get(urlPathEqualTo("/v1/orders"))
                .withQueryParam(
                        "customer", equalTo("CUST-42"))
                .withQueryParam("page", equalTo("0"))
                .withHeader(
                        "X-Correlation-Id",
                        equalTo("trace-wiremock"))
                .willReturn(
                        aResponse()
                                .withStatus(200)
                                .withHeader(
                                        "Content-Type",
                                        "application/json")
                                .withBody("{\"ids\":[]}"))
);

// Gọi client thật trỏ tới wireMockServer.baseUrl().

wireMockServer.verify(
        1,
        getRequestedFor(urlPathEqualTo("/v1/orders"))
                .withQueryParam(
                        "customer", equalTo("CUST-42"))
                .withHeader(
                        "X-Correlation-Id",
                        equalTo("trace-wiremock"))
);
```

Snippet giả định đã tạo `WireMockServer` tại dynamic port và import static DSL theo phiên bản WireMock được cài. Với body JSON, có thể dùng `equalToJson`/`matchingJsonPath` theo API version. Đừng tạo catch-all stub trả 200 cho mọi method/path rồi coi test xanh; cần verify rõ các thành phần thuộc hợp đồng, số requests và negative cases.

## 16. Retry, timeout và tính không chắc chắn của provider

```mermaid
sequenceDiagram
    participant S as Order service
    participant C as HTTP client
    participant P as Partner
    S->>C: createOrder()
    C->>P: POST + Idempotency-Key K42
    P->>P: Tạo order thành công
    Note over C,P: Response bị mất / read timeout
    C-->>S: Không biết outcome
    S->>C: Retry theo policy
    C->>P: POST + cùng K42
    P-->>C: Kết quả operation cũ nếu có idempotency support
```

**HTTP timeout không có nghĩa provider chưa xử lý request.** Nếu request tạo tài nguyên, retry với key mới có thể tạo trùng. Bộ test retry phải ghi lại từng request và khẳng định body/path/method/key ổn định, nhưng việc provider thực sự chống trùng vẫn cần contract/sandbox verification.

Một test retry (sau khi client có retry policy) nên mô tả:

```text
Given: Stub attempt 1 -> 503, attempt 2 -> 201.
When:  createOrder(order42, idempotencyKey=K42) một lần.
Then:  exactly 2 POST /v1/orders;
       both have Idempotency-Key = K42;
       both have equivalent request body;
       client returns result of HTTP 201.
```

Đây là **đặc tả test cần triển khai**, không phải hành vi của adapter không có retry ở mục 5. Test policy số attempts, backoff và no-retry error riêng, tránh ngủ nhiều giây trong functional CI khi có thể kiểm bằng scheduler/clock test.

## 17. Provider contract/sandbox không thể được thay bằng mock server

Mock server kiểm tra cách client tạo request, nhưng stub do team tự viết có thể lỗi thời. Nếu provider đổi field `orderId` thành `externalOrderId` mà stub vẫn trả JSON cũ, test tiếp tục xanh dù integration thực đã sai.

Các lớp bằng chứng bổ sung:

1. **Schema/OpenAPI validation** với artifact phiên bản có quản lý.
2. **Consumer-driven contract** được provider verification khi hai bên hỗ trợ quy trình.
3. **Sandbox smoke test** với account/test data an toàn và rate limit được tôn trọng.
4. **Monitoring sau triển khai** cho tỷ lệ 4xx/5xx, timeout, API version drift và client errors.

Không chạy mọi case với sandbox thật ở mọi pull request nếu sandbox không ổn định, dùng chung data hoặc cần credentials đặc biệt. Test nhanh trên mock HTTP server bảo vệ request formation; contract verification và sandbox kiểm tra tính tương thích provider theo lịch/gate phù hợp rủi ro.

## 18. Cô lập fixture và giữ CI không flaky

| Rủi ro | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Port hardcoded | CI song song trùng cổng | Mock server dynamic port. |
| Response queue chia sẻ | Test lấy response sai | Server mới mỗi test hoặc reset rõ. |
| HTTP bean khởi tạo trước server | Client giữ URL sai | Start server trước dynamic properties/bean initialization. |
| Context cache dùng server cũ | Connection refused tới port đã dừng | Quản lý lifecycle/`@DirtiesContext` hợp lý. |
| Async request chờ bằng sleep | Flaky theo scheduling | Await/StepVerifier/takeRequest với deadline. |
| Không assert request count | Duplicate send bị bỏ qua | `getRequestCount`/journal verification. |
| Stub match quá rộng | Method/path/header sai vẫn nhận 200 | Matcher chặt và negative assertions. |
| Request song song | Arrival order không xác định | Correlation ID riêng, so tập requests. |
| Fixture chỉ dùng ASCII đơn giản | Bỏ sót encoding bug | Dấu cách, `&`, `+`, `%`, Unicode. |
| In raw request logs | Rò rỉ token/PII | Fake credentials và redaction. |

Không test thứ tự A rồi B nếu nghiệp vụ chỉ yêu cầu hai requests xuất hiện, vì concurrency làm arrival order biến động. Thu đúng số request trong timeout rồi nhóm theo path/correlation ID để assert. Chỉ test ordering khi contract thật sự quy định.

Khi một use case còn lưu PostgreSQL hoặc đẩy Kafka, cần assertion ở **chính ranh giới đó** với Testcontainers/fixture phù hợp; mock HTTP server không tự chứng minh DB commit hoặc message broker đã nhận. Ngược lại, không khởi động Docker chỉ để kiểm tra header.

### 18.1. Bằng chứng cần giữ nếu CI thất bại

```text
Test:          PartnerOrdersClientIT.sendsCorrectGetUrlQueryAndHeaders
Client:        Real RestClient adapter
Stub server:   MockWebServer localhost:<dynamic-port>
Expected:      GET /v1/orders, customer/tag/page, headers
Observed:      Decoded query value khác kỳ vọng
Request count: 1
Fixture:       HTTP 200 + JSON body
Environment:   Java/Spring/OkHttp versions, CI run/commit
```

Đây là mẫu log, không phải một CI run thực. Chỉ lưu request metadata đủ để phân loại lỗi; che Authorization/API key, cookie, payload nhạy cảm và không xuất toàn bộ production URL chứa secret.

## 19. Ma trận lỗi và điểm điều tra

| Triệu chứng | Khả năng | Bằng chứng |
| --- | --- | --- |
| Stub không có request | Client chưa gọi/chưa subscribe hoặc URL sai | Client exception, lifecycle, request count. |
| POST thay vì GET | Operation/method mapping sai | `getMethod()`. |
| Path thiếu `/v1` | Base URL prefix/path ghép sai | `encodedPath()`, config properties. |
| Customer chứa `&` bị tách query | Ghép query raw | `queryParameterNames()`, decoded value. |
| `a+b` thành `a b` | Encoding không đúng | Encoded query + decoded value. |
| Chỉ có một `tag` | Query repeated params bị ghi đè | `queryParameterValues()`. |
| Auth thiếu hoặc lặp | Default header/interceptor lỗi | `getHeaders().values()`. |
| Provider trả 415 | Sai Content-Type | Header và body thực đã capture. |
| JSON sai field/kiểu | Jackson config/DTO sai | `JsonNode` hoặc schema validator. |
| HTTP 200 nhưng DTO parse sai | Response DTO/converter sai | Stub response và exception. |
| Hai POST dùng key khác nhau | Key mới mỗi attempt | Capture all attempts. |
| Local xanh, sandbox 422 | Stub và provider contract lệch | Provider schema/contract validation. |
| CI fail khi chạy nhiều test | Shared server/context cache | Dynamic port, lifecycle, isolation. |
| Request đi ra production | Property override sai | Test assert port mock server, egress policy. |

## 20. Anti-pattern cần tránh

1. Mock chính outbound adapter rồi tuyên bố đã test wire URL/header/body.
2. Chỉ assert response 200 của một catch-all stub.
3. Ghép query string với input chưa encode hoặc double encode bằng hai thư viện.
4. So raw URL khi thứ tự query không thuộc contract, nhưng lại không kiểm tra decoded values.
5. Chỉ kiểm tra header có mặt mà không kiểm tra giá trị, format hoặc số bản sao.
6. Nhầm `Accept` và `Content-Type`.
7. So JSON string theo whitespace/object field order mà bỏ qua field types và đơn vị tiền.
8. Dùng API key thật trong fixture/log của mock server.
9. Retry POST bằng idempotency key mới và coi timeout là provider chưa xử lý.
10. Hardcode cổng, dùng chung response queue hoặc chờ async bằng `Thread.sleep`.
11. Tắt TLS certificate validation production chỉ để test localhost.
12. Coi mock HTTP test là provider end-to-end verification.
13. Bỏ qua request count khiến client gửi trùng nhưng test vẫn xanh.
14. Không phát hiện job CI đã chạy 0 outbound integration tests.

## 21. Bài tập tình huống

### Tình huống A — Query chứa ký tự đặc biệt

Adapter nối `"/v1/orders?customer=" + customerCode` với `customerCode = "A&B"`, provider nhận thừa query key. **Sửa:** URI builder và template variables. **Test:** decoded customer bằng `A&B` và query key set đúng.

### Tình huống B — POST thiếu Content-Type

Body có JSON đúng nhưng server trả 415. Adapter chỉ gửi `Accept: application/json`. **Sửa:** `contentType(APPLICATION_JSON)` cho request có body. **Test:** assert cả hai headers và body thực.

### Tình huống C — Hai tag bị mất một

Contract cần `tag=new&tag=urgent`. Test chỉ gọi `queryParameter("tag")`. **Sửa test:** `queryParameterValues("tag")` so cả hai values và cardinality.

### Tình huống D — Body đúng JSON nhưng sai đơn vị tiền

Adapter gửi `"amountMinor":"19.99"`. **Sửa:** DTO/wire mapping dùng long minor units theo contract, parse body với `JsonNode`, assert number type và giá trị 1999.

### Tình huống E — Retry tạo duplicate

POST đầu thành công phía provider nhưng response timeout; retry dùng key khác. **Sửa:** quản lý idempotency key theo business operation, test hai attempts cùng key/body. Phải xác nhận provider thật có hỗ trợ idempotency bằng contract riêng.

### Tình huống F — Spring context dùng URL production

MockWebServer đã start nhưng client bean được tạo trước khi property test có hiệu lực. **Sửa:** dynamic URL phải vào Spring environment trước bean initialization; xử lý context caching. **Test:** request xuất hiện tại stub và port bằng server.getPort().

### Tình huống G — WebClient chưa gửi request

Test mới lấy `Mono` nhưng chưa subscribe, request count bằng 0. **Sửa:** `StepVerifier.create(publisher)...verify(timeout)` rồi assert recorded request.

### Bài tập tổng hợp

Thiết kế bộ test thực hành với Partner Orders API:

1. **GET:** customer có khoảng trắng/`&`/Unicode, hai tag và page 0; assert URL/method/query/Accept/API key/correlation ID.
2. **POST:** amount minor units, currency, item list; assert Content-Type, headers/idempotency, parsed JSON fields/types và không có secret field.
3. **Validation:** page âm hoặc amount không hợp lệ bị chặn trước transport, request count 0.
4. **Error:** stub trả 422 và 503, kiểm tra mapping lỗi và request không bị thay đổi.
5. **Retry:** sau khi thêm policy, queue 503 rồi 201; assert số attempts và stable key/body.
6. **Spring wiring:** tạo bean client thật, inject URL động và xác minh port mock server.
7. **Bổ sung provider:** thiết kế một contract verification và một sandbox smoke case để kiểm tra điều mock server chưa thể chứng minh.

Với mỗi case, ghi rõ **Given – When – Then**, fixture, phụ thuộc thật/giả, deadline, số requests, bằng chứng và giới hạn kết luận. Không chạy tất cả case trên cùng queue/server không được cô lập.

## 22. Checklist trước khi đưa HTTP client integration test vào CI

- [ ] Client adapter là **bean/code thật**; chỉ thay provider theo phạm vi test.
- [ ] URL host/port/path/version đúng với mock server động và hợp đồng endpoint.
- [ ] HTTP method chính xác cho từng operation.
- [ ] Path variable, query encoding, repeated key, null/empty và pagination được kiểm chứng.
- [ ] `Accept` và `Content-Type` phân biệt rõ, cùng media type theo contract.
- [ ] Authentication/correlation/idempotency headers có đúng giá trị và cardinality.
- [ ] Secret không xuất hiện trong URL/query/log; fixture chỉ dùng credential giả.
- [ ] Request JSON được assert tên field, kiểu, giá trị, đơn vị và điều không được gửi.
- [ ] Có test success và các lỗi 4xx/5xx quan trọng theo policy.
- [ ] Nếu retry, đã kiểm tra số attempts, stable idempotency key và request body.
- [ ] Nếu dùng WebClient, publisher thực sự được subscribe và có deadline hữu hạn.
- [ ] Mock server có cổng động, lifecycle và fixture/request journal độc lập.
- [ ] Spring TestContext nhận dynamic URL trước khi tạo client bean; cache không giữ port stale.
- [ ] Không nhầm mock-server test thành provider contract/sandbox verification.
- [ ] Khi cần PostgreSQL/Kafka, có Testcontainers và assertions ở đúng ranh giới DB/broker.
- [ ] CI có báo cáo số test thực thi, logs hữu ích đã redaction và không dùng sleep cố định.
- [ ] Test chạy độc lập hoặc trong suite đều cho kết quả tương đương khi môi trường giống nhau.

## Kết luận

Kiểm thử tích hợp outbound HTTP không dừng ở việc một service gọi đúng method Java. Cần quan sát **HTTP request đã thực sự phát ra**: URL, HTTP method, headers, query parameters và request body. Giữ `RestClient` hoặc `WebClient`, JSON converter và transport thật rồi thay provider bằng MockWebServer/WireMock cho phép JUnit kiểm chứng chính xác những thành phần ấy với môi trường xác định. Bài test cần bao gồm dữ liệu không được gửi, error handling, số lần gọi và idempotency khi retry. Kết hợp Spring TestContext dynamic properties, cô lập fixture, bảo mật secrets, provider contract/sandbox checks và Testcontainers khi cần database/messaging sẽ cho bằng chứng đáng tin cậy trong CI mà không đánh đồng mock server với hoạt động của toàn bộ hệ thống production.
