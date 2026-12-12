# Tránh chuỗi tương tác phụ thuộc thứ tự

Trong kiểm thử hợp đồng với Pact, một sai lầm rất dễ mắc phải là viết các tương tác theo một câu chuyện liên tục: **tạo đơn hàng → đọc đơn hàng vừa tạo → xóa đơn hàng đó**. Chuỗi này có vẻ tự nhiên vì giống quy trình chạy thật của hệ thống. Tuy nhiên, nếu bài test thứ hai chỉ thành công khi bài thứ nhất đã tạo dữ liệu, hoặc bài test thứ ba chỉ thành công khi cả hai bài trước đã chạy, các tương tác đã bị **phụ thuộc thứ tự** (*order-dependent interactions*).

Phụ thuộc thứ tự khiến provider verification không ổn định: đổi thứ tự chạy, chạy lại một tương tác, thực hiện song song hoặc thay đổi dữ liệu trong môi trường kiểm thử đều có thể làm test lỗi dù API không đổi. Nguy hiểm hơn, việc chuỗi tương tác tình cờ chạy đúng một lần dễ tạo cảm giác sai rằng **hợp đồng của từng endpoint đã được xác minh độc lập**.

Đối với hệ sinh thái Java/Spring, mục tiêu của chiến lược provider states là bảo đảm mỗi tương tác Pact có **điều kiện tiên quyết riêng, dữ liệu có thể tái tạo và kết quả không dựa trên tương tác trước đó**. Bài này trình bày cách phát hiện các chuỗi phụ thuộc, chuyển chúng thành provider states, thiết kế fixture cô lập, cấu hình Pact JVM/JUnit Jupiter và phân biệt contract test với integration test cho cả HTTP lẫn thông điệp bất đồng bộ.

## 1. Hình dung lỗi bằng chuỗi POST → GET → DELETE

Giả sử `order-service` cung cấp ba endpoint:

| Tác vụ | Request | Response kỳ vọng |
|---|---|---|
| Tạo đơn | `POST /api/orders` | `201 Created` với ID đơn |
| Đọc đơn | `GET /api/orders/ORD-201` | `200 OK` với dữ liệu đơn |
| Xóa đơn | `DELETE /api/orders/ORD-201` | `204 No Content` |

Một bài kiểm thử tích hợp có thể kiểm tra toàn bộ vòng đời:

```mermaid
sequenceDiagram
    participant T as Test
    participant API as order-service
    T->>API: POST /api/orders
    API-->>T: 201 + orderId=ORD-201
    T->>API: GET /api/orders/ORD-201
    API-->>T: 200 + order data
    T->>API: DELETE /api/orders/ORD-201
    API-->>T: 204
```

Với một bài **integration test về vòng đời đơn hàng**, trình tự này hoàn toàn có lý: kết quả của thao tác trước chính là đầu vào của thao tác sau. Nhưng nếu ta tách ba request thành ba **Pact interactions** rồi vẫn để GET phụ thuộc vào POST đã chạy và DELETE phụ thuộc vào GET/POST, phép xác minh hợp đồng trở nên mong manh.

Một anti-pattern điển hình:

```text
Interaction A: POST /api/orders
    -> Tình cờ tạo ORD-201 trong database

Interaction B: GET /api/orders/ORD-201
    -> Chỉ pass nếu A đã chạy thành công

Interaction C: DELETE /api/orders/ORD-201
    -> Chỉ pass nếu A đã chạy và B chưa làm thay đổi dữ liệu
```

Nếu C chạy trước B, GET có thể trả `404`. Nếu B chạy trước A, GET cũng trả `404`. Nếu cả ba chạy lại mà không reset database, POST có thể trả `409 Conflict` do ID đã tồn tại. Một test suite có thể “xanh” tại máy lập trình viên nhưng lỗi ngẫu nhiên trên CI.

**Nguyên tắc cốt lõi:** Pact xác minh các tương tác ở ranh giới consumer–provider. Không nên dùng việc một interaction đi trước để tạo dữ liệu bắt buộc cho interaction tiếp theo. Mỗi interaction phải được chuẩn bị từ **provider state của chính nó**.

## 2. Contract test khác gì với bài kiểm thử quy trình?

Hai câu hỏi sau đều hợp lệ, nhưng cần hai cách kiểm thử khác nhau.

**Câu hỏi về hợp đồng:** “Khi consumer gửi `GET /api/orders/ORD-201` và đơn hàng tồn tại, provider có trả `200` với các field mà consumer cần không?”

**Câu hỏi về quy trình:** “Sau khi client tạo một đơn, có thể đọc, cập nhật rồi xóa đúng đơn đó không?”

Câu hỏi thứ nhất có thể được xác minh bằng **một** Pact interaction với điều kiện tiên quyết “đơn ORD-201 tồn tại”. Câu hỏi thứ hai đòi hỏi kiểm tra side effect giữa nhiều thao tác, phù hợp hơn với integration test hoặc end-to-end test.

| Khía cạnh | Pact provider verification | Integration test chuỗi nghiệp vụ |
|---|---|---|
| Đơn vị được kiểm tra | Một tương tác request/response hoặc message | Một luồng nhiều bước liên quan nhau |
| Dữ liệu đầu vào | Provider state được chuẩn bị cho tương tác | Trạng thái có thể tiến hóa qua các bước |
| Có cần POST trước GET không? | Không; GET có state “đơn tồn tại” | Có thể có, nếu mục tiêu là kiểm tra vòng đời |
| Điều kiện thành công | Provider đáp ứng matching rules của Pact | Hệ thống hoàn tất các bước và lưu side effect đúng |
| Thứ tự tương tác | Không nên là điều kiện khiến một Pact interaction pass | Là một phần của kịch bản cần kiểm tra |
| Lỗi chủ yếu phát hiện | Sai method/path/status/header/body/message | Sai transaction, workflow, phối hợp dịch vụ và dữ liệu |

