# Batch không phù hợp: vì sao không nên gom opaque token introspection tùy tiện

**Đề bài:** Một hệ thống OAuth 2.0 dùng **opaque access token** có 20.000 yêu cầu API mỗi giây. Mỗi lần cache miss, **Resource Server (RS)** phải xác minh token với **Authorization Server (AS)** qua endpoint **token introspection (RFC 7662)**. Khi tải tăng, nhóm phát triển đề xuất “gom 50 tokens, gửi một lần introspection, trả một mảng `active`; như vậy số HTTP requests giảm 50 lần”.

Lập luận đó có vẻ đúng về số lần gọi mạng, nhưng có hai vấn đề cơ bản:

1. **RFC 7662 định nghĩa một token cho mỗi introspection request/response**, không định nghĩa định dạng batch nhiều tokens phổ quát. Một request có `token` là một token được hỏi; response có `active` cho token đó. Gửi một mảng `tokens[]` hoặc nhiều field `token` không có nghĩa AS tuân RFC 7662 phải hiểu nó.
2. Ngay cả khi AS và RS cùng hỗ trợ một **batch extension riêng**, việc gom tokens vào một hàng đợi có thể tăng **tail latency**, gây **head-of-line blocking**, làm khó phân loại errors, rò rỉ metadata giữa caller/tenant/issuer, làm retry khuếch đại tải và trì hoãn quyết định từ chối token đã thu hồi.

Bài **“Batch không phù hợp”** thuộc chương **Performance** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Trọng tâm là **khi nào batch opaque token introspection không phù hợp**, vì sao, cách đánh giá performance có bằng chứng, và những lựa chọn thay thế an toàn: **connection pooling, HTTP/2 multiplexing khi được hỗ trợ, cache có TTL giới hạn, single-flight trên cùng token, bounded concurrency, backpressure, giảm request dư thừa, kiểm soát retry và kiến trúc fan-out**. Mọi tối ưu đều phải bảo toàn **scope, audience, expiration, issuer, tenant context, revocation và fail-closed behavior**.

Ví dụ dùng RFC 6749/6750/7662/7009, Java 17+, Spring Boot 3.x, Spring Security 6.x, REST, WebFlux và các hệ thống phân tán. Tên class/constructor/configuration có thể thay đổi theo phiên bản; ví dụ code giải thích nguyên tắc chứ không phải bảo đảm chạy nguyên văn trong mọi project. Token, URL và credentials đều **giả lập**.

> **Quy tắc thực hành:** Đừng tạo một “batch introspection” chỉ để giảm số outbound HTTP calls mà chưa chứng minh AS có contract extension tương thích và chưa đo **p95/p99 của quyết định authentication**, revocation freshness, quyền truy cập theo token và hành vi lỗi. **Ưu tiên tối ưu luồng introspection một token theo RFC 7662 trước.**

## 1. Vấn đề thật: per-token authentication có chi phí gì?

Trong luồng tiêu chuẩn, client gửi một Bearer token T khi gọi protected resource:

```http
GET /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_SYNTHETIC_ACCESS_TOKEN
```

Nếu không có verified cache entry hợp lệ, RS gọi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <SYNTHETIC_RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_ACCESS_TOKEN&token_type_hint=access_token
```

AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "client_id": "synthetic-client",
  "exp": 1893456000
}
```

Đây là **hợp đồng một token**. `active:true` mới là một phần của validation: RS phải xác minh thêm resource/audience, expiration, issuer/profile, scopes, holder binding và tenant/domain policies khi phù hợp. `active:false` cũng có thể được AS trả trong HTTP 200.

### 1.1. Vì sao mỗi call có chi phí?

Một network call có thể bao gồm:

- Chờ connection pool slot.
- DNS/TCP/TLS nếu kết nối chưa được thiết lập.
- HTTP serialization và round-trip time (RTT).
- AS caller authentication và rate limiting.
- AS token locator lookup, tenant routing, DB/KMS/cache.
- Xây và gửi introspection metadata.
- JSON parsing và tạo Spring Authentication.
- Validation scope/audience/expiration.
- Metrics/traces và cache write.

Nếu RS dùng connection pooling với keep-alive, **không phải call nào cũng trả chi phí TCP/TLS handshake**. Vì thế “batch giảm n lần TLS overhead” có thể là giả định sai ngay từ đầu.

### 1.2. Chỗ nào mới là bottleneck?

```mermaid
flowchart LR
    CLIENT["Clients"] --> RS["Resource Server"]
    RS --> CACHE{"Fresh token cache?"}
    CACHE -->|Hit| AUTH["Route & domain authorization"]
    CACHE -->|Miss| POOL["HTTP client pool / bounded concurrency"]
    POOL --> AS["RFC 7662 AS introspection"]
    AS --> STORE["AS token store"]
    AS --> POOL
    POOL --> AUTH
    AUTH --> API["Protected operation"]
```

Tắc nghẽn có thể nằm ở **RS pool acquire**, **mạng**, **AS database**, **caller quotas** hoặc **stale cache/revocation events**. Một batch wrapper không tự giải quyết AS DB lookup n lần; nó có thể chỉ biến n HTTP requests thành một request chứa n DB lookups, rồi tạo một hàng đợi mới.

## 2. RFC 7662 không có batch introspection chuẩn

RFC 7662 định nghĩa một endpoint nhận **một** tham số bắt buộc `token` (token được introspect), và tùy chọn `token_type_hint`. Response JSON có thuộc tính `active` Boolean cho token đang được hỏi, kèm metadata tùy chọn như `scope`, `client_id`, `sub`, `aud`, `exp`.

**Không có định dạng batch chuẩn như:**

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/json

{
  "tokens": ["opq_T1", "opq_T2", "opq_T3"]
}
```

Cũng **không** có một response batch chuẩn:

```json
{
  "results": [
    {"token": "opq_T1", "active": true},
    {"token": "opq_T2", "active": false}
  ]
}
```

Hai ví dụ trên là **phản ví dụ cho wire contract**: không phải RFC 7662 và không nên sao chép vào API public rồi gọi “chuẩn OAuth introspection”. Đặc biệt response lặp lại raw tokens làm tăng nguy cơ log/leak.

### 2.1. Còn nhiều tham số `token` thì sao?

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded

token=opq_T1&token=opq_T2&token=opq_T3
```

Đây **không phải** batch contract của RFC 7662. Cách framework parse duplicate form fields có thể khác nhau: chọn giá trị đầu/cuối, trả 400, hoặc reject theo validation. Không được dựa vào behavior tình cờ để “xác minh nhiều token”.

### 2.2. AS có thể định nghĩa vendor extension không?

Có thể một AS/vendor **chủ động cung cấp endpoint riêng** như `/introspect/batch` theo **private protocol**. Nhưng khi đó cần hợp đồng thiết kế riêng, conformance tests, security review và cam kết deployment của cả RS/AS. **Không được mặc định Spring Security hay mọi AS đều hỗ trợ.**

### 2.3. Token exchange không phải introspection batch

**RFC 8693 Token Exchange** cho phép AS cấp token mới dựa trên subject/actor tokens và policy; đây không phải “gửi danh sách 50 access tokens để AS trả 50 `active`”. Tương tự **RFC 7009 Revocation** là quy trình thu hồi token/grant, không cung cấp batch introspection cho RS.

### 2.4. Token format không thay đổi HTTP contract

JWT có thể được verify chữ ký offline khi profile cho phép; opaque token thường phải introspect. Một JWT được gửi tới RFC 7662 vẫn là **một token được introspect**, không làm endpoint trở thành batch. Không chuyển sang giải pháp tự parse opaque token hoặc đoán issuer từ chuỗi token để tránh mạng.

## 3. Ba loại “batch” dễ bị nhầm

| Trường hợp | Đang batch thứ gì? | Đánh giá |
| --- | --- | --- |
| **Business batch API** | Một request hợp lệ với một Bearer token thao tác 100 objects | **Phù hợp khi có object-level authorization cho từng item**; thường chỉ introspect một token |
| **Nhiều inbound API requests** | Mỗi request mang token khác nhau | Batch introspection không phải RFC 7662 chuẩn; rủi ro chờ và cross-context |
| **Nhiều concurrent calls cho cùng token T** | Nhiều requests đều cần xác minh **cùng** một token | Dùng **single-flight**, cache verified hoặc coalescing theo key tin cậy; không cần batch protocol |
| **Một service gọi nhiều downstream APIs** | Delegation/token exchange/fan-out | Quản lý audience/scope và tokens đúng từng downstream; không gom tokens khác context |
| **AS nội bộ xử lý nhiều token DB rows cùng transaction** | Một thuật toán storage private phía AS | Không đồng nghĩa một wire-level RFC 7662 batch; cần isolation/freshness/atomicity riêng |
| **Vendor batch introspection extension** | Nhiều token IDs trong private request | Chỉ dùng nếu AS/RS cùng hỗ trợ, có threat model, tests và SLO |

### 3.1. Một Bearer token cho 100 order IDs

Client gửi:

```http
POST /api/orders/bulk-export HTTP/1.1
Authorization: Bearer opq_VALID_READ_TOKEN
Content-Type: application/json

{"orderIds":["order-a","order-b","order-c"]}
```

RS **xác minh token một lần** (hoặc dùng trusted cache), rồi phải kiểm tra **tenant/owner/ACL cho từng order**. Đây là business batching, hoàn toàn khác batch introspection.

Sai:

```text
valid token with orders.read
    -> allow all requested order IDs regardless of tenant
```

Đúng:

```text
valid token with orders.read
    -> for each order: check owner/tenant/ACL
    -> deny or redact unauthorized objects per product contract
```

### 3.2. Hai requests dùng cùng token

```text
Request A: GET /orders, token T
Request B: GET /orders, token T

Cache miss simultaneously.
```

Nếu triển khai **single-flight** an toàn, hai requests có thể đợi **một** trusted introspection call với cùng issuer/resource/context, nhận cùng token validation outcome. Nhưng **vẫn cần phân quyền riêng theo operation/object của A và B**, không cache “request A được phép” rồi dùng cho B.

### 3.3. Hai requests dùng hai tokens

```text
Request A: token T1, scope orders.read
Request B: token T2, scope orders.write
```

Không chia principal/authorities hay timeout decisions giữa T1 và T2 chỉ vì chúng đến trong cùng cửa sổ 5ms. Mỗi token cần **independent, trusted** decision và identity context.

## 4. Vì sao batch nhiều token có thể *chậm hơn*?

Một batch scheduler muốn gom đủ `b` tokens sẽ giữ yêu cầu đầu tiên trong hàng đợi cho tới khi:

- Đủ batch size `b`; hoặc
- Hết **batch collection window** `W`; hoặc
- Có trigger flush khác.

Request đến sớm có thể chờ gần `W` **trước khi HTTP call bắt đầu**. Nếu batch worker xử lý chậm nhất một token, cả batch có thể bị chặn.

### 4.1. Tính p99, không chỉ số outbound calls

```text
Individual introspection:
  request arrives -> send immediately -> AS completes -> auth gate

Batch introspection:
  request arrives -> wait to collect peers
                  -> batch request -> AS processes tokens
                  -> split results -> auth gate
```

