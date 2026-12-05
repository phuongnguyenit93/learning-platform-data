# Tên principal trong Spring Security: xác định đúng chủ thể của opaque access token OAuth 2.0

## 1. Một access token hợp lệ đại diện cho ai?

Giả sử Client gọi một API bằng opaque access token:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_A17
Accept: application/json
```

Resource Server (RS) viết bằng **Spring Boot / Spring Security** nhận chuỗi token trên. Token có thể chỉ là một chuỗi ngẫu nhiên khó đoán; nó không chứa sẵn tên, email hoặc ID để RS đọc bằng cách giải mã. RS xác minh trạng thái token với **Authorization Server (AS)** qua **token introspection RFC 7662** rồi tạo một **authenticated principal** để code nghiệp vụ kiểm quyền.

Trong code Spring, người phát triển thường thấy:

```java
String name = authentication.getName();
```

Nhưng `name` này là gì?

- Có phải họ và tên thật của người dùng?
- Có phải email?
- Có phải Client ID?
- Có phải `sub` của OAuth token introspection?
- Nếu hai issuer cùng trả `sub="123"`, có phải cùng một người?
- Nếu token thuộc **client credentials grant** và không có người dùng cuối thì tên principal là gì?

Nếu không trả lời đúng, hệ thống có thể mắc lỗi **cross-tenant identity mix-up**, phân quyền nhầm chủ sở hữu đơn hàng, lộ danh tính qua log hoặc nhầm **Client** thành **Resource Owner**.

Bài **“Tên principal”** thuộc chương **Principal và authority** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, tập trung hiểu **cách tên principal được xây dựng và sử dụng** khi Spring Security xác minh opaque access token. Trong ngữ cảnh rộng hơn, module giải thích sự khác biệt opaque/JWT, introspection, scope, audience, thời hạn, thu hồi, cache và khả năng chịu lỗi. Các cơ chế này **xác định một token có đáng tin và đủ quyền hay không**, còn tên principal chỉ là một phần của **mô hình nhận dạng**.

> **Nguyên tắc:** **Tên principal không phải bản thân access token, không phải mặc định là email và không phải bằng chứng đủ để cấp quyền.** Phải biết **nguồn phát tên, namespace, loại chủ thể, tính ổn định và hợp đồng AS–RS**, sau đó kết hợp với issuer, audience, scope và quyền trên đối tượng.

## 2. Những khái niệm phải phân biệt trước khi đặt tên

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Principal** | Chủ thể đã được xác định trong một ngữ cảnh xác thực | User, service principal hoặc tài khoản workload |
| **Tên principal** | Chuỗi tên đại diện principal qua API như `getName()` | `orders-user-7c2` |
| **Subject (`sub`)** | Định danh subject trong metadata/token profile | `user-42` hoặc `orders-sub-7c2` |
| **Username** | Tên tài khoản/định danh đăng nhập do hệ thống quản lý | `alice` hoặc địa chỉ email |
| **Display name** | Tên hiển thị cho giao diện người dùng | `Nguyễn A` |
| **OAuth Client (`client_id`)** | Ứng dụng được AS đăng ký và cấp token | `orders-mobile` |
| **Issuer (`iss`)** | Nguồn phát hành/trust domain của token | `https://auth.example.test` |
| **Audience (`aud`)** | Resource/API mà token hướng tới | `https://orders-api.example.test` |
| **Authority** | Quyền Spring gắn cho Authentication | `SCOPE_orders.read` |
| **Identity key nghiệp vụ** | Khóa đối chiếu principal với bản ghi | `(issuer, tenant, subjectRef)` |

Các giá trị này có thể có liên hệ, **không được tự coi là đồng nhất**. Đặc biệt:

- `getName()` có thể trả một **subject ID ổn định**, không phải chuỗi dễ đọc cho UI.
- `client_id` không mặc nhiên là tên người dùng cuối.
- `scope`/`GrantedAuthority` nói về **quyền**, không mô tả danh tính.
- `sub` giống nhau giữa hai issuer **không chứng minh cùng một người**.

**Từ “principal” trong Spring là khái niệm bảo mật chung.** Trong một số loại Authentication, principal có thể là `UserDetails`, `Jwt` hoặc đối tượng khác. Bài này chủ yếu nói về **opaque token Resource Server**, nơi principal thường là **`OAuth2AuthenticatedPrincipal`**.

## 3. Tên principal bắt nguồn từ đâu trong mô hình opaque token?

Một luồng phổ biến:

```mermaid
flowchart TD
    C[OAuth Client gửi Bearer opaque token] --> F[Spring BearerTokenAuthenticationFilter]
    F --> M[AuthenticationManager / OpaqueTokenAuthenticationProvider]
    M --> I[OpaqueTokenIntrospector]
    I -->|RFC 7662 introspection đã xác thực| A[Authorization Server]
    A -->|active, sub, client_id, iss, aud, scope, exp| I
    I --> P[OAuth2AuthenticatedPrincipal]
    P --> T[BearerTokenAuthentication]
    T --> S[SecurityContext]
    S --> Z[Scope và object authorization]
```

Các bước cần nhớ:

1. **`BearerTokenResolver`** lấy raw token từ request; nó **không đọc tên chủ thể từ token string**.
2. **`OpaqueTokenIntrospector`** xác minh token theo AS và nhận **metadata đáng tin trong hợp đồng AS–RS**.
3. Spring tạo **`OAuth2AuthenticatedPrincipal`** chứa các **attributes** và **authorities** sau xác thực.
4. **`BearerTokenAuthentication`** đóng gói principal và kết quả authentication.
5. Controller/service có thể truy cập **`Authentication.getName()`** hoặc **`OAuth2AuthenticatedPrincipal.getName()`**.

**Điểm quyết định nguồn tên nằm ở bước ánh xạ introspection metadata sang authenticated principal.** Nếu AS trả định danh không ổn định, quá rộng hoặc thiếu namespace, việc gọi `getName()` ở controller không thể tự sửa sai.

## 4. RFC 7662 nói gì về subject, username và Client?

Theo **OAuth 2.0 Token Introspection (RFC 7662)**, một response introspection thành công có trường **`active` bắt buộc**; các trường khác là **tùy chọn theo RFC**, dù có thể bắt buộc trong hợp đồng của hệ thống.

Ví dụ:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "orders-user-7c2",
  "username": "customer42",
  "client_id": "orders-mobile",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "exp": 1893456000
}
```

| Field | Ý nghĩa | Có nên dùng làm tên principal? |
| --- | --- | --- |
| `active` | Trạng thái token trong ngữ cảnh AS/caller | **Không** — không phải định danh |
| `sub` | Subject gắn với token | **Thường phù hợp** nếu hợp đồng định nghĩa namespace và tính ổn định |
| `username` | Tên tài khoản/dễ đọc do AS cung cấp | Chỉ dùng nếu được policy cho phép; thường không nên làm khóa phân quyền |
| `client_id` | OAuth Client nhận/có liên hệ grant | **Không** thay cho user subject của user-bound token |
| `iss` | Issuer/trust domain | Một phần **namespace/trust validation**, không phải tên user |
| `aud` | Audience/resource | Điều kiện RS chấp nhận token, không phải principal name |
| `scope` | Quyền đã cấp | Map thành authorities, **không phải identity** |
| `exp` | Thời hạn token | Validation/cache lifetime, **không phải identity** |

**Không có yêu cầu RFC 7662 rằng mọi token phải có `sub` hoặc `username`.** AS có thể phát token máy-máy không gắn user, hoặc chỉ trả metadata cần cho RS đã được phân quyền. **RS phải quyết định trường nào là bắt buộc theo ứng dụng**, không suy ra “RFC cho phép thiếu” nghĩa mọi endpoint nên tiếp tục cho phép.

## 5. `sub` khác `username`, email và display name như thế nào?

Giả sử user có:

```text
sub          = "orders-user-7c2"
username     = "alice"
email        = "alice@example.test"
display_name = "Alice Nguyễn"
```

Khi user đổi email hoặc tên hiển thị:

```text
sub          = "orders-user-7c2"     (có thể giữ ổn định)
username     = "alice"               (tùy policy)
email        = "new-address@example.test"
display_name = "Alice N."
```

Nếu database dùng **email** làm khóa chủ sở hữu đơn hàng, việc đổi email có thể gây lỗi mapping hoặc làm lộ PII trên nhiều service. Một **subject reference ổn định trong phạm vi phù hợp** thường tốt hơn để kiểm entitlement.

Tuy nhiên **`sub` không mặc nhiên là khóa ổn định vĩnh viễn trên mọi hệ thống**. AS có thể áp dụng pairwise identifier, thay đổi namespace qua migration hoặc chính sách xóa/reissue. Cần hợp đồng về:

- Phạm vi ổn định: **issuer, tenant, resource/sector**.
- Quy tắc đổi/khôi phục ID và nguy cơ tái sử dụng định danh.
- Cách ánh xạ subject sang bản ghi nghiệp vụ.
- Ai có quyền biết định danh toàn cục.
- Thời hạn giữ mapping sau khi user đóng tài khoản.

**Tên hiển thị không phải bằng chứng xác thực**; một chuỗi dùng để chào “Xin chào, Alice” không nên dùng để quyết định có được xem đơn hàng 42 không.

## 6. `Authentication.getName()` và `principal.getName()` có giống nhau?

Trong mô hình Spring Security:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

void inspect(Authentication authentication) {
    String authenticationName = authentication.getName();

    OAuth2AuthenticatedPrincipal principal =
        (OAuth2AuthenticatedPrincipal) authentication.getPrincipal();

    String principalName = principal.getName();
    Object subjectAttribute = principal.getAttribute("sub");
    Object clientIdAttribute = principal.getAttribute("client_id");
}
```

