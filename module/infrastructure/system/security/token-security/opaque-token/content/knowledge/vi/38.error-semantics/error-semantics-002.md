# HTTP 403 Forbidden khi xác minh OAuth 2.0 opaque access token

> **Chương:** Error semantics  
> **Bài học:** 403 Forbidden  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Nắm vững ý nghĩa **HTTP 403 Forbidden** tại Resource Server (RS), đặc biệt lỗi **insufficient_scope** của OAuth 2.0 Bearer token theo RFC 6750; phân biệt 403 với 400, 401, 404, 429 và lỗi hạ tầng khi Authorization Server (AS) introspection không khả dụng. Biết kiểm scope, audience, tenant, role và object ownership của opaque access token, xử lý WWW-Authenticate, triển khai Spring Security và kiểm thử để tránh cả **cấp quyền sai** lẫn **phản hồi lỗi sai ngữ nghĩa**.

## 1. Tại sao cần hiểu 403 trong hệ thống opaque token?

Một Resource API nhận opaque access token:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

RS thường không thể tự giải mã opaque access token để lấy claims như xử lý một JWT tự xác minh. RS gọi **Token Introspection Endpoint** theo RFC 7662. AS có thể trả:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Token đang active và có scope **orders:read**, nhưng nếu Client yêu cầu hành động **orders:cancel**, quyền cần thiết không được cấp. **Token hợp lệ không có nghĩa mọi thao tác đều hợp lệ**.

~~~text
Token: active=true, aud=orders-api, scope=orders:read
Request: POST /orders/123/cancel
Required scope: orders:cancel

Result:
  Token validation succeeds.
  Authorization fails.
  HTTP 403 Forbidden is appropriate for insufficient_scope.
~~~

Điểm quan trọng: 403 không bắt buộc chứng minh trước đó đã xác thực một token. HTTP 403 còn có thể đến từ WAF, IP allowlist hoặc CSRF. Phải biết **lớp nào** đã từ chối request.

### 1.1. Mục tiêu an toàn

- Không coi active=true là quyền trên mọi endpoint.
- Không dùng 403 để che token invalid hoặc AS outage.
- Không gọi thiếu scope khi nguyên nhân thực là sai tenant/object owner.
- Không tiết lộ raw token, scopes nhạy cảm, tenant/object metadata qua lỗi.
- Giúp Client phân biệt cần login, xin quyền, sửa request hay xử lý sự cố tạm thời.

## 2. HTTP 403 theo RFC 9110

Theo **RFC 9110 §15.5.4**, 403 Forbidden nghĩa là server hiểu request nhưng **từ chối thực hiện**. Server có thể giải thích lý do, nhưng không bắt buộc phải tiết lộ thông tin nhạy cảm.

### 2.1. Các tình huống 403

Một request có thể bị từ chối vì:

1. Token có hiệu lực nhưng thiếu quyền truy cập tài nguyên.
2. User thuộc tổ chức Alpha nhưng yêu cầu dữ liệu của Beta.
3. User có quyền xem danh sách nhưng không xem record nhạy cảm.
4. Client bị business policy cấm export.
5. Gateway/WAF/IP policy từ chối request.
6. CSRF protection từ chối thao tác trong session/cookie flow.

Trong đó, **chỉ trường hợp Bearer token thiếu OAuth scope** mới trực tiếp ứng với lỗi **insufficient_scope** của RFC 6750; không nên gắn error code này tùy tiện cho mọi 403.

### 2.2. Có thể dùng 404 để che giấu resource

RFC 9110 cho phép dùng 404 Not Found thay cho 403 nếu muốn che việc tài nguyên tồn tại.

~~~text
GET /tenants/beta/orders/987

Verified caller belongs to tenant alpha.
Order 987 belongs to tenant beta.

Response option A: 403 Forbidden
Response option B: 404 Not Found, to avoid object enumeration

Both require:
  no beta data disclosure;
  no successful business operation;
  stable, deliberate authorization policy.
~~~

Không phải mọi denial đều nên được chuyển thành 404; đây là quyết định thiết kế domain/API và cần kiểm thử chống side-channel enumeration.

### 2.3. 403 không phải token expiration

Expired/revoked access token thường đi theo nhánh **401 invalid_token** ở Bearer Resource API. Việc trả 403 vì token đã hết hạn sẽ khiến Client khó biết có nên lấy token mới không.

## 3. RFC 6750: insufficient_scope và HTTP 403

**RFC 6750 §3.1** định nghĩa Bearer error **insufficient_scope** cho request yêu cầu đặc quyền cao hơn access token cung cấp. RFC khuyến nghị (SHOULD) RS dùng **HTTP 403 Forbidden**.

Ví dụ token:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Endpoint:

~~~text
POST /orders/123/cancel
requires SCOPE_orders:cancel
~~~

Phản hồi điển hình:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
Content-Length: 0
~~~

### 3.1. Scope được đề xuất có thể xuất hiện trong challenge

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
~~~

Thuộc tính **scope** trong challenge là tùy chọn. Chỉ công bố required scopes nếu được API policy cho phép. Không tiết lộ toàn bộ ma trận quyền admin/tenant bí mật cho bất kỳ caller.

### 3.2. Phân biệt invalid_scope và insufficient_scope

| OAuth error | Nơi thường gặp | Diễn giải |
|---|---|---|
| **invalid_scope** | AS authorization/token endpoint | Scope Client yêu cầu không hợp lệ hoặc không được phép |
| **insufficient_scope** | RS protected resource | Access token đã trình không có đủ đặc quyền để thực hiện request |

Không biến một response từ AS token endpoint thành Bearer challenge của RS hoặc ngược lại.

### 3.3. Cần xác minh token trước khi kết luận thiếu scope

Token fake, inactive, expired hoặc sai resource audience chưa phải một access token hợp lệ ở orders-api. Đừng tạo principal không tin cậy rồi báo thiếu scope. **Authentication phải có cơ sở tin cậy trước khi authorization được đánh giá**.

## 4. Sơ đồ quyết định HTTP status trong Resource Server

~~~mermaid
flowchart TD
    A["Protected API request"] --> B{"Bearer credential present and usable?"}
    B -->|"Missing"| C["401: Bearer challenge"]
    B -->|"Malformed Bearer usage"| D["400: invalid_request as applicable"]
    B -->|"Provided"| E["Trusted AS introspection or verified cache"]
    E --> F{"Validation outcome"}
    F -->|"inactive/expired/revoked/wrong resource"| G["401 invalid_token"]
    F -->|"AS unavailable / timeout"| H["Fail closed; infrastructure error policy"]
    F -->|"Verified active access token"| I["Authenticated principal"]
    I --> J{"Required scope present?"}
    J -->|"No"| K["403 insufficient_scope"]
    J -->|"Yes"| L{"Tenant, object owner, business policy allowed?"}
    L -->|"No"| M["403 Forbidden or conceal with 404"]
    L -->|"Yes"| N["Process authorized operation"]
~~~

Sơ đồ mô tả kiến trúc điển hình, **không khẳng định Spring Security mặc định trả mọi status như vậy**. HTTP mapping, authentication entry point và handler tùy phiên bản/cấu hình.

### 4.1. Authentication và authorization khác nhau

**Authentication**: token có được AS/RS kiểm thành identity/grants đáng tin hay không?

**Authorization**: identity/grants đó có được phép thực hiện hành động cụ thể trên tài nguyên cụ thể không?

### 4.2. active=true vẫn cần aud, exp và token class

Nếu AS trả active=true cho token của payments-api nhưng orders-api nhận token, phải áp audience/resource policy. Một token dành API khác không được biến thành một principal đủ điều kiện chỉ vì active.

### 4.3. Authorization có nhiều lớp

HTTP scope check → method permission → tenant check → object ownership/data classification. Một lớp cho phép không xóa yêu cầu của các lớp còn lại.

## 5. Bảng 400, 401, 403, 404, 429 và 5xx

| Tình huống | Status thường phù hợp | Giải thích |
|---|---|---|
| Protected API không có Bearer token | 401 | Authentication challenge |
| Token sai/không active/revoked/expired | 401 | Bearer invalid_token |
| Token sai audience/không được nhận tại RS | 401 theo invalid-token policy | Credential unusable for this resource |
| Dùng Bearer theo cách malformed hoặc nhiều phương thức đồng thời | 400 trong trường hợp invalid_request theo RFC 6750 | Request representation sai |
| Token hợp lệ nhưng thiếu OAuth scope | 403 | Bearer insufficient_scope |
| Token hợp lệ, role/tenant/object policy từ chối | 403 hoặc 404 | Domain authorization denial |
| CSRF, WAF, IP deny | 403 có thể gặp | Không nhất thiết là OAuth |
| Rate limit | 429 thường gặp | Too Many Requests, không phải thiếu scope |
| AS introspection timeout hoặc 5xx | 5xx/503 theo policy ứng dụng | Validation unavailable, fail closed |
| Business database outage | 5xx | Không phải thiếu quyền |
| AS introspection endpoint trả 401/403 cho RS caller | Internal RS–AS failure | Không tự suy Client thiếu OAuth scope |

### 5.1. 401 cần Bearer challenge phù hợp

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

Nếu token đã trình nhưng invalid:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

Theo RFC 6750, khi request hoàn toàn không gửi authentication information, RS thường không kèm error code/error_description chi tiết.

### 5.2. 403 không nên kích hoạt token refresh loop

Một Client nhìn 403 không nên mặc định gọi refresh-token endpoint rồi retry vô hạn. Một access token mới với **cùng grant/scopes** có thể vẫn thiếu quyền. Việc xin quyền cao hơn cần flow/policy AS phù hợp, không được tự nâng scope phía Client.

### 5.3. 429 và AS unavailable là hai lớp khác

Một rate limiter từ chối vì vượt quota không chứng minh access token thiếu scope. AS không phản hồi cũng không chứng minh token inactive. Phải giữ error taxonomy nhất quán.

## 6. 403 insufficient_scope khác 403 domain permission

Có ba điều kiện độc lập:

~~~text
1. Token valid for orders-api.
2. Token has orders:read scope.
3. User/Client is permitted to read Order 123 in Tenant Alpha.
~~~

### 6.1. Thiếu scope

~~~text
Token: scope=profile:read
Endpoint: GET /orders/123 requires orders:read

Result:
  authentication succeeds;
  required scope absent;
  403 insufficient_scope appropriate.
~~~

### 6.2. Đủ scope nhưng tenant sai

~~~text
Token: scope=orders:read, verified tenant=alpha
Request: GET /tenants/beta/orders/987

Result:
  token can be valid;
  tenant authorization denies;
  403 or concealment 404;
  do not mislabel as missing orders:read scope.
~~~

### 6.3. Đủ scope và tenant nhưng owner sai

~~~text
Token: scope=orders:read, sub=user-42, tenant=alpha
Order 123: tenant=alpha, owner=user-99
Rule: owner or delegated reader only

Result:
  domain authorization denies;
  403/404, not necessarily insufficient_scope.
~~~

### 6.4. Scope có thể mang quyền chi tiết

Một AS có thể cấp scopes như orders:cancel:own; khi protected route thật sự yêu cầu scope đó và token không có thì insufficient_scope vẫn phù hợp. Quan trọng là **phân loại theo rule thất bại**, không theo thói quen “bất kỳ AccessDeniedException nào cũng là thiếu scope”.

