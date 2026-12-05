# Gọi introspection token bằng OpaqueTokenIntrospector trong Spring Security

**Chương:** OpaqueTokenIntrospector  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Khi một **Resource Server (RS)** nhận **opaque access token** của OAuth 2.0, chuỗi token không cho RS tự biết nó được cấp cho ai, còn hiệu lực bao lâu, có những scope nào hoặc đã bị thu hồi chưa. RS thường phải gửi token đến **Authorization Server (AS)** qua **OAuth 2.0 Token Introspection Endpoint (RFC 7662)**. AS kiểm trạng thái theo dữ liệu có thẩm quyền rồi trả kết quả, trong đó trường quan trọng nhất là **`active`**.

Trong **Spring Security**, giao diện **`OpaqueTokenIntrospector`** đóng gói thao tác kiểm token đó. Triển khai mặc định như **`SpringOpaqueTokenIntrospector`** gửi request HTTP tới AS, kiểm phản hồi và trả về **`OAuth2AuthenticatedPrincipal`** khi token hợp lệ. Luồng này được gọi tự động khi ứng dụng Spring Servlet cấu hình OAuth2 Resource Server ở chế độ **opaque token**.

Bài **“Gọi introspection token”** đi sâu vào **cách tạo request, xác thực RS với AS, đọc response, sử dụng API của Spring Security, kiểm audience/scope/expiration, quản lý timeout, cache và revocation, cũng như kiểm thử tích hợp**. Việc gọi được endpoint chỉ là điều kiện cần; thiết kế hoàn chỉnh phải bảo vệ cả bí mật token lẫn quyền truy cập dữ liệu nghiệp vụ.

> **Phạm vi phiên bản:** Các ví dụ Java Servlet hướng tới Spring Security **6.5+ và 7.x**. Builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` xuất hiện từ **6.5**. Lớp `RestClientOpaqueTokenIntrospector` dùng Spring `RestClient` xuất hiện từ **7.1**, **không có sẵn trong toàn bộ nhánh 7.0**. Với Spring WebFlux cần dùng **`ReactiveOpaqueTokenIntrospector`**, không thể sao chép nguyên code Servlet.

## 1. Mục tiêu của một lần introspection

Ta có Client `orders-web` gọi:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_RANDOM_ACCESS_TOKEN
Accept: application/json
```

RS cần trả lời tối thiểu:

1. Token này có phải credential mà **AS tin cậy** công nhận không?
2. Token còn **`active`** theo AS, không hết hạn hoặc đã bị thu hồi?
3. Token có dành cho **audience** của `orders-api` hay một API khác?
4. Token có `scope` phù hợp với thao tác `orders:read`?
5. Nếu API quản lý dữ liệu cá nhân, **subject/tenant** có được truy cập đơn hàng 42 không?
6. Nếu token **sender-constrained**, request hiện tại đã chứng minh người gửi nắm khóa/chứng chỉ ràng buộc chưa?

**RFC 7662 hỗ trợ RS hỏi trạng thái và metadata**, nhưng không tự giải quyết toàn bộ các câu hỏi còn lại. `active: true` có thể là bước xác thực token, còn **authorization theo route, tenant, object và sender binding** cần policy cụ thể.

### Opaque token so với JWT

| Nội dung | Opaque token + introspection | JWT access token được xác minh cục bộ |
|---|---|---|
| Nội dung token | Thường là chuỗi ngẫu nhiên không tự chứa claims dễ đọc. | Có header/payload claims; phải xác minh chữ ký, issuer, audience, thời gian. |
| Nguồn quyết định active | **AS** qua introspection/nguồn trạng thái có thẩm quyền. | Chữ ký và claims cục bộ; muốn biết revoke sớm cần thêm cơ chế trạng thái. |
| Chi phí mỗi lần xác minh | Có thể phát sinh HTTP call tới AS khi không có cache. | Thường không cần HTTP call trên mỗi request sau khi có khóa xác minh. |
| Thu hồi sớm | Có thể phản ánh khi RS introspect lại; cache tạo độ trễ. | Phụ thuộc danh sách thu hồi, thời hạn ngắn hoặc introspection bổ sung. |
| Lộ token | **Bearer token bị lộ vẫn có thể replay**. | JWT Bearer bị lộ cũng có thể replay. |

Một access token có định dạng JWT **vẫn có thể được kiểm qua introspection** theo chính sách AS. `OpaqueTokenIntrospector` có nghĩa là **kiểm theo endpoint introspection**, không bắt buộc chuỗi đầu vào trông như một dạng ký tự nhất định.

## 2. Thành phần tham gia và luồng HTTP

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as Spring Security Filter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant DB as Token Store
    C->>F: Authorization: Bearer A
    F->>P: BearerTokenAuthenticationToken(A)
    P->>I: introspect(A)
    I->>AS: POST /introspect, token=A + RS authentication
    AS->>DB: Lookup, revoked, expiry, grant, aud
    DB-->>AS: Trạng thái token + metadata
    AS-->>I: 200 application/json, active=true/false
    alt active=true và response hợp lệ
        I-->>P: OAuth2AuthenticatedPrincipal
        P-->>F: BearerTokenAuthentication
        F->>F: Gắn Authentication vào SecurityContext
    else inactive / invalid / không xác minh được
        I-->>P: Exception, không trả principal hợp lệ
        P-->>F: Authentication thất bại
    end
```

Có **hai đường credential khác nhau**, phải tách biệt rõ:

| Đường giao tiếp | Credential mang theo | Mục đích |
|---|---|---|
| **Client → RS** | Bearer access token `A` của Client. | Xin truy cập protected resource. |
| **RS → AS introspection** | Token `A` trong **form body** và credential **của RS** để xác thực với AS. | Hỏi trạng thái và metadata của `A`. |
| **AS → RS** | Introspection JSON được trả qua TLS. | Cung cấp kết luận active và claims được phép tiết lộ. |

**Không dùng raw access token A làm “client secret” của RS.** Hệ thống cần cấu hình riêng client ID/secret hoặc phương thức xác thực introspection được AS cho phép như mTLS, private key assertion, access token riêng cho RS.

## 3. Request introspection chuẩn RFC 7662

**RFC 7662, mục 2.1**, định nghĩa request dạng **HTTP POST**, dữ liệu **`application/x-www-form-urlencoded`**.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_CREDENTIAL_RS_MINH_HOA>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_ACCESS_TOKEN&token_type_hint=access_token
```

**Giá trị trong ví dụ đều là placeholder.** Token thật phải được URL-encode đúng quy tắc form. Với HTTP Basic, credential của RS phải được tạo theo hợp đồng xác thực và triển khai OAuth tương thích; không tự nối các byte mà bỏ qua yêu cầu encoding.

### Ý nghĩa tham số

| Tham số | Bắt buộc theo RFC? | Nội dung |
|---|---|---|
| **`token`** | **Có** | Raw token mà RS đang muốn kiểm tra; với access token chính là giá trị Client trình. |
| **`token_type_hint`** | Không | Gợi ý loại token, thường `access_token` hoặc `refresh_token`. |
| **Các extension fields** | Tùy profile | Ngữ cảnh thêm để AS đưa ra quyết định hoặc lọc metadata; phải được thiết kế/phân quyền riêng. |

