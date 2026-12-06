# Mock introspection server

## 1. Bài toán: kiểm thử opaque token mà không cần Authorization Server production

Trong OAuth 2.0, **opaque access token** là một chuỗi mà Resource Server (RS) không được tự phân tích để suy ra subject, scope, audience hoặc thời hạn. RS thường gửi token đến **token introspection endpoint** của Authorization Server (AS) theo **RFC 7662**. Spring Security có cơ chế `OpaqueTokenIntrospector` để lấy principal từ metadata đã được AS xác minh.

Một yêu cầu:

~~~text
GET /api/orders/101
Authorization: Bearer ot_T1

RS -> AS POST /oauth2/introspect
       token=ot_T1, RS caller credentials
AS -> RS HTTP 200 {"active":true,"scope":"orders.read",...}
RS -> Spring Authentication -> authorization -> controller
~~~

Vấn đề kiểm thử: làm sao chứng minh RS **gửi đúng token và caller credentials**, xử lý đúng responses của AS, cấp `SCOPE_*` authorities đúng và từ chối token không hợp lệ **mà không gửi token test tới AS thật**?

**Mock introspection server** là HTTP server giả lập chính AS endpoint. Ta trỏ test Spring Boot tới localhost, gửi API requests qua security filter chain thật và xác minh AS mock đã nhận chính xác HTTP request từ RS.

Điểm cốt lõi: **mock AS chứ không tắt authentication**.

### 1.1. Bối cảnh của bài

Bài **Mock introspection server** thuộc chương **Testing Spring Security** trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Module nghiên cứu OAuth opaque token so với JWT, introspection, scope, audience, expiration, revocation, caching và fault tolerance. Bài này đi sâu **thiết kế HTTP mock AS và Spring Security integration tests** để kiểm chứng những hành vi ấy.

### 1.2. Kết quả học tập

1. Phân biệt `@WithMockUser`, fake bean `OpaqueTokenIntrospector`, mock HTTP AS và AS thật.
2. Mô phỏng RFC 7662 POST `application/x-www-form-urlencoded` và xác thực RS caller.
3. Dùng WireMock hoặc MockWebServer trên dynamic port, inject URI bằng `@DynamicPropertySource`.
4. Test `active:true/false`, scope, issuer, audience, expiry, revocation và lỗi AS.
5. Kiểm tra HTTP 401/403, lỗi dependency và business side effects qua `MockMvc`.
6. Test caching/concurrency/retry mà không nhầm hit cache với HTTP mock response.
7. Giải thích giới hạn mock AS, thêm contract test với AS staging khi cần.

## 2. Kiến trúc: thay endpoint AS, giữ nguyên security chain

~~~mermaid
sequenceDiagram
    autonumber
    participant T as JUnit Test
    participant RS as Spring Security Filter Chain
    participant I as OpaqueTokenIntrospector
    participant AS as Mock AS HTTP
    participant D as Domain Service
    T->>AS: Stub token=T_read response
    T->>RS: GET /api/orders/101 Bearer T_read
    RS->>I: introspect(T_read)
    I->>AS: POST form token=T_read + RS credentials
    AS-->>I: 200 active=true, scope=orders.read
    I-->>RS: OAuth2AuthenticatedPrincipal
    RS->>D: Authorized order read
    D-->>RS: Order response
    RS-->>T: HTTP 200
    T->>AS: Verify POST path, form and Basic credentials
~~~

Một HTTP mock đúng bài **không thay thế**:

- `BearerTokenAuthenticationFilter`, `OpaqueTokenAuthenticationProvider`.
- `SecurityFilterChain` và `AuthorizationFilter`.
- Custom issuer/audience/expiry/tenant validators nếu production có.
- `@PreAuthorize`, business ACL, DB tenant ownership.
- Authentication/authorization error handlers.
- Sender-constrained proof DPoP/mTLS nếu hệ thống sử dụng.

Nếu test chèn sẵn `Authentication` bằng `@WithMockUser`, RS có thể **không bao giờ gọi AS mock**. Điều đó phù hợp unit test authorization đơn giản nhưng **không kiểm RFC 7662 integration**.

### 2.1. So sánh các mức test

| Mức | Thứ được mock | Chứng minh | Không chứng minh |
| --- | --- | --- | --- |
| `@WithMockUser` | SecurityContext | Rule trong controller/service | Bearer header, token introspection |
| `opaqueToken()` của spring-security-test | Authenticated principal cho request | Scope/claims-based route permissions | AS HTTP protocol |
| Test bean `OpaqueTokenIntrospector` | Java interface | RS filter và principal mapping từ fake | Form POST, credentials, AS status |
| **WireMock/MockWebServer** | AS HTTP endpoint | RS→AS request + response + filter chain | Chính sách production AS |
| AS test/staging | AS thật với credentials test | Vendor/grant/registration integration | Production state consistency/SLO |
| Production synthetic probes | Luồng đã phê duyệt | Đo availability theo region/caller | Đầy đủ mọi security cases |

Các mức này **bổ sung nhau**, không thay thế lẫn nhau.

### 2.2. Giới hạn của mock AS

Mock có thể cố ý trả metadata mà AS thật không bao giờ phát. Ví dụ AS thật dùng mTLS, chỉ hỗ trợ caller-scoped introspection, không trả `aud` hoặc giới hạn `tenant_id`. Bởi vậy phải ghi rõ **AS–RS contract** và kiểm thêm trên môi trường AS test. Mock AS giúp **lặp lại** lỗi và scenarios nhanh, không xác nhận vendor behavior bên ngoài nó.

## 3. RFC 7662: mô phỏng chính xác giao thức

### 3.1. HTTP introspection request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: 127.0.0.1:dynamic-port
Authorization: Basic <test-only-rs-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=ot_synthetic_read&token_type_hint=access_token
~~~

- `token` là tham số chính cần kiểm; **không dùng access token thật**.
- `token_type_hint` là tùy chọn, không ép test yêu cầu nếu client không gửi.
- RS caller thường dùng Basic, mTLS hoặc phương thức được AS phê duyệt.
- HTTP loopback cho mock là test-only. AS production cần HTTPS và TLS validation đầy đủ.
- `client_id` trong introspection response là **OAuth client được cấp token**, khác client ID dùng RS xác thực với AS.

### 3.2. Response active=true

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read orders.write",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

`active` là field bắt buộc trong RFC 7662 successful response; `iss/aud/exp/scope/sub` là optional theo RFC nhưng có thể mandatory theo AS–RS contract. RS vẫn phải kiểm audience, thời hạn, scope và ACL phù hợp. Timestamp `exp` cố định chỉ minh họa; tests thực tế nên phát `Instant.now().plusSeconds(300).getEpochSecond()` hoặc dùng injected `Clock`.

### 3.3. Response active=false

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

RS **không cấp Authentication**. Không yêu cầu mock phải trả subject/scopes khi inactive. `active:false` có thể đại diện unknown/revoked/expired/caller không được phép xem token, không nhất thiết tiết lộ lý do chính xác.

### 3.4. AS errors khác negative result

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"

{"error":"invalid_client"}
~~~

HTTP 401 từ AS có thể do **RS caller secret sai**, không có nghĩa user Bearer token invalid. Cần test riêng 400/403/429/5xx/timeout/TLS/schema faults và fail-closed. Không parse response HTTP không thành công thành active.

### 3.5. Strict claim schema

| Claim | Dữ liệu hợp lệ theo contract | Chú ý |
| --- | --- | --- |
| `active` | JSON Boolean | Không nhận `"true"` String |
| `scope` | Space-delimited String | Không tự gán quyền cho unknown scopes |
| `iss` | Trusted issuer | Không lấy từ request header |
| `aud` | String/Array<String> | Exact audience membership |
| `exp`/`nbf` | NumericDate seconds | Seconds không phải milliseconds |
| `sub` | Verified subject | Có namespace theo issuer |
| `tenant_id` | Custom claim nếu AS hỗ trợ | Không mặc định thuộc RFC 7662 |
| `cnf` | Sender binding theo profile | Phải verify proof/certificate mỗi request |

**Một test chỉ assert HTTP 200 từ AS là chưa đủ**; phải kiểm parser, principal, authorities và application authorization.

## 4. Chọn HTTP mock: WireMock và MockWebServer

### 4.1. WireMock phù hợp cho nhiều token mappings

WireMock có thể:
 
- Khớp `POST /oauth2/introspect`, request headers và form body.
- Match Basic credentials của introspection caller.
- Trả JSON theo token, status hoặc scenario đã cấu hình.
- Inject delay, connection faults và 429/500.
- Ghi request journal để verify **có gọi AS và gọi bao nhiêu lần**.
- Dùng port động, chạy trong JVM test mà không kết nối internet.

Các nhóm API/imports ví dụ thuộc WireMock 3.x; cần pin một bản 3.x thật được duyệt thay vì phụ thuộc nhầm phiên bản transitively.

### 4.2. OkHttp MockWebServer phù hợp cho request sequencing

MockWebServer giúp enqueue responses và đọc `RecordedRequest`. Phù hợp khi kiểm chính xác order:
 
~~~text
request #1: active=true
request #2: active=false
request #3: HTTP 503
~~~

Nhược điểm: khi tests chạy song song hoặc RS cache, thứ tự request không ổn định nếu cùng queue. Phải reset/isolated server và tránh assumptions “mỗi API request gọi AS một lần” khi cache đã bật.

### 4.3. Đừng nhầm HTTP mock với thư viện test JWT

`spring-security-test` có request post-processors như `jwt()` hoặc `opaqueToken()` để giả lập principal và authorities. Chúng hữu ích với controller authorization nhưng **không gửi HTTP introspection**. Bài này sử dụng header `Authorization: Bearer ...` thực và mock HTTP server.

## 5. Cấu hình Spring Boot để RS gọi mock AS

### 5.1. Dependencies minh họa

Một ứng dụng Servlet Spring Boot cần:
 
~~~text
implementation: spring-boot-starter-web
implementation: spring-boot-starter-security
implementation: spring-boot-starter-oauth2-resource-server
testImplementation: spring-boot-starter-test
testImplementation: spring-security-test
testImplementation: org.wiremock:wiremock-standalone (pinned version)
~~~

Ví dụ Gradle Kotlin DSL:
 
~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.wiremock:wiremock-standalone:3.x.y")
}
~~~

`3.x.y` là placeholder **không thể chạy nguyên xi**; chọn release được dự án kiểm thử. Cài đặt thực tế còn phụ thuộc Spring Boot/BOM và JDK. STEP 4 này **không thay build files hoặc chạy Gradle**.

### 5.2. Properties ở production

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Đây là cấu hình ví dụ; secret phải đến từ secret manager/environment, không commit. Test sẽ **ghi đè** các properties trong context test, không disable Spring Security.

### 5.3. Spring SecurityFilterChain thực sự có Bearer flow

~~~java
@Configuration
@EnableMethodSecurity
class OrdersSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            // Only suitable for an API with no browser-cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(o ->
                o.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

Cần imports phù hợp Spring Security version và fallback chain cho routes khác. CSRF có thể vẫn bắt buộc nếu server dùng browser cookies. Mẫu này **chỉ minh họa route scope**, không tự validate issuer, audience hay tenant; ứng dụng cần decorators/policies riêng theo AS–RS contract.

### 5.4. @DynamicPropertySource với WireMockServer dynamic port

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersOpaqueIntrospectionIT {

    private static final WireMockServer AS =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        AS.start(); // before Spring test context reads dynamic properties
    }

    @DynamicPropertySource
    static void tokenProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/oauth2/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "test-rs-client");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-rs-secret");
    }

    @Autowired
    MockMvc mvc;

    @BeforeEach
    void resetMappings() {
        AS.resetAll(); // isolate request journal and stubs
    }

    @AfterAll
    static void stopAS() {
        AS.stop();
    }
}
~~~

Ví dụ class skeleton; cần imports của Spring Boot test, JUnit 5 và WireMock:
 
~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
~~~

**Quan trọng:**

