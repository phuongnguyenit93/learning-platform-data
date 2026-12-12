# Thiết lập phụ thuộc để tạo phản hồi lỗi cần kiểm thử

Một API không chỉ trả kết quả thành công. Khi dữ liệu không hợp lệ, tài nguyên không tồn tại, tồn kho bằng không hoặc một dịch vụ phụ thuộc gặp sự cố, **provider** có thể phải trả một phản hồi lỗi với HTTP status và body mà **consumer** đang dựa vào. Trong Pact, muốn xác minh phản hồi lỗi thì không đủ để khai báo `status(409)` hay `status(503)`: cần đưa provider thật vào **tiền điều kiện làm phát sinh nhánh lỗi tương ứng**.

Bài học thuộc phần **Trạng thái provider** của thực hành kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là cách thiết lập **provider state**, fixture và các phụ thuộc phía sau provider để tạo phản hồi lỗi **có thể tái lập**, không phụ thuộc mạng bên ngoài hoặc thứ tự chạy test. Sau đó, Pact provider verification sẽ gửi HTTP vào ứng dụng Spring thật, so kết quả với hợp đồng mà consumer đã công bố và ghi nhận khả năng tương thích trong CI/CD.

## 1. Vấn đề: kỳ vọng phản hồi lỗi nhưng môi trường lại không tạo ra lỗi

Giả sử hệ thống gồm:

- `checkout-app`: consumer gọi API tạo đơn.
- `order-service`: provider nhận `POST /orders` và trả kết quả.
- `inventory-service`: **dịch vụ phụ thuộc của order-service**, cung cấp thông tin tồn kho.
- Database của `order-service`: lưu thông tin khách hàng, đơn hàng.

Luồng nghiệp vụ minh họa:

```mermaid
flowchart TD
    A[checkout-app] -->|POST /orders| B[order-service]
    B --> C[(Order database)]
    B -->|GET /inventory/SKU-01| D[inventory-service]
    D -->|Số lượng tồn hoặc lỗi| B
    B -->|201, 409 hoặc 503 theo tình huống| A
```

Request mà consumer gửi:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "C-101",
  "sku": "SKU-01",
  "quantity": 2
}
```

Nhóm đã thống nhất hai tình huống lỗi sau cho **API minh họa**:

| Tiền điều kiện | Hành vi phụ thuộc | Phản hồi của order-service | Ý nghĩa với checkout-app |
|---|---|---|---|
| Khách hàng hợp lệ; `SKU-01` có 0 sản phẩm | Inventory trả số lượng tồn bằng 0 | `409 Conflict`, `{"code":"OUT_OF_STOCK"}` | Thông báo hết hàng, không tiếp tục đặt đơn |
| Khách hàng hợp lệ; inventory đang không khả dụng | Inventory trả lỗi `503` | `503 Service Unavailable`, `{"code":"INVENTORY_UNAVAILABLE"}` | Cho người dùng thử lại sau hoặc áp dụng chính sách retry |

Các mã status và mã lỗi này là **thiết kế ví dụ đã giả định thống nhất giữa consumer–provider**, không phải quy tắc bắt buộc của Pact. Dự án khác có thể chọn `422`, `424` hoặc cách ánh xạ lỗi khác; contract test phải bảo vệ đúng thỏa thuận của dự án đó.

Nếu provider verification chạy mà `inventory-service` thật đang có 50 sản phẩm, provider sẽ trả `201` thay vì `409`. Đây có thể là **lỗi thiết lập tiền điều kiện**, không phải API đã phá vỡ hợp đồng. Vì vậy phải kiểm soát cả dữ liệu trong database **và phản hồi từ phụ thuộc** trước khi gửi request xác minh.

## 2. Ba ranh giới phải phân biệt

Để xây dựng bài kiểm thử phản hồi lỗi đúng nghĩa, cần rõ điều gì được mô phỏng:

| Ranh giới | Thành phần | Trong test nào được mô phỏng? |
|---|---|---|
| Consumer → provider | `checkout-app` gọi `order-service` | **Consumer test:** Pact mock server đóng vai provider |
| Provider đang được xác minh | Controller, service, exception handler và HTTP stack của `order-service` | **Provider verification:** phải chạy triển khai thật, không mock toàn bộ |
| Provider → downstream dependency | `order-service` gọi `inventory-service`, payment gateway hoặc dịch vụ khác | **Provider verification:** có thể dùng WireMock/stub/test double để điều khiển hành vi phụ thuộc |

**Điểm cốt lõi:** Khi xác minh Pact của `order-service`, không dùng WireMock trả sẵn `409` ngay trên `POST /orders` thay cho ứng dụng order-service. Làm vậy chỉ kiểm tra một stub được viết đúng ý, không kiểm tra việc **provider thật** xử lý lỗi phụ thuộc và chuyển nó thành phản hồi đã cam kết. WireMock nên đứng ở **đầu ra gọi inventory-service** của order-service; còn Pact verifier vẫn gửi request tới **HTTP server Spring thực** của order-service.

Consumer Pact mock server cũng không tự cấu hình inventory, database hay các điều kiện bên trong provider. Provider state handler chịu trách nhiệm thiết lập chúng khi **provider verification** chạy.

## 3. Phản hồi lỗi là một tương tác Pact độc lập

Trong Pact Java DSL, consumer mô tả tình huống lỗi bằng `given(...)`, request và response kỳ vọng. Ví dụ tương tác hết hàng:

```java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;

