# Trạng thái provider (provider state) là tiền điều kiện gì?

Trong kiểm thử hợp đồng (*contract testing*) với Pact, một tương tác HTTP thường được diễn đạt theo dạng **Given – When – Then**: *với một trạng thái ban đầu nhất định của provider, khi consumer gửi request, provider phải trả response phù hợp hợp đồng*. Phần **Given** chính là **provider state**.

**Provider state là tên của một tiền điều kiện trong môi trường provider cần được thiết lập trước khi xác minh một tương tác Pact.** Ví dụ: “đơn hàng `O-700` tồn tại”, “khách hàng `C-404` không tồn tại” hoặc “sản phẩm `SKU-01` đã hết hàng”. Nó **không** phải một HTTP request, một response giả lập hay mệnh lệnh buộc consumer phải khởi tạo dữ liệu. Mục đích của state là bảo đảm verifier có thể đưa provider vào đúng tình huống nghiệp vụ để kiểm tra lời hứa API.

Bài học thuộc phần **Trạng thái provider** trong chương trình thực hành kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Ta sẽ làm rõ khái niệm, chỉ ra lúc nào state được sử dụng, viết `given(...)` ở consumer và `@State` ở Spring provider, tổ chức dữ liệu độc lập, xử lý ID động, rồi đưa kết quả xác minh vào CI/CD.

## 1. Provider state giải quyết vấn đề gì?

Giả sử `checkout-app` (consumer) gọi `order-service` (provider) để đọc đơn hàng:

```http
GET /orders/O-700 HTTP/1.1
Accept: application/json
```

Consumer kỳ vọng:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "O-700",
  "status": "CREATED"
}
```

Nếu trong cơ sở dữ liệu test **không có đơn `O-700`**, một `order-service` đúng vẫn phải trả `404 Not Found`. Verifier nhìn thấy `404` và báo Pact không khớp với `200`. Tuy nhiên, đó chưa chắc là thay đổi phá vỡ tích hợp; rất có thể **tiền điều kiện của tình huống chưa được chuẩn bị**.

Provider state giúp giải quyết bài toán này:

```text
Given:  an order O-700 exists
When:   GET /orders/O-700
Then:   200 OK + JSON {orderId: "O-700", status: "CREATED"}
```

Trước khi verifier gửi GET, ứng dụng provider phải ở trạng thái cho phép request đi vào **nhánh “tìm thấy đơn”**. Đó là trách nhiệm của provider state handler và fixture ở phía provider.

Nếu muốn kiểm tra nhánh không tìm thấy, cần một tiền điều kiện **khác**:

```text
Given:  order O-404 does not exist
When:   GET /orders/O-404
Then:   404 Not Found + mã lỗi ORDER_NOT_FOUND
```

Vì vậy, provider state **không định nghĩa toàn bộ hợp đồng**. Nó mô tả phần hoàn cảnh cần thiết để request trong Pact có ý nghĩa. Request, response và matching rules vẫn là những phần riêng của interaction.

## 2. Phân biệt provider state với những khái niệm dễ nhầm

| Khái niệm | Nằm ở đâu? | Trả lời câu hỏi nào? | Ví dụ |
|---|---|---|---|
| **Provider state** | Metadata của interaction và setup phía provider | *Hệ thống cần ở trạng thái gì trước request?* | “`O-700` đã tồn tại” |
| **HTTP request** | Pact interaction, được consumer gửi | *Consumer sẽ gọi API như thế nào?* | `GET /orders/O-700` |
| **Expected response** | Pact interaction | *Consumer cần provider trả gì?* | `200` và JSON đơn hàng |
| **Matching rules** | Pact interaction | *Giá trị response nào được chấp nhận?* | `orderId` là chuỗi, `status` bằng `CREATED` |
| **Fixture** | Mã setup/database/test helper của provider | *Làm thế nào tạo trạng thái đó?* | Insert order vào database test |
| **Consumer mock server** | Consumer contract test | *Làm sao thử client mà không cần provider chạy?* | Pact mock server trả response mẫu |

Một provider state có thể được triển khai bằng nhiều cách: insert dữ liệu, thiết lập quyền tài khoản, tạo một bản ghi với trạng thái nghiệp vụ, reset cache hoặc chuẩn bị phản hồi từ dịch vụ phụ thuộc trong môi trường test. **Tên state là ngữ nghĩa nghiệp vụ**, không phải tên bảng SQL hay tên helper.

Việc đặt tên có ý nghĩa giúp consumer không cần biết provider dùng PostgreSQL, JPA, Redis hay một cơ chế lưu trữ khác. Consumer nói *điều kiện cần*, provider tự quyết định *cách thiết lập điều kiện đó*.

## 3. Vòng đời: state được dùng khi nào?

Pact có hai giai đoạn cần phân biệt:

```mermaid
flowchart TD
    A[Consumer định nghĩa given + request + response]
    B[Consumer test gọi client thật vào Pact mock server]
    C[Pact file sinh ra chứa tên provider state]
    D[Provider verifier đọc Pact local hoặc từ Broker]
    E[Verifier gọi state handler tương ứng]
    F[Fixture chuẩn bị dữ liệu provider]
    G[Verifier gửi HTTP đến Spring provider đang chạy]
    H[Verifier so status, header, body với Pact]
    A --> B --> C --> D --> E --> F --> G --> H
