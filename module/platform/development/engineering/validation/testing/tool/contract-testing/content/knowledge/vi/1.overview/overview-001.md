# Kiểm thử hợp đồng (contract testing) là gì?

Kiểm thử hợp đồng (*contract testing*) là cách kiểm tra xem hai hệ thống giao tiếp với nhau có tuân thủ cùng một thỏa thuận về cách gửi và nhận dữ liệu hay không. Bài kiểm thử tập trung vào ranh giới giữa các thành phần: một bên gửi yêu cầu với cấu trúc và ý nghĩa đã thống nhất, bên kia phản hồi theo định dạng và quy tắc mà bên gửi có thể xử lý.

Trong kiến trúc microservices, các dịch vụ thường được phát triển, kiểm thử và triển khai độc lập. Dịch vụ gọi API có thể vẫn chạy tốt trong kiểm thử đơn vị, trong khi dịch vụ cung cấp API cũng vượt qua kiểm thử riêng. Tuy vậy, hai dịch vụ vẫn có thể không tương thích khi kết nối: tên trường JSON bị đổi, kiểu dữ liệu thay đổi, mã trạng thái khác đi hoặc một tham số bắt buộc bị loại bỏ. Contract testing kiểm tra trực tiếp thỏa thuận tại điểm tích hợp để phát hiện những sai lệch này sớm hơn.

Trong phạm vi module này, contract testing được thực hành với Java và Spring, sử dụng Pact, Pact Broker và Spring Cloud Contract. Người học sẽ đi từ việc mô tả tương tác mà consumer cần, xác minh provider thực hiện đúng tương tác đó, đến việc quản lý hợp đồng, sinh stub và đưa kết quả kiểm thử vào CI/CD.

## 1. Bài toán mà contract testing giải quyết

Hãy xem xét hai dịch vụ:

- `order-service` là **consumer**: dịch vụ gọi API để lấy thông tin sản phẩm trước khi tạo đơn hàng.
- `inventory-service` là **provider**: dịch vụ cung cấp API tra cứu sản phẩm và số lượng tồn kho.

