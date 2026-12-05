# AuthenticationManager trong Spring Security khi xác minh opaque access token

Trong chương **Spring Security** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài **AuthenticationManager** giải thích trung tâm điều phối xác thực của Spring Security và cách sử dụng nó để bảo vệ một **Resource Server (RS)** nhận **opaque access token** trong OAuth 2.0. Mục tiêu là hiểu rõ **lớp nào nhận bearer credential, lớp nào gọi Authorization Server (AS) để introspect, lớp nào xây principal, lớp nào quyết định quyền**, cũng như cách tùy biến, kiểm thử và xử lý lỗi an toàn.

Bối cảnh module: opaque access token không phải JWT mà RS có thể mặc nhiên giải mã/kiểm chữ ký. AS giữ trạng thái token, quản lý **scope, audience, expiry, revocation, client/grant state**; RS thường xác minh thông qua **RFC 7662 Token Introspection**, có thể cache metadata trong phạm vi cho phép, và phải xử lý lỗi AS mà **không fail-open**.

**Lưu ý về phiên bản:** ví dụ Java ở đây sử dụng **phong cách cấu hình bean `SecurityFilterChain` và DSL Servlet phổ biến trong Spring Security 6.x**. Các tên lớp/API, sự hiện diện của implementation introspector và DSL có thể thay đổi giữa Spring Security/Spring Boot versions; hãy đối chiếu Javadoc của **phiên bản dự án thực tế** trước khi dùng production. Bài không giả định một phiên bản Spring Security mới nhất cụ thể.

**Sau bài học, bạn có thể:**

1. Định nghĩa chính xác vai trò của `AuthenticationManager` và phân biệt nó với AS, `AuthenticationProvider`, `OpaqueTokenIntrospector`, `SecurityContext`.
2. Theo dõi request từ `Authorization: Bearer ...` qua filter, manager, provider và introspection đến authorization.
3. Cấu hình Spring Boot + Spring Security OAuth2 Resource Server dùng opaque token.
4. Giải thích `ProviderManager` lựa chọn provider bằng `supports(...)` và trả một `Authentication` đã xác thực.
5. Kiểm tra issuer, audience, scope, expiry, revocation và metadata binding mà không lẫn xác thực với phân quyền.
6. Biết khi nào cần custom `OpaqueTokenIntrospector`, `AuthenticationProvider` hoặc `AuthenticationManagerResolver`, và rủi ro khi tự viết chúng.
7. Phân biệt token inactive, scope thiếu, AS outage, rate limiting và phản hồi HTTP 401/403/429/503.
8. Tổ chức unit, integration, MockMvc và fault-injection tests cho manager/filter/AS.
9. Áp dụng quy tắc cache TTL, redaction, multi-issuer routing, metrics và least privilege.

---

## 1. AuthenticationManager là gì?

`AuthenticationManager` là **giao diện điều phối xác thực** của Spring Security. Phương thức cốt lõi có dạng:

```java
package org.springframework.security.authentication;

public interface AuthenticationManager {
    Authentication authenticate(Authentication authentication)
        throws AuthenticationException;
}
```

Đây là **hình dạng API để hiểu khái niệm**, không phải bản sao toàn bộ source của framework.

- **Đầu vào:** một đối tượng `Authentication` mô tả credential/principal **chưa được chứng minh**; ví dụ một `BearerTokenAuthenticationToken` chứa raw bearer token.
- **Đầu ra thành công:** một `Authentication` biểu thị identity, attributes và authorities đã được chứng minh theo provider.
- **Thất bại:** ném `AuthenticationException` hoặc các lỗi thích hợp trong đường xác thực; không trả “authenticated=true” theo suy đoán.
- **Không phải nhiệm vụ mặc định:** quyết định người dùng có được đọc `order_id=123` hay không. Đó là **authorization** ở filter/handler/service/business layer.

### 1.1. Spring AuthenticationManager không phải OAuth Authorization Server

Hai thành phần có chữ “Authentication” nhưng ở hai trust boundaries khác nhau:

| Thành phần | Nơi chạy | Công việc |
| --- | --- | --- |
| **Spring `AuthenticationManager`** | Trong ứng dụng RS hoặc ứng dụng Spring cần xác thực | Điều phối xác minh credential của **request đang nhận** |
| **OAuth Authorization Server** | AS riêng hoặc cùng deployment theo kiến trúc | Phát hành token, quản lý grant/client/token state, phục vụ introspection/revocation |
| **`AuthenticationProvider`** | Trong Spring Security | Thực thi một cách xác thực cho loại `Authentication` cụ thể |
| **`OpaqueTokenIntrospector`** | Adapter phía RS | Hỏi AS về opaque token và chuyển metadata sang `OAuth2AuthenticatedPrincipal` |
| **`AuthorizationManager` / request authorization** | RS/Spring Security | Đánh giá authority/scope/role/policy cho route hoặc method |
| **Business object authorization** | Service/handler/domain | Kiểm tra principal có quyền trên resource/tenant cụ thể |

**Không gửi raw token trực tiếp vào một API “AuthenticationManager” của AS trên mạng.** `AuthenticationManager` là Java interface nội bộ ứng dụng Spring; HTTP introspection endpoint mới là giao diện AS–RS.

## 2. Kiến trúc request xác minh opaque token

```mermaid
flowchart TD
    C["OAuth Client"] -->|"Authorization: Bearer T"| F["BearerTokenAuthenticationFilter"]
    F --> RES["BearerTokenResolver"]
    RES --> TOK["BearerTokenAuthenticationToken - chưa xác thực"]
    TOK --> AM["AuthenticationManager / ProviderManager"]
    AM --> OP["OpaqueTokenAuthenticationProvider"]
    OP --> OTI["OpaqueTokenIntrospector"]
    OTI -->|"POST token=T + caller auth"| AS["Authorization Server / RFC 7662"]
    AS --> STORE[("Token / Grant State")]
    STORE --> AS
    AS -->|"active, scope, aud, exp, cnf..."| OTI
    OTI --> PRINCIPAL["OAuth2AuthenticatedPrincipal"]
    PRINCIPAL --> OP
    OP --> AUTH["BearerTokenAuthentication - đã xác thực"]
    AUTH --> CTX["SecurityContext"]
    CTX --> AZ["Request / Method Authorization"]
    AZ --> OBJ["Business Object / Tenant Authorization"]
    OBJ --> API["API Handler"]
```

Thứ tự chính:

1. Client gửi access token dưới dạng bearer credential đến RS.
2. `BearerTokenAuthenticationFilter` phát hiện token qua một `BearerTokenResolver`.
3. Filter tạo `BearerTokenAuthenticationToken` **chưa xác thực** và gọi `AuthenticationManager`.
4. `ProviderManager` chọn provider hỗ trợ loại token đó.
5. `OpaqueTokenAuthenticationProvider` dùng `OpaqueTokenIntrospector` để truy vấn AS theo RFC 7662.
6. Khi introspection và các kiểm tra bắt buộc thành công, provider tạo một `Authentication` đã xác thực.
7. Spring đặt kết quả vào `SecurityContext` của request và chuyển sang bước **authorization**.
8. Nếu thất bại, filter/entry point xử lý lỗi; business handler **không được thực thi** cho protected route.

**Đường này không bao gồm thao tác RS tự giải mã opaque token như JWT.** Nếu dự án chọn JWT resource server, provider và cơ chế xác minh khác.

## 3. Những lớp cần nhớ

| Lớp / interface | Vai trò chính | Điều không nên hiểu nhầm |
| --- | --- | --- |
| `BearerTokenAuthenticationFilter` | Lấy Bearer credential ở tầng HTTP và gọi manager | Không tự quyết định scope |
| `BearerTokenResolver` | Xác định token từ request theo quy tắc | Không chứng minh token active |
| `BearerTokenAuthenticationToken` | Vỏ `Authentication` chưa xác thực chứa bearer token | Không phải bằng chứng identity |
| `AuthenticationManager` | Điều phối xác thực | Không phải HTTP introspection endpoint |
| `ProviderManager` | Implementation manager ủy quyền cho providers | Không tự biết OAuth token state |
| `AuthenticationProvider` | Xác minh một loại credential | Không nên tự nới permissions |
| `OpaqueTokenAuthenticationProvider` | Provider cho opaque bearer token | Cần introspector tin cậy |
| `OpaqueTokenIntrospector` | Trả principal dựa trên AS/token state | Không mặc định bảo vệ mọi object |
| `OAuth2AuthenticatedPrincipal` | Chứa attributes/authorities của token đã xác minh | Có thể chứa PII; không log bừa |
| `BearerTokenAuthentication` | Authentication thành công của bearer token | Không tự có quyền vào mọi API |
| `SecurityContextHolder` | Truy cập `SecurityContext` trong thread/ngữ cảnh phù hợp | Không phải kho session bất biến toàn cục |
| `AuthenticationEntryPoint` | Bắt đầu phản hồi khi chưa xác thực | Không thay scope authorization |
| `AccessDeniedHandler` | Phản hồi khi đã xác thực nhưng thiếu quyền | Không thay thế introspection |
| `AuthenticationManagerResolver` | Chọn manager theo ngữ cảnh request | Không được tin issuer/client header chưa xác minh |

