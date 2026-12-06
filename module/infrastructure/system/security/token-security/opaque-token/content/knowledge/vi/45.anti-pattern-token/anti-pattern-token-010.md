# Dùng opaque token không có lý do

> **Chương:** Anti-pattern token  
> **Bài học:** Dùng opaque token không có lý do  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Bối cảnh:** Thiết kế OAuth 2.0 Resource Server và Authorization Server, lựa chọn access-token representation giữa opaque token, JWT và mô hình kết hợp.  
> **Mục tiêu:** Nhận diện anti-pattern chọn opaque access token chỉ vì “nghe an toàn hơn”, “không ai đọc được token”, “cần revoke ngay” hoặc sao chép một kiến trúc khác mà chưa có yêu cầu cụ thể. Đánh giá đúng trade-offs của introspection, availability, latency, cache, revocation lag, scale, privacy, audience và vận hành; xác định khi nào opaque token thực sự phù hợp, khi nào JWT hoặc mô hình kết hợp có lợi hơn; xây dựng quyết định dựa trên threat model, SLO, chi phí và bằng chứng kiểm thử.

## 1. Anti-pattern: chọn opaque token trước khi hiểu vấn đề

Opaque access token là một lựa chọn hợp lệ trong OAuth 2.0. Anti-pattern xuất hiện khi một đội kỹ thuật quyết định dùng opaque token **mà không xác định yêu cầu nào cần giải quyết**, không so sánh với JWT và không tính chi phí của việc Resource Server phải hỏi Authorization Server qua introspection.

Những lý do thường nghe:
- “JWT lộ claims, vậy tất cả token phải opaque.”
- “Opaque không decode được nên chắc chắn an toàn hơn.”
- “Chúng ta cần revoke ngay, cứ bật introspection là xong.”
- “Microservices nên dùng opaque vì Authorization Server đã có sẵn.”
- “Token nhỏ hơn thì dùng opaque, khỏi benchmark.”
- “Công ty khác dùng opaque nên hệ thống này cũng nên dùng.”

Những lý do trên chưa đủ để quyết định. Chúng bỏ qua threat model, cách token được lưu/truyền, audience và scope, yêu cầu revoke, latency budget, khả năng AS, cache semantics, số lượng Resource Servers và chi phí vận hành.

**Nguyên tắc:** Chọn token representation sau khi xác định trust model và yêu cầu hệ thống. Opaque token không tự động an toàn hơn JWT; JWT cũng không tự động phù hợp hơn opaque.

### 1.1. Hậu quả thường thấy

- Thêm một remote dependency vào mỗi request cần validation.
- API p95/p99 phụ thuộc latency và availability của AS.
- AS bị quá tải bởi introspection traffic hoặc token spray.
- Cache làm giảm latency nhưng tạo revocation lag mà đội thiết kế không dự tính.
- AS outage làm requests không có verified state bị từ chối.
- Nhiều Resource Servers phải quản lý caller credentials, TLS, timeouts, retries và monitoring.
- Đội vận hành phải xử lý cả API fleet và introspection service.
- Cuối cùng vẫn thiếu audience/scope/domain authorization, nên chi phí tăng mà security invariant không được cải thiện.

### 1.2. Một quyết định đúng phải trả lời được gì?

1. Rủi ro cụ thể nào cần giảm?
2. Vì sao JWT local validation không đáp ứng yêu cầu đó?
3. AS có thể phục vụ introspection ở latency/QPS/availability nào?
4. Revoke phải có hiệu lực trong bao lâu?
5. Cache có làm sai mục tiêu revoke không?
6. API có cần hoạt động khi AS unavailable không?
7. Có bao nhiêu Resource Servers và chúng nằm ở những network zones nào?
8. Token metadata nào cần giữ kín, và có cách giảm disclosure khác không?
9. Chi phí triển khai/vận hành có tương xứng với lợi ích không?
10. Có test/metric nào chứng minh lựa chọn này thực sự giải quyết vấn đề?

## 2. Opaque token và JWT: hiểu đúng hai cách biểu diễn

### 2.1. Opaque access token

Opaque token là credential mà Resource Server coi giá trị token là không thể tự diễn giải thành claims theo một format được tin cậy. RS thường gửi token tới trusted Authorization Server qua endpoint introspection để nhận metadata và trạng thái active.

Ví dụ request:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders-api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

RS introspects:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.internal.example.vn
Authorization: Basic <RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Ví dụ response theo profile:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Metadata ngoài active phụ thuộc AS/profile. RFC 7662 không bắt buộc mọi trường trên phải xuất hiện trong mọi response; nếu RS yêu cầu aud/exp/tenant/token class, phải ghi rõ trong AS–RS contract.

### 2.2. JWT access token

JWT có claims được biểu diễn trong cấu trúc JSON và thường được ký bằng JWS. RS có thể xác minh signature và claims cục bộ nếu tin đúng issuer/key/profile. JWT không mặc định được mã hóa; Base64URL encoding không che giấu claims.

Ví dụ payload minh họa:

~~~json
{
  "iss": "https://issuer.example.vn",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 4102444800
}
~~~

Không được tin payload chỉ vì decode thành công. RS phải kiểm signature, algorithm allowlist, issuer, audience, expiration, token class và các điều kiện profile khác.

### 2.3. Hai format không tạo ra hai cấp độ bảo mật cố định

JWT có thể được triển khai an toàn với signature validation, key rotation, audience restriction và short lifetime. Opaque token có thể được triển khai kém nếu introspection caller credentials lộ, endpoint không bảo vệ, cache quá lâu hoặc RS bỏ domain authorization.

| Câu hỏi | Opaque token + introspection | JWT local validation |
|---|---|---|
| RS đọc claims từ token? | Không dựa vào token string; đọc verified introspection metadata | Có thể đọc claims sau signature verification |
| Cần gọi AS cho mỗi cache miss? | Thường có | Không nếu local validation đầy đủ |
| AS revoke state | Có thể phản ánh qua active=false | Không tự cập nhật trong token đã ký |
| Dependency khi request | AS/network hoặc verified cache | JWKS/key distribution; local CPU |
| Latency | Có thêm remote call khi cache miss | Thường thấp hơn khi local key cache hit |
| Offline operation | Khó nếu cần fresh introspection | Có thể khi trusted key/config còn hợp lệ |
| Token disclosure | Không chứa claims đọc trực tiếp trong token | Claims có thể được đọc nếu JWT không mã hóa |
| Revocation ngay lập tức | Chỉ trong giới hạn propagation/cache | Cần denylist, short lifetime hoặc cơ chế khác |
| Operational burden | AS capacity, caller auth, cache, network resilience | Key lifecycle, validators, issuer/audience policy |
| Best fit | Central state/control là yêu cầu quan trọng | Distributed verification/low latency/offline là yêu cầu quan trọng |

### 2.4. Opaque không phải “JWT được mã hóa”

Opaque token thường là reference/handle tới server-side state. Nó không mặc nhiên là encrypted JWT, không có một cấu trúc payload bí mật chuẩn để RS decode và cũng không tự bảo đảm tính bí mật của dữ liệu ở mọi nơi. Nếu cần bảo mật dữ liệu truyền qua mạng, dùng TLS. Nếu cần giữ claims kín trong một token self-contained, cân nhắc JOSE encryption profile (JWE) với threat model và key management phù hợp; đó là một quyết định khác.

## 3. Vì sao opaque token có thể là lựa chọn đúng?

Opaque token có giá trị khi đặc tính server-side state và centralized validation giải quyết một yêu cầu có thể đo lường.

### 3.1. Cần trạng thái token tập trung

AS cần quyết định token còn active hay đã revoke theo state hiện tại. Ví dụ:
- User bị disable hoặc session bị terminate.
- Consent/grant bị thu hồi.
- Client bị khóa.
- Risk engine yêu cầu dừng một token.
- Quyền truy cập thay đổi và policy yêu cầu kiểm tra lại.

