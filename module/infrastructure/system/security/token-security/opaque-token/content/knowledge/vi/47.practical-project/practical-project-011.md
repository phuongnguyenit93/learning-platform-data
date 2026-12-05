# Viết runbook vận hành cho hệ thống opaque access token

Một runbook vận hành tốt phải giúp on-call xác định **điều gì đang hỏng, ranh giới bảo mật nào bị ảnh hưởng, thao tác nào an toàn để khôi phục và bằng chứng nào xác nhận dịch vụ đã trở lại bình thường**. Với opaque access token, điểm khó là lỗi token, lỗi Authorization Server (AS), lỗi credential của Resource Server (RS), cache stale và lỗi authorization có thể cùng xuất hiện dưới một số HTTP status giống nhau. Runbook phải phân biệt được chúng trước khi người vận hành thay đổi policy hoặc mở quyền.

Bài thực hành này xây dựng runbook cho module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module học opaque access token trong OAuth 2.0, so sánh với JWT, introspection, scope, audience, expiry, revocation, caching và khả năng chịu lỗi. Đề bài của chương **Dự án thực hành** là **“Viết runbook vận hành”**: tạo bộ hướng dẫn có thể dùng khi trực ca, diễn tập, triển khai và xử lý incident cho một hệ thống RS dùng opaque token.

SPECIAL_NOTE được áp dụng: bài 459 trước đó đã vượt qua YAML và Markdown readback; phạm vi công việc là bài tiếp theo được giao này.

> **Nguyên tắc vận hành:** Không mở quyền để chữa dependency outage. Không coi AS timeout là token inactive. Không dùng stale positive ngoài freshness budget. Không log hoặc chia sẻ bearer token. Mọi thay đổi production phải có owner, approval, rollback path và kiểm tra security invariant sau thay đổi.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Lập service map, owner map, dependency map và escalation path.
2. Xác định invariant bảo mật phải giữ trong mọi trạng thái vận hành.
3. Đọc dashboard để phân biệt token invalid, authorization denial và dependency outage.
4. Triage sự cố AS, introspection, caller authentication, cache, revocation, audience và scope.
5. Thực hiện secret/certificate rotation theo quy trình overlap và verify.
6. Xử lý nghi ngờ token leakage mà không làm lộ thêm credential.
7. Khôi phục hệ thống sau failover, deployment regression hoặc telemetry incident.
8. Dùng PromQL, kubectl và synthetic probes theo hướng dẫn an toàn.
9. Thu thập evidence, giao ca, viết timeline và post-incident actions.
10. Kiểm thử runbook bằng các kịch bản tabletop và game day.

## 2. Phạm vi và giả định của runbook

Runbook dùng kiến trúc tham chiếu:

- Một hoặc nhiều OAuth 2.0 Authorization Server.
- Một hoặc nhiều Resource Server Spring Security dùng opaque-token introspection.
- AS introspection endpoint theo RFC 7662.
- RS xác thực chính nó với AS bằng client authentication đã được cấu hình.
- Có thể có L1 in-process cache và L2 distributed cache.
- API có scope/authority, audience/resource, expiry và domain authorization.
- Telemetry gồm metrics, logs, traces, security audit và synthetic probes.
- Deployment có nhiều pod/region và có quy trình change/incident management.

Đây là runbook mẫu. Trước khi áp dụng, điền tên service, namespace, dashboard, endpoint, owner, SLO và command thực tế của môi trường. **Không tự suy đoán endpoint, credential, cache TTL hoặc failover target từ ví dụ.** Các giá trị trong ngoặc vuông là placeholder cần được xác nhận bởi service owner.

## 3. Những điều runbook không được làm

| Không làm | Vì sao nguy hiểm | Hành động đúng |
| --- | --- | --- |
| Tắt introspection để API chạy tiếp | Mất kiểm tra trạng thái token | Khôi phục AS hoặc dùng cached evidence còn fresh theo policy |
| Chấp nhận mọi token khi AS timeout | Fail-open authentication | Fail closed khi không có evidence hợp lệ |
| Đổi expected audience cho token đang bị từ chối | Mở nhầm resource boundary | Điều tra resource mapping và token issuance |
| Bổ sung scope broad để sửa 403 | Mở quyền toàn hệ thống | Xác định permission tối thiểu và client owner |
| Tăng cache TTL không đánh giá revoke budget | Kéo dài cửa sổ dùng token đã revoke | Tính freshness và đánh giá risk trước change |
| Negative-cache AS timeout như inactive | Biến outage thành false token state | Tách dependency error khỏi inactive |
| Retry không giới hạn | Tạo retry storm và làm AS quá tải hơn | Deadline, bounded retry, backoff/jitter |
| Disable TLS validation để chữa handshake | Cho phép MITM | Sửa trust chain, hostname hoặc certificate |
| Copy raw token vào ticket/chat | Tạo thêm nơi credential bị lộ | Dùng synthetic fixture ID và event reference |
| Xóa log/audit khi có incident | Mất evidence | Preserve theo incident retention process |

## 4. Service map và thông tin phải điền trước khi trực

Runbook chỉ hữu ích khi người trực biết tìm đúng service và người chịu trách nhiệm. Duy trì bảng này trong tài liệu vận hành được quản lý của tổ chức:

| Mục | Giá trị cần điền | Owner |
| --- | --- | --- |
| Resource Server | [RS service name] | Service owner |
| Environment/region | [prod/staging, region] | Platform |
| Namespace/deployment | [namespace/deployment] | Platform |
| Expected issuer | [trusted issuer ID] | Identity |
| Expected audience/resource | [resource ID] | RS owner |
| Introspection endpoint alias | [approved endpoint reference] | Identity |
| RS client registration | [client registration reference] | Identity |
| Credential secret reference | [secret-manager reference] | Identity/platform |
| L1/L2 cache | [cache name, TTL policy] | RS/cache owner |
| Revocation freshness budget | [approved duration] | Security + service owner |
| AS availability/latency SLO | [SLO link] | Identity |
| RS auth SLO | [SLO link] | RS owner |
| Dashboard | [dashboard URL] | Observability |
| Synthetic probe | [probe name and fixture reference] | SRE/security |
| Audit store | [restricted audit location] | Security |
| On-call/escalation | [team/channel/pager reference] | Service owner |
| Change/incident record | [system URL] | Incident commander |

Không ghi secret value, private key, token hoặc thông tin xác thực vào bảng. Chỉ lưu reference tới secret manager và tài liệu truy cập được kiểm soát.

## 5. Owner và trách nhiệm

| Vai trò | Trách nhiệm trong incident |
| --- | --- |
| Incident commander (IC) | Xác định severity, điều phối, phê duyệt hành động rủi ro, cập nhật trạng thái |
| RS on-call | Kiểm filter chain, application, cache client, authorization và rollback |
| AS/Identity on-call | Kiểm introspection endpoint, token state, client registration, issuance và revocation |
| Platform/SRE | Kiểm network, DNS, TLS, pod, node, connection pool, Redis và regional failover |
| Security incident lead | Đánh giá token leakage, overprivilege, abuse và phạm vi ảnh hưởng |
| Observability owner | Dashboard, alert, trace/log pipeline, redaction và evidence |
| Business/domain owner | Xác nhận side effect, transaction state và tác động nghiệp vụ |

