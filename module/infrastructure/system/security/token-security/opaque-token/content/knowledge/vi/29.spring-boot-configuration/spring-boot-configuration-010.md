# Kiểm tra cấu hình Spring Boot cho opaque token: từ property đến xác minh thực tế

Trong hệ thống **OAuth 2.0 Resource Server**, cấu hình Spring Boot không chỉ là vài dòng `application.yml`. Một ứng dụng có thể khởi động thành công nhưng **chưa xác minh access token đúng cách**, hoặc đang kiểm token hợp lệ mà **quên audience, scope, quyền trên dữ liệu, thời hạn thu hồi và xử lý lỗi Authorization Server**. Với **opaque access token**, sự khác biệt này đặc biệt quan trọng vì Resource Server (RS) thường **không tự đọc được claim trong token**: nó cần kiểm trạng thái thông qua **token introspection (RFC 7662)**.

**Kiểm tra cấu hình Boot** là kiểm chứng có hệ thống rằng các lớp **dependency → property binding → Spring Security filter chain → introspection → authorization → vận hành** phù hợp với mô hình bảo mật. Bài thuộc chương **Spring Boot configuration** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, kết nối các chủ đề opaque token, so sánh JWT, scope, audience, expiry, revocation, caching và khả năng chịu lỗi.

Các ví dụ tập trung vào **Spring Boot sử dụng Spring Security trên Servlet/Spring MVC**, Java DSL của Spring Security hiện đại. Tên package, bean và một số API có thể thay đổi giữa Spring Security 6.x/7.x hoặc các bản Boot tương ứng; cần đối chiếu **tài liệu đúng phiên bản mà dự án đã khóa** trước khi copy code. Không có đoạn cấu hình nào ở đây tự thay thế kiểm thử tích hợp.

> **Bất biến bảo mật:** **Khởi động thành công không có nghĩa cấu hình bảo mật đúng.** Cần chứng minh rằng request không token bị chặn, token `active:false` bị chặn, token đúng được nhận **chỉ khi** audience/scope/quyền phù hợp, và khi AS không khả dụng hệ thống **không tự cấp quyền**.

## 1. Kiểm tra cấu hình Boot phải trả lời những câu hỏi nào?

Một checklist có ích nên tách thành **bốn tầng xác minh**:

| Tầng | Câu hỏi phải trả lời | Minh chứng mong muốn |
| --- | --- | --- |
| **1. Khởi tạo** | Có đúng dependencies và auto-configuration cho **opaque Resource Server** không? | Bean/filter chain được tạo, không xung đột JWT/session |
| **2. Cấu hình** | `introspection-uri`, RS credential, profile, TLS và property precedence có đúng không? | Giá trị không nhạy cảm được xác minh; secret có mặt mà không bị in ra |
| **3. Xác thực và phân quyền** | Bearer token đi qua introspection, scope và audience được kiểm chưa? | Test 401, 403 và happy path đúng |
| **4. Vận hành** | AS timeout, token revoke, cache stale, secret rotation, proxy và log được xử lý thế nào? | Fault-injection tests, monitoring, runbook, revocation SLO |

Đặt câu hỏi kiểm tra theo dạng **một giả định → một phép thử → một kết luận**. Ví dụ, “đã nhập URI introspection” không chứng minh Spring Security **thực sự gọi URI đó**; phải có integration test xác minh AS test stub nhận được request.

### Những điều không phải bằng chứng đầy đủ

- Console có dòng “Started Application” hoặc HTTP server mở cổng.
- Health endpoint trả `200 OK`.
- Một controller tự đọc header `Authorization` rồi in ra token.
- MockMvc test dùng `with(opaqueToken())` và trả 200, nhưng không kiểm AS thật.
- AS trả HTTP 200 cho introspection mà code **không kiểm JSON `active`**.
- Một request có scope hợp lệ tới API **không thuộc `aud`** vẫn được cho qua.

## 2. Kiến trúc và ranh giới tin cậy cần xác minh

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant GW as API Gateway / Proxy
    participant RS as Spring Boot Resource Server
    participant AS as Authorization Server
    C->>GW: HTTPS Authorization: Bearer opaque T1
    GW->>RS: Request tới upstream đáng tin
    RS->>RS: BearerTokenAuthenticationFilter
    RS->>AS: POST /introspect, xác thực RS caller
    AS-->>RS: active, scope, aud, exp, sub... theo policy
    RS->>RS: Tạo Authentication khi token hợp lệ
    RS->>RS: Kiểm audience + scope + quyền tài nguyên
    RS-->>C: API response / 401 / 403 / lỗi phụ thuộc
