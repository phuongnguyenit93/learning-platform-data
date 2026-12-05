# Cấu hình introspection riêng cho nhiều Resource Server

**Chương:** Nhiều resource server  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, một **Authorization Server (AS)** có thể cấp **opaque access token** cho nhiều **Resource Server (RS)**: API đơn hàng, thanh toán, hồ sơ, báo cáo và các dịch vụ nội bộ. Vì opaque token là credential không tự mô tả, mỗi RS cần một cách **xác minh token có hiệu lực** — thường là gửi `POST` đến **token introspection endpoint** theo **RFC 7662**. Câu hỏi quan trọng không chỉ là *“làm sao gọi introspection?”*, mà còn là:

> **RS nào được hỏi AS nào, dùng danh tính/credential nào, được nhận metadata nào, và chấp nhận token dành cho audience nào?**

**Cấu hình introspection riêng** nghĩa là thiết kế các cấu hình xác thực token theo **ranh giới tin cậy của từng RS** thay vì chia sẻ tùy tiện một HTTP client, một client secret, một validator audience hay một cache trạng thái token trên toàn hệ thống. Hai RS có thể cùng gọi một URI introspection nhưng sử dụng **credential và quyền truy vấn khác nhau**; hoặc mỗi RS thuộc một AS/tenant khác nhau, yêu cầu endpoint, TLS, thời hạn, caching và chính sách lỗi riêng.

Bài viết tập trung vào **Spring Security Servlet Resource Server** với `OpaqueTokenIntrospector`, nhiều `SecurityFilterChain`, cấu hình qua application properties, giới hạn audience/scope/tenant, cách tránh *confused deputy*, phân biệt RS và OAuth Client, các phương án qua API Gateway, phân vùng cache, resilience, revocation và kiểm thử lỗi phân tuyến. **Mục tiêu bảo mật:** token hợp lệ cho một API không tự trở thành vé truy cập các API khác.

> **Giả định phiên bản:** ví dụ theo Spring Security **6.5+ / 7.x** với Spring Boot hỗ trợ `oauth2ResourceServer(...opaqueToken(...))` và `SpringOpaqueTokenIntrospector`. Một số constructor/builder/HTTP connector có thể khác theo BOM; kiểm tra Javadoc và biên dịch trong STEP kiểm thử của dự án. Không nên sao chép Servlet `SecurityFilterChain` vào ứng dụng WebFlux; WebFlux dùng `SecurityWebFilterChain` và `ReactiveOpaqueTokenIntrospector`.

## 1. Phân biệt Authorization Server, Resource Server và OAuth Client

Ba vai trò dễ bị lẫn khi cấu hình:

| Vai trò | Ví dụ | Trách nhiệm |
|---|---|---|
| **Authorization Server (AS)** | `auth.example.test` | Phát token, quản lý grant, expiration/revocation và công bố introspection endpoint. |
| **OAuth Client** | `orders-web`, `mobile-app` | Xin access token theo grant phù hợp và dùng token để gọi API. |
| **Resource Server (RS)** | `orders-api`, `payments-api` | Nhận bearer/sender-constrained access token, xác thực bằng introspection và kiểm quyền truy cập tài nguyên. |

**Hai danh tính không được nhầm:**

```text
client_id trong introspection response:
    OAuth Client ban đầu nhận access token, ví dụ "orders-web".

client-id + client-secret ở cấu hình RS introspection:
    Credential riêng của "orders-api" để hỏi AS.
```

Một response có `client_id: "orders-web"` **không** chứng minh caller là `orders-api`, và credential introspection của `orders-api` **không** dùng để đại diện cho người dùng `sub` trong các API nghiệp vụ.

### Request đầu vào

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_EXAMPLE_ORDERS_TOKEN
Accept: application/json
```

### Request RS gửi tới AS

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opa_EXAMPLE_ORDERS_TOKEN&token_type_hint=access_token
```

`Authorization: Bearer` ở phía Client→RS và `Authorization: Basic` của RS→AS là **hai kênh authentication khác nhau**. Không dùng bearer token đang được kiểm làm client secret để tự xác thực với endpoint introspection.

## 2. Bài toán đa RS: token của API A không được dùng ở API B

Giả sử tổ chức có ba APIs:

| RS | Chức năng | Expected audience | Scope chính |
|---|---|---|---|
| **Orders API** | Đọc và cập nhật đơn hàng. | `api://orders` | `orders:read`, `orders:write` |
| **Payments API** | Xem/thu tiền và hoàn tiền. | `api://payments` | `payments:read`, `payments:refund` |
| **Profile API** | Đọc thông tin cá nhân được cho phép. | `api://profile` | `profile:read` |

Một opaque token dành cho Orders API có thể được AS introspect:

```json
{
  "active": true,
  "sub": "usr_A9",
  "client_id": "commerce-web",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

Nếu Payments API dùng **chung một introspection credential/validator không kiểm audience**, AS vẫn có thể trả `active:true` vì token **đang hoạt động** — nhưng nó **không dành cho payments**. Payments API phải từ chối.

**Bất biến bảo mật:**

```text
Accept(token, RS) requires:
    trusted_AS_response(token).active == true
    AND token.audience permits RS
    AND token.scope permits operation
    AND token satisfies issuer/tenant/expiry policy
    AND caller satisfies object-level authorization
    AND sender proof is valid when token is bound
```

**`active:true` chỉ là điều kiện cần, không phải điều kiện đủ.** Cũng không được tự coi mọi scope `*:read` là quyền trên toàn hệ thống.

## 3. Kiến trúc 1: nhiều RS dùng chung một AS

Đây là kiến trúc thông dụng:

```mermaid
flowchart LR
    C["OAuth Client"] --> G["API Gateway"]
    G --> O["Orders Resource Server"]
    G --> P["Payments Resource Server"]
    G --> U["Profile Resource Server"]
    O -->|"RS credential orders-rs"| AS["Authorization Server /introspect"]
    P -->|"RS credential payments-rs"| AS
    U -->|"RS credential profile-rs"| AS
    AS --> TS["Token Store / Grant State"]
```

**Một AS không có nghĩa một danh tính RS.** Có thể cấu hình:

```text
orders-api:
    introspection URI = https://auth.example.test/oauth2/introspect
    introspection client = orders-rs
    expected audience = api://orders

payments-api:
    introspection URI = https://auth.example.test/oauth2/introspect
    introspection client = payments-rs
    expected audience = api://payments

profile-api:
    introspection URI = https://auth.example.test/oauth2/introspect
    introspection client = profile-rs
    expected audience = api://profile
```

### Vì sao tách credential introspection?

1. **Least privilege:** AS có thể giới hạn `orders-rs` chỉ introspect token liên quan Orders API, không trả metadata của Payments.
2. **Isolation:** khi secret của Payments API bị lộ, có thể rotate/revoke credential đó mà không thay credential của Orders.
3. **Audit:** biết RS nào đã yêu cầu kiểm token, phân tích truy vấn bất thường.
4. **Rate limit:** giới hạn per-RS thay vì một shared client ID gây noisy-neighbor.
5. **Data minimization:** AS có thể lọc claims dựa trên quyền của RS, không bắt mọi RS nhận PII giống nhau.
6. **Operational ownership:** team của từng API quản lý secret, rollout và incident response riêng.

**Không bắt buộc mỗi RS có endpoint URI khác nhau.** **Cấu hình riêng** chủ yếu là **identity, quyền, audience, client/transport, cache và policy riêng**, dù URI giống hệt.

## 4. Kiến trúc 2: nhiều RS thuộc nhiều AS/issuer

Hệ thống có thể phục vụ nhiều trust domains:

```mermaid
flowchart LR
    C1["Client tenant A"] --> GW["Gateway"]
    C2["Client tenant B"] --> GW
    GW --> O["Orders API"]
    GW --> R["Reports API"]
    O -->|"Credential orders-rs-A"| ASA["AS A / introspect"]
    R -->|"Credential reports-rs-B"| ASB["AS B / introspect"]
```

Tại đây, việc **chọn đúng AS** là một phần của security boundary. Một chuỗi opaque token **không bắt buộc có issuer đọc được**. Không thể áp dụng kỹ thuật decode `iss` như đối với JWT rồi tự chọn AS.

### Rủi ro nếu thử mọi endpoint

```text
SAI:
    Client sends opaque token A.
    RS sends A to AS1; if false or timeout, sends A to AS2;
    then AS3 until one says active=true.