Một người có thể kiêm nhiều vai trò trong hệ thống nhỏ, nhưng incident phải có một IC rõ ràng. Người đang trực không tự thay đổi policy AS hoặc mở rộng audience/scope nếu chưa có owner phê duyệt.

## 6. Security invariants phải giữ

Các điều kiện sau là release/incident guardrail:

1. Không request nào được authorize chỉ vì AS không phản hồi.
2. Không principal nào được tạo từ introspection response malformed hoặc không xác thực được.
3. Token phải active, còn hiệu lực và dành cho đúng issuer/resource theo contract.
4. Scope/authority phải đủ cho operation hiện tại; unknown/broad scope không tự sinh quyền.
5. Tenant, object ownership, transaction limit và workflow state vẫn phải được kiểm.
6. Cache positive không vượt expiry, absolute TTL và revocation freshness budget.
7. Cache key/projection phải cô lập issuer, RS caller context, resource và policy version.
8. AS caller credential error phải được phân biệt với user token invalid.
9. Bearer token, client secret, proof material và private key không xuất hiện trong telemetry.
10. Request bị deny không tạo DB, payment, outbox hoặc queue side effect.

Nếu không thể chứng minh một invariant vẫn được giữ, áp dụng degraded mode đã phê duyệt hoặc fail closed. Không tự tạo ngoại lệ trong lúc incident.

## 7. SLI/SLO và ngưỡng phải điền

Không đặt một ngưỡng chung cho mọi môi trường. Trước khi trực, điền các giá trị được owner phê duyệt:

| SLI/SLO | Định nghĩa | Ngưỡng |
| --- | --- | --- |
| AS introspection availability | Tỷ lệ AS attempts có response hợp lệ | [AS availability SLO] |
| AS latency | p95/p99 theo resource/region | [latency budget] |
| RS auth resolution latency | Logical resolution theo source L1/L2/AS | [RS auth budget] |
| Dependency error rate | Timeout/5xx/429/TLS/caller-auth | [error budget] |
| Revocation freshness | Revoke commit tới last acceptance/first denial | [revocation budget] |
| Cache invalidation lag | Event publish tới cache apply | [invalidation budget] |
| Wrong-audience acceptance | Synthetic negative accepted | **0** |
| Forbidden-scope acceptance | Synthetic negative accepted | **0** |
| Revoked-token acceptance | Synthetic negative accepted ngoài budget | **0** |
| Audit delivery | Bắt buộc audit event được lưu bền vững | [audit delivery SLO] |

Security invariant có mục tiêu zero không nên được chuyển thành error budget cho phép sai. Một synthetic wrong-audience token được chấp nhận là sự cố bảo mật và release gate, dù traffic rất thấp.

## 8. Severity và cách kích hoạt incident

| Severity | Dấu hiệu | Hành động |
| --- | --- | --- |
| SEV-1 / Critical | Wrong-audience hoặc forbidden-scope token được accepted; revoked token tiếp tục được chấp nhận vượt budget; token/secret leak có khả năng bị khai thác; authorization fail-open | Kích hoạt incident ngay, IC + Security + Identity + RS |
| SEV-2 / High | AS unavailable diện rộng; RS caller credentials lỗi; nhiều RS không xác minh được token; revoke lag vượt budget nhưng chưa có acceptance được xác nhận | On-call response, escalation tới AS/Platform |
| SEV-3 / Medium | Cache/telemetry degraded có fallback an toàn; latency tăng nhưng security probes pass | Service owner điều tra, theo dõi SLO |
| SEV-4 / Low | Một client cấu hình sai, request bị deny đúng; alert đơn lẻ không ảnh hưởng SLO | Ticket cho client/owner, theo dõi |

Nếu có bằng chứng token được chấp nhận sai, nâng severity ngay cả khi dashboard latency/availability vẫn xanh.

## 9. Quy trình 5 phút đầu

1. **Acknowledge alert** và mở incident record; ghi thời điểm bắt đầu.
2. Xác định resource, region, pod cohort, release và request path bị ảnh hưởng.
3. Mở dashboard token security, AS dependency và synthetic probe.
4. Phân loại lỗi: token invalid, authorization deny, AS caller error, dependency unavailable, cache stale hay policy regression.
5. Kiểm tra synthetic positive/negative probes; không dùng token người dùng.
6. Gọi đúng owner theo service map; chỉ định IC nếu severity từ SEV-1/2.
7. Đóng băng thay đổi không liên quan; giữ nguyên evidence.
8. Chọn runbook tương ứng; không thay policy/scope/audience để thử.

### Checklist triage nhanh

- [ ] Có synthetic wrong-audience/wrong-scope/revoked probe nào pass sai không?
- [ ] AS trả HTTP 200 active false hay HTTP error?
- [ ] RS caller authentication có bị 401/403 không?
- [ ] AS timeout/5xx/429/TLS/DNS có tăng không?
- [ ] Cache source L1/L2/AS và invalidation lag ra sao?
- [ ] Sự cố chỉ ở một region/pod/release hay toàn fleet?
- [ ] Có deployment/config/secret rotation gần thời điểm incident không?
- [ ] Có side effect nghiệp vụ hoặc token leakage không?
- [ ] Ai là owner của bước tiếp theo và khi nào cập nhật trạng thái?

## 10. Decision tree phân loại sự cố

```mermaid
flowchart TD
    A["Alert / auth failure spike"] --> B{"Synthetic security invariant failed?"}
    B -- "Yes" --> C["SEV-1: contain, preserve evidence"]
    B -- "No" --> D{"AS introspection reachable?"}
    D -- "No" --> E["Dependency outage runbook"]
    D -- "Yes" --> F{"AS HTTP 401/403?"}
    F -- "Yes" --> G["RS caller-auth runbook"]
    F -- "No" --> H{"AS returned active=false?"}
    H -- "Yes" --> I["Token lifecycle / client issue"]
    H -- "No" --> J{"Audience or scope denied?"}
    J -- "Yes" --> K["Resource/policy mapping runbook"]
    J -- "No" --> L{"Cache stale/error?"}
    L -- "Yes" --> M["Cache/revocation runbook"]
    L -- "No" --> N["Response schema / application regression"]
```

Decision tree chỉ giúp chọn hướng điều tra; không thay thế kiểm tra evidence. Nếu nhiều nhánh cùng xảy ra, xử lý security invariant và blast radius trước, sau đó xử lý availability/performance.

## 11. Lệnh quan sát an toàn

Các lệnh dưới đây minh họa thao tác read-only với Kubernetes. Thay namespace/deployment bằng giá trị đã xác minh trong service map:

```bash
kubectl get pods,deployments,services,endpoints \
  -n "$NAMESPACE" \
  -l app="$RS_APP"

kubectl rollout status deployment/"$RS_DEPLOYMENT" \
  -n "$NAMESPACE"

kubectl rollout history deployment/"$RS_DEPLOYMENT" \
  -n "$NAMESPACE"

kubectl logs deployment/"$RS_DEPLOYMENT" \
  -n "$NAMESPACE" \
  --since=15m \
  --all-pods=true
```