Trong hệ sinh thái Spring có cả **Servlet (Spring MVC)** và **Reactive (WebFlux)**. Bài này dùng **Servlet**. WebFlux có `ReactiveAuthenticationManager` và các filter tương ứng; **không trộn code hai stack**.

## 4. Phân biệt Authentication và Authorization

Một request có thể **xác thực thành công** nhưng **không được phép**.

Ví dụ AS introspection trả:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

`AuthenticationManager` có thể tạo principal cho token hợp lệ, nhưng yêu cầu `POST /api/orders` đòi `orders:write` sẽ bị chặn ở lớp authorization.

| Câu hỏi | Nơi giải quyết |
| --- | --- |
| “Đã nhận token chưa?” | `BearerTokenResolver` / filter |
| “AS có xác minh token còn hoạt động không?” | `OpaqueTokenIntrospector` |
| “Issuer/audience/token profile đúng theo contract không?” | Lớp validation do AS/RS chịu trách nhiệm theo thiết kế |
| “Ai đang gọi?” | Authenticated principal/claims của token |
| “Có `SCOPE_orders:write` không?” | Request/method authorization |
| “Có quyền sửa đơn hàng của tenant khác không?” | Object-level/tenant authorization tại ứng dụng |
| “AS timeout thì sao?” | Exception handling/fail-closed |
| “Có thể cache trạng thái token trong bao lâu?” | Introspector/cache policy, `exp` và revocation |

**Tránh lỗi “`isAuthenticated()==true` nên bỏ qua ownership check”**. Authentication là điều kiện cần, không phải quyền vô hạn.

## 5. Cấu hình tối thiểu Spring Boot Resource Server với opaque token

### 5.1. Dependencies

Dự án Spring Boot sử dụng starter bảo mật và OAuth2 resource server:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
</dependencies>
```

`spring-boot-starter-oauth2-resource-server` thường kéo các thành phần Spring Security OAuth2 cần thiết theo dependency management của Boot. **Không tự trộn các phiên bản `spring-security-*`** khác nhau nếu chưa kiểm ma trận tương thích của dự án.

### 5.2. Cấu hình externalized properties

Ví dụ `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: "REPLACE_WITH_SECRET_FROM_MANAGER"
```

Giá trị secret là **placeholder**. Production nên lấy từ secret manager/environment injection có quyền truy cập phù hợp; không commit secret thật vào repository.

Ở đây:

- `introspection-uri` là **AS endpoint tin cậy**, không do token/client request quyết định.
- `client-id` và `client-secret` là **credential của RS khi gọi introspection**, không phải của OAuth client đang gửi access token.
- TLS phải được xác thực đúng; không tắt kiểm tra certificate chỉ để “fix” kết nối AS.
- AS phải **cho phép RS caller** introspect các token/resource phù hợp, không chỉ biết client ID.

### 5.3. SecurityFilterChain

Ví dụ Servlet DSL theo phong cách Spring Security 6.x:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(org.springframework.security.config.Customizer.withDefaults()))
            .build();
    }
}
```

Đây là **cấu hình minh họa**: yêu cầu dịch vụ cung cấp `OpaqueTokenIntrospector` từ cấu hình hợp lệ của Boot hoặc một bean riêng. Dự án thật phải kiểm các `SecurityFilterChain` khác để bảo vệ những route nằm ngoài `/api/**`; `securityMatcher` không tự khóa toàn bộ ứng dụng.

**CSRF:** ví dụ không tắt CSRF một cách mặc định. Với API stateless chỉ nhận bearer header và không xác thực qua cookie browser, nhiều ứng dụng chọn cấu hình CSRF riêng cho các route đó. Nếu có browser sessions/cookies, **không sao chép `csrf.disable()` tùy tiện**.

### 5.4. Kiểm tra sơ bộ

Một request hợp lệ về dạng:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
```

RS sẽ introspect token qua AS hoặc adapter đã cấu hình. Không cần client gửi JWT/JWKS; opaque token **không tự bộc lộ claims**.

## 6. AuthenticationManager được Spring dựng ở đâu?

Spring Security hỗ trợ một `AuthenticationManager` có thể được tạo/bọc tại phạm vi `HttpSecurity`/filter chain. Trong cấu hình resource server tiêu chuẩn, framework có thể tự đăng ký provider xác minh bearer token tùy DSL.

**Không nhất thiết phải tự khai báo `AuthenticationManager` bean toàn cục** chỉ để kích hoạt opaque token authentication. Khi dùng `oauth2ResourceServer(...opaqueToken(...))`, Spring Security đã có cơ chế ghép filter, manager và provider thích hợp.

Khi học hoặc triển khai tùy biến, hiểu manager explicit giúp kiểm chứng kiến trúc:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Bean
AuthenticationManager explicitOpaqueManager(
        OpaqueTokenIntrospector introspector) {
    OpaqueTokenAuthenticationProvider provider =
        new OpaqueTokenAuthenticationProvider(introspector);
    return new ProviderManager(provider);
}
```

Đoạn này **chỉ tạo một manager**. Cần cấu hình filter chain sử dụng nó trong kiến trúc thật, hoặc viết test trực tiếp. Việc đặt bean global **không tự chứng minh** mọi `SecurityFilterChain` đang dùng đúng bean đó. Trong nhiều ứng dụng, **nên ưu tiên DSL resource server tiêu chuẩn** và custom `OpaqueTokenIntrospector` thay vì tự lắp toàn bộ chain.

## 7. ProviderManager và cơ chế chọn AuthenticationProvider

`ProviderManager` là implementation điển hình của `AuthenticationManager`. Nó giữ danh sách `AuthenticationProvider` và thử những provider hỗ trợ loại `Authentication` nhận vào.

```mermaid
flowchart TD
    A["AuthenticationManager.authenticate(x)"] --> P["ProviderManager"]
    P --> CHECK{"Provider.supports(x.getClass())?"}
    CHECK -->|Không| NEXT["Xét provider tiếp theo"]
    CHECK -->|Có| RUN["Provider.authenticate(x)"]
    RUN --> OUT{"Kết quả"}
    OUT -->|Authenticated result| GOOD["Trả Authentication đã xác thực"]
    OUT -->|null / không xử lý| NEXT
    OUT -->|AuthenticationException| ERR["Theo quy tắc exception của ProviderManager"]
    NEXT --> END{"Còn provider?"}
    END -->|Có| CHECK
    END -->|Không| FAIL["Không xác thực thành công"]
```

Sơ đồ mô tả nguyên lý **supports/delegation**. Quy tắc cụ thể của `ProviderManager` đối với exception và parent manager có độ ưu tiên riêng; không tự kết luận “provider nào fail thì luôn dừng ngay” hoặc “luôn thử hết và trả kết quả cuối” cho mọi exception.

### 7.1. Một manager có thể chứa nhiều provider

Ví dụ một ứng dụng có:

- Provider cho `UsernamePasswordAuthenticationToken` ở một flow tương tác người dùng.
- Provider cho bearer opaque token ở API.
- Provider khác cho cơ chế xác thực nội bộ.

Tuy nhiên, **cho nhiều providers chạy trên cùng một bearer token chưa xác minh có thể tạo đường fallback nguy hiểm**. Không đặt một provider tùy biến trả `authenticated=true` cho mọi giá trị khi introspection lỗi.

### 7.2. `supports(...)` không có nghĩa token active

`supports(BearerTokenAuthenticationToken.class) == true` chỉ có nghĩa provider **biết xử lý loại đối tượng này**. Nó **chưa xác minh raw token**. Kết quả `authenticate` mới có thể chứng minh identity.

### 7.3. Parent manager không tự bảo đảm an toàn

`ProviderManager` có thể tham chiếu parent `AuthenticationManager` trong một số cấu hình. Parent manager phải có **cùng chính sách ranh giới tin cậy**; không dùng parent fallback trả success cho bearer token tùy ý khi AS lỗi.

## 8. OpaqueTokenAuthenticationProvider thực hiện gì?

Trong resource server opaque-token flow, `OpaqueTokenAuthenticationProvider` đóng vai trò **AuthenticationProvider** dành cho bearer token, thường:

1. Nhận `BearerTokenAuthenticationToken` chưa được xác thực.
2. Trích raw token để truyền tới `OpaqueTokenIntrospector`.
3. Nhận `OAuth2AuthenticatedPrincipal` chứa attributes và authorities đã xác minh.
4. Tạo authenticated representation, thường là `BearerTokenAuthentication`.
5. Để filter/framework đặt vào SecurityContext và thực hiện authorization.

