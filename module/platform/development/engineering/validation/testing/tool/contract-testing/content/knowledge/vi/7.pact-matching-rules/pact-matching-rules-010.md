# Giá trị sinh động và biểu thức lấy dữ liệu từ provider state

Trong kiểm thử hợp đồng (*contract testing*), dữ liệu của một tương tác HTTP không phải lúc nào cũng cố định. ID đơn hàng do database sinh, timestamp thay đổi theo lần chạy, còn một tài nguyên có thể chỉ được truy cập qua mã định danh vừa được tạo trong môi trường test. Nếu hợp đồng ép provider trả đúng ID mẫu, test có thể thất bại vì dữ liệu thay đổi dù API vẫn tương thích. Ngược lại, nếu chấp nhận mọi giá trị, test có thể bỏ lọt response không dùng được.

Pact phân biệt **matching rules** (quy tắc khớp) và **generators** (quy tắc tạo/thay giá trị). Một generator quan trọng là **Provider State generator**: lấy dữ liệu mà provider state callback chuẩn bị, rồi áp dụng biểu thức tham chiếu khi provider verification chạy. Bài học thuộc phần **Quy tắc khớp Pact** của module thực hành Java/Spring với Pact, Pact Broker và Spring Cloud Contract; trọng tâm là dùng giá trị động mà vẫn xác minh chính xác quan hệ giữa request và response, giữ dữ liệu độc lập và quản lý phiên bản trong CI/CD.

## 1. Vì sao hợp đồng phải xử lý được giá trị động?

Giả sử `checkout-app` (consumer) gọi `order-service` (provider) để đọc đơn:

```http
GET /orders/O-100 HTTP/1.1
Accept: application/json
```

Một response thành công có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "O-100",
  "status": "CREATED",
  "updatedAt": "2026-12-12T09:30:00Z"
}
```

| Trường | Tính chất | Điều consumer cần |
|---|---|---|
| `orderId` | Có thể khác nhau theo bản ghi được database sinh | ID trong response phải phù hợp tài nguyên yêu cầu, nếu consumer phụ thuộc quan hệ đó |
| `status` | Có thể đổi theo nghiệp vụ | Trong tình huống này giá trị phải là `CREATED` |
| `updatedAt` | Thay đổi theo thời gian | Kiểu/định dạng hợp lệ nếu consumer đọc |
| HTTP `200` | Cố định trong tình huống thành công | Khớp đúng mã trạng thái |

Nếu chỉ dùng matcher “`orderId` là chuỗi”, provider có thể trả ID của một đơn *khác* mà test vẫn qua. Một Provider State generator có thể cung cấp ID thực để gửi đúng request và, khi công cụ hỗ trợ, ràng buộc kết quả với cùng ID ấy.

## 2. Example, matcher và generator không phải cùng một thứ

| Khái niệm | Trả lời câu hỏi | Ví dụ | Giới hạn |
|---|---|---|---|
| **Example value** | Consumer mock server dùng dữ liệu minh họa nào? | `O-EXAMPLE` | Không phải ID cố định phải tồn tại ở mọi môi trường |
| **Matching rule** | Giá trị nào được xem là hợp lệ? | Chuỗi, số nguyên, regex, giá trị chính xác | Không tự tạo bản ghi trong database |
| **Generator** | Giá trị nào được tạo hoặc thay tại thời điểm chạy? | Lấy `orderId` từ provider state | Không tự bảo đảm logic nghiệp vụ hoặc kiểu dữ liệu |

Ví dụ Java DSL chỉ dùng matcher:

```java
new PactDslJsonBody()
    .stringType("orderId", "O-EXAMPLE")
    .stringValue("status", "CREATED");
```

`stringType` dùng `O-EXAMPLE` làm giá trị mẫu nhưng chấp nhận một **chuỗi khác** khi xác minh provider; `stringValue` yêu cầu đúng `CREATED`. Chưa có dữ liệu nào được truyền từ provider state. Khi dùng Provider State generator, ta thêm một **biểu thức tham chiếu** như `${orderId}` để verifier thay nó bằng ID thực.

```text
Example cho consumer test:          O-EXAMPLE
Biểu thức trên hợp đồng:            ${orderId}
ID do provider state vừa tạo:       O-92c6f1
Request path khi provider verify:   /orders/O-92c6f1
```

**Không nhầm việc sinh giá trị với việc so khớp:** generator quyết định giá trị nào đi vào request/kỳ vọng tại runtime; matcher quyết định kết quả nào được chấp nhận. Nếu consumer yêu cầu ID có mẫu `O-[A-Z0-9]+`, việc lấy một ID từ state chưa thay thế yêu cầu phải kiểm tra định dạng. Tương tự, chỉ đặt matcher regex trên path không tạo ra bản ghi tương ứng trong provider.

## 3. Lỗi phổ biến: hard-code ID mà provider không thể tạo lại

Xét tương tác sau:

```java
return pact
    .given("an order exists")
    .uponReceiving("get an existing order")
        .method("GET")
        .path("/orders/O-100")
    .willRespondWith()
        .status(200)
    .toPact();
