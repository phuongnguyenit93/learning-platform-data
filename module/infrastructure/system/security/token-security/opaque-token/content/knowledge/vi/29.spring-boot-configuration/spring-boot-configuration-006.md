# Cấu hình OAuth 2.0 opaque access token bằng YAML trong Spring Boot

## 1. Vì sao cấu hình YAML là một phần của bảo mật token?

Trong một ứng dụng **Spring Boot** đóng vai trò **OAuth 2.0 Resource Server (RS)**, việc xác minh opaque access token thường cần liên hệ với **Authorization Server (AS)** qua token introspection. RS cần biết **endpoint nào được tin**, **credential nào dùng để xác thực RS với AS**, token có còn hiệu lực không và request có đủ scope, đúng audience, đúng quyền nghiệp vụ hay không.

Phần kết nối thường được cấu hình trong `application.yml`:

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

Đây không chỉ là các chuỗi cấu hình. Nếu `introspection-uri` trỏ nhầm môi trường hoặc bị kẻ tấn công điều khiển, RS có thể gửi **raw bearer access token** tới một server không đáng tin. Nếu credential của RS bị ghi vào source, log hoặc image, người khác có thể truy vấn AS bằng quyền của RS. Nếu ứng dụng chỉ nhìn `active=true` mà bỏ audience/scope/tenant, token hợp lệ cho API khác có thể bị dùng sai.

Bài học thuộc chương **Spring Boot configuration**, đề mục **Cấu hình theo YAML**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module tập trung vào cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT, xác minh qua introspection và thiết kế quản lý scope, audience, expiration, revocation, caching cùng fault tolerance an toàn.

> **Nguyên tắc:** YAML khai báo **đầu vào cấu hình**; Spring Security và mã ứng dụng mới **thực thi chính sách bảo mật**. Không phải tên property nào tự nghĩ ra trong `application.yml` cũng khiến hệ thống kiểm audience, bật cache hoặc fail closed.

## 2. Mục tiêu bài học và phạm vi phiên bản

Sau bài này, người học có thể:

1. Viết đúng các property YAML cho opaque resource server của Spring Boot.
2. Phân biệt `application.yml`, profile-specific config, biến môi trường, cấu hình container và secret store.
3. Hiểu cách Spring Boot **nạp, ưu tiên và bind** các nguồn cấu hình.
4. Kết nối cấu hình YAML với `SecurityFilterChain` và `OpaqueTokenIntrospector`.
5. Phân biệt thuộc tính built-in và **thuộc tính tùy chỉnh cần Java code**.
6. Tránh hardcode secret, dùng HTTPS và triển khai secret rotation.
7. Đặt chính sách audience, issuer, token type, expiry, scope và quyền tài nguyên an toàn.
8. Xử lý timeout/AS outage bằng **fail closed**, không coi lỗi dependency là `active=false` đã chứng minh.
9. Thiết kế cache và revocation SLO có trách nhiệm, không giả định caching tự bật bằng YAML.
10. Kiểm thử cả **configuration binding** lẫn luồng introspection thực tế, không chỉ unit test authorization.
11. Chẩn đoán cấu hình sai và viết checklist trước khi deploy.

**Phiên bản minh họa:** Java 17+, **Spring Boot 3.x và Spring Security 6.x**, ứng dụng **Servlet/MVC**. Một số builder/constructor có thể thay đổi hoặc deprecated ở các phiên bản Spring Security mới hơn; cần kiểm phiên bản thực tế trước khi sử dụng ví dụ code. **WebFlux** sử dụng reactive resource-server stack và `SecurityWebFilterChain`, không copy toàn bộ Java Servlet configuration.

## 3. Kiến trúc: YAML đi qua những lớp nào?

```mermaid
flowchart TD
    CFG[application.yml / ConfigData / Environment / Secrets] --> BIND[Spring Boot property binding]
    BIND --> OAUTH[Opaque Token Resource Server configuration]
    OAUTH --> CHAIN[SecurityFilterChain]
    CHAIN --> BEARER[BearerTokenAuthenticationFilter]
    BEARER --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> INTRO[OpaqueTokenIntrospector]
    INTRO -->|Authenticated HTTPS POST| AS[Authorization Server introspection]
    AS --> STORE[(Token status, scope, audience, expiry)]
    INTRO --> PRINCIPAL[Verified principal + authorities]
    PRINCIPAL --> AUTHZ[Request authorization / method security]
    AUTHZ --> API[Business API + object/tenant policy]
```

Một request đi theo hướng:

```text
Client
  -- Authorization: Bearer <opaque-access-token> -->
Tasks Resource Server
  -- introspect(token, authenticated RS client) -->
Authorization Server
  -- active / aud / scope / exp / sub -->
Tasks Resource Server
  -- cho phép hay từ chối theo chính sách -->
Tasks API
```

Chỉ các yêu cầu được phép mới đến business logic. `SecurityFilterChain` cần thực sự áp dụng trên route đó; việc tồn tại property trong YAML **không tự chứng minh mọi endpoint đều được bảo vệ**.

## 4. Resource Server, OAuth Client và Authorization Server khác nhau thế nào?

| Vai trò | Sử dụng access token | Cần cấu hình gì? |
|---|---|---|
| **OAuth Client** | Xin token rồi gửi đến API. | Client registration/authorization flow, `client-id`, redirect URI, v.v. theo client type. |
| **Authorization Server** | Cấp token, quản lý grant/state/revocation, triển khai introspection. | Token endpoint, introspection endpoint, Client authentication và policy do AS sở hữu. |
| **Resource Server** | Nhận access token và kiểm hiệu lực/quyền để bảo vệ tài nguyên. | `resourceserver.opaquetoken.*`, `SecurityFilterChain`, authorization policy. |

**Hai loại "client-id" không được đánh đồng:** một ứng dụng có thể vừa là OAuth Client để gọi API khác, vừa là Resource Server nhận token. Khi đó:

- `spring.security.oauth2.client.registration.*` thuộc **OAuth Client** configuration.
- `spring.security.oauth2.resourceserver.opaquetoken.client-id` là **danh tính được RS dùng để xác thực khi gọi introspection**.

Đừng lấy credential của frontend public Client làm credential introspection server-to-server. Mỗi RS nên có identity và quyền introspection phù hợp.

## 5. Dependencies: YAML không thay thư viện cần thiết

Đối với Spring Boot MVC:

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

Ví dụ Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Nếu muốn dùng `/actuator/health` hoặc metrics, cần thêm `spring-boot-starter-actuator` theo phạm vi deployment:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-actuator")
```

Không giả định chỉ thêm YAML `management.endpoints...` là Actuator đã được đưa vào classpath. Cần quản lý dependencies bằng Boot BOM/parent tương ứng và kiểm compatibility khi nâng cấp.

## 6. Cấu hình `application.yml` tối thiểu

Ví dụ cấu hình chỉ chứa phần cần cho RS:

```yaml
spring:
  application:
    name: tasks-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Ý nghĩa:

| Property | Giá trị mong đợi | Hệ quả nếu sai |
|---|---|---|
| `spring.application.name` | Tên ứng dụng dùng cho vận hành. | Sai tagging/logging; không thay xác minh token. |
| `...opaquetoken.introspection-uri` | URL HTTPS tới introspection endpoint của **AS tin cậy**. | Gọi nhầm AS/môi trường, gửi raw bearer token sai đích. |
| `...opaquetoken.client-id` | Danh tính RS khi xác thực với AS, theo contract. | Không được phép introspect hoặc lẫn quyền giữa RS. |
| `...opaquetoken.client-secret` | Bí mật của RS introspection client. | AS từ chối hoặc secret bị lộ khi cấu hình sai. |

`introspection-uri` là **URI tới token introspection endpoint** theo RFC 7662, không phải:

- Trang login của user.
- OAuth authorization endpoint `/authorize`.
- OAuth token issuance endpoint `/token`.
- JWT JWK Set URI.
- URL Resource Server/Tasks API.

### 6.1. Không đặt secret trực tiếp trong YAML version control

Tránh:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-id: tasks-rs
          client-secret: "production-real-secret-here" # KHÔNG LÀM
```

Một secret commit vào Git có thể tồn tại trong lịch sử repository, CI artifacts và caches ngay cả khi xóa ở commit sau. Nếu đã lộ, hãy xử lý **credential rotation/incident** thay vì chỉ sửa dòng YAML.

### 6.2. Không để biến secret có default rỗng vô tình

Tránh trong production:

```yaml
client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET:}
```

Default rỗng có thể che lỗi cấu hình hoặc khiến ứng dụng chạy trong trạng thái chưa bảo đảm tích hợp. Khi hệ thống bắt buộc có credential, cấu hình nên **fail fast** nếu thiếu hoặc sai, đồng thời có startup validation phù hợp.

## 7. YAML: indentation, dấu hai chấm, kiểu dữ liệu và chuỗi

Spring Boot YAML là cấu trúc phân cấp dựa vào **khoảng trắng**, khác với `application.properties` dùng key phẳng.

### 7.1. Các property tương đương dạng phẳng

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=${OAUTH2_INTROSPECTION_URI}
spring.security.oauth2.resourceserver.opaquetoken.client-id=${OAUTH2_INTROSPECTION_CLIENT_ID}
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Tương đương cấu trúc `spring → security → oauth2 → resourceserver → opaquetoken` trong YAML.

### 7.2. Sai indentation làm property không bind đúng

Ví dụ **sai**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
        introspection-uri: https://auth.example.com/oauth2/introspect
```

Ở đây `introspection-uri` là sibling của `opaquetoken`, không phải con của nó. Spring có thể không bind giá trị vào property mong đợi.

**Không nhìn YAML “có chữ introspection-uri” rồi kết luận đã cấu hình đúng.** Hãy kiểm property binding/conditions trong test startup.

### 7.3. Cẩn thận với tab và duplicate keys

- Dùng **spaces**, không dùng tab cho indentation.
- Không lặp cùng key ở một mapping; duplicate YAML keys có thể gây lỗi hoặc ứng xử ngoài dự kiến tùy parser/thiết lập, nên linter cần phát hiện.
- Chú ý `:`, `#`, `{ }` và nội dung chứa ký tự đặc biệt: quote string khi cần.
- Đừng đổi dấu hyphen làm biến tên property không còn tương ứng.

