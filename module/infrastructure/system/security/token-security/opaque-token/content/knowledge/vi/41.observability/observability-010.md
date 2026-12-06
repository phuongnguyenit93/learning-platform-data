# Alert Authorization Server trong hệ thống OAuth 2.0 opaque access token

## 1. Tình huống thực tế: API trả 401 hàng loạt nhưng token chưa hết hạn

Một hệ thống thương mại điện tử có **Authorization Server (AS)** phát **opaque access token**, còn các **Resource Server (RS)** như `orders-api` và `billing-api` dùng **RFC 7662 token introspection** để xác minh token. Khi AS gặp sự cố database, nhiều yêu cầu introspection bị timeout. Một số RS map nhầm lỗi mạng thành `invalid_token`, khiến ứng dụng của người dùng gửi hàng loạt yêu cầu refresh token.

```text
08:00  orders-api introspection p99 = 90 ms; success = 99.98%
08:05  AS database connections gần cạn
08:06  orders-api introspection p99 = 4,200 ms
08:07  AS read timeouts tăng, RS cache miss tăng
08:08  một số RS trả 401 invalid_token vì mapping exception sai
08:09  Mobile/BFF refresh đồng loạt → AS token endpoint quá tải
08:10  On-call nhìn 401 spike và tưởng toàn bộ access token hết hạn
```

Để ứng phó đúng, hệ thống không thể chỉ có alert “401 tăng”. Nó cần **phân biệt lỗi token, lỗi xác thực RS caller, lỗi nội bộ AS, lỗi phụ thuộc và tác động lên protected API**; đồng thời biết dữ liệu nào được phép đưa vào metrics/logs mà không làm lộ token.

Bài **“Alert authorization server”** thuộc chương **“Observability”**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: hiểu opaque access token của OAuth 2.0, phân biệt JWT, introspection, scope, audience, thời hạn, revocation, caching và thiết kế khả năng chịu lỗi.

**Đích đến của bài:** xây hệ thống alert **hành động được**, biết **ai phải xử lý**, **mốc nào chứng minh sự cố**, **lỗi nào tuyệt đối không được fail-open**, và **mất mát dữ liệu telemetry nào phải báo động**.

> **Nguyên tắc:** Một alert tốt nói rõ **dịch vụ/luồng nào bị ảnh hưởng, bằng chứng nào cho thấy có vấn đề, mức độ nghiêm trọng, owner và bước kiểm chứng tiếp theo**. Nó không suy “token expired” chỉ từ HTTP 401 của AS hoặc từ việc RS không nhận được introspection response.

## 2. AS nằm ở đâu trong luồng xác thực opaque token?

```mermaid
flowchart TB
    U[User / Machine Client] -->|OAuth access token| R1[orders-api RS]
    U -->|OAuth access token| R2[billing-api RS]
    R1 -->|POST /introspect + RS caller credential| AS[Trusted Authorization Server]
    R2 -->|POST /introspect + RS caller credential| AS
    U -->|Authorization / token / refresh / revoke flows| AS
    AS --> TS[(Token + grant state)]
    AS --> DB[(DB / cache / key / policy dependencies)]
    AS --> O[AS telemetry]
    R1 --> O2[RS telemetry]
    R2 --> O2
    O --> P[Metrics, logs, traces]
    O2 --> P
    P --> A[Alert rules + routing + runbooks]
```

Một số liên hệ:

- **Client→AS token endpoint:** xin access/refresh tokens theo grant và quyền Client.
- **Client→AS revocation endpoint (RFC 7009):** yêu cầu thu hồi token, nếu được AS hỗ trợ và Client có quyền.
- **RS→AS introspection endpoint (RFC 7662):** hỏi trạng thái opaque token. Đây là **phụ thuộc runtime** nếu RS không có cache hợp lệ.
- **Client→RS protected API (RFC 6750):** Bearer token, RS authentication rồi authorization trên scope, tenant và object.

**Không trộn response của các kênh:**

| Kênh | HTTP 200/401 có ý nghĩa gì? | Ai chịu trách nhiệm chính? |
| --- | --- | --- |
| AS `/introspect` | HTTP 200 có thể chứa `active:false`; HTTP 401 có thể là RS caller auth thất bại | AS platform + RS integrator |
| AS `/token` | Thành công phát token; lỗi `invalid_client`, `invalid_grant`... theo grant/client | AS + Client team |
| AS `/revoke` | HTTP 200 có thể vẫn trả cho unknown token theo RFC 7009 | AS/grant-state owner |
| RS `/api/orders` | HTTP 401 `invalid_token` khi Bearer token không hợp lệ | RS team, phối hợp AS |
| RS business API | 403/404 khi thiếu quyền hoặc object không cho truy cập | RS/app policy owner |

**Đừng cảnh báo AS outage bằng số 401 của Client→RS mà thiếu nguồn gốc của 401.** Nó có thể do Client thiếu token, token thực sự expired hoặc do một mapping exception sai.

## 3. RFC 7662: phân biệt token inactive với introspection thất bại

Introspection thành công về giao thức có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

**`active` là boolean bắt buộc trong response introspection thành công** theo RFC 7662. Các trường `iss`, `aud`, `sub`, `client_id`, `scope`, `exp` tùy chọn theo chuẩn, dù có thể bắt buộc theo **AS–RS contract**.

Khi AS trả `active:false`:

- Nó **không xác nhận** token active cho caller/context đó.
- Token có thể expired, revoked, unknown hoặc không được công bố theo AS policy.
- Đây **không mặc nhiên là AS availability error**.
- RS không được tạo authenticated principal từ token đó.

Ngược lại:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
```

hoặc **timeout/TLS failure** nghĩa RS **không nhận được một trạng thái token tin cậy mới**. RS cần **fail closed** nếu không có cache validation còn hiệu lực và policy cho phép dùng; alert phải phân loại đây là **dependency failure**, không phải token expired/revoked.

**Một response AS HTTP 401 do RS caller secret sai** cũng khác **RS→Client 401 `invalid_token`**. Hai nơi có Client authentication và nguyên nhân khác nhau.

## 4. Alert không chỉ theo mã HTTP: phân loại kết quả theo ý nghĩa

Định nghĩa outcome cho **mỗi lần RS cố gắng introspect** (đây là **đề xuất telemetry application**, không phải tên field của RFC):

| `outcome` | Ý nghĩa | Có phải AS outage? | Xử lý |
| --- | --- | --- | --- |
| `success_active` | HTTP/JSON hợp lệ, `active:true` | Không | Tiếp tục issuer/aud/exp/rights |
| `success_inactive` | HTTP/JSON hợp lệ, `active:false` | Không | Từ chối token, theo dõi xu hướng |
| `invalid_response` | HTTP 200 nhưng malformed/missing `active` | Có thể là AS contract regression | Fail closed, phối hợp AS |
| `caller_rejected` | AS 401/403 cho RS introspection identity | Có, theo góc nhìn RS integration | Kiểm credential/policy |
| `rate_limited` | AS 429 | Có, khả năng capacity/fair-use | Bounded backoff, giảm stampede |
| `server_error` | AS 5xx | Có | Incident AS/AS dependency |
| `connect_error` | DNS/TCP/TLS handshake/network lỗi | Không có kết quả AS | Kiểm đường mạng/TLS |
| `timeout` | Connect/read/total deadline vượt | Không có kết quả AS | Kiểm tail latency/pool |
| `cancelled` | Request bị hủy (downstream deadline...) | Tùy context | Phân biệt user cancellation vs overload |

Một lần `success_active` có thể vẫn **bị RS từ chối** vì wrong `iss/aud/exp` hoặc thiếu scope. Vì vậy **introspection transport success**, **token active** và **protected API authorized** là ba chỉ số khác nhau.

Nếu AS trả HTTP 200 với `active:false` sau khi user logout, việc tăng `success_inactive` có thể **bình thường về bảo mật**, không có nghĩa AS hỏng. Tuy nhiên tăng bất thường sau rollout vẫn cần **triage**: clock skew, Client refresh-loop, replica lag, credential stuffing hoặc token mismatch.

## 5. Ba lớp quan sát: triệu chứng bên ngoài, AS, dependency

Thiết kế dashboard và alert theo ba lớp:

1. **User-visible / RS impact:** protected API 5xx/latency, lỗi `verification_unavailable`, request bị chặn vì không thể introspect; phân tách authentication rejection bình thường.
2. **AS serving health:** introspection/token/revoke endpoint request volume, latency, HTTP status, caller rejection, saturation, success ratio, queue/thread/connection pool.
3. **AS internal dependencies and state:** token-store DB, cache, replicas, message bus revocation, HSM/secret manager, TLS certificates, clock drift, key/credential rotation.

```text
High RS verification unavailable:
    Is AS introspection p99 high?
      yes -> Is DB connections/replica lag high?
      no  -> Are RS caller credentials or network paths broken?

AS stable but RS 401 invalid_token high:
    Is RFC 7662 active:false high or issuer/aud policy rejection?
      yes -> Client token/authorization policy investigation
      no  -> RS error mapping / fallback filter / gateway investigation
```

Mỗi nhóm alerts cần **owner**. On-call AS không tự sửa `SecurityFilterChain` bị sai ở RS; on-call RS không tự sửa AS database saturation. Correlation giúp **route đúng đội** và giảm các trang báo lặp.

## 6. Service Level Indicators (SLI) cần được định nghĩa trước threshold

Một **SLI** phải có nguồn đo, đơn vị, mẫu số và tiêu chí “good”.

Ví dụ:

| SLI | Định nghĩa đo được | Dùng để |
| --- | --- | --- |
| **Introspection serving success** | Các RS introspection attempts có response RFC 7662 hợp lệ / tất cả attempts đủ điều kiện | AS/RS integration availability |
| **Introspection p95/p99 latency** | Thời gian từ RS gửi request đến response được parse hợp lệ, bao gồm network | Tác động tail latency |
| **Verification unavailable rate** | RS authentication attempts không có kết quả tin cậy vì AS/network/cache failure | User-visible auth dependency |
| **Token endpoint serving success** | Token endpoint requests được AS xử lý đúng giao thức / eligible requests | Login/refresh availability |
| **Revocation propagation lag** | Thời gian AS revoke commit đến RS cuối ngừng nhận token trong tập đo | Bảo đảm security staleness |
| **AS replica visibility lag** | Trễ giữa nguồn token state authoritative và read replica | Rủi ro stale active token |
| **Telemetry freshness** | Trễ giữa sự kiện/traces/metrics gần nhất và hiện tại | Phát hiện blind spot |

**Định nghĩa denominator minh bạch.** Nếu tỷ lệ API success tính trên toàn bộ Client requests, lượng `invalid_grant` do người dùng nhập sai credential có thể kéo SLI xuống dù AS hoạt động đúng. Nếu chỉ tính HTTP 2xx và bỏ các **protocol-correct OAuth 4xx**, bạn sẽ gọi nhầm hành vi bảo vệ đúng thành outage.

Nên phân biệt:

- **Serving/transport SLI:** AS xử lý request hoàn chỉnh theo protocol kể cả token inactive, invalid credentials theo nghĩa business.
- **RS usable-verification SLI:** RS caller được ủy quyền nhận introspection response phù hợp; `caller_rejected` là outage đối với RS dù AS chủ động từ chối đúng policy.
- **Security-decision correctness:** không chấp nhận token inactive/wrong audience, không fail-open — đo bằng test/canary, **không** suy từ tỉ lệ HTTP success.

## 7. Ví dụ đặt SLO cho introspection theo risk và tải

**SLO ví dụ, không phải tiêu chuẩn OAuth bắt buộc:**

```text
AS /introspect availability to trusted RS callers:
    99.95% successful protocol responses over 30 days

