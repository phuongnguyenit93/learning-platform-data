# Bên sử dụng (consumer) và bên cung cấp (provider)

Trong hệ thống gồm nhiều dịch vụ, một dịch vụ thường gọi API hoặc gửi thông điệp đến dịch vụ khác. Hai bên cần thống nhất cách trao đổi: bên gọi phải gửi dữ liệu theo định dạng nào, bên nhận trả về kết quả ra sao, mã trạng thái nào biểu thị thành công và những điều kiện nào phải đúng trước khi một tương tác được thực hiện. **Kiểm thử hợp đồng (contract testing)** tự động kiểm tra những thỏa thuận ở ranh giới giao tiếp đó.

Trong bài này, *consumer* là bên sử dụng một giao diện do dịch vụ khác cung cấp; *provider* là bên cung cấp giao diện ấy. Đây là hai vai trò trong một tương tác cụ thể, không phải nhãn cố định của một ứng dụng hay một nhóm phát triển. Khi thực hành với Java/Spring, có thể dùng Pact để mô tả kỳ vọng của consumer, Pact Broker để chia sẻ hợp đồng và kết quả xác minh, hoặc Spring Cloud Contract để quản lý hợp đồng và sinh kiểm thử, stub cho các bên liên quan.

## 1. Xác định consumer và provider trong một tương tác

Giả sử hệ thống bán hàng có ba dịch vụ:

- **Order Service** nhận đơn hàng và gọi Inventory Service để giữ hàng.
- **Inventory Service** cung cấp API kiểm tra và giữ số lượng tồn kho.
- **Catalog Service** cung cấp thông tin sản phẩm cho Inventory Service.

Trong lời gọi `Order Service → Inventory Service`, Order Service là consumer vì nó gửi yêu cầu và sử dụng phản hồi; Inventory Service là provider vì nó nhận yêu cầu và thực hiện API. Trong lời gọi `Inventory Service → Catalog Service`, vai trò đổi theo tương tác: Inventory Service là consumer, Catalog Service là provider.

| Khía cạnh | Consumer | Provider |
|---|---|---|
| Vai trò | Gọi API hoặc gửi thông điệp, sử dụng kết quả | Nhận yêu cầu hoặc thông điệp, cung cấp kết quả |
| Mối quan tâm | Những trường, trạng thái và hành vi mà mã gọi thực sự phụ thuộc | Khả năng đáp ứng các yêu cầu hợp lệ và duy trì hành vi đã công bố |
| Trách nhiệm trong kiểm thử | Mô tả và kiểm tra kỳ vọng khi giao tiếp | Chứng minh ứng dụng thực tế đáp ứng các kỳ vọng đó |
| Ví dụ | Order Service gọi `POST /api/inventory/reservations` | Inventory Service xử lý endpoint trên |

Một dịch vụ có thể giữ cả hai vai trò cùng lúc. Điều này rất phổ biến trong kiến trúc microservices: một dịch vụ cung cấp API cho dịch vụ phía trên, đồng thời tiêu thụ API của các dịch vụ phía dưới. Vì vậy, khi thiết kế contract test, hãy xác định vai trò theo từng đường giao tiếp, thay vì phân loại cả hệ thống thành consumer hoặc provider.

## 2. Hợp đồng kiểm thử mô tả điều gì?

Hợp đồng là thỏa thuận máy có thể kiểm tra được về một hoặc nhiều tương tác giữa hai bên. Với HTTP/REST, một tương tác thường có hai phần:

1. **Yêu cầu (request):** phương thức HTTP, đường dẫn, query parameter, header và body mà consumer gửi.
2. **Phản hồi (response):** mã trạng thái, header và body mà provider trả về.

Ví dụ, Order Service gửi yêu cầu giữ một sản phẩm:

```http
POST /api/inventory/reservations
Content-Type: application/json

{
  "sku": "SKU-123",
  "quantity": 1
}
```