- `AS.start()` phải xảy ra **trước** khi Spring đọc URI property. Khởi động server chỉ ở `@BeforeEach` có thể quá muộn cho bean creation.
- Port động tránh đụng port khi CI chạy nhiều JVMs.
- `AS.resetAll()` loại bỏ stubs và request journal trước mỗi case; không reset trong một request đang chạy.
- `@SpringBootTest` cần application context thực có `/api/orders/{id}`, security chain và test data.
- Nếu Spring test context được cache **giữa nhiều test classes**, server static của class A có thể stop trong khi context B vẫn reuse URI. Dùng shared extension/lifecycle/context-isolation strategy khi nhiều classes cần một mock AS.
- Chỉ dùng loopback HTTP test; đừng tắt TLS/hostname verification trong production.

### 5.5. Khi app đã khai báo custom introspector bean

Nếu ứng dụng cung cấp bean `OpaqueTokenIntrospector` riêng, Spring Boot auto-config property `introspection-uri` **không nhất thiết thay đổi endpoint mà bean sử dụng**. Bean có thể hardcode URI hoặc được tạo từ custom properties. Khi đó test phải cấu hình đúng URL của custom bean và xác minh WireMock thực sự nhận call.

Một test HTTP 200 trên API trong khi `AS.getAllServeEvents().isEmpty()` đáng nghi: có thể cache hit, principal fake hoặc filter chain bị bypass.

### 5.6. Ngăn request tới AS production

Đặt test fail closed nếu:
 
- Không lấy được dynamic mock URL;
- Test config dùng nhầm production AS URI;
- AS mock chưa khởi động;
- Custom intro­spector bỏ qua config override.

Không sử dụng production client secret hoặc real access token trong fixtures; CI egress policy có thể chặn không cho gọi AS production.

## 6. Stub active token và chạy HTTP test

### 6.1. Một response active với exp động

Helper Java trong class test:

~~~java
private static String activeResponse(String subject, String scope) {
    long exp = Instant.now().plusSeconds(300).getEpochSecond();
    return """
        {
          "active": true,
          "sub": "%s",
          "client_id": "test-shop-web",
          "scope": "%s",
          "aud": ["https://api.example.com/orders"],
          "iss": "https://auth.example.com",
          "exp": %d
        }
        """.formatted(subject, scope, exp);
}
~~~

Dùng values cố định do **test code** đặt, không chèn raw user input vào JSON text block. Khi cần payload động phức tạp, serializer JSON tránh lỗi escape.

### 6.2. Stub AS chỉ nhận đúng token và Basic caller

~~~java
private void stubActive(String token, String scope) {
    AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
        .withBasicAuth("test-rs-client", "test-only-rs-secret")
        .withHeader("Content-Type",
            containing("application/x-www-form-urlencoded"))
        .withRequestBody(containing("token=" + token))
        .willReturn(okJson(activeResponse("user-42", scope))));
}
~~~

Đây là một helper học tập. `containing("token=" + token)` dễ match nhầm substring nếu token name trùng; các test nhạy cảm hơn nên dùng **form value matching chính xác**/parse form body và so decoded value, tránh nhận `token=T1evil` khi đang test `T1`.

### 6.3. Test GET thành công khi có scope read

~~~java
@Test
void validReadTokenCanReadOrder() throws Exception {
    stubActive("ot_read", "orders.read");

    mvc.perform(get("/api/orders/101")
            .header("Authorization", "Bearer ot_read"))
        .andExpect(status().isOk());

    AS.verify(1, postRequestedFor(
        urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=ot_read")));
}
~~~

Để kết quả 200 đúng, app test phải seed order 101 và ACL cho subject tương ứng. Nếu business endpoint trả 404 vì thiếu dữ liệu, test có thể kiểm endpoint synthetic bảo vệ được thiết kế riêng thay cho data thực.

### 6.4. Chứng minh caller credential thật sự được gửi

Việc stub `withBasicAuth("test-rs-client", "...")` và request nhận HTTP 200 đã kiểm gián tiếp credentials (một stub khác có thể làm nhiễu; vì vậy reset mappings). Có thể verify chính xác:
 
~~~java
AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
    .withBasicAuth("test-rs-client", "test-only-rs-secret")
    .withHeader("Content-Type",
        containing("application/x-www-form-urlencoded")));
~~~

Đừng log toàn bộ `Authorization: Basic ...` hoặc `token=...` từ request journal ra console/CI. Đó là **test credentials** nhưng thực hành logger phải giống production: redaction và access controls.

### 6.5. Test scope read không đủ write

~~~java
@Test
void readTokenCannotCreateOrder() throws Exception {
    stubActive("ot_readonly", "orders.read");

    mvc.perform(post("/api/orders")
            .header("Authorization", "Bearer ot_readonly")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"S1\",\"quantity\":1}"))
        .andExpect(status().isForbidden());

    AS.verify(1, postRequestedFor(
        urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=ot_readonly")));
}
~~~

Cần thêm assertion **không tạo order hoặc queue event**. Một HTTP 403 vẫn có thể đến sau side effect nếu authorization đặt sai. Nếu app dùng CSRF/cookie auth khác, đảm bảo test không bị một CSRF 403 giả che mất kiểm scope.

### 6.6. Test scope chuyển thành GrantedAuthority

Spring Security resource server thường map scope thành `SCOPE_orders.read`. Đối với custom converter, test có thể gọi endpoint phản ánh principal/authorities **chỉ trong test environment** hoặc spy vào business policy, nhưng không tạo endpoint debug công khai lộ claims. Với controller:
 
~~~java
@PreAuthorize("hasAuthority('SCOPE_orders.write')")
public void createOrder(...) {
    // Domain service enforces owner/tenant/business policy too.
}
~~~

Chỉ assert 403 trên write và 200 trên read là chưa đủ để xác minh mọi mapper, nhưng là bằng chứng end-to-end authority được áp dụng.

## 7. Những request matching dễ làm test pass sai

### 7.1. Không dùng catch-all active stub

Một stub nguy hiểm:
 
~~~java
AS.stubFor(post(urlPathMatching(".*"))
    .willReturn(okJson("{\"active\":true}")));
~~~

Nó cho phép RS gọi sai URL/credentials/method mà test vẫn thấy active; lại thiếu aud/iss/exp cần cho AS–RS contract.

### 7.2. Stub theo token và authentication

Nên kiểm:
 
~~~text
POST /oauth2/introspect
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <matching test caller>
form token exact: ot_read
optional token_type_hint: access_token
~~~

Nếu client gửi `token=ot_read&x=...`, parser/form matcher phải xác minh token decoded chính xác, không chỉ substring. Với Unicode, percent-encoded special chars và dấu `+`, phải dùng form decoding đúng thay vì split string một cách ngây thơ.

### 7.3. Không nhầm Bearer token của client với Basic credential của RS

Hai headers ở **hai connections khác nhau**:

~~~http
GET /api/orders/101 HTTP/1.1
Authorization: Bearer ot_read
~~~

~~~http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <test-rs-client-credential>
Content-Type: application/x-www-form-urlencoded

token=ot_read
~~~

Một số test chỉ kiểm API `Authorization`, nhưng không verify backchannel; như vậy chưa phát hiện bug RS dùng sai client registration.

### 7.4. Verify số lần gọi theo cache policy

Nếu cache **tắt**, một API request có thể tạo một AS call. Nếu cache **bật**, thứ tự:
 
~~~text
request #1 ot_read -> AS POST -> positive cache
request #2 ot_read -> cache HIT -> no AS POST
request #3 ot_other -> AS POST
~~~

Test phải assert QPS/number of calls theo **policy đã cấu hình**, không mặc định luôn 1 AS call/request. Với retries, một request có thể tạo nhiều AS calls; test cần phân biệt expected retry policy và lỗi stampede.

## 8. Test inactive, unknown và missing token

### 8.1. AS HTTP 200 active=false

~~~java
@Test
void inactiveTokenMustBeRejected() throws Exception {
    AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
        .withBasicAuth("test-rs-client", "test-only-rs-secret")
        .withRequestBody(containing("token=ot_revoked"))
        .willReturn(okJson("{\"active\":false}")));

    mvc.perform(get("/api/orders/101")
            .header("Authorization", "Bearer ot_revoked"))
        .andExpect(status().isUnauthorized());

    AS.verify(1, postRequestedFor(
        urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=ot_revoked")));
}
~~~

**Không test bằng AS HTTP 401 để mô phỏng revoked token**: RFC 7662 dùng HTTP 200 `active:false` làm negative result. HTTP 401 từ AS thường liên quan RS caller credentials.

### 8.2. Token unknown

Mock unknown token bằng `{"active":false}` để không tiết lộ lý do token expired/revoked/không tồn tại. Không cho phép một unmatched stub mặc định trả `active:true`; với WireMock, unmatched request thường trả 404 và cần được test phân loại đúng là **AS integration fault**, không tự thành token active.

### 8.3. Không có Bearer header

~~~java
@Test
void protectedEndpointRequiresBearer() throws Exception {
    mvc.perform(get("/api/orders/101"))
        .andExpect(status().isUnauthorized());

    AS.verify(0, postRequestedFor(
        urlEqualTo("/oauth2/introspect")));
}
~~~

Không có Bearer thì RS không cần gọi AS. Nếu GET trả 200, kiểm `securityMatcher`, `permitAll`, fallback `SecurityFilterChain` và test principal setup.

### 8.4. Header Bearer bị lỗi

~~~http
Authorization: Bearer
~~~

hoặc:

~~~http
Authorization: Bearer ot_T1, ot_T2
~~~

Spring bearer resolver có thể trả 400/401 tùy request/protocol; điều cần assert là **không tạo principal** và không chấp nhận token được nối, bị tách hoặc có encoding không đúng.

### 8.5. Không chỉ assert status

Với POST bị từ chối, kiểm không có row mới, payment/queue event hoặc signed URL. Một HTTP 401 sau khi controller đã mutate data vẫn là test fail.

## 9. Test scope và GrantedAuthority

Spring opaque resource server thường map `scope="orders.read orders.write"` thành `SCOPE_orders.read` và `SCOPE_orders.write`, để `AuthorizationFilter` kiểm theo action.

| Introspection response | API route | Kỳ vọng |
| --- | --- | --- |
| `active:true, scope=orders.read` | GET order có ACL hợp lệ | Có thể 200 |
| `active:true, scope=orders.read` | POST order | 403 |
| `active:true, scope=orders.write` | POST order có ACL hợp lệ | Có thể 201 |
| `active:true, scope=orders.write` | GET đòi `orders.read` | 403 |
| `active:true, scope=payments.read` | GET Orders | 403 |
| `active:true, scope=""` | Protected GET | 403 |
| `active:true, scope=orders.readonly` | GET đòi `orders.read` | 403 exact match |
| `active:false, scope=orders.write` | POST Orders | 401, không phải 403 |

### 9.1. Ví dụ read scope không đủ write

~~~java
@Test
void readOnlyTokenCannotCreateOrder() throws Exception {
    stubActive("ot_readonly", "orders.read");

    mvc.perform(post("/api/orders")
            .header("Authorization", "Bearer ot_readonly")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"S1\",\"quantity\":1}"))
        .andExpect(status().isForbidden());

    AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=ot_readonly")));
}
~~~

Nhớ assert **không mutate DB/queue**. Nếu endpoint dùng CSRF/cookie, HTTP 403 có thể do CSRF chứ không phải thiếu scope; thiết kế positive/negative controls để chứng minh lý do.

### 9.2. Không tự map role claim thành global admin

~~~json
{
  "active": true,
  "scope": "orders.read",
  "roles": ["BILLING_ADMIN"],
  "tenant_id": "tenant-a"
}
~~~

`roles`/`tenant_id` là custom fields, không phải OAuth scope. Không map `BILLING_ADMIN` thành `ROLE_ADMIN` toàn hệ thống chỉ vì một JSON mock chứa nó. Nếu cần custom converter, phải xác minh AS–RS contract và tenant-scoped role mapping.

### 9.3. Scope array không mặc nhiên hợp lệ

Theo RFC 7662, `scope` thường là String gồm scopes phân cách bởi dấu cách, không phải JSON array. Nếu AS profile dùng array, test converter có kiểm soát; không gọi String conversion lên mọi JSON value để cấp quyền.

## 10. Test issuer và audience: active=true chưa đủ

### 10.1. Token dành Payments gửi tới Orders

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/payments"],
  "scope": "orders.read",
  "sub": "user-42"
}
~~~

Orders phải từ chối theo **expected audience** dù AS trả `active:true`. Spring Security không mặc định tự thực hiện mọi issuer/audience policy đặc thù của hệ thống khi dùng opaque token, nên phải có validator và test wiring thật.

### 10.2. Java decorator kiểm exact audience

~~~java
final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;
    private final String expectedIssuer;
    private final Clock clock;

    AudienceCheckingIntrospector(OpaqueTokenIntrospector delegate,
                                String expectedAudience,
                                String expectedIssuer,
                                Clock clock) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
        this.expectedIssuer = expectedIssuer;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
        Object iss = p.getAttribute("iss");
        Object aud = p.getAttribute("aud");
        Object exp = p.getAttribute("exp");

        boolean issuerValid = expectedIssuer.equals(iss);
        boolean audienceValid;
        if (aud instanceof String s) {
            audienceValid = expectedAudience.equals(s);
        } else if (aud instanceof Collection<?> values) {
            audienceValid = !values.isEmpty()
                && values.stream().allMatch(String.class::isInstance)
                && values.contains(expectedAudience);
        } else {
            audienceValid = false;
        }

        Instant expiresAt;
        if (exp instanceof Instant i) {
            expiresAt = i;
        } else if (exp instanceof Number n) {
            expiresAt = Instant.ofEpochSecond(n.longValue());
        } else {
            expiresAt = null;
        }

        if (!issuerValid || !audienceValid ||
                expiresAt == null || !clock.instant().isBefore(expiresAt)) {
            throw new BadOpaqueTokenException(
                "Token not valid for this resource");
        }
        return p;
    }
}
~~~

