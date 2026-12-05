# Resource Server trong Spring Security: xác minh opaque access token bằng introspection

## Mục tiêu học tập

Sau bài **“Resource Server trong Spring Security”** của chương **Spring Security**, bạn có thể:

- Mô tả vai trò **OAuth 2.0 Resource Server (RS)** trong kiến trúc Client – Authorization Server (AS) – API và lý do RS không được tin token chỉ vì nó tồn tại.
- Cấu hình một ứng dụng **Spring Boot + Spring Security** thành RS chấp nhận **opaque access token** bằng cơ chế **RFC 7662 Token Introspection**.
- Hiểu chuỗi **BearerTokenAuthenticationFilter → authentication provider → OpaqueTokenIntrospector → authorization rules** ở mức kiến trúc, và phân biệt xác thực với cấp quyền.
- Dùng **SecurityFilterChain**, cấu hình token endpoint riêng cho introspection, quy tắc **SCOPE_** và kiểm tra **audience**, scope, issuer/AS, thời hạn, trạng thái thu hồi và quyền đối tượng.
- Biết các giới hạn mặc định của cấu hình tối giản, đặc biệt: **active=true không tự chứng minh token thuộc API hiện tại**.
- Bảo vệ **credential của RS khi gọi AS**, tránh ghi access token vào log/trace và không để Client quyết định URL introspection.
- Phân loại **401 invalid_token**, **403 insufficient_scope**, lỗi phụ thuộc **AS timeout/5xx**; thiết kế **fail closed**, giới hạn cache và revocation lag.
- Viết kiểm thử đơn vị, MockMvc và tích hợp giả lập AS; dùng checklist triển khai và vận hành.

> **Phạm vi phiên bản:** Các ví dụ Java DSL bên dưới minh họa cách cấu hình quen thuộc của **Spring Security 6.x / Spring Boot 3.x**. API, constructor, tên lớp hoặc cách auto-configuration có thể thay đổi giữa các phiên bản, đặc biệt khi nâng major version. Khi triển khai, phải đối chiếu tài liệu của **phiên bản dependency thực tế**; không sao chép code cũ nếu có cảnh báo deprecation hoặc thay đổi contract.

## 1. Resource Server là gì trong OAuth 2.0?

Một **Resource Server** là dịch vụ sở hữu tài nguyên được bảo vệ và chấp nhận **access token** khi Client muốn truy cập API. Ví dụ:

- **Authorization Server (AS):** auth.example.test, phát hành token, lưu trạng thái, cấp quyền cho Client.
- **Client:** shopping-web hoặc billing-worker, xin access token bằng grant phù hợp.
- **Resource Server (RS):** orders-api, phục vụ API xem, tạo, hủy đơn hàng.
- **Opaque access token:** chuỗi khó đoán được Client đặt trong HTTP Authorization header.
- **Introspection endpoint:** endpoint AS cho phép RS truy vấn trạng thái token qua RFC 7662.

RS phải trả lời **hai câu hỏi độc lập**:

1. **Authentication/token validation:** Token này có đang được AS công nhận, đến từ nguồn đáng tin và dành cho dịch vụ hiện tại không?
2. **Authorization:** Token có đủ scope cho route này và chủ thể có quyền trên đơn hàng/tenant tương ứng không?

Một token có **active=true** không mặc nhiên cho phép tất cả request. Nó có thể dành cho API khác, thiếu scope, bị ràng buộc bên gửi hoặc không có quyền trên đối tượng.

### 1.1. Luồng tổng thể

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant DB as AS Token Store
    participant RS as Spring Security Resource Server
    participant S as Order Service

    C->>AS: Xin token qua grant được AS cho phép
    AS->>DB: Lưu token state, scope, audience, expiry
    AS-->>C: Opaque access token
    C->>RS: GET /api/orders/123 + Authorization Bearer
    RS->>AS: POST /introspect + raw token + credential riêng của RS
    AS->>DB: Tra token, trạng thái thu hồi và metadata
    DB-->>AS: Token state
    AS-->>RS: active, scope, aud, exp... theo quyền caller
    RS->>RS: Check active, audience và request authority
    RS->>S: Kiểm tra quyền subject/tenant trên order 123
    S-->>RS: Dữ liệu nếu được phép
    RS-->>C: HTTP response
~~~

**Không dùng Client secret của shopping-web để introspect.** RS xác thực với AS bằng credential/phương pháp riêng được AS phê duyệt. Public Client có thể không sở hữu Client secret đáng tin; RS vẫn có thể xác minh token của Client đó.

### 1.2. Các trách nhiệm tách biệt

| Thành phần | Trách nhiệm | Không được mặc định làm |
|---|---|---|
| **Client** | Xin access token, gửi Bearer token tới API đúng đích. | Tự đặt audience/scope trong header rồi yêu cầu RS tin. |
| **AS** | Phát token, quyết định Client/grant, scope/audience, trạng thái và thu hồi. | Giả định mọi RS cần được xem mọi metadata. |
| **Spring Security RS** | Trích Bearer token, introspect/validate, xây Authentication và kiểm tra route. | Chỉ thấy active=true là cấp tất cả quyền. |
| **Service/domain layer** | Kiểm tra chủ thể, tenant, quyền trên bản ghi và nghiệp vụ. | Dựa duy nhất vào scope để đọc mọi object. |
| **APM/logging** | Theo dõi thời gian, outcome, lỗi đã chuẩn hóa. | Thu raw Authorization header, token/introspection body. |

## 2. Opaque access token khác JWT trong Spring Security thế nào?

**Opaque token** là giá trị mà RS không nên tự suy metadata bằng cách decode. AS có thể quản lý token handle và trả thông tin qua introspection. Token có thể có hình dạng:

~~~text
Authorization: Bearer opq_DY9vT6xU3aL7rQ2bN5eK8pS1
~~~

Chuỗi này chỉ mang tính minh họa; **OAuth không bắt buộc tiền tố opq_**.

Với JWT access token, RS có thể dùng **JwtDecoder** và xác minh chữ ký/claims theo profile tin cậy. Với opaque token qua introspection, RS hỏi AS để biết token còn active, audience/scope/expiry.

| Tiêu chí | Opaque token + introspection | JWT access token + local verification |
|---|---|---|
| RS tự đọc claim từ chuỗi? | Không cần, thường không. | Có thể đọc claim từ JWT có cấu trúc. |
| Cơ chế xác minh điển hình | Gọi **RFC 7662** đến AS/endpoint tin cậy. | **JwtDecoder**, chữ ký và validation claims. |
| Nhận biết revoke | Phụ thuộc AS state và độ mới của introspection/cache. | Tùy blacklist, TTL, backchannel hoặc cơ chế bổ sung. |
| Phụ thuộc mạng trên mỗi request? | Có thể có nếu không cache; quyết định kiến trúc. | Thường không cần gọi AS từng request sau khi có keys. |
| Audience/scope | RS phải kiểm tra metadata nhận được. | RS phải kiểm tra claims/token validation. |
| Token nhìn giống JWT? | **Không tự đủ** để phân loại; RS mode/hợp đồng mới quyết định. | JwtDecoder cần đúng JWT/profile. |

**Chọn opaque-token mode không có nghĩa Spring Security sẽ tự động bật JwtDecoder.** Nếu một chuỗi có ba đoạn dấu chấm nhưng cấu hình RS là opaque introspection, nó vẫn được đưa đến AS theo contract. Không chọn đường xác minh dựa vào cú pháp chuỗi không đáng tin.

### 2.1. Vì sao cần xác minh trạng thái ở AS?

Một opaque access token có thể bị:

- Hết hạn theo thời gian do AS cấp.
- Thu hồi bởi AS hoặc theo trạng thái grant/session.
- Phát hành cho **payments-api**, không phải orders-api.
- Cấp scope chỉ đọc, nhưng API đang yêu cầu quyền hủy đơn.
- Ràng buộc DPoP/mTLS và thiếu bằng chứng bên gửi.
- Thay đổi trạng thái do sự cố tài khoản hoặc chính sách.