Với **`BearerTokenAuthentication`** phổ biến của opaque Resource Server, `Authentication.getName()` thường phản ánh **`principal.getName()`**, vì Authentication dùng principal đã xác thực. **Nhưng không được suy luận mọi loại Authentication của Spring luôn có cùng principal type hoặc cùng quy tắc đặt tên.**

Ba phép đọc có ý nghĩa khác nhau:

| Cách truy cập | Nó trả gì? | Lưu ý |
| --- | --- | --- |
| `authentication.getName()` | Tên principal theo implementation `Authentication` | Thuận tiện cho log/authorization expression, cần hiểu namespace |
| `((OAuth2AuthenticatedPrincipal) authentication.getPrincipal()).getName()` | Tên do introspector/principal mapping thiết lập | Có thể là `sub` hoặc một tên được custom |
| `principal.getAttribute("sub")` | **Giá trị attribute `sub`** do AS trả, nếu có | Không nhất thiết trùng tên đã custom |

**Không giả định `getName()` luôn bằng `getAttribute("username")`**. Nếu cần một field cụ thể, phải chỉ rõ contract và dùng đúng field đã được xác thực.

## 7. Hành vi mặc định của Spring với `sub`

Trong tích hợp opaque Resource Server phổ biến của **Spring Security 6.x**, `OAuth2AuthenticatedPrincipal` được tạo từ introspection metadata, và **`sub` (nếu AS cung cấp)** thường là nguồn cho **principal name**. Ví dụ:

```json
{
  "active": true,
  "sub": "orders-user-7c2",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"]
}
```

Ứng dụng có thể quan sát:

```text
authentication.getName()           -> "orders-user-7c2"
principal.getName()                -> "orders-user-7c2"
principal.getAttribute("sub")      -> "orders-user-7c2"
principal.getAttribute("scope")    -> metadata scope theo introspector
```

**Không dựa vào fallback name khi `sub` vắng mặt** mà không kiểm đúng phiên bản Spring, implementation introspector và profile AS. Một số lớp có thể chọn field khác hoặc giá trị mặc định; kết quả đó **không tự động là identity phù hợp để cấp quyền**.

Tốt nhất: nếu API cần xác định user, **hợp đồng introspection bắt buộc có subject reference**, và RS **fail closed** khi nó thiếu/không đúng kiểu. Không đặt quy tắc nghiệp vụ dựa trên một fallback undocumented.

## 8. Nếu AS không trả `sub`, phải làm gì?

Ví dụ response token active nhưng không có subject:

```json
{
  "active": true,
  "client_id": "nightly-batch",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.export",
  "exp": 1893456000
}
```

Có ít nhất hai tình huống khác nhau:

**Tình huống A — API user-bound:** `GET /api/orders/mine` cần biết user/tenant để lọc kết quả. Không có `sub` thì **không đủ chứng cứ**, dù `active:true`. RS nên từ chối theo contract; **không tự lấy `username`, `client_id` hoặc User ID trong request body thay thế**.

**Tình huống B — API machine-to-machine:** `nightly-batch` dùng `client_credentials` để xuất báo cáo. Không có Resource Owner người dùng cuối có thể là thiết kế hoàn toàn hợp lệ. Khi đó ứng dụng cần **service identity policy** theo `client_id`/workload identity và scope/audience, chứ không ép mô hình user-bound lên token máy.

Không có phương án đúng chung “thiếu `sub` thì cứ gán `anonymousUser`” hoặc “gán `client_id` cho mọi request”. Hãy phân loại **principal type và grant** trong hợp đồng AS–RS trước.

## 9. Tên principal phải là một định danh có namespace

Một chuỗi `"user-42"` không tự nói đây là user ở đâu:

```text
Issuer A: https://auth-a.example.test
  sub = "user-42"

Issuer B: https://auth-b.example.test
  sub = "user-42"
```

Đây là **hai identity references khác nhau**, trừ khi có **federation/account-linking** được xác minh. Nếu ứng dụng chỉ dùng `authentication.getName()` làm khóa database:

```text
orders.owner_principal_name = "user-42"
```

thì có nguy cơ **trộn chủ thể từ hai issuer**. Một khóa nghiệp vụ an toàn hơn thường cần **issuer + tenant + subject scope** theo hợp đồng:

```text
identityKey = (
  trusted_issuer,
  validated_tenant_namespace,
  resource_scoped_subject
)
```

**Đừng tạo namespace chỉ bằng cách ghép chuỗi không escape delimiter rồi dùng cho phân quyền**. Dùng composite key/structured record hoặc canonical encoding có contract; nếu lưu hash/HMAC thì cũng phải phân tách domain để tránh collision giữa namespace.

## 10. Tenant có vai trò gì trong tên principal?

Trong hệ SaaS, user có thể xuất hiện ở nhiều tổ chức:

```text
Issuer: https://auth.example.test
Tenant A: company-a
  sub = "user-42"
Tenant B: company-b
  sub = "user-42"
```

Cùng `sub` chưa chắc cho phép truy cập cả hai tenant. Có ít nhất hai kiến trúc:

1. **`sub` toàn issuer** gắn một người duy nhất; membership/authorization theo tenant được kiểm **riêng**.
2. **`sub` theo tenant/resource**; cùng một chuỗi ở hai tenant có thể chỉ hai identity references khác nhau.

Do đó cần chỉ rõ **AS identifier namespace contract**. Khi kiểm đơn hàng, RS không thể chỉ so `sub` rồi bỏ tenant policy:

```text
ALLOW read order 42 only if:
  token active AND issuer trusted
  AND aud contains orders-api
  AND scope includes orders.read
  AND principal identity maps to authorized tenant
  AND order 42 belongs to principal / delegated entitlement
```

**Tenant ID lấy từ request path/header do Client khai là dữ liệu đầu vào không đáng tin.** Nó có thể chọn tài nguyên mục tiêu, nhưng phải được đối chiếu với claims/metadata và chính sách nghiệp vụ có thẩm quyền.

## 11. Principal name cho grant `client_credentials`

Trong **OAuth client credentials grant**, principal thường mô tả **Client/workload**, không phải người dùng cuối.

Ví dụ:

```json
{
  "active": true,
  "client_id": "inventory-sync",
  "aud": ["https://inventory-api.example.test"],
  "scope": "inventory.sync",
  "exp": 1893456000
}
```

Không được tự gán:

```text
client_id = "inventory-sync" => user.sub = "inventory-sync"
```

Đúng hơn là một **service principal model** nếu AS–RS contract quy định:

```text
Principal type = SERVICE
Issuer = https://auth.example.test
Client identity = inventory-sync
Granted scopes = inventory.sync
Audience = inventory-api
```

Một AS có thể **định nghĩa `sub` đại diện cho service principal**, hoặc không trả `sub`. Cả hai đều có thể phù hợp theo profile. RS không nên tự đoán token user-bound chỉ vì Spring yêu cầu `Authentication.getName()` có một chuỗi.

Nếu ứng dụng hỗ trợ cả human user và service principal, nên có **phân loại rõ ràng trong model/contract**, tránh kẻ tấn công dùng token của service để truy cập endpoint chỉ dành cho người dùng cuối.

## 12. Có nên dùng email làm tên principal?

**Thông thường không nên dùng email làm khóa phân quyền dài hạn**, vì:

- Email là **định danh trực tiếp**, dễ bị log/APM/trace tiết lộ.
- Email có thể **thay đổi**, dẫn tới sai quyền hoặc thất lạc mapping.
- Có thể xảy ra **tái sử dụng địa chỉ** theo vòng đời tài khoản/nhà cung cấp.
- Email từ nhiều issuer hoặc tenant không chứng minh cùng một tài khoản.
- Một số token **không gắn user**, nên không có email.
- AS introspection **không bắt buộc** trả email theo RFC 7662.

