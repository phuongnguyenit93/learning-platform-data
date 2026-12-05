# MockMvc với Bearer token: kiểm thử Spring Security Resource Server dùng OAuth 2.0 opaque access token

## 1. Bài toán: test xanh nhưng API vẫn chấp nhận token không hợp lệ

Một Spring Boot Resource Server (RS) cung cấp:

```http
GET /api/documents/42 HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_ACCESS_TOKEN
```

API dùng Spring Security để xác minh **opaque access token** thông qua **Authorization Server (AS)** introspection (RFC 7662), chuyển những scope được AS cấp thành Spring Security authorities, rồi kiểm quyền trên endpoint và từng đối tượng dữ liệu. Một unit test chỉ gọi trực tiếp controller:

```java
DocumentDto result = controller.readDocument("42");
assertNotNull(result);
```

không chứng minh điều gì về `Authorization`, `BearerTokenAuthenticationFilter`, `OpaqueTokenIntrospector`, HTTP 401/403, audience/scope hay khả năng từ chối token đã bị thu hồi.

Một test thứ hai dùng:

```java
mockMvc.perform(get("/api/documents/42")
        .with(opaqueToken()))
    .andExpect(status().isOk());
```

đã tiến bộ vì đi qua MockMvc và có security context, nhưng **`opaqueToken()` là test post-processor tạo authentication giả**, **không phải bằng chứng rằng RS thật đã gọi AS introspection**. Nếu thực tế cấu hình sai `introspection-uri`, credential RS lỗi hoặc code bỏ kiểm `active=false`, test dùng `opaqueToken()` vẫn có thể xanh.

**Hai loại test bổ trợ nhau:**

1. **Mock authentication/authorization tests:** dùng Spring Security Test `opaqueToken()` để mô phỏng verified principal, kiểm scopes, tenants, authorities, controllers, method security, object ACL.
2. **Bearer pipeline/integration tests:** gửi **raw synthetic `Authorization: Bearer T`** với full Spring Security filter chain và introspector giả/có HTTP mock để kiểm token parsing, introspection integration, `active=false`, `401 invalid_token`, `403 insufficient_scope`, caching, timeout và revocation.

Bài học thuộc chương **Testing Spring Security**, đề mục **MockMvc với bearer token**, module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Phạm vi: cơ chế opaque access token OAuth 2.0, phân biệt JWT, cách Resource Server xác minh hiệu lực bằng introspection và quản lý scope, audience, expiration, revocation, caching, khả năng chịu lỗi.

> **Thông điệp chính:** Test `with(opaqueToken())` chứng minh **đường authorization khi đã có principal được giả lập**; test raw `Authorization: Bearer` với introspector/AS mock mới chứng minh **đường authentication Bearer**. Không được dùng một loại để thay loại kia.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích MockMvc mô phỏng Servlet request/response như thế nào và đâu là giới hạn của nó.
2. Phân biệt `spring-security-test` `opaqueToken()`, `jwt()`, `user()` và raw Bearer header.
3. Thiết lập `@SpringBootTest` + `@AutoConfigureMockMvc` có security filters.
4. Thiết lập `@WebMvcTest` controller slice kèm security configuration cần thiết.
5. Dùng `SecurityMockMvcRequestPostProcessors.opaqueToken()` để mô phỏng scope authorities và introspection attributes.
6. Dùng `@MockitoBean` hoặc `@MockBean` đúng dòng phiên bản để mock `OpaqueTokenIntrospector`.
7. Gửi raw Bearer token qua `BearerTokenAuthenticationFilter` và assert introspector được gọi.
8. Xác minh AS `active=true`/`active=false` theo RFC 7662 và Bearer errors theo RFC 6750.
9. Assert status, `WWW-Authenticate`, response JSON, principal, AS call count và **không có side effects** khi bị deny.
10. Kiểm scope/audience/issuer/tenant/object permission độc lập.
11. Kiểm `@PreAuthorize` với `@EnableMethodSecurity` và tránh proxy/self-invocation bypass.
12. Mô phỏng expiration, revocation, cache TTL, stale-write race, AS timeout và 429/5xx.
13. Không dùng `MockMvc` hay `opaqueToken()` để tuyên bố đã kiểm TLS, CORS proxy, HTTP wire format ngoài phạm vi test.
14. Sử dụng test fixtures tổng quát, không lộ raw production token/Client secret.
15. Xây ma trận regression tests và chiến lược CI kiểm correctness lẫn security.

**Phạm vi kỹ thuật:** Java 17+, Spring Boot 3.x và Spring Security 6.x, Servlet/MVC. Test code cần chỉnh theo exact dependency version, đặc biệt `@MockitoBean` (Spring Framework 6.2+, thường trong Spring Boot 3.4+) so với `@MockBean` (Spring Boot dòng cũ). Spring WebFlux sử dụng `WebTestClient` và reactive security test processors, **không** dùng y nguyên MockMvc.

## 3. Bốn thành phần quan trọng của một request thật

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant A as Authorization / Controller

    C->>F: GET /api/documents/42, Authorization Bearer T
    F->>F: Resolve Bearer credential
    F->>P: Authenticate bearer token
    P->>I: introspect(T)
    I->>AS: HTTPS POST /introspect, token=T
    AS-->>I: active=true, scope, aud, exp, metadata
    I-->>P: Verified OAuth2AuthenticatedPrincipal
    P-->>F: Authenticated principal and authorities
    F->>A: Scope/tenant/object authorization checks
    A-->>C: 200 or 403/404 if policy denied
```

Luồng tối giản này dành cho opaque bearer Resource Server. Trong triển khai thực, có thêm `FilterChainProxy`, resolver, authentication manager, security context, CSRF/CORS, exception handlers, tracing, cache và nhiều filter khác.

### 3.1. MockMvc có chạy cả Spring Security filter chain không?

**Có nếu được tích hợp đúng.** Trong Spring Boot, `@AutoConfigureMockMvc` thường đăng ký filter chain, trừ khi đã cấu hình `addFilters=false` hoặc tự tạo `standaloneSetup` thiếu Spring Security. Với manual MockMvc, thường cần `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity()).build()`.

### 3.2. `opaqueToken()` thay phần nào?

Test post-processor tạo một authenticated principal và SecurityContext cho request. Nó **không tự thực hiện** HTTPS introspection call, không kiểm AS Client credentials, không thử token store/AS revocation, và không kiểm `BearerTokenResolver` lấy raw token header.

### 3.3. Raw Bearer header thay phần nào?

Gửi request `.header(HttpHeaders.AUTHORIZATION, "Bearer " + T)` làm filter đọc credential như một HTTP request. Nếu test context dùng mock `OpaqueTokenIntrospector`, nó kiểm **filter/provider→introspector contract** nhưng vẫn **không** kiểm wire-level AS HTTP request/TLS. Nếu test dùng HTTP fake AS server, mới kiểm cả client transport và JSON parsing.

### 3.4. Nhiều mức độ kiểm thử không đồng nghĩa test càng nhiều càng tốt

Chọn test theo rủi ro và chi phí: nhiều fast authorization tests với `opaqueToken()`, một tập raw-header integration tests bắt buộc, cùng một số E2E tests có AS test instance/revocation/caching.

## 4. Ma trận test levels: điều gì được và không được chứng minh?

| Cách test | Authorization filter/controller | Bearer header parser | Introspector được gọi | HTTP tới AS | Revoke/expiry thực |
|---|---|---|---|---|---|
| Gọi trực tiếp controller method | Không mặc định | Không | Không | Không | Không |
| MockMvc + `with(opaqueToken())` | Có thể có, khi filter config đúng | **Không** | **Không** | **Không** | Chỉ giả lập outcomes |
| MockMvc raw header + mocked `OpaqueTokenIntrospector` | Có | **Có** | **Có** | **Không** | Qua mock scenarios |
| MockMvc raw header + fake AS HTTP endpoint | Có | Có | Có | **Có** (local wire HTTP) | Qua AS fake state |
| E2E HTTP server + AS staging/test | Có, trên deployed stack | Có | Có | Có, có thể TLS thực | Khi AS/test harness hỗ trợ |
| Unit test cache/validator và fake clock | Theo lớp được gọi | Không mặc định | Không mặc định | Không | Kiểm TTL/races theo model |

**Không biến “200 khi mock principal” thành “Bearer validation đạt production-grade”.**

## 5. Từ OAuth scope đến Spring Security authority

Introspection response minh họa:

```json
{
  "active": true,
  "scope": "documents:read documents:write",
  "sub": "user-42",
  "client_id": "web-portal",
  "aud": "https://documents-api.example.com",
  "exp": 1893456000
}
```

Spring Security Resource Server thường map scopes từ introspection thành authorities với tiền tố `SCOPE_`:

```text
"documents:read"  -> SimpleGrantedAuthority("SCOPE_documents:read")
"documents:write" -> SimpleGrantedAuthority("SCOPE_documents:write")
```

Nhưng mapping thực có thể được tùy biến; test phải **assert đúng authority** mà implementation sử dụng. `ROLE_ADMIN` khác `SCOPE_documents:write`.

### 5.1. Không chỉ nhìn `scope` attribute trong fake principal

Một test có thể đặt `attributes.put("scope","documents:write")` nhưng authorities vẫn đang là `SCOPE_read` hoặc authorities cố định khác. Nếu authorization dùng `hasAuthority`, chỉ metadata string không đảm bảo test quyền như dự định.

### 5.2. Scope không thay object authorization

User có `SCOPE_documents:read` còn phải được phép đọc document 42: tenant, ownership và domain policies có thể deny. Test hai lớp riêng để tránh false confidence.

### 5.3. Audience là điều kiện xác thực đối với RS

Token active tại AS nhưng `aud=billing-api` không được dùng tại Documents API. `opaqueToken()` không tự kiểm audience; nếu test tự gán principal đã authenticated, test đó **không thể chứng minh validator aud chạy**.

## 6. Ví dụ API được bảo vệ để làm bài tập

Giả sử một service hỗ trợ:

| Route | Method | Scope bắt buộc | Policy bổ sung |
|---|---|---|---|
| `/api/documents/{id}` | GET | `documents:read` | Tenant + document ACL. |
| `/api/documents` | POST | `documents:write` | Membership + create policy. |
| `/api/documents/{id}` | DELETE | `documents:delete` | Owner/admin có quyền. |
| `/api/admin/keys` | POST | `admin:rotate` | Fresh verification + elevated approval. |
| `/health` | GET | Public theo kiến trúc. | Không mở protected APIs. |

### 6.1. An toàn mặc định

Route/method chưa định nghĩa → deny. Không dùng `anyRequest().authenticated()` như fallback nếu endpoint write chưa được xét scope.

### 6.2. Chính sách test phải phản ánh business invariants

GET đọc tài liệu Alpha nhưng ID thực thuộc Beta phải deny, dù path/opaque token “có vẻ đúng”. POST/DELETE bị deny không được ghi DB hoặc phát message.

## 7. Cấu hình Maven/Gradle dependencies cho MockMvc

Ví dụ Gradle Kotlin DSL (version do Spring Boot BOM quản lý):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

### 7.1. Lưu ý cho Spring Boot 3.x

- Spring Boot 3.x dùng Java 17+.
- `spring-security-test` cần tương thích phiên bản Spring Security chính.
- `spring-boot-starter-test` cung cấp JUnit Jupiter, AssertJ, Mockito và Spring Test theo BOM.
- Để test AS HTTP wire, có thể thêm WireMock hoặc OkHttp MockWebServer vào **testImplementation** theo version phù hợp; hai thư viện không tự nằm trong mọi Starter.
- Với Spring Boot 3.4+ / Spring Framework 6.2+, `@MockitoBean` được ưu tiên cho mocking bean; bản Boot cũ có thể dùng `@MockBean`. **Không đặt cả hai trên cùng field.**

### 7.2. Ví dụ imports cho `opaqueToken()`

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

Mỗi `import static` ở trên là một dòng Java hợp lệ. Những snippet trong các phần sau có thể lược bớt imports để tập trung vào kiểm thử; cần bổ sung đúng imports theo project.

## 8. Cấu hình Spring Boot Resource Server dùng opaque introspection

Ví dụ `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Spring Boot cấu hình opaque token introspection, nhưng **không mặc định thay bạn kiểm tenant/object ACL hoặc tạo introspection cache với TTL/revocation SLO**.

### 8.1. Secrets

RS Client credentials dùng để gọi AS introspection. Không commit production `client-secret`, không in cấu hình ra logs/CI/test results, không dùng production AS trong unit tests.

### 8.2. Test config và AS mock

Raw-header tests có hai phương án:

1. Thay `OpaqueTokenIntrospector` bằng Mockito bean, trả `OAuth2AuthenticatedPrincipal`/ném exception theo T.
2. Dùng fake HTTP AS và `@DynamicPropertySource`/test properties trỏ `introspection-uri` tới fake server. Phương án này kiểm **HTTP form + Client authentication + JSON parser**, nhưng mất thêm chi phí setup.

### 8.3. Issuer và audience

Opaque token không tự expose issuer/audience qua chuỗi; RS cần verified metadata/policy từ AS. `aud` có thể là string/collection theo AS contract; nếu validator yêu cầu `aud` mà AS không trả, phải reject theo policy, không giả định đúng.

