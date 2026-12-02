# Thiết lập ranh giới xác thực cho endpoint MCP bằng Spring Security

> **Chương:** Xác thực và bảo vệ kết nối MCP  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI sử dụng Model Context Protocol (MCP) để ứng dụng AI truy cập công cụ, tài nguyên và prompt theo hợp đồng thống nhất. Khi MCP Server công bố endpoint HTTP, dữ liệu đi qua mạng và có thể được gọi bởi những client khác ngoài ứng dụng `ChatClient`. Vì vậy cần đặt ranh giới xác thực ở tầng Spring Security trước khi xử lý giao thức MCP, đồng thời phân quyền tại từng tool, resource và nghiệp vụ.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt authentication, endpoint authorization, quyền thao tác MCP và object-level authorization.
2. Thiết lập `SecurityFilterChain` cho MCP HTTP endpoint bằng Spring Security và OAuth2 Resource Server JWT.
3. Xác định cách kiểm issuer, audience, expiry, scope và các claims đáng tin cậy của token.
4. Thiết kế CORS, CSRF, Origin/DNS rebinding và bảo vệ HTTPS/reverse proxy phù hợp.
5. Bảo vệ tất cả HTTP routes/methods của MCP transport, bao gồm SSE và quản lý phiên khi phiên bản hỗ trợ.
6. Truyền principal đã xác thực tới service mà không biến `userId`, `tenantId` hay `isAdmin` thành tool arguments do mô hình tạo.
7. Phân biệt HTTP `401`/`403`, lỗi công cụ, timeout và chính sách retry an toàn.
8. Kiểm thử endpoint và tích hợp Spring AI MCP Client với `ChatClient` trong hệ thống nhiều tenant.

## 1. Vì sao MCP endpoint cần ranh giới xác thực riêng?

Một ứng dụng hỗ trợ khách hàng có thể dùng `ChatClient` gọi MCP Server ở:

~~~text
https://mcp.example.test/mcp
~~~

MCP Server công bố:

- `get_order_status(orderId)`: tra cứu đơn hàng.
- `create_return_request(orderId, reason)`: tạo yêu cầu trả hàng.
- `search_policy(query)`: tìm chính sách được phép đọc.

Nếu endpoint HTTP không được bảo vệ, một người không được cấp quyền có thể gửi JSON-RPC bằng một HTTP client bất kỳ. Họ không cần phải đi qua ứng dụng chat hoặc chờ mô hình AI quyết định gọi tool.

~~~mermaid
flowchart LR
    A["MCP Client / ChatClient"] --> B["TLS + Gateway"]
    B --> C["Spring Security Filter Chain"]
    C --> D["MCP HTTP transport / JSON-RPC"]
    D --> E["Tool / Resource / Prompt handler"]
    E --> F["Domain authorization + tenant"]
    F --> G["Database hoặc internal API"]
~~~

Ở kiến trúc này, các bước kiểm soát độc lập:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Caller là ai và credential có hợp lệ? | Kiểm JWT issuer, chữ ký, expiry |
| **Endpoint authorization** | Caller có quyền đi vào `/mcp`? | Cần token hợp lệ hoặc scope kết nối |
| **MCP operation authorization** | Caller được dùng công cụ/tài nguyên nào? | Được `search_policy` nhưng không được `create_return_request` |
| **Object-level authorization** | Caller được thao tác bản ghi cụ thể không? | Không đọc đơn thuộc tenant khác |
| **Model data policy** | Thông tin trả về có được gửi cho model? | Chỉ gửi trạng thái đơn, không gửi token/email |

**MCP capabilities không phải permissions.** Server quảng bá `tools`, `resources` hoặc `prompts` chỉ nói rằng nó hỗ trợ loại chức năng đó. Tên tool, `description` và JSON Schema không tự ngăn một caller không đủ quyền.

## 2. Xác định endpoint, transport và phiên bản

Không nên viết rule bảo mật trước khi biết đường vào thực tế.

| Transport | Đường vào | Cách bảo vệ |
| --- | --- | --- |
| Streamable HTTP/WebMVC | HTTP routes, thường có `POST` và có thể `GET`/`DELETE` | Servlet `SecurityFilterChain` |
| Streamable HTTP/WebFlux | HTTP reactive pipeline | `SecurityWebFilterChain` |
| SSE/HTTP legacy | Đường mở stream và đường gửi message tùy phiên bản | Bảo vệ **cả hai** endpoint |
| STDIO | `stdin`/`stdout` của tiến trình con | Ranh giới host/process/hệ điều hành, không dùng HTTP filter chain |

Ví dụ trong bài sử dụng `/mcp` làm route. Một Spring AI MCP starter hoặc MCP Java SDK khác có thể dùng endpoint cấu hình hoặc nhiều path. **Phải xác nhận route sau context path và reverse proxy rewrite**, cả những endpoint phụ cho SSE hoặc message.

### 2.1. HTTP session không phải MCP session

Trong một số transport/protocol, header `Mcp-Session-Id` xác định phiên MCP. Nó không phải password, bearer token hoặc bằng chứng caller là admin. Spring Security có thể dùng `SessionCreationPolicy.STATELESS` mà MCP transport vẫn quản lý session riêng.

Phân biệt:

- HTTP Security session: cách Spring Security lưu `Authentication` nếu có.
- MCP transport session: trạng thái kết nối/trao đổi theo MCP SDK khi phiên bản hỗ trợ.
- Business identity: subject/tenant/scopes được xác thực.

Không suy diễn quyền chỉ từ session ID hoặc JSON-RPC `id`.

### 2.2. Spring Security Resource Server khác OAuth Authorization Server

Trong HTTP authorization profile của các phiên bản MCP áp dụng OAuth, client có thể cần discovery, protected-resource metadata, bearer challenge và token audience/resource indicator theo đặc tả. Spring Security OAuth2 **Resource Server** chủ yếu giúp bảo vệ endpoint và xác minh access token; nó **không tự cấp token**, không đóng vai Authorization Server và không tự hoàn tất mọi metadata endpoint mà một MCP Client có thể cần.

Cần có Identity Provider và cấu hình/discovery tương ứng với **MCP protocol version, Spring AI và MCP Java SDK thực tế**. Không trộn luồng khởi tạo MCP legacy với luồng discovery của một phiên bản khác.

## 3. Threat model cho một MCP Server

Giả định ứng dụng có hai loại người gọi:

- Nhân viên hỗ trợ: được xem các đơn thuộc phạm vi quản lý và có thể tạo yêu cầu trả hàng.
- Trợ lý tri thức công khai: chỉ có quyền đọc chính sách công khai.

Các nguy cơ cần chống:

1. Gọi `/mcp` không token hoặc dùng token giả.
2. Dùng token hợp lệ nhưng **audience dành cho API khác**.
3. Dùng token đúng nhưng yêu cầu tool vượt scope.
4. Đặt `isAdmin: true` hoặc `tenantId` khác trong `tools/call.arguments`.
5. Dùng MCP session ID của người khác để nhận SSE notifications.
6. Gửi `Origin` giả/cross-origin hoặc lợi dụng local HTTP endpoint để DNS rebinding.
7. Lừa reverse proxy tin `X-Authenticated-User` do client tự gửi.
8. Chuyển access token MCP tới model qua prompt hoặc tool output.
9. User A và B dùng chung MCP Client nhưng bị trộn context.
10. Timeout tool ghi dữ liệu và retry tạo hai yêu cầu nghiệp vụ.

Tách trách nhiệm bảo mật theo nơi có đủ thông tin để thực thi: Spring Security hiểu HTTP và credential; domain service hiểu đối tượng, tenant, quyền; model không có nhiệm vụ xác thực.

## 4. Cấu hình dependency Spring Boot

Với một MCP HTTP Server dùng Spring Boot WebMVC, cần có Spring AI MCP Server starter đúng phiên bản cùng Spring Security và OAuth2 Resource Server.

Maven dependency bảo mật minh họa:

~~~xml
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
~~~

Gradle tương ứng:

~~~gradle
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
~~~

Spring AI BOM và Spring Boot dependency management sẽ quyết định version thích hợp. Tên starter MCP Server cụ thể phụ thuộc transport/dòng phát hành nên cần chọn theo dự án; không tự kết luận dependency bảo mật đã tạo sẵn MCP route.

## 5. Ví dụ `SecurityFilterChain` bảo vệ MCP HTTP endpoint

Giả định:

- MCP Server đang chạy **WebMVC**, route là `/mcp` và các path con.
- Mỗi HTTP request dùng `Authorization: Bearer ...`.
- Endpoint **không dùng cookie đăng nhập** và không dựa vào HTTP session để xác thực.
- Có OAuth2/JWT issuer đã cấu hình.
- Đây là ứng dụng MCP Server chuyên dụng; các route khác không được mở mặc định.

