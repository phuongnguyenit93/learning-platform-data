# Checklist validation cho opaque access token

Một opaque access token chỉ được chấp nhận khi Resource Server (RS) có đủ bằng chứng tin cậy rằng token đang active, được phát hành bởi Authorization Server (AS) mà hệ thống tin cậy, dành cho đúng resource, còn trong thời hạn và mang các quyền phù hợp với request. Sau authentication, ứng dụng vẫn phải kiểm tra tenant, object ownership và business policy.

Checklist validation cần bao phủ toàn bộ đường đi từ lúc nhận Bearer token tới khi quyết định cho phép một hành động. Chỉ gọi introspection thành công hoặc nhận active=true chưa đủ để kết luận request được phép. Ngược lại, scope đúng cũng không thể bù cho audience sai, token hết hạn hoặc AS không xác minh được trạng thái.

Bài **“Checklist validation”** thuộc chương **Tổng kết opaque token** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Nội dung tổng hợp các lớp kiểm tra, contract RFC 7662, cách triển khai với Spring Security, cache/revocation, lỗi phụ thuộc, kiểm thử và điều kiện release. Đây là tài liệu đối chiếu khi thiết kế, review hoặc vận hành một Resource Server dùng opaque access token.

## 1. Mô hình quyết định validation

### 1.1. Một request phải qua nhiều lớp

~~~text
HTTP request
  |
  v
1. Bearer transport
  |
  v
2. Trusted AS / introspection caller
  |
  v
3. Token active and expiry
  |
  v
4. Issuer and resource audience
  |
  v
5. Sender constraint (if configured)
  |
  v
6. Scope / coarse-grained authorization
  |
  v
7. Tenant / object / business authorization
  |
  v
8. Allow or deny + safe audit event
~~~

Mỗi lớp có một mục tiêu riêng. Không bỏ qua lớp chỉ vì một lớp khác đã pass.

### 1.2. Authentication và authorization

| Lớp | Câu hỏi | Ví dụ kết quả |
| --- | --- | --- |
| Bearer parsing | Request có gửi credential đúng cách không? | Header hợp lệ |
| Introspection | AS có công nhận token active không? | active=true |
| Expiry | Token còn trong thời hạn không? | now trước exp |
| Issuer | Token đến từ AS tin cậy không? | issuer alias được phép |
| Audience | Token dành cho RS hiện tại không? | Orders API |
| Sender binding | Request chứng minh đúng key/certificate không? | DPoP/mTLS proof hợp lệ |
| Scope | Token có coarse-grained grant không? | orders.read |
| Tenant/object | Principal có quyền với dữ liệu cụ thể không? | order thuộc tenant được phép |

Authentication xác lập credential/principal. Authorization quyết định principal đó có được thực hiện hành động cụ thể hay không.

### 1.3. Nguyên tắc quyết định

- Mặc định deny khi không có bằng chứng hợp lệ.
- Chỉ dùng metadata từ AS endpoint đã được cấu hình và xác thực.
- Không giải mã opaque token để suy ra claims.
- Không suy audience từ client_id, issuer hoặc scope.
- Không biến lỗi mạng thành token inactive hoặc token active.
- Không dùng một kết quả validation của resource này cho resource khác.
- Không ghi raw bearer token vào log, metric, trace hoặc error response.

### 1.4. Decision outcome nên có phân loại

Một decision model nội bộ có thể gồm:

~~~text
ALLOW
DENY_INVALID_TOKEN
DENY_WRONG_AUDIENCE
DENY_INSUFFICIENT_SCOPE
DENY_TENANT_OR_OBJECT_POLICY
DEPENDENCY_UNAVAILABLE
PROTOCOL_OR_CONFIGURATION_ERROR
~~~

Không nhất thiết expose tất cả reason ra client. Giữ reason code nội bộ để vận hành và điều tra.

## 2. Checklist trước khi triển khai

### 2.1. Phạm vi và ownership

- [ ] Xác định service là Resource Server nào.
- [ ] Ghi resource identifier/audience chính thức.
- [ ] Xác định AS/issuer được tin cậy.
- [ ] Xác định owner của AS–RS contract.
- [ ] Liệt kê endpoints và HTTP methods cần bảo vệ.
- [ ] Liệt kê scope cần cho từng route/action.
- [ ] Xác định tenant, ownership và object-level rules.
- [ ] Xác định loại client: browser, mobile, backend, workload hoặc batch.
- [ ] Xác định token có sender-constrained hay Bearer thuần.
- [ ] Xác định security owner và người phê duyệt policy.

### 2.2. Threat model

- [ ] Đánh giá token leakage từ browser, device, logs, tracing và memory.
- [ ] Đánh giá replay risk.
- [ ] Đánh giá confused deputy/cross-resource substitution.
- [ ] Đánh giá privilege escalation do scope mapping.
- [ ] Đánh giá tenant isolation.
- [ ] Đánh giá AS outage, timeout và regional partition.
- [ ] Đánh giá stale positive cache sau revocation.
- [ ] Đặt mục tiêu revocation propagation có thể đo.
- [ ] Đặt maximum token lifetime theo risk profile.
- [ ] Đặt yêu cầu audit và incident response.

## 3. Checklist Bearer token transport

### 3.1. Chỉ nhận credential qua transport đã định nghĩa

Với Bearer access token, client thường gửi:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.internal
Authorization: Bearer synthetic_opaque_token
Accept: application/json
~~~

RS phải dùng TLS. Không truyền access token qua URL query string vì URL thường xuất hiện trong access logs, browser history, proxy logs, analytics và referrer data.

### 3.2. Kiểm tra header

