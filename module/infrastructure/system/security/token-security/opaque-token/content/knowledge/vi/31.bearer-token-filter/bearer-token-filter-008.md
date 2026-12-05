# Filter chain order

## 1. Vì sao thứ tự filter quan trọng với opaque Bearer token?

Trong một **OAuth 2.0 Resource Server (RS)** dùng **opaque access token**, Spring Security phải thực hiện các bước theo quan hệ phụ thuộc rõ ràng:

1. Xác định request đi qua **SecurityFilterChain** nào.
2. Thiết lập ngữ cảnh bảo mật và các biện pháp bảo vệ HTTP cần thiết.
3. Đọc giá trị `Authorization: Bearer <token>` từ request.
4. Xác minh token qua `OpaqueTokenIntrospector` / RFC 7662 với Authorization Server (AS).
5. Chỉ khi token đã được xác minh mới xây dựng `Authentication` và authorities.
6. Phân quyền theo scope, audience, vai trò được cấp đúng, tenant và business ACL.
7. Nếu từ chối, xử lý ngoại lệ ở đúng tầng, không bỏ lọt quyền và không trả sai ngữ nghĩa.

Thứ tự này **không chỉ là chi tiết hiệu năng**. Nếu một filter cấp quyền chạy quá sớm, nó có thể nhìn thấy `SecurityContext` chưa xác thực hoặc dữ liệu token chưa đáng tin. Nếu filter xử lý ngoại lệ đặt sai chỗ, HTTP 401/403 có thể biến thành 500, hoặc lỗi kiểm tra token bị nuốt rồi cho phép request.

Trong Spring Security Servlet, filter đọc Bearer token thường là **`BearerTokenAuthenticationFilter`**. Nó không tự giải mã opaque token; phần xác minh ở phía sau có thể dùng **`OpaqueTokenAuthenticationProvider`** và **`OpaqueTokenIntrospector`**, gửi token đến AS theo **RFC 7662**. Với JWT, vẫn có thể dùng cùng Bearer filter nhưng phía xác minh thường là `JwtAuthenticationProvider` / JWT decoder. Vì vậy **thứ tự filter** và **cách xác minh token** là hai khía cạnh khác nhau.

Đây là bài **Filter chain order** trong chương **Bearer token filter** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Phạm vi học kết nối opaque/JWT, introspection, scope, audience, expiration, revocation, caching và khả năng chịu lỗi trong một kiến trúc Spring Boot Resource Server.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **ba lớp thứ tự**: Servlet container filters, nhiều `SecurityFilterChain` và filters bên trong một chain.
- Mô tả vị trí tương đối của `SecurityContextHolderFilter`, `BearerTokenAuthenticationFilter`, `AnonymousAuthenticationFilter`, `ExceptionTranslationFilter` và `AuthorizationFilter`.
- Phân biệt `http.securityMatcher(...)`, `authorizeHttpRequests().requestMatchers(...)` và `@Order`.
- Chèn custom filters bằng `addFilterBefore` / `addFilterAfter` mà không gây double-registration hoặc bypass authorization.
- Giải thích vì sao **Bearer filter xử lý lỗi của chính nó**, còn ExceptionTranslationFilter chỉ bắt ngoại lệ từ các filter chạy phía sau.
- Tổ chức CORS preflight, CSRF, session/stateless và authentication đúng mức.
- Viết integration tests kiểm tra filter order, đường 200/401/403/503 và cách chọn chain.

## 2. Ba lớp “order” dễ bị nhầm

Spring Boot web application không có duy nhất một danh sách filters cho toàn bộ request. Có ít nhất **ba cơ chế order**:

| Lớp | Ai điều phối? | Cơ chế thứ tự | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| **A. Servlet container** | Embedded Tomcat/Jetty/Undertow hoặc servlet container | `FilterRegistrationBean`, `@Order` của container filter, registration mappings | Spring Security proxy chạy trước hay sau logging/CORS filter ngoài container? |
| **B. Nhiều security chains** | `FilterChainProxy` | `@Order` / `Ordered` trên `SecurityFilterChain` và request matcher | Request `/api/orders/123` đi vào chain dành cho API hay chain login? |
| **C. Filters trong chain đã chọn** | Spring Security `HttpSecurity` | Filter slots và `addFilterBefore/After/At` | Bearer authentication đã xảy ra trước tenant authorization chưa? |

**Quan trọng:** `@Order(1)` trên một bean `SecurityFilterChain` quyết định **ưu tiên chọn chain**, chứ không trực tiếp di chuyển `BearerTokenAuthenticationFilter` lên đầu mọi filter trong servlet container. Tương tự, `addFilterBefore(x, BearerTokenAuthenticationFilter.class)` chỉ chèn x **trong chain được cấu hình**, không chọn chain mới cho request.

### 2.1. Sơ đồ toàn cảnh

~~~mermaid
flowchart TD
    R["HTTP request"] --> CF["Servlet container filter pipeline"]
    CF --> D["DelegatingFilterProxy: springSecurityFilterChain"]
    D --> FP["FilterChainProxy"]
    FP --> MATCH{"SecurityFilterChain nào match đầu tiên?"}
    MATCH -->|"@Order(1), /api/**"| API["API security filters"]
    MATCH -->|"@Order(2), /web/**"| WEB["Web security filters"]
    MATCH -->|"Fallback"| FALL["Fallback security filters"]
    API --> CONTEXT["SecurityContext & HTTP protections"]
    CONTEXT --> BEARER["BearerTokenAuthenticationFilter"]
    BEARER --> INTROSPECT["OpaqueTokenIntrospector / AS"]
    INTROSPECT --> ANON["AnonymousAuthenticationFilter"]
    ANON --> EX["ExceptionTranslationFilter"]
    EX --> AUTHZ["AuthorizationFilter"]
    AUTHZ --> APP["Controller / business ACL"]
~~~

Sơ đồ là **mô hình khái niệm**, không phải cam kết tất cả deployments có đúng từng filter như vậy. Tập filters phụ thuộc phiên bản Spring Security, cấu hình CORS/CSRF/session, những cơ chế authentication đã bật và custom filters. Ví dụ `AnonymousAuthenticationFilter` vẫn có thể chạy khi Bearer authentication thành công nhưng không ghi đè một `Authentication` đã tồn tại.

### 2.2. Filter chain chạy theo thứ tự cả lúc vào và lúc quay ra

Mỗi Servlet `Filter` có thể làm việc **trước** và **sau** `chain.doFilter(request,response)`:

~~~java
public void doFilter(
        ServletRequest request,
        ServletResponse response,
        FilterChain chain) throws IOException, ServletException {
    // Trước các filters/controller downstream.
    long started = System.nanoTime();
    try {
        chain.doFilter(request, response);
    } finally {
        // Sau khi downstream hoàn tất hoặc ném exception.
        recordElapsed(System.nanoTime() - started);
    }
}
~~~

Vì vậy không thể nhìn mỗi đoạn code chạy trong `finally` rồi suy rằng filter đó “đứng sau authorization”. **Vị trí filter trong danh sách** quyết định chuỗi đi vào; phần sau `chain.doFilter` chạy lúc unwind, theo thứ tự ngược.

## 3. Servlet container và `DelegatingFilterProxy`

Spring Security thường được đưa vào servlet filter pipeline thông qua **`DelegatingFilterProxy`** có tên mục tiêu `springSecurityFilterChain`. Proxy này chuyển xử lý tới bean Spring Security **`FilterChainProxy`**.

~~~text
Servlet container
  - outside-security logging/CORS/custom filter (nếu đăng ký)
  - DelegatingFilterProxy("springSecurityFilterChain")
      - FilterChainProxy
          - SecurityFilterChain được chọn
  - downstream servlet/MVC
~~~

### 3.1. Vì sao cần proxy?

Servlet container biết về filter registration; Spring Security biết về beans, dependency injection, `RequestMatcher`, security context và nhiều security chains. `DelegatingFilterProxy` là cầu nối giữa hai hệ thống.

Một trong những nhiệm vụ quan trọng của `FilterChainProxy` là phối hợp với các cơ chế như `HttpFirewall`, làm sạch `SecurityContext` đúng chu kỳ request và gọi **security filters của chain đã chọn**. Không thay proxy bằng một bộ lọc đọc Bearer tự viết trừ khi thật sự xây authentication integration mới và hiểu rõ trách nhiệm đó.

### 3.2. Container filter chạy trước Security có đọc được principal chưa?

Giả sử một logging `Filter` được container gọi **trước** `DelegatingFilterProxy`:

~~~text
LoggingFilter.before()
    SecurityContextHolder.getContext().getAuthentication() -> chưa chắc có

DelegatingFilterProxy
    BearerTokenAuthenticationFilter -> principal được xác minh
    AuthorizationFilter -> kiểm quyền

LoggingFilter.after()
    SecurityContext có thể đã được cleanup khi quay ra
~~~

**Không dựa vào thứ tự log filter ngoài container** để lấy `Authentication` đã xác thực. Nếu cần user/tenant identity cho audit, ưu tiên hook ở Spring Security hoặc business layer sau xác thực, với quyền truy cập/retention đúng chính sách.

### 3.3. Spring Boot auto-register `Filter` bean

Khi một class thực thi `jakarta.servlet.Filter` được khai báo `@Component` hoặc `@Bean`, Spring Boot có thể **đăng ký nó như Servlet container filter**. Nếu bạn cũng thêm **chính instance đó** vào `HttpSecurity.addFilterAfter(...)`, nó có thể chạy **hai lần** ở hai vị trí khác nhau!

Hậu quả:

- Log request hai lần, tăng độ trễ hoặc rò dữ liệu vào logger khác.
- Filter thấy principal ở lần thứ nhất nhưng không ở lần thứ hai.
- Kiểm tra tenant/authorization bị thực thi sai thứ tự.
- `OncePerRequestFilter` có thể bỏ qua lần chạy sau nhờ marker, khiến người viết nhầm rằng filter đã chạy ở vị trí bảo mật mong muốn.

**Lựa chọn tốt:** custom security filter không nên là bean container filter nếu không cần DI. Nếu phải là Spring bean, có thể dùng `FilterRegistrationBean` với `setEnabled(false)` để chỉ chèn nó qua `HttpSecurity`; sẽ có ví dụ cụ thể ở phần sau.

## 4. `FilterChainProxy` chọn chain: “first matching wins”

Với nhiều `SecurityFilterChain`, Spring Security **duyệt theo thứ tự ưu tiên**, chọn **chain đầu tiên có matcher phù hợp**. Các chain không được cộng gộp.

Ví dụ:

~~~text
@Order(1) securityMatcher("/api/admin/**")    -> Admin API chain
@Order(2) securityMatcher("/api/**")          -> Standard Bearer API chain
@Order(3) default matcher                     -> Fallback chain
~~~

| Request | Chain được chọn |
| --- | --- |
| `GET /api/admin/reports` | Admin chain (1) |
| `GET /api/orders/123` | Standard API chain (2) |
| `POST /api/orders/123` | Standard API chain (2) |
| `GET /actuator/health` | Fallback chain (3) nếu không có matcher riêng |
| `GET /web/login` | Fallback chain (3) nếu chỉ có ba chain trên |

### 4.1. Chain cụ thể phải đứng trước chain rộng

**Đúng:**

