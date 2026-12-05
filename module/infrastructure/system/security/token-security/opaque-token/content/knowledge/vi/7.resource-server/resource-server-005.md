# Tạo authentication

## 1. Resource Server tạo authentication để làm gì?

Trong OAuth 2.0, **Resource Server (RS)** là API nhận access token từ client và bảo vệ tài nguyên. Khi nhận một **opaque access token**, RS không thể dựa vào việc giải mã chuỗi token để biết chắc người gọi là ai, token còn hiệu lực không hoặc có những quyền nào. Thay vào đó, RS thường gọi **token introspection** tại **Authorization Server (AS)** theo RFC 7662 rồi biến kết quả đáng tin cậy thành **authentication** phục vụ xử lý request.

Trong bài này, *authentication* được hiểu theo nghĩa của tầng bảo mật ứng dụng: một **kết quả xác thực có cấu trúc** mô tả chủ thể/caller, các thuộc tính đã được kiểm tra và tập quyền được cấp. Trong Spring Security, kết quả thường được biểu diễn bằng đối tượng `Authentication` và lưu trong `SecurityContext` của request.

Ví dụ: client gọi `GET /api/orders/123` với opaque token. AS cho biết token còn hiệu lực, được cấp cho Orders API với scope `orders.read`. RS tạo authentication từ kết quả đó để các lớp tiếp theo xác định người gọi và quyền truy cập.

Có ba quyết định liên tiếp, **không thể thay thế nhau**:

1. **Token authentication:** token có hợp lệ, đang hoạt động, được cấp bởi nguồn tin cậy và đúng ngữ cảnh RS này không?
2. **Endpoint authorization:** authentication có scope/authority cần thiết cho thao tác (ví dụ `orders.read`) không?
3. **Business authorization:** chủ thể có được xem **đơn hàng 123 cụ thể** hay không?

AS quyết định việc phát hành và trạng thái token; RS chịu trách nhiệm tạo authentication tin cậy và thực thi quyền tại API. `active: true` **không đồng nghĩa** với quyền truy cập mọi dữ liệu.

Bài học nằm trong chương **Resource Server** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, kết nối cơ chế opaque token, JWT, introspection, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

## 2. Authentication khác access token và authorization ở điểm nào?

| Khái niệm | Vai trò | Ví dụ tại Orders API |
| --- | --- | --- |
| **Access token** | Thông tin client trình cho RS để xin quyền truy cập | Chuỗi `ot_n7K...` trong `Authorization: Bearer ...` |
| **Introspection result** | Thông tin AS xác nhận về trạng thái và metadata của token | `active=true`, `scope=orders.read`, `aud=Orders API`, `sub=user-42` |
| **Authentication** | Đại diện đã được RS chấp nhận của caller và quyền có thể dùng trong request | Principal `user-42`, authority `SCOPE_orders.read`, trạng thái authenticated |
| **Authorization** | Quyết định cho phép thao tác cụ thể dựa trên authentication và dữ liệu nghiệp vụ | `user-42` có sở hữu đơn `123` hay không |

Không nhầm việc **RS tạo authentication từ access token** với việc **AS xác thực người dùng lúc đăng nhập**. Access token cũng có thể được cấp bằng `client_credentials` cho một dịch vụ mà **không có người dùng cuối**. Khi đó principal hoặc thuộc tính caller có thể đại diện cho một client/service.

Trong Spring Security, `Authentication` có một số thành phần khái niệm:

- **principal:** chủ thể được xác định, có thể là `OAuth2AuthenticatedPrincipal` với các thuộc tính như `sub`, `client_id`, `scope`, `aud`.
- **authorities:** các quyền mà framework có thể kiểm tra, thường chuyển từ scope được AS trả về sang `SCOPE_orders.read`.
- **credentials:** bằng chứng dùng để xác thực. Bearer token là một credential nhạy cảm; không xuất nó ra log hoặc thông báo lỗi.
- **details:** thông tin ngữ cảnh request nếu framework/cấu hình có cung cấp; không dùng dữ liệu tùy ý ở đây làm chứng cứ quyền.
- **authenticated:** trạng thái phản ánh kết quả đã được chuỗi xác minh đáng tin cậy chấp nhận, **không phải** Boolean mà client tự gửi để được tin.

`Authentication.isAuthenticated() == true` chỉ nói rằng framework đã tạo và chấp nhận một authentication theo cấu hình hiện hành. Nó **không tự chứng minh** đã kiểm tra audience, ownership hay mọi điều kiện nghiệp vụ nếu ứng dụng chưa cấu hình các bước đó.