Opaque introspection có thể giúp RS nhận trạng thái AS hiện tại hơn so với JWT local verification, nhưng kết quả vẫn phụ thuộc cache, propagation và AS availability.

### 3.2. Muốn giảm claims disclosure cho holder

Opaque string không tự mang payload claims mà Client có thể decode. Điều này hữu ích khi không muốn đưa PII, role, tenant membership hoặc internal metadata vào access token. Tuy nhiên, introspection response vẫn chứa metadata cho RS; cần hạn chế caller permissions và không log response.

### 3.3. AS quản lý policy động

Nếu quyền truy cập thay đổi thường xuyên và RS phải phản ánh trạng thái mới trong một freshness budget rõ ràng, introspection là một cơ chế phù hợp. Cần thiết kế TTL/invalidations theo mức rủi ro, không mặc định mọi request đều tức thời.

### 3.4. Muốn giữ token nhỏ và ít phụ thuộc claims schema

Opaque reference token có thể giảm kích thước credential và giảm coupling giữa Client/RS với claims layout. Nhưng token size phải đo trên wire; JWT tối giản cũng có thể nhỏ. Opaque token không xóa nhu cầu version hóa AS–RS response contract.

### 3.5. AS là authority trung tâm có đủ năng lực vận hành

Opaque phù hợp khi tổ chức có AS HA, introspection capacity, TLS/caller authentication, network path đáng tin, cache policy, observability, incident response và owner rõ. Nếu các năng lực đó chưa có, thêm opaque path có thể làm availability kém đi.

## 4. Vì sao opaque token có thể là lựa chọn sai?

### 4.1. API cần latency rất thấp và AS call nằm trên critical path

Nếu mọi cache miss phải gọi AS ở một network zone xa, p95/p99 của API phụ thuộc trực tiếp AS latency. Khi SLO API thấp hơn tổng latency network/introspection, kiến trúc không đáp ứng yêu cầu.

### 4.2. RS phải hoạt động khi không có kết nối tới AS

Edge service, mobile-connected gateway, industrial network hoặc disaster recovery zone có thể hoạt động trong thời gian mất kết nối AS. Nếu không có verified state mới và không chấp nhận bounded cache, opaque introspection có thể làm request không thể xác minh.

### 4.3. AS không đủ HA hoặc capacity

Một AS nhỏ đang phục vụ token issuance có thể chưa đủ sức xử lý thêm hàng nghìn introspection requests/second từ mọi RS. Tăng số replicas RS có thể làm số cache miss tăng, không làm AS tự động scale theo.

### 4.4. Revocation không thực sự cần nhanh

Nếu access token có lifetime rất ngắn, quyền ít thay đổi và risk assessment chấp nhận token sống đến exp, JWT local validation có thể đơn giản hơn. Thêm introspection chỉ để revoke nhanh hơn vài giây trong khi cache TTL vẫn dài có thể không đem lại lợi ích.

### 4.5. Tổ chức chưa sẵn sàng vận hành hai trust boundaries

Mỗi RS cần biết cách xác thực khi gọi AS, bảo vệ secret/key, kiểm TLS, timeout, retry, rate limit và phân biệt token invalid với AS unavailable. Nếu thiếu các controls này, opaque path tạo thêm failure modes.

### 4.6. Chỉ có một API đơn giản nhưng thêm distributed dependency

Một service nội bộ ít thay đổi quyền, yêu cầu availability cao và đã có issuer/JWKS đáng tin có thể không cần remote introspection. Chọn opaque chỉ vì “đồng bộ với platform” cần được cân nhắc bằng cost/benefit cụ thể.

## 5. Anti-pattern 1 — “Opaque tự động an toàn hơn JWT”

### 5.1. Suy nghĩ sai

“Client không decode được opaque token, vậy attacker không thể khai thác token. JWT lộ claims nên không an toàn.”

### 5.2. Vì sao sai?

Token format không thay thế các kiểm soát nền tảng:
- Bearer token bị đánh cắp vẫn có thể replay cho đến khi hết hạn/revoke có hiệu lực.
- Opaque token vẫn có thể bị brute force nếu entropy thấp hoặc token generator sai.
- Introspection endpoint có thể bị abuse nếu caller auth/rate limit yếu.
- RS có thể chấp nhận token active nhưng sai audience hoặc thiếu scope.
- Opaque cache có thể giữ quyền đã revoke quá lâu.
- JWT đã ký đúng vẫn có thể an toàn nếu claims tối thiểu, audience đúng và key management tốt.

### 5.3. Ví dụ triển khai sai

~~~text
Opaque token:
  random-looking value
  AS introspection caller shared secret in config file
  endpoint reachable from public Internet
  no caller rate limit
  RS accepts active=true without audience/scope checks
~~~

Token string trông khó đoán không sửa được những lỗi ở trust boundary và authorization.

### 5.4. Cách làm đúng

- Threat model token theft, replay, disclosure và AS abuse.
- Dùng high-entropy token generation và secure transport/storage.
- Bảo vệ introspection bằng TLS, RS caller authentication và least privilege.
- Enforce active + audience + expiration + token class + scope.
- Domain authorization vẫn kiểm tenant/ownership.
- Bounded cache và revoke-lag budget.
- Rate limit và observe AS introspection endpoint.

### 5.5. Bài test chứng minh

Token opaque active=true nhưng aud=payments-api được trình tới orders-api phải bị reject. Token active đúng aud nhưng thiếu orders:cancel phải bị 403. Token bị revoke phải bị deny trong revoke-lag budget đã công bố. Nếu các tests này fail, format opaque không cứu được hệ thống.

## 6. Anti-pattern 2 — Dùng opaque token chỉ để “che giấu” claims

### 6.1. Suy nghĩ sai

“JWT có user ID, role và tenant trong payload. Ta chuyển sang opaque để dữ liệu biến mất.”

### 6.2. Vấn đề thật

Phải phân biệt:
- Claims nằm trong access token và Client có thể decode.
- Metadata AS trả cho Resource Server qua introspection.
- Data trong API response/logs/traces.
- Data lưu tại AS database/cache.
- Identity/authorization data được ứng dụng lấy từ domain service.

Opaque token chỉ giảm claims nằm trực tiếp trong credential. Nó không xóa PII khỏi AS, introspection response, logs hoặc downstream APIs.

### 6.3. Giải pháp ít tốn kém hơn có thể đủ

- Loại claims không cần thiết khỏi JWT.
- Không nhúng email, address, tenant list hoặc sensitive role details.
- Chỉ đưa sub, aud, exp, scope tối thiểu.
- Dùng reference IDs không tiết lộ PII.
- Giữ authorization details trong API/AS backend.
- Không log token/claims.
- Nếu token cần confidentiality, đánh giá JWE hoặc opaque reference theo threat model.

### 6.4. Không dùng Base64 như encryption

JWT JWS payload thường Base64URL-encoded; bất kỳ ai có token có thể decode payload. Nếu không muốn claims đọc được, đừng coi Base64 hoặc “minify JSON” là biện pháp bảo mật.

### 6.5. Khi opaque thực sự hữu ích

Chọn opaque nếu ngoài việc giảm claims disclosure, còn có nhu cầu rõ như centralized active state, token revocation freshness hoặc server-side authorization metadata. Ghi nhận data classification và chính xác ai có quyền introspect.

## 7. Anti-pattern 3 — Chọn opaque vì muốn revoke “ngay lập tức”

### 7.1. Suy nghĩ sai

“JWT không revoke được. Opaque introspection có active=false nên revoke tức thời.”

### 7.2. Thực tế

RS có thể cache response active=true. Nếu token bị revoke sau khi cache, RS vẫn có thể chấp nhận token đến khi entry hết hard TTL. Network partition, event propagation và nhiều replicas có thể làm delay dài hơn dự kiến.

