# Đặt tên consumer, provider và mô tả tương tác

Trong kiểm thử hợp đồng (contract testing), tên của các thành phần không chỉ để người đọc dễ hiểu. Tên **consumer** và **provider** là danh tính được sử dụng để liên kết hợp đồng, phiên bản ứng dụng và kết quả xác minh; mô tả **interaction** giúp đội phát triển biết chính xác hành vi tích hợp nào đang được bảo vệ. Đặt tên thiếu nhất quán có thể khiến Pact Broker lưu cùng một dịch vụ thành nhiều participant khác nhau, làm thiếu bằng chứng khi chạy `can-i-deploy` hoặc gây khó khăn khi tìm một tương tác thất bại.

Bài học này thuộc phần **Thiết kế hợp đồng**, tập trung vào cách đặt tên trong bối cảnh Java/Spring sử dụng Pact, Pact Broker và Spring Cloud Contract. Mục tiêu là phân biệt danh tính hệ thống với mô tả hành vi, xây dựng quy ước tên có thể duy trì qua nhiều phiên bản và biết cách dùng tên đó xuyên suốt consumer test, provider verification và CI/CD.

## 1. Phân biệt ba lớp thông tin: participant, interaction và provider state

Một hợp đồng HTTP giữa `checkout-service` và `orders-api` có thể được diễn đạt như sau:

> Khi `checkout-service` yêu cầu chi tiết đơn hàng đã xác nhận, `orders-api` trả về mã đơn hàng và trạng thái `CONFIRMED`; trước khi xác minh, provider phải có sẵn một đơn hàng đã xác nhận.

Ba phần này có vai trò khác nhau:

| Thành phần | Ví dụ | Trả lời câu hỏi | Tính ổn định mong muốn |
|---|---|---|---|
| Consumer name | `checkout-service` | Ứng dụng nào sử dụng giao diện? | Ổn định theo vòng đời ứng dụng |
| Provider name | `orders-api` | Ứng dụng nào cung cấp giao diện? | Ổn định theo vòng đời ứng dụng |
| Interaction description | `checkout retrieves a confirmed order by id` | Consumer đang thực hiện hành vi nào? | Ổn định theo mục đích nghiệp vụ của tình huống |
| Provider state | `order 42 is confirmed` | Provider phải được chuẩn bị ở trạng thái nào để kiểm tra tình huống? | Ổn định theo điều kiện dữ liệu/nghiệp vụ |
| Consumer/provider version | Git SHA của từng ứng dụng | Bản build nào đã tạo hoặc xác minh bằng chứng? | Bất biến theo bản build |

**Participant name** là danh tính logic của ứng dụng trong hệ sinh thái hợp đồng, không phải tên một HTTP request hay tên file test. **Interaction description** đặt tên cho một ví dụ về hành vi giao tiếp. **Provider state** đặt tên cho điều kiện tiên quyết ở phía provider. **Version** xác định bản phần mềm; vì vậy không được trộn version vào tên participant.

Một Pact có thể chứa nhiều interaction cho cùng một cặp consumer-provider. Mỗi interaction có thể dùng cùng endpoint nhưng khác provider state và kỳ vọng response, ví dụ đơn hàng tồn tại trả về `200` còn đơn hàng không tồn tại trả về `404`.

## 2. Nguyên tắc đặt tên consumer và provider

### 2.1. Đặt theo ứng dụng có trách nhiệm và vòng đời riêng

Nên đặt tên theo **đơn vị phần mềm mà nhóm phát triển hoặc vận hành có thể phát hành độc lập**, chẳng hạn:

- `checkout-service`: dịch vụ xử lý thanh toán đơn hàng, đóng vai trò consumer khi gọi `orders-api`.
- `orders-api`: dịch vụ cung cấp HTTP API quản lý đơn hàng, đóng vai trò provider trong cặp này.
- `inventory-worker`: tác vụ đồng bộ tồn kho, là consumer khi nhận thông điệp từ `orders-api`.