### 7.4. Đúng tên `opaquetoken`

Property path chuẩn ở ví dụ Spring Boot 3.x là:

```text
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri
spring.security.oauth2.resourceserver.opaquetoken.client-id
spring.security.oauth2.resourceserver.opaquetoken.client-secret
```

Không tự chuyển segment thành `opaque-token` và trông chờ mọi biến thể tùy ý được Spring Boot nhận. Với cấu hình có tác động bảo mật, ưu tiên **canonical property name** và kiểm metadata/binding thực tế.

### 7.5. Number, Boolean và Duration

```yaml
server:
  port: 8080

app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.example.com"
      connect-timeout: 2s
      read-timeout: 3s
      positive-cache-ttl: 5s
      deny-on-introspection-error: true
```

Những trường dưới `app.security.opaque-token` ở đây là **custom application properties**, **không phải Spring Security built-ins**. Chỉ có hiệu lực nếu mã Java bind/validate và sử dụng chúng; ví dụ `deny-on-introspection-error: true` **không tự thực thi fail closed**.

## 8. Đường đi cấu hình: built-in và custom

| Nhóm | Key | Có tự được framework hiểu không? |
|---|---|---|
| Built-in opaque introspection | `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | Có, khi đúng dependencies/configuration. |
| Built-in opaque introspection | `...opaquetoken.client-id` | Có. |
| Built-in opaque introspection | `...opaquetoken.client-secret` | Có. |
| Custom resource authorization | `app.security.opaque-token.expected-audience` | **Không**, phải viết code. |
| Custom HTTP timeout | `app.security.opaque-token.connect-timeout` | **Không** tự áp vào HTTP introspection client. |
| Custom cache | `app.security.opaque-token.positive-cache-ttl` | **Không** tự bật cache. |
| Custom revocation target | `app.security.opaque-token.revocation-staleness-budget` | **Không** tự phát event/invalidations. |
| Custom tenant policy | `app.security.opaque-token.allowed-issuers` | **Không** tự triển khai multi-AS trust. |
| Built-in server port | `server.port` | Có, cho HTTP server khi Boot hỗ trợ. |
| Built-in Actuator exposure | `management.endpoints.web.exposure.include` | Có khi Actuator được cài và endpoint tương ứng có sẵn. |

Một file YAML có thể hoàn toàn hợp lệ về syntax và được Spring Boot nạp, nhưng **property tùy chỉnh chưa có mã đọc** thì không mang lại bất kỳ kiểm soát bảo mật nào.

## 9. Cấu hình YAML có đồng nghĩa đã bật opaque token authentication?

**Không phải trong mọi trường hợp.** Hành vi auto-configuration phụ thuộc Spring Boot version, dependencies và các bean người dùng đã khai báo.

Nếu ứng dụng **tự định nghĩa bean `SecurityFilterChain`**, cần bảo đảm API chain khai báo Resource Server:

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
class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Dành cho REST API dùng Bearer header, không dùng cookie auth.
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
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

Đây là một chain không giới hạn `securityMatcher` nên dùng làm fallback bảo vệ các HTTP requests của servlet app (trừ trường hợp có chains khác ưu tiên hơn). `permitAll` chỉ áp dụng đúng GET health.

### 9.1. Lưu ý về CSRF

`csrf.disable()` có thể phù hợp cho **stateless API chỉ chấp nhận bearer token qua Authorization header**, vì browser không tự gắn header đó như credential theo cơ chế cookie. Nhưng nếu API/BFF dùng session cookie, **không tắt CSRF vô điều kiện**; cần threat model và cấu hình riêng.

### 9.2. Scope thành Spring authorities

Khi introspection trả:

```json
{
  "active": true,
  "scope": "tasks:read tasks:write",
  "aud": "https://tasks-api.example.com"
}
```

Spring Security opaque token support thường ánh xạ scope thành authorities `SCOPE_tasks:read` và `SCOPE_tasks:write` theo converter mặc định. `hasAuthority("SCOPE_tasks:read")` là kiểm tra Spring, không phải chuỗi scope nguyên bản. Nếu ứng dụng tùy biến converter thì test theo contract mới.

### 9.3. Route authorization không thay quyền đối tượng

Một bearer token có `SCOPE_tasks:read` chưa chắc cho phép đọc `task-42` thuộc user/tenant khác. Cần method/service/database authorization cho **subject, tenant, object ownership và action**.

## 10. Introspection HTTP: cấu hình này thực sự tạo request gì?

Một yêu cầu tới RS:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_demo_token
```

RS có thể hỏi AS (minh họa giao thức RFC 7662):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_token&token_type_hint=access_token
```

`token_type_hint` là tùy chọn theo RFC 7662, không phải điều kiện tự xác minh token type. Introspection HTTP client có thể gửi token mà không có hint; AS phải xác định loại token và policy.

Response ví dụ:

```json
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

**AS xác nhận trạng thái token, còn RS quyết định token có hợp lệ và đủ quyền cho resource cụ thể hay không.** `active=true` không tự chứng minh bên cầm bearer token là Client ban đầu được cấp token.

### 10.1. Các trường cần hiểu

| Trường | Ý nghĩa thường gặp | Cần cẩn trọng |
|---|---|---|
| `active` | Boolean trạng thái token theo AS/caller policy. | Không chấp nhận string `"true"` hoặc response malformed. |
| `iss` | Issuer nếu AS cung cấp. | AS trust có thể đến từ endpoint đã cấu hình; không tự tin input chưa xác minh. |
| `client_id` | OAuth Client liên quan. | Không phải user ID; không chứng minh bearer presenter. |
| `sub` | Subject/principal theo token profile. | Có thể là service principal, không luôn là người. |
| `aud` | Intended audience/resource. | Phải so với expected audience của RS. |
| `scope` | Granted scopes. | So exact tokens, không substring match. |
| `exp` | Expiration, thường Unix epoch seconds trong protocol JSON. | Library có thể chuyển kiểu trong principal; không kéo dài validity bằng cache. |
| `token_type` | Loại token theo response/profile. | Không chấp nhận refresh/ID token làm access token. |

Không phải mọi metadata trên đều bắt buộc xuất hiện trong mọi introspection response theo RFC 7662. Đối với **những trường bắt buộc để RS quyết định an toàn**, contract AS–RS phải bảo đảm có thông tin hoặc cơ chế ràng buộc tương đương, nếu không phải từ chối.

## 11. Ba kết quả introspection cần phân biệt

```text
A. HTTP 200: {"active":true, ...}
B. HTTP 200: {"active":false}
C. HTTP 401/403/5xx/timeout/TLS error/malformed response
```

| Kết quả | Diễn giải | Hành động đúng |
|---|---|---|
| **A** | Token được AS chấp nhận cho introspection caller; còn cần validate metadata. | Kiểm issuer/trust, audience, scope, expiry, sender binding và business rights. |
| **B** | Token không được AS xác nhận active. | Reject, không đoán nguyên nhân cụ thể. |
| **C** | Không có kết quả xác minh đáng tin. | **Fail closed** nếu không có cache verified còn hạn; phân loại dependency/config error. |

- AS HTTP 401 có thể là **RS introspection client credential sai**, không phải kết luận bearer token bị revoke.
- Timeout/HTTP 5xx là **không thể xác minh**, không được coi token active.
- Spring default HTTP status đối với dependency error phụ thuộc implementation/exception handler; không nên khẳng định mọi trường hợp đều trả `503` nếu chưa cấu hình/test.
- Error response cho Client không tiết lộ token, secret, full introspection endpoint hay lý do chứa PII.

## 12. Audience và issuer validation: đừng nghĩ YAML built-in đã làm đủ

Giả sử Tasks API nhận token từ AS hợp lệ nhưng:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42"
}
```

Token này có thể active **cho Billing API**, không dành cho Tasks. Nếu Tasks chỉ dựa vào `active=true` và scope mà bỏ audience, sẽ có rủi ro **token substitution/cross-resource access**.

### 12.1. Expected audience có thể khai báo ở YAML custom

```yaml
app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.example.com"
      expected-issuer: "https://auth.example.com"
```

**Cảnh báo:** Đây **không phải built-in Spring Boot OAuth2 opaque properties**. Chúng **chỉ thành security policy nếu Java code bind và enforce**.

### 12.2. Exact audience check

```text
Expected: https://tasks-api.example.com

Actual:   https://tasks-api.example.com
  => có thể hợp lệ, khi các điều kiện khác đạt

Actual:   https://tasks-api.example.com.attacker.test
  => từ chối

Actual:   https://billing-api.example.com
  => từ chối

