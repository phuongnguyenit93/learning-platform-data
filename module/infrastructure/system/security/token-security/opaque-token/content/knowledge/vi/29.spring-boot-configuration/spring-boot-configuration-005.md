# Cấu hình theo properties trong Spring Boot cho OAuth 2.0 opaque access token

Trong chương **Spring Boot configuration** thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học **Cấu hình theo properties** giải thích cách khai báo và vận hành Spring Boot **Resource Server (RS)** khi ứng dụng nhận **opaque access token** của OAuth 2.0 và phải xác minh token qua **RFC 7662 Token Introspection** tại **Authorization Server (AS)**.

Mục tiêu của module là hiểu opaque access token, khác biệt với JWT và cách RS kiểm tra **scope, audience, thời hạn, trạng thái thu hồi, caching và khả năng chịu lỗi**. Bài này tập trung vào **externalized configuration**: những gì Spring Boot hiểu sẵn từ properties, những gì phải viết thêm ở security chain/validator, cách truyền secret an toàn và cách kiểm chứng cấu hình trong môi trường thực tế.

> **Điểm quan trọng nhất:** chỉ khai báo `introspection-uri`, `client-id` và `client-secret` **không có nghĩa RS đã được bảo vệ đầy đủ**. Các properties cấu hình đường gọi introspection; **audience, authorization, sender binding, cache TTL và xử lý lỗi** vẫn phải được thiết kế và kiểm thử theo hợp đồng.

**Phạm vi phiên bản:** ví dụ sử dụng **Java 17+, Spring Boot 3.x và Spring Security 6.x trên Servlet stack** như một mẫu kiến trúc phổ biến. Không bảo đảm mọi chữ ký API/DSL giống nhau ở các phiên bản mới hơn; phải đối chiếu Spring Security/Spring Boot Reference và Javadoc của phiên bản thực tế trước khi đưa vào production.

**Kết quả học tập:**

1. Khai báo đúng `spring.security.oauth2.resourceserver.opaquetoken.*` trong `application.yml`, `application.properties` và environment variables.
2. Phân biệt **credential của RS gọi AS** với bearer access token mà client gửi RS.
3. Dùng profiles, config precedence, secret injection và startup validation an toàn.
4. Hiểu Spring Boot auto-configuration, `SecurityFilterChain` và hệ quả khi khai báo bean `OpaqueTokenIntrospector` tùy biến.
5. Kiểm issuer/audience/scope/expiry/revocation đúng trách nhiệm và fail closed khi metadata thiếu.
6. Thiết kế timeout, TLS trust, cache/retry, metrics và bảo vệ khỏi introspection overload không dựa vào property tự chế.
7. Xây dựng test matrix cho môi trường dev/staging/prod, lỗi AS, bảo mật dữ liệu và config drift.

---

## 1. Vì sao opaque token cần cấu hình RS gọi introspection?

Một client gửi opaque access token tới API:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
```

Khác với JWT có thể được RS xác minh chữ ký và claims tại chỗ, opaque token thường là chuỗi mà chỉ AS/nguồn trạng thái có thẩm quyền mới biết nó thuộc client/grant nào và còn hoạt động không.

RS gọi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900,
  "client_id": "inventory-worker"
}
```

`active` là trường **bắt buộc** trong introspection response theo RFC 7662; `iss`, `aud`, `scope`, `exp`, `client_id` là metadata **tùy chọn theo chuẩn**, nhưng có thể bắt buộc **theo hợp đồng AS–RS** để kiểm quyền.

### Đường đi Spring Security

```mermaid
flowchart TD
    C["OAuth client"] -->|"Bearer access token"| F["BearerTokenAuthenticationFilter"]
    F --> M["AuthenticationManager / ProviderManager"]
    M --> P["OpaqueTokenAuthenticationProvider"]
    P --> I["OpaqueTokenIntrospector"]
    CONFIG["Spring Boot properties"] -.->|"Cấu hình URI + credential"| I
    I -->|"RFC 7662 POST introspect"| AS["Authorization Server"]
    AS --> STATE[("Token / Grant State")]
    STATE --> AS
    AS -->|"active, aud, scope, exp..."| I
    I --> P
    P --> CTX["SecurityContext"]
    CTX --> AUTH["Route + Method + Object Authorization"]
```

Spring Security `AuthenticationManager` là **đối tượng Java nội bộ** điều phối xác thực; nó **không phải AS**. Properties nói cho ứng dụng RS biết **gọi AS ở đâu và xác thực với AS ra sao**.

## 2. Ba properties opaque token được hỗ trợ

Nhóm cấu hình tiêu biểu của Spring Boot OAuth2 Resource Server là:

| Property đầy đủ | Mục đích | Giá trị minh họa |
| --- | --- | --- |
| `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | Endpoint introspection **tin cậy** của AS | `https://auth.example.test/oauth2/introspect` |
| `spring.security.oauth2.resourceserver.opaquetoken.client-id` | `client_id` của **RS khi gọi introspection** | `orders-resource-server` |
| `spring.security.oauth2.resourceserver.opaquetoken.client-secret` | Secret dùng cho caller authentication của RS | Lấy từ secret manager |

Cú pháp prefix là **`opaquetoken` viết liền**, không phải `opaque-token` hoặc `opaque-token-introspection` tùy đặt.

### 2.1. application.yml

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

Trong ví dụ, `${OAUTH2_RS_INTROSPECTION_SECRET}` là placeholder được Spring Boot thay bằng giá trị từ environment runtime; nếu thiếu secret bắt buộc, ứng dụng cần báo lỗi cấu hình thay vì dùng secret mặc định yếu.

### 2.2. application.properties tương đương

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=orders-resource-server
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${OAUTH2_RS_INTROSPECTION_SECRET}
```

Hai cách biểu diễn tương đương về ý nghĩa. Không cần vừa đặt YAML vừa đặt properties cho cùng giá trị trừ khi chủ động thiết kế precedence.

### 2.3. Không tự đặt tên property rồi nghĩ Spring đã dùng

Những ví dụ **không phải opaque-token properties built-in chung** của Spring Boot:

```properties
spring.security.oauth2.resourceserver.opaquetoken.expected-audience=orders-api
spring.security.oauth2.resourceserver.opaquetoken.required-scope=orders:read
spring.security.oauth2.resourceserver.opaquetoken.cache-ttl=15s
spring.security.oauth2.resourceserver.opaquetoken.allow-if-as-unavailable=true
spring.security.oauth2.resourceserver.opaquetoken.enforce-dpop=true
```

**Không dùng chúng như một cấu hình có hiệu lực.** Nếu cần policy, định nghĩa namespace **riêng** của ứng dụng, tạo bean/config binder và triển khai kiểm tra thật. Dòng `allow-if-as-unavailable=true` trong ví dụ trên còn là **anti-pattern**: không được cấp quyền khi không xác minh được token.

## 3. Bốn endpoint thường bị nhầm

| Endpoint | Caller | Nhiệm vụ |
| --- | --- | --- |
| **Token endpoint** `/oauth2/token` | OAuth Client | Nhận access/refresh token từ AS |
| **Introspection endpoint** `/oauth2/introspect` | RS/authorized caller | Xác minh token theo RFC 7662 |
| **Revocation endpoint** `/oauth2/revoke` | Caller được phép | Thu hồi theo RFC 7009 |
| **JWKS endpoint** | JWT verifier | Tải public signing keys để kiểm JWT |
| **AS metadata (well-known)** | Caller có trust policy | Lấy endpoint/capability metadata theo RFC 8414 |

**`introspection-uri` phải trỏ đúng introspection endpoint**, không phải token endpoint hay JWKS URL. Không lấy URL từ `X-Issuer`/`X-Introspection-Url` do người gửi request tự khai rồi chuyển raw token và client secret sang host đó.

### 3.1. Vì sao client-id và client-secret dễ dùng nhầm?

Trong luồng introspection có **hai credential**:

1. **OAuth client → Resource Server:** bearer access token được trình bày để gọi API.
2. **Resource Server → Authorization Server:** `client-id` và `client-secret` mà AS công nhận để RS thực hiện introspection.

Các properties đang nói về **credential số 2**. Chúng không phải `client_id` của chủ token được AS trả về trong response.

### 3.2. AS không dùng client-secret Basic thì sao?

Một số AS yêu cầu `private_key_jwt` hoặc mTLS cho introspection caller thay vì cơ chế client secret thông dụng. Khi đó ba properties cơ bản **không nhất thiết đủ**; cần HTTP transport/introspector adapter hỗ trợ đúng client authentication method và contract. **Không đưa PEM private key vào `client-secret`** với hy vọng Spring tự đổi cơ chế xác thực.

## 4. Spring Boot externalized configuration

Tách cấu hình khỏi code cho phép deploy cùng artifact tới dev, staging và production với AS endpoint/RS credentials riêng. Spring Boot nạp config từ nhiều **property sources**, sau đó bind vào configuration objects.

Điều quan trọng:

- **Runtime effective value** mới là thứ HTTP client thực sự sử dụng.
- File trong Git không nhất thiết có ưu tiên cao nhất.
- Không coi **HTTP request data** là trusted configuration source.
- Không log secret hoặc dump environment để kiểm config.
- Review config phải xét cả **deployment-level overrides**, không chỉ application.yml.

### 4.1. Biến môi trường trực tiếp

Theo quy tắc binding tên property của Spring Boot, tên biến thường là:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET
```