Lưu ý:

- Dùng route template/reason enum khi tìm log; không tìm bằng raw token.
- Không bật debug HTTP wire logging cho introspection client nếu có thể in Authorization header/body.
- Không chạy lệnh dump Kubernetes Secret hoặc toàn bộ environment trong incident ticket.
- Không paste output có secret, cookie, token hoặc PII vào chat/ticket.
- Không restart/scale/rollout undo chỉ để “thử”; đó là change cần IC/service owner phê duyệt.

## 12. PromQL cơ bản cho triage

Tên metric là contract minh họa; xác minh tên thực tế tại Prometheus trước khi chạy.

### AS introspection rate theo resource

```promql
sum by (resource) (
  rate(oauth_introspection_as_http_attempts_total[5m])
)
```

### Dependency error rate

```promql
sum by (resource, error_class) (
  rate(oauth_introspection_dependency_errors_total[5m])
)
```

### AS caller authentication failures

```promql
sum by (resource) (
  rate(oauth_introspection_as_http_attempts_total{
    outcome="caller_auth_error"
  }[5m])
)
```

### Logical resolution p95

```promql
histogram_quantile(
  0.95,
  sum by (le, resource) (
    rate(oauth_introspection_resolution_duration_seconds_bucket[5m])
  )
)
```

### Cache lookup errors

```promql
sum by (tier, result) (
  rate(oauth_introspection_cache_lookups_total[5m])
)
```

Không kết luận “không có lỗi” khi query trả no data. Kiểm scrape health, sample count và deployment labels; traffic thấp có thể không đủ mẫu để tính percentile.

## 13. Runbook A — AS introspection unavailable hoặc timeout

**Kích hoạt khi:** AS endpoint không reachable, timeout/5xx/429 tăng, circuit breaker mở hoặc RS không lấy được verdict mới.

### Chẩn đoán

1. Xác định sự cố ở một AS region hay mọi region.
2. Kiểm DNS resolution, route/network policy, TLS handshake, certificate chain và hostname.
3. Kiểm AS health/latency/queue/connection pool theo dashboard Identity.
4. Kiểm RS outbound pool, connect/read timeout, pending acquire và retry amplification.
5. So sánh L1/L2 hit ratio, expiry và cache fallback.
6. Xác định synthetic probe active/revoked/wrong-audience; probe timeout là inconclusive.

### Hành động an toàn

- Dừng retry storm; dùng retry bounded, backoff/jitter và request deadline theo cấu hình đã duyệt.
- Nếu có cache positive còn fresh, chỉ dùng trong giới hạn policy và risk tier đã phê duyệt.
- Không dùng stale positive vượt absolute TTL/revocation freshness budget.
- Token chưa có cached evidence hợp lệ phải fail closed khi AS không thể xác minh.
- Tạm dừng hoặc degrade operation nhạy cảm nếu policy yêu cầu online verification.
- Chuyển sang AS region dự phòng chỉ khi endpoint đã nằm trong trusted configuration, có issuer/resource contract tương thích và TLS validation hợp lệ.

### Không làm

- Không tắt introspection.
- Không trả principal mặc định hoặc gán authenticated=true.
- Không đổi AS endpoint sang host chưa được phê duyệt.
- Không disable TLS hostname/certificate validation.
- Không tăng cache TTL tùy tiện.

### Recovery criteria

- AS endpoint reachable từ mọi RS region.
- Caller authentication thành công.
- p95/p99 trở về trong SLO.
- Positive, inactive, wrong-audience và revoked synthetic probes đều có kết quả đúng.
- Retry/circuit state ổn định, không còn queue/pool saturation.

## 14. Runbook B — AS trả HTTP 401/403 cho introspection

**Kích hoạt khi:** metric caller_auth_error tăng, đặc biệt sau secret/certificate rotation, client registration change hoặc deployment.

### Chẩn đoán

1. Xác định RS client registration reference và AS environment.
2. Kiểm credential reference/version đang được workload mount; không đọc hoặc in secret value.
3. Kiểm client authentication method đã cấu hình: client secret, private-key JWT, mTLS hoặc method khác theo contract.
4. Kiểm secret/certificate expiry, rotation overlap, clock skew nếu assertion có timestamp.
5. Kiểm AS client registration, allowed authentication method và endpoint audience/URL.
6. So sánh pod cohorts/release: chỉ pod cũ hay mới lỗi?

### Hành động

- Nếu rotation sai, dùng quy trình rollback/overlap đã được owner duyệt.
- Cập nhật client registration hoặc secret reference qua secret manager/change system.
- Restart/reload workload chỉ theo deployment procedure.
- Kiểm tra tất cả pods/regions sau rotation.
- Chạy synthetic introspection positive/negative probes.

### Không làm

- Không paste client secret hoặc Authorization Basic header vào terminal/chat.
- Không tạo client registration mới với quyền rộng để né lỗi.
- Không biến HTTP 401/403 của AS thành active=false.
- Không retry liên tục với credential sai.

### Recovery criteria

- AS caller-auth failures trở về zero.
- AS introspection active/inactive response được xử lý đúng.
- Synthetic wrong-audience và revoked probes vẫn bị từ chối.
- Không có secret cũ còn được sử dụng ngoài rotation overlap.

## 15. Runbook C — Introspection latency tăng hoặc retry amplification

**Kích hoạt khi:** p95/p99 AS latency vượt SLO, logical resolution chậm, số AS attempts tăng nhanh hơn logical resolutions hoặc outbound pool bị saturation.

### Chẩn đoán

1. So sánh latency theo region, resource và pod cohort.
2. Tách L1/L2 hit latency với remote AS latency.
3. Tính retry amplification: AS HTTP attempts chia logical remote introspection calls.
4. Kiểm DNS/TLS, connection pool pending acquire, max connections và timeout.
5. Kiểm AS queue/CPU/DB/token store và rate-limit response.
6. Kiểm deploy gần đây có làm cache bypass, cache namespace đổi hoặc retry policy thay đổi không.

### Hành động

- Giữ retry bounded; không retry lỗi caller authentication, malformed response hoặc token inactive.
- Dùng exponential backoff và jitter; giới hạn tổng request deadline.
- Kiểm circuit breaker và bulkhead để một AS chậm không chiếm hết request threads.
- Nếu cache còn fresh, dùng theo policy hiện hành; không tăng TTL để che latency.
- Nếu một region lỗi, route sang endpoint dự phòng đã phê duyệt; quan sát tải tăng ở region nhận traffic.
- Nếu AS bị overload, phối hợp Identity owner điều chỉnh rate/load; không tự tăng concurrency vô hạn.

### Recovery criteria

- Retry amplification về baseline.
- Pending connection acquire và in-flight calls trong budget.
- p95/p99 logical resolution và AS latency đạt SLO.
- Synthetic positive/negative probes pass trên các region.

## 16. Runbook D — Cache unavailable, stale hoặc invalidation lag

**Kích hoạt khi:** L1/L2 errors tăng, Redis unavailable, cache invalidation consumer lag vượt budget, hoặc revoked token vẫn được chấp nhận từ cache.

### Chẩn đoán

