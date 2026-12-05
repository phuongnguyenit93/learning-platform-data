# Rollback migration từ JWT sang opaque access token an toàn

> **Chương:** Migration  
> **Bài học:** Rollback migration  
> **Phạm vi:** OAuth 2.0 opaque access token, RFC 7662 introspection, JWT validation, Authorization Server (AS), Resource Server (RS), Spring Security, issuer/audience, revocation, cache, database/configuration rollback.
>
> **Mục tiêu:** Xây dựng rollback có kiểm soát khi chuyển từ JWT local validation sang opaque introspection. Bảo đảm token đã phát hành vẫn được xử lý đúng, không làm token opaque bị hiểu nhầm là JWT, không hồi sinh token revoked/expired, không mất issuer/audience/tenant/ACL checks và không fail open khi AS gặp sự cố.

## 1. Rollback migration là gì?

Migration từ JWT sang opaque token thay đổi **cách Resource Server xác minh access token**:

- Với JWT access token, RS thường xác minh chữ ký bằng public key/JWKS, kiểm issuer, audience, thời hạn và claims tại chỗ.
- Với opaque access token, RS gửi token tới AS qua endpoint introspection để nhận trạng thái active và metadata được phép trả cho resource server.
- Với cả hai loại, RS vẫn phải kiểm scope, tenant membership, resource ownership và authorization rules của ứng dụng.

Rollback migration là đưa hệ thống về **một trạng thái đã biết là an toàn và hoạt động ổn định** khi thay đổi không đạt tiêu chí. Nó có thể gồm rollback binary, config, route, issuer registration, token issuance policy, cache namespace hoặc data schema.

Rollback không chỉ là deploy image cũ. Token đã cấp trong thời gian migration có thể vẫn đang được client sử dụng; AS có thể đã chuyển format; cache có thể chứa projection mới; nhiều pods có thể chạy phiên bản khác nhau.

## 2. Vì sao rollback token migration khó hơn rollback API thông thường?

Trước migration:

```text
Client -> AS issues JWT access token
       -> RS validates signature using JWKS
       -> RS checks iss/aud/exp/scope
```

Sau migration:

```text
Client -> AS issues opaque access token
       -> RS sends POST /introspect
       -> AS returns active, sub, scope, aud, exp
       -> RS checks resource authorization
```

Nếu rollback RS về binary cũ chỉ biết JWT, opaque token mới **không thể tự nhiên trở thành JWT hợp lệ**. Chuỗi opaque token không có JWT header/payload/signature theo định dạng đã ký; không được base64-decode rồi tự tin vào các chuỗi có vẻ giống claims.

Ngược lại, nếu RS mới chỉ cấu hình opaque introspection nhưng client vẫn gửi JWT cũ, AS có thể không nhận token đó trong introspection context, tùy AS contract. Cả hai chiều đều cần compatibility được thiết kế trước.

**Quy tắc:** Rollback chỉ an toàn khi phiên bản RS, token format, issuer policy, audience và AS behavior tương thích với nhau.

## 3. Phân biệt rollback code với rollback token issuance

| Hành động | Thay đổi | Không tự động giải quyết |
| --- | --- | --- |
| Rollback RS binary | Đưa code về release trước | Token opaque mới đã phát hành |
| Rollback RS config | Đổi introspection/JWKS/issuer setting | Client đang giữ token format mới |
| Rollback AS issuance | AS ngừng phát format mới hoặc quay policy | Token mới đã cấp còn hiệu lực |
| Revoke token family/session | Vô hiệu hóa token theo AS policy | Client cần lấy token mới |
| Purge cache | Xóa cached authentication state | Token state trong AS hoặc format compatibility |
| Rollback DB schema | Đưa data schema về tương thích | AS/RS binaries và event consumers |

Phải xác định rollback nào đang cần. Image rollback thành công nhưng token mới không được phiên bản cũ hiểu có thể làm toàn bộ traffic 401.

## 4. Bất biến bảo mật trước, trong và sau rollback

Giữ các invariants sau ở mọi trạng thái:

1. Chỉ chấp nhận issuer nằm trong trust configuration.
2. Token chỉ dùng cho đúng resource/audience.
3. Token phải còn hiệu lực theo trusted expiry semantics.
4. Scope phải đủ cho HTTP method/operation.
5. Tenant, membership, owner và ACL vẫn được kiểm.
6. AS unavailable không tạo principal mặc định.
7. Token revoked không được hồi sinh do rollback cache hoặc data snapshot.
8. JWT chỉ được chấp nhận sau signature/key/claims validation.
9. Opaque token chỉ được chấp nhận sau introspection thành công hoặc verified cache entry còn hợp lệ theo policy.
10. Không log raw Bearer token, secret hoặc introspection body.
11. Sender-constrained token vẫn phải kiểm DPoP/mTLS proof theo từng request.
12. Unknown issuer/format/tenant fail closed.

Nếu rollback làm bất kỳ invariant nào yếu đi, đó không phải rollback an toàn.

## 5. Lập compatibility matrix trước khi bắt đầu

| RS version | JWT | Opaque | Kết quả mong đợi |
| --- | --- | --- | --- |
| RS-v1 JWT-only | JWT issuer cũ | Không | ALLOW sau local validation |
| RS-v1 JWT-only | Opaque token mới | Không | DENY; không tự parse thành JWT |
| RS-v2 dual-compatible | JWT issuer cũ | Không | ALLOW theo JWT validator |
| RS-v2 dual-compatible | Opaque token mới | Có | ALLOW sau đúng introspection |
| RS-v3 opaque-only | JWT cũ | Không | Chỉ chấp nhận nếu compatibility policy bật rõ |
| RS-v3 opaque-only | Opaque token | Có | ALLOW sau introspection |
| RS-v3 opaque-only | Unknown token | Không | DENY |

Đây là ví dụ; dual-compatible phải là **hai validator riêng**, có issuer/format routing đáng tin, không phải thử JWT rồi nếu lỗi thì gọi introspection cho bất kỳ chuỗi nào. Fallback tùy tiện có thể gây confusion, SSRF và tăng chi phí.

## 6. Compatibility strategy: dual-read có kiểm soát

```mermaid
flowchart TD
    B[Bearer token] --> R[Trusted issuer/format routing]
    R -->|JWT issuer allowlisted| J[JWT decoder and validators]
    R -->|Opaque registration allowlisted| O[Opaque introspector]
    R -->|Unknown or ambiguous| D[Deny]
    J --> V[Common authorization policy]
    O --> V
    V --> S[Scope, audience, tenant, owner ACL]
    S --> A[Allow or deny]
```

Routing dựa trên **trusted issuer/registration/explicit format contract**, không tin header tùy ý của client. Nếu không xác định format chắc chắn, deny và điều tra.

Không dùng “JWT validation failed → introspect token ở arbitrary endpoint” làm fallback. Không lấy issuer chưa xác minh từ token để tạo URL introspection tùy ý.

## 7. Dual issuance khác dual validation

- **Dual validation/dual read:** RS chấp nhận hai token formats theo trust configuration.
- **Dual issuance:** AS có thể cấp cả JWT và opaque tokens trong cùng giai đoạn theo client/resource policy.
- **Single issuance:** AS chỉ cấp một format tại một thời điểm cho registration.
- **Token exchange:** client/service lấy token khác audience/format theo flow được thiết kế.

Dual validation không có nghĩa AS phải cấp hai token cho mỗi login. Dual issuance có thể làm tăng số token/state cần quản lý, khiến client chọn nhầm token hoặc gửi sai audience.

Ưu tiên migration contract rõ: client/resource nào nhận format nào, overlap bao lâu, cách refresh, revoke và ngày kết thúc compatibility.

## 8. Opaque token đã cấp không thể được “rollback thành JWT”

Một opaque access token như `ot_...` là credential; RS không được coi nó là JWT. Không thể chỉ đổi RS về JWT decoder rồi kỳ vọng token đó được xác minh.

Có ba lựa chọn thiết kế trước:

1. **Overlap:** phiên bản RS rollback vẫn hỗ trợ opaque introspection cho token còn hiệu lực.
2. **AS re-issuance:** client dùng refresh token/authorization flow hợp lệ để lấy JWT mới nếu AS cho phép.
3. **Controlled revoke and re-authentication:** thu hồi/để token cũ hết hạn, client xác thực lại theo policy.

Không tự convert opaque token thành JWT bằng cách ký lại ở RS. RS không phải AS, không có quyền tự phát hành access token mới và không thể tái tạo đúng grant, consent, client, subject, audience, scope, session và revocation semantics.

## 9. JWT cũ có thể tiếp tục được dùng khi chuyển sang opaque không?

Điều này phụ thuộc AS và policy:

- AS có thể tiếp tục chấp nhận JWT đã phát hành đến exp.
- AS có thể introspect JWT và trả active metadata nếu triển khai hỗ trợ.
- AS có thể revoke token/session khiến JWT không còn usable theo policy.
- RS có thể tiếp tục xác minh JWT cũ trong overlap nếu validator/issuer/key trust còn được phép.

Không mặc định JWT đã ký vẫn phải được chấp nhận đến exp trong mọi hệ thống; cũng không mặc định AS introspection có thể introspect mọi JWT. Kiểm behavior thực tế và hợp đồng AS.

## 10. Thiết kế overlap window theo token lifetime

Một migration window cần xét:

- Access token max lifetime và refresh cadence.
- Clock skew allowance.
- Client offline/không hoạt động nhiều ngày.
- Mobile app version distribution.
- Batch jobs/long-running workers.
- Multi-region deployment lag.
- RS rollback window.
- AS revoke propagation.
- Emergency disable timeline.
- Key rotation/JWKS cache behavior.

Ví dụ:

```text
Day 0: deploy dual-compatible RS
Day 2: canary clients receive opaque tokens
Day 5: expand opaque issuance to selected resources
Day 12: stop issuing new JWTs to migrated clients
Day 12..12+max-JWT-lifetime: keep JWT validation for approved overlap
After overlap: disable old JWT registration
```

Các mốc chỉ minh họa. Overlap phải đủ cho token/client lifecycle nhưng không kéo dài vô hạn; mỗi ngày overlap là một ngày policy cũ còn được hỗ trợ.

## 11. Rollback window phải bao gồm client và background workloads

Web browser refresh nhanh có thể đổi token trong vài phút, nhưng các clients sau thường chậm hơn:

- Mobile apps không mở trong thời gian overlap.
- Batch jobs chạy hàng đêm/hàng tuần.
- Service-to-service credentials trong secret manager.
- IoT/edge devices có kết nối chập chờn.
- Long-running streams hoặc websocket sessions.
- Disaster recovery region chỉ hoạt động khi failover.
- Scheduled jobs đang giữ token trong memory.

Nếu chỉ đo web traffic, có thể tuyên bố migration xong trong khi batch jobs vẫn cần JWT issuer cũ. Trước khi tắt validator cũ, inventory client classes và lấy evidence từ telemetry/registration registry.

## 12. Rollback trigger: định lượng trước rollout

Một bộ trigger minh họa:

| Signal | Trigger ví dụ | Hành động |
| --- | --- | --- |
| Unexpected 401 | Tăng >3 lần baseline trên canary | Pause rollout, phân loại token format/AS |
| AS 5xx/timeout | >1% trong 5 phút | Stop expansion, activate dependency runbook |
| AS caller 401 | Spike sau rotation | Stop, sửa registration/secret |
| p99 authentication | Vượt authn budget 10 phút | Pause, inspect AS/pool/cache |
| Wrong audience accepted | Bất kỳ xác nhận nào | Critical rollback/security incident |
| Cross-tenant access | Bất kỳ confirmed event nào | Immediate stop/containment |
| Revocation lag | Vượt approved budget | Stop rollout, correct cache/event path |
| Cache stale after exp | Bất kỳ accept nào | Critical stop |
| Token format confusion | Unknown tokens được ALLOW | Critical stop |

Số liệu cần dựa SLO thực tế. Wrong audience, cross-tenant hoặc expired token acceptance là **security gates zero-tolerance**, không chờ error percentage.

## 13. Phân biệt rollback trigger với alert noise

Một số signal cần điều tra chứ không tự động rollback:

- `active:false` tăng vì access tokens hết hạn tự nhiên.
- 401 tăng do bot gửi random tokens.
- 403 tăng do client chưa được cấp scope.
- AS 429 chỉ xảy ra trong load test ngoài production quota.
- Cache miss tăng sau deploy mới nhưng latency vẫn trong budget.
- Mobile client cũ gửi token tới endpoint không được migrate.

Phải phân loại nguyên nhân và xác minh impact. Nếu có evidence token sai audience/tenant được chấp nhận, không trì hoãn containment chỉ vì volume thấp.

## 14. Rollback decision tree

```mermaid
flowchart TD
    I[Migration regression detected] --> S{Security invariant violated?}
    S -->|Yes| C[Stop rollout and contain]
    C --> R[Revoke/disable affected registration or route]
    R --> F[Fail closed and preserve evidence]
    S -->|No| D{AS dependency unavailable?}
    D -->|Yes| A[Pause expansion, use approved fresh cache only]
    A --> X{Cache valid within exp/revoke budget?}
    X -->|No| F
    X -->|Yes| W[Maintain restricted traffic, monitor]
    D -->|No| P{Application/config regression?}
    P -->|Yes| B[Rollback RS release/config]
    P -->|No| Q[Fix forward under controlled canary]
    B --> T[Verify token-format compatibility]
    T --> V[Run positive and negative rollback tests]
    V --> E[Resume only after gates pass]
```

“Use approved fresh cache” chỉ khi cache policy cho phép; không phải lệnh mặc định mở degraded access.

## 15. Phân loại quyết định: stop, rollback, roll forward, revoke

| Tình huống | Quyết định có thể phù hợp | Lý do |
| --- | --- | --- |
| RS vNext bug, AS bình thường, old RS hỗ trợ cả hai token | Rollback RS | Giữ token compatibility |
| AS outage, cache miss/expired | Fail closed, AS incident | Không thể xác minh token mới |
| AS caller secret sai | Fix credential/config hoặc rollback registration | Token user chưa được chứng minh invalid |
| Wrong audience/cross-tenant ALLOW | Stop/contain, revoke affected grants nếu cần | Security boundary bị phá |
| New opaque tokens không tương thích old RS | Giữ dual RS hoặc re-issue/re-auth | Không deploy old JWT-only binary mù quáng |
| New cache schema lỗi | Rollback cache schema/code theo compatibility plan | Tránh đọc sai projection |
| Database migration không backward-compatible | Roll forward repair hoặc staged rollback | Data loss/schema mismatch |
| Client rollout chưa đủ | Giữ overlap và tiếp tục controlled migration | Tránh lockout |

Không phải mọi incident đều giải quyết bằng rollback. Một số thay đổi đã tạo side effects không thể đảo ngược bằng cách deploy code cũ.

## 16. Expand/contract cho schema và configuration

Nếu migration thêm cột/field token metadata, cache schema, issuer registration hoặc event fields:

1. **Expand:** thêm schema/fields tương thích với code cũ.
2. Deploy code có thể đọc format cũ và mới.
3. Bắt đầu ghi format mới có version.
4. Backfill/reconcile nếu cần.
5. Chuyển traffic theo canary.
6. Chờ overlap và kiểm không còn reader cũ.
7. **Contract:** chỉ xóa fields cũ sau khi rollback window kết thúc.

Không chạy destructive migration trước khi biết binary cũ có thể khởi động và đọc database mới không. Không xóa JWKS/issuer config cũ trong khi old RS pods vẫn cần nó.

## 17. Backward-compatible config và versioning

Một cấu hình custom có thể biểu diễn:

```yaml
app:
  security:
    token-validation:
      mode: dual
      jwt:
        enabled: true
        issuer: https://legacy-as.example.test
        jwk-set-uri: https://legacy-as.example.test/jwks
        audience: https://api.example.test/orders
      opaque:
        enabled: true
        registration: orders-rs-v2
        introspection-uri: https://as.example.test/oauth/introspect
```