@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact outOfStockPact(PactDslWithProvider pact) {
    return pact
        .given("customer C-101 exists and SKU-01 has no stock")
        .uponReceiving("reject an order when inventory is empty")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body("""
                {"customerId":"C-101","sku":"SKU-01","quantity":2}
                """)
        .willRespondWith()
            .status(409)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "OUT_OF_STOCK"))
        .toPact();
}
```

Trong tương tác này:

1. `given(...)` đặt **tên tiền điều kiện** cho phía provider. Nó không chạy SQL hoặc cấu hình inventory trong consumer test.
2. `uponReceiving(...)` mô tả hành vi cần xác minh.
3. `method`, `path`, `headers` và `body` mô tả request mà client consumer phải gửi.
4. `status(409)` và `stringValue("code", "OUT_OF_STOCK")` là cam kết mà consumer cần để chọn nhánh báo hết hàng.
5. `toPact()` hoàn tất định nghĩa tương tác để Pact JVM dùng trong test.

Phản hồi lỗi không phải một “assert phụ” bên trong tình huống tạo đơn thành công. Cần tương tác riêng với **provider state riêng**, có thể chạy độc lập với những tương tác trả `201`.

### Tình huống lỗi phụ thuộc không khả dụng

Ví dụ một tương tác thứ hai cùng request nhưng khác provider state và expected response:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact inventoryUnavailablePact(PactDslWithProvider pact) {
    return pact
        .given("customer C-101 exists and inventory service is unavailable")
        .uponReceiving("fail gracefully when inventory cannot be reached")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body("""
                {"customerId":"C-101","sku":"SKU-01","quantity":2}
                """)
        .willRespondWith()
            .status(503)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "INVENTORY_UNAVAILABLE"))
        .toPact();
}
```

**Vì sao cần hai provider state?** Hết hàng là một lỗi nghiệp vụ có thông tin tồn kho xác định; phụ thuộc không khả dụng là sự cố hạ tầng hoặc lỗi giao tiếp, dẫn đến chính sách thông báo/retry khác. Không nên gộp hai loại lỗi thành matcher quá rộng như “status bất kỳ thuộc 4xx/5xx” nếu client xử lý khác nhau.

## 4. Consumer test phải chạy client thật và nhánh xử lý lỗi thật

Việc khai báo `@Pact` chỉ định nghĩa tương tác. Consumer test còn phải khởi tạo **HTTP client production** của `checkout-app` với base URL của Pact mock server, gọi phương thức thật rồi kiểm tra cách client xử lý phản hồi lỗi.

Một test minh họa theo JUnit 5:

```java
@Test
@PactTestFor(pactMethod = "outOfStockPact")
void checkoutHandlesOutOfStock(MockServer mockServer) {
    OrderClient client = new OrderClient(
        RestClient.builder().baseUrl(mockServer.getUrl()).build());

    OutOfStockException error = assertThrows(
        OutOfStockException.class,
        () -> client.createOrder("C-101", "SKU-01", 2));

    assertEquals("OUT_OF_STOCK", error.code());
}
```