Provider có thể trả về:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res-8f31",
  "status": "RESERVED"
}
```

Contract test kiểm tra rằng request được tạo đúng theo thỏa thuận và response có cấu trúc, trạng thái cùng những giá trị mà consumer cần. Hợp đồng có thể quy định giá trị chính xác hoặc quy tắc so khớp. Chẳng hạn, `status` có thể phải bằng `RESERVED`, trong khi `reservationId` chỉ cần là chuỗi không rỗng theo một định dạng được chấp nhận.

Một hợp đồng tốt tập trung vào **ranh giới mà consumer phụ thuộc**. Nó thường mô tả:

- Những trường bắt buộc và kiểu dữ liệu của chúng.
- Header ảnh hưởng đến cách gửi hoặc đọc dữ liệu, chẳng hạn `Content-Type` và thông tin xác thực.
- Mã trạng thái và các trường phản hồi mà consumer sử dụng.
- Những giá trị có thể thay đổi, cùng quy tắc so khớp phù hợp.
- Trạng thái dữ liệu cần có để tương tác được kiểm tra, ví dụ một SKU đang còn hàng.

Hợp đồng không cần mô tả cấu trúc bảng cơ sở dữ liệu, thuật toán nội bộ, lớp Java hay mọi trường mà consumer không sử dụng. Những chi tiết đó có thể thay đổi độc lập nếu hành vi ở ranh giới giao tiếp vẫn đáp ứng hợp đồng.

Với hệ thống hướng thông điệp, hai bên cũng có thể thỏa thuận về tên kênh hoặc loại thông điệp, header, payload và quy tắc xác nhận hoặc xử lý. Nguyên tắc vẫn giống HTTP: xác định dữ liệu đi qua ranh giới và cách bên nhận phải phản hồi.

## 3. Trách nhiệm của consumer

Consumer biết rõ mã gọi của mình cần gì từ provider. Vì vậy, consumer nên mô tả kỳ vọng xuất phát từ cách ứng dụng thực sự sử dụng API, không sao chép toàn bộ mô hình dữ liệu nội bộ của provider.

Các trách nhiệm chính của consumer gồm:

1. **Xác định tương tác thực tế.** Bắt đầu từ HTTP client, adapter hoặc thành phần tích hợp đang được ứng dụng sử dụng. Ghi nhận request mà mã đó phải gửi và response mà nó cần đọc.
2. **Viết kiểm thử cùng mã gọi.** Cho client gửi request đến một mock server được dựng từ hợp đồng. Kiểm tra kết quả được chuyển đổi và sử dụng đúng trong ứng dụng.
3. **Đặt kỳ vọng vừa đủ.** Chỉ yêu cầu các trường, header và hành vi mà consumer thực sự cần. Dùng matcher cho dữ liệu biến động như mã định danh, thời gian hoặc số lượng khi không cần cố định giá trị.
4. **Công bố hợp đồng có định danh phiên bản.** Gắn hợp đồng với phiên bản hoặc commit của consumer để provider và pipeline có thể xác định chính xác mã nào tạo ra kỳ vọng đó.
5. **Cập nhật hợp đồng khi nhu cầu tích hợp thay đổi.** Nếu consumer bắt đầu phụ thuộc vào một trường hoặc hành vi mới, kiểm thử hợp đồng cần thể hiện phụ thuộc mới đó.

Với Pact, consumer test thường tạo một hợp đồng từ tương tác được khai báo trong test. Ví dụ rút gọn sau dùng Pact JVM và JUnit 5; các import và phần khởi tạo client được lược bỏ để tập trung vào cấu trúc hợp đồng:

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(consumer = "Order Service", provider = "Inventory Service")
    RequestResponsePact reserveItem(PactDslWithProvider builder) {
        return builder
            .given("SKU-123 is available")
            .uponReceiving("a request to reserve one unit")
            .path("/api/inventory/reservations")
            .method("POST")
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-123")
                .integerValue("quantity", 1))
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("reservationId")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveItem")
    void sends_reservation_request_and_reads_response(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        Reservation result = client.reserve("SKU-123", 1);

        assertEquals("RESERVED", result.status());
        assertNotNull(result.reservationId());
    }
}
```

`given("SKU-123 is available")` mô tả trạng thái provider cần có để tương tác hợp lệ. Nó không phải là response mà consumer mong đợi. `uponReceiving(...)` đặt tên cho tương tác; phần tiếp theo mô tả request và response. Trong ví dụ, consumer yêu cầu `status` đúng bằng `RESERVED`, còn `reservationId` chỉ cần có kiểu chuỗi. Cách so khớp này tránh ràng buộc consumer vào một mã định danh cụ thể do provider sinh ra.

Test phải chạy qua `InventoryClient` hoặc adapter thực tế. Nếu chỉ dựng một mock tùy ý rồi kiểm tra mock đó, kiểm thử có thể bỏ sót lỗi tạo URL, serialize JSON, đặt header hoặc deserialize response trong mã tích hợp thật.