```

### Giai đoạn consumer test

Consumer khai báo state bằng `given(...)` trong Pact Java DSL. Ví dụ `given("an order O-700 exists")` **không làm Pact mock server ghi dữ liệu vào database của `order-service`**. Mock server mô phỏng HTTP response đã mô tả, còn consumer test kiểm tra **client thực của consumer** có gửi đúng request và xử lý response được không.

### Giai đoạn provider verification

Provider verifier đọc Pact, tìm tên provider state của interaction, gọi handler đã đăng ký, sau đó gửi request thật lên provider. Nếu setup không tạo đúng dữ liệu hoặc ứng dụng không thấy dữ liệu đó, verification có thể thất bại mặc dù request/response định nghĩa hợp lý.

### Pact Broker giữ vai trò nào?

**Pact Broker lưu hợp đồng, các phiên bản consumer/provider và kết quả xác minh.** Broker không phải nơi chạy `@State`, không tự insert đơn hàng và không thay thế database test. Handler chạy trong môi trường của **provider verification** dù Pact được tải từ Broker hay thư mục local.

## 4. Những tiền điều kiện nào nên trở thành provider state?

Provider state phù hợp khi **cùng một request hoặc cùng một endpoint có thể dẫn đến kết quả khác nhau tùy dữ liệu và quyền trong provider**.

| Tương tác cần xác minh | Provider state nên mô tả | Request | Expected response minh họa |
|---|---|---|---|
| Đọc đơn có sẵn | `an order O-700 exists` | `GET /orders/O-700` | `200` + thông tin đơn |
| Đọc đơn không tồn tại | `order O-404 does not exist` | `GET /orders/O-404` | `404` + `ORDER_NOT_FOUND` |
| Tạo đơn khi đủ hàng | `customer C-101 exists and SKU-01 has stock` | `POST /orders` | `201` + mã đơn |
| Tạo đơn khi hết hàng | `SKU-01 has no stock` | `POST /orders` | `409` + `OUT_OF_STOCK` |
| Hủy đơn đã giao | `order O-701 has been shipped` | `POST /orders/O-701/cancel` | Mã lỗi theo quy ước API |
| Lấy dữ liệu cần quyền | `user U-10 can view order O-700` | `GET /orders/O-700` kèm auth phù hợp | `200` hoặc response đã thống nhất |

Những expected response trong bảng chỉ là **quy ước ví dụ**. Một API có thể chọn status khác; hợp đồng phải mô tả đúng giao ước đã thống nhất với consumer.

Không nhất thiết interaction nào cũng cần provider state. Ví dụ một endpoint `GET /health` thuần túy trả status không phụ thuộc dữ liệu có thể không có `given`. Đừng tạo state giả để tăng số lượng annotation; mục đích của state là mô tả tiền điều kiện **thực sự ảnh hưởng hành vi**.

## 5. Viết `given(...)` ở consumer bằng Pact Java DSL

Đầu consumer định nghĩa tương tác: request phải phù hợp với những gì `checkout-app` thực sự gửi và response phải phù hợp với những gì client cần đọc.

```java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;

