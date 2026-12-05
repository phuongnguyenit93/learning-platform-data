# Kiểm tra sau triển khai: xác minh opaque token Resource Server hoạt động an toàn trong production

Một bản triển khai OAuth 2.0 opaque-token Resource Server có thể **build thành công, pod Ready và health endpoint trả UP** nhưng vẫn xác thực sai: custom introspector không được gắn vào SecurityFilterChain, audience policy bị bỏ qua, AS caller secret sai, Redis cache giữ principal quá hạn, revocation event không đến một region hoặc gateway vô tình chuyển token sai audience sang backend. Vì vậy, **kiểm tra sau triển khai (post-deployment verification)** phải xác minh cả đường đi request thực, trạng thái Authorization Server (AS), cache, policy và kết quả nghiệp vụ; kiểm tra process sống không đủ.

Với opaque access token, Resource Server (RS) không thể chỉ đọc token để tự xác nhận claims như một JWT verifier. RS thường gọi **RFC 7662 Token Introspection** để lấy verdict `active` và metadata theo caller. Sau khi nhận bằng chứng, RS còn phải kiểm audience, expiration, scope, issuer/context và sender-binding nếu có; authorization tiếp tục kiểm tenant/object. Một bản deploy chỉ được coi là ổn khi **request hợp lệ vẫn được phục vụ, request sai bị từ chối, revoke hội tụ trong SLO, lỗi AS/Redis không tạo quyền giả và telemetry đủ để phát hiện hồi quy**.

Bài thuộc chương **Operations** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: hiểu opaque access token OAuth 2.0, phân biệt JWT, introspection, quản lý scope/audience/thời hạn/thu hồi/caching và khả năng chịu lỗi. Chủ đề là **“Kiểm tra sau triển khai”**: biến các hợp đồng bảo mật thành release gates, canary probes, dashboards, alerting, runbooks và regression automation. Ví dụ sử dụng Java/Spring Security Servlet, Spring Boot Actuator, JUnit 5, MockMvc, WireMock và Prometheus; cần điều chỉnh theo phiên bản/hạ tầng thực tế. Không có SPECIAL_NOTE bổ sung.

> **Điều kiện phát hành:** Một release chỉ đạt khi **positive control thành công**, các negative security probes bị từ chối đúng tầng, AS/Redis dependency health đạt ngưỡng, cache/revocation freshness nằm trong budget, không có unauthorized side effects và canary metrics không cho thấy suy giảm. **Pod UP hoặc HTTP 200 đơn lẻ không chứng minh token security đúng.**

## 1. Mục tiêu học tập và tiêu chí nghiệm thu

Sau bài học, người vận hành có thể:

1. Lập kế hoạch kiểm tra sau triển khai theo **pre-deploy, canary, rollout, post-rollout và rollback**.
2. Xác minh custom `OpaqueTokenIntrospector` thực sự nằm trong **SecurityFilterChain đang nhận request**.
3. Chạy smoke tests bằng synthetic opaque tokens cho active, inactive, wrong audience, missing scope, expired, wrong tenant và sender-bound proof.
4. Phân biệt AS HTTP 200 `active:false` với HTTP 401 do **RS introspection caller credentials** sai và AS timeout/5xx.
5. Kiểm tra L1/L2 cache, absolute TTL, issuer/caller/resource isolation, revocation invalidation và stale-fill race.
6. Đo revoke commit-to-last-denial trên tất cả RS pods/regions theo SLO đã duyệt.
7. Kiểm readiness/liveness/dependency health mà không làm liveness phụ thuộc AS một cách nguy hiểm.
8. Dùng dashboard/alert có low-cardinality labels, không lộ token/PII/secret.
9. Thực hiện canary, progressive rollout, pause/rollback dựa trên security + availability + performance signals.
10. Điều tra incident token acceptance, AS outage, Redis failover, credential rotation và gateway bypass.

**Acceptance criteria tối thiểu cho một release**:

- **Positive control:** synthetic token đúng issuer/audience/scope/owner được chấp nhận.
- **Negative controls:** inactive, wrong audience, expired, malformed metadata, missing scope và unauthorized object đều bị từ chối đúng tầng.
- **Real request path:** raw `Authorization: Bearer ...` đi qua filter chain thực; không chỉ test controller bằng fake Authentication.
- **Dependency distinction:** AS caller-auth failure, AS unavailable và token inactive có outcomes/alerts riêng.
- **Freshness:** revoke probe xác nhận mọi RS/region từ chối trong approved SLO.
- **No side effects:** denied request không ghi DB, outbox, payment, queue hoặc hành động nghiệp vụ.
- **Observability:** metric/traces/logs có đủ dữ liệu vận hành nhưng không chứa raw token, secret hoặc claims nhạy cảm.

## 2. Phạm vi: những gì phải kiểm tra sau deploy

| Lớp | Câu hỏi vận hành | Bằng chứng sau deploy |
| --- | --- | --- |
| Artifact/config | Đúng image, version, config, expected audience? | Release metadata, config fingerprint |
| Network/TLS | RS gọi đúng AS qua TLS và đúng client identity? | AS synthetic request, TLS/pool metrics |
| Spring Security | Filter chain dùng custom introspector? | Raw Bearer integration probe |
| AS introspection | `active` và metadata đúng contract? | Positive/negative synthetic fixtures |
| Audience/issuer | Token chỉ vào đúng RS/trusted AS? | Cross-RS denial probes |
| Scope/authorization | Scope và object policy vẫn enforce? | 403/404 tests, no side effects |
| Cache | L1/L2 context/TTL/codec đúng? | Cache counters, TTL probes, Redis checks |
| Revocation | Token revoke có bị từ chối ở mọi region? | Commit-to-last-denial probe |
| Resilience | AS/Redis lỗi không fail-open? | Fault injection/staging probes |
| Sender binding | DPoP/mTLS proof được kiểm mỗi request? | Wrong/missing/replay proof tests |
| Observability | Metrics/alerts/trace redaction đúng? | Dashboard, alert dry run, log scan |
| Downstream | Service-to-service token đúng audience? | Token exchange/forwarding tests |

**Kiểm tra sau deploy khác với test trước deploy:** nó xác minh **artifact + configuration + live wiring + network + stateful dependencies + rollout topology** đang phối hợp đúng. Một unit test pass trước deploy không bảo đảm secret mount, DNS, TLS certificate, Redis policy hay chain order trong production đúng.

## 3. Release lifecycle và các điểm dừng

```mermaid
flowchart TD
    A["Build artifact + security tests"] --> B["Pre-deploy config/secret/compatibility gate"]
    B --> C["Deploy canary / one pod or small slice"]
    C --> D["Readiness + dependency diagnostics"]
    D --> E["Synthetic positive + negative Bearer probes"]
    E --> F["Cache / AS / revoke freshness probes"]
    F --> G{"All security + SLO gates pass?"}
    G -- "No" --> H["Pause rollout; contain; investigate"]
    H --> I{"Known safe rollback artifact?"}
    I -- "Yes" --> J["Rollback + verify previous release"]
    I -- "No" --> K["Keep traffic isolated; incident response"]
    G -- "Yes" --> L["Progressive rollout"]
    L --> M["Post-rollout all pods/regions verification"]
    M --> N{"Stable window passes?"}
    N -- "No" --> H
    N -- "Yes" --> O["Release accepted + evidence archived"]
```

**Không promote chỉ vì pod đã Ready.** Mỗi stage cần một **gate** với owner, dữ liệu, threshold, timeout và hành động khi fail. Security gate có thể dừng rollout ngay cả khi CPU, latency và availability đẹp.

### Những stage nên có

1. **Pre-deploy:** verify config schema, secret presence/version, AS endpoint allowlist, truststore/client cert, audience mapping, cache TTL ≤ revoke budget.
2. **Canary:** một phần traffic, chạy positive/negative probes bằng synthetic credentials, kiểm actual filter chain.
3. **Progressive rollout:** tăng traffic từng bước; theo dõi per-version/per-region metrics.
4. **Post-rollout:** xác minh mọi pods/regions, không chỉ canary; test revoke propagation và cache consistency.
5. **Stabilization window:** quan sát đủ traffic và token churn; không đánh giá hit rate từ vài request.
6. **Closeout:** lưu release ID, probe results, SLO, alerts, rollback readiness và các ngoại lệ đã phê duyệt.

## 4. Trước khi triển khai: kiểm tra cấu hình có thể làm token path sai

**Configuration diff** là một trong những bằng chứng quan trọng nhất. So sánh config đang triển khai với version đã phê duyệt, không dump secret value.

| Cấu hình | Kiểm tra | Failure có thể gây ra |
| --- | --- | --- |
| AS introspection URI | HTTPS, trusted host/path, không nhận từ client | SSRF/token disclosure hoặc gọi sai AS |
| RS introspection client ID | Đúng caller/permission tại AS | Metadata khác hoặc caller bị deny |
| RS client secret/cert | Secret reference/version đã mount, còn hiệu lực | AS HTTP 401/403 |
| Expected audience | Đúng resource ID của RS | Token sai resource được nhận hoặc token hợp lệ bị deny |
| Trusted issuer/AS mapping | Static trusted registry | Token bị gửi đến AS không tin cậy |
| Scope allowlist | Không tự cộng role, không nới scope | Privilege escalation |
| Positive cache TTL | Không vượt exp/max TTL/revoke budget | Revoked token stale |
| Negative cache TTL/capacity | Bounded, không cache dependency errors | Memory/AS pressure hoặc 401 giả |
| Redis namespace/ACL/TLS | Tách issuer/caller/resource/policy | Cross-RS cache contamination |
| HTTP connect/read/deadline | Nằm trong API latency budget | Servlet threads treo |
| Retry policy | Bounded, một lớp chính | AS retry amplification |
| DPoP/mTLS requirements | Không downgrade sender-bound token | Replay/token theft |
| SecurityFilterChain order | Protected route match chain đúng | Filter bypass |
| Gateway header policy | Strip untrusted identity/audience headers | Spoofed principal |