RS introspection latency:
    p99 < 250 ms in nominal load

RS verification_unavailable:
    < 0.05% of requests requiring fresh verification

Revocation propagation:
    no new RS authentication with revoked T after commit+5s
    under supported topology/failure model

Telemetry freshness:
    critical AS metrics delivered within 2 minutes
```

Từ availability 99.95% trong 30 ngày, **error budget là 0.05% × tổng eligible requests**. Nếu traffic không đều, **tính theo request** thay vì dùng một phút outage cố định cho mọi giờ; cũng cần đánh giá rủi ro low-traffic.

**Không chọn SLO chỉ vì nhìn đẹp trên dashboard.** Đặt theo yêu cầu bảo mật, khả năng scale AS, positive cache TTL, token expiration/revoke budget, yêu cầu khách hàng và năng lực on-call. Ví dụ tiền tệ/healthcare có thể cần revocation budget ngắn hơn.

**Availability không được đánh đổi bằng fail-open.** Khi không xác minh được token, RS chặn truy cập; user-visible error có thể tăng, nhưng chấp nhận token không hợp lệ để giữ `200` là vi phạm an ninh.

## 8. Golden signals của AS: traffic, errors, latency, saturation

**Traffic:** rate introspection, token, refresh, revoke requests theo operation, RS client profile, region. Tăng QPS có thể do release, cache miss, refresh storm hoặc tấn công; bản thân tăng QPS chưa phải incident.

**Errors:** HTTP 429, 5xx, caller rejection, malformed AS response, dependency errors. Tách **protocol 4xx dự kiến** khỏi lỗi AS không phục vụ được.

**Latency:** p50/p95/p99 của AS handling và RS observed round trip; so với **request deadline của RS**. AS p99 200 ms vẫn có thể làm RS timeout nếu RS total deadline là 150 ms.

**Saturation:** AS worker/thread pool, event loop, CPU, heap/GC, DB connections, JDBC pool queue, database locks, Redis, HSM, network egress, authz policy dependency.

| Dấu hiệu | Giải thích có thể | Alert nên làm gì |
| --- | --- | --- |
| QPS tăng + cache misses tăng | Cache invalidation/reset hoặc attack | Triage RS/AS đồng thời |
| p99 tăng + pool wait tăng | Đầy pool, queueing | Page nếu impact/threshold kéo dài |
| 5xx tăng nhưng token endpoint bình thường | Introspection path có lỗi riêng | Route AS introspection owner |
| 401 caller tăng đúng lúc secret rotation | Credential mismatch | Alert RS integration/on-call, không logout users |
| `active:false` tăng, 5xx thấp | Client token state/expiry/revoke behavior | Investigate, không page AS ngay |
| Tỷ lệ cache hit cao nhưng revoked token vẫn được nhận | Security stale positive | **Critical**, không dùng cache hit làm “healthy” |

## 9. Alert dựa trên tác động người dùng và security invariant

Một alert có giá trị cao thường có:

```text
WHEN:
  RS verification_unavailable exceeds error budget
  AND  AS /introspect unhealthy or a trusted dependency failing
  FOR  multi-window threshold

IMPACT:
  Users with cache misses cannot access protected APIs.

OWNER:
  AS serving on-call (with RS integration responders).

ACTION:
  Check introspection 5xx/timeout, DB pool, recent deploy/rotation.

SAFETY:
  Keep fail-closed. Never allow unverified tokens.
```

Ngoài incident availability, phải có alerts cho **security invariants**:

- Một canary với **revoked token** vẫn được RS chấp nhận vượt revocation budget.
- Một AS replica tiếp tục trả positive metadata trái revoke state sau policy deadline.
- RS bỏ audience/issuer validation sau release, dù `active:true`.
- Invalidation stream dừng và positive cache TTL không đủ ngăn stale grants.
- AS Client credentials bị vô hiệu hoặc AS caller trust config sai.

**Security alerts ít xảy ra nhưng mức độ nghiêm trọng cao** có thể không cần error-budget burn calculation nếu đã có **bằng chứng trực tiếp**. Tuy nhiên phải hạn chế false positives và bảo vệ synthetic credentials.

## 10. Error budget và burn-rate alert: tránh cảnh báo từng spike nhỏ

Giả sử SLO availability `99.95%` trong 30 ngày:

```text
allowed error fraction = 1 - 0.9995 = 0.0005
observed error fraction = eligible_bad / eligible_total
burn rate = observed error fraction / 0.0005
```

Ví dụ:

```text
eligible calls in window  = 100,000
bad verification outcomes = 1,000
observed error fraction   = 0.01 (1%)
burn rate                 = 0.01 / 0.0005 = 20x
```

Một burn rate 20x **tiêu hao ngân sách lỗi gấp 20 lần mức bền vững** trong thời gian nó kéo dài. Dùng **multi-window**:

- **Cửa sổ ngắn + dài**: ví dụ 5 phút và 1 giờ cùng xấu để page nhanh nhưng giảm nhiễu.
- **Cửa sổ dài hơn**: ví dụ 30 phút và 6 giờ cho ticket/severity thấp hơn.
- **`for`**: bảo đảm biểu thức duy trì trong một khoảng trước khi firing, tránh jitter.
- **Traffic floor**: chỉ tính alert tỷ lệ khi có đủ samples; nếu không có traffic, cần **synthetic probe hoặc missing-metrics alert**.

**Ngưỡng burn 14.4x, 6x, 3x... chỉ là ví dụ trong hệ SRE**, không bắt buộc cho AS. Phải tính đúng SLO window, thử với dữ liệu lịch sử và phù hợp PagerDuty/on-call capacity.

## 11. Xây vocabulary telemetry thống nhất giữa AS và RS

Đề xuất **các metric do ứng dụng tự instrument** — **không phải tên metric Spring/Prometheus mặc định**:

```text
oauth_rs_introspection_calls_total{
  resource_server, region,
  outcome="success_active|success_inactive|invalid_response|
           caller_rejected|rate_limited|server_error|
           connect_error|timeout|cancelled"
}

oauth_rs_introspection_duration_seconds_bucket{
  resource_server, region, outcome, le
}

oauth_rs_authentication_decisions_total{
  resource_server, outcome="accepted|invalid_token|
           issuer_mismatch|audience_mismatch|expired|
           verification_unavailable|sender_binding_failed"
}

oauth_as_http_requests_total{
  endpoint="introspection|token|revocation",
  region, result_class="success|expected_rejection|
           caller_rejected|rate_limited|server_error"
}
```

**`result_class` chỉ là taxonomy do hệ thống định nghĩa**. Các giá trị trong một request phải được gán **đúng một outcome cuối cùng** để mẫu số/tử số không double-count. Nếu retry nhiều lần, phân biệt:

- **Physical attempt count:** mỗi HTTP round trip tới AS.
- **Logical verification count:** mỗi nhu cầu xác minh token của RS (có thể gồm nhiều retries).
- **Protected API request count:** Client-facing HTTP request, có thể không gọi AS nếu cache hit.

Không trộn ba mẫu số này trong một tỷ lệ. Ví dụ một API request retry introspection ba lần có **1 logical verification**, **3 physical attempts**; khi không có cache, từ 100 user requests có thể tạo số AS calls lớn hơn 100 nếu retry không kiểm soát.

## 12. Label cardinality và dữ liệu không được đưa vào metrics

Các labels **nên có số lượng giá trị hữu hạn**:

| Có thể dùng | Cần cân nhắc/không đưa vào labels |
| --- | --- |
| `service="orders-api"` | Raw opaque access token |
| `region="apac-1"` | Refresh token, DPoP proof |
| `endpoint="introspection"` | `sub`, email, session ID |
| `outcome="timeout"` | Full issuer URL do Client gửi |
| `caller_profile="orders-rs"` nếu registry nhỏ | Arbitrary `client_id` của hàng triệu OAuth clients |
| `reason_class="db_pool_exhausted"` từ enum | Request ID, token fingerprint, `jti` |
| `grant_type="refresh_token"` | Tenant ID động và URL chứa object ID |

**Không đưa `rawToken` vào metric label, log, trace baggage, alert annotation hoặc exception message.** Một opaque token là credential có thể bị sử dụng lại nếu là Bearer. HMAC fingerprint để correlate events trong phạm vi hạn chế vẫn có privacy/security impact, phải bảo vệ HMAC key và giới hạn retention/access.

Nếu hệ thực sự cần per-tenant isolation health, nên **aggregate tier/region** cho dashboards thường trực, còn điều tra một tenant cần workflow riêng với access controls và sampling phù hợp. Tránh labels tạo hàng triệu time series, vì nó có thể làm **Prometheus/OTel collector cạn tài nguyên chính lúc AS quá tải**.

**Một cardinality explosion bản thân cũng đáng alert** qua collector/TSDB health metrics, nhưng không giải quyết bằng cách bật debug logs chứa token.

## 13. Metrics ở AS và ở RS phải đo ở hai đầu

AS metric `oauth_as_http_requests_total` đo request **đã đến AS và được ghi nhận**. RS metric `oauth_rs_introspection_calls_total` đo attempts **RS gửi đi**.

Chênh lệch có thể có nguyên nhân chính đáng:

- RS timeout ở DNS/TCP trước khi AS nhận request.
- Gateway chặn 429 trước AS application.
- AS process chết trước khi flush metrics.
- Retry làm một logical verification phát nhiều physical attempts.
- RS sử dụng cached introspection nên không có AS round trip.
- Scrape/collector mất dữ liệu.

```mermaid
flowchart LR
    R[RS instrumentation: attempts, latency, outcomes] --> P[Metrics]
    R --> N[Network / gateway / TLS]
    N --> A[AS instrumentation: endpoint, parse, state lookup]
    A --> T[(Token state DB)]
    T --> D[DB saturation and lag metrics]
    A --> P
    D --> P
    P --> C[Correlation dashboard]
    C --> X[Alerts: symptom + probable cause]