Chỉ kiểm tra “Authorization header có giá trị” **không chứng minh** token hợp lệ.

## 3. Thành phần Spring Security tham gia xác minh

Trong một Spring Security Resource Server servlet (Spring MVC), những lớp/chức năng quan trọng gồm:

| Thành phần | Chức năng |
|---|---|
| **SecurityFilterChain** | Tạo chuỗi bộ lọc và cấu hình authentication/authorization theo request. |
| **BearerTokenAuthenticationFilter** | Lấy Bearer token từ request theo resolver được cấu hình, đưa vào quy trình xác thực. |
| **BearerTokenResolver** | Quyết định token được lấy từ đâu; mặc định ưu tiên Authorization header theo Bearer usage. |
| **AuthenticationManager/Provider** | Điều phối bước xác thực token. |
| **OpaqueTokenAuthenticationProvider** | Dùng OpaqueTokenIntrospector để xác minh token và xây Authentication. |
| **OpaqueTokenIntrospector** | Abstraction cho việc introspect token và tạo principal dựa trên metadata tin cậy. |
| **NimbusOpaqueTokenIntrospector** | Một implementation thường được sử dụng cho RFC 7662, dùng HTTP client đến AS. |
| **BearerTokenAuthentication** | Một kiểu Authentication lưu principal và authorities sau khi xác thực thành công. |
| **AuthorizationFilter / authorization rules** | So sánh Authentication/authorities với chính sách route. |
| **SecurityContext** | Chứa Authentication cho request đang xử lý theo cấu hình của framework. |

Tên lớp/implementation chi tiết có thể thay đổi theo phiên bản. **Điểm bất biến về trách nhiệm:** token phải được xác minh qua nguồn tin cậy, sau đó mới được dùng để ra quyết định quyền.

### 3.1. Sơ đồ quyết định request

~~~mermaid
flowchart TD
    A["HTTP request tới /api/orders/123"] --> B{"Có Bearer token hợp lệ về cú pháp?"}
    B -->|"Không"| U["401 Unauthorized / Bearer challenge"]
    B -->|"Có"| C["OpaqueTokenIntrospector gọi AS hoặc cache được phê duyệt"]
    C --> D{"Có kết quả tin cậy?"}
    D -->|"AS lỗi, timeout hoặc schema sai"| E["Không cho phép request; xử lý lỗi phụ thuộc"]
    D -->|"Có"| F{"active chính xác là true?"}
    F -->|"Không"| U
    F -->|"Có"| G{"audience/token constraints đúng?"}
    G -->|"Không"| U
    G -->|"Có"| H{"Scope đáp ứng chính sách route?"}
    H -->|"Không"| I["403 Forbidden / insufficient_scope"]
    H -->|"Có"| J{"Subject/tenant được phép truy cập order?"}
    J -->|"Không"| K["403 hoặc 404 theo policy"]
    J -->|"Có"| L["Thực thi nghiệp vụ và trả response"]
~~~

**AS lỗi không phải là token inactive.** Nếu thiếu chứng cứ hợp lệ còn hạn, RS cần fail closed và phân loại outage riêng, tránh quy toàn bộ lỗi xác minh thành “người dùng cần đăng nhập lại”.

## 4. Khởi tạo Spring Boot Resource Server

Trong một dự án Spring Boot tương thích với cấu hình ví dụ, có thể khai báo dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Để kiểm thử bộ lọc và authorization bằng MockMvc, dùng test dependency tương ứng:

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

**Quản lý phiên bản dependency qua BOM/parent và kiểm tra API theo phiên bản đang dùng**. Ví dụ không tự thêm JWT decoder khi hệ thống chỉ dùng introspection opaque token.

### 4.1. Cấu hình bằng application.yml

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}
~~~

Các trường trên biểu diễn:

- **introspection-uri:** endpoint đáng tin của AS mà RS gọi để xác minh.
- **client-id:** định danh của RS/introspection caller, ví dụ orders-rs.
- **client-secret:** credential riêng của RS; trong ví dụ được đọc từ môi trường triển khai hoặc cơ chế injection tương đương.

**Không commit secret thật** vào Git, test fixture hoặc Docker image. Trong production nên dùng secret manager/KMS và cấp quyền đọc chỉ cho runtime RS. Biến môi trường không tự miễn nhiễm với debug dump, process inspection hay lỗi deployment.

### 4.2. Spring Security cần biết cấu hình nào là xác thực, cấu hình nào là cấp quyền

Cấu hình endpoint/secret chỉ cho RS khả năng **gọi introspection**, chưa nói endpoint nào yêu cầu scope nào. Ta cần thêm **SecurityFilterChain** để định nghĩa quyền theo route, và thường có thêm policy kiểm tra **audience**.

Trong nhiều trường hợp, Spring Boot có thể tự tạo cấu hình resource server từ properties khi không có bean cấu hình thay thế. Khi tự định nghĩa SecurityFilterChain, hãy **bật opaque-token resource-server support tường minh** để tránh giả định auto-config còn hoạt động giống trước.

## 5. SecurityFilterChain xác thực và phân quyền theo scope

Ví dụ API đơn hàng chỉ nhận Bearer token, không dùng cookie session để xác thực request. Java DSL sau minh họa Spring Security 6.x:

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable()) // Chỉ khi API không dựa vào cookie/session
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain denyUnmatched(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth.anyRequest().denyAll());
        return http.build();
    }
}
~~~

**Các quy tắc chính:**

1. **securityMatcher("/api/**")** chọn chuỗi filter cho API; các request ngoài API phải có chain khác hoặc fallback. Ví dụ dùng fallback **deny all** để tránh quên bảo vệ route.
2. **SessionCreationPolicy.STATELESS** phù hợp API Bearer-only; không dùng HTTP session làm nguồn authentication chính.
3. **CSRF disable** chỉ nên làm khi route **thực sự không chấp nhận credential được browser tự gửi** như cookie/session. Nếu ứng dụng đồng thời phục vụ trang web/BFF có cookie, cần đánh giá CSRF riêng; không copy vô điều kiện.
4. **authorizeHttpRequests** gắn quyền vào method/path. Order route quan trọng: route cancel đặc thù phải được kiểm tra đúng, và quy tắc broad POST được đặt sau route chuyên biệt.
5. **oauth2ResourceServer(...opaqueToken(...))** kích hoạt cơ chế Bearer + introspection.
6. **anyRequest().denyAll()** không để endpoint chưa định nghĩa policy được truy cập chỉ vì đã authenticated.

**Lưu ý matcher:** Cú pháp wildcard/path matching phụ thuộc phiên bản và loại matcher (MVC/Ant/PathPattern). Hãy test cụ thể các URL thực tế, đặc biệt POST /api/orders/{id}/cancel và trailing slash, thay vì giả định mọi pattern hoạt động như mong muốn.

### 5.1. Không lạm dụng CSRF disable

Một hệ thống kết hợp cookie session và Bearer API cần tách đường xác thực cẩn thận. Trình duyệt tự gửi cookie có thể tạo CSRF risk ngay cả khi một số endpoint cũng hỗ trợ Bearer.

Tắt CSRF vì “đây là REST API” không phải lập luận đủ. Điều kiện là **credential nào được chấp nhận** và **browser có thể tự gửi credential đó khi nạn nhân bị điều hướng hay không**.

### 5.2. Không mặc định mọi endpoint bảo vệ cần cùng scope

| Endpoint | Scope cần theo ví dụ | Quyền nghiệp vụ vẫn cần |
|---|---|---|
| GET /api/orders/{id} | orders:read | Chủ thể có quyền xem đơn/tenant. |
| POST /api/orders | orders:write | Chủ thể được tạo đơn trong tenant. |
| POST /api/orders/{id}/cancel | orders:cancel | Đơn thuộc phạm vi, trạng thái có thể hủy. |
| GET /api/admin/audit | Không có rule trong ví dụ | **denyAll**, không tự lộ quyền chỉ vì authenticated. |

