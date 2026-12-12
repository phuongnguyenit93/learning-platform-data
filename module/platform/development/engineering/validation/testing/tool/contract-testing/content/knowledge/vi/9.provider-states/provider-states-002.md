# Khai báo given ở phía consumer và xử lý @State ở phía provider

Trong **consumer-driven contract testing** với Pact, nhiều tương tác chỉ có thể xác minh khi provider đang ở một trạng thái dữ liệu cụ thể. Ví dụ, consumer yêu cầu `GET /orders/ORD-42` và mong nhận đơn hàng đã thanh toán. Nếu cơ sở dữ liệu kiểm thử của provider không có đơn `ORD-42`, server thật sẽ trả `404`, dù endpoint và mã xử lý response `200` hoàn toàn đúng. Ngược lại, nếu cố định sẵn dữ liệu trong một cơ sở dữ liệu dùng chung, test có thể lúc đạt lúc trượt vì dữ liệu bị thay đổi bởi các bài khác.

Pact sử dụng **provider state** để giải quyết tình huống này. **Consumer đặt tên điều kiện đầu vào bằng `given(...)`** khi định nghĩa interaction; **provider hiện thực điều kiện đó bằng phương thức `@State`** khi chạy provider verification. Đó là sự phối hợp theo *hợp đồng hành vi*, không phải consumer ra lệnh cho provider thao tác trực tiếp với một bảng dữ liệu nào.

Bài học thuộc chương **Trạng thái provider**, trong mô-đun thực hành Java/Spring sử dụng Pact, Pact Broker và Spring Cloud Contract để viết consumer interactions, xác minh provider, cô lập dữ liệu, quản lý phiên bản và tích hợp CI/CD.

Sau bài này, người học có thể:

- Phân biệt tên provider state với request, response và giá trị mẫu.
- Khai báo `given(...)` trong Pact JVM consumer DSL.
- Viết `@State(...)` ở provider Spring Boot để chuẩn bị fixture có thể lặp lại.
- Hiểu cách truyền state parameters, nhiều trạng thái và giá trị động ở mức nguyên tắc.
- Chẩn đoán lỗi thiếu state, sai trạng thái, dữ liệu bẩn hoặc test gọi nhầm provider.
- Xây dựng quy trình verification có thể chạy độc lập trong CI.

## 1. Vấn đề: cùng request, response phụ thuộc trạng thái

Giả sử `checkout-service` cần hiển thị một đơn hàng từ `order-service`:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

Nếu đơn đã thanh toán, API trả:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000,
  "currency": "VND"
}
```

Nhưng cùng endpoint có thể trả:

- `200 OK` nếu đơn tồn tại và người gọi được phép xem.
- `404 Not Found` nếu không có đơn.
- `403 Forbidden` nếu người gọi không có quyền.
- `500 Internal Server Error` nếu có lỗi bất thường.

Consumer contract test cho nhánh thành công không thể giả định môi trường provider luôn có một đơn đang `PAID`. Cần diễn đạt tiền điều kiện của interaction:

```text
Given: order ORD-42 is paid
When:  GET /orders/ORD-42
Then: 200 + body có status PAID
```

Trong Pact, câu `Given` trở thành **tên provider state**, tách biệt khỏi phần `When/Then` của hợp đồng HTTP.

## 2. Bốn thành phần của một Pact interaction

Một HTTP Pact interaction nên được đọc như sau:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| **Provider state** | `order ORD-42 is paid` | Điều kiện provider phải chuẩn bị trước khi xác minh |
| **Request** | `GET /orders/ORD-42` | HTTP request verifier gửi đến provider |
| **Expected response** | `200`, `status = PAID` | Kết quả consumer cần provider đáp ứng |
| **Matching rules** | `totalAmount` là số nguyên; `currency` exact `VND` | Điều kiện chấp nhận response thực |

Provider state **không thay thế request**: `given("order exists")` không tự gọi endpoint `GET`. Provider state cũng **không tự khẳng định response đúng**: phương thức `@State` có thể chuẩn bị dữ liệu thành công nhưng API vẫn trả JSON sai và provider verification sẽ thất bại.

Điều quan trọng nhất là **chọn state thể hiện ý nghĩa nghiệp vụ**, không ràng buộc consumer với cơ chế lưu trữ nội bộ:

- Nên: `an order exists and has been paid`.
- Nên: `customer CUS-7 has no saved addresses`.
- Không nên nếu không cần: `insert row into orders_table using PostgreSQL sequence`.
- Không nên: `set mock repository to return the exact DTO expected by the assertion`, nếu mục tiêu là kiểm tra HTTP provider thật và quá nhiều logic bị mock mất.

## 3. Consumer khai báo `given(...)` trong Pact JVM

Một định nghĩa tương tác Pact JVM:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact getPaidOrder(PactDslWithProvider builder) {
    PactDslJsonBody response = new PactDslJsonBody()
        .stringValue("id", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalAmount", 125000L)
        .stringValue("currency", "VND");

    return builder
        .given("order ORD-42 is paid")
        .uponReceiving("checkout fetches a paid order")
        .path("/orders/ORD-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(response)
        .toPact();
}
```

Ví dụ dùng các lớp Pact JVM như `PactDslWithProvider`, `PactDslJsonBody` và `RequestResponsePact`; cần dependency `au.com.dius.pact.consumer:junit5`, import và cấu hình JUnit 5 phù hợp.

Đọc phần quan trọng:

1. `given("order ORD-42 is paid")` khai báo **tên state** trong hợp đồng.
2. `uponReceiving(...)` là mô tả của tương tác, **không phải tên state**.
3. `path(...)` và `method(...)` là request thật phải được gửi.
4. `willRespondWith().status(200)` cùng `body(...)` là kỳ vọng từ góc nhìn consumer.
5. `integerType(...)` đưa matcher vào response; `stringValue(...)` giữ expectation exact ở các trường thích hợp.