**Không gọi trực tiếp provider trong controller** để tự chế một phiên xác thực khác. Nếu cần tùy biến kiểm metadata, thường nên bọc introspector hoặc cấu hình validation/authorities theo extension point phù hợp.

### 8.1. Token inactive

Theo RFC 7662, AS có thể trả:

```json
{
  "active": false
}
```

Đây là kết luận **token không hoạt động**. Provider/introspector phải từ chối xác thực. Không tạo principal mặc định rồi cho request vào handler.

### 8.2. Lỗi introspection service

Khi AS timeout/HTTP 5xx, **không có bằng chứng token active**. Đây không nhất thiết là “invalid token” có thẩm quyền. Ứng dụng cần bảo đảm fail closed và phân biệt **service unavailable** với credential thực sự sai trong telemetry/response contract.

**Mã HTTP cụ thể khi AS lỗi không thể suy ra chỉ từ `AuthenticationManager`.** Framework mặc định/extension handler có thể ánh xạ exception khác nhau; nếu muốn `503` thay vì `401` khi AS mất kết nối, phải thiết kế và kiểm thử exception translation riêng.

## 9. OpaqueTokenIntrospector là ranh giới tới Authorization Server

Giao diện cốt lõi có dạng:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Đây là cách rút gọn interface cho mục đích giải thích. Implementation thực tế phải:

- Gọi **đúng AS introspection endpoint tin cậy**.
- Xác thực RS caller và bảo vệ request qua TLS.
- Gửi token theo form-urlencoded theo RFC 7662.
- Kiểm kết quả response `active` và cấu trúc cần thiết.
- Chuyển metadata thành `OAuth2AuthenticatedPrincipal` hoặc báo authentication error.
- Phân biệt token inactive với lỗi transport/protocol để vận hành xử lý phù hợp.
- Tránh lưu/log raw token, secret và full response nhạy cảm.

### 9.1. HTTP request ví dụ

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

`token_type_hint` là một **gợi ý** loại token, không phải bằng chứng access token hợp lệ hay caller được phép. Không để HTTP request từ client ngoài chọn `introspectionUri`.

### 9.2. Response active tối thiểu theo hợp đồng

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "client_id": "inventory-worker-prod",
  "exp": 1893456900
}
```

**RFC 7662 chỉ bắt buộc `active`**; `iss`, `aud`, `scope`, `exp` và các trường khác là tùy chọn theo chuẩn. Nếu RS cần chúng để kiểm quyền, **AS–RS contract phải đảm bảo cung cấp bằng chứng tương đương**. Không phải mọi AS đều trả cùng một schema.

## 10. Đường đi của BearerTokenAuthenticationToken

`BearerTokenAuthenticationFilter` tìm credential từ request qua `BearerTokenResolver`, sau đó tạo:

```text
new BearerTokenAuthenticationToken(rawAccessToken)
```

Đây là **unauthenticated request token** trong mô hình `Authentication`, không phải kết quả AS.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant AM as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant AZ as Authorization Layer

    C->>F: GET /api/orders + Bearer T
    F->>AM: authenticate(BearerTokenAuthenticationToken(T))
    AM->>P: authenticate(T)
    P->>I: introspect(T)
    I->>AS: POST /introspect + RS caller credential
    AS-->>I: active, scope, aud, exp...
    I-->>P: OAuth2AuthenticatedPrincipal
    P-->>AM: BearerTokenAuthentication
    AM-->>F: Authentication đã xác thực
    F->>F: Ghi SecurityContext trong request
    F->>AZ: Tiếp tục authorization
    AZ-->>C: 200 hoặc 403 theo quyền
```

Nếu token không được xác minh, luồng **không** đi tới business handler. Nếu token có thể xác thực nhưng thiếu scope, authorization xử lý **403** theo thông lệ resource server.

## 11. SecurityContext và principal thực sự chứa gì?

Sau xác thực thành công, mã ứng dụng có thể truy cập `Authentication`:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    String principalName = authentication.getName();
    // Chỉ dùng dữ liệu cần thiết; không log raw Authentication.
}
```

**Chú ý:** API có nhiều mô hình principal; đừng ép kiểu tất cả `Authentication` thành `UsernamePasswordAuthenticationToken` hoặc `JwtAuthenticationToken`. Trong opaque resource server flow thường là `BearerTokenAuthentication`.

Một controller minh họa:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MeController {

    @GetMapping("/api/me")
    String me(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal p) {
        // Chỉ hiển thị giá trị cần thiết cho API demo.
        return p == null ? "unknown" : p.getName();
    }
}
```

**Đây không phải API profile production.** Nếu `getName()` là định danh liên kết/PII, không tự echo ra public response. Nên dùng resource-specific subject/DTO và chính sách dữ liệu riêng.

### 11.1. Không coi attributes là tất cả thông tin được phép công bố

Principal có thể chứa `sub`, `client_id`, `scope`, `aud`, `exp` hoặc `cnf`. Nhiều field là metadata bảo mật/PII. **Không serialize nguyên `Authentication` hoặc `principal.getAttributes()` vào logs/API response.**

## 12. Authorities từ scope được ánh xạ thế nào?

Trong cấu hình resource server thông dụng, các scopes của introspection response được ánh xạ thành `GrantedAuthority` có tiền tố **`SCOPE_`**.

Ví dụ:

```text
Introspection scope: "orders:read orders:write"

Spring GrantedAuthority:
    SCOPE_orders:read
    SCOPE_orders:write
```

Trong DSL:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders:read")
    .requestMatchers(HttpMethod.POST, "/api/orders/**")
        .hasAuthority("SCOPE_orders:write")
    .anyRequest().authenticated())
```

### 12.1. Scope không đồng nghĩa role

- `hasAuthority("SCOPE_orders:read")` kiểm **authority đúng chuỗi**.
- `hasRole("ADMIN")` theo quy tắc role prefix của Spring thường liên hệ `ROLE_ADMIN`.
- Một client có scope `orders:read` **không mặc nhiên có role ADMIN**.
- Không tự ánh xạ mọi `scope=admin` thành `ROLE_ADMIN` mà không có chính sách phân quyền đã xét threat model.

### 12.2. Custom authority mapping là điểm có rủi ro

Một AS có thể cung cấp quyền dưới dạng `permissions` hoặc profile riêng, nhưng custom mapping cần bảo đảm:

- Chỉ map metadata đã được AS xác minh.
- Không tin `X-Roles` hoặc request header client tự khai.
- Không tạo authority ngoài scope/audience đã cấp.
- Không đồng nhất “có key `admin`” với giá trị đúng kiểu/đúng nguồn.
- Unit tests có negative cases cho scope gần giống và dữ liệu sai kiểu.

**Scope string nên được phân tích thành token riêng**, không dùng `contains("read")` vì dễ nhầm `reports:reader` với `reports:read`.

## 13. Kiểm issuer, audience và thời hạn ở đâu?

Một lỗi phổ biến là cấu hình introspection đúng URL nhưng tin rằng **mọi response `active:true` đều đủ cho mọi RS**.

### 13.1. Issuer

- RS phải chỉ tin **AS/issuer được cấu hình**.
- Không chọn introspection endpoint từ raw token, một trường chưa xác minh hoặc header do client gửi.
- RFC 7662 định nghĩa `iss` là **tùy chọn**; nếu AS không trả `iss`, cần xác định trust thông qua endpoint/caller contract đáng tin và những bằng chứng khác.
- Nếu hợp đồng **bắt buộc `iss`**, thiếu hoặc khác expected issuer phải bị từ chối.

### 13.2. Audience

- Token active **chưa chắc được cấp cho Orders API**.
- Nếu AS cung cấp `aud`, RS phải kiểm expected audience.
- Nếu AS dùng một cơ chế ủy quyền introspection theo resource mà không trả `aud`, phải có hợp đồng tương đương **được chứng minh**, không tự suy từ `active:true`.
- Cross-audience token substitution là rủi ro privilege escalation.

### 13.3. Expiry

- `exp` theo RFC 7662 có thể là trường tùy chọn nhưng AS vẫn phải đánh giá trạng thái.
- Nếu RS cần dùng `exp` để chặn cache, hợp đồng nên trả timestamp đúng kiểu/đơn vị.
- Không nhầm **Unix seconds** với milliseconds.
- Không giữ positive cache qua `exp` hoặc TTL đã được cho phép.

### 13.4. Revocation

- Một token có thể bị revoke **trước `exp`**.
- AS là nguồn trạng thái có thẩm quyền; nếu caching tại RS, độ trễ thu hồi phải được đánh giá/giới hạn.
- Không “sửa” outage bằng cách dùng cache `active:true` đã quá hạn.

## 14. Ví dụ custom OpaqueTokenIntrospector chặn sai audience

Nếu contract AS trả `aud`, có thể bọc introspector để bảo đảm token dành cho đúng RS **trước khi provider tạo Authentication thành công**.

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            this.delegate.introspect(token);

        Object audiences = principal.getAttribute("aud");
        if (!containsAudience(audiences, this.expectedAudience)) {
            // Không tiết lộ aud thực hoặc token vào lỗi.
            throw new BadOpaqueTokenException("Token not valid for this resource");
        }
        return principal;
    }

    private static boolean containsAudience(
            Object audiences, String expected) {
        if (audiences instanceof String s) {
            return expected.equals(s);
        }
        if (audiences instanceof Collection<?> items) {
            return items.contains(expected);
        }
        return false;
    }
}
```

