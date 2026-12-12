# Đưa hai ứng dụng cùng hợp đồng lên Pact Broker cục bộ

Bài thực hành này dựng một luồng consumer-driven contract testing hoàn chỉnh cho hai ứng dụng Java/Spring: `checkout-service` là consumer gọi `pricing-service`; `pricing-service` là provider trả báo giá. Hai ứng dụng dùng Pact để mô tả interaction, còn **Pact Broker cục bộ** lưu pact, provider verification results và quan hệ giữa các phiên bản ứng dụng.

Kết quả mong đợi là có thể nhìn thấy trong Broker rằng consumer version nào đã công bố pact, provider version nào đã xác minh pact đó, và kết quả verification là thành công hay thất bại. Đây là bằng chứng để nhóm đưa ra quyết định tích hợp. Broker không chạy test thay hai ứng dụng, không thay provider implementation và cũng không tự biết ứng dụng nào đang được deploy nếu pipeline chưa ghi deployment records.

Bài thuộc chương **Thực hành tổng hợp** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Module hướng dẫn tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification và stub generation; đồng thời rèn luyện cô lập dữ liệu, quản lý version, phát hiện thay đổi phá vỡ tích hợp và kết nối CI/CD.

**Mục tiêu thực hành:**

- Khởi chạy Pact Broker và PostgreSQL trên máy local.
- Viết consumer test tạo pact cho interaction tạo báo giá.
- Publish pact của `checkout-service` lên Broker.
- Cấu hình `pricing-service` lấy pact từ Broker và xác minh bằng HTTP server thật.
- Chuẩn bị provider state để request được kiểm tra trên dữ liệu xác định.
- Publish provider verification result gắn với provider version.
- Đọc pact/verification matrix và hiểu giới hạn của kết quả.
- Dùng version bất biến và branch metadata để truy vết hai ứng dụng.

## 1. Mô hình lab và trách nhiệm của từng thành phần

Hai ứng dụng là hai codebase độc lập:

| Thành phần | Vai trò | Trách nhiệm |
|---|---|---|
| `checkout-service` | Consumer | Gửi request tạo quote; định nghĩa response mà checkout cần; tạo và publish pact |
| `pricing-service` | Provider | Nhận request thật; chuẩn bị provider state; chạy provider verification; publish kết quả |
| Pact Broker | Contract registry | Lưu pact, application versions, verification results và quan hệ giữa chúng |
| PostgreSQL | Broker database | Lưu trữ bền vững dữ liệu của Broker |
| Pact CLI / Pact JVM | Công cụ kiểm thử và publication | Tạo, publish, tải và xác minh pact theo workflow |

Luồng tổng thể:

```mermaid
flowchart TD
    C[checkout-service consumer test] -->|Creates pact file| P[Pact artifact]
    P -->|Publish with consumer version| B[(Local Pact Broker)]
    B -->|Provider verifier fetches pact| V[pricing-service provider verification]
    S[Provider state handler] -->|Prepares test data| V
    V -->|Real HTTP request| A[pricing-service Spring application]
    A -->|Actual response| V
    V -->|Publish verification result with provider version| B
    B --> M[Consumer-provider compatibility matrix]
```

Consumer test thường gọi mock server do Pact khởi chạy để xác nhận client tạo đúng request và xử lý response theo pact. Provider verification gửi request vào provider application thật trong test context. Hai bước kiểm tra hai phía khác nhau của cùng interaction.

## 2. Chuẩn bị workspace cho hai ứng dụng

Một workspace lab có thể tổ chức như sau:

```text
contract-lab/
  broker/
    compose.yaml
  checkout-service/
    pom.xml
    src/main/java/
    src/test/java/
  pricing-service/
    pom.xml
    src/main/java/
    src/test/java/
```

Hai ứng dụng có thể nằm trong cùng repository dạng multi-module hoặc hai repository riêng. Điều cần giữ là chúng có version/build identity độc lập. Pact Broker là hạ tầng dùng chung, không cần đặt source code của provider vào consumer module.

Quy ước lab:

- Consumer name: `checkout-service`.
- Provider name: `pricing-service`.
- Operation: `POST /v1/quotes`.
- Request body: `sku` và `quantity`.
- Success response: status 201, `quoteId`, `amount` và `currency`.
- Provider state: `SKU-42 is available`.
- Broker URL: `http://localhost:9292`.

Tên consumer/provider trong annotation phải nhất quán với tên pacticipant được publish. Không tùy tiện đổi dấu gạch nối, chữ hoa/chữ thường hoặc tên service giữa hai phía.

## 3. Pin các phiên bản của lab

Trước khi dựng Broker, thống nhất một version matrix:

| Thành phần | Quy tắc version |
|---|---|
| Pact Broker image | Pin tag cụ thể hoặc image digest đã được chấp thuận |
| PostgreSQL image | Pin major/minor hoặc digest theo chuẩn nhóm |
| Pact JVM consumer | Dùng version đã kiểm tra với JUnit/Spring hiện tại |
| Pact JVM provider | Đồng bộ version tương thích với consumer |
| Pact Broker CLI | Pin version và lưu trong build environment |
| Java / Spring Boot | Theo toolchain và dependency management của hai ứng dụng |

Không dùng tag `latest` trong pipeline cần tái lập. Các ví dụ dưới đây dùng biến môi trường để chọn image Pact Broker đã pin, nhờ đó nhóm có thể nâng version có chủ đích và ghi lại thay đổi.

Consumer và provider không nhất thiết phải dùng cùng một phiên bản Spring Boot, nhưng Pact JVM và JUnit integration phải tương thích với test runtime của từng ứng dụng. Không nâng Pact JVM độc lập ở một module mà không kiểm tra provider verification/pact format.

## 4. Dựng Pact Broker cục bộ bằng Docker Compose

Tạo cấu hình Compose trong thư mục `broker`. Ví dụ dưới đây bind Broker vào loopback để chỉ máy local truy cập; PostgreSQL không publish port ra host:

```yaml
services:
  postgres:
    image: ${POSTGRES_IMAGE:-postgres:16}
    environment:
      POSTGRES_USER: pact
      POSTGRES_PASSWORD: local-only-change-me
      POSTGRES_DB: pact_broker
    volumes:
      - pact-postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U pact -d pact_broker"]
      interval: 5s
      timeout: 3s
      retries: 20

  pact-broker:
    image: ${PACT_BROKER_IMAGE:?Set a pinned Pact Broker image}
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      PACT_BROKER_DATABASE_URL: postgres://pact:local-only-change-me@postgres:5432/pact_broker
      PACT_BROKER_BASE_URL: http://localhost:9292
    ports:
      - "127.0.0.1:9292:9292"

volumes:
  pact-postgres-data:
```

Đây là cấu hình lab local. Giá trị database password chỉ là ví dụ; thay bằng secret local phù hợp và không dùng nó cho môi trường dùng chung. Trước khi chạy, đặt `PACT_BROKER_IMAGE` thành image tag/digest đã pin và `POSTGRES_IMAGE` thành image PostgreSQL được nhóm chấp thuận.

Khởi chạy:

```bash
docker compose -f broker/compose.yaml up -d
```

Mở `http://localhost:9292` để truy cập Broker. Nếu chưa kết nối được, kiểm tra container status, log của Broker và PostgreSQL, database URL, health của database và port 9292 có bị ứng dụng khác chiếm không.

### 4.1. Vì sao Broker cần database riêng?

Pact Broker lưu pact content, consumer/provider versions, branches/tags, verification results và deployment/release records. PostgreSQL volume giúp dữ liệu còn sau khi container Broker restart. Nếu xóa volume, nhóm cũng xóa registry history của lab.

Không nên dùng in-memory database cho bài lab muốn quan sát version/verification qua nhiều lần chạy. Khi reset lab, phải hiểu rõ lệnh xóa volume sẽ xóa dữ liệu nào.

### 4.2. Kiểm tra Broker đã sẵn sàng

Chỉ chạy consumer publish sau khi Broker đã nhận request. Xem log khởi động và truy cập giao diện/API của Broker. Nếu container đang restart loop, sửa database connection trước; consumer test không cần chạy lại chỉ vì Broker chưa sẵn sàng.