Ví dụ **giả định** `OrderClient.createOrder` là adapter production và có cơ chế chuyển phản hồi `409` chứa mã `OUT_OF_STOCK` thành `OutOfStockException`. Nếu ứng dụng thực dùng một kiểu kết quả khác, assertion phải phản ánh **API thật của client**, không tạo class giả chỉ để test qua. Lớp test cần `PactConsumerTestExt`, `@Pact` cùng phương thức được tham chiếu, import, JUnit Jupiter và cấu hình Spring/JSON thích hợp.

Đối với phản hồi `503`, consumer test tương ứng phải gọi chính client đó và xác nhận xử lý `INVENTORY_UNAVAILABLE`. Nếu code production chỉ ném ngoại lệ HTTP thô, test cần phản ánh hành vi thực hoặc làm rõ yêu cầu xử lý trước khi chốt hợp đồng.

**Không thay bằng một HTTP POST dựng tay trong test** hoặc mock `OrderClient` để trả sẵn ngoại lệ: cách đó có thể cho Pact mock server một request hợp lệ nhưng không kiểm tra serialization, request headers, response mapping và logic phân nhánh của consumer thật.

## 5. Provider state phải cấu hình cả dữ liệu và phụ thuộc

Provider state là **tiền điều kiện có tên của interaction**, còn `@State` ở provider là callback setup tương ứng. Trong ví dụ, chỉ insert khách hàng `C-101` là chưa đủ: phải điều khiển `inventory-service` để nó trả thông tin tồn kho hoặc báo không khả dụng một cách xác định.

```text
Provider state: customer C-101 exists and SKU-01 has no stock
  1. Reset dữ liệu đơn hàng trong database test.
  2. Tạo khách hàng C-101 hợp lệ.
  3. Đặt stub inventory cho SKU-01: availableQuantity = 0.
  4. Chỉ sau đó verifier mới gửi POST /orders.

Provider state: customer C-101 exists and inventory service is unavailable
  1. Reset dữ liệu và tạo C-101 hợp lệ.
  2. Đặt stub inventory cho SKU-01: HTTP 503.
  3. Verifier gửi cùng POST /orders và kiểm tra lỗi đã chuẩn hóa.
```

Không nên trông chờ một test khác đã gọi API làm tồn kho giảm về 0. Mỗi state phải tự đưa hệ thống vào nhánh cần kiểm thử. Dữ liệu của state hết hàng không được tồn tại ngầm sang state dịch vụ không khả dụng.

### Chọn kiểu test double phù hợp

| Phụ thuộc | Cách setup hợp lý trong provider verification | Điều cần kiểm soát |
|---|---|---|
| Database đơn hàng | Repository/fixture, schema hoặc Testcontainers | Khách hàng, đơn hàng, transaction và cleanup |
| REST inventory-service | WireMock hoặc HTTP stub server | Status, body, header, đường dẫn, timeout nếu cần |
| Payment gateway | Sandbox hoặc stub có kiểm soát | Giao dịch bị từ chối, hết hạn, timeout; không gọi tiền thật |
| Message broker | Test broker hoặc adapter cô lập tùy phạm vi | Event/ack và hành vi lỗi nếu ảnh hưởng response |
| Cache | Cache test hoặc reset trạng thái | Tránh dữ liệu cũ khiến provider đi nhánh khác |
| Đồng hồ/ID generator | Clock/fixture có kiểm soát hoặc matcher | Tránh phụ thuộc timestamp và ID ngẫu nhiên không cần thiết |

Không có một kiểu stub bắt buộc cho mọi dự án. Nhưng **đầu ra của provider** (HTTP response tới consumer) phải được tạo bởi code ứng dụng thật; chỉ các **phụ thuộc ở phía sau** được điều khiển để phản hồi đúng tình huống.

## 6. Ví dụ WireMock cho inventory-service

WireMock là một lựa chọn để mô phỏng **HTTP downstream**. Giả sử order-service gọi:

```http
GET /inventory/SKU-01 HTTP/1.1
Accept: application/json
```

Khi tồn kho bằng 0, inventory stub trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-01",
  "availableQuantity": 0
}
```

Khi inventory không khả dụng, stub trả:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "code": "INVENTORY_DOWN"
}
```

**Lưu ý hai lớp lỗi:** phản hồi `503 INVENTORY_DOWN` là từ **phụ thuộc inventory**; phản hồi `503 INVENTORY_UNAVAILABLE` mà Pact cần kiểm tra là từ **order-service**. Mã lỗi downstream và mã lỗi public API không nhất thiết trùng nhau. Provider phải xử lý/chuẩn hóa lỗi từ dependency theo chính sách đã thiết kế.

Mã stub WireMock Java minh họa:

```java
// INVENTORY là WireMockServer chỉ dùng trong môi trường test.

void inventoryHasNoStock(WireMockServer inventory) {
    inventory.resetAll();
    inventory.stubFor(
        get(urlEqualTo("/inventory/SKU-01"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"sku":"SKU-01","availableQuantity":0}
                    """)));
}

void inventoryIsUnavailable(WireMockServer inventory) {
    inventory.resetAll();
    inventory.stubFor(
        get(urlEqualTo("/inventory/SKU-01"))
            .willReturn(aResponse()
                .withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"code":"INVENTORY_DOWN"}
                    """)));
}
```

Các hàm `get`, `urlEqualTo` và `aResponse` trong ví dụ đến từ WireMock Java DSL. Đây là **helper minh họa**, cần import static tương ứng, WireMock dependency phù hợp, lifecycle server và cấu hình application client. `resetAll()` giúp không để stub của tình huống trước ảnh hưởng tới tình huống sau **khi test chạy tuần tự**; với chạy song song cần cô lập instance/namespace, tránh reset toàn bộ stub của worker khác.

Nếu order-service thực tế gọi URL `/api/v1/inventory/SKU-01` hoặc thêm query parameter, WireMock phải được cấu hình khớp request thực ấy. Một stub không khớp thường làm WireMock trả `404` mặc định, dễ gây một lỗi khác ý định. Không nên chỉ nhìn status provider rồi kết luận đã kích hoạt đúng dependency failure.

## 7. Ghép WireMock với Spring Boot và Pact provider JUnit 5

Mẫu dưới đây minh họa một lớp provider verification khởi động **order-service thật** trên cổng ngẫu nhiên, dùng một WireMock server riêng cho **inventory-service** và cấu hình URL của inventory HTTP client trước khi ứng dụng Spring tạo bean.

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactFolder("src/test/resources/pacts")
class OrderProviderErrorPactTest {