~~~java
package example.mcp.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class McpSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain mcpEndpoint(HttpSecurity http) throws Exception {
        http.securityMatcher("/mcp", "/mcp/**")
            .cors(Customizer.withDefaults())
            // Chỉ cho mô hình API bearer-only, không dùng cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.OPTIONS, "/mcp", "/mcp/**")
                .permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallback(HttpSecurity http) throws Exception {
        // Chỉ phù hợp server MCP chuyên dụng.
        // Tạo rule rõ ràng riêng nếu có actuator hoặc ứng dụng khác.
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
~~~

### 5.1. Phân tích cấu hình

- `securityMatcher` chọn **toàn bộ request** vào `/mcp` và `/mcp/**` cho filter chain chuyên dụng. Nếu transport thực tế còn `/sse` hay `/message`, cần thêm rule bao phủ chúng.
- `@Order(1)` đảm bảo chain MCP được chọn trước chain fallback.
- `anyRequest().authenticated()` yêu cầu có xác thực HTTP cho mọi HTTP method đi vào MCP route, trừ preflight `OPTIONS` được xử lý theo CORS.
- `oauth2ResourceServer().jwt()` yêu cầu xác minh access token qua JWT decoder.
- `SessionCreationPolicy.STATELESS` tránh lưu authentication trong HTTP session. **Không tắt MCP session**.
- `csrf.disable()` giới hạn trong chain MCP và **chỉ hợp lý với giả định bearer-only** ở trên.
- `fallback.denyAll` bảo vệ những path không được xác định. Với ứng dụng có API khác, thiết kế một chain khác đúng policy, không sửa thành `permitAll` tùy tiện.

Nếu dùng giao diện WebMVC có cookie/session ở đường khác, không vô hiệu CSRF toàn cục. Nếu MCP endpoint cũng chấp nhận cookie xác thực, phải thiết kế CSRF theo kiến trúc đó.

### 5.2. Endpoint rule không thay thế quyền tool

Cả `tools/list`, `tools/call`, `resources/read` và `prompts/get` có thể đi qua **cùng HTTP POST /mcp**. Một request matcher chỉ biết URL và HTTP method, không tự phân biệt JSON-RPC `method` hay `params.name`.

Muốn chặn `create_return_request`, service phải kiểm scope và quyền nghiệp vụ; không dựa vào `@Tool(description = "Chỉ dành cho quản trị viên")`.

## 6. Xác minh JWT: issuer, audience và scope

Ví dụ cấu hình:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test

mcp:
  security:
    audience: mcp-orders-api
~~~

`mcp.security.audience` là thuộc tính **do ứng dụng tự định nghĩa**. Chỉ có nó trong YAML không khiến Spring Security tự kiểm audience; phải viết validator hoặc dùng cấu hình audience tương ứng với phiên bản thực tế.

JWT hợp lệ minh họa có claims:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "support-user-42",
  "aud": ["mcp-orders-api"],
  "scope": "orders:read returns:write",
  "exp": 1900000000
}
~~~

Đây là payload minh họa không có chữ ký, **không được xem là access token thật**. Khi xác minh:

- Chữ ký và thuật toán phải hợp lệ theo cấu hình trust/JWK.
- `iss` phải thuộc issuer được tin.
- `aud` phải phù hợp MCP Server/resource hiện tại.
- `exp` và các ràng buộc thời gian khác phải hợp lệ.
- `scope` hoặc `scp`, nếu được dùng, phải ánh xạ sang authorities theo policy.
- Chính sách có thể yêu cầu kiểm token type, client hoặc các điều kiện OAuth bổ sung.

**Không tự giải mã Base64 JWT rồi tin `role` hoặc `tenantId` mà chưa xác minh chữ ký.**

### 6.1. Ví dụ validator audience riêng

Dùng API Spring Security hỗ trợ `NimbusJwtDecoder`:

~~~java
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

// Đặt trong @Configuration và truyền issuer/audience
// từ @ConfigurationProperties do ứng dụng quản lý.
@Bean
JwtDecoder jwtDecoder(McpJwtSettings settings) {
    String issuer = settings.issuer();
    String audience = settings.audience();

    NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(issuer).build();

    OAuth2TokenValidator<Jwt> validateAudience = jwt ->
        jwt.getAudience().contains(audience)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Invalid audience for MCP resource",
                    null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(issuer),
            validateAudience));

    return decoder;
}
~~~

`McpJwtSettings` là **class cấu hình tự định nghĩa** cần ánh xạ issuer/audience từ các giá trị tin cậy; không phải Spring AI API có sẵn. Với từng bản Spring Security, xác minh tên builder/validator và việc bean JWT decoder được resource server dùng thực sự.

Điểm cần kiểm thử: token có **issuer/chữ ký hợp lệ nhưng audience của một dịch vụ khác** phải bị từ chối. Không phát hành một token scope rộng, audience chung cho mọi MCP Server khi không có lý do và chính sách rõ ràng.

### 6.2. Kiểm quyền scope ở đâu?

Có thể yêu cầu scope kết nối tại HTTP endpoint nếu tất cả requests đều cần, nhưng scope nghiệp vụ cần được kiểm riêng:

| Công cụ | Scope minh họa | Kiểm tra bổ sung |
| --- | --- | --- |
| `get_order_status` | `orders:read` | Đơn thuộc tenant/owner được phép |
| `create_return_request` | `returns:write` | Điều kiện trả hàng, trạng thái đơn, idempotency |
| `search_policy` | `policies:read` nếu tài liệu nội bộ | Quyền trên từng tài liệu/collection |

Mặc định Spring Security có thể ánh xạ scope JWT thành authority dạng `SCOPE_...`, nhưng cách đọc claim và mapping tùy `JwtAuthenticationConverter` hoặc cấu hình thực tế. Không suy rằng `role=ADMIN` do client tự thêm vào JSON-RPC sẽ thành Spring Security authority.

## 7. CORS, Origin và DNS rebinding

Khi browser gọi MCP endpoint, phải xác định origin được phép. Nhưng cần phân biệt:

- **CORS**: chính sách trình duyệt về việc script cross-origin có thể đọc response hay không.
- **Origin validation**: kiểm soát nguồn request phù hợp với quy tắc transport; cần đặc biệt xem xét DNS rebinding ở local server.
- **Authentication**: kiểm danh tính qua credential thật.
- **Authorization**: kiểm quyền trên thao tác và dữ liệu.

CORS **không chặn được mọi non-browser client**. `curl` có thể không gửi `Origin` hoặc tự đặt header tùy ý.

