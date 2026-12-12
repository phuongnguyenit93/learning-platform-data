# Xác định trách nhiệm kiểm thử của hai bên

Trong một hệ thống microservices Java/Spring, lỗi tích hợp thường xảy ra tại ranh giới giữa dịch vụ **sử dụng API (consumer)** và dịch vụ **cung cấp API (provider)**. Chẳng hạn, một ứng dụng thanh toán dựa vào trường `totalAmount` do dịch vụ đơn hàng trả về; nếu provider đổi trường thành `amount` mà không phát hiện phụ thuộc này, consumer có thể lỗi dù mỗi dịch vụ vẫn vượt qua unit test của riêng mình.

**Kiểm thử hợp đồng (contract testing)** giảm rủi ro đó bằng cách kiểm tra một thỏa thuận có thể thực thi về request, response hoặc message mà hai phía trao đổi. Tuy nhiên, hợp đồng chỉ hữu ích khi rõ **ai đưa ra kỳ vọng, ai xác minh việc đáp ứng, ai chuẩn bị dữ liệu, ai công bố kết quả và ai xử lý thay đổi**.

Bài học thuộc chương **Thiết kế hợp đồng**, trong phạm vi thực hành tự động hóa kiểm thử hợp đồng bằng **Pact, Pact Broker và Spring Cloud Contract**. Trọng tâm là xác định ranh giới trách nhiệm của consumer và provider, phối hợp để bảo vệ khả năng tương thích, sử dụng stub đúng mục đích và đưa kết quả vào CI/CD.

## 1. Hai bên là hai vai trò ở một ranh giới tích hợp

**Consumer** là thành phần gọi API hoặc nhận message để thực hiện công việc của nó. **Provider** là thành phần xử lý request hoặc phát message theo giao diện đã công bố. Đây là **vai trò tương đối theo từng tương tác**, không nhất thiết là hai đội, hai repository hoặc hai công ty cố định.

Ví dụ trong một hệ thống thương mại điện tử:

```text
checkout-service  -- GET /orders/{id} -->  order-service
    consumer                               provider

order-service     -- POST /payments ----> payment-service
    consumer                               provider
```

`order-service` là provider trong tương tác đầu nhưng lại là consumer trong tương tác thứ hai. Vì thế, không thể giao “toàn bộ contract testing” vĩnh viễn cho một đội chỉ vì đội đó sở hữu nhiều API.

Một hợp đồng HTTP thường làm rõ:

- **Request:** method, path, query, header, body mà consumer thực sự gửi.
- **Response:** HTTP status, header và những trường dữ liệu consumer cần đọc.
- **Matching rules:** tiêu chí so khớp chính xác, so kiểu, biểu thức chính quy, cấu trúc mảng hoặc ràng buộc khác.
- **Provider state:** điều kiện cần có ở provider để tương tác được kiểm tra xác định, chẳng hạn “đơn hàng ORD-42 đang ở trạng thái PAID”.

Hợp đồng mô tả **hành vi quan sát được ở điểm giao tiếp**. Nó không giao trách nhiệm kiểm thử toàn bộ logic tính tiền, tính đúng đắn của cơ sở dữ liệu, tính bảo mật hay hiệu năng cho công cụ contract testing.

## 2. Tình huống xuyên suốt: consumer hiển thị đơn hàng đã thanh toán

Giả sử `checkout-service` cần hiển thị biên nhận cho một đơn hàng đã thanh toán. Nó gọi API của `order-service`:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

Response mà `checkout-service` đang phụ thuộc:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

Ở tình huống này, hai bên phải cùng hiểu ba điều:

1. Consumer cần endpoint `GET /orders/ORD-42` hoạt động với mã đơn đã chuẩn bị trong fixture.
2. Consumer cần `status` đúng là `PAID`; `totalAmount` là số nguyên mà nó có thể hiển thị. Tùy yêu cầu, giá trị số tiền có thể thay đổi mà không phá vỡ cách đọc dữ liệu.
3. Provider có thể chuẩn bị trạng thái “đơn ORD-42 đã thanh toán” để trả response phù hợp trong lúc xác minh hợp đồng.

**Kết quả mong muốn không phải là hai đội cùng viết hai bản hợp đồng khác nhau**, mà là một tập kỳ vọng rõ ràng được kiểm thử tại cả phía sử dụng và phía cung cấp. Consumer chứng minh mã client có thể dùng tương tác đã mô tả; provider chứng minh ứng dụng thật đáp ứng những tương tác liên quan.

## 3. Consumer chịu trách nhiệm gì?