Đây là ví dụ cho **Java có hỗ trợ pattern matching `instanceof`** (như Java 17). Nó không xác minh thêm `iss` hoặc token profile; phải cấu hình trusted issuer, policies và có test riêng.

### 14.1. Gắn introspector vào resource server DSL

Giả sử đã có **delegate introspector** được xây từ endpoint AS và credentials tin cậy:

```java
@Bean
SecurityFilterChain ordersSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector delegateIntrospector) throws Exception {

    OpaqueTokenIntrospector scoped =
        new AudienceCheckingOpaqueTokenIntrospector(
            delegateIntrospector, "orders-api");

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_orders:read"))
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(scoped)))
        .build();
}
```

**Lưu ý wiring:** ví dụ giả định bean `delegateIntrospector` đã được cấu hình và không có bean cycle; nếu tự định nghĩa bean `OpaqueTokenIntrospector`, hành vi auto-configuration của Spring Boot có thể thay đổi. Không khai báo bean cùng kiểu trùng lặp rồi kỳ vọng injection tự biết bean nào là delegate.

Trong production thường nên tạo một bean/cấu hình rõ **introspection transport + credential + business validation wrapper**, rồi tham chiếu bean đó tại filter chain.

### 14.2. Hạn chế của custom wrapper

- Không tự thay đổi kết quả `active`.
- Không được sửa `aud` để nó “khớp” với RS hiện tại.
- Không ghi raw token trong exception message/log.
- Không tự coi token không có `aud` là hợp lệ.
- Không lấy expected audience từ header do client tự khai.
- Nếu nhiều issuer/tenant, còn phải kiểm issuer/tenant mapping đáng tin.
- Nếu sender-constrained token, cần kiểm `cnf` và **proof của request hiện tại** ở nơi phù hợp.

## 15. Có nên tự tạo AuthenticationManager để thêm business checks?

Thường **không cần**. Trước khi tự tạo manager, phân biệt các nhu cầu:

| Nhu cầu | Extension point thường phù hợp |
| --- | --- |
| Đổi introspection endpoint, credential, HTTP transport | Introspector/configuration HTTP client |
| Validate `aud`, `iss`, token profile metadata | Wrapper `OpaqueTokenIntrospector` hoặc validation adapter có contract |
| Tùy biến ánh xạ authorities | Introspector/principal authority mapping |
| Chọn AS/tenant theo route đã xác thực | `AuthenticationManagerResolver` hoặc security chain riêng |
| Đổi cách nhận Bearer header | `BearerTokenResolver` theo policy |
| Kiểm scope của endpoint | `authorizeHttpRequests` / method security |
| Kiểm ownership của `order_id` | Domain/service authorization |
| Logging/authentication success-failure | Filter events/handlers/metrics an toàn |
| Caching `active` | Introspection cache adapter có TTL/revocation policy |
| Ứng dụng cả JWT và opaque token | Route-bound chains hoặc resolver với rule chặt; không đoán kiểu dựa vào untrusted string |

**Bắt đầu từ extension point nhỏ nhất** để giảm khả năng tạo lỗ hổng ở lõi xác thực.

### 15.1. Khi custom AuthenticationProvider hợp lý?

Một provider riêng có thể cần khi hệ thống chấp nhận một **loại credential tùy biến** không có provider chuẩn hoặc khi tích hợp đặc thù không thể gói bằng introspector. Trong trường hợp đó:

- `supports(...)` phải chính xác.
- Không trả authenticated principal khi verification unavailable.
- Phân biệt auth failures với service outages.
- Không nới permissions hoặc đọc header tự khai thành trusted identity.
- Có test đồng thời, validation, error handling và fallback chain.
- Không sao chép `BearerTokenAuthentication` bằng constructor tùy tiện rồi đặt authenticated=true khi chưa có bằng chứng.

Với opaque token RFC 7662 thông thường, **custom provider toàn phần thường không phải lựa chọn đầu tiên**.

## 16. Khi nhiều AuthenticationProvider cùng tồn tại

Một ứng dụng có thể vừa có API nhận OAuth bearer, vừa có login tương tác (cookie/session), vừa có internal machine auth.

### Vấn đề thường gặp

- Một endpoint `/api/**` vô tình cho phép session auth dù policy yêu cầu bearer token.
- Provider tùy biến hỗ trợ mọi loại `Authentication` và trả principal “guest”.
- Parent manager xác thực bằng cơ chế yếu hơn ở route nhạy cảm.
- Bean `AuthenticationManager` toàn cục bị thay bởi cấu hình không chủ đích.
- Một filter chain bắt request trước chain dự kiến và không chạy opaque token validation.

### Phương án giảm rủi ro

1. Xác định **filter chains và `securityMatcher` rõ ràng**.
2. Với protected API, yêu cầu đúng **authentication mechanism** theo contract.
3. Sắp thứ tự chains (nếu nhiều) bằng cấu hình có thể kiểm chứng.
4. Dùng minimal providers cho từng chain khi phù hợp.
5. Không dựa vào tên bean để suy một route đang dùng manager nào.
6. Viết integration tests cho mọi route, không chỉ unit tests của provider.

## 17. AuthenticationManagerResolver cho đa API/đa issuer

`AuthenticationManagerResolver<HttpServletRequest>` cho phép chọn manager dựa trên **ngữ cảnh request**. Nó hữu ích khi:

- Một gateway/RS bảo vệ nhiều API audiences.
- Mỗi path/vhost dùng một AS/issuer độc lập.
- Có token profiles khác nhau, ví dụ một route yêu cầu mTLS-bound token.
- Cần tách trust boundaries của các tenants.

Nhưng resolver là **điểm nhạy cảm**: attacker có thể điều khiển path/Host/header ở một số deployment.

### 17.1. Phương án định tuyến theo route do server kiểm soát

```text
/api/orders/**  -> Manager A -> AS trusted for orders
/api/billing/** -> Manager B -> AS trusted for billing

Resolver quyết định từ route đã được gateway/RS chấp nhận.
Token từ Billing không tự đổi thành token Orders.
```

Tránh:

```text
issuer = request.header["X-Issuer"]
introspectionUrl = issuer + "/introspect"
return new AuthenticationManager(introspectionUrl)
```

Đây là lỗi **SSRF + credential/token exfiltration**. Người gửi request không được quyết định endpoint introspection.

### 17.2. Pseudocode resolver

```java
// PSEUDOCODE — minh họa ranh giới tin cậy, không phải bản
// cấu hình AuthenticationManagerResolver đã hoàn chỉnh.
AuthenticationManager resolve(HttpServletRequest request) {
    String route = trustedRouteMapping(request);
    return switch (route) {
        case "orders-api" -> ordersManager;
        case "billing-api" -> billingManager;
        default -> rejectUnknownRoute();
    };
}
```

Những manager phải được xây trước từ **cấu hình tin cậy**, không tạo theo URL do caller gửi ở mỗi request. Nếu hệ thống yêu cầu resolver động, cần allowlist issuer, xác minh metadata AS, khóa trust config và bảo vệ tài nguyên khỏi tenant confusion.

### 17.3. Token không tự khai issuer đáng tin

Với opaque token, chuỗi token không nhất thiết có claims để phân tích. Không dùng prefix/format như bằng chứng token thuộc issuer nào. Nếu token có routing hint kỹ thuật, vẫn phải xác minh trạng thái bằng AS có thẩm quyền và ràng buộc đúng audience/client context.

## 18. AuthenticationManager và sender-constrained token

Spring resource server mặc định xử lý **Bearer token** theo cơ chế được cấu hình. Nếu ứng dụng yêu cầu **mTLS certificate-bound** hoặc **DPoP-bound access token**, token active **chưa đủ**.

### 18.1. mTLS certificate-bound token

AS có thể trả introspection metadata:

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERT"
  }
}
```

RS phải so `cnf.x5t#S256` với certificate đã được xác minh từ **TLS client handshake** của request hiện tại (hoặc trusted gateway assertion). Không dùng `X-Client-Cert` do client tự khai.

### 18.2. DPoP-bound token