Actual:   [https://tasks-api.example.com, https://reports-api.example.com]
  => phụ thuộc policy về multi-audience, vẫn phải có exact match
```

Không dùng `String.startsWith`/`contains` để xác minh resource identifier.

### 12.3. Issuer có cần luôn có trong response?

`iss` là metadata có thể được AS cung cấp theo RFC 7662. Với mô hình một AS được RS trust tĩnh thông qua HTTPS introspection endpoint và authenticated RS credential, **issuer trust context có thể được xác định từ cấu hình** theo contract ngay cả khi AS không trả `iss`. Nếu RS yêu cầu `iss`, hãy đặt thành yêu cầu contract và reject khi thiếu/sai. Không lấy `iss` do caller tự khai làm bằng chứng.

## 13. Bind custom YAML bằng `@ConfigurationProperties`

Giả sử muốn kiểm audience và kiểm soát timeout có thể cấu hình:

```yaml
app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.example.com"
      connect-timeout: 2s
      read-timeout: 3s
      positive-cache-ttl: 5s
```

Java record với Spring Boot 3.x:

```java
package example.tasks.config;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.security.opaque-token")
public record OpaqueTokenPolicyProperties(
    String expectedAudience,
    Duration connectTimeout,
    Duration readTimeout,
    Duration positiveCacheTtl
) {}
```

Đăng ký trong configuration:

```java
package example.tasks.config;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(OpaqueTokenPolicyProperties.class)
public class TokenPolicyConfiguration {
}
```

**Nhưng đây mới là binding.** Cần dùng record này trong Bean xây `OpaqueTokenIntrospector`, cache policy và validation. Nếu không có code sử dụng `positiveCacheTtl`, cache không tự được bật.

### 13.1. Validate tại startup

Với property ảnh hưởng security, cần xác minh:

- `expectedAudience` không rỗng và đúng resource ID định nghĩa.
- Timeout có giá trị dương, nằm trong budget của API.
- URI introspection là HTTPS, host thuộc danh sách trusted.
- `client-id` và secret được cấp đúng môi trường.
- TTL cache không vượt policy revocation staleness hay token remaining life.
- Resource/issuer policy được khai báo đầy đủ trước khi mở traffic.

Có thể dùng Jakarta Bean Validation cho `@ConfigurationProperties` (cần dependency validation phù hợp) hoặc validation code fail-fast. Không để giá trị default như `expected-audience: "*"` để tránh startup error.

## 14. Custom introspector: nối YAML timeout và audience vào mã Java

### 14.1. Vì sao cần Java code?

Spring Boot cho phép khai URI và RS credential bằng built-in properties, nhưng các tham số **HTTP connect/read timeout**, **resource audience validation** hoặc **custom cache** thường cần cấu hình thêm trên introspection client/decorator. YAML custom **không tự tác động** lên request network.

### 14.2. Ví dụ Servlet, Spring Boot 3.x / Spring Security 6.x

Một mô hình minh họa, dùng `RestTemplateBuilder` của Spring Boot để cấu hình kết nối:

```java
package example.tasks.security;

import example.tasks.config.OpaqueTokenPolicyProperties;
import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        RestTemplateBuilder builder,
        OpaqueTokenPolicyProperties policy,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret
    ) {
        var restOperations = builder
            .basicAuthentication(clientId, clientSecret)
            .setConnectTimeout(policy.connectTimeout())
            .setReadTimeout(policy.readTimeout())
            .build();

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                introspectionUri,
                restOperations
            );

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            Object aud = principal.getAttribute("aud");
            if (!audienceIncludes(
                aud,
                policy.expectedAudience()
            )) {
                throw new OAuth2AuthenticationException(
                    new OAuth2Error(
                        "invalid_token",
                        "Token is not intended for this resource",
                        null
                    )
                );
            }

            return principal;
        };
    }

    private static boolean audienceIncludes(
        Object aud, String expected
    ) {
        if (expected == null || expected.isBlank()) {
            return false;
        }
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

**Giới hạn phiên bản:** `NimbusOpaqueTokenIntrospector` và `RestTemplateBuilder` có các API/constructor có thể thay đổi hoặc deprecated trong những phiên bản mới hơn. Ví dụ thể hiện một lựa chọn thường dùng trong Spring Security 6.x; khi nâng cấp, dùng introspector/client API được tài liệu phiên bản hiện hành khuyến nghị, giữ nguyên các bất biến bảo mật. Đoạn code chưa thiết lập full issuer/type/exp/tenant validation, sender binding, caching, retry/circuit breaker và production-grade error mapping.

### 14.3. Điểm dễ sai khi custom Bean

Khi tự cung cấp `OpaqueTokenIntrospector` bean:

- Bạn có thể **thay thế default introspector** do auto-configuration tạo.
- Hãy bảo đảm custom client **thực sự dùng credential từ YAML** và kết nối đúng AS.
- Không tạo `RestTemplate` thiếu Basic/mTLS/Client authentication rồi nghĩ AS đã nhận được identity.
- Test `active=false` và error responses; không tự map lỗi HTTP 5xx thành authenticated principal.
- Không ghi raw `token` trong exception/log.
- Nếu cấu hình policy yêu cầu `iss` hoặc `token_type`, thêm validation có chủ đích thay vì mặc nhiên tin.

### 14.4. Vì sao kiểm audience sau `delegate.introspect`?

Vì `aud` phải đến từ **nguồn có thẩm quyền đã xác minh**, không phải string do Client khai. Dùng dữ liệu đã được AS xác thực để đưa ra policy cho chính RS.

### 14.5. `positiveCacheTtl` chưa được sử dụng

Trên ví dụ, `positiveCacheTtl` chỉ được bind, **chưa có cache implementation**. Đó là điều có chủ đích: minh họa sự khác nhau giữa cấu hình và mã thực thi. Đừng tuyên bố hệ thống đã có positive-cache TTL 5s nếu không thực sự xây cache, tích hợp, đo revocation SLO và kiểm key isolation.

## 15. Thứ tự nguồn cấu hình Spring Boot và ý nghĩa bảo mật

Ứng dụng Spring Boot có thể nhận property từ nhiều nguồn:

- Defaults và `application.yml` được đóng gói.
- File YAML external bên cạnh deployment.
- `application-{profile}.yml`.
- Biến môi trường.
- Java system properties.
- Command-line arguments.
- ConfigData imports, config server/secret integration nếu đã cấu hình.
- Test properties khi chạy kiểm thử.

**Precedence không thể được suy chỉ từ "file nào khai trước".** Spring Boot có thứ tự `PropertySource` và ConfigData cụ thể theo phiên bản. Trong nhiều trường hợp, environment variables/command-line sẽ **override** giá trị trong `application.yml`. Hãy kiểm effective config ở môi trường thực bằng công cụ an toàn.

### 15.1. Override có thể làm đổi AS

Ví dụ packaged YAML:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth-prod.example.com/oauth2/introspect
```

Nhưng environment lại đặt:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI=https://auth-staging.example.com/oauth2/introspect
```

Khi override có hiệu lực, production RS có thể gửi raw token tới **staging AS**. Đây là security incident tiềm năng dù cả hai hosts đều thuộc tổ chức.

### 15.2. Chặn override sai môi trường

- Allowlist issuer/AS hostname theo deployment environment.
- Startup validation HTTPS và expected identity.
- Infrastructure-as-code/review cho biến môi trường quan trọng.
- Tách secrets và config giữa production/staging.
- Không log secret khi in effective config; log chỉ fingerprint/config version và URL không nhạy cảm theo policy.
- Có negative test cho wrong-environment introspection URI.

## 16. Relaxed binding và biến môi trường

Spring Boot hỗ trợ cơ chế relaxed binding để ánh xạ property kiểu kebab-case sang biến môi trường chữ hoa có underscore.

Một số ví dụ:

| YAML/Property key | Environment variable |
|---|---|
| `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI` |
| `spring.security.oauth2.resourceserver.opaquetoken.client-id` | `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID` |
| `spring.security.oauth2.resourceserver.opaquetoken.client-secret` | `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET` |
| `server.port` | `SERVER_PORT` |
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` |

Không nhất thiết phải dùng các tên environment variables dài này; có thể dùng placeholder ngắn như `OAUTH2_INTROSPECTION_URI` đã thấy ở ví dụ đầu. **Tuy nhiên phải hiểu sự khác biệt:** một biến có cùng tên property chính thức có thể **override trực tiếp**; placeholder biến là nguồn thay thế tại vị trí khai báo.

### 16.1. Placeholder có thể có default

```yaml
server:
  port: ${SERVER_PORT:8080}
```

Default port `8080` thường hợp lý cho môi trường development. Ngược lại, không nên đặt default không an toàn cho **client-secret, trusted issuer, audience hoặc introspection URI** của production.

### 16.2. Cẩn thận khi đặt cả placeholder và direct override

Nếu ứng dụng có:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
```

mà environment còn đặt `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI`, giá trị effective có thể đến từ direct property override, không phải giá trị `OAUTH2_INTROSPECTION_URI` bạn tưởng. Hãy giảm số nguồn cấu hình một security property và có validation rõ.

## 17. Profiles: development, staging và production

Spring Boot cho phép tách cấu hình theo môi trường, ví dụ:

```text
src/main/resources/
  application.yml
  application-dev.yml
  application-prod.yml
```

Đây là **sơ đồ ví dụ**, không yêu cầu worker tạo thêm files. Trong ứng dụng thật, có thể đặt properties chung trong `application.yml` và overrides không bí mật trong profile-specific files.

### 17.1. `application.yml` — phần dùng chung

```yaml
spring:
  application:
    name: tasks-api
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}

server:
  port: ${SERVER_PORT:8080}
```

### 17.2. `application-dev.yml` — tùy chỉnh non-secret cho dev

```yaml
logging:
  level:
    org.springframework.security: INFO

app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.dev.example.com"
      connect-timeout: 1s
      read-timeout: 2s
```

Dev vẫn dùng **dev AS + dev credentials**; không mượn production secret để giải quyết nhanh. Không bật HTTP localhost introspection cho production.

### 17.3. `application-prod.yml` — production policy

```yaml
app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.example.com"
      connect-timeout: 2s
      read-timeout: 3s
      positive-cache-ttl: 5s

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: never
```

**Lưu ý:** timeout/cache/expected audience dưới `app.security.opaque-token` chỉ có hiệu lực khi code dùng chúng. `management.*` cần Actuator dependency. YAML không thể tự cài đặt một hệ thống cache/revocation.

### 17.4. Chọn profile bên ngoài

```text
SPRING_PROFILES_ACTIVE=prod
```

Không đặt `spring.profiles.active` trong profile-activated document theo cách không được Boot hỗ trợ. Quản lý profile qua deployment configuration/CLI/environment có kiểm soát.

### 17.5. Không dùng profile làm authorization boundary duy nhất

`prod` không phải một cơ chế security authentication. Nếu kẻ tấn công/nhà vận hành có quyền thay environment variables, profile có thể bị đổi. Production phải có IAM, deployment approval, network/TLS trust và validation độc lập.

## 18. Multi-document YAML và `spring.config.activate.on-profile`

Ngoài file riêng, có thể dùng nhiều documents trong cùng `application.yml`, ngăn bằng `---`:

```yaml
spring:
  application:
    name: tasks-api

---
spring:
  config:
    activate:
      on-profile: dev

app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.dev.example.com"

---
spring:
  config:
    activate:
      on-profile: prod

app:
  security:
    opaque-token:
      expected-audience: "https://tasks-api.example.com"
```

**Cần phân biệt**:

- `---` là dấu phân cách YAML documents.
- `spring.config.activate.on-profile` quyết định điều kiện kích hoạt document.
- `spring.profiles.active` thường được cung cấp qua deployment environment hoặc nơi hợp lệ, không đặt trong một document đã được profile activate.
- Một file nhiều documents phải được kiểm test binding để tránh nhầm giá trị do order/override.

Không dùng multi-document để nhúng production secrets.

## 19. ConfigData import và external configuration

Spring Boot hỗ trợ cơ chế `spring.config.import` để nhập cấu hình từ external sources, tùy version/tích hợp.

### 19.1. Import file cấu hình ngoài

Ví dụ minh họa:

```yaml
spring:
  config:
    import: "file:/etc/tasks-api/config/application-secure.yml"
```

Đường dẫn phải nằm trong deployment/trust boundary được quản lý. Nếu file bắt buộc mà không tồn tại, nên **fail startup**, không âm thầm bỏ qua cấu hình bảo mật.

### 19.2. `optional:` không nên dùng tùy tiện cho secret bắt buộc

```yaml
spring:
  config:
    import: "optional:file:/etc/tasks-api/config/application-secure.yml"
```

`optional:` có thể hữu ích trong local development, nhưng nếu file này chứa **introspection credentials hoặc trusted AS policy** của production, không tìm thấy file nên là lỗi cần phát hiện, không phải lý do dùng fallback không an toàn.

### 19.3. Tránh config drift

Một cấu hình có thể đến từ:

```text
application.yml
    + application-prod.yml
    + external ConfigData
    + environment overrides
    + Kubernetes Secret / configuration injection
```

Nếu không biết **nguồn cuối cùng của effective property**, rất khó điều tra AS mismatch, secret rotation failure hoặc audience lỗi. Ghi config version/deployment revision có kiểm soát (không ghi secret) và test source precedence.

## 20. Mount secret dạng file và `configtree:`

Trong một số deployment, secret manager/Kubernetes có thể cung cấp credential dưới dạng file mount thay vì environment variable. Spring Boot có `configtree:` để bind các filename vào properties.

Một ví dụ:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/tasks-api/"
```

Secret mount có thể chứa file tên:

```text
/run/secrets/tasks-api/
    spring.security.oauth2.resourceserver.opaquetoken.client-id
    spring.security.oauth2.resourceserver.opaquetoken.client-secret
```

Spring Boot có thể bind nội dung file theo tên property. Cần kiểm **khả năng đọc, ownership, filesystem permission, line endings/newlines, rotation** và ConfigData priority của platform.

### 20.1. Không đặt secret trong `application.yml` để “fallback”

Khi dùng configtree, tránh song song ghi literal production secret vào packaged YAML. Nếu secret mount hỏng, ứng dụng phải báo lỗi/quá trình triển khai phải từ chối traffic theo policy.

### 20.2. Vấn đề reload khi secret thay đổi

Không mặc định Spring Boot sẽ **đọc lại tất cả secret/configtree và tái tạo introspector tại runtime** khi file đổi. Với nhiều ứng dụng, restart/rollout hoặc cơ chế refresh riêng là cần thiết.

Nếu AS rotate introspection client secret, thiết kế cả:

- Cách AS chấp nhận credential mới và thu hồi credential cũ.
- Cách RS rollout/reload config mới có kiểm soát.
- Đo HTTP 401 của AS cho introspection caller.
- Không fail open trong giai đoạn chuyển đổi.

## 21. Kubernetes: tách ConfigMap và Secret

Một deployment có thể dùng:

- **ConfigMap** cho AS introspection URL, service name, expected audience và timeout non-secret.
- **Secret** hoặc external secret integration cho RS introspection credential.
- Network policy/service identity để chỉ RS được gọi AS theo policy.
- Admission/deployment validation không cho sai môi trường.

### 21.1. Environment injection minh họa

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tasks-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: tasks-api
  template:
    metadata:
      labels:
        app: tasks-api
    spec:
      containers:
        - name: tasks-api
          image: registry.example.com/tasks-api:release-tag
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "prod"
            - name: OAUTH2_INTROSPECTION_URI
              valueFrom:
                configMapKeyRef:
                  name: tasks-api-auth-config
                  key: introspection-uri
            - name: OAUTH2_INTROSPECTION_CLIENT_ID
              valueFrom:
                secretKeyRef:
                  name: tasks-api-rs-credential
                  key: client-id
            - name: OAUTH2_INTROSPECTION_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: tasks-api-rs-credential
                  key: client-secret
```

**Đây là đoạn Kubernetes minh họa**, không phải manifest production đầy đủ: thiếu resources, probes, serviceAccount, network policies, securityContext, image digest, scheduling và deployment controls. Không lưu manifest chứa secret values dưới dạng text.

### 21.2. Environment variable chứa secret vẫn là dữ liệu nhạy cảm

`valueFrom.secretKeyRef` tốt hơn hardcode literal, nhưng sau khi inject, secret có thể tồn tại trong process environment/memory và có thể bị đọc bởi actor đủ quyền. Bảo vệ pod exec, debugging dumps, crash reports, operator RBAC và quyền đọc K8s Secrets.

### 21.3. Không dùng plain ConfigMap cho secret

ConfigMap không phải kho secrets. Thông tin như `client-secret`, private key và mTLS key phải ở Secret/external store với encryption, RBAC, audit và lifecycle phù hợp.

### 21.4. Startup và rollout kiểm cấu hình

Khi rollout image mới:

1. Kiểm đúng environment/profile.
2. Verify AS endpoint TLS.
3. Check RS introspection caller được AS chấp nhận.
4. Chạy synthetic token validation smoke test.
5. Confirm wrong audience/scope bị từ chối.
6. Kiểm health/readiness phù hợp dependency strategy.
7. Không đưa pod mới vào nhận traffic nếu fail-closed security config chưa đúng.

Readiness strategy cần cân bằng phụ thuộc AS và availability: không nhất thiết cứ một timeout thoáng qua là kill toàn bộ RS; nhưng cũng không được nhận protected request khi token không thể được xác minh và không có cache hợp lệ.

## 22. Containers và biến môi trường

Một container có thể nhận biến môi trường tại runtime:

```text
OAUTH2_INTROSPECTION_URI=https://auth.example.com/oauth2/introspect
OAUTH2_INTROSPECTION_CLIENT_ID=tasks-rs
OAUTH2_INTROSPECTION_CLIENT_SECRET=<secret-injected-securely>
SPRING_PROFILES_ACTIVE=prod
```

Không đặt secret trong Dockerfile `ENV`, image layers hoặc `docker build --build-arg` dùng sai mục đích. Docker Compose `environment` cũng có thể bị commit/log; ưu tiên secret source phù hợp.

### 22.1. Môi trường không tin cậy

Không trộn dev/staging/prod OAuth Client identities và secrets. Một token opaque thường gắn AS/issuer cụ thể; **trỏ nhầm AS** không chỉ gây `401` mà còn có thể tiết lộ token nếu endpoint nằm ngoài trust domain được chấp thuận.

### 22.2. Egress controls

Nếu RS có thể gọi bất kỳ host Internet nào, lỗi cấu hình introspection URL có blast radius lớn hơn. Network policies/egress allowlist không thay HTTPS identity verification, nhưng là lớp bảo vệ bổ sung.

## 23. TLS, certificate và reverse proxy

### 23.1. HTTPS ở đâu?

- OAuth Client → RS dùng HTTPS.
- RS → AS introspection dùng HTTPS với certificate validation.
- Nếu TLS terminate tại gateway/ingress, phần upstream tới RS cần được bảo vệ theo threat model.
- Secret manager/config source được truy cập qua kênh xác thực và phân quyền.

### 23.2. Tránh cấu hình kiểu "trust all"

Không tắt hostname/certificate verification chỉ vì môi trường QA/prod gặp lỗi truststore. Sửa certificate chain, CA bundle, host name, mTLS setup hoặc trust configuration đúng.

### 23.3. Khi AS yêu cầu mTLS cho introspection caller

Built-in `client-id`/`client-secret` properties phù hợp với phương thức client authentication được introspector hỗ trợ và cấu hình tương ứng; nếu AS yêu cầu **mTLS, private-key JWT hoặc phương thức riêng**, có thể cần custom `RestOperations`/HTTP client hoặc integration khác.

**Không cho rằng điền ba properties built-in là tự đáp ứng mọi OAuth client-authentication method**. Kiểm AS profile, certificate/private key lifecycle và test handshake/authorization thực.

### 23.4. Forwarded headers

Nếu RS đặt sau reverse proxy, các headers `X-Forwarded-*`/`Forwarded` phải được trust có kiểm soát. Config như `server.forward-headers-strategy` cần được xem cùng proxy sanitization; không tin Client tự đặt verified identity hoặc certificate headers.

## 24. Scope, authorization và YAML chỉ là một phần chính sách

Giả sử token:

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42"
}
```

RS có thể cấu hình `hasAuthority("SCOPE_tasks:read")` cho GET. Nhưng nếu user 42 gọi `GET /api/tasks/task-owned-by-user-77`, business layer vẫn phải check ownership/tenant.

### 24.1. Không tự map scope thành role admin

`scope=tasks:read` không đồng nghĩa `ROLE_ADMIN`; `client_id` không đồng nghĩa user identity. Nếu cần custom claim-to-authority converter, phải dùng introspection metadata **đã được AS xác minh** và allowlist policy.

### 24.2. Policy trong YAML có thể dùng, nhưng phải được enforce

Ví dụ:

```yaml
app:
  security:
    routes:
      tasks-read:
        required-scope: "tasks:read"
      tasks-delete:
        required-scope: "tasks:delete"