Consumer gọi `GET /api/products/SKU-42` và cần nhận được phản hồi như sau:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
```

Logic của `order-service` đọc trường `available` để quyết định có thể tiếp tục xử lý đơn hàng hay không. Sau một lần refactor, đội ngũ phát triển `inventory-service` đổi tên trường này thành `inStock`. Kiểm thử đơn vị của từng dịch vụ vẫn có thể thành công: provider kiểm tra được logic mới của chính nó, còn consumer kiểm tra được logic với dữ liệu giả có cấu trúc cũ. Khi triển khai hai phiên bản cùng nhau, consumer không tìm thấy `available` và có thể xử lý sai hoặc phát sinh lỗi.

Vấn đề nằm ở **sự không tương thích giữa hai bên**, chứ không nhất thiết nằm trong logic nội bộ của riêng bên nào. Contract testing tạo ra một bài kiểm tra có thể thực thi cho thỏa thuận ở ranh giới này. Nếu provider thay đổi theo cách làm hỏng tương tác mà consumer đang phụ thuộc, quá trình xác minh hợp đồng sẽ báo lỗi trước khi thay đổi được đưa lên môi trường triển khai.

## 2. Hợp đồng gồm những gì?

Một hợp đồng mô tả những tương tác mà hai bên đồng ý hỗ trợ. Với API HTTP, một tương tác thường bao gồm:

| Thành phần | Nội dung cần thỏa thuận | Ví dụ |
|---|---|---|
| Phương thức và đường dẫn | Consumer gọi endpoint nào | `GET /api/products/SKU-42` |
| Tham số và header | Dữ liệu gửi kèm, định dạng hoặc thông tin xác thực cần thiết | `Accept: application/json` |
| Mã trạng thái | Provider trả về trạng thái nào trong điều kiện đã nêu | `200 OK` |
| Header phản hồi | Metadata mà consumer cần đọc | `Content-Type: application/json` |
| Nội dung phản hồi | Trường dữ liệu, kiểu dữ liệu và giá trị có ý nghĩa | `sku`, `available`, `quantity` |
| Điều kiện trước tương tác | Trạng thái dữ liệu cần có để tương tác có thể được kiểm tra | Sản phẩm `SKU-42` tồn tại và còn hàng |

Hợp đồng không nhất thiết phải cố định mọi giá trị. Nó có thể yêu cầu một trường có kiểu số nguyên mà không yêu cầu giá trị lúc nào cũng bằng `5`. Ngược lại, nếu consumer cần kiểm tra một giá trị cụ thể, chẳng hạn `available` phải là `true` trong một tình huống, hợp đồng cần thể hiện chính xác điều kiện đó. Các bộ so khớp (*matchers*) giúp phân biệt giá trị ví dụ với quy tắc cần được bảo đảm.

Hợp đồng nên mô tả đúng những gì consumer thực sự sử dụng. Nếu consumer chỉ cần `sku` và `available`, việc ràng buộc thêm các trường không liên quan có thể khiến provider khó thay đổi mà không đem lại lợi ích tương xứng. Nhưng nếu hợp đồng bỏ qua một trường, kiểu dữ liệu hoặc trạng thái mà consumer phụ thuộc, bài kiểm thử có thể không phát hiện được thay đổi gây lỗi. Vì vậy, chất lượng hợp đồng phụ thuộc vào việc hiểu rõ nhu cầu tại ranh giới tích hợp.

### Consumer và provider

Hai vai trò được xác định theo hướng của tương tác:

- **Consumer** là thành phần khởi tạo lời gọi hoặc sử dụng giao diện của thành phần khác. Trong ví dụ, `order-service` là consumer của API tồn kho.
- **Provider** là thành phần cung cấp giao diện được gọi. Trong ví dụ, `inventory-service` là provider.

Một dịch vụ có thể vừa là consumer của dịch vụ khác, vừa là provider cho dịch vụ thứ ba. Vai trò không phải nhãn cố định của cả hệ thống; chúng phụ thuộc vào từng mối quan hệ tích hợp.

Với *consumer-driven contract*, consumer xác định những tương tác và dữ liệu mà nó cần. Provider sau đó xác minh rằng triển khai thực tế đáp ứng các yêu cầu đó. Cách tiếp cận này hữu ích khi có nhiều consumer độc lập cùng sử dụng một provider, bởi mỗi consumer có thể công bố nhu cầu của mình thay vì buộc provider phải đoán mọi trường hợp sử dụng.

Một hợp đồng cũng có thể được định nghĩa hoặc quản lý từ phía provider, theo hướng provider công bố những tương tác mà giao diện của mình hỗ trợ. Spring Cloud Contract thường được dùng theo mô hình provider duy trì các tệp hợp đồng, từ đó sinh kiểm thử cho provider và stub cho consumer. Dù hợp đồng được khởi tạo từ phía nào, hai bên vẫn cần thống nhất nội dung và xác minh khả năng tương thích.

## 3. Contract testing hoạt động như thế nào?

Một quy trình điển hình có các bước sau:

1. **Mô tả tương tác cần thiết.** Consumer xác định request, response và trạng thái dữ liệu liên quan. Hợp đồng ghi lại những điều consumer cần ở provider.
2. **Kiểm tra consumer với provider giả lập.** Consumer gửi request đến mock server hoặc stub được tạo từ hợp đồng. Bài kiểm thử xác nhận client gửi đúng request và xử lý response như mong đợi.
3. **Lưu và chia sẻ hợp đồng.** Hợp đồng được xuất bản hoặc lưu ở nơi mà pipeline của provider có thể truy cập. Thông tin phiên bản và nhánh giúp nhận diện chính xác hợp đồng thuộc bản dựng nào.
4. **Xác minh provider thật.** Provider chạy trong môi trường kiểm thử. Bộ xác minh phát lại từng tương tác trong hợp đồng và so sánh phản hồi thực tế với kỳ vọng.
5. **Đánh giá khả năng triển khai.** Kết quả xác minh được kết hợp với thông tin phiên bản đang triển khai để quyết định liệu một phiên bản mới có tương thích với các consumer/provider đang hoạt động hay không.

```mermaid
flowchart TD
    A[Consumer mô tả tương tác] --> B[Kiểm thử consumer với mock hoặc stub]
    B --> C[Publish hợp đồng và thông tin phiên bản]
    C --> D[Provider tải hợp đồng]
    D --> E[Chuẩn bị trạng thái dữ liệu]
    E --> F[Phát lại request trên provider thật]
    F --> G{Response có thỏa hợp đồng?}
    G -->|Có| H[Ghi nhận xác minh thành công]
    G -->|Không| I[Báo lỗi tương thích]
    H --> J[Kiểm tra can-i-deploy trong CI/CD]
    I --> K[Điều tra và điều chỉnh hợp đồng hoặc provider]