- [ ] Chỉ chấp nhận Authorization scheme theo contract.
- [ ] Xử lý case-insensitive scheme theo HTTP authentication rules.
- [ ] Reject header thiếu credential.
- [ ] Reject credential rỗng hoặc malformed.
- [ ] Không tự trim/chuyển đổi token theo cách làm thay đổi bytes.
- [ ] Reject ambiguous/multiple credentials theo policy.
- [ ] Không chấp nhận token qua query parameter mặc định.
- [ ] Không nhận token từ cookie trừ khi kiến trúc xác định rõ và đã đánh giá CSRF.
- [ ] Giới hạn header size để tránh resource exhaustion.
- [ ] Không phản chiếu token vào response.

### 3.3. Token là dữ liệu nhạy cảm

Không ghi token vào:

- Application logs.
- Reverse-proxy/access logs.
- Distributed traces.
- Metrics labels.
- Exception messages.
- APM request attributes.
- Crash dumps/artifacts không được bảo vệ.
- Support tickets hoặc chat.

Nếu cần correlate một token qua các event, dùng keyed HMAC/fingerprint có kiểm soát, không dùng raw token hoặc hash không khóa như một nhãn công khai.

### 3.4. Header forwarding

Nếu có gateway/proxy:

- [ ] Chỉ forward Authorization tới downstream đã được phép.
- [ ] Xóa header do client giả mạo trong internal identity channels.
- [ ] Xác thực gateway/workload identity riêng.
- [ ] Không tin X-Forwarded-* từ nguồn không nằm trong trusted proxy list.
- [ ] Không để một gateway token trở thành token hợp lệ cho mọi downstream.
- [ ] Xác định direct-access path và bảo vệ RS khi gateway bị bypass.

## 4. Checklist introspection contract theo RFC 7662

### 4.1. Request

RFC 7662 định nghĩa protected introspection endpoint. Request thường là POST form-encoded:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.internal
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=synthetic_opaque_token&token_type_hint=access_token
~~~

token_type_hint chỉ là gợi ý cho AS; không được xem là bằng chứng token thực sự thuộc loại đó.

### 4.2. Response

Response minh họa:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "token_type": "Bearer",
  "scope": "orders.read orders.write",
  "aud": "https://api.example.internal/orders",
  "iss": "https://auth.example.internal",
  "iat": 1893455400,
  "nbf": 1893455400,
  "exp": 1893456000
}
~~~

Nhiều field trong response RFC 7662 là optional. Không tự giả định mọi AS luôn trả sub, client_id, scope, aud, iss hoặc exp. Contract của deployment phải chỉ rõ metadata nào cần thiết để RS đưa ra quyết định.

### 4.3. Contract phải ghi rõ

- [ ] Introspection URI cố định theo environment.
- [ ] Endpoint chỉ được truy cập qua TLS.
- [ ] RS caller authentication method đã thống nhất.
- [ ] Caller có quyền introspect đúng loại token.
- [ ] active bắt buộc là JSON Boolean.
- [ ] Scope representation và delimiter đã thống nhất.
- [ ] Audience representation: string, array hoặc profile cụ thể.
- [ ] Behavior khi aud thiếu đã được định nghĩa.
- [ ] Issuer semantics/allowlist đã được định nghĩa nếu dùng.
- [ ] token_type và loại token được phép đã được định nghĩa nếu dùng.
- [ ] iat/nbf/exp và timestamp unit đã được định nghĩa nếu dùng.
- [ ] Sender-binding metadata đã được định nghĩa nếu áp dụng.
- [ ] Token inactive/revoked/expired semantics được kiểm thử.
- [ ] Timeout, 429, 5xx, malformed response có behavior rõ.
- [ ] Rate limit, SLA, latency budget và support owner được xác định.

### 4.4. active phải là Boolean true

- [ ] active=true dạng Boolean mới được coi là active.
- [ ] active=false bị từ chối.
- [ ] Thiếu active bị coi là protocol/contract failure.
- [ ] active dạng string "true" bị từ chối.
- [ ] active dạng number/null/object bị từ chối.
- [ ] HTTP 200 không được nhầm với token active.
- [ ] Không tạo principal nếu delegate introspector báo invalid token.

active=true chỉ nói AS xem token active theo contract của AS. Nó không tự chứng minh token dành cho resource hiện tại hoặc đủ scope cho request.

### 4.5. Introspection caller khác end-user

- [ ] Mỗi RS có client registration/identity riêng hoặc trust model được phê duyệt.
- [ ] RS credential chỉ có quyền cần thiết.
- [ ] Không dùng access token của user làm RS client secret.
- [ ] Không gửi RS secret tới browser/mobile.
- [ ] Secret được inject từ secret manager/workload identity.
- [ ] Secret rotation được kiểm thử.
- [ ] Không log Authorization header của introspection request.
- [ ] Caller 401/403 được phân biệt với token inactive.

## 5. Checklist expiry và token state

### 5.1. AS là source of truth

Opaque token thường không cho RS biết expiry bằng cách đọc chuỗi token. AS quản lý token state và trả quyết định qua introspection.

- [ ] Không decode opaque token như JWT.
- [ ] AS trả active=false cho token hết hạn theo contract.
- [ ] AS trả active=false cho token bị revoke theo contract.
- [ ] Nếu nbf được trả, RS/AS contract xác định cách xử lý token chưa tới thời điểm hiệu lực.
- [ ] Nếu token_type được trả, RS xác minh đúng loại access token theo contract.
- [ ] Nếu exp được trả, timestamp format/unit được xác nhận.
- [ ] RS kiểm tra exp khi contract yêu cầu.
- [ ] Clock synchronization được giám sát.
- [ ] Clock skew margin nhỏ và được phê duyệt.
- [ ] Cache TTL không vượt remaining exp trừ skew.
- [ ] Missing exp không tạo positive cache vô hạn.
- [ ] Cache hit không gia hạn absolute expiry.