Đây là **custom application config**, không phải Spring Boot property chuẩn. Cần validate startup: nếu mode dual thì cả registrations phải đầy đủ; nếu opaque thì introspection endpoint/caller credentials phải có; unknown mode phải fail startup.

Tránh config kiểu fallbackToJwt mà không ràng buộc issuer/audience. Tránh tự suy URL từ issuer chưa tin cậy.

## 18. Routing JWT và opaque token không được dựa vào untrusted input

Có một số cách tổ chức compatibility:

- Tách endpoint/host/route theo resource registration.
- Dùng trusted client/resource registration để xác định expected token profile.
- Dùng issuer allowlist và một resolver chỉ chọn validator đã cấu hình.
- Nếu dùng cấu trúc token như ba đoạn JWT để chọn nhánh parser, nó chỉ là **routing hint**, không phải bằng chứng token hợp lệ.

Một JWT-shaped string vẫn có thể giả mạo. Một opaque token cũng có thể chứa dấu chấm. Do đó:
- JWT branch luôn xác minh signature, issuer, audience, thời hạn và claims.
- Opaque branch luôn gọi đúng introspection registration hoặc dùng verified cache.
- JWT validation failure không tự động chuyển sang arbitrary introspection endpoint.
- Unknown/ambiguous format phải deny.
- Không lấy issuer/key ID/URL/tenant từ token chưa xác minh làm network destination.
- Không để client gửi token-format hoặc issuer header để tự nâng trust.

## 19. Spring Security: cấu hình hai validator độc lập

Ở mức kiến trúc, dual-compatible RS có hai authentication paths:

```text
JWT:
  JwtDecoder
    -> signature/key validation
    -> issuer/audience/time validators
    -> JwtAuthenticationProvider

Opaque:
  OpaqueTokenIntrospector
    -> AS introspection
    -> active/audience/profile validation
    -> OpaqueTokenAuthenticationProvider
```

Cả hai nhánh sau authentication cần đưa về **common authorization policy**: scope naming/mapping nhất quán, tenant membership, owner/ACL và principal type. Đừng để JWT branch có authority `SCOPE_orders:read` nhưng opaque branch map authority khác dẫn tới behavior không nhất quán.

Không phải chỉ có một property Spring Boot để tự động biến một RS JWT-only thành dual-format. Phải cấu hình SecurityFilterChain/AuthenticationManagerResolver hoặc các routes riêng theo Spring Security version.

## 20. Chọn manager bằng trusted registration

Ví dụ khái niệm với Servlet API:

```java
final class TokenManagerResolver
        implements AuthenticationManagerResolver<HttpServletRequest> {

    private final Map<String, AuthenticationManager> managers;

    TokenManagerResolver(Map<String, AuthenticationManager> managers) {
        this.managers = Map.copyOf(managers);
    }

    @Override
    public AuthenticationManager resolve(HttpServletRequest request) {
        String registration = trustedRouteRegistration(request);
        AuthenticationManager manager = managers.get(registration);

        if (manager == null) {
            throw new AuthenticationServiceException(
                "No trusted token registration for route");
        }
        return manager;
    }

    private String trustedRouteRegistration(HttpServletRequest request) {
        // Resolve from canonical host/path and server-side allowlist.
        // Do not trust arbitrary client issuer/format headers.
        throw new UnsupportedOperationException("Implement route mapping");
    }
}
```

Đây là skeleton; `trustedRouteRegistration` phải triển khai theo routing của ứng dụng. Một path/header client chọn chỉ là **resource selector**, vẫn phải kiểm token có quyền cho resource đó.

Nếu cùng endpoint nhận cả JWT và opaque token, cần một deterministic classifier chỉ chọn manager đã cấu hình, có strict unknown handling. Test token A tại route B, unknown issuer, JWT-shaped opaque string và malformed token.

## 21. Không để rollback route bypass SecurityFilterChain

Khi thêm route cũ/mới hoặc host alias:

- Kiểm `securityMatcher` và thứ tự `@Order`.
- Kiểm mọi route đều đi qua một security chain.
- Có deny-all fallback chain nếu kiến trúc yêu cầu.
- Không để path version mới rơi ra ngoài chain.
- Kiểm encoded path, trailing slash, forwarded host và reverse proxy rewrites.
- Kiểm actuator/internal routes riêng.
- Test route cũ và route mới trong quá trình rollback.
- Không thêm `permitAll()` tạm để giữ health/traffic.

Rollback route phải đưa request về **validator tương ứng**, không bypass authentication.

## 22. Chuyển AS issuance về format cũ: cần policy rõ

Nếu AS cho phép JWT và opaque issuance, rollback có thể:

1. Pause cấp opaque token cho client/resource registration đã migrate.
2. Khôi phục issuance policy JWT đã được kiểm thử.
3. Giữ RS dual-compatible trong overlap.
4. Cho client lấy JWT mới bằng refresh/authorization flow hợp lệ.
5. Giữ opaque introspection còn hoạt động cho token opaque chưa hết hạn nếu policy cho phép.
6. Theo dõi token issuance format, client versions và audience.
7. Chỉ revoke opaque tokens theo incident policy, không revoke hàng loạt tùy tiện.
8. Kết thúc overlap sau khi token opaque cũ hết hạn/revoked và client inventory xác nhận.

AS issuance rollback **không xóa token đã phát** khỏi tay client. Token lifetime/revocation và RS compatibility vẫn cần xử lý.

## 23. Client refresh/re-authentication contract

Client cần biết cách xử lý khi token format/policy đổi:

- Access token không dùng được không có nghĩa refresh token cũng invalid.
- AS caller credential giữa RS và AS không liên quan đến user refresh token.
- HTTP 401 với error `invalid_token` có thể yêu cầu client refresh/re-auth theo OAuth client behavior.
- AS timeout/503 không nên bị biến thành invalid token để client refresh đồng loạt.
- Refresh token rotation/reuse detection phải tiếp tục đúng.
- Client phải gửi token đúng resource/audience.
- Không gửi đồng thời nhiều token format vào một request trừ khi API contract quy định.
- Client cache token phải có expiry/refresh jitter để tránh refresh storm.
- Mobile/background clients cần version/registration inventory.

Không tự retry mọi 401 vô hạn; có bounded refresh attempt và backoff theo client SDK policy.

## 24. Rollback AS config và token registry

AS configuration có thể bao gồm:
- Client registrations và allowed grant types.
- Access token format per client/resource.
- Audience/resource indicators.
- Scope mapping/consent.
- Token lifetime/refresh lifetime.
- Introspection endpoint permissions.
- Revocation and session policies.
- Signing key/JWKS metadata.
- Client authentication method.
- Tenant/issuer registration.

Trước khi thay đổi, export/record config version qua quy trình được bảo vệ; không export secrets vào ticket/log. Rollback config cần diff rõ và approval owner.

Không rollback toàn bộ AS config từ snapshot cũ nếu nó sẽ **khôi phục client secret cũ, bật grant bị disable, bỏ revoke hoặc mở audience quá rộng**.

## 25. JWKS và signing-key rotation khi quay lại JWT

Nếu quay lại JWT validation:
- RS cần trust issuer/JWKS URI đúng.
- Key ID và key rotation policy phải tương thích.
- Public key cũ chỉ giữ trong thời gian overlap hợp lý.
- Không rollback private signing key về bản cũ nếu key đó đã compromise.
- Không xóa JWKS cache/key material mà RS version cũ còn cần.
- Unknown key ID phải refresh JWKS theo bounded behavior; không retry vô hạn.
- Signature algorithm allowlist rõ, không chấp nhận `none`/algorithm confusion.
- Kiểm issuer, audience, `exp`, `nbf` và token-use profile.
- Nếu key compromised, security incident/revoke/deny policy ưu tiên hơn rollback availability.

**Rollback JWT validation không có nghĩa rollback key security state.** Một key bị compromise phải tiếp tục bị loại bỏ.

