# Đặt tên trạng thái theo dữ liệu và tình huống có thể chuẩn bị

Trong kiểm thử hợp đồng bằng **Pact**, một HTTP interaction không chỉ có request và response mong đợi. Nhiều interaction còn khai báo **provider state**: điều kiện mà provider cần được đưa vào **trước khi** Pact gửi request để việc xác minh có ý nghĩa và có thể lặp lại.

Ví dụ, consumer `checkout-service` muốn kiểm tra rằng `order-service` trả trạng thái `PAID` cho một đơn hàng đã thanh toán. Nếu chạy trên database rỗng, provider có thể trả `404` dù endpoint không có lỗi. Nếu chạy trên database dùng chung, đơn hàng có thể bị thay đổi bởi test khác. Provider state giải quyết vấn đề bằng cách biểu đạt điều kiện đầu vào, chẳng hạn **“order ORD-42 is paid”**, và gắn điều kiện đó với một phương thức thiết lập dữ liệu trong test của provider.

Vấn đề thiết kế nằm ở tên state: nên mô tả **dữ liệu và tình huống nghiệp vụ mà provider có thể chuẩn bị**, thay vì tên hàm, SQL, cấu trúc database, kết quả HTTP hoặc bước xử lý test. Cách đặt tên đúng giúp consumer và provider chia sẻ ý nghĩa hợp đồng nhưng vẫn triển khai độc lập, đặc biệt khi dùng Java/Spring, Pact JVM, Pact Broker và CI/CD.

Sau bài học, bạn có thể viết tên provider state rõ nghĩa, quyết định lúc nào nên tham số hóa state, ánh xạ state vào handler Java, tổ chức fixture cô lập, và tránh những tên khiến bài test giòn hoặc không thể tái tạo.

## 1. Provider state là tiền điều kiện, không phải kết quả kỳ vọng

Hãy phân biệt ba phần trong một interaction:

| Phần | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **Provider state** | Điều gì phải đúng **trước khi** request được gửi? | `order ORD-42 is paid` |
| **Request** | Consumer gọi provider bằng cách nào? | `GET /v1/orders/ORD-42` |
| **Expected response** | Provider phải trả gì khi nhận request trong trạng thái ấy? | HTTP 200, `status = PAID` |

Provider state không phải HTTP status, không phải body mong đợi, và không phải một API mà consumer gọi khi chạy production. Nó là một **thỏa thuận trong môi trường kiểm thử**: consumer đặt tên điều kiện; provider chịu trách nhiệm chuẩn bị điều kiện đó trong verification.

Một cách hình dung:

```mermaid
sequenceDiagram
    participant C as Consumer Pact test
    participant B as Pact Broker
    participant V as Pact provider verifier
    participant F as Provider state fixture
    participant P as Provider HTTP thật

    C->>B: Công bố pact có state "order ORD-42 is paid"
    V->>B: Lấy pact phù hợp với phiên bản consumer
    V->>F: Thiết lập state "order ORD-42 is paid"
    F-->>V: Dữ liệu đã chuẩn bị
    V->>P: GET /v1/orders/ORD-42
    P-->>V: HTTP 200, status PAID
    V->>V: So khớp response với pact
    V->>B: Công bố kết quả verification theo provider version
```

Nếu thiếu provider state, các test phụ thuộc dữ liệu có thể thành “test đo tình cờ” thay vì kiểm tra contract. Nếu state được đặt tên và thiết lập đúng, một interaction có cùng điều kiện logic sẽ có thể chạy ổn định trên laptop, CI và nhiều phiên bản provider.

## 2. Tên state tốt phải mô tả điều kiện **có thể chuẩn bị**

Một tên state hữu ích thường thỏa mãn năm tiêu chí:

1. **Diễn đạt tiền điều kiện:** nói trạng thái tồn tại hoặc không tồn tại trước request, không ghi lệnh thực thi hay kết quả sau request.
2. **Có ý nghĩa tại ranh giới nghiệp vụ:** consumer hiểu điều kiện mà không biết provider lưu vào bảng nào.
3. **Đủ cụ thể để chọn fixture:** provider có thể tạo dữ liệu hoặc cấu hình dependency xác định.
4. **Ổn định khi implementation đổi:** chuyển từ JPA sang JDBC hay thay schema không buộc đổi tên state.
5. **Phân biệt được các tình huống tạo response khác nhau:** không dùng cùng một tên mơ hồ cho cả `200`, `404`, `409` nếu chúng cần tiền điều kiện khác nhau.

Ví dụ cùng endpoint `GET /v1/orders/{id}`:

| Tên chưa tốt | Vì sao có vấn đề | Tên gợi ý |
|---|---|---|
| `setupOrder` | Mô tả hành động test, không biết đơn ở trạng thái nào | `order ORD-42 is paid` |
| `return200` | Nhắc lại response mong đợi, không nói về dữ liệu | `order ORD-42 exists and is paid` |
| `insert_orders_table` | Rò rỉ schema/implementation | `order ORD-42 exists` |
| `scenario1` | Không có ý nghĩa với người đọc hoặc người bảo trì | `order ORD-42 is pending` |
| `customer-clicks-pay` | Mô tả hành động của consumer, không phải điều kiện provider | `order ORD-42 has a completed payment` |
| `no_data` | Mơ hồ: không có đơn nào, không có user hay DB rỗng? | `order ORD-404 does not exist` |
| `databaseBroken` | Phụ thuộc cách mô phỏng lỗi, không rõ hành vi cần thử | `payment dependency is temporarily unavailable` nếu có thể dựng điều kiện đó ổn định |
| `shouldThrowException` | Gắn với cách provider viết code, không phải trạng thái | `order ORD-42 has a conflicting version` nếu đang kiểm tra xung đột phiên bản |

Tên state không cần “đẹp” theo một ngôn ngữ cụ thể; nhóm có thể dùng tiếng Việt hoặc tiếng Anh. Nhưng **consumer pact và provider state handler phải dùng cùng một tên**, nhất quán về chữ, dấu, khoảng trắng và nội dung. Không nên đặt tên theo số thứ tự test hoặc tên method vì khi refactor test, ý nghĩa nghiệp vụ dễ bị mất.

### Công thức đặt tên thực dụng

Một mẫu dễ áp dụng:

```text
<đối tượng nghiệp vụ> + <định danh nếu cần> + <điều kiện hiện tại>

order ORD-42 is paid
order ORD-404 does not exist
customer CUS-7 has an active subscription
inventory for SKU-9 is insufficient
payment for order ORD-42 already exists
user U-14 has no permission to view order ORD-42
```

Với những tình huống cần nhiều dữ liệu, tên có thể mô tả quan hệ:

```text
order ORD-42 belongs to tenant TENANT-A
order ORD-42 has two shippable items
customer CUS-7 has no saved delivery address
payment PAY-11 has already been captured
```

Tên không nhất thiết chứa mọi giá trị fixture. Cần chọn các đặc điểm **tạo ra nhánh hành vi** mà interaction kiểm tra. Ví dụ, tiền điều kiện “đơn đã thanh toán” thường quan trọng hơn timestamp tạo đơn, trừ khi timestamp quyết định response mà consumer sử dụng.

## 3. Đi từ hành vi consumer đến danh mục provider state

Giả sử `checkout-service` dùng `order-service` với bốn hành vi:

```http
GET /v1/orders/ORD-42
GET /v1/orders/ORD-404
POST /v1/orders/ORD-42/confirm
GET /v1/orders/ORD-43
```

Một danh mục state ban đầu:

| Interaction | Provider state | Dữ liệu phải chuẩn bị | Kết quả hợp đồng |
|---|---|---|---|
| Xem đơn đã thanh toán | `order ORD-42 is paid` | Đơn `ORD-42` tồn tại, trạng thái `PAID` | `200`, `status: PAID` |
| Xem đơn không tồn tại | `order ORD-404 does not exist` | Bảo đảm không có đơn `ORD-404` | `404`, mã lỗi `ORDER_NOT_FOUND` |
| Xác nhận đơn đã xác nhận | `order ORD-42 is already confirmed` | Đơn đã ở trạng thái không cho phép xác nhận lại | `409`, mã lỗi thích hợp theo API |
| Xem đơn đang xử lý | `order ORD-43 is pending` | Đơn `ORD-43` tồn tại, trạng thái `PENDING` | `200`, `status: PENDING` |

Từ bảng này, mỗi state handler cần một mục tiêu có thể kiểm chứng: chuẩn bị dữ liệu để **request cụ thể** đi vào đúng nhánh provider. Không cần tạo toàn bộ dữ liệu nghiệp vụ của hệ thống nếu các trường không liên quan; nhưng phải tạo đủ quan hệ và ràng buộc để controller/service trả response đúng.

Ví dụ, nếu `GET /v1/orders/ORD-42` còn lọc theo tenant, state `order ORD-42 is paid` có thể chưa đủ: cần quyết định rõ đơn thuộc tenant nào và request có danh tính gì. Khi hành vi phụ thuộc vào tenant, tên `order ORD-42 belongs to tenant TENANT-A and is paid` có thể rõ hơn; hoặc dùng tên state có tham số tenant và orderId.