~~~text
t0  AS trả active=true; RS cache 10 giây.
t2  Admin revoke token.
t3  RS cache hit; request vẫn có thể được chấp nhận.
t10 Cache hết hạn.
t11 RS introspects; AS trả active=false.
~~~

Trong ví dụ, revoke không có hiệu lực tức thời. Revocation lag là khoảng thời gian từ revoke đến khi RS thực sự deny.

### 7.3. Cách làm đúng

- Đặt revoke-lag budget theo risk của action.
- Hard cache TTL không sliding và không vượt exp.
- Dùng no-cache hoặc fresh validation cho thao tác đặc biệt nhạy cảm nếu cần.
- Có invalidation event/targeted purge nếu kiến trúc hỗ trợ và bảo đảm consistency.
- Đo revoke propagation qua synthetic probes.
- Ghi rõ semantics với product/security owners.

### 7.4. So sánh JWT alternatives

JWT có thể hỗ trợ short access-token lifetime, denylist/jti lookup, revocation events hoặc introspection overlay cho các operations nhạy cảm. Mỗi giải pháp có chi phí và latency riêng. Không nên tuyên bố JWT không thể revoke; đúng hơn là **JWT local signature verification không tự biết server-side revoke state mới**.

## 8. Anti-pattern 4 — Bật introspection nhưng không có AS availability plan

### 8.1. Suy nghĩ sai

“AS đã có sẵn để cấp token, vậy introspection cũng luôn sẵn sàng.”

### 8.2. Token issuance và introspection là workload khác nhau

Token issuance có thể chỉ xảy ra lúc login/refresh. Introspection có thể xảy ra trên đường đi của rất nhiều API requests. Một hệ thống có thể chịu được vài chục token requests/second nhưng không chịu được vài nghìn introspection requests/second.

### 8.3. Outage behavior

Khi AS timeout:
- RS không có authoritative active state mới.
- Token chưa được cache/entry đã hết freshness không được chấp nhận.
- Không được biến timeout thành active=false.
- Không được fail-open hoặc tạo default principal.
- Có thể trả dependency error như 503 theo API contract.

### 8.4. Năng lực cần có trước production

- AS HA và capacity plan.
- Introspection endpoint authentication/authorization.
- TLS trust và DNS/failover.
- Connect/response/total timeouts.
- Connection pools, concurrency limits, bulkhead.
- Bounded retry, circuit breaker và load shedding.
- Cache policy theo revocation budget.
- Alert phân biệt AS unavailable với token invalid.
- DR/failover test.

### 8.5. Đừng biến health probe thành outage amplifier

Liveness không nên restart toàn bộ RS khi AS outage. Readiness cần cân nhắc kỹ để tránh cả fleet unready. External health probes phải rate-limit và không dùng live user tokens.

## 9. Anti-pattern 5 — Gọi introspection cho mọi service mà không đo fan-out

### 9.1. Suy nghĩ sai

“Opaque token rất gọn. Mỗi microservice cứ introspect để tự bảo vệ.”

### 9.2. Fan-out cost

Một request của Client có thể đi qua Gateway, Orders, Pricing, Inventory và Payments. Nếu mỗi service introspect cùng một token, một business request tạo nhiều AS calls. Cache local có thể giúp nhưng cold start, unique token và multi-region làm load tăng.

~~~mermaid
flowchart TD
    C["Client request"] --> G["Gateway"]
    G --> O["Orders service"]
    O --> P["Pricing service"]
    O --> I["Inventory service"]
    O --> Y["Payment service"]
    G --> A["Authorization Server"]
    O --> A
    P --> A
    I --> A
    Y --> A
~~~

Nếu mỗi component introspect độc lập, số calls gần tổng số cache misses của toàn path, không chỉ một request ở edge.

### 9.3. Capacity estimate

\[
Q_{\text{AS}} \approx \sum_{i=1}^{n} R_i \times m_i
\]

Trong đó \(R_i\) là request rate cần authentication ở service \(i\), \(m_i\) là cache miss ratio và \(n\) là số Resource Servers. Retry, stampede, cold cache và unique-token spray có thể làm QPS cao hơn.

### 9.4. Cách làm đúng

- Xác định trust boundary: service nào phải tự xác minh end-user token?
- Không introspect lặp lại trong cùng một request nếu kiến trúc đã có verified identity propagation đáng tin.
- Nếu dùng Gateway-issued internal identity, phải có authenticated hop, signed assertion/token, audience riêng, expiry ngắn và anti-spoofing.
- Cache theo token/trust context, không theo subject/client ID.
- Capacity test cả per-service và aggregate AS QPS.
- Không tin forwarded X-User/X-Scope từ caller tự do.

### 9.5. Không chọn centralized validation để bỏ qua zero-trust

Gateway có thể giảm fan-out, nhưng backend phải được bảo vệ khỏi direct access hoặc phải xác minh internal credential. Network location đơn thuần không chứng minh identity.

## 10. Anti-pattern 6 — Chọn opaque nhưng không có audience/resource policy

### 10.1. Suy nghĩ sai

“AS trả active=true nên token này hợp lệ ở mọi API.”

### 10.2. Vì sao sai?

active=true trả lời trạng thái token trong ngữ cảnh AS/introspection. Nó không tự chứng minh token dành cho Resource Server đang nhận request. Token dành payments-api không nên được chấp nhận tại orders-api chỉ vì cả hai API hiểu scope read.

### 10.3. Ví dụ

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 4102444800
}
~~~

Nếu Resource Server orders-api chỉ kiểm active và scope, nó có thể chấp nhận token sai resource.

### 10.4. Cách làm đúng

- AS–RS contract xác định audience bắt buộc.
- RS exact-match expected resource ID.
- Không lấy audience từ request header/query.
- Cache partition theo AS/resource/policy context.
- Test missing/wrong/multiple audiences theo profile.
- Scope authorization chạy sau audience validation.

### 10.5. Audience không thay scope

Token có aud=orders-api nhưng chỉ có orders:read không được cancel order. Audience xác định resource; scope xác định grant; tenant/ownership xác định phạm vi dữ liệu.

## 11. Anti-pattern 7 — Dùng opaque nhưng vẫn không quản lý scope và domain authorization

### 11.1. Suy nghĩ sai

“Introspection tập trung rồi, AS biết user nên RS chỉ cần active=true.”

### 11.2. Thiếu nhiều lớp authorization

Một request an toàn cần các quyết định tách biệt:
1. Token active và thuộc đúng profile.
2. Audience/resource đúng API.
3. Token còn hạn và sender binding đúng nếu áp dụng.
4. Scope đủ cho operation.
5. Subject/client được phép dùng chức năng.
6. Tenant membership và object ownership đúng.
7. Domain state cho phép action.

### 11.3. Ví dụ

Token active=true, aud=orders-api, scope=orders:read nhưng request cố truy cập order thuộc tenant khác. RS vẫn phải deny. Opaque token không tự ngăn Broken Object Level Authorization.

### 11.4. Scope exact match

Sai:

~~~java
authority.startsWith("SCOPE_orders:")
~~~

Đúng:

~~~java
"SCOPE_orders:cancel".equals(authority)
~~~

Không để orders:read, orders:cancel-preview hoặc wildcard ngoài profile tự khớp.

### 11.5. Cách làm đúng

Tách authentication khỏi route-scope policy và domain authorization. Dùng least privilege, deny by default, tenant-filtered repository queries và no-side-effect tests.

## 12. Anti-pattern 8 — Không phân biệt invalid token với introspection unavailable

### 12.1. Suy nghĩ sai

“AS call lỗi thì token invalid, cứ trả 401.”

### 12.2. Ba outcome khác nhau

| Outcome | Ý nghĩa | Behavior |
|---|---|---|
| HTTP 200, active=false | AS xác nhận token inactive | 401 invalid_token |
| HTTP 200, active=true nhưng thiếu scope | Token valid, authorization thiếu grant | 403 insufficient_scope |
| Timeout/TLS/429/5xx/caller error | RS không xác minh được state mới | Fail closed; dependency mapping |