## 26. Introspection client credentials và rotation

Opaque introspection phụ thuộc credentials của RS khi gọi AS. Trong rollback:
- Giữ đúng caller registration cho từng resource server.
- Secret mới phải được mount ở mọi pods trước khi chuyển traffic.
- Nếu AS hỗ trợ overlap credentials, dùng dual-secret window theo policy.
- Không ghi Basic header hoặc secret vào logs/traces.
- Kiểm một pod cũ không tiếp tục dùng secret đã revoked.
- Rollback RS binary có thể cần API/secret format tương thích.
- AS HTTP 401 từ introspection endpoint là caller auth/config failure, không chứng minh end-user token invalid.
- Không tự fallback sang credentials global có quyền rộng.

Test credential rotation cùng rolling deploy và AS failover.

## 27. Cache rollback: không khôi phục positive entries cũ một cách mù quáng

Cache có thể chứa principal/authorities từ JWT branch, introspection projection từ AS caller cụ thể, `active:true` với `validatedAt` và `notAfter`, issuer/audience/tenant/policy version, revocation epoch/fence và serialization schema version.

Rollback cần quyết định:
1. Cache schema version cũ đọc được entry mới không?
2. Có thể đọc nhầm opaque principal thành JWT principal không?
3. Cache key có issuer/RS caller/resource context không?
4. Cache snapshot có stale entry sau revoke không?
5. `exp`/absolute `notAfter` có còn được kiểm?
6. Inflight introspection response cũ có thể ghi cache sau invalidation không?
7. Có cần namespace mới/clear scoped entries không?

Nếu không chứng minh được compatibility, **invalidate cache theo namespace có kiểm soát** và chấp nhận AS load tăng trong budget. Không restore snapshot cũ để tăng hit rate nếu nó có thể hồi sinh token revoked.

## 28. Database và event schema rollback

Nếu migration đã thêm metadata hoặc event fields:
- Dùng expand/contract thay destructive rename/drop trước overlap.
- Code cũ phải đọc schema mới trong rollback window.
- Event consumers phải chấp nhận versioned event schema theo contract.
- DLQ/replay không được gán nhầm issuer/tenant.
- Token family/session records không bị mất do rollback migration.
- Không xóa revoke/audit history khi rollback.
- Backfill phải idempotent và có reconciliation report.
- DB snapshot restore cần hiểu nó có thể làm **state cũ sống lại**.
- Nếu restore data làm token revoked trở lại active, đó là security incident.

Data rollback khác application rollback; đôi khi roll-forward repair an toàn hơn restore snapshot.

## 29. Gateway, proxy và downstream propagation

Gateway có thể strip/overwrite Authorization header, route tới RS v1/v2 theo canary, thay Host/X-Forwarded-Host, cache responses, retry request hoặc chuyển identity header xuống downstream.

Rollback phải kiểm:
- Bearer header được chuyển đúng, không log.
- Không forward token tới arbitrary host.
- JWT/opaque route tới RS có validator tương ứng.
- Downstream audience/identity trust vẫn đúng.
- Retry không duplicate non-idempotent business operations.
- Cache/CDN không reuse response giữa users/tenants.
- Gateway không tự tuyên bố authenticated chỉ từ header client gửi.
- Public WWW-Authenticate/401/403/503 contract không bị thay đổi ngoài ý muốn.

Một gateway config rollback có thể đưa traffic tới RS cũ không hỗ trợ opaque; kiểm compatibility trước khi chuyển.

## 30. Multi-region và mixed-fleet rollback

Trong rolling deployment, fleet có thể gồm RS-v1, RS-v2, RS-v3. Token format mới có thể được route tới pod cũ do load balancer.

Trước khi mở opaque issuance:
- Tất cả target pods phải dual-compatible hoặc traffic được route theo registration.
- Gateway/load balancer không phân phối opaque token tới JWT-only pods.
- Cache namespaces/version tương thích.
- AS registrations và secrets đã có ở mọi region.
- Clock skew và token expiry policy đồng nhất.
- Failover region có image/config/keys/introspection access tương ứng.
- Autoscaling template không khởi động image/config cũ ngoài dự kiến.

Sau rollback:
- Drain pods không tương thích.
- Verify fleet image/config hash.
- Verify issuer registration per region.
- Test failover khi chỉ một region nhận traffic.
- Không xóa validator cũ trước khi mọi pods và jobs đã migrate.

## 31. Runbook rollback theo thứ tự an toàn

Một quy trình có thể dùng trong production:

1. **Declare incident/change freeze:** ghi version, region, issuer registrations, thời điểm và phạm vi ảnh hưởng.
2. **Pause migration expansion:** không mở thêm clients/tenants nhận opaque token.
3. **Classify failure:** RS binary/config, AS issuance/introspection, caller credentials, cache, schema, gateway hay authorization policy.
4. **Check security invariants:** wrong audience, tenant leakage, expired/revoked acceptance có xảy ra không?
5. **Choose target state:** rollback RS, rollback issuance, fix forward, revoke registration hay fail closed.
6. **Check compatibility matrix:** token đang tồn tại có được target RS xác minh không?
7. **Protect AS/RS trust:** xác minh endpoint, issuer, audience, credentials, JWKS/key status.
8. **Apply one controlled change:** tránh cùng lúc rollback binary, AS policy, DB và cache khiến khó xác định tác động.
9. **Drain/route traffic:** không để opaque tokens tới JWT-only pods.
10. **Handle clients:** re-issue/re-auth theo contract nếu cần; không yêu cầu refresh vì AS caller 401.
11. **Handle cache/data:** scoped invalidate nếu cần; không restore stale snapshot.
12. **Run positive/negative smoke tests:** JWT path, opaque path, wrong audience, revoked/expired, tenant mismatch, AS outage.
13. **Canary and observe:** 401/403/5xx, AS attempts, p99, cache age, revoke visibility.
14. **Expand only after gates pass:** ghi approval và evidence.
15. **Post-incident:** update runbook, rollback tests, compatibility window và owner.

Không chạy mọi bước như một script mù; mỗi thay đổi phải dựa vào failure mode và decision owner.

## 32. Rollback preflight: xác nhận target state có thể chạy

Trước khi deploy version cũ, kiểm:
- Binary/image có còn trong registry và digest đã xác minh.
- Config schema/feature flags của version cũ.
- Secret names/versions và quyền truy cập.
- JWT JWKS endpoint/key status nếu rollback về JWT.
- Opaque introspection endpoint/caller credentials nếu cần overlap.
- AS issuance policy và resource registrations.
- Database schema tương thích.
- Cache schema/namespace compatibility.
- Event consumers/queue schema compatibility.
- Gateway route/host configuration.
- HPA/auto-scaling template không khởi động image/config cũ ngoài dự kiến.
- Client behavior và token lifetime.
- Runbook/owner/approval và rollback time estimate.

Nếu thiếu dependency cần thiết, không gọi target đó là rollback-ready. Có thể cần **fix forward** hoặc giữ dual-compatible release.

## 33. Kịch bản A: RS vNext có bug nhưng AS vẫn khỏe

Giả định:
- RS-v2 dual-compatible đang nhận JWT và opaque.
- AS introspection hoạt động.
- Bug nằm ở controller/mapping mới.
- RS-v1 JWT-only không hiểu opaque.

Hành động:
1. Pause opaque issuance expansion.
2. Xác định có opaque tokens đã cấp chưa.
3. Không route toàn bộ traffic sang RS-v1 JWT-only.
4. Ưu tiên rollback tới **RS release trước nhưng vẫn dual-compatible**, nếu có.
5. Nếu chỉ RS-v1 tồn tại, giữ bridge/RS-v2 path cho opaque tokens hoặc re-issue JWT qua AS hợp lệ.
6. Kiểm routing theo token registration và audience.
7. Chỉ revoke opaque tokens khi incident/security policy yêu cầu.
8. Verify cả client cohorts đang giữ JWT và opaque.

