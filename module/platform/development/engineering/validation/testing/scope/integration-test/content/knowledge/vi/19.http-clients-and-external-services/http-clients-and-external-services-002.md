# WireMock hoặc công cụ tương đương cho request và response có kiểm soát

## 1. Bài toán: giữ HTTP client thật, nhưng kiểm soát dịch vụ bên ngoài

Giả sử một hệ thống học trực tuyến ghi danh học viên vào khóa học, sau đó gọi **Access Partner API** để cấp quyền truy cập tài liệu. Ứng dụng Spring Boot dùng `RestClient` để gửi `POST /v1/grants`. Nếu unit test chỉ dùng `when(partnerClient.grant(...)).thenReturn(...)`, test có thể xanh dù HTTP adapter thực tế:

- Gửi sai URL hoặc HTTP method.
- Bỏ header `Authorization`, `Content-Type` hoặc `X-Idempotency-Key`.
- Serialize `userId` vào trường `courseId`, hoặc đảo hai UUID.
- Không parse đúng body `201`, `400`, `409` và `503`.
- Dùng timeout không hợp lý, retry thiếu giới hạn hoặc thay idempotency key ở mỗi lần thử.
- Giữ transaction database mở trong lúc đợi dịch vụ ngoài rồi commit sai trạng thái khi partner thất bại.

Gọi thẳng production từ CI không giải quyết được vấn đề: nó phụ thuộc mạng, quota, tình trạng đối tác và có thể tạo **side effect thật**. Một sandbox cũng thường khó chủ động trả JSON lỗi, `429`, connection reset hay timeout đúng lúc.

**WireMock** hoặc một HTTP stub server tương đương cung cấp đầu bên kia của kết nối HTTP trên môi trường test. Ứng dụng vẫn dùng **client adapter, JSON serializer, interceptor, error handler và retry policy thật**, nhưng test sở hữu server và quyết định response. WireMock ghi lại request để test kiểm tra method, path, query, headers, body và số lần gọi.

Đây là bài thuộc chương **HTTP client và dịch vụ ngoài** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module hướng tới kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc bên ngoài, thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trong CI.

> Nguyên tắc: **mock ở phía dịch vụ đối tác, không mock chính HTTP client đang cần kiểm chứng.** Kết quả WireMock chỉ chứng minh ứng dụng tuân theo hợp đồng đã stub; nó không tự chứng minh provider production đang vận hành như vậy.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt mock client và stub server, chọn test boundary phù hợp với lỗi cần bắt.
2. Chạy WireMock trên cổng động và kết nối Spring Boot qua `@DynamicPropertySource`.
3. Viết request matchers theo method, URL, query, header, JSON; xác minh request journal.
4. Chủ động tạo response `2xx`, `4xx`, `5xx`, malformed JSON, delay và connection reset.
5. Kiểm chứng retry, backoff, idempotency và xử lý lỗi mạng có giới hạn.
6. Cô lập mappings, scenarios, journal, test fixture và lifecycle Spring context.
7. Kết hợp WireMock với PostgreSQL/Kafka Testcontainers khi cần quan sát side effect.
8. Thiết kế test đủ sâu nhưng không suy diễn quá phạm vi đã kích hoạt.

## 2. Chọn ranh giới test trước khi chọn thư viện

| Ranh giới | Thành phần thật | Thành phần được thay | Bằng chứng hợp lệ |
| --- | --- | --- | --- |
| **Unit test service** | Business logic của service | `PartnerAccessPort` giả | Phân nhánh business success/failure |
| **Client HTTP adapter** | `RestClient`/`WebClient`, mapper, interceptors | HTTP server đối tác bằng WireMock | URL, headers, JSON, status/error mapping, HTTP retry |
| **Spring REST client slice** | Spring message converters và client | Mock request factory/server | Cấu hình serialization/client trong slice, chưa có HTTP socket thật |
| **Service + client** | Service bean, HTTP adapter | HTTP partner | Business mapping lỗi và orchestration |
| **Service + database + partner** | Service/repository, PostgreSQL, HTTP adapter | HTTP partner | DB side effect và outbound contract |
| **API + database + partner** | MVC, security, service, DB, HTTP adapter | HTTP partner | Request inbound và side effects qua nhiều tầng |
| **Kafka consumer + partner** | Kafka listener, client, broker | HTTP partner | Event → HTTP, retry/DLQ, idempotency |
| **Sandbox smoke** | Ứng dụng triển khai, network/provider sandbox | Không hoặc ít | Contract drift, credentials và topology ở môi trường được phép |

```mermaid
flowchart LR
    J["JUnit test"] --> C["Spring TestContext"]
    C --> App["Application service"]
    App --> Client["PartnerAccessClient thật"]
    Client -->|"HTTP tới cổng động"| Stub["WireMock HTTP server"]
    Stub --> Journal["Request journal"]
    App --> Repo["Repository thật nếu trong scope"]
    Repo --> PG[("PostgreSQL Testcontainer")]
    J -. "Kiểm chứng request" .-> Journal
    J -. "Đọc side effect" .-> PG
```

Một `@WebMvcTest` với `@MockitoBean PartnerAccessClient` có thể là test đúng cho controller contract; nhưng nó không kiểm tra outbound HTTP. Một bài WireMock test chỉ gọi client adapter lại không cần khởi tạo database. **Không dùng annotation `@SpringBootTest` như bằng chứng tự thân**: hãy nhìn vào code thực sự chạy và các oracle được assert.

## 3. Hợp đồng HTTP minh họa: cấp quyền khóa học

Yêu cầu gửi từ ứng dụng:

```http
POST /v1/grants HTTP/1.1
Content-Type: application/json
Accept: application/json
X-Idempotency-Key: 72bb8f5e-083a-48d0-8485-25c163d59ec7

{
  "userId": "11111111-1111-4111-8111-111111111111",
  "courseId": "22222222-2222-4222-8222-222222222222",
  "accessMode": "FULL"
}
```