Nếu UI cần tên hiển thị hoặc email, hãy lấy qua **kênh profile đã được phân quyền và có mục đích rõ**, ví dụ OIDC UserInfo khi hệ thống dùng OpenID Connect phù hợp. **OAuth access token không phải ID token**.

Nếu hệ thống bắt buộc dùng email làm claim cho một use case cụ thể, hãy **giới hạn disclosure**, phân biệt **verified email** nếu điều đó là yêu cầu nghiệp vụ, giữ namespace và **không sử dụng email trần làm thay thế subject**.

## 13. Tên principal dạng pseudonym và khả năng liên kết

Một tên principal có thể là **pseudonym dành riêng cho RS**:

```text
AS internal user_id: internal-29e6
orders-api:
  sub = "orders-sub-7c2"
billing-api:
  sub = "billing-sub-2a9"
```

Lợi ích: logs của hai RS không thể join đơn giản bằng **cùng một global subject ID**. Nhưng:

- AS phải có **mapping được bảo vệ** từ subject nội bộ sang các pseudonym.
- Pseudonym phải **ổn định trong phạm vi cần cho authorization**, không ngẫu nhiên thay mỗi request.
- Các hệ thống cần liên kết chéo phải đi qua một **dịch vụ/policy có quyền**, không tự join mọi hoạt động.
- **IP, thời gian, Client, hành vi và business data** vẫn có thể giúp correlation; pseudonym không bảo đảm ẩn danh tuyệt đối.

**OpenID Connect** định nghĩa khái niệm **pairwise subject identifier** cho relying parties/sector identifiers trong ngữ cảnh OIDC. Có thể học nguyên tắc giảm correlation, nhưng **OAuth RFC 7662 không mặc định tạo pairwise `sub` cho mọi Resource Server**; đây là quyết định của hệ thống.

## 14. `Authentication.getName()` được dùng ở đâu trong Spring?

Các vị trí thường gặp:

| Vị trí | Cách đọc | Rủi ro nếu hiểu sai |
| --- | --- | --- |
| MVC Controller | `Authentication authentication` | Trả tên principal thẳng ra UI hoặc log |
| Service | Tham số `Authentication` do tầng tin cậy truyền | Tin input giả nếu caller tự tạo Authentication |
| `@PreAuthorize` | Expression `authentication.name` | Dùng tên làm owner key không kèm issuer/tenant |
| Audit | `authentication.getName()` | Tạo global tracking ID hoặc lộ PII |
| Caching business data | Dùng name làm key | Collision cross-issuer/tenant |
| Async/background work | Truy cập `SecurityContextHolder` | Mất/mix ngữ cảnh qua thread nếu propagation sai |
| WebFlux | Reactive SecurityContext | Nhầm thread-local Servlet với Reactor Context |

**Tên principal nên là giá trị được xác minh và có ý nghĩa trong namespace rõ**. Nếu chỉ cần log một request, ưu tiên **request ID/decision code**; không log principal name theo mặc định cho mọi request nếu mục đích vận hành không cần.

## 15. Controller đọc tên principal từ Authentication

Ví dụ **Spring Boot 3.x / Spring Security 6.x Servlet MVC**:

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class IdentityProbeController {
  @GetMapping("/api/identity-probe")
  Map<String, String> currentIdentity(Authentication authentication) {
    // Chỉ dùng trên môi trường test/route đã được bảo vệ thích hợp.
    return Map.of("principalName", authentication.getName());
  }
}
```

Ví dụ minh họa cách truy cập `getName()`, **không khuyến nghị mở endpoint identity-probe trên Internet**. Tên có thể là identifier nhạy cảm hoặc không ổn định. Với production API, trả những fields thật sự cần thiết theo contract thay vì dump principal.

Những điều kiện đi trước Controller:

1. Request vào **SecurityFilterChain** có `oauth2ResourceServer().opaqueToken(...)`.
2. Token đã được introspect từ **AS tin cậy**, metadata đạt policy.
3. Route đã được cấu hình **`authenticated()` hoặc authority yêu cầu**.
4. Service/controller kiểm thêm **object-level authorization** khi cần.

Nếu Controller là public `permitAll()`, `Authentication` có thể không đại diện cho một người dùng đã xác minh. Đừng gọi `getName()` mà không xem `authentication`/type/`isAuthenticated()` và security contract của route.

## 16. Controller dùng `@AuthenticationPrincipal` với opaque token

Spring có thể inject principal trực tiếp:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PrincipalDemoController {
  @GetMapping("/api/principal-demo")
  String principalName(
      @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    if (principal == null) {
      throw new IllegalStateException("Authenticated principal required");
    }
    return principal.getName();
  }
}
```

Chỉ nên dùng trong API có policy bảo vệ và mục đích công bố định danh được phê duyệt. Điểm khác:

- **`@AuthenticationPrincipal`** inject **principal object**.
- Tham số **`Authentication`** inject kết quả authentication đầy đủ, gồm **principal, credentials, authorities, details** tùy implementation.
- `principal.getAttribute("sub")` truy cập **attribute** trong metadata.
- `principal.getAuthorities()` chứa các authorities mà introspector/provider đã xây dựng.

**Không trả `principal.getAttributes()` nguyên vẹn ra API**: có thể chứa `sub`, `client_id`, scopes và metadata không cần tiết lộ cho Client.

## 17. Principal name và GrantedAuthority là hai trục riêng

Một principal có thể là cùng user nhưng được AS phát các access token có quyền khác nhau:

```text
Token T_read:
  sub   = orders-user-7c2
  scope = orders.read

Token T_write:
  sub   = orders-user-7c2
  scope = orders.write
```

**Cùng tên principal không có nghĩa cùng quyền**. Trong Spring Security, scopes từ opaque introspection thường được ánh xạ thành **`GrantedAuthority` có tiền tố `SCOPE_`**:

```text
T_read  -> authentication.getName() = "orders-user-7c2"
           authorities = ["SCOPE_orders.read"]

T_write -> authentication.getName() = "orders-user-7c2"
           authorities = ["SCOPE_orders.write"]
```

Ngược lại, **hai principal khác nhau có thể có cùng scope** nhưng không được đọc cùng dữ liệu:

```text
orders-user-7c2   -> SCOPE_orders.read -> chỉ các order được cấp quyền
orders-user-88a   -> SCOPE_orders.read -> các order khác
```

| API Spring | Trả lời câu hỏi |
| --- | --- |
| `Authentication.getName()` | Chủ thể này có tên gì trong namespace đã thiết kế? |
| `Authentication.getAuthorities()` | Những authorities nào được cấp cho Authentication này? |
| `hasAuthority("SCOPE_orders.read")` | Có authority chính xác cần cho route không? |
| `@PreAuthorize(...)` | Có đáp ứng predicate quyền ở method không? |
| Business policy | Có quyền đối với **bản ghi cụ thể** và tenant này không? |

Không được map **mọi principal name bắt đầu bằng `admin`** thành quyền admin, hoặc coi một tên principal “đẹp” như `system` là lý do bỏ qua scope.

## 18. Ví dụ phân quyền theo scope và principal đúng tầng

Một `SecurityFilterChain` mẫu:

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
class OrdersApiSecurityConfig {

  @Bean
  SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
  }
}
```

Để cấu hình introspection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${RS_INTROSPECTION_SECRET}
```

**Lưu ý:**

1. Ví dụ dùng **Spring Boot 3.x / Spring Security 6.x Servlet MVC** và API **stateless chỉ dùng Bearer header**. Nếu dùng cookie/session/BFF, **CSRF phải được đánh giá lại**, không copy `disable()`.
2. `client-secret` là credential **RS gọi introspection**, không phải Bearer token của user; dùng secret manager/runtime injection.
3. Spring opaque-token integration xây principal/authorities, nhưng **issuer/audience/expiry theo hợp đồng và object authorization có thể cần validator/service riêng**.
4. `securityMatcher("/api/**")` chỉ định một chain; route không khớp cần security policy khác hoặc protected fallback.
5. DPoP/mTLS-bound token cần verifier/binding riêng, không chỉ cấu hình `opaqueToken()`.

Không có dòng nào trong cấu hình trên dùng `getName()` để thay thế kiểm scope. Đó là sự phân chia trách nhiệm đúng.

## 19. Dùng tên principal để kiểm quyền trên bản ghi như thế nào?

Một order record có thể lưu:

```text
order_id        = 42
owner_issuer    = https://auth.example.test
owner_tenant    = tenant-15
owner_sub_ref   = orders-user-7c2
```

Trong Spring service:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Service;

@Service
class OrderQueryService {
  private final OrderRepository repository;
  private final OrderAccessPolicy policy;

  OrderQueryService(OrderRepository repository, OrderAccessPolicy policy) {
    this.repository = repository;
    this.policy = policy;
  }