Một binary “cũ hơn” không tự động là target an toàn hơn; **compatibility quan trọng hơn version number**.

## 34. Kịch bản B: AS introspection outage

Giả định:
- Opaque tokens đã được cấp.
- RS cache miss hoặc entry hết hạn.
- AS endpoint timeout/503.

Hành động:
1. Xác nhận AS dependency failure, không phải `active:false`.
2. Pause migration expansion và AS config changes.
3. Dùng cache entry chỉ khi đã xác minh, còn `notAfter`, `exp` và revoke budget.
4. Cache miss/expired phải fail closed.
5. Không chuyển opaque token sang JWT decoder.
6. Không tạo local principal từ `sub` hoặc claims client tự gửi.
7. Khôi phục AS capacity/route/caller credentials.
8. Sau recovery, verify introspection và revoke-to-deny.
9. Nếu chuyển lại JWT issuance, phải có AS/client flow và RS validator tương thích.
10. Theo dõi refresh storm do clients nhận sai 401/503 semantics.

AS outage không biến opaque token thành JWT và không cấp quyền cho RS offline.

## 35. Kịch bản C: phát hiện wrong audience hoặc cross-tenant ALLOW

Đây là security incident candidate:

1. Stop rollout ngay.
2. Disable affected resource/client registration hoặc route theo containment plan.
3. Giữ fail closed trên endpoint/tenant bị ảnh hưởng.
4. Preserve redacted logs/traces/config version; không dump bearer token.
5. Xác định token/issuer/audience/cache projection và data objects bị ảnh hưởng.
6. Revoke grants/tokens khi AS policy/incident lead quyết định.
7. Invalidate cache entries có thể mang projection sai, scoped và có kiểm soát.
8. Kiểm database, response caches, CDN, async events và downstream services.
9. Xác minh không có in-flight stale response ghi cache sau invalidation.
10. Run regression tests cho issuer/audience/tenant/owner.
11. Resume chỉ sau security owner approval.

Không chỉ rollback code rồi coi sự cố kết thúc; cần đánh giá data exposure và side effects.

## 36. Kịch bản D: token format mismatch sau AS issuance rollback

Giả định AS đã cấp opaque tokens trong 20 phút, sau đó issuance config quay lại JWT. Client vẫn giữ opaque token.

Kết quả có thể:
- JWT-only RS từ chối opaque token.
- Opaque introspection AS vẫn nhận token nếu token còn active và registration hợp lệ.
- Client refresh/re-auth có thể lấy JWT mới.
- Token cũ có thể vẫn hoạt động đến expiry/revoke.

Runbook:
1. Xác định client/resource registrations nhận opaque token.
2. Giữ RS dual-compatible cho tới khi token cũ hết hạn/revoked hoặc clients re-issue.
3. Không tắt introspection endpoint chỉ vì issuance đã rollback.
4. Client refresh qua flow hợp lệ, giữ refresh-token rotation/reuse checks.
5. Track old-format request count theo bounded cohort.
6. Khi không còn old-format traffic và overlap hết, disable validator cũ theo change approval.

**Issuance rollback và verifier rollback là hai bước riêng biệt.**

## 37. Revoke và rollback không có cùng nghĩa

- Rollback đưa code/config về trạng thái trước.
- Revoke làm token/grant/session không còn usable theo AS semantics.
- Expiration làm token hết hạn theo trusted `exp`/lifetime.
- Cache invalidation xóa cached copy.
- Client re-authentication cấp credential mới.

Không dùng rollback để “undo” revocation. Nếu AS đã revoke token vì compromise, quay config cũ không được phép làm token active lại. Nếu DB snapshot cũ chứa trạng thái active, phải có revocation tombstone/epoch/audit source đáng tin để không hồi sinh.

## 38. Refresh token và grant lifecycle trong rollback

Access token format migration không nhất thiết thay refresh token format. Cần kiểm:
- Refresh token có được giữ nguyên không?
- AS có rotate refresh token mỗi lần dùng không?
- Refresh token family/reuse detection có được lưu trong DB không?
- Client cũ có hiểu response mới không?
- Refresh token grant có cấp access token format nào sau rollback?
- Có thể cấp JWT cho đúng audience/resource không?
- Token exchange/delegation có bị thay đổi không?
- Session logout/revoke semantics có giống trước không?

Không reset refresh token database để làm client hoạt động lại. Không cho refresh token đã revoked/reused tiếp tục cấp access token.

## 39. Rollback không làm sống lại revoked grants

Ví dụ trạng thái:

```text
T0: access token T active
T1: T revoked after suspected compromise
T2: RS cache invalidated
T3: application release rolled back
T4: old cache snapshot restored with active=true
```

Nếu T4 làm RS chấp nhận T, rollback đã hồi sinh credential bị thu hồi.

Cần:
- Revocation source of truth độc lập với deployable cache.
- Monotonic generation/tombstone nếu architecture hỗ trợ.
- Cache restore không ghi đè revoke fence mới hơn.
- Inflight active response không ghi lại entry sau revoke.
- Reconciliation sau restore.
- Controlled revoked-token negative test sau mỗi rollback.

Không khôi phục cache snapshot từ trước incident nếu chưa đối chiếu revoke/audit state.

## 40. Clock, expiry và token lifetime khi rollback

Rollback có thể chạy binary với clock parsing khác hoặc cấu hình skew khác. Kiểm:
- exp được hiểu là NumericDate seconds theo token/AS contract.
- Clock skew leeway không tăng ngoài policy.
- Token không được chấp nhận sau expiry.
- Cache notAfter giữ nguyên absolute timestamp.
- L2→L1 không cấp TTL mới.
- JWKS cache max-age/unknown key behavior.
- AS/RS clock synchronization.
- Token lifetime policy của AS không bị tăng vô tình.
- Long-running request/session có behavior được tài liệu hóa.

Không tăng expiry hoặc clock skew để giảm số client phải re-auth trong rollback. Đó là thay đổi security policy.

## 41. Rollback phases: freeze, stabilize, switch, verify

Một rollback có thể chia thành các phases:

```mermaid
flowchart LR
    F[Freeze migration] --> S[Stabilize AS/RS]
    S --> C[Choose compatible target]
    C --> I[Change issuance or route]
    I --> V[Verify token paths]
    V --> O[Observe canary]
    O -->|Pass| R[Resume controlled traffic]
    O -->|Fail| H[Contain and fail closed]
```

**Freeze:** dừng mở rộng cohort/tenant, không thay đổi thêm issuer/scope/audience.

**Stabilize:** xác định AS, RS, gateway, cache và database đang ở trạng thái nào; giữ evidence đã redacted.

**Choose compatible target:** target RS phải hiểu mọi token còn có thể xuất hiện hoặc có re-issuance plan hợp lệ.

**Switch:** thay một control plane tại một thời điểm: route, issuance policy hoặc RS binary.

**Verify:** positive/negative tests trên cả hai formats, các vùng và clients đang hoạt động.

**Observe:** canary, p99, AS errors, token format distribution, revoked/expired rejection và tenant isolation.

Chỉ resume migration khi owner chấp nhận evidence. Không dùng “deployment healthy” thay kiểm token compatibility.

## 42. Ví dụ cấu hình routes riêng cho legacy JWT và opaque API

Nếu có thể thay API route, tách trust profiles giúp rollback dễ kiểm soát:

```java
@Bean
@Order(1)
SecurityFilterChain legacyJwtChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/legacy/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain opaqueApiChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/opaque/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth -> oauth.opaqueToken(Customizer.withDefaults()));
    return http.build();
}

@Bean
@Order(99)
SecurityFilterChain denyUnmatched(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth.anyRequest().denyAll());
    return http.build();
}
```

Đây là ví dụ Servlet/Spring Security, cần imports và configuration của JWT decoder/opaque introspector phù hợp version. `securityMatcher` chọn filter chain; `requestMatchers`/authorization rules áp dụng trong chain đã chọn. First matching chain wins.

Routes phải có authorization rules đầy đủ; `authenticated()` chỉ minh họa authentication boundary, không thay scope/tenant/owner rules. Deny fallback tránh route mới rơi khỏi security.