**Không in secret ra log/CI output.** Pre-deploy gate chỉ xác nhận secret reference tồn tại, version đúng, quyền đọc và có thể thực hiện một probe được kiểm soát. Đừng hiển thị raw Basic Authorization, private key hoặc secret value trong report.

## 5. Kiểm artifact và runtime version

Một custom introspector có thể compile ở một phiên bản Spring Security nhưng đổi behavior/API khi nâng dependency. Sau deploy, ghi nhận:

- Application artifact/image digest và release identifier.
- JDK, Spring Boot, Spring Security, Micrometer, HTTP client versions.
- Configuration schema/policy version, cache codec version.
- AS issuer cluster/endpoint ID và truststore/certificate version (không ghi private material).
- Redis/cache backend version/topology/namespace version.
- Feature flags liên quan introspection/cache/DPoP/mTLS.

**Không lấy version từ một label do client gửi.** Dùng deployment metadata đã được orchestration/control plane xác nhận. Metrics theo `release` cần bounded (ví dụ current/previous), tránh tạo time series vô hạn cho mỗi build SHA nếu không có retention/cardinality policy.

### Version compatibility gate

| Thành phần thay đổi | Regression bắt buộc |
| --- | --- |
| Spring Security | Provider exception mapping, bearer filter, opaque introspector wiring |
| Spring Boot | Auto-configuration back-off, bean selection, Actuator/metrics |
| HTTP client | TLS, pool, timeout, retry and cancellation |
| Redis client/codec | TTL, serialization, cache key, failover |
| AS issuer | active/aud/scope/exp schema, caller auth, revoke semantics |
| Gateway | Header forwarding/stripping, direct backend, route match |
| DPoP/mTLS | Proof validation, cert thumbprint, replay protection |

**Một dependency upgrade không được coi là “chỉ nâng thư viện”** nếu nó nằm trên đường xác minh token. Chạy lại HTTP integration và negative tests sau mỗi thay đổi liên quan.

## 6. Smoke tests: positive và negative phải đi thành cặp

Một bộ smoke suite tối thiểu dùng **synthetic test issuer/client**, không dùng token production của người dùng:

| Probe | AS/test fixture | Kỳ vọng ở RS |
| --- | --- | --- |
| Valid read | `active:true`, aud Orders, scope `orders.read`, owner đúng | 2xx theo route |
| Valid write | `active:true`, aud Orders, scope `orders.write` | POST được nếu object policy đạt |
| Inactive/revoked | `active:false` | 401 Bearer `invalid_token` |
| Wrong audience | `active:true`, scope đúng nhưng aud Billing | 401/deny token admission |
| Expired | `exp` quá khứ hoặc AS inactive | Reject |
| Missing scope | `active:true`, aud đúng, scope không đủ | 403 |
| Wrong tenant/object | aud/scope đúng, owner sai | 403/404 theo contract |
| Malformed AS metadata | aud/scope/active sai type | Không tạo principal |
| AS caller auth failure | AS HTTP 401 vì RS credential | Dependency failure, không gắn token inactive |
| AS unavailable | Timeout/5xx | Fail closed, dependency alert |
| DPoP proof missing/replay | Token sender-bound, proof sai | Reject, không downgrade Bearer |
| mTLS cert mismatch | `cnf` thumbprint không khớp | Reject |

**Mỗi negative probe cần positive control tương ứng.** Nếu tất cả probes đều trả 401 do app không gọi được AS, suite âm có thể xanh giả. Positive control chứng minh đường đi thực sự hoạt động trước khi negative case có ý nghĩa.

## 7. Smoke test phải đi qua raw Bearer HTTP path

**Dùng request thật** vào canary qua endpoint nội bộ đã được giới hạn, gửi `Authorization: Bearer <synthetic-token>`. Đảm bảo request qua:

1. Gateway (nếu gateway thuộc production path).
2. Đúng Spring `SecurityFilterChain` và `BearerTokenAuthenticationFilter`.
3. Custom `OpaqueTokenIntrospector` đang được wire.
4. AS delegate hoặc validated cache.
5. Audience/expiration admission.
6. Scope/method authorization.
7. Domain owner/tenant check nếu endpoint có object.

**Không dùng `with(opaqueToken())` để chứng minh introspection.** Spring Security Test helper tạo `Authentication` giả và có thể bỏ qua custom introspector/AS/cache. Helper này chỉ phù hợp test authorization sau khi đã giả lập authentication.

### Probe endpoint có nên tạo riêng?

Một **internal diagnostic route** có thể hữu ích, nhưng không được tạo endpoint public chấp nhận token bất kỳ rồi trả metadata. Nếu có route:

- Chỉ expose trong internal network/management plane.
- Không echo principal attributes, raw token hoặc AS response.
- Chỉ trả outcome enum như `accepted`, `invalid_token`, `verification_unavailable`.
- Không tạo business side effect.
- Dùng synthetic credentials, rate-limit và audit access.
- Kiểm đúng issuer/audience/scope, không có bypass vì “health probe”.

Tốt hơn nữa, dùng **test harness bên ngoài** gọi protected endpoint không side-effect với synthetic fixture, thay vì thêm một lối authentication riêng trong app.

## 8. Test AS introspection sau deploy

AS introspection là dependency có caller authentication riêng. Kiểm:

- DNS/route đến đúng AS cluster và TLS certificate/hostname hợp lệ.
- RS caller credentials (Basic/mTLS/private_key_jwt theo deployment) còn hiệu lực và có quyền introspect.
- HTTP POST form được gửi đúng content type; raw token không xuất hiện trong URL.
- Response JSON parse đúng; `active` là Boolean.
- `active:true` trả metadata đúng contract cho RS caller/resource.
- `active:false` bị từ chối.
- AS HTTP 401/403 do RS caller credential/permission được phân biệt khỏi token invalid.
- Timeout, HTTP 429/5xx, malformed response không tạo principal.
- Retry/connection pool/bulkhead không gây AS request amplification.

### Bốn kết quả thường bị nhầm

| AS result | Ý nghĩa | RS xử lý |
| --- | --- | --- |
| HTTP 200 + `active:true` | AS xác nhận token active theo query/caller | Kiểm aud/exp/scope/binding tiếp |
| HTTP 200 + `active:false` | Token không active/không được công nhận theo policy | 401 invalid token |
| HTTP 401/403 | Caller RS có thể bị từ chối | Dependency/credential incident, không cache negative |
| Timeout/429/5xx/TLS failure | Không có token verdict | Fail closed, alert dependency |

**HTTP 200 không đồng nghĩa active.** **HTTP 401 từ AS không chứng minh access token của user sai.** Cần kiểm riêng transport status và parsed token-state verdict.

## 9. Readiness, liveness và dependency health không phải một thứ

Một sai lầm phổ biến là gắn AS introspection vào **liveness probe**. Khi AS mất kết nối, liveness của RS vẫn có thể bình thường; restart mọi pod sẽ không sửa được dependency outage và còn làm cache cold, connection pool reconnect, tải AS tăng.

| Probe | Câu hỏi | AS/Redis outage nên tác động thế nào? |
| --- | --- | --- |
| **Liveness** | Process/event loop có còn hoạt động không? | Thường vẫn healthy nếu app sống; không restart chỉ vì AS tạm down |
| **Readiness** | Pod có đủ điều kiện nhận traffic theo policy không? | Có thể degraded/not-ready nếu không thể phục vụ an toàn; cần quyết định theo dependency model |
| **Startup** | App đã khởi tạo xong chưa? | Không đòi AS phải active nếu service có thể start và sau đó fail closed |
| **Dependency health** | AS/Redis/network có đáp ứng không? | Báo riêng từng dependency, không giả thành process crash |
| **Synthetic auth probe** | Đường Bearer thực có xác minh đúng không? | Kết quả security probe riêng, có thể chặn rollout |

**Không có một quy tắc universal cho readiness.** Nếu RS có thể xử lý cached evidence còn hạn khi AS down, readiness có thể vẫn healthy trong policy đó. Nếu Redis là authoritative revocation ledger và bắt buộc phải truy cập, Redis outage có thể khiến pod không đủ điều kiện nhận protected traffic. Quyết định phải khớp security contract, không dùng health endpoint để fail-open.

### Ví dụ readiness response có ý nghĩa

- `UP`: process hoạt động, dependencies theo readiness policy đáp ứng.
- `DEGRADED`: app còn sống nhưng AS có lỗi; protected token misses fail closed.
- `OUT_OF_SERVICE`: không nhận traffic nếu policy không thể đảm bảo token admission.

Đừng trả toàn bộ AS introspection payload, token, secret hoặc hostname nhạy cảm trong Actuator health response công khai.