```

Đây là **policy tùy chỉnh**, không phải cấu hình authorization mặc định của Spring Security. Nếu ứng dụng không bind và kết nối policy này với `AuthorizationManager` hoặc `SecurityFilterChain`, nó **không bảo vệ request**.

### 24.3. Rủi ro permitAll do cấu hình điều kiện

Đừng có một flag YAML production kiểu `security.enabled: false` cho phép bỏ mọi auth chỉ bằng environment override. Nếu có feature flags để phục vụ test, phải ngăn active trên production bằng build/startup checks và access controls.

## 25. CSRF và CORS: YAML nào làm gì?

### 25.1. CSRF

CSRF protection trong Spring Security chủ yếu cần được quyết định ở `HttpSecurity`, phụ thuộc loại credential và browser behavior. Đối với **stateless Bearer-only API**, có thể disable trong **API chain**. Với **cookie-based BFF**, thường cần bảo vệ CSRF.

Một key custom như:

```yaml
app:
  security:
    csrf-enabled: false
```

**không tự tắt/bật Spring Security CSRF** trừ khi code dùng property để build chain. Và không nên tạo flag tùy ý cho phép production bỏ CSRF toàn bộ app.

### 25.2. CORS

CORS cần kiểm allowed origins/methods/headers và credentials policy. Cấu hình CORS có thể nằm trong Java `CorsConfigurationSource`, MVC config hoặc properties custom được ứng dụng bind.

Ví dụ custom app config:

```yaml
app:
  cors:
    allowed-origins:
      - "https://app.example.com"
    allowed-methods:
      - "GET"
      - "POST"
      - "DELETE"