## 3. Toàn bộ luồng từ Bearer token đến SecurityContext

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as Bearer Token Filter
    participant AM as Authentication Manager / Provider
    participant AS as Authorization Server
    participant SEC as SecurityContext
    participant API as Controller / Business Service
    C->>F: GET /api/orders/123 + Authorization: Bearer opaque
    F->>F: Trích xuất token đúng quy tắc
    F->>AM: Authentication request chứa bearer token
    AM->>AS: Introspection qua HTTPS + xác thực RS
    AS-->>AM: active + metadata đã được phép tiết lộ
    AM->>AM: Kiểm tra active, issuer/audience, thời hạn và chính sách
    AM->>AM: Tạo principal + authorities + Authentication
    AM->>SEC: Lưu Authentication đã xác thực cho request
    SEC-->>API: Principal / authorities
    API->>API: Kiểm tra scope và quyền trên đơn hàng
    API-->>C: 200 / 401 / 403 / lỗi hạ tầng
~~~

Đây là **luồng logic**; tên lớp và thứ tự hook phụ thuộc framework/phiên bản và cách cấu hình. Với Spring Security, một chuỗi phổ biến gồm `BearerTokenAuthenticationFilter`, `AuthenticationManager`, thành phần xử lý opaque token qua `OpaqueTokenIntrospector`, rồi một `Authentication` được đưa vào `SecurityContextHolder`.

Đường đi có hai ranh giới tin cậy:

1. **Client → Resource Server:** token là dữ liệu đầu vào **chưa đáng tin cậy**; không đọc claim từ opaque string.
2. **Resource Server → Authorization Server:** RS gọi một introspection endpoint đã được **cấu hình tin cậy**, xác thực danh tính RS và xử lý phản hồi qua TLS. Không lấy địa chỉ introspection từ nội dung token hoặc tham số request.

Nếu token không hợp lệ, AS không trả kết quả đáng tin cậy hoặc chính sách token không đạt, **không được đặt một authentication thành công vào SecurityContext**.

## 4. Bước đầu: lấy Bearer token khỏi HTTP request

Theo RFC 6750, cách thường dùng để trình access token là HTTP `Authorization` header:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer ot_9Dg3...opaque-example
Accept: application/json
~~~

Chuỗi `ot_9Dg3...opaque-example` là placeholder. Với kiểu opaque, RS **không được**:

- Giải mã chuỗi như JWT, tách theo dấu chấm hoặc xem độ dài/tiền tố là bằng chứng hợp lệ.
- Lấy `user_id`, `roles` hay `audience` do client gửi thêm trong header tùy ý rồi coi là kết quả introspection.
- Nhận nhiều nguồn token đồng thời mà không xử lý xung đột, chẳng hạn Bearer header đi cùng access token trong query/body.
- Cho phép token xuất hiện trong URL khi không thực sự cần thiết: URL dễ lọt vào lịch sử, referrer, proxy logs và analytics.

Nếu cần chấp nhận token bằng cookie hoặc cơ chế riêng, phải thiết kế giao thức và các biện pháp như CSRF/cookie policy phù hợp; không mặc định xử lý cookie cũng giống Bearer header.

Một kiểm tra đầu vào an toàn gồm: có đúng một Bearer credential theo contract không, hình thức header có hợp lệ không, giới hạn kích thước token/request và dùng TLS cho giao tiếp. **Kiểm tra cú pháp chỉ là bước lọc**, không tạo authentication thành công.

Khi token thiếu hoặc không hợp lệ, RS thường trả `401 Unauthorized` kèm `WWW-Authenticate: Bearer` theo ngữ cảnh. Với credential hợp lệ nhưng thiếu scope, thường trả `403 Forbidden` và có thể kèm challenge mô tả `insufficient_scope`.

## 5. Bước xác minh: token introspection

Opaque reference token thường được AS tạo bằng dữ liệu ngẫu nhiên và liên kết tới bản ghi chứa trạng thái, client, subject (nếu có), scope, audience và thời hạn. RS không trực tiếp truy cập bảng dữ liệu nội bộ của AS; nó gửi token đến endpoint introspection đáng tin cậy.

Ví dụ request theo RFC 7662:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Introspection là giao tiếp server-to-server.** Thông tin xác thực trong ví dụ thuộc Resource Server đã đăng ký hoặc caller được AS cho phép, không phải secret của browser/mobile client. Tham số `token_type_hint` là gợi ý tùy chọn, không làm token trở nên hợp lệ.

Ví dụ phản hồi hợp lệ:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders.read orders.history",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Trong RFC 7662:

- `active` là Boolean trung tâm, bắt buộc trong phản hồi introspection thành công.
- `scope` nếu có là chuỗi chứa các scope cách nhau bởi dấu cách; không phải mặc định là mảng JSON.
- `aud` có thể là một chuỗi hoặc mảng chuỗi; thời gian `iat`/`exp`/`nbf` nếu có được biểu diễn bằng Unix timestamp tính bằng giây.
- Các trường ngoài `active` là **tùy chọn theo RFC**. Nếu RS cần `aud`, `iss` hoặc metadata nhất định, điều đó phải là **hợp đồng tích hợp** với AS và RS phải từ chối khi thiếu thông tin bắt buộc.
- `sub` có thể không xuất hiện hoặc không đại diện người dùng cuối trong những token được cấp theo `client_credentials`.

Ví dụ phản hồi token không hoạt động:

~~~json
{"active": false}
~~~

RS **phải đọc giá trị `active`**: HTTP 200 kèm `active:false` vẫn có nghĩa token không được chấp nhận. Timeout, TLS lỗi, HTTP 5xx, lỗi xác thực RS hoặc JSON không hợp lệ là **sự cố xác minh**, không phải kết quả `active:true` hay quyết định cấp quyền.

## 6. Những kiểm tra phải đạt trước khi tạo authentication

Trong hệ thống thực tế, chỉ kiểm tra `active === true` là chưa đủ. RS cần một **acceptance policy** cho token được phép vào API này:

| Kiểm tra | Câu hỏi cần trả lời | Kết quả nếu không đạt |
| --- | --- | --- |
| **Nguồn tin cậy** | Phản hồi đến từ đúng AS/introspection endpoint đã cấu hình, qua kênh bảo vệ và caller được xác thực? | Không chấp nhận |
| **Hiệu lực** | `active` có đúng Boolean `true`? | Không chấp nhận |
| **Thời hạn** | Token có chưa hết hạn/đạt `nbf` khi dữ liệu này được cung cấp; đồng hồ có sai lệch được kiểm soát? | Không chấp nhận |
| **Issuer** | Metadata/nguồn phát hành có khớp AS tin cậy của ngữ cảnh tenant/API không? | Không chấp nhận |
| **Audience** | Token có thực sự được cấp cho API hiện tại không? | Không chấp nhận |
| **Loại token / ràng buộc bên gửi** | Token có được dùng như Bearer ở endpoint này hoặc có bằng chứng sender-constrained hợp lệ nếu bắt buộc? | Không chấp nhận |
| **Principal/caller** | Có dữ liệu tin cậy đủ để tạo principal theo contract không? | Không tạo principal giả |
| **Scope** | Scope đã cấp được ánh xạ đúng vào authorities chưa? | Không cấp authority không tồn tại |

Một số hệ thống dùng issuer cố định theo cấu hình và chỉ cần kiểm tra response đến từ endpoint đó; số khác yêu cầu `iss` trong metadata. **Không có một tập field bắt buộc giống nhau cho mọi AS** ngoài `active` theo RFC 7662. Chính sách phải rõ ràng từ trước và không “đoán” audience hay issuer khi cần xác minh chúng.

Ví dụ Orders API được cấu hình audience `https://api.example.com/orders`. Token có `active:true` nhưng `aud=https://api.example.com/payments` **phải bị từ chối**, dù nó phát hành bởi cùng một AS. Việc `client_id` có tên quen thuộc không thay thế kiểm tra audience.

Nếu AS trả trường `scope` không có `orders.read`, RS vẫn có thể tạo authentication với authorities thực tế được cấp, nhưng **không** được cho phép endpoint đọc đơn hàng. Một hệ thống cũng có thể từ chối token ngay theo chính sách riêng; cần phân biệt **token không được chấp nhận** với **token được chấp nhận nhưng thiếu quyền thao tác**.

### Mã giả cho acceptance policy

~~~text
function authenticate_request(bearer_token, resource_server):
    if missing_or_malformed(bearer_token):
        return authentication_failure("missing_or_invalid_token")

    result = introspect_from_trusted_server_or_fresh_cache(bearer_token)
    if result == network_or_protocol_failure:
        return verification_unavailable()
    if result.active is not true:
        return authentication_failure("invalid_token")

    if known_expired_or_not_yet_active(result):
        return authentication_failure("invalid_token")
    if not trusted_issuer_and_expected_audience(result, resource_server):
        return authentication_failure("invalid_token")
    if not proof_of_possession_requirements_hold(result, request):
        return authentication_failure("invalid_token")
    if not principal_contract_satisfied(result):
        return authentication_failure("invalid_token")

    principal = map_verified_caller(result)
    authorities = parse_granted_scopes(result.scope)
        .map(scope => "SCOPE_" + scope)
    return AuthenticatedPrincipal(principal, authorities, metadata=result)
~~~

