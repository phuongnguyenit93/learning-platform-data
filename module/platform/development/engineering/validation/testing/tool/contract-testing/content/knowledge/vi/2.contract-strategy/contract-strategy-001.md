# Hợp đồng do consumer dẫn dắt (consumer-driven contract)

Trong kiến trúc microservice, một service thường gọi API hoặc nhận thông điệp từ nhiều service khác. Chỉ một thay đổi nhỏ ở phía cung cấp cũng có thể làm hỏng luồng nghiệp vụ của phía sử dụng: đổi kiểu dữ liệu, bỏ trường, đổi mã trạng thái hoặc thay đổi cách biểu diễn lỗi. Kiểm thử hợp đồng do consumer dẫn dắt (consumer-driven contract testing, CDC) giúp phát hiện những thay đổi như vậy trước khi chúng đi vào môi trường tích hợp hoặc production.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, CDC là cách tự động hóa việc xác nhận các tương tác thực sự được service tiêu thụ yêu cầu. Với Java/Spring, Pact cung cấp DSL để consumer mô tả tương tác, Pact Broker lưu và phân phối hợp đồng cùng kết quả xác minh, còn Spring Cloud Contract cung cấp một hướng tiếp cận khác để định nghĩa hợp đồng và sinh test hoặc stub. Bài này tập trung vào nguyên tắc CDC, quy trình từ consumer đến provider và cách đưa kết quả vào CI/CD.

## 1. CDC giải quyết vấn đề gì?

Giả sử `checkout-service` gọi `catalog-service` để lấy thông tin sản phẩm trước khi tính giá đơn hàng. Checkout chỉ cần mã sản phẩm, tên và giá:

```http
GET /api/products/SKU-42
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "SKU-42",
  "name": "Coffee",
  "price": 12.50
}
```

Nếu catalog đổi `price` từ số sang chuỗi, bỏ trường `id`, hoặc trả về `404` trong trường hợp trước đây trả `200`, checkout có thể không đọc được phản hồi. Unit test riêng của catalog vẫn có thể xanh; unit test riêng của checkout cũng có thể xanh vì mỗi bên đang kiểm tra logic nội bộ của chính nó. Lỗi chỉ xuất hiện khi hai service gặp nhau.

CDC ghi lại kỳ vọng của consumer đối với từng tương tác và yêu cầu provider xác minh rằng mình đáp ứng được các kỳ vọng đó. Nhờ vậy, thay đổi ảnh hưởng đến consumer được phát hiện ngay trong pipeline của provider.

CDC phù hợp khi:

- Nhiều service được phát triển và triển khai độc lập.
- Consumer chỉ sử dụng một phần nhỏ trong API của provider.
- Các nhóm cần phản hồi nhanh về khả năng tương thích mà không phải dựng toàn bộ hệ thống tích hợp cho mỗi lần chạy.
- API hoặc message có nhiều consumer với nhu cầu khác nhau.

CDC không thay thế unit test, integration test, kiểm thử hiệu năng hay kiểm thử end-to-end. Nó xác minh ranh giới tương tác giữa hai thành phần; nó không chứng minh toàn bộ nghiệp vụ của hệ thống là đúng.

## 2. Các vai trò và nội dung của một hợp đồng

Trong CDC, hai vai trò được xác định theo hướng dữ liệu:

- **Consumer** là thành phần gọi API hoặc nhận message từ thành phần khác. Ví dụ: `checkout-service` gọi catalog.
- **Provider** là thành phần cung cấp API hoặc phát message. Ví dụ: `catalog-service` trả thông tin sản phẩm.

Một hợp đồng thường mô tả một hoặc nhiều **interaction**. Với HTTP, một interaction có thể gồm:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Provider state | Sản phẩm SKU-42 đang hoạt động | Điều kiện dữ liệu cần có trước khi xác minh |
| Request | `GET /api/products/SKU-42` | Consumer gửi yêu cầu gì |
| Response | `200` và JSON sản phẩm | Consumer cần nhận được gì |
| Matching rules | `price` là số thập phân | Quy tắc so khớp giá trị |
| Metadata | Consumer, provider, phiên bản | Nguồn gốc và vòng đời của hợp đồng |

