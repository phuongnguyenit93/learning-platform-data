# Nhận MockServer và cấu hình URL động cho client thật

Khi viết **Pact consumer test** cho ứng dụng Java/Spring, điều quan trọng không chỉ là tạo được một Pact file. Bài kiểm thử phải chạy **mã HTTP client thực sự của consumer**, gửi request tới **Pact MockServer** và kiểm tra cách consumer xử lý response. Nếu client vẫn gọi URL production hoặc một server khác, test có thể trông “xanh” nhưng không xác minh đúng tương tác. Nếu test thay cả client bằng Mockito mock, nó cũng không chứng minh method, path, query hay header HTTP được tạo đúng.

Bài học thuộc chương **Pact consumer** trong mô-đun kiểm thử hợp đồng Java/Spring sử dụng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là cách nhận đối tượng `MockServer` trong JUnit 5, lấy địa chỉ động bằng `getUrl()`, tiêm địa chỉ đó vào **client thật** qua constructor hoặc cấu hình ứng dụng, và tổ chức test không phụ thuộc một cổng cố định. Cuối bài là các lỗi thường gặp, cách phối hợp với provider verification và quy trình CI/CD.

## 1. Mô hình thực thi: client thật, provider giả lập

Giả sử ứng dụng `checkout-web` gọi `order-service` để đọc trạng thái đơn hàng:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

Response consumer cần hiểu:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

Trong **consumer contract test**, sơ đồ thực thi là:

```mermaid
sequenceDiagram
    participant J as JUnit 5 + Pact extension
    participant C as OrderClient thật
    participant M as Pact MockServer
    J->>M: Khởi tạo từ interaction đã khai báo
    M-->>J: MockServer và URL động
    J->>C: Tạo client với mockServer.getUrl()
    C->>M: GET /orders/ORD-42
    M-->>C: 200 + JSON mẫu
    C-->>J: OrderView đã giải mã
    J->>J: Assert hành vi client
    J->>M: Kết thúc test, Pact kiểm tra request
```

Điểm then chốt:

- `OrderClient` là **mã production thật** dùng để tạo request và giải mã response.
- `MockServer` là HTTP server được Pact dựng cho tương tác kiểm thử; nó **không phải provider thật**.
- `MockServer.getUrl()` trả về base URL đang lắng nghe thực tế, gồm scheme, host và port do Pact chọn.
- Pact đối chiếu request của client với interaction đã khai báo; test dùng JUnit assertion để kiểm tra giá trị mà client trả về.
- Sau đó **provider verification** là bước riêng, dùng Pact đã tạo để kiểm tra ứng dụng `order-service` thực tế.

Một consumer test được thiết kế tốt chứng minh hai mặt: mã client gửi đúng request, và mã client xử lý được response mẫu đã mô tả.

## 2. Vì sao URL phải được cấp động?

Port của Pact mock server thường được chọn **ngẫu nhiên trong các port còn trống**, giúp chạy test song song hoặc tránh xung đột với những ứng dụng đã dùng `8080`. Không nên giả định mock server sẽ luôn nghe ở `http://localhost:8080` hay `http://localhost:1234`.

So sánh:

| Cách cấu hình | Kết quả |
|---|---|
| `new OrderClient("http://localhost:8080")` | Có thể gọi nhầm ứng dụng local hoặc thất bại nếu port trống |
| `new OrderClient(System.getenv("ORDER_SERVICE_URL"))` | Dễ gọi nhầm provider thật trong CI nếu không ghi đè |
| `new OrderClient(mockServer.getUrl())` | Gọi đúng Pact mock server của chính interaction đang test |
| `new OrderClient("http://localhost:" + mockServer.getPort())` | Có thể hoạt động trong cấu hình đơn giản, nhưng tự suy host/scheme không cần thiết |
| Đặt port mock cố định và khởi động thủ công | Dễ xung đột khi chạy đồng thời, khó quản lý vòng đời |

**Ưu tiên `mockServer.getUrl()` hơn tự nối host và port**. Phương thức này trả về URL mà mock server thực sự dùng; test không cần quan tâm port được cấp là bao nhiêu.

Một URL ví dụ là `http://localhost:51427`. Con số `51427` **chỉ là minh họa**, không được sao chép thành hằng số. Lần chạy kế tiếp có thể nhận port khác.

## 3. Chuẩn bị dependency và JUnit 5 extension

Ví dụ sử dụng Pact JVM dành cho consumer với JUnit 5:

- Maven: artifact `au.com.dius.pact.consumer:junit5` trong scope `test`.
- Gradle: cùng artifact với cấu hình `testImplementation`.
- JUnit Jupiter và test runner phải chạy trên **JUnit Platform**.
- Để dùng `RestClient`, ứng dụng cần Spring Framework Web bản có hỗ trợ `RestClient` (Spring Framework 6.1 trở lên; các ví dụ thường gặp trong Spring Boot 3.2 trở lên).

Ví dụ Maven (mảnh trích từ `pom.xml`, dùng version do dự án quản lý):

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version>REPLACE_WITH_COMPATIBLE_PACT_VERSION</version>
    <scope>test</scope>