Giảm HTTP call count không đồng nghĩa giảm **auth gate latency**. Nếu collection window 20ms và bình thường AS introspection p95 chỉ 8ms, batch tự tạo overhead lớn hơn network benefit trong phần lớn traffic.

### 4.2. Một mô hình độ trễ đơn giản

Giả sử token i được nhận lúc `a_i`. Batch phát ra lúc `F`, AS xử lý đến thời điểm `C`, rồi RS trả quyết định:

\[
L_i^{\mathrm{batch}}\approx(F-a_i)+(C-F)+L_{\mathrm{dispatch}}.
\]

Trong đó:

- `F-a_i` là **queue wait**, có thể gần `W`.
- `C-F` là service time của batch.
- `L_dispatch` là thời gian tách và trả kết quả.

Individual with pooled connection:

\[
L_i^{\mathrm{single}}\approx L_{\mathrm{pool}}+L_{\mathrm{RTT}}+L_{\mathrm{AS}}+L_{\mathrm{parse}}.
\]

Không thể kết luận `L_batch < L_single` nếu chưa đo distributions, queueing và AS processing model.

### 4.3. Head-of-line blocking

```mermaid
sequenceDiagram
    autonumber
    participant A as Request T1
    participant B as Request T2
    participant Q as Batch Queue
    participant AS as Private Batch AS
    A->>Q: T1 at t=0ms
    Note over Q: Wait for more tokens
    B->>Q: T2 at t=15ms
    Q->>AS: Submit [T1,T2] at t=20ms
    Note over AS: T2's tenant shard is slow
    AS-->>Q: Whole batch response at t=500ms
    Q-->>A: Decision T1 at t=500ms
    Q-->>B: Decision T2 at t=500ms
```

Nếu T1 có thể introspect độc lập trong 15ms, nó đã phải chờ gần 500ms do T2. Nếu private AS streaming results per token, có thể giảm blocking nhưng tăng giao thức, cancellation và correlation complexity. **RFC 7662 single-token flow không đặt vấn đề tách nhiều kết quả.**

### 4.4. Batch size lớn làm tăng request payload

Với n opaque tokens kích thước trung bình `s` bytes, batch body khoảng `O(n \cdot s)` cộng metadata. Ngay cả khi HTTPS bảo vệ transport, token values là **bearer credentials**: request/response body lớn làm tăng rủi ro in logs, proxy buffering, WAF body limits, memory pressure và retry serialization.

### 4.5. Traffic thấp gây flush-delay

Ở những vùng có ít requests, batch không đủ size nên request đầu thường đợi hết `W`. Do đó batch có thể làm giảm throughput cost ở peak nhưng làm p99 tệ đi ở off-peak. SLO phải được đo theo **region, tier, traffic profile và request criticality**.

## 5. Bài toán throughput: giảm request count chưa đủ

Giả sử:

```text
Inbound protected requests:      12,000 / second
Positive cache hit ratio:          90%
Cache misses needing AS:          1,200 / second

Each RFC7662 call can reuse HTTP connection.
```

Một người đề xuất batch size 20 để “giảm từ 1.200 calls/s xuống 60 batch calls/s”. Nhưng AS **vẫn phải quyết định state cho 1.200 distinct tokens/s**, có thể phải làm 1.200 token-store lookups/s, cộng logic per-tenant/audience/caller.

### 5.1. Tách ba loại throughput

| Metric | Điều nó đo |
| --- | --- |
| `inbound_requests_per_second` | API throughput của RS |
| `introspection_http_attempts_per_second` | Outbound network calls, tính cả retries |
| `introspection_tokens_examined_per_second` | Số token instances AS phải xác minh |
| `as_token_store_lookups_per_second` | AS database/cache work |
| `rs_authenticated_decisions_per_second` | Final token decisions, tính cả cache |
| `revocation_stable_denies_per_second` | Verified deny propagation/synthetic probes |

Batch chỉ chắc chắn giảm **một phần số HTTP requests** nếu được triển khai đúng; không bảo đảm giảm số token verifications hoặc storage lookups.

### 5.2. CPU, network và database khác nhau

Nếu bottleneck là TCP connection setup, có thể **keep-alive/connection reuse** giải quyết tốt hơn batch. Nếu AS DB lookup là bottleneck, batch có thể không giúp hoặc cần vectorized lookup/DB query được AS thiết kế đặc biệt. Nếu RS pool pending cao, cần bounded connections/queue và backpressure; đưa tất cả tokens vào một batch scheduler khác có thể chỉ dời bottleneck.

### 5.3. Số liệu và kết luận phải có control group

Benchmark ít nhất ba configurations:

1. **RFC 7662 one-token**, keep-alive/HTTP client pooling chuẩn.
2. **RFC 7662 one-token + fresh verified cache/single-flight** theo security policy.
3. **Vendor batch extension**, chỉ nếu hỗ trợ thực và audit security qua đầy đủ tests.

So sánh: throughput, p50/p95/p99 auth gate, AS HTTP attempts, AS tokens examined, DB QPS, CPU, memory, queue age, retry amplification và **revocation-to-deny**. Không chỉ so `requests/s`.

## 6. Ranh giới bảo mật: không batch qua issuer, audience và tenant

Một token dùng cho Orders không thể dùng để auth Billing chỉ vì cả hai được gửi trong một batch.

| Token | Issuer | Audience | Tenant | Scope | Kết luận |
| --- | --- | --- | --- | --- | --- |
| T1 | AS-A | Orders | Alpha | `orders.read` | Có thể GET Orders Alpha |
| T2 | AS-A | Orders | Beta | `orders.write` | Không phải token Alpha |
| T3 | AS-B | Billing | Alpha | `billing.read` | Không phù hợp Orders |
| T4 | AS-A | Orders | Alpha | `orders.write`, revoked | Phải DENY |
| T5 | AS-A | Orders | Alpha | `orders.read`, expired | Phải DENY |

Một “batch result map” được key bởi `sub`/`client_id` hoặc token prefix có thể trộn outcomes giữa những tokens khác nhau. Một response map lộ metadata của T2 cho RS chỉ được phép introspect T1 có thể thành cross-tenant data leak.

### 6.1. AS caller permissions vẫn áp dụng từng token

RFC 7662 yêu cầu introspection endpoint được bảo vệ; AS có thể giới hạn RS caller chỉ được nhìn token thuộc một audience/tenant/resource. Một private batch AS phải **kiểm tra authorization riêng cho từng item**. Không cho phép một “admin batch endpoint” dùng shared Basic credential truy cập mọi issuer/tenant trừ khi được thiết kế/phê duyệt rõ ràng.

### 6.2. Không tự route token tới AS từ token string

Opaque token là chuỗi không có claims công khai đáng tin. Không dùng prefix, độ dài hoặc ký tự đầu để suy issuer rồi gửi token sang mọi AS trong một batch “để xem AS nào nhận”. Đó là token disclosure và issuer confusion risk. Mapping issuer phải đến từ **trusted routing context/registry**, không do attacker điều khiển.

### 6.3. Scope/audience metadata là per-token

Ngay cả private batch thành công cho 50 tokens, RS vẫn phải tính:

```text
T_i is active?
T_i issued by trusted AS?
T_i valid for requested audience?
T_i not expired/revoked?
T_i sender-bound to current request?
T_i granted required scope?
T_i subject/tenant allowed target object?
```

Không cho phép **batch-level active** nghĩa là tất cả tokens active. Không dùng **union of scopes** giữa các tokens.

### 6.4. Token theft amplification

Batch body chứa 50 Bearer token strings. Nếu một proxy/error logger/trace capture body, một lần leak có thể lộ **50 credentials cùng lúc**, không phải 1. Cần redaction ở source, HTTPS, fixed endpoint, body-size bounds và secret handling; nhưng cấu trúc nhiều tokens vẫn tăng blast radius so với single-token calls.

### 6.5. Sender-constrained tokens

DPoP (RFC 9449) hoặc mTLS certificate-bound access token (RFC 8705) có thể đi cùng opaque token. **RS phải kiểm tra proof/certificate của request client→RS**, không thể chỉ nhận kết quả `active:true` trong batch rồi cho phép mọi caller sử dụng token. Holder proof validation vẫn là per-request, không phải per-batch.

## 7. Batch errors không thể thay quyết định từng token

Một AS trả `HTTP 503` cho private batch gồm 50 tokens:

- AS đã xử lý được bao nhiêu tokens?
- Có token bị revoke không?
- Response có partial results không?
- Retry cả 50 có làm tăng tải AS hay tạo stale decisions?
- Client nào nhận lỗi trước/hết deadline?
- Token nào được phép share cache response?
- Một AS caller permission error có nghĩa tất cả token invalid không?

Nếu giao thức không định nghĩa rõ **partial success, item-level errors, correlation IDs, deadlines và atomicity**, mọi request có thể bị fail chung một cách khó debug. Khi không có trusted result, RS phải **fail closed** cho token tương ứng, không cho phép dựa trên token khác cùng batch.

### 7.1. Từng lỗi có nghĩa khác nhau

| Kết quả từ AS | Ý nghĩa | RS xử lý |
| --- | --- | --- |
| `200 {"active":true}` | Token đang active theo AS policy | Tiếp tục validation/policy |
| `200 {"active":false}` | Token inactive/không được công bố | Deny token, thường 401 invalid_token |
| AS HTTP 401 vì RS caller auth sai | RS→AS credential failure | Fail closed/dependency incident |
| AS HTTP 429 | AS rate limiting | Bounded retry/backoff hoặc fail closed |
| AS HTTP 503/timeout | Không có kết luận token | Fail closed nếu không có fresh trusted cache |
| Token active nhưng scope thiếu | Authorization denial | 403 insufficient_scope |
| Token active nhưng tenant/object ACL deny | Domain policy denial | 403/404 theo privacy policy |

Tại private batch, các ý nghĩa đó vẫn tồn tại **theo từng token**; lỗi toàn HTTP không nên được chuyển thành `active:false` cho cả danh sách.

### 7.2. Đừng negative-cache lỗi batch

Sai:

```text
batch(T1..T50) -> HTTP 503
for each Ti:
    negativeCache[Ti] = active:false  # WRONG
```

HTTP 503 chỉ chứng minh dependency error, không chứng minh 50 tokens inactive. Khi AS hồi phục, tokens hợp lệ sẽ bị sai 401 nếu negative-cache 503.

### 7.3. Đừng cho phép cả batch nếu một token hợp lệ

Sai:

```text
if any batch result active=true:
    mark entire batch as authenticated
```

Phải là **independent decisions**. Ngay cả trong một business batch API sử dụng **một** Bearer token, quyền trên từng object vẫn cần kiểm tra riêng.

---

## 8. Lựa chọn thứ nhất: không introspect lại cùng token cho từng item

Sai lầm hiệu năng phổ biến là ứng dụng có **một Bearer token** nhưng lại gọi introspection trong vòng lặp business objects:

```java
// PHẢN VÍ DỤ: N+1 introspections cho cùng một credential.
for (String orderId : request.orderIds()) {
    OAuth2AuthenticatedPrincipal principal =
        introspector.introspect(rawBearerToken);
    orderService.export(orderId, principal);
}
```