## 43. Ví dụ wiring hai AuthenticationManager theo profile

Khi cùng route cần dual-read, có thể tạo hai managers độc lập:

```java
AuthenticationManager jwtManager =
    new ProviderManager(jwtAuthenticationProvider);

AuthenticationManager opaqueManager =
    new ProviderManager(opaqueTokenAuthenticationProvider);

Map<String, AuthenticationManager> managers = Map.of(
    "legacy-jwt-registration", jwtManager,
    "opaque-orders-registration", opaqueManager
);
```

Sau đó `AuthenticationManagerResolver<HttpServletRequest>` chọn **một registration đã được server cấu hình tin cậy**. Skeleton ở mục trước cho thấy route mapping; implementation phải canonicalize host/path và reject unknown.

Không chọn opaque manager bằng URL introspection lấy trực tiếp từ header client. Không fallback sang manager khác khi validation thất bại. Không coi việc chọn đúng manager là bằng chứng token thuộc tenant/resource đó.

## 44. Common authorization policy sau dual authentication

| Fact | JWT branch | Opaque branch | Common policy |
| --- | --- | --- | --- |
| Issuer | Verified JWT iss | Trusted AS registration/response | Issuer allowlist |
| Subject | Verified sub | Introspection sub | Stable principal mapping |
| Audience | JWT aud validator | Introspection aud validator | Exact resource match |
| Scope | Claim mapper | Introspection scope mapper | Same authority names |
| Expiry | JWT exp/nbf | AS exp/cache hard bound | No expired access |
| Tenant | Trusted claim/profile | AS extension/membership | Membership + owner/ACL |
| Sender binding | cnf + proof | cnf + proof | Verify every request |

Không giả định JWT và opaque có cùng attribute schema. Cần explicit mapper, schema validation và negative tests cho missing/wrong-type claims.

## 45. MockMvc rollback tests và giới hạn của opaqueToken helper

`SecurityMockMvcRequestPostProcessors.opaqueToken()` tạo một authentication principal trong test context. Nó hữu ích để kiểm tra **authorization sau authentication** như scope, method security và controller access.

Nó **không** chứng minh:
- Bearer token thật được trích từ HTTP header.
- AS introspection endpoint được gọi.
- Client credentials giữa RS và AS đúng.
- AS active:false, timeout hoặc 503 được xử lý.
- Cache/issuer routing hoạt động.
- JWT decoder hoặc opaque introspector được chọn đúng trên wire.

Với network contract, gửi raw `Authorization: Bearer ...` qua Spring Security filter và dùng AS HTTP stub/WireMock. Giữ riêng các test cho JWT local validation và opaque remote introspection.

## 46. Rollback integration test với AS HTTP stub

Một test plan nên có:

1. AS test stub cho JWT registration và opaque introspection registration.
2. Raw JWT fixture được ký bằng test private key, public key/JWKS fixture.
3. Raw opaque fixture được AS stub nhận biết.
4. Opaque introspection trả `active:true` cho đúng caller/audience.
5. Opaque introspection trả `active:false` cho revoked/unknown token.
6. AS caller 401/503/timeout cases.
7. Wrong issuer/audience/scope/tenant cases.
8. Rollback route tới old/new RS version.
9. Client refresh/re-issue behavior.
10. Cache hit/miss/expiry/revocation race.
11. No protected data/side effects on all negative cases.
12. No raw token or secret in logs/traces.

Đừng dùng một stub catch-all `active:true`; nó có thể che route sai hoặc cache projection bị trộn.

## 47. Rollback compatibility test matrix

| Token hiện có | Target RS | AS state | Kết quả bắt buộc |
| --- | --- | --- | --- |
| JWT hợp lệ | JWT-only | JWKS healthy | ALLOW sau JWT policy |
| JWT hết hạn | JWT-only | Healthy | DENY |
| JWT sai issuer/audience | JWT-only | Healthy | DENY |
| Opaque active | Opaque-capable | Introspection active | ALLOW sau scope/ACL |
| Opaque revoked | Opaque-capable | Active false | DENY |
| Opaque active | JWT-only | AS healthy | Không parse như JWT; DENY hoặc route bridge |
| Opaque active | Dual-compatible | Correct AS caller | ALLOW theo opaque policy |
| Opaque token | Opaque RS | AS unavailable, no fresh cache | Fail closed |
| JWT cũ | Dual-compatible | JWKS key trusted | ALLOW nếu overlap policy còn hiệu lực |
| JWT key compromised | Any RS | Key revoked | DENY |
| Token wrong audience | Any RS | Active true | DENY |
| Token tenant A | Tenant B route | Active true | DENY unless explicit membership/policy allows |
| Expired cached opaque | Opaque RS | AS unavailable | DENY |
| Revoked token after cache restore | Opaque RS | Revoke fence newer | DENY |

Matrix phải mở rộng theo client registration, region, audience và tenant model. Không chỉ kiểm HTTP status; assert principal, authorities, DB reads/writes, event side effects và cache behavior.

## 48. Canary rollback verification

Trước khi mở toàn traffic:
- Gửi synthetic JWT hợp lệ qua legacy path.
- Gửi synthetic opaque hợp lệ qua opaque path.
- Gửi opaque token tới JWT-only route và xác nhận deny.
- Gửi JWT tới opaque-only route và xác nhận policy mong đợi.
- Test wrong audience, wrong issuer, insufficient scope.
- Test expired/revoked token.
- Test AS 401/503/timeout.
- Test cache cold/warm/expired.
- Test tenant A token tại B.
- Test client refresh/re-issue.
- Kiểm WWW-Authenticate, public status contract và không có protected side effects.
- Verify AS caller registration/secret version.
- Verify tất cả pods/regions có cùng config/feature flags.

Canary pass khi positive path thành công và toàn bộ negative gates vẫn deny; không chỉ dựa vào 2xx rate.

## 49. Rollback observation window

Sau rollback, quan sát đủ lâu để bao phủ:
- Token refresh cadence.
- Access-token max lifetime.
- Batch job schedule.
- Mobile/background client reconnect.
- AS key/credential cache refresh.
- Cache TTL và revocation propagation.
- Scheduled tasks và long-lived connections.
- Multi-region failover behavior.

Một giờ không có 401 chưa chứng minh compatibility nếu batch jobs chạy hàng đêm. Định nghĩa observation window theo **longest relevant client/token lifecycle**, có synthetic tests cho client không xuất hiện thường xuyên.

## 50. Rollback communication và audit trail

Change/incident record nên ghi:
- Incident/change ID, start/end time, severity.
- Source/target RS image digest.
- Config/feature flag versions.
- AS issuer/resource/caller registration aliases.
- Token format issuance policy trước/sau.
- Client cohorts/regions affected.
- Cache namespace/schema changes.
- DB/event schema changes.
- Decision owner và approvals.
- Tests executed, results và residual risk.
- Revocation/re-issuance action.
- Rollback completion/observation owner.

Không ghi raw token, refresh token, client secret, private key hoặc toàn bộ introspection response vào ticket. Audit trail phải đủ để tái dựng quyết định mà không biến incident record thành kho credential.

## 51. Những rollback anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| Deploy JWT-only binary ngay sau khi AS cấp opaque | Token mới không được verifier cũ hiểu | Dual-compatible bridge hoặc re-issue hợp lệ |
| JWT decode failure thì introspect arbitrary URL | SSRF/token exfiltration, confusion | Trusted registration allowlist |
| AS outage thì tạo principal từ request claims | Client tự khai identity/authority | Fail closed |
| Rollback config snapshot cũ toàn bộ | Có thể khôi phục secret/grant/key đã revoke | Diff và restore từng setting được duyệt |
| Restore cache snapshot cũ | Hồi sinh revoked/expired token | Scoped invalidate và reconcile revoke state |
| Tắt introspection endpoint ngay khi rollback issuance | Token opaque đang tồn tại vẫn cần verify | Giữ endpoint trong overlap |
| Xóa JWKS cũ ngay khi opaque rollout | RS rollback có thể cần key cũ | Giữ public-key overlap theo policy |
| Mở `permitAll` để health check xanh | Bypass authentication | Health route riêng và deny fallback |
| Gắn `active:true` cho mọi AS lỗi | Fail open | Classify dependency error |
| Revoke toàn bộ token không đánh giá impact | Lockout diện rộng | Revoke scoped theo incident decision |
| Rollback DB bằng snapshot cũ không giữ revoke tombstone | Credential bị thu hồi có thể sống lại | Reconciliation/monotonic revoke state |
| Chỉ kiểm 2xx sau rollback | Không phát hiện wrong audience/tenant | Positive + negative security tests |

