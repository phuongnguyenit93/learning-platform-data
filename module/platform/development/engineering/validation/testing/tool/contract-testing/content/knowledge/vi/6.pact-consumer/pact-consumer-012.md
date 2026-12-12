# Tránh ghi pact file bằng tay hoặc kiểm thử bằng lời gọi giả lập thay cho client

Trong **consumer-driven contract testing**, một tệp Pact không chỉ là JSON mô tả HTTP API. Nó cần được **sinh từ bài kiểm thử có chạy mã consumer thực sự**: consumer gửi request đến Pact mock server, mock server kiểm tra request, trả response đã khai báo và consumer xử lý response đó. Sau khi test đạt, Pact được dùng để xác minh provider thật.

Hai cách làm rất dễ tạo kết quả **xanh giả** là **tự viết/chỉnh sửa tệp Pact JSON bằng tay** và **gửi một HTTP request được dựng riêng trong test thay vì gọi client production**. Cả hai có thể tạo ra Pact nhìn hợp lệ, thậm chí khiến provider verification thành công, nhưng bỏ qua lỗi nằm trong đường gọi HTTP thật của ứng dụng.

Bài học thuộc phần **Pact consumer** trong thực hành tự động hóa contract testing bằng Java/Spring, Pact, Pact Broker và Spring Cloud Contract. Ta sẽ phân biệt nguồn tạo hợp đồng với tài liệu mô tả, nhận diện hai anti-pattern, xây dựng consumer test gọi client thật và kết nối kết quả với provider verification, quản lý phiên bản cùng CI/CD.

## 1. Pact cần chứng minh điều gì ở phía consumer?

Giả sử `checkout-app` (consumer) cần gọi `order-service` (provider) để tạo đơn hàng:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "C-101",
  "sku": "SKU-01",
  "quantity": 2
}
```

Provider trả về một ví dụ thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "O-9001",
  "status": "CREATED"
}
```

Đối với checkout, mã `201`, trường `orderId` và giá trị `status = CREATED` là những thành phần cần thiết để tiếp tục luồng xác nhận đơn. Giá trị cụ thể của `orderId` có thể thay đổi. Đây là API minh họa trong bài, không phải quy tắc bắt buộc của Pact.

Một consumer contract test hữu ích cần đi qua toàn bộ đường sau:

```mermaid
flowchart TD
    A[Test gọi chức năng hoặc adapter thật của consumer]
    B[Client thật serialize DTO và gửi HTTP]
    C[Pact mock server kiểm tra request]
    D[Mock server trả response mẫu]
    E[Client thật giải mã response và xử lý status]
    F[Test xác nhận kết quả hoặc lỗi của client]
    G[Pact file được sinh từ tương tác]
    A --> B --> C --> D --> E --> F --> G
```

Cần tách hai loại bằng chứng:

| Bước | Điều có thể chứng minh | Điều chưa thể chứng minh |
|---|---|---|
| **Consumer test** chạy với Pact mock server | Client consumer có thể gửi request phù hợp và xử lý response đã cam kết | Provider thật có đáp ứng request đó hay không |
| **Provider verification** chạy với Pact đã publish | Một phiên bản provider trả response phù hợp với các tương tác đã định nghĩa | Pact có thật sự đại diện cho client production nếu consumer test được viết sai |
| **Pact Broker** lưu version và kết quả | Những cặp phiên bản nào đã được xác minh với nhau | Consumer test có thực thi client thật hay chỉ gửi request giả lập |

Điều kiện đầu tiên là nền tảng của toàn bộ chuỗi: **nếu Pact không được sinh từ hành vi consumer thật, sự tương thích sau đó có thể chỉ là tương thích với một mô tả tưởng tượng**.

## 2. Anti-pattern thứ nhất: ghi tệp Pact JSON bằng tay

Pact file chứa các trường như tên consumer/provider, danh sách `interactions`, request, response, provider state, matcher, generator và metadata specification. Vì có dạng JSON, người mới có thể nghĩ rằng chỉ cần soạn file rồi đẩy lên Pact Broker.

Ví dụ cấu trúc **rút gọn, chỉ để đọc hiểu, không phải artifact để publish**:

```json
{
  "consumer": { "name": "checkout-app" },
  "provider": { "name": "order-service" },
  "interactions": [
    {
      "description": "create order",
      "request": {
        "method": "POST",
        "path": "/orders",
        "headers": { "Content-Type": "application/json" },
        "body": {
          "customerId": "C-101",
          "sku": "SKU-01",
          "quantity": 2
        }
      },
      "response": {
        "status": 201,
        "body": {
          "orderId": "O-9001",
          "status": "CREATED"
        }
      }
    }
  ]
}
```

Không có dữ kiện nào trong JSON này chứng minh mã `checkout-app` đã gửi đúng `POST /orders` hay đã serialize trường `customerId` chính xác. Ví dụ, nếu client production sử dụng cấu hình Jackson khiến request gửi `customer_id`, còn Pact viết tay vẫn ghi `customerId`, provider có thể vượt qua verification theo tệp JSON trong khi consumer thật tích hợp thất bại.

Tự tạo/sửa Pact bằng tay còn dẫn đến:

- **Trôi khỏi mã nguồn:** sửa client mà quên Pact hoặc ngược lại; test không nhận biết khác biệt.
- **Matcher sai nghĩa:** vô tình cố định một ID ngẫu nhiên hoặc nới điều kiện enum/mã lỗi quá rộng.
- **Thiếu khả năng tái tạo:** CI không thể sinh lại đúng tệp đó từ mã consumer tại một commit.
- **Mất dấu nguồn gốc:** file mới được chỉnh tay nhưng vẫn publish dưới version consumer cũ.
- **Tín hiệu triển khai sai:** Pact Broker ghi nhận provider đáp ứng một bản mô tả không được kiểm chứng bởi client thực.

**Cách làm đúng:** dùng Java DSL trong consumer test làm nguồn mô tả; để Pact sinh JSON khi test chạy. Có thể **đọc, diff, lưu build artifact và review** Pact file đã sinh. Nếu nội dung sai, sửa DSL hoặc mã client, chạy lại test và kiểm tra đầu ra mới. Không sửa file sinh ra để làm provider verification xanh.

Sự khác biệt này quan trọng khi so với **Spring Cloud Contract**: ở Spring Cloud Contract, định nghĩa contract DSL có thể là nguồn do nhóm quản lý để sinh provider test và stub. Với luồng **Pact consumer-driven**, tệp Pact JSON là artifact sinh ra từ consumer test, không nên trở thành nguồn thủ công tách rời consumer.

## 3. Anti-pattern thứ hai: gửi request ngay trong test thay cho client thật

Một lỗi tinh vi hơn là **có dùng Pact Java DSL và mock server** nhưng code test lại tự xây dựng HTTP request:

```java
@Test
@PactTestFor(pactMethod = "createOrderPact")
void manualRequestCanPass(MockServer mockServer) {
    // SAI MỤC TIÊU: đoạn này không gọi OrderClient của ứng dụng.
    RestClient testOnlyHttp = RestClient.builder()
        .baseUrl(mockServer.getUrl())
        .build();

    ResponseEntity<String> response = testOnlyHttp.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .body("""
            {"customerId":"C-101","sku":"SKU-01","quantity":2}
            """)
        .retrieve()
        .toEntity(String.class);

    assertEquals(HttpStatus.CREATED, response.getStatusCode());
}
```

Đây là **đoạn mã anti-pattern**, không phải mẫu cần áp dụng. Mock server có thể nhận một request khớp DSL, test trả xanh và Pact được sinh. Tuy nhiên, đường gọi HTTP của `OrderClient` production chưa từng chạy.

| Lỗi của client thật | Vì sao test thủ công không phát hiện? |
|---|---|
| Client gọi `/api/orders`, API yêu cầu `/orders` | Test tự viết đường dẫn đúng |
| Client dùng `PUT` thay vì `POST` | Test tự chọn `POST` |
| Serializer gửi `customer_id` thay vì `customerId` | Test dùng JSON chuỗi đã được viết sẵn |
| Client quên header bắt buộc | Test tự gắn header |
| Client map `orderId` sang field sai | Test chỉ đọc response `String` |
| Client không xử lý `404` hoặc `409` đúng | Test chỉ bao phủ response thành công của request tự dựng |