Với 100 orders, code tạo 100 introspection calls dù token không thay đổi. Giải pháp **không phải batch 100 token copies**, mà là để **Spring Security authentication filter** xác minh Bearer token một lần cho inbound request, rồi truyền **trusted security context** đến business layer.

### 8.1. Luồng hợp lý

```mermaid
flowchart TD
    C["POST /orders/bulk-export<br/>Bearer token T"] --> F["Spring Bearer authentication<br/>one verification of T"]
    F --> S{"Scope orders.read?"}
    S -->|Không| D["403 insufficient_scope"]
    S -->|Có| L["For each order ID"]
    L --> A["Verify owner/tenant/ACL"]
    A -->|Allowed| X["Export authorized object"]
    A -->|Denied| Y["Per-item deny/redact as policy"]
```

**Một lần token authentication ≠ một lần domain authorization**. Scope kiểm soát loại thao tác; tenant/ACL kiểm soát đối tượng cụ thể. Bỏ qua object-level checks để giảm latency là lỗi BOLA/IDOR.

### 8.2. Spring Security Servlet configuration

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurity {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        return http
            // Stateless Bearer-header API example only:
            // cookie/session/BFF apps need a CSRF threat assessment.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/orders/bulk-export")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque -> {}))
            .build();
    }
}
```

Cấu hình `opaqueToken` yêu cầu AS introspection URI/caller auth và Spring dependencies đúng phiên bản. Đoạn code **không tự bảo đảm audience/tenant validation**: hệ thống cần AS contract/RS validator và domain ACL. Public health endpoints cũng phải được thiết kế riêng thay vì mở chung `permitAll`.

### 8.3. Controller không nhận raw token để tự introspect vòng lặp

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class BulkOrderController {
    private final ExportService exportService;

    BulkOrderController(ExportService exportService) {
        this.exportService = exportService;
    }

    @PostMapping("/api/orders/bulk-export")
    ExportResult export(
            @RequestBody ExportRequest request,
            Authentication authentication) {
        // Authentication has already passed the RS security chain.
        // ExportService must check ACL per order and tenant.
        return exportService.exportAuthorizedOrders(
            request.orderIds(), authentication);
    }
}
```

`ExportRequest`, `ExportResult` và `ExportService` là types ứng dụng minh họa; không phải Spring framework APIs. Không đưa raw bearer token vào business service nếu service chỉ cần subject/scopes/tenant được xác minh.

### 8.4. Rủi ro khi fan-out job bất đồng bộ

Nếu API tạo background job xử lý hàng nghìn orders, job có thể chạy sau khi token `exp` hoặc quyền user đã bị thu hồi. Không giữ raw token lâu trong job queue để “tái introspect hàng loạt”. Nên có **explicit delegation/job authorization model**, revalidation/permission snapshot hợp lý với business risk, AS token exchange nếu cần và scope/audience giới hạn. **Đăng nhập lúc tạo job không bảo đảm mọi thao tác tương lai được phép**.

## 9. Lựa chọn thứ hai: HTTP connection reuse thay vì batch body

### 9.1. Keep-alive / pooled connections

Thay vì mở một TCP+TLS connection cho mỗi token:

```text
connect -> TLS -> introspect T1 -> close
connect -> TLS -> introspect T2 -> close
connect -> TLS -> introspect T3 -> close
```

dùng:

```text
trusted connection pool
    -> introspect T1
    -> reuse connection for T2
    -> reuse connection for T3
```

Điều này **vẫn giữ RFC 7662 one-token semantics** trong mỗi request. Nó có thể giảm handshake overhead và phù hợp với existing Spring HTTP clients; hiệu quả phụ thuộc transport, connection lifetime, proxy, AS capacity.

### 9.2. HTTP/2 multiplexing, nếu hai phía hỗ trợ

HTTP/2 có thể multiplex nhiều **độc lập HTTP requests** trên một connection. Đây **không phải batch introspection**: mỗi stream vẫn có một `POST /introspect` và một `token`. Nếu AS/proxy không hỗ trợ HTTP/2 hoặc không tối ưu concurrent streams, phải có fallback/connection pool policy; không tuyên bố HTTP/2 luôn tốt hơn HTTP/1.1.

### 9.3. Connection pool tuning

| Thông số | Quá thấp | Quá cao |
| --- | --- | --- |
| Max connections | Pool pending, p99 tăng | AS bị flood, FD/memory tăng |
| Max pending acquisitions | Fail nhanh khi spike | Queue lớn, timeout khó đo |
| Pool acquire timeout | Nhiều từ chối khi tải spike | Treo lâu, chậm fail closed |
| Connect/TLS timeout | Lỗi sai dưới jitter mạng | Giữ slot quá lâu |
| Read/response timeout | False timeouts | Thread/connection bị giữ |
| Total operation deadline | Request fail quá sớm | Retry xuyên qua inbound deadline |
| Idle lifetime | Handshake overhead | Stale connections, proxy idle resets |

**Không** chỉ tăng max connections khi AS đang chậm; có thể làm cả AS/token store sụp vì tăng concurrency. Tối ưu dựa trên p95/p99 auth gate, queue time và AS-side DB metrics.

### 9.4. Safe HTTP client telemetry

Đo các trường:

```text
introspection_http_attempts_total
introspection_http_duration_seconds
introspection_pool_pending
introspection_connect_timeout_total
introspection_response_timeout_total
introspection_caller_auth_error_total
introspection_retry_attempts_total
```

Metrics có labels bounded `issuer_alias`/`resource_alias`/`outcome`; không dùng raw token, HMAC fingerprint, Basic secret, client-controlled URL hoặc user ID làm labels.

### 9.5. HTTP pipelining không phải API batching

Không dùng “HTTP pipelining” như một cách bí mật gửi nhiều `token` trong một request. Multiplexing/pooling giữ các request độc lập ở protocol boundary, giúp AS trả kết quả và lỗi riêng cho từng token.

## 10. Lựa chọn thứ ba: cache introspection nhưng giới hạn freshness

Một verified positive result cho T có thể được cache nếu **AS–RS contract và security policy cho phép**. Đây là cách có thể giảm AS QPS nhiều lần khi **cùng token được dùng cho nhiều API calls**.

### 10.1. Định nghĩa cache đúng

```text
key:
  trustedIssuer + resourceAudience + tenantContext +
  callerProfile + HMAC_SHA256(cacheKey, rawToken)

value:
  verifiedTokenMetadata:
    active=true
    scopes, audience, expiry, principal context
    cacheWrittenAt, absoluteExpiresAt, ASStateVersion if provided
```

Không dùng `sub`/`client_id` làm cache key: một subject/client có thể sở hữu nhiều access tokens với scope, expiry, audience, holder binding và revocation khác nhau.

### 10.2. TTL positive không vượt `exp`

Nếu AS trả `exp` đáng tin:

\[
TTL_{\mathrm{positive}}
=
\max\left(0,
\min\left(TTL_{\max},\,exp-now-skew\right)\right).
\]

RFC 7662 không bắt buộc `exp` luôn xuất hiện; với metadata không có expiry, cần bounded TTL theo AS–RS contract hoặc không cache. Không kéo dài TTL tự động trên cache hit.

### 10.3. Ví dụ tác động lên QPS

```text
12,000 inbound requests/s
90% fresh verified positive cache hit
=> ~1,200 cache misses/s (assuming one lookup/request)
=> AS HTTP QPS near 1,200 + bounded retries
```

Giảm AS QPS thông qua cache có thể lớn hơn batch collection window, nhưng phải trả chi phí **revocation freshness**. Đừng tối ưu `hit ratio` mà bỏ qua token đã revoke.

### 10.4. Những trạng thái cache không được gộp

| Cache outcome | Quyết định |
| --- | --- |
| `hit_positive_fresh` | Có thể dùng verified metadata theo policy, vẫn check scope/domain |
| `hit_negative_fresh` | Trusted `active:false`, deny theo negative TTL |
| `hit_deny_marker` | Token đã bị revoke, deny ngay |
| `expired` | Không dùng stale positive như chứng cứ |
| `miss` | Introspect AS |
| `dependency_timeout` | Không có kết luận token mới; fail closed nếu không có fresh proof |
| `cache_error` | Online verify hoặc fail closed |
| `stale_write_blocked` | Late active response không ghi đè deny |

### 10.5. Cache không thay object authorization

`SCOPE_orders.read` từ cache chỉ chứng minh token có một scope. User vẫn có thể không được xem order X, hoặc membership tenant đã thay đổi. Tách **token identity/claims freshness** khỏi **object authorization/policy state**. Nếu business ACL cần near-real-time freshness, cache token metadata không hợp thức hóa stale ACL.

### 10.6. Negative-cache timeout là sai

```text
AS HTTP 503 -> cache T as inactive    # WRONG
AS read timeout -> cache T as revoked # WRONG
```

AS outage/timeout chỉ là **unknown token state**, không phải AS verified `active:false`. Sau AS hồi phục, token có thể vẫn hợp lệ.

### 10.7. “Stale-if-error” tăng rủi ro

Nếu RS dùng một cached `active:true` đã hết TTL khi AS outage, token đã revoke có thể được chấp nhận sau logout/incident. Nếu có yêu cầu exception, phải có threat model, strict bound, trusted deny channel, security sign-off và SLO. **Không dùng stale positive mặc định để đạt performance 99,9%**.

## 11. Lựa chọn thứ tư: single-flight theo **cùng token**

Nếu 100 concurrent requests dùng **cùng token T** và cùng trusted validation context, RS có thể gom **100 future waiters thành một RFC 7662 call**.

### 11.1. Single-flight ≠ batch multi-token

```mermaid
flowchart TD
    A["GET A, T"] --> KEY["Token/context HMAC key"]
    B["GET B, T"] --> KEY
    C["GET C, T"] --> KEY
    KEY --> IN{"In-flight call exists?"}
    IN -->|Yes| WAIT["Attach bounded waiter"]
    IN -->|No| CALL["Start one RFC7662 POST for T"]
    CALL --> DEC["Verified token result"]
    WAIT --> DEC
    DEC --> PER["Each request checks its own route/ACL"]
```

Một HTTP request vẫn chứa **một token**; số caller chờ kết quả có thể nhiều. Điều này giảm duplicate AS QPS trong một race khi cache miss, **không chia identity của nhiều tokens**.

### 11.2. Key phải đủ context

Một key gợi ý:

```text
(
  trusted_issuer,
  resource_audience,
  tenant_context_if_applicable,
  introspection_caller_profile,
  token_hmac_fingerprint
)
```

Phần context chỉ lấy từ trusted server config/routing registry. Không để client spoof issuer/tenant hoặc dùng raw token trong metrics/logs. Không single-flight T1/T2 vì cùng `sub`.

### 11.3. Bound waiters và deadlines

Single-flight không nên cho 100.000 waiters treo trên một AS call:

- Giới hạn số waiters/timeout.
- Đặt per-inbound-request deadline và global AS-call deadline.
- Cancellation một waiter không nhất thiết cancel shared call khi các waiters khác còn cần.
- Khi tất cả waiters cancel, transport có thể được cancel theo policy.
- Không cache negative khi AS timeout.
- Không giữ raw token trong futures ngoài lifetime cần thiết.
- Có retry budget không nhân với số waiters.

