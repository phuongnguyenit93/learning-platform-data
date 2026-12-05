# Khi nào cần custom OpaqueTokenIntrospector trong Spring Security?

## 1. Câu hỏi kiến trúc: mặc định đã dùng được, có nên viết custom?

Giả sử `orders-api` được viết bằng **Spring Boot / Spring Security** và chấp nhận **opaque access token** do Authorization Server (AS) cấp:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

Resource Server (RS) phải kiểm token đang hoạt động, dành cho đúng API, có scope `orders.read` và người gọi được quyền xem đơn hàng 42. Spring Security có sẵn **`OpaqueTokenIntrospector`** và tích hợp **OAuth 2.0 Resource Server** để gọi **introspection RFC 7662**, không cần tự viết HTTP request ngay từ đầu.

Tuy nhiên có những tình huống:

- AS trả `active:true` nhưng token dành cho **`billing-api`**, không phải `orders-api`.
- RS có hợp đồng yêu cầu `iss`, `aud`, `exp` nhưng AS trả thiếu.
- AS trả scope dưới format/profile riêng, principal name cần namespace rõ.
- Ứng dụng cần hạn chế metadata, giới hạn thời gian gọi AS, hoặc cache kết quả trong ngân sách thu hồi.
- Nhiều issuer/tenant yêu cầu trust policy khác nhau.

Lúc đó đội phát triển thường hỏi: **“Có cần custom introspector không?”** Câu trả lời đúng là **chỉ custom khi có một yêu cầu xác minh hoặc ánh xạ metadata mà tích hợp mặc định không đáp ứng**, và chọn **đúng tầng** để can thiệp.

Bài **“Khi nào cần custom”** thuộc chương **Custom introspector** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module hướng tới hiểu opaque token và JWT, introspection, scope/audience/expiration, revocation, caching và fault tolerance. Bài này là **hướng dẫn ra quyết định** trước khi viết `OpaqueTokenIntrospector` tùy biến, chứ không phải lời khuyên viết custom cho mọi API.

> **Kết luận sớm:** **Ưu tiên cấu hình mặc định + hợp đồng AS–RS rõ ràng.** Khi cần logic riêng, hãy ưu tiên **decorator bọc một introspector đáng tin** thay vì thay thế toàn bộ RFC 7662 client và token validation. **Không đưa authorization theo từng bản ghi vào introspector**.

## 2. Ba câu hỏi phải trả lời trước khi custom

| Câu hỏi | Nếu câu trả lời là... | Hành động ưu tiên |
| --- | --- | --- |
| **Chức năng nào thiếu?** | Chỉ thiếu URI và credential để gọi introspection | Dùng cấu hình Spring Boot có sẵn |
| **Logic cần thêm phụ thuộc token metadata hay HTTP request cụ thể?** | Issuer/audience/exp/claim mapping | Cân nhắc decorator `OpaqueTokenIntrospector` |
| **Logic phụ thuộc order ID, tenant của bản ghi, HTTP method, DPoP proof hoặc peer certificate?** | Quyết định theo request/business data | Đặt ở request validation, authorization hoặc sender-proof layer |

Đặt sai tầng có thể tạo lỗi:

- **Resolver:** chỉ lấy Bearer credential từ request; không biết `sub` hay scope của token opaque.
- **Introspector:** xác minh token và chuyển **metadata có thẩm quyền** thành principal/authorities.
- **Authorization:** kiểm route, scope, ownership, tenant, delegation và hành động cụ thể.
- **HTTP client/transport:** quản lý TLS, timeout, retry, authentication của RS khi hỏi AS.
- **Cache/revocation:** giữ snapshot xác minh trong giới hạn state, clock và SLO.

Một yêu cầu có thể cần **nhiều tầng**, nhưng mỗi tầng nên thực hiện **đúng trách nhiệm**, tránh nối chúng vào một lớp custom khó test.

## 3. Luồng chuẩn của Spring Resource Server với opaque token

```mermaid
flowchart TD
    C[OAuth Client] -->|Authorization Bearer T1| F[BearerTokenAuthenticationFilter]
    F --> B[BearerTokenAuthenticationToken]
    B --> M[AuthenticationManager]
    M --> P[OpaqueTokenAuthenticationProvider]
    P --> I[OpaqueTokenIntrospector]
    I -->|RFC 7662 introspection, caller credential| A[Authorization Server]
    A -->|active + metadata| I
    I --> U[OAuth2AuthenticatedPrincipal]
    U --> T[BearerTokenAuthentication]
    T --> S[SecurityContext]
    S --> Z[Scope, route và object authorization]
    Z --> O[Controller/service]
```

Trong Spring Security **Servlet 6.x**, `BearerTokenAuthenticationFilter` thường dùng `BearerTokenResolver` để trích token rồi đưa nó vào `AuthenticationManager`. Với opaque token, một provider dùng `OpaqueTokenIntrospector` để kiểm token và tạo một **`OAuth2AuthenticatedPrincipal`** chứa attributes, authorities.

Ví dụ **AS response**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "sub": "orders-user-7c2",
  "scope": "orders.read",
  "exp": 1893456000
}
```

**Khi nào custom?** Nếu muốn bắt buộc `iss`, `aud`, `exp` và tên principal hợp đồng riêng, đó là logic **trên metadata sau introspection**; decorator là lựa chọn hợp lý.

**Khi nào không custom?** Nếu muốn biết user có quyền đọc **order 42** hay không, hãy làm ở **business authorization**, không phải token introspection.

## 4. Cấu hình mặc định đủ dùng trong trường hợp nào?

Một ứng dụng đơn giản có AS introspection endpoint đáng tin, quyền Client được quản lý tại AS, hợp đồng metadata phù hợp và **không cần mapping/phép kiểm riêng**:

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

Kết hợp với một `SecurityFilterChain`:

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
class OrdersSecurityConfig {
  @Bean
  SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
  }
}
```

**Điều kiện áp dụng ví dụ:**

1. Mục tiêu là **Spring Boot 3.x / Spring Security 6.x Servlet MVC**, không dùng nhầm API WebFlux.
2. API thật sự **stateless chỉ dựa vào Bearer header**. Nếu có cookie/session/BFF, **không tắt CSRF máy móc**.
3. Credential `client-secret` của RS được inject an toàn qua secret manager; không commit literal.
4. Các request ngoài `/api/**` phải có **security chain/policy phù hợp**, tránh đường không được bảo vệ.
5. **Issuer/audience, metadata bắt buộc, sender-binding và quyền theo đối tượng** vẫn cần được thẩm định. Không suy ra mọi policy đã được kiểm chỉ vì dùng Spring defaults.

Với một **AS giới hạn introspection theo đúng RS caller/audience** và trả đúng metadata, phần lớn nhu cầu cơ bản có thể giải quyết bằng **cấu hình + route authorization + business checks** mà không phải viết lại `OpaqueTokenIntrospector`.

## 5. Decision tree: chọn default, decorator hay extension khác?

```mermaid
flowchart TD
    A[Có yêu cầu mới liên quan xác minh opaque token?] -->|Không| D[Giữ Spring default + contract tests]
    A -->|Có| B{Yêu cầu thuộc tầng nào?}
    B -->|Bearer nằm ở header khác| R[BearerTokenResolver + proxy trust review]
    B -->|AS URI, TLS, credential, timeout| H[Config hoặc HTTP client customization]
    B -->|Metadata issuer/aud/exp/subject/scope| C[Decorator OpaqueTokenIntrospector]
    B -->|Quyền đọc order/tenant cụ thể| Z[AuthorizationManager/method/business policy]
    B -->|DPoP proof, peer certificate| P[Sender-constrained authentication verifier]
    B -->|Lỗi AS nonstandard metadata| N[Ưu tiên sửa AS contract; adapter nếu buộc phải tương thích]
    C --> T[Negative tests + AS contract tests]
    H --> T
    Z --> T
    P --> T
    N --> T
```

**Câu hỏi quyết định cốt lõi:** *Logic này có thể xác minh hoàn toàn chỉ từ token string và metadata đáng tin do AS trả, không cần bản ghi nghiệp vụ hoặc HTTP request cụ thể không?* Nếu có, custom introspector có thể phù hợp. Nếu không, đặt logic ở **layer có đầy đủ ngữ cảnh**.

Đừng custom chỉ vì Spring tạo `principal.getName()` không phải tên người dùng đẹp để hiển thị trên UI. Có thể UI nên lấy **profile đã được phân quyền** thay vì sửa identity dùng cho authorization.

## 6. Ma trận: khi nào nên và không nên custom?

| Nhu cầu | Có nên custom introspector? | Giải pháp thích hợp |
| --- | --- | --- |
| Chỉ cấu hình URI/Client secret `/introspect` | **Không** | Spring Boot properties |
| API cần kiểm `aud=orders-api` | **Có thể** | Decorator kiểm audience, AS caller policy |
| Chỉ chấp nhận issuer trong allowlist | **Có thể** | Decorator hoặc validator trên metadata đã xác minh |
| Hợp đồng yêu cầu `exp`, `nbf`, token type | **Có thể** | Decorator kiểm claim/time/type rõ ràng |
| Đổi tên principal từ subject reference đáng tin | **Có thể** | Principal mapping có kiểm thử |
| Ánh xạ scope hợp lệ thành Spring authorities | **Có thể** | Decorator mapping theo policy, không tự nâng quyền |
| `orders.read` được phép đọc order 42? | **Không** | Business/method/object authorization |
| Xác minh DPoP `htm`/`htu`/`jti` mỗi request | **Không đủ** | Request-bound DPoP proof validator |
| Xác minh peer mTLS cert khớp `cnf` | **Không đủ** | TLS/request layer và token binding validator |
| Giảm thời gian chờ AS | **Có thể cần custom HTTP client** | Timeout/connection pool/retry đúng tầng |
| Caching introspection có TTL/revoke budget | **Có thể** | Cache decorator + invalidation, không fail open |
| AS trả schema không chuẩn | **Bất đắc dĩ** | Ưu tiên sửa AS; adapter có contract và negative tests |
| Token có phạm vi issuer/tenant khác nhau | **Có thể**, nhưng khó | Trusted routing + per-issuer introspector/trust policy |
| Audit không ghi raw Bearer token | **Không nhất thiết** | Gateway/HTTP-client logging/telemetry redaction |
| Chuyển opaque sang JWT | **Không** | `JwtDecoder` + JWT validators; thay trust model |