</dependency>
```

Ví dụ Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation(
        "au.com.dius.pact.consumer:junit5:REPLACE_WITH_COMPATIBLE_PACT_VERSION"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

Giá trị `REPLACE_WITH_COMPATIBLE_PACT_VERSION` là chỗ thay thế, **không phải phiên bản thật để tải về**. Phiên bản cụ thể cần tương thích với Java, JUnit và Spring của dự án. Nếu dự án đã dùng Spring Boot test starter và BOM, tránh khai báo các phiên bản JUnit trái với cơ chế quản lý dependency đó.

## 4. Thiết kế HTTP client production có thể đổi base URL

Cách dễ kiểm thử nhất là để URL của provider là **một dependency cấu hình**. Client không tự quyết định sử dụng URL production; nơi khởi tạo client quyết định địa chỉ đích.

Ví dụ Java sử dụng `RestClient` của Spring:

```java
package example.checkout;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class OrderClient {

    private final RestClient http;

    public OrderClient(RestClient.Builder builder, String baseUrl) {
        this.http = builder
            .baseUrl(baseUrl)
            .build();
    }

    public OrderView findOrder(String orderId) {
        return http.get()
            .uri("/orders/{id}", orderId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(OrderView.class);
    }

    public record OrderView(
        String id,
        String status,
        long totalAmount
    ) {}
}
```

Đây là **mã client cần kiểm thử**, không phải một HTTP client giả. Nó thực hiện đủ các thao tác có ý nghĩa:

1. Thay biến `{id}` trong URI bằng mã đơn hàng.
2. Gửi request `GET`.
3. Đặt header `Accept: application/json`.
4. Nhận response và giải mã JSON thành `OrderView`.
5. Trả đối tượng cho phần nghiệp vụ consumer.

Với ví dụ này, contract test sẽ sử dụng đúng lớp `OrderClient` và chỉ thay **`baseUrl`**. Không thay `OrderClient` bằng Mockito mock, vì làm vậy bỏ qua chính logic HTTP cần xác minh.

### Tách cấu hình production khỏi logic client

Trong ứng dụng Spring Boot, có thể tạo bean từ property:

```java
@Configuration
class OrderClientConfiguration {

    @Bean
    OrderClient orderClient(
        RestClient.Builder builder,
        Environment environment
    ) {
        String baseUrl = environment.getRequiredProperty(
            "clients.order.base-url"
        );

        return new OrderClient(builder, baseUrl);
    }
}
```

Cấu hình ứng dụng có thể chứa:

```yaml
clients:
  order:
    base-url: https://orders.internal.example
```

Địa chỉ này dành cho môi trường ứng dụng; **consumer Pact test không được âm thầm dùng nó**. Trong test, ta tạo instance `OrderClient` với URL do `MockServer` trả về.

Thiết kế này áp dụng tương tự cho `WebClient`, Java `HttpClient`, Feign hoặc các HTTP client khác: **tách “cách gọi API” khỏi “gọi ở đâu”**.

## 5. Khai báo Pact interaction bằng JUnit 5

Giờ định nghĩa yêu cầu consumer phụ thuộc. Pact DSL tạo mock response đồng thời xác định những request mà mock server chấp nhận.

Ví dụ đầy đủ về phần Pact test với cùng `OrderClient` ở trên:

```java
package example.checkout;

import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.web.client.RestClient;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class OrderClientPactTest {

    @Pact(consumer = "checkout-web", provider = "order-service")
    RequestResponsePact paidOrder(PactDslWithProvider builder) {
        PactDslJsonBody responseBody = new PactDslJsonBody()
            .stringValue("id", "ORD-42")
            .stringValue("status", "PAID")
            .integerType("totalAmount", 125000L);

        return builder
            .given("order ORD-42 is paid")
            .uponReceiving("checkout fetches a paid order")
            .path("/orders/ORD-42")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(responseBody)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void callsProviderApiThroughRealClient(MockServer mockServer) {
        String dynamicBaseUrl = mockServer.getUrl();

        OrderClient client = new OrderClient(
            RestClient.builder(),
            dynamicBaseUrl
        );

        OrderClient.OrderView order = client.findOrder("ORD-42");

        assertEquals("ORD-42", order.id());
        assertEquals("PAID", order.status());
        assertEquals(125000L, order.totalAmount());
    }
}
```

### Đọc đúng các annotation

| Thành phần | Ý nghĩa |
|---|---|
| `@ExtendWith(PactConsumerTestExt.class)` | Kích hoạt extension của Pact cho JUnit 5 |
| `@Pact(consumer = ..., provider = ...)` | Định nghĩa interaction giữa hai pacticipant |
| `@PactTestFor(providerName = ...)` | Chỉ định provider áp dụng cho test |
| `@PactTestFor(pactMethod = "paidOrder")` | Chọn phương thức tạo interaction cho bài `@Test` |
| Tham số `MockServer mockServer` | Được Pact extension cấp cho test method |
| `mockServer.getUrl()` | Trả base URL thực đang dùng của Pact mock server |
| `new OrderClient(..., dynamicBaseUrl)` | Giữ nguyên client thật, chỉ đổi địa chỉ provider |

Tên `pactMethod` phải trùng tên phương thức `@Pact`. Tên provider trong `@Pact` và `@PactTestFor` cần nhất quán. Phần `given(...)` mô tả provider state dùng cho provider verification; khi consumer test chạy với mock provider, Pact **không gọi cơ sở dữ liệu thật của provider** để thiết lập state.

### Thứ tự quan trọng trong quá trình chạy

Khi JUnit thực thi test:

1. Pact extension tìm và xây dựng interaction `paidOrder`.
2. Extension khởi động mock HTTP server và đưa `MockServer` vào test method.
3. Test lấy `getUrl()` **sau khi** mock server đã được tạo.
4. Test tạo `OrderClient` thật bằng URL đó.
5. `findOrder` gửi `GET /orders/ORD-42` đến mock server.
6. Mock server trả JSON mẫu khi request phù hợp.
7. Consumer test kiểm tra giá trị sau khi được client giải mã; extension xác minh interaction theo cơ chế của Pact.

Nếu URL chưa được tiêm trước khi tạo HTTP client, client có thể đã giữ một địa chỉ cũ. Nhiều HTTP client lưu base URL khi builder tạo instance, nên **đổi property sau khi client đã được tạo không tự cập nhật instance đó**.

## 6. Tại sao phải giữ mã client thật trong test?

Xét một test không đúng mục đích:

```java
@Test
void notAConsumerContractTest() {
    OrderClient fakeClient = Mockito.mock(OrderClient.class);

    Mockito.when(fakeClient.findOrder("ORD-42"))
        .thenReturn(new OrderClient.OrderView(
            "ORD-42", "PAID", 125000L
        ));

    assertEquals("PAID", fakeClient.findOrder("ORD-42").status());
}
```

Test này chỉ chứng minh Mockito trả đúng giá trị đã stub; **không có HTTP request nào được gửi**. Nó không biết client có gọi sai method, thiếu header hoặc ghép sai URL hay không.

Trong consumer contract test đúng nghĩa, điều cần được thực thi là phần production chịu trách nhiệm tạo HTTP request và xử lý HTTP response. Có thể mock các dependency **ngoài phạm vi** tương tác đang test (ví dụ đồng hồ hoặc nguồn token) nếu việc đó không che giấu hành vi HTTP cần kiểm tra, nhưng **không mock chính HTTP adapter** cần xác minh.

### Hai tầng assertion bổ sung nhau

**Pact mock server** kiểm tra tương tác HTTP mà client gửi có phù hợp với contract hay không. Ví dụ, nếu client đổi thành `POST` hoặc gọi `/order/ORD-42`, mock server có thể báo request không khớp.

**JUnit assertion** kiểm tra cách client xử lý response mẫu. Nếu DTO đổi nhầm `totalAmount` sang trường khác và kết quả là 0, assertion `125000L` sẽ phát hiện.

Cả hai tầng cần thiết. Chỉ kiểm tra status mà bỏ qua cách ánh xạ dữ liệu có thể bỏ lọt lỗi consumer; chỉ assert DTO tạo thủ công mà không thực sự gọi mock server sẽ bỏ qua giao diện HTTP.

## 7. Sử dụng URL của MockServer đúng cách

`mockServer.getUrl()` thường trả một địa chỉ gốc như:

```text
http://localhost:51427
```

Một client có base URL này và gọi `/orders/ORD-42` sẽ gửi đến mock server. Không đưa URL đầy đủ của endpoint vào constructor nếu client đã tự gắn path:

```java
// Đúng: URL gốc do MockServer cung cấp.
new OrderClient(RestClient.builder(), mockServer.getUrl());

// Dễ sai: client sau đó còn thêm "/orders/{id}".
new OrderClient(
    RestClient.builder(),
    mockServer.getUrl() + "/orders/ORD-42"
);
```

Các điểm cần chú ý:

- **Scheme:** `getUrl()` đã chứa `http://` hoặc scheme do mock server hỗ trợ; đừng tự thêm tiền tố.
- **Host và port:** đừng giả định port; nếu không có lý do đặc biệt, đừng tự xây lại URL từ `getPort()`.
- **Base path:** nếu ứng dụng gọi `/api/orders/{id}`, hợp đồng phải mô tả đúng path đó. Test không nên tự thêm rồi loại prefix một cách tùy tiện.
- **Trailing slash:** cách nối base URL và relative URI khác nhau giữa client. Dùng API URI template của thư viện để tránh `//` hoặc mất path.
- **Query:** `?page=0`, `?sort=createdAt,desc` và URL encoding là phần request cần quan sát, không phải chỉ kiểm tra body.
- **Header:** `Accept`, `Content-Type` và header xác thực nếu liên quan đến API cũng thuộc hợp đồng.

Nếu hợp đồng chứa `GET /orders/ORD-42` nhưng mã client gọi `GET /orders/ORD-42/`, đó là hai path có thể được server/router xử lý khác nhau. Pact cần phản ánh yêu cầu mà consumer và provider thực sự thỏa thuận.

## 8. Khi client là Spring bean, cấu hình URL động thế nào?

Trong ứng dụng production, `OrderClient` thường được tạo bởi Spring container và nhận base URL từ configuration property. Trong consumer test, có hai chiến lược chính:

**Chiến lược A — Khởi tạo client thật trực tiếp bằng URL động (ưu tiên cho contract test tập trung):**

```java
@Test
@PactTestFor(pactMethod = "paidOrder")
void pactWithRealHttpAdapter(MockServer mockServer) {
    OrderClient client = new OrderClient(
        RestClient.builder(),
        mockServer.getUrl()
    );

    OrderClient.OrderView result = client.findOrder("ORD-42");
    assertEquals("PAID", result.status());
}
```

Chiến lược này cô lập tương tác consumer/provider và không cần khởi động toàn bộ Spring application context. Vẫn dùng **class production thật** và HTTP client thật, nên contract test có giá trị. Nếu client có interceptor, serialization config hoặc authentication filter phức tạp do Spring Boot thêm, hãy bảo đảm cấu hình test không vô tình loại bỏ những thành phần thực sự quyết định request.

**Chiến lược B — Dùng Spring test context nhưng tạo HTTP adapter với URL của MockServer trong test:**

```java
@SpringBootTest
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class OrderClientSpringPactTest {

    @Autowired
    RestClient.Builder restClientBuilder;

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void readsPaidOrder(MockServer mockServer) {
        OrderClient client = new OrderClient(
            restClientBuilder,
            mockServer.getUrl()
        );

        OrderClient.OrderView result = client.findOrder("ORD-42");
        assertEquals("PAID", result.status());
    }
}
```

Đoạn B chỉ minh họa **cách nhận builder do Spring cấu hình**. Để chạy được độc lập, lớp này vẫn cần có interaction `@Pact` cùng tên `paidOrder` (hoặc dùng phương thức khai báo được nhận diện đúng), dependency và application context phù hợp. Không nên coi đây là bản test đầy đủ nếu thiếu các phần đó.

Nếu `RestClient.Builder` được chia sẻ hoặc đã có cấu hình sẵn, cần kiểm tra việc thay `baseUrl` có ảnh hưởng đến test khác không. Tùy ứng dụng, có thể tạo builder riêng hoặc clone cấu hình cần thiết trước khi thay base URL.

### Cạm bẫy: `@DynamicPropertySource` không tự thấy MockServer đã inject

`@DynamicPropertySource` rất tiện để đăng ký property từ một server được khởi động **trước khi Spring context tạo bean** (ví dụ một test container có vòng đời lớp). Nhưng `MockServer` được Pact JUnit 5 extension truyền vào **tham số của test method** ở giai đoạn sau. Vì vậy, cách dưới đây **không giải quyết được vấn đề bằng phép màu**:

```java
// Sai về lifecycle nếu định chờ nhận MockServer qua test method:
@DynamicPropertySource
static void register(DynamicPropertyRegistry registry) {
    // Chưa có tham số MockServer của test method ở đây.
    // Không có getUrl() nào để truyền vào property.
}
```

Một Spring bean đã được khởi tạo với URL production cũng không tự đổi URL khi test method bắt đầu. Nếu buộc cần **dùng chính bean do Spring quản lý**, hãy chọn một chiến lược lifecycle được thiết kế rõ: tạo client qua factory nhận URL ở thời điểm test, sử dụng một supplier/đối tượng cấu hình có thể thay đổi nhưng được cô lập cho từng test, hoặc tổ chức test context sao cho server khởi động trước khi bean được tạo. Tránh static mutable URL dùng chung cho nhiều test chạy song song.

**Với bài học nhập môn Pact consumer, truyền `mockServer.getUrl()` trực tiếp vào constructor của adapter thật là cách ít rủi ro nhất.**

## 9. Cấu hình WebClient với URL động

Nếu ứng dụng Spring dùng `WebClient` (Spring WebFlux), nguyên tắc không đổi. Client thật phải nhận base URL từ bên ngoài.

```java
public final class ReactiveOrderClient {
    private final WebClient webClient;

    public ReactiveOrderClient(WebClient.Builder builder, String baseUrl) {
        this.webClient = builder
            .baseUrl(baseUrl)
            .build();
    }

    public Mono<OrderView> findOrder(String id) {
        return webClient.get()
            .uri("/orders/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(OrderView.class);
    }

    public record OrderView(
        String id, String status, long totalAmount
    ) {}
}
```

Trong consumer test dùng MockServer:

```java
@Test
@PactTestFor(pactMethod = "paidOrder")
void reactiveClientCallsMockServer(MockServer mockServer) {
    ReactiveOrderClient client = new ReactiveOrderClient(
        WebClient.builder(),
        mockServer.getUrl()
    );

    ReactiveOrderClient.OrderView result = client
        .findOrder("ORD-42")
        .block(Duration.ofSeconds(3));

    assertNotNull(result);
    assertEquals("PAID", result.status());
}
```

Đây là minh họa thêm cho cách cấp URL; muốn chạy test phải có Pact interaction tương ứng, import và dependency Spring WebFlux. `block(...)` chỉ nên dùng ở tầng test hoặc nơi được phép chặn thread; trong luồng ứng dụng reactive, ưu tiên tiếp tục xử lý bằng `Mono`/`Flux`.

Một cách khác trong test reactive là dùng `StepVerifier` để khẳng định giá trị và việc hoàn tất của stream. Dù chọn cách nào, **điểm quyết định contract test vẫn là WebClient gửi HTTP tới `mockServer.getUrl()`**.

## 10. Với Java HttpClient thuần, quy tắc cũng không đổi

Không cần Spring để thực hiện nguyên tắc này. Client dùng `java.net.http.HttpClient` cũng có thể nhận base URI ở constructor:

```java
public final class PlainOrderHttpClient {
    private final HttpClient httpClient;
    private final URI baseUri;

    public PlainOrderHttpClient(String baseUrl) {
        this.httpClient = HttpClient.newHttpClient();
        this.baseUri = URI.create(baseUrl);
    }

    public HttpResponse<String> getOrder(String id)
            throws IOException, InterruptedException {
        URI target = baseUri.resolve("/orders/" + id);

        HttpRequest request = HttpRequest.newBuilder(target)
            .header("Accept", "application/json")
            .GET()
            .build();

        return httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );
    }
}
```

Trong test, tạo client từ `mockServer.getUrl()` rồi thực hiện `getOrder("ORD-42")`. Đoạn này chỉ phù hợp với ID mẫu đã được kiểm soát; với ID hoặc query nhận từ người dùng thật, **phải encode URI đúng cách** thay vì nối chuỗi tùy ý. Client cũng phải parse JSON nếu hành vi production yêu cầu, thay vì chỉ trả raw response như minh họa.

Điều Pact kiểm tra không phụ thuộc vào client library: nếu thư viện tạo đúng HTTP request, mock server sẽ xử lý theo contract.

## 11. Hai kiểu URL: base URL và URI của từng request

Một lỗi tinh vi xuất hiện khi client có một base path dùng chung, chẳng hạn `/api/v1`. Xét:

```text
MockServer URL: http://localhost:51427
Client base path: /api/v1
Endpoint: /orders/ORD-42
Pact path cần khớp: /api/v1/orders/ORD-42
```

Nếu constructor đang nhận một `baseUrl` gồm cả `/api/v1` nhưng code dùng `.uri("/orders/{id}", ...)`, hãy kiểm tra thư viện thực sự resolve slash đầu thế nào. Không có một quy tắc nối chuỗi thủ công đúng cho mọi HTTP client.

Một cách dễ theo dõi là cho production client sở hữu toàn bộ path cần gửi, ví dụ:

```java
return http.get()
    .uri("/api/v1/orders/{id}", id)
    .retrieve()
    .body(OrderView.class);
```

Khi đó, test chỉ truyền root URL của MockServer, Pact khai báo đúng path và không có double-prefix.

Nếu API có query parameters, hãy dùng builder URI của thư viện:

```java
return http.get()
    .uri(uriBuilder -> uriBuilder
        .path("/api/v1/orders")
        .queryParam("status", "PAID")
        .queryParam("page", 0)
        .build())
    .retrieve()
    .body(OrderPage.class);
```

`OrderPage` là DTO minh họa. Nếu consumer phụ thuộc giá trị query hoặc encoding, tương tác Pact phải mô tả chúng. Một test chỉ kiểm tra phần path nhưng bỏ qua query có thể không phát hiện thay đổi làm provider trả dữ liệu khác.

## 12. Tạo thêm kịch bản lỗi nhưng vẫn nhận MockServer theo cách cũ

Consumer không chỉ cần test response `200`. Nếu client phải xử lý đơn hàng không tồn tại, hãy tạo một interaction riêng:

```java
@Pact(consumer = "checkout-web", provider = "order-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("order ORD-404 does not exist")
        .uponReceiving("checkout requests an unknown order")
        .path("/orders/ORD-404")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(404)
        .toPact();
}
```

Test sử dụng cùng `OrderClient` production:

```java
@Test
@PactTestFor(pactMethod = "missingOrder")
void reportsNotFound(MockServer mockServer) {
    OrderClient client = new OrderClient(
        RestClient.builder(),
        mockServer.getUrl()
    );

    assertThrows(
        HttpClientErrorException.NotFound.class,
        () -> client.findOrder("ORD-404")
    );
}
```

`RestClient.retrieve()` mặc định có xử lý lỗi HTTP 4xx/5xx; ví dụ trên mô tả cách hành vi có thể được kiểm tra với cấu hình mặc định. Nếu production client chuyển `404` thành `Optional.empty()` hoặc `OrderNotFoundException`, **assert theo hành vi production thật** thay vì ép client phải ném exception mặc định của Spring.

Từng phương thức `@Test` nhận MockServer phù hợp với interaction riêng, không cần chia sẻ port hay lưu server vào static field. Khi nhiều test chạy song song, cô lập state và instance client giúp tránh tác động qua lại.

## 13. Vì sao test dùng MockServer có thể thất bại?

Một Pact consumer test có hai nhóm lỗi thường gặp:

**Nhóm A: Request không khớp interaction.**

Ví dụ hợp đồng yêu cầu `GET /orders/ORD-42` nhưng client lại gọi `/order/ORD-42`. Mock server không tìm được interaction phù hợp; test có thể nhận response lỗi hoặc kết quả Pact verification fail. Nếu client không gọi mock server lần nào, tương tác mong đợi cũng không được thực hiện đầy đủ.

**Nhóm B: Client nhận response nhưng xử lý sai.**

Ví dụ mock server trả JSON hợp lệ chứa `totalAmount` là số nguyên, nhưng DTO của consumer mong `amount`. Request có thể khớp, trong khi assertion `order.totalAmount() == 125000` thất bại hoặc deserializer xử lý sai.

Bởi vậy, khi test fail, hãy xem cả request ghi nhận bởi mock server lẫn exception/assertion từ client. Không đơn giản sửa Pact body cho giống dữ liệu mà client vừa nhận nếu sự thay đổi đó làm mất một kỳ vọng hợp lệ của consumer.

### Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `Connection refused` đến `localhost:8080` | Client vẫn dùng URL cố định | Truyền `mockServer.getUrl()` khi tạo client |
| MockServer có port khác mỗi lần chạy | Hành vi bình thường | Không assert port hoặc lưu URL cứng |
| Pact báo request không khớp | Sai method/path/query/header/body | Đối chiếu request thực với interaction |
| MockServer không nhận request | Client gọi nhà cung cấp thật hoặc một stub khác | Kiểm tra URL đã được truyền và kết nối thực tế |
| Test xanh dù không tạo HTTP | Test mock chính OrderClient | Dùng client production thật, kiểm tra interaction được thực hiện |
| `404` bất ngờ | Path trùng lặp, thiếu prefix, slash khác hoặc interaction chưa được chọn | Kiểm tra `pactMethod` và URL cuối |
| JSON parse lỗi | DTO/serializer hoặc header/response mẫu không phù hợp | Kiểm tra JSON, `Content-Type` và DTO |
| `@PactTestFor` không tìm thấy method | Sai tên `pactMethod` hoặc annotation | Đối chiếu tên phương thức `@Pact` |
| Test hoạt động local nhưng fail CI | Cấu hình URL phụ thuộc máy, proxy hoặc test chạy song song | Dùng URL từ MockServer, cô lập client và môi trường |
| Spring bean vẫn gọi production | Bean đã khởi tạo trước khi URL động được áp dụng | Tạo bean/client đúng vòng đời hoặc dùng factory |
| Test fail ngẫu nhiên khi chạy song song | Dùng URL/static state chung giữa test | Không chia sẻ URL/MockServer giữa các phương thức test |

## 14. Không lấy port động làm định danh lâu dài

`MockServer` sống theo vòng đời do Pact extension quản lý. Sau khi test kết thúc, server có thể dừng và port có thể được hệ điều hành tái sử dụng. Vì vậy:

- Không ghi `mockServer.getUrl()` vào file cấu hình dùng cho test khác.
- Không cache URL mock server vào singleton static của ứng dụng.
- Không tạo HTTP client một lần ở `@BeforeAll` bằng URL không tồn tại rồi giữ qua nhiều test.
- Không giả định các interaction chạy trong cùng mock server, cùng port hoặc cùng thời điểm, trừ khi đã cấu hình và hiểu rõ vòng đời mà Pact/JUnit đảm bảo.
- Nếu có tác vụ bất đồng bộ, chờ request hoàn tất **trong phạm vi test** trước khi extension kết thúc. Đừng fire-and-forget một request rồi để MockServer đóng trước khi client nhận response.

Một test tốt có thể chạy lại độc lập, đổi thứ tự hoặc song song mà vẫn trỏ đúng server của chính nó.

## 15. Cẩn trọng với interceptor, authentication và timeout

Một client production có thể được cấu hình qua Spring Boot với:

- HTTP timeout và retry policy.
- Interceptor thêm `Authorization`, correlation ID hoặc user agent.
- Cấu hình JSON serializer/deserializer.
- Base path chung.
- TLS, proxy và connection pool.

Nếu test tự dựng `RestClient.builder()` thay vì dùng builder đã được cấu hình bởi ứng dụng, một số hành vi có thể không được kiểm thử. Điều này không tự làm contract test vô nghĩa, nhưng cần quyết định **phạm vi bảo đảm**:

1. Nếu mục tiêu chỉ là xác minh method/path/response DTO của một adapter nhỏ, khởi tạo trực tiếp có thể đủ.
2. Nếu consumer phụ thuộc vào interceptor thêm header cụ thể, test phải cấu hình interceptor tương ứng hoặc dùng production factory.
3. Nếu OAuth token thật không cần cho contract test, có thể cung cấp **token giả có định dạng hợp lệ**, không gọi dịch vụ xác thực bên ngoài.
4. Nếu client retry làm gửi nhiều request, phải thiết kế test hợp lý với số request/interaction mong đợi. Pact không tự bao phủ mọi kịch bản retry/backoff.
5. Nếu chạy trong môi trường có proxy, đảm bảo địa chỉ mock local không bị gửi ra external proxy vì một cấu hình HTTP client không phù hợp.

Mục đích không phải khởi động toàn bộ hệ thống phụ thuộc thật, mà là chạy **mã consumer quan trọng cho tương tác hợp đồng** với các điều kiện được kiểm soát.

## 16. Matching rule và dữ liệu mẫu không thay thế cấu hình URL

Trong Pact consumer test, một interaction có hai thành phần liên quan nhưng khác nhau:

**Request expectation** — ví dụ:

```text
method: GET
path: /orders/ORD-42
Accept: application/json
```

**Response example + matching rules** — ví dụ:

```text
status: 200
id = "ORD-42"           (exact)
status = "PAID"         (exact)
totalAmount = integer  (sample: 125000)
```

Khi client gọi Pact MockServer, địa chỉ `mockServer.getUrl()` quyết định **request được gửi tới đâu**. Các matching rules quyết định **interaction chấp nhận những dữ liệu nào**. Một contract đúng matcher nhưng client trỏ nhầm server vẫn không có giá trị. Tương tự, client trỏ đúng server nhưng matchers quá rộng có thể không phát hiện breaking change của provider.

Nếu consumer chỉ hiển thị `totalAmount` dưới dạng số, type matcher có thể hợp lý; nếu cần giá trị đúng với một đơn xác định, phải xét thêm mối liên hệ giữa request, provider state và response. Việc dùng URL động không thay đổi những quyết định thiết kế hợp đồng này.

## 17. Provider state nằm ở phía nào?

Trong Pact DSL:

```java
.given("order ORD-42 is paid")
```

Câu này mô tả **điều kiện trước tương tác**, để khi provider verification chạy, phía provider có thể chuẩn bị dữ liệu cần thiết. Consumer test không cần tạo bản ghi `ORD-42` trong cơ sở dữ liệu của `order-service`. Pact mock server trả response đã mô tả sau khi nhận request phù hợp.

Khi provider verification chạy ở bước khác:

1. Provider đọc Pact file được publish, có interaction và provider state.
2. Provider xử lý state `order ORD-42 is paid` (ví dụ bằng state handler `@State` trong Pact JVM).
3. Provider verifier gọi ứng dụng `order-service` thật.
4. Response thực tế được kiểm tra theo matching rules trong Pact.
5. Kết quả verification gắn với phiên bản provider xác định khi publish lên Pact Broker.

**Cần phân biệt hai URL:** consumer test trỏ client về `MockServer.getUrl()`; provider verification trỏ công cụ về **URL của ứng dụng provider đang chạy**. Nếu provider verification cũng trỏ về mock server thay vì ứng dụng thật, kết quả không chứng minh provider đáp ứng hợp đồng.

## 18. Từ consumer test đến Pact Broker và CI/CD

Luồng tiêu biểu:

```mermaid
flowchart TD
    A["Chạy consumer Pact tests"] --> B["Client thật gọi Pact MockServer"]
    B --> C["Tạo Pact file từ interactions"]
    C --> D["Publish với consumer version"]
    D --> E["Pact Broker"]
    F["Build provider version mới"] --> G["Provider verification"]
    E --> G
    G --> H["Publish verification và provider version"]
    H --> E
    E --> I["Đánh giá khả năng triển khai theo phiên bản"]
```

Ở pipeline consumer, nên bảo đảm:

- Consumer contract test thực sự được chạy; không chỉ build thành công.
- Test không cần provider thật hoặc port cứng; `mockServer.getUrl()` được dùng đúng.
- Pact file tương ứng với source/build hiện tại được tạo và publish bằng **consumer version** có thể truy vết.
- Thông tin Broker, credential và token không bị commit vào mã nguồn test.
- Các test có thể chạy độc lập trong CI hoặc trên máy developer.

Ở pipeline provider:

- Lấy các Pact liên quan và chuẩn bị provider state.
- Chạy verification với ứng dụng thật, không dùng mock server của consumer.
- Publish kết quả với **provider version**.
- Dùng Pact Broker hỗ trợ kiểm tra khả năng deploy của tổ hợp phiên bản trong môi trường mục tiêu; thiếu verification không có nghĩa tương thích.

Không nên dùng `Spring Cloud Contract Stub Runner` để thay thế Pact `MockServer` trong chính ví dụ này: SCC dùng quy trình sinh stub và test provider khác. Cả hai có thể kiểm thử consumer với server giả lập, nhưng cơ chế khai báo, quản lý phiên bản và xác minh provider khác nhau.

## 19. Bài tập: sửa một consumer test đang gọi nhầm URL

Mã test ban đầu:

```java
@Test
@PactTestFor(pactMethod = "paidOrder")
void testOrder(MockServer mockServer) {
    OrderClient client = new OrderClient(
        RestClient.builder(),
        "http://localhost:8080"
    );

    OrderClient.OrderView actual = client.findOrder("ORD-42");

    assertEquals("PAID", actual.status());
}
```

Giả sử Pact mock server đang lắng nghe ở `http://localhost:51673`.

**Câu hỏi 1.** Test đang gọi server nào?  
Mã đang cố gọi `localhost:8080`. Nó **không** dùng mock server mà Pact đã tạo.

**Câu hỏi 2.** Sửa tối thiểu thế nào?

```java
OrderClient client = new OrderClient(
    RestClient.builder(),
    mockServer.getUrl()
);
```

**Câu hỏi 3.** Tại sao không thay bằng `"http://localhost:51673"`?  
Vì `51673` chỉ là port của một lần chạy. Port tiếp theo có thể khác, và test có thể xung đột khi chạy song song.

**Câu hỏi 4.** Nếu sửa URL nhưng test vẫn fail do `GET /order/ORD-42` thay vì `GET /orders/ORD-42`?  
Đó là lỗi request contract. Cần sửa logic tạo URI trong client hoặc thỏa thuận API nếu hợp đồng sai, không bỏ yêu cầu về path.

**Câu hỏi 5.** Nếu test pass, provider thật có chắc đã trả `totalAmount` dạng số nguyên chưa?  
**Chưa.** Consumer test xác minh mã client làm việc với mock server. Provider verification là bước cần chạy với ứng dụng thật.

## 20. Các câu hỏi tự kiểm tra

1. **Tại sao tham số `MockServer` có thể xuất hiện trong `@Test`?**  
   Pact JUnit 5 extension quản lý lifecycle mock server và cung cấp đối tượng cho test theo cấu hình `@PactTestFor`.

2. **Nên dùng `mockServer.getPort()` hay `mockServer.getUrl()`?**  
   Thông thường dùng `getUrl()` vì đã chứa đầy đủ scheme, host và port.

3. **Một client thật chỉ khác URL có còn là client production không?**  
   Có, nếu test dùng đúng logic HTTP và giải mã response của code production. URL là dependency môi trường được thay để điều hướng request.

4. **Có thể dùng `@DynamicPropertySource` để đọc `MockServer` từ tham số test method trước khi Spring tạo bean không?**  
   Không theo cách trực tiếp đó; hai cơ chế có lifecycle khác nhau, phải thiết kế chiến lược khởi tạo phù hợp.

5. **Điều gì xảy ra nếu client đã được tạo với URL production rồi mới set property khác?**  
   Nhiều client giữ cấu hình base URL tại thời điểm khởi tạo, nên instance cũ không tự chuyển đích.

6. **Pact mock server có xác minh business logic của provider thật không?**  
   Không. Nó xác minh tương tác consumer với mock server; provider verification và các test nghiệp vụ của provider có vai trò riêng.

7. **Test có nên hardcode một URL MockServer đã thấy ở log?**  
   Không. URL chỉ hợp lệ theo vòng đời mock server của lần test đó.

8. **Nếu consumer gửi đúng request nhưng đọc response sai, Pact test có thể fail không?**  
   Có, nhờ assertion/exception của client; cần kiểm tra cả hai khía cạnh request và xử lý response.

## 21. Checklist trước khi hoàn thành một Pact consumer test

- [ ] Dependency Pact JVM consumer JUnit 5 và runner JUnit Platform đã được cấu hình.
- [ ] Có `@ExtendWith(PactConsumerTestExt.class)` và `@PactTestFor` chọn đúng interaction.
- [ ] Test nhận `MockServer` từ tham số được JUnit/Pact hỗ trợ.
- [ ] Client production thật được tạo bằng `mockServer.getUrl()`; không hardcode host/port.
- [ ] Base URL chỉ là cấu hình; client nắm logic method, path, query, header và deserialize.
- [ ] Request trong Pact phù hợp với request thực mà client phải tạo.
- [ ] Response ví dụ và matching rules thể hiện đúng phụ thuộc của consumer.
- [ ] JUnit assert hành vi client đọc response, không chỉ kiểm tra DTO mock thủ công.
- [ ] Test không phụ thuộc dữ liệu/ứng dụng provider thật hoặc tài nguyên production.
- [ ] Không dùng static URL/MockServer dễ gây lỗi khi test song song hoặc đổi thứ tự.
- [ ] Nếu dùng Spring context, hiểu thứ tự khởi tạo bean so với lúc Pact inject MockServer.
- [ ] Có xử lý các kịch bản lỗi quan trọng (404, 400, 500...) bằng interaction riêng khi cần.
- [ ] Pact file được publish với consumer version, provider verification chạy với provider thật và kết quả được đưa vào quy trình CI/CD.

**Ghi nhớ:** Trong consumer contract test, **`MockServer` là server giả lập, còn HTTP client phải là mã thật**. Pact JUnit 5 extension cấp `MockServer` cho test, và `mockServer.getUrl()` cung cấp địa chỉ động của server đó. Khi URL được truyền qua constructor/factory thay vì hardcode hoặc biến static, test vừa độc lập với môi trường vừa kiểm tra đúng request và response ở ranh giới HTTP. Kết quả consumer test là đầu vào để provider verification và Pact Broker xác minh khả năng tương thích của các phiên bản triển khai.