Không thêm underscore trong `RESOURCESERVER` hoặc `OPAQ...TOKEN` theo cảm giác; chúng là các property group viết liền. Với phiên bản Boot cụ thể, kiểm binder và config metadata nếu property không được nhận.

### 4.2. Dùng biến riêng thay vì override toàn bộ

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_RS_INTROSPECTION_URI}
          client-id: ${OAUTH2_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

Đây là cách tách **tên biến môi trường dành cho workload** khỏi prefix dài của Boot. Thiếu biến bắt buộc cần trở thành lỗi cấu hình khi bind/khởi tạo hoặc bị kiểm bằng startup validation; không silently fallback sang AS không tin cậy.

### 4.3. Tại sao không đưa secret vào command line?

Không khuyến khích:

```text
java -jar orders.jar --spring.security.oauth2.resourceserver.opaquetoken.client-secret=REAL_SECRET
```

Giá trị có thể bị lưu trong process list, deployment history, CI logs hoặc support artifacts. Ưu tiên secret manager, protected file mount hoặc cơ chế injection có quyền chặt. **Environment variable cũng không miễn nhiễm rò rỉ** qua diagnostics/memory dumps; bảo vệ quyền xem runtime.

## 5. Dev, staging và prod bằng profiles

Ví dụ có ba môi trường nhưng chỉ cần minh họa dev/prod.

**`application.yml`:**

```yaml
spring:
  application:
    name: orders-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-id: ${OAUTH2_RS_CLIENT_ID}
          client-secret: ${OAUTH2_RS_CLIENT_SECRET}
```

**`application-dev.yml`:**

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.dev.example.test/oauth2/introspect
```

**`application-prod.yml`:**

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
```

Deployment chọn `SPRING_PROFILES_ACTIVE=prod` và inject credentials production riêng.

### 5.1. Những giả định dễ sai khi dùng profile

- Không được dùng chung AS secrets giữa dev và production.
- Không đặt `spring.profiles.active` tùy tiện trong profile-activated document.
- Profile `debug` không được làm lộ bearer token, introspection credential hay full response.
- File `application-prod.yml` có thể bị environment/command-line overrides tùy precedence; phải kiểm **effective config**.
- Test/staging không được trỏ vào production token store chỉ vì trùng host prefix.
- Không coi profile name là bằng chứng tenant/issuer của token gửi tới API.

### 5.2. Multi-document YAML

Nếu muốn tập trung trong một tệp:

```yaml
spring:
  application:
    name: orders-resource-server
---
spring:
  config:
    activate:
      on-profile: dev
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.dev.example.test/oauth2/introspect
---
spring:
  config:
    activate:
      on-profile: prod
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
```

Chọn một kiểu tổ chức có thể review; không cần duy trì song song cả profile-specific files và nhiều tài liệu chồng chéo chỉ để cấu hình ba keys.

## 6. Property precedence, overrides và config drift

Với cùng một key, Spring Boot có thể nhận giá trị từ:

- Application config được đóng gói cùng app.
- Application config ngoài artifact.
- Profile-specific config hoặc import.
- Environment variables, system properties, command-line args.
- Secret/config injection do platform quản lý.

**Thứ tự chính xác** và những ngoại lệ tùy phiên bản Boot; sử dụng tài liệu đúng phiên bản để xác nhận. Điều phải kiểm là **giá trị cuối cùng có nguồn tin cậy**.

Ví dụ:

```text
application-prod.yml:
  introspection-uri = https://auth.example.test/oauth2/introspect

runtime env:
  SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI
    = https://old-auth.example.test/oauth2/introspect
```

Repo cho thấy AS đúng nhưng process thực tế có thể gọi AS cũ. Hậu quả: `401` do credential sai, định danh issuer khác, AS cũ trả metadata trái policy hoặc request timeout.

### Kiểm tra effective config an toàn

- Kiểm profile active và **hostname/path endpoint từ allowlist**.
- Kiểm secret **có mặt** và đúng deployment identity, **không in giá trị**.
- Bảo vệ Spring Boot Actuator `env`/`configprops`; không expose endpoints nhạy cảm công khai.
- Ghi revision của deployment/config và thời điểm rotation vào audit có quyền.
- Kiểm `SecurityFilterChain` thực tế đang dùng introspection config đã duyệt.

## 7. Secret management cho RS introspection caller

Credential trong `client-id`/`client-secret` cần được xem là **service-to-service authentication credential**, không phải “mật khẩu config ít quan trọng”.

### 7.1. Nguyên tắc

1. Cấp credential riêng cho mỗi RS hoặc một trust domain được xác định.
2. AS phải giới hạn **token audiences/tenants** mà caller được introspect.
3. Secret đi qua TLS; peer AS phải được xác minh.
4. Lưu trong secret manager, có RBAC, audit và rotation.
5. Không commit secret vào YAML/properties, Docker image, README hoặc CI logs.
6. Không đặt secret trong query string, exception message, trace tag, metric label.
7. Rotate ngay khi nghi lộ; có quy trình thu hồi credential cũ.
8. Test trường hợp caller auth sai → **không nhận token metadata**, RS không cấp quyền.

### 7.2. Rotation theo giai đoạn

```mermaid
sequenceDiagram
    autonumber
    participant Ops as Platform / Secret Manager
    participant AS as Authorization Server
    participant RS as Resource Server

    Ops->>AS: Đăng ký credential C2
    AS-->>Ops: C1/C2 hợp lệ trong cửa sổ chuyển
    Ops->>RS: Rollout cấu hình C2
    RS->>AS: Introspection dùng C2
    AS-->>RS: Authenticated response
    Ops->>Ops: Kiểm mọi RS instances đã chuyển
    Ops->>AS: Thu hồi credential C1
    AS-->>Ops: C1 không còn hiệu lực
```

**Thay giá trị env/Secret mount không nhất thiết khiến một `OpaqueTokenIntrospector` đã được tạo tự refresh credentials.** Có thể cần rolling restart hoặc adapter reload được thiết kế riêng. Không vô hiệu C1 trước khi mọi instance dùng C2.

### 7.3. Đừng nhầm loại rotation

- Introspection client-secret rotation thay cách RS gọi AS.
- Access-token reissue/refresh token rotation thay credentials của OAuth client.
- mTLS certificate/DPoP key rotation thay proof-of-possession binding.
- Token store/HMAC lookup key rotation thay logic tra cứu/trạng thái AS.

Các properties RS **không tự thực hiện** các hoạt động kia.

## 8. TLS, endpoint trust và network egress

Ba opaque-token keys **không tự mô tả đầy đủ** trust store, HTTP client timeouts, proxy và mTLS client authentication.

Các điều kiện:

- Introspection URI dùng **HTTPS** với certificate chain hợp lệ.
- Certificate hostname/SAN khớp host đã duyệt.
- RS không tự theo redirect sang host lạ kèm token và client credential.
- DNS/network egress bị giới hạn phù hợp, tránh SSRF/exfiltration.
- Nếu dùng private CA, cấu hình trust cho **HTTP client introspector** thực tế.
- Nếu AS yêu cầu mTLS cho introspection caller, sử dụng implementation/client auth theo hợp đồng.
- Có connect/read timeout, giới hạn connection/concurrency và backoff phù hợp.
- Tuyệt đối không tắt TLS peer verification để “chạy được”.

**Cảnh báo:** cấu hình SSL cho **embedded server** hoặc một **Spring Boot SSL bundle** không mặc nhiên có nghĩa HTTP client của mọi introspector đã dùng đúng trust material. Phải kiểm wiring phiên bản thực tế và chạy test TLS handshake.

### Negative tests

| Fault | Hành vi mong đợi |
| --- | --- |
| AS cert sai hostname | Kết nối bị từ chối |
| AS CA không được trust | Không gửi credential vào kênh không xác minh |
| Network egress tới AS bị chặn | Không cấp quyền khi không có cache còn hạn |
| DNS trỏ host ngoài allowlist | Không gửi token/secret ra host lạ |
| AS credential không hợp lệ | Không introspect được, báo lỗi cấu hình |
| TLS/mTLS handshake thất bại | Không bỏ xác minh token để giữ availability |

## 9. Opaque properties khác JWT và OAuth client properties

| Prefix | Dùng khi nào |
| --- | --- |
| `spring.security.oauth2.resourceserver.opaquetoken.*` | RS nhận opaque token và introspect |
| `spring.security.oauth2.resourceserver.jwt.*` | RS kiểm JWT/issuer/JWK validators |
| `spring.security.oauth2.client.registration.*` | Ứng dụng đóng vai OAuth client login/authorized client |
| `spring.security.oauth2.client.provider.*` | Provider metadata cho OAuth client |
| Config của Authorization Server | Thành phần phát hành, lưu/revoke/introspect token; khác RS |

**`issuer-uri`/`jwk-set-uri` của JWT resource server không thay cho `introspection-uri` của opaque token**. Một ứng dụng có thể vừa là OAuth client vừa là resource server, nhưng hai loại credential và chính sách phải tách.

## 10. SecurityFilterChain: properties không thay route authorization

Ví dụ **Spring Security 6.x Servlet, Java 17**, dùng một API stateless **chỉ chấp nhận Bearer header, không dựa cookie/session**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {
    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            // Chỉ áp dụng vì ứng dụng ví dụ KHÔNG dùng cookie/session.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**CSRF:** chỉ vô hiệu hóa cho API dùng bearer header và không có credential được trình duyệt tự gửi. Với form login, cookies/browser sessions, phải đánh giá CSRF riêng; không copy `csrf.disable()` bừa bãi.

**Routes:** `anyRequest().denyAll()` giúp minh họa **default deny**. Nếu có nhiều `SecurityFilterChain` và `securityMatcher`, route ngoài matcher không được chain đó bảo vệ; phải test chain ordering và route coverage.

### 10.1. `SCOPE_` và `hasAuthority`

Một response introspection:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read orders:write"
}
```

Trong cơ chế mapping thông dụng, Spring Security tạo authorities:

```text
SCOPE_orders:read
SCOPE_orders:write
```

`hasAuthority("SCOPE_orders:read")` không giống `hasRole("orders:read")`; role mapping mặc định thường dùng prefix `ROLE_`. Không suy scope `admin` tự thành role admin. Scope phải parse như token riêng, không kiểm chuỗi con `contains("read")`.

### 10.2. Object/tenant authorization không phải property

`SCOPE_orders:read` chỉ nói loại hành động được cấp, không nói principal có quyền đọc `order_id=123` của tenant khác. Handler/service vẫn phải kiểm ownership, tenant và object policy.

## 11. Boot auto-configuration và custom bean precedence

Thông thường Spring Boot cùng Spring Security có thể tạo/wire introspection infrastructure từ properties và DSL opaque resource server.

Nhưng **một tệp YAML hợp lệ không chứng minh đường HTTP thực tế dùng đúng bean**.

Các nguyên nhân:

- Thiếu dependency.
- `SecurityFilterChain` đã bị custom và không kích hoạt opaque resource server.
- Chain cho route bị một chain khác bắt trước.
- Có bean `OpaqueTokenIntrospector` tùy biến khiến auto-configuration rút lui theo điều kiện.
- Bean manager/resolver tùy biến dùng issuer/AS khác.
- Có test dùng mock authentication nên bỏ qua toàn bộ filter xác minh bearer token.

### 11.1. Extension point nhỏ nhất

| Nhu cầu | Cách làm thường phù hợp |
| --- | --- |
| Đổi URI/RS Basic credential | Built-in opaque-token properties |
| Kiểm `aud`, `iss`, metadata bắt buộc | Wrapper `OpaqueTokenIntrospector` |
| Thay transport, timeout, mTLS RS caller | Custom AS-backed introspector/HTTP client |
| Tùy biến authorities | Principal/authority mapping adapter |
| Yêu cầu scope tại route | `authorizeHttpRequests` hoặc method security |
| Phân quyền order/tenant | Business service authorization |
| Nhiều issuer có trust policy riêng | Chain riêng/`AuthenticationManagerResolver` đã kiểm |
| Cache introspection | Caching adapter có TTL/issuer/RS/policy keys |

**Tránh tự viết `AuthenticationProvider` hoặc `AuthenticationManager` từ đầu** nếu chỉ cần thêm audience validation. Mỗi custom extension tăng rủi ro bypass khi AS lỗi.

### 11.2. Cẩn thận với bean auto-configuration

Nếu tự định nghĩa một bean `OpaqueTokenIntrospector`, một số auto-config của Boot sẽ **không tạo bean gốc** theo điều kiện thiếu bean. Do đó không tạo bean wrapper và tự `@Autowired` chính kiểu bean đó mà không phân biệt delegate, vì có thể xảy ra circular dependency hoặc wiring không như dự kiến.

Thiết kế rõ:

```text
trusted AS URL + caller credentials
   -> explicitly constructed AS-backed introspector
   -> validation wrapper
   -> optional caching wrapper
   -> SecurityFilterChain opaque token config
```

Khi project chỉ dùng đường tiêu chuẩn, ưu tiên để Boot quản lý bean gốc và **kiểm integration** thay vì custom không cần thiết.

## 12. Issuer, audience và expiry: đừng mặc định có sẵn

Ba properties mặc định **không mô tả audience Orders**. Ví dụ token active nhưng dành cho Billing:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "billing:read",
  "exp": 1893456900
}
```

Orders API vẫn phải từ chối.

- **Issuer:** endpoint AS được chọn từ trust config; nếu hợp đồng yêu cầu `iss`, kiểm đúng exact expected issuer.
- **Audience:** kiểm `aud` chứa resource id đúng, hoặc AS–RS contract xác thực tương đương được chứng minh. Không coi `active:true` là đủ.
- **Scope:** kiểm đúng các authorities/grants cho route; không cấp full access nếu response thiếu `scope`.
- **Expiry:** `exp` nếu được cung cấp là Unix seconds; RS cache không được sống quá expiry.
- **Revocation:** AS có thể vô hiệu token trước `exp`; RS cache/AS replica có thể gây độ trễ thu hồi.
- **Sender binding:** mTLS/DPoP cần `cnf` và proof của **request hiện tại**, không được hạ cấp thành Bearer.

RFC 7662 chỉ yêu cầu `active`; nếu AS không cung cấp một trường mà RS cần, phải có **hợp đồng nguồn chứng cứ khác có thẩm quyền** hoặc từ chối.

## 13. Namespace tùy biến của ứng dụng cho business policy

Các policy riêng nên dùng namespace `app.*` thay vì giả định `spring.security.oauth2.resourceserver.opaquetoken.*` sẽ tự đọc:

```yaml
app:
  security:
    oauth:
      expected-issuer: https://auth.example.test
      expected-audience: orders-api
      cache-ttl: 5s
      max-inflight-introspection: 40
```

**Quan trọng:** các keys trên **chưa có hiệu lực** nếu project chưa triển khai binding + validators + caching/concurrency.

Ví dụ Spring Boot:

```java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.security.oauth")
public record OAuthPolicyProperties(
    String expectedIssuer,
    String expectedAudience,
    Duration cacheTtl,
    int maxInflightIntrospection
) {}
```

Đăng ký bằng `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(OAuthPolicyProperties.class)`. Cần validate issuer/audience không rỗng, TTL hữu hạn, max inflight dương. Không chỉ tạo record rồi tưởng chính sách được thực thi; các trường phải thực sự được dùng trong security/caching components.

## 14. Ví dụ custom OpaqueTokenIntrospector kiểm audience

Giả sử AS–RS contract trả `aud`. Wrapper dưới đây cho thấy một **policy check độc lập** với properties kết nối.

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expected;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = delegate;
        this.expected = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object aud = principal.getAttribute("aud");

        boolean valid = aud instanceof String text
            ? expected.equals(text)
            : aud instanceof Collection<?> values && values.contains(expected);

        if (!valid) {
            throw new BadOpaqueTokenException("Wrong audience for resource");
        }
        return principal;
    }
}
```

**Lưu ý:** wrapper chỉ kiểm audience; phải giữ AS trust, issuer, scope, expiry/revocation, binding, object policy ở những lớp thích hợp. Không log raw token hoặc actual audience trong exception.

### 14.1. Ví dụ wiring theo contract

```java
// Giả định bean asBackedIntrospector được xây tường minh từ
// trusted AS endpoint/client credentials trong phiên bản hiện dùng.
@Bean
SecurityFilterChain ordersChain(
        HttpSecurity http,
        @Qualifier("asBackedIntrospector")
        OpaqueTokenIntrospector asBackedIntrospector,
        OAuthPolicyProperties policy) throws Exception {

    OpaqueTokenIntrospector checked =
        new AudienceCheckingIntrospector(
            asBackedIntrospector, policy.expectedAudience());

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_orders:read"))
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(checked)))
        .build();
}
```

Đây là **đoạn mã wiring minh họa**, chưa có imports, delegate construction, policy bean registration, CSRF/session settings hoặc chain bảo vệ routes khác. `asBackedIntrospector` phải được tạo bằng cơ chế tương thích phiên bản Spring Security đang dùng; **không giả định Boot tự sinh nó sau khi khai báo custom bean cùng kiểu**.

## 15. Những gì property không thay thế được

| Vấn đề | Built-in opaque properties đủ chưa? | Cần bổ sung |
| --- | --- | --- |
| AS introspection endpoint và RS client secret | **Có, trong profile được hỗ trợ** | TLS/AS caller authorization |
| Token `active` và principal | Kết hợp auto-config/introspector | HTTP filter chain thực sự chạy |
| Issuer/audience | **Không tự bảo đảm mọi app** | AS trust, validator và contract tests |
| Scope theo method/route | Không | `authorizeHttpRequests`/method security |
| Object/tenant authorization | Không | Domain authorization |
| mTLS/DPoP proof mỗi request | Không | Sender-binding adapter và `cnf` |
| Revocation propagation SLA | Không | AS state consistency, RS TTL/invalidation |
| Cache introspection | Không có một key built-in chung | Cache wrapper, TTL/eviction |
| Introspection timeout/retry/pool | Phụ thuộc client implementation | Custom HTTP client phù hợp |
| Rate/concurrency limits | Không | Gateway/RS/AS rate guards |
| Secrets, logs, APM redaction | Không | Secret manager/observability policy |

**Một dòng property có tên “security” nhưng không có bean đọc nó là một nguy cơ false assurance**, không phải một biện pháp bảo vệ thật.

## 16. Effective configuration là điều phải kiểm tại runtime

Tại startup/deploy:

```text
1. Kiểm active profile.
2. Kiểm introspection endpoint thuộc AS allowlist.
3. Kiểm HTTPS + trusted CA và credentials của RS được cung cấp.
4. Kiểm SecurityFilterChain có opaque-token filter trên mọi protected route.
5. Kiểm OpaqueTokenIntrospector thực sự được dùng.
6. Kiểm issuer/audience/scope/expiry/binding policies đang được thực thi.
7. Kiểm AS trả active true/false đúng hợp đồng.
8. Kiểm lỗi AS khiến request protected bị từ chối, không fail open.
9. Kiểm không có secret xuất hiện trong logs/Actuator/diagnostics.
10. Ghi deployment revision và config policy version không nhạy cảm.
```

**Đừng in `client-secret` ra logs để “xem có bind không”**. Nếu cần troubleshoot, dùng probe riêng kiểm có/nonblank, hostname đã allowlist và kết nối AS bằng **synthetic token của môi trường test**.

## 17. Các trạng thái introspection và ý nghĩa HTTP

Đường xác minh opaque token không chỉ có “thành công/thất bại”. **AS xác minh token inactive** khác với **AS không thể phục vụ request**.

| Sự kiện | AS → RS | Kết luận về token | RS xử lý protected API |
| --- | --- | --- | --- |
| Introspection hợp lệ | HTTP 200 + `{"active":true}` | Token được AS coi còn hoạt động trong ngữ cảnh phù hợp | Tiếp tục kiểm metadata, binding và quyền |
| Token không tồn tại/hết hạn/revoked | HTTP 200 + `{"active":false}` | Verified inactive | Từ chối, thường 401 `invalid_token` |
| RS caller credential sai | HTTP 401/403 tại AS theo cơ chế auth | Không xác minh được token | Không cấp quyền; điều tra config/credential |
| Introspection JSON thiếu `active` hoặc sai kiểu | HTTP 200 nhưng lỗi schema | Không có bằng chứng hợp lệ | Không cấp quyền; báo lỗi protocol |
| RS vượt quota gọi AS | HTTP 429 tại AS | Không có kết luận token | Không cấp quyền; backoff/giảm tải |
| AS/DB timeout/5xx | Timeout/HTTP 5xx | Không biết token còn active | Không cấp quyền, lỗi tạm thời theo policy |
| Token active nhưng `aud` sai | HTTP 200 + metadata | Token không hợp lệ cho RS này | Từ chối, thường 401 |
| Token active, đúng audience, thiếu `scope` | HTTP 200 + metadata | Đã xác thực nhưng không đủ quyền thao tác | Thường 403 `insufficient_scope` |
| Token đúng scope nhưng sai tenant/object | HTTP 200 + metadata | Không có quyền trên tài nguyên nghiệp vụ | 403/404 theo policy |
| mTLS/DPoP proof không khớp token binding | Metadata active nhưng proof sai | Không thỏa điều kiện trình bày token | Từ chối theo sender-constrained profile |

**Mã HTTP của Resource Server khi AS lỗi phụ thuộc exception mapping của Spring Security và cấu hình ứng dụng**. Không khẳng định cứ đặt properties là timeout tự thành `503`. Nếu muốn phân biệt `invalid_token` với `verification_unavailable`, phải tạo error taxonomy và test actual HTTP filter chain.

### 17.1. Không nhầm HTTP 200 với `active=true`

```json
{
  "active": false
}
```

là response RFC 7662 hợp lệ có HTTP 200. Spring phải kiểm boolean `active`, không suy “2xx tức token hợp lệ”.

### 17.2. Không dùng `active:false` giả để che outage

Nếu AS HTTP 503 mà HTTP client tự chuyển thành `{"active":false}`, một negative cache dài có thể làm token vừa cấp bị chặn nhầm. Ngược lại, nếu AS timeout mà RS tạo fake principal, đây là **fail-open**.

## 18. Fail-closed và cấu hình chịu lỗi

Anti-pattern nghiêm trọng:

```java
// SAI: không biết token còn active nhưng tự cấp quyền.
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return makeFakePrincipalWithReadScope();
}
```

Đúng về nguyên tắc:

```text
Request có bearer token
    |
    +-- fresh trusted introspection cache? --> dùng metadata, vẫn kiểm policy
    |
    +-- cache miss --> AS introspection
         |
         +-- verified active --> kiểm issuer/aud/scope/exp/cnf/object
         +-- verified inactive --> từ chối token
         +-- unavailable / throttled / protocol error --> không cấp quyền
