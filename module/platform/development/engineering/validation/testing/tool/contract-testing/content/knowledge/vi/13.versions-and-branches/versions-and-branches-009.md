# Quy tắc phiên bản khi build lại cùng mã nguồn

Một pipeline có thể build `checkout-service` hai lần từ **cùng một Git commit** nhưng tạo ra hai JAR khác nhau. Cũng có thể build hai lần ra đúng cùng image digest, chỉ vì lần chạy trước bị mất kết nối với Pact Broker nên cần chạy lại bước publish. Trong cả hai trường hợp, nếu máy CI dùng commit SHA làm application version, Pact Broker có thể nhìn thấy cùng một tên version — trong khi **ý nghĩa của version đó** không hẳn giống nhau.

Ngược lại, một đội khác luôn gắn application version bằng CI run ID. Mỗi lần rerun tạo một version mới, dù source, binary và hợp đồng đều không thay đổi. Cách này không nhất thiết sai, nhưng làm ma trận tương thích, lịch sử deployment và số lượng kết quả verification phình ra nếu không có quy tắc rõ ràng.

Bài thuộc chương **Phiên bản và nhánh**, trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` về kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Mục tiêu là trả lời có căn cứ:

- Khi build lại **đúng cùng mã nguồn**, có nên tạo application version mới không?
- Khi nào **commit SHA** đủ làm version, khi nào phải gắn thêm **build ID** hoặc artifact digest?
- Một pact không đổi có đồng nghĩa không cần provider verification nữa không?
- Khi chỉ chạy lại pipeline, nên publish pact hoặc verification result như thế nào?
- Khi promotion cùng artifact từ staging sang production, có nên rebuild rồi đổi version?
- Làm sao để `can-i-deploy` đối chiếu đúng các phiên bản đang thực sự chạy?

**Nguyên tắc xuyên suốt:** application version phải nhận diện **đúng một bản ứng dụng có thể truy vết và triển khai**, không phải chỉ là nhãn tùy tiện cho lần chạy CI. **Pact content** và **verification result** là hai trục khác, không được nhập chung với application version.

## 1. Tại sao build lại cùng mã nguồn là vấn đề của contract testing?

Giả sử consumer `checkout-service` được build từ commit `a1b2c3`:

```text
Git commit:              a1b2c3
CI run:                  1001
Application version:     a1b2c3
Artifact:                checkout.jar
Pact content:            A
Provider:                pricing-service
```

Ngày hôm sau, nhóm rerun cùng commit:

```text
Git commit:              a1b2c3
CI run:                  1002
Application version:     a1b2c3
Artifact:                checkout.jar
Pact content:            A
```

Nếu hai artifact thực sự giống nhau, cùng cách cấu hình và cùng pact, việc giữ version có thể là **tái sử dụng đúng một application artifact identity**. Nhưng nếu lần sau dùng JDK khác, resolved dependency khác hoặc profile build khác, ứng dụng có thể gửi HTTP request khác mặc dù Git SHA không đổi. Khi đó dùng lại cùng version sẽ làm mất khả năng phân biệt hai artifact.

Điều Pact Broker cần không phải mọi lần CI đều có tên mới, mà là các liên kết đáng tin cậy:

1. Consumer application version nào dùng pact nào?
2. Provider application version nào đã verify pact đó?
3. Version cụ thể nào đã triển khai vào môi trường mục tiêu?
4. Nếu thực hiện rollback hoặc promote, compatibility evidence của version đó còn đúng không?

**Không phân biệt được các đối tượng này sẽ tạo kết quả deploy sai dù tất cả bước lẻ đều “xanh”.**

## 2. Năm định danh độc lập cần hiểu

| Định danh | Câu hỏi nó trả lời | Ví dụ | Có phải version ứng dụng trên Pact Broker? |
|---|---|---|---|
| **Source revision** | Mã nguồn từ commit nào? | `a1b2c3` | Có thể dùng, nếu đủ xác định artifact |
| **Build execution** | Pipeline chạy lần nào? | `run-1002-attempt-2` | Không bắt buộc; hữu ích cho trace |
| **Artifact identity** | Binary/container bytes nào được triển khai? | `sha256:9b8e...` | Có thể làm nguồn gốc version hoặc metadata |
| **Application version** | Bản ứng dụng bất biến nào? | `a1b2c3-b1002` | **Có** |
| **Pact content identity** | Tập expectations nào? | `Pact A` | **Không**, đây là nội dung hợp đồng |

Ngoài năm định danh này còn có **branch**, **environment**, **deployment event** và **provider verification result**. Mỗi thứ có vai trò riêng.

Ví dụ:

```text
Consumer app version: checkout@a1b2c3-b1002
Pact content:         A
Provider app version: pricing@f4e5d6-b2030
Verification:         PASS for A against pricing@f4e5d6-b2030
Environment:          production
Deployment:           checkout@a1b2c3-b1002 deployed
```

Đó là dữ liệu mà hệ thống tương thích cần. Một số workflow của Pact Broker có thể tái sử dụng bằng chứng cho pact content giống nhau, nhưng **không được tự gán PASS** cho một application version khác khi chưa có evidence hợp lệ theo Broker và quy trình.

### 2.1. Build ID không phải pact version

`run-1002` thể hiện một lần pipeline chạy, còn pact A mô tả điều consumer cần ở provider. Một build mới có thể sinh **cùng pact A**, trong khi một thay đổi DSL/matcher có thể làm pact đổi mà logic production chưa đổi.

Cần giữ riêng:

- Application version: gắn với build/artifact.
- Pact content: gắn với hợp đồng consumer-provider.
- Verification result: gắn với kết quả kiểm chứng một pact và provider version.
- CI run ID: gắn với lần thực thi để debug khi có sự cố.

### 2.2. Pact specification version là trục khác nữa

Pact specification V3/V4 nói về **định dạng và tính năng của Pact file**, không phải version của `checkout-service` hay phiên bản nghiệp vụ của HTTP API. Nâng Pact JVM có thể đổi representation của pact file nhưng không nhất thiết làm thay đổi ý nghĩa giao tiếp. Không dùng Pact specification version làm application version.

## 3. Bốn trường hợp build lại: chính sách không thể giống nhau

| Source code | Artifact bytes/hành vi | Pact content | Cách định danh hợp lý |
|---|---|---|---|
| Giống nhau | **Giống nhau** | Giống | Có thể giữ application version cũ nếu version đại diện artifact bất biến; CI run mới chỉ là attempt |
| Giống nhau | **Khác nhau** | Giống | Nên có application version khác cho artifact khác; cần verification phù hợp |
| Giống nhau | Giống nhau | **Khác nhau** | Nghi pact generation/test input không ổn định hoặc test/tool thay; điều tra trước khi publish |
| Giống nhau | **Khác nhau** | **Khác nhau** | Version mới và pact mới; xác định nguyên nhân build environment/config/dependencies |
| Khác nhau | Giống về giao tiếp | Giống | Version mới nếu bản ứng dụng mới, pact content có thể giữ |
| Khác nhau | Khác về giao tiếp | Khác | Version mới, pact mới, cần provider verification |

“Hành vi giống” là đánh giá rộng hơn **hash bytes giống**. Hai JAR khác bytes do timestamp embedded có thể chạy như nhau, nhưng nếu chính sách version định danh artifact bytes thì vẫn không nên âm thầm gộp chúng thành một version. Ngược lại, **cùng bytes không bảo đảm mọi hành vi runtime giống nhau** nếu feature flag, cấu hình, secret, database schema hoặc dependency bên ngoài khác.

### 3.1. Quy tắc quan trọng nhất

**Không được dùng cùng một application version để chỉ hai artifact mà bạn không thể chứng minh tương đương theo chính sách định danh của đội.**

Có hai thiết kế hợp lệ nhưng cần chọn và áp dụng nhất quán:

- **Version theo source revision:** dùng commit SHA **chỉ khi** build có khả năng tái lập hoặc mọi artifact được promote từ một build đã chọn; Git SHA đủ để lần theo artifact duy nhất.
- **Version theo build artifact:** dùng Git SHA + unique build ID hoặc digest; mỗi artifact/build có định danh riêng, dù source không đổi.

Đừng dùng commit SHA một mình theo thói quen nếu dependency hoặc packaging có thể làm hai build khác nhau từ một commit.

## 4. Hai chiến lược version hóa phổ biến

### 4.1. Chiến lược A — source-based immutable version

Ví dụ:

```text
APP_VERSION=a1b2c3
SOURCE_COMMIT=a1b2c3
ARTIFACT_DIGEST=sha256:9b8e...
```

Ưu điểm:

- Dễ liên hệ từ Pact Broker đến commit.
- Build retry cùng source có thể dùng lại version.
- Số version gọn nếu thực sự chỉ một artifact được tạo từ mỗi commit.

Điều kiện bắt buộc để đáng tin:

1. Dependency được khóa/pin, không resolution ngầm gây khác artifact.
2. Build environment, JDK, compiler, plugin và source của generator được quản lý.
3. Artifact được **lưu, promote và triển khai lại**, thay vì rebuild không kiểm soát ở từng môi trường.
4. Có artifact digest và lưu được mapping version → artifact.
5. Khi bản build khác xuất hiện từ cùng commit, pipeline **không âm thầm thay artifact** gắn với version cũ.

Không thể đáp ứng các điều kiện này thì commit SHA đơn lẻ không phải identity đủ mạnh.

### 4.2. Chiến lược B — build-based immutable version

Ví dụ:

```text
SOURCE_COMMIT=a1b2c3
BUILD_RUN=1002
APP_VERSION=a1b2c3-b1002
ARTIFACT_DIGEST=sha256:c0de...
```

Ưu điểm:

- Mỗi artifact mới có version riêng khi nguồn build thay đổi.
- Dễ đối chiếu với CI run, SBOM, image digest và provenance.
- Không bị nhập nhằng khi build lại cùng source với JDK hoặc dependency mới.

Đánh đổi:

- Rerun có thể tạo rất nhiều application versions nếu mỗi attempt được gắn số mới.
- Broker có thể nhận nhiều versions gắn với cùng pact content.
- Cần quy tắc promote/record deployment rõ để không lẫn các lần retry.

**Không có quy tắc chung rằng “Pact Broker bắt buộc version khác mỗi lần CI chạy”**. Cần định nghĩa identity mà application version đại diện. Nếu đội đã chọn version theo artifact, cùng một artifact promote qua nhiều môi trường **giữ một version**; đừng tạo version mới cho từng environment.

### 4.3. Đề xuất thực hành dễ vận hành

Với Java/Spring CI hiện đại, cách bền vững là:

- Dùng một version **bất biến và duy nhất cho từng build artifact được chấp nhận để deploy**.
- Lưu `sourceSha`, `buildId`, `artifactDigest` dưới dạng metadata build/provenance.
- Dùng chính version đó khi consumer publish pact, provider publish verification và ghi deployment.
- Với retry của **cùng artifact bất biến**, giữ version; chỉ thay CI attempt ID.
- Với rebuild làm ra **artifact khác**, phát hành version khác theo policy đã chọn.

Cách này giúp tránh gộp hai binary vào một identity, đồng thời không nhân version vô ích chỉ vì retry publish.

## 5. Tại sao cùng Git SHA vẫn tạo ra artifact khác?

Trong Java/Spring, một lệnh `mvn package` hoặc `gradle bootJar` có thể phụ thuộc nhiều đầu vào hơn source code:

| Nguồn biến động | Ví dụ | Tác động tiềm năng |
|---|---|---|
| Dependency không khóa | Version range, `SNAPSHOT` thay đổi | Thư viện client/serializer khác |
| Plugin/build tool thay | Maven plugin/Gradle wrapper/JDK | Bytecode hoặc packaging khác |
| Build profile | `dev` vs `prod` | Bean/config/feature flags đóng gói khác |
| Generated sources | OpenAPI client generator, annotation processor | DTO và HTTP adapter đổi |
| Timestamp/build metadata | Manifest `Build-Time`, archive timestamps | Digest khác dù behavior có thể giống |
| Resource injection | Hostname, branch, env var, secrets | Runtime behavior hoặc cấu hình khác |
| Base Docker image | Image tag được cập nhật nhưng không pin digest | OS/JRE/runtime khác |
| Compiler/JDK | `javac` khác version/flags | Bytecode/serialization behavior khác |
| Artifact packaging | Layer order, buildpacks, reproducibility flags | Image digest khác |

Điều nguy hiểm nhất với contract testing là các thay đổi **có thể ảnh hưởng giao tiếp**:

- Jackson/HTTP client dependency đổi khiến JSON field type khác.
- OpenAPI generator đổi tên field hoặc query encoding.
- Spring Boot nâng version làm validation/exception mapping khác.
- Feature flag đóng gói hoặc profile mặc định đổi endpoint behavior.
- HTTP client interceptor bị thêm/bỏ header.
- Consumer serializer khác khiến pact consumer test không còn phản ánh production.

Vì vậy, khi rebuild cùng SHA, ít nhất cần biết **artifact có thực sự giống hay không**, và nếu khác, những đầu vào nào đã thay đổi.

### 5.1. Reproducible build là gì?

Một *reproducible build* cố gắng bảo đảm cùng những đầu vào được khai báo cho ra cùng output, bất kể lần chạy. Với Java, điều này có thể đòi:

- Pin JDK distribution và version.
- Pin Maven/Gradle wrapper và plugins.
- Dùng lockfile hoặc dependency verification phù hợp.
- Cố định nguồn artifact repositories và generated sources.
- Chuẩn hóa timestamp, archive ordering và metadata.
- Tránh embed random values vào package.
- Lưu SBOM/provenance và checksum.

**Reproducibility giúp dùng SHA nguồn làm version đáng tin hơn**, nhưng không tự thay Pact provider verification. Bản ứng dụng vẫn cần được kiểm tra tương thích với contracts đang được hỗ trợ.

## 6. Đừng dùng application version làm nhãn cho môi trường hoặc nhánh

Các chuỗi sau **không phù hợp** làm version bất biến:

```text
main
develop
production
latest
1.0.0-SNAPSHOT   (nếu bị dùng lại cho nhiều artifact)
checkout-dev
```

Lý do:

- `main` có thể trỏ tới các commit khác nhau theo thời gian.
- `production` là môi trường, không phải một artifact.
- `latest` là mutable tag.
- `SNAPSHOT` có thể là artifact thay đổi theo lần publish.
- Một release tag bị force-move làm mất định danh lịch sử.

Đúng hơn:

```text
application version: a1b2c3-b1002
branch: main
environment: production
artifact digest: sha256:c0de...
```

Pact Broker sử dụng branch để **chọn versions/pacts liên quan**; dùng environment/deployment data để hiểu version đang chạy. Các metadata này **không thay thế** application version.

### 6.1. Cùng commit trên hai branch

Một Git commit có thể hiện diện ở `main` và `release/2.1`. Nếu cả hai tham chiếu **cùng artifact bất biến**, có thể là cùng application version với branch/source metadata theo chính sách. Nếu mỗi branch có build configuration khác dẫn đến artifact khác, cần định danh version khác.

Đừng tự thêm tên branch vào version chỉ để đảm bảo uniqueness trong khi branch đã có field riêng; nhưng nếu pipeline tạo hai artifact khác nhau từ một commit, cần một identity phân biệt được chúng. Chính artifact và cách vận hành quyết định.

## 7. Consumer publish pact khi rebuild cùng source

Pact consumer test sinh ra nội dung hợp đồng từ **adapter consumer thực sự dùng**. Ví dụ `checkout-service` gọi `pricing-service`:

```java
record QuoteRequest(String sku, int quantity) {}