**`token_type_hint` chỉ là hint**, không phải nguồn xác định token hợp lệ. Theo RFC 7662, nếu AS không tìm thấy token bằng loại được gợi ý thì cần tìm trong những loại token được hỗ trợ khác; AS cũng có thể bỏ qua hint. Không xây policy dựa vào việc Client/RS tự khai hint mà chưa xác minh token kind.

### Vì sao không dùng GET?

```http
GET /oauth2/introspect?token=opa_DEMO_RANDOM_ACCESS_TOKEN HTTP/1.1
Host: auth.example.test
```

Đây là **anti-pattern**: query string có thể bị ghi ở reverse proxy log, browser history, monitoring hoặc hệ thống phân tích URL. Introspection nhận bearer credential nên **gửi token trong POST form body qua HTTPS**, không nhét token vào URL. Form body cũng có thể bị log bởi APM hoặc debug instrumentation, nên vẫn phải redaction.

### Bảo vệ kênh RS → AS

- Introspection URI phải trỏ tới **AS đã cấu hình đáng tin**, dùng HTTPS và xác minh chứng chỉ.
- Credential RS phải có quyền **introspect đúng loại token và audience**, không dùng một secret “root” chung khi không cần.
- Không nhận endpoint introspection từ `iss` hay header do Client tự gửi nếu không có issuer allowlist và routing được bảo vệ.
- Cấu hình connect/read timeout, connection pool và retry policy có giới hạn.
- Không ghi `token=...`, `Authorization: Basic ...` vào log hoặc trace.

**AS không được trở thành dịch vụ tra cứu metadata tự do cho Internet**. RFC 7662 yêu cầu endpoint kiểm quyền bên gọi; khi RS không có quyền xem token, AS không nên tiết lộ trạng thái và danh tính của token.

## 4. Response introspection: `active` là cốt lõi

Response hợp lệ cho token còn hoạt động:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-mobile",
  "sub": "ord_user_2f0ab",
  "aud": ["api://orders"],
  "iss": "https://auth.example.test",
  "iat": 2000000000,
  "nbf": 2000000000,
  "exp": 2000000600
}
```

`Cache-Control: no-store` là **chính sách minh họa của AS**, không phải trường JSON bắt buộc của RFC 7662. Nếu server yêu cầu không lưu response, RS hoặc cache trung gian phải tuân thủ.

Response cho token inactive:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**Cả hai đều có thể có HTTP 200**. HTTP status **không** thay thế việc kiểm `active`. Ngược lại, HTTP 401 của AS vì credential introspection của RS sai là **lỗi quyền/credential của RS**, không phải cùng ngữ nghĩa với `active:false`.

### Các field và quyền riêng tư

| Field | Theo RFC 7662 | Mục đích |
|---|---|---|
| `active` | **Required, Boolean** | AS công nhận token còn active hay không. |
| `scope` | Optional, space-separated string | Các scope được cấp. |
| `client_id` | Optional | OAuth Client đã yêu cầu token. |
| `username` | Optional | Human-readable username; có thể tiết lộ PII và thường không cần cho RS. |
| `sub` | Optional | Subject identifier, có thể là pseudonym theo audience. |
| `aud` | Optional | Audience của token; có thể ở dạng chuỗi hoặc danh sách tùy profile. |
| `iss` | Optional | Issuer, nếu được trả theo hợp đồng. |
| `exp` | Optional, epoch seconds | Thời điểm token hết hạn. |
| `iat`, `nbf` | Optional, epoch seconds | Thời điểm phát hành và bắt đầu hiệu lực. |
| `token_type` | Optional | Loại token nếu AS cung cấp. |
| `cnf` | Theo extension/profile | Thông tin binding cho DPoP/mTLS khi token sender-constrained. |

Các field optional **không mặc định xuất hiện** trong mọi AS. Nếu RS bắt buộc audience hoặc `sub` để kiểm quyền, **phải có hợp đồng AS–RS yêu cầu field phù hợp hoặc một nguồn authorization khác đáng tin**; không được cho qua vì thiếu metadata.

### Trường `active` phải đúng kiểu

```json
{ "active": "true" }
```

**Sai schema**: giá trị là string, không phải Boolean. Một implementation an toàn không dùng truthiness hoặc tự ép kiểu để biến response hỏng thành token hợp lệ.

### Token inactive không nên kèm PII

RFC 7662 khuyến nghị AS chỉ trả `{"active": false}` khi token không tồn tại, inactive hoặc RS không được quyền biết token. Đừng trả `username`, email, lý do bị khóa hay metadata nội bộ kèm token inactive; điều đó tạo **token enumeration/information disclosure**.

## 5. `OpaqueTokenIntrospector` là gì trong Spring Security?

Giao diện chính:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Đây là **rút gọn API để minh họa**, không phải bản sao đầy đủ source code/Javadoc. Ý nghĩa hợp đồng:

- **Đầu vào:** raw token dưới dạng `String`.
- **Thành công:** trả `OAuth2AuthenticatedPrincipal` chứa attributes/authorities đã được kiểm với nguồn đáng tin. **Trả principal là tín hiệu token hợp lệ theo introspector**.
- **Thất bại:** ném exception, **không trả principal đã xác thực giả**.
- **Không trả `Boolean`:** API đã kết hợp bước gọi AS, kiểm kết quả và ánh xạ metadata.

Một implementation phổ biến là `SpringOpaqueTokenIntrospector`. Nó gọi OAuth 2.0 introspection endpoint theo URI/credential cấu hình. Spring Security cũng có `RestClientOpaqueTokenIntrospector` trong nhánh **7.1+**, dùng Spring `RestClient` cho HTTP communication.

**Không đồng nhất `OpaqueTokenIntrospector` với `OpaqueTokenAuthenticationProvider`.** Introspector lấy/trả **principal của token được AS xác minh**; Provider nhận `BearerTokenAuthenticationToken`, gọi introspector và tạo `Authentication` cho Spring Security filter chain.

## 6. Spring Security gọi introspector vào thời điểm nào?

Trong Servlet Resource Server mặc định:

```mermaid
flowchart TD
    A["HTTP Authorization: Bearer A"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["BearerTokenAuthenticationToken(A)"]
    C --> D["AuthenticationManager / ProviderManager"]
    D --> E["OpaqueTokenAuthenticationProvider"]
    E --> F["OpaqueTokenIntrospector.introspect(A)"]
    F --> G{"Token hợp lệ?"}
    G -->|"Không"| H["Authentication thất bại: không cấp quyền"]
    G -->|"Có"| I["OAuth2AuthenticatedPrincipal"]
    I --> J["BearerTokenAuthentication"]
    J --> K["SecurityContext"]
    K --> L["Authorization rules + business permission"]
```

Với cấu hình opaque-token Resource Server, framework **tự gọi `introspect` trong quá trình authentication**. Không cần viết một Controller dùng `RestTemplate` gọi `/introspect` trên mỗi request rồi tự đặt `SecurityContextHolder`. Làm như vậy dễ bỏ qua filter, exception translation và security policy.

### Scope đến Spring GrantedAuthority

AS trả:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

Spring Security mặc định có thể tạo authorities:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Trên các phiên bản Spring Security **7.x hiện hành**, pipeline authentication có thể có thêm `FACTOR_BEARER`. **Không test danh sách authorities bằng độ dài cố định** hoặc giả định chỉ có scope. Và `SCOPE_orders:read` không đủ để đọc mọi đơn hàng; còn phải kiểm tenant/ownership của resource.

### Những giá trị Controller có thể truy cập

Một `BearerTokenAuthentication` mặc định chứa `OAuth2AuthenticatedPrincipal` và token attributes. `Authentication#getName()` thường dùng `sub` nếu AS trả trường này, **không nhất thiết là username/email**.

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SubjectController {
    @GetMapping("/me")
    String subject(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        String sub = principal.getAttribute("sub");
        return sub == null ? "unknown-subject" : sub;
    }
}
```

Ví dụ chỉ minh họa đọc attribute. Trong production, không trả toàn bộ principal/claims/secret qua endpoint debug khi chưa có authorization và mục đích rõ ràng.

## 7. Cấu hình Spring Boot để tự gọi introspection

Với Spring Boot Resource Server, dependency điển hình:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

`application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Biến môi trường minh họa:

```text
OAUTH_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
OAUTH_INTROSPECTION_CLIENT_ID=orders-api-rs
OAUTH_INTROSPECTION_CLIENT_SECRET=<secret-do-secret-manager-cap>
```

**Không lưu secret thật trong source code, README hay log.** Dùng runtime environment/Secret Manager theo hạ tầng. AS cần đăng ký và **phân quyền credential RS** để gọi endpoint introspection.

### Cấu hình `SecurityFilterChain` rõ ràng

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Đây là ví dụ dành cho API stateless dùng Bearer header.** Route còn phải kiểm quyền trên từng đơn hàng, không chỉ scope; các HTTP method khác cần rules tương ứng. CSRF policy cần được đánh giá theo cách xác thực thực tế: nếu ứng dụng dùng cookie tự gắn hoặc browser session thì không nên sao chép lời khuyên tắt CSRF một cách vô điều kiện.

Khi không định nghĩa custom `OpaqueTokenIntrospector`, Spring Boot có thể cung cấp introspector mặc định từ `opaquetoken.*` properties. Khi ứng dụng định nghĩa bean/custom DSL, nó **có thể ghi đè** đường auto-configuration; phải biết bean nào thực sự được security chain sử dụng.

## 8. Dùng trực tiếp `SpringOpaqueTokenIntrospector`

Nếu cần cấu hình rõ hoặc bọc thêm validation, khai báo bean `OpaqueTokenIntrospector`:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector introspector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {
        return SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();
    }
}
```

`withIntrospectionUri` và builder có từ **Spring Security 6.5**. Trong các nhánh trước 6.5, phải tham khảo constructor/API tương ứng thay vì copy builder rồi gặp lỗi compile.

**Builder tự encoding client ID và client secret do bạn truyền**, nên hãy dùng **giá trị gốc chưa URL-encode**; tự encode trước có thể tạo double-encoding và lỗi xác thực RS với AS. Credential phải được gửi theo kênh xác thực mà AS hỗ trợ.

### Có cần tạo cả bean và DSL cấu hình introspector?

Không nhất thiết. Nếu ứng dụng chỉ dùng một `OpaqueTokenIntrospector` bean đúng điều kiện, Spring Boot/Resource Server có thể dùng nó. Để làm rõ và tránh nhầm khi có nhiều bean, DSL có thể chỉ định chính xác:

```java
@Bean
SecurityFilterChain filterChain(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)));
    return http.build();
}
```

**Đây là biến thể cấu hình độc lập** với filter chain ở mục 7, không phải chỉ thị tạo hai chain cùng xử lý một URL trong một app. Nếu có nhiều chain, phải kiểm matcher và thứ tự, tránh route vô tình bỏ xác thực.

## 9. Gọi `introspect(String token)` trong Java

Mặc dù HTTP filter có thể gọi introspector tự động, bạn vẫn có thể gọi giao diện **trong unit test, background verification có kiểm quyền hoặc một adapter**.

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TokenInspector {
    private final OpaqueTokenIntrospector introspector;

    public TokenInspector(OpaqueTokenIntrospector introspector) {
        this.introspector = introspector;
    }

    public OAuth2AuthenticatedPrincipal verifyToken(String rawToken) {
        // Throw exception nếu token invalid hoặc AS không xác minh được.
        return introspector.introspect(rawToken);
    }
}
```

