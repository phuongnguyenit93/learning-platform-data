# Mô tả tương tác HTTP bằng Java DSL

Trong **Pact consumer-driven contract testing**, consumer diễn đạt những request mà nó thực sự gửi và những response mà nó cần nhận bằng một tập hợp **tương tác (interactions)**. Với ứng dụng Java/Spring, có thể dùng **Pact JVM Java DSL** để mô tả các tương tác HTTP đó ngay trong mã test. Khi consumer test chạy với Pact mock server, thư viện kiểm tra cách consumer gọi HTTP và tạo hợp đồng (*Pact file*) để provider xác minh về sau.

Bài học thuộc phần **Pact consumer** của thực hành contract testing trong Java/Spring. Trọng tâm là viết và hiểu từng dòng Java DSL, từ provider state, method/path/query/header/body đến status, matcher và phản hồi lỗi; đồng thời kết nối consumer test với Pact Broker, provider verification và CI/CD. Ví dụ sử dụng Pact JVM theo phong cách `RequestResponsePact` và `PactDslWithProvider`. API và tên artifact có thể khác giữa các dòng phiên bản, vì vậy dự án phải đối chiếu tài liệu của **phiên bản Pact JVM thực tế đang dùng**.

## 1. Một tương tác HTTP trong Pact bao gồm những gì?

Xét consumer `checkout-app` gọi provider `order-service` để tạo đơn hàng. Một tương tác điển hình có thể được đọc như sau:

```text
GIVEN  Khách hàng C-101 hợp lệ; sản phẩm SKU-01 còn hàng
WHEN   Consumer gửi POST /orders với JSON đặt hàng
THEN   Provider trả 201 và JSON có orderId, status=CREATED
```

Trong Pact Java DSL, ý nghĩa được ánh xạ thành:

| Thành phần | DSL thường dùng | Vai trò |
|---|---|---|
| Định danh consumer/provider | `@Pact(consumer = ..., provider = ...)` | Gắn tương tác với hai bên của hợp đồng |
| Provider state | `given("...")` | Tên điều kiện dữ liệu cần có khi provider được xác minh |
| Mô tả tương tác | `uponReceiving("...")` | Tên hành vi để đọc báo cáo dễ hơn |
| Request | `method`, `path`, `query`, `headers`, `body` | Điều consumer phải gửi tới mock server |
| Response | `willRespondWith()`, `status`, `headers`, `body` | Điều consumer kỳ vọng từ provider |
| Matcher | `stringType`, `integerType`, `stringValue`, ... | Phân biệt kiểu dữ liệu, giá trị cố định hoặc mẫu hợp lệ |
| Hoàn thành định nghĩa | `toPact()` | Kết thúc builder và tạo mô hình Pact |

**Điều quan trọng:** phương thức định nghĩa `@Pact` **chưa phải consumer test hoàn chỉnh**. Để kiểm tra consumer, test cần khởi tạo **mã HTTP client thật của ứng dụng**, trỏ nó tới Pact mock server, gọi một hành vi nghiệp vụ và xác nhận kết quả. Nếu chỉ xây dựng JSON Pact mà không gọi client, lỗi serialization, header hoặc đường dẫn trong consumer sẽ không được phát hiện.

## 2. Xác định hợp đồng HTTP trước khi viết Java

Giả sử API minh họa của `order-service` nhận:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "C-101",
  "sku": "SKU-01",
  "quantity": 2
}
```

Khi khách hàng hợp lệ và tồn kho đủ, provider cam kết trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "O-9001",
  "status": "CREATED"
}
```

Trong ví dụ này, consumer cần biết: `201` là thành công, `orderId` là chuỗi dùng để chuyển sang trang xác nhận, và `status` phải có giá trị `CREATED` để cập nhật giao diện. `orderId` có thể thay đổi giữa các request; không nên buộc mọi provider luôn trả đúng `O-9001`.

Phạm vi hợp đồng được chọn theo **những gì consumer thực sự phụ thuộc**. Nếu provider còn trả `createdAt`, `internalTraceId` hoặc metadata khác mà checkout không sử dụng, không cần ràng buộc các trường ấy chỉ để sao chép toàn bộ response hiện tại. Ngược lại, nếu consumer xử lý cụ thể header `Location` hoặc mã lỗi, chúng phải được phản ánh trong tương tác phù hợp.

### Phân biệt dữ liệu ví dụ với quy tắc phải đúng