**Role/authority không thay object authorization**. Một Client có SCOPE_orders:read không tự được xem mọi đơn.

## 6. Phân tích introspection request/response

### 6.1. HTTP request theo RFC 7662

Khi nhận Bearer token, RS có thể gọi:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CREDENTIAL_DUOC_BAO_VE>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

- **token** là tham số bắt buộc của introspection request.
- **token_type_hint** là gợi ý tùy chọn; không tự biến token thành loại access/refresh.
- RS phải xác thực/được AS ủy quyền bằng cơ chế mà AS hỗ trợ. Ví dụ Basic chỉ minh họa trường hợp client-secret authentication.
- URL AS được cấu hình từ nguồn **tin cậy**, không lấy từ request header/host do Client chỉ định.
- Request/response và credential phải đi qua TLS được xác minh, không ghi header/body vào trace/log.

### 6.2. Response active

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

Trong RFC 7662, **active** là trường bắt buộc kiểu Boolean; các thuộc tính khác có thể là **tùy chọn** và AS có thể giới hạn thông tin trả về theo caller.

**Không được suy:**

- HTTP 200 = token active.
- active=true = được mọi API tin AS.
- scope có tên orders:read = audience chắc chắn orders-api.
- Token từ đúng Client ID = tự được xem mọi object.
- Thiếu aud = tất cả audience đều chấp nhận.

### 6.3. Response inactive

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

AS có thể trả active=false khi token không tồn tại, hết hạn, đã thu hồi hoặc caller không có quyền biết về token đó. RS phải xem **giá trị active**, không chỉ HTTP status.

### 6.4. Introspection lỗi

| Trạng thái | Kết luận |
|---|---|
| active=false với HTTP 200 hợp lệ | Token không được AS coi là active đối với caller. |
| HTTP 401/403 từ AS vì RS caller credential sai | RS không được xác thực/ủy quyền introspection; **không kết luận token inactive**. |
| Timeout/5xx/429 của AS | Trạng thái token **chưa xác minh được**; không được fail open. |
| HTTP 200 nhưng JSON thiếu active hoặc active="true" dạng chuỗi | Schema không hợp lệ; không cấp quyền. |
| Response từ endpoint/TLS không tin cậy | Không dùng làm bằng chứng authentication. |

**Cần phân loại lỗi phụ thuộc khác invalid token.** Các phiên bản Spring Security có thể chuyển exception vào authentication failure handler; nếu sản phẩm yêu cầu HTTP 503 khi AS outage thì phải thiết kế exception translation/entry point và test, không giả định framework luôn tự phân biệt chuẩn.

## 7. SCOPE_ authority được hình thành như thế nào?

Trong cấu hình opaque-token tiêu biểu, Spring Security chuyển scope được AS cung cấp thành các **GrantedAuthority** có tiền tố **SCOPE_**.

Ví dụ AS trả:

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"]
}
~~~

Sau khi introspection thành công, các authority thường là:

~~~text
SCOPE_orders:read
SCOPE_orders:cancel
~~~

Vì vậy:

~~~java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
~~~

khớp authority được tạo cho scope tương ứng.

### 7.1. Đừng nhầm SCOPE_ với ROLE_

| Authority | Ý nghĩa thường dùng | Có tự tương đương nhau không? |
|---|---|---|
| **SCOPE_orders:read** | Quyền OAuth scope do AS trả. | **Không** tự bằng ROLE_READER. |
| **ROLE_ADMIN** | Convention Spring Security cho role. | Không tự do Client ID hay token audience sinh ra. |
| **orders:read** | Tên scope trong metadata AS. | Cần ánh xạ thành authority chính xác. |

Hàm **hasRole("ADMIN")** thường dựa trên convention ROLE_ADMIN, không tự chấp nhận SCOPE_orders:read. Khi thay đổi cách ánh xạ authority qua custom introspector, phải cập nhật tất cả authorization rules/test.

### 7.2. So khớp scope phải rõ nghĩa

Scope theo RFC 6749 là các token cách nhau bởi dấu cách. Không dùng:

~~~text
scopeText.contains("read")
~~~

vì orders:read:any hoặc payments:read có thể gây match sai. Không tự suy orders:write bao hàm orders:read, trừ khi AS–RS định nghĩa policy rõ ràng và đã được review.

### 7.3. Introspection active nhưng scope không được trả

Nếu AS không trả scope mà endpoint yêu cầu SCOPE_orders:read, rule hasAuthority sẽ không được thỏa mãn theo ánh xạ mặc định. Đó là **deny**, không nên mặc định cấp quyền rộng vì thiếu metadata.

Nếu AS có custom claim hoặc định dạng scope riêng, viết **custom mapping** chỉ từ dữ liệu được AS xác thực, không từ header do Client tự truyền.

## 8. Phân biệt route authorization và quyền dữ liệu

Ví dụ controller:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public OrderDto getOrder(@PathVariable String id,
                             Authentication authentication) {
        // Service này PHẢI xác minh subject/tenant/quyền với order id.
        return orderService.findVisibleTo(id, authentication);
    }
}
~~~

Giả sử token của user-42 có SCOPE_orders:read. Nếu user-42 gọi GET /api/orders/999 mà đơn 999 thuộc user-99, service **phải từ chối** theo quyền dữ liệu mặc dù SecurityFilterChain đã cho route đi qua.

Có thể dùng **@EnableMethodSecurity** và **@PreAuthorize** để chuyển policy vào lớp service, nhưng cần kiểm thử rule và cách truyền Authentication/subject. Không được chỉ kiểm tra authenticated rồi truy vấn đơn theo ID do Client đưa.

### 8.1. Một quyết định API đầy đủ

~~~text
allow(request) =
  trustedIntrospectionResult
  AND activeExactlyTrue
  AND receivingRSPresentInTrustedAudience
  AND tokenTemporalConstraintsSatisfied
  AND senderConstraintSatisfiedIfRequired
  AND routeRequiredScopesSatisfied
  AND objectTenantPolicyAllows(subject, object, action)
~~~

**Spring Security giúp tổ chức pipeline**, nhưng trách nhiệm định nghĩa audience, scope và quyền nghiệp vụ vẫn thuộc team thiết kế API và AS.

## 9. Audience validation: điểm cần bổ sung so với cấu hình tối giản

Trong hệ thống nhiều API, **đúng scope nhưng sai audience vẫn phải bị từ chối**.

Ví dụ:

~~~text
Resource Server nhận request: orders-api
Token introspection:
    active = true
    aud = ["payments-api"]
    scope = "orders:read"

Kết quả:
    DENY: Token không dành cho orders-api.
~~~

Một cấu hình Resource Server chỉ bật introspection và rule **hasAuthority("SCOPE_orders:read")** không được coi là bằng chứng đã kiểm tra audience. **Mặc định không nên giả định Spring Security tự enforce audience thích hợp với ứng dụng.** Hãy tạo policy rõ và kiểm thử bằng token của API khác.

### 9.1. Hợp đồng giữa AS và RS

| Thuộc tính | Ai quyết định? | RS phải kiểm tra |
|---|---|---|
| **Issuer / AS đáng tin** | AS được cấu hình/được phép. | Chỉ truy vấn endpoint tin cậy và xác minh TLS; nếu profile có iss thì kiểm tra theo contract. |
| **Audience** | AS cấp theo Client/grant/resource policy. | Đúng Resource Server hiện tại; không tin giá trị Client tự khai. |
| **Scope** | AS cấp theo quyền đã phê duyệt. | Đủ authority cho endpoint. |
| **Active/revocation/expiry** | AS quản lý token state. | Chỉ dùng metadata tin cậy; không chấp nhận token expired/inactive. |
| **Subject/tenant** | AS và domain identity/policy. | Đúng user/tenant/object ở service layer. |
| **Sender constraint** | AS cấp binding, RS xác minh proof. | DPoP/mTLS nếu token/API yêu cầu, không downgrade. |