  OrderDto readOrder(String orderId, Authentication authentication) {
    if (!(authentication.getPrincipal() instanceof
          OAuth2AuthenticatedPrincipal principal)) {
      throw new AccessDeniedException("Expected OAuth principal");
    }

    String issuer = principal.getAttribute("iss");
    String subjectRef = principal.getAttribute("sub");
    if (issuer == null || subjectRef == null) {
      throw new AccessDeniedException("Trusted identity is incomplete");
    }

    Order order = repository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    // policy kiểm trusted issuer, tenant và entitlement/ownership.
    if (!policy.canRead(order, issuer, subjectRef, authentication)) {
      throw new AccessDeniedException("Order access denied");
    }
    return OrderDto.from(order);
  }
}
```

Các class `OrderRepository`, `OrderAccessPolicy`, `Order` và `OrderDto` là thành phần nghiệp vụ minh họa, **không phải thư viện Spring built-in**.

**Vì sao đọc `sub` và `iss`, không chỉ `authentication.getName()`?** Bởi một tên có thể đã được custom, và **identity key theo namespace cần dữ liệu có thẩm quyền**. Dù vậy, **đọc attributes không tự xác thực chúng**: code chỉ được nhận `Authentication` do **security pipeline đáng tin** xây sau introspection/validation.

Trong hệ thống thật, `OrderAccessPolicy` còn phải kiểm **tenant membership, delegation, ownership, trạng thái bản ghi và vai trò nghiệp vụ**; không so đơn giản một ID nếu authorization model phức tạp.

## 20. Custom tên principal: khi nào nên dùng?

Có những trường hợp **principal name mặc định** không khớp nhu cầu:

- AS trả `sub` có namespace khác subject reference mà một RS dùng.
- Một hệ nhiều issuer cần hiển thị một **resource-specific principal reference**.
- Service principal cần được **đặt tên tách khỏi user principal**.
- Ứng dụng chuyển từ một ID legacy sang **stable subject ID** có kiểm soát.
- Cần **giảm correlation** bằng một pseudonym được AS sinh cho RS.

Nhưng custom name phải đảm bảo:

1. **Nguồn dữ liệu đáng tin:** AS introspection hoặc trusted identity-mapping service có quyền.
2. **Không nâng quyền:** đổi tên không tạo scopes/roles mới.
3. **Ổn định đúng phạm vi:** không đổi vô cớ trên mỗi request.
4. **Namespace rõ:** issuer, tenant, resource/sector theo contract.
5. **Không lộ PII:** tránh email/phone làm name chỉ để log/debug.
6. **Missing metadata fail closed** khi route cần user.
7. **Test subject collision và account relinking** trong migration.

**Không sử dụng `username` hoặc email như “fallback luôn có”** nếu subject thiếu, bởi điều đó có thể thay đổi principal identity mà không có approval.

## 21. Tùy biến OpaqueTokenIntrospector để đặt tên principal rõ ràng

Một cách đúng tầng là **bọc `OpaqueTokenIntrospector`**: để delegate xác minh opaque token, rồi áp dụng **policy issuer/audience/expiration/subject** trước khi tạo principal có tên rõ ràng.

Ví dụ **Spring Security 6.x Servlet Resource Server**; `NimbusOpaqueTokenIntrospector` có mặt trong nhiều phiên bản 6.x, cần kiểm API/deprecation khi nâng cấp:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class PrincipalNamingConfiguration {

  @Bean
  OpaqueTokenIntrospector opaqueTokenIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);
    String expectedIssuer = "https://auth.example.test";
    String expectedAudience = "https://orders-api.example.test";
    Clock clock = Clock.systemUTC();

    return rawToken -> {
      OAuth2AuthenticatedPrincipal fromAs = delegate.introspect(rawToken);
      Map<String, Object> claims = fromAs.getAttributes();

      Object rawIssuer = claims.get("iss");
      Object rawSubject = claims.get("sub");
      Object rawAudience = claims.get("aud");
      Object rawExpiration = claims.get("exp");

      if (!(rawIssuer instanceof String issuer) ||
          !expectedIssuer.equals(issuer) ||
          !audienceIncludes(rawAudience, expectedAudience) ||
          !expirationIsFuture(rawExpiration, clock) ||
          !(rawSubject instanceof String subject) ||
          subject.isBlank()) {
        throw new BadOpaqueTokenException(
            "Token does not meet principal identity policy");
      }

      // 'subject' đã được kiểm từ AS và contract, không lấy từ Client input.
      // Với một issuer/resource đã pin, có thể dùng subject làm tên.
      // Đối với database multi-issuer/tenant, dùng composite identity key.
      return new DefaultOAuth2AuthenticatedPrincipal(
          subject,
          claims,
          fromAs.getAuthorities());
    };
  }

  private static boolean audienceIncludes(Object aud, String expected) {
    if (aud instanceof String value) {
      return expected.equals(value);
    }
    if (aud instanceof Collection<?> values) {
      return values.contains(expected);
    }
    return false;
  }

  private static boolean expirationIsFuture(Object exp, Clock clock) {
    if (exp instanceof Instant value) {
      return value.isAfter(clock.instant());
    }
    if (exp instanceof Number value) {
      return Instant.ofEpochSecond(value.longValue())
          .isAfter(clock.instant());
    }
    return false;
  }
}
```

### Mã trên thực hiện điều gì?

1. `delegate.introspect(rawToken)` giao bước xác minh token với AS qua endpoint đã được cấu hình tin cậy.
2. Kiểm **issuer** theo allowlist cố định trong ví dụ.
3. Kiểm **audience** chứa đúng orders API.
4. Yêu cầu **`exp` còn trong tương lai** theo contract.
5. Yêu cầu **`sub` có kiểu String, không rỗng** cho **API user-bound**.
6. Tạo `DefaultOAuth2AuthenticatedPrincipal(subject, attributes, authorities)` để **`getName()` có nghĩa đã được chọn rõ**.
7. Giữ **authorities từ delegate**, không tự cấp `SCOPE_orders.read` khi token thiếu scope.

### Mã chưa giải quyết điều gì?

- Không tự xác minh **DPoP/mTLS sender binding** và proof của request hiện tại.
- Không hỗ trợ đúng mọi issuer/tenant; **single-issuer/resource** được pin trong ví dụ.
- Không tự kiểm **object ownership**, user account disabled hay tenant membership.
- Chưa xử lý **clock skew, `nbf`, token type, Client policy, AS timeout/error mapping** đầy đủ.
- Không thiết kế **cache/revocation propagation**, rate limit hay audit.
- Không biến `getName()` thành một **identity key toàn cầu**.

Đây là mẫu **cấu hình có chủ đích** cho contract yêu cầu `iss`, `aud`, `exp` và `sub`. Trong RFC 7662, các trường này **không bắt buộc cho mọi token**, nên nếu AS không cung cấp, cần **thỏa thuận contract** thay vì tùy tiện chấp nhận token thiếu evidence.

## 22. Vì sao không nên đặt tên principal bằng raw access token?

Ví dụ anti-pattern:

```java
// SAI: đây là bearer credential, không phải tên principal.
String principalName = rawAccessToken;
```

Nếu application ghi `authentication.getName()` vào log, audit hay exception, **raw bearer token sẽ bị lộ**. Kẻ có bản sao token còn hiệu lực có thể sử dụng nó nếu không có sender-binding.

Ngay cả khi hash token:

```text
principalName = SHA256(rawToken)
```

thì một token mới cấp cho **cùng người** lại có một principal name khác, gây lỗi business ownership nếu dùng token hash làm user ID. Hash/fingerprint có thể phục vụ **token lookup hoặc audit correlation** trong phạm vi được bảo vệ, **không phải identity key của người dùng**.

**Token là một credential có vòng đời ngắn**, còn subject principal có thể tồn tại qua nhiều lần cấp token. Đó là hai trục dữ liệu khác nhau và không nên trộn.

## 23. Principal name và vòng đời token: cấp lại, refresh, revoke

Giả sử Client nhận hai access tokens:

```text
T1 issued at 10:00, exp 10:10:
  sub   = orders-user-7c2
  scope = orders.read

T2 issued at 10:08, exp 10:18:
  sub   = orders-user-7c2
  scope = orders.read
```

Thông thường **hai token có giá trị raw khác nhau nhưng cùng principal name** trong phạm vi AS/RS. Điều này giúp RS nhận diện cùng chủ thể để tra dữ liệu. Tuy nhiên:

- **Revoke T1 không đồng nghĩa revoke T2**, trừ khi AS có chính sách revoke grant/family/session liên quan.
- **`exp` riêng từng token**, không lấy “thời hạn của principal” thay token expiration.
- **Refresh token** được dùng ở AS token endpoint để cấp access token mới; RS không nên chấp nhận refresh token làm access token.
- **Scope/audience có thể khác giữa T1 và T2**, dù tên principal giống nhau.
- Khi user bị disable, AS/RS cần quyết định hiệu lực grant/token/account theo policy; **tên principal không tự báo trạng thái tài khoản**.