| Dữ liệu trong tương tác | Cách diễn đạt phù hợp | Lý do |
|---|---|---|
| Request `customerId = C-101` | Giá trị cố định nếu provider state được chuẩn bị cho `C-101` | Request phải khớp dữ liệu kiểm thử |
| Request `quantity = 2` | Giá trị cố định cho tình huống mua hai sản phẩm | Tránh gửi số lượng khác rồi xác minh sai tình huống |
| Response `status = CREATED` | Matcher giá trị chính xác | Consumer thường rẽ nhánh theo trạng thái |
| Response `orderId = O-9001` | Matcher kiểu chuỗi hoặc mẫu ID theo nhu cầu | Mã định danh có thể thay đổi |
| Status HTTP `201` | Giá trị chính xác | Thay đổi status có thể phá vỡ logic consumer |

## 3. Khai báo phụ thuộc và môi trường test

Với Pact JVM JUnit 5, một dự án Maven có thể khai báo module consumer test:

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version>${pact.version}</version>
    <scope>test</scope>
</dependency>
```

Giá trị `pact.version` phải được quản lý và chọn theo JDK/JUnit của dự án. Nếu test dùng Spring `RestClient` như ví dụ bên dưới, cần phiên bản Spring Framework hỗ trợ `RestClient` (Spring Framework 6.1 trở lên) và những thành phần JSON cần thiết; ở dự án Boot cũ có thể dùng HTTP client thực tế khác. `spring-boot-starter-test` thường cung cấp JUnit Jupiter trong những dòng Spring Boot phù hợp. Cần đảm bảo Maven Surefire hoặc Gradle test task thực sự chạy trên **JUnit Platform**, tránh trường hợp test được biên dịch nhưng không được khám phá.

Với Gradle Kotlin DSL, phần dependency của cùng ý tưởng là:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("au.com.dius.pact.consumer:junit5:PACT_VERSION")
}

tasks.test {
    useJUnitPlatform()
}
```

`PACT_VERSION` là chỗ điền phiên bản, không phải artifact version có thể tải về. Nếu dự án đã quản lý Pact bằng version catalog hoặc BOM tương ứng, dùng cơ chế quản lý đó để tránh trộn các phiên bản Pact JVM trong cùng test runtime.

## 4. Viết tương tác HTTP bằng Pact Java DSL

Ví dụ sau định nghĩa một Pact cho tình huống tạo đơn hàng:

```java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;

@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact createOrderContract(PactDslWithProvider builder) {
    String requestJson = """
        {
          "customerId": "C-101",
          "sku": "SKU-01",
          "quantity": 2
        }
        """;

    return builder
        .given("customer C-101 exists and SKU-01 has stock")
        .uponReceiving("create order for active customer")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body(requestJson)
        .willRespondWith()
            .status(201)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringType("orderId", "O-9001")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

Đây là **phương thức định nghĩa hợp đồng**, cần đặt trong lớp consumer test dùng Pact JUnit 5 extension. Cần hiểu từng đoạn:

1. **`@Pact`:** đặt tên consumer và provider mà hợp đồng nối với nhau. Định danh phải nhất quán với tên dùng khi publish Pact và xác minh ở phía provider.
2. **`given(...)`:** ghi nhận provider state. Khi *consumer test* chạy, Pact mock server không khởi tạo khách hàng hay tồn kho thật. Khi *provider verification* chạy, provider cần tự chuẩn bị đúng trạng thái này.
3. **`uponReceiving(...)`:** đặt mô tả tình huống. Nên dùng một tên nói rõ hành vi, tránh `test1` hoặc `caseA`.
4. **`method` và `path`:** xác định HTTP method và đường dẫn. `/orders` khác `/orders/`; nếu client thêm base path hoặc đổi sang `PUT` ngoài ý định, Pact mock server có thể báo request không khớp.
5. **`headers`:** mô tả header mà consumer gửi hoặc mong nhận. `Content-Type` có ý nghĩa với JSON body, nhưng tránh bắt các header không liên quan như request ID do framework tự tạo.
6. **`body(requestJson)`:** mô tả request JSON của tình huống. Với request có dữ liệu biến đổi, có thể dùng DSL matcher thay vì cố định toàn bộ giá trị.
7. **`willRespondWith` và `status(201)`:** chuyển sang kỳ vọng response. Status phải phù hợp với hành vi mà consumer xử lý.
8. **`PactDslJsonBody`:** định nghĩa cấu trúc và bộ quy tắc khớp JSON, thay vì so sánh chuỗi response một cách thiếu linh hoạt.
9. **`toPact()`:** hoàn tất tương tác để test extension sử dụng.

### Matcher trong response: kiểu dữ liệu và giá trị chính xác

Trong đoạn mã:

```java
.body(new PactDslJsonBody()
    .stringType("orderId", "O-9001")
    .stringValue("status", "CREATED"))