**RFC 7662 định nghĩa aud là metadata tùy chọn**. Nếu AS không trả aud, RS không thể tự suy “được mọi API”. Có hai lựa chọn an toàn: yêu cầu AS cung cấp audience theo contract, hoặc dùng **cơ chế phân tách token theo RS đáng tin tương đương** đã được thiết kế và kiểm thử. Không mặc định mở quyền khi metadata thiếu.

### 9.2. Custom OpaqueTokenIntrospector kiểm tra audience

Mẫu sau sử dụng cách cấu hình tiêu biểu ở **Spring Security 6.x**, với delegation đến **NimbusOpaqueTokenIntrospector**:

~~~java
package example.orders.security;

import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class OpaqueIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
            @Value("${security.expected-audience}") String expectedAudience) {

        OpaqueTokenIntrospector delegate =
                new NimbusOpaqueTokenIntrospector(
                        introspectionUri, rsClientId, rsClientSecret);

        return token -> {
            OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
            Object aud = principal.getAttribute("aud");

            boolean matches = expectedAudience.equals(aud)
                    || (aud instanceof Collection<?>
                        && ((Collection<?>) aud).contains(expectedAudience));

            if (!matches) {
                throw new BadOpaqueTokenException("Token audience is not accepted");
            }
            return principal;
        };
    }
}
~~~

Bổ sung cấu hình:

~~~yaml
security:
  expected-audience: orders-api
~~~

**Các điểm cần kiểm soát:**

1. **delegate.introspect(token)** phải xác minh active và response theo AS được tin cậy. Nếu delegate báo token sai/lỗi, không bỏ qua exception.
2. **expectedAudience** lấy từ cấu hình server được bảo vệ; **không lấy từ X-Audience, host do Client tự cung cấp hoặc query parameter**.
3. Nếu **aud** là chuỗi hoặc collection, dùng so khớp **exact equality**. Không dùng startsWith, contains substring hoặc wildcard mơ hồ.
4. Nếu **aud** thiếu hoặc sai kiểu, logic trên **từ chối**, phù hợp chính sách yêu cầu audience của API.
5. Đoạn code minh họa bảo vệ audience; production còn cần validation thời gian, issuer/profile, token type và sender constraint theo hợp đồng AS.
6. **NimbusOpaqueTokenIntrospector** được dùng để minh họa API Spring Security 6.x; phải kiểm tra implementation/builder tương ứng khi nâng phiên bản.

### 9.3. Gắn custom introspector vào filter chain

Khi Spring Boot sử dụng bean **OpaqueTokenIntrospector** do ứng dụng cung cấp, có thể dùng cấu hình Resource Server tương ứng. Để làm rõ sự phụ thuộc, cách cấu hình tường minh trong method của SecurityFilterChain là:

~~~java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http,
                        OpaqueTokenIntrospector audienceCheckingIntrospector)
        throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(audienceCheckingIntrospector)));
    return http.build();
}
~~~

Đây là **mẫu thay thế** phần method API của ví dụ ở mục 5, **không phải khai báo thêm một SecurityFilterChain trùng route**. Khi tích hợp thật, gộp các rule, session/CSRF policy và introspector vào **một chain đúng thứ tự**. Ví dụ có nhiều SecurityFilterChain phải kiểm tra matcher và Order không đè nhau.

### 9.4. Issuer và thời hạn cũng cần chính sách cụ thể

**Issuer:** Nếu ứng dụng chỉ tin một AS, cấu hình introspection URL cố định là một ranh giới quan trọng. Nếu hỗ trợ nhiều issuer, cần chọn AS từ mapping tin cậy (tenant/route), không dựa vào chuỗi token hoặc host do Client tự khai; phải ngăn token từ AS A bị chấp nhận dưới chính sách AS B.

**Expiration:** AS chịu trách nhiệm đánh giá token còn active. Nếu AS trả **exp**, RS/cache cần không sử dụng response sau expiration. Nếu AS không trả exp, chính sách cache phải hữu hạn và phù hợp yêu cầu độ mới.

**nbf/iat:** Những metadata thời gian, khi được trả, phải được diễn giải nhất quán theo Unix timestamp/profile. **iat không thay active/exp**, và không thể tự chứng minh token còn được phép dùng.

**Token type:** Không để refresh token hoặc authorization code bị dùng như access token chỉ vì cùng đi qua introspection; cần hợp đồng AS/RS giới hạn loại token chấp nhận.

### 9.5. Tránh sai khi yêu cầu resource

Nếu AS hỗ trợ [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707), Client có thể yêu cầu token cho một resource cụ thể:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CONFIDENTIAL_CLIENT_AUTH>

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

**resource** trong token request là yêu cầu đầu vào, **AS vẫn quyết định thực cấp audience**. Một AS có thể ánh xạ resource URI thành audience ID **orders-api**. Không giả định mọi AS trả aud đúng nguyên URI hoặc hỗ trợ RFC 8707; phải xác định mapping của hệ thống.

## 10. Principal, Authentication và method security

Sau khi Spring Security xác thực token, controller/service có thể đọc Authentication hoặc OAuth2AuthenticatedPrincipal. Nhưng chúng phải đến từ **Spring Security context đã xác thực**, không lấy claim từ request header tự đặt.

### 10.1. Lấy subject/Client khi cần

~~~java
@RestController
@RequestMapping("/api/me")
public class MeController {

    @GetMapping
    public Map<String, String> current(Authentication authentication) {
        // Tên principal đến từ dữ liệu authentication được xác minh.
        String name = authentication.getName();
        return Map.of("principal", name);
    }
}
~~~

Ví dụ chỉ minh họa cách truy cập principal. Một backend thực tế **không nên mặc định username chính là database user ID**. Với client credentials grant, principal có thể đại diện Client thay vì người dùng; profile/hợp đồng AS quyết định cách ánh xạ **sub/client_id/tenant**.

### 10.2. Method security cho quyền domain

Khi đã bật **@EnableMethodSecurity**, có thể dùng một bean kiểm tra quyền object:

~~~java
@Service
public class OrderQueryService {
    private final OrderRepository repository;
    private final OrderAuthorization orderAuthorization;

    public OrderQueryService(OrderRepository repository,
                             OrderAuthorization orderAuthorization) {
        this.repository = repository;
        this.orderAuthorization = orderAuthorization;
    }

    @PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
    public OrderDto getVisibleOrder(String orderId) {
        return repository.findProjectedOrder(orderId)
                .orElseThrow(NotFoundException::new);
    }
}
~~~

Đây là **mẫu kiến trúc**, các type phụ thuộc (OrderDto, OrderRepository, OrderAuthorization, NotFoundException) cần được định nghĩa trong dự án. Phương thức **canRead** phải kiểm tra tenant/chủ thể và quyền trên **orderId**, không chỉ return true khi token có SCOPE_orders:read. Đối với @PreAuthorize có reference parameter, cần cấu hình/discovery tên tham số đúng theo build.

**Không truyền raw token vào business service** khi Authentication đã cung cấp thông tin đủ dùng. Giảm việc lộ Bearer credential qua log, exception hoặc tracing ở lớp nghiệp vụ.

### 10.3. User-delegated token khác workload token

| Grant/ngữ cảnh | Principal có thể đại diện | Quyền cần xét |
|---|---|---|
| User-delegated authorization code | Người dùng và Client được ủy quyền. | Scope, tenant/object, consent/session. |
| Client credentials | Workload/Client. | Quyền service account và đối tượng mà workload được truy cập. |
| Token exchange/on-behalf-of | Có thể chứa subject + actor tùy profile. | AS delegation policy, audience downstream, quyền hành động. |

**Không tạo user ảo toàn quyền từ client_id**. Nếu Client credentials được cấp scope đọc, RS vẫn phải xác định workload đó được đọc dữ liệu nào.

## 11. Quản lý secret và ranh giới AS–RS

Credential cấu hình tại **opaquetoken.client-id/client-secret** là **credential của Resource Server (introspection caller)** trong thiết kế ví dụ. Nó không phải token Client gửi đến API.

### 11.1. Phân loại credential