1. Xác định tier nào lỗi và ảnh hưởng pod/region nào.
2. Kiểm cache connectivity, TLS/auth, pool, memory, eviction và cluster health.
3. Kiểm cache namespace/key version: issuer, introspection caller context, expected resource và policy version có đủ không.
4. Kiểm positive entry absolute TTL, `exp`, `nbf`/time checks và revocation freshness cap.
5. Kiểm invalidation event publish/consume, duplicate/out-of-order delivery và consumer lag.
6. Kiểm late cache fill có ghi positive state cũ sau revoke/tombstone hay không.

### Hành động

- Nếu cache optional và AS khỏe, chuyển sang remote introspection theo fallback đã load-test; theo dõi AS load.
- Nếu cache cần thiết để giữ revoke policy hoặc AS đang overloaded, fail closed khi không đủ evidence.
- Invalidate namespace cụ thể bằng cơ chế đã được phê duyệt; tránh flush toàn cluster khi chưa đánh giá AS thundering herd.
- Chặn late positive write sau tombstone/revoke bằng version/CAS hoặc cơ chế tương đương đã triển khai.
- Khôi phục consumer lag và kiểm consistency giữa các regions.

### Không làm

- Không dùng stale-if-error vô hạn.
- Không dùng `sub` hoặc `client_id` làm cache key duy nhất.
- Không bỏ issuer/resource/caller context khỏi cache key để tăng hit rate.
- Không flush cache toàn hệ thống mà không có capacity plan và approval.

### Recovery criteria

- Cache hit/miss/error theo baseline.
- Invalidation lag dưới budget.
- Không có stale positive acceptance.
- AS fallback load không vượt capacity.
- Synthetic revoked token bị từ chối ở mọi region.

## 17. Runbook E — Revoked token vẫn được chấp nhận

**Kích hoạt khi:** synthetic revoked token hoặc evidence đáng tin cậy cho thấy request vẫn được chấp nhận sau revoke commit quá thời hạn cho phép.

### Chẩn đoán

1. Lấy revoke commit timestamp từ AS/audit source authoritative.
2. Xác định lần cuối token được chấp nhận và region/pod/resource tương ứng.
3. Phân loại source: L1 hit, L2 hit, AS response hay local principal/session cache.
4. Kiểm cache TTL/absolute deadline, sliding refresh, replica lag và invalidation lag.
5. Kiểm race condition: introspection active response bắt đầu trước revoke nhưng cache write hoàn tất sau revoke.
6. Kiểm token exchange/derived token, refresh grant hoặc session liên quan theo lifecycle AS.
7. Xác định request in-flight và side effects đã xảy ra.

### Containment

- Kích hoạt SEV-1, gọi Security, Identity, RS và IC.
- Dừng issuance liên quan nếu scope/client/grant có thể tiếp tục tạo token.
- Revoke token/grant/session theo khả năng AS và incident policy.
- Invalidate đúng cache namespace/tier bằng thao tác đã phê duyệt.
- Nếu không thể xác minh state authoritative, chặn operation nhạy cảm hoặc fail closed theo policy.
- Kiểm mọi region/pod; không chỉ một instance.

### Recovery criteria

- Synthetic token bị từ chối ở mọi region trong freshness budget.
- Không còn late positive cache write hoặc stale principal reuse.
- Derived token lifecycle đã được đánh giá.
- Side-effect audit và incident impact assessment hoàn tất.
- Root cause và regression test được ghi nhận.

**Probe timeout không phải bằng chứng token đã bị từ chối.** Ghi trạng thái inconclusive và tiếp tục điều tra bằng nguồn khác.

## 18. Runbook F — Wrong audience hoặc issuer bị tăng đột biến

**Kích hoạt khi:** `wrong_audience`/`wrong_issuer` tăng, token từ API này được gửi tới API khác hoặc synthetic negative probe được chấp nhận.

### Chẩn đoán

1. Xác định RS đang dùng expected issuer/resource nào từ trusted configuration.
2. Kiểm token issuance request, resource indicator/audience mapping và client registration.
3. Kiểm gateway routing, service mesh và downstream token forwarding.
4. Kiểm introspection response schema: audience là string hay array theo AS contract.
5. Kiểm cache key có tách expected resource/RS context không.
6. Kiểm token exchange flow: subject token, actor, target resource và scope.

### Hành động

- Nếu token gửi nhầm resource, sửa caller/downstream token acquisition.
- Nếu AS cấp audience sai, dừng issuance policy lỗi và phối hợp Identity owner.
- Nếu RS expected audience bị thay đổi do deployment, rollback config theo approval.
- Nếu cache cross-resource contamination, disable cache namespace bị lỗi theo phương án đã duyệt và force trusted introspection/fail closed.
- Với synthetic wrong-audience acceptance, stop rollout và mở security incident.

### Không làm

- Không thêm audience của API khác vào allowlist để hết 401.
- Không chấp nhận token chỉ vì scope trông có vẻ phù hợp.
- Không sửa `aud` trong principal sau introspection.
- Không dùng audience từ request header/query làm expected audience.

## 19. Runbook G — Scope thiếu, scope lạ hoặc quyền quá rộng

**Kích hoạt khi:** 403 tăng sau policy release, scope unknown/broad xuất hiện, hoặc client có quyền vượt use case.

### Chẩn đoán

1. Xác định operation/route template và required authority.
2. Kiểm granted scope trong AS audit/test fixture; không dump raw token.
3. Kiểm client allowlist, grant type, consent/subject entitlement và resource mapping.
4. Kiểm scope registry version giữa AS và RS.
5. Kiểm authority converter có prefix/mapping đúng, không tạo role từ unknown scope.
6. Kiểm method security, route matcher và domain policy có khác nhau không.

### Hành động khi thiếu scope hợp lệ

- Xác nhận business owner thực sự cần permission.
- Cấp scope hẹp cho đúng client/resource theo change process.
- Kiểm consent/step-up nếu delegated flow yêu cầu.
- Chạy positive và negative tests trước khi promote.

### Hành động khi overprivilege

- Dừng cấp scope broad ở AS.
- Xác định token đã cấp trong cửa sổ ảnh hưởng.
- Revoke token/grant/session hoặc chờ expiry theo incident policy; thay allowlist không tự thu hẹp token cũ.
- Invalidate cached authority projection và kiểm derived tokens.
- Thêm regression tests cho wildcard, unknown scope và route mới.

### Không làm

- Không cấp `*`, `admin` hoặc `full_access` để sửa một 403.
- Không map unknown scope thành role.
- Không đổi semantics của scope cũ mà không version/migrate.
- Không dùng `authenticated()` thay cho authority check ở route cần permission cụ thể.

## 20. Runbook H — Nghi ngờ opaque access token bị lộ

**Kích hoạt khi:** bearer token xuất hiện trong log, trace, ticket, browser history, command output, proxy capture hoặc hệ thống bên ngoài không được phép.

### Containment

