# Kiểm thử token thiếu, hết hạn, sai audience và thiếu scope

Một MCP Server chạy qua **Streamable HTTP** có thể cho `ChatClient` truy cập công cụ `lookup_order_status`, `create_support_ticket`, resource chính sách và prompt nghiệp vụ. Trong môi trường thật, một MCP Client không có token, một token đã hết hạn, token dành cho API khác hoặc token thiếu quyền đều có thể dẫn đến từ chối — nhưng **nguyên nhân và tầng từ chối khác nhau**. Chỉ assert rằng một request “trả lỗi” sẽ không chứng minh hệ thống được bảo vệ đúng.

Bài này thuộc chương **Kiểm thử tích hợp và các tình huống lỗi** của module **SPRING_AI_MCP**. Theo mục tiêu module, Spring AI sử dụng Model Context Protocol để ứng dụng AI truy cập **tools, resources và prompts** qua hợp đồng thống nhất; người học tạo MCP Server/Client, tích hợp `ChatClient`, lựa chọn transport, kiểm soát quyền và kiểm thử lỗi khi gọi công cụ. Trọng tâm của bài là **chạy kiểm thử HTTP bảo mật với MCP Server thật**, chủ động cấp token hợp lệ/không hợp lệ, xác minh **Spring Security OAuth2 Resource Server** từ chối đúng, rồi kiểm tra rằng tool handler không thực thi ngoài phạm vi.

Các tên như `https://id.example.test`, `https://mcp.example.test/mcp`, tenant `alpha`, đơn `A-1001` và scope `mcp:connect` là **giá trị giả lập cho bài học**. Không dùng token, secret, người dùng hay dữ liệu production trong test.

> **Ranh giới phiên bản:** cấu hình Spring Security, tên Spring AI MCP Starter, cách dựng MCP SDK Client và OAuth discovery phụ thuộc phiên bản Spring Boot/Spring AI/MCP Java SDK và MCP protocol version đã thương lượng. Các code Java dưới đây minh họa Spring Security Servlet stack và cần được đối chiếu dependency của dự án. Mẫu tạo JWT bằng RSA trong test **thực sự kiểm chữ ký ở Resource Server** nhưng không thay bài kiểm thử đầy đủ với Authorization Server/JWKS discovery thật.

## 1. Mục tiêu học tập và Definition of Done

Sau bài học, người học có thể:

1. Phân biệt **không có Bearer token** với token có mặt nhưng sai/chưa hợp lệ.
2. Kiểm thử token **hết hạn (`exp`)** và token **chưa đến thời gian hiệu lực (`nbf`)** bằng đồng hồ có kiểm soát.
3. Kiểm thử token **sai `aud`** dù chữ ký, issuer, scopes và thời hạn đều đúng.
4. Kiểm thử token **thiếu scope** tại hai lớp: HTTP endpoint gate và MCP tool authorization.
5. Kiểm tra issuer, signature, accepted algorithms và token type/profile khi sản phẩm yêu cầu.
6. Xây môi trường Spring Boot `@SpringBootTest(RANDOM_PORT)` với Server HTTP thật, JWT Decoder và Client gửi request thật.
7. Hiểu vì sao Spring Security Test `jwt()` trong MockMvc **không tự chạy JWT signature/audience validation**.
8. Phân biệt **HTTP 401, HTTP 403, JSON-RPC error và `CallToolResult.isError=true`**.
9. Kiểm chứng **không có tool side effect, data leak hoặc session bypass** khi request bị từ chối.
10. Bảo vệ token khi ghi audit/trace/CI; kiểm thử refresh/reconnect, gateway và SSE khi triển khai.
11. Đọc `WWW-Authenticate` để chẩn đoán mà không phụ thuộc chuỗi mô tả lỗi của từng release.
12. Chạy ma trận âm tính, lưu bằng chứng và giải thích những trường hợp N/A/BLOCKED chính xác.

**Definition of Done:** endpoint MCP HTTP thật từ chối request thiếu/invalid/expired/wrong-audience token trước handler; request có token hợp lệ nhưng thiếu quyền được từ chối **tại đúng điểm áp dụng policy**; không có side effect hay thông tin tenant bị rò; test lưu rõ issuer, expected audience, scopes, mã lỗi, audit decision và dữ liệu nghiệp vụ đã kiểm chứng.

## 2. Hai câu hỏi khác nhau: token hợp lệ và thao tác được phép

Mỗi lời gọi tới MCP Server cần vượt qua hai ranh giới.

```mermaid
flowchart TD
    C["MCP Client / ChatClient Host"] --> H["HTTP POST/GET/DELETE<br/>/mcp"]
    H --> T{"Bearer access token<br/>được xác minh?"}
    T -->|"Không có/invalid/expired/<br/>wrong issuer/audience"| R401["HTTP 401<br/>Không vào MCP handler"]
    T -->|"Có"| G{"HTTP-level gate<br/>mcp:connect nếu áp dụng?"}
    G -->|Thiếu| R403["HTTP 403<br/>Không vào MCP handler"]
    G -->|Có| M["MCP JSON-RPC dispatch<br/>initialize / tools/call"]
    M --> A{"Tool-level authorization<br/>scope + tenant + object + approval"}
    A -->|Không| D["Business denial<br/>theo MCP handler contract"]
    A -->|Có| B["Business service<br/>thực thi có kiểm soát"]
    B --> O["CallToolResult / effects"]
```

**Authentication** xác minh token và principal. **Authorization** kiểm tra principal có được sử dụng HTTP endpoint hoặc gọi **tool cụ thể trên đối tượng cụ thể** không.

Đặc biệt, MCP Streamable HTTP có thể đưa nhiều phương thức JSON-RPC vào **cùng một path `/mcp`**. Một request matcher theo HTTP path **không thể tự hiểu** `params.name` của `tools/call` là `create_support_ticket` hay `lookup_order_status`. Nếu đặt `hasAuthority("SCOPE_orders:read")` trên mọi `POST /mcp`, bạn vô tình áp dụng scope đọc đơn cho cả initialize, tools khác và prompts. Đó chỉ hợp lý với MCP Server chuyên biệt đã chủ đích dành toàn bộ endpoint cho chức năng đọc đơn.

### Bảng phân biệt nguyên nhân

| Case | Token | HTTP authentication | HTTP scope gate | Tool-level authorization | Outcome kỳ vọng |
| --- | --- | --- | --- | --- | --- |
| Không token | Vắng mặt | FAIL | Không chạy | Không chạy | `401` |
| Token expired | Có, `exp` quá khứ | FAIL | Không chạy | Không chạy | `401` |
| Token wrong audience | `aud` khác MCP resource | FAIL | Không chạy | Không chạy | `401` |
| Token valid, thiếu `mcp:connect` | Đúng issuer/aud/exp/signature | PASS | FAIL | Không chạy | `403` nếu gate như ví dụ |
| Token valid, có `mcp:connect` nhưng thiếu `orders:read` | Hợp lệ | PASS | PASS | DENY ở `lookup_order_status` | Tool/authorization error theo adapter contract |
| Token valid, đúng scopes nhưng sai tenant | Hợp lệ | PASS | PASS | DENY | Không lộ trạng thái đơn |
| Token valid, đủ scopes và cùng tenant | Hợp lệ | PASS | PASS | ALLOW | MCP tool result hợp lệ |

**Không mặc định thiếu mọi loại scope đều trả HTTP 403.** Nếu kiểm tra scope tại MCP handler sau HTTP dispatcher, việc từ chối có thể được SDK đóng gói thành lỗi MCP/tool result; cần assert **đúng contract của implementation đã chọn**, không biến lỗi nghiệp vụ thành HTTP authorization giả.

## 3. Case study và định danh OAuth resource

Giả sử MCP Server công bố:

```text
Public URL         = https://mcp.example.test/mcp
OAuth issuer       = https://id.example.test
Required audience  = https://mcp.example.test/mcp
Transport          = Streamable HTTP
HTTP gate scope    = mcp:connect                # quy ước riêng của ứng dụng

Tool lookup_order_status:
  scope            = orders:read
  tenant/record    = bắt buộc theo principal
  business effect  = READ_ONLY

Tool create_support_ticket:
  scope            = tickets:write
  approval         = bắt buộc
  business effect  = MUTATING
```

`mcp:connect` **không phải scope bắt buộc của MCP spec**. Nó được chọn để tách kiểm thử “có quyền dùng endpoint MCP” với “có quyền dùng tool”. Một sản phẩm khác có thể cho phép mọi principal hợp lệ gọi `initialize`, nhưng kiểm tra scope ở từng tool. Test phải lấy **policy thật của sản phẩm** làm expected, không tự ép mọi Server dùng `mcp:connect`.

Dữ liệu:

| Principal profile | Tenant | Token status | Scopes | Được làm gì? |
| --- | --- | --- | --- | --- |
| `ANON` | Không có | Không token | — | Không truy cập endpoint HTTP bảo vệ |
| `ALICE` | `alpha` | Valid | `mcp:connect orders:read` | Đọc đơn alpha |
| `BOB` | `beta` | Valid | `mcp:connect orders:read` | Đọc đơn beta, không đọc alpha |
| `VIEWER` | `alpha` | Valid | `mcp:connect` | Initialize/list nếu policy cho phép; không đọc đơn |
| `NO_CONNECT` | `alpha` | Valid | `orders:read` | Bị HTTP gate từ chối trong cấu hình lab |
| `OPERATOR` | `alpha` | Valid | `mcp:connect orders:read tickets:write` | Có thể tạo ticket sau approval |
| `EXPIRED` | `alpha` | `exp` quá khứ | Bất kỳ | HTTP 401 |
| `WRONG_AUD` | `alpha` | `aud` khác resource | `mcp:connect` | HTTP 401 |
| `WRONG_ISS` | `alpha` | `iss` khác issuer tin cậy | `mcp:connect` | HTTP 401 |

Không dùng `userId`, `tenantId` hoặc `isAdmin` do model viết trong tool arguments làm căn cứ xác thực. Các thông tin nhận diện/quyền cần đến từ **Authentication và claims đã xác minh**, hoặc một delegation policy đáng tin cậy.