**Consumer không viết `@State` để tạo dữ liệu provider.** Consumer chỉ nói mình cần tình huống nào. Đội provider chịu trách nhiệm ánh xạ tình huống đó thành dữ liệu/test fixture trên môi trường provider.

### Vì sao đặt tên state bằng ngôn ngữ nghiệp vụ?

Tên `order ORD-42 is paid` giúp người đọc hiểu điều kiện của response, ngay cả khi provider đổi cách lưu từ database quan hệ sang event store hoặc một aggregate khác. Nếu tên state chứa chi tiết repository/table, các thay đổi nội bộ sẽ gây sức ép sửa hợp đồng không cần thiết.

Trong dự án thực, có thể dùng tên tổng quát với tham số để tránh tạo một tên state cho từng ID; phần này được trình bày ở mục 9.

## 4. Consumer test: mock server dùng response ví dụ, không tạo database

Phương thức `@Pact` ở trên được consumer chạy qua Pact mock server. Ví dụ:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class OrderConsumerPactTest {

    // Chứa @Pact getPaidOrder(...) như mục trước.

    @Test
    @PactTestFor(pactMethod = "getPaidOrder")
    void readsPaidOrder(MockServer mockServer) {
        OrderClient client = new OrderClient(mockServer.getUrl());

        OrderView result = client.findById("ORD-42");

        assertEquals("ORD-42", result.id());
        assertEquals("PAID", result.status());
        assertEquals(125000L, result.totalAmount());
    }
}
```

`OrderClient` và `OrderView` là lớp production/DTO minh họa do ứng dụng định nghĩa, không phải lớp Pact có sẵn. Test cần chạy **HTTP client thật**, chuyển base URL sang `mockServer.getUrl()`; không mock mất HTTP adapter cần được kiểm tra.

Khi consumer test thực thi:

- Pact mock server được khởi động từ interaction và trả **response ví dụ**.
- Consumer client gửi request đến mock server.
- Pact kiểm tra request của client có khớp interaction không.
- JUnit kiểm tra client đọc được response và xử lý đúng.
- Pact file được tạo từ interaction.

**Không có bước gọi `@State` phía provider ở giai đoạn này.** Dòng `given(...)` nằm trong Pact file để sử dụng **sau này**, khi provider verification chạy với ứng dụng provider thật.

## 5. Quy trình đầy đủ từ `given` đến `@State`

```mermaid
sequenceDiagram
    participant C as Consumer Pact test
    participant M as Pact MockServer
    participant B as Pact file/Broker
    participant V as Provider verifier
    participant S as @State handler
    participant P as Provider HTTP thật
    C->>M: Khai báo given + request + response
    M-->>C: Trả response mẫu cho client
    C->>B: Tạo/publish Pact
    V->>B: Lấy Pact liên quan
    B-->>V: Interaction + provider state
    V->>S: Setup state theo tên và parameters
    S->>P: Chuẩn bị dữ liệu fixture
    S-->>V: Setup hoàn thành
    V->>P: Gửi HTTP request ghi trong Pact
    P-->>V: HTTP response thực
    V->>V: So response với Pact matching rules
```

Như vậy, hai bên cùng sử dụng **một tên state**, nhưng làm hai việc khác nhau:

- Consumer **định nghĩa một hoàn cảnh cần kiểm chứng**.
- Provider **tạo hoàn cảnh đó** trên hệ thống thực trong môi trường thử nghiệm.

Khi Pact Broker được dùng, hợp đồng và kết quả provider verification cần được liên kết với các phiên bản consumer/provider tương ứng. Broker không tự gọi `@State`; provider verifier mới thực hiện nhiệm vụ này.

## 6. Provider xử lý tên state bằng `@State`

Với Pact JVM JUnit 5 và Spring Boot, một provider verification thường có khung:

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderFixture fixture;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port, "/")
        );
    }

    @State("order ORD-42 is paid")
    void orderIsPaid() {
        fixture.ensurePaidOrder("ORD-42", 125000L, "VND");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Các class `OrderFixture`, `ensurePaidOrder(...)` do nhóm provider tự viết. Provider test cần các import và dependency Pact JVM `provider:junit5spring` cùng JUnit 5/Spring Boot phù hợp. `@LocalServerPort` trong ví dụ thuộc package Spring Boot 3; ở bản cũ tên package có thể khác.

Trình tự quan trọng:

1. Spring Boot chạy ứng dụng thật trong test context, dùng cổng ngẫu nhiên.
2. `@Provider("order-service")` khớp với tên provider ở consumer Pact.
3. `@PactBroker` chỉ nơi đọc Pact, với URL và credentials được cấu hình riêng.
4. `PactVerificationContext` dùng `HttpTestTarget` trỏ tới instance provider đang chạy.
5. Trước interaction, Pact tìm handler `@State` có tên phù hợp với `given`.
6. Handler chuẩn bị fixture; verifier gửi HTTP request và đối chiếu response.
7. Bài test thất bại nếu không thiết lập được state hoặc response không đáp ứng hợp đồng.

Chi tiết thứ tự callback và phạm vi quét phương thức `@State` tùy tích hợp Pact/JUnit/Spring đang dùng; nên đặt state handler ở nơi framework thực sự phát hiện và tránh suy đoán chỉ từ việc method có annotation.

## 7. Tên phải khớp: `given` và `@State`

Trong ví dụ:

```java
// Consumer:
.given("order ORD-42 is paid")