```

Điểm quan trọng là consumer test và provider verification trả lời hai câu hỏi khác nhau. Consumer test xác nhận mã consumer có thể tạo và xử lý tương tác theo hợp đồng. Provider verification xác nhận ứng dụng provider thực sự đáp ứng hợp đồng đó. Chỉ chạy consumer test với mock server chưa chứng minh provider thật tương thích; chỉ kiểm tra provider theo một ví dụ tự tạo cũng chưa chứng minh ví dụ đó phản ánh nhu cầu của consumer.

## 4. Ví dụ consumer-driven contract với Pact

Pact là framework contract testing phổ biến cho mô hình consumer-driven. Consumer định nghĩa các tương tác cần thiết và chạy kiểm thử với mock provider do Pact cung cấp. Kết quả là một tệp hợp đồng có thể được provider xác minh độc lập.

Ví dụ sau minh họa cách mô tả tương tác tra cứu sản phẩm bằng Pact JVM. Đây là phần định nghĩa hợp đồng; phần thân của bài kiểm thử sẽ gọi HTTP client thực tế của `order-service` đến mock server do Pact khởi tạo.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryContractTest {

    @Pact(consumer = "order-service")
    RequestResponsePact productAvailable(PactDslWithProvider builder) {
        return builder
            .given("product SKU-42 exists")
            .uponReceiving("a request for product SKU-42")
            .path("/api/products/SKU-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("sku", "SKU-42")
                .booleanType("available", true)
                .integerType("quantity", 5))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "productAvailable")
    void clientCanReadAvailableProduct(MockServer mockServer) {
        // Gọi HTTP client thực tế của order-service bằng mockServer.getUrl().
        // Kiểm tra kết quả mà logic đặt hàng cần sử dụng.
    }
}
```

Các tên annotation và API cụ thể có thể khác đôi chút giữa các phiên bản Pact JVM; cần dùng nhất quán dependency và tài liệu tương ứng với phiên bản dự án. Ý nghĩa của ví dụ là:

- `@Pact` gắn tương tác với consumer và provider.
- `given(...)` khai báo trạng thái provider cần có trước khi kiểm tra tương tác.
- `uponReceiving(...)` đặt tên cho tương tác để dễ đọc kết quả xác minh.
- `path(...)`, `method(...)`, `status(...)` và `headers(...)` mô tả request/response ở tầng HTTP.
- `PactDslJsonBody` mô tả cấu trúc JSON và các kiểu dữ liệu được mong đợi.
- `@PactTestFor` liên kết bài kiểm thử với tương tác và cung cấp địa chỉ mock server.

Trong ví dụ, `stringType`, `booleanType` và `integerType` minh họa các trường có kiểu tương ứng. Nếu logic consumer cần bảo đảm một giá trị cụ thể, chẳng hạn `available` luôn là `true` trong tương tác này, hãy dùng matcher giá trị chính xác phù hợp với phiên bản DSL đang dùng. Không nên chỉ kiểm tra kiểu dữ liệu khi điều consumer cần thực sự là một điều kiện về giá trị.

Sau khi consumer test thành công, Pact tạo hợp đồng thể hiện request và response đã được kiểm tra. Hợp đồng có thể được xuất bản lên Pact Broker để các pipeline khác truy xuất, xác minh và theo dõi quan hệ tương thích giữa các phiên bản.

### Provider xác minh hợp đồng Pact

Provider verification chạy các tương tác đã công bố trên ứng dụng provider thực tế. Với Pact JVM và JUnit 5, một lớp kiểm thử có thể khai báo provider, nguồn hợp đồng và các provider state handler. Ví dụ dưới đây thể hiện cấu trúc thường gặp; cấu hình broker, cổng ứng dụng và cách khởi động Spring Boot cần được điều chỉnh theo dự án.

```java
@Provider("inventory-service")
@PactBroker
class InventoryProviderVerificationTest {

    @State("product SKU-42 exists")
    void productExists() {
        // Tạo dữ liệu kiểm thử SKU-42 trong kho dữ liệu của môi trường test.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }
}
```