Đây là **mã giả minh họa**; `proof_of_possession_requirements_hold` chỉ áp dụng khi token được ràng buộc bên gửi (ví dụ DPoP hoặc mTLS); `trusted_issuer_and_expected_audience` phải hoạt động theo metadata/hợp đồng AS thực tế. Cần tách lỗi do **token bị từ chối** khỏi lỗi **hạ tầng chưa xác minh được** để xử lý retry và giám sát chính xác.

## 7. Tạo principal, authorities và Authentication

Sau khi token được kiểm tra đủ điều kiện, RS chuyển metadata thành mô hình xác thực phù hợp với ứng dụng:

~~~text
Introspection:
  active = true
  sub    = "user-42"
  client_id = "orders-web"
  scope  = "orders.read orders.history"
  aud    = "https://api.example.com/orders"

Authentication được tạo:
  authenticated = true
  principal.name = "user-42"
  principal.attributes = {sub, client_id, scope, aud, ...}
  authorities = ["SCOPE_orders.read", "SCOPE_orders.history"]
  token = credential được bảo vệ, không đưa vào log
~~~

Mô hình trên tương ứng một trường hợp phổ biến trong Spring Security Resource Server. Với opaque token, Spring Security thường sử dụng `OpaqueTokenIntrospector` để lấy `OAuth2AuthenticatedPrincipal` và ánh xạ các scope thành `GrantedAuthority` dạng `SCOPE_<scope>`; sau đó tạo một authentication cho request, thường là `BearerTokenAuthentication`.

**Không tạo authorities từ các trường tự khai báo trong request.** Ví dụ header `X-Role: admin` không được biến thành `ROLE_ADMIN` trừ khi có cơ chế riêng chứng minh header đến từ upstream đã được xác thực và ủy quyền rõ ràng. Với opaque token, nguồn scope đáng tin cậy là AS/introspection hoặc hệ thống chính sách được RS chấp nhận.

### Khi token đại diện cho dịch vụ thay vì người dùng

Với grant `client_credentials`, introspection có thể trả `client_id=nightly-worker` và không có `sub` đại diện người dùng. Không mặc định:

~~~text
principal.userId = introspection.sub      # có thể thiếu
load_user(principal.userId)               # sai ngữ cảnh service principal
~~~

Thay vào đó, hợp đồng RS nên phân biệt hai kiểu caller:

~~~text
if trusted_user_subject_present(result) and grant_context_allows_user:
    principal = UserPrincipal(subject=result.sub, client=result.client_id)
else if trusted_service_client_present(result) and policy_allows_service:
    principal = ServicePrincipal(client=result.client_id)
else:
    reject_token()
~~~

Hợp đồng có thể dùng metadata khác `sub`/`client_id` để nhận diện loại token. Quan trọng là không tự gán một dịch vụ vào người dùng giả và không cho service principal truy cập endpoint chỉ dành cho người dùng. Nếu cùng API hỗ trợ cả hai kiểu caller, phân quyền nghiệp vụ phải hiểu đúng từng kiểu.

### Vì sao authenticated không thay thế phân quyền?

Authentication có scope `orders.read` nhưng chủ thể `user-42` có thể chỉ sở hữu đơn hàng 123. Khi request tới `/api/orders/999`, RS vẫn cần truy vấn/chính sách kiểm tra sở hữu hoặc vai trò đối với đơn 999. Scope chỉ thể hiện nhóm thao tác được cấp, **không chứng minh quyền trên mọi bản ghi**.

## 8. Triển khai với Spring Security Resource Server

Ví dụ Spring Boot/Spring Security minh họa một RS nhận opaque token và gọi introspection. Các API cụ thể có thể thay đổi theo phiên bản framework; cần đối chiếu dependency và tài liệu của phiên bản triển khai thực tế.

### 8.1. Cấu hình introspection

