# Kiến thức đầu vào và hành trình học với hai ứng dụng Java

Kiểm thử hợp đồng (contract testing) xác minh rằng hai ứng dụng có thể tiếp tục giao tiếp với nhau theo những điều khoản mà bên gọi và bên cung cấp đã thống nhất. Thay vì kiểm tra toàn bộ hệ thống qua một môi trường tích hợp lớn, ta mô tả các tương tác HTTP mà ứng dụng tiêu thụ thực sự cần, rồi kiểm tra xem ứng dụng cung cấp có đáp ứng đúng những tương tác đó hay không.

Trong module này, bạn sẽ thực hành trên hai ứng dụng Spring Boot độc lập: `checkout-consumer` gọi API của `product-provider`. Hành trình học sử dụng Pact và Pact Broker để xây dựng, lưu trữ và xác minh hợp đồng theo hướng consumer-driven; sau đó dùng Spring Cloud Contract để hiểu cách mô tả hợp đồng ở phía provider, sinh kiểm thử và tạo stub cho consumer. Hai công cụ giải quyết cùng một nhóm vấn đề bằng những quy trình khác nhau. Khi hoàn thành, bạn có thể chọn cách tiếp cận phù hợp với quyền sở hữu API, kiến trúc và quy trình CI/CD của nhóm.

## Kết quả cần đạt

Sau bài học, bạn cần có khả năng:

- Giải thích vai trò của consumer, provider, interaction, contract, provider state, stub và contract broker.
- Đọc được một luồng HTTP giữa hai ứng dụng Java và xác định phần giao tiếp cần được bảo vệ bằng hợp đồng.
- Viết kiểm thử consumer tạo ra hợp đồng Pact từ một tương tác thực tế.
- Chạy xác minh hợp đồng ở provider, chuẩn bị dữ liệu theo từng provider state và báo kết quả về Pact Broker.
- Mô tả cách Spring Cloud Contract dùng một định nghĩa hợp đồng để sinh kiểm thử provider và stub cho consumer.
- Quản lý phiên bản hợp đồng, nhận diện thay đổi có nguy cơ phá vỡ tích hợp và đưa kết quả kiểm thử vào pipeline CI/CD.

## Kiến thức và công cụ cần chuẩn bị

Bạn không cần biết trước Pact hoặc Spring Cloud Contract. Tuy nhiên, cần có nền tảng Java và phát triển ứng dụng web để hiểu được ví dụ.

| Nền tảng | Cần biết trước | Vì sao cần |
|---|---|---|
| Java | Class, interface, constructor, exception, collection và kiểu dữ liệu | Đọc controller, client và mã kiểm thử |
| Spring Boot | Dependency injection, REST controller, cấu hình ứng dụng và test context | Hiểu cách provider chạy và consumer gọi API |
| HTTP và REST | Method, URL/path, status code, header, request và response | Đây là dữ liệu được mô tả trong hợp đồng |
| JSON | Object, array, string, number, boolean và null | Đọc body của API và điều kiện khớp dữ liệu |
| Kiểm thử Java | JUnit 5, assertion và test fixture | Viết consumer test và chạy provider verification |
| Build và quản lý mã nguồn | Maven hoặc Gradle, dependency, Git và nhánh mã nguồn | Tích hợp plugin, tạo phiên bản và chạy pipeline |

Bạn nên biết sơ lược về kiểm thử đơn vị và kiểm thử tích hợp. Mockito có thể hữu ích khi viết unit test, nhưng không thay thế contract test: contract test cần kiểm tra cách client tạo HTTP request và cách provider phản hồi qua ranh giới giao tiếp thực tế.

