# Vì sao kiểm thử đã xanh vẫn cần kiểm tra trước triển khai?

## 1. Kiểm thử xanh trả lời câu hỏi nào?

Một pipeline Java/Spring có thể hiển thị toàn bộ unit test, integration test và contract test màu xanh, nhưng việc triển khai ngay vẫn có thể khiến một ứng dụng đang hoạt động mất khả năng gọi API. Nguyên nhân thường không nằm ở việc test chạy sai, mà ở **câu hỏi test đang trả lời**.

Ví dụ, consumer Pact test xanh chứng minh rằng **phiên bản consumer vừa kiểm thử** có thể gửi request đúng một interaction đã mô tả và đọc response do Pact mock server trả về. Provider verification xanh chứng minh rằng **phiên bản provider được kiểm thử** đáp ứng **những Pact interaction được chọn**. Cả hai kết quả đều gắn với đối tượng và thời điểm cụ thể.

Trong khi đó, câu hỏi trước triển khai là: **"Nếu đưa đúng phiên bản ứng dụng này vào môi trường production lúc này, nó có tương thích với các phiên bản ứng dụng liên quan đang chạy ở đó không?"** Muốn trả lời, phải biết cả phiên bản chuẩn bị triển khai và phiên bản đang triển khai, cùng bằng chứng provider verification tương ứng. Đây là vai trò của bước kiểm tra tương thích trước triển khai, thường gọi là `can-i-deploy` trong Pact Broker.

Xuyên suốt bài học thuộc chương **Triển khai tương thích**, ta dùng hai ứng dụng Spring Boot:

- `checkout-consumer`: gọi API để lấy sản phẩm và thực hiện đặt hàng.
- `product-provider`: cung cấp API sản phẩm, ví dụ `GET /products/{id}`.

Quy trình này nằm trong lộ trình tự động hóa contract testing với Pact, Pact Broker và Spring Cloud Contract: từ mô tả interaction ở consumer, xác minh provider, quản lý version, cho đến chặn các thay đổi có khả năng phá vỡ tích hợp trong CI/CD.

### Mục tiêu học tập

Sau bài này, bạn có thể giải thích vì sao các kiểm thử riêng lẻ xanh chưa đủ để cho phép triển khai; đọc ma trận tương thích theo phiên bản consumer/provider; phân biệt kết quả **PASS**, **FAIL**, **UNKNOWN**; sử dụng dữ liệu version và environment của Pact Broker; và thiết kế một release gate chạy trước khi deploy.

## 2. Ba câu hỏi khác nhau trong hành trình kiểm thử

| Hoạt động | Câu hỏi được trả lời | Điều chưa được chứng minh |
|---|---|---|
| Unit test / component test | Mã và các thành phần của ứng dụng có xử lý đúng các trường hợp đã kiểm thử không? | Ứng dụng khác đang chạy có đáp ứng API yêu cầu không? |
| Pact consumer test | Consumer gửi HTTP request và xử lý mock response theo interaction đã khai báo được không? | Provider production thực sự đáp ứng interaction đó không? |
| Pact provider verification | Phiên bản provider được kiểm thử đáp ứng các interaction Pact được chọn không? | Mọi phiên bản consumer/provider hiện diện ở môi trường đích đã được bao phủ chưa? |
| `can-i-deploy` | Có đủ bằng chứng tương thích cho **application version** định triển khai với những phiên bản liên quan ở môi trường đích không? | Toàn bộ luồng nghiệp vụ, dữ liệu, bảo mật và hiệu năng production đều đúng |
| Theo dõi sau deploy | Hệ thống mới triển khai thực sự hoạt động theo kỳ vọng trên môi trường đích không? | Không thay thế quyết định tương thích trước khi triển khai |

Mỗi lớp kiểm tra thêm một loại bằng chứng. Cụm từ "test xanh" thiếu thông tin nếu không nói rõ **test nào, chạy với phiên bản nào, Pact nào và môi trường nào**.