Dependency điển hình là `spring-boot-starter-oauth2-resource-server` và các thành phần bảo mật Web tương ứng. Cấu hình `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
~~~

Các biến môi trường ở ví dụ được cung cấp từ secret manager hoặc cấu hình runtime an toàn; không commit giá trị thật vào source code. **Credential introspection thuộc Resource Server**, không đặt trong frontend hoặc trả cho client.

Nếu AS yêu cầu `private_key_jwt`, mTLS hoặc phương thức riêng để xác thực RS, cần cấu hình HTTP client/introspector tương ứng; không giả định mọi AS đều hỗ trợ HTTP Basic.

### 8.2. Tạo authentication tự động trong filter chain

Ví dụ cấu hình API:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Mã giả định đã import các type Spring Security/Spring Web cần thiết. Khi request mang bearer token, framework thực hiện bước xác thực tương ứng và cung cấp `Authentication` cho các lớp tiếp theo. Với cấu hình thông thường, scope `orders.read` được ánh xạ thành authority `SCOPE_orders.read`.

**Cấu hình trên chỉ minh họa kiểm tra scope.** Hệ thống vẫn cần cấu hình/triển khai **kiểm tra audience và issuer theo hợp đồng** vì không thể mặc định framework sẽ kiểm tra tất cả trường metadata giúp chống token substitution. Các bước xác minh phải diễn ra **trước khi** authentication thành công hoặc tại ranh giới kiểm soát quyền bắt buộc của mọi endpoint liên quan.

### 8.3. Đọc principal trong controller

Ví dụ một endpoint có thể nhận `Authentication` do Spring Security cung cấp:

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable String orderId,
        Authentication authentication) {

    String caller = authentication.getName();
    return orderService.getOrderVisibleTo(caller, orderId);
}
~~~

Đây là ví dụ đơn giản cho token mang **user principal**; service principal đòi hỏi cách xử lý riêng. Hàm `getOrderVisibleTo` **phải** thực sự kiểm tra quyền trên đơn hàng trong tầng nghiệp vụ. Nếu `getOrderVisibleTo` chỉ tải đơn theo ID mà không kiểm tra người dùng, authority `SCOPE_orders.read` không ngăn được truy cập dữ liệu người khác.

Framework cũng có thể cung cấp `@AuthenticationPrincipal` hoặc access đến `OAuth2AuthenticatedPrincipal` để đọc thuộc tính **đã được xác minh**. Tránh truyền nguyên authentication, token hoặc toàn bộ introspection response vào log và response trả cho client.

### 8.4. Tùy biến mapping hoặc validation

Khi AS trả metadata khác mặc định, hoặc API yêu cầu audience rõ ràng, có thể đặt một lớp kiểm tra/ánh xạ quanh `OpaqueTokenIntrospector`:

~~~text
class ValidatingIntrospector implements OpaqueTokenIntrospector:
    delegate = trusted_introspector

    introspect(token):
        principal = delegate.introspect(token)
        require principal contains expected audience
        require principal belongs to trusted issuer / configured AS
        require principal attributes satisfy caller contract
        return principal with authorities mapped only from trusted scope
~~~

Đây là **pseudocode định hướng thiết kế**, không phải Java biên dịch được. Dù tùy biến ở introspector, authentication provider hay authorization layer, yêu cầu là **không có đường đi nào bỏ qua validation**. Nếu AS trả `aud` dạng chuỗi hay mảng, mapping cần xử lý đúng cả những dạng đã thống nhất. Nếu metadata bắt buộc bị thiếu hoặc không đúng kiểu, không tự thay bằng dữ liệu request.

Đối với quyền nghiệp vụ, có thể dùng method security hoặc kiểm tra trực tiếp trong service theo mô hình project. Không nên nhồi mọi quyền chi tiết trên bản ghi vào scope token.

## 9. Authentication được sử dụng trong SecurityContext ra sao?

Với mô hình HTTP stateless, mỗi request cần đi qua cơ chế xác thực đã cấu hình (có thể sử dụng kết quả introspection trong cache). Authentication thành công được đặt vào **SecurityContext** của request để controller/service/authorization rules có thể dùng.

~~~mermaid
flowchart TD
    R[HTTP Request + Bearer token] --> F{Token được xác minh?}
    F -->|Không hợp lệ| E401[401 / invalid_token]
    F -->|Không thể xác minh| E503[Lỗi hạ tầng, fail closed]
    F -->|Hợp lệ| A[Authentication + authorities]
    A --> SC[SecurityContext của request]
    SC --> S{Có scope cần thiết?}
    S -->|Không| E403[403 / insufficient_scope]
    S -->|Có| B{Được phép trên bản ghi?}
    B -->|Không| DENY[403 hoặc 404 theo chính sách]
    B -->|Có| OK[200 / Xử lý nghiệp vụ]
~~~

**Không dùng một biến global tự tạo để lưu “current user” của các request.** Với hệ thống đa luồng hoặc async, dữ liệu authentication phải theo đúng context propagation của framework; nếu một luồng background không mang SecurityContext, không được tự lấy authentication từ request người dùng gần nhất.

Khi request kết thúc, context request phải được dọn theo cơ chế framework. Nếu dùng HTTP session hoặc một custom security context repository, phải thiết kế rõ vòng đời phiên và khả năng cập nhật trạng thái token khi bị thu hồi; không vô tình giữ authentication đã xác minh một lần mãi mãi.

## 10. Phân biệt lỗi authentication, authorization và introspection

| Trường hợp | Ý nghĩa | Phản hồi thường phù hợp |
| --- | --- | --- |
| Không có bearer token ở endpoint yêu cầu đăng nhập | Chưa cung cấp credential | HTTP 401 và `WWW-Authenticate: Bearer` |
| Token giả, hết hạn hoặc `active:false` | Token không được chấp nhận | HTTP 401 với `invalid_token` khi phù hợp |
| Token `active:true` nhưng sai audience/issuer | Token không dành cho RS hiện tại | Thường HTTP 401 / `invalid_token` |
| Token hợp lệ nhưng thiếu `orders.read` | Authentication thành công, **thiếu quyền endpoint** | Thường HTTP 403 / `insufficient_scope` |
| Token đúng scope nhưng chủ thể không có quyền với đơn 123 | Thiếu quyền nghiệp vụ | HTTP 403 hoặc 404 theo chính sách bảo vệ tài nguyên |
| Introspection trả 200 + `active:false` | Kết quả xác minh âm | HTTP 401; không tạo authentication thành công |
| AS trả 5xx, TLS lỗi, response hỏng hoặc timeout | **Chưa xác minh được** token | Không fail open; ứng dụng có thể ánh xạ sang HTTP 503 |
| RS dùng sai credential introspection và AS trả 401 | Lỗi cấu hình/credential của RS | Không giả định token invalid; sửa cấu hình và trả lỗi hạ tầng phù hợp |

Ví dụ challenge khi token không hợp lệ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ khi token đã được chấp nhận nhưng thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.read"
~~~

Các header và error detail phải tuân RFC 6750 và chính sách tiết lộ thông tin; không đưa token thô, nội dung introspection nhạy cảm hoặc nguyên nhân nội bộ về tài khoản vào response. Framework có thể mặc định chuyển một số lỗi AS thành HTTP 401; nếu muốn tách lỗi hạ tầng thành 503, cần **cấu hình exception translation cụ thể** và kiểm thử để bảo đảm không chấp nhận nhầm token.

## 11. Cache introspection: authentication cũ được tin trong bao lâu?

Nếu mỗi request đều gọi introspection, độ trễ và tải AS tăng theo lưu lượng API. RS có thể **cache kết quả `active:true` trong thời gian hữu hạn**, nhưng mỗi kết quả cache là một quyết định về trạng thái token tại một thời điểm nhất định.

Giả sử chính sách nội bộ cho phép cache tối đa 20 giây, với biên an toàn đồng hồ 2 giây:

~~~text
if exp is known:
    ttl_seconds = max(0, min(20, exp - now - 2))
else:
    ttl_seconds = policy_ttl_without_exp  # ngắn, hoặc không cache

cache_key = HMAC_SHA256(local_cache_key, token) + trusted_rs_context
cache_value = validated_introspection_data
~~~

Nếu token còn 9 giây mới hết hạn, TTL tối đa trong ví dụ là **7 giây**. Các giá trị 20/2 giây chỉ để minh họa, **không phải giới hạn được OAuth 2.0 quy định**.

Những điều cần kiểm soát:

- **Thời hạn:** không cache vượt `exp`, không dùng cache đã hết TTL để tạo authentication thành công chỉ vì AS đang lỗi.
- **Phạm vi:** kết quả phải gắn với issuer, audience và ngữ cảnh RS nếu AS giới hạn metadata theo caller. Cache của Orders API không tạo quyền cho Payments API.
- **Kết quả âm:** `active:false` có thể cache rất ngắn khi chính sách cho phép, nhưng không cache timeout/5xx như phản hồi token không hoạt động.
- **Bảo mật:** không dùng token thô làm khóa hiển thị trong log/metrics; hạn chế quyền đọc cache vì metadata có thể chứa `sub`/scope và thông tin riêng tư.
- **Thu hồi:** khi AS thu hồi token, RS có cache `active:true` có thể còn chấp nhận nó đến lúc cache hết hạn; cần đo và giới hạn **độ trễ thu hồi**.
- **Phân quyền động:** cache trạng thái token **không tự cache quyền sở hữu đơn hàng**. Quyền nghiệp vụ có thể thay đổi độc lập và cần cơ chế cập nhật của riêng nó.

Không đồng nhất cache kết quả introspection với việc lưu `Authentication` vĩnh viễn trong session. Khi request sau đến, RS vẫn phải áp dụng **chính sách hiện tại** trên kết quả đã được kiểm tra còn tươi và trên tài nguyên hiện tại.

## 12. Xử lý khi Authorization Server không sẵn sàng

RS có thể gặp timeout, DNS/TLS lỗi, kết nối bị từ chối, AS quá tải hoặc Token Store chưa đồng bộ. Cần thiết kế **fail closed**: không tạo authentication thành công khi không có kết quả xác minh tin cậy.

| Tình huống | Có thể tạo authentication không? | Cách xử lý |
| --- | --- | --- |
| AS trả `active:true` + metadata đạt chính sách | Có | Tạo Authentication, tiếp tục phân quyền |
| Có cache tích cực **chưa hết TTL** và đủ metadata | Có, nếu chính sách cho phép | Vẫn kiểm tra `exp`, audience, scope và quyền nghiệp vụ |
| AS lỗi và **không có cache hợp lệ** | Không | Fail closed, trả lỗi hạ tầng phù hợp |
| AS trả `active:false` | Không | Trả 401 |
| Có cache đã hết hạn và AS vẫn lỗi | Không | Không kéo dài TTL âm thầm |
| AS trả metadata sai dạng/thiếu field bắt buộc | Không | Từ chối hoặc coi là lỗi tích hợp theo phân loại chính sách |

Các biện pháp vận hành: timeout ngắn có kiểm soát, connection pooling, retry **có giới hạn** cho lỗi tạm thời, circuit breaker, HA cho introspection/Token Store và giới hạn số request đồng thời. Đừng retry vô hạn khi AS quá tải. Ở môi trường đa vùng, cần cân nhắc độ trễ đồng bộ: token vừa phát hành ở vùng A có thể chưa thấy ở replica vùng B.

Giám sát tối thiểu: latency p50/p95/p99 của introspection, tỷ lệ thành công/thất bại, tỷ lệ `active:false`, cache hit, HTTP 401/403/503, tỷ lệ token sai audience, số lần không thể tạo authentication và **độ trễ thu hồi quan sát được**. Không đưa access token, client secret hay toàn bộ response chứa dữ liệu cá nhân vào log.

## 13. Khác biệt khi tạo authentication từ JWT access token

Với **JWT access token đã ký và chưa mã hóa**, RS thường có thể xác minh chữ ký bằng khóa đáng tin cậy, rồi kiểm tra `iss`, `aud`, `exp`, scope và các claim cần thiết **mà không cần introspect mỗi request**. Sau bước xác minh, RS cũng tạo principal/authorities và Authentication cho ứng dụng.

| Khía cạnh | Opaque access token | JWT access token |
| --- | --- | --- |
| Cách đọc metadata | RS không tự đọc từ chuỗi; thường qua introspection | Payload có thể đọc được, nhưng chỉ **đáng tin sau khi xác minh chữ ký và claim** |
| Tạo Authentication | Sau khi AS xác nhận trạng thái và policy token đạt | Sau khi xác minh chữ ký, issuer/audience/time và policy token đạt |
| Thu hồi trước hạn | AS thay đổi trạng thái; RS thấy qua introspection/cache | RS xác minh offline cần cơ chế bổ sung để biết thu hồi trước `exp` |
| Phụ thuộc đường mạng tại thời điểm request | Có nếu chưa có cache hợp lệ | Không nhất thiết khi khóa xác minh đã sẵn có |
| Dữ liệu trong token | Chuỗi opaque không có claim cho client tự đọc | JWT JWS có thể lộ các claim chưa mã hóa cho bên giữ token |

JWT **không mặc định hợp lệ chỉ vì decode được Base64url**. Chữ ký bảo vệ tính toàn vẹn, **không mã hóa payload**; việc RS tạo authentication mà bỏ qua kiểm tra chữ ký hoặc audience là lỗ hổng. JWT cũng có thể được introspect nếu hệ thống thiết kế như vậy.

Khi chuyển giữa hai định dạng, API có thể giữ hợp đồng nội bộ tương tự (principal + authorities), nhưng **chuỗi xác minh token** phải đổi đúng. Không cấu hình RS tự chấp nhận cả JWT và opaque theo kiểu “thử cách nào thành công cũng được” nếu thiếu quy tắc phân loại token và chính sách tin cậy rõ ràng.

## 14. Case study: Orders API tạo authentication

Giả sử:

- AS: `https://auth.example.com`, phát hành opaque reference token.
- RS: `https://api.example.com/orders`, yêu cầu audience này.
- Client: `orders-web` xin scope `orders.read` để người dùng `user-42` xem đơn hàng.
- Một đơn hàng `123` thuộc `user-42`; đơn `999` thuộc người khác.