@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact getExistingOrder(PactDslWithProvider pact) {
    return pact
        .given("an order O-700 exists")
        .uponReceiving("get an existing order")
            .method("GET")
            .path("/orders/O-700")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("orderId", "O-700")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

Đây là **phương thức khai báo Pact** theo phong cách Pact JVM, không phải toàn bộ lớp test có thể chạy ngay. Một consumer test JUnit 5 còn phải có Pact extension, Pact mock server và lời gọi tới **HTTP client thật** của checkout. Ví dụ:

```java
@Test
@PactTestFor(pactMethod = "getExistingOrder")
void canReadAnExistingOrder(MockServer mockServer) {
    OrderClient client = new OrderClient(
        RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build());

    OrderResponse response = client.findById("O-700");

    assertEquals("O-700", response.orderId());
    assertEquals("CREATED", response.status());
}
```

Ví dụ giả định `OrderClient.findById` là phương thức production gửi `GET /orders/{id}` và giải mã JSON, không phải đoạn HTTP viết lại riêng cho test. Cần bổ sung lớp test với `PactConsumerTestExt`, import, dependency và cấu hình JSON/HTTP client phù hợp; `RestClient` yêu cầu phiên bản Spring hỗ trợ API này. Nếu dự án dùng WebClient/Feign/RestTemplate, nên kiểm thử **adapter mà production sử dụng**.

Hai dòng có chức năng tách biệt:

- `given("an order O-700 exists")` **đặt tên điều kiện nền** dành cho phía provider.
- `uponReceiving("get an existing order")` **mô tả hành vi request** để người đọc báo cáo hiểu interaction nào đang được xác minh.

`given` không tự kích hoạt callback trên mock server. Nó được lưu vào Pact như thông tin để provider verifier sử dụng sau này.

## 6. Hiện thực `@State` ở provider Spring Boot

Phía provider cần đăng ký một handler có tên khớp state từ Pact. Ví dụ kiểm thử Pact JVM JUnit 5 chạy trên HTTP server Spring Boot:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactFolder("src/test/resources/pacts")
class OrderProviderContractTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("an order O-700 exists")
    void existingOrder() {
        fixture.resetOrders();
        fixture.insertOrder("O-700", "CREATED");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Giải thích:

1. `@Provider("order-service")` phải khớp tên provider trong Pact.
2. `@PactFolder(...)` nạp Pact từ nguồn cục bộ. Nếu dùng Pact Broker, chọn cấu hình nguồn Broker tương ứng; **logic provider state không thay đổi**.
3. `RANDOM_PORT` và `HttpTestTarget` đảm bảo verifier gửi request tới **ứng dụng Spring thật** mà test đã khởi động.
4. `@State("an order O-700 exists")` khớp tên `given` và chạy setup trước khi interaction tương ứng được xác minh.
5. `fixture.resetOrders()` và `fixture.insertOrder(...)` là mã ví dụ của dự án, **không phải API Pact**. Chúng chuẩn bị tiền điều kiện.
6. `@TestTemplate` với `PactVerificationInvocationContextProvider` cho JUnit/Pact tạo lượt xác minh theo interactions, còn `context.verifyInteraction()` thực thi kiểm tra HTTP.

Ví dụ chỉ minh họa cấu trúc; muốn dùng trong repository thật phải cài Pact provider JUnit 5, Spring Boot Test và fixture/database riêng, cấu hình build, import và cách khởi động phụ thuộc theo phiên bản. Đừng dùng địa chỉ máy chủ production hoặc database thật trong provider verification.

### State handler cần bảo đảm kết quả, không chỉ chạy câu lệnh

Nếu `fixture.insertOrder("O-700", "CREATED")` trả thành công nhưng HTTP server kết nối tới **database khác**, verifier vẫn nhận `404`. Nếu transaction chưa commit, request trên luồng/transaction server khác cũng có thể không nhìn thấy dữ liệu. Do đó điều cần kiểm tra là **trạng thái provider đã sẵn sàng tại thời điểm request đến**, không đơn thuần là phương thức setup đã được gọi.

## 7. Định nghĩa state cho trường hợp không tồn tại hoặc lỗi nghiệp vụ

State cho trường hợp “không có dữ liệu” cũng là một **tiền điều kiện chủ động**: phải bảo đảm bản ghi thực sự không tồn tại. Không nên chỉ bỏ qua việc insert rồi hy vọng database test trống.

Ví dụ provider có hai state độc lập:

```java
@State("an order O-700 exists")
void existingOrder() {
    fixture.resetOrders();
    fixture.insertOrder("O-700", "CREATED");
}

@State("order O-404 does not exist")
void missingOrder() {
    fixture.resetOrders();
    fixture.ensureOrderAbsent("O-404");
}
```

Consumer định nghĩa interaction lỗi độc lập:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact getMissingOrder(PactDslWithProvider pact) {
    return pact
        .given("order O-404 does not exist")
        .uponReceiving("get a missing order")
            .method("GET")
            .path("/orders/O-404")
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "ORDER_NOT_FOUND"))
        .toPact();
}
```

Hai state trên không chia sẻ giả định rằng một interaction phải chạy trước interaction khác. Với các trường hợp tồn kho, quyền truy cập hoặc trạng thái hủy đơn, áp dụng cùng nguyên tắc: mỗi state cần đưa provider vào **tình huống nghiệp vụ có thể tái hiện**, với đúng tài nguyên và quyền liên quan.

Nếu muốn kiểm tra sự kiện phụ như gửi thông báo sau khi xóa, đó có thể là kiểm thử nghiệp vụ/tích hợp bổ sung. Pact HTTP interaction chủ yếu xác minh request/response tại ranh giới; provider state không tự biến toàn bộ side effect thành một phần của hợp đồng đã được xác minh.

## 8. Provider state khác “test setup” thông thường ở đâu?

Trong unit test, ta thường gọi `@BeforeEach` hoặc tạo fixture cho mọi test. Provider state cũng chuẩn bị dữ liệu, nhưng có **quan hệ trực tiếp với từng interaction do consumer mô tả**.

| Cơ chế | Thời điểm/điều kiện chạy | Mục đích phù hợp |
|---|---|---|
| `@BeforeEach` của JUnit | Trước lượt test/template invocation | Thiết lập HTTP target, cấu hình chung |
| `@State("...")` của Pact | Khi verifier xử lý interaction có state trùng tên | Đưa provider vào tiền điều kiện nghiệp vụ cụ thể |
| Helper/fixture | Khi được test hoặc handler gọi | Tạo/xóa dữ liệu, thiết lập quyền hoặc phụ thuộc |
| Setup container/application | Trước suite hoặc theo vòng đời môi trường | Khởi động DB, message broker, Spring app |

Không nên viết tất cả state logic trong `@BeforeEach` rồi buộc mọi interaction cùng nhìn một tập dữ liệu khổng lồ. Điều đó khiến test phụ thuộc thứ tự, khó biết fixture nào liên quan đến tương tác nào và khó chạy song song. `@BeforeEach` hợp lý cho cấu hình chung; **`@State` diễn đạt setup có ý nghĩa theo tình huống**.

Tuy nhiên, mỗi state không bắt buộc phải có một cơ sở dữ liệu riêng. Có thể tái sử dụng helper/fixture giữa nhiều handler, miễn **kết quả trạng thái của từng interaction là độc lập** và không phụ thuộc dữ liệu rò rỉ từ interaction khác.

## 9. State có tham số và giá trị được sinh động

Khi có nhiều trường hợp gần giống nhau, việc đặt state name chứa ID cố định như `an order O-700 exists` đôi khi khó mở rộng. Pact specification và Pact JVM ở những phiên bản phù hợp có thể hỗ trợ **provider state parameters** hoặc **Provider State generator**, nhưng đây là hai khái niệm riêng.

### Provider state parameters

Một state có thể được mô tả theo ý nghĩa với tham số, ví dụ:

```json
{
  "name": "an order with status exists",
  "params": {
    "orderId": "O-700",
    "status": "CREATED"
  }
}
```

Đây là **biểu diễn khái niệm** của một state trong Pact, không phải cấu trúc file đầy đủ. Khi verifier hỗ trợ truyền tham số, handler có thể nhận chúng để setup:

```java
@State("an order with status exists")
void orderWithStatus(Map<String, Object> params) {
    String orderId = (String) params.get("orderId");
    String status = (String) params.get("status");

    fixture.resetOrders();
    fixture.insertOrder(orderId, status);
}
```

Việc khai báo tham số ở consumer Java DSL và hỗ trợ chữ ký callback phụ thuộc phiên bản Pact JVM; cần đối chiếu tài liệu dự án đang dùng. Consumer **chỉ mô tả điều kiện**, còn provider tự chuẩn bị.

### Provider State generator

Trường hợp khác là **provider không biết trước ID** vì database tự sinh. Khi handler tạo đơn và nhận ID thực, nó có thể trả Map để generator sử dụng:

```java
@State("an existing order is available")
Map<String, Object> createOrderAndReturnId() {
    fixture.resetOrders();
    Order order = fixture.insertOrderWithGeneratedId("CREATED");
    return Map.of("orderId", order.getId());
}
```

Với Pact DSL/specification hỗ trợ generator, request path có thể tham chiếu biểu thức `${orderId}`. Consumer test dùng một **example** như `O-EXAMPLE` để gọi mock server, còn provider verifier thay biểu thức bằng ID thật được trả về từ state. Điều này giúp test không cần hard-code ID database hoặc dựa vào interaction trước để tạo đơn.

**Phân biệt ba thứ:**

- *State parameters* cung cấp đầu vào để handler biết cần tạo tình huống nào.
- *Provider State generator* sử dụng kết quả do handler trả về để thay giá trị trong tương tác ở những vị trí được hỗ trợ.
- *Matching rules* quyết định giá trị response nào là hợp lệ; generator không mặc nhiên kiểm tra được kiểu/định dạng ID hoặc quan hệ nghiệp vụ nếu hợp đồng chưa mô tả.

Không đặt chuỗi `${orderId}` vào request bình thường rồi mặc định nó sẽ được thay: cần **generator metadata** được tạo bởi DSL hỗ trợ và phải được verifier hiểu.

## 10. Cách tổ chức state để cô lập và lặp lại được

Provider verification đáng tin không đòi dữ liệu cố định vĩnh viễn; nó đòi **tiền điều kiện có thể tái lập** mỗi lần tương tác chạy.

1. **Mỗi interaction tự đủ dữ liệu.** State của `GET /orders/O-700` không phụ thuộc một bài test POST tạo đơn đã chạy trước.
2. **Reset hoặc cô lập dữ liệu có chủ đích.** Có thể dùng schema riêng, database test, Testcontainers hoặc fixture theo từng lần xác minh; tránh xóa nhầm dữ liệu của test chạy song song.
3. **Quản lý transaction và commit.** HTTP request có thể xử lý ở transaction/luồng khác với mã `@State`; cần đảm bảo dữ liệu nhìn thấy được.
4. **Chú ý phụ thuộc ngoài provider.** Nếu service gọi inventory/payment, có thể dùng test double có kiểm soát để tái tạo trạng thái tương ứng mà không phụ thuộc hệ thống thật không ổn định.
5. **Giữ setup ngắn, có ý nghĩa và idempotent khi khả thi.** Gọi lại state handler với cùng tiền điều kiện không nên làm môi trường mất ổn định.
6. **Không dùng thời gian thực hoặc random không kiểm soát để quyết định kết quả** khi chúng không phải điều consumer cần xác minh; dùng clock/seed test hoặc matcher phù hợp.
7. **Dọn dẹp đúng phạm vi.** Tùy phiên bản Pact JVM có thể có cơ chế teardown state sau tương tác. Dù dùng callback teardown hay fixture cleanup, phải tránh làm mất dữ liệu của các verification chạy đồng thời.

Ví dụ hệ thống dùng cơ sở dữ liệu chung: `fixture.resetOrders()` xóa toàn bộ bảng có thể phù hợp trong database test độc lập, nhưng **không phù hợp** nếu nhiều worker cùng dùng bảng đó. Khi chạy song song, ưu tiên cô lập schema/container hoặc tạo namespace dữ liệu riêng, rồi cleanup chính xác những gì tương tác đã tạo.

### Nên setup bằng HTTP hay trực tiếp database?

Cả hai có thể hợp lý theo kiến trúc test:

- **Trực tiếp bằng repository/fixture** giúp tạo dữ liệu nhanh và kiểm soát trạng thái chính xác; cần nhất quán với ràng buộc nghiệp vụ và transaction.
- **Qua API/command nội bộ dành cho test** có thể tái sử dụng quy tắc tạo dữ liệu, nhưng phải tránh biến setup thành một bài tích hợp dài dễ lỗi.

Không bắt buộc state handler phải gửi request HTTP. Và **không nên dùng chính Pact interaction khác để chuẩn bị trạng thái** vì điều đó phá vỡ tính độc lập giữa các tương tác.

## 11. Những lỗi điển hình liên quan provider state

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Pact kỳ vọng `200` nhưng provider trả `404` | State không tạo bản ghi, tạo sai ID hoặc dữ liệu chưa commit | Xem tên state, fixture, database thực của HTTP server |
| Verifier không tìm được state handler | `given` và `@State` khác tên, handler chưa đăng ký | So tên chính xác và cấu hình Pact provider JUnit |
| Test chỉ qua khi chạy cả suite | Dữ liệu rò rỉ từ interaction trước | Tự setup toàn bộ tiền điều kiện mỗi interaction |
| Test lúc qua lúc không | State dùng dữ liệu chung, chạy song song hoặc phụ thuộc thời gian | Cô lập dữ liệu, kiểm soát clock và cleanup |
| State “không tồn tại” thỉnh thoảng trả `200` | Có bản ghi cũ chưa xóa hoặc namespace dữ liệu dùng chung | Chủ động xác minh tài nguyên không tồn tại |
| Consumer mock test qua nhưng provider verification lỗi | Mock không chạy state handler; provider thực thiếu setup hoặc API đổi | Kiểm tra state ở phía provider rồi đối chiếu response thực |
| Verifier gửi ID mẫu thay vì ID do DB sinh | Generator không khai báo/không hỗ trợ, key Map sai | Kiểm tra metadata generator, state callback và Pact JVM version |
| State handler thành công nhưng provider vẫn trả sai | Gọi nhầm server, sai port/base path hoặc phụ thuộc ngoài không ổn định | Kiểm tra `HttpTestTarget` và môi trường của provider |
| Không có interaction nào được xác minh | Pact source/selector/provider name sai hoặc JUnit test không chạy | Kiểm tra Pact discovery và số lượt verification thực tế |

Khi gặp thất bại, nên phân loại theo thứ tự: **(1)** đã nạp đúng Pact chưa, **(2)** handler được gọi chưa, **(3)** tiền điều kiện đã hiện diện với provider thực chưa, **(4)** request/response có phá vỡ hợp đồng không. Điều này tránh sửa nghiệp vụ provider để che lỗi setup test.

## 12. Provider state, Spring Cloud Contract và quản lý phiên bản

**Pact** dùng tên `given` trong hợp đồng để kết nối tới callback `@State` khi provider verification. **Spring Cloud Contract** thường có contract DSL do nhóm quản lý và sinh provider tests hoặc stub; dữ liệu tiền điều kiện có thể được thiết lập qua base test, fixture, setup của test framework hoặc cơ chế cấu hình tương ứng. Hai cách tiếp cận đều cần dữ liệu độc lập, nhưng **không có nghĩa Spring Cloud Contract dùng chính annotation `@State` của Pact**.

Trong CI/CD sử dụng Pact Broker:

```text
Consumer CI:
  Client thật + Pact mock server
  -> sinh Pact với given / request / expected response
  -> publish Pact kèm consumer version

