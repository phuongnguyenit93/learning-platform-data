# Quy trình producer-driven và thống nhất yêu cầu với consumer

## 1. Producer-driven contract testing là gì?

Trong hệ thống Java/Spring, một API provider (producer) thường được nhiều ứng dụng consumer sử dụng. Nếu mỗi consumer tự mô tả một cách khác nhau về cùng một endpoint, nhóm có thể gặp nhiều bản stub không thống nhất, tài liệu lỗi thời và thay đổi API khó phối hợp. **Producer-driven contract testing** giải quyết vấn đề bằng cách để nhóm sở hữu API quản lý định nghĩa hợp đồng tại phía provider, sau đó dùng chính định nghĩa đó để sinh kiểm thử provider và stub cho consumer.

Với Spring Cloud Contract (SCC), hợp đồng thường nằm trong repository của ứng dụng cung cấp API. Từ các contract này, plugin có thể:

- Sinh kiểm thử tự động xác minh provider thật có đáp ứng request/response đã mô tả hay không.
- Sinh stub để consumer sử dụng trong kiểm thử độc lập.
- Đóng gói và phân phối stub artifact qua Maven repository hoặc cơ chế phân phối phù hợp.

Tuy nhiên, **producer-driven không có nghĩa provider tự quyết định API mà không hỏi consumer**. Provider sở hữu contract và quy trình phát hành, còn consumer phải tham gia xác định nhu cầu thực tế, phản hồi các field/operation cần thiết và xác nhận cách sử dụng. Một hợp đồng chỉ có giá trị khi hai phía hiểu và đồng ý về hành vi giao tiếp.

Trong bài học thuộc chương **Spring Cloud Contract**, ta dùng hai ứng dụng Spring Boot:

- `product-provider`: cung cấp API lấy thông tin sản phẩm.
- `checkout-consumer`: gọi API để kiểm tra sản phẩm trước khi tạo đơn hàng.

Ta sẽ đi từ yêu cầu của consumer, thỏa thuận API, lưu contract ở provider, sinh test/stub, xác minh provider và đưa thay đổi vào CI/CD. Mục tiêu là tạo ra một quy trình có quyền sở hữu rõ ràng nhưng vẫn duy trì sự phối hợp giữa producer và consumer.

## 2. Khi nào nên dùng cách tiếp cận producer-driven?

Producer-driven phù hợp khi:

- Một API được nhiều consumer dùng chung và nhóm provider chịu trách nhiệm thiết kế, versioning, vận hành API.
- Tổ chức muốn contract là một phần của code review và lịch sử Git của provider.
- Các nhóm Spring muốn dùng một định nghĩa để sinh provider test và stub cho consumer.
- Có Maven/Gradle repository hoặc cơ chế phân phối artifact nội bộ để consumer tải stub theo version.
- Nhóm muốn kiểm soát thay đổi API từ phía cung cấp, đồng thời có quy trình thu thập yêu cầu từ các consumer.

Ví dụ, `product-provider` phục vụ web checkout, mobile checkout và shipping service. Provider team có thể quản lý một bộ contract chung trong repository của provider, review từng thay đổi API, chạy generated tests và phát hành stub. Consumer teams tải đúng phiên bản stub để phát triển độc lập với lịch deploy provider.

| Câu hỏi | Trách nhiệm chính |
|---|---|
| API được cung cấp những endpoint nào? | Provider đề xuất và quản lý |
| Consumer cần field, status và lỗi nào? | Consumer nêu yêu cầu và ví dụ sử dụng |
| Hai phía đồng ý hành vi nào? | Provider và consumer cùng review/accept |
| Contract nằm ở đâu và ai quản lý thay đổi? | Provider sở hữu repository contract theo quy ước nhóm |
| Provider có thật sự đáp ứng contract? | Generated provider tests xác minh implementation |
| Consumer có dùng đúng contract? | Consumer tests dùng stub được sinh từ contract |

