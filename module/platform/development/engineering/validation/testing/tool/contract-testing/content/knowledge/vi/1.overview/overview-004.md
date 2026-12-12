# Hợp đồng, tương tác và bằng chứng xác minh

Trong một hệ thống Java/Spring gồm nhiều dịch vụ, một API có thể vẫn chạy bình thường nhưng tích hợp giữa hai dịch vụ đã hỏng. Chẳng hạn, `checkout-service` gửi yêu cầu lấy đơn hàng và mong nhận được trường `status` dưới dạng chuỗi, trong khi `orders-api` đổi trường đó thành một cấu trúc lồng nhau. Mỗi dịch vụ có thể vượt qua unit test riêng, nhưng luồng gọi giữa chúng vẫn thất bại.

Contract testing kiểm tra chính thỏa thuận tại ranh giới tích hợp: consumer gửi yêu cầu gì, provider phải đáp ứng ra sao và bằng chứng nào cho thấy phiên bản provider hiện tại vẫn đáp ứng các tương tác mà consumer đang sử dụng. Với Java/Spring, Pact, Pact Broker và Spring Cloud Contract cung cấp các cách xây dựng, xác minh và phân phối bằng chứng này.

## 1. Hợp đồng kiểm thử mô tả điều gì?

Trong một tương tác, **consumer** là thành phần gọi dịch vụ; **provider** là thành phần cung cấp API hoặc thông điệp. Đây là vai trò theo từng ranh giới, không phải nhãn cố định của cả ứng dụng: một dịch vụ có thể là consumer của dịch vụ khác và đồng thời là provider cho dịch vụ thứ ba.

Với HTTP, một tương tác thường mô tả hai phần:

- Yêu cầu: method, path, query parameters, headers và body mà consumer gửi.
- Phản hồi: status code, headers và body mà consumer cần để xử lý kết quả.

Với tích hợp bất đồng bộ, hợp đồng có thể mô tả tên kênh hoặc loại thông điệp, metadata, payload và cấu trúc mà bên nhận cần hiểu. Dù dùng HTTP hay message broker, hợp đồng tập trung vào dữ liệu quan sát được qua ranh giới tích hợp. Nó không nên ràng buộc consumer với tên lớp Java, bảng cơ sở dữ liệu hay cách provider triển khai nội bộ.

Ví dụ, `checkout-service` chỉ cần biết rằng `GET /orders/42` trả về HTTP 200 cùng JSON có `id` và `status`. Consumer không cần biết provider lấy đơn hàng từ PostgreSQL, cache hay một dịch vụ khác.

Một hợp đồng hữu ích trả lời được ba câu hỏi:

1. **Tương tác nào đang được sử dụng?** Ví dụ: lấy đơn hàng theo mã, tạo đơn hàng hoặc xử lý đơn hàng không tồn tại.
2. **Phần nào của yêu cầu và phản hồi có ý nghĩa với consumer?** Ví dụ: consumer phụ thuộc vào `status` và `id`, nhưng không dùng trường `internalNote`.
3. **Điều kiện nào được dùng để so khớp dữ liệu?** Một giá trị có thể phải khớp chính xác; giá trị khác chỉ cần đúng kiểu hoặc đúng định dạng.

Hợp đồng không thay thế unit test, integration test hay end-to-end test. Unit test kiểm tra logic bên trong một thành phần. Contract test tập trung vào khả năng tương thích tại một ranh giới cụ thể. End-to-end test kiểm tra một luồng rộng hơn qua nhiều thành phần và thường cần môi trường phức tạp hơn. Kết hợp các lớp kiểm thử này giúp xác định lỗi ở đúng phạm vi.

## 2. Tương tác consumer-provider và vòng đời xác minh

Một quy trình consumer-driven contract testing điển hình diễn ra như sau:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant E as Môi trường triển khai
    C->>C: Chạy test với mock provider
    C->>B: Publish pact kèm phiên bản consumer
    P->>B: Lấy các pact liên quan
    P->>P: Khởi động provider và chuẩn bị provider states
    P->>P: Verify từng interaction
    P->>B: Publish kết quả verify kèm phiên bản provider
    B-->>P: Ma trận tương thích theo phiên bản
    P->>B: can-i-deploy cho môi trường đích
    B-->>P: Cho phép hoặc từ chối theo bằng chứng hiện có
    P->>E: Triển khai khi cổng kiểm tra đạt