Contract testing không có nhiệm vụ thay thế tất cả integration test. Nó bổ sung một lớp bằng chứng khác: **mỗi yêu cầu giao tiếp của consumer có được provider thực hiện đúng hay không**.

## 3. Provider state giải quyết vấn đề thứ tự như thế nào?

Trong Pact, một interaction có thể khai báo một **provider state** bằng tên và, khi cần, các tham số. Ví dụ:

```java
.given("order ORD-201 exists")
.uponReceiving("read an existing order")
.path("/api/orders/ORD-201")
.method("GET")
.willRespondWith()
.status(200)
```

Tên `order ORD-201 exists` mô tả tiền đề mà verifier cần bảo đảm trước khi gửi request. Ở phía provider, một phương thức được gắn `@State` chuẩn bị dữ liệu phù hợp.

Thay vì:

```mermaid
flowchart LR
    A["Interaction A: POST"] --> B["Interaction B: GET"]
    B --> C["Interaction C: DELETE"]
    C --> D["Kết quả phụ thuộc thứ tự"]
```

hãy thiết kế:

```mermaid
flowchart TD
    S1["State: đơn chưa tồn tại"] --> A["Interaction A: POST"]
    S2["State: ORD-201 tồn tại"] --> B["Interaction B: GET"]
    S3["State: ORD-201 tồn tại"] --> C["Interaction C: DELETE"]
    A --> R1["Đối chiếu 201 + response"]
    B --> R2["Đối chiếu 200 + response"]
    C --> R3["Đối chiếu 204"]
```

Các state của B và C **đều tự chuẩn bị đơn tồn tại**. Không cần thực thi A trước. Thao tác DELETE có thể xóa dữ liệu trong interaction của nó, nhưng B vẫn sẽ tự tạo lại dữ liệu ở state của B khi đến lượt.

Có thể diễn đạt nguyên tắc bằng công thức:

```text
prepare(state_i) -> execute(request_i) -> verify(response_i)

Kết quả của interaction_i chỉ được phụ thuộc vào:
    - provider implementation đang được xác minh;
    - state_i đã chuẩn bị;
    - request_i và matching rules_i.

Không được phụ thuộc vào:
    - side effect còn sót lại từ interaction_(i-1);
    - thứ tự mà verifier chọn;
    - dữ liệu được tạo thủ công từ lần test trước.
```

Đây là yêu cầu về **thiết kế bài kiểm thử**, không phải lời cam kết rằng thư viện Pact sẽ tự reset database hay tự cô lập mỗi interaction.

## 4. Cách tách ba tương tác thành ba hợp đồng độc lập

### 4.1. POST: state bảo đảm có thể tạo đơn

Consumer muốn tạo đơn mới:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "C-08",
  "items": [
    { "sku": "KB-42", "quantity": 1 }
  ]
}
```

Contract có thể mô tả provider state `customer C-08 can place an order` hoặc `order creation is allowed`, trong đó dữ liệu test bảo đảm customer/product hợp lệ và không có xung đột ràng buộc.

Response ví dụ:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "ORD-201",
  "status": "CREATED"
}
```

Nếu order ID do hệ thống sinh ngẫu nhiên, không nên buộc mọi response phải là `ORD-201` chỉ vì fixture; có thể dùng matcher UUID/định dạng hoặc type matcher phù hợp. Điểm quan trọng là **POST tự có điều kiện test đủ để được xử lý**, không cần một GET/DELETE trước đó.

### 4.2. GET: state tạo sẵn đơn, không gọi POST interaction

```http
GET /api/orders/ORD-201 HTTP/1.1
Accept: application/json
```

Provider state: `order ORD-201 exists`.

Khi chuẩn bị state, test fixture **ghi trực tiếp dữ liệu kiểm thử** vào persistence được kiểm soát hoặc setup qua một cơ chế test nội bộ ổn định. Không dùng việc chạy lại *Pact interaction POST* để tạo đơn. Nếu HTTP POST thật là cách duy nhất tạo dữ liệu phức tạp, setup qua API có thể được cân nhắc, nhưng nó phải là thao tác chuẩn bị có kiểm soát, có thể lặp lại, **không biến GET thành phụ thuộc vào kết quả một interaction khác**.

GET cần tự pass khi chạy riêng:

```json
{
  "orderId": "ORD-201",
  "status": "CREATED",
  "customerId": "C-08",
  "totalMinor": 129000,
  "currency": "VND"
}
```

### 4.3. DELETE: state tạo sẵn đơn một lần nữa

```http
DELETE /api/orders/ORD-201 HTTP/1.1
```

Provider state: `order ORD-201 exists`, cùng ý nghĩa tiền đề của GET.

Contract kiểm tra HTTP response ví dụ `204 No Content`. Nếu yêu cầu “xóa xong thì GET trả 404” là một quy tắc nghiệp vụ, hãy có integration test cho chuỗi DELETE → GET, hoặc một test provider riêng xác minh side effect. Không dựa vào việc verifier tình cờ chạy GET sau DELETE để kiểm tra hệ quả đó.

### Ma trận state tối thiểu