```

**Đừng dùng riêng AS request rate để kết luận không có lỗi RS→AS.** Khi DNS hoặc TLS lỗi trước AS, AS có thể thấy QPS giảm trong khi RS authentication failures tăng mạnh.

Một dashboard có thể đặt:

1. **RS logical verifications requiring freshness**.
2. **RS physical outbound introspection requests**, breakdown outcomes.
3. **AS inbound introspection requests** và HTTP status.
4. **AS token state DB read latency/pool wait**.
5. **RS protected request outcomes**, tách invalid token với dependency error.

## 14. PromQL: tỷ lệ introspection không phục vụ được

Giả định application đã instrument metric custom `oauth_rs_introspection_calls_total`, mỗi attempt có đúng một `outcome`, labels `resource_server` và `region`.

**Tử số:** các outcomes không trả được introspection result hợp lệ cho RS:

```promql
sum by (resource_server, region) (
  rate(oauth_rs_introspection_calls_total{
    outcome=~"invalid_response|caller_rejected|rate_limited|server_error|connect_error|timeout"
  }[5m])
)
```

**Mẫu số:** toàn bộ attempts:

```promql
sum by (resource_server, region) (
  rate(oauth_rs_introspection_calls_total[5m])
)
```

**Tỷ lệ:**

```promql
sum by (resource_server, region) (
  rate(oauth_rs_introspection_calls_total{
    outcome=~"invalid_response|caller_rejected|rate_limited|server_error|connect_error|timeout"
  }[5m])
)
/
clamp_min(
  sum by (resource_server, region) (
    rate(oauth_rs_introspection_calls_total[5m])
  ),
  1e-9
)
```

**Giải thích:**

- `success_inactive` và `success_active` đều là **AS protocol-serving success**, không phải lỗi dependency.
- `caller_rejected` là **RS integration outage** dù AS đúng khi từ chối caller credential bị sai.
- `cancelled` cần quyết định chính sách: user disconnect có thể không tính là AS error; deadline-driven cancellation có thể là bad outcome. Đừng loại hết cancellations vô điều kiện nếu chúng che timeout.
- Khi **không có traffic hoặc numerator series vắng mặt**, tỷ lệ có thể không sinh time series; cần alert **missing data** và **traffic floor** riêng.
- `clamp_min` ngăn chia cho zero ở các series có mẫu số, **không khôi phục series đã không tồn tại**.

Thêm traffic floor cho alert, ví dụ:

```promql
sum by (resource_server, region) (
  increase(oauth_rs_introspection_calls_total[5m])
) >= 100
```

Đây là threshold minh họa, không phù hợp mọi RS. Với low-traffic API, nên dùng **synthetic probe** hoặc cửa sổ dài hơn thay vì không có cơ chế phát hiện outages.

## 15. PromQL: p99 latency và giới hạn histogram

Giả định AS/RS đã instrument **classic Prometheus histogram** custom `oauth_rs_introspection_duration_seconds_bucket`, cùng labels `le`, `resource_server`, `region`:

```promql
histogram_quantile(
  0.99,
  sum by (le, resource_server, region) (
    rate(oauth_rs_introspection_duration_seconds_bucket[5m])
  )
)
```

Đây là **p99 ước lượng theo histogram buckets**, không phải percentile chính xác của mọi request. Chất lượng phụ thuộc bucket boundaries, số mẫu và chênh lệch latency giữa các instances.

**Chọn buckets có độ phân giải ở vùng SLO**, ví dụ 50 ms, 100 ms, 200 ms, 500 ms, 1 s, 2 s, 5 s. Nếu timeout của RS là 300 ms mà histogram chỉ có bucket `1s` và `+Inf`, việc phân biệt 250 ms và 900 ms rất kém.

Nên đo **latency end-to-end từ RS tới AS** và **AS server processing latency** riêng:

```text
RS observed = HTTP connection acquire + DNS/TLS/connect
            + network + AS processing + response read + parse

AS processing = AS request handler + authn caller
              + token-state lookup + policy + serialization
```

Không coi p99 khỏe nếu **requests timeout không nằm trong histogram**. Histogram của các response thành công có thể nhìn rất đẹp lúc phần lớn requests hỏng. Phải ghép với **error rates/timeout rates**.

## 16. Tạo recording rules có ý nghĩa và version taxonomy

Để PromQL dashboards và alerts không lặp công thức, có thể tạo **recording rules**. Ví dụ metric custom `oauth_rs_introspection_calls_total`:

```yaml
groups:
  - name: oauth-introspection-recording
    interval: 30s
    rules:
      - record: oauth:introspection_attempts:rate5m
        expr: |
          sum by (resource_server, region) (
            rate(oauth_rs_introspection_calls_total[5m])
          )
      - record: oauth:introspection_bad_attempts:rate5m
        expr: |
          sum by (resource_server, region) (
            rate(oauth_rs_introspection_calls_total{
              outcome=~"invalid_response|caller_rejected|rate_limited|server_error|connect_error|timeout"
            }[5m])
          )
      - record: oauth:introspection_error_ratio:rate5m
        expr: |
          oauth:introspection_bad_attempts:rate5m
          /
          clamp_min(oauth:introspection_attempts:rate5m, 1e-9)
```

**Lưu ý:** Đây là YAML Prometheus rules illustrative; `oauth_rs_introspection_calls_total` cần instrument trước, và tên/labels phải khớp exporter thực tế. Nếu metric bị drop hoặc tên đổi, recording rule có thể tạo **empty vector** mà không báo lỗi rõ, nên phải có **NoData/absent alert**.

`outcome` taxonomy cần **được version hóa**. Ví dụ khi đổi `http_error` thành `server_error` nhưng không cập nhật regex, hệ có thể ngừng cảnh báo mà không ai biết. Kiểm bằng **rule unit tests** và **synthetic metric fixtures**.

## 17. Alertmanager: page theo symptom, ticket theo nguyên nhân

Một cấu hình trực quan:

| Severity | Điều kiện minh họa | Owner | Hành động |
| --- | --- | --- | --- |
| **Critical / page** | RS verification unavailable vượt error budget hoặc revoked-token canary được chấp nhận | AS+RS incident commander | Điều tra ngay, giữ fail closed |
| **High / page** | AS introspection error rate cao kéo dài nhiều cửa sổ, có traffic đủ | AS on-call | Kiểm DB/pool/rollout/secret |
| **High / page** | Nhiều RS caller credentials đồng loạt bị từ chối | AS/IAM + RS owner | Kiểm rotation/authz |
| **Warning / ticket** | AS p95 tăng nhưng chưa có user impact | AS performance owner | Capacity planning |
| **Warning** | `active:false` tăng bất thường nhưng AS success ổn | Identity/client owner | Kiểm grant/revocation/Client |
| **Warning** | Invalidation consumer lag tăng còn trong TTL budget | AS/RS cache team | Kiểm event pipeline |
| **Critical** | Telemetry critical target absent trong incident | Observability/on-call | Khôi phục quan sát độc lập |

**Không phải mọi high QPS hoặc tăng `active:false` đều nên page.** Đội on-call cần **alert grouping**, dedup và inhibition khi có parent incident. Ví dụ nếu AS state DB down gây đồng thời 5xx, latency và RS verification unavailable, nên **page một incident đại diện**, các alert còn lại cung cấp context.

Routing nên theo `team`/`service`/`severity` với giá trị hữu hạn; không để một dynamic tenant/customer ID tạo hàng nghìn pages.

## 18. Cảnh báo AS 5xx, 429 và rate limiting

Ba tín hiệu có semantics khác nhau:

- **AS 5xx:** server/dependency không xử lý được yêu cầu đúng cách.
- **AS 429:** overload/throttling hoặc quota bảo vệ AS; RS phải dùng bounded retry/backoff/jitter, không retry storm.
- **AS HTTP 4xx caller rejection:** credential/config/client authorization, thường không sửa bằng retry tự động.

Trong hệ multi-RS, alert nên phân tích:

| Pattern | Khả năng | Kiểm nhanh |
| --- | --- | --- |
| 5xx tăng toàn region | AS/DB/cache outage | AS errors, DB saturation, deploy |
| 429 chỉ orders-api | Orders cache flush, QPS spike, caller quota | RS miss rate, rate-limit policy |
| 401 caller chỉ billing-api | Billing RS secret rotation mismatch | Secret version, caller identity |
| 5xx ở token nhưng introspection khỏe | Grant/token issuance path lỗi | Token endpoint, write DB pool |
| Introspection khỏe, revoke event lag | State propagation path lỗi | Outbox, consumer lag, RS cache |

**AS returning 429 có thể là cơ chế an toàn để chống tải vượt ngưỡng**, nhưng từ góc nhìn users nó vẫn có thể làm **RS không xác minh được token**. Tính vào serving impact SLI phù hợp; không tự đổi 429 thành `active:false`.

## 19. Alert cho HTTP 401/403 của RS introspection caller

RS thường authenticate với AS introspection endpoint bằng **client secret** hoặc phương thức Client authentication khác theo AS profile. Một thay đổi secret/IAM có thể khiến:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-rs-caller-credential>
Content-Type: application/x-www-form-urlencoded

token=otk_synthetic_T1
```

AS trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

Đây là **caller rejection**, không chứng minh `T1` expired. Một alert tốt ghi:

```text
oauth_rs_introspection_calls_total{
  resource_server="billing-api",
  region="apac-1",
  outcome="caller_rejected"
}
```

và đính kèm **secret version alias, last rotation event, caller profile**, không gửi raw credentials.

**Phân biệt lỗi 401 ở hai kết nối**: RS→AS 401 caller và Client→RS 401 Bearer `invalid_token`. Nếu dùng cùng metric tên `http_401_total` mà không có context, dễ gây incident sai. Khi rotate secrets, cần test **rollout/overlap được AS hỗ trợ**, không mặc định secret cũ và mới đồng thời hợp lệ.

## 20. `active:false` tăng: security signal hay client bug?

Ví dụ:

```text
AS introspection HTTP success = 99.99%
AS active:false / valid responses:
   before deploy = 4%
   after deploy  = 36%
RS 401 invalid_token increases 8x.
AS CPU/DB latency nominal.
```

Đây **không phải bằng chứng AS availability outage**. Triage:

1. Client có gửi **access token đã expired** do refresh logic hỏng?
2. AS có **revoke grant** hàng loạt do security event đã được phê duyệt?
3. RS có gửi nhầm **refresh token** tới introspection hoặc token dành cho API khác?
4. AS/RS clock lệch hoặc AS replica chưa thấy token vừa được cấp?
5. Một release có thay đổi `issuer/audience` routing hoặc multi-tenant grant?
6. Lượng request token giả từ bot tăng?
7. Có token type hint/Client transport parsing thay đổi?

**Có thể có alert “inactive ratio anomaly” mức warning** với traffic floor/baseline, nhưng không page AS on-call với mô tả “AS down” khi server phục vụ đúng. Báo `active:false` thường không nên kèm `sub`/token để tránh lộ danh tính hoặc credential.

## 21. Alert token issuance, login và refresh-token grant

AS còn phục vụ **authorization/token issuance**, không chỉ introspection. Nếu AS không phát token mới, các RS có thể tạm khỏe vì cache và access tokens còn hạn, rồi **đồng loạt hỏng khi tokens hết hạn**.

Một nhóm metrics custom:

```text
oauth_as_token_endpoint_requests_total{
  grant_type="authorization_code|refresh_token|client_credentials|...",
  result="issued|expected_rejection|invalid_client|
          invalid_grant|rate_limited|dependency_error|server_error"
}

oauth_as_token_endpoint_duration_seconds_bucket{
  grant_type, result, le
}

oauth_as_active_grant_estimate{region}
oauth_as_token_issuance_queue_depth{region}
```

**`invalid_grant` không tự là AS outage**: refresh token có thể hết hạn, bị revoke hoặc bị reuse theo rotation/replay-detection policy. Nhưng tỷ lệ `invalid_grant` tăng mạnh **sau rollout Client** vẫn đáng điều tra.

Ví dụ **Client refresh storm**:

```text
08:00  300 refresh attempts/s, 2% invalid_grant
08:03  BFF retry code mới deploy
08:04  8,000 refresh attempts/s, 22% invalid_grant
08:05  AS token endpoint p99 tăng, issuance success giảm
08:06  Login flow của người dùng mới cũng bị ảnh hưởng
```

Alert nên kết hợp **refresh QPS anomaly, invalid_grant ratio, token issuance successful throughput và AS saturation**. Không log raw refresh tokens hoặc “last used token” trong incident ticket.

## 22. Refresh-token rotation reuse: cảnh báo an ninh cần ngữ cảnh

Một AS dùng refresh token rotation có thể phát hiện **refresh token đã bị thay thế được dùng lại**. Đây có thể là:

- Một Client chạy nhiều refresh requests đồng thời (single-flight bị thiếu).
- Response refresh thành công tại AS nhưng mất trên mạng; Client retry refresh token cũ.
- Kẻ tấn công đã đánh cắp refresh token.
- Bug khi rollout/trùng session state giữa thiết bị hoặc vùng.

Telemetry nội bộ minh họa:

```text
oauth_as_refresh_reuse_detected_total{
  client_type="public|confidential",
  application_group="mobile|bff|service",
  response_class="family_revoked|flagged|other"
}
```

**Không kết luận mỗi sự kiện reuse là xâm nhập có chủ đích.** Alert có thể:

1. Ưu tiên khi **reuse tăng gấp nhiều lần baseline**, đặc biệt nhiều phiên/Client profiles.
2. Page security nếu có **tín hiệu bổ sung**: geographic anomaly được xử lý hợp pháp, compromised Client credentials, confirmed replay hoặc grant-family revocation hàng loạt.
3. Điều tra **Client single-flight refresh**, retry timeout, atomic token storage, rotation grace policy trước khi đóng dấu attacker.
4. Giữ nguyên **AS security response policy**: không vô hiệu replay detection chỉ để giảm alerts.

**Bearer access token được dùng lặp lại trong nhiều API requests là bình thường** khi còn hiệu lực; không dùng metric refresh reuse để buộc revoke mọi repeated Bearer access request.

## 23. Revocation: alert theo propagation deadline chứ không chỉ số request revoke

Theo RFC 7009, HTTP 200 của revocation endpoint **không chứng minh token từng tồn tại** và không chứng minh **mọi RS đã ngừng nhận token**. Cần theo dõi:

```text
AS:
  revoke requests accepted
  authoritative revoke commits
  outbox publication lag

RS:
  invalidation events applied
  cache active entries age/TTL
  last acceptance of confirmed revoked synthetic token
```

Một chỉ số an toàn cần được định nghĩa chính xác:

```text
t_commit      = authoritative AS commit of revocation
t_last_accept = last observed RS NEW authentication using revoked T
lag           = max(0, t_last_accept - t_commit)
```

**Ví dụ SLO giả định:** Không RS nào xác thực mới thành công với T sau `t_commit + 5s` trong topology và failure model được hỗ trợ.

Đừng chỉ alert khi `revoke_requests_total` giảm. Số revoke ít có thể hoàn toàn bình thường. Thay vào đó:

- **Critical:** một test synthetic với revoked token **vẫn được RS chấp nhận sau deadline**, nếu đủ bằng chứng và test fixture hợp lệ.
- **Warning:** AS outbox/invalidation lag tăng gần **TTL/revocation budget**.
- **High:** một region liên tục chưa thấy revoke state version hoặc consumer lặp lỗi.
- **Diagnostic:** số token(grant) được revoke tăng, tách user-driven logout, security response và Client retry.

**Không dùng raw revoked token làm probe identifier trong metric labels.** Test riêng, synthetic credential ngắn hạn và nguồn state đáng tin.

## 24. Alert revocation event outbox, cache invalidation và race

Một AS có thể commit revocation rồi **publish event qua transactional outbox** đến RS caches. Các event có thể bị trễ, mất kết nối, trùng hoặc đảo thứ tự.

```mermaid
sequenceDiagram
    autonumber
    participant A as AS authoritative state
    participant O as Transactional outbox
    participant Q as Durable event bus
    participant R as RS caching introspector
    participant M as Monitoring
    A->>A: Commit revoke T, state version 11
    A->>O: Insert outbox record in same transaction
    O->>Q: Publish revoke event
    Q-->>R: Invalidate T cache / tombstone
    R->>M: Cache invalidation applied and lag
    O->>M: Outbox backlog / oldest pending age
    Q->>M: Consumer lag / delivery failures
```

**Metrics custom** hữu ích:

| Metric | Alert khi |
| --- | --- |
| `oauth_as_outbox_oldest_pending_age_seconds` | Gần/vượt propagation budget |
| `oauth_as_revocation_events_pending` | Backlog tăng không hồi phục |
| `oauth_rs_invalidation_consumer_lag_seconds` | RS chưa áp event kịp |
| `oauth_rs_invalidation_apply_failures_total` | Event processing bị lỗi |
| `oauth_rs_cache_stale_write_prevented_total` | Chẩn đoán revoke-vs-loader race; tăng đột biến cần điều tra |
| `oauth_rs_cache_positive_ttl_seconds` (histogram aggregate) | TTL vượt security policy |

**Tombstone/generation fencing** giúp chống tình huống response introspection `active:true` cũ tới RS **sau** khi invalidation đã xóa entry. Event `state_version` là **schema nội bộ minh họa**, không phải field RFC 7662 bắt buộc.

Nếu hệ **chỉ dùng TTL mà không dùng event**, không cần tạo alert outbox giả. Thay vào đó kiểm **TTL hard cap**, rate of cache misses và synthetic revocation SLO. Observability phải theo **kiến trúc thực**, không thêm telemetry cho thành phần không tồn tại.

## 25. AS read replicas và multi-region: cảnh báo stale state

AS có thể đặt authoritative token store ở region A và read replica ở region B để phục vụ introspection:

```mermaid
flowchart LR
    R1[RS Region A] --> A1[AS A]
    R2[RS Region B] --> A2[AS B]
    A1 --> D1[(Primary token state)]
    A2 --> D2[(Replica token state)]
    D1 -. replication lag .-> D2
    D1 --> X[Revoke commit]
    D2 --> M[Replica freshness telemetry]
    X --> M
    M --> P[Alert on freshness vs revoke budget]
```

**Một AS read replica có thể trả `active:true` cho token đã revoke ở primary** nếu chưa apply state mới. Nếu RS cache positive snapshot ấy, tổng staleness có thể gần:

```text
observed_revocation_staleness
  ≲ replication_visibility_lag
    + cache_remaining_ttl
    + transport/retry/invalidation delays
    + measurement uncertainty
```

Đây là **ước lượng để đánh giá**, không phải bound toán học được bảo đảm. Muốn có bound cứng phải thiết kế consistency, clock và failure model tương ứng.

**Alerts quan trọng:**

- Replica lag gần/vượt ngưỡng mà RS cache vẫn dựa vào replica.
- Replica mất kết nối primary nhưng tiếp tục trả positive không có freshness guarantee.
- Region failover chuyển traffic sang AS có state cũ.
- Các RS cùng token nhận kết quả active khác nhau giữa AS regions.
- Synthetic revoked-token probe bị chấp nhận vượt deadline.

**Nếu token validation cần immediate revocation, replica eventual consistency có thể không đáp ứng**. Alert không sửa được giới hạn consistency; phải thay kiến trúc hoặc chấp thuận staleness budget minh bạch.

## 26. DB, Redis, HSM, secret manager: alert dependency đúng nguyên nhân

Một AS có thể phụ thuộc:

- **Token/grant database**: token lookup, refresh/grant writes, revocation transactions.
- **Redis/cache**: session/grant metadata hoặc rate limiter nếu kiến trúc dùng.
- **Message bus/outbox**: propagation revocation.
- **HSM/KMS/secret manager**: cryptographic keys, client secrets, private keys/certificates theo config.
- **Identity provider/federation**: login/consent flows.
- **Policy/consent service**: Client/subject/resource authorization metadata.

Alert dependency cần kết hợp **resource saturation với service impact**:

| Dependency | Dấu hiệu | Sự cố có thể |
| --- | --- | --- |
| Database | Pool wait p99, connections exhausted, lock waits, deadlocks | Introspection/token endpoint chậm |
| Redis | Timeout rate, eviction spike, replication delay | State/cache policy không ổn định |
| Message bus | Oldest event age, consumer lag, DLQ | Revoke propagation chậm |
| Secret manager | Read error, lease/rotation mismatch, permission denied | AS/RS caller auth hỏng |
| KMS/HSM | Signing/decryption operation failures | Token issuance hoặc key operations hỏng |
| IdP/federation | Redirect/login callback errors | User login fail dù introspection vẫn khỏe |

**Đừng page on-call AS chỉ vì CPU 75% trong 30 giây**, nếu chưa có service degradation hoặc saturation dẫn tới rủi ro. Có thể tạo warning capacity alert, còn page ưu tiên **user-impact hoặc security invariant**.

**Mỗi dependency có owner**, nhưng người chịu incident cần nhìn **causal path**. Một AS 500 có thể do database connection pool; alert nên trỏ đến chart DB latency/pool, không chỉ log stack trace.

## 27. TLS và secret rotation: phân biệt certificate expiry với token expiry

Có ít nhất ba “thời hạn” khác nhau:

| Hết hạn | Đối tượng | Phản ứng đúng |
| --- | --- | --- |
| Access token `exp` | OAuth credential từ AS | RS từ chối token đã hết hạn |
| TLS server certificate `NotAfter` | AS endpoint certificate | TLS verification fail nếu hết hạn |
| RS introspection secret/credential rotation | RS→AS caller identity | Introspection caller có thể bị 401 |

**Alert certificate expiry** nên chạy **trước ngày hết hạn** theo chính sách (ví dụ 30/14/7 ngày), không chỉ khi TLS đã hỏng. Kiểm từ **góc nhìn network của RS**, không chỉ certificate file được deploy trên AS pod; gateway/mTLS termination có thể khác.

**Alert RS caller credential:**

- Tỷ lệ `caller_rejected` tăng từ một service/region.
- AS log cho thấy client auth failure với một **registered caller alias**, không tiết lộ secret.
- Auth config mismatch sau rotate, Client secret version không đồng bộ.
- Secret-manager lease/permissions fail khiến AS/RS không đọc được credential.

**Rotation không tự revoke các access tokens đã cấp**. Không trộn `RS introspection credential rotation` với `user access token revocation`.

### Một quy trình an toàn khi alert sau secret rotation

1. Xác nhận **đích introspection URI** và caller alias được tin cậy.
2. Kiểm **version/rollout** giữa AS và RS, dual-secret overlap chỉ nếu AS hỗ trợ.
3. Không gửi secret trong alert, trace hoặc ticket.
4. Kiểm HTTP status AS→RS và test synthetic `active:true`/`active:false`.
5. Khôi phục dưới nguyên tắc **fail closed**; không tự tắt Client authentication tại AS để giảm 401.

## 28. Clock skew: phát hiện rủi ro expiry giả và token được chấp nhận quá hạn

Opaque token thường có `exp` trong introspection metadata nếu AS–RS contract cung cấp; AS cũng có clock riêng để tính `active`.

```text
AS clock = 12:00:00
RS clock = 12:00:09
token exp= 12:00:06

AS kiểm tại 12:00:00 -> active
RS kiểm exp theo clock nhanh -> expired
```

Ngược lại, RS clock **chậm** có thể chấp nhận cache positive quá hạn nếu chỉ dựa trên time local. Alerts:

- NTP/chrony/node clock offset vượt policy.
- AS–RS `active:true` nhưng RS local `exp` đã quá hạn xuất hiện bất thường.
- Token issuance time/expiry skew mismatch tăng sau host/container migration.
- Replica server clock drift làm revoke events ordering không ổn định.

**Không tự thêm “grace period 5 phút” vào expiry** để giảm 401 mà không được security review. Leeway là nới cửa sổ chấp nhận token, có risk. Sửa clock sync, timestamp units và metadata parsing trước; với `active:false` từ trusted AS, RS không bỏ qua chỉ vì local `exp` còn tương lai.