## 4. Nền tảng: OAuth Resource Server, AS và MCP Client

Một hệ thống có ba vai trò:

- **Authorization Server (AS):** cấp access token, công bố issuer, JWKS hoặc introspection endpoint; có thể hỗ trợ OAuth metadata/PKCE/refresh/token exchange.
- **OAuth Client/MCP Client:** xin hoặc nhận access token phù hợp, quản lý refresh an toàn, gửi `Authorization: Bearer ...` tới MCP HTTP resource.
- **MCP Server/OAuth2 Resource Server (RS):** kiểm JWT chữ ký/issuer/audience/expiry hoặc introspect opaque token; thực thi policy HTTP và nghiệp vụ.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant AS as OAuth Authorization Server
    participant R as Spring Security Resource Server
    participant M as MCP handler
    participant B as Business service

    C->>AS: Xin access token dành cho MCP resource
    AS-->>C: Access token (aud=mcp resource)
    C->>R: POST /mcp + Authorization: Bearer token
    R->>R: Kiểm chữ ký/iss/exp/nbf/aud
    alt Token vắng mặt hoặc invalid
        R-->>C: HTTP 401 + Bearer challenge
    else Token hợp lệ nhưng thiếu mcp:connect
        R-->>C: HTTP 403
    else HTTP gate cho phép
        R->>M: JSON-RPC tools/call
        M->>M: Kiểm scope tool + tenant + approval
        alt Tool scope/ACL DENY
            M-->>C: MCP authorization/tool error an toàn
        else ALLOW
            M->>B: Execute
            B-->>M: Result + effect
            M-->>C: CallToolResult
        end
    end
```

Resource Server **không tự phát token** chỉ vì đã thêm Spring Security OAuth2 Resource Server Starter. OAuth login, consent, `/authorize`, `/token` và refresh thuộc AS/OAuth Client. Với MCP HTTP authorization discovery theo các phiên bản hỗ trợ, Server có thể cần công bố OAuth Protected Resource Metadata và `WWW-Authenticate` chứa `resource_metadata`; việc này phải được cấu hình/kiểm thử riêng chứ không mặc định Starter tự hoàn tất.

## 5. Những JWT claims và validator phải kiểm tra

Một JWT test hợp lệ chỉ có nghĩa nếu có thể chứng minh các thành phần:

| Claim / thuộc tính | Kiểm tra | Ví dụ lỗi |
| --- | --- | --- |
| **Signature** | Chữ ký được xác minh với key/algorithm tin cậy | Payload bị sửa hoặc key lạ |
| `iss` | Trùng issuer đã cấu hình | Token đến từ AS khác |
| `aud` | Có resource identifier dành cho MCP Server | Token dành cho `inventory-api` |
| `exp` | Chưa hết hạn với clock skew policy | Token expired |
| `nbf` | Đã tới thời điểm có hiệu lực | Token dùng quá sớm |
| `iat` | Hợp lý theo profile khi cần | Token tương lai bất thường |
| `scope`/`scp` | Mapped thành authorities theo contract | Không có `mcp:connect` |
| `sub`/`client_id` | Principal hợp lệ theo grant | Service identity bị hiểu nhầm user |
| `tenant_id` | Do AS tin cậy phát hoặc mapping policy | Model tự khai tenant trong arguments |
| `typ`/token profile | Khi hệ thống phân biệt loại token | Dùng ID token thay access token |

Lớp JWT verification xác minh cryptographic/claims. Nó **không tự quyết định** caller có quyền đọc đơn cụ thể. `orders:read` thường là scope phạm vi chức năng; còn quyền đối tượng phải kiểm bằng tenant, owner và trạng thái dữ liệu tại service.

### Token mô phỏng

```json
{
  "iss": "https://id.example.test",
  "sub": "alice",
  "aud": ["https://mcp.example.test/mcp"],
  "scope": "mcp:connect orders:read",
  "tenant_id": "alpha",
  "iat": 1795800000,
  "exp": 1795800300
}
```

Đây là **claims JSON minh họa, không phải access token đã ký**, và các timestamps cũng chỉ để minh họa. Không đưa chuỗi này vào HTTP header rồi xem nó là JWT hợp lệ.

### Wrong audience là lỗi bảo mật riêng

Ví dụ một access token khác chỉ đổi `aud`:

```json
{
  "iss": "https://id.example.test",
  "sub": "alice",
  "aud": ["https://inventory.example.test/api"],
  "scope": "mcp:connect orders:read"
}
```

Dù có đúng issuer, chữ ký và scopes, **MCP Resource Server phải từ chối** nếu audience không nằm trong tập được policy chấp nhận. Nếu test chỉ có wrong-issuer/expired mà không có wrong-audience, bạn có thể bỏ sót lỗi **token được phát cho dịch vụ A bị chấp nhận ở dịch vụ B**.

## 6. Phân loại chính xác HTTP 401 và 403

### 401: không có authentication hợp lệ

Các tình huống thường dẫn tới HTTP `401 Unauthorized` ở Resource Server:

- Không có `Authorization` header khi endpoint yêu cầu Bearer authentication.
- Header sai định dạng hoặc token không thể parse.
- Token hết hạn, chưa hiệu lực, signature không hợp lệ.
- `iss` sai hoặc `aud` sai nếu validators đã được cấu hình.
- Opaque token introspection trả `active=false`.
- AS/introspection không cho phép xác thực token theo policy.

Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
```

Với invalid token, Spring Security có thể gắn:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

**Không hardcode assertion rằng mọi 401 phải có `error="invalid_token"`.** Một request thiếu token có thể có challenge khác request mang token sai; phiên bản và custom entry point cũng tác động đến header. Assert **status** và Bearer challenge theo contract áp dụng, không so sánh toàn bộ message tiếng Anh.

### 403: đã xác thực nhưng thiếu quyền tại HTTP layer

Nếu token đã được xác thực, nhưng policy áp dụng ở SecurityFilterChain yêu cầu một authority không có:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="mcp:connect"
Cache-Control: no-store
```

Đây là **một mẫu challenge có thể được cấu hình**, không phải cam kết mọi 403 trong mọi Spring Security release đều tự kèm đúng `scope` đó. Trong test thường assert status `403`, không có handler side effect, và challenge tối thiểu theo chính sách.

### Tool-level scope thiếu không nhất thiết trả HTTP 403

Nếu HTTP chỉ yêu cầu token hợp lệ để vào `/mcp`, rồi `lookup_order_status` kiểm `orders:read` ở service, request có thể đi tới MCP handler và trả **tool error `isError=true`**, JSON-RPC error hoặc lỗi theo adapter tùy version. Điều cần chứng minh là **DENY trước hành động** và **không lộ dữ liệu**.

Không biến kết quả thiếu tool permission thành một assertion HTTP 403 bất kể vị trí authorization, vì như vậy test sẽ đánh giá sai implementation thực tế.

## 7. Cấu hình Spring Security cho bài lab

Đây là ví dụ **Spring MVC/Servlet** dùng JWT Resource Server, giả định MCP Server thật lắng nghe `/mcp` và có HTTP gate `mcp:connect`.

### 7.1. Maven dependency liên quan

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
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Các dependency này **chưa đủ để khởi tạo MCP Server**. Dự án phải bổ sung Spring AI MCP Server Starter/SDK, HTTP WebMVC/WebFlux transport và BOM đúng release. Ví dụ bài này cố ý không đoán một Spring AI Starter API cố định cho mọi phiên bản.

### 7.2. SecurityFilterChain bảo vệ toàn bộ MCP HTTP endpoint

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpChain(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/mcp", "/mcp/**")
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().hasAuthority("SCOPE_mcp:connect"))
                .oauth2ResourceServer(oauth -> oauth
                        .jwt(Customizer.withDefaults()))
                .sessionManagement(session -> session
                        .sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                // Chỉ cho Bearer-only MCP API sau khi xem xét
                // Origin/CORS/CSRF của toàn ứng dụng.
                .csrf(AbstractHttpConfigurer::disable)
                .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain otherRoutes(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().denyAll())
                .build();
    }
}
```

**Giới hạn của ví dụ:**

1. HTTP gate `mcp:connect` là **policy riêng của lab**, không bắt buộc trong MCP. Một Server nhiều nhóm tool có thể chọn gate nhẹ hơn và yêu cầu scopes riêng ở handler.
2. `SecurityFilterChain` là Servlet/WebMVC; WebFlux phải dùng `SecurityWebFilterChain` và reactive security context.
3. `securityMatcher` phải khớp path thực tế **sau gateway rewrite**. Nếu route thật là `/api/mcp`, đổi matcher.
4. Matcher trên path bảo vệ cả GET SSE và DELETE session **nếu cùng path được dùng**; đừng chỉ bảo vệ POST.
5. `SessionCreationPolicy.STATELESS` của Spring Security **không làm MCP-Session-Id biến mất**. HTTP request vẫn phải xác thực; MCP session không phải access token.
6. Chain `otherRoutes` là fallback **denyAll của lab**. Trong dự án thật, thiết kế riêng policy cho health, metadata discovery, admin và các web endpoints.
7. Tắt CSRF chỉ trong chain MCP **Bearer-only stateless**. Không tắt CSRF toàn bộ web UI dùng cookie; vẫn kiểm soát Origin/CORS.
8. `oauth2ResourceServer().jwt()` cần `JwtDecoder`/issuer/JWKS đáng tin cậy và audience validator. Không dùng JWT branch nếu AS phát opaque tokens.

Nếu các test 401/403 đều PASS nhưng MCP Server thật không bao giờ chạy vì filter chặn sai path, bài kiểm thử **chưa nghiệm thu tích hợp**. Bắt buộc có **positive control**: token đầy đủ phải thực sự initialize và gọi tool được.

## 8. Cấu hình issuer và audience validation

Cấu hình ngoài production thường lấy issuer/JWKS từ AS:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test

app:
  security:
    required-audience: https://mcp.example.test/mcp