## 9. SecurityFilterChain mẫu cho tests

Một `SecurityFilterChain` đơn giản:

```java
package example.docs.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ dùng khi API Bearer stateless không dựa cookie/session.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            ))
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/api/documents/**")
                    .hasAuthority("SCOPE_documents:read")
                .requestMatchers(HttpMethod.POST, "/api/documents")
                    .hasAuthority("SCOPE_documents:write")
                .requestMatchers(HttpMethod.DELETE, "/api/documents/**")
                    .hasAuthority("SCOPE_documents:delete")
                .requestMatchers(HttpMethod.POST, "/api/admin/keys")
                    .hasAuthority("SCOPE_admin:rotate")
                .requestMatchers(HttpMethod.GET, "/health").permitAll()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Chưa production-complete:** cần endpoint/object policy, AS timeout/TLS, audience/issuer/type checks, admin fresh-only, DPoP/mTLS nếu áp dụng, CSRF cho cookie auth, request matcher validation. Các tests tiếp theo tách authentication và authorization để phát hiện các lỗ hổng ấy.

### 9.1. Cấu hình filter chain thay vì chỉ test controller

Nếu test slice không import `ApiSecurityConfiguration` hoặc fake một chain khác, một test `200` có thể chỉ chứng minh một policy không giống production. Test bootstrap phải chỉ rõ chain nào được load.

### 9.2. Dùng `@EnableMethodSecurity` khi test `@PreAuthorize`

Nếu business policy nằm trong service annotations, test context phải bật method security thật và gọi qua Spring proxy, không gọi method nội bộ bằng `this` nếu proxy interception bị bypass.

## 10. Ba kiểu khởi tạo MockMvc thường gặp

### 10.1. `@SpringBootTest` + `@AutoConfigureMockMvc`

```java
@SpringBootTest
@AutoConfigureMockMvc
class DocumentApiIntegrationTest {
    @Autowired MockMvc mockMvc;
}
```

Nạp context ứng dụng; thường bao gồm Spring Security filters. Hợp raw Bearer integration tests, nhưng startup chậm hơn controller slice.

### 10.2. `@WebMvcTest` cho controller slice

```java
@WebMvcTest(DocumentController.class)
@Import(ApiSecurityConfiguration.class)
class DocumentControllerSliceTest {
    @Autowired MockMvc mockMvc;
}
```

Nạp MVC slice và security config được import; cần mock service dependencies để controller tạo được. Không tự coi tất cả production filters, introspector hoặc method security được nạp giống full context.

### 10.3. Manual `webAppContextSetup`

```java
MockMvc mockMvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

Requires appropriate `org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity` static import. Nếu dùng `standaloneSetup` không thêm security integration, `opaqueToken()` có thể tạo test context nhưng security filters không kiểm token như production.

### 10.4. Cảnh báo `addFilters=false`

`@AutoConfigureMockMvc(addFilters = false)` loại bỏ registered filters và có thể khiến controller test xanh mà Bearer security không hề thực thi. Không dùng cho bài kiểm thử authentication/authorization; nếu dùng cho pure controller test, phải ghi rõ ngoài phạm vi bảo mật.

## 11. Test đầu tiên: scope READ được phép với `opaqueToken()`

Dùng static import một dòng thật trong source Java:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

Trong test class đã có `MockMvc`:

```java
@Test
void readDocumentWithReadScopeIsAllowed() throws Exception {
    mockMvc.perform(
            get("/api/documents/42")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_documents:read")
                ))
        )
        .andExpect(status().isOk());
}
```

**Điều test này có thể chứng minh:** khi MockMvc được tích hợp full security filter chain và controller/service stub sẵn sàng trả dữ liệu, request có **mock authenticated principal** với `SCOPE_documents:read` đi qua route `GET` đúng.

**Điều test không chứng minh:** raw header được parse, token tồn tại trong AS, AS HTTP 200 `active=true`, `exp` chưa hết, `aud` khớp, refresh/revocation, caller credential hoặc external TLS.

### 11.1. Controller/service vẫn có thể trả 404

`status().isOk()` chỉ đúng nếu business layer có document 42. Trong controller slice, mock service đúng return; nếu không, test có thể 404 do dataset không tồn tại dù authentication/authorization đã pass. Phân biệt test fixture failure với security failure.

### 11.2. Không để test “xanh giả” nhờ `permitAll`

Phải có negative test cùng URL **không token** và **token thiếu scope**; nếu tất cả đều trả 200, test không chứng minh security policy hoạt động.

### 11.3. Dùng authorities chính xác

`SimpleGrantedAuthority("SCOPE_documents:read")` khác `SimpleGrantedAuthority("documents:read")` và `ROLE_documents:read`. Tests phải phản ánh actual authority mapper.

## 12. Test thiếu scope: `403 Forbidden`

```java
@Test
void readDocumentWithoutReadScopeIsForbidden()
    throws Exception {

    mockMvc.perform(
            get("/api/documents/42")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_documents:write")
                ))
        )
        .andExpect(status().isForbidden());
}
```

Giả lập token active nhưng chỉ được write, không có read. Route yêu cầu `SCOPE_documents:read`, nên phải deny.

### 12.1. Không cần AS introspection cho bài test này

`opaqueToken()` đã tạo principal verified giả; test route authorization một cách nhanh chóng. Đây là test hợp lệ **cho authorization logic**, không phải test active token state.

### 12.2. Assert controller không bị gọi

Nếu dùng Mockito service bean, thêm `verifyNoInteractions(documentService)` khi 403 từ security filter. Nếu controller được gọi rồi mới trả 403, có thể xảy ra side effect trái phép.

### 12.3. Role và scope là hai loại authority

Nếu route dùng `hasRole("ADMIN")` nhưng test truyền `SCOPE_admin`, nó vẫn bị 403. Kiểm đúng convention thay vì “thêm đại ROLE_ADMIN” để làm test xanh.

## 13. Test không có Bearer authentication: `401 Unauthorized`

Đối với protected route:

```java
@Test
void readDocumentWithoutBearerIsUnauthorized()
    throws Exception {

    mockMvc.perform(get("/api/documents/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("Bearer")
        ));
}
```

Với cấu hình Bearer Resource Server đúng, HTTP 401 thường có Bearer challenge mà **không gắn `error=invalid_token` khi hoàn toàn không gửi credentials**, phù hợp RFC 6750.

### 13.1. Khi test bất ngờ trả 200

Kiểm:

- `addFilters=false`?
- Test dùng `standaloneSetup` thiếu security filter?
- `/api/documents/**` matcher bị sai?
- Controller có `@WithMockUser` trong class/test context?
- Có mock global authentication khiến request luôn authenticated?
- Một filter chain khác đã chọn `permitAll`?

### 13.2. Khi test bất ngờ trả 403

Kiểm CSRF nếu đây là POST/PUT dùng session/browser auth, không lẫn với Bearer authentication. GET thường tránh CSRF distraction trong test 401.

### 13.3. Challenge là hợp đồng Client

Không chỉ assert 401; test `WWW-Authenticate` để Client có thể phân biệt authentication challenge với authorization deny và generic proxy error.

## 14. Thiết lập principal attributes từ `opaqueToken()`

Một nghiệp vụ có thể đọc `sub`, `tenant_id` hoặc metadata bổ sung từ principal:

```java
@Test
void alphaTenantPrincipalCanReadAlphaDocument()
    throws Exception {

    mockMvc.perform(
            get("/api/tenants/alpha/documents/42")
                .with(opaqueToken()
                    .attributes(attributes -> {
                        attributes.put("sub", "user-42");
                        attributes.put("tenant_id", "alpha");
                        attributes.put(
                            "aud",
                            "https://documents-api.example.com"
                        );
                    })
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_documents:read"
                        )
                    )
                )
        )
        .andExpect(status().isOk());
}
```

### 14.1. Đừng nhầm “gán attribute” với “AS xác minh”

Dữ liệu trong `attributes` do **test code tự tạo**, không được AS introspect. Nếu ứng dụng có validator audience/tenant ở introspector, test `opaqueToken()` có thể bypass hoàn toàn validator đó.

### 14.2. Đúng tenant vẫn phải kiểm object ACL

Trong example, test 200 chỉ nếu document 42 thuộc Alpha và principal được phép đọc. Cần một negative test cùng principal nhưng document thuộc Beta hoặc private.

### 14.3. Không dùng raw user PII trong fixtures

Dùng synthetic `user-42`, `alpha`, `doc-42`; tránh production `sub`, tenant names, access tokens hoặc Client secrets.

## 15. Khi cần principal custom thay vì chỉ attributes

Spring Security Test có thể dùng một `OAuth2AuthenticatedPrincipal` custom:

```java
Map<String, Object> attributes = Map.of(
    "sub", "user-42",
    "tenant_id", "alpha",
    "scope", "documents:read"
);

List<GrantedAuthority> authorities = List.of(
    new SimpleGrantedAuthority("SCOPE_documents:read")
);

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42", attributes, authorities
    );
```

Dùng với `opaqueToken().principal(principal)` khi test API/library version có overload tương ứng; nếu không, sử dụng `attributes(...)`/`authorities(...)` như phần 14.

### 15.1. Mapping principal name phải được kiểm

`authentication.getName()` không phải luôn là claim `sub` theo mọi custom introspector/provider. Một custom principal có thể dùng `client_id` cho Client Credentials. Viết assertion cho cả principal name và metadata.

### 15.2. M2M không mặc định có human `sub`

Test Client Credentials with service identity riêng. Đừng fake mọi M2M request thành `user-42` rồi tin rằng production method security hoạt động.

### 15.3. Cẩn trọng với meta-authority trong tests

`@WithMockUser(roles="ADMIN")` giả user khác OAuth opaque principal; không được dùng nó để tuyên bố token thực có scope admin.

## 16. Controller và domain service tối giản cho các ví dụ

Một hợp đồng Java minh họa:

```java
package example.docs.api;

public record DocumentDto(String id, String title) {}
```

```java
package example.docs.api;

public interface DocumentService {

    DocumentDto findByIdForPrincipal(
        String id, String principalName
    );

    DocumentDto createForPrincipal(
        String title, String principalName
    );
}
```

```java
package example.docs.api;

import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/documents")
public class DocumentController {

    private final DocumentService service;

    public DocumentController(DocumentService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public DocumentDto read(
        @PathVariable String id,
        Authentication authentication
    ) {
        return service.findByIdForPrincipal(
            id, authentication.getName()
        );
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public DocumentDto create(
        @RequestBody Map<String, String> body,
        Authentication authentication
    ) {
        return service.createForPrincipal(
            body.get("title"),
            authentication.getName()
        );
    }
}
```

### 16.1. Đây là controller phục vụ ví dụ, không phải domain authorization hoàn chỉnh

`DocumentService` phải kiểm data access/tenant ACL trong ứng dụng thật. Chỉ scope READ/WRITE của `SecurityFilterChain` không đảm bảo mọi document thuộc đúng tenant.

### 16.2. 403/404 có thể đến từ các lớp khác nhau

403 scope deny từ filter chain, 403/404 object-level từ service policy. Test status **và** service interactions để biết lớp nào thực sự chặn.

### 16.3. Bài test GET có stub data

```java
when(documentService.findByIdForPrincipal(
    "42", "user-42"
)).thenReturn(new DocumentDto("42", "Example"));
```

Điều này giúp GET trả 200 nếu security permit. Tùy `opaqueToken()` principal name, set tên `user-42` rõ để stub khớp.

## 17. `@WebMvcTest`: controller slice với MockMvc

Một slice test:

```java
@WebMvcTest(DocumentController.class)
@Import(ApiSecurityConfiguration.class)
class DocumentControllerMvcTest {

    @Autowired
    MockMvc mockMvc;

    // Spring Boot 3.4+ / Spring Framework 6.2+:
    @MockitoBean
    DocumentService documentService;

    // Cung cấp dependency bảo mật cho test slice.
    // .with(opaqueToken()) không gọi mock introspector này.
    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @Test
    void authenticatedReaderCanRead() throws Exception {
        when(documentService.findByIdForPrincipal(
            eq("42"), anyString()
        )).thenReturn(new DocumentDto("42", "Test"));

        mockMvc.perform(
                get("/api/documents/42")
                    .with(opaqueToken().authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_documents:read"
                        )
                    ))
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("42"));
    }
}
```

### 17.1. Chọn đúng annotation mocking theo phiên bản

- Spring Framework 6.2+ / Boot 3.4+: `org.springframework.test.context.bean.override.mockito.MockitoBean`.
- Spring Boot cũ: `org.springframework.boot.test.mock.mockito.MockBean` (deprecated ở các dòng mới).
- Không dùng `@MockitoBean` nếu dependency chưa cung cấp.
- Không dùng cả hai đồng thời cho cùng bean.

### 17.2. `@WebMvcTest` chưa phải full production context

Security chain/controller advice/filter có thể bị include/exclude theo slice config; import explicit như cần. Sử dụng `@SpringBootTest` cho những integration tests cần AS client configuration, actual introspection bean và nhiều layers.

### 17.3. Test có mock service không chứng minh DB tenant predicate