1. Không copy/paste hoặc mở lại raw token để xác minh.
2. Ghi event ID, source system, timestamp, token owner/client reference nếu có sẵn từ audit an toàn.
3. Hạn chế quyền truy cập vào log/trace/index chứa credential.
4. Phối hợp AS owner revoke token/grant/session liên quan.
5. Nếu client credential cũng bị lộ, rotate riêng client secret/certificate theo runbook rotation; token leak đơn lẻ không tự động có nghĩa client secret đã lộ.
6. Kiểm token đã được dùng ở resource nào, operation nào và trong khoảng thời gian nào.
7. Kiểm access logs/audit/outbox cho hành động nhạy cảm; preserve evidence theo policy.

### Recovery

- Xác minh token bị revoke/inactive qua synthetic/approved probe, không đưa token vào telemetry.
- Xác định và xóa/contain các bản sao telemetry theo incident/privacy process.
- Thêm redaction ở source, proxy, tracing instrumentation và exception path.
- Chạy canary-secret scan và regression tests.
- Đánh giá notification/compliance theo quy trình tổ chức.

### Phân biệt credential

| Dữ liệu bị lộ | Hành động |
| --- | --- |
| Một access token | Revoke token/grant/session theo policy; điều tra usage |
| Refresh token | Revoke token family/grant/session và đánh giá reuse |
| RS client secret | Rotate secret, kiểm AS client registration và workload mounts |
| mTLS private key | Revoke/replace certificate/key pair theo PKI process |
| DPoP private key | Revoke/bindings hoặc credential theo sender-constraining design |
| Log/trace chứa token | Contain telemetry copies, revoke affected token và sửa redaction |

Không giả định revoke original token tự động revoke mọi exchanged/derived token. Kiểm lifecycle thực tế của AS.

## 21. Runbook I — Secret hoặc certificate rotation

**Kích hoạt khi:** sắp hết hạn, bị lộ, AS caller-auth failures tăng hoặc rotation change được lên lịch.

### Trước rotation

- Xác nhận owner, change window, rollback owner và secret-manager reference.
- Kiểm AS hỗ trợ overlap hai credential/certificate trong khoảng chuyển đổi hay không.
- Kiểm client authentication method và certificate trust/hostname.
- Xác nhận pods/regions dùng secret reference/version nào mà không in secret value.
- Chuẩn bị synthetic introspection probe và alert caller-auth.

### Thực hiện

1. Tạo credential mới qua secret manager/PKI process.
2. Cập nhật AS registration/trust trước hoặc theo đúng thứ tự overlap đã được owner xác nhận.
3. Cập nhật workload reference qua deployment pipeline.
4. Roll out theo cohort/canary nếu kiến trúc hỗ trợ.
5. Kiểm AS caller-auth outcome từ từng pod/region.
6. Chạy positive, inactive, wrong-audience và revoked probes.
7. Chỉ thu hồi credential cũ sau khi toàn fleet đã dùng credential mới và overlap window kết thúc.

### Rollback

- Dùng credential cũ chỉ khi nó chưa bị revoke/compromise và IC/Identity owner phê duyệt.
- Nếu credential cũ bị lộ, không rollback về credential đó; sửa registration/secret distribution theo recovery plan.
- Không nới scope hoặc tạo client registration rộng để bypass rotation.

### Recovery criteria

- Caller-auth failures bằng zero.
- Toàn fleet dùng credential version mới.
- Certificate chain/hostname/TLS validation pass.
- Credential cũ bị retire/revoke đúng lịch.
- Audit record có change ID, actor và timestamp, không có secret value.

## 22. Runbook J — AS regional failover

**Kích hoạt khi:** một AS region mất kết nối, latency tăng mạnh hoặc Identity owner yêu cầu chuyển traffic.

### Điều kiện trước failover

- Endpoint dự phòng đã được đăng ký trong trusted configuration.
- Issuer/resource semantics, token store replication và revocation state tương thích.
- RS client authentication được chấp nhận ở region dự phòng.
- TLS certificate, hostname và network path đã được kiểm tra.
- Có capacity plan cho tải tăng và rollback route.

### Thực hiện

1. IC/Identity owner xác nhận failover target và phạm vi.
2. Chuyển traffic theo routing mechanism đã được phê duyệt.
3. Kiểm caller-auth, HTTP outcome và latency từ mỗi RS region.
4. Chạy positive, inactive, wrong-audience và revoked synthetic probes.
5. Kiểm revocation state có nhất quán sau replication/failover không.
6. Theo dõi rate-limit, connection pool, AS queue và cache fallback.

### Không làm

- Không đổi issuer trust hoặc expected audience chỉ để endpoint mới trả active.
- Không dùng AS host tùy ý chưa được phê duyệt.
- Không giả định token state replicate đồng bộ nếu chưa có bằng chứng.
- Không fail open khi failover target cũng unavailable.

### Recovery/rollback

- Chỉ fail back khi primary ổn định và Identity owner xác nhận replication/state.
- Chuyển traffic theo cohort, kiểm probes và latency từng bước.
- Giữ audit record về thời điểm, route, approver và kết quả.

## 23. Runbook K — Deployment hoặc configuration regression

**Kích hoạt khi:** lỗi bắt đầu ngay sau release, config change, dependency upgrade hoặc feature flag update.

### Chẩn đoán

1. So sánh error rate/latency theo release cohort và pod version.
2. Kiểm change log: introspection URI, caller auth method, audience, authority converter, cache key/TTL, timeout/retry, TLS trust và filter chain.
3. Kiểm deployment rollout status và pod readiness.
4. Kiểm có bean introspector khác được gắn vào SecurityFilterChain hay không.
5. Kiểm 401, 403, 5xx và synthetic probe outcome riêng.

### Hành động

- Nếu regression rõ ràng, IC/service owner phê duyệt rollback về artifact/config version đã biết tốt.
- Rollback theo cohort; không rollback secret đã compromise hoặc certificate đã bị revoke.
- Sau rollback, chạy probes qua raw Bearer request trên filter chain thật.
- Nếu issue do policy/config, dùng change fix có review; không thay trực tiếp trên pod.

### Recovery criteria

- Release cohort ổn định.
- Security negative probes pass.
- Không có unauthorized route/authority mapping.
- AS caller auth, cache và latency trở về baseline.

## 24. Runbook L — Clock skew, expiry hoặc not-before bất thường

**Kích hoạt khi:** expired/not-yet-valid tăng bất thường, assertion authentication thất bại hoặc các region có kết quả thời gian khác nhau.

### Chẩn đoán

1. So sánh system time/NTP synchronization của RS pods, nodes và AS.
2. Kiểm clock skew giữa regions và container hosts.
3. Kiểm token expiry/not-before metadata theo AS contract bằng synthetic fixture; không dump token.
4. Kiểm timezone chỉ ở tầng hiển thị; timestamp logic nên dùng UTC/epoch.
5. Kiểm có thay đổi leeway/clock tolerance gần đây không.

### Hành động

- Khôi phục time synchronization qua platform owner.
- Dùng clock tolerance đã được policy phê duyệt; không tăng leeway tùy tiện.
- Kiểm expiry enforcement vẫn fail closed.
- Reissue synthetic token sau khi clock ổn định và kiểm từng region.

Không kéo dài token lifetime hoặc bỏ qua expiry/not-before để che clock drift. Ghi nhận time offset và affected pod cohort.

## 25. Runbook M — AS rate limit hoặc traffic spike