```

Kiểm tra được **ai tin ai**:

1. Client có thể trình token nhưng **không được tự khai** user ID, role, audience hay scope có hiệu lực.
2. Gateway cần chuyển tiếp `Authorization` đúng upstream, bảo vệ kết nối nội bộ, không log raw bearer secret.
3. RS tin **Authorization Server đã cấu hình**, không tin một introspection URI do caller gửi trong header.
4. AS xác thực/phân quyền **RS introspection caller**; không công bố metadata token tùy ý cho Internet.
5. RS vẫn thực hiện **object-level authorization** với dữ liệu nghiệp vụ, không chỉ dựa vào `active:true`.

**Opaque token không đồng nghĩa encrypted JWT.** Client/RS không dựa vào việc decode payload để lấy quyền. AS giữ trạng thái và trả metadata đã được xác minh theo hợp đồng, có thể bị ảnh hưởng bởi cache/replication hoặc chính sách quyền của introspection caller.

## 3. Kiểm dependencies: Spring Boot có thực sự ở chế độ Resource Server?

Với Maven, dependency điển hình:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

Đây là **đoạn POM minh họa**, giả định dự án dùng Spring Boot dependency management tương ứng; nó không phải một file POM đầy đủ. Với reactive/WebFlux, cần áp dụng tài liệu Security WebFlux, không copy cấu hình Servlet.

| Kiểm tra dependency | Vì sao quan trọng |
| --- | --- |
| Spring Boot và Spring Security có **phiên bản tương thích** | Tránh thiếu DSL/API, xung đột classpath |
| Có Resource Server module phù hợp | Cần bearer authentication filter/provider |
| Có Spring Security module cho OAuth2 opaque token | Cần `OpaqueTokenIntrospector` và authentication integration |
| Không trộn thư viện xác thực custom thiếu kiểm thử | Một filter tự đọc Bearer có thể bypass introspection |
| Nếu cần test, thêm `spring-security-test` | MockMvc integration với Security context |
| Nếu dùng Bean Validation để fail fast | Cần dependency validation thích hợp, không giả định luôn có |

Không ép thêm một JWT decoder rồi **tự fallback sang JWT** nếu opaque introspection thất bại. Việc nhận token theo nhiều profile/issuer là **quyết định security architecture**, cần xác minh độc lập từng token type.

**Cách xác minh:** quan sát bean/filter chain thực trong ứng dụng test, chạy request không token và token giả, kiểm nó có đi qua authentication flow mong muốn. Việc chỉ có một thư viện trên classpath **không bảo đảm filter chain đã được cấu hình đúng**.

## 4. Bộ property tối thiểu: những gì phải kiểm trong application.yml

Trong Spring Boot Resource Server cấu hình opaque token, nhóm property cốt lõi:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

**Giải nghĩa chính xác:**

| Property | Ý nghĩa | Điều cần kiểm |
| --- | --- | --- |
| `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | URL AS introspection endpoint | HTTPS, đúng issuer/tenant/environment, không lấy từ client |
| `spring.security.oauth2.resourceserver.opaquetoken.client-id` | Danh tính **RS khi gọi introspection** | AS cấp quyền introspection cho RS này |
| `spring.security.oauth2.resourceserver.opaquetoken.client-secret` | Credential RS tại introspection endpoint | Được inject an toàn; không hard-code/log |

Trong ví dụ, `orders-api-introspection` **khác** `client_id=sales-portal` có thể xuất hiện trong metadata của token do AS cấp. Việc nhầm hai client ID dễ gây lỗi cấp quyền hoặc lộ secret.

Với một custom `OpaqueTokenIntrospector`, một số property có thể không được Boot tự sử dụng nữa; cần kiểm **bean nào thực sự được wire**. Không lấy việc property tồn tại làm bằng chứng một custom filter đang dùng nó.

### Các lỗi đánh máy phổ biến

```yaml
# SAI: viết nhầm nested key, Boot có thể không bind như mong muốn.
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:                # không phải key opaquetoken ở ví dụ này
          introspection-url: https://auth.example.test/oauth2/introspect
```

Một key lạ trong YAML không luôn tạo lỗi parse; ứng dụng có thể **khởi động với default hoặc bean khác**, tạo cảm giác cấu hình đã được áp dụng. Vì vậy cần xác minh **bound configuration và luồng gọi AS thật**.

## 5. Profiles, environment variables và thứ tự ưu tiên cấu hình

Spring Boot có nhiều **property sources**: file cấu hình, environment variables, system properties, command-line arguments, imports và cấu hình từ hạ tầng triển khai. Giá trị có hiệu lực sau khi bind có thể **khác** giá trị bạn đang nhìn trong một `application.yml`.

Ví dụ tách môi trường:

```yaml
# application.yml — những giá trị chung, không chứa credential thật
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

```yaml
# application-prod.yml — chỉ thêm endpoint theo môi trường
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.prod.example.test/oauth2/introspect
```

Đây là **hai file ví dụ trong tài liệu**, không phải chỉ thị tạo file ngoài phạm vi bài học. Profile `prod` cần được kích hoạt đúng theo cơ chế Spring Boot; không được dựa vào tên file rồi cho rằng mọi deployment đều đã bật profile.

Khi dùng environment variables theo relaxed binding, nhóm biến có thể được cung cấp bằng:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET
```

**Không in giá trị `...CLIENT_SECRET` khi chẩn đoán.** Chỉ xác minh: biến hiện diện, ứng dụng có thể xác thực với AS, phiên bản secret đúng và không có fallback giá trị development. Cần kiểm property precedence theo **phiên bản Spring Boot đang sử dụng**, thay vì coi `application-prod.yml` chắc chắn thắng mọi environment override.

### Cách nhận biết configuration drift

- Môi trường development gọi AS staging, nhưng production **bị override introspection URI bởi một environment variable cũ**.
- Container có đúng YAML nhưng secret mount chỉ hiện ở pod khác.
- Một Helm/deployment template dùng tên property `opaque-token` sai trong khi code vẫn hoạt động nhờ bean custom cũ.
- Profile `dev` bị kích hoạt ngoài ý muốn trong production.
- Hai phiên bản ứng dụng có chính sách audience/scope khác nhau trong lúc rolling deployment.

**Khuyến nghị:** có **kiểm tra cấu hình sau deploy** với các trường không nhạy cảm như profile, expected audience, URL host đã duyệt và security build version; secret chỉ được kiểm bằng **khả năng xác thực thành công trong kênh kiểm thử có kiểm soát**, không qua log giá trị.

## 6. Xác minh client secret, TLS và quyền introspection caller

Introspection là endpoint có quyền truy vấn trạng thái token. Nếu cấu hình sai credential/transport, RS có thể không xác minh được token; nếu cấu hình sai quyền, RS có thể biết metadata của token không dành cho nó.

Đối với cấu hình dựa trên `client-id`/`client-secret`, giao tiếp minh họa:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-rs-client-credential-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

**Các kiểm tra bắt buộc:**

1. Endpoint là **HTTPS** và xác minh đúng server identity/certificate chain; không tắt TLS verification để “sửa lỗi staging” rồi giữ ở production.
2. Credential là của **Resource Server introspection client**, có quyền truy vấn token cần kiểm và được AS quản lý vòng đời.
3. AS hạn chế metadata theo **caller RS/audience** khi cần; không trả mọi subject/client/grant cho bất kỳ client nào có secret.
4. Proxy phía trước AS **không log raw form `token=...`** hoặc header Authorization của RS.
5. HTTP timeout và connection limits phù hợp để tránh thread/request bị treo khi AS outage.
6. Không thực hiện retry quá mức trên lỗi credential `401/403`; phân biệt lỗi cấu hình credential với lỗi mạng nhất thời.
7. Rotation secret phải hỗ trợ cutover an toàn khi cần, không dùng lại secret bị compromise chỉ để khôi phục kết nối.