Muốn kiểm repository/security ACL thực, dùng integration test trên repository/DB schema phù hợp; không chỉ verify mock method đã được gọi.

## 18. Khi nào `.with(opaqueToken())` là lựa chọn tốt nhất?

Nó phù hợp khi câu hỏi test là:

- Request authenticated có `SCOPE_documents:read` qua route GET không?
- Request authenticated thiếu scope bị 403 không?
- Method security đọc `authentication.getAuthorities()` đúng không?
- Principal có `tenant_id=alpha` khiến policy cho đúng tenant không?
- Domain layer có từ chối document của tenant khác không?
- API response có sanitize sensitive principal attributes không?
- Multi-tenant grant parsing từ **đã verified metadata** có thực thi đúng không?

Nó **không** thay:

- Raw Bearer parser test.
- AS HTTP 200 `active=false` test.
- Actual OpaqueTokenIntrospector HTTP/mTLS test.
- Audience validation thực hiện **trước khi principal được tạo**.
- Revocation propagation, token cache TTL, AS failure behavior.
- Sender-constrained proof verification ở filter/hop.
- Token issuance/refresh flows từ AS.

### 18.1. Tên test nên mô tả đúng phạm vi

Nên đặt `readWithMockOpaquePrincipalSucceeds` thay vì `realOpaqueTokenValidatedByAs` nếu test chỉ dùng `opaqueToken()`.

### 18.2. Đừng gom tất cả test thành một happy path

Mỗi positive test nên có negative companion: thiếu token, thiếu scope, sai tenant, object deny hoặc wrong audience ở raw header suite.

## 19. Gửi raw `Authorization: Bearer` với MockMvc

Một test qua Bearer filter:

```java
@Test
void rawBearerHeaderIsPassedToIntrospector()
    throws Exception {

    mockMvc.perform(
        get("/api/documents/42").header(
            HttpHeaders.AUTHORIZATION,
            "Bearer synthetic-access-42"
        )
    ).andExpect(status().isOk());

    verify(introspector).introspect("synthetic-access-42");
}
```

**Điều kiện bắt buộc:** `introspector` là mock bean/spy được đăng ký vào Spring test context, đã cấu hình trả principal đúng, và `DocumentService` có dữ liệu test. Nếu thiếu stub, test có thể nhận 401/500/404 khác expected.

### 19.1. Không dùng cùng lúc `with(opaqueToken())` và raw Bearer trong một test authn

Khi test đã inject authentication giả, Bearer filter có thể không được dùng như dự định hoặc kết quả test bị lẫn context. Tách tests thành hai nhóm riêng.

### 19.2. Bearer grammar có giới hạn

`synthetic-access-42` hợp với grammar Bearer thông dụng. Không sử dụng token test chứa spaces/newlines để mong fake AS được gọi; parser có thể reject trước.

### 19.3. Không log raw test token dù là synthetic?

Synthetic constants có thể tồn tại trong source test, nhưng vẫn nên đảm bảo log redaction: nếu future tests vô tình dùng real tokens từ environment, logging path không được in bearer values.

## 20. Spring Boot integration test với mock `OpaqueTokenIntrospector`

Một test class minh họa dùng Spring Framework 6.2+:

```java
package example.docs.security;

import static org.hamcrest.Matchers.containsString;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class RawBearerSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @MockitoBean
    DocumentService documentService;

    @Test
    void activeBearerCanReadDocument() throws Exception {
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "scope", "documents:read",
                "aud", "https://documents-api.example.com"
            ),
            List.of(new SimpleGrantedAuthority(
                "SCOPE_documents:read"
            ))
        );

        when(introspector.introspect("synthetic-valid"))
            .thenReturn(principal);

        when(documentService.findByIdForPrincipal(
            "42", "user-42"
        )).thenReturn(new DocumentDto("42", "Example"));

        mockMvc.perform(get("/api/documents/42")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer synthetic-valid"))
            .andExpect(status().isOk());

        verify(introspector).introspect("synthetic-valid");
        verify(documentService).findByIdForPrincipal(
            "42", "user-42"
        );
    }

    @Test
    void missingBearerIsUnauthorized() throws Exception {
        mockMvc.perform(get("/api/documents/42"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                containsString("Bearer")
            ));
        verifyNoInteractions(documentService);
    }
}
```

**Các lớp `DocumentService`/`DocumentDto`** thuộc application package minh họa tại mục 16, cần imports đúng. Cấu hình project thực phải có `ApiSecurityConfiguration` và controller bean; nếu app context cần thêm beans/config properties, xử lý riêng trong test profile.

### 20.1. Mock bean làm gì?

`@MockitoBean OpaqueTokenIntrospector` thay/đăng ký mock ở application test context. Bearer filter/provider vẫn chạy; khi tới `introspect("synthetic-valid")`, Mockito trả `DefaultOAuth2AuthenticatedPrincipal`. Điều này test **filter/provider wiring**, nhưng không có HTTP call thật tới AS.

### 20.2. Không mock nguyên filter chain

Nếu mock `SecurityFilterChain` hoặc disable filters, test raw header không chứng minh authentication. Mock **dependency boundary** (`OpaqueTokenIntrospector`) và giữ security filters thật.

### 20.3. Chọn exact principal class/authorities

`DefaultOAuth2AuthenticatedPrincipal` với `sub` và `SCOPE_documents:read` rõ ràng giảm nhầm lẫn. `scope` attribute không tự bảo đảm authorities; đặt cả hai nhất quán trong fixture.

### 20.4. Khi muốn kiểm AS HTTP request

Ở lớp tiếp theo, thay Mockito introspector bằng **real NimbusOpaqueTokenIntrospector** gọi fake AS HTTP. Không còn giả lập AS parser/Client authentication.

## 21. Test raw token không active: AS-confirmed invalid và RS 401

Trong test có mocked `OpaqueTokenIntrospector`:

```java
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

@Test
void inactiveBearerIsRejectedWithChallenge() throws Exception {
    when(introspector.introspect("synthetic-inactive"))
        .thenThrow(new BadOpaqueTokenException(
            "Token is not active"
        ));

    mockMvc.perform(get("/api/documents/42")
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer synthetic-inactive"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("invalid_token")
        ));

    verify(introspector).introspect("synthetic-inactive");
    verifyNoInteractions(documentService);
}
```

`BadOpaqueTokenException` là abstraction cho **token không active** khi delegate/introspector biết kết quả tin cậy. Trong integration với fake AS, negative case phải xuất phát từ **AS HTTP 200 + JSON `{"active":false}`**, không phải mô phỏng AS HTTP 401.

### 21.1. Ý nghĩa chính xác của test

Nó kiểm **Provider/Filter mapping** từ mocked inactive outcome sang RS response. Nó **chưa chứng minh** real AS HTTP parser phân biệt `active=false` với timeout.

### 21.2. Không đưa raw token vào assertion message

Mock token ở ví dụ là synthetic. Với CI thực, không in `Authorization` header vào test failure report hoặc request dump nếu có khả năng dùng credentials thật.

### 21.3. Không khẳng định mọi Spring version giống nhau

Nếu `WWW-Authenticate` khác do custom entry point hoặc version, điều chỉnh test theo desired RFC6750 contract và root cause; không xóa assertion header để “làm test xanh”.

## 22. Test raw Bearer active nhưng thiếu scope: 403

```java
@Test
void activeBearerWithoutWriteScopeIsForbidden()
    throws Exception {

    var principal = new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of("sub", "user-42", "scope", "documents:read"),
        List.of(new SimpleGrantedAuthority(
            "SCOPE_documents:read"
        ))
    );

    when(introspector.introspect("synthetic-read-only"))
        .thenReturn(principal);

    mockMvc.perform(post("/api/documents")
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer synthetic-read-only")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"Example\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(documentService);
}
```

**Điều kiện:** `SecurityFilterChain` dùng API stateless và CSRF disabled cho Bearer-only API như mục 9. Nếu CSRF active, POST 403 có thể do thiếu CSRF token chứ không phải scope; xem mục 29.

### 22.1. Tại sao phải assert service chưa chạy?

Một controller có thể gọi service rồi throw 403; chỉ kiểm HTTP status không phát hiện side effects. `verifyNoInteractions(documentService)` xác nhận chặn trước business operation trong test này.

### 22.2. Kiểm `WWW-Authenticate` và `insufficient_scope`

Khi Spring dùng `BearerTokenAccessDeniedHandler` phù hợp, response 403 của authenticated Bearer có thể bao gồm `error="insufficient_scope"`. Đặt thêm assertion header theo **production contract/config**. Object/tenant denial không nhất thiết mang `insufficient_scope`.

### 22.3. Một scope khác không đủ

`SCOPE_documents:write-all` không tự tương đương `SCOPE_documents:write`; yêu cầu `hasAuthority` kiểm exact string.

## 23. Test wrong audience và issuer: không được giả có validator bằng `opaqueToken()`

Một response AS minh họa:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "iss": "https://auth.example.com",
  "scope": "documents:read",
  "exp": 1893456000
}
```

Nếu test:

```java
mockMvc.perform(get("/api/documents/42")
    .with(opaqueToken().attributes(a ->
        a.put("aud", "https://billing-api.example.com")
    )));
```

nó vẫn có thể tạo **authenticated principal** và bỏ qua custom introspector audience validation. Do đó, không dùng ví dụ này để chứng minh wrong audience bị chặn.

### 23.1. Unit test validator thật

Ví dụ decorator độc lập:

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    AudienceCheckingIntrospector(
        OpaqueTokenIntrospector delegate,
        String expectedAudience
    ) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p =
            delegate.introspect(token);
        Object aud = p.getAttribute("aud");

        boolean accepted =
            (aud instanceof String s
                && expectedAudience.equals(s))
            || (aud instanceof Collection<?> list
                && list.contains(expectedAudience));

        if (!accepted) {
            throw new BadOpaqueTokenException(
                "Token not intended for this resource"
            );
        }
        return p;
    }
}
```

Dùng fake delegate trả active principal có `aud=billing-api`, assert decorator ném `BadOpaqueTokenException`; với `aud=documents-api` thì trả principal. **Đây vẫn là validator unit test**, cần raw Bearer integration test chứng minh production bean thực dùng decorator.

### 23.2. Strict AS metadata contract

RFC 7662 không bắt buộc mọi AS trả `aud` hoặc `iss`. Nếu RS yêu cầu các trường đó, AS/RS phải định nghĩa trusted contract; thiếu thì reject hoặc dùng binding đáng tin tương đương, **không mặc định accept**.

### 23.3. Issuer là trusted source

Opaque token không nên được tự parse như JWT để lấy `iss`. Chọn trusted AS/introspection endpoint từ cấu hình, không từ Client-controlled header/token prefix có thể dẫn tới SSRF/token exfiltration.

### 23.4. Test audience collection

AS có thể biểu diễn `aud` là string/list theo profile. Kiểm cả exact string và collection, đồng thời reject `documents-api.attacker.test`, prefix/suffix collisions và case ambiguity.

## 24. Test tenant và object-level authorization với mock principal

Giả sử application policy đọc `tenant_id` từ verified principal, sau đó kiểm membership và document ownership.

Test theo bảng:

| Token tenant | Path tenant | Resource tenant | Scope | Kỳ vọng |
|---|---|---|---|---|
| Alpha | Alpha | Alpha | read | Có thể 200 nếu ACL cho phép. |
| Alpha | Beta | Beta | read | 403/safe 404. |
| Alpha | Alpha | Beta | read | 403/safe 404, không lộ Beta record. |
| Alpha | Alpha | Alpha | write only | 403 cho GET. |
| Alpha | Alpha | Alpha private | read | 403/safe 404 theo ACL. |

### 24.1. `opaqueToken()` giúp test domain policy

```java
mockMvc.perform(get("/api/tenants/alpha/documents/42")
    .with(opaqueToken()
        .attributes(a -> {
            a.put("sub", "user-42");
            a.put("tenant_id", "alpha");
        })
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_documents:read"
        ))))
    .andExpect(status().isOk());
```

Nhưng phải có **real tenant-aware policy** trong test context. Nếu controller method không gọi tenant authorization, test 200 chỉ minh chứng khoảng trống.

### 24.2. Object ID cố tình xuyên tenant

Tạo document Beta ID `beta-42`, request `/api/tenants/alpha/documents/beta-42`. Assert không đọc/trả Beta record, dù fake principal có Alpha và read scope.

### 24.3. Không dùng user ID làm tenant

`sub=user-42` không phải tenant binding; kiểm tenant từ verified extension/registry đúng profile. Client header `X-Tenant-ID: beta` không tự cấp quyền Beta.

## 25. MockMvc với `@PreAuthorize` và method security

Một service:

```java
@Service
public class DocumentBusinessService {

    @PreAuthorize(
        "hasAuthority('SCOPE_documents:read')"
    )
    public DocumentDto readDocument(String id) {
        return repository.findById(id)
            .map(DocumentDto::from)
            .orElseThrow();
    }
}
```