AS có thể trả `cnf.jkt`, RS phải kiểm **DPoP proof JWT**: signature, `htm`, `htu`, `iat`, `jti` replay, `ath` và nonce khi yêu cầu. Đây là kiểm tra theo **RFC 9449**, không phát sinh tự động chỉ vì Spring `AuthenticationManager` trả success sau opaque introspection.

### 18.3. Đừng hạ cấp khi thiếu metadata

```text
if route_requires_sender_binding:
    require active token + correct binding metadata
    require proof / verified certificate FOR THIS REQUEST
    otherwise reject

# Không viết:
if cnf exists:
    verify_sender_binding()
else:
    allow_as_bearer()
```

**Introspection cache có thể lưu `cnf`, nhưng kiểm proof/certificate phải diễn ra trên từng request.**

## 19. Kết quả HTTP: 401, 403, 429 và 503

Một request có thể bị từ chối ở các tầng khác nhau. `AuthenticationManager` không tự quyết định tất cả HTTP status.

| Tình huống | Tầng chính | Hành vi HTTP thường phù hợp |
| --- | --- | --- |
| Thiếu Bearer token trên protected route | Filter/entry point | `401 Unauthorized` với Bearer challenge phù hợp |
| Token thực sự inactive/expired/revoked | Introspector/provider/entry point | `401`, có thể `invalid_token` |
| Token active nhưng audience sai | Token validation policy | Từ chối; thường `401` khi token không hợp lệ cho RS |
| Token active, đúng audience nhưng thiếu scope | Authorization/AccessDeniedHandler | `403 Forbidden`, `insufficient_scope` khi phù hợp |
| Token đúng scope nhưng không có quyền object | Business authorization | `403` hoặc `404` theo data disclosure policy |
| Quá nhiều request/validation budget | Rate limiter | `429`, có thể `Retry-After` |
| AS introspection HTTP 429 | AS→RS | **Chưa có kết luận token**; RS không cho qua |
| AS introspection timeout/5xx | Introspector→exception handling | Không cấp quyền; `503` theo API contract tùy cấu hình |
| Proof mTLS/DPoP sai | Binding validation layer | Từ chối theo token profile, không cho vào handler |

Ví dụ token sai:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Ví dụ scope thiếu:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

### 19.1. Không nhầm AuthenticationException với AccessDeniedException

- **`AuthenticationException`:** vấn đề xác thực credential/principal.
- **`AccessDeniedException`:** principal đã được xử lý theo security context nhưng **không được quyền** làm hành động.
- Cơ chế `ExceptionTranslationFilter` và entry point/access-denied handler tham gia ánh xạ tình huống sang HTTP response, tùy vị trí exception trong filter chain và cấu hình.

Không nhất thiết mọi exception từ HTTP client gọi introspection đều sẽ được Spring mặc định ánh xạ thành **503**. Để phân biệt outage với invalid token, cần chuẩn hóa loại lỗi và **test filter chain thật**.

## 20. Fail closed khi introspection unavailable

Một anti-pattern nguy hiểm:

```java
// SAI: hệ thống không biết token active nhưng vẫn cho qua.
try {
    return introspector.introspect(token);
} catch (RuntimeException ex) {
    return makeFakeAuthenticatedPrincipal();
}
```

Đây là **fail-open**. Khi AS không xác minh được token, RS không có bằng chứng đủ để cấp quyền.

### 20.1. Ba kết quả phải phân biệt

| Trạng thái | Bằng chứng | Quyết định |
| --- | --- | --- |
| **Verified active** | AS/cache còn hạn chứng minh token active + đúng ngữ cảnh | Tiếp tục kiểm issuer/audience/scope/binding/object |
| **Verified inactive** | AS xác nhận token không còn hoạt động | Từ chối credential |
| **Indeterminate/unavailable** | AS timeout, transport lỗi, response sai schema, cache hết hạn | **Không cấp quyền**; báo lỗi tạm thời khi thích hợp |

Không cache `503` hoặc HTTP 429 thành `active:false` có thẩm quyền. Không cache expired `active:true` rồi dùng khi AS mất kết nối.

### 20.2. Tổ chức error taxonomy

```text
introspection result:
    ACTIVE(principal)
    INACTIVE
    UNAVAILABLE(timeout | http_5xx | throttle | protocol_error)

AuthenticationManager:
    ACTIVE -> Authentication thành công (sau validation)
    INACTIVE -> Authentication failure
    UNAVAILABLE -> Không tạo Authentication thành công

HTTP boundary:
    invalid credential -> 401
    insufficient scope -> 403
    throttling -> 429
    unavailable -> 503 (nếu app đã cấu hình riêng phù hợp)
```

Sơ đồ là **hợp đồng kiến trúc**, không phải mặc định bắt buộc mọi bản Spring. Cần **giữ nguyên thông tin phân loại lỗi** trong exception type/cause và cung cấp custom handler phù hợp; không chỉ kiểm `exception.getMessage()` vì dễ vỡ và rò thông tin nhạy cảm.

## 21. Introspection cache và AuthenticationManager

Với opaque token, mỗi cache miss có thể gây một `POST /introspect` đến AS. Caching giúp giảm latency và giảm tải nhưng làm phát sinh **revocation window**.

### 21.1. Cache nằm ở đâu?

Có thể bọc `OpaqueTokenIntrospector` bằng một **caching adapter**:

```text
BearerTokenAuthenticationFilter
    -> AuthenticationManager
        -> OpaqueTokenAuthenticationProvider
            -> CachingOpaqueTokenIntrospector
                -> AS-backed OpaqueTokenIntrospector
```

`ProviderManager` bản thân **không phải cache token state**.

### 21.2. Key cần namespace đúng

```text
cache_key =
    trusted_issuer_id + ":" +
    resource_server_id + ":" +
    validation_policy_version + ":" +
    HEX(HMAC_SHA256(cache_secret, raw_opaque_token))
```

- Raw token không được làm Redis key dễ nhìn/log.
- Nếu AS/RS khác nhau có projection metadata khác nhau, không dùng chung cache full response.
- Nếu audience/policy thay đổi, cần invalidate hoặc namespace version.
- Không dùng client-supplied issuer/header để chọn cache namespace.

### 21.3. TTL bị chặn bởi expiry

```text
now = trusted_clock()
remaining = exp - now - safety_margin
ttl = max(0, min(configured_ttl, remaining))
```

Nếu RFC 7662 response không trả `exp`, cần TTL theo AS–RS contract; thiếu `exp` không có nghĩa token vĩnh viễn.

### 21.4. Revocation và eventual consistency

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant ST as Token Store

    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS->>ST: Check T
    ST-->>AS: active=true
    AS-->>RS: active=true
    Note over RS: Cache active trong TTL cho phép
    C->>AS: Revocation request hợp lệ
    AS->>ST: Commit revoked(T)
    ST-->>AS: Commit OK
    AS-->>C: 200 OK
    C->>RS: Gửi lại T
    Note over RS: Cache chưa hết hạn có thể stale
    RS->>AS: Introspect lại sau expiry cache
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Revocation response HTTP 200 không chứng minh tất cả RS đã ngừng chấp nhận token tức thời.** Cần đo độ trễ từ commit AS tới enforcement tại RS, bao gồm replica lag và cache.

### 21.5. Negative caching

Cache `active:false` rất ngắn có thể giảm tải token rác, nhưng không được:

- Cache lỗi mạng/`429`/`503` thành inactive có thẩm quyền.
- Giữ vô hạn entry cho token ngẫu nhiên gây memory DoS.
- Che lỗi read-after-write khi token mới được cấp.
- Lẫn issuer/RS/tenant cache keys.

Cần giới hạn memory/entry count, TTL và eviction.

## 22. Rate limiting, single-flight và AS overload

Một RS bị token spraying (mỗi request là token ngẫu nhiên) có thể gây hàng nghìn introspection cache miss mỗi giây.

### Lớp phòng thủ

| Vị trí | Biện pháp | Lưu ý |
| --- | --- | --- |
| Gateway trước xác thực | Pre-auth rate limit, header size bound, source reputation | Không dùng token chưa xác minh làm quota identity |
| RS trước introspection | Validation budget + concurrency cap | Không cho qua khi hết ngân sách |
| RS cache | TTL, bounded negative cache, single-flight | Single-flight chỉ giảm request **cùng token** |
| AS | Introspection caller authentication, per-RS fairness/quota | Chống một RS chiếm hết công suất |
| HTTP client | Timeout, bounded retry/backoff/jitter, circuit breaker | Không tạo retry storm |
| Token store | Index phù hợp, connection pool bounds, read consistency | Revoked token không được hồi sinh do stale replica |

### 22.1. 429 từ AS không phải `active:false`

Nếu `OpaqueTokenIntrospector` gặp HTTP `429 Too Many Requests`, hệ thống **chưa nhận được introspection JSON xác minh token**. Không biến `429` thành inactive để negative-cache và cũng không cho request vào handler.