**Không hard-code Basic credential bằng cách tự nối `client-id:client-secret` ở nhiều nơi.** Dùng introspector/HTTP client do framework quản lý hoặc cơ chế client authentication được AS hỗ trợ, và kiểm cách truyền secret phù hợp OAuth/HTTP Basic.

## 7. SecurityFilterChain: xác nhận route thực sự được bảo vệ

Một cấu hình Servlet điển hình:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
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
            // Chỉ phù hợp cho API không xác thực bằng cookie/session.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Lưu ý phiên bản:** Java DSL trên tương ứng cách cấu hình được dùng trong Spring Security 6.x và cần đối chiếu API tương ứng khi nâng lên 7.x. Cấu hình chỉ là ví dụ; trong môi trường thật, các actuator endpoints có thể chạy trên **management context/cổng riêng** nên matcher liveness cần được kiểm đúng địa chỉ thực.

| Kiểm tra | Kỳ vọng |
| --- | --- |
| `GET /api/orders/42` không Bearer | Không cho vào handler bảo vệ, thường 401 |
| Bearer token active có `orders.read` | Qua scope gate của GET; vẫn kiểm quyền order |
| Bearer token chỉ có `orders.read` dùng POST | 403 nếu token đã xác thực nhưng scope thiếu |
| Route mới không được khai báo | `denyAll()` ngăn public ngầm |
| Route health được cho phép | Chỉ công khai liveness theo chính sách, không kéo theo actuator khác |
| Request từ browser với cookie-authenticated session | Cần CSRF policy riêng; không copy `csrf.disable()` sang BFF |

**`STATELESS` không có nghĩa “không cần `SecurityContext`”**: context vẫn cần trong **request**, nhưng không nên trở thành session login vô thời hạn. Không cache cả `Authentication` theo user rồi dùng thay introspection cho các token khác scope/audience.

## 8. Nhiều SecurityFilterChain và thứ tự match: lỗi khó thấy

Một Spring Boot application có thể có nhiều chain:

```text
Chain A: /internal/**    -> mTLS hoặc service authentication
Chain B: /api/**         -> OAuth opaque Bearer Resource Server
Chain C: /actuator/**    -> management/health policy
```

Spring Security chọn chain dựa trên **security matcher và thứ tự**. Khi cấu hình sai:

- Một chain tổng quát có thể bắt request trước chain mong muốn.
- `/internal/**` được nhận bởi chain không có introspection hoặc không kiểm client certificate.
- Health/Actuator/Swagger được mở public rộng hơn dự kiến.
- Một endpoint nhận **hai loại credential** mà không có policy thứ tự/loại token rõ.
- Một custom filter chạy ngoài `SecurityFilterChain`, khiến authentication hoặc exception handling sai.

**Checklist cho nhiều chain:**

1. Ghi lại danh sách matcher, thứ tự `@Order`, hình thức authentication và fallback.
2. Kiểm request cho từng route thuộc **đúng chain** bằng integration test; đừng chỉ đọc code.
3. Đối với URL không match bất kỳ chain nào, xác minh chúng **không vô tình bypass security**.
4. Chặn lối vào backend trực tiếp nếu kiến trúc bắt buộc gateway xác thực trước.
5. Tài khoản/credential quản trị actuator phải tách khỏi OAuth client đang dùng API.

Đừng bật log DEBUG chứa request header/token thật để suy đoán chain nào chạy. Trong môi trường test, dùng request ID, filter chain diagnostics được kiểm soát và token synthetic.

## 9. Kiểm contract introspection: `active` chưa đủ

AS có thể trả:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

Hoặc:

```json
{"active": false}
```

**RFC 7662 yêu cầu field `active`**, còn `scope`, `client_id`, `sub`, `aud`, `exp` là **metadata tùy chọn** theo chuẩn. Nhưng “tùy chọn trong RFC” không có nghĩa “RS được bỏ qua”. Nếu ứng dụng yêu cầu audience/scope/subject để phân quyền, **hợp đồng giữa AS và RS phải bảo đảm đủ field hoặc có chính sách tin cậy thay thế**.

### Kiểm nguyên tắc xác minh

| Tình huống introspection | Điều được biết | Hành động |
| --- | --- | --- |
| HTTP 200 + `active:true` và metadata hợp lệ | AS công nhận token tại thời điểm kiểm tra | Tiếp tục xác minh aud/scope/resource |
| HTTP 200 + `active:false` | Token không được công nhận trong ngữ cảnh caller | 401 invalid_token trên protected API |
| HTTP 200 nhưng thiếu `active` hoặc JSON sai schema | Response không hợp lệ | Không tạo principal |
| AS HTTP 401/403 cho introspection caller | RS credential/quyền có vấn đề | Không fail-open; cảnh báo vận hành |
| AS timeout, TLS fail, HTTP 5xx | Chưa xác minh được token | Không cấp quyền; xử lý dependency failure |
| Token đúng nhưng `aud` là API khác | Không dành cho RS hiện tại | Từ chối token |
| Token đúng aud/scope nhưng subject khác tenant | Không có quyền đối tượng | Từ chối theo domain policy |

**Không dựa vào trạng thái HTTP 200 của introspection để cho phép request**, vì token `active:false` thường được trả trong **HTTP 200 thành công về mặt giao thức**.

## 10. Kiểm mapping scope sang GrantedAuthority

Với hỗ trợ opaque token mặc định, `OpaqueTokenIntrospector` chuyển scope được AS công nhận thành authorities có tiền tố **`SCOPE_`**.

```text
Introspection response:
  "scope": "orders.read orders.write"

Authentication.getAuthorities():
  SCOPE_orders.read
  SCOPE_orders.write
```

Kiểm:

- Có đúng `SCOPE_orders.read` chứ không phải `ROLE_orders.read`.
- Scope phân biệt chữ hoa/thường và phải match **nguyên token**, không dùng `String.contains("read")`.
- Không suy `orders.write` tự bao hàm `orders.read` trừ khi policy AS/RS quy định.
- Không nhét mọi scope toàn hệ thống vào mỗi token để thuận tiện cấu hình.
- Không coi `active:true` cùng `scope` rỗng là “full access”.

Trong Spring Security, `hasRole("X")` thường kiểm authority dạng `ROLE_X`, **khác** `hasAuthority("SCOPE_orders.read")`. Một lỗi prefix có thể khiến API bị 403 bất ngờ; “khắc phục” bằng `permitAll` là lỗ hổng.

**Scope không thay quyền theo object:** token `orders.read` của user A không được đọc order B thuộc tenant khác. Kiểm `sub`, tenant claim đáng tin và ownership/business policy ở service hoặc database.

## 11. Audience validation: phần thường không tự có khi bật opaqueToken()

AS phát token `aud=orders-api`. Nếu client dùng token đó tới `billing-api`, phía Billing phải **từ chối** dù token vẫn active.

**Kiểm audience phải dựa vào expected audience đã cấu hình tại RS**, không lấy từ `Host` hoặc `X-Audience` do caller tự cung cấp. Một decorator của `OpaqueTokenIntrospector` là điểm thích hợp để từ chối token sai đích **trước khi Authentication được tạo**.

Ví dụ dành cho Spring Security phiên bản có builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (API có ở nhánh 6.5+, cần đối chiếu bản dùng trong dự án):

```java
import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector validatingIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret
    ) {
        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();

        return token -> {
            OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
            Object audience = principal.getAttribute("aud");
            boolean allowed = "orders-api".equals(audience)
                || (audience instanceof Collection<?> values
                    && values.contains("orders-api"));

            if (!allowed) {
                throw new BadOpaqueTokenException("Invalid token audience");
            }
            return principal;
        };
    }
}
```

**Điều phải xem xét khi dùng ví dụ:**

- Bean tùy chỉnh **thay đổi luồng auto-configuration**; xác minh chain đang dùng đúng bean, không vô tình có hai bean hoặc self-referential decorator.
- Builder được dùng để minh họa API hiện đại; dự án Spring Security cũ hơn phải sử dụng constructor/factory tương ứng đúng phiên bản, không ép một method không tồn tại.
- Kiểu `aud` phải theo hợp đồng AS (chuỗi hoặc collection); production nên kiểm cấu trúc chặt, multi-issuer và dữ liệu không mong muốn.
- `BadOpaqueTokenException` dùng khi **token sai chính sách**, **không** dùng che lỗi mạng/AS outage thành invalid token.
- Nếu AS đã trả `active:false` cho RS ngoài audience, decorator có thể không nhận được metadata; đó là một lựa chọn privacy/policy hợp lệ theo RFC 7662.
- Token binding, expiry và grant state vẫn cần được bảo đảm; decorator audience **chưa đủ cho DPoP/mTLS**.

## 12. Kiểm quyền object/tenant và method security

Mô hình `scope` chỉ cấp quyền thao tác chung:

```text
Token A: sub=user-123, scope=orders.read, aud=orders-api
Order 42: owner=user-999, tenant=tenant-B
=> Scope đạt nhưng object-level authorization không đạt.
```

Kích hoạt method security nếu ứng dụng sử dụng `@PreAuthorize`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Trong service:

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders.read') and "
                + "@orderPolicy.canRead(authentication, #orderId)")
    OrderDto getOrder(UUID orderId) {
        return loadOrderWithTenantGuard(orderId);
    }
}
```

`OrderDto`, `loadOrderWithTenantGuard`, `orderPolicy` là **phần domain minh họa**, cần được triển khai và kiểm thử. `orderPolicy` phải lấy identity/tenant từ principal hoặc nguồn **server-trusted**, không lấy từ `X-User-ID` do client tự khai. Khi dùng SpEL `#orderId`, bảo đảm parameter name được framework nhận diện (ví dụ có metadata biên dịch phù hợp).

**Lỗi thường gặp:** annotation `@PreAuthorize` trên method được gọi nội bộ qua **self-invocation** có thể không qua Spring AOP proxy. Chạy integration tests của **mọi đường gọi** (HTTP, job, messaging) thay vì cho rằng annotation tự chạy trong mọi trường hợp.

## 13. So sánh cấu hình opaque và JWT: không nhầm hai kiểu xác minh

| Khía cạnh | Opaque Resource Server | JWT Resource Server |
| --- | --- | --- |
| DSL thường dùng | `oauth2ResourceServer().opaqueToken()` | `oauth2ResourceServer().jwt()` |
| Nguồn xác minh | AS introspection hoặc trusted equivalent | JWT decoder và khóa/issuer/claims |
| Principal/Authentication mặc định | `OAuth2AuthenticatedPrincipal` / `BearerTokenAuthentication` | `Jwt` / `JwtAuthenticationToken` |
| Dữ liệu scope/authority | Introspection metadata | JWT claims đã được decoder xác minh |
| Revocation sớm | AS có thể đổi trạng thái; cache RS tạo độ trễ | Local JWT validation không tự nhận biết revoke |
| Có thể sender-constrained? | Có, cần policy proof và `cnf` | Có, cần binding verification phù hợp |
| Nếu cấu hình sai profile | RS có thể cố parse token như JWT hoặc không xác thực | RS có thể cố introspect JWT ngoài ý muốn |

**Không coi JWT decode được là đáng tin nếu chưa xác minh chữ ký/issuer/audience/token profile.** Và không cố decode opaque string để suy `sub` hoặc scope. Bất kể dạng nào, **RS vẫn phải kiểm quyền tài nguyên**.

Với nhiều issuer hoặc nhiều cách xác thực trong một ứng dụng, cần thiết kế **matcher, authentication manager resolver và trust policy** rõ ràng, không “thử mọi verifier cho đến khi một cái chấp nhận” mà không giới hạn issuer/token type.

## 14. Cấu hình timeout, TLS và khả năng chịu lỗi của introspection