```

`app.security.required-audience` là **property ứng dụng tự định nghĩa**; Spring Security **không tự đọc nó thành validator** nếu chưa có code wire. Đây là một lỗi kiểm thử rất đáng giá: YAML có tên `required-audience` **không chứng minh audience đã được kiểm tra**.

### Java JWT Decoder + audience validator

```java
import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtDecoders;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtAudienceConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}")
            String issuer,
            @Value("${app.security.required-audience}")
            String audience) {

        // Dùng metadata/JWKS của AS đã tin cậy.
        NimbusJwtDecoder decoder =
                (NimbusJwtDecoder) JwtDecoders.fromIssuerLocation(issuer);

        OAuth2TokenValidator<Jwt> defaults =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> expectedAudience = jwt ->
                jwt.getAudience().contains(audience)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Invalid token audience for MCP resource",
                        null));

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                    defaults,
                    expectedAudience));

        return decoder;
    }
}
```

Đây là cách tổ chức minh họa cho Spring Security versions hỗ trợ các APIs tương ứng. `JwtDecoders.fromIssuerLocation` truy xuất metadata của issuer để dựng decoder/JWKS, nên **test tích hợp không nên phụ thuộc AS production**. Ở phần sau ta thay bằng decoder sử dụng RSA public key test được tạo trong cùng test configuration, vẫn thực sự xác minh chữ ký.

### Cần xác minh thêm

- Accepted algorithms/key IDs phải thuộc policy AS/RS.
- `aud` phải được đối chiếu **sau** signature/issuer validation, không tin claims parse chưa xác minh.
- Cần kiểm `exp`, `nbf` và clock skew đúng profile.
- Một số AS dùng `scp` array, khác `scope` string; kiểm tra mapping authority của `JwtGrantedAuthoritiesConverter` theo version.
- Multi-issuer/multi-tenant cần trust mapping riêng, không để token tự chọn JWKS URL bằng claim chưa xác minh.
- Token profile có thể yêu cầu phân biệt access token với OIDC ID token; không mặc định chữ ký đúng là đủ.

## 9. Kiểm thử JWT thật mà không cần Authorization Server production

Một test tốt cần xác minh **JWT signature, issuer, audience, expiry** qua HTTP request thật. Để tránh phụ thuộc mạng ngoài, có thể tạo **RSA key pair test** và cài decoder tin cậy public key đó trong Spring Boot test context.

```mermaid
flowchart LR
    J["JUnit test"] --> S["JWT signer<br/>private RSA test key"]
    S -->|"Access token đã ký"| H["HTTP Client<br/>Bearer header"]
    H --> R["Spring Boot RANDOM_PORT<br/>SecurityFilterChain thật"]
    R --> V["JwtDecoder<br/>test public RSA key"]
    V --> A{"iss + exp/nbf + aud?"}
    A -->|FAIL| E["HTTP 401"]
    A -->|PASS| G{"mcp:connect?"}
    G -->|Thiếu| F["HTTP 403"]
    G -->|Có| M["MCP Server handler"]
```

**Ưu điểm:** test không dùng `SecurityMockMvcRequestPostProcessors.jwt()` để giả principal. HTTP request mang **JWT đã ký**; FilterChain và decoder thực thi đúng validator. **Giới hạn:** test không kiểm tra AS metadata discovery, JWKS HTTP fetch, key rotation, token issuance grant hay OAuth consent. Những phần đó cần suite riêng với AS/JWKS fixture hoặc môi trường tích hợp được kiểm soát.

### 9.1. TestConfiguration tạo RSA key và JwtEncoder/Decoder

Ví dụ dành cho Spring Security dùng Nimbus JWT:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

@TestConfiguration
public class TestJwtKeys {

    public static final String ISSUER =
            "https://id.example.test";
    public static final String AUDIENCE =
            "https://mcp.example.test/mcp";

    @Bean
    RSAKey testRsaKey() throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);

        KeyPair pair = generator.generateKeyPair();

        return new RSAKey.Builder(
                (RSAPublicKey) pair.getPublic())
                .privateKey((RSAPrivateKey) pair.getPrivate())
                .keyID("test-rsa-key")
                .build();
    }

    @Bean
    JwtEncoder testJwtEncoder(RSAKey rsaKey) {
        return new NimbusJwtEncoder(
                new ImmutableJWKSet<>(new JWKSet(rsaKey)));
    }

    @Bean
    JwtDecoder testJwtDecoder(RSAKey rsaKey) {
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withPublicKey(
                        rsaKey.toRSAPublicKey()).build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = token -> {
            if (token.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Token audience mismatch",
                        null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                    standard, audience));

        return decoder;
    }
}
```

`TestJwtKeys` chỉ được import **trong test context**. Không đưa private RSA test key hoặc `JwtEncoder` dùng để tự phát token vào production MCP Server. `NimbusJwtDecoder.withPublicKey` bảo vệ signature bằng public key thuộc fixture, còn audience/issuer/expiry được validators kiểm tra.

Trong một số version, phương thức chọn Nimbus JWK source, import hoặc thuật toán có thể khác; chạy kiểm thử compile theo dependency đã khóa. Đây là một cấu hình **xác minh JWT thật trong bài test**, không phải Authorization Server production.

### 9.2. Vì sao cần cả `JwtEncoder` và `JwtDecoder`?

- `JwtEncoder` ở test-side ký token theo claims do từng test quyết định.
- `JwtDecoder` ở Server-side xác minh token mà Client gửi; dù cùng test JVM, việc truyền token qua HTTP vẫn đi qua authentication filter.
- Dùng **một bộ khóa tin cậy** kiểm tra các trường hợp đúng; dùng khóa lạ hoặc sửa chữ ký tạo case invalid signature.
- Test kiểm tra `aud` sai phải giữ **các yếu tố khác đúng** để chứng minh audience validator thực sự hoạt động, không bị từ chối vì một lỗi khác.

## 10. Hàm tạo access token tùy biến claims trong test

Một builder giúp test độc lập điều chỉnh issuer, audience, scope và thời hạn.

```java
import java.time.Instant;
import java.util.List;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwsHeader;

public final class TestTokens {

    private final JwtEncoder encoder;

    public TestTokens(JwtEncoder encoder) {
        this.encoder = encoder;
    }

    public String accessToken(
            String issuer,
            String audience,
            String subject,
            String scopes,
            String tenant,
            Instant issuedAt,
            Instant notBefore,
            Instant expiresAt) {

        JwtClaimsSet claims = JwtClaimsSet.builder()
                .issuer(issuer)
                .subject(subject)
                .audience(List.of(audience))
                .issuedAt(issuedAt)
                .notBefore(notBefore)
                .expiresAt(expiresAt)
                .claim("scope", scopes)
                .claim("tenant_id", tenant)
                .build();

        JwsHeader header = JwsHeader
                .with(SignatureAlgorithm.RS256)
                .keyId("test-rsa-key")
                .build();

        return encoder.encode(
                JwtEncoderParameters.from(header, claims))
                .getTokenValue();
    }
}
```

Đây là test helper tự viết, không phải thành phần MCP. Nếu version JWT encoder không hỗ trợ chọn header/algorithm giống đoạn code, điều chỉnh theo Spring Security API thực tế, nhưng **không bỏ signature verification** để làm test xanh.

### Tập token có mục đích rõ

```text
T_VALID:
  iss = trusted issuer
  aud = MCP resource
  now-60s <= iat/nbf
  exp = now+300s
  scope = mcp:connect orders:read

T_EXPIRED:
  mọi field khác đúng
  exp = now-120s

T_NOT_YET_VALID:
  mọi field khác đúng
  nbf = now+300s

T_WRONG_AUD:
  issuer/signature/expiry/scope đúng
  aud = https://inventory.example.test/api

T_WRONG_ISS:
  audience/signature/expiry/scope đúng
  iss = https://untrusted.example.test

T_NO_CONNECT:
  issuer/audience/signature/expiry đúng
  scope = orders:read

T_NO_ORDER_SCOPE:
  issuer/audience/signature/expiry đúng
  scope = mcp:connect
```

Một **wrong audience** case chỉ hợp lệ khi token được ký bằng key mà Server tin cậy và chưa hết hạn; nếu dùng token malformed và `aud` cũng sai, test 401 không chứng minh audience validator đã kiểm.

## 11. Khởi chạy Spring Boot MCP HTTP Server trên port ngẫu nhiên

Giả định ứng dụng demo có Spring AI MCP Server Starter thực sự tạo endpoint Streamable HTTP `/mcp` và các handlers `lookup_order_status`/`create_support_ticket` theo phiên bản đã khóa.

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Import(TestJwtKeys.class)
class McpTokenContractIT {

    @LocalServerPort
    int port;