**Không cache “user này đã authenticated hôm qua” rồi cho mọi access token mới/cũ đi qua**. Mỗi request phải dựa trên token validation còn tin cậy và chính sách quyền hiện tại.

## 24. Principal name trong introspection cache và revocation

Opaque token RS có thể cache metadata dương:

```text
T1 -> {
  active: true,
  iss: trusted issuer,
  sub: orders-user-7c2,
  aud: orders-api,
  scope: orders.read,
  exp: ...
}
```

Nếu AS revoke T1 sau khi RS cache dương, RS có thể còn dùng snapshot này **trong TTL được cho phép** khi chưa có invalidation. Cache cần:

| Yêu cầu | Vì sao ảnh hưởng tên principal? |
| --- | --- |
| Key theo **token**, không chỉ `sub` | Các token cùng user có scope/audience/expiry khác nhau |
| Tách **issuer, tenant, RS caller/trust context** | Tránh reuse một `sub`/metadata ở ngữ cảnh không phù hợp |
| TTL không vượt `exp` và revoke budget | Tránh principal “hồi sinh” sau token inactive |
| Lưu minimal claims | Giảm lộ `sub`/PII khi cache bị đọc |
| Invalidate khi revoke/trust suspension | Ngừng cấp quyền từ principal được tạo trên state cũ |
| Fail closed khi cache hết hạn và AS lỗi | Không dùng tên principal để suy “đã xác minh” |

```text
positive_cache_ttl = min(
  max_ttl,
  token_remaining_lifetime_if_known,
  revocation_staleness_budget,
  trust_policy_limit
)
```

**`exp` là optional trong RFC 7662**, nhưng nếu contract yêu cầu như ví dụ Spring phía trên thì thiếu `exp` phải bị từ chối. Trường hợp contract khác phải có **quy tắc TTL bảo thủ/không cache**; không dùng tên principal để suy thời hạn.

**Phân biệt cache token authentication với cache authorization nghiệp vụ.** Một `sub` có thể không đổi nhưng membership/ownership đối với order 42 có thể đã bị thu hồi. Cache business decisions nếu có phải có thời hạn/invalidation riêng.

## 25. AS outage, missing metadata và fail-closed

Một request có Bearer token:

```http
Authorization: Bearer otk_example_A17
```

nhưng AS introspection bị timeout. RS biết gì?

```text
raw token exists: true
token active now: unknown
subject: unknown
audience/scope/expiration: unknown
```

Do đó **không được tự gán**:

```text
principal.name = "guest"
principal.authorities = ["SCOPE_orders.read"]
allow = true
```

Đây là **authentication bypass**. Phải phân biệt:

- **`active:false`:** AS có phản hồi tin cậy nói token không hoạt động.
- **AS timeout/HTTP 5xx/TLS error:** RS **không xác minh được** token.
- **Metadata thiếu `sub`:** Với user-bound API có contract yêu cầu `sub`, principal identity không đủ.
- **Token active nhưng thiếu authority:** Authentication có thể hợp lệ, authorization bị từ chối.

Tất cả trường hợp không đủ bằng chứng cho một protected operation **đều không được cấp quyền**. Tuy nhiên, error response có thể khác nhau: invalid token thường là 401, thiếu quyền thường 403, còn AS outage có thể được map 503 nếu hệ thống đã cấu hình; **Spring không nhất thiết tự phân loại mọi lỗi như vậy theo mặc định**.

## 26. DPoP, mTLS và principal name: người cầm token có thật sự hợp lệ?

Tên principal chỉ mô tả **subject của một token đã được xác minh**; nó **không tự chứng minh Client đang cầm token đúng cách**.

Với **Bearer-only token**, ai có raw token đang active có thể thử gọi API trong scope/audience. Với sender-constrained token:

- **DPoP (RFC 9449):** RS kiểm proof ký bằng khóa gắn token (`cnf.jkt`), gồm `ath`, `htm`, `htu`, `iat`, `jti` và nonce khi áp dụng.
- **mTLS certificate-bound token (RFC 8705):** RS kiểm certificate thumbprint gắn token, thường ở `cnf["x5t#S256"]`, so với peer certificate đã xác thực.

Hai request có `sub` giống nhau nhưng một request **thiếu DPoP proof** không được cho phép chỉ vì tên principal trùng request trước:

```text
Request A: token bound với key K + DPoP proof hợp lệ -> có thể tiếp tục
Request B: token đó, thiếu proof K                 -> từ chối

Không được:
  if authentication.getName() == knownUser:
      bypass sender proof
```

**`opaqueToken()` không mặc nhiên chứng minh full DPoP/mTLS enforcement.** Cần tích hợp/profile phù hợp, binding metadata từ AS và validator request-specific. Việc sender proof thất bại **không được giảm cấp thành bearer-only**.

## 27. Dùng tên principal trong method security

Spring Security hỗ trợ `@PreAuthorize` và các expression truy cập `authentication` nếu đã bật method security:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Một method có thể yêu cầu **cả scope và quyền theo đối tượng**:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderApplicationService {

  @PreAuthorize(
      "hasAuthority('SCOPE_orders.read') " +
      "and @orderAuthorization.canRead(#orderId, authentication)")
  public OrderDto read(String orderId) {
    // Lấy bản ghi sau khi policy đã kiểm tra trusted identity.
    return loadOrder(orderId);
  }

  private OrderDto loadOrder(String orderId) {
    // Minh họa: triển khai bằng repository/service thật trong ứng dụng.
    throw new UnsupportedOperationException("Example only");
  }
}
```

Bean `orderAuthorization` là **custom application policy**, không phải bean có sẵn của Spring. Bean này cần:

1. Xác nhận `Authentication` thuộc **đúng token profile/user-bound principal type**.
2. Kiểm `iss`, tenant và `sub` có namespace/nguồn đáng tin.
3. Kiểm order thuộc user/tenant hoặc có delegation hợp lệ.
4. Không chỉ so `authentication.name` với ID người dùng nhập ở query/body.
5. Từ chối trường hợp thiếu dữ liệu cần thiết hoặc AS/authorization dependency không đáng tin.

**Method security có thể dùng proxy interception**. Với self-invocation trong cùng class, annotation có thể không được kích hoạt như người viết mong đợi; cần test **thực tế tại service boundary**.

## 28. SecurityContext: tên principal tồn tại trong phạm vi request nào?

Trong Servlet Resource Server, Spring Security đưa **Authentication** vào **SecurityContext** sau khi xác thực token. Đối với API Bearer stateless, ngữ cảnh thường được sử dụng **trong request hiện tại**:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication currentAuthentication() {
  return SecurityContextHolder.getContext().getAuthentication();
}
```

**Không tạo một biến static**:

```java
// SAI: dùng chung mọi request và mọi người dùng.
static String currentPrincipalName;
```

Điều này có thể gây:

- Rò identity giữa concurrent requests.
- Sai subject khi thread pool tái sử dụng worker.
- Truy vết khó khi job/background handler chạy không cùng security context.
- Gán quyền theo principal name **của request trước**.

Trong **Servlet async / `@Async`**, phải dùng cơ chế **SecurityContext propagation** do Spring hỗ trợ khi ứng dụng thật sự cần chuyển ngữ cảnh, và xác định **sao chép dữ liệu nào, thời gian bao lâu, quyền nào còn hợp lệ**.

Trong **WebFlux**, SecurityContext được truyền qua **Reactor Context**; không dùng cách đọc thread-local Servlet tùy ý rồi cho rằng luôn có cùng principal.

**SecurityContext là ngữ cảnh thực thi**, không phải database nguồn sự thật của identity lâu dài. Nếu một async job chạy sau khi token hết hạn/revoke, phải thiết kế **quyền của job** riêng thay vì giữ vô thời hạn Authentication cũ.

## 29. User-bound và service-bound: thiết kế rõ principal type

Một API vừa có user Client vừa có batch service:

```text
User request:
  client_id = orders-web
  sub       = orders-user-7c2
  scope     = orders.read

Service request:
  client_id = nightly-exporter
  sub       = absent
  scope     = orders.export
```

Chỉ dùng một biến `name` có thể khiến code sai:

```java
// SAI: không phải mọi token đều gắn một người dùng cuối.
String userId = authentication.getName();
return getOrdersOwnedBy(userId);
```

Một thiết kế contract có thể chọn:

| Principal type | Identity chính | Kiểm quyền cần có |
| --- | --- | --- |
| **USER** | `(trusted issuer, tenant/resource scope, sub)` | Scope, ownership/delegation, account/tenant policy |
| **SERVICE** | `(trusted issuer, client_id/service subject)` | Scope, workload policy, client authorization, resource policy |
| **DELEGATED SERVICE** nếu profile hỗ trợ | Cả actor và subject được ủy quyền theo contract | Scope, delegation chain, subject và actor checks |