    private static final WireMockServer INVENTORY =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        INVENTORY.start();
    }

    @DynamicPropertySource
    static void inventoryEndpoint(DynamicPropertyRegistry registry) {
        registry.add("inventory.base-url", INVENTORY::baseUrl);
    }

    @LocalServerPort
    int providerPort;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", providerPort));
    }

    @State("customer C-101 exists and SKU-01 has no stock")
    void outOfStock() {
        fixture.resetOrders();
        fixture.insertActiveCustomer("C-101");

        INVENTORY.resetAll();
        INVENTORY.stubFor(get(urlEqualTo("/inventory/SKU-01"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"sku":"SKU-01","availableQuantity":0}
                    """)));
    }

    @State("customer C-101 exists and inventory service is unavailable")
    void inventoryUnavailable() {
        fixture.resetOrders();
        fixture.insertActiveCustomer("C-101");

        INVENTORY.resetAll();
        INVENTORY.stubFor(get(urlEqualTo("/inventory/SKU-01"))
            .willReturn(aResponse()
                .withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"code":"INVENTORY_DOWN"}
                    """)));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @AfterAll
    static void stopInventory() {
        INVENTORY.stop();
    }
}
```

Đây là **bộ khung bài học**, chưa phải lớp test hoàn chỉnh của một dự án: cần dependency Pact provider JUnit 5, WireMock, Spring Boot Test, `OrderContractFixture`, cấu hình nguồn Pact và ứng dụng `order-service` thực tế. Các import, API và cách quản lý lifecycle có thể thay đổi theo phiên bản thư viện. Ví dụ dùng `RestClient`, `WebClient` hoặc Feign làm inventory client đều được, miễn **base URL của client thật trong Spring app** nhận giá trị `inventory.base-url`. Tên property này là quy ước **giả định trong ví dụ**, không tự có hiệu lực nếu ứng dụng dùng tên khác.

**Không nhầm hai cổng HTTP:**

- `HttpTestTarget("localhost", providerPort)` là nơi Pact verifier gọi **order-service thật**.
- `INVENTORY.baseUrl()` là nơi **order-service** gọi inventory HTTP stub.

`@DynamicPropertySource` được dùng để đưa URL WireMock vào Spring context phục vụ test. Việc khởi động WireMock trước khi ứng dụng cần property giúp tránh trỏ nhầm tới inventory thật. Không hard-code URL staging/production trong fixture; điều này vừa làm test kém ổn định vừa có thể gây side effect ngoài ý muốn.

Trong thực tế, nếu test chạy đồng thời, static `INVENTORY` được dùng chung có thể gây race condition giữa `resetAll` và `stubFor`. Có thể giới hạn suite chạy tuần tự, hoặc cô lập stub server theo test class/worker; đừng dựa vào ví dụ tĩnh này như thiết kế chạy song song không cần bổ sung gì.

### Provider phải tự xử lý lỗi downstream

Để case `409` có ý nghĩa, `order-service` cần đọc số lượng tồn bằng 0, từ chối đặt đơn và trả mã lỗi public API. Để case `503` có ý nghĩa, nó cần xử lý lỗi kết nối hoặc status từ inventory, ánh xạ thành `INVENTORY_UNAVAILABLE`. Ví dụ phần ánh xạ exception Spring:

```java
record ApiError(String code) {}

@RestControllerAdvice
class OrderErrorHandler {