Một kết quả xanh **cũng không đảm bảo bao phủ đủ**: nếu không có Pact cho interaction mà consumer mới bắt đầu dùng, provider verification không thể xác minh interaction đó. Phạm vi test vẫn cần được thiết kế theo nhu cầu thật của consumer.

## 3. Tình huống: consumer mới xanh nhưng provider production còn cũ

Giả sử `checkout-consumer@c100` hiện chạy ở production và cần JSON:

```http
GET /products/sku-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Keyboard"
}
```

Gọi nội dung Pact này là **Contract A**. Provider `product-provider@p100` đang chạy ở production, đã verify Contract A thành công.

Nhóm phát triển checkout tạo `checkout-consumer@c200`. Chức năng mới cần giá bán và đơn vị tiền tệ:

```json
{
  "id": "sku-42",
  "name": "Keyboard",
  "unitPrice": 49.90,
  "currency": "USD"
}
```

Consumer Pact test mới khai báo hai field bắt buộc và tạo **Contract B**. Test **xanh** vì Pact mock server trả đúng dữ liệu theo B, và mã consumer đọc được dữ liệu đó. Nhưng `p100` trên production vẫn chỉ trả hai field cũ.

```text
Production hiện tại:
checkout-consumer@c100  -- Contract A --> product-provider@p100
                           verified PASS

Ứng dụng sắp deploy:
checkout-consumer@c200  -- Contract B --> Pact mock server
                           consumer test PASS

Rủi ro:
checkout-consumer@c200  -- Contract B --> product-provider@p100
                           provider chưa đáp ứng B
```

Nếu đưa c200 lên production ngay, client có thể nhận thiếu `unitPrice` và `currency`; chức năng mới không hoạt động. **Màu xanh của consumer Pact test chỉ xác nhận consumer hoạt động với mock phản ánh yêu cầu của nó**.

Ta cần kiểm tra c200 với **p100 thực sự đang chạy ở production**, thay vì suy ra từ việc c200 test thành công với mock.

## 4. Provider test xanh nhưng có thể đang kiểm tra sai tổ hợp

Giả sử provider team phát triển `p200`, bổ sung hai field `unitPrice` và `currency`. Provider verification chạy với Contract B thành công. Ta đã có:

```text
product-provider@p200 + Contract B = PASS
```

Điều này không chứng minh ngay rằng có thể triển khai c200 vào production, vì **production vẫn đang chạy p100**. Kết quả PASS cho p200 không phải bằng chứng cho p100.

Ngược lại, cũng chưa chắc được deploy p200 trước. Giả sử trong lúc sửa API, provider team vô tình đổi tên `name` thành `displayName`. P200 có thể PASS với Contract B được thiết kế thiếu ràng buộc cho `name` trong một trường hợp nhất định, nhưng không còn đáp ứng Contract A của c100 đang chạy. Vì thế, trước khi triển khai **provider p200**, phải xét các consumer versions còn hiện diện tại production.

Đây là điểm cốt lõi:

> Một kết quả PASS xác minh một quan hệ cụ thể giữa **nội dung hợp đồng** và **phiên bản provider**. Quyết định deploy cần xét **tất cả các quan hệ liên quan ở môi trường đích**.

Việc provider mới có version cao hơn không tạo ra bằng chứng rằng nó tương thích với consumer cũ. Semantic version hoặc nhãn "backward compatible" cũng không thay thế verification.

## 5. Ma trận phiên bản: đọc được màu xanh đúng chỗ

Giả sử dữ liệu đã được chạy và publish lên Pact Broker như bảng sau. Các kết quả chỉ là **ví dụ giả định để giải thích**, không phải kết quả từ một Broker đang hoạt động.

| Provider version | Contract A (c100) | Contract B (c200) | Nhận xét |
|---|---|---|---|
| `p100` | PASS | FAIL | Đáp ứng consumer cũ; không đáp ứng consumer mới |
| `p200` | FAIL | PASS | Đáp ứng consumer mới; làm hỏng một nhu cầu consumer cũ |
| `p210` | PASS | PASS | Đáp ứng cả hai nội dung hợp đồng |