## 4. Trách nhiệm của provider

Provider sở hữu việc triển khai API và phải xác minh rằng ứng dụng đang chạy có thể đáp ứng các tương tác được consumer công bố. Với Pact, provider verification lấy các hợp đồng đã xuất bản, phát lại từng request lên ứng dụng provider và so sánh response thực tế với kỳ vọng trong hợp đồng.

Provider có các trách nhiệm sau:

- Duy trì endpoint, định dạng dữ liệu, mã trạng thái và hành vi tương thích với những consumer còn được hỗ trợ.
- Thiết lập đúng trạng thái dữ liệu cho mỗi tương tác trước khi phát lại request.
- Chạy xác minh trên ứng dụng Spring thực tế trong môi trường kiểm thử, thay vì chỉ kiểm tra một mock của provider.
- Điều tra sai khác và quyết định sửa triển khai, điều chỉnh hợp đồng sau khi phối hợp với consumer, hoặc lên kế hoạch thay đổi có phiên bản.
- Công bố kết quả xác minh gắn với đúng phiên bản provider để pipeline có thể dùng kết quả đó khi đánh giá triển khai.

Ví dụ, provider cần xử lý trạng thái `SKU-123 is available`. Một state handler có thể tạo dữ liệu tồn kho kiểm thử trước khi Pact gửi request:

```java
@Provider("Inventory Service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryRepository inventoryRepository;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-123 is available")
    void skuIsAvailable() {
        inventoryRepository.save(new InventoryItem("SKU-123", 10));
    }
}
```

Đây là khung minh họa cho Pact JUnit 5 provider verification; cấu hình Broker, dependency và cách khởi tạo ứng dụng cần được điều chỉnh theo phiên bản Pact JVM và cấu trúc Spring Boot của dự án. Tên trong `@State` phải khớp với trạng thái `given(...)` ở consumer contract. State handler nên có thể chạy lặp lại an toàn, tạo dữ liệu xác định và dọn dữ liệu sau kiểm thử theo chiến lược của dự án.

Không nên để các lần xác minh phụ thuộc vào dữ liệu dùng chung đang thay đổi. Nếu một test cần SKU còn hàng, hãy tạo SKU trong cơ sở dữ liệu kiểm thử riêng hoặc dùng fixture được kiểm soát. Dùng mã định danh dành riêng cho test, khôi phục trạng thái sau mỗi tương tác và tránh gọi hệ thống bên ngoài có dữ liệu hoặc trạng thái không ổn định. Nhờ đó, kết quả kiểm thử phản ánh hợp đồng thay vì phản ánh thời điểm chạy hoặc dữ liệu còn sót từ lần trước.

## 5. Pact Broker kết nối hai bên như thế nào?

Consumer và provider thường nằm ở repository, pipeline và lịch phát hành khác nhau. Pact Broker là nơi lưu trữ hợp đồng Pact đã công bố cùng kết quả provider verification. Nó giúp hai bên tìm đúng hợp đồng, phiên bản liên quan và trạng thái tương thích trước khi triển khai.

Luồng điển hình:

```mermaid
flowchart TD
    A[Consumer CI chạy Pact test] --> B[Tạo Pact contract]
    B --> C[Publish contract kèm phiên bản consumer]
    C --> D[(Pact Broker)]
    E[Provider CI lấy các contract liên quan] --> D
    E --> F[Chạy provider verification trên ứng dụng]
    F --> G[Publish kết quả verification kèm phiên bản provider]
    G --> D
    D --> H[can-i-deploy kiểm tra khả năng tương thích]
    H --> I[Triển khai phiên bản đã được xác minh]
```

Quy trình thường gồm các bước:

1. Consumer CI chạy contract test. Khi test thành công, pipeline xuất bản Pact lên Broker và gắn với phiên bản build hoặc commit của consumer.
2. Provider CI lấy những hợp đồng áp dụng cho provider, chạy verification trên ứng dụng của build hiện tại và xuất bản kết quả lên Broker.
3. Trước khi triển khai, pipeline dùng `can-i-deploy` để hỏi Broker liệu phiên bản consumer hoặc provider dự định triển khai có tương thích với các phiên bản đang được ghi nhận trong môi trường đích hay không.
4. Sau khi triển khai thành công, pipeline có thể ghi nhận phiên bản đã được triển khai vào môi trường tương ứng. Thông tin này giúp các lần kiểm tra sau phản ánh đúng trạng thái thực tế.