**Lưu ý:** Đây là policy chọn `iss/aud/exp` bắt buộc, dù RFC 7662 cho phép optional. Cần imports, consistent Spring principal attribute normalization, safe numeric overflow handling và `nbf` validation nếu profile yêu cầu. Không ép `aud=123` hoặc `exp="tomorrow"` thành giá trị hợp lệ.

### 10.3. Test bean wiring với HTTP mock

Một unit test gọi `new AudienceCheckingIntrospector(fakeDelegate...)` chỉ chứng minh logic wrapper. Integration test qua `MockMvc` và HTTP mock phải chứng minh **chính bean này** được `SecurityFilterChain` sử dụng, không phải bean mock khác/trực tiếp Boot default.

### 10.4. Ma trận aud/iss

| AS metadata | Orders expected |
| --- | --- |
| `aud="https://api.example.com/orders"` | Accept nếu các rule khác đạt |
| `aud=["https://api.example.com/orders"]` | Accept |
| `aud=["Orders","Payments"]` | Chỉ accept khi exact registered identifiers/policy phù hợp |
| `aud=["https://api.example.com/payments"]` | Reject |
| `aud="https://api.example.com/orders-admin"` | Reject prefix collision |
| `aud="*"` | Reject wildcard không được phê duyệt |
| Missing `aud` | Reject theo explicit-aud contract |
| `aud=42` | Reject malformed |
| `iss="https://auth.example.com.evil"` | Reject |
| `iss=staging AS` | Production reject |
| Correct aud + expired `exp` | Reject |

Không dùng URI của HTTP request (đặc biệt `Host/X-Forwarded-Host` do client kiểm soát) làm expected audience. Lấy từ trusted RS config.

## 11. Kiểm thử expiration, nbf và clock

### 11.1. Đừng hardcode expiry cũ

Test positive nên dùng `Instant.now().plusSeconds(300).getEpochSecond()` hoặc injected fixed Clock để tránh flaky tests. Test negative dùng clock nhất quán.

| Time metadata | Expected |
| --- | --- |
| `exp > now` | Continue nếu policies khác đạt |
| `exp == now` | Expired |
| `exp < now` | Expired |
| `nbf > now` | Not yet active |
| `nbf <= now` | Continue |
| `exp` missing khi contract yêu cầu | Deny |
| `exp="tomorrow"` hoặc object | Schema reject |
| `exp` milliseconds thay seconds | Không tạo TTL dài bất hợp lý |
| `nbf > exp` | Invalid temporal policy |

### 11.2. Cache hard TTL không vượt exp

RFC 7662 quy định khi response có `exp`, không cache quá thời điểm đó. Ví dụ:
 
~~~text
t0: AS confirms active=true, exp=t0+8s
max positive TTL=15s
clock margin=2s
hard TTL=6s
t0+5s: cache HIT may be valid
t0+7s: must revalidate or deny if AS unavailable
~~~

Không gia hạn cache theo sliding TTL. Với `Clock.fixed`, bảo đảm test clock của converter/decorator/cache nhất quán; fake clock một nơi và wall clock nơi khác gây failures khó hiểu.

### 11.3. Test ràng buộc sender sau cache hit

Token có `cnf.jkt` (DPoP) hoặc `cnf.x5t#S256` (mTLS) có thể cần proof/certificate trên **mỗi** request. AS mock trả `active:true` không tự chứng minh sender possession; cache hit cũng không thay proof verification.

## 12. Mock AS 400/401/403/429/5xx và kiểm lỗi đúng lớp

Khi RS gọi AS, HTTP status **không đồng nghĩa** HTTP status RS phải trả về client. Một HTTP `401` từ AS thường là credential của **RS introspection caller** sai; token của user có thể vẫn active.

### 12.1. AS 401 do RS caller sai secret

~~~java
@Test
void invalidRsCredentialMustNeverAuthenticate() throws Exception {
    AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
        .willReturn(aResponse().withStatus(401)
            .withHeader("WWW-Authenticate",
                "Basic realm=\"introspection\"")));

    mvc.perform(get("/api/orders/101")
            .header("Authorization", "Bearer ot_valid"))
        .andExpect(status().is5xxServerError());
}
~~~

**Điều kiện:** Assertion 5xx chỉ đúng nếu RS đã triển khai **custom dependency-error mapping**. Tùy Spring Security version và introspector implementation, lỗi có thể được chuyển thành `AuthenticationException` rồi trả 401 mặc định. Không tuyên bố cứ có WireMock 401 thì Spring tự trả 503; hãy test và cấu hình `AuthenticationEntryPoint`/failure handling đúng contract.

### 12.2. AS 403 caller forbidden

AS chấp nhận caller identity nhưng không cho introspect resource/caller context. Đây là **upstream RS→AS authorization**, không tự đồng nghĩa thiếu scope của user. Fail closed, alert registration/policy. AS có thể chọn `active:false` thay vì HTTP 403 để tránh rò metadata; mock phải phản ánh contract thực.

### 12.3. AS 400/404 lỗi tích hợp

AS 400 có thể do thiếu form `token`, sai content type/encoding; AS 404 thường là endpoint/path sai. Không retry hàng loạt cùng request sai. Test phải phát hiện RS không im lặng fallback sang endpoint khác hoặc bỏ authentication.

### 12.4. AS 429 rate limited

~~~java
AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse()
        .withStatus(429)
        .withHeader("Retry-After", "2")));
~~~

AS đang quá tải/rate-limit. Retry, nếu được cấu hình, phải theo **bounded retry budget**, jitter và remaining request deadline. `Retry-After=2` không có nghĩa API có SLA 200 ms phải chờ 2 giây. Không gán `active:false` cho 429, không cấp quyền do lỗi tạm thời.

### 12.5. AS 5xx

~~~java
AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse().withStatus(503)));
~~~

Không có verified token decision mới. Với cache miss, fail closed. Nếu positive cache còn hard TTL, có thể cho phép theo policy đã phê duyệt, nhưng **không dùng stale principal quá hạn**.

### 12.6. AS 200 nhưng body sai schema

~~~json
{"active":"true"}
~~~

~~~json
{"active":null}
~~~

~~~json
{"error":"temporarily_unavailable"}
~~~

Một HTTP 200 không chứng minh token active. Cần valid Boolean `active`. Nếu thư viện converter permissive theo version, bổ sung strict validation và tests để không vô tình cấp quyền khi schema bị drift.

### 12.7. Ma trận mapping gợi ý

| Kết quả upstream AS | Internal classification | External API thường muốn |
| --- | --- | --- |
| 200 `active:false` | Verified inactive | 401 `invalid_token` |
| 200 active=true, aud/exp/iss invalid | Token policy invalid | 401 `invalid_token` |
| Valid token nhưng scope thiếu | Authorization deny | 403 `insufficient_scope` |
| 401 RS caller authentication | AS caller credential error | 503/5xx dependency error theo contract |
| 403 RS caller permission | AS authorization/config error | 503/5xx |
| 429 upstream rate limit | AS throttled | 503 hoặc 429 theo API contract |
| 5xx, timeout, TLS | Verification unavailable | 503/504 tùy contract |
| 200 malformed JSON | Protocol/schema fault | Fail closed, thường 5xx |

RFC 6750 mô tả Bearer challenges 401/403; RFC 7662 mô tả introspection. **Không sao chép mù upstream AS HTTP 401 thành user-token 401.**

## 13. Delay, network faults và timeout

### 13.1. Fixed delay với WireMock

~~~java
AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(okJson("{\"active\":true}")
        .withFixedDelay(2500)));
~~~

Nếu RS read timeout được đặt 500 ms, test phải quan sát request bị từ chối theo contract, và business handler **không** được chạy khi timeout. Nếu response chậm đến sau deadline, không được mutate order hay ghi message muộn do callback.

**Lưu ý:** Spring Boot mặc định và custom introspector có thể dùng HTTP client khác; chỉ thêm một custom property `app.introspection.timeout` chưa làm timeout thực sự có hiệu lực. Cần kiểm actual HTTP client configuration.

### 13.2. Connection reset

Với API WireMock tương ứng:
 
~~~java
AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse()
        .withFault(Fault.CONNECTION_RESET_BY_PEER)));
~~~

Khi mock đóng kết nối, HTTP client phải coi token state unknown. Không parse partial body rồi cho phép. Kiểm timeout, reset, truncation, redirect tới origin lạ và content-type HTML.

### 13.3. TLS ở loopback test khác TLS production

WireMock HTTP localhost giúp kiểm protocol AS nhưng **không tự kiểm TLS truststore/hostname verification**. Muốn test TLS, cấu hình mock HTTPS + test certificate và xác minh RS không chấp nhận untrusted certificate, hostname mismatch hoặc mTLS client cert sai. Không sửa production client thành `trustAllCertificates=true` để cho mock HTTPS pass.

### 13.4. AS lỗi rồi phục hồi

Mô phỏng:
 
~~~text
request 1: AS 503
request 2: AS 200 active=true
~~~

Đây là test resilience, không chứng minh token được cấp mới sau outage. Với bounded retries, assert attempts ≤ policy và không vượt deadline. Với no-retry policy, request đầu fail closed, request sau có thể thành công khi AS đã phục hồi.

### 13.5. Không catch mọi exception rồi ném BadOpaqueTokenException

Sai:

~~~java
try {
    return remote.introspect(token);
} catch (Exception failure) {
    throw new BadOpaqueTokenException("Token revoked");
}
~~~

Đoạn này khiến AS credential 401, timeout và 503 đều biến thành lỗi token của user, gây refresh/login storm. Cần phân biệt **VerifiedActive / VerifiedInactive / VerificationUnavailable**, giữ error class từ HTTP boundary rồi mapping qua Spring AuthenticationEntryPoint/handler theo version.

## 14. Cache introspection: cách mock AS xác minh được cache policy

Một RS có thể cache response active để giảm tải AS, nhưng cache cũng khiến số lượng HTTP requests ít hơn số lượng API requests.

### 14.1. Ba trạng thái cache

~~~text
t0:  AS confirms T1 active, RS caches verified principal.
t1:  AS becomes unavailable.
t2:  Request with T1, entry still within hard TTL:
     may authenticate if approved policy allows.
t3:  Request with unseen T2:
     cache miss; AS unavailable; fail closed.
t4:  T1 entry passes hard TTL:
     cannot reuse even though AS remains down.
~~~

**Không lấy token T1 cache HIT để suy token T2 active.**

### 14.2. Cache key cần gắn trusted context

~~~text
cache key = (
  trusted issuer,
  authenticated RS caller identity,
  expected resource audience,
  tenant/policy partition if relevant,
  policy generation/version,
  HMAC_SHA256(cacheFingerprintKey, rawToken)
)
~~~