Tùy môi trường đang chạy phiên bản nào, quyết định deploy khác nhau:

| Đề xuất | Production đang có | Bằng chứng liên quan | Có thể đưa qua gate? |
|---|---|---|---|
| Deploy consumer c200 | Provider p100 | p100/B = FAIL | **Không** |
| Deploy provider p200 | Consumer c100 | p200/A = FAIL | **Không** |
| Deploy provider p210 | Consumer c100 | p210/A = PASS | Có thể, nếu các quan hệ khác cũng đủ bằng chứng |
| Sau khi p210 đã deploy, deploy consumer c200 | Provider p210 | p210/B = PASS | Có thể, nếu dữ liệu environment và các quan hệ khác hợp lệ |

Từ đây có thể xây dựng **thứ tự triển khai tương thích**:

1. Phát hành provider p210 có thể đáp ứng cả Contract A và B.
2. Xác minh p210 với những Pact của các consumer đang chạy hoặc chuẩn bị chạy.
3. Kiểm tra khả năng triển khai p210 vào production, nơi c100 vẫn tồn tại.
4. Deploy p210; ghi nhận deployment tương ứng trong Pact Broker.
5. Kiểm tra c200 với provider đang được ghi nhận tại production, lúc này là p210.
6. Deploy c200 nếu gate trả về kết quả chấp nhận được; ghi nhận deployment của c200.

Đây là chiến lược **expand–migrate–contract** trong thay đổi API: provider hỗ trợ đồng thời giao tiếp cũ và mới; consumer chuyển sang cách dùng mới; chỉ bỏ hỗ trợ cũ khi không còn consumer nào phụ thuộc.

## 6. Pact Broker cần biết những dữ liệu nào?

Pact Broker không chỉ là nơi lưu JSON. Để tạo một release gate đáng tin cậy, Broker cần liên kết:

| Dữ liệu | Ví dụ | Mục đích |
|---|---|---|
| Consumer participant | `checkout-consumer` | Định danh ứng dụng gọi API |
| Consumer version | `c200` hoặc commit SHA thật | Phiên bản publish Contract B |
| Pact content | Contract B | Các request/response consumer cần |
| Provider participant | `product-provider` | Định danh ứng dụng cung cấp API |
| Provider version | `p210` hoặc commit SHA thật | Bản provider đã được verify |
| Verification result | p210/B = PASS | Bằng chứng tương thích |
| Branch metadata | `main`, `release/2.0` | Phục vụ lựa chọn hợp đồng cần xác minh |
| Environment/deployment | Production đang có p210 | Cho biết các version nào cần đối chiếu khi deploy |

Consumer version và provider version nên là **định danh bất biến** của build, ví dụ Git commit SHA hoặc build ID gắn với artifact. Tên branch như `main` luôn thay đổi theo commit và không được dùng làm version duy nhất.

Environment là một chiều thông tin độc lập: cùng `c200` có thể hợp lệ khi triển khai vào staging đang dùng p210 nhưng không hợp lệ khi triển khai vào production đang dùng p100.

Broker đưa ra quyết định dựa trên những thông tin đã được publish/ghi nhận. Nếu job verification xanh trong CI nhưng chưa publish result, hoặc deployment mới chưa được record, Broker có thể **chưa có bằng chứng cần thiết** để đánh giá chính xác tình trạng hiện tại.

## 7. Luồng end-to-end trong CI/CD

```mermaid
flowchart TD
    C[Consumer commit] --> CT[Build và Pact consumer tests]
    CT --> CP[Publish Pact cùng consumer version]
    CP --> BR[Pact Broker]
    P[Provider commit] --> PV[Build và provider verification]
    BR --> PV
    PV --> PR[Publish verification result cùng provider version]
    PR --> BR
    BR --> G[can-i-deploy với version và environment đích]
    G --> Q{Đủ bằng chứng tương thích?}
    Q -->|Có| DEP[Deploy đúng artifact đã kiểm tra]
    Q -->|Không hoặc chưa biết| STOP[Chặn và điều tra]
    DEP --> REC[Record deployment/release vào Broker]
    REC --> BR
```