Một rollback tốt có thể làm availability giảm trong thời gian ngắn; nó không được làm yếu security invariants để che incident.

## 52. Emergency kill switch phải có semantics rõ

Một feature flag có thể điều khiển:
- Tạm dừng issuance opaque cho registration/cohort.
- Ngừng mở rộng traffic.
- Chuyển route sang validator khác đã được allowlist.
- Disable một registration bị compromised.
- Bật deny-only mode cho một resource/tenant.
- Tạm dừng cache reads hoặc dùng cache chỉ trong freshness budget.

Nhưng kill switch phải định nghĩa:
- Ai được phép thay đổi?
- Cần approval nào?
- Flag lưu ở đâu, version/audit thế nào?
- Có propagation delay bao lâu?
- Pod cũ có tiếp tục dùng flag cache không?
- Khi config service down, default là gì?
- Có thể revert flag về trạng thái mở quyền ngoài ý muốn không?
- Test race giữa in-flight request và flag update ra sao?

**Default cho security-sensitive unknown state là deny.** Kill switch không được dùng để tạo principal, mở audience hoặc tắt tenant checks.

## 53. Database restore và event replay sau rollback

Nếu cần restore database hoặc replay events:
1. Xác định snapshot timestamp và mọi revoke/disable events sau timestamp đó.
2. Giữ revocation ledger/tombstone ở nguồn có thể đối chiếu.
3. Reapply state transitions theo thứ tự và idempotency key.
4. Không replay event cũ làm registration disabled thành enabled.
5. Kiểm token family, refresh-token rotation và reuse-detection state.
6. Reconcile AS authoritative state với local mirror.
7. Invalidate cache entries có generation/version cũ.
8. Kiểm DLQ events có tenant/issuer provenance.
9. Chạy revoked-token và disabled-client negative tests.
10. Ghi audit về data loss window/residual risk.

Nếu không thể chứng minh snapshot/replay không hồi sinh credential, không restore vào production như một thao tác rollback bình thường. Có thể cần roll-forward repair hoặc rebuild state từ authoritative source.

## 54. Những metric cần xem trong rollback

| Metric/signal | Điều cần xác nhận |
| --- | --- |
| Token format requests by bounded cohort | Còn JWT/opaque clients nào đang hoạt động |
| Authentication accepted/inactive/error | Phân biệt token outcome và dependency failure |
| AS HTTP attempts/status/latency | AS caller/endpoint có khỏe không |
| JWT decoder/JWKS failures | Key, issuer, audience hoặc algorithm mismatch |
| Cache hit/age/expired/stale rejects | Không reuse cache sai hoặc quá hạn |
| Revocation visibility lag | Rollback không làm revoke chậm hơn policy |
| 401/403/429/5xx by route | API behavior có đúng contract |
| Cross-tenant/wrong-audience canaries | Không có unauthorized success |
| Client refresh/re-auth rate | Không có refresh storm |
| DB/cache/event consumer lag | State sau rollback đã hội tụ |
| Fleet image/config hash | Không còn pods lệch version |
| Gateway routing distribution | Không gửi opaque token vào JWT-only RS |

Metrics nên có bounded labels; drill-down chi tiết dùng restricted logs/traces. Không ghi raw access/refresh token.

## 55. Xác minh sau rollback: không chỉ kiểm health endpoint

Checklist verification theo thứ tự:

1. Tất cả RS pods chạy image digest mục tiêu.
2. Config/feature flags/issuer registrations thống nhất.
3. AS issuance policy đúng target state.
4. Introspection/JWKS endpoints và credentials hoạt động theo profile.
5. Synthetic JWT/opaque positive tests pass.
6. Wrong issuer/audience/scope/tenant tests deny.
7. Expired/revoked token tests deny.
8. AS outage + expired cache tests fail closed.
9. Cache namespace/TTL/revoke fence đúng.
10. DB/event consumers đã reconcile.
11. Gateway routes và Bearer propagation đúng.
12. Client refresh/re-auth behavior ổn định.
13. 401/403/5xx, p99 và AS attempts trở về baseline.
14. No protected side effects trong negative tests.
15. Security owner và service owner chấp nhận residual risk.

Readiness green chỉ chứng minh process có thể nhận traffic theo probe. Nó không chứng minh token formats và revocation semantics đã tương thích.

## 56. Ma trận 48 tình huống kiểm thử rollback

| # | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| 1 | JWT hợp lệ | Allow theo signature/issuer/audience |
| 2 | JWT hết hạn | Deny |
| 3 | JWT sai signature | Deny |
| 4 | JWT sai issuer | Deny |
| 5 | JWT sai audience | Deny |
| 6 | JWT dùng algorithm không allowlist | Deny |
| 7 | JWT key compromised nhưng JWKS cache còn key | Deny theo key-revocation policy |
| 8 | Opaque active tới opaque RS | Introspect và authorize |
| 9 | Opaque inactive | Deny, không retry như AS outage |
| 10 | Opaque tới JWT-only RS | Không parse thành JWT |
| 11 | JWT tới opaque-only RS | Theo explicit compatibility policy, không fallback mù |
| 12 | Unknown token format | Deny |
| 13 | JWT-shaped opaque string | Không tin cấu trúc để authenticate |
| 14 | Client gửi arbitrary issuer URL | Không tạo introspection URL |
| 15 | Dual-compatible RS nhận JWT | Đúng JWT validator |
| 16 | Dual-compatible RS nhận opaque | Đúng AS registration |
| 17 | JWT validation fail | Không tự gọi arbitrary AS |
| 18 | AS caller credential sai | Dependency/config error, no principal |
| 19 | AS timeout, no fresh cache | Fail closed |
| 20 | AS 503, cache expired | Fail closed |
| 21 | AS active:true, wrong audience | Deny |
| 22 | AS active:true, insufficient scope | Deny |
| 23 | Tenant A token gọi B route | Deny theo tenant policy |
| 24 | Owner ACL sai | Deny, no data/side effects |
| 25 | Opaque token đã cấp trước issuance rollback | Vẫn có verifier compatible trong overlap |
| 26 | Client refresh sau issuance rollback | Cấp format theo policy mới |
| 27 | Refresh token revoked/reused | Không cấp access token mới |
| 28 | Opaque token revoked trước rollback | Vẫn inactive sau rollback |
| 29 | Cache snapshot cũ có active:true | Revoke fence ngăn hồi sinh |
| 30 | Cache L2 copy lên L1 | Giữ absolute notAfter |
| 31 | Cache entry quá exp | Reject |
| 32 | Inflight active response sau revoke | Không ghi cache stale |
| 33 | JWKS key rotation trong overlap | Old/new key theo approved window |
| 34 | Signing key compromised | Không rollback trust về key compromise |
| 35 | AS client secret rotated | Mọi pods dùng registration đúng |
| 36 | Mixed RS versions sau rollout | Token chỉ route tới compatible verifier |
| 37 | Autoscaling khởi động old image | Deployment gate phát hiện |
| 38 | Gateway route rollback | Không bypass filter chain |
| 39 | Encoded/trailing-slash path | Không rơi khỏi security chain |
| 40 | AS outage liveness probe | Không restart storm |
| 41 | DB snapshot restore | Revoke/audit state được reconcile |
| 42 | Event replay out of order | Không re-enable disabled registration |
| 43 | DLQ replay tenant mismatch | Reject/quarantine |
| 44 | Client SDK nhận AS 503 | Không refresh storm |
| 45 | Mobile client offline lâu | Overlap policy được giữ đúng |
| 46 | Batch job chạy sau overlap | Old-format traffic được phát hiện/deny theo policy |
| 47 | Rollback canary negative tests | Không unauthorized success |
| 48 | Full rollback verification | Metrics, client behavior, revocation và security gates đều pass |