`@State` liên kết tên trạng thái trong hợp đồng với mã chuẩn bị dữ liệu của provider. Khi xác minh, Pact chuẩn bị trạng thái tương ứng rồi gửi request đến provider. Nếu provider trả về mã trạng thái, header hoặc body không khớp với hợp đồng, interaction đó thất bại. Trong dự án Spring, thường kết hợp kiểm thử này với cấu hình khởi chạy ứng dụng trên cổng ngẫu nhiên, nạp cấu hình broker từ môi trường và quản lý dữ liệu kiểm thử bằng repository hoặc fixture chuyên biệt.

## 5. Spring Cloud Contract và việc sinh stub

Spring Cloud Contract cung cấp một cách tiếp cận khác, tích hợp với hệ sinh thái Spring. Nhóm phát triển thường lưu các tệp hợp đồng trong repository của provider. Plugin Spring Cloud Contract có thể sinh kiểm thử xác minh phía provider từ các hợp đồng đó và sinh stub để consumer dùng trong kiểm thử.

Luồng sử dụng phổ biến gồm:

1. Nhóm provider viết hợp đồng mô tả request và response được hỗ trợ.
2. Trong quá trình build, plugin tạo các bài kiểm thử provider từ hợp đồng.
3. Các bài kiểm thử được chạy trên ứng dụng provider để xác nhận triển khai khớp với hợp đồng.
4. Plugin đóng gói stub từ hợp đồng đã định nghĩa.
5. Consumer dùng stub, thường thông qua Stub Runner, để kiểm tra tích hợp mà không cần khởi động toàn bộ provider thật.

Stub giúp consumer có thể phát triển và chạy kiểm thử ổn định khi provider chưa được triển khai hoặc không tiện chạy trong pipeline của consumer. Stub phản ánh hành vi được mô tả trong hợp đồng; nó không phải bản sao đầy đủ của provider và không xác minh các logic nội bộ, cơ sở dữ liệu hay hiệu năng của dịch vụ thật.

Pact và Spring Cloud Contract cùng giải quyết bài toán tương thích ở ranh giới dịch vụ nhưng có quy trình và cách quản lý hợp đồng khác nhau. Pact thường phù hợp khi consumer chủ động công bố các nhu cầu tích hợp, nhiều consumer cần chia sẻ hợp đồng và đội ngũ muốn dùng Broker để theo dõi phiên bản cùng khả năng triển khai. Spring Cloud Contract phù hợp với nhóm muốn quản lý contract DSL trong quy trình build của Spring, tự động sinh kiểm thử provider và stub từ các hợp đồng đó. Việc chọn công cụ nên dựa trên cấu trúc tổ chức, hệ sinh thái, ngôn ngữ của các dịch vụ và cách nhóm muốn sở hữu hợp đồng.

## 6. Quản lý trạng thái dữ liệu để kiểm thử đáng tin cậy

Một hợp đồng chỉ có thể được xác minh đúng khi provider ở trạng thái dữ liệu mà tương tác yêu cầu. Ví dụ, tương tác “sản phẩm `SKU-42` tồn tại” sẽ không có ý nghĩa nếu dữ liệu này lúc có lúc không trong cơ sở dữ liệu dùng chung.

Với Pact, `given(...)` trong hợp đồng mô tả provider state; provider verification ánh xạ trạng thái đó sang một hàm chuẩn bị dữ liệu. Với Spring Cloud Contract, hợp đồng và cấu hình base class/test setup có thể phối hợp để tạo trạng thái cần thiết cho kiểm thử được sinh ra. Dù dùng công cụ nào, dữ liệu nên được quản lý theo các nguyên tắc sau:

- **Tái lập được:** mỗi interaction có thể chạy lại với cùng điều kiện đầu vào và kết quả dự kiến.
- **Cô lập:** một bài kiểm thử không phụ thuộc vào dữ liệu do bài khác tạo hoặc để lại.
- **Có thể dọn dẹp:** dữ liệu thử nghiệm được xóa hoặc reset sau khi kiểm tra nếu môi trường yêu cầu.
- **An toàn khi chạy song song:** dùng mã định danh riêng hoặc namespace riêng để các lượt kiểm thử không ghi đè dữ liệu của nhau.
- **Rõ điều kiện:** tên provider state mô tả trạng thái nghiệp vụ cần có, còn phần chuẩn bị dữ liệu chịu trách nhiệm tạo trạng thái đó.