// Provider:
@State("order ORD-42 is paid")
void orderIsPaid() { ... }
```

Hai chuỗi có mục đích tương ứng. Nếu consumer đổi thành `"order ORD-42 has been paid"` nhưng provider giữ chuỗi cũ, handler có thể không được tìm thấy. Một lỗi tương tự xảy ra nếu consumer viết `"an order exists"` nhưng provider chỉ đăng ký `"order exists"`.

| Consumer `given` | Provider `@State` | Kết quả |
|---|---|---|
| `order ORD-42 is paid` | `order ORD-42 is paid` | Tên khớp |
| `order ORD-42 is paid` | `order ORD-42 exists` | Không khớp |
| `an order exists` | `an order exists` | Tên khớp, còn phải chuẩn bị đúng dữ liệu |
| Không có `given` | Provider chỉ có handler thừa | Handler không bắt buộc được dùng cho interaction đó |
| Hai state khác nhau | Provider chỉ có một handler | Có nguy cơ thiếu handler còn lại |

Không nên sửa lỗi “state not found” bằng cách bỏ `given` để verification chạy tiếp. Nếu response đòi hỏi dữ liệu đã thanh toán, bỏ tiền điều kiện có thể tạo một bài kiểm thử thiếu ổn định và vô tình dựa vào dữ liệu tồn tại sẵn.

### Phân biệt tên provider state với provider name

`@Provider("order-service")` định danh **bên cung cấp API**. `@State("order ORD-42 is paid")` định danh **một tình huống của provider**. Hai giá trị không cùng vai trò, và không cần giống nhau.

## 8. Fixture chuẩn bị gì, và chuẩn bị đến đâu?

Một state handler tốt chuẩn bị **mức dữ liệu tối thiểu** để HTTP request của interaction có thể đưa provider vào tình huống đã mô tả.

Ví dụ:

```java
@Component
class OrderFixture {
    private final OrderRepository repository;

    OrderFixture(OrderRepository repository) {
        this.repository = repository;
    }

    void ensurePaidOrder(String id, long total, String currency) {
        repository.deleteById(id);

        OrderEntity order = new OrderEntity();
        order.setId(id);
        order.setStatus(OrderStatus.PAID);
        order.setTotalAmount(total);
        order.setCurrency(currency);

        repository.saveAndFlush(order);
    }
}
```

Đây là **mã minh họa**, phụ thuộc entity/repository của ứng dụng; không phải một helper Pact có sẵn. Trong dự án thực, `deleteById` có thể gây lỗi khóa ngoại hoặc không phù hợp với dữ liệu nhiều bảng; cần chọn chiến lược reset có tính nhất quán.

Các nguyên tắc thiết kế fixture:

- **Idempotent:** gọi setup nhiều lần không sinh duplicate hoặc làm hỏng state.
- **Rõ ràng:** tạo đúng `PAID` chứ không phụ thuộc bản ghi từ một test khác.
- **Tối thiểu:** không chuẩn bị cả hệ thống phức tạp nếu tương tác chỉ cần một đơn.
- **Tách biệt:** dùng test database/schema, ID riêng hoặc vùng dữ liệu cô lập.
- **Truy vết:** khi setup thất bại, log chỉ ra state nào và fixture nào bị lỗi.
- **An toàn:** không thao tác trên database production hay dịch vụ bên ngoài ngoài phạm vi được phép.
- **Phù hợp thực tế:** không mock toàn bộ controller nếu mục tiêu là provider HTTP verification.

Một `@State` trả về bình thường chỉ chứng minh setup method hoàn thành; nó không chứng minh HTTP API sẽ trả đúng `200`. Pact vẫn phải gửi request và xác minh response.

## 9. Truyền tham số cho provider state

Khi nhiều tương tác đều nói “một đơn hàng tồn tại” nhưng ID khác nhau, việc tạo hàng chục tên `@State` cố định sẽ làm cả consumer lẫn provider khó bảo trì.

Pact hỗ trợ khái niệm **provider state parameters**: consumer định nghĩa một tên state và các tham số; provider nhận những tham số đó để chuẩn bị dữ liệu. Cú pháp chi tiết phụ thuộc Pact JVM DSL/spec version được dùng.

Ý tưởng hợp đồng:

```json
{
  "providerStates": [
    {
      "name": "an order exists with status",
      "params": {
        "orderId": "ORD-42",
        "status": "PAID",
        "totalAmount": 125000
      }
    }
  ]
}
```

Đây là **trích đoạn minh họa** phần provider states trong Pact file; không phải Pact JSON hoàn chỉnh.

Với Pact JVM DSL có hỗ trợ truyền Map vào `given`, phía consumer có thể khai báo:

```java
.given(
    "an order exists with status",
    Map.of(
        "orderId", "ORD-42",
        "status", "PAID",
        "totalAmount", 125000
    )
)
```

Phía provider nhận tham số trong handler theo API của phiên bản Pact JVM:

```java
@State("an order exists with status")
void prepareOrder(Map<String, Object> params) {
    String orderId = (String) params.get("orderId");
    String status = (String) params.get("status");
    Number amount = (Number) params.get("totalAmount");

    fixture.ensureOrder(
        orderId,
        OrderStatus.valueOf(status),
        amount.longValue()
    );
}
```

Những điểm cần nhớ:

1. Tên state vẫn là `an order exists with status`; parameter map không phải một phần của tên.
2. Key `orderId`, `status` và `totalAmount` là **giao diện của provider state setup**, không nhất thiết là trường response.
3. Provider phải kiểm tra parameter bắt buộc, kiểu và giá trị hợp lệ; đừng dùng cast không kiểm soát trong mã production.
4. Con số JSON khi deserialize có thể được biểu diễn bằng các lớp `Number` khác nhau; nhận `Number` rồi chuyển có kiểm soát thường an toàn hơn ép sang `Integer`.
5. Nếu API Pact JVM/DSL của phiên bản dự án biểu diễn state parameters khác, cần dùng đúng overload và kiểm tra JSON được sinh.

**Tham số giúp tái sử dụng state, không tự làm matcher động.** Nếu response expectation khóa exact `id = ORD-42`, provider vẫn phải trả đúng ID đó dù state handler có nhận parameter.

## 10. Provider state không phải cơ chế truyền toàn bộ dữ liệu mẫu

Một anti-pattern là đưa cả response body vào provider state parameters:

```text
given("response body is exactly: { ... hàng trăm trường ... }")
```

Cách này biến provider state thành một dạng remote stub injection, khiến verification có nguy cơ chỉ kiểm tra rằng provider có thể trả lại chính dữ liệu vừa được cài vào. Consumer không nên biết bảng, DTO nội bộ hay serializer của provider.

Tốt hơn:

```text
given: "an order exists with status"
params: { orderId: "ORD-42", status: "PAID", totalAmount: 125000 }