## 29. Security anomaly alerts: không nhầm “bất thường” với “tấn công”

AS có thể thấy:

- Nhiều `invalid_client` từ một integration mới triển khai sai credentials.
- Introspection requests với token unknown tăng mạnh (có thể bug hoặc probing).
- Refresh-token family reuse tăng (race hoặc token theft).
- Spike `caller_rejected` sau IAM policy update.
- Revoke attempts từ OAuth Client không có quyền với token khác.
- Đồng loạt access token `active:false` sau admin security event.

Một alert security cần **context ít PII** và **tránh suy danh tính/thủ phạm**:

```json
{
  "event_type": "as_introspection_caller_rejected",
  "timestamp": "2027-01-01T12:00:00Z",
  "as_region": "apac-1",
  "caller_profile": "orders-rs",
  "reason_class": "client_authentication_failed",
  "request_id": "req-8c1b",
  "decision": "DENY"
}
```

Đây là **application audit schema minh họa**, không phải chuẩn RFC. Nếu cần điều tra Client/subject-specific activity, dùng **protected audit store** với scope access, retention và legal/privacy policy; **không đưa subject/email/token vào Prometheus labels**.

**Correlation có tính giải thích nhưng không luôn chứng minh nguyên nhân.** Một lượng invalid-token tăng chưa đủ kết luận brute-force, còn nhiều caller 401 chưa đủ kết luận secret bị lộ.

## 30. Tenant và Client isolation: một AS phục vụ nhiều khách hàng

AS multi-tenant có thể phục vụ:

```text
Tenant Acme -> Client acme-web -> orders-api
Tenant Beta -> Client beta-bff -> orders-api
Tenant Gamma -> Client gamma-batch -> billing-api
```

Alert cần ngăn hai lỗi:

1. **Bỏ sót outage chỉ ảnh hưởng một tenant/RS profile** khi metrics aggregate toàn AS vẫn khỏe.
2. **Tạo quá nhiều time series/alerts** khi label chứa tất cả tenants/Clients/users.

Giải pháp:

- Theo dõi **fixed registered RS caller profiles**, **regions** và **service tiers** với cardinality giới hạn.
- Synthetic canary cho **đại diện các policy/trust profiles** có rủi ro cao.
- Triage per-tenant bằng **restricted logs** hoặc query có kiểm soát, không mặc định public dashboard.
- Kiểm **audience/issuer/tenant resource policy** qua canary hoặc integration test; không suy từ AS 2xx rate.
- Đảm bảo caller profile `orders-rs` không được thấy metadata token thuộc resource khác khi policy không cho phép.

**Một token `active:true` không cho phép RS đọc mọi tenant.** Monitoring AS có thể xác minh token state/metadata disclosure; **object-level authorization** còn thuộc RS/application. Vì vậy security test và telemetry của cả hai tầng mới đủ.

## 31. Distributed tracing từ RS tới AS: trace cùng request nhưng không chứa token

Một request protected API có nhiều spans:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant I as RS introspection HTTP client
    participant A as Authorization Server
    participant D as AS token database
    C->>R: GET /orders/42 Bearer T
    R->>R: Extract token / cache lookup
    R->>I: On cache miss call introspection
    I->>A: POST /introspect trace context
    A->>A: Authenticate RS caller
    A->>D: Token state lookup
    D-->>A: Active/state outcome
    A-->>I: RFC7662 response
    I-->>R: Validated principal / typed error
    R-->>C: API response after authorization
```

**Những span attributes an toàn theo allowlist**:

| Span | Attributes ví dụ | Không ghi |
| --- | --- | --- |
| RS inbound | `service.name`, HTTP method, matched route, status class | Raw URL query chứa token, cookie, Authorization |
| RS cache | hit/miss, cache policy version, latency | Raw cache key nếu key mang token/HMAC |
| RS outbound introspection | trusted AS alias, outcome, duration, retry attempt | `token` form value, Basic secret |
| AS inbound | endpoint, caller-profile alias, status class | Raw credential, token string |
| AS token lookup | state class, DB operation, latency | Full token-state row, subject PII |
| RS authorization | policy ID/version, decision class | Object payload, tenant/user identifiers tùy tiện |

**Trace context như `traceparent` không tự là authentication**; nó chỉ liên kết spans. AS vẫn phải kiểm **RS caller credentials**, và không được tin `X-User-ID`/`tenant_id` từ trace baggage do Client đưa.

**Trace sampling có thể làm mất các lỗi hiếm.** Với security-critical outcomes như revoke-stale detection, cần **metric counter/audit event** độc lập hoặc tail sampling có governance; không chỉ dựa vào vài sampled traces.

## 32. Structured logs: schema, redaction và retention

Ví dụ một bản ghi **AS introspection dependency error** được phép:

```json
{
  "time": "2027-01-01T12:00:00Z",
  "service": "orders-api",
  "event": "oauth_introspection_failed",
  "trusted_as_alias": "primary-as",
  "region": "apac-1",
  "caller_profile": "orders-rs",
  "outcome": "timeout",
  "duration_ms": 900,
  "retry_attempts": 1,
  "request_id": "req-test-61",
  "trace_id": "trace-synthetic-17",
  "decision": "FAIL_CLOSED"
}
```

Không được ghi:

```text
Authorization: Bearer <raw_token>
Authorization: Basic <rs_client_secret>
refresh_token=<raw_refresh_token>
DPoP: <signed_proof>
introspection POST body: token=<raw_token>
full request URL with ?access_token=...
sub/email/phone/tenant/object payload without explicit need
private key or KMS/HSM secrets
```

**Redaction cần áp dụng ở nhiều nơi**: application HTTP client logging, reverse proxy access/error logs, distributed tracing instrumentation, exceptions, APM agents, SIEM forwarders, heap dumps và CI artifacts.

```text
Minimum incident log record:
  who in infrastructure? trusted AS/RS service alias
  what happened?   bounded enum outcome
  where?           region and endpoint ID
  when?            UTC timestamp
  correlation?     request ID/trace ID with access controls
  policy?          version or rule ID
  secret?          NEVER
```

**Retention** theo privacy/compliance policy; quyền đọc security audit không mặc định dành cho mọi developer. HMAC fingerprints dù không lộ raw token vẫn có thể **linkable**; chỉ dùng khi thật sự cần và có purpose/retention bảo vệ.

## 33. Spring Boot / Micrometer: đo đúng chỗ, không double-count

Với **Spring Boot 3.x / Spring Security 6.x**, có thể dùng **Micrometer** để instrument:

- HTTP server requests của AS và RS.
- HTTP client calls từ RS tới AS (với trusted route, không gắn raw token).
- Caching introspector: hit/miss, load latency và selected outcome.
- Authentication and authorization decisions của RS theo bounded classes.
- AS dependency pool/DB/queue; các metric này chỉ xuất hiện khi thư viện/instrumentation được bật.

Gradle dependencies minh họa:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Spring Boot có thể expose `/actuator/prometheus` **khi được cấu hình và cấp quyền**. Không mở toàn bộ Actuator endpoints công khai:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
```

**Ví dụ không thay monitoring endpoint access policy**: bảo vệ bằng private network/mTLS, gateway/IAM hoặc cơ chế phù hợp; không đưa passwords/secret/token values vào health details.

### Instrument ở tầng nào?

Nếu bọc `OpaqueTokenIntrospector`:

```text
BearerTokenAuthenticationFilter
  -> AuthenticationManager
    -> metrics/caching introspector
       -> trusted HTTP introspector
          -> AS RFC7662 endpoint
```

Cần **ghi physical call result tại HTTP adapter** và **logical authentication result tại RS policy**. Nếu instrument ở cả adapter lẫn decorator mà cùng tăng `oauth_rs_introspection_calls_total`, tỷ lệ sẽ double-count. Đặt tên metric/operation phân biệt rõ.

Đừng đưa raw opaque token vào `MeterRegistry.counter(..., "token", token)`. Chỉ dùng outcome enums:

```java
// Pseudocode: counter name and bounded tag are application-specific.
registry.counter(
    "oauth_rs_introspection_calls",
    "resource_server", "orders-api",
    "outcome", "timeout")
    .increment();
```

**Micrometer Prometheus naming/`_total` suffix phụ thuộc meter type/exporter**; xác minh metric name thực tế ở `/actuator/prometheus` thay vì giả định Java counter name được xuất nguyên xi.

## 34. Prometheus alert rules: multi-window SLO và caller rejection

Giả định trước hết tạo các **recording rules** cho 5m/1h và metric custom. Ví dụ minh họa:

```yaml
groups:
  - name: oauth-as-slo-recording
    interval: 30s
    rules:
      - record: oauth:introspection_error_ratio:5m
        expr: |
          sum by (resource_server, region) (
            rate(oauth_rs_introspection_calls_total{
              outcome=~"invalid_response|caller_rejected|rate_limited|server_error|connect_error|timeout"
            }[5m])
          )
          /
          clamp_min(
            sum by (resource_server, region) (
              rate(oauth_rs_introspection_calls_total[5m])
            ),
            1e-9
          )
      - record: oauth:introspection_error_ratio:1h
        expr: |
          sum by (resource_server, region) (
            rate(oauth_rs_introspection_calls_total{
              outcome=~"invalid_response|caller_rejected|rate_limited|server_error|connect_error|timeout"
            }[1h])
          )
          /
          clamp_min(
            sum by (resource_server, region) (
              rate(oauth_rs_introspection_calls_total[1h])
            ),
            1e-9
          )

  - name: oauth-as-slo-alerts
    interval: 30s
    rules:
      - alert: OauthIntrospectionHighBurn
        expr: |
          (
            oauth:introspection_error_ratio:5m > 14.4 * 0.0005
          )
          and on (resource_server, region)
          (
            oauth:introspection_error_ratio:1h > 14.4 * 0.0005
          )
          and on (resource_server, region)
          (
            sum by (resource_server, region) (
              increase(oauth_rs_introspection_calls_total[5m])
            ) >= 100
          )
        for: 2m
        labels:
          severity: critical
          team: identity-platform
        annotations:
          summary: "Opaque token introspection error budget burn"
          description: "RS introspection error ratio elevated; verify AS/RS caller and cache state. Keep fail closed."

      - alert: OauthIntrospectionCallerRejected
        expr: |
          sum by (resource_server, region) (
            increase(oauth_rs_introspection_calls_total{
              outcome="caller_rejected"
            }[5m])
          ) >= 5
        for: 2m
        labels:
          severity: high
          team: identity-platform
        annotations:
          summary: "RS introspection caller authentication rejected"
          description: "Check AS caller policy and secret rotation; this does not prove user token expiry."

      - alert: AuthorizationServerScrapeFailed
        expr: |
          up{job="authorization-server"} == 0
          or absent(up{job="authorization-server"})
        for: 3m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Authorization Server telemetry endpoint unavailable"
          description: "Verify scrape/collector; do not assume AS itself is down from scrape failure alone."
```

**Đọc kỹ trước khi áp dụng:**