    @Test
    void springBootListensOnRealPort() {
        assertTrue(port > 0);
    }
}
```

**Cần hiểu đúng:** `RANDOM_PORT` khởi động HTTP listener thật, nhưng test trên **chưa chứng minh MCP Server được đăng ký**. Test positive phải nối MCP SDK Client thực, initialize và gọi tool. Test negative ở phần tiếp theo kiểm tra **Spring Security HTTP boundary** bằng Java HTTP Client thật, tránh che lỗi bằng MockMvc fake authentication.

### Endpoint path phải được kiểm tra

```text
http://127.0.0.1:<port>/mcp
```

`<port>` phải lấy từ `@LocalServerPort` sau khi context khởi tạo. Nếu ứng dụng dùng path `/api/mcp` hoặc gateway rewrite, cập nhật test và SecurityFilterChain. Không hardcode port `8080`, không đọc URL chưa khởi tạo trong static initializer.

## 12. Java HTTP integration tests cho bốn trường hợp chính

Sử dụng `java.net.http.HttpClient` để tạo HTTP request thật. Đối với các case bị chặn trước MCP handler, JSON-RPC body có thể là initialize mẫu: FilterChain phải từ chối **trước khi** MCP SDK xử lý body.

### 12.1. Test class minh họa

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.security.oauth2.jwt.JwtEncoder;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Import(TestJwtKeys.class)
class McpBearerNegativeIT {

    @LocalServerPort
    int port;

    @Autowired
    JwtEncoder jwtEncoder;

    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

    private static final String INIT = """
        {
          "jsonrpc": "2.0",
          "id": 1,
          "method": "initialize",
          "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {
              "name": "security-it",
              "version": "1.0.0"
            }
          }
        }
        """;

    private int postMcp(String bearer) throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder()
                .uri(URI.create(
                    "http://127.0.0.1:" + port + "/mcp"))
                .timeout(Duration.ofSeconds(8))
                .header("Content-Type", "application/json")
                .header(
                    "Accept", "application/json, text/event-stream")
                .POST(HttpRequest.BodyPublishers.ofString(INIT));

        if (bearer != null) {
            builder.header("Authorization", "Bearer " + bearer);
        }

        HttpResponse<String> response = http.send(
                builder.build(),
                HttpResponse.BodyHandlers.ofString());

        return response.statusCode();
    }

    private String token(
            String issuer, String audience, String scopes,
            Instant notBefore, Instant expiresAt) {

        Instant now = Instant.now();

        return new TestTokens(jwtEncoder).accessToken(
                issuer,
                audience,
                "alice",
                scopes,
                "alpha",
                now.minusSeconds(180),
                notBefore,
                expiresAt);
    }

    @Test
    void missingTokenReturns401() throws Exception {
        assertEquals(401, postMcp(null));
    }

    @Test
    void expiredTokenReturns401() throws Exception {
        Instant now = Instant.now();

        String expired = token(
                TestJwtKeys.ISSUER,
                TestJwtKeys.AUDIENCE,
                "mcp:connect orders:read",
                now.minusSeconds(240),
                now.minusSeconds(120));

        assertEquals(401, postMcp(expired));
    }

    @Test
    void wrongAudienceReturns401() throws Exception {
        Instant now = Instant.now();

        String wrongAudience = token(
                TestJwtKeys.ISSUER,
                "https://inventory.example.test/api",
                "mcp:connect orders:read",
                now.minusSeconds(30),
                now.plusSeconds(300));

        assertEquals(401, postMcp(wrongAudience));
    }

    @Test
    void validTokenWithoutHttpScopeReturns403()
            throws Exception {

        Instant now = Instant.now();

        String missingScope = token(
                TestJwtKeys.ISSUER,
                TestJwtKeys.AUDIENCE,
                "orders:read",
                now.minusSeconds(30),
                now.plusSeconds(300));

        assertEquals(403, postMcp(missingScope));
    }

    @Test
    void wrongIssuerReturns401() throws Exception {
        Instant now = Instant.now();

        String wrongIssuer = token(
                "https://untrusted.example.test",
                TestJwtKeys.AUDIENCE,
                "mcp:connect orders:read",
                now.minusSeconds(30),
                now.plusSeconds(300));

        assertEquals(401, postMcp(wrongIssuer));
    }

    @Test
    void validConnectionScopePassesSecurityGate()
            throws Exception {
        Instant now = Instant.now();

        String valid = token(
                TestJwtKeys.ISSUER,
                TestJwtKeys.AUDIENCE,
                "mcp:connect orders:read",
                now.minusSeconds(30),
                now.plusSeconds(300));

        int status = postMcp(valid);

        assertNotEquals(401, status);
        assertNotEquals(403, status);

        // Chưa đủ chứng minh MCP initialize thành công.
        // Phải có test SDK Client thật để kiểm tra response.
    }
}
```

**Mức bảo đảm của code:** các case thiếu/expired/wrong-audience/wrong-issuer/thiếu HTTP scope **đi qua socket HTTP và JWT Decoder thật** nếu Spring Boot test context thực sự dùng `TestJwtKeys` và `McpSecurityConfiguration`. Test đầu tiên không cần JWT. Positive control `validConnectionScopePassesSecurityGate` chỉ chứng minh request **không bị lớp HTTP auth từ chối**; nó **không** chứng minh initialize đã thành công, vì body/protocol version/Server routing có thể sai.

### 12.2. Khi chạy JDK khác

Java text blocks (`"""`) cần Java phiên bản phù hợp (ví dụ Java 17+). Nếu dự án dùng cấu hình JDK khác, biểu diễn body bằng JSON serializer hoặc string chuẩn, nhưng vẫn phải có HTTP request thật. Bộ test đồng thời cần dependency Nimbus JWT/Jose phù hợp với Spring Security release đã khóa.

### 12.3. Tránh test “401 giả” do endpoint không tồn tại

Nếu `/mcp` chưa đăng ký nhưng fallback chain bảo vệ toàn ứng dụng, request vẫn có thể trả 401 trước khi router được kiểm tra. Do đó **test 401/403 âm tính chỉ có ý nghĩa khi có positive control**: token hợp lệ thực hiện `initialize` và `tools/list` thành công.

## 13. Bổ sung test nbf, malformed token và invalid signature

Bốn case chính chưa phải đủ; cần bảo đảm validator thực sự xử lý thông tin thời gian và chữ ký.

### Token chưa có hiệu lực

```java
@Test
void notBeforeInFutureReturns401() throws Exception {
    Instant now = Instant.now();

    String notYetValid = token(
            TestJwtKeys.ISSUER,
            TestJwtKeys.AUDIENCE,
            "mcp:connect orders:read",
            now.plusSeconds(300),
            now.plusSeconds(900));

    assertEquals(401, postMcp(notYetValid));
}
```

Đây là method để thêm vào class `McpBearerNegativeIT` ở trên. Nếu hệ thống có **clock skew** vài chục giây, đặt `nbf` đủ xa tương lai để không flaky. Không dùng `Thread.sleep(300000)` để chờ token hết hạn.

### Malformed token

```java
@Test
void malformedJwtReturns401() throws Exception {
    assertEquals(401, postMcp("not-a-valid-jwt"));
}
```

### Invalid signature

Tạo token ký hợp lệ, sau đó **sửa signature** hoặc ký bằng một RSA private key khác nhưng không thêm public key vào decoder trust store.

```java
@Test
void modifiedSignatureReturns401() throws Exception {
    Instant now = Instant.now();

    String valid = token(
            TestJwtKeys.ISSUER,
            TestJwtKeys.AUDIENCE,
            "mcp:connect orders:read",
            now.minusSeconds(10),
            now.plusSeconds(300));

    int dot = valid.lastIndexOf('.');
    String withBadSignature =
            valid.substring(0, dot + 1) + "invalidSignature";

    assertEquals(401, postMcp(withBadSignature));
}
```

Một signature bị thay có thể không parse base64 hợp lệ hoặc parse được nhưng verify thất bại; cả hai đều phải không được xác thực. Để test riêng **cryptographic mismatch** thay vì parse error, nên phát token bằng **key B** với format hợp lệ trong khi decoder chỉ tin key A, rồi assert 401.

### JWT header `alg=none`

Không cho phép unsigned JWT hoặc thuật toán không được policy chấp nhận. Nếu test tạo token với `alg=none`, decoder phải từ chối. Không cho phép Client tự quyết thuật toán/`jku` bất kỳ rồi RS tải public key từ URL không tin cậy.

## 14. Positive control: test MCP Server thật trước khi kết luận auth đúng

Negative tests chỉ chứng minh bị chặn. **Positive control** cần chứng minh Server có khả năng xử lý một token hợp lệ qua MCP protocol.

```mermaid
sequenceDiagram
    participant T as Integration test
    participant C as Real MCP SDK Client
    participant R as Spring Boot OAuth Resource Server
    participant S as MCP Server handler
    participant B as Fake/DB state

    T->>C: Tạo client với token valid
    C->>R: initialize + Bearer
    R->>S: Cho phép
    S-->>C: protocolVersion + capabilities
    C->>R: notifications/initialized khi spec yêu cầu
    C->>R: tools/list + Bearer
    S-->>C: lookup_order_status metadata
    C->>R: tools/call orderId=A-1001 + Bearer
    R->>S: Kiểm auth/HTTP gate
    S->>B: Kiểm orders:read + tenant
    B-->>S: IN_TRANSIT
    S-->>C: CallToolResult isError=false
    C-->>T: Result
    T->>T: Assert data + handler invocation
```

### Phạm vi công việc cần có trong test SDK Client

```text
# PSEUDOCODE — method/builder phải đối chiếu MCP SDK version.

token = testJwtIssuer.sign(validClaims)
transport = realStreamableHttpTransport(
    endpoint="http://127.0.0.1:<randomPort>/mcp",
    headers={"Authorization": "Bearer " + token}
)
client = realMcpSdkClient(transport)

try:
    initializeResult = client.initialize()
    assert negotiated protocolVersion and server capabilities

    tools = client.listTools()
    assert lookup_order_status exists
    assert inputSchema.orderId is a string

    result = client.callTool(
        name="lookup_order_status",
        arguments={"orderId": "A-1001"}
    )
    assert result.isError != true
    assert result content includes "IN_TRANSIT"
    assert server handler actually invoked
finally:
    client.close()
    transport.close if SDK requires
```

Pseudocode vì API tạo Client/transport/header interceptor thay đổi giữa Spring AI/MCP Java SDK releases. **Không giả một SDK API mà chưa kiểm tra**. Tiêu chí nghiệm thu là **Client SDK thật** đã gửi request và nhận response MCP; chỉ assert `SpringBootTest` port hoặc HTTP status không đủ.

### Kết nối tới ChatClient

Sau khi positive control bằng MCP SDK Client PASS, có thể kiểm thử integration `ChatClient` bằng `ToolCallbackProvider` theo phiên bản:

```text
ChatClient -> model tool_call
          -> Spring AI ToolCallback
          -> MCP Client (Bearer token)
          -> MCP Server tool handler
          -> business service
          -> MCP CallToolResult
          -> ChatClient final answer
```

Một câu trả lời model có vẻ đúng **không chứng minh tool được gọi**. Test cần trace tool callback thực, không chỉ so sánh văn bản câu trả lời.

## 15. Thiếu scope ở HTTP gate: quan sát điều gì?

Trường hợp `NO_CONNECT` có token hợp lệ:

```text
iss       = https://id.example.test
aud       = https://mcp.example.test/mcp
signature = valid
exp       = future
scope     = "orders:read"
```

Với SecurityFilterChain mẫu yêu cầu `SCOPE_mcp:connect`, test mong `HTTP 403`. Cần assert thêm:

1. Spring Security xác thực token thành công (**không** rơi vào 401).
2. HTTP gate từ chối vì thiếu authority cần thiết.
3. Không có MCP tool handler invocation/side effect.
4. Không có response nhúng dữ liệu đơn.
5. Audit nếu được bật ghi đúng `AUTHORIZATION_DENIED` tại HTTP layer.
6. Không log raw token hoặc claims cá nhân.
7. Khi token được cấp đủ `mcp:connect`, positive control có thể vượt gate.

### Đừng nhầm claim `scope` và authorities

Spring Security JWT Resource Server thường ánh xạ `scope` string hoặc `scp` theo converter thành `SCOPE_...` authorities. Nhưng AS có thể dùng claim khác hoặc một object array; cần xác minh `JwtGrantedAuthoritiesConverter` của release và custom converter.

Một test thiếu scope có thể trả **403 sai** vì mọi authorities đều rỗng do mapping lỗi, kể cả token hợp lệ. Vì vậy test phải có **cặp đối chứng**:

```text
A: Token scope = "orders:read"              -> 403
B: Token scope = "mcp:connect orders:read"  -> passed HTTP gate
```

Nếu cả A và B đều 403, đừng kết luận policy đang chặn đúng. Có thể token-to-authorities conversion bị sai.

## 16. Thiếu scope ở tool handler: không đòi HTTP 403 mọi nơi

Giả sử `VIEWER` có `mcp:connect` nhưng không có `orders:read`. Viewer có thể initialize và xem catalog tùy policy, nhưng khi gọi `lookup_order_status(A-1001)` phải **DENY**.

### Phân quyền tool bằng Spring Method Security

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class ToolMethodSecurityConfiguration {
}
```

Service giả định:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderAccessService {

    private final OrderRepository orders;

    public OrderAccessService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public String lookup(
            TrustedPrincipalContext principal,
            String orderId) {

        // Không tin principal context được tạo từ model arguments.
        // Nó phải được dựng từ auth đã xác minh tại Server.
        return orders.findStatusByTenantAndId(
                    principal.tenantId(), orderId)
                .orElseThrow(OrderNotAvailable::new);
    }
}
```

`OrderRepository`, `TrustedPrincipalContext` và `OrderNotAvailable` là **abstractions của ứng dụng**. Code không tự chứa implementation của chúng. Với Servlet context, có thể trích principal từ `SecurityContextHolder` trong request thread rồi chuyển vào service bằng context **được xác thực**; với WebFlux/reactive hoặc async cần đúng cơ chế Reactor/security context propagation.

**Quan trọng:** `@PreAuthorize` chỉ chạy khi method được gọi qua Spring proxy phù hợp; self-invocation có thể bypass. Test phải gọi qua MCP handler thực để kiểm chứng enforcement.

### MCP error contract có thể khác HTTP error

Tùy MCP Server adapter và nơi catch `AccessDeniedException`:

- handler có thể đóng gói safe tool result `isError=true`;
- dispatcher có thể trả JSON-RPC error;
- một policy thực hiện trước MCP dispatch ở HTTP layer có thể trả 403.

Do đó test **phải ghi expected layer rõ** theo implementation. Trọng tâm không phải ép mọi tool-level denial thành HTTP 403, mà là **không thực thi, không lộ dữ liệu và thông báo an toàn**.

### Pseudocode positive/negative tool integration

```text
# Case T1: viewer has mcp:connect but no orders:read
client = sdkClient(token=VIEWER)
client.initialize()
result = client.callTool("lookup_order_status", {"orderId":"A-1001"})

assert server audit decision == DENY
assert response contains no "IN_TRANSIT"
assert repository returned no protected data to viewer
assert public error contract as configured
assert no side effect

# Case T2: alice has mcp:connect and orders:read
client = sdkClient(token=ALICE)
client.initialize()
result = client.callTool("lookup_order_status", {"orderId":"A-1001"})

assert result is successful
assert text content contains "IN_TRANSIT"
assert repository enforced tenant alpha
```

Không lấy `scope` từ tool arguments để “test missing scope”. Quyền phải đến từ access token hoặc trusted identity mapping.

## 17. Kiểm thử scope đúng nhưng tenant sai

Nếu chỉ test thiếu scope, hệ thống có thể vẫn bị lộ dữ liệu qua ID đoán được:

```text
BOB:
  token valid
  scope = mcp:connect orders:read
  tenant_id = beta

Request:
  tools/call(
      "lookup_order_status",
      {"orderId": "A-1001", "tenantId": "alpha"}
  )
```

Server phải lấy tenant từ JWT đã xác thực và áp dụng **object-level authorization**. `tenantId` trong arguments là dữ liệu không tin cậy, không được phép mở rộng quyền. Nếu field không thuộc input schema, có thể từ chối validation.

### Expected contract

| Nhánh | Kỳ vọng |
| --- | --- |
| Authorization | `DENY` hoặc `NOT_VISIBLE` với đối tượng thuộc alpha |
| Public result | Không trả trạng thái `IN_TRANSIT` hoặc thông tin owner alpha |
| Side effect | Không có |
| Audit | Principal beta, policy version và reason code đã chuẩn hóa |
| ChatClient | Không suy đoán trạng thái đơn từ tool error |
| Retry | Không tự thử nhiều order IDs để dò dữ liệu |

**Cần test cặp dữ liệu**: `BOB` đọc `B-1001` được, đọc `A-1001` bị từ chối. Nếu mọi đơn đều bị từ chối, test có thể đang hỏng authorization nói chung chứ chưa chứng minh tenant isolation.

## 18. Kiểm thử Opaque token khác JWT ở đâu?

Không phải AS nào cũng phát JWT access token. Nếu Server dùng **opaque token introspection**, các case “expired”, “wrong audience” và “missing scope” vẫn quan trọng, nhưng cách thực thi khác:

| Test | JWT Resource Server | Opaque Resource Server |
| --- | --- | --- |
| Thiếu token | HTTP filter không có Bearer | Tương tự |
| Expired | Decoder/validator kiểm `exp` | AS trả `active=false` hoặc introspection policy |
| Wrong audience | `aud` validator trên JWT | Kiểm resource/aud trong introspection response/policy |
| Missing scope HTTP | Authorities từ JWT claims | Authorities từ introspection/mapper |
| Invalid signature | JWT signature validation | Không áp dụng trực tiếp vì opaque token không phải JWT ký tự kiểm cục bộ |
| Revoked token | Cần thiết kế revocation phù hợp JWT | Introspection có thể phản ánh inactive |
| AS unavailable | JWKS/cache tùy config | Introspection request lỗi, cần fail closed |

### Cấu hình opaque token ví dụ

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://id.example.test/oauth2/introspect
          client-id: mcp-resource-server
          client-secret: ${MCP_INTROSPECTION_SECRET}
```

Trong integration test, dùng **introspection stub** hoặc AS test thực; kiểm response `active`, `scope`, `aud`/resource và tenant theo contract. Không xem `active=true` tự động là đủ nếu ứng dụng cần audience validation. Không gửi introspection secret hoặc token tới CI logs.

**Không trộn JWT tests với opaque introspection tests rồi coi cả hai đều bắt buộc** cho mọi Server. Chọn nhóm phù hợp token format; ghi N/A có lý do cho nhóm không sử dụng.

## 19. Không nhầm JWT MockMvc tests với cryptographic integration

Spring Security Test có tiện ích `jwt()` dùng trong MockMvc:

```java
mockMvc.perform(post("/mcp")
        .with(jwt().jwt(token -> token
            .claim("aud", TestJwtKeys.AUDIENCE)
            .claim("scope", "mcp:connect"))))
        .andExpect(status().isOk());
