# Đối chiếu bằng chứng của Spring Cloud Contract với mô hình Pact

Spring Cloud Contract (SCC) và Pact đều giúp kiểm thử các thỏa thuận giao tiếp giữa dịch vụ Java/Spring, nhưng chúng tạo ra, lưu trữ và đối chiếu **bằng chứng** theo mô hình khác nhau. Một pipeline Spring Cloud Contract báo provider tests PASS không tương đương trực tiếp với việc Pact Broker kết luận một phiên bản ứng dụng có thể triển khai vào production. Ngược lại, Pact consumer test PASS với mock server cũng không chứng minh provider hiện đang chạy ngoài đời đã đáp ứng tương tác đó.

Xét `checkout-service` gọi `pricing-service` để tạo báo giá. Trong workflow SCC, đội có thể lưu contract Groovy ở repository của pricing, dùng plugin sinh generated provider tests và stub artifact. Trong workflow Pact, checkout test mô tả interaction, chạy với Pact mock server, sinh pact rồi publish lên Pact Broker. Pricing verify các pact đã publish bằng provider thực. Hai workflow có điểm chung về ranh giới giao tiếp, nhưng câu hỏi **“ai đã kiểm thử gì, dựa trên contract nào, với version nào, trong ngữ cảnh nào?”** cần được trả lời riêng.

Bài thuộc chương **Spring Cloud Contract** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`: thực hành contract testing Java/Spring qua Pact, Pact Broker và SCC, từ consumer interaction tới provider verification, sinh stub, versioning và CI/CD. Mục tiêu là so sánh bằng chứng một cách chặt chẽ, biết giới hạn của từng kết quả PASS, và lựa chọn release gate đúng.

**Quy tắc nền tảng:** không đánh đồng **một test đã pass** với **một cặp phiên bản consumer/provider có thể cùng hoạt động ở môi trường đích**.

## 1. Bằng chứng contract testing gồm những gì?

Bằng chứng là thông tin cho phép kết luận một mệnh đề đã được kiểm tra, với phạm vi và điều kiện cụ thể. Ít nhất nên phân biệt:

1. **Consumer-side evidence:** client của consumer gửi request và đọc response phù hợp một interaction khi dùng mock/stub.
2. **Provider-side evidence:** implementation của provider được test đáp ứng interaction được chỉ định.
3. **Contract provenance:** biết contract source hoặc pact content nào được dùng để sinh tests/stubs/verification.
4. **Application identity:** biết consumer/provider build/version nào đã tham gia test.
5. **Cross-version evidence:** biết candidate consumer version có tương thích với provider version cụ thể hay không.
6. **Deployment evidence:** biết phiên bản nào thực sự đang deployed hoặc released ở môi trường đích.
7. **Release decision:** từ các bằng chứng liên quan và policy, quyết định PASS, HOLD hoặc cần bổ sung verification.

Một mệnh đề cụ thể là: “Pricing build P-204 đáp ứng interaction được checkout C-109 khai báo, tại test target đang chạy và với fixtures đã thiết lập”. Mệnh đề rộng hơn là: “Checkout C-109 có thể deploy production ngay”. Mệnh đề thứ hai cần biết production có đang dùng P-204 hay vẫn là P-203, cũng như các hệ thống liên quan khác.

### 1.1. PASS, FAIL và UNKNOWN

| Kết quả | Giải thích | Hành động |
|---|---|---|
| PASS | Có verification đúng scope/version và kết quả đạt | Có thể dùng làm một đầu vào của release gate |
| FAIL | Verification đúng scope/version đã chạy và phát hiện mismatch hoặc lỗi | Dừng, phân loại lỗi và khắc phục |
| UNKNOWN | Chưa có verification, sai version, kết quả chưa publish hoặc deployment state thiếu | Bổ sung bằng chứng; không đoán là PASS hay FAIL |

UNKNOWN và FAIL đều có thể khiến release bị giữ, nhưng lý do khác nhau: một bên chưa biết, một bên có bằng chứng điều kiện không đạt.

## 2. Hai chuỗi bằng chứng phổ biến

```mermaid
flowchart TD
  subgraph SCC[Spring Cloud Contract]
    SC[Contract source trong producer hoặc repo hợp đồng] --> GEN[SCC plugin sinh artifacts]
    GEN --> PT[Generated provider tests]
    GEN --> ST[Stub mappings và stub artifact]
    PT --> PA[Provider test against implementation]
    ST --> CT[Consumer test với Stub Runner]
  end
  subgraph PACT[Pact và Pact Broker]
    PCC[Consumer interaction test qua Pact mock server] --> PF[Pact file]
    PF --> PB[Broker nhận pact content + consumer version]
    PB --> VER[Provider verification]
    VER --> RESULT[Published result + provider version]
    RESULT --> CD[can-i-deploy]
    DEP[Record deployed hoặc released versions] --> CD
  end