**Không tự bắt mọi exception rồi trả một principal “anonymous nhưng authenticated”.** Trong hợp đồng introspector, principal được trả về là tín hiệu token **đã qua bước xác minh theo introspector**, không phải container chứa lỗi.

### Một request HTTP không nên gọi introspection hai lần không cần thiết

Nếu filter chain đã introspect token và tạo `Authentication`, Controller không nên gọi lại `introspect` chỉ để đọc `sub` hoặc `scope`. Có thể lấy metadata đã xác minh từ `SecurityContext`, trừ khi nghiệp vụ có yêu cầu **revalidation at use time** riêng và được thiết kế/đo độ trễ rõ ràng.

### Introspection không phải API lấy hồ sơ người dùng

RS có thể nhận `sub`, `client_id`, `scope`, `aud` và một số metadata, nhưng introspection **không thay thế UserInfo/profile API hoặc quy trình kiểm quyền dữ liệu cá nhân**. Không tự gửi username/email ở mọi response nếu RS chỉ cần biết scope.

## 10. Phân loại lỗi: token inactive khác AS bị lỗi

Đây là một trong những yêu cầu bảo mật quan trọng nhất của thao tác gọi introspection:

| Sự kiện | Ý nghĩa | Hành động RS |
|---|---|---|
| HTTP 200 + `{"active": true}` | AS công nhận token active tại thời điểm kiểm. | Tiếp tục kiểm metadata/authorization. |
| HTTP 200 + `{"active": false}` | Token không active, không tồn tại hoặc RS không được biết trạng thái. | Từ chối credential. |
| AS HTTP 401/403 | RS chưa được phép dùng introspection endpoint hoặc credential RS sai. | Không cấp quyền; báo lỗi cấu hình/quyền của RS cho vận hành. |
| AS HTTP 429 | AS đang giới hạn tần suất. | Không cấp quyền khi không có cache hợp lệ; xử lý backoff/overload. |
| AS HTTP 5xx/timeout | Không có kết luận trạng thái đáng tin. | **Fail closed**, phân loại sự cố phụ thuộc. |
| Network/TLS/certificate failure | Không có kênh tin cậy tới AS. | Không dùng plaintext fallback, không cấp quyền. |
| HTTP 200 nhưng JSON sai schema/`active` sai kiểu | Phản hồi protocol không hợp lệ. | Không cấp quyền; giám sát lỗi integration. |
| AS active nhưng `aud` không phù hợp | Token không dành cho RS đích. | Từ chối theo audience policy. |
| AS active nhưng thiếu scope | Token không đủ quyền thao tác. | Authentication có thể thành công; authorization trả 403 theo policy. |