## 7. WWW-Authenticate của Bearer 403

RFC 6750 mô tả Bearer authentication challenge và các attributes như **realm, error, error_description, error_uri, scope**.

### 7.1. Response tối giản

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
~~~

### 7.2. Có thể gợi ý scope cần thiết

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
~~~

Chỉ đưa required scope khi điều này an toàn và hữu ích. Không liệt kê roles/permission matrix nội bộ nếu việc tiết lộ tăng khả năng enumeration.

### 7.3. Không dùng insufficient_scope ở mọi 403

Không nên tự trả Bearer insufficient_scope cho những trường hợp:

- CSRF hoặc WAF.
- AS timeout/unavailable.
- Token bị revoke/expired.
- Wrong audience hoặc token class.
- Object thuộc tenant khác nhưng token có đúng scope.
- Chính sách concealment cố ý dùng 404.

### 7.4. realm không phải tenant ID

Realm giúp Client biết vùng bảo vệ cho HTTP authentication, không thay được kiểm verified tenant scope hay audience. Không dùng realm để chứa raw token, internal tenant mapping hoặc PII.

### 7.5. error_description phải an toàn

Ví dụ:

~~~http
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", error_description="Required permission is not granted"
~~~

Không echo AS raw response, bearer token, Client secret, SQL details, internal role hierarchy hay object owner vào description.

### 7.6. Các 403 không gắn Bearer challenge

Một domain-level 403 có thể trả Problem Details/body ứng dụng mà không có insufficient_scope challenge. Quyết định header cần xem request thực sự đi qua Bearer authorization rule nào và thông tin gì Client được phép nhận.

## 8. HTTP transcript: bốn lỗi dễ nhầm

### 8.1. Không có access token

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

### 8.2. Token đã revoke

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer <REVOKED_TOKEN>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

### 8.3. Token còn active nhưng scope không đủ

~~~http
POST /orders/123/cancel HTTP/1.1
Authorization: Bearer <READ_ONLY_TOKEN>

HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

### 8.4. Token hợp lệ nhưng object không được phép truy cập

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <ALPHA_VALID_TOKEN>

HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.vn/problems/resource-not-found",
  "title": "Not Found",
  "status": 404
}
~~~

404 là **chính sách concealment được chọn**; domain service cũng có thể chọn 403. Dù dùng mã nào, phải không rò nội dung/metadata của Beta.

## 9. AS introspection: 403 ở đầu nào của kết nối?

Resource Server gửi một HTTP request khác đến AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

**Request này không phải request Client gửi tới orders-api**. Vì vậy HTTP response của AS không được copy nguyên xi thành HTTP status của RS.

### 9.1. active=false không phải 403

Một AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": false}
~~~

Đây là phản hồi hợp lệ của introspection endpoint: token không active với caller context. Đối với protected Resource API nhận token đó, nhánh thích hợp thường là **401 invalid_token**; không gọi thành insufficient_scope.

### 9.2. active=true nhưng RS thiếu scope

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Khi Client gọi POST /orders/123/cancel, RS xác minh token rồi dùng authorization policy; nếu cần orders:cancel, thiếu scope có thể trả **403 insufficient_scope**.

### 9.3. AS trả 401 cho chính RS caller

Nếu RS introspection credential sai, AS có thể từ chối request ở endpoint của nó:

~~~text
RS -> AS: POST /introspect, bad RS caller credential
AS -> RS: 401 Unauthorized
~~~

Nó **không** chứng minh access token mà end-user đang trình bị revoke. Đây là lỗi **RS–AS integration identity/configuration**, cần alert và fail closed.

### 9.4. AS trả 403 cho chính RS caller

Một AS có thể cho biết RS caller được xác thực nhưng không được phép dùng endpoint hoặc introspect loại token đó. HTTP 403 này cũng thuộc boundary **RS → AS**, không phải Bearer insufficient_scope ở protected API.

### 9.5. Không relay AS error body cho Client

AS có thể gửi thông tin về authentication method, Client ID, nội bộ routing hoặc endpoint configuration. Không trả nguyên body cho external Client và không log raw credentials.

### 9.6. token_type_hint không là bằng chứng

Giá trị token_type_hint=access_token là **gợi ý** trong introspection request. RS/AS phải bảo đảm refresh token, authorization code hoặc ID token không được chấp nhận làm access token chỉ vì tham số này.

## 10. Spring Security Servlet: lỗi phát sinh ở đâu?

Spring Security Resource Server dùng opaque token thường có những thành phần:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant Z as HTTP/Method Authorization
    participant D as Domain Policy
    C->>F: Authorization Bearer token
    F->>I: introspect(rawToken)
    I->>A: HTTPS introspection
    A-->>I: active + metadata
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>Z: Verified Authentication with SCOPE_ authorities
    alt HTTP scope fails
        Z-->>C: 403 insufficient_scope where applicable
    else Scope passes
        Z->>D: Domain operation
        alt Tenant/ownership denies
            D-->>C: 403 or 404
        else Allowed
            D-->>C: Authorized result
        end
    end
~~~

### 10.1. Các lớp trong Spring

| Thành phần | Chức năng |
|---|---|
| BearerTokenAuthenticationFilter | Đọc Bearer access token, xác thực request |
| OpaqueTokenIntrospector | Xác minh token/đọc metadata từ AS hoặc verified cache |
| SpringOpaqueTokenIntrospector | Một implementation introspection chuẩn theo Spring version |
| OAuth2AuthenticatedPrincipal | Verified attributes và GrantedAuthorities |
| BearerTokenAuthentication | Authentication đại diện authenticated Bearer request |
| SecurityFilterChain | Quy tắc bảo vệ HTTP paths/methods |
| AuthorizationManager | Đánh giá quyền tại HTTP boundary |
| @PreAuthorize / method security | Quy tắc cho phương thức Java |
| AuthenticationEntryPoint | Phản hồi authentication challenge |
| AccessDeniedHandler | Xử lý authorization denial |
| Domain permission service | Tenant, owner, record, business conditions |

### 10.2. SCOPE_ authorities

Spring Resource Server thường chuyển scopes thành GrantedAuthority với tiền tố SCOPE_:

~~~text
Introspection scope = "orders:read profile:read"

Authorities:
  SCOPE_orders:read
  SCOPE_profile:read
~~~

Nếu cấu hình .hasAuthority("SCOPE_orders:cancel"), principal có scopes trên sẽ không đạt yêu cầu.

### 10.3. Vai trò của AuthenticationEntryPoint

Khi một protected request chưa được xác thực hoặc credential không hợp lệ, Bearer authentication entry point/challenge thường dẫn đến **401**. Nó không nên chẩn đoán thiếu scope khi chưa có verified principal.

### 10.4. Vai trò của AccessDeniedHandler

Với một authenticated principal không được cấp quyền, AccessDeniedHandler thường trả **403**. Spring Security có **BearerTokenAccessDeniedHandler** để hỗ trợ Bearer error semantics.

**Điểm tinh tế:** Handler mặc định có thể biểu đạt denied request của một authenticated OAuth2 Bearer principal bằng **insufficient_scope**, dù business reason thực là owner/tenant policy. Nếu API cần phân loại chính xác, phải xây đường domain error riêng và kiểm HTTP headers end-to-end, không giả định mọi AccessDeniedException luôn là scope error.

### 10.5. Không suy rằng exception luôn đi qua ControllerAdvice

Một exception do authentication filter tạo ra có thể được security machinery xử lý trước controller. @ControllerAdvice không chắc bắt được các lỗi ấy. Kiểm bằng MockMvc hoặc HTTP integration trên đúng Spring version.

## 11. SecurityFilterChain: 403 vì thiếu SCOPE_ authority

Một cấu hình Spring MVC minh họa:

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authz -> authz
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

### 11.1. Đọc chính xác rule

- GET /orders/**: đòi SCOPE_orders:read.
- POST /orders/*/cancel: đòi SCOPE_orders:cancel.
- Các request còn lại: authenticated nhưng chưa có per-operation rule cụ thể.

**Ví dụ này chỉ minh họa semantics**. Trong production, cần kiểm toàn bộ routes, các HTTP methods khác, pattern matching, URL canonicalization, precedence và fallback authorization. Một rule anyRequest().authenticated() không đủ cho các operation quan trọng cần scopes riêng.

### 11.2. Nếu token chỉ có orders:read

~~~text
Request: POST /orders/123/cancel
Token active: yes
Token audience: orders-api
Authorities: SCOPE_orders:read

Required: SCOPE_orders:cancel

Expected: Denied; 403, with Bearer insufficient_scope behavior if handler configured.
~~~

### 11.3. Không đặt permitAll nhầm

Nếu một filter chain hoặc matcher sớm hơn .permitAll() áp đúng cancel endpoint, HTTP scope rule có thể không chạy. Cần integration test với raw Bearer header và missing-scope token.

### 11.4. Không tự thêm quyền từ token không đáng tin

Không tạo SCOPE_orders:cancel từ URL, X-Scope header hoặc tên subject. Authorities phải phát sinh từ **verified AS introspection metadata** hoặc trusted policy mapping.

### 11.5. HTTP method matching

GET và POST cùng path có thể có yêu cầu quyền khác; review PUT/PATCH/DELETE/OPTIONS/HEAD. Một route không khớp matcher có thể chỉ được yêu cầu authenticated dù business operation nhạy cảm.

### 11.6. CSRF/CORS có thể khiến status gây nhầm

Nếu application dùng browser cookie/session, CSRF policy cần được đánh giá. Một 403 do CSRF không phải thiếu OAuth scope. CORS preflight có thể bị browser/gateway chặn; thông báo từ frontend không nhất thiết là HTTP 403 do bearer authorization.

## 12. Method Security: kiểm quyền ngay trước hành động

HTTP route authorization bảo vệ đường vào, nhưng domain operation có thể được gọi qua nhiều paths, events hoặc internal code. Spring method security giúp bổ sung lớp phòng vệ.

### 12.1. Bật method security

~~~java
package example.orders.security;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodAuthorizationConfiguration {
}
~~~

### 12.2. Phương thức yêu cầu scope

~~~java
import org.springframework.security.access.prepost.PreAuthorize;

@Service
public class OrderCancellationService {

    @PreAuthorize("hasAuthority('SCOPE_orders:cancel')")
    public void cancelOrder(long orderId) {
        // Cần kiểm thêm ownership và business state trước khi ghi DB.
    }
}
~~~

Imports @Service từ Spring Framework. Code là khung hướng dẫn, không phải business implementation đầy đủ.

### 12.3. Quyền ở tầng method và domain

Có thể dùng:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:cancel') and "
  + "@orderAuthorization.canCancel(authentication, #orderId)"
)
public void cancelOrder(long orderId) {
    // Cancel only after authorization.
}
~~~

**orderAuthorization** là application bean do dự án định nghĩa. Nó phải dùng verified actor/tenant context và dữ liệu thật; không tin orderId theo yêu cầu là bằng chứng owner.

### 12.4. Tại sao @PreAuthorize có thể không chạy?

- Chưa bật @EnableMethodSecurity.
- Self-invocation trong cùng bean bỏ qua Spring AOP proxy trên cấu hình proxy-based.
- Method không được gọi qua proxy như dự kiến.
- Có custom method security setup thay đổi semantics.
- Tests chỉ gọi business helper không qua authentication boundary.