Opaque validation tạo **phụ thuộc runtime** vào AS nếu không có cache phù hợp. Một AS chậm có thể khiến toàn bộ endpoint API bị chậm hoặc thread pool nghẽn.

### Cần kiểm những gì?

| Nhóm | Câu hỏi kiểm | Kỳ vọng |
| --- | --- | --- |
| **Connect timeout** | AS host không phản hồi TCP/TLS thì RS chờ bao lâu? | Có giới hạn theo latency budget |
| **Read/response timeout** | AS giữ request lâu thì RS xử lý thế nào? | Không giữ thread vô hạn |
| **TLS trust** | Hostname, CA/truststore, certificate đúng không? | Không tắt verify để “chạy cho xong” |
| **Connection pooling** | Nhiều request đồng thời có tràn tài nguyên không? | Pool và concurrency theo tải |
| **Retry/backoff** | Lỗi 5xx/timeouts có tạo retry storm không? | Giới hạn retry có jitter; không retry 401 client auth vô hạn |
| **Circuit breaker** | AS outage kéo dài có làm RS sụp không? | Chặn flood và báo dependency failure |
| **AS rate limiting** | RS có bị chặn introspection do traffic spike không? | Capacity và per-caller quota được đo |
| **Audit** | Có giữ raw access token/client secret trong log lỗi không? | Không |

**Các property `opaquetoken.*` cốt lõi không tự thể hiện đầy đủ mọi HTTP-client timeout/circuit breaker policy.** Khi cần tùy biến transport, dùng **introspector/HTTP client được hỗ trợ theo phiên bản** với cấu hình TLS, timeout, pooling và metrics tương ứng; không tự viết REST call rồi chỉ kiểm HTTP 200 mà bỏ schema/active checks.

**Không có một timeout chuẩn áp dụng cho mọi hệ thống**: lấy latency budget của endpoint và SLO AS/RS làm cơ sở. Chẳng hạn API có tổng budget 500 ms cần phân bổ rõ cho introspection, database và network; ví dụ này là minh họa, không phải giá trị khuyến nghị toàn cục.

## 15. Kiểm startup: property binding, bean và profile mà không lộ secret

Kiểm lúc khởi động có giá trị lớn vì lỗi cấu hình có thể được phát hiện **trước khi nhận traffic**.

### Ba mức kiểm startup

1. **Cú pháp và binding:** cấu hình parse được, property URI/credentials bắt buộc có giá trị phù hợp.
2. **Bean wiring:** `SecurityFilterChain` chọn opaque token support; `OpaqueTokenIntrospector` dùng đúng AS, không bị custom bean bỏ qua.
3. **Startup readiness:** ứng dụng đã khởi tạo xong; nếu yêu cầu AS phải sẵn sàng để nhận traffic, cần **readiness check có kiểm soát** ngoài việc bind property.

**Đừng hiểu lầm:** Spring Boot có thể khởi động bình thường khi AS introspection **đang tắt** nếu chưa có request cần introspection. Vì vậy, `Started Application` chỉ chứng minh **startup**, không chứng minh **runtime validation**.

### Fail fast cho cấu hình bắt buộc

Nếu dùng `@ConfigurationProperties` cùng `@Validated` để kiểm các property **riêng của ứng dụng**, hãy có bean validation dependency phù hợp và quy định rõ:

- URI phải là HTTPS trong production, host thuộc allowlist đã duyệt.
- Expected audience phải có giá trị, không lấy từ request.
- Secret introspection phải được cung cấp từ nguồn tin cậy.
- TTL/cache policy không được âm hoặc vượt ngưỡng kiến trúc.
- Profile production không dùng giá trị test/default.

Tránh in cả object configuration trong thông báo lỗi nếu object chứa secret. Một exception “missing secret” là đủ, không cần echo giá trị.

### ApplicationContextRunner và context tests

Với thư viện tự động cấu hình, `ApplicationContextRunner` có thể dùng để test bean/condition khi chủ động import các auto-configuration class tương ứng. Với application Spring Boot đầy đủ, `@SpringBootTest` là lựa chọn kiểm cấu hình tích hợp mạnh hơn. **Không giả định một test context chỉ tạo `OpaqueTokenIntrospector` bean là đã xác nhận route filter chain hoạt động đúng**.

## 16. Actuator và chẩn đoán: xem đủ thông tin mà không phát tán credential

Spring Boot Actuator có thể giúp kiểm readiness/health và một số điều kiện cấu hình, nhưng chính nó cũng là một bề mặt bảo mật.

| Công cụ/endpoint | Có thể hỗ trợ | Điều phải bảo vệ |
| --- | --- | --- |
| `/actuator/health` | Liveness/readiness theo thiết kế | Không coi `200` là proof token validation |
| `/actuator/info` | Build/version metadata tối thiểu | Không công bố secret, URL nội bộ nhạy cảm |
| `/actuator/env` | Property sources/effective settings | **Không expose public**; giá trị nhạy cảm cần sanitize |
| `/actuator/configprops` | Bound configuration | Bảo vệ endpoint và mask toàn bộ credential |
| Condition evaluation report | Bean auto-config match/mismatch | Chỉ dùng trong môi trường có kiểm soát, tránh log secret |
| Filter chain diagnostics | Xác định chain/matcher thực tế | Không log Bearer header/proof |
| Metrics/traces | Latency, auth failures, AS timeouts | Không làm nhãn bằng token/user/client secret |

**Không bật `management.endpoints.web.exposure.include=*` ở production chỉ để debug.** Chỉ expose endpoint cần thiết, yêu cầu auth/ACL/mTLS tùy vị trí, kiểm management port/network, tránh cho Actuator truy cập từ Internet không được phép.

Khi bật DEBUG của Spring Security để điều tra, dùng **token giả/staging** và xem kỹ sink/retention. Không giả định mọi framework luôn che giấu raw credential trong mọi cấu hình logging hoặc plugin.

## 17. Runtime probes: phải chứng minh request được xử lý đúng

Sau startup, kiểm theo **bộ token test** đã được AS test tạo: token active đúng audience/scope, token hết hạn, revoked token, token sai scope, sai audience và token giả không tồn tại.