~~~text
@Order(1) /api/admin/**
@Order(2) /api/**
~~~

**Sai:**

~~~text
@Order(1) /api/**
@Order(2) /api/admin/**
~~~

Ở cấu hình sai, request `/api/admin/users` đã match `/api/**` tại vị trí đầu; **Admin chain không bao giờ được xét** cho request đó.

### 4.2. `securityMatcher` khác `requestMatchers`

Hai DSL có tên gần giống nhưng ý nghĩa khác:

~~~java
http.securityMatcher("/api/**")       // Chain áp dụng cho request nào?
    .authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.GET, "/api/orders/**")
            .hasAuthority("SCOPE_orders.read")
        .anyRequest().denyAll());     // Quyền nào áp dụng trong chain đó?
~~~

- `securityMatcher(...)` **đóng khung phạm vi cả SecurityFilterChain**.
- `authorizeHttpRequests().requestMatchers(...)` chọn **rule authorization** cho request đã vào chain.
- `@Order` trên chain quyết định **thứ tự chain được xét**.

Chỉ khai báo `requestMatchers("/api/**")` trong một chain có matcher mặc định **không tự tạo một chain riêng cho API**. Ngược lại, chỉ đặt `securityMatcher("/api/**")` mà không có fallback chain có thể khiến các route khác **không được Spring Security bảo vệ**, nếu không có chain nào match.

### 4.3. Không có chain khớp là rủi ro rõ ràng

Theo tài liệu chính thức Spring Security, nếu **không một SecurityFilterChain nào match**, request không được Spring Security bảo vệ. Điều này khác với việc **một chain match nhưng authorization trả deny**.

**Nên có một fallback chain fail-closed** cho những route chưa được phân loại, thay vì trông chờ “Spring chắc tự từ chối” khi security matcher bị bỏ sót.

### 4.4. `@Order` không biến authentication thành authorization

Một chain được chọn đúng vẫn có thể cấu hình lỗi:

~~~java
http.securityMatcher("/api/**")
    .authorizeHttpRequests(auth -> auth
        .anyRequest().permitAll());
~~~

Với route `permitAll`, request có thể được phép mà không cần Authentication hợp lệ. Việc Bearer filter có mặt trong chain **không đồng nghĩa endpoint đã yêu cầu token**. Phải có quy tắc `authenticated()`, scope/authority hoặc điều kiện khác phù hợp.

## 5. Thứ tự các security filters trong một chain

Thứ tự cụ thể được Spring Security quyết định dựa trên **filter slots**, cấu hình authentication/authorization và những DSL được bật. Một chain Bearer/opaque điển hình có các lớp tương đối sau:

~~~text
[Bắt đầu SecurityFilterChain]
    SecurityContextHolderFilter       // thiết lập SecurityContext
    HeaderWriterFilter                // response security headers
    CorsFilter                        // nếu bật CORS tại security layer
    CsrfFilter                        // nếu bật CSRF
    LogoutFilter                      // khi có logout config
    ... (những filter được cấu hình khác)
    BearerTokenAuthenticationFilter   // trích token + xác minh opaque/JWT
    RequestCacheAwareFilter
    SecurityContextHolderAwareRequestFilter
    AnonymousAuthenticationFilter     // nếu chưa có principal, đặt anonymous
    ExceptionTranslationFilter        // bắt exceptions từ downstream
    AuthorizationFilter               // enforce authorizeHttpRequests
    [Controller/servlet]
~~~

**Đây không phải danh sách cố định theo mọi phiên bản.** Ví dụ CSP/headers, session, CSRF, CORS, authentication mechanism và custom filters có thể thay đổi filter set; các names/slots cũng đổi theo Spring Security release. Cần dùng **tài liệu và thực tế runtime** để xác minh khi quan hệ thứ tự là yêu cầu bảo mật.

### 5.1. Năm quan hệ quan trọng nhất

| Quan hệ | Tại sao cần? |
| --- | --- |
| **SecurityContext initialization trước Bearer auth** | Có context để gắn kết quả xác thực cho đúng request |
| **CORS preflight được xử lý trước khi yêu cầu Bearer auth** | Browser OPTIONS preflight thường không mang access token |
| **Bearer authentication trước Anonymous fallback** | Principal hợp lệ được gắn trước khi anonymous được xem xét |
| **Bearer authentication trước AuthorizationFilter** | Rule `SCOPE_orders.read` phải thấy verified authorities |
| **ExceptionTranslationFilter bao ngoài các kiểm tra quyền downstream** | `AccessDeniedException` có thể được dịch thành response phù hợp |

### 5.2. Đừng học thuộc danh sách rồi suy ngược mọi ngoại lệ

Ví dụ `ExceptionTranslationFilter` thường xuất hiện **sau** `BearerTokenAuthenticationFilter`. Nó có thể catch `AccessDeniedException` do `AuthorizationFilter` chạy downstream, nhưng **không tự bắt mọi exception mà Bearer filter đã ném từ phía trước**.

Bearer filter có **đường xử lý lỗi xác thực riêng** (authentication failure handler / authentication entry point). Đây là lý do hiểu **call stack và nơi bắt lỗi** quan trọng hơn một sơ đồ filter order duy nhất.

## 6. `BearerTokenAuthenticationFilter` nằm ở đâu trong luồng xác thực opaque?

`BearerTokenAuthenticationFilter` làm nhiệm vụ **xác định bearer credential**, chuyển nó thành một yêu cầu authentication và nhờ Spring AuthenticationManager xử lý. Với cấu hình opaque token, provider gọi `OpaqueTokenIntrospector` để hỏi AS và tạo principal/authorities.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant P as FilterChainProxy
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager
    participant O as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant AZ as AuthorizationFilter / ACL
    C->>P: GET /api/orders/123, Bearer T1
    P->>F: Chọn chain phù hợp
    F->>M: BearerTokenAuthenticationToken(T1)
    M->>O: Authenticate bearer token
    O->>I: introspect(T1)
    I->>AS: POST token=T1, RS credentials
    AS-->>I: active=true, scope, aud, exp,...
    I-->>O: OAuth2AuthenticatedPrincipal
    O-->>F: BearerTokenAuthentication
    F->>AZ: Continue chain + SecurityContext
    AZ-->>C: Quyết định theo scope/ACL
~~~

### 6.1. Bước nhận Bearer token không phải bước xác minh token

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_illustrative_random_value
~~~

Một token **có cú pháp trông hợp lệ** vẫn có thể:

- Không tồn tại tại AS.
- Đã `revoked`.
- Đã quá `exp`.
- Được cấp cho audience Payments thay vì Orders.
- Thiếu scope `orders.read`.
- Bound với một khóa DPoP/chứng chỉ khác.

Do đó sau khi `BearerTokenAuthenticationFilter` đọc header, không được tạo principal đáng tin chỉ từ **prefix token** hoặc chuỗi random.

### 6.2. Opaque và JWT: cùng vị trí Bearer filter, khác verifier

| Cơ chế | Bearer credential extraction | Thành phần xác minh | Revocation/caching |
| --- | --- | --- | --- |
| **Opaque access token** | `BearerTokenAuthenticationFilter` | `OpaqueTokenAuthenticationProvider` → `OpaqueTokenIntrospector`/RFC 7662 | Phụ thuộc AS state, RS positive cache TTL và revoke propagation |
| **JWT access token** | `BearerTokenAuthenticationFilter` | `JwtAuthenticationProvider` → `JwtDecoder` và validators | Thường xác minh offline; revoke trước hạn cần cơ chế bổ sung |

**Đừng kết luận JWT “được kiểm tra sau Bearer filter còn opaque được kiểm tra trước”**. Cả hai dùng authentication provider nằm trong luồng mà Bearer filter kích hoạt; khác nhau là **cách token được xác minh**.

### 6.3. Khi request không mang Bearer token

Nếu không có Bearer credential, Bearer filter **thường cho request tiếp tục qua chain** để các cơ chế khác/authorization rules quyết định:

~~~text
GET /api/orders/123
Authorization header: absent

BearerTokenAuthenticationFilter:
    no Bearer token -> continues

AnonymousAuthenticationFilter (nếu bật):
    marks anonymous context if none exists

AuthorizationFilter:
    GET /api/orders/** needs SCOPE_orders.read -> deny

Exception handling:
    unauthenticated request -> usually 401 Bearer challenge
~~~

Điều này không có nghĩa filter “quên yêu cầu đăng nhập”. **Authentication filter** xác minh credential khi có; **AuthorizationFilter** enforce rule có yêu cầu credential hay không.

### 6.4. Header Bearer malformed

Các tình huống:

~~~text
Authorization: Bearer
Authorization: Bearer token1 token2
Authorization: Bearer <unexpected characters>
Authorization: Bearer tokenA (with another token in query/form)
~~~

Tùy `BearerTokenResolver` và RFC 6750 semantics, request có thể bị từ chối trước khi gọi introspection. **Không nên “sửa” bằng cách tự parse header rồi lấy phần đầu** hoặc bỏ qua credential thứ hai. Nếu có nhiều phương thức truyền Bearer token trong một request, RFC 6750 quy định client **không được dùng nhiều hơn một phương thức**; các cấu hình cho phép form/query cần được đánh giá thận trọng.

### 6.5. `BearerTokenResolver` là điểm mở rộng, không phải cơ chế authorization

Spring dùng một resolver để tìm token, thường dựa trên Authorization header. Có thể cấu hình custom resolver khi có một giao thức đặc thù, nhưng:

- Chỉ lấy token từ vị trí được **tin cậy**.
- Không ưu tiên input chưa xác thực khi có nhiều token cạnh tranh.
- Không đưa token vào URL để dễ debug (query dễ lọt logs).
- Không coi resolver nhận được token nghĩa là token active.
- Không tự động chấp nhận DPoP-bound token như Bearer nếu endpoint bắt buộc proof.

Resolver nên giải quyết **vị trí/cú pháp credential**, còn `OpaqueTokenIntrospector` và token validators giải quyết **tính hợp lệ/quyền của token**.

## 7. `SecurityContextHolderFilter` và nguyên tắc context theo request

Sau authentication thành công, Spring Security đặt `Authentication` vào `SecurityContext` cho phần downstream có thể kiểm tra.

~~~text
Request A (token user-42):
    SecurityContext -> authenticated user-42

Request B (no token):
    SecurityContext must NOT inherit user-42 from Request A
~~~

### 7.1. Vì sao context initialization và cleanup cần đúng vị trí?

Servlet threads có thể được **tái sử dụng** cho nhiều requests. Nếu một custom filter tự đặt `SecurityContextHolder.getContext().setAuthentication(...)` nhưng không dùng đúng cơ chế lifecycle/cleanup, nó có thể tạo lỗi **principal leak** giữa requests.

Thường để Spring Security quản lý authentication, context propagation và cleanup. Khi cần authentication custom, phải dùng `SecurityContextHolderStrategy` / `AuthenticationManager`/provider phù hợp, không tự cài đặt một “global current user” từ request header.

### 7.2. Stateless không có nghĩa không có SecurityContext

Với Bearer API:

~~~java
http.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS));
~~~

Điều này định hướng không dùng HTTP session để duy trì SecurityContext. Tuy vậy **vẫn có SecurityContext trong phạm vi request hiện tại** để `AuthorizationFilter` và controllers đọc principal đã xác minh.

Nói cách khác:

~~~text
stateless  !=  no authentication
stateless  !=  no SecurityContext during request
stateless  !=  token revocation is automatically immediate
~~~

### 7.3. Thread/async context

Các tác vụ `@Async`, background executors và Reactor context có cơ chế propagation riêng. Không dùng tùy tiện một `SecurityContext` của request trên thread khác khi chưa thiết kế propagation/safety. Đặc biệt không lưu raw Bearer token trong ThreadLocal rồi quên clear.

Một custom filter làm logging/audit ở cuối request cần tôn trọng **Servlet async dispatch và error dispatch**; `OncePerRequestFilter` có các hook liên quan và hành vi theo loại dispatch. Không suy rằng “once per request” luôn là một lần cho mọi lifecycle async/error trong mọi cấu hình.

## 8. `AnonymousAuthenticationFilter`: tại sao đứng sau các authentication filters?

`AnonymousAuthenticationFilter` cung cấp một `AnonymousAuthenticationToken` **khi chưa có Authentication** trong context. Nó phục vụ nhất quán giữa những phần authorization, không phải bằng chứng người dùng thực đã đăng nhập.

~~~text
Valid opaque Bearer -> authentication present
AnonymousAuthenticationFilter -> does not replace it

Missing Bearer -> authentication absent
AnonymousAuthenticationFilter -> supplies anonymous auth
AuthorizationFilter -> evaluates policy
~~~

### 8.1. Anonymous principal không phải token validation success

Một đoạn code:

~~~java
Authentication auth = SecurityContextHolder.getContext().getAuthentication();
if (auth != null) {
    allow();
}
~~~

là **sai** nếu bạn dùng nó làm authorization: `auth != null` cũng có thể là anonymous.

Ngay cả `auth.isAuthenticated()` cũng không nên là điều kiện quyền nghiệp vụ tự viết không xét loại authentication, vì một anonymous authentication có thể có trạng thái đã authenticated theo hợp đồng interface. Nên dùng `authorizeHttpRequests().authenticated()`, `hasAuthority(...)` hoặc `AuthenticationTrustResolver`/authorization managers được thiết kế để phân biệt anonymous đúng.

### 8.2. Custom filter đọc principal nên chạy khi nào?

Nếu cần log **auth result sau khi Bearer filter xử lý**, có thể đặt custom filter **sau BearerTokenAuthenticationFilter**. Nhưng:

- Nó có thể chưa thấy `AnonymousAuthenticationFilter` nếu đặt ngay sau Bearer.
- Nó **không chạy** nếu Bearer filter dừng request do token invalid và không gọi downstream.
- Nó có thể chạy trước authorization, nên chưa biết request sẽ được phép hay bị từ chối.
- Nếu nó ném ngoại lệ **trước** `ExceptionTranslationFilter`, không mặc định được ExceptionTranslationFilter xử lý.

Một request audit đầy đủ thường cần **các hook ở authentication success/failure, access-denied handler và business audit**, thay vì kỳ vọng một filter ngay sau Bearer có thể ghi chính xác mọi kết quả.

### 8.3. Vì sao không đặt Anonymous trước Bearer một cách thủ công?

Spring Security đã quản lý slot tương đối. Tự di chuyển filters nền tảng bằng cách tạo các instance thay thế có thể khiến framework nhìn thấy anonymous authentication quá sớm, làm sai strategy của authentication provider/custom filter hoặc đường xử lý lỗi. **Không điều chỉnh core filter order để sửa lỗi 403 khi nguyên nhân thật là scope/ACL**.

## 9. `ExceptionTranslationFilter`: đúng nơi bắt ngoại lệ mới có 401/403 mong muốn

`ExceptionTranslationFilter` làm cầu nối giữa **`AuthenticationException` / `AccessDeniedException` từ phần downstream** và HTTP response. Nó không tự xác minh opaque token, không biết token có `active:true` hay không.

### 9.1. Nó chỉ bắt exception từ `chain.doFilter` của chính nó

Logic khái niệm:

~~~java
try {
    chain.doFilter(request, response);  // Chạy filters/controller phía SAU
} catch (AuthenticationException ex) {
    authenticationEntryPoint.commence(request, response, ex);
} catch (AccessDeniedException ex) {
    if (isAnonymousOrInsufficientAuthentication()) {
        authenticationEntryPoint.commence(request, response, ...);
    } else {
        accessDeniedHandler.handle(request, response, ex);
    }
}
~~~

**Đây là pseudocode minh họa, không phải source code nguyên văn**. Điều kiện anonymous/remember-me/entry point, saved request và một số exception paths thực tế phụ thuộc phiên bản Spring Security.

### 9.2. Bearer filter có xử lý lỗi của chính nó

Quan hệ điển hình:

~~~text
BearerTokenAuthenticationFilter
  - parse/resolve token
  - AuthenticationManager.authenticate(...)
  - nếu AuthenticationException:
      its authentication failure handling -> Bearer entry point
      do not continue downstream

  - nếu thành công:
      continue ->
        ...
        ExceptionTranslationFilter
          try ->
            AuthorizationFilter
            Controller
          catch AccessDeniedException/AuthException from downstream
~~~

Vì vậy câu “`ExceptionTranslationFilter` bắt mọi lỗi token invalid do Bearer filter ném” là **không đúng theo call stack điển hình**. Bearer filter tự thực hiện đường failure. Điều này cũng lý giải vì sao chèn filter ở vị trí sai có thể làm error translation không hoạt động như mong muốn.

### 9.3. Dấu hiệu của filter sai vị trí

Giả sử custom tenant filter đứng **trước** `ExceptionTranslationFilter`:

~~~text
CustomTenantFilter
  -> throws AccessDeniedException
  -> ExceptionTranslationFilter chưa được gọi
  -> không có catch của ExceptionTranslationFilter
  -> request có thể thành lỗi 500 hoặc đi qua error handling khác
~~~

Nếu muốn một custom filter **ném `AccessDeniedException` và được ExceptionTranslationFilter bắt**, nó phải **chạy downstream của ExceptionTranslationFilter** trong chain, ví dụ một slot giữa `ExceptionTranslationFilter` và `AuthorizationFilter` theo cấu hình được kiểm thử. Tuy nhiên, cho tenant/business ACL, **AuthorizationManager/Method Security thường là lựa chọn tốt hơn** việc tự thêm filter.

### 9.4. Đừng “cứu” lỗi bằng cách nuốt exception

Anti-pattern:

~~~java
try {
    performTokenOrTenantValidation();
} catch (RuntimeException ex) {
    log.warn("validation failed; continuing");
}
chain.doFilter(request, response);
~~~

Nếu validation là điều kiện bắt buộc, tiếp tục request có thể **fail open**. Hướng đúng là phân loại lỗi, từ chối an toàn, dùng handler/entry point tương ứng và giữ thông tin vận hành đủ điều tra mà **không log raw token**.

### 9.5. Phân biệt 401 và 403

| Tình huống | Response thường phù hợp | Lớp quyết định |
| --- | --- | --- |
| Không có bearer token ở protected route | HTTP 401 Bearer challenge | Authorization + entry point |
| Bearer token inactive/expired/revoked | HTTP 401 `invalid_token` | Bearer authentication failure |
| Token active, thiếu `orders.write` | HTTP 403 `insufficient_scope` | Authorization/AccessDeniedHandler |
| Token active, sai tenant/ownership | HTTP 403 hoặc 404 theo policy | Business authorization |
| AS introspection unavailable | Fail closed, có thể HTTP 503 theo error contract | Authentication dependency/error handler |
| RS caller credential sai khi introspect | Fail closed, lỗi tích hợp, không tự coi token revoked | Authentication dependency/operations |

Mã HTTP cụ thể khi có AS outage phụ thuộc framework/exception translation tùy biến; **đừng khẳng định Spring mặc định luôn tự trả 503**. Cần test trên version và `AuthenticationEntryPoint`/error handler đang triển khai.

## 10. `AuthorizationFilter` cần nhìn thấy Authentication đã được xác minh

`AuthorizationFilter` là một trong những security filters kiểm soát `authorizeHttpRequests(...)`. Vị trí điển hình **sau authentication và ExceptionTranslationFilter** để có principal và đường xử lý từ chối phù hợp.

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders.read")
    .requestMatchers(HttpMethod.POST, "/api/orders/**")
        .hasAuthority("SCOPE_orders.write")
    .anyRequest().denyAll()
);
~~~

Nếu token hợp lệ nhưng chỉ có `orders.read`:

~~~text
BearerTokenAuthenticationFilter:
    introspection active=true, scope=orders.read
    SecurityContext <- Authentication with SCOPE_orders.read

AuthorizationFilter:
    POST /api/orders/123 requires SCOPE_orders.write
    missing -> throw AccessDeniedException

ExceptionTranslationFilter:
    catches downstream AccessDeniedException
    -> access denied response, often 403
~~~

### 10.1. Authentication khác business authorization

Ngay cả khi rule GET cho qua, user còn cần quyền trên order cụ thể:

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(@PathVariable String orderId,
                         Authentication authentication) {
    return orderService.findVisibleOrder(orderId, authentication);
}
~~~

Service phải kiểm tra ownership, tenant, order visibility và các business constraints. `Scope=orders.read` không phải quyền đọc **mọi order**.

### 10.2. Thứ tự rules bên trong `authorizeHttpRequests`

**Ngoài filter chain order**, thứ tự matchers của authorization rules cũng quan trọng. Một rule rộng có thể bắt request trước rule hẹp nếu đặt sai:

~~~java
// Dễ sai: rule /api/** có thể được áp trước rule admin bên dưới.
.requestMatchers("/api/**").authenticated()
.requestMatchers("/api/admin/**").hasAuthority("SCOPE_admin")
~~~

Nên đặt rule cụ thể trước rule rộng, hoặc tách chain admin có `securityMatcher` ưu tiên cao. Cần kiểm thử GET/POST/DELETE và đường admin, không chỉ một HTTP 200 ở endpoint phổ biến.

### 10.3. `AuthorizationFilter` không phải filter cuối cùng trong mọi ứng dụng

Một custom filter có thể được đặt sau nó; MVC/controller vẫn có interceptors và method security. Nhưng không dựa vào “authorization ở filter chắc đã kiểm hết” để bỏ kiểm tra data/tenant. Một request qua `AuthorizationFilter` có thể bị từ chối ở service layer; cần để exceptions đi qua error pipeline tin cậy và không ghi dữ liệu nhạy cảm trong logs.

## 11. Cấu hình Spring Boot mẫu: một Bearer API với fallback fail-closed

Với Servlet stack, opaque Resource Server thường dùng properties:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Ba properties này cấu hình **RS gọi AS**. `client-id` ở đây không phải `client_id` của OAuth client gốc, và secret không được đưa vào source control hoặc HTTP logs.

Ví dụ Java 17+ và Spring Security Servlet DSL tương thích:

~~~java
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
public class ApiSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain bearerApi(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Chỉ phù hợp khi API không dựa vào cookie/session để auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain defaultDeny(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/actuator/health").permitAll()
            .anyRequest().denyAll());
        return http.build();
    }
}
~~~

**Lưu ý về ví dụ:**

- Với `/api/**`, Spring tạo chain có Bearer authentication theo DSL `oauth2ResourceServer().opaqueToken(...)`. Không cần viết thủ công `BearerTokenAuthenticationFilter`.
- Chỉ GET và POST phù hợp các routes nêu trong ví dụ; PUT/PATCH/DELETE bị `denyAll` cho tới khi có policy rõ.
- Fallback cho phép một health endpoint minh họa và từ chối các route khác. Production cần policy riêng cho Actuator, metrics/readiness và network access.
- CSRF **chỉ được disable** ở chain API thật sự không dựa vào cookie/session tự động gửi để xác thực. Ứng dụng kết hợp login/session cho browser có thể cần CSRF trong chain khác.
- Rules **chưa kiểm tra business ACL** và **chưa cấu hình issuer/audience validator tùy chỉnh**. Cần AS–RS contract hoặc wrapper introspector có xác minh tương ứng.
- `@Order(1)` / `@Order(2)` đặt trên **SecurityFilterChain beans**, không dịch chuyển Bearer filter trong container.

### 11.1. Bản dịch thiết kế thành quy tắc

| Request | Chain | Authentication | Authorization |
| --- | --- | --- | --- |
| GET `/api/orders/123` + `orders.read` | Bearer API | Opaque introspection | Cho phép sau ACL |
| GET `/api/orders/123`, không token | Bearer API | Không có valid Bearer | 401, không có scope |
| POST `/api/orders/123` + `orders.read` | Bearer API | Token active | 403 do thiếu `orders.write` |
| PUT `/api/orders/123` + `orders.write` | Bearer API | Có thể xác minh | `denyAll` vì chưa có rule PUT |
| GET `/actuator/health` | Fallback | Không yêu cầu Bearer | Cho phép endpoint health được chọn |
| GET `/secret/debug` | Fallback | Theo chain fallback | `denyAll` |

Chain fallback có `denyAll` làm rõ “không được cấp quyền ngoài danh sách” hơn việc không có chain nào match.

### 11.2. Có cần `authenticated()` trước `hasAuthority`?

Thông thường không cần đặt:

~~~java
.anyRequest().authenticated()
~~~

trước khi kiểm tra `hasAuthority("SCOPE_orders.read")`. Kiểm tra authority đã đòi principal có authority đó, và anonymous thường không có. Nếu đặt rule `authenticated()` quá rộng trước scope-specific rules, có thể **cho phép token active nhưng thiếu scope**.

**Rule cụ thể trước, rule tổng quát sau** và ưu tiên `denyAll` mặc định cho vùng nhạy cảm.

## 12. Nhiều `SecurityFilterChain`: Admin, Orders và Web UI

Giả sử hệ thống chung một Spring Boot process nhưng có ba khu vực:

- `/api/admin/**`: endpoint quản trị nhạy cảm.
- `/api/**`: REST API dùng opaque Bearer.
- `/web/**`: giao diện đăng nhập cookie/session.

Một cấu hình **đúng thứ tự** có thể có:

~~~java
@Bean
@Order(1)
SecurityFilterChain adminApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/admin/**")
        .sessionManagement(s -> s.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .authorizeHttpRequests(a -> a
            .anyRequest().hasAuthority("SCOPE_admin.manage"))
        .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .sessionManagement(s -> s.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .authorizeHttpRequests(a -> a
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
    return http.build();
}

@Bean
@Order(3)
SecurityFilterChain fallback(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(a -> a.anyRequest().denyAll());
    return http.build();
}
~~~

Các imports giống ví dụ trước và mỗi method thuộc một `@Configuration` class hợp lệ. **Đoạn mẫu chưa cấu hình Web UI login; fallback deny all là có chủ ý**. Nếu có `/web/**`, tạo một chain session/form-login **đứng trước fallback**, bật CSRF/cookie protections phù hợp, và kiểm thử `@Order`.

### 12.1. Admin scope có bắt buộc mọi route admin đều có Bearer?

Trong Admin chain, `anyRequest().hasAuthority("SCOPE_admin.manage")` yêu cầu authority đã được cấp từ token hợp lệ. Nếu không có token, request không có authority và bị từ chối.

Tuy vậy, token có `SCOPE_admin.manage` còn phải đạt issuer/audience/expiration, có thể cần MFA/step-up, tenant/admin policy và audit high-risk. Scope không tự thay tất cả yêu cầu quản trị.

### 12.2. Nếu Admin chain ở sau Orders chain?

~~~text
@Order(1) /api/**
@Order(2) /api/admin/**

GET /api/admin/users -> /api/** matches first
                        -> Admin chain never runs
~~~

Nếu Orders chain có rule `.anyRequest().authenticated()`, admin route thậm chí có thể được gọi bằng token thông thường. Đây là **lỗ hổng do chain selection**, không phải vấn đề opaque token encoding.

### 12.3. Custom matcher quá rộng

Một `securityMatcher("/**")` có ưu tiên cao có thể chặn **mọi** chain phía sau. Cần kiểm thử cả **route table** và **order** khi thêm một chain mới.

Không dựa vào thứ tự khai báo methods trong Java; dùng `@Order` hoặc cơ chế order minh bạch được framework hỗ trợ.

### 12.4. Web UI và REST API không nhất thiết chung security policy

Hai chains có thể dùng chung AS config/helper theo kiến trúc. Nhưng chain session login và chain REST Bearer có **CSRF/session/CORS khác nhau**. Không copy `csrf.disable()` và `STATELESS` từ API sang web UI mà không đánh giá.

## 13. Chèn filter tùy biến: `addFilterBefore`, `addFilterAfter`, `addFilterAt`

Spring Security cung cấp các API đặt custom filter theo slot của filter có sẵn:

| API | Mục đích | Lưu ý |
| --- | --- | --- |
| `addFilterBefore(custom, Anchor.class)` | Chạy custom **trước** anchor | Chọn anchor đúng vị trí/auth event cần thiết |
| `addFilterAfter(custom, Anchor.class)` | Chạy custom **sau** anchor | Không mặc định exception đã được xử lý |
| `addFilterAt(custom, Anchor.class)` | Đặt custom **cùng vị trí** anchor | **Không bảo đảm relative order** với filter khác cùng slot |
| DSL `oauth2ResourceServer(...)` | Cài đặt Bearer authentication chuẩn | Ưu tiên DSL thay vì tạo core filter thủ công |
| Custom `OpaqueTokenIntrospector` | Thêm token-level validation | Tốt hơn filter “tự introspect lại” |
| `AuthorizationManager`/Method Security | Kiểm tra business/tenant quyền | Thường tốt hơn custom authorization filter |

### 13.1. Quy tắc chọn vị trí filter

Trước khi thêm filter, hãy hỏi:

1. Cần đọc **request metadata trước authentication** hay principal đã xác thực?
2. Phải chạy trên **mọi request**, hay chỉ request token hợp lệ?
3. Có **ném AuthenticationException/AccessDeniedException** không?
4. Cần biết **kết quả cuối cùng của authorization** không?
5. Cần chạy trước CORS/CSRF hay sau?
6. Chỉ thuộc chain API hay cả Web UI?

Nếu cần principal đã xác thực, không đặt trước `BearerTokenAuthenticationFilter`. Nếu cần được `ExceptionTranslationFilter` bắt khi ném `AccessDeniedException`, phải chạy **downstream** của ExceptionTranslationFilter. Để audit cả authentication failures, một post-Bearer filter không đủ.

### 13.2. Vì sao `addFilterAt` có rủi ro?

~~~java
http.addFilterAt(myReplacementFilter, BearerTokenAuthenticationFilter.class);
~~~

Đây **không phải** cách an toàn chung để bảo “chạy sau Bearer”. Theo Spring Security, nếu nhiều filters ở cùng slot, **relative order không được bảo đảm**. Có thể tạo duplicate/ambiguous authentication. Dùng `addFilterAt` khi thực sự thay thế/tùy biến core filter có chủ đích; thông thường cấu hình `oauth2ResourceServer` hoặc custom `OpaqueTokenIntrospector` là đủ.

## 14. Custom audit filter sau Bearer: mẫu code và giới hạn

Ví dụ một filter chỉ ghi event rằng Bearer authentication đã hoàn tất, **không tự cho phép hoặc từ chối request**:

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

import java.io.IOException;

public final class SafeBearerAuditFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(SafeBearerAuditFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();

        boolean verifiedBearer = auth instanceof BearerTokenAuthentication;

        try {
            chain.doFilter(request, response);
        } finally {
            Object pattern = request.getAttribute(
                HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
            String route = (pattern instanceof String)
                ? (String) pattern : "unmatched";

            log.info("bearer_verified={} method={} route={} status={}",
                verifiedBearer, request.getMethod(),
                route, response.getStatus());
        }
    }
}
~~~

Chèn vào API chain sau filter xác thực Bearer:

~~~java
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;

// Nằm trong phương thức cấu hình HttpSecurity của API chain:
http
    .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()))
    .addFilterAfter(
        new SafeBearerAuditFilter(),
        BearerTokenAuthenticationFilter.class);
~~~

Class ví dụ **không có `@Component` / `@Bean`**, vì chỉ muốn đưa instance vào SecurityFilterChain đã cấu hình.

### 14.1. Những điều filter này làm được

- Sau Bearer authentication thành công, nhìn thấy `BearerTokenAuthentication` trong context.
- Không log raw token, `getCredentials()` hoặc principal attributes.
- Có thể log route template từ MVC sau khi downstream chạy nếu mapping đã xảy ra.
- Có thể đo thời gian/xây correlation event khi thêm request ID đáng tin.

### 14.2. Những điều filter này không thể hứa

- Token invalid bị Bearer filter xử lý và dừng chain **trước khi audit filter chạy**, nên không thể thu mọi 401 bằng hook này.
- Nó thấy authentication đã xác minh, nhưng chưa chắc biết final authorization outcome tại thời điểm **trước** `chain.doFilter`.
- Trong exception/error dispatch, `response.getStatus()` tại `finally` có thể chưa là HTTP status cuối cùng.
- Một request `permitAll` có thể đi qua mà không có Bearer context; `verifiedBearer=false` không nhất thiết là lỗi.
- Nó không thay thế security audit chính thức hoặc business ACL.

Nếu cần thống kê đầy đủ thành công/thất bại, hãy kết hợp **authentication failure handling**, `AccessDeniedHandler`, event listeners và business audit; đừng chuyển logic cấp quyền vào logging filter chỉ để “bắt được mọi đường”.

### 14.3. Đặt tenant authorization ở đâu?

Nếu một custom filter thật sự cần ném `AccessDeniedException` và muốn Spring `ExceptionTranslationFilter` xử lý, phải đặt nó **sau ExceptionTranslationFilter trong chuỗi thực thi**. Với thứ tự thường gặp:

~~~java
http.addFilterAfter(
    tenantAuthorizationFilter,
    ExceptionTranslationFilter.class);
~~~

Filter này nằm downstream của ExceptionTranslationFilter; nếu ném `AccessDeniedException`, ExceptionTranslationFilter có cơ hội catch từ `chain.doFilter(...)`. **Phải test runtime order** và behavior của security chain/version sử dụng.

Tuy vậy, **ưu tiên `AuthorizationManager`, `@PreAuthorize` và service-level ACL** cho tenant/record rights. Một filter chỉ dựa vào `X-Tenant-ID` do client gửi mà không đối chiếu verified claims/ownership là lỗ hổng BOLA/IDOR.

## 15. Tránh đăng ký custom filter hai lần với Spring Boot

Anti-pattern:

~~~java
@Component // Có thể bị auto-register như Servlet container Filter.
public class TenantFilter extends OncePerRequestFilter {
    // ...
}

// Đồng thời thêm chính bean vào Spring Security chain:
http.addFilterAfter(tenantFilter, BearerTokenAuthenticationFilter.class);
~~~

Khi đó filter có thể chạy ở cả:

~~~text
Servlet container TenantFilter
  -> DelegatingFilterProxy
      -> Spring Security chain TenantFilter
  -> Controller
~~~

**Hai lần thực thi ở hai tầng khác nhau** có thể gây lỗi thứ tự, tăng latency, log trùng hoặc bypass một kiểm tra nếu filter dùng state chưa có. Với `OncePerRequestFilter`, “already filtered” marker đôi khi làm người viết lầm tưởng filter đã chạy đúng slot dù thực tế invocation có thể bị skip.

### 15.1. Cách 1: không đăng ký custom filter thành bean

Nếu không cần dependency injection:

~~~java
http.addFilterAfter(
    new SafeBearerAuditFilter(),
    BearerTokenAuthenticationFilter.class);
~~~

Không gắn `@Component`, không có `@Bean` riêng. Filter chỉ được thêm vào **chain mà bạn chủ động cấu hình**.

### 15.2. Cách 2: filter là Spring bean, nhưng tắt container registration

Nếu muốn DI:

~~~java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;

@Bean
SafeBearerAuditFilter safeBearerAuditFilter() {
    return new SafeBearerAuditFilter();
}

@Bean
FilterRegistrationBean<SafeBearerAuditFilter> disableContainerRegistration(
        SafeBearerAuditFilter filter) {

    FilterRegistrationBean<SafeBearerAuditFilter> registration =
        new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}
~~~

Sau đó chèn bean này vào API chain bằng `addFilterAfter(filter, BearerTokenAuthenticationFilter.class)`. `setEnabled(false)` chỉ ngăn container tự chạy bean, **không ngăn** filter bên trong Spring Security chain đã được thêm qua DSL.

### 15.3. Vì sao `@Order` trên `@Component` không đủ?

`@Order` của một Servlet filter bean thường ảnh hưởng **container-level order**, không xác định vị trí giữa `BearerTokenAuthenticationFilter` và `AuthorizationFilter` trong SecurityFilterChain. Đây là hai hệ thống ordering khác nhau.

Nếu filter là một phần của logic authentication/authorization, hãy định vị bằng Spring Security DSL và kiểm thử; không chỉ đặt `@Order(100)` rồi kỳ vọng nó chạy sau authentication.

### 15.4. Không tùy tiện thay core filter bằng filter “tự check JWT/opaque”

Một bộ lọc tự parse `Authorization`, gọi introspection rồi viết:

~~~java
SecurityContextHolder.getContext().setAuthentication(
    new UsernamePasswordAuthenticationToken(
        userSuppliedUsername, null, List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))
    )
);
~~~

là **nguy hiểm** nếu user identity/authority lấy từ request hoặc JSON chưa được xác minh. Nó cũng có thể bỏ qua lifecycle của Spring Security, token-type checks và exception handling.

**Hướng ưu tiên:** để BearerTokenAuthenticationFilter và provider chuẩn làm authentication, còn nếu cần thêm issuer/audience validation hoặc custom authorities thì dùng `OpaqueTokenIntrospector`/authentication converter theo API của phiên bản đang chạy.

## 16. CORS preflight: xử lý trước yêu cầu Bearer token

Browser gọi cross-origin API có Authorization header thường gửi preflight:

~~~http
OPTIONS /api/orders/123 HTTP/1.1
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

OPTIONS preflight **thường không chứa Bearer token**. Nếu filter bắt buộc authentication của request này trước khi CORS xử lý, browser sẽ không thể gửi actual request dù token hợp lệ.

### 16.1. CORS được tích hợp vào security chain

Ví dụ `CorsConfigurationSource`:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://shop.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
    cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
    cors.setAllowCredentials(false); // API này không dựa vào cookie auth.

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
~~~

Và trong API chain:

~~~java
http.cors(Customizer.withDefaults())
    .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
~~~

**Đây là ví dụ cho API Bearer header**, không phải cấu hình CORS chung cho cookie-based apps. Khi dùng `allowCredentials(true)` phải có origins được phê duyệt phù hợp, xem xét CSRF/cookie protections và không mở origins tùy tiện.

### 16.2. Tại sao không chỉ `permitAll OPTIONS`?

Rule:

~~~java
.requestMatchers(HttpMethod.OPTIONS, "/api/**").permitAll()
~~~

có thể giúp trong một số cấu hình, nhưng **không thay** việc phát CORS headers chính xác và xử lý preflight. Nó cũng cho phép những OPTIONS requests khác theo matcher, có thể đúng hoặc sai với API contract.

Ưu tiên CORS integration mà Spring hỗ trợ rồi test:

- Preflight từ origin được phép → được trả CORS headers.
- Preflight từ origin lạ → không được phép theo CORS policy.
- Actual GET/POST **vẫn cần** Bearer token và scope/ACL.
- Client không phải browser không chịu CORS, nhưng luôn chịu authz policy của RS.

### 16.3. CORS không thay thế audience/issuer check

Origin là thuộc tính browser request, **không phải OAuth issuer hoặc token audience**. Một attacker dùng `curl` không bị chặn bởi CORS policy browser; nếu token dành cho Payments được gửi tới Orders, RS vẫn phải từ chối theo audience dù Origin trông đáng tin.

## 17. CSRF, stateful login và filter order

**CSRF** đáng quan tâm khi trình duyệt có thể **tự động gửi credentials**, như cookie/session. Một REST API chỉ nhận access token ở `Authorization` do JS/client chủ động gắn thường có threat model CSRF khác.

### 17.1. Stateless Bearer không tự động làm mọi route miễn CSRF

~~~java
http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
    .csrf(AbstractHttpConfigurer::disable);
~~~

Đây là lựa chọn **có thể hợp lý cho chain API thuần Bearer header**, nhưng phải dựa trên đánh giá ứng dụng:

- Có endpoint nào cũng cho login cookie/session không?
- Browser có thể gửi credential tự động ở route này không?
- API có nhận refresh token hoặc CSRF-sensitive state changes qua cookie không?
- Có BFF sử dụng HttpOnly session cookie phía browser không?

**Không copy disable CSRF sang form-login Web UI/BFF chain**. Session policy và CSRF là hai quyết định riêng.

### 17.2. Cùng application, hai phương thức authentication

~~~text
Browser user -> /web/** -> session/cookie + CSRF safeguards
API client   -> /api/** -> opaque Bearer + stateless
~~~

Tách security chains với `securityMatcher` giúp đặt CORS/CSRF/session policies theo từng khu vực. Nếu chỉ có một chain toàn cục với `csrf.disable()`, một route web-login mới thêm vào có thể bị giảm bảo vệ mà không ai để ý.

### 17.3. Order không thay thế kiểm tra CSRF/Origin

Đưa Bearer filter ra trước hoặc sau `CsrfFilter` không làm xuất hiện CSRF token hợp lệ. Cần dùng **DSL CSRF và request matcher cụ thể**, không tự di chuyển filters nền tảng để né 403.

### 17.4. Proxy và trusted forwarded headers

Khi API sau reverse proxy, request URI/scheme/host có thể được rewrite. Custom filter dùng `X-Forwarded-Host` hoặc `Forwarded` do client tự khai để quyết định issuer/route/DPoP `htu` có thể dẫn đến bypass hoặc route confusion.

Chỉ tin **forwarded headers từ proxy được xác thực và cấu hình tin cậy**; không tự chấp nhận header spoofed để chọn SecurityFilterChain hoặc AS endpoint.

## 18. Opaque introspection nằm sau Bearer filter nhưng trước authorization

Trong một RS dùng opaque token, việc gọi AS xảy ra **trong authentication flow do Bearer filter kích hoạt**, không phải ở một filter đứng sau `AuthorizationFilter`.

~~~text
BearerTokenAuthenticationFilter
  -> BearerTokenAuthenticationToken
  -> AuthenticationManager
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> AS RFC 7662
  -> OAuth2AuthenticatedPrincipal
  -> BearerTokenAuthentication + authorities
  -> AuthorizationFilter
~~~

### 18.1. Không gọi introspection lần hai trong custom filter “để chắc chắn”

Anti-pattern:

~~~text
Bearer filter -> introspection T1 -> active=true
Custom AuthorizationFilter -> introspection T1 AGAIN
Business Service -> introspection T1 AGAIN
~~~

Hậu quả:

- Tăng network QPS, latency và tải AS.
- Hai kết quả có thể khác nhau vì revoke diễn ra giữa các lần gọi.
- Dễ ghi raw token ở nhiều đường HTTP client/logging.
- Không rõ result nào quyết định quyền và cache policy nào áp dụng.

**Thiết kế ưu tiên:** token-level validation tập trung ở một `OpaqueTokenIntrospector`/provider được cấu hình đúng; downstream dùng **principal/authorities đã được xác minh**, còn quyền nghiệp vụ kiểm tra theo dữ liệu domain. Nếu endpoint nhạy cảm cần fresh introspection, chính sách phải rõ từ đầu và không tạo nhiều điểm xác thực không đồng nhất.

### 18.2. `active:true` có đủ để đến `AuthorizationFilter`?

Một AS có thể trả:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Theo RFC 7662, chỉ `active` bắt buộc trong response thành công; các trường khác có thể tùy chọn. Nhưng **RS phải có hợp đồng kiểm chứng đủ issuer/audience/expiry** hoặc một bảo đảm tương đương đáng tin. Không cho phép `active:true` từ một token Payments cấp quyền vào Orders nếu AS không giới hạn theo RS caller.

### 18.3. Đừng đánh đồng RS introspection caller với OAuth client trong response

~~~text
RS caller: orders-rs-introspection
Token metadata: client_id = shop-web
Token metadata: sub = user-42
Token metadata: aud = Orders
~~~

`orders-rs-introspection` là danh tính giúp RS **được AS chấp nhận hỏi về token**, còn `shop-web` là OAuth client **được cấp token**; user-42 là principal theo issuer. Tạo authority từ sai danh tính có thể dẫn đến cấp quyền hoặc audit sai.

### 18.4. Cách cấu hình không thay đổi vị trí filter

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Thay `client-id`, secret hoặc introspection URL **không làm Bearer filter dịch chuyển** sang phía sau `AuthorizationFilter`. Nó thay đổi **cách RS gọi AS** khi authentication diễn ra.

## 19. Token lifetime, revocation và cache trong filter flow

Opaque token có thể bị thu hồi trước `exp`. AS quản lý token state và RS có thể dùng cache kết quả introspection để giảm round-trip.

### 19.1. Tình huống cache positive sau revoke

~~~text
10:00:00  T1 được RS introspect -> active=true
          RS cache positive trong 15 giây.

10:00:05  AS revoke T1.
10:00:06  AS response mới cho T1 -> active=false.

10:00:10  RS vẫn có cached active=true từ 10:00:00.
          Nếu policy cho cache, request có thể tạm qua.

10:00:15  RS cache entry hết hạn.
          Lần tiếp theo introspect -> active=false -> 401.
~~~

**Filter order đúng không tự bảo đảm revoke được nhìn thấy tức thì.** Vấn đề nằm ở TTL, invalidation events, AS replication, gateway caches và các giới hạn freshness đã được thỏa thuận.

### 19.2. Cache TTL phải bị chặn bởi token expiry

Một thiết kế:

\[
TTL_{\mathrm{effective}}
= \max(0,\min(TTL_{\mathrm{policy}},\;exp-now-\delta))
\]

Trong đó `δ` là safety margin cho clock/latency.

~~~text
max_positive_cache_ttl = 20 s
now đến exp còn = 9 s
safety margin = 2 s
effective_ttl = max(0, min(20, 9 - 2)) = 7 s
~~~

Không lưu `active:true` quá `exp`. Nếu introspection response không có `exp` và AS–RS contract không có bảo đảm tương đương, không nên tự chọn cache vô hạn.

### 19.3. Cache key phải gắn đúng context

AS có thể trả metadata khác nhau theo RS caller và audience. Cache key gợi ý:

~~~text
(
  trusted_issuer_id,
  authenticated_rs_introspection_client_id,
  expected_audience,
  HMAC_SHA256(cache_key_secret, raw_opaque_token)
)
~~~

**Đây là mô hình minh họa.** Không dùng raw token làm Redis key có thể bị log hay metric label. Không reuse cached result của Orders tại Payments; không cache AS 401/503 thành token inactive để tránh làm sai trạng thái.

### 19.4. Cache nằm trong introspector, không phải một filter cấp quyền khác

Một kiến trúc hợp lý:

~~~text
BearerTokenAuthenticationFilter
  -> OpaqueTokenAuthenticationProvider
      -> caching/validating OpaqueTokenIntrospector
          -> AS introspection khi miss
  -> Verified Authentication
  -> AuthorizationFilter
~~~

**Không cần chèn `CacheAuthFilter` đứng sau AuthorizationFilter** để tìm token sống lại từ cache. Cache phải trả **kết quả đã được xác minh** trong hard TTL và contract phù hợp.

### 19.5. Nếu AS không sẵn sàng

Ba trường hợp:

| Trạng thái | Quyết định |
| --- | --- |
| Cache hợp lệ, cùng issuer/audience/caller và còn hard TTL | Có thể dùng **nếu policy đã cho phép** |
| Không cache hoặc entry hết hạn | **Fail closed**, không tạo Authentication |
| Chỉ còn stale entry hết hạn từ vài phút trước | Không “gia hạn để cứu availability” |

Lỗi hạ tầng **khác** token bị revoked. RS có thể trả 503 theo error contract, nhưng phải cấu hình và test exception mapping thực tế của Spring Security/servlet container.

## 20. Những trường hợp filter order gây lỗi bảo mật

### 20.1. Custom JWT/opaque parser chạy trước authentication

~~~text
Request Authorization: Bearer ot_fake

CustomFilter trước Bearer:
    parse prefix "ot_" -> user=admin
    SecurityContext.setAuthentication(admin)

Bearer filter có thể không ghi đè như kỳ vọng / flow có nhiều auth.
Authorization sees admin.
~~~

**Đây là anti-pattern**, không phải luồng Spring Security mặc định. Token text/headers do client kiểm soát **không đáng tin** trước khi được RS/AS xác minh.

### 20.2. Global admin chain bị API chain rộng “nuốt”

~~~text
@Order(1) /api/**
@Order(2) /api/admin/**
~~~

Admin chain không được chọn cho `/api/admin/users`. Nếu chain API có `authenticated()` thay vì `SCOPE_admin.manage`, attacker có token thông thường có thể gọi API nhạy cảm.

### 20.3. Route khác `/api/**` không có chain nào bảo vệ

Một team chỉ cấu hình:

~~~java
http.securityMatcher("/api/**")
    .authorizeHttpRequests(a -> a.anyRequest().authenticated());
~~~

nhưng endpoint `/internal/admin/reindex` được thêm ngoài `/api/**`. Nếu không có fallback chain, Spring Security có thể không bảo vệ đường đó. **Dùng fallback deny/default secure policy và route coverage tests.**

### 20.4. Gắn custom filter global bằng `@Component`

Filter kiểm tra principal được auto-register **trước Spring Security**, thấy `auth=null` và ném lỗi, khiến mọi request 500. Đội phát triển có thể sửa bằng:

~~~java
if (auth == null) {
    chain.doFilter(request, response); // bỏ qua check tenant
}
~~~

Nếu filter chỉ chạy global trước authentication, check tenant bị vô hiệu. Phải sửa **registration/position**, không bỏ điều kiện bảo mật.

### 20.5. Filter sau Bearer nhưng trước ExceptionTranslationFilter ném `AccessDeniedException`

Nếu custom filter ném exception **trước khi ExceptionTranslationFilter được gọi**, Spring exception translation của downstream **không mặc định bắt** nó. Request có thể 500 thay vì 403.

Chọn:

- Custom filter downstream ExceptionTranslationFilter nếu thật sự cần ném access-denied ở filter level.
- Hoặc **AuthorizationManager/Method Security** ở vị trí framework hỗ trợ, thường rõ hơn.
- Và test 401/403 qua HTTP để xác minh, không chỉ unit-test phương thức `doFilterInternal`.

### 20.6. CORS filter đặt sau auth và preflight bị 401

Browser OPTIONS không có Bearer token. Nếu CORS không xử lý trước authentication/authorization theo cấu hình phù hợp, preflight bị từ chối và browser không gửi GET/POST thực.

**Sửa CORS configuration**, không mở mọi API thành `permitAll`.

### 20.7. CSRF tắt toàn cục vì muốn API stateless

Ứng dụng chung có `/web/**` dùng cookie/session. Một cấu hình `csrf.disable()` trong fallback broad chain có thể làm web routes mất bảo vệ. Phải tách chains và kiểm tra cookie/auth model.

### 20.8. Trùng filter ở hai tầng làm audit sai

`OncePerRequestFilter` vừa là `@Component` vừa được thêm qua HttpSecurity. Nó có thể chạy hai lần hoặc skip do marker, dẫn tới audit thiếu/hai lần và nhầm hiểu filter order. Ngăn container auto-register khi filter phải nằm trong security chain.

### 20.9. Token bound DPoP/mTLS được hiểu như Bearer thuần

Nếu OAuth client gửi DPoP token kèm `cnf.jkt` hoặc mTLS-bound token `cnf.x5t#S256`, việc chỉ chạy Bearer authentication rồi đọc `active:true` chưa đủ để chứng minh request **nắm khóa/chứng chỉ đúng**.

Cần tích hợp sender-constrained validation tại đúng request authentication boundary; **không hạ cấp token bound thành Bearer thông thường** chỉ vì có `BearerTokenAuthenticationFilter`. Thứ tự filter phải đảm bảo proof/cert được kiểm tra trước Authorization.

### 20.10. Error handling “cứu request” khi AS timeout

~~~text
AS timeout -> try/catch -> allow anonymous -> /api/admin permits anonymous
~~~

Đây là **fail open**. Một request protected phải bị từ chối khi thiếu bằng chứng xác minh; public routes phải được định nghĩa rõ, không xuất phát từ ngoại lệ của AS.

## 21. Quan sát runtime filter order và selected chain

**Không chỉ đoán order từ source code hoặc một bài blog viết cho phiên bản cũ**. Spring Security có API và logs để quan sát filter chain thực tế khi application khởi động.

### 21.1. Log cấu hình chain có chủ đích

Trong **development/staging** có thể bật logging cho Spring Security ở mức phù hợp:

~~~yaml
logging:
  level:
    org.springframework.security.web.FilterChainProxy: TRACE
    org.springframework.security.web.DefaultSecurityFilterChain: DEBUG
~~~

**Lưu ý:** tên logger và mức log cụ thể phụ thuộc release. TRACE/DEBUG có thể chứa nhiều metadata request/route hoặc thông tin operational nhạy cảm; phải test canary và giới hạn environment/thời gian. **Không bật HTTP wire dumps** với raw Authorization/introspection body.

### 21.2. Inspect `FilterChainProxy` trong integration test

Một cách là truy cập bean `springSecurityFilterChain`/`FilterChainProxy` và gọi `getFilterChains()`, sau đó duyệt `SecurityFilterChain.getFilters()` theo các matchers đã cấu hình. Tập filters thực tế là cơ sở tốt để khẳng định Bearer đứng trước Anonymous/Authorization trong project cụ thể.

~~~java
@Autowired
FilterChainProxy springSecurityFilterChain;

@Test
void apiChainHasBearerBeforeAuthorization() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/orders/123");

    SecurityFilterChain selected =
        springSecurityFilterChain.getFilterChains().stream()
            .filter(chain -> chain.matches(request))
            .findFirst()
            .orElseThrow();

    List<Class<?>> types = selected.getFilters().stream()
        .map(Object::getClass).toList();

    int bearer = findIndexAssignable(
        types, BearerTokenAuthenticationFilter.class);
    int authz = findIndexAssignable(
        types, AuthorizationFilter.class);

    assertTrue(bearer >= 0 && authz >= 0 && bearer < authz);
}
~~~

Ví dụ là **đoạn trích test khái niệm**: cần imports JUnit/Spring Test/filter classes, một helper `findIndexAssignable(...)` với behavior rõ và application context chứa FilterChainProxy thực. `MockHttpServletRequest` phải mang scheme/contextPath/method/servletPath phù hợp với production matchers. Với Java versions không hỗ trợ `Stream.toList()`, dùng collector tương ứng.

### 21.3. Không dump raw request vào debug logs

Một event đủ dùng:

~~~json
{
  "event": "security.chain.selected",
  "chain_id": "orders-api",
  "method": "GET",
  "route_template": "/api/orders/{orderId}",
  "auth_scheme": "Bearer",
  "result": "verified",
  "request_id": "req-7a1"
}
~~~

Không log:

~~~text
Authorization: Bearer <raw-opaque-token>
Authorization: Basic <AS-client-secret>
POST /introspect body=token=<raw-opaque-token>
principal.getAttributes() = full-introspection-metadata
~~~

### 21.4. Quan sát lỗi đúng tầng

| Metric gợi ý | Ý nghĩa |
| --- | --- |
| `bearer_authentication_failure_total` | Token malformed/invalid, nhóm riêng |
| `introspection_upstream_status_total` | AS 401/403/429/5xx |
| `introspection_latency_seconds` | RTT và AS processing |
| `authorization_denied_total{reason}` | Scope/ACL deny |
| `selected_chain_total{chain}` | Xác định route có vào chain kỳ vọng không |
| `security_filter_exception_total{filter_category}` | Lỗi custom filter/handler |
| `revocation_visibility_lag_seconds` | Cache/revoke propagation |

Metrics là **tên minh họa**, không phải mặc định Spring. Không thêm raw token, principal email, `sub`, `jti` hoặc UUID mỗi request vào metrics labels vì rò dữ liệu/cao cardinality.

## 22. Case study: một Spring Boot app có API, Admin và Web UI

### 22.1. Bối cảnh

Một hệ thống thương mại điện tử có:

- Authorization Server `https://auth.example.com`, phát opaque token.
- Orders API tại `/api/orders/**`, token audience `https://api.example.com/orders`.
- Admin API tại `/api/admin/**`, cần scope `orders.admin` hoặc `admin.manage` theo contract.
- Web UI tại `/web/**`, dùng session cookie và CSRF protections.
- Một health check `/actuator/health` dành cho liveness; actuator management endpoints khác được bảo vệ.
- Multi-region gateway và RS instances.

Thiết kế đề xuất:

~~~text
@Order(1)  securityMatcher("/api/admin/**")
           -> Bearer opaque + admin policy, stateless

@Order(2)  securityMatcher("/api/**")
           -> Bearer opaque + Orders scope rules, stateless

@Order(3)  securityMatcher("/web/**")
           -> Web login/session + CSRF

@Order(4)  fallback matcher
           -> allow explicitly selected health; denyAll otherwise
~~~

### A. GET Order có token `orders.read`

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer T1
~~~

Luồng:

1. Không match Admin chain, match API chain.
2. HTTP protections và SecurityContext được chuẩn bị.
3. Bearer filter đọc token T1.
4. Introspection AS trả `active:true`, audience Orders, scope `orders.read`, expiry hợp lệ.
5. Spring tạo `BearerTokenAuthentication` có `SCOPE_orders.read`.
6. `AuthorizationFilter` cho phép route GET.
7. `OrderService` kiểm tra `user-42` được xem order 123.

**Điểm mấu chốt:** Bearer filter **trước** authorization để authority đáng tin tồn tại khi kiểm rule.

### B. POST Order chỉ có `orders.read`

~~~http
POST /api/orders/123 HTTP/1.1
Authorization: Bearer T1
~~~

T1 vẫn active, nhưng API yêu cầu `orders.write`. `AuthorizationFilter` từ chối, thường trả 403; không cần gọi AS revoke token. **Authentication thành công không đồng nghĩa authorization thành công**.

### C. Admin chain bị đặt sau API chain

Developer vô tình thay:

~~~text
@Order(1) /api/**
@Order(2) /api/admin/**
~~~

`GET /api/admin/users` vào API chain trước. Nếu chain API có rule broad `authenticated()`, token thường cũng có thể đến controller Admin. Đây là một **chain order vulnerability** cần regression test.

### D. Browser preflight không có Bearer token

Browser gửi:

~~~http
OPTIONS /api/orders/123 HTTP/1.1
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

Nếu CORS config đúng, preflight được xử lý mà không cần token, rồi actual GET vẫn yêu cầu Bearer và scope. Nếu preflight bị 401 do order, **đừng sửa bằng cách permitAll mọi request**.

### E. Custom filter `@Component` chạy quá sớm

Một filter đọc `SecurityContextHolder` được Spring Boot auto-register ngoài container. Nó chạy trước DelegatingFilterProxy, thấy principal null, rồi bỏ qua tenant check “để giảm lỗi”. Kết quả security policy bị vô hiệu trong một số request.

**Sửa:** tắt container registration khi filter là Spring bean và chèn vào đúng security chain; tốt hơn đặt tenant ACL ở AuthorizationManager/service layer.

### F. Token sai audience nhưng AS trả active

AS trả:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/payments"],
  "scope": "payments.charge"
}
~~~

Nếu Orders chỉ kiểm `active`, đây là lỗi resource binding. Thứ tự Bearer trước Authorization là đúng nhưng **token-level validator vẫn sai**. Cần kiểm audience ở `OpaqueTokenIntrospector`/hợp đồng caller-aware AS, không sửa bằng cách đảo filter order.

### G. Token revoked nhưng cache còn dương

AS revoke T1 tại 10:00:05, RS cache `active:true` từ 10:00:00 đến 10:00:20. Có một cửa sổ tạm chấp nhận theo policy. Điều này là vấn đề **revocation propagation/cache TTL**, không phải filter order.

**Sửa:** giới hạn hard TTL, invalidation khi cần, đo SLO và kiểm tra AS replicas.

### H. AS timeout: custom filter nuốt exception

Developer thêm một custom filter:

~~~java
try {
    introspect(token);
} catch (Exception ignored) {
    chain.doFilter(request, response);
}
~~~

Nếu protected route sử dụng một principal cũ hoặc rule quá rộng, có thể fail open. **Không tự tạo một điểm xác minh thứ hai**; để Spring authentication pipeline xử lý, phân loại AS outage và fail closed.

### I. Bật CORS toàn cục để giải quyết 403

Thấy browser 403, một team cấu hình:

~~~text
Allowed origins = *
Allowed headers = *
Allowed methods = *
~~~

và cho rằng CORS sẽ giải quyết mọi vấn đề. Nhưng nếu lỗi thực chất là thiếu `SCOPE_orders.write` hoặc CSRF trên web chain, thay CORS không cấp quyền đúng. CORS policy quá rộng còn tăng rủi ro cross-origin response exposure.

### J. Web UI đi qua Bearer chain do matcher sai

Nếu `securityMatcher("/**")` của API đứng trước `/web/**`, browser web login bị ép vào stateless Bearer chain; session/CSRF policy của Web chain không chạy. **Tách matcher có chủ đích, rule cụ thể trước broad** và kiểm thử login/CSRF cùng API Bearer.

### K. Bearer DPoP-bound token bị nhận như Bearer thuần

Token có `cnf.jkt` nhưng custom filter proof chưa được tích hợp hoặc chạy sau Authorization. Một request chỉ mang token text có thể được chấp nhận nếu validator không bắt proof.

**Sửa:** sender binding phải là phần bắt buộc của **authentication decision trước authorization**. Không chỉ kiểm `active:true` và scope.

### L. Metrics báo tất cả là invalid token

AS HTTP 401 do Orders introspection client secret hết hạn, nhưng error mapping biến thành 401 `invalid_token` cho mọi request. OAuth client cố refresh liên tục, AS token endpoint thêm tải.

**Sửa:** phân loại caller-auth failure khác inactive token; báo dependency outage và giữ fail-closed policy, không log Basic secret hoặc raw token.

### 22.2. Bảng kết luận case study

| Hiện tượng | Phân lớp gây lỗi | Chỗ sửa phù hợp |
| --- | --- | --- |
| Admin route vào API chain | Chọn SecurityFilterChain | `@Order` và `securityMatcher` |
| Anonymous được cho phép | Authorization rules | `hasAuthority`/`authenticated` đúng |
| Custom filter không thấy principal | Vị trí filter / double-registration | `addFilterAfter` hoặc AuthorizationManager |
| AccessDeniedException biến thành 500 | ExceptionTranslationFilter boundary | Filter placement/handler |
| Browser OPTIONS 401 | CORS/preflight | CORS integration |
| Token wrong audience vẫn qua | Token policy | `OpaqueTokenIntrospector` validator |
| Token revoked còn vào được | Cache/revocation | TTL/invalidation/SLO |
| AS timeout bị cho qua | Authentication error handling | Fail closed |
| Web mất CSRF | Chain selection/CSRF config | Separate session chain |
| Token bound thiếu proof | Sender-constrained authentication | DPoP/mTLS validation trước authorization |

## 23. Integration tests: xác minh chain selection và 401/403

Khi thực hiện STEP 4 chỉ soạn nội dung, **không cần chạy Gradle hay Spring app**. Tuy nhiên thiết kế tốt phải có test contract đủ cụ thể để một nhóm phát triển triển khai trong project thật.

### 23.1. Test ma trận route và security chain

Một bộ API test tối thiểu:

~~~text
Given:
  @Order(1) Admin chain matches /api/admin/**
  @Order(2) Orders chain matches /api/**
  @Order(3) Web chain matches /web/**
  @Order(4) Fallback denies unclassified routes

When:
  GET /api/admin/users
Then:
  selected chain = Admin, requires admin scope

When:
  GET /api/orders/123
Then:
  selected chain = Orders, requires orders.read

When:
  GET /web/profile
Then:
  selected chain = Web, session/CSRF policy applies

When:
  GET /internal/debug
Then:
  fallback denies request
~~~

Không kết luận chain đúng chỉ vì endpoint trả 403; **cả chain sai lẫn chain đúng có thể cùng trả 403**. Cần xác minh selected chain/filter presence hoặc đưa test token có quyền khác nhau để phân biệt policies.

### 23.2. Test với Spring `MockMvc` và introspector giả

Một test có thể dùng `@SpringBootTest` + `@AutoConfigureMockMvc`, fake AS response hoặc Spring test `OpaqueTokenIntrospector` stub trong test scope. Quan trọng là **không gọi AS production** và không hardcode production client secret.

Pseudocode:

~~~text
Mock AS policy:
  T_READ  -> active=true, iss=trusted, aud=Orders, scope=orders.read
  T_WRITE -> active=true, iss=trusted, aud=Orders, scope=orders.write
  T_ADMIN -> active=true, iss=trusted, aud=Admin, scope=admin.manage
  T_PAY   -> active=true, iss=trusted, aud=Payments
  T_BAD   -> active=false

Assert:
  GET  /api/orders/123 with T_READ  -> authz permitted if ACL allows
  POST /api/orders/123 with T_READ  -> 403
  GET  /api/orders/123 with T_BAD   -> 401
  GET  /api/orders/123 without token -> 401
  GET  /api/orders/123 with T_PAY   -> reject wrong audience
  GET  /api/admin/users with T_READ -> deny
  GET  /api/admin/users with T_ADMIN -> allow if ACL allows
  GET  /internal/debug with any token -> deny
~~~

Đây là **test contract**. Kết quả business controller có thể khác HTTP 200 nếu ACL hoặc resource chưa tồn tại; tập trung vào **authorization result trước khi controller thực thi** và side effects.

### 23.3. Test filters bằng `FilterChainProxy`

Một cách kiểm thứ tự tương đối bằng test application context:

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;
import org.springframework.security.web.access.intercept.AuthorizationFilter;

import static org.junit.jupiter.api.Assertions.assertTrue;

class FilterOrderTest {
    @Autowired
    FilterChainProxy springSecurityFilterChain;

    @Test
    void bearerPrecedesAuthorizationOnApiChain() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/123");

        SecurityFilterChain selected =
            springSecurityFilterChain.getFilterChains().stream()
                .filter(chain -> chain.matches(request))
                .findFirst().orElseThrow();

        List<Class<?>> types = selected.getFilters().stream()
            .map(Object::getClass).toList();

        int bearer = indexOf(types, BearerTokenAuthenticationFilter.class);
        int authz = indexOf(types, AuthorizationFilter.class);
        assertTrue(bearer >= 0 && authz > bearer);
    }

    private static int indexOf(List<Class<?>> types, Class<?> target) {
        for (int i = 0; i < types.size(); i++) {
            if (target.isAssignableFrom(types.get(i))) {
                return i;
            }
        }
        return -1;
    }
}
~~~

Đây là **class minh họa**: cần chạy trong test context có `FilterChainProxy` (ví dụ Spring Boot test integration), import JUnit/Spring Boot test dependencies và đảm bảo matcher đã thấy request servletPath/contextPath/method đúng thực tế. Test này **chỉ kiểm tra thứ tự**, không chứng minh token validation đúng.

### 23.4. Test custom filter không chạy hai lần

~~~text
Given a custom filter registered via HttpSecurity
And a FilterRegistrationBean disabled for its bean

When GET /api/orders/123 with valid Bearer token
Then:
  custom filter invocation count in chosen chain = 1
  it sees verified Bearer Authentication if expected
  it does not run as a separate servlet container filter
~~~

Nếu test chỉ kiểm tra counter bằng `OncePerRequestFilter`, marker có thể che một invocation. Nên kiểm **filter registration list** và trace call-stack hoặc Spring context registration thay vì chỉ dựa vào counter.

### 23.5. Test ngoại lệ từ custom filter đúng vùng

~~~text
Case A:
  Filter before ExceptionTranslationFilter
  throws AccessDeniedException
  -> must not blindly assert Spring ETF handles it

Case B:
  Filter downstream of ExceptionTranslationFilter
  throws AccessDeniedException
  -> expected access-denied/entry-point handling by Spring
~~~

Cần test **HTTP response cuối cùng**, không chỉ exception thrown; có thể có error handler/servlet container khác tạo status khác.

### 23.6. Test CORS và CSRF theo chain

~~~text
Preflight OPTIONS /api/orders/123, allowed origin:
  expected CORS headers and successful preflight
  no Bearer token needed for preflight

Actual GET /api/orders/123, no token:
  401, not allowed solely because CORS passed

POST /web/payment-confirm with session cookie, missing CSRF:
  denied according to Web chain CSRF policy

POST /api/orders/123 with valid Bearer and scope:
  follows Bearer API policy and business authorization
~~~

Đây là những tests độc lập theo endpoint. Nếu test web chain chưa được triển khai thì chưa thể khẳng định production đã an toàn; cần bổ sung cấu hình session/CSRF và test thật.

## 24. Ma trận kiểm thử âm tính của Filter chain order

| Test | Request/cấu hình | Kết quả kỳ vọng |
| --- | --- | --- |
| Chọn chain cụ thể | `GET /api/admin/users` | Admin chain được chọn trước API broad |
| Chọn chain Orders | `GET /api/orders/123` | API Bearer chain được chọn |
| Chọn Web chain | `GET /web/profile` | Session/CSRF chain được chọn khi có cấu hình |
| Không match chain nào | Request lạ khi thiếu fallback | Test phát hiện bypass rủi ro; production không bỏ sót |
| Fallback deny | `GET /internal/debug` | Bị từ chối |
| `securityMatcher` rộng ưu tiên cao | `/**` trước `/api/admin/**` | Test phát hiện Admin chain bị shadow |
| Rule rộng trước rule hẹp | `/api/** authenticated()` trước Admin scope | Test phát hiện admin quyền bị bỏ qua |
| Missing Authorization | `GET /api/orders/123` | 401, không truy cập |
| Bearer hợp lệ | T1 active, aud/scope/ACL đúng | Xác thực và cho phép |
| Header Bearer malformed | Header không đúng Bearer syntax | Từ chối an toàn |
| Multiple Bearer transports | Header và query/form token đồng thời | Không chọn tùy tiện token để cho qua |
| Bearer ở query | `?access_token=T1` | Không chấp nhận theo header-only policy |
| Bearer ở URL path | `/api/token/T1` | Không coi path là auth mặc định |
| Opaque unknown | AS `active:false` | 401, không tạo principal |
| Opaque revoked | AS `active:false` sau revoke | 401 theo propagation policy |
| Opaque expired | `now>=exp` | 401 dù cache entry còn |
| AS HTTP 200 nhưng inactive | `{"active":false}` | Không coi transport 200 là token valid |
| AS HTTP 401 do RS secret | Introspection caller credentials sai | Fail closed, phân loại integration failure |
| AS 403 | RS caller không đủ quyền introspect | Fail closed, không leak metadata |
| AS 429 | Rate limit | Bounded retry/backoff, không cấp quyền |
| AS 5xx | Outage | Không fail open |
| AS timeout | Không có valid cache | Không tạo Authentication |
| AS TLS certificate invalid | Sai hostname/chain | Không tắt TLS verification |
| Wrong issuer | Token AS khác | Từ chối theo token policy |
| Wrong audience | Payments token gọi Orders | Từ chối |
| Missing required `aud` | Contract bắt buộc | Không default allow |
| Insufficient scope | T1 chỉ `orders.read`, POST cần write | 403 |
| Similar scope | `orders.readonly` | Không match `SCOPE_orders.read` |
| Admin scope thiếu | T1 user thường tới Admin | Deny |
| ACL deny | User khác owner order | Deny tại service/business layer |
| Anonymous auth không null | No bearer, AnonymousAuthenticationToken có thể tồn tại | Không coi `auth!=null` là đủ |
| Verified Bearer principal | Sau authentication thành công | AuthorizationFilter thấy authorities |
| Early custom filter đọc principal | Filter trước Bearer | Không được dùng principal null làm bypass |
| Custom filter ném trước ETF | `AccessDeniedException` | Test thấy handler thực tế; không dựa vào ETF giả định |
| Custom filter ném sau ETF | `AccessDeniedException` downstream | ETF có thể chuyển sang denied response |
| Duplicate filter bean | `@Component` + addFilterAfter | Test phát hiện duplicate/container registration |
| OncePerRequestFilter marker | Hai registration khác tầng | Test không bị marker che sai vị trí |
| Custom filter không chạy khi Bearer fail | Invalid token | Authentication failure vẫn được audit bởi hook thích hợp |
| CSRF tại Web chain | Cookie POST thiếu CSRF | Deny theo Web policy |
| CSRF tại API Bearer | API chỉ header auth với CSRF policy cho API | Không chặn nhầm hợp lệ; không mở web chain |
| Allowed-origin preflight | OPTIONS không Bearer | CORS xử lý phù hợp |
| Disallowed-origin preflight | Origin không được cấp | CORS từ chối |
| Actual GET sau preflight | Không có Bearer token | 401, CORS không thay authz |
| OPTIONS lạ | OPTIONS endpoint không tồn tại | Không gây bypass authz |
| Proxy forwarded spoof | Caller tự set Forwarded/X-Forwarded-* | Không thay issuer/route trusted context |
| Cache cross-RS | Orders cache active cho Payments | Không reuse kết quả |
| Cache quá exp | Cached active sau hết hạn token | Từ chối |
| Cache AS 500 như inactive | Introspection outage | Không ghi negative cache kéo dài |
| Revocation event và stale response race | Response active đến sau invalidate | Không chèn lại stale positive state |
| DPoP-bound token thiếu proof | `cnf.jkt` nhưng Bearer thuần | Từ chối nếu sender constraint bắt buộc |
| mTLS-bound token sai cert | `cnf.x5t#S256` không khớp peer cert | Từ chối |
| Retry storm | AS 401 do secret sai | Không retry vô hạn |
| Stateless request context | Request A auth, request B no token | Không rò `Authentication` giữa requests |
| Async/error dispatch | Custom filter chạy async/error | Không log hai lần sai hoặc mất authz |
| Raw token trong logs | Debug/filter exception paths | Không có Bearer/Basic token |
| JWT vs opaque filter | Cùng Bearer extraction, khác provider | Chọn provider/token policy đúng |
| Unexpected HTTP method | PUT/PATCH/DELETE không khai báo | `denyAll` |
| Actuator sensitive endpoint | `/actuator/env` | Không public theo health rule |
| Filter order sau upgrade | Spring Security release thay đổi | Runtime test xác nhận anchors và relationships |

### 24.1. Negative test ưu tiên cao nhất

**Test 1: Admin chain không bị API chain rộng nuốt**

~~~text
Given:
  @Order(1) /api/admin/** requires SCOPE_admin.manage
  @Order(2) /api/** requires only SCOPE_orders.read for GET

When:
  GET /api/admin/users
  Authorization: Bearer token with only orders.read

Then:
  selected chain = Admin
  no controller execution
  access denied
~~~

**Test 2: Custom authz filter phải có exception translation đúng**

~~~text
Given:
  valid Bearer token + caller lacks tenant permission

When:
  custom authorization logic rejects

Then:
  correct AccessDeniedHandler/entry point handles rejection
  no HTTP 500 due to filter accidentally preceding ETF
  no authorization bypass
~~~

**Test 3: Bearer token invalid bị từ chối trước controller**

~~~text
Given:
  Authorization: Bearer fake-token
  AS response: HTTP 200 {"active": false}

When:
  GET /api/orders/123

Then:
  no trusted Authentication created
  controller/service never performs protected action
  HTTP 401 with suitable Bearer challenge
~~~

**Test 4: CORS preflight không mở actual API**

~~~text
Given:
  allowed Origin and a configured CORS policy

When:
  OPTIONS preflight without token
Then:
  preflight handled by CORS

When:
  actual GET without token
Then:
  protected GET still returns 401
~~~

**Test 5: Cache expired trong AS outage**

~~~text
Given:
  cached T1 active=true but hard_ttl has expired
  AS introspection times out

When:
  API request presents T1

Then:
  fail closed, no Authentication
  no extension of cached active=true to mask AS outage
~~~

### 24.2. Tiêu chí PASS phải gồm side effects

Đối với yêu cầu POST/PATCH/DELETE hoặc Admin APIs, không chỉ assert HTTP 403. Kiểm tra thêm:

- Không có DB mutation không được phép.
- Không phát event/queue message nghiệp vụ.
- Không gọi downstream payments/refunds.
- Không leak dữ liệu trong error body.
- Không ghi raw token trong log/APM.
- Audit reason code phản ánh đúng authentication/authorization layer.

Một response HTTP 403 nhưng business side effect đã xảy ra trước khi authorization chạy **vẫn là lỗi bảo mật**.

## 25. Checklist production: Filter chain order cho opaque Bearer API

### 25.1. Chain selection

1. **Ba lớp order:** Đội phát triển phân biệt container filter order, `SecurityFilterChain` order và internal filter slots?
2. **First match:** Có hiểu `FilterChainProxy` chọn chain đầu tiên match, không cộng dồn chains?
3. **Specific before broad:** `/api/admin/**` ưu tiên trước `/api/**`?
4. **Fallback:** Có chain cuối fail-closed để tránh endpoint không được Spring Security bảo vệ?
5. **`securityMatcher`:** Chain scope được cấu hình đúng cho API/Web/Admin?
6. **`requestMatchers`:** Authorization rules chỉ hoạt động trong chain được chọn và đúng thứ tự cụ thể→tổng quát?
7. **Method coverage:** GET/POST/PUT/PATCH/DELETE không vô tình chia sẻ quyền rộng?
8. **Route coverage:** Actuator, WebSocket handshake, internal paths và framework-generated routes đã được phân loại?

### 25.2. Bearer authentication order

9. **Context:** `SecurityContextHolderFilter`/lifecycle được framework quản lý; không dùng global principal tùy tiện?
10. **Extraction:** `BearerTokenAuthenticationFilter` nhận Bearer ở vị trí được policy cho phép?
11. **Opaque validation:** `OpaqueTokenIntrospector` xác minh đúng AS/RFC 7662 và response `active`?
12. **Issuer/audience:** RS không coi `active:true` đủ cho mọi audience/issuer?
13. **Expiry/revocation:** Token hết hạn/revoked bị từ chối; cache có bounded hard TTL?
14. **Scope:** `SCOPE_*` được ánh xạ đúng và kiểm tra trước controller?
15. **Anonymous:** Không coi `Authentication != null` là principal đã đăng nhập thật?
16. **Sender constraint:** DPoP/mTLS-bound token được xác minh proof/cert trước authorization nếu bắt buộc?
17. **ACL:** Business record/tenant policy được kiểm tra độc lập với scope?

### 25.3. Exceptions và custom filters

18. **Bearer failure:** Không giả định `ExceptionTranslationFilter` bắt toàn bộ lỗi Bearer phát sinh trước nó?
19. **Exception placement:** Custom filter ném `AccessDeniedException` phải ở vị trí có handler phù hợp?
20. **No fail open:** Không catch mọi exception rồi tiếp tục `chain.doFilter` khi verification bắt buộc thất bại?
21. **`addFilterBefore/After`:** Chọn anchor theo sự kiện/auth state thực sự cần?
22. **`addFilterAt`:** Không đặt nhiều filters cùng slot mà kỳ vọng relative order?
23. **Double registration:** Custom filter không vừa chạy container vừa chạy Spring chain ngoài ý muốn?
24. **OncePerRequest:** Đã test async/error dispatch và marker behavior?
25. **Source of identity:** Không dùng headers untrusted tạo `Authentication`/tenant quyền cao?
26. **Production error mapping:** 401 invalid token, 403 insufficient scope, AS unavailable có contract và tests?

### 25.4. Browser và infrastructure

27. **CORS:** Preflight đi qua cấu hình CORS trước auth mà vẫn không mở actual API?
28. **CSRF:** Bearer-only API và cookie/session Web UI có CSRF policy phù hợp, không disable toàn app?
29. **Session:** API stateless không persist `SecurityContext` sai sang request khác?
30. **Proxy headers:** Trusted forwarders được xác thực; không cho client tự quyết route/issuer?
31. **TLS:** AS introspection qua TLS xác minh hostname, không dùng redirect tới host lạ?
32. **Secrets:** RS introspection Basic secret không ghi source/HTTP logs/trace?

### 25.5. Availability và observability

33. **Latency:** Có đo p95/p99 từ Bearer validation qua AS introspection/ACL?
34. **Timeout:** Introspection có deadline, connection pool, bounded retries và circuit breaker phù hợp?
35. **Failure classification:** Phân biệt token inactive với AS caller-auth 401 hoặc AS 5xx?
36. **Cache SLO:** Cache key theo issuer/caller/audience và TTL không vượt `exp`?
37. **Revocation:** Đã đo token revoked trở thành inactive tại mọi RS/regions đúng SLO?
38. **Logs:** Không ghi raw Bearer, Basic secret, form token, JWT claims hoặc principal attributes không cần?
39. **Chain diagnostics:** Có test/danh sách filter order thực tế thay vì giả định từ phiên bản cũ?
40. **Upgrade regression:** Có CI tests khi nâng cấp Spring Security, reverse proxy hoặc OTel?
41. **Security audit:** Có reason codes cho authentication, authorization và AS dependency riêng?
42. **Ownership:** Có người phụ trách API chain rules, custom filters, AS credentials và test matrix?

## 26. Kết luận

**Filter chain order** trong Spring Security không đơn giản là “chèn Bearer filter ở dòng nào”. Đó là việc bảo đảm **đúng chain được chọn**, **đúng thành phần xác thực chạy trước khi cấp quyền**, và **đúng error boundary xử lý các trường hợp bị từ chối**.

Năm nguyên tắc cần ghi nhớ:

1. **Ba hệ thứ tự khác nhau:** Servlet container filters, thứ tự các `SecurityFilterChain` và thứ tự các filters trong chain. `@Order` trên chain không thay vị trí Bearer filter.
2. **First matching chain wins:** `FilterChainProxy` chọn chain phù hợp đầu tiên. `securityMatcher` xác định chain áp dụng, `requestMatchers` xác định quyền trong chain. Cần cụ thể trước rộng, có fallback deny.
3. **Authenticate before authorize:** `BearerTokenAuthenticationFilter` nhận token, provider/introspector xác minh opaque token, sau đó `AuthorizationFilter` kiểm tra verified scopes/ACL. `AnonymousAuthenticationFilter` không tạo danh tính user thật.
4. **Exception boundaries matter:** `ExceptionTranslationFilter` bắt ngoại lệ downstream; Bearer filter có failure handling riêng. Custom filter ở vị trí sai có thể gây 500 hoặc bypass thay vì 401/403.
5. **Đừng đánh đổi an toàn lấy tiện lợi:** CORS, CSRF, stateless, custom filters, caching/revocation và AS outage cần policy riêng. Không dùng raw token logs, fail-open hoặc cho phép token sai audience chỉ vì `active:true`.

Chuỗi xử lý an toàn có thể hình dung:

~~~text
HTTP request
  -> Servlet container
  -> DelegatingFilterProxy / FilterChainProxy
  -> FIRST matching SecurityFilterChain
  -> SecurityContext & HTTP protections
  -> BearerTokenAuthenticationFilter
  -> OpaqueTokenIntrospector -> trusted AS RFC 7662
  -> verified principal + SCOPE_* authorities
  -> ExceptionTranslationFilter / AuthorizationFilter
  -> business ACL and domain operations
  -> response, sanitized audit and context cleanup
~~~

**Thứ tự đúng là điều kiện cần nhưng chưa đủ**: introspection phải xác minh đúng issuer/audience/expiry/revocation, sender constraints khi có, đồng thời business authorization không được bị bỏ qua. Kiến trúc an toàn được chứng minh bằng **integration tests qua chain thực tế, negative tests và khả năng quan sát được lỗi đúng tầng**.

## Tiêu chuẩn và tài liệu tham khảo

- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `DelegatingFilterProxy`, `FilterChainProxy`, thứ tự filters, filter bean double-registration, `ExceptionTranslationFilter`.
- [Spring Security — Java Configuration / Multiple HttpSecurity](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `@Order`, `securityMatcher` so với `requestMatchers`, multiple chains và fallback.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `BearerTokenAuthenticationFilter`, `OpaqueTokenIntrospector`, scope authorities.
- [Spring Security — OAuth 2.0 Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): token resolution, Bearer failure handling và propagation.
- [Spring Security — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS processing trước security authentication.
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF protections khi browser dùng session/cookies.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): integration/unit testing security chains.
- [Spring Security — OAuth 2.0 Migrations](https://docs.spring.io/spring-security/reference/migration/servlet/oauth2.html): lưu ý APIs của Bearer filter/converter thay đổi theo phiên bản.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS introspection, `active` và metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): token transport, Bearer challenge, lỗi 401/403.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, tokens và AS/RS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation semantics.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): token audience/resource binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof và replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các biện pháp an toàn OAuth 2.0 hiện đại.
