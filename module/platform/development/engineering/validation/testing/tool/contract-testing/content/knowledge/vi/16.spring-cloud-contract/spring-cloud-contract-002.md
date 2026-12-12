# Quy trình consumer-driven với hợp đồng đặt phía producer

Trong nhiều dự án Spring Cloud Contract (SCC), file hợp đồng được lưu trong repository của **producer/provider**. Điều đó dễ khiến người đọc nghĩ quy trình là producer tự thiết kế API rồi yêu cầu consumer làm theo. Nhưng vị trí lưu file và nguồn gốc yêu cầu là hai chuyện khác nhau: **consumer-driven contract vẫn có thể được quản lý và phát hành từ repository của producer**, miễn là nội dung hợp đồng xuất phát từ nhu cầu giao tiếp thực tế của consumer và được consumer xác nhận.

Ví dụ, `checkout-service` cần gọi `pricing-service` để tạo báo giá. Consumer cần gửi SKU và số lượng, nhận mã báo giá, tổng tiền và đơn vị tiền tệ. Những yêu cầu này phải được thống nhất trước. Sau đó, hợp đồng có thể được đặt trong repository `pricing-service`, nơi Spring Cloud Contract dùng cùng một nguồn để sinh provider tests và stub artifacts. Consumer dùng stub để kiểm tra HTTP client thật của mình; producer chạy generated tests để chứng minh ứng dụng thật đáp ứng contract.

Bài thuộc chương **Spring Cloud Contract** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Mục tiêu là thực hiện quy trình consumer-driven khi contract source được đặt ở producer: từ yêu cầu consumer, thỏa thuận interaction, lưu contract trong producer repository, sinh test/stub, kiểm tra consumer, xác minh provider, phát hành artifact và quản lý thay đổi trong CI/CD.

**Điểm cốt lõi:** producer sở hữu và duy trì contract artifact trong repository của mình; consumer định hình và xác nhận nhu cầu giao tiếp. Producer không được tự ý thay đổi kỳ vọng của consumer chỉ vì file contract nằm trong repo producer.

## 1. Consumer-driven nói về nguồn gốc yêu cầu, không phải vị trí file

Một hợp đồng consumer-driven (CDC) mô tả **phần giao tiếp mà một consumer thực sự cần** từ provider. Nó không nhất thiết mô tả toàn bộ API hoặc mọi khả năng mà provider cung cấp.

Giả sử `checkout-service` chỉ cần:

- Gửi `POST /v1/quotes` với `sku` và `quantity`.
- Nhận HTTP `201 Created`.
- Đọc `quoteId`, `amount` và `currency`.
- Dùng `currency` để hiển thị tổng tiền.
- Xử lý lỗi khi SKU không tồn tại.

Consumer không cần biết provider dùng PostgreSQL hay Redis, có bao nhiêu service nội bộ, hoặc provider có endpoint quản trị nào khác. Contract chỉ nên mô tả ranh giới mà consumer phụ thuộc.

### 1.1. Phân biệt ba mô hình

| Mô hình | Ai đề xuất nội dung ban đầu? | Contract canonical nằm ở đâu? | Mục tiêu |
|---|---|---|---|
| **Consumer-driven, lưu ở producer** | Consumer đưa ra interaction và nhu cầu; hai bên review | Repository producer | Bảo vệ nhu cầu consumer, provider quản lý nguồn chính thức |
| **Producer-driven/API-first** | Provider thiết kế API rồi công bố | Repository producer hoặc API registry | Provider định nghĩa interface; consumer tích hợp theo API đã công bố |
| **Contract đồng sở hữu** | Consumer và provider cùng thiết kế | Repo chuyên biệt hoặc một repo được thống nhất | Cùng quản trị một contract source và quy trình release |

Vị trí file **không tự xác định mô hình**. Nếu producer viết contract đơn phương rồi bắt consumer chấp nhận, đó không phải consumer-driven chỉ vì sau này consumer dùng stub. Ngược lại, consumer có thể mở pull request vào repo producer để đề xuất interaction; contract vẫn nằm ở producer repository mà quy trình vẫn consumer-driven.

### 1.2. Producer-owned storage và consumer-driven governance

Có thể xem trách nhiệm thành hai phần:

- **Consumer owns the need:** consumer xác định request/response nào cần để thực hiện nghiệp vụ, field nào thật sự dùng, lỗi nào cần xử lý.
- **Producer owns the canonical contract artifact:** producer lưu file, review khả năng triển khai, sinh test/stub và phát hành artifact chính thức.
- **Both own the agreement:** hai bên cùng chấp thuận thay đổi, thời điểm tương thích và kế hoạch rollout.

Không nên để consumer chỉ đọc file contract do producer tự cập nhật mà không có cơ chế thông báo/review. Cũng không nên để producer phải đoán field nào consumer cần khi consumer chưa nêu rõ dependency.

## 2. Kiến trúc ví dụ: checkout tiêu thụ pricing

Luồng phát triển:

```mermaid
flowchart TD
    C[Checkout team: nêu nhu cầu consumer] --> R[Review interaction với Pricing team]
    R --> F[Contract source trong pricing repository]
    F --> G[Spring Cloud Contract plugin]
    G --> T[Generated provider tests]
    G --> S[Generated stubs]
    T --> P[Pricing provider application thật]
    S --> A[Consumer test dùng Stub Runner]
    A --> V[Checkout HTTP client và xử lý response]
    T --> Q[Provider build pass]
    A --> Q2[Consumer build pass]
    Q --> D[Publish stubs / deploy provider]
    Q2 --> D
```

Có hai đường kiểm tra bổ trợ:

1. **Provider side:** SCC sinh tests từ contract source; generated tests gọi ứng dụng provider thật. Nếu provider trả sai status, header hoặc body, test fail.
2. **Consumer side:** SCC sinh stub mappings; Stub Runner khởi chạy stub server để consumer test gọi HTTP client production. Nếu consumer gửi request khác contract hoặc không đọc được response, test fail.

Hai bên dùng **cùng contract source**, giúp giảm drift giữa provider tests và consumer stubs. Tuy nhiên, consumer test với stub không chứng minh provider đang deploy thực sự hoạt động; generated provider test cũng không chứng minh broker/network production đã cấu hình đúng.

## 3. Consumer bắt đầu bằng một nhu cầu nghiệp vụ có thể quan sát

Giả sử checkout cần tạo báo giá. Thay vì yêu cầu chung chung “pricing có API quote”, consumer nên mô tả interaction cụ thể:

```text
Consumer: checkout-service
Provider: pricing-service
Use case: checkout creates a quote

Request:
  POST /v1/quotes
  Content-Type: application/json
  Accept: application/json

  {
    "sku": "SKU-42",
    "quantity": 2
  }

Successful response:
  HTTP 201
  Content-Type: application/json

  {
    "quoteId": "Q-100",
    "amount": 250000,
    "currency": "VND"
  }

Consumer uses:
  quoteId  -> reference for later checkout steps
  amount   -> display total
  currency -> format amount and show currency
```

Đây là **đầu vào thỏa thuận**, không nhất thiết là file contract cuối cùng. Consumer cần làm rõ:

- `quantity` có luôn là số nguyên dương không?
- `quoteId` là giá trị động hay có format cố định?
- `amount` là số tiền theo đơn vị đồng hay minor units?
- `currency` có thể là nhiều mã hay checkout chỉ hỗ trợ VND?
- Consumer có cần mọi field trong response không?
- Khi SKU không tồn tại, consumer cần status và error code nào?
- Có header tenant/authentication bắt buộc không?

Nếu consumer không làm rõ semantics, provider có thể tạo response hợp lệ về cấu trúc nhưng không dùng được trong nghiệp vụ. Ví dụ `amount=250000` mà không biết là đồng hay xu là một contract thiếu nghĩa.

### 3.1. Chỉ yêu cầu phần consumer thực sự dùng

Một response provider có thể có hàng chục field:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "taxAmount": 20000,
  "internalPricingRule": "RULE-2026-12",
  "calculatedBy": "pricing-engine-3",
  "traceId": "req-1001"
}
```

Nếu checkout chỉ dùng `quoteId`, `amount` và `currency`, contract consumer không cần khóa mọi field nội bộ. Điều này giúp provider bổ sung thông tin mà không buộc mọi consumer phải nâng cấp cùng lúc.

Nhưng field không được liệt kê không tự động bị cấm. Nếu một field nhạy cảm tuyệt đối không được trả ra, cần security/provider tests kiểm tra absence rõ ràng. Contract CDC không thay thế kiểm thử chính sách dữ liệu.

## 4. Cách đề xuất contract khi canonical file ở producer repository

Một quy trình thực tế có thể diễn ra như sau:

1. Consumer mở issue/design note mô tả use case và HTTP interaction cần.
2. Hai team xác nhận method, path, query, headers, body, response và error cases.
3. Consumer tạo pull request vào thư mục contracts trong repo producer, hoặc producer tạo file từ nội dung đã thống nhất.
4. Producer review khả năng đáp ứng, validation, auth và semantics; consumer review lại xem contract có phản ánh đúng nhu cầu.
5. PR merge vào producer repository sau khi cả hai bên chấp thuận.
6. SCC plugin sinh provider tests và stub artifacts từ file đã merge.
7. Producer chạy generated tests với ứng dụng thật; consumer chạy tests với stub được phát hành.
8. Hai bên phối hợp version và rollout khi contract thay đổi.

**Ai mở PR có thể linh hoạt.** Điều quan trọng là consumer phải có quyền phản hồi và xác nhận, còn producer không được tự ý đổi contract đã thỏa thuận mà không thông báo.

### 4.1. Quyền sở hữu trong repository

Một cấu trúc minh họa trong producer project:

```text
pricing-service/
  src/
    main/
      java/
        com/example/pricing/
          QuoteController.java
          QuoteService.java
    test/
      java/
        com/example/pricing/
          BaseContractTest.java
      resources/
        contracts/
          checkout/
            create-quote.groovy
            missing-sku.groovy
  pom.xml