HTTP test minh họa (placeholder, không sử dụng credential thật):

```http
GET /api/orders/42 HTTP/1.1
Host: orders.staging.example.test
Authorization: Bearer <opaque-test-token-with-orders-read>
```

Kỳ vọng sau khi đi qua **gateway, Spring Security, introspection và service**:

- Token đúng được **xác minh qua AS**, tạo Authentication và chỉ truy cập order thuộc quyền.
- Không token hoặc token inactive bị từ chối.
- Scope thiếu trả **403** khi token hợp lệ nhưng không đủ quyền.
- Audience sai bị từ chối dù token active và scope trùng.
- Khi AS outage/credentials sai, **không được** tự cho phép request.

### Phân biệt health probe với auth probe

`/actuator/health` có thể được cấu hình không yêu cầu token; nó **không** là phép thử Resource Server authentication. Nếu cần đánh giá auth path, dùng **endpoint test nội bộ** hoặc suite request staging được cấp phép, với token synthetic riêng; không gửi production bearer credential tới hệ thống monitoring ngoài trust boundary.

### Đo độ đúng và độ sẵn sàng riêng

Một API có thể **đúng bảo mật nhưng tạm thời không khả dụng** khi AS outage; đó không phải lý do để fail-open. Thiết kế nên có SLO riêng cho:

- Successful auth rate của token hợp lệ.
- Introspection latency/errors theo AS và caller.
- Thời gian phản ánh revoke ở RS.
- Tỷ lệ 401 invalid token, 403 insufficient scope và dependency errors.
- Cache hit ratio nếu có cache chủ đích.

## 18. Kiểm thử Spring Security config bằng MockMvc

Spring Security Test hỗ trợ `opaqueToken()` để tạo context được xác thực giả lập trong MockMvc; hữu ích kiểm route/authority nhưng **không kiểm AS introspection thực**.

Ví dụ dependency test:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Ví dụ JUnit + MockMvc (giả định app có fixture order 42 và controller tương ứng):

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
class ApiAuthorizationTest {

    @Autowired MockMvc mvc;