Phản hồi minh họa:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"grantId":"grant-123","status":"ACTIVE"}
```

| Status/tình huống | Ý nghĩa hợp đồng giả định | Kỳ vọng ở client |
| --- | --- | --- |
| `201` | Quyền vừa được cấp | Parse `grantId`, `status`; kiểm tra field bắt buộc |
| `400` | Body không đúng schema | Không retry tự động |
| `401/403` | Authentication/authorization thất bại | Không coi thành công; phân loại lỗi đúng |
| `404` | User/course không tồn tại ở partner | Map lỗi theo contract |
| `409` | Conflict hoặc duplicate operation | Không giả định là thành công nếu chưa đọc error contract |
| `429` | Rate limit | Chính sách retry hữu hạn, xét `Retry-After` |
| `500/503` | Lỗi đối tác | Retry/fallback/pending theo policy |
| Connection reset/timeout | Không có response tin cậy | Remote **có thể đã xử lý**; giữ idempotency key |
| `201` nhưng JSON sai | Response vi phạm contract | Báo lỗi parse/validation, không báo success giả |

Đây là contract học thuật, không phải hợp đồng thật của nhà cung cấp cụ thể. HTTP status phải gắn với tài liệu API đã ký kết, thay vì mặc định `409` luôn idempotent hoặc `404` luôn vĩnh viễn.

**Fixture:** dùng `userId` và `courseId` khác nhau để phát hiện mapper đảo trường; dùng `requestId` riêng cho thao tác mới. Trong retry của **cùng thao tác**, phải giữ nguyên idempotency key.

## 4. WireMock và công cụ tương đương

| Công cụ | Cơ chế | Phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **WireMock** | HTTP server stub, matchers, faults, scenarios, request journal | HTTP client thật, response nhiều nhánh và retry | Stub không phải provider production |
| **OkHttp MockWebServer** | Server HTTP test với hàng đợi response và recorded requests | HTTP client test có chuỗi request đơn giản | Matching/state-machine thường do test tự quản |
| **Spring MockRestServiceServer** | Chặn Spring client request ở mức request factory | `RestTemplate`/`RestClient` trong test slice | Không đi qua HTTP socket thật |
| **MockServer** | HTTP expectations và verification | Matcher phức tạp, mô phỏng endpoint | API/lifecycle khác WireMock |
| **Provider sandbox** | Endpoint do đối tác cung cấp | Smoke auth, contract drift, TLS/network | Phụ thuộc quota/network, khó tạo lỗi hiếm |

**Lựa chọn thực dụng:** dùng WireMock khi cần khẳng định client thực sự gửi HTTP đúng contract và nhận response có kiểm soát. Dùng MockRestServiceServer khi chỉ cần kiểm tra Spring client ở mức request factory; dùng provider sandbox riêng để đối chiếu contract định kỳ, không làm dependency cho mọi PR.

## 5. Những thành phần của WireMock

WireMock gồm:

- **Stub mapping:** request pattern → response definition.
- **Request matcher:** method, path, query, header, cookie, JSONPath, JSON structure, XML/XPath… tùy giao thức.
- **Response definition:** status, headers, JSON/body, delay và network fault.
- **Request journal:** lịch sử các request thật server đã nhận.
- **Scenario state:** lần đầu trả `503`, lần sau `201`, hoặc chuỗi polling.
- **Priority:** lựa chọn stub khi nhiều pattern match.
- **Reset:** làm sạch mappings, scenario và requests trước khi test tiếp theo dùng cùng server.

```mermaid
sequenceDiagram
    participant Test as JUnit
    participant App as Real HTTP client
    participant WM as WireMockServer
    participant RJ as Request journal
    Test->>WM: Đăng ký stub POST /v1/grants → 201
    Test->>App: grantAccess(command)
    App->>WM: HTTP POST JSON + headers
    WM->>RJ: Ghi request
    WM->>WM: Match stub
    WM-->>App: HTTP 201 JSON
    App-->>Test: Parsed DTO
    Test->>WM: verify(1, matching request)
    WM-->>Test: Bằng chứng request
```

Một stub quá rộng, chẳng hạn mọi `POST` đều trả `201`, có thể che bug sai path/headers/body. Một stub quá chặt theo header tự sinh hoặc thứ tự JSON fields có thể gây test giòn. **So khớp những phần contract thật sự yêu cầu, rồi dùng request journal để khẳng định tác động đã xảy ra.**

## 6. Dependencies và property cấu hình

Với ứng dụng Spring Boot 3.2+ sử dụng `RestClient`, những dependency phổ biến gồm Spring Web, JUnit/Spring Boot Test và WireMock 3.x. Ví dụ **Gradle Groovy DSL**:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'

    // Minh họa họ API WireMock 3.x; pin version theo
    // version catalog/chính sách bảo trì của dự án.
    testImplementation 'org.wiremock:wiremock:3.9.2'

    // Chỉ cần thêm nếu bài test dùng PostgreSQL thật.
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
    runtimeOnly 'org.postgresql:postgresql'
}
```

Con số version là ví dụ cú pháp, **không khẳng định phiên bản mới nhất**. Cần chọn version được dự án phê duyệt, phù hợp Java/JUnit và cập nhật bảo mật khi triển khai. `@AutoConfigureWireMock` thuộc tích hợp Spring Cloud Contract WireMock nếu có dependency tương ứng, **không phải annotation mặc định của Spring Boot Test**.

URL đối tác là cấu hình chứ không hardcode trong client:

```yaml
partner:
  access:
    base-url: https://sandbox.partner.example.invalid
```

Địa chỉ `.invalid` minh họa một URL không thể vô tình gọi production. Trong test, property được thay thành URL của WireMock cổng động. Với nhiều đối tác, phải dùng **base URL riêng cho từng adapter**, tránh gửi nhầm payload/credential sang host khác.

## 7. Adapter Spring RestClient thật để kiểm thử

### 7.1. DTO và command

```java
import java.util.UUID;

public record GrantAccessCommand(
    UUID userId,
    UUID courseId,
    UUID requestId
) {}

public record GrantAccessRequest(
    UUID userId,
    UUID courseId,
    String accessMode
) {}

public record GrantAccessResponse(
    String grantId,
    String status
) {}
```

DTO partner là mô hình giao thức, không nên expose trực tiếp entity JPA. Khi đối tác dùng snake_case, cần `@JsonProperty` hoặc mapper rõ thay vì giả định hai hệ thống có quy ước giống nhau.

### 7.2. Client bean

```java
import java.util.Objects;

import org.springframework.core.env.Environment;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class PartnerAccessClient {
    private final RestClient http;

    public PartnerAccessClient(
            RestClient.Builder builder, Environment environment) {
        String baseUrl = environment.getRequiredProperty(
            "partner.access.base-url");
        this.http = builder.baseUrl(baseUrl).build();
    }

    public GrantAccessResponse grant(GrantAccessCommand command) {
        var body = new GrantAccessRequest(
            command.userId(), command.courseId(), "FULL");

        GrantAccessResponse result = http.post()
            .uri("/v1/grants")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .header("X-Idempotency-Key",
                    command.requestId().toString())
            .body(body)
            .retrieve()
            .body(GrantAccessResponse.class);

        return Objects.requireNonNull(
            result, "Partner returned empty response body");
    }
}
```

Ví dụ dùng Spring Framework 6.1+/Spring Boot 3.2+ có `RestClient` và Jackson/message converters phù hợp. `retrieve()` thường ném exception cho HTTP 4xx/5xx, trừ khi ứng dụng cài status handler khác.

**Chưa có trong ví dụ:** timeout, retry, response validation sâu, authentication header và typed business errors. Chúng phải được cấu hình/kiểm tra riêng. Không mặc định `RestClient` tự retry các POST bị lỗi.

### 7.3. Những bug mà WireMock phải bắt

| Bug ở adapter | Bằng chứng |
| --- | --- |
| HTTP method sai | `postRequestedFor` |
| Path thiếu `/v1` | `urlEqualTo("/v1/grants")` |
| Header idempotency không gửi | `withHeader` + `verify` |
| Đảo `userId`/`courseId` | Hai UUID riêng + JSONPath matcher |
| Gửi JSON thiếu `accessMode` | JSONPath hoặc strict JSON matcher |
| Parse sai `grantId` | Assert `GrantAccessResponse` |
| Gửi hai request khi không bật retry | `verify(1, ...)` |

## 8. Server cổng động và thời điểm startup

### 8.1. WireMockServer

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import static com.github.tomakehurst.wiremock.core
    .WireMockConfiguration.wireMockConfig;

// Bên trong test fixture setup, không phải Java top-level:
WireMockServer partner = new WireMockServer(
    wireMockConfig().dynamicPort());
partner.start();

String baseUrl = partner.baseUrl(); // HTTP localhost + port động.

// Sau khi toàn bộ test dùng server đã hoàn tất:
partner.stop();
```

Cổng động tránh xung đột khi CI chạy nhiều worker và không đòi cổng 8080/8089 cố định.

### 8.2. JUnit Jupiter extension

WireMock 3.x hỗ trợ JUnit extension:

```java
@RegisterExtension
static WireMockExtension partner = WireMockExtension.newInstance()
    .options(wireMockConfig().dynamicPort())
    .build();