```

`stringType("orderId", "O-9001")` đưa ra giá trị ví dụ cho mock server nhưng khi provider xác minh sẽ yêu cầu `orderId` là **chuỗi**, không buộc bằng `O-9001`. `stringValue("status", "CREATED")` diễn đạt **giá trị cố định** mà consumer phụ thuộc. Nếu consumer thực sự yêu cầu ID có mẫu cụ thể, có thể dùng matcher regex thích hợp; đừng chỉ dùng `stringType` rồi ngầm cho rằng Pact đã xác minh định dạng ID.

Các họ matcher như `integerType`, `decimalType`, `stringMatcher` và matcher cho danh sách/đối tượng giúp đặc tả cấu trúc linh hoạt hơn. Chọn matcher theo *ý nghĩa miền dữ liệu*: “bất kỳ chuỗi” là điều kiện yếu hơn “chuỗi thuộc danh sách enum được hỗ trợ”; một kiểu khớp rộng có thể khiến Pact bỏ lọt thay đổi mà consumer không xử lý được.

## 5. Dùng Pact mock server để kiểm tra client thật

Mục tiêu của consumer test là chứng minh `checkout-app` tạo ra request phù hợp với DSL và xử lý được response đã hứa. Ví dụ sau ghép hợp đồng ở mục 4 với một client Spring đơn giản. Giả định dùng Java 17+ và Spring `RestClient`:

```java
// Các import Pact/JUnit/Spring tương ứng cần có trong lớp test.
@ExtendWith(PactConsumerTestExt.class)
class CheckoutOrderContractTest {

    @Pact(consumer = "checkout-app", provider = "order-service")
    RequestResponsePact createOrderContract(PactDslWithProvider builder) {
        return builder
            .given("customer C-101 exists and SKU-01 has stock")
            .uponReceiving("create order for active customer")
                .method("POST")
                .path("/orders")
                .headers("Content-Type", "application/json")
                .body("""
                    {"customerId":"C-101","sku":"SKU-01","quantity":2}
                    """)
            .willRespondWith()
                .status(201)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("orderId", "O-9001")
                    .stringValue("status", "CREATED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createOrderContract")
    void consumerCreatesOrder(MockServer mockServer) {
        OrderClient client = new OrderClient(
            RestClient.builder().baseUrl(mockServer.getUrl()).build());

        OrderResponse response = client.createOrder(
            new OrderRequest("C-101", "SKU-01", 2));

        assertNotNull(response.orderId());
        assertEquals("CREATED", response.status());
    }
}

record OrderRequest(String customerId, String sku, int quantity) {}
record OrderResponse(String orderId, String status) {}

final class OrderClient {
    private final RestClient http;

    OrderClient(RestClient http) {
        this.http = http;
    }