**Kích hoạt khi:** AS trả 429, introspection request rate tăng đột biến hoặc retry amplification gây overload.

### Chẩn đoán

- Tách tăng traffic thật khỏi cache bypass, token churn, retry storm hoặc bot/abuse.
- Kiểm source L1/L2/AS, cache hit ratio và số logical resolution.
- Kiểm deploy vừa thay TTL, cache namespace, audience context hoặc token acquisition frequency.
- Kiểm caller/client class và resource có bị lệch bất thường; chỉ dùng label bounded.
- Kiểm AS quota, connection pool, rate-limit headers theo contract.

### Hành động

- Giảm retry và giữ deadline/backoff/jitter.
- Dùng cache evidence còn fresh theo security policy; không mở rộng stale window.
- Phối hợp AS owner về quota/capacity và traffic shaping.
- Chặn abuse ở gateway/WAF theo policy riêng; không chặn client hợp lệ theo cách làm hỏng token validation.
- Cân nhắc admission control cho non-critical operation đã được business owner phê duyệt.

### Không làm

- Không tăng rate limit vô hạn.
- Không bỏ introspection hoặc audience/scope checks.
- Không cache mọi token invalid/unknown trong thời gian dài nếu điều đó gây denial-of-service cho user hợp lệ.
- Không tạo metric labels theo IP hoặc client-supplied arbitrary string.

## 26. Runbook N — AS cấp token sai scope/resource

**Kích hoạt khi:** audit/monitoring phát hiện granted scope vượt client allowlist, token có audience sai hoặc client credentials được cấp user-level scope.

### Containment

1. Kích hoạt security incident và xác định policy version/client/grant/resource.
2. Dừng issuance rule/default scope gây lỗi.
3. Truy vấn AS audit/token inventory bằng trusted metadata; không export opaque handles.
4. Xác định token đã cấp trong khoảng ảnh hưởng và derived/exchanged tokens.
5. Revoke token/grant/session theo incident policy.
6. Invalidate cached authority projections và kiểm mọi RS.
7. Kiểm operation đã thực hiện và side effects.

### Recovery

- Sửa allowlist/intersection tại AS.
- RS từ chối broad/unknown scope và wrong audience.
- Chạy issuance tests và raw Bearer integration tests.
- Kiểm client credentials, delegated grants, consent và resource indicators.
- Chỉ resume issuance sau khi Identity/Security owner approve.

**Thay allowlist chỉ ngăn lần cấp sau; không tự làm token đã phát hành hẹp lại.**

## 27. Runbook O — Telemetry hoặc audit pipeline unavailable

**Kích hoạt khi:** metrics scrape/export down, trace collector unavailable, log sink lag hoặc audit outbox không drain.

### Chẩn đoán

1. Xác định telemetry component và data class bị ảnh hưởng.
2. Kiểm exporter/collector queue, backpressure, network, TLS/auth và backend health.
3. Xác định application có đang block request threads khi export hay không.
4. Kiểm audit outbox lag, durable storage và delivery retry.
5. Kiểm redaction/config change gần đây.

### Hành động

- Khôi phục exporter/collector theo platform runbook.
- Giữ queue/retry bounded và tránh memory growth.
- Nếu metrics/logs tạm mất, dùng application health, AS/RS probes và approved read-only checks.
- Nếu audit event bắt buộc không thể persist, thực hiện business action theo explicit audit-failure policy; nếu policy yêu cầu evidence trước mutation thì chặn mutation.
- Không tắt authorization hoặc security logging chỉ để tăng throughput.

### Recovery criteria

- Scrape/export trở lại, queue drain trong budget.
- Audit event không mất/duplicate theo delivery contract.
- Redaction scan pass.
- Auth positive/negative probes pass; telemetry recovery không thay đổi authorization outcome.

## 28. Runbook P — Synthetic probe thất bại hoặc không có dữ liệu

**Kích hoạt khi:** probe alert, probe no-data hoặc một region không có sample.

### Phân loại

- **Fail:** probe có response xác định nhưng khác expected result.
- **Inconclusive:** probe timeout, network error hoặc không xác định được RS outcome.
- **No data:** scheduler/exporter/scrape không cung cấp sample.
- **Pass:** positive/negative expectation đúng.

### Hành động

1. Kiểm scheduler, fixture lifecycle, credential reference và probe runner health.
2. Kiểm probe đang gọi đúng environment/resource/region.
3. Không tính timeout/no-data là token denial.
4. Chạy lại probe với rate thấp sau khi loại trừ fixture error.
5. Nếu security invariant fail, mở incident; nếu inconclusive, kiểm dependency bằng kênh độc lập.
6. Kiểm synthetic token đã cleanup/revoke sau test.

Một dashboard không có sample không được hiển thị xanh như thể security check đã pass. Dùng trạng thái unknown hoặc no-data rõ ràng.

## 29. Runbook Q — Cache/AS recovery sau outage

Sau khi dependency trở lại, không đẩy toàn bộ request vào AS cùng lúc:

1. Xác nhận AS capacity, token store và cache tier khỏe.
2. Giữ retry/backoff và circuit half-open theo policy.
3. Mở traffic theo cohort/region; quan sát AS attempts và queue.
4. Cho cache warm dần bằng traffic/probe có kiểm soát.
5. Kiểm late invalidation events và tombstones trước khi chấp nhận positive cache fill.
6. Chạy revoke freshness probes; không giả định cache đã đồng bộ.
7. Kiểm error rate, p95/p99, pool saturation và fail-closed outcomes.
8. Chỉ đóng incident khi probes pass và SLO ổn định qua observation window.

Không chạy một job introspect hàng loạt mọi token để “warm cache” nếu chưa có capacity approval và token-state consistency plan.

## 30. Change management và rollback checklist

Mọi thay đổi ảnh hưởng token validation cần có:

- Change ID, owner, approver và maintenance window.
- Mục tiêu/giả thuyết và expected security impact.
- Components: AS policy, client registration, RS config, cache schema, credential, routing, telemetry.
- Pre-change dashboard snapshot và baseline probes.
- Canary scope/resource/client cohort.
- Positive và negative acceptance criteria.
- Rollback artifact/config và điều kiện kích hoạt rollback.
- Kiểm secret/certificate overlap và rollback eligibility.
- Post-change verification ở tất cả regions.

### Những thay đổi cần security review

- Expected issuer/audience/resource.
- Scope registry, client allowlist, default scope hoặc consent.
- Introspection endpoint/caller authentication method.
- Cache key, positive TTL, invalidation, stale-if-error.
- Retry/circuit breaker/failover behavior.
- Authority converter, filter chain, route matcher và method security.
- Token binding/proof validation.
- Log/trace redaction, audit retention và access control.

### Rollback không đồng nghĩa phục hồi an toàn

Rollback chỉ được thực hiện nếu artifact/config cũ vẫn an toàn. Không rollback credential đã compromise, certificate đã revoke hoặc policy đã được thay để ngăn quyền vượt mức. Trong trường hợp đó, cần forward-fix hoặc containment plan.

## 31. Incident communication và status update

Update phải ngắn, có thời điểm và evidence. Không gửi token, secret, claims hoặc PII vào channel chung.