```

Thư mục `src/test/resources/contracts` là vị trí phổ biến để Spring Cloud Contract Maven plugin tìm contract source. Có thể tổ chức thư mục con theo consumer hoặc domain. Cấu trúc chính xác tùy plugin configuration và convention của project; tránh để hai file cùng mô tả một interaction nhưng khác nội dung.

Contract nên nằm gần provider build vì generated tests cần gọi provider application trong chính build đó. Consumer vẫn có thể đóng góp contract qua pull request và nhận artifact stub được phát hành.

## 5. Spring Cloud Contract DSL: mô tả request và response

Ví dụ contract Groovy trong `pricing-service`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Checkout creates a quote"

    request {
        method POST()
        urlPath("/v1/quotes")

        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }

        body(
            sku: "SKU-42",
            quantity: 2
        )
    }

    response {
        status CREATED()

        headers {
            contentType(applicationJson())
        }

        body(
            quoteId: "Q-100",
            amount: 250000,
            currency: "VND"
        )
    }
}
```

Ví dụ dùng Groovy DSL của Spring Cloud Contract. Imports, dependency và cú pháp cụ thể cần khớp version SCC được project quản lý. Contract trên tập trung vào một successful interaction; chưa mô tả lỗi, authentication hay dynamic matching.

### 5.1. Những gì contract đang nói?

- Consumer gửi `POST` tới `/v1/quotes`.
- Request khai báo JSON content type và accept.
- Body có `sku` và `quantity`.
- Provider trả `201 Created`.
- Response là JSON có `quoteId`, `amount`, `currency`.

SCC dùng contract source để tạo **provider-side test** và **stub mapping** theo plugin. Generated tests sẽ thực thi request mô tả với provider test application và assert response. Stub artifact giúp consumer gọi một HTTP endpoint giả lập response tương ứng.

### 5.2. Contract không mô tả implementation

Không đưa vào contract các chi tiết như:

- Controller gọi bean nào.
- Provider truy vấn bảng SQL nào.
- Giá được tính bằng stored procedure nào.
- Cache TTL là bao lâu.
- Service dùng Kafka hay RabbitMQ cho tác vụ nội bộ.

Những chi tiết này thuộc implementation và các test nội bộ. Consumer chỉ cần thấy wire behavior mà hai bên đã thỏa thuận.

## 6. Contract source nằm ở producer, nhưng nội dung vẫn phải phản ánh consumer

Đây là điểm dễ trượt sang producer-driven.

Giả sử provider muốn trả:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "internalPricingRule": "RULE-2026-12",
  "debugMessage": "matched campaign"
}
```

Provider có thể đưa toàn bộ response vào contract chỉ vì đó là DTO hiện tại. Nhưng nếu consumer không dùng `internalPricingRule` và `debugMessage`, việc bắt consumer phụ thuộc chúng là không cần thiết.

Ngược lại, nếu checkout cần `expiresAt` để không hiển thị báo giá hết hạn mà contract bỏ field này, consumer sẽ không được bảo vệ đúng nhu cầu.

**Consumer-driven nghĩa là contract được chọn theo dependency của consumer, không phải theo mọi field của provider model.**

### 6.1. Producer vẫn có quyền từ chối yêu cầu không hợp lý

Consumer không thể yêu cầu provider cung cấp một field tùy ý mà không xét:

- Dữ liệu có tồn tại không?
- Có làm lộ dữ liệu nhạy cảm không?
- Có ảnh hưởng performance hoặc consistency không?
- Có thể đảm bảo semantics ổn định không?
- Có cần API version mới không?

CDC là một quy trình **thỏa thuận**, không phải consumer đơn phương áp đặt implementation. Provider cần giải thích rủi ro, đề xuất alternative và thống nhất lại contract.

## 7. Matchers và giá trị động trong SCC

Một số field có giá trị thay đổi theo request:

- `quoteId` do provider sinh.
- `createdAt` lấy từ clock.
- `amount` tính từ bảng giá.
- `correlationId` được tạo cho mỗi request.

Nếu contract buộc provider luôn trả đúng `Q-100`, test có thể fail dù provider tạo `Q-101` hợp lệ. Spring Cloud Contract DSL hỗ trợ các cơ chế consumer/producer values và matching rules để biểu diễn dữ liệu động; cú pháp cụ thể tùy SCC version.

Ví dụ định hướng về ý nghĩa:

```text
quoteId:
  consumer expectation: value matches Q-<digits>
  producer test value:  Q-100

createdAt:
  consumer expectation: valid timestamp format
  producer test value:  fixed timestamp for deterministic test
```

Với Groovy DSL, các biểu thức `$()` kết hợp `consumer(...)` và `producer(...)` có thể diễn đạt hai phía của dynamic value. Trước khi dùng, hãy đối chiếu tài liệu đúng version để xác định giá trị được dùng trong stub và generated producer test. Không sao chép matcher từ version khác mà không kiểm tra generated artifacts.

### 7.1. Không nới matcher quá rộng

Nếu consumer chỉ hỗ trợ VND, đừng dùng matcher chấp nhận mọi chuỗi cho `currency` chỉ để test dễ pass. Nếu `quoteId` chỉ cần đúng format, regex hợp lý hơn exact value. Nếu `amount` phải là số không âm, matcher kiểu number chưa chắc bảo vệ được invariant; thêm provider/business tests tương ứng.

Contract cần **vừa đủ linh hoạt cho dữ liệu động, vừa đủ chặt cho dependency nghiệp vụ**.

## 8. Tạo provider tests từ contract

Spring Cloud Contract plugin đọc contract source và sinh test classes. Test được sinh thường kế thừa một **base class** do provider project cấu hình. Base class chuẩn bị test target, ứng dụng Spring và môi trường cần thiết.

Ví dụ base class với HTTP server thật:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
public abstract class BaseContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureHttpClient() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

Ví dụ sử dụng Spring Boot random port và RestAssured; imports và test lifecycle phụ thuộc version JUnit/SCC. Một số dự án dùng MockMvc hoặc cấu hình base class khác. Cần bảo đảm generated tests thực sự đi qua các thành phần HTTP cần xác minh.

Maven plugin có thể cấu hình base class theo package/class:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>SCC_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <baseClassForTests>
            com.example.pricing.BaseContractTest
        </baseClassForTests>
    </configuration>
</plugin>
```