Môi trường thực hành gồm JDK tương thích với phiên bản Spring Boot của hai ứng dụng, IDE Java, Maven hoặc Gradle Wrapper và Git. Docker là tiện ích hữu ích nếu bạn muốn chạy Pact Broker cục bộ; trong môi trường nhóm, Broker thường được cung cấp như một dịch vụ dùng chung. Hãy dùng đúng phiên bản plugin và thư viện tương thích với Java, Spring Boot và Spring Cloud mà dự án đang chọn; không ghép các phiên bản ngẫu nhiên chỉ vì chúng là bản mới nhất.

## Hai ứng dụng dùng xuyên suốt bài học

Ta mô phỏng một luồng nghiệp vụ nhỏ. Khi xử lý đơn hàng, `checkout-consumer` cần lấy thông tin sản phẩm từ `product-provider`. Consumer là ứng dụng khởi tạo lời gọi; provider là ứng dụng cung cấp API được gọi.

```text
+-----------------------+       HTTP GET /products/42       +-----------------------+
| checkout-consumer     | ---------------------------------> | product-provider     |
|                       | <--------------------------------- |                       |
| ProductGateway        |       200 + JSON product           | ProductController     |
+-----------------------+                                     +-----------------------+
          |                                                               |
          +---------------- contract tests -------------------------------+
```

Provider cung cấp API:

```http
GET /products/42
Accept: application/json
```

Ví dụ response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "42",
  "name": "Keyboard",
  "available": true
}
```

Ở mức ứng dụng, controller của provider có thể có hình dạng như sau:

```java
@RestController
@RequestMapping("/products")
class ProductController {

    private final ProductService productService;

    ProductController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping("/{id}")
    ProductResponse findById(@PathVariable String id) {
        return productService.findById(id);
    }
}

record ProductResponse(String id, String name, boolean available) {}
```

Consumer không nên phụ thuộc trực tiếp vào controller hay repository của provider. Nó gọi API qua một client riêng, chẳng hạn `ProductGateway`:

```java
final class ProductGateway {
    private final RestClient client;

    ProductGateway(String baseUrl) {
        this.client = RestClient.builder()
                .baseUrl(baseUrl)
                .build();
    }

    Product findById(String id) {
        return client.get()
                .uri("/products/{id}", id)
                .retrieve()
                .body(Product.class);
    }
}