Producer-driven đặc biệt hữu ích khi API là sản phẩm dùng chung. Nếu một consumer có nhu cầu rất riêng, nhóm vẫn cần xác định nhu cầu đó có nên trở thành phần của API chung hay nên là endpoint/operation riêng. Không nên thêm field chỉ để làm một test cụ thể xanh mà không hiểu tác động tới các consumer khác.

## 3. Bắt đầu từ nhu cầu của consumer

Trước khi viết DSL, provider team cần thu thập một ví dụ giao tiếp có ý nghĩa. Giả sử checkout cần lấy thông tin sản phẩm có mã `sku-42`:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

Consumer `checkout-consumer` sử dụng:

```java
public record ProductDto(
        String id,
        String name,
        boolean available
) {}

public final class ProductGateway {
    private final RestClient client;

    public ProductGateway(RestClient client) {
        this.client = client;
    }

    public ProductDto findById(String id) {
        return client.get()
                .uri("/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

Đây là ví dụ rút gọn. Trong ứng dụng thực, client còn có base URL, timeout, authentication, tracing và xử lý lỗi. Khi thống nhất contract, hai nhóm cần trả lời:

1. Consumer có gửi đúng HTTP method, path, query và header nào?
2. Khi thành công, consumer thực sự cần field nào và kiểu dữ liệu gì?
3. Khi không tìm thấy sản phẩm, consumer cần status 404, body lỗi hay một response khác?
4. Có field nào là tùy chọn, có thể vắng mặt hoặc null?
5. Những giá trị nào là ví dụ minh họa, những giá trị nào phải khớp chính xác?
6. Provider có cần giữ tương thích với consumer versions cũ trong thời gian chuyển đổi không?

Consumer cần cung cấp ví dụ thực tế từ mã client và luồng nghiệp vụ. Provider không nên tự suy ra nhu cầu chỉ từ tên endpoint hoặc DTO nội bộ. Một field tồn tại trong entity không có nghĩa mọi consumer cần nó; một field consumer đang dùng cũng không nên bị xóa chỉ vì provider refactor database.

## 4. Thống nhất yêu cầu trước khi đưa contract vào repository

Một quy trình producer-driven tốt có bước trao đổi rõ ràng trước khi merge contract. Hai nhóm có thể dùng API review, pull request, design note hoặc buổi làm việc ngắn để chốt các nội dung sau:

| Chủ đề | Nội dung cần thống nhất | Ví dụ |
|---|---|---|
| Operation | Method và path | `GET /products/{id}` |
| Request | Path variable, query, header, body | `id` là mã sản phẩm; chấp nhận `application/json` |
| Success response | Status, content type, field và kiểu | 200, `id`/`name` là string, `available` là boolean |
| Error response | Status và cấu trúc lỗi | 404 khi không có sản phẩm |
| Optionality | Field bắt buộc, tùy chọn, null hay vắng mặt | `description` có thể không xuất hiện |
| Matching | So sánh chính xác hay theo kiểu/format | `id` cố định theo interaction; `name` là string |
| State/data | Điều kiện dữ liệu để test | Sản phẩm `sku-42` tồn tại |
| Evolution | Cách thêm/bỏ field, hỗ trợ consumer cũ | Thêm field tùy chọn trước, bỏ field cũ sau khi migration hoàn tất |

### Ví dụ về một quyết định cần consumer tham gia

Provider đề xuất response có:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true,
  "internalWarehouseCode": "WH-09"
}
```

Checkout chỉ cần `id`, `name` và `available`. Field `internalWarehouseCode` là chi tiết nội bộ không được consumer sử dụng. Nhóm có thể quyết định không đưa field này vào contract. Nhờ vậy contract tập trung vào điều consumer phụ thuộc, tránh vô tình biến một field nội bộ thành cam kết API lâu dài.

Ngược lại, nếu checkout cần hiển thị giá, consumer phải nêu yêu cầu về `unitPrice`, kiểu số, đơn vị tiền tệ và ý nghĩa làm tròn. Provider cần đánh giá API hiện có có thể đáp ứng không, field đó có được nhiều consumer cần không và việc thêm có ảnh hưởng response cũ không.

### Definition of Ready cho contract

Trước khi merge contract, hai phía nên xác nhận:

- Có ít nhất một request/response mẫu đại diện cho luồng thật.
- Consumer đã chỉ ra field và hành vi thực sự được sử dụng.
- Success và các lỗi quan trọng đã được mô tả.
- Tên field, kiểu JSON, nullability và matcher không mâu thuẫn.
- Provider state có thể được chuẩn bị trong test.
- Các consumer versions đang hoạt động đã được xem xét khi thay đổi có thể phá vỡ API.

Đây là quy ước nhóm có thể điều chỉnh, không phải một annotation bắt buộc của Spring Cloud Contract.

## 5. Đặt contract trong repository của provider

Với Spring Cloud Contract, contract thường được lưu dưới thư mục `src/test/resources/contracts` (cấu trúc chính xác tùy cấu hình plugin). Một contract Groovy DSL rút gọn cho endpoint thành công:

```groovy
Contract.make {
    description "Return an existing product"
    name "product_by_id"

    request {
        method GET()
        urlPath("/products/sku-42")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "sku-42",
            name: "Mechanical Keyboard",
            available: true
        )
    }
}
```

Contract này mô tả một interaction: request GET cho sản phẩm mẫu và response JSON với ba field. Tên contract `product_by_id` giúp người review nhận biết mục đích. Ví dụ dùng giá trị cố định để dễ hiểu; khi cần dữ liệu biến đổi, SCC hỗ trợ matcher và giá trị riêng cho phía consumer/provider thông qua DSL.

Một contract cho trường hợp không tìm thấy sản phẩm có thể được mô tả riêng:

```groovy
Contract.make {
    description "Return not found for an unknown product"
    name "product_not_found"

    request {
        method GET()
        urlPath("/products/missing")
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "PRODUCT_NOT_FOUND",
            message: "Product does not exist"
        )
    }
}
```

Hai contract tách riêng success và error giúp provider kiểm thử cả hai hành vi. Consumer cần xác nhận mình xử lý status/body lỗi như thế nào; nếu consumer không dùng message text, đừng tạo matcher quá chặt cho câu chữ có thể thay đổi.

### Vì sao contract nằm cùng repository provider?

Khi contract được quản lý cùng provider:

- Thay đổi API và thay đổi contract có thể được review trong cùng pull request.
- Provider team chịu trách nhiệm cập nhật generated tests và stub artifacts.
- Lịch sử Git cho biết khi nào một cam kết giao tiếp được thêm, thay đổi hoặc loại bỏ.
- Build provider có thể tạo ra một artifact stub gắn với đúng version provider/contract.

Điều này cũng đặt ra trách nhiệm: provider không được tự ý sửa contract để hợp thức hóa một thay đổi làm hỏng consumer. Consumer cần có cơ hội review contract trước khi thay đổi được chấp nhận, đặc biệt với field hoặc operation đang được sử dụng.

## 6. Matcher: thống nhất điều cần khớp và điều được phép thay đổi

Một contract quá chặt có thể khiến provider build fail vì thay đổi không quan trọng. Contract quá lỏng lại để lọt response sai.

Ví dụ, consumer cần biết `id` là chuỗi, không nhất thiết luôn là `sku-42` trong mọi request. SCC có thể dùng matcher để xác định kiểu hoặc format:

```groovy
Contract.make {
    request {
        method GET()
        urlPath(regex("/products/[a-zA-Z0-9-]+"))
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: $(consumer(regex('[a-zA-Z0-9-]+')),
                  producer('sku-42')),
            name: $(consumer(regex('.+')),
                    producer('Mechanical Keyboard')),
            available: true
        )
    }
}
```

Đoạn DSL minh họa việc cung cấp quy tắc cho phía consumer (ví dụ/regex) và giá trị mà provider test sử dụng. Cú pháp matcher cụ thể và các helper có thể khác theo phiên bản Spring Cloud Contract; kiểm tra tài liệu đúng version của plugin trước khi dùng. Không copy một matcher phức tạp vào contract mà chưa hiểu nó áp dụng cho phía nào.