### 12.3. Hậu quả nếu gộp lỗi

Client có thể refresh/re-login khi AS đang outage, tạo thêm token endpoint load. Dashboard sẽ báo user token invalid thay vì AS caller secret/network đang hỏng. On-call có thể rotate user sessions không cần thiết.

### 12.4. Cách làm đúng

Typed exceptions, distinct metrics, alert riêng cho AS caller 401/403, token active=false và network unavailable. Error mapping 503 là quyết định API contract; phải test qua đúng Spring Security filter chain.

## 13. Anti-pattern 9 — Cache opaque token theo subject hoặc Client ID

### 13.1. Suy nghĩ sai

“Cùng user thì introspection metadata giống nhau; cache theo sub cho tiết kiệm.”

### 13.2. Vì sao sai?

Cùng subject có thể có nhiều tokens:
- Token T1 có orders:read.
- Token T2 có orders:read và orders:cancel.
- Token T3 đã bị revoke.
- Token T4 thuộc audience khác.
- Token T5 được cấp cho tenant khác.

Cache theo subject/client ID có thể làm T2/T3/T4 mượn authorities từ T1.

### 13.3. Cache key phải gắn credential và trust context

~~~text
key = HMAC-SHA256(
  protectedCacheKey,
  trustedAS + RSCaller + resourceAudience
  + profileVersion + policyVersion + rawToken
)
~~~

HMAC fingerprint cũng là dữ liệu nhạy cảm/correlation; không log hoặc đưa vào metric labels. Cache entry phải bounded, hard TTL và không sống quá token expiration/revocation budget.

### 13.4. Cache hit không bỏ policy checks

Mỗi request vẫn phải kiểm exp/freshness, required scope, tenant/ownership và sender proof. Cache chỉ giữ verified evidence từ AS, không phải một authorization decision vĩnh viễn.

## 14. Anti-pattern 10 — Sliding TTL làm revoke mất tác dụng

### 14.1. Suy nghĩ sai

“Token được dùng thường xuyên thì giữ cache entry sống lâu để giảm AS traffic.”

### 14.2. Lỗi

Nếu expire-after-access reset hard freshness mỗi lần cache hit, một token hot có thể giữ active=true lâu sau revoke. Đây là stale authorization kéo dài không giới hạn.

### 14.3. Cách tính TTL

~~~text
positiveTTL = min(
  configuredHardMaxTTL,
  tokenExpiration - now - safetyMargin,
  approvedRevocationLagBudget
)
~~~

Nếu kết quả không dương hoặc exp bắt buộc nhưng thiếu/sai kiểu, không tạo positive cache entry.

### 14.4. Cách làm đúng

- Hard TTL từ thời điểm AS xác minh.
- Cache hit không kéo dài security freshness deadline.
- Check exp trên mọi hit.
- Targeted invalidation nếu revoke event có guarantee.
- No-cache/fresh validation cho high-risk operations nếu cần.
- Synthetic revoke probe đo thực tế.

## 15. Anti-pattern 11 — Opaque token nhưng không có token entropy/storage design

### 15.1. Suy nghĩ sai

“Token chỉ là chuỗi random-looking, cứ dùng UUID hoặc timestamp là đủ.”

### 15.2. Rủi ro

Opaque token thường là bearer credential. Nếu giá trị đoán được, có cấu trúc chứa user ID/timestamp hoặc entropy thấp, attacker có thể đoán và thử token. Opaque format không che được token enumeration nếu generator yếu.

### 15.3. Cách làm đúng

- Sinh token bằng CSPRNG với entropy đủ theo threat model.
- Tránh sequential IDs, timestamps, usernames hoặc predictable encodings.
- Token không chứa PII/secret metadata.
- AS lưu token reference/digest theo storage design; bảo vệ lookup index và database.
- Constant-time comparisons khi phù hợp với cách triển khai.
- Rate-limit introspection và token endpoint.
- Rotate/revoke khi nghi token database/secret compromise.

### 15.4. Không nhầm token hashing với password hashing

Token high entropy có thể dùng keyed digest/hash lookup tùy thiết kế; password hashing slow KDF giải quyết bài toán mật khẩu entropy thấp. Chọn storage scheme dựa token entropy, lookup performance và breach model; không sao chép password storage recipe một cách máy móc.

## 16. Anti-pattern 12 — Dùng opaque cho API cần offline/edge operation

### 16.1. Suy nghĩ sai

“Dùng một format cho tất cả services; edge cũng introspect giống backend.”

### 16.2. Bối cảnh không phù hợp

- Edge gateways hoạt động trong network partition.
- Industrial devices kết nối không ổn định.
- Mobile/desktop offline workflows.
- Disaster recovery region chưa có AS connection.
- Workloads có latency budget thấp hơn round-trip introspection.

### 16.3. Cách lựa chọn

Nếu offline verification là requirement, JWT local verification với trusted key distribution/short lifetime có thể phù hợp hơn. Có thể kết hợp:
- JWT cho low-latency/offline read paths.
- Opaque token cho high-risk operations cần centralized state.
- Short-lived internal credential sau token exchange.
- Local policy/denylist synchronization với consistency budget được document.

Không chấp nhận token stale vô hạn để bù network partition. Nếu freshness không đạt, quyết định fail closed hoặc degraded operation phải dựa risk tier.

## 17. Anti-pattern 13 — Chuyển mọi token thành opaque nhưng không có audience-specific profile

### 17.1. Suy nghĩ sai

“AS chỉ cần một opaque token dùng chung cho tất cả APIs.”

### 17.2. Rủi ro

Token có thể bị replay cross-resource; một broad scope set làm tăng blast radius nếu token bị lộ. Multi-tenant systems còn có nguy cơ một Client/resource dùng nhầm metadata từ context khác.

### 17.3. Cách làm đúng

- Issue resource-specific tokens/audiences theo OAuth resource indicator design nếu áp dụng.
- Grant scopes tối thiểu cho resource.
- RS exact-match audience.
- Cache key partition theo resource audience.
- Tenant/object authorization ở domain.
- Không dùng một “all APIs” token trừ khi threat model, audience semantics và resource server boundaries thực sự cho phép.

## 18. Anti-pattern 14 — Chọn opaque nhưng không xác định ai được introspect

### 18.1. Suy nghĩ sai

“Endpoint introspection nằm trong private network nên không cần authentication mạnh.”

### 18.2. Vì sao sai?

Introspection response có thể tiết lộ token active state, subject, Client, scopes, audience và custom metadata. Endpoint không xác thực caller có thể trở thành token probing/oracle. Private network không tự xác thực workload identity.

### 18.3. Cách làm đúng

- Authenticate RS caller bằng method được AS hỗ trợ.
- TLS hostname/certificate validation.
- Least-privilege introspection permissions.
- Separate caller identity theo resource/zone khi cần.
- Rate limits, quotas và anomaly monitoring.
- Không cho Client chọn token introspection URL.
- Không log Authorization header/form body.
- AS trả metadata tối thiểu mà RS cần.

### 18.4. Caller mTLS khác sender-constrained token

mTLS RS→AS xác thực Resource Server khi gọi introspection. Nó không tự ràng buộc access token của user với certificate ở Client→RS. Nếu dùng DPoP/mTLS-bound token, RS phải kiểm proof/certificate theo profile trên request thực.

## 19. Anti-pattern 15 — Chọn opaque nhưng không có error budget/timeout

### 19.1. Suy nghĩ sai

“HTTP client mặc định timeout là đủ; AS lỗi thì framework tự xử lý.”

### 19.2. Rủi ro

Một introspection call treo có thể giữ Servlet threads hoặc reactive pending work, làm tăng queue và memory. Retry không giới hạn gây amplification khi AS đã overload.