Trong Spring Security, các lỗi token invalid thường đi qua các exception introspection như `BadOpaqueTokenException`; lỗi AS/HTTP/protocol có thể đi qua nhóm `OAuth2IntrospectionException` hoặc exception chain tùy version/adapter.

**Không khẳng định mọi lỗi AS mặc định được Spring chuyển thành HTTP 503**. Status cụ thể phụ thuộc filter/exception translation và cấu hình. Nếu API muốn phân biệt 401 invalid token với 503 AS unavailable, phải kiểm và cấu hình riêng **mà không biến bất kỳ lỗi nào thành authenticated success**.

### Anti-pattern nguy hiểm

```text
try:
    principal = introspect(token)
catch any_error:
    principal = previous_known_principal_or_guest
    principal.authenticated = true
return principal
```

Đây là **fail open**: token đã revoke, đã hết hạn hoặc token hoàn toàn lạ có thể được sử dụng trong lúc AS bị lỗi. Khi xác minh không thành công và không có cache còn hạn hợp lệ, phải **từ chối**.

## 11. Kiểm audience tại RS: `active: true` chưa đủ

Một token active có thể được AS cấp cho `payments-api`. Nếu `orders-api` chỉ nhìn `active:true` rồi nhận token, attacker có thể **thử dùng token sai tài nguyên**.

### Decorator cho `OpaqueTokenIntrospector`

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Gọi AS qua delegate trước khi tin metadata.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object aud = principal.getAttribute("aud");
        boolean matches = expectedAudience.equals(aud)
                || (aud instanceof Collection<?> values
                    && values.contains(expectedAudience));

        if (!matches) {
            throw new BadOpaqueTokenException(
                    "Access token audience does not match this API");
        }
        return principal;
    }
}
```

**Giả định:** AS/adapter cung cấp `aud` là chuỗi hoặc `Collection`, và RS có **một audience cố định**. Với gateway định tuyến nhiều RS, phải xác định audience của **route đích đã match đáng tin**, không lấy `expectedAudience` từ một header tự khai.

### Cấu hình bean với decorator

```java
@Bean
OpaqueTokenIntrospector introspector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret) {
    OpaqueTokenIntrospector base =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                    .clientId(clientId)
                    .clientSecret(clientSecret)
                    .build();
    return new AudienceCheckingIntrospector(base, "api://orders");
}
```

**Đây là bean thay thế** bean đơn giản ở mục 8, không phải thêm nhiều bean cùng tên vào một configuration. Các imports Java được sử dụng như ở mục 8 và lớp decorator.

### Không kiểm audience bằng substring

```text
SAI:  "api://orders-private".contains("orders") -> true
ĐÚNG: expectedAudience.equals(actualAudience)
```

Tương tự, kiểm `scope` qua đúng authorities, **không dùng `scope.contains("read")`** để cho phép một scope có tên gần giống. Đừng nhầm `client_id` là audience; Client được cấp token không tự quyết định API nào có quyền chấp nhận token.

## 12. Scope, subject, tenant và object-level authorization

Sau introspection, Spring Security thường ánh xạ scope:

```text
scope = "orders:read orders:write"
  -> "SCOPE_orders:read"
  -> "SCOPE_orders:write"
```

Áp dụng tại route:

```java
.requestMatchers(HttpMethod.GET, "/orders/**")
    .hasAuthority("SCOPE_orders:read")
.requestMatchers(HttpMethod.POST, "/orders/**")
    .hasAuthority("SCOPE_orders:write")
```

Tuy nhiên, nếu endpoint là `GET /orders/42`, business layer vẫn cần kiểm:

```text
token active = true
aud = api://orders
scope contains orders:read
sub = user-123

order 42 belongs to user-999
  -> DENY (dù 3 kiểm tra đầu đạt)
```

**Scope là giới hạn quyền thao tác, không thay object authorization**. Nếu multi-tenant, cần ràng buộc `tenant` và issuer đáng tin trước khi tra tài nguyên. Với grant `client_credentials` có thể **không có user `sub`** theo kiểu ứng dụng mong đợi; kiểm principal phù hợp token type.

### Khi thiếu `sub`

`sub` là optional trong RFC 7662. Nếu RS xử lý đơn hàng theo user mà thiếu subject, **không được gán toàn bộ đơn hàng cho một tài khoản mặc định**. Phải có identity/authorization contract phù hợp hoặc từ chối thao tác đòi principal.

### PII và `username`

AS không cần trả `username`/email nếu RS chỉ cần pseudonymous subject để kiểm ownership. Càng nhiều metadata, càng nhiều bản sao có thể bị ghi vào log, cache hoặc trace. **Introspection có hỗ trợ riêng tư khi AS lọc response theo RS**, nhưng Spring cũng cần không log toàn bộ `principal.getAttributes()`.

## 13. Time claims và revocation: tránh tự suy active

AS có thể dùng thông tin `exp`, `nbf`, token state và grant revocation để xác định `active`.

| Field/điều kiện | Ý nghĩa | Lưu ý |
|---|---|---|
| `exp` | Token hết hạn tại epoch seconds. | Nếu `now >= exp` (không leeway), không cho phép token mới dù record còn DB. |
| `nbf` | Token chưa có hiệu lực trước thời điểm này. | `now < nbf` không được sử dụng. |
| `iat` | Thời điểm phát hành, không phải hạn. | Không lấy `iat + TTL giả định` thay `exp`/AS state có thẩm quyền. |
| `revoked` | Trạng thái nội bộ do AS lưu, có thể không xuất trong response. | Token có thể inactive **trước khi** `exp`. |
| `active` | Kết luận AS đã tổng hợp những điều kiện nó áp dụng. | RS vẫn kiểm audience/scope và hợp đồng riêng. |

### Kiểu dữ liệu Java khác raw JSON

Trên HTTP, RFC 7662 dùng số nguyên epoch seconds. `SpringOpaqueTokenIntrospector` có thể **chuẩn hóa claims thành kiểu Java thích hợp** khi tạo principal. Đừng ép `principal.getAttribute("exp")` thành `Long`/`Instant` một cách mù quáng nếu chưa kiểm Javadoc và contract của version đang chạy.

### Vì sao vẫn phải có kiểm thời gian ở RS?

Nếu AS theo hợp đồng đã đảm bảo `active` bao gồm expiry, RS có thể tin kết luận theo mô hình online. Tuy nhiên, khi RS **cache positive response**, phải biết `exp`/TTL và không sử dụng metadata active sau thời hạn. Các hệ thống có policy nghiêm ngặt có thể kiểm thêm `nbf`/issuer/tenant ở tầng RS, nhưng cần tránh diễn giải lệch với AS.

### Revocation endpoint không phải introspection endpoint

- **RFC 7009:** Client có quyền yêu cầu AS thu hồi token/grant.
- **RFC 7662:** RS hỏi AS token hiện tại active hay không.

HTTP 200 từ revocation endpoint không phải bằng chứng mọi RS đã biết token inactive. **Cache và replication có thể làm trễ** trạng thái; cần đo SLA thu hồi end-to-end.

## 14. Tùy biến request HTTP outgoing: cần thận trọng

`SpringOpaqueTokenIntrospector` có extension point `setRequestEntityConverter(...)` để thay cách biến chuỗi token thành Spring `RequestEntity<?>` gửi AS, hữu ích khi AS yêu cầu **request extension** theo profile.

Ví dụ yêu cầu AS nhận thêm ngữ cảnh đã xác minh:

```text
POST /oauth2/introspect
Authorization: Basic <RS-credential>
Content-Type: application/x-www-form-urlencoded