### Luồng thành công

1. Client trình Bearer token với `GET /api/orders/123`.
2. RS trích xuất token, gọi introspection bằng credential RS qua HTTPS.
3. AS trả `active:true`, `sub=user-42`, `scope=orders.read`, `aud=https://api.example.com/orders` và `exp` còn hiệu lực.
4. RS xác minh các điều kiện theo hợp đồng, tạo `Authentication(principal=user-42, authorities=[SCOPE_orders.read])`, đặt vào SecurityContext của request.
5. Endpoint kiểm tra `SCOPE_orders.read`; tầng nghiệp vụ kiểm tra chủ sở hữu đơn `123`. RS trả HTTP 200.

### Các trường hợp cần từ chối

- Dùng cùng token để gọi `GET /api/orders/999`: authentication có thể hợp lệ nhưng **không có quyền trên đơn 999**, trả 403/404 theo chính sách.
- Token `active:true` chỉ có `orders.write`: nếu endpoint cần `orders.read` thì **không đủ scope**, trả 403.
- Token audience là Payments API: **không dành cho Orders API**, không tạo authentication thành công.
- AS vừa thu hồi token: introspection mới trả `active:false`; RS có cache vẫn phải tuân TTL/giới hạn thu hồi.
- AS không phản hồi và không có cache hợp lệ: **không tạo authentication từ suy đoán**; trả lỗi hạ tầng thích hợp.

