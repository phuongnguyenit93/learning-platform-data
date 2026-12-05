# SecurityFilterChain trong Spring Security: bảo vệ Resource Server sử dụng opaque access token

## 1. SecurityFilterChain giải quyết vấn đề gì?

Khi một HTTP request đến ứng dụng Java dùng **Spring Security**, request không nên được chuyển ngay vào `@RestController` rồi mới tùy tiện kiểm token trong từng endpoint. Spring Security tổ chức một chuỗi các **security filters** để thực hiện những chức năng như tìm credential, xác thực, xử lý session/security context, xử lý lỗi và quyết định quyền truy cập trước khi request đến business logic.

Trong ứng dụng **OAuth 2.0 Resource Server (RS)** sử dụng **opaque access token**, nhiệm vụ quan trọng của bộ lọc bảo mật là:

1. Nhận request đến API và tìm Bearer token theo cách truyền được hỗ trợ.
2. Dùng `OpaqueTokenIntrospector` hỏi **Authorization Server (AS)** về token.
3. Chỉ tạo `Authentication` đã xác thực khi token được AS chấp nhận.
4. Kiểm authorization rules: route, HTTP method, authorities/scope.
5. Bảo đảm business API còn kiểm **quyền trên tài nguyên và tenant**.
6. Từ chối request không có token, token không hợp lệ hoặc không đủ quyền theo hợp đồng.

**SecurityFilterChain** là cấu hình mô tả **những filter nào bảo vệ một nhóm request và chúng hoạt động theo chính sách nào**. Nó không cấp token mới và cũng không phải token database.

Ví dụ Client gửi:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_demo_access_token
```

Một Spring Boot RS có thể kiểm token thông qua AS:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as Spring Security Filter Chain
    participant AS as Authorization Server
    participant API as Tasks Controller / Service
    C->>F: GET /api/tasks/42 + Bearer T
    F->>F: Resolve Bearer token
    F->>AS: POST introspection(token=T) + RS credential
    AS-->>F: active=true, aud, scope, sub, exp
    F->>F: Authentication + authorization policy
    alt Token và quyền đều hợp lệ
        F->>API: Chuyển request với SecurityContext
        API->>API: Kiểm task ownership / tenant
        API-->>C: 200 hoặc kết quả nghiệp vụ
    else Thiếu / sai token hoặc thiếu quyền
        F-->>C: 401 / 403 theo trường hợp
    end
```

Bài học thuộc chương **Spring Security**, đề mục **SecurityFilterChain**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu module là hiểu opaque access token trong OAuth 2.0, phân biệt với JWT, cách RS introspect token và thiết kế scope, audience, thời hạn, thu hồi, caching, khả năng chịu lỗi an toàn.

> **Nguyên tắc:** `SecurityFilterChain` giúp tổ chức xác thực và authorization tại **ranh giới HTTP**, nhưng không thay việc kiểm issuer/audience/token metadata phù hợp, quyền trên từng đối tượng và chính sách thu hồi. **`active=true` không đồng nghĩa “được phép gọi mọi API”.**

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của `SecurityFilterChain`, `FilterChainProxy`, `BearerTokenAuthenticationFilter` và `OpaqueTokenIntrospector`.
2. Phân biệt **matching một filter chain** với **authorization matching một route**.
3. Cấu hình Spring Boot 3.x / Spring Security 6.x thành OAuth 2.0 RS dùng **opaque token introspection**.
4. Hiểu khi nào Spring Security trả **401 Unauthorized** và **403 Forbidden**.
5. Sử dụng `hasAuthority("SCOPE_...")` đúng với scope từ introspection response.
6. Tạo nhiều `SecurityFilterChain` có `@Order` và fallback an toàn, tránh endpoint không được bảo vệ.
7. Biết giới hạn của cấu hình mặc định: audience/issuer/tenant/object policy vẫn cần thiết kế thêm theo contract.
8. Phân biệt `oauth2ResourceServer().opaqueToken()` và `oauth2ResourceServer().jwt()`.
9. Áp dụng stateless session policy, CSRF/CORS và authentication entry point phù hợp từng loại Client.
10. Kiểm thử filter chain, role/scope rules, invalid introspection, outage, caching, revocation và multi-chain matching.
11. Chẩn đoán các lỗi phổ biến mà không ghi raw token, Client secret hay introspection payload nhạy cảm.

### 2.1. Phạm vi phiên bản

Các đoạn code **Java Servlet** minh họa theo **Spring Boot 3.x và Spring Security 6.x**, sử dụng lambda DSL. Một số API có thể được thay đổi/đánh dấu deprecated trong các dòng phiên bản mới; **đối chiếu API với phiên bản đang dùng trước khi copy vào production**. Nguyên tắc filter-chain selection, resource-server authentication và authorization ở đây vẫn hữu ích khi nâng cấp.

**Reactive WebFlux** dùng `SecurityWebFilterChain` và stack API khác, không dùng nguyên cấu hình `HttpSecurity` của Servlet.

## 3. Đúng vai trò: Client, AS và Resource Server

| Thành phần | Nhiệm vụ | Có nằm trong SecurityFilterChain RS không? |
|---|---|---|
| **OAuth Client** | Xin token từ AS, gửi access token đến API. | Là bên gọi, không phải bộ lọc của RS. |
| **Authorization Server** | Cấp token, lưu trạng thái, xử lý introspection/revocation. | Không; nó là hệ thống khác hoặc một ứng dụng tách biệt. |
| **Resource Server** | Bảo vệ dữ liệu/API, xác minh token và authorization. | **Có**, đây là ứng dụng bài học cấu hình. |
| **SecurityFilterChain** | Chọn filter cho request và cấu hình security policy. | **Có**, một hoặc nhiều bean trong RS. |
| **Controller/Service** | Thực thi nghiệp vụ sau khi auth/authz phù hợp. | Nằm sau filter chain; vẫn cần object authorization. |
| **Token store/cache** | Cung cấp trạng thái token, giảm latency theo policy. | Thường ở AS hoặc các lớp cache, không phải SecurityFilterChain tự động. |

RS không được phát refresh token hoặc coi refresh token là access token. Một opaque access token thông thường được trình qua:

```http
Authorization: Bearer <opaque-access-token>
```

Không đặt raw access token trong URL query/path cho API mới. Nếu một middleware chấp nhận token từ nhiều vị trí, cần hiểu rủi ro transport và hợp đồng Bearer theo RFC 6750.

## 4. Phân biệt các đối tượng Spring Security

### 4.1. `SecurityFilterChain`

Interface thể hiện **tập filters áp dụng cho một request**. Một ứng dụng có thể cấu hình một bean `SecurityFilterChain` cho tất cả routes, hoặc nhiều bean cho các nhóm API khác nhau.

### 4.2. `FilterChainProxy`

Thành phần trung tâm của Spring Security tìm **filter chain đầu tiên phù hợp** với request theo thứ tự và dùng filters của chain đó.

### 4.3. `DelegatingFilterProxy`

Cầu nối giữa servlet filter infrastructure và Spring-managed security filter chain. Developer thường không tự đăng ký từng `BearerTokenAuthenticationFilter` vào servlet container; cấu hình `HttpSecurity` và để Spring Security quản lý.

### 4.4. `BearerTokenAuthenticationFilter`

Tìm bearer token từ request qua `BearerTokenResolver`, tạo authentication request và chuyển tới `AuthenticationManager`. Nó không tự quyết định mọi quyền nghiệp vụ.

### 4.5. `OpaqueTokenAuthenticationProvider` và `OpaqueTokenIntrospector`

Trong opaque-resource-server support, provider dùng `OpaqueTokenIntrospector` để xác minh token. Introspector liên lạc với AS (hoặc nguồn tin cậy theo implementation), trả `OAuth2AuthenticatedPrincipal` và attributes/authorities.

### 4.6. `SecurityContextHolder` và `Authentication`

Khi xác thực thành công, thông tin principal và authorities được đặt trong security context để các lớp sau đọc trong request. Đây là **ngữ cảnh xác thực của request hiện tại**, không phải lời hứa rằng session state phải được lưu vĩnh viễn.

### 4.7. `AuthorizationFilter`

Đánh giá chính sách authorization cho HTTP requests, ví dụ `hasAuthority("SCOPE_tasks:read")`. Method security có thể bổ sung kiểm soát ở controller/service.

### 4.8. `AuthenticationEntryPoint` và `AccessDeniedHandler`

Các thành phần tạo response khi thiếu/không hợp lệ credential và khi đã xác thực nhưng thiếu quyền. Đối với Bearer API, thường dựa trên HTTP `WWW-Authenticate: Bearer` và các error semantics của RFC 6750.

## 5. Luồng request chi tiết qua filter chain

```mermaid
flowchart TD
    A[HTTP Request] --> B[DelegatingFilterProxy]
    B --> C[FilterChainProxy]
    C --> D{Filter chain nào match trước?}
    D -->|API chain| E[BearerTokenAuthenticationFilter]
    D -->|Fallback chain| F[Policy của fallback chain]
    E --> G{Có Bearer token hợp lệ?}
    G -->|Không có / sai| H[Authentication entry point 401 hoặc deny]
    G -->|Có| I[OpaqueTokenAuthenticationProvider]
    I --> J[OpaqueTokenIntrospector / AS]
    J --> K{Token được xác minh?}
    K -->|Không| H
    K -->|Có| L[Authentication và SecurityContext]
    L --> M[AuthorizationFilter]
    M --> N{Method / scope / request policy đạt?}
    N -->|Không| O[AccessDeniedHandler 403]
    N -->|Có| P[Controller và Business Authorization]
    P --> Q[HTTP Response]
    F --> R[Health permit hoặc deny other requests]
```

Đây là **sơ đồ logic**, không phải thứ tự đầy đủ từng filter mà tất cả phiên bản Spring Security bắt buộc sử dụng. Spring Security còn nhiều filters khác (exception translation, header handling, anonymous authentication, security context, v.v.).

### 5.1. Nhận Bearer token

`BearerTokenAuthenticationFilter` thường đọc `Authorization: Bearer T`; với cấu hình mặc định của Spring Security, URI-query access token không phải lựa chọn nên mở để tiện dùng. Không khuyến khích tùy biến `BearerTokenResolver` để nhận Bearer token từ `?access_token=...`.

### 5.2. Introspection

AS xác minh token đang active theo policy và trả metadata được phép. Nếu AS không xác minh được do timeout/5xx, RS không nên coi token như active.