token=A&token_type_hint=access_token&resource=api%3A%2F%2Forders
```

**Đây là extension minh họa**, `resource` trong introspection request **không phải trường bắt buộc RFC 7662** và AS chỉ nên tin nó khi RS được xác thực/phân quyền cho resource tương ứng. `resource` tại authorization request của **RFC 8707** cũng có ngữ nghĩa/điểm dùng riêng; không trộn hai hợp đồng một cách vô điều kiện.

Khi dùng custom request converter, phải:

1. **Giữ HTTP POST**, đúng `Content-Type` và tham số `token`.
2. Đảm bảo **client authentication riêng của RS** và TLS, không vô tình bỏ header.
3. Encode form value đúng, không nhét raw token vào URI hoặc header log.
4. Chỉ đưa **trusted resource context** (route đã match, issuer/tenant) chứ không forward dữ liệu tự khai chưa kiểm.
5. Test AS hỗ trợ extension và phản hồi phù hợp; không tạo token introspection oracle cho RS trái quyền.

**Không bắt buộc custom request converter trong cấu hình thông thường.** Cấu hình mặc định qua introspection URI/credential đã đủ cho RFC 7662 phổ biến.

### Tùy biến claims khác với tùy biến HTTP request

`SpringOpaqueTokenIntrospector#setAuthenticationConverter` (trong API introspector) ánh xạ claims đã được AS trả thành `OAuth2AuthenticatedPrincipal`, khác với **`OpaqueTokenAuthenticationConverter`** của provider chuyển **principal + token thành `Authentication`**. Hai converter ở **hai tầng khác nhau**.

Không dùng bất kỳ converter nào để hợp thức hóa token inactive/unknown hoặc tự cấp `ROLE_ADMIN` khi thiếu dữ liệu có thẩm quyền.

## 15. Khi nào dùng `RestClientOpaqueTokenIntrospector`?

**Spring Security 7.1+** cung cấp `RestClientOpaqueTokenIntrospector` dùng Spring `RestClient`. Đây là lựa chọn khi dự án muốn tích hợp HTTP client stack RestClient, tùy biến connector và timeout theo API được hỗ trợ.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.RestClientOpaqueTokenIntrospector;