| Credential | Ai dùng? | Mục đích | Nếu lộ |
|---|---|---|---|
| **Bearer access token** | Client trình tới RS. | Quyền gọi API đến audience cho phép. | Có thể replay ở RS đúng audience khi còn active. |
| **Client secret của billing-worker** | Confidential OAuth Client gọi AS token endpoint. | Xin token mới theo grant. | Có thể giả danh Client để xin token. |
| **Secret orders-rs để introspect** | RS gọi AS. | Tra trạng thái token với caller được ủy quyền. | Có thể lạm dụng introspection/metadata trong phạm vi AS cho phép. |
| **Refresh token** | Client dùng tại AS token endpoint. | Xin access token mới. | Có thể lạm dụng grant nhiều lần nếu không có bảo vệ bổ sung. |
| **DPoP/mTLS private key** | Bên gửi giữ khóa, ký proof/chứng minh mTLS. | Ràng buộc token với bên giữ khóa. | Có thể làm suy yếu sender constraint. |

### 11.2. Nguyên tắc bảo vệ

- Không hardcode Client/RS secrets trong Java/YAML repository, Docker image hay frontend bundle.
- Dùng secret manager, KMS hoặc injection runtime có kiểm soát, phân quyền theo service identity.
- TLS và xác minh certificate khi RS gọi AS.
- Không gửi token/RS credential sang endpoint từ input Client, tránh SSRF/credential exfiltration.
- Không log **Authorization Bearer header**, Basic header, token endpoint body, introspection form body hoặc response metadata nhạy cảm.
- Xoay credential RS độc lập với Client secret của ứng dụng xin token.
- Tách production/staging và quyền introspection theo audience/tenant khi AS hỗ trợ.
- Hạn chế quyền của introspection caller: RS orders-api không cần metadata của token chỉ dành cho payments-api.

### 11.3. Không mở introspection cho browser

Một SPA/public Client không nên giữ secret introspection để tự hỏi AS về token rồi thông báo cho API rằng token active. **RS phải thực hiện xác minh bằng nguồn tin cậy**, vì dữ liệu Client tự báo không phải bằng chứng cấp quyền.

## 12. Hiệu năng của introspection và AS outage

Với mô hình introspection trực tuyến, mỗi request tới RS có thể làm phát sinh một HTTP request khác đến AS nếu không có caching. Điều này có ảnh hưởng rõ đến **latency, throughput, tail latency và failure dependency**.

### 12.1. Mô hình độ trễ đơn giản

~~~text
T_total_API =
  T_gateway
  + T_authentication_and_introspection
  + T_authorization
  + T_business_logic
  + T_network
~~~

Nếu introspection thêm 25 ms cho mỗi request, một API rất nhanh có thể bị chi phối bởi đường xác minh. Con số trên chỉ là ví dụ; phải đo p50/p95/p99 thực tế và phân biệt cache hit/miss.

**Không mặc định opaque token introspection có sẵn cache dương ở mọi cấu hình Spring Security.** Cơ chế mặc định có thể gọi AS cho mỗi authentication; nếu cần cache, phải kiểm tra implementation thực và thiết kế rõ ràng thay vì suy đoán.

### 12.2. Timeout, retry và circuit breaker

Một thiết kế production cần:

- **Connect/read timeout hữu hạn** khi gọi AS.
- Connection pooling, giới hạn số request đồng thời.
- Retry có budget/deadline, backoff/jitter cho lỗi tạm thời **khi an toàn**.
- Circuit breaker để tránh khuếch đại AS outage.
- Rate limit theo client/API khi có nguy cơ token guessing hoặc request flood.
- Metrics cho introspection p95/p99, 429/5xx, 401 caller error, cache hits, dependency unavailable.
- HA/multi-zone của AS/token store theo mức quan trọng của API.

Các builder, HTTP client adapter và timeout APIs của **OpaqueTokenIntrospector** có thể khác nhau theo phiên bản Spring Security/Spring Boot. **Không dựa vào timeout mặc định nếu chưa xác minh**; cấu hình/test timeout thực tế của HTTP client được introspector sử dụng.

### 12.3. AS lỗi phải fail closed

~~~mermaid
flowchart TD
    A["RS cần xác minh token"] --> B{"Có cached introspection còn TTL và đúng ngữ cảnh?"}
    B -->|"Có"| C["Kiểm tra active, audience, scope, expiry, policy hiện tại"]
    B -->|"Không"| D["Gọi AS introspection qua TLS"]
    D --> E{"AS trả kết quả xác minh tin cậy?"}
    E -->|"Có"| F["Áp dụng metadata và quyền domain"]
    E -->|"Không, timeout/5xx/401 của caller"| G["Từ chối truy cập; lỗi phụ thuộc theo policy"]
    C --> H{"Mọi điều kiện đạt?"}
    F --> H
    H -->|"Có"| I["Cho phép thao tác"]
    H -->|"Không"| J["401/403 tùy nguyên nhân"]
~~~

**Không thực hiện:**

~~~text
catch (introspectionTimeout) {
    return permitAll();
}
~~~

Nếu AS trả active:false, đó là kết quả token inactive và cần từ chối. Nếu AS timeout hoặc credential RS sai, RS **không có bằng chứng token active**. Có thể dùng cache đã xác minh còn hạn theo policy, nhưng không cho phép request chỉ để giữ uptime.

### 12.4. Không đánh đồng 401 token invalid với 503 phụ thuộc

Spring Security có thể chuyển một số exception introspection vào authentication failure path. Nếu hệ thống muốn trả **503 Service Unavailable** cho outage AS mà vẫn dùng **401 invalid_token** cho token thật sự inactive/sai audience, phải:

1. Phân loại lỗi token vs lỗi transport/AS dependency **trước** khi dịch thành HTTP.
2. Cấu hình failure handler/exception translation phù hợp phiên bản.
3. Không để attacker kích hoạt nhánh 503 tùy tiện bằng token sai cú pháp.
4. Kiểm thử AS timeout, 500, 429, TLS failure, RS credential invalid.
5. Giữ nguyên hành vi fail closed, không làm cache stale sống vô hạn.

Không copy một exception handler chung cho tất cả OAuth2AuthenticationException rồi tự quyết định 503; lỗi token không hợp lệ vẫn cần mã auth thích hợp.

## 13. Introspection caching: tốc độ và độ mới

**Positive cache** giúp giảm tải AS, nhưng có thể trì hoãn nhận biết token đã bị thu hồi. Đặt TTL là một **quyết định security**, không chỉ hiệu năng.

### 13.1. Bound cache TTL bởi expiration

Nếu response có exp:

~~~text
remainingLifetime = max(0, expUnixSeconds - nowUnixSeconds)
positiveCacheTTL = min(configuredMaxTTL, remainingLifetime)
~~~

Nếu thiếu exp, cần TTL hữu hạn được phê duyệt; không dùng TTL vô hạn. Khi AS trả active:false, negative caching nếu có phải **rất thận trọng**, phù hợp chính sách và threat model (ví dụ token vừa cấp chưa đồng bộ sang read replica).

### 13.2. Cache key cần đúng ngữ cảnh

Không nên xây cache global chỉ theo raw token rồi dùng metadata của RS A như kết quả được AS ủy quyền cho RS B. Một cache an toàn có thể cần:

~~~text
cache_namespace:
    trusted_issuer_id
    resource_server_identity
    tenant_context
    token_type_or_grant_context
    current_policy_version

lookup_key:
    HMAC(cache_key, raw_opaque_token)
~~~

Đây là **mô hình khái niệm**; key encoding phải không mơ hồ, HMAC key phải được bảo vệ, và cache không được log nguyên token. Nếu cache chỉ lưu introspection metadata, vẫn phải đánh giá audience/scope theo chính sách **hiện tại** sau khi lấy cache hit.

### 13.3. Thu hồi và cache lag

Ví dụ:

~~~text
10:00:00 RS introspect token A -> active=true, cache 30 giây.
10:00:05 AS revoke token A.
10:00:10 RS còn cache active nếu chưa nhận invalidation.
10:00:30 Cache hết TTL, RS introspect lại -> active=false.
~~~