### Bộ kiểm thử cho implementation

| Input / điều kiện | Authentication | Kết quả API kỳ vọng |
| --- | --- | --- |
| Header Bearer thiếu hoặc sai cú pháp | Không tạo | 401 |
| Introspection HTTP 200 với `active:false` | Không tạo | 401 |
| `active:true` nhưng `aud` sai hoặc thiếu khi policy yêu cầu | Không tạo | 401 hoặc lỗi tích hợp được xử lý an toàn |
| `active:true` nhưng token đã `exp` | Không tạo | 401 |
| Token đúng audience và scope `orders.read`, đúng chủ đơn | Tạo user principal | 200 |
| Token đúng audience nhưng chỉ có `orders.write` | Tạo theo metadata hợp lệ, không thêm scope | 403 với GET cần `orders.read` |
| Token `orders.read` đúng audience nhưng không sở hữu đơn | Tạo user principal | 403/404 theo chính sách |
| Client credentials token không có user `sub` gọi endpoint chỉ cho người dùng | Không tạo user giả; áp dụng policy caller | Từ chối nếu endpoint yêu cầu user |
| AS timeout/5xx, cache trống hoặc hết hạn | Không tạo | Lỗi hạ tầng, ví dụ 503 |
| AS timeout, cache hợp lệ chưa hết TTL | Có thể tạo theo chính sách | Tiếp tục kiểm tra scope và nghiệp vụ |
| Token bị thu hồi, cache hết TTL, introspection trả `active:false` | Không tạo | 401 |
| Header giả `X-Role: admin` cùng token có `orders.read` | Chỉ lấy authority từ nguồn tin cậy | Không có quyền admin ngoài token |