Cấu hình:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
```

### 25.1. Method security phải bật trong context

Nếu slice test không import `@EnableMethodSecurity`, annotation có thể bị bỏ qua; test 200 không chứng minh method authorization.

### 25.2. Test đi qua proxy

Một direct `new DocumentBusinessService(...)` không đi qua Spring AOP security proxy. Nếu service method gọi nội bộ qua `this.readDocument(...)`, tùy cấu hình proxy, method interception có thể không chạy. Test qua bean được Spring quản lý.

### 25.3. Test service mock không chứng minh service method security

Nếu test dùng `@MockitoBean DocumentBusinessService`, Mockito có thể thay service proxy/method, khiến `@PreAuthorize` trên real method không được thực thi. Dành separate integration test với real service + fake repository.

### 25.4. Không nhầm method-level 403 với CSRF

Với POST có CSRF enabled, 403 có thể tới trước khi method chạy. Test GET/method authz trước, sau đó test CSRF riêng.

## 26. Test `WWW-Authenticate` và HTTP error semantics

Một số requests và response phù hợp RFC 6750:

| Request | RS response thường gặp |
|---|---|
| Không có token trên protected GET | 401 Bearer challenge, thường không `error`. |
| Raw token AS confirmed `active=false` | 401 `invalid_token`. |
| Bearer syntax malformed/multiple methods | 400 `invalid_request` theo protocol mapping. |
| Token active nhưng thiếu scope | 403 `insufficient_scope`. |
| Token active nhưng object denied | 403 hoặc safe 404, không nhất thiết `insufficient_scope`. |
| AS HTTP 401 caller credentials lỗi | Dependency/config failure; không kết luận bearer inactive. |
| AS timeout/429/5xx | Fail closed; custom 503 mapping nếu được thiết kế. |

### 26.1. Test header không chỉ status

```java
mockMvc.perform(get("/api/documents/42")
        .header(HttpHeaders.AUTHORIZATION,
                "Bearer synthetic-inactive"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        HttpHeaders.WWW_AUTHENTICATE,
        containsString("invalid_token")
    ));
```

### 26.2. Không đưa secret/PII vào error description

Kiểm header/body không chứa token string, subject email, RS Client secret, AS endpoint nội bộ hoặc thông điệp chi tiết “revoked by admin at...”.

### 26.3. Khi nhiều lỗi đồng thời

Request token expired và thiếu scope phải bị authentication reject trước, không tiết lộ scope yêu cầu cho credential invalid. Kiểm thứ tự filter/security decisions bằng integration tests.

### 26.4. Status mapping không suy ngược từ exception name

`BadOpaqueTokenException`, `OAuth2IntrospectionException` hoặc AS transport exception có thể được Spring xử lý khác theo version/cấu hình. Đừng sửa test thành 401 cho mọi thứ nếu desired policy là 503 cho dependency outage; implement translator phù hợp.

## 27. Test không có token, malformed token và multiple credentials

Một test đơn giản:

```java
@Test
void noBearerReturnsChallenge() throws Exception {
    mockMvc.perform(get("/api/documents/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().exists(
            HttpHeaders.WWW_AUTHENTICATE
        ));
}
```

Thêm cases:

```text
Authorization absent
Authorization: Bearer
Authorization: Bearer abc def
Authorization: Basic ...
Authorization: Bearer abc + query access_token=xyz
Two Authorization headers with conflicting values
Huge Authorization header
Unsupported auth scheme
```

### 27.1. Bearer resolver behavior có thể khác

`DefaultBearerTokenResolver` có các policy liên quan header/form/query, một số tùy chọn disabled mặc định. Các malformed cases có thể trả 400, 401 hoặc bị container reject theo parser/hardening; phải test **protocol/security invariant** và status phù hợp config thay vì khẳng định tất cả mặc định 400.

### 27.2. Không gửi malformed Bearer đến AS nếu parser đã reject

Verify `introspector.introspect(...)` không được gọi đối với request bị chặn ngay tại header parser.

### 27.3. Test duplicate headers cẩn thận

MockMvc request builder có thể hợp nhất header values khác container HTTP thật. Một số ambiguity/HTTP smuggling cases cần embedded server/proxy E2E tests, không chỉ MockMvc.

## 28. Test POST, PUT, DELETE và bảo vệ business side effects

Ví dụ request POST:

```java
@Test
void writeWithoutWriteScopeNeverCallsService()
    throws Exception {

    mockMvc.perform(post("/api/documents")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_documents:read"
                )
            ))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"Not allowed\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(documentService);
}
```

### 28.1. HTTP 403 không đủ

Một service có thể đã ghi DB rồi exception bị map thành 403. Verify repository side effects = 0, published events = 0, calls tới external API = 0.

### 28.2. DELETE và route gaps

Nếu `SecurityFilterChain` chỉ match GET/POST nhưng `DELETE` rơi vào `anyRequest().authenticated()`, access token read có thể gọi DELETE. Nên `denyAll` mặc định và test từng method.

### 28.3. Bypass qua alternate URL

Test trailing slash, encoded path, duplicate slashes, alternate API versions, servlet context path, route fallback và method overrides theo security gateway/framework. Không phụ thuộc duy nhất một happy-path URL.

### 28.4. Idempotency và retry

Client refresh sau 401 rồi tự retry write có thể tạo duplicate mutation nếu request đầu đã thực hiện side effect trước response failure. Test transactional/no-side-effect deny và idempotency keys khi business cần.

## 29. CSRF và Bearer token trong MockMvc

Nếu ứng dụng là **pure stateless API** chỉ xác thực qua Authorization Bearer header, có thể thiết kế để CSRF protection không cần cho endpoints đó. Nhưng nếu dùng cookie/session hoặc browser credentials gửi tự động, không được tắt CSRF một cách máy móc.

### 29.1. Khi CSRF còn active

Một POST có valid authenticated principal/scope có thể nhận `403` **vì thiếu CSRF token**. Điều này không chứng minh scope policy đúng.

Spring Security Test có:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

mockMvc.perform(post("/api/documents")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_documents:write")
    ))
    .with(csrf())
    .contentType(MediaType.APPLICATION_JSON)
    .content("{\"title\":\"Allowed with csrf\"}"));
```

### 29.2. Viết hai loại test độc lập

- CSRF enabled: với/không `csrf()` → kiểm CSRF policy.
- Scope authorization: cung cấp CSRF hợp lệ nếu cần, rồi thay scopes READ/WRITE.

### 29.3. Không disable CSRF trong test để che production behavior

Nếu production bắt buộc CSRF, test phải giữ tương đương. Chỉ `csrf.disable()` ở cả production/test khi architecture thật sự Bearer stateless và không có credential tự động gửi.

## 30. CORS, preflight và authentication

Browser có thể gửi `OPTIONS` preflight trước một Bearer API request, đặc biệt với Authorization header/cross-origin requests.

### 30.1. MockMvc CORS test ví dụ

```java
mockMvc.perform(options("/api/documents")
    .header(HttpHeaders.ORIGIN, "https://web.example.com")
    .header(
        HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"
    )
    .header(
        HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS, "authorization"
    ));
```

Cần CORS policy `allowedOrigins/methods/headers` phù hợp và Spring Security CORS integration; đừng để preflight bị 401 do filter order nếu browser cần truy cập API.

### 30.2. CORS không phải authentication

Preflight cho biết browser có được phép gửi cross-origin request, **không xác nhận Bearer token** và không cấp scopes. Request thật vẫn phải Bearer validate/authorize.

### 30.3. MockMvc không thay browser E2E

Kiểm headers với MockMvc, rồi browser/cross-origin tests nếu phải bảo đảm behavior của Fetch, redirect, cookies và proxy.

## 31. Fake Authorization Server HTTP: test introspection wire contract

Mocked `OpaqueTokenIntrospector` đủ cho filter/provider wiring, nhưng không kiểm được:

- RS gửi `POST /introspect` đúng endpoint không?
- Body có `application/x-www-form-urlencoded` và `token` được URL-encode đúng không?
- RS caller có dùng đúng `Basic`/mTLS/private_key_jwt profile không?
- AS JSON `active` Boolean được parse đúng không?
- `active=false` có bị nhầm với HTTP 401 không?
- HTTP redirect/TLS/timeout/body-size handling có an toàn không?

Dùng **WireMock**, **MockWebServer** hoặc fake AS nội bộ cho tập test này. Fake AS chỉ nhận **synthetic tokens** và test credentials.

### 31.1. Ví dụ WireMockServer test fixture

Với WireMock version/API tương ứng (không được tự coi có sẵn trong Spring Boot Starter):

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest
@AutoConfigureMockMvc
class RealIntrospectionHttpTest {

    static final WireMockServer as =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        as.start();
    }

    @DynamicPropertySource
    static void asProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> as.baseUrl() + "/oauth2/introspect"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "rs-test-client"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "synthetic-test-secret"
        );
    }

    @BeforeEach
    void resetAs() {
        as.resetAll();
    }

    @AfterAll
    static void stopAs() {
        as.stop();
    }

    // @Autowired MockMvc mockMvc; test methods ở phần sau.
}
```

**Không gắn `@MockitoBean OpaqueTokenIntrospector` trong fixture này.** Mục tiêu là cho Resource Server dùng real HTTP-capable introspector, trỏ nó tới fake AS endpoint.

### 31.2. Hạn chế của example

- Test fake AS bằng HTTP local loopback chứ **không chứng minh TLS/mTLS production**. Muốn test HTTPS certificate trust, dùng HTTPS test server và truststore riêng.
- `WireMockServer` lifecycle cần quản lý khi dùng parallel test execution/context caching, tránh server stop trong lúc context còn reuse.
- Exact WireMock artifact/package và API có thể khác theo 2.x/3.x. Chọn dependency version phù hợp.
- Nếu production khai báo custom `OpaqueTokenIntrospector` bean, Boot property có thể không được dùng để tạo default HTTP introspector. Test phải cấu hình/verify đúng production bean.
- Stub của controller/service vẫn phải có để GET trả 200 sau authentication.

### 31.3. Assert outbound form, không chỉ RS status

Dùng `as.verify(...)` kiểm POST URL và `Content-Type` form, authentication của RS caller, request body chứa synthetic token. Không in toàn bộ form body ra CI logs nếu có khả năng tokens thật.

## 32. Fake AS `active=true`: contract test

Một WireMock stub:

```java
as.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=synthetic-active"))
    .willReturn(okJson(
        "{\"active\":true,"
      + "\"scope\":\"documents:read\","
      + "\"sub\":\"user-42\","
      + "\"aud\":\"https://documents-api.example.com\","
      + "\"exp\":1893456000}"
    )));
```

Sau đó gửi:

```java
mockMvc.perform(get("/api/documents/42")
        .header(HttpHeaders.AUTHORIZATION,
            "Bearer synthetic-active"))
    .andExpect(status().isOk());
```

Nếu controller/service stub trả tài liệu thích hợp và AS/RS resource policy đúng, kiểm tiếp:

```java
as.verify(1, postRequestedFor(
        urlEqualTo("/oauth2/introspect")
    )
    .withRequestBody(containing(
        "token=synthetic-active"
    ))
);
```

### 32.1. Test `scope` → authorities

Đảm bảo `scope="documents:read"` từ AS được map thành `SCOPE_documents:read` mà route GET yêu cầu. Nếu production custom mapper khác, assert authority được map đúng theo thiết kế.

### 32.2. Test AS caller credentials

Fake AS có thể yêu cầu Basic auth test credential (`withBasicAuth` hoặc matching header), rồi verify RS gửi đúng. `HTTP 401` ở **AS caller** là config failure, không phải user token `active=false`.

### 32.3. Kiểm token không bị leak qua redirected host

Khi WireMock trả 302/307 Location tới external host synthetic, introspection client không được forward raw access token/RS secret ra ngoài trusted origin. Đây là transport security integration test, cần HTTP client config thực.

### 32.4. Không nhầm AS active với full authorization

AS `active=true` chưa đủ nếu `aud` sai hoặc scope thiếu. Fake AS contract suite phải có negative test cho các metadata đó và policy implementation tương ứng.

## 33. Fake AS `active=false`: kiểm semantics 200 → 401

Stub:

```java
as.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing(
        "token=synthetic-inactive"
    ))
    .willReturn(okJson("{\"active\":false}")));
```

Request:

```java
mockMvc.perform(get("/api/documents/42")
        .header(HttpHeaders.AUTHORIZATION,
            "Bearer synthetic-inactive"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        HttpHeaders.WWW_AUTHENTICATE,
        containsString("invalid_token")
    ));
