# Stub được xác minh khác gì với bản mô phỏng viết tay?

Khi kiểm thử `checkout-service` gọi `orders-api`, nhóm thường không muốn khởi động toàn bộ `orders-api`, cơ sở dữ liệu và các dịch vụ phụ thuộc trong mọi lần chạy consumer test. Một cách giải quyết là dùng **stub**: một HTTP endpoint giả lập trả response được chuẩn bị trước. Nhưng có hai cách tạo stub rất khác nhau về nguồn gốc và độ tin cậy:

- **Bản mô phỏng viết tay**: developer tự viết WireMock mapping, Mockito mock, fake server hoặc response JSON theo hiểu biết của mình về API.
- **Stub sinh từ hợp đồng đã được xác minh**: mapping được sinh từ contract có phiên bản, đồng thời chính contract đó đã được dùng để chạy kiểm thử đối với provider implementation và đã có kết quả đạt.

Hai loại stub đều có thể cho consumer test chạy nhanh, ổn định. Sự khác nhau quan trọng không phải ở việc một stub trả JSON nhanh hơn hay “thật” hơn, mà ở **chuỗi bằng chứng nối hành vi được mô phỏng với implementation của provider**. Nếu chuỗi này bị đứt, một stub được sinh tự động cũng có thể trở thành bản mô phỏng sai.

Bài thuộc chương **Stub Runner** của module thực hành tự động hóa kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là phân biệt stub được xác minh với mock viết tay, giải thích vòng đời Spring Cloud Contract (SCC) DSL → provider verification → stub JAR → consumer test, dùng Stub Runner đúng cách và nhận diện giới hạn của bằng chứng compatibility. Những cấu hình phụ thuộc phiên bản được ghi rõ là ví dụ định hướng; khi áp dụng cần dùng Spring Boot, Gradle và SCC release train tương thích với dự án.

## 1. Một ví dụ gây nhầm lẫn: consumer test xanh nhưng production lỗi

Giả sử consumer đọc trạng thái đơn hàng:

```http
GET /api/orders/ord-100
Accept: application/json
```

Developer checkout tự viết mock response:

```json
{
  "orderId": "ord-100",
  "status": "CONFIRMED",
  "amountMinor": 12500
}
```

Client xử lý đúng payload này nên test xanh. Nhưng provider vừa thay tên field thành `id`:

```json
{
  "id": "ord-100",
  "status": "CONFIRMED",
  "amountMinor": 12500
}
```

Mock viết tay vẫn trả `orderId` vì không có cơ chế buộc nó thay đổi theo provider. Consumer test xanh không chứng minh API thật vẫn có field đó. Khi deploy, client có thể nhận `null`, lỗi deserialize hoặc sai logic.

Nếu hai bên dùng một contract có khả năng kiểm tra field `orderId` đối với provider, thay đổi trên sẽ làm **provider verification FAIL** trước khi một stub tương ứng được công bố là đã xác minh. Consumer vẫn cần test client với stub, nhưng provider không thể âm thầm thay representation mà evidence vẫn báo tương thích.

**Điểm mấu chốt:** stub có vẻ đúng không đủ; phải biết ai xác nhận provider thực sự đáp ứng cùng contract.

## 2. Định nghĩa chính xác: stub, mock, fake và verified stub

Các thuật ngữ thường bị dùng thay thế nhau, nhưng nên phân biệt theo vai trò:

| Đối tượng | Đặc trưng | Bằng chứng provider compatibility có sẵn? |
|---|---|---|
| Stub HTTP viết tay | Mapping method/path → response mẫu | Không, trừ khi có quy trình xác minh độc lập |
| Mockito mock | Thay một interface/object trong cùng process; có thể verify method calls | Không tự chứng minh HTTP contract |
| Fake service | Implementation đơn giản hóa, thường có state in-memory | Không tự chứng minh API thật giống fake |
| Mock server sinh từ Pact | Dùng Pact interactions consumer định nghĩa | Consumer test mô tả nhu cầu; cần provider verification riêng |
| SCC generated stub | Sinh WireMock-compatible mapping từ SCC contract DSL | Chỉ có ý nghĩa verified khi provider tests tương ứng thực sự PASS |
| **Verified SCC stub** | Stub sinh từ contract có phiên bản đã được provider implementation xác minh | Có evidence, trong phạm vi interaction và provider build được test |

`Mock` trong Mockito thường ở mức method/object. `Mock server` và `stub` trong HTTP contract testing đều cung cấp endpoint giả lập, nhưng một mock server có thể có khả năng ghi nhận/assert số lần gọi, thứ tự hoặc unexpected requests. Bài này dùng “mock viết tay” theo nghĩa rộng: mô phỏng được developer tự duy trì mà **chưa được ràng buộc bằng cùng một contract đã verify provider**.

Một bản WireMock mapping viết tay vẫn có thể được kiểm chứng tốt nếu nhóm chủ động chạy cùng specification với provider. Ngược lại, một stub do plugin sinh ra **không mặc nhiên được xác minh** chỉ vì nó nằm trong JAR tên `stubs`.

## 3. Điều kiện để gọi một stub là “được xác minh”

Cần phân biệt bốn bước:

1. **Nguồn contract rõ ràng:** một bản SCC DSL có phiên bản, xác định request/response expectation.
2. **Provider test từ cùng contract:** generator tạo verification tests cho implementation provider, với test framework, test mode và fixture hợp lệ.
3. **Provider tests thực sự chạy và PASS:** không phải skip, không phải build xanh với 0 tests.
4. **Stub sinh và phân phối từ cùng phiên bản contract:** artifact được pin, không bị sửa thủ công sau verification hoặc overwrite bằng nội dung khác.

```mermaid
flowchart TD
    C["Versioned SCC contract"] --> G["Generate provider tests"]
    C --> S["Generate HTTP stubs"]
    G --> T["Run tests against provider"]
    T --> D{"All required verification PASS?"}
    D -->|No| B["Block publication / investigate"]
    D -->|Yes| P["Publish immutable stub artifact"]
    S --> P
    P --> R["Stub Runner downloads pinned version"]
    R --> U["Consumer uses real HTTP client"]
    U --> V["Consumer contract-facing tests"]
```