### 11.4. Revocation race

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant K as Trusted cache/deny
    participant EV as Revoke event consumer

    RS->>AS: Introspect T (in-flight)
    Note over AS: AS commits revoke of T
    EV->>K: Deny marker and fencing generation
    AS-->>RS: Old active=true arrives late
    RS->>K: Conditional store active result
    K-->>RS: Reject due to deny marker
    RS-->>RS: No authenticated principal returned
```

Chỉ `cache.evict(T)` có thể thất bại nếu in-flight response ghi active **sau eviction**. Cần **deny-wins, generation fence/atomic conditional write** và trusted AS event/refresh contract.

### 11.5. Pseudocode có deadline

```text
function verifyOpaqueToken(token, context, authDeadline):
    key = trustedIssuerResourceContext(context) + HMAC(token)

    if trustedDenyStore.hasDeny(key):
        return DENIED_REVOKED

    entry = cache.get(key)
    if entry.isFresh() and entry.matchesTrustedContext(context):
        return validateForRequest(entry, context)

    result = singleFlight.run(
        key,
        timeoutBound = authDeadline,
        task = () => introspectOneTokenUsingRFC7662(token, context)
    )

    if trustedDenyStore.hasDeny(key) or result.version < denyGeneration:
        return DENIED_REVOKED

    if result.active == false:
        return DENIED_INVALID

    require result.active == true
    validateIssuerAudienceExpirySender(result, context)
    cachePositiveConditionally(result, denyGeneration)

    return validateForRequest(result, context)
```

Pseudocode này là **mô hình**, không phải implementation production: cần cụ thể hóa atomicity, scope/tenant authorization, peer trust, event ordering, cache persistence, timeouts và errors. Một deny lookup timeout không được hiểu là “không có deny marker”.

### 11.6. Quyết định scope vẫn theo request

Nếu request A cần `orders.read` và B cần `orders.write`, single-flight có thể chia sẻ **token metadata verified**, nhưng A/B phải kiểm tra scopes độc lập. Không cache kết luận “A authorized” làm kết luận “B authorized”.

## 12. Lựa chọn thứ năm: bounded parallelism thay vì một batch queue

Với tokens độc lập, có thể gửi **nhiều RFC 7662 requests song song** qua pooled connections, nhưng giới hạn concurrency.

### 12.1. Sequential vs bounded parallel calls

```text
10 distinct tokens, one RS:
Sequential:
  T1 then T2 then ... T10

Bounded parallel (e.g. 4):
  T1 T2 T3 T4
  T5 T6 T7 T8
  T9 T10
```

Nếu AS có đủ capacity, bounded parallelism có thể giảm makespan so với sequential. Nó không cần thay RFC 7662 wire protocol, và errors vẫn dễ ánh xạ **per-token**.

### 12.2. Vì sao không unlimited parallel?

Với 1.000 tokens, `parallelism=1000` có thể:

- Bão hòa HTTP pool.
- Tăng p99 do AS DB connection contention.
- Làm AS rate-limit 429.
- Khuếch đại retries.
- Gây memory/thread exhaustion.
- Trộn tenant priorities.
- Làm event/revoke paths chậm vì AS bị chiếm resources.

Concurrency là một **budget**, không phải quyền mở unlimited connections để đạt throughput.

### 12.3. Little's Law để ước lượng concurrency

Với arrival rate `\lambda` (calls/s), average time in system `W` (seconds), average in-flight `L`:

\[
L = \lambda W.
\]

Ví dụ `\lambda=1200/s` và `W=0.05s` dẫn đến in-flight trung bình khoảng 60, **chưa bao gồm burst, retry, queue và p99**. Đây không phải công thức tự động chọn pool size: cần load tests, AS capacity và quotas.

### 12.4. Bulkhead per issuer/resource

Nếu AS-A chậm, không để nó giữ mọi pool slots của AS-B. Dùng bounded semaphores/queues theo **trusted issuer/caller** khi phù hợp. Trong multi-tenant, fairness có thể dựa vào verified tenant tiers hoặc bounded scheduling; không dựa vào untrusted `X-Tenant-Id`.

### 12.5. Đừng tăng AS QPS bằng retry vô hạn

Nếu AS đang trả 429/503, bounded parallelism + retry storm có thể làm sự cố lớn hơn. Retry classifier phải bỏ qua `active:false`, wrong audience, insufficient scope, caller 401/403, TLS trust failure. Chỉ transient errors có thể retry trong **total deadline**.

## 13. Quản lý retry khi có nhiều tokens

### 13.1. Per-token retries, không retry “cả đám”

Giả sử vendor private batch chứa 50 tokens nhưng chỉ một token bị lỗi storage:

```text
Results:
  T1..T49: verified
  T50: storage timeout
```

Nếu retry cả batch, AS phải xác minh lại 49 tokens đã có trusted result. Nếu cho 49 requests đi qua rồi chỉ retry T50, protocol phải đảm bảo correlation, authz, consistency, replay và expiry per item. Với RFC 7662 one-token, retry **chính request của T50** là đơn giản hơn.

### 13.2. Retry không giúp kết luận token invalid

| Outcome | Retry trong request? |
| --- | --- |
| `200 active:false` | Không |
| `200 active:true` đúng aud/exp | Không cần |
| Token thiếu scope | Không |
| Token wrong issuer/audience/exp | Không |
| AS HTTP 401/403 caller credential | Không retry với cùng credential |
| TLS certificate verification failure | Không |
| AS HTTP 429/502/503/504 | Có thể bounded/backoff/`Retry-After` |
| TCP connect/read timeout | Có thể bounded, nếu AS contract cho phép |
| AS JSON malformed | Thường không retry mù, cần alert/protocol review |

### 13.3. Tổng deadline phải thắng retry budget

Nếu inbound auth deadline là 800ms:

```text
Attempt 1: 300ms
Backoff:    80ms
Attempt 2: <= remaining 420ms
Stop if no remaining budget
```

Không đặt `maxRetries=3` với mỗi attempt 800ms rồi tuyên bố request đáp ứng auth deadline 800ms. Backoff/jitter, pool acquisition và network I/O phải nằm trong tổng.

### 13.4. Retry-After và proxy retries

AS HTTP 429 có `Retry-After: 2` nhưng inbound request chỉ còn 200ms: không giữ client chờ 2s; fail closed/dependency status theo contract. Nếu gateway/service mesh cũng retry POST, phải đếm **actual AS requests** để đo amplification thay vì chỉ xem application retries.

### 13.5. Negative caching khác circuit breaker

Cache `active:false` là trạng thái token authoritative theo AS. Circuit breaker OPEN là trạng thái **dependency unavailable**; không convert circuit OPEN thành 401 invalid_token hay 403 insufficient_scope. Metrics cần tách final auth fail-closed với token invalid.

---

## 14. Spring WebFlux: song song business work, không nhân số lần introspection

`ReactiveOpaqueTokenIntrospector` xác minh **một token string** và tạo `Mono<OAuth2AuthenticatedPrincipal>`. Spring Security WebFlux có thể xác thực Bearer credential tại filter chain trước khi controller/service xử lý danh sách objects. Không gọi introspector bên trong `flatMap(orderId -> ...)` cho cùng token.

### 14.1. Reactive security chain

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveOrdersSecurity {
    @Bean
    SecurityWebFilterChain ordersApi(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.POST, "/api/orders/bulk-export")
                    .hasAuthority("SCOPE_orders.read")
                .pathMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque -> {}))
            .build();
    }
}
```

Cấu hình này là ví dụ scope gate; không tự thay audience/issuer validation, DPoP/mTLS proof, tenant/object authorization hay CSRF policy cho cookie/BFF. Các property AS URI/RS caller credentials cần cấu hình riêng theo version.

### 14.2. Bounded concurrency sau khi principal đã được xác minh

```text
1. Spring filter chain authenticates bearer T exactly once per inbound request.
2. The app obtains verified principal/tenant context.
3. Enforce SCOPE_orders.read for operation.
4. For each requested order ID, with bounded concurrency:
     fetch order by verified tenant + id;
     check ownership/ACL;
     export only authorized data.
5. Return item-level result under privacy policy.
```

Một business batch sử dụng 1 token không cần 100 online introspection calls. **Không biến việc auth một token thành cho phép mọi object trong request**.

### 14.3. Reactive handler pseudocode

```java
// Illustrative service method; application-specific types.
Flux<ExportItemResult> exportAuthorized(
        Flux<String> orderIds,
        VerifiedUser principal,
        OrderRepository repository,
        int maxConcurrency) {

    return orderIds.flatMap(orderId ->
        repository.findByTenantAndId(principal.tenantId(), orderId)
            .flatMap(order ->
                checkObjectAcl(principal, order)
                    .flatMap(allowed -> allowed
                        ? exportOrder(order)
                        : Mono.just(ExportItemResult.denied(orderId))))
            .switchIfEmpty(
                Mono.just(ExportItemResult.notFound(orderId))),
        maxConcurrency
    );
}
```

Types/helpers là ví dụ, cần hoàn thiện request size limits, ordering, authorization consistency và response privacy; `denied` và `notFound` có thể phải thống nhất để tránh object enumeration. Không `block()` trên Netty event loop.

### 14.4. Reactive cancellation

Nếu client disconnect trước khi RS có introspection response, outer subscription có thể bị cancel; không có business operation nào được bắt đầu trước authentication. Nếu một HTTP AS result tới muộn, cache writer vẫn phải kiểm tra trusted deny state. Không dùng global `Mono.cache()` vô hạn cho `active:true`.

## 15. So sánh đúng performance: AS QPS không bằng auth latency

| Số đo | Boundary | Ý nghĩa |
| --- | --- | --- |
| `inbound_auth_requests/s` | Client→RS | Requests đòi xác minh |
| `as_http_attempts/s` | RS→AS, gồm retry | HTTP/network load |
| `as_tokens_examined/s` | AS token validation | Work thực |
| `as_token_store_lookups/s` | AS DB/cache | Storage load |
| `auth_gate_p95/p99` | Inbound request | User-facing authentication latency |
| `as_attempt_p95/p99` | Một HTTP AS attempt | Network/AS latency |
| `pool_pending` | RS HTTP client | Resource saturation |
| `queue_wait_p95/p99` | Batch extension nếu có | Head-of-line/collation overhead |
| `dependency_unknown/s` | RS final auth decision | Fail-closed availability |
| `revoke_to_stable_deny_p99` | AS commit→mọi RS | Security freshness |
| `stale_allow_violations` | Synthetic probe | Security incident |

Một extension có thể giảm outbound AS calls 70% nhưng làm auth gate p99 tăng 400ms và không giảm DB lookups. **Chỉ nhìn HTTP QPS là sai mục tiêu**.

### 15.1. Một mô hình chi phí

Giả sử `k` tokens đều khác nhau, network overhead `C_http`, token verification lookup `C_lookup`:

\[
C_{\mathrm{single}}(k) \approx k(C_{\mathrm{http}}+C_{\mathrm{lookup}}),
\]

\[
C_{\mathrm{batch}}(k) \approx C_{\mathrm{http}}+
kC_{\mathrm{lookup}}+C_{\mathrm{batch\_overhead}}.
\]