Vòng đời consumer:

1. Build đúng commit, chạy unit/integration test và **consumer Pact tests** với HTTP client thật (ví dụ `RestClient`).
2. Sinh Pact file từ các interaction đã thực thi thành công.
3. Publish Pact lên Broker kèm **consumer version** và thông tin branch.
4. Trước khi deploy, hỏi khả năng tương thích với **environment đích**.
5. Nếu được phép theo release policy, deploy đúng build đó rồi record deployment.

Vòng đời provider:

1. Build đúng commit, khởi động provider trong môi trường test độc lập.
2. Lấy những Pact phù hợp bằng consumer version selectors: các consumer deployed/released còn liên quan và nhánh đang chuẩn bị phát hành.
3. Chạy provider verification bằng controller/serializer thực, chuẩn bị provider state cô lập và có thể lặp lại.
4. Publish kết quả với **provider version** đã chạy test.
5. Trước khi deploy, hỏi Broker xem version provider mới có đáp ứng những consumer versions ở môi trường đích hay không.
6. Deploy sau khi gate thành công, rồi record deployment.

Không gộp bước **publish Pact** với **publish provider verification result**: Pact file do consumer tạo mới là **yêu cầu**; result từ provider mới là **bằng chứng provider đã đáp ứng yêu cầu đó**.

## 8. Ví dụ Java/Spring: hai test xanh theo những nghĩa khác nhau

### 8.1. Consumer Pact test

`checkout-consumer` dùng một HTTP client:

```java
public record ProductDto(
        String id,
        String name,
        BigDecimal unitPrice,
        String currency
) {}

public final class ProductClient {
    private final RestClient http;

    public ProductClient(RestClient http) {
        this.http = http;
    }

    public ProductDto find(String id) {
        return http.get()
                .uri("/products/{id}", id)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

Consumer Pact interaction cho Contract B:

```java
@Pact(consumer = "checkout-consumer")
RequestResponsePact productWithPrice(PactDslWithProvider pact) {
    return pact
            .given("product sku-42 exists")
            .uponReceiving("get a product with price")
            .path("/products/sku-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                    .stringValue("id", "sku-42")
                    .stringType("name", "Keyboard")
                    .decimalType("unitPrice", 49.90)
                    .stringValue("currency", "USD"))
            .toPact();
}
```

Phương thức trên minh họa phần khai báo interaction trong Pact JVM; một consumer test hoàn chỉnh còn cần Pact JUnit extension, mock server và assertion cho `ProductDto`. Chạy test với **cùng client, DTO và Jackson configuration của ứng dụng** để tránh việc mock test xanh nhưng bản production không deserialize được JSON.

Ngay cả khi Pact consumer test hoàn chỉnh PASS, nó chỉ nói client giao tiếp đúng với mock response của Contract B. Nó không gửi request vào p100 đang chạy ở production. Do đó c200 cần thêm **kết quả provider verification của B với p100** trước khi được phép kết luận tương thích với production lúc này.

### 8.2. Provider verification

`product-provider` có thể verify Pact bằng Spring Boot và JUnit 5:

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderVerificationTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists")
    void prepareProduct() {
        // Tạo fixture sku-42 trong database test riêng.
        // Dữ liệu phải ổn định và có thể tạo lại mỗi lần chạy.
    }
}
```

Đây là khung minh họa; cấu hình phiên bản Pact JVM, dependency, đường dẫn Broker, credential, consumer version selectors, provider version và chế độ publish verification phải được khai báo phù hợp với dự án. Chỉ gắn `@PactBroker` chưa đủ để bảo đảm đã fetch các Pact đúng phiên bản hay publish kết quả thành công.

Provider verification cần đi qua HTTP endpoint của bản provider được kiểm tra. Không tự dựng response JSON trong handler để "đánh lừa" Pact; làm vậy bỏ qua mapping, serialization và logic thực tế của provider.

### 8.3. Vì sao phải cô lập dữ liệu?