Nếu `checkout-service` cũng cung cấp API cho `mobile-bff`, nó là **provider trong cặp thứ hai**. Vai trò consumer/provider phụ thuộc vào từng ranh giới; tên ứng dụng vẫn giữ nguyên.

Với thư viện Java dùng chung để gọi API, ví dụ `orders-client-sdk`, thường nên đặt consumer name theo **ứng dụng thực sự chạy và triển khai SDK** chứ không tự động dùng tên thư viện. `web-checkout` và `batch-settlement` có thể cùng dùng SDK nhưng triển khai tại hai thời điểm khác nhau; nếu cả hai được ghi là `orders-client-sdk`, Pact Broker không phân biệt được các phiên bản đang chạy.

### 2.2. Dùng quy ước nhất quán, dễ tìm kiếm

Một quy ước thực dụng cho participant là tên hệ thống viết thường, các từ phân tách bằng dấu gạch ngang:

```text
checkout-service
orders-api
mobile-shop-bff
inventory-worker
```

Đây là **quy ước của đội**, không phải một cú pháp bắt buộc do Pact áp đặt. Giá trị quan trọng nhất là tên duy nhất, nhất quán và không đổi tùy môi trường.

Tên nên đáp ứng các tiêu chí:

1. **Độc nhất trong phạm vi Broker/registry.** Hai ứng dụng khác nhau không dùng chung một participant name.
2. **Gắn với ứng dụng, không gắn với môi trường.** Dùng `orders-api` ở dev, staging và production; thông tin môi trường được theo dõi riêng.
3. **Không nhúng version hoặc branch.** Dùng `checkout-service`, không dùng `checkout-service-v2` hay `checkout-feature-price` chỉ vì phát hành bản mới.
4. **Không gắn tên endpoint hoặc HTTP method.** `orders-api` là provider; `get-order-api` không phải một provider mới nếu chỉ là endpoint của ứng dụng đó.
5. **Không phụ thuộc hostname, cổng hoặc hạ tầng.** `orders-api` vẫn là ứng dụng đó khi chuyển host, Kubernetes namespace hoặc gateway.
6. **Có chủ sở hữu rõ ràng.** Nhóm biết participant tương ứng với repository, pipeline và artifact nào.

Cùng một chuỗi tên phải được dùng trong Pact test, cấu hình provider verification, lệnh publish, truy vấn Pact Broker và bước kiểm tra triển khai. Phân biệt chữ hoa/chữ thường hoặc thêm hậu tố một cách tùy tiện có thể tạo ra danh tính khác.

### 2.3. Các tên dễ gây lỗi

| Tên thiếu phù hợp | Vấn đề | Gợi ý |
|---|---|---|
| `service` | Không biết thuộc ứng dụng nào | `orders-api` |
| `orders-api-prod` | Trộn môi trường vào danh tính ứng dụng | `orders-api`, theo dõi production riêng |
| `orders-api-8080` | Gắn danh tính với cổng mạng | `orders-api` |
| `checkout-service-1.8.0` | Trộn version vào participant | `checkout-service` và version `1.8.0` |
| `GET-/orders/{id}` | Đây là mô tả endpoint, không phải provider | `orders-api` |
| `test-consumer` | Không đại diện ứng dụng sử dụng API | `web-checkout` hoặc tên ứng dụng thật |
| `orders-api-for-checkout` | Dễ tạo provider giả khi nhiều consumer dùng chung một dịch vụ | `orders-api` cho tất cả consumer cùng gọi provider này |

Có những trường hợp tên version là một phần của **sản phẩm API độc lập**, ví dụ hai dịch vụ thực sự tồn tại và triển khai riêng. Khi đó, hai tên có thể hợp lý. Điểm cần quyết định là vòng đời triển khai và trách nhiệm vận hành, không chỉ con số trong URL.

## 3. Đặt tên khi một provider phục vụ nhiều consumer

Giả sử `orders-api` có ba consumer:

| Consumer | Provider | Phần hợp đồng cần kiểm tra |
|---|---|---|
| `checkout-service` | `orders-api` | Đọc trạng thái đơn hàng trước khi thu tiền |
| `shipping-service` | `orders-api` | Đọc địa chỉ nhận hàng và trạng thái đủ điều kiện giao |
| `support-portal` | `orders-api` | Đọc lịch sử đơn hàng để hỗ trợ khách |

Ba consumer giữ ba participant name riêng nhưng dùng chung tên provider `orders-api`.

```mermaid
flowchart LR
    C[checkout-service] -->|Contract A| P[orders-api]
    S[shipping-service] -->|Contract B| P
    U[support-portal] -->|Contract C| P
    P --> V[Provider verification]
    V --> B[Pact Broker: từng cặp + phiên bản]
```

Cấu trúc này giúp provider xác minh từng cặp và xem consumer nào bị ảnh hưởng khi thay đổi một trường. Nếu `shipping-service` phụ thuộc vào `deliveryAddress` còn `checkout-service` không dùng trường đó, sự khác biệt xuất hiện trong các interaction tương ứng.

Không nên tạo `orders-api-for-checkout`, `orders-api-for-shipping` và `orders-api-for-support` nếu cả ba thực sự là cùng một dịch vụ. Việc làm đó phân mảnh kết quả verification và khó trả lời câu hỏi: phiên bản `orders-api` sắp triển khai đã đáp ứng tất cả consumer đang hoạt động hay chưa?

## 4. Mô tả interaction theo hành vi, không chỉ theo kỹ thuật

Trong Pact HTTP consumer test, phần mô tả interaction thường được khai báo bằng `uponReceiving(...)`. Tên này là thông điệp giải thích **mục đích của một lần giao tiếp cụ thể từ góc nhìn consumer**.

Một mô tả tốt cần trả lời:

- Consumer đang làm gì hoặc cần gì?
- Đối tượng nghiệp vụ hoặc trường hợp nào đang được xét?
- Điều gì làm tình huống này khác các interaction khác?

Ví dụ so sánh:

| Mô tả mơ hồ | Mô tả dễ hiểu hơn | Lý do |
|---|---|---|
| `GET test` | `checkout retrieves a confirmed order by id` | Có chủ thể, hành động và tình huống |
| `GET /orders/42` | `checkout retrieves an existing order by id` | Không khóa ý nghĩa vào ID fixture |
| `returns 200` | `support portal retrieves an order summary` | Mô tả mục đích thay vì chỉ status code |
| `negative case` | `checkout requests an order that does not exist` | Nêu rõ nhánh lỗi |
| `order API test` | `shipping reads delivery details for a shippable order` | Phân biệt nhu cầu vận chuyển |
| `test 1` | `checkout receives a validation error for an invalid order id` | Có thể nhận diện thất bại trong CI |

Một khuôn mẫu dễ dùng là:

```text
<consumer hoặc ngữ cảnh> <hành động> <đối tượng> <tình huống cần phân biệt>
```

Ví dụ: `checkout retrieves a confirmed order by id`, `shipping requests delivery details for an eligible order` hoặc `support reads an order that is cancelled`.

Không cần lặp tên provider trong mọi description khi hợp đồng đã có participant name. Nên ưu tiên ngôn ngữ nghiệp vụ rõ nghĩa, tránh chứa token, thời điểm build hoặc dữ liệu bí mật. Có thể viết tiếng Anh để đồng nhất với code Java của tổ chức hoặc dùng tiếng Việt nếu toàn nhóm hiểu; quan trọng là giữ cùng quy ước.

### 4.1. Một endpoint có thể có nhiều interaction

Với `GET /orders/{id}`, ít nhất ba tình huống có thể cần kiểm tra:

| Mô tả interaction | Provider state | Kỳ vọng phản hồi |
|---|---|---|
| `checkout retrieves a confirmed order by id` | `order 42 is confirmed` | `200`, JSON có trạng thái `CONFIRMED` |
| `checkout requests an order that does not exist` | `order 42 does not exist` | `404` theo schema lỗi đã thỏa thuận |
| `checkout requests an order without access` | `caller is not allowed to read order 42` | `403` hoặc quy tắc bảo mật được thiết kế |

Cùng method và path không đồng nghĩa cùng interaction. Nếu đặt mô tả chung là `GET order` cho mọi trường hợp, người đọc báo cáo sẽ khó xác định nhánh nào hỏng. Tên interaction nên phân biệt được các tình huống trong cùng cặp; không nhất thiết tạo một interaction riêng cho mọi ID hoặc mọi giá trị dữ liệu.

### 4.2. Phân biệt mô tả interaction với tên test Java

Trong consumer test thường có ba tên nằm gần nhau:

- **Tên phương thức `@Pact`:** tên hàm Java tạo Pact, nên ngắn gọn và phản ánh kịch bản.
- **Mô tả `uponReceiving`:** mô tả hành vi giao tiếp được lưu trong hợp đồng.
- **Tên phương thức `@Test`:** mô tả điều ứng dụng consumer chứng minh khi gọi mock provider.

Ba tên không buộc giống hệt nhau; chúng nên cùng nói về một hành vi để người đọc đối chiếu được khi test thất bại.

## 5. Ví dụ Pact JVM/JUnit 5 với tên nhất quán