Đừng tự tạo delegated identity từ một header `X-Acting-User` do Client khai. Mọi **actor/subject delegation metadata** phải đến từ AS hoặc cơ chế tin cậy, có ràng buộc aud/scope/time và được kiểm tại RS.

**Client credentials flow không tự yêu cầu `sub` theo cùng quy tắc user**, nên service-aware policy cần đặt tên/định danh theo AS contract thay vì ép String `userId` cho mọi token.

## 30. Thay đổi username, migration identity và account linking

Một user đổi tên, email, tenant membership hoặc chuyển từ issuer cũ sang issuer mới. Nếu business database dùng `authentication.getName()`, có thể cần di chuyển khóa.

Kịch bản:

```text
Old issuer:
  iss = https://auth-old.example.test
  sub = user-123

New issuer:
  iss = https://auth-new.example.test
  sub = customer-7c2
```

Không được suy ra `user-123 == customer-7c2` chỉ vì cùng email. Cần **account-linking/migration process** có kiểm chứng để đảm bảo hai references thật sự cùng tài khoản được quyền.

Một kế hoạch migration:

1. Liệt kê **các nơi đang dùng principal name làm khóa**: orders, billing, cache, audit, permissions.
2. Xác định namespace cũ/mới và **mapping nguồn có thẩm quyền**.
3. Đảm bảo không tạo **collision** hoặc tái sử dụng subject ID gắn user khác.
4. Chuyển business IDs theo **transaction/batch có kiểm tra**, không sửa token string.
5. Kiểm token cũ và token mới chỉ được chấp nhận trong **trust window** đã định nghĩa.
6. Test user A không xem được dữ liệu user B sau migration.
7. Đóng trust của issuer cũ/thu hồi grant phù hợp, xóa mapping dư theo retention policy.

**Đổi `username` hoặc display name** không nên kéo theo đổi khóa business ownership nếu kiến trúc đã dùng subject reference ổn định.

## 31. Logging tên principal: tiện debug nhưng có thể tạo tracking ID

Ví dụ anti-pattern:

```java
// KHÔNG KHUYẾN NGHỊ ghi mọi request với tên principal thô.
// log.info("user={} token={} uri={}",
//     authentication.getName(), rawAccessToken, request.getRequestURI());
```

Rủi ro:

- `name` có thể là **email hoặc global subject**, dẫn đến PII/correlation.
- `rawAccessToken` là **credential có thể dùng được** nếu vẫn active.
- URL có thể chứa object ID nhạy cảm hoặc query PII.
- Một SIEM có thể **liên kết nhiều hành vi theo subject ổn định** dù token đã hết hạn.

Một event bảo thủ hơn:

```json
{
  "event_id": "evt-4b7a",
  "request_id": "req-02d3",
  "issuer_ref": "primary-auth",
  "rs_ref": "orders-api",
  "route_template": "/api/orders/{id}",
  "decision": "denied",
  "reason_code": "OBJECT_NOT_ALLOWED"
}
```

Nếu cần correlation theo token để điều tra, có thể tính **HMAC fingerprint riêng cho telemetry** với key được bảo vệ và retention/ACL phù hợp. Nhưng **fingerprint ổn định vẫn có thể liên kết hành vi**, không phải ẩn danh tuyệt đối.

**Không tự dùng `Authentication.getName()` làm metric label** với cardinality không giới hạn. Log name khi có mục đích rõ, phân quyền truy cập và quy tắc retention.

## 32. Opaque principal name khác JWT principal name ở đâu?

Cùng một Controller có thể gọi `authentication.getName()`, nhưng **nguồn tạo Authentication** khác nhau:

| Đặc điểm | Opaque access token | JWT access token dạng JWS |
| --- | --- | --- |
| Xác minh token | `OpaqueTokenIntrospector` hỏi AS | `JwtDecoder` kiểm chữ ký và claims |
| Nguồn name phổ biến | `sub` từ introspection, tùy mapper | `sub` từ JWT đã verify, tùy `JwtAuthenticationConverter` |
| Metadata identity | AS trả theo disclosure policy | Claims nằm trong token |
| Quyền riêng tư | Token string ngẫu nhiên không lộ `sub` trực tiếp | JWS payload có thể đọc dù được ký |
| Thu hồi trước `exp` | AS active state + cache lag | Cần state/revocation strategy bổ sung |
| Khả năng custom name | Custom `OpaqueTokenIntrospector` / principal mapping | Custom JWT authentication converter |
| Namespace | Issuer/tenant/subject contract | Issuer/tenant/subject claims đã verify |

**Đừng suy JWT payload ký hợp lệ là đã đáp ứng mọi quyền**: vẫn phải kiểm issuer, audience, expiry, scope và object authorization. Ngược lại, **opaque token không bảo đảm ẩn danh** vì AS/RS có thể ánh xạ `sub`.

Trong Spring JWT Resource Server, default principal name thường bắt nguồn từ JWT `sub`, nhưng có thể cấu hình converter để đổi claim làm name. **Không copy cấu hình JWT principal converter sang opaque introspector** như thể là cùng một API; chúng là hai đường xác minh khác nhau.

## 33. Unit test: ép tên principal đúng `sub`, từ chối thiếu subject

Không chỉ test `Authentication.getName()` cuối cùng; hãy test trực tiếp **principal naming policy**. Một phương pháp là trích predicate/mapper vào một hàm dễ unit test.

Ví dụ thiết kế policy không phụ thuộc HTTP:

```java
import java.util.Map;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

final class UserPrincipalNamePolicy {

  static String requireSubject(Map<String, Object> attributes) {
    Object value = attributes.get("sub");
    if (!(value instanceof String subject) || subject.isBlank()) {
      throw new BadOpaqueTokenException("Required user subject missing");
    }
    return subject;
  }
}
```

Test JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

class UserPrincipalNamePolicyTest {

  @Test
  void usesTrustedSubjectInsteadOfUsername() {
    String name = UserPrincipalNamePolicy.requireSubject(
        Map.of("sub", "orders-user-7c2", "username", "alice"));

    assertEquals("orders-user-7c2", name);
  }

  @Test
  void missingSubjectMustNotFallBackToEmail() {
    assertThrows(BadOpaqueTokenException.class,
        () -> UserPrincipalNamePolicy.requireSubject(
            Map.of("username", "alice@example.test")));
  }

  @Test
  void blankSubjectMustNotBecomePrincipalName() {
    assertThrows(BadOpaqueTokenException.class,
        () -> UserPrincipalNamePolicy.requireSubject(
            Map.of("sub", " ")));
  }

  @Test
  void rejectsUnexpectedSubjectType() {
    assertThrows(BadOpaqueTokenException.class,
        () -> UserPrincipalNamePolicy.requireSubject(
            Map.of("sub", 12345)));
  }
}
```

**Test này chỉ chứng minh naming policy**, không chứng minh `sub` đã đến từ AS tin cậy, token `active:true`, audience/expiry đúng hay caller được phép. Các điều đó cần **contract/integration tests** riêng.

## 34. MockMvc: kiểm tên principal trong Controller, nhưng hiểu giới hạn

Spring Security Test có helper **`opaqueToken()`** để mô phỏng một authenticated opaque-token principal. Ví dụ **kiểm Controller đọc tên đúng**:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.test.web.servlet.MockMvc;

class IdentityProbeMvcTest {
  @Autowired MockMvc mvc;

  @Test
  void controllerReadsMappedPrincipalName() throws Exception {
    var principal = new DefaultOAuth2AuthenticatedPrincipal(
        "orders-user-7c2",
        Map.of(
            "sub", "orders-user-7c2",
            "iss", "https://auth.example.test"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));

    mvc.perform(get("/api/identity-probe")
            .with(opaqueToken().principal(principal)))
        .andExpect(jsonPath("$.principalName")
            .value("orders-user-7c2"));
  }
}
```

**Đây là đoạn test minh họa**, cần thiết lập `@SpringBootTest`/`@WebMvcTest`, `@AutoConfigureMockMvc`, Controller trả JSON và **SecurityFilterChain** bảo vệ route test thích hợp; không phải một class độc lập chắc chắn chạy được trong mọi dự án.

**Quan trọng:** `opaqueToken()` post-processor **có thể bỏ qua token extraction và introspection HTTP thực**. Vì thế test này chỉ chứng minh **Controller dùng principal mà test đưa vào**. Nó **không chứng minh** AS trả đúng `sub`, introspector wrapper đặt đúng tên, audience/issuer hợp lệ hay token revoked bị chặn.

Để kiểm quy trình end-to-end, cần **gửi HTTP `Authorization: Bearer ...` thực vào filter chain** và nối với mock/test AS introspection.