Đây là **mô hình đơn giản** chưa tính keep-alive/HTTP2, concurrency, queueing, cache, AS vectorized DB reads và deadlines. Nếu lookup là bottleneck, giảm `C_http` không thay `k C_lookup` đáng kể. Nếu traffic thấp, collection window tạo **chi phí hàng đợi** dù AS đã nhanh.

### 15.2. Queueing/collation overhead

Nếu batch worker flush mỗi `W` milliseconds:

\[
L_{\mathrm{batch,item}} =
T_{\mathrm{wait\_to\_flush}}
+T_{\mathrm{AS\ batch}}
+T_{\mathrm{dispatch}}.
\]

`T_wait_to_flush` có thể gần `W` đối với request đầu tiên. Tail latency còn chịu slowest token/shard. Không áp dụng mô hình theo trung bình thay cho đo p99 thực tế ở workloads peak/off-peak.

### 15.3. Little's Law cho concurrency planning

Với miss arrival rate `\lambda`, average system time `W`:

\[
L = \lambda W.
\]

Ví dụ 1.200 AS calls/s và trung bình 50ms cần khoảng 60 in-flight calls ở trạng thái ổn định; burst, retries, queue và p99 có thể cao hơn. Công thức **không tự chọn pool size**, phải test capacity của RS/AS.

### 15.4. Đừng trộn denominators

Một inbound request retry hai lần:

```text
Inbound authentication request:   1
AS HTTP attempts:                2
AS timeout attempts:             1
AS active response:              1
Final authentication verified:   1
Final dependency failure:        0
```

Nếu private batch một HTTP request chứa 50 items, các counters càng phải tách **HTTP attempts**, **items examined**, **item decisions** và **inbound requests**.

## 16. Nếu có vendor batch extension: đó là giao thức riêng

Một private batch introspection protocol chỉ nên xem xét khi **AS lẫn RS đều được quản trị, AS thật sự hỗ trợ bulk lookup, benchmark có lợi ích rõ và security review đã hoàn tất**. Không gọi endpoint này là “RFC 7662 batch”.

### 16.1. Contract review bắt buộc

1. AS có endpoint/version dành riêng cho private batch không?
2. Mọi items có thuộc cùng trusted issuer/caller permission domain không?
3. Caller có quyền introspect **từng token** trong batch không?
4. Có giới hạn số items, total bytes và token length không?
5. Có bảo vệ tránh duplicate IDs hoặc duplicate token entries gây đè result không?
6. Per-item `active`/`inactive`/`unknown` có schema và JSON types rõ không?
7. Có phân biệt whole-call failure và per-item failure không?
8. Partial success và out-of-order results có ý nghĩa gì?
9. Response có correlation IDs không chứa raw Bearer tokens không?
10. Cửa sổ gom batch/queue deadline/timeout được giới hạn thế nào?
11. Một slow tenant shard có block mọi items không?
12. Cache key, deny marker và revocation fencing áp theo từng token không?
13. Một AS HTTP 401 caller credential ảnh hưởng tất cả items ra sao?
14. AS logging/proxy/tracing có capture 50 raw tokens trong body không?
15. DPoP/mTLS holder proof được RS kiểm chứng per inbound request không?
16. Retry whole batch có lặp lại 49 items đã verified không?
17. Có metrics per-item và per-HTTP request độc lập không?
18. Có fallback sang RFC 7662 one-token qua **same trusted AS** khi extension unavailable không?
19. Có multi-tenant/issuer authorization tests và privacy review không?
20. Private schema có kế hoạch versioning/rollback không?

### 16.2. Ví dụ *không chuẩn RFC 7662*

Một schema giả định:

```http
POST /internal/token-validation/batch HTTP/1.1
Host: trusted-auth-internal.example
Authorization: Basic <SYNTHETIC_RS_BATCH_CREDENTIAL>
Content-Type: application/json

{
  "items": [
    {"id": "correlation-1", "token": "opq_SYNTHETIC_T1"},
    {"id": "correlation-2", "token": "opq_SYNTHETIC_T2"}
  ]
}
```

Ví dụ response:

```json
{
  "results": [
    {"id": "correlation-2", "status": "inactive"},
    {
      "id": "correlation-1",
      "status": "active",
      "scope": "orders.read",
      "aud": "https://api.orders.example",
      "exp": 1893456000
    }
  ]
}
```

**Đây là một private API giả lập để phân tích**, không phải contract của RFC 7662 hay Spring Security. AS phải check caller rights theo item. Không dùng raw token làm response correlation ID, không lộ metadata tenant khác, không tin indexes khi results có thể reorder. Response schema cần quy định lỗi, duplicate ID, partial success, size, TLS và explicit version.

### 16.3. Whole-call vs per-item failure

| Failure | Nghĩa | Xử lý |
| --- | --- | --- |
| AS HTTP 401 do caller | Toàn request chưa được phép | No per-item result trusted, fail closed |
| Request body > max | Whole-call schema/size violation | Reject, no fallback allow |
| Item T1 inactive | Token T1 not active | Deny T1 |
| Item T2 active | Verified metadata for T2 | Check aud/exp/scope/tenant |
| Item T3 shard timeout | Unknown T3 | Fail closed T3, do not negative-cache |
| Duplicate correlation IDs | Ambiguous mapping | Reject/protocol error |
| Partial response/truncated JSON | Untrusted incomplete message | Fail closed affected/all per strict contract |

Một per-item error không nên ép retry toàn bộ 50 tokens; mỗi item có auth deadline và retry budget riêng.

### 16.4. Revocation state nhất quán

Nếu AS revoke T2 trong lúc batch in-flight, old `active:true` có thể tới muộn. RS phải kiểm tra deny marker/generation trước khi cache/allow. Không lấy batch timestamp làm một “đơn vị trạng thái” chung cho tất cả tokens.

### 16.5. Side-channel và lộ tokens

Một batch chứa nhiều Bearer strings làm tăng blast radius nếu proxy/correlation logs capture body. Body size và timing của một item có thể tiết lộ token existence/tenant partition. AS caller auth, per-item authorization, quota, TLS, strict schema/redaction là bắt buộc. Không đưa raw token list vào traces/metrics.

### 16.6. HTTP 207 không phải chuẩn batch OAuth

`207 Multi-Status` có ý nghĩa trong WebDAV; dùng HTTP 207 **không biến private batch introspection thành chuẩn RFC 7662**. Nếu protocol chọn status code khác, cần client/server contract rõ và regression tests.

## 17. Khi nào "batch" hữu ích nhưng không phải introspection?

- **Business batch:** Một user token dùng để export nhiều orders; token auth một lần, ACL theo object.
- **Bulk object authorization:** Một PDP có thể có contract đánh giá nhiều objects dưới **một verified principal**, không phải AS introspection.
- **AS administrative cleanup:** Internal DB/job có thể bulk revoke/expire tokens theo account, audit/revocation events; không phải resource server gửi raw tokens.
- **AS internal storage optimization:** Vectorized DB lookup có thể được AS dùng bên trong, nhưng wire-level RFC 7662 vẫn một-token-per-call.
- **Downstream token exchange/delegation:** RFC 8693 cấp token mới theo policy, không phải bulk introspection.
- **Background processing:** Dùng short-lived scoped delegation/job identity; không giữ vô hạn raw user Bearer tokens trong batch queue.

Không gom nhiều tokens từ các user/tenants thành một “super principal” để gọi downstream service.

## 18. Điều kiện loại trừ private batch

**Không chọn batch introspection** khi:

- AS chỉ implement RFC 7662.
- Không có per-token correlation và error contract.
- Tokens thuộc issuers/audiences/tenants khác nhau mà caller không được phép xem toàn bộ.
- Kết quả một token có thể cấp quyền cho token khác.
- Batch window/queue chạm auth deadline.
- AS DB/connection pools đã quá tải và batch chỉ tăng burst.
- Một item lỗi khiến whole batch retry không kiểm soát.
- Response còn raw token strings hoặc logs capture body.
- Không có max items/body bytes/concurrency.
- Không có fail-closed khi AS/Redis/deny store unavailable.
- Không có deny-wins và late-response fencing.
- Không có per-item expiry/audience/scope/holder checks.
- Không có overload, cancellation, partial failure tests.
- Chỉ so HTTP call count, không đo p99/security SLO.
- Không thể migrate/rollback private endpoint mà không fail open.

Nếu phần lớn điều kiện trên chưa được xử lý, **RFC 7662 one-token flow cùng cache/single-flight/connection reuse an toàn hơn và dễ kiểm chứng hơn**.

## 19. Metrics chứng minh hiệu quả và tính đúng

Một bộ metrics:

```text
oauth_token_verification_requests_total
oauth_introspection_http_attempts_total
oauth_introspection_tokens_examined_total
oauth_auth_gate_duration_seconds
oauth_introspection_http_duration_seconds
oauth_introspection_retry_attempts_total
oauth_introspection_pool_pending
oauth_introspection_cache_lookup_total
oauth_introspection_batch_queue_wait_seconds  # only if private batch exists
oauth_introspection_batch_items                # private extension
oauth_revocation_stale_write_blocked_total
oauth_revocation_stale_allow_violations_total
oauth_revocation_stable_deny_seconds
oauth_resource_scope_denied_total
oauth_token_verification_dependency_unknown_total
```

Tên metric là ví dụ custom; không mặc định tồn tại trong Spring. Không dùng token, HMAC token fingerprint, user/email, dynamic tenant IDs hoặc untrusted URL làm Prometheus labels.

### 19.1. PromQL ví dụ

```promql
# Outbound AS HTTP calls per second
sum by (issuer_alias) (
  rate(oauth_introspection_http_attempts_total[5m])
)
```

```promql
# p99 authentication latency across replicas
histogram_quantile(
  0.99,
  sum by (le, resource_alias) (
    rate(oauth_auth_gate_duration_seconds_bucket[5m])
  )
)
```

```promql
# Final fail-closed due to unknown dependency
sum(rate(oauth_token_verification_dependency_unknown_total[5m]))
```

Phải enable histogram buckets và verify actual exported metric names/tags. Không so average của p99 per pod; aggregate buckets trước.

### 19.2. Nhận diện một batch "thắng" giả

```text
AS HTTP calls per second:    -80%
AS tokens examined per sec: unchanged
AS DB lookup per sec:        unchanged
RS auth gate p99:            +350ms
Revoke stable-deny p99:      worse
```

Điều này không chứng minh batch tốt: **network call count giảm nhưng user latency/security có thể xấu đi**.

## 20. Benchmark A/B/C để quyết định

- **A — Baseline:** RFC 7662 one-token, pooled keep-alive connections, bounded concurrency.
- **B — Preferred optimization:** A + bounded TTL cache, deny overlay, single-flight same token, controlled retries/backpressure.
- **C — Private batch:** chỉ nếu AS hỗ trợ, full protocol/authorization tests và security parity với A/B.

### 20.1. Workloads cần đo

| Workload | Điều kiểm tra |
| --- | --- |
| Nhiều inbound requests cùng token | Cache/single-flight |
| Nhiều distinct tokens | AS lookup vs network overhead |
| Cache hit ratio 0%/50%/90% | AS avoidance và freshness |
| Peak burst 10× | Queue, p99, bulkhead |
| Low QPS | Batch flush delay |
| AS slow shard | Head-of-line blocking |
| 30% tokens inactive | Không retry invalid tokens |
| Mixed scope/audience | Không union authorities |
| Mixed issuer/tenant | Không cross-context leakage |
| AS caller 401 | Error classification |
| AS HTTP 429/503 | Backoff and retry budget |
| AS read timeout | Fail closed |
| Revoke while in-flight | Late active response blocked |
| Redis/event lag | Deny-freshness security behavior |
| Client cancellation | No orphaned queue/futures |
| Multi-region latency | Region p95/p99 |