Một yêu cầu có thể có nhiều yếu tố. Ví dụ **đa issuer + cache + DPoP** là cả một hệ thống xác thực, **không giải quyết được chỉ với `introspect(String token)`**.

## 7. RFC 7662 và hợp đồng AS–RS: đâu là yêu cầu bắt buộc?

**RFC 7662** định nghĩa introspection response. Trong một phản hồi introspection thành công, trường **`active` là bắt buộc**. Các trường như `scope`, `client_id`, `username`, `sub`, `aud`, `iss`, `exp`, `iat`, `nbf`, `token_type` là **tùy chọn theo chuẩn**.

Ví dụ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_T1&token_type_hint=access_token
```

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "scope": "orders.read",
  "sub": "orders-user-7c2",
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "exp": 1893456000
}
```

**AS–RS contract có thể yêu cầu thêm** các fields bắt buộc cho một Resource Server cụ thể. Ví dụ `orders-api` cần `iss`, `aud`, `exp` và `scope` để quyết định tin cậy/route. Khi đó **thiếu bất kỳ trường bắt buộc nào là lỗi xác minh theo contract**, dù RFC 7662 không đòi mọi AS phải trả nó.

**Không được**:

- Coi HTTP 200 là token hợp lệ nếu body `{"active":false}`.
- Biến `active:false` thành `active:true` khi `exp` chưa hết hạn.
- Suy `aud=orders-api` chỉ vì RS đang gửi introspection.
- Dùng `token_type_hint` làm bằng chứng token đúng loại; đây chỉ là **gợi ý** cho AS.
- Tự điền `sub`/`scope` từ request nếu AS không trả.

**Khi nào custom?** Khi Spring default không áp dụng **hợp đồng metadata bắt buộc và validator riêng của RS**; custom phải **thắt chặt việc chấp nhận**, không thêm quyền không có nguồn.

## 8. Trường hợp 1 — Bắt buộc issuer và audience

Một token có thể active tại AS nhưng được cấp cho **một resource khác**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://billing-api.example.test"],
  "scope": "billing.read",
  "sub": "customer-42",
  "exp": 1893456000
}
```

`orders-api` **không** được chấp nhận token này, ngay cả khi `sub` là user tồn tại trong order database.

**Decorator introspector** phù hợp để:

1. Yêu cầu `iss` thuộc **issuer allowlist/trust config**.
2. Yêu cầu `aud` chứa đúng resource identifier đã cấu hình.
3. Yêu cầu `aud` và `iss` là kiểu dữ liệu được AS–RS contract cho phép.
4. Từ chối khi thiếu field, không có fallback từ raw token.
5. Test token của **`billing-api`** và issuer giả cùng `sub`.

**AS cũng nên giới hạn introspection metadata theo caller**, để RS không có quyền xem trạng thái token dành cho resource khác. **RS vẫn nên kiểm chính sách của mình** thay vì chỉ dựa vào sự đúng đắn của cấu hình AS, nhất là khi nhiều issuer/resource cùng chia sẻ endpoint.

## 9. Trường hợp 2 — Kiểm expiration, not-before và clock skew

Một số RS có contract yêu cầu kiểm rõ `exp` hoặc `nbf` từ introspection metadata:

| Trường | Ý nghĩa | Quy tắc điển hình khi không có leeway |
| --- | --- | --- |
| `exp` | Hết hạn tại thời điểm Unix | Token expired nếu `now >= exp` |
| `nbf` | Chưa được dùng trước thời điểm Unix | Token chưa hợp lệ nếu `now < nbf` |
| `iat` | Thời điểm phát token | Không tự là điều kiện hiệu lực trước/sau |
| `expires_in` | TTL tương đối trong token response của grant | Không thay thế `exp` absolute của introspection |

`exp`/`nbf` là NumericDate-like metadata theo RFC 7662 và định nghĩa được tham chiếu; có thể là timestamp dạng number theo profile. Java/Spring có thể convert thành **`Instant`** trong principal attributes; **hãy kiểm kiểu runtime đúng version/implementation**.

**Clock skew** cần được xử lý rõ:

- Đồng bộ đồng hồ AS/RS bằng NTP/chrony/PTP phù hợp.
- Leeway (nếu cho phép) phải **nhỏ, có lý do và được áp dụng nhất quán**.
- **Không bù 5 phút cho mọi token một cách máy móc**, nhất là khi expiry strict/revocation budget ngắn.
- Không dùng local clock leeway để **ghi đè `active:false`** do AS trả.
- Positive introspection cache phải có **TTL nhỏ hơn hạn token còn lại và revocation staleness budget**.

**Khi nào custom?** Khi RS có yêu cầu timestamp chặt hơn mặc định và phải kiểm **một hợp đồng metadata cụ thể**. **Không custom để kéo dài token đã hết hạn chỉ vì Client bị lệch đồng hồ**.

## 10. Trường hợp 3 — Principal name và subject identity policy

Spring thường ánh xạ `sub` từ introspection metadata thành tên principal khi nó được cung cấp. Tuy nhiên **tên principal không tự động là email**, không phải global user ID và không nhất thiết có mặt cho service token.

Ví dụ:

```json
{
  "active": true,
  "sub": "orders-sub-7c2",
  "client_id": "orders-mobile",
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read"
}
```

Nên custom principal mapping khi:

- Một API user-bound **bắt buộc `sub` có kiểu String và không rỗng**.
- Một AS trả subject theo profile riêng, cần chuyển thành **resource-scoped pseudonym** qua mapping được phân quyền.
- Cần phân biệt **user principal** và **service principal** một cách explicit.
- Hệ thống cần chặn **issuer/tenant subject collision** và một identity mapping policy tin cậy.

Không nên custom chỉ để `getName()` hiển thị dễ đọc: UI có thể lấy **display name từ kênh profile có quyền**, còn principal name nên ổn định đúng namespace và không lộ PII không cần thiết.

**Lưu ý:** Với `client_credentials`, AS có thể không trả user `sub`. Đừng mặc định gán `client_id` thành subject của người dùng; nếu ứng dụng hỗ trợ service principal, xây **principal type/contract riêng**.

## 11. Trường hợp 4 — Ánh xạ scope và GrantedAuthority

Với opaque token, Spring thường ánh xạ scope từ introspection thành các **`GrantedAuthority`** có tiền tố `SCOPE_`:

```text
RFC 7662:
  scope = "orders.read orders.write"

Spring:
  SCOPE_orders.read
  SCOPE_orders.write