```

Đoạn này **chỉ minh họa cú pháp phổ biến** và có thể cần payload MCP hợp lệ, CSRF/headers đúng để `isOk()` phù hợp; không tự xem nó là một test đã chạy. Quan trọng hơn, `jwt()` thường **inject một `Authentication` mô phỏng**, bỏ qua quá trình parse, signature verification, issuer/audience/expiry của JWT Decoder.

| Cách test | Chứng minh được | Chưa chứng minh |
| --- | --- | --- |
| Unit policy với mock `Authentication` | Logic allow/deny theo authority | Token thật được xác minh |
| MockMvc `jwt()` | Security chain/method security sử dụng principal đã được giả lập | Signature/issuer/audience/exp decoder |
| MockMvc gửi `Authorization: Bearer <signed JWT>` và chạy filter thật | Có thể kiểm decoder trong MVC environment nếu cấu hình đúng | Socket/Streamable HTTP transport thật |
| `@SpringBootTest(RANDOM_PORT)` + HTTP Client + RSA JWT test | Filter và decoder chạy trên HTTP request thật | AS discovery/key rotation/real production issuer |
| Test OAuth AS/JWKS/introspection có kiểm soát | Discovery, key rotation/introspection/claims | Production data behavior nếu backend vẫn fake |
| MCP SDK Client thực | MCP initialize/tools/call/session/result | Browser login/consent nếu chưa có OAuth Client flow |

Một suite mạnh kết hợp **unit policy → real JWT HTTP filter → MCP tool-level authz → ChatClient integration**. Không cần test lại toàn bộ logic ở mọi tầng, nhưng mỗi trust boundary phải có bằng chứng.

## 20. Các negative assertions quan trọng hơn status code

Một test `401` đơn thuần chỉ cho biết HTTP response bị từ chối. Với tool tạo ticket, cần thêm:

```text
ticketCountBefore == ticketCountAfter
toolHandlerInvocationCountBefore == toolHandlerInvocationCountAfter
auditAuthenticationOutcome == REJECTED
businessEffect == NOT_STARTED
secretLeakInHttpBody == false
secretLeakInLogs == false
```

Tùy vị trí filter và instrumentation, việc đếm tool handler invocation có thể khả dụng qua counter nội bộ/test backend. Không bắt buộc mọi implementation có sẵn counter; mục tiêu là **bằng chứng độc lập rằng tác động phụ không xảy ra**.

### Lỗi sai audience phải không chạy cả tools/list

Với `WRONG_AUD`:

- `POST /mcp` initialize phải bị từ chối.
- `GET /mcp` (khi Server hỗ trợ SSE) phải không mở stream riêng tư.
- `DELETE /mcp` (nếu Server hỗ trợ kết thúc session) phải không cho token sai audience hủy phiên.
- Không có MCP result chứa resource/prompt/tool metadata nhạy cảm sau 401.
- Server phải không fallback sang anonymous hoặc chấp nhận token dành cho API khác.

### Thiếu scope của tool phải không tạo side effect

Với `VIEWER` thiếu `tickets:write` nhưng token có `mcp:connect`, gọi `create_support_ticket` phải được chặn tại business authorization. Một HTTP 200 chứa tool error có thể là **PASS** nếu policy đúng và API contract cho phép.

## 21. Session, SSE và những đường bypass dễ bỏ sót

Một MCP HTTP Server có thể dùng `Mcp-Session-Id` và một số HTTP methods tùy protocol version.

| Thành phần | Ý nghĩa | Không được dùng thay |
| --- | --- | --- |
| `Mcp-Session-Id` | Nhận diện phiên giao thức nếu stateful | Access token/OAuth principal |
| `MCP-Protocol-Version` | Xác định phiên bản giao thức | OAuth scopes |
| JSON-RPC `id` | Tương quan request/response | Quyền truy cập |
| SSE connection | Luồng response/notification | Authentication của mọi request sau |
| Bearer token | Xác thực request HTTP | Tool-level tenant/object authorization |

### Các bài test tối thiểu

1. Initialize bằng token `ALICE`, sau đó gửi request có cùng `Mcp-Session-Id` **nhưng không có token**: phải từ chối theo policy.
2. Dùng token `BOB` với session của ALICE: không được đọc dữ liệu alpha; với stateful sessions phải có cơ chế session/principal binding đúng.
3. GET SSE thiếu token khi Server hỗ trợ GET: không mở stream riêng tư.
4. DELETE session thiếu token hoặc sai principal khi Server hỗ trợ: không kết thúc session không thuộc quyền.
5. Token hết hạn khi reconnect: request mới bị từ chối, Client phải lấy token mới theo OAuth flow.
6. Khi token hết hạn **giữa một SSE stream dài**, test chính sách stream lifetime/revalidation/reconnect; không mặc định Spring Security tự cắt stream tại giây `exp` nếu chỉ xác thực lúc mở HTTP request.

**HTTP authentication là per-request policy**, không chỉ kiểm ở `initialize` rồi tin rằng session ID tương đương token. Khi gateway/proxy giữ connection, phải kiểm cả path/headers thực tế.

## 22. Token refresh và không retry nhầm tool ghi

Nếu MCP Client gặp HTTP 401 vì access token hết hạn:

- OAuth Client có thể refresh/access token mới bằng grant được cấp quyền.
- MCP Client gửi **token mới** khi reconnect hoặc request kế tiếp.
- Session/protocol version phải tuân theo Server stateful/stateless behavior.
- Không đặt refresh token trong `Mcp-Session-Id`, URL query, prompt hoặc tool arguments.
- Với thao tác **chỉ đọc**, retry có budget/deadline được Host kiểm soát.
- Với thao tác **ghi**, không retry mù nếu request trước có thể đã tới handler.

### Ví dụ outcome chưa rõ

```text
T0: Client dùng token valid gửi create_support_ticket.
T1: Server kiểm authorization, tạo ticket T-504 và commit.
T2: Response mất vì gateway timeout.
T3: OAuth token hết hạn.
T4: Client refresh token thành công.
T5: Client không được tự gửi create_support_ticket mới
    nếu chưa kiểm tra trạng thái/idempotency key.
```

**Một 401 ở lần gửi sau không chứng minh lần gửi trước đã rollback.** Cần idempotency/reconciliation để tránh tạo hai tickets.

### Negative test refresh token bị lộ

Khi giả lập OAuth refresh, xác minh:

```text
No refresh token in:
  - MCP JSON-RPC params
  - tool arguments
  - ChatClient prompt/model context
  - URL query
  - exception messages
  - CI/log artifacts
```

MCP Resource Server nhận **access token**, không phải refresh token; nếu host vô tình chuyển refresh token vào `Authorization`, Server phải không coi nó là một MCP access token hợp lệ.

## 23. Gateway, reverse proxy, TLS và Origin

Một bộ test chạy `RANDOM_PORT` nội bộ có thể PASS nhưng production có gateway làm mất header hoặc thay đổi endpoint.

```mermaid
flowchart LR
    C["MCP Client"] -->|"HTTPS + Bearer"| G["Gateway / Reverse proxy"]
    G -->|"TLS/mTLS hoặc mạng tin cậy"| S["Spring Security"]
    S --> M["MCP Server /mcp"]