record Product(String id, String name, boolean available) {}
```

Đây là ví dụ dùng `RestClient` trong Spring Framework hiện đại. Nếu dự án của bạn dùng `WebClient`, `RestTemplate` hoặc một HTTP client khác, ý tưởng kiểm thử vẫn giữ nguyên: client phải gửi đúng method, path, header và dữ liệu mà hợp đồng yêu cầu, sau đó xử lý response theo định dạng đã thỏa thuận.

Trong ví dụ, consumer cần `id`, `name` và `available`. Contract test tập trung vào tương tác này. Nó không cần mô tả mọi endpoint của provider, mọi bảng dữ liệu nội bộ hay toàn bộ quy tắc nghiệp vụ của hai ứng dụng.

## Contract testing đứng ở đâu trong chiến lược kiểm thử?

Mỗi loại kiểm thử trả lời một câu hỏi khác nhau:

| Loại kiểm thử | Câu hỏi chính | Ví dụ trong hai ứng dụng |
|---|---|---|
| Unit test | Một đơn vị mã có xử lý đúng logic không? | `ProductGateway` chuyển đổi dữ liệu nội bộ như mong đợi khi được cung cấp response mẫu |
| Component/integration test | Một ứng dụng hoạt động đúng với các thành phần của chính nó không? | Provider gọi repository và trả response đúng |
| Contract test | Hai ứng dụng có thống nhất về tương tác tại ranh giới giao tiếp không? | Consumer gửi `GET /products/42`; provider trả status và JSON mà consumer cần |
| End-to-end test | Một luồng nghiệp vụ xuyên qua nhiều hệ thống có hoạt động không? | Đơn hàng được tạo và hiển thị thông tin sản phẩm trên môi trường tích hợp |

Contract test lấp khoảng trống giữa kiểm thử từng ứng dụng và kiểm thử toàn hệ thống. Nó thường chạy nhanh, có thể thực hiện trong pipeline của từng ứng dụng và giúp phát hiện sai khác API trước khi triển khai chung. Dù vậy, nó không chứng minh mọi luồng nghiệp vụ xuyên hệ thống đều hoạt động, cũng không thay thế kiểm thử bảo mật, hiệu năng hay end-to-end.

Một hợp đồng tốt mô tả những gì consumer thực sự phụ thuộc vào. Ví dụ, nếu consumer chỉ dùng `id` và `name`, đừng vô tình biến thứ tự field, một field nội bộ hoặc giá trị mẫu không liên quan thành điều kiện bắt buộc. Hợp đồng càng chặt ở những điểm consumer cần và càng linh hoạt ở những điểm không quan trọng thì càng hữu ích khi API phát triển.

## Hành trình thứ nhất: consumer-driven contract với Pact

Pact phù hợp khi muốn để consumer chỉ rõ những tương tác mà nó cần từ provider. Consumer tạo ra một file hợp đồng (thường là JSON) bằng cách khai báo request và response mong đợi. Provider sau đó xác minh rằng ứng dụng đang chạy có thể đáp ứng các tương tác đó.

### 1. Viết tương tác ở ứng dụng consumer

Trong `checkout-consumer`, ta kiểm thử `ProductGateway` với một mock HTTP server do Pact quản lý. Mock server cho phép chạy client thật của consumer mà không cần khởi động `product-provider`.

Ví dụ dưới đây minh họa cấu trúc kiểm thử Pact JVM với JUnit 5. Tên consumer và provider phải nhất quán giữa hai phía:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "ProductProvider")
class ProductGatewayPactTest {

    @Pact(consumer = "CheckoutConsumer")
    RequestResponsePact product42Exists(PactDslWithProvider builder) {
        return builder
                .given("product 42 exists")
                .uponReceiving("a request for product 42")
                .path("/products/42")
                .method("GET")
                .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body(new PactDslJsonBody()
                        .stringValue("id", "42")
                        .stringType("name")
                        .booleanType("available"))
                .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "product42Exists")
    void getsProductFromProviderMock(MockServer mockServer) {
        ProductGateway gateway = new ProductGateway(mockServer.getUrl());

        Product product = gateway.findById("42");

        assertEquals("42", product.id());
        assertEquals("Keyboard", product.name());
        assertTrue(product.available());
    }
}
```

Đây là khung minh họa; cần khai báo dependency Pact JVM consumer và cấu hình test theo phiên bản thư viện mà dự án sử dụng. `stringValue` cố định giá trị `id`, còn `stringType` và `booleanType` chỉ định kiểu dữ liệu cho các field mà consumer sử dụng. Hãy chọn matcher theo điều consumer thực sự cần: nếu consumer cần đúng một giá trị thì kiểm tra giá trị; nếu chỉ cần đúng kiểu hoặc định dạng thì dùng matcher tương ứng.

Khi test chạy, Pact khởi động mock server, thực thi client của consumer và so sánh request thực tế với interaction đã khai báo. Nếu client gửi sai path, method hoặc header quan trọng, hay không xử lý được response, test sẽ thất bại. Khi thành công, Pact ghi hợp đồng vào thư mục output được cấu hình trong dự án.

### 2. Xuất bản hợp đồng lên Pact Broker

Pact Broker là nơi lưu các hợp đồng đã xuất bản cùng kết quả xác minh của provider. Nó giúp các pipeline độc lập trao đổi thông tin tương thích mà không cần gọi trực tiếp sang pipeline của nhau.

Pipeline consumer thường thực hiện các bước sau:

1. Build và chạy unit test, consumer contract test.
2. Gắn phiên bản consumer ổn định vào lần build, thường dùng Git commit SHA hoặc một mã build bất biến.
3. Xuất bản file Pact lên Broker cùng tên consumer, phiên bản và thông tin nhánh hoặc tag phù hợp.
4. Thông báo cho pipeline provider hoặc để provider pipeline truy vấn các hợp đồng cần xác minh.