### 5.2. Boundary conditions

Kiểm tra token:

- [ ] Vừa được cấp.
- [ ] Còn nhiều thời gian.
- [ ] Còn ít thời gian.
- [ ] Đúng thời điểm exp.
- [ ] Đã qua exp.
- [ ] AS clock nhanh hơn RS.
- [ ] RS clock chậm hơn AS.
- [ ] Cache node lệch clock.
- [ ] Introspection response đến sau expiry.
- [ ] In-flight request vượt qua thời điểm expiry.

### 5.3. Access token không phải refresh token

- [ ] Chỉ access token được gửi tới RS.
- [ ] Refresh token chỉ gửi tới AS token endpoint.
- [ ] Refresh token không được chấp nhận như Bearer token ở API.
- [ ] Session idle/absolute lifetime được phân biệt với access-token exp.
- [ ] Client renewal không tự kéo dài token cũ.
- [ ] Refresh rotation/reuse detection được xử lý theo AS policy.

## 6. Checklist issuer và audience

### 6.1. Issuer trust

Issuer nhận diện AS phát hành token. Một AS có thể phát hành token cho nhiều resource servers. Vì vậy issuer đúng không thay thế audience.

- [ ] Introspection endpoint thuộc AS đã cấu hình.
- [ ] TLS peer và hostname được xác minh.
- [ ] Nếu response có iss, kiểm tra theo contract.
- [ ] Không chấp nhận issuer ngoài trust allowlist.
- [ ] Không lấy issuer từ request header để chọn endpoint.
- [ ] Không tự động follow arbitrary introspection URL từ token metadata.

### 6.2. Audience/resource binding

Audience xác định intended resource recipient. Orders API phải xác minh token dành cho Orders API.

- [ ] Expected audience đến từ trusted deployment config.
- [ ] Nếu aud có trong response, so sánh exact theo contract.
- [ ] Hỗ trợ đúng schema string/array.
- [ ] Missing aud bị từ chối nếu policy yêu cầu.
- [ ] Malformed aud bị từ chối.
- [ ] Multi-audience có allowlist và policy rõ.
- [ ] Không dùng substring, prefix hoặc suffix matching.
- [ ] Không dùng client_id thay aud.
- [ ] Không dùng iss thay aud.
- [ ] Không dùng scope thay aud.
- [ ] Không lấy expected audience từ Host/query/body.
- [ ] Không dereference audience URI qua HTTP.
- [ ] Gateway và downstream resource boundaries được kiểm tra độc lập.

### 6.3. Resource-specific introspection alternative

Một số AS có thể ràng buộc introspection result với identity/resource context của caller và trả active=false cho token không dành cho caller. Chỉ dùng mô hình này nếu:

- [ ] AS owner xác nhận semantics bằng văn bản.
- [ ] Mỗi RS caller có identity/resource binding riêng.
- [ ] Không dùng chung caller credential phá vỡ resource isolation.
- [ ] Negative cross-resource tests chứng minh token Orders bị từ chối tại Billing.
- [ ] Behavior giữ nguyên qua failover, cache và multi-region.
- [ ] Contract có version/owner và regression tests.

Nếu không có aud và cũng không có guarantee tương đương, RS không có đủ bằng chứng để cho phép token.

## 7. Checklist sender constraint và proof-of-possession

### 7.1. Bearer và sender-constrained token

Bearer token có thể được sử dụng bởi bất kỳ bên nào nắm giữ token. DPoP hoặc mTLS certificate-bound access token có thể ràng buộc credential với key/certificate theo profile tương ứng.

- [ ] Xác định token là Bearer hay sender-constrained.
- [ ] Nếu Bearer, TLS và token secrecy được bảo vệ.
- [ ] Nếu DPoP, kiểm tra proof signature/key, method, target URI, time, replay identifier và access-token binding theo RFC 9449.
- [ ] Nếu mTLS-bound, kiểm tra certificate/key binding theo RFC 8705.
- [ ] Kiểm tra metadata cnf theo AS contract khi có.
- [ ] Không coi cnf metadata đơn thuần là proof request holder sở hữu key.
- [ ] Không cho Bearer fallback khi proof/certificate validation thất bại.
- [ ] Kiểm thử replay và key rotation.

### 7.2. Sender binding không thay các lớp khác

Một DPoP proof hợp lệ không sửa audience sai, scope thiếu, token expired hoặc tenant mismatch. Sender constraint là một lớp bổ sung trong validation pipeline.

## 8. Checklist scope và authorities

### 8.1. Scope parsing

- [ ] AS–RS contract định nghĩa scope là string phân tách bằng space hay representation khác.
- [ ] Parser reject malformed type.
- [ ] Không tự thêm scope mặc định khi field thiếu.
- [ ] Không cấp authority từ unknown scope.
- [ ] Scope names được namespace theo resource/action khi phù hợp.
- [ ] Scope mapping được version-control và review.
- [ ] Không union scopes từ nhiều tokens hoặc nhiều principals.

### 8.2. Scope-to-authority mapping

Ví dụ:

~~~text
orders.read   -> SCOPE_orders.read
orders.write  -> SCOPE_orders.write
orders.export -> SCOPE_orders.export
~~~

Mapping phải xác định rõ và có unit tests. Không biến orders.write thành ROLE_ADMIN hoặc quyền quản trị toàn hệ thống.

### 8.3. Route authorization