// Chỉ dành cho Spring Security 7.1+.
@Bean
OpaqueTokenIntrospector restClientIntrospector(
        String introspectionUri, String clientId, String clientSecret) {
    return RestClientOpaqueTokenIntrospector
            .withIntrospectionUri(introspectionUri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();
}
```

Đây là **đoạn minh họa method**: ba tham số phải được ứng dụng inject từ cấu hình hoặc bean đã định nghĩa, không tự tồn tại trong Spring context nếu chưa cấu hình. **Không dùng class này trên Spring Security 7.0 hoặc 6.x**.

| Lựa chọn | Phiên bản liên quan | Cần chú ý |
|---|---|---|
| `SpringOpaqueTokenIntrospector` | Có từ nhánh 5.x (Javadoc ghi since 5.6). | Builder từ 6.5; API HTTP dùng `RestOperations` trong các cách cấu hình. |
| `RestClientOpaqueTokenIntrospector` | Từ **7.1**. | Giao tiếp bằng `RestClient`; tùy chỉnh HTTP client theo khả năng của version. |
| `OpaqueTokenIntrospector` tự viết/decorator | Theo giao diện có trong module Resource Server. | Phải giữ hợp đồng: chỉ trả principal khi token **thực sự được xác minh**. |
| `ReactiveOpaqueTokenIntrospector` | Spring WebFlux. | Reactive types/non-blocking pipeline, không trộn Servlet provider. |

**Không tạo hai bean introspector cùng kiểu mà không chỉ rõ qualifier/config**, rồi mong filter chain tự chọn đúng. Hãy test Spring context và xác định bean mà Resource Server thật sự dùng.

## 16. Caching introspection: tối ưu nhưng tạo độ trễ thu hồi

Mỗi lần gọi introspection online tăng **độ trễ** và tải AS. Cache kết quả có thể giúp throughput và availability trong cửa sổ đã được phép, nhưng **làm giảm độ mới** của trạng thái token.

### Ví dụ vấn đề

```text
T0: AS phát token A, exp=T0+600
T1: RS introspect A, nhận active=true
T2: RS cache active=true trong 60 giây
T3: AS revoke A tại thời điểm T1+10 giây
T4: Client/attacker dùng A, cache vẫn cho phép (nếu policy cho phép)
T5: Cache hết TTL hoặc nhận invalidation, RS hỏi lại AS
T6: AS trả active=false, RS từ chối A
```

**Không thể vừa cache trạng thái 60 giây vừa cam kết thu hồi hiệu lực dưới 5 giây** nếu không có cơ chế invalidation/consistency đáp ứng mốc đó.

### Giới hạn positive TTL

```text
remaining_lifetime = max(0, exp - now)
allowed_cache_ttl = min(
    local_cache_ttl,
    AS_permitted_ttl,
    remaining_lifetime,
    revocation_freshness_budget
)

if HTTP_response_has_Cache_Control_no_store:
    do_not_cache()
```

Các tên `AS_permitted_ttl` và `revocation_freshness_budget` là **policy/hợp đồng triển khai**, không phải các field JSON chuẩn RFC 7662. Nếu thiếu `exp` và không có contract khác bảo đảm TTL, không được cache vô hạn.

### Cache key phải gắn trust context

| Thành phần cache key | Tại sao |
|---|---|
| Issuer/AS đáng tin | Token giống nhau từ hai AS không được trộn. |
| Tenant/chính sách | Tránh đọc metadata của tenant khác. |
| Token lookup tag an toàn | Không lưu/log raw token ở nhiều nơi không cần. |
| Resource Server/audience hoặc quyền introspection caller | AS có thể trả metadata khác nhau cho RS khác nhau. |
| Token kind/binding context | Giữ đúng profile token và quyền kiểm DPoP/mTLS. |

**Không cache “request DPoP đã có proof hợp lệ” để bỏ qua việc kiểm proof mới** trên request sau. Cache active token có thể dùng cho metadata, nhưng sender binding, freshness của proof và quyền đối tượng vẫn phải kiểm tại request hiện tại.

### Negative cache?

Nếu AS trả `active:false`, cache ngắn có thể giảm token-scanning load, nhưng cần cân nhắc token mới phát/replica lag, policy và việc negative cache có thể ảnh hưởng dữ liệu. **Không biến timeout hoặc AS HTTP 5xx thành một negative cache entry giả “invalid token”**.

## 17. Timeout, retry, bulkhead và circuit breaker

Introspection là **network dependency trên đường xử lý API**, nên cần thiết kế khả năng chịu lỗi:

1. **Connect/read timeout hữu hạn**, nhỏ hơn hoặc tương thích API latency budget.
2. **Connection pool và concurrency limit** để không tăng số request chờ AS vô hạn.
3. **Retry/backoff rất thận trọng:** nhiều RS cùng retry có thể gây thác lũ tải khi AS đang gặp sự cố; tránh retry vô hạn.
4. **Circuit breaker/bulkhead** giới hạn tác động từ AS outage sang toàn API.
5. **Rate limit token probing** để attacker không ép AS phải introspect hàng nghìn chuỗi ngẫu nhiên.
6. **Circuit-open fallback:** chỉ dùng cache còn hạn hợp lệ theo policy hoặc **từ chối**, không suy token active.
7. **Observe metrics** latency, 2xx/4xx/5xx, errors/cache hit với label cardinality hữu hạn, không gồm raw token.

### Không che lỗi phụ thuộc

```text
AS returns 401 for RS credential:
    -> CONFIGURATION / AUTHENTICATION TO AS FAILURE
    -> do not return principal

AS returns 200 {"active":false}:
    -> TOKEN INACTIVE / UNKNOWN
    -> do not return principal

AS timeout:
    -> NO TRUSTED VALIDATION RESULT
    -> do not return principal, unless valid permitted cache applies
```

**Fail closed** là **không cấp quyền khi thiếu bằng chứng xác thực cần thiết**, không có nghĩa luôn trả HTTP 401. Một API có thể trả 503 cho AS unavailable, nhưng phải thiết kế exception mapping và test theo Spring Security version thực tế.

### Gợi ý kiểm SLO

Đo thời gian introspection ở phân vị p50/p95/p99, số lượng calls mỗi API request, concurrency, cache age và thời gian **revoke commit → RS bắt đầu từ chối**. Nếu AS timeout làm cạn thread Servlet, tăng số thread không phải giải pháp lâu dài; cần giới hạn thời gian chờ và bảo vệ dependency.

## 18. Nhiều AS, tenant và API Gateway

Hệ thống có thể có nhiều AS/issuer hoặc gateway phục vụ nhiều backend. Không nên dùng URL introspection do Client cung cấp trực tiếp:

```text
Client sends:
    Authorization: Bearer A
    X-Introspection-Url: https://attacker.example/introspect

SAI:
    RS introspects A at X-Introspection-Url
    -> raw token A có thể bị tiết lộ cho attacker
```

### Kiến trúc đáng tin

- **Issuer/tenant routing** dựa vào cấu hình nội bộ, tên miền API/route đáng tin hoặc token context đã được AS xác minh, **không tin raw opaque token tự khai issuer**.
- Dùng **introspector per-AS** với credential riêng; không gửi credential của AS A tới AS B.
- Kiểm audience đúng **API đích**, không chỉ hostname gateway.
- AS phải **phân quyền introspection caller**; RS A không được tự do truy vấn metadata nhạy cảm của token RS B.
- Gateway kiểm token/binding theo route và chuyển identity context nội bộ qua kênh được xác thực; backend không tin `X-Verified-Subject` do Internet tự gửi.

### Ví dụ token sai audience

```json
{
  "active": true,
  "scope": "payments:read",
  "aud": ["api://payments"]
}
```

`orders-api` phải **từ chối**, dù AS trả `active:true`. Đây là **lỗi authorization boundary**, không thể giải quyết bằng cách chỉ tăng tần suất gọi introspection.

### Trường hợp token có nhiều audience

AS có thể phát token được phép dùng ở nhiều RS, nhưng cần cân nhắc **metadata disclosure**, cross-service correlation và scope policy. Với yêu cầu isolation mạnh, cân nhắc token audience hẹp hoặc token exchange theo chính sách AS; không lấy multi-audience làm lý do bỏ authorization per-route.

## 19. Sender binding và replay: kiểm gì sau introspection?

Một token DPoP-bound hoặc mTLS-bound có thể vẫn là **opaque string**. AS trả metadata binding qua profile được hỗ trợ:

```json
{
  "active": true,
  "aud": ["api://orders"],
  "scope": "orders:read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT_DEMO"
  }
}
```

**`active:true` và `cnf.jkt` không tự chứng minh người trình request nắm private key.** Với **DPoP (RFC 9449)**, RS cần kiểm JWT proof gắn request (`htm`, `htu`, `iat`, `ath`, `jti`/nonce), chữ ký và thumbprint key khớp `cnf.jkt`. Với mTLS-bound token **RFC 8705**, RS so thumbprint chứng chỉ TLS đã xác thực với `cnf["x5t#S256"]`.

**Spring opaque Bearer pipeline mặc định không được coi là DPoP/mTLS validator đầy đủ**. Nếu route yêu cầu sender-constrained token, phải bổ sung middleware/adapter kiểm proof/chứng chỉ theo profile tương ứng và **không downgrade token bound thành Bearer** khi thiếu bằng chứng.

### Bearer replay dù introspection đúng

```text
Client uses token A legitimately -> introspection active=true
Attacker steals same Bearer token A -> introspection active=true again
```

AS vẫn có thể công nhận token active; introspection không xác định chủ thể nào đang giữ chuỗi Bearer. Scope hẹp, audience exact, TTL ngắn, revocation và sender binding là các lớp độc lập giảm rủi ro.

## 20. Unit test introspector bằng fake delegate

Để kiểm **logic nghiệp vụ quanh introspection**, có thể tạo một fake `OpaqueTokenIntrospector` trong JUnit. Không cần gọi AS thật cho unit test decorator.

### Tạo fake principal hợp lệ

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class IntrospectionDelegationTest {
    @Test
    void returnsVerifiedSubjectAndScope() {
        OpaqueTokenIntrospector fake = token -> {
            assertEquals("opa_TEST_TOKEN", token);
            return new DefaultOAuth2AuthenticatedPrincipal(
                    "user-123",
                    Map.of(
                        "sub", "user-123",
                        "aud", List.of("api://orders"),
                        "scope", "orders:read"),
                    List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
        };

        var principal = fake.introspect("opa_TEST_TOKEN");
        assertEquals("user-123", principal.getAttribute("sub"));
        assertTrue(principal.getAuthorities().stream()
                .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority())));
    }
}
```