```

Khi AS sử dụng tên scope từ profile cũ hoặc hệ thống cần **downscope** tại RS, có thể custom authorities:

- Chỉ ánh xạ scope **đã được AS cấp** và đúng issuer/audience.
- Có thể **lọc giảm** authorities theo policy RS (ví dụ RS chỉ dùng `orders.read`).
- Có thể map sang **application authority** nếu có bảng mapping đã kiểm thử, không tự suy wildcard/hierarchy.
- Không thêm `ROLE_ADMIN` hoặc `SCOPE_orders.write` chỉ vì principal có tên `admin` hay Client yêu cầu scope đó.

Ví dụ sai:

```java
// SAI: token active bất kỳ đều trở thành writer.
// authorities.add(new SimpleGrantedAuthority("SCOPE_orders.write"));
```

**Khi nào không custom?** Khi chỉ cần `hasAuthority("SCOPE_orders.read")` thì **default mapping + request authorization** thường đủ. **Đừng đưa ownership/order permission vào authority mapping**, vì chúng thay đổi theo request/tài nguyên.

## 12. Trường hợp 5 — Bắt buộc token type, Client hoặc grant policy

Một AS có thể dùng introspection cho nhiều loại token hoặc nhiều Client:

```text
access token dùng cho orders-api
access token dành cho billing-api
refresh token của Client
token dùng cho internal service
```

Nếu AS chỉ trả `{"active":true}` mà không phân biệt token type/audience phù hợp, RS có nguy cơ **token type confusion**, chẳng hạn refresh token bị trình như Bearer access token.

Một RS có thể yêu cầu thêm:

| Điều kiện | Nguồn tin cậy | Lý do |
| --- | --- | --- |
| `token_type` có giá trị cho phép theo AS contract | Introspection metadata | Chặn sai loại token nếu profile dùng field đó |
| Token thực sự là **access token** | AS state và caller/resource policy | Không chấp nhận refresh token tại business API |
| `client_id` thuộc policy được cấp | AS metadata | Chỉ cho các Client được phép dùng resource |
| `aud` chứa resource hiện tại | AS metadata | Chặn token dùng nhầm API |
| `scope` chứa yêu cầu route | AS grant state | Không tự mở rộng grant |
| Grant/account vẫn active | AS/token state | Xử lý policy khóa/revoke theo hệ thống |

**`token_type_hint=access_token` không phải bằng chứng xác minh loại token**. Client có thể gợi ý sai; AS phải kiểm token state hoặc metadata có thẩm quyền.

**Khi nào custom?** Nếu contract buộc kiểm `client_id`, `token_type` hoặc security epoch mà Spring mặc định không kiểm, decorator có thể thích hợp. Nếu thiếu metadata nguồn, **sửa AS contract hoặc từ chối token**, không suy đoán từ token string.

## 13. Trường hợp 6 — AS trả metadata đặc thù hoặc không tuân RFC

Một AS legacy có thể trả:

```json
{
  "active": true,
  "permissions": ["READ_ORDERS"],
  "user_ref": "legacy-42",
  "tenant_ref": "tenant-7"
}
```

Đây là **extension schema của ứng dụng**, không thay thế các trường RFC 7662 nếu contract yêu cầu `scope`, `sub`, `iss`, `aud` hoặc `exp`. Cần phân biệt:

1. **AS có thể sửa được?** Ưu tiên cập nhật endpoint/adapter tại AS để trả metadata có contract ổn định.
2. **Không thể sửa AS?** Có thể xây adapter chỉ nhận những extension đã được thẩm định và **chuyển đổi thành model nội bộ rõ ràng**.
3. **Extension có thực sự được AS xác thực, gắn token/grant và audience không?** Nếu không, **không dùng để cấp quyền**.
4. **Có nhiều RS nhận mức metadata khác nhau?** AS nên phân quyền disclosure, không trả hồ sơ đầy đủ cho mọi caller.
5. **Có migration/versioning?** Adapter nên có version, tests và ngày loại bỏ.

**Không “normalize” bằng cách lấp mọi field thiếu thành mặc định cho phép**:

```text
if aud missing: assume current resource       # SAI
if scope missing: add all configured scopes    # SAI
if sub missing: use user_id in HTTP header      # SAI
if active missing: assume true                  # SAI
```

Theo RFC 7662, `active` **phải xuất hiện trong response thành công**. Nếu field này bị thiếu, cần coi response không đáp ứng contract, không tự quy đổi thành active. Nếu AS có schema hoàn toàn khác, hãy định nghĩa **giao thức riêng rõ ràng**, không gọi nó là RFC 7662 tuân chuẩn khi chưa đúng.

## 14. Trường hợp 7 — Nhiều issuer, tenant và Resource Server

Mô hình đa tenant có thể có:

```text
Tenant A -> Issuer A -> /introspect A
Tenant B -> Issuer B -> /introspect B
orders-api -> tin cả hai theo policy
```

Với opaque token, token string **không mang thông tin issuer có thể đọc tin cậy**. Vì vậy custom introspector duy nhất được truyền **`introspect(String token)`** thường **không có đủ request context để chọn issuer theo HTTP host hoặc tenant một cách an toàn**.

Một số lựa chọn kiến trúc:

- Mỗi ingress/tenant resource context được **định tuyến bởi hệ thống tin cậy** đến một authentication manager/introspector dành cho issuer đã cấu hình.
- Dùng cơ chế **`AuthenticationManagerResolver`** của Spring Security ở đúng tầng khi cần chọn manager theo request.
- Có một **AS/broker đáng tin** đứng trước để định tuyến opaque token theo state, với caller/resource policy rõ.
- Nếu có introspection endpoint dùng chung, AS có thể xác minh token và trả `iss`/`aud`; RS tiếp tục kiểm allowlist.

**Không lấy `iss` từ raw opaque token, query param hoặc header Client chưa xác minh để xây URL gọi introspection**. Điều này có thể gây **SSRF, token exfiltration và trust confusion**.

**Khi nào custom?** Khi multi-issuer routing/trust policy thực sự phức tạp và không giải quyết được bằng cấu hình các chain/manager; ngay cả vậy cần đặt **request-specific routing ở layer có request context**, không cố nhét hết vào introspector chỉ nhận token string.

## 15. Trường hợp 8 — Resource-specific introspection và metadata disclosure

Hai Resource Server cùng dùng AS:

```text
orders-api -> cần active, aud, scope, sub, exp
billing-api -> cần active, aud, scope, billing-sub, exp
```

AS có thể **xác thực caller và hạn chế response metadata theo từng RS**, tránh cho `orders-api` biết subject/billing metadata không cần thiết.

Custom introspector ở RS có thể thực thi:

- **Field allowlist** khi tạo principal attributes.
- Chặn metadata **không thuộc resource**.
- Chọn **principal name dạng resource-specific pseudonym** nếu AS cấp theo contract.
- Giữ những fields cần cho **sender binding, expiry, issuer/audience, scope**.

Tuy nhiên **lọc sau khi đã nhận response** không xóa việc AS **đã tiết lộ dữ liệu cho RS**. Giới hạn disclosure phải bắt đầu ở **AS introspection caller policy** và kênh TLS/IAM; RS filtering chỉ là **lớp phòng vệ bổ sung**.

Đừng loại `cnf` chỉ vì nó không phải scope: nếu token DPoP/mTLS-bound, RS cần binding metadata để xác minh request. Data minimization phải **tối thiểu nhưng đủ cho security**.

## 16. Những vấn đề không nên xử lý bằng custom introspector

Để quyết định đúng, hãy loại trừ các yêu cầu **không thuộc token introspection**:

| Yêu cầu | Vì sao không nằm ở `OpaqueTokenIntrospector`? | Nơi phù hợp hơn |
| --- | --- | --- |
| Tìm token trong URL, cookie hoặc header khác | Đó là **HTTP credential extraction** | `BearerTokenResolver` và gateway policy |
| Chặn GET đơn hàng 42 của người khác | Phụ thuộc bản ghi và user/tenant entitlement | `AuthorizationManager`, method/service policy |
| Kiểm rate limit theo IP/session | Phụ thuộc request/network context | Gateway/API rate limiter |
| Bảo vệ CSRF cho cookie-based app | Không liên quan token metadata | Spring CSRF/session architecture |
| Kiểm CORS origin | Browser/network policy | CORS configuration và API auth |
| Kiểm DPoP proof `htm`, `htu`, `jti` | Cần method, URL, proof, replay state | DPoP-aware request authentication |
| Kiểm mTLS peer certificate | Cần authenticated TLS channel | TLS layer và binding validator |
| Trả tên hiển thị cho giao diện | Đây là profile presentation data | Profile/UserInfo API có phân quyền |
| Tạo access/refresh token mới | RS không phải AS token endpoint | OAuth Client + Authorization Server |
| Revoke token | Thay token/grant state tại AS | RFC 7009/revocation control plane |
| Đếm business quota per tenant | Cần domain state và transaction consistency | Business authorization/quota service |

**Lý do an ninh:** Một `OpaqueTokenIntrospector` có chữ ký chính là `introspect(String token)`. Nó không mặc nhiên thấy **HTTP method, path, target object, live DPoP proof hoặc peer certificate**. Nếu một kiểm tra cần dữ liệu đó mà lớp introspector không nhận, một “lối tắt” tự khai bằng header có thể tạo **authorization bypass**.

## 17. Thiết kế ưu tiên: decorator thay vì thay cả HTTP introspection

Mẫu khuyến nghị:

```mermaid
flowchart TD
    F[Spring Resource Server Filter] --> C[Custom policy decorator]
    C --> D[Trusted Spring opaque introspector delegate]
    D --> A[AS introspection endpoint]
    A --> D
    D -->|Validated metadata/principal| C
    C --> V{Issuer/aud/exp/sub contract OK?}
    V -- No --> X[Reject token]
    V -- Yes --> P[Mapped principal + original/restricted authorities]
    P --> R[Route/method/object authorization]
```

Decorator giúp:

1. Giữ **HTTP request format, Client authentication, RFC 7662 parsing** tại thư viện đã có.
2. Thêm **invariants của một RS** ở một vị trí dễ test.
3. Từ chối dữ liệu thiếu/sai **mà không sửa raw token hoặc bịa claims**.
4. Tái sử dụng **authorities từ metadata đã xác minh**.
5. Tách **transport failures** khỏi **token policy violations** rõ hơn khi thiết kế error handling.

**Không nên tự viết một RestTemplate call trả luôn `DefaultOAuth2AuthenticatedPrincipal` với `active=true` mặc định**, vì đó là cách dễ bỏ sót authentication của introspection caller, HTTP error handling, schema validation, TLS và authorization.

Vẫn có trường hợp cần implement introspector hoàn toàn mới, chẳng hạn AS sử dụng **một cơ chế xác minh opaque token riêng được tổ chức thẩm định** hoặc một broker nội bộ có contract khác. Khi ấy phải chứng minh **các bất biến tương đương**, không chỉ “API trả JSON là được”.

## 18. Ví dụ Java: decorator kiểm issuer, audience, exp và subject

Ví dụ dùng **Spring Boot 3.x / Spring Security 6.x Servlet**, có thể cần điều chỉnh API/constructor khi nâng cấp phiên bản. `NimbusOpaqueTokenIntrospector` có sẵn trong nhiều phiên bản Spring Security 6.x; triển khai mới hơn có thể cung cấp builder hoặc class thay thế. Điều quan trọng là **pattern và hợp đồng**, không phải phụ thuộc vĩnh viễn vào một constructor.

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
class OrdersOpaqueTokenPolicyConfiguration {

  @Bean
  OpaqueTokenIntrospector policyOpaqueTokenIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String introspectionUri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(
            introspectionUri, clientId, clientSecret);

    String expectedIssuer = "https://auth.example.test";
    String expectedAudience = "https://orders-api.example.test";
    Clock clock = Clock.systemUTC();

    return rawToken -> {
      // Giao active/HTTP introspection cho delegate đáng tin.
      OAuth2AuthenticatedPrincipal validated = delegate.introspect(rawToken);
      Map<String, Object> claims = validated.getAttributes();

      Object rawIssuer = claims.get("iss");
      Object rawSubject = claims.get("sub");

      if (!(rawIssuer instanceof String issuer) ||
          !expectedIssuer.equals(issuer) ||
          !audienceIncludes(claims.get("aud"), expectedAudience) ||
          !expiresInFuture(claims.get("exp"), clock) ||
          !(rawSubject instanceof String subject) ||
          subject.isBlank()) {
        throw new BadOpaqueTokenException(
            "Opaque token failed the resource policy");
      }

      // Chỉ tạo tên từ subject đã được AS công bố và contract xác minh.
      // Giữ nguyên authorities do delegate xây dựng; không thêm scope.
      return new DefaultOAuth2AuthenticatedPrincipal(
          subject, claims, validated.getAuthorities());
    };
  }

  private static boolean audienceIncludes(Object value, String expected) {
    if (value instanceof String audience) {
      return expected.equals(audience);
    }
    if (value instanceof Collection<?> audiences) {
      return audiences.contains(expected);
    }
    return false;
  }

  private static boolean expiresInFuture(Object value, Clock clock) {
    Instant expiration;
    if (value instanceof Instant instant) {
      expiration = instant;
    } else if (value instanceof Number epochSeconds) {
      // Ví dụ chấp nhận NumericDate nguyên giây.
      // Hợp đồng fractional NumericDate cần chuyển đổi chính xác hơn.
      expiration = Instant.ofEpochSecond(epochSeconds.longValue());
    } else {
      return false;
    }
    return expiration.isAfter(clock.instant());
  }
}
```