```

**Không phải một built-in Spring Security CORS policy chỉ vì nó nằm trong YAML**. Cần cấu hình `http.cors(...)`/`CorsConfigurationSource` hoặc tích hợp tương ứng và test preflight.

### 25.3. CORS không xác thực token

CORS hạn chế browser script đọc cross-origin responses; không ngăn người có Bearer token gửi request từ cURL/backend. Không chuyển token sang URL query để né CORS preflight.

## 26. HTTP timeouts và connection budget

Introspection có thể là dependency trên critical path của mọi request khi không cache. Nếu AS mất vài giây mới trả lời, RS cũng bị ảnh hưởng.

### 26.1. Timeout cần định nghĩa rõ

| Timeout/budget | Tác dụng |
|---|---|
| Connect timeout | Không treo vô hạn khi không kết nối được tới AS. |
| Read/response timeout | Giới hạn thời gian chờ AS trả response. |
| Connection pool limits | Không để mọi request cùng mở kết nối vô hạn. |
| Total request budget | RS cần đủ thời gian cho introspection + business logic. |
| Retry policy | Không tạo retry storm; không retry vô hạn khi AS outage. |
| Circuit breaker/bulkhead | Giảm cascading failure, vẫn fail closed. |

### 26.2. Giá trị minh họa

```yaml
app:
  security:
    opaque-token:
      connect-timeout: 2s
      read-timeout: 3s
```

Đây là **ví dụ** không phải SLO chuẩn. Những giá trị nên dựa vào latency/thời gian chịu lỗi của hệ thống và **phải được custom HTTP client sử dụng** như ở phần `RestTemplateBuilder`.

### 26.3. Timeout khác invalid token

```text
AS trả {"active":false}       => token không được xác nhận active
AS timeout                   => chưa xác minh được token
AS HTTP 401 cho RS credential => sai caller auth/config
```

Không gom tất cả thành "token revoked" trong logs/dashboard hoặc lặng lẽ cho API chạy.

## 27. Caching introspection: YAML không tự bật cache mặc định

Một team có thể muốn giảm số lần gọi introspection:

```yaml
app:
  security:
    opaque-token:
      positive-cache-ttl: 5s
      negative-cache-ttl: 1s
      max-cache-entries: 50000
```

**Đây là custom configuration**. Nếu chưa có một verified cache implementation/decorator tích hợp đúng `OpaqueTokenIntrospector`, các properties này chỉ là văn bản.

### 27.1. Cache key

Không dùng raw bearer token làm Redis key hoặc log label. Ví dụ:

```text
cache_key = HMAC_SHA256(
    cacheSecret,
    trustedIssuer + "|" +
    authenticatedRecipient + "|" +
    tokenType + "|" +
    rawToken
)
```

Key phải partition theo trust domain phù hợp; HMAC secret được bảo vệ. Không cache introspection response của Billing rồi dùng lại cho Tasks khi metadata projection/authorization khác nhau.

### 27.2. TTL và expiration

```text
positive_TTL <= min(
    configured_TTL,
    remaining_token_lifetime,
    revocation_staleness_budget
)
```

Đây là **nguyên tắc thiết kế**, không phải công thức RFC bắt buộc. Không cho `active=true` cũ kéo dài token vượt `exp` hoặc vượt cam kết thu hồi.

### 27.3. Negative cache

Có thể giảm DoS bằng negative cache, nhưng attacker gửi hàng triệu random tokens có thể làm tăng cardinality. Giới hạn admission, size và TTL; không lưu raw token rác vô thời hạn.

### 27.4. Cache invalidation race

```text
T0: RS đọc active=true từ cache miss, chuẩn bị ghi.
T1: AS revoke và phát invalidation.
T2: RS xóa cache key.
T3: T0 ghi active=true cũ trở lại.
```

Chỉ `DEL` key không đủ; cần version/tombstone/CAS hoặc kiến trúc đảm bảo bounded staleness. YAML TTL không giải quyết race này một mình.

### 27.5. Không cache object-level authorization vô hạn

Scope và audience có thể được cache ngắn theo token, nhưng quyền user với một task cụ thể có thể thay đổi độc lập. Business policy cần dữ liệu/TTL/version riêng.

## 28. Revocation SLO và cấu hình an toàn

AS có thể chuyển token T từ `active=true` sang `active=false` khi bị revoke. Nhưng nếu RS giữ positive cache, T có thể còn được chấp nhận đến khi cache hết hạn/invalidation cập nhật.

### 28.1. Timeline minh họa

```text
10:00:00 RS introspect T => active=true, cache valid until 10:00:10.
10:00:04 AS commit revoke T.
10:00:06 RS vẫn có thể dùng cached result nếu cache policy cho phép.
10:00:10 RS cache hết hạn, hỏi lại AS => active=false.
```

**SLO giả định:** "RS chặn token bị revoke trong tối đa 5 giây". Đây là ví dụ sản phẩm, không phải RFC default. Với cache TTL 10 giây, hệ thống có thể vi phạm SLO đã hứa.

### 28.2. Cần kiểm tổng hợp

- AS authoritative commit timestamp.
- AS cache/replica consistency.
- RS positive-cache valid until.
- Event invalidation delay nếu có.
- Token expiration.
- Multi-region/routing và thời điểm RS authorization decision.

### 28.3. Refresh token không phải access token

Khi refresh token family bị revoke, AS phải ngừng cấp successor theo policy. Đối với access tokens đã phát từ grant, việc revoke cascade/invalidate ở RS phụ thuộc chính sách và implementation. Không tự tuyên bố `status: revoked` trong YAML là một chức năng chuẩn.

## 29. Multi-issuer và multi-tenant: YAML cấu hình trust, không nhận trust từ request

Một RS có thể có nhiều Authorization Servers theo tenant hoặc đối tác. Rủi ro lớn: lấy `issuer`/`introspection_uri` từ request chưa xác thực rồi gửi raw token đến một host do Client điều khiển.

### 29.1. Cấu hình trust registry minh họa

```yaml
app:
  security:
    trusted-issuers:
      auth-main:
        issuer: "https://auth.example.com"
        introspection-uri: "https://auth.example.com/oauth2/introspect"
        expected-audience: "https://tasks-api.example.com"
      auth-partner:
        issuer: "https://auth.partner.example"
        introspection-uri: "https://auth.partner.example/oauth2/introspect"
        expected-audience: "https://tasks-api.example.com"
```

Đây là **schema custom**. Nó không tự khiến Spring Boot khởi tạo nhiều introspectors hay xác minh issuer routing; cần code bind, validate, chọn AS theo **trusted context** và cache partition.

### 29.2. Không làm

```text
POST /api/tasks
X-Introspection-URI: https://attacker.test/introspect
Authorization: Bearer T

Resource Server:
  POST T tới URL từ X-Introspection-URI
```

Đây là đường **credential exfiltration/SSRF**.

### 29.3. Trust context đúng

- Dùng route/tenant mapping đã kiểm chứng từ domain/service policy.
- Cấu hình trusted issuer registry ở deployment được kiểm soát.
- Mỗi AS có introspection credential riêng.
- Không cho Client input override AS endpoint.
- Kiểm response issuer/audience theo contract và caller policy.
- Tách cache/log/tenant metadata.
- Test token của issuer A không tự hợp lệ ở resource chỉ trust issuer B.

### 29.4. Có cần một `SecurityFilterChain` cho mỗi issuer?

Không bắt buộc. Có thể dùng từng chain nếu routes/hosts tách biệt hoặc một custom authentication manager/introspector có routing đáng tin. Lựa chọn tùy kiến trúc, nhưng không để một Bearer token không tự định danh issuer an toàn khiến RS **thử gửi tới mọi AS** không có chính sách: việc đó vừa có thể rò token vừa tạo oracle/lưu lượng ngoài kiểm soát.

## 30. Spring Boot Actuator và nguy cơ lộ effective configuration

Actuator hữu ích để quan sát service, nhưng endpoint configuration/environment có thể chứa **địa chỉ hạ tầng, Client ID, cấu hình issuer/audience hoặc secret** theo quyền/sanitization.

### 30.1. Config exposure hẹp

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: never
```

Chỉ là cấu hình gợi ý, không thay quyền truy cập network/admin. Nếu muốn metrics/Prometheus, cấu hình endpoint và authorization riêng, không mở mọi `/actuator/**` công khai.

### 30.2. Không dựa duy nhất vào secret sanitization

Một số môi trường có cơ chế che giá trị secret trên `env`/`configprops`, nhưng không vì thế nên cho mọi user xem endpoints đó. Có thể lộ key names, values không bị nhận diện là secret, endpoint host/Client metadata hoặc topology.

### 30.3. Health endpoint và AS outage

Health checks có thể:

- Kiểm RS process còn sống/liveness.
- Đánh giá readiness khi không thể phục vụ protected traffic.
- Quan sát riêng trạng thái introspection dependency.

Không hứa rằng **health 200** đồng nghĩa mọi Bearer token có thể được introspect hoặc AS đã online. Tùy risk/availability, có thể giữ pod alive nhưng protected API fail closed trong AS outage.

## 31. Logging configuration và bảo vệ token/secret

### 31.1. Logging level không đồng nghĩa log redaction