```

### 18.1. Các lựa chọn khi AS unavailable

- **Bảo mật:** tuyệt đối không trả authenticated principal khi thiếu bằng chứng.
- **Sẵn sàng:** có thể dùng cached evidence **còn hạn theo hợp đồng**, không dùng stale cache đã vượt TTL.
- **Performance:** timeout, concurrency cap và circuit breaker để ngăn tài nguyên RS bị giữ vô hạn.
- **Client experience:** lỗi tạm thời có hướng dẫn retry/backoff, không biến mọi lỗi thành “hãy xin token mới”.
- **Vận hành:** phân biệt AS 429, 5xx, TLS error, credential 401 và token active false.

### 18.2. Cần một bảng quyết định trước khi coding

| Cache | Introspection | Kết quả |
| --- | --- | --- |
| Fresh và đúng issuer/RS/policy | Không cần gọi AS | Có thể tiếp tục xác minh metadata/proof |
| Không có cache | Active true | Tiếp tục authorization |
| Không có cache | Active false | Từ chối |
| Không có cache | 429/503/timeout | Không cấp quyền |
| Cache hết TTL | AS unavailable | Không cấp quyền |
| Cache còn TTL nhưng `exp` đã qua | Bất kể AS thế nào | Không dùng cache |
| Cache còn TTL, token DPoP-bound | Proof thiếu/sai | Từ chối dù token active cached |

**Security phải không trở thành công tắc “bật nếu AS khỏe”.**

## 19. Timeout, HTTP client và retry: không có property thần kỳ

Ba built-in keys `opaquetoken.*` **không phải một cấu hình đầy đủ cho HTTP transport**. Khi cần timeout/pooling/retry chuyên biệt, phải chọn adapter/HTTP client được Spring Security phiên bản hiện tại hỗ trợ.

Ví dụ namespace riêng:

```yaml
app:
  security:
    oauth:
      introspection:
        connect-timeout: 1s
        read-timeout: 2s
        max-inflight: 64
        max-attempts: 2