```

### 33.1. Vì sao đây là regression test bắt buộc?

Một bug đơn giản `if(asHttpStatus==200) active=true` có thể cho token bị revoke vào API. Test real JSON parsing/AS HTTP status phải phát hiện.

### 33.2. Không đòi AS trả lý do revoke

RFC 7662 cho phép AS không tiết lộ vì sao `active=false`. RS không suy “token unknown” hay “admin revoked” chỉ từ kết quả này.

### 33.3. Không gọi controller

Assert fake document service/repository không được gọi và không có DB mutations. Nếu security filter chặn đúng, business logic không chạy.

### 33.4. Vấn đề nhiều instance

Một Node A có cache active, Node B vừa introspect inactive. Kiểm distributed invalidation/tombstone và revocation SLO trong integration/E2E suite, không chỉ một MockMvc context.

## 34. Fake AS HTTP 401/429/5xx: tách token-state và dependency error

| AS response ở `POST /introspect` | Nội bộ RS phải hiểu | Không được làm |
|---|---|---|
| HTTP 200 `active=false` | Confirmed inactive. | Không permit. |
| HTTP 401 | RS introspection caller có thể sai credential. | Không negative-cache token như revoked. |
| HTTP 403 | Caller permission/config error. | Không suy user token sai. |
| HTTP 429 | AS capacity/rate limit. | Không cache như inactive, không retry vô hạn. |
| HTTP 503 | AS unavailable. | Không tạo principal hoặc mở `permitAll`. |
| Connect/read timeout | Chưa có token-state result. | Không tự trả `active=true`. |
| TLS hostname mismatch | Trust/integrity failure. | Không disable TLS, không dùng AS lạ. |
| HTTP 200 `"active":"true"` | Protocol/schema error. | Không coerce thành Boolean. |

### 34.1. Stub AS caller 401

```java
as.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse().withStatus(401)));
```

Test nên khẳng định **không có authenticated principal** và **không ghi negative cache vì “inactive”**. Status RS trả cho Client phụ thuộc exception/error translator của framework; nếu contract muốn safe 503, phải implement và test mapping đúng, không giả định Spring tự trả 503.

### 34.2. Stub AS 429/503

```java
as.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse().withStatus(503)));
```

Đo bounded HTTP attempts/retries, latency budget, circuit breaker và eventual fail-closed behavior. Không dùng test để cố gọi AS tới khi nó phản hồi thành công nếu timeout budget đã hết.

### 34.3. Stub malformed response

```java
as.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(okJson("{\"active\":\"true\"}")));
```

Cần strict parser/schema validation, không tạo authenticated principal. Nếu thư viện actual không đáp ứng strict policy, xây wrapper validator hoặc contract test đúng place.

### 34.4. Negative cache riêng

Không lưu AS HTTP 401/429/503 hoặc malformed JSON thành `active=false`. Sau AS recovery, previously valid token phải được introspect lại, không tiếp tục deny vì fake inactive entry.

## 35. Fake AS và `@DynamicPropertySource`: rủi ro config drift

Một test có thể trỏ `introspection-uri` vào fake AS qua property, nhưng production lại có explicit bean:

```java
@Bean
OpaqueTokenIntrospector customIntrospector(...) {
    // Custom HTTP client, caching, metadata policy...
}
```

Khi đó Boot auto-configuration có thể “back off”, và property không định tuyến custom bean tới fake AS như test mong muốn.

### 35.1. Kiểm đúng bean được gọi

Trace/spy dependency boundary hoặc verify fake AS request count. Nếu raw Bearer 200 nhưng fake AS nhận 0 calls và cache chưa có snapshot, có thể test đã bypass real verification.

### 35.2. Không mock luôn HTTP stack khi muốn kiểm wire contract

Mock `OpaqueTokenIntrospector` là hợp cho filter/provider test; nhưng nếu mục tiêu là Basic auth/form-urlencoded/status handling, phải dùng real HTTP client + fake AS.

### 35.3. Không dùng Client secret thật

Các giá trị như `rs-test-client`/`synthetic-test-secret` là fake. Production secrets không xuất hiện trong test configs, snapshots, WireMock request journal attachments hoặc CI artifacts.

### 35.4. Resource Server với nhiều issuer

Nếu AS routing theo trusted issuer/tenant, fake AS fixture phải cover routes/issuers và ensure no token exfiltration sang untrusted endpoint do request-supplied issuer.

## 36. Expiration: test `now >= exp` và cache deadline

Introspection response `exp` là Unix epoch seconds nếu AS cung cấp theo contract. Test phải kiểm:

- Token expiry xảy ra giữa hai requests.
- Cache TTL còn nhưng token `exp` đã hết.
- `now==exp` bị reject.
- Clock skew/RF time consistency được kiểm theo policy.
- L2→L1 promotion không reset deadline.
- AS outage sau `cacheNotAfter` phải deny.

### 36.1. Fake Clock thay sleep

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock beforeExpiry = Clock.fixed(
    Instant.parse("2030-01-01T00:00:04Z"),
    ZoneOffset.UTC
);

Clock atExpiry = Clock.fixed(
    Instant.parse("2030-01-01T00:00:05Z"),
    ZoneOffset.UTC
);
```

Ứng dụng nên inject `Clock` cho expiry comparisons để test không `Thread.sleep(6000)`. Timer dùng monotonic time cho latency; epoch `exp` cần trusted wall-clock/Clock.

### 36.2. Unit test fixed deadlines

```java
static boolean usable(
    Instant now,
    Instant cacheNotAfter,
    Instant tokenExp
) {
    return now.isBefore(cacheNotAfter)
        && now.isBefore(tokenExp);
}
```

Test `usable(exp, cacheDeadline, exp)==false`; test `usable(cacheDeadline, cacheDeadline, tokenExp)==false`. Kết quả dùng làm low-level invariant; còn issuer/audience/revoke scope policy phải kiểm riêng.

### 36.3. `opaqueToken()` không tự mô phỏng expiry semantics

Đặt `attributes.put("exp", oldTime)` trong `opaqueToken()` không bảo đảm authorization bị reject, vì test postprocessor đã inject authenticated principal. Muốn test expiry validation, gọi actual validator/cache/introspector path hoặc custom policy check có test riêng.

### 36.4. Thiếu `exp` theo contract

RFC 7662 không bắt buộc mọi response có `exp`. Nếu app đòi upper bound để cache và AS không cung cấp, phải fail closed cho cache eligibility hoặc dùng verified alternative bound; không cache positive vô hạn.

## 37. Revocation và stale cache: cần test cao hơn `opaqueToken()`

Một test revocation end-to-end:

```mermaid
sequenceDiagram
    autonumber
    participant TC as Test Client
    participant RS as Resource Server
    participant AS as Fake/Instrumented AS
    participant C as RS Verified Cache

    TC->>AS: Issue synthetic opaque token T
    TC->>RS: Request Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>C: Cache verified snapshot
    TC->>AS: Revoke T, record authoritative commit
    AS-->>TC: Revocation accepted
    AS-->>RS: Trusted invalidation event if supported
    TC->>RS: Request Bearer T again
    RS-->>TC: 401 invalid_token by approved deadline
```

### 37.1. Không coi AS revoke HTTP 200 là bằng chứng RS đã chặn

Positive cache/AS replica propagation có thể giữ token active ở RS thêm một khoảng. Đo **AS authoritative commit → last RS deny** theo SLO được định nghĩa.

### 37.2. Synthetic revoke probes

Dùng synthetic tokens, protected no-side-effect endpoint, poll nodes/regions, ghi độ phân giải polling và xác minh mọi serving RS thực sự đã deny. Không đưa raw token vào metrics/logs.

### 37.3. In-flight stale write

```text
T0: RS starts introspection active at version 11.
T1: AS commits revoke at version 12.
T2: Cache tombstone version 12 applied.
T3: Old active response version 11 returns.
T4: Cache must REJECT writing old active result.
```

Test bằng concurrency barriers/controlled futures, assert atomic CAS/version fencing hoặc policy tương đương; MockMvc single request không đủ chứng minh cross-node race.

### 37.4. Cache invalidation policy

Known revoked token phải thắng cached active snapshot; không dùng “prefer cached principal if AS active=false/timeout” để tăng hit ratio.

## 38. Caching và single-flight: kiểm remote call count đúng

Giả sử 50 requests cùng synthetic token T đến đồng thời, cache miss:

- Nếu có single-flight, expected AS logical introspection operations có thể =1.
- Nếu không, 50 calls có thể tạo thundering herd.
- Retry tăng HTTP attempts khác số logical verifications.
- Circuit breaker OPEN giảm HTTP calls nhưng không phải “cache hit”.

### 38.1. Test concurrency phải kiểm thread safety

Dùng `CountDownLatch`/`CyclicBarrier`/`CompletableFuture` trong unit/integration concurrency harness, không phụ thuộc vào thứ tự thread. `MockMvc` có thể dispatch requests đa luồng từ test threads, nhưng cần bảo đảm context/reset và mock stubbing thread-safe theo framework.

### 38.2. Test không làm trôi test token state giữa methods

Reset fake AS states, cache entries, revocation tombstones, timers giữa tests. Nếu state persistent, chạy tests ở thứ tự khác có thể cho kết quả sai.

### 38.3. AS calls khi cache hit

Nếu một token valid được cache, test call count phải phân biệt lần đầu miss (AS call), những lần sau hit (không AS call) và fresh-only routes (AS call dù cache entry có).

### 38.4. Không lấy retries/circuit breaker làm “cache savings”

Đo `ASAttemptsPerRequest`, positive usable hits, coalesced waiters, failures và API p99 riêng.

## 39. Sender-constrained tokens: giới hạn của MockMvc

Với DPoP RFC 9449 hoặc mTLS-bound access token RFC 8705, chỉ gửi:

```http
Authorization: Bearer synthetic-token
```

không chứng minh ràng buộc người trình token.

### 39.1. DPoP proof cần kiểm riêng

Nếu app hỗ trợ DPoP, test đúng authorization scheme/profile, proof JWT signature, `htm`/`htu`/`iat`/`jti`/`ath`, nonce và replay detection. `with(opaqueToken())` **không tự tạo DPoP proof hợp lệ**.

### 39.2. mTLS tại gateway

MockMvc không tạo end-to-end TLS handshake thật. Có thể gắn request certificate attribute để kiểm application logic, nhưng vẫn phải có HTTPS/mTLS/gateway integration tests xác minh trust boundary, stripping spoofed proxy headers.

### 39.3. Không downgrade

Một DPoP-bound token `active=true` không được chấp nhận như ordinary bearer chỉ vì test mock principal và thiếu proof filter; create negative test proof-missing/replayed.

## 40. HTTP infrastructure ngoài phạm vi của MockMvc

MockMvc mô phỏng Servlet stack trong cùng JVM; nó không thay hoàn toàn:

- Embedded server HTTP parser (duplicate headers, chunking, request smuggling).
- TLS/ALPN/mTLS/hostname verification thực.
- Reverse proxy `Authorization` forwarding, stripping, re-encoding.
- Cookies/CORS browser behavior, redirects, CDN caches.
- Cross-service network timeout/partial writes và HTTP/2 multiplex.
- Kubernetes DNS/service mesh/network policies.
- Multi-region AS/cache consistency và incident failover.

### 40.1. Khi nào dùng `@SpringBootTest(webEnvironment=RANDOM_PORT)`?

Khi cần thực HTTP request tới embedded server, kiểm network headers/TLS config ở mức có thể. Có thể dùng `TestRestTemplate` hoặc `WebTestClient` HTTP mode, nhưng nếu WebFlux không phải stack này, chọn client phù hợp. Vẫn cần AS test fixture.

### 40.2. Lý do giữ MockMvc

MockMvc nhanh hơn embedded-server E2E với nhiều tests authorization, có integration cùng Spring MVC filters, phù hợp regression suite mỗi PR. Kết hợp nhiều test layers chứ không thay thế.

## 41. Ma trận kiểm thử MockMvc với Bearer token: 100 tình huống

Ma trận này là **đề xuất regression coverage**, không yêu cầu mỗi case là một test method riêng. Có thể kết hợp parameterized tests, unit policy tests, raw-header MockMvc integration và E2E theo mục tiêu. Mỗi case cần xác định **lớp test phù hợp**, security invariant và fixture.