```

Giống nhau: hai phía cần kiểm tra behavior của boundary, artifacts phải có provenance, và CI nên chặn thay đổi không đáp ứng thỏa thuận.

Khác nhau:

- SCC thường có **một contract DSL source** làm đầu vào sinh cả provider tests và stubs. Source thường nằm trong producer repository, nhưng có thể được quản lý ở repository chuyên biệt.
- Pact thường tạo **pact từ consumer test đã thực thi**. Provider verifier sử dụng pact, còn Broker kết nối pact content với các application versions và verification results.
- Pact Broker cung cấp khả năng lưu deployment/release records và kiểm tra compatibility dựa trên môi trường, trong khi SCC plugin **không tự trở thành một Broker hay deployment matrix** chỉ vì đã phát hành stub JAR.

Đây là mô hình điển hình, không phải hai cách triển khai duy nhất. Có thể dùng Pact file không có Broker hoặc kết hợp SCC với một release registry riêng.

## 3. SCC chứng minh gì từ contract source?

Trong SCC, contract thường mô tả request và response qua Groovy DSL hoặc YAML. Ví dụ pricing có contract:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Checkout creates a quote"

    request {
        method POST()
        urlPath("/v1/quotes")
        headers {
            contentType(applicationJson())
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

Đây là ví dụ học thuật. Cú pháp chi tiết, plugin configuration và matcher overload phải khớp SCC version của dự án. Với `quoteId` có giá trị động, có thể cần consumer/producer values và matching rules thay cho exact value cố định.

Contract này mô tả wire behavior:

- Checkout gửi POST tới `/v1/quotes`.
- Request cần JSON content type và hai field `sku`, `quantity`.
- Pricing trả HTTP 201 và body có `quoteId`, `amount`, `currency`.

Nó không nói giá được tính bằng query SQL nào, business rule nội bộ nào hay gateway production có cấu hình đúng không.

### 3.1. Một source, hai loại artifact

Từ contract source, SCC có thể tạo:

- **Generated provider tests**, chạy trên ứng dụng provider được cấu hình.
- **Stub mappings/artifacts**, cho consumer dùng Stub Runner/WireMock mô phỏng provider.

Sự thống nhất nguồn giúp giảm drift giữa mô tả response mà provider phải đáp ứng và response consumer nhìn thấy từ stub. Nhưng sự thống nhất ấy **không chứng minh cả hai phía đã thực thi test thành công**; phải chạy và lưu kết quả riêng.

## 4. SCC generated provider tests: phạm vi của PASS

Provider test được sinh từ contract và thường dùng một base class chuẩn bị Spring test target. Ví dụ:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
public abstract class BaseContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

Imports, JUnit lifecycle và target mode phụ thuộc Spring Boot/SCC version; một số dự án dùng MockMvc hoặc adapter khác. Điều quan trọng là generated tests phải đi qua phần implementation định kiểm tra.

Nếu P-204 PASS generated test, có thể nói: **provider build P-204 đáp ứng contract được kiểm tra dưới test profile/fixtures đã định**.

Không thể từ đó tự khẳng định:

- Production đang chạy P-204.
- Checkout production đã gọi đúng endpoint.
- Mọi consumer đều đọc được response P-204.
- Error cases chưa có contract cũng đúng.
- Security, database migrations hoặc network đã được xác minh.

### 4.1. Test target làm thay đổi độ mạnh bằng chứng

Nếu test chỉ khởi động MVC slice và mock service, nó kiểm tra controller, validation và serialization trong slice. Nếu chạy HTTP random port với service và persistence thực, phạm vi rộng hơn. Không có lựa chọn nào là mặc nhiên tốt nhất: cần xác định boundary đang muốn bảo vệ và cô lập downstream dependencies hợp lý.

Cần lưu test context, generated test count, report và base class/fixture revision để tránh giải thích sai một kết quả xanh.

## 5. SCC stub artifact và bằng chứng phía consumer

SCC thường đóng gói stub mappings thành artifact Maven có classifier `stubs`, ví dụ:

```text
com.example:pricing-service:2.4.0:stubs
```

Consumer test có thể lấy artifact, khởi tạo stub server qua Stub Runner, rồi gọi **HTTP client production adapter** của checkout:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:8090",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingStubTest {

    @Test
    void readsQuote() {
        // Client thực gọi stub tại endpoint cấu hình cho test.
        // Assert mapping, response và nghiệp vụ mà checkout cần.
    }
}
```