Provider state `product sku-42 exists` có thể tạo đúng sản phẩm trong database test trước mỗi interaction. Nếu dữ liệu phụ thuộc bản ghi ngẫu nhiên tồn tại từ hôm trước hoặc một service production đang thay đổi, kết quả verification có thể không ổn định. Một kết quả PASS chỉ có giá trị làm bằng chứng cho release khi test có thể lặp lại và tương ứng với artifact được kiểm tra.

Các nguyên tắc thực hành:

- Mỗi provider state tạo đúng dữ liệu tối thiểu, dùng ID riêng hoặc cơ chế reset an toàn.
- Sử dụng profile và database test, không gọi database production để chuẩn bị fixture.
- Đảm bảo request kiểm tra đi qua controller và Jackson serialization thật.
- Khi test chạy song song, tránh chia sẻ fixture có thể bị thay đổi bởi interaction khác.
- Publish kết quả **chỉ với provider version đã thực sự chạy test**; không dùng thông tin version "latest" thay cho mã build bất biến.

## 9. Thực hiện gate bằng Pact Broker CLI

Ví dụ dùng Pact Broker CLI đã được cài và xác thực với Broker. Các lệnh minh họa dưới đây viết theo shell POSIX; trong PowerShell cần dùng cách khai báo biến và nối dòng phù hợp.

### Kiểm tra consumer trước khi deploy

```bash
# CONSUMER_VERSION lấy từ commit/build đang chuẩn bị deploy.
pact-broker can-i-deploy \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --to-environment "production"
```

Câu hỏi: **consumer version này có tương thích với những provider versions được ghi nhận tại production hay không?** Không truyền `main` thay cho version của artifact.

### Kiểm tra provider trước khi deploy

```bash
# PROVIDER_VERSION lấy từ chính artifact provider được kiểm thử.
pact-broker can-i-deploy \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --to-environment "production"
```

Câu hỏi: **provider version này có tương thích với những consumer versions còn đang hoạt động tại production hay không?** Có PASS với consumer chuẩn bị release chưa đủ nếu vẫn còn consumer cũ cần hỗ trợ.

### Ghi nhận deployment sau khi deploy thành công

```bash
# Chỉ chạy sau khi xác nhận đã deploy đúng consumer artifact.
pact-broker record-deployment \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --environment "production"
```

Provider cũng dùng `record-deployment` với tên participant/version của mình sau khi đã triển khai. Việc cập nhật trạng thái triển khai giúp Broker biết phiên bản nào đang chạy khi một ứng dụng khác hỏi `can-i-deploy`.

Các lệnh trên cần URL và credential Broker qua cơ chế mà CLI/CI đang dùng. Trong pipeline, cung cấp token hoặc password bằng secret store, không commit vào mã nguồn hay in ra log. Cú pháp option cụ thể và các tính năng môi trường phụ thuộc phiên bản Pact Broker CLI. Với hệ thống dùng tag-based workflow cũ, cần phân biệt tag với environment/deployment recording của workflow hiện đại.

**Chạy `can-i-deploy` trước thao tác triển khai** và sử dụng exit code của lệnh để điều khiển pipeline: chỉ tiếp tục khi trả về kết quả được chính sách release chấp nhận. Không đặt `|| true` hoặc nuốt lỗi nhằm ép gate xanh.

## 10. PASS, FAIL và UNKNOWN khác nhau thế nào?

| Trạng thái logic | Ý nghĩa trong bài học | Quyết định mặc định của release gate |
|---|---|---|
| **PASS / compatible** | Có đủ kết quả xác minh phù hợp với các phiên bản liên quan và không có xung đột được xác định | Có thể tiếp tục theo chính sách release |
| **FAIL / incompatible** | Có kết quả verification không tương thích với phiên bản cần hỗ trợ | Chặn triển khai, sửa và verify lại |
| **UNKNOWN / thiếu bằng chứng** | Thiếu Pact, kết quả verification, liên kết version hoặc dữ liệu môi trường cần thiết để kết luận | Chặn hoặc chờ hoàn thiện dữ liệu, không tự suy ra PASS |