| Interaction | Provider state cần có trước request | Có cần interaction khác chạy trước không? |
|---|---|---|
| POST tạo đơn | Customer và sản phẩm hợp lệ; không có xung đột | **Không** |
| GET đơn tồn tại | ORD-201 được tạo sẵn bằng fixture | **Không** |
| GET đơn không tồn tại | ORD-404 được bảo đảm không tồn tại | **Không** |
| DELETE đơn tồn tại | ORD-201 được tạo sẵn bằng fixture | **Không** |
| DELETE đơn không tồn tại | ORD-404 được bảo đảm không tồn tại | **Không** |

Mỗi state phải là điều kiện **đã đúng trước request**, không phải mô tả những gì “bước trước đã làm”.

## 5. Ví dụ định nghĩa Pact ở phía consumer

Một consumer dùng Pact JVM có thể công bố các tương tác độc lập. Ví dụ rút gọn với DSL request/response:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
public RequestResponsePact readExistingOrder(
        PactDslWithProvider builder) {

    return builder
        .given("order ORD-201 exists")
        .uponReceiving("checkout reads ORD-201")
        .path("/api/orders/ORD-201")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("orderId", "ORD-201")
            .stringValue("status", "CREATED")
            .integerType("totalMinor", 129000))
        .toPact();
}
```

Một tương tác khác dùng state của chính nó:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
public RequestResponsePact deleteExistingOrder(
        PactDslWithProvider builder) {

    return builder
        .given("order ORD-201 exists")
        .uponReceiving("checkout deletes ORD-201")
        .path("/api/orders/ORD-201")
        .method("DELETE")
        .willRespondWith()
        .status(204)
        .toPact();
}
```

Hai phương thức trên là **phần khai báo interaction**; một consumer test hoàn chỉnh còn cần Pact mock server và gọi HTTP client thật của consumer. Chúng không có lời gọi lẫn nhau, cũng không giữ biến static chung như `lastCreatedOrderId`.

Cùng một state `order ORD-201 exists` có thể được tái sử dụng vì **mỗi lần callback được gọi cần đưa môi trường về tiền đề mong muốn**. Việc “tái sử dụng tên state” không đồng nghĩa “tái sử dụng dữ liệu còn sót lại sau interaction trước”.

### Tránh state diễn tả bước tuần tự

Các tên state như:

- `after create order interaction`;
- `after previous request succeeded`;
- `second call in the workflow`;

đều đáng nghi ngờ. Chúng mô tả **lịch sử test**, không mô tả điều kiện đầu vào của provider. Nên đổi thành:

- `order ORD-201 exists`;
- `order ORD-404 does not exist`;
- `customer C-08 is authorized`;
- `order ORD-201 has status PAID`.

Tên state mang ý nghĩa nghiệp vụ giúp test có thể chạy riêng, dễ kiểm tra và không bị ràng buộc vào cách Pact thực thi các interaction.

## 6. Implement provider states trong Spring Boot với JUnit Jupiter

Ở phía provider, `@State` là hook thiết lập điều kiện trước khi Pact verifier gửi request tới API thực. Ví dụ dưới đây dùng một fixture phục vụ riêng cho bài kiểm thử.

```java
package com.example.order.contract;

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

@Provider("order-service")
@PactFolder("src/test/resources/pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ORD-201 exists")
    void orderExists() {
        fixture.resetContractData();
        fixture.insertOrder(
            "ORD-201", "C-08", "CREATED", 129000L, "VND");
    }

    @State("order ORD-404 does not exist")
    void orderMissing() {
        fixture.resetContractData();
        fixture.ensureOrderAbsent("ORD-404");
    }

    @State("customer C-08 can place an order")
    void orderCreationAllowed() {
        fixture.resetContractData();
        fixture.insertCustomer("C-08");
        fixture.insertAvailableProduct("KB-42", 129000L, "VND");
    }
}
```

Đây là ví dụ minh họa cho Spring Boot 3.x và Pact JVM provider JUnit 5; các lớp `OrderContractFixture`, repository, entity và tên phương thức fixture là phần dự án cần triển khai. Một dự án dùng phiên bản framework/Pact khác có thể cần thay package import hoặc cấu hình tương ứng.

**Không được hiểu `resetContractData()` là lệnh xóa tùy ý toàn bộ dữ liệu.** Nó chỉ nên tác động vào database/schema/namespace test được cô lập. Nếu dùng database chia sẻ hoặc chạy song song, cần thiết kế reset theo phạm vi sở hữu hoặc dùng môi trường test tách biệt.

### Phân tích từng thành phần

- `@Provider("order-service")` phải khớp provider name ghi trong Pact file.
- `@PactFolder` chỉ nguồn Pact cục bộ; dự án dùng Pact Broker có thể chọn `@PactBroker` với cấu hình tương ứng.
- `@SpringBootTest(RANDOM_PORT)` khởi động HTTP server thật trong môi trường test.
- `@BeforeEach` đặt `HttpTestTarget` trỏ tới port đã được Spring chọn.
- `@TestTemplate` và `PactVerificationInvocationContextProvider` đưa từng interaction vào vòng verify.
- `context.verifyInteraction()` thực hiện request/response matching.
- `@State` thiết lập dữ liệu cần có trước request. Đây là nơi **loại bỏ phụ thuộc thứ tự**.

Nếu đổi thứ tự chạy GET và DELETE, mỗi interaction vẫn được chuẩn bị bởi state callback. Nếu một test fail, các interaction khác không nên phụ thuộc vào side effect còn lại của nó để pass.