    @ExceptionHandler(OutOfStockException.class)
    ResponseEntity<ApiError> outOfStock(OutOfStockException error) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("OUT_OF_STOCK"));
    }

    @ExceptionHandler(InventoryUnavailableException.class)
    ResponseEntity<ApiError> inventoryUnavailable(
            InventoryUnavailableException error) {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(new ApiError("INVENTORY_UNAVAILABLE"));
    }
}
```

Đoạn này minh họa **lớp ánh xạ lỗi public API**; cần định nghĩa các exception, luồng inventory client và cấu hình controller thực tế. **Không tạo exception giả ngay trong `@State`** để Pact nhìn thấy response: handler chỉ chuẩn bị phụ thuộc, còn code provider phải tự đi qua nhánh lỗi để tạo phản hồi. Điều đó mới xác minh được tính tương thích.

## 8. Khi lỗi phụ thuộc là timeout, đứt kết nối hoặc dữ liệu sai

Ngoài HTTP `503`, provider còn có thể gặp timeout, connection reset, `500` downstream hoặc phản hồi JSON không hợp lệ. Các trường hợp này có thể cần state riêng **nếu consumer thực sự thấy hành vi khác nhau**.

| Lỗi downstream được setup | Ví dụ phản hồi provider đã thỏa thuận | Cách thiết lập trong test |
|---|---|---|
| Inventory trả tồn kho 0 | `409 OUT_OF_STOCK` | Stub HTTP `200` với `availableQuantity = 0` |
| Inventory trả `503` | `503 INVENTORY_UNAVAILABLE` | Stub HTTP `503` với body dự kiến |
| Inventory timeout | `503` hoặc `504` theo thiết kế API | Stub delay lớn hơn timeout client, với giới hạn test rõ ràng |
| Inventory trả JSON thiếu dữ liệu bắt buộc | Mã lỗi chuẩn hóa hoặc cảnh báo nội bộ theo thiết kế | Stub JSON thiếu field, kiểm tra nhánh xử lý |
| Payment gateway từ chối thanh toán | `402` hoặc mã lỗi khác theo thỏa thuận | Stub kết quả từ chối, không gọi giao dịch thật |
| Customer không tồn tại trong database | `404 CUSTOMER_NOT_FOUND` | Fixture bảo đảm khách hàng không tồn tại; có thể không cần stub inventory |

**Không mặc định mọi lỗi downstream phải biến thành HTTP `500`.** Chọn phản hồi dựa vào giao ước API đã thống nhất: mã lỗi nghiệp vụ, lỗi tạm thời, khả năng retry, tính idempotent và dữ liệu mà consumer cần đọc. Nếu consumer không phân biệt timeout với inventory `503`, có thể không cần một Pact interaction riêng cho mỗi nguyên nhân hạ tầng; các biến thể ấy vẫn nên được kiểm thử trong provider/component tests để bảo vệ resilience.

Để mô phỏng timeout, tránh dùng sleep trong callback `@State`: ngủ ở setup không làm HTTP client production trải qua timeout. Cần mô phỏng **phụ thuộc chậm hoặc lỗi mạng** trên đường gọi thật, cấu hình timeout ngắn và ổn định, giới hạn thời gian test. Nếu test flake do scheduler/CI tải cao, ưu tiên một trạng thái lỗi xác định như HTTP `503` cho contract verification và để bài resilience test chuyên biệt kiểm tra thời gian chờ chi tiết.

## 9. Quản lý state độc lập và không rò rỉ giữa các tương tác

Khi provider verifier chạy nhiều interaction, **không được dựa vào thứ tự** hoặc dữ liệu còn sót lại:

1. **Mỗi `@State` tự thiết lập precondition:** khách hàng hợp lệ, dữ liệu đơn hàng cần có và stub downstream phù hợp.
2. **Reset đúng phạm vi:** reset mappings/requests của WireMock dùng riêng cho test; xóa hoặc rollback dữ liệu database test theo cơ chế chắc chắn.
3. **Không dùng database sản xuất hoặc shared staging:** dữ liệu test phải được cách ly, có thể tái tạo và không chứa bí mật.
4. **Đảm bảo dữ liệu đã nhìn thấy bởi HTTP server:** nếu setup dùng transaction khác server, commit/cleanup cần nhất quán; `@Transactional` trên test không tự đảm bảo rollback của request xử lý trên cổng thật.
5. **Tránh side effect ngoài phạm vi:** order-service có thể gửi message/event hoặc gọi payment thật ngay cả khi inventory lỗi nếu flow triển khai sai. Cấu hình các phụ thuộc còn lại theo môi trường test hoặc kiểm tra không phát sinh side effect khi cần.
6. **Đảm bảo chạy lại được:** trạng thái hết hàng phải tạo `409` trong mọi lần chạy, không chỉ khi môi trường vô tình có 0 sản phẩm.
7. **Cân nhắc chạy song song:** dùng per-test database/schema/stub instance hoặc tuần tự hóa các verifier dùng tài nguyên chung.

Một state tốt không mô tả thao tác kỹ thuật như `run resetAll then stubFor` trong tên; nó mô tả **điều kiện nghiệp vụ**. Chi tiết fixture là trách nhiệm provider và có thể thay đổi mà không buộc consumer sửa hợp đồng.

### Đừng mock nhầm chính service cần xác minh

Nếu viết:

```java
@MockBean
OrderService orderService;