Không thể đảo thứ tự bằng cách publish stub trước rồi mới hy vọng provider test được chạy sau. Nếu hợp đồng được thay đổi giữa test và đóng gói JAR, evidence không còn liên kết với artifact. Trong CI, cần bảo vệ cùng commit, contract digest và producer application version.

### 3.1. “Được xác minh” có phạm vi

Một provider verification PASS chứng minh những interactions đã kiểm tra đáp ứng expectation đã mô tả **trên build và môi trường test cụ thể**. Nó không chứng minh:

- Mọi endpoint của provider đều đúng.
- Mọi giá trị đầu vào ngoài các interaction đã test đều hợp lệ.
- Database production có dữ liệu giống fixture.
- Auth, retry, TLS, network routing và deployment đều hoạt động đúng.
- Provider version đang chạy production chính là build được test.
- Một consumer khác chưa ghi contract cũng được bảo vệ.

Do đó, câu chính xác là: **stub có nguồn từ contract đã được đối chiếu với provider implementation trong phạm vi được kiểm thử**, không phải “stub là bản sao hoàn hảo của provider”.

## 4. Hai luồng nhìn từ một HTTP contract

Một SCC contract dùng cho provider test và stub generation, nhưng hai đường thực thi khác nhau:

```text
                       One SCC HTTP contract
                              |
             +----------------+----------------+
             |                                 |
      Provider verification                Stub generation
             |                                 |
      Generated test code                 HTTP stub mappings
             |                                 |
      Real provider behavior             Published stub artifact
             |                                 |
      PASS / FAIL evidence                Stub Runner
                                               |
                                        Consumer HTTP client
                                               |
                                        Consumer test results
```

Provider verification trả lời: “Ứng dụng thật có trả response đúng contract khi nhận request này không?”

Consumer test với stub trả lời: “Client consumer có tạo request hợp contract, đọc response hợp contract và xử lý nó đúng không?”

Cả hai câu hỏi đều cần thiết. Chỉ chạy nhánh stub không chứng minh provider; chỉ chạy nhánh provider không chứng minh client của consumer.

### 4.1. Vì sao cùng một contract giảm độ lệch?

Nếu contract thay đổi, cả generated provider test và stub mapping cùng thay đổi khi build lại artifact. Nhóm không phải cập nhật hai JSON mẫu độc lập. Nhưng giảm lệch không có nghĩa không thể lệch: cấu hình generation sai, test bị skip, artifact cũ bị pin sai hoặc publisher overwrite JAR đều có thể phá chuỗi bằng chứng.

## 5. Bản mô phỏng viết tay thường hoạt động thế nào?

Ví dụ một consumer tự khai báo WireMock:

```java
WireMockServer wireMock = new WireMockServer(options().dynamicPort());

@BeforeEach
void startMock() {
    wireMock.start();

    wireMock.stubFor(get(urlEqualTo("/api/orders/ord-100"))
        .withHeader("Accept", equalTo("application/json"))
        .willReturn(aResponse()
            .withStatus(200)
            .withHeader("Content-Type", "application/json")
            .withBody("""
                {
                  "orderId": "ord-100",
                  "status": "CONFIRMED",
                  "amountMinor": 12500
                }
                """)));
}

@AfterEach
void stopMock() {
    wireMock.stop();
}
```

Đây là ví dụ rút gọn, giả định imports và WireMock/JUnit dependencies phù hợp. Nó có ưu điểm lớn: dễ hiểu, dễ thay response theo scenario, nhanh và không cần infrastructure của producer.

Nhưng đoạn trên **không đọc contract của provider**. Nếu provider đổi field, developer phải tự biết và sửa mapping; nếu không, consumer test tiếp tục kiểm tra một API tưởng tượng.

### 5.1. Các dạng lệch thường gặp

- **Schema drift:** field đổi tên/xóa/đổi kiểu.
- **Status drift:** provider trả 202 thay vì 200.
- **Header drift:** media type chuyển sang `application/problem+json` hoặc header version khác.
- **Semantics drift:** `amountMinor` giữ kiểu number nhưng đổi đơn vị.
- **Validation drift:** mock chấp nhận request mà provider từ chối.
- **Path drift:** mock dùng `/orders/{id}`, provider chuyển sang `/v2/orders/{id}`.
- **Negative-path drift:** mock trả 404 với body không giống error contract thật.

Những lệch này thường chỉ được phát hiện ở integration/e2e tests hoặc production nếu không có contract verification.

## 6. Ví dụ SCC contract làm nguồn chung