### 20.2. Giữ đối chứng công bằng

Cùng AS/token dataset, load profile, resource constraints, retry budget, auth deadline, scopes/audience, AS caller permissions và security freshness policy. Warm-up JVM/HTTP pools, test cả cold/warm cache và lỗi recovery. Không đổi token type giữa A/B/C để gọi đó là cải tiến do batch.

### 20.3. Phải báo cáo cả performance và security

```text
Workload: inbound rps, distinct token rps, token reuse ratio.
Latency: auth gate p50/p95/p99, AS attempt p95/p99.
Capacity: AS HTTP calls, token-store lookups, CPU/DB, pool pending.
Cache: fresh hits, expired rejects, deny marker hits.
Resilience: retries, breaker OPEN, dependency unknown, recovery.
Security: 401 invalid, 403 insufficient scope, audience/tenant denials,
          revoke-to-stable-deny and no stale allow violations.
Privacy: no raw tokens in metrics/logs/traces.
```

Một private batch đáng chấp nhận chỉ khi **không regression security**, đáp ứng latency/error SLO và lợi ích vận hành đủ lớn bù chi phí private protocol. Nếu B đạt SLO, không có lý do mặc định chọn C.

---

## 21. Runbook: khi introspection QPS cao và có đề xuất batch

Một incident thường bắt đầu từ biểu đồ `AS HTTP attempts/s` tăng. Đừng thay đổi protocol ngay; điều tra theo trình tự:

1. **Xác nhận số inbound protected requests/s**, cache misses và distinct tokens/s. Nếu một client dùng cùng token nhiều lần, cơ hội cache/single-flight cao.
2. **Tách AS HTTP attempts và AS tokens examined**. Một HTTP POST/1 token không tương đương một database query trong mọi AS.
3. **Đo auth gate p50/p95/p99**, không chỉ AS HTTP p99. Nếu pool wait cao, điều chỉnh pool/bulkhead thay vì batch.
4. **Kiểm tra duplicate introspection**: cùng token/context có bị gọi nhiều lần trong một inbound request hoặc nhiều concurrent misses không?
5. **Kiểm tra route/business batch**: có N+1 introspection trong vòng lặp objects không?
6. **Xác định AS bottleneck**: DB token locator, tenant routing, Redis, KMS, caller auth, TLS hay network?
7. **Đo connection reuse**: keep-alive, connection lifetime, TLS handshake rate, HTTP/2 support của proxy/AS.
8. **Kiểm tra cache TTL/expiration**: quá ngắn có thể khiến QPS tăng, nhưng tăng TTL có thể phá revoke-to-deny SLO.
9. **Kiểm tra revoke path**: event lag/deny markers và late `active:true` responses.
10. **Kiểm tra rate limits 429**, backoff và AS caller quotas.
11. **Đo retry amplification** của RS, gateway và service mesh; một HTTP error có thể gây nhiều attempts.
12. **Xác minh issuer/resource/tenant isolation** trước khi tăng cache sharing hoặc single-flight.
13. **Kiểm tra burst/noisy-neighbor** và per-issuer/tenant-tier fairness.
14. **Chạy baseline benchmark** RFC 7662 one-token + pool, có cold/warm traffic.
15. **Thêm cache/single-flight bounded** nếu phù hợp security policy, benchmark lại.
16. **Chỉ đánh giá private batch** sau khi những bước trên chưa đáp ứng SLO và AS thực sự hỗ trợ.
17. **Không đánh đổi fail closed**: nếu AS unavailable, không có verified fresh state thì không tạo principal.
18. **Bổ sung regression tests** cho nguyên nhân đã xử lý; không tuyên bố “batch hiệu quả” từ một screenshot HTTP QPS.

### 21.1. AS QPS tăng nhưng không có latency regression

Nếu AS đáp ứng SLO và có headroom, việc thêm batch protocol có thể tăng complexity không cần thiết. Theo dõi capacity và cost, tối ưu targeted nếu có bottleneck thật.

### 21.2. AS QPS tăng cùng cache miss ratio

Kiểm tra AS token TTL, client token churn, cache key context, rollout có reset cache và token issuance pattern. Cache per token phải đúng freshness; **không** tăng positive TTL vô hạn để làm QPS giảm.

### 21.3. AS QPS tăng nhưng user-facing p99 không tăng

Có thể connection reuse đủ tốt. Một vendor batch vẫn có thể tiết kiệm network requests nhưng tăng complexity/security risk. Cần cost-benefit với p99, AS storage load và privacy; không bắt buộc đổi.

### 21.4. AS QPS thấp nhưng API p99 tăng

Có thể circuit breaker OPEN, batch queue flush quá chậm, AS DB shard chậm hoặc cache deny lookup đang timeout. Kiểm tra final auth `dependency_unknown` và response latency; ít calls không có nghĩa AS healthy.

### 21.5. 403 tăng sau tối ưu cache/batch

Phân biệt AS scope metadata per token với route policy. Có thể custom mapper làm mất `SCOPE_orders.write` hoặc response correlation sai gán read-only scope vào write token. Không tự thêm quyền để “sửa 403”.

### 21.6. 401 tăng sau retry/batch

AS `active:false` hợp lệ, wrong audience/expiration hoặc AS caller credential lỗi có thể bị gộp thành invalid token. Phân loại theo boundary. Không negative-cache timeout/HTTP 503 thành `active:false`.

### 21.7. Revoked token vẫn ALLOW

Ưu tiên **security incident**. Kiểm tra AS authoritative revoke, event lag, L1/L2 stale cache, late response cache write, inter-region propagation và private batch correlation. Nếu freshness không được bảo đảm, fail closed/bypass unsafe cache theo incident policy; không tiếp tục dùng batch để có tỷ lệ 2xx cao.

### 21.8. Private batch trả partial response rồi timeout

Không cho phép các items chưa được xác minh; các kết quả đã nhận phải có per-item integrity/correlation và trusted complete-message semantics do protocol định nghĩa. Nếu không, cả message có thể không đáng tin; fail closed. Không biến timeout thành token inactive và không tự retry toàn batch ngoài deadline.

## 22. Bài thực hành: chứng minh batch không phù hợp

Mục tiêu: dùng mock AS và Orders API để chỉ ra **business batch có thể dùng một token verification**, trong khi **gửi nhiều token vào RFC 7662 introspection** không được hỗ trợ theo chuẩn. Đo tác động của pooling, cache và single-flight trên performance/safety.

### Bước 1 — Viết test contract

```text
Resource: Orders API
AS: local RFC 7662 mock
GET scope: orders.read
POST scope: orders.write
Opaque token T: active, aud=Orders, exp=future
Raw tokens/credentials: synthetic only
```

Không sử dụng credentials production, không probe public AS không thuộc quyền quản trị.

### Bước 2 — Mock AS một-token

```http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <SYNTHETIC_RS_SECRET>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_T&token_type_hint=access_token
```

AS trả `{"active":true, ...}` với audience/scope/exp, hoặc `{"active":false}`. Bảo đảm mock endpoint **không tự chấp nhận JSON tokens[]** vì RFC 7662 không định nghĩa điều đó.

### Bước 3 — Spring Resource Server cấu hình