Hợp đồng mô tả hành vi quan sát được ở biên giao tiếp, không mô tả cách provider cài đặt bên trong. Consumer không cần biết provider dùng JPA, JDBC, cache hay gọi service nội bộ nào. Provider có thể thay đổi các chi tiết đó miễn là tương tác vẫn đáp ứng hợp đồng.

### Provider state là gì?

Provider state mô tả trạng thái dữ liệu hoặc điều kiện cần thiết để chạy một interaction. Chẳng hạn, interaction “lấy sản phẩm đang hoạt động” cần một sản phẩm có mã SKU-42 trong cơ sở dữ liệu kiểm thử.

Provider state không phải là một API nghiệp vụ mà consumer gọi trong production. Đây là điểm móc dành cho môi trường xác minh hợp đồng để chuẩn bị dữ liệu trước mỗi interaction. Mỗi state nên có tên thể hiện điều kiện nghiệp vụ, chẳng hạn:

- `product SKU-42 is available`
- `customer has an active subscription`
- `order has been cancelled`

Tên state cần ổn định và có ý nghĩa với cả nhóm consumer lẫn provider. Phần triển khai state thuộc trách nhiệm provider vì provider kiểm soát dữ liệu và môi trường của mình.

### Matching rule giúp hợp đồng bền vững

Không phải trường nào cũng cần khớp một giá trị cố định. Nếu hợp đồng chỉ quan tâm `price` là số, việc khóa giá trị mẫu thành đúng `12.50` có thể khiến test thất bại khi dữ liệu hợp lệ đổi thành `15.00`. Matching rule cho phép kiểm tra kiểu hoặc mẫu dữ liệu phù hợp với nhu cầu của consumer.

Hãy chọn mức kiểm tra theo ý nghĩa của trường:

- Dùng giá trị chính xác khi giá trị đó có ý nghĩa với tương tác, ví dụ mã SKU được yêu cầu trong URL và phản hồi.
- Dùng kiểu dữ liệu hoặc biểu thức phù hợp khi consumer chỉ phụ thuộc vào cấu trúc, ví dụ `price` là số.
- Kiểm tra trường bắt buộc nếu consumer cần trường đó để xử lý.
- Chỉ kiểm tra trường tùy chọn khi consumer thực sự có logic phụ thuộc vào nó.

Đừng đưa mọi trường trong response của provider vào hợp đồng. Hợp đồng quá rộng khiến provider khó thay đổi và tạo ra lỗi giả khi những phần consumer không sử dụng thay đổi.

## 3. Quy trình CDC từ consumer đến provider

Một quy trình CDC điển hình gồm các bước sau:

1. Consumer xác định tương tác mà ứng dụng thực sự sử dụng.
2. Consumer viết test chạy ứng dụng hoặc adapter của mình trước một mock server. Test vừa kiểm tra hành vi của consumer vừa tạo hợp đồng.
3. Consumer publish hợp đồng lên Pact Broker kèm phiên bản của ứng dụng.
4. Provider lấy các hợp đồng liên quan và chạy provider verification trên ứng dụng thật trong môi trường kiểm thử.
5. Provider publish kết quả xác minh lên Broker.
6. Pipeline dùng thông tin phiên bản và kết quả xác minh để quyết định một phiên bản có thể được triển khai cùng các phiên bản đang chạy hay không.

```mermaid
flowchart TD
    C[Consumer: checkout-service] --> T[Consumer test với Pact mock server]
    T -->|Tạo và publish pact| B[Pact Broker]
    B -->|Cung cấp pact cần xác minh| V[Provider verification]
    V --> P[Provider: catalog-service]
    V -->|Publish kết quả| B
    B --> D[CI/CD: kiểm tra tương thích]
    D -->|Đủ điều kiện| R[Triển khai phiên bản]
```

Điểm quan trọng là consumer test và provider verification có mục đích khác nhau. Consumer test xác nhận consumer gửi request và xử lý response như dự kiến. Provider verification xác nhận ứng dụng provider đang chạy có thể đáp ứng request đó. Cả hai phía cùng tham gia vào một hợp đồng, nhưng mỗi phía kiểm tra trách nhiệm của chính mình.

## 4. Viết hợp đồng ở phía consumer với Pact