Không phải mọi trường hợp thiếu dữ liệu đều được công cụ phân loại bằng đúng từ "UNKNOWN"; đây là ba trạng thái logic để người học hiểu hành động cần làm. Hãy đọc output và exit code thực tế của CLI.

Ví dụ `c200` có Contract B và p210 đã verify B PASS trên laptop nhưng **chưa publish result**. Broker không biết về PASS đó. Nếu production đang chạy p210, có thể vẫn chưa đủ bằng chứng để `can-i-deploy` kết luận an toàn. Cách xử lý là publish đúng result/version, không sửa rule của gate.

Tương tự, nếu chưa ghi nhận provider đang deployed ở production, Broker có thể chưa biết phải đối chiếu c200 với ai. Khi đó cần kiểm tra dữ liệu environment/deployment chứ không đoán dựa vào tên branch.

### Pending Pact không phải là PASS

Trong một số chiến lược Pact Broker, **pending** và **WIP pacts** giúp provider pipeline nhận và thử xác minh Pact mới mà không nhất thiết khiến build fail ngay khi một hợp đồng mới chưa được provider hỗ trợ. Mục đích là phối hợp giữa các nhóm mà không làm tắc toàn bộ quá trình phát triển.

Tuy nhiên:

- Kết quả interaction thất bại vẫn là thất bại về mặt tương thích.
- Việc pipeline provider được phép "xanh" theo chính sách pending **không biến verification FAIL thành PASS**.
- Release gate vẫn phải kiểm tra phiên bản/environment cụ thể và chỉ cho phép triển khai khi có bằng chứng hợp lệ.

Đây là một ví dụ điển hình của việc **"pipeline xanh" không đồng nghĩa "deploy an toàn"**.

## 11. Test xanh nhưng release gate chặn: điều tra theo trình tự

Giả sử consumer build c200 có toàn bộ test xanh, nhưng `can-i-deploy` từ chối. Hãy kiểm tra theo thứ tự:

1. **Đúng phiên bản được hỏi chưa?** So sánh version trong câu lệnh gate với commit/image digest của artifact thực sự chuẩn bị deploy.
2. **Consumer Pact đã publish chưa?** Pact file có tồn tại, tên consumer/provider có thống nhất, version và branch có được gửi đúng?
3. **Provider đã verify nội dung Pact đó chưa?** Đã chạy với build provider phù hợp, kết quả là PASS hay FAIL, và đã publish result chưa?
4. **Broker biết các deployment hiện tại chưa?** Production đang có p100 hay p210? Có record deployment sau mỗi lần deploy thật không?
5. **Có consumer cũ vẫn tồn tại không?** Nếu đang deploy provider, những Pact của consumer deployed/released nào còn cần được hỗ trợ?
6. **Test có pending hoặc thiếu dữ liệu không?** Kiểm tra trạng thái verification thật và lý do gate từ chối, thay vì chỉ nhìn màu xanh của job tổng.
7. **Có race khi deploy không?** Người khác vừa triển khai phiên bản mới làm thay đổi tập application versions tại production?

Sau đó mới quyết định sửa implementation, thêm provider verification, điều chỉnh việc publish/record dữ liệu hay phối hợp thứ tự release. Không chọn cách tắt gate như biện pháp khắc phục mặc định.

## 12. Những tình huống cần đặc biệt chú ý khi phát hành

### 12.1. Consumer mới chỉ tương thích với provider chưa deploy

Consumer c200 PASS Pact test; provider p210 PASS Contract B nhưng production đang chạy p100. Phải đưa p210 lên production hợp lệ và ghi nhận kết quả trước khi cho c200 triển khai.

### 12.2. Provider mới phá vỡ consumer cũ

Provider p200 PASS với Contract B nhưng FAIL với A. Production vẫn có consumer c100 dùng A. Chặn p200 hoặc sửa nó để hỗ trợ A; không suy rằng consumer c200 sắp release thì c100 sẽ biến mất ngay.

### 12.3. Provider version đổi, Pact content không đổi