Không nên dùng một nhãn phiên bản luôn thay đổi như `latest` làm định danh duy nhất của bản consumer đã phát hành. Broker cần phân biệt được hợp đồng của từng phiên bản để biết phiên bản provider nào đã xác minh phiên bản consumer nào.

### 3. Xác minh hợp đồng ở ứng dụng provider

Trong `product-provider`, provider verification lấy hợp đồng từ Broker hoặc từ nguồn hợp đồng đã cấu hình, rồi phát lại từng interaction tới ứng dụng provider thật trong môi trường kiểm thử. Kết quả cho biết response thực tế có khớp với kỳ vọng consumer hay không.

Một provider state chuẩn bị dữ liệu để interaction có thể chạy lặp lại:

```java
@State("product 42 exists")
void product42Exists() {
    productRepository.deleteById("42");
    productRepository.save(
            new ProductEntity("42", "Keyboard", true));
}
```

Đây là ví dụ về ý tưởng của state handler; cách kết nối handler với Pact verification phụ thuộc cấu hình JUnit hoặc Maven/Gradle plugin của dự án. Tên state phải khớp chính xác với `given("product 42 exists")` ở consumer. Mỗi state nên tạo ra trạng thái tối thiểu cần thiết để kiểm tra interaction.

Khi xác minh, provider phải chạy bằng cấu hình kiểm thử và nhận request trên một cổng hoặc test target được cấu hình rõ ràng. Không trỏ verification vào môi trường production. Sau khi hoàn tất, pipeline provider xuất bản kết quả xác minh lên Broker cùng phiên bản provider đang được kiểm tra.

### 4. Đọc kết quả tương thích

Giả sử `CheckoutConsumer` phiên bản `c1` đã tạo hợp đồng. `ProductProvider` phiên bản `p1` xác minh thành công hợp đồng đó. Broker lưu mối quan hệ giữa hai phiên bản. Nếu provider thay đổi thành `p2`, pipeline có thể chạy verification lại để biết `p2` còn tương thích với `c1` hay không.

Trước khi triển khai, dùng lệnh kiểm tra tương thích của Pact Broker (thường là `can-i-deploy`) để hỏi liệu phiên bản consumer hoặc provider dự định triển khai đã có đủ kết quả xác minh với các phiên bản liên quan trong môi trường đích hay chưa. Chỉ nên cho phép triển khai khi truy vấn trả về trạng thái an toàn theo chính sách release của nhóm. Việc có một file Pact trên Broker chưa đồng nghĩa provider đã xác minh hợp đồng đó.

## Hành trình thứ hai: hợp đồng và stub với Spring Cloud Contract

Spring Cloud Contract (SCC) cung cấp một cách tiếp cận khác. Hợp đồng thường được lưu và quản lý cùng mã nguồn provider. Từ định nghĩa hợp đồng, plugin có thể sinh kiểm thử để xác minh provider và sinh stub để consumer dùng trong kiểm thử của mình.

### 1. Định nghĩa hợp đồng ở provider

Trong `product-provider`, đặt hợp đồng trong thư mục contracts theo cấu trúc mà plugin SCC của dự án cấu hình. Ví dụ Groovy DSL rút gọn:

```groovy
Contract.make {
    description "Return product 42"
    request {
        method GET()
        urlPath "/products/42"
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            id: "42",
            name: "Keyboard",
            available: true
        ])
    }
}
```

Hợp đồng nêu request mà client có thể gửi và response provider phải trả. Với dữ liệu biến đổi, DSL của SCC hỗ trợ matcher như regular expression và giá trị khác nhau cho phía consumer/provider. Chỉ thêm matcher khi có nhu cầu thực tế; một biểu thức quá rộng có thể cho phép response sai lọt qua, còn một giá trị cố định không cần thiết có thể khiến hợp đồng dễ vỡ khi dữ liệu thay đổi.