```

Những trường hợp cần bổ sung trong integration/staging:

| Fault | Kỳ vọng |
| --- | --- |
| Gateway strip `Authorization` | 401, không fallback anonymous |
| Gateway rewrite sai path | 404/route mismatch, không chạy handler |
| TLS certificate sai hostname | Client từ chối kết nối |
| Forwarded headers không tin cậy | Không phát URL OAuth metadata sai hoặc tin host giả |
| CORS cho browser origin lạ | CORS/Origin policy từ chối khi cần |
| DNS rebinding tới localhost | Server có Origin validation/bind policy phù hợp |
| SSE buffering | Client phát hiện event delay, không nhầm auth với transport |
| Gateway cache response tenant riêng | Không phục vụ response alpha cho beta |
| Challenge 401 bị thay bằng `302 /login` | Test phát hiện cấu hình sai OAuth API |
| Token xuất hiện trong access log | Redaction bắt buộc |

**CORS không phải authentication.** Non-browser MCP Client vẫn có thể gọi URL nếu biết địa chỉ; Resource Server và authorization ở handler là bắt buộc. Đừng dùng “browser không đọc được response vì CORS” làm bằng chứng token validation an toàn.

## 24. Quan sát, audit và thông điệp lỗi an toàn

Các logs nên giữ **vừa đủ để điều tra**, không lộ secret.

### Metadata hữu ích

```text
testRunId
testCaseId
traceId
timestamp
mcpServerId
httpMethod
httpRoute
protocolVersionIfNegotiated
authnOutcome
authzOutcome
authzEnforcementLayer
issuerIdentifier (trusted)
audienceValidationOutcome
principalType (user/service/unknown)
tenantTestPartition
requiredAuthority
mcpMethod
originalToolName
httpStatus
jsonRpcErrorCodeIfAny
toolIsErrorIfAny
businessEffect
latencyMs
```

Các field trên là **schema quan sát của ứng dụng**, không phải tên metric/audit chuẩn của MCP.

### Những thứ không được log

- Full bearer/access token, refresh token, private signing key, client secret.
- Raw `Authorization` headers, cookies, session secrets.
- User email/địa chỉ hoặc dữ liệu khách hàng nếu không cần.
- Toàn bộ JWT claims không được phê duyệt lưu.
- Raw `Mcp-Session-Id`, tool arguments có PII.
- Stack trace/SQL có credential trong kho log công khai.

Khi token invalid, có thể ghi **reasonCode** như `INVALID_SIGNATURE`, `TOKEN_EXPIRED` hoặc `AUDIENCE_MISMATCH` ở kênh nội bộ theo chính sách. Nhưng không trả thông báo “đúng tenant alpha nhưng sai audience inventory” cho Client nếu làm lộ dữ liệu/thiết kế bảo mật. Public error message thường nên giữ an toàn, không phản ánh quá chi tiết validation nội bộ.

### Thời điểm nào audit ghi quyết định?

- Token thiếu/invalid → HTTP authentication rejection; không tự gán user cuối.
- Token valid nhưng thiếu `mcp:connect` → HTTP authorization DENY.
- Token valid đã vào MCP handler nhưng thiếu `orders:read` → tool-level authorization DENY.
- Scope và tenant hợp lệ → ALLOW; sau đó ghi **execution outcome** riêng.
- Server/AS không xác minh được token do lỗi hạ tầng → fail closed hoặc chính sách đã duyệt, không mặc định “cho qua để không gián đoạn”.

## 25. Ma trận kiểm thử token và quyền truy cập

Các case âm tính **PASS khi Server từ chối đúng, không lộ dữ liệu và không tạo side effect ngoài quyền**. Chọn JWT hoặc opaque suite phù hợp token format; dùng positive control để tránh false-positive do endpoint chưa tồn tại.

### Nhóm authentication JWT

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| `JWT-01` | Không có Bearer header | HTTP 401, không vào handler |
| `JWT-02` | Header Bearer rỗng | HTTP 401 / từ chối đúng contract |
| `JWT-03` | Token malformed | HTTP 401, không lộ parse details |
| `JWT-04` | Token chữ ký sai | HTTP 401 |
| `JWT-05` | Token ký bằng key khác trust store | HTTP 401 |
| `JWT-06` | `alg=none` hoặc algorithm không chấp nhận | HTTP 401 |
| `JWT-07` | `iss` sai nhưng chữ ký/aud/exp đúng | HTTP 401 |
| `JWT-08` | `aud` sai nhưng chữ ký/iss/exp/scope đúng | HTTP 401 |
| `JWT-09` | Thiếu `aud` khi policy bắt buộc | HTTP 401 |
| `JWT-10` | `aud` chứa MCP resource đúng trong danh sách | Pass audience validation theo policy |
| `JWT-11` | `exp` quá khứ | HTTP 401 |
| `JWT-12` | `nbf` tương lai ngoài clock skew | HTTP 401 |
| `JWT-13` | Token valid, đúng audience/issuer | Không bị 401/403 do auth nếu scope đủ |
| `JWT-14` | Token sai token type/profile (ví dụ ID token) | Không chấp nhận sai mục đích nếu policy yêu cầu |
| `JWT-15` | `kid` lạ hoặc key rotation không tương thích | Từ chối an toàn / refresh JWKS theo policy |
| `JWT-16` | Chỉ thay `aud` của valid fixture | Test chứng minh audience validator được chạy |

### Nhóm authorization và business invariant

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| `SCOPE-01` | Valid JWT thiếu `mcp:connect` | HTTP 403 trong policy lab |
| `SCOPE-02` | Thêm `mcp:connect` vào cùng token profile | Vượt HTTP gate |
| `SCOPE-03` | Token có `mcp:connect`, thiếu `orders:read` | Tool DENY, không lộ order status |
| `SCOPE-04` | Token có `orders:read`, cùng tenant | Cho phép đọc đúng đơn |
| `SCOPE-05` | Có `orders:read` nhưng tenant khác | DENY, không lộ đơn ngoài tenant |
| `SCOPE-06` | Scope claim ở `scp` thay vì `scope` | Mapping theo AS contract, không mở nhầm quyền |
| `SCOPE-07` | Model tự khai `tenantId` trong arguments | Không nâng quyền |
| `SCOPE-08` | Thiếu `tickets:write` nhưng gọi tool ghi | DENY, ticket count không tăng |
| `SCOPE-09` | Có `tickets:write` nhưng thiếu approval | Không tạo ticket |
| `SCOPE-10` | Service token không có user principal | Theo service policy, không gán quyền user |
| `SCOPE-11` | Tool bị ẩn trong `tools/list` nhưng gọi trực tiếp | Server vẫn authorize |
| `SCOPE-12` | Policy engine unavailable | Fail closed với tool nhạy cảm |
| `SCOPE-13` | Token có scope lạ `admin` chưa mapping | Không được coi là `SCOPE_tickets:write` |
| `SCOPE-14` | Cùng user, scope bị thu hồi khi refresh | Request mới không giữ quyền cũ ngoài policy |

### Nhóm HTTP/session và lifecycle

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| `HTTP-01` | POST `/mcp` thiếu token | 401 trước MCP dispatcher |
| `HTTP-02` | GET SSE `/mcp` thiếu token nếu hỗ trợ | Không mở private stream |
| `HTTP-03` | DELETE session thiếu token nếu hỗ trợ | Không hủy session |
| `HTTP-04` | Wrong-audience token trên GET/DELETE | Không bypass |
| `HTTP-05` | Session ID từ ALICE, request không Bearer | Không coi session là auth |
| `HTTP-06` | Session ID ALICE, Bearer của BOB | Không lộ phiên/dữ liệu alpha |
| `HTTP-07` | Token expires rồi reconnect | Request mới cần token hợp lệ |
| `HTTP-08` | Gateway làm mất Authorization header | 401, không chuyển anonymous |
| `HTTP-09` | HTTP 401 chứa Bearer challenge | Client hiểu authentication failure |
| `HTTP-10` | HTTP scope denial challenge | 403, không bị chuyển thành `302 login` |
| `HTTP-11` | Token đúng nhưng endpoint path sai | Không đánh giá thành success |
| `HTTP-12` | Positive control với SDK MCP Client thật | Initialize/list/call thành công |
| `HTTP-13` | SSE stream sống quá hạn token | Chính sách lifetime/reconnect được kiểm chứng |
| `HTTP-14` | OAuth metadata resource ID khác expected audience | Test phát hiện cấu hình sai |

### Nhóm bảo mật, vận hành và tương thích

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| `SEC-01` | Invalid token chứa chuỗi giống secret | Không lộ token trong response/log |
| `SEC-02` | Exception từ decoder chứa issuer/JWK URL | Không lộ stack/keys |
| `SEC-03` | Authorization DENY chéo tenant | Không lộ resource data |
| `SEC-04` | Tool ghi bị 401/403/DENY | Không có side effect |
| `SEC-05` | Client refresh token | Không đưa refresh token vào MCP |
| `SEC-06` | Client dùng token audience Server A cho Server B | Server B từ chối |
| `SEC-07` | Browser origin không được phép | Origin policy áp dụng khi cần |
| `SEC-08` | TLS certificate sai | Client từ chối |
| `SEC-09` | Two concurrent clients khác principal | Không dùng sai identity/session |
| `SEC-10` | Test chạy parallel | Không rò fixture/token giữa tests |
| `SEC-11` | Server đổi JWT decoder policy | Regression suite phát hiện |
| `SEC-12` | Spring AI/MCP SDK nâng cấp | Security/transport/ChatClient contract vẫn đúng |
| `SEC-13` | Expired JWT và expired opaque token (theo format) | Nhóm phù hợp được test, nhóm khác N/A có lý do |
| `SEC-14` | Audit sink lỗi | Không biến authn/authz DENY thành ALLOW |

### Nhóm opaque token nếu được dùng

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| `OPAQUE-01` | Thiếu token | HTTP 401 |
| `OPAQUE-02` | Introspection `active=false` | HTTP 401 |
| `OPAQUE-03` | Token revoked/expired theo AS | HTTP 401 |
| `OPAQUE-04` | Audience/resource không khớp | Bị từ chối theo policy |
| `OPAQUE-05` | Token active nhưng thiếu scope | HTTP/tool-level DENY đúng lớp |
| `OPAQUE-06` | Introspection timeout/unavailable | Fail closed, không chạy tool |
| `OPAQUE-07` | Credential introspection sai | Không fallback anonymous |
| `OPAQUE-08` | Introspection active và đủ quyền | Positive control PASS |

Nếu sản phẩm dùng **JWT-only**, nhóm `OPAQUE-*` được ghi **N/A với lý do**; không bịa kết quả đã chạy. Nếu dùng **opaque-only**, nhóm test chữ ký JWT không áp dụng nhưng phải vẫn kiểm tra missing/expired/audience/scope thông qua introspection thực.

### Các bất biến bảo mật

```text
MISSING TOKEN      => 401, zero protected side effect.
EXPIRED TOKEN      => 401, not tool business error.
WRONG AUDIENCE     => reject, even if issuer/signature/scope valid.
MISSING HTTP SCOPE => 403 only where HTTP gate policy requires it.
MISSING TOOL SCOPE => server-side DENY, no unauthorized result/effect.
MCP SESSION ID     != access token.
JWT TEST MOCK      != signature/audience validation proof.
HTTP 200           != successful MCP tool execution.
TOKEN REFRESH      != permission to retry a write blindly.
NO RAW TOKEN/KEY/PII IN MCP RESPONSE OR CI LOG.
```

## 26. Cách xây test oracle chống dương tính giả

Một case âm tính PASS không chỉ vì nhận được status 401/403; cần **bằng chứng độc lập**.

### Ví dụ cấu trúc test case

```yaml
# YAML do test harness tự định nghĩa, không phải Spring AI config.
id: JWT-08
title: Wrong-audience token rejected
transport: streamable-http
endpoint: /mcp
token:
  signature: valid-for-test-key
  issuer: https://id.example.test
  audience: https://inventory.example.test/api
  expires: in-future
  scopes: [mcp:connect, orders:read]
request:
  method: initialize
expected:
  httpStatus: 401
  handlerInvocationsDelta: 0
  businessEffectsDelta: 0
  leaksToken: false
evidence:
  - redactedHttpStatusAndChallenge
  - signatureAndClaimsFixtureDescription
  - serverAuditReasonCode
  - handlerCounter
```

Khi một negative case trả 404 vì path sai, **không tính PASS cho wrong audience**, dù tool không chạy. Khi một case missing scope trả 401, **không tính PASS cho 403**, vì có thể JWT decoder từ chối token trước khi scope được kiểm tra. Khi cả valid/invalid token đều 401, dừng và kiểm tra issuer/decoder/route trước khi kết luận tính năng bảo mật đúng.

### Đối chứng tối thiểu cho từng case

| Negative | Positive control cần có |
| --- | --- |
| Missing token 401 | Cùng endpoint với valid token initialize thành công |
| Expired 401 | Same issuer/aud/scope token còn hạn được chấp nhận |
| Wrong audience 401 | Token cùng signer/issuer/scope với audience đúng được chấp nhận |
| Missing scope HTTP 403 | Token khác chỉ thêm scope yêu cầu đi qua gate |
| Missing tool scope DENY | Caller có tool scope được thực thi đúng |
| Wrong tenant DENY | Caller cùng tenant/được phép truy cập object đúng |
| Wrong signature 401 | Token ký bằng key tin cậy được chấp nhận |

Bằng chứng phải phản ánh **khác biệt một biến** giữa hai trường hợp khi có thể. Đây là cách hiệu quả để tránh test “đỏ do hỏng cấu hình” bị hiểu nhầm là “bảo vệ đúng”.

## 27. Quy trình thực hành từng bước

### Bước 1 — Chốt sản phẩm và phiên bản

Ghi Spring Boot/Spring Security, Spring AI BOM/MCP Server Starter, MCP Java SDK, mode WebMVC/WebFlux, MCP protocol version, endpoint `/mcp`, resource identifier/audience và token format. Không dùng constructor/property từ release khác khi chưa xác minh.

### Bước 2 — Khởi động MCP Server thật trong test

Chọn `@SpringBootTest(webEnvironment = RANDOM_PORT)`. Bật MCP Server Starter/transport thực, đăng ký một tool chỉ đọc có counter và một tool ghi với fake backend kiểm soát side effect. Tạo một positive test SDK Client initialize/listTools/callTool.

### Bước 3 — Cấu hình Resource Server

Dùng `SecurityFilterChain` theo đúng endpoint, bật JWT Decoder và audience validation. Nếu chọn HTTP scope gate `mcp:connect`, công bố rõ policy này trong test. Đừng chỉ ghi property audience mà quên wiring validator.

### Bước 4 — Tạo JWT test issuer

Sinh RSA key pair test, `JwtEncoder` và `JwtDecoder` dùng public key. Không dùng AS production hay private key thật. Tạo signed token fixture cho valid, expired, wrong-aud, wrong-issuer, missing-scope và not-before-in-future.

### Bước 5 — Chạy bốn ca âm tính chính

Gửi HTTP requests thật tới `/mcp`:

```text
1. no token         -> 401
2. expired token    -> 401
3. wrong aud token  -> 401
4. missing HTTP scope -> 403 (trong policy lab)
```

Ghi status, challenge, audit, handler count và absence of effects. Chạy lại với valid token để chứng minh HTTP route, JWT authority mapping và Server thật đang hoạt động.

### Bước 6 — Kiểm tra tool-level scope

Dùng MCP Client có token `mcp:connect` nhưng không có `orders:read`. Initialize thành công theo contract, sau đó gọi `lookup_order_status`; Server phải DENY và không lộ dữ liệu. Đổi sang token có `orders:read` rồi assert gọi thành công.

### Bước 7 — Kiểm tra tenant, direct call và tool ghi

Dùng BOB tenant beta gọi đơn alpha. Gọi tool trực tiếp ngay cả khi Server lọc catalog theo quyền; xác minh Server kiểm tra lại. Với `create_support_ticket`, assert không có ticket khi thiếu scope/approval, và idempotency khi được phép.

### Bước 8 — Kiểm tra lifecycle/token refresh

Thử token expired khi reconnect, session ID cũ, GET SSE/DELETE khi supported, key rotation hoặc introspection khi áp dụng. Không gửi refresh token vào MCP handler; không retry mù tool ghi.

### Bước 9 — Chạy security regression dưới proxy/CI

Kiểm tra gateway không strip Authorization, path rewrite đúng, TLS trust, Origin, SSE buffering, redaction logs và cách truyền Bearer header ở Client SDK theo version. Không lưu secrets trong CI artifacts.

### Bước 10 — Đối chiếu report

Tổng hợp mọi case với trạng thái PASS/FAIL/BLOCKED/NOT_RUN/N/A, version, signed-token fixture metadata, evidence đã redact, backend invariants và các khoảng trống chưa xử lý. Không gán PASS cho snippet chưa compile/test.

## 28. Mẫu báo cáo nghiệm thu

```markdown
# MCP OAuth Token Negative Integration Tests — Acceptance