Mỗi test cần oracle phù hợp: Spring Security filter integration, AS HTTP stub, JWKS test server, Redis/DB integration, gateway E2E hoặc synthetic client. Không thay mọi negative case bằng một assertion 401 chung nếu nguyên nhân thực tế là route/CSRF chặn trước validator.

## 57. Checklist production rollback readiness

### Token/AS compatibility
- [ ] Có compatibility matrix theo RS version, token format, issuer, audience và client registration.
- [ ] Đã biết AS có introspect JWT cũ hay không; không giả định.
- [ ] Dual-read dùng validator riêng, trusted routing và unknown-deny.
- [ ] Opaque tokens đang tồn tại có đường verify trong rollback window.
- [ ] AS issuance rollback và verifier rollback được tách biệt.
- [ ] Overlap window dựa trên token lifetime và client lifecycle.
- [ ] Refresh/re-issue flow có contract rõ.
- [ ] JWKS/public key overlap không rollback key compromised.
- [ ] AS introspection caller credentials có owner/rotation plan.

### Cache/data/runtime
- [ ] Cache schema/version/key context tương thích.
- [ ] Cache positive entry có exp/notAfter hard bound.
- [ ] Revocation tombstone/fence không bị snapshot cũ ghi đè.
- [ ] DB/event schema dùng expand/contract.
- [ ] DB restore/replay có reconciliation.
- [ ] Mixed-fleet routing không gửi token sai verifier.
- [ ] Autoscaling templates/config versions đồng nhất.
- [ ] Gateway/downstream identity propagation được kiểm.
- [ ] Rollback không bật permit-all hoặc default principal.

### Incident/verification
- [ ] Có rollback trigger và decision owner.
- [ ] Có runbook stop/freeze/contain/switch/verify.
- [ ] Có positive và negative token tests.
- [ ] Có AS unavailable, revoked/expired, wrong audience/tenant tests.
- [ ] Có canary, observation window và rollback deadline.
- [ ] Có dashboard cho token format, AS errors, cache age, revoke lag.
- [ ] Logs/traces redacted, không có bearer/refresh token/secrets.
- [ ] Có client inventory cho mobile, batch và service-to-service.
- [ ] Security owner duyệt residual risk trước resume.

## 58. Câu hỏi tự kiểm tra

**1. Vì sao rollback binary cũ có thể làm opaque clients nhận 401?**  
Vì JWT-only verifier không thể xác minh opaque token bằng local JWT signature validation.

**2. AS issuance rollback có thu hồi token đã phát không?**  
Không. Token cũ vẫn có thể usable đến expiry/revocation theo AS semantics.

**3. Dual validation có nghĩa là thử JWT, lỗi rồi introspect bất kỳ token không?**  
Không. Hai validator riêng, routing theo trusted registration; unknown/ambiguous phải deny.

**4. Opaque token có thể convert thành JWT tại RS không?**  
Không. RS không phải AS và không có quyền tự phát hành lại grant/token.

**5. Vì sao phải giữ introspection endpoint trong overlap?**  
Để RS tương thích vẫn xác minh opaque tokens đã phát và còn hiệu lực.

**6. Có thể tắt JWT validator ngay sau khi AS bắt đầu cấp opaque không?**  
Chỉ khi client/token inventory và overlap policy chứng minh không còn JWT cần hỗ trợ.

**7. AS HTTP 401 trên introspection chứng minh điều gì?**  
Thường là RS caller credential/config failure, chưa chứng minh user token invalid.

**8. AS timeout có nên tạo principal từ sub trong request không?**  
Không. Fail closed khi không có verified fresh state.

**9. Rollback có được khôi phục private signing key đã compromised không?**  
Không. Key compromise/revocation state phải tiếp tục được tôn trọng.

**10. Vì sao cache snapshot cũ nguy hiểm?**  
Nó có thể chứa active state trước revocation và làm token revoked sống lại.

**11. Rollback DB có thể gây lỗi bảo mật gì?**  
Mất revoke tombstone, refresh-token reuse state hoặc re-enable client/registration.

**12. Vì sao cần dual-compatible bridge RS?**  
Để xử lý token formats đã tồn tại trong khi binary/issuance policy được rollback.

**13. Feature flag rollback có nên default allow nếu config service down?**  
Không. Security-sensitive unknown state phải deny.

**14. opaqueToken() MockMvc helper chứng minh điều gì?**  
Authorization sau authentication với principal giả; không chứng minh HTTP introspection thật.

**15. Overlap window dựa trên điều gì?**  
Access-token lifetime, refresh cadence, client offline/batch lifecycle, clock skew và rollback window.

**16. Khi phát hiện wrong audience/cross-tenant ALLOW, làm gì?**  
Stop/contain, fail closed, preserve evidence, assess impact, revoke/invalidate theo policy và chỉ resume sau security approval.

**17. Có nên revoke tất cả opaque tokens trong mọi rollback?**  
Không. Revoke phải dựa incident/security policy; tránh lockout diện rộng không cần thiết.

**18. Làm sao xác nhận rollback đã hoàn tất?**  
Image/config/AS state đồng nhất, positive/negative tests pass, client behavior ổn, revocation và metrics đạt.

**19. Khi nào roll forward an toàn hơn rollback?**  
Khi schema/state đã thay đổi không backward-compatible hoặc old binary không thể xử lý token đang tồn tại.

**20. Nguyên tắc cốt lõi?**  
**Rollback code, token issuance, verifier, cache và data là các control riêng. Chỉ chuyển trạng thái khi target vẫn hiểu mọi credential còn tồn tại và giữ nguyên issuer/audience/scope/tenant/revocation invariants.**

## 59. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response, active state, protected-resource caller context và cache considerations.
- [RFC 7662 `2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): POST form request và caller authentication.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active, scope, audience, expiry metadata.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): caching, expiration và revocation freshness.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoke access/refresh token semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer error semantics và WWW-Authenticate.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): current OAuth security guidance.
- [RFC 8707 — OAuth 2.0 Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html): resource-specific audience.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained access tokens and proofs.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): ID token semantics; do not confuse ID tokens with access tokens.
- [Spring Security — Servlet OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JwtDecoder, issuer/JWKS and validators.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector and introspection.
- [Spring Security — Multiple HttpSecurity / SecurityFilterChain](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): chain matching and ordering.
- [Spring Security — Multi-tenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): AuthenticationManagerResolver patterns.
- [Spring Security — MockMvc OAuth2 Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): opaqueToken test helper and scope.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): configuration and profiles.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default and object-level checks.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): credential/PII redaction.
- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): staged rollout and comparison.
- [Google SRE Workbook — Rollbacks](https://sre.google/workbook/rollbacks/): release rollback planning and safety.

> **Ghi nhớ:** **Rollback migration không phải chỉ deploy lại image cũ.** Khi chuyển JWT sang opaque, token đã phát hành có thể tiếp tục tồn tại sau khi AS đổi issuance policy; RS cũ có thể không hiểu token mới. Hãy chuẩn bị dual-compatible verifier/bridge, overlap window, client re-issuance và compatibility matrix trước rollout. Tách rollback binary, AS issuance, JWKS/credentials, cache và database; giữ revoke/expiry/issuer/audience/scope/tenant invariants. Khi AS unavailable và không có verified fresh cache, fail closed. Khi phát hiện wrong audience, cross-tenant hoặc revoked token được ALLOW, stop/contain và xử lý như security incident. **Chỉ kết thúc rollback khi positive và negative tests, client cohorts, mixed fleet, cache/data state và operational metrics đều chứng minh hệ thống đã trở về trạng thái tương thích và an toàn.**