Trong mô hình **consumer-driven contract testing** thường dùng với Pact, consumer là nơi bắt đầu kỳ vọng. Nó chịu trách nhiệm diễn đạt chính xác phụ thuộc của mình và tạo bằng chứng rằng mã client hoạt động với phản hồi đã thống nhất.

### 3.1. Chỉ ra những tương tác đang sử dụng

Consumer chọn các request và response thực sự quan trọng cho chức năng của mình. Ví dụ, `checkout-service` cần đọc biên nhận đã thanh toán, nên cần hợp đồng cho HTTP 200 với trường `id`, `status` và `totalAmount`. Nếu ứng dụng cũng xử lý trường hợp đơn hàng không tồn tại, nó cần thêm tương tác HTTP 404 thích hợp.

Consumer không nên cố liệt kê mọi endpoint của `order-service` chỉ để biến hợp đồng thành bản sao của tài liệu API. Phạm vi hợp đồng bắt nguồn từ **những điều consumer thật sự cần và xử lý**.

### 3.2. Xác định quy tắc chấp nhận dữ liệu đúng độ chặt

Consumer quyết định phần nào phải khớp chính xác và phần nào có thể linh hoạt:

| Thành phần | Kỳ vọng của `checkout-service` | Vì sao |
|---|---|---|
| Method và path | `GET /orders/ORD-42` trong kịch bản kiểm thử | Client phải gọi đúng API |
| Response status | `200` | Nhánh hiển thị biên nhận cần response thành công |
| `id` | `ORD-42` cho trạng thái fixture này, hoặc quy tắc tương ứng nếu dùng ID động | Cần gắn response với đơn đã gọi |
| `status` | Chính xác `PAID` | Màn hình đang hiển thị đơn đã thanh toán |
| `totalAmount` | Kiểu số nguyên | Client hiển thị giá trị biến thiên |
| Một trường nội bộ mới | Không cần quy định nếu client không dùng | Tránh khóa chặt provider không cần thiết |

Một ví dụ JSON giúp mock provider trả một response cụ thể. Matching rule mới quyết định response thực tế có được chấp nhận hay không. Vì vậy consumer phải bảo đảm **matcher đủ để bảo vệ cách dùng dữ liệu**, không quá chặt theo giá trị mẫu và không quá rộng để bỏ lọt thay đổi nguy hiểm.

### 3.3. Viết consumer test chạy qua mock provider hoặc stub

Consumer chạy mã client thật của mình với mock server Pact, hoặc với stub được sinh từ hợp đồng trong Spring Cloud Contract. Kiểm thử phải kiểm tra:

- Client tạo đúng request: method, URL, header, body.
- Client giải mã response theo schema và dữ liệu mẫu.
- Chức năng consumer xử lý được response tương ứng với kịch bản.

Một mock server có thể chấp nhận request và trả JSON mẫu dù provider thật đã thay đổi. Do đó, consumer test **chứng minh cách consumer sử dụng kỳ vọng**, chưa chứng minh provider đang thực thi đúng kỳ vọng đó.

### 3.4. Duy trì test và hợp đồng khi consumer thay đổi

Khi consumer bắt đầu dùng thêm trường `discountAmount`, đổi endpoint, thêm trạng thái lỗi hay thay đổi cách xác thực, **consumer phải chủ động cập nhật các kỳ vọng và kiểm thử liên quan**. Không nên âm thầm phụ thuộc vào một trường mới mà không bổ sung khả năng phát hiện thay đổi.

Khi không còn sử dụng một tương tác, consumer cần quản lý vòng đời phiên bản và sự hiện diện của hợp đồng cũ trong môi trường triển khai. Không nên xóa một hợp đồng rồi mặc định rằng mọi phiên bản consumer đang chạy đã biến mất.

### 3.5. Công bố hợp đồng theo phiên bản consumer

Trong quy trình Pact, consumer publish tệp Pact lên **Pact Broker** với định danh phiên bản có thể truy vết, như commit hoặc build version. Việc liên kết hợp đồng với phiên bản cụ thể cho phép phân biệt consumer mới đang phát triển và consumer cũ vẫn chạy trong môi trường thực tế.

Consumer cần bảo đảm hợp đồng được sinh từ chính build mà nó dự định phát hành và được publish nhất quán với branch, version, environment theo quy ước chung. Một nhãn mơ hồ như “latest” không thể thay thế version cụ thể khi cần đánh giá khả năng triển khai.

## 4. Provider chịu trách nhiệm gì?