### 2. Sinh và chạy kiểm thử provider

Plugin Spring Cloud Contract đọc các contract, sinh test class và chạy chúng cùng test suite của provider. Dự án thường khai báo base test class để cung cấp cách khởi động ứng dụng hoặc cấu hình MockMvc/WebTestClient cho generated tests. Khi kiểm thử chạy, request được tạo theo contract và response của provider được so sánh với phần response đã mô tả.

Nếu provider đổi path, status code hoặc cấu trúc response khiến hợp đồng không còn đúng, generated test sẽ thất bại trong pipeline của provider. Nhờ vậy, thay đổi API được kiểm tra ngay tại nơi thực hiện thay đổi.

### 3. Sinh và phân phối stub

Từ cùng định nghĩa hợp đồng, SCC có thể đóng gói stub thành artifact để consumer sử dụng. Artifact thường được xuất bản lên Maven repository nội bộ cùng phiên bản của provider hoặc phiên bản contract đã được nhóm quy ước.

Ở `checkout-consumer`, Spring Cloud Contract Stub Runner có thể tải stub theo tọa độ Maven và khởi động HTTP stub server cho test. Cấu hình minh họa:

```java
@SpringBootTest
@AutoConfigureStubRunner(
        ids = "com.example:product-provider:+:stubs:8081",
        stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class ProductGatewayStubTest {
    // Cấu hình ProductGateway trỏ tới cổng stub do Stub Runner cấp.
    // Kiểm tra consumer gửi request và xử lý response như dự kiến.
}
```

Trong ví dụ, `com.example:product-provider` là tọa độ artifact minh họa; hãy thay bằng group và artifact thật của provider. `LOCAL` dùng stub đã có trong repository cục bộ. Khi pipeline cần tải artifact từ repository dùng chung, cấu hình chế độ remote và thông tin repository tương ứng. Không nên dựa vào một cổng cố định nếu test chạy song song; hãy lấy cổng thực tế do Stub Runner cấp và truyền vào cấu hình client.

Stub giúp consumer kiểm thử độc lập với tiến độ triển khai provider. Tuy nhiên, test chạy với stub chỉ chứng minh consumer tương tác đúng với ví dụ đã định nghĩa. Provider vẫn cần chạy generated contract tests để chứng minh implementation thật đáp ứng hợp đồng.

## Chọn Pact hay Spring Cloud Contract?

Hai công cụ có thể cùng xuất hiện trong một tổ chức, nhưng nên chọn công cụ theo mô hình sở hữu hợp đồng và hạ tầng hiện có.

| Tiêu chí | Pact và Pact Broker | Spring Cloud Contract |
|---|---|---|
| Nơi bắt đầu hợp đồng | Consumer mô tả các tương tác mà nó cần | Thường provider mô tả API và hành vi được cung cấp |
| Cách xác minh provider | Provider phát lại các Pact interaction | Plugin sinh test từ contract và chạy với provider |
| Stub cho consumer | Mock server Pact trong consumer test; có thể phân phối contract qua Broker | Plugin sinh stub artifact; Stub Runner tải và chạy stub |
| Quản lý tương thích | Broker lưu contract và verification result; hỗ trợ kiểm tra khả năng triển khai | Thường dựa trên phiên bản contract/stub artifact và quy tắc release của nhóm |
| Phù hợp khi | Nhiều consumer độc lập cần xác nhận tương thích với cùng provider | Nhóm Spring muốn quản lý contract, generated test và stub trong quy trình build Maven/Gradle |