```yaml
logging:
  level:
    org.springframework.security: INFO
    org.springframework.web: INFO
```

Giảm DEBUG có thể hạn chế dữ liệu, nhưng **không loại trừ** một proxy/application interceptor khác vẫn log raw Authorization header. Redaction/allowlist fields phải được áp dụng ở từng hop.

### 31.2. Những dữ liệu không nên log

- Raw `Authorization: Bearer T`.
- Raw `client-secret`/Basic credentials của introspection caller.
- Toàn bộ token response hoặc refresh token.
- Full introspection response có `sub`/PII không cần thiết.
- URL path/query có token/authorization code.
- TLS private keys, DPoP proofs nhạy cảm.
- Effective configuration object chưa được sanitize.

### 31.3. Audit có thể lưu tối thiểu

```json
{
  "request_id": "req-demo-21",
  "resource_server": "tasks-api",
  "route_template": "/api/tasks/{id}",
  "auth_decision": "DENY_WRONG_AUDIENCE",
  "introspection_outcome": "SUCCESS_ACTIVE",
  "configured_issuer": "auth-main",
  "cache_source": "MISS"
}
```

Nếu cần nối các sự kiện theo token, dùng protected HMAC fingerprint với retention/access control, không giữ raw token hoặc đẩy fingerprint có cardinality cao vào metric labels công khai.

## 32. Test YAML: từ binding đến introspection thực tế

Có ba cấp kiểm thử khác nhau:

1. **Configuration-binding test:** Spring đọc đúng URI/Client credential/custom expected audience/timeout không?
2. **Authorization unit/MockMvc test:** HTTP method/path/scope được chặn đúng không?
3. **Integration test với AS giả lập:** RS thực sự gửi introspection đúng endpoint/credential và xử lý response/trust/timeout đúng không?

Không kết luận "đã tích hợp OAuth introspection" chỉ vì `@WithMockUser` hoặc `opaqueToken()` trong `spring-security-test` cho HTTP 200. Các test helpers có thể tạo authenticated principal giả và **bỏ qua network call**.

### 32.1. Test property binding

```text
Given:
  OAUTH2_INTROSPECTION_URI=https://auth-test.example/oauth2/introspect
  OAUTH2_INTROSPECTION_CLIENT_ID=tasks-rs-test
  OAUTH2_INTROSPECTION_CLIENT_SECRET=<synthetic-test-secret>
  app.security.opaque-token.expected-audience=https://tasks-api.test.example

When:
  Boot application context được khởi động với test profile

Then:
  Spring bind đúng giá trị
  Custom policy expectedAudience đúng
  Introspector dùng đúng URI và credential
  Không in secret trong startup logs
```

### 32.2. Integration test với local mock AS

Một HTTP mock server hoặc WireMock/MockWebServer có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-test"
}
```

Gửi tới RS:

```http
GET /api/tasks/me HTTP/1.1
Authorization: Bearer synthetic-test-token
```

Kiểm server giả lập **nhận POST introspection với đúng Client authentication** và API chấp nhận request khi mọi policy đạt. Mẫu token là synthetic test data, không phải access token production.

### 32.3. Các lỗi AS cần mô phỏng

```text
A: HTTP 200, active=true, aud đúng, scope đúng
B: HTTP 200, active=false
C: HTTP 200, active=true, aud sai
D: HTTP 200, active=true, scope thiếu
E: HTTP 401, introspection caller credential sai
F: HTTP 500
G: timeout
H: malformed JSON hoặc "active": "true"
I: response thiếu metadata bắt buộc
```

Expected: A có thể pass, B reject, C reject, D bị 403 theo HTTP policy, E–I fail closed/không permit; mã HTTP dependency error tùy custom mapping.

### 32.4. Test precedence

Chạy application context với cả `application.yml`, `application-prod.yml` và environment override có kiểm soát. Assert **effective introspection URI/audience/Client ID** đúng production expectations. Không log raw secret trong assertion error.

## 33. Kiểm thử bằng MockMvc: điều gì được và không được chứng minh?

Ví dụ:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void getTasksWithReadScopeIsAllowed() throws Exception {
    mvc.perform(get("/api/tasks/me")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_tasks:read")
            )))
        .andExpect(status().isOk());
}
```

Đoạn code **minh họa một test method**, cần đặt trong test class có `MockMvc`, import `@Test` và dependency `spring-security-test`. Nó kiểm request authorization rules bằng **simulated OAuth2 authentication**, không tự test AS introspection, YAML URI, TLS hoặc Client secret.

Để xác minh cấu hình theo YAML thực sự hoạt động, bổ sung integration test gửi **raw synthetic Bearer header** tới RS, dùng mock AS với endpoint/config đúng.

## 34. Ma trận kiểm thử cấu hình YAML cho opaque Resource Server

| # | Tình huống | Kỳ vọng |
|---|---|---|
| 1 | YAML đúng `opaquetoken.introspection-uri`. | Boot bind đúng trusted endpoint. |
| 2 | YAML sai indentation làm URI ngoài `opaquetoken`. | Startup/config test phát hiện, không âm thầm chấp nhận insecure. |
| 3 | YAML viết nhầm property segment `opaque-token`. | Binding test fail hoặc báo cấu hình không mong đợi. |
| 4 | Thiếu `client-secret` bắt buộc. | Fail fast/config validation; không fallback anonymous introspection. |
| 5 | Secret literal trong tracked `application.yml`. | Secret-scanning/review fail. |
| 6 | Environment override URI từ prod sang staging. | Startup trust allowlist/check phát hiện sai. |
| 7 | `OAUTH2_INTROSPECTION_URI` thiếu. | Không startup success với trusted URI rỗng/sai. |
| 8 | Profile prod được kích hoạt. | Audience/issuer policy production effective đúng. |
| 9 | Profile dev vô tình active trên prod. | Deployment assertion fail. |
| 10 | Multi-document YAML bị nhầm profile. | Configuration binding tests bắt được. |
| 11 | Duplicate key cho `spring.security`. | YAML linter/config review phát hiện. |
| 12 | `spring.config.import` file bắt buộc thiếu. | Startup không bỏ qua secret/config bắt buộc. |
| 13 | `configtree:` mount secret đúng tên. | Bind đúng Client credential. |
| 14 | Secret mount có lỗi permission. | Không chấp nhận fallback insecure. |
| 15 | Secret rotation khi pod đang chạy. | Có rollout/reload rõ, không giả định live reload. |
| 16 | Kubernetes Secret không tồn tại. | Deployment/startup fail theo policy. |
| 17 | Secret xuất hiện trong container logs. | Security test/redaction fail. |
| 18 | Introspection URI là HTTP ở production. | Startup trust/TLS policy reject. |
| 19 | AS certificate không hợp lệ. | TLS failure, RS không bypass validation. |
| 20 | AS trả active=true, đúng aud/scope. | Request có thể được phép nếu object policy đạt. |
| 21 | AS trả active=false. | RS reject. |
| 22 | AS trả HTTP 401 do RS credential sai. | Dependency caller auth failure, fail closed. |
| 23 | AS timeout. | Không permit khi không có verified cache còn hạn. |
| 24 | AS HTTP 5xx. | Không permit, không coi token inactive đã xác minh. |
| 25 | AS trả malformed JSON. | Reject/fail closed. |
| 26 | `active="true"` dưới dạng string. | Không accept malformed active field. |
| 27 | Token active nhưng `aud` Billing. | Tasks reject bằng explicit audience policy. |
| 28 | Audience URL có prefix giả attacker. | Exact matching reject. |
| 29 | Token thiếu `aud` theo policy bắt buộc. | Reject, trừ khi có trusted equivalent binding được định nghĩa rõ. |
| 30 | Token active, scope thiếu. | HTTP authorization deny. |
| 31 | Scope `tasks:read-all`, yêu cầu `tasks:read`. | Không match substring. |
| 32 | Token expired nhưng cache active còn entry. | Reject do expiry. |
| 33 | Token bị AS revoke. | RS deny trong revocation SLO. |
| 34 | Cache TTL custom được khai nhưng không code sử dụng. | Test/architecture review phát hiện cache chưa hoạt động. |
| 35 | Cache key dùng raw token. | Không cho production; dùng protected digest/namespace. |
| 36 | Cache response của Tasks bị dùng cho Billing. | Isolation theo RS/issuer/audience hoạt động. |
| 37 | Negative cache bị flood random tokens. | Bounded cache/cardinality/rate limiting. |
| 38 | Stale active=true ghi đè invalidate sau revoke. | Version/tombstone/consistency ngăn. |
| 39 | Multi-AS trust map nhận URL do Client tự gửi. | SSRF/token exfiltration bị ngăn. |
| 40 | Token issuer A được gửi vào RS chỉ trust issuer B. | Reject theo issuer/trust contract. |
| 41 | Client Credentials principal bị coi như user. | Domain authorization không cho qua. |
| 42 | Token đúng scope nhưng user sai tenant/object. | Business authorization deny. |
| 43 | Custom SecurityFilterChain quên `opaqueToken()`. | Integration test phát hiện Bearer auth không chạy. |
| 44 | Multiple chains không có fallback. | Security test phát hiện routes bị bỏ qua. |
| 45 | Broad `permitAll` trước protected routes. | Negative tests fail, fix order. |
| 46 | Browser CORS preflight hợp lệ. | Preflight đúng, không mở mọi protected API. |
| 47 | Cookie-based BFF bị copy `csrf.disable()`. | Security review/test chặn thiếu CSRF protection. |
| 48 | Actuator `env/configprops` công khai. | Deployment security test fail. |
| 49 | Actuator health cho phép GET không token. | Đúng policy nhưng không lộ details. |
| 50 | Proxy log raw `Authorization` hoặc query token. | Log redaction test phát hiện và chặn. |
| 51 | Boot log effective YAML chứa client-secret. | Sanitization/privacy test fail. |
| 52 | Wrong-alg JWT token gửi tới opaque RS. | Không tự accept do token có cấu trúc JWT. |
| 53 | Refresh token gửi tới RS như access token. | RS/AS policy reject token type. |
| 54 | Test `opaqueToken()` mock pass nhưng AS integration chưa cấu hình. | CI yêu cầu integration test riêng. |
| 55 | Test đổi AS `client-secret` ở mock server. | RS lỗi đúng khi credential cũ và hoạt động sau rotation. |
| 56 | Multi-node RS với cache stale và AS revoke. | Revoke SLO đo end-to-end theo từng region. |
| 57 | Startup có empty expected-audience custom property. | Fail fast, không default accept-all. |
| 58 | YAML timeout là `3s` nhưng custom client không dùng. | Test đo timeout phát hiện mismatch. |
| 59 | AS outage làm ops bật `permitAll` qua flag. | Không có đường fail-open production. |
| 60 | Full synthetic flow issue → call API → revoke → deny. | Xác minh token/aud/scope/object policy và cache behavior. |