| # | Nhóm | Tình huống | Kỳ vọng bắt buộc |
|---|---|---|---|
| 1 | Setup | `@AutoConfigureMockMvc` có full security filters. | GET protected không token trả 401. |
| 2 | Setup | `addFilters=false` trong test security. | Test/review phát hiện filter bypass. |
| 3 | Setup | `standaloneSetup` thiếu `springSecurity()`. | Test không được dùng làm security evidence. |
| 4 | Setup | `@WebMvcTest` không import production policy. | Test bootstrap fail/được cảnh báo scope mismatch. |
| 5 | Setup | Context có nhiều `SecurityFilterChain`. | Chọn đúng chain theo matcher/order. |
| 6 | Setup | Route không match GET/POST/DELETE policy. | `denyAll` fallback, không permit. |
| 7 | Setup | Spring Security Test dependency version lệch. | Build/test xác định incompatibility. |
| 8 | Setup | `@MockitoBean` trên Boot cũ. | Đổi sang supported `@MockBean`, không bỏ test. |
| 9 | Setup | Test chạy random order. | Isolation, không cached principal từ method trước. |
| 10 | Setup | `@WithMockUser` tồn tại ngoài ý muốn. | Test phát hiện authenticated context leakage. |
| 11 | Mock auth | `opaqueToken()` với `SCOPE_documents:read` GET. | Scope route passes khi business fixture hợp lệ. |
| 12 | Mock auth | `opaqueToken()` chỉ có WRITE scope GET. | 403, service không chạy. |
| 13 | Mock auth | `opaqueToken()` chỉ có READ scope POST. | 403, không DB mutation. |
| 14 | Mock auth | `opaqueToken()` có READ + WRITE. | Đúng method mới được permit. |
| 15 | Mock auth | `attributes.scope=write` nhưng authorities chỉ READ. | Không tự grant write. |
| 16 | Mock auth | Authority `documents:read` thiếu `SCOPE_`. | Không match route `SCOPE_documents:read`. |
| 17 | Mock auth | Authority `ROLE_ADMIN` vs `SCOPE_admin:rotate`. | Không nhầm role với scope. |
| 18 | Mock auth | `opaqueToken()` có `sub=user-42`. | Principal/name/domain mapping đúng contract. |
| 19 | Mock auth | M2M principal không có human `sub`. | Service identity authorization đúng. |
| 20 | Mock auth | Fake principal có expired `exp`. | Không tuyên bố đã test expiry nếu validator bị bypass. |
| 21 | HTTP | Raw Bearer header hợp lệ. | Filter/provider gọi introspector một lần. |
| 22 | HTTP | Missing Authorization header. | 401 Bearer challenge, không gọi AS. |
| 23 | HTTP | `Authorization: Bearer` không value. | Reject parser; không tạo principal. |
| 24 | HTTP | Bearer có invalid whitespace. | Reject according to resolver/profile. |
| 25 | HTTP | Unsupported auth scheme. | Không tạo opaque Bearer principal. |
| 26 | HTTP | Duplicate Authorization headers. | Reject ambiguity; kiểm giới hạn MockMvc. |
| 27 | HTTP | Token ở query/form và header cùng lúc. | Reject invalid_request nếu profile chặn multiple mechanisms. |
| 28 | HTTP | Authorization header quá dài. | Bounded rejection, no token log. |
| 29 | HTTP | Mixed-case scheme/header edge. | Đúng Bearer/HTTP parsing theo implementation. |
| 30 | HTTP | GET public `/health` không Bearer. | Chỉ public route permit, protected vẫn 401. |
| 31 | AS | Fake AS HTTP 200 `active=true`. | Principal authenticated sau trusted metadata validation. |
| 32 | AS | Fake AS HTTP 200 `active=false`. | RS 401 invalid_token; no business execution. |
| 33 | AS | Fake AS HTTP 401 caller auth. | Không coi token globally revoked; fail closed. |
| 34 | AS | Fake AS HTTP 403 caller unauthorized. | Không negative-cache user token. |
| 35 | AS | Fake AS HTTP 429. | Bounded retry/backoff, no fake inactive. |
| 36 | AS | Fake AS HTTP 503. | Fail closed/approved verified fallback only. |
| 37 | AS | Fake AS connect timeout. | No principal; latency bounded. |
| 38 | AS | Fake AS read timeout. | No unbounded retry; no raw token logs. |
| 39 | AS | TLS certificate/hostname mismatch. | Fail closed, no trust-all workaround. |
| 40 | AS | Untrusted 307 redirect. | No credential forwarding to external host. |
| 41 | AS | AS JSON `"active":"true"`. | Protocol failure, không coerce Boolean. |
| 42 | AS | AS JSON thiếu `active`. | Reject malformed introspection. |
| 43 | AS | AS JSON `"active":null`. | Reject malformed introspection. |
| 44 | AS | Oversized/deep JSON response. | Bounded parser/body size, no resource exhaustion. |
| 45 | AS | Wrong content type/JSON body. | Strict contract as configured; fail closed. |
| 46 | AS | Request form thiếu `token`. | Wire-contract test fail. |
| 47 | AS | RS thiếu Basic/mTLS caller credential. | AS caller-auth failure detected. |
| 48 | AS | `token_type_hint` không khớp actual kind. | Kind validation, không blind accept. |
| 49 | AS | Fake AS không được gọi dù raw Bearer. | Detect wrong bean/mock/cached path. |
| 50 | AS | Fake AS calls > expected do retries. | Counts/timing measured and justified. |
| 51 | Token | Opaque handle không giống JWT. | Không dùng JWT split/parser mặc định. |
| 52 | Token | Refresh token gửi tới RS. | Reject token-type substitution. |
| 53 | Token | ID token OIDC gửi như access token. | Reject wrong token purpose. |
| 54 | Token | Audience Billing tại Documents. | Reject wrong audience. |
| 55 | Token | Audience có suffix attacker hostname. | Exact audience matching. |
| 56 | Token | Multi-audience list chứa intended resource. | Policy kiểm exact collection entry. |
| 57 | Token | Audience thiếu khi contract yêu cầu. | Reject hoặc trusted alternative, không silent accept. |
| 58 | Token | Issuer AS-A trong AS-B trust domain. | Reject issuer mix-up. |
| 59 | Token | Token `exp` đã qua. | No principal/deny regardless of cache. |
| 60 | Token | `now==exp` boundary. | Expired. |
| 61 | Scope | Token chỉ READ dùng DELETE. | 403; no side effect. |
| 62 | Scope | Token `read-all` vs required `read`. | Exact matching, không substring. |
| 63 | Scope | Token `ROLE_ADMIN` nhưng cần `SCOPE_admin:rotate`. | 403 unless explicit mapping. |
| 64 | Scope | AS returns scope attr, no matching authorities. | No silent permission grant. |
| 65 | Scope | Opaque principal malformed scope value. | Reject per contract; no privilege escalation. |
| 66 | Tenant | Token Alpha request Beta route. | Deny tenant mismatch. |
| 67 | Tenant | Token Alpha path Alpha nhưng resource Beta. | Deny; tenant-scoped repository predicate. |
| 68 | Tenant | Client spoofs `X-Tenant-ID=beta`. | Header cannot override verified tenant. |
| 69 | Tenant | Membership Alpha revoked. | Deny within policy freshness SLO. |
| 70 | Tenant | Correct tenant but private document. | ACL denial, no data leak. |
| 71 | Method | `@EnableMethodSecurity` không bật. | Test detects missing AOP enforcement. |
| 72 | Method | Real service proxied through Spring. | `@PreAuthorize` evaluated. |
| 73 | Method | Service mocked entirely. | Không dùng làm bằng chứng real method security. |
| 74 | Method | Self-invocation bypass. | Regression test detects internal call path. |
| 75 | Method | Service method throws AccessDenied. | 403/safe 404, no side effects. |
| 76 | CSRF | Cookie-auth POST thiếu CSRF. | 403 for CSRF reason, không gán scope. |
| 77 | CSRF | Cookie-auth POST có `csrf()`. | Pass CSRF, test riêng authz. |
| 78 | CSRF | Stateless Bearer-only POST. | CSRF policy đúng architecture, không hidden bypass. |
| 79 | CORS | Allowed preflight OPTIONS. | CORS headers/filters đúng policy. |
| 80 | CORS | Disallowed origin. | No cross-origin access per policy. |
| 81 | Cache | L1 valid positive snapshot reused. | Full validation, AS calls suppressed as designed. |
| 82 | Cache | L1/L2 entry `cacheNotAfter` passed. | No usable cache hit. |
| 83 | Cache | Token exp trước cache deadline. | Token expiration wins. |
| 84 | Cache | L2→L1 promotion resets TTL. | Test fails: fixed deadline invariant. |
| 85 | Cache | AS confirmed inactive after positive cache. | Invalidate/tombstone, reject. |
| 86 | Cache | AS 401/429/5xx negative-cached. | Regression catches incorrect classification. |
| 87 | Cache | Stale active response arrives after revoke. | Version/fencing blocks resurrection. |
| 88 | Cache | Random invalid token spray. | Negative cache bounded, AS rate limited. |
| 89 | Cache | Multiple concurrent requests same token miss. | Single-flight call count expected. |
| 90 | Cache | Circuit breaker open suppresses AS calls. | No fake cache hit or principal. |
| 91 | Client | 401 invalid_token triggers bounded refresh. | At most one coordinated refresh/retry. |
| 92 | Client | 403 insufficient_scope triggers refresh storm. | Regression catches bug; permission workflow. |
| 93 | Client | 400 malformed Bearer treated as expired. | No inappropriate refresh. |
| 94 | Client | Retry POST after lost response. | No duplicate business mutation without idempotency. |
| 95 | Bound | DPoP token missing proof. | Reject per DPoP profile, no Bearer downgrade. |
| 96 | Bound | DPoP proof replayed `jti`. | Deny proof, no global false revoke assumption. |
| 97 | Bound | mTLS-bound token no matching client cert. | Deny; separate real TLS tests required. |
| 98 | Privacy | HTTP error contains raw token/Client secret. | Redaction test fails deployment. |
| 99 | E2E | Issue → introspect → revoke → deny across RS. | Revocation SLO, no stale accept. |
| 100 | E2E | AS outage → fail closed → recovery. | No fake inactive negative cache, correct authn restored. |

### 41.1. Đừng biến 100 dòng thành 100 tests giòn

Nhóm bằng `@ParameterizedTest` với expected errors/roles khi hợp lý, tạo reusable fixtures. Tuy nhiên giữ tests độc lập cho HTTP protocol parsing, AS dependency, method security, cache races vì chúng đi qua integration layers khác nhau.

### 41.2. Assertions cần bao phủ cả bảo mật và side effects

Một denial test tối thiểu:
- HTTP status và Bearer challenge nếu thích hợp.
- Principal không được tạo từ invalid token.
- Introspector calls đúng số lần; AS/HTTP mock calls đúng nơi.
- Không có DB mutations/downstream calls/events trái phép.
- Không có raw tokens/RS secret/PII trong response/logs/metrics.
- TTL/revoke state không bị ghi sai.

### 41.3. MockMvc không chứng minh gateway và TLS

Cases cần physical HTTP/TLS/proxy nên đánh nhãn **E2E/embedded-server**, không giả rằng `MockMvc` là network test.

## 42. Case study A — `opaqueToken()` xanh, production `introspection-uri` sai

### 42.1. Tình huống

Một nhóm Spring Boot chỉ có tests:

```java
mockMvc.perform(get("/api/documents/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_documents:read")
        )))
    .andExpect(status().isOk());
```

Sau khi deploy, mọi request real Bearer nhận 401/500 vì RS trỏ `introspection-uri` tới path không tồn tại hoặc gửi sai Client secret.

### 42.2. Vì sao tests không bắt lỗi?

`opaqueToken()` inject mock authenticated principal. It does not call AS, does not use `client-id`/`client-secret` and does not parse HTTP `active`. Tests chỉ chứng minh route authorization trong test context.

### 42.3. Sửa theo từng test layer

- Giữ `opaqueToken()` tests để kiểm scopes/role/ACL nhanh.
- Thêm raw Bearer + mocked introspector tests để chứng minh filter/provider wiring.
- Thêm raw Bearer + fake AS HTTP tests cho URI, Client authentication, form body và response parser.
- Bổ sung deployment smoke test tới AS health/introspection test tenant với synthetic token nếu policy cho phép.
- Giữ production secret trong secret manager, không commit vào test.

### 42.4. Bài học

**“Mock principal được phép” không đồng nghĩa “opaque token introspection hoạt động”.** Tên test và coverage report phải phản ánh ranh giới này.

## 43. Case study B — `@AutoConfigureMockMvc(addFilters=false)` che route public

### 43.1. Tình huống