## 15. Checklist trước khi triển khai production

1. **Bearer extraction:** RS có lấy token từ kênh đã định, ngăn token bị ghi URL/log và từ chối input mơ hồ không?
2. **Trusted AS:** Endpoint introspection, TLS và credential RS có được cấu hình từ nguồn tin cậy không?
3. **Token acceptance:** RS có kiểm tra `active`, thời hạn, issuer, audience và sender constraint khi áp dụng trước khi tạo authentication không?
4. **Principal mapping:** Có phân biệt user principal với service principal, không tự bịa `sub`/role từ client input không?
5. **Authorities:** Scope có được ánh xạ đúng từ metadata AS, không cấp quyền vượt phạm vi token không?
6. **Endpoint và nghiệp vụ:** Có kiểm tra cả authority của endpoint lẫn quyền trên tài nguyên cụ thể không?
7. **SecurityContext:** Authentication chỉ tồn tại trong đúng ngữ cảnh request; luồng async/session được quản lý đúng không?
8. **Thu hồi/caching:** Cache TTL có giới hạn, không vượt `exp`, phân tách ngữ cảnh RS và không dùng cache hết hạn khi AS lỗi không?
9. **Khả năng chịu lỗi:** AS/introspection lỗi có fail closed, timeout và giám sát tách bạch với token invalid không?
10. **Kiểm thử:** Có test token `active:false`, wrong audience, wrong scope, revoked, service principal, AS outage và kiểm tra không log credential không?

Khi thực hiện đủ các bước, **Resource Server tạo authentication từ một quyết định xác minh đáng tin cậy**, sau đó áp dụng scope/audience và quyền nghiệp vụ theo request. Với opaque access token, **introspection là nguồn trạng thái**, còn Authentication/SecurityContext là cách tầng ứng dụng biểu diễn và sử dụng kết quả đó an toàn.

## Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, AS, RS và vai trò của access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách gửi Bearer token, `WWW-Authenticate`, `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh token qua AS, `active`, metadata và caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): cơ chế thu hồi token và hiệu lực trạng thái.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): chỉ định Resource Server đích.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): token ràng buộc chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): ràng buộc token với bên gửi tại lớp ứng dụng.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token trong OAuth 2.0.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): pipeline introspection, principal và mapping scope trong Spring Security.