Ví dụ `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

Trong test, thay trusted AS URI bằng local mock AS; không thay bằng untrusted host do client kiểm soát. Dùng secret từ env/test fixtures.

### Bước 4 — Đo baseline một token / một request

Gửi một GET `/api/orders` với T. Verify:

```text
AS received one form POST with token T.
Authentication had only verified SCOPE_orders.read.
GET may pass if domain ACL permits.
No raw token or Basic secret logged.
```

### Bước 5 — Business batch 100 orders

Gửi POST `/api/orders/bulk-export` với 100 order IDs và **một Bearer T**. Đặt route scope gate `SCOPE_orders.read` và object ACL. Verify inbound request auth một lần; count AS calls qua MockWebServer.

### Bước 6 — Chứng minh N+1 anti-pattern

Một isolated test fixture chủ động gọi introspector trong loop 100 lần sẽ tạo AS calls ≈100 (nếu no cache). Không đưa anti-pattern vào production. So với filter-first flow chỉ cần một token validation per inbound request, chưa tính cache/retry.

### Bước 7 — Sai contract nhiều tokens

Gửi request thử nghiệm `token=T1&token=T2` hoặc JSON `{"tokens":["T1","T2"]}` tới **mock RFC 7662 strict**. Verify reject theo test server contract, không bao giờ hiểu ngầm là validate tất cả tokens. Điều này minh họa **interoperability gap**, không khẳng định mọi AS có status code giống nhau cho duplicate fields.

### Bước 8 — Keep-alive pooling

Thực hiện nhiều RFC 7662 requests với distinct tokens qua pooled HTTP client. Đo connections mới, HTTP attempts, auth latency. Không thay đổi token validity logic.

### Bước 9 — Cache positive có TTL

Lặp cùng T qua 100 inbound requests trong TTL cho phép. Verify AS calls giảm, nhưng cache expiry không vượt `exp`. Một revoked token có trusted deny marker vẫn bị chặn.

### Bước 10 — Single-flight

Tạo 100 concurrent requests cùng T/cache miss. Nếu feature enabled, chỉ một in-flight AS call cho cùng trusted key, bounded waiters, metadata verified được share. Domain authorization và per-request deadline vẫn độc lập.

### Bước 11 — Distinct tokens

Tạo 100 tokens T1..T100 với scopes/audiences khác nhau. Verify không share principal/authorities, không single-flight theo `sub`/prefix. Bounded parallel RFC 7662 calls có thể nhanh hơn sequential.

### Bước 12 — AS slow shard

Một token AS lookup chậm hơn các tokens khác. Với RFC 7662 calls độc lập, các tokens nhanh vẫn có thể hoàn thành; private batch có thể gây head-of-line blocking. Đo p95/p99, không chỉ HTTP call count.

### Bước 13 — Scope and tenant mismatch

T1 active `orders.read`, T2 active `orders.write`, T3 tenant Beta. Verify không union scopes; mọi request vẫn check aud/exp/tenant/object. Một private batch mock bị correlation sai phải bị test phát hiện.

### Bước 14 — AS `active:false`

AS trả inactive nhanh cho token đã revoke. Verify 401 invalid_token theo contract, không retry. Không tính đó là AS dependency outage.

### Bước 15 — AS HTTP 503/timeout

AS không trả trusted state. Verify fail closed, no business side effect, retry/circuit breaker bounded, không cache timeout thành inactive. Một private batch cũng không được ALLOW item unknown.

### Bước 16 — Revocation race

Giữ một `active:true` response in-flight, commit revoke và áp deny marker, sau đó release response cũ. Verify no late allow, cache fence hoạt động và revoke-to-stable-deny trong security SLO.

### Bước 17 — Client cancellation

Cho client disconnect khi AS đang chậm. Verify không còn infinite retries/orphan futures; connection/pool metrics trở về mức bình thường. Trong single-flight, cancellation một waiter không gây sai quyết định cho waiters còn lại.

### Bước 18 — Compare A/B/C (nếu C tồn tại)

A = RFC 7662 pooled; B = A + cache/single-flight; C = AS private batch. Dùng cùng workload/AS resource limits/security controls; báo cáo p50/p95/p99, attempts, tokens examined, DB QPS, queue age, security SLO.

### Bước 19 — Telemetry privacy

Sinh synthetic token string `opq_DO_NOT_LOG_ME_TEST` và assert nó không xuất hiện trong exported Prometheus text, OpenTelemetry traces, application/proxy logs hoặc CI error dumps. Không test bằng live access token.

### Bước 20 — Kết luận thử nghiệm

Nếu A/B đáp ứng latency/security SLO và C chỉ giảm HTTP calls mà tăng queue p99 hoặc không có per-token security semantics, kết luận **batch không phù hợp**. Ghi nguyên nhân, rollback plan và test evidence, không kết luận chỉ từ bảng tính theoretical.

---

## 23. Ma trận kiểm thử — 100 trường hợp về batch và performance

Ma trận sau là **kịch bản để triển khai test**, không phải một test suite đã chạy trong bước viết bài này. Mỗi tình huống cần có expected status/error classification, security side-effect assertions và metrics tương ứng. Khi thử private batch, cần có mock AS thực sự hỗ trợ extension đó; không dùng RFC 7662 standard endpoint để giả vờ extension hợp lệ.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 001 | RFC 7662 nhận một `token` form field | Hợp đồng chuẩn, response per token |
| 002 | RFC 7662 nhận `token_type_hint` hợp lệ | AS xử lý một token theo policy |
| 003 | RFC 7662 request thiếu `token` | AS reject theo input validation |
| 004 | RFC 7662 nhận JSON `tokens[]` | Không tự coi là standard batch |
| 005 | RFC 7662 nhận duplicate form `token` fields | AS strict parsing/reject; không batch ngầm |
| 006 | AS trả HTTP 200 `active:true` | Token metadata được validate |
| 007 | AS trả HTTP 200 `active:false` | Token invalid, không AS error |
| 008 | AS trả `active:"true"` string | Reject schema, không tạo principal |
| 009 | AS trả HTTP 200 thiếu `active` | Reject/protocol error |
| 010 | AS trả partial/truncated JSON | Fail closed |
| 011 | Một Bearer token gọi một GET | Một token verification per inbound auth path |
| 012 | Một Bearer token export 100 orders | Auth token một lần, ACL từng object |
| 013 | Loop 100 orders gọi introspection 100 lần | Anti-pattern detected |
| 014 | Một token reused qua 100 requests, no cache | AS calls tương ứng số misses |
| 015 | Một token reused với fresh cache | AS avoidance theo TTL |
| 016 | Cache hit của GET reused cho POST | Vẫn kiểm tra route scope mới |
| 017 | `orders.read` token gọi POST write | 403 insufficient_scope |
| 018 | `orders.write` không phải `billing.refund` | Không union scopes |
| 019 | Token active sai audience | Deny dù scope trùng |
| 020 | Token active hết `exp` | Deny dù cache/stale có `active:true` |
| 021 | Token trusted revoke marker | Deny dù positive cache hit |
| 022 | Token holder DPoP proof thiếu/sai | Deny sender binding |
| 023 | mTLS token certificate mismatch | Deny sender binding |
| 024 | Tenant Alpha token xem object Beta | Domain tenant deny |
| 025 | Token owner không được xem order X | Domain ACL deny |
| 026 | Hai distinct tokens cùng `sub` | Không share cache principal |
| 027 | Hai distinct tokens cùng prefix | Không share cache principal |
| 028 | Hai issuers phát chuỗi token giống nhau | Cache tách trusted issuer |
| 029 | Một token tới nhiều resource audiences | Cache/resource context tách đúng |
| 030 | Same token/context 100 concurrent misses | Single-flight nếu feature enabled |
| 031 | Single-flight key chỉ dựa `sub` | Security regression detected |
| 032 | Single-flight key raw token loggable | Redaction/security test catches |
| 033 | Single-flight waiters không bound | Concurrency/DoS regression |
| 034 | One waiter cancels, others stay | Shared call remains correct per policy |
| 035 | All waiters cancel | Transport/resource cleanup |
| 036 | Single-flight AS timeout | All affected waiters fail closed |
| 037 | Single-flight late active after revoke | Deny-wins; no cache revival |
| 038 | Positive cache TTL quá `exp` | Security regression |
| 039 | Cache entry không `exp` infinite TTL | Security regression |
| 040 | Cache hit tự động refresh absolute TTL | Sliding freshness regression |
| 041 | Cached `active:false` reused trong bounded TTL | Deny per policy |
| 042 | Timeout cached như `active:false` | Regression: no negative cache |
| 043 | Cache Redis down, AS online | Online AS verify hoặc fail closed |
| 044 | Cache Redis down và AS timeout | Fail closed |
| 045 | L1 cache hit bỏ qua trusted deny overlay | Security regression |
| 046 | Revocation event arrives during AS call | Late response blocked |
| 047 | Revoke event duplicated | Idempotent deny |
| 048 | Revoke event consumed out of order | Version/fence rejects stale state |
| 049 | Revoke event channel lag vượt threshold | Cache considered untrusted per policy |
| 050 | High cache hit ratio nhưng stale revoked token ALLOW | Security SLO fails |
| 051 | Pooled HTTP/1.1 keep-alive active | RFC 7662 per-token requests preserved |
| 052 | HTTP/2 multiplexed streams supported | Independent per-token responses |
| 053 | HTTP/2 unsupported ở AS/proxy | Fallback transport without batch |
| 054 | HTTP client pool limit reached | Bounded queue/fail closed |
| 055 | AS TCP connect timeout | Dependency unknown, no principal |
| 056 | AS TLS verification failure | No trust-all fallback |
| 057 | AS response/read timeout | Deadline/fail closed |
| 058 | AS HTTP 429 | Bounded retry/backoff/Retry-After |
| 059 | AS HTTP 503 | Transient failure, no false active |
| 060 | AS caller credential HTTP 401 | Integration error, no per-token invalidity |
| 061 | AS caller unauthorized HTTP 403 | Caller policy error, fail closed |
| 062 | AS active:false retried | Regression: no unnecessary retry |
| 063 | Wrong audience retried | Regression: non-retryable |
| 064 | Scope denial retried | Regression: non-retryable |
| 065 | TLS trust failure retried | Regression: no blind retry |
| 066 | App and gateway both retry POST | AS actual attempt count bounded |
| 067 | Total auth deadline exceeded in backoff | Stop retry, fail closed |
| 068 | Circuit breaker OPEN | No fabricated principal |
| 069 | Breaker OPEN AS HTTP QPS near zero | Auth dependency_unknown still measured |
| 070 | Circuit HALF_OPEN and AS recovered | Auth recovered with fresh verification |
| 071 | 100 distinct tokens parallel=1000 | Bulkhead/concurrency rejects overload |
| 072 | 100 distinct tokens parallel=8 | Bounded per-token outcomes |
| 073 | Low-QPS batching window `W` | Observe added queue latency |
| 074 | Batch full under heavy traffic | Observe service/dispatch p99 |
| 075 | Batch one token shard slow | Head-of-line impact measured |
| 076 | Private batch body exceeds byte limit | Reject, no partial auth bypass |
| 077 | Private batch max-items exceeded | Reject/backpressure |
| 078 | Private batch correlation IDs duplicate | Reject ambiguous mapping |
| 079 | Private batch results reordered | Map by validated IDs, not array index |
| 080 | Private batch response echoes raw tokens | Privacy/security regression |
| 081 | Private batch token T1 active, T2 inactive | Independent decisions |
| 082 | Private batch T1 active, T2 shard timeout | T1 per policy; T2 fail closed |
| 083 | Private batch caller credential wrong | No per-item results trusted |
| 084 | Private batch includes foreign issuer | Reject/segment per trust policy |
| 085 | Private batch includes Beta token under Alpha-only caller | No metadata leak |
| 086 | Private batch active metadata merges scopes | Security regression |
| 087 | Private batch missing `aud` where required | Reject/deny by AS–RS contract |
| 088 | Private batch stale active arrives after revoke | Deny marker wins |
| 089 | Private batch HTTP 503 retry whole 50 tokens | Retry amplification test flags |
| 090 | Private batch partial JSON response | No allow without trusted verified item |
| 091 | Private batch response 207 assumed RFC 7662 | Interoperability test rejects assumption |
| 092 | Client request canceled while batch collecting | No orphan queue/futures |
| 093 | Vendor AS changes batch schema | Version/rollback test detects |
| 094 | AS-side DB lookups unchanged despite fewer HTTP calls | Benchmark reports real work |
| 095 | Batch AS QPS down, auth p99 up | Performance regression reported |
| 096 | Cache plus single-flight vs private batch | Compare same security SLO |
| 097 | Raw token appears in Prometheus labels | Privacy/cardinality regression |
| 098 | Raw token appears in OTel spans/proxy logs | Secret leakage regression |
| 099 | Revoke-to-stable-deny bound violated | Security SLO fails |
| 100 | End-to-end synthetic load/failure/recovery | No auth bypass; compare A/B/C fairly |

### 23.1. Một test harness contract mẫu

```yaml
id: 030
name: "Single-flight under concurrent same-token cache misses"
given:
  issuer: "trusted-as"
  resource: "orders"
  token: "opq_SYNTHETIC_T"
  cache: "miss"
  inbound_concurrency: 100
  as_response_delay_ms: 100
when:
  requests: "100 GET /api/orders using same T"
then:
  as_http_calls: "at most 1 if single-flight enabled"
  token_state: "verified from AS once"
  each_request_scope_check: true
  each_request_domain_acl_check: true
  no_secret_in_logs_or_metrics: true
  no_stale_allow_after_revoke: true
```

Schema chỉ là **test specification minh họa**, không phải cấu hình tiêu chuẩn của Spring/JUnit. Khi feature single-flight không bật, expect AS calls có thể lớn hơn một; test cần chỉ rõ feature flag.

### 23.2. Một test private batch extension riêng

```text
Given:
  two synthetic tokens T1/T2, same trusted AS,
  T1 active orders.read, T2 inactive,
  private batch endpoint with unique IDs.
When:
  RS sends two items through explicitly supported extension.
Then:
  one HTTP batch call; two independent token decisions;
  no subject/scope merging;
  T1 still needs route + object authorization;
  T2 denied; AS false does not become dependency error;
  no raw token in response, metrics, logs;
  no principal created for items lacking trusted results.
```

Không dùng test riêng này để suy Spring `OpaqueTokenIntrospector` đã hỗ trợ batch; Spring public interface vẫn nhận một token mỗi call.

### 23.3. Kiểm thử latency đúng đơn vị

```text
Measure:
  inbound authentication p50/p95/p99
  AS HTTP attempt p95/p99
  queue wait p95/p99 (private batch)
  AS tokens examined/s
  AS DB lookups/s
  retry attempts
  stable revocation denial latency

Report:
  baseline A vs cache/single-flight B vs private batch C
  same traffic + resource constraints + security behavior