### 7.1. Ví dụ CORS allowlist

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource mcpCorsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://assistant.example.test"));
    cors.setAllowedMethods(
        List.of("GET", "POST", "DELETE", "OPTIONS"));
    cors.setAllowedHeaders(
        List.of("Authorization", "Content-Type", "Accept",
                "MCP-Protocol-Version", "Mcp-Session-Id",
                "Last-Event-ID"));
    cors.setExposedHeaders(List.of("Mcp-Session-Id"));
    cors.setAllowCredentials(false);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/mcp", cors);
    source.registerCorsConfiguration("/mcp/**", cors);
    return source;
}
~~~

Origin ở đây là miền mẫu, không phải một domain được khuyến nghị mặc định. Nếu chỉ có backend-to-backend clients, thường không cần mở CORS.

Nếu có browser dùng cookie/auth tự động đính kèm, `setAllowCredentials(false)` và tắt CSRF không còn phù hợp; phải thiết kế browser/BFF hoặc chính sách cookie + CSRF rõ ràng.

### 7.2. Origin policy không thay thế CSRF hoặc authentication

Với MCP HTTP local:

1. Bind vào `127.0.0.1` nếu chỉ cần client cùng máy.
2. Kiểm `Origin` theo yêu cầu của MCP transport và chính sách, từ chối nguồn không được phép.
3. Xác định trusted hosts/proxies; đừng tin `Host` hoặc `X-Forwarded-Host` do client bất kỳ gửi.
4. Không cho phép wildcard origins với thông tin đăng nhập nhạy cảm.
5. Không giả định “chạy trên localhost” nghĩa là trang web/extension bất kỳ đều đáng tin.
6. Bảo vệ đường vào bằng token và giới hạn quyền tool/resource ngay cả khi Origin hợp lệ.

Spring Security `cors(...)` là một phần, không tự đảm bảo toàn bộ bảo vệ DNS rebinding; cần test theo cấu hình MCP SDK, web layer và proxy thực tế.

## 8. CSRF và session: lựa chọn đúng mô hình xác thực

CSRF đặc biệt quan trọng khi **trình duyệt tự gắn** credential, chẳng hạn cookie. Với MCP endpoint chỉ nhận bearer access token trong header Authorization và không dựa trên cookie session, cấu hình tắt CSRF **riêng chain MCP** thường phù hợp.

Tuy nhiên, các điều kiện phải đồng thời đúng:

- Token chỉ được gửi theo cách client chủ động kiểm soát và được bảo vệ khỏi XSS/đánh cắp.
- MCP endpoint không có đường xác thực dự phòng bằng cookie/session.
- Origin/CORS, browser storage và network controls được đánh giá.
- Các API khác dùng cookie vẫn bật CSRF thích hợp.
- Không đặt access token trong query string làm lộ vào browser history, access logs và referrers.

`SessionCreationPolicy.STATELESS` của Spring Security không tự xóa MCP transport sessions. `Mcp-Session-Id` không phải danh tính; kiểm credential khi từng HTTP request/stream cần xác thực.

## 9. Bảo vệ đầy đủ POST, GET, DELETE và SSE

Với các phiên bản Streamable HTTP hỗ trợ:

- `POST /mcp` dùng để gửi bản tin MCP.
- `GET /mcp` có thể mở stream SSE nhận notification.
- `DELETE /mcp` có thể đóng session.
- Những endpoint/HTTP methods khác phụ thuộc transport và phiên bản MCP.

**Không chỉ bảo vệ POST rồi để GET stream mở công khai.** Nếu SSE có notification gắn với một người dùng hoặc tenant, việc bỏ xác thực GET có thể làm lộ dữ liệu.

### 9.1. SSE cần chính sách riêng về thời hạn và quyền

Khi stream kéo dài:

- Xác thực yêu cầu mở stream.
- Gắn principal/tenant/transport session đúng người nhận.
- Không phát notification của tenant A tới user B.
- Đánh giá token expiry, quyền bị thu hồi và cách chấm dứt stream theo kiến trúc.
- Reconnect phải xác thực lại theo request mới.
- Không gửi bearer token qua URL query chỉ để mở stream dễ hơn.

Cấu hình reverse proxy minh họa cho stream:

~~~nginx
location /mcp {
    proxy_pass http://mcp_backend;
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;
}
~~~

`300s` chỉ là số minh họa; phải chọn theo timeout proxy, ingress, MCP Client và hành vi stream. Việc tắt buffering không tự làm endpoint an toàn, và có thể cần bảo vệ nhiều đường SSE/message khác tùy transport.

### 9.2. HTTP 401 trước MCP decoder không phải lỗi JSON-RPC

Nếu request không có token, Spring Security có thể trả ngay `401 Unauthorized`, trước khi JSON-RPC parser nhìn thấy `tools/call`. Khi ấy response **không bắt buộc có cấu trúc `CallToolResult.isError`**.

Điều này giúp phân loại lỗi chính xác, tránh xử lý 401 như tool business error mà model tự giải quyết.

## 10. Spring Security WebFlux: dùng filter chain reactive

Với MCP Server chạy WebFlux, dùng `ServerHttpSecurity` và `SecurityWebFilterChain`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

// Đặt trong class @Configuration có @EnableWebFluxSecurity.
@Bean
@Order(1)
SecurityWebFilterChain mcpReactiveChain(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            ServerWebExchangeMatchers.pathMatchers(
                "/mcp", "/mcp/**"))
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers(HttpMethod.OPTIONS, "/mcp", "/mcp/**")
            .permitAll()
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()))
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .build();
}
~~~