```

**Các keys trên là giả định của ứng dụng**, không có tác dụng nếu không được bind và wire vào HTTP client.

### 19.1. Cấu hình HTTP client cần bao gồm

1. Connection/TLS handshake timeout.
2. Response/read timeout và tổng deadline mỗi protected request.
3. Connection pool tối đa, per-host pool và idle eviction.
4. Max number of in-flight introspection calls.
5. Retry budget cho **lỗi tạm thời** đã được định nghĩa; không retry token inactive.
6. Backoff/jitter với giới hạn tổng thời gian.
7. Circuit breaker có trạng thái degraded; không đổi verdict token.
8. TLS trust/hostname validation và hạn chế redirect.
9. Response body size, JSON parser bounds và charset/schema checks.
10. Metrics safe, không ghi raw `token` form body hay Basic credential.

### 19.2. Retry storm xảy ra thế nào?

```text
500 cache misses/s tại RS
  x 3 retries do AS chậm
  x 5 RS instances cùng cấu hình
  => AS có thể nhận nhiều cuộc gọi bổ sung, không chỉ request gốc
```

Mô hình trên minh họa rủi ro **retry amplification**, không phải công thức throughput phổ quát. Phải đo traffic thực, cache hit rate, single-flight và timeout.

**Không retry `active:false`**, và đừng mặc định retry mọi HTTP 429 ngay lập tức. Nếu có `Retry-After` phù hợp, client/RS phải tôn trọng trong ngân sách request deadline và circuit-breaker policy.

## 20. Caching introspection với Spring Boot

Cache có thể giảm số request tới AS nhưng có **revocation lag**. `ProviderManager` bản thân không phải kho token state; một phương án là bọc `OpaqueTokenIntrospector` bằng cache adapter.

```text
BearerTokenAuthenticationFilter
   -> AuthenticationManager
      -> OpaqueTokenAuthenticationProvider
         -> CachingOpaqueTokenIntrospector
            -> AS-backed OpaqueTokenIntrospector
```

### 20.1. Không mặc định có cache từ properties

Đừng giả định:

```properties
spring.security.oauth2.resourceserver.opaquetoken.cache-ttl=60s
```

là key Spring Boot chuẩn. Cần cache implementation riêng, dữ liệu TTL/policy rõ và test. **Không thêm cache chỉ để làm đẹp latency nếu business yêu cầu revoke gần real-time**.

### 20.2. Positive cache TTL

Nếu AS trả `exp` là Unix seconds:

\[
TTL_{\text{effective}}=\max(0,\min(TTL_{\text{configured}}, exp-now-safetyMargin))
\]

Giả sử token chỉ còn 4 giây, cache config 30 giây và safety margin 1 giây → cache tối đa khoảng **3 giây**. Không giữ active verdict qua expiry.

Nếu `exp` vắng mặt, RFC 7662 vẫn cho phép vậy; RS phải có **TTL policy dựa trên AS–RS contract**, hoặc từ chối nếu `exp` được quy định bắt buộc.

### 20.3. Cache key đúng ngữ cảnh và không lộ credential

```text
cache_key =
  trusted_issuer_id + ":" +
  resource_server_id + ":" +
  expected_audience + ":" +
  validation_policy_version + ":" +
  HEX(HMAC_SHA256(local_cache_secret, raw_opaque_token))