### 19.3. Cách làm đúng

- Connect/response/total deadline.
- Bounded connection pool và pending queue.
- Bounded retries với jitter, chỉ cho transient failures.
- Circuit breaker và bulkhead.
- No retry cho active=false, wrong audience hoặc missing scope.
- Reactive client non-blocking với WebFlux.
- Distinguish invalid token và validation unavailable.
- Load test AS QPS, pool wait và p95/p99.

### 19.4. Đừng đặt timeout vượt API deadline

Tổng budget introspection phải nằm trong request deadline sau khi trừ gateway, domain/database và response overhead. Test cancellation khi caller đã disconnect; không tiếp tục hàng loạt remote calls không còn cần thiết.

## 20. Anti-pattern 16 — Chọn opaque nhưng không có operational owner

Một kiến trúc phụ thuộc AS introspection cần owner cho:
- AS uptime/capacity/SLO.
- Caller credential/certificate lifecycle.
- TLS roots, DNS, failover và network policies.
- Introspection contract/version.
- Cache TTL/invalidation/revocation lag.
- Error taxonomy và incident response.
- Metrics, alerts, dashboard và synthetic probes.
- API/Client compatibility.
- DR and regional recovery.

Nếu không ai sở hữu các trách nhiệm này, opaque token tạo dependency quan trọng nhưng không có người chịu trách nhiệm khi nó hỏng.

## 21. So sánh chi phí toàn vòng đời, không chỉ token format

### 21.1. Cost model

| Cost category | Opaque + introspection | JWT local validation |
|---|---|---|
| Initial implementation | AS endpoint + RS adapter | JWT decoder/validators |
| Request-time network | AS call on cache miss | Usually no AS call |
| Availability | Depends on AS/cache/network | Depends on trusted keys/config; local validation can continue |
| Revocation | AS state with cache/propagation limits | Short lifetime/denylist/events/introspection overlay |
| Key management | RS caller credentials, TLS, AS keys | JWT signing keys/JWKS rotation |
| Scaling | AS introspection capacity and caches | RS CPU/key distribution |
| Observability | AS latency/errors/cache/revoke lag | Signature/claim/key refresh failures |
| Privacy | Less token-contained claims | Must minimize visible claims or use JWE |
| Client coupling | Client treats token opaque | Client should also treat access token as opaque |
| Failure modes | Timeout, 429, AS outage, stale cache | Unknown kid, invalid signature, key distribution |
| Operational complexity | Distributed dependency lifecycle | Signing key and validator lifecycle |

### 21.2. Đừng chỉ so implementation effort

Một thư viện opaque token có thể chỉ cần vài dòng config, nhưng production cost gồm AS availability, caller auth, cache, network, capacity, telemetry và incident handling. Một JWT decoder cũng có thể chỉ vài dòng nhưng vẫn cần issuer/audience/algorithm/key rotation hardening.

### 21.3. Total cost of ownership

Đánh giá trong vòng đời hệ thống:
- Engineering/build and maintenance.
- AS infrastructure and network egress.
- Cache compute/storage/operations.
- On-call burden and incident frequency.
- Latency/availability SLO impact.
- Migration/client support.
- Security review and audit.
- Cost of token leak/revoke incidents.

Không cần tạo mô hình tài chính phức tạp nếu chênh lệch nhỏ; nhưng phải nhận diện chi phí vận hành chính.

## 22. Decision framework: chọn theo requirement

### 22.1. Câu hỏi quyết định

| Requirement | Nếu câu trả lời là Có | Hướng đánh giá |
|---|---|---|
| Cần central active/revoked state với freshness ngắn? | AS phải phản ánh state mới | Opaque/introspection có lợi |
| AS luôn reachable với capacity/SLO đủ? | Remote dependency khả thi | Opaque có thể phù hợp |
| Cần offline/edge verification? | AS không luôn reachable | JWT/local verification có lợi |
| API latency cực thấp? | Remote call không nằm trong budget | JWT hoặc cache/hybrid |
| Claims trong token có PII cần giảm disclosure? | Data minimization là yêu cầu | Opaque hoặc minimal/JWE JWT |
| Quyền thay đổi thường xuyên? | Cần fresh authorization state | Opaque hoặc online policy check |
| Token revoke có thể chờ exp? | Short TTL đủ | JWT đơn giản hơn có thể phù hợp |
| Nhiều RS ở nhiều network zones? | Fan-out và trust operations lớn | So sánh cost; cân nhắc hybrid |
| AS chưa có HA/monitoring? | Introspection chưa production-ready | Không chọn opaque trước khi chuẩn bị |
| Sender-constrained token required? | DPoP/mTLS proof bắt buộc | Cả hai format cần profile/proof support |

### 22.2. Decision tree

~~~mermaid
flowchart TD
    A["Bắt đầu: yêu cầu gì cần giải quyết?"] --> B{"Cần central active/revocation state<br/>với freshness budget rõ?"}
    B -->|Không| C{"Cần offline/low-latency local validation?"}
    C -->|Có| J["Đánh giá JWT local validation"]
    C -->|Không| H["So sánh minimal JWT / opaque theo cost"]
    B -->|Có| D{"AS introspection đạt SLO,<br/>capacity, HA và security controls?"}
    D -->|Không| E["Nâng cấp AS hoặc chọn phương án khác"]
    D -->|Có| F{"Cache/revoke lag đáp ứng<br/>risk budget?"}
    F -->|Không| G["No-cache/fresh validation hoặc thiết kế khác"]
    F -->|Có| O["Opaque introspection là ứng viên phù hợp"]
    J --> Z["Threat model + benchmark + test"]
    H --> Z
    E --> Z
    G --> Z
    O --> Z
~~~

### 22.3. Không quyết định bằng score máy móc

Một scorecard có thể giúp so sánh, nhưng một security requirement bắt buộc (ví dụ không thể chấp nhận stale authorization quá 1 giây) không được bù bằng nhiều điểm performance. Trước tiên loại kiến trúc không đáp ứng hard constraints, sau đó mới tối ưu cost.

### 22.4. Ghi lại quyết định

Architecture Decision Record (ADR) nên nêu:
- Context và risk cần giải quyết.
- Alternatives: JWT local, opaque introspection, hybrid.
- Hard constraints/SLO.
- Token profile, audience, scopes, revocation budget.
- AS capacity/availability assumptions.
- Cache and failure policy.
- Security trade-offs and residual risks.
- Rollout/rollback and review date.

## 23. Những phương án thay thế opaque token

### 23.1. JWT tối giản

Dùng JWT với claims tối thiểu, audience restriction, short lifetime, strict algorithm allowlist và key rotation. Hợp lý khi local verification/low latency quan trọng và revoke lag được chấp nhận.

### 23.2. JWT + denylist

JWT signature vẫn được verify locally; token identifier (jti) có thể lookup denylist cho các trường hợp cần revoke. Phải tính lookup dependency, consistency và storage. Khi mọi request đều cần lookup, lợi ích offline có thể giảm.

### 23.3. JWT + revocation events

AS phát event khi revoke; RS/cache subscribers cập nhật denylist hoặc state cục bộ. Cần ordering, delivery guarantees, replay, multi-region consistency và behavior khi event bus outage.

### 23.4. Short-lived JWT + refresh token rotation

Access token ngắn hạn giới hạn thời gian quyền còn tồn tại; refresh token rotation kiểm soát phiên. Phù hợp nếu revoke access token tức thời không phải hard requirement. Refresh token phải bảo vệ chặt và chỉ dùng tại AS token endpoint.

### 23.5. Hybrid theo risk tier

- Opaque cho high-risk APIs cần active-state freshness.
- JWT cho low-latency/read-only/offline services.
- Internal short-lived credential sau token exchange cho service-to-service.
- Domain authorization lookup cho object/tenant policy động.

Hybrid tăng complexity: phải quản lý profiles, audience, issuer namespaces, validators và telemetry riêng. Chỉ dùng nếu benefits rõ và có owner.