### 5.3. Tạo principal và authorities

Spring Security chuyển response thành authenticated principal và các authorities, trong đó scope OAuth thường được biểu diễn với tiền tố `SCOPE_`.

### 5.4. Authorization ở HTTP layer

Rule kiểm request path, method và authorities. Route đã được permit trong chain có thể không cần token; protected routes phải có token và đúng authority.

### 5.5. Authorization ở business layer

Kiểm user có quyền với **object ID**, tenant, action, trạng thái workflow và policy dữ liệu. `scope=tasks:read` không tự cho phép đọc task của người khác.

## 6. Chuẩn bị dự án Spring Boot

Ví dụ một **Servlet application** chạy Java 17 với Spring Boot 3.x.

### 6.1. Maven dependencies

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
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

Boot dependency management sẽ quản lý phiên bản phù hợp nếu project dùng BOM/parent đúng. **Không cố định version ví dụ này thành version mới nhất**; thực tế cần kiểm Spring Boot và Spring Security compatibility trong project.

### 6.2. Gradle Kotlin DSL tương đương

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Cấu hình dependency không biến ứng dụng thành AS; nó kích hoạt support của **Resource Server**. Token endpoint và introspection endpoint vẫn do AS triển khai.

## 7. Cấu hình `application.yml` cho opaque token

Trong Spring Boot 3.x, có thể cấu hình:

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

Ví dụ giá trị deploy environment:

```text
OAUTH2_INTROSPECTION_URI=https://auth.example.com/oauth2/introspect
OAUTH2_INTROSPECTION_CLIENT_ID=tasks-rs
OAUTH2_INTROSPECTION_CLIENT_SECRET=<secret-luu-o-secret-manager>
```

**Không commit Client secret vào source repository, Docker image, log hoặc ảnh chụp cấu hình.** Credential introspection là **danh tính RS khi hỏi AS**, khác với access token mà Client gửi tới RS.

### 7.1. Endpoint và TLS

- `introspection-uri` phải là endpoint **AS tin cậy**, dùng HTTPS và được cấu hình/kiểm soát.
- Không lấy URL introspection từ query, token body hoặc metadata chưa xác minh để tránh gửi token sang host attacker.
- AS phải xác thực/ủy quyền `tasks-rs` trước khi tiết lộ metadata.
- Phải kiểm TLS trust, hostname và certificate chain; không tắt verification để chữa lỗi môi trường.

### 7.2. Bí mật và cấu hình theo môi trường

Tách development/staging/production credentials, dùng secret manager và quyền đọc tối thiểu. Không đưa sample secret của tài liệu vào môi trường thật. Khi rotate RS introspection credential, cần phối hợp AS/RS để tránh downtime và bảo đảm không có thời điểm fail open.

### 7.3. Boot auto-configuration và chain do ứng dụng khai báo

Boot có thể tự cung cấp resource-server security defaults khi project chỉ khai cấu hình properties. **Khi tự định nghĩa `SecurityFilterChain`, phải chỉ rõ `oauth2ResourceServer(...opaqueToken...)` cho API chain cần xác thực Bearer**, thay vì ngầm kỳ vọng default chain vẫn đang bảo vệ API.

## 8. SecurityFilterChain tối thiểu và an toàn cho Tasks API

Ví dụ:

```java
package example.tasks.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ dành cho API stateless thuần Bearer;
            // KHÔNG copy vô điều kiện nếu route dùng session cookie.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.POST, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:write")
                .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

Cấu hình này là **một chain áp dụng toàn ứng dụng** khi không có chain khác với matcher ưu tiên hơn. Nó chủ động bảo vệ các route được khai báo và deny mọi thứ ngoài những route được permit.

### 8.1. Vì sao dùng `denyAll` cuối?

`anyRequest().denyAll()` tạo **default deny**: endpoint mới thêm vào sẽ không tự được phép chỉ vì chưa ai viết authorization rule. Với API có nhiều route, có thể dùng `authenticated()` cho tập route chung nếu có authorization đầy đủ ở tầng tiếp theo, nhưng không nên xem `authenticated()` là quyền thực hiện mọi thao tác.

### 8.2. Vì sao `permitAll` không đồng nghĩa API không có filter?

`permitAll()` cho phép request phù hợp đi tiếp mà không yêu cầu authenticated principal tại authorization rule. Request vẫn có thể chạy qua các security filters khác của chain, bao gồm Bearer token filter nếu request kèm credential. **Một request có Bearer token invalid tới public endpoint vẫn có thể bị authentication filter xử lý và trả lỗi**. Nếu muốn public endpoint hoàn toàn không chạy OAuth filter, thiết kế chain tách riêng có thể phù hợp.

### 8.3. Vì sao `SCOPE_` quan trọng?

Default opaque token support ánh xạ OAuth scopes thành `GrantedAuthority` có tiền tố `SCOPE_` theo cấu hình mặc định. `scope=tasks:read` là chuỗi scope, còn `SCOPE_tasks:read` là tên authority để dùng trong Spring Security rule.

### 8.4. Không dùng role thay scope theo thói quen

`hasRole("ADMIN")` thường liên quan tới convention `ROLE_ADMIN`. Nó **không tương đương** `hasAuthority("SCOPE_tasks:delete")` và không tự biến scope OAuth thành role. Phải có policy rõ khi chuyển claims/metadata thành authorities.

### 8.5. Deny routes chưa được review

Trong ví dụ, `PUT /api/tasks/42` không khớp GET/POST/DELETE và bị `denyAll`. Đây là lựa chọn cố ý; khi thêm PUT phải thiết kế scope, ownership, method security và test riêng.

## 9. Sơ đồ request matcher và authorization matcher

Hai cụm API dễ gây nhầm:

- `http.securityMatcher("/api/**")`: quyết định **chain này có được chọn cho request không**.
- `authorizeHttpRequests(...requestMatchers("/api/tasks/**")...)`: quyết định **request thuộc chain đang chọn cần quyền gì**.

### 9.1. Chọn chain trước, kiểm rule sau

```text
Incoming HTTP request
  |
  v
Spring Security FilterChainProxy
  |
  +-- first SecurityFilterChain matching RequestMatcher
          |
          +-- run filters in selected chain
                  |
                  +-- AuthorizationFilter applies rule order
```

**Chỉ filter chain match đầu tiên được dùng**, không cộng filters/authorization rules của hai chains cho một request.

### 9.2. Thứ tự của authorization rules

Đặt rule cụ thể trước rule rộng:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
        .hasAuthority("SCOPE_tasks:delete")
    .requestMatchers(HttpMethod.GET, "/api/tasks/**")
        .hasAuthority("SCOPE_tasks:read")
    .anyRequest().denyAll()
)
```