Đây là **chính sách cốt lõi** cho API bearer-only; trong ứng dụng thật còn cần CORS/Origin, decoder phù hợp và **fallback chain** bảo vệ routes khác. Đừng trộn `HttpSecurity` của WebMVC vào server reactive rồi tin rằng nó bảo vệ route WebFlux.

### 10.1. Reactive context không phải ThreadLocal cố định

Spring WebFlux truyền security context qua reactive pipeline. Một callback MCP có thể chạy trên scheduler hoặc executor khác. Không giả định `SecurityContextHolder.getContext()` trên mọi thread đều có principal của HTTP request ban đầu.

Khi rời reactive chain, capture context an toàn hoặc dùng cơ chế propagation được framework hỗ trợ. Không lưu `currentUser`, `currentTenant` hoặc token vào mutable singleton dùng chung nhiều request.

## 11. Đưa verified principal tới service, không đưa vào arguments của model

Một MCP tool call hợp lý:

~~~json
{
  "jsonrpc": "2.0",
  "id": "req-42",
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-108"
    }
  }
}
~~~

`params.arguments` chỉ có dữ liệu để model chọn thao tác. Nó không chứa `tenantId`, `role`, `isAdmin` hay bearer token.

### 11.1. Context bất biến của ứng dụng

~~~java
import java.util.Set;

public record VerifiedCaller(
        String subjectId,
        String tenantId,
        Set<String> scopes) {

    public VerifiedCaller {
        if (subjectId == null || subjectId.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Invalid trusted caller");
        }
        scopes = Set.copyOf(scopes);
    }

    public boolean hasScope(String scope) {
        return scopes.contains(scope);
    }
}
~~~

`VerifiedCaller` là **kiểu ứng dụng tự định nghĩa**. Tạo nó từ JWT/principal đã xác minh và từ tenant **được caller ủy quyền**, không từ request `_meta` hoặc tool arguments.

### 11.2. Business service thực thi quyền trên đối tượng

~~~java
public final class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderStatusDto getOrderStatus(
            String orderId, VerifiedCaller caller) {

        if (!caller.hasScope("orders:read")) {
            throw new SecurityException("FORBIDDEN");
        }
        if (orderId == null || !orderId.matches("DH-[0-9]{1,12}")) {
            throw new IllegalArgumentException("INVALID_ORDER_ID");
        }

        return repository
            .findVisibleOrder(
                caller.tenantId(),
                caller.subjectId(),
                orderId)
            .orElseThrow(() ->
                new IllegalArgumentException("ORDER_NOT_FOUND"));
    }
}
~~~

`OrderRepository` và `OrderStatusDto` là class ứng dụng minh họa. Repository phải bảo đảm không trả đơn thuộc tenant/owner trái quyền; `orders:read` không đủ để cho phép xem mọi đơn trong hệ thống.

### 11.3. Adapter theo MCP Java SDK thực tế

~~~text
HTTP Security:
  validate Bearer JWT
  -> verified Authentication / principal

MCP Server adapter:
  capture principal của chính invocation
  -> build VerifiedCaller(subject, allowedTenant, scopes)

Tool handler:
  validate orderId từ arguments
  -> orderService.getOrderStatus(orderId, caller)
  -> trả DTO tối thiểu đã được phép
~~~

**Không coi Spring AI `ToolContext` tự động chứa HTTP headers hay principal của MCP Server.** `ToolContext` thuộc Spring AI tool callback; MCP server exchange/context của MCP Java SDK phụ thuộc version và transport. Cần xác minh điểm tích hợp thực tế từ Javadoc/source của dependency, không bịa getter như `exchange.getHttpHeaders()`.

Với WebFlux hoặc xử lý async, truyền context bất biến như tham số, hoặc dùng propagation đúng; không lấy danh tính của request khác từ một ThreadLocal/singleton.

## 12. Các quy tắc bổ sung cho từng chức năng MCP

| Lời gọi | Policy cần kiểm |
| --- | --- |
| `tools/list` | Chỉ công bố tools mà caller được phép biết nếu policy yêu cầu |
| `tools/call` tra cứu | Scope, input và quyền đối tượng tại service |
| `tools/call` ghi dữ liệu | Scope ghi, nghiệp vụ, xác nhận/idempotency khi cần |
| `resources/list` | Không lộ danh mục bí mật của tenant khác |
| `resources/read` | Kiểm quyền với URI tại thời điểm đọc |
| `resources/subscribe` | Kiểm quyền lúc đăng ký và khi phát cập nhật |
| `prompts/list` và `prompts/get` | Không lộ nội dung prompt nội bộ trái quyền |
| Sampling/elicitation tùy chọn | Kiểm capability, policy, thông tin gửi model và tương tác người dùng |

MCP tools, resources và prompts đều có thể chia sẻ một endpoint HTTP. Không thể thay kiểm quyền operation bằng một `requestMatcher(HttpMethod.POST, "/mcp")` thuần túy.

### 12.1. Không gửi token đi nhầm nơi

`ChatClient` có thể gọi model provider, còn MCP Client gọi MCP Server. Token MCP **không cần đi vào model prompt**. Lưu nó trong credential/transport layer được bảo vệ.