P100 đã verify A PASS, nhưng p101 là build mới, có thể thay serializer, security filter hoặc route. Kết quả p100/A **không đủ để khẳng định p101/A**. Provider mới cần có bằng chứng xác minh với các Pact thích hợp.

### 12.4. Consumer version đổi nhưng Pact content không đổi

Consumer c101 và c102 đều publish nội dung A. Broker có thể tái sử dụng bằng chứng verification của **cùng nội dung A đối với cùng provider version**, khi dữ liệu version/participant đầy đủ. Tuy nhiên c102 vẫn phải chạy consumer tests, và `can-i-deploy` vẫn phải hỏi cho đúng version c102 và môi trường đích.

### 12.5. Nhiều provider hoặc consumer cùng hiện diện

Một consumer có thể gọi hai providers; một provider có thể phục vụ nhiều consumer versions. Release gate phải xét đầy đủ các quan hệ được cấu hình và dữ liệu deployment liên quan. Một kết quả PASS cho duy nhất `product-provider` không tự chứng minh consumer tương thích với những providers khác.

### 12.6. Canary hoặc rolling deployment

Trong quá trình phát hành cuốn chiếu, production có thể đồng thời có p100 và p210. Consumer c200 chỉ tương thích với p210 thì vẫn có nguy cơ gửi request đến p100. Cần duy trì hỗ trợ song song hoặc điều phối routing/deployment theo kiến trúc thực tế; cập nhật Broker đúng với các version đang triển khai thay vì giả định đã chuyển toàn bộ traffic trong một bước.

### 12.7. Có thay đổi giữa lúc kiểm tra và lúc deploy

Một gate PASS lúc 10:00 không có nghĩa không điều kiện ở 10:30 nếu trong khoảng đó một nhóm khác đã thay phiên bản liên quan ở production. Với pipeline nhiều nhánh song song, nên chạy gate **sát thời điểm triển khai**, giữ thông tin môi trường cập nhật và có cơ chế kiểm soát thứ tự release phù hợp.

## 13. Giới hạn: can-i-deploy không thay thế toàn bộ kiểm thử production

`can-i-deploy` tập trung vào tính tương thích của các quan hệ đã được Pact mô tả và có bằng chứng xác minh. Nó không kiểm tra mọi nội dung của môi trường production:

- Không bảo đảm schema dữ liệu và migration được áp dụng đúng.
- Không chứng minh dịch vụ đủ hiệu năng hay capacity dưới lưu lượng thực.
- Không thay thế kiểm thử authentication/authorization, TLS hoặc chính sách bảo mật.
- Không kiểm tra tất cả chuỗi nghiệp vụ xuyên nhiều hệ thống nếu interaction chưa được đưa vào Pact.
- Không bảo đảm feature flag, cấu hình runtime hoặc secrets ở môi trường đích đúng.
- Không phát hiện một lỗi nghiệp vụ mà consumer/provider Pact không biểu diễn.

Vì vậy release policy vẫn cần smoke test, quan sát metrics/logs, rollback/canary strategy và các kiểm thử hệ thống thích hợp. Gate contract giúp phát hiện **một lớp rủi ro quan trọng** là phiên bản dịch vụ không đáp ứng nhu cầu giao tiếp của bên phụ thuộc.

## 14. Spring Cloud Contract: cùng bài toán phát hành, cơ chế khác

Spring Cloud Contract thường lưu contract ở provider, sinh kiểm thử provider và stub để consumer chạy độc lập. Ví dụ `product-provider` có generated tests PASS và publish stub artifact cho c200. Điều đó có thể chứng minh provider build đã đáp ứng các contract được khai báo và consumer xử lý stub phù hợp.

Tuy nhiên, nếu consumer production đang chạy một phiên bản khác, stub mà consumer mới tải về chưa chắc phản ánh provider hiện đang được triển khai. **Generated tests xanh và consumer stub tests xanh vẫn chưa tự trả lời bản provider/consumer nào đang ở môi trường đích.**