Provider sở hữu việc đáp ứng hành vi đã thống nhất bằng **ứng dụng đang được triển khai**, cùng dữ liệu và cấu hình kiểm thử phù hợp. Đối với Pact, provider thường lấy các hợp đồng consumer liên quan rồi chạy **provider verification**.

### 4.1. Chạy hợp đồng với provider thật trong môi trường kiểm thử

Provider cần chạy ứng dụng Spring thực tế hoặc một target phù hợp của provider, không chỉ kiểm tra với một stub mô phỏng chính provider. Pact provider verification gửi request được mô tả trong hợp đồng đến provider, sau đó so sánh response thực với kỳ vọng của consumer.

Nếu provider đổi `totalAmount` thành `amount`, một contract test đúng sẽ thất bại khi consumer đang yêu cầu `totalAmount`. Đây là bằng chứng rằng phiên bản provider mới chưa đáp ứng phụ thuộc đã công bố.

Provider có thể cần xác minh nhiều hợp đồng nếu phục vụ nhiều consumer. Kết quả pass với một consumer không thay thế cho việc xác minh các consumer còn lại có liên quan.

### 4.2. Chuẩn bị provider state và cô lập dữ liệu

Provider chịu trách nhiệm tạo điều kiện nghiệp vụ cần thiết cho từng tương tác, ví dụ `"order ORD-42 is paid"`. Nó có thể dùng repository, fixture hoặc API nội bộ dành cho môi trường kiểm thử để chuẩn bị bản ghi.

Trạng thái phải **ổn định, lặp lại được và không phụ thuộc dữ liệu ngẫu nhiên**. Provider nên:

1. Chuẩn bị đúng bản ghi và trạng thái trước khi xác minh tương tác.
2. Cô lập dữ liệu giữa các lần chạy, các tương tác và các job song song.
3. Dọn dẹp hoặc khôi phục dữ liệu theo cơ chế phù hợp sau khi test.
4. Không mặc định transaction ở lớp test sẽ tự rollback thay đổi của request xử lý ở thread hoặc tiến trình khác.
5. Giữ state handler là bước thiết lập trạng thái nghiệp vụ, không phơi bày chi tiết bảng dữ liệu cho consumer.

Consumer **đặt tên tình huống** mình cần; provider **quyết định cách đưa ứng dụng vào tình huống đó**. Đây là một ranh giới sở hữu quan trọng.

### 4.3. Xuất bản kết quả verification có định danh phiên bản

Provider cần publish kết quả xác minh lên Pact Broker cùng **phiên bản provider cụ thể**. Kết quả từ build cũ không thể được coi là bằng chứng cho build mới chưa kiểm tra.

Khi verification thất bại, provider phải xem xét đó là thay đổi phá vỡ hợp đồng, dữ liệu state thiếu, cấu hình môi trường sai hay hợp đồng đã lỗi thời. Đội provider không nên chỉ sửa matcher cho dễ pass nếu việc sửa đó làm mất một nhu cầu thực sự của consumer.

### 4.4. Duy trì kiểm thử chuyên sâu của chính provider

Contract test kiểm tra hành vi được khai báo ở ranh giới. Provider vẫn chịu trách nhiệm về unit test, kiểm thử tầng ứng dụng, xác thực/phân quyền, kiểm thử quy tắc nghiệp vụ, độ bền dữ liệu và các kiểm thử vận hành khác khi cần.

Ví dụ, contract test có thể xác minh `totalAmount` là số nguyên. Nó chưa chắc kiểm chứng giá trị đó được tính đúng từ tất cả dòng hàng, ưu đãi và thuế. Provider phải kiểm thử việc tính toán riêng; việc “contract test xanh” không tự chứng minh toàn bộ nghiệp vụ đúng.

## 5. Bảng phân chia trách nhiệm trong toàn bộ vòng đời