Nếu MCP Server A cần gọi backend B, không chuyển thẳng token dành cho A tới B khi không có delegation hợp lệ. Cân nhắc OAuth token exchange/on-behalf-of với audience và scope đúng; nếu không, server có thể trở thành “confused deputy” dùng quyền quá rộng.

### 12.2. Client dùng chung cho nhiều người dùng

Trong một Spring Boot application, nhiều HTTP requests có thể dùng chung một `ChatClient` bean và một MCP Client/transport. Nếu mọi lời gọi sử dụng token admin toàn cục, MCP Server chỉ biết danh tính service đó.

Có hai mô hình cần phân biệt:

- **Service identity:** MCP Client chạy dưới service account với quyền tối thiểu; policy theo user cuối phải được thiết kế thêm trong ứng dụng theo ranh giới tin cậy.
- **Delegated user identity:** mỗi request mang credential đúng user với audience/scope hợp lệ; không trộn token hoặc session giữa requests.

Không dùng singleton mutable `currentToken` hay `currentTenant`. Test nhiều user đồng thời, nhất là khi callback được tạo theo từng request trong các phiên bản Spring AI/MCP SDK có client scope khác nhau.

## 13. Reverse proxy, TLS và trusted headers

Spring Security xác minh request đi vào JVM, nhưng hệ thống còn nhiều tầng mạng:

~~~text
MCP Client --HTTPS--> Gateway/Reverse proxy
                         |
                   HTTPS/mTLS hoặc mạng được bảo vệ
                         |
                    Spring Boot MCP Server
                         |
                    Domain service
~~~

Cần xác định:

- TLS kết thúc ở gateway hay ở Spring Boot?
- Backend có được phép nhận kết nối trực tiếp ngoài gateway không?
- Gateway xác thực thay backend hay chỉ chuyển `Authorization`?
- Những headers `Forwarded`, `X-Forwarded-*`, `X-Authenticated-User` được tin từ đâu?
- Có phải strip headers do caller tự gửi trước khi gateway viết lại không?
- Load balancer có giữ session/stream đúng backend theo transport không?
- Token/PII có bị ghi vào access logs, traces hay debug logs không?

Một header `X-Tenant-Id: tenant-b` do client gửi không được coi là tenant đã xác thực. Nếu gateway cung cấp trusted identity, phải khóa đường bypass và thiết kế cơ chế tin cậy rõ ràng.

### 13.1. Bảo vệ endpoint local

Nếu chỉ dùng MCP Server trên máy phát triển:

- Bind loopback `127.0.0.1` thay vì `0.0.0.0` nếu không cần public.
- Kiểm Origin và Host theo policy phù hợp với MCP HTTP.
- Tránh cấu hình `permitAll()` chỉ vì “chạy local”.
- Giới hạn quyền của tools với filesystem, shell, database và mạng nội bộ.
- Không để một website độc hại dùng DNS rebinding điều khiển local endpoint.

### 13.2. Tránh rò dữ liệu qua observability

Logs nên ghi metadata tối thiểu:

~~~text
traceId=xyz tool=get_order_status status=denied
latencyMs=15 subject=<masked> source=mcp-http
~~~

Không log bearer token, refresh token, cookie, raw JWT, PII, nguyên tool result, request body nhạy cảm hoặc system prompts có bí mật. Kiểm cả gateway logs, Spring Security logs, SDK tracing và model-request tracing.

## 14. Hiểu lỗi HTTP và lỗi MCP

| Tình huống | Lớp xử lý | Hành vi mong đợi |
| --- | --- | --- |
| Không có token | Spring Security | `401 Unauthorized` |
| Token sai issuer/chữ ký/audience/expiry | JWT decoder/resource server | `401` |
| Token hợp lệ nhưng thiếu quyền endpoint | Spring Security | `403 Forbidden` |
| Token hợp lệ nhưng gọi tool không được phép | Handler/service | Từ chối theo hợp đồng; không lộ dữ liệu |
| `orderId` không hợp lệ | Tool validation | Lỗi đầu vào rõ ràng |
| Đơn thuộc tenant khác | Object-level authorization | Từ chối, tránh tiết lộ sự tồn tại của đơn |
| Server tạm unavailable | HTTP transport/proxy | Lỗi tạm thời, retry có điều kiện |
| Tool ghi đã commit nhưng client timeout | Domain/transport | Không retry mù; kiểm idempotency/trạng thái |

Khi Spring Security chặn **trước MCP decoder**, client nhận HTTP 401/403 chứ không nhất thiết là JSON-RPC error hay `CallToolResult.isError`. Khi lỗi xảy ra **bên trong tool**, biểu diễn lỗi phụ thuộc hợp đồng MCP SDK/ứng dụng.

**Không chuyển HTTP 401 thành “server chưa sẵn sàng”** rồi retry vô hạn. 401 thường yêu cầu xác thực mới; 403 thường liên quan quyền; 404 có thể do sai endpoint. Retry 401/403 không tạo quyền mới.

### 14.1. Bearer challenge và MCP OAuth metadata

Trong những phiên bản MCP HTTP yêu cầu OAuth, response `401` có thể phải kèm `WWW-Authenticate` chỉ dẫn đến protected resource metadata theo quy tắc đặc tả. Resource Server của Spring Security **không tự động bảo đảm đủ mọi discovery endpoint và challenge đặc thù MCP**.