`SCC_VERSION` là placeholder cần thay bằng version được quản lý trong dependency management hoặc properties. Cấu hình plugin và version phải thống nhất với Spring Cloud release train của ứng dụng.

### 8.1. Generated test chứng minh điều gì?

Khi generated test chạy:

1. Nó tạo HTTP request theo contract.
2. Request đi qua test target đến provider application.
3. Controller, validation, service và serialization thực thi theo cấu hình.
4. Test assert status, headers và response body.
5. Nếu response khác contract, provider build fail.

Generated test không phải test do consumer client thực hiện; nó là test phía provider để chứng minh provider đáp ứng interaction đã thỏa thuận.

### 8.2. Provider state và fixture

Contract có thể mô tả state cần có trước request, nhưng provider test cần cách chuẩn bị dữ liệu. Trong SCC, cách setup thường được cung cấp qua base class, fixture service, test profile hoặc hook phù hợp framework. Không giả định SCC có provider state handler giống Pact `@State`.

Ví dụ fixture:

```java
@Component
class PricingContractFixtures {

    private final ProductRepository products;

    PricingContractFixtures(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void prepareQuotableSku(String sku) {
        products.deleteBySku(sku);
        products.save(new Product(
            sku,
            new BigDecimal("125000"),
            "VND",
            true
        ));
    }
}
```

Đây là fixture minh họa; entity, repository, transaction và schema phải phù hợp ứng dụng thật. Generated test cần gọi setup cho đúng contract scenario. Nếu provider state không được chuẩn bị, một response `404` có thể làm test fail dù logic contract đúng.

## 9. Tạo stub artifacts từ cùng contract source

Một lợi ích chính của SCC là từ cùng contract source, plugin có thể tạo **stub mappings** để consumer dùng trong kiểm thử. Stubs thường được đóng gói thành artifact có classifier `stubs` và publish vào Maven repository theo workflow SCC.

Minh họa:

```text
pricing-service/
  contract source
      |
      +--> generated provider tests
      |
      +--> generated stub mappings
                |
                v
        pricing-service-<version>-stubs.jar
                |
                v
        Maven repository / local repository
                |
                v
        checkout-service Stub Runner
```

Nhờ vậy consumer không cần tự viết một WireMock mapping riêng có thể lệch contract. Khi provider cập nhật contract, stub artifact được sinh lại từ nguồn chính thức và có version rõ ràng.

### 9.1. Stub không phải provider thật

Stub chỉ trả response đã được mô tả. Nó không chạy pricing service, không truy vấn database, không tính giá và không chứng minh endpoint production đã deploy.

Nếu consumer test pass với stub nhưng provider generated test fail, **hai bên chưa đạt agreement ở build hiện tại**. Consumer đã làm việc với contract artifact; provider chưa chứng minh implementation đáp ứng nó.

## 10. Consumer test với Stub Runner

Consumer có thể tải stub artifact của provider và khởi động stub server trong test. Một mẫu annotation phổ biến trong Spring Cloud Contract:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:+:stubs:8090",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingContractTest {

    @Test
    void checkoutCanCallPricing() {
        // Gọi Checkout service hoặc HTTP client production
        // tới stub server được Stub Runner khởi động.
    }
}
```

Cú pháp `groupId:artifactId:version:classifier:port` là dạng minh họa thường dùng; phải kiểm tra chính xác theo SCC Stub Runner version và cấu hình local/remote repository. Dùng version cố định trong CI/release thay cho `+` khi cần tính tái lập.

### 10.1. Consumer test nên gọi adapter production

Ví dụ adapter:

```java
final class PricingClient {
    private final RestClient restClient;

    PricingClient(RestClient restClient) {
        this.restClient = restClient;
    }