Không coi code có annotation là bảo đảm nếu chưa test thực tế.

### 12.5. Cách phân loại denial

Nếu scope check thất bại, insufficient_scope hợp lý. Nếu domain policy từ chối vì order thuộc người khác, ưu tiên domain 403/404 phù hợp thay vì đưa scope="orders:cancel" gây hiểu lầm rằng xin thêm scope sẽ giải quyết.

## 13. Đối tượng dữ liệu và tenant: 403 không thể chỉ dựa trên scope

Một token có:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "tenant_id": "alpha",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Client gọi:

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <ALPHA_TOKEN>
~~~

AS có thể trả active=true vì token Alpha hợp lệ, nhưng RS phải từ chối tài nguyên Beta.

### 13.1. Ba nguồn dữ liệu

| Giá trị | Nguồn | Ý nghĩa |
|---|---|---|
| Verified tenant_id | Trusted AS/RS policy | Actor có grant tenant nào |
| Requested tenant | URL/route/header | Tenant mà request muốn thao tác |
| Object tenant_id | Database authoritative row | Dữ liệu thật thuộc tenant nào |

### 13.2. Kiểm cả requested tenant và object tenant

~~~java
String verifiedTenant =
    (String) principal.getAttribute("tenant_id");

if (!verifiedTenant.equals(requestedTenant)) {
    throw new AccessDeniedException("Tenant mismatch");
}

Order order = orderRepository
    .findByIdAndTenantId(orderId, verifiedTenant)
    .orElseThrow(OrderNotFoundException::new);

orderAuthorization.requireCanRead(actor, order);
~~~

Đây là pseudocode ở tầng domain; các kiểu OrderRepository, actor, orderAuthorization, OrderNotFoundException là của ứng dụng.

### 13.3. Chỉ query theo ID là sai

~~~java
Order order = orderRepository.findById(orderId).orElseThrow();
return order;
~~~

Nếu API chỉ kiểm scope trước đó, một user Alpha có thể đọc order Beta khi đoán được ID. Đây là lỗ hổng **Broken Object Level Authorization (BOLA)**.

### 13.4. Khi nào trả 404 thay vì 403?

Khi muốn che sự tồn tại order của tenant khác, application có thể chọn 404. Tuy nhiên, cần thống nhất response schema, logging và timing behavior để giảm object enumeration. Không tiết lộ owner/tenant trong error_description.

### 13.5. Không tự suy tenant từ Client ID

client_id không đồng nghĩa tenant_id, nhất là Shared OAuth Client. tenant_id custom chỉ có giá trị nếu AS/RS xác minh từ trusted registration/membership policy.

## 14. Scope checks: exact match và least privilege

OAuth scope là chuỗi biểu thị quyền đã được cấp theo AS–RS contract. Nó không tự có hierarchy trừ khi application **định nghĩa và kiểm rõ**.

### 14.1. Ví dụ

~~~text
orders:read
orders:write
orders:cancel
orders:export
orders:admin
~~~

Mỗi scope có thể đại diện một action khác nhau. Không mặc định orders:write bao gồm orders:cancel hoặc orders:admin.

### 14.2. Lỗi prefix matching

Sai:

~~~java
boolean allowed = authorities.stream()
    .anyMatch(a -> a.getAuthority().startsWith(
        "SCOPE_orders:"));
~~~

Khi đó bất kỳ orders:read cũng có thể pass một route thực ra cần orders:cancel nếu logic quá rộng.

Đúng hơn khi policy yêu cầu exact scope:

~~~java
boolean allowed = authorities.stream()
    .anyMatch(a -> "SCOPE_orders:cancel"
        .equals(a.getAuthority()));
~~~

### 14.3. Không ép scope thành ROLE_ADMIN

Một mapper sai có thể tạo ROLE_ADMIN nếu thấy từ orders hoặc client_id chứa admin. Mapping từ scope sang application permissions phải dùng **allowlist exact** và nguồn verified, tránh privilege escalation.

### 14.4. Scope trong AS response có thể thiếu

Nếu introspection response active=true nhưng không có scope, Spring có thể không tạo SCOPE_ authorities. Protected scope guard sẽ deny; tuy nhiên nếu AS–RS contract bắt buộc scope metadata, có thể coi thiếu metadata là token không phù hợp profile ở authentication stage. Phải chọn một semantics rõ và test; không tự cấp all scopes.

### 14.5. Multiple scopes

~~~text
scope = "orders:read orders:cancel"
~~~

Check một endpoint thường là **required scope present**; nếu endpoint đòi tất cả scopes, logic phải áp **AND**, không nhầm với OR. Spring expression/AuthorizationManager semantics cần được kiểm trong tests.

## 15. Các handler lỗi của Spring Security

Spring Security cung cấp các lớp liên quan Bearer error semantics:

- **BearerTokenAuthenticationEntryPoint**: authentication challenge khi Bearer credential không hợp lệ/thiếu.
- **BearerTokenAccessDeniedHandler**: authorization denial, hỗ trợ insufficient_scope semantics khi phù hợp với authenticated OAuth2 principal.

### 15.1. Cấu hình tham khảo

~~~java
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;

http
    .exceptionHandling(errors -> errors
        .authenticationEntryPoint(
            new BearerTokenAuthenticationEntryPoint())
        .accessDeniedHandler(
            new BearerTokenAccessDeniedHandler()))
    .oauth2ResourceServer(oauth2 -> oauth2
        .opaqueToken(Customizer.withDefaults()));
~~~

Đây là **đoạn cấu hình chèn vào HttpSecurity builder**, không phải một bean/configuration hoàn chỉnh. Behavior thực tế phụ thuộc Spring Security version, thứ tự config và nhiều SecurityFilterChains.

### 15.2. Mặc định không phải mọi 403 đều là thiếu scope

Một denial từ business policy có thể là cùng exception family với deny do scope. **BearerTokenAccessDeniedHandler có thể biểu đạt insufficient_scope khi phát hiện OAuth2 authenticated context**, nên nếu muốn mô tả chính xác nguyên nhân domain, cần custom handling/typed domain exceptions hoặc quyết định 404 concealment riêng.

Không dựa duy nhất vào class AccessDeniedException để suy rule nào thất bại.

### 15.3. AuthenticationEntryPoint không sửa được quyền thiếu

Đổi 403 thành 401 để Client login lại không giải quyết phạm vi quyền chưa được AS cấp. Một Client dùng token mới cùng grant có thể vẫn thiếu scope.

### 15.4. 403 body có thể do lớp khác tạo

Nginx/Ingress/WAF, Spring CSRF, ControllerAdvice và domain policy có thể tạo các 403 khác nhau. Lấy correlation ID và telemetry nguồn từ chối để debug; không đoán chỉ từ HTTP status.

### 15.5. Không bọc tất cả exception thành AccessDeniedException

AS outage, bad introspection caller credential hoặc DB failure không phải role/scope denial. Việc chuyển chúng thành AccessDeniedException khiến caller thấy 403 sai ngữ nghĩa và làm mất alarms vận hành.

## 16. Phân loại authorization denial theo kiểu rõ ràng

Một ứng dụng có thể dùng **typed denial reasons** để bảo đảm không vô tình gọi tenant/owner denial là insufficient_scope.

### 16.1. Mô hình quyết định

~~~java
public enum AuthorizationDenialReason {
    MISSING_REQUIRED_SCOPE,
    TENANT_NOT_ALLOWED,
    OBJECT_NOT_OWNED,
    BUSINESS_POLICY_DENIED
}
~~~

### 16.2. Quy trình xử lý

~~~text
Check token validity via trusted delegate.
Check required SCOPE_ authority.
  If missing -> MISSING_REQUIRED_SCOPE
Check verified tenant membership.
  If denied -> TENANT_NOT_ALLOWED
Check resource owner/role and business state.
  If denied -> OBJECT_NOT_OWNED / BUSINESS_POLICY_DENIED
If all pass -> Execute operation.
~~~

### 16.3. Mapping ra response

| Reason | External HTTP behavior |
|---|---|
| MISSING_REQUIRED_SCOPE | 403 + Bearer insufficient_scope khi áp dụng |
| TENANT_NOT_ALLOWED | 403 hoặc concealment 404, không leak membership |
| OBJECT_NOT_OWNED | 403 hoặc concealment 404 |
| BUSINESS_POLICY_DENIED | 403 khi thực sự forbidden; có thể dùng mã domain khác theo hợp đồng |
| VALIDATION_UNAVAILABLE | Không thuộc enum authorization, fail closed và infrastructure error |
| INVALID_ACCESS_TOKEN | Authentication failure 401, không thuộc enum authorization |

### 16.4. Không nhất thiết truyền reason cho Client

Internally, service có thể ghi enum để audit/metrics; externally có thể chỉ trả thông báo trung tính. Thông tin “order này thuộc user-99 của tenant Beta” không nên xuất hiện trong response cho caller Alpha.

### 16.5. Tránh đồng nhất lỗi thao tác và quyền

Một operation không thể thực hiện do trạng thái nghiệp vụ (ví dụ order đã canceled) có thể thuộc **409 Conflict**, không nhất thiết 403. Chọn status theo thực chất HTTP/domain contract, tránh 403 catch-all.

## 17. JSON error response: Problem Details và no-store

Một API có thể dùng [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) để chuẩn hóa lỗi.

### 17.1. 403 domain denial

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-77ad

{
  "type": "https://api.example.vn/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "instance": "/requests/req-77ad"
}
~~~

Đây là response minh họa. Không đặt thông tin nội bộ nhạy cảm vào instance URL hoặc type URI.

### 17.2. 403 OAuth insufficient_scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.vn/problems/insufficient-scope",
  "title": "Insufficient permission",
  "status": 403
}
~~~

Có thể vừa dùng OAuth challenge vừa có JSON body theo API contract. **Challenge semantics phải nhất quán với body**; không ghi error="invalid_token" ở header và status 403 insufficient_scope trong body.

### 17.3. 403 response caching

Authorization decisions và protected resource errors thường chứa metadata có thể khác theo caller. Dùng **Cache-Control: no-store** hoặc chính sách cache response phù hợp để tránh shared proxy trả cached 403/200 của user này cho user khác.

Cũng cần phân biệt **HTTP response caching** với **introspection-result caching**: một cái lưu response của Resource API, cái kia lưu trạng thái token do AS xác minh. TTL và cache keys của hai lớp khác nhau.

### 17.4. Đừng dùng 403 body tiết lộ scopes nhạy cảm

Không trả toàn bộ token metadata, user roles, tenant membership, object owner hoặc AS internal policy snapshot. Người gọi chỉ nên nhận điều họ cần biết để xử lý an toàn.

### 17.5. Correlation ID không là credential

Dùng request/trace ID ngẫu nhiên không phụ thuộc raw access token. Không dùng token suffix/fingerprint làm public X-Request-ID vì dễ bị correlate ngoài ý muốn.

## 18. Mẫu domain denial riêng để không báo nhầm thiếu scope

Trong Spring MVC, có thể dùng **typed domain exception** để chọn một response riêng khi đã xác minh token và scope nhưng không có quyền trên một object cụ thể.

### 18.1. Typed exception

~~~java
package example.orders.api;

public final class OrderNotAccessibleException
        extends RuntimeException {

    public OrderNotAccessibleException() {
        super("Requested order is not accessible");
    }
}
~~~