### Tính đúng của ví dụ

- **`delegate.introspect`** phải từ chối token inactive theo thực thi Spring được dùng.
- **`iss`** phải bằng issuer đã cấu hình; không lấy issuer expected từ HTTP request chưa xác minh.
- **`aud`** chỉ chấp nhận string hoặc collection chứa đúng audience; từ chối thiếu/sai kiểu.
- **`exp`** còn trong tương lai; không cấp thời gian thêm bằng một leeway vô điều kiện.
- **`sub`** bắt buộc vì ví dụ giả định **user-bound orders API**; service token cần contract riêng.
- **`validated.getAuthorities()`** giữ kết quả quyền từ delegate, không tự thêm `SCOPE_orders.read`.
- **`DefaultOAuth2AuthenticatedPrincipal`** chỉ tái biểu diễn một identity đã được kiểm; không tự xác minh DPoP/mTLS.

**Giới hạn:** Code này chưa kiểm `nbf`, Client/token type, tenant, object-level rights, revocation budget/cache, sender-binding và đa issuer. Error mapping AS outage cũng cần thiết kế thêm. Ví dụ hoàn chỉnh ở mức **một policy minh họa có thể biên dịch theo Spring Security phiên bản phù hợp**, không phải cấu hình production copy-paste.

## 19. Cách đăng ký custom introspector trong Spring Security

Một bean `OpaqueTokenIntrospector` có thể được Spring Boot dùng khi Resource Server opaque support được bật và auto-configuration **back off** theo điều kiện của phiên bản. Ngoài ra, Spring Security DSL có điểm cấu hình introspector tường minh:

```java
@Bean
SecurityFilterChain apiSecurity(
    HttpSecurity http,
    OpaqueTokenIntrospector policyOpaqueTokenIntrospector) throws Exception {
  return http
      .securityMatcher("/api/**")
      .authorizeHttpRequests(auth -> auth
          .requestMatchers("/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyRequest().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(opaque -> opaque
              .introspector(policyOpaqueTokenIntrospector)))
      .build();
}
```

Đoạn này chỉ tập trung vào **đăng ký introspector**, giả định các imports/beans tương ứng đã có. Trong hệ có nhiều `SecurityFilterChain`, hãy xác nhận **chain nào sử dụng introspector nào**. Nếu DSL chỉ định instance khác với bean đang test, code custom có thể **không được gọi**.

### Một lưu ý thực tế về Spring Boot properties

Khi custom bean/introspector được tạo thủ công, không nên giả định **mọi property `spring.security.oauth2.resourceserver.opaquetoken.*` sẽ tự được áp dụng** như khi dùng auto-configuration. Ví dụ nếu tự khởi tạo HTTP client, **timeout/TLS/credential configuration** phải được kiểm.

Với nhiều phiên bản Spring Security, một **`SpringOpaqueTokenIntrospector` builder** có thể là lựa chọn thay thế `NimbusOpaqueTokenIntrospector`; API cụ thể thay đổi theo version. **Dùng đúng dependency/BOM và integration test** để tránh nhầm class và constructor.

## 20. Custom mapping authorities mà không tự nâng quyền

Giả sử RS muốn giới hạn authorities chỉ còn scopes được phê duyệt:

```text
AS grant:
  scope = "orders.read billing.read"

orders-api configured allowlist:
  orders.read

Result at orders-api:
  SCOPE_orders.read
```

Một decorator có thể **lọc giảm** authorities:

```java
import java.util.Set;
import java.util.List;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

OAuth2AuthenticatedPrincipal narrowToOrdersRead(
    OAuth2AuthenticatedPrincipal fromAs) {
  Set<String> granted = fromAs.getAuthorities().stream()
      .map(GrantedAuthority::getAuthority)
      .collect(java.util.stream.Collectors.toSet());

  List<GrantedAuthority> allowed = granted.contains("SCOPE_orders.read")
      ? List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
      : List.of();

  return new DefaultOAuth2AuthenticatedPrincipal(
      fromAs.getName(),
      fromAs.getAttributes(),
      allowed);
}
```

Chức năng này **không phát thêm scope**. Tuy nhiên, nếu RS phải chặn token chứa scope không được phép theo contract, việc chỉ lọc authority có thể chưa đủ: **token policy validator nên từ chối** token đó.

Các vấn đề cần kiểm:

1. Đúng **scope thực sự được AS cấp**, không dùng requested scope của Client.
2. Exact match và case-sensitive; không dùng `contains("orders.read")` trên chuỗi `orders.readall`.
3. Không biến `client_id`, `sub`, hoặc username `admin` thành `ROLE_ADMIN`.
4. Nếu roles khác scopes, cần định nghĩa **mapping roles** riêng và nguồn có thẩm quyền.
5. Khi principal/service token có contract khác, tránh cùng một tên authority mang nghĩa không nhất quán.
6. Route/method security còn phải kiểm **quyền trên từng đối tượng**.

**Không custom introspector chỉ để tránh viết `hasAuthority("SCOPE_orders.read")` ở security chain.** Đó là quyền route và có API Spring sẵn.

## 21. Custom Principal naming: đừng lấy email làm identity key

AS có thể trả:

```json
{
  "active": true,
  "sub": "user-global-123",
  "username": "alice",
  "email": "alice@example.test",
  "scope": "orders.read"
}
```

Nếu cần dùng **`sub` ổn định trong phạm vi resource**, một mapper có thể chọn principal name theo subject đã được xác minh. Nhưng:

- **Email** có thể đổi và là PII; không nên dùng làm khóa ownership dài hạn.
- `username` không mặc định có namespace toàn hệ thống.
- `sub` từ issuer A không đồng nhất `sub` cùng chuỗi của issuer B.
- Tên principal **không thay `iss`, tenant và quyền trên đối tượng**.
- Nếu muốn pseudonym theo RS, AS hoặc mapping service được bảo vệ nên cấp/định nghĩa; không tự biến đổi bằng hash không có chính sách.

Một model identity cho database có thể là:

```text
owner_identity = {
  issuer: "https://auth.example.test",
  tenant: "tenant-7",
  subject_ref: "orders-sub-7c2"
}
```

Một name string ở Spring có thể chỉ là một **representation thuận tiện**, không phải khóa tổng hợp đầy đủ. Business service cần **identity context đúng namespace** khi kiểm owner.

**Privacy:** Lọc email ra khỏi attributes sau introspection có thể giảm rủi ro log ở RS, nhưng nếu AS đã gửi email không cần thiết, **AS disclosure policy vẫn phải được sửa**. Không trả `principal.getAttributes()` nguyên vẹn tới Client.

## 22. Không để custom introspector trở thành authorization service

Đoạn code sau là anti-pattern:

```java
// KHÔNG KHUYẾN NGHỊ: resource-specific business rule phụ thuộc orderId
// nhưng introspector chỉ nhận token, không có object/request context.
OpaqueTokenIntrospector introspector = rawToken -> {
  // if (currentOrderId == 42) { ... } // lấy từ thread-local/global?
  throw new UnsupportedOperationException("Do not put order authorization here");
};
```

Quyền theo tài nguyên phải được kiểm ở tầng có **object ID, tenant, operation và dữ liệu kinh doanh có thẩm quyền**:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {

  @PreAuthorize(
      "hasAuthority('SCOPE_orders.read') " +
      "and @orderAccessPolicy.canRead(#orderId, authentication)")
  public OrderDto readOrder(String orderId) {
    return findOrder(orderId);
  }

  private OrderDto findOrder(String id) {
    throw new UnsupportedOperationException("Business implementation required");
  }
}
```

`orderAccessPolicy` là **custom bean của ứng dụng**, không phải thư viện có sẵn. Nó phải kiểm **issuer, tenant, ownership/delegation**, không chỉ so `authentication.getName()` với một chuỗi trong request.

**Lý do tránh đặt trong introspector:** authentication của cùng một token có thể được cache và tái sử dụng qua nhiều request, nhưng quyền đọc order 42 **khác** quyền đọc order 43 và có thể thay đổi trong lúc token còn active.

## 23. HTTP client customization: timeout, TLS và caller authentication

Một lý do thường được gọi là “cần custom introspector” thực chất là **tùy chỉnh HTTP client gọi AS**:

- TLS trust store/hostname verification, proxy, mTLS Client credential.
- Timeout kết nối/đọc, connection pooling, keep-alive.
- Circuit breaker, retry có giới hạn, backoff.
- AS introspection caller auth bằng Basic, mTLS hoặc cơ chế được AS hỗ trợ.
- Header/JSON schema logging redaction.
- Observability cho latency và tỷ lệ lỗi theo AS/region.

Nếu implementation Spring được dùng có **builder/RestOperations/WebClient customization**, hãy tùy biến ở đó trước khi tự triển khai toàn bộ endpoint RFC 7662.

| Điều kiện | Phương án |
| --- | --- |
| Chỉ cần URI và `client_secret_basic` | Properties mặc định nếu đáp ứng contract |
| Cần CA/mTLS/proxy riêng | HTTP client đáng tin cấu hình rõ TLS |
| Cần deadline p99 | Timeout/connection pool + fault tests |
| Cần bearer introspection? | Đúng profile AS/caller; không trộn token đang introspect với credential caller |
| Cần AS-specific headers | Chỉ khi contract có, không đưa user PII/raw token vào custom headers |

**Không**:

- Tắt TLS certificate verification cho dễ kết nối staging.
- Đặt RS client secret ở URI query/log.
- Lấy introspection endpoint từ token string chưa xác minh.
- Retry `active:false` cho tới khi trở thành true.
- Tự fallback sang một AS khác không nằm trong trust allowlist.

Một **custom introspector** không khắc phục được việc AS bị compromise hoặc secret manager phát sai credential; đó là rủi ro thuộc **trust infrastructure**.

## 24. Phân loại lỗi: invalid token khác AS outage

Có ít nhất ba nhóm:

| Kết quả | Ý nghĩa | RS xử lý |
| --- | --- | --- |
| HTTP 200, `{"active":false}` | Token không được AS xem là active trong ngữ cảnh caller | Authentication thất bại |
| HTTP 200, `active:true` nhưng thiếu `aud`/`iss`/`exp` cần thiết | Token không đạt RS policy | Từ chối theo contract |
| HTTP timeout/5xx, DNS/TLS failure, credential RS bị AS từ chối | Không thể xác minh hoặc lỗi dependency/config | **Fail closed**, có telemetry/operational handling riêng |

Decorator nên giữ **rõ nguyên nhân**:

```text
BAD_TOKEN_OR_POLICY:
  inactive token, wrong audience/issuer, expired,
  missing required subject, token type mismatch
  => do not authenticate