### 22.2. Không retry token endpoint vô hạn

Một `401 invalid_token` do token inactive thường cần client xử lý lại grant/token acquisition theo policy. Nhưng `429/503` là tình huống **backoff**, không nhất thiết phải xin token mới. Tránh tạo vòng lặp tăng tải AS.

## 23. OAuth token kiểu opaque và JWT: AuthenticationManager khác nhau thế nào?

```mermaid
flowchart LR
    IN["Bearer credential ở Resource Server"] --> FILTER["BearerTokenAuthenticationFilter"]
    FILTER --> MANAGER["AuthenticationManager"]
    MANAGER --> CHOICE{"AuthenticationProvider đã cấu hình"}
    CHOICE -->|"Opaque token"| OPAQUE["OpaqueTokenAuthenticationProvider"]
    OPAQUE --> INTROSPECT["OpaqueTokenIntrospector -> AS"]
    CHOICE -->|"JWT"| JWT["JwtAuthenticationProvider"]
    JWT --> DECODER["JwtDecoder + trusted keys"]
```

| Yếu tố | Opaque token | JWT token |
| --- | --- | --- |
| Cách RS lấy metadata | Introspection theo RFC 7662 hoặc trusted state adapter | Đọc claims sau chữ ký và validation |
| Provider thông dụng | `OpaqueTokenAuthenticationProvider` | `JwtAuthenticationProvider` |
| Thành phần xác minh | `OpaqueTokenIntrospector` | `JwtDecoder` + validators |
| Revocation trước expiry | AS state có thể quyết định khi introspect lại | Offline JWT cần cơ chế state/denylist riêng nếu muốn revoke sớm |
| Cache quan trọng | Introspection response/cache TTL | JWKS/key cache; optional denylist state |
| Audience/scope | Vẫn phải kiểm đúng | Vẫn phải kiểm đúng |
| Không nên làm | Parse opaque string như JWT | Tin unsigned/unvalidated JWT claims |

**Spring `AuthenticationManager` là abstraction điều phối, không tự chuyển đổi kiểu token**. Nếu route chỉ hỗ trợ opaque, đừng tự nhìn số dấu chấm trong chuỗi rồi “thử JWT trước, nếu lỗi thì introspection” mà chưa thiết kế fallback trust policy. Điều đó có thể dẫn đến confusion hoặc DoS.

## 24. AuthenticationManager không thay business authorization

Một endpoint đã xác thực bearer token:

```java
@GetMapping("/api/orders/{orderId}")
OrderDto getOrder(@PathVariable String orderId) {
    // Cần lấy principal đã xác thực và xác minh
    // quyền đọc orderId/tenant trước khi trả DTO.
    return orderService.readAuthorized(orderId);
}
```

Nếu chỉ có `hasAuthority("SCOPE_orders:read")` ở filter chain nhưng handler bỏ owner/tenant check, user A có thể đọc order của user B bằng cách đổi path. Đây là **Broken Object Level Authorization (BOLA/IDOR)**.

Các cách kiểm soát:

- Dùng subject/client identity từ authenticated principal đã được AS xác minh.
- Bind `tenant_id` qua nguồn tin cậy, không dùng query/header tùy ý.
- Query dữ liệu theo owner/tenant thay vì tải row bất kỳ rồi quên check.
- Test cross-tenant access với token active và scope đúng để kiểm **đúng nguyên nhân**.
- Không gộp “token active” với “quyền sở hữu mọi object”.

## 25. Testing AuthenticationManager độc lập với HTTP filter

Khi unit test, có thể kiểm tra trực tiếp `ProviderManager` và `OpaqueTokenAuthenticationProvider`. Điều này chứng minh **wiring provider/introspector**, nhưng **chưa chứng minh filter chain/HTTP challenge hoạt động**.

### 25.1. Test provider với introspector stub

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class OpaqueAuthenticationManagerTest {

    private final OpaqueTokenIntrospector stub = token -> {
        if (!"synthetic-active-token".equals(token)) {
            throw new BadOpaqueTokenException("Inactive token");
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            "test-subject",
            Map.of(
                "sub", "test-subject",
                "aud", List.of("orders-api"),
                "scope", "orders:read",
                "exp", Instant.now().plusSeconds(300)
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );
    };

    private final AuthenticationManager manager =
        new ProviderManager(new OpaqueTokenAuthenticationProvider(stub));

    @Test
    void authenticatesValidOpaqueToken() {
        Authentication result = manager.authenticate(
            new BearerTokenAuthenticationToken("synthetic-active-token")
        );

        assertNotNull(result);
        assertTrue(result.isAuthenticated());
        assertTrue(result.getAuthorities().stream().anyMatch(
            a -> "SCOPE_orders:read".equals(a.getAuthority())));
    }

    @Test
    void rejectsInactiveOpaqueToken() {
        assertThrows(
            org.springframework.security.core.AuthenticationException.class,
            () -> manager.authenticate(
                new BearerTokenAuthenticationToken("synthetic-inactive-token"))
        );
    }
}
```

**Giới hạn test:** stub không gọi AS thật; và do nó tự trả authorities, test này **không chứng minh mapping `scope` mặc định của AS-backed introspector**. Test production cần kiểm cả actual introspection response mapping, issuer/audience validation, token expiry, binding và lỗi HTTP.

### 25.2. Test đúng nguyên nhân

Nếu bạn muốn chứng minh **audience check**, hãy để `active=true`, scope đúng, token chưa expired nhưng `aud=billing-api` và assert từ chối do audience, không phải do stub vô tình ném lỗi inactive trước đó.

Nếu muốn chứng minh **scope authorization**, hãy để authentication thành công nhưng `SCOPE_orders:write` không có, rồi test filter/method trả `403` và không gọi business handler.

## 26. MockMvc: kiểm tra filter chain và HTTP response

`AuthenticationManager` chỉ là một phần. Cần test cả:

- Bearer header có được resolver nhận đúng không?
- Manager/provider/introspector có được gọi?
- Response thiếu token là 401 hay vô tình vào handler?
- `active:false` là 401?
- `active:true` nhưng scope thiếu là 403?
- Endpoint `permitAll` có vô tình bảo vệ sai hoặc bypass toàn bộ không?
- AS outage làm request không được xử lý nghiệp vụ?
- Có một `SecurityFilterChain` khác bắt route trước không?

### 26.1. Ví dụ MockMvc phác thảo

```java
// PSEUDOCODE/khung test; cần @SpringBootTest hoặc @WebMvcTest,
// bean/controller, test introspector và mock service phù hợp.

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-token"))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-readonly-token"))
    .andExpect(status().isForbidden());