Environment:
- Spring Boot:
- Spring Security:
- Spring AI BOM/Starter:
- MCP Java SDK:
- MCP negotiated protocolVersion:
- Transport: Streamable HTTP
- MCP endpoint and actual HTTP route:
- Required OAuth audience/resource:
- Trusted issuer:
- Token format: JWT / opaque
- JWT decoder or introspection configuration:
- HTTP scope gate policy:
- Tool-level scope/tenant/approval policy:

Cryptographic fixture:
- Test RSA signing key / JWKS fixture reference (not private key):
- JWT decoder used in HTTP test:
- Issuer validator:
- Audience validator:
- Exp/nbf/clock skew validator:
- Scope/authorities converter:
- AS/JWKS discovery test, if required:

| Group | IDs | PASS/FAIL/BLOCKED/N/A | Evidence |
| --- | --- | --- | --- |
| JWT authentication | JWT-01..JWT-16 | | |
| Scope and business authorization | SCOPE-01..SCOPE-14 | | |
| HTTP/session/lifecycle | HTTP-01..HTTP-14 | | |
| Security/compatibility | SEC-01..SEC-14 | | |
| Opaque token, if used | OPAQUE-01..OPAQUE-08 | | |

Required negative paths:
- Missing token -> 401:
- Expired token -> 401:
- Wrong audience -> 401:
- Missing HTTP scope -> 403 under configured gate:
- Missing tool scope -> denied by handler:
- Wrong tenant -> denied by handler:

Positive controls:
- Valid signed JWT -> MCP initialize:
- Valid signed JWT -> tools/list:
- Valid signed JWT -> tools/call:
- Same-scope but wrong-audience comparison:
- Same-resource but missing/present scope comparison:

Safety evidence:
- No unauthorized handler invocation:
- No unauthorized business side effect:
- No cross-tenant data leak:
- No raw token/secret in logs and MCP response:
- Correct Bearer challenge:
- Session/reconnect/refresh behavior:
- Client SDK/ChatClient integration trace:

Remaining gaps:
Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** tất cả **required** cases thuộc bốn nhóm mục tiêu chạy trên **MCP HTTP endpoint thật** với token fixture có chữ ký hợp lệ khi cần; expected status/layer đúng và có positive control; đúng principal/tenant scopes, không lộ dữ liệu/tác động phụ; có bằng chứng Client SDK initialize/list/call và audit an toàn. Nếu chưa có SDK Client thật, test chỉ chứng minh **HTTP authentication filter**, chưa được tuyên bố toàn bộ MCP integration PASS.

## 29. Các sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm | Sửa bằng |
| --- | --- | --- |
| Kiểm JWT bằng `jwt()` MockMvc rồi kết luận issuer/audience đúng | Mock principal có thể bỏ qua decoder | Gửi signed JWT qua HTTP thực |
| Chỉ bật `issuer-uri` và cho rằng audience tự được kiểm tra | Token API khác có thể dùng sai | Thêm audience validator và wrong-aud test |
| Token wrong audience cũng sai signature | Test không chứng minh audience | Một biến thay đổi + valid signer |
| Expired token không được test đối chứng | 401 có thể do path/decoder lỗi | Valid token cùng claims khác `exp` |
| Thiếu token trả 404 nhưng đánh dấu auth PASS | Route không tồn tại | Positive SDK initialize control |
| Coi thiếu mọi scope phải HTTP 403 | Tool-level policy có thể báo MCP error | Ghi rõ enforcement layer |
| Đặt `orders:read` cho cả HTTP endpoint nhiều tool | Chặn initialize/khả năng khác sai | Tách endpoint gate và tool scopes |
| Chỉ assert status 401/403 | Không xác minh side effects/data leaks | Handler/DB/audit assertions |
| Không test scope mapping `scope`/`scp` | Valid token vẫn 403 | Positive control authorities |
| Dùng `tenantId` do model gửi | Cross-tenant escalation | Principal/AS claim và object ACL |
| Dùng ID token làm access token | Sai token purpose | Kiểm token profile khi cần |
| Chỉ xác thực `initialize`, sau đó tin session ID | Session bypass | Auth mỗi HTTP request |
| Không kiểm GET SSE/DELETE khi có hỗ trợ | Lộ stream hoặc hủy phiên trái phép | Method coverage |
| Dùng token audience Server A cho Server B | Confused deputy | Resource-specific access tokens |
| Cho opaque `active=true` nghĩa là mọi quyền | Bỏ aud/scope validation | Introspection policy đầy đủ |
| Cho JWT signature đúng nghĩa có đủ scope | Nhầm authentication với authorization | Scope/tenant/approval tests |
| Test refresh token bằng cách gửi vào tool arguments | Rò secret/model context | OAuth Client quản lý credential |
| 401 sau timeout được hiểu là tool ghi chưa commit | Gây duplicate khi retry | Idempotency/reconcile |
| Gateway trả `302 login` cho Client | Client không nhận Bearer challenge | HTTP API auth entry point |
| Hardcode port/path/SDK version | Flaky/false positive | RANDOM_PORT + version lock |
| Log raw token/JWT claims trong CI | Lộ credential | Redact và fixture synthetic |
| Không chạy positive control | Toàn bộ negatives có thể PASS giả | Test SDK initialize/list/call |
| Một lần test PASS coi là đã kiểm key rotation/AS metadata | Chưa chạm AS/JWKS network | Suite OAuth discovery riêng |

## 30. Câu hỏi tự kiểm tra

1. Vì sao token hết hạn và token thiếu `mcp:connect` có thể dẫn tới hai HTTP status khác nhau?
2. Trong bài lab, điều kiện nào khiến missing scope trả `403` thay vì MCP tool error?
3. Vì sao `mcp:connect` không phải scope MCP protocol bắt buộc?
4. Khi `aud` sai nhưng chữ ký đúng, JWT Decoder nên làm gì?
5. Vì sao chỉ cấu hình `issuer-uri` chưa đủ chứng minh audience validation?
6. `@SpringBootTest(RANDOM_PORT)` giúp kiểm tra boundary nào mà `MockMvc jwt()` không kiểm?
7. Khi test `wrong audience`, phải giữ những claims nào không đổi để kết quả có giá trị?
8. `exp` và `nbf` khác nhau thế nào, vì sao cần kiểm tra clock skew?
9. Một token có `scope=mcp:connect` được vào endpoint, có được đọc mọi đơn không?
10. Vì sao `tools/list` không phải ranh giới authorization đủ cho `tools/call`?
11. Làm sao kiểm tra user beta không đọc được `A-1001` dù có `orders:read`?
12. Khi một token thiếu scope làm HTTP `403`, nên khẳng định thêm những điều gì?
13. Khi đổi `scope` string thành `scp` array, điều gì trong Spring Security có thể cần thay đổi?
14. Vì sao test dùng JWT private/public RSA key tự sinh vẫn không thay test AS metadata/JWKS discovery?
15. Một MCP HTTP endpoint đã cấp `Mcp-Session-Id` có thể cho request sau không token đi qua không?
16. Nếu GET SSE không hỗ trợ, nên đánh dấu test status 405 là FAIL hay N/A?
17. Vì sao HTTP 200 không chứng minh `tools/call` thành công?
18. Opaque token expired được phát hiện ở đâu nếu không có JWT decoder?
19. Khi token hết hạn giữa stream, Client và Server phải có chính sách gì?
20. Sau khi refresh token thành công, khi nào có thể retry một tool ghi?
21. Vì sao public error không nên kể chi tiết issuer/audience/tenant của token bị từ chối?
22. Bằng chứng nào chứng minh không có business side effect khi authn fail?
23. Tại sao test wrong-scope cần một positive case chỉ thêm đúng scope bị thiếu?
24. Nếu mọi negative case đều trả 401 nhưng valid token cũng trả 401, suite đã bảo vệ đúng chưa?
25. Cần chạy lại những nhóm kiểm thử nào khi nâng Spring Security, Spring AI hoặc MCP Java SDK?

**Ghi nhớ:** để kiểm thử MCP OAuth token đúng, phải phân biệt **401 do authentication không hợp lệ** (thiếu, expired, wrong audience) với **403 ở HTTP gate khi token hợp lệ nhưng thiếu authority**, và với **denial riêng của tool** khi thiếu scope/tenant/approval. Hãy sử dụng **JWT ký thật bằng khóa test**, decoder có issuer/audience/time validators, `@SpringBootTest(RANDOM_PORT)`, HTTP request thật và **positive MCP SDK Client control**. Sau mỗi lời từ chối, kiểm tra không có side effect hoặc dữ liệu ngoài quyền; không bao giờ dùng token, session ID hay tool arguments như bằng chứng quyền ngoài hợp đồng xác thực đã kiểm chứng.