```

- Không dùng raw bearer token làm Redis key, log, trace tag hoặc metric label.
- Secret HMAC có purpose riêng và lưu an toàn.
- Không dùng issuer/tenant từ header chưa xác minh để chọn cache.
- Giới hạn TTL, số entry, memory và eviction.
- Nếu AS trả **per-caller metadata projection**, cache phải phân vùng theo RS caller/tenant/policy.

### 20.4. Negative cache

`active:false` có thể cache rất ngắn theo contract để hạn chế lặp token rác, nhưng không cache:

- HTTP 429/503 hoặc network timeout thành `active:false`.
- Response sai schema.
- Hàng triệu token ngẫu nhiên với entry không giới hạn.
- False inactive do AS read replica chưa hội tụ quá lâu.

### 20.5. Single-flight không thay rate limit

500 request **cùng một token** ngay sau cache expiry có thể cùng đợi **một** introspection in-flight. Nhưng 500 token ngẫu nhiên khác nhau vẫn tạo nhiều cache miss; cần concurrency cap, pre-auth rate limit và AS fair-share.

## 21. Revocation, AS replicas và config cache TTL

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Token State

    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS->>DB: Lookup T
    DB-->>AS: active=true
    AS-->>RS: active=true, exp, scope, aud
    Note over RS: Cache trong TTL cho phép
    C->>AS: Yêu cầu revoke hợp lệ
    AS->>DB: Commit revoked(T)
    DB-->>AS: Commit thành công
    AS-->>C: Response theo RFC 7009
    C->>RS: Dùng lại T
    Note over RS: Có thể còn active cache hợp lệ
    RS->>AS: Introspect lại khi cache hết hạn
    AS-->>RS: active=false
    RS-->>C: Từ chối
```

**Revocation HTTP 200 tại AS không bảo đảm RS không nhận token ngay ở cùng mili giây**. End-to-end enforcement còn phụ thuộc:

- Cache TTL và invalidation tại RS.
- Token/Grant state consistency tại AS.
- AS read replicas và partition/failover.
- Clock skew, expiry.
- Các RS instances và regions.

### 21.1. Chọn TTL theo độ nhạy nghiệp vụ

| Resource | Chiến lược minh họa | Trade-off |
| --- | --- | --- |
| Public read-only metadata được bảo vệ | TTL ngắn có kiểm soát | Giảm AS calls, chấp nhận revoke lag theo policy |
| Orders API có dữ liệu khách hàng | TTL thấp, đo revoke propagation | Tăng AS load |
| Billing hoặc thao tác nhạy cảm | TTL rất thấp hoặc introspection thường xuyên hơn theo risk appetite | Phụ thuộc AS availability cao hơn |
| DPoP/mTLS-bound route | Cache metadata `cnf`, **vẫn kiểm proof từng request** | Không được cache quyết định “proof lần trước đúng” |

Các chiến lược là **ví dụ**, không phải tiêu chuẩn TTL áp dụng mọi nơi. Nếu AS replica stale 60 giây, giảm RS TTL 30 xuống 5 giây **không tự đạt revoke lag 5 giây**.

## 22. Multi-issuer/multi-tenant: properties nào là không đủ?

Nếu một RS phục vụ hai issuer hoặc audiences khác nhau, một cặp `introspection-uri`/`client-id`/`client-secret` duy nhất có thể không đủ mô tả trust policy.

```text
/api/orders/**  -> Trusted AS A / audience orders-api
/api/billing/** -> Trusted AS B / audience billing-api
```

Có thể dùng **SecurityFilterChain riêng theo route** hoặc `AuthenticationManagerResolver<HttpServletRequest>` được thiết kế theo nguồn route đã được xác thực. Nhưng không được để client tự khai:

```http
X-Introspection-URI: https://attacker.example.test/collect
X-Issuer: https://attacker.example.test
Authorization: Bearer <TOKEN>
```

rồi RS dùng header này để chuyển raw token và credential RS đi ngoài trust boundary.

### 22.1. Quy tắc bảo vệ

1. Mọi AS được chọn từ server-side allowlist/registry tin cậy.
2. Không suy issuer đáng tin từ prefix/format của opaque token.
3. Cache namespace chứa issuer, RS caller, tenant và policy version.
4. `client_id` trùng tên giữa hai issuer không có nghĩa cùng principal.
5. Test token của issuer A tại route B phải bị từ chối.
6. Gateway phải sanitize/verify `Host`, `X-Forwarded-*` khi ảnh hưởng route.
7. Không để fallback AS cũ nhận token của AS mới vì availability issue.

## 23. Kubernetes: ConfigMap, Secret và rollback

Ví dụ deployment minh họa: config không nhạy cảm qua environment trực tiếp, credential qua Kubernetes Secret.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-resource-server
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-rs
  template:
    metadata:
      labels:
        app: orders-rs
    spec:
      containers:
        - name: orders-rs
          image: example.registry.test/orders-rs:sample-version
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: OAUTH2_RS_INTROSPECTION_URI
              value: https://auth.example.test/oauth2/introspect
            - name: OAUTH2_RS_INTROSPECTION_CLIENT_ID
              value: orders-resource-server
            - name: OAUTH2_RS_INTROSPECTION_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-rs-introspection
                  key: client-secret
```

**Giới hạn của mẫu:** chỉ là mảnh cấu hình Deployment, chưa có readiness/liveness, service account/RBAC, securityContext, network policy, CPU/memory limits, secret manager integration, rollout policy hay đầy đủ metadata Kubernetes. Không coi mẫu là production manifest hoàn chỉnh.

### 23.1. Các bước cần thiết

- Chỉ AS production nhận credential production.
- Secret được bảo vệ bằng RBAC và cơ chế encryption/secret provider phù hợp.
- Không cấp quyền `get/list secrets` rộng cho mọi workload/admin.
- Có egress policy tới đúng AS.
- Rolling deploy/restart để thực sự cập nhật introspection client nếu adapter không live reload.
- Kiểm cả ba RS instances/regions sau rotation.
- Đừng rollback binary kèm cấu hình credential cũ đã bị AS revoke; phải chọn rollback plan an toàn.
- Dùng synthetic test token trong health/security checks, không ghi token vào probes hoặc logs.

### 23.2. Không dùng readiness để phát credential vào log

Một health check không nên in `client-secret` hoặc raw introspection response. Nếu dependency check AS quá thường xuyên, chính health check có thể tạo DoS, đồng thời khiến mọi pod bị đánh unhealthy khi AS tạm chậm.

Readiness policy cần phân biệt **startup config invalid** với **AS outage transient**; không biến sự cố chung AS thành restart storm trên mọi RS instance.

## 24. Kiểm thử properties tại startup

Có ít nhất ba tầng:

1. **Binding test:** giá trị YAML/properties/env được nạp đúng.
2. **Wiring test:** Spring dùng đúng `OpaqueTokenIntrospector`/`SecurityFilterChain`.
3. **Behavior test:** với token active/inactive/AS outage, HTTP route phản ứng đúng.

### 24.1. Kiểm tra cấu hình qua test Environment

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties = {
    "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=" +
        "https://as.test.example.test/introspect",
    "spring.security.oauth2.resourceserver.opaquetoken.client-id=rs-test",
    "spring.security.oauth2.resourceserver.opaquetoken.client-secret=fake-test-only"
})
class OpaquePropertiesBindingTest {

    @Autowired Environment environment;

    @Test
    void loadsExpectedIntrospectionConfig() {
        assertEquals(
            "https://as.test.example.test/introspect",
            environment.getProperty(
                "spring.security.oauth2.resourceserver." +
                "opaquetoken.introspection-uri"));

        assertEquals("rs-test", environment.getProperty(
            "spring.security.oauth2.resourceserver." +
            "opaquetoken.client-id"));

        assertNotNull(environment.getProperty(
            "spring.security.oauth2.resourceserver." +
            "opaquetoken.client-secret"));
        // Không in secret ra test output.
    }
}
```

Đây là test **đọc property**, không chứng minh RS gọi AS hay token có quyền truy cập. Tên miền và secret đều **synthetic**.

### 24.2. Dùng test server cho introspection

Một suite thực tế nên dùng WireMock/MockWebServer hoặc một AS test cô lập để mô phỏng:

- POST tới đúng path.
- Form field `token` đúng; không gửi trong URL query.
- RS caller authentication đúng theo profile.
- HTTP 200 `active:true` với `aud/scope/exp` hợp lệ.
- HTTP 200 `active:false`.
- HTTP 401 do RS credential sai.
- HTTP 429, HTTP 503, timeout, malformed JSON.
- Response active thiếu required audience hoặc sender binding.
- Các đường lỗi không echo raw token vào log/test report.

### 24.3. @DynamicPropertySource

Với AS test endpoint có port động, JUnit/Spring Test có thể bind endpoint khi context khởi tạo:

```java
// PSEUDOCODE: giả định test HTTP server đã được startup.
@DynamicPropertySource
static void resourceServerProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
        () -> testAsServer.baseUrl() + "/oauth2/introspect");
    registry.add(
        "spring.security.oauth2.resourceserver.opaquetoken.client-id",
        () -> "rs-integration-test");
    registry.add(
        "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
        () -> "fake-test-secret");
}
```

Cần chú ý vòng đời `testAsServer` và context cache khi nhiều tests chạy song song. Đây là khung minh họa, không phải một class có thể copy chạy độc lập.

## 25. Kiểm thử HTTP filter thực: MockMvc và E2E

Một unit test đọc `Environment` không chứng minh protected API có bearer filter. Với Servlet stack, dùng `MockMvc` có Spring Security filters hoặc HTTP integration test.