### Mẫu status update

```text
[UTC timestamp] [SEV] [service/resource] [region]

Impact:
- User/API impact:
- Security invariant status:

Current evidence:
- AS outcome/latency:
- Cache source/freshness:
- Synthetic probe status:
- Affected release/region:

Actions:
- Completed:
- In progress:
- Next checkpoint:

Owners:
- Incident commander:
- AS/Identity:
- RS/Platform:
- Security:

Risks / unknowns:
- ...
```

### Mẫu handoff

- Incident ID và severity hiện tại.
- Điều đã biết và điều chưa biết.
- Security invariants đã kiểm và kết quả.
- Region/pod/client/resource bị ảnh hưởng.
- Thao tác đã thực hiện, approver và timestamp.
- Token/credential nào đã revoke/rotate theo reference ID, không ghi value.
- Probe/metric tiếp theo cần quan sát.
- Owner và thời điểm checkpoint tiếp theo.

## 32. Evidence và incident timeline

Tạo timeline từ các nguồn authoritative:

| Timestamp (UTC) | Event | Source | Evidence reference | Owner |
| --- | --- | --- | --- | --- |
| T0 | Alert fired | Monitoring | Alert ID | On-call |
| T1 | Incident declared | Incident system | Incident ID | IC |
| T2 | First failing probe | Synthetic runner | Probe run ID | SRE |
| T3 | AS/cache/RS diagnosis | Metrics/logs/audit | Query/run IDs | Component owner |
| T4 | Containment approved | Incident record | Approval ID | IC/Security |
| T5 | Change/revoke executed | AS/change audit | Change/event ID | Identity |
| T6 | Recovery probes pass | Synthetic runner | Probe run IDs | SRE |
| T7 | Incident resolved | Incident system | Resolution note | IC |

Giữ timestamp UTC, correlation ID và reference tới evidence store. Không đưa raw token, secret hoặc payload vào timeline.

## 33. Post-incident review

Trong review, trả lời:

1. Trigger và user/security impact thực tế là gì?
2. Invariant nào được giữ, invariant nào bị vi phạm?
3. Thời gian detect, contain, recover và revoke freshness thực tế?
4. Vì sao dashboard/alert/runbook không phát hiện sớm hơn?
5. Cache/AS failover/retry có làm blast radius tăng không?
6. Có token, secret hoặc PII bị ghi vào telemetry không?
7. Có business side effect, cross-resource access hoặc cross-tenant access không?
8. Client registration, scope/audience, deployment hoặc rotation nào liên quan?
9. Những action nào có owner, due date và test acceptance?

Phân biệt root cause, contributing factors và detection gaps. Không chỉ ghi “operator error”; runbook, alert, automation và change control cũng phải được đánh giá.

## 34. Game day: diễn tập có kiểm soát

Diễn tập trên staging hoặc môi trường chaos được phê duyệt, dùng synthetic client/token:

- AS timeout/5xx.
- AS caller credential invalid.
- Redis/L2 unavailable.
- Cache invalidation consumer lag.
- Revoked token được giữ trong positive cache.
- Wrong audience hoặc unknown scope.
- Secret/certificate rotation.
- AS regional failover.
- Telemetry exporter down.
- Probe scheduler no-data.

Trước mỗi bài diễn tập:

1. Chỉ định game-day commander và rollback owner.
2. Xác định blast radius và stop condition.
3. Dùng fixture synthetic và route không gây side effect.
4. Thông báo người liên quan và change window.
5. Ghi expected signal, expected decision và recovery criteria.
6. Dừng ngay nếu security invariant thực tế bị vi phạm ngoài phạm vi diễn tập.

Sau diễn tập, cập nhật runbook dựa trên thao tác thật sự dùng được; xóa placeholder đã được owner xác nhận và gắn link dashboard/alert thật trong tài liệu vận hành chính thức.

## 35. Ma trận 40 tình huống kiểm thử runbook

Mỗi test phải có fixture synthetic, expected owner/action, expected decision, evidence reference và side-effect assertion. Chạy trên staging hoặc game-day environment đã được phê duyệt.

| ID | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| **OPS-01** | AS introspection timeout | Fail closed khi không có cached evidence còn fresh |
| **OPS-02** | AS HTTP 5xx | Dependency error riêng, không token inactive |
| **OPS-03** | AS HTTP 429 | Bounded backoff, không retry storm |
| **OPS-04** | AS HTTP 401 do RS credential sai | Caller-auth incident, không negative-cache token |
| **OPS-05** | AS HTTP 403 | Kiểm registration/permission của RS caller |
| **OPS-06** | TLS certificate expired | Fail closed, sửa trust/rotation; không disable validation |
| **OPS-07** | DNS/network partition tới AS | Phân vùng ảnh hưởng, không chuyển endpoint tùy ý |
| **OPS-08** | AS region failover | Trusted endpoint, issuer/resource và revocation probes pass |
| **OPS-09** | AS p95 tăng | Tách cache latency, AS latency và pool saturation |
| **OPS-10** | Retry amplification tăng | Bounded retry/backoff/circuit breaker |
| **OPS-11** | L1 cache unavailable | Fallback theo policy hoặc fail closed |
| **OPS-12** | L2/Redis unavailable | Không bypass security checks |
| **OPS-13** | Cache invalidation lag vượt budget | Alert, owner và containment rõ |
| **OPS-14** | Late positive cache fill sau revoke | Không resurrect stale positive |
| **OPS-15** | Sliding TTL vượt absolute TTL | Regression test fail |
| **OPS-16** | Revoked token được chấp nhận ngoài budget | SEV-1, revoke/invalidate, probe mọi region |
| **OPS-17** | Probe timeout trong revoke test | Inconclusive, không tính là denial |
| **OPS-18** | Token hết hạn | Deny; không tăng clock leeway tùy tiện |
| **OPS-19** | Clock skew giữa regions | Phát hiện offset, khôi phục NTP |
| **OPS-20** | Wrong audience | Reject; không thêm audience để chữa |
| **OPS-21** | Wrong issuer | Reject; chỉ trusted issuer |
| **OPS-22** | Missing scope | 403/deny theo contract |
| **OPS-23** | Unknown/broad scope | Không tạo authority |
| **OPS-24** | AS cấp scope quá rộng | Dừng issuance, xác định token cũ và revoke |
| **OPS-25** | Tenant/object policy deny | Không có side effect |
| **OPS-26** | Secret rotation một phần pods | Caller-auth alert theo cohort, rollout/rollback có kiểm soát |
| **OPS-27** | Credential cũ đã compromise | Không rollback về credential cũ |
| **OPS-28** | Access token bị lộ trong log | Contain log, revoke token, redaction fix |
| **OPS-29** | RS client secret bị lộ | Rotate secret và kiểm AS registration |
| **OPS-30** | Derived token còn active sau original revoke | Đánh giá lifecycle riêng và revoke theo policy |
| **OPS-31** | Deployment đổi introspector bean | Raw Bearer integration test phát hiện filter-chain regression |
| **OPS-32** | Rollback về config cũ | Chỉ khi artifact/config cũ vẫn an toàn |
| **OPS-33** | Telemetry exporter down | Auth không fail open; export error có thể quan sát |
| **OPS-34** | Audit sink unavailable | Durable outbox hoặc chặn mutation theo audit policy |
| **OPS-35** | Trace capture Authorization header | Redaction test fail và incident được kích hoạt |
| **OPS-36** | Metric label chứa token/subject/tenant | Cardinality/privacy test fail |
| **OPS-37** | Probe scheduler no-data | Trạng thái unknown/no-data, không báo xanh |
| **OPS-38** | Synthetic positive/negative probes | Tất cả expected outcomes đúng |
| **OPS-39** | Recovery sau AS outage | Mở traffic theo cohort, tránh thundering herd |
| **OPS-40** | Incident handoff | Timeline, owner, evidence reference và next checkpoint đầy đủ |