### 34.1. Kiểm thử "không token" là bắt buộc

Nếu API chạy `200` khi không có Bearer token, nguyên nhân có thể là chain không match, `permitAll` quá rộng hoặc test đã inject mock authentication. Test negative request trực tiếp là cách phát hiện sớm.

### 34.2. Kiểm thử "wrong audience" riêng

Token `active=true` không đủ. Integration test bắt buộc AS trả `aud=billing-api` tới Tasks và assert bị reject. Nếu test vẫn `200`, YAML expected audience có thể **chưa được code thực thi**.

### 34.3. Kiểm thử secret rotation

Dùng test credentials, cho AS chấp nhận secret mới và từ chối secret cũ; rollout RS config rồi xác minh introspection vẫn hoạt động. Không dùng raw production secret trong logs hoặc test reports.

## 35. Troubleshooting: nhìn triệu chứng tìm property sai

| Triệu chứng | Nguyên nhân có thể | Việc kiểm |
|---|---|---|
| Startup lỗi vì thiếu URI/credential. | Placeholder không có env, sai key, ConfigData import lỗi. | Kiểm binding và environment injection. |
| API trả 401 dù token đúng. | Wrong AS/secret/TLS, active=false, aud policy reject. | AS audit và HTTP outcome phân loại; không log token. |
| API trả 403 dù `tasks:read`. | Authority mapping `SCOPE_`, method rule, business policy. | Spring Authentication authorities và route. |
| AS introspection trả HTTP 401. | RS client-id/secret sai hoặc không được AS cho introspect. | Credential/profile/registration. |
| AS timeout, RS treo nhiều giây. | HTTP client timeouts chưa được bind/use. | Custom HTTP client và connection budget. |
| YAML khai `positive-cache-ttl` nhưng AS vẫn nhận mọi request. | Không có cache implementation/decorator. | Inspect wiring và cache metrics. |
| Sau revoke, API vẫn 200 vài giây. | RS/AS cache, replication, invalidation. | Đo SLO từ commit đến RS deny. |
| Token Billing được Tasks chấp nhận. | Audience validation chưa được enforce. | Kiểm custom introspector/authorization policy. |
| Prod truy vấn staging AS. | Environment override, profile/config drift. | Inspect safe effective URI và config provenance. |
| Browser preflight fail. | CORS chưa được wire hoặc security filter chặn OPTIONS. | Test CORS/chain matching. |
| `/api/v2` public ngoài ý muốn. | `securityMatcher` hẹp, thiếu fallback. | Kiểm matchers/default deny. |
| Endpoints Actuator lộ cấu hình. | Exposure rộng, thiếu auth/access restrictions. | `management.endpoints.web.exposure.*` và network policy. |
| Restart pod rồi mất kết nối AS. | Secret mount permission/configtree path hoặc TLS trust. | Pod startup logs đã redacted, file ACL, AS client auth. |
| Dev app đọc production secrets. | ConfigData/secret manager scope sai. | IAM, namespaces, environment validation. |
| YAML valid nhưng property custom không có tác dụng. | Không có `@ConfigurationProperties` hoặc consumer code. | Test binding và functional behavior. |
| MockMvc pass nhưng production Bearer request 401. | Mock bypass introspection, AS config sai. | Integration test với test introspection endpoint. |

**Không dùng `permitAll()`, tắt TLS verification hoặc hardcode fallback secret** để chữa lỗi cấu hình. Những phương án này biến sự cố vận hành thành lỗ hổng bảo mật.

## 36. Runbook khi một thay đổi YAML làm OAuth bảo mật lỗi

### Bước 1 — Xác định thay đổi

Ghi deployment revision, thay đổi `application.yml`/profile/external config và biến môi trường **theo tên**, không ghi raw secret. Kiểm nguồn cấu hình nào đang override giá trị.

### Bước 2 — Phân loại lỗi

- Introspection URI wrong host/environment?
- Caller `client-id`/secret sai?
- TLS trust hoặc certificate rotation?
- Timeout/connection pool?
- Audience/issuer/scope custom policy?
- SecurityFilterChain chưa bật opaque token?
- Cache/replica stale sau revoke?

### Bước 3 — Giữ an toàn trong lúc xử lý

Protected endpoints **fail closed** nếu không có token verification đáng tin; không thay rules thành `permitAll`. Nếu outage lớn, áp rollout/rollback có kiểm soát và rate limiting/bulkhead, không bỏ authorization.

### Bước 4 — Khôi phục cấu hình tin cậy

Sửa effective URI/credential/truststore/timeout/custom policy; nếu secret lộ, rotate và revoke theo phạm vi. Xác minh source provenance, không chỉ nhìn file packaged YAML.

### Bước 5 — Xác minh hành vi

Gửi synthetic valid token, unknown token, wrong-audience token và missing-scope token tới RS. Kiểm AS thật/mock endpoint nhận đúng request và client identity, API trả đúng allow/deny.

### Bước 6 — Kiểm revocation/caching

Nếu thay đổi liên quan cache, đo AS revoke commit → RS denial và phát hiện stale write/positive cache quá hạn. Không hứa "revoke tức thì" chỉ từ HTTP 200 của admin endpoint.

### Bước 7 — Rà soát dữ liệu nhạy cảm

Kiểm logs/APM/Actuator/CI/CD đã từng chứa raw secret/Authorization header/effective config không. Áp retention/redaction và incident handling nếu có leak.

### Bước 8 — Bổ sung test hồi quy

Thêm configuration binding tests, integration introspection tests, security chain negative tests và deployment preflight validation cho nguyên nhân gốc.

## 37. Checklist trước khi production deploy

1. Ứng dụng có đúng Spring Boot/Spring Security versions, dependencies và Servlet/WebFlux stack?
2. `application.yml` dùng đúng key `spring.security.oauth2.resourceserver.opaquetoken.*`?
3. `introspection-uri` là HTTPS endpoint AS tin cậy, không lấy từ request?
4. `client-id`/`client-secret` là credential của **RS introspection caller**, không phải public Client?
5. Secret được inject từ secret manager/K8s Secret/configtree an toàn, không commit vào Git?
6. Có source precedence/override audit và kiểm đúng profile/issuer môi trường?
7. Custom `SecurityFilterChain` có bật `opaqueToken()` rõ ràng?
8. Có **default deny/fallback** và đúng chain ordering?
9. Scope mapping đúng `SCOPE_` và exact authority checks?
10. Có exact audience và issuer trust validation theo AS–RS contract?
11. Có kiểm token type/expiry/sender binding nếu profile yêu cầu?
12. Có object-level/tenant authorization sau filter chain?
13. `@ConfigurationProperties` custom có validate và **consumer code** thật?
14. Timeout được gắn vào HTTP introspection client, có backpressure/circuit breaker phù hợp?
15. Không có fail-open trong AS timeout/5xx/malformed/RS credential error?
16. Cache (nếu có) dùng protected digest, context partition và bounded TTL?
17. Revocation SLO được xác định và đo thực tế trên multi-region RS?
18. TLS/mTLS certificates đúng, không disable hostname verification?
19. CORS/CSRF policies phù hợp Bearer-only API hay BFF cookie?
20. Actuator `env/configprops` không public và health detail không lộ internal data?
21. Logs/traces/CI/CD không chứa raw token, Client secret hoặc full introspection payload?
22. Có tests missing token, wrong audience, insufficient scope, wrong tenant/object, active=false?
23. Có tests AS HTTP 401/timeout/5xx và verify fail closed?
24. Có tests profile override/ConfigData/secret rotation?
25. Có integration test thực sự gọi test introspection endpoint, không chỉ MockMvc mock `opaqueToken()`?
26. Có runbook rollback/containment mà không tắt security khi deploy lỗi?
27. Có người chịu trách nhiệm config, secret rotation, AS trust registry và security audit?

## 38. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Có `application.yml` là Spring tự bảo vệ mọi route.” | Cần đúng dependencies, đúng SecurityFilterChain, matchers và negative tests. |
| “`client-id`/`client-secret` thuộc frontend OAuth Client.” | Trong `resourceserver.opaquetoken`, đó là RS introspection caller credentials. |
| “`introspection-uri` có thể là `/oauth2/token`.” | Nó phải là introspection endpoint theo AS contract. |
| “Opaque token là JWT không decode được.” | Opaque không đòi cấu trúc JWT; RS dựa vào AS/contract. |
| “Spring tự kiểm audience của mọi opaque token từ YAML.” | Không nên giả định; cần explicit audience policy/binding và test. |
| “`app.security.expected-audience` là built-in.” | Property custom không có tác dụng nếu không bind/use. |
| “Thêm `positive-cache-ttl: 5s` là tự bật introspection cache.” | Phải có cache implementation được tích hợp. |
| “`active=true` là đủ để cho mọi endpoint.” | Còn issuer, aud, scope, exp, sender proof và object/tenant authorization. |
| “AS trả 401 nghĩa Bearer token inactive.” | Có thể caller introspection client credential sai. |
| “Timeout thì cứ cho qua để tránh outage.” | Fail open là lỗ hổng; dùng verified cache còn hạn hoặc fail closed. |
| “Spring stateless nghĩa mọi form/cookie CSRF đều không cần.” | CSRF phụ thuộc credential browser tự gửi và chain cụ thể. |
| “Một `SecurityFilterChain` hẹp là đủ cho app.” | Request không match bất kỳ chain nào có thể bỏ bảo vệ; cần fallback. |
| “`SPRING_PROFILES_ACTIVE=prod` là cơ chế IAM.” | Profile là config selection, không bảo đảm deployment integrity. |
| “Mount Kubernetes Secret là không ai có thể đọc secret.” | Secret vẫn có thể nằm trong process/memory và cần RBAC/operational controls. |
| “`configtree:` tự reload secret live.” | Không mặc định; cần xác định restart/refresh strategy. |
| “JWT có thể thay opaque mà không cần đổi RS config.” | JWT/opaque có verification modes và revocation tradeoffs khác nhau. |
| “Giảm logging level đảm bảo không lộ token.” | Mọi proxy/collector/custom interceptor vẫn cần redaction. |
| “Một test `opaqueToken()` chứng minh kết nối AS đúng.” | Test helper có thể bypass introspection; cần integration test. |
| “Token hết hạn là cache/log tự xóa.” | Expiry và data retention/cache TTL là các lifecycle khác nhau. |
| “Revoke ở AS có hiệu lực tức thì tại mọi RS.” | Cần kiểm caches/replica/event delay và revocation SLO. |