```

Ở phía consumer, test chạy mã client thật trước một mock server được tạo từ hợp đồng. Khi test thành công, công cụ tạo pact mô tả các tương tác đã khai báo. Consumer CI publish pact cùng phiên bản consumer, thường là Git commit SHA và thông tin branch.

Ở phía provider, test xác minh khởi động ứng dụng hoặc một target tương đương, thiết lập dữ liệu cho từng provider state rồi phát lại các yêu cầu trong pact. Kết quả xác minh được publish cùng phiên bản provider. Nhờ đó, hệ thống có thể trả lời câu hỏi: phiên bản provider cụ thể này đã được kiểm tra với những hợp đồng consumer nào?

Điểm quan trọng là phải gắn bằng chứng với phiên bản bất biến. Nếu chỉ lưu nhãn chung như `latest`, rất khó xác định chính xác mã nguồn nào đã được xác minh. Git SHA hoặc mã phiên bản build giúp kết quả có thể truy vết và tái lập.

## 3. Viết tương tác ở phía consumer với Pact

Pact hỗ trợ consumer mô tả những tương tác mà mã client thực sự cần. Trong ví dụ dưới đây, `checkout-service` gọi `orders-api` để lấy đơn hàng mã `42`. Test sử dụng Pact JUnit 5 extension để chạy client trước mock server.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-api")
class OrdersClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact order42Exists(PactDslWithProvider builder) {
        return builder
            .given("order 42 exists")
            .uponReceiving("a request for order 42")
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
    @PactTestFor(pactMethod = "order42Exists")
    void returnsOrder(MockServer mockServer) {
        OrdersClient client = new OrdersClient(mockServer.getUrl());

        Order order = client.findById("42");

        assertEquals("42", order.id());
        assertEquals("CONFIRMED", order.status());
    }
}
```

Đây là ví dụ minh họa cho Pact JVM với JUnit 5; tên package và cấu hình phụ thuộc vào phiên bản Pact JVM mà dự án chọn. Các thành phần đáng chú ý:

- `@Pact` đặt tên consumer và cung cấp định nghĩa tương tác.
- `given("order 42 exists")` mô tả trạng thái dữ liệu cần có ở provider khi xác minh. Đây là tên trạng thái, không phải lời gọi tạo dữ liệu ở test consumer.
- `uponReceiving` đặt mô tả dễ đọc cho interaction; `method` và `path` xác định yêu cầu.
- `willRespondWith` khai báo phản hồi mà consumer mong đợi.
- `stringType("id", "42")` yêu cầu trường `id` là chuỗi, dùng `42` làm ví dụ. `stringValue("status", "CONFIRMED")` yêu cầu giá trị `status` khớp chính xác.
- Test nhận `MockServer` và trỏ `OrdersClient` vào server đó. Vì vậy, test kiểm tra cách client tạo request, giải mã response và ánh xạ dữ liệu vào mô hình của ứng dụng.

Không nên đưa mọi trường provider trả về vào hợp đồng chỉ vì chúng xuất hiện trong response mẫu. Chỉ mô tả những gì consumer phụ thuộc vào. Hợp đồng càng bao quát dữ liệu không liên quan, provider càng khó tiến hóa mà không tạo ra thay đổi giả dạng breaking change.

### Chọn quy tắc so khớp phù hợp

Pact có thể so khớp giá trị chính xác hoặc dùng matcher theo kiểu dữ liệu, định dạng hay biểu thức. Hãy chọn quy tắc theo ý nghĩa của trường:

- Dùng so khớp chính xác cho giá trị mà logic consumer phụ thuộc, ví dụ `status = CONFIRMED` trong một kịch bản cụ thể.
- Dùng matcher kiểu dữ liệu cho ID, tên hoặc trường chuỗi mà consumer không phụ thuộc vào giá trị mẫu cụ thể.
- Dùng matcher định dạng cho timestamp, email hoặc mã có quy tắc hình thức rõ ràng.
- Tránh kiểm tra những header biến động theo request như trace ID nếu consumer không dùng chúng để quyết định hành vi.

Nên tạo nhiều interaction cho các nhánh có ý nghĩa với consumer, chẳng hạn đơn hàng tồn tại, không tồn tại và bị từ chối quyền truy cập. Mỗi interaction nên có mô tả và provider state đủ rõ để người đọc hiểu lý do tồn tại của nó.