### 23.6. Online authorization service

Một PDP/authorization service có thể quyết định policy theo subject/resource/action/context. Đây là kiến trúc authorization online; không đồng nghĩa mọi access token phải opaque. Authentication token format và authorization decision service là hai lựa chọn khác nhau.

## 24. Ví dụ lựa chọn theo bối cảnh

### 24.1. SaaS API với quyền thay đổi nhanh

Bối cảnh: User có thể bị disable/revoke session, tenant membership thay đổi và API phải phản ánh quyền mới trong vài giây. AS HA, introspection capacity và network path đã có.

**Opaque có thể phù hợp** nếu:
- AS trả active/aud/exp/scope profile ổn định.
- Positive cache TTL nằm trong revoke-lag budget.
- Caller auth/TLS/monitoring được triển khai.
- High-risk operations có fresh validation hoặc additional domain checks.

Nếu cache 60 giây nhưng yêu cầu revoke 2 giây, kiến trúc chưa đáp ứng dù token opaque.

### 24.2. Edge gateway ở nhà máy có network partition

Bối cảnh: Gateway có thể mất kết nối AS vài phút, nhưng một số read operations vẫn cần hoạt động.

Opaque introspection mỗi request có thể không phù hợp. JWT với trusted keys và short lifetime có thể cho local verification; risk policy quyết định khi key/config hết hạn hoặc offline window vượt ngưỡng. High-risk mutations có thể fail closed khi không có fresh authorization.

### 24.3. Internal API với latency budget nhỏ

Bối cảnh: Nhiều services gọi nhau với p99 dưới vài chục milliseconds, AS ở network zone khác. Nếu mỗi hop introspect, request path có thể vượt budget.

Đánh giá JWT local verification, trusted token exchange hoặc một gateway/broker có authenticated internal identity. Không dùng forwarded headers tự do làm identity proof.

### 24.4. Consumer app cần giảm claims disclosure

Bối cảnh: Không muốn Client decode access-token claims. Có thể dùng opaque token, nhưng Client nên treat **mọi access token** như opaque theo OAuth best practice; JWT format không yêu cầu Client phải decode. Nếu mục tiêu chỉ là giảm coupling, minimal JWT cũng có thể đáp ứng.

### 24.5. Nhiều Resource Servers độc lập

Bối cảnh: Mỗi RS có network, SLO và scale riêng. Opaque tập trung active state nhưng AS phải chịu aggregate QPS. Cân nhắc per-resource caller identity, local bounded cache, region affinity và load tests; nếu AS không đủ capacity, không bật introspection toàn fleet.

## 25. Ví dụ cấu hình opaque token — và các điều kiện còn thiếu

Spring Boot có thể cấu hình Resource Server dùng opaque token với introspection endpoint:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: "https://auth.internal.example.vn/oauth2/introspect"
          client-id: "orders-resource-server"
          client-secret: "REFERENCE_FROM_SECRET_MANAGER"
~~~

Đây là cấu hình khởi đầu, không phải bằng chứng đã sẵn sàng production. Cần:
- Secret được inject từ secret manager; không commit.
- HTTPS và hostname verification.
- AS caller authentication/authorization đúng profile.
- Explicit timeout/connection pool theo Spring version/HTTP client.
- Strict audience/exp/token class/issuer checks nếu contract yêu cầu.
- Scope và domain authorization.
- Error taxonomy: active=false khác timeout/caller 401.
- Bounded positive cache và revocation budget.
- Safe telemetry, load tests, alerts và runbooks.

### 25.1. Khi không nên copy config này

Nếu API phải hoạt động khi AS unavailable, p99 budget không cho remote call, AS chưa có HA hoặc không thể chấp nhận cache/revoke trade-off, việc thêm ba properties không làm architecture phù hợp.

### 25.2. Không có một property thay thế threat model

Framework có thể cung cấp introspector mặc định; nó không biết business route nào cần scope AND, tenant row nào thuộc user, hoặc revoke-lag nào được risk owner chấp nhận. Các policy đó cần explicit application design.

## 26. Đo trước khi quyết định

### 26.1. Baseline hiện tại

Đo:
- API request rate và p50/p95/p99.
- JWT verify CPU/time và JWKS refresh rate.
- Token lifetime/refresh cadence.
- Revocation events và actual revoke lag.
- Claims disclosure/data classification.
- RS count, regions, network latency.
- AS capacity/availability và current token issuance QPS.

### 26.2. Prototype opaque

Đo:
- Introspection p50/p95/p99 theo region.
- AS QPS dưới warm/cold cache.
- Positive cache hit ratio và hard TTL.
- Revocation propagation thực tế.
- AS 429/5xx/timeout behavior.
- RS connection pool/threads/memory.
- Failure impact lên API p99 và availability.
- Secret rotation, TLS failure và DR recovery.

### 26.3. Ước lượng AS QPS

\[
Q_{\text{AS}} \approx R_{\text{API}} \times (1-H)
\]

Trong đó \(H\) là cache hit ratio. Ví dụ 2.000 authenticated API requests/second, cache hit 90% thì khoảng 200 introspection requests/second, chưa tính retries, stampede và token spray.

### 26.4. So sánh cùng một traffic profile

Benchmark JWT và opaque trên cùng:
- Region/network topology.
- Request rate/burst.
- Token lifetime và scope distribution.
- Cache warm/cold.
- AS latency/failure injection.
- API handler/domain work.
- Security checks tương đương.

Không so JWT với audience validation bật và opaque với audience validation tắt.

### 26.5. Đặt go/no-go thresholds

Ngưỡng p99, AS QPS, revoke lag, error budget, cache TTL và recovery time phải đến từ SLO/threat model. Không dùng con số minh họa trong bài như mặc định.

## 27. Checklist: opaque token có lý do chính đáng chưa?

### 27.1. Problem and threat model

- [ ] Có risk cụ thể mà opaque/introspection giải quyết.
- [ ] Đã đánh giá JWT minimal claims/short TTL/key management.
- [ ] Đã phân biệt token disclosure với TLS/logging/data privacy.
- [ ] Đã xác định attacker, token theft, replay và AS abuse.
- [ ] Đã xác định resource/audience boundaries.

### 27.2. Revocation and freshness

- [ ] Revocation-lag budget được risk owner phê duyệt.
- [ ] Cache hard TTL không vượt exp/revoke budget.
- [ ] No sliding TTL kéo dài stale authorization.
- [ ] Có invalidation/probe strategy.
- [ ] High-risk actions có policy freshness phù hợp.
- [ ] AS outage sau TTL fail closed.

### 27.3. AS operational readiness

- [ ] AS HA/capacity phù hợp aggregate introspection QPS.
- [ ] Caller authentication và least privilege.
- [ ] TLS/DNS/egress/failover.
- [ ] Timeouts, pool, retries, circuit/bulkhead.
- [ ] Rate limits và token spray protection.
- [ ] SLO, alerts, on-call owner và DR plan.

### 27.4. RS security and authorization

- [ ] active=true không được coi là đủ.
- [ ] Audience/exp/token class/issuer strict theo profile.
- [ ] Exact scope authorization.
- [ ] Tenant/object ownership checks.
- [ ] Sender proof mỗi request nếu DPoP/mTLS.
- [ ] Unknown/malformed token reject.
- [ ] No fail-open/default principal.

### 27.5. Privacy and lifecycle

- [ ] Token entropy/storage design được review.
- [ ] No raw token/introspection body in logs/traces.
- [ ] AS response chỉ tiết lộ metadata cần thiết.
- [ ] Secret/certificate rotation.
- [ ] Access/refresh token lifecycle rõ.
- [ ] Migration/rollback and exit criteria.

### 27.6. Evidence