**Release gate:** OPS-01..08 (dependency/identity), OPS-11..17 (cache/revocation), OPS-20..25 (authorization correctness), OPS-26..30 (credential/leak/lifecycle), OPS-31..40 (change/telemetry/recovery). Bất kỳ test nào chấp nhận wrong-audience, forbidden-scope hoặc revoked token ngoài budget đều phải chặn promote và mở incident theo severity.

## 36. Checklist trước khi nhận ca trực

- [ ] Biết RS/AS owner, on-call và escalation path.
- [ ] Có dashboard link và synthetic probe runner reference.
- [ ] Biết expected issuer/audience/resource và scope registry owner.
- [ ] Biết introspection endpoint alias và RS client registration reference.
- [ ] Biết credential secret reference, expiry/rotation window; không cần xem secret value.
- [ ] Biết L1/L2 cache tier, absolute TTL và revocation freshness budget.
- [ ] Biết AS/RS SLO và error budget.
- [ ] Biết severity, IC và incident record system.
- [ ] Có read-only access tới metrics/logs/traces/audit phù hợp.
- [ ] Biết log/trace redaction policy và nơi báo cáo suspected leak.

## 37. Checklist khi đóng incident

- [ ] Security invariants được kiểm lại bằng synthetic positive/negative probes.
- [ ] Không còn wrong-audience/forbidden-scope/revoked-token acceptance.
- [ ] AS caller authentication và TLS hoạt động ở mọi pod/region.
- [ ] Cache freshness/invalidation lag trong budget.
- [ ] AS retry/pool/circuit state ổn định.
- [ ] Không còn side effect chưa đánh giá.
- [ ] Token/grant/session/credential cần revoke/rotate đã được xử lý theo audit.
- [ ] Telemetry/audit pipeline đã phục hồi và không chứa credential.
- [ ] Evidence/timeline/change approvals được lưu bằng reference.
- [ ] Owner, due date và regression test cho từng follow-up đã được gán.
- [ ] Status update cuối và handoff hoàn tất.

## 38. Mẫu runbook con để bổ sung cho từng môi trường

Mỗi service nên giữ một bản runbook triển khai cụ thể theo mẫu:

```text
Title:
Service / environment / region:
Owner / on-call:
Severity / alert:
Impact:
Security invariants:
Prerequisites / access:
Dashboard / queries:
Read-only diagnosis:
Decision tree:
Approved containment:
Actions requiring approval:
Actions prohibited:
Rollback / recovery:
Synthetic positive probe:
Synthetic negative probes:
Recovery criteria:
Evidence references:
Last tested / game-day date:
Runbook owner / review date:
```

Runbook con chỉ được đánh dấu ready khi placeholder đã được owner xác nhận, command đã được thử trên môi trường phù hợp và recovery criteria có thể quan sát.

## 39. Câu hỏi tự kiểm tra

1. Một runbook vận hành opaque token phải trả lời những câu hỏi nào?
2. Vì sao AS HTTP 401 khác introspection trả `active:false`?
3. Vì sao AS timeout không được biến thành inactive token?
4. Khi AS unavailable, điều kiện nào cho phép dùng cached positive evidence?
5. Vì sao không được dùng stale positive vô hạn?
6. Những invariant nào phải giữ trong mọi degraded mode?
7. Ai là incident commander và ai phê duyệt thay đổi security policy?
8. Vì sao phải có service map và secret reference trước khi trực?
9. Khi nào lỗi AS cần SEV-1, khi nào là SEV-2?
10. Năm phút đầu của triage cần làm gì?
11. Làm sao phân biệt dependency outage, caller-auth failure và token invalid?
12. Retry amplification là gì và xử lý thế nào?
13. Vì sao không tăng connection concurrency vô hạn?
14. Khi cache unavailable, điều kiện nào cho phép fallback sang AS?
15. Vì sao cache key phải tách issuer/resource/caller/policy context?
16. Làm sao phát hiện late positive write sau revoke?
17. Đo revocation freshness cần timestamp nào?
18. Vì sao probe timeout là inconclusive?
19. Vì sao không thêm audience của API khác để chữa 401?
20. Khi thiếu scope hợp lệ, quy trình cấp quyền nên đi qua ai?
21. Khi overprivilege, vì sao thay allowlist chưa đủ?
22. Access token leak khác client secret leak thế nào?
23. Khi nào cần revoke token, khi nào cần rotate client credential?
24. Vì sao không rollback về credential đã compromise?
25. AS regional failover cần kiểm tra issuer/resource/replication nào?
26. Vì sao phải test raw Bearer qua SecurityFilterChain thật sau deployment?
27. Liveness/readiness khác synthetic auth probe thế nào?
28. Khi audit sink unavailable, quyết định mutation phải dựa vào policy nào?
29. Vì sao no-data không được báo xanh?
30. Recovery sau outage cần tránh thundering herd ra sao?
31. Incident update tối thiểu phải có những trường nào?
32. Evidence timeline nên tham chiếu dữ liệu gì và tránh dữ liệu gì?
33. Game day cần stop condition nào?
34. Điều kiện nào cho phép đóng incident?

## 40. Ghi nhớ và tài liệu tham khảo

**Runbook phải bảo vệ security invariants trước khi tối ưu availability.** Phân biệt token inactive với AS caller/dependency failure; chỉ dùng cached evidence trong freshness budget; giữ issuer, audience, scope và domain authorization; revoke và rotate đúng loại credential; không log token/secret; mọi thay đổi cần owner, approval, rollback và synthetic verification. Một incident chỉ được đóng khi có evidence cho thấy positive path hoạt động, negative path vẫn bị từ chối và mọi region đã hội tụ.

**Tài liệu tiêu chuẩn và kỹ thuật tham khảo:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Authorization Architecture*: https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html
- Spring Boot — *Actuator Endpoints*: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- Spring Boot — *Actuator Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Prometheus — *Query Functions*: https://prometheus.io/docs/prometheus/latest/querying/functions/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- OpenTelemetry — *Context Propagation*: https://opentelemetry.io/docs/concepts/context-propagation/
- Google SRE — *Incident Management Guide*: https://sre.google/workbook/incident-response/
- Google SRE — *Postmortem Culture*: https://sre.google/sre-book/postmortem-culture/
- NIST SP 800-61 Rev. 2 — *Computer Security Incident Handling Guide*: https://csrc.nist.gov/pubs/sp/800/61/r2/final