## 4. Xác minh provider và cô lập dữ liệu

Consumer test chỉ chứng minh mã consumer hoạt động với phản hồi mock theo hợp đồng. Nó chưa chứng minh ứng dụng provider thực sự trả về phản hồi đó. Provider verification lấp khoảng trống này bằng cách phát lại các interaction trên provider đang chạy.

Với Pact JVM, provider test JUnit 5 có thể dùng `@Provider`, `@PactFolder` hoặc loader từ Pact Broker, `PactVerificationInvocationContextProvider` và `PactVerificationContext`. Ví dụ sau dùng pact lưu trong thư mục `pacts`:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
@Provider("orders-api")
@PactFolder("pacts")
class OrdersProviderPactTest {

    @Autowired
    OrderRepository repository;

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @State("order 42 exists")
    void order42Exists() {
        repository.deleteAll();
        repository.save(new Order("42", "CONFIRMED"));
    }
}
```

Trong cấu hình này, Spring Boot khởi động provider trên cổng đã chọn. Pact gọi phương thức có `@State` trước interaction tương ứng; phương thức đó chuẩn bị dữ liệu mà provider cần để tạo response. Khi dùng Pact Broker, thay loader thư mục bằng cấu hình broker và cấp thông tin xác thực qua cấu hình CI hoặc secret store. Không ghi token vào source code.

**Provider state là ranh giới quan trọng để giữ test ổn định.** Mỗi trạng thái phải tạo ra đúng điều kiện mà interaction cần, không phụ thuộc vào thứ tự chạy test hoặc dữ liệu còn sót từ lần chạy trước. Với ứng dụng Spring, có thể dùng repository, test fixture, database riêng cho test hoặc API hỗ trợ chuẩn bị trạng thái. Sau mỗi interaction hoặc mỗi lần chạy, dữ liệu cần được dọn dẹp theo chiến lược nhất quán.

Một số nguyên tắc thực tế:

- Chuẩn bị dữ liệu xác định trước khi verify; tránh phụ thuộc vào dữ liệu dùng chung ở môi trường phát triển.
- Làm cho state handler có thể chạy lặp lại. Chạy lại cùng test phải cho cùng kết quả.
- Cô lập database và các dịch vụ phụ trợ. Nếu provider gọi sang hệ thống khác, cấu hình test double hoặc môi trường kiểm thử dành riêng cho phụ thuộc đó.
- Kiểm soát thời gian, ID ngẫu nhiên và dữ liệu bên ngoài để tránh response thay đổi giữa các lần chạy.
- Không để một interaction làm thay đổi trạng thái khiến interaction kế tiếp thất bại.

Nếu provider verification thất bại, hãy xem interaction nào không khớp, request thực tế được gửi là gì, provider state nào đã chạy và response thực tế khác kỳ vọng ở đâu. Không nên sửa hợp đồng chỉ để làm test xanh khi chưa xác định thay đổi có phản ánh đúng thỏa thuận nghiệp vụ hay không.

## 5. Dùng Pact Broker quản lý hợp đồng và bằng chứng

Pact Broker là nơi lưu trữ pact cùng kết quả provider verification và thông tin phiên bản. Broker giúp các nhóm trả lời những câu hỏi vượt ra ngoài một lần chạy test: consumer nào đang dùng provider, phiên bản provider nào đã xác minh hợp đồng nào và phiên bản nào có thể triển khai vào một môi trường cụ thể.

Một quy trình CI thường có các bước sau:

1. Consumer CI chạy Pact test và publish pact cùng consumer version, thường là Git SHA, cùng branch tương ứng.
2. Khi pact mới được publish hoặc provider có thay đổi, Provider CI lấy các pact cần xác minh.
3. Provider CI khởi động ứng dụng, chuẩn bị provider states, chạy verification và publish kết quả cùng provider version.
4. Trước khi triển khai, pipeline gọi `can-i-deploy` cho đúng participant, version và môi trường đích.
5. Sau khi triển khai thành công, pipeline ghi nhận deployment vào Broker để các lần kiểm tra tiếp theo biết phiên bản nào đang chạy ở môi trường đó.

Ví dụ cổng kiểm tra trước khi triển khai consumer:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Lệnh cần được chạy trong pipeline với thông tin broker hợp lệ. Tên participant phải thống nhất giữa consumer test, provider test và cấu hình Broker. Version phải trùng với version đã publish; nếu publish một SHA nhưng kiểm tra một version khác, bằng chứng không còn gắn với artifact sắp triển khai.

`can-i-deploy` đánh giá bằng chứng đã có trong Broker theo phiên bản và môi trường được yêu cầu. Kết quả đạt không có nghĩa mọi tình huống có thể xảy ra đều đã được kiểm thử; nó cho biết các quan hệ tương thích liên quan đã có bằng chứng theo chính sách và dữ liệu hiện được Broker quản lý. Vì vậy, pipeline phải publish đủ pact, kết quả verification và deployment record. Broker là registry và bộ đánh giá tương thích, không phải API gateway xử lý request runtime.

## 6. Spring Cloud Contract: hợp đồng từ phía provider

Spring Cloud Contract (SCC) là lựa chọn phù hợp khi nhóm sở hữu provider quản lý định nghĩa hợp đồng. Hợp đồng thường nằm trong repository provider. Từ định nghĩa đó, SCC có thể sinh:

- Test phía provider để kiểm tra ứng dụng thực hiện đúng hợp đồng.
- Stub artifact để consumer chạy integration test với hành vi provider đã được mô tả.

Ví dụ Groovy DSL cho endpoint lấy đơn hàng:

```groovy
Contract.make {
    description "GET /orders/42 returns a confirmed order"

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

Định nghĩa này mô tả một request HTTP và response tương ứng. Trong dự án Spring, `spring-cloud-contract-verifier` được cấu hình để sinh test từ các contract. Nhóm provider cung cấp test base class hoặc cấu hình test phù hợp với cách ứng dụng chạy, chẳng hạn dùng Spring Boot Test và MockMvc hoặc khởi động server trên cổng test. Khi test được sinh và chạy, nó kiểm tra endpoint thực tế có đáp ứng hợp đồng hay không.

Sau khi build, SCC có thể đóng gói stub vào artifact Maven. Consumer dùng Spring Cloud Contract Stub Runner để tải stub theo tọa độ artifact và khởi động server cục bộ cho integration test. Ví dụ:

```java
@AutoConfigureStubRunner(
    ids = "com.example:orders-api:1.4.2:stubs:8080",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
@SpringBootTest
class CheckoutAgainstOrdersStubTest {
    // Test luồng tích hợp của checkout-service qua stub orders-api.
}
```

Trong ví dụ, tọa độ gồm group, artifact, version, classifier `stubs` và cổng server. `LOCAL` yêu cầu stub artifact đã có trong Maven local repository; dự án có thể cấu hình chế độ remote để lấy artifact từ kho lưu trữ phù hợp. Với CI có thể tái lập, nên ghim version stub rõ ràng thay vì chọn một version thay đổi theo thời gian.

Stub giúp consumer kiểm tra cách tích hợp với một hành vi provider đã công bố. Tuy nhiên, test chạy với stub không chứng minh provider đang chạy thật trả về đúng response. Bằng chứng đó đến từ các test xác minh provider được SCC sinh và chạy trong pipeline của provider. Cả hai phía đều cần chạy để kiểm soát đầy đủ vòng đời hợp đồng.

## 7. Chọn Pact hay Spring Cloud Contract?

Hai công cụ giải quyết cùng một nhóm vấn đề nhưng tổ chức quyền sở hữu hợp đồng khác nhau.

| Khía cạnh | Pact | Spring Cloud Contract |
|---|---|---|
| Cách tiếp cận phổ biến | Consumer-driven: consumer khai báo tương tác mình cần | Provider-driven: provider công bố hợp đồng |
| Nơi bắt đầu | Test của consumer tạo pact | Contract được quản lý trong repository provider |
| Xác minh provider | Provider phát lại và verify pact của consumer | SCC sinh test từ contract để kiểm tra provider |
| Stub cho consumer | Mock server được tạo từ pact trong consumer test | Stub artifact được sinh và phân phối, thường qua Stub Runner |
| Quản lý bằng chứng | Pact Broker lưu pact, kết quả verify và thông tin triển khai | Artifact stub và kết quả build/test trong pipeline; có thể kết hợp cơ chế registry theo kiến trúc tổ chức |
| Phù hợp khi | Nhiều consumer có nhu cầu khác nhau và cần thể hiện rõ kỳ vọng của từng consumer | Nhóm provider muốn quản lý API contract tập trung và phân phối stub cho các consumer |

Không có một lựa chọn đúng cho mọi tổ chức. Nếu nhiều nhóm consumer độc lập quyết định cách họ sử dụng API, Pact giúp các kỳ vọng đó hiện rõ và provider có thể xác minh từng pact. Nếu provider là chủ sở hữu hợp đồng chính thức và muốn sinh đồng thời test cùng stub từ một định nghĩa, SCC có quy trình thuận tiện.

Một hệ thống có thể dùng cả hai trong những ranh giới khác nhau. Nếu dùng cả hai cho cùng một API, cần xác định nguồn hợp đồng có thẩm quyền, quy trình cập nhật và cách xử lý sai khác. Duy trì hai định nghĩa độc lập cho cùng một tương tác mà không có cơ chế đồng bộ dễ khiến stub và bằng chứng verification lệch nhau.

## 8. Nhận diện thay đổi tương thích và breaking change

Không phải mọi thay đổi schema đều có cùng mức độ rủi ro. Hãy đánh giá thay đổi theo cách consumer thực sự sử dụng dữ liệu và theo quy tắc so khớp trong hợp đồng.

| Thay đổi ở provider | Đánh giá thường gặp | Lý do cần kiểm tra |
|---|---|---|
| Thêm trường response tùy chọn | Thường tương thích | Consumer cũ thường có thể bỏ qua trường mới, nhưng matcher quá chặt có thể làm test thất bại |
| Xóa hoặc đổi tên trường consumer đang dùng | Breaking change | Consumer có thể không giải mã hoặc không xử lý được response |
| Đổi kiểu trường, ví dụ chuỗi thành object | Breaking change | Mã ánh xạ và logic consumer có thể không còn hoạt động |
| Đổi ý nghĩa hoặc tập giá trị của enum | Có thể breaking | Consumer có thể giả định chỉ tồn tại các giá trị cũ |
| Đổi status code hoặc cấu trúc lỗi | Có thể breaking | Consumer có thể phân nhánh theo status và schema lỗi |
| Thêm query parameter tùy chọn | Thường tương thích | Cần xác minh provider xử lý request cũ và request mới đúng như thỏa thuận |
| Bắt buộc một header hoặc field trước đây không bắt buộc | Có thể breaking | Consumer cũ có thể chưa gửi giá trị mới |

Ví dụ, thêm `estimatedDeliveryDate` vào response có thể tương thích nếu consumer cũ bỏ qua trường đó. Nhưng nếu provider đổi `status` từ chuỗi sang object, consumer đang đọc `order.status()` có thể lỗi ngay cả khi provider vẫn trả HTTP 200.

Khi cần thay đổi phá vỡ tương thích, hãy lập kế hoạch chuyển đổi có kiểm soát: mở rộng provider để hỗ trợ cả dạng cũ và mới, cập nhật consumer, xác minh các phiên bản liên quan, sau đó mới ngừng hỗ trợ dạng cũ. Với thay đổi lớn, có thể cần version endpoint hoặc một giai đoạn chuyển tiếp. Không nên xem việc tăng số phiên bản ứng dụng là bằng chứng thay thế cho contract verification.

## 9. Đưa contract testing vào CI/CD

Một pipeline thực dụng nên gắn mỗi bước với đúng loại bằng chứng.

**Pipeline consumer:**

1. Biên dịch và chạy unit test.
2. Chạy Pact consumer test hoặc integration test với stub đã ghim version.
3. Publish pact cùng version bất biến và branch nếu dùng Pact Broker.
4. Trước triển khai, kiểm tra khả năng tương thích với môi trường đích bằng `can-i-deploy`.
5. Sau triển khai, ghi nhận version đã triển khai để Broker đánh giá các thay đổi tiếp theo.

**Pipeline provider:**

1. Khởi động ứng dụng theo cấu hình test.
2. Chuẩn bị provider states và dữ liệu cô lập.
3. Chạy Pact provider verification hoặc các test do SCC sinh.
4. Publish kết quả verification hoặc stub artifact cùng version build.
5. Chỉ đưa artifact qua cổng triển khai khi các kiểm tra tương thích bắt buộc đạt.

Nên tự động kích hoạt provider verification khi có pact mới hoặc khi provider thay đổi. Nếu chỉ xác minh khi provider có commit, một consumer có thể publish tương tác mới mà chưa được provider kiểm tra. Ngược lại, nếu chỉ kiểm tra khi consumer thay đổi, provider có thể phá vỡ hợp đồng đã tồn tại.

Khi contract test thất bại, pipeline nên hiển thị tên consumer, provider, interaction và phần request/response không khớp. Log không nên chứa token, mật khẩu hoặc dữ liệu cá nhân thật. Các fixture nên dùng dữ liệu giả, có thể tái tạo và không phụ thuộc môi trường production.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Consumer test không khớp mock server | Method, path, query, header hoặc body gửi đi khác interaction | Xem request thực tế từ client; kiểm tra base URL, serialization và giá trị query |
| Provider verification thất bại ở một state | State handler chưa tạo đúng dữ liệu hoặc dữ liệu cũ còn tồn tại | Kiểm tra `@State`, fixture, cleanup và database được test sử dụng |
| Chạy local đạt nhưng `can-i-deploy` không đạt | Sai participant/version, thiếu verification result hoặc chưa ghi nhận deployment | Đối chiếu tên participant, Git SHA, branch và môi trường trong Broker |
| Test với stub đạt nhưng provider thật không đạt | Stub artifact không phản ánh provider build hiện tại hoặc provider verification chưa chạy | Kiểm tra version stub và kết quả test phía provider |
| Test lúc đạt lúc thất bại | Dữ liệu dùng chung, thời gian ngẫu nhiên, thứ tự chạy hoặc phụ thuộc ngoài chưa cô lập | Chạy lại với dữ liệu mới; loại bỏ phụ thuộc thứ tự và cố định fixture |
| Hợp đồng liên tục thất bại sau thay đổi không liên quan | Hợp đồng kiểm tra quá nhiều trường hoặc header không ổn định | Giữ lại các trường consumer thực sự dùng; chọn matcher phù hợp |

Không nên giải quyết mọi lỗi bằng cách nới lỏng matcher. Nếu consumer phụ thuộc vào giá trị cụ thể mà hợp đồng chỉ kiểm tra kiểu dữ liệu, một thay đổi nghiệp vụ có thể lọt qua. Ngược lại, nếu hợp đồng khóa mọi trường response, các thay đổi mở rộng vô hại cũng có thể bị chặn. Mức kiểm tra phải phản ánh đúng sự phụ thuộc thực tế.

## 11. Checklist thiết kế một hợp đồng có thể duy trì

- [ ] Xác định rõ consumer, provider và mục đích của từng interaction.
- [ ] Chỉ mô tả request, response hoặc message mà consumer thực sự phụ thuộc.
- [ ] Dùng giá trị chính xác cho hành vi quan trọng; dùng matcher kiểu hoặc định dạng cho dữ liệu biến động hợp lệ.
- [ ] Bao phủ các nhánh quan trọng như thành công, không tìm thấy và không được phép truy cập.
- [ ] Mỗi provider state có thể tạo dữ liệu xác định và chạy độc lập.
- [ ] Test không phụ thuộc dữ liệu production, thứ tự chạy hoặc dịch vụ ngoài không được kiểm soát.
- [ ] Publish hợp đồng và kết quả xác minh cùng version bất biến.
- [ ] Dùng cổng tương thích trước triển khai và ghi nhận deployment sau khi triển khai.
- [ ] Có quy trình xử lý breaking change và cập nhật consumer theo từng giai đoạn.
- [ ] Có thể truy vết từ lỗi CI đến interaction cụ thể và phần dữ liệu không khớp.

Contract testing phát huy tác dụng khi hợp đồng mô tả chính xác những gì hai phía đã thỏa thuận, provider state tái lập được và kết quả xác minh gắn với phiên bản phần mềm cụ thể. Pact cung cấp luồng consumer-driven cùng Pact Broker để quản lý bằng chứng tương thích; Spring Cloud Contract giúp provider quản lý hợp đồng và sinh test cùng stub. Khi được đặt đúng vào CI/CD, các công cụ này giúp phát hiện sớm thay đổi phá vỡ tích hợp và cung cấp căn cứ rõ ràng trước khi triển khai.