Không truyền object owner, tenant của người khác hoặc token vào exception message.

### 18.2. Domain service ràng buộc tenant trước khi đọc

~~~java
package example.orders.domain;

import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository repository;
    private final OrderAuthorizationPolicy policy;

    public OrderQueryService(
            OrderRepository repository,
            OrderAuthorizationPolicy policy) {
        this.repository = repository;
        this.policy = policy;
    }

    public OrderView getOrder(
            VerifiedActor actor,
            String requestedTenant,
            long orderId) {

        if (!actor.canActInTenant(requestedTenant)) {
            throw new OrderNotAccessibleException();
        }

        Order order = repository
            .findByIdAndTenantId(orderId, requestedTenant)
            .orElseThrow(OrderNotAccessibleException::new);

        if (!policy.canRead(actor, order)) {
            throw new OrderNotAccessibleException();
        }

        return OrderView.from(order);
    }
}
~~~

Các kiểu OrderRepository, VerifiedActor, Order, OrderView và OrderAuthorizationPolicy là **application-defined**. Ví dụ thể hiện quy tắc domain, không phải lớp có sẵn trong Spring.

### 18.3. Mapping 404 che giấu object trong controller layer

~~~java
package example.orders.api;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrderErrorAdvice {

    @ExceptionHandler(OrderNotAccessibleException.class)
    ResponseEntity<ProblemDetail> concealedOrder(
            OrderNotAccessibleException failure) {

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setTitle("Not Found");

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .header(HttpHeaders.CACHE_CONTROL, "no-store")
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }
}
~~~

### 18.4. Vì sao không dùng AccessDeniedException cho mọi thứ?

Nếu Spring Security bắt AccessDeniedException và dùng **BearerTokenAccessDeniedHandler**, response 403 có thể mang insufficient_scope khi đã có authenticated OAuth2 principal. Với domain object concealment, **typed domain exception + 404** có thể biểu đạt rõ hơn policy không tiết lộ object tồn tại.

### 18.5. Giới hạn

Đây là xử lý exception **phát sinh trong MVC/domain invocation**. Lỗi ở BearerTokenAuthenticationFilter và HTTP authorization filter vẫn có security entry point/handler riêng. Không tuyên bố @RestControllerAdvice tự bao phủ tất cả các đường.

### 18.6. Khi chọn 403 thay vì 404

Nếu app cần domain 403 rõ, có thể viết một **DomainForbiddenException riêng** và mapping 403 Problem Details tương tự. Không gán OAuth insufficient_scope header trừ khi chính xác là scope thiếu. Test exact status và headers qua filter chain.

## 19. Introspection outage: tại sao không nên trả 403?

Một request có Bearer token có thể **chưa được kiểm chứng**, không phải token thiếu quyền.

### 19.1. AS chậm hoặc timeout

~~~text
Client -> orders-api: Bearer T
orders-api -> AS introspection: timeout
orders-api: no verified state for T
~~~

Sai:

~~~java
try {
    return delegate.introspect(token);
} catch (Exception e) {
    throw new AccessDeniedException("No permission");
}
~~~

Nó khiến lỗi hạ tầng bị báo thành domain 403, che trạng thái AS và có thể làm các Clients xin quyền sai hướng.

### 19.2. Cũng không được trả principal dự phòng

Nguy hiểm hơn:

~~~java
catch (Exception e) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "fallback-user",
        Map.of("sub", "fallback-user"),
        List.of(new SimpleGrantedAuthority("ROLE_USER"))
    );
}
~~~

Đây là **authentication bypass**, đặc biệt khi attacker có thể gây AS outage hoặc gửi token giả.

### 19.3. Một phân loại đúng

| Trường hợp | Kết luận bảo mật |
|---|---|
| AS xác nhận active=false | Credential invalid |
| AS xác nhận active=true + profile đúng | Có thể tạo trusted principal |
| AS trả 401/403 cho RS caller | RS integration credential/policy issue |
| AS 429/5xx | Dependency unavailable hoặc bị giới hạn |
| AS timeout/TLS fail/malformed response | Không đủ bằng chứng xác minh token mới |
| Local Bulkhead full | Không có capacity xác minh token mới |

**Không trường hợp unavailable nào được tự suy active=true.** Nhưng unavailable cũng không phải bằng chứng token inactive.

### 19.4. HTTP 503 là một lựa chọn API cần cấu hình

Một RS có thể thiết kế HTTP 503 khi introspection không khả dụng, kèm non-sensitive Problem Details và Retry-After nếu có căn cứ. **Spring Security không bảo đảm tự trả 503** cho mọi exception từ introspector. Cần triển khai tại đúng authentication filter/error boundary và integration test.

### 19.5. Cache verified entry còn hạn?

Một RS có thể dùng **verified positive cache entry chưa hết security TTL** theo risk budget đã được phê duyệt. Khi entry hết TTL, không được kéo dài chỉ vì AS đang chậm. Revoke và scope changes có thể làm entry stale trong TTL được chấp nhận.

### 19.6. Không biến lỗi AS thành scope denied

Nếu Client thấy 403 insufficient_scope khi AS đã chết, một automation có thể yêu cầu người dùng xin quyền cao hơn và làm tăng load. Phải giữ metrics/challenge taxonomy đúng.

## 20. Cached introspection và semantics của 403

Caching opaque introspection giúp giảm remote calls, nhưng kết quả authorization có thể thay đổi theo thời gian.

### 20.1. Một ví dụ nguy hiểm

~~~text
t0:
  Token T active=true.
  scope=orders:cancel.
  RS caches principal for 30 seconds.

t5:
  AS revokes T or removes its grant.

t10:
  RS cache hit.
  Cached scope still orders:cancel.
~~~

Nếu RS tiếp tục dùng principal trong cache, có một **revocation/authorization lag** trong TTL. Không có cách gắn 403 nào tự khắc phục được cache stale.

### 20.2. TTL phải có hard bound

~~~text
positive_cache_ttl = max(0, min(
    configured_positive_ttl,
    exp - now - safety_margin,
    revocation_lag_budget
))
~~~

Các ngưỡng do risk/security profile quyết định, không có một TTL OAuth cố định.

### 20.3. Cache key không theo sub hoặc client_id

Hai access tokens cùng user/Client có thể có khác scopes, audience và tenant. Nếu cache principal theo subject, một token read-only có thể mượn quyền cancel từ token khác.

Một cấu trúc an toàn theo khái niệm:

~~~text
fingerprint = HMAC-SHA256(cache_secret, raw_access_token)

key = encode_unambiguously(
    trusted_issuer_id,
    introspection_caller_identity,
    resource_audience,
    policy_version,
    fingerprint
)
~~~

Không log raw token/HMAC secret. Không dùng một subject làm đại diện mọi tokens.

### 20.4. Sửa policy nhưng cache vẫn giữ authorities cũ

Nếu application đổi rule từ SCOPE_orders:write sang SCOPE_orders:cancel, cached principal đã mapping theo rule cũ có thể vẫn còn PERM_ORDER_CANCEL. Cần invalidate/version cache hoặc re-map theo policy mới trên mỗi request.

### 20.5. Không cache HTTP 403 theo identity sai

Một shared proxy không nên trả cached 403 của user-42 cho user-99 khi authorization khác nhau. Phân biệt **HTTP response cache** và **verified introspection cache**; có Cache-Control/no-store và key policy riêng.

### 20.6. Failed introspection không phải negative caching mặc định

AS timeout không nên bị negative-cache như active=false. Nếu muốn cache invalid token ngắn, chỉ dựa trên **authoritative inactive result**, bounded capacity và không biến nhiều random tokens thành memory DoS.

## 21. Multi-tenant: 403 với tài nguyên của tenant khác

Một token có đủ OAuth scope không tự cho quyền trên mọi tenant:

~~~json
{
  "active": true,
  "sub": "user-42",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Client:

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <ALPHA_VALID_TOKEN>
~~~

### 21.1. Ba giá trị phải không bị trộn

- **Verified tenant grant**: nguồn AS/RS policy đáng tin.
- **Requested tenant**: path/host/header là mục tiêu, không là bằng chứng.
- **Object tenant**: dữ liệu thật trong DB.

### 21.2. Các nhánh

~~~text
Verified tenant = alpha
Requested tenant = beta
=> Deny: 403 or conceal 404.

Verified tenant = alpha
Requested tenant = alpha
Order 987 belongs to beta
=> Deny by tenant-filtered query, often 404.

Verified tenant = alpha
Requested tenant = alpha
Order 123 belongs to alpha, owner=user-99
=> Need per-object ownership/delegation policy.
~~~

### 21.3. Tại sao scope đúng vẫn bị 403?

Scope orders:read chỉ nói token có đặc quyền đọc theo phạm vi AS/RS định nghĩa; nó không xác nhận user là owner của mọi order. API phải kiểm BOLA/IDOR.

### 21.4. Không dùng X-Tenant-ID làm grant

~~~http
X-Tenant-ID: beta
~~~

Header do Client tự gửi có thể chọn target, nhưng không xác thực membership. Nếu Gateway cấp trusted header, backend phải chống spoofing, authenticated transport và direct bypass.

### 21.5. 403 không được rò tenant membership

Đừng trả: "This order exists in Beta and belongs to user-99". Trả thông tin trung tính và lưu reason chi tiết trong audit có access control.

## 22. DPoP và mTLS: thiếu proof không phải thiếu OAuth scope

Một access token có thể **sender-constrained** thay vì Bearer thuần.

### 22.1. DPoP-bound access token

~~~http
GET /orders/123 HTTP/1.1
Authorization: DPoP <DPOP_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

Theo RFC 9449, RS cần kiểm signature, public key thumbprint, htm/htu/ath, iat, jti, nonce/replay policy, và binding với token.

### 22.2. Không nhầm proof failure và insufficient_scope

Nếu token có đủ orders:read nhưng DPoP proof sai/thiếu, **sender possession chưa được chứng minh**. Đây là vấn đề authentication/proof, không phải thiếu scope. RFC 9449 có các error/challenge semantics riêng, không được tùy tiện trả 403 insufficient_scope.

### 22.3. mTLS-bound token

Nếu token có cnf.x5t#S256, RS cần đối chiếu certificate được trình trên TLS connection tin cậy. Không dùng cached introspection principal làm bằng chứng Client mới sở hữu certificate.

### 22.4. Cached active=true không bỏ qua proof

Mỗi request mới cần proof/connection binding riêng. Không vì Cache hit mà hạ token xuống Bearer semantics.

### 22.5. Client authentication khác token binding

Client dùng mTLS/private_key_jwt tại AS token endpoint **không mặc định** có mTLS-bound/DPoP-bound access token tại RS. Token profile phải quy định rõ.

## 23. Gateway, WAF, CSRF và CORS cũng có thể gây 403

Một frontend nhận 403 chưa chắc nó đến từ OAuth scope guard.

### 23.1. Gateway/WAF 403

Cơ sở hạ tầng có thể chặn IP, country restriction, suspicious payload hoặc URI policy trước khi request đến Spring Security.

~~~text
Client -> Gateway/WAF [403]
      -> orders-api never receives request
~~~

Không sửa Resource Server scopes khi lỗi phát sinh tại Gateway.

### 23.2. CSRF 403

Nếu browser gọi endpoint qua cookie/session, CSRF protection có thể trả 403 do thiếu/sai CSRF token. Bearer access token authentication không tự quyết mọi CSRF policies; xem thực tế transport (cookie vs Authorization header) và cấu hình Spring.

### 23.3. CORS khác với Bearer authorization

Preflight OPTIONS có thể bị CORS/Gateway cấu hình sai; browser hiển thị lỗi CORS, đôi khi có 403/4xx từ server. Cần quan sát network trace an toàn và thực tế response, không khẳng định thiếu SCOPE_.

### 23.4. Có nên cho preflight qua authentication?

Các CORS preflight requests thường không mang Bearer credentials như application request. Cần cấu hình CORS processing tại tầng phù hợp để không thách thức preflight theo cách browser không đáp ứng được, nhưng **không được để preflight rule thành permitAll cho business request**.

### 23.5. Reverse proxy rewrite và path rules

Nếu Gateway rewrite /api/orders thành /orders, và Spring security matchers không cập nhật, một route có thể bị deny 403 hoặc bypass quyền. Test đường external URL qua Gateway chứ không chỉ direct localhost calls.

### 23.6. Chẩn đoán theo request ID

Gắn correlation ID và metric **deny_source** tại Gateway, authentication, HTTP authorization, domain policy. Không đưa raw Authorization vào tracing/log.

## 24. Client cần làm gì với 403?

Một OAuth Client nên xử lý theo **HTTP status + Bearer error code + API error contract**, không chỉ status code.

### 24.1. Quy tắc xử lý chung

| Response | Hành động thường phù hợp |
|---|---|
| 401 invalid_token | Có thể dùng refresh flow có giới hạn nếu Client có quyền; không retry vô hạn |
| 401 missing token | Thực hiện authentication/challenge flow phù hợp |
| 403 insufficient_scope | Thông báo không đủ quyền; chỉ xin scope qua authorized/consent flow |
| 403 domain denial | Không retry cùng request vô hạn; hiển thị denied/hide resource |
| 404 concealment | Không cố enumerate các resource IDs |
| 429 | Backoff theo Retry-After/rate policy |
| 503 auth unavailable | Retry có giới hạn/jitter nếu idempotency cho phép; không tự refresh token như expired |

### 24.2. Không tự refresh token khi 403

Một access token mới có cùng scopes thường vẫn thiếu quyền. Refresh vì 403 có thể gây retry/login storm.

### 24.3. Không xin scope cao hơn mà không được phép

Client chỉ có thể yêu cầu scope; **AS quyết định cấp hay từ chối** theo registration, user consent, admin approval và grants. Không tự chèn SCOPE_orders:cancel vào HTTP header/claim.

### 24.4. Xử lý business retries

Với POST/DELETE hoặc operations có side effects, retry tự động có thể gây trùng giao dịch. Nếu API cần retry sau transient 503, nên dùng idempotency key/domain semantics, hạn attempts và total deadline.

### 24.5. UI nên khác nhau

- Scope thiếu: “Tài khoản hoặc ứng dụng chưa được cấp quyền để thực hiện tác vụ này.”
- Resource không được phép: “Không thể truy cập tài nguyên.”
- AS unavailable: “Tạm thời không thể xác minh quyền truy cập.”

Không hiển thị raw role/tenant mappings hoặc AS stacktrace.

## 25. Ví dụ JavaScript Client xử lý 403 đúng

Đây là logic ứng dụng minh họa, không gắn vào một SDK cụ thể.

~~~javascript
async function callOrdersApi(accessToken, orderId) {
  const response = await fetch("/api/orders/" + encodeURIComponent(orderId), {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    }
  });

  if (response.ok) {
    return await response.json();
  }

  const challenge = response.headers.get("WWW-Authenticate") || "";

  if (response.status === 401) {
    // Do not blindly refresh forever.
    throw new Error("Authentication required or token invalid");
  }

  if (response.status === 403) {
    // Challenge is illustrative; a robust parser must follow RFC grammar.
    if (challenge.includes('error="insufficient_scope"')) {
      throw new Error("Your app lacks the required granted scope");
    }
    throw new Error("Access to this resource is forbidden");
  }

  if (response.status === 404) {
    throw new Error("Resource not found or inaccessible");
  }

  if (response.status === 429 || response.status === 503) {
    throw new Error("Retry only with bounded backoff and idempotency policy");
  }

  throw new Error("Request failed");
}
~~~

### 25.1. Challenge parsing

Hàm includes ở ví dụ là **minh họa**; production cần parse WWW-Authenticate theo grammar, nhất là khi response có nhiều challenges, escaping hoặc khác thứ tự attributes.

#### 25.1.1. Trình duyệt và CORS expose headers

Nếu Client JavaScript gọi API **khác origin**, trình duyệt có thể không cho phép code đọc header **WWW-Authenticate** trừ khi CORS response công khai header này bằng cấu hình phù hợp, ví dụ **Access-Control-Expose-Headers: WWW-Authenticate**. Không mặc định response.headers.get trả được challenge ở mọi deployment; cần test thực tế browser, CORS credentials policy và reverse proxy. Việc expose header không thay authentication/authorization checks và không phải lý do đưa token hay thông tin nhạy cảm vào challenge.

### 25.2. Không đăng nhập lại vô hạn

Nếu login/refresh vẫn sinh token không có scope, retry cùng action sẽ lặp 403. UX cần quyền/consent/admin workflow thay vì silent retry loop.

### 25.3. Không log token

Không console.log(accessToken), request Authorization headers, bearer challenge với secret hoặc full response body có metadata. Tracing/analytics cần redaction.

## 26. Observability và incident response cho 403

Đếm tất cả 403 chung một counter sẽ không đủ để chẩn đoán.

### 26.1. Safe event schema

~~~json
{
  "event": "resource_access_denied",
  "service": "orders-api",
  "request_id": "req-b93d",
  "http_status": 403,
  "deny_source": "resource_authorization",
  "reason": "missing_required_scope",
  "route_template": "/orders/{id}/cancel",
  "policy_version": "orders-authz-v4"
}
~~~

Không bao gồm raw token, Client secret, entire introspection response hoặc full principal attributes. Với audit cần subject/tenant ID, giới hạn retention và RBAC.

### 26.2. Các metrics hữu ích

| Metric / signal | Mục đích |
|---|---|
| http_403_total by reason | Phân biệt scope, tenant, policy, CSRF |
| bearer_insufficient_scope_total | Thiếu OAuth grants |
| authn_invalid_token_total | AS inactive/expired/revoked, thuộc 401 |
| introspection_unavailable_total | AS 5xx/timeout/TLS lỗi |
| wrong_audience_total | Token đến sai API |
| object_level_denied_total | Ownership/BOLA control |
| tenant_denied_total | Cross-tenant blocked attempts |
| gateway_waf_denied_total | Infrastructure policy |
| client_retry_after_403_total | Phát hiện retry loop |
| scope_policy_version | Theo dõi rollout/mapping regressions |

Tên metric là đề xuất, không mặc định hiện diện trong Spring/Micrometer.

### 26.3. Không đưa raw scope list vào metrics labels

Tên required scopes có thể hữu hạn, nhưng custom tenant IDs, subjects, token fingerprints hoặc resource IDs thường có cardinality cao và có thể là thông tin nhạy cảm. Dùng enum outcome và route templates.

### 26.4. Alert khi 403 tăng đột biến

Một spike 403 có thể do:

- Deploy đổi route required scope.
- AS/RS scope mapping bị lỗi.
- Policy cấp token thay đổi.
- Client tự làm mất scope khi refresh.
- Cache principal giữ authorities cũ.
- WAF/CSRF/Gateway deploy.
- Tấn công BOLA/tenant enumeration.
- Token invalid bị map nhầm sang 403.
- AS outage bị handler chuyển thành AccessDeniedException.

### 26.5. Runbook ngắn

1. Xác định deny_source: Gateway, authentication, HTTP authorization, method, domain.
2. Kiểm type/status/challenge, không log token.
3. Đo AS introspection availability và active=false rates.
4. So required scope với verified authorities (ở secure diagnostics).
5. Kiểm audience, tenant và object policy.
6. Kiểm policy version và introspection cache freshness.
7. Tái hiện bằng synthetic test token với các scopes khác nhau.
8. Rollback rule sai nếu đã được xác nhận; không bypass authentication.
9. Đánh giá security impact, đặc biệt cross-tenant attempts.
10. Ghi remediation, test coverage và audit trail.

## 27. Unit tests cho phân loại scope và domain denial

Một test tốt phải xác định **đúng nguyên nhân từ chối**. Chỉ assert HTTP status 403 chưa đủ: 403 có thể do CSRF, WAF, endpoint scope hoặc quyền sở hữu dữ liệu.

### 27.1. Kiểm exact scope match

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.junit.jupiter.api.Assertions.*;

class OrdersPermissionTest {

    static boolean hasScope(
            List<? extends GrantedAuthority> authorities,
            String requiredScope) {
        String expected = "SCOPE_" + requiredScope;
        return authorities.stream()
            .anyMatch(a -> expected.equals(a.getAuthority()));
    }

    @Test
    void readScopeDoesNotIncludeCancel() {
        var authorities = List.of(
            new SimpleGrantedAuthority("SCOPE_orders:read"));

        assertTrue(hasScope(authorities, "orders:read"));
        assertFalse(hasScope(authorities, "orders:cancel"));
    }

    @Test
    void similarScopeDoesNotMatch() {
        var authorities = List.of(
            new SimpleGrantedAuthority("SCOPE_orders:cancel-other"));

        assertFalse(hasScope(authorities, "orders:cancel"));
    }
}
~~~

Test local predicate chưa xác minh AS token, chỉ chứng minh không dùng startsWith/contains để cấp quyền quá rộng.

### 27.2. Test domain authorization riêng

Tạo verified actor Alpha có SCOPE_orders:read, nhưng object thuộc Beta. Assert không trả Beta object, không có side effect và domain refusal dùng 403/404 theo policy, không nhầm với token invalid.

### 27.3. Các nhánh cần tách

~~~text
Token valid, aud=orders-api, scope=orders:read.

POST cancel:
  Missing orders:cancel -> MISSING_REQUIRED_SCOPE.

GET tenant beta:
  Token tenant alpha -> TENANT_NOT_ALLOWED.

GET tenant alpha, order owned by user-99:
  Caller user-42 -> OBJECT_NOT_OWNED.

AS active=false:
  INVALID_ACCESS_TOKEN, not domain denial.

AS timeout:
  VALIDATION_UNAVAILABLE, not missing scope.
~~~

### 27.4. Mock principal có thể che lỗi

Nếu mọi fixture mặc định ROLE_ADMIN, một HTTP route thiếu policy vẫn pass tests. Kiểm theo nguyên tắc **least privilege fixtures** và đầy đủ negative cases.

## 28. MockMvc: phân biệt 401, 403 thiếu scope và 403 CSRF

Spring Security Test có helper **opaqueToken()** để tạo Authentication cho unit-style authorization tests. Helper này **không tự gọi** OpaqueTokenIntrospector hoặc AS.

### 28.1. Không có Bearer token

~~~java
mvc.perform(get("/orders/123"))
    .andExpect(status().isUnauthorized());
~~~

Kết quả giả định route được bảo vệ và Spring SecurityFilterChain được gắn đúng.