**Fake trên tự tạo principal**, không chứng minh AS có thể xác thực một token như vậy. Nó chỉ kiểm **Java API contract và logic**. Test tích hợp phải dùng mock HTTP AS hoặc AS test thật.

### Test decorator từ chối sai audience

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceDecoratorTest {
    @Test
    void deniesTokenIntendedForAnotherResource() {
        OpaqueTokenIntrospector fake = token ->
                new DefaultOAuth2AuthenticatedPrincipal(
                    "user-123",
                    Map.of("sub", "user-123", "aud", List.of("api://payments")),
                    List.of());

        var checked = new AudienceCheckingIntrospector(
                fake, "api://orders");

        assertThrows(BadOpaqueTokenException.class, () ->
                checked.introspect("opa_TEST_PAYMENTS_TOKEN"));
    }
}
```

Đoạn test này giả định `AudienceCheckingIntrospector` ở mục 11 đã có trong source. Không dùng token production làm fixture và không log raw token khi assert thất bại.

## 21. Integration test: fake AS trả HTTP introspection

Unit test fake introspector chưa kiểm:

- URL/method/request body thật mà Spring gửi đến AS.
- Xác thực RS bằng Basic/mTLS hay cơ chế AS yêu cầu.
- JSON parsing, types và mapping scope.
- Timeout/TLS/HTTP error handling.
- Spring Servlet filter, `SecurityContext` và HTTP 401/403.

Vì vậy cần integration test với mock HTTP server/WireMock hoặc AS test instance. **Không cần đánh vào AS production** để tạo lỗi giả.

### Ví dụ hợp đồng HTTP cần assert

```text
Incoming RS request:
    GET /orders/42
    Authorization: Bearer opa_CANARY_VALID

Outgoing AS request:
    POST /oauth2/introspect
    Authorization: Basic <test-rs-credential>
    Content-Type: application/x-www-form-urlencoded
    body contains token=opa_CANARY_VALID

Mock AS response:
    HTTP 200
    {"active":true,"scope":"orders:read","aud":["api://orders"]}

Expected:
    Authentication created
    SCOPE_orders:read present
    route authorization reaches business check
```

Khi test **các metadata do AS trả**, cũng kiểm `scope` dạng string, `aud` dạng string và collection, `exp` ở ranh giới thời gian, subject pseudonym và absence của username nếu hợp đồng privacy yêu cầu.

### Test HTTP invalid token

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Kỳ vọng RS **không cấp quyền** và thường trả 401 với Bearer challenge theo cấu hình. AS HTTP 200 là **success của request introspection**, không phải success của credential.

### Test HTTP errors

Giả lập 401, 429, 503, slow response, connection reset và malformed JSON ở AS. Ở mọi trường hợp **không có cache hợp lệ**, API protected không được trả dữ liệu. Phân loại mã HTTP cần theo exception handlers **thật** của ứng dụng, không assert dựa vào giả định Spring mặc định luôn trả 503.

## 22. Ma trận kiểm thử đầy đủ

| Nhóm | Test case | Kỳ vọng |
|---|---|---|
| **HTTP request** | AS nhận POST form-encoded có `token` đúng. | RS không gửi raw token qua URL/GET. |
| **RS credential** | Credential introspection hợp lệ. | AS xử lý request theo quyền RS. |
| **RS credential sai** | AS HTTP 401/403. | Không tạo authenticated principal; phát hiện lỗi cấu hình. |
| **Token active** | Response `active:true` với metadata đúng. | Spring tạo principal/authorities; tiếp tục authorization. |
| **Token inactive** | `active:false`. | Từ chối access token; không trả metadata nhạy cảm. |
| **Schema** | `active="true"` dạng string. | Không ép thành Boolean rồi cấp quyền. |
| **Token type hint** | Có hoặc không có `token_type_hint` theo client cấu hình. | AS vẫn xử lý hint đúng RFC, RS không coi hint là xác thực. |
| **Scope** | `scope="orders:read orders:write"`. | Authorities tương ứng `SCOPE_orders:read`/`SCOPE_orders:write`. |
| **Scope thiếu** | POST đòi `orders:write` nhưng token chỉ có `orders:read`. | Từ chối, thường 403, không side effect. |
| **Audience đúng** | `aud=api://orders`. | Có thể đi tiếp nếu mọi điều kiện khác đạt. |
| **Audience sai** | `aud=api://payments`. | Từ chối dù `active:true`. |
| **Audience thiếu** | RS yêu cầu aud nhưng AS không trả. | Fail closed theo hợp đồng, không tự suy từ `client_id`. |
| **Tenant** | Token tenant A gọi API tenant B. | Không truy cập dữ liệu tenant khác. |
| **Subject/ownership** | Token có scope đọc nhưng object thuộc chủ thể khác. | Object authorization từ chối. |
| **Expired** | `exp` quá hạn hoặc AS trả inactive. | Từ chối dù record Token Store còn tồn tại. |
| **Revoked** | AS commit revoke, RS introspect lại. | Nhận `active:false` sau cửa sổ cache policy. |
| **Cache stale** | Positive cache vượt `exp`/allowed TTL. | Không sử dụng để cấp quyền. |
| **AS no-store** | Response `Cache-Control: no-store`. | Không tạo cache vi phạm chỉ thị. |
| **AS outage** | Timeout/5xx, không có cache hợp lệ. | Fail closed, không cấp quyền. |
| **AS return malformed JSON** | Thiếu `active` hoặc sai kiểu. | Không tạo Authentication thành công. |
| **Multi-AS** | Token/issuer của AS A đi qua introspector AS B. | Không lộ token sai đích, không cấp quyền trái policy. |
| **Token binding** | DPoP/mTLS-bound token thiếu proof/cert. | Route bắt buộc binding từ chối. |
| **Privacy** | Introspection không trả username. | RS vẫn kiểm scope/subject alias đủ quyền; không log raw token. |
| **Replay** | Attacker có raw Bearer token đang active. | Threat model nhận diện hạn chế của introspection; mitigation riêng. |
| **Performance** | Nhiều request đồng thời hoặc token guessing. | Rate limit/bulkhead và metrics; không làm AS cạn tài nguyên. |

### Kiểm thời gian bằng fake clock

```text
T0: token active, exp=T0+600
T1: introspection active=true, cache until T1+TTL
T2: AS revoke token
T3: cache hit có thể còn dùng theo policy
T4: TTL/invalidation hội tụ, introspect lại -> active=false
T5: RS phải từ chối
```

Đo **revocation commit → RS denial** thực tế ở nhiều node/region; không chỉ kiểm AS trả `active:false` trong test đơn lẻ. Không dùng `sleep` để suy ra chính xác boundary khi có thể tiêm fake clock và điều khiển cache.

## 23. Các lỗi thiết kế thường gặp