## 4. Phân biệt state, test data và implementation của fixture

Ba khái niệm này liên quan nhưng không giống nhau:

| Thành phần | Nội dung | Chủ sở hữu |
|---|---|---|
| **Tên state trong pact** | Điều kiện logic mà consumer cần để verification | Consumer định nghĩa nhu cầu, hai bên thống nhất ý nghĩa |
| **Tham số state (nếu dùng)** | Những giá trị cụ thể như `orderId`, `tenantId`, `status` | Được mô tả trong pact theo khả năng version Pact đang dùng |
| **State handler/fixture** | Cách đưa provider vào điều kiện logic: seed DB, cấu hình mock downstream, chuẩn bị cache | Provider triển khai trong test của mình |

Tên `order ORD-42 is paid` không bắt provider phải chạy SQL `UPDATE orders SET status='PAID'`. Provider có thể dùng repository, gọi service chuẩn bị dữ liệu, tạo fixture qua API nội bộ phục vụ test, hoặc dùng test double cho dependency phù hợp.

Đây là cách bảo vệ **quyền tự chủ của provider**: nếu đổi cấu trúc database hoặc ORM, consumer pact không phải đổi miễn điều kiện “đơn đã thanh toán” và hành vi HTTP vẫn như thỏa thuận.

Ngược lại, không nên đặt tên `orders.status = 'P'` chỉ vì cột database hiện dùng ký hiệu `P`. Nó làm cho hợp đồng bị ràng buộc vào chi tiết triển khai mà consumer không có lý do cần biết.

## 5. Ví dụ Pact JVM: khai báo state trong consumer test