## 10. Dependency health: AS, Redis và credential rotation

### AS health

Theo dõi riêng:

- DNS/route đến đúng AS cluster và TLS certificate/hostname hợp lệ.
- Connection pool acquired/idle/pending, timeout, connection reset.
- HTTP 401/403 caller-auth/permission, HTTP 429, 5xx.
- Introspection latency p50/p95/p99.
- Response parse errors và `active:false` ratio (đây là token-state outcome, không phải dependency error).
- AS replica/region health và propagation lag nếu AS cung cấp.

### Redis/cache health

- Connection pool, command latency, timeout, auth/ACL/TLS errors.
- Memory, key eviction, cache entry count và positive/negative ratio.
- Replication/failover status, stale replica reads nếu kiến trúc có.
- Invalidation stream lag, dropped events, consumer restarts.
- Cache codec/schema version và key namespace rollout.

### Credential rotation

**AS HTTP 401 tăng sau rotation** thường liên quan RS caller secret/certificate, không phải người dùng gửi access token sai. Kiểm:

1. Secret reference/version trong pod và thời điểm rotation.
2. AS client registration/permission và credential overlap window.
3. mTLS client certificate chain/expiry/SAN và truststore.
4. Pool connection reuse: kết nối cũ có thể giữ TLS session/cert cũ theo client config; rollout/reconnect theo quy trình.
5. Canary một pod bằng credential mới, kiểm AS introspection thành công trước khi rotate toàn bộ.
6. Xóa/revoke credential cũ sau khi mọi pod/region dùng mới và health ổn.

**Không log giá trị secret hoặc Basic header để debug.** Báo fingerprint/version ID do secret manager quản lý, không phải secret value.

## 11. Canary: kiểm tra một lát traffic trước khi rollout rộng

Canary nên dùng **một phần traffic production thật** kết hợp **synthetic probes được kiểm soát**. Synthetic probes không thay toàn bộ real traffic; real traffic không thay negative security probes.

### Canary sequence

1. Deploy một pod/canary slice với image/config mới.
2. Xác minh config fingerprint, AS caller credentials, Redis namespace và SecurityFilterChain version.
3. Chạy positive synthetic token qua route không side-effect.
4. Chạy wrong-audience, inactive, missing-scope và expired probes.
5. Chạy revoke probe bằng token synthetic vừa cấp, theo dõi các RS regions.
6. Đo AS attempts, cache hits/misses/errors, p95/p99, 401/403/5xx, pool pressure.
7. Chỉ tăng traffic khi **security gates và SLO gates** cùng đạt.

### Canary gate matrix

| Gate | Điều kiện pass | Khi fail |
| --- | --- | --- |
| Positive control | Correct token được chấp nhận đúng scope/owner | Pause; kiểm AS/config/wiring |
| Negative control | Wrong audience/inactive bị reject | Stop rollout; security incident |
| Dependency | AS caller auth và Redis health trong budget | Pause; credential/dependency runbook |
| Revocation | Commit-to-last-denial trong approved SLO | Không promote; điều tra stale cache |
| Latency | p95/p99 trong release SLO | Pause; trace bottleneck |
| Error rate | Không tăng vượt baseline/threshold | Pause; phân loại token vs dependency |
| Privacy | Không có token/secret/PII leakage | Stop; contain/log redaction |
| Business effects | Denied requests không thay DB/event | Critical stop/incident |

**Một negative probe 401 không đủ** nếu positive probe cũng 401. **Một positive probe 200 không đủ** nếu wrong-audience probe cũng 200. Cần cặp test để phát hiện cả “không ai vào được” và “ai cũng vào được”.

## 12. Progressive rollout: theo dõi version, region và policy

Khi tăng từ canary lên 10%, 25%, 50%, 100%, không chỉ nhìn tổng metrics. Tách theo **resource, region, release cohort** (các label đều bounded):

| Cohort | Cần quan sát |
| --- | --- |
| Canary pod(s) | New code path, AS calls, cache, auth outcomes |
| Previous pods | Baseline và khả năng tương thích shared cache |
| Region A/B | Revocation/invalidation lag, AS endpoint/replica |
| Orders/Billing/Inventory | Audience/caller isolation |
| Policy version v1/v2 | Cache projection compatibility |

**Shared cache giữa version cũ/mới là điểm rủi ro.** Nếu serialization hoặc policy mapping đổi, version mới có thể đọc cached principal cũ. Dùng namespace/codec/policy version mới hoặc invalidation có kiểm soát; đừng giả định rollout atomic.

### Rollout pause conditions

- Có bất kỳ wrong-audience synthetic probe nào được chấp nhận.
- Có inactive/revoked synthetic token được chấp nhận sau revoke SLO.
- AS caller HTTP 401/403 tăng đột biến.
- Cache record invalid-context hoặc stale-fill tăng.
- AS/Redis outage khiến RS fail-open.
- Protected route đi nhầm chain hoặc gateway bỏ auth header.
- Denied request gây business side effect.
- Revocation lag vượt budget.
- Metrics mất/scrape down tới mức không thể chứng minh release an toàn.

**Thiếu telemetry không tự động là pass.** Nếu không thể quan sát security outcome, dừng promotion cho tới khi có bằng chứng thay thế đáng tin.

## 13. Kiểm cache sau deploy: warm-up không đồng nghĩa làm nóng bằng token thật

**Không dùng access tokens của người dùng thật để warm cache.** Dùng synthetic tokens có issuer/audience/expiry phù hợp trong test issuer, hoặc để cache cold và đo đúng cold-start behavior. Token thật không được sao chép qua scripts, logs, load-test fixtures hoặc shared cache namespaces.

### Cache checks

| Kiểm tra | Kỳ vọng |
| --- | --- |
| Cache key context | Tách issuer, authenticated RS caller, expected resource, policy version và HMAC token fingerprint |
| Positive TTL | Không vượt `exp`, max positive TTL, revoke budget |
| Negative TTL | Bounded; chỉ cache verdict `active:false` nếu policy cho phép |
| AS outage | Không cache thành positive/negative token verdict |
| L1 restart | Cold L1 không làm bypass AS; L2 hoặc AS xác minh |
| L2 failover | Record cũ không vượt absolute deadline/tombstone |
| Policy rollout | Cached principal cũ không được dùng nếu projection version khác |
| Serialization | Schema/provenance/immutable projection đúng |
| Capacity/eviction | Bounded memory, negative flood không đẩy positive evidence quan trọng |
| Invalidation | Revoke event tới đúng regions/pods theo SLO |

### Kiểm TTL mà không đợi token thật

Trong staging, dùng **fake clock/test issuer** hoặc synthetic token có expiration được kiểm soát. Không chỉnh clock production hoặc cố tình kéo dài token user để tạo probe. Kiểm:

- Entry trước deadline có thể dùng theo policy.
- Entry đúng deadline/qua `exp` không được dùng.
- Hit không reset absolute deadline.
- AS outage sau expiry không tạo stale principal.
- Revoke event không bị late positive write hồi sinh.

## 14. Revocation probe: kiểm commit đến lần từ chối cuối cùng

**TTL không phải bằng chứng revoke đã hội tụ.** Cần một synthetic end-to-end probe:

```mermaid
sequenceDiagram
    autonumber
    participant P as Probe harness
    participant AS as Test/approved AS
    participant RS1 as RS region A
    participant RS2 as RS region B
    participant C as Cache/invalidation
    P->>AS: Obtain synthetic T1 for orders-api
    P->>RS1: Bearer T1 (warm positive cache)
    RS1-->>P: Allowed on no-side-effect route
    P->>AS: Revoke T1; record commit time
    AS-->>C: Revocation event/status
    P->>RS1: Retry T1 with bounded probe interval
    P->>RS2: Retry T1 with bounded probe interval
    RS1-->>P: 401 invalid_token after convergence
    RS2-->>P: 401 invalid_token after convergence
    P->>P: Measure commit-to-last-denial lag
```

**Metric quan trọng:** `lastDenialTime - revokeCommitTime`. Phải ghi nhận:

- Token synthetic, audience, region/RS cohort (không ghi token raw).
- Timestamp commit từ AS/trusted event source.
- Thời điểm mỗi RS/region lần cuối chấp nhận và lần đầu từ chối.
- Polling interval và uncertainty; probe mất kết nối không được tính là RS đã từ chối.
- Cache TTL, invalidation delivery/consumer lag và AS replica lag.

**Không coi request timeout hoặc 503 là bằng chứng revoke thành công.** Một RS không trả lời có thể đang down; cần phân biệt **denied** với **unavailable**. Nếu probe không xác định được trạng thái, kết quả là inconclusive/fail gate, không tự ghi pass.

## 15. Cross-Resource Server probes: token không được đi nhầm API

Với Orders, Billing và Inventory, dùng synthetic token fixtures:

| Token | Orders | Billing | Inventory |
| --- | --- | --- | --- |
| `T_ORDERS` (aud Orders) | Positive control | Deny | Deny |
| `T_BILLING` (aud Billing) | Deny | Positive control | Deny |
| `T_INVENTORY` (aud Inventory) | Deny | Deny | Positive control |
| `T_MULTI` (aud list theo policy) | Theo recipient policy | Theo recipient policy | Deny nếu không có |
| `T_REVOKED` | Deny | Deny | Deny |
| `T_WRONG_ISSUER` | Deny | Deny | Deny |