Mẫu trên chỉ minh họa Stub Runner setup; cần inject đúng base URL, thêm assertions, imports và version/dependency tương thích.

Test PASS có nghĩa consumer đang được test dùng được **stub được chọn**. Nó không có nghĩa provider thật trả response y hệt nếu generated provider tests chưa PASS. Và nếu provider P-204 PASS nhưng stub consumer dùng thuộc P-202, hai bằng chứng có thể nói về **hai contract revisions khác nhau**.

### 5.1. Pin artifact version

Không sử dụng `latest` hoặc wildcard trong release pipeline khi kết quả cần tái lập. Ghi rõ stub version, checksum/artifact digest, provider build và contract revision, đặc biệt khi dùng mutable snapshots.

## 6. Pact tạo bằng chứng trực tiếp từ consumer interaction

Với Pact, consumer test mô tả interaction và thực thi client đối với Pact mock server. Ví dụ skeleton:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact quoteInteraction(
        PactDslWithProvider builder) {

    return builder
        .given("SKU-42 is available")
        .uponReceiving("checkout creates a quote")
        .path("/v1/quotes")
        .method("POST")
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .integerType("quantity", 2))
        .willRespondWith()
        .status(201)
        .body(new PactDslJsonBody()
            .stringType("quoteId", "Q-100")
            .numberType("amount", 250000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

Các API/overload và imports phụ thuộc Pact JVM release; đây là mẫu phương pháp, không phải một test class đầy đủ. Phải có test method dùng client thực, gửi request tới mock server và kiểm tra response được parse.

Khi consumer test PASS và pact file được sinh, ta có bằng chứng rằng **checkout build được test đã tương tác đúng với Pact mock trong interaction ấy**. Pact file một mình chưa chứng minh pricing provider hỗ trợ. Đây là lý do cần provider verification.

### 6.1. Pact content, consumer version và publication

Pact cần được publish với consumer application version bất biến, ví dụ `C-109`. Branch metadata hỗ trợ selectors nhưng không thay consumer version. Nếu một CI publish pact mới dưới chuỗi `main` như version mutable, các báo cáo sau khó biết application artifact nào đã tạo ra nội dung đó.

Không đồng nhất “pact file đã sinh local” với “pact đã publish Broker”; publication là một bước riêng có thể fail vì auth, network hoặc version metadata.

## 7. Pact provider verification và published results

Provider verifier đọc pact từ file/Broker, chuẩn bị provider state và gửi request đến implementation. Một skeleton Pact JVM/Spring Boot:

```java
@Provider("pricing-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 is available")
    void availableSku() {
        // Fixture: tạo SKU-42 và giá xác định, cô lập dữ liệu.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Ví dụ mang tính định hướng. Dự án thực cần cấu hình Broker URL, secrets, selectors, provider version và publish result đúng cách theo Pact JVM version.

Nếu P-204 verify PASS một pact do C-109 publish, có thể nói **P-204 đáp ứng interaction được mô tả bởi pact ấy**. Nếu result được publish Broker với provider version đúng, Broker có thể kết nối verification với các application versions/contract contents.

### 7.1. Provider states khác fixtures SCC

Pact có khái niệm provider state handler, thường dùng annotation `@State` cho interaction. SCC generated tests thường chuẩn bị dữ liệu qua base class, test hooks hoặc fixture logic theo cấu hình; không giả định SCC tự động hỗ trợ Pact provider-state protocol.

Cả hai cần dữ liệu deterministic. Nếu DB còn state từ test trước, kết quả PASS/FAIL có thể phản ánh vấn đề fixture thay vì implementation. State setup và cleanup là một phần của ngữ cảnh bằng chứng.

## 8. So sánh chi tiết theo mệnh đề

| Mệnh đề cần chứng minh | SCC | Pact + Pact Broker |
|---|---|---|
| Consumer gửi request đúng kỳ vọng | Consumer test dùng Stub Runner | Consumer Pact test dùng mock server |
| Provider trả response theo hợp đồng | Generated provider tests | Provider verification |
| Contract source/content nào được test | Source revision + generated artifacts | Pact content identity + association |
| Consumer artifact nào đã chạy test | CI metadata do workflow lưu | Consumer application version khi publish pact, cộng CI result |
| Provider artifact nào đã verify | CI/provider build metadata | Provider application version khi publish verification |
| Test nào bao phủ tương tác cụ thể | Generated test reports và stub mapping | Pact interaction + verification results |
| Partner version nào đang deployed | Ngoài SCC plugin, dùng deployment registry | Broker có thể lưu deployment/release records |
| Hỏi candidate có thể deploy cùng partner nào | Cần custom CI/registry gate | `can-i-deploy` dựa trên versions, verification và environment |
| Stubs được phát hành như artifact Maven | Có, thường classifier stubs | Pact mock server không đồng nhất với SCC stub JAR |
| Tự chứng minh toàn bộ môi trường hoạt động | Không | Không |

Không có hàng nào trong bảng nói Pact tự động tốt hơn SCC về mọi test assertion; chất lượng interaction, fixture và version policy mới quyết định độ tin cậy của từng PASS.

## 9. Ví dụ: hai build đều xanh nhưng vẫn không thể deploy

Giả sử:

```text
Checkout candidate: C-109
Production checkout: C-108
Production pricing: P-203
Pricing candidate: P-204

C-109 muốn gửi X-Market: VN
P-203 không hỗ trợ X-Market
P-204 hỗ trợ X-Market
```

### 9.1. Kết quả khi dùng SCC

- Provider P-204 generated test PASS với contract mới.
- Consumer C-109 Stub Runner test PASS với stub artifact P-204.
- Cả hai kết quả đều hợp lệ nhưng chỉ liên quan đến interaction **C-109 với P-204** theo contract tương ứng.

Nếu production vẫn chạy P-203, **không đủ bằng chứng** rằng C-109 có thể triển khai ngay. Có thể cần deploy P-204 trước hoặc xác minh C-109/P-203 và chứng minh request header mới không phá semantics.

### 9.2. Kết quả khi dùng Pact Broker

- C-109 publish pact cần `X-Market`.
- P-204 publish provider verification PASS.
- Broker deployment record cho biết production đang chạy P-203.

Một gate minh họa:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version C-109 \
  --to-environment production
```

Nếu P-203 chưa được verify với pact mới, gate có thể báo thiếu evidence; nếu P-203 đã verify và fail, có mismatch. Broker giúp phân biệt candidate P-204 đã PASS với partner production P-203 chưa được chứng minh.

Broker chỉ đáng tin theo metadata cung cấp. Nếu production records đã cũ hoặc không tồn tại, câu trả lời từ Broker không thay thế việc biết thực tế deployed version.

## 10. Identity: pact content không phải application version

Năm identity dễ bị nhầm:

| Identity | Ví dụ | Ý nghĩa |
|---|---|---|
| Contract source revision | Commit chứa Groovy SCC contract | Phiên bản định nghĩa hợp đồng |
| Stub artifact version | `pricing-service:2.4.0:stubs` | Artifact consumer test dùng |
| Consumer version | `checkout C-109` | Consumer binary/build đang xét |
| Provider version | `pricing P-204` | Provider binary/build được verify |
| Pact content hash | Hash do Broker nhận diện | Nội dung Pact interactions có thể được tái sử dụng |

Một pact content có thể không đổi qua nhiều consumer releases, nhưng các releases vẫn khác nhau. Provider version có thể verify nhiều pact contents hoặc nhiều consumers. Stub artifact mang Maven coordinates không tự nói consumer version nào đã test nó.

Cần thêm Git commit, build ID, artifact digest, test report và môi trường đích. Dùng `SNAPSHOT` trôi trong release gate hoặc lấy branch name làm application version có thể khiến evidence không còn tái lập.

## 11. Bằng chứng tồn tại theo cặp phiên bản và interaction

Một provider có thể phục vụ nhiều consumers: checkout, invoicing và admin portal. P-204 PASS với pact checkout không chứng minh P-204 đáp ứng pact invoicing. Một SCC generated test cho request tạo quote không chứng minh endpoint đọc bảng giá hoặc các error cases khác.

Bảng mô tả evidence:

```text
C-108 / P-203 : PASS (baseline)
C-108 / P-204 : ?
C-109 / P-203 : ?
C-109 / P-204 : PASS (candidate pair)
```

Nếu rollout provider-first, cần kiểm tra C-108/P-204. Nếu consumer-first, cần kiểm tra C-109/P-203. Nếu cả hai cặp chéo chưa có evidence, deploy đồng thời không tự loại bỏ khoảng trống; rolling deployments có thể tạo ra một trong hai cặp.

Cả SCC và Pact đều có thể là nguồn test/verification cho những cặp này, nhưng Broker giúp quản lý quan hệ version/deployment chuyên biệt khi metadata được duy trì.

## 12. Bằng chứng không đồng nghĩa bao phủ mọi HTTP case

Giả sử có bốn tình huống:

1. SKU tồn tại, trả 201.
2. SKU không tồn tại, trả 404 cùng error code.
3. Quantity không hợp lệ, trả 400.
4. Header tenant bị thiếu, trả 401/403 theo security policy.

Nếu chỉ có contract cho tình huống 1, tất cả test PASS vẫn không bảo vệ 2–4. Những scenarios phải xuất phát từ behavior consumer thực sự cần; provider unit/integration/security tests có thể bao phủ thêm validation toàn diện ngoài CDC.

### 12.1. Matcher rộng quá mức

Response:

```json
{
  "quoteId": "Q-901",
  "amount": "250000",
  "currency": "VND"
}
```

Nếu consumer cần `amount` là number, Pact `numberType` hoặc matcher SCC tương đương có thể bắt lỗi provider trả string. Nhưng matcher số không kiểm tra `amount` là đồng, xu, trước hay sau thuế. Bằng chứng structural PASS không tự chứng minh semantics; cần xác định field meaning và thêm assertions/tests hợp lý.

### 12.2. Bỏ qua field không dùng

Một provider có thể trả thêm `debugMeta` mà consumer không quan tâm. Contract không nhất thiết phải bắt buộc field này. Nhưng việc không assert sự vắng mặt không phải test bảo mật; nếu field chứa thông tin nhạy cảm, cần security/privacy tests riêng.

## 13. Generated test count và test target cần được ghi rõ

Một CI báo `mvn verify` xanh, nhưng có thể:

- SCC plugin chưa được kích hoạt.
- Generated tests không được compile.
- Surefire/Failsafe filters bỏ qua generated tests.
- Provider verification chỉ chạy một subset pacts.
- Consumer tests chỉ chạy unit tests, không dùng actual client adapter.
- CI publish result từ artifact cũ.

Do đó cần kiểm tra **report/test count**, sources và pipeline wiring. Một release report hợp lý cho SCC:

```text
pricing-service P-204:
  contract source revision: 9c0e...
  SCC plugin/version: pinned
  provider generated tests executed: 12
  provider contract result: PASS
  stubs artifact: pricing-service:2.4.0:stubs
  artifact published: YES
```

Với Pact:

```text
pricing-service P-204:
  pact selectors: deployed/released + relevant branch policy
  pact content ids: K1, K2, K3
  provider interactions executed: 16
  verification results: PASS
  verification publication: YES
  application version identity: P-204
```

Số lượng là minh họa, không phải tiêu chí đủ riêng. Test suite rỗng được báo SUCCESS là lỗ hổng đáng điều tra.

## 14. Pact Broker liên kết những gì?

```mermaid
flowchart TD
  CV[Consumer C-109] --> PF[Pact content K]
  PV[Provider P-204] --> VR[Verification result PASS for K]
  PF --> VR
  PV --> DEP[Production deployment record]
  DEP --> G[Compatibility query]
  CV --> G
  VR --> G
  G --> D{Enough compatible evidence?}
  D -->|Yes| Y[Eligible for deploy gate]
  D -->|No or unknown| N[Hold and investigate]
```

Broker lưu mối liên hệ giữa Pact content, application versions, verification và trạng thái deployment/release. Điều này hỗ trợ quyết định `can-i-deploy`, nhưng không tự biết chính xác runtime production nếu pipeline quên record deployments.

### 14.1. Publish và deploy là các hành động riêng

Workflow Pact thường có:

```text
consumer test PASS
  -> pact file generated
  -> pact published with consumer version
  -> provider verification runs
  -> provider verification result published
  -> can-i-deploy for candidate/environment
  -> deploy exact artifact
  -> record deployment/release after success
```

Các bước có thể fail riêng: test PASS nhưng publish pact fail; verifier PASS nhưng result publish fail; can-i-deploy UNKNOWN do deployment metadata thiếu. Không chuyển những tình huống đó thành PASS tự động.

## 15. Vì sao SCC không mặc nhiên có deployment matrix tương đương?

SCC plugin biết cách tạo generated tests và stubs từ contract source. Nó **không tự chứa** danh sách ứng dụng đang deploy, consumer versions đang được hỗ trợ, hay toàn bộ cross-version verification results trong một Broker.

Muốn có gate tương đương từ SCC, nhóm có thể thiết kế pipeline:

```text
SCC contract source revision
    -> provider P-204 test report
    -> published stubs artifact version/hash
    -> consumer C-109 stub test report
    -> version association registry
    -> deployment registry (production P-203/P-204)
    -> compatibility decision
```

Chính hệ CI/registry này cần xác định pairing và phát hiện thiếu evidence. Nếu không có registry, có thể giải quyết bằng thủ tục kiểm chứng và record theo từng release, nhưng không nên gọi mọi build xanh là deployment-compatible.

### 15.1. Dùng SCC có thể có bằng chứng mạnh

Khi SCC được tổ chức có consumer review, generated provider tests chạy thật, stubs immutable, consumer tests dùng đúng client adapter và CI lưu deployment versions, bằng chứng vẫn rất hữu ích. Điểm khác là **phần matrix/deployment gate phải được tổ chức bổ sung**, thay vì do SCC generated tests mặc nhiên cung cấp.

## 16. `can-i-deploy` không thay toàn bộ release validation

Một query `can-i-deploy` thành công trả lời câu hỏi compatibility dựa trên pact contents, verifications và target environment records. Nó không tự kiểm tra:

- DNS/TLS/gateway routing ở production.
- Database migration và transaction behavior.
- Secrets/configuration và feature flags.
- Latency, timeout, retry, rate limits.
- Kafka/RabbitMQ delivery semantics.
- Observability, data quality hoặc toàn bộ business invariants.

Cả SCC và Pact đều cần bổ sung integration, security, smoke, performance và migration tests theo rủi ro. Không nên coi pass của contract testing là bằng chứng “mọi thứ đã an toàn”.

## 17. Pending/WIP pact: pipeline xanh có thể che verification FAIL

Pact Broker/provider verifier có các cơ chế như pending/WIP pacts trong những workflow hỗ trợ. Một interaction mới có thể được verify và FAIL nhưng, tùy pending policy, không làm đỏ overall build ngay.

Cần phân biệt:

- **Verification thực tế:** interaction PASS hay FAIL?
- **Build result:** overall job có bị fail không?
- **Publication:** result đã publish vào Broker chưa?
- **Deployment gate:** version candidate có được can-i-deploy cho environment đích không?

Nếu interaction mới FAIL nhưng pending policy không chặn build, đó **không phải** bằng chứng provider version hỗ trợ interaction. SCC không có nghĩa mặc nhiên sở hữu cùng pending/WIP semantics; khi generated test FAIL, phải dùng policy CI rõ ràng cho preview contracts thay vì ngầm đổi nhãn.

## 18. Kiểm thử messaging: cùng payload evidence không đồng nghĩa broker evidence

SCC và Pact có thể tham gia contract testing cho message interactions trong các mode phù hợp. Bằng chứng payload PASS có thể xác minh producer tạo message đúng định dạng hoặc consumer xử lý payload theo kỳ vọng, nhưng không tự chứng minh:

- Kafka topic và ACL đúng.
- RabbitMQ exchange/queue bindings đúng.
- Message delivery, ordering, retries và duplicates được xử lý.
- Consumer group offset commits hoặc dead-letter queue hoạt động.
- Producer/consumer versions cùng tồn tại an toàn trong rolling deployment.

Nếu đang cần đảm bảo Kafka/RabbitMQ transport, phải bổ sung integration tests thích hợp. Không so sánh SCC/Pact message contract với end-to-end messaging tests như thể chúng kiểm tra cùng tầng.

## 19. Một bảng chẩn đoán khi có lỗi evidence

| Quan sát | Điều có thể biết | Điều chưa thể kết luận |
|---|---|---|
| SCC provider generated test FAIL vì 404 | Provider target không trả expected response cho interaction | Không khẳng định nguyên nhân là API breaking nếu fixture thiếu |
| SCC consumer Stub Runner PASS | Consumer đọc được stub artifact đã chọn | Không chứng minh provider deployed đáp ứng |
| Pact consumer test PASS | Consumer hợp tác với Pact mock server | Không chứng minh provider verification PASS |
| Pact provider verification PASS local, publish FAIL | Provider được test local đã đáp ứng | Broker chưa có bằng chứng dùng cho gate |
| Pact provider verification FAIL vì mismatch | Cặp provider/pact không đạt interaction | Không tự khẳng định tất cả provider versions fail |
| Broker không có verification cho pair | Thiếu evidence | Không phải bằng chứng mismatch |
| can-i-deploy HOLD do partner P-203 | Candidate chưa được chứng minh với partner production | Không có nghĩa candidate/P-204 cũng fail |
| Stubs SNAPSHOT bị thay nội dung | Artifact provenance có nguy cơ mất tính bất biến | Không biết consumer build cũ đã dùng nội dung nào nếu thiếu checksum |

Khi điều tra, trước hết xác định lỗi thuộc contract content, implementation, fixture, artifact publication, version association hay deployment registry.

## 20. CI/CD cho hai công cụ: đặt điều kiện ở đâu?

Trong pipeline provider SCC:

1. Checkout đúng source/contract revision.
2. Generate tests và stub mappings theo SCC plugin.
3. Chạy provider generated tests; lưu XML/HTML report và số lượng test thực thi.
4. Chỉ publish release stubs khi gate bắt buộc đạt.
5. Ghi provider artifact identity, stub version/hash và source commit.

Trong pipeline consumer SCC:

1. Pin stub artifact version.
2. Khởi động Stub Runner.
3. Chạy consumer test qua adapter production.
4. Lưu consumer version và stub version.
5. Đối chiếu với provider/deployment version theo policy release.

Trong Pact workflow:

1. Consumer test thực thi, sinh pact và publish đúng consumer application version.
2. Provider verify pact của consumers/branches/versions phù hợp.
3. Publish verification result với đúng provider application version.
4. Hỏi can-i-deploy cho candidate và target environment.
5. Deploy artifact đã kiểm tra, rồi record version deployed/released đúng thực tế.

### 20.1. Gate cần immutable identities

Mẫu gọi Pact Broker CLI:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

Đây là command minh họa; CLI, credential configuration, selectors và môi trường phải đúng Pact Broker version/workflow của đội. Không dùng tên branch thay immutable application version. Với SCC, một version stub được pin và contract revision rõ ràng giúp xây gate tương đương ở pipeline riêng.

## 21. Bài tập: inventory và cart cùng đổi contract

Provider `inventory-service` có endpoint `GET /v1/items/{id}`, consumer `cart-service` cần `id`, `available` và `quantity`.

Bối cảnh:

- Cart C1 đang production, dùng ba field cũ.
- Inventory P1 đang production, không trả `warehouse`.
- Inventory P2 thêm field `warehouse` nhưng giữ các field cũ.
- Cart C2 bắt buộc cần `warehouse` để chọn shipping.
- SCC generated tests P2 PASS.
- Cart C2 Stub Runner test với stub P2 PASS.
- Pact C2 đã publish; P2 provider verification PASS.
- P1 chưa verify pact của C2; production đang P1.

### 21.1. Câu hỏi

1. SCC provider tests P2 chứng minh điều gì?
2. Stub Runner C2/P2 chứng minh điều gì?
3. Pact consumer test C2 có chứng minh P1 hỗ trợ contract mới không?
4. P2 verification PASS có đủ deploy C2 vào production hiện đang là P1 không?
5. can-i-deploy phải xử lý trạng thái thiếu result C2/P1 thế nào?
6. Nếu C1 là strict JSON reader, có thể deploy P2 trước C2 không?
7. Nếu P2 đã deployed nhưng Broker vẫn ghi P1, nên xử lý thế nào?
8. Nếu stubs P2-SNAPSHOT bị publish lại khác nội dung, mất bằng chứng gì?
9. Pending verification FAIL mà pipeline xanh có nghĩa hỗ trợ contract mới không?
10. Nếu C2 có fallback hợp lệ khi thiếu `warehouse`, ma trận deployment thay đổi thế nào?

### 21.2. Gợi ý giải

| Câu hỏi | Kết luận |
|---|---|
| SCC P2 PASS | Implementation P2 test được đáp ứng SCC contract được sinh |
| Stub Runner C2 PASS | Consumer C2 tương thích stub P2 trong test |
| Pact consumer PASS | C2 làm việc với mock; chưa biết provider P1 |
| P2 verification PASS | P2 hỗ trợ pact C2; không chứng minh P1 hỗ trợ |
| C2/P1 thiếu result | UNKNOWN/HOLD; cần verification hoặc đổi rollout |
| C1 strict reader | C1/P2 có thể FAIL do field mới, phải test và xử lý |
| Broker deployment stale | Reconcile actual deployment rồi record đúng phiên bản |
| Mutable SNAPSHOT | Khó truy lại artifact/stub content đã được dùng |
| Pending actual FAIL | Không có provider compatibility cho interaction đó |
| C2 fallback | Có thể khiến C2/P1 PASS nếu semantics fallback an toàn |

Thứ tự rollout đề xuất: xác minh C1/P2, deploy P2 nếu an toàn, record production P2, hỏi lại gate cho C2, rồi deploy C2 và record result. Nếu C1/P2 không an toàn, triển khai bước consumer tolerant reader hoặc versioned response trước.

## 22. Checklist đối chiếu bằng chứng

- [ ] Đã định nghĩa rõ từng mệnh đề mà test muốn chứng minh.
- [ ] Đã phân biệt consumer test và provider verification.
- [ ] SCC contract source được version hóa, đúng interaction consumer cần.
- [ ] SCC generated provider tests thực sự được generate **và** execute.
- [ ] SCC provider test target/fixtures đại diện đúng boundary đang kiểm tra.
- [ ] SCC stubs được sinh từ cùng contract source revision, publish version rõ.
- [ ] Consumer Stub Runner test dùng đúng production client adapter và pinned stub.
- [ ] Pact interaction được consumer test thực thi với mock, không chỉ khai báo.
- [ ] Pact content đã publish Broker với immutable consumer version.
- [ ] Provider verification dùng pact selectors phù hợp và publish result đúng provider version.
- [ ] Pact content identity được phân biệt với consumer/provider application versions.
- [ ] Đã phân biệt PASS, FAIL và UNKNOWN.
- [ ] Pending/WIP pacts được diễn giải theo verification thực tế.
- [ ] Đã biết partner versions nào đang deployed ở environment đích.
- [ ] Đã record deployment/release chính xác sau khi triển khai.
- [ ] can-i-deploy target environment và candidate version là đúng.
- [ ] Nếu chỉ dùng SCC, CI/registry có quy tắc pairwise compatibility riêng.
- [ ] Không coi hai build SUCCESS độc lập là đủ để deploy.
- [ ] Không dùng shared DTO hoặc unit test thay wire contract verification.
- [ ] Error cases, auth, headers, dynamic matchers và nghiệp vụ liên quan được đánh giá.
- [ ] Có integration/security/network/migration tests cho phần contract không bao phủ.
- [ ] CI lưu Git commit, test report, artifact digest và contract/stub/pact versions.
- [ ] Không dùng mutable latest/SNAPSHOT làm bằng chứng duy nhất.
- [ ] Có kế hoạch rollout/rollback cho cặp versions cũ và mới.
- [ ] Khi thiếu evidence, gate báo HOLD và yêu cầu rõ hành động bổ sung.

**Kết luận:** SCC đưa bằng chứng chủ yếu qua **generated provider tests và stub artifacts từ cùng contract source**, còn Pact dùng **consumer-generated pact, provider verification và (khi có Broker) các liên hệ giữa contract content, application versions, kết quả verification và môi trường triển khai**. Hai hướng đều hữu ích nếu được chạy đúng, quản lý phiên bản chính xác và không suy diễn vượt phạm vi. Điều kiện then chốt để dùng bằng chứng quyết định release là **đúng interaction, đúng cặp ứng dụng/version, đúng ngữ cảnh triển khai và có kết quả xác minh truy vết được**.