```

Giả sử state handler insert một đơn mới, nhưng database sinh ID `O-92c6f1`. Verifier vẫn gửi `GET /orders/O-100`, khiến provider trả `404`. Kết quả này thường phản ánh **fixture và request không khớp** chứ chưa chứng minh API phá vỡ hợp đồng.

Có hai cách giải quyết hợp lệ:

1. **Dữ liệu test có ID cố định:** nếu fixture kiểm soát được việc insert `O-100`, giữ path cố định là phương án đơn giản.
2. **ID không thể biết trước:** tạo bản ghi trong callback, trả ID thực vào Map, rồi để Provider State generator đưa ID đó vào tương tác lúc xác minh.

Không nên dựa vào việc một Pact interaction POST chạy trước để sinh ID cho interaction GET. Các tương tác phải **tự chuẩn bị trạng thái độc lập**, có thể chạy riêng, chạy lại hoặc đổi thứ tự.

## 4. Provider State generator đi qua hai pha khác nhau

```mermaid
flowchart TD
    A[Consumer khai báo expression và example trong Java DSL]
    B[Consumer test gọi HTTP client thật trên Pact mock server]
    C[Pact file lưu interaction và generator metadata]
    D[Provider verifier tải Pact]
    E[State callback tạo bản ghi và trả Map orderId]
    F[Verifier thay expression bằng ID thực]
    G[Verifier gửi HTTP và kiểm tra response provider]
    A --> B --> C --> D --> E --> F --> G
```

**Consumer test:** consumer gửi `GET /orders/O-EXAMPLE` đến mock server; mock server trả response mẫu để kiểm tra client gửi đúng request và giải mã kết quả. Consumer **không gọi state handler** và không cần database của provider.

**Provider verification:** verifier gọi handler tương ứng với `given`, nhận Map chứa `orderId`, giải biểu thức `${orderId}` tại vị trí generator đã khai báo rồi gửi request tới ứng dụng Spring thật. Provider phải trả HTTP status, header, body khớp hợp đồng và các matcher tương ứng.

Pact Broker lưu Pact và kết quả xác minh theo phiên bản. **Broker không chạy provider state callback và không thay giá trị trong HTTP request**; việc đó thuộc provider verifier.

## 5. Java DSL: lấy ID động cho request path và response

Một tương tác minh họa với Pact JVM Java DSL hỗ trợ Provider State generator:

```java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;