1. `0.0005` tương ứng **availability SLO 99.95%**, còn `14.4` là **burn threshold minh họa**.
2. `for: 2m` và 5m/1h phải được tune theo AS traffic, release frequency, alert latency và on-call workload.
3. `oauth_rs_introspection_calls_total` **không được Spring sinh tự động**; phải instrument và xác nhận series.
4. Khi bad outcomes hoàn toàn không có, PromQL numerator có thể **không sinh vector**. Điều đó bình thường với good state nhưng phải có telemetry health check, không suy “NoData = healthy”.
5. `up` scrape thất bại không đủ chứng minh AS process chết; có thể lỗi mạng tới exporter. Correlate với synthetic HTTP probe/RS symptoms.
6. `caller_rejected` tăng có thể là misconfiguration của một RS, do đó **team routing** nên gửi tới AS/IAM và đúng RS owner thay vì chỉ một pager chung.
7. Các metric labels/grouping phải khớp deployment thực và **Prometheus rule lint/unit tests**; snippet chưa được chạy trong môi trường người học.

**Không alert trên một `active:false` đơn lẻ bằng rule HighBurn** vì đây là legitimate protocol response, đã được loại khỏi bad numerator.

## 35. Alert routing, deduplication và notification payload

Ví dụ ý tưởng cấu hình Alertmanager, không chứa destination thật:

```yaml
route:
  receiver: default-oncall
  group_by: [alertname, team, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="identity-platform"
      receiver: identity-oncall
    - matchers:
        - team="observability"
      receiver: observability-oncall

receivers:
  - name: default-oncall
    webhook_configs:
      - url: https://oncall.example.test/webhooks/default
  - name: identity-oncall
    webhook_configs:
      - url: https://oncall.example.test/webhooks/identity
  - name: observability-oncall
    webhook_configs:
      - url: https://oncall.example.test/webhooks/observability
```

**URLs trên là placeholder của môi trường test**, không phải webhook đang hoạt động. Trong production, endpoint/webhook credentials là secrets; bảo vệ notification channel, IAM, TLS và source verification.

Notification nên có:

```text
Alert: OauthIntrospectionHighBurn
Severity: critical
Affected RS: orders-api
Region: apac-1
Observed SLI: 1.2% bad introspection (window 5m)
SLO: 99.95%, burn threshold 14.4x
First observed: request time (UTC)
Suggested checks: RS caller errors, AS p99/5xx, DB pool, recent deployment
Safety: no fail-open; do not log token or RS secret
Runbook: approved internal link to AS serving incident procedure
```

**Đừng đưa raw token, PII, RS client credentials, URLs chứa access_token hoặc full stack traces vào alert annotations.** Vùng `region` và `resource_server` là thuộc tính hạ tầng hữu hạn; không dùng dynamic user/tenant IDs trong `group_by`.

**Dedup** theo incident triệu chứng (verification unavailable) và inhibition của các alert phụ thuộc có thể giảm noise, nhưng **không suppress security-critical revoked-token accepted alert** chỉ vì AS đang có outage.

## 36. Kiểm thử alert bằng synthetic probes, fault injection và rule tests

Một alert rule **chưa có giá trị vận hành** nếu chỉ được viết trong YAML mà chưa từng chứng minh **trigger, routing và reset** khi có sự cố giả lập. Hãy kiểm ít nhất ba lớp:

**Lớp A — Prometheus expression/unit test**

- Counter `oauth_rs_introspection_calls_total` với 1% bad / 5m và 1h phải vượt threshold.
- 0% bad nhưng có `success_inactive` lớn **không được trigger AS outage**.
- Tỷ lệ bad cao nhưng chỉ 2 requests **không page** nếu traffic floor là 100/5m.
- Bad ratio vừa hết ngưỡng phải **resolve sau `for`/evaluation interval** đã định.
- Scrape target absent/down tạo **telemetry alert**, không tự mặc định AS outage.
- Đổi tên outcome/label phải làm test FAIL hoặc điều chỉnh rule, không âm thầm bỏ mất numerator.

**Lớp B — HTTP/AS synthetic probes**

- Test RS caller được cấp quyền gọi AS `/introspect` với **synthetic active token**.
- Test **synthetic inactive/revoked token** trả `active:false` theo AS policy.
- Token endpoint thử grant bằng **test-only Client** được AS sandbox cấp quyền.
- Revocation test synthetic kiểm **AS commit→RS last-accept** trong SLO.
- Không để canary xuất hiện như user thật trong security alerts hoặc tính chung **login conversion metrics** mà không phân loại test traffic.

**Lớp C — fault injection**

```text
Injection: RS caller secret sai
Expected: caller_rejected increases
Alert: OauthIntrospectionCallerRejected fires
Safety: RS denies access, does NOT accept invalid token

Injection: AS DB pool exhausted
Expected: AS p99 + timeout/server_error increases
Alert: HighBurn plus DB saturation correlation
Safety: no cache stale beyond policy

Injection: revoked-token RS cache stale past deadline
Expected: synthetic revocation SLO probe fails
Alert: security-critical to AS/RS owners
Safety: do not suppress due to AS outage
```

**Không chạy fault injection phá hủy trên AS production** nếu không có quy trình được duyệt; dùng môi trường staging giống production, synthetic identities và scope rõ. Với canary production đã được phê duyệt, giới hạn tần suất, quyền và test cleanup.

## 37. Ma trận 60 kịch bản cảnh báo Authorization Server

| ID | Tình huống | Alert/quyết định mong đợi |
| --- | --- | --- |
| AL01 | RFC 7662 `active:true`, HTTP 200 | Không AS outage |
| AL02 | RFC 7662 `active:false`, HTTP 200 | Không tính bad serving; chỉ theo dõi inactive trend |
| AL03 | RFC 7662 HTTP 200 thiếu `active` | `invalid_response`, fail closed, contract alert |
| AL04 | `active` string `"true"` | Invalid response, không auto-coerce |
| AL05 | AS HTTP 500 introspection | `server_error`, burn budget |
| AL06 | AS HTTP 503 introspection | `server_error`, AS dependency triage |
| AL07 | AS HTTP 429 | Rate-limit outcome, bounded retry |
| AL08 | RS→AS connect timeout | `connect_error`, network/AS check |
| AL09 | RS→AS read timeout | `timeout`, tail latency check |
| AL10 | AS slow drip dưới read-timeout mỗi chunk | Total deadline test, không treo vô hạn |
| AL11 | TLS verification failure | `connect_error`/TLS class; không disable TLS |
| AL12 | AS HTTP 401 do RS caller secret | `caller_rejected`, IAM/secret rotation alert |
| AL13 | AS HTTP 403 do caller policy | Caller authorization alert, không user expired |
| AL14 | RS protected API `401 invalid_token` bình thường | Không coi luôn AS down |
| AL15 | RS `401` spike do AS timeout mapped sai | Phát hiện exception mapping qua RS+AS metrics |
| AL16 | RS token active thiếu scope → 403 | Không AS availability alert |
| AL17 | RS tenant/object authorization 403/404 | Theo policy riêng, không AS latency alert |
| AL18 | AS 200 `active:true` nhưng wrong audience | RS policy reject, security indicator |
| AL19 | AS `active:true` nhưng `exp` quá hạn | Contract/clock anomaly |
| AL20 | AS `active:false` tăng khi logout hàng loạt | Expected behavior nếu approved; không page AS |
| AL21 | AS `active:false` tăng sau Client bug | Warning identity/client team |
| AL22 | Token endpoint `invalid_grant` bình thường | Không đánh đồng AS outage |
| AL23 | Refresh-token reuse spike sau mobile deploy | Điều tra single-flight/rotation, không kết luận attacker |
| AL24 | Token issuance 5xx tăng | AS token-serving alert |
| AL25 | Client authentication `invalid_client` spike | Credential/config/security anomaly |
| AL26 | Confidential Client secret rotation mismatch | Caller/Client-specific alert |
| AL27 | Grant issuance latency tăng khi DB write pool đầy | Alert impact + root cause |
| AL28 | Revocation endpoint 200 với unknown token | Không báo “revoke failed” |
| AL29 | AS revoke commit nhưng RS stale accepts T | Critical nếu vượt SLO |
| AL30 | Revocation outbox oldest pending age tăng | Invalidation warning/high |
| AL31 | Event consumer lag vượt revoke budget | High/security risk |
| AL32 | Duplicate invalidation event | Không double-apply lỗi; không spam alert |
| AL33 | Out-of-order invalidation versions | Không rollback state; telemetry version conflict |
| AL34 | Late introspection active response sau revoke event | Fencing/tombstone test + critical nếu stale accept |
| AL35 | Positive cache TTL lớn hơn `exp` | Security policy alert/test fail |
| AL36 | Cached `active:true` sau revoke nhưng trong budget | Đo staleness; không tự coi violation |
| AL37 | Cache expired + AS timeout → RS fail closed | Verification unavailable; không fail-open |
| AL38 | RS chọn stale positive vì “AS down” | Critical security invariant failure |
| AL39 | AS region B replica lag tăng | Regional freshness alert |
| AL40 | Primary partition và replica vẫn trả state cũ | Security deadline test |
| AL41 | AS failover sang replica chưa catch up | Consistency/on-call alert |
| AL42 | Một RS caller outage, AS global metric vẫn khỏe | RS-scoped metric/alert phải thấy |
| AL43 | Nhiều RS cùng timeouts, AS metrics mất | Detect RS impact và telemetry blind spot |
| AL44 | AS p99 cao nhưng requests timeout không trong histogram | Alert error + latency, không p99-only |
| AL45 | AS low traffic không đủ mẫu cho ratio alert | Synthetic probe/missing-data check |
| AL46 | AS high QPS nhưng errors và latency bình thường | Capacity warning, không tự critical |
| AL47 | DB pool connections exhausted | Dependency correlation alert |
| AL48 | Redis eviction/miss spikes | Cache/stability investigation |
| AL49 | HSM/KMS failure ảnh hưởng token issuance | Token endpoint serving incident |
| AL50 | AS TLS certificate sắp hết hạn | Advance expiry warning, không nhầm token `exp` |
| AL51 | AS node clock lệch nhiều | Clock-skew risk alert |
| AL52 | Một region dùng CA trust bundle cũ | Region-specific TLS alert |
| AL53 | DPoP proof replay spikes | Sender-proof security event, không kết luận token revoked |
| AL54 | mTLS sender cert mismatch spike | Sender-binding alert, không AS DB outage |
| AL55 | RS token authorization bypass do bad chain | Security canary/test alert |
| AL56 | Instrumentation gửi raw token vào metric label | Privacy/security gate FAIL |
| AL57 | Prometheus series cardinality tăng đột biến | Observability saturation alert |
| AL58 | Outcome taxonomy đổi không cập nhật PromQL | Rule test FAIL |
| AL59 | Alert fires nhưng webhook/pager unreachable | Notification delivery health alert |
| AL60 | AS recovered nhưng alert không resolve | Query/staleness/`for`/routing regression test |

**Không chạy tất cả 60 case trong một unit test.** Dùng Prometheus rule tests, HTTP AS stubs, Spring integration tests, chaos/fault injection và runbook drill theo đúng phạm vi. Với các yếu tố chưa triển khai (DPoP, multi-region, outbox), ghi **NOT APPLICABLE** chứ không dựng telemetry giả.

## 38. Case study: “AS down” nhưng căn nguyên là introspection secret rotation

### 38.1. Bối cảnh

Giả sử:

```text
Resource Servers:
  orders-api   -> caller alias orders-rs
  billing-api  -> caller alias billing-rs

Authorization Server:
  auth.example.test

RS positive introspection cache:
  max 2s, cap by exp and revocation budget

AS SLO:
  99.95% introspection serving success/30 days
```

Kế hoạch rotate RS introspection Client secrets. AS rollout **ngừng chấp nhận orders-rs credential phiên bản cũ**, nhưng một số orders pods chưa nạp secret mới.