**Mỗi RS phải dùng trusted expected audience và AS caller context riêng**. Cùng raw token có thể nhận metadata khác theo caller tại AS; vì vậy kiểm cả:

- Không reuse cache projection Orders ở Billing.
- Redis key tách issuer/RS caller/expected resource/policy.
- Gateway route không thay expected audience theo header client.
- Service-to-service không forward `T_ORDERS` sang Billing.
- Nếu dùng RFC 8693 Token Exchange, token mới phải có audience/scope được cấp cho downstream.

**Một positive test trên Orders không chứng minh Billing an toàn.** Cần probe matrix theo từng RS.

## 16. Kiểm scope, tenant và object authorization sau token authentication

Một token có thể:

- Được AS xác nhận `active:true`.
- Có audience đúng với RS.
- Còn trong thời hạn.
- Có scope `orders.read`.

Nhưng vẫn **không có quyền đọc mọi order**. Sau deploy, smoke suite cần kiểm một object thuộc subject/tenant và một object không thuộc quyền:

| Token state | Object | Kết quả mong đợi |
| --- | --- | --- |
| Active, aud Orders, `orders.read` | Order thuộc tenant/owner hợp lệ | Cho phép theo policy |
| Active, aud Orders, `orders.read` | Order tenant khác | 403/404 theo contract |
| Active, aud Orders, chỉ `orders.read` | POST approve yêu cầu `orders.write` | 403 |
| Active, aud Billing, scope string `orders.read` | Orders API | Reject ở token admission |
| Inactive | Bất kỳ object nào | 401 trước domain handler |

**Đừng dùng “controller trả 200” làm một smoke test duy nhất.** Có thể route `permitAll`, filter chain sai, test principal được giả lập hoặc business service không kiểm owner. Dùng synthetic data không nhạy cảm và xác nhận denied requests không làm thay đổi DB/outbox.

## 17. Downstream service và Token Exchange sau deploy

Nếu Orders gọi Billing, token gửi sang Billing phải được Billing chấp nhận theo **audience và caller policy của Billing**. Không forward token dành cho Orders chỉ để tránh thêm một bước.

### Kiểm tra service-to-service

1. Orders nhận synthetic `T_ORDERS` đúng audience.
2. Orders gọi Billing bằng token có audience Billing được cấp theo service contract, hoặc thực hiện **RFC 8693 Token Exchange**.
3. Billing introspect token/verified assertion theo mô hình trust đã phê duyệt.
4. Billing kiểm scope Billing, actor/subject và tenant/object.
5. Token exchange denied hoặc AS unavailable không được fallback sang forward original token.
6. Cache delegated token chỉ theo issuer/client/subject+actor/target resource/scope/policy, lifetime và revoke contract.
7. Kiểm tra revocation/lifecycle của derived token; **không mặc định revoke original tự revoke mọi exchanged token**.

**Tách metric** token exchange latency/attempts khỏi introspection attempts. Release có thể làm tăng exchange calls nhưng cải thiện least privilege; cần đánh giá cả correctness và cost.

## 18. DPoP/mTLS: kiểm proof ở mỗi request dù token metadata cache hit

Nếu opaque access token sender-constrained:

- **DPoP (RFC 9449):** introspection metadata có thể chứa `cnf.jkt`; RS vẫn xác minh proof JWT hiện tại, method/URL, `iat`, `jti`, `ath`, nonce và replay protection theo profile.
- **mTLS (RFC 8705):** `cnf["x5t#S256"]` phải khớp client certificate thực đã được TLS stack hoặc trusted proxy xác minh.

**Post-deployment probes**:

| Token/cache | Proof | Kết quả |
| --- | --- | --- |
| Active, aud đúng, cache hit | DPoP proof hợp lệ | Tiếp tục scope/object |
| Active, aud đúng, cache hit | Thiếu DPoP proof | Reject, không downgrade Bearer |
| Active, aud đúng, cache hit | `jti` replay hoặc `ath` sai | Reject |
| Active, aud đúng, cache hit | `htu`/`htm` không khớp request | Reject |
| mTLS-bound token | Cert không khớp `cnf` | Reject |
| Token inactive | Proof hợp lệ | Reject |

**Cache chỉ có thể giảm AS state lookup**, không được cache Boolean `proofValidated=true` rồi reuse cho request khác. DPoP proof gắn với HTTP request hiện tại; mTLS certificate binding phải được kiểm theo connection/client identity thực.

## 19. Observability sau deploy: metric phải trả lời được câu hỏi vận hành

Một dashboard tối thiểu nên có:

| Nhóm | Metric/đường biểu diễn | Câu hỏi |
| --- | --- | --- |
| Release | Release cohort, config/policy version | Canary đang chạy đúng version? |
| Traffic | Protected route req/s, Bearer attempts/s | Có traffic thực đi qua auth? |
| Token resolution | Source L1/L2/AS, outcome positive/negative/error | Token được xác minh từ đâu? |
| Cache | L1/L2 hit/miss/expired/invalid/error, TTL, eviction | Cache có đúng context/freshness? |
| AS | HTTP attempts, active/inactive, caller-auth errors, 429/5xx | AS có khỏe và trả verdict? |
| Latency | API p95/p99, AS p95/p99, Redis p95/p99 | Bottleneck ở đâu? |
| Revocation | Commit-to-last-denial, invalidation lag | Token revoke hội tụ chưa? |
| Authorization | Audience/scope/object denies | Policy có thay đổi bất thường? |
| Resilience | Circuit state, in-flight, pool pending, retries | Dependency lỗi có gây amplification? |
| Privacy | Sensitive logging violations, cardinality growth | Có rò credential/PII? |

### Metric contract

| Metric | Type | Tags bounded |
| --- | --- | --- |
| `oauth.introspection.resolutions` | Counter, một logical verification | resource, source, outcome, release cohort bounded |
| `oauth.introspection.as.http.attempts` | Counter, mỗi HTTP attempt | AS cluster, outcome enum |
| `oauth.introspection.as.duration` | Timer | AS cluster, outcome enum |
| `oauth.introspection.cache.lookups` | Counter, mỗi cache GET | tier, result, state, resource |
| `oauth.introspection.cache.duration` | Timer | tier, operation, outcome |
| `oauth.introspection.policy.denied` | Counter | resource, reason enum |
| `oauth.revocation.commit_to_denial` | Timer/histogram từ synthetic probe | region, resource |
| `oauth.introspection.dependency.errors` | Counter | dependency, error class enum |

**Không gắn raw token, HMAC fingerprint, `sub`, email, `client_id` không giới hạn, Authorization header, full URL hoặc exception message vào metric labels.** Traces không chứa AS form body, Basic secret, principal attributes đầy đủ hoặc DPoP proof.

## 20. PromQL kiểm canary và post-rollout

Ví dụ sau giả định metric đã được export với tên Prometheus tương ứng. Cần xác minh actual names tại management endpoint, vì Micrometer naming convention/version có thể thay đổi.

### AS attempts/s theo cluster

```promql
sum by (as_cluster) (
  rate(oauth_introspection_as_http_attempts_total[5m])
)
```

### AS caller-auth failure ratio

```promql
sum(rate(oauth_introspection_as_http_attempts_total{
  outcome="caller_auth_error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_as_http_attempts_total[5m])), 1e-9)
```