Raw token không nên xuất hiện trong Redis key, log hoặc metric label. Nếu AS caller-specific introspection, Orders và Payments không được dùng chung “`T1→active`” decision mà không kiểm đúng caller/audience context.

### 14.3. Hard TTL theo exp và revocation SLO

RFC 7662 nêu rằng nếu response có `exp`, RS **không được cache quá thời điểm đó**. Thời gian effective:
 
\[
TTL=\max(0,\min(TTL_{\rm policy},exp-now-\delta)).
\]

Clock/latency margin `δ` cần được xem xét. Revocation SLO có thể còn nghiêm ngặt hơn; nếu payment refund cần nhận biết revoke sớm, dùng no-cache/short TTL hoặc invalidation đáng tin.

### 14.4. Test cache hit với AS verify

~~~text
Given:
  test cache empty
  mock AS returns active for T1
When:
  GET with T1 twice within TTL
Then:
  if caching enabled:
    both HTTP requests may succeed
    AS POST count expected = 1

When:
  cache hard TTL expires and AS returns active=false
Then:
  next request must be rejected
~~~

Với cache disabled, AS POST count có thể bằng 2. Đừng mặc định 1 cho mọi project; test phải document cache policy.

### 14.5. AS lỗi không được negative-cache thành token revoked

| AS response | Có thể cache? |
| --- | --- |
| 200 active=true đã kiểm issuer/aud/time | Positive within hard TTL |
| 200 active=false | Có thể negative TTL ngắn, bounded |
| 401 caller credential failed | **Không** cache như inactive |
| 403 caller forbidden | **Không** cache như inactive |
| 429/5xx/timeout/TLS | **Không** cache như inactive |
| 200 malformed | **Không** cache valid/inactive |
| Token valid nhưng audience sai | Không cache decision cho RS khác |

Cache error handling nên tách `tokenDecision` và `upstreamError`, không biểu diễn cả hai bằng cùng Boolean false.

### 14.6. Single-flight và cache stampede

Nhiều concurrent GET cùng token sau cache expiry có thể tạo hàng trăm introspection calls. Test chạy N requests đồng thời rồi verify số AS POST nằm trong bounded policy. Một single-flight chỉ trong JVM không chứng minh coordination giữa pods; với Redis phải kiểm distributed lock/races nếu thiết kế dùng.

### 14.7. Không áp HTTP stale-if-error vào authentication một cách ngẫu nhiên

Một HTTP CDN có thể serve stale content khi origin lỗi. **Authentication decisions không được tự làm vậy**: cached principal quá hard TTL có thể chấp nhận revoked/expired token. Nếu có emergency mode, phải có explicit risk approval và không vi phạm `exp`; không ngầm bật stale principal.

## 15. Mock revocation: thay state từ active sang inactive

### 15.1. Tư duy kịch bản

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Test
    participant RS as Resource Server
    participant AS as Mock AS
    T->>AS: Set token T1 ACTIVE
    T->>RS: GET with T1
    RS->>AS: POST introspect T1
    AS-->>RS: active=true
    RS-->>T: Allowed if scope and ACL pass
    T->>AS: Change T1 state INACTIVE
    T->>RS: GET with T1
    RS->>AS: POST if not cache hit
    AS-->>RS: active=false
    RS-->>T: 401
~~~

Mock state change **không phải AS production revoke endpoint**, chỉ chứng minh RS xử lý kết quả mới.

### 15.2. WireMock scenarios

~~~java
AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=ot_T1"))
    .inScenario("revoke-T1")
    .whenScenarioStateIs(Scenario.STARTED)
    .willReturn(okJson(activeResponse("user-42", "orders.read")))
    .willSetStateTo("REVOKED"));

AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=ot_T1"))
    .inScenario("revoke-T1")
    .whenScenarioStateIs("REVOKED")
    .willReturn(okJson("{\"active\":false}")));
~~~

Import `Scenario` theo WireMock version. Scenario minh họa active ở **lần introspection đầu** rồi inactive ở lần kế. Nếu cache còn valid, request thứ hai có thể không gọi AS, nên không được assert revoke “tức thời” trừ khi policy thiết kế như vậy.

### 15.3. Invalidation race

~~~text
1. RS calls AS for T1, active=true response is delayed.
2. Admin revokes T1; invalidation event clears cache.
3. Old response arrives after invalidation.
4. Loader writes active=true back into cache.
~~~

Đây là **stale resurrection**. Test cần generation/version fencing hoặc race control bằng latches/fake clock thay vì chỉ `Thread.sleep`. HTTP mock tái hiện response delay, còn cache/event harness điều khiển event order.

## 16. MockWebServer: lựa chọn nhẹ cho HTTP exchange

WireMock có DSL cho nhiều stubs theo token. **OkHttp MockWebServer** phù hợp khi cần enqueue responses theo thứ tự và đọc `RecordedRequest`.

### 16.1. Kiểu sử dụng cơ bản

~~~java
class OpaqueWithMockWebServerIT {
    static MockWebServer as;

    @BeforeAll
    static void start() throws IOException {
        as = new MockWebServer();
        as.start();
    }

    @AfterAll
    static void stop() throws IOException {
        as.shutdown();
    }

    @Test
    void sendsFormTokenAndBasicCredential() throws Exception {
        as.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"active\":false}"));

        // Trigger Spring HTTP request that introspects ot_T1.
        // Test config must point to as.url("/oauth2/introspect").

        RecordedRequest req = as.takeRequest(3, TimeUnit.SECONDS);
        assertNotNull(req, "RS did not contact mock AS");
        assertEquals("POST", req.getMethod());
        assertEquals("/oauth2/introspect", req.getPath());
        assertTrue(req.getBody().readUtf8().contains("token=ot_T1"));
        // In a test helper, decode/check Basic caller credentials.
    }
}
~~~

Đây là skeleton: cần imports, thực sự trigger API request và cấu hình URI qua test setup. Với `@DynamicPropertySource`, mock phải start **trước Spring ApplicationContext property consumption**. `takeRequest` có timeout hữu hạn để tránh test treo.

### 16.2. RecordedRequest cần kiểm gì?

- HTTP `POST` và path chính xác.
- Content-Type form URL-encoded.
- Decoded `token` đúng synthetic token (không chỉ substring).
- `Authorization: Basic ...` thuộc RS caller expected theo contract.
- Optional `token_type_hint` nếu client gửi.
- Không đặt raw access token vào Basic header thay client secret.

Không log `req.toString()`/headers/body trong CI: RecordedRequest có thể chứa credentials/token.

### 16.3. Nhược điểm FIFO response queue

~~~java
as.enqueue(new MockResponse().setBody("{\"active\":true}"));
as.enqueue(new MockResponse().setBody("{\"active\":false}"));
~~~

Nếu request #2 cache HIT, response #2 được dùng cho request #3, làm test flaky. Với concurrency nên dùng isolated server hoặc WireMock stubs theo token thay vì phụ thuộc FIFO.

### 16.4. Fault injection

MockWebServer có socket policies để disconnect/truncate/timeout, nhưng tên APIs phụ thuộc phiên bản. Mọi fault phải khiến RS coi token state unknown và fail closed khi không có verified cache. Không sử dụng test fixtures đòi production AS outage.

### 16.5. So sánh lựa chọn

| Nhu cầu | Thường phù hợp |
| --- | --- |
| Nhiều token fixtures theo request form | WireMock |
| Scenarios active→inactive | WireMock |
| Count calls theo token | WireMock journal |
| Xem raw first request | MockWebServer RecordedRequest |
| FIFO response sequence | MockWebServer |
| Fault injection | Cả hai, tùy version |
| Concurrent requests | WireMock token mappings dễ kiểm ổn định hơn |

## 17. Reactive WebFlux: không dùng MockMvc để test ReactiveOpaqueTokenIntrospector

### 17.1. Servlet và Reactive khác nhau

| Servlet | Reactive |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `MockMvc` | `WebTestClient` |
| Blocking HTTP client | Reactive HTTP client |
| Spring MVC handlers | WebFlux handlers |

Không dùng blocking introspection call trực tiếp trên WebFlux event loop. Cần reactive client, timeouts, backpressure và error mapping phù hợp.