```

Hậu quả:

- Raw bearer token bị gửi tới **AS không có quyền nhận**.
- Một token của trust domain khác có thể bị chấp nhận do **confused deputy**.
- AS outage bị hiểu nhầm như “đúng endpoint khác”.
- Chậm trễ, retry amplification và audit sai nguồn.
- Một AS giả/malicious nếu được bổ sung vào danh sách có thể thu được token.

**Định tuyến AS phải dựa trên ngữ cảnh có độ tin cậy phù hợp**: API route, tenant được xác thực độc lập, hostname/cấu hình đã allowlist, hoặc token format đã được AS quy định bằng hợp đồng riêng và kiểm anti-spoof. Không tự coi prefix do caller gửi là bằng chứng issuer.

## 5. RFC 7662: AS có thể hạn chế thông tin theo bên introspect

RFC 7662 quy định token introspection trả trạng thái:

```json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "commerce-web",
  "sub": "usr_A9",
  "aud": ["api://orders"],
  "iss": "https://auth.example.test",
  "exp": 2000000600
}
```

**`active` là Boolean bắt buộc trong response hợp lệ**; nhiều metadata khác là optional. AS có thể trả `active:false` ngay cả khi token tồn tại nếu bên hỏi không được phép biết thông tin token đó.

### Phân biệt bốn nhóm kết quả

| Kết quả introspection | Có nghĩa gì? | RS xử lý |
|---|---|---|
| **HTTP 200 + `active:true`** | AS công nhận token trong ngữ cảnh bên hỏi; cần xem metadata. | Còn phải kiểm audience/scope/issuer/tenant/expiry. |
| **HTTP 200 + `active:false`** | AS không công nhận hoặc không tiết lộ trạng thái token cho bên hỏi. | Không xác thực thành công. |
| **HTTP 401/403 từ AS** | Credential/quyền introspection của **RS** có vấn đề. | Fail closed; không kết luận Client token revoked. |
| **Timeout/5xx/429/sai JSON** | Không có kết luận token đáng tin. | Fail closed; không tạo principal hay negative cache giả. |

**Một RS nhận `active:false` không được suy rằng mọi RS khác cũng phải nhận false**, nhất là khi AS kiểm quyền introspection theo RS.

### Vì sao `iss` không thể thay AS routing?

`iss` trong response chỉ có sau khi đã gọi AS. Nếu gọi **sai AS trước**, token đã bị tiết lộ dù sau đó phát hiện `iss` không khớp. Với opaque token, AS endpoint phải được chọn từ **trusted resource configuration** trước khi gửi raw token.

## 6. Ma trận cấu hình nên thiết kế trước khi viết code

Trước khi lập trình, lập bảng kiến trúc:

| Thuộc tính | Orders RS | Payments RS | Profile RS |
|---|---|---|---|
| AS trust domain | `auth-commerce` | `auth-commerce` | `auth-identity` |
| Introspection URI | `.../commerce/introspect` | `.../commerce/introspect` | `.../identity/introspect` |
| RS client identity | `orders-rs` | `payments-rs` | `profile-rs` |
| Secret/certificate | Secret riêng | mTLS riêng | Secret riêng |
| Expected `aud` | `api://orders` | `api://payments` | `api://profile` |
| Allowed scopes | `orders:*` | `payments:*` | `profile:read` |
| Tenant policy | Order tenant | Payment tenant | Profile/subject |
| Timeout budget | Theo SLO Orders | Theo SLO Payments | Theo SLO Profile |
| Positive cache TTL | Theo revoke SLA | Ngắn hơn cho refund | Theo privacy/freshness |
| Negative-cache policy | Chỉ khi AS cho phép | Có thể tắt | Có thể tắt |
| Rate limit/bulkhead | Theo traffic Orders | Theo traffic Payments | Theo traffic Profile |
| Revocation test | Logout/order grant | Payment/Client incident | Privacy/delete access |

**Các URI/giá trị trong bảng là minh họa**, không phải endpoints thật. Nên có một **owner** cho từng cấu hình, yêu cầu cập nhật khi team thay AS, audience hoặc policy.

### Chỉ định trust boundary

Ranh giới cần được tài liệu hóa:

- **Client → Gateway/RS:** header Bearer, DPoP proof hoặc TLS client certificate nếu token sender-constrained.
- **RS → AS:** TLS và credential introspection riêng.
- **RS → Redis/cache:** cache namespace, key secrecy, ACL và TTL.
- **RS → database/domain services:** tenant/ownership và service identity.
- **Gateway → RS:** authenticated internal transport nếu Gateway truyền identity assertion thay raw token.

Một sơ đồ mạng chưa đủ: cần ghi **ai có quyền xác thực ai** tại từng cạnh.

## 7. Phân biệt URI chung và credential riêng

Có ít nhất ba thiết kế hợp lệ:

| Thiết kế | URI introspection | Credential introspection | Điều kiện an toàn |
|---|---|---|---|
| **AS chung, mỗi RS một identity** | Cùng URI. | **Riêng** cho mỗi RS. | AS phân quyền theo RS/audience; RS kiểm audience. |
| **AS chung, một identity dùng chung** | Cùng URI. | Chung. | Chỉ khi có threat model chấp thuận, rotation/audit/rate-limit và claim isolation khác; kém least privilege hơn. |
| **Nhiều AS độc lập** | URI khác. | Riêng theo AS/RS. | Routing AS đáng tin, không token fishing/fallback. |

**Không có quy tắc RFC bắt buộc một endpoint cho mỗi RS**. Song tách credential thường là lựa chọn dễ audit, rotate và cô lập sự cố hơn.

### AS có thể hỗ trợ xác thực RS bằng gì?

- **HTTP Basic với `client_id`/`client_secret`** khi AS hỗ trợ.
- **`private_key_jwt`** theo cơ chế Client Authentication phù hợp, với key và assertion handling riêng.
- **mTLS client authentication** cho cuộc gọi RS→AS.
- Các cơ chế khác nếu AS cấp phép rõ qua hợp đồng.

**Không nhầm mTLS để RS authenticate với AS** với **mTLS sender-constrained access token** mà OAuth Client dùng với RS. Chúng là hai kết nối/chính sách khác nhau.

## 8. Audience là ranh giới bắt buộc trong cấu hình đa RS

Trong OAuth 2.0, một token có thể active nhưng **không intended for** RS đang xử lý.

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

| RS kiểm token trên | Kết quả mong đợi |
|---|---|
| Orders RS (`api://orders`) | Có thể chấp nhận **nếu** scope, exp và policy khác đạt. |
| Payments RS (`api://payments`) | **Từ chối** vì audience sai. |
| Profile RS (`api://profile`) | **Từ chối** vì audience sai. |

Spring Security opaque-token mode **không nên được giả định tự kiểm mọi audience hợp đồng của ứng dụng**. Nếu AS không giới hạn token ở endpoint bằng quyền RS, hãy thêm validator/decorator hoặc policy rõ ràng.

### Exact-match, không substring

```text
Expected: api://orders
Actual:   api://orders-admin

Wrong:
    actual.startsWith(expected)

Correct:
    collection.contains(expected) OR string.equals(expected)
```

`aud` có thể là chuỗi hoặc collection theo adapter/schema. **Không xử lý sai kiểu bằng cách tự cho qua**.

### Multi-audience token

Một token có thể có nhiều audience:

```json
{"active":true,"aud":["api://orders","api://reports"]}
```

RS có thể chấp nhận nếu **AS đã chủ đích cấp multi-audience** và local policy cho phép. Tuy nhiên:

- Scope của một RS **không tự cấp quyền** ở RS kia.
- Tenant và object authorization vẫn độc lập.
- Chia sẻ token giữa nhiều RS tăng blast radius khi token lộ.
- Nếu một call downstream cần quyền riêng, cân nhắc **token exchange (RFC 8693)** hoặc access token dành đúng audience.

**Không dùng aud của Gateway để suy mọi backend có cùng quyền**.

## 9. Scope, role và principal vẫn phải được phân vùng

Một token hợp lệ ở AS có thể trả:

```json
{
  "active": true,
  "sub": "user-17",
  "scope": "orders:read payments:read",
  "aud": ["api://orders","api://payments"],
  "tenant_id": "tenant-a"
}
```

Trong Spring Security, scope thường được ánh xạ thành `GrantedAuthority` có tiền tố `SCOPE_`. Nhưng một RS không nên lấy tất cả authorities do introspector chung tạo rồi tự hiểu scope ngoài miền nghiệp vụ của mình.

| RS | Ví dụ route | Điều kiện cần |
|---|---|---|
| Orders | `GET /orders/{id}` | `SCOPE_orders:read` + đúng audience + owner/tenant. |
| Payments | `POST /payments/{id}/refund` | `SCOPE_payments:refund` + đúng audience + policy chi trả. |
| Profile | `GET /me` | `SCOPE_profile:read` + đúng audience + subject policy. |

### Tránh confused deputy

Nếu Payments RS chỉ kiểm `authentication.isAuthenticated()`, token Orders active có thể gây bypass. Ngay cả khi scope tên khác, một lỗi converter thêm `ROLE_ADMIN` toàn cục cũng có thể khiến authorizations xuyên dịch vụ.

**Quy tắc:** authorities phải đến từ metadata đã xác minh và **được diễn giải trong trust domain/resource policy đúng**, không từ header `X-Roles`, query hay request body của Client.

## 10. Expiration và revocation có thể khác nhau giữa các RS

Giả sử token A có `exp = T0 + 600` và bị AS revoke ở `T0 + 120`:

```text
T0:    Token A active.
T0+5:  Orders RS introspects active=true; caches 20s.
T0+6:  Payments RS introspects active=true; caches 3s.
T0+12: AS revokes A.
T0+13: Orders may still hold positive cache until T0+25;
       Payments' T0+6 cache expired at T0+9 and must recheck AS.
```

**Một RS không được lấy cache positive từ RS khác chỉ vì cùng token string**. Cache chia sẻ chỉ an toàn khi metadata, audience, caller identity, policy, `Cache-Control` và revocation freshness được ràng buộc chính xác.

### TTL theo từng miền rủi ro

```text
positive_ttl_for_RS = min(
    local_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget_for_RS
)

if AS_HTTP_response_has_no_store:
    do_not_cache()
```

Các giới hạn trên là **policy**, không phải field bắt buộc của RFC 7662. Một RS xử lý refund thường có thể yêu cầu freshness chặt hơn một API đọc hồ sơ; không có một TTL universal.

### Negative-cache cũng phải tách

Một `active:false` trả cho `orders-rs` có thể phản ánh **thiếu quyền introspection của Orders RS**, không phải token bị revoke vĩnh viễn ở mọi nơi. **Không cache inactive chung toàn cluster theo raw token**; khi cache response inactive, cần hợp đồng AS cho phép, TTL cực ngắn/zero và namespace riêng.

## 11. Cấu hình Spring Boot khi ứng dụng chỉ có một RS