Pact cho phép khai báo interaction bằng Java DSL. Ví dụ dưới đây mô tả kỳ vọng của `checkout-service` khi lấy sản phẩm SKU-42 từ `catalog-service`. Các import và cấu hình dependency được lược bỏ để tập trung vào luồng kiểm thử; API cụ thể có thể thay đổi nhẹ theo phiên bản Pact JVM đang dùng.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-service")
class CatalogConsumerPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact productIsAvailable(
            PactDslWithProvider builder) {

        return builder
            .given("product SKU-42 is available")
            .uponReceiving("a request for product SKU-42")
            .path("/api/products/SKU-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of(
                "Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("id", "SKU-42")
                .stringType("name", "Coffee")
                .decimalType("price", 12.50))
            .toPact();
    }

    @Test
    void checkoutCanReadProduct(MockServer server)
            throws Exception {

        var request = HttpRequest.newBuilder(
                URI.create(
                    server.getUrl() + "/api/products/SKU-42"))
            .header("Accept", "application/json")
            .GET()
            .build();

        var response = HttpClient.newHttpClient().send(
            request,
            HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains("SKU-42"));
    }
}
```

Trong dự án thực tế, phần test nên gọi đúng HTTP client, adapter hoặc service mà code production của consumer sử dụng. Khi đó test có thể phát hiện cả lỗi ở cách consumer tạo request lẫn lỗi ở cách consumer đọc response. Ví dụ trên dùng JDK `HttpClient` để làm rõ cách gọi mock server; nó không thay thế việc kiểm tra adapter thực tế của ứng dụng.

Một consumer test tốt có các đặc điểm:

- Interaction có tên dễ hiểu, mô tả hành động nghiệp vụ thay vì tên hàm nội bộ.
- Request phản ánh đúng method, path, query, header và body mà consumer gửi.
- Response chỉ chứa những trường consumer cần, với matching rule phù hợp.
- Test gọi code production của consumer và kiểm tra kết quả mà consumer cần dùng.
- Provider state được đặt tên rõ ràng để provider có thể chuẩn bị dữ liệu tương ứng.

Khi test chạy, Pact tạo file hợp đồng (pact file). File này là đầu ra có thể lưu trữ và publish; nó không chỉ là tài liệu mô tả API. Mỗi lần consumer thay đổi cách tương tác, test sẽ cập nhật hợp đồng theo kỳ vọng mới.

## 5. Xác minh hợp đồng ở phía provider bằng Spring Boot

Provider verification chạy các interaction trong hợp đồng với ứng dụng provider đang hoạt động. Với Spring Boot, có thể khởi chạy ứng dụng trên cổng ngẫu nhiên và cấu hình Pact gửi request đến cổng đó.

Ví dụ minh họa với Pact JVM và JUnit 5:

```java
@Provider("catalog-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product SKU-42 is available")
    void productIsAvailable() {
        productRepository.save(
            new Product(
                "SKU-42",
                "Coffee",
                new BigDecimal("12.50")));
    }
}
```

Các import, bean repository, cấu hình Broker và phiên bản thư viện được lược bỏ. Trong dự án thật, `productRepository` cần được inject; provider state phải chuẩn bị dữ liệu trong đúng database hoặc nguồn dữ liệu mà ứng dụng đang dùng. Cần dọn dữ liệu sau interaction hoặc tạo dữ liệu cô lập để mỗi lần xác minh có thể chạy độc lập.

Khi chạy verification, Pact đọc các interaction, gọi state handler tương ứng, gửi request đến provider và so sánh response thực tế với kỳ vọng trong hợp đồng. Nếu provider trả sai status, thiếu trường consumer cần, sai kiểu dữ liệu hoặc không khớp matching rule, interaction sẽ thất bại.

Một số nguyên tắc khi triển khai provider verification:

- Chạy trên ứng dụng provider thật trong cấu hình kiểm thử, không mock controller hoặc service đang được xác minh.
- Mỗi provider state phải tự chuẩn bị dữ liệu cần thiết; không phụ thuộc thứ tự chạy interaction.
- Dùng dữ liệu riêng cho test và dọn dẹp sau khi chạy để tránh test ảnh hưởng lẫn nhau.
- Không gọi hệ thống bên ngoài thật nếu có thể thay bằng dependency test có kiểm soát.
- Giữ cấu hình Broker và token trong biến môi trường hoặc secret store của CI, không commit thông tin xác thực vào repository.
- Đọc log của interaction thất bại để phân biệt lỗi dữ liệu state, lỗi kết nối, lỗi ứng dụng và lỗi không tương thích hợp đồng.

## 6. Quản lý hợp đồng với Pact Broker

Khi chỉ có một consumer và một provider, nhóm có thể lưu file pact như artifact của pipeline. Khi có nhiều service và nhiều phiên bản triển khai, việc trao đổi file thủ công trở nên khó quản lý. Pact Broker giải quyết bài toán lưu trữ và tra cứu hợp đồng tập trung.

Broker lưu các thông tin quan trọng:

- Hợp đồng do consumer publish.
- Tên consumer, provider và phiên bản ứng dụng tạo ra hợp đồng.
- Branch hoặc thông tin build giúp xác định nguồn của phiên bản.
- Kết quả provider verification cho từng cặp phiên bản consumer-provider.
- Thông tin môi trường triển khai để đánh giá khả năng tương thích giữa các phiên bản đang chạy và phiên bản sắp triển khai.

Quy trình quản lý phiên bản cần nhất quán. Mỗi build nên publish hợp đồng với mã phiên bản có thể truy ngược về commit hoặc build, chẳng hạn commit SHA. Provider verification cũng phải gắn kết quả với phiên bản provider tương ứng. Nếu chỉ publish một hợp đồng chung không có thông tin phiên bản, nhóm sẽ khó biết kết quả xác minh áp dụng cho bản build nào.

### Kiểm tra trước khi triển khai

Pact Broker hỗ trợ truy vấn `can-i-deploy`. Pipeline dùng truy vấn này để hỏi liệu phiên bản consumer hoặc provider dự kiến triển khai có tương thích với các phiên bản còn lại trong môi trường đích hay không.

Một pipeline thường được tổ chức như sau:

1. Build và chạy unit test.
2. Chạy consumer contract test, tạo pact và publish lên Broker.
3. Chạy provider verification với các pact cần hỗ trợ và publish kết quả.
4. Trước bước deploy, chạy kiểm tra `can-i-deploy` cho phiên bản và môi trường đích.
5. Chỉ tiếp tục triển khai khi Broker có đủ bằng chứng tương thích theo chính sách của nhóm.
6. Sau khi deploy thành công, ghi nhận phiên bản đã triển khai trong môi trường tương ứng để những lần kiểm tra sau có dữ liệu chính xác.

Không nên coi việc consumer test xanh là bằng chứng provider đã tương thích. Consumer test chỉ chứng minh consumer tạo ra và sử dụng tương tác như hợp đồng mô tả. Provider verification và dữ liệu triển khai trong Broker mới cung cấp bằng chứng ở phía provider và giữa các phiên bản.

## 7. Pact và Spring Cloud Contract

Pact và Spring Cloud Contract đều hỗ trợ tự động hóa kiểm thử hợp đồng trong hệ sinh thái Java, nhưng cách tổ chức hợp đồng và luồng làm việc có khác biệt.

| Khía cạnh | Pact | Spring Cloud Contract |
|---|---|---|
| Cách tiếp cận phổ biến | Consumer định nghĩa interaction mà mình cần | Contract thường được định nghĩa và quản lý ở phía provider |
| Kiểm thử consumer | Consumer test chạy với mock server và sinh pact | Consumer có thể dùng stub được sinh từ contract |
| Kiểm thử provider | Provider verification xác minh pact do consumer publish | Plugin sinh test xác minh provider từ contract |
| Chia sẻ hợp đồng | Pact Broker quản lý pact, verification và trạng thái triển khai | Stub có thể được publish dưới dạng artifact và tải bằng Stub Runner |
| Điểm mạnh | Thể hiện rõ nhu cầu của từng consumer và ma trận tương thích phiên bản | Tích hợp thuận tiện với quy trình contract-first/provider-side và sinh stub/test |

Với Spring Cloud Contract, một contract Groovy có thể mô tả tương tác HTTP và được plugin dùng để sinh provider test cùng stub:

```groovy
Contract.make {
    description "Get product by SKU"

    request {
        method 'GET'
        urlPath('/api/products/SKU-42')
    }

    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body([
            id: 'SKU-42',
            name: 'Coffee'
        ])
    }
}
```

Trong cách dùng phổ biến này, contract nằm ở phía provider và provider build sinh ra test cùng stub artifact. Consumer có thể dùng stub đó để kiểm tra cách tích hợp mà không cần khởi chạy provider thật. Nếu nhóm muốn áp dụng đúng tinh thần consumer-driven, hai bên vẫn cần quy trình để consumer nêu và thống nhất nhu cầu tương tác; công cụ không tự quyết định ai sở hữu yêu cầu nghiệp vụ.

Hãy chọn công cụ dựa trên cách các nhóm phối hợp, hệ thống build và nhu cầu quản lý phiên bản. Tránh trộn hai mô hình mà không quy định rõ nguồn sự thật của hợp đồng, nơi publish artifact và trách nhiệm cập nhật khi tương tác thay đổi.

## 8. Nhận diện thay đổi tương thích và thay đổi phá vỡ hợp đồng

Một thay đổi có thể hợp lệ với provider nhưng vẫn phá vỡ một consumer cụ thể. Ví dụ:

| Thay đổi ở provider | Rủi ro với consumer | Cách CDC phát hiện |
|---|---|---|
| Xóa trường `id` | Consumer dùng `id` để liên kết sản phẩm | Provider verification thất bại vì response thiếu trường bắt buộc |
| Đổi `price` từ number sang string | Consumer parse giá thành kiểu số | Matching rule kiểu dữ liệu không khớp |
| Đổi `GET` thành yêu cầu có header bắt buộc mới | Consumer cũ không gửi header | Request trong pact không còn được provider đáp ứng |
| Đổi status từ `200` sang `204` | Consumer đang đọc response body | Status hoặc body không khớp hợp đồng |
| Thêm trường tùy chọn | Consumer thường không bị ảnh hưởng | Hợp đồng vẫn qua nếu consumer không yêu cầu trường mới |

Không phải mọi thay đổi đều phá vỡ hợp đồng. Thêm trường response thường tương thích nếu consumer bỏ qua trường chưa biết và hợp đồng không khóa toàn bộ response theo cách quá chặt. Tuy nhiên, thay đổi có tương thích hay không còn phụ thuộc cách consumer deserialize JSON, cấu hình serializer và quy tắc kiểm tra trong hợp đồng. Vì vậy, hợp đồng cần phản ánh hành vi thật của consumer, không dựa vào giả định rằng mọi client đều xử lý dữ liệu giống nhau.

Khi verification thất bại, nhóm nên xác định:

1. Consumer có thật sự phụ thuộc vào phần vừa thay đổi không?
2. Hợp đồng có đang kiểm tra quá chặt một giá trị không quan trọng không?
3. Provider state có tạo đúng dữ liệu và điều kiện cần thiết không?
4. Provider có thay đổi ngoài dự kiến hay consumer cần cập nhật theo thay đổi đã thống nhất?
5. Nếu cần thay đổi phá vỡ, có thể triển khai theo giai đoạn để các consumer chuyển đổi trước khi bỏ hành vi cũ không?

Không sửa hợp đồng chỉ để làm pipeline xanh nếu chưa xác nhận consumer đã chấp nhận hành vi mới. Hợp đồng là bằng chứng về thỏa thuận giữa các service; cập nhật nó cần đi cùng thay đổi thực tế ở consumer hoặc provider.

## 9. Các lỗi thiết kế thường gặp

**Đưa toàn bộ response vào hợp đồng.** Điều này khiến mọi thay đổi nội bộ của provider dễ làm test thất bại dù consumer không bị ảnh hưởng. Chỉ mô tả phần consumer sử dụng.

**Dùng giá trị cố định cho dữ liệu biến động.** Nếu consumer chỉ cần một trường có kiểu số, không nên bắt provider luôn trả đúng một con số mẫu. Dùng matching rule để kiểm tra kiểu hoặc miền giá trị phù hợp.

**Provider state phụ thuộc thứ tự chạy.** Một interaction tạo dữ liệu để interaction khác sử dụng sẽ làm test khó chạy song song và khó tái hiện lỗi. Mỗi state nên tự chuẩn bị điều kiện của interaction tương ứng.

**Chỉ test hợp đồng bằng mock ở phía consumer.** Mock server giúp tạo hợp đồng và kiểm tra consumer, nhưng không chứng minh provider thật đáp ứng hợp đồng. Cần provider verification.

**Không gắn hợp đồng với phiên bản build.** Kết quả xác minh cũ có thể bị hiểu nhầm là áp dụng cho phiên bản mới. Publish pact và verification cùng metadata phiên bản có thể truy ngược.

**Coi contract test là end-to-end test.** CDC không xác minh toàn bộ luồng qua tất cả service, tính đúng đắn của nghiệp vụ, độ bền khi tải cao hoặc hành vi triển khai thực tế. Vẫn cần các tầng kiểm thử phù hợp khác.

**Bỏ qua lỗi cấu hình môi trường.** Broker URL, token, provider port hoặc dữ liệu kiểm thử sai có thể khiến verification thất bại trước khi kiểm tra được hợp đồng. Phân loại lỗi hạ tầng và lỗi mismatch để xử lý đúng nguyên nhân.

## 10. Đưa CDC vào CI/CD và quy trình làm việc của nhóm

CDC phát huy tác dụng khi được chạy tự động ở cả hai phía và gắn với vòng đời triển khai. Một cách tổ chức thực tế là:

- **Pipeline consumer:** chạy test khi có thay đổi; publish pact theo phiên bản build và branch.
- **Pipeline provider:** lấy các pact cần xác minh từ Broker; khởi động ứng dụng Spring Boot với dữ liệu kiểm thử; chạy provider verification; publish kết quả.
- **Pipeline deploy:** kiểm tra khả năng tương thích của phiên bản dự kiến với các phiên bản đang triển khai trong môi trường đích.
- **Quy trình thay đổi API:** thông báo cho consumer bị ảnh hưởng, duy trì hành vi cũ trong giai đoạn chuyển đổi khi cần, rồi mới loại bỏ tương tác cũ sau khi có bằng chứng các consumer đã cập nhật.

Nên thống nhất quy ước tên consumer/provider, cách tạo version, branch, môi trường triển khai, nơi lưu secret và cách xử lý pact cũ. Khi có nhiều consumer, provider cần xác minh tất cả hợp đồng còn nằm trong phạm vi hỗ trợ, không chỉ hợp đồng của consumer đang được nhóm phát triển cùng lúc.

Đối với API bất đồng bộ hoặc message-based, nguyên tắc vẫn tương tự: consumer xác định cấu trúc và nội dung message mà nó cần nhận, provider xác minh message được phát ra đáp ứng hợp đồng. Cần phân biệt rõ hợp đồng message với hợp đồng HTTP vì cơ chế kích hoạt, metadata và cách xác minh có thể khác nhau.

## 11. Checklist khi hoàn thành một hợp đồng CDC

Trước khi đưa hợp đồng vào pipeline, hãy kiểm tra:

- [ ] Đã xác định đúng consumer, provider và interaction cần bảo vệ.
- [ ] Request phản ánh đúng method, path, query, header và body thực tế.
- [ ] Response chỉ chứa các trường consumer cần và có matching rule phù hợp.
- [ ] Provider state mô tả điều kiện dữ liệu rõ ràng, có thể chuẩn bị độc lập.
- [ ] Consumer test gọi code tích hợp thực tế và chạy thành công với mock server.
- [ ] Provider verification chạy trên ứng dụng provider với dữ liệu kiểm thử cô lập.
- [ ] Pact và verification được publish cùng metadata phiên bản có thể truy vết.
- [ ] Pipeline kiểm tra khả năng tương thích trước khi deploy vào môi trường đích.
- [ ] Nhóm biết cách xử lý thay đổi phá vỡ và có kế hoạch chuyển đổi consumer.

CDC tạo ra một vòng phản hồi cụ thể giữa nhóm sử dụng và nhóm cung cấp service. Consumer diễn đạt nhu cầu bằng test có thể chạy; provider chứng minh khả năng đáp ứng bằng verification; Broker kết nối các bằng chứng đó với phiên bản và môi trường triển khai. Khi được thiết kế vừa đủ và gắn vào CI/CD, hợp đồng giúp các nhóm phát triển độc lập mà vẫn kiểm soát được rủi ro tích hợp.