| Kiểu ràng buộc | Khi nên dùng | Rủi ro nếu chọn sai |
|---|---|---|
| Giá trị chính xác | Consumer phụ thuộc một giá trị cụ thể trong interaction | Contract giòn nếu dữ liệu vốn biến đổi |
| Kiểu dữ liệu | Consumer chỉ cần string/number/boolean | Không phát hiện mọi thay đổi ý nghĩa của dữ liệu |
| Regex/format | ID, email hoặc timestamp phải theo định dạng | Regex quá rộng có thể chấp nhận dữ liệu sai |
| Field optional | Consumer chấp nhận field vắng mặt | Có thể bỏ sót field bắt buộc nếu định nghĩa không rõ |
| Array/object structure | Consumer phụ thuộc cấu trúc lồng nhau | Matcher quá nông có thể để lọt sai cấu trúc |

Hai nhóm nên review matcher bằng câu hỏi: **Nếu provider thay đổi giá trị này nhưng vẫn giữ đúng kiểu/ý nghĩa, consumer có bị ảnh hưởng không?** Nếu không, cân nhắc matcher linh hoạt. Nếu có, mô tả điều kiện cụ thể.

## 7. Sinh kiểm thử provider từ contract

Plugin Spring Cloud Contract đọc các contract và sinh test class. Generated test tạo request theo contract, gửi tới provider test target và so sánh response thực tế với điều đã mô tả.

Provider cần cung cấp base test class để generated tests biết cách khởi động/điều khiển ứng dụng. Ví dụ minh họa với Spring Boot và MockMvc:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {
    @Autowired
    protected MockMvc mockMvc;

    @BeforeEach
    void configureContractTest() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Plugin có thể được cấu hình để generated tests kế thừa base class phù hợp. Khi test chạy, provider cần chuẩn bị dữ liệu theo từng contract; cách chuẩn bị có thể thông qua fixture, repository test, SQL script hoặc cơ chế test setup mà nhóm lựa chọn. Đừng để contract test gọi dữ liệu production.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Provider contract DSL] --> B[Spring Cloud Contract plugin]
    B --> C[Generated provider tests]
    C --> D[Run against Spring controller]
    D --> E[Jackson and HTTP response]
    E --> F{Matches contract?}
    F -->|Yes| G[Provider build passes]
    F -->|No| H[Provider build fails]