Không nên dùng một cơ sở dữ liệu chia sẻ với dữ liệu thay đổi tùy tiện rồi giả định mọi provider verification sẽ chạy theo một thứ tự cố định. Khi bài kiểm thử chạy song song hoặc được chạy lại sau lỗi CI, giả định này dễ tạo ra lỗi chập chờn (*flaky tests*). Có thể dùng database riêng cho test, Testcontainers, fixture có thể tái tạo hoặc API quản trị dành riêng cho môi trường kiểm thử, tùy kiến trúc ứng dụng.

## 7. Quản lý phiên bản hợp đồng và tích hợp CI/CD

Hợp đồng cần gắn với phiên bản consumer đã tạo ra nó. Nếu ghi đè hợp đồng cũ mà không giữ thông tin phiên bản, nhóm phát triển khó biết phiên bản provider nào đã được xác minh với phiên bản consumer nào. Với Pact Broker, nên công bố hợp đồng kèm version identifier ổn định, thường dựa trên commit SHA, cùng thông tin branch hoặc môi trường triển khai phù hợp. Không tái sử dụng cùng một định danh phiên bản cho hai bản dựng có nội dung khác nhau.

Broker lưu các hợp đồng và kết quả xác minh, qua đó hỗ trợ trả lời câu hỏi: phiên bản provider định triển khai có tương thích với những phiên bản consumer đang được sử dụng không? Lệnh kiểm tra khả năng triển khai như `can-i-deploy` sử dụng dữ liệu tương thích và trạng thái triển khai đã ghi nhận để hỗ trợ quyết định trong pipeline. Nó có ý nghĩa khác với việc chỉ hỏi một bài kiểm thử đơn lẻ có thành công hay không.

Một cách tổ chức pipeline thường gặp là:

| Pipeline | Công việc | Điều kiện cần đạt |
|---|---|---|
| Consumer CI | Chạy unit test và Pact consumer test; xuất bản hợp đồng gắn với phiên bản build | Consumer test thành công và hợp đồng được công bố |
| Provider CI | Lấy hợp đồng phù hợp từ Broker; khởi động provider; chuẩn bị provider state; chạy verification | Tất cả interaction áp dụng đều được xác minh |
| Trước khi triển khai | Kiểm tra khả năng tương thích với các phiên bản đang triển khai | Kết quả kiểm tra cho phép triển khai phiên bản dự kiến |
| Sau khi triển khai | Ghi nhận phiên bản đã triển khai vào môi trường tương ứng | Broker có trạng thái triển khai cập nhật để đánh giá các lần phát hành tiếp theo |

Nếu provider verification thất bại, pipeline nên dừng ở bước kiểm tra tương thích và hiển thị interaction gây lỗi. Nhóm có thể xác định nguyên nhân là thay đổi provider không tương thích, hợp đồng đã lỗi thời, dữ liệu provider state chuẩn bị sai hay cấu hình test không trỏ đến đúng ứng dụng. Nếu cần thay đổi hợp đồng, consumer và provider nên phối hợp để cập nhật, xác minh và phát hành theo thứ tự phù hợp.

Không nên coi việc một hợp đồng mới được xác minh thành công là bằng chứng rằng mọi phiên bản đang chạy đều tương thích. Một hệ thống có thể có nhiều consumer version và provider version cùng tồn tại trong quá trình triển khai dần. Việc gắn version, branch, môi trường và trạng thái triển khai cho đúng bản dựng giúp công cụ đánh giá được ma trận tương thích thực tế.

## 8. Contract testing không thay thế các loại kiểm thử khác

Contract testing có phạm vi rõ ràng: kiểm tra sự phù hợp của tương tác giữa các thành phần theo hợp đồng đã khai báo. Nó bổ sung cho các loại kiểm thử khác:

| Loại kiểm thử | Câu hỏi chính | Phạm vi điển hình |
|---|---|---|
| Unit test | Một hàm hoặc lớp xử lý logic đúng không? | Thành phần nhỏ, thường cô lập dependency |
| Component/integration test | Các thành phần trong một dịch vụ phối hợp đúng không? | Ứng dụng, database hoặc dependency được kiểm soát |
| Contract test | Consumer và provider có thống nhất về tương tác tại ranh giới không? | Request, response, trạng thái và hành vi được hợp đồng mô tả |
| End-to-end test | Một luồng nghiệp vụ xuyên qua hệ thống có hoạt động không? | Nhiều dịch vụ và hạ tầng được kết nối |
| Performance/security test | Hệ thống đáp ứng yêu cầu tải và bảo mật không? | Tải, độ trễ, quyền truy cập, lỗ hổng và các thuộc tính phi chức năng |