Consumer contract test dùng Pact DSL để mô tả interaction. Ví dụ Java rút gọn:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider pact) {

    PactDslJsonBody response = new PactDslJsonBody()
        .stringType("orderId", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalCents", 125000L);

    return pact
        .given("order ORD-42 is paid")
        .uponReceiving("checkout reads an already paid order")
        .path("/v1/orders/ORD-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(response)
        .toPact();
}
```

Giải thích:

- `given("order ORD-42 is paid")` nêu **tiền điều kiện** để provider verification chuẩn bị.
- `uponReceiving(...)` mô tả interaction; không phải tên state.
- `path(...)` và `method(...)` mô tả request consumer gửi.
- `stringValue("status", "PAID")` là **kỳ vọng response**, không phải chỉ dẫn để fixture tự ép provider trả một response giả.
- `stringType("orderId", "ORD-42")` cho phép giá trị ID khác ví dụ nếu hợp đồng không ràng buộc chính xác hơn.

Consumer test cần chạy **HTTP client thật của consumer** vào Pact mock server để sinh pact và kiểm tra cách client giải tuần tự hóa response. Việc consumer khai báo `given(...)` không có nghĩa nó được quyền gọi thẳng repository của provider. Provider state handler được gọi ở bước **provider verification**, không phải lúc consumer ứng dụng chạy trong production.

### Hai tên gần nhau nhưng khác trách nhiệm

```text
Provider state:
  "order ORD-42 is paid"
  -> Điều kiện tồn tại trước request.

Interaction description:
  "checkout reads an already paid order"
  -> Hành động tại ranh giới và mục đích tiêu thụ.

Expected response:
  200 + status PAID
  -> Kết quả provider phải thỏa mãn.
```

Không nên dùng cùng chuỗi `shouldReturn200` cho cả tên state và mô tả interaction. Khi tách đúng, người kiểm tra có thể hiểu thất bại đến từ **chuẩn bị dữ liệu** hay từ **response không phù hợp hợp đồng**.

## 6. Ánh xạ state name vào handler của provider Java/Spring

Phía provider có thể dùng JUnit 5 cùng Pact JVM để đọc pact và chạy verification trên Spring Boot server thật. Cấu trúc minh họa:

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderStateFixture fixture;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.ensurePaidOrder("ORD-42", 125000L);
    }

    @State("order ORD-404 does not exist")
    void missingOrder() {
        fixture.ensureOrderAbsent("ORD-404");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là ví dụ về cách nối các trách nhiệm, **không phải tệp có thể biên dịch độc lập**: dự án cần import/dependency Pact JVM, Spring Boot Test, cấu hình Broker và bean `OrderStateFixture` thuộc test scope. Phiên bản Pact/Spring có thể khác về package/import hoặc cấu hình loader; cần sử dụng API tương ứng với bộ dependency của ứng dụng.

Điểm chính:

1. `@State("order ORD-42 is paid")` **khớp chính xác tên** mà consumer đã đặt trong pact.
2. Tên Java method `paidOrderExists` có thể đổi khi refactor mà **không đổi giao ước**.
3. Fixture do provider sở hữu, tự đảm bảo `ORD-42` nhìn thấy được từ request HTTP.
4. Pact dùng `@TestTemplate` để xác minh interaction đã chọn, không chỉ kiểm tra rằng Spring context khởi động.
5. Dữ liệu fixture được chuẩn bị trước khi request Pact đi vào HTTP server.

Pact Broker chỉ là nguồn đọc hợp đồng và nơi có thể nhận kết quả verification. **Nó không chạy fixture**, không biết database provider được thiết kế thế nào và không bảo đảm state handler tồn tại. Tên trong pact phải được ánh xạ đúng tại provider runtime.

## 7. Thiết kế fixture: làm cho state thực sự chuẩn bị được

Một tên state rất rõ nhưng handler không thể tạo trạng thái tương ứng thì contract vẫn không đáng tin. Vì vậy, khi chọn tên, nên tự hỏi:

- Điều kiện này được biểu diễn bằng dữ liệu gì trong provider?
- Provider có quyền tạo/xóa hoặc mô phỏng dữ liệu đó ở môi trường test không?
- Dữ liệu cần được commit trước request HTTP không?
- Có dependency downstream nào ảnh hưởng nhánh xử lý không?
- Chạy lại handler nhiều lần có cho cùng điều kiện logic không?
- Nếu test chạy song song, state này có xung đột với state khác không?

Ví dụ fixture interface:

```java
// Thành phần test của provider, không thuộc Pact API.
interface OrderStateFixture {
    void ensurePaidOrder(String orderId, long totalCents);
    void ensurePendingOrder(String orderId);
    void ensureOrderAbsent(String orderId);
}
```

Tên phương thức của fixture có thể thiên về hành động (`ensurePaidOrder`, `ensureOrderAbsent`) vì **đây là code thiết lập dữ liệu**. Nhưng tên **provider state trong pact** nên thiên về điều kiện có thể quan sát (`order ORD-42 is paid`). Hai tên phục vụ hai đối tượng đọc khác nhau.

### 7.1. Handler phải bảo đảm trạng thái, không chỉ hy vọng dữ liệu tồn tại

Không đủ để viết:

```java
@State("order ORD-42 is paid")
void paidOrderExists() {
    // Hy vọng ORD-42 đã được người khác tạo trong database test.
}
```

Dù verification có thể tình cờ pass trên một môi trường, nó sẽ fail nếu database được reset. Handler nên thiết lập hoặc xác nhận tiền điều kiện một cách xác định. Với state “không tồn tại”, việc **không tạo dữ liệu** chưa chắc đủ: có thể đã có bản ghi còn sót từ test trước. `ensureOrderAbsent` cần làm cho điều kiện vắng mặt thực sự đúng trong môi trường test.

### 7.2. Idempotent setup giúp chạy lại an toàn

Một state setup tốt nên có tính **idempotent đối với test data**: gọi lại không làm tình huống thay đổi ngoài dự kiến.

Ví dụ:

```text
ensurePaidOrder("ORD-42", 125000):
  Nếu có bản ghi test cũ ORD-42:
    cập nhật/trả về đúng trạng thái cần thiết hoặc dọn bản ghi một cách an toàn.
  Nếu chưa có:
    tạo ORD-42 với status PAID, totalCents 125000.
  Bảo đảm các quan hệ cần thiết đã có.
  Hoàn tất commit trước khi verification gửi HTTP.
```

Đây là pseudocode mô tả hành vi cần thiết; không áp đặt cụ thể dùng SQL, JPA, JDBC hay REST setup endpoint. Với dữ liệu phụ thuộc khóa ngoại hoặc tính toán nghiệp vụ, setup cần tạo đủ quan hệ để endpoint hoạt động bình thường.

### 7.3. Cẩn trọng với transaction khi server chạy ở cổng động

Khi provider verification dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)`, state handler và HTTP request thường ở **các thread khác nhau**. Transaction của test method có thể chưa commit và không được HTTP request nhìn thấy.

```text
Test thread:
  @State -> repository.save(order) trong transaction chưa commit
  Pact -> HTTP GET /v1/orders/ORD-42

Server thread:
  Controller -> repository.findById("ORD-42")
  -> không nhìn thấy bản ghi -> 404
```

Vì thế nên chuẩn bị dữ liệu bằng một transaction phù hợp được **commit trước khi handler trả về**. Một implementation fixture có thể dùng `TransactionTemplate`, service transaction được gọi đúng qua Spring proxy hoặc phương pháp setup khác để bảo đảm visibility.

Không nên chỉ thêm `@Transactional` vào toàn bộ test class và mặc định mọi request HTTP cùng nhìn thấy state chưa commit. Đồng thời, cổng HTTP động không tự cô lập database, Redis, cache hay broker. Các tài nguyên này cần được thiết lập và dọn dẹp riêng.

## 8. Khi nào nên tham số hóa state?

Một nhóm có hàng chục pact cho các đơn `ORD-42`, `ORD-43` và `ORD-84`. Tạo hàng chục tên gần như giống nhau có thể làm catalog khó quản lý:

```text
order ORD-42 is paid
order ORD-43 is paid
order ORD-84 is paid
```

Nếu các điều kiện chỉ khác ID hoặc giá trị dữ liệu, có thể cân nhắc dùng **state có tham số**, khi phiên bản Pact JVM, specification và provider integration hỗ trợ.

Tên khi đó có thể ổn định theo ý nghĩa:

```text
State name: "an order exists with status"
Parameters:
  orderId: "ORD-42"
  status:  "PAID"
  totalCents: 125000
```

Một dạng minh họa phía consumer:

```java
.given(
    "an order exists with status",
    Map.of(
        "orderId", "ORD-42",
        "status", "PAID",
        "totalCents", 125000
    )
)
```

Phía provider, handler có thể nhận các tham số đó theo API của phiên bản Pact JVM đang dùng:

```java
@State("an order exists with status")
void orderWithStatus(Map<String, Object> params) {
    String id = (String) params.get("orderId");
    String status = (String) params.get("status");

    Number cents = (Number) params.get("totalCents");
    fixture.ensureOrderWithStatus(
        id, status, cents.longValue());
}
```

Ví dụ chỉ minh họa **ý tưởng tham số hóa và trách nhiệm handler**; cú pháp DSL, khả năng nhận map/tham số và cách parse giá trị phải được đối chiếu với bản Pact JVM thực tế. Đừng đoán rằng mọi phiên bản thư viện đều hỗ trợ cùng một chữ ký method.

### 8.1. Khi nào tham số hóa giúp ích?

Tham số hóa phù hợp khi:

- Cùng một loại tiền điều kiện được tái sử dụng với nhiều `orderId` hoặc `tenantId`.
- Fixture có logic thiết lập tương tự, khác chủ yếu ở dữ liệu.
- Các giá trị cần xuất hiện nhất quán giữa request của interaction và dữ liệu được chuẩn bị.
- Bộ công cụ và quy ước version đã hỗ trợ state parameters.

Nó giúp tránh sao chép nhiều handler có cùng logic, giảm phụ thuộc vào một ID cố định trong tên và tạo tên ổn định hơn khi ví dụ dữ liệu thay đổi.

### 8.2. Khi nào nên dùng tên state riêng?

Không phải mọi khác biệt nên giấu vào tham số. Ví dụ:

```text
an order exists with status = PAID
an order does not exist
a user cannot access the order
inventory is insufficient for checkout
```

Đây là **những loại tiền điều kiện khác nhau**, liên quan đến logic setup và hành vi khác nhau. Dùng một state `scenario` với hàng chục cờ như `exists=false`, `forbidden=true`, `simulateFailure=true` có thể khiến fixture không thể hiểu hoặc duy trì.

Một quy tắc thực dụng: **tham số hóa sự khác nhau về dữ liệu; đặt tên riêng cho sự khác nhau về ý nghĩa tình huống**.

## 9. Tên state phải gắn với request và response nhưng không lặp lại chúng

Tình huống dễ sai:

```text
State: "request returns 200"
Request: GET /v1/orders/ORD-42
Response: 200
```

Tên này không giúp chuẩn bị dữ liệu. Provider biết cần trả 200, nhưng không biết phải có đơn hàng gì hoặc ở trạng thái nào. Nếu handler đơn giản mock response bằng 200, test có thể xanh trong khi controller/service không xử lý đúng dữ liệu.

Thiết kế tốt hơn:

```text
State: "order ORD-42 is paid"
Request: GET /v1/orders/ORD-42
Response: 200 + status PAID
```

State nêu sự thật **trước request**; request nêu hành động quan sát được; response nêu cam kết của API. Ba phần liên kết với nhau nhưng không trùng nhiệm vụ.

Một điểm khác cần chú ý: `stringType("orderId", "ORD-42")` ở response chỉ kiểm tra kiểu chuỗi trong provider verification, không tự bảo đảm ID response bằng ID request. Nếu consumer cần sự nhất quán của ID, cần đưa ràng buộc hoặc kiểm thử quan hệ phù hợp vào thiết kế. Tên state không thay thế matcher.

## 10. Những state âm tính cũng phải chuẩn bị được

Provider state không chỉ dành cho trường hợp thành công. Các tình huống lỗi thường có dữ liệu hoặc điều kiện trước request:

| Tình huống | Tên state gợi ý | Điều fixture cần làm |
|---|---|---|
| Tài nguyên không tồn tại | `order ORD-404 does not exist` | Loại bỏ/đảm bảo không có tài nguyên với ID đó |
| Không đủ tồn kho | `inventory for SKU-9 is insufficient` | Thiết lập số lượng tồn kho dưới mức được đặt |
| Đã có thanh toán | `payment for order ORD-42 already exists` | Tạo một thanh toán có liên kết phù hợp |
| Quyền truy cập bị từ chối | `order ORD-42 belongs to another tenant` | Chuẩn bị quan hệ tenant và request identity nhất quán |
| Đơn bị khóa chỉnh sửa | `order ORD-42 is locked for modification` | Thiết lập trạng thái khóa nghiệp vụ mà API dùng |
| Phiên bản không còn mới | `order ORD-42 has version 5` | Chuẩn bị bản ghi phiên bản 5 cho request dùng phiên bản cũ |

Với lỗi về dữ liệu, **đừng chỉ mock toàn bộ controller trả 404 hoặc 409** nếu mục tiêu là xác minh mapping và logic HTTP thật của provider. Có thể fake dependency ở tầng phù hợp khi cần, nhưng fixture phải giữ được đường xử lý mà pact muốn kiểm tra.

Với sự cố hạ tầng khó tái tạo, chẳng hạn dependency tạm ngừng, có thể dùng test double hoặc fault injection, nhưng tên state phải diễn đạt điều kiện quan sát được (`payment dependency is unavailable`), và cần hiểu rằng verification đó chưa chứng minh lỗi thật ngoài production được xử lý trong mọi trường hợp.

### Quyền truy cập và tenant

Nếu hợp đồng phân biệt `403` và `404` để tránh lộ tài nguyên, provider state phải đủ rõ về **chủ sở hữu dữ liệu** lẫn **danh tính request**. Chỉ tạo một order “không thuộc user” nhưng không kiểm soát security context có thể cho kết quả thiếu ổn định. Khi cần, định nghĩa state riêng cho “order belongs to another tenant” và cấu hình identity của request pact phù hợp. Không đưa token thật hoặc thông tin người dùng nhạy cảm vào pact fixture.

## 11. Cô lập state để chạy CI song song và không phụ thuộc thứ tự

Một tên state tốt chưa bảo đảm test ổn định nếu fixture cùng sửa dữ liệu dùng chung. Các rủi ro thường gặp:

- Hai interaction cùng dùng `ORD-42`, một state đặt `PAID` và state khác đặt `PENDING`.
- Hai job CI trên cùng database cùng xóa/tạo cùng khóa chính.
- Test trước để lại cache làm provider đọc dữ liệu cũ.
- Fixture chuẩn bị DB A nhưng ứng dụng server kết nối DB B.
- Request HTTP chạy trước khi transaction setup commit.
- State handler chạy lại và tạo bản ghi trùng làm vi phạm unique constraint.
- `@State` tác động vào singleton hoặc mock shared mà test tiếp theo không reset.

Các kỹ thuật có thể kết hợp:

1. **Môi trường test cô lập:** database/schema hoặc Testcontainers được tách theo test suite/worker khi cần.
2. **Dữ liệu xác định:** ID/tenant được quy ước rõ, tránh phụ thuộc dữ liệu có sẵn.
3. **Thiết lập có thể lặp lại:** `ensure` hoặc upsert có kiểm soát thay vì append dữ liệu liên tục.
4. **Cleanup phù hợp:** dọn state sau interaction hoặc trước setup mới; đặc biệt cho cache, message queue và external resources.
5. **Commit trước request HTTP:** bảo đảm state chuẩn bị được nhìn thấy từ server thread.
6. **Không phụ thuộc thứ tự:** chạy bất kỳ interaction nào đơn lẻ vẫn có tiền điều kiện đúng.

Nếu dùng teardown callback của Pact JVM, cần kiểm tra cơ chế annotation, lifecycle và hỗ trợ của phiên bản thư viện; không nên giả định teardown luôn chạy sau mọi kiểu thất bại. Khi dữ liệu test có thể bị bỏ lại do tiến trình bị kill, môi trường cô lập/reset độc lập càng quan trọng.

Cổng HTTP động giúp tránh xung đột socket nhưng **không giải quyết xung đột database/Redis/message broker**. Đây là lý do tên state nên liên kết được với fixture rõ ràng, còn môi trường test cần có chính sách phân vùng tài nguyên.

## 12. Một provider state có thể được nhiều consumer tái sử dụng

Trong hệ thống nhiều service, `checkout-service` và `support-dashboard` đều có thể cần trạng thái “đơn đã thanh toán”. Có hai lựa chọn thiết kế:

- **Tên state chung theo nghiệp vụ:** `an order exists with status`, kèm tham số, nếu cả hai consumer thực sự dùng cùng ý nghĩa.
- **Tên state cụ thể theo ngữ cảnh:** `order ORD-42 is paid and visible to tenant TENANT-A`, nếu một consumer yêu cầu quyền truy cập hoặc dữ liệu khác biệt.

Điều nên tránh là tạo state kiểu `forCheckoutPact` hoặc `supportTestCase3` chỉ để phân biệt nguồn consumer. Khi thêm consumer mới, catalog có thể chứa nhiều state có cùng dữ liệu nhưng tên phụ thuộc test, gây sao chép fixture và khó hiểu.

Tuy vậy, không nên ép mọi consumer dùng chung một state quá rộng. Nếu hai consumer kiểm tra tiền điều kiện khác nhau, tên riêng có thể chính xác hơn, giúp tránh việc một handler tạo nhiều điều kiện phụ không liên quan chỉ để phục vụ tất cả.

### Quản lý thay đổi tên state

Tên state được ghi **bên trong pact đã công bố**, nên đổi tên là một thay đổi giao ước ở mức kiểm thử. Nếu provider xóa handler cũ trước khi tất cả pact liên quan được cập nhật, verification của consumer cũ có thể thất bại dù HTTP API chưa thay đổi.

Khi cần đổi tên:

1. Xác định các pact đang dùng tên cũ trong phạm vi phiên bản phải hỗ trợ.
2. Thêm handler/alias mới ở provider nếu cần giai đoạn chuyển tiếp.
3. Cập nhật consumer Pact test và công bố pact mới theo phiên bản consumer.
4. Xác minh các pact cần hỗ trợ từ consumer đang triển khai.
5. Chỉ bỏ tên cũ khi nó không còn được các pact cần verify tham chiếu.

Pact Broker giúp quản lý phiên bản pact và kết quả verification; nó **không tự chuyển tên state** giữa consumer và provider. Việc quản lý catalog và tiến trình đổi tên vẫn là trách nhiệm của nhóm phát triển.

## 13. Provider state và phiên bản hợp đồng trong CI/CD

Một quy trình ví dụ:

```text
checkout-service CI:
  - Chạy consumer test bằng HTTP client thật và Pact mock server
  - Sinh pact chứa state name/parameters
  - Publish pact theo consumer version lên Pact Broker

order-service CI:
  - Build phiên bản provider P
  - Khởi động provider test với state fixtures cô lập
  - Lấy pact theo selector thích hợp từ Broker
  - Ánh xạ từng state sang handler của provider
  - Chuẩn bị state -> gửi HTTP -> so khớp response
  - Publish verification result gắn provider version P

Trước deploy:
  - Đối chiếu các phiên bản consumer/provider và môi trường
  - Dùng can-i-deploy khi thông tin tương thích đã đầy đủ
```

Nếu một pact khai báo `order ORD-42 is paid` nhưng provider không có handler tương ứng, lỗi là **thiếu thiết lập state**. Nếu handler có nhưng không tạo đúng dữ liệu, lỗi là **fixture hoặc isolation**. Nếu state đúng mà provider trả JSON sai matcher, đó mới là bằng chứng rõ ràng về **sai lệch contract**. Cần phân loại đúng để không sửa nới matcher chỉ nhằm làm pipeline xanh.

Đừng coi kết quả provider verification xanh là bảo đảm mọi trạng thái nghiệp vụ đã được kiểm tra. Nó chỉ áp dụng cho **các interaction và state** có trong pact được chọn, với các version cụ thể đã được xác minh.

## 14. Liên hệ với Spring Cloud Contract

**Spring Cloud Contract** cũng cho phép định nghĩa request/response trong DSL, sinh provider tests và stub cho consumer. Tuy nhiên, nó **không dùng mặc nhiên cùng cơ chế tên `@State` của Pact**. Việc chuẩn bị dữ liệu cho generated provider tests thường nằm ở test base, setup method, test configuration hoặc fixture mà dự án tổ chức.

Điểm chung về tư duy:

- Mỗi test cần một **tiền điều kiện rõ nghĩa**.
- Provider cần có cách **chuẩn bị được tiền điều kiện đó**.
- Dữ liệu phải độc lập với test khác và tương thích với đường request được kiểm tra.
- Stub chỉ mô phỏng response theo hợp đồng; **provider tests/verification** mới kiểm tra provider thật.
- Kết quả phải gắn với artifact/build phù hợp trong CI.

Điểm khác biệt: trong Pact, consumer thường đặt tên state trong pact và provider ánh xạ qua state handler; trong Spring Cloud Contract, dữ liệu setup được liên kết với generated tests và DSL qua cơ chế của SCC. Không nên copy annotation `@State` của Pact vào một SCC project rồi cho rằng generated tests sẽ gọi nó.

## 15. Bài tập phân tích: đặt tên từ một yêu cầu mơ hồ

Yêu cầu của consumer:

> “Khi xác nhận một đơn hàng, tôi cần biết nếu đơn đã bị hủy thì API trả xung đột; còn đơn chờ xử lý thì xác nhận thành công.”

Bắt đầu bằng hai interaction khác nhau.

**Trường hợp A — đơn bị hủy:**

```text
Provider state: order ORD-51 is cancelled
Request: POST /v1/orders/ORD-51/confirm
Expected response: 409 + error.code = ORDER_ALREADY_CANCELLED
```

**Trường hợp B — đơn chờ xử lý:**

```text
Provider state: order ORD-52 is pending
Request: POST /v1/orders/ORD-52/confirm
Expected response: 200 + status = CONFIRMED
```

Điều cần ghi nhận:

- State `order ORD-51 is cancelled` yêu cầu tạo **đơn đã hủy trước request**, không phải gọi API confirm để tạo lỗi.
- State `order ORD-52 is pending` yêu cầu **đơn đang chờ**, không phải “response 200”.
- Hai request cùng một operation nhưng tiền điều kiện khác nhau nên có hành vi khác nhau.
- Fixture cần commit dữ liệu và tránh để hai test ảnh hưởng nhau.
- Nếu dùng state parameter, tên có thể được chuẩn hóa mà vẫn giữ sự khác biệt giữa `CANCELLED` và `PENDING`.
- Nếu API có quy tắc xác nhận khác theo tenant, request identity và fixture tenant cần được phối hợp.

Một bài kiểm tra tư duy hữu ích: **Nếu bỏ toàn bộ phần expected response và chỉ đọc tên state, người viết fixture có biết phải chuẩn bị dữ liệu gì không?** Nếu câu trả lời là “không”, tên state có thể còn quá mơ hồ.

## 16. Checklist thiết kế provider state

Trước khi công bố một pact hoặc đưa provider verification vào CI:

- [ ] Tên state mô tả **điều kiện trước request**, không mô tả một mã HTTP hay tên method test.
- [ ] Điều kiện được viết bằng **ngôn ngữ nghiệp vụ** mà consumer và provider cùng hiểu.
- [ ] Tên đủ cụ thể để provider tạo được fixture và chọn đúng nhánh xử lý.
- [ ] Không rò rỉ chi tiết database, ORM, bảng, transaction hoặc implementation nội bộ vào tên nếu consumer không cần biết.
- [ ] Dữ liệu trong fixture nhất quán với path, query, header, tenant và ID trong request pact.
- [ ] State handler ánh xạ **đúng tên** mà pact đang khai báo.
- [ ] Fixture có thể chạy lại, không phụ thuộc dữ liệu tồn tại từ lần test trước.
- [ ] Điều kiện “không tồn tại” được chuẩn bị chủ động; không chỉ bỏ qua thao tác seed.
- [ ] Transaction hoàn tất và dữ liệu được HTTP server nhìn thấy trước verification.
- [ ] Có kế hoạch cô lập và dọn dẹp tài nguyên khi chạy song song.
- [ ] Tham số hóa chỉ khi giúp giảm lặp và đã xác nhận thư viện đang dùng hỗ trợ.
- [ ] Những tình huống nghiệp vụ khác nhau không bị giấu trong một state tên mơ hồ.
- [ ] Khi đổi tên, các pact cũ cần hỗ trợ vẫn có handler phù hợp trong giai đoạn chuyển tiếp.
- [ ] Pact/verification result được công bố với version đúng và CI xác minh những interaction có liên quan.

**Kết luận:** Tên provider state là một giao ước kiểm thử giữa **nhu cầu của consumer** và **khả năng chuẩn bị dữ liệu của provider**. Tên tốt phát biểu một điều kiện cụ thể, có thể tái tạo và không phụ thuộc chi tiết triển khai. Khi kết hợp các state rõ nghĩa với fixture cô lập, Pact JVM provider verification và quản lý phiên bản trên Pact Broker, nhóm có bằng chứng đáng tin hơn để phát hiện thay đổi phá vỡ tích hợp trong Java/Spring mà vẫn giữ khả năng phát triển, triển khai độc lập.