Giả sử `orders-api` cần cung cấp chi tiết đơn hàng cho `checkout-service`. File Groovy contract minh họa:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "returns a confirmed order"

    request {
        method GET()
        urlPath("/api/orders/ord-100")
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
            orderId: "ord-100",
            status: "CONFIRMED",
            amountMinor: 12500,
            currency: "VND"
        )
    }
}
```

Contract mô tả:
- GET đúng path `/api/orders/ord-100`.
- Request có `Accept: application/json`.
- Response HTTP 200 và JSON.
- Bốn field cùng exact values cho interaction mẫu.

Trong provider verification, state/setup phải có đơn `ord-100`, trạng thái CONFIRMED, amount/currency tương ứng. Trong consumer test, stub trả đúng payload đã mô tả.

Nếu provider giờ trả `id` thay `orderId`, generated provider test phải FAIL nếu tất cả điều kiện setup và execution được bảo đảm. Nếu không có test nào chạy, không được gọi stub là verified.

### 6.1. Một contract không chỉ là JSON response

Một mock viết tay có thể tập trung vào `withBody` mà quên:
- HTTP method và path.
- Required query parameters.
- Request headers và media type.
- HTTP status.
- Response headers.
- Các giá trị động có matching rules.

SCC contract có khả năng biểu đạt những mặt đó, nhưng chỉ khi người viết **thực sự đưa kỳ vọng quan trọng vào DSL**. Hợp đồng quá lỏng vẫn cho evidence yếu.

## 7. Giá trị động: matching rule và response mẫu

Không phải response nào cũng nên khóa exact field. Ví dụ provider tạo tracking ID động. Trong SCC Groovy DSL, có thể khai báo hai phía:

```groovy
body(
    orderId: "ord-100",
    trackingId: $(producer(regex('trk-[0-9]{4}')),
                  consumer('trk-1234')),
    status: "CONFIRMED"
)
```

Ý nghĩa:

- **Producer verification:** giá trị `trackingId` thật được kiểm tra theo pattern `trk-[0-9]{4}`.
- **Consumer stub:** stub trả giá trị xác định `trk-1234` để consumer test có thể parse/assert ổn định.
- Giá trị mẫu `trk-1234` phải thuộc miền producer matcher.

Đây là ưu điểm so với mock viết tay chỉ trả `trk-1234` mà không định nghĩa provider được phép sinh các giá trị nào.

### 7.1. Không nới matcher chỉ để luôn PASS

`regex('.*')` có thể chấp nhận chuỗi rỗng hoặc format sai. Nếu consumer yêu cầu tracking ID hợp lệ, matcher phải mô tả đúng miền đó. Với dữ liệu như tiền, timezone hoặc enum semantics, regex/type matcher còn phải được hỗ trợ bằng semantic tests; chỉ đúng kiểu JSON không đủ chứng minh ý nghĩa.

### 7.2. Không nhầm stub example với provider output cụ thể

Provider có thể trả `trk-9876` trong lúc stub trả `trk-1234`. Điều này không mâu thuẫn nếu cả hai thuộc contract. Một verified stub không nhất thiết mô phỏng chính xác từng ID do provider tạo ở runtime.

## 8. Sinh provider verification tests bằng Spring Cloud Contract

SCC Gradle plugin đọc contract DSL và có thể sinh các test chạy với JUnit/Spock theo cấu hình. Ví dụ định hướng:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
    id 'maven-publish'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Version placeholders cần được thay bằng tổ hợp Spring Boot/Spring Cloud Contract/Gradle/Java tương thích; dependencies được quản lý qua BOM/release train phù hợp. Cấu hình `publishing`/artifact repository và wiring Gradle task publication chưa được cung cấp trong đoạn tối giản này.

### 8.1. Base class khởi tạo target và dữ liệu

Ví dụ Spring MVC:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private OrderFixture fixture;

    @BeforeEach
    void setUp() {
        fixture.resetAndSeedConfirmedOrder("ord-100", 12500L, "VND");
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Ví dụ giả định `OrderFixture` là helper do project định nghĩa, `RestAssuredMockMvc` có dependency tương ứng và generator version sử dụng adapter này. Với generated tests, phải kiểm tra source sinh ra để đảm bảo base class/lifecycle chạy đúng.

Nếu fixture không tạo order, test có thể nhận 404 và fail vì **test state**, không phải vì provider incompatible. Nhưng dù nguyên nhân fail là gì, pipeline vẫn không được tuyên bố verified PASS khi chưa sửa.

### 8.2. Kiểm tra generated test count

Đừng xem một build có exit code 0 là đủ. Cần evidence rằng:
- Contract files được generator đọc.
- Generated tests có source và compile.
- Test runner/JUnit Platform thực sự discover tests.
- Mỗi interaction được thực thi ở target phù hợp.
- Report không có lỗi và không bị skip.
- Test result gắn với đúng provider build và contract commit.

Nếu `0 tests` nhưng CI xanh, **không có bằng chứng provider verification**.

## 9. Từ contract tới stub JAR

SCC có khả năng sinh WireMock-compatible mappings rồi đóng gói vào artifact stubs. Trong Gradle workflow, task `verifierStubsJar` thường được dùng để tạo JAR chứa stub mappings.

Luồng minh họa:

```text
orders-api source commit p205
  |
  +--> contracts/*.groovy
           |
           +--> generateContractTests
           |      |
           |      +--> provider test PASS
           |
           +--> generate stubs / verifierStubsJar
                  |
                  +--> orders-api-1.4.2-stubs.jar
                           |
                           +--> publish to artifact repository
```

Tên task và task graph thực tế phụ thuộc plugin version. CI phải **chủ động đặt gate** sao cho verification PASS trước publication. Đừng suy luận task đóng gói stubs tự kiểm tra rằng test đã PASS.

Ví dụ các lệnh dành cho người học thao tác trong project, không phải lệnh thực thi khi soạn bài:

```bash
./gradlew clean test
./gradlew verifierStubsJar
./gradlew publish
```

Các task publication chỉ hoạt động khi Maven publication/repository được cấu hình; `publish` không tự biết artifact đích nếu chưa wiring.

### 9.1. Artifact identity

Một stub artifact cần thông tin để truy vết:

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| Group | `com.example.platform` | Phân vùng namespace |
| Artifact | `orders-api` | Định danh producer |
| Version | `1.4.2` hoặc immutable build version | Pin contract/stub |
| Classifier | `stubs` | Phân biệt stub JAR với application JAR |
| Extension | `jar` | Package mappings |
| Commit/digest metadata | `p205` / SHA-256 | Truy vết nội dung đã verify |

**Không overwrite cùng version của stub artifact bằng mapping khác**. Nếu nội dung contract đổi, cần version/build identity mới. Metadata artifact cho biết nó là cái gì; chỉ quy trình CI/attestation mới chứng minh nó đã qua verification.

## 10. Spring Cloud Contract Stub Runner dùng gì?

**Stub Runner** là cơ chế giúp consumer test tìm và chạy các HTTP stubs theo artifact coordinates/version. Với SCC, nó có thể lấy stub artifacts từ nguồn local hoặc repository được cấu hình, khởi chạy stub HTTP server và cho test biết port mà server đang nghe.

Một consumer không cần clone repository provider hoặc tự dựng WireMock mapping. Nó cần:
- Dependency SCC Stub Runner tương ứng.
- Artifact repository hoặc local artifacts đã được cấu hình.
- Stub coordinates của producer đúng version.
- Một HTTP client của consumer có thể trỏ tới stub server.
- Test assertions về cách client gửi request và xử lý response.

### 10.1. Local và remote mode

| Mode khái niệm | Nguồn stub | Trường hợp sử dụng |
|---|---|---|
| LOCAL | Local Maven-style artifact repository/cache | Developer/test chung máy đã install artifact |
| REMOTE | Artifact repository qua network | CI/consumer độc lập producer repository |
| CLASSPATH | Stub resources đóng gói trong test classpath | Demo, test cục bộ không cần artifact server |

Tên mode và cách khai báo chi tiết theo SCC version. Với REMOTE, URL repository và authentication nên nằm trong cấu hình môi trường/secret management, không hardcode credentials vào test source.

### 10.2. Vì sao cần pin version?

Nếu consumer test luôn lấy latest, cùng một commit consumer có thể dùng stub version khác vào ngày mai, làm kết quả không tái lập. Với release testing, pin artifact version hoặc resolved immutable digest; có thể tự động cập nhật version bằng dependency management nhưng phải ghi nhận bản đã chạy.

## 11. Ví dụ consumer test dùng Stub Runner

Ví dụ JUnit 5/Spring Boot theo convention SCC thông dụng:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {

    @StubRunnerPort("orders-api")
    int ordersStubPort;

    @Test
    void readsConfirmedOrder() {
        String baseUrl = "http://localhost:" + ordersStubPort;

        OrderClient client = new OrderClient(baseUrl);
        OrderDto order = client.findById("ord-100");

        assertEquals("ord-100", order.orderId());
        assertEquals("CONFIRMED", order.status());
        assertEquals(12500L, order.amountMinor());
    }
}
```

Đây là skeleton minh họa: `OrderClient`, `OrderDto`, imports, HTTP client và artifact repository configuration phải được dự án cung cấp; dạng `ids` và `@StubRunnerPort` cần đối chiếu SCC version đang ghim. Port `0` có ý nghĩa chọn dynamic port trong những convention Stub Runner phổ biến.

Điều cần kiểm tra:
1. Stub artifact được resolve đúng tọa độ và version.
2. Stub server khởi chạy thành công trên port trả về.
3. Consumer client **thật** gửi request, không phải test dựng response thủ công.
4. Request của consumer khớp method/path/header/query/body mapping.
5. Client parse và xử lý response đúng.
6. Test không vô tình gọi production/staging URL khi stub không khởi động.

### 11.1. Dùng đúng client bean của ứng dụng

Nếu production dùng WebClient/Feign/RestClient với interceptors, auth/tenant headers và URI builder, consumer test nên dùng đúng cấu hình đó nhưng thay base URL bằng Stub Runner port. Nếu test tạo một client giả khác, việc test xanh không chứng minh production client có gửi request đúng.

### 11.2. Xác thực stub thực sự đã được dùng

Một lỗi nguy hiểm: Stub Runner không khởi động, nhưng test vẫn gọi provider staging, rồi tình cờ PASS. Test cần pin/ghi lại resolved stub coordinates và base URL/port. Nếu không resolve được artifact, đó là **test setup failure**, không phải lý do fallback sang hệ thống thật mà không báo.

## 12. So sánh hai dạng kiểm thử consumer bằng ví dụ

Với mock viết tay:

```text
Checkout test
  -> manually registered WireMock GET /api/orders/ord-100
  -> static JSON from checkout repository
  -> Checkout client parses response
  -> PASS
```

Với verified SCC stub:

```text
Orders repo contract at version 1.4.2
  -> generated provider test PASS on orders-api build
  -> stubs artifact 1.4.2 published
  -> Checkout Stub Runner resolves version 1.4.2
  -> Checkout client calls stub HTTP port
  -> PASS
```

Cả hai consumer tests đều cần thiết cho client behavior. Chỉ đường thứ hai, **khi đủ prerequisites**, có chuỗi bằng chứng tự động nối response mock với provider implementation đã test.

| Câu hỏi | Mock viết tay | Verified SCC stub |
|---|---|---|
| Ai định nghĩa response? | Consumer developer hoặc nhóm test | Contract source được phiên bản hóa |
| Provider có bị kiểm tra với cùng expectation? | Không tự động | Có nếu generated provider tests chạy PASS |
| Drift khi provider thay response? | Dễ bỏ sót | Provider verification có thể FAIL |
| Consumer test độc lập provider runtime? | Có | Có |
| Có thể chạy offline? | Có | Có nếu đã có artifact/resources |
| Có cần artifact/version management? | Không bắt buộc | Có nếu chia sẻ giữa repositories |
| Có bảo đảm mọi edge case đúng? | Không | Không |
| Có bảo đảm deployment tương thích? | Không | Không, còn phụ thuộc versions và environment |
| Chi phí ban đầu | Thấp | Cần thiết kế contract, generation, CI và publication |
| Khả năng truy vết | Phụ thuộc tài liệu/manual process | Tốt hơn khi immutable artifact và reports đầy đủ |

## 13. Không tự động đồng nhất generated stub với verified stub

Đây là bẫy quan trọng:

```text
Contract DSL exists
  -> verifierStubsJar succeeds
  -> stub JAR published
  -> consumer test PASS
  -> team assumes provider is compatible
```

Luồng này **thiếu bước provider verification**. Có thể plugin tạo stub từ contract kể cả khi provider tests không chạy, bị exclude, bị skipped hoặc fail nhưng publication vẫn tiếp tục. Khi đó JAR là **generated stub**, chưa đủ cơ sở gọi là **verified stub**.

Một publication gate nên kiểm tra:

- Generated provider tests tồn tại.
- Tests chạy đầy đủ theo scope đã định.
- Test reports PASS.
- Contract digest/source commit không đổi sau khi test.
- Stub artifact được tạo từ cùng source.
- Artifact coordinates/version là immutable.
- Publication chỉ xảy ra sau gate đạt.
- Logs và CI run link lưu được để audit.

### 13.1. Chống “test xanh với 0 interactions”

Nếu contract DSL directory sai, `./gradlew test` có thể chạy unit tests khác và PASS. Phải có kiểm tra số generated tests hoặc đối chiếu danh sách contracts với test reports. Không có verification được thực thi thì artifact chỉ có nhãn “generated”, chưa có bằng chứng behavior.

### 13.2. Tránh publish sau failure nhờ continue-on-error

Một số pipeline dùng tùy chọn cho phép test failure không chặn job, rồi vẫn gọi `publish`. Cấu hình đó có thể hợp lý cho report-only experimental tests nhưng không phù hợp với **verified stub publication gate**. Nếu provider verification fail, phải giữ reports và chặn công bố artifact dưới nhãn verified.

## 14. Contract ownership và vòng đời thay đổi

Stub viết tay thường được sở hữu hoàn toàn bởi consumer team. SCC contract có thể do producer quản lý hoặc được phát triển qua đóng góp/PR của consumer, nhưng việc xác minh cuối cùng phải chạy trên provider implementation.

Một lộ trình thay đổi an toàn:

1. Consumer mô tả behavior mới mà nó cần.
2. Hai bên thống nhất contract (request, response, error semantics).
3. Contract được commit/versioned ở nguồn được quản lý.
4. Provider implementation hoặc fixture được cập nhật để đáp ứng.
5. SCC generated provider tests chạy PASS.
6. Stub artifact cho version mới được xuất bản.
7. Consumer cập nhật dependency sang stub version mới.
8. Consumer test chạy với client thật và verified stub.
9. Release checks đánh giá rollout/version compatibility theo quy trình dự án.

Không đơn giản đổi stub response để “nói” provider đã hỗ trợ feature mới. Những trường mới chỉ xuất hiện trong fake response không làm chúng tự xuất hiện ở API thật.

### 14.1. Consumer-driven contribution không phải quyền tự xác nhận

Consumer có thể góp contract vào provider repository, nhưng consumer không được biến PR merge thành bằng chứng provider compatible. Producer verification trên provider build là bước độc lập và cần thiết.

### 14.2. Thay đổi backward-compatible

Nếu provider thêm field JSON không bắt buộc và consumer bỏ qua unknown fields, provider có thể tương thích. Nhưng không nên tự động xóa mọi matching rule chỉ để pass. Contract nên bảo vệ chính xác fields/behavior consumer phụ thuộc; phần dư có thể được cho phép theo matching policy.

## 15. Mức độ tin cậy phụ thuộc chất lượng contract

Một verified stub không mạnh hơn những expectation đã được viết. Ví dụ contract chỉ mô tả:

```json
{"status":"CONFIRMED"}
```

Nó có thể không bảo vệ:
- Currency.
- Đơn vị amount.
- Order ID format.
- Missing/error case.
- Response headers.
- Tenant isolation.
- Pagination/filter semantics.

Tương tự, provider test chỉ dùng một fixture happy path có thể không bắt lỗi ở invalid input.

### 15.1. Interaction coverage và domain coverage

Contract testing bảo vệ những **interactions consumer thực sự cần**, không phải thay unit/integration/performance testing của provider. Muốn phát hiện validation, error paths hoặc version differences, cần thêm interactions có ý nghĩa và semantic assertions.

### 15.2. Matcher quá rộng tạo false confidence

Trong SCC, matcher như `regex('.*')` cho một ID có thể chấp nhận empty string. Nếu consumer phụ thuộc ID hợp format, hợp đồng quá lỏng cho phép provider lỗi vẫn PASS. Verified stub với matcher quá rộng vẫn có thể tạo false confidence.

### 15.3. Dữ liệu mẫu phải hợp lệ theo matcher

Trong response dùng `producer(regex(...))` và `consumer(example)`, example stub cần nằm trong miền mà provider-side matcher cho phép. Nếu provider matcher yêu cầu `trk-[0-9]{4}` nhưng stub trả `id-1`, consumer đang được huấn luyện trên payload mà provider không được phép trả.

## 16. Độ khác biệt lớn nhất: contract verification là phép kiểm độc lập

Một mock viết tay có thể được developer chỉnh để test luôn xanh:

```text
Consumer expects field orderId
Mock returns field orderId
Consumer test PASS
```

Không có lực nào buộc provider thật tiếp tục giữ `orderId`.

Với SCC verification:

```text
Consumer expects field orderId
Contract requires field orderId
Provider implementation returns id instead
Generated provider test FAIL
Stub publication blocked
```

**Lực kiểm độc lập** nằm ở việc test được thực thi trên provider code, không phải ở cách viết JSON. Chính điều này biến contract thành thỏa thuận có thể kiểm tra thay vì tài liệu chỉ để tham khảo.

Tuy nhiên, nếu provider và consumer dùng chung một thư viện DTO, cả hai có thể cùng thay đổi theo hướng không tương thích với phiên bản đang deploy. Contract testing vẫn cần version/deployment discipline; không tự bảo vệ mọi legacy consumer nếu chúng không có hợp đồng hoặc không được đưa vào selection.

## 17. Khi nào mock viết tay vẫn là lựa chọn đúng?

Không nên coi mọi mock viết tay là phản mẫu. Có những trường hợp nó là công cụ hiệu quả:

- Unit test business service không cần HTTP contract.
- Simulate network exception, timeout hoặc retry rất khó tạo từ normal stub mapping.
- Chaos/fault injection nhằm kiểm tra circuit breaker.
- Kiểm tra thuật toán nội bộ hoặc branch không phụ thuộc API thật.
- Prototype spike khi contract chưa được thống nhất.
- Edge-case synthetic data được tạo có chủ đích để kiểm tra resilience.
- Giả lập third-party API không có SCC contract hoặc không thể tự verify provider.

Điều cần làm là **gắn nhãn đúng giá trị chứng minh**:

| Bài test | Có thể khẳng định |
|---|---|
| Mockito mock test | Consumer method xử lý kết quả của dependency đã giả lập |
| Handwritten WireMock test | HTTP client xử lý request/response mẫu đã đăng ký |
| Stub Runner consumer test | HTTP client xử lý stub từ artifact có version |
| Provider contract verification | Provider build đáp ứng expectation của contract đã test |
| End-to-end môi trường triển khai | Một luồng thực có hoạt động trong environment đó, theo phạm vi test |

Không thay thế tất cả mocks bằng Stub Runner; phân tầng test để tối ưu tốc độ và bằng chứng.

### 17.1. Có thể kiểm chứng mock viết tay không?

Có. Một nhóm có thể duy trì OpenAPI/schema, chạy provider conformance tests và kiểm tra mapping viết tay với cùng golden fixtures. Khi có evidence độc lập, độ tin cậy tăng. Sự khác nhau không nằm ở chỗ file được gõ tay hay sinh máy, mà nằm ở **sự nhất quán và quy trình xác minh được thực thi**.

## 18. Negative paths và khả năng biểu diễn lỗi

Một stub chỉ có happy path có thể khiến consumer xử lý lỗi kém. Cần các interactions mà consumer thực sự phụ thuộc:

| Scenario | Request | Provider expectation | Consumer cần kiểm tra |
|---|---|---|---|
| Order tồn tại | GET /orders/ord-100 | 200 + JSON order | Parse và hiển thị |
| Order không tồn tại | GET /orders/ord-404 | 404 + error body | Phân loại not found |
| Tenant không được phép | GET cùng ID, tenant khác | 403 hoặc policy tương ứng | Không lộ dữ liệu |
| Invalid query | `page=-1` | 400 + validation error | Không retry vô hạn |
| Provider unavailable | Kết nối fail/timeout | Lỗi transport, ngoài happy-path contract | Retry/circuit breaker qua fault tests riêng |
| Conflict khi cập nhật | PATCH/PUT theo API | 409 + error contract | Hiển thị conflict, có thể refresh |

Với SCC, có thể tạo contracts riêng cho 200, 404, 400, 409... và provider tests cho từng state. Handwritten mocks thường bỏ qua error cases vì developer chỉ mô tả response phục vụ happy-path unit test. Tuy nhiên, verified stub cũng sẽ bỏ qua nếu contract author không định nghĩa chúng.

### 18.1. Đừng lạm dụng contract cho lỗi hạ tầng ngẫu nhiên

Timeout, packet loss, long-tail latency và DNS failure nên được kiểm tra bằng fault-injection/mock server hoặc integration tests có kiểm soát. Một contract HTTP response status không biểu đạt đầy đủ hành vi mất mạng. Kết hợp verified stubs với synthetic failure tests thay vì chọn một trong hai.

## 19. Quản lý phiên bản stub giữa provider và consumer

Versioning quyết định consumer test đang chạy với contract của provider build nào. Ví dụ:

```text
orders-api 1.4.1: returns orderId + status
orders-api 1.4.2: adds amountMinor + currency
orders-api 2.0.0: removes legacy orderId
```

Consumer A có thể phụ thuộc bản 1.4.1, consumer B đã nâng 1.4.2. Nếu test A tự động tải latest 2.0.0, test có thể fail theo cách không phản ánh production đang chạy phiên bản nào. Nếu luôn pin 1.4.1, test có thể bỏ lỡ việc production provider đã deploy 2.0.0. Phải tách:

- **Repeatability:** consumer test pin artifact để kết quả có thể tái lập.
- **Compatibility with target deployment:** release process kiểm tra provider/consumer versions thực tế đang chạy và định triển khai.

Stub Runner giúp sử dụng stub version; nó không tự biết service nào đang deploy production hoặc quyết định deployability trong mọi môi trường.

### 19.1. Đổi stub version có phải migration không?

Nếu stub version mới mô tả request/response khác, consumer client có thể phải thay đổi. Hãy cập nhật client, test, và release compatibility policy cùng nhau. Không coi việc tăng dependency version là bằng chứng production provider đã được deploy.

### 19.2. Tránh version động trong release pipeline

Các ký hiệu kiểu latest hoặc version wildcard có thể tiện cho thử nghiệm, nhưng release pipelines cần ghi nhận version resolved thực tế. Đừng để một pipeline build lại cùng commit ở thời điểm khác mà tải stub artifact khác rồi tạo kết quả không tái lập.

## 20. So sánh với Pact mock server và Pact Broker

Vì module dùng cả Pact và SCC, cần hiểu **verified stub** là khái niệm quy trình, không phải mọi công cụ dùng cùng artifact.

| Chủ đề | Spring Cloud Contract + Stub Runner | Pact JVM + Pact Broker |
|---|---|---|
| Contract nguồn | SCC Groovy/YAML DSL | Pact interactions từ consumer tests |
| Mock/stub cho consumer | Generated WireMock-compatible stubs / stub JAR | Pact mock server chạy từ consumer interaction |
| Provider verification | Generated tests từ SCC DSL | Provider verifier replay Pact |
| Artifact exchange | Maven/Ivy-style repository hoặc stub source | Pact Broker lưu Pact và verification records |
| Matching rules | SCC DSL consumer/producer-side | Pact matching rules/exemplars |
| Version tracking | Stub/application artifacts theo policy | Participant/application versions, branches, deployments |
| Release compatibility | Dự án cần xây dựng gate/version matrix phù hợp | Broker hỗ trợ `can-i-deploy` dựa vào evidence |
| Cần provider evidence? | Có nếu gọi stub là verified | Có nếu muốn kết luận provider đáp ứng Pact |

Pact mock server có thể được dựng trước khi provider verification chạy. Lúc đó consumer test PASS chỉ chứng minh client đáp ứng expectation của consumer. Provider verification mới bổ sung bằng chứng implementation. Tương tự, SCC stub JAR được sinh **trước khi xác minh** thì mới là generated stub, chưa có evidence.

**Không gửi SCC stub JAR lên Pact Broker và gọi nó là Pact**, trừ khi có workflow chuyển đổi/compatibility thực sự được thiết kế và kiểm tra. Không coi Pact consumer test PASS là tương đương producer verification PASS.

## 21. Security, auth và tenant trong stub tests

Một stub có thể trả 200 cho request có header bất kỳ, trong khi provider thật yêu cầu bearer token hoặc tenant context. Nếu consumer cần gửi `Authorization`/`X-Tenant-Id`, contract nên mô tả phần request quan trọng, nhưng tránh commit token thật.

Ví dụ request expectation ở mức khái niệm:

```http
GET /api/orders/ord-100
Accept: application/json
X-Tenant-Id: tenant-10
Authorization: Bearer test-token
```

Provider verification cần test security profile/fixture phù hợp. Consumer Stub Runner test phải dùng client có interceptor gửi header. Nếu provider verification tắt toàn bộ security filters để đơn giản hóa, contract có thể không chứng minh auth behavior mà production phụ thuộc.

### 21.1. Stub giúp giảm rủi ro khi test, nhưng không phải security boundary

Không dùng stub để giả lập rằng một endpoint protected sẽ chấp nhận mọi token, rồi kết luận production auth sẽ thành công. Authorization/tenant isolation cần được xác minh ở các tầng phù hợp. Stubs chỉ là mô phỏng behavior đã mô tả.

### 21.2. Không publish secrets hoặc PII vào artifact

SCC DSL, generated mappings và stub JAR có thể được chia sẻ cho nhiều repositories. Dùng customer ID giả, token thử nghiệm và dữ liệu nhân tạo. Kiểm soát repository credentials qua CI secrets, không lưu URL có token trong source hoặc logs.

## 22. Quản lý môi trường và cô lập dữ liệu khi verify provider

Provider verification với Spring Boot có thể cần database state, cache hoặc time cố định.

Ví dụ state cần:
- Order `ord-100` tồn tại.
- Status CONFIRMED.
- Tenant/customer hợp lệ.
- Amount/currency đúng.
- Không có dữ liệu từ interaction trước ảnh hưởng kết quả.

Nếu generated provider tests chạy qua `MOCKMVC`, có thể setup bằng Spring Test context phù hợp. Nếu chạy qua `EXPLICIT` và `RANDOM_PORT`, request có thể được xử lý trên thread khác transaction test. Rollback của test thread không tự dọn thay đổi do HTTP request commit, hoặc request có thể không thấy fixture chưa commit.

Provider state yếu có thể làm test flake hoặc tạo false PASS nếu dữ liệu từ lần trước tình cờ đáp ứng expectation. Một verified artifact đáng tin cần **deterministic provider verification**.

### 22.1. Isolation giữa các CI workers

Nếu provider tests chạy parallel, nhiều workers cùng seed `ord-100` vào shared database có thể ghi đè. Dùng database/schema/namespace riêng hoặc serialize suite khi cần; không để cleanup worker A xóa dữ liệu worker B. Stub Runner consumer tests thường có mock server riêng, nhưng cũng cần cách ly port, cache và client state.

## 23. Vấn đề thường gặp: stub chạy được nhưng không giống provider

| Triệu chứng | Nguyên nhân có thể | Điều tra |
|---|---|---|
| Consumer test PASS, production thiếu field | Handwritten mock stale hoặc contract thiếu field | Kiểm tra source mock/contract và provider verification |
| Generated stub JAR tồn tại, provider test chưa chạy | CI thiếu gate | Xem generated test count/reports |
| Provider verification FAIL, stub vẫn publish | Publication không phụ thuộc test status | Chặn publish khi verification không đạt |
| Consumer nhận 404 từ stub | Request path/query/header không match | Xem generated mapping và actual request |
| Consumer đọc stub version cũ | Dependency bị pin sai/cache | Xem resolved coordinates và artifact digest |
| Stub trả giá trị động format sai | Consumer-side example không khớp producer matcher | Sửa contract examples/matchers |
| Stub test gọi nhầm staging | Stub base URL không được inject | Assert resolved port/base URL |
| Provider verification PASS với 0 tests | Test discovery hoặc DSL dir sai | Kiểm tra contract count/JUnit reports |
| Provider returns 200, stub returns 404 | Stub mapping thiếu request variant | Kiểm tra contract source và artifact version |
| Provider test fail do DB row thiếu | Provider state/fixture sai | Seed đúng state trước interaction |
| Client retry/test timeout không được mô phỏng | Stub chỉ mô tả HTTP response | Dùng fault-injection tests bổ sung |
| Provider đổi semantics nhưng schema giữ nguyên | Type matcher quá rộng | Bổ sung semantic tests và versioning |

Đừng chữa mọi vấn đề bằng cách sửa stub mapping trong repository artifact. Nếu source là SCC DSL, sửa contract/test setup, tái sinh artifacts và xác minh provider; không vá generated JAR bằng tay.

## 24. Runbook lựa chọn và kiểm chứng nguồn stub

Một quy trình điều tra khi consumer test và provider hành vi khác nhau:

1. **Xác định nguồn:** mock viết tay, SCC generated stub hay Pact mock server?
2. **Pin version:** consumer đang dùng stub/contract version nào?
3. **Lấy artifact identity:** group, artifact, version, classifier, digest.
4. **Đối chiếu contract source:** field, method, path, status, headers có được mô tả không?
5. **Xem provider verification evidence:** test nào chạy, trên provider build nào, PASS/FAIL, có skip không?
6. **Xem consumer request thực:** client gửi method/path/query/header/body gì?
7. **Xem stub mapping:** request có match không, response thực từ stub là gì?
8. **Xem provider response thật:** cùng scenario/fixture có gì khác?
9. **Phân loại sai lệch:** contract thiếu, implementation bug, fixture bug, artifact stale, client bug hay semantic drift?
10. **Sửa tại nguồn có quyền sở hữu:** SCC DSL, provider implementation, consumer client hoặc test fixture.
11. **Verify lại:** provider tests, stub packaging, consumer tests và reports.
12. **Công bố version mới:** không overwrite artifact cũ, cập nhật dependency có kiểm soát.

Một sơ đồ quyết định:

```mermaid
flowchart TD
    A["Consumer test PASS but provider differs"] --> B{"Stub source?"}
    B -->|Handwritten| C["Compare mock with actual contract"]
    B -->|SCC-generated| D{"Provider verification evidence exists?"}
    B -->|Pact mock| E["Check corresponding provider Pact verification"]
    D -->|No| F["Not verified: run provider tests and gate publication"]
    D -->|Yes| G{"Same contract, artifact, provider version?"}
    G -->|No| H["Fix version/digest selection"]
    G -->|Yes| I["Inspect matcher scope, fixture, semantics"]
    C --> J["Fix source and rerun appropriate tests"]
    E --> J
    F --> J
    H --> J
    I --> J
```

## 25. Bài tập phân loại mức độ bảo đảm

### Tình huống A — WireMock được tự viết trong consumer repository

Developer tạo response mẫu giống API documentation, consumer test PASS. Không có test nào ở provider chạy với mapping đó.

**Đánh giá:** mock viết tay có giá trị cho client test nhưng không có provider compatibility evidence. Không được gọi là verified stub.

### Tình huống B — SCC DSL được commit, nhưng chỉ sinh JAR

Provider chạy `verifierStubsJar` và publish JAR; generated tests bị skip do CI cấu hình sai.

**Đánh giá:** generated stub, **chưa được xác minh**. Cần chạy provider verification thật và chặn publication nếu test không đạt.

### Tình huống C — SCC provider test PASS, consumer dùng artifact khác

Provider verify contract commit A, nhưng consumer tải artifact stub từ contract commit B do version bị overwrite.

**Đánh giá:** evidence không áp dụng cho artifact consumer đang dùng. Cần immutable version/digest, phát hành lại đúng contract và verify.

### Tình huống D — Provider test PASS với regex quá rộng

Contract chỉ yêu cầu `orderId` là string, provider trả empty string, consumer code gặp lỗi nghiệp vụ.

**Đánh giá:** verification có thực nhưng contract quá yếu. Sửa matcher/semantic assertions và consumer test để bảo vệ điều client cần.

### Tình huống E — Stub Runner PASS, release vẫn lỗi

Consumer dùng stub 1.4.2, production provider đang chạy 1.3.0 không có field mới.

**Đánh giá:** stub version không tự đảm bảo deployment compatibility. Cần inventory/contract selection hoặc release gate phù hợp environment.

### Tình huống F — Mock viết tay có kiểm thử against provider

Nhóm chạy provider conformance tests dùng cùng sample/schema và duy trì mapping theo version.

**Đánh giá:** mock viết tay có thể có evidence mạnh nếu quy trình thực sự bảo vệ chúng. Điểm khác biệt là bằng chứng, không phải việc một file được tạo bởi máy hay người.

## 26. Checklist khi dùng Stub Runner thay cho mock viết tay

- [ ] Biết rõ consumer/provider participant của integration.
- [ ] Contract mô tả đúng method, path, query, headers, status và body.
- [ ] Contract examples/matchers bảo vệ điều consumer thực sự phụ thuộc.
- [ ] Contract được versioned với source commit/digest rõ ràng.
- [ ] SCC generator đọc đúng DSL directory và sinh tests.
- [ ] Generated provider tests compile và thực sự chạy.
- [ ] Test count khác 0 khi expected có interactions.
- [ ] Provider tests PASS với fixture/target hợp lệ.
- [ ] Không skip hoặc bypass verification trên publication path.
- [ ] Stub JAR sinh từ cùng contract đã verify.
- [ ] Stub artifact có group/artifact/version/classifier rõ.
- [ ] Không overwrite artifact cùng version với nội dung mới.
- [ ] CI publication được gate bằng provider verification result.
- [ ] Consumer pin/resolves đúng stub version.
- [ ] Stub Runner server khởi chạy trên port test biết được.
- [ ] Consumer test dùng HTTP client thật và đúng base URL stub.
- [ ] Test assertions kiểm tra parsing và behavior của consumer.
- [ ] Có negative/error scenarios consumer cần.
- [ ] Unit/semantic tests kiểm tra những invariant mà contract chỉ mô tả một phần.
- [ ] Không sử dụng token/PII production trong contract/stub artifacts.
- [ ] Database/cache/provider state được cô lập khi verification.
- [ ] Consumer test không nhầm stub với production/staging endpoint.
- [ ] Pact mock/verification evidence không bị nhầm với SCC stub JAR.
- [ ] Release policy tính tới version thực tế ở target environment.
- [ ] Nếu lỗi do contract, sửa nguồn DSL và tái sinh artifact thay vì chỉnh generated mapping.
- [ ] Có đường truy vết từ consumer test → artifact → contract → provider test report → provider build.

## Kết luận

**Mock viết tay** là mô phỏng do developer duy trì; nó giúp consumer test nhanh nhưng có thể lệch với provider vì không có kiểm tra độc lập bắt buộc. **Stub được xác minh** là mô phỏng sinh từ contract có phiên bản mà provider implementation đã được kiểm tra thành công theo cùng expectation; khi được đóng gói và publish đúng artifact, consumer có thể dùng Stub Runner để kiểm tra client mà không khởi động provider thật.

Cần nhớ ba giới hạn. Thứ nhất, **stub được sinh không tự động là stub đã verify**: provider tests phải thực sự chạy PASS và publication phải được gate. Thứ hai, verification mạnh hay yếu phụ thuộc chất lượng contract, matching rules và test state; nó không chứng minh mọi behavior hay môi trường production. Thứ ba, stub version được dùng trong consumer test không tự chứng minh version đang deploy tương thích. Khi kết hợp SCC contract DSL, generated provider tests, immutable stub artifacts, Stub Runner consumer tests và release/version discipline, nhóm Java/Spring thu được feedback nhanh hơn và ít rủi ro contract drift hơn so với việc chỉ duy trì các bản mô phỏng HTTP rời rạc.