### 28.2. Read-only không được cancel

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());
~~~

**.with(csrf()) rất quan trọng nếu CSRF đang bật.** Nếu bỏ nó, bạn có thể thấy 403 **vì CSRF**, không phải do thiếu SCOPE_orders:cancel.

### 28.3. Đủ scope chưa bảo đảm 200

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:cancel"))))
    .andExpect(status().is2xxSuccessful());
~~~

Điều kiện: controller/fixtures thực sự cho phép hủy. Nếu order không thuộc caller hoặc đã canceled, domain policy vẫn có thể deny hoặc trả 409.

### 28.4. Scope đúng nhưng tenant sai

~~~text
Token: tenant=alpha; scope=orders:read.
Request: GET /tenants/beta/orders/987.
Expected: 403 or concealment 404.
Never return beta data.
~~~

Test phải tạo principal attributes/tenant context tương đương AS contract, không chỉ gắn authority rồi nghĩ tenant check đã chạy.

### 28.5. Test riêng 403 do CSRF

Giữ principal có đủ scope, nhưng bỏ csrf() trong test cho Servlet app bật CSRF với unsafe method. Khi thấy 403, kiểm CSRF failure reason. Không quy mọi 403 trong Post tests thành thiếu scope.

### 28.6. Challenge và body cần đúng semantics

Ở đường Bearer thiếu scope, test header có thể chứa **error="insufficient_scope"** nếu handler tương ứng được cấu hình. Ở domain concealment 404, không phát challenge báo thiếu scope. Behavior chính xác phụ thuộc Spring version/custom handlers.

## 29. Integration test bằng raw Authorization header

Muốn kiểm token extraction và OpaqueTokenIntrospector, **không dùng opaqueToken() helper làm bằng chứng duy nhất**. Hãy gửi header thật qua SecurityFilterChain trong test.

### 29.1. MockMvc request minh họa