request: GET /orders/ORD-42
response: 200, id ORD-42, status PAID, totalAmount integer
```

Provider tự chọn cách xây trạng thái hợp lệ: repository, fixture builder, API nội bộ hoặc fake dependency cho một cổng tích hợp khác. Điều được xác minh vẫn là **HTTP behavior** do ứng dụng provider thật tạo ra.

Nếu dữ liệu của một test chứa hàng chục thuộc tính chỉ để qua deserialization, nên tạo fixture factory có default hợp lý rồi thay ít trường liên quan.

## 11. Nhiều trạng thái và sự kết hợp điều kiện

Một interaction có thể cần hơn một điều kiện, chẳng hạn:

- Người mua `CUS-7` tồn tại và được phép xem đơn.
- Đơn `ORD-42` tồn tại và đã thanh toán.

Một số phiên bản Pact cho phép khai báo **nhiều provider states** trong một interaction. Ý tưởng:

```text
given: "customer CUS-7 exists"
given: "order ORD-42 is paid"

request: GET /customers/CUS-7/orders/ORD-42
response: 200
```

Mỗi state có thể được provider chuẩn bị bằng một handler riêng. Tuy nhiên:

- Phải thiết kế setup sao cho các state **không phá dữ liệu của nhau**.
- Không nên giả định thứ tự thực thi các handlers là một hợp đồng có thể dựa vào trừ khi phiên bản công cụ bảo đảm và đã được cấu hình rõ.
- Nếu một state phụ thuộc trạng thái khác, có thể dùng **một state tổng hợp** `customer has a paid order` để bảo đảm tính nhất quán của fixture.
- Cần kiểm tra Pact spec/version hỗ trợ số lượng state và cách phối hợp chúng trong interaction.

Ví dụ một state tổng hợp:

```java
@State("customer CUS-7 has paid order ORD-42")
void customerHasPaidOrder() {
    fixture.prepareCustomer("CUS-7");
    fixture.preparePaidOrderForCustomer(
        "ORD-42", "CUS-7", 125000L
    );
}
```

State tổng hợp có thể làm giảm tính tái sử dụng nhưng tăng độ rõ ràng khi các dữ liệu liên quan phải nhất quán. Chọn theo nhu cầu nghiệp vụ và đặc điểm fixture.

## 12. Kịch bản 404: state có thể là “không tồn tại”

Không phải state nào cũng tạo dữ liệu. Một consumer cần kiểm tra nhánh đơn hàng không tồn tại:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("order ORD-404 does not exist")
        .uponReceiving("checkout requests a missing order")
        .path("/orders/ORD-404")
        .method("GET")
        .willRespondWith()
        .status(404)
        .toPact();
}
```

Provider handler tương ứng:

```java
@State("order ORD-404 does not exist")
void orderDoesNotExist() {
    fixture.ensureOrderAbsent("ORD-404");
}
```

Ở đây `ensureOrderAbsent` có thể xóa một bản ghi test tồn tại trước đó, reset fixture hoặc chọn một ID chắc chắn chưa tồn tại trong vùng dữ liệu cô lập.

**Không nên viết một `@State` rỗng** chỉ vì `ORD-404` thường không có trong môi trường phát triển. Nếu một test khác hoặc một seed script tạo trùng ID, provider verification cho 404 có thể thất bại ngẫu nhiên.

### Kịch bản trạng thái khác

| Given của consumer | Setup tương ứng ở provider | HTTP expectation ví dụ |
|---|---|---|
| `order ORD-42 is paid` | Đơn tồn tại, `status = PAID` | `200` và body đã thanh toán |
| `order ORD-43 is pending` | Đơn tồn tại, `status = PENDING` | `200` và body chờ xử lý |
| `order ORD-404 does not exist` | Đảm bảo không có đơn đó | `404` |
| `customer CUS-9 has no orders` | Có customer nhưng không có orders | `200` với danh sách rỗng |
| `customer CUS-7 is forbidden to access ORD-42` | Data + quyền truy cập được tạo phù hợp | `403` nếu API công bố như vậy |

Bảng chỉ minh họa cách đặt state cho **hành vi API thực sự cam kết**. Đặc biệt với `403`/`404` trong bảo mật, mã trả về và chính sách tiết lộ tài nguyên phải theo API cụ thể, không có quy tắc chung cho mọi service.

## 13. Setup, teardown và việc dọn dữ liệu

Đối với provider state, setup thường diễn ra **trước khi gửi request**. Một số phiên bản/tích hợp Pact hỗ trợ **teardown state action** sau verification. API annotation hoặc hook có thể khác nhau; chỉ dùng khi đã xác nhận tương thích với phiên bản Pact đang chạy.