```

Với AS response cache và private batch, có thể giảm HTTP overhead nhưng tăng TTL/queue latency. Chỉ chấp nhận kết quả khi **cả performance và security invariants** đều đạt.

---

## 24. Checklist production — từ chối batch khi chưa đủ bằng chứng

**Hợp đồng giao thức và tương thích**

1. `POST /introspect` theo RFC 7662 xử lý **một** token field.
2. Không gọi `tokens[]`/duplicate `token` fields là batch OAuth chuẩn.
3. Response RFC 7662 `active` là Boolean cho một token.
4. `active:false` được coi token inactive, không AS outage.
5. AS HTTP 401/403 caller auth được phân biệt với user Bearer token invalid.
6. Không tự phát minh `active:true` khi AS timeout.
7. Không dùng JWT parsing với opaque token chỉ để tránh AS network.
8. Token exchange RFC 8693 không bị nhầm là batch introspection.
9. Bulk business operations không bị nhầm với bulk token validation.
10. Mọi private batch extension có tài liệu/version và AS support rõ ràng.

**Authentication/authorization isolation**

11. RS caller identity phải được AS xác thực và giới hạn permissions.
12. Issuer routing dùng trusted registry, không token prefixes.
13. Audience/resource phải được validate riêng cho mỗi token.
14. `exp`/token kind/revocation phải được validate.
15. Scope được lấy từ verified metadata, không union giữa tokens.
16. `SCOPE_` Spring authority không được cấp tùy ý.
17. Domain tenant/owner/ACL kiểm tra từng business object.
18. Không share principal theo `sub`/`client_id`/token prefix.
19. Không share cache across untrusted issuer/tenant/resource contexts.
20. Không dùng client-provided `X-Tenant-Id` để nâng quyền hoặc chọn AS.
21. DPoP/mTLS sender binding được verify theo current request.
22. Không downgrade sender-constrained tokens thành bearer-only khi AS lỗi.
23. Một token invalid không làm token khác ALLOW.
24. Per-item AS authorization phải chặn metadata cross-tenant.
25. Không echo raw token list trong private batch response.

**Performance, pooling và concurrency**

26. Có baseline p50/p95/p99 **auth gate**, không chỉ AS HTTP p99.
27. Có đo outbound HTTP attempts và tokens examined riêng.
28. Có AS-side token store lookup/DB utilization metrics.
29. Kiểm tra keep-alive/connection pooling trước khi thiết kế batch.
30. Dùng HTTP/2 multiplexing nếu AS/proxy hỗ trợ và có lợi ích thật.
31. Pool max connections được đo dưới load, không tăng tùy tiện.
32. Pool pending/acquire timeout được giới hạn.
33. Có total auth operation deadline qua retries/backoff.
34. Không có unbounded parallel introspections.
35. Có bulkhead/quota theo trusted issuer/caller/tenant tier.
36. Single-flight chỉ dành **cùng token/trusted context**.
37. Single-flight waiters/cancellations được bound.
38. Không cache authorization của route A thành quyền route B.
39. Không introspect một Bearer token lại trong business object loop.
40. Business batch có request size/memory/backpressure bounds.
41. Private batch có max items/bytes/collection window/queue age.
42. Đo low-QPS flush delay và high-QPS slow shard/HoL.
43. AS HTTP QPS giảm không thay thế phép đo auth gate p99.
44. Dùng fair A/B/C benchmark, giữ nguyên workload/security SLO.
45. Có recovery tests sau AS outage/Redis outage.

**Caching và revocation**

46. Positive cache chỉ lưu **trusted verified active metadata**.
47. TTL positive không vượt `exp` khi metadata có expiry.
48. Thiếu `exp` phải có explicit bounded TTL hoặc no cache.
49. Không kéo dài positive TTL trên mọi cache hit.
50. Negative cache chỉ lưu trusted inactive result theo policy.
51. AS timeout/HTTP 503 không negative-cache như inactive.
52. Deny marker thắng cached positive theo policy.
53. Late `active:true` response không được hồi sinh revoked token.
54. Cache writes phải có conditional fencing/version semantics.
55. Có event lag/consumer freshness monitoring.
56. Khi event channel untrusted, phải revalidate/bypass/fail closed theo policy.
57. Có synthetic revoke-to-stable-deny probes across RS/regions.
58. Không tối ưu cache hit ratio bằng cách chấp nhận stale token.
59. Cache key dùng token HMAC và trusted identity context khi phù hợp.
60. Không log raw cache keys/values chứa bearer secrets.

**Retries, errors và private extension**

61. Không retry `active:false`.
62. Không retry insufficient_scope/wrong audience/expired token.
63. Không retry AS caller secret 401/403 với cùng credentials.
64. Không retry TLS trust failure bằng cách bỏ xác minh chứng chỉ.
65. Có bounded retries/backoff/jitter cho transient failures.
66. Có `Retry-After` handling không vượt request deadline.
67. Đếm actual AS calls kể cả proxy/service mesh retries.
68. Circuit OPEN không được tạo default principal.
69. Private batch phân biệt whole-call failure và per-item outcome.
70. Private batch reject duplicate/ambiguous item IDs.
71. Private batch response out-of-order được correlate an toàn.
72. Partial result không tự là success cho unseen items.
73. Một item lỗi không tự động retry toàn batch ngoài budget.
74. Có strict JSON schema/version/size validation.
75. Private batch errors không bị gộp thành token `active:false`.

**Privacy, testing, observability và vận hành**

76. Không log Authorization header/introspection form body.
77. Không log Basic client secret, token fingerprints hoặc full AS response.
78. Metrics/traces chỉ dùng allowlisted bounded labels.
79. Không có raw user/tenant IDs high-cardinality trong Prometheus.
80. Test Spring authentication filter chain, không chỉ mock principal.
81. Test no business side effect trên timeout/invalid token.
82. Test positive/negative token controls với mock AS.
83. Test exact matching scope, audience và tenant/object policy.
84. Test same-token concurrency và distinct-token isolation.
85. Test AS HTTP 429/503/timeout/pool exhaustion.
86. Test revoked token trong lúc cache/AS call in-flight.
87. Test cancellation và resource cleanup.
88. Test vendor extension per-item mapping nếu có.
89. Có rollback plan giữ RFC 7662 path mà không fail open.
90. Không khẳng định batch hiệu quả khi thiếu security/latency evidence.

### 24.1. Câu hỏi phê duyệt kiến trúc

Trước khi approve private batch extension, reviewer cần trả lời:

| Câu hỏi | Dữ liệu tối thiểu |
| --- | --- |
| AS có contract batch được sở hữu/versioned không? | API spec + conformance tests |
| Vì sao keep-alive/cache/single-flight chưa đủ? | A/B baseline và bottleneck analysis |
| AS tokens examined/DB QPS có giảm không? | Load profile AS-side |
| p99 auth gate có tốt lên ở peak và off-peak không? | Distribution/histogram evidence |
| Issuer/audience/tenant/caller permissions có cô lập? | Negative security tests |
| Partial failures và item correlation có đúng? | Fault injection + schema tests |
| Revocation không bị chậm/stale allow? | Synthetic stable-deny SLO |
| HTTP body/logs/traces không leak tokens? | Redaction/exporter tests |
| Có bounded overload/retry/deadlines? | Stress tests + metrics |
| Có rollback an toàn? | Integration/incident runbook |

Nếu câu trả lời cho phần lớn câu hỏi còn là “chưa biết”, quyết định hợp lý là **không batch opaque introspection**.

## 25. Tổng kết: performance không được đánh đổi authentication correctness

**Batch không phù hợp** trong phần lớn đường xác minh **OAuth 2.0 opaque access token** vì **RFC 7662 không định nghĩa wire-level batch nhiều tokens**, trong khi việc tạo một private batch protocol mang theo nhiều vấn đề: chờ gom request làm tăng p99, head-of-line blocking, khó correlate lỗi per token, chia sẻ quyền sai issuer/audience/tenant, khuếch đại blast radius khi log nhiều bearer credentials, retry amplification và stale revocation state.

Để tối ưu trước:

1. **Xác thực một token đúng một lần cho inbound request**; không gọi introspection lại theo mỗi item của business batch.
2. **Tái sử dụng HTTP connection/HTTP2** khi AS và transport hỗ trợ, vẫn giữ per-token RFC 7662 semantics.
3. **Cache verified metadata bằng TTL tuyệt đối có giới hạn**, không vượt expiration và tuân revoke-to-deny policy.
4. **Single-flight chỉ với cùng token và trusted context**, bound waiters/deadlines.
5. **Bounded concurrency, backpressure, retry budget và circuit breaker** cho tokens khác nhau.
6. **Đo p95/p99 của auth gate, AS tokens examined và DB load**, đồng thời xác minh 401/403/503 classification, issuer/audience/scope/tenant correctness và không có revoked token được ALLOW.

Một **business batch** xử lý nhiều objects của cùng người dùng là vấn đề khác: có thể phù hợp, miễn chỉ xác thực **một Bearer token** rồi kiểm tra ACL từng object. Nếu private batch introspection thật sự cần thiết, phải được xem là **giao thức riêng**, có security review, contract tests, bounded deadlines, per-item independent decisions, trusted AS caller authorization, deny-wins revocation và benchmark chứng minh lợi ích.

**Kết luận ngắn gọn:** Đừng đổi **ít HTTP requests** lấy **nhiều trạng thái token khó kiểm chứng hơn**. Hiệu năng tốt là hệ thống nhanh hơn **mà vẫn xác minh từng opaque token đúng ngữ nghĩa, từ chối token đã thu hồi và không fail open**.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** scope, grant và client authorization.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer scheme, invalid token và insufficient scope.
- **RFC 7662 — OAuth 2.0 Token Introspection:** một `token` form parameter, `active` Boolean và optional metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation lifecycle.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience isolation.
- **RFC 8693 — OAuth 2.0 Token Exchange:** token delegation, không phải bulk introspection.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained token security.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof validation và replay security.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth token and flow security best practices.
- **RFC 9110 — HTTP Semantics:** request methods, status codes, connection behavior and retries.
- **RFC 9113 — HTTP/2:** multiplexing independent HTTP streams.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** `OpaqueTokenIntrospector`, principal/authority mapping.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Security Test Reference — MockMvc/WebTestClient/opaqueToken():** mock security tests vs real RFC 7662 HTTP contract.
- **Spring Framework Reference — RestTemplate, WebClient and HTTP Client Configuration:** connections, timeouts, reactive cancellation.
- **Project Reactor Reference — flatMap, concurrency, backpressure, cancellation:** bounded reactive work.
- **Micrometer Reference — Timer, Counter, Gauge and Histograms:** per-request and dependency instrumentation.
- **Prometheus Documentation — Instrumentation and PromQL:** safe cardinality, rate and histogram queries.
- **Redis Documentation — Expiration, eviction, transactions/scripts and replication:** cache and deny marker consistency.
- **OWASP API Security Top 10:** broken object-level authorization, broken authentication, resource consumption.
- **OWASP Logging Cheat Sheet:** do not log bearer tokens or credentials.
- **OWASP Secrets Management Cheat Sheet:** introspection caller secrets, lookup HMAC keys and rotation.