```

Extension quản lý lifecycle tiện lợi. Tuy nhiên, khi dùng `@DynamicPropertySource`, phải bảo đảm server **đã start trước lúc Spring resolve URL**. Vì Spring context có thể được dựng trong lifecycle extension, không nên mặc định một `@BeforeAll` tùy ý luôn chạy kịp. Ví dụ tiếp theo dùng WireMockServer tĩnh start ngay khi class được khởi tạo, giúp thứ tự rõ ràng.

## 9. Spring Boot integration test: RestClient thật gọi WireMock

Mục tiêu: lấy `PartnerAccessClient` từ `ApplicationContext` thật, thay **duy nhất** base URL của partner, gọi client và xác minh HTTP request/response. Không mock client hoặc `RestClient.Builder`.

### 9.1. Cấu hình lớp JUnit

```java
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core
    .WireMockConfiguration.wireMockConfig;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Tag("integration")
@Tag("http-partner")
@SpringBootTest
@ActiveProfiles("test")
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class PartnerAccessClientIT {

    private static final WireMockServer partner =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        partner.start();
    }

    @DynamicPropertySource
    static void partnerEndpoint(DynamicPropertyRegistry registry) {
        registry.add("partner.access.base-url", partner::baseUrl);
    }

    @Autowired PartnerAccessClient client;

    @BeforeEach
    void resetWireMockState() {
        partner.resetAll();
    }

    @AfterAll
    static void closeWireMock() {
        partner.stop();
    }

    // Các test method ở những mục tiếp theo.
}
```

**Điều kiện:** WireMock 3.x, JUnit Jupiter, Spring Boot và `PartnerAccessClient` của mục 7 phải có trên classpath. `@DirtiesContext(AFTER_CLASS)` giúp tránh dùng lại Spring context chứa client trỏ cổng WireMock đã dừng sau class. Trong hệ thống lớn có thể thay bằng server có vòng đời cùng context hoặc quản lý tập trung; không đặt `@DirtiesContext` lên mọi method chỉ để reset request journal.

### 9.2. Success: stub request chính xác, kiểm tra parsed response

```java
@Test
void postsExpectedPayloadAndParsesPartnerResponse() {
    UUID userId = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");
    UUID courseId = UUID.fromString(
        "22222222-2222-4222-8222-222222222222");
    UUID requestId = UUID.randomUUID();

    partner.stubFor(post(urlEqualTo("/v1/grants"))
        .withHeader("X-Idempotency-Key",
            equalTo(requestId.toString()))
        .withHeader("Content-Type",
            containing("application/json"))
        .withRequestBody(matchingJsonPath(
            "$.userId", equalTo(userId.toString())))
        .withRequestBody(matchingJsonPath(
            "$.courseId", equalTo(courseId.toString())))
        .withRequestBody(matchingJsonPath(
            "$.accessMode", equalTo("FULL")))
        .willReturn(aResponse()
            .withStatus(201)
            .withHeader("Content-Type", "application/json")
            .withBody("""
                {"grantId":"grant-123","status":"ACTIVE"}
                """)));

    GrantAccessResponse result = client.grant(
        new GrantAccessCommand(userId, courseId, requestId));

    assertThat(result.grantId()).isEqualTo("grant-123");
    assertThat(result.status()).isEqualTo("ACTIVE");

    partner.verify(1,
        postRequestedFor(urlEqualTo("/v1/grants"))
            .withHeader("X-Idempotency-Key",
                equalTo(requestId.toString()))
            .withRequestBody(matchingJsonPath(
                "$.userId", equalTo(userId.toString())))
            .withRequestBody(matchingJsonPath(
                "$.courseId", equalTo(courseId.toString()))));
}
```

**Ba lớp bằng chứng:**

1. **Stub matcher** chỉ trả `201` nếu request phù hợp các điều kiện đã định.
2. **Result assertions** chứng minh HTTP client deserialize response `201` thành DTO đúng giá trị.
3. **Request journal verification** chứng minh server đã nhận một HTTP POST có URL/header/body đúng.

Một lời gọi `assertThat(result).isNotNull()` sẽ bỏ sót mapper trả sai `grantId`. Một stub trả `201` cho mọi request sẽ bỏ sót URL hoặc header sai. Kết hợp hai chiều request và response để tránh “xanh giả”.

### 9.3. Kiểm chứng không có request thừa

```java
partner.verify(1,
    postRequestedFor(urlEqualTo("/v1/grants")));
partner.verify(0,
    deleteRequestedFor(urlMatching("/v1/grants/.*")));
```

Trong kịch bản không bật retry, `verify(1,...)` giúp phát hiện client phát hai POST. Nếu ứng dụng có retry theo policy, **không** mặc định một lần request là đúng; assertion count phải bám vào cấu hình thực.

## 10. Request matchers: bắt đúng hợp đồng, không làm test giòn

### 10.1. Method và URL

`urlEqualTo("/v1/grants")` kiểm tra URL tương đối với đúng path và query string. Nếu endpoint có query params, nên dùng `urlPathEqualTo` và match param riêng:

```java
partner.stubFor(get(urlPathEqualTo("/v1/eligibility"))
    .withQueryParam("userId",
        equalTo(userId.toString()))
    .withQueryParam("courseId",
        equalTo(courseId.toString()))
    .willReturn(okJson("""
        {"eligible":true}
        """)));
```

`urlPathEqualTo` chỉ so path; `withQueryParam` kiểm tra tên/giá trị query không phụ thuộc thứ tự các param. Khi ứng dụng gửi UTF-8, tên có dấu hoặc ký tự cần URL encode, thêm test xác minh encoding thực thay vì chỉ dùng chuỗi ASCII.

### 10.2. JSON structure, JSONPath và body raw

So nội dung JSON theo cấu trúc thường tốt hơn so raw string:

```java
// Đây là matcher expression, dùng bên trong stubFor/verify.
withRequestBody(matchingJsonPath(
    "$.courseId", equalTo(courseId.toString())))

withRequestBody(equalToJson("""
    {
      "userId":"11111111-1111-4111-8111-111111111111",
      "courseId":"22222222-2222-4222-8222-222222222222",
      "accessMode":"FULL"
    }
    """))
```

- **JSONPath:** tốt khi chỉ một số trường là contract và có trace/request ID động.
- **JSON structural matcher:** tốt khi body nhỏ, schema rõ; so cấu trúc thay vì thứ tự object keys và khoảng trắng.
- **Raw text matcher:** chỉ thích hợp khi chính byte/string representation thuộc contract (chẳng hạn chữ ký hay XML canonicalized phù hợp).

Khi yêu cầu **không cho phép trường dư**, phải dùng matcher/JSON Schema policy đủ strict. Khi trường không thuộc hợp đồng có thể biến đổi, đừng assert toàn bộ JSON byte-for-byte làm test flake.

### 10.3. Headers và content negotiation

WireMock có thể kiểm tra:

```java
withHeader("Content-Type", containing("application/json"))
withHeader("Accept", containing("application/json"))
withHeader("X-Idempotency-Key", equalTo(requestId.toString()))
```

Đây là những biểu thức matcher để chèn vào rule. HTTP header names không phân biệt hoa/thường theo giao thức; kiểm tra semantic value, không dựa thứ tự. Một số client có thể thêm `User-Agent` hoặc `Content-Length`: chỉ assert những header đó nếu thật sự nằm trong contract.

Nếu request cần `Authorization`, dùng **test-only token** và mask nó trong log. Không ghi bearer token production trong stub, Git hoặc CI report. Với HMAC, dùng secret giả trong test và kiểm tra chữ ký bằng golden payload độc lập.

### 10.4. Multipart, XML và form data

Với `multipart/form-data`, boundary là dữ liệu động nên không so toàn bộ byte body theo chuỗi cố định. Với XML, nên dùng XPath/structural matcher, chú ý namespace, BOM và encoding. Với form urlencoded, match các form params thay vì dùng `equalTo` raw body dễ thay đổi thứ tự. **Chọn matcher theo loại giao thức của endpoint**, không ép mọi thứ thành JSON.

## 11. Request journal: bằng chứng client đã gửi gì

WireMock không chỉ trả response; nó còn lưu request journal để verify:

```java
partner.verify(1,
    postRequestedFor(urlEqualTo("/v1/grants"))
        .withHeader("X-Idempotency-Key",
            equalTo(requestId.toString())));