Provider CI:
  Tải đúng Pact từ local hoặc Broker
  -> khởi động Spring provider và database test
  -> gọi state handler cho từng interaction
  -> verify HTTP response trên provider thật
  -> publish kết quả với provider version

Trước deploy:
  Đánh giá tương thích các phiên bản sẽ chạy cùng nhau
```

Việc dùng Pact Broker và cơ chế kiểm tra như `can-i-deploy` (khi được cấu hình phù hợp) giúp phát hiện thay đổi phá vỡ tích hợp, nhưng **chỉ trong phạm vi Pact và những phiên bản đã được xác minh**. Một state handler chạy thành công không bảo đảm toàn bộ API không có breaking change; cần xác minh request/response trên provider. Ngược lại, một provider trả sai do database test trống chưa đủ kết luận API production phá vỡ hợp đồng.

Quản lý phiên bản cũng quan trọng khi sửa state: đổi tên `given("an order O-700 exists")` mà provider chưa có handler tương ứng sẽ khiến verification lỗi. Khi cần thay tên, cập nhật consumer Pact và provider handler đồng bộ, chạy lại consumer/provider tests, công bố hợp đồng và kết quả mới theo đúng version.

## 13. Checklist: một provider state có thật sự là tiền điều kiện tốt?

- [ ] Tên state mô tả **điều kiện nghiệp vụ**, không phải câu lệnh kỹ thuật hoặc tên test mơ hồ.
- [ ] State là điều kiện cần để interaction đi vào **đúng nhánh hành vi**.
- [ ] `given(...)` ở consumer và `@State(...)` ở provider khớp tên.
- [ ] Consumer test gọi client thật qua Pact mock server; không chờ mock server tạo database provider.
- [ ] State handler tạo đủ dữ liệu/quyền/cấu hình phụ thuộc để request có thể chạy.
- [ ] Dữ liệu đã commit/nhìn thấy được bởi HTTP server provider trước lúc verifier gửi request.
- [ ] Mỗi interaction tự chuẩn bị tiền điều kiện, không dựa vào thứ tự tương tác.
- [ ] State “không tồn tại” chủ động bảo đảm tài nguyên không có, không chỉ bỏ qua setup.
- [ ] Fixture và cleanup phù hợp chạy lại/chạy song song, không đụng database thật.
- [ ] Với ID động, key Map/generator được khai báo đúng và Pact JVM hỗ trợ.
- [ ] Matching rules, HTTP status và body vẫn được xác minh; state không thay thế expectation.
- [ ] Provider test thật sự chạy và kết quả được gắn đúng phiên bản trên Pact Broker nếu pipeline cần kiểm soát deploy.

**Kết luận:** provider state là **tiền điều kiện có tên dành cho một tương tác Pact**, trả lời câu hỏi *provider cần sẵn sàng ở trạng thái nào trước khi nhận request này?* Nó nối ngữ cảnh nghiệp vụ do consumer mô tả với cách setup dữ liệu do provider sở hữu. Khi các state rõ nghĩa, độc lập và có thể tái lập, provider verification phản ánh đúng khả năng đáp ứng hợp đồng của dịch vụ Java/Spring thay vì bị chi phối bởi dữ liệu test tình cờ.