Broker là sổ đăng ký hợp đồng và kết quả xác minh; nó không tự chạy test thay cho CI và cũng không đứng giữa các request production như API gateway. Việc tạo hợp đồng, chạy consumer test và provider verification vẫn do pipeline hoặc môi trường kiểm thử thực hiện.

Định danh phiên bản rất quan trọng. Consumer cần công bố hợp đồng gắn với phiên bản có thể truy ngược về build; provider cần công bố kết quả xác minh cho đúng phiên bản triển khai. Nếu pipeline tái sử dụng một nhãn phiên bản không phản ánh mã nguồn, hoặc bỏ qua branch và môi trường triển khai, Broker có thể đánh giá một tổ hợp phiên bản khác với tổ hợp sắp được phát hành. Hãy thống nhất cách đặt tên service, version, branch và environment trong các pipeline.

## 6. Vai trò của consumer và provider trong Spring Cloud Contract

Spring Cloud Contract (SCC) cũng tự động hóa kiểm thử hợp đồng cho ứng dụng Spring, nhưng cách tổ chức thường gặp khác Pact. Với mô hình phổ biến của SCC, **provider khai báo hợp đồng** trong repository của mình. Plugin Spring Cloud Contract Verifier dùng các hợp đồng đó để sinh kiểm thử phía provider; quá trình build chạy các kiểm thử này trên ứng dụng. SCC cũng có thể sinh stub artifact để consumer dùng khi kiểm thử tích hợp.

Ví dụ hợp đồng Groovy rút gọn cho API giữ hàng:

```groovy
Contract.make {
    description "Reserve one unit of an available item"

    request {
        method POST()
        url "/api/inventory/reservations"
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            quantity: 1
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-8f31",
            status: "RESERVED"
        )
    }
}
```

Trong dự án thực tế, hợp đồng nên dùng matcher cho những giá trị được sinh động như mã đặt chỗ, thời gian hoặc trường có định dạng ổn định nhưng giá trị thay đổi. SCC hỗ trợ mô tả các giá trị theo góc nhìn consumer và producer để kiểm thử provider có thể kiểm tra quy tắc, trong khi stub trả về dữ liệu mẫu phù hợp cho consumer. Cần chọn matcher đủ chặt để bắt lỗi kiểu dữ liệu và định dạng, nhưng đủ linh hoạt để không khóa hợp đồng vào dữ liệu ngẫu nhiên.

Với SCC, quy trình thường diễn ra như sau:

1. Provider lưu các contract trong source control cùng mã nguồn hoặc một kho hợp đồng được quản lý rõ ràng.
2. Build provider chạy plugin Verifier để sinh và thực thi các kiểm thử xác minh trên ứng dụng Spring.
3. Build tạo stub artifact từ hợp đồng và xuất bản artifact đó vào kho Maven hoặc kho artifact mà nhóm sử dụng.
4. Consumer dùng Spring Cloud Contract Stub Runner để lấy stub đúng phiên bản, rồi chạy test client hoặc luồng tích hợp với phản hồi giả lập có cấu trúc theo hợp đồng.