VERIFICATION_UNAVAILABLE:
  AS timeout, 5xx, DNS/TLS, RS caller secret failure
  => do not authenticate
  => alert/retry policy/operational response

AUTHENTICATED_BUT_FORBIDDEN:
  no required scope, wrong object owner/tenant
  => authorization rejects
```

**Không catch tất cả ngoại lệ rồi trả principal có quyền hoặc `active:true`**. Cũng không coi HTTP 401 từ **introspection endpoint do RS credential sai** là bằng chứng token của **user** đã bị revoke.

### HTTP 401, 403 và 503 trong Spring

- Invalid/missing Bearer credential thường có thể phản hồi **401** và `WWW-Authenticate`.
- Token đã xác thực nhưng thiếu authority thường bị **403**.
- Introspection outage có thể được phản hồi **503** theo contract để Client nhận biết lỗi hạ tầng.

Tuy nhiên **Spring Security không mặc nhiên bảo đảm mọi lỗi AS được map thành 503**. Muốn điều này phải có **exception classification và filter/entrypoint/error handling** đúng phiên bản Spring; không chỉ tạo subclass ngoại lệ ở decorator rồi cho rằng HTTP status sẽ đúng. **Không công bố raw token hoặc caller secret trong error response**.

## 25. Cache decorator: khi hiệu năng là lý do custom

Một opaque Resource Server có thể gọi AS mỗi request. Caching introspection giảm latency nhưng làm tăng **cửa sổ chấp nhận token bị thu hồi**. Nếu framework/architecture chưa có cache đáp ứng nhu cầu, một **decorator có cache** có thể phù hợp.

```mermaid
flowchart TD
    R[Spring Resource Server] --> K{Cached validation còn hợp lệ?}
    K -- Yes --> M[Snapshot đã kiểm contract]
    K -- No --> A[Trusted AS introspection]
    A --> V{Active và RS policy OK?}
    V -- No --> X[Reject, no positive caching]
    V -- Yes --> T[Compute bounded TTL]
    T --> S[Store minimum metadata by scoped key]
    S --> M
    M --> B[Authentication + per-request authorization]
```

Những bất biến cần kiểm:

1. **Cache key theo token**, không chỉ `sub` vì hai token cùng user có thể khác scope, expiry, audience.
2. Không lưu raw token như một cache key bị log/inspect rộng rãi; dùng **HMAC fingerprint nội bộ** nếu phù hợp.
3. Key có thêm **issuer, caller/RS identity, tenant, trust epoch** nếu các chiều này ảnh hưởng metadata/policy.
4. TTL dương không vượt **`exp` còn lại**, revocation staleness budget và giới hạn của RS.
5. Cache chỉ giữ **đúng metadata cần cho xác minh**; không lưu full user profile vô hạn.
6. Token `active:false` không tự biến thành `active:true` khi AS lỗi.
7. **Negative caching** cần TTL/rủi ro rõ, không coi timeout là “negative token result”.
8. Có strategy invalidation khi **revoke, grant change, issuer suspension hoặc policy epoch**.
9. Caching introspection không thay **object-level authorization** và không bỏ qua sender proof mỗi request.

```text
positive_cache_ttl = min(
  configured_max_ttl,
  remaining_token_lifetime_if_exp_known,
  allowed_revocation_staleness,
  privacy_retention_limit,
  trust_policy_limit
)
```

Nếu `exp` optional và không có, cần **hợp đồng yêu cầu `exp`**, hoặc chọn TTL cực bảo thủ/không cache theo security policy; không suy thời hạn từ raw opaque token.

### Monotonic vs wall clock

Dùng **đồng hồ wall time được đồng bộ** để so `exp`/`nbf`. Dùng **monotonic time** cho countdown TTL khi runtime/cache cho phép, tránh clock jump làm TTL bất thường. Trong cache phân tán, phải hiểu **TTL semantics của backend** và độ trễ invalidation.

**Không mở rộng TTL khi AS outage để “giữ uptime”** nếu điều đó vượt ngân sách xác minh và thu hồi đã phê duyệt.

## 26. Revocation: custom introspector không thể thay AS state

Khi AS revoke `T1` theo chính sách, một introspection call mới có thể trả:

```json
{
  "active": false
}
```

Custom introspector **không được** ghi đè:

```text
if cachedPrincipal.name != null:
  active = true   # SAI sau revoke / timeout nếu cache không còn hợp lệ
```

**Revocation (RFC 7009)** thay **state tại AS** hoặc grant liên quan. RS quan sát qua introspection, cache expiration hoặc cơ chế invalidation. Một lớp custom chỉ có thể **tối ưu propagation/validation**, không tự tuyên bố revoke AS đã có hiệu lực ở mọi RS nếu state/replicas chưa đồng bộ.

Ví dụ chuỗi thời gian:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Introspection cache
    participant A as Authorization Server
    A->>A: Revoke T1, commit token state
    C->>R: Bearer T1
    R->>K: Lookup T1
    alt Cache positive chưa hết TTL
        K-->>R: Snapshot active=true cũ
        Note over R: Có thể stale trong ngân sách đã duyệt
    else Cache miss / expired
        R->>A: Introspect T1
        A-->>R: active=false
        R-->>C: Reject invalid token
    end
```

Đo **revocation commit → request cuối cùng được RS chấp nhận**, không chỉ đo thời điểm database set `revoked_at`. Với nhiều AS replicas hoặc RS regions phải xét **replication lag, cache và clock skew**.

**Nếu yêu cầu revoke gần như tức thời**, cân nhắc **invalidation bus, polling state, TTL rất ngắn hoặc không cache ở endpoint nhạy cảm**, chứ không hứa decorator đơn lẻ luôn bảo đảm instantaneous revocation.

## 27. DPoP và mTLS: custom introspector có thể kiểm gì, không kiểm gì?

**DPoP RFC 9449** và **mTLS certificate-bound token RFC 8705** liên kết access token với khóa hoặc chứng chỉ của Client. Introspection response có thể trả **`cnf`** theo profile:

```json
{
  "active": true,
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "cnf": {
    "jkt": "<public-key-thumbprint>"
  }
}
```

Một custom introspector có thể:

- Yêu cầu `cnf` **có mặt và đúng kiểu** theo token/profile.
- Giữ metadata binding trong principal/validation snapshot.
- Từ chối token thuộc profile không được RS hỗ trợ.

Nhưng một `introspect(String token)` **không tự đủ dữ liệu để xác minh**:

- DPoP proof JWT được ký đúng khóa hay không.
- `htm`/`htu` có khớp method/target URL hiện tại không.
- `ath` có gắn proof với access token vừa trình không.
- `jti` đã dùng lại ở một node khác chưa, nonce/`iat` có hợp lệ không.
- Peer TLS certificate thực của request có khớp `cnf["x5t#S256"]` không.

Đó là các phép kiểm **request- và transport-bound**. **Không giải quyết bằng cách lấy Client-supplied `X-Client-Cert` làm nguồn tin hay rewrite `Authorization: DPoP` thành Bearer**.

**Khi nào không custom introspector?** Nếu chỉ cần triển khai DPoP/mTLS cho một hệ, hãy ưu tiên **profile-aware authentication components** và xác minh binding ở đúng layer; introspector chỉ là một phần cung cấp metadata.

## 28. Custom với Reactive WebFlux: dùng interface khác

Trong **Spring WebFlux**, Resource Server dùng **reactive stack**, không dùng `HttpSecurity`/`OpaqueTokenIntrospector` Servlet trực tiếp. Các thành phần cần biết:

| Servlet MVC | Reactive WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `BearerTokenResolver` | `ServerAuthenticationConverter` cho Bearer |
| `OpaqueTokenIntrospector` | **`ReactiveOpaqueTokenIntrospector`** |
| Thread-local `SecurityContextHolder` | Reactor Context cho SecurityContext |