| Method | Route | Required scope |
| --- | --- | --- |
| GET | /api/orders/** | orders.read |
| POST | /api/orders/** | orders.write |
| DELETE | /api/orders/** | orders.delete |
| POST | /api/orders/export | orders.export |

- [ ] Mọi protected route có rule rõ.
- [ ] HTTP method được kiểm tra cùng route.
- [ ] Unknown route mặc định deny.
- [ ] Public endpoints được allow riêng.
- [ ] Method security không mâu thuẫn route security.
- [ ] Insufficient scope trả semantics 403 phù hợp.
- [ ] Không trả 403 insufficient_scope cho token invalid/wrong audience.

## 9. Checklist tenant, object và business authorization

### 9.1. Tenant isolation

Audience trả lời token dành cho API nào; tenant trả lời principal có thể truy cập dữ liệu tổ chức nào. Hai chiều phải kiểm tra riêng.

- [ ] Tenant identity đến từ trusted principal/context.
- [ ] Client-supplied tenant header không tự trở thành source of truth.
- [ ] User/client được xác định thuộc tenant nào theo policy.
- [ ] Query/data access luôn filter theo tenant.
- [ ] Tenant mismatch bị deny.
- [ ] Cross-tenant tests có cả read và write.

### 9.2. Object-level authorization

- [ ] Kiểm tra ownership hoặc sharing policy của từng object.
- [ ] Không dựa duy nhất vào URL identifier.
- [ ] Kiểm tra business state trước side effect.
- [ ] Kiểm tra quyền tại transaction/commit boundary cho thao tác nhạy cảm nếu cần.
- [ ] Không để scope rộng thay object ACL.
- [ ] 404/403 disclosure policy được quyết định rõ.

### 9.3. Service-to-service

- [ ] Workload identity được xác thực riêng.
- [ ] Downstream token có audience đúng.
- [ ] Không forward token của gateway sang mọi service.
- [ ] Token exchange/delegation được dùng theo policy khi cần.
- [ ] Actor/subject/delegation chain được xác minh.
- [ ] Client credentials chỉ có scopes/resource grants tối thiểu.

## 10. Checklist Spring Security Resource Server

### 10.1. Configuration

Ví dụ cấu hình externalized:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}

security:
  oauth2:
    resource:
      expected-audience: ${ORDERS_EXPECTED_AUDIENCE}
~~~

Spring Boot có thể resolve các placeholder này từ environment variables lúc runtime. Các giá trị bắt buộc phải được inject trong runtime; không ghi credential thật vào YAML hoặc repository.

- [ ] Introspection URI trỏ đúng AS/environment.
- [ ] Client ID/secret được externalize.
- [ ] Expected audience là trusted config.
- [ ] Missing required config khiến startup/config validation thất bại.
- [ ] Không commit secrets.
- [ ] Không disable TLS validation.
- [ ] Không expose config/secret qua actuator.

### 10.2. SecurityFilterChain

Ví dụ policy:

~~~java
@Bean
SecurityFilterChain api(HttpSecurity http,
                        OpaqueTokenIntrospector checkedIntrospector)
        throws Exception {
    return http
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(checkedIntrospector)))
        .build();
}
~~~

Đây là wiring sketch; imports, bean creation và API phải khớp Spring Security version của ứng dụng.

- [ ] Opaque token support được bật.
- [ ] Audience decorator được gắn vào đúng filter chain.
- [ ] Scope authorities được kiểm tra.
- [ ] Unknown route deny-by-default.
- [ ] Stateless session chỉ dùng khi phù hợp transport.
- [ ] CSRF được đánh giá theo cookie/Bearer architecture.
- [ ] CORS không bị nhầm với authorization.
- [ ] Public management routes được giới hạn.

### 10.3. Custom introspector

- [ ] Delegate gọi AS đã cấu hình.
- [ ] Delegate kiểm tra active theo implementation.
- [ ] Decorator kiểm tra audience/resource.
- [ ] Missing/malformed metadata không tạo principal.
- [ ] Không có circular bean dependency.
- [ ] Timeout/error không trả principal.
- [ ] Authority mapping không cấp quyền mặc định.
- [ ] Integration tests chạy qua filter chain thật.

### 10.4. Servlet và reactive

Servlet dùng OpaqueTokenIntrospector. WebFlux dùng ReactiveOpaqueTokenIntrospector. Không dùng blocking call trên reactive event loop; timeout, cancellation và error phải propagate thành authentication failure.

## 11. Checklist error semantics

### 11.1. Phân loại lỗi

| Condition | Client-facing semantics điển hình | Internal reason |
| --- | --- | --- |
| Missing Bearer token | 401 | MISSING_CREDENTIAL |
| Malformed Bearer token | 401 | MALFORMED_CREDENTIAL |
| active=false | 401 invalid_token | TOKEN_INACTIVE |
| Expired token | 401 invalid_token | TOKEN_EXPIRED |
| Wrong audience | 401 invalid_token | WRONG_AUDIENCE |
| Missing required audience | 401 invalid_token | AUDIENCE_MISSING |
| Insufficient scope | 403 | INSUFFICIENT_SCOPE |
| Tenant/object deny | 403 hoặc 404 theo policy | DOMAIN_DENY |
| AS timeout/5xx | Fail closed; status theo API contract | AS_UNAVAILABLE |
| RS caller 401/403 | Integration/config incident | INTROSPECTION_CALLER_FAILURE |
| Malformed response | Fail closed | INTROSPECTION_PROTOCOL_ERROR |

### 11.2. 401 và 403

- 401: request chưa có credential hợp lệ cho resource hiện tại.
- 403: principal đã authenticated cho resource nhưng không có quyền thực hiện action theo policy.

Có thể dùng 503 cho dependency outage nếu API contract phân biệt rõ. Không expose chi tiết AS/internal secrets trong response.

### 11.3. Fail closed

- [ ] Timeout không trở thành active=true.
- [ ] 5xx không trở thành active=true.
- [ ] Caller 401/403 không bị nhầm thành user token active.
- [ ] Malformed JSON không tạo principal.
- [ ] Missing active không tạo principal.
- [ ] Cache stale vượt policy không được dùng.
- [ ] Circuit breaker open không bypass authentication.
- [ ] Offline/stale mode chỉ tồn tại nếu có risk acceptance, bound và approval rõ.

## 12. Checklist cache và revocation

### 12.1. Cache key/value

Cache key gợi ý:

~~~text
issuer_alias
+ resource_server_alias
+ caller_auth_profile
+ HMAC(cache_secret, raw_token)
~~~

Cache value cần giữ metadata đã xác minh: active, audience, scopes, expiry, issuer/resource context, sender binding nếu có, fetched_at, absolute expiry và revocation generation nếu architecture hỗ trợ.

- [ ] Cache key không dùng raw token.
- [ ] Cache key phân tách issuer và resource.
- [ ] Cache value không chỉ là Boolean active.
- [ ] Audience được kiểm tra lại theo RS context.
- [ ] Scope/expiry được giữ đúng.
- [ ] Negative cache chỉ áp dụng cho decision tương ứng.
- [ ] Timeout/5xx không bị cache thành inactive.
- [ ] Không share positive entry giữa hai RS mà bỏ validation context.

### 12.2. Positive TTL

Nếu AS trả exp:

\[
TTL_{positive} =
\max(0,\min(TTL_{policy}, exp-now-\Delta_{clock}))
\]

- [ ] TTL bị clamp bởi remaining expiry.
- [ ] TTL không vượt revocation objective.
- [ ] Cache hit không slide absolute expiry.
- [ ] Missing exp có bounded AS contract hoặc không positive-cache.
- [ ] High-risk route có cache policy riêng.
- [ ] Multi-region cache age được đo.

### 12.3. Revocation

- [ ] AS revoke semantics được xác nhận.
- [ ] RS nhìn thấy revoke trong objective đã cam kết.
- [ ] Event/push invalidation có fallback polling TTL.
- [ ] Event loss/lag được test.
- [ ] Deny marker mới thắng stale positive.
- [ ] In-flight introspection response cũ không ghi đè revoke.
- [ ] Token family/session revoke được hiểu đúng.
- [ ] Incident revoke có runbook và owner.

## 13. Checklist resilience và dependency

### 13.1. Timeouts và connection pools

- [ ] Connect timeout được cấu hình.
- [ ] Response/read timeout được cấu hình.
- [ ] Overall request deadline phù hợp API SLO.
- [ ] Connection pool có giới hạn.
- [ ] Pending connection acquisition có giới hạn.
- [ ] DNS/TLS failures có telemetry.
- [ ] AS latency p95/p99 được đo.

### 13.2. Retry và circuit breaker

- [ ] Không retry invalid token.
- [ ] Không retry RS caller unauthorized.
- [ ] Retry transient failures có giới hạn.
- [ ] Backoff có jitter.
- [ ] Deadline không bị vượt bởi retry.
- [ ] Circuit breaker không fail open.
- [ ] Bulkhead không làm cạn toàn bộ request threads.
- [ ] AS rate limit 429 được tôn trọng.
- [ ] Recovery không gây refresh/introspection storm.

### 13.3. Multi-region

- [ ] Token state replication lag được biết.
- [ ] Revocation propagation đo theo region.
- [ ] Cache namespace và invalidation thống nhất.
- [ ] AS failover endpoint đã được trust-config.
- [ ] Region partition behavior được định nghĩa.
- [ ] Không dùng stale positive vô thời hạn khi mất kết nối.
- [ ] Clock offset được giám sát ở mọi region.

## 14. Checklist testing

### 14.1. Các lớp test

| Test layer | Điều cần chứng minh |
| --- | --- |
| Unit | Parser, audience matcher, expiry, scope mapping |
| Spring Security test | Route authorization và 401/403 behavior |
| HTTP contract test | Request/response introspection và RS caller auth |
| Integration | Filter chain + real/mock AS endpoint |
| Cache test | TTL, key isolation, stale positive, deny-wins |
| Resilience test | Timeout, 429, 5xx, pool saturation |
| Security test | Cross-resource, replay, tenant isolation |
| Load test | AS QPS, latency, concurrency, cache hit |
| Operational drill | Revoke, AS outage, rollback, alerting |

### 14.2. Giới hạn của mock opaque token

Spring Security Test có thể tạo mock authentication để test authorization. Test đó không gọi AS và không chứng minh:

- Introspection URI đúng.
- RS client authentication đúng.
- AS trả active đúng.
- Audience metadata đúng.
- Expiry/revocation được thực thi.
- Timeout/429/5xx được xử lý.
- TLS/certificate validation đúng.
- Cache có isolation.

Phải có HTTP contract/integration tests riêng.

### 14.3. Test negative trước khi release

- [ ] Missing token bị reject.
- [ ] Inactive token bị reject.
- [ ] Wrong audience bị reject.
- [ ] Missing/malformed required audience bị reject.
- [ ] Expired token bị reject.
- [ ] Insufficient scope bị 403.
- [ ] Wrong tenant/object bị deny.
- [ ] Sender proof sai bị reject.
- [ ] AS unavailable không fail open.
- [ ] Revoked token bị chặn trong objective.
- [ ] Cache không cross-resource reuse.
- [ ] Unknown route bị deny.

## 15. Ma trận kiểm thử — 100 tình huống

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 001 | Không có Authorization header | 401 |
| 002 | Bearer scheme hợp lệ và token synthetic | Đi tới introspection |
| 003 | Header chỉ có Bearer, không có token | 401 |
| 004 | Credential rỗng | 401 |
| 005 | Scheme không được hỗ trợ | Reject |
| 006 | Hai credential headers mâu thuẫn | Reject theo HTTP policy |
| 007 | Token truyền qua query parameter | Reject nếu query transport không được cho phép |
| 008 | Header vượt giới hạn kích thước | Reject |
| 009 | Token chứa ký tự/encoding không hợp lệ | Reject |
| 010 | Raw token bị log | Security test fail |
| 011 | Introspection POST form-encoded | Contract pass |
| 012 | Introspection dùng TLS hợp lệ | Continue |
| 013 | TLS hostname mismatch | Fail closed |
| 014 | RS client authentication hợp lệ | AS xử lý request |
| 015 | RS client secret sai | Integration failure |
| 016 | RS caller bị AS 403 | Integration failure |
| 017 | token_type_hint là access_token | Chỉ là hint |
| 018 | Introspection HTTP 200 active=true | Kiểm tra tiếp metadata |
| 019 | HTTP 200 active=false | 401 invalid_token |
| 020 | active field missing | Protocol failure |
| 021 | active là string "true" | Reject schema |
| 022 | active là number | Reject schema |
| 023 | JSON malformed | Fail closed |
| 024 | Response body quá lớn | Reject/bounded parsing |
| 025 | Response content type sai | Reject theo contract |
| 026 | Token expired tại AS | active=false/reject |
| 027 | Token revoked tại AS | active=false/reject |
| 028 | Token còn hạn và active | Tiếp tục validation |
| 029 | exp thiếu nhưng contract yêu cầu | Protocol failure |
| 030 | exp sai timestamp type | Reject |
| 031 | exp ngay tại boundary | Boundary policy áp dụng |
| 032 | RS clock chậm | Skew policy ngăn stale acceptance |
| 033 | AS clock drift vượt threshold | Alert |
| 034 | Introspection response đến sau exp | Reject |
| 035 | Cache TTL vượt remaining exp | Clamp/reject cache write |
| 036 | Cache hit sau absolute expiry | Reject |
| 037 | Token issuer đúng | Continue |
| 038 | Issuer không nằm trong allowlist | Reject |
| 039 | Issuer metadata thiếu khi required | Reject |
| 040 | Token audience Orders tại Orders RS | Pass audience |
| 041 | Token audience Billing tại Orders RS | Reject |
| 042 | Token audience Orders tại Billing RS | Reject |
| 043 | aud missing khi required | Reject |
| 044 | aud null | Reject |
| 045 | aud empty string | Reject |
| 046 | aud empty array | Reject |
| 047 | aud là array có expected audience | Theo multi-audience policy |
| 048 | aud array có recipient ngoài allowlist | Reject |
| 049 | aud là object/number/Boolean | Reject malformed |
| 050 | aud gần giống bằng substring | Reject exact mismatch |
| 051 | client_id trùng Orders nhưng aud sai | Reject |
| 052 | issuer đúng nhưng aud sai | Reject |
| 053 | scope đúng nhưng aud sai | Reject |
| 054 | Audience expected lấy từ Host header | Design test fail |
| 055 | Resource-specific introspection contract | Negative cross-resource tests pass |
| 056 | Scope orders.read trên GET | Allow nếu các lớp khác pass |
| 057 | Chỉ có orders.read trên POST | 403 |
| 058 | Scope orders.write trên GET | Theo explicit route policy |
| 059 | Scope field missing | Không cấp default authority |
| 060 | Scope là malformed array khi contract yêu cầu string | Reject |
| 061 | Unknown scope | Không cấp authority |
| 062 | Scope trùng tên ở service khác | Không cross-service privilege |
| 063 | Scope mapping tạo ROLE_ADMIN ngoài ý muốn | Security test fail |
| 064 | Unknown route | Deny |
| 065 | Public health route | Chỉ allow theo explicit policy |
| 066 | Token đúng audience/scope, tenant sai | Domain deny |
| 067 | Token đúng audience/scope, object owner sai | Domain deny |
| 068 | Client gửi tenant header giả | Không thay trusted tenant context |
| 069 | Cross-tenant list query | Không trả dữ liệu tenant khác |
| 070 | Write operation khi domain state cấm | Domain deny |
| 071 | Bearer token bị replay từ client khác | Theo Bearer threat model/sender binding |
| 072 | DPoP proof hợp lệ và binding đúng | Continue |
| 073 | DPoP proof signature sai | Reject |
| 074 | DPoP proof replay | Reject |
| 075 | DPoP proof hợp lệ nhưng audience sai | Reject |
| 076 | mTLS certificate binding đúng | Continue |
| 077 | mTLS certificate không khớp cnf | Reject |
| 078 | cnf metadata có nhưng không verify proof | Reject design |
| 079 | AS timeout | Fail closed |
| 080 | AS HTTP 429 | Bounded retry/backoff |
| 081 | AS HTTP 500/503 | Dependency failure |
| 082 | DNS lookup thất bại | Dependency failure |
| 083 | Connection pool exhausted | Bounded wait/fail closed |
| 084 | Circuit breaker open | Không tạo principal |
| 085 | Retry transient failure | Có deadline và jitter |
| 086 | Cache positive còn fresh | Reapply resource/scope policy |
| 087 | Cache key thiếu resource context | Security test fail |
| 088 | Orders cache entry đọc ở Billing | Không reuse successful decision |
| 089 | Cache value chỉ lưu active Boolean | Design test fail |
| 090 | Revocation event đến sau positive cache | Deny-wins |
| 091 | Late introspection active response sau revoke | Không ghi đè deny marker |
| 092 | Revocation event bị mất | Fallback TTL/alert |
| 093 | Cache unavailable | Policy fail closed/re-introspect |
| 094 | Negative cache lưu AS timeout | Error classification test fail |
| 095 | Mock opaqueToken() test | Chỉ chứng minh mock authorization |
| 096 | Real introspection HTTP contract test | Chứng minh request/response integration |
| 097 | Servlet filter-chain wrong-audience test | 401 trước controller |
| 098 | WebFlux timeout test | Reactive error, no principal |
| 099 | Synthetic revoked token qua mọi region | Deny trong objective |
| 100 | End-to-end wrong-audience + insufficient-scope + tenant probes | Mỗi lớp trả decision đúng |

## 16. Checklist observability và audit

### 16.1. Metrics bounded

Các metric gợi ý:

| Metric | Mục đích |
| --- | --- |
| oauth_introspection_requests_total | Introspection QPS |
| oauth_introspection_duration_seconds | AS latency |
| oauth_introspection_errors_total | Dependency/protocol failures |
| oauth_token_active_total | Active/inactive outcomes |
| oauth_audience_mismatch_total | Wrong audience |
| oauth_scope_denials_total | Insufficient scope |
| oauth_domain_authorization_denials_total | Tenant/object deny |
| oauth_introspection_cache_age_seconds | Positive cache age |
| oauth_revocation_propagation_seconds | Revoke-to-deny duration |
| oauth_sender_proof_failures_total | DPoP/mTLS proof failures |

Dùng label có cardinality thấp: service alias, issuer alias, environment, route template, result và region. Không dùng raw token, subject, email hoặc arbitrary audience string làm label.

### 16.2. Audit event

Audit event có thể ghi:

~~~json
{
  "event": "resource_server_token_validation",
  "resource_alias": "orders-api",
  "issuer_alias": "as-primary",
  "result": "DENY",
  "reason_code": "WRONG_AUDIENCE",
  "route_template": "/api/orders/{id}",
  "policy_version": "2026-01",
  "trace_id": "synthetic-trace-001"
}
~~~

Không ghi raw token, refresh token, client secret hoặc toàn bộ introspection response. Audit subject/client identifier theo privacy policy và retention controls.

### 16.3. Alert

- [ ] Synthetic wrong-audience token được ALLOW.
- [ ] Missing/malformed audience tăng.
- [ ] AS caller authentication failure tăng.
- [ ] AS latency/error vượt SLO.
- [ ] Cache age vượt revocation budget.
- [ ] Revocation propagation vượt objective.
- [ ] Clock offset vượt threshold.
- [ ] 401/403 tăng bất thường sau release.
- [ ] Sender-proof failure tăng bất thường.
- [ ] Log redaction regression được phát hiện.

## 17. Checklist release và migration

### 17.1. Trước canary

- [ ] AS–RS contract được review.
- [ ] Resource audience được xác nhận.
- [ ] Scope mapping được review.
- [ ] Missing/malformed metadata policy được thống nhất.
- [ ] Cache/revocation bound được tính.
- [ ] Timeout/retry/fail-closed behavior được test.
- [ ] Secrets/TLS/network policies được review.
- [ ] Unit, integration và negative tests pass.
- [ ] Synthetic probes được chuẩn bị.
- [ ] Runbook và owner đã rõ.

### 17.2. Trong canary

- [ ] Correct-audience token pass.
- [ ] Wrong-audience token reject.
- [ ] Inactive/expired token reject.
- [ ] Insufficient scope trả 403.
- [ ] Tenant/object deny vẫn hoạt động.
- [ ] AS errors không tạo principal.
- [ ] Revocation propagation nằm trong objective.
- [ ] Cache age và AS latency nằm trong budget.
- [ ] Không có raw token trong logs/traces.
- [ ] So sánh 401/403/error rates với baseline.

### 17.3. Rollback

Rollback không được bỏ validation. Quay về validator/token format cũ chỉ khi đường xử lý đó vẫn xác minh issuer, audience/resource, expiry, scope và domain authorization. Không đưa opaque token vào JWT decoder và không cho phép mọi request khi AS unavailable.

### 17.4. Release gate

Chỉ release khi:

1. Positive cases pass.
2. Negative cases pass.
3. Cross-resource tests pass.
4. Cache/revocation objective được chứng minh.
5. Dependency failure fail closed.
6. Secrets và TLS được bảo vệ.
7. Observability/runbook sẵn sàng.
8. Rollback đã được diễn tập.
9. Security owner chấp thuận residual risk.

## 18. Runbook: token validation bất thường

### 18.1. Triage theo reason code

- TOKEN_INACTIVE: xác minh token state/expiry/revocation với AS audit reference.
- WRONG_AUDIENCE: xác minh resource identifier, token issuance request và AS metadata.
- AUDIENCE_MISSING: kiểm tra AS contract/schema rollout.
- INSUFFICIENT_SCOPE: kiểm tra grant/requested scope và route mapping.
- AS_UNAVAILABLE: kiểm tra DNS, TLS, latency, pool, rate limit và regional connectivity.
- INTROSPECTION_CALLER_FAILURE: kiểm tra RS client registration/secret/auth method.
- CACHE_STALE: kiểm tra TTL, invalidation event, fencing và cache namespace.
- DOMAIN_DENY: kiểm tra tenant/object policy và trusted identity context.
- SENDER_PROOF_FAILURE: kiểm tra DPoP/mTLS key binding, proof freshness và replay store.

### 18.2. Xử lý incident

1. Xác định RS, route, environment, region và policy version.
2. Phân biệt invalid token với AS dependency failure.
3. Dùng synthetic probes để tái hiện; không copy production token vào ticket.
4. Kiểm tra introspection contract và cache context.
5. Dừng rollout nếu wrong-audience token được accept.
6. Revoke credential/token theo incident procedure nếu compromise được xác nhận.
7. Giữ fail closed cho resource path bị ảnh hưởng.
8. Khôi phục sau khi negative tests và revocation probes pass.
9. Ghi evidence đã redacted và action owner.

## 19. Bài thực hành: review một Resource Server

Thực hiện review trên một API thử nghiệm:

1. Ghi issuer alias và introspection URI theo environment.
2. Ghi RS client identity/authentication method.
3. Ghi expected audience.
4. Ghi AS response schema và required metadata.
5. Liệt kê protected routes/methods.
6. Ghi scope cho từng route.
7. Ghi tenant/object ACL.
8. Xác định token Bearer hay sender-constrained.
9. Kiểm tra expiry/clock contract.
10. Kiểm tra cache key/TTL/revocation bound.
11. Kiểm tra timeout/retry/circuit breaker.
12. Kiểm tra 401/403/dependency error semantics.
13. Chạy positive và negative test matrix.
14. Chạy cross-resource và cross-tenant probes.
15. Chạy revoke drill.
16. Kiểm tra metrics, log redaction và alerts.
17. Diễn tập AS outage và rollback.
18. Ghi residual risks, owner và review date.

## 20. Checklist production tổng hợp

### Request và introspection

- [ ] Bearer token chỉ được nhận qua transport đã phê duyệt.
- [ ] TLS được bật và verify.
- [ ] Raw token không xuất hiện trong logs/traces/metrics.
- [ ] Introspection endpoint được cấu hình cố định.
- [ ] RS caller authentication đúng và quyền tối thiểu.
- [ ] active là Boolean true.
- [ ] HTTP 200 không bị coi là active.
- [ ] Timeout/5xx/429/malformed response không tạo principal.

### Token metadata

- [ ] Expiry semantics và clock skew rõ.
- [ ] Issuer trust rõ.
- [ ] Audience/resource binding được xác minh.
- [ ] Missing/malformed audience fail closed khi required.
- [ ] Multi-audience có allowlist.
- [ ] Scope parsing/mapping có test.
- [ ] Sender binding được verify nếu dùng.
- [ ] Token kind/usage theo AS contract.
- [ ] Không decode opaque token.

### Authorization

- [ ] Route/method scope policy rõ.
- [ ] Unknown route deny-by-default.
- [ ] Tenant isolation được kiểm tra.
- [ ] Object-level authorization được kiểm tra.
- [ ] Business invariants được kiểm tra.
- [ ] Gateway/downstream boundary được bảo vệ.
- [ ] Insufficient scope và invalid token phân biệt đúng.

### Cache, revocation và resilience

- [ ] Cache key chứa issuer/resource context và token fingerprint bảo vệ.
- [ ] Cache value giữ metadata cần thiết.
- [ ] Positive TTL bị clamp theo exp/revocation objective.
- [ ] Cache hit không gia hạn absolute expiry.
- [ ] Revocation deny-wins.
- [ ] Event loss có fallback.
- [ ] Timeouts, pools và retry bounded.
- [ ] Circuit breaker không fail open.
- [ ] Multi-region behavior được đo.

### Testing và operations

- [ ] Unit và Spring Security tests pass.
- [ ] Introspection HTTP contract tests pass.
- [ ] Wrong-audience/cross-resource tests pass.
- [ ] Expiry/revocation/cache race tests pass.
- [ ] AS outage/429/5xx tests pass.
- [ ] Metrics labels bounded.
- [ ] Logs redacted.
- [ ] Alerts và runbook sẵn sàng.
- [ ] Canary probes pass.
- [ ] Rollback giữ nguyên security controls.
- [ ] Residual risks được owner chấp thuận.

## 21. Kết luận

Một opaque access token được chấp nhận khi mọi lớp validation bắt buộc đều có bằng chứng tin cậy: Bearer transport đúng, AS introspection đáng tin, active state hợp lệ, expiry còn hiệu lực, issuer/resource đúng, sender binding đúng nếu áp dụng và scope phù hợp. Sau đó, tenant, object ownership và business policy tiếp tục quyết định request có được phép thực hiện hay không.

RFC 7662 cung cấp cơ chế introspection và active state; nó không tự định nghĩa mọi field metadata phải có trong mọi deployment. AS–RS contract cần xác định audience, expiry, scope, issuer và sender-binding semantics. Spring Security cung cấp filter chain và introspector; ứng dụng phải cấu hình resource policy, secret handling, cache, resilience và domain authorization.

Dùng checklist này như release gate, không chỉ như danh sách cấu hình. Một hệ thống chỉ đạt yêu cầu khi cả positive và negative tests đều pass, token sai resource bị reject, revocation nằm trong objective, AS outage không fail open, secrets được bảo vệ và operations team có thể quan sát cũng như xử lý incident.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles, grants, access tokens and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer transport and error semantics.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint and lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection request, active state and optional metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource targeting.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/downstream token issuance.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and replay defense.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current OAuth security guidance.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** introspection and principal/authority mapping.
- **Spring Security Reference — Authorization:** request and method authorization.
- **Spring Security Test Reference:** mock authentication and MockMvc testing.
- **OWASP API Security Top 10:** broken authentication and object-level authorization.
- **OWASP Authorization Cheat Sheet:** least privilege and deny-by-default.
- **OWASP Secrets Management Cheat Sheet:** protecting introspection credentials.
- **OWASP Logging Cheat Sheet:** preventing credential exposure.