```

Generated tests tạo bằng chứng rằng implementation provider đáp ứng contract. Nếu controller đổi status, field JSON hoặc header ngoài kỳ vọng, test thất bại. Việc provider unit test vẫn xanh không thể thay thế generated contract test vì unit test có thể chỉ kiểm tra service nội bộ.

## 8. Sinh stub để consumer phát triển độc lập

Từ cùng contract, Spring Cloud Contract có thể tạo stub mappings để consumer test sử dụng. Stub mô phỏng response theo contract, giúp `checkout-consumer` chạy test mà không phải khởi động `product-provider` thật.

Ví dụ cấu hình consumer với Stub Runner:

```java
@SpringBootTest
@AutoConfigureStubRunner(
        ids = "com.example:product-provider:+:stubs:8081",
        stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class ProductGatewayStubTest {
    // Cấu hình ProductGateway trỏ tới stub server.
    // Gọi client thật và kiểm tra DTO/logic consumer.
}
```

Tọa độ `com.example:product-provider` là ví dụ; thay bằng groupId/artifactId thật. `LOCAL` dùng artifact stub đã có trong Maven local repository. Trong CI, thường cần cấu hình chế độ remote và repository nội bộ để tải đúng artifact. Không nên dựa vào `+` hoặc một phiên bản động trong release pipeline; pin stub version để test có thể lặp lại và truy vết.

Stub server có thể được cấp cổng cố định trong ví dụ, nhưng nếu test chạy song song hoặc môi trường đã dùng cổng đó, hãy cấu hình cổng ngẫu nhiên và lấy URL/cổng do Stub Runner cung cấp. Consumer test cần gọi qua HTTP client thật để kiểm tra request mapping, DTO và cách xử lý response.

### Stub test chứng minh điều gì?

Stub test chứng minh consumer tương tác đúng với response được contract mô tả. Nó **không tự chứng minh** provider implementation thật đang trả response đó. Vì vậy hai bước cần song hành:

- Provider generated tests xác minh implementation của producer.
- Consumer stub tests xác minh client của consumer với contract chung.

Nếu bỏ provider test, stub có thể xanh trong khi controller thực tế đã đổi JSON. Nếu bỏ consumer test, provider có thể đáp ứng contract nhưng consumer lại deserialize sai DTO hoặc gọi sai endpoint.

## 9. Quy trình producer-driven và điểm phối hợp với consumer

Một quy trình đầy đủ có thể chia thành các giai đoạn:

```mermaid
sequenceDiagram
    participant C as Consumer team
    participant P as Provider team
    participant G as Git repository
    participant R as Maven repository
    C->>P: Gửi nhu cầu, ví dụ request/response và field cần
    P->>C: Đề xuất API contract
    C->>P: Review và xác nhận cách sử dụng
    P->>G: Commit contract cùng provider code
    P->>P: Sinh và chạy provider contract tests
    P->>R: Publish stub artifact có version
    C->>R: Tải đúng stub version
    C->>C: Chạy consumer tests với HTTP client thật
    C-->>P: Phản hồi sai khác/nhu cầu mới
```

Các bước cụ thể:

1. **Consumer đề xuất nhu cầu:** gửi ví dụ request/response, DTO và hành vi nghiệp vụ cần bảo vệ.
2. **Provider thiết kế contract:** xác định endpoint, status, header, body, optionality và matcher.
3. **Hai phía review:** kiểm tra API có đáp ứng consumer và có ảnh hưởng đến consumer khác không.
4. **Provider commit contract:** contract nằm trong repository của provider và được review như code.
5. **Provider build:** sinh test, chạy test với implementation thật; build fail nếu implementation không đáp ứng.
6. **Publish stub artifact:** gắn version bất biến và đưa lên repository để consumer sử dụng.
7. **Consumer test:** tải đúng stub version, gọi HTTP client thật và kiểm tra DTO/logic.
8. **Phản hồi và cập nhật:** nếu consumer cần thêm hành vi, hai phía thỏa thuận contract mới và phối hợp version/release.

Đây là vòng lặp phối hợp, không phải quy trình một chiều mà provider viết xong rồi buộc consumer chấp nhận. Consumer có thể từ chối contract nếu thiếu field, sai status hoặc không đáp ứng hành vi lỗi cần thiết.

## 10. Quản lý version của contract và stub

Vì contract được lưu cùng provider, version của stub artifact thường gắn với build/provider release theo quy ước nhóm. Consumer cần biết chính xác stub version mà test đã sử dụng.

Ví dụ:

| Provider build | Contract artifact | Consumer sử dụng | Ý nghĩa |
|---|---|---|---|
| `provider-1.4.0` | `product-provider:1.4.0:stubs` | checkout dùng 1.4.0 | Bản stub của contract được phát hành cùng provider build |
| `provider-1.4.1` | `product-provider:1.4.1:stubs` | checkout tiếp tục pin 1.4.0 | Consumer chưa đổi stub dependency |
| `provider-1.5.0` | `product-provider:1.5.0:stubs` | checkout nâng lên 1.5.0 sau review | Consumer chủ động tiếp nhận contract mới |

Đây là quy ước minh họa; tổ chức có thể version stub độc lập nếu có quy tắc rõ ràng để liên kết contract với provider. Điều quan trọng là không ghi đè artifact cũ bằng nội dung mới nhưng vẫn giữ nguyên version, vì consumer build cũ sẽ không còn tái lập được.

### Thay đổi tương thích và không tương thích

| Thay đổi provider đề xuất | Tác động tiềm năng | Cách phối hợp |
|---|---|---|
| Thêm field tùy chọn không ảnh hưởng consumer cũ | Thường tương thích nếu serializer/deserializer cho phép | Review optionality và test consumer |
| Xóa field consumer đang đọc | Breaking change | Giữ field trong giai đoạn migration hoặc phát hành API version mới |
| Đổi kiểu number thành string | Có thể làm deserialize lỗi | Thống nhất contract mới và thứ tự rollout |
| Đổi HTTP status 200 thành 204 khi consumer cần body | Consumer không còn dữ liệu | Thỏa thuận hành vi mới, cập nhật consumer/provider đồng bộ |
| Thêm query parameter bắt buộc | Consumer cũ có thể bị từ chối | Triển khai theo giai đoạn, ban đầu giữ optional/default |
| Đổi cấu trúc lỗi 404 | Consumer xử lý lỗi có thể hỏng | Có contract riêng cho lỗi và xác minh tất cả consumer liên quan |

Provider-driven không có nghĩa provider có thể tự nâng version major rồi xóa field đang được dùng. Hãy xác định consumer versions còn hoạt động, chuẩn bị migration và duy trì tương thích trong thời gian chuyển đổi.

## 11. Đưa producer-driven contract vào CI/CD

Provider pipeline thường:

1. Checkout commit và build ứng dụng.
2. Sinh provider tests từ contract DSL.
3. Chuẩn bị fixture/provider state cho từng contract.
4. Chạy generated tests với controller và HTTP message converter thực tế.
5. Đóng gói stub artifact.
6. Publish stub lên Maven repository nội bộ cùng version bất biến.

Consumer pipeline thường:

1. Chọn stub version được provider phát hành và đã được nhóm review.
2. Tải stub artifact từ repository.
3. Chạy consumer tests với HTTP client thật và stub server.
4. Kiểm tra request, response mapping và logic consumer.
5. Nâng stub dependency khi chấp nhận contract mới, sau đó phối hợp lịch deploy.

Pipeline tổng quát:

```mermaid
flowchart TD
    A[Consumer yêu cầu thay đổi] --> B[Provider và consumer review]
    B --> C[Commit contract ở provider]
    C --> D[Generate provider tests]
    D --> E[Provider implementation verification]
    E --> F{Pass?}
    F -->|No| G[Chặn build, sửa implementation/contract sau khi thống nhất]
    F -->|Yes| H[Package and publish stubs]
    H --> I[Consumer tải stub version]
    I --> J[Consumer tests với HTTP client thật]
    J --> K{Consumer chấp nhận?}
    K -->|No| L[Phản hồi và thống nhất lại]
    K -->|Yes| M[Phối hợp version và release]
```

Trong môi trường có nhiều consumer, provider cần biết những version đang deployed/released và kiểm tra khả năng tương thích trước khi triển khai. Stub artifact không thay thế release gate: một consumer test xanh với stub mới không chứng minh provider đang chạy ở production đã được cập nhật.

Nếu tổ chức kết hợp Pact Broker với Spring Cloud Contract, phải quy định rõ nguồn sự thật cho mỗi contract và cách liên kết kết quả. Không duy trì hai bản contract có thể thay đổi độc lập cho cùng một interaction nếu chưa có quy trình đồng bộ, vì chúng dễ tạo ra hai định nghĩa API khác nhau.

## 12. Các lỗi thường gặp trong producer-driven workflow

### Provider viết contract mà không hỏi consumer

**Triệu chứng:** generated provider test xanh nhưng consumer không dùng được field/status đã cung cấp.

**Nguyên nhân:** contract phản ánh thiết kế nội bộ của provider, không phản ánh nhu cầu thực tế.

**Cách xử lý:** yêu cầu consumer cung cấp request/response mẫu và review các field, status, error case trước khi merge.

### Contract quá chặt

**Triệu chứng:** provider build fail khi một giá trị dữ liệu thay đổi dù consumer không quan tâm giá trị cụ thể.

**Nguyên nhân:** dùng exact value thay cho type/regex matcher.

**Cách xử lý:** xác định consumer cần giá trị hay chỉ cần kiểu/format; chọn matcher tương ứng.

### Contract quá lỏng

**Triệu chứng:** generated test PASS dù provider trả kiểu dữ liệu hoặc cấu trúc mà consumer không xử lý được.

**Nguyên nhân:** matcher cho phép quá nhiều biến thể, không ràng buộc field bắt buộc.

**Cách xử lý:** bổ sung ràng buộc đúng vào field và interaction consumer thực sự phụ thuộc.

### Provider test xanh nhưng stub cũ vẫn được consumer tải

**Triệu chứng:** provider đã phát hành contract mới nhưng consumer pipeline tiếp tục dùng response cũ.

**Nguyên nhân:** consumer pin stub version cũ hoặc repository chưa publish artifact mới.

**Cách xử lý:** kiểm tra tọa độ/version được resolve trong log, publish artifact với version mới và nâng dependency sau khi review.

### Consumer test dùng stub nhưng không gọi client thật

**Triệu chứng:** stub mapping match nhưng production client gửi sai path/header hoặc deserialize DTO lỗi.

**Nguyên nhân:** test chỉ gọi stub trực tiếp hoặc dùng DTO/client riêng trong test.

**Cách xử lý:** gọi chính gateway/HTTP client production, cấu hình base URL tới Stub Runner và assertion trên DTO thật.

### Chỉ publish stub mà không chạy generated provider test

**Triệu chứng:** consumer test xanh nhưng API thật không giống stub.

**Nguyên nhân:** coi stub là bằng chứng provider đã đáp ứng contract.

**Cách xử lý:** giữ generated provider test là điều kiện bắt buộc trước publish stub artifact.

### Xóa field trước khi consumer cũ được nâng cấp

**Triệu chứng:** một số consumer versions lỗi sau rollout dù consumer mới đã dùng contract mới.

**Nguyên nhân:** provider chỉ kiểm tra consumer mới nhất hoặc không duy trì tương thích.

**Cách xử lý:** xác định các consumer versions còn được sử dụng, giữ field/API cũ trong giai đoạn migration và xác minh tất cả contract liên quan.

## 13. Bài thực hành tổng hợp

Thực hành với `product-provider` và `checkout-consumer`:

1. Cùng consumer xác định endpoint `GET /products/{id}`, success response và lỗi 404.
2. Viết hai contract Groovy DSL trong repository provider: product exists và product not found.
3. Cấu hình plugin Spring Cloud Contract để sinh test và trỏ tới base test class phù hợp.
4. Chuẩn bị provider fixture cho từng state; chạy generated tests qua Spring controller.
5. Đóng gói và publish stub artifact lên Maven local hoặc repository thử nghiệm.
6. Cấu hình Stub Runner ở consumer, pin đúng stub version và trỏ HTTP client production tới stub server.
7. Chạy consumer tests, kiểm tra DTO và error handling.
8. Đề xuất thêm field `unitPrice`; trao đổi với provider về kiểu dữ liệu, đơn vị tiền tệ và ảnh hưởng consumer cũ.
9. Cập nhật contract, chạy provider generated tests, phát hành stub version mới và nâng consumer dependency sau khi review.
10. Thử xóa field `name` khi consumer vẫn đang sử dụng; quan sát generated test/provider hoặc consumer test phát hiện vấn đề, rồi xây dựng thứ tự migration an toàn.

### Câu hỏi tự đánh giá

- Vì sao producer-driven không đồng nghĩa provider tự thiết kế API mà không cần consumer?
- Contract được lưu ở đâu và vì sao provider quản lý nó cùng source code?
- Generated provider test và consumer stub test chứng minh hai điều gì khác nhau?
- Khi nào nên dùng matcher theo kiểu/regex thay cho giá trị cố định?
- Vì sao consumer cần pin stub version thay vì luôn tải bản mới nhất?
- Trước khi xóa field, provider cần xác định consumer versions nào còn hoạt động?
- Nếu consumer test với stub xanh nhưng provider production chưa cập nhật, điều gì có thể xảy ra?

Bạn hoàn thành bài khi có thể mô tả một quy trình mà **consumer nêu nhu cầu, provider đề xuất và sở hữu contract, hai bên thống nhất nội dung, provider xác minh implementation, stub được phát hành có version và consumer kiểm tra bằng client thật**. Quy trình này giúp API dùng chung có chủ sở hữu rõ ràng, đồng thời bảo đảm thay đổi được đánh giá theo nhu cầu của những ứng dụng thực sự phụ thuộc vào nó.