Dù dùng teardown của Pact hay cơ chế riêng của bộ test, cần giải quyết:

- Bản ghi database được tạo bởi state.
- File hoặc object storage có thể phát sinh.
- Cache/search index chứa trạng thái liên quan.
- Kafka message hoặc hàng đợi mà API có thể phát.
- Lock, reservation hoặc lease trong các hệ thống phụ thuộc.
- Dữ liệu khi kiểm thử thất bại ở giữa chừng.

Một chiến lược chắc chắn thường gồm **chuẩn bị lại idempotent trước mỗi interaction** và **cleanup có kiểm soát sau test**. Không chỉ dựa vào cleanup: nếu lần chạy trước bị dừng đột ngột, lần sau vẫn phải tạo được state đúng.

### Vì sao `@Transactional` ở test không luôn giải quyết được?

Khi provider test dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP request đi qua embedded server, có thể được xử lý trong thread/transaction khác với thread của JUnit test. Một transaction mở và rollback ở test method **không tự bao trùm transaction xử lý request HTTP**.

Điều này có thể tạo hai lỗi:

1. Fixture tạo trong transaction của test chưa commit, server thread **không nhìn thấy dữ liệu**.
2. Request xử lý tạo dữ liệu mới được commit; rollback test thread **không xóa những thay đổi đó**.

Do vậy cần chọn transaction boundaries rõ ràng: setup fixture commit dữ liệu để server nhìn thấy, sau test reset database hoặc dùng kho dữ liệu cô lập. Với state handler dùng repository, hãy đảm bảo thời điểm flush/commit phù hợp.

## 14. Không dùng môi trường dữ liệu dùng chung thiếu kiểm soát

Ví dụ sai:

```java
@State("order ORD-42 is paid")
void badSetup() {
    // Hy vọng staging database đã có ORD-42 từ hôm qua.
}
```

Cách này khiến provider verification phụ thuộc dữ liệu do người khác tạo. Ngày hôm sau, `ORD-42` có thể bị xóa, đổi trạng thái hoặc được gán cho một khách hàng khác.

Thay vào đó:

- Chạy provider với test database/schema riêng.
- Sử dụng ID/namespace riêng nếu nhiều job cùng chạy.
- Tạo fixture trước interaction và reset các liên kết liên quan.
- Không cập nhật dữ liệu production thật chỉ để chuẩn bị Pact state.
- Nếu provider phụ thuộc API bên ngoài, dùng test double hoặc dữ liệu test có kiểm soát tại ranh giới **không thuộc hợp đồng đang xác minh**, tránh mock chính provider endpoint cần kiểm tra.

### Song song hóa và những vấn đề khó thấy

Nếu hai provider verification cùng dùng `ORD-42`:

```text
Test A: setup ORD-42 = PAID
Test B: setup ORD-42 = PENDING
Test A: GET ORD-42 -> PENDING (fail)
```

Đây là **race condition của fixture**, không phải breaking change thật.

Cách xử lý:

- Không chạy đồng thời các interaction tranh chấp cùng ID/schema.
- Dùng provider state parameters để tạo ID khác nhau nếu hợp đồng/fixture cho phép.
- Tách tenant/schema/database cho mỗi worker.
- Xây dựng helper setup/cleanup theo khóa riêng và chính sách isolation phù hợp.
- Tránh cache toàn cục không được reset giữa các interaction.

## 15. Khi dữ liệu phải cố định, khi nào nên dùng dynamic value?

Với ví dụ `GET /orders/ORD-42`, ta biết ID, nên fixture cố định dễ hiểu. Nhưng một hệ thống có thể yêu cầu ID do database tự tạo.

Pact có khái niệm **provider state parameters** và, trong các đặc tả/phiên bản hỗ trợ, **provider state generators** để dùng giá trị phát sinh trong bước setup cho request hoặc expectation liên quan.

Ý tưởng:

```text
given: "a paid order has been created"

provider setup:
  - tạo đơn mới
  - nhận generated id
  - cung cấp id đó cho verifier theo cơ chế được hỗ trợ

request:
  GET /orders/{generatedId}
```

Cần phân biệt:

- **State parameters:** consumer gửi dữ liệu vào setup để provider biết cần tạo tình huống nào.
- **State handler return values:** provider có thể trả các giá trị động cho generator, theo API được phiên bản Pact hỗ trợ.
- **Matcher:** quy định các giá trị response được chấp nhận; không tự tạo ID.
- **Example:** giá trị mẫu giúp consumer test có một request/response cụ thể.

Không tự suy rằng chỉ cần `@State` trả về `Map` là Pact sẽ thay mọi chuỗi trong URL. Phải có generator/mapping đúng theo Pact spec và runtime; nếu chưa cần thiết, sử dụng ID fixture cố định và state setup xác định thường đơn giản, đáng tin hơn.

## 16. Provider state không làm contract bị phụ thuộc vào triển khai nội bộ

Consumer có thể hiểu nghiệp vụ là “đơn đã thanh toán”, trong khi provider triển khai bằng:

- Database row với `status = PAID`.
- Event store có sự kiện `PaymentCaptured`.
- Cache kết hợp external payment gateway.
- Một aggregate được tái dựng từ nhiều bảng.

Nếu Pact state chỉ tên `order is paid`, provider có thể thay đổi cấu trúc lưu trữ mà không cần consumer sửa contract. Đây là ưu điểm của **trạng thái mang ý nghĩa nghiệp vụ**.