Không có lựa chọn nào tự động bảo đảm mọi API đều tương thích. Hãy xét ai có quyền quyết định thay đổi API, consumer có được phép định nghĩa nhu cầu tương tác, nhóm có sẵn Broker hay Maven repository, và cách pipeline cần kiểm tra phiên bản trước triển khai. Tránh duy trì hai nguồn hợp đồng song song cho cùng một tương tác nếu nhóm chưa có quy tắc rõ ràng để đồng bộ chúng.

## Cô lập dữ liệu và tính lặp lại của kiểm thử

Provider verification cần dữ liệu có thể dự đoán. Nếu interaction yêu cầu sản phẩm `42` tồn tại, test phải tự tạo hoặc chuẩn bị sản phẩm đó. Không để kết quả phụ thuộc vào dữ liệu do một lần chạy trước để lại, một người vừa sửa bằng tay hoặc một dịch vụ ngoài đang thay đổi.

Các nguyên tắc quan trọng:

- **Chuẩn bị state rõ ràng:** mỗi provider state tạo đúng dữ liệu cần thiết cho interaction. Không dùng một state chung quá lớn cho nhiều trường hợp không liên quan.
- **Lặp lại an toàn:** chạy cùng state nhiều lần vẫn cho cùng kết quả. Có thể xóa dữ liệu định danh trước khi chèn lại hoặc dùng database/schema riêng cho test.
- **Cô lập giữa các test:** không để test song song ghi đè cùng một bản ghi. Dùng ID riêng, transaction, database test riêng hoặc cơ chế reset phù hợp.
- **Dọn dẹp có kiểm soát:** xóa dữ liệu tạm sau test khi cần; bảo đảm việc dọn dẹp không làm ảnh hưởng test khác.
- **Không phụ thuộc production:** dùng test profile, dữ liệu giả lập hoặc Testcontainers khi phù hợp. Không kết nối provider verification tới database hay dịch vụ production.
- **Kiểm soát thời gian và ngẫu nhiên:** tránh phụ thuộc đồng hồ thực, thứ tự test hoặc giá trị random không được cố định.

Với Pact, provider state là điểm nối trực tiếp giữa điều kiện `given` trong contract và fixture của provider. Với Spring Cloud Contract, generated test cũng cần một base class hoặc fixture setup bảo đảm provider có dữ liệu phù hợp. Dù dùng công cụ nào, nếu dữ liệu không được cô lập, test có thể lúc thành công lúc thất bại và làm mất niềm tin vào kết quả CI.

## Phiên bản hợp đồng và thay đổi phá vỡ tương thích

Contract testing chỉ phát huy tác dụng khi có thể xác định chính xác hợp đồng thuộc phiên bản consumer/provider nào. Mỗi lần build cần có định danh bất biến, chẳng hạn Git SHA. Branch và tag cung cấp ngữ cảnh để hệ thống biết hợp đồng thuộc dòng phát triển hoặc bản phát hành nào.

Một số thay đổi thường có nguy cơ phá vỡ tích hợp:

| Thay đổi ở provider | Rủi ro đối với consumer |
|---|---|
| Xóa field `name` | Consumer đang đọc `name` có thể lỗi hoặc hiển thị thiếu dữ liệu |
| Đổi `available` từ boolean sang string | Consumer có thể không deserialize được response |
| Đổi `GET /products/{id}` thành path khác | Request cũ nhận 404 hoặc không đến đúng handler |
| Đổi status thành 204 trong trường hợp consumer cần body | Consumer không còn nhận được dữ liệu sản phẩm |
| Làm một query parameter bắt buộc | Consumer chưa gửi parameter đó có thể nhận lỗi |
| Thay đổi ý nghĩa field nhưng giữ nguyên kiểu | Kiểm thử kiểu dữ liệu có thể vẫn qua dù hành vi nghiệp vụ đã khác |