Developer viết:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = false)
class DocumentsTest {
    // GET /api/documents/42 without token -> 200
}
```

Cả controller tests pass; Spring Security deployment thực có `@Order` sai và một route mới `/api/v2/documents/**` rơi vào `permitAll`.

### 43.2. Root cause

Tests đã cố tình bỏ tất cả filters. Chúng không kiểm authentication, scopes, Bearer challenge, CSRF, request matcher order, hoặc `SecurityFilterChain` selection.

### 43.3. Sửa

- Test security dùng `@AutoConfigureMockMvc` mặc định có filters.
- Assert no-token protected request 401, wrong scope 403, correct scope 200.
- Test mọi route/method/API version và fallback deny.
- Nếu controller-only tests cần `addFilters=false`, đặt tên rõ `ControllerSerializationTest`, **không tính làm security evidence**.

### 43.4. Bài học

**MockMvc có thể tích hợp Spring Security; bạn phải thật sự bật và kiểm filter chain.**

## 44. Case study C — Test wrong audience dùng `opaqueToken()` và vẫn được 200

### 44.1. Tình huống

Team muốn chứng minh Billing token bị Documents API từ chối:

```java
mockMvc.perform(get("/api/documents/42")
    .with(opaqueToken()
        .attributes(a ->
            a.put("aud", "https://billing-api.example.com"))
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_documents:read"
        ))))
    .andExpect(status().isOk());
```

Một người thấy test pass và cho rằng app chấp nhận wrong audience nên đổi thêm scope.

### 44.2. Điều test thực sự làm

Nó tạo authentication context giả; validator audience trong `OpaqueTokenIntrospector` có thể không được gọi. Vì vậy 200 **không tự chứng minh** production validator có bug, cũng **không chứng minh** validator an toàn.

### 44.3. Sửa

Unit test `AudienceCheckingIntrospector` bằng principal có `aud=billing-api`, assert reject. Sau đó raw Bearer integration test với actual validator bean và fake AS trả active=true wrong aud, expect 401/deny theo policy. Giữ 403 cho token valid but insufficient scope.

### 44.4. Bài học

**Những constraints được validate trước khi tạo principal cần test qua đường tạo principal thật.**

## 45. Case study D — AS HTTP 401 bị nhầm token revoked

### 45.1. Tình huống

Authorization Server rotate RS client secret. Fake AS integration test duy nhất chỉ có `active=false`, thiếu case AS 401 caller auth. Trong production, custom introspector:

```java
// PHẢN VÍ DỤ: mọi 401 AS bị biến thành token inactive.
if (asResponse.statusCode() == 401) {
    return inactivePrincipalOrNegativeCacheEntry();
}
```

Các access tokens hợp lệ bị negative-cache là revoked, Client liên tục refresh.

### 45.2. Root cause

Đã trộn **RS→AS caller authentication** với **Client→RS token status**. `HTTP 200 {"active":false}` mới là một introspection state response hợp lệ.

### 45.3. Sửa

Test ba độc lập:
- Fake AS HTTP 200 active=false → RS 401 invalid_token.
- Fake AS HTTP 401 caller → dependency/config failure, không ghi negative cache.
- Fake AS HTTP 503/timeout → fail closed, bounded policy.

Kiểm recovery sau secret rotation không bị negative entries sai cản trở.

### 45.4. Bài học

**HTTP status giống nhau trên hai hops không có nghĩa cùng sự kiện.**

## 46. Case study E — Spring Method Security không được bật trong test slice

### 46.1. Tình huống

Service:

```java
@PreAuthorize("@tenantPolicy.canRead(authentication, #tenantId, #docId)")
public DocumentDto read(
    String tenantId, String docId
) { ... }
```

`@WebMvcTest` import controller nhưng không bật method security/không nạp real service proxy, chỉ mock service trả document. Token Alpha có `documents:read` lấy được document Beta trong production vì một đường gọi nội bộ không đi qua tenant policy như dự định.

### 46.2. Root cause

Controller slice test kiểm HTTP route, không kiểm `@PreAuthorize` trên service thật; security annotations không được intercept trong context test hoặc self-invocation bypass.

### 46.3. Sửa

- Test `@EnableMethodSecurity` và service bean/proxy trong integration context.
- Dùng fake repository nhưng **real tenant policy and service**.
- Test Alpha token + Beta document ID bị deny dù route scope đủ.
- Assert repository query tenant predicate và zero unauthorized side effects.
- Test self-invocation/async execution paths.

### 46.4. Bài học

**Service method authorization chỉ được chứng minh khi actual advised method chạy qua Spring proxy trong test.**

## 47. Case study F — POST 403 do CSRF nhưng nhóm tưởng scope bảo vệ tốt

### 47.1. Tình huống

Security configuration còn CSRF enabled. Test:

```java
mockMvc.perform(post("/api/documents")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_documents:read")
    )))
    .andExpect(status().isForbidden());
```

Test xanh, nhưng một request mang write scope cũng 403 do CSRF, còn một đường production khác bypass CSRF có policy scope bị lỏng.

### 47.2. Root cause

Test chỉ kiểm HTTP status, không biết **filter nào** deny. Nó không chứng minh route yêu cầu `documents:write`.

### 47.3. Sửa

Nếu kiến trúc là cookie-auth với CSRF, đưa `.with(csrf())` trong scope tests; chạy riêng CSRF negative tests. Nếu API thật stateless Bearer-only, cấu hình CSRF theo kiến trúc và test tương ứng. Verify service interactions và authority variants.

### 47.4. Bài học

**403 đúng chưa chắc do điều kiện authorization bạn đang muốn test.**

## 48. Case study G — Cache hết hạn nhưng mock principal vẫn 200

### 48.1. Tình huống

Team muốn test token hết hạn:

```java
mockMvc.perform(get("/api/documents/42")
    .with(opaqueToken()
        .attributes(a -> a.put("exp", 1L))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_documents:read")
        )))
    .andExpect(status().isOk());
```

Một reviewer thấy test xanh và bảo “Spring bỏ qua `exp`”. Trong production custom introspector thực có expiry guard, nhưng có thể cache TTL bug chưa được test.

### 48.2. Vấn đề

`opaqueToken()` inject authentication sau validation, không hứa tự kiểm `exp`. Test trên không nằm ở tầng token expiry validation.

### 48.3. Sửa

- Unit test validator/cache fixed deadline bằng fake `Clock`.
- Raw Bearer + fake AS `exp` trong quá khứ.
- Revocation end-to-end synthetic tests.
- Assert TTL không reset khi L2→L1 promotion.
- Check in-flight stale write không override tombstone.

### 48.4. Bài học

**Expiry/revocation của credential phải được test ở nơi phát sinh verified authentication state, không ở fake principal đã authenticated.**

## 49. Case study H — Token sender-bound được chấp nhận vì test chỉ dùng Bearer mock

### 49.1. Tình huống

AS phát DPoP-bound access token. Resource Server muốn kiểm DPoP proof mỗi request, nhưng một code path chỉ dùng cached introspection principal. Toàn bộ tests dùng `with(opaqueToken())` nên không test proof header, `ath` hay replayed `jti`.

### 49.2. Rủi ro

Một attacker có raw token có thể replay mà không sở hữu DPoP private key. Với mTLS-bound token, Client certificate binding cũng có thể bị bỏ khi gateway forwarding sai.

### 49.3. Sửa

- Unit tests cho DPoP proof parser, signature, `htm`/`htu`/`ath`/`jti`/nonce.
- Raw HTTP integration với DPoP-auth flow đã cấu hình.
- Embedded-server/gateway TLS tests cho certificate forwarding/trust.
- Negative cases thiếu proof, wrong method/URI, replay và wrong cert.
- Không downgrade token sender-bound sang ordinary Bearer vì thiếu proof.

### 49.4. Bài học

**Mock principal chỉ chứng minh quyền khi đã authenticated; sender proof là một bằng chứng độc lập của request hiện tại.**

## 50. Runbook khi MockMvc security tests xanh nhưng production lỗi

### Bước 1 — Xác định câu hỏi mà từng test thực sự trả lời

Phân loại test theo `mock principal authorization`, `raw Bearer + mocked introspector`, `raw Bearer + HTTP fake AS`, `E2E/proxy/TLS`. Nếu báo cáo chỉ có `opaqueToken()` tests, chưa thể tuyên bố real introspection đã được kiểm.

### Bước 2 — Kiểm security filters trong test context

Tìm `@AutoConfigureMockMvc(addFilters=false)`, `standaloneSetup`, missing `springSecurity()`, `@WithMockUser` global, mock `SecurityFilterChain` hoặc test profile `permitAll`. Chạy no-token GET test; protected route phải reject.

### Bước 3 — Kiểm đường Bearer raw header

Gửi `Authorization: Bearer synthetic-valid` qua MockMvc. Verify `OpaqueTokenIntrospector.introspect("synthetic-valid")` được gọi. Nếu không, xem request matcher, filter chain order và authentication manager.

### Bước 4 — Kiểm đúng bean introspector được dùng

Nếu production có custom `OpaqueTokenIntrospector`, Boot properties có thể không ảnh hưởng nó. Kiểm bean wiring/mocked decorator vs delegate; không giả định có default auto-configuration khi custom bean tồn tại.

### Bước 5 — So AS HTTP status với RS HTTP status

Fake AS `HTTP 200 {"active":false}` phải dẫn tới RS credential rejection. AS HTTP 401 caller credential không phải user token expired. AS 429/503/timeout không được negative-cache như inactive.

### Bước 6 — Kiểm scope authority mapper

AS scope `documents:read` có thành `SCOPE_documents:read` không? Custom mapper/claim parser có vô tình cấp `ROLE_ADMIN` hoặc hợp scope của tenants không? Test READ/WRITE và exact matching.

### Bước 7 — Kiểm issuer/audience/token type

AS active=true chưa đủ. Gửi wrong audience/wrong issuer/refresh token synthetic, verify validator deny; không dựa vào test `opaqueToken()` đã inject principal.

### Bước 8 — Kiểm tenant/object ACL

Test token Alpha ở Beta, Beta document ID trên Alpha path, membership removal, object owner/private ACL. Verify repository tenant predicate, không chỉ HTTP status.

### Bước 9 — Kiểm `@EnableMethodSecurity` và proxies

Nếu method policy là `@PreAuthorize`, chắc chắn test context có bean thật/proxy và gọi qua Spring. `@MockitoBean` service có thể che nội bộ method security.

### Bước 10 — Phân biệt CSRF/CORS

POST 403 có thể do CSRF trước scope. CORS preflight OPTIONS bị 401 có thể khiến browser không gọi API thật; test theo đúng stateless Bearer/cookie architecture.

### Bước 11 — Kiểm cache, expiry, revocation

Cache snapshots cần fixed deadline dưới token `exp` và revocation budget; tombstone phải thắng stale active writes. Test fake Clock/AS revocation/concurrency, không chỉ add `exp` attribute trong `opaqueToken()`.

### Bước 12 — Kiểm AS outage mapping

Nếu AS timeout, RS phải fail closed, không tạo principal hoặc negative-cache token là revoked. Nếu contract muốn 503, kiểm failure translation nằm trong authentication filter/provider path chứ không chỉ MVC ControllerAdvice.

### Bước 13 — Kiểm Client refresh/retry

Client 401 invalid_token có thể refresh bounded; 403 insufficient_scope không phải auto-refresh. Với refresh rotation cần single-flight, với POST idempotency cần tránh duplicate side effects.

### Bước 14 — Kiểm proxy, TLS và network ngoài MockMvc

Nếu backend test xanh nhưng browser/proxy production không gửi Authorization header, cần embedded-server/gateway E2E, certificate forwarding/mTLS và CORS tests. MockMvc không mô phỏng physical network.

### Bước 15 — Kiểm secrets/log privacy

Không in raw token, RS Client secret, full introspection response, subject/tenant PII. Fake AS request journals/test failures cần redaction nếu test fixture có dữ liệu nhạy cảm.

### Bước 16 — Ghi regression và phân lớp lại bộ test

Thêm negative case tái hiện, đặt tên theo ranh giới kiểm thử, đánh dấu owner/version/dependency. CI fast tests + HTTP wire contract tests + selected E2E/chaos; không bỏ qua security assertions để “fix flaky test”.

## 51. Checklist code review và test review

### 51.1. Test setup và framework

1. `spring-security-test` có cùng major/minor compatible với Spring Security app?
2. `@SpringBootTest`/`@WebMvcTest` có đúng scope của test?
3. MockMvc có Spring Security filter chain thực sự được register?
4. Không dùng `addFilters=false` để chứng minh Bearer authentication?
5. Không dùng `standaloneSetup` thiếu Spring Security integration làm security evidence?
6. Có negative test protected route không token?
7. Có test scope đúng và scope sai trên cùng route?
8. Có test `denyAll` fallback cho unknown methods/routes?
9. Nếu nhiều `SecurityFilterChain`, có test `@Order`/`securityMatcher`?
10. `@EnableMethodSecurity` có được load khi cần?
11. Test `@PreAuthorize` có chạy real proxied service, không chỉ mocked service?
12. Không có `@WithMockUser`/`@WithSecurityContext` vô tình gắn global principal?
13. `@MockitoBean` vs `@MockBean` tương thích dependency version?
14. Cache/mock reset giữa tests; parallel tests deterministic?
15. Test code không phụ thuộc test ordering/real clock sleeps?

### 51.2. Mock principal và scope authorization

16. `opaqueToken()` được mô tả rõ là mock authentication, không AS introspection?
17. Authorities được set tường minh để match `SCOPE_...`?
18. Test không chỉ sửa `scope` attribute rồi giả authorities tự cập nhật?
19. Có test `ROLE_` vs `SCOPE_` không bị nhầm?
20. Có test token read không thể write/delete?
21. Tenant ID/subject/client ID trong principal là synthetic, đúng semantics?
22. Có object ACL/ownership negative tests dù scope đúng?
23. Có test Client Credentials không mặc định user `sub`?
24. Không coi mock `exp` attribute là expiry validation?
25. Test controller trả 200 có stub service/document thật sự hợp lệ?

### 51.3. Raw bearer/introspection HTTP

26. Có raw `Authorization: Bearer T` tests đi qua real filter/provider?
27. Có verify `OpaqueTokenIntrospector` được gọi với synthetic T?
28. Có fake AS HTTP wire test cho form-urlencoded `token` và RS caller auth?
29. Có test AS `HTTP 200 {"active":false}` → RS 401?
30. Có test AS `HTTP 200 {"active":true}` → scope mapping?
31. Có test AS HTTP 401/403 caller auth ≠ user token inactive?
32. Có test AS HTTP 429/503/timeout fail-closed?
33. Có strict parser test `active` String/missing/null?
34. AS introspection endpoint URI có trusted config, không Client-controlled?
35. Có test no untrusted redirects/token exfiltration?
36. Có test wrong issuer/audience/type?
37. Có verify HTTP status + `WWW-Authenticate` cho 401/403?
38. Không dùng test AS fake HTTP để tuyên bố đã kiểm production TLS?
39. Có test malformed/multiple Bearer mechanisms và header size?
40. Có phân biệt RS HTTP 401 với AS HTTP 401 trong observability?

### 51.4. Lifecycle, cache và resilience

41. Token expiry `now >= exp` có được kiểm bằng fake Clock?
42. Cached snapshot có absolute `cacheNotAfter` không bị reset?
43. Known revoke/tombstone thắng cached `active=true`?
44. Stale in-flight active write sau revoke có bị fencing?
45. Negative cache chỉ lưu AS confirmed inactive, không AS outage?
46. Cache key/trust policy có issuer/audience/tenant context phù hợp?
47. Có kiểm AS call count/negative cache admission/single-flight?
48. Critical routes có fresh-only policy nếu cần?
49. AS outage cache miss có fail closed và không tạo principal?
50. Có revocation SLO test trên nhiều RS nodes/regions khi cần?

### 51.5. Browser, sender proof, vận hành

51. CSRF tests tách riêng scope tests theo cookie/Bearer architecture?
52. CORS preflight được test cho allowed/disallowed origins?
53. Có embedded-server/proxy test cho Authorization header forwarding?
54. Với DPoP/mTLS, có test proof/certificate request-specific riêng?
55. Không downgrade sender-bound token thành ordinary Bearer khi proof thiếu?
56. Client 401 refresh có bounded retry và single-flight?
57. Client 403 insufficient_scope không refresh vô hạn?
58. Không retry business writes khi chưa có idempotency guarantees?
59. Test fake tokens không nằm trong production log/metric labels?
60. CI có phân tầng fast/contract/E2E và báo cáo coverage đúng sự thật?

### 51.6. Quy tắc chấp nhận bài test

**Không đánh dấu PASS chỉ vì “expected status code đúng”.** Hãy kiểm xem:

- Status có do đúng security control phát ra không?
- Principal có được tạo từ verified evidence hay mock?
- Controller/service/DB có thực hiện operation bị cấm không?
- Expected AS/introspector call path có thật sự được dùng?
- Tokens/credentials có bị tiết lộ trong response hoặc logs không?

## 52. Câu hỏi tự kiểm tra và đáp án

**1. `opaqueToken()` có gửi HTTP request tới Authorization Server không?**  
Không. Nó tạo mock authentication cho MockMvc, không gọi AS introspection.

**2. Vì sao test `with(opaqueToken())` vẫn xanh khi `introspection-uri` production sai?**  
Vì test inject principal, bỏ qua AS transport, Client auth và JSON parser.

**3. Làm thế nào chứng minh `BearerTokenAuthenticationFilter` nhận raw header?**  
Gửi `Authorization: Bearer synthetic-token` qua MockMvc full filter chain, verify introspector được gọi với token đó.

**4. Mocked introspector có kiểm HTTP Basic caller authentication tới AS không?**  
Không. Cần real HTTP introspector trỏ fake AS hoặc HTTP integration suite.

**5. `@WebMvcTest` phù hợp điều gì?**  
Fast controller/MVC slice với imported security config và mocked collaborators; không tương đương full application context.

**6. `@SpringBootTest` + `@AutoConfigureMockMvc` phù hợp điều gì?**  
Kiểm real security filters/provider wiring, multi-bean integration và raw Bearer request path.

**7. `addFilters=false` có hợp để chứng minh authentication không?**  
Không, vì loại bỏ filters.

**8. `standaloneSetup` có tự chạy full security filters không?**  
Không mặc định; cần cấu hình security integration hoặc dùng webAppContextSetup + `springSecurity()`.

**9. `scope=documents:read` thường thành authority nào?**  
`SCOPE_documents:read`, tùy custom mapper; không dùng `ROLE_documents:read` nếu policy không yêu cầu.

**10. Chỉ thay principal attribute `scope` có chắc thay authorities không?**  
Không. Đặt `opaqueToken().authorities(...)` tường minh và test actual mapper riêng.

**11. Vì sao `@WithMockUser` không thay `opaqueToken()`?**  
Nó giả user authentication khác OAuth2 opaque bearer principal.

**12. Token thiếu ở protected GET mong status gì?**  
Thường 401 Bearer challenge, không tự kèm `invalid_token` khi không có credentials.

**13. Token active chỉ scope read, gọi POST write?**  
Thông thường 403 `insufficient_scope`, nếu CSRF/other policy không phải lý do denial trước đó.

**14. Vì sao 403 đơn lẻ chưa đủ chứng minh scope policy?**  
CSRF, object ACL và method authorization cũng có thể trả 403. Kiểm lý do, fixture và zero side effects.

**15. AS HTTP 200 `{"active":false}` có phải authentication success?**  
Không. HTTP success của introspection không phải token active. RS từ chối.

**16. AS HTTP 401 có nghĩa user access token expired?**  
Không. Có thể RS Client credentials/permissions sai; không negative-cache token.

**17. AS timeout mà cache miss có được cho principal giả không?**  
Không. Fail closed, dùng availability mapping được cấu hình.

**18. AS HTTP 200 `"active":"true"` có thể coi active=true không?**  
Không theo strict RFC 7662 Boolean contract; test malformed JSON.

**19. Vì sao JWT parser không được dùng để đọc opaque token?**  
Opaque handle không bắt buộc có JWT structure, nên RS thường introspect qua AS.

**20. Đặt `exp` quá hạn trong `opaqueToken()` có khiến filter reject tự động không?**  
Không bảo đảm, vì principal đã được giả lập sau validation; test validator/caching riêng.

**21. Vì sao wrong audience phải được test tại introspector?**  
`opaqueToken()` có thể bypass audience verification trước khi tạo principal.

**22. `@PreAuthorize` có thể bị bỏ qua khi service bị mock không?**  
Có. Test real proxied service/method security trong context được bật `@EnableMethodSecurity`.

**23. MockMvc có kiểm mTLS handshake thật không?**  
Không. Cần embedded-server/proxy/TLS tests riêng.

**24. `opaqueToken()` có tự kiểm DPoP proof mỗi request không?**  
Không. DPoP/mTLS sender constraint có tầng kiểm riêng.

**25. Vì sao phải assert business side effects bằng 0 khi bị deny?**  
Một endpoint có thể đã ghi dữ liệu trước khi trả lỗi; status 403 không đảm bảo không có mutation.

**26. Client nên refresh mọi 401 vô hạn?**  
Không. Dựa trên Bearer challenge/grant policy, giới hạn retry và single-flight refresh rotation.

**27. 403 insufficient_scope có tự hết khi refresh token không?**  
Không. Cần authorize/consent/role policy phù hợp; refresh không tự nâng scope.

**28. Cache hit cao có chứng minh revocation an toàn không?**  
Không. Cần SLO, tombstone, fixed expiry và synthetic revoke probes.

**29. Fake AS nhận 0 HTTP calls dù RS 200 trong raw-header test thì sao?**  
Kiểm wrong bean/mock/cache/filter bypass. Test chưa chứng minh HTTP contract.

**30. Quy tắc quan trọng nhất khi test MockMvc Bearer là gì?**  
**Tuyên bố chính xác security boundary nào được giả lập và boundary nào đã thực sự được kiểm.**

## 53. Bài thực hành theo mức độ

### 53.1. Lab A — Scope tests bằng `opaqueToken()`

Tạo GET/POST Documents API có `SCOPE_documents:read/write`. Test read allowed, write missing scope denied, no token denied. Assert service no-interaction khi fail.

### 53.2. Lab B — Raw Bearer và mocked introspector

Dùng `@SpringBootTest`/`@AutoConfigureMockMvc`, mock `OpaqueTokenIntrospector` trả `DefaultOAuth2AuthenticatedPrincipal` cho synthetic token. Gửi raw `Authorization`, verify token được đưa vào `introspect` đúng.

### 53.3. Lab C — AS inactive và AS caller HTTP 401

Dùng fake AS: `HTTP 200 {"active":false}` cho synthetic inactive, HTTP 401 cho sai RS Client secret. Test hai error classes khác nhau; không negative-cache caller auth failure.

### 53.4. Lab D — Bearer challenge

Test missing token, invalid token, insufficient scope. Assert `WWW-Authenticate` và status theo RFC6750/config. Error description không chứa token hoặc PII.

### 53.5. Lab E — Audience validator

Viết `AudienceCheckingIntrospector`; test wrong aud trong unit, sau đó raw Bearer với fake AS active=true wrong aud và real decorator bean. Không lấy test `opaqueToken()` làm bằng chứng validator được gọi.

### 53.6. Lab F — Cross-tenant object authorization

Principal Alpha scope read, document Beta ID được truyền vào Alpha route. Assert 403/safe 404, database query tenant-scoped và no data leakage.

### 53.7. Lab G — Method security proxy

`@PreAuthorize` trên service, bật `@EnableMethodSecurity`, gọi real bean qua Spring proxy. Test quyền thiếu với real service và fake repository, không mock chính service cần validate.

### 53.8. Lab H — CSRF vs scope

Với CSRF enabled, POST có write scope nhưng thiếu CSRF có thể 403. Thêm `.with(csrf())` để chứng minh scope policy riêng; giữ CSRF enabled nếu architecture dùng cookie auth.

### 53.9. Lab I — Expiry/revoke cache

Dùng injected `Clock`, kiểm `now>=exp`, `now>=cacheNotAfter`, revocation tombstone và stale in-flight response. Không gia hạn cache deadline sau AS timeout.

### 53.10. Lab J — WireMock HTTP contract

Fake AS trả `active=true`, `active=false`, malformed, AS 401, 429, 503. Assert form-urlencoded body, Basic caller credentials, bounded HTTP attempts và error classification.

### 53.11. Lab K — DPoP/mTLS

Kiểm proof-missing, wrong `ath`/`htm`/`htu`, replayed `jti`/nonce và wrong client certificate. Không coi mock principal `opaqueToken()` là sender proof test.

### 53.12. Lab L — CI coverage theo trust boundary

PR fast suite: `opaqueToken()` + raw-header mocked introspector. Security-module suite: fake AS HTTP contract. Release suite: embedded-server/proxy/TLS/revocation concurrency và privacy scans. Báo cáo **đường nào thật, đường nào mock**.

## 54. Tài liệu tham khảo

- [Spring Security Reference — Testing OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, `jwt()` và authorities/attributes.
- [Spring Security Reference — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): `springSecurity()` và MockMvc integration.
- [Spring Security Reference — Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector` và Resource Server.
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer request processing.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain` và filters.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): scope/route policy.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`/`@PreAuthorize`.
- [Spring Boot Reference — Testing Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, `@WebMvcTest`/MockMvc.
- [Spring Framework — Test Bean Overrides](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html): `@MockitoBean` và test beans.
- [WireMock Documentation](https://wiremock.org/docs/): HTTP stubs, verification, dynamic ports.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Boolean `active`, optional metadata và caller authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `WWW-Authenticate`, `invalid_request`/`invalid_token`/`insufficient_scope`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope, grants, AS/RS/Client.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke/propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience constraints.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT comparison.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): security, refresh rotation and access-token constraints.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof/replay.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object/tenant isolation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, default deny.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): token and PII redaction.

**Giới hạn:** Các snippets/metric names dùng làm tài liệu học và test fixtures; không phải implementation đã compile trên repository này. API constructors, `@MockitoBean`, WireMock class/HTTP mapping và Spring versions cần được kiểm trên dependency thực. `opaqueToken()` không tự phát sinh AS HTTP introspection, expiry/revocation, DPoP proof hoặc TLS validation.

## 55. Kết luận: MockMvc phải chứng minh đúng phần của Bearer security

Để kiểm thử một Spring Security Resource Server dùng **OAuth 2.0 opaque access token**:

1. **Fast authorization suite:** `with(opaqueToken())` giả lập verified principal, khai báo exact `SCOPE_...` authorities và attributes, kiểm route, method security, tenant/object ACL.
2. **Raw Bearer suite:** Gửi `Authorization: Bearer T` qua real `SecurityFilterChain` và mocked `OpaqueTokenIntrospector`, kiểm parser/filter/provider, authenticated principal, HTTP 401/403/`WWW-Authenticate`.
3. **AS HTTP contract suite:** Trỏ actual introspector/HTTP client tới fake AS, kiểm POST form, RS caller credential, `active=true/false`, malformed JSON, AS 401/429/5xx/timeout và fail-closed.
4. **Lifecycle suite:** Fake Clock, `exp`, immutable cache TTL, revoke/tombstones, stale-write fencing, single-flight, AS outage/recovery và revocation SLO.
5. **External trust-boundary suite:** Embedded-server/browser/gateway/TLS/mTLS/DPoP tests, vì MockMvc in-process không thay kiểm network/proxy/security edge thực.
6. **Assert nhiều hơn status:** Kiểm nguyên nhân denial, introspector calls, authority/tenant/object policy và **không có business side effects** khi bị chặn.
7. **Trung thực về coverage:** Đặt tên tests theo mock vs real path; không bỏ filters, không dùng production secrets và không đồng nhất `opaqueToken()` test với introspection validation.

**Một bộ MockMvc tốt không chỉ chứng minh “request có principal giả được 200”. Nó phải phối hợp với raw Bearer và AS contract tests để bảo đảm access token chỉ được chấp nhận khi có bằng chứng xác minh đáng tin, và mọi request thiếu quyền hoặc không thể xác minh đều bị từ chối an toàn.**