## 7. Fixture tốt cần những thuộc tính nào?

Một provider state tốt không đơn giản là “chèn một record”. Nó phải đáp ứng một số đặc tính.

### 7.1. Tái lập được (*repeatable*)

Gọi setup nhiều lần phải dẫn đến một trạng thái có thể dự đoán. Với `order ORD-201 exists`, test không được vỡ vì lần trước đã tạo ORD-201.

Có hai cách phổ biến:

1. Xóa dữ liệu test trong **phạm vi cô lập**, rồi tạo lại bản ghi.
2. Thực hiện upsert deterministic trên các record mà fixture sở hữu, đồng thời reset những phụ thuộc liên quan như order lines, payment hoặc cache.

Cả hai đều cần xác định **test ownership**. Upsert chỉ một row mà bỏ qua record con, cache, trạng thái hàng đợi hoặc dữ liệu cũ có thể chưa đủ để đạt trạng thái giống nhau.

### 7.2. Có thể chạy độc lập (*isolated*)

Một interaction GET có thể được chọn để chạy riêng khi debug. Nó phải có đầy đủ dữ liệu đầu vào từ chính state của nó.

Thiết kế dễ lỗi:

```java
static String createdOrderId;

@State("order created earlier")
void orderCreatedEarlier() {
    // Giả định một interaction POST trước đó đã gán createdOrderId.
    if (createdOrderId == null) {
        throw new IllegalStateException("POST must run first");
    }
}
```

Lý do sai: điều kiện đầu vào phụ thuộc vào biến được gán bởi tương tác khác. Chạy riêng GET hoặc chạy song song sẽ không có bảo đảm biến này đã được khởi tạo.

Thiết kế thay thế:

```java
@State("order ORD-201 exists")
void orderExists() {
    fixture.replaceOrderWithKnownValues("ORD-201");
}
```

Ở đây mỗi lần gọi state chuẩn bị một bản ghi xác định; không lấy ID từ interaction trước.

### 7.3. Quan sát được từ HTTP request

Trong Spring Boot, Pact JUnit test và HTTP handler có thể chạy trên các thread/transaction khác nhau. Nếu state callback lưu entity vào database nhưng transaction chưa commit, request HTTP có thể không nhìn thấy record.

Ví dụ phản tác dụng:

```java
@Transactional
@State("order ORD-201 exists")
void orderExists() {
    repository.save(new OrderEntity("ORD-201"));
    // Nếu transaction chưa commit trước HTTP request,
    // handler của request khác có thể không thấy entity.
}
```

Điều cần kiểm tra là **ranh giới transaction thực tế**, không chỉ sự hiện diện của annotation. Fixture cần commit và hoàn thành setup trước khi verifier gửi request. Dùng repository với transaction được quản lý phù hợp, `TransactionTemplate` hoặc cơ chế setup riêng đã commit là một cách làm; không giả định rollback của JUnit luôn bao trùm HTTP request đi qua server ở thread khác.

### 7.4. Không gây tác động chéo (*non-interfering*)

Nếu hai interaction cùng dùng database/schema và một state xóa hết dữ liệu trong lúc state khác đang verify, test vẫn có thể fail ngẫu nhiên dù mỗi setup đúng khi chạy đơn lẻ.

Các chiến lược:

- Dùng database/container riêng cho một job verification.
- Tạo schema hoặc namespace riêng cho từng test worker.
- Dùng tenant/test-run ID để phân vùng fixture.
- Trong trường hợp không thể cô lập dữ liệu, tắt song song ở phạm vi phù hợp và bảo đảm reset tuần tự.
- Không dùng database production hoặc môi trường test chia sẻ có dữ liệu người dùng thật.

**Tắt parallelism có thể làm giảm flakiness tạm thời, nhưng không sửa thiết kế một interaction phụ thuộc vào interaction trước.** Mục tiêu dài hạn vẫn là state độc lập.

### 7.5. Đủ để kích hoạt đúng nhánh nghiệp vụ

Nếu DELETE yêu cầu đơn ở trạng thái `DRAFT` mới được xóa, state tên `order exists` có thể quá yếu. Nó cần chuẩn bị trạng thái cụ thể, ví dụ `order ORD-201 is DRAFT and deletable`.

Tương tự, với GET có kiểm soát quyền, cần thiết lập đúng user/tenant/role và authorization context. Dữ liệu test không đúng điều kiện nghiệp vụ có thể dẫn đến lỗi 401, 403 hoặc 409 không liên quan đến cấu trúc hợp đồng HTTP đang kiểm tra.

## 8. Dữ liệu động: ID, timestamp và tham số state

Một nguyên nhân khiến các nhóm viết chuỗi phụ thuộc thứ tự là mong dùng ID do POST trả về để thực hiện GET. Với provider contract test, có thể giải quyết bằng cách **xác định trước ID trong provider state** hoặc dùng matcher cho response động.

Ví dụ consumer khai báo state có tham số (cú pháp minh họa Pact JVM):

```java
.given("order exists", Map.of(
    "orderId", "ORD-201",
    "status", "CREATED"))
```

Ở phía provider, các phiên bản Pact JVM hỗ trợ truyền tham số state cho handler theo cơ chế tương ứng, ví dụ:

```java
@State("order exists")
void orderExists(Map<String, Object> parameters) {
    String orderId = (String) parameters.get("orderId");
    String status = (String) parameters.get("status");

    fixture.resetContractData();
    fixture.insertOrder(orderId, "C-08", status, 129000L, "VND");
}
```