~~~java
mvc.perform(get("/orders/123")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_READ_TOKEN"))
    .andExpect(status().isOk());
~~~

Test context phải có OpaqueTokenIntrospector test delegate hoặc AS HTTP stub cho synthetic token. Controller và object authorization fixture cần cho phép GET; không mặc định 200 khi domain policy deny.

### 29.2. Bộ fixtures cần test

~~~text
TEST_READ:
  active=true, aud=orders-api, scope=orders:read, exp=future
  -> GET allowed if domain allows
  -> POST cancel 403 insufficient_scope

TEST_CANCEL:
  active=true, aud=orders-api, scope=orders:cancel, exp=future
  -> POST cancel allowed if domain allows

TEST_INACTIVE:
  active=false
  -> 401 invalid_token

TEST_OTHER_AUD:
  active=true, aud=payments-api
  -> Reject as credential unusable for orders-api

TEST_EXPIRED:
  active=true, exp=now/past
  -> Reject, not insufficient_scope

TEST_AS_TIMEOUT:
  No authoritative response
  -> Fail closed; no trusted principal
~~~

### 29.3. Stub introspector khác AS integration

Test dùng fake delegate kiểm Spring bean/filter wiring, nhưng chưa chứng minh HTTP TLS, AS caller authentication, timeout, active=false JSON parsing hoặc claim conversions. Cần AS HTTP stub/staging tests riêng.

### 29.4. Nhiều security chains

Nếu Spring có nhiều SecurityFilterChains, một request có thể match chain không sử dụng custom introspector hoặc không có scope guard. Test raw header ở mọi external route nhạy cảm, có cả wrong-scope và wrong-audience cases.

### 29.5. Không đưa security test doubles vào production

Một mock introspector always-active có thể là authentication bypass nếu profile test bị bật ở runtime. Có kiểm soát config/build và negative tests bảo đảm production không khởi tạo fake bean.

## 30. AS HTTP integration và kiểm thử phân loại lỗi

Để phân biệt 401/403 thật sự, test các HTTP responses của AS:

| Introspection outcome | RS expected handling |
|---|---|
| 200 active=true, read-only, correct aud/exp | GET allowed; cancel denied 403 |
| 200 active=true, cancel scope, correct aud/exp | Cancel allowed if domain policy permits |
| 200 active=false | 401 invalid_token |
| 200 active=true nhưng aud=payments-api | Reject token for orders-api |
| 200 active=true nhưng exp trước now | Reject invalid credential |
| 200 missing required metadata | Fail closed per AS–RS contract |
| 200 malformed scope type | Không tạo authorities giả |
| AS 401 vì RS caller credential sai | RS–AS integration failure, không copy thành Client 401 |
| AS 403 vì RS caller bị từ chối | RS–AS integration failure, không insufficient_scope |
| AS 429/500/503 | Dependency unavailable, fail closed |
| DNS/TLS/timeout/reset | Không tạo principal |
| Revoked token sau positive-cache TTL | Reject theo revocation freshness budget |
| Cache entry quá hạn | Không dùng old principal |

### 30.1. Test timeout ngoài HTTP status

Khi AS timeout, assert:

~~~text
No new authenticated principal.
No controller/domain side effect executed.
No default/fallback user is returned.
No token information is leaked.
No stale cache entry after hard TTL is used.
~~~

Không đủ chỉ thấy HTTP 503; cần bảo đảm đường business không được chạy trong khi thiếu verified state.

### 30.2. Token cache test bằng clock giả

Dùng fake Clock cho exp và cache Ticker nếu implementation hỗ trợ, thay vì sleep dài. Một token revoked có thể được chấp nhận trong positive-cache TTL theo risk budget, nhưng không ngoài TTL.

### 30.3. Tách AS caller 401 với RS 401

AS 401 về RS caller secret là lỗi integration; RS 401 invalid_token về Client là lỗi credential do end-user trình. Hai đường cần metrics, logs và alert riêng; không bao giờ log raw credentials.

## 31. Case study 1: Token đọc được order nhưng không thể hủy

### 31.1. Token của ứng dụng mobile

AS cấp opaque access token với verified metadata:

~~~json
{
  "active": true,
  "client_id": "orders-mobile",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Trong môi trường giả định **now < exp**, token đang hợp lệ để đọc orders.

### 31.2. GET hợp lệ

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer <READ_ACCESS_TOKEN>
~~~

RS introspect, kiểm audience/expiration rồi yêu cầu SCOPE_orders:read. Nếu order thuộc caller/tenant và business rule cho phép, có thể trả 200.

### 31.3. POST bị scope guard từ chối

~~~http
POST /orders/123/cancel HTTP/1.1
Authorization: Bearer <READ_ACCESS_TOKEN>
Content-Type: application/json

{"reason":"duplicate"}
~~~

Route yêu cầu SCOPE_orders:cancel. Principal chỉ có SCOPE_orders:read:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

### 31.4. Client không nên làm gì?

- Không đổi scope bằng JavaScript rồi cho rằng AS đã cấp.
- Không retry POST cùng token vô hạn.
- Không refresh token liên tục vì 403.
- Không chuyển token sang query string để bypass filter.
- Không xin mọi scopes nhạy cảm nếu AS policy không cho phép.

### 31.5. Cách khắc phục đúng

Nếu quyền cancel được cấp qua consent/admin approval, Client cần đi qua OAuth grant flow được AS hỗ trợ. **AS** kiểm registration/user permissions và phát token có scope phù hợp. RS vẫn phải kiểm ownership/business state của Order 123.

### 31.6. Bài học

**403 insufficient_scope** là tín hiệu token có hiệu lực nhưng **không đủ quyền OAuth cho request**. Việc xin được scope chưa phải bảo đảm mọi order đều được cancel.

## 32. Case study 2: Token hợp lệ nhưng dùng tại sai tenant

### 32.1. Bối cảnh

Token verified của Alpha:

~~~json
{
  "active": true,
  "sub": "user-42",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Client thử:

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <ALPHA_ACCESS_TOKEN>
~~~

### 32.2. AS có thể vẫn trả active=true

Introspection trả lời token còn active. Nó không nhất thiết biết object 987 thuộc Beta hay application-level tenant authorization.

### 32.3. Vì sao không trả insufficient_scope?

Token đã có orders:read. Lỗi thực là **verified tenant alpha không được truy cập resource tenant beta**. Nếu response bảo rằng thiếu orders:read, Client có thể tìm cách xin scope không liên quan.

### 32.4. Domain kiểm cả path và row

~~~text
verified tenant = alpha
requested tenant = beta
=> deny

Nếu requested tenant = alpha
nhưng Order 987 row.tenant = beta
=> tenant-filtered lookup denies.

Nếu row.tenant = alpha
nhưng owner khác và policy hạn chế
=> object-level authorization denies.
~~~

### 32.5. Chọn external 403 hay 404?

Nếu API muốn Client biết rõ không đủ quyền tenant, chọn 403 với body trung tính. Nếu muốn che tồn tại object Beta, chọn 404 nhất quán. Trong cả hai trường hợp, ghi audit event an toàn và tuyệt đối không trả Beta data.

### 32.6. Bài học

**Cấp quyền đọc theo scope và cấp quyền trên object là hai lớp khác nhau**. Không dùng sự hợp lệ của access token để bỏ qua BOLA protection.

## 33. Case study 3: AS timeout bị map nhầm thành 403

### 33.1. Bối cảnh

Giờ cao điểm, AS introspection latency tăng từ 50 ms lên 5 giây. RS có HTTP timeout và bulkhead. Một số Client dùng tokens chưa nằm trong verified cache.

~~~text
Client -> orders-api: Bearer T
orders-api -> AS: introspection
AS -> orders-api: timeout
~~~

### 33.2. Anti-pattern

~~~java
try {
    return delegate.introspect(rawToken);
} catch (RuntimeException error) {
    throw new AccessDeniedException("No permission");
}
~~~

AS outage bị biến thành authorization denied; một handler có thể xuất 403, khiến Client hiểu nhầm thiếu scope và alerts không phản ánh AS outage.

### 33.3. Bypass nguy hiểm hơn

Nếu code trả DefaultOAuth2AuthenticatedPrincipal của một user/tenant đã cache trước đó, token chưa xác minh có thể được coi là authenticated. Đây là **authentication bypass**, không phải tính chịu lỗi.

### 33.4. Phương án đúng

- Propagate AS dependency failures với exception taxonomy phù hợp.
- Không tạo principal từ token chưa được xác minh.
- Chỉ dùng verified positive cache entries **chưa hết hard TTL** nếu policy cho phép.
- Không gia hạn stale entries khi AS timeout.
- HTTP 503 có thể phù hợp theo API contract nếu custom security handler đã được cấu hình/test.
- Không dùng Bearer insufficient_scope challenge cho AS outage.
- Có alert AS latency, HTTP errors, caller credential failures, bulkhead rejects, cache misses.

### 33.5. Regression test

Giả lập AS timeout; assert controller/domain side effect **không chạy**. Response không báo scope thiếu giả. Logs không có token/RS secret. Nếu cache hết TTL, không còn authenticated principal. Khi AS hồi phục, expired/revoked tokens được xử lý đúng.

### 33.6. Bài học

**403 phải phản ánh một quyết định từ chối hợp lệ**, không phải một nhãn chung cho mọi lỗi khi xác minh opaque token.

## 34. Anti-patterns: các cách dùng 403 sai và rủi ro

| Anti-pattern | Hậu quả | Cách đúng |
|---|---|---|
| Token inactive → 403 insufficient_scope | Client tưởng thiếu quyền thay vì token sai | 401 invalid_token |
| Token expired → 403 | Refresh/login UX và diagnostics sai | 401 invalid_token |
| Token sai audience → 403 thiếu scope | Che lỗi token dành sai resource | Authentication invalid for RS |
| Token missing → 403 | Không có challenge đúng | 401 Bearer challenge |
| AS timeout → 403 | Giấu outage, refresh/permission confusion | Fail closed, infrastructure error mapping |
| AS 403 cho RS caller → relay nguyên tới Client | Nhầm trust boundary | Xử lý RS–AS integration failure |
| Catch-all → AccessDeniedException | Gộp dependency lỗi và policy deny | Typed errors theo layer |
| AS error → fallback principal | Authentication bypass | Không tạo principal chưa verified |
| active=true → cho mọi endpoint | Privilege escalation | Scope/domain checks |
| Bỏ audience vì token active | Cross-resource token use | Enforce trusted audience |
| Map scope bằng startsWith | Scope gần giống được cấp quyền | Exact match/allowlist |
| orders:read → orders:cancel tự động | Escalation ngoài AS grant | Explicit approved mapping |
| Mọi 403 → insufficient_scope header | Domain/CSRF/WAF bị mô tả sai | Đúng reason hoặc generic domain denial |
| Scope đã có nhưng 403 gợi ý xin lại cùng scope | Client retry/consent loop | Tenant/ownership policy explanation an toàn |
| Trả full permission matrix trong error_description | Tiết lộ cấu trúc quyền | Minimal generic message |
| Trả object owner/tenant khác trong 403 body | Object enumeration/privacy | Generic denial/404 conceal |
| Query order chỉ theo ID | BOLA cross-tenant | Query by verified tenant and ID |
| Tin X-Tenant-ID như permission | Header spoofing | Verified grants + compare target |
| Dùng Client ID làm tenant/scope | Shared Client confusion | Explicit trusted metadata/policy |
| Cache principal theo subject | Quyền của token khác bị dùng | Per-token fingerprint/context |
| Không giới hạn positive cache TTL | Revoked/expired token tiếp tục truy cập | TTL bounded by exp/revoke budget |
| AS outage → gia hạn cache mãi | Fail-open bằng stale validation | No extension after hard TTL |
| CSRF 403 bị chẩn đoán scope | Sửa sai layer, endpoint vẫn lỗi | CSRF-specific tests/telemetry |
| CORS/Gateway 403 bị chẩn đoán Spring token | Debug sai component | Source-aware request traces |
| Bỏ CSRF test khi kiểm POST scope | Test pass với lý do sai | With csrf() hoặc config chính xác |
| Chỉ MockMvc opaqueToken() rồi nói đã test AS | Không test introspection path | Raw Bearer header + HTTP AS stub |
| Mọi 403 làm Client refresh token | Refresh storm | Handle insufficient_scope vs domain |
| HTTP cache 403 không có context đúng | Wrong user gets cached deny/allow | No-store/context-safe response cache |
| Log raw Authorization/AS body | Credential leak | Redaction và structured metadata |
| DPoP proof lỗi → insufficient_scope | Sai sender possession semantics | Proof-specific auth failure |
| ROLE_ADMIN từ untrusted claim/header | Privilege escalation | Verified authority mapping |
| Không có negative tests cho methods khác | Route bypass hoặc 403 sai | Full method/route matrix |

### 34.1. Nhận biết lỗi semantics hay lỗi authorization

Nếu token read-only thực hiện được cancel: **authorization security bug**. Nếu cancel bị chặn nhưng response báo 401 expired thay vì 403 thiếu quyền: **error semantics bug**. Cả hai đều cần sửa, nhưng mức độ ảnh hưởng khác nhau.

### 34.2. Đừng chỉ tối ưu thông báo người dùng

Một API có thể trả lời đẹp và chính xác mã 403 nhưng vẫn cho phép side effect bất hợp pháp qua background worker hoặc route khác. Kiểm phải bao phủ **business state và data access**, không chỉ response status/body.

## 35. Ma trận kiểm thử HTTP 403 và các status liên quan

| Tình huống | Kết quả phải xác nhận |
|---|---|
| Protected GET thiếu token | 401 + Bearer challenge |
| Có raw token nhưng inactive | 401 invalid_token |
| Token đã revoke | 401 sau khi freshness budget/invalidation có hiệu lực |
| Token expired, now >= exp | Không accepted; thường 401 invalid_token |
| Token signature/format không liên quan với opaque contract | Không tạo principal từ dữ liệu tự suy |
| Bearer request malformed theo RFC 6750 | invalid_request/400 khi áp dụng |
| Truyền token nhiều phương thức không được phép cùng lúc | Reject invalid_request theo contract |
| Active token, aud=orders-api, scope orders:read, GET | Có thể pass HTTP scope |
| Active token, chỉ orders:read, POST cancel | 403 insufficient_scope |
| Active token, orders:cancel, POST cancel | Pass scope, vẫn kiểm domain |
| Active token thiếu SCOPE_orders:cancel | Không được tạo quyền thay |
| Scope orders:cancel-other | Không match orders:cancel |
| Scope uppercase/lowercase khác | Exact match theo contract |
| Multiple required scopes | Không dùng OR sai thay AND |
| AS active=true nhưng aud=payments-api | Reject as invalid for orders-api |
| AS active=true nhưng token class refresh | Không accept như access token |
| AS metadata thiếu required exp | Fail closed theo AS–RS contract |
| AS metadata thiếu scope | Không tự cấp default admin scopes |
| Token có right scope nhưng sai tenant | 403 hoặc 404; không return data |
| Token đúng tenant nhưng row thuộc tenant khác | Query/filter deny |
| Token đúng scope/tenant nhưng không phải owner | 403/404 domain policy |
| Token đúng scope nhưng account bị suspend | Deny theo current policy/freshness |
| User admin ở Alpha truy cập Beta | Không tự có admin rights Beta |
| Role from untrusted HTTP header | Không cấp authority |
| OAuth Client saas-web shared nhiều tenants | Không suy tenant từ client_id |
| 403 insufficient_scope | WWW-Authenticate Bearer error phù hợp khi handler sử dụng |
| 403 domain denial | Không gợi ý xin lại scope đã đủ |
| 403 resource concealment policy | Có thể map sang 404 |
| 404 concealment | Không rò object existence trong body |
| HTTP 403 from WAF | Không chẩn đoán là Spring scope |
| HTTP 403 from CSRF | Không chẩn đoán là OAuth insufficient_scope |
| Browser CORS preflight failed | Kiểm đúng Gateway/CORS boundary |
| POST MockMvc thiếu csrf() khi CSRF bật | Test biết đó là CSRF denial |
| POST MockMvc có csrf(), thiếu scope | Test đúng scope denial |
| GET MockMvc opaqueToken() helper | Chỉ kiểm authorization fake principal |
| Raw Authorization header | Gọi thực security filter/introspector bean |
| OpaqueTokenIntrospector sai bean | Integration test phát hiện |
| AS active=false qua HTTP stub | 401 invalid_token tại RS |
| AS caller HTTP 401 | Không copy thành user invalid_token vô căn cứ |
| AS caller HTTP 403 | Không copy thành user insufficient_scope |
| AS HTTP 500 | Fail closed, infrastructure failure |
| AS HTTP 429 | Bounded load/retry policy, không thiếu scope |
| AS TLS hostname/cert invalid | Không tin response |
| AS introspection timeout | Không tạo principal, không 403 scope giả |
| Bulkhead full | Validation unavailable, không tạo principal |
| AS outage có verified cache entry còn TTL | Chỉ dùng theo accepted freshness policy |
| AS outage cache entry hết TTL | Fail closed |
| Cache principal theo user subject | Security test phát hiện privilege bleed |
| Cached principal còn scope sau revocation | Lag không vượt budget |
| Policy scope thay đổi | Cache version/invalidation được áp |
| DPoP proof thiếu/sai | Reject theo sender-proof policy |
| mTLS-bound token sai certificate | Reject |
| HTTP response Problem Details 403 | Status/body/challenge nhất quán |
| 403 error_description tiết lộ tenant/owner | Security test fail |
| Logs có raw Bearer token/RS secret | Security test fail |
| Client tự refresh vô hạn trên 403 | Retry-loop test phát hiện |
| Unknown HTTP method/path | Không bypass authorization |
| Multiple SecurityFilterChains | Mỗi protected path dùng đúng chain |
| Domain 403/404 | Business side effects không xảy ra |
| 401 invalid_token response | Không có successful authenticated principal |
| 403 insufficient_scope response | Caller không được thực hiện action |
| 503 authentication unavailable | Không có trusted principal mới, không side effect |

### 35.1. Ba tầng test độc lập

~~~text
UNIT:
  Exact SCOPE_ matching, denied reason classification,
  tenant/object ownership, role mapping, Clock boundaries.

SPRING INTEGRATION:
  SecurityFilterChain, raw Authorization header,
  BearerTokenAccessDeniedHandler/entry point,
  POST with CSRF context and method security,
  domain 403/404 and response headers.

AS / INFRA INTEGRATION:
  Real/mock HTTP introspection active=true/false,
  AS caller credential/TLS/timeout/500,
  cache revocation lag, Gateway/WAF/CORS,
  DPoP/mTLS proof validation, multi-replica behavior.
~~~

### 35.2. Test code phải chứng minh deny source

Chỉ thấy status().isForbidden() chưa đủ. Kiểm logs/metrics reason trong test scope, xác nhận CSRF filter không chặn trước; với domain denial kiểm object thực sự không trả và operation không mutate database.

### 35.3. Không dùng live tokens

Dùng synthetic tokens hoặc staging AS, không đưa production credentials, bearer tokens hoặc private keys vào test code, CI logs hay screenshots.

## 36. Checklist triển khai 403 Forbidden an toàn

### 36.1. RFC semantics

- [ ] Phân biệt 400 invalid_request, 401 invalid_token, 403 insufficient_scope.
- [ ] Khi không có Bearer token, trả authentication challenge phù hợp.
- [ ] Inactive/expired/revoked token không bị gắn nhãn scope thiếu.
- [ ] Wrong audience không được coi là token có thể authorize.
- [ ] 403 insufficient_scope chỉ phát khi thực sự thiếu đặc quyền OAuth.
- [ ] Domain 403/404 không tự giả scope trong WWW-Authenticate.
- [ ] Header và Problem Details body nói nhất quán.
- [ ] Error descriptions không lộ internal policy hoặc user data.
- [ ] Có chính sách 403 vs concealment 404 cho protected objects.
- [ ] Không dùng 403 làm catch-all cho lỗi hệ thống.

### 36.2. Authentication và opaque introspection

- [ ] RS dùng trusted OpaqueTokenIntrospector/AS endpoint.
- [ ] AS introspection caller credentials/TLS được bảo vệ.
- [ ] AS active=false dẫn tới không authenticated principal.
- [ ] Token class được ràng buộc là access token.
- [ ] aud và exp được kiểm theo contract.
- [ ] Không dùng token_type_hint làm bằng chứng token type.
- [ ] AS HTTP 401/403 được phân loại RS–AS failure.
- [ ] AS timeout/5xx không bị map thành thiếu scope.
- [ ] Không tạo fallback principal khi AS outage.
- [ ] Positive cache TTL không vượt exp/revocation budget.
- [ ] DPoP/mTLS sender constraints được kiểm theo request.

### 36.3. Authorization

- [ ] SCOPE_ authorities được ánh xạ từ verified metadata.
- [ ] Required scopes dùng exact match/allowlist.
- [ ] POST/PUT/PATCH/DELETE methods có policy thích hợp.
- [ ] @EnableMethodSecurity có mặt nếu dùng @PreAuthorize.
- [ ] Method-security self-invocation/proxy pitfalls được test.
- [ ] Tenant target so với verified tenant grants.
- [ ] Database query bị giới hạn bởi tenant và object ID.
- [ ] Object owner/relationship/business permissions được kiểm.
- [ ] Admin role không tự áp lên tenants khác.
- [ ] Shared Client không bị nhầm với tenant identity.

### 36.4. Spring error handling

- [ ] BearerTokenAuthenticationEntryPoint được cấu hình đúng.
- [ ] BearerTokenAccessDeniedHandler hoặc custom handler đã được test.
- [ ] Missing scope từ authenticated bearer principal tạo denied response.
- [ ] Domain errors được phân loại, không lẫn insufficient_scope.
- [ ] CSRF/CORS policy phù hợp với browser/token transport.
- [ ] Multiple SecurityFilterChains không để bypass/403 sai route.
- [ ] MockMvc test dùng csrf() khi cần tránh false positives.
- [ ] Có raw Authorization integration tests gọi introspector thật/stub.
- [ ] AS outage status mapping được test từ HTTP filter boundary.
- [ ] Cache-Control/no-store phù hợp cho responses nhạy cảm.

### 36.5. Client, vận hành và giám sát

- [ ] Client không tự refresh token vô hạn khi nhận 403.
- [ ] Permission/consent escalation phải qua AS policy, không sửa Client claim.
- [ ] 429/503 retries bounded và phù hợp business idempotency.
- [ ] Metrics phân biệt 403 reasons, 401 invalid, AS unavailable.
- [ ] Gateway/WAF/CSRF deny source có tracing an toàn.
- [ ] Không log raw token, Client secret, DPoP proof.
- [ ] Có runbook điều tra 403 spike sau policy deploy.
- [ ] Có negative tests cho token read-only, wrong tenant, owner mismatch.
- [ ] Có chaos test AS timeout và cache freshness.
- [ ] Đối chiếu Javadoc và Spring Security version/BOM thực tế.

## 37. Câu hỏi tự kiểm tra và bài tập

### 37.1. Câu hỏi lý thuyết

1. HTTP 403 Forbidden nghĩa là gì theo RFC 9110?
2. Một HTTP 403 có chứng minh caller đã authenticated không?
3. RFC 6750 insufficient_scope được áp trong trường hợp nào?
4. RFC 6750 khuyến nghị status nào cho insufficient_scope?
5. Tại sao token active=true vẫn có thể gặp 403?
6. Missing token nên thường trả 401 hay 403?
7. Token expired/revoked thường trả status và error code gì?
8. Token active nhưng sai audience nên xử lý thế nào?
9. Phân biệt invalid_scope của AS với insufficient_scope của RS?
10. Khi nào dùng WWW-Authenticate scope attribute, có bắt buộc không?
11. Vì sao một 403 domain denial không nhất thiết có Bearer challenge?
12. Khi nào 404 được phép thay 403 để che sự tồn tại object?
13. Vì sao scope orders:read không cho phép cancel order?
14. Scope orders:cancel-other có được match orders:cancel không?
15. Vì sao client_id không mặc định xác định tenant?
16. Tenant từ URL có phải verified grant không?
17. Domain query theo orderId mà không lọc tenant có lỗ hổng nào?
18. AS introspection active=false khác HTTP 403 insufficient_scope ra sao?
19. AS trả HTTP 403 cho RS caller có nghĩa user thiếu scope không?
20. AS timeout có chứng minh access token invalid hoặc thiếu quyền không?
21. Khi nào verified cache entry có thể dùng trong AS outage?
22. Cache hit có được bỏ qua exp và revocation budget không?
23. DPoP proof không hợp lệ có phải thiếu OAuth scope không?
24. Spring BearerTokenAuthenticationEntryPoint và AccessDeniedHandler khác nhau thế nào?
25. Vì sao AccessDeniedException có thể không biểu đạt đủ reason?
26. @PreAuthorize cần điều kiện cấu hình nào để hoạt động?
27. Vì sao MockMvc opaqueToken() không chứng minh AS introspection?
28. POST request thiếu CSRF có thể làm test 403 sai như thế nào?
29. Client có nên refresh token vô hạn sau insufficient_scope không?
30. RFC 9457 Problem Details giúp chuẩn hóa gì?
31. Vì sao error_description không nên chứa tenant owner?
32. Cần metrics nào để phân biệt spike 403 do policy với AS outage?
33. Vì sao response 403 đúng status vẫn có thể có security bug?
34. Những tests nào phát hiện misconfigured SecurityFilterChain?
35. Tại sao không tự cấp SCOPE_ authority từ HTTP X-Scope?

### 37.2. Bài tập 1 — chọn status đúng

Cho các tình huống:

~~~text
A. Token inactive.
B. Token active, aud=orders-api, scope=orders:read,
   request POST /orders/123/cancel requires orders:cancel.
C. Token active, same read scope, but Order 987 belongs Beta.
D. AS introspection timeout.
E. Gateway WAF denies request before orders-api.
F. Client sends no token.
G. Token valid for payments-api used against orders-api.
H. Client exceeds API rate quota.
~~~

Hãy gán **status và tầng xử lý**; nêu khi nào có Bearer challenge, khi nào dùng 404 concealment và vì sao D không phải insufficient_scope.

**Gợi ý:** A thường 401 invalid_token; B 403 insufficient_scope; C 403/404 domain deny; D fail closed với infrastructure-error policy; E do WAF; F 401 challenge; G token unusable cho Resource API; H thường 429.

### 37.3. Bài tập 2 — tìm lỗi bảo mật

~~~java
@GetMapping("/tenants/{tenant}/orders/{orderId}")
Order read(
        @PathVariable String tenant,
        @PathVariable long orderId,
        Authentication auth) {

    if (auth.getAuthorities().stream().anyMatch(
        x -> x.getAuthority().equals("SCOPE_orders:read"))) {
        return repository.findById(orderId).orElseThrow();
    }
    throw new AccessDeniedException("No scope");
}
~~~

Nêu ít nhất ba lỗi:

- Không đối chiếu verified tenant với requested tenant.
- Không query row theo tenant.
- Không kiểm actor ownership.
- Không kiểm metadata token class/audience nếu security pipeline thiếu bước đó.
- Nếu domain failure bị ném như generic AccessDeniedException, response có thể nói insufficient_scope sai.

Sửa bằng verified tenant context + tenant-filtered query + domain owner policy, giữ HTTP scope guard riêng.

### 37.4. Bài tập 3 — sửa lỗi AS timeout

~~~java
try {
    return introspector.introspect(rawToken);
} catch (Exception e) {
    throw new AccessDeniedException("Not allowed");
}
~~~

Hãy đề xuất exception taxonomy cho invalid token, missing scope và AS unavailable; không trả fallback principal. Viết integration tests chứng minh timeout **không** trở thành 403 insufficient_scope và controller không chạy.

### 37.5. Bài tập 4 — thiết kế frontend

Thiết kế Client flow khi nhận:

~~~text
401 invalid_token
403 insufficient_scope
403 domain forbidden
404 concealed resource
429 rate limited
503 authentication unavailable
~~~

Phân biệt login/refresh, request authorization/admin approval, thông báo generic denial, không enumerate object, retries bounded/backoff và idempotency. Đưa giới hạn số attempts để tránh retry storm.

### 37.6. Bài tập 5 — kiểm API route và response

Tạo ba tokens:

~~~text
T1: active, orders:read, aud=orders-api
T2: active, orders:cancel, aud=orders-api
T3: inactive, orders:cancel, aud=orders-api
~~~

Kiểm GET /orders/123, POST /orders/123/cancel và GET /tenants/beta/orders/987 với tenant Alpha. Với mỗi request ghi: **authentication result, HTTP scope check, domain check, final status/challenge**. Thêm một thử nghiệm CSRF (nếu bật) và một thử nghiệm AS timeout.

**Ghi nhớ:** **403 Forbidden là sự từ chối thực hiện yêu cầu**, không đồng nghĩa access token hết hạn. Với **OAuth 2.0 Bearer**, lỗi **insufficient_scope** được dùng khi token đã có cơ sở xác minh nhưng không mang đặc quyền đủ cho resource/action; RFC 6750 khuyến nghị HTTP 403 và có thể kèm Bearer WWW-Authenticate. Với tenant/owner/business denial, 403 hoặc 404 concealment có thể phù hợp nhưng không tự gắn nhãn thiếu scope. **Token inactive/revoked/expired thường thuộc 401 invalid_token**, còn AS introspection timeout là **validation unavailable**, không phải 403 hay bằng chứng token valid. Trong Spring Security, phải kiểm đúng filter chain, scope authorities, method security, domain queries, challenge và exception handling, rồi xác nhận bằng unit + raw-header + AS HTTP integration tests.

## Tài liệu tham khảo và tiêu chuẩn

- [RFC 9110 — HTTP Semantics, 403 Forbidden](https://www.rfc-editor.org/rfc/rfc9110#section-15.5.4): HTTP 403 và khả năng che resource bằng 404.
- [RFC 9110 — HTTP Semantics, 401 Unauthorized](https://www.rfc-editor.org/rfc/rfc9110#section-15.5.2): WWW-Authenticate và authentication challenge.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer scheme, WWW-Authenticate, invalid_token và insufficient_scope.
- [RFC 6750 §3.1 — Error Codes](https://www.rfc-editor.org/rfc/rfc6750#section-3.1): invalid_request, invalid_token, insufficient_scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope, aud, exp, Client credentials và introspection semantics.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth Clients, AS, RS, access tokens và grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke tokens/grants.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scope access token theo target resource.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): per-request proof, replay và token binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): access token sender binding qua certificate.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): chuẩn response lỗi HTTP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security recommendations.
- [Spring Security — Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection và scopes/authorities.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): contract introspect(String).
- [Spring Security — BearerTokenAuthenticationEntryPoint API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html): authentication challenge.
- [Spring Security — BearerTokenAccessDeniedHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html): Bearer access denial handling.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @PreAuthorize và @EnableMethodSecurity.
- [Spring Security — OAuth 2.0 MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): opaqueToken() test helper.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): BOLA/access control.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, object-level authorization.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): thông báo lỗi không rò thông tin.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): xử lý credentials và metadata nhạy cảm trong logs.

**Lưu ý phiên bản và phạm vi:** Code Java/Spring Security được minh họa cho các phiên bản hiện đại; API constructors, Bearer handlers, security matcher behavior, method security và exception mapping có thể thay đổi theo Spring Security/BOM. Phải kiểm Javadoc đúng dependency version, kiểm response HTTP thực tế qua SecurityFilterChain/AS stub và kiểm quyền trên dữ liệu trước production. Đây là bài Knowledge được soạn ở **STEP 4**, chưa thực hiện vòng Content QA/refactor chuyên môn của STEP 6.