Thêm một field tùy chọn thường ít rủi ro hơn xóa field hoặc đổi kiểu, nhưng còn phụ thuộc cách deserialize và chính sách xử lý field lạ của consumer. Contract test chỉ phát hiện điều đã được mô tả trong hợp đồng. Nếu hợp đồng không kiểm tra ý nghĩa nghiệp vụ của `available`, việc đổi ý nghĩa field có thể không bị phát hiện. Vì vậy, cần viết interaction đại diện cho các nhu cầu thực tế và bổ sung kiểm thử nghiệp vụ ở nơi phù hợp.

Với Pact Broker, lưu từng phiên bản contract và kết quả verification, sau đó dùng truy vấn tương thích trước triển khai. Với Spring Cloud Contract, phát hành stub artifact có phiên bản rõ ràng, giữ contract trong lịch sử Git và quy định cách consumer chọn phiên bản stub. Không ghi đè artifact cũ bằng nội dung mới nhưng vẫn giữ nguyên version.

## Đưa contract test vào CI/CD

Một quy trình thực tế thường có hai pipeline ứng dụng độc lập.

```mermaid
flowchart TD
    A[Thay đổi checkout-consumer] --> B[Build và unit tests]
    B --> C[Consumer contract tests]
    C --> D[Publish Pact với consumer version]
    D --> E[Broker lưu contract]
    F[Thay đổi product-provider] --> G[Build và provider tests]
    E --> H[Provider verification]
    G --> H
    H --> I[Publish verification result]
    I --> J[Kiểm tra can-i-deploy]
    J --> K{Tương thích?}
    K -->|Có| L[Cho phép deploy theo release policy]
    K -->|Không| M[Chặn deploy và xử lý contract]
```

Với Pact, pipeline consumer chạy test và publish Pact; pipeline provider lấy các hợp đồng cần xác minh, khởi động ứng dụng trong test environment, chạy provider verification rồi publish kết quả. Trước khi triển khai từng phiên bản, pipeline release kiểm tra khả năng tương thích với các phiên bản đang hoặc sắp chạy trong môi trường đích.

Với Spring Cloud Contract, pipeline provider chạy generated tests và đóng gói stub. Sau đó publish stub artifact lên repository. Pipeline consumer tải đúng phiên bản stub và chạy test client. Nhóm cần quy định rõ thời điểm cập nhật stub version, cách giữ artifact cũ và cách phối hợp khi contract thay đổi.

Để pipeline đáng tin cậy, hãy bảo đảm:

1. Contract test chạy tự động khi có thay đổi ở consumer hoặc provider liên quan.
2. Lỗi verification làm pipeline thất bại với thông tin interaction cụ thể.
3. Mỗi kết quả gắn với phiên bản build bất biến.
4. Secret, token Broker và thông tin repository được quản lý bằng secret store của CI, không ghi vào mã nguồn.
5. Kiểm tra tương thích được thực hiện trước bước triển khai, không chỉ sau khi đã deploy.
6. Có quy trình xử lý khi contract thay đổi có chủ đích: cập nhật consumer/provider, chạy lại verification và phát hành theo thứ tự an toàn.

## Lộ trình thực hành đề xuất

Hãy thực hiện theo từng chặng trên cùng cặp ứng dụng để thấy rõ hợp đồng bảo vệ ranh giới giữa hai codebase.

| Chặng | Việc thực hiện | Kết quả cần quan sát |
|---|---|---|
| 1. Khởi động hai ứng dụng | Chạy `product-provider`, gọi API bằng curl hoặc HTTP client; chạy `checkout-consumer` với base URL cấu hình | Hiểu request/response và đường đi của lời gọi |
| 2. Đọc client và provider | Tìm `ProductGateway`, controller, DTO và cấu hình URL | Xác định consumer thực sự phụ thuộc vào những field và status nào |
| 3. Viết Pact ở consumer | Tạo interaction `GET /products/42`, chạy test với mock server | Test consumer thành công và sinh Pact file |
| 4. Kết nối Broker | Publish Pact với consumer version và branch | Contract xuất hiện trên Broker với đúng định danh |
| 5. Verify ở provider | Tạo provider state, chạy verification với provider đang chạy | Thấy kết quả pass/fail theo từng interaction và được ghi về Broker |
| 6. Thử thay đổi API | Đổi path, xóa field hoặc đổi kiểu dữ liệu có trong contract rồi chạy lại verification | Nhận diện được thay đổi phá vỡ tương thích qua lỗi cụ thể |
| 7. Thực hành Spring Cloud Contract | Viết contract ở provider, sinh generated test và stub | Provider test xác minh implementation; stub được tạo từ cùng contract |
| 8. Tích hợp pipeline | Chạy consumer/provider pipeline và thêm bước kiểm tra tương thích trước deploy | Một thay đổi không tương thích bị phát hiện trước release |