Khi cần client OAuth tự động, hãy:

1. Xác định phiên bản MCP authorization được hỗ trợ.
2. Cấu hình identity provider/authorization server tin cậy.
3. Định nghĩa protected resource URI, audience/resource indicator và scopes.
4. Bảo đảm bearer challenge/metadata endpoints theo giao thức hiện hành.
5. Kiểm token được cấp cho đúng resource và thời hạn.
6. Thử client thật từ đăng nhập/nhận token đến kết nối MCP.

Không tự chế một OAuth discovery document không khớp đặc tả chỉ để “vượt qua” bước khởi tạo.

## 15. Ma trận kiểm thử bảo mật endpoint

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| S1 | `POST /mcp` không bearer | HTTP 401 |
| S2 | Token đã hết hạn | HTTP 401 |
| S3 | Token issuer sai | HTTP 401 |
| S4 | Token issuer hợp lệ nhưng audience sai | HTTP 401 |
| S5 | Token hợp lệ và policy endpoint đạt | Đi vào MCP decoder |
| S6 | Thiếu scope endpoint nếu chain yêu cầu | HTTP 403 |
| S7 | `GET /mcp` SSE không token | Không mở stream nhạy cảm |
| S8 | `DELETE /mcp` không token | Không điều khiển phiên của người khác |
| S9 | Browser preflight từ origin cho phép | CORS policy áp dụng đúng |
| S10 | Origin không cho phép hoặc Host giả | Từ chối theo Origin/Host policy |
| S11 | Client gửi `isAdmin: true` trong tool arguments | Không được nâng quyền |
| S12 | Tenant A cố đọc đơn của B | Bị chặn, không lộ dữ liệu |
| S13 | Token chỉ `orders:read` gọi tool ghi | Bị từ chối tại service |
| S14 | `resources/read` URI trái quyền | Không trả nội dung |
| S15 | Session ID hợp lệ nhưng token hết hạn | Vẫn bị chặn |
| S16 | Hai user gọi song song qua client dùng chung | Không trộn token/tenant |
| S17 | Header `X-Authenticated-User` giả qua gateway | Không trở thành principal |
| S18 | SSE reconnect sau token hết hạn | Xác thực lại, không phát trái quyền |
| S19 | Debug/tracing bật | Không lộ token hoặc PII |
| S20 | Nâng SDK/đổi endpoint path | Filter chain vẫn bảo vệ mọi route thực tế |

### 15.1. Dùng curl kiểm ranh giới HTTP

Không token:

~~~bash
curl -i -X POST "https://mcp.example.test/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
~~~

**Kỳ vọng: HTTP 401** khi endpoint yêu cầu bearer token. Đây là test ranh giới HTTP, không phải phiên MCP legacy hoàn chỉnh.

Có token thử nghiệm:

~~~bash
curl -i -X POST "https://mcp.example.test/mcp" \
  -H "Authorization: Bearer <TEST_ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
~~~

`<TEST_ACCESS_TOKEN>` là placeholder; không đưa secret thật vào terminal history, log hoặc file công khai. Sau xác thực, request đơn lẻ `tools/list` có thể cần handshake/session/protocol metadata tùy MCP version. Vì vậy HTTP `400` hoặc lỗi MCP ở bước sau **không tự chứng minh JWT authentication bị hỏng**.

### 15.2. Kiểm thử end-to-end

1. Khởi động Spring AI MCP Server với security chain và JWT decoder.
2. Xác nhận URL/HTTP methods của MCP transport và rule cho mọi đường.
3. Dùng MCP Client tương thích, hoàn thành handshake/discovery đúng protocol.
4. Gọi `tools/list`, `tools/call`, `resources/read` bằng token có quyền.
5. Lặp lại với token sai issuer/audience, thiếu quyền, user khác tenant.
6. Thử SSE GET, session reuse/expiry, reconnect và proxy headers.
7. Kiểm tra domain service có nhận verified principal đúng request.
8. Test đồng thời để phát hiện mutable security context hoặc token bị chia sẻ.
9. Kiểm serialized model requests, traces và logs để bảo đảm credential không vượt sang mô hình.
10. Chạy lại toàn bộ khi nâng Spring Security, Spring AI hoặc MCP Java SDK.

**Kiểm cả dữ liệu tại database**, không chỉ HTTP status. Một response 403 đúng không chứng minh service đã không truy vấn trái quyền trước đó.

## 16. Bài thực hành: MCP Server đa tenant với JWT

**Bối cảnh:** Xây dựng MCP Server Spring Boot ở `/mcp`, công bố `get_order_status`, `create_return_request` và `search_policy`; một ứng dụng `ChatClient` dùng MCP Client để gọi tools thay mặt nhân viên hỗ trợ.

**Yêu cầu:**