| Hoạt động | Consumer | Provider | Phần phối hợp |
|---|---|---|---|
| Xác định tương tác cần hỗ trợ | Chỉ ra những gì client cần dùng | Xác nhận tính khả thi của API | Thống nhất phiên bản và cách thay đổi |
| Chọn request và matcher | Mô tả request thực gửi, response cần đọc | Góp ý trường hợp thực thi/giới hạn | Cùng làm rõ yêu cầu nghiệp vụ |
| Viết test phía consumer | **Chịu trách nhiệm chính** | Có thể hỗ trợ dữ liệu mẫu | Thống nhất ví dụ có ý nghĩa |
| Tạo hợp đồng Pact | **Chịu trách nhiệm chính** | Đọc và phản hồi hợp đồng | Review thay đổi có thể phá vỡ |
| Chuẩn bị provider state | Chỉ rõ tên/trạng thái cần có | **Chịu trách nhiệm chính** | Giữ nghĩa state ổn định |
| Chạy provider verification | Theo dõi kết quả có liên quan | **Chịu trách nhiệm chính** | Cùng xử lý thất bại do bất đồng hợp đồng |
| Công bố phiên bản và kết quả | Publish consumer version/Pact | Publish provider version/verification | Thiết lập quy ước Broker và CI |
| Quyết định triển khai | Kiểm tra phiên bản consumer | Kiểm tra phiên bản provider | Dựa trên bằng chứng tương thích đúng tổ hợp phiên bản |
| Kiểm thử nghiệp vụ nội bộ | Sở hữu nghiệp vụ phía client | Sở hữu nghiệp vụ phía server | Bổ sung end-to-end test nếu rủi ro tích hợp yêu cầu |

“Chịu trách nhiệm chính” là chủ thể bảo đảm công việc diễn ra, không phải người duy nhất được phép đề xuất sửa đổi. Trong thực tế, hai nhóm cần trao đổi về mức độ tương thích, vì một matcher quá rộng hoặc quá chặt đều ảnh hưởng cả hai phía.

## 6. Ví dụ Pact JVM: consumer tạo hợp đồng như thế nào?