record QuoteResponse(
    String quoteId,
    BigDecimal amount,
    String currency
) {}

final class PricingClient {
    private final RestClient http;

    PricingClient(String baseUrl) {
        this.http = RestClient.create(baseUrl);
    }

    QuoteResponse quote(QuoteRequest request) {
        return http.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

Với Spring Framework 6.1+ và Pact JVM JUnit 5, consumer Pact test có thể khai báo interaction:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class PricingClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact quotePact(PactDslWithProvider p) {
        return p
            .given("SKU-42 is quotable")
            .uponReceiving("checkout requests a quote")
            .path("/v1/quotes")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-42")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringMatcher(
                    "quoteId",
                    "^Q-[0-9]+$",
                    "Q-100"
                )
                .numberType("amount", 250000)
                .stringValue("currency", "VND"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "quotePact")
    void realAdapterSendsContractRequest(MockServer server) {
        PricingClient client = new PricingClient(server.getUrl());

        QuoteResponse actual = client.quote(
            new QuoteRequest("SKU-42", 2)
        );

        assertEquals("VND", actual.currency());
    }
}
```

Đây là ví dụ khái niệm; imports/dependencies, matcher overload và Pact JVM version cần khớp project. `integerType("quantity", 2)` bảo vệ kiểu, không khẳng định chính xác quantity 2 trong mọi trường hợp. Nếu interaction cần exact 2, dùng matcher tương ứng.

### 7.1. Kịch bản build retry, pact không thay đổi

Nếu chạy hai lần từ **cùng artifact** với cùng generated pact, nên giữ các quan hệ:

```text
checkout app version: a1b2c3-b1002
Pact content:         A
CI execution:         run-1002, attempt-1
CI execution retry:   run-1002, attempt-2
```

Bước publish có thể được retry theo cơ chế idempotent của workflow, nhưng phải đảm bảo **cùng version không gắn với pact khác**. Không phát sinh version mới chỉ vì một request mạng tới Broker timeout, nếu artifact đã được định danh cố định và không đổi.

### 7.2. Rebuild ra binary khác nhưng pact vẫn giống

```text
checkout@a1b2c3-b1002 -> Pact A, image digest D1
checkout@a1b2c3-b1011 -> Pact A, image digest D2
```

Dù A giống nhau, `b1011` là artifact mới. Hai versions **có thể cùng yêu cầu một pact**, nhưng vẫn phải được ghi nhận riêng vì deployment/version tracking và code provenance khác nhau.

Pact Broker có thể nhận diện nội dung chung; việc tái sử dụng verification evidence và mức cần chạy lại do Broker/verifier/selector policy quyết định. Không tự tạo kết quả PASS mới bằng cách copy log của build cũ.

## 8. Pact content phải ổn định khi code không đổi

Một vấn đề đặc biệt nguy hiểm là pact được sinh khác mỗi lần chạy dù consumer và API expectation không thay đổi.

### 8.1. Thí dụ sai: giá trị mẫu ngẫu nhiên

```java
new PactDslJsonBody()
    .stringMatcher(
        "quoteId",
        "^Q-[0-9]+$",
        "Q-" + System.nanoTime()
    );
```

Mỗi lần chạy, ví dụ `quoteId` khác nhau. Matching rule regex vẫn như cũ, nhưng **pact file content có thể thay đổi**.

Khi đó:

- Broker có thể ghi nhận nội dung pact khác dù semantics của matcher gần giống.
- Lịch sử pact trở nên nhiễu.
- Một lần CI retry cùng application version có thể tạo pact không đồng nhất.
- Developer khó phân biệt contract change có ý nghĩa và test data fluctuation.

**Cách sửa:** ví dụ cố định, matcher đúng bản chất dữ liệu động:

```java
new PactDslJsonBody()
    .stringMatcher(
        "quoteId",
        "^Q-[0-9]+$",
        "Q-100"
    );
```

### 8.2. Những nguồn làm pact thay đổi ngẫu nhiên

- `UUID.randomUUID()` tạo expected body.
- `Instant.now()` được nhét vào example.
- Map/set không có thứ tự xác định làm xuất pact artifact khác.
- Test chạy phụ thuộc timezone/locale/mặc định của CI.
- Tạo file Pact từ test suite trước đó chưa được dọn đúng.
- Pact JVM/library version bị resolve trôi.
- Một test thất bại làm thiếu interaction trong output artifact.
- Test DSL conditionally tạo interaction tùy environment variable.

Phải **đọc pact artifact được sinh** khi thấy content khác; đừng chỉ dựa trên việc mã trong IDE “không đổi”.

### 8.3. Contract diff và semantic diff khác nhau

Chỉnh example `Q-100` thành `Q-200` dưới một regex hợp lệ có thể thay bytes nhưng không đổi tập giá trị provider được phép trả. Ngược lại, đổi `stringValue("currency", "VND")` thành `stringType("currency", "VND")` có thể nới hợp đồng rất nhiều dù example vẫn là `VND`.

Khi build lại cùng source, so sánh:

1. Interactions mới/mất?
2. Request path/method/query/header/body thay?
3. Response status/body thay?
4. Matching rules đổi?
5. Example hoặc metadata thay mà không thay nghĩa?
6. Pact specification/runtime toolchain khác?

Nếu cùng application version sinh pact khác, **không publish đè** như một thao tác bình thường. Phải xác định liệu build identity bị dùng sai hay pact generation không xác định.

## 9. Version và pact được publish khác nhau như thế nào?

Consumer publish kết quả pact test với một **consumer application version**.

Ví dụ mô tả (không chạy trong bài):

```bash
export PACT_BROKER_BASE_URL="https://pact-broker.example.test"
export PACT_BROKER_TOKEN="<CI_SECRET>"

export APP_VERSION="a1b2c3-b1002"
export APP_BRANCH="main"

pact-broker publish ./pacts \
  --consumer-app-version "$APP_VERSION" \
  --branch "$APP_BRANCH"
```

Lưu ý:

- `./pacts` phải đến từ consumer Pact tests của **build được định danh**.
- `APP_VERSION` phải map tới một artifact có thể deploy.
- `APP_BRANCH` là branch metadata; không dùng `main` làm version.
- Token là secret của CI; không hardcode giá trị thật hoặc in ra log.
- CLI options và cách set auth biến môi trường phụ thuộc version Pact CLI/Broker thực tế.

Một workflow tốt còn lưu:

```text
Application version
Source commit
Build ID + attempt ID
Artifact checksum/digest
Pact artifact checksum
Pact Broker publication result
CI job URL
Timestamp / provenance
```

Dùng dữ liệu này để xác minh rằng **cùng version không vô tình được publish với pact không tương ứng**.

### 9.1. Publish retry khác rebuild

**Publish retry:**

```text
Artifact D1 đã có, Pact A đã sinh
-> publish request timeout
-> retry gửi lại Pact A + app version V1
```

Có thể giữ version V1. Đây là retry hoạt động mạng, **không phải bản ứng dụng mới**.

**Rebuild:**

```text
Run lại compile/package từ source a1b2c3
-> artifact digest D2 khác D1
-> Pact A có thể giữ nguyên
```

Cần cân nhắc version mới V2 cho D2, hoặc quy trình buộc phát lại D1 nếu đội muốn giữ source-based version V1. Không được coi hai tình huống tương đương chỉ vì source SHA giống nhau.

## 10. Provider verification cũng phải định danh đúng build

Provider `pricing-service` verify pact từ Broker bằng code/HTTP target của mình. Một skeleton Java/Spring:

```java
@Provider("pricing-service")
@PactBroker(
    url = "https://pact-broker.example.test"
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    PricingContractFixtures fixtures;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @State("SKU-42 is quotable")
    void quotableSku() {
        fixtures.prepareQuotableSku("SKU-42");
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Ví dụ là skeleton định hướng. Ở dự án thực phải thêm imports, test profile, xác thực Broker, selectors, fixture và config publish results theo **Pact JVM version** đang dùng.

Nếu provider có:

```text
Source commit:          f9e8d7
Build 201:              pricing@f9e8d7-b201, digest P1
Build 202:              pricing@f9e8d7-b202, digest P2
Pact content selected:  A
```

Thì kết quả `pricing@f9e8d7-b201 PASS A` **không tự động chứng minh** `pricing@f9e8d7-b202 PASS A` nếu P2 có thể khác behavior. Provider code có thể bị ảnh hưởng bởi dependency/Jackson version mới dù source không đổi.

### 10.1. Cần publish verification result với provider version

Ý tưởng pipeline:

```text
Provider artifact P2
    -> start provider with controlled test configuration
    -> verify selected consumer pacts
    -> publish result with provider app version V2
    -> compatibility gate checks V2 against deployed consumers
```

Với Pact JVM, thường có các cấu hình cho phép publish verification results và đặt provider version/branch, ví dụ các property thuộc nhóm `pact.verifier.publishResults`, `pact.provider.version`. Tên, cách set và đặc tính branch metadata phải kiểm tra với **bản Pact JVM** đang ghim. Không copy thông số từ một bản tài liệu không khớp dự án rồi giả định result đã được publish.

### 10.2. Re-run verification trên cùng artifact

Một lần provider verification fail do Broker timeout, test database không sẵn sàng hoặc job bị hủy trước khi publish: có thể **chạy lại trên cùng artifact P2** với cùng provider application version V2. Mỗi attempt có log khác, nhưng version nhận diện artifact không đổi.

Trái lại, nếu cần **rebuild lại provider** và ra artifact P3 khác P2, phải xem P3 là một artifact mới theo version policy. Không gắn kết quả chạy trên P3 cho version P2.

## 11. Kết quả PASS không chỉ phụ thuộc version

Một provider binary không chạy trong chân không. Test target còn phụ thuộc vào:

- Spring profile và feature flags.
- Database state và schema version.
- External service test doubles.
- System clock/timezone.
- Security config.
- Pact selectors và bộ contract được lấy.
- Pact verifier/runtime version.
- Container/configuration của CI.

Vì vậy, nếu cùng artifact được verify hai lần mà kết quả khác nhau, cần xem đây là:

1. **Lỗi hạ tầng:** broker, database test, network.
2. **Fixture không xác định:** provider state có dữ liệu lệch.
3. **Config khác:** test profile hoặc feature flag khác.
4. **Thay đổi tool:** Pact JVM/serializer khác.
5. **Nondeterministic product behavior:** race condition, time dependency.

**Application version identity là điều kiện cần cho truy vết, không phải bằng chứng đầy đủ của mọi biến thiên runtime**. Nên lưu test configuration và build provenance, đồng thời cố định môi trường verification.

### 11.1. Khi nào rerun PASS không nên xóa dấu vết FAIL?

Nếu attempt 1 fail thật vì provider trả `500`, attempt 2 pass do fixture tự nhiên khác, đó là tín hiệu flaky; không được chỉ nhìn trạng thái cuối và xóa log trước. Điều tra để phân loại mismatch/hạ tầng, giữ kết quả truy vết và đảm bảo pipeline đưa ra quyết định trên **verification result đáng tin**.

Không thay matcher để chữa một lỗi do state setup thiếu dữ liệu.

## 12. Compatibility matrix liên kết version với pact content

Giả sử consumer có hai lần build cùng source:

| Consumer application version | Source | Artifact | Pact content |
|---|---|---|---|
| `checkout@a1b2c3-b1001` | `a1b2c3` | D1 | A |
| `checkout@a1b2c3-b1002` | `a1b2c3` | D2 | A |
| `checkout@a1b2c3-b1003` | `a1b2c3` | D3 | B |

Và provider có:

| Provider version | Artifact | Verify A | Verify B |
|---|---|---|---|
| `pricing@p201` | P1 | PASS | FAIL |
| `pricing@p202` | P2 | PASS | PASS |
| `pricing@p203` | P3 | Chưa có evidence | Chưa có evidence |

Đây là bảng **minh họa**, không phải kết quả lấy từ Broker.

- `checkout b1001` và `b1002` là hai application versions nhưng có thể cùng contract A.
- `checkout b1003` sinh B dù source vẫn `a1b2c3`: cần điều tra vì sao cùng source lại có pact khác.
- `pricing p202` đáp ứng A và B.
- `pricing p203` chưa có kết quả; **không tự gán PASS** từ p202, dù p203 chỉ là rebuild.

### 12.1. Đừng nhân verification result bằng tay

Pact Broker có cơ chế quản lý nội dung pact, version associations và verification results. Những tối ưu như nhận diện cùng nội dung hoặc tránh verify không cần thiết phụ thuộc version và chính sách Broker/verifier. Không dùng script riêng để viết “PASS cho mọi consumer version dùng cùng SHA” chỉ vì tiện.

Hãy dùng **compatibility evidence mà Broker thực sự có**, các selectors đã cấu hình và `can-i-deploy` để quyết định. Nếu hệ thống báo thiếu verification, cần xác định thiếu dữ liệu ở đâu thay vì tự gán pass.

### 12.2. Nội dung pact đổi không nhất thiết phá vỡ tương thích

Pact B có thể chỉ thêm một field provider vốn đã trả. Trong trường hợp đó provider p202 có thể pass ngay. Ngược lại, Pact A có thể bị sinh thiếu một ràng buộc mà consumer thật cần, nên việc A pass không chứng minh hệ thống đầy đủ. Test consumer phải bảo vệ đúng dependency thực.

## 13. Branch, merge và rebuild: chính sách nào là đúng?

Một source commit `a1b2c3` có thể được build ở nhiều tình huống:

- Pull request branch `feature/checkout`.
- Sau khi merge vào `main` (nếu merge fast-forward giữ commit).
- Release branch `release/2.5`.
- Scheduled rebuild để cập nhật base image/JDK security fixes.
- Retry do CI outage.

Bảng quyết định:

| Tình huống | Version mới? | Pact mới? | Điều cần làm |
|---|---|---|---|
| Rerun publish cùng pact/artifact | Thường không | Không | Giữ version, log attempt mới |
| Rerun tests trên cùng artifact | Thường không | Không nếu deterministic | Đánh giá result, không thay identity |
| Rebuild ra artifact cùng digest | Có thể giữ version nếu policy identity theo artifact | Không nếu cùng generator/input | So sánh provenance và mapping |
| Rebuild ra artifact khác digest | Thường có | Tùy | Dùng identity khác, verify ảnh hưởng |
| Merge tạo commit mới và build artifact mới | Có | Có thể không | Publish app version mới, pact có thể giống |
| Chỉ thay branch metadata cho cùng version | Không nhất thiết | Không | Cập nhật association theo workflow hỗ trợ |
| Scheduled dependency/base-image rebuild | Thường có | Có thể không | Version mới, test/verify đúng artifact |
| Deploy chính artifact staging sang production | **Không** | **Không** | Record deployment cùng version tại environment mới |

**Không nên dùng tên branch làm version**, vì branch là con trỏ thay đổi theo thời gian. Một version phải bất biến và có thể liên kết tới artifact cụ thể.

### 13.1. Merge làm commit SHA đổi nhưng pact không đổi

Ví dụ:

```text
feature commit: f123
main merge commit: m456
Pact content: A ở cả hai
```

Đây là tình huống bình thường. Hai application builds có thể khác version theo source/build policy, trong khi pact A giữ nguyên. Không cần cố tạo một “contract version 2” chỉ vì merge commit tăng.

### 13.2. Mọi branch đều cùng app version thì sao?

Nếu CI publish pact từ mọi branch dùng đúng SHA ngắn `a1b2c3`, có thể xảy ra đụng tên version nếu thiếu tính duy nhất, chẳng hạn SHA rút gọn hoặc build khác. Nên dùng SHA đủ dài hoặc xây dựng version collision-resistant, cộng với build identity nếu cần. Branch metadata dùng riêng để Broker chọn pact theo nhánh.

## 14. Promotion từ staging sang production: build once, deploy many

Một mô hình triển khai nên tránh rebuild khi đổi environment:

```mermaid
flowchart LR
    S[Source commit a1b2c3] --> B[Build once -> artifact D1]
    B --> V[App version V1]
    V --> T[Deploy to test]
    T --> G[Compatibility check]
    G --> U[Deploy SAME D1 to staging]
    U --> P[Deploy SAME D1 to production]
    P --> R[Record deployment V1]
```

Lợi ích:

- `V1` luôn chỉ artifact `D1`.
- Kết quả Pact consumer/provider verification và security scanning có thể truy vết tới cùng build.
- Không có “artifact production” vô tình được rebuild với dependency khác.
- Rollback thực hiện bằng cách triển khai lại artifact/version cũ.

### 14.1. Nếu mỗi môi trường bắt buộc rebuild riêng?

Nếu build lại tạo artifact khác (`D2`), đó là **bản ứng dụng khác** theo artifact-based version policy; không nên nói “đã test D1 nên production D2 chắc chắn tương đương”.

Nếu config được externalize và dùng chung binary D1, vẫn phải kiểm tra **environment-specific behavior**: feature flags, URL downstream, auth, schema... có thể làm hành vi khác. Same binary/digest là nền tảng tốt để trace, không thay smoke/integration check theo môi trường.

### 14.2. Có nên ghi phiên bản mới khi redeploy cùng artifact?

Không. Một deployment event mới có thể deploy lại **cùng app version V1**. Điều cần cập nhật là metadata môi trường: deployment nào, khi nào, version nào. Đừng tạo `V1-prod-2` như một “application version” chỉ vì deploy lần thứ hai nếu bytes/hành vi được định danh vẫn là V1.

## 15. `can-i-deploy` và record-deployment không dùng CI run ID tùy ý

Ví dụ dùng Pact Broker CLI:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$APP_VERSION" \
  --to-environment production
```

Sau deploy thành công:

```bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$APP_VERSION" \
  --environment production
```

Cú pháp minh họa, phải đối chiếu CLI/Broker version đang dùng và chọn đúng workflow environment/deployment hoặc release. Để check có ý nghĩa, Broker cần có dữ liệu phiên bản đang chạy, pact liên quan và verification results tương thích.

### 15.1. Khi CI retry bước deploy

Giả sử deployment step retry vì orchestration timeout:

```text
Build artifact: D1
Application version: V1
Deployment attempt: attempt-1 -> timeout
Deployment retry: attempt-2 -> success
```

Không tạo V2 cho retry. Bước record deployment sau khi có bằng chứng deploy thành công nên ghi **V1**. Nếu attempt-1 thực sự đã deploy nhưng mất acknowledgement, cần xác minh trạng thái deployment trước khi ghi trùng hoặc rollback tùy quy trình; không suy ra deploy chưa xảy ra chỉ vì HTTP client timeout.

### 15.2. Không lấy kết quả can-i-deploy của version khác

`can-i-deploy` cho V1 không tự chứng minh V2 được deploy, dù V2 có cùng source SHA. Nếu V2 là artifact khác và mang version riêng, phải kiểm tra V2 với các consumer/provider đang triển khai và record deployment đúng V2.

## 16. Một CI workflow mẫu có phiên bản minh bạch

Đây là **sơ đồ quy trình**, không phải script được chạy trong bài:

```mermaid
flowchart TD
    A[Checkout source commit] --> B[Build immutable artifact]
    B --> C[Assign APP_VERSION and digest]
    C --> D[Run Pact consumer tests using real HTTP adapter]
    D --> E{Pact generated consistently?}
    E -->|No| F[Stop: investigate pact instability]
    E -->|Yes| G[Publish Pact + consumer app version + branch]
    G --> H[Provider verification against selected pact]
    H --> I[Publish result + provider app version]
    I --> J[can-i-deploy for target environment]
    J --> K{Compatible?}
    K -->|No / unknown| L[Hold deployment]
    K -->|Yes| M[Deploy exact artifact]
    M --> N[Record deployment same APP_VERSION]
```

Để xây dựng, phân biệt các biến:

```text
SOURCE_SHA        = a1b2c3
CI_BUILD_ID       = 1002
APP_VERSION       = a1b2c3-b1002
ARTIFACT_DIGEST   = sha256:c0de...
PACT_CONTENT_HASH = hash-of-generated-pact
BRANCH            = main
DEPLOY_ENV        = production
```

`PACT_CONTENT_HASH` ở đây là metadata nội bộ để diff/trace; **không tự thay thế** content identity/verification state mà Pact Broker quản lý. Nếu dùng một build ID làm version, cần giữ mapping tới source và artifact.

### 16.1. Pseudocode xác định version

```text
if previous immutable artifact is reused:
    use previously assigned APP_VERSION
    verify artifact digest equals recorded digest
else:
    build a new immutable artifact
    compute artifact digest
    assign a unique new APP_VERSION according to project policy
    store APP_VERSION -> source SHA, build ID, digest

run consumer Pact test from this build
validate generated pact is deterministic for the same inputs
publish pact for APP_VERSION
```

Đừng triển khai thuật toán này bằng cách “nếu SHA giống thì version giống” khi source hash không đủ để chứng minh artifact giống. Cần một registry/artifact repository hoặc CI provenance để làm nguồn sự thật.

### 16.2. Kiểm tra thông tin trong ứng dụng

Với Spring Boot, một ứng dụng có thể expose build info nội bộ và log metadata một cách an toàn:

```text
app.version: a1b2c3-b1002
build.sourceSha: a1b2c3
build.id: 1002
artifact.digest: sha256:c0de...
```

Không nhất thiết đưa toàn bộ vào public endpoint. Mục tiêu là hỗ trợ incident response: xác định deployed app version có tương ứng với Pact Broker verification record hay không. Không dùng version string chứa secret.

## 17. Spring Cloud Contract: stub artifact version cũng cần nhất quán

Spring Cloud Contract có thể tạo stubs và generated tests, thường publish stub JAR với Maven coordinates:

```text
groupId:    com.example
artifactId: pricing-service
version:    2.5.0
classifier: stubs
```

Đây là **version của artifact Maven/stub** trong workflow SCC, không đồng nghĩa application version trong Pact Broker. Nhưng nguyên tắc provenance giống nhau:

- Không dùng lại version release bất biến để publish **nội dung JAR khác**.
- Nếu build lại cùng source tạo stub khác, kiểm tra generator/dependency/contract input.
- Với `SNAPSHOT`, artifact có thể thay theo build; consumer tests cần biết đang tải stub build nào.
- Tránh cho consumer CI dùng “latest snapshot” không pin, khiến local và CI chạy với stub khác nhau.
- Đối chiếu generated provider tests với đúng phiên bản ứng dụng provider đang phát hành.

Vì thế, dù dùng Pact Broker hay Spring Cloud Contract, cần liên kết **artifact**, **contract content** và **application build** rõ ràng. Điểm khác là công cụ lưu trữ và cơ chế compatibility matrix; không suy Pact Broker tự hiểu Maven stub version hoặc ngược lại.

## 18. Những tình huống vận hành dễ sai

### 18.1. CI rerun cùng commit nhưng Pact Broker báo nội dung thay đổi

**Triệu chứng:** cùng version `a1b2c3`, pact A ở attempt trước và pact B ở attempt sau.

**Ưu tiên kiểm tra:**

- Pact examples có `UUID.randomUUID()`/`Instant.now()` không?
- Test suite có đang sinh cùng interaction set không?
- Pacts cũ còn sót trong output directory không?
- Pact JVM/spec version có khác nhau không?
- Build/test profile hay feature flags có đổi không?
- Hai artifact thực tế có giống checksum không?

**Quyết định:** nếu pact generation không xác định, sửa test/toolchain. Nếu artifact khác, gán đúng version theo chính sách. Không lặng lẽ publish B đè lên cùng application identity.

### 18.2. Same SHA, application behavior đổi vì dependency SNAPSHOT

**Triệu chứng:** rebuild cùng SHA, Jackson serialization đổi JSON number thành string; provider verification fail.

**Quyết định:** coi đây là artifact mới nếu bits/config khác; pin dependency và điều tra mismatch. Không tự dùng kết quả PASS của artifact cũ để cho phép triển khai artifact mới.

### 18.3. Rebuild không đổi artifact, nhưng CI sinh version mới mỗi retry

**Triệu chứng:** Broker có hàng chục application versions trỏ cùng artifact digest, cùng pact content.

**Quyết định:** xác nhận policy version theo run hay artifact. Nếu theo artifact, reuse version đã gắn D1 cho retry/promotion; nếu theo run, hiểu rằng có nhiều application identities và phải duy trì mapping đúng, không suy rằng mọi version tương đương do số run tăng.

### 18.4. Provider verification PASS local nhưng Broker không cho deploy

**Triệu chứng:** provider test pass, `can-i-deploy` báo missing/unknown verification.

**Kiểm tra:** result đã publish chưa, provider app version có đúng không, pact selectors/branch và target environment có đúng không, record-deployment có đủ không. Không đổi contract matcher để chữa lỗi metadata.

### 18.5. Cùng image digest nhưng production behavior khác staging

**Triệu chứng:** artifact giống nhau, nhưng production thiếu header do config filter/feature flag khác.

**Quyết định:** kiểm tra runtime configuration và smoke/integration tests theo môi trường. Identity đúng không đồng nghĩa mọi deployment cho cùng behavior nếu cấu hình khác.

### 18.6. Hai CI jobs publish khác pact dưới cùng consumer version

**Triệu chứng:** jobs ở hai branch cùng dùng `APP_VERSION=main` hoặc `APP_VERSION=1.0-SNAPSHOT`, nhưng source/pact khác.

**Quyết định:** dùng unique immutable application version, branch là metadata riêng; kiểm soát concurrency/publish order. Không xem job chạy sau là “bản mới nhất” của một version đã tái sử dụng.

### 18.7. Provider rebuild cùng source, consumer vẫn dùng pact cũ

**Triệu chứng:** producer/provider nhận build version mới dù các consumer không đổi.

**Quyết định:** verify provider build mới với pact của **các consumer đang cần hỗ trợ**. Pact cũ không đổi không làm provider mới miễn trừ kiểm tra tương thích.

### 18.8. Rollback về image cũ nhưng ghi version mới

**Triệu chứng:** production chạy lại artifact D1 của `V1` nhưng pipeline record `V3` theo CI run rollback.

**Quyết định:** record-deployment bằng **version thực sự của D1**. CI run rollback là một deployment attempt, không phải identity của binary đang chạy.

### 18.9. Pact content khác do thay đổi metadata, không phải interaction

**Triệu chứng:** upgrade tool làm pact JSON metadata khác nhưng provider vẫn thỏa cùng rules.

**Quyết định:** đọc matching rules/specification và effects, không chỉ diff text. Một thay đổi representation không nhất thiết phá API, nhưng vẫn phải có verification evidence hợp lệ cho generated contract theo workflow đã chọn.

### 18.10. Pending pact làm build xanh dù verification fail

**Triệu chứng:** CI job không fail do pending contract policy; đội tưởng provider mới đã đáp ứng pact.

**Quyết định:** phân biệt “build pipeline được phép tiếp tục” với “verification result PASS”. `can-i-deploy` vẫn phải kiểm tra compatibility thật với các version dự kiến triển khai.

## 19. Bài tập tình huống: sáu lần build của cùng một commit

`checkout-service` và `pricing-service` sử dụng Pact Broker. Có sáu sự kiện:

| Sự kiện | Git SHA | Binary digest | Pact content | Bối cảnh |
|---|---|---|---|---|
| E1 | `abc999` | D1 | A | Build và publish ban đầu |
| E2 | `abc999` | D1 | A | Retry publish sau timeout |
| E3 | `abc999` | D1 | A | Promote từ staging sang production |
| E4 | `abc999` | D2 | A | Rebuild vì base image mới |
| E5 | `abc999` | D2 | B | Rerun Pact test với `Instant.now()` trong example |
| E6 | `def000` | D3 | A | Refactor logging, không đổi HTTP |

Provider `pricing-service` hiện có:

```text
pricing@p10 -> verify Pact A PASS
pricing@p11 -> verify Pact A PASS
pricing@p11 -> verify Pact B not yet run
pricing@p12 -> no verification evidence
```

Giả sử production đang có `pricing@p11`, còn `pricing@p12` chuẩn bị triển khai.

### Câu hỏi

1. Với version policy dựa trên artifact identity, E1/E2/E3 có cần ba consumer app versions không? Vì sao?
2. E4 nên dùng application version của D1 hay version mới?
3. E5 có nhất thiết là consumer requirement mới không? Cần kiểm tra gì trước?
4. E6 có thể có pact content A dù source SHA mới không?
5. Từ `p11 PASS A` có được tự đánh dấu `p12 PASS A` không?
6. Nếu E4 chưa được deploy, Broker có cần biết nó tương thích với p11 không để cho phép deploy E4?
7. Nếu triển khai lại D1 ở production sau một lỗi, record-deployment bằng version nào?
8. Nếu Pact B chỉ khác timestamp example nhưng matcher không đổi, có nên tạo contract version mới để phản ánh “thời gian mới” không?
9. Nếu D2 là artifact khác chỉ vì file build timestamp, việc dùng lại version cũ có thể được chấp nhận dưới những điều kiện nào?
10. Nếu cùng source SHA nhưng một build với profile `prod` và một build với profile `test` tạo behavior khác, nên thiết kế identity/config verification ra sao?
11. Nếu provider `p12` PASS A nhưng production còn consumer khác với Pact C, chỉ verify A đã đủ để deploy p12 chưa?
12. Nếu Pact Broker thiếu deployment records, vì sao lệnh `can-i-deploy --to-environment production` không thể kết luận đầy đủ?

### Hướng giải

- **E1/E2/E3:** cùng artifact D1 và pact A; có thể giữ **một application version V1**, vì E2 chỉ retry và E3 chỉ promote/redeploy. Ghi sự kiện CI/deployment riêng.
- **E4:** D2 khác D1; theo artifact-based policy tạo version **V2** và gắn digest D2.
- **E5:** pact B có thể do `Instant.now()` làm nội dung không ổn định; sửa example/matcher, không tự khẳng định consumer đổi nhu cầu.
- **E6:** source mới, artifact D3, application version **V3**, nhưng pact content A vẫn hợp lý nếu HTTP interaction không đổi.
- **Provider p12:** một provider application version mới cần verification evidence tương ứng với các pact đang được hỗ trợ; không mượn PASS của p11 bằng suy luận tay.
- **Rollback D1:** ghi nhận deployed app version **V1**, không tạo version rollback mới cho cùng binary.
- **Câu 9:** chỉ có thể dùng lại identity nếu policy coi hai artifact tương đương có căn cứ (chẳng hạn output runtime tương đương, có provenance/chứng minh và không cần phân biệt artifact bytes), và mapping không còn nhập nhằng; với policy định danh theo digest thì **phải phân biệt D1/D2**.
- **Các consumer khác:** phải xét mọi pacticipant/version còn hiện diện trong target environment, không chỉ checkout.

### Bài tập mở rộng: thiết kế chính sách cho đội

Hãy viết policy ngắn cho `checkout-service`:

```text
Application version convention:
  <full-git-sha>-b<unique-build-id>

Immutable artifact:
  docker image digest and JAR checksum stored in CI metadata

Retry:
  publishing/verifying same artifact -> reuse app version
  rebuilding new artifact          -> assign new app version

Pact generation:
  examples deterministic
  content diff reviewed for semantic impact

Deployment:
  build once, promote exact digest
  can-i-deploy checked for target environment
  record-deployment uses actual deployed app version
```

Đây là **một policy ví dụ**, không phải yêu cầu Pact Broker bắt buộc tên version theo format trên. Nhóm có thể chọn commit SHA hoặc digest làm version nếu đảm bảo identity bất biến bằng cơ chế tương ứng.

## 20. Checklist trước khi build lại và publish Pact

- [ ] Biết application version đang định danh source revision, build run hay artifact.
- [ ] Không gắn hai artifact không tương đương dưới cùng một version.
- [ ] Đã lưu Git SHA, build ID, artifact digest và CI provenance.
- [ ] Biết rerun là **retry bước kiểm tra/publish** hay là **rebuild tạo artifact mới**.
- [ ] Nếu dùng commit SHA làm version, có biện pháp đảm bảo build reproducibility/identity.
- [ ] Nếu rebuild tạo artifact khác, version policy xử lý rõ và nhất quán.
- [ ] Branch, tag, environment không bị dùng thay immutable application version.
- [ ] Pact examples/matching rules deterministic, không dùng random/timestamp hiện tại vô cớ.
- [ ] Consumer Pact test dùng client adapter production và sinh interaction đầy đủ.
- [ ] Đã so pact content diff, không dựa vào kích thước file hay version number.
- [ ] Không publish pact khác nội dung dưới cùng app version nếu chưa xử lý nguyên nhân.
- [ ] Pact publish gắn đúng consumer application version và branch.
- [ ] Provider verification dùng đúng provider artifact/build/version.
- [ ] Provider states, database, fake dependencies và Spring profile được kiểm soát.
- [ ] Verification results được publish và truy vết tới đúng provider version.
- [ ] Không tự copy PASS từ provider version cũ sang version mới.
- [ ] Đã xét tất cả consumer versions cần hỗ trợ, không chỉ latest trên main.
- [ ] `can-i-deploy` dùng target environment và metadata deployment hợp lệ.
- [ ] Promote/rollback giữ nguyên application version của artifact thực sự triển khai.
- [ ] Record deployment sau khi có bằng chứng deploy thành công.
- [ ] Nếu dùng Spring Cloud Contract stubs, đã pin artifact version và tránh SNAPSHOT trôi.
- [ ] Rerun tạo khác biệt bất ngờ đã được điều tra trước khi kết luận tương thích.

**Khi build lại cùng mã nguồn, điều quyết định version không phải riêng Git SHA hay số lần bấm “Run pipeline”, mà là chính sách định danh artifact bất biến và khả năng truy vết.** Một retry trên cùng artifact có thể giữ version; một rebuild tạo artifact khác cần được phân biệt; và pact content có thể giữ nguyên hoặc đổi độc lập với cả hai. Tách rõ **source**, **artifact**, **application version**, **pact content**, **verification result** và **deployment** giúp Pact Broker trở thành bằng chứng tương thích đáng tin trong quy trình Java/Spring CI/CD.