### 25.1. Mẫu assertion cơ bản

```java
// PSEUDOCODE: cần khởi tạo MockMvc đã áp SecurityFilterChain,
// AS test server/introspector, controller và test service phù hợp.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-readonly-token"))
    .andExpect(status().isForbidden());
```

**Nếu POST có CSRF protection và không có CSRF token, response 403 có thể xuất hiện do CSRF chứ không phải vì thiếu scope.** Thiết kế test để xác nhận **đúng nguyên nhân**.

### 25.2. Vì sao @WithMockUser không đủ?

`@WithMockUser` đặt sẵn security identity trong test. Nó hữu ích để kiểm controller authorization riêng, nhưng **không chứng minh raw bearer token được đưa qua `BearerTokenAuthenticationFilter` và AS introspection**.

Cần ít nhất một test request có thật `Authorization: Bearer ...` với AS test để xác nhận path.

### 25.3. Full E2E nên kiểm

1. AS test cấp opaque token có state và aud/scope được chỉ định.
2. RS dùng runtime properties gọi đúng AS.
3. Credential của RS được AS xác thực.
4. RS nhận `active:true` và xây principal.
5. RS kiểm scope/audience và object authorization.
6. Revoke token tại AS và đo RS enforcement sau cache TTL.
7. AS timeout/503 khiến RS **không cấp quyền**.
8. Không có raw token/secret trong logs, traces, error responses.

## 26. Test matrix: cấu hình, xác minh và resilience

| # | Tình huống kiểm thử | Kết quả mong đợi |
| ---: | --- | --- |
| 1 | Đúng ba `opaquetoken` properties, đúng dependencies | RS có đường introspection phù hợp |
| 2 | `introspection-uri` sai tên key | Test config phát hiện thiếu/sai wiring |
| 3 | Đặt URL token endpoint thay introspection | Không xác minh được; fail closed |
| 4 | Đặt JWKS URI vào `introspection-uri` | Không tự chuyển thành JWT validation |
| 5 | `client-id` là OAuth client thay vì RS caller | AS từ chối caller thiếu quyền |
| 6 | Client secret rỗng/không được cấp | Startup/config check lỗi hoặc auth fail closed |
| 7 | Secret thật được commit trong YAML | Security scan/review thất bại |
| 8 | Secret in ra logs/env dump | Privacy test thất bại |
| 9 | Dev profile dùng AS dev | Không chạm AS prod |
| 10 | Prod profile dùng AS prod | Không fallback sang dev |
| 11 | Environment override URL trong YAML | Effective config test phát hiện drift |
| 12 | App chạy default profile không có URI | Không âm thầm dùng endpoint ngoài trust |
| 13 | Biến env `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID` | Bind đúng giá trị |
| 14 | Biến env bị viết sai tên prefix | Config validation phát hiện |
| 15 | AS HTTPS cert sai hostname | Không kết nối |
| 16 | CA AS không nằm trong trust policy | Không kết nối |
| 17 | Redirect từ AS sang host lạ | Không gửi bearer token/RS secret ra ngoài |
| 18 | DNS/network AS unavailable | Không tạo authenticated principal giả |
| 19 | RS introspection client credential sai | Không nhận metadata token |
| 20 | AS yêu cầu mTLS nhưng HTTP client chỉ có Basic | Integration test phát hiện auth mismatch |
| 21 | HTTP 200 + `{"active":true}` với đủ metadata | Tiếp tục authorization |
| 22 | HTTP 200 + `{"active":false}` | 401/deny, không vào handler |
| 23 | HTTP 200 thiếu `active` | Fail closed |
| 24 | HTTP 200 `active:"true"` dạng string | Fail closed |
| 25 | Token expired | Không chấp nhận hoặc dùng cache quá `exp` |
| 26 | Token revoked | Không chấp nhận sau trạng thái thu hồi được thấy |
| 27 | Token có audience Billing tại Orders | Từ chối |
| 28 | Token thiếu audience trong policy bắt buộc | Từ chối |
| 29 | Token issuer khác | Từ chối theo trust contract |
| 30 | Scope `orders:reader` so với `orders:read` | Không cấp sai authority |
| 31 | GET cần read, token có read | Qua route policy nếu object hợp lệ |
| 32 | POST cần write, token chỉ có read | 403 do thiếu scope |
| 33 | Token đúng scope nhưng order thuộc tenant khác | Domain authorization từ chối |
| 34 | HTTP 401 do RS caller credential tại AS | Không nhầm token inactive có thẩm quyền |
| 35 | AS trả HTTP 429 | Không cache thành `active:false` |
| 36 | AS trả HTTP 503 | Không cấp quyền nếu không có cache còn hạn |
| 37 | AS timeout và cache quá TTL | Không dùng stale active |
| 38 | Introspection response body rất lớn | HTTP client có body-size bound |
| 39 | Positive cache TTL > token remaining lifetime | TTL bị chặn bởi `exp` |
| 40 | Token bị revoke trong thời gian cache active | Đo revocation enforcement lag |
| 41 | AS replica trả stale active sau revoke | Test phát hiện lag và vi phạm policy |
| 42 | Negative cache trữ token rác không giới hạn | Size bounds/eviction hoạt động |
| 43 | 500 requests cùng token sau cache miss | Single-flight giảm trùng calls khi bật |
| 44 | 500 requests với token khác nhau | Rate/concurrency budget hạn chế AS load |
| 45 | HMAC cache key bị dùng raw bearer token | Security test phát hiện leak |
| 46 | Cache key lẫn AS issuer hoặc RS policy | Không dùng metadata cross-context |
| 47 | DPoP token bị gửi như Bearer không proof | Route bắt buộc binding từ chối |
| 48 | mTLS-bound token dùng cert khác | Từ chối dù `active:true` |
| 49 | Introspection cache hit, DPoP proof `jti` replay | Replay protection vẫn từ chối |
| 50 | Server cho chọn `X-Introspection-URL` tùy ý | Không SSRF/exfiltration |
| 51 | Spring Security custom bean thay Boot auto-config | Wiring test xác nhận bean thực |
| 52 | Nhiều `SecurityFilterChain` với matcher sai | Protected route không trở thành public |
| 53 | Test chỉ dùng `@WithMockUser` | Coverage không coi là introspection E2E |
| 54 | Production secret rotate C1→C2 | Mọi instance chuyển trước retire C1 |
| 55 | Old secret bị revoke nhưng pod rollback dùng lại | Fail closed, có rollback plan |
| 56 | Actuator env/configprops public | Security review/test thất bại |
| 57 | Client Credentials token không có `sub` user | Không tự tạo human principal |
| 58 | API logs echo introspection response | Privacy test thất bại |
| 59 | `no-store` HTTP nhưng app cache riêng có policy | Cache được kiểm TTL/retention |
| 60 | Upgrades Spring Boot/Security | Regression trên properties, DSL và provider |
| 61 | Redis/caching backend outage | Không làm token validation fail-open |
| 62 | Wrong HTTP scheme `http://` trong prod | Config trust validation từ chối |
| 63 | Deployment secret thiếu quyền đọc | Startup/readiness và alert phản ánh lỗi |
| 64 | Env vars tồn tại nhưng properties file override ngoài ý muốn | Effective config test phát hiện |
| 65 | Spring app vừa OAuth client vừa RS | Không dùng nhầm OAuth client credentials |
| 66 | AS introspection chỉ trả `active:true` nhưng RS cần scope | RS từ chối nếu thiếu required evidence |
| 67 | DPoP proof đúng nhưng token revoked | Vẫn từ chối token |
| 68 | Cache TTL hết và AS trả 429 | Không cho qua dựa stale cache |
| 69 | Client retry liên tục khi AS bị 503 | Retry budget/backoff giảm amplification |
| 70 | AS phục vụ nhiều RS, một RS bị flood | Per-caller fair share duy trì capacity |

**Không chỉ test HTTP status.** Ví dụ cần chứng minh scope bị từ chối thì token phải active, aud/exp đúng, object policy cho phép; nếu request 403 vì CSRF hoặc 401 vì token expired thì chưa chứng minh đúng logic scope.

## 27. Given–When–Then cho cấu hình theo properties

```gherkin
Feature: Spring Boot properties cho opaque token Resource Server

  Scenario: RS đọc đúng introspection endpoint và credentials
    Given Boot app có opaquetoken.introspection-uri và RS client credentials
    And AS test đang phục vụ endpoint tin cậy
    When client gọi GET /api/orders với opaque access token active
    Then RS gửi introspection tới AS test endpoint
    And AS nhận đúng identity của RS caller
    And business authorization kiểm đúng scope/audience

  Scenario: Token inactive không được đăng nhập thành công
    Given AS trả HTTP 200 và {"active": false}
    When client trình bày bearer token ở protected API
    Then Resource Server từ chối request
    And handler không được thực thi

  Scenario: Đổi URI bằng environment override phải được phát hiện
    Given application-prod.yml khai báo AS production
    And runtime environment override URI bằng một host ngoài allowlist
    When ứng dụng khởi tạo
    Then policy validation phải phát hiện sai AS
    And ứng dụng không gửi token tới host ngoài trust

  Scenario: AS unavailable không làm bật quyền
    Given RS không có introspection cache còn hạn
    And AS introspection timeout
    When client gọi protected API với bearer token
    Then RS không tạo Authentication thành công
    And RS trả lỗi phù hợp API contract

  Scenario: Audience của token không khớp API
    Given token active có aud=billing-api
    And Orders API yêu cầu aud=orders-api
    When client gọi Orders với token đó
    Then audience validator từ chối
    And không có business operation được thực hiện

  Scenario: Secret rotation an toàn qua rolling deployment
    Given AS tạm hỗ trợ credential C1 và C2 của RS
    And platform thay runtime secret của mỗi RS instance sang C2
    When AS logs chứng minh mọi RS instance đã dùng C2
    Then platform có thể retire C1 theo change policy
    And RS không dùng C1 sau khi đã bị revoke

  Scenario: Custom introspector không bỏ binding
    Given route yêu cầu DPoP hoặc mTLS-bound access token
    And AS introspection có active=true nhưng thiếu cnf bắt buộc
    When client gửi token tới protected route
    Then RS từ chối theo sender-binding contract
    And không tự coi token là bearer thuần

  Scenario: Schema và logs không làm lộ credential
    Given AS test response có scope, aud, sub và exp
    When RS introspect token và ghi audit
    Then logs không chứa raw Authorization header
    And logs không chứa RS client secret
    And metrics không có raw token hoặc subject làm label
```