Tuy nhiên, provider state handler phải chuẩn bị dữ liệu qua đường đủ đại diện cho hành vi production. Nếu dùng `@MockBean` để giả toàn bộ `OrderService` rồi kiểm tra controller trả dữ liệu hardcode, verification chỉ bảo vệ một phần rất hẹp của provider. Cách này có thể hợp lý trong một loại test, nhưng không thể đồng nhất với verification toàn bộ endpoint như khi chạy ứng dụng thật.

Nên ghi rõ trong tài liệu kỹ thuật của dự án mức hệ thống được khởi chạy và những dependency nào bị thay bởi test doubles.

## 17. Lỗi thiếu state và lỗi response khác nhau

Khi verification fail, cần phân biệt:

| Nhóm lỗi | Triệu chứng | Nguyên nhân điển hình |
|---|---|---|
| Không tìm thấy `@State` | Verifier báo không có state handler phù hợp | Chuỗi given khác annotation, method không được phát hiện |
| Setup ném exception | State setup thất bại trước request | Lỗi repository, fixture, parameter hoặc external dependency |
| Setup chạy nhưng request trả `404` | Dữ liệu không hiển thị với HTTP server | Chưa commit, sai ID, sai schema/database hoặc cache |
| Response `200` nhưng body sai | Provider không đáp ứng contract | DTO, serializer, business logic hoặc matching rules |
| Test lúc pass lúc fail | Fixture phụ thuộc race/time/shared data | Thiếu isolation/cleanup |
| Verifier kết nối thất bại | Không gửi được request tới provider | Sai `HttpTestTarget`, port, protocol hoặc service chưa ready |
| Không có interaction nào được xác minh | Pact source/provider name/selector sai | Pipeline tưởng thành công vì không có test thực |
| State setup thành công nhưng dùng nhầm mock provider | Target trỏ vào stub | Không kiểm tra ứng dụng provider thật |

Một số phiên bản có tùy chọn bỏ qua việc thiếu state handler hoặc cấu hình state change riêng. **Đừng bật chế độ bỏ qua một cách tùy tiện** chỉ để test xanh: nó có thể biến một tình huống cần fixture thành một request dựa trên dữ liệu tình cờ.

### Quy trình điều tra đề xuất

1. Xác định interaction và chuỗi `given` trong Pact file.
2. Kiểm tra method `@State` khớp tên, được đăng ký và thực sự chạy.
3. Kiểm tra parameters và kết quả setup.
4. Xác minh provider HTTP instance nhận được fixture đã tạo.
5. Chỉ sau đó so request/response thực với matching rules của Pact.
6. Nếu thất bại do hợp đồng thay đổi, xác định consumer nào bị ảnh hưởng thay vì sửa fixture để che lỗi.

## 18. Chuỗi `given` thường có nhiều biến thể và cần quản trị

Một nhóm có thể dần tạo ra:

```text
order exists
an order exists
there is an order
a paid order exists
paid order available
the order is paid
```

Những tên này dễ trùng nghĩa nhưng không trùng chuỗi, khiến provider phải hỗ trợ hàng loạt method có cùng logic. Tên state là **giao diện phối hợp giữa các đội** nên cần quy ước.

Một số gợi ý:

- Dùng ngôn ngữ nghiệp vụ: `a paid order exists`.
- Ưu tiên ổn định: không đổi wording chỉ vì thích cách diễn đạt khác.
- Tham số hóa dữ liệu thay đổi: `an order exists with status`.
- Tránh nhét toàn bộ request/response mẫu vào tên.
- Nếu nhiều consumer cùng dùng trạng thái, tái sử dụng tên và cùng định nghĩa semantics.
- Nếu thay đổi ý nghĩa của state, review tác động đến các Pact versions đang được verify.

Có thể tạo các helper nội bộ cho nhiều state handlers gọi cùng một fixture service, nhưng **đừng đồng nhất tên state khác semantics** chỉ vì chúng cùng đụng vào bảng orders.

## 19. Đổi state name hoặc meaning có phải breaking change?

Giả sử consumer Pact hiện tại có:

```java
.given("order ORD-42 is paid")
```

Provider chỉ có:

```java
@State("order ORD-42 is paid")
```

Consumer đổi thành `given("paid order exists")` và publish version mới, trong khi provider chưa cập nhật handler. Provider verification có thể fail vì không tìm được state. Đây là **đứt gãy trong giao thức kiểm thử giữa consumer và provider**, không nhất thiết là API production bị hỏng.

Cách xử lý:

1. Đồng bộ tên state/parameters mới với đội provider.
2. Trong giai đoạn chuyển đổi, provider có thể hỗ trợ cả hai tên và gọi cùng fixture helper nếu semantics tương đương.
3. Chạy provider verification cho các Pact versions liên quan.
4. Chỉ bỏ handler cũ khi không còn contract cần nó trong tập phiên bản triển khai/quy trình kiểm tra.

Cũng cần lưu ý: **sửa tên state để test pass không chứng minh response tương thích**. Khi state được chuẩn bị đúng, Pact vẫn phải xác minh HTTP behavior.

## 20. Provider state và các trạng thái bảo mật

Một số tương tác yêu cầu phân quyền:

```text
Given: customer CUS-7 owns order ORD-42
When:  GET /orders/ORD-42 with valid customer credentials
Then: 200
```

hoặc:

```text
Given: customer CUS-9 does not own order ORD-42
When:  GET /orders/ORD-42 with CUS-9 credentials
Then: 403 (theo API contract)
```

Phía provider cần chuẩn bị **dữ liệu quyền sở hữu** và một chiến lược test authentication phù hợp. State setup không được lén cấp quyền quá rộng rồi biến mọi request thành `200`.