    QuoteResponse createQuote(QuoteRequest request) {
        return restClient.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

Test nên inject base URL/port do Stub Runner cung cấp vào client thật. Khi đó test có thể phát hiện:

- Sai HTTP method hoặc path.
- Thiếu header/content type.
- Body serialization sai.
- Consumer không đọc được response.
- Consumer mapping response sang domain model sai.

Nếu test tự gửi request bằng một client khác với client production, nó có thể bỏ lọt lỗi interceptor hoặc Jackson configuration.

### 10.2. Stub version phải được pin

Dùng `+` hoặc `latest` có thể tải stub khác ở lần chạy sau. Consumer test khi đó phụ thuộc artifact mutable và dễ flaky. Trong CI nên pin stub version hoặc một quy tắc chọn version bất biến, ghi rõ artifact được test.

Nếu muốn kiểm tra contract mới trong pull request, có thể dùng stub artifact từ build producer tương ứng sau khi publish vào repository test. Đừng vô tình dùng stub production cũ rồi kết luận consumer đã tương thích với contract mới.

## 11. Quy trình phối hợp theo từng bước

Một workflow consumer-driven với contract source ở producer repository có thể triển khai như sau.

### Bước 1: Consumer mô tả nhu cầu

Checkout team ghi request/response, field cần dùng, status và error cases. Họ cung cấp một test hoặc ví dụ gọi adapter để chứng minh interaction phát sinh từ nhu cầu thực.

### Bước 2: Hai bên thống nhất semantics

Pricing team xác nhận endpoint có thể đáp ứng, field/units/error codes và security requirements. Consumer xác nhận response đủ cho use case. Nếu chưa thống nhất, chưa merge contract.

### Bước 3: Tạo hoặc cập nhật contract trong producer repository

File Groovy/YAML được đặt ở thư mục contract SCC trong pricing repository. Pull request cần có consumer reviewer hoặc approval theo governance đã thỏa thuận.

### Bước 4: Sinh provider tests và stubs

Plugin SCC tạo generated test classes và stub mappings. Không chỉnh tay generated files; sửa contract source rồi generate lại.

### Bước 5: Provider chạy generated tests

Pricing build khởi động application với fixture test và chạy generated tests. Nếu implementation chưa đáp ứng contract, sửa provider hoặc trao đổi lại yêu cầu.

### Bước 6: Publish stub artifact

Sau khi provider build/tests thành công, publish stub artifact gắn với version rõ ràng. Artifact cần truy ngược về commit và contract source.

### Bước 7: Consumer chạy test với stub

Checkout lấy stub artifact, khởi chạy Stub Runner và gọi client thật. Consumer xác nhận mình gửi request đúng và xử lý response đúng.

### Bước 8: Phối hợp phát hành

Hai bên thống nhất version, môi trường, thứ tự rollout và thời điểm bỏ behavior cũ. Không deploy consumer yêu cầu contract mới khi provider production chưa hỗ trợ.

```mermaid
sequenceDiagram
    participant C as Consumer team
    participant P as Producer team
    participant R as Producer repository
    participant CI as SCC build
    participant M as Maven repository
    C->>P: Đề xuất interaction và nhu cầu
    P->>C: Review semantics, khả năng đáp ứng
    C->>R: PR contract đã thống nhất
    P->>R: Review và merge contract source
    R->>CI: Build producer
    CI->>CI: Generate provider tests và stubs
    CI->>CI: Run generated provider tests
    CI->>M: Publish stub artifact
    M->>C: Consumer tải đúng stub version
    C->>C: Test client thật với Stub Runner
    C->>P: Xác nhận consumer build
    P->>C: Thống nhất rollout/version
```

## 12. Contract change: consumer yêu cầu mới phải đi qua review

Giả sử checkout cần thêm `expiresAt` vì UI phải ngăn sử dụng quote hết hạn.

Response mới:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "expiresAt": "2026-12-12T03:15:00Z"
}
```

Đây là một **yêu cầu giao tiếp mới**. Consumer cần giải thích vì sao field này cần, format/timezone ra sao, xử lý khi hết hạn thế nào. Producer xác nhận dữ liệu có thể được cung cấp và semantics ổn định.

Contract source cập nhật trong producer repo. Provider generated test sẽ fail nếu ứng dụng chưa trả `expiresAt`. Stub artifact mới chứa response có field này. Consumer test dùng stub mới và kiểm tra client/domain model đọc được.

### 12.1. Thêm field thường khác xóa field

Bổ sung field response có thể tương thích với consumer cũ nếu consumer chịu được extra fields và provider tiếp tục giữ field cũ. Nhưng không thể mặc định mọi consumer deserialize được unknown fields.

Xóa `currency` hoặc đổi `amount` từ JSON number thành string có thể phá consumer cũ. Khi đó cần:

- Giữ field cũ và bổ sung field mới trong giai đoạn chuyển tiếp.
- Dùng endpoint version mới nếu cần thay đổi lớn.
- Phối hợp deploy provider trước, consumer sau hoặc theo chiến lược backward-compatible.
- Chỉ bỏ field cũ khi đã biết không còn consumer version cần nó.

### 12.2. Không để producer “cập nhật contract theo DTO mới” một chiều

DTO nội bộ có thể được refactor hoặc thêm field phục vụ provider. Không phải mọi field mới phải được đưa vào consumer contract. Contract source nên biểu diễn **public interaction đã thống nhất**, không sao chép toàn bộ object model nội bộ.

## 13. Xử lý lỗi và nhiều consumer

Một provider có thể phục vụ nhiều consumers:

- Checkout cần tạo quote.
- Invoicing cần lấy tax rate.
- Analytics nhận event hoặc query báo cáo.
- Admin portal dùng endpoint quản trị.

Không nên gộp mọi nhu cầu vào một contract lớn rồi bắt mọi consumer phụ thuộc tất cả fields. Với SCC, có thể tổ chức contracts theo consumer/use case trong producer repo:

```text
contracts/
  checkout/
    create-quote.groovy
    missing-sku.groovy
  invoicing/
    read-tax-rate.groovy
  admin-portal/
    update-price.groovy
```

Cấu trúc này giúp review ownership và truy vết consumer. Tên thư mục chỉ là convention; plugin configuration và generated artifact naming cần được cấu hình để không tạo nhầm contract hoặc collision.

### 13.1. Error cases phải xuất phát từ consumer behavior

Nếu checkout cần hiển thị thông báo khi SKU không tồn tại, contract có thể mô tả `404` và error code. Nếu checkout không bao giờ gọi endpoint với SKU sai định dạng vì đã validate local, không nhất thiết đưa mọi input invalid vào consumer-driven contract. Những quy tắc validation toàn diện vẫn cần provider unit/integration tests.

### 13.2. Không để một consumer làm yếu contract của consumer khác

Giả sử checkout chỉ cần `amount`, còn invoicing cần `taxAmount` chính xác. Contract của checkout không nên yêu cầu tax field chỉ vì provider có sẵn; contract invoicing phải bảo vệ dependency riêng. Provider implementation phải đáp ứng cả tập contracts đang được hỗ trợ.

## 14. Phiên bản contract, stub artifact và application version

SCC artifact version thường đi qua Maven coordinates:

```text
groupId:    com.example
artifactId: pricing-service
version:    2.4.0
classifier: stubs
```

Đây là **stub artifact version**, cần gắn với producer build/contract source đã tạo nó. Không nhầm:

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Contract source revision | Git commit chứa Groovy contract | Lịch sử thay đổi yêu cầu |
| Producer application version | `pricing-service 2.4.0` hoặc build identity | Binary/provider release |
| Stub artifact version | `pricing-service:2.4.0:stubs` | Artifact consumer tải |
| Consumer application version | `checkout-service c201` | Bản consumer đã test |
| Build ID | `CI-1002` | Truy vết pipeline execution |

Trong một quy trình đơn giản, stub artifact version có thể theo producer version. Nhưng nhóm cần quy định rõ nó phản ánh **contract source/build nào** và đảm bảo không publish hai nội dung stub khác nhau dưới cùng một release version bất biến.

### 14.1. Không dùng SNAPSHOT trôi trong kiểm thử release

Nếu `pricing-service:2.5.0-SNAPSHOT:stubs` bị publish lại nhiều lần, consumer build có thể tải nội dung khác ở hai lần chạy. Đối với CI/release, pin version hoặc digest phù hợp; giữ metadata để biết chính xác stub nào đã dùng.

### 14.2. Contract source có thể thay đổi trước khi provider release

Pull request có thể chứa contract mới trong khi provider implementation chưa hỗ trợ. Generated tests fail là tín hiệu hữu ích: hai bên biết phần còn thiếu trước khi merge/release. Nếu team cho phép merge contract trước implementation, phải có quy trình rõ ràng để stub artifact preview không bị nhầm với artifact release đã hỗ trợ production.

## 15. CI/CD cho producer repository

Một pipeline producer có thể:

1. Checkout producer source và contract source.
2. Resolve đúng SCC plugin/dependency versions.
3. Generate tests và stubs từ contract source.
4. Compile và chạy generated provider tests.
5. Chạy unit/integration tests khác.
6. Đóng gói stub artifact.
7. Publish stub artifact sau khi các gate thành công.
8. Publish/deploy provider application theo version tương ứng.

Pseudocode:

```text
checkout pricing-service commit
resolve pinned Spring Cloud Contract plugin
generate provider tests + stubs
compile application and generated tests
run generated provider tests
run provider unit/integration tests
if all required gates pass:
    publish stubs artifact with immutable version
    publish/deploy provider artifact
else:
    stop and retain verification logs
```

Không publish stub release chính thức trước khi provider generated tests pass, trừ khi đó là một **preview artifact** có version/channel rõ ràng và consumer biết chưa được provider release hỗ trợ.

### 15.1. Consumer pipeline

```text
checkout checkout-service commit
resolve pinned pricing-service stubs version
start Stub Runner
run consumer tests with production HTTP adapter
run unit/application tests
if all gates pass:
    package consumer artifact
    record which stub version was used
```

Việc record stub version giúp debug: consumer build c201 đã được test với stub `pricing-service:2.4.0` nào? Khi lỗi production xuất hiện, đội có thể đối chiếu với provider build và contract source.

### 15.2. Promotion và deployment

Stub artifact và provider application có thể được phát hành cùng producer build, nhưng deployment vẫn cần tương thích với consumer versions đang chạy. SCC generated provider tests chứng minh provider đáp ứng các contract source trong build; chúng không tự quản lý đầy đủ deployment matrix như Pact Broker.

Nếu cần quyết định tự động giữa nhiều application versions và environments, tổ chức phải có version/deployment registry hoặc công cụ tương ứng. Không tuyên bố rằng chỉ publish stub JAR là đã chứng minh mọi consumer deployed tương thích.

## 16. Kiểm thử gì vẫn cần ngoài generated provider tests và Stub Runner?

Hai lớp test SCC bao phủ ranh giới hợp đồng, nhưng không thay thế mọi loại kiểm thử.

| Lớp test | Mục tiêu | Vì sao vẫn cần |
|---|---|---|
| Provider generated tests | Provider đáp ứng contract source | Không kiểm tra toàn bộ business logic hoặc infrastructure |
| Consumer Stub Runner tests | Consumer dùng đúng request/response contract | Không gọi provider thật |
| Provider unit tests | Quy tắc nghiệp vụ và edge cases | Contract chỉ chứa interaction consumer cần |
| Repository/integration tests | SQL, transaction, persistence | Stub/MockMvc có thể không chạy DB thật |
| Security tests | Authentication, authorization, tenant isolation | Chỉ contract liên quan không đủ bao phủ mọi policy |
| Broker/network tests | TLS, DNS, gateway, service discovery | Stub Runner không mô phỏng production network |
| End-to-end smoke | Một số luồng xuyên hệ thống | Kiểm tra wiring môi trường và cấu hình |
| Migration tests | Schema/data rollout | Contract HTTP không chứng minh migration an toàn |

Không tăng số contract interactions chỉ để thay thế unit tests. CDC tập trung vào **consumer/provider boundary**, không phải mọi nhánh logic nội bộ.

## 17. So sánh SCC producer-side contracts với Pact Broker

Cả SCC và Pact đều có thể hỗ trợ contract testing nhưng workflow và artifact model khác nhau.

| Khía cạnh | Spring Cloud Contract | Pact + Pact Broker |
|---|---|---|
| Contract source | Thường nằm trong producer repo theo workflow SCC | Thường được consumer test sinh và publish |
| Consumer-driven được thể hiện bằng | Consumer tham gia định nghĩa/review interaction, dù canonical source ở producer | Consumer test trực tiếp tạo pact từ nhu cầu |
| Provider verification | Generated tests từ SCC contract | Pact provider verifier lấy pact và verify |
| Consumer test | Dùng generated stubs/Stub Runner | Dùng Pact mock server |
| Artifact chia sẻ | Stub JAR/repository | Pact file/Broker |
| Compatibility matrix | Cần version/deployment workflow được tổ chức theo hệ thống | Pact Broker hỗ trợ associations và compatibility checks |
| Mức tích hợp Spring | Rất tự nhiên với Spring ecosystem | Có Pact JVM modules/extensions |
| Nguồn sự thật | Contract source trong producer repository | Pact content trong Broker, được publish từ consumer |

### 17.1. SCC producer-side contract không mặc định là consumer-driven

Nếu producer tự thiết kế contract từ DTO nội bộ rồi publish stub, consumer chỉ tải và dùng, quy trình đó gần với **producer-driven/API-first**. Nó có thể hữu ích nhưng không có feedback loop consumer-driven đầy đủ.

Để quy trình SCC thực sự consumer-driven:

- Consumer có quyền nêu interaction cần.
- Contract PR được review bởi consumer và provider.
- Chỉ đưa vào contract field/behavior consumer phụ thuộc.
- Consumer chạy test với stub từ contract đã thống nhất.
- Thay đổi breaking phải có sự phối hợp và rollout plan.

Đây là khác biệt về governance, không phải khác biệt về cú pháp Groovy.

## 18. Các lỗi quy trình phổ biến

**Producer viết contract từ DTO mà không hỏi consumer.** Contract chứa field nội bộ và bỏ qua field consumer thật sự cần. Khắc phục bằng consumer examples và review hai phía.

**Consumer tự viết WireMock mappings riêng.** Stub consumer có thể khác contract producer. Dùng Stub Runner với artifact được sinh từ canonical source.

**Generated tests không chạy application thật.** Base class mock controller/service hoặc cấu hình target sai khiến test xanh giả. Đảm bảo request đi tới provider layer cần bảo vệ.

**Consumer test không dùng HTTP client production.** Test dùng client tự dựng có thể bỏ sót auth/interceptor/serialization. Inject cấu hình client thực và base URL từ Stub Runner.

**Publish stubs trước khi provider tests pass.** Consumer tải stub mà provider chưa hỗ trợ. Phân biệt preview với release và gate publication.

**Dùng SNAPSHOT hoặc latest trong release pipeline.** Consumer không biết stub nào được tải. Pin version và lưu provenance.

**Sửa generated test thay vì contract source.** Lần generate tiếp theo ghi đè sửa đổi. Chỉ sửa canonical contract/base test/fixture; không chỉnh output sinh tự động.

**Một contract bao trùm tất cả consumer.** Thay đổi một consumer vô tình làm consumer khác phụ thuộc thêm field. Tách interaction theo use case và review tác động.

**Coi Stub Runner pass là production provider pass.** Stub chỉ trả response giả. Chạy generated provider tests và các integration tests cần thiết.

**Không có version rollout.** Consumer mới dùng stub mới nhưng production provider cũ. Phải xác định thứ tự deploy và duy trì backward compatibility.

## 19. Bài tập thực hành: consumer đề xuất, producer lưu contract

Một ứng dụng `booking-service` cung cấp endpoint tạo booking. Consumer `trip-ui` cần:

- Gửi `POST /v1/bookings`.
- Body có `guestName`, `roomType` và `checkInDate`.
- Nhận `201` với `bookingId` và `status`.
- Nếu ngày check-in không hợp lệ, nhận `400` với `code=INVALID_CHECK_IN`.

Producer hiện có DTO response:

```json
{
  "bookingId": "B-100",
  "status": "CONFIRMED",
  "internalRiskScore": 12,
  "createdByNode": "booking-node-3"
}
```

### 19.1. Bài tập

1. Consumer cần cung cấp bằng chứng gì để đề xuất contract?
2. Những field nào cần đưa vào response contract và vì sao?
3. `internalRiskScore` và `createdByNode` có nên bắt buộc consumer phụ thuộc không?
4. Contract source được đặt trong producer repository; ai review nội dung?
5. Generated provider test cần chạy qua controller/service nào?
6. Fixture nào chuẩn bị booking thành công và ngày invalid?
7. Stub Runner nên cung cấp artifact version nào cho consumer CI?
8. Nếu provider generated tests pass nhưng consumer Stub Runner test fail do client gửi sai header, team nào cần sửa?
9. Nếu consumer test pass với stub nhưng provider tests fail, có thể release stub như provider-supported version không?
10. Nếu response thêm field `expiresAt`, có phải mọi consumer phải nâng cấp?
11. Nếu xóa `bookingId`, cần rollout thế nào để consumer cũ không hỏng?
12. Ngoài SCC tests, những integration/security/migration tests nào vẫn cần?

### 19.2. Hướng giải quyết

| Câu hỏi | Hướng trả lời |
|---|---|
| Nguồn yêu cầu | Trip UI mô tả request/response và field thực dùng |
| Response contract | `bookingId` và `status` vì consumer cần; các field khác chỉ thêm khi có dependency |
| Internal fields | Không đưa vào contract nếu không phải public consumer dependency |
| Review | Cả trip-ui và booking-service; producer sở hữu canonical file |
| Provider tests | Chạy endpoint thật qua controller, validation, service và serialization cần thiết |
| Fixture | Dữ liệu booking hợp lệ và state/time xác định cho lỗi check-in |
| Stub version | Pin version immutable của stub artifact từ producer build |
| Header sai | Consumer adapter/config cần sửa nếu contract yêu cầu header đó |
| Provider fail | Chưa được tuyên bố provider release hỗ trợ contract; sửa implementation hoặc thỏa thuận lại |
| Thêm expiresAt | Consumer cũ có thể không cần đổi nếu chịu unknown fields; kiểm tra deserializer |
| Xóa bookingId | Breaking với consumer đang dùng; giữ field cũ hoặc version/migration |
| Test bổ sung | Database, authorization, date/time, transaction, network và migration theo rủi ro |

## 20. Checklist cho quy trình consumer-driven với contract đặt ở producer

- [ ] Consumer đã mô tả use case và interaction thực tế trước khi tạo contract.
- [ ] Đã xác định field nào consumer thực sự gửi/đọc/phụ thuộc.
- [ ] Contract không sao chép toàn bộ DTO/provider internal model.
- [ ] Consumer và provider đã thống nhất status, headers, payload, semantics và error cases.
- [ ] Canonical contract source được lưu trong đúng producer repository.
- [ ] Consumer có quyền review/approve contract change theo governance.
- [ ] Contract source không bị thay đổi đơn phương mà không thông báo consumer.
- [ ] SCC plugin version và dependency versions được pin.
- [ ] Generated provider tests được sinh từ contract source và chạy với provider thật trong phạm vi cần thiết.
- [ ] Provider state/fixtures tạo dữ liệu xác định và cô lập.
- [ ] Stub mappings được sinh từ cùng contract source.
- [ ] Stub artifacts được publish sau các gate phù hợp, có version immutable.
- [ ] Consumer dùng Stub Runner thay cho mapping viết tay lệch nguồn.
- [ ] Consumer test gọi HTTP client production adapter.
- [ ] Consumer CI pin stub version và lưu provenance.
- [ ] Provider test pass không bị nhầm với consumer test pass, và ngược lại.
- [ ] Có integration/security/database tests cho các phần contract không bao phủ.
- [ ] Contract change được đánh giá breaking/non-breaking và có rollout plan.
- [ ] Consumer versions đang chạy vẫn được provider hỗ trợ trong giai đoạn chuyển tiếp.
- [ ] Không dùng SNAPSHOT/latest trôi trong release pipeline.
- [ ] Generated files không bị sửa tay; thay đổi phải đi qua source/fixture/config.
- [ ] Có cách truy vết từ contract commit tới provider build, stub artifact và consumer build.
- [ ] Nếu dùng Pact Broker song song, không nhầm Pact content/version model với SCC stub artifact coordinates.

**Consumer-driven contract không phụ thuộc file được lưu ở repository nào.** Khi consumer xác định nhu cầu, hai bên review nội dung và producer duy trì canonical contract source để sinh provider tests cùng stubs, SCC có thể hỗ trợ một workflow consumer-driven rõ ràng mà vẫn giữ artifact gần nơi provider thực thi. Điều quyết định là **quyền định hình kỳ vọng của consumer, kiểm chứng ở cả hai phía và quản lý version/rollout minh bạch** — không phải đường dẫn của file Groovy.