Đây là **đặc tả kịch bản**, chưa phải test executable nếu không thêm test server, fixtures, setup/teardown và assertions đúng lớp.

## 28. Troubleshooting: các lỗi hay gặp

| Triệu chứng | Nguyên nhân hay gặp | Kiểm tra an toàn |
| --- | --- | --- |
| `401` với mọi token, AS không có request | Wrong prefix, bean/chain không gọi introspection, gateway chặn | Kiểm effective URI, active bean/filter |
| AS báo 401 caller | Sai RS `client-id`/secret, credential hết hiệu lực | Kiểm registration AS và rotation, không in secret |
| AS báo 400/415 | Sai endpoint/method/content type | RFC 7662 POST form vs custom contract |
| TLS handshake error | Private CA/cert hostname/chain | Trust store của introspector HTTP client |
| 404 tại introspection URL | Đặt nhầm token/revoke endpoint hoặc path | Xác minh AS endpoint metadata |
| `active:true` nhưng API trả 403 | Scope thiếu, method security, CSRF hoặc object policy | Test chính xác reason trong filter/service |
| Token Billing dùng được tại Orders | Thiếu audience validation | Wrapper/contract test cho `aud` |
| Token revoked vẫn dùng được ít lâu | Positive cache TTL, AS replica lag | Đo revocation enforcement lag |
| Dev chạy, prod lỗi | Profiles/env overrides, CA/secret khác | Kiểm runtime config an toàn |
| Một số pods xác minh, một số báo 401 | Secret rotation chưa đồng bộ hoặc AS partition | Kiểm rollout revision, caller identity |
| AS tăng p99 khi cache cold | Nhiều introspection misses, không có single-flight | Metrics cache/AS/inflight |
| Retry làm AS quá tải | HTTP client retry không giới hạn | Deadline, retry budget, backoff |
| API báo 401 khi AS outage | Exception translation mặc định đang phân loại lỗi khác | Custom handler và test, không cấp quyền |
| Unit test pass nhưng API public | Test mock principal bỏ filter, chain matcher sai | MockMvc/HTTP E2E với Bearer header |
| `@ConfigurationProperties` không bind app keys | Thiếu scan/enable, sai prefix | Kiểm bean registration và startup validation |
| `introspection-cache-ttl` không có hiệu lực | Key custom không được code dùng | Trace wiring/cache adapter |
| Chuyển Spring Security version bị lỗi API | DSL/implementation thay đổi | Recheck Javadoc, upgrade regression |
| Actuator công khai config | Management endpoints bảo vệ kém | RBAC/network restriction/sanitization |

### 28.1. Phân biệt ba lớp lỗi khi điều tra

- **Configuration error:** sai URI/credential/profile/trust store.
- **Token/authorization error:** inactive token, wrong audience, insufficient scope, bad sender proof.
- **Infrastructure error:** timeout, AS overload, DNS, DB state lag, TLS outage.

Nếu dashboard chỉ có một counter “authentication failed” cho cả ba, on-call sẽ dễ **đòi client refresh token liên tục khi AS đang hỏng**, làm outage nặng hơn.

## 29. Observability: cấu hình đúng nhưng không lộ dữ liệu

Những metrics hữu ích:

- `oauth_introspection_requests_total` theo outcome an toàn và RS route group.
- `oauth_introspection_latency_seconds` p50/p95/p99.
- `opaque_token_authentication_denied_total` theo reason enum.
- `introspection_cache_hit_ratio` và cache sizes.
- `introspection_http_status_total` theo mã/trạng thái AS.
- `introspection_inflight` và concurrency rejection.
- `credential_rotation_current_revision` ở dạng ID cấu hình không nhạy cảm.
- `revocation_enforcement_lag_seconds` theo policy/route, không label raw token.
- `security_chain_route_test_status` từ canary test phù hợp.

### Structured log tốt

```json
{
  "event": "oauth.introspection_unavailable",
  "service": "orders-resource-server",
  "route_group": "orders-read",
  "reason": "as_timeout",
  "request_id": "req-727",
  "retryable": true
}
```

**Không log** `Authorization`, raw bearer token, RS client secret, DPoP proof JWT, full introspection request/response hoặc personally identifying attributes khi không cần. Không đẩy raw token/HMAC fingerprint hoặc `sub` vào Prometheus labels: vừa tăng cardinality vừa có thể liên kết hoạt động.

**Lưu ý privacy:** Opaque token không tự an toàn để log chỉ vì không đọc được payload; bản sao chuỗi còn active vẫn là bearer credential.

## 30. Case study: Orders, Billing và Reports dùng chung AS

**Mô hình minh họa:**

- Orders API có `aud=orders-api`, `scope=orders:read/write`.
- Billing API dùng `aud=billing-api` và bắt buộc mTLS sender constraint.
- Reports API có `aud=reports-api`, phần lớn Client Credentials flow.
- AS phục vụ RFC 7662 tại `https://auth.example.test/oauth2/introspect`.
- Mỗi RS có **introspection client identity riêng**, quyền metadata tối thiểu.
- Access token opaque TTL khoảng 15 phút theo AS policy, RS caches tùy route.

### 30.1. Cấu hình chung

Mỗi ứng dụng dùng cùng **property prefix** nhưng **giá trị `client-id` và secret khác nhau**. AS có thể trả per-RS metadata projection; RS phải tách cache namespace và kiểm audience.

| RS | Introspection caller ID minh họa | Audience cần | Permission layer |
| --- | --- | --- | --- |
| Orders | `orders-rs` | `orders-api` | Scope + order owner/tenant |
| Billing | `billing-rs` | `billing-api` | Scope + mTLS cert binding + transaction policy |
| Reports | `reports-rs` | `reports-api` | Scope + service identity/quota |

### 30.2. Sự cố 1: Billing token được dùng tại Orders

AS có thể trả `active:true` vì token vẫn active. Nếu Orders không kiểm `aud`, attacker có thể thử dùng token ngoài audience đúng. **Mitigation:** field contract và audience validation; test rằng token Billing bị từ chối tại Orders dù scope string vô tình giống nhau.

### 30.3. Sự cố 2: cache RS sống quá lâu

Orders cache `active:true` 10 phút trong khi token chỉ còn 2 phút. Sau `exp`, nếu cache không giới hạn bởi thời hạn token, RS có thể cho qua sai.

**Mitigation:** TTL min theo token expiry, test boundary `now>=exp`, revocation lag metrics và invalidate khi policy thay đổi.

### 30.4. Sự cố 3: thay secret trong Kubernetes

Platform rotate `billing-rs` secret, AS chấp nhận C2 nhưng một pod còn dùng C1 đã revoke. Pod đó bắt đầu nhận HTTP 401 cho introspection.

**Mitigation:** rolling restart, AS overlap window, completion barrier, monitor theo RS instance và rollback an toàn. Không chuyển sang dùng secret Orders để “cứu” Billing.

### 30.5. Sự cố 4: AS bị token spraying

Attacker gửi rất nhiều token ngẫu nhiên khiến cache miss tại Orders tăng. AS vượt capacity, Billing/Reports không introspect được.

**Mitigation:** pre-auth budget, rate/concurrency limit ở RS, fair-share theo RS introspection caller ở AS, cache/single-flight, bounded retry, fail closed. **Không** bỏ introspection khi AS chậm.

### 30.6. Bằng chứng chấp nhận rollout

- Các profiles/env effective config trỏ đúng AS.
- Mỗi RS có credential riêng, auth theo quyền đã cấp.
- 401/403 phân biệt rõ, outage không vào handler.
- Audience/scope/object policy được test.
- Billing mTLS binding đúng và không hạ cấp bearer.
- Revoke lag đo được trong ngưỡng đã phê duyệt.
- Logs/metrics không chứa raw token hoặc secret.

## 31. Runbook khi thay đổi properties

### Trước rollout

1. Xác định AS endpoint, caller ID, audience, scope và trust policy.
2. Xác nhận secret manager đã cấp RS credential ở môi trường đích.
3. Kiểm TLS CA/hostname và egress rules.
4. Kiểm phiên bản Spring Boot/Security và behavior của custom beans.
5. Chạy unit/contract tests, AS test integration và config binding tests.
6. Nếu rotate credential, cấu hình overlap C1/C2 ở AS khi cơ chế hỗ trợ.
7. Xác nhận rollback không cần credential đã bị hủy.
8. Không log các biến bí mật để debug.