Reactive configuration định hướng:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain webFluxResourceServer(ServerHttpSecurity http) {
  return http
      .authorizeExchange(exchange -> exchange
          .pathMatchers("/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyExchange().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(Customizer.withDefaults()))
      .build();
}
```

**Không dùng một blocking Servlet introspector trong reactive event loop** như thể là nonblocking. Nếu cần custom WebFlux, dùng **`ReactiveOpaqueTokenIntrospector`** và HTTP client reactive phù hợp, thiết kế timeout/cancellation/backpressure và test với `WebTestClient`.

Các bất biến **issuer, audience, scope, expiry, token state, cache/revocation và object authorization** không thay đổi chỉ vì stack là reactive.

## 29. Custom opaque introspector khác custom JWT decoder

Spring Security hỗ trợ hai đường:

| Thuộc tính | Opaque access token | JWT access token |
| --- | --- | --- |
| Resource Server configuration | `opaqueToken(...)` | `jwt(...)` |
| Thành phần xác minh | `OpaqueTokenIntrospector` / reactive tương ứng | `JwtDecoder` / reactive tương ứng |
| Metadata | AS introspection | Claims đã verify signature/trust |
| Network dependency | Thường cần AS khi cache miss | Có thể validate cục bộ khi key/metadata đã tin |
| Revocation sớm | AS state/invalidation/cache | Cần revocation state bổ sung nếu cần revoke trước `exp` |
| Scope mapping | Introspection response → authorities | Verified JWT claims → authorities |
| Tùy biến | Decorator, response policy, cache HTTP | Claim validators, decoder, converter, key/trust policy |

Không chọn JWT decoder chỉ vì một opaque token **trông giống Base64 hoặc có dấu chấm**. Token format/profile phải được issuer/resource đăng ký và xác minh theo **trusted configuration**.

JWT **JWS được ký không đồng nghĩa payload được mã hóa**. Opaque reference giảm việc lộ metadata trực tiếp từ raw token, nhưng introspection/cache/logs vẫn có thể tiết lộ `sub`, `client_id` hoặc PII.

**Khi nào cần custom JWT** là bài toán khác với **“khi nào cần custom OpaqueTokenIntrospector”**. Trộn chúng thành “try JWT, nếu lỗi thử opaque, nếu cả hai lỗi cho qua” là một thiết kế fallback nguy hiểm nếu không có profile/issuer selection được thẩm định.

## 30. Quan sát và privacy: custom code không được log raw token

Một decorator thường là nơi developer thêm debug:

```java
// KHÔNG DÙNG:
// log.debug("Introspecting token {}", rawToken);
// log.debug("Introspection response {}", validated.getAttributes());
```

Rủi ro:

- **Raw bearer token** là credential có thể dùng lại khi token active.
- Introspection attributes có thể chứa **`sub`, email, client_id, scope, aud, tenant và cnf**.
- HTTP introspection **Authorization: Basic** chứa credential RS, `token` trong form body chứa bearer token.
- Exception stack trace/HTTP client debug có thể vô tình dump request headers và bodies.

Audit event có thể chỉ cần:

```json
{
  "event_id": "evt-401a",
  "request_id": "req-93ad",
  "issuer_ref": "auth-primary",
  "rs_ref": "orders-api",
  "decision": "rejected",
  "reason_code": "AUDIENCE_MISMATCH",
  "policy_version": "orders-token-v3"
}
```

Đây là schema **minh họa**, không phải tiêu chuẩn RFC. Nếu cần correlation theo token, có thể tính **HMAC fingerprint nội bộ** với khóa telemetry riêng và retention/IAM thích hợp, nhưng fingerprint ổn định vẫn tạo **khả năng liên kết hành vi**.

### Metrics hữu ích

| Metric ứng dụng | Ý nghĩa |
| --- | --- |
| `introspection_requests_total` | Tổng số call AS, phân nhóm result hợp lý |
| `introspection_latency_ms` p50/p95/p99 | Độ trễ xác minh |
| `introspection_inactive_total` | Token inactive thực sự |
| `introspection_policy_rejected_total` | Wrong issuer/audience/exp/subject... |
| `introspection_dependency_failures_total` | Timeout/TLS/5xx/caller credential |
| `introspection_cache_hit_ratio` | Tỷ lệ cache hit và tradeoff |
| `revocation_commit_to_enforced_ms` | Độ trễ chặn thực tế |
| `token_scope_denied_total` | Thiếu scope tại route |

Đây **không phải các metric Spring built-in mặc định**. Không dùng raw token, email hay subject ID làm metric labels cardinality cao.

## 31. Unit test metadata policy trước khi kiểm network

Decorator nên được tách thành **hai phần dễ kiểm thử**:

1. **Delegate:** Xác minh token qua AS và trả `OAuth2AuthenticatedPrincipal`.
2. **Policy:** Kiểm metadata của principal đã được xác minh và tạo principal mới nếu thật sự cần.

Ví dụ tách một phần issuer/audience policy:

```java
import java.util.Collection;
import java.util.Map;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

final class ResourceMetadataPolicy {
  private ResourceMetadataPolicy() {}

  static void requireIssuerAndAudience(
      Map<String, Object> attributes,
      String requiredIssuer,
      String requiredAudience) {
    if (!requiredIssuer.equals(attributes.get("iss"))) {
      throw new BadOpaqueTokenException("Issuer policy failed");
    }
    Object aud = attributes.get("aud");
    boolean matches =
        (aud instanceof String value && requiredAudience.equals(value))
        || (aud instanceof Collection<?> values
            && values.contains(requiredAudience));
    if (!matches) {
      throw new BadOpaqueTokenException("Audience policy failed");
    }
  }
}
```

Test JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

class ResourceMetadataPolicyTest {
  private static final String ISS = "https://auth.example.test";
  private static final String AUD = "https://orders-api.example.test";

  @Test
  void acceptsConfiguredIssuerAndAudienceList() {
    assertDoesNotThrow(() ->
        ResourceMetadataPolicy.requireIssuerAndAudience(
            Map.of("iss", ISS, "aud", List.of(AUD)), ISS, AUD));
  }

  @Test
  void rejectsWrongAudienceEvenIfIssuerMatches() {
    assertThrows(BadOpaqueTokenException.class, () ->
        ResourceMetadataPolicy.requireIssuerAndAudience(
            Map.of("iss", ISS,
                "aud", List.of("https://billing-api.example.test")),
            ISS, AUD));
  }

  @Test
  void rejectsMissingAudience() {
    assertThrows(BadOpaqueTokenException.class, () ->
        ResourceMetadataPolicy.requireIssuerAndAudience(
            Map.of("iss", ISS), ISS, AUD));
  }

  @Test
  void rejectsOtherIssuerWithSameSubject() {
    assertThrows(BadOpaqueTokenException.class, () ->
        ResourceMetadataPolicy.requireIssuerAndAudience(
            Map.of("iss", "https://other-auth.example.test",
                "aud", AUD, "sub", "same-user"),
            ISS, AUD));
  }
}
```

**Những test này chỉ chứng minh logic pure metadata policy**. Chúng **không chứng minh**:

- AS đã trả `active:true` hoặc caller được phép introspect.
- TLS/Basic credential đúng.
- Spring thực sự dùng bean custom đang test.
- `exp`/`nbf`, `scope`, `cnf` và business policy được thực thi.
- Token đã revoke bị chặn trong thời hạn cam kết.

Để kiểm **toàn bộ decorator**, hãy inject một **fake delegate** trả `OAuth2AuthenticatedPrincipal` được tạo cho test rồi assert kết quả/error; **không dùng fake delegate cho production**.

## 32. Integration test phải đi qua HTTP introspection thực

**Spring Security Test `opaqueToken()` post-processor** giúp tạo principal giả trong MockMvc, hữu ích cho route authorization. Tuy nhiên nó có thể **bỏ qua `OpaqueTokenIntrospector` và cả HTTP Bearer extraction**. Vì vậy, test này không chứng minh custom introspector được dùng:

```java
// Chỉ test authorization với principal giả lập.
// Không coi đây là end-to-end introspection test:
// mvc.perform(get("/api/orders/42").with(opaqueToken()));
```

Để kiểm full flow:

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP integration test
    participant F as Spring Bearer filter
    participant C as Policy introspector
    participant A as Stub AS /introspect
    participant Z as Route & object authorization
    T->>F: GET /api/orders/42 + Bearer test-T1
    F->>C: introspect test-T1
    C->>A: POST /introspect + RS credential
    A-->>C: active=true + trusted metadata
    C->>C: Check iss, aud, exp, sub contract
    C-->>F: Principal + authorities
    F->>Z: SecurityContext
    Z-->>T: Allow hoặc deny theo scope/order
```

Một **mock/test AS HTTP endpoint** cần kiểm:

- Method/URI/TLS và RS caller credential đúng.
- Body là form-encoded `token=...`, không phải JSON tùy tiện nếu theo RFC 7662.
- `active:true`/`active:false` và malformed/empty responses.
- Wrong issuer/audience/expiration/missing subject/scope.
- Timeout/HTTP 5xx/AS caller auth failure.
- Response extension field không được nâng quyền.
- Log HTTP client không chứa raw token hoặc secret.

Sau đó chạy thêm **contract tests với AS test environment thật** nếu team AS độc lập hoặc hỗ trợ mTLS/DPoP/metadata profile riêng.

**Một unit test MockMvc với `@WithMockUser` càng không chứng minh opaque token validation**, vì đó là loại Authentication giả cho test và không đi qua introspection như request thật.

## 33. Test matrix cho quyết định custom introspector

| Test case | Introspection/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Đường mặc định | RS chỉ cần `active` + scope | Default đủ, không viết custom vô cớ |
| Token active đầy đủ | `iss`, `aud`, `exp`, `sub` đúng | Tạo principal với name đúng, giữ scope thực |
| Inactive | `{"active":false}` | Reject, không tạo principal giả |
| Sai issuer | `iss` không nằm trong trust config | Reject |
| Sai audience | Token chỉ dành cho billing | Reject, dù AS trả active |
| Thiếu audience | Không có `aud` theo RS contract | Reject |
| Expired | `exp` ≤ thời gian RS | Reject |
| Thiếu `exp` | RS contract yêu cầu `exp` | Reject |
| `nbf` trong tương lai | Contract yêu cầu kiểm not-before | Reject cho tới khi hợp lệ |
| `iat` trong tương lai | Profile có policy cụ thể | Kiểm theo policy; không tự coi `iat` là `nbf` |
| Scope thiếu | Token active nhưng không có `orders.read` | Protected GET từ chối |
| Scope thay đổi | Grant bị thu hẹp | Không giữ authority cũ vô hạn |
| Token type sai | Refresh token bị trình tại business RS | Reject theo AS type policy |
| Client không được phép | `client_id` ngoài allowlist theo contract | Reject |
| User subject thiếu | User-bound API bắt buộc `sub` | Reject |
| Service token không có user `sub` | `client_credentials` profile hợp lệ | Chỉ service-specific API/policy mới chấp nhận |
| Subject collision | Issuer/tenant khác nhưng cùng `sub` | Không trộn identity |
| Unknown extension | AS trả field mới | Không cấp authority mặc định từ field mới |
| AS timeout | Không có response trong deadline | Fail closed, phân loại outage |
| AS trả 5xx | Không có metadata tin cậy | Fail closed, không cache positive giả |
| RS caller credential sai | AS trả 401/403 tại introspection | Không coi thành user token `active:false` |
| AS trả HTTP 200 malformed | Thiếu `active`/sai kiểu | Reject contract violation |
| Cache hit trong TTL | Metadata cũ còn hiệu lực theo policy | Xác minh per-request quyền/binding |
| Cache stale sau revoke | TTL expired hoặc invalidation event | Không tiếp tục accept stale |
| DPoP proof sai | Token có `cnf.jkt` đúng | Request-bound verifier reject |
| mTLS cert không khớp | `cnf["x5t#S256"]` khác peer cert | Reject, không fallback Bearer |
| HTTP header chứa token | Logger/APM bật | Không ghi raw credential |
| Multi SecurityFilterChain | API chain chọn introspector khác | Test nhận ra nhầm bean/chain |
| Metadata email dư | AS trả full user profile | AS disclosure/RS field allowlist được kiểm |

**Bộ kiểm thử cần có cả positive và negative paths**. Việc custom chỉ nên được phê duyệt khi có **test chứng minh tính cần thiết và không làm suy yếu hành vi mặc định**.

## 34. Case study: khi orders-api thật sự cần custom

Một nền tảng dùng:

- **AS:** `https://auth.example.test`, phát opaque access tokens.
- **RS:** `orders-api` và `billing-api`.
- **Spring:** Boot 3.x, Spring Security Resource Server.
- **Client:** Mobile và background jobs.
- **Business:** User đọc/sửa order theo ownership; nightly jobs xuất báo cáo riêng.

### Trạng thái đầu

AS trả:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://billing-api.example.test"],
  "scope": "billing.read",
  "sub": "customer-42",
  "exp": 1893456000
}
```

Ứng dụng orders ban đầu chỉ khai báo `authenticated()` cho mọi route. Nếu RS không kiểm audience, **active token của billing có thể vượt qua kiểm authentication cơ bản** và tới Controller; đây là rủi ro **cross-resource token confusion**.

### Quyết định về extension points

| Yêu cầu | Giải pháp |
| --- | --- |
| Token tới từ `Authorization` header | Giữ `DefaultBearerTokenResolver` |
| AS caller credential | Spring Boot secret manager + introspection properties |
| `iss` và `aud` phải đúng orders | **Custom decorator introspector** |
| User-bound API bắt buộc `sub` | **Custom naming/metadata policy** |
| Scope `orders.read` | `hasAuthority("SCOPE_orders.read")` ở route |
| User được xem order 42 | **Business authorization** với identity namespace |
| AS response metadata thừa | AS disclosure policy + RS attribute minimization |
| Hạn chế AS calls | Cache decorator nếu SLO/TTL cho phép |
| DPoP-bound token | Request-bound verifier riêng |

### Sau khi áp dụng

Một token hợp lệ của orders:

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

Decorator tạo principal với name `orders-user-7c2`. Spring route `GET /api/orders/**` yêu cầu `SCOPE_orders.read`. Dù qua được hai bước, nếu order 42 thuộc `orders-user-88a`, service vẫn trả access denied. **Đó là sự tách tầng đúng:** introspection policy xác minh **token dành cho API và metadata đáng tin**, business authorization xác minh **đối tượng cụ thể**.

### Trạng thái khi AS lỗi

AS timeout và cache không còn hợp lệ. **Không có trusted metadata mới**; RS không tạo `Authentication` có quyền dựa trên `getName()` của một token cũ. Hệ thống phản hồi theo error contract và **đo incident**, không fallback sang JWT decode hoặc một AS không đáng tin.

## 35. Rollout custom introspector an toàn trong production

Mọi thay đổi ở tầng xác thực đều có **blast radius** lớn, có thể làm mọi API mất quyền hoặc mở quyền sai. Quy trình rollout gợi ý:

1. **Chốt AS–RS contract**: `active`, issuer, aud, scope, exp, optional sub/client_id/cnf, token type.
2. **Kiểm nhu cầu custom**: có yêu cầu bảo mật không giải quyết bằng config/route/method security?
3. **Thiết kế decorator** giữ default validation semantics và chỉ **siết chặt hoặc ánh xạ có kiểm chứng**.
4. **Tách cấu hình per environment**, bảo vệ introspection caller secret, pin trusted AS URI/TLS.
5. **Viết unit + integration/contract tests**, đặc biệt wrong audience, missing fields, outage và revoke.
6. **Đo latency/availability** trên staging bằng test AS; kiểm timeout, connection pool, cache TTL và false rejects.
7. **Shadow evaluation** nếu kiến trúc cho phép: ghi **decision summary không nhạy cảm** của policy mới, không dùng shadow result để cấp quyền, không gửi token sang AS lạ.
8. **Canary/gradual rollout** theo RS pod/region/Client, quan sát 401/403/5xx, introspection p99 và policy reject reasons.
9. **Rollback code** nhưng không rollback secret/issuer trust bị revoke mà không đánh giá; rollback có thể làm mất validator bảo mật vừa thêm.
10. **Document owner và risk acceptance**, theo dõi revocation staleness và cập nhật incident runbook.

### Compatibility không được thành allow-all

Trong quá trình chuyển từ AS legacy:

```text
Legacy: thiếu aud
New: aud=orders-api
```

Không nên “tạm coi mọi token không có aud là orders-api” chỉ để rollout nhanh. Cách an toàn hơn là **AS phát lại token có đủ metadata, tách legacy resource hoặc hạn chế acceptance bởi trust policy được review**, rồi đặt deadline kết thúc.

Nếu rollback custom policy làm **chấp nhận lại token sai audience**, rollback đó có thể **không được phép** về an ninh. Phải phân biệt **availability rollback** với **security regression**.

## 36. Những anti-pattern khi tự viết introspector

1. **“Spring có interface nên ứng dụng nào cũng phải implement.”** Không: default thường đủ.
2. **“HTTP 200 tức token active.”** Sai: RFC 7662 có `active:false`.
3. **“Missing `active` thì mặc định true.”** Sai: response không đạt contract.
4. **“AS timeout thì trả principal guest có scope admin.”** Sai: fail-open.
5. **“Sai audience vẫn cho qua vì issuer đúng.”** Sai: audience ràng buộc resource.
6. **“Dùng `sub` để chọn introspection URL trước khi xác minh.”** Sai với opaque token; dễ SSRF/identity spoofing.
7. **“Từ raw token có thể parse `aud` đáng tin.”** Không khi token opaque reference ngẫu nhiên.
8. **“`token_type_hint` chứng minh đây là access token.”** Sai: chỉ là gợi ý.
9. **“`iat` tự là thời điểm token bắt đầu có hiệu lực.”** Không mặc định; cần `nbf`/contract.
10. **“Cứ cho thêm clock leeway dài để ít 401.”** Có thể mở cửa sổ token quá hạn.
11. **“`active:false` có thể bị ghi đè bằng `exp` còn xa.”** Không.
12. **“Principal name là email nên ghi log mọi nơi.”** Không: PII và subject namespace risk.
13. **“Client ID luôn là người dùng cuối.”** Không: Client/workload identity.
14. **“Cứ thiếu `sub` thì thêm user từ request header.”** Không: header Client không phải nguồn có thẩm quyền.
15. **“Tên principal ổn định chứng minh token chưa revoked.”** Không: tên và token state độc lập.
16. **“AS trả `orders.read` thì map thêm `orders.write` cho tiện.”** Không: nâng quyền trái grant.
17. **“Introspector có thể kiểm quyền trên mọi order.”** Không: cần per-object context.
18. **“Custom introspector không cần test `SecurityFilterChain`.”** Sai: có thể chain khác đang dùng bean khác.
19. **“Cứ thay `Authorization: DPoP` thành Bearer.”** Sai: proof-of-possession downgrade.
20. **“mTLS-bound token chỉ cần token metadata, không cần peer cert.”** Sai: cần sender verification.
21. **“WebFlux có thể gọi blocking Servlet introspector trên event loop.”** Dễ phá throughput.
22. **“Cache theo `sub` là đủ cho mọi token cùng user.”** Sai: scope/aud/exp/revoke khác nhau.
23. **“Positive cache hết TTL vẫn dùng nếu AS outage.”** Không nếu vượt trust/revocation policy.
24. **“Revoke ở AS nghĩa mọi RS cache đã invalid lập tức.”** Không, cần propagation/SLO.
25. **“AS caller 401 nghĩa token người dùng invalid.”** Không: RS credential có thể sai.
26. **“Không log raw token ở Controller thì HTTP client/APM an toàn.”** Không: cần test mọi hop.
27. **“Opaque token không lộ PII trong string thì toàn hệ thống anonymous.”** Không: metadata và logs có thể link.
28. **“Spring `opaqueToken()` và `jwt()` dùng cùng một custom validator.”** Không: hai đường xác minh khác.
29. **“Một test `opaqueToken()` trong MockMvc chứng minh AS introspection chạy.”** Không: test helper có thể bypass network.
30. **“Bọc default bằng catch Exception rồi trả cache cũ là tăng khả năng chịu lỗi.”** Nếu vượt TTL/revocation budget, đó là fail-open.

## 37. Checklist ra quyết định trước khi viết custom

| Câu hỏi | Bằng chứng cần có trước khi custom |
| --- | --- |
| Default introspector thiếu chức năng nào? | Yêu cầu cụ thể và test tái hiện |
| Yêu cầu nằm ở **metadata policy** hay HTTP/business layer? | Architecture decision record |
| AS tuân RFC 7662 về `active`? | Contract test negative |
| Có yêu cầu thêm issuer/audience/expiry không? | Resource trust policy và AS metadata |
| Metadata nào là bắt buộc/tùy chọn? | Versioned AS–RS contract |
| AS giới hạn introspection caller theo RS không? | AS caller authorization test |
| Có thể dùng decorator thay vì tự viết HTTP stack không? | Design review |
| Có giữ đúng token inactive behavior không? | `active:false` test |
| Có bảo toàn scope/authorities từ AS không? | Không elevation test |
| Principal name có namespace rõ? | User/service + issuer/tenant test |
| Code custom có đụng request object/DPoP/mTLS không? | Layer responsibility review |
| Có chắc đúng Bean/chain được Spring sử dụng? | Context/integration test |
| Transport TLS/credential/timeout đã được bảo vệ? | Test AS thực, secret management |
| Caching có TTL theo exp/revoke budget không? | Cache tests và measurement |
| Có phân biệt AS outage với invalid token không? | Fault injection và HTTP mapping |
| Log/APM có thể ghi raw token/PII không? | Trace capture/review |
| Có test đa issuer/tenant? | Wrong issuer/collision negatives |
| Có phương án rollback không mở lại lỗ hổng? | Rollout/risk acceptance |
| Có số đo performance trước/sau? | p95/p99, AS QPS, cache hit ratio |
| Có owner và review trigger khi AS đổi schema? | Contract version/change management |

Nếu mục đầu tiên **không có yêu cầu kỹ thuật cụ thể**, quyết định hợp lý thường là **không custom**, tiếp tục dùng framework integration với kiểm thử và bảo vệ hạ tầng.

## 38. Câu hỏi tự kiểm tra

1. Vì sao không nên implement `OpaqueTokenIntrospector` từ đầu nếu Spring default đủ dùng?
2. `BearerTokenResolver`, introspector và authorization khác trách nhiệm như thế nào?
3. Chọn tầng nào để kiểm ownership của order 42, và vì sao không nên đặt vào introspector?
4. Khi RS phải kiểm `aud=orders-api`, một decorator giải quyết vấn đề gì?
5. Trong RFC 7662, field nào bắt buộc trong response thành công? Các field khác có bắt buộc không?
6. `active:true` có nghĩa token dùng được cho mọi RS không?
7. Vì sao cần kiểm `iss` theo allowlist khi nhiều issuer/tenant?
8. Nếu AS không trả `exp` nhưng RS contract bắt buộc, có nên tự lấy thời hạn từ Client không?
9. `exp`, `nbf`, `iat` và `expires_in` khác nhau thế nào?
10. Leeway có được dùng để bỏ qua `active:false` không?
11. Khi user-bound API thiếu `sub`, khi nào phải reject?
12. `client_credentials` token không có user `sub` có thể hợp lệ trong trường hợp nào?
13. Vì sao name của principal không nên mặc định là email?
14. Có thể lọc giảm Spring authorities theo policy RS không? Khi nào hành động này chưa đủ?
15. Vì sao không được thêm `SCOPE_orders.write` chỉ vì Client xin scope đó?
16. Nếu AS trả `user_ref` và `permissions` đặc thù, ưu tiên sửa ở đâu?
17. Vì sao introspector chỉ nhận token string không phù hợp để chọn AS theo HTTP host chưa tin?
18. Khi nào cần `AuthenticationManagerResolver` thay vì một introspector token-only?
19. Đâu là giới hạn của việc chỉ xóa email khỏi response attributes tại RS?
20. Trong mẫu Java decorator, vì sao giữ `validated.getAuthorities()`?
21. Nếu Spring app có nhiều security chains, test nào chứng minh chain orders dùng introspector custom?
22. HTTP timeout/TLS/caller auth failure khác `active:false` như thế nào?
23. Cache introspection cần key theo những chiều nào khi có nhiều issuer/RS/tenant?
24. Positive cache TTL bị giới hạn bởi những chính sách nào?
25. Khi AS revoke token, vì sao cached `active:true` có thể còn hiệu lực tạm thời?
26. DPoP `htm`/`htu`/`jti` và mTLS peer cert cần request context gì?
27. Vì sao không nên rewrite token DPoP thành Bearer nếu chưa verify proof?
28. Custom introspector Servlet khác `ReactiveOpaqueTokenIntrospector` như thế nào?
29. Nếu RS đổi opaque sang JWT, nên thay đổi component xác minh nào?
30. Vì sao không log raw token để đo cache hit hoặc tính token fingerprint trong public metric label?
31. Unit test metadata policy khác full HTTP introspection integration test ở điểm nào?
32. `opaqueToken()` post-processor trong MockMvc có thể bỏ qua thành phần nào?
33. Khi AS outage, làm sao trả lỗi vận hành mà không cấp quyền chưa xác minh?
34. Case study orders/billing cần custom ở những bước nào, và bước nào không cần?
35. Khi nào nên dừng rollout custom vì làm tăng xác suất fail-open hoặc giảm security?

## 39. Bài tập thực hành: đề xuất custom cho một API thật

Thiết kế **Spring Boot orders-api** nhận opaque access token từ AS có hai audience `orders-api` và `billing-api`. Giả định:

- AS trả RFC 7662 `active`, `iss`, `aud`, `scope`, `sub`, `exp` và tùy chọn `cnf`.
- Spring default đã gọi introspection đúng bằng credential RS qua TLS.
- API đọc đơn hàng yêu cầu `orders.read` và ownership.
- Business không được nhận token dành cho billing.
- AS có thể revoke token, RS muốn cache dương để giảm p99.
- Một số request là service-to-service không có user `sub`.
- System có kế hoạch hỗ trợ DPoP cho mobile Client.

**Hãy nộp:**

1. Một **decision matrix**: yêu cầu nào giải quyết bằng default, decorator, route/method policy, HTTP client hoặc sender verifier.
2. Một **AS–RS contract** với fields bắt buộc theo từng loại principal.
3. Mẫu **`OpaqueTokenIntrospector` decorator** kiểm issuer/audience/exp và ánh xạ name, không tự cấp scope.
4. Cách phân biệt **user vs service principal**, namespace issuer/tenant và principal type.
5. `SecurityFilterChain` dùng `hasAuthority("SCOPE_orders.read")` và một **business policy** kiểm owner.
6. Test **wrong audience, missing exp, missing sub, scope mismatch, revoked token, AS outage**.
7. Thiết kế **cache key/TTL/invalidation** và phép đo revocation end-to-end.
8. Cách triển khai **DPoP proof verification ngoài introspector** mà không hạ cấp thành Bearer.
9. Checklist **TLS/secret management, redaction, metrics** và kế hoạch rollout/canary/rollback.

### Tiêu chí đánh giá

- Custom chỉ tồn tại khi nó **giải quyết yêu cầu thực và đúng layer**.
- AS/RS đều bảo vệ introspection caller và audience.
- Mọi token **không đạt issuer/audience/expiry/subject/scope policy** bị từ chối.
- Không có đường **fail-open** khi AS timeout/cache hết hạn.
- **Quyền theo từng order** được kiểm ở business layer.
- Sender proof DPoP/mTLS không bị bỏ.
- Có **test evidence và vận hành quan sát được**, không chỉ một demo “200 OK”.

## 40. Tóm tắt quy tắc quyết định

Để chọn có nên custom `OpaqueTokenIntrospector`, hãy áp dụng theo thứ tự:

```text
1. Default Spring + RFC 7662 AS contract có đáp ứng yêu cầu?
   YES -> Không custom.

2. Thiếu kiểm metadata của token (iss/aud/exp/nbf/type/sub)?
   YES -> Decorator bọc trusted introspector, reject sai/thiếu.

3. Cần đổi principal name hoặc authorities từ metadata có thẩm quyền?
   YES -> Mapping có contract, không tự tăng grant.

4. Cần TLS/proxy/timeout/caller authentication khác?
   YES -> HTTP client/configuration đúng tầng.

5. Cần kiểm owner/tenant/object/HTTP method/DPoP/mTLS proof?
   YES -> Authorization hoặc request-bound sender verifier.

6. Cần cache hoặc giảm độ trễ?
   YES -> Cache TTL/revocation/trust context/fail-closed.

7. Bất kỳ thay đổi nào:
   -> Negative tests + integration contract + rollout plan.
```

**Ghi nhớ:** **Chỉ custom `OpaqueTokenIntrospector` khi Spring Security default không đủ để xác minh hoặc ánh xạ metadata đáng tin theo hợp đồng AS–RS**. Những trường hợp điển hình là **kiểm issuer/audience/expiration/token type/subject bắt buộc**, **mapping principal/authorities có kiểm chứng**, **adapter metadata AS đặc thù** hoặc **caching/fault policy giới hạn rõ**. Ưu tiên **decorator bọc introspector chuẩn**, không viết lại HTTP RFC 7662 khi không cần; **không bao giờ** tự đổi `active:false` thành true, bịa scope/subject hay chấp nhận stale cache vô hạn. Đặt **route/object authorization, HTTP credential extraction, DPoP/mTLS proof, TLS/transport và secret management** đúng tầng. Với opaque token, **khả năng thu hồi và quyền sử dụng phụ thuộc AS state, introspection, cache TTL và policy RS**; mọi lỗi xác minh phải **fail closed**, có test negative, audit tối thiểu và kế hoạch triển khai. **Đôi khi quyết định an toàn nhất là không viết custom.**