1. Xác định transport WebMVC hay WebFlux, route thực tế, SSE và MCP protocol version.
2. Thêm Spring Security/OAuth2 Resource Server, cấu hình issuer và audience được kiểm qua JWT decoder.
3. Xây dựng security chain bao phủ GET/POST/DELETE trên MCP endpoint, fallback deny-all hoặc rule rõ cho route khác.
4. Nếu có browser trực tiếp kết nối, định nghĩa CORS allowlist, Origin/Host policy và CSRF phù hợp phương án credential.
5. Tạo `VerifiedCaller` bất biến từ principal đã xác thực, truyền đúng invocation tới tool/service.
6. Chỉ công bố `orderId`, `reason` và tham số nghiệp vụ thật trong tool schema; không có `role`, `isAdmin`, `tenantId` hay access token do model đề xuất.
7. Ở service, kiểm scope `orders:read`/`returns:write` và object-level tenant/ownership trước truy vấn/thay đổi.
8. Trả DTO đã giảm dữ liệu cho `ChatClient`, không chứa email, token, internal notes không cần thiết.
9. Test S1–S20, bao gồm kiểm Origin, gateway spoofed header, sai audience và nhiều tenant đồng thời.
10. Với tool ghi, triển khai idempotency hoặc trạng thái giao dịch để không tạo bản ghi trùng sau timeout.
11. Kiểm công cụ, logs, session và model payload không làm lộ credential hoặc dữ liệu nhạy cảm.
12. Viết quyết định bảo mật cho trường hợp server STDIO: identity/trust của host/process và quyền hệ điều hành, không dựa vào HTTP chain.

**Tiêu chí hoàn thành:** caller không xác thực bị chặn **trước** MCP transport; token khác audience không dùng được; mọi đường MCP có policy; tools/resources có quyền nghiệp vụ độc lập; không rò dữ liệu giữa tenants; OAuth client và server dùng đúng phiên bản; test vừa bao quát HTTP security vừa kiểm database và model request.

## 17. Tự kiểm tra

**1. Nếu Spring Security đã yêu cầu `authenticated()` cho `/mcp`, vì sao vẫn cần kiểm quyền ở service?**  
Vì authenticated chỉ xác nhận danh tính. Caller có thể thiếu scope hoặc không được phép xem một đơn hàng cụ thể.

**2. JWT hợp lệ về chữ ký nhưng `aud` là API khác. MCP Server có nên nhận?**  
Không. Phải kiểm audience/resource theo policy để tránh dùng nhầm token.

**3. `Mcp-Session-Id` có thể dùng thay `Authorization: Bearer` không?**  
Không. Session transport không tự chứng minh danh tính/quyền.

**4. Có nên đưa `isAdmin`, `role` hoặc access token vào arguments để LLM tự chọn?**  
Không. Các giá trị đó phải đến từ nguồn xác thực, không từ model.

**5. CORS có ngăn mọi client HTTP gửi request giả mạo không?**  
Không. CORS là chính sách browser; còn cần bearer authentication, Origin/Host policy và mạng bảo vệ.

**6. Vì sao có thể tắt CSRF riêng cho MCP endpoint bearer-only mà không nên tắt cho toàn ứng dụng?**  
Vì những route dùng cookie/session có nguy cơ CSRF khác; cấu hình phải theo credential thực tế.

**7. Bảo vệ POST mà bỏ GET SSE có thể gây vấn đề gì?**  
Stream có thể lộ notifications/metadata hoặc tạo truy cập trái quyền. Mọi route/method MCP cần policy.

**8. `ToolContext` có luôn chứa HTTP principal đã xác thực ở MCP Server không?**  
Không. Spring AI tool context và MCP SDK request context là khái niệm khác; cần adapter đúng phiên bản.

**9. HTTP `401` và `CallToolResult.isError` có phải cùng một loại lỗi?**  
Không. HTTP 401 có thể xảy ra trước MCP parser; lỗi tool xảy ra sau khi request đi vào handler.

**10. Khi tool tạo yêu cầu trả hàng timeout, client có thể retry ngay không?**  
Không mặc nhiên. Server có thể đã commit; cần idempotency và kiểm trạng thái giao dịch.

## Tài liệu đối chiếu

- Spring Security Reference — OAuth2 Resource Server JWT: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html
- Spring Security Reference — HTTP Authorization: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security Reference — Reactive Resource Server: https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html
- Spring AI Reference — MCP Server Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- Model Context Protocol Specification: https://modelcontextprotocol.io/specification/

Đối chiếu đặc tả MCP authorization và API Spring Security/Spring AI của **phiên bản đang sử dụng** trước khi đưa mã ví dụ vào production. Cấu hình mẫu giả định HTTP bearer/JWT; STDIO, cookie-based browser sessions và các bản giao thức MCP khác cần quyết định riêng.

## Ghi nhớ

**Spring Security là ranh giới xác thực của HTTP endpoint; MCP handler và domain service là ranh giới phân quyền thao tác và dữ liệu.** Với MCP Server HTTP, cần xác minh JWT issuer/audience/expiry, giới hạn filter chain đúng route, bảo vệ GET/POST/SSE/DELETE nếu được hỗ trợ, dùng TLS, CORS/Origin và CSRF phù hợp. Không xem `Mcp-Session-Id`, capabilities, JSON-RPC `id` hay tool arguments của model là identity. Principal phải được capture đúng **mỗi lời gọi**, scope và quyền đối tượng phải được kiểm tại nguồn dữ liệu, token không được đưa vào prompt hoặc tool result. Chỉ coi kết nối MCP an toàn khi **kiểm thử ranh giới HTTP, nghiệp vụ, đa tenant và luồng model thực tế đều đạt yêu cầu**.