Gửi một HTTP request hợp lệ vào Pact mock server chỉ chứng minh **đoạn code tạo request ấy** hoạt động. Nếu đoạn code sống riêng trong test và lặp lại cấu trúc request bằng tay, không có bằng chứng về HTTP adapter mà ứng dụng thực sử dụng.

**Lưu ý phân biệt:** dùng một HTTP client thư viện như `RestClient` trong test hoàn toàn có thể hợp lệ nếu chính **adapter production** sử dụng client ấy và được gọi trực tiếp trong test. Sai lầm là **thay thế adapter** bằng một đoạn code test dựng lại request theo ý mình.

### Không mock chính HTTP adapter

Một biến thể khác cũng không tạo ra consumer contract test hữu ích:

```java
OrderClient orderClient = mock(OrderClient.class);
when(orderClient.createOrder("C-101", "SKU-01", 2))
    .thenReturn(new CreatedOrder("O-9001", "CREATED"));

CreatedOrder result = orderClient.createOrder("C-101", "SKU-01", 2);
assertEquals("CREATED", result.status());
```

Mockito ở đây đang thay thế **chính đối tượng cần kiểm thử**. Không có request HTTP nào chạy qua `OrderClient`, Pact mock server không thể quan sát method, path, header hoặc JSON serialization. Mock một hệ thống phụ thuộc khác ngoài ranh giới đang kiểm tra có thể phù hợp; nhưng không mock mất phần adapter chịu trách nhiệm giao tiếp với provider.

## 4. Thiết kế client Java/Spring để có thể kiểm thử mà không gọi provider thật

Consumer cần có một adapter HTTP có thể thay đổi **base URL** hoặc cấu hình transport, trong khi giữ nguyên đường tạo request, DTO, serializer và cách xử lý response. Ví dụ dùng Spring `RestClient` (Spring Framework 6.1 trở lên):

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record CreateOrderRequest(String customerId, String sku, int quantity) {}
record CreatedOrder(String orderId, String status) {}

public final class OrderClient {
    private final RestClient http;

    public OrderClient(RestClient http) {
        this.http = http;
    }

    public CreatedOrder createOrder(String customerId, String sku, int quantity) {
        CreateOrderRequest request =
            new CreateOrderRequest(customerId, sku, quantity);

        CreatedOrder created = http.post()
            .uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(CreatedOrder.class);

        if (created == null || created.orderId() == null) {
            throw new IllegalStateException("Missing orderId in response");
        }
        return created;
    }
}
```

Đây là ví dụ rút gọn cho hành vi client. Dự án thật có thể sử dụng `WebClient`, `RestTemplate`, Feign hoặc client tự viết; giữ adapter mà production dùng thay vì chuyển sang một thư viện khác chỉ để test dễ viết. Các thành phần như authorization interceptor, HTTP message converter, serializer, timeout hoặc error mapping cần cấu hình nhất quán nếu ảnh hưởng giao tiếp đang kiểm tra.

Với Spring Boot, thông thường có thể inject `RestClient.Builder` từ application context, cấu hình base URL từ properties, rồi tạo `OrderClient`. Khi test, cấu hình endpoint về `mockServer.getUrl()`; phần còn lại phải đi qua client production. Không nên hard-code cổng mock server vì có thể xung đột khi chạy nhiều test trên CI.

## 5. Khai báo Pact bằng Java DSL

Với Pact JVM và JUnit Jupiter, phần khai báo tương tác có thể viết như sau:

```java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;