Đoạn mã Java sau thể hiện một tương tác dành cho `checkout-service`. Đây là minh họa theo mẫu Pact JVM với JUnit 5; `OrderApiClient` và `OrderDto` là các lớp giả định của ứng dụng, còn import, phụ thuộc thư viện và cấu hình cần bổ sung theo phiên bản đang dùng.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class CheckoutOrderContractTest {

    @Pact(consumer = "checkout-service", provider = "order-service")
    RequestResponsePact paidOrder(PactDslWithProvider builder) {
        return builder
            .given("order ORD-42 is paid")
            .uponReceiving("fetch paid order ORD-42")
            .path("/orders/ORD-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("id", "ORD-42")
                .stringValue("status", "PAID")
                .integerType("totalAmount", 125000L))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void checkoutReadsPaidOrder(MockServer mockServer) {
        OrderApiClient client = new OrderApiClient(mockServer.getUrl());
        OrderDto result = client.getOrder("ORD-42");

        assertEquals("ORD-42", result.id());
        assertEquals("PAID", result.status());
        assertEquals(125000L, result.totalAmount());
    }
}
```

Trong ví dụ này, **consumer chịu trách nhiệm** mô tả request, trạng thái cần có và response mà client có thể xử lý. `stringValue("status", "PAID")` yêu cầu giá trị chính xác; `integerType("totalAmount", 125000L)` yêu cầu kiểu số nguyên, còn `125000` là giá trị ví dụ mock server trả cho bài test.

Hãy phân biệt hai lớp xác nhận:

- **Assertion trong consumer test:** mã client hoạt động với response mẫu `125000` và đọc đúng các trường.
- **Matcher trong hợp đồng:** provider có thể trả một số nguyên khác mà vẫn đáp ứng yêu cầu về kiểu `totalAmount`, nếu không có ràng buộc bổ sung.

Vì mock server dùng dữ liệu mẫu, kiểm thử này chưa chứng minh mã client xử lý đúng mọi giá trị hợp lệ. Các bài kiểm thử consumer bổ sung có thể dùng nhiều mức số tiền, giá trị biên hoặc trường hợp thiếu dữ liệu khi cần.

Nếu provider thực tế trả `"totalAmount": "125000"` dưới dạng chuỗi, verification của hợp đồng có thể thất bại do sai kiểu. Nếu provider bỏ hẳn trường `totalAmount`, consumer mất dữ liệu cần thiết và hợp đồng cũng sẽ phát hiện.

## 7. Ví dụ Pact JVM: provider xác minh hợp đồng ra sao?

Ở phía `order-service`, đội provider cấu hình kiểm thử chạy ứng dụng Spring Boot và xác minh các tương tác đã công bố. Đoạn dưới minh họa cấu trúc JUnit 5; việc cấu hình địa chỉ Pact Broker, thông tin xác thực, dependency và fixture là trách nhiệm của dự án.

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderContractTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderTestFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.ensurePaidOrder("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Khi provider verification chạy, Pact lấy hợp đồng phù hợp, gọi `@State` để chuẩn bị dữ liệu, gửi HTTP request đến ứng dụng Spring đang chạy và kiểm tra response thực tế theo matcher đã khai báo. `OrderTestFixture` là tiện ích minh họa do đội provider tự xây dựng, không phải API có sẵn của Pact.

**Provider chịu trách nhiệm** cho phép kiểm thử chạy với state xác định và bảo đảm response của ứng dụng thật thỏa hợp đồng. Đội provider không cần dựa vào cách consumer triển khai UI hoặc serializer nội bộ để chuẩn bị dữ liệu kiểm thử.

Có một giới hạn cần hiểu: verification pass trong môi trường test chứng minh tương thích cho phiên bản, cấu hình và các tương tác đã chạy. Nó không thay thế kiểm thử tích hợp môi trường thực, bảo mật, timeout, routing, migration dữ liệu hoặc các yếu tố ngoài hợp đồng.

## 8. Xác minh nhiều consumer: trách nhiệm của provider không dừng ở một hợp đồng

Giả sử `order-service` đang phục vụ hai consumer:

- `checkout-service` cần `id`, `status` và `totalAmount`.
- `analytics-service` cần `id`, `status` và `createdAt` theo chuẩn thời gian đã thỏa thuận.

Nếu provider đổi `createdAt` từ chuỗi ISO-8601 sang số Unix timestamp, kiểm thử của `checkout-service` có thể vẫn pass vì ứng dụng này không phụ thuộc trường đó. **Hợp đồng của `analytics-service` mới là nơi cần thể hiện và phát hiện rủi ro.**

Vì vậy, provider phải biết **những consumer version nào còn có thể gặp phiên bản provider sắp triển khai**. Tập hợp hợp đồng liên quan nên được chọn theo thông tin version, branch, environment và quy trình triển khai trong Broker, thay vì tùy tiện xác minh một tệp Pact “mới nhất” rồi kết luận mọi consumer đều an toàn.

Điều này cũng giải thích vì sao consumer phải publish hợp đồng theo phiên bản: nếu không xác định được consumer version đang chạy, provider khó đưa ra quyết định có đủ căn cứ khi thay đổi API.

## 9. Spring Cloud Contract: trách nhiệm có thể phân bổ khác nhưng nguyên tắc giữ nguyên

Với **Spring Cloud Contract (SCC)**, nhóm thường lưu hợp đồng gần provider và dùng DSL để **sinh kiểm thử provider** và **sinh stub** cho consumer. Cách tổ chức hợp đồng có thể provider-driven hoặc được cả hai bên đóng góp, không nhất thiết giống Pact consumer-driven.

Ví dụ hợp đồng SCC dưới dạng Groovy DSL cho endpoint đã thống nhất:

```groovy
Contract.make {
    request {
        method GET()
        urlPath('/orders/ORD-42')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: 'ORD-42',
            status: 'PAID',
            totalAmount: 125000
        )
    }
}
```

Ví dụ rút gọn này dùng các giá trị response cụ thể. Khi consumer không yêu cầu `totalAmount` bằng đúng `125000`, nhóm nên cân nhắc matcher thích hợp theo phiên bản và cú pháp SCC đang dùng; nếu không, test sinh ra có thể quá chặt.

Trong quy trình SCC, trách nhiệm thường được hiểu như sau:

| Việc cần làm | Phía consumer | Phía provider |
|---|---|---|
| Nêu nhu cầu tương tác | Đưa ra request/response và trường cần dùng | Đánh giá khả năng cung cấp, thống nhất API |
| Viết hoặc review DSL | Review hợp đồng đáp ứng client | Thường quản lý hợp đồng trong repo provider; có thể tiếp nhận đóng góp từ consumer |
| Tạo stub | Lấy đúng stub/version để test client | Sinh và xuất bản stub từ hợp đồng |
| Sinh và chạy verification | Theo dõi bằng chứng tương thích | Chạy test được sinh với ứng dụng provider |
| Phát hành thay đổi | Nâng version stub theo kế hoạch | Duy trì hợp đồng và test provider qua mỗi thay đổi |

**Consumer test chạy qua stub** chứng minh client hoạt động với mô phỏng. **Provider test được sinh và chạy thành công** mới kiểm tra ứng dụng thật so với hợp đồng. Một stub đã publish mà test provider tương ứng chưa pass không cung cấp đầy đủ bằng chứng tương thích.

Trong SCC, ownership của file hợp đồng có thể đặt ở provider nhưng ownership của **nhu cầu sử dụng** vẫn nằm ở consumer. Hai nhóm phải thống nhất thay đổi, nhất là khi provider muốn xóa trường hoặc sửa cấu trúc request.

## 10. Khi hợp đồng thay đổi: bên nào phải hành động?

Hãy xem ba tình huống tại endpoint `GET /orders/ORD-42`.

### Tình huống A: provider muốn đổi `totalAmount` thành `amount`

Trước thay đổi, consumer đọc:

```java
long amount = response.totalAmount();
```

Nếu provider triển khai ngay thay đổi tên trường, contract test của consumer hiện tại sẽ thất bại. Cách phối hợp an toàn thường là:

1. Provider thông báo thay đổi và tìm những consumer đang dùng `totalAmount`.
2. Nếu phù hợp, provider tạm trả **cả** `totalAmount` và `amount` để duy trì tương thích.
3. Consumer cập nhật mã client, hợp đồng và xuất bản consumer version mới.
4. Provider xác minh các hợp đồng liên quan và các bên kiểm tra khả năng triển khai của những phiên bản đang/sắp chạy.
5. Chỉ ngừng hỗ trợ `totalAmount` sau khi không còn consumer version cần trường cũ trong phạm vi triển khai liên quan.

Provider **đề xuất thay đổi**, consumer **xác nhận nhu cầu của mình**, và cả hai **dựa trên kết quả xác minh theo phiên bản** thay vì dựa vào lời hứa rằng API “chắc vẫn chạy”.

### Tình huống B: consumer bắt đầu cần thêm `discountAmount`

Consumer nêu lý do sử dụng trường mới, kiểu dữ liệu và khả năng vắng mặt của trường. Sau khi hai phía thống nhất, consumer cập nhật test/hợp đồng; provider bổ sung trường và chạy verification. Nếu triển khai consumer mới trước khi provider hỗ trợ trường bắt buộc, UI có thể lỗi.

Khi không có đường nâng cấp tương thích tự nhiên, hai bên phải thống nhất thứ tự triển khai hoặc dùng cơ chế tương thích tạm thời; contract test giúp phát hiện khoảng trống đó trước khi phát hành.

### Tình huống C: provider sửa logic tính tiền nhưng giữ nguyên response schema

Hợp đồng chỉ kiểm tra `totalAmount` là số nguyên sẽ **không** phát hiện việc provider tính sai tổng tiền. Đội provider phải có unit test và business test cho phép tính. Nếu consumer thật sự phụ thuộc vào một quy tắc về giá trị, hai bên cần xem xét thể hiện quy tắc đó trong contract test hoặc bổ sung kiểm thử nghiệp vụ tích hợp tương ứng.

Đây là ví dụ cho thấy **phân định trách nhiệm theo tầng kiểm thử** quan trọng hơn việc cố đưa mọi loại kiểm tra vào một hợp đồng.

## 11. Quy trình CI/CD và quyết định triển khai

Một luồng Pact điển hình:

```mermaid
flowchart TD
    A["Consumer code + contract test"] --> B["Chạy consumer test"]
    B --> C["Publish Pact kèm consumer version"]
    C --> D["Pact Broker"]
    E["Provider build"] --> F["Provider verification"]
    D --> F
    F --> G["Publish verification kèm provider version"]
    G --> D
    D --> H["Kiểm tra tổ hợp version dự kiến deploy"]
    H --> I{"Có bằng chứng tương thích?"}
    I -->|Có| J["Cho phép tiếp tục bước phát hành"]
    I -->|Không hoặc thiếu| K["Điều tra / cập nhật / xác minh lại"]