### 38.2. Dữ liệu quan sát

```text
09:00  orders RS cache hit 78%, AS caller_rejected <0.1%
09:02  AS secret policy deployed
09:03  orders RS caller_rejected 70% of physical AS calls
09:04  orders API verification_unavailable rises
09:05  billing RS still healthy
09:06  AS global CPU/DB p99 nominal; AS endpoint still responds HTTP 401
```

Đội phản ứng sai có thể nhìn 401 tăng và kết luận **user access tokens expired/revoked**, rồi buộc tất cả users refresh/login lại. Nhưng:

- AS **không** nhất thiết down: nó từ chối **RS caller credentials**.
- `active` của user token **chưa được kiểm** trong những AS 401.
- Billing không lỗi, gợi ý **caller-specific rollout mismatch**.
- Orders API có thể vẫn cho qua cached positive trong TTL ngắn, rồi lỗi tăng khi cache hết hạn.

### 38.3. Alert tốt phải định tuyến theo service và nguyên nhân

```text
Alert:
  OauthIntrospectionCallerRejected
Affected:
  orders-api, apac-1
Evidence:
  RS→AS HTTP 401 caller auth; AS global 5xx low
Probable dependency:
  client credential version mismatch
Action:
  verify rollout state and AS accepted credential versions
Safety:
  never bypass AS caller auth; keep RS fail closed
```

**Không gửi secret vào alert**. Chỉ gửi alias/version metadata với IAM control. Tùy AS policy, có thể rollback credential rollout hoặc hoàn tất RS secret update bằng **đường quản trị được kiểm soát**; không tự thêm một credential mặc định dễ đoán.

### 38.4. Case study đối chứng: AS DB thật sự quá tải

Một hôm khác, AS database pool đầy:

```text
orders + billing both: timeouts/5xx
AS processing p99: 5s
DB pool pending: high
OAuth token endpoint issued/s: drops
AS caller_rejected: near baseline
```

Lúc này page **AS serving on-call**, đi theo DB/connection pool runbook. Hai sự cố đều làm **Client-facing protected API thất bại**, nhưng cần đội xử lý và phương án giảm tải khác nhau.

### 38.5. Bằng chứng khắc phục

Sau rollout fix:

1. Orders RS caller authentication success trở về baseline.
2. HTTP introspection AS trả **`active:true` cho synthetic active token**, **`active:false` cho synthetic revoked token**.
3. Orders protected API cho token active + đúng scope/owner được phép; token revoked tiếp tục bị chặn.
4. Cache không chấp nhận expired/revoked token vượt TTL budget.
5. AS token/refresh endpoints giữ đúng error semantics; Client không còn refresh-loop.
6. Alert `caller_rejected` resolve, metrics/trace vẫn được ghi và không có raw token.

**Chỉ “401 giảm” không đủ** nếu đội fix bằng cách **bỏ xác thực introspection hoặc chuyển sang `permitAll`**. Khắc phục phải bảo toàn security invariants.

## 39. Runbook, checklist production và 40 anti-pattern

### 39.1. Runbook khi `OauthIntrospectionHighBurn` firing

**Mục tiêu:** xác định **RS nào bị ảnh hưởng, AS có phục vụ requests không, nguyên nhân nằm ở caller auth/network/AS dependencies hay token state**, rồi khôi phục **không fail-open**.

**Bước 1 — Xác nhận alert và tác động:**

1. Đọc `resource_server`, `region`, SLI window, bad outcomes và traffic floor; tránh page dựa trên 2 requests.
2. So **RS verification_unavailable** với protected API 5xx/latency; tách token invalid/403 business đúng policy.
3. Kiểm alert là **số liệu mới** hay một Prometheus target mất scrape/collector lag.
4. Đối chiếu **thời điểm deploy/secret rotation**, AS endpoint changes, DNS/TLS updates.
5. Kiểm AS HTTP `/introspect` inbound traffic/5xx/p99 và RS physical attempts, xem mismatch trước AS.

**Bước 2 — Phân loại:**

6. `caller_rejected` tăng → RS caller secret/authz/AS IAM policy, không tự reset user tokens.
7. `timeout`/`server_error` tăng trên nhiều RS → AS serving/DB pool/network overload.
8. AS no error nhưng RS connect_error tăng → ingress/DNS/TLS/truststore hoặc policy mạng của RS.
9. `success_inactive` tăng nhưng AS serving bình thường → token issuance/refresh/revocation/clock/Client bug, không mặc định AS down.
10. Token endpoint/grant refresh cũng chậm → xét AS shared dependency/refresh storm.

**Bước 3 — Contain an toàn:**

11. Giữ **fail-closed** khi không có token validation còn tin cậy.
12. Không tăng cache `active:true` TTL quá `exp` hoặc revocation budget chỉ để giữ số 200.
13. Không tắt TLS verification, RS introspection caller authentication hoặc issuer/audience checks.
14. Nếu AS overloaded, giảm retries quá mức, bật bounded backoff/jitter/bulkhead phù hợp; giữ client-facing error semantics đúng.
15. Nếu caller secret rollout lỗi, sửa thông qua secret manager/approved rollback; **không gửi secrets vào chat/ticket**.

**Bước 4 — Xác minh phục hồi:**

16. Synthetic active token cho authorized RS caller trả `active:true`.
17. Synthetic revoked token trả `active:false` và RS protected request bị chặn trong SLO.
18. AS token issuance/refresh endpoints hết spike lỗi không mong đợi, nhưng vẫn xử lý invalid grants đúng.
19. Quan sát p95/p99, error-budget burn giảm và alerts resolve ổn định trong ít nhất cửa sổ được duyệt.
20. Đóng incident với **root cause, blast radius, regression/fault tests, telemetry gap và runbook updates**.

### 39.2. Runbook khi revoked token vẫn được RS chấp nhận

Đây là **security-critical incident**; đừng chờ SLO burn nếu có bằng chứng đáng tin.

1. Xác minh token synthetic/test hoặc bằng chứng AS authoritative state **đã revoked**; không paste token raw.
2. Xác nhận AS **commit timestamp** và revocation policy (token-only, grant-wide, refresh family).
3. Phân biệt request đã bắt đầu authentication **trước commit** với request xác thực mới **sau deadline**.
4. Kiểm AS replicas có còn `active:true` vì lag/partition không.
5. Kiểm RS cache TTL, `expireAfterAccess`, stale-if-error và in-flight loader sau invalidation.
6. Kiểm event outbox, consumer lag, tombstone/fencing generation.
7. Xác định **pods/regions vẫn accept**; một instance deny không chứng minh mọi instance deny.
8. Có thể invalidate cache namespace có phạm vi hoặc buộc trusted online validation theo kế hoạch xử lý được duyệt; không cho bypass trên outage.
9. Đo lại AS commit→last accept, tạo deterministic regression test cho failure mode.
10. Rà soát phạm vi dữ liệu bị truy cập, audit, privacy/compliance và incident reporting theo quy trình.

**Nếu hệ không có online AS hoặc state freshness đủ mạnh để đáp ứng immediate revoke**, phải **đánh giá lại kiến trúc hoặc SLO**; alert liên tục không thể tự giải quyết guarantee bất khả thi.

### 39.3. Checklist trước khi bật alerts cho AS

| Câu hỏi | Bằng chứng PASS |
| --- | --- |
| Định nghĩa outcome rõ và mutually exclusive? | Telemetry taxonomy contract tests |
| AS và RS physical/logical attempts tách riêng? | Trace/test fixture |
| `active:false` được tính là protocol success? | Rule tests |
| `caller_rejected` tách user `invalid_token`? | Cross-channel auth failure tests |
| SLI numerator/denominator đúng? | Synthetic Prometheus counter series |
| SLO/error budget có owner? | Approved SLO document |
| Threshold có traffic floor? | Low/high traffic replay tests |
| P99 histogram có buckets gần request deadline? | Exported histogram inspection |
| AS timeouts/429/5xx đều hiện trong error rates? | Fault injection |
| AS caller secret rollover có alert riêng? | Secret rotation drill |
| AS token/refresh endpoints có serving alerts? | Grant error classification tests |
| Revocation lag được đo từ authoritative commit? | Revoke→RS canary |
| Positive cache TTL ≤ exp và revoke budget? | Fake Clock/cache test |
| AS replica lag có visibility alert? | Multi-region consistency tests |
| Outbox/consumer lag có SLO alert nếu dùng event? | Queue fault injection |
| AS DB pool, KMS/HSM và TLS lifecycle có owner? | Dependency runbooks |
| Clock drift/NTP được monitor? | Time synchronization checks |
| Metrics không chứa token/`sub`/Client secret? | CI regex + manual security review |
| Logs/traces có redaction ở HTTP client/gateway? | Synthetic leakage tests |
| Dashboard có phân biệt AS 200 active:false? | Sample data review |
| Alert rule lint/unit test đã chạy? | CI validation outcome |
| Alertmanager route đúng đội và bảo mật? | Test notification/inhibition |
| Pager/webhook delivery có health signal? | Delivery failure drill |
| Synthetic canaries an toàn/clean up? | Test-only IAM/retention controls |
| Runbook có đường giữ fail-closed? | Security sign-off |
| Đã kiểm telemetry mất dữ liệu? | Collector/scrape outage test |
| Đã test một RS profile hỏng nhưng AS global khỏe? | Per-RS test |
| Đã test AS backend outage toàn vùng? | Multi-RS symptom correlation |
| Có báo cáo phạm vi coverage và chưa test? | Release checklist |

**Checklist là cổng chất lượng, không phải việc tick bằng cảm tính.** Mỗi tiêu chí nên có alert rule ID, dashboard, test ID, owner và bằng chứng thực trong release review.

### 39.4. Những hiểu lầm/anti-pattern cần loại bỏ