Trong kịch bản đơn giản, độ trễ nhận biết revoke có thể gần **25 giây** sau lúc AS revoke. Thực tế còn ảnh hưởng AS state replication, cache tại AS, nhiều vùng, clock skew và requests in-flight.

**Không tuyên bố “revoke lập tức” khi chỉ dựa vào database update.** Cần đo revocation propagation SLO từ AS đến request bị RS từ chối.

### 13.4. Cache không được kéo dài token đã hết hạn

Khi cache có active:true, RS vẫn không được dùng kết quả sau exp. Khi AS outage, một kết quả cache hết TTL không được coi là “còn active thêm một chút” trừ khi hệ thống có chính sách trust/freshness khác được chứng minh; trong thiết kế API bảo mật nên **fail closed**.

### 13.5. Tách cache token và cache quyền dữ liệu

- **Introspection cache** chứa trạng thái/scope/audience token.
- **Authorization decision cache** có thể chứa quyền user-42 được đọc order-123 theo policy/version.

Hai loại có rủi ro khác nhau. Token active sau khi user bị gỡ quyền ở business database không cho phép dùng cache quyết định allow cũ vô hạn. Authorization decision cache phải ràng buộc với **subject, tenant, action, resource ID, policy version và expiration** theo mức rủi ro.

## 14. Error handling theo RFC 6750 và hành vi API

Những kết quả HTTP thường dùng:

| Điều kiện | Kết quả nên cân nhắc | Lưu ý |
|---|---|---|
| Không có Bearer token ở protected route | **401 Unauthorized** với Bearer challenge. | Client cần trình access token. |
| Token sai định dạng hoặc AS trả active:false | **401 invalid_token**. | Không ghi raw token trong error body. |
| Token active nhưng sai audience | **401 invalid_token** thường phù hợp. | Token không hợp lệ đối với RS này. |
| Token đúng audience, thiếu scope route | **403 insufficient_scope**. | Refresh cùng grant không tự tăng quyền. |
| Token đủ scope nhưng thiếu quyền object/tenant | **403/404** theo policy. | Không tiết lộ sự tồn tại object nếu policy muốn che. |
| Token DPoP/mTLS-bound thiếu proof | Từ chối theo profile, thường nhánh **401**. | Không downgrade sang Bearer. |
| AS introspection timeout, 5xx, schema sai | **Fail closed**; **503** có thể là status ứng dụng chọn. | Không kết luận token inactive. |
| AS trả 401 do credential introspection RS sai | Lỗi cấu hình/credential RS. | Không đổi thành “user phải login lại” như nguyên nhân gốc. |

### 14.1. Challenge minh họa

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Thông báo 503 phụ thuộc:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

HTTP 503 JSON body là **quy ước API minh họa**, không phải body bắt buộc của RFC 7662. Không phản hồi cụ thể “token này tồn tại nhưng dành cho payments-api” cho caller không được phép nếu làm lộ metadata token.

### 14.2. 401 không được tạo refresh loop vô hạn

Một Client có thể xin token mới khi RS trả invalid_token theo chính sách. Nhưng nếu nguyên nhân là **sai audience**, token mới với cùng cấu hình audience cũ sẽ vẫn sai.

**Không retry vô hạn:** Client cần chọn resource/scope đúng từ AS và giới hạn vòng thử; 403 insufficient_scope hoặc 503 introspection outage không phải lý do hợp lệ để liên tục refresh cùng token family.

### 14.3. CORS khác CORS/preflight và Authorization

CORS là cơ chế browser kiểm soát cross-origin calls; nó **không xác minh access token**. Có thể cấu hình CORS riêng cho API browser, nhưng không dùng CORS allowlist như thay thế audience, scope hay introspection.

Một OPTIONS preflight có thể được xử lý theo cấu hình CORS mà không yêu cầu Bearer token, nhưng **request API thực tế** vẫn phải qua SecurityFilterChain. Đừng mở toàn bộ route chỉ để preflight chạy được.

## 15. Resource Server không phải OAuth2 Login hay Authorization Server

Spring Security cung cấp nhiều tính năng liên quan OAuth nhưng mỗi tính năng có nhiệm vụ khác:

| Chức năng | Khi dùng | Không có nghĩa |
|---|---|---|
| **oauth2ResourceServer().opaqueToken(...)** | API nhận Bearer access token và introspect. | Không tự đăng nhập người dùng hay phát token. |
| **oauth2ResourceServer().jwt(...)** | API nhận JWT access token và xác minh theo JwtDecoder. | Không tự introspect opaque token. |
| **oauth2Login(...)** | Web app đăng nhập người dùng qua OAuth/OIDC. | Không thay filter bảo vệ Bearer API. |
| **oauth2Client(...)** | App đóng vai OAuth Client khi gọi dịch vụ khác/xin token. | Không biến API thành Resource Server tự động. |
| **Authorization Server implementation** | Thành phần phát token, quản lý grant/revocation. | Không phải vai trò mặc định của Spring Security Resource Server. |

**Một ứng dụng có thể mang nhiều vai trò**, ví dụ BFF vừa là OAuth Client vừa có API Resource Server, nhưng cần tách SecurityFilterChain, secret, session/CSRF và trust boundary phù hợp.

### 15.1. Một lỗi thiết kế phổ biến

Không gửi request kiểu:

~~~http
GET /api/orders/123 HTTP/1.1
X-Token-Active: true
X-Token-Scope: orders:read
~~~

rồi coi như xác minh token. Header tự khai từ Client không thay AS introspection. Tương tự, không gọi introspection từ browser rồi gửi JSON active:true cho backend.

**Chỉ nguồn tin cậy và policy tại RS có quyền kết luận truy cập**.

## 16. Kiểm thử SecurityFilterChain bằng MockMvc

Bài kiểm thử nên tách rõ **authorization policy** và **introspection integration**. MockMvc có thể giả lập một Authentication thành công để kiểm tra route/authority; điều đó không chứng minh AS đã trả active hay audience được xác minh.