Ở mỗi chặng, hãy đọc log test và xem request/response thực tế. Khi test thất bại, xác định sai khác nằm ở method, path, header, status, body hay dữ liệu state. Không sửa contract chỉ để làm test xanh nếu chưa xác nhận thay đổi đó phản ánh nhu cầu consumer và thỏa thuận API mới.

## Những lỗi thường gặp khi bắt đầu

- **Tên consumer/provider không thống nhất:** Pact không ghép đúng participant hoặc provider verification không tìm được contract mong muốn. Hãy thống nhất tên và kiểm tra cấu hình publish/fetch.
- **Provider state không khớp:** tên `given` trong contract khác tên state handler, hoặc handler không chuẩn bị đủ dữ liệu. Đối chiếu tên chính xác và log state setup.
- **Test phụ thuộc dữ liệu cũ:** test chạy riêng thì qua nhưng chạy cả suite lại lỗi. Làm cho fixture có thể lặp lại và cô lập dữ liệu giữa các lần chạy.
- **Client trỏ nhầm địa chỉ:** consumer test vô tình gọi provider đang chạy hoặc stub server sai cổng. Dùng base URL cấu hình riêng và kiểm tra endpoint được inject trong test.
- **Matcher quá chặt hoặc quá lỏng:** matcher quá chặt làm test vỡ vì chi tiết không quan trọng; matcher quá lỏng để lọt response sai. Liên kết từng matcher với cách consumer sử dụng dữ liệu.
- **Quên publish kết quả:** test local đã qua nhưng Broker không có verification tương ứng. Kiểm tra bước publish và version được gửi lên.
- **Dùng sai phiên bản stub:** consumer test vẫn chạy nhưng đang dùng artifact cũ. In ra tọa độ và version stub được tải trong log CI.
- **Chỉ kiểm thử stub mà bỏ qua provider:** consumer có thể hoạt động với stub nhưng implementation provider chưa chắc đúng. Luôn giữ bước provider verification hoặc generated provider test.

## Tiêu chí hoàn thành bài thực hành

Bạn đã nắm được hành trình học khi có thể giải thích và thực hiện được các việc sau:

- Chỉ ra đâu là consumer, đâu là provider trong cặp `checkout-consumer` và `product-provider`.
- Mô tả một HTTP interaction bằng method, path, status, header và body.
- Chạy consumer Pact test và tìm được file contract được sinh ra.
- Giải thích cách provider state chuẩn bị dữ liệu, rồi chạy provider verification thành công.
- Nêu được Pact Broker lưu contract và verification result để hỗ trợ kiểm tra tương thích trước triển khai.
- Viết một Spring Cloud Contract đơn giản, chạy generated provider test và dùng stub từ consumer test.
- Đưa ra ví dụ về thay đổi phá vỡ tương thích và chỉ ra pipeline nào sẽ phát hiện nó.

Khi đã hoàn thành các bước này, bạn có nền tảng để đi sâu vào cấu hình Pact JVM, chiến lược chọn contract theo branch/environment, DSL và plugin của Spring Cloud Contract, cũng như thiết kế pipeline phù hợp với vòng đời phát hành của hệ thống Java/Spring.