// Cho controller trả sẵn response 409 theo mock ở tầng service.
```

thì bài Pact verification chỉ còn kiểm tra một phần mỏng của HTTP/controller và bỏ qua logic thực của `OrderService`. Một số test controller đơn vị có thể dùng mock như vậy, nhưng **không nên dùng nó thay thế kiểm thử hợp đồng provider cần xác minh luồng xử lý lỗi thực**. Trong ví dụ này, mock/stub `inventory-service` là phù hợp; mock `OrderService` để tự trả `409` thì làm mất chính hành vi muốn bảo vệ.

## 10. Khi state handler hoặc stub không khớp, lỗi biểu hiện ra sao?

| Triệu chứng | Nguyên nhân thường gặp | Bước điều tra đầu tiên |
|---|---|---|
| Pact kỳ vọng `409` nhưng nhận `201` | Inventory stub chưa được dùng; provider gọi inventory thật hoặc stock vẫn dương | Xem URL inventory client và request log WireMock |
| Pact kỳ vọng `503` nhưng nhận `500` | Provider không ánh xạ lỗi inventory sang public error code | Xem HTTP client exception và `@RestControllerAdvice` |
| Pact nhận `404` từ order-service | Khách hàng fixture thiếu; request/route sai; inventory stub 404 bị ánh xạ sai | Xem provider state, database và request thật |
| WireMock không thấy request | Provider dùng base URL sai, cache hoặc không đi vào nhánh kiểm tra kho | Kiểm tra DI property, inventory client, trạng thái dữ liệu |
| WireMock trả `404` ngoài dự kiến | URL, path, query hoặc HTTP method không khớp stub mapping | So request log với `urlEqualTo` |
| Test chỉ qua sau một interaction khác | Fixture/state bị phụ thuộc thứ tự | Thiết lập toàn bộ state cho từng interaction |
| Khi chạy song song có lỗi không ổn định | Dùng chung WireMock, database hoặc resetAll giữa worker | Cô lập tài nguyên hoặc tuần tự hóa |
| Consumer mock test xanh, provider verification lỗi | Consumer test chỉ giả lập provider; provider state hoặc implementation không đạt | Kiểm tra state và response HTTP của provider thật |
| Provider test không thực thi interaction nào | Pact source, `@Provider`, JUnit test template hoặc selector sai | Xác nhận số interactions đã chạy và test discovery |

**Phân loại nguyên nhân trước khi sửa hợp đồng:** lỗi có thể đến từ request khác DSL, state không chuẩn bị đúng, dependency stub không khớp hoặc code provider thực sự không đáp ứng cam kết. Đừng nới matcher hoặc đổi expected status chỉ để che một fixture đang sai.

## 11. Cách tổ chức bộ test cho nhiều loại phản hồi lỗi

Không nhất thiết tạo một Pact interaction cho mọi biến thể hạ tầng. Nên phân nhóm theo **hành vi consumer thực sự phân biệt**:

| Nhóm hành vi consumer | Tương tác Pact tiêu biểu | Các test bổ sung phía provider |
|---|---|---|
| Xác nhận tạo đơn | `201 Created` | Tính toán nghiệp vụ, ghi database, transaction |
| Thông báo hết hàng | `409 OUT_OF_STOCK` | Nhiều mức tồn kho, cạnh tranh cập nhật |
| Thông báo khách hàng không tồn tại | `404 CUSTOMER_NOT_FOUND` | Quyền đọc, kiểm tra dữ liệu |
| Thông báo dịch vụ tạm thời không dùng được | `503 INVENTORY_UNAVAILABLE` | Timeout, retry, circuit breaker, malformed downstream response |
| Xử lý lỗi validation | `400` hoặc `422` theo thỏa thuận | Validator của tất cả trường và boundary values |

Contract test kiểm tra **bề mặt giao tiếp** với consumer: status, header, schema và các giá trị quan trọng. Component/integration tests kiểm tra sâu hơn các cách provider đi tới nhánh đó, tác động lên database, retry/circuit breaker hoặc tính idempotent. Không nên đưa mọi chi tiết resilience vào Pact nếu consumer chỉ cần một phản hồi ổn định.

Một hướng tổ chức dễ bảo trì:

- `OrderContractFixture`: setup/cleanup database cho khách hàng và đơn hàng.
- `InventoryStubFixture`: trả inventory response theo tình huống, quản lý WireMock reset và mappings.
- `@State` methods: kết hợp đúng fixture để đưa provider vào trạng thái nghiệp vụ.
- `OrderProviderErrorPactTest`: thiết lập target HTTP và thực thi verification.

Đây là **gợi ý phân tách trách nhiệm**, không đòi tạo thêm file riêng trong mọi dự án. Quan trọng là state handler ngắn, dễ đọc và không che đi môi trường nào đang được điều khiển.

## 12. Kết hợp Pact Broker, CI/CD và phiên bản hợp đồng

Trình tự triển khai trong môi trường có nhiều dịch vụ:

```text
Consumer CI
  -> chạy client thật của checkout-app trên Pact mock server
  -> tạo Pact chứa interaction 409 và 503 cùng provider states
  -> publish Pact kèm consumer version