@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact getOrderWithDynamicId(PactDslWithProvider pact) {
    return pact
        .given("an existing order is available")
        .uponReceiving("get an order by its generated ID")
            .method("GET")
            .pathFromProviderState(
                "/orders/${orderId}",
                "/orders/O-EXAMPLE")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .valueFromProviderState(
                    "orderId", "${orderId}", "O-EXAMPLE")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

Giải thích từng thành phần:

- `given("an existing order is available")` đặt **tên provider state**; tên này cần khớp tên handler bên provider.
- `pathFromProviderState("/orders/${orderId}", "/orders/O-EXAMPLE")` khai báo **đường dẫn khi verify** và **đường dẫn mẫu khi consumer test**.
- `valueFromProviderState("orderId", "${orderId}", "O-EXAMPLE")` mô tả giá trị phản hồi liên kết với ID mà state handler cung cấp, theo khả năng generator của Pact JVM đang sử dụng.
- `stringValue("status", "CREATED")` giữ giá trị nghiệp vụ cố định.
- `toPact()` hoàn tất tương tác.

Đây là mẫu DSL cho một **dòng Pact JVM có các phương thức này**. Tên API, khả năng kết hợp matcher với generator và cách biểu diễn metadata phụ thuộc **phiên bản Pact JVM và Pact specification**. Dự án phải đối chiếu tài liệu của bộ phiên bản đang dùng, thay vì chỉnh file Pact JSON sinh ra bằng tay.

Tương tác ở trên chỉ là phương thức định nghĩa Pact. Một consumer test thực còn phải gọi adapter HTTP production:

```java
@Test
@PactTestFor(pactMethod = "getOrderWithDynamicId")
void getOrderThroughRealClient(MockServer mockServer) {
    RestClient http = RestClient.builder()
        .baseUrl(mockServer.getUrl())
        .build();

    OrderClient client = new OrderClient(http);
    OrderResponse result = client.findById("O-EXAMPLE");

    assertEquals("O-EXAMPLE", result.orderId());
    assertEquals("CREATED", result.status());
}
```

Đoạn test giả định `OrderClient.findById` là **phương thức production thật** gửi `GET /orders/{id}` và giải mã JSON; `OrderResponse` là DTO của consumer. Để chạy thực tế cần đặt phương thức `@Pact` trong lớp test với `PactConsumerTestExt`, đầy đủ import, JUnit Jupiter, Pact JVM và cấu hình Spring/Jackson phù hợp. Spring `RestClient` cần phiên bản Spring Framework hỗ trợ nó. **Không** thay `OrderClient` bằng một request HTTP dựng tay chỉ trong test.

Giá trị `O-EXAMPLE` dùng ở consumer là có chủ đích: mock server cần ví dụ xác định. Consumer không cần biết trước ID mà database provider sẽ sinh khi verifier chạy.

## 6. State handler trả dữ liệu cho biểu thức

Phía provider Java/Spring, callback `@State` thiết lập trạng thái rồi **trả về Map có key trùng tên biến tham chiếu**:

```java
@State("an existing order is available")
Map<String, Object> existingOrder() {
    // testFixture là helper do dự án tự cài đặt.
    testFixture.cleanOrders();
    Order order = testFixture.insertOrderWithGeneratedId(
        "C-101", "CREATED");
    return Map.of("orderId", order.getId());
}
```

Nếu database cấp ID `O-92c6f1`, giá trị trả về về mặt ý nghĩa là:

```json
{
  "orderId": "O-92c6f1"
}
```

Biểu thức `${orderId}` trỏ tới **key `orderId` trong Map**, không phải tên biến Java bất kỳ. Nếu handler trả `id` nhưng DSL tham chiếu `${orderId}`, verifier sẽ không tìm thấy dữ liệu mong muốn. Cần giữ key và kiểu giá trị nhất quán, không che lỗi bằng một ID mặc định không tồn tại.

Trong Pact JUnit 5 provider verification, khung có thể như sau:

```java
@Provider("order-service")
@PactBroker
class OrderProviderPactTest {

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @State("an existing order is available")
    Map<String, Object> prepareOrder() {
        testFixture.cleanOrders();
        Order order = testFixture.insertOrderWithGeneratedId(
            "C-101", "CREATED");
        return Map.of("orderId", order.getId());
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **khung minh họa**, cần dependency Pact provider JUnit 5, import, khởi động Spring app, thông tin Pact Broker và cấu hình HTTP target thật. `testFixture` là tiện ích tự xây dựng. Callback phải tạo bản ghi **đã lưu và nhìn thấy được bởi HTTP server** trước khi verifier gửi request. Với Spring chạy ở transaction/luồng khác, rollback của test không mặc nhiên cô lập hoặc công bố được dữ liệu; cần quản lý commit và cleanup theo kiến trúc test.

## 7. Provider State expression ở những vị trí khác

Nhu cầu không chỉ xuất hiện trong request path. Tùy phiên bản Pact specification/JVM, các generator có thể hoạt động ở những vị trí sau:

| Vị trí | Ví dụ về nhu cầu | Giá trị lấy từ state |
|---|---|---|
| Request path | `GET /orders/${orderId}` | ID của bản ghi mới tạo |
| Request query | `GET /orders?customerId=${customerId}` | ID khách hàng trong fixture |
| Request header | `X-Test-Context: ${contextId}` | Metadata test khi API thực sự yêu cầu |
| Request JSON body | `{"customerId":"${customerId}"}` | Tham chiếu khách hàng đã seed |
| Expected response body | `$.orderId = ${orderId}` | ID tương ứng với request |

Với những vị trí khác path, DSL có thể cung cấp các API như `queryParameterFromProviderState` hoặc `headerFromProviderState` trong phiên bản có hỗ trợ; cần đối chiếu tên phương thức, kiểu tham số và phạm vi hỗ trợ của runtime. **Chỉ viết chuỗi `${orderId}` trong `path(...)` hay `body(...)` thông thường không đảm bảo nội suy**: vị trí đó phải có generator metadata đúng.

Không publish access token hoặc secret sản xuất làm example trong Pact file hay log CI. Nếu xác minh một header có giá trị động, dùng dữ liệu **chỉ dành cho test**, tách xác thực nhạy cảm ra khỏi fixture công khai và bảo vệ thông tin môi trường.

## 8. Giá trị ngẫu nhiên, thời gian và các generator khác

Pact có thể hỗ trợ các generator khác ngoài Provider State tùy phiên bản specification/runtime, như số ngẫu nhiên, UUID, ngày/giờ hoặc URL runtime của mock server. Mục đích chung là cung cấp giá trị tại thời điểm chạy, nhưng **không phải generator nào cũng phù hợp mọi trường hợp**.

| Dữ liệu | Cách thiết kế thường hợp lý | Điều cần tránh |
|---|---|---|
| `orderId` trong response tạo đơn | Type/pattern matcher; generator nếu tương tác cần giá trị ở runtime | Ép provider luôn trả một ID mẫu |
| ID của tài nguyên GET đã seed | Provider State generator trỏ tới fixture | Gửi ID chưa được tạo trong database |
| `createdAt` hoặc `updatedAt` | Matcher kiểu/format nếu consumer đọc | So sánh với “thời gian hiện tại” hard-code |
| URL của Pact mock server | Sử dụng URL runtime từ test framework | Hard-code `localhost:8080` trong consumer test |
| `status = CREATED` | Giá trị chính xác | Dùng matcher cho phép mọi chuỗi |

Nếu consumer chỉ cần `orderId` không rỗng, matcher có thể đủ. Nếu cần bảo đảm response thuộc **đúng bản ghi vừa truy vấn**, nên thiết kế ràng buộc quan hệ giữa request và response; Provider State expression là một công cụ có thể dùng khi công cụ hỗ trợ. Đừng thêm generator khi dữ liệu có thể cố định một cách an toàn và đơn giản.

## 9. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Verifier gọi `/orders/O-EXAMPLE` thay vì ID thực | Thiếu generator metadata hoặc runtime không hỗ trợ | Xem DSL, Pact đã sinh và version verifier |
| Handler tạo đơn nhưng request trả `404` | Path không lấy đúng ID, dữ liệu chưa commit hoặc ứng dụng dùng DB khác | Xem Map, expression, transaction, HTTP target |
| Không giải được `orderId` | Tên biến sai hoặc Map không có key | Đồng nhất `orderId` và `${orderId}` |
| Consumer test thất bại vì ID provider khác example | Đưa ID thật từ DB vào consumer mock test | Dùng example tại consumer, state value tại provider |
| Provider trả sai đơn nhưng contract vẫn xanh | Type matcher quá rộng | Thêm ràng buộc quan hệ ID và test nghiệp vụ phù hợp |
| Test phụ thuộc thứ tự tương tác | ID được tạo bởi interaction trước | Mỗi `@State` chuẩn bị dữ liệu độc lập |
| Provider test không được thực thi | JUnit engine/extension hoặc build task sai | Kiểm tra JUnit Jupiter và Pact provider module |
| Broker có kết quả nhưng khi deploy vẫn lỗi | Pact/version cũ, tương tác thiếu hoặc state sai | Xác minh đúng cặp phiên bản và coverage consumer |

**Không chữa lỗi provider state bằng cách nới matcher vô điều kiện.** Nếu thực tế API trả sai tài nguyên, cho phép mọi ID sẽ che lỗi tích hợp. Nếu lỗi do fixture, hãy sửa dữ liệu hoặc biểu thức ở nguồn rồi chạy lại.

## 10. Dữ liệu động vẫn phải cô lập và tái lập được

ID có thể thay đổi giữa các lần chạy, nhưng **kết quả test phải có tính xác định về hành vi**:

1. Mỗi tương tác tự thiết lập toàn bộ precondition. GET không phụ thuộc tương tác POST chạy trước để sinh ID.
2. Handler trả Map gồm đầy đủ key được tham chiếu. Không dựa vào biến toàn cục hoặc dữ liệu của một test khác.
3. Dùng database/schema/container test riêng, hoặc reset dữ liệu theo cơ chế đáng tin; tránh rò rỉ state khi chạy song song.
4. Kiểm tra bản ghi đã commit và có thể thấy từ provider HTTP server, nhất là khi test và ứng dụng dùng các transaction khác nhau.
5. Nếu có timestamp, đồng hồ hoặc random seed, đặt quy tắc ổn định hoặc matcher phản ánh hợp đồng thật.
6. Khi xác minh nhiều consumer hoặc nhiều phiên bản, mỗi interaction phải chuẩn bị dữ liệu phù hợp, không dùng chung ID “ma thuật” từ môi trường staging.

Đôi khi ID cố định là lựa chọn tốt: ví dụ môi trường H2 test cho phép insert `O-100` trực tiếp. Provider State generator đặc biệt hữu ích khi cơ sở dữ liệu, ORM hoặc chính provider **buộc phải sinh ID mới** và ID ấy cần xuất hiện trong request hoặc expected response.

## 11. Kiểm soát tương thích và CI/CD

Provider State generator đòi hỏi phía tạo Pact và phía verification đều hiểu được specification tương ứng. Trong dự án Java/Spring cần kiểm tra:

- Phiên bản các module **Pact JVM consumer** và **Pact JVM provider** được chọn tương thích, nhất là hỗ trợ generator ở các vị trí cần dùng.
- Consumer test JUnit 5 thật sự chạy `PactConsumerTestExt`, gọi client production qua mock server và sinh Pact mới.
- Provider verification thực thi `@State`, nhận Map, thay biểu thức và gọi Spring HTTP endpoint thật với dữ liệu đã seed.
- Java, Spring Boot, JUnit Platform/Jupiter, Pact JVM và build tool không có xung đột khiến tests bị bỏ qua.
- Pact trên Broker gắn đúng **consumer version**; kết quả provider verification gắn đúng **provider version**.

Một luồng CI điển hình:

```text
Consumer CI
  -> run client contract tests with example O-EXAMPLE
  -> generate Pact including matching rules/generators
  -> publish Pact + consumer version

Provider CI
  -> load Pact from Broker
  -> @State inserts order, returns orderId in Map
  -> verifier replaces provider state expression
  -> send HTTP to real provider and compare response
  -> publish result + provider version

Before deploy
  -> check compatibility of versions expected to run together
```

Pact Broker có thể hỗ trợ kiểm tra khả năng triển khai như `can-i-deploy` khi đã cấu hình môi trường/phiên bản phù hợp. Dữ liệu sinh động không thay thế việc quản lý version: test chạy với provider A không tự chứng minh provider B tương thích.

Ví dụ provider mới đổi endpoint thành `/v2/orders/{id}` mà consumer vẫn gọi `/orders/{id}`. Generator vẫn cung cấp đúng ID nhưng request path cũ sẽ không được đáp ứng: **provider verification phải thất bại**, đây là thay đổi phá vỡ tích hợp. Ngược lại, database tạo ID khác `O-EXAMPLE` không phải breaking change nếu generator/matcher đã diễn đạt đúng cam kết.

**Liên hệ Spring Cloud Contract:** công cụ này thường sinh provider tests và stub từ contract DSL do nhóm quản lý. Việc cô lập fixture, dùng ID nhất quán và không buộc dữ liệu ngẫu nhiên vào test vẫn quan trọng, nhưng **cú pháp Provider State expression của Pact không tự động có ý nghĩa tương đương trong Spring Cloud Contract**; cần dùng cơ chế DSL và setup riêng của công cụ đó.

## 12. Checklist khi mô tả giá trị sinh động

- [ ] Đã phân biệt example value, matching rule và generator cho từng trường.
- [ ] Dữ liệu nào consumer phụ thuộc chính xác (status, enum, mã lỗi) được ràng buộc chính xác.
- [ ] ID biến đổi chỉ dùng example ở consumer mock test; provider được phép dùng ID thật do fixture tạo.
- [ ] Biểu thức `${orderId}` được gắn bằng DSL generator phù hợp, không chỉ viết như một chuỗi thường.
- [ ] Tên `given(...)` khớp tên handler `@State`, key Map khớp tên trong expression.
- [ ] Provider state seed dữ liệu độc lập và ứng dụng HTTP có thể đọc được trước lúc verification.
- [ ] Matcher đủ chặt với quan hệ request–response mà consumer thực sự cần.
- [ ] Consumer test gọi HTTP adapter production, không gửi request tự dựng thay client.
- [ ] Các phiên bản Pact JVM và Pact specification hỗ trợ vị trí generator cần dùng.
- [ ] Pact và verification result được publish cùng đúng phiên bản consumer/provider; CI kiểm tra tương thích trước deploy.

**Ghi nhớ:** matching rule trả lời **“Giá trị nào hợp lệ?”**, còn generator trả lời **“Lấy hoặc tạo giá trị nào khi test chạy?”**. Provider State generator giúp dùng dữ liệu thật do callback `@State` tạo ra thay cho ID cố định trong các request và kỳ vọng cần thiết. Khi đi cùng matcher hợp lý, fixture cô lập và CI/CD có version rõ ràng, contract test phát hiện thay đổi phá vỡ tích hợp thay vì thất bại do giá trị động của môi trường.