@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact createOrderPact(PactDslWithProvider pact) {
    return pact
        .given("customer C-101 exists and SKU-01 has stock")
        .uponReceiving("create an order for customer C-101")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body("""
                {
                  "customerId": "C-101",
                  "sku": "SKU-01",
                  "quantity": 2
                }
                """)
        .willRespondWith()
            .status(201)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringType("orderId", "O-9001")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

Ý nghĩa từng phần:

1. `@Pact` xác định consumer/provider và gắn tương tác vào cặp dịch vụ cần xác minh.
2. `given(...)` đặt tên **provider state** cần chuẩn bị ở giai đoạn provider verification. Consumer test không tạo đơn hay tồn kho trong database provider thật.
3. `uponReceiving(...)` mô tả tình huống, giúp report rõ hành vi.
4. `method`, `path`, `headers`, `body` mô tả request mà client phải gửi.
5. `willRespondWith` chuyển sang response kỳ vọng; `status(201)` là một cam kết quan trọng với consumer.
6. `stringType("orderId", "O-9001")` dùng `O-9001` làm giá trị mẫu, cho phép provider trả ID chuỗi khác; `stringValue("status", "CREATED")` giữ giá trị enum cố định.
7. `toPact()` kết thúc builder để thư viện tạo tương tác trong hợp đồng.

**Không đánh đồng “định nghĩa Pact” với “test client”.** Đoạn Java DSL trên chỉ mô tả yêu cầu của consumer; nếu chưa có test gọi adapter thật thì vẫn thiếu một nửa bằng chứng.

### Không ràng buộc response quá mức

Pact nên chứa những điều consumer thật sự dựa vào. Nếu `orderId` được sinh ngẫu nhiên, không ép provider luôn trả chính xác `O-9001`. Nếu client rẽ nhánh theo `status = CREATED`, cần ràng buộc đúng giá trị này thay vì chỉ yêu cầu một chuỗi tùy ý. Nếu provider có các field không được consumer đọc, tránh sao chép mọi metadata vào Pact và khiến thay đổi vô hại thành lỗi hợp đồng.

## 6. Consumer test đúng: gọi OrderClient thật qua Pact mock server

Thay vì dựng JSON thủ công như anti-pattern, dùng `OrderClient` đã định nghĩa ở mục 4:

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.web.client.RestClient;
import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
class OrderClientPactTest {

    // Đặt phương thức @Pact createOrderPact(...) ở mục 5 vào lớp này.

    @Test
    @PactTestFor(pactMethod = "createOrderPact")
    void createOrderCallsProductionClient(MockServer mockServer) {
        RestClient restClient = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();
        OrderClient client = new OrderClient(restClient);

        CreatedOrder order = client.createOrder("C-101", "SKU-01", 2);

        assertNotNull(order);
        assertNotNull(order.orderId());
        assertEquals("CREATED", order.status());
    }
}
```

Ví dụ này minh họa cách ghép **Pact JUnit 5 extension** với adapter production. Khi đưa vào dự án, cần đặt phương thức `createOrderPact` trong lớp test, thêm import/dependency Pact, JUnit, Spring và JSON converter thích hợp. API hoặc package có thể thay đổi giữa các phiên bản Pact JVM; cần sử dụng cùng một bộ dependency tương thích với Java/Spring/JUnit hiện hành.

Trong test này, `OrderClient` tạo DTO, chính serializer của Spring biến DTO thành JSON, client gửi request vào mock server rồi giải mã response thành `CreatedOrder`. Nếu có lỗi thay `customerId` bằng `customer_id`, đổi `POST` thành `PUT` hoặc sửa `/orders` thành `/api/orders` trong mã client, Pact có thể phát hiện request khác hợp đồng.

Trên ứng dụng thực tế, nếu `RestClient` được cấu hình bằng interceptor/custom ObjectMapper, đừng tạo một `RestClient` rút gọn làm mất các cấu hình ảnh hưởng request. Hãy tái sử dụng cấu hình client mà production dùng và chỉ thay URL bằng mock server. Mục tiêu là **chạy đường gọi HTTP thực**, không chỉ chạy cùng tên class với hành vi đã bị cắt bỏ.

### Cần assertion gì ngoài việc mock server nhận request?

Pact mock server xác minh tương tác HTTP đã định nghĩa, nhưng test cũng cần kiểm tra **consumer hiểu response**:

- Có đọc được `orderId` từ JSON thành kiểu dữ liệu ứng dụng cần không?
- Có xử lý đúng `status = CREATED` hoặc trường phân nhánh nghiệp vụ khác không?
- Với response lỗi, client có chuyển HTTP status và mã lỗi thành exception/kết quả được use case xử lý không?
- Với `204 No Content`, client có tránh cố deserialize một body không tồn tại không?

Nếu chỉ assert `HTTP 201` mà không đi qua response mapping, một lỗi giải mã JSON vẫn có thể bị bỏ sót. Tương tác Pact và assertion trên kết quả client đóng hai vai trò bổ sung cho nhau.

## 7. Tách lỗi nghiệp vụ thành tương tác độc lập

Giả sử `order-service` trả `404` và mã `CUSTOMER_NOT_FOUND` khi mã khách hàng không tồn tại:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact missingCustomerPact(PactDslWithProvider pact) {
    return pact
        .given("customer C-404 does not exist")
        .uponReceiving("reject order for a missing customer")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body("""
                {"customerId":"C-404","sku":"SKU-01","quantity":2}
                """)
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "CUSTOMER_NOT_FOUND"))
        .toPact();
}
```

Consumer test phải **gọi client hoặc use case thật** và kiểm tra cách ứng dụng xử lý `404`. Ví dụ, `RestClient.retrieve()` có thể ném ngoại lệ cho status 4xx/5xx theo cấu hình mặc định; test nên xác nhận client chuyển ngoại lệ đó thành kết quả miền nghiệp vụ hoặc lỗi có nghĩa, nếu đó là hành vi production. Không thể kiểm tra điều này bằng cách tạo một request test riêng rồi assert raw status.

Khi provider xác minh, `given("customer C-404 does not exist")` cần một provider state độc lập. Không được yêu cầu tương tác tạo đơn thành công hoặc xóa khách hàng chạy trước để “chuẩn bị” tình huống. Nếu có nhiều tình huống như hết hàng, quyền truy cập bị từ chối hoặc xóa đơn thành công, khai báo từng tương tác riêng theo hành vi consumer cần xử lý.

| Tình huống | Điều consumer cần | Vì sao cần chạy client thật |
|---|---|---|
| Tạo đơn thành công | `201`, `orderId`, `status` | Kiểm tra request serialization và response mapping |
| Khách hàng không tồn tại | `404`, `CUSTOMER_NOT_FOUND` | Kiểm tra nhánh xử lý lỗi |
| Hết hàng | `409`, mã `OUT_OF_STOCK` | Kiểm tra trạng thái nghiệp vụ consumer hiểu |
| Xóa thành công | `204`, không có body | Kiểm tra client không cố parse JSON |

Không cần một tương tác riêng cho mọi ID khách hàng nếu hành vi không đổi. Hãy ưu tiên những khác biệt có ảnh hưởng tới cách consumer quyết định và xử lý response.

## 8. Sửa hợp đồng ở nguồn, không sửa output sinh ra

Khi test hoặc provider verification thất bại, đừng chỉnh JSON Pact trực tiếp để đạt kết quả xanh. Cần xác định nơi có sai lệch:

| Hiện tượng | Nơi sửa thích hợp |
|---|---|
| Client gửi path sai | Adapter hoặc base-path config của consumer |
| Client gửi field request sai | DTO, serializer, cấu hình client hoặc kỳ vọng API đã thống nhất |
| DSL kỳ vọng sai mã status | Phương thức `@Pact` sau khi xác nhận lại thỏa thuận API |
| Matcher quá chặt với ID biến đổi | Matcher trong DSL rồi sinh lại Pact |
| Matcher quá rộng với mã lỗi/enum | Khai báo giá trị chính xác trong DSL |
| Provider thiếu field consumer cần | Provider implementation hoặc quy trình phối hợp thay đổi hợp đồng |
| File Pact không đổi sau khi code thay | Cấu hình chạy test, output artifact hoặc test bị bỏ qua |

Tệp sinh ra có thể nằm ở `target/pacts`, `build/pacts` hoặc nơi được cấu hình khác, tùy build tool và Pact JVM. Có thể xem diff file để phát hiện thay đổi method, path, status, header, matcher. Tuy nhiên **diff không chứng minh test đã chạy**. Tái sinh file từ test đạt rồi mới publish.

Một lỗi CI phổ biến là publish **Pact artifact còn sót lại từ lần build trước** khi test hiện tại không chạy hoặc bị skip. Tổ chức pipeline sao cho đầu ra được lấy từ lần consumer test thực tế vừa hoàn thành và chỉ publish sau khi xác nhận test quan trọng đã được chạy, đạt yêu cầu.

## 9. Provider verification và Pact Broker cần đầu vào đáng tin

Sau khi consumer test đạt, Pact file có thể được công bố lên **Pact Broker** kèm **phiên bản consumer**. Pipeline phía provider lấy Pact liên quan, chuẩn bị provider state tương ứng, gửi request đến ứng dụng Spring thật rồi so sánh response với hợp đồng. Kết quả verification được công bố cùng **phiên bản provider**:

```mermaid
flowchart TD
    A[Client production của consumer]
    B[Consumer test với Pact mock server]
    C[Pact sinh ra từ test đạt]
    D[Pact Broker + consumer version]
    E[Provider verification với Spring app thật]
    F[Verification result + provider version]
    G[Kiểm tra tương thích trước deploy]
    A --> B --> C --> D --> E --> F --> G
```

Provider verification Pact JVM với JUnit 5 thường có cấu trúc như sau:

```java
@Provider("order-service")
@PactBroker
class OrderProviderPactTest {

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @State("customer C-101 exists and SKU-01 has stock")
    void readyToCreateOrder() {
        fixture.resetOrders();
        fixture.insertActiveCustomer("C-101");
        fixture.setStock("SKU-01", 10);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là bộ khung minh họa, cần cấu hình ứng dụng, import, dependency Pact, địa chỉ và thông tin truy cập Broker. `fixture` là helper do dự án tự cài đặt. Mỗi state nên chuẩn bị dữ liệu kiểm thử độc lập, ổn định; không phụ thuộc trạng thái test trước hoặc dữ liệu môi trường dùng chung.

**Broker không biết consumer test có chạy client thật hay không.** Nó ghi nhận nội dung Pact và kết quả provider verification gắn phiên bản. Nếu consumer test sai từ đầu, provider có thể vượt qua một Pact không đại diện cho traffic thực. Trước triển khai, `can-i-deploy` có thể dùng dữ liệu xác minh của các phiên bản đã khai báo trong Broker, nhưng không có công cụ nào biến request do test tự viết thành bằng chứng về client production.

### Liên hệ Spring Cloud Contract

Spring Cloud Contract thường quản lý định nghĩa contract DSL để **sinh provider tests và stub**, còn Pact theo hướng consumer-driven sinh Pact từ consumer tests. Tuy chiến lược sở hữu hợp đồng khác nhau, **consumer test của cả hai vẫn cần gọi adapter thật** khi giao tiếp với mock/stub. Một stub Spring Cloud Contract đúng không giúp phát hiện lỗi client nếu test chỉ dựng request thủ công; một provider verification Pact thành công cũng không sửa được nguồn tạo Pact sai.

## 10. Đưa kiểm soát này vào CI/CD

Một pipeline cần đảm bảo thứ tự bằng chứng:

1. **Chạy JUnit consumer tests thực sự.** Kiểm tra test discovery; “0 tests” hoặc test bị skip không được hiểu là đã xác minh contract.
2. **Chạy adapter production trỏ tới Pact mock server.** Giữ serializer, DTO, header/interceptor và error mapping quan trọng.
3. **Sinh Pact từ lượt test hiện tại.** Không sửa JSON, không lấy artifact cũ làm kết quả mới.
4. **Chỉ publish sau khi test đạt.** Gắn consumer version/commit chính xác khi gửi Pact lên Broker.
5. **Provider xác minh trên ứng dụng thật.** Chuẩn bị state độc lập và publish result kèm provider version chính xác.
6. **Kiểm tra tương thích trước triển khai.** Dùng thông tin version và verification phù hợp với các môi trường đang chạy, có thể qua `can-i-deploy` khi Broker được cấu hình đầy đủ.

Minh họa logic pipeline:

```text
Consumer CI:
  compile -> run real-client Pact tests -> generate Pact
          -> publish Pact + consumer version

Provider CI:
  start provider + prepare isolated data -> verify Pact interactions
          -> publish result + provider version

Deploy:
  evaluate compatibility of selected consumer/provider versions
          -> allow or block deployment
```

Nếu một thay đổi client làm request sai mà Pact consumer test vẫn xanh, hãy xem lại test trước khi công bố Pact mới. Đừng sửa xanh bằng cách thêm một request dựng tay cho khớp DSL hoặc nới matcher tới mức chấp nhận mọi response.

## 11. Chẩn đoán kết quả xanh giả và lỗi test

| Tín hiệu | Khả năng | Bước tiếp theo |
|---|---|---|
| Pact mock server báo không khớp request | Client thật gửi method/path/header/body khác DSL | Đối chiếu request thực với API và test |
| Test xanh dù client production bị thay đổi ở đường gọi | Test có thể chỉ gửi HTTP thủ công hoặc mock chính adapter | Xác nhận test gọi method production thực |
| Mock server khớp nhưng assertion client lỗi | DTO mapping hoặc nhánh xử lý response sai | Kiểm tra serializer/error handling của client |
| Test chạy mà không có Pact mới | JUnit extension/output config, test bị bỏ qua hoặc artifact cũ | Kiểm tra JUnit discovery và cấu hình sinh file |
| Provider verification lỗi | Provider state thiếu hoặc response provider không khớp Pact | Kiểm tra dữ liệu fixture và provider implementation |
| Pact trên Broker không giống file vừa sinh | Publish sai artifact/version hoặc có bước chỉnh tay | Tái sinh từ test đạt và xác định đúng nguồn publish |
| Local xanh, CI thất bại | Khác JDK, JUnit, Pact JVM hoặc cấu hình client | So sánh môi trường và resolved dependencies |

Một câu hỏi tự kiểm tra rất hữu ích: **nếu HTTP method, path, tên JSON field hoặc cách xử lý response trong client production bị thay đổi sai, test Pact consumer có phát hiện được không?** Nếu câu trả lời là “không” cho một phần mà hợp đồng đáng lẽ bảo vệ, test có thể chưa đi qua đúng mã hoặc DSL chưa diễn đạt đủ kỳ vọng.

## 12. Checklist trước khi công bố Pact

- [ ] `@Pact` khai báo tương tác đúng consumer/provider; file Pact được sinh tự động sau consumer test.
- [ ] Consumer test gọi **client/adapter thật**, không dựng request độc lập trong test.
- [ ] Không mock chính client cần kiểm thử; Pact mock server chỉ thay thế **provider phía HTTP**.
- [ ] DTO, serializer và các interceptor/header có ý nghĩa được dùng nhất quán với ứng dụng production.
- [ ] Test có assertion trên kết quả hoặc lỗi mà client thực xử lý, ngoài việc Pact kiểm tra request.
- [ ] Matcher linh hoạt với dữ liệu được phép thay đổi, chính xác với enum/mã lỗi và status mà consumer phụ thuộc.
- [ ] Mỗi tình huống có provider state độc lập, không phụ thuộc thứ tự chạy.
- [ ] JUnit Jupiter và Pact extension thực sự chạy; không bỏ qua test quan trọng.
- [ ] Pact được sinh từ lần chạy hiện tại; không chỉnh JSON để làm test xanh và không publish artifact cũ.
- [ ] Pact Broker lưu đúng consumer version, provider verification gắn đúng provider version.
- [ ] CI/CD chỉ đánh giá tương thích dựa trên kết quả xác minh của những phiên bản sẽ triển khai.

**Ghi nhớ:** một tệp Pact viết tay có thể là tài liệu hợp lệ, còn một request test dựng thủ công có thể khiến mock server trả kết quả thành công. Nhưng **consumer-driven contract testing có ý nghĩa** khi Pact được sinh từ bài test chạy **client thật của consumer** và client xử lý response theo hợp đồng. Đây là nền tảng để Pact Broker, provider verification và CI/CD phát hiện sớm thay đổi phá vỡ tích hợp giữa các dịch vụ Java/Spring.