- [ ] Benchmark JWT vs opaque cùng profile.
- [ ] Load test warm/cold cache và unique-token spray.
- [ ] Revoke propagation probe.
- [ ] AS outage/timeout/429/5xx chaos tests.
- [ ] Wrong audience/scope/tenant negative tests.
- [ ] Telemetry no-leak tests.
- [ ] Architecture Decision Record lưu alternatives và residual risk.

## 28. Ma trận kiểm thử: phát hiện “opaque không có lý do”

| Tình huống | Kết quả mong đợi |
|---|---|
| Chọn opaque chỉ vì JWT payload Base64 | Review yêu cầu confidentiality; cân nhắc minimal claims/JWE |
| Không có requirement central revocation | ADR phải giải thích benefit khác hoặc chọn JWT đơn giản hơn |
| AS không đủ HA | No-go cho introspection critical path |
| AS p99 vượt API budget | No-go hoặc redesign/cache/region placement |
| Revoke SLA ngắn nhưng cache TTL dài | Policy fail; rút TTL/no-cache hoặc đổi kiến trúc |
| API cần offline verification | Đánh giá JWT/local/hybrid |
| active=true nhưng wrong aud | Reject |
| active=true nhưng thiếu scope | 403 |
| AS timeout | Fail closed; dependency error, không active=false |
| AS caller 401/403 | Integration alert, không user insufficient_scope |
| Cache key theo sub | Test phát hiện cross-token authority bleed |
| Sliding TTL | Test chứng minh hard freshness không đổi khi hit |
| Token entropy thấp/predictable | Reject token generator design |
| Introspection public/no caller auth | Security gate fail |
| Unique token spray | Bounded AS QPS/CPU/memory |
| N microservices introspect cùng token | Đo aggregate fan-out và cache miss |
| Gateway forward header không authenticated | Reject trust design |
| Logs có token/body | Security test fail |
| Client decode opaque token | Client compatibility fail |
| Refresh token gửi tới RS | Reject |
| AS outage sau cache expiry | No stale principal |
| Domain tenant mismatch | 403/404, no side effects |
| Opaque không cải thiện measured requirement | ADR phải chọn alternative hoặc nêu benefit thật |
| Hybrid không có owner | No-go; tránh complexity vô chủ |

## 29. Case study 1 — Chuyển opaque để revoke ngay nhưng cache 5 phút

Một API thanh toán yêu cầu dừng quyền trong vài giây khi user bị khóa. Team chuyển JWT sang opaque, nhưng cấu hình positive cache 5 phút để giảm introspection traffic.

AS revoke token ngay, nhưng RS tiếp tục nhận cache hit trong gần 5 phút. Requirement revoke vài giây không đạt.

**Khắc phục:** Đặt hard TTL phù hợp revoke-lag budget, invalidation event nếu có guarantee, fresh validation cho payment operation và capacity-plan AS. Nếu AS không chịu nổi TTL ngắn, phải scale/đổi kiến trúc hoặc xem lại SLA; không kéo dài cache rồi tuyên bố revoke tức thời.

**Bài học:** Opaque không tự mang theo revocation guarantee; cache policy quyết định stale window.

## 30. Case study 2 — Mọi microservice introspect, AS trở thành bottleneck

Một business request đi qua Gateway, Orders, Inventory và Billing. Mỗi service introspect token riêng; mỗi service có local cache lạnh sau deploy.

AS QPS tăng theo tổng request rate của các services. Rolling deployment làm cache miss tăng đồng thời, retries tạo thêm load. AS latency tăng khiến API p99 vượt SLO.

**Khắc phục:** Đo fan-out và aggregate QPS, bounded cache per service/resource, AS scale/region affinity, controlled rollout, bulkhead/circuit. Nếu dùng internal identity propagation, bảo vệ bằng authenticated workload hop và audience-specific signed credential; không tin headers tự do.

**Bài học:** Cost của introspection phụ thuộc toàn topology, không chỉ một RS.

## 31. Case study 3 — Dùng opaque để che PII nhưng vẫn log introspection response

JWT được thay bằng opaque để không lộ email/tenant claims cho Client. HTTP debug interceptor của RS ghi toàn bộ introspection response vào APM.

PII vẫn xuất hiện trong telemetry; token cũng có thể lộ trong outbound POST body. Thay format không giải quyết logging policy.

**Khắc phục:** Tắt header/body capture từ source, chỉ log safe enums/status/duration, hạn chế AS metadata, audit access và purge theo data lineage nếu đã lộ. Test synthetic canaries qua logs/traces/exporters.

**Bài học:** Privacy là property của toàn data flow, không chỉ token serialization.

## 32. Case study 4 — Chọn opaque cho edge gateway offline

Gateway ở nhà máy mất AS connectivity vài phút mỗi tuần. Các read operations vẫn cần hoạt động khi mất mạng, nhưng mọi request opaque cần introspection fresh.

Trong partition, token cache hết hạn; gateway fail closed và dừng toàn bộ read traffic. Product team bất ngờ vì yêu cầu offline chưa được đưa vào token design.

**Khắc phục:** Tách operation theo risk: JWT/local verification cho offline read nếu acceptable; high-risk writes yêu cầu fresh central state và fail closed khi partition. Xác định max offline window và token lifetime. Không chấp nhận stale grants vô hạn.

**Bài học:** Availability/offline requirements phải xuất hiện trước khi chọn token format.

## 33. Case study 5 — Opaque active=true nhưng không có audience validation

AS trả active=true cho token payments-api. Orders RS chỉ kiểm active và scope orders:read.

Token được chấp nhận cross-resource. Token format opaque không ngăn confused-deputy behavior.

**Khắc phục:** AS–RS profile yêu cầu aud; RS exact-match orders-api; cache partition theo resource; tests wrong audience. Sau đó vẫn kiểm scope và tenant/ownership.

**Bài học:** Token active không đồng nghĩa token dành cho mọi Resource Server.

## 34. Anti-patterns bổ sung và cách nhận diện

| Anti-pattern | Dấu hiệu | Câu hỏi phản biện |
|---|---|---|
| Opaque vì “secure hơn” | Không có threat model | Risk nào giảm, bằng test nào? |
| Opaque để che claims | Vẫn log introspection body | Data có được loại khỏi toàn pipeline không? |
| Opaque để revoke ngay | Cache TTL không có budget | Worst-case revoke lag là bao lâu? |
| AS chưa HA | Không có failover/on-call | AS outage thì API làm gì? |
| Introspect mỗi microservice | Không có fan-out model | Aggregate QPS/cold-cache load là bao nhiêu? |
| Không kiểm audience | Chỉ kiểm active | Token dành resource nào? |
| Không kiểm scope/domain | active=true là allow | Ai được thao tác object/tenant này? |
| Cache theo subject | Same subject reuses authorities | T1/T2 khác scopes có bị bleed không? |
| Sliding cache TTL | expire-after-access | Hot token bị revoke có còn pass bao lâu? |
| Token dễ đoán | UUID/timestamp/sequential ID | Entropy và enumeration resistance? |
| Introspection endpoint public | No caller auth | Ai có thể probe token state? |
| Không có timeout | HTTP client defaults | Request giữ thread/connection bao lâu? |
| Fail-open khi AS down | Fallback principal | Ai phê duyệt bypass? |
| Log raw token | Debug HTTP wire | Có thể debug bằng safe metadata không? |
| Không owner | Không ai chịu AS SLO | Ai trực khi dependency outage? |
| Chọn format theo trend | Không ADR/benchmark | Hard requirements và alternatives là gì? |

### 34.1. Dấu hiệu architecture review nên dừng

- Không ai giải thích được lý do chọn opaque ngoài “security”.
- Không có AS introspection SLO/capacity.
- Revoke SLA và cache TTL mâu thuẫn.
- AS unavailable dẫn tới fail-open.
- RS không kiểm audience.
- Client/RS tự decode opaque string.
- Introspection caller secret hardcode.
- Không có no-token-leak telemetry tests.
- Không có owner hoặc rollback plan.