- Token trong Pact file nên là token test hoặc giá trị giả phù hợp, không phải credential thật.
- Nếu sử dụng mock authentication tại security boundary, cần ghi rõ lớp bảo vệ nào thực sự được kiểm chứng.
- `@State` tạo ngữ cảnh dữ liệu; header, bearer token và HTTP response vẫn thuộc request/response verification.
- Kiểm thử quyền truy cập toàn diện có thể cần security/component tests ngoài Pact.

Một provider state định nghĩa “người dùng có quyền” không tự khẳng định authorization logic đúng nếu test đã tắt toàn bộ security filter.

## 21. Liên hệ với message-based Pact

Pact còn hỗ trợ **asynchronous message contracts**. Với message Pact, consumer cũng có thể mô tả điều kiện bằng `given(...)`. Khi provider verification chạy, phía provider chuẩn bị state rồi tạo **message payload và metadata** để verifier so khớp.

Khác biệt chủ yếu:

| Khía cạnh | HTTP Pact | Message Pact |
|---|---|---|
| Sau `@State` | Verifier gửi request tới HTTP provider | Verifier yêu cầu provider sinh message tương ứng |
| Đầu ra cần so | HTTP status, headers, body | Message contents và metadata theo contract |
| Target | HTTP/HTTPS target hoặc cơ chế test tương ứng | Message test target/provider method/plugin tùy công cụ |
| Có tự chứng minh giao tiếp thật qua broker không? | Không liên quan | **Không**, cần thêm broker/adapter integration test khi cần |

Không nên lấy message state handler để mặc định thay cho HTTP handler nếu hai đường xác minh sử dụng target và lifecycle khác nhau. Ý nghĩa cốt lõi của `given` vẫn là **chuẩn bị hoàn cảnh provider có thể tạo ra tương tác mong đợi**.

## 22. Tích hợp Pact Broker và CI/CD

Quy trình mẫu:

```mermaid
flowchart TD
    A["Consumer viết given + interaction"] --> B["Consumer Pact test với MockServer"]
    B --> C["Sinh Pact file"]
    C --> D["Publish consumer version lên Broker"]
    D --> E["Pact Broker"]
    F["Build provider version"] --> G["Khởi động provider + test database"]
    E --> H["Provider verifier tải Pact"]
    G --> H
    H --> I["@State tạo dữ liệu theo interaction"]
    I --> J["Verifier gửi HTTP request tới provider thật"]
    J --> K["So response với matching rules"]
    K --> L["Publish verification theo provider version"]
    L --> E
    E --> M["Kiểm tra tương thích trước deploy"]
```

**Consumer pipeline** nên:

- Chạy mã HTTP client thật với Pact mock server.
- Tạo và publish Pact kèm consumer version xác định.
- Tránh đưa dữ liệu nhạy cảm vào giá trị mẫu hay state parameters.

**Provider pipeline** nên:

- Lấy các Pact liên quan, không chỉ một file snapshot tùy tiện.
- Khởi chạy đúng provider build và test database.
- Cấu hình target HTTP/HTTPS phù hợp.
- Thực thi các state handlers trên fixture cô lập.
- Chạy verification và publish kết quả với provider version xác định.
- Không xem `BUILD SUCCESS` khi không chạy interaction nào là bằng chứng tương thích.

**Pact Broker** lưu Pact, trạng thái verification và mối liên hệ phiên bản để hỗ trợ quyết định triển khai. Nó không tự setup database provider. Các cơ chế như `can-i-deploy` chỉ hữu ích khi dữ liệu version/verification được publish đầy đủ và đúng với môi trường mục tiêu.

## 23. Liên hệ Spring Cloud Contract

Spring Cloud Contract (SCC) cũng cho phép mô tả điều kiện đầu vào của provider và sinh test/stub từ contract DSL, nhưng **cú pháp và cơ chế setup không giống Pact `given(...)`/`@State`**.

- Trong Pact, consumer có thể khai báo provider state bằng `given(...)`, provider thực hiện handler `@State` khi verify.
- Trong SCC, đội dùng SCC tổ chức fixture, base test class, test mode và generated provider tests theo thiết kế của SCC.
- Cả hai cần dữ liệu test có thể lặp lại và response thực đáp ứng hợp đồng.
- Stub được consumer dùng không phải bằng chứng rằng provider thật đã xác minh thành công.
- Không được sao chép annotation Pact `@State` vào SCC và kỳ vọng generated tests tự hiểu nó.

Điểm tương đồng là **phân tách ví dụ kiểm thử, tiền điều kiện và hành vi provider**, không nhất thiết là cùng một API.

## 24. Bài tập tình huống: hai interaction, hai trạng thái

`checkout-service` cần kiểm tra hai hành vi của `order-service`:

**Tình huống A:** Đơn `ORD-21` tồn tại, đã thanh toán; GET trả `200` và `status=PAID`.

**Tình huống B:** Đơn `ORD-99` không tồn tại; GET trả `404`.

### Thiết kế `given`

```java
// Interaction A:
.given("order ORD-21 is paid")
.path("/orders/ORD-21")
.method("GET")
.willRespondWith()
.status(200)

// Interaction B:
.given("order ORD-99 does not exist")
.path("/orders/ORD-99")
.method("GET")
.willRespondWith()
.status(404)
```

Đây là **các đoạn DSL rút gọn** để thấy state/request/response; cần đặt vào builder hoàn chỉnh và bổ sung body/header/matcher theo API.

### Thiết kế provider handlers

```java
@State("order ORD-21 is paid")
void preparePaid() {
    fixture.ensurePaidOrder("ORD-21", 300000L, "VND");
}

@State("order ORD-99 does not exist")
void prepareMissing() {
    fixture.ensureOrderAbsent("ORD-99");
}
```

### Kiểm tra từng câu hỏi