Broker local có thể được dựng không bật authentication để học. Giữ port ở loopback. Khi chuyển sang Broker dùng chung, cấu hình authentication, TLS, database backup và quyền truy cập trước khi đưa pact nội bộ lên đó.

## 5. Thêm Pact consumer dependency vào checkout-service

Với Maven và JUnit 5, thêm Pact consumer test dependency vào test scope:

```xml
<properties>
    <pact.version>${pact.version}</pact.version>
</properties>

<dependencies>
    <dependency>
        <groupId>au.com.dius.pact.consumer</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`PINNED_PACT_JVM_VERSION` là placeholder; thay bằng version Pact JVM đã được nhóm kiểm tra. Dùng dependency management chung nếu dự án có nhiều module. Không để production runtime phụ thuộc vào Pact consumer test framework.

## 6. Định nghĩa interaction của checkout-service

Ví dụ consumer test dùng Pact JUnit 5. Test định nghĩa request mà checkout cần gửi và response mà checkout cần đọc:

```java
@ExtendWith(PactConsumerTestExt.class)
class PricingClientPactTest {

    @Pact(consumer = "checkout-service", provider = "pricing-service")
    RequestResponsePact createQuotePact(PactDslWithProvider builder) {
        return builder
            .given("SKU-42 is available")
            .uponReceiving("a request to create a quote")
            .path("/v1/quotes")
            .method("POST")
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("sku", "SKU-42")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("quoteId", "quote-123")
                .integerType("amount", 250000)
                .stringMatcher("currency", "^[A-Z]{3}$", "VND"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createQuotePact")
    void createsQuoteUsingPricingClient(MockServer mockServer) {
        PricingClient client =
            new PricingClient(URI.create(mockServer.getUrl()));

        Quote quote = client.createQuote(
            new CreateQuoteRequest("SKU-42", 2)
        );

        assertThat(quote.amount()).isEqualTo(250000);
        assertThat(quote.currency()).isEqualTo("VND");
        assertThat(quote.quoteId()).isNotBlank();
    }
}
```

Các import và constructor của `PricingClient` phụ thuộc source code dự án; đoạn code minh họa cấu trúc Pact JVM JUnit 5. Cần cấu hình client dùng URL của mock server do Pact cung cấp trong test. Không để client gọi pricing environment thật trong consumer test này.

### 6.1. Chọn matcher theo nhu cầu consumer

Pact matcher nên mô tả điều consumer thực sự cần:

- `sku` cần là string và trong scenario này có giá trị SKU-42.
- `quantity` cần là integer.
- `quoteId` cần là string; nếu consumer phụ thuộc UUID thì dùng matcher/expectation UUID phù hợp.
- `amount` cần là integer theo representation mà client parse.
- `currency` cần là mã tiền tệ dạng ba chữ cái viết hoa.

Đừng dùng exact equality cho mọi dynamic field như quote ID hoặc timestamp nếu consumer không yêu cầu giá trị cố định. Nhưng cũng không dùng matcher quá rộng làm mất yêu cầu nghiệp vụ; ví dụ amount phải có type/range hợp lý nếu checkout tính tổng tiền từ field đó.

### 6.2. Provider state không được tạo bởi consumer test

Dòng `given("SKU-42 is available")` chỉ ghi điều kiện tiền đề vào pact. Nó không insert SKU-42 vào database của pricing. Consumer test chạy với mock server nên không cần provider database. Provider verification ở bước sau mới phải thực thi state handler để chuẩn bị dữ liệu thật.

## 7. Chạy consumer test và tìm pact file

Chạy test trong checkout module:

```bash
mvn -pl checkout-service test
```

Pact JVM ghi pact file vào thư mục output đã cấu hình; Maven projects thường dùng `target/pacts`, còn Gradle thường dùng `build/pacts`. Xác nhận test thực sự tạo file pact và tên consumer/provider trong pact đúng với lab.

Trước khi publish, kiểm tra test đã chạy, không bị skipped; pact file có consumer `checkout-service`; provider là `pricing-service`; interaction mô tả `POST /v1/quotes`; request body, headers và response matcher đúng; provider state là `SKU-42 is available`; và pact file được tạo từ build/version mà nhóm dự định publish.

Nếu không có pact file, điều tra consumer test runner, Pact output directory và extension configuration. Không chạy publish với một thư mục rỗng rồi coi như Broker đã nhận contract.

## 8. Publish consumer pact lên Broker

Mỗi consumer build cần version nhận diện bất biến, thường là Git commit SHA hoặc build version duy nhất. Branch metadata giúp Broker hiểu pact thuộc nhánh nào. Ví dụ:

```bash
export PACT_BROKER_URL=http://localhost:9292
export CHECKOUT_VERSION=$(git rev-parse HEAD)
export CHECKOUT_BRANCH=$(git branch --show-current)

pact-broker publish checkout-service/target/pacts \
  --consumer-app-version="$CHECKOUT_VERSION" \
  --branch="$CHECKOUT_BRANCH" \
  --broker-base-url="$PACT_BROKER_URL"
```

Lệnh minh họa dùng Pact Broker CLI đã cài và pin version. Nếu Pact output directory của dự án khác, thay đường dẫn tương ứng. Khi dùng Broker có authentication, cấu hình token/credentials bằng secret store hoặc cơ chế CLI hỗ trợ; không commit token vào file build hoặc command log.

Sau khi publish, mở Broker và xác nhận pacticipant `checkout-service` xuất hiện; consumer version đúng với commit/build; branch đúng; pact liên kết tới provider `pricing-service`; interaction tạo quote hiển thị trong pact content; và publication không bị lỗi do authentication hoặc version.

**Publish thành công không có nghĩa provider đã xác minh pact.** Lúc này Broker mới có contract và consumer version; provider verification result có thể chưa tồn tại.

## 9. Chuẩn bị pricing-service để provider verification

Provider cần có Pact provider verification dependency:

```xml
<properties>
    <pact.version>${pact.version}</pact.version>
</properties>

<dependencies>
    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Dùng version Pact JVM tương thích với JUnit 5 và test runtime của pricing. Provider verification phải gửi HTTP request vào ứng dụng Spring thật. Có thể dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` để chạy embedded server trên port động.

Provider không cần import consumer source code. Nó cần pact từ Broker, provider state handlers, ứng dụng thật và cấu hình xác định provider version.

## 10. Chuẩn bị provider state bằng fixture service

Pact interaction yêu cầu state `SKU-42 is available`. Provider test cần tạo product ACTIVE và giá hiện hành trước khi verifier gửi request.

Tách fixture khỏi handler để transaction và persistence rõ ràng:

```java
@Component
@Profile("contract-test")
class PricingContractFixtures {

    private final ProductRepository products;
    private final PriceRepository prices;

    PricingContractFixtures(
        ProductRepository products,
        PriceRepository prices
    ) {
        this.products = products;
        this.prices = prices;
    }

    @Transactional
    public void prepareSku42() {
        prices.deleteBySku("SKU-42");
        products.deleteBySku("SKU-42");

        products.save(new Product(
            "SKU-42",
            ProductStatus.ACTIVE
        ));
        prices.save(new Price(
            "SKU-42",
            "VND",
            125000L
        ));
        products.flush();
        prices.flush();
    }
}
```

Các entity/repository là ví dụ, điều chỉnh theo domain model. Fixture nên chạy trong Spring bean transaction; method kết thúc thành công thì dữ liệu commit trước khi HTTP request được gửi. Điều này quan trọng khi provider server xử lý request trên thread khác với test thread.

### 10.1. State handler gọi fixture

```java
@State("SKU-42 is available")
void sku42IsAvailable() {
    fixtures.prepareSku42();
}
```

State name phải khớp chính xác pact content mà provider verifier tải. Không đặt tên handler là `sku42IsAvailable` rồi cho rằng method name đủ để map state; Pact dùng annotation/state mapping.

### 10.2. Assert dữ liệu sau khi chuẩn bị

Nên xác nhận product tồn tại, status ACTIVE và có giá VND hợp lệ ngay sau fixture. Nếu fixture assertion fail, dừng tại setup; chưa cần điều tra response mismatch. Dữ liệu cũ còn trong local database không được xem là bằng chứng handler hoạt động đúng.

## 11. Cấu hình provider verification lấy pact từ Broker

Ví dụ cấu trúc JUnit 5:

```java
@Provider("pricing-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactTest {

    @Autowired
    PricingContractFixtures fixtures;

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 is available")
    void sku42IsAvailable() {
        fixtures.prepareSku42();
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là skeleton; package imports và cách cấu hình Broker phải khớp Pact JVM version đã pin. Annotation `@PactBroker` cho provider verifier biết lấy pact từ Broker. `@Provider` phải khớp provider name trong pact.

Cấu hình URL Broker bằng system property hoặc cấu hình Pact JVM mà version đang dùng hỗ trợ. Ví dụ cấu hình test run:

```bash
mvn -pl pricing-service test \
  -Dpactbroker.url=http://localhost:9292 \
  -Dpact.provider.version="$PRICING_VERSION" \
  -Dpact.provider.branch="$PRICING_BRANCH" \
  -Dpact.verifier.publishResults=true
```

Các property trên phải được truyền vào đúng test process. Nếu Maven fork test JVM, kiểm tra Surefire/Failsafe có forward system properties. Không để provider version rỗng hoặc dùng một giá trị chung như `local` cho nhiều commit, vì Broker cần liên kết verification với version cụ thể.

## 12. Chạy provider verification và đọc kết quả

Provider verifier thực hiện lần lượt:

1. Resolve pact được chọn từ Broker.
2. Tạo provider verification context.
3. Gọi handler cho state `SKU-42 is available`.
4. Gửi request HTTP tới pricing Spring application.
5. Nhận response thật từ controller/serializer/security stack.
6. So status, headers và body với pact.
7. Ghi verification result lên Broker nếu publication được bật và provider version hợp lệ.

Nếu PASS, log phải cho thấy đúng consumer, provider, interaction và pact version. Nếu FAIL, xác định failure nằm ở state setup hay HTTP comparison. Ví dụ provider trả 404 vì fixture không tạo SKU là lỗi setup/behavior; provider trả 201 nhưng amount sai là mismatch response.

Không kết luận provider verification thành công chỉ vì Maven test process exit code 0 nếu suite bị skipped hoặc chưa tải interaction nào. Kiểm tra số interactions được xác minh và report output.

## 13. Publish provider verification result

Provider verification result cần gắn với provider application version, không chỉ tên provider. Ví dụ `pricing-service` build commit P-204 xác minh pact được publish bởi `checkout-service` version C-109.

Khi `pact.verifier.publishResults` được bật và Broker URL/provider version được cấu hình đúng, Pact JVM có thể publish kết quả verification. Sau khi test hoàn tất, kiểm tra Broker hiển thị provider pacticipant `pricing-service`; provider version đúng; consumer pacticipant `checkout-service`; consumer pact version đã được verify; verification result PASS hoặc FAIL; và timestamp/build context phù hợp.

Nếu kết quả không xuất hiện, kiểm tra publishResults flag, provider version, Broker URL, credentials và log publish. Một test PASS local nhưng không publish verification result vẫn chưa tạo đủ bằng chứng trong Broker.

## 14. Đọc pact matrix và hiểu trạng thái UNKNOWN

Broker tập hợp pact content và verification results thành ma trận giữa consumer/provider versions. Ví dụ:

| Consumer version | Provider version | Pact content | Verification |
|---|---|---|---|
| C-109 | P-204 | Có | PASS |
| C-110 | P-204 | Có | Chưa có kết quả |
| C-109 | P-205 | Có | FAIL |
| C-111 | P-206 | Chưa có pact mới | Không có bằng chứng |

Không đồng nhất **chưa có verification result** với PASS. Nếu Broker không có bằng chứng cho cặp version, trạng thái có thể là unknown/pending tùy cách truy vấn và policy. Nhóm cần xử lý unknown theo release policy, không tự suy diễn provider tương thích.

Một verification PASS cũng chỉ áp dụng cho pact content/version được xác minh. Nếu consumer publish pact mới sau đó, kết quả cũ không tự xác minh content mới.

## 15. Kiểm tra thay đổi phá vỡ hợp đồng

Sau khi lab có một cặp version PASS, thử thay đổi contract theo hướng phá vỡ có kiểm soát. Ví dụ checkout bắt đầu yêu cầu response field `currency` nhưng provider bỏ field này; hoặc consumer thay request quantity từ integer thành string trong khi provider chỉ chấp nhận integer.

Quy trình quan sát:

1. Thay đổi consumer interaction và chạy lại consumer test.
2. Publish pact dưới consumer version mới.
3. Chạy provider verification với pricing version hiện tại.
4. Quan sát provider verification result trong Broker.
5. Đọc mismatch path, expected và actual values.
6. Quyết định cập nhật provider, consumer hoặc contract theo semantics đã thống nhất.

Không sửa matcher để bỏ qua field chỉ nhằm làm matrix xanh. Hãy xác định consumer có thực sự phụ thuộc field đó không và thay đổi có tương thích theo chiều request/response không.

### 15.1. Phân biệt additive change với breaking change

Thêm response field có thể tương thích với consumer tolerant, nhưng có thể phá consumer dùng strict deserializer. Bỏ required response field mà consumer đọc chắc chắn là breaking. Thêm required request field thường buộc consumer cũ phải thay đổi trước khi provider có thể yêu cầu nó.

Pact phản ánh expectations của consumer đã publish; Broker matrix giúp xác định các version pair đã có verification. Kết luận compatibility phải dựa trên pact content và verification evidence, không chỉ số version lớn/nhỏ.

## 16. Dùng can-i-deploy đúng ngữ cảnh

`can-i-deploy` hỗ trợ kiểm tra một version có an toàn để triển khai vào environment dựa trên pact/verification và deployment records mà Broker biết.

Ví dụ trước khi triển khai checkout candidate:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CHECKOUT_VERSION" \
  --to-environment test \
  --broker-base-url "$PACT_BROKER_URL"
```

Lệnh này chỉ có ý nghĩa khi Broker có đủ pact/verification evidence và biết version provider nào đang được triển khai trong environment. Nếu lab chưa ghi deployment record cho `pricing-service` ở `test`, Broker không thể suy ra provider thực tế đang chạy là P-204.

Sau khi triển khai provider thật vào environment, pipeline ghi deployment record bằng lệnh tương ứng, ví dụ:

```bash
pact-broker record-deployment \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --environment test \
  --broker-base-url "$PACT_BROKER_URL"
```

Trong lab local, chỉ ghi deployment record nếu nhóm chủ động mô phỏng việc triển khai và đánh dấu rõ đây là dữ liệu giả lập. Không tạo record giả rồi dùng nó làm bằng chứng rằng ứng dụng thực sự đã deploy.

## 17. Quản lý branch và version của hai ứng dụng

Consumer và provider có version độc lập:

- `CHECKOUT_VERSION` nhận diện build checkout đã tạo pact.
- `PRICING_VERSION` nhận diện build pricing đã được verify.
- `CHECKOUT_BRANCH` và `PRICING_BRANCH` mô tả branch source tương ứng.

Dùng commit SHA làm version thường giúp truy vết bất biến. Không tái sử dụng cùng version string cho hai nội dung code khác nhau. Không ghi đè một release version đã publish.

Branch metadata giúp Broker hiển thị pact mới nhất theo branch và hỗ trợ selectors. Nhưng branch name không thay thế application version. Một branch có thể tạo nhiều commits/builds; mỗi build cần identity riêng để verification result không bị gắn nhầm.

### 17.1. Publish lại cùng version có chủ đích

Không publish nội dung khác dưới cùng consumer version nếu workflow không hỗ trợ immutable version semantics rõ ràng. Nếu sửa contract, tạo build/version mới, publish pact mới và xác minh lại. Như vậy lịch sử Broker phản ánh đúng nội dung được kiểm tra.

## 18. Hai ứng dụng có thể chạy ở hai pipeline độc lập

Trong tổ chức thực tế, consumer và provider không nhất thiết được build cùng lúc:

- Checkout pipeline chạy consumer tests, tạo pact và publish lên Broker.
- Pricing pipeline chọn pact theo branch/environment policy, chạy provider verification và publish result.
- Deployment pipeline truy vấn Broker trước khi triển khai.
- Sau deploy, pipeline ghi deployment record để Broker biết version đang chạy.

Broker làm điểm trao đổi bằng chứng giữa hai team. Nó không yêu cầu hai ứng dụng phải nằm cùng repository hoặc release đồng thời.

Nếu provider pipeline chạy trước khi consumer publish pact mới, nó có thể chỉ verify version cũ. Hãy thiết kế trigger/scheduled verification để provider kiểm tra pact mới khi cần, hoặc để release workflow chủ động gọi provider verification.

## 19. Troubleshooting cho lab cục bộ

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không mở được Broker ở port 9292 | Container chưa sẵn sàng hoặc port bị chiếm | Kiểm tra container/log và port mapping |
| Broker khởi động rồi thoát | Database URL hoặc PostgreSQL chưa healthy | Kiểm tra DB service, credentials và health |
| Consumer test không tạo pact | Test skipped, Pact extension thiếu hoặc output dir sai | Kiểm tra test report và Pact configuration |
| Publish báo không có pact file | Sai đường dẫn output | Đọc log và xác nhận file pact tồn tại |
| Broker không thấy consumer version | Publish thất bại hoặc sai Broker URL | Kiểm tra CLI output và version argument |
| Provider không tải pact | Sai provider name, Broker URL hoặc selector | So khớp pact provider và `@Provider` |
| Không tìm thấy provider state | State name hoặc handler discovery sai | So sánh `given` và `@State` |
| Provider trả 404 dù fixture chạy | Transaction chưa commit, sai datasource hoặc cache | Assert fixture và kiểm tra read path |
| Provider verification PASS nhưng Broker không có result | Publish flag/version/credentials sai | Kiểm tra `publishResults` và provider version |
| can-i-deploy trả unknown | Thiếu verification hoặc deployment records | Bổ sung đúng evidence; không coi unknown là pass |
| Local PASS, CI FAIL | Version/spec, DB, profile hoặc state data khác | Pin versions, migration, clock và fixture |
| Pact cũ vẫn được verify | Selector chọn branch/version cũ | Kiểm tra consumer version và branch metadata |

Phân loại lỗi theo tầng: Broker/database, pact publication, pact selection, provider state setup, HTTP verification hoặc result publication. Tránh thay contract khi lỗi nằm ở kết nối Broker hay fixture.

## 20. Giữ lab tái lập và dữ liệu an toàn

Một lab tốt phải chạy lại được trên database sạch:

- Dùng provider state handler idempotent.
- Seed dữ liệu rõ ràng và commit trước HTTP request.
- Không phụ thuộc record từ lần chạy trước.
- Pin Pact JVM, Broker image, PostgreSQL image và CLI.
- Gắn pact/verification vào commit SHA.
- Không ghi token, password hoặc payload nhạy cảm vào pact.
- Giữ Broker port ở loopback khi chỉ dùng local.
- Giữ volume khi cần lịch sử; xóa volume chỉ khi muốn reset toàn bộ lab.

Pact files có thể chứa example values. Chỉ dùng dữ liệu tổng hợp, không publish email, token, customer identifiers hay thông tin production. Nếu Broker được chia sẻ, cần phân quyền truy cập và retention policy.

## 21. Reset lab có kiểm soát

Dừng container nhưng giữ database volume:

```bash
docker compose -f broker/compose.yaml down
```

Khởi động lại cùng Compose file sẽ dùng lại volume và Broker history.

Nếu cần xóa hoàn toàn dữ liệu lab, lệnh xóa volumes sẽ xóa pact contents, versions, verification results và deployment records trong PostgreSQL:

```bash
docker compose -f broker/compose.yaml down -v
```

Chỉ dùng lệnh thứ hai khi chấp nhận mất toàn bộ dữ liệu Broker local. Không dùng nó trong môi trường Broker dùng chung hoặc volume chứa dữ liệu ngoài lab.

## 22. Bài tập mở rộng: hai consumer versions, hai provider versions

Sau khi cặp C-109/P-204 PASS, thực hiện các scenario:

1. Tạo checkout version C-110 với interaction mới yêu cầu field response `currency`.
2. Publish pact C-110 lên cùng Broker.
3. Chạy pricing P-204 verification; xác nhận result được gắn đúng hai versions.
4. Tạo pricing P-205 thay đổi response theo cách có thể phá consumer.
5. Chạy provider verification lại và đọc failure.
6. Sửa provider để đáp ứng contract hoặc phối hợp thay đổi contract có version.
7. Publish pricing P-206 và xác minh lại.
8. Kiểm tra Broker matrix phân biệt PASS, FAIL và chưa có evidence.
9. Ghi deployment record cho version đã triển khai trong environment test.
10. Chạy can-i-deploy cho candidate tiếp theo.

Mục đích là luyện đọc bằng chứng giữa nhiều versions, không chỉ làm một lần publish thành công.

## 23. Tiêu chí hoàn thành lab

| Tiêu chí | Bằng chứng |
|---|---|
| Broker chạy cục bộ | Truy cập được `http://localhost:9292` và database healthy |
| Consumer test tạo pact | Pact file có checkout-service và pricing-service |
| Consumer pact được publish | Broker hiển thị consumer version và branch |
| Provider state hoạt động | Handler được gọi và fixture assertion PASS |
| Provider verification chạy HTTP thật | Request đến Spring pricing application |
| Verification result được publish | Broker hiển thị result gắn provider version |
| Matrix có thể đọc | Thấy cặp consumer/provider version và trạng thái |
| Breaking change được phát hiện | Có một verification FAIL có chủ đích |
| Version truy vết được | Pact/result gắn commit SHA và branch |
| Deployment gate có dữ liệu | can-i-deploy dùng deployment records phù hợp |

Nếu chỉ khởi động Broker và publish pact nhưng chưa chạy provider verification, lab mới hoàn thành phần registry, chưa hoàn thành luồng contract verification hai phía.

## 24. Checklist vận hành

- [ ] Pact Broker image và PostgreSQL image được pin.
- [ ] Broker chỉ bind loopback cho lab local.
- [ ] Database volume được giữ khi cần lịch sử.
- [ ] Consumer/provider pacticipant names nhất quán.
- [ ] Pact JVM consumer/provider versions tương thích.
- [ ] Consumer test gọi client thật của checkout qua Pact mock server.
- [ ] Pact file có đúng request, response và provider state.
- [ ] Consumer version là commit/build identity bất biến.
- [ ] Pact được publish thành công lên Broker.
- [ ] Provider verifier tải đúng pact/branch/consumer version.
- [ ] Provider test gọi pricing application thật qua HTTP.
- [ ] State handler khớp chính xác tên state trong pact.
- [ ] Fixture được assert và commit trước request.
- [ ] Provider version được gắn với verification result.
- [ ] `publishResults` được bật và Broker nhận kết quả.
- [ ] PASS, FAIL và UNKNOWN được phân biệt.
- [ ] can-i-deploy chỉ chạy khi có verification/deployment evidence phù hợp.
- [ ] Không ghi deployment record giả như thể ứng dụng đã deploy thật.
- [ ] Không publish secrets hoặc dữ liệu production vào pact.
- [ ] Reset volume chỉ khi chấp nhận xóa lịch sử Broker.

**Kết luận:** lab hoàn chỉnh khi `checkout-service` tạo và publish pact, `pricing-service` tải đúng pact từ Broker, chuẩn bị provider state, xác minh request trên ứng dụng Spring thật và publish verification result gắn với provider version. Pact Broker local là nơi lưu và kết nối các bằng chứng giữa hai ứng dụng; nó không thay thế test runner hay tự suy ra deployment. Khi version bất biến, branch metadata và deployment records được quản lý đúng, nhóm có thể đọc compatibility matrix, phát hiện breaking changes và dùng kết quả Pact làm một gate có thể truy vết trong CI/CD.