Đây là ví dụ hướng triển khai provider state có tham số; khả năng binding và kiểu tham số cần đối chiếu phiên bản Pact JVM đang dùng.

Tham số giúp tránh việc tạo hàng chục state với cùng logic và khác mỗi ID, nhưng **không biến provider state thành một bước của workflow**. Mỗi invocation vẫn phải nhận đủ tham số và thiết lập dữ liệu độc lập.

### Khi không kiểm soát được ID sinh ra

Nếu POST dùng UUID ngẫu nhiên, Pact response có thể kiểm tra đúng kiểu hoặc định dạng ID thay vì ràng buộc chính xác một ID cố định. Để kiểm tra thao tác GET theo ID, hãy dùng state tạo sẵn một bản ghi với ID có thể biết trước. Đừng để GET dựa trên UUID từ POST interaction chạy trước.

### Khi state có nhiều record liên quan

Ví dụ GET order trả cả thông tin customer và line items. Fixture nên có một hàm setup cấp cao:

```java
@State("order ORD-201 has two items")
void orderWithTwoItems() {
    fixture.resetContractData();
    fixture.insertCustomer("C-08");
    fixture.insertAvailableProduct("KB-42", 129000L, "VND");
    fixture.insertAvailableProduct("MS-10", 69000L, "VND");
    fixture.insertOrderWithItems(
        "ORD-201", "C-08",
        Map.of("KB-42", 1, "MS-10", 2)
    );
}
```

Tất cả tiền đề nằm trong **một state setup**, chứ không đợi interaction trước tạo customer hay product.

## 9. Một interaction có nhiều provider states thì sao?

Pact cho phép một tương tác mô tả những trạng thái khác nhau, tùy phiên bản và loại interaction. Ví dụ hợp đồng cần đồng thời điều kiện “customer C-08 exists” và “order ORD-201 exists”.

Tuy nhiên, nếu mỗi handler state gọi `resetContractData()`, handler chạy sau có thể xóa dữ liệu do handler trước tạo. Khi dùng nhiều state cho cùng một interaction, cần xác định **khả năng kết hợp** của các state setup.

Hai lựa chọn thiết kế:

**Một state tổng hợp rõ nghĩa**:

```text
"customer C-08 has order ORD-201"
    -> reset phạm vi test
    -> tạo customer
    -> tạo order
```

**Nhiều state có thể kết hợp**:

```text
"customer C-08 exists" -> upsert customer C-08
"order ORD-201 exists"  -> upsert order ORD-201

Mỗi handler không phá dữ liệu do handler khác tạo.
```

Nếu provider state setup cần một thứ tự đặc biệt giữa nhiều handler, đó là dấu hiệu phải kiểm tra lại thiết kế. Với điều kiện nghiệp vụ liên quan chặt chẽ, một state tổng hợp thường dễ hiểu hơn. Khi sử dụng nhiều state, chúng phải **idempotent, composable** và không xóa tiền đề của nhau.

## 10. Phân biệt setup, verify và cleanup

Một tương tác độc lập cần cả **tiền đề trước khi chạy** và cách **quản lý side effect sau khi chạy**.

```mermaid
flowchart TD
    A["Chọn một Pact interaction"]
    B["Chuẩn bị provider state"]
    C["Gửi request HTTP thật"]
    D["So khớp response với Pact"]
    E["Dọn dữ liệu/khôi phục phạm vi test"]
    F["Có thể chạy interaction khác"]
    A --> B --> C --> D --> E --> F
```

Không nên chỉ viết callback setup mà bỏ qua hiệu ứng của DELETE hoặc POST. Nếu một test xóa đơn, các test khác cần đảm bảo dữ liệu không bị mất vì side effect trước đó. Có các cách:

- State setup luôn reset toàn bộ **phạm vi dữ liệu test** về baseline mong đợi trước request.
- Sau mỗi interaction, có cleanup hook được tổ chức an toàn theo framework/verifier version, nếu khả năng đó được hỗ trợ và cấu hình.
- Test database/container bị hủy sau suite, kết hợp state setup độc lập trong quá trình chạy.
- Dùng namespace độc lập để side effect của interaction không chạm vào dữ liệu của interaction khác.

Pact JVM có cơ chế provider state setup và, ở những phiên bản phù hợp, có thể cấu hình hành vi teardown cho state. Nhưng đừng giả định teardown tự động xóa dữ liệu vì chỉ khai báo `@State`; cần hiểu semantics của phiên bản và vòng đời test thật.

**Cleanup không thay thế setup.** Nếu test B chỉ pass khi test A đã setup, dù sau đó có cleanup, phụ thuộc thứ tự vẫn còn.

## 11. Những lỗi đặc thù Java/Spring

### 11.1. `@BeforeAll` chuẩn bị dữ liệu một lần cho toàn suite

Nếu `@BeforeAll` tạo ORD-201 và một Pact interaction DELETE xóa nó, tương tác GET chạy sau sẽ lỗi. Dùng `@BeforeAll` cho khởi tạo tài nguyên ổn định như server/container có thể hợp lý; không nên dùng nó để duy trì dữ liệu nghiệp vụ bị interaction thay đổi.

### 11.2. `@BeforeEach` không tự biết nội dung provider state

JUnit `@BeforeEach` được dùng để đặt HTTP target hoặc khởi tạo tiền đề chung, nhưng **không thay thế** callback `@State` gắn với những điều kiện nghiệp vụ cụ thể trong Pact. Nếu reset database ở `@BeforeEach`, hãy cẩn thận khi có nhiều state và các hook khác, bảo đảm đúng thứ tự lifecycle được framework hỗ trợ.