Một contract test thành công không chứng minh toàn bộ quy trình đặt hàng hoạt động đúng, database được thiết kế tốt, hệ thống đáp ứng tải cao hay API an toàn trước mọi kiểu tấn công. Nó cũng không thể bảo đảm hợp đồng đã mô tả đầy đủ mọi nhu cầu nghiệp vụ. Nếu hai bên cùng triển khai sai một giả định nhưng hợp đồng ghi nhận giả định đó, kiểm thử vẫn có thể thành công.

Vì vậy, nên kết hợp contract testing với unit test, component/integration test và một số end-to-end test đại diện cho các luồng nghiệp vụ quan trọng. Hợp đồng giúp giảm nhu cầu phải dựng toàn bộ hệ thống cho mọi lần kiểm tra tương thích, trong khi các loại kiểm thử còn lại xác minh những khía cạnh nằm ngoài phạm vi hợp đồng.

## 9. Khi nào nên dùng contract testing?

Contract testing đặc biệt hữu ích khi:

- Nhiều dịch vụ được phát triển và triển khai độc lập nhưng phụ thuộc vào API của nhau.
- Một provider có nhiều consumer và thay đổi giao diện có thể ảnh hưởng đến các nhóm khác.
- Các nhóm cần phát hiện sớm thay đổi phá vỡ tương thích trước khi tích hợp hoặc triển khai.
- Consumer cần chạy kiểm thử khi provider chưa sẵn sàng, khó khởi động hoặc không nên gọi qua mạng trong mỗi lần build.
- CI/CD cần một cơ chế có thể tự động xác minh tương thích giữa các phiên bản và kiểm soát điều kiện triển khai.

Với một ứng dụng đơn giản, các thành phần được phát hành cùng nhau và ít có ranh giới dịch vụ độc lập, chi phí duy trì hợp đồng có thể lớn hơn lợi ích. Khi đó, unit test và integration test có thể đã đủ. Trước khi bổ sung contract testing, hãy xác định mối quan hệ consumer/provider nào có rủi ro thay đổi giao diện và những tương tác nào thực sự quan trọng.

## 10. Những khái niệm cần nhớ

- **Contract:** mô tả có thể kiểm tra được về request, response và điều kiện của một tương tác giữa các thành phần.
- **Consumer:** bên sử dụng API hoặc giao diện của thành phần khác.
- **Provider:** bên cung cấp API hoặc giao diện được sử dụng.
- **Consumer-driven contract:** hợp đồng xuất phát từ nhu cầu tương tác của consumer và được provider xác minh.
- **Provider verification:** chạy các tương tác trong hợp đồng trên ứng dụng provider để xác nhận khả năng đáp ứng.
- **Provider state:** trạng thái dữ liệu hoặc nghiệp vụ cần chuẩn bị trước khi chạy một interaction.
- **Stub/mock provider:** thành phần giả lập hành vi theo hợp đồng để consumer kiểm thử độc lập.
- **Pact Broker:** nơi lưu trữ hợp đồng Pact, kết quả xác minh và thông tin phiên bản/triển khai để phối hợp giữa các pipeline.
- **Spring Cloud Contract:** công cụ trong hệ sinh thái Spring giúp định nghĩa hợp đồng, sinh kiểm thử provider và tạo stub cho consumer.
- **Compatibility check:** đánh giá một phiên bản có thể triển khai an toàn cùng các phiên bản đã được ghi nhận trong môi trường hay không.

Khi bắt đầu xây dựng contract test, hãy chọn một tương tác API quan trọng, ghi rõ consumer cần gì, tạo dữ liệu kiểm thử có thể tái lập và xác minh cả consumer lẫn provider. Sau đó mới mở rộng quản lý phiên bản, Broker hoặc stub vào pipeline. Cách làm này giúp hợp đồng phản ánh đúng nhu cầu tích hợp và trở thành một phần hữu ích của quy trình phát triển dịch vụ Java/Spring.