```

### Trường hợp không được gọi partner

Nếu application validation từ chối command trước khi gọi adapter:

```java
// Sau khi đã kích hoạt service/controller với input không hợp lệ.
partner.verify(0,
    postRequestedFor(urlEqualTo("/v1/grants")));
```

Với một request đồng bộ mà validation dừng trước HTTP client, verify zero có ý nghĩa. Với Kafka listener hoặc job bất đồng bộ, **verify zero ngay sau publish không chứng minh không có request**, vì listener có thể chưa chạy. Phải đợi xử lý hoàn tất (ack, terminal status, DLQ) rồi mới assert âm tính.

### Khi request không match stub

Hãy kiểm tra method, URL, query, headers và raw body đã nhận trong journal; sau đó xem scenario state và priority. Không thêm một wildcard stub trả 200 để làm test xanh, vì nó che đi chính sai khác cần phát hiện.

### Reset state giữa test

`partner.resetAll()` là cách đơn giản để reset mappings, scenario và request journal khi server thuộc về một test class và không có test khác dùng chung. Nếu nhiều test chạy song song cùng server, reset của A có thể xóa mapping của B. Nên dùng server riêng, tách test execution hoặc điều phối resource có chủ đích.

## 12. Kiểm tra response lỗi HTTP và adapter error mapping

`RestClient.retrieve()` thường ném exception khi nhận status 4xx/5xx nếu không có custom status handler. Ví dụ một test adapter **chưa bật retry**:

```java
import org.springframework.web.client.RestClientResponseException;

@Test
void partner503IsNotReportedAsSuccess() {
    partner.stubFor(post(urlEqualTo("/v1/grants"))
        .willReturn(aResponse()
            .withStatus(503)
            .withHeader("Content-Type", "application/json")
            .withBody("""
                {"code":"SERVICE_UNAVAILABLE"}
                """)));

    GrantAccessCommand command = new GrantAccessCommand(
        UUID.randomUUID(), UUID.randomUUID(), UUID.randomUUID());

    assertThatThrownBy(() -> client.grant(command))
        .isInstanceOf(RestClientResponseException.class);

    partner.verify(1,
        postRequestedFor(urlEqualTo("/v1/grants")));
}
```

Nếu ứng dụng đã map `503` thành custom `PartnerTemporarilyUnavailable` hoặc có retry, assertion phải thay theo code production, không ép client trả exception mặc định.

### Đặt business meaning tại boundary

Một adapter có thể chuyển HTTP errors thành lỗi nội bộ:

```java
public GrantAccessResponse grant(GrantAccessCommand command) {
    try {
        return invokePartner(command);
    } catch (RestClientResponseException ex) {
        if (ex.getStatusCode().value() == 409) {
            throw new PartnerConflictException(ex);
        }
        if (ex.getStatusCode().value() == 429
                || ex.getStatusCode().is5xxServerError()) {
            throw new PartnerTemporarilyUnavailable(ex);
        }
        throw new PartnerIntegrationException(ex);
    }
}
```

`invokePartner` và các exception ở đây là phần **giả định cần triển khai** của ứng dụng, không phải code biên dịch được nếu chỉ copy đoạn này. Quy tắc là **phân biệt lỗi validation, auth, business conflict và transient failure**; không đổi mọi HTTP lỗi thành `200` hoặc một message “unknown” không thể retry có kiểm soát.

### Ma trận lỗi để kiểm thử

| Lỗi bên đối tác | Có HTTP status? | Oracle cần có |
| --- | --- | --- |
| `400` payload sai | Có | Typed error, không retry payload sai |
| `401/403` | Có | Credential/policy error, không báo đã cấp quyền |
| `404` | Có | Mapping theo ý nghĩa resource của partner |
| `409` | Có | Phân biệt duplicate đã xử lý với conflict khác |
| `429` | Có | Retry budget và `Retry-After` theo policy |
| `500/503` | Có | Retry/pending/typed error, không success giả |
| Timeout | Có thể không | Không kết luận partner chưa thực hiện side effect |
| Reset kết nối | Có thể không | Network error mapping và idempotency |
| `201` nhưng JSON sai | Có | Response validation, không dùng field null như success |

## 13. Timeout và network faults có kiểm soát

### 13.1. Timeout phải là cấu hình của HTTP client thật

Ví dụ cấu hình factory trong Spring Framework 6.x:

```java
import org.springframework.http.client
    .SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
    new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(300); // milliseconds
factory.setReadTimeout(500);    // milliseconds

RestClient restClient = RestClient.builder()
    .requestFactory(factory)
    .baseUrl(partnerBaseUrl)
    .build();
```

Đoạn này minh họa cấu hình factory; `partnerBaseUrl` là URL test đã cung cấp, không phải biến hiện hữu trong mọi class. Với Apache HttpClient/JDK/Reactor Netty, các API connect/read/response timeout khác nhau. **Test muốn kiểm tra timeout production phải dùng cùng client stack và config được application chọn.**

### 13.2. Trả response chậm

```java
partner.stubFor(post(urlEqualTo("/v1/grants"))
    .willReturn(aResponse()
        .withFixedDelay(1500)
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"grantId":"late","status":"ACTIVE"}
            """)));
```

Nếu client có read timeout 500 ms, bài test có thể assert timeout. Nhưng timing rất dễ flake trên CI; đặt ngưỡng chênh đủ lớn, tách test này khỏi các test nhanh và assert **loại lỗi/policy** chứ không đòi đúng 500 ms từng lần chạy.

### 13.3. Fault cấp kết nối khác HTTP 503

```java
import com.github.tomakehurst.wiremock.http.Fault;

partner.stubFor(post(urlEqualTo("/v1/grants"))
    .willReturn(aResponse()
        .withFault(Fault.CONNECTION_RESET_BY_PEER)));
```

Với `503`, client nhận status response; với connection reset, client có thể không nhận status hợp lệ. Không gộp hai lỗi vào cùng giả định “partner chắc chắn chưa xử lý request”. WireMock fault không mô phỏng đầy đủ DNS resolver, TLS handshake, corporate proxy hay network partition; các kịch bản này có thể cần fault proxy hoặc smoke test riêng.

### Khi nào dùng mock exception thay WireMock?

Nếu chỉ cần unit-test `AccessProvisioningService` xử lý `PartnerTimeoutException`, một fake adapter ném lỗi là nhanh và đủ. Nếu muốn kiểm tra **client factory timeout, HTTP status handling và socket behavior**, WireMock delay/fault test là đúng ranh giới.

## 14. Retry và idempotency: WireMock scenario, không dựa vào sleep

WireMock điều khiển response, **không tự bật retry** cho ứng dụng. Retry phải có trong production adapter hoặc resilience layer (ví dụ Spring Retry/Resilience4j) với budget và backoff cụ thể.

### 14.1. Trả 503 một lần rồi 201

```java
import static com.github.tomakehurst.wiremock.stubbing
    .Scenario.STARTED;

partner.stubFor(post(urlEqualTo("/v1/grants"))
    .inScenario("temporary-failure")
    .whenScenarioStateIs(STARTED)
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("recovered"));

partner.stubFor(post(urlEqualTo("/v1/grants"))
    .inScenario("temporary-failure")
    .whenScenarioStateIs("recovered")
    .willReturn(aResponse()
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"grantId":"grant-recovered","status":"ACTIVE"}
            """)));