### 11.3. `@Transactional` của test không bao trùm HTTP request như mong đợi

Khi Spring Boot chạy `RANDOM_PORT`, HTTP handler thực thi trên thread riêng. Dữ liệu setup chưa commit có thể không hiển thị qua transaction của request; rollback ở thread test cũng có thể không rollback side effect của request HTTP. Vì thế, ưu tiên isolation + cleanup có chủ đích thay vì mặc định tin rằng annotation tự xử lý tất cả.

### 11.4. Repository cache hoặc second-level cache còn dữ liệu cũ

Xóa record trong DB chưa chắc đã vô hiệu cache ứng dụng. Nếu provider HTTP đọc qua cache, fixture phải đồng bộ trạng thái cache với DB hoặc cung cấp cấu hình test riêng có thể dự đoán được.

### 11.5. Message consumer/producers chạy không đồng bộ

Provider có thể phát event khi request HTTP hoàn tất. Nếu state setup hoặc cleanup diễn ra trước khi event được xử lý, test có thể bị nhiễu. Contract test HTTP nên ràng buộc request/response; test message cần kiểm tra payload/metadata được phát với trigger ổn định. Broker delivery, retry, idempotency và eventual consistency cần kiểm thử tích hợp riêng.

### 11.6. Spring context được tái sử dụng

Spring Test có thể cache application context giữa các test class. `@DirtiesContext` có thể buộc khởi tạo lại context khi thực sự cần thiết, nhưng rất tốn thời gian và **không mặc nhiên thay thế việc reset trạng thái dữ liệu bên ngoài context**, ví dụ PostgreSQL, Redis hay Kafka. Chỉ dùng khi nguyên nhân là state của chính Spring context.

## 12. Với thông điệp bất đồng bộ, đừng nối event theo thứ tự test

Giả sử `order-service` phát hai loại message:

- `OrderPlaced` khi một đơn được tạo;
- `OrderCancelled` khi một đơn bị hủy.

Thiết kế nguy hiểm:

```text
Interaction 1: verify OrderPlaced
    -> lưu order ID hoặc trạng thái giả ở bộ nhớ

Interaction 2: verify OrderCancelled
    -> chỉ tạo được event nếu Interaction 1 đã chạy
```

Một message contract thường hỏi: **provider có thể tạo message với payload/metadata mà consumer mong đợi trong một tình huống xác định không?** Với `OrderCancelled`, hãy thiết lập tiền đề “đơn ORD-201 tồn tại và ở trạng thái có thể hủy” trực tiếp trước trigger phát message, thay vì chờ kết quả từ interaction `OrderPlaced` trước đó.

Ví dụ logic provider state:

```java
@State("order ORD-201 can be cancelled")
void cancellableOrder() {
    fixture.resetContractData();
    fixture.insertOrder("ORD-201", "C-08", "PLACED", 129000L, "VND");
}
```

Sau đó message provider verification kích hoạt cơ chế tạo `OrderCancelled` theo hợp đồng. **Thứ tự message thực tế**, giao nhận trùng, retry, partition key và tính nhất quán của saga phải được kiểm thử bằng test sử dụng broker và luồng hệ thống phù hợp. Không biến Pact message interactions thành một workflow giả định.

## 13. Provider states và Pact Broker trong CI/CD

Pact Broker quản lý hợp đồng theo consumer/provider version và kết quả verification. Provider state không thay đổi nguyên lý quản lý version: mỗi build provider cần xác minh các Pact phù hợp, gắn result đúng version và công bố chúng nếu pipeline được cấu hình để làm vậy.

```mermaid
flowchart TD
    A["Consumer test công bố Pact"]
    B["Provider CI lấy Pact"]
    C["Với từng interaction: chuẩn bị state riêng"]
    D["Verify provider implementation"]
    E["Publish result theo provider version"]
    F{"can-i-deploy cho môi trường đích?"}
    G["Deploy và ghi nhận version"]
    H["Chặn hoặc sửa"]
    A --> B --> C --> D --> E --> F
    F -->|Tương thích| G
    F -->|Mismatch hoặc thiếu bằng chứng| H
```

Một provider verification bị flakiness do dữ liệu còn sót lại có thể khiến CI/CD báo FAIL không ổn định. Nhóm dễ bị cám dỗ bỏ qua test hoặc đánh dấu lại Pact. Cách sửa đúng là **ổn định provider state**, loại bỏ phụ thuộc giữa các interaction rồi chạy lại verification trên đúng build.

Các phiên bản consumer đang triển khai và những Pact mới cần hỗ trợ phải được chọn theo chiến lược Pact Broker. Nhưng kể cả chọn Pact đúng, nếu state handler không thể tạo dữ liệu độc lập, kết quả vẫn khó tin cậy.

## 14. Chẩn đoán khi đổi thứ tự là test hỏng

Bảng dưới đây giúp phân biệt nguyên nhân:

| Triệu chứng | Khả năng nguyên nhân | Giải pháp |
|---|---|---|
| GET pass khi chạy sau POST, fail khi chạy riêng | GET dựa vào dữ liệu POST để lại | Thêm `@State` tạo sẵn order cho GET |
| DELETE chạy đầu tiên làm GET fail | GET và DELETE dùng chung record không được khôi phục | Mỗi interaction có setup riêng và phạm vi dữ liệu reset |
| POST lần hai trả `409` | Unique key/ID còn sót sau run trước | Dọn fixture hoặc dùng ID riêng và setup idempotent |
| CI fail ngẫu nhiên khi chạy song song | Hai state cùng sửa một DB/namespace | Cô lập database/schema hoặc kiểm soát chạy song song |
| HTTP trả `404` dù setup vừa save entity | Transaction setup chưa commit, request dùng thread khác | Commit fixture trước request và kiểm tra đúng DB |
| Test pass ở local, fail trên CI | Fixture phụ thuộc dữ liệu có sẵn ở local | Dữ liệu test tự chuẩn bị, không dùng state từ môi trường |
| Pact báo thiếu provider state handler | Tên `given(...)` khác `@State` | Đồng bộ tên và tham số state |
| Sau reset DB vẫn nhận response cũ | Cache/queue còn trạng thái | Reset phạm vi cache/queue phù hợp |
| Nhiều `@State` cùng interaction xóa dữ liệu của nhau | Handler không thể kết hợp | Dùng state tổng hợp hoặc setup idempotent, không reset lẫn nhau |
| Test xanh nhưng interaction bị skip | Nguồn Pact sai hoặc không được chạy | Kiểm tra số interaction thực sự verify |

### Quy trình debug ngắn

1. Xác định interaction bị lỗi và provider state được khai báo trong Pact.
2. Thử chạy riêng interaction đó trong môi trường test tương ứng; kiểm tra có đầy đủ tiền đề không.
3. Quan sát HTTP response thực, provider state setup và dữ liệu sau setup.
4. Kiểm tra side effect của interaction trước có lọt vào fixture hiện tại không.
5. Kiểm tra transaction, cache, isolation và song song.
6. Đảm bảo mỗi interaction có thể chuẩn bị lại state độc lập, rồi mới đánh giá lại mismatch contract.

Nếu thứ tự chạy ảnh hưởng test, nên ưu tiên **sửa fixture và tách trách nhiệm kiểm thử** trước khi tăng timeout hoặc thêm retry. Retry đôi khi chỉ che khuất phụ thuộc dữ liệu và khiến CI kém đáng tin cậy.

## 15. Chỗ nào vẫn cần kiểm thử chuỗi tạo–đọc–xóa?

Không phải mọi chuỗi đều sai. Chuỗi là **đối tượng cần kiểm thử** khi mục tiêu thực sự là xác minh workflow.

Ví dụ integration test:

```java
@Test
void createReadDeleteOrderLifecycle() {
    String orderId = api.createOrder("C-08", "KB-42", 1);

    OrderResponse created = api.getOrder(orderId);
    assertEquals("CREATED", created.status());

    api.deleteOrder(orderId);

    assertEquals(404, api.getOrderStatusCode(orderId));
}
```

Ví dụ giả định có test client `api` và các helper tương ứng. Test này có chủ ý dùng kết quả POST để gọi GET/DELETE vì đang xác minh **side effect xuyên nhiều request**. Nó khác với Pact provider verification nơi mỗi interaction cần độc lập.

Bảng quyết định:

| Câu hỏi | Loại test phù hợp |
|---|---|
| GET đơn tồn tại có trả đúng field consumer dùng? | Pact provider verification với state “đơn tồn tại” |
| POST tạo đơn có trả status/header/body đúng hợp đồng? | Pact provider verification với state “có thể tạo đơn” |
| Sau POST, GET có thấy dữ liệu mới tạo? | Integration test chuỗi POST → GET |
| DELETE có xóa dữ liệu thật và cập nhật cache? | Integration/component test |
| Saga hủy đơn phát message và rollback tồn kho đúng không? | Integration/E2E với broker và persistence |
| Có lỗi khi retry request hoặc message trùng không? | Resilience/integration test và test idempotency |

Nói cách khác, **đừng bỏ kiểm thử quy trình**; hãy đặt nó đúng lớp và giữ Pact interactions độc lập để contract testing phát huy tác dụng.

## 16. Kiểm tra tính độc lập bằng biến đổi thứ tự

Một cách tư duy hữu ích là đặt câu hỏi: “Nếu chạy interaction GET trước DELETE, hoặc chỉ chạy GET một mình, kết quả có đổi không?”

Nếu state setup đầy đủ, về nguyên tắc các interaction phải có thể xác minh trong thứ tự bất kỳ. Đây là một **tiêu chí thiết kế**, không yêu cầu tự động đảo thứ tự trong quá trình bài học hay cam kết Pact luôn chạy random order.

Có thể dùng ma trận để tự đánh giá:

| Tình huống | Kỳ vọng khi state đúng |
|---|---|
| GET chạy riêng | PASS |
| DELETE chạy riêng | PASS |
| GET → DELETE | Cả hai PASS |
| DELETE → GET | Cả hai PASS |
| POST → GET → DELETE | Cả ba PASS |
| Chạy lại toàn bộ suite | Kết quả ổn định |
| Chạy trên database test mới | Kết quả tương đương |

Nếu một hàng thất bại, hãy kiểm tra fixture có thực sự độc lập không. Có thể có nguyên nhân khác (API bug, thiếu Pact, cấu hình môi trường), nhưng phụ thuộc dữ liệu là một nghi vấn mạnh.

**Lưu ý:** Khi chạy song song với DB dùng chung, reset toàn DB trước mỗi interaction có thể làm tương tác khác thất bại. Kiểm tra chạy đảo thứ tự trong một môi trường tuần tự chưa chứng minh an toàn khi chạy song song. Muốn an toàn song song phải có isolation thực.