### Trong canary

1. Rollout một phần RS instances.
2. Xác nhận actual `SecurityFilterChain` gọi đúng introspector.
3. Test token active, inactive, wrong audience và thiếu scope.
4. Test AS 429/503/timeout khi không có fresh cache.
5. Theo dõi 401/403/429/503, AS p99, client-auth failures, cache misses.
6. Kiểm APM, access log và error traces không chứa credential.
7. Chỉ tăng tỷ lệ rollout khi các chỉ số và kiểm thử đạt yêu cầu.

### Sau rollout

1. Xác minh mọi instance/profile dùng revision/credentials mới.
2. Thu hồi credential cũ sau consistency barrier.
3. Đo revocation enforcement lag trên nhiều vùng nếu có.
4. Review HTTPS trust và expiration/rotation calendar.
5. Ghi owner, change ID, kết quả test, runbook và thời điểm review.
6. Kiểm production config drift định kỳ và sau Spring upgrades.

**Khi sự cố:** không giải quyết bằng cách `permitAll()` hoặc trả principal thành công giả trong introspector. Ưu tiên sửa endpoint/credential/capacity và giữ protected API fail closed.

## 32. Checklist triển khai production

### Properties & profiles

- [ ] Có đúng `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri`.
- [ ] Có `client-id` và `client-secret` của **RS caller**, không nhầm OAuth client.
- [ ] `introspection-uri` trỏ endpoint RFC 7662 tin cậy qua HTTPS.
- [ ] Không nhầm JWT `issuer-uri`/`jwk-set-uri` với opaque introspection.
- [ ] Không lưu secret thật trong `application.yml`, `application.properties` hoặc image.
- [ ] Dev/staging/prod có AS và credentials tách biệt.
- [ ] Environment overrides, property precedence và active profile được xác minh.
- [ ] Có startup validation cho URI allowlist, secret presence và required app policy.

### Spring Security & authorization

- [ ] Có `SecurityFilterChain` bảo vệ toàn bộ protected routes.
- [ ] DSL opaque token và `OpaqueTokenIntrospector` thực sự được wire.
- [ ] Custom introspector bean không vô tình vô hiệu Auto-configuration.
- [ ] Không có authentication provider/fallback permitAll khi AS lỗi.
- [ ] `active` được kiểm đúng boolean; không coi HTTP 200 là active.
- [ ] Issuer/audience/scope/expiry được kiểm theo contract.
- [ ] Token bị revoke/expired không được truy cập sau enforcement window.
- [ ] Scope mapping `SCOPE_` không bị nhầm với roles.
- [ ] Object/tenant authorization được kiểm độc lập.
- [ ] mTLS/DPoP metadata và proof được kiểm từng request nếu dùng.

### Resilience, cache và bảo mật dữ liệu

- [ ] AS TLS trust/hostname/proxy/redirect được kiểm đúng.
- [ ] HTTP connect/read timeout và concurrency guard được cấu hình qua client thật.
- [ ] Retry có giới hạn, backoff, không retry `active:false`.
- [ ] Không cache HTTP 429/503/timeout thành `active:false`.
- [ ] Positive cache TTL không vượt `exp` và policy.
- [ ] Negative cache có size/TTL bounds.
- [ ] Cache keys theo issuer/RS/tenant/policy, không dùng raw token.
- [ ] AS/RS outage không khiến request được cấp quyền.
- [ ] Có fair-share/limiting để chống token spraying.
- [ ] Actuator/log/tracing không lộ raw token/secret/PII.

### Kiểm thử & vận hành

- [ ] Có property binding test và effective config test.
- [ ] Có integration test AS introspection request và caller credential.
- [ ] Có HTTP test qua Bearer filter thực, không chỉ `@WithMockUser`.
- [ ] Có test active false, wrong audience, scope và object policy.
- [ ] Có test AS 401/429/503/timeout/TLS lỗi.
- [ ] Có test caching, token expiry, revocation lag, key rotation.
- [ ] Có test config drift, multi-profile, secret rotation và rollback.
- [ ] Có runbook, owner, metrics và alert không lộ credential.
- [ ] Có regression tests sau thay Spring Boot/Security version.

## 33. Câu hỏi tự kiểm tra

1. Ba properties chuẩn cho Spring Boot opaque resource server là gì?
2. Tại sao `client-id`/`client-secret` ở `opaquetoken` không phải credentials của OAuth client đang gọi API?
3. `introspection-uri` khác `token endpoint`, `revocation endpoint` và JWKS ra sao?
4. Có thể dùng `jwt.issuer-uri` để tự động xác minh opaque token không?
5. `application.yml` và `application.properties` khác nhau thế nào về ý nghĩa các keys?
6. Khi nào environment variable có thể làm giá trị runtime khác file repo?
7. Vì sao không nên in effective `client-secret` ra startup logs?
8. Có cần credential riêng cho dev và prod không? Vì sao?
9. Vì sao đặt `spring.security.oauth2.resourceserver.opaquetoken.expected-audience` không tự bật audience check?
10. `AuthenticationManager`, `OpaqueTokenAuthenticationProvider` và `OpaqueTokenIntrospector` đóng vai trò gì?
11. Vì sao chỉ thêm properties không chứng minh mọi route đã được bảo vệ?
12. `SCOPE_orders:read` khác `ROLE_orders:read` ở đâu?
13. Vì sao `active:true` chưa đủ cho Orders API nếu token `aud=billing-api`?
14. Nếu AS không trả `exp` nhưng RS cần cache expiry, phải làm gì?
15. Khi `OpaqueTokenIntrospector` custom bean thay auto-config, có thể gặp vấn đề wiring nào?
16. `csrf.disable()` trong API bearer-only có nên copy sang ứng dụng có cookie sessions không?
17. Token bị revoke có thể còn được RS chấp nhận trong TTL cache không?
18. Khi AS trả HTTP 429, có được cache thành `active:false` không?
19. Vì sao AS timeout không được tạo authenticated principal giả?
20. Nếu app cần timeout 2 giây, có key chung `opaquetoken.read-timeout` chắc chắn được Boot hỗ trợ không?
21. Vì sao mỗi introspection request có thể gây tải tới nhiều tầng AS/storage?
22. Cách nào ngăn 500 request cùng token gây 500 introspection calls?
23. Vì sao 500 token rác khác nhau vẫn phải có rate limit/concurrency guard?
24. Khi Kubernetes Secret được cập nhật, introspector có chắc tự reload secret không?
25. Một token DPoP-bound có thể dùng như Bearer thuần nếu `cnf` vắng mặt không?
26. Tại sao `@WithMockUser` không chứng minh đường bearer introspection?
27. Cần test nào để phân biệt 403 do thiếu scope với 403 do CSRF?
28. Có nên cho client tự đặt `X-Issuer` để RS chọn AS tùy ý không?
29. Những metric nào giúp phát hiện AS caller auth fail và config drift?
30. Các bước nào phải hoàn tất trước khi retire credential C1 sau rotation?
31. Khi tăng Spring Security version, những phần nào cần kiểm lại?
32. Một deployment được gọi là fail closed khi các điều kiện nào được chứng minh?

## 34. Ghi nhớ

**Spring Boot cung cấp ba properties lõi** để cấu hình OAuth2 Resource Server xác minh opaque access token:

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=orders-resource-server
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${OAUTH2_RS_INTROSPECTION_SECRET}
```

Những properties này thiết lập **AS endpoint và cách RS xác thực khi gọi introspection**; không tự giải quyết toàn bộ issuer/audience/scope/expiry/binding/object authorization.

**Bảo vệ API cần SecurityFilterChain thật**, opaque provider/introspector được wire đúng, validation đầy đủ, kiểm quyền theo route và object. **Khi AS không xác minh được token, không được tạo Authentication thành công**; HTTP 429/503/timeout là tình huống vận hành, khác `active:false` có thẩm quyền.

**Externalized configuration là một phần của bảo mật**, không chỉ là tiện ích deploy: profiles và overrides phải đúng, secrets được bảo vệ/rotate, AS TLS được tin, cache không vượt expiry, revocation lag được đo và logs không được có raw bearer token.

Một triển khai đáng tin cần kết hợp **properties + code policy + tests + vận hành**. Chỉ khi cả bốn nhất quán mới có thể nói Resource Server đã xác minh opaque token đúng theo mục tiêu hệ thống.

### Tài liệu chuẩn và hướng dẫn tham khảo

- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình opaque token, introspection và authority mapping.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `AuthenticationManager`, `ProviderManager`, `AuthenticationProvider`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): matcher, scope authorities và access policies.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, precedence và config binding.
- [Spring Boot Reference — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): dev/prod config và profile activation.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): auto-configuration và resource server integration.
- [Spring Boot Reference — Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties): type-safe binding và validation.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, token, grants và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials, `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, caller authentication/authorization và response metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): hạn chế audience/resource của access token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client auth và `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, sender-constrained access token và proof replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best practices.

*Các endpoint, YAML/Kubernetes manifests, TTL, timeout, code Java/JUnit, test token và cấu hình bổ sung `app.*` trong bài là ví dụ. Không mặc định rằng một property tùy biến hoặc API đã xuất hiện trong ví dụ tồn tại ở mọi phiên bản Spring Boot. Khi sử dụng thực tế cần đối chiếu tài liệu đúng phiên bản, chạy tests với AS thử nghiệm và thực hiện Content QA chuyên môn ở STEP 6.*