```

**Ở pipeline consumer:** chạy các test tạo Pact, kiểm tra mã client với mock provider và publish hợp đồng gắn với đúng consumer version.

**Ở pipeline provider:** khởi động ứng dụng test, chuẩn bị provider state, lấy những hợp đồng liên quan, chạy provider verification và publish kết quả gắn với đúng provider version.

**Ở bước phát hành:** công cụ như Pact Broker có thể hỗ trợ `can-i-deploy`, đối chiếu những phiên bản dự kiến tham gia một môi trường và kết quả xác minh tương ứng. Trạng thái “chưa có verification” không nên được hiểu là “đã tương thích”. Việc kiểm tra chỉ đáng tin khi version, môi trường, tình trạng triển khai và dữ liệu verification được quản lý chính xác.

Trong SCC, pipeline provider thường chạy test sinh từ hợp đồng và phát hành stub có version; pipeline consumer chọn đúng phiên bản stub, chạy test client. Hai phía cần giữ rõ mối liên hệ giữa stub, hợp đồng và provider version đã được kiểm tra.

## 12. Khi một bài kiểm thử thất bại, ai điều tra?

Một lỗi contract test không tự xác định đội nào “có lỗi”. Hãy phân biệt nơi thất bại và nguyên nhân.

| Triệu chứng | Bước điều tra đầu tiên | Người phối hợp chính |
|---|---|---|
| Consumer test không gửi đúng method/path | Kiểm tra mã HTTP client và kỳ vọng request | Consumer |
| Consumer test không giải mã được response mẫu | Kiểm tra DTO, deserializer và ví dụ hợp đồng | Consumer |
| Provider verification trả 404 thay vì 200 | Kiểm tra route, provider state, dữ liệu fixture và version | Provider; trao đổi với consumer nếu kỳ vọng sai |
| Provider verification thiếu trường bắt buộc | So sánh response ứng dụng với matching rules | Provider và consumer |
| Một provider state chạy lúc pass lúc fail | Kiểm tra dữ liệu dùng chung, transaction, cleanup | Provider |
| Hợp đồng hai phía bất đồng về quy tắc enum/matcher | Rà lại hành vi consumer cần và API provider cam kết | Cả hai |
| Broker không có bằng chứng cho cặp version | Kiểm tra publish version, selector, verification và CI | Cả hai cùng chủ sở hữu pipeline |
| Stub pass nhưng production lỗi | Kiểm tra provider verification, version thực chạy và các yếu tố tích hợp chưa nằm trong hợp đồng | Cả hai; đội hạ tầng khi phù hợp |

Ví dụ, `404` trong provider verification có thể do provider bỏ endpoint, nhưng cũng có thể do fixture chưa tạo đúng `ORD-42`. Đội provider sở hữu việc khắc phục state, song consumer vẫn cần xác nhận rằng kịch bản đang được mô tả phản ánh nhu cầu thực.

Khi sửa lỗi, cần ưu tiên **khôi phục hành vi tương thích hoặc cập nhật thỏa thuận có chủ đích**. Không nên xóa assertion, bỏ matcher hoặc đánh dấu lại verification của build cũ để khiến pipeline hiển thị xanh mà không còn bảo vệ consumer.

## 13. Những kiểm thử nào không nên giao phó cho hợp đồng?

Contract testing là một tầng trong chiến lược kiểm thử, không thay thế mọi loại test.

| Câu hỏi | Ai thường sở hữu? | Loại kiểm thử phù hợp |
|---|---|---|
| Consumer có gọi và xử lý API theo kỳ vọng không? | Consumer | Consumer contract test; unit test client |
| Provider có trả đúng giao diện đã cam kết không? | Provider | Provider verification |
| Chiết khấu và thuế được tính chính xác không? | Provider | Unit/business/component test |
| Consumer hiển thị tiền tệ và trạng thái đúng trong UI không? | Consumer | Unit/UI/component test |
| Người dùng có quyền xem đơn hàng này không? | Provider và đội bảo mật liên quan | Security/integration test; một phần hợp đồng nếu header/quy tắc truy cập là phụ thuộc tích hợp |
| API có đáp ứng độ trễ và tải mục tiêu không? | Provider và đội vận hành | Performance/load test |
| Toàn bộ luồng checkout qua nhiều dịch vụ có hoạt động không? | Các đội trong luồng | End-to-end test được chọn lọc |
| Hai phiên bản đang triển khai có bằng chứng tương thích không? | Cả consumer và provider | Pact Broker/CI, xác minh version |

Một hợp đồng có thể gồm yêu cầu header xác thực nếu đó là giao diện consumer cần gửi, nhưng việc một header xuất hiện đúng không tự chứng minh toàn bộ cơ chế phân quyền an toàn. Tương tự, việc trả `200` và JSON hợp lệ không chứng minh số tiền được tính đúng.

## 14. Bài tập tình huống: phân công rõ trách nhiệm

Cho ba thay đổi dự kiến tại `order-service`:

1. Đổi `status = PAID` thành `status = COMPLETED`.
2. Thêm trường tùy chọn `paymentMethod` vào response.
3. Dời endpoint `/orders/{id}` sang `/v2/orders/{id}` và xóa đường dẫn cũ.

Giả định `checkout-service` chỉ hiểu trạng thái `PAID`, bỏ qua các trường JSON không biết và vẫn gọi đường dẫn cũ.

**Phân tích:**

- **Thay đổi 1:** Có nguy cơ breaking change. Provider không nên đổi ngay nếu consumer còn phụ thuộc `PAID`; consumer phải cập nhật xử lý trạng thái mới và hợp đồng nếu hai bên thống nhất chuyển đổi.
- **Thay đổi 2:** Thường tương thích với giả định client thật sự bỏ qua trường lạ. Provider có thể bổ sung; consumer không cần thay hợp đồng nếu không dùng trường đó, nhưng các bên vẫn phải xét chính sách deserializer và schema thực tế.
- **Thay đổi 3:** Là breaking change đối với consumer đang gọi đường dẫn cũ. Provider nên duy trì endpoint cũ trong thời gian chuyển đổi hoặc thống nhất kế hoạch triển khai; consumer cập nhật request test/hợp đồng khi chuyển sang đường dẫn mới.

**Ai làm gì?** Consumer mô tả và kiểm thử phiên bản client mà nó dùng. Provider xác minh đáp ứng các hợp đồng đang liên quan và duy trì tương thích cần thiết. Hai bên đối chiếu tổ hợp version trước khi bỏ hỗ trợ cũ.

### Câu hỏi tự kiểm tra

1. Nếu Pact consumer test pass nhưng provider verification chưa chạy, đã xác nhận provider tương thích chưa? **Chưa**. Mới có bằng chứng về phía consumer và tương tác mô phỏng.
2. Nếu provider verification pass với `checkout-service` nhưng fail với `analytics-service`, provider có thể tuyên bố mọi consumer đều an toàn không? **Không**. Phải xét từng consumer version liên quan.
3. Ai chịu trách nhiệm tạo bản ghi `ORD-42` trước verification? **Provider**. Consumer chịu trách nhiệm mô tả tình huống cần có.
4. Ai quyết định một trường là bắt buộc trong hợp đồng consumer-driven? **Consumer đưa ra phụ thuộc**, hai bên thỏa thuận hành vi hỗ trợ; provider xác minh triển khai.
5. Khi đổi matcher từ exact sang bất kỳ chuỗi nào, có thể coi đó chỉ là chỉnh sửa dữ liệu mẫu không? **Không**. Nó thay đổi tập response được chấp nhận và có thể che giấu breaking change.

## 15. Checklist phân định trách nhiệm trước khi đưa test vào CI

### Consumer

- [ ] Xác định rõ từng interaction đang được mã consumer sử dụng, kể cả trường hợp lỗi có ý nghĩa.
- [ ] Mô tả method, path, header, request body, response và matcher dựa trên phụ thuộc thực.
- [ ] Chạy mã client với mock/stub, kiểm tra request và hành vi xử lý response.
- [ ] Dùng dữ liệu mẫu hợp lệ; tránh coi mọi giá trị mẫu là yêu cầu exact.
- [ ] Publish hợp đồng đúng consumer version, theo đúng branch/environment khi áp dụng.
- [ ] Phối hợp khi cần đổi trường, endpoint, trạng thái hoặc giả định tương thích.

### Provider

- [ ] Chạy provider verification với ứng dụng thật trong môi trường test.
- [ ] Chuẩn bị và cô lập provider state cho từng tương tác; dọn dữ liệu phù hợp.
- [ ] Xác minh các hợp đồng và consumer version liên quan đến bản provider dự kiến triển khai.
- [ ] Publish verification với đúng provider version; không dùng kết quả build cũ cho build mới.
- [ ] Duy trì kiểm thử nghiệp vụ, bảo mật, dữ liệu và vận hành thuộc phạm vi provider.
- [ ] Điều tra nguyên nhân khi fail, không đơn giản nới matcher để test xanh.

### Hai bên

- [ ] Có thỏa thuận về quy tắc thay đổi, tương thích ngược và thời điểm ngừng hỗ trợ phiên bản cũ.
- [ ] Có quy trình review hợp đồng, đối chiếu khác biệt và truy vết phiên bản.
- [ ] Có bước kiểm tra bằng chứng tương thích trước triển khai, cùng cách xử lý khi thiếu verification.
- [ ] Có đầu mối phối hợp khi test fail và phân định rõ trường hợp cần bổ sung kiểm thử ngoài hợp đồng.

**Kết luận:** Consumer chịu trách nhiệm làm rõ **mình sử dụng giao diện như thế nào** và kiểm thử mã client với kỳ vọng đó; provider chịu trách nhiệm chứng minh **ứng dụng cung cấp giao diện thực sự đáp ứng kỳ vọng** và chuẩn bị điều kiện xác minh. Pact và Spring Cloud Contract có thể khác nhau về nơi quản lý file hợp đồng và cách tạo stub, nhưng ranh giới bằng chứng vẫn giống nhau: **consumer test xác minh phía sử dụng, provider verification xác minh phía cung cấp, còn quản lý version và CI/CD nối hai kết quả thành cơ sở quyết định triển khai**.