## 35. Checklist ra quyết định cuối cùng

### 35.1. Lý do chọn

- [ ] Có requirement cụ thể cho centralized active state/revocation freshness hoặc claims minimization.
- [ ] Requirement không thể đạt đơn giản hơn bằng minimal JWT, short lifetime, denylist hoặc event.
- [ ] Threat model và residual risks được document.
- [ ] Opaque có measurable benefit.

### 35.2. Chi phí và khả năng vận hành

- [ ] AS có HA/capacity/SLO.
- [ ] Introspection latency nằm trong request budget.
- [ ] Network/TLS/caller authentication được bảo vệ.
- [ ] Cache/revoke lag được risk owner duyệt.
- [ ] Multi-service fan-out được tính.
- [ ] Owner/on-call/DR rõ.

### 35.3. Security

- [ ] High-entropy token.
- [ ] active + audience + exp + token class.
- [ ] Exact scope and domain authorization.
- [ ] Tenant/ownership.
- [ ] Caller auth/least privilege.
- [ ] No fail-open.
- [ ] Safe telemetry.
- [ ] Sender proof nếu cần.

### 35.4. Evidence

- [ ] Benchmark JWT/opaque cùng policy.
- [ ] AS load/cold cache/unique-token spray.
- [ ] Revoke lag test.
- [ ] AS outage/timeout/TLS/429/5xx tests.
- [ ] Wrong audience/scope/tenant tests.
- [ ] Cache hard TTL and key isolation tests.
- [ ] Rollback and incident runbooks.
- [ ] ADR có alternatives và review date.

## 36. Câu hỏi tự kiểm tra

1. Anti-pattern “dùng opaque token không có lý do” là gì?
2. Vì sao opaque token không tự động an toàn hơn JWT?
3. Opaque token có phải JWT được mã hóa không?
4. Base64URL encoding có che claims không?
5. RFC 7662 active=true có chứng minh audience đúng không?
6. Vì sao Client nên treat cả JWT access token như opaque?
7. Khi nào centralized revocation là lý do hợp lý để chọn opaque?
8. Vì sao cache làm giảm revocation freshness?
9. Hard TTL khác sliding TTL thế nào?
10. JWT local verification có thể biết token bị revoke ngay không?
11. Những phương án nào hỗ trợ revoke JWT?
12. Vì sao AS token issuance QPS không đại diện introspection capacity?
13. Cách tính aggregate introspection QPS cho nhiều RS?
14. Token spray ảnh hưởng AS ra sao?
15. Vì sao offline edge operation có thể không phù hợp opaque?
16. Opaque token có cần high entropy không?
17. UUID/timestamp token có thể tạo rủi ro gì?
18. Vì sao introspection endpoint phải authenticate RS caller?
19. mTLS RS→AS khác mTLS-bound access token thế nào?
20. active=false khác AS timeout ra sao?
21. Vì sao không trả 401 invalid_token khi AS unavailable?
22. Scope khác audience thế nào?
23. Vì sao token active đúng aud vẫn cần domain authorization?
24. Cache key theo sub có thể gây privilege bleed ra sao?
25. Vì sao không introspect mọi microservice một cách máy móc?
26. Khi nào JWT tối giản là đủ?
27. Khi nào hybrid token architecture hợp lý?
28. Vì sao JWE là một quyết định khác opaque token?
29. Những metric nào cần benchmark trước khi chọn?
30. Một ADR token-format decision cần ghi những gì?
31. Khi nào no-cache validation là cần thiết?
32. AS outage sau cache expiry phải xử lý ra sao?
33. Vì sao health probes không nên tạo introspection load vô hạn?
34. Vì sao logging response introspection có thể phá privacy goal?
35. Những điều kiện nào khiến architecture review nên dừng?

## 37. Bài tập thực hành

### 37.1. Bài tập 1 — phản biện một quyết định opaque

Một team đề xuất opaque token vì JWT có thể decode. AS hiện tại xử lý 80 token issuance requests/second, không có introspection SLO và chưa có rate limits. Viết review nêu các câu hỏi, risk và release blockers. Đưa ra alternative tối giản.

### 37.2. Bài tập 2 — tính introspection capacity

Một platform có 3 RS:
- Orders: 1.000 auth requests/s, cache hit 90%.
- Inventory: 600 auth requests/s, cache hit 80%.
- Billing: 200 auth requests/s, no cache cho high-risk actions.

Ước lượng AS QPS theo công thức trong bài, sau đó cộng kịch bản retry 1 lần cho 10% transient failures. Nêu giới hạn của ước lượng và cách load test unique-token burst.

### 37.3. Bài tập 3 — kiểm tra revocation budget

AS revoke token ở t=0. Positive cache TTL 30s, requirement revoke trong 5s. Chứng minh cấu hình không đạt. Đề xuất hard TTL/invalidation/no-cache cho high-risk route và capacity plan tương ứng.

### 37.4. Bài tập 4 — lựa chọn cho edge offline

Một gateway cần read-only operation offline tối đa 10 phút, còn payment write phải dừng khi không thể xác minh quyền mới. Thiết kế hybrid policy, token lifetimes, issuer/audience và degraded behavior. Ghi rõ risk acceptance và test.

### 37.5. Bài tập 5 — tìm token confusion

Một RS kiểm active=true nhưng bỏ aud. Dựng fixture token active=true, aud=payments-api, scope=orders:read. Viết test chứng minh orders-api reject. Thêm test tenant mismatch và insufficient scope.

### 37.6. Bài tập 6 — review telemetry

Một APM trace đang ghi Authorization header và toàn bộ introspection response. Viết remediation plan: stop capture, access restriction, credential assessment, purge data lineage, synthetic canary tests và regression gate.

### 37.7. Bài tập 7 — ADR lựa chọn token

So sánh opaque, minimal JWT, JWT + denylist/event và hybrid cho một hệ thống có 5 Resource Servers, p99 dưới 100ms, revoke requirement 3 giây và AS multi-region. Nêu hard constraints, residual risks, cost và điều kiện no-go.

## 38. Kết luận và tài liệu tham khảo

**Opaque access token là một công cụ kiến trúc, không phải huy hiệu bảo mật.** Chọn opaque có lý do khi centralized active state, revoke freshness hoặc giảm claims disclosure đem lại lợi ích đã đo và AS đủ năng lực phục vụ introspection an toàn. Nếu hệ thống cần offline verification, latency thấp, AS chưa HA hoặc revoke có thể giải quyết bằng short-lived JWT, opaque có thể làm tăng dependency và operational burden mà không cải thiện risk tương ứng.

Quyết định tốt cần threat model, comparison với alternatives, audience/scope/domain controls, AS capacity/SLO, cache hard TTL, revocation lag, timeout/fail-closed semantics, secret management, telemetry hygiene, benchmark và ADR. **Không chọn token format chỉ vì nó trông khó đọc; hãy chọn vì nó giải quyết đúng yêu cầu và chứng minh được bằng tests/metrics.**

### Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access tokens, scopes and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential handling and error semantics.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and token semantics.
- [RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515): signed JWT/JWS structure.
- [RFC 7516 — JSON Web Encryption](https://www.rfc-editor.org/rfc/rfc7516): encrypted JOSE messages.
- [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key distribution.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection response.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource targeting/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): caller mTLS and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
- [Spring Security — Servlet Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT local validation.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive introspection.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default and least privilege.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoid sensitive credential logging.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization and API risks.

**Lưu ý phạm vi:** Các ví dụ Spring Boot, code, TTL, QPS và scenarios trong bài nhằm giải thích trade-offs, không phải mặc định production. Quyết định cuối cùng phải dựa trên threat model, AS–RS contract, SLO, revocation budget và benchmark của hệ thống thật. Bài được viết trong **STEP 4**; Content QA/refactor chuyên môn thuộc STEP 6 chưa được thực hiện.