Ví dụ dưới đây đặt danh tính ở cấp lớp và phương thức:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-api")
class CheckoutOrdersContractTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact confirmedOrderExists(PactDslWithProvider builder) {
        return builder
            .given("order 42 is confirmed")
            .uponReceiving("checkout retrieves a confirmed order by id")
                .method("GET")
                .path("/orders/42")
            .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body(new PactDslJsonBody()
                    .stringType("id", "42")
                    .stringValue("status", "CONFIRMED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "confirmedOrderExists")
    void checkoutCanReadConfirmedOrder(MockServer mockServer) {
        OrdersClient client = new OrdersClient(mockServer.getUrl());

        OrderDto order = client.findById("42");

        assertEquals("42", order.id());
        assertEquals("CONFIRMED", order.status());
    }
}
```

Đoạn mã minh họa sử dụng Pact JVM consumer JUnit 5; cần cấu hình dependency và các lớp `OrdersClient`, `OrderDto` trong dự án Java/Spring cụ thể. Phân tích tên:

1. `@PactTestFor(providerName = "orders-api")` chỉ định provider mà các interaction của test hướng tới.
2. `@Pact(consumer = "checkout-service")` khai báo participant tiêu thụ API.
3. `confirmedOrderExists` là tên phương thức Java tạo Pact.
4. `given("order 42 is confirmed")` khai báo **provider state**, không thực hiện thao tác seed dữ liệu ở phía consumer.
5. `uponReceiving("checkout retrieves a confirmed order by id")` đặt mô tả tình huống giao tiếp.
6. `checkoutCanReadConfirmedOrder` kiểm tra client thật gọi mock server và giải mã response.

Matcher `stringType("id", "42")` chấp nhận một chuỗi ID phù hợp kiểu và dùng `42` làm giá trị ví dụ; `stringValue("status", "CONFIRMED")` yêu cầu trạng thái khớp chính xác trong tình huống này. Quy tắc so khớp phải bám theo kỳ vọng thật của consumer. Không nên kiểm tra toàn bộ dữ liệu provider chỉ vì response có nhiều trường.

### 5.1. Thêm tình huống lỗi với mô tả riêng

Một interaction khác cùng cặp có thể khai báo:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("order 42 does not exist")
        .uponReceiving("checkout requests an order that does not exist")
            .method("GET")
            .path("/orders/42")
        .willRespondWith()
            .status(404)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("code", "ORDER_NOT_FOUND"))
        .toPact();
}
```

Mô tả interaction chỉ ra hành vi consumer, còn provider state nói dữ liệu nào phải có hoặc không được có. Khi test báo không khớp, nhóm biết ngay lỗi thuộc đường thành công hay trường hợp không tồn tại mà không phải đoán từ tên `test1`/`test2`.

Trong bộ test thực tế, mỗi phương thức `@Pact` cần được gắn với consumer test tương ứng để tạo pact từ các interaction đã kiểm tra. Không nên định nghĩa các interaction nhưng không chạy test sử dụng chúng.

## 6. Đặt tên provider state: điều kiện, không phải hướng dẫn thao tác

Provider verification chạy trên provider thật hoặc target được cấu hình. Với Pact, state được khai báo ở consumer bằng `given(...)` và ánh xạ tới handler ở provider bằng `@State(...)`. Nội dung chuỗi state cần khớp ở hai phía.

Tốt nhất, tên state mô tả **điều kiện nghiệp vụ có thể thiết lập lại**, ví dụ:

- `order 42 is confirmed`.
- `order 42 does not exist`.
- `customer 7 has no active subscription`.
- `inventory for sku A-100 is sufficient`.

Các tên như `insert order into database`, `run SQL 3` hoặc `mock repository` mô tả cách triển khai fixture, không nói rõ hành vi nghiệp vụ. Nếu sau này provider chuyển cơ sở dữ liệu hoặc đổi repository, điều kiện nghiệp vụ vẫn giữ nguyên; state handler có thể được sửa mà không phải đổi hợp đồng.

Ví dụ handler phía provider dùng Spring:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
@Provider("orders-api")
@PactBroker
class OrdersProviderContractTest {

    @Autowired
    OrderRepository orders;

    @State("order 42 is confirmed")
    void order42IsConfirmed() {
        orders.deleteAll();
        orders.save(new OrderEntity("42", "CONFIRMED"));
    }

    @State("order 42 does not exist")
    void order42DoesNotExist() {
        orders.deleteById("42");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là khung minh họa: để chạy thực tế, test phải thiết lập target HTTP phù hợp, cấu hình Broker, database cô lập và phần khởi tạo Spring Boot. `orders.deleteAll()` chỉ phù hợp với database kiểm thử chuyên biệt; tuyệt đối không trỏ fixture đến dữ liệu dùng chung hoặc production.

Tên state là một phần giao tiếp giữa consumer và provider; đổi chuỗi state tùy tiện sẽ khiến provider không tìm được handler tương ứng. Nếu cần thay đổi, nên cập nhật và xác minh hai phía theo quy trình hợp đồng.

### 6.1. Khi nào dùng provider state có tham số?

Nếu có nhiều đơn hàng với cùng điều kiện, Pact hỗ trợ mô hình state có tham số. Khi đó, giữ tên có ý nghĩa như `an order exists with status` và truyền các giá trị, ví dụ ID và trạng thái, trong metadata của state thay vì tạo hàng chục tên như `order 42 is confirmed`, `order 43 is confirmed`, `order 44 is confirmed`.

Khi thiết kế tham số, cần phân biệt điều kiện thật của kịch bản với giá trị minh họa. Dùng tham số giúp tái sử dụng state handler, nhưng mỗi interaction vẫn phải có mô tả riêng nếu hành vi và kỳ vọng khác nhau. Đừng dùng state quá chung như `database ready` khi test cần một trạng thái nghiệp vụ cụ thể.

## 7. Tên trong hợp đồng bất đồng bộ

Tên consumer/provider phụ thuộc vào chiều dữ liệu được trao đổi. Với kiểm thử message contract theo Pact, bên **tạo hoặc phát thông điệp** thường là provider; bên **đọc hoặc xử lý thông điệp** thường là consumer. Điều này có thể khác với cách gọi HTTP vì provider ở đây cung cấp một message thay vì endpoint.

Ví dụ `orders-api` phát sự kiện đơn hàng đã xác nhận và `billing-worker` tiếp nhận:

| Thành phần | Tên đề xuất | Ý nghĩa |
|---|---|---|
| Consumer | `billing-worker` | Thành phần xử lý sự kiện |
| Provider | `orders-api` | Thành phần phát sự kiện |
| Interaction description | `billing receives an order confirmed event` | Tình huống giao tiếp |
| Message type / event name | `order.confirmed` | Định danh nghiệp vụ của sự kiện |
| Provider state | `order 42 has been confirmed` | Điều kiện để provider tạo message |

Message interaction có thể kiểm tra payload và metadata như event type, schema version, content type và correlation ID nếu consumer phụ thuộc vào chúng. Tên interaction không thay thế event type trong payload hoặc metadata: một tên dùng để giải thích test, tên còn lại có thể là một phần giao thức tại runtime.

Không nên nhét tên Kafka topic, tên cluster hay URL broker vào tên participant chỉ vì chúng xuất hiện trong hạ tầng. Những thông tin đó có thể thay đổi mà ứng dụng consumer/provider vẫn là ứng dụng cũ.

## 8. Spring Cloud Contract: đặt tên file, thư mục và description

Spring Cloud Contract (SCC) có cách tổ chức khác Pact. Với kiểu provider-driven, hợp đồng thường được quản lý trong repository provider, từ đó sinh provider test và stub. Tên file cùng mô tả vẫn cần rõ ràng, nhưng tên thư mục **không tự động thay thế danh tính consumer-provider được quản lý trong Pact Broker**.

Một cách sắp xếp dễ hiểu:

```text
orders-api/
  src/test/resources/contracts/
    checkout-service/
      get-confirmed-order.groovy
      get-missing-order.groovy
    shipping-service/
      get-shippable-order.groovy
```

Trong ví dụ, folder mang tên consumer giúp nhóm tìm tập hợp contract liên quan, còn filename mô tả kịch bản. Có thể dùng quy ước `<action>-<scenario>.groovy`; hạn chế tên `contract1.groovy`, `test2.groovy` hoặc `response.groovy` vì không bộc lộ hành vi.

Ví dụ Groovy DSL:

```groovy
Contract.make {
    description "checkout retrieves a confirmed order by id"

    request {
        method GET()
        urlPath("/orders/42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "42",
            status: "CONFIRMED"
        )
    }
}
```

`description` nên phản ánh cùng nhu cầu với `uponReceiving` ở Pact: tên một hành vi tích hợp cụ thể. Nếu cùng endpoint có nhiều trường hợp, tạo các contract có filename và description khác nhau; ví dụ `get-missing-order.groovy` với kỳ vọng `404`.

Khi đổi tên file hoặc thư mục SCC, cần xem cấu hình sinh test và đóng gói stub artifact vì cách tổ chức có thể liên quan đến vị trí contract và các stub được phân phối. Đặc biệt, hai contract mô tả **cùng request** nhưng khác response chỉ vì khác trạng thái có thể cần cấu hình request matcher, priority hoặc scenario phù hợp; folder name và description tự chúng không đủ để stub server phân biệt hai request giống nhau.

## 9. Giữ tên xuyên suốt từ test đến Pact Broker và CI/CD

Một naming convention chỉ hữu ích khi các bước sử dụng cùng danh tính. Với Pact, có thể truy vết chuỗi như sau:

```text
Consumer test
  @Pact(consumer = "checkout-service")
  @PactTestFor(providerName = "orders-api")
            |
            v
Pact artifact
  consumer: checkout-service
  provider: orders-api
  interactions: checkout retrieves a confirmed order by id
            |
            v
Pact Broker
  checkout-service@consumer-version
  orders-api@provider-version
  verification result theo cặp
            |
            v
CI/CD can-i-deploy
  participant + version + environment
```

Ví dụ trong pipeline: consumer build `checkout-service` tạo pact và publish cùng Git SHA của consumer; provider build `orders-api` lấy pact liên quan, chạy verification và publish kết quả cùng Git SHA của provider. Trước khi triển khai, `can-i-deploy` dùng tên participant và version đúng với các bản đã publish; sau khi triển khai, hệ thống ghi nhận deployment vào Broker.

Nếu consumer publish tên `checkout-service` nhưng provider test cấu hình `checkout`, hoặc lệnh `can-i-deploy` hỏi `checkout-app`, các chuỗi đó có thể bị coi là participant khác nhau. Hậu quả có thể là thiếu pact, không thấy verification result, hoặc cổng triển khai thiếu bằng chứng.

Cần tách bốn loại thông tin:

| Loại | Ví dụ | Mục đích |
|---|---|---|
| Participant name | `checkout-service` | Danh tính ứng dụng |
| Version | `8f12c0a` | Danh tính bản build |
| Branch | `main` | Luồng phát triển |
| Environment | `production` | Nơi version đang chạy hoặc dự kiến triển khai |

Không đưa `main` hay `production` vào participant name để giải quyết nhu cầu chọn pact. Pact Broker có cơ chế theo dõi branch/version và deployment/release riêng; pipeline nên sử dụng các thông tin đó đúng mục đích.

### 9.1. Đổi tên participant là thay đổi cần quản lý

Giả sử nhóm muốn đổi tên `orders-api` thành `order-management-service`. Nếu chỉ sửa `@Provider` ở provider test, trong khi consumer còn tạo pact cho `orders-api`, Broker có thể nhìn thấy hai provider identity và không liên kết được các kết quả xác minh.

Trước khi đổi tên, cần có kế hoạch cập nhật đồng bộ:

1. Xác định tất cả consumer, provider test và pipeline đang sử dụng tên cũ.
2. Chọn một tên chuẩn và thông báo với các nhóm sở hữu consumer.
3. Cập nhật mã tạo pact và cấu hình provider verification theo lộ trình phối hợp.
4. Publish pact cùng verification result cho danh tính mới trước khi dùng làm cổng triển khai.
5. Theo dõi các consumer version vẫn còn hoạt động dưới tên cũ cho đến khi đã hoàn tất chuyển đổi.

Không đổi tên chỉ để đẹp hơn khi lợi ích không đủ lớn so với chi phí chuyển tiếp. Nếu chỉ đổi hostname, package Java hoặc nội bộ repository mà ứng dụng vẫn là cùng một participant, thường không cần đổi tên trong Broker.

## 10. Quy ước mô tả giúp debug khi contract test thất bại

Một báo cáo lỗi dễ xử lý cần cho thấy được **ai** gọi **ai**, **tình huống nào** và **điều kiện dữ liệu nào**. Ví dụ:

```text
Consumer:    checkout-service
Provider:    orders-api
Interaction: checkout retrieves a confirmed order by id
Given:       order 42 is confirmed
Request:     GET /orders/42
Expected:    200, status = "CONFIRMED"
Actual:      200, status = "PENDING"
```

Nhờ tên rõ ràng, nhóm xác định đây là thay đổi ý nghĩa nghiệp vụ hoặc fixture chưa được thiết lập đúng mà không cần tìm một test có tên chung `getOrderTest` giữa hàng trăm test.

Những nguyên tắc hữu ích:

- **Một interaction, một lý do tồn tại rõ ràng.** Không tạo thêm tương tác chỉ khác ID mẫu nếu hành vi như nhau.
- **Mô tả theo kỳ vọng nghiệp vụ.** Tránh tên bị ràng buộc quá mức vào implementation hiện tại.
- **Mô tả không thay thế assertion.** Tên có rõ đến đâu thì request/response matcher vẫn phải kiểm tra phần dữ liệu quan trọng.
- **Giữ mô tả nhất quán trong pull request và log.** Khi thay đổi hợp đồng, người review có thể xác định interaction nào thay đổi.
- **Không dùng dữ liệu nhạy cảm trong tên.** ID khách hàng thật, email hoặc token không nên xuất hiện trong pact artifact hay log CI.

## 11. Bài thực hành thiết kế tên cho một luồng tích hợp

Giả sử một hệ thống Spring gồm:

- `purchase-bff` nhận yêu cầu mua hàng từ ứng dụng web.
- `inventory-api` cung cấp tồn kho.
- `payment-service` xử lý thanh toán.
- `notification-worker` nhận sự kiện thanh toán hoàn tất từ `payment-service`.

Hãy đặt tên theo từng ranh giới thay vì gộp tất cả vào tên `purchase-system`.

| Consumer | Provider | Interaction description đề xuất | Provider state đề xuất |
|---|---|---|---|
| `purchase-bff` | `inventory-api` | `purchase checks stock for an available sku` | `sku A-100 has sufficient stock` |
| `purchase-bff` | `inventory-api` | `purchase checks stock for an unavailable sku` | `sku A-100 is out of stock` |
| `purchase-bff` | `payment-service` | `purchase creates a payment for a valid order` | `order 42 is eligible for payment` |
| `notification-worker` | `payment-service` | `notification receives a payment completed event` | `payment 17 has completed` |

Hai dòng đầu có cùng participant nhưng là hai interaction khác nhau vì trạng thái và kết quả phải khác nhau. Dòng cuối là **message contract**: `payment-service` phát thông điệp còn `notification-worker` tiêu thụ thông điệp. Không nhất thiết có HTTP request từ `notification-worker` đến `payment-service`.

Khi triển khai Pact trong Java/Spring, hãy giữ tên participant chính xác như bảng, chọn các description theo tình huống và map state string tới fixture provider có thể tái tạo. Khi triển khai SCC, dùng các tên tương đương trong đường dẫn file và description rồi kiểm tra cách sinh test/stub theo các nhóm consumer.

## 12. Checklist trước khi công bố hợp đồng

- [ ] Tên consumer đại diện cho ứng dụng sử dụng giao diện và có vòng đời phát hành xác định.
- [ ] Tên provider đại diện cho ứng dụng cung cấp giao diện; các consumer dùng chung một provider identity khi cùng gọi dịch vụ đó.
- [ ] Participant name không chứa môi trường, cổng, hostname, branch hoặc version build.
- [ ] Tên được dùng nhất quán trong consumer test, provider verification, Broker và CI/CD.
- [ ] Mô tả mỗi interaction thể hiện hành vi và tình huống đủ để phân biệt với interaction khác.
- [ ] Provider state mô tả điều kiện nghiệp vụ, không mô tả thao tác SQL hoặc chi tiết fixture.
- [ ] Các state string trong pact có handler tương ứng ở provider và chạy độc lập.
- [ ] Tên phương thức Java, description và assertion cùng phản ánh một tình huống.
- [ ] Hợp đồng HTTP hoặc message chỉ kiểm tra dữ liệu mà consumer thực sự phụ thuộc.
- [ ] Nếu dùng SCC, tên folder, filename và `description` phản ánh nhóm consumer và kịch bản; quy tắc đóng gói stub được xác định rõ.
- [ ] Consumer/provider version, branch và environment được lưu bằng metadata hoặc tính năng phù hợp thay vì nhúng vào participant name.
- [ ] Mọi kế hoạch đổi tên participant có lộ trình cập nhật các cặp tích hợp còn hoạt động.

Đặt tên chính xác giúp hợp đồng trở thành tài liệu kỹ thuật có thể đọc được và bằng chứng có thể truy vết. **Consumer/provider name** xác định quan hệ giữa các ứng dụng; **interaction description** giải thích hành vi được bảo vệ; **provider state** định nghĩa điều kiện để xác minh; **version và environment** xác định bằng chứng áp dụng ở đâu. Khi các lớp thông tin được phân biệt và dùng nhất quán, Pact Broker có thể theo dõi đúng tương thích theo từng cặp, còn Spring Cloud Contract giúp tổ chức test và stub rõ ràng cho từng tình huống tích hợp.