| Cách tiếp cận | Bằng chứng được tạo | Phần phải quản lý để quyết định deploy |
|---|---|---|
| Pact + Pact Broker | Pact từ consumer, verification result từ provider; Broker giữ quan hệ version và môi trường | Ghi nhận versions/deployments, gọi `can-i-deploy` với môi trường đích |
| Spring Cloud Contract | Generated provider tests và stub artifacts từ contract | Quản lý version contract/stub, build artifacts, consumer đang sử dụng và quy tắc tương thích khi release |

Spring Cloud Contract **không tự động tạo ma trận Pact Broker** chỉ vì một stub test đã chạy. Nếu nhóm không sử dụng Pact Broker, cần cơ chế tương đương trong quy trình release để kiểm soát thứ tự deploy và các phiên bản còn được hỗ trợ. Tránh xem một kết quả test độc lập là bằng chứng cho môi trường production chưa được xác định.

## 15. Một bài tập tình huống với quyết định phát hành

Giả sử lịch sử tại một thời điểm:

```text
Production:
  checkout-consumer c100  -> Contract A
  product-provider p100   -> verified A PASS

Build mới:
  checkout-consumer c200  -> Contract B, consumer Pact test PASS
  product-provider p200  -> verified B PASS, A FAIL
  product-provider p210  -> verified A PASS, B PASS
```

Hãy trả lời trước khi xem gợi ý:

1. Có nên deploy c200 ngay khi chỉ có p100 ở production không?
2. Có nên deploy p200 để chuẩn bị cho c200 không?
3. P210 có thể deploy trước c200 không, với giả định không còn dependency nào khác?
4. Sau khi p210 triển khai và record-deployment, phải hỏi `can-i-deploy` cho version nào trước khi deploy checkout mới?
5. Nếu Pact B đã publish nhưng verification p210/B PASS mới chỉ có trên máy cá nhân, Broker cần thêm gì?
6. Nếu checkout c200 đã deploy, c100 còn hoạt động trên một replica cũ thì p210 cần đáp ứng những Pact nào?

**Gợi ý giải:**

1. **Không**, vì p100/B không tương thích.
2. **Không**, vì p200/A không tương thích với c100 đang chạy.
3. **Có thể**, vì p210/A PASS theo dữ liệu giả định; vẫn cần gate cho tất cả consumer đang hiện diện và các quan hệ khác.
4. Hỏi cho `checkout-consumer@c200` với `production`, là môi trường đã được cập nhật có provider p210.
5. Phải publish result chính xác từ p210 với Pact B và version/branch phù hợp lên Broker.
6. P210 phải đáp ứng cả Contract A và B trong giai đoạn hai versions consumer cùng tồn tại.

## 16. Checklist tối thiểu trước khi đưa một bản build lên production

- [ ] Đúng artifact và application version bất biến đã được build/test.
- [ ] Consumer Pact tests và các test của ứng dụng chạy thành công trên đúng artifact.
- [ ] Pact được publish từ consumer với version/branch chính xác.
- [ ] Provider verification dùng đúng Pact selectors, đúng provider build, fixture ổn định và publish result.
- [ ] Pact Broker có dữ liệu triển khai/release phản ánh các phiên bản liên quan ở môi trường đích.
- [ ] `can-i-deploy` được gọi cho đúng participant/version/environment và trả kết quả chấp nhận được.
- [ ] Thứ tự deploy tránh phá vỡ các consumer/provider versions còn hiện diện; cân nhắc rolling/canary.
- [ ] Sau deploy có record deployment, smoke check và theo dõi vận hành.

**Điểm cần ghi nhớ:** kiểm thử xanh là một bằng chứng rằng **những thứ đã được kiểm tra** hoạt động theo kỳ vọng. Kiểm tra trước triển khai kết hợp các bằng chứng đó với **những phiên bản đang tồn tại ở môi trường đích**. Trong hệ thống Java/Spring triển khai độc lập, chính bước nối hai thông tin này giúp phát hiện thay đổi phá vỡ tích hợp khi một bản build trông hoàn toàn xanh trên CI.