### L2 cache error ratio

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2",result="error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2",result=~"hit|miss|expired|invalid_entry|error"
}[5m])), 1e-9)
```

### p95 AS latency (histogram đã bật)

```promql
histogram_quantile(
  0.95,
  sum by (le, as_cluster) (
    rate(oauth_introspection_as_duration_seconds_bucket[5m])
  )
)
```

### Effective positive cache resolution share

```promql
sum by (resource) (
  rate(oauth_introspection_resolutions_total{
    source=~"l1|l2",outcome="positive"
  }[5m])
)
/
clamp_min(
  sum by (resource) (
    rate(oauth_introspection_resolutions_total[5m])
  ),
  1e-9
)
```

**Đừng coi `clamp_min` là bằng chứng có đủ sample.** Nếu denominator bằng zero hoặc quá nhỏ, panel phải thể hiện no-data/low-volume. Đừng so hit rate giữa releases nếu một bản tính negative hits còn bản kia chỉ tính positive.

### Revocation lag p99

```promql
histogram_quantile(
  0.99,
  sum by (le, region) (
    rate(oauth_revocation_commit_to_denial_seconds_bucket[30m])
  )
)
```

Metric này chỉ có ý nghĩa nếu probe có **trusted revoke commit timestamp**, poll đủ để xác định denial, và không coi timeout/unavailable là denied. Nếu chưa có histogram, dùng probe report/SLO monitor chuyên biệt; không suy lag từ TTL cấu hình.

## 21. Alert rules: ưu tiên impact và security invariants

Các ngưỡng phải lấy từ baseline/SLO thực tế; dưới đây là **điều kiện alert**, không phải threshold universal:

- Wrong-audience synthetic token được chấp nhận: **page/stop rollout ngay**.
- Inactive/revoked token được chấp nhận sau freshness budget: **security incident**.
- Denied request gây DB/outbox/payment side effect: **critical incident**.
- AS caller HTTP 401/403 tăng sau secret rotation: alert credential/config.
- AS 429/5xx/timeout tăng và p95 vượt budget: dependency incident.
- Redis error/invalidation lag tăng: cache/revocation risk.
- `invalid_entry`/wrong-context cache record tăng: cache isolation/integrity incident.
- Revocation commit-to-last-denial vượt SLO: không promote; rollback/contain theo policy.
- Telemetry mất hoặc scrape target down: release gate inconclusive, không tự pass.
- Sensitive logging/metric cardinality tăng: privacy/operations incident.

**Không page chỉ vì hit rate thấp.** TTL ngắn để bảo vệ revocation có thể làm hit rate thấp một cách có chủ ý. Kết hợp hit rate với AS load, p95/p99, token churn và revoke freshness.

## 22. Synthetic monitoring: tần suất, fixture và giới hạn

Một synthetic probe nên:

- Dùng issuer/client/subject/token được cấp riêng cho monitoring, quyền tối thiểu và dữ liệu không nhạy cảm.
- Có audience/scope cụ thể cho RS và route **không side-effect**.
- Có token active để positive control, token inactive/revoked để negative control; không tự tạo token opaque bằng random string rồi giả nó đại diện token hợp lệ.
- Ghi correlation ID, release/region/RS cohort, probe result enum và duration; không ghi raw token.
- Dùng rate thấp, lịch cố định, jitter nhẹ và circuit/budget để không tạo tải AS đáng kể.
- Có rotation/reissue/revoke lifecycle cho synthetic credentials, expiry và cleanup.
- Có quyền truy cập dashboard/report giới hạn, không để probe token xuất hiện trong logs.

**Đừng dùng một token synthetic duy nhất mãi mãi** nếu mục tiêu là kiểm expiration/issuance/revocation; token đó có thể hết hạn, bị revoke, cache stale hoặc bị lộ. Tạo lifecycle được kiểm soát: issue → verify → warm cache → revoke → verify denial → retire.

### Tần suất gợi ý (điều chỉnh theo SLO)

| Probe | Cadence minh họa | Mục đích |
| --- | --- | --- |
| AS connectivity/caller auth | 1–5 phút | Bắt dependency/credential errors |
| Positive Bearer route | 1–5 phút/region | Chứng minh real path có thể chấp nhận token hợp lệ |
| Negative wrong audience/inactive | Sau deploy + định kỳ thấp | Bắt policy regression |
| Revocation end-to-end | Theo revoke SLO, staging và production synthetic | Đo freshness |
| DPoP/mTLS negative | Sau deploy/cert rotation và định kỳ | Bắt downgrade/proof bypass |

Đây là cadence minh họa; **không chạy revocation probe với user token hoặc token đang dùng cho workload thật**.

## 23. JUnit/MockMvc: smoke probe qua filter chain thực

Ví dụ dưới đây minh họa một **component test** cho endpoint Orders đã tồn tại. Test phải chạy với custom introspector production bean hoặc bean được thay bằng test delegate có cùng policy. Mục tiêu là gửi raw Bearer header và quan sát kết quả, không dựng Authentication giả.

```java
package example.operations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PostDeployOpaqueSmokeTest {
    @Autowired MockMvc mvc;
    @Autowired AtomicInteger asDelegateCalls;

    @Test
    void validSyntheticTokenPassesThroughRealBearerFilter() throws Exception {
        int before = asDelegateCalls.get();
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC_ORDERS"))
            .andExpect(status().isOk());
        assertEquals(before + 1, asDelegateCalls.get());
    }

    @Test
    void wrongAudienceIsRejectedEvenWhenScopeMatches() throws Exception {
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC_BILLING"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void inactiveTokenDoesNotReachBusinessHandler() throws Exception {
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC_REVOKED"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Điều kiện/giới hạn:**

- `T_SYNTHETIC_ORDERS`, `T_SYNTHETIC_BILLING`, `T_SYNTHETIC_REVOKED` phải được **test AS stub** nhận diện và trả metadata có chủ đích. Đây không phải opaque token tự chế dùng được ở production.
- Endpoint `/api/orders/42` phải tồn tại, có fixture và **không gây side effect**; status `200/401` cần khớp contract của app.
- `AtomicInteger` là test spy/fixture, không phải production metric. Với WireMock, verify request form/caller credential bằng test-only values.
- Không dùng `with(opaqueToken())`: helper sẽ dựng Authentication và có thể bỏ qua introspector.
- Cần thêm tests missing scope → 403, wrong tenant → 403/404, AS caller HTTP 401 → dependency outcome, AS timeout → fail-closed.
- Không dùng production access tokens/RS secrets để chạy suite này.

## 24. WireMock: xác minh AS caller và response semantics sau deploy

Một test AS stub có thể xác nhận RS thực sự gọi endpoint đúng:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class IntrospectionContractSmokeTest {
    static final WireMockServer AS =
        new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void configureAs(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        registry.add("app.security.expected-audience", () -> "orders-api");
    }

    @BeforeEach void resetStub() { AS.resetAll(); }
    @AfterAll static void stopStub() { AS.stop(); }

    @Test
    void activeWrongAudienceIsRejectedByResourceServer() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_SYNTHETIC_BILLING"))
            .willReturn(okJson(
                "{\"active\":true,\"aud\":\"billing-api\","
              + "\"scope\":\"orders.read\",\"sub\":\"probe-user\"}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC_BILLING"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_SYNTHETIC_BILLING"))
            .withHeader("Authorization", matching("Basic .+")));
    }

    @Test
    void activeFalseIsNotTreatedAsHttpSuccessAuthentication() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_SYNTHETIC_REVOKED"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC_REVOKED"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Đây là integration-test fragment**, không phải file standalone hoàn chỉnh. Ứng dụng cần custom introspector bean lấy URI từ property và được gắn trong SecurityFilterChain; endpoint/fixtures phải tồn tại. `containing(...)` chỉ là matcher đơn giản; contract test mạnh nên parse form-urlencoded để kiểm exact token field và verify `Content-Type`. `Basic .+` chứng minh scheme, không xác minh chính xác test secret; có thể kiểm header trong test bằng expected test-only credential nhưng **không in nó ra logs**.

**Không để stub AS dùng HTTP local thành cấu hình production.** Production endpoint phải dùng TLS/hostname verification và credential thực được quản lý ngoài source.

## 25. Kiểm tra không có side effect khi token bị từ chối

Sau deploy, wrong audience hoặc inactive token không được làm nghiệp vụ chạy rồi chỉ trả 401 ở cuối. Với protected mutation endpoint, kiểm state trước/sau:

```java
// Fragment minh họa; repository/service là thành phần của ứng dụng.
@Test
void wrongAudienceCannotApproveOrder() throws Exception {
    var before = orderRepository.findSnapshot(42L);

    mvc.perform(post("/api/orders/42/approve")
            .header("Authorization", "Bearer T_SYNTHETIC_BILLING"))
        .andExpect(status().isUnauthorized());

    var after = orderRepository.findSnapshot(42L);
    assertEquals(before, after);
    // Nếu có outbox/event, verify không có record mới.
    // Nếu service spy, verify(orderService, never()).approve(...).
}
```

**Assertions nên kiểm:**

- Controller/service method không chạy nếu token admission thất bại.
- DB row/version không thay đổi.
- Không tạo outbox, event, queue, payment, email hoặc external call.
- SecurityContext không giữ Authentication giả sau request failure.
- Error response/challenge không echo raw token, AS payload hoặc principal PII.
- Positive control với token hợp lệ vẫn thực thi mutation đúng một lần.

## 26. Runbook: wrong-audience token được chấp nhận sau deploy

Đây là sự cố **security severity cao**. Ưu tiên containment và bảo toàn chứng cứ đã giảm nhạy cảm.

### Bước 1 — Dừng rollout và xác định phạm vi

Pause progressive rollout; ghi release ID, RS/resource, region, route template, policy/config version, AS cluster, cache namespace và correlation ID. Không đưa raw access token, `Authorization` header hoặc principal attributes vào incident ticket.

### Bước 2 — Xác nhận request path thật

Kiểm gateway route, direct backend, đúng SecurityFilterChain/matcher/order, custom introspector bean và các custom filters. Kiểm client-supplied `X-Audience`, `X-Issuer`, `X-Authenticated-User` có bị tin không. Dùng synthetic token để tái hiện.

### Bước 3 — Tách AS verdict và RS admission

AS có trả `active:true` với audience sai hay AS metadata được cache từ RS khác? Có phải AS HTTP 401 caller-auth lỗi nhưng custom code biến thành principal? Kiểm parser, exact audience check, exception handling và policy projection.

### Bước 4 — Kiểm cache isolation

Cache key có issuer, authenticated RS caller, expected resource, policy version và HMAC token fingerprint không? Cache entry có bị đọc chéo Orders/Billing? L1/L2 có stale record hoặc late positive fill sau revoke? Nếu nghi integrity/cross-RS contamination, cô lập namespace theo incident procedure.

### Bước 5 — Contain

Khôi phục audience guard ở đúng RS, khóa đường gateway bypass, chặn token forwarding sai audience và revoke/rotate credential theo AS policy nếu có dấu hiệu lộ. **Không mở rộng audience allowlist để chữa lỗi 401/403.**

### Bước 6 — Xác minh toàn fleet

Chạy wrong-audience synthetic probes qua mọi RS/region/pod cohort, kiểm HTTP denial và no side effects. Kiểm cache flush/invalidation nếu cần; đừng coi pod không phản hồi là đã từ chối.

### Bước 7 — Regression và incident closeout

Thêm test AS `active:true` + wrong aud + scope đúng, cross-RS cache isolation, raw Bearer filter-chain, gateway/direct backend và DB no-side-effect. Đánh giá dữ liệu đã truy cập theo audit logs được phép; thông báo theo quy trình incident của tổ chức.

## 27. Runbook: revoke lag vượt SLO

### Bước 1 — Xác nhận timestamp nguồn

Lấy revoke commit timestamp từ AS/authoritative event source, không dùng thời điểm client bấm logout nếu AS commit xảy ra sau đó.

### Bước 2 — Tìm region/pod cuối cùng còn chấp nhận

Tách L1/L2 cache hit, TTL remaining, AS replica lag, invalidation consumer lag, dropped event, Redis failover và in-flight request. Probe timeout/unavailable là **inconclusive**, không phải denial.

### Bước 3 — Chặn stale extension

Kiểm absolute TTL có bị reset trên hit, cache có vượt `exp`/revocation budget, stale-while-revalidate có cho dùng positive vô hạn hoặc circuit-open fallback có dùng cached evidence quá hạn không.

### Bước 4 — Cô lập cache và khôi phục authoritative check

Theo policy, giảm TTL/disable positive caching hoặc force re-introspection; nếu Redis là required revoke ledger và không tin được trạng thái, fail-closed/route traffic theo phương án đã duyệt. Không tự flush shared cache toàn hệ thống nếu chưa hiểu tác động tới AS load.

### Bước 5 — Đo lại end-to-end

Chạy revoke probe ở tất cả regions, ghi last accepted/first denied per RS, event lag và uncertainty. Chỉ close khi lag nằm trong approved SLO và không có stale token được nhận.

## 28. Runbook: AS unavailable hoặc RS introspection credentials sai

| Dấu hiệu | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| AS HTTP 401/403 tăng sau rotation | RS client secret/cert/permission | Kiểm secret version, client registration, overlap |
| AS HTTP 429 tăng | Rate limit/traffic burst/retry amplification | Giảm retry, backpressure, kiểm cache/churn |
| AS 5xx/timeout | AS outage, network, pool exhaustion | Circuit/bulkhead, bounded retries, fail-closed |
| TLS hostname/CA error | Certificate/truststore/SNI | Khôi phục trust chain; không disable validation |
| Redis down nhưng AS healthy | Cache optional failure | Direct AS verify trong budget nếu policy cho phép |
| Redis required ledger down | Không có authoritative revoke evidence | Fail-closed hoặc approved alternate authority |
| AS + Redis cùng down | Không có evidence mới | No principal; controlled 5xx/503 |

**Không biến dependency outage thành `active:false`** hoặc authenticated guest. Token invalid và verification unavailable có client-facing semantics, alert và remediation khác nhau.

## 29. Rollback: khôi phục version trước mà không hồi sinh cache policy cũ

Rollback code không tự động rollback **security state**. Trước khi quay lại artifact cũ, kiểm:

1. Version cũ có tương thích cache codec/schema/policy version hiện tại không?
2. Cache key namespace có thể khiến version cũ đọc projection của version mới không?
3. Revocation tombstones/events có còn hiệu lực sau rollback không?
4. RS introspection caller credentials/certificate đã rotate chưa; version cũ có đọc được secret reference mới không?
5. Expected audience/issuer policy có được thay đổi hợp lệ trong release mới không?
6. Database/outbox/schema có migration không tương thích ngược không?
7. Rollback có khôi phục lỗ hổng security đã sửa không? Nếu có, cần **containment patch/traffic isolation**, không blind rollback.

### Rollback verification

- Deploy artifact đã biết an toàn và config tương thích.
- Kiểm positive/negative raw Bearer probes.
- Kiểm AS caller credentials và TLS.
- Kiểm cache namespace/TTL/invalidation, revoke probe.
- Kiểm mọi regions/pods đang chạy cùng policy mong muốn.
- Quan sát error rate, p95/p99, AS attempts và authorization denials.
- Ghi lại lý do rollback và regression cần sửa trước lần deploy tiếp theo.

**Không xóa tombstone/revocation state để “làm cache sạch”.** Không rollback bằng cách tắt audience check hoặc dùng token acceptance fallback.

## 30. Change management cho audience, scope và AS credential

Các thay đổi sau có thể làm nhiều RS bị ảnh hưởng:

| Thay đổi | Kiểm trước | Kiểm sau |
| --- | --- | --- |
| Thêm audience/resource | AS issuance contract, recipient policy, gateway routes | Cross-RS positive/negative matrix |
| Bỏ audience cũ | Consumer inventory, token lifetime overlap | Token cũ hết hạn/reject đúng, không mất quyền hợp lệ |
| Scope rename | AS grant/client mapping, downstream policies | Old/new scope mapping, no implicit escalation |
| RS introspection secret rotation | AS caller registration, dual credential overlap | Canary call bằng credential mới, retire cũ |
| AS certificate rotation | Truststore, SNI, client mTLS if used | TLS probe, no trust-all fallback |
| Cache policy/TTL change | Revocation SLO, namespace version | Expiry/revoke probes, no stale acceptance |
| Issuer migration | Trusted issuer registry, AS token lifecycle | No cross-issuer cache reuse or fallback |

**Thay đổi audience/scope là thay đổi authorization contract**, không phải chỉ sửa config. Có kế hoạch rollout/rollback và xác định token đã cấp trước đó xử lý theo lifetime/revocation policy nào.

## 31. Release evidence: ghi nhận điều gì để có thể audit lại

Một release report tốt phải cho người trực ca sau biết **đã kiểm gì, ở đâu, bằng version nào, kết quả gì và còn giới hạn nào**.

| Evidence | Nội dung nên ghi | Không ghi |
| --- | --- | --- |
| Artifact | Image digest, release ID, build/test reference | Credential/secret |
| Runtime | JDK/Spring versions, pod/region cohort | Environment dump đầy đủ |
| Config | Policy version, expected resource ID, cache TTL profile | Secret value, private key |
| AS verification | AS cluster ID, caller credential version ID, probe outcome | Raw Basic header, token form body |
| Positive/negative probes | Fixture ID synthetic, route template, outcome, latency | Raw access token/subject PII |
| Cache/revocation | TTL, invalidation lag, last-denial measurement | Redis key/HMAC fingerprint |
| Observability | Dashboard snapshot/query version, alert outcomes, log scan | Principal claims, trace baggage secrets |
| Rollout | Canary percentage, timestamps, gate decisions | Unredacted customer requests |
| Exception | Risk acceptance owner, expiry, compensating control | Vague “known issue” without owner |

**Lưu ý:** Fixture ID phải là identifier synthetic do harness quản lý, không phải token fingerprint dùng trong production metrics. Evidence retention và access phải theo security/audit policy của tổ chức.

### Mẫu release verification record

```yaml
release:
  id: orders-api-2026-12-05.3
  artifactDigest: sha256:<approved-image-digest>
  regionCohorts:
    - apac-a
    - apac-b
  policyVersion: opaque-audience-v4
  cachePolicyVersion: introspection-cache-v2
verification:
  positiveBearerProbe: PASS
  inactiveTokenProbe: PASS
  wrongAudienceProbe: PASS
  insufficientScopeProbe: PASS
  wrongTenantProbe: PASS
  asCallerAuthentication: PASS
  redisHealth: PASS
  revocationFreshness: PASS
  noUnauthorizedSideEffects: PASS
observability:
  dashboard: orders-opaque-token-post-deploy
  alertDryRun: PASS
  sensitiveDataScan: PASS
decision:
  rollout: APPROVED
  owner: platform-on-call
  verifiedAt: 2026-12-05T04:30:00Z
```

Đây là **mẫu record minh họa**, không phải một kết quả triển khai đã chạy. Không dùng image digest giả hoặc đánh dấu PASS nếu chưa có probe evidence thực.

## 32. Automation pipeline: gate theo thứ tự và fail rõ ràng

Một pipeline có thể tổ chức:

```mermaid
flowchart TD
    A["Deploy canary"] --> B["Wait for readiness"]
    B --> C["Check config/version fingerprint"]
    C --> D["AS caller + TLS smoke"]
    D --> E["Positive Bearer probe"]
    E --> F["Negative Bearer probes"]
    F --> G["Cross-RS/cache isolation"]
    G --> H["Revocation probe"]
    H --> I["Telemetry + side-effect checks"]
    I --> J{"All gates pass?"}
    J -- "No" --> K["Pause rollout + report blocker"]
    J -- "Yes" --> L["Promote traffic slice"]
    L --> M["Repeat per region/cohort"]
    M --> N["Post-rollout stability window"]
```

**Không chạy mọi probes song song nếu chúng dùng chung token/cache state.** Ví dụ, revoke probe có thể làm token inactive trong khi positive probe vẫn đang chạy; negative probe có thể làm warm/negative cache ảnh hưởng kết quả test khác. Tách fixture theo case, namespace và lifecycle; dùng dependency graph để chạy độc lập song song.

### Gợi ý stage và điều kiện

| Stage | Action | Gate |
| --- | --- | --- |
| deploy-canary | Roll out 1 pod/small slice | Pod healthy, correct release/config |
| as-smoke | AS TLS + caller-auth probe | AS authenticated, response parse valid |
| bearer-positive | Raw Bearer synthetic active | Protected route allowed đúng policy |
| bearer-negative | Inactive/wrong aud/expired | Denied, no side effects |
| cache-contract | Warm/hit/expire/revoke | TTL/context/revoke SLO |
| cross-resource | Orders/Billing/Inventory matrix | No cross-RS acceptance |
| telemetry | Metrics, scrape, redaction | Counters/alerts visible, no secrets |
| promote | Increase traffic | All security + SLO gates pass |
| post-rollout | Run all regions/cohorts | No regression in stability window |

**Khi stage fail, output phải phân loại**: TOKEN_INVALID, WRONG_AUDIENCE, AS_CALLER_AUTH_FAILED, AS_UNAVAILABLE, CACHE_INTEGRITY_ERROR, REVOCATION_SLO_BREACH, PROBE_INCONCLUSIVE. Không gom mọi lỗi thành SMOKE_TEST_FAILED vì on-call cần biết đúng runbook.

## 33. Test configuration drift và secret/certificate lifecycle

Một release có thể đúng ở canary nhưng sai sau rollout do secret rotation, pod restart hoặc region config drift. Sau deploy cần kiểm:

- Các pods cùng cohort có cùng config/policy fingerprint mong đợi.
- Không có pod nào còn secret/certificate version cũ ngoài overlap window.
- AS client registration cho từng RS/caller đang active và least-privilege.
- Truststore/certificate chain đồng nhất giữa regions.
- DNS/AS endpoint routing không lệch sang staging/issuer khác.
- Cache namespace/codec/policy version không bị trộn giữa deployments.
- Rollback artifact có thể đọc secret reference mới và không đọc cache schema không tương thích.
- Không có debug flag, permissive matcher, permitAll, trust-all TLS hoặc fail-open flag còn bật.

**Đừng so sánh raw config dumps** nếu chúng chứa secret. So fingerprint/version IDs của secret reference và các giá trị non-secret đã canonicalize.

### Kiểm certificate và mTLS

| Thành phần | Trước deploy | Sau deploy |
| --- | --- | --- |
| AS server certificate | Chain, SAN/hostname, expiry, trust anchor | TLS probe từ mọi region |
| RS client certificate | EKU/SAN/expiry/key access | AS caller mTLS auth thành công |
| Gateway-to-RS mTLS | Identity mapping và client CA | Direct/gateway route tests |
| Certificate rotation | Overlap/retirement schedule | Old cert rejected sau retirement, new cert accepted |
| Certificate-bound token | cnf thumbprint contract | Correct cert pass, wrong cert deny |

**Không bỏ certificate validation khi certificate rotation gặp lỗi.** Nếu new cert chưa hoạt động, pause/rollback theo credential plan đã duyệt; không hạ xuống anonymous/plain Bearer nếu policy yêu cầu mTLS.

## 34. Operational test matrix: 60 ca sau triển khai

Mỗi case cần record **fixture ID synthetic, release/region, HTTP outcome, AS/cache calls, metric, exception class và business side effect**. Không chỉ assert status.

| ID | Probe | Kết quả bắt buộc |
| --- | --- | --- |
| **OPS-01** | Pod liveness | Process sống; không restart vì AS transient outage |
| **OPS-02** | Readiness theo policy | Không nhận protected traffic nếu không thể xác minh theo contract |
| **OPS-03** | Startup | Không chờ user token/AS active để bootstrap vô hạn |
| **OPS-04** | Release/config fingerprint | Đúng artifact/policy cohort |
| **OPS-05** | AS endpoint DNS/TLS | Đúng trusted AS, hostname verified |
| **OPS-06** | RS caller credential | AS caller auth thành công |
| **OPS-07** | AS caller secret sai | Dependency/auth error; không coi token user inactive |
| **OPS-08** | AS HTTP 200 active true | Token admission tiếp tục aud/exp/scope checks |
| **OPS-09** | AS HTTP 200 active false | 401 invalid token, no principal |
| **OPS-10** | AS HTTP 401/403 | Dependency/caller error, không negative-cache |
| **OPS-11** | AS timeout | Fail closed, bounded deadline |
| **OPS-12** | AS HTTP 429 | Bounded backoff, không retry storm |
| **OPS-13** | AS HTTP 5xx | Fail closed, dependency alert |
| **OPS-14** | AS malformed JSON/active type | Không tạo principal |
| **OPS-15** | Positive Bearer smoke | Raw header qua real filter chain, route allowed |
| **OPS-16** | Inactive Bearer smoke | 401, no business side effect |
| **OPS-17** | Wrong audience | 401/deny, kể cả scope string đúng |
| **OPS-18** | Missing scope | 403, không gọi token inactive |
| **OPS-19** | Wrong tenant/object | 403/404, no data leakage |
| **OPS-20** | Expired token | Reject dù cache record còn key |
| **OPS-21** | Wrong issuer | Reject; không dò AS tùy ý |
| **OPS-22** | Multi-audience recipient policy | Exact policy, không chỉ list membership |
| **OPS-23** | Multiple SecurityFilterChains | Protected route không bypass custom introspector |
| **OPS-24** | Custom introspector bean wiring | Actual chain gọi đúng bean |
| **OPS-25** | Gateway-to-backend | Strip client identity/audience headers |
| **OPS-26** | Direct backend access | Không bypass trusted authn boundary |
| **OPS-27** | L1 positive hit | Evidence fresh, vẫn kiểm audience/exp |
| **OPS-28** | L1 expired entry | Revalidate, không đếm usable hit |
| **OPS-29** | L2 positive hit | Namespace issuer/caller/resource/policy đúng |
| **OPS-30** | L2 wrong-context record | Reject + integrity/security alert |
| **OPS-31** | Negative cache hit | Deny nhanh, không authenticated |
| **OPS-32** | AS timeout cache behavior | Không cache timeout thành active true/false |
| **OPS-33** | Positive TTL vs exp | Không vượt exp |
| **OPS-34** | Positive TTL vs revoke budget | Không vượt approved freshness budget |
| **OPS-35** | Sliding TTL | Hit không reset absolute deadline |
| **OPS-36** | Revoke event | Tất cả RS regions từ chối trong SLO |
| **OPS-37** | Late positive cache write | CAS/tombstone ngăn stale resurrection nếu dùng |
| **OPS-38** | Redis failover | Không dùng record cũ vượt deadline |
| **OPS-39** | Redis optional outage | Direct AS verify nếu policy cho phép |
| **OPS-40** | Redis required ledger outage | Fail closed/approved alternate authority |
| **OPS-41** | Cache capacity/eviction | Bounded memory, no unbounded negative pollution |
| **OPS-42** | Cache codec/schema rollout | Không reuse projection cũ sai policy |
| **OPS-43** | Cache clear/cold start | AS load vẫn bounded, không bypass auth |
| **OPS-44** | Cross-RS cache | Orders token không accepted tại Billing |
| **OPS-45** | Issuer migration | Không cross-issuer cache reuse |
| **OPS-46** | Credential rotation | New caller credential pass trước retire old |
| **OPS-47** | Certificate rotation | TLS/mTLS verify không trust-all |
| **OPS-48** | DPoP proof missing | Reject, không downgrade Bearer |
| **OPS-49** | DPoP replay/ath/htu mismatch | Reject mỗi request dù cache hit |
| **OPS-50** | mTLS certificate mismatch | Reject cnf mismatch |
| **OPS-51** | Token exchange downstream | Token mới đúng audience/scope |
| **OPS-52** | Forward original wrong-aud token | Downstream reject |
| **OPS-53** | AS retry budget | Outbound attempts bounded |
| **OPS-54** | Connection pool saturation | Bounded queue/timeouts, no thread exhaustion |
| **OPS-55** | Circuit breaker open | Cache miss fail closed |
| **OPS-56** | Positive cache fresh + AS down | Chỉ cho dùng trong TTL/policy đã duyệt |
| **OPS-57** | Revocation probe timeout | Inconclusive, không tính là denied |
| **OPS-58** | Metric cardinality | Không có token/subject/fingerprint labels |
| **OPS-59** | Log/trace redaction | Không có Bearer/Basic/body/PII |
| **OPS-60** | Denied mutation request | DB/outbox/payment/queue không thay đổi |

**Ưu tiên gate bắt buộc:** OPS-08..14, OPS-15..24, OPS-27..40, OPS-44, OPS-46..50, OPS-53..60. Các case cần Redis/AS failure injection nên chạy trong staging hoặc môi trường test có kiểm soát, không tự gây outage trên production.

## 35. Ownership và on-call handoff

Post-deployment verification cần xác định **ai sở hữu quyết định** và ai có thể khôi phục từng lớp:

| Vai trò | Trách nhiệm |
| --- | --- |
| Release owner | Kết luận rollout gate, pause/promote/rollback |
| RS service owner | SecurityFilterChain, audience/scope/object policy, app config |
| Identity/AS owner | Introspection endpoint, client registration, active/revoke semantics |
| Platform/cache owner | Redis/L1 topology, TTL, eviction, invalidation, failover |
| Gateway/network owner | TLS, routing, header stripping, direct backend boundary |
| Security/on-call | Wrong audience acceptance, token leakage, fail-open, revocation breach |
| Observability owner | Metrics, dashboards, alerts, redaction, retention |

**Mỗi alert cần runbook và escalation path.** Ví dụ:

- AS HTTP 401 caller-auth → identity owner + RS credential owner.
- Wrong audience accepted → RS security owner + security on-call; stop rollout.
- Revocation lag vượt SLO → AS + cache/platform + affected RS owners.
- Redis down → cache owner; RS owner quyết định fail-closed theo policy.
- Sensitive token logging → security/privacy owner và service owner; hạn chế truy cập logs, thực hiện incident handling.

### Handoff record

Khi kết thúc ca trực, ghi:

1. Release/policy version đang chạy từng region.
2. Gate nào pass/fail/inconclusive.
3. AS/Redis/credential status và các rotation đang diễn ra.
4. Revocation freshness đo gần nhất, polling interval và confidence.
5. Cache TTL/namespace/version và known invalidation lag.
6. Alert đang mở, owner, next action và deadline.
7. Rollback artifact/config đã xác minh.

Không đưa raw access token, secret, private key hoặc principal dump vào handoff.

## 36. Severity và quyết định rollout

Phân loại severity theo **security impact trước availability impact**:

| Severity gợi ý | Ví dụ | Hành động |
| --- | --- | --- |
| **Critical** | Wrong-audience token accepted; revoked token accepted ngoài SLO; denied mutation có side effect; fail-open khi AS/Redis down | Stop rollout/contain ngay, incident response |
| **High** | Revocation lag gần/vượt budget; cross-RS cache contamination bị phát hiện nhưng chưa có confirmed acceptance; sender proof bypass | Pause rollout, giảm blast radius, điều tra ngay |
| **Medium** | AS caller HTTP 401/403 có canary impact; Redis errors tăng nhưng AS fallback còn an toàn; p99 vượt SLO | Pause hoặc hạn chế rollout, fix dependency |
| **Low** | Hit rate giảm có lý do TTL/traffic mix, dashboard panel thiếu nhưng security probes độc lập pass | Theo dõi, ghi issue và owner |
| **Inconclusive** | Probe timeout, telemetry mất, synthetic issuer unavailable, chưa xác định mọi regions | Không promote cho tới khi có bằng chứng |

**Không hạ severity vì request rate thấp hoặc không có customer complaint.** Một lỗi audience có thể bị khai thác trước khi metrics business cho thấy tác động.

### Quyết định promote/rollback

- **Promote:** tất cả security gates pass, dependency health đủ, SLO và revoke freshness pass, evidence đầy đủ.
- **Pause:** chưa có bằng chứng đủ, lỗi dependency có thể sửa trong canary, hoặc sample volume chưa đủ.
- **Rollback:** regression gắn với release mới, rollback artifact/config đã được kiểm tương thích và không hồi sinh lỗ hổng cũ.
- **Containment thay rollback:** nếu artifact cũ có lỗ hổng tương tự hoặc rollback không tương thích security state, cô lập traffic/disable affected operation theo incident plan.

## 37. Câu hỏi tự kiểm tra

1. Vì sao pod Ready không chứng minh custom opaque introspector đang được gọi?
2. Khác nhau giữa liveness, readiness, dependency health và synthetic auth probe là gì?
3. Vì sao không nên restart toàn bộ RS pods khi AS tạm thời unavailable?
4. Một negative probe 401 và positive probe 401 cùng lúc cho biết điều gì?
5. Vì sao smoke tests cần raw Bearer header qua real SecurityFilterChain?
6. Spring Security Test helper tạo opaque Authentication giả có thể bỏ qua lớp nào?
7. AS HTTP 200 active:false khác HTTP 401 do RS caller secret sai như thế nào?
8. Nếu AS trả active:true nhưng audience Billing, Orders phải làm gì?
9. Vì sao scope đúng không thay kiểm tra tenant/object owner?
10. Một cache hit positive còn TTL có chứng minh token chưa bị revoke ở AS không?
11. Cần đo timestamp nào để xác định revoke commit-to-last-denial?
12. Vì sao probe timeout không thể được tính là token denied?
13. Cache key cần tách những context nào khi nhiều RS dùng chung Redis?
14. Khi credential rotation, tại sao AS HTTP 401 thường là dependency/caller incident?
15. Vì sao không log Basic header hoặc raw token khi điều tra lỗi introspection?
16. Một release có thể thay đổi những gì ngoài code khiến behavior token thay đổi?
17. Vì sao shared cache giữa version cũ/mới cần policy/codec version?
18. Nếu Redis là authoritative revoke ledger, Redis outage có được fallback direct AS không?
19. DPoP proof cần được xác minh lúc nào khi token metadata đã cache hit?
20. Token Orders có thể forward sang Billing để giảm latency không? Vì sao?
21. Khi nào RFC 8693 Token Exchange phù hợp cho service-to-service?
22. Tại sao revoke original token không mặc nhiên revoke mọi exchanged token?
23. Những metric nào giúp phân biệt cache miss, AS inactive và AS outage?
24. Nếu hit rate tăng nhưng revocation lag vượt SLO, release có được promote không?
25. Nếu metrics/scrape down nhưng synthetic probes pass, cần quyết định thế nào?
26. Vì sao rollback code có thể không đủ nếu cache schema, secret hoặc revocation state đã đổi?
27. Hãy nêu ba assertion cần có cho một wrong-audience mutation request.
28. Tại sao cần kiểm tất cả pods/regions sau progressive rollout?
29. Thế nào là positive control và negative control trong post-deploy verification?
30. Một release report nên lưu những bằng chứng nào mà không lưu token/secret?

## 38. Checklist trước khi kết luận triển khai thành công

- [ ] Đúng image digest/release ID, JDK/Spring/HTTP client versions và config/policy version.
- [ ] Secret reference/certificate version đã mount đúng; không log secret value.
- [ ] AS URI là trusted HTTPS endpoint, TLS hostname/CA validation bật.
- [ ] RS introspection caller auth thành công từ mọi regions/pods.
- [ ] AS HTTP 200 active:false bị reject; AS caller HTTP 401/403 được phân loại riêng.
- [ ] Custom OpaqueTokenIntrospector nằm trong actual SecurityFilterChain.
- [ ] Smoke tests gửi raw Bearer header qua gateway/filter path thực.
- [ ] Positive token đúng audience/scope/owner được chấp nhận.
- [ ] Inactive/revoked, expired, wrong audience, wrong issuer và malformed metadata bị reject.
- [ ] Missing scope và wrong tenant/object bị deny đúng tầng.
- [ ] Denied request không tạo DB/outbox/payment/queue/external side effect.
- [ ] Cross-RS probes xác minh Orders/Billing/Inventory isolation.
- [ ] Gateway strips untrusted identity/audience headers; direct backend không bypass trust.
- [ ] L1/L2 cache key tách issuer, RS caller, expected resource và policy version.
- [ ] Positive TTL không vượt exp, absolute max TTL hoặc revoke budget; hit không reset TTL.
- [ ] Negative cache bounded và không lưu AS timeout/credential error thành inactive.
- [ ] Redis schema/codec, ACL/TLS, failover và invalidation state tương thích release.
- [ ] Revoke probe đo commit-to-last-denial ở mọi regions; timeout là inconclusive.
- [ ] Stale-fill race/late positive write được kiểm nếu kiến trúc dùng async invalidation.
- [ ] DPoP/mTLS proof được xác minh mỗi request, không downgrade Bearer.
- [ ] AS/Redis outage và circuit-open không tạo principal mặc định.
- [ ] Connection pool, retry, timeout và bulkhead trong budget; không retry amplification.
- [ ] Metrics/dashboard tách positive/negative/cache error/AS error/revoke lag.
- [ ] Metric labels/traces/logs không chứa raw token, fingerprint, PII hoặc secret.
- [ ] Actuator/Prometheus endpoint chỉ expose trên management boundary an toàn.
- [ ] Canary/progressive rollout gate pass; sample volume và stabilization window đủ.
- [ ] Rollback artifact/config/cache/secret compatibility đã được xác minh.
- [ ] Release evidence, alert owners, runbooks và handoff record đã lưu.

## 39. Ghi nhớ và tài liệu tham khảo

**Kiểm tra sau triển khai opaque token phải xác minh hệ thống đang chạy, không chỉ artifact đã build.** Dùng synthetic positive/negative probes qua raw Bearer request path; xác minh AS verdict, audience, scope, expiry, sender binding, cache context và object authorization; đo revoke commit-to-last-denial trên mọi RS regions. Readiness/liveness/dependency health cần tách nhau. AS caller HTTP 401, AS unavailable và token inactive là ba kết quả khác nhau. Cache hit không chứng minh token hiện chưa revoke; pod Ready không chứng minh SecurityFilterChain đúng; 401 không chứng minh request không gây side effect. **Chỉ promote khi security gates, dependency health, observability và SLO cùng đạt.**

**Tài liệu tiêu chuẩn và kỹ thuật:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, response, error, caching: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token Authentication*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Boot — *Actuator Endpoints and Health*: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- Spring Boot — *Actuator Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Micrometer — *Timers*: https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- Prometheus — *Query Functions*: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — *Histograms and Summaries*: https://prometheus.io/docs/practices/histograms/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- JUnit 5 — *User Guide*: https://docs.junit.org/current/user-guide/