1. **“AS /introspect HTTP 200 luôn nghĩa token active.”** Sai: có thể `active:false`.
2. **“`active:false` chắc chắn là AS hỏng.”** Sai: revoked/expired/unknown/Caller disclosure.
3. **“AS HTTP 401 nghĩa user access token expired.”** Sai nếu RS introspection caller credentials bị từ chối.
4. **“RS 401 spike luôn do Authorization Server.”** Có thể Client bugs, clock, Bearer resolver, RS filter config.
5. **“HTTP 403 do token expired.”** Thường authenticated nhưng thiếu quyền; phải phân loại.
6. **“Giảm 401 bằng `permitAll` là cách khôi phục.”** Fail-open, vi phạm bảo mật.
7. **“Cache `active:true` vô hạn khi AS down giúp availability.”** Nguy cơ accept expired/revoked token.
8. **“HMAC cache key chứng minh token vẫn active.”** Không: chỉ giảm exposure raw key.
9. **“High cache hit ratio nghĩa revoke an toàn.”** Không: có thể cache stale.
10. **“AS p99 thấp chứng minh không timeout.”** Không nếu histogram loại requests timeout.
11. **“AS CPU thấp chứng minh RS→AS healthy.”** Không nếu lỗi DNS/TLS xảy ra trước AS.
12. **“AS incoming QPS không đổi nghĩa RS retries không tăng.”** Không nếu gateway hoặc network chặn.
13. **“Tất cả OAuth 4xx đều là lỗi AS server.”** Không: expected invalid_grant/invalid_client có thể theo contract.
14. **“`invalid_grant` luôn do hacker.”** Có thể expired/revoked refresh token hoặc rotation race.
15. **“Refresh token reuse luôn chứng minh attacker.”** Không: retry/concurrency/lost response.
16. **“Bearer access token dùng lặp lại là refresh-token reuse.”** Không.
17. **“Revoke HTTP 200 nghĩa mọi Resource Server ngừng accept ngay.”** Không: cache/replica lag.
18. **“Đo revoke lag từ Client HTTP response luôn chính xác.”** Cần authoritative commit time.
19. **“Một pod từ chối token chứng minh cả region an toàn.”** Không.
20. **“AS replica eventually consistent tự đáp ứng immediate revoke.”** Không nếu không có freshness bound.
21. **“Event invalidation không bao giờ mất/trùng/đảo.”** Không: cần idempotency/recovery tests.
22. **“Xóa cache xong sẽ không bao giờ có loader cũ ghi lại.”** Không nếu thiếu fencing.
23. **“Introspection metric label nên có raw token để debug.”** Credential exfiltration risk.
24. **“`sub`/email giúp metric hữu ích hơn.”** Cardinality/privacy risk cao.
25. **“Trace baggage từ Client là trusted tenant context.”** Không: trace correlation không phải auth.
26. **“CORS Origin cho phép nghĩa token valid.”** Không: browser policy khác authorization.
27. **“DPoP proof đúng nghĩa token revoked được phép.”** Không.
28. **“mTLS client cert đúng cho phép bỏ `active` check.”** Không.
29. **“TLS server cert expiry là OAuth access token expiry.”** Hai vòng đời khác.
30. **“Secret rotate tự revoke user access tokens đã cấp.”** Không mặc định.
31. **“Tỷ lệ lỗi không cần mẫu số và traffic floor.”** Low traffic gây alert nhiễu.
32. **“Số AS 5xx bằng 0 nghĩa hoàn toàn khỏe.”** Có thể không scrape metric hoặc lỗi ở RS mạng.
33. **“NoData là healthy.”** Blind spot; cần missing-metrics alert.
34. **“Đếm AS timeout vào `success_inactive` sẽ giảm complexity.”** Che mất dependency outage và gây Client logout sai.
35. **“Một metric đủ chứng minh an ninh token.”** Cần tests/canary/AS+RS correlation.
36. **“Prometheus rules đúng cú pháp nghĩa alert hữu ích.”** Phải kiểm condition, routing, false positives và runbook.
37. **“Page mọi lần 429 là cách giảm overload.”** Có thể tạo alert storm; cần threshold/impact.
38. **“Critical security canary có thể bị suppress vì AS đang down.”** Không nếu có bằng chứng bypass.
39. **“AS on-call chịu trách nhiệm sửa mọi RS filter bug.”** Phải route theo trust boundary/owner.
40. **“Giảm alert count bằng bỏ logging/revocation validation.”** Sai: phải cải thiện taxonomy và giảm noise mà giữ security invariants.

## 40. Câu hỏi tự kiểm tra, bài tập và ghi nhớ

### 40.1. Câu hỏi tự kiểm tra

1. Vì sao alert “RS HTTP 401 tăng” chưa đủ để kết luận Authorization Server outage?
2. `active:false` theo RFC 7662 có nghĩa gì và vì sao đây có thể là introspection protocol success?
3. AS `/introspect` HTTP 401 thường đang từ chối loại credential nào?
4. Client→AS `/token` `invalid_grant` khác RS→Client `invalid_token` như thế nào?
5. RS→AS DNS timeout khác AS xử lý HTTP 500 ra sao đối với instrumentation hai đầu?
6. Thế nào là **physical introspection attempt**, **logical verification** và **protected API request**?
7. Khi RS cache hit, vì sao AS QPS có thể thấp dù protected API traffic rất cao?
8. Một SLI availability cần định nghĩa **tử số, mẫu số, source và window** như thế nào?
9. Vì sao `success_inactive` nên loại khỏi numerator của **introspection serving error rate**?
10. Vì sao `caller_rejected` là lỗi usability của RS integration nhưng có thể là AS security policy hoạt động đúng?
11. Availability SLO 99.95% nghĩa error budget fraction bao nhiêu?
12. Burn rate được tính từ observed bad fraction và allowed error fraction như thế nào?
13. Multi-window alert tốt hơn một threshold 1 phút đơn lẻ ở điểm nào?
14. Vì sao thêm traffic floor vào alert ratio?
15. Với RS low-traffic, làm sao phát hiện AS outage nếu không đủ denominator?
16. Một Prometheus histogram p99 có thể che timeout như thế nào?
17. Vì sao cần phân biệt AS server processing latency và RS-observed round trip?
18. Các label nào có thể tạo high cardinality hoặc lộ token/PII?
19. Vì sao raw opaque access token không được đưa vào log, trace, metrics hoặc alert annotation?
20. HMAC fingerprint có loại bỏ hoàn toàn rủi ro privacy/tracking không?
21. Khi AS metrics không xuất hiện, vì sao không mặc định đó là 0 errors?
22. `up{job="authorization-server"} == 0` có chứng minh AS process chết không?
23. Alert RS caller secret rotation mismatch nên route cho những owner nào?
24. Vì sao `active:false` spike sau revoke hàng loạt có thể là behavior đúng?
25. Vì sao refresh-token reuse không luôn chứng minh attacker?
26. Thời điểm nào thích hợp làm mốc bắt đầu đo revocation propagation?
27. Vì sao HTTP 200 từ RFC 7009 revocation endpoint không chứng minh token đã bị mọi RS từ chối?
28. Invalidation event bị trễ, mất, trùng hoặc đảo thứ tự gây những failure modes nào?
29. Tombstone/generation fencing chống race nào trong cache?
30. AS replica lag và RS positive TTL có thể cộng rủi ro staleness ra sao?
31. Nếu AS dùng eventual consistency, alert có tạo được immediate revocation guarantee không?
32. Những AS dependencies nào có thể làm introspection chậm nhưng token endpoint vẫn khỏe?
33. TLS certificate expiration khác OAuth access token `exp` ở đâu?
34. RS clock nhanh/chậm có thể dẫn tới các false positive/negative nào?
35. DPoP/mTLS proof có thể thay active/revocation checks không?
36. Vì sao một RS có `aud` đúng vẫn phải kiểm tenant/object authorization?
37. Test alert rules cần những kịch bản low-traffic, missing telemetry, false-positive suppression nào?
38. Một security-critical revoked-token accepted alert có nên bị suppress khi AS outage không?
39. Trong case study, vì sao AS global 5xx thấp nhưng orders RS verification vẫn hỏng?
40. Sau incident, ngoài “401 giảm”, phải có những bằng chứng nào chứng minh security còn nguyên?

### 40.2. Bài tập xây hệ thống cảnh báo cho AS đa Resource Server

Giả định một SaaS:

```text
Authorization Server:
  https://auth.example.test
  RFC 7662 introspection
  RFC 7009 token revocation
  /oauth2/token: authorization_code, refresh_token, client_credentials

Resource Servers:
  orders-api (3 pods/region)
  billing-api (2 pods/region)

Regions:
  region-a, region-b

AS token-state:
  authoritative primary in region-a
  read replica in region-b
  optional outbox + event bus for revocation

RS positive cache:
  max 2 seconds, capped by exp and approved revocation budget

Example SLO:
  99.95% introspection serving success over 30 days
  revocation staleness <= 5 seconds for supported topology

Test traffic:
  synthetic active, inactive and revoked opaque access tokens
  low traffic off-peak, high QPS during peaks
```

**Nộp 12 đầu ra:**

1. **Sơ đồ luồng** Client→RS→AS→token-state và các vị trí phát metrics/traces.
2. **Outcome taxonomy** cho RS introspection, AS endpoint, AS token issuance, refresh/revoke và RS authentication decision.
3. **SLI/SLO document** ghi numerator/denominator, window, security/availability budget, cache/fault assumptions.
4. **Micrometer/Prometheus instrumentation plan** dùng low-cardinality labels; không log raw token/secret.
5. **PromQL error-ratio rules** trong cửa sổ 5m và 1h, traffic floor và missing-telemetry alert.
6. **Histogram p99** với buckets phù hợp RS timeout, phân biệt AS p99 và RS-observed latency.
7. **Alertmanager routing matrix** cho AS on-call, RS owners, IAM/secret rotation, security và observability.
8. **Refresh/revocation monitoring**: `invalid_grant` spikes, refresh reuse, AS revoke commits, outbox/consumer lag và revoked-token canary.
9. **Multi-region scenario** AS primary commit nhưng replica region-b trễ; chứng minh có alert nếu SLO bị vi phạm.
10. **Fault-injection test suite** cho AS 429/5xx, DNS/TLS/read timeout, caller 401, DB pool, clock skew, missing metrics và stale cache.
11. **Runbook** cho high burn, caller-secret mismatch và revoked token vẫn được RS chấp nhận.
12. **Release report**: alert rules validated, test notification, no raw secrets/PII, known limitations, owner và evidence link.

### 40.3. Tiêu chí PASS cho bài tập

Một bản thiết kế đạt khi:

- **Không đếm `active:false` hợp lệ là AS availability failure**.
- **Có khả năng phân biệt AS dependency outage với RS caller credential failure**, và có routing owner chính xác.
- **User-visible verification failure** vẫn bị đo khi AS metrics mất hoặc RS không gửi được đến AS.
- **SLI denominator tách physical attempts và logical verifications** để tránh đánh tráo error budget.
- **Latency, traffic, errors, saturation và missing telemetry** đều có cách quan sát.
- **Revocation SLO** có test bằng authoritative commit và RS last-accept, không chỉ HTTP 200 revoke.
- **Không có stale positive cache vượt `exp`/revocation budget**, không bao giờ fail-open khi không đủ validation.
- **Low-cardinality metrics** và structured logs/traces được redaction đúng, không lộ access/refresh token, RS secret hoặc private keys.
- **Alert rule unit tests, synthetic HTTP probes và notification tests** được chạy theo scope thích hợp.
- **Runbook chỉ ra hành động cụ thể**, giữ security invariants và hạn chế retry/refresh storm.
- Các tính năng không triển khai như DPoP/mTLS, outbox hoặc multi-region được ghi **ngoài phạm vi**, không tự nhận PASS.

**Ghi nhớ:** **Alert Authorization Server** trong hệ thống **OAuth 2.0 opaque access token** không thể chỉ dựa trên HTTP 401 hoặc `active:false`. Cần đo tách biệt **AS endpoint health**, **RS→AS introspection transport**, **token/refresh/revocation state** và **tác động lên protected APIs**. Theo **RFC 7662**, `active:false` đi kèm introspection HTTP 200 có thể là phản hồi hoàn toàn đúng; **AS 401 từ chối RS caller secret**, **429/5xx/timeout** và **Client→RS 401 `invalid_token`** là những tín hiệu có nguồn gốc khác nhau. Thiết kế **SLI/SLO rõ mẫu số, burn-rate nhiều cửa sổ, traffic floor, missing-telemetry alerts, p99 và dependency metrics**, đồng thời theo dõi **revocation propagation, cache TTL, replica lag, refresh-token reuse, TLS/secret lifecycle và clock skew**. **Không đưa raw token/PII vào metrics/logs/traces hoặc mở quyền khi AS gặp lỗi**. Một cảnh báo có chất lượng phải **bắn đúng, route đúng owner, cung cấp runbook và được chứng minh bằng synthetic probes/fault injection** — giữ nguyên khả năng xác minh token an toàn ngay cả khi hệ thống phân tán suy giảm.