## 35. Integration test: từ Bearer token đến principal name và quyền

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP test client
    participant F as Spring Bearer filter
    participant I as Custom OpaqueTokenIntrospector
    participant A as Test Authorization Server
    participant Z as Object authorization
    T->>F: Authorization Bearer test-T1
    F->>I: Authenticate test-T1
    I->>A: POST /introspect
    A-->>I: active=true, iss, aud, sub, scope, exp
    I->>I: Validate contract, name=trusted sub
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>Z: Authentication + name + authorities
    Z-->>T: API result hoặc access denied
```

Một bộ **AS–RS contract integration tests** nên gồm:

| Test | Introspection / ngữ cảnh | Kết quả mong đợi |
| --- | --- | --- |
| User token hợp lệ | `active:true`, đúng `iss`/`aud`/`scope`/`exp`, `sub` đầy đủ | `getName()` đúng subject, API vẫn kiểm owner |
| Token khác cùng user | Raw token khác nhưng cùng `sub` | **Tên có thể giống**; validation/scope theo từng token |
| User đổi email | `sub` giữ nguyên, `username`/email đổi | Identity key không đổi ngoài kế hoạch |
| Token thiếu `sub` trên user API | `active:true`, không có subject | Từ chối, không fallback `client_id` |
| `sub` rỗng hoặc sai kiểu | `""` hoặc number | Từ chối theo naming contract |
| Token machine-to-machine | Không có user `sub`, Client identity hợp lệ | Chỉ API có service principal policy mới được xử lý |
| Issuer không tin cậy | Cùng `sub`, `iss` khác | Từ chối/token identity cách ly |
| Sai audience | Token chỉ dành cho billing | Không tạo user authority hợp lệ tại orders |
| Scope thiếu | Đúng name nhưng chỉ `orders.write` | GET orders bị 403 khi phù hợp |
| Wrong order owner | Name và scope đúng, object của user khác | Business authorization từ chối |
| Tenant khác | Cùng `sub` trong tenant khác | Không đọc dữ liệu chéo tenant |
| AS trả `active:false` | Token revoked/expired | Không dùng cached name để cấp quyền |
| AS timeout/5xx | Không có metadata tin cậy | Fail closed, phân loại operational error |
| DPoP token thiếu proof | `sub` giống user hợp lệ | Từ chối vì thiếu sender binding |
| Positive cache stale | Revoke sau khi đã cache | Không vượt revocation budget đã được phê duyệt |
| User A chuyển issuer | `sub` đổi namespace | Chỉ link identity khi mapping được phê duyệt |
| Introspection caller không được phép | RS credential sai/không có quyền | Không tiết lộ metadata user hoặc cho qua |

**Phân biệt kết quả của các tầng:**

1. **Resolver test** — Bearer credential lấy từ đúng header.
2. **Introspector/contract test** — AS trả trạng thái/metadata, mapping tên đúng.
3. **Spring authentication test** — `Authentication.getName()`/authorities có giá trị đúng.
4. **Business authorization test** — principal có quyền với **bản ghi cụ thể**.
5. **System/proxy test** — TLS, AS caller secret, issuer routing, cache và logs đúng.

Không dùng `@WithMockUser` để kết luận một opaque token thực được xác minh đúng; `@WithMockUser` mô phỏng một **loại authentication khác**, hữu ích ở một số unit tests nhưng không thể kiểm contract introspection.

## 36. Case study: hai Resource Server có tên principal khác nhau cho cùng user

Một doanh nghiệp dùng:

- AS `https://auth.example.test` phát **opaque access tokens**.
- Client `shop-mobile` gọi **orders-api** và **billing-api**.
- `orders-api` chỉ cần biết subject reference để kiểm ownership đơn hàng.
- `billing-api` chỉ cần subject reference cho hóa đơn.
- SIEM tập trung không nên join toàn bộ lịch sử user xuyên mọi dịch vụ không có mục đích.

### Thiết kế ban đầu

AS trả metadata:

```text
orders-api introspection:
  sub = user-global-123
  email = alice@example.test

billing-api introspection:
  sub = user-global-123
  email = alice@example.test
```

Hai RS đều dùng `authentication.getName()` làm global ID. Rủi ro:

- Nhân viên có quyền log dễ **liên kết hành vi** mua hàng/thanh toán.
- `email` bị phát tán sang nhiều hệ thống không cần.
- Nếu người phát triển coi global name là đủ, dễ quên **audience, scope, tenant và object-level authorization**.

### Thiết kế có phân vùng subject

AS cung cấp pseudonym theo Resource Server:

```text
AS internal user = internal-29e6

orders-api:
  iss  = https://auth.example.test
  aud  = https://orders-api.example.test
  sub  = orders-user-7c2
  scope = orders.read

billing-api:
  iss  = https://auth.example.test
  aud  = https://billing-api.example.test
  sub  = billing-user-b52
  scope = billing.read
```

Đội orders chỉ có quyền xem **mapping orders subject ↔ order owner**, đội billing có mapping riêng. AS hoặc một identity correlation service có quyền mới được phép liên kết khi thực sự cần.

**Đổi tên principal không đủ** nếu AS vẫn trả global `sub`/email trong metadata và logs ghi các field đó. Privacy control phải áp dụng **từ AS disclosure policy, mapping, cache và observability**.

### Một request bị từ chối đúng