### 17.2. WebTestClient skeleton

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class ReactiveOpaqueIntrospectionIT {

    @Autowired WebTestClient client;

    @Test
    void inactiveTokenIsRejected() {
        // Given: mock AS HTTP 200 {"active":false}
        client.get()
            .uri("/api/orders/101")
            .headers(h -> h.setBearerAuth("ot_inactive"))
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

Vẫn cần mock AS dynamic URL và correct ReactiveOpaqueTokenIntrospector wiring. Đoạn này là skeleton, không là test chạy độc lập.

### 17.3. Async error classification

~~~text
Verified active   -> Authentication succeeds
Verified inactive -> Authentication fails, 401
AS unavailable    -> No Authentication, safe dependency error by contract
~~~

Không dùng `onErrorResume(error -> Mono.just(adminPrincipal))` khi AS timeout. Token state cache không được vượt `exp`, và request proof DPoP/mTLS vẫn cần verify per request.

### 17.4. Reactor context

Không giả định `ThreadLocal` Servlet tự truyền qua Reactor scheduler. Với tenant-scoped principal, test parallel requests qua WebTestClient và không reuse identity/role của request trước.

## 18. Mocked HTTP và AS contract test là hai tầng khác nhau

### 18.1. AS–RS contract cần được xác nhận

~~~text
AS issuer: https://auth.example.com
RS caller: orders-rs-introspection
Introspection endpoint: /oauth2/introspect
RS auth method: HTTP Basic in test / approved production method
Request: form token=<opaque>, optional token_type_hint
Response: HTTP 200, JSON Boolean active
Optional profile fields consumed: scope, aud, iss, exp, sub, tenant_id
Unknown or unauthorized-to-introspect token: active=false per AS policy
Caller credential error: HTTP 401
~~~

Mock chỉ thực hiện hợp đồng **ta đã viết**. Nó không chứng minh AS thực có đúng output đó.

### 18.2. AS staging/test realm nên xác minh

- RS caller registration/credentials và TLS/mTLS.
- Scope/audience/issuer response metadata thật và types sau Spring converter.
- `active:false` khi token unknown, expired hoặc revoked.
- Caller-specific introspection visibility.
- Issuance policy resource indicators/scope/tenant.
- Revocation/refresh token lifecycle và replication behavior.
- Secret/certificate rotation.

Dùng synthetic clients/tokens quyền thấp; không dùng production accounts.

### 18.3. Không copy logs production vào fixtures

Logs có thể chứa Bearer tokens, email, subject, tenant, roles hoặc RS secret. Tạo sanitized synthetic responses và chỉ giữ fields cần test, phù hợp privacy/retention.

### 18.4. Contract drift sau upgrade

Spring Security/AS/WireMock/JDK upgrade có thể thay:
 
- Attribute type `exp` Number/Instant.
- Representation `aud` String/Collection.
- HTTP Content-Type/Accept, form parameter order.
- Exception mapping AS 401/429/5xx/timeouts.
- Client secret injection, Base64 encoding/mTLS.
- Filter chain/entrypoint behavior.
- Cache behavior và parsing strictness.

Tests cần strict với security invariants nhưng không quá ràng buộc optional parameter order/content được AS cho phép.

## 19. Test fixtures, parallel execution và context lifecycle

### 19.1. Synthetic token inventory

~~~text
ot_read_A
ot_write_A
ot_read_B
ot_wrong_audience
ot_wrong_issuer
ot_expired
ot_future_nbf
ot_revoked
ot_unknown
ot_sender_bound
~~~

Tên tokens chỉ phục vụ readability, **không bao giờ parse prefix token để cấp quyền trong RS**.

### 19.2. Reset WireMock không xóa RS cache

~~~java
@BeforeEach
void reset() {
    AS.resetAll();
}
~~~

Nếu RS cache còn positive entry từ test trước, request có thể không gọi AS. Dùng unique token per test, explicit cache cleanup hoặc isolate Spring test context; tests cache riêng nên cố ý warm và điều khiển TTL.

### 19.3. Spring ApplicationContext caching

Spring TestContext có thể reuse context giữa test classes. Nếu mock URI/lifecycle khác nhau nhưng context cũ còn chứa introspection URI, test sẽ kết nối mock đã stop. Chọn chiến lược:
 
- Shared mock server có lifetime dài hơn context.
- Context properties/configuration key riêng.
- `@DirtiesContext` khi thật sự cần đổi server/config, cân nhắc runtime.
- Không stop server trước khi context không còn dùng.
- Chạy test suite nhiều vòng để phát hiện flaky behavior.

### 19.4. Parallel tests và resetAll

Nếu tests A/B cùng server:
 
~~~text
A: resetAll(); stub T_A; perform request
B: resetAll(); stub T_B; perform request
A: verify T_A -> fails because B removed mapping or journal
~~~

Dùng isolated server per test class, tắt parallel mode với shared mutable server, hoặc implement lifecycle/fixtures isolation phù hợp. Dynamic port tránh va chạm port; nhưng không tự giải quyết shared server state.

### 19.5. Fast và heavy suites

| Tầng | Tần suất gợi ý |
| --- | --- |
| Unit converter/validator | Mỗi PR |
| MockMvc + WireMock HTTP | Mỗi PR/CI module |
| AS staging contract | Theo integration/release |
| Testcontainers AS/database | Integration/nightly |
| Chaos AS outage và concurrent load | Security/performance pipeline |
| Production synthetic probes | Theo SRE policy với test identities |

Không dùng một mock HTTP suite làm bằng chứng AS production đủ khả dụng trên mọi region.

## 20. Multi-Resource Server, multi-tenant và caller-scoped introspection

### 20.1. Cùng AS, hai RS callers

~~~text
AS issuer: https://auth.example.com

Orders:
  introspection caller = orders-rs
  expected audience = https://api.example.com/orders

Payments:
  introspection caller = payments-rs
  expected audience = https://api.example.com/payments
~~~

Một token:
 
~~~json
{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "sub": "user-42"
}
~~~

Orders có thể chấp nhận nếu mọi policy check đạt. Payments phải **từ chối wrong audience**, dù AS trả `active:true`. Một AS caller-aware có thể trả `active:false` cho Payments thay vì tiết lộ metadata Orders, và test phải chấp nhận behavior được contract quy định.

### 20.2. Mock caller credentials theo RS

~~~text
Orders caller credentials -> allowed to introspect Orders tokens
Payments caller credentials -> allowed to introspect Payments tokens
Orders caller asks Payments token -> active=false or denied per AS policy
~~~

Không dùng một mock superuser introspection credential rồi kết luận caller isolation production đúng. Với WireMock, tạo mappings riêng theo Basic caller + form token và verify từng request.

### 20.3. Tenant không nằm trong OAuth scope mặc định

AS custom response có thể chứa `tenant_id="tenant-a"`. Nếu client dùng token A gọi:
 
~~~http
GET /api/tenants/tenant-b/orders/order-b-101
Authorization: Bearer ot_read_A
~~~

RS phải kiểm token-bound tenant hoặc trusted membership/ACL; **scope `orders.read` không tự là quyền đọc mọi tenants**. Test A/A và B/B positive controls kèm A/B và B/A negatives.

### 20.4. Role claims và collision object ID

Dữ liệu synthetic:
 
~~~text
Alice: tenant A Viewer
Bob: tenant B Manager
Dave: A Viewer, B Manager
A/order-101 and B/order-101 share a local object ID
~~~

Test endpoint list/count/detail với database tenant predicates, không dùng global `ROLE_ADMIN` vì role được mock cho một tenant. Không kết luận isolation đúng chỉ vì HTTP 403 khi mock AS bị outage (positive controls phải pass).

### 20.5. Service-to-service và token exchange

Khi Orders gọi Payments, user token `aud=Orders` không tự có quyền tại Payments. Nếu dùng RFC 8693 Token Exchange:

~~~text
Orders -> AS token exchange with delegated subject token
AS -> new narrow opaque token aud=Payments
Orders -> Payments with new token
Payments -> AS introspect new token
~~~

**Mock introspection server chỉ mô phỏng endpoint introspection**, không tự triển khai token endpoint/exchange/issuer policy. Muốn kiểm token exchange phải thêm mock/test của token endpoint theo RFC 8693 và integration AS contract, không “biến” Orders token thành Payments token bằng stub active.

## 21. DPoP, mTLS và proof-of-possession không do mock AS xác minh hộ

### 21.1. DPoP metadata

~~~json
{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "cnf": {"jkt": "test-public-key-thumbprint"}
}
~~~

Với RFC 9449, RS còn phải verify DPoP proof: signature, `htm`, `htu`, `ath`, `iat`, `jti`, nonce/replay per profile. Mock AS chỉ trả metadata; nó **không tự kiểm proof** trong request tới RS. Test riêng missing proof, mismatched key và replay attempt.

### 21.2. mTLS-bound token

RFC 8705 có thể dùng `cnf.x5t#S256` ràng token với client certificate. RS cần verified certificate từ TLS peer/trusted gateway và kiểm thumbprint. HTTP mock AS `active:true` không chứng minh certificate match. Test proxy header spoofing và trust path.

### 21.3. Cache HIT vẫn cần request proof

Một cached principal `active:true` không cho phép bỏ DPoP/mTLS proof ở request mới. Kiểm mỗi request; lỗi proof nên bị từ chối dù AS đang unavailable và token state cache còn hạn.

### 21.4. Client credentials token không phải user token

Machine token có `client_id=orders-service` mà không có user `sub`. Test converter/authorization theo workload identity; không ép `sub=user-42` vào mọi response giả rồi cấp quyền của user.

### 21.5. Introspection privacy

AS có thể không cho Orders caller xem Payments token và trả `active:false`; đây không nhất thiết là token revoked. Mock AS nên có caller-scoped fixtures để phát hiện việc RS dùng nhầm introspection credentials giữa services.

## 22. Case study: kiểm thử Orders API bằng một mock AS

### 22.1. Bối cảnh giả lập

Một nền tảng thương mại có:
 
~~~text
Commerce Authorization Server:
  /oauth2/introspect
  caller: orders-rs / test-only-secret
  issuer: https://auth.example.com

Orders Resource Server:
  /api/orders/{id}
  POST /api/orders
  expected aud: https://api.example.com/orders
  read scope: orders.read
  write scope: orders.write

Payments Resource Server:
  expected aud: https://api.example.com/payments

Tenants:
  Atlas Retail = tenant A
  Beacon Shop  = tenant B
~~~

Dùng WireMock trên dynamic port và synthetic tokens, seed hai orders có ID local trùng để kiểm object/tenant isolation. Không gắn quyền “Admin” vào mọi principal trong mock.

### 22.2. Token fixture catalog

| Token | AS mock response | Ý nghĩa |
| --- | --- | --- |
| `ot_A_read` | active=true, aud=Orders, tenant=A, scope=orders.read | Alice đọc dữ liệu A |
| `ot_A_write` | active=true, aud=Orders, tenant=A, scope=orders.write | Alice ghi dữ liệu A |
| `ot_B_read` | active=true, aud=Orders, tenant=B, scope=orders.read | Bob đọc dữ liệu B |
| `ot_wrong_aud` | active=true, aud=Payments, scope=orders.read | Test Orders audience check |
| `ot_wrong_iss` | active=true, iss=untrusted AS, aud=Orders | Test issuer check |
| `ot_expired` | active=true, exp in past | Test expiry check |
| `ot_inactive` | active=false | Test no Authentication |
| `ot_sender_bound` | active=true, cnf.jkt=key-1 | Test DPoP request proof |
| `ot_unknown` | active=false | Privacy-preserving unknown token |
| `ot_bad_schema` | HTTP 200, active="true" | Protocol/strict type test |

### A. Alice đọc order A với token hợp lệ

1. `AS.resetAll()`.
2. Stub `ot_A_read` response active=true, scope=orders.read, aud Orders, issuer trusted, exp future.
3. `MockMvc GET /api/tenants/A/orders/101` với Bearer `ot_A_read`.
4. Assert HTTP 200/authorized domain result.
5. Verify WireMock nhận đúng POST form token, RS Basic.
6. Assert response không có B data.

### B. Alice dùng token A đọc order B

AS vẫn trả active=true cho token A; request thay route target `/tenants/B/orders/101`. Kết quả phải deny (403 hoặc 404 theo API contract), **không trả B record**. Đây là business tenant authorization, khác AS token validation.

### C. Alice dùng read token POST order

AS active=true scope `orders.read`. RS filter/authorization từ chối write (thường 403); DB không tạo order, không gửi event. Test POST với write token A cũng phải thành công theo policy để ngăn **PASS giả do route luôn 403**.

### D. Alice dùng token dành Payments để đọc Orders

AS trả active=true nhưng `aud=Payments`. Custom audience validator của Orders từ chối token. Nếu test trả 200, tức là **custom introspector chưa được wire vào security chain** hoặc check audience sai.

### E. AS báo inactive

AS HTTP 200 `{"active":false}`. GET trả 401, không tạo principal; test không cần biết token unknown/revoked/expired.

### F. AS không match token do request sai form

RS gửi Content-Type JSON hoặc form key `access_token` thay `token`; WireMock không match stub và trả 404. Test phải fail, giúp phát hiện bug HTTP integration. Không thêm catch-all active stub để che lỗi.

### G. RS Basic secret sai

Test override secret sai có chủ đích; AS stub yêu cầu secret đúng rồi trả HTTP 401 cho caller không hợp lệ. Token user có thể vẫn active. RS fail closed; custom error mapping trả dependency error, không bảo client refresh user token.

### H. AS HTTP 429

AS trả 429/Retry-After; RS không gọi AS vô hạn. Verify số lần POST trong retry budget, external status theo API contract, không có business action.

### I. AS HTTP 503

AS unavailable; với cache miss, RS từ chối. Nếu policy low-risk cho phép positive cache còn hạn, test riêng cache HIT; không dựa vào mock AS 503 rồi trả principal mặc định.

### J. AS timeout

WireMock delay vượt configured RS read timeout. Test latency bound, không có order side effect, không log raw token. Kiểm timeout ở **HTTP client thực** chứ không chỉ assert một fake exception.

### K. AS trả malformed JSON

AS HTTP 200 `{"active":"true"}`. RS phải không cấp quyền theo strict contract. Nếu framework tự coerce type, custom validator/test phải làm rõ.

### L. AS trả JSON valid nhưng thiếu `aud`

Trong hệ thống chọn explicit audience contract, thiếu aud phải từ chối. Không suy aud từ endpoint URL hoặc client header.

### M. Token expired

AS mock có `active:true` nhưng `exp<=now`, RS policy kiểm expiry; không tạo authentication hợp lệ cho protected route. Positive expiry case dùng clock đồng bộ.

### N. Multi-audience token

AS trả aud=[Orders,Reports] với scope Orders. Orders chỉ accept nếu AS–RS policy cho phép multi-audience, và vẫn phải kiểm đúng scope/ACL. Payments không được accept nếu aud không chứa Payments.

### O. Shared cache giữa Orders và Payments

Orders cache T1 active. Payments cũng nhận T1 nhưng khác audience/RS caller. Test cache key context không cho Payments reuse positive decision của Orders. AS mock có thể trả `active:false` cho Payments caller khi introspect T1.

### P. Cached token bị revoke

AS lần đầu trả active=true; sau đó inactive. Với cache disabled, request sau phải 401. Với cache enabled, test stale window theo hard TTL/invalidation SLO, không assert không thực tế “revoke tức thời”.

### Q. Cache stampede

Khởi chạy nhiều GET đồng thời cùng token khi cache empty; WireMock đếm AS POST. Bounded concurrency/single-flight phải bảo vệ AS. Test nào không có single-flight policy phải đo đúng số calls nhưng không kết luận đó là một lỗi bảo mật tự động.

### R. RS startup dùng nhầm production URL

Tắt WireMock và thực hiện request. Test phải fail/dependency unavailable; nếu vẫn 200, kiểm config override, alternate bean, caches/permitAll. Không để test tự fallback tới production AS.

### S. Same subject ở hai issuers

AS mock có CommerceAS:user-42 và PartnerAS:user-42. Resource/tenant policy không gộp identities chỉ theo `sub`. Test issuer enforcement/identity namespace.

### T. DPoP token thiếu proof

AS response có `cnf.jkt` nhưng API request không có DPoP proof. RS sender-constrained policy phải từ chối; HTTP mock AS không làm phần proof verification thay RS.

### U. mTLS certificate mismatch

AS trả `cnf.x5t#S256`; request trình certificate khác. RS/gateway binding check từ chối dù `active:true`. Một HTTP loopback mock không thay test TLS termination.

### V. Mock server reset giữa hai concurrent tests

Test A stub token A, test B cùng server gọi `AS.resetAll()`, A nhận 404. Đây là flaky test environment, không phải token invalid. Cần isolate server state và context lifecycle.

### W. GET pass nhưng POST 403 vì CSRF thay vì thiếu scope

Nếu ứng dụng dùng session/cookies, CSRF filter có thể chặn POST trước authority check. Positive write-token POST phải thành công với đúng CSRF/session test setup; negative read-token POST 403 mới chứng minh thiếu scope.

### X. Spring TestContext reused với old mock URL

Class A stop server ở dynamic port P1, class B reuse Spring context vẫn trỏ P1. Requests timeout dù class B server chạy P2. Dùng context isolation/long-lived mock lifecycle hoặc test properties được phân biệt rõ.

### Y. Raw token lọt vào logs

Một exception thông báo `POST /introspect body=token=ot_live...`. Test redaction không để raw token, RS Basic secret hay full introspection response vào console/CI/APM, kể cả khi chỉ là synthetic trong fixtures.

### Z. Request B từ client khác khi AS đang outage

Một cached positive decision cho token A không được đem dùng cho token B. Mock AS 503, token B cache miss phải fail closed; cache token A còn hạn chỉ được dùng theo approved policy. Không dùng one global `lastAuthenticatedPrincipal`.

### 22.3. Mẫu assertions cho mỗi case

~~~text
Given:
  known token fixture + AS stub + expected AS caller
When:
  API request sent via Spring Security HTTP filters
Then:
  correct external status and sanitized error body
  correct AS mock request count/method/form/credentials
  correct authentication vs authorization stage
  no unauthorized DB mutation/queue/file side effects
  no cross-tenant data or credential leakage
~~~

Case study cho thấy **một mock introspection server hữu ích khi nó trở thành công cụ chứng minh behavior của RS**, không chỉ là nơi phát JSON `active:true` cho mọi request.

## 23. Ma trận kiểm thử Mock Introspection Server

Đây là **security acceptance matrix** cho Spring Security opaque token tests. Mỗi case cần xác minh **HTTP result + backchannel AS request + security outcome + no unauthorized side effects**. Một số cases có thể nằm ở unit, integration, AS contract hoặc chaos tier, không nhất thiết chạy tất cả sau mỗi commit.

| ID | Nhóm | Mock AS / input | Expected outcome |
| --- | --- | --- | --- |
| M01 | Setup | WireMock dynamic port start trước Spring context | RS dùng đúng mock URI |
| M02 | Setup | Static port đã bị chiếm | Suite không phụ thuộc static port |
| M03 | Setup | AS mock không chạy | Fail/dependency unavailable, no production fallback |
| M04 | Setup | Wrong test URI property name | Test phát hiện mock không nhận POST |
| M05 | Setup | Custom introspector hardcodes AS URI | Test phát hiện không dùng mock |
| M06 | Setup | Spring context reused with old mock URL | Detect/isolate contexts |
| M07 | Setup | AS mappings reset trước test | No stale stubs |
| M08 | Setup | RS cache không reset giữa tests | Avoid cross-test hidden hits |
| M09 | Setup | Parallel test resets shared WireMock | Isolation prevents flaky behavior |
| M10 | Setup | Dynamic port thay đổi giữa test classes | Correct URI/lifecycle |
| M11 | Request | GET protected route with Bearer ot_read | Introspection POST xảy ra |
| M12 | Request | No Bearer header | 401, no AS call |
| M13 | Request | Malformed Authorization header | No trusted principal |
| M14 | Request | Two Bearer credentials in one header | No parse ambiguity/allow |
| M15 | Request | AS receives GET instead of POST | Test fails |
| M16 | Request | Wrong introspection path | Test fails, not active |
| M17 | Request | Missing form token parameter | Protocol/integration failure |
| M18 | Request | Form sends access_token instead of token | Detect wrong form key |
| M19 | Request | Content-Type JSON instead of form | Detect protocol mismatch |
| M20 | Request | Form token URL-encoded with special chars | Correct decoded token |
| M21 | Request | token_type_hint omitted | Allowed if AS contract permits |
| M22 | Request | token_type_hint supplied | AS sees expected value |
| M23 | Request | Client Bearer token put in AS Basic header | Detect credential confusion |
| M24 | Request | RS Basic username wrong | AS caller auth failure |
| M25 | Request | RS Basic secret wrong | AS caller auth failure |
| M26 | Request | RS Basic credential leaked in logs | Privacy test fails |
| M27 | Request | Raw token leaked in logs | Privacy test fails |
| M28 | Request | Unmatched WireMock request | No active fallback |
| M29 | Request | AS mock response correct but journal empty | Investigate bypass/cache |
| M30 | Positive | HTTP 200 active=true, read scope | Read allowed subject to ACL |
| M31 | Positive | HTTP 200 active=true, write scope | Write allowed subject to ACL |
| M32 | Positive | HTTP 200 active=true, combined scopes | Correct exact authorities |
| M33 | Positive | Valid token, resource owner authorized | Correct business data |
| M34 | Positive | Valid token, owner ACL denies | 403/404, no leakage |
| M35 | Positive | Valid token, multi-audience approved | Exact audience policy |
| M36 | Negative | HTTP 200 active=false | 401, no Authentication |
| M37 | Negative | Unknown token active=false | No reason leak |
| M38 | Negative | Revoked token active=false | 401 |
| M39 | Negative | `{"active":"true"}` String | No principal |
| M40 | Negative | `{"active":"false"}` String | Schema error, not valid negative |
| M41 | Negative | `{"active":null}` | No principal |
| M42 | Negative | `{}` response | No principal |
| M43 | Negative | HTML with HTTP 200 | Malformed response |
| M44 | Negative | Invalid JSON body | Safe protocol failure |
| M45 | Negative | JSON duplicate active keys | Strict/contract-safe parsing |
| M46 | Negative | Deeply nested/oversize JSON | Bounded parser resources |
| M47 | Negative | active=true with missing required aud | Reject |
| M48 | Negative | active=true aud=Payments at Orders | Reject |
| M49 | Negative | aud prefix OrdersAdmin | Exact match reject |
| M50 | Negative | aud wildcard not approved | Reject |
| M51 | Negative | aud Number/Object | Reject wrong schema |
| M52 | Negative | aud Array mixed Strings and Numbers | Reject |
| M53 | Negative | Unknown issuer | Reject |
| M54 | Negative | Issuer prefix `auth.example.com.evil` | Reject |
| M55 | Negative | Issuer staging token at prod | Reject |
| M56 | Negative | `exp==now` | Reject expired |
| M57 | Negative | `exp<now` | Reject expired |
| M58 | Negative | `exp` missing when required | Reject |
| M59 | Negative | `exp` as String `"tomorrow"` | Reject schema |
| M60 | Negative | `exp` milliseconds mistaken as seconds | No unlimited lifetime |
| M61 | Negative | `nbf>now` | Reject not-yet-active |
| M62 | Negative | scope only orders.read, POST requires write | 403 |
| M63 | Negative | scope orders.readonly, GET requires read | Exact match reject |
| M64 | Negative | scope payments.read, Orders GET | 403 |
| M65 | Negative | scope array but String contract | Strict conversion/reject |
| M66 | Negative | active=false with scope=orders.write | 401, not 403 |
| M67 | Negative | role tenant B used at tenant A | Deny ACL |
| M68 | Negative | request A token target B order | No B data |
| M69 | Negative | sender-bound token missing DPoP proof | Deny |
| M70 | Negative | mTLS-bound token wrong certificate | Deny |
| M71 | AS errors | AS 400 invalid_request | Fail closed, integration error |
| M72 | AS errors | AS 401 invalid_client | Fail closed; not user-token invalid |
| M73 | AS errors | AS 403 caller forbidden | Fail closed; not insufficient user scope |
| M74 | AS errors | AS 404 wrong path | Fail closed, alert |
| M75 | AS errors | AS 429 Retry-After 2 | Bounded retry/load shedding |
| M76 | AS errors | AS 429 malformed Retry-After | Cap/ignore safely |
| M77 | AS errors | AS 500 | Fail closed |
| M78 | AS errors | AS 502 | Fail closed |
| M79 | AS errors | AS 503 | Fail closed |
| M80 | AS errors | AS 504 | Fail closed |
| M81 | AS errors | AS HTTP 302 to unknown origin | No credential forwarding |
| M82 | AS errors | DNS error | No principal |
| M83 | AS errors | Connect timeout | No principal |
| M84 | AS errors | Read timeout | No principal |
| M85 | AS errors | Connection reset | No principal |
| M86 | AS errors | Truncated response | No partial JSON allow |
| M87 | AS errors | TLS hostname mismatch | No trust-all workaround |
| M88 | AS errors | TLS unknown CA | Reject |
| M89 | AS errors | Fault response after deadline | No late business side effect |
| M90 | AS errors | AS 401 mapped to downstream invalid_token | **Test must fail** |
| M91 | Cache | First valid request cache MISS | AS POST observed |
| M92 | Cache | Repeated request within TTL | AS POST count follows policy |
| M93 | Cache | New unknown token during AS outage | No principal |
| M94 | Cache | Cache HIT wrong audience partition | Reject |
| M95 | Cache | Cache HIT wrong caller/issuer context | Reject |
| M96 | Cache | Entry exceeds token exp | No stale allowed |
| M97 | Cache | Sliding TTL extends authn indefinitely | Test fails |
| M98 | Cache | 401 AS caller error cached as inactive | Test fails |
| M99 | Cache | AS 503 cached as positive | Test fails |
| M100 | Cache | AS inactive after active (no cache) | Subsequent 401 |
| M101 | Cache | Revoke before TTL expires | Measured propagation SLO |
| M102 | Cache | Old active returns after revoke event | No stale resurrection |
| M103 | Cache | AS caller secret rotates while hits warm | Health check detects misses failure |
| M104 | Load | 1,000 same token concurrent MISS | Single-flight/bounded calls |
| M105 | Load | 1,000 distinct unknown tokens | AS quota/rate bounded |
| M106 | Load | Cold-start many RS pods | No uncontrolled stampede |
| M107 | Load | Circuit breaker OPEN on cache MISS | Fail closed |
| M108 | Load | Retry on AS 401 with same secret | No futile retry storm |
| M109 | Load | 503 then 200 active within budget | Accept only verified response |
| M110 | Load | 503 then 200 inactive within budget | Reject after negative |
| M111 | Multi-RS | Orders token at Payments | Wrong audience reject |
| M112 | Multi-RS | Orders caller asks Payments token | AS caller policy |
| M113 | Multi-RS | Shared Redis caches Orders principal | No Payments reuse |
| M114 | Tenant | A token reads B object | Deny data |
| M115 | Tenant | A/B same local order ID | Correct partition |
| M116 | Tenant | Same subject across issuers | Identity namespace separation |
| M117 | Side effect | Inactive token POST | No order/payment |
| M118 | Side effect | AS timeout during POST | No queue/event |
| M119 | Side effect | Missing scope POST | No mutation |
| M120 | Side effect | Wrong audience POST | No mutation |
| M121 | CI | Positive valid GET in same suite | Detect blanket deny |
| M122 | CI | Verify exact AS caller/path/form and call count | Detect bypass |
| M123 | CI | Parallel resetAll collision | Isolated tests |
| M124 | CI | Spring context stale mock URI | Detect/recreate |
| M125 | CI | AS real/staging contract differs from mock | Contract test catches drift |
| M126 | Privacy | Error body includes AS secret/raw token | Redaction test fails |
| M127 | Privacy | A user learns B token metadata via mock response | AS caller privacy contract |
| M128 | Privacy | Test fixtures store production token | CI security gate rejects |

### 23.1. Bộ tối thiểu trên mỗi pull request

Ít nhất:
 
1. Positive active read token → authorized GET thành công.
2. Inactive token → 401, controller không chạy.
3. Active token thiếu write scope → 403, không có mutation.
4. Wrong audience/issuer → token-level reject (nếu explicit policy).
5. AS caller credential sai → fail closed, external dependency error theo contract.
6. AS 503/timeout → không tạo Authentication.
7. Verify WireMock nhận **đúng POST form + Basic caller**.
8. Reset/cache isolation và no production AS egress.
9. Không có side effect hoặc log secret ở các negative cases.

Nightly/performance tier có thể chạy full concurrency/revocation/AS recovery/chaos cases.

### 23.2. Positive controls chống pass giả

~~~text
AS healthy + valid token + permitted action  -> succeeds
AS healthy + invalid token                   -> authentication fails
AS healthy + valid token + forbidden action  -> authorization fails
AS unavailable + cache MISS                  -> no Authentication
~~~

Nếu mọi trường hợp trả 403 vì controller thiếu dữ liệu, CSRF config hoặc AS mock chưa start, test suite **không chứng minh authorization correctness**.

### 23.3. Test tier phân chia

- **Unit:** Principal/authority converter, audience/issuer/time validator, cache TTL formula.
- **HTTP mock integration:** RS Bearer filter + real introspector HTTP client + WireMock + MockMvc.
- **AS contract:** Test realm/registered RS caller and real AS token-state semantics.
- **Business integration:** DB/ACL/queue/output side effects.
- **Load/chaos:** 429/5xx/timeout, cold caches, AS replicas and revocation races.
- **Security regression:** Credential leakage, wrong audience, cross-tenant access and sender proof.
 
Đừng mô phỏng AS outage trên production để chạy test này nếu chưa có cơ chế phê duyệt; mock HTTP và test AS staging đáp ứng phần lớn nhu cầu.

## 24. Troubleshooting, observability và CI diagnostics

Mock AS test có thể báo failed vì lỗi authentication thật, nhưng cũng có thể failed vì test infrastructure. Cần phân loại trước khi sửa code bảo mật.

### 24.1. API trả 401 khi mock AS active=true

Điều tra theo thứ tự:

1. Test HTTP request có `Authorization: Bearer <synthetic>` đúng cách?
2. Request path có match `SecurityFilterChain` chứa OAuth2 Resource Server?
3. WireMock request journal có POST tới `/oauth2/introspect` không?
4. Basic caller ID/secret có match stub?
5. JSON có `active` Boolean `true` và `Content-Type: application/json`?
6. Application custom introspector có reject `iss/aud/exp/nbf` không?
7. Token đã expired do fixture hardcode năm cũ hay test clock khác?
8. Custom authority mapper có throw exception trên unexpected claim type?
9. AS mock trả 404 do stub body `contains` sai hoặc chưa reset đúng?
10. Spring Boot property override có bị custom bean bypass không?

**Không sửa bằng cách xóa audience validator hoặc đặt `permitAll()`**. Khi WireMock nhận zero POSTs, kiểm cache hit/principal injection/filter bypass trước khi đổ lỗi AS.

### 24.2. API trả 403 khi mong đợi 200

Phân biệt:

- Token active nhưng thiếu `SCOPE_orders.read`.
- `scope` bị format sai (array thay String) nên authorities trống.
- Business owner/tenant ACL deny.
- `@PreAuthorize` trên service được gọi qua proxy, còn test fixture thiếu role.
- CSRF filter chặn POST trước khi authority rule chạy.
- HTTP method/path match rule khác mong đợi.
- Mock principal name/subject không khớp seed data.

**Positive control** với token đủ scope và data có quyền giúp nhận ra một 403 không liên quan tenant/security rule đang test.

### 24.3. API trả 200 nhưng WireMock không có request

Đây là **dấu hiệu phải điều tra**, không tự coi success:
 
~~~text
AS.verify(0, postRequestedFor(urlEqualTo("/oauth2/introspect")))
API returned 200
~~~

Các khả năng:

1. Positive cache HIT từ request/test trước, đúng theo policy.
2. `@WithMockUser` hoặc test `opaqueToken()` bypass remote introspection.
3. Test `@MockBean OpaqueTokenIntrospector` trả principal fake.
4. URL route có `permitAll` hoặc `SecurityFilterChain` khác match.
5. Một custom filter đặt SecurityContext trước Bearer filter.
6. Request vào unprotected actuator/health endpoint.
7. Custom AS client trỏ mock server khác hoặc bắt kết quả từ shared state.

Tắt/reset cache có chủ đích, dùng fresh token ID và request journal, kiểm context wiring. Với caching enabled, test cố ý phân biệt miss và hit.

### 24.4. WireMock trả 404 unmatched request

Cần xem **sanitized** method/path/content type và decoded form keys:
 
~~~text
Expected: POST /oauth2/introspect
Actual:   POST /introspect

Expected: token=<value>
Actual:   access_token=<value>

Expected: Basic orders-rs
Actual:   Basic shop-web
~~~

Không dump raw Authorization, token, entire request body ra console để debug. Các mismatch là thứ test cần bắt; không sửa bằng catch-all `active:true`.

### 24.5. Status 503 vs 401 khi AS lỗi

Một custom error mapper có thể muốn 503 cho upstream caller 401 hoặc timeout, nhưng Spring Security mặc định có thể xuất hiện 401 nếu exception đã bị gộp ở authentication layer.

Kiểm:
 
- HTTP client có giữ upstream status/failure reason không?
- `OpaqueTokenIntrospector` có ném `BadOpaqueTokenException` cho mọi exception?
- `AuthenticationEntryPoint`/failure handler có nhận đúng typed cause không?
- Security filter có bắt exception trước controller không?
- Test có custom ⁠`@ControllerAdvice` nhưng lỗi bị chặn tại filter chain nên không đi vào controller advice?
- Có 503 mapper riêng cho upstream dependency đã được integration test chưa?

**Không tự suy rằng `@ControllerAdvice` sẽ xử lý mọi authentication exception trong filter.** Cần test request thực.

### 24.6. Flaky test do time và cache

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Test đôi lúc 401 dù active=true | Exp gần now hoặc clock mismatch | Dynamic future exp/fixed Clock |
| Test mong 2 AS calls nhưng thấy 1 | Positive cache HIT | Explicit cache policy/clear |
| Mock nhận token từ test khác | Shared mappings/journal | Isolated WireMock lifecycle |
| Test class B gọi port của A | Spring context cache old URI | Separate contexts/lifetime |
| AS timeout test không timeout | HTTP client chưa bind timeout | Configure actual client/test deadline |
| Failure chỉ khi CI chạy parallel | resetAll race, shared DB/cache | Isolate/serialize |
| Revoke test không reject ngay | Cache TTL/revocation SLO | Align expectations with contract |
| HTTP 403 từ CSRF | Browser-cookie policy | Proper CSRF positive/negative setup |
| HTTP 404 từ controller seed missing | Business fixture thiếu | Seed owned resource/positive control |

### 24.7. Structured security logs

Một structured event nội bộ có thể chứa:
 
~~~json
{
  "event": "oauth.introspection_attempt",
  "resource_server": "orders-api",
  "as_id": "commerce-as",
  "result": "UNAVAILABLE",
  "failure_reason": "AS_CALLER_AUTH_FAILED",
  "upstream_status": 401,
  "request_id": "req-test-83"
}
~~~

Không log raw token, Basic header, secret, DPoP proof, full introspection response, user email/tenant IDs khi không cần. Test-only synthetic values cũng nên được redacted để production logger không hình thành thói quen nguy hiểm.

### 24.8. Metrics gợi ý

| Metric | Điều cần quan sát |
| --- | --- |
| `introspection_calls_total{rs,as,result}` | AS result distribution |
| `introspection_upstream_http_total{rs,status}` | 401/403/429/5xx theo RS |
| `introspection_latency_seconds{rs,as}` | p95/p99 |
| `introspection_cache_hit_total{rs}` | Cache hoạt động đúng? |
| `introspection_cache_expired_total{rs}` | Stale decisions bị loại? |
| `introspection_schema_error_total{rs}` | Protocol drift |
| `introspection_caller_auth_failed_total{rs}` | RS credential rotation |
| `introspection_retries_total{rs,reason}` | Retry storm |
| `introspection_circuit_open_total{rs}` | Breaker availability |
| `opaque_token_invalid_total{rs}` | Negative token decisions |
| `oauth_scope_denied_total{rs,scope_class}` | Authorization denials |
| `revocation_visibility_lag_seconds{rs}` | AS/cache propagation SLO |

Đây là **tên metrics minh họa**, không phải tất cả Spring tự phát. Labels nên theo service/category, không có token ID, user ID, email hoặc tenant ID từng request (PII/cardinality).

### 24.9. CI runbook khi test fail

~~~text
1. Reproduce with only failing test class, same test profile.
2. Verify mock server started on dynamic port before context init.
3. Verify Spring introspection-uri property actually points to mock.
4. Inspect sanitized WireMock unmatched-request summary.
5. Check expected Basic caller ID and form token parameter.
6. Distinguish 401 token, 403 scope/ACL, upstream 401/5xx.
7. Check Spring context reuse, cache state, fake clock and fixtures.
8. Confirm controller/DB/event side effects were not executed.
9. Fix the contract/implementation, never weaken security to pass.
10. Add regression case and rerun positives and negatives.
~~~

Nếu lỗi là thật sự AS staging unavailable, không để integration tests tự fallback tới production AS. Với mock suite, lỗi localhost/port/client config phải được xử lý bằng cấu hình test độc lập.

### 24.10. Reviewer nên hỏi gì?

Một PR thêm `Mock introspection server` nên trả lời:

- Test có đi qua BearerTokenAuthenticationFilter thật không?
- URL AS và RS caller credentials đến từ test-only source nào?
- Mock có phân biệt `active:false` với upstream HTTP 401 không?
- Có test thiếu scope và wrong audience không?
- Có verify request journal, đúng form/token/Basic không?
- Có positive controls để tránh blanket deny không?
- Test có ổn định khi chạy song song/CI context caching không?
- Có business no-side-effects assertions không?
- Có regression test AS failure timeout/429/503 không?
- Có AS contract test trên staging cho các claims vendor-specific không?

Một review thiếu các câu hỏi này dễ tạo “mock trả active=true” rất đẹp nhưng không bảo vệ được API production.

## 25. Checklist triển khai mock introspection server an toàn

### 25.1. Phạm vi và tools

1. **Mục tiêu rõ:** Test đúng HTTP introspection boundary, không chỉ mock principal?
2. **Framework đúng:** Servlet `MockMvc` hay WebFlux `WebTestClient` phù hợp application?
3. **WireMock version:** Dùng release được duyệt, API imports/build tương thích?
4. **Dependencies:** `spring-security-test` và mock server ở test scope, không vào production artifact?
5. **Dynamic port:** Không hardcode port dễ va chạm CI?
6. **Test-only URL:** Spring context trỏ localhost mock, không production AS?
7. **Test-only secrets:** Client credentials tổng hợp, không copy prod secret?
8. **Mock lifecycle:** Start trước Spring property consumption, stop đúng lúc?
9. **Reset:** Clear mappings/request journal trước independent tests?
10. **Parallel isolation:** Không để test A reset mock của B?
11. **Context caching:** Mock URI không bị old Spring ApplicationContext giữ sai?
12. **Cache isolation:** RS cache/principal từ test trước không ảnh hưởng test sau?

### 25.2. AS request protocol

13. **POST:** RS gửi đúng HTTP POST tới introspection URI?
14. **Path:** URL đúng `/oauth2/introspect` hoặc endpoint đăng ký?
15. **Form:** Content-Type `application/x-www-form-urlencoded`?
16. **Token field:** Parameter `token` tồn tại, decoded value exact?
17. **Optional hint:** `token_type_hint` test theo AS contract, không bắt buộc nếu AS bỏ qua?
18. **Caller authentication:** Test Basic hoặc phương thức production AS hỗ trợ?
19. **Caller ID:** Không dùng nhầm `client_id` của user token làm RS caller ID?
20. **Secret checking:** Mock không trả active nếu Basic credential sai?
21. **No token in URL:** Token không được đặt query string/fragment hoặc request logs?
22. **No permissive catch-all:** Unmatched mock request không tự active?
23. **Verification:** Test kiểm WireMock journal đúng form/credentials/call count?
24. **Sensitive logs:** Không dump raw form token/Basic header vào CI logs?

### 25.3. AS response và claims

25. **Boolean:** `active` chỉ nhận JSON Boolean theo contract?
26. **Negative:** `active:false` HTTP 200 tạo authentication failure?
27. **Unknown:** Unknown/revoked token không bị phơi lý do riêng tư?
28. **Malformed:** `active:"true"`/null/missing không cấp principal?
29. **Status:** AS HTTP 401/403/429/5xx không bị coi `active:false` hoặc `true`?
30. **Content type:** JSON response được parse đúng, HTML error bị từ chối?
31. **Scope:** Scope String space-delimited map chính xác `SCOPE_*`?
32. **No scope privilege escalation:** `orders.readonly` không match `orders.read`?
33. **Issuer:** RS kiểm trusted `iss` khi contract yêu cầu?
34. **Audience:** RS kiểm `aud` exact expected API, không substring/wildcard tự chế?
35. **Expiration:** `exp` NumericDate/Instant normalization đúng?
36. **Not-before:** `nbf` tương lai bị từ chối khi contract yêu cầu?
37. **Clock:** Positive fixtures có exp future và deterministic test clock?
38. **Role/tenant:** Custom attributes được validate trước khi map permissions?
39. **Sender binding:** `cnf` không bị bỏ qua khi token DPoP/mTLS-bound?
40. **Principal:** `sub`, `client_id` và RS caller identity không bị nhầm?

### 25.4. Spring Security HTTP integration

41. **Real filter chain:** `@SpringBootTest`/`MockMvc` thực sự chạy `BearerTokenAuthenticationFilter`?
42. **No @WithMockUser confusion:** Integration tests không dùng mock principal thay remote AS?
43. **Custom bean:** Application custom `OpaqueTokenIntrospector` vẫn được wire thật?
44. **Properties:** `@DynamicPropertySource` thật sự ảnh hưởng HTTP client của introspector?
45. **SecurityMatcher:** Protected route match đúng chain?
46. **AuthorizationFilter:** Scope read/write kiểm theo HTTP method?
47. **Method Security:** `@EnableMethodSecurity` và `@PreAuthorize` hoạt động qua Spring proxy?
48. **Business ACL:** Token active/scope đúng nhưng owner/tenant sai vẫn deny?
49. **CSRF:** POST test không bị unrelated CSRF 403 che thiếu scope?
50. **Fallback:** Other routes không vô tình permitAll do chain order?
51. **Response 401:** Inactive/missing token phát Bearer challenge phù hợp?
52. **Response 403:** Authenticated token thiếu scope/action được từ chối?
53. **Dependency error:** AS caller 401/timeout map theo custom external contract?
54. **No side effects:** Denied/unknown authn không tạo DB/event/payment/export?

### 25.5. Cache, revocation và fault tolerance

55. **Positive cache:** Chỉ cache principal sau AS verification và local policy?
56. **Cache context:** Key gắn trusted issuer, RS caller, audience, policy version?
57. **Cache fingerprint:** Không dùng raw Bearer string làm key/log?
58. **Hard TTL:** Không vượt `exp` và risk-based max TTL?
59. **No sliding expiry:** Cache hit không kéo dài principal vô hạn?
60. **Cache miss:** AS outage + token chưa verified phải fail closed?
61. **Negative cache:** AS 401/429/5xx/timeout không cache thành inactive?
62. **Revocation:** Scenario active→inactive có cache policy và SLO rõ?
63. **Stale race:** In-flight old active không resurrect revoked state?
64. **Retry budget:** 429/5xx retries bounded theo request deadline?
65. **No futile retries:** AS 401 wrong Basic không retry hàng chục lần?
66. **Single-flight:** N requests cùng token không tạo AS storm?
67. **Circuit breaker:** OPEN không cấp quyền cho cache miss?
68. **TLS tests:** Production truststore/hostname verification không bị disable vì mock?
69. **Fault injection:** Delay, reset, malformed, 429 và 503 được thử?
70. **Freshness:** Sensitive write/refund/export có policy fresh/no-cache khi cần?

### 25.6. Vận hành và QA gates

71. **AS contract:** Có integration test trên AS staging/test tenant ngoài HTTP mock?
72. **Mock ≠ production proof:** Tài liệu ghi rõ giới hạn fixtures vendor-specific?
73. **Positive controls:** Valid token + authorized API path thật sự thành công?
74. **Negative controls:** Invalid token/insufficient scope/wrong audience bị từ chối?
75. **HTTP request journal:** Có assertion đúng number of AS calls theo cache policy?
76. **Fixtures:** Token IDs và credentials tổng hợp, không dùng production data?
77. **Isolation:** Test parallel, context cache và application cache không làm flaky?
78. **PII:** Logs, traces, API errors không lộ credentials/token/claims?
79. **Business effects:** Denied POST không commit DB row hoặc phát queue event?
80. **Error classification:** Phân biệt active:false và AS unavailable/caller-auth failure?
81. **Upgrade regression:** Spring Security/Boot/WireMock/AS release đổi parser behavior có tests?
82. **Observability:** AS 401/403/429/5xx và p95/p99 đo theo RS caller?
83. **Runbook:** CI test failure có cách điều tra URI, credentials, stubs, cache, AS status?
84. **Ownership:** Biết ai chịu trách nhiệm HTTP mock, AS contract, Spring config và Security policy?
85. **Review gate:** Một PR bỏ audience validator/cache bound/security filter phải làm tests fail?

### 25.7. Đánh giá độ phủ

| Cấp độ | Bằng chứng |
| --- | --- |
| Chưa đủ | Chỉ `@WithMockUser` hoặc AS catch-all `active:true` |
| Cơ bản | Mock HTTP AS có positive/inactive cases, verify POST form |
| Khá | Có Basic caller auth, scope read/write, audience/issuer/exp |
| Tốt | Có lỗi 401/429/5xx/timeout, no-side-effects và correct HTTP mapping |
| Mạnh | Có cache/revocation/concurrency, AS staging contract tests |
| Vận hành được | Có CI isolation, observability, runbook và security regression gates |

Bảng là gợi ý mức coverage học tập, không phải một chuẩn chứng nhận bảo mật.

### 25.8. Các sai lầm phải tránh

- Gắn `permitAll()` khi WireMock chưa start để tests “đỡ fail”.
- Trả `active:true` với mọi token mà không match form/RS caller.
- Dùng `@WithMockUser` rồi khẳng định đã test introspection HTTP.
- Coi AS HTTP 401 (RS Basic sai) là user token revoked.
- Hardcode `exp` ở quá khứ khiến tests flaky.
- Tắt TLS certificate verification vì local mock không có cert.
- Dùng cache stale principal sau hard TTL vì AS unavailable.
- Không kiểm audience khi có nhiều APIs dùng chung AS.
- Không verify controller/DB side effects sau 401/403.
- Chia sẻ WireMockServer static nhưng tests chạy parallel và resetAll lẫn nhau.

**Một mock server chỉ có giá trị nếu test thất bại khi integration bị cấu hình sai hoặc khi một security check bị bỏ đi.** Nếu mock luôn trả active và mọi endpoint vẫn 200 dù thay caller/token/audience, test đang che bug thay vì tìm bug.

## 26. Kết luận: mock AS để kiểm chứng ranh giới bảo mật, không phải né xác thực

Khi dùng opaque access token, Resource Server cần **bằng chứng từ Authorization Server** trước khi xác thực caller. HTTP mock introspection server cho phép kiểm thử trọn đường đi này **một cách có kiểm soát, nhanh và lặp lại được**.

Những điều quan trọng nhất:

1. **Mock ở network boundary:** Thay AS HTTP endpoint, không thay `BearerTokenAuthenticationFilter` hoặc bỏ `SecurityFilterChain`.
2. **Gửi token thật trong nghĩa giao thức, nhưng chỉ synthetic value:** API nhận `Authorization: Bearer ot_test`; RS phải gửi `POST /introspect` với form token và RS caller credentials.
3. **Verify backchannel:** Không chỉ assert API HTTP 200; kiểm mock server đã nhận đúng URI, method, form, Basic/mTLS policy và số lần gọi.
4. **Chỉ `active:true` không đủ:** Issuer, audience, exp/nbf, scope, tenant ACL và DPoP/mTLS proof phải được kiểm theo contract.
5. **Phân biệt 401 và 403:** Inactive/wrong-token → authentication failure; valid token thiếu action → authorization failure.
6. **AS unavailable là tình huống thứ ba:** Upstream caller 401, AS 429/5xx/timeout/TLS không là `active:false` và không thể tạo Authentication khi thiếu positive cache hợp lệ.
7. **Caching được test riêng:** Positive entry chỉ trong hard TTL và đúng resource/caller context, không lấp cache bằng thông tin từ token khác hoặc quyết định stale.
8. **Đừng tin test chỉ có negatives:** Có positive controls GET/POST thật sự thành công để phát hiện test pass giả do mọi request bị chặn.
9. **Test environment phải ổn định:** Dynamic port, Spring context lifecycle, WireMock reset, parallel isolation và test Clock.
10. **Mock không thay AS contract tests:** Staging/test AS vẫn cần xác minh caller registration, claim types, token issuance/revoke và vendor-specific behavior.

### 26.1. Bài lab tự kiểm tra

Bắt đầu với hai endpoints giả lập:
 
~~~text
GET  /api/orders/101   requires SCOPE_orders.read
POST /api/orders       requires SCOPE_orders.write
~~~

Triển khai mock AS WireMock có ba token fixtures:

~~~text
ot_read:
  active=true
  aud=Orders
  scope=orders.read
  exp=now+300s

ot_write:
  active=true
  aud=Orders
  scope=orders.write
  exp=now+300s

ot_revoked:
  active=false
~~~

**Yêu cầu lab:**

- Với `ot_read`, GET thành công, POST bị 403.
- Với `ot_write`, POST thành công nếu ACL cho phép.
- Với `ot_revoked`, GET bị 401.
- Khi AS mock trả HTTP 401 cho RS caller, request không được vào controller; external dependency error classification phải tách khỏi invalid user token theo contract.
- Khi AS mock trả 503 hoặc timeout, cache miss fail closed.
- Với token aud=Payments, Orders từ chối dù `active:true`.
- Với POST bị từ chối, assert database và event queue **không đổi**.
- Mỗi test verify đúng HTTP form/RS Basic caller trên WireMock; không đưa credentials vào logs.
- Suite vẫn chạy ổn định khi chạy lại nhiều lần và khi CI chạy parallel theo isolation strategy.

### 26.2. Sơ đồ acceptance cuối

~~~text
Client sends synthetic Bearer token to real RS HTTP test path
   -> BearerTokenAuthenticationFilter extracts token
   -> OpaqueTokenIntrospector calls localhost HTTP mock AS
   -> Mock validates RS caller + form token contract
   -> Mock returns active true / false / AS fault
   -> RS verifies issuer, audience, time and policy metadata
   -> RS creates principal ONLY for verified active token
   -> Scope, tenant ACL, sender proof checked per action
   -> Authorized action succeeds OR protected action is denied
   -> Test verifies HTTP status + AS calls + no forbidden side effects
~~~

**Câu hỏi quyết định:** *Nếu thay mock response thành `active:false`, caller secret sai, sai audience hoặc AS timeout, test của tôi có thực sự phát hiện được việc API vô tình vẫn cấp quyền không?* Nếu câu trả lời là “có” và các positive controls vẫn chạy, mock introspection server đang đem lại giá trị bảo mật thực sự.

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): POST form `token`, caller authentication, `active`, response metadata và caching/privacy.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/client roles, scope và access token lifecycle.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, `invalid_token` và `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation và propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience binding.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream token exchange grant.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens và client authentication.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): key binding, proof validation, replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices, token leakage/resource restriction.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection configuration, principal authorities và custom introspector.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface/contract.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): MockMvc and Spring Security testing.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`.
- [Spring Security — WebFlux Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive introspection pipeline.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, MockMvc/WebTestClient integration.
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html): external endpoint properties in integration tests.
- [WireMock — Official Documentation](https://wiremock.org/docs/): dynamic port, stub matching, verification, scenarios và faults.
- [OkHttp MockWebServer](https://square.github.io/okhttp/features/mockwebserver/): HTTP response queue/RecordedRequest and testing patterns.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): Authentication không thay object/tenant authorization.