Provider CI
  -> tải Pact liên quan từ thư mục local hoặc Pact Broker
  -> chạy Spring order-service thật với database test và inventory stub
  -> Pact gọi đúng @State cho từng interaction
  -> verifier gửi POST /orders và so status/body
  -> publish verification result kèm provider version

Deployment gate
  -> xét khả năng triển khai của các version consumer/provider
     đã được xác minh
```

Pact Broker có thể lưu kết quả verification theo phiên bản và cung cấp cơ sở cho `can-i-deploy` khi cấu hình môi trường/nhánh phù hợp. **Broker không thực hiện setup inventory**, cũng không quyết định rằng một phản hồi `503` là đúng nghiệp vụ; việc đó nằm ở provider state và hợp đồng đã thống nhất.

Một thay đổi dễ gây breaking change: order-service nâng cấp HTTP client và bắt đầu trả `500` thô khi inventory phản hồi `503`, trong khi checkout-app vẫn kỳ vọng `503 INVENTORY_UNAVAILABLE` để hiển thị lỗi có thể thử lại. Nếu provider state mô phỏng đúng inventory `503`, Pact verification sẽ phát hiện sai lệch. Nếu test phụ thuộc inventory thật đang khỏe mạnh, interaction lỗi có thể không được kiểm tra đúng và vấn đề lọt tới production.

**Liên hệ Spring Cloud Contract:** công cụ này thường sinh generated provider tests và stub từ contract DSL. Phần setup database/downstream cho tình huống lỗi có thể nằm trong base test hoặc fixture do dự án cung cấp thay vì `@State` của Pact. Nguyên tắc vẫn giống nhau: **provider thật phải được đặt trong tiền điều kiện tạo phản hồi lỗi**, consumer phải test client thật với stub/mock, và artifact/kết quả được gắn đúng phiên bản. Không đồng nhất syntax Spring Cloud Contract với annotation Pact `@State`.

## 13. Checklist trước khi xác minh tình huống lỗi

- [ ] Đã xác định phản hồi lỗi **consumer thực sự cần**, gồm HTTP status, header và mã lỗi trong body.
- [ ] `given(...)` và `@State(...)` khớp tên, mỗi tình huống lỗi có tiền điều kiện riêng.
- [ ] Provider verification gọi **HTTP server Spring thật**, không phải WireMock giả cả endpoint provider.
- [ ] Database test có khách hàng/bản ghi đúng, đã commit và có thể đọc được bởi request HTTP.
- [ ] Các HTTP phụ thuộc đi tới đúng stub server; URL/path/query và status/body được cấu hình chính xác.
- [ ] State hết hàng trả **tồn kho bằng 0**, không nhầm với phụ thuộc không khả dụng.
- [ ] State lỗi inventory trả **lỗi downstream**, để provider thực tự chuyển thành response public API đã cam kết.
- [ ] Consumer test gọi **client production thật** và xác nhận xử lý lỗi, không chỉ kiểm tra raw status từ request tự dựng.
- [ ] Mỗi interaction độc lập, fixture có thể lặp lại và không rò rỉ khi chạy song song.
- [ ] Không nới matcher/đổi status để che lỗi setup; phân biệt lỗi fixture, lỗi đường gọi phụ thuộc và lỗi implementation.
- [ ] Mọi secret và endpoint thật được cách ly khỏi môi trường test; không gọi payment/inventory production.
- [ ] Provider verification thật sự chạy các interaction được chọn và kết quả gắn đúng provider version trong Pact Broker/CI.

**Ghi nhớ:** kiểm thử hợp đồng cho phản hồi lỗi không phải “bắt provider trả lỗi bằng mọi giá”. Cần **thiết lập đúng tiền điều kiện** khiến **code provider thật** tự đi vào nhánh lỗi, trong khi các phụ thuộc sau nó được kiểm soát. Provider state, fixture và stub downstream phải phối hợp để tái hiện lỗi ổn định; khi đó Pact mới có thể xác minh rằng phản hồi lỗi của Java/Spring provider vẫn tương thích với điều consumer đã cam kết sử dụng.