Token introspection cho orders:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "sub": "orders-user-7c2",
  "exp": 1893456000
}
```

Request đọc order 42 thuộc `orders-user-88a`:

```text
Token active:                 PASS
Issuer/audience:              PASS
Scope orders.read:            PASS
Principal name:               orders-user-7c2
Order owner:                  orders-user-88a
Object authorization:         DENY
```

Đây là ví dụ quan trọng: **tên principal đã được xác thực và scope đúng, nhưng vẫn không có quyền đọc bản ghi cụ thể**.

## 37. Checklist review tên principal trước production

| Kiểm tra | Bằng chứng mong đợi |
| --- | --- |
| `getName()` lấy từ nguồn nào? | Mô tả introspector/principal mapper và test |
| AS có cung cấp `sub` theo contract user-bound không? | RFC 7662 contract test |
| AS có phân biệt user và service principal? | Client credentials/profile tests |
| `username` và email có bị dùng làm owner key không? | Database schema/business policy review |
| Identity namespace có issuer không? | Cross-issuer collision test |
| Identity namespace có tenant/resource scope khi cần? | Cross-tenant tests |
| Subject pseudonym có ổn định trong phạm vi RS? | Tests qua nhiều lần cấp token |
| Có ngăn reuse subject ID gán người khác không? | Identity lifecycle/migration policy |
| Có kiểm `active` và expiry? | Invalid/expired/revoked token integration tests |
| Có kiểm issuer/audience chính xác? | Wrong issuer/audience negative tests |
| Có map scope đúng thành `SCOPE_*` không? | Route authorization tests |
| Có object ownership và delegation checks? | Negative tests với order khác user |
| Subject thiếu/sai kiểu có fail closed? | Introspection contract tests |
| Cache theo token + trust context, không chỉ `sub`? | Cache key/revoke tests |
| AS outage có fallback thành principal giả? | Fault injection, fail-closed tests |
| DPoP/mTLS có kiểm sender proof? | Binding và anti-downgrade tests |
| Principal name/PII có xuất hiện quá mức trong logs? | APM/SIEM/proxy trace review |
| `Authentication` có bị lưu vào static/async lâu dài? | Concurrency/context propagation tests |
| Method security có bị self-invocation bypass? | Proxy/interception tests |
| Spring version/implementation thay đổi có test name mapping? | Regression suite khi upgrade |
| Thêm RS/issuer mới có đánh giá correlation? | Privacy review và trust contract |

Mỗi mục PASS cần có **test hoặc bằng chứng triển khai thực**, không chỉ dựa vào việc gọi đúng tên API của Spring.

## 38. Các hiểu lầm thường gặp

1. **“`Authentication.getName()` luôn trả email của người dùng.”** Không: thường là subject reference/chuỗi được mapper định nghĩa.
2. **“Tên principal chính là access token.”** Sai: token là credential, name là định danh đã xác thực theo model.
3. **“Opaque token giải mã Base64 ra được tên.”** Không nếu opaque là random reference đúng nghĩa.
4. **“`sub` là field RFC 7662 luôn bắt buộc.”** Không: `active` bắt buộc, `sub` tùy chọn theo RFC.
5. **“Nếu `sub` thiếu, cứ dùng `username` hoặc email.”** Không nếu identity contract không cho phép.
6. **“Nếu `sub` thiếu, mọi token đều không hợp lệ theo OAuth.”** Không: token machine-to-machine có thể dùng profile khác.
7. **“`client_id` luôn là tên người dùng cuối.”** Sai: đó là OAuth Client identity.
8. **“Hai issuer trả `sub=42` thì chắc cùng người.”** Sai: namespace issuer khác nhau.
9. **“Cùng principal name thì mọi access tokens có cùng quyền.”** Sai: scope/audience/expiration độc lập theo token.
10. **“Tên principal ổn định chứng minh token chưa revoke.”** Sai: trạng thái do AS/validation cung cấp.
11. **“`SCOPE_orders.read` là một loại principal name.”** Không: đó là Spring GrantedAuthority.
12. **“Đã có `orders.read` là đọc được mọi order.”** Không: cần owner/tenant/delegation policy.
13. **“`authentication.name` có thể dùng làm database key toàn cục không cần issuer.”** Không trong hệ nhiều issuer/trust domain.
14. **“Display name có thể dùng để cấp quyền vì user nhìn thấy trên UI.”** Sai: không phải chứng cứ identity ổn định.
15. **“Đổi tên principal trong Controller là đủ để đổi issuer trust.”** Không: trust và validation ở AS–RS layer.
16. **“Dùng email làm tên principal không có privacy risk vì user tự biết email.”** Sai: logs, downstream có thể liên kết và tiết lộ.
17. **“Pairwise `sub` tự có ở mọi OAuth introspection.”** Không: cần AS profile/mapping.
18. **“Spring `opaqueToken()` luôn tự kiểm đúng `aud` cho mọi API.”** Không: cần contract/validator theo ứng dụng.
19. **“Custom introspector được phép thêm scope để tiện demo production.”** Không: dễ nâng quyền trái phép.
20. **“Principal name từ `@WithMockUser` chứng minh opaque token thật đã introspect.”** Không: đây là fake Authentication của test.
21. **“`opaqueToken()` post-processor luôn gọi test AS.”** Không: có thể bypass HTTP introspection.
22. **“AS timeout thì dùng principal name request trước cho request hiện tại.”** Sai: auth bypass và cross-request leak.
23. **“SecurityContext là kho danh tính vĩnh viễn.”** Không: là ngữ cảnh xác thực tại thời điểm xử lý.
24. **“DPoP/mTLS không cần kiểm vì `getName()` đã trùng.”** Sai: sender-binding độc lập.
25. **“Để raw token làm principal name giúp audit tốt hơn.”** Sai: làm lộ bearer credential.
26. **“JWT và opaque có tên principal nên validator của chúng giống hệt.”** Không: JWT decoder và introspector khác đường xác minh.
27. **“Một tên principal dạng pseudonym luôn ẩn danh tuyệt đối.”** Sai: có thể join với nguồn khác.
28. **“Một lần kiểm owner thành công có thể cache theo user vĩnh viễn.”** Không: quyền có thể thay đổi.

## 39. Câu hỏi tự kiểm tra

1. Trong Spring Security, principal và tên principal khác nhau như thế nào?
2. `Authentication.getName()` và `OAuth2AuthenticatedPrincipal.getName()` thường có quan hệ gì với opaque token?
3. `principal.getAttribute("sub")` khác với `principal.getName()` trong trường hợp custom name như thế nào?
4. `active` và `sub` có vị trí gì trong RFC 7662? Field nào bắt buộc?
5. Khi AS chỉ trả `client_id`, RS nên xử lý thế nào đối với API user-bound?
6. Khi AS trả token `client_credentials`, có nhất thiết một user `sub` không?
7. Vì sao `username`, email và display name thường không phù hợp làm identity key dài hạn?
8. `client_id` và `sub` khác nhau ở đâu trong một user-bound grant?
9. Vì sao hai issuer cùng trả `sub="user-42"` chưa đủ để coi là một người?
10. Tenant/resource-specific namespace giúp ngăn loại lỗi nào?
11. Làm sao dùng resource-specific pseudonym mà vẫn giữ được object authorization ổn định?
12. Vì sao pseudonymization không đồng nghĩa unlinkability tuyệt đối?
13. Cùng một principal nhận hai token có scope khác nhau thì quyền có giống nhau không?
14. `SCOPE_orders.read` là name, role hay GrantedAuthority?
15. `hasAuthority("SCOPE_orders.read")` bảo vệ được gì và không bảo vệ được gì?
16. Trong Service, vì sao cần kiểm `issuer, tenant, subject` thay vì chỉ `authentication.name`?
17. Khi nào nên custom `OpaqueTokenIntrospector` để chọn principal name?
18. Nếu custom mapper gặp `sub` rỗng, vì sao không nên trả `username` dự phòng?
19. Trong ví dụ custom introspector, việc bảo toàn `fromAs.getAuthorities()` có ý nghĩa gì?
20. Nếu token `active:true` nhưng `aud` không dành cho orders-api, cần xử lý gì?
21. Vì sao RS không nên dùng raw token hoặc hash token làm tên user principal?
22. Refresh token có thể đổi raw access token nhưng giữ cùng `sub` như thế nào?
23. Cache introspection theo `sub` thay vì raw token/HMAC gây lỗi gì?
24. Khi AS timeout, vì sao không thể cấp quyền chỉ từ tên principal?
25. DPoP và mTLS tạo điều kiện bổ sung nào ngoài việc có principal name?
26. Vì sao SecurityContextHolder thread-local không phải nơi lưu user hiện tại cho mọi async job?
27. Trình bày một phương án migration giữa hai issuer mà không gán nhầm order.
28. Test `opaqueToken()` của Spring Security Test chứng minh được gì và không chứng minh được gì?
29. Cần test gì để chắc chắn AS trả `sub` và custom mapper tạo đúng `getName()`?
30. Trong case study orders/billing, vì sao khác pseudonym ở hai RS giảm correlation nhưng không xóa được mọi rủi ro privacy?

## 40. Bài tập thực hành: thiết kế principal name cho hệ nhiều tenant

Thiết kế một **Spring Boot orders-api** dùng **opaque OAuth 2.0 access token** với yêu cầu:

- AS `https://auth.example.test` cung cấp introspection theo RFC 7662.
- User requests có `sub` ổn định trong phạm vi `orders-api`; service requests có `client_id` được phân loại rõ.
- `GET /api/orders/{id}` yêu cầu scope `orders.read`, issuer/audience/expiry và quyền trên order/tenant.
- Hai tenant có thể chứa cùng subject string, nhưng không được đọc lẫn dữ liệu.
- AS có thể revoke access token; RS dùng cache introspection dương có TTL giới hạn.
- User đổi email không được mất quyền trên các order hợp lệ.
- Nếu AS lỗi hoặc `sub` thiếu đối với user-bound route, request không được phép đi tiếp.
- Logs không chứa raw token/email, và không tự tạo global tracking identifier nếu không cần.

Yêu cầu nộp:

1. **Sơ đồ** từ Bearer request → introspection → `OAuth2AuthenticatedPrincipal` → `Authentication.getName()` → business authorization.
2. Một **identity contract** mô tả `issuer, tenant namespace, subject/user/service principal, aud, scope, exp`.
3. Ví dụ **Spring `SecurityFilterChain`** và custom `OpaqueTokenIntrospector` chọn principal name đúng contract.
4. Mô hình **composite identity key** cho database orders, không chỉ `sub` trần hoặc email.
5. **Negative tests** cho trùng `sub` giữa tenant/issuer, thiếu `sub`, sai audience, thiếu scope và token revoked.
6. **Integration tests** đi qua introspection test AS thật, không chỉ fake principal trong MockMvc.
7. Thiết kế **cache TTL/revocation và AS outage fail-closed**.
8. Đánh giá **privacy** khi dùng global vs resource-specific principal names, kể cả logs/APM.

**Tiêu chí đạt:** **Tên principal lấy từ nguồn đã xác minh, ổn định đúng phạm vi và không chứa credential/PII không cần thiết**. RS vẫn kiểm **active, issuer, audience, scope, expiration, sender-binding khi có và object-level authorization**, không trộn chủ thể user/service hoặc các tenant, không lạm dụng tên principal làm bằng chứng cấp quyền duy nhất.

**Ghi nhớ:** Trong **Spring Security Resource Server dùng OAuth 2.0 opaque access token**, **tên principal** là chuỗi định danh mà `Authentication.getName()`/`OAuth2AuthenticatedPrincipal.getName()` cung cấp **sau khi token được xác minh**. Tên thường bắt nguồn từ **`sub` trong RFC 7662 introspection metadata nếu AS cung cấp**, hoặc từ **policy principal mapping đã được cấu hình**; nó **không mặc định là email, username, `client_id` hay raw Bearer token**. Phải hiểu **issuer/tenant/resource namespace, user vs service principal, tính ổn định và khả năng liên kết**, đồng thời tách **principal name** khỏi **`GrantedAuthority`/scope**. Dù tên được xác thực, RS vẫn phải kiểm **`active`, issuer, audience, scope, expiration, sender binding khi áp dụng, token revocation/cache và quyền trên bản ghi**; khi thiếu bằng chứng hoặc AS không sẵn sàng, **fail closed**. **Tên principal giúp ứng dụng biết đang xử lý chủ thể nào; không tự quyết định chủ thể đó được làm gì.**