**Câu 1.** Nếu `@State("order ORD-21 is paid")` không chạy vì tên sai, response `404` có chứng minh endpoint bị hỏng không?  
**Không.** Cần sửa state setup trước khi kết luận có breaking change.

**Câu 2.** Tại sao tình huống B vẫn cần handler dù không tạo bản ghi?  
Vì phải đảm bảo `ORD-99` **không tồn tại**, thay vì phụ thuộc vào dữ liệu tình cờ.

**Câu 3.** Consumer có nên trực tiếp biết rằng provider dùng bảng `orders` để setup không?  
**Không cần.** Consumer mô tả hoàn cảnh nghiệp vụ, provider tự chọn cách tạo dữ liệu.

**Câu 4.** `@State` chuẩn bị đơn đúng rồi nhưng response trả `"amount"` thay vì `"totalAmount"`. Test nên pass không?  
**Không**, nếu Pact yêu cầu `totalAmount`. Setup và so response là hai bước độc lập.

**Câu 5.** Có thể chạy A và B song song trong cùng database không?  
Có thể nếu fixture và ID được cô lập; nhưng cần kiểm tra các thao tác reset/cache để chúng không ảnh hưởng lẫn nhau.

**Câu 6.** Cần kiểm tra gì khi publish kết quả?  
Provider version được xác minh, các Pact/consumer versions liên quan, số interaction thực chạy và trạng thái kết quả.

## 25. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Khai báo `given` nhưng không có `@State` tương ứng | Verifier thiếu setup hoặc fail | Thêm handler đúng tên, bảo đảm được phát hiện |
| Chỉ dùng data seed cũ không reset | Test chập chờn | Fixture idempotent và cô lập |
| Coi `@State` là assertion | Bỏ qua lỗi HTTP response | Luôn chạy `verifyInteraction()` |
| Mock chính controller đang verify | Không bảo vệ endpoint thật | Chạy ứng dụng thật, giới hạn mock ở dependency ngoài phạm vi |
| Nhồi SQL table name vào given | Consumer phụ thuộc triển khai provider | Dùng tên state mang nghĩa nghiệp vụ |
| Không commit data setup cho server thread | Provider GET không nhìn thấy fixture | Xác định transaction và visibility |
| Quên teardown/cleanup | Rò dữ liệu sang interaction khác | Reset fixture và cleanup có kiểm soát |
| Handler tạo ID động nhưng Pact request dùng ID cố định | Request trả `404` | Dùng ID xác định hoặc generator hợp lệ |
| Dùng một ID chung cho mọi job CI | Race condition | Tách database/schema/ID hoặc điều phối tuần tự |
| Xóa `given` để tránh state not found | Test phụ thuộc trạng thái ngoài ý muốn | Sửa tên/handler/state parameters |
| Đổi provider state name mà không phối hợp | Provider verification fail khi nhận Pact mới | Quản lý tên state như giao diện test liên đội |
| Chỉ xác minh một consumer | Bỏ lọt nhu cầu consumer khác | Chạy tập Pact liên quan đến các phiên bản thực tế |
| Provider verification trỏ vào Pact MockServer | Pass giả với stub | Cấu hình HTTP target tới provider thật |
| Build pass nhưng zero interaction | Thiếu bằng chứng tương thích | Theo dõi test count và nguồn Pact |
| Đánh dấu deploy an toàn trước khi publish result | Broker không có verification đúng version | Publish và kiểm tra phiên bản cụ thể |

## 26. Checklist trước khi đưa provider states vào CI

- [ ] Tên `given` trong consumer Pact có ý nghĩa nghiệp vụ, rõ ràng và ổn định.
- [ ] Provider có `@State` tương ứng, framework thực sự phát hiện và thực thi được.
- [ ] Nếu dùng state parameters, key/kiểu/giá trị được thỏa thuận và handler xác thực đầu vào.
- [ ] Mỗi state chuẩn bị chính xác dữ liệu cần thiết, kể cả trạng thái **không có bản ghi**.
- [ ] Setup idempotent, độc lập với dữ liệu trước đó và an toàn khi chạy lại.
- [ ] Có chiến lược cleanup/reset cho database, cache và tài nguyên bên ngoài.
- [ ] Transaction/flush/commit bảo đảm HTTP provider nhìn thấy dữ liệu setup.
- [ ] Các test chạy song song không tranh chấp fixture/ID/schema.
- [ ] Không tắt security hoặc mock controller làm mất phạm vi kiểm thử mà không chủ ý.
- [ ] `PactVerificationContext` trỏ tới ứng dụng provider thật đúng version.
- [ ] `@TestTemplate` và `verifyInteraction()` thực sự được chạy với Pact liên quan.
- [ ] Khi test fail, phân biệt lỗi thiếu state, setup dữ liệu, target và matching rules.
- [ ] Consumer Pact và provider verification được publish với các version cụ thể lên Broker nếu dùng Broker.
- [ ] CI dựa vào bằng chứng tương thích đúng tổ hợp version, không chỉ dựa vào trạng thái build.
- [ ] Những ràng buộc nghiệp vụ ngoài Pact matching rules có test component/integration riêng khi cần.

**Ghi nhớ:** `given(...)` là **lời mô tả tiền điều kiện từ phía consumer**, còn `@State(...)` là **cách provider biến lời mô tả đó thành dữ liệu thực trong môi trường kiểm thử**. Hai bên phối hợp qua tên state và tham số, không qua cấu trúc database nội bộ. Khi state được thiết lập có thể lặp lại, Pact verifier mới có thể gửi request đến provider thật và xác định liệu hành vi HTTP có tương thích với consumer hay không. Cô lập dữ liệu, quản lý phiên bản hợp đồng và tích hợp Pact Broker/CI/CD giúp kết quả ấy đủ đáng tin cho quá trình triển khai.