```

Trong **một test dùng adapter đã được cấu hình retry thực sự**:

```java
GrantAccessCommand command = new GrantAccessCommand(
    UUID.randomUUID(), UUID.randomUUID(), UUID.randomUUID());

GrantAccessResponse result = retryingClient.grant(command);
assertThat(result.status()).isEqualTo("ACTIVE");

partner.verify(2,
    postRequestedFor(urlEqualTo("/v1/grants"))
        .withHeader("X-Idempotency-Key",
            equalTo(command.requestId().toString())));
```

`retryingClient` là tên placeholder của bean có policy retry, không phải `client` tối giản ở mục 7. Nếu adapter không retry, kịch bản phải kết thúc ở `503`; test đòi hai request trong trường hợp đó là **test sai**.

### 14.2. Những invariant cần giữ

| Invariant | Lý do |
| --- | --- |
| Số lần thử tối đa | Không gây retry storm khi đối tác lỗi dài |
| Giữ nguyên `X-Idempotency-Key` | Partner có thể deduplicate một thao tác |
| Giữ nguyên business payload | Không được retry sang course/user khác |
| Chỉ retry status phù hợp | Không lặp `400` sai schema vô nghĩa |
| Backoff hữu hạn | Không vượt quota và không giữ thread vô hạn |
| Có terminal error khi hết budget | Không báo success giả |
| Quan sát request journal | Đếm đúng attempts và headers từng request |

### 14.3. POST retry sau timeout có thể tạo side effect kép

Partner có thể **đã cấp quyền và commit**, nhưng response `201` bị mất trên mạng. Client timeout, gửi lại POST. Nếu mỗi attempt dùng request ID mới, có thể tạo hai quyền. Bởi vậy, retry phải dựa trên idempotency/reconciliation theo contract, không chỉ vì lỗi “trông tạm thời”.

WireMock giúp verify key **không đổi** qua các attempt; nó không tự chứng minh provider production thực sự deduplicate. Điều đó cần contract test/sandbox ở ranh giới khác.

### 14.4. Không dùng thời gian thực để điều khiển thứ tự retry

Đừng viết `Thread.sleep(2000)` rồi đếm request. Với synchronous retry, chờ call trả về; với async retry, dùng Awaitility hoặc terminal status có timeout rồi mới verify. Nếu test cần đo backoff, hãy kiểm tra policy/clock scheduler có thể điều khiển được ở một test riêng, không assert thời gian thực quá sát.

## 15. Stateful scenarios, polling và ưu tiên stub

Scenario state hữu ích với giao thức nhiều bước:

```text
POST /v1/grants → 202 {"operationId":"op-42"}
GET /v1/operations/op-42 → 200 {"status":"PENDING"}
GET /v1/operations/op-42 → 200 {"status":"ACTIVE"}
```

Test cần assert số lần polling, timeout, URL operation ID và trạng thái cuối. Nếu nhiều test dùng chung WireMock, scenario name/state có thể bị nhiễm lẫn nhau; dùng server riêng hoặc scenario ID riêng và reset có kiểm soát.

Một endpoint chỉ cần trả `404` không cần scenario state. Stub càng ít state càng dễ hiểu và ít order dependency.

### Priority

Khi có nhiều stub match cùng request, WireMock có cơ chế priority. Đừng thêm stub wildcard `any(urlMatching(".*"))` ưu tiên cao trả `200`: nó có thể nuốt request sai path. Hãy dùng matcher đặc hiệu và chỉ đặt fallback khi thật sự muốn xác minh response cho unmatched requests.

### Response sequence và idempotency

Một scenario `503 → 201` mô phỏng partner hồi phục, **không** mô phỏng partner deduplicate request trùng. Muốn test idempotency của **ứng dụng**, assert key/payload và state DB; muốn chứng minh idempotency ở provider, cần test contract được provider xác nhận.

## 16. Response body sai hợp đồng và schema drift

HTTP `201` nhưng body có thể không đúng:

```json
{
  "grant_id": "grant-123",
  "state": "ACTIVE"
}
```

Khi DTO đợi `grantId` và `status`, JSON decoder có thể tạo object chứa null hoặc từ chối field tùy cấu hình. Một test chỉ `assertThat(result).isNotNull()` không bắt được. Cần kiểm tra field bắt buộc sau deserialize:

```java
partner.stubFor(post(urlEqualTo("/v1/grants"))
    .willReturn(aResponse()
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"grantId":null,"status":"ACTIVE"}
            """)));

// Hợp đồng adapter: null grantId không được coi thành công.
// Nếu code hiện tại chỉ requireNonNull(response), test sẽ phát hiện
// khoảng trống bằng assertion/exception contract yêu cầu.
```

Định nghĩa policy về status enum, null fields, content type, timezone, decimal precision, field lạ, body quá lớn và malformed JSON. Một **golden JSON** độc lập với DTO mapper là cần thiết: serialize rồi deserialize bằng cùng mapper có thể xanh dù cả hai cùng dùng field name sai hợp đồng.

### Contract drift

WireMock có thể trả đúng JSON do test author viết, nhưng partner production đã đổi schema. Cần kết hợp OpenAPI/provider documentation, consumer-driven contract (nếu cả hai phía hỗ trợ), kiểm thử sandbox theo lịch và versioned golden fixtures. **Không sửa stub cho khớp code đang sai** nếu chưa xác nhận hợp đồng đã đổi.

## 17. Service + WireMock: theo dõi side effect ứng dụng

Một business use case có thể:

1. Đọc enrollment đang `PENDING_ACCESS`.
2. Gọi partner qua `PartnerAccessClient` thật.
3. Nếu response `201` hợp lệ, lưu `grantId` và trạng thái `ACTIVE`.
4. Nếu `503`, giữ `PENDING_ACCESS` hoặc chuyển `RETRYABLE` theo policy; không báo ACTIVE.

```text
Given:
  Enrollment E tồn tại trong database; access_state=PENDING.
  WireMock sẵn sàng trả 201 hoặc 503 theo test.

When:
  AccessProvisioningService chạy qua bean Spring,
  gọi PartnerAccessClient thật.

Then:
  WireMock request journal đúng user/course/key.
  PostgreSQL có trạng thái cuối theo business contract.
```

Ở mức này có **hai oracle độc lập**:

- **WireMock:** điều gì được gửi tới partner; phản hồi nào được trả.
- **PostgreSQL/JDBC:** sau khi service trả về hoặc thất bại, application đã commit state gì.

Nếu chỉ assert request journal, test không chứng minh business state. Nếu chỉ assert DB ACTIVE, service có thể cập nhật state mà chưa gửi HTTP đúng. Hãy chọn cả hai khi contract yêu cầu cả hai.

### Cẩn trọng với transaction

Không mặc định `@Transactional` bao một lời gọi HTTP có thể rollback **quyền đã cấp ở partner**. Nếu partner trả 201 rồi PostgreSQL UPDATE thất bại, remote side effect có thể còn. Một kiến trúc bền vững thường lưu command/outbox trong PostgreSQL transaction, rồi worker gọi partner với idempotency key và reconciliation. Không bắt buộc mọi ứng dụng dùng outbox, nhưng **test phải phản ánh đường transaction thực**, không dựa vào rollback test để xóa side effect ngoài process.

## 18. WireMock + PostgreSQL Testcontainers: kiểm tra cả HTTP và dữ liệu

Khi câu hỏi là **“partner trả 503 có làm ứng dụng đánh dấu đã cấp quyền sai không?”**, ta cần vừa kiểm tra HTTP client thật, vừa quan sát PostgreSQL.

### 18.1. Hợp đồng dữ liệu giả định

Ứng dụng có bảng `access_grants`:

```sql
-- Schema minh họa. Dự án thật sử dụng Flyway/Liquibase migration.
CREATE TABLE access_grants (
    id UUID PRIMARY KEY,
    enrollment_id UUID NOT NULL UNIQUE,
    request_id UUID NOT NULL UNIQUE,
    partner_grant_id TEXT,
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'ACTIVE', 'FAILED'))
);
```

`AccessProvisioningService` đọc một row `PENDING`, gọi `PartnerAccessClient` và chuyển `ACTIVE` nếu response được xác minh hợp lệ; khi đối tác lỗi tạm thời, nó giữ `PENDING` hoặc đánh dấu retry theo contract.

### 18.2. Cấu hình Spring context với hai tài nguyên test

```java
@Tag("integration")
@Tag("database")
@Tag("http-partner")
@SpringBootTest
@ActiveProfiles("test")
@Testcontainers
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class AccessProvisioningIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private static final WireMockServer partner =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        partner.start();
    }

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
        registry.add("partner.access.base-url",
            partner::baseUrl);
    }

    @Autowired AccessProvisioningService provisioning;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void resetPartner() {
        partner.resetAll();
    }

    @AfterAll
    static void stopPartner() {
        partner.stop();
    }
}
```

Đoạn này là skeleton trong dự án có Spring Boot Test, PostgreSQL driver, Flyway/Liquibase, Testcontainers JUnit/PostgreSQL và WireMock. Cần import tương ứng từ các phần trước và khai báo `AccessProvisioningService` thật. `@Container static` thường có vòng đời theo test class; `@DirtiesContext(AFTER_CLASS)` ngăn Spring dùng lại context trỏ tới container/HTTP stub đã dừng.

**Không dùng H2 thay PostgreSQL rồi suy rằng constraint/transaction PostgreSQL đã được kiểm tra.** Với test này, schema phải được tạo bằng migration ứng dụng trước fixture; nếu có bảng cha/foreign key, fixture phải seed đủ dữ liệu hợp lệ.

### 18.3. Tình huống partner trả 503

```java
@Test
void partner503DoesNotMarkGrantActive() {
    UUID enrollmentId = UUID.randomUUID();
    UUID requestId = UUID.randomUUID();

    // Fixture commit trước lời gọi service.
    jdbc.update(
        """
        INSERT INTO access_grants(
            id, enrollment_id, request_id, status
        ) VALUES (?, ?, ?, 'PENDING')
        """,
        UUID.randomUUID(), enrollmentId, requestId
    );

    partner.stubFor(post(urlEqualTo("/v1/grants"))
        .willReturn(aResponse().withStatus(503)));

    // Hợp đồng giả định: lỗi tạm thời được ném cho scheduler
    // xử lý retry ở bước khác; không retry ngay trong method.
    assertThatThrownBy(() ->
        provisioning.provision(enrollmentId)
    ).isInstanceOf(PartnerTemporarilyUnavailable.class);

    String state = jdbc.queryForObject(
        """
        SELECT status FROM access_grants
        WHERE enrollment_id = ?
        """,
        String.class, enrollmentId
    );
    assertThat(state).isEqualTo("PENDING");

    partner.verify(1,
        postRequestedFor(urlEqualTo("/v1/grants")));
}
```

Đây là **mẫu oracle**, không phải test tự chạy nếu chưa có `AccessProvisioningService` và typed exception. Nếu production retry trong method, điều chỉnh số request theo budget. Nếu partner trả `503` mà service chọn ghi trạng thái `FAILED`, assert theo **contract thực**, không ép PENDING.

### 18.4. Happy path và dữ liệu bền vững

Một test bổ sung:

```text
Given: Access grant trạng thái PENDING; WireMock trả 201
       {"grantId":"grant-123","status":"ACTIVE"}
When:  AccessProvisioningService gọi client thật
Then: WireMock nhận đúng POST, JSON, request ID
And:  PostgreSQL có status=ACTIVE và partner_grant_id=grant-123
And:  Không có hai row cùng enrollment_id/request_id
```

Nếu test dùng `@Transactional` trên method và service `REQUIRED` join transaction test, query có thể thấy dữ liệu chưa commit rồi cuối test rollback. Để kiểm chứng **commit nghiệp vụ**, tránh test-managed transaction bao bên ngoài; đọc dữ liệu sau service return qua JDBC/transaction độc lập.

### 18.5. Remote success nhưng local commit thất bại

```text
Partner đã trả 201 và tạo quyền ở hệ thống ngoài.
PostgreSQL UPDATE access_grants sau đó thất bại.
→ PostgreSQL rollback không xóa quyền ở partner.
```

WireMock test có thể chứng minh request outbound đã xảy ra và DB không cập nhật, nhưng không tự thực hiện compensation/revoke ở provider. Ứng dụng cần chính sách reconciliation, idempotent retry hoặc compensation riêng; cần test tương ứng nếu đó là một invariant quan trọng.

## 19. Kafka consumer gọi HTTP partner: một ranh giới khác

Khi hệ thống dùng transactional outbox hoặc Kafka:

```mermaid
flowchart LR
    API["Enrollment API"] --> PG[("PostgreSQL + outbox")]
    PG --> Pub["Outbox publisher"]
    Pub --> K[("Kafka Testcontainer")]
    K --> Listener["Access consumer"]
    Listener --> Client["PartnerAccessClient thật"]
    Client --> WM["WireMockServer"]
    Listener --> PG
    Test["JUnit"] -. "Event ID + state" .-> PG
    Test -. "Request journal" .-> WM
```

### Chọn đúng bằng chứng

| Bài test | Ranh giới chạy thật | Oracle |
| --- | --- | --- |
| HTTP client adapter | `RestClient` → WireMock | Request/response |
| Service + HTTP stub | Service/client → WireMock | Mapping lỗi, business state nếu DB thật |
| Publisher → Kafka | Producer thật → broker Testcontainers | Topic, record key, schema |
| Kafka listener → partner | Broker → listener → HTTP client → WireMock | Message processed và HTTP journal |
| API → outbox → consumer | MVC, DB, Kafka, adapter | Side effects xuyên ranh giới theo correlation ID |

Với consumer integration, gửi message qua **Kafka broker thật** nếu mục tiêu kiểm tra deserializer/topic/consumer group; gọi trực tiếp `listener.handle(event)` chỉ là handler/component test.

Mỗi kịch bản dùng `eventId`/`requestId` riêng. Chờ consumer hoàn tất qua DB state, ack, DLQ hoặc terminal command status với timeout (ví dụ Awaitility). Không dùng `Thread.sleep` rồi giả định listener đã chạy. Với assertion **không có outbound HTTP**, cần biết event đã xử lý hoàn tất trước khi `verify(0,...)`.

### Retry/at-least-once

Kafka có thể phân phối lại record theo cấu hình. Consumer cần xử lý idempotency khi nghiệp vụ yêu cầu; WireMock verify key phải bám thao tác bền vững thay vì một UUID mới mỗi lần listener retry. Nếu handler gọi partner thành công nhưng mất ack, có thể gọi lại; test cần kiểm tra cơ chế dedup/reconciliation.

## 20. Isolation: cổng, mappings, scenarios, journal và Spring context cache

Một suite dùng WireMock không ổn định thường bị vấn đề lifecycle chứ không phải HTTP protocol.

### 20.1. Tách state theo test

- Dùng `requestId` và business ID mới cho từng kịch bản.
- Đăng ký stub **trước** khi kích hoạt action.
- Reset mappings, request journal và scenario state ở đầu mỗi method nếu server chỉ được lớp đó sở hữu.
- Không chia sẻ một `WireMockServer` toàn cục rồi cho các test song song cùng gọi `resetAll()`.
- Kết thúc/đợi async worker trước khi reset server.
- Dùng cổng động, không hardcode số port hoặc dùng production base URL.

### 20.2. Spring TestContext cache có thể giữ URL của server đã dừng

Spring cache `ApplicationContext` giữa các lớp có cấu hình tương đương. `PartnerAccessClient` có thể giữ `RestClient` đã build từ URL WireMock A. Nếu A dừng sau class nhưng class B nhận context cũ, B có thể gặp `connection refused`.

Ba lựa chọn:

1. **Context riêng cùng lifecycle server:** dùng `@DirtiesContext(AFTER_CLASS)` khi đã xác định client của context không thể tái sử dụng.
2. **Stub server sống cùng context/suite:** quản lý ownership để không stop trong khi bean còn dùng.
3. **Tách cache key hoặc dependency configuration:** khi mỗi test class yêu cầu server khác.

`@DirtiesContext` làm khởi tạo lại Spring context tốn thời gian; không dùng nó thay `partner.resetAll()` nếu chỉ muốn dọn request journal.

### 20.3. Async request đến sau teardown

Nếu test A đăng ký stub, gửi event rồi kết thúc trước khi consumer thực hiện HTTP, `@AfterEach` của A có thể xóa mapping mà consumer cần. Request của A có thể đến trong test B và làm nhiễm journal.

**Giải pháp:** xác định terminal state của xử lý, chờ có timeout, sau đó cleanup đúng tài nguyên. Hoặc cấp server/namespace riêng cho từng test, đặc biệt khi nhiều job chạy đồng thời.

### 20.4. Resource lock trong JUnit không khóa giữa các JVM

`@ResourceLock` giúp phối hợp test trong phạm vi scheduler của JUnit Jupiter nhưng không bảo vệ nhiều Gradle/Maven forks hoặc CI runners trên các máy khác nhau. Với shared partner stub/Redis/Kafka/PostgreSQL, ưu tiên tài nguyên riêng hoặc namespacing hơn là dựa vào lock trong JVM.

## 21. Các kiểu test “xanh giả” khi mô phỏng HTTP

| Anti-pattern | Vì sao không đáng tin? | Cách sửa |
| --- | --- | --- |
| Mock `PartnerAccessClient` rồi `verify(grant)` | Không có HTTP request thật | Dùng adapter thật với WireMock ở đầu kia |
| Stub wildcard trả 200 cho mọi URL | Sai path/body vẫn được chấp nhận | Stub đặc hiệu + journal |
| Chỉ assert parsed response | Không biết client đã gửi đúng gì | Verify method, path, header, JSON |
| Tạo JSON request bằng chính mapper đang test rồi round-trip | Hai phía có thể cùng sai schema | Golden JSON/contract độc lập |
| Dùng cùng UUID cho user và course | Không bắt được mapping đảo field | Fixture có ID phân biệt |
| Test 503 nhưng không assert business state | Service có thể ghi ACTIVE sai | PostgreSQL query độc lập theo ID |
| Bảo rằng đã kiểm tra network timeout vì mock ném exception | Chưa chạy HTTP client timeout config | WireMock delay/fault test riêng |
| Không giới hạn retry | Test treo hoặc gọi partner nhiều lần | Retry budget + request count |
| Retry với idempotency key mới | Có nguy cơ tạo side effect kép | Giữ key theo command qua attempts |
| Test 201 với field null vẫn coi thành công | Thiếu validation response | Assert contract fields và typed error |
| `@BeforeEach resetAll()` trên server chung khi parallel | Xóa stub của test khác | Server riêng hoặc kiểm soát parallel |
| Stop server nhưng cache Spring context | Client trỏ URL không tồn tại | Đồng bộ lifecycle/context |
| Verify no-call ngay sau Kafka produce | Consumer chưa chắc đã chạy | Đợi terminal processing |
| Gọi sandbox thật trong mọi pull request | Flaky, quota, tác động ngoài ý muốn | WireMock trong PR, sandbox job riêng |
| Coi stub 201 là proof provider production hoạt động | Contract có thể đã trôi | Consumer-driven contract/sandbox smoke |

## 22. Quy trình chẩn đoán theo ranh giới

```mermaid
flowchart TD
    A["HTTP client test thất bại"] --> B{"WireMock có nhận request?"}
    B -->|Không| C["Kiểm tra base URL/port, startup,<br/>Spring context cache, proxy/network"]
    B -->|Có| D{"Request match stub?"}
    D -->|Không| E["Kiểm tra method/path/query,<br/>headers, JSON, priority/scenario"]
    D -->|Có| F{"Client parse/map response đúng?"}
    F -->|Không| G["Kiểm tra Content-Type, DTO,<br/>JSON serializer, error handler"]
    F -->|Có| H{"Business side effect đúng?"}
    H -->|Không| I["Kiểm tra transaction, fixture,<br/>retry, idempotency, async"]
    H -->|Có| J["Kiểm tra oracle và thời điểm assert"]
    C --> K["Sửa đúng boundary và chạy lại suite"]
    E --> K
    G --> K
    I --> K
    J --> K
```

| Triệu chứng | Nguyên nhân cần kiểm tra | Bằng chứng ưu tiên |
| --- | --- | --- |
| `Connection refused` | WireMock chưa start, URL/port stale | URL resolved, server lifecycle |
| WireMock trả 404 không mong đợi | Stub không match | Unmatched requests, matcher priority |
| Thiếu header `X-Idempotency-Key` | Interceptor/client builder sai | Request journal |
| `201` nhưng `grantId=null` | Schema/DTO mapping drift | Raw response và response validation |
| Retry count vượt budget | Retry policy cấu hình sai | Journal count/trace |
| Timeout flaky trên CI | Ngưỡng delay và client timeout quá sát | Timeout configuration, tải máy |
| `503` nhưng DB vẫn ACTIVE | Service xử lý lỗi sai | Query DB theo request ID |
| Class B lỗi sau class A | Context reuse sau khi server A dừng | Context lifecycle, dynamic property |
| Kafka listener không gọi partner | Message chưa consume hoặc sai topic/group | Broker offset/ack, consumer status |
| Stub pass, sandbox fail | Auth/TLS/contract thực khác | Contract review và smoke logs |

Đọc lỗi theo tầng. Nếu WireMock không hề nhận request thì sửa JSON matcher là chưa đúng; nếu WireMock đã match nhưng database state sai, cần quan sát transaction/orchestration thay vì nới lỏng stub.

## 23. Tổ chức nhóm test trong CI

Để giữ tốc độ và độ tin cậy, không đưa mọi dependency vào một siêu-test.

| Nhóm | Thành phần | Gợi ý chạy |
| --- | --- | --- |
| Unit/component | Service + mock port, JSON logic | Mọi pull request |
| HTTP client slice | Spring client + mock request factory | Mọi PR hoặc khi adapter đổi |
| WireMock integration | HTTP client thật + WireMockServer | Nhóm integration bắt buộc |
| Service/DB/HTTP integration | Spring service + PostgreSQL Testcontainers + WireMock | Integration CI theo nghiệp vụ |
| Messaging integration | Kafka Testcontainers + listener + WireMock | Khi messaging/handler thay đổi |
| Provider sandbox smoke | Environment/credential/network thật được phép | Job riêng có kiểm soát quota và secrets |

Ví dụ tag:

```java
@Tag("integration")
@Tag("http-partner")
class PartnerAccessClientIT {
    // ...
}
```

Gradle có thể tách source set và JUnit Platform tags, Maven có thể dùng Failsafe/Surefire theo naming/tag. **Tag không tự khiến test được discover và thực thi**: phải kiểm tra pipeline report có số test chạy, failures, skipped, không chỉ dòng `BUILD SUCCESSFUL`.

### Bảo vệ secrets và dữ liệu

Chỉ dùng API key/token giả trong WireMock tests; không commit bearer token production hoặc payload PII vào stub/CI logs. Với HMAC, dùng secret test riêng và golden payload, kiểm tra hash/signature mà không in secret. Nếu cần xác minh credential thật, làm trong sandbox job có permission và secret management phù hợp.

Khi test lỗi, lưu method/path/status, request IDs, matcher mismatch, retry count, timeout config, Spring startup logs, PostgreSQL/Kafka logs theo scope. Mask `Authorization`, cookie, webhook signature và nội dung nhạy cảm của request/response.

## 24. Bài thực hành: cấp quyền với response success và lỗi tạm thời

Một nhóm có `PartnerAccessClient` thực hiện:

```text
POST /v1/grants
Content-Type: application/json
X-Idempotency-Key: UUID

Body: userId UUID, courseId UUID, accessMode FULL
201: {"grantId":"...","status":"ACTIVE"}
400: invalid payload, không retry
409: conflict phải map đúng nghĩa
503: retry tối đa hai attempts nếu policy đã bật
Connection reset: lỗi network chưa biết remote có xử lý chưa
```

### Yêu cầu

1. Tạo WireMockServer cổng động và inject URL vào Spring Boot.
2. Dùng matcher cụ thể cho method/path, idempotency header và ba JSON fields.
3. Stub `201`, assert `GrantAccessResponse` và một request trong journal.
4. Stub `400`, assert typed error và không retry.
5. Dựng scenario `503 → 201`, kiểm tra hai requests có cùng key nếu retry đã cấu hình.
6. Dựng connection reset bằng WireMock fault, kiểm tra loại lỗi network.
7. Thêm PostgreSQL Testcontainers: khi partner `503`, không được ghi trạng thái `ACTIVE`.
8. Chạy lại test theo thứ tự khác, giữ UUID riêng và reset scenario state.

### Gợi ý oracle

| Kịch bản | WireMock setup | Oracle |
| --- | --- | --- |
| Happy path | `POST` match JSON/header → 201 | Result fields, verify đúng một request |
| Sai path | Chỉ stub `/v1/grants` | Test đỏ khi client gọi URL khác |
| Đảo UUID | JSONPath với user/course IDs khác nhau | Field-by-field request verification |
| Payload không hợp lệ | Stub 400 | Không retry và typed error |
| Partner tạm lỗi | Scenario 503 → 201 | Attempts và idempotency key |
| Network reset | Fault ở connection | Không success giả, xử lý retry an toàn |
| Partner 503 + DB | WireMock + PostgreSQL thật | Trạng thái PENDING/FAILED đúng contract |
| Kafka consumer | Kafka broker + WireMock | Đợi consumer xử lý, verify journal |

### Thử sức phát hiện của bộ test

Cố ý gây từng mutation **trong một nhánh thử nghiệm**:

- Đổi `/v1/grants` thành `/grants`.
- Đảo `userId` và `courseId`.
- Xóa header `X-Idempotency-Key`.
- Cho retry không giới hạn.
- Nuốt lỗi 503 rồi trả một response ACTIVE giả.
- Đóng WireMockServer nhưng vẫn dùng cached Spring context.

Mỗi mutation phải làm ít nhất một bài test **đỏ vì invariant bị vi phạm**, không chỉ đỏ vì một setup artifact tình cờ. Sau thí nghiệm khôi phục code ứng dụng; không giữ mutation phá hoại trong branch.

### Câu hỏi tự đánh giá

1. Khác biệt giữa mock `PartnerAccessClient` và stub HTTP server là gì?
2. Vì sao cổng động hữu ích cho WireMock trên CI?
3. `@DynamicPropertySource` cấp thông tin gì cho client bean?
4. Stub trả 201 có tự chứng minh request body/header đúng không?
5. `urlEqualTo` và `urlPathEqualTo` khác nhau khi có query params?
6. Khi nào dùng JSONPath thay vì so raw JSON string?
7. Request journal giúp phát hiện retry ngoài ý muốn như thế nào?
8. WireMock scenario `503 → 201` có làm `RestClient` tự retry không?
9. Vì sao retry POST sau timeout có thể tạo side effect kép?
10. Cần reset state nào giữa các test dùng WireMock scenarios?
11. Vì sao Spring context cache có thể trỏ tới WireMockServer đã dừng?
12. Muốn chứng minh partner 503 không làm DB ACTIVE, cần những oracle nào?
13. Outbox event có chứng minh Kafka consumer đã gọi partner không?
14. WireMock có chứng minh provider production luôn theo contract không?
15. Test async “không có outbound call” cần đợi điều kiện gì?

## 25. Checklist review trước khi đưa WireMock integration test vào CI

- [ ] Bài test nói rõ HTTP adapter/service/DB/Kafka nào chạy thật và thành phần nào được stub.
- [ ] Không mock chính HTTP client adapter khi mục tiêu là outbound protocol.
- [ ] Partner URL nhận từ property; test chỉ trỏ WireMock cổng động.
- [ ] WireMock start trước khi Spring resolve base URL.
- [ ] Stub match method, path/query, headers, JSON quan trọng.
- [ ] Request journal được verify, không chỉ assert response.
- [ ] Dùng user/course/request IDs khác nhau, tránh đảo trường và order dependency.
- [ ] Stub không quá rộng để request sai contract vẫn nhận 200/201.
- [ ] Response `2xx` được kiểm tra đúng field bắt buộc và Content-Type.
- [ ] Có test `4xx`/`5xx`/network error với mapping theo policy.
- [ ] Retry có budget hữu hạn, giữ nguyên idempotency key cho cùng thao tác.
- [ ] Timeout được cấu hình ở client thật và đo theo ngưỡng hợp lý.
- [ ] Negative assertion “không gọi partner” chỉ thực hiện sau khi xử lý đã kết thúc.
- [ ] Stateful scenario và request journal được reset có kiểm soát.
- [ ] Test chạy song song không dùng chung server rồi reset mappings của nhau.
- [ ] Spring context cache và WireMockServer lifecycle tương thích.
- [ ] Nếu cần DB side effect, dùng PostgreSQL Testcontainers/migration thật.
- [ ] Nếu cần message delivery, đi qua Kafka broker/listener thật.
- [ ] HTTP call ngoài process không bị coi là rollback cùng transaction PostgreSQL.
- [ ] Test không gọi production/sử dụng credentials hoặc dữ liệu người dùng thật.
- [ ] CI discover/chạy đúng nhóm test, có test count và logs đã mask secrets.

## 26. Tổng kết

**WireMock hoặc một HTTP stub server tương đương giúp kiểm thử giao tiếp với dịch vụ ngoài một cách có kiểm soát, mà không phải thay thế chính HTTP client của ứng dụng bằng mock.** Khi giữ `RestClient`/`WebClient`, mapper, interceptor và retry policy thật, ta có thể phát hiện sai method/path/header/body, lỗi parse response, phân loại status, timeout, retry và idempotency bằng những yêu cầu HTTP thực tới server test.

Đừng dừng ở stub trả 201: hãy xác minh request journal và kết quả deserialization; khi business side effect nằm trong PostgreSQL hoặc Kafka, mở rộng ranh giới và dùng oracle độc lập phù hợp. Quản lý cổng động, fixture IDs, scenario state, xử lý async, Spring TestContext cache và transaction để test không phụ thuộc thứ tự. Với JUnit, Spring TestContext, WireMock và Testcontainers được sử dụng theo mục tiêu rõ ràng, bộ integration test sẽ vừa phát hiện lỗi giao tiếp với đối tác, vừa ổn định và an toàn trong CI.