    OrderResponse createOrder(OrderRequest request) {
        return http.post()
            .uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(OrderResponse.class);
    }
}
```

Đoạn mã trên minh họa **cấu trúc test và client**, cần bổ sung các import còn thiếu (`PactConsumerTestExt`, `PactTestFor`, `MockServer`, Jupiter assertions, `RestClient`, `MediaType`...), dependency và cấu hình JSON của dự án. Hai cách viết định nghĩa ở mục 4 và mục 5 là **cùng một tương tác được trình bày ở hai mức chi tiết**, không phải hai tương tác bắt buộc phải đặt trong cùng lớp.

Trình tự khi chạy test:

```mermaid
flowchart TD
    A[JUnit Jupiter chạy consumer test] --> B[Pact extension khởi tạo mock server]
    B --> C[OrderClient gửi HTTP đến mock server]
    C --> D{Request có khớp Pact?}
    D -->|Có| E[Mock server trả response mẫu]
    D -->|Không| F[Test thất bại do request lệch hợp đồng]
    E --> G[Consumer giải mã và kiểm tra kết quả]
    G --> H[Tạo hoặc cập nhật Pact file theo cấu hình]
```

`mockServer.getUrl()` cung cấp địa chỉ mock server hiện tại; không nên hard-code `localhost:8080` hoặc cảng cố định vì có thể trùng cổng với ứng dụng khác trong CI. Kiểm tra `assertNotNull` và `assertEquals` là bước xác nhận **client xử lý response**; ngoài ra, Pact mock server xác minh request mà client đã gửi theo tương tác khai báo. Nếu client không gửi đúng body, method, path hoặc header cần thiết, test phải thất bại.

Trong ứng dụng lớn, nên dùng **HTTP adapter thực của consumer** thay cho client nhỏ tạo riêng để test, có thể cấu hình base URL qua dependency injection. Mục tiêu là bắt được thay đổi trong mã consumer; test một client giả được viết lại để khớp Pact không đem lại bằng chứng hữu ích.

### Tại sao `given` không tạo dữ liệu ở phía consumer?

Pact mock server trả response đã khai báo chứ không chạy database hay nghiệp vụ của `order-service`. `given("customer C-101 exists and SKU-01 has stock")` chỉ **đặt tên một điều kiện để provider chuẩn bị sau này**. Consumer test không cần khởi động provider thật. Khi provider verification chạy, provider phải có handler hoặc fixture đưa hệ thống vào đúng trạng thái trước request tương ứng.

## 6. Mô tả query parameter, path và header

Không phải tương tác nào cũng là POST JSON. Với API đọc đơn hàng:

```http
GET /orders/O-9001?includeHistory=true HTTP/1.1
Accept: application/json
```

Một tương tác minh họa có thể dùng:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact readOrderWithHistory(PactDslWithProvider builder) {
    return builder
        .given("order O-9001 exists with history")
        .uponReceiving("read order including history")
            .method("GET")
            .path("/orders/O-9001")
            .query("includeHistory=true")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("orderId", "O-9001")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

Đoạn code cố ý chỉ đưa các trường response mà consumer dùng; trong thực tế, nếu lịch sử đơn hàng là dữ liệu consumer cần đọc thì **phải bổ sung matcher cho chính cấu trúc lịch sử đó**. Việc khai báo `includeHistory=true` trong request nhưng không kiểm tra dữ liệu lịch sử sẽ không đủ để bảo vệ phần hành vi đó.

Một số lưu ý:

- **Path và query là hai phần khác nhau:** `.path("/orders/O-9001")` không bao gồm `?includeHistory=true`. Hãy tách query bằng DSL phù hợp.
- **Thứ tự tham số query thường không mang ý nghĩa nghiệp vụ**, nhưng cách mã hóa, giá trị lặp lại và sự có mặt/vắng mặt có thể quan trọng. Không nên dựa vào thứ tự chuỗi tình cờ khi consumer gửi nhiều tham số.
- **Header có thể được thư viện HTTP tự sinh:** xác nhận những header mà consumer thực sự cần kiểm soát, chẳng hạn `Accept`, `Content-Type` hoặc header định danh tính năng, và tránh khóa những header không ổn định.
- **Path parameter thay đổi:** nếu consumer gọi nhiều ID khác nhau, dùng matcher path được phiên bản Pact hỗ trợ, cùng ví dụ hợp lệ; nhưng provider state và dữ liệu test vẫn phải rõ ràng, không chọn một regex quá rộng làm qua mọi đường dẫn.

## 7. Tách tình huống thành công, lỗi nghiệp vụ và response không body

Mỗi tương tác nên phản ánh **một tình huống mà consumer xử lý**, không phụ thuộc tương tác trước. Chẳng hạn khi tạo đơn cho khách hàng không tồn tại:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact missingCustomer(PactDslWithProvider builder) {
    return builder
        .given("customer C-404 does not exist")
        .uponReceiving("create order with unknown customer")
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

Consumer test tương ứng phải gọi client và kiểm tra **cách client chuyển response lỗi thành kết quả hoặc ngoại lệ có ý nghĩa**. Ví dụ `RestClient.retrieve()` thường ném exception với status 4xx/5xx nếu không có xử lý tùy biến; test cần phản ánh logic xử lý thực của client, chứ không giả sử nó luôn trả DTO thành công. Provider state `customer C-404 does not exist` được chuẩn bị độc lập khi provider xác minh, thay vì trông chờ một test khác xóa khách hàng trước.

Nếu có endpoint xóa đơn hàng thành công trả `204 No Content`, chỉ khai báo status khi không mong có body:

```java
return builder
    .given("order O-9001 exists and can be deleted")
    .uponReceiving("delete an existing order")
        .method("DELETE")
        .path("/orders/O-9001")
    .willRespondWith()
        .status(204)
    .toPact();
```

Không thêm `body("{}")` hoặc `body("null")` chỉ để có JSON. Với một số phiên bản Pact, **không khai báo body** có thể là “không đặt điều kiện so khớp body” thay vì xác minh chặt chẽ zero byte; nếu cần kiểm tra nghiêm ngặt tính tuân thủ HTTP, bổ sung test thực trên provider. Với HTTP `204`, provider không được gửi response content theo ngữ nghĩa giao thức.

### Chọn bao nhiêu tương tác?

| Tình huống | Provider state | Mã response | Kỳ vọng consumer |
|---|---|---|---|
| Tạo đơn khi đủ điều kiện | Khách hàng hợp lệ, đủ tồn kho | `201` | Nhận ID và trạng thái đã tạo |
| Khách hàng không tồn tại | Khách hàng không tồn tại | `404` | Nhận mã lỗi để hiện thông báo |
| Sản phẩm hết hàng | Khách hàng hợp lệ, tồn kho bằng 0 | `409` | Báo hết hàng và ngăn xác nhận |
| Xóa đơn thành công | Đơn tồn tại, được phép xóa | `204` | Không cố giải mã JSON response |

Không cần tạo một tương tác mới chỉ vì giá trị `customerId` đổi từ `C-101` sang `C-102` nếu hành vi và nhu cầu consumer giống nhau. Ngược lại, khi consumer xử lý các mã status hoặc loại lỗi khác nhau, nên có tương tác riêng. Những logic tính tiền, tồn kho hoặc bảo mật phức tạp cần test nghiệp vụ riêng; contract test chỉ bao phủ các tương tác đã mô tả.

## 8. Tránh các sai lầm phổ biến khi viết Java DSL

| Sai lầm | Biểu hiện | Hướng khắc phục |
|---|---|---|
| Chỉ có `@Pact`, không gọi client | Pact được mô tả nhưng logic gửi HTTP không được kiểm tra | Thêm consumer test gọi adapter thực qua mock server |
| Hard-code URL/cổng của provider thật | Test phụ thuộc môi trường, gây side effect | Dùng `mockServer.getUrl()` để cấu hình client |
| `given` bị hiểu là fixture consumer | Mong Pact tự sinh khách hàng/tồn kho | Chuẩn bị state khi provider verification |
| Cố định `orderId` không cần thiết | Provider sinh ID mới là test thất bại | Dùng type/regex matcher theo nhu cầu |
| Matcher quá rộng cho enum/mã lỗi | Thay đổi phá vỡ behavior vẫn lọt | Khóa giá trị `CREATED`, mã lỗi được client sử dụng |
| Ghi query vào `path` hoặc nhầm method | Mock server từ chối request | Tách `path`, `query` và `method` |
| Ràng buộc tất cả header/field nội bộ | Provider thay đổi vô hại vẫn vỡ Pact | Chỉ khai báo phần consumer cần |
| Gộp POST thành công và lỗi vào một interaction | Không rõ response nào cần khớp | Tách provider state và tương tác theo tình huống |
| Consumer test gọi mock được nhưng provider chưa verify | Chỉ biết consumer hiểu response giả | Chạy provider verification để có bằng chứng hai phía |
| Test JUnit 5 không được khám phá | Không sinh Pact hoặc tạo kết quả rỗng | Kiểm tra `PactConsumerTestExt`, Jupiter engine và build task |

Khi gặp lỗi “request did not match any expected interaction”, nên xem request **thực tế do client gửi** rồi so sánh method, path, query, header, body với DSL. Khi gặp lỗi giải mã response, kiểm tra JSON shape, các field, mã status và HTTP client trước khi thay đổi matcher cho dễ qua. Tránh nới matcher chỉ để test xanh vì có thể che lỗi tích hợp.

## 9. Từ consumer test đến Pact Broker và provider verification

Pact Java DSL bảo vệ **đầu consumer** trước: test cho biết mã consumer gửi request phù hợp và xử lý response giả lập theo hợp đồng. Để biết provider thật có đáp ứng hợp đồng hay không, cần thêm các bước tiếp theo:

```mermaid
flowchart TD
    A[Consumer test dùng Java DSL] --> B[Pact mock server kiểm tra request]
    B --> C[Pact file gắn consumer version]
    C --> D[Pact Broker]
    D --> E[Provider verification với Spring app thật]
    E --> F[Chuẩn bị provider state và kiểm tra HTTP]
    F --> G[Publish verification result theo provider version]
    G --> H[CI kiểm tra tương thích trước deploy]
```

1. **Ở consumer CI:** chạy JUnit consumer tests, tạo Pact và publish kèm **phiên bản consumer** thực tế. Không nên publish tệp Pact từ một lần test thất bại như bằng chứng đã kiểm tra.
2. **Ở provider CI:** dùng Pact từ Broker, cấu hình HTTP target là ứng dụng Spring đang chạy, cài provider state handler trùng tên với `given(...)`, rồi verify từng tương tác.
3. **Công bố verification result:** ghi lại kết quả cùng **phiên bản provider** đã được xác minh để Broker biết phiên bản nào tương thích với phiên bản consumer nào.
4. **Trước triển khai:** pipeline có thể dùng `can-i-deploy` của Pact Broker theo môi trường và phiên bản đã cấu hình, thay vì suy ra rằng consumer test chạy trên mock đồng nghĩa provider mới đã tương thích.

Ví dụ khung phía provider với Pact JUnit 5:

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
        fixture.setStock("SKU-01", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **khung minh họa** ở phía provider, cần cấu hình Broker, import và khởi động ứng dụng test. `fixture` là tiện ích nội bộ do dự án viết. Nếu consumer có tình huống `customer C-404 does not exist`, provider cần chuẩn bị tình huống đó riêng, không phụ thuộc state vừa chạy. Test dữ liệu phải được reset hoặc cô lập để xác minh có thể lặp lại và chạy trong CI ổn định.

**Pact và Spring Cloud Contract** cùng bảo vệ ranh giới consumer–provider nhưng cách tạo hợp đồng thường khác: Pact cho consumer mô tả tương tác bằng Java DSL và publish để provider verify; Spring Cloud Contract thường sử dụng DSL hợp đồng để sinh provider tests và stub dùng ở consumer. Trong hệ Spring, hai công cụ có thể đáp ứng các chiến lược sở hữu hợp đồng khác nhau. Không cần chuyển một tương tác Pact sang Spring Cloud Contract chỉ để chạy consumer test, và stub của Spring Cloud Contract cũng không thay thế xác minh provider nếu chưa có generated tests tương ứng.

## 10. Checklist khi hoàn thành một tương tác Pact Java DSL

Trước khi coi tương tác HTTP đã sẵn sàng, hãy tự xác nhận:

1. **Consumer và provider được đặt tên chính xác, nhất quán** giữa Java DSL, hợp đồng và Broker.
2. **Tên tình huống rõ nghĩa:** `given` diễn đạt điều kiện nền, `uponReceiving` diễn đạt hành vi consumer.
3. **Request thực được mô tả đủ:** đúng method, path, query, header và body liên quan.
4. **Response khớp nhu cầu consumer:** status, header cần thiết và body/matcher thể hiện đúng cam kết.
5. **Matcher không quá chặt hoặc quá lỏng:** ID biến đổi được mô tả đúng kiểu/mẫu; enum và mã lỗi được khóa khi consumer dựa vào chúng.
6. **JUnit chạy đúng test:** Pact extension khởi tạo mock server và test gọi **adapter HTTP thật** của consumer.
7. **Mỗi tình huống độc lập:** không dùng kết quả của interaction trước để tạo precondition cho interaction sau.
8. **Provider state có nơi thực thi:** khi verify, Spring provider có handler/fixture cho từng `given` và dữ liệu không rò rỉ giữa test.
9. **Hợp đồng được quản lý theo phiên bản:** Pact được publish cùng consumer version, provider result được publish cùng provider version.
10. **CI/CD dùng bằng chứng xác minh thực:** kiểm tra tương thích từ đúng cặp phiên bản trước khi triển khai.

**Kết luận:** Java DSL của Pact không chỉ là cách tạo JSON hợp đồng. Nó là cách diễn đạt cụ thể những request mà consumer gửi và những response mà consumer dựa vào, sau đó kiểm tra hành vi HTTP client bằng mock server. Khi từng tương tác được đặt tên rõ, khai báo đủ request/response, chọn matcher đúng và có provider state độc lập, Pact file sẽ trở thành đầu vào hữu ích để provider xác minh khả năng tương thích và để CI/CD phát hiện thay đổi phá vỡ tích hợp.