| Anti-pattern | Tác hại | Cách khắc phục |
|---|---|---|
| Đưa raw token vào query của introspection GET. | Token lộ qua URL/log/history. | POST form body + HTTPS, redact body/log. |
| Dùng Client bearer token làm mật khẩu RS gọi introspection. | Nhầm trust boundary và có thể lộ token. | RS có credential riêng được AS phân quyền. |
| Tin HTTP 200 mà không kiểm `active`. | Token inactive vẫn có thể được cấp quyền. | Kiểm Boolean `active:true`. |
| Ép `active="true"` string thành hợp lệ. | Lỗi schema dẫn tới xác thực sai. | Strict validation. |
| Coi `token_type_hint` là kết quả kiểm token. | Bị đánh lừa bởi loại token tự khai. | AS lookup thật và policy token kind. |
| Cấu hình introspection URI từ header Client. | SSRF, gửi raw token sang server attacker. | URI/issuer allowlist nội bộ đáng tin. |
| Chỉ kiểm scope, bỏ audience/tenant. | Token đúng nhưng dùng sai API. | Exact audience và tenant checks. |
| Chỉ kiểm `active:true` rồi đọc mọi object. | BOLA/IDOR. | Object-level authorization. |
| Bắt mọi exception rồi trả principal thành công. | **Fail open** khi AS outage. | Không cấp quyền nếu thiếu bằng chứng. |
| Trả 401 “token expired” cho mọi AS 5xx. | Che lỗi dependency và gây login/refresh storm. | Phân loại lỗi theo API contract. |
| Cache `active:true` vượt `exp` hoặc `no-store`. | Token expired/revoked còn được dùng. | TTL/invalidation và đo SLA. |
| Cache metadata không phân biệt AS/tenant/RS. | Cross-tenant/cross-resource privilege. | Namespaced cache key/trust context. |
| Ghi `Authorization`/request body introspection vào log. | Rò bearer token và credential RS. | Redaction + audit reference an toàn. |
| Tự đọc `sub` như username/email cố định. | Vi phạm privacy, sai principal mapping. | Pseudonymous subject và contract có thẩm quyền. |
| Nghĩ `cnf.jkt` tự kiểm DPoP proof. | Sender-bound token bị downgrade. | DPoP/mTLS middleware ở RS/gateway. |
| Tạo hai introspector bean không rõ bean nào được dùng. | Security filter chain có thể dùng sai AS/policy. | Explicit bean/qualifier và integration test. |
| Dùng RestClient introspector 7.1 trên Spring Security 7.0. | Lỗi class not found/compile. | Đối chiếu version Javadoc, dùng Spring introspector. |
| Trộn Servlet `OpaqueTokenIntrospector` với WebFlux. | Sai reactive API, dễ blocking. | `ReactiveOpaqueTokenIntrospector` đúng stack. |
| Chỉ unit test fake principal, không test HTTP AS. | Bỏ lỗi form/credential/timeout/schema. | Integration tests với fake AS. |

## 24. Checklist đưa vào production và câu hỏi tự kiểm tra

1. **Chọn đúng stack và version**: Servlet `OpaqueTokenIntrospector`; Spring builder 6.5+, RestClient introspector 7.1+.
2. **Xác định AS/issuer đáng tin** và introspection URI HTTPS; không cho Client tùy chọn endpoint.
3. **RS có credential introspection riêng**, được AS xác thực và phân quyền xem token/audience.
4. **HTTP POST `application/x-www-form-urlencoded` có `token`**, không đưa credential vào URL.
5. **Kiểm strict response**: `active` Boolean, metadata theo hợp đồng; HTTP 200 có thể đi với inactive.
6. **Cấu hình Spring Resource Server đúng** và xác nhận filter chain/provider/introspector được gọi khi nhận Bearer header.
7. **Dùng authorities từ scope chính xác**, không dùng substring; còn kiểm business/object authorization.
8. **Kiểm audience/tenant/issuer** theo route/RS đích, từ chối token active nhưng sai tài nguyên.
9. **Phân biệt lỗi token và lỗi AS**, mọi trường hợp chưa xác minh được phải fail closed.
10. **Timeout, circuit breaker/rate limit và cache policy** theo SLO; không cho cache vượt `exp` hoặc vi phạm `no-store`.
11. **Đo SLA revocation end-to-end**, bao gồm cache/replica/node/region.
12. **Không log token, Basic credential và PII**; hạn chế metadata response theo quyền RS.
13. **Kiểm DPoP/mTLS riêng khi token bound**, không fallback Bearer.
14. **Có unit + HTTP integration + fault-injection tests**, bao phủ active/inactive, schema, audience, scope, expired/revoked, AS outage và ownership.

### Câu hỏi ôn tập

**1. Nếu introspection HTTP 200 nhưng body là `{"active":false}` thì RS có được cho phép request?**  
Không. HTTP 200 chỉ nói request introspection được xử lý đúng giao thức; token được AS công nhận hay không do `active` quyết định.

**2. `OpaqueTokenIntrospector.introspect(String)` trả gì khi thành công?**  
Một `OAuth2AuthenticatedPrincipal` với thuộc tính/authorities của token đã được xác minh; không chỉ trả Boolean.

**3. RS cần xác thực với AS bằng gì?**  
Bằng credential hoặc cơ chế được AS chấp nhận và phân quyền **riêng cho introspection**; không lấy access token của người dùng làm client secret RS.

**4. Vì sao `active:true` chưa đủ cho `GET /orders/42`?**  
Token có thể sai audience, thiếu scope, sai tenant hoặc subject không sở hữu đơn hàng. Authentication và authorization phải tách riêng.

**5. Khi AS timeout, có nên dùng last-known-principal đã hết cache TTL?**  
Không. Nếu không có kết quả xác minh hợp lệ còn trong TTL/chính sách, phải fail closed.

**6. DPoP-bound opaque token có cần kiểm thêm ngoài introspection?**  
Có. Phải kiểm proof JWT, key binding, request binding và anti-replay; chỉ thấy `cnf.jkt` trong metadata không chứng minh sender possession.

**7. Spring Security 7.0 có thể dùng `RestClientOpaqueTokenIntrospector` không?**  
Không. Class đó có từ **7.1**. Ở 7.0/6.5 có thể dùng `SpringOpaqueTokenIntrospector` theo API tương ứng.

### Ghi nhớ

**`OpaqueTokenIntrospector` là cầu nối tin cậy giữa Resource Server và trạng thái token của Authorization Server.** Nó gửi token bằng **HTTP POST form-encoded qua TLS**, với **credential riêng của RS**, kiểm response có **`active:true`** và chuyển metadata thành **`OAuth2AuthenticatedPrincipal`** cho Spring Security. Để một API an toàn, phải còn **exact audience/scope, quyền đối tượng, expiration/revocation, cache freshness, resilience/fail-closed, privacy và sender binding khi cần**. Introspection trả lời **token có hợp lệ theo AS không**, chứ không tự chứng minh **ai đang trình một Bearer token bị đánh cắp**.

### Tài liệu tiêu chuẩn và tham khảo chính thức

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [Spring Security — OAuth 2.0 Resource Server Opaque Token (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector.Builder](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.Builder.html)
- [Spring Security API — RestClientOpaqueTokenIntrospector (7.1+)](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/RestClientOpaqueTokenIntrospector.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