## 17. Checklist cho provider state không phụ thuộc thứ tự

Trước khi đưa Pact provider verification vào CI/CD, nên bảo đảm:

- [ ] Mỗi interaction có các tiền đề cần thiết được mô tả bằng provider state hoặc baseline rõ ràng.
- [ ] Không có interaction phụ thuộc ID, biến static, database row hoặc response do interaction khác tạo ra.
- [ ] State callback thiết lập dữ liệu xác định và có thể lặp lại.
- [ ] Test có thể chạy một interaction riêng mà không yêu cầu chạy các interaction trước.
- [ ] Tên `given(...)` khớp `@State` và phản ánh điều kiện nghiệp vụ, không phản ánh thứ tự test.
- [ ] Fixture chỉ thay đổi dữ liệu trong phạm vi test được sở hữu.
- [ ] HTTP request có thể đọc dữ liệu đã commit và đồng bộ với cache.
- [ ] POST/DELETE side effects không phá tiền đề của interaction kế tiếp.
- [ ] Nhiều provider states trong cùng interaction không xóa dữ liệu của nhau.
- [ ] Test chạy song song có database/schema/namespace đủ cô lập hoặc có quy tắc tuần tự rõ ràng.
- [ ] Các hành vi workflow nhiều bước được kiểm thử bằng integration/E2E test riêng.
- [ ] Số Pact interactions được chạy thực tế được kiểm tra trong CI.
- [ ] Verification result được publish đúng provider version khi dùng Pact Broker.
- [ ] Không dùng retry, timeout hoặc thứ tự chạy cố định để che giấu fixture không ổn định.

## 18. Bài tập tình huống

### A. GET chỉ pass sau POST

Pact có interaction POST tạo ORD-201, sau đó interaction GET đọc ORD-201. Khi verifier chạy riêng GET, response là `404`.

**Câu hỏi:** Nên ép thứ tự POST trước GET hay sửa provider state?

**Phân tích:** GET phải có state `order ORD-201 exists` tự tạo ORD-201. Giữ test POST → GET trong integration suite nếu cần xác minh persistence của thao tác tạo, nhưng không dùng POST Pact interaction làm setup cho GET Pact interaction.

### B. DELETE làm bài test khác thất bại

Interaction DELETE xóa ORD-201. Interaction GET dùng cùng ORD-201 và không có state setup. GET chỉ pass khi được chạy trước DELETE.

**Phân tích:** Bổ sung state setup độc lập cho cả GET và DELETE. Mỗi interaction bắt đầu từ trạng thái ORD-201 tồn tại; dữ liệu test được reset/recreate ở phạm vi an toàn.

### C. State dùng một biến static

Một test consumer giả định lấy `createdOrderId` từ test trước rồi sử dụng cho path GET trong Pact khác.

**Phân tích:** Đây là coupling qua bộ nhớ toàn cục. Hãy dùng ID xác định trong state của GET, hoặc state parameter truyền ID. Không để interaction ở bước sau phụ thuộc biến mà một invocation trước phải gán.

### D. Trên CI các interaction chạy song song và fail ngẫu nhiên

Mỗi `@State` bắt đầu bằng `deleteAll()` trên cùng một schema. Khi hai verifier workers chạy đồng thời, một worker xóa record của worker còn lại.

**Phân tích:** `deleteAll()` không phải isolation nếu dữ liệu được chia sẻ. Dùng DB/schema riêng hoặc namespace/transaction design phù hợp; nếu chưa thể cô lập, bảo đảm không chạy song song trên cùng phạm vi. Một reset đơn giản chỉ an toàn khi môi trường cũng được cô lập.

### E. State được setup nhưng API vẫn trả 404

`@State` gọi repository.save với entity ORD-201. Test JUnit có `@Transactional`; HTTP server chạy ở random port.

**Phân tích:** Dữ liệu chưa commit có thể không hiển thị trong transaction của request HTTP. Cần điều chỉnh transaction boundary và fixture để setup hoàn tất trước khi verifier gọi endpoint. Xác nhận đúng datasource và cache.

### F. Một interaction có hai state handler

Interaction yêu cầu “customer C-08 exists” và “order ORD-201 exists”. Cả hai handler đều reset toàn dữ liệu test trước khi insert riêng record của mình.

**Phân tích:** Dù mỗi handler idempotent, hai handler có thể xóa dữ liệu của nhau. Sử dụng state tổng hợp hoặc làm các handler có thể kết hợp mà không reset xung đột. Không phụ thuộc thứ tự gọi handler để cứu thiết kế.

## Kết luận

**Tránh chuỗi tương tác phụ thuộc thứ tự** nghĩa là biến mỗi Pact interaction thành một phép kiểm tra có tiền đề độc lập: chuẩn bị provider state → gửi request thực → so khớp response. Không lấy side effect của tương tác khác làm điều kiện đầu vào, không dựa vào biến static hoặc dữ liệu còn sót lại từ lần chạy trước và không mặc định thứ tự invocation của verifier.

Với Pact JVM và Spring Boot, `@State` là nơi mô tả dữ liệu test cho từng tương tác; fixture phải có khả năng tái lập, cô lập và được HTTP handler nhìn thấy. Các chuỗi tạo–đọc–xóa hoặc các workflow message nhiều bước vẫn cần được kiểm thử, nhưng ở lớp integration/E2E riêng. Nhờ đó, provider verification có thể chạy ổn định trong CI/CD và tạo bằng chứng tương thích đáng tin cậy cho các phiên bản Pact được quản lý trong Pact Broker.