## 39. Câu hỏi tự kiểm tra

**1.** Property nào khai báo introspection endpoint cho Spring Boot opaque Resource Server?  
**Trả lời:** `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri`.

**2.** `...opaquetoken.client-secret` là secret của ai?  
**Trả lời:** Credential mà RS dùng để tự xác thực khi gọi AS introspection, không tự động là OAuth Client secret của browser/mobile app.

**3.** Có thể cấu hình `app.security.opaque-token.expected-audience` rồi coi Tasks API đã kiểm audience không?  
**Trả lời:** Không. Đây là custom property; cần Java code bind, validate và enforce audience, kèm integration tests.

**4.** Vì sao không nên hardcode production `client-secret` trong `application.yml`?  
**Trả lời:** Secret có thể lộ qua Git history, CI artifacts, images và config access. Dùng secret manager/secure injection; nếu đã lộ cần rotate.

**5.** `application.yml` và environment variables cùng khai introspection URI. Dùng giá trị nào?  
**Trả lời:** Phụ thuộc precedence của Spring Boot; environment variables thường có thể override ConfigData. Cần kiểm effective property và trust policy, không đoán từ file.

**6.** Spring Boot profile `prod` có tự ngăn nhân viên chạy app với dev secret không?  
**Trả lời:** Không. Profile chỉ chọn config, còn deployment IAM, secret isolation và startup verification phải bảo vệ.

**7.** `spring.config.import: "optional:file:..."` có phù hợp cho secret bắt buộc không?  
**Trả lời:** Thường không cho production; thiếu file quan trọng nên fail startup chứ không bỏ qua âm thầm.

**8.** Custom `SecurityFilterChain` có property YAML opaque nhưng thiếu `oauth2ResourceServer().opaqueToken()`, có chắc token được introspect không?  
**Trả lời:** Không. Phải khai đúng Resource Server DSL/wiring và test integration.

**9.** AS introspection trả HTTP 200 `active=false`. Có thể kết luận token bị revoke không?  
**Trả lời:** Không nhất thiết. Token có thể unknown, expired, revoked hoặc không được tiết lộ; RS chỉ biết AS không chấp nhận token.

**10.** AS HTTP 401 vì RS introspection client secret sai. RS nên trả quyền API không?  
**Trả lời:** Không. Đây là dependency caller-authentication failure; phải fail closed khi không có verified cache còn hạn.

**11.** Vì sao `active=true` chưa đủ để Tasks API cho phép token Billing?  
**Trả lời:** Tasks phải kiểm **expected audience**; token hợp lệ nhưng dành cho resource khác phải bị từ chối.

**12.** Spring default thường ánh xạ `scope=tasks:read` thành authority gì?  
**Trả lời:** `SCOPE_tasks:read`.

**13.** Tại sao kiểm scope bằng substring là sai?  
**Trả lời:** `tasks:read-all` có thể chứa `tasks:read` như chuỗi con nhưng là scope khác; phải parse scope tokens và exact match.

**14.** Có nên đặt `positive-cache-ttl: 1h` để giảm tải AS không?  
**Trả lời:** Không tự động. Nếu có cache implementation, TTL phải tuân remaining expiration, revocation staleness SLO và privacy/security policy.

**15.** Token bị revoke, AS đã commit, RS còn nhận trong cache window. Cần xem gì?  
**Trả lời:** AS commit time, RS cached valid-until, AS cache/replica, invalidation delay, token `exp` và end-to-end revocation SLO.

**16.** Mount K8s Secret bằng `env.valueFrom.secretKeyRef` có tự bảo vệ khỏi mọi lộ secret không?  
**Trả lời:** Không. Secret vẫn ở process environment/memory; cần RBAC, namespace isolation, debug/export controls và rotation.

**17.** CORS có thay việc kiểm Bearer token không?  
**Trả lời:** Không. CORS chỉ quản browser cross-origin behavior, không xác thực token hay ngăn Client server-side.

**18.** Một RS chấp nhận Bearer token từ URL `?access_token=...` để tiện download có phù hợp không?  
**Trả lời:** Không nên; URL dễ lộ trong logs/history/analytics. Ưu tiên Authorization header hoặc kiến trúc resource-specific short-lived ticket được review.

**19.** Vì sao không nên cho Client quyết định introspection URL qua HTTP header?  
**Trả lời:** Attacker có thể làm RS gửi raw bearer token sang host do họ kiểm soát, gây exfiltration/SSRF.

**20.** Test MockMvc `opaqueToken()` có xác minh YAML introspection URI thật không?  
**Trả lời:** Không. Test helper tạo authenticated principal; cần integration test gọi AS giả lập để xác minh endpoint/credential/response/error behavior.

**21.** Nếu YAML chứa timeout 2s nhưng code không sử dụng, timeout thật là bao nhiêu?  
**Trả lời:** Không thể suy từ YAML custom; HTTP client dùng defaults hoặc cấu hình khác. Cần đo/test và kiểm bean wiring.

**22.** Boot Actuator `/env` hoặc `/configprops` được bật công khai có rủi ro nào?  
**Trả lời:** Có thể lộ cấu hình/tên property/metadata hoặc secrets không được sanitize đúng. Phải giới hạn exposure và quyền xem.

**23.** Vì sao nên validate audience khi startup?  
**Trả lời:** Để tránh expected audience rỗng, sai môi trường hoặc "*" khiến RS mở quyền không chủ đích; vẫn cần kiểm từng token khi request tới.

**24.** Multi-AS opaque token nên chọn introspection endpoint theo một `iss` do Client tự khai không?  
**Trả lời:** Không. Cần trusted routing/registry và issuer policy, không gửi raw token theo URL không xác minh.

**25.** Điều quan trọng nhất khi review `application.yml` của Resource Server là gì?  
**Trả lời:** Phân biệt **config được bind** với **security control thực thi**; xác minh đúng AS/credential và secret hygiene, SecurityFilterChain, audience/scope/issuer/object policy, fail-closed, cache/revocation SLO và integration tests.

## 40. Bài thực hành đề xuất

### 40.1. Thực hành A — Cấu hình local mock AS

Tạo Boot 3.x MVC app, `application.yml` dùng placeholders và một mock introspection server trong test. Viết route:

```text
GET /api/tasks/me       -> requires tasks:read
POST /api/tasks         -> requires tasks:write
Other API endpoints     -> deny
```

Kiểm:

- Thiếu Bearer → 401.
- `active=true`, đúng aud/scope → allow.
- `active=false` → reject.
- `active=true` nhưng wrong aud → reject.
- Thiếu scope → 403.
- AS timeout → fail closed.

### 40.2. Thực hành B — Chuyển từ secret literal sang injected secret

Thay `client-secret: "..."` bằng `${OAUTH2_INTROSPECTION_CLIENT_SECRET}` và cấu hình test environment. Đảm bảo startup fail nếu thiếu secret, không có raw secret trong logs.

### 40.3. Thực hành C — Profiles và precedence

Tạo hai profile `dev`/`prod` với expected audience khác nhau. Cho environment override bất ngờ và chứng minh startup validation phát hiện sai môi trường.

### 40.4. Thực hành D — Cache với revocation SLO

Thiết kế cached introspector (không giả định Spring tự cache). Kiểm token revoked trong các region bị chặn trước deadline đã cam kết, bao gồm cache invalidation race.

### 40.5. Thực hành E — Secret rotation không fail open

Cho AS test server yêu cầu secret mới, rollout RS config mới. Kiểm giai đoạn secret mismatch trả authentication dependency error, không mở API không token. Sau rollout, kiểm authorized requests hoạt động trở lại.

## 41. Tài liệu tham khảo

- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): sources, property precedence, YAML, profiles, ConfigData, `configtree:`.
- [Spring Boot Reference — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): `application-{profile}.yml`, kích hoạt profile và profile-specific configuration.
- [Spring Boot Reference — Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): security auto-configuration và Resource Server support.
- [Spring Boot Reference — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): management endpoint exposure và security concerns.
- [Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, custom introspector và OAuth scopes.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain`, `FilterChainProxy` và matching.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers, authorization policy.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, scope, Client authentication và access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, error responses và URI-token leakage risks.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata và introspection caller authorization.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation và grant-related considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh rotation/sender constraints và hiện đại hóa OAuth security.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource scoping.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT vs opaque validation differences.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP sender binding, không tự bật qua opaque YAML.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS caller authentication/sender-bound token.

**Kết luận:** **Cấu hình theo YAML** giúp Spring Boot Resource Server xác định **AS introspection endpoint và danh tính dùng để xác thực RS**, nhưng file `application.yml` **không tự đảm bảo mọi chính sách OAuth**. Với opaque access token, hệ thống cần **SecurityFilterChain đúng**, metadata validation (`active`, issuer/trust, audience, scope, expiration, token type), quyền đối tượng/tenant, secret management, TLS, startup validation, timeout và fail-closed behavior. Caching và revocation SLO phải được triển khai/đo thực, **không thể được tuyên bố chỉ bằng property custom**. Dùng profiles, ConfigData, environment/Kubernetes secrets và configuration precedence có kiểm soát; xác minh bằng **integration introspection tests, security-negative tests và vận hành không rò credential**.