Không làm:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
        .hasAuthority("SCOPE_tasks:delete")
    .anyRequest().denyAll()
)
```

Rule rộng `permitAll()` trước có thể khiến các rules sau **không còn tác dụng** cho requests nó đã match.

### 9.3. Pattern matching phải được kiểm theo phiên bản

Spring Security hỗ trợ nhiều `RequestMatcher` implementations với semantics khác nhau tùy môi trường và cấu hình. Không đoán rằng `"/api/*"` và `"/api/**"` bao phủ cùng URL. Kiểm cả:

- `/api/tasks` và `/api/tasks/42`.
- Trailing slash và path normalization.
- `GET`, `HEAD`, `POST`, `PATCH`, `DELETE`.
- Servlet context path/forward/error dispatcher.
- Các route Actuator thực tế và cấu hình management port.
- URL đã URL-encode hoặc bất thường bị proxy thay đổi.

**Test chính xác request matcher** là một phần của security acceptance tests.

## 10. Nhiều SecurityFilterChain và `@Order`

Ứng dụng có thể cần:

- API chain: `/api/**` dùng opaque token.
- Public health chain: một số endpoint thực sự public.
- Admin chain: authentication/policy mạnh hơn.
- Default fallback chain: deny mọi request không được khai báo.

Một ví dụ an toàn, tách **API Bearer** khỏi **fallback**:

```java
package example.tasks.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class MultiChainSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.POST, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:write")
                .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/actuator/health")
                .permitAll()
            .anyRequest().denyAll()
        );
        return http.build();
    }
}
```

**Chỉ dùng một trong hai cấu hình minh họa** `SecurityConfig` hoặc `MultiChainSecurityConfig` trong cùng demo, không copy cả hai nguyên trạng tạo chains chồng lấn.

### 10.1. Vì sao cần fallback?

Nếu mọi chain đều dùng `securityMatcher` hẹp và **không có chain cuối match những request còn lại**, một request có thể nằm **ngoài vùng bảo vệ của Spring Security**. Điều này đặc biệt nguy hiểm khi developer thêm endpoint mới ngoài prefix `/api/**`.

Fallback không nhất thiết phải nhận Bearer token; nhiệm vụ tối thiểu của nó là **không để route không được khai báo chạy qua như public**.

### 10.2. @Order không phải ưu tiên authorization rule

`@Order(1)` sắp xếp **SecurityFilterChain beans**; thứ tự `requestMatchers` sắp xếp **authorization checks trong chain đã chọn**. Không nhầm hai lớp ưu tiên.

### 10.3. Filter chain trùng matcher

Nếu chain A match `/**` ở `@Order(1)`, chain API `@Order(2)` có thể **không bao giờ được dùng**. Kết quả có thể là API dùng nhầm session form-login policy hoặc không introspect token như thiết kế.

### 10.4. Phân biệt Actuator health và management endpoints

Không mở `/actuator/**` toàn bộ bằng `permitAll` chỉ vì cần health check. Các endpoint khác như environment, metrics, config hoặc heap dump có thể tiết lộ thông tin. Chỉ mở health endpoint cần thiết, kiểm actual management base path/port và cấu hình exposure.

## 11. Opaque token introspection diễn ra ở đâu?

`BearerTokenAuthenticationFilter` và authentication provider điều phối xác thực. Introspector là điểm chạm AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-tasks-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_access_token
```

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "tasks-web-bff",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

`token_type_hint=access_token` là một **hint** tùy chọn theo RFC 7662; AS không nên chỉ tin hint rồi bỏ kiểm loại token thực. Introspection client authentication/authorization thuộc AS.

### 11.1. Response `active=false`

```json
{
  "active": false
}
```

Token không được AS xác nhận active. RS phải từ chối, không suy chính xác token expired, revoked, unknown hay không được tiết lộ cho caller chỉ từ response tối thiểu.

### 11.2. Các lỗi không tương đương `active=false`

| Kết quả | Ý nghĩa | Hướng xử lý |
|---|---|---|
| HTTP 200, `active=false` | AS không chấp nhận token cho caller. | Authentication không thành công. |
| HTTP 200, `active=true` | Token active theo AS và policy. | Kiểm metadata/authorization tiếp. |
| AS HTTP 401/403 cho introspection caller | RS credential không hợp lệ/không được phép. | **Dependency/auth configuration error**, fail closed. |
| AS HTTP 5xx hoặc timeout | Không xác minh được token. | Fail closed, tùy custom error mapping có thể trả 503. |
| TLS handshake/certificate failure | Đường kết nối không đáng tin. | Không tắt TLS verification, fail closed. |
| JSON response sai schema, `active="true"` | Hợp đồng xác minh không đáng tin. | Từ chối và điều tra integration. |

Không khẳng định **Spring mặc định luôn trả 503** khi AS lỗi. HTTP code thực tế phụ thuộc exception handling và customization; bảo mật cốt lõi là **không cho qua request nếu không thể xác minh token**.

### 11.3. Scope được ánh xạ thành authorities như thế nào?

Nếu AS trả:

```json
{
  "active": true,
  "scope": "tasks:read tasks:write"
}
```

Spring Security opaque-resource-server support có thể tạo authorities:

```text
SCOPE_tasks:read
SCOPE_tasks:write
```

Mỗi authority là một chuỗi tên; đừng tưởng scope có `tasks:read` thì `hasRole("tasks:read")` sẽ tự đúng.

### 11.4. Kiểu dữ liệu từ introspection

Một `OAuth2AuthenticatedPrincipal` có attributes như `scope`, `aud`, `exp`, `client_id`, `sub`. Representation nội bộ có thể đã được chuyển đổi sang `Instant`, `Collection` hay kiểu khác theo introspector. **Không ép kiểu cứng** `aud` sang String hoặc `exp` sang Long mà chưa kiểm contract/library version.

## 12. Những gì Spring mặc định làm và chưa làm hộ ứng dụng

| Nhu cầu | Thành phần mặc định hỗ trợ | Điều ứng dụng phải quyết định thêm |
|---|---|---|
| Lấy Bearer token | `BearerTokenAuthenticationFilter`. | Đường truyền token được phép, headers ở proxy. |
| Kiểm `active` qua AS | `OpaqueTokenIntrospector`. | Endpoint/caller auth và xử lý outage. |
| Tạo principal + scope authorities | Opaque resource-server integration. | Custom claim mapping, roles/scopes theo policy. |
| Bảo vệ method/path routes | `authorizeHttpRequests`. | Matcher order, default deny, HTTP methods. |
| Trả lỗi auth/authz | Authentication entry point/denied handler. | Error contract, correlation, không lộ nội bộ. |
| Audience đúng RS | **Không nên giả định opaque defaults tự kiểm aud theo resource.** | Bổ sung audience validation trong trusted introspector/authorization policy. |
| Issuer/trust domain | Config trusted introspection endpoint. | Multi-AS trust, `iss`/issuer policy. |
| Token type phù hợp | Xác minh theo AS/introspection contract. | Không cho refresh/ID token bị dùng như access token. |
| Tenant/object permission | Không thể suy từ `active=true`. | Business authorization ở service/data layer. |
| Bảo vệ chống replay Bearer access token | Bearer token có thể được dùng nhiều request. | Sender constraint/TTL/anomaly response khi cần. |
| Revocation đến mọi RS tức thì | Không được bảo đảm bởi filter chain. | Cache TTL/invalidation, SLO, AS consistency. |
| Cache introspection an toàn | **Không giả định có cache built-in mặc định cho mọi request.** | Thiết kế cache key, TTL, invalidation, negative caching. |

**Điểm cần nhớ:** Spring Security là **framework bảo vệ request**, không tự thay tất cả quyết định của OAuth authorization server và domain authorization.

## 13. Audience validation: không chỉ kiểm `active=true`

Giả sử AS có token:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "billing:read",
  "sub": "user-42"
}
```

Nếu token được gửi tới **Tasks API**, RS phải từ chối dù AS trả `active=true`. Nếu không, attacker có token dành cho Billing có thể thử **token substitution** tại Tasks.

### 13.1. Kiểm exact audience

Không kiểm kiểu:

```text
actualAud.startsWith("https://tasks-api.example.com")
```

Vì `https://tasks-api.example.com.attacker.test` không phải Tasks API. Cần so sánh identifier chính xác theo contract, hỗ trợ `aud` là String hoặc mảng khi hợp đồng cho phép.

### 13.2. Kiểm audience ở đâu?

Các hướng hợp lý:

- Một **custom/decorating `OpaqueTokenIntrospector`** thực hiện post-introspection validation rồi mới trả authenticated principal.
- Một **AuthorizationManager** hoặc cơ chế authorization policy có quyền đọc verified attributes của principal.
- AS lọc introspection response theo authenticated RS audience, nhưng RS vẫn có **explicit trust contract** và kiểm resource binding cần thiết.

Không đặt kiểm aud trong một interceptor chạy sau khi controller đã thực hiện hành động nhạy cảm.

### 13.3. Pseudocode cho validation

```text
function introspectAndValidate(token):
    principal = delegate.introspect(token)

    if principal not verified/active:
        fail authentication

    if not expectedAudienceExactlyIn(principal.aud, TASKS_API_AUDIENCE):
        fail authentication

    if not trustedIssuerContext(principal.iss, configuredAS):
        fail authentication

    if tokenTypeNotAllowed(principal.token_type):
        fail authentication

    if expiryEvidenceInvalidOrDeadlinePassed(principal.exp):
        fail authentication

    return principal
```

Đây là **pseudocode kiến trúc**. Một số trường introspection là tùy chọn theo RFC 7662, nên chính sách cần quyết định dữ liệu nào **bắt buộc cho Tasks** và có nguồn tin cậy thay thế khi thiếu metadata. Không nhận request vì `aud` vắng mặt mà không có resource binding khác.

## 14. Ví dụ custom `OpaqueTokenIntrospector` có ràng buộc audience

Một ví dụ dành cho **Spring Security 6.x có lớp `NimbusOpaqueTokenIntrospector`**; kiểm lại class/constructor tương thích với phiên bản Spring Security cụ thể (các phiên bản về sau có thể cung cấp lớp thay thế hoặc đổi API):

```java
package example.tasks.security;

import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;

@Configuration
public class IntrospectionSecurityConfig {

    private static final String EXPECTED_AUDIENCE =
        "https://tasks-api.example.com";

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret
    ) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            Object aud = principal.getAttribute("aud");
            if (!audienceIncludes(aud, EXPECTED_AUDIENCE)) {
                throw new OAuth2IntrospectionException(
                    "Token not accepted for this resource"
                );
            }

            return principal;
        };
    }

    private static boolean audienceIncludes(
        Object aud, String expected
    ) {
        if (aud instanceof String value) {
            return expected.equals(value);
        }
        if (aud instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

**Giải thích:**

- `delegate.introspect(token)` thực hiện xác minh theo AS.
- Đọc `aud` từ principal **đã được xác minh**.
- So sánh audience theo kiểu và identifier chính xác, từ chối thiếu/sai audience.
- Không tự cho phép khi `aud` null, sai kiểu hoặc issuer/AS không đáng tin.
- Không log raw token hoặc toàn bộ introspection JSON trong exception.

### 14.1. Giới hạn ví dụ

Đây là **snippet một kiểm tra audience**, chưa phải triển khai hoàn chỉnh của policy issuer, token type, expiration, multi-tenant, sender binding, availability, cache và observability. Trong sản phẩm thực cần tổng hợp tất cả security invariants.

Nếu dùng lớp introspector mới thay `NimbusOpaqueTokenIntrospector` trong phiên bản khác, chỉ thay **delegate implementation**; logic audience check phải giữ nguyên ý nghĩa và được kiểm thử.

### 14.2. Tránh dùng một introspector global sai audience

Nếu một Spring application đồng thời phục vụ Tasks và Billing qua **hai chain khác nhau**, bean `OpaqueTokenIntrospector` cố định Tasks audience có thể khiến Billing luôn bị từ chối hoặc tạo policy sai. Cần:

- Dùng introspector phù hợp từng chain trong DSL của chain.
- Hoặc phân quyền theo `AuthorizationManager`/route với verified aud.
- Hoặc tách applications/RS theo resource boundary.

**Resource audience là thuộc tính của nơi API được bảo vệ**, không phải một String ngẫu nhiên do Client gửi trong request.

### 14.3. Custom authorities cần kiểm soát

Một introspection response có thể chứa `roles`/`permissions` như extension. Không tự chuyển mọi chuỗi chưa được bảo vệ thành `ROLE_ADMIN`; chỉ ánh xạ từ AS đã xác minh, đúng issuer/tenant/client và policy được review. Scope OAuth không phải toàn bộ hệ thống RBAC.

## 15. Đọc thông tin authenticated principal ở Controller

Trong RS, controller có thể nhận `Authentication`:

```java
package example.tasks.api;

import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tasks")
public class TasksController {

    @GetMapping("/me")
    public Map<String, Object> me(Authentication authentication) {
        // Chỉ minh họa truy cập principal.
        // Không trả full principal attributes ra public API trong production.
        return Map.of(
            "principalName", authentication.getName(),
            "authenticated", authentication.isAuthenticated()
        );
    }
}
```

**Đây là demo**, không phải authorization logic đầy đủ. `authentication.getName()` có thể phản ánh `sub` hoặc tên principal theo converter; không coi nó là email/user ID ổn định giữa mọi issuer.

### 15.1. Không trả introspection payload trực tiếp ra API

`OAuth2AuthenticatedPrincipal` có thể chứa `sub`, `client_id`, `scope` và metadata tùy biến. Nếu endpoint debug trả `authentication.getPrincipal().toString()` hoặc mọi attributes, có thể làm lộ profile hoặc token metadata cho Client.

### 15.2. Principal thực sự đại diện cho ai?

Với `client_credentials`, principal có thể đại diện cho **Client/service**, không phải người dùng cuối. Không mặc định `authentication.getName()` là tài khoản người dùng để truy vấn data.

## 16. Method security và quyền trên đối tượng

HTTP security như:

```java
.requestMatchers(HttpMethod.GET, "/api/tasks/**")
    .hasAuthority("SCOPE_tasks:read")
```

chỉ bảo vệ **loại thao tác**; nó không chứng minh token `user-42` được xem `task-99` thuộc `user-77`.

### 16.1. Bật method security

```java
package example.tasks.security;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
```

### 16.2. Kiểm quyền sở hữu

```java
package example.tasks.service;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class TaskQueryService {

    @PreAuthorize(
        "hasAuthority('SCOPE_tasks:read') and " +
        "@taskPermission.canRead(authentication, #taskId)"
    )
    public TaskDto readTask(String taskId) {
        // Tầng repository vẫn giới hạn tenant và object.
        return findAuthorizedTask(taskId);
    }

    private TaskDto findAuthorizedTask(String taskId) {
        // Phần truy vấn domain chỉ minh họa.
        throw new UnsupportedOperationException("Implement domain lookup");
    }
}
```

`TaskDto` và `taskPermission` là **thành phần ứng dụng giả định**, phải được triển khai/đăng ký riêng; đoạn code minh họa placement của authorization, không phải project có thể build nguyên khối.

### 16.3. `taskPermission.canRead(...)` cần kiểm những gì?

- Trusted principal/issuer/tenant được ánh xạ đúng.
- Task tồn tại trong tenant của caller.
- Owner/team membership và hành động read được phép.
- Chính sách dữ liệu nhạy cảm/đã khóa/lưu trữ nếu có.
- Không tin `X-Tenant-ID` hoặc `userId` từ Client như nguồn quyền duy nhất.

**`@PreAuthorize` cũng không thay chính sách truy vấn DB** nếu service có thể bị gọi ở đường khác hoặc object được đọc qua query không lọc tenant. Defense in depth giúp giảm BOLA/IDOR.

## 17. 401 và 403: phân biệt authentication với authorization

| Tình huống | HTTP điển hình | Giải thích |
|---|---|---|
| Không gửi Bearer token tới protected API | `401 Unauthorized` | Chưa có authenticated principal phù hợp. |
| Token unknown, expired hoặc revoked | `401 Unauthorized` | AS không chấp nhận token, hoặc token validation failed. |
| Bearer token malformed/transport sai | `400` hoặc `401` theo RFC/profile và parser/error handler. | Không nhất thiết là grant bị revoke. |
| Token active nhưng thiếu `SCOPE_tasks:read` | `403 Forbidden` | Đã xác thực nhưng thiếu authority. |
| Token active, scope đúng nhưng không sở hữu task | `403` hoặc safe `404` theo domain policy. | Object authorization chặn. |
| AS introspection HTTP 401 do RS secret sai | Không xác minh được; fail closed. | Dependency authentication failure, không coi bearer token inactive đã xác minh. |
| AS timeout/5xx và không có cache còn hợp lệ | Không xác minh được; fail closed. | HTTP status phụ thuộc explicit exception mapping; `503` có thể phù hợp. |

### 17.1. Bearer challenge

Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
```

Ví dụ thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="tasks:read"
```

Các header minh họa semantics RFC 6750; định dạng thực tế tùy Spring configuration và profile. Không trả thông tin như raw token, user email hoặc chi tiết “token thuộc user X nhưng bị revoke bởi admin Y” trong public response.

### 17.2. Custom error handlers phải giữ ranh giới

Nếu cần JSON API error thống nhất, có thể tùy biến `AuthenticationEntryPoint` và `AccessDeniedHandler`. Nhưng hãy giữ:

- Phân biệt missing/invalid token và authenticated-but-forbidden.
- Bearer `WWW-Authenticate` phù hợp khi cần.
- Không trả `200` rồi nhúng `error` JSON cho failure.
- Không log raw token hoặc toàn bộ exception với credentials.
- Không cho phép fallback anonymous sau introspection timeout.

## 18. CSRF và SessionCreationPolicy: đừng tắt bảo vệ sai trường hợp

### 18.1. Stateless Bearer-only API

Nếu route **chỉ chấp nhận Bearer token được Client chủ động đặt trong header** và không dùng browser cookies để xác thực, việc tắt CSRF cho API chain stateless thường phù hợp:

```java
http
    .csrf(AbstractHttpConfigurer::disable)
    .sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
    );
```

**CSRF không được bật hay tắt chỉ dựa trên tên "OAuth"**. Phải xem trình duyệt có tự đính kèm credential vào request hay không.

### 18.2. BFF/cookie-based session

Nếu frontend dùng cookie phiên để gọi backend và browser tự gửi cookie, **CSRF protection vẫn quan trọng** cho các thao tác thay đổi dữ liệu. Không copy `csrf.disable()` từ token-only API sang tất cả routes BFF.

### 18.3. Stateless không bảo đảm không có mọi cookie

`SessionCreationPolicy.STATELESS` nói Spring Security không tạo/dùng HTTP session để lấy SecurityContext theo chính sách; nó **không xóa toàn bộ cookies hoặc session do thư viện/ứng dụng khác tạo**. Cần test thực tế `Set-Cookie`, gateway và code nghiệp vụ.

### 18.4. CSRF và CORS khác nhau

- **CSRF**: chống request mạo danh do browser tự mang credential.
- **CORS**: kiểm JavaScript origin nào được đọc response cross-origin.
- **OAuth bearer validation**: xác thực token và authorization.

CORS không thay token validation và CSRF không tự kiểm scope.

## 19. CORS khi browser gọi Resource Server

Nếu có browser Client trực tiếp gọi `https://tasks-api.example.com` từ origin ứng dụng khác, CORS cần được cấu hình phù hợp **đúng origins, methods và headers**.

```java
@Bean
org.springframework.web.cors.CorsConfigurationSource corsSource() {
    var config = new org.springframework.web.cors.CorsConfiguration();

    config.setAllowedOrigins(
        java.util.List.of("https://app.example.com")
    );
    config.setAllowedMethods(
        java.util.List.of("GET", "POST", "DELETE", "OPTIONS")
    );
    config.setAllowedHeaders(
        java.util.List.of("Authorization", "Content-Type")
    );

    var source =
        new org.springframework.web.cors.UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
```

Với API chain, có thể bật `http.cors(Customizer.withDefaults())` để tích hợp CORS khi đã có `CorsConfigurationSource` hợp lệ.

### 19.1. Preflight requests

Preflight `OPTIONS` do browser gửi thường **không mang bearer token**. CORS processing cần được đặt đúng thứ tự để preflight hợp lệ không bị authentication requirement chặn sai. Đừng giải quyết bằng `anyRequest().permitAll()` cho cả API.

### 19.2. Không dùng CORS wildcard để “bảo mật token”

CORS không phải cơ chế phòng attacker dùng cURL/server-to-server có token. `Access-Control-Allow-Origin: *` không khiến token tự hợp lệ, nhưng CORS quá rộng có thể làm lộ response tới script origin không mong muốn khi kịch bản khác cho phép.

### 19.3. Cookie/credentials cần policy riêng

Nếu dùng BFF cookie và browser `credentials: include`, cấu hình CORS cho cookies cần origin allowlist, cookie policies và CSRF. Không tự trộn Cookie-based session và Bearer-only rules trong cùng một chain mà chưa threat-model.

## 20. Opaque token và JWT: chọn đúng Resource Server mode

Spring Security hỗ trợ cả opaque và JWT Resource Server:

```java
// Opaque:
.oauth2ResourceServer(oauth2 -> oauth2
    .opaqueToken(Customizer.withDefaults())
)

// JWT, cấu hình ở chain khác nếu ứng dụng thực sự dùng JWT:
.oauth2ResourceServer(oauth2 -> oauth2
    .jwt(Customizer.withDefaults())
)
```

**Không dùng hai đoạn trên thay thế ngẫu nhiên dựa vào token có dấu chấm hay không.** Token format và validation trust model phải do AS/RS contract quy định.

| Nội dung | Opaque mode | JWT mode |
|---|---|---|
| Verification | Introspection tới AS/nguồn tin cậy. | Verify signature/issuer/audience/exp theo cấu hình JWT decoder/validators. |
| Metadata | Principal từ introspection response. | Claims trong JWT đã verify. |
| Revocation trước expiry | AS đổi token state; RS cache nếu có gây trễ. | Offline JWT cần thêm status/blocklist/epoch hoặc chờ `exp`. |
| Dependency | AS introspection availability, network latency. | JWKS/key rotation, local verifier/claims policy. |
| Scope mapping | `SCOPE_` từ introspection metadata theo converter. | `SCOPE_` từ JWT claims theo converter. |
| Privacy | Claims ít lộ từ token value. | Signed JWT payload thường đọc được; JWE khác. |

### 20.1. Đúng token type tại RS

RS không được chấp nhận **refresh token** hoặc **ID token** thay access token. AS introspection và RS phải có contract rõ về token type, issuer/recipient, v.v. Nếu AS cùng chấp nhận nhiều token types, hãy xác định policy đủ chặt; `active=true` đơn độc chưa hẳn đủ.

### 20.2. Không dùng JWT parser để "xem thử opaque token"

Opaque token không bắt buộc có cấu trúc JWT. Không lấy substring/split, Base64 decode hoặc so format để quyết định một token có quyền gì. Tin kết quả từ AS được xác thực và chính sách RS.

## 21. Caching introspection: SecurityFilterChain không tự đảm bảo revocation SLO

Opaque token có thể đòi hỏi network call đến AS cho mỗi token validation; việc sử dụng **cache** là một quyết định kiến trúc riêng.

### 21.1. Những gì nên cache?

Khi AS trả `active=true` cùng metadata đã verify, RS có thể cache trong thời gian ngắn theo policy. Cần:

- Key dựa trên protected token digest, **không raw token**.
- Partition theo trusted issuer, RS/recipient/audience policy và tenant khi cần.
- TTL không vượt remaining `exp` hoặc revocation staleness budget.
- Chỉ lưu minimal metadata cần authorization.
- Invalidation hoặc bounded TTL cho revoke/grant change.
- Version/epoch/tombstone để tránh stale data hồi sinh token.
- Giới hạn negative cache cardinality do attacker gửi token rác.

### 21.2. Công thức TTL minh họa

```text
effective_positive_cache_TTL <= min(
    configured_cache_TTL,
    remaining_token_lifetime,
    acceptable_revocation_staleness
)
```

Không phải công thức RFC bắt buộc; đó là guardrail. Nếu có clock skew, asynchronous events hoặc multi-region replication, cần đánh giá thêm ordering/consistency.

### 21.3. Những rủi ro khi caching

| Rủi ro | Hậu quả | Kiểm soát |
|---|---|---|
| Token bị revoke, RS cache `active=true` còn hạn. | RS có thể chấp nhận token sau AS revoke commit. | TTL ngắn, invalidation và SLO đo được. |
| Cache key chỉ theo token, không issuer/recipient. | Cache metadata sai resource/tenant. | Partition trust context. |
| Cache value chứa toàn bộ introspection response. | Lộ PII và metadata quá mức. | Selective metadata projection. |
| Stale read ghi lại `active=true` sau invalidation. | Token "sống lại" trong cache. | Version/tombstone/CAS. |
| AS timeout nhưng RS dùng entry đã hết hạn. | Fail open trên dữ liệu không còn đáng tin. | Không dùng expired positive cache theo policy. |
| Negative cache cho mọi random token. | Memory exhaustion. | Rate limit, bounded size/TTL/admission. |

### 21.4. Cache không được quyết định object authorization

`scope=tasks:read` có thể cache ngắn hạn, nhưng quyền trên `task-42` thay đổi độc lập; đừng cache kết luận “user được đọc mọi task” chỉ từ token. Domain authorization cần data version/owner policy thích hợp.

## 22. Fail closed khi AS introspection gặp sự cố

Nếu AS timeout, RS không có bằng chứng token còn active. Không được:

```text
try introspection
catch timeout:
    return authenticatedPrincipal("unknown", SCOPE_admin)
```

Hoặc:

```text
if (introspectionUnavailable) {
    skipAuthAndCallController();
}
```

Đây là **fail-open vulnerability**.

### 22.1. Quy tắc an toàn

- Nếu có **verified cache entry còn hạn** theo policy, có thể dùng trong cửa sổ đã thiết kế.
- Nếu không có, **fail closed**, không trả quyền.
- Phân biệt HTTP 401 của AS cho introspection credential với `active=false` của token.
- Không tự retry vô hạn trên mỗi API request khi AS lỗi.
- Timeout, connection pool, bulkhead, circuit breaker và rate limit phải được cấu hình phù hợp.
- Xem xét `503 Service Unavailable` nếu contract muốn phân biệt dependency outage với invalid token, nhưng phải tự cấu hình error handling an toàn theo Spring version.

### 22.2. Tránh cache stampede

Một token T có 1.000 concurrent requests mà cache vừa hết hạn có thể tạo 1.000 introspection calls. Có thể dùng **single-flight/coalescing** theo cache key, nhưng không dùng một kết quả metadata sai recipient hoặc không kiểm version.

### 22.3. AS token store và RS cache đều có staleness

RS cache chỉ là một lớp. AS có thể cũng cache token metadata hoặc đọc DB replica cũ. Khi AS revoke, cần đảm bảo query authoritative đúng, consistency cho revoke state và đo end-to-end.

## 23. Revocation: filter chain biết token đã bị thu hồi bằng cách nào?

Opaque token cho phép AS thay đổi câu trả lời introspection:

```text
Trước revoke:
    introspect(T) -> active=true

AS commit revoke(T)

Sau khi RS thấy trạng thái mới:
    introspect(T) -> active=false
```

Nếu RS có cache active cũ, nó có thể chưa gọi AS ở request tiếp theo. Điều này tạo **revocation propagation lag**.

### 23.1. Không nhầm token expiration với revocation

- `exp`: token hết hạn theo mốc thời gian.
- `revoked`: bị vô hiệu trước hạn.
- `inactive`: AS trả `active=false`, không luôn tiết lộ lý do.
- `RS cache positive`: bản sao trạng thái cũ còn hạn theo chính sách.

### 23.2. Revocation SLO

Ví dụ một sản phẩm cam kết RS ngừng chấp nhận token bị revoke trong tối đa **5 giây**. Đây là **con số giả định của tình huống**, không phải chuẩn RFC. Hệ thống phải đo từ **AS revoke commit** tới **RS API deny**, gồm cache, event delay, replica lag và các vùng triển khai.

### 23.3. Refresh family compromise

Nếu refresh token bị đánh cắp và reuse, AS có thể revoke refresh family/grant. Việc đó **không tự khiến mọi access token ở mọi RS inactive tức thì**; cascade policy và introspection/cache behavior phải được xác định rõ.

### 23.4. Tránh bypass security chain để “giải quyết revoke chậm”

Không di chuyển auth token check ra khỏi SecurityFilterChain rồi chỉ kiểm “token tồn tại trong local cache” mà không có version/expiry/revoke policy. Cách đó có thể làm việc thu hồi khó hơn.

## 24. Các lớp xác thực và authorization trong Tasks API

Một request `DELETE /api/tasks/42` cần ba tầng:

```text
Tầng 1 — Token validity:
    bearer token present
    AS introspection active=true
    trusted issuer / type / expiration / sender binding

Tầng 2 — OAuth authorization:
    aud includes Tasks API
    scope includes tasks:delete
    Client policy phù hợp

Tầng 3 — Business authorization:
    principal belongs to tenant of task 42
    principal can delete task 42
    task state permits deletion
```

```mermaid
flowchart TD
    R[DELETE /api/tasks/42] --> A{Token active và hợp lệ?}
    A -->|Không| A1[401]
    A -->|Có| B{Issuer và audience Tasks đúng?}
    B -->|Không| B1[401]
    B -->|Có| C{SCOPE_tasks:delete?}
    C -->|Không| C1[403]
    C -->|Có| D{Tenant / ownership / policy hợp lệ?}
    D -->|Không| D1[403 hoặc safe 404]
    D -->|Có| E[Thực thi DELETE]
```

Tầng 3 là phần framework không thể tự suy chính xác chỉ từ `scope`; cần domain model và authorization logic của ứng dụng.

## 25. Multi-tenant và nhiều Authorization Servers

Trong một doanh nghiệp, Tasks API có thể phục vụ nhiều tenants hoặc hợp tác với nhiều AS. Nếu mỗi tenant dùng issuer khác nhau, một `OpaqueTokenIntrospector` chỉ cố định AS có thể không đủ, nhưng **không được tự động tin issuer do Client khai**.

### 25.1. Nguy cơ SSRF và token leakage

Không làm:

```text
GET /api/tasks
X-Introspection-URL: https://attacker.example/introspect
Authorization: Bearer T

RS:
    POST raw T tới URL trong X-Introspection-URL
```

Nếu RS tin header, attacker có thể khiến RS gửi raw bearer token tới host không tin cậy.

### 25.2. Thiết kế multi-AS đúng

- Có trusted issuer/tenant registry cấu hình hoặc discovery được xác minh.
- Chọn AS dựa trên routing/domain/tenant context **đã được xác thực**.
- Tách introspection credentials theo issuer và least privilege.
- Kiểm issuer/binding của response theo contract.
- Partition caches theo issuer, tenant và resource.
- Test token issued by AS-A không tự hợp lệ tại resource chỉ tin AS-B.

### 25.3. `client_id` không phải người dùng

`client_id` cho biết Client phát sinh grant theo thông tin AS; không chứng minh bearer presenter là Client ban đầu hoặc là user sở hữu object. Với client credentials, principal là service; với authorization code, có thể có user subject.

## 26. Custom authorities và mapping roles: cảnh giác privilege escalation

AS có thể trả một trường custom:

```json
{
  "active": true,
  "scope": "tasks:read",
  "roles": ["TASKS_VIEWER"],
  "tenant_id": "tenant-A",
  "aud": "https://tasks-api.example.com"
}
```

Nếu ứng dụng chuyển `roles` thành Spring authorities, cần:

- Chỉ tin verified introspection response từ AS đã xác thực.
- Kiểm issuer/tenant/client và schema/type.
- Có allowlist các roles mà RS được công nhận.
- Không tự map bất kỳ string trong token/request thành `ROLE_SUPER_ADMIN`.
- Kiểm object/tenant permissions ở domain layer.
- Có unit tests cho roles không tồn tại, duplicate roles, malformed JSON và privilege escalation attempts.

### 26.1. Scope và role là hai trục khác nhau

Một user có role `TASKS_ADMIN` có thể được cấp token chỉ `tasks:read` cho một Client cụ thể. RS không nên dùng role để tự tăng scope vượt grant; phải xác định rõ phép giao giữa **OAuth grant** và **domain permission**.

## 27. SecurityFilterChain và bảo vệ các đường phụ

Ngoài `/api/tasks/**`, cần review:

- `/actuator/**`: chỉ mở endpoints cần thiết.
- `/error` và error dispatchers: không lộ internal stacktrace/token metadata.
- `/swagger-ui/**`, `/v3/api-docs/**`: quyền truy cập theo môi trường/chính sách.
- `/internal/**`: không tự coi đường nội bộ an toàn nếu gateway bypass.
- `/admin/**`: authentication mạnh và per-target authorization.
- Static resources/callback routes nếu cùng ứng dụng: có cần CSRF/session khác không?
- Servlet forwards: phải kiểm filter chain/security context khi dispatcher type khác.

### 27.1. "Không có filter chain match" là lỗ hổng

Nếu API mới thêm `/v2/tasks` nhưng các chains chỉ bảo vệ `/api/**` và không có fallback, request có thể bỏ qua Spring Security. Luôn test routes mới.

### 27.2. Gateway auth không thay backend trust boundary

Nếu API Gateway đã introspect token và gắn `X-Verified-Subject`, backend chỉ nên tin header đó qua trusted authenticated channel, header sanitization và không có đường direct bypass. Không nhận header từ Internet như identity.

### 27.3. Reverse proxy và header size

Proxy có thể thay đổi/mất `Authorization` header hoặc chuyển request tới endpoint sai. Cần test hop-by-hop transport, TLS, headers và response code, không chữa bằng query token.

## 28. Bảo vệ thông tin nhạy cảm khi logging SecurityFilterChain

Không ghi:

- Raw `Authorization: Bearer T`.
- Raw Client secret của RS khi introspection.
- Token string hoặc token response trong exception.
- Full introspection JSON chứa `sub`, email, device hoặc metadata không cần.
- Full URL/query nếu có access token/callback code.

### 28.1. Log bảo mật có cấu trúc

```json
{
  "event_type": "resource_server.authorization_decision",
  "request_id": "req-93",
  "route_template": "/api/tasks/{id}",
  "http_method": "DELETE",
  "issuer_partition": "auth-main",
  "client_category": "web-bff",
  "auth_result": "DENIED_INSUFFICIENT_SCOPE",
  "introspection_status": "SUCCESS_ACTIVE",
  "expected_audience": "tasks-api",
  "cache_source": "MISS"
}
```

Ví dụ không ghi user ID và token fingerprint nếu không cần cho event đó. Nếu cần forensic correlation, dùng protected HMAC fingerprint trong hệ thống có phân quyền/retention.

### 28.2. Spring Security DEBUG logs

Trong môi trường phát triển có kiểm soát, DEBUG logging có thể giúp thấy chain nào được chọn, rules nào áp dụng hoặc authentication flow. **Không bật DEBUG/TRACE rộng rãi kéo dài ở production** nếu không review chi tiết log data và quyền truy cập.

### 28.3. Expose stacktrace và error body

Custom `@ControllerAdvice` có thể vô tình trả internal exception message ra Client. Security failures không nên tiết lộ introspection URI/secret, token ID, subject của token bị từ chối hoặc chi tiết TLS path.

## 29. Kiểm thử với MockMvc và `spring-security-test`

Test cần kiểm cả **HTTP authorization rules** lẫn **integration với AS introspection**. Hai lớp test không thay thế nhau.

### 29.1. MockMvc với opaque token giả lập

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TasksSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readScopePermitsTasksRead() throws Exception {
        mvc.perform(get("/api/tasks/me")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_tasks:read")
                )))
            .andExpect(status().isOk());
    }

    @Test
    void writeScopeDoesNotImplyReadScope() throws Exception {
        mvc.perform(get("/api/tasks/me")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_tasks:write")
                )))
            .andExpect(status().isForbidden());
    }

    @Test
    void noTokenReturnsUnauthorized() throws Exception {
        mvc.perform(get("/api/tasks/me"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Lưu ý:** `opaqueToken()` là **test request post-processor** tạo simulated authentication/principal để kiểm MVC authorization; nó **không thay thế integration test introspection tới AS**. Test cần có demo endpoint tương ứng và SecurityFilterChain trong application context; dùng đúng Test class/imports của Spring Security version.

### 29.2. Vì sao `@WithMockUser` chưa đủ?

`@WithMockUser` tạo mock Spring Security user, có thể kiểm method authorization nhưng không chứng minh Bearer token resolver, OAuth scope mapping hoặc introspection flow. Đối với bài toán opaque token, nên có test mô phỏng **Bearer token** cùng test thực qua mock AS.

### 29.3. Integration test với AS introspection giả lập

Dùng một test HTTP server phù hợp (WireMock/MockWebServer hoặc tương đương) để RS gọi `POST /introspect` thật trong môi trường kiểm thử:

```text
Given: client GET /api/tasks/me, Authorization: Bearer T

AS test responses:
  A. 200 {"active":true, "aud":"tasks-api", "scope":"tasks:read"}
  B. 200 {"active":false}
  C. 200 {"active":true, "aud":"billing-api", "scope":"tasks:read"}
  D. 200 {"active":true, "aud":"tasks-api", "scope":"billing:read"}
  E. HTTP 401 for introspection caller
  F. HTTP 500 / timeout
  G. malformed JSON or active="true"

Expect:
  A -> authorized if all other policies pass
  B -> 401
  C -> rejected due audience check
  D -> 403 due missing scope, if audience valid
  E/F/G -> fail closed (HTTP status per explicit mapping)
```

Các responses rút gọn chỉ phục vụ ý tưởng test; nếu implementation yêu cầu thêm `exp`/issuer/token type, dữ liệu test phải đáp ứng contract. Không tin request mock nói rằng policy đã được triển khai chỉ vì test có expected comment.

## 30. Unit test cho audience / issuer / scope policy

### 30.1. Audience String và Collection

```text
Expected audience: https://tasks-api.example.com

Input "https://tasks-api.example.com"
    -> allow (khi token active và các điều kiện khác đạt)

Input ["https://tasks-api.example.com", "https://reports-api.example.com"]
    -> tùy resource policy multi-audience, ít nhất exact match

Input "https://tasks-api.example.com.attacker.test"
    -> reject

Input ["https://billing-api.example.com"]
    -> reject

Input null / unexpected type
    -> reject khi contract yêu cầu aud
```

### 30.2. Scope match chính xác

```text
Grant scope: "tasks:read"
Required:    "tasks:read"       -> match

Grant scope: "tasks:read-all"
Required:    "tasks:read"       -> must NOT match

Grant scope: "tasks:read"
Required:    "tasks:delete"     -> reject

Grant scope: "billing:read"
Required:    "tasks:read"       -> reject
```

Đừng dùng `String.contains("tasks:read")` để kiểm scope; cần parse danh sách scope thành tokens rồi so exact.

### 30.3. Tenant và subject

- Token tenant A truy cập task tenant B → reject.
- Token subject user 42 truy cập task user 77 → reject nếu không có quyền rõ.
- Token từ issuer B nhưng RS route chỉ tin issuer A → reject.
- Client Credentials token không có user `sub` → không cho truy cập user-scoped API bằng phỏng đoán.

## 31. Ma trận kiểm thử SecurityFilterChain

| # | Kịch bản | Kết quả an toàn mong đợi |
|---|---|---|
| 1 | GET Tasks với scope read và token active. | `200` nếu object policy cho phép. |
| 2 | GET Tasks không có token. | `401`. |
| 3 | GET Tasks với Bearer token giả. | `401`, không lộ token trong logs. |
| 4 | GET Tasks với `active=false`. | `401`. |
| 5 | GET Tasks với scope write nhưng thiếu read. | `403`. |
| 6 | DELETE Tasks với scope delete, đúng object. | Được phép theo domain policy. |
| 7 | DELETE Tasks thiếu scope delete. | `403`. |
| 8 | PATCH Tasks chưa được khai báo. | Default deny. |
| 9 | GET `/api/tasks/me` cùng `opaqueToken()` test processor. | Test authorization rule đạt; không coi đã test network introspection. |
| 10 | AS introspection trả HTTP 401 do RS secret sai. | Fail closed, ghi dependency auth error. |
| 11 | AS introspection timeout/5xx. | Không permit; lỗi dịch vụ theo policy. |
| 12 | AS trả malformed response. | Không authenticated principal. |
| 13 | `active` là string `"true"`. | Reject malformed schema. |
| 14 | Token active nhưng aud Billing. | Reject tại Tasks. |
| 15 | Token active nhưng thiếu aud theo contract. | Reject hoặc verified binding tương đương; không đoán. |
| 16 | Aud URL có prefix giả `.attacker.test`. | Exact match reject. |
| 17 | Token `exp` đã qua. | Reject, kể cả positive cache cũ. |
| 18 | Token revoked, AS đã chuyển active false. | RS reject sau propagation theo SLO. |
| 19 | Token revoked, RS positive cache chưa hết TTL. | Đo revocation lag, không vượt SLO. |
| 20 | DPoP/mTLS-bound token thiếu proof. | Reject nếu profile yêu cầu sender binding. |
| 21 | Token Tasks trình tại Billing API. | Billing reject wrong audience. |
| 22 | Token đúng scope nhưng sai tenant. | Object/tenant authorization reject. |
| 23 | Token đúng scope nhưng không sở hữu task. | Domain authorization reject. |
| 24 | `client_id` từ token là confidential service. | Không tự coi là user chủ thể. |
| 25 | Request query `?access_token=T` trong API policy chỉ nhận header. | Không chấp nhận query fallback. |
| 26 | Request chứa header token A và query token B. | Không chọn token tùy tiện; reject theo policy. |
| 27 | Header `Authorization` bị proxy strip. | API deny, không fail open. |
| 28 | Introspection URL bị sửa qua untrusted request header. | Không gửi token tới attacker host. |
| 29 | RS introspection client secret bị rotate sai. | Dependency auth failure, không mở auth bypass. |
| 30 | Multi-chain `@Order` khiến fallback match trước API. | Test phát hiện chain lựa chọn sai. |
| 31 | `/api/v2/**` nằm ngoài `/api/**`. | Fallback deny hoặc phải được khai báo phù hợp. |
| 32 | Broad `permitAll("/api/**")` trước scope rules. | Security test fail, sửa rule order. |
| 33 | Public health endpoint không có token. | Permit đúng path/method. |
| 34 | Public health endpoint có malformed Bearer token. | Kết quả theo filter behavior đã test; không mặc định permit. |
| 35 | Admin endpoint ngoài API matcher. | Protected by admin/fallback chain, không public. |
| 36 | Actuator env/metrics endpoints. | Không bị permit vô ý. |
| 37 | Browser preflight OPTIONS tới API. | CORS preflight xử lý đúng, không permit mọi request khác. |
| 38 | CSRF đối với cookie-based BFF. | CSRF protection hoạt động; không copy disable từ Bearer API. |
| 39 | Bearer-only stateless API. | Không dựa vào session cookie để cho phép. |
| 40 | Direct backend request giả `X-Verified-Subject`. | Không tin header trái nguồn. |
| 41 | Spring method `@PreAuthorize` trên TaskService. | Thiếu quyền bị từ chối kể cả khi HTTP route permit. |
| 42 | Scope `tasks:read-all`, required `tasks:read`. | Không match substring. |
| 43 | Custom role mapping từ introspection extension. | Không tạo ADMIN authority từ untrusted field. |
| 44 | Two AS issuers và token cùng format. | Trusted issuer context được kiểm đúng. |
| 45 | Cache key thiếu recipient/tenant partition. | Test phát hiện metadata mix-up. |
| 46 | Cache stale write sau revoke invalidation. | Version/tombstone ngăn hồi sinh token. |
| 47 | AS cache/outage tạo fallback active=true. | Fail closed. |
| 48 | Access token hết TTL nhưng `scope` vẫn ở cache. | Không cho API dùng token quá hạn. |
| 49 | Anomaly token từ IP lạ. | Không kết luận theft chỉ theo IP; theo policy evidence. |
| 50 | Bearer access token được dùng 20 lần hợp lệ. | Không coi token equality là malicious replay. |
| 51 | Refresh token bị gửi đến RS. | Không chấp nhận sai token type/profile. |
| 52 | JWT ID token gửi tới opaque RS. | Không tự accept vì token có format JWT. |
| 53 | Client log toàn bộ principal attributes. | Privacy/security tests phát hiện PII/token metadata leakage. |
| 54 | TRACE logs chứa token/secret. | Redaction/retention tests phát hiện. |
| 55 | AS trả scope có whitespace và nhiều values. | Authority mapping đúng contract. |
| 56 | Error body lộ introspection URI/credential. | Không expose sensitive internals. |
| 57 | Health GET đi qua fallback, POST /actuator/health. | POST không được permit nếu policy chỉ GET. |
| 58 | Spring Boot auto config bị thay bởi custom chain. | Bearer introspection vẫn được bật rõ ràng. |
| 59 | Dispatcher/error/forward routes. | Không tạo bypass trái security policy. |
| 60 | Synthetic e2e: issue → use → revoke → RS deny. | Status và scope/aud/object behavior đo được đến cache SLO. |

### 31.1. Tests dựa trên response status không đủ

Một `200` có thể đến từ wrong chain hoặc mocked security context, không chứng minh token thật đã được kiểm AS. Test cần assert:

- Chain nào match.
- AS introspection có được gọi trong integration flow.
- Phản hồi `active` và metadata được diễn giải đúng.
- Authorization route/method/scope.
- Object/tenant policy.
- Không log raw token.
- Token revoke/expired thật sự bị reject.

### 31.2. Test fallback

Tạo một endpoint giả `/unprotected-debug` trong test app. Đảm bảo fallback `denyAll` khiến request không chạy controller logic. Đây là cách phát hiện lỗ hổng do chain match hẹp.

## 32. Troubleshooting: lỗi thường gặp và cách tìm nguyên nhân

| Triệu chứng | Khả năng | Cách kiểm |
|---|---|---|
| Gọi API không Bearer vẫn `200`. | Broad `permitAll`, chain không match, gateway bypass, test mock context. | Liệt kê chains/order/matchers, negative request. |
| Có Bearer hợp lệ vẫn `401`. | AS trả inactive, RS credential sai, aud custom reject, expired, URL introspection/TLS lỗi. | Inspect safe status/log/AS audit. |
| Có token `scope=tasks:read` nhưng `403`. | Sai prefix `SCOPE_`, rule khác, method/business policy. | Kiểm authorities được ánh xạ và route rule. |
| Token Billing được dùng tại Tasks `200`. | Thiếu audience validation. | Bổ sung exact aud policy/test. |
| Chỉ một endpoint không yêu cầu token. | Matcher pattern/method hoặc fallback gap. | Test path normalization/HTTP methods. |
| Sau custom `SecurityFilterChain` token auth ngừng chạy. | Quên `oauth2ResourceServer().opaqueToken()`. | Kiểm chain được chọn và filters. |
| AS timeout tạo `401` nhưng dashboard nói token revoked. | Hệ thống đang nhầm dependency error và inactive. | Tách error classes, audit chính xác. |
| Revoke rồi vẫn `200` vài giây. | RS/AS cache, propagation lag. | Đo AS commit → RS deny, TTL/SLO. |
| Browser CORS preflight fail. | CORS integration/thứ tự xử lý chưa đúng. | Test OPTIONS và allowed origins/headers. |
| Session cookie BFF bị CSRF. | Đã tắt CSRF toàn bộ từ ví dụ stateless. | Chia chain/CSRF policies. |
| Client gửi token trong query. | Middleware legacy chấp nhận fallback. | Chặn query method, chuyển header. |
| Redirect tới login HTML thay vì `401` JSON. | Form-login/default security chain bị match. | Kiểm `@Order` và authentication entry point. |
| `@PreAuthorize` không chạy. | Chưa bật method security hoặc invocation/proxy limitations. | EnableMethodSecurity, gọi qua Spring proxy, test service. |
| Principal name không như mong đợi. | `sub`/name attribute mapping theo converter. | Đọc trusted principal contract, không đoán email. |
| API chạy được từ edge nhưng direct backend bypass. | Gateway-only authorization, network boundary sai. | Chặn direct access và verified headers. |

### 32.1. Không sửa bằng `permitAll()`

Khi `401` do AS lỗi, tạm đổi `anyRequest().permitAll()` để giữ uptime là **fail-open**. Nên xử lý credential, timeout, HA, cache policy và HTTP dependency error mapping.

### 32.2. Không tắt TLS verification

Nếu AS certificate lỗi, sửa truststore/certificate chain hoặc endpoint host; không đặt `trustAllCertificates=true` trong production để introspect cho qua.

### 32.3. Không log raw token để debug

Có thể log request ID, issuer partition, outcome class, AS HTTP status, latency và token HMAC fingerprint có kiểm soát. Không ghi Bearer token, introspection Basic credentials hoặc full request headers.

## 33. Quan sát vận hành và SLO

Các metric gợi ý:

| Metric | Mục đích |
|---|---|
| `resource_server_auth_success_total` | Theo dõi authentication thành công. |
| `resource_server_auth_failure_total{reason_class}` | Phân biệt missing/malformed/inactive/dependency error. |
| `resource_server_authorization_denied_total{route,scope_class}` | Đo thiếu quyền ở RS. |
| `introspection_requests_total{issuer,outcome}` | Lưu lượng và lỗi AS introspection. |
| `introspection_latency_seconds{issuer}` | Độ trễ p95/p99 theo AS. |
| `introspection_dependency_errors_total` | AS timeout/TLS/401/5xx khác với token inactive. |
| `introspection_cache_hit_ratio` | Tác động cache hiệu năng/availability. |
| `revocation_effective_delay_seconds{region}` | AS revoke commit tới RS deny. |
| `security_chain_fallback_denied_total` | Tìm routes chưa được policy khai báo. |
| `bearer_wrong_audience_total` | Phát hiện token substitution/misrouting. |
| `authz_object_denied_total` | Theo dõi domain-level policy denies. |
| `token_credential_leakage_findings_total` | Số phát hiện raw secret/token trong traces/logs. |

Không dùng raw token, user email, full IP hoặc token fingerprint làm metric label có cardinality cao. Chi tiết forensic chỉ nên ở audit được phân quyền, có retention.

### 33.1. Những SLO cần tách

- **Availability của introspection**: AS endpoint có phản hồi hợp lệ không?
- **Latency của authentication**: người dùng/API chờ bao lâu?
- **Revocation propagation**: token bị chặn tại RS sau AS revoke commit trong bao lâu?
- **Authorization correctness**: wrong aud/scope/tenant có luôn bị từ chối không?
- **Log/metadata privacy**: không có raw tokens trong collectors/vendors ngoài phạm vi.

Uptime cao nhưng token sai audience được phép vào API không phải hệ thống an toàn.

## 34. Checklist code review cho SecurityFilterChain

1. Ứng dụng là **Servlet** hay WebFlux? Có đúng `SecurityFilterChain` vs `SecurityWebFilterChain` không?
2. Những HTTP routes nào nằm trong chain? Có chain fallback không?
3. Thứ tự `@Order` có khiến chain sai match trước API không?
4. `securityMatcher` và `requestMatchers` có dùng đúng mục đích không?
5. Có rule `permitAll` quá rộng trước rules đòi scope không?
6. `anyRequest().denyAll()` hoặc alternative default deny có đúng không?
7. API chain có bật `oauth2ResourceServer().opaqueToken()` rõ ràng không?
8. `application.yml` có introspection URI và credential đúng môi trường, không hardcode secret không?
9. Introspection dùng HTTPS, TLS verification và trusted AS endpoint không?
10. AS có xác thực/ủy quyền introspection caller đúng RS không?
11. Token Bearer có được lấy từ Authorization header theo contract, không query URL không?
12. `active=false`, AS 401 cho RS và AS timeout được phân biệt không?
13. Scope map `SCOPE_` và so exact tên authority không?
14. Có exact audience check hoặc trusted binding tương đương không?
15. Issuer/tenant/token type/expiration có được kiểm theo policy không?
16. Có method/object-level authorization cho resource IDs và tenant không?
17. Client Credentials principal có bị nhầm thành người dùng không?
18. CSRF có được quyết định theo loại Client/credential, không tắt chung không?
19. CORS preflight có hoạt động mà không mở all API không?
20. Public health/Actuator endpoints có được hạn chế đúng method/path không?
21. Cache key/TTL/invalidation có ràng buộc issuer/RS/aud/expiry/revoke SLO không?
22. Khi AS hoặc cache không sẵn sàng, có fail closed không?
23. Có tránh raw token/secret/introspection payload trong logs và error responses không?
24. Có tests không token, inactive, wrong aud/scope, wrong tenant/object, outage, multi-chain fallback không?
25. Có e2e kiểm AS revoke commit → RS từ chối trong SLO không?
26. Có phân biệt Spring Security version hiện dùng trước khi copy custom introspector APIs không?

## 35. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “`SecurityFilterChain` là một OAuth authorization server.” | Nó cấu hình bảo vệ HTTP requests của ứng dụng, RS có thể gọi AS introspection. |
| “Đã khai `spring.security...opaquetoken` thì custom chain tự luôn bật resource server.” | Khi tự định nghĩa chain, cần bảo đảm DSL resource-server được cấu hình đúng. |
| “Một request chạy qua tất cả SecurityFilterChain phù hợp.” | FilterChainProxy chọn chain match **đầu tiên**. |
| “`securityMatcher` và `requestMatchers` giống nhau.” | Cái đầu chọn chain; cái sau định nghĩa rule authorization bên trong. |
| “`permitAll` trước rồi `hasAuthority` sau vẫn chặn.” | Rule rộng có thể match trước, khiến rule cụ thể không được đánh giá. |
| “`active=true` nghĩa token dùng được ở mọi RS.” | Còn aud, issuer, type, scope, exp và object/tenant policy. |
| “Opaque token là JWT không decode được.” | Opaque token không bắt buộc là JWT hay có claims có thể tự giải mã. |
| “`scope=tasks:read` nghĩa `hasRole("tasks:read")`.” | Scope thường thành `SCOPE_tasks:read` authority, role mapping riêng. |
| “`hasAuthority` đủ chặn user đọc task người khác.” | Cần business authorization/object-level checks. |
| “Client ID là danh tính user.” | `client_id` là OAuth Client identity; grants có thể không có user. |
| “401 và 403 như nhau.” | 401 là authentication/token failure; 403 có thể là đã auth nhưng thiếu quyền. |
| “AS introspection timeout đồng nghĩa token inactive.” | Timeout là không xác minh được; fail closed, không suy trạng thái. |
| “`csrf.disable()` luôn đúng với mọi OAuth app.” | Chỉ cân nhắc với API stateless Bearer-only; cookie sessions cần CSRF policy. |
| “CORS thay việc kiểm access token.” | CORS là browser origin policy, không xác thực bearer presenter. |
| “Không có fallback chain cũng an toàn.” | Request không match chains có thể đi ngoài Spring Security. |
| “Một RS token có thể dùng ở RS khác nếu scope trùng.” | Audience phải chính xác cho resource nhận. |
| “Opaque token introspection mặc định cache/revoke tức thời.” | Caching và propagation SLO phải thiết kế, đo riêng. |
| “JWT được xác minh offline nên revoke ngay được.” | JWT offline thường cần online state/blocklist/epoch hoặc đợi `exp`. |
| “Có token string nên log để dễ debug.” | Raw token là credential có thể bị lạm dụng; dùng protected forensic metadata. |
| “Bật DEBUG giải quyết mọi sự cố mà không có rủi ro.” | DEBUG/TRACE có thể làm lộ nội bộ; cần kiểm dữ liệu và quyền xem. |
| “DPoP/mTLS dùng được chỉ vì có `cnf`.” | Cần xác minh proof/key/cert binding theo profile. |
| “`@PreAuthorize` tự bảo vệ mọi lần gọi nội bộ.” | Proxy/self-invocation và method configuration cần được hiểu/test. |

## 36. Câu hỏi tự kiểm tra

**1.** `SecurityFilterChain` có trách nhiệm phát access token không?  
**Trả lời:** Không. Nó tổ chức filters của ứng dụng/RS để xác thực và authorization requests; token do AS phát.

**2.** Hai chains cùng match `/api/tasks`. Chain nào chạy?  
**Trả lời:** Chain phù hợp **đầu tiên** theo thứ tự Spring Security lựa chọn, nên cần kiểm `@Order` và matchers.

**3.** Khác biệt giữa `http.securityMatcher("/api/**")` và `requestMatchers("/api/tasks/**")`?  
**Trả lời:** `securityMatcher` chọn áp dụng **filter chain**; `requestMatchers` trong `authorizeHttpRequests` xác định **authorization rule** cho request đã thuộc chain đó.

**4.** Thiếu token gửi tới protected API nên trả 401 hay 403?  
**Trả lời:** Thường là 401 do thiếu authenticated principal/Bearer token hợp lệ.

**5.** Token active nhưng thiếu `tasks:delete` khi gọi DELETE, nên xử lý thế nào?  
**Trả lời:** 403 Forbidden/`insufficient_scope` theo contract; không chỉ kiểm token có active không.

**6.** AS trả `scope=tasks:read` thì Spring default thường tạo authority gì?  
**Trả lời:** `SCOPE_tasks:read`; rule có thể dùng `hasAuthority("SCOPE_tasks:read")`.

**7.** Token từ Billing có `active=true` và `scope=tasks:read` nhưng aud Billing. Tasks RS có được nhận không?  
**Trả lời:** Không. Phải kiểm expected audience hoặc trusted binding tương đương; scope không thay audience.

**8.** Tại sao có `anyRequest().denyAll()`?  
**Trả lời:** Để routes chưa được khai báo không được phép theo mặc định, giảm lỗi khi thêm endpoint mới.

**9.** Tại sao cần fallback chain nếu API chain chỉ match `/api/**`?  
**Trả lời:** Vì các routes nằm ngoài matchers của mọi chain có thể không được Spring Security bảo vệ; fallback tạo default deny.

**10.** `@Order(1)` có nghĩa rule `/api/tasks` được ưu tiên hơn rule `/api/admin` không?  
**Trả lời:** Không. `@Order` ưu tiên giữa **chains**; authorization rules bên trong chain có thứ tự riêng.

**11.** AS introspection trả HTTP 401 cho credential của RS. Có chứng minh bearer token inactive không?  
**Trả lời:** Không. Đây là lỗi xác thực/ủy quyền introspection caller; RS không thể xác minh token và phải fail closed.

**12.** AS timeout, không có cache hợp lệ. Có thể bỏ qua token validation để giữ availability không?  
**Trả lời:** Không. Fail closed; status lỗi dịch vụ có thể cần cấu hình rõ.

**13.** Một Spring Boot RS có thể dùng JWT decoder và opaque introspector cùng mục đích mà không phân biệt trust policy không?  
**Trả lời:** Không nên. Chọn validation strategy theo AS/RS contract và explicit routing/profile, không theo hình dạng token ngẫu nhiên.

**14.** Với Browser BFF dùng session cookie, có nên copy `csrf.disable()` của API Bearer-only không?  
**Trả lời:** Không. Cookie được browser tự đính kèm, nên CSRF threat model khác; cần bảo vệ phù hợp.

**15.** Token có scope đúng `tasks:read`, user muốn xem task người khác. Filter chain có tự chặn không?  
**Trả lời:** Chưa chắc. Cần object/tenant authorization trong service/data layer và tests.

**16.** Có `OAuth2AuthenticatedPrincipal` trong controller thì nên trả mọi attributes ra JSON debug không?  
**Trả lời:** Không. Có thể lộ `sub`, Client metadata, scope hoặc PII; chỉ tiết lộ thông tin nghiệp vụ có quyền.

**17.** Vì sao cache introspection không được vượt token `exp`?  
**Trả lời:** Vì một `active=true` cũ không cho phép token hết hạn tiếp tục dùng.

**18.** Admin revoke token ở AS. Tại sao RS có thể còn chấp nhận vài giây?  
**Trả lời:** Positive introspection cache, AS replica/caches và invalidation propagation. Cần đo revocation SLO.

**19.** Một route public `permitAll()` có thể vẫn bị xử lý Bearer filter khi request kèm token invalid không?  
**Trả lời:** Có. `permitAll` là authorization rule, không loại filter authentication ra khỏi chain.

**20.** Test `opaqueToken()` trong MockMvc có chứng minh server đã gọi /introspect không?  
**Trả lời:** Không. Test processor giả lập authenticated principal; cần integration test với mock AS hoặc endpoint kiểm thực.

**21.** Nếu `/internal/debug` nằm ngoài API chain và không có fallback, rủi ro là gì?  
**Trả lời:** Request có thể bỏ qua Spring Security, tạo một endpoint không được bảo vệ.

**22.** Tại sao chỉ kiểm `client_id` không chứng minh presenter là user/Client legitimate?  
**Trả lời:** `client_id` là metadata của OAuth Client/grant, không xác thực bearer presenter ở RS. Sender binding hoặc chính sách khác phải được xác minh riêng nếu cần.

**23.** Khi dùng DPoP-bound access token, có phải chỉ có `active=true` là đủ?  
**Trả lời:** Không. Phải xác minh DPoP proof/chữ ký, method/URI, `ath`, key binding, replay rules và metadata authorization phù hợp.

**24.** Đâu là khác biệt giữa token validation và business authorization?  
**Trả lời:** Validation xác nhận token đáng tin/còn hiệu lực; business authorization quyết định principal được thực hiện thao tác trên đối tượng cụ thể nào.

**25.** Điều quan trọng nhất khi review một `SecurityFilterChain` mới?  
**Trả lời:** Đảm bảo đúng request matching và default deny, bật đúng Bearer/introspection authentication, kiểm issuer/audience/scope/expiry và object policy, xử lý fail closed, không lộ credentials và có negative/integration tests.

## 37. Bài thực hành đề xuất

### 37.1. Bài 1 — Dựng một Tasks Resource Server

Tạo Spring Boot Servlet app dùng dependencies và `application.yml` ở phần trên. Tạo:

```text
GET    /api/tasks/me         requires tasks:read
GET    /api/tasks/{id}       requires tasks:read + ownership
POST   /api/tasks            requires tasks:write
DELETE /api/tasks/{id}       requires tasks:delete + ownership
GET    /actuator/health      public health only
Other routes                 deny
```

Kết quả mong đợi:

- Không token → 401 ở protected paths.
- Token active đúng aud/scope → qua HTTP layer.
- Token active sai aud → reject.
- Token active thiếu scope → 403.
- Có scope nhưng sai object owner/tenant → reject.
- Token revoked → reject sau propagation đúng SLO.

### 37.2. Bài 2 — Bắt lỗi multi-chain

Thử cố ý đặt fallback matcher `/**` ở `@Order(1)`, API chain `@Order(2)`. Chạy negative tests để nhận ra API không dùng đúng Bearer chain, rồi sửa thứ tự.

### 37.3. Bài 3 — Chứng minh fail closed

Cho AS test server trả timeout/HTTP 500 khi RS introspect token chưa có cache. Xác minh controller **không được chạy** và error response không lộ token/secret.

### 37.4. Bài 4 — Revocation SLO

Phát synthetic opaque access token, introspect thành công, AS revoke, tiếp tục gọi nhiều RS instances theo interval được phép và ghi:

```text
revoke_committed_at
first_RS_rejection_time
last_RS_rejection_time
AS_cache_version
RS_cache_hit_or_miss
```

Dùng các mốc này so với SLO của hệ thống, không suy "revoke tức thì" từ HTTP 200 của admin endpoint.

## 38. Tài liệu tham khảo

- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cơ chế opaque resource server, introspection và scope authorities.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, `SecurityFilterChain`, filter ordering và chain matching.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `authorizeHttpRequests`, request matchers và authorization.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`.
- [Spring Security Reference — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): testing security filters, MockMvc và security test processors.
- [Spring Boot Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html): các cơ chế Spring Boot security auto-configuration và resource-server support theo phiên bản.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, Client/AS/RS, scope, grant và Client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer header, `WWW-Authenticate`, `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, introspection caller authorization và failure semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation, grant/token liên quan và tác động.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bearer protection, refresh token rotation/sender constraint và modern OAuth threats.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource binding và giới hạn phạm vi token.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT validation và so sánh với opaque introspection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof/key binding, chống replay khi dùng DPoP.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender constraints và client authentication qua mTLS.

**Kết luận:** `SecurityFilterChain` là **điểm tổ chức bảo mật HTTP trọng yếu** của Spring Security Resource Server: chọn chain đúng, xác thực Bearer access token với `OpaqueTokenIntrospector`, đặt verified principal vào security context và áp dụng authorization rules theo HTTP method/route. Một cấu hình an toàn phải có **default deny**, matcher/order rõ, `SCOPE_` mapping đúng, **audience và issuer trust**, object/tenant authorization, CSRF/CORS phù hợp Client type, xử lý AS outages **fail closed** và revocation/cache policy được đo bằng SLO. Cần kết hợp **MockMvc authorization tests** với **integration introspection tests thực**, bảo vệ logs/credentials và tránh mặc định rằng token `active=true` có thể dùng ở mọi endpoint.