    @Test
    void correctReadAuthorityAllowsRoute() throws Exception {
        mvc.perform(get("/api/orders/42").with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void unrelatedAuthorityCannotReadOrders() throws Exception {
        mvc.perform(get("/api/orders/42").with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_unrelated"))))
            .andExpect(status().isForbidden());
    }
}
```

**Giới hạn nghiêm trọng:** `opaqueToken()` từ `spring-security-test` **bỏ qua bước gọi AS thật** và gắn principal giả lập cho test. Nó **không chứng minh** Boot đã bind `introspection-uri`, xác thực RS client, kiểm active/expiry/audience hay chống revocation đúng.

Nếu controller/service trả `404` do chưa có order 42 hoặc object owner không phù hợp, sửa **test fixture** thay vì bỏ permission để test xanh. Tách mục tiêu **authorization with mocked principal** khỏi **real filter + introspection integration**.

## 19. Integration test với AS stub: kiểm luồng đầy đủ

Để xác nhận cấu hình Boot **thật sự kết nối AS**, cần kiểm qua HTTP request Bearer thật vào app test và một AS introspection stub có hành vi dự đoán được.

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Boot RS + filter chain thật
    participant AS as Stub AS (introspection)
    T->>RS: Bearer opq_test_active_orders
    RS->>AS: POST /introspect + RS test credentials
    AS-->>RS: active=true, aud=orders-api, scope=orders.read
    RS-->>T: 200 nếu object policy cho phép
    T->>RS: Bearer opq_test_revoked
    RS->>AS: POST /introspect
    AS-->>RS: active=false
    RS-->>T: 401
    T->>RS: Bearer opq_test_wrong_audience
    RS->>AS: POST /introspect
    AS-->>RS: active=true, aud=billing-api
    RS-->>T: 401 / reject
```

**Đối với test harness:**

1. Stub AS phải kiểm **đúng đường dẫn/method**, form `token`, header client authentication (không log secret) và kiểu content.
2. Boot app test được cấu hình introspection URI tới **stub**, không phải AS production.
3. Integration test phải đi qua **filter chain thật**, không gọi trực tiếp controller hoặc dùng `with(opaqueToken())` cho phần này.
4. Trả metadata theo cả schema hợp lệ lẫn malformed/empty response, `active:false`, exp/aud/scope thiếu.
5. Giả lập AS timeout, HTTP 401/403, 429, 500, TLS failure theo từng mục tiêu; kiểm hệ thống không fail-open.
6. Nếu cache introspection được custom, kiểm một token được dùng lại, TTL, invalidation, revocation và partition theo RS/caller.

**Không viết một test chỉ mock `OpaqueTokenIntrospector.introspect()` rồi tuyên bố đã kiểm URL/secret TLS**: mock đó hữu ích cho authorization nhưng không kiểm **boot property binding và outbound HTTP**.

## 20. Kiểm cache và revocation: cấu hình không được làm sống lại token

Spring Security opaque Resource Server **không có nghĩa tự động cache mọi introspection kết quả theo một SLO revoke duy nhất**. Nếu đội triển khai thêm cache:

| Thành phần | Rủi ro nếu sai | Điều cần kiểm |
| --- | --- | --- |
| Cache `active:true` ở RS | Token đã revoke vẫn được dùng trong TTL | TTL ngắn phù hợp risk/SLO, invalidation khi cần |
| Cache key chỉ theo user ID | Token khác scope/aud bị dùng nhầm quyền | Key theo token fingerprint + issuer + RS context |
| Cache response theo token nhưng bỏ caller identity | Metadata RS-A lộ sang RS-B | Partition theo caller/projection policy |
| Cache token hết `exp` | Lạm dụng token đã hết hạn | TTL không vượt phần thời gian còn lại |
| Negative cache `active:false` | Token hết hạn/revoked được cache | Có TTL/chính sách phù hợp, không lẫn với AS timeout |
| Cache AS/DB replica stale | Revocation bị chậm phản ánh | Đo độ trễ tổng, consistency |
| “Fallback” trả active khi AS lỗi | Fail-open, token giả được nhận | Cấm; chỉ dùng cache còn TTL theo policy |

**`SecurityContext` theo request không phải cache introspection.** Không giữ `BearerTokenAuthentication` trong singleton để dùng lại cho request mới. Khi AS revoke token, context request đã chạy xong không tự gây lỗi; vấn đề là **RS còn giữ metadata active** hoặc kiểm AS không phản ánh revoke đúng hạn.

### Định nghĩa SLO thu hồi

Đo từ lúc **AS commit revoke** đến thời điểm **mọi RS trong phạm vi từ chối token đó**. Chỉ đo thời điểm AS trả `active:false` trên một node chưa chứng minh toàn hệ thống đã thực thi. Kiểm gateway cache, RS local cache, replica lag và rolling deployments.

## 21. Sender-constrained access token: chỉ bật opaqueToken() chưa đủ

Opaque access token vẫn có thể là **Bearer** (ai có chuỗi thì dùng được), hoặc **sender-constrained** bằng DPoP/mTLS khi AS và RS hỗ trợ.

| Phương thức | AS lưu/tra introspection | RS phải xác minh thêm |
| --- | --- | --- |
| Bearer opaque | active, aud, scope, exp, grant state | Bearer token qua HTTPS, authorization đầy đủ |
| DPoP-bound opaque (RFC 9449) | `cnf.jkt` (public JWK thumbprint) | DPoP proof JWT, `htm`, `htu`, `iat`, `jti`, `ath`, nonce khi cần, key thumbprint |
| mTLS certificate-bound (RFC 8705) | `cnf["x5t#S256"]` | Chứng chỉ client đã xác minh ở TLS/trusted gateway và hash khớp |

**Không coi `oauth2ResourceServer().opaqueToken()` mặc định đã cung cấp toàn bộ DPoP/mTLS verification**. Nếu AS cấp token sender-constrained, RS cần filter/authentication/policy phù hợp profile; **không tự chấp nhận token kiểu DPoP như Bearer chỉ vì introspection `active:true`**.

Khi TLS kết thúc ở gateway, backend không được tin `X-Client-Cert` do client Internet tự gắn. Phải xác minh TLS ở trusted ingress, xóa/ghi đè header giả, bảo vệ kênh gateway→RS và đối chiếu metadata binding.

## 22. Troubleshooting: từ triệu chứng đến nguyên nhân cấu hình

| Triệu chứng | Nguyên nhân có thể | Cách kiểm an toàn |
| --- | --- | --- |
| Mọi request trả 401 | Không Bearer, token inactive, introspection URI sai | Kiểm request test, AS response, filter chain |
| AS trả 401 cho RS | Introspection client credential sai/hết hạn | Kiểm cấu hình secret/version, không in giá trị |
| Request hợp lệ trả 403 | Scope mapping sai hoặc object policy từ chối | Kiểm authorities/path và dữ liệu tenant |
| Endpoint mới trả 200 không cần token | Chain/matcher/fallback hoặc `permitAll` sai | Test route cụ thể qua filter chain |
| `active:true` nhưng API B cho dùng token A | Không kiểm audience | Thêm per-RS audience validation |
| Startup fail do missing property | Profile/env var/secret binding sai | Kiểm property source và inject path, không dump secret |
| Startup thành công nhưng request đầu tiên 5xx | AS chỉ được gọi lúc runtime; TLS/timeout lỗi | Test AS dependency readiness và fault paths |
| Khởi động Boot có đúng YAML nhưng không gọi AS | Bean/filter chain custom hoặc sai mode JWT/opaque | Kiểm bean/conditions và integration AS stub |
| Request thứ hai của user khác nhận quyền cũ | Context/Authentication bị cache sai hoặc ThreadLocal leak | Test pooled thread, context cleanup |
| Sau revoke token vẫn được chấp nhận | RS/AS cache stale, event invalidation thiếu | Đo TTL và revocation SLO |
| DPoP-bound token dùng như Bearer | Thiếu sender proof validation | Test token type/binding, không downgrade |
| Debug log có raw token | Full HTTP request capture/plugin logging | Tắt nguồn ghi, redact, xử lý incident |
| AS gặp retry storm khi chậm | HTTP client timeout/retry/circuit breaker chưa phù hợp | Kiểm concurrency, backoff, rate limits |
| Production gọi AS staging | Property precedence/profile sai | Kiểm host cấu hình không nhạy cảm + outbound AS test |

**Quy trình chẩn đoán:** xác định **đường request → chain → provider → AS → principal → authorization → domain service**. Không chỉnh `permitAll` hoặc tắt audience check chỉ để giảm lỗi 401/403. Ghi correlation ID và outcome, không đưa token/secret lên ticket/chat.

## 23. Ma trận kiểm thử cấu hình Boot trước production

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Thiếu Resource Server dependency | Test/build phát hiện, không giả định authentication tự hoạt động |
| Sai key `opaque-token` thay vì `opaquetoken` | Test binding/AS integration phát hiện |
| Thiếu `introspection-uri` khi dùng auto-config bắt buộc | Startup/config test fail rõ, không fallback không kiểm |
| Chạy production nhưng trỏ AS staging | Deployment validation fail |
| Thiếu/mất introspection client secret | Không cấp quyền; alert, không log giá trị |
| Introspection client secret bị rotate | RS cập nhật credential theo cutover, không fail-open |
| AS certificate sai hostname/không tin cậy | TLS verification chặn, không disable verify |
| `GET /api/orders/42` không Bearer | 401 với challenge |
| Bearer token lạ không tồn tại | AS `active:false`, RS 401 |
| Introspection HTTP 200 nhưng `active:false` | RS không coi là authenticated |
| Token active đúng audience, scope read, owner đúng | Được phép theo policy |
| Token active đúng audience, thiếu scope read | 403 |
| Scope khác chữ hoa/thường | Không match `SCOPE_` ngoài ý muốn |
| Token active đúng scope nhưng audience khác | Từ chối |
| Introspection response thiếu `aud` mà RS bắt buộc kiểm | Từ chối |
| Token thuộc tenant khác | 403/404 theo policy |
| Client Credentials token vào user-scoped endpoint | Không tự giả danh user |
| Endpoint chưa có matcher | Bị deny bởi default policy |
| Hai SecurityFilterChain match chồng lấn | Test xác định đúng chain/precedence |
| Actuator env/configprops public | Security test chặn/lỗi policy |
| CSRF ở endpoint cookie-authenticated | Có anti-CSRF phù hợp, không tắt toàn cục |
| AS timeout không cache hợp lệ | Không cấp quyền, dependency failure |
| AS trả 401 client auth | Không bị nhầm thành token active hay quyền user |
| AS trả JSON malformed | Không tạo `Authentication` hợp lệ |
| AS trả `active:true` nhưng thiếu scope | Không cho operation yêu cầu scope |
| HTTP 200 từ health endpoint | Không được coi là bằng chứng auth path hoạt động |
| `with(opaqueToken())` test success | Chỉ khẳng định authorization với mocked context |
| AS stub nhận POST introspection đúng URI và RS credential | Xác minh property binding + outbound HTTP |
| Token đã revoke, RS cache active trước đó | Trễ tối đa theo TTL/invalidation SLO |
| Cache key chỉ theo subject | Test phát hiện nhầm token authority |
| DPoP/mTLS-bound token thiếu proof | Từ chối, không fallback Bearer |
| HTTP logs/trace có raw Authorization hoặc secret | Test redaction phát hiện và loại bỏ |
| ThreadLocal auth sau request kết thúc | Không rò sang request user khác |

**Dùng token synthetic và AS test stub trong môi trường được phê duyệt.** Tránh đưa access/refresh token production, client secret hoặc DPoP key vào log, screenshot, test fixture hay benchmark.

## 24. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist cuối trước khi phát hành

- Đúng dependency, phiên bản Spring Boot/Spring Security và stack Servlet/WebFlux.
- Đúng `spring.security.oauth2.resourceserver.opaquetoken.*`, profile, env override; không nhầm JWT/opaque.
- Introspection URI thuộc AS tin cậy và đúng environment, HTTPS/TLS verification bật.
- Introspection caller credentials của RS được cấp quyền tối thiểu, trong secret manager, không log.
- `SecurityFilterChain` đúng route và order; default deny cho endpoint chưa khai báo.
- API Bearer stateless chỉ tắt CSRF khi không dựa vào browser cookie/session authentication.
- Test đường xác thực **thực sự gọi AS**, không chỉ MockMvc `with(opaqueToken())`.
- Chỉ coi `active:true` và metadata hợp lệ là đủ **bắt đầu** authorization; kiểm aud/scope/expiry và quyền dữ liệu.
- Audience được so với RS trusted configuration, không lấy từ client header.
- Scope authority mapping chính xác `SCOPE_...`; method security và tenant/object guards đã test.
- Khi AS lỗi, ứng dụng không tự tạo `Authentication`, không fallback permitAll và không kéo dài cache quá TTL.
- Introspection cache nếu có được partition theo issuer/token/RS caller, có TTL, invalidation và revocation SLO.
- DPoP/mTLS-bound token được kiểm proof/cert mỗi request nếu AS cấp loại token đó.
- Actuator, debug log, tracing/APM không lộ token, secret hay metadata nhạy cảm.
- Có fault-injection cho timeout/TLS/429/5xx, test rollback deployment không hồi sinh trạng thái revoked.
- Monitoring tách 401/403/dependency failures, cảnh báo config drift và độ trễ revoke.

### Câu hỏi tự kiểm tra

1. Vì sao ứng dụng Spring Boot khởi động được chưa chứng minh opaque token validation hoạt động?
2. Ba property chính dưới `spring.security.oauth2.resourceserver.opaquetoken` là gì, và `client-id` đó đại diện cho ai?
3. Nếu YAML chứa `opaque-token`/`introspection-url` sai, những phương pháp nào phát hiện được?
4. `SecurityFilterChain` khác gì với `OpaqueTokenIntrospector` và `SecurityContext`?
5. Tại sao token `active:true` với `scope=orders.read` vẫn bị từ chối ở `billing-api`?
6. `hasAuthority("SCOPE_orders.read")` và `hasRole("orders.read")` có tương đương không?
7. Tại sao route `GET /orders/42` cần kiểm ownership/tenant dù scope đã đúng?
8. `with(opaqueToken())` giúp kiểm điều gì và không kiểm điều gì?
9. Một integration test tốt cho property `introspection-uri` cần quan sát điều gì tại AS stub?
10. Khi AS trả HTTP 200 + `{"active":false}`, RS phải phản hồi thế nào?
11. Khi AS timeout, tại sao không nên coi token `active:true` hoặc giữ cache mãi?
12. Introspection cache theo user ID có rủi ro gì nếu user có nhiều token khác scope/audience?
13. Để xác minh DPoP/mTLS, bật `opaqueToken()` đã đủ chưa?
14. Vì sao `/actuator/health` `200 OK` không chứng minh client secret, TLS và audience validation đúng?
15. Một plan secret rotation an toàn cần kiểm gì trên cả AS và RS?

**Ghi nhớ:** **kiểm tra cấu hình Spring Boot cho opaque token là chứng minh các bất biến bảo mật qua nhiều lớp**, không phải xác nhận YAML có ba property. Một Resource Server tốt phải có đúng **dependencies, profile/secret/TLS, SecurityFilterChain, introspection RFC 7662, audience, scope, quyền đối tượng, xử lý thời hạn/thu hồi, cache và fail-closed**. Dùng **MockMvc** để kiểm authorization với context giả, nhưng phải có **integration test AS stub** để xác minh property binding và HTTP introspection thật. Chỉ khi tất cả negative tests đều được từ chối đúng, hệ thống mới có cơ sở để đưa vào vận hành.

**Tài liệu chính thức và RFC tham khảo:**

- Spring Boot — *Externalized Configuration*: https://docs.spring.io/spring-boot/reference/features/external-config.html
- Spring Boot — *Profiles*: https://docs.spring.io/spring-boot/reference/features/profiles.html
- Spring Boot — *Actuator Endpoints*: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- Spring Security — *OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Authorize HTTP Requests*: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