Với **một** Spring Boot ứng dụng chỉ bảo vệ **một RS trust domain**, có thể dùng thuộc tính tiêu chuẩn:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${ORDERS_INTROSPECTION_URI}
          client-id: ${ORDERS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

**Những properties này phục vụ RS→AS**, không phải `client_id` của Client đang gửi token. Spring Boot có thể auto-configure `OpaqueTokenIntrospector` khi chưa có custom bean.

### Hai lưu ý với cấu hình đơn giản

1. **URI/credentials đúng không đồng nghĩa tự kiểm expected audience.** Kiểm AS policy hoặc thêm validator rõ.
2. **Một nhóm `spring.security.oauth2.resourceserver.opaquetoken.*` không biểu diễn được tùy ý nhiều bộ cấu hình per-route** nếu một ứng dụng Java đang phục vụ nhiều RS trust domains. Khi đó dùng app-specific properties + các introspectors/`SecurityFilterChain` riêng ở mục tiếp theo.

### Secret management

Không commit `client-secret` vào Git hoặc log. Mỗi RS nên nhận secret từ **Secret Manager/KMS, workload identity hoặc secret injection**; có kế hoạch rotation/rollout/rollback và hạn chế process/env access. Client secret của Payments RS không được xuất hiện trong configuration của Orders RS nếu không cần.

## 12. Nhiều RS trong cùng một Spring Boot process

Không phải mọi hệ thống chạy RS tách process. Một ứng dụng có thể có hai route families:

```text
GET /orders/**    -> Logical RS = orders-api
POST /orders/**   -> Logical RS = orders-api

GET /payments/**  -> Logical RS = payments-api
POST /payments/** -> Logical RS = payments-api
```

Lúc này **mỗi route family** phải được gắn đúng:

- `SecurityFilterChain` xác định route nào thuộc RS nào.
- `OpaqueTokenIntrospector` dùng **AS URI và RS credential đúng**.
- Audience validator kiểm `api://orders` hoặc `api://payments`.
- Authorization rules kiểm scope phù hợp.
- Cache, timeout, audit và incident policies theo đúng trust domain.

**Không chia sẻ một singleton introspector mặc định cho mọi route** nếu các route cần credentials/policies khác nhau. `@Order` của filter chains, `securityMatcher` và bean injection phải được kiểm bằng integration test, đặc biệt với catch-all chain.

## 13. Định nghĩa cấu hình per-RS bằng properties riêng

Với ứng dụng có cả Orders và Payments logic, dùng nhóm properties **do ứng dụng định nghĩa**, tránh đặt hai RS vào một namespace mặc định của Spring Boot:

```yaml
app:
  security:
    orders:
      introspection-uri: ${ORDERS_INTROSPECTION_URI}
      client-id: ${ORDERS_RS_CLIENT_ID}
      client-secret: ${ORDERS_RS_CLIENT_SECRET}
      expected-audience: api://orders
    payments:
      introspection-uri: ${PAYMENTS_INTROSPECTION_URI}
      client-id: ${PAYMENTS_RS_CLIENT_ID}
      client-secret: ${PAYMENTS_RS_CLIENT_SECRET}
      expected-audience: api://payments
```

Ví dụ trên **không phải** built-in Spring Boot property schema cho nhiều Resource Servers. `app.security.orders.*` và `app.security.payments.*` phải được ứng dụng **bind và dùng để tạo bean riêng**. Ngay cả khi hai URI trùng nhau, **client ID/secret, audience và policy vẫn tách**.

### Ưu tiên cấu hình có kiểm tra

- **URI** phải là HTTPS tới AS tin cậy, không nhận từ input Client.
- **RS credential** phải khác credential của OAuth Client xin token.
- **Expected audience** là cấu hình deployment/RS identity, không lấy từ `X-Audience` do caller gửi.
- **Timeout/retry/TTL** thuộc policy từng RS, không tự nhân bản từ một cấu hình chung.
- **Secret rotation** được thực hiện theo RS, có khả năng khôi phục mà không tác động dịch vụ khác.
- **Validation ở startup**: fail fast nếu cấu hình URL/audience/credential bắt buộc thiếu, không tạo introspector “allow all”.

**Không lưu giá trị mật khẩu thật trong nội dung tài liệu, source code, test fixtures được commit hoặc error response.**

## 14. Tạo hai `OpaqueTokenIntrospector` riêng trong Spring Security

Ví dụ dưới đây dùng builder của `SpringOpaqueTokenIntrospector` trong Spring Security **6.5+**. Mỗi bean gọi đúng URI bằng credential riêng và gắn thêm **audience validation**:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class MultiRsIntrospectorConfiguration {

    @Bean("ordersIntrospector")
    OpaqueTokenIntrospector ordersIntrospector(
            @Value("${app.security.orders.introspection-uri}") String uri,
            @Value("${app.security.orders.client-id}") String clientId,
            @Value("${app.security.orders.client-secret}") String clientSecret,
            @Value("${app.security.orders.expected-audience}") String audience) {

        OpaqueTokenIntrospector remote =
                SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                        .clientId(clientId)
                        .clientSecret(clientSecret)
                        .build();

        return new AudienceCheckingIntrospector(remote, audience);
    }

    @Bean("paymentsIntrospector")
    OpaqueTokenIntrospector paymentsIntrospector(
            @Value("${app.security.payments.introspection-uri}") String uri,
            @Value("${app.security.payments.client-id}") String clientId,
            @Value("${app.security.payments.client-secret}") String clientSecret,
            @Value("${app.security.payments.expected-audience}") String audience) {

        OpaqueTokenIntrospector remote =
                SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                        .clientId(clientId)
                        .clientSecret(clientSecret)
                        .build();

        return new AudienceCheckingIntrospector(remote, audience);
    }
}
```

**Lưu ý version:** Nếu phiên bản bạn dùng chưa có builder `withIntrospectionUri(...)`, dùng API tương ứng của **chính phiên bản đó** hoặc cấu hình `RestOperations` phù hợp; không tự sửa tên method theo phỏng đoán. Cấu hình mặc định builder không chứng minh đã có timeout/connection pooling đúng SLO; production cần cấu hình HTTP transport theo mục 23.

### Các bean có cùng interface

Hai bean đều có kiểu `OpaqueTokenIntrospector`. Khi inject vào security chains, phải chỉ rõ **`@Qualifier("ordersIntrospector")`** và **`@Qualifier("paymentsIntrospector")`**, hoặc dùng binding/config typed khác để tránh ambiguity và auto-wiring sai.

Không đánh dấu bừa một bean `@Primary` rồi để tất cả chains nhận nó: như vậy cả Payments API có thể dùng introspection của Orders và validator audience sai.

## 15. Viết audience validator dùng lại cho từng RS

Một decorator bảo vệ đúng expected audience:

```java
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Missing expected audience");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);

        Object rawAudience = principal.getAttribute("aud");

        boolean valid = expectedAudience.equals(rawAudience)
                || (rawAudience instanceof Collection<?> values
                    && values.contains(expectedAudience));

        if (!valid) {
            throw new BadOpaqueTokenException(
                    "Access token audience does not match this Resource Server");
        }

        return principal;
    }
}
```

### Ranh giới của ví dụ

- `delegate` đã xác minh token từ AS đáng tin; **không** tạo principal trực tiếp từ HTTP header của caller.
- `aud` có thể vắng mặt theo RFC 7662. Nếu ứng dụng **bắt buộc aud**, ví dụ **fail closed**. Nếu AS có bảo đảm out-of-band mạnh rằng RS credentials chỉ introspect đúng audience, phải tài liệu hóa/kiểm thử hợp đồng thay vì tự nhận không cần kiểm.
- Java code hỗ trợ audience ở dạng `String` hoặc `Collection<?>`, **không** dùng substring, không tự parse JSON tùy ý.
- Decorator **không tự kiểm `iss`/tenant/`exp`, ownership hoặc sender-binding**; chúng cần được xử lý ở policy và adapter tin cậy.
- Không log `rawToken` trong exception. Error message chỉ nói nguyên nhân loại lỗi, không tiết lộ token hoặc AS credentials.

### Không dùng mọi `BadOpaqueTokenException` để negative-cache

`AudienceCheckingIntrospector` chủ động ném `BadOpaqueTokenException` khi token active nhưng sai audience. Nếu một cache wrapper **bắt mọi exception loại này rồi ghi `active:false`**, sẽ làm sai bản chất token. Negative cache chỉ lưu khi **HTTP AS thực sự trả Boolean `active:false`** và hợp đồng cho phép.

## 16. Cấu hình hai `SecurityFilterChain` theo URL

Trong cùng một Servlet application, mỗi chain có thể dùng **introspector đã được đặt tên**:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class MultiResourceServerSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain ordersChain(
            HttpSecurity http,
            @Qualifier("ordersIntrospector")
            OpaqueTokenIntrospector ordersIntrospector) throws Exception {

        http.securityMatcher("/orders/**")
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque
                    .introspector(ordersIntrospector)));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain paymentsChain(
            HttpSecurity http,
            @Qualifier("paymentsIntrospector")
            OpaqueTokenIntrospector paymentsIntrospector) throws Exception {

        http.securityMatcher("/payments/**")
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/payments/**")
                    .hasAuthority("SCOPE_payments:read")
                .requestMatchers(HttpMethod.POST, "/payments/**")
                    .hasAuthority("SCOPE_payments:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque
                    .introspector(paymentsIntrospector)));

        return http.build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain fallbackDenyAll(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

**Ba chains trên là một cấu hình ví dụ hoàn chỉnh về phân tuyến**, không cần cộng thêm một chain `anyRequest` khác. `@Order(99)` chặn mọi route không thuộc Orders/Payments. Nếu hệ thống cần `/actuator/health` công khai hoặc một admin API khác, hãy tạo **một chain/rule cụ thể** với policy và thứ tự rõ, không nới `fallbackDenyAll` thành `permitAll`.

### Vì sao `securityMatcher` quan trọng?

`securityMatcher("/orders/**")` xác định **chain nào xử lý request**, còn `requestMatchers(...)` bên trong xác định **authorization rules của chain**. Nếu cả hai chains đều thiếu `securityMatcher`, chain đầu tiên match mọi request có thể “nuốt” Payments routes; chain tiếp theo không chạy.

### Vì sao `@Order` quan trọng?

Spring Security xét các `SecurityFilterChain` theo thứ tự match. **Không kết hợp các chain như nhiều bộ rule cùng chạy trên một request**; thông thường chain match đầu tiên quyết định filter pipeline. Vì thế order và matcher là một phần của security policy.

### Một caveat về `POST /payments/**`

Ví dụ dùng `SCOPE_payments:write` cho tất cả POST chỉ để minh họa DSL. API refund thường nên dùng scope hẹp như `payments:refund`, policy step-up và object-level checks. **Không coi `payments:write` là quyền tự động hoàn tiền**.

## 17. Cấu hình method security và quyền trên từng bản ghi

HTTP path authorization kiểm scope chung, nhưng thao tác nghiệp vụ phải kiểm:

```text
Request:
  GET /orders/{orderId}
  token scope = orders:read
  token aud   = api://orders
  token sub   = user-17
  token tenant_id = tenant-a

Order:
  owner_subject = user-42
  tenant_id = tenant-a

Decision:
  DENY -> đúng scope và audience nhưng sai owner.
```

Một service method có thể yêu cầu:

```java
import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@ordersPolicy.canRead(authentication, #orderId)")
    public OrderDto getOrder(@P("orderId") UUID orderId) {
        return orders.getOrderDto(orderId);
    }
}
```

**`OrderRepository`, `OrderDto` và `ordersPolicy` là thành phần domain do ứng dụng xây dựng**. Dùng `@EnableMethodSecurity` để bật method interception và test lời gọi qua Spring-managed bean/proxy, tránh self-invocation. `ordersPolicy` phải kiểm subject/tenant/ownership từ principal được AS xác minh.

Với cập nhật/hoàn tiền, thực hiện **atomic SQL predicate** trong cùng update/transaction để tránh time-of-check/time-of-use (TOCTOU); không chỉ pre-check owner rồi update bằng ID trần.

## 18. Khi hai Resource Servers chạy ở hai microservices độc lập

Nếu Orders API và Payments API là **hai Spring Boot applications tách process**, cấu hình đơn giản hơn về mặt chain:

```text
orders-service:
    Spring Boot opaque resource-server properties
    + orders-specific introspector/validator
    + orders-only cache/timeout/secrets.

payments-service:
    Spring Boot opaque resource-server properties
    + payments-specific introspector/validator
    + payments-only cache/timeout/secrets.
```

Không nhất thiết cần multi-chain logic trong mỗi service: **mỗi ứng dụng nhận một trust domain** có thể dùng **một `SecurityFilterChain`** và một `OpaqueTokenIntrospector`. Vẫn phải kiểm audience, scope, tenant, response active và quyền tài nguyên.

### Cô lập deploy cũng là cô lập secret

- Secret của Payments không nằm trong container/env/config của Orders.
- Network policies chỉ cho Orders kết nối tới AS endpoints cần thiết.
- AS audit xác định RS client nào introspect token nào (không public raw token).
- Rate limiting/circuit breaker per RS, không để Payments outage kéo Orders sập theo.
- Mỗi service có config rollout riêng nhưng phải giữ tương thích AS metadata contract.
- Revoke/rotate introspection credential của một RS không yêu cầu restart tất cả APIs nếu kiến trúc hỗ trợ hot rotation đúng cách.

**Microservice isolation không tự bảo đảm authorization isolation**: nếu Orders chấp nhận token sai audience, deployment tách process cũng không giải quyết lỗi chính sách.

## 19. Nhiều AS: lựa chọn route dựa trên nguồn tin cậy

Khi một ứng dụng có nhiều tenant/AS, nguyên tắc:

**Chọn trust domain trước**, rồi **chỉ gửi token tới AS được phép của trust domain đó**.

### Nguồn routing có thể chấp nhận

| Nguồn | Khi nào dùng được? | Điều phải xác minh |
|---|---|---|
| **Request path/hostname đã được Gateway cấu hình** | Một resource route cố định thuộc một AS. | Gateway rewrite/host canonicalization không bị caller spoof. |
| **Tenant đã được xác thực bằng trust context khác** | B2B tenant-specific AS. | Tenant context không chỉ là `X-Tenant` do Internet gửi. |
| **Workload identity ở kênh nội bộ** | Service-to-service hoặc private APIs. | mTLS/service identity và header assertion integrity. |
| **Hợp đồng token prefix có xác thực và issuer registry** | Chỉ khi AS thiết kế opaque format dùng prefix để route. | Prefix chỉ để chọn candidate endpoint, **không đủ chứng minh token valid**. |
| **Raw opaque token không có cấu trúc chuẩn** | Không thể xác định AS bằng cách đọc JSON/JWT. | Không thử brute-force mọi AS. |

### Không dựa vào `sub` trước introspection

`sub` chỉ xuất hiện trong metadata sau khi đã kiểm token. Nếu yêu cầu Client gửi `sub` hoặc `tenant_id` thêm vào header để chọn AS, đó là **untrusted hint** trừ khi được kiểm bằng một cơ chế authentication độc lập.

Nếu AS tenant routing thực sự yêu cầu user-supplied hint, phải:

- Resolve hint sang **allowlisted AS registry**, tuyệt đối không dùng URL tùy ý.
- Xác minh sau introspection issuer/tenant/audience khớp trust domain được chọn.
- Fail closed nếu không khớp hoặc không quyết định được endpoint.
- Chặn SSRF, secret/token egress và cross-tenant lookups.
- Rate limit và audit các lần chọn AS sai/hỏng.

## 20. Vì sao không fallback qua AS thứ hai khi token inactive?

Giả sử Primary AS trả `active:false`:

```text
Bad:
    AS A says active=false
    -> try AS B
    -> B says active=true
    -> accept token without proving B is intended issuer.
```

**Sai:** `active:false` có thể có nghĩa token dành cho domain khác, nhưng **không cấp quyền thử gửi raw token cho mọi nơi**. Việc gửi credential sai trust domain có thể vi phạm confidentiality và tạo token oracle.

Phân biệt **hai mô hình**:

1. **Failover replica của cùng một AS/issuer:** nếu AS contract bảo đảm replicas cùng trust domain, credentials và consistency semantics, có thể dùng trusted secondary endpoint theo chính sách failover.
2. **AS/issuer khác trust domain:** **không** chuyển token tự động chỉ vì first endpoint trả inactive hoặc timeout.

**AS outage** cũng không có nghĩa token invalid. Nếu không có trusted failover đủ điều kiện hoặc cache hợp lệ theo policy, RS phải **fail closed** và phân loại dependency error rõ.

### Điều kiện trusted failover

- Các endpoints thuộc **cùng AS authority** và TLS/service identity đã xác minh.
- Chỉ cấu hình ở deploy/Service Discovery đáng tin.
- Replication lag/consistency và revocation freshness được đo, không giả định instant consistency.
- Retry/failover nằm trong total introspection deadline, có bulkhead/circuit breaker.
- Không gửi token đến URL do request cung cấp.
- Nếu endpoint mới cho response khác vì lag, phải có policy xử lý để không “hồi sinh” revoked token.

## 21. API Gateway introspect một lần hay từng RS introspect riêng?

Có ba phương án:

| Phương án | Mô tả | Trách nhiệm bảo mật |
|---|---|---|
| **Mỗi RS introspect token** | Gateway chuyển request; Orders/Payments mỗi nơi xác thực theo AS/credential riêng. | RS tự kiểm active/aud/scope/tenant; AS load tăng theo dịch vụ. |
| **Gateway introspect và forward identity assertion** | Gateway xác thực, gửi trusted context cho backend. | Phải có mTLS/service identity gateway→backend, strip caller headers, audience trust và policy của backend. |
| **Gateway xác thực rồi token exchange cho backend** | Gateway đổi access token sang token downstream audience phù hợp. | Cần AS hỗ trợ token exchange, actor delegation và scopes tối thiểu. |

### Phương án Gateway không được làm

```text
Client sends:
    X-Verified-User: admin
    Authorization: Bearer fake-token

Gateway does not strip X-Verified-User.
Backend trusts X-Verified-User:
    -> identity spoofing
```

Nếu Gateway tạo trusted identity headers, nó phải **xóa header từ Internet, tái tạo theo authentication result và bảo vệ kênh nội bộ**. Backend phải chống direct ingress, kiểm route/audience/tenant và không xem header tự nó là cryptographic evidence.

### Câu hỏi về audience

Token audience `api://gateway` **không mặc định là token dành cho `api://orders`**. Nếu Gateway cần truy cập Orders thay mặt Client, hãy định nghĩa **delegation contract**; với hệ thống cần token theo audience, cân nhắc token exchange để giảm confused deputy.

## 22. Token exchange khi giao tiếp RS → RS

Nếu Orders API gọi Payments API thay mặt người dùng:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders RS
    participant AS as Authorization Server
    participant P as Payments RS
    C->>O: Access token A, aud=orders
    O->>AS: Token exchange request (subject_token=A, target=payments)
    AS-->>O: Token B, aud=payments, reduced scope
    O->>P: Authorization: Bearer B
    P->>AS: Introspect B using payments-rs credential
    AS-->>P: active=true, aud=payments, allowed scope
    P-->>O: Authorized response
    O-->>C: Orders response
```

**RFC 8693** định nghĩa OAuth 2.0 Token Exchange. Đây là **một lựa chọn nếu AS hỗ trợ và policy cho phép**, không phải tính năng tự động khi có opaque token.

### Vì sao không forward A?

- Token A có `aud=api://orders`, Payments không nên chấp nhận.
- Token A có scope phục vụ Orders, có thể không chứa quyền Payments.
- Forward A tăng **blast radius** nếu một downstream bị xâm nhập.
- Phân biệt **người dùng chủ thể** và **service actor** cần có audit/delegation đúng.

### Client Credentials là lựa chọn khác

Nếu Orders gọi Payments cho một tác vụ **service-owned** không nhân danh người dùng, Payments có thể yêu cầu **service credential** được cấp riêng cho Orders workload. Không tự giả `sub` của một người dùng hoặc tái sử dụng bearer token Client như service token.

## 23. HTTP transport riêng: timeout, TLS, credential và capacity

Hai RS có thể dùng cùng AS URI nhưng có **SLO và capacity khác nhau**:

```text
orders-rs:
    connect budget: 200 ms
    read budget:    600 ms
    bulkhead cap:   80 in-flight

payments-rs:
    connect budget: 150 ms
    read budget:    400 ms
    bulkhead cap:   20 in-flight
```

Các số trên **hoàn toàn minh họa**; chọn theo latency p95/p99, cross-region RTT, AS capacity, rate limit và API deadline.

### Spring HTTP client configuration

Với Spring Security 6.5+ `SpringOpaqueTokenIntrospector`, có thể truyền `RestOperations` theo builder và định nghĩa HTTP client riêng theo RS:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory requestFactory =
        new SimpleClientHttpRequestFactory();
requestFactory.setConnectTimeout(200);  // ms, example
requestFactory.setReadTimeout(600);     // ms, example

RestTemplate ordersHttpClient = new RestTemplate(requestFactory);

// SpringOpaqueTokenIntrospector.withIntrospectionUri(ordersUri)
//     .clientId(ordersRsId)
//     .clientSecret(ordersRsSecret)
//     .restOperations(ordersHttpClient)
//     .build();
```

**Cảnh báo quan trọng:** `SimpleClientHttpRequestFactory` là ví dụ dễ học, không phải HTTP connector production có pooling tối ưu. Các timeout trên **không bảo đảm total request deadline**: DNS, TLS, connection pool, partial reads, retry và queue có thể vượt tổng; chọn HTTP client có deadline, TLS/certificate validation, max response size, cancellation và metrics theo stack thực tế. API timeout setter có thể thay đổi theo Spring Framework version.

### Không chia sẻ pool vô hạn

Nếu Orders có 500 req/s và Payments có 20 req/s, một pool chung không có partition/bulkhead có thể khiến Orders lấp hết connections tới AS và Payments timeout. Có thể chia client/pool theo RS hoặc đặt **concurrency quotas riêng** trên pool chung. Cả hai cách cần test overload.

### Không log thông tin nhạy cảm

- Không log `Authorization` header chứa credential introspection.
- Không log form body `token=...` gửi tới AS.
- Không dùng raw token làm metric label, cache key nhìn được hoặc trace baggage.
- Không đưa URI AS + client secret vào exception response.
- Sử dụng **request ID** và outcome codes thay vì token để tương quan.

## 24. Cache introspection phải phản ánh identity và quyền của từng RS

Một cách tối ưu tải AS là cache kết quả introspection trong thời gian ngắn theo hợp đồng. Với nhiều RS, **cache key và nội dung cache** phải ràng buộc đúng context, không chỉ raw token.

### Sai: cache global theo token string

```text
GLOBAL_CACHE["opaque-A"] = {
    active: true,
    scope: "orders:read",
    aud: ["api://orders"]
}

Payments RS sees same raw token:
    cache HIT
    -> blindly trusts active=true and grants payments access
```

**Thực tế mã an toàn vẫn phải kiểm audience sau cache hit**, nhưng cache chia sẻ không namespace có thể làm lộ metadata hoặc gây sai logic nếu mỗi RS có quyền nhìn response khác nhau. Một cache entry của `orders-rs` không tự tương đương kết quả introspection của `payments-rs`.

### Cache key có ngữ cảnh

```text
cache_key = HMAC-SHA256(
    internal_cache_secret,
    length_prefixed_encode(
        AS_trust_domain,
        introspection_RS_identity,
        expected_audience,
        trusted_tenant_context,
        policy_version,
        raw_opaque_token
    )
)
```

**HMAC** làm giảm nguy cơ lộ raw credential trong Redis keys, metrics hoặc dump so với ghi token trực tiếp. HMAC secret phải được bảo vệ, rotate có kiểm soát và key encoding phải có framing rõ để tránh nhập nhằng chuỗi.

### Context không đến từ caller tự khai

Không dùng giá trị `?tenant=foo`, `X-Issuer` hay `X-Audience` do Client đưa làm bằng chứng để chọn AS hoặc tạo cache key tin cậy. Với multi-tenant AS, tenant context phải được xác thực độc lập hoặc gắn vào route/service configuration đã được kiểm.

### TTL positive/negative

| Kết quả | Cache được khi nào? | Rủi ro chính |
|---|---|---|
| **`active:true`** | AS/policy cho phép; TTL không vượt `exp` và revoke freshness budget. | Token đã revoke/expired vẫn có quyền đến khi cache hết. |
| **`active:false`** | Chỉ khi AS **thực sự** trả inactive, caching được phép, TTL rất ngắn/zero. | Token mới phát/AS replica lag có thể bị deny nhầm. |
| **Timeout/5xx/HTTP 401 do RS credential** | **Không** lưu thành active/inactive. | Che dependency failure và làm sai trạng thái token. |

### Shared Redis vs local cache

**Local per-RS cache** cô lập tốt, đơn giản, nhưng node khác có thể có metadata freshness khác. **Shared Redis** tăng hit rate nhưng trở thành trust boundary mới; cần ACL theo RS, TLS, encryption/retention, namespace, TTL, max-size và chính sách không rò metadata.

Nếu AS introspection response có `Cache-Control: no-store`, phải tôn trọng chính sách; **không cất derived principal hoặc inactive marker rồi gọi đó là “không cache response”**.

## 25. Fail-closed và resilience phải tách theo RS

Một Payments RS không nên bị ảnh hưởng toàn bộ chỉ vì Orders RS bị traffic spike hoặc AS Orders không khả dụng.

```mermaid
flowchart TD
    O["Orders requests"] --> OC["Orders bulkhead / circuit / cache"]
    P["Payments requests"] --> PC["Payments bulkhead / circuit / cache"]
    OC --> OA["Orders trusted introspection endpoint"]
    PC --> PA["Payments trusted introspection endpoint"]
    OA --> OR{"AS response?"}
    PA --> PR{"AS response?"}
    OR -->|"active=true + valid claims"| OKO["Orders authorization"]
    OR -->|"inactive"| DO["Deny token"]
    OR -->|"timeout / error"| FO["Fail closed"]
    PR -->|"active=true + valid claims"| OKP["Payments authorization"]
    PR -->|"inactive"| DP["Deny token"]
    PR -->|"timeout / error"| FP["Fail closed"]
```

### Time budget theo từng RS

| RS | API latency target (minh họa) | Introspection deadline (minh họa) | Cache policy |
|---|---|---|---|
| Orders | 1.200ms | 400ms | Có thể cache ngắn tùy AS contract. |
| Payments | 800ms | 250ms | Ưu tiên freshness chặt cho refund. |
| Profile | 1.500ms | 600ms | Giảm PII trong cached attributes. |

**Không có con số timeout chuẩn chung trong RFC 7662**. Các số chỉ giúp minh họa tỷ lệ budget. Phải đo p95/p99 và latency dưới AS overload. Timeout của Gateway cần lớn hơn budget RS tương ứng để RS có thể xử lý lỗi có kiểm soát.

### Retry không được biến thành “thử AS khác”

Retry có kiểm soát chỉ hợp lý trong **cùng trust domain đã xác định**, với AS replicas được allowlist và một total deadline. `active:false` hợp lệ, sai scope, sai audience **không phải transient errors để retry**.

### Circuit breaker cũng có scope

Nên chia breaker theo AS/cluster/trust domain hoặc RS workload, tránh dùng một global breaker vô tình chặn cả các API dùng AS khác. Nhưng **circuit OPEN không đồng nghĩa “skip authentication”**. Nếu không có cache hợp lệ theo policy, request protected phải **fail closed**.

### HTTP error classification

| Nguồn lỗi | Ý nghĩa | Kết quả RS thường gặp |
|---|---|---|
| Thiếu bearer token ở route protected | Không có credential xác thực. | 401. |
| AS trả `active:false` | AS không công nhận/không tiết lộ token. | 401 `invalid_token` thường gặp. |
| AS `active:true` nhưng thiếu scope | Authentication đã đạt, authorization không đủ. | 403 `insufficient_scope` khi phù hợp. |
| AS trả 401 vì **credential RS** sai | AS từ chối identity của RS. | Không cấp quyền; operational error, không kết luận token expired. |
| AS timeout/5xx | Chưa có kết luận active đáng tin. | Fail closed; HTTP 503 có thể là custom contract, không mặc định chắc chắn. |
| Gateway quá deadline | Upstream chưa trả kịp. | Gateway có thể trả 504. |

**Không đưa raw token/secret hoặc đường dẫn AS nội bộ vào response lỗi**. HTTP mapping cụ thể phải được integration test trên framework/error handler của ứng dụng, không mặc định mọi version Spring Security cho cùng status.

## 26. Token binding trong hệ thống có nhiều RS

Khi token được ràng buộc với khóa hoặc chứng chỉ, introspection **`active:true` chưa hoàn tất authentication**.

### DPoP theo RFC 9449

Với DPoP, Client có thể gửi:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opa_DPOP_ACCESS_TOKEN
DPoP: <SIGNED_DPOP_PROOF_JWT>
```

AS introspection có thể trả metadata `cnf.jkt`; RS phải kiểm **signed proof**, `htm`, `htu`, `iat`, `ath`, `jti`/nonce và key thumbprint theo profile. **Mỗi RS có URL/HTTP method thực**, nên một proof hợp lệ cho Orders không mặc định hợp lệ cho Payments.

### mTLS certificate-bound access tokens theo RFC 8705

RS phải xác thực TLS Client certificate và đối chiếu binding với `cnf["x5t#S256"]` nếu AS/token profile yêu cầu. Backend không được tin `X-Client-Cert` do bên ngoài tự đặt; nếu Gateway chấm dứt TLS và chuyển thông tin chứng chỉ, nội bộ cần integrity/service authentication rõ.

### Hai loại mTLS rất khác nhau

| Kết nối | mTLS dùng để làm gì? | Tác động |
|---|---|---|
| **RS→AS introspection** | AS xác thực RS như client được quyền hỏi token. | Giới hạn ai có quyền introspect/nhận metadata. |
| **OAuth Client→RS API** | RS xác thực Client sở hữu khóa/chứng chỉ ràng buộc access token. | Ngăn sử dụng token bị đánh cắp bởi bên không có key. |

**Có mTLS ở RS→AS không tự chứng minh Client→RS đã có sender binding.** Và **cache introspection** không được cache luôn kết quả kiểm DPoP `jti`/HTTP proof của request trước để dùng lại cho request mới.

### Chặn downgrade

Nếu Payments API yêu cầu sender-constrained token, không được cho Bearer thuần qua chỉ vì `active:true` từ introspection. Việc kiểm proof/certificate cần chạy **trước khi cho nghiệp vụ nhạy cảm thực thi**.

## 27. Audit, privacy và data minimization theo từng RS

Các RS khác nhau thường cần thông tin khác nhau:

```json
{
  "active": true,
  "sub": "pseudonym-orders-A7",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

Orders API có thể không cần `email` hoặc `phone_number`. Profile API có quyền truy cập khác. AS có thể trả **bộ metadata khác nhau theo introspection caller**, nhưng RS phải vẫn áp dụng access control.

### Logging an toàn

Nên log ở mức operation:

```json
{
  "service": "orders-api",
  "route_group": "orders",
  "as_cluster": "auth-commerce",
  "introspection_outcome": "active",
  "audience_match": true,
  "authorization_outcome": "denied",
  "reason": "object_owner_mismatch",
  "request_id": "REQ-EXAMPLE-7F"
}
```

Không log:

- Raw bearer token hoặc HTTP `Authorization`.
- RS `client-secret`/private key.
- Toàn bộ introspection request body `token=...`.
- Toàn bộ principal attributes có PII.
- `sub`/email/username như metric labels cardinality cao.

**Pseudonymous `sub` vẫn là định danh có thể dùng để liên kết hoạt động**, nên quản lý retention và quyền đọc audit. Không hứa ẩn danh tuyệt đối chỉ vì dùng opaque token.

### Metrics tách theo RS/AS

Các metric gợi ý:

```text
introspection_duration_seconds{resource="orders", as="commerce"}
introspection_outcome_total{resource="payments", result="timeout"}
introspection_cache_hit_total{resource="orders", type="positive"}
introspection_circuit_state{as="commerce"}
introspection_credential_error_total{resource="payments"}
authorization_denied_total{resource="orders", reason="audience"}
```

Đây là **tên do ứng dụng tự định nghĩa**, không mặc định là Spring Security metrics có sẵn. Các label `resource`/`as` nên là tập giá trị nhỏ có allowlist, không chứa raw token hoặc user IDs.

## 28. Unit test audience decorator: active không đồng nghĩa đúng RS

Ví dụ JUnit 5 dùng fake `OpaqueTokenIntrospector` để test lớp `AudienceCheckingIntrospector` ở mục 15:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceCheckingIntrospectorTest {

    private OpaqueTokenIntrospector fakeAs(String audience) {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "usr-A9",
            Map.of(
                "sub", "usr-A9",
                "aud", List.of(audience),
                "scope", "orders:read"),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
    }

    @Test
    void ordersTokenIsAcceptedForOrdersAudience() {
        var inspector = new AudienceCheckingIntrospector(
                fakeAs("api://orders"), "api://orders");

        var principal = inspector.introspect("TEST_TOKEN");

        assertEquals("usr-A9", principal.getAttribute("sub"));
    }

    @Test
    void ordersTokenIsRejectedForPaymentsAudience() {
        var inspector = new AudienceCheckingIntrospector(
                fakeAs("api://orders"), "api://payments");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("TEST_TOKEN"));
    }

    @Test
    void missingAudienceIsRejected() {
        OpaqueTokenIntrospector fake = token ->
                new DefaultOAuth2AuthenticatedPrincipal(
                    "usr-A9",
                    Map.of("sub", "usr-A9"), List.of());

        var inspector = new AudienceCheckingIntrospector(
                fake, "api://orders");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("TEST_TOKEN"));
    }
}
```

**Giới hạn:** `fakeAs(...)` tạo principal giả — **không có AS HTTP call** và không chứng minh `active` thật. Nó chỉ kiểm **exact audience policy** của decorator. Cần test riêng HTTP introspection và `SecurityFilterChain` routing để bảo đảm Orders requests không dùng Payments credentials.

### Kiểm nhiều audiences

Nếu AS trả:

```json
{"active":true,"aud":["api://orders","api://reports"]}
```

`AudienceCheckingIntrospector("api://orders")` có thể nhận, còn `AudienceCheckingIntrospector("api://payments")` phải từ chối. **Sau khi accept audience, scope/object policy vẫn bắt buộc**.

## 29. Integration test routing: mỗi request chỉ gọi AS được phép

Một test đủ mạnh cần **hai HTTP introspection servers giả độc lập**, ví dụ WireMock:

```text
AS Orders:
  URL: http://localhost:<orders-port>/introspect
  expected Basic credential: orders-rs:test-orders-secret
  response for TEST_ORDERS_A:
      active=true, aud=["api://orders"], scope="orders:read"

AS Payments:
  URL: http://localhost:<payments-port>/introspect
  expected Basic credential: payments-rs:test-payments-secret
  response for TEST_PAYMENTS_B:
      active=true, aud=["api://payments"], scope="payments:read"
```

**Localhost HTTP chỉ dành cho integration test**; production phải dùng HTTPS và certificate validation.

### Các bước kiểm chứng

1. Khởi chạy hai stub servers trên **hai port khác nhau**, dùng test credential.
2. Bind `app.security.orders.*` và `app.security.payments.*` vào các URI/credential test tương ứng.
3. Gửi `GET /orders/{id}` với token A và subject/ownership fixture đúng.
4. Xác minh **chỉ Orders AS nhận `POST /introspect`** và credential `orders-rs`; Payments AS nhận **0 calls**.
5. Gửi `GET /payments/{id}` với token B, đảo lại xác nhận.
6. Gửi token Orders A vào `/payments/{id}`: Payments path phải **dùng Payments introspector**, rồi từ chối nếu AS nói `active:false` hoặc audience sai.
7. Đổi `@Order`/`securityMatcher` trong test fixture để chứng minh test thực sự bắt lỗi chain chồng lấn, sau đó hoàn nguyên cấu hình đúng.
8. Test `/unknown`: fallback deny, không có controller side effect.
9. Với token active đúng scope nhưng sai owner/tenant, bảo đảm không đọc hoặc ghi tài nguyên khác tenant.

### Kịch bản “wrong-AS token”

Một fake AS Payments được cấu hình trả:

```json
{
  "active": false
}
```

Đối với token A của Orders, Payments RS phải từ chối; **không được thấy false rồi tự thử Orders AS để “cứu” token**. Điều cần assert là **0 request từ Payments logic tới Orders AS**, không chỉ HTTP 401 từ Payments route.

### Những gì `opaqueToken()` test helper không kiểm

`SecurityMockMvcRequestPostProcessors.opaqueToken()` có thể dựng OAuth2 authentication giả để test Controller/scope. Nó **thường bypass HTTP introspection**; vì vậy một test dùng riêng helper đó **không thể chứng minh** route đã gửi đúng HTTP Basic credential tới AS đúng.

Phải có **HTTP fake-AS integration** hoặc test introspector/HTTP client thật; kết hợp với unit authorization tests, không thay thế lẫn nhau.

## 30. Ví dụ test chain và không cho phép token xuyên dịch vụ

Nếu chỉ muốn kiểm **authorization routing ở Servlet layer**, có thể tạo MockMvc request với opaque-token fixture:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class MultiRsRouteAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void ordersScopeDoesNotGrantPaymentsRoute() throws Exception {
        mvc.perform(get("/payments/00000000-0000-0000-0000-000000000042")
                .with(opaqueToken()
                    .attributes(attrs -> {
                        attrs.put("sub", "usr-A9");
                        attrs.put("aud", List.of("api://orders"));
                    })
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
            .andExpect(status().isForbidden());
    }
}
```

**Điều kiện:** test application dùng HTTP rules của mục 16, có Spring Security Test và `@AutoConfigureMockMvc`. Test này chứng minh **Payments GET đòi `SCOPE_payments:read`**, nên một fixture chỉ có `SCOPE_orders:read` bị từ chối. **Nó không chứng minh Orders audience validator chạy** vì `opaqueToken()` đã tạo authentication giả; cần test ở mục 28–29 để kiểm audience và AS routing thực sự.

### Không chỉ assert 403

Với thao tác POST như refund, test còn phải assert:

- Không có payment ledger row mới.
- Không có event/command hoàn tiền được gửi.
- Không có ownership/tenant isolation bị phá.
- Không có raw access token/PII trong error response hoặc log.

HTTP status đúng nhưng side effect xảy ra trước authorization vẫn là **lỗi nghiêm trọng**.

## 31. Ma trận kiểm thử nhiều Resource Server

| ID | Bối cảnh | Kỳ vọng cần kiểm |
|---|---|---|
| **R01** | Orders token, aud Orders, đúng scope/tenant/owner. | Orders route thành công sau introspection đúng AS. |
| **R02** | Orders token gửi tới Payments. | Payments từ chối; không tự fallback sang Orders AS. |
| **R03** | Payments token gửi tới Orders. | Orders từ chối; không dùng Payments metadata. |
| **R04** | Token active nhưng `aud` thiếu, RS bắt buộc audience. | Fail closed, không coi `active:true` là đủ. |
| **R05** | `aud` là String `api://orders`. | Exact-match đúng ở Orders, không khớp Payments. |
| **R06** | `aud` là List gồm Orders và Reports. | Chỉ các RS có policy chấp nhận audience tương ứng. |
| **R07** | `aud=api://orders-admin` tại Orders. | Không chấp nhận bằng substring `startsWith`. |
| **R08** | Token đúng audience nhưng thiếu scope route. | 403; không thực hiện side effect. |
| **R09** | Token đúng scope nhưng sai tenant. | Object-level authorization từ chối. |
| **R10** | Token đúng scope/tenant nhưng sai owner. | BOLA/IDOR bị chặn. |
| **R11** | Token Client Credentials dùng với user-only endpoint. | Dùng service policy riêng hoặc từ chối; không giả user subject. |
| **R12** | AS HTTP 200, `active:false`. | Không tạo authenticated principal; không dò AS khác. |
| **R13** | AS HTTP 401 vì Orders RS credential sai. | Fail closed, lỗi RS→AS; không ghi “Client token expired”. |
| **R14** | AS HTTP 429/500. | Fail closed, không cache inactive giả. |
| **R15** | Orders AS timeout nhưng Payments AS khỏe. | Payments không bị global circuit breaker chặn sai. |
| **R16** | Một HTTP client pool chung bị Orders load spike. | Bulkhead/per-RS quota bảo vệ Payments. |
| **R17** | Hai `SecurityFilterChain` thiếu `securityMatcher`. | Test phát hiện chain đầu match sai routes. |
| **R18** | `@Order` trùng hoặc fallback chain lên trước. | Test bắt route bị chặn/đi sai chain; sửa order. |
| **R19** | `@Primary` dùng chung introspector cho mọi chain. | Test phát hiện wrong AS/credentials/validator. |
| **R20** | Unknown route `/admin-unknown`. | Catch-all deny; không tự public. |
| **R21** | Health endpoint thật cần public. | Rule riêng rõ; không nới toàn fallback. |
| **R22** | Gateway rewrite `/api/orders` thành `/orders`. | Matcher của backend kiểm path **thực sau rewrite**. |
| **R23** | Caller tự gửi `X-Issuer` chọn AS. | Không được định tuyến raw token tới AS tùy ý. |
| **R24** | Caller tự gửi `X-Tenant-Id`. | Không thành principal/issuer đáng tin nếu chưa được xác thực. |
| **R25** | Opaque token không có issuer parse được. | AS routing theo trusted resource context. |
| **R26** | AS1 `active:false` cho token của AS2. | Không tự gửi token sang AS2 nếu không có routing trust. |
| **R27** | Failover giữa hai replicas cùng issuer. | Chỉ qua allowlist/trust contract, trong timeout budget. |
| **R28** | Replica AS chưa đồng bộ revocation. | Đo revoke→deny, không nhận stale active vượt SLA. |
| **R29** | Positive cache Orders được đọc bởi Payments. | Không chia sẻ metadata/authorization sai namespace. |
| **R30** | Negative marker của Orders bị Payments hit. | Namespace có RS identity, caller permission và audience. |
| **R31** | AS trả `Cache-Control: no-store`. | Không lưu response/derived metadata trái policy. |
| **R32** | Token `exp` đã qua nhưng positive cache còn. | Từ chối bất kể cache entry. |
| **R33** | AS outage và cache đã hết TTL. | Fail closed; không dùng last-known principal. |
| **R34** | DPoP-bound token thiếu proof tại Payments. | Sender-bound route từ chối dù `active:true`. |
| **R35** | mTLS-bound token có client cert sai. | Không chấp nhận, không downgrade bearer. |
| **R36** | Secret Orders bị rotate, Payments không đổi. | Orders reconnect đúng, Payments vẫn hoạt động. |
| **R37** | Token Client→RS bị gửi tới AS trong URL query. | Test phát hiện và sửa rò credential; dùng form POST. |
| **R38** | AS Basic credential bị ghi ở APM/log. | Redaction, không lộ RS secret. |
| **R39** | `client_id` OAuth Client bị hiểu là RS client identity. | Test audit/phân quyền phân biệt hai loại client IDs. |
| **R40** | Orders gọi Payments bằng token aud Orders. | Payments từ chối; dùng token exchange/service credential theo hợp đồng. |
| **R41** | `@PreAuthorize` bị self-invocation bypass. | Test Spring-managed proxy và side effect bị chặn. |
| **R42** | Gateway trusted header bị Client spoof. | Gateway strip/overwrite; backend kiểm service identity. |
| **R43** | AS của một tenant bị đổi URI trong deploy. | Chỉ allowlisted config, không lộ token sang endpoint sai. |
| **R44** | Lượng token guessing làm tăng introspection calls. | Rate-limit, bulkhead, cache quotas chống AS DoS. |
| **R45** | Token multi-audience hợp lệ tại hai RS nhưng scope khác. | Mỗi RS áp dụng own route/object authorization. |

### Ưu tiên test liên quan cross-RS

Những trường hợp **R02, R03, R04, R07, R17–R19, R23–R26, R29–R30, R34–R35 và R40** đặc biệt quan trọng vì chúng bắt lỗi **token confusion, wrong-AS routing, cache pollution và sender-binding downgrade**. Đây là các lỗi khó nhìn thấy nếu chỉ test token hợp lệ ở một RS.

### Kiểm khả năng chịu lỗi, không chỉ HTTP status

Nếu một request không được phép:

- Không có DB update hoặc event nghiệp vụ trái quyền.
- Không dùng AS credential của RS khác.
- Không gọi thêm AS thứ hai ngoài trust domain đã xác định.
- Không có raw token/certificate private material trong log.
- Không tạo positive-cache success từ timeout/AS 5xx.
- Không tạo negative-cache marker từ lỗi audience của một token đang active.

**Test phải quan sát các side effects và outbound introspection calls**, không chỉ assert một HTTP 401/403.

## 32. Kịch bản rollout: tách một introspector chung thành hai

Nhiều hệ thống ban đầu dùng:

```text
One Spring Boot application
    OpaqueTokenIntrospector (shared)
        AS URI = commerce/introspect
        client = api-shared-rs
    Routes:
        /orders/**
        /payments/**
```

Sau đó muốn tách quyền và vận hành:

```text
Two logical RS configurations
    ordersIntrospector:
        AS URI = commerce/introspect
        client = orders-rs
        aud = api://orders

    paymentsIntrospector:
        AS URI = commerce/introspect
        client = payments-rs
        aud = api://payments
```

### Các bước migration an toàn

1. **Inventory** tất cả routes, AS/issuer, token audiences, scopes, RS credentials và downstream callers.
2. **Chuẩn hóa contract**: AS phát token với expected `aud`/scope và cấp đúng quyền introspection cho từng RS.
3. **Cấp danh tính RS riêng** trên AS; không thu hồi credential cũ trước khi các route dùng identity mới đã được kiểm thử.
4. **Chuẩn bị bean per-RS** với `@Qualifier` và audience validator; không đổi global fallback thành allow-all.
5. **Chuyển route một cách kiểm soát** sang chain `securityMatcher` phù hợp; test chain ordering.
6. **Test với token cũ và mới**: audience của token cũ có thể không khớp policy mới. Không tạm bỏ aud validation để giấu lỗi migration; dùng kế hoạch cấp lại token/migration đúng.
7. **Phân vùng cache**: gắn policy version/RS caller vào namespace, không sử dụng entry cũ từ shared identity.
8. **Phân vùng HTTP pool/circuit/metrics** và set timeout theo SLO mỗi API.
9. **Canary deploy** với security test traffic, theo dõi 401/403/AS credential errors và failed matchers.
10. **Rotate/revoke shared RS credential** sau khi xác nhận không còn route phụ thuộc; làm theo AS rotation process.

### Kế hoạch rollback

Rollback phải có **giới hạn rõ về security**. Không nên “tạm cho Payments chấp nhận Orders token” để khôi phục uptime. Có thể rollback binary/config sang bản **vẫn kiểm audience/scope đúng** và credential còn được AS cho phép, hoặc tạm từ chối một phần traffic an toàn cho tới khi sửa.

**Không đưa client secrets vào ticket hoặc log CI/CD** để điều tra vì sao canary trả AS HTTP 401. Dùng secret reference/version và telemetry redacted.

### Compatibility với token cũ

Nếu token trước đây có `aud=["api://commerce"]` và sau migration yêu cầu `api://orders`, không tự suy hai audiences tương đương. Có thể:

- Phát lại access token audience mới thông qua AS.
- Duy trì **policy chuyển đổi có thời hạn và được duyệt** nếu có lý do, giới hạn rõ RS/tenant/TTL.
- Giữ API compat endpoint riêng trong khoảng chuyển đổi, có telemetry/alert.

**Không mở audience accept-all** dù chỉ định “tạm thời” mà không có threat model và sunset date.

## 33. Runbook: một RS nhận 401 hàng loạt sau thay cấu hình

### Triệu chứng

- Orders hoạt động, Payments trả 401 cho mọi request.
- AS logs có nhiều lỗi introspection credential của `payments-rs`.
- Hoặc Payments nhận nhiều token `active:true` nhưng audience không khớp.

### Bước 1: Phân loại lỗi theo tầng

```text
Incoming API request
    |
    +-- No/invalid Bearer header?
    |
    +-- Wrong SecurityFilterChain selected?
    |
    +-- Correct OpaqueTokenIntrospector bean injected?
    |
    +-- Correct trusted AS URI / RS credential?
    |
    +-- AS returns active:false?
    |
    +-- AS returns active:true but aud/scope invalid?
    |
    +-- Timeout / TLS / cache issue?
    |
    +-- Object-level authorization denied?
```

**Không gộp mọi HTTP 401 thành “user token expired”.** RS credential sai hoặc AS outage là nguyên nhân vận hành khác hẳn bearer token bị revoke.

### Bước 2: Xác minh đúng identity và route

- Service/route đang chạy qua chain Orders hay Payments?
- `@Order`/`securityMatcher`/Gateway rewrite có đúng?
- AS URI có phải endpoint **allowlisted và đúng trust domain**?
- Credential RS có bị revoke/rotate sai, hết hạn cert hoặc thiếu quyền?
- Expected audience có khớp AS-issued tokens trong migration window?
- Positive/negative cache có namespace theo RS và policy version không?

Không in nguyên HTTP `Authorization` header, token hoặc secret vào debug console.

### Bước 3: Khôi phục mà không bypass authorization

1. Nếu sai matcher/bean, **sửa cấu hình** và deploy theo rollback/canary process.
2. Nếu AS credential hết hạn, **rotate đúng RS identity**; không dùng tạm secret của RS khác.
3. Nếu AS timeout, áp dụng timeout/bulkhead/circuit breaker, trusted replicas cùng issuer khi hợp đồng cho phép; không nhận `active:true` giả.
4. Nếu token sai audience do migration, xin **token audience đúng**; không cho phép token của Payments truy cập Orders.
5. Nếu cache bị polluted, **invalidate namespace liên quan** và tiếp tục kiểm AS; không bỏ verification.
6. Theo dõi auth success/failure, introspection AS calls, wrong-audience denial và object-level side effects.

### Bước 4: Postmortem

Ghi nhận:

- Root cause (chain match, AS permission, audience, cache, network hay token issuance).
- Thời gian ảnh hưởng và các RS/tenant bị tác động.
- Có cross-RS unauthorized access hay chỉ availability error?
- Quá trình secret rotation/migration đã thiếu test gì?
- Cách phát hiện sớm bằng per-RS metrics và integration tests.

**Khi chưa thể khẳng định config đúng, ưu tiên từ chối protected action hơn là cho phép mọi Bearer token để phục hồi traffic.**

## 34. Các anti-pattern dễ gây lỗ hổng đa Resource Server

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Một `OpaqueTokenIntrospector` singleton dùng cho mọi RS mà không có policy. | Sai AS/credential/audience và blast radius lớn. | Introspector per-RS, chain-specific injection. |
| Coi URI introspection riêng là đủ, không kiểm audience. | Token active của RS A có thể truy cập RS B. | Exact audience validator + AS access policy. |
| Dùng cùng client secret introspection toàn hệ thống. | Leak một service ảnh hưởng mọi RS, audit khó. | Credential riêng, rotation/least privilege. |
| Nhầm `client_id` response với RS credential identity. | Audit và authorization sai actor. | Phân biệt OAuth Client với introspection client. |
| Cho caller tự chọn AS URI. | SSRF, raw token gửi tới attacker. | Trusted route/issuer registry, allowlist. |
| Thử mọi AS tới khi một AS nói `active:true`. | Token disclosure và confused deputy. | Chọn trust domain trước, không token fishing. |
| AS `active:false` → fallback issuer khác. | Bypass quyền introspection, sai trust. | Không fallback khác issuer. |
| AS timeout → tạo principal success. | Fail open. | Fail closed, cache còn hạn chỉ khi policy cho phép. |
| Catch `BadOpaqueTokenException` chung rồi cache inactive. | Local wrong-audience rejection bị hiểu thành AS inactive. | Chỉ negative cache strict AS active:false. |
| Global positive cache theo raw token. | Dùng metadata sai caller/audience/tenant. | HMAC + trusted namespace + TTL. |
| Cache hit bỏ qua kiểm audience/tenant/owner. | Cross-resource/cross-tenant access. | Authorization đầy đủ mỗi request. |
| Đặt `@Primary` cho Orders introspector rồi để Payments auto-inject. | Payments dùng sai AS/credentials. | `@Qualifier` explicit per chain. |
| Quên `securityMatcher` hoặc `@Order`. | Route chọn sai filter chain. | Integration test full route matrix. |
| Catch-all `permitAll` để sửa 401 migration. | Public endpoint ngoài ý muốn. | Fallback deny, public routes explicit. |
| JWT-parse opaque token để lấy `iss`. | Kết quả không tin cậy/parse fail. | Trusted AS routing; introspection. |
| Dùng `X-Audience` do Client gửi làm expected aud. | Audience bypass. | Expected audience từ deploy/policy. |
| Coi `orders:read` cho phép mọi order. | BOLA/IDOR. | Subject/tenant/owner policy. |
| Forward Orders token tới Payments mặc dù aud sai. | Token replay ở downstream/trust confusion. | Token exchange/service credential. |
| Dùng mTLS RS→AS thay Client→RS proof. | Tưởng token đã sender-constrained nhưng chưa. | Verify từng binding đúng hop. |
| Cache DPoP `jti` proof như introspection metadata. | Replay proof across HTTP requests. | Per-request proof/replay validation. |
| Dùng một HTTP pool/circuit toàn cluster không quotas. | Noisy-neighbor, cascade outages. | Per-RS/AS bulkhead và budget. |
| Log raw token hoặc secret để debug routing. | Credential leak. | Redacted telemetry + request IDs. |
| Chỉ dùng `opaqueToken()` MockMvc test, không fake AS HTTP. | Không bắt wrong URI/Basic credential. | Real introspection integration tests. |
| Rollback bằng cách tắt audience validation. | Tăng unauthorized access risk. | Rollback có security invariant và migration token. |

## 35. Checklist production và câu hỏi tự kiểm tra

Trước khi đưa nhiều Resource Servers dùng opaque token lên production:

1. **Lập inventory** tất cả RS, AS/issuer, audience, scopes, tenants và OAuth Clients.
2. **Định danh từng RS** ở introspection endpoint với credential/role riêng theo least privilege nếu AS hỗ trợ.
3. **Chỉ kết nối tới trusted AS URI** từ cấu hình/registry allowlisted; không thử token ở mọi issuer.
4. **Bảo vệ credential RS→AS**, TLS và secret/certificate rotation; không nhầm với OAuth Client `client_id`.
5. **Cấu hình `OpaqueTokenIntrospector` đúng per-RS** hoặc bảo đảm AS/RS isolation có hợp đồng rõ.
6. **Kiểm audience exact-match** và `active:true` Boolean; token active sai audience phải từ chối.
7. **Kiểm route scope/role** và quyền object-level theo subject/tenant; không dùng global `isAuthenticated()` cho mọi action.
8. **Nếu nhiều chains trong một Spring Boot process**, dùng `@Qualifier`, `securityMatcher`, `@Order` và fallback deny.
9. **Nếu nhiều microservices**, cô lập config/env/secrets/network/cache giữa deployments.
10. **Nếu nhiều AS**, route AS theo resource/trust context đáng tin trước khi gửi opaque token.
11. **Không fallback khác issuer** khi AS trả inactive, timeout hoặc RS credential lỗi.
12. **Nếu Gateway làm authentication**, bảo vệ Gateway→backend và chống Client spoof headers/identity context.
13. **Dùng token exchange/service credential** cho RS→RS khi audience delegation khác, không forward token tùy tiện.
14. **Tách cache theo AS/RS/audience/tenant/policy version**, TTL tôn trọng `exp`/revocation SLA/`no-store`.
15. **Tách resilience budget/circuit/bulkhead** theo RS hoặc AS trust domain; fail closed khi không xác minh được.
16. **Xác minh sender-binding** DPoP/mTLS ở từng request nếu token loại đó được yêu cầu.
17. **Data minimization/secret hygiene**: không log raw bearer, introspection secret hoặc full PII claims.
18. **Test cross-RS**: token A dùng ở B, secret A dùng ở B, wrong AS, audience missing, chain overlap.
19. **Test outage và revocation** theo từng AS/RS, không nhầm `active:false` với timeout/AS HTTP 401.
20. **Canary deploy và rollback an toàn**, không tắt audience validation để “sửa” migration.

### Câu hỏi ôn tập

**1. Hai RS dùng cùng introspection URI có thể vẫn là “cấu hình riêng” không?**  
Có. Chúng có thể dùng **RS credentials, quyền introspection, audience validators, HTTP client, cache và timeout policies riêng** dù URI trùng nhau.

**2. AS trả `active:true` cho token Orders, Payments có được chấp nhận không?**  
Không, nếu `aud` không cho phép Payments hoặc thiếu scope/policy của Payments. `active:true` không có nghĩa token hợp lệ cho mọi RS.

**3. `client_id=orders-web` trong introspection response có phải credential của Orders RS?**  
Không. Đây thường là OAuth Client được cấp token. Orders RS dùng một credential **riêng** để gọi AS.

**4. Vì sao không thử một opaque token ở nhiều AS để tìm issuer?**  
Vì có thể làm lộ raw bearer token cho AS sai trust domain, tạo SSRF/confused deputy và che lỗi phân tuyến. AS phải được chọn từ context đáng tin trước.

**5. Hai `SecurityFilterChain` có `@Order` nhưng không có `securityMatcher` thì sao?**  
Chain trước có thể match mọi request và chain sau không chạy. Phải kiểm chain matcher/order và fallback denial bằng integration tests.

**6. Cache introspection có được dùng chung cho Orders và Payments không?**  
Chỉ khi đã thiết kế **namespace, caller permissions, audience, tenant, TTL và metadata isolation** đúng. Mặc định không chia sẻ một global entry theo raw token.

**7. Gateway đã introspect token thì backend có cần authorization nữa không?**  
Có. Backend cần tin cậy Gateway→backend context và vẫn kiểm **scope, audience, tenant, object permissions** theo hợp đồng; không tin header identity do Internet tự khai.

**8. Orders muốn gọi Payments bằng token có `aud=api://orders` nên làm gì?**  
Nếu AS hỗ trợ và policy cho phép, xin **token exchange** sang Payments audience; hoặc dùng service credential riêng khi tác vụ không đại diện cho user.

**9. Có mTLS giữa RS và AS thì token Client→RS có tự sender-bound không?**  
Không. Hai hop khác nhau, cần kiểm DPoP/mTLS certificate binding riêng tại Client→RS khi được yêu cầu.

**10. AS timeout ở Payments nhưng Orders vẫn khỏe — có nên cho Payments skip introspection?**  
Không. Payments phải **fail closed** nếu không có cache hợp lệ được phép; dùng resilience isolation để tránh lan lỗi nhưng không bỏ xác thực.

**Ghi nhớ cốt lõi:** **Cấu hình introspection riêng là cô lập quyền xác minh token theo Resource Server**, không đơn thuần đổi URL. Với nhiều RS, mỗi resource phải biết **AS đáng tin nào, RS credential nào, expected audience nào, scope và quyền tài nguyên nào, TTL và resilience policy nào**. Spring Security hỗ trợ các `OpaqueTokenIntrospector` và `SecurityFilterChain` riêng, nhưng kiến trúc phải chủ động ngăn **token/AS confusion, cache contamination, sai audience, bypass Gateway và thiếu sender binding**. Token `active:true` chỉ bắt đầu quá trình authorization — không kết thúc nó.

### Tài liệu tham khảo tiêu chuẩn và API

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Architecture: SecurityFilterChain](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — SecurityFilterChain](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/SecurityFilterChain.html)
- [Spring Security Test — MockMvc OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)