```

**Tránh test chỉ dựa trên `@WithMockUser` rồi kết luận opaque resource server đã cấu hình đúng**: annotation đó có thể đặt sẵn SecurityContext và **bỏ qua đường introspection thực**. Nó hữu ích để test authorization độc lập, không đủ để chứng minh bearer-token authentication.

### 26.2. Mock introspection đúng cách

- Có thể dùng test HTTP server để trả RFC 7662 JSON với các trạng thái.
- Xác minh AS endpoint nhận **client authentication** của RS phù hợp.
- Đảm bảo client secret không lộ trong log/test report.
- Test malformed JSON, HTTP 401/429/503, timeout, TLS failure.
- Không dùng raw credential production để test.
- Với nhiều RS, test đúng **response projection**/audience scope theo caller.

### 26.3. Khác nhau giữa test manager và test route

| Test | Chứng minh được | Chưa chứng minh |
| --- | --- | --- |
| Direct `AuthenticationManager` unit test | Provider/introspector phối hợp theo loại token | Filter/resolver/HTTP error |
| Custom introspector unit test | Audience/issuer/scope policy logic | AS TLS và client authentication |
| MVC integration | Filter chain, status, method authorization | Network path đến AS nếu AS bị mock |
| Full E2E với AS test | Token issuance, introspection, RS policy | Production proxy/HA nếu môi trường khác |
| Chaos/concurrency | AS outage, cache lag, replica race | Mọi đe dọa ngoài phạm vi test |

## 27. Ma trận kiểm thử các luồng thành công và thất bại

| # | Điều kiện | Kết quả mong đợi |
| ---: | --- | --- |
| 1 | Bearer token active, aud/scope đúng | Manager tạo authenticated principal |
| 2 | Không có Authorization header ở protected API | 401, handler không chạy |
| 3 | Header Bearer có token rỗng/sai cú pháp | Không xác thực |
| 4 | Nhiều Bearer credentials mơ hồ | Từ chối theo resolver policy |
| 5 | Token opaque ngẫu nhiên không tồn tại | 401 invalid token |
| 6 | Introspection JSON `{"active":false}` | 401, không tạo authenticated principal |
| 7 | Token expired | 401, không dùng cache quá `exp` |
| 8 | Token revoked | Không chấp nhận khi AS/RS nhìn thấy revoke |
| 9 | AS trả HTTP 200 nhưng `active` sai kiểu | Không cho qua |
| 10 | AS trả HTTP 200 thiếu `active` | Không cho qua |
| 11 | AS HTTP 401 do RS caller credential sai | Không cấp quyền, alert config |
| 12 | AS HTTP 429 | Không coi là token inactive có thẩm quyền |
| 13 | AS timeout/503 | Không tạo Authentication success |
| 14 | Token có `aud=billing-api` gửi Orders | Từ chối |
| 15 | Token sai issuer theo contract | Từ chối |
| 16 | Token thiếu `iss` khi policy bắt buộc | Từ chối |
| 17 | Token thiếu `iss` nhưng contract dựa trusted endpoint cho phép | Chỉ được xét theo trust policy đã chứng minh |
| 18 | `scope=orders:read` cho GET | Authenticated và authorized (nếu object policy cho phép) |
| 19 | `scope=orders:read` cho POST yêu cầu write | 403 insufficient scope |
| 20 | `scope=orders:reader` không phải read | Không map thành `SCOPE_orders:read` |
| 21 | Scope đúng nhưng object tenant khác | 403/404 theo domain policy |
| 22 | `client_id` do HTTP header tự khai | Không sửa principal |
| 23 | Token Bearer active nhưng route cần mTLS-bound | Từ chối do thiếu binding |
| 24 | Token mTLS-bound cert A dùng cert B | Từ chối |
| 25 | Token DPoP-bound nhưng không có proof | Từ chối |
| 26 | DPoP proof có `ath` không khớp token | Từ chối |
| 27 | DPoP proof `jti` lặp qua hai instances | Không chấp nhận replay theo policy |
| 28 | Introspection cache hit, sender proof sai ở request mới | Từ chối |
| 29 | Introspection cache hết TTL, AS outage | Không dùng stale active |
| 30 | Negative cache nhận HTTP 503 | Không cache thành `active:false` |
| 31 | Cache key thiếu issuer/RS policy | Test phát hiện cross-context leak |
| 32 | Client thay raw token liên tục | Validation quota/concurrency bảo vệ AS |
| 33 | Một RS bị retry storm | Per-RS fair share giữ AS cho RS khác |
| 34 | Bearer header đi vào access log | Secret redaction test phải fail nếu lộ |
| 35 | Introspection body `token=...` vào APM | Secret redaction test phải fail |
| 36 | Response `username/email` dư thừa | AS minimization contract test phát hiện |
| 37 | Manager có provider fallback “allow all” | Test protected route phải phát hiện bypass |
| 38 | Manager bean tồn tại nhưng filter chain không dùng | Integration route test phát hiện |
| 39 | Client gửi `X-Issuer` chọn AS tùy ý | Không SSRF/token exfiltration |
| 40 | Đổi Spring Boot/Security version | Contract và integration test chạy lại |
| 41 | Request đa vùng gặp AS replica lag | Không hồi sinh revoked token theo consistency policy |
| 42 | `SecurityContext` bị giữ từ request khác | Không rò principal giữa requests |
| 43 | Logger serialize toàn bộ Authentication | Privacy test phát hiện |
| 44 | HTTP 401 và 403 bị đảo nguyên nhân | Test entry point/access denied handler |
| 45 | Issuer X, client ID trùng issuer Y | Namespace principal đúng trust context |
| 46 | Token vừa cấp nhưng AS read replica chưa thấy | Không giữ negative cache quá lâu |
| 47 | Token bị thu hồi trong lúc cache active còn hạn | Đo revocation lag theo policy |
| 48 | Token binding `cnf` thiếu nhưng endpoint yêu cầu | Không hạ cấp thành Bearer |
| 49 | Filter chain sai thứ tự/matcher | Protected route không trở thành permitAll |
| 50 | Test dùng `@WithMockUser` nhưng không kiểm bearer filter | Test coverage đánh dấu thiếu integration |
| 51 | Mapped authority `ROLE_ADMIN` từ scope không tin cậy | Không nâng role trái policy |
| 52 | Endpoint introspection đổi TLS certificate sai trust | Không tắt peer verification để “fix” |
| 53 | AS trả response JSON cực lớn | Response size bounds/chống memory DoS |
| 54 | Khi AS unreachable, retry không giới hạn | Bounded retries/backoff/circuit breaker |
| 55 | Nhiều token ngẫu nhiên tạo negative-cache vô hạn | Cache eviction và memory limit hoạt động |
| 56 | Billing token được dùng tại Orders với `SCOPE_orders:read` do bug mapping | Token audience check vẫn chặn |
| 57 | HMAC cache key secret bị rotate | Read-through/cache policy không bỏ validate |
| 58 | Access token có expiry nhưng server clock lệch | Test boundary/clock policy |
| 59 | Spring exception message chứa raw token | Logging/error response phải redact |
| 60 | Cấu hình introspectionClientCredentials sai | Fail closed, vận hành có alert |

### 27.1. Given–When–Then

```gherkin
Feature: Spring Security AuthenticationManager với opaque token

  Scenario: AuthenticationManager xác minh opaque token active
    Given Resource Server dùng OpaqueTokenAuthenticationProvider
    And introspector trả principal và SCOPE_orders:read hợp lệ
    When manager nhận BearerTokenAuthenticationToken của token đó
    Then manager trả Authentication đã xác thực
    And request còn phải qua audience/scope/object policy

  Scenario: Token inactive không tạo SecurityContext có quyền
    Given AS trả introspection JSON {"active":false}
    When client gọi protected Orders API với token đó
    Then Resource Server từ chối request
    And business handler không được chạy

  Scenario: Sai audience bị chặn trước khi cấp quyền
    Given token active có aud=billing-api
    And Orders API yêu cầu aud=orders-api
    When client trình bày token tại Orders API
    Then custom validation phải từ chối
    And không sinh authenticated principal cho Orders

  Scenario: AS mất kết nối không được fail open
    Given RS không có introspection cache còn hạn
    And AS introspection timeout
    When client gửi Bearer token tới protected API
    Then RS không tạo authenticated principal giả
    And RS không thực hiện business operation

  Scenario: Scope thiếu dù token active
    Given token active, aud=orders-api, scope=orders:read
    When client POST /api/orders yêu cầu orders:write
    Then request không được phép
    And response theo contract là 403

  Scenario: Không rò token qua audit
    Given client gửi một opaque token synthetic
    When AuthenticationManager xác thực hoặc từ chối
    Then logs không chứa raw Bearer credential
    And metrics chỉ chứa safe outcome/route dimensions