### 16.1. Ví dụ kiểm tra scope bằng opaqueToken() trong spring-security-test

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationMockMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void getOrderWithReadScopeReachesBusinessLayer() throws Exception {
        mvc.perform(get("/api/orders/123")
                .with(opaqueToken()
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }

    @Test
    void getOrderWithoutReadScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/orders/123")
                .with(opaqueToken()
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_payments:read"))))
            .andExpect(status().isForbidden());
    }
}
~~~

**Điều kiện:** Để test đầu tiên trả 200, ứng dụng test phải có endpoint/service fixture hợp lệ, dữ liệu order-123 và quyền object được chuẩn bị phù hợp. Nếu service layer từ chối vì thiếu dữ liệu/quyền, **trả 403/404 cũng có thể đúng**; trong thực tế hãy mock business service có kiểm soát hoặc kiểm tra đúng kết quả ở boundary mong muốn.

**Giới hạn quan trọng:** **opaqueToken() test helper** tạo trạng thái authentication phục vụ kiểm thử, **không nhất thiết gọi introspection endpoint**. Kết quả PASS không chứng minh NimbusOpaqueTokenIntrospector đã kết nối AS hay custom audience check hoạt động.

### 16.2. Route matching tests

Các bài test nên bao gồm:

| Request | Authority | Kỳ vọng ở lớp route |
|---|---|---|
| GET /api/orders/123 | SCOPE_orders:read | Qua route authorization, còn object policy. |
| GET /api/orders/123 | SCOPE_payments:read | 403 do thiếu scope. |
| POST /api/orders/123/cancel | SCOPE_orders:cancel | Qua route, còn điều kiện hủy đơn. |
| POST /api/orders/123/cancel | SCOPE_orders:write | 403 nếu cancel yêu cầu scope riêng. |
| POST /api/orders | SCOPE_orders:write | Qua route, còn permission tạo đơn. |
| GET /api/admin/audit | SCOPE_orders:read | Bị deny theo fallback/rule, trừ khi có policy riêng. |
| GET /api/orders/123 không có token | Không có authentication | 401 theo Bearer entry point. |

Ngoài ra phải kiểm tra **trailing slash, URL encoded path, case sensitivity, route ngoài /api/** và các filter chain có thứ tự khác. Một route bypass security do matcher sai có thể vô hiệu mọi chính sách token.

## 17. Integration test: giả lập AS introspection, kiểm tra cả token state

Một test integration cần cho request Bearer đi qua **filter chain thật** và cho **OpaqueTokenIntrospector thật** gọi một **AS stub** bằng HTTP trong môi trường kiểm soát. Có thể sử dụng WireMock, MockWebServer hoặc stub service phù hợp.

### 17.1. Dữ liệu AS stub

**Token hợp lệ** dành cho orders-api:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

**Token active nhưng sai audience:**

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 1893492600
}
~~~

**Token inactive:**

~~~json
{"active": false}
~~~

Những thời điểm exp ở ví dụ là Unix timestamp minh họa. Trong kiểm thử chạy thực, hãy sinh exp tương đối với đồng hồ test hoặc clock cố định, không dùng một ngày cứng đã qua khiến kết quả phụ thuộc thời gian.

### 17.2. Luồng test cần chứng minh

~~~mermaid
sequenceDiagram
    autonumber
    participant Test as Integration Test
    participant RS as Spring Security RS
    participant AS as Mock Introspection AS
    Test->>RS: GET /api/orders/123 + Bearer test_token_A
    RS->>AS: POST /introspect, client auth + token A
    AS-->>RS: active=true, aud=orders-api, scope=orders:read
    RS->>RS: Custom audience validation và scope rule
    RS-->>Test: Kết quả đúng business fixture
    Test->>RS: GET /api/orders/123 + Bearer test_token_B
    RS->>AS: POST /introspect, token B
    AS-->>RS: active=true, aud=payments-api, scope=orders:read
    RS-->>Test: 401 / token invalid tại orders-api
~~~

**Quan trọng:** Nếu bài test tự thay OpaqueTokenIntrospector bằng mock trả principal đã được phép, nó **không test** code tạo HTTP introspection, auth caller, HTTP error handling hoặc custom audience wrapper. Hãy có **một suite riêng đi qua HTTP stub thật**.

### 17.3. Phải kiểm tra secret/Authorization header không rò

Với AS mock, khẳng định RS gửi đúng Client authentication theo hợp đồng nhưng **không ghi credential vào logs/traces**. Dùng token/caller credential **giả chỉ dùng trong test**, không dùng secret production.

Các trường hợp integration bắt buộc:

1. AS trả active:false.
2. AS trả active:true, aud sai.
3. AS trả active:true, aud thiếu.
4. AS trả active:true, scope thiếu.
5. AS trả HTTP 200 nhưng active là chuỗi thay Boolean.
6. AS trả timeout, 429, 5xx.
7. AS trả 401 do credential RS sai.
8. Introspection endpoint TLS/certificate sai.
9. AS trả exp đã qua hoặc RS cache vượt exp.
10. AS trả token có issuer/profile khác với contract nếu ứng dụng yêu cầu kiểm tra.
11. Nhiều issuer/tenant cùng tồn tại, không bị metadata cross-contamination.
12. Sender-bound token thiếu DPoP/mTLS proof nếu hệ thống hỗ trợ binding.

### 17.4. Unit test riêng custom audience decorator

Không cần HTTP thật để kiểm tra so khớp audience. Tạo một delegate giả trả OAuth2AuthenticatedPrincipal với:

~~~text
Case A: aud = "orders-api"                      => ACCEPT
Case B: aud = ["orders-api"]                    => ACCEPT
Case C: aud = ["payments-api"]                  => REJECT
Case D: aud = "orders-api-staging"              => REJECT
Case E: aud = null                             => REJECT
Case F: aud = 123                              => REJECT
Case G: aud = ["payments-api","orders-api"]     => ACCEPT chỉ khi AS policy cho phép multi-audience
~~~

**ACCEPT** ở đây chỉ có nghĩa qua **bước audience**, không có nghĩa đủ quyền route/object. Các kiểu dữ liệu được test phải phù hợp response schema/claim conversion mà introspector thật trả.

## 18. Case study: orders-api và payments-api dùng chung AS

### 18.1. Bối cảnh và yêu cầu

Một nền tảng có:

- **AS:** auth.example.test.
- **Client:** shopping-web.
- **Spring Security RS O:** orders-api, expected audience **orders-api**.
- **Spring Security RS P:** payments-api, expected audience **payments-api**.
- **Token O:** opaque token, scope orders:read, aud orders-api.
- **Token P:** opaque token, scope payments:read, aud payments-api.
- **RS introspection credentials:** orders-rs và payments-rs tách biệt.

Hệ thống yêu cầu không nhận token sai API ngay cả khi cả hai RS cùng tin một AS.

### 18.2. Sai lầm khi chỉ kiểm tra scope

Một request tới orders-api:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <TOKEN_P>
~~~

AS có thể trả:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"]
}
~~~

Nếu ứng dụng chỉ check **hasAuthority("SCOPE_orders:read")**, token P có thể vượt bước route dù không dành cho orders-api. Đó là **cross-resource token substitution**.

**Sửa đúng:** Custom OpaqueTokenIntrospector hoặc policy tương đương từ nguồn tin cậy kiểm tra **audience orders-api** trước khi coi token là authenticated/authorized cho API này.

### 18.3. Token O bị lộ qua trace

Nếu một proxy ghi:

~~~text
http.request.header.authorization =
    "Bearer <TOKEN_O>"
~~~

người đọc trace có thể thử dùng token O tại orders-api. Audience restriction **không tự ngăn same-audience replay**.

Biện pháp bổ sung:

- Không capture raw token trong logs/traces, áp dụng redaction tại nguồn.
- Lifetime ngắn và thu hồi qua AS khi incident.
- RS introspection cache TTL theo security SLO.
- Object/tenant authorization trên order ID.
- Sender-constrained token như DPoP/mTLS nếu AS, Client và RS hỗ trợ đúng profile.

### 18.4. Kết luận case study

Ba lớp khác nhau:

~~~text
Lớp 1 — AS: token active, issuer/resource, lifetime, revoke.
Lớp 2 — Spring Security RS: đúng audience + scope theo route.
Lớp 3 — Domain Service: đúng user/tenant/order/action, policy nghiệp vụ.
~~~

Bỏ một lớp có thể tạo lỗ hổng dù hai lớp còn lại hoạt động đúng.

## 19. Checklist triển khai thực tế

### 19.1. Cấu hình Spring Security

- [ ] Đã chọn **opaque-token introspection** thay vì JWT decoder khi token thuộc mô hình opaque.
- [ ] Dependency Spring Resource Server và phiên bản DSL phù hợp.
- [ ] Introspection URI trỏ AS tin cậy, xác minh TLS, không lấy từ request Client.
- [ ] Credential riêng của RS được inject từ nguồn bí mật, không hardcode.
- [ ] SecurityFilterChain bảo vệ đúng routes và có fallback deny phù hợp.
- [ ] HTTP method/path matcher được kiểm thử, kể cả route đặc thù và URL encoding.
- [ ] Authentication stateless khi API thực sự Bearer-only.
- [ ] CSRF policy phù hợp cách browser gửi credential; không tắt máy móc.
- [ ] CORS được xử lý riêng, không xem là authorization.
- [ ] Endpoint health/metrics có policy rõ, không vô tình công khai dữ liệu nhạy cảm.

### 19.2. Token và quyền

- [ ] Chỉ chấp nhận AS/issuer tin cậy và introspection response có schema đúng.
- [ ] **active phải là Boolean true**, không suy từ HTTP 200.
- [ ] Audience đúng chính RS hoặc có ánh xạ tin cậy; thiếu aud không mặc định allow.
- [ ] Scope đúng endpoint, ánh xạ thành authority đúng convention.
- [ ] Expiration, revocation, token type và binding được áp dụng theo contract.
- [ ] Object/tenant/business authorization được kiểm tra độc lập với SCOPE_.
- [ ] Token audience API khác bị từ chối ở cả gateway và backend.
- [ ] Multi-audience, multi-issuer và tenant boundaries có policy/test riêng.
- [ ] Nếu DPoP/mTLS bắt buộc, proof được xác minh và không downgrade Bearer.

### 19.3. Reliability và bảo mật vận hành

- [ ] Introspection client có connect/read timeout hữu hạn và pooling.
- [ ] Retry/backoff/circuit breaker được kiểm thử khi AS chậm/đứt.
- [ ] Lỗi AS không dẫn đến fail open.
- [ ] Phân biệt invalid token vs introspection unavailable theo chính sách HTTP.
- [ ] Introspection cache (nếu có) giới hạn TTL bởi exp và revocation SLO.
- [ ] Cache phân tách issuer, RS identity, tenant và policy context khi cần.
- [ ] Có cách rotate/revoke credential introspection của RS.
- [ ] Không log Bearer token, Basic credential, token form body, response metadata nhạy cảm.
- [ ] AS token issuance/revoke và RS cache propagation được quan sát bằng metrics.
- [ ] Có phương án AS outage/DB replica lag và incident response.

### 19.4. Kiểm thử trước triển khai

- [ ] MockMvc kiểm tra route scopes và fallback, không coi test helper là introspection thật.
- [ ] Integration test có AS stub và request Bearer qua filter chain.
- [ ] Test active:false, wrong audience, missing aud, missing scope, expired, revoked.
- [ ] Test AS timeout/401 caller/429/5xx/invalid schema.
- [ ] Test authorization object/tenant khác chủ thể.
- [ ] Test header spoofing và backend bypass gateway.
- [ ] Test không phát tán credential qua trace/error response.
- [ ] Test revocation latency với các cache/replica đang bật.
- [ ] Đảm bảo sample/test credentials không phải production secrets.

## 20. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Spring Security nhận Bearer header thì token được chấp nhận.” | Cần introspection hoặc validation, policy audience/scope và quyền đối tượng. |
| “Opaque token là JWT nhưng đã mã hóa.” | Opaque là handle/chuỗi không tự cung cấp claim theo cách decode JWT. |
| “Chỉ đặt introspection-uri thì mọi route tự an toàn.” | Phải thiết kế SecurityFilterChain và authorization rules, kiểm thử fallback. |
| “active:true tự chứng minh đúng audience.” | Token có thể active nhưng dành cho API khác. |
| “Spring mặc định kiểm tra audience theo tên ứng dụng.” | Không được giả định; yêu cầu mapping/validation riêng. |
| “HTTP 200 introspection nghĩa active.” | active là Boolean trong body, có thể false. |
| “AS trả 401 introspection nghĩa người dùng bị thu hồi token.” | Có thể credential RS sai; đó là lỗi phụ thuộc. |
| “SCOPE_orders:read chính là ROLE_ADMIN.” | Authority và role là hai convention khác nhau. |
| “Một scope đọc cho phép đọc mọi đơn.” | Còn phải kiểm tra chủ thể, tenant và object. |
| “Client ID là subject của mọi grant.” | Client credentials và user-delegated grants khác nhau. |
| “Spring Security tự thu hồi token khi logout.” | Token state/revocation thuộc AS/policy; cần cơ chế cụ thể. |
| “Opaque token luôn bị gọi AS mỗi request với cache tự động chuẩn.” | Hành vi phụ thuộc cấu hình/implementation; không tự giả định cache. |
| “Cache active có thể dùng mãi khi AS down.” | Cache cần TTL, không vượt exp và đúng ngữ cảnh. |
| “AS down thì tạm cho phép request.” | Fail open tạo lỗ hổng; cần fail closed khi thiếu chứng cứ tin cậy. |
| “401 invalid_token, 403 insufficient_scope và 503 AS outage giống nhau.” | Nguyên nhân và cách xử lý khác nhau. |
| “Tắt CSRF là bước bắt buộc cho REST.” | Phụ thuộc loại credential/browser flow; phải xét threat model. |
| “CORS bảo vệ API thay authentication.” | CORS không xác minh access token hay phân quyền dữ liệu. |
| “Dùng MockMvc opaqueToken() đã chứng minh introspection thật.” | Helper có thể bỏ qua network/validator; cần AS stub integration. |
| “Nếu có AS thì mọi dữ liệu trong token đều đáng tin để cấp quyền.” | RS phải kiểm tra contract, audience, scope, subject và business policy. |
| “Token opaque không cần bảo vệ khỏi log.” | Raw Bearer token vẫn có thể bị replay. |
| “Client secret trong application.yml là vô hại vì server-side.” | Secrets trong repository/image/log vẫn có thể lộ; cần secret management. |

## 21. Câu hỏi tự kiểm tra

1. Phân biệt Resource Server, Authorization Server và OAuth Client trong ví dụ orders-api.
2. Vì sao Spring Security phải xác thực Bearer token thay vì tin mọi Authorization header?
3. Opaque token khác JWT ở chỗ nào trong cơ chế xác minh?
4. Vai trò của BearerTokenAuthenticationFilter và OpaqueTokenIntrospector là gì?
5. Cấu hình Boot nào xác định introspection URI và credential caller RS?
6. Vì sao credential introspection của RS phải khác quyền public Client?
7. Một introspection trả HTTP 200 và active:false: RS phải làm gì?
8. Token active:true, aud=payments-api, scope=orders:read gửi tới orders-api. Vì sao cần từ chối?
9. Nếu AS không trả aud nhưng API bắt buộc audience, phương án an toàn là gì?
10. Vì sao custom audience validator phải exact match, không dùng startsWith?
11. Phân biệt SCOPE_orders:read với ROLE_ADMIN và hasRole/hasAuthority.
12. Khi scope trong introspection thiếu, rule yêu cầu SCOPE_orders:read có nên allow không?
13. Vì sao SessionCreationPolicy.STATELESS có ích cho Bearer-only API?
14. Trường hợp nào vô hiệu CSRF có thể gây rủi ro dù đây là REST endpoint?
15. Một Client có orders:read có được xem đơn của tenant khác không?
16. Khi AS introspection timeout, vì sao không thể trả active:false hoặc true như đã được xác minh?
17. Khi AS credential RS sai và AS trả 401, client app có cần refresh token liên tục không?
18. Introspection cache phải giới hạn TTL bằng exp như thế nào?
19. Nếu AS revoke token 5 giây sau khi RS cache active 30 giây, rủi ro độ trễ còn lại là bao nhiêu trong ví dụ đơn giản?
20. Vì sao cache metadata từ orders-rs không tự áp dụng cho payments-rs?
21. MockMvc opaqueToken() xác minh được điều gì và bỏ qua điều gì?
22. Hãy lập integration test AS stub cho token active nhưng sai audience.
23. Hãy phân biệt Spring oauth2ResourceServer, oauth2Client, oauth2Login và Authorization Server.
24. Khi gateway route /payments bị cấu hình nhầm, phải kiểm thử audience ở đâu?
25. Đề xuất checklist production để vừa bảo vệ credential RS vừa duy trì SLO introspection trong AS outage.

**Ghi nhớ:** **Spring Security Resource Server** bảo vệ API bằng cách trích Bearer access token, xác minh qua **RFC 7662 introspection** khi dùng opaque mode, rồi áp dụng **authority SCOPE_**, audience và quyền nghiệp vụ. **Introspection active=true là điều kiện cần nhưng không đủ**: token phải đúng Resource Server, scope/expiry/binding và quyền chủ thể trên dữ liệu. Hãy giữ **introspection credentials server-side**, cấu hình timeout/cache/revocation rõ, **fail closed** khi không xác minh được và kiểm thử bằng cả MockMvc lẫn AS stub thật. Spring Security là lớp thực thi, không thay thế thiết kế chính sách cấp quyền của AS và domain service.

## Tài liệu tham khảo

- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 mTLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