Ví dụ cấu hình test consumer dùng một stub artifact đã xuất bản (tọa độ Maven bên dưới chỉ là minh họa):

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:1.4.0:stubs:8080",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class InventoryClientStubTest {
    // Test InventoryClient như khi gọi một Inventory Service giả lập.
}
```

`Stub Runner` tìm stub theo tọa độ artifact và khởi chạy endpoint giả lập cho test. Consumer có thể kiểm tra cách client tạo request và xử lý response mà không cần khởi động toàn bộ provider hoặc phụ thuộc vào môi trường dùng chung. Trong CI, nhóm có thể cấu hình chế độ lấy stub từ kho artifact thay vì chỉ tìm trong máy cục bộ.

## 7. So sánh cách phối hợp hai vai trò trong Pact và Spring Cloud Contract

| Khía cạnh | Pact | Spring Cloud Contract |
|---|---|---|
| Cách tiếp cận thường gặp | Consumer-driven: consumer test mô tả tương tác mà nó cần | Provider-driven: provider quản lý contract và công bố stub cho consumer |
| Nơi bắt đầu | Test của client hoặc adapter phía consumer | File contract trong dự án provider hoặc kho hợp đồng |
| Kiểm tra phía consumer | Consumer test chạy với mock server được dựng từ Pact | Consumer test chạy với stub do SCC sinh và Stub Runner cung cấp |
| Kiểm tra phía provider | Provider verification phát lại các tương tác trong Pact | Verifier sinh test từ contract rồi chạy trên ứng dụng provider |
| Chia sẻ kết quả | Pact Broker lưu contract và verification result, hỗ trợ `can-i-deploy` | Stub artifact thường được chia sẻ qua kho artifact; pipeline quản lý việc build và sử dụng phiên bản |

Hai công cụ cùng giải quyết rủi ro không tương thích ở ranh giới dịch vụ, nhưng tổ chức nguồn hợp đồng và vòng đời artifact khác nhau. Chọn công cụ dựa trên cách các nhóm phối hợp và cơ chế build hiện có. Nếu dùng cả hai trong cùng hệ thống, hãy xác định rõ hợp đồng nào là nguồn sự thật cho từng tích hợp; tránh duy trì hai bản hợp đồng độc lập mô tả cùng một tương tác nhưng dần lệch nhau.

## 8. Nhận biết thay đổi tương thích và thay đổi phá vỡ hợp đồng

Không phải mọi thay đổi API đều có cùng mức ảnh hưởng. Hãy đánh giá thay đổi từ góc nhìn của consumer đang sử dụng tương tác:

| Thay đổi ở provider | Ảnh hưởng thường gặp | Cách đánh giá |
|---|---|---|
| Thêm trường response tùy chọn | Thường tương thích nếu consumer bỏ qua trường lạ | Kiểm tra cấu hình deserialize; một số client có thể từ chối trường không biết |
| Xóa hoặc đổi tên trường response mà consumer đang đọc | Phá vỡ hợp đồng | Provider verification hoặc consumer test sẽ phát hiện thiếu trường |
| Đổi kiểu dữ liệu, ví dụ số thành chuỗi | Phá vỡ hợp đồng | Kiểm tra matcher kiểu dữ liệu và khả năng deserialize |
| Thêm trường request bắt buộc | Có thể phá vỡ consumer cũ chưa gửi trường đó | Xác minh tất cả consumer còn được hỗ trợ |
| Thêm endpoint mới mà không đổi endpoint cũ | Thường không ảnh hưởng tương tác hiện có | Tạo contract test riêng cho tương tác mới |
| Đổi mã trạng thái hoặc giá trị enum mà consumer kiểm tra chính xác | Có thể phá vỡ hợp đồng | Kiểm tra kỳ vọng thực tế của từng consumer |

Một thay đổi chỉ được xem là an toàn khi các consumer được hỗ trợ vẫn có thể giao tiếp đúng. Chẳng hạn, thêm trường JSON có thể tương thích với client bỏ qua trường lạ, nhưng không an toàn nếu client được cấu hình từ chối thuộc tính không biết. Vì vậy, đừng đánh giá chỉ dựa trên schema hoặc quy ước chung; hãy chạy contract verification và hiểu cách client thực tế giải mã dữ liệu.

Khi thay đổi có nguy cơ phá vỡ tương thích, có thể triển khai theo lộ trình: provider bổ sung hành vi mới theo cách tương thích, consumer chuyển sang dùng hành vi mới, theo dõi các consumer đã nâng cấp, rồi mới loại bỏ hành vi cũ. Với thay đổi không thể duy trì đồng thời, cân nhắc phiên bản API hoặc một kế hoạch phát hành phối hợp có điều kiện rõ ràng.

## 9. Đưa kiểm thử hợp đồng vào CI/CD

Contract test có giá trị nhất khi chạy tự động ở mỗi thay đổi ảnh hưởng đến giao tiếp dịch vụ. Một pipeline điển hình cần bảo đảm các điểm sau:

- **Ở consumer:** chạy test client với mock hoặc stub; chỉ xuất bản hợp đồng khi test thành công; gắn artifact với phiên bản build và branch có thể truy vết.
- **Ở provider:** lấy đúng các hợp đồng liên quan; dựng ứng dụng cùng dữ liệu kiểm thử; chạy xác minh; lưu kết quả cùng phiên bản provider.
- **Trước triển khai:** kiểm tra khả năng tương thích của đúng phiên bản sẽ phát hành với môi trường đích. Với Pact, có thể dùng `can-i-deploy` làm cổng triển khai.
- **Sau triển khai:** ghi nhận phiên bản thực tế trong môi trường để những lần đánh giá tương thích tiếp theo dùng dữ liệu chính xác.
- **Khi thất bại:** lưu log request, response, tên interaction và trạng thái provider đã dùng. Phân loại lỗi là sai request từ consumer, sai hành vi provider, dữ liệu test không được thiết lập đúng hay lỗi cấu hình pipeline.

Không nên coi việc consumer test chạy xanh với mock là bằng chứng provider đã tương thích. Kết luận chỉ đầy đủ khi provider verification cũng thành công trên phiên bản provider tương ứng. Tương tự, một lần provider verification thành công chỉ chứng minh các tương tác được kiểm tra trong hợp đồng đã đáp ứng kỳ vọng; nó không chứng minh toàn bộ nghiệp vụ hoặc mọi đường đi trong hệ thống đều đúng.

## 10. Những lỗi thiết kế thường gặp

**Đưa quá nhiều chi tiết nội bộ vào hợp đồng.** Nếu contract kiểm tra mọi trường của một entity hoặc mọi thuộc tính response, thay đổi nội bộ vô hại cũng khiến nhiều consumer test thất bại. Chỉ giữ lại phần mà consumer thực sự phụ thuộc.

**Hợp đồng quá lỏng.** Nếu mọi trường đều được chấp nhận bằng matcher tổng quát, test có thể bỏ lọt lỗi đổi kiểu dữ liệu, thiếu trường hoặc sai giá trị nghiệp vụ. Matcher cần diễn tả đúng điều consumer cần, ví dụ `status` phải thuộc một tập giá trị được hỗ trợ.

**Chỉ kiểm tra mock.** Consumer test cần chạy qua HTTP client hoặc adapter thật. Provider verification cần gọi ứng dụng provider thật trong môi trường kiểm thử. Nếu hai phía chỉ xác minh các mock riêng biệt, chúng chưa chứng minh có thể giao tiếp với nhau.

**Dùng dữ liệu kiểm thử dùng chung và dễ thay đổi.** Test phụ thuộc vào SKU, tài khoản hoặc bản ghi do người khác tạo có thể lúc xanh lúc đỏ. Dùng provider state có thể tái tạo, dữ liệu cô lập và cơ chế dọn dẹp rõ ràng.

**Không quản lý phiên bản hợp đồng.** Nếu contract hoặc verification result không gắn với đúng phiên bản ứng dụng, pipeline không thể trả lời đáng tin cậy rằng bản build sắp triển khai có tương thích hay không.

**Nhầm contract test với integration test hoặc end-to-end test.** Contract test kiểm tra thỏa thuận tại ranh giới dịch vụ. Nó không thay thế kiểm thử logic nghiệp vụ, khả năng chịu tải, bảo mật toàn diện hoặc luồng người dùng xuyên nhiều dịch vụ. Các loại test này bổ sung cho nhau.

## 11. Checklist khi thiết kế một tích hợp

Trước khi đưa một contract test vào pipeline, hãy xác nhận:

- [ ] Đã xác định đúng consumer, provider và tương tác cụ thể.
- [ ] Request có phương thức, đường dẫn, header và body cần thiết.
- [ ] Response có mã trạng thái, header và các trường mà consumer sử dụng.
- [ ] Giá trị động được so khớp bằng matcher phù hợp; giá trị nghiệp vụ quan trọng được kiểm tra đủ chặt.
- [ ] Consumer test chạy qua client hoặc adapter thực tế.
- [ ] Provider state có thể thiết lập lặp lại và dữ liệu được cô lập.
- [ ] Provider verification chạy trên ứng dụng thực tế và dùng đúng contract.
- [ ] Contract cùng kết quả xác minh được gắn với phiên bản có thể truy vết.
- [ ] Pipeline kiểm tra khả năng tương thích trước khi triển khai phiên bản mới.

Khi consumer và provider hiểu rõ trách nhiệm của mình, hợp đồng trở thành thỏa thuận có thể thực thi thay vì tài liệu chỉ đọc. Consumer mô tả những gì nó cần; provider chứng minh ứng dụng đáp ứng những kỳ vọng đó; Pact Broker hoặc kho stub của Spring Cloud Contract giúp chia sẻ bằng chứng giữa các pipeline. Nhờ vậy, thay đổi ở một dịch vụ có thể được đánh giá sớm trước khi gây lỗi tích hợp ở môi trường dùng chung hoặc production.