```

Kịch bản minh họa, không phải các bước Gherkin chạy được nếu chưa gắn fixtures, HTTP test server và assertions thật.

## 28. Các lỗi cấu hình hay gặp

| Lỗi | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Thiếu resource-server dependency | DSL/provider không khả dụng | Dùng starter tương thích với Boot |
| Đặt sai properties `opaquetoken` | RS không gọi AS đúng endpoint | Kiểm tra active config profile |
| Nhầm RS introspection secret với OAuth client secret | AS trả 401 unauthorized caller | Đăng ký credential riêng cho RS |
| AS chỉ chấp nhận JSON body nhưng RS gửi form | HTTP 415/400 | Căn theo RFC 7662/custom contract |
| Không có `OpaqueTokenIntrospector` khi config đòi hỏi | Bean/startup error | Kiểm tra auto config và custom bean |
| Tạo global manager khác nhưng chain vẫn dùng manager cũ | Unit pass, HTTP route fail | Integration test filter chain |
| Không kiểm `aud` | Token API khác dùng được | Custom validation/AS policy |
| Dùng `hasRole("orders:read")` | Scope authority không khớp | `hasAuthority("SCOPE_orders:read")` |
| Scope parser dùng `contains` | Scope gần giống bị cấp nhầm | Tokenize scope đúng |
| Introspection bị timeout khi AS chậm | API 401/5xx tăng | Timeout/AS capacity/circuit breaker |
| Bỏ qua lỗi introspection để “ổn định API” | Fail-open privilege bypass | Không cấp quyền khi chưa có bằng chứng |
| Cache principal nhưng không `cnf` | Sender binding bị hạ cấp | Cache đủ metadata/binding checks |
| Tắt TLS validation để test | Có thể lộ token và credential AS | Dùng test CA phù hợp |
| Log full Authentication | Raw token/PII leak | Structured logging allowlist |
| Cấu hình `securityMatcher` quá hẹp | API route không protected | Kiểm mọi route, chain ordering |
| Dùng MockUser cho mọi test | Không test introspection/provider | Thêm E2E bearer requests |

## 29. Phân biệt rò dữ liệu và tính đúng đắn của principal

`OAuth2AuthenticatedPrincipal` là **đối tượng nội bộ** RS tin cậy trong ngữ cảnh xác thực, nhưng không phải mọi field đều an toàn để:

- Log ra console.
- Trả qua `/api/me`.
- Gắn vào `MDC`/distributed trace.
- Đưa vào cache key ngoài quyền quản lý.
- Serialize vào business event.
- Dùng làm Prometheus label.

Ví dụ log tốt:

```json
{
  "event": "oauth.authentication_completed",
  "service": "orders-api",
  "outcome": "active",
  "route_group": "orders-read",
  "duration_ms": 17,
  "request_id": "req-1024"
}
```

Ví dụ sai:

```json
{
  "event": "oauth.authentication_failed",
  "authorization": "Bearer <RAW_ACCESS_TOKEN>",
  "introspection_secret": "<SECRET>",
  "principal": {
    "username": "real-user@example.test",
    "scope": "payroll:admin"
  }
}
```

Ngay cả token opaque cũng là **credential**; không “an toàn để log” chỉ vì người nhìn không giải mã được nó.

## 30. Checklist triển khai AuthenticationManager an toàn

### Cấu hình và trust

- [ ] Dùng đúng Spring Servlet/Reactive stack và version-compatible APIs.
- [ ] Cấu hình resource server opaque token có `SecurityFilterChain` tương ứng.
- [ ] Introspection URI trỏ AS tin cậy qua TLS, không lấy từ user input.
- [ ] Credential introspection dành riêng RS, least privilege, quản lý trong secret manager.
- [ ] Không có fallback provider “allow all” hoặc unauthenticated bypass.
- [ ] Kiểm thứ tự/filter matchers cho mọi protected route.
- [ ] Bean `AuthenticationManager` hoặc introspector custom thực sự được filter sử dụng.

### Validation và authorization

- [ ] Đúng `BearerTokenResolver` và token parser profile.
- [ ] Introspection kết luận `active===true` trước khi tạo principal.
- [ ] Issuer/audience/scope/expiry được kiểm theo AS–RS contract.
- [ ] Missing metadata cần thiết → từ chối, không tự đoán.
- [ ] Token revoked/expired → không được cho qua.
- [ ] Authorities từ scope không bị chuyển nhầm thành role admin.
- [ ] mTLS/DPoP `cnf` và proof được kiểm từng request nếu route yêu cầu.
- [ ] Resource object/tenant authorization nằm sau authentication.
- [ ] Không trả raw token hoặc full principal attributes qua business response.

### Resilience và privacy

- [ ] Introspection timeout/429/5xx không tạo principal giả.
- [ ] 401, 403 và 503 được phân loại đúng theo contract; không mặc định 503 nếu chưa config.
- [ ] Cache positive TTL bị chặn bởi `exp` và revocation policy.
- [ ] Cache keys theo trusted issuer/RS/policy, HMAC raw token, không log token.
- [ ] Negative cache, request body và response size có bounds.
- [ ] Có rate limit/concurrency/single-flight khi phù hợp.
- [ ] Không ghi raw token, credentials, full introspection JSON vào logs/APM.
- [ ] Có metrics introspection, token failures, authz denials và revoke lag.

### Tests và rollout

- [ ] Unit tests cho manager/provider/introspector và các trường hợp sai.
- [ ] Integration tests cho filter chain và bearer header.
- [ ] Test AS response `active:false`, wrong aud/scope, expired/revoked token.
- [ ] Test outage/timeout/429/503 và cache TTL.
- [ ] Test mTLS/DPoP downgrade nếu profile dùng sender constraint.
- [ ] Test cross-tenant/object authorization.
- [ ] Test anti-SSRF với multi-AS routing.
- [ ] Canary khi thay filter chain, introspector, cache hoặc Spring Security version.
- [ ] Có runbook xử lý sự cố AS, credential rotation, revoked token và false inactive.

## 31. Câu hỏi tự kiểm tra

1. `AuthenticationManager` trong Spring có phải OAuth Authorization Server không?
2. Input và output của `authenticate(Authentication)` khác nhau thế nào?
3. Filter nào xử lý Bearer token trong Spring Security Servlet resource server?
4. `BearerTokenAuthenticationToken` khác `BearerTokenAuthentication` ở đâu?
5. `ProviderManager` dùng `supports(...)` của provider để làm gì?
6. Tại sao `supports(...)==true` chưa nghĩa token hợp lệ?
7. `OpaqueTokenAuthenticationProvider` cần `OpaqueTokenIntrospector` để làm gì?
8. RFC 7662 yêu cầu trường JSON nào luôn có?
9. Vì sao HTTP 200 của introspection chưa đủ cho authentication success?
10. `scope=orders:read` thường ánh xạ thành authority tên gì?
11. Khi nào nên dùng `hasAuthority` thay vì `hasRole`?
12. Token `active:true` có cần kiểm audience ở RS không?
13. Nếu AS không trả `iss`, những điều kiện trust nào phải có?
14. Vì sao RS không được chọn introspection URI từ header do client khai?
15. Khi AS timeout và cache hết hạn, có nên tạo principal “guest” để giữ availability không?
16. Vì sao outage/HTTP 429 khác `{"active":false}`?
17. Authentication success nhưng thiếu scope thường tương ứng 401 hay 403?
18. Tại sao business handler vẫn phải kiểm owner/tenant sau khi `SCOPE_orders:read` pass?
19. `AuthenticationManagerResolver` cần bảo đảm trust boundary nào?
20. Một `SecurityFilterChain` có `securityMatcher("/api/**")` bảo vệ cả `/admin/**` không?
21. Đặt bean manager custom có bảo đảm filter chain đang dùng nó không?
22. `@WithMockUser` có chứng minh đường opaque introspection hoạt động không?
23. Vì sao positive cache phải bị chặn bởi `exp`?
24. Khi token bị revoke, vì sao một RS có cache active vẫn có thể tạm chấp nhận theo policy?
25. DPoP proof/mTLS certificate binding có tự được xác minh chỉ vì manager đã trả success không?
26. Token opaque có an toàn để ghi nguyên vào logs vì “không đọc được” không?
27. Khi chuyển phiên bản Spring Security, những loại test nào nên chạy lại?
28. Khi nào custom provider là cần thiết hơn wrapper `OpaqueTokenIntrospector`?

## 32. Ghi nhớ

**`AuthenticationManager` là trạm điều phối xác thực bên trong Spring Security, không phải Authorization Server.** Với resource server nhận **opaque access token**, đường phổ biến là:

```text
BearerTokenAuthenticationFilter
    -> BearerTokenAuthenticationToken (chưa xác thực)
    -> AuthenticationManager / ProviderManager
    -> OpaqueTokenAuthenticationProvider
    -> OpaqueTokenIntrospector
    -> Authorization Server (RFC 7662)
    -> OAuth2AuthenticatedPrincipal
    -> BearerTokenAuthentication (đã xác thực)
    -> SecurityContext
    -> Request/method/object authorization
```

**Thành công xác thực không đồng nghĩa có quyền truy cập.** RS vẫn phải kiểm **issuer, audience, scope, expiry, revocation, sender binding nếu được yêu cầu và object/tenant policy**. Các trường RFC 7662 ngoài `active` không mặc định luôn có, nên AS–RS phải có hợp đồng đủ chặt.

**Khi introspection không thể xác minh, không tạo principal thành công.** HTTP 429/5xx/timeout khác với token `active:false`; cache chỉ được dùng trong TTL và không quá `exp`. Nếu cần phân biệt 401/403/503 ở HTTP boundary, phải triển khai và kiểm thử riêng, không suy đó là hành vi tự động của `AuthenticationManager`.

**Ưu tiên Spring resource-server DSL tiêu chuẩn** và tùy biến bằng extension point nhỏ nhất, đặc biệt là `OpaqueTokenIntrospector` cho metadata validation. Chỉ tự xây manager/provider/resolver khi có yêu cầu rõ và test đầy đủ trust boundaries, route matching, error handling, cache, privacy và khả năng phục hồi.

### Tài liệu chuẩn và hướng dẫn tham khảo

- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình opaque token, introspector và authority.
- [Spring Security Reference — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `AuthenticationManager`, `ProviderManager`, `AuthenticationProvider` và SecurityContext.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request authorization, authority và matcher.
- [Spring Boot Reference — OAuth2 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html): auto-configuration bảo mật và properties theo phiên bản Boot.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, client và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token, 401/403, `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, client authentication/authorization, metadata và caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound token và `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained token, proof và replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị OAuth security.

*Các ví dụ Spring Security, JUnit, MockMvc, introspection URL, code Java, TTL và test data trong bài là minh họa để học kiến trúc. Luôn đối chiếu API theo phiên bản Spring Security/Spring Boot đang sử dụng, xác thực với AS thử nghiệm và tiến hành kiểm tra chất lượng chuyên môn trước khi áp dụng production.*
