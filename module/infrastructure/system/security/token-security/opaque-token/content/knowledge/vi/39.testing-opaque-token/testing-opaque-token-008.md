# Kiểm thử retry khi xác thực OAuth 2.0 opaque access token

**Chương:** Testing opaque token  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Một **opaque access token** không mang claims mà Resource Server (RS) có thể mặc nhiên tự đọc để quyết định token đang active, thuộc audience nào hoặc đã bị thu hồi. Trong cấu hình dùng **OAuth 2.0 Token Introspection (RFC 7662)**, RS gửi token tới Authorization Server (AS) và nhận kết quả xác minh qua một lời gọi mạng. Chính đường gọi mạng này tạo ra câu hỏi quan trọng: **khi request introspection lỗi hoặc chậm, RS có được retry không, retry bao nhiêu lần và phải kiểm thử thế nào để không ảnh hưởng bảo mật?**

Retry hữu ích khi AS tạm thời quá tải, kết nối bị đóng đột ngột, một replica vừa chuyển trạng thái hoặc mạng có lỗi ngắn. Nhưng **retry sai** gây ra authentication latency lớn, request storms, nghẽn connection pools, false denial, token leakage sang issuer khác và thậm chí **fail-open** nếu code mặc định chấp nhận token sau khi hết số lần thử.

**Trọng tâm bài:** thiết kế và **kiểm thử** retry của **RS → AS introspection**; phân biệt retry với refresh grant, API replay ở OAuth Client, JWT validation, caching và circuit breaker; viết thử nghiệm có **fake clock/fake transport**, **WireMock/fake AS**, concurrency/load và chaos. Mỗi kịch bản phải kiểm được không chỉ HTTP code mà còn **số AS calls, thời gian tổng, endpoint/credential được gọi, giá trị cache, principal và side effects**.

> **Nguyên tắc an toàn:** Không có kết quả `active:true` đáng tin và còn hiệu lực thì **không cấp quyền**. `active:false` là một **kết quả nghiệp vụ hợp lệ của introspection**, không phải lỗi mạng để retry. Chỉ lỗi transient được policy cho phép mới đáng thử lại, luôn trong **max attempts + total deadline + bounded backoff**. Không được tự gửi raw opaque token sang một AS khác trust domain.

## 1. Retry nào đang được kiểm thử?

Trong OAuth 2.0 có nhiều vòng thử lại, nhưng **mục tiêu chính của bài là introspection retry**:

| Vị trí | Retry chuyện gì? | Chủ thể quyết định | Nguy cơ đặc thù |
|---|---|---|---|
| **RS → AS introspection** | Thử lại `POST /introspect` khi kết nối lỗi hoặc AS tạm unavailable. | RS/HTTP adapter. | Tăng latency, AS overload, fail-open nếu không có kết quả, leak token khi sai endpoint. |
| **Client → RS API** | Thử lại HTTP call sử dụng cùng hoặc access token mới. | OAuth Client/BFF. | Replay thao tác ghi/hoàn tiền, double charge. |
| **Client → AS refresh grant** | Thử xin access token mới khi token cũ không active. | OAuth Client/BFF. | Refresh token rotation/reuse detection, `invalid_grant`, refresh storm. |
| **Gateway → RS** | Retry upstream API khi gặp 5xx/timeout. | Gateway. | Retry amplification qua nhiều tầng, duplicate side effects. |
| **RS → cache** | Retry lookup/update introspection cache. | RS cache adapter. | Cache outage kéo AS chịu thêm tải, stale-positive reuse. |

**Không đánh đồng:** Retry AS introspection **không có nghĩa** refresh access token, và RS **không được dùng refresh token của Client**. Khi introspection có kết quả `active:false`, một RS đã có quyết định token không active trong ngữ cảnh nó hỏi; việc gọi lại nhiều lần không làm credential trở nên hợp lệ.

### Phạm vi kiến thức liên quan

- **Bearer token RFC 6750:** Client gửi `Authorization: Bearer ...`; RS xác minh token và chỉ cấp quyền khi hợp lệ.
- **Introspection RFC 7662:** AS trả `active` Boolean; metadata có thể gồm `scope`, `aud`, `iss`, `exp`, `client_id`.
- **Expiration/revocation:** token có thể trở nên inactive giữa hai lần kiểm; cache và retry phải tính freshness.
- **JWT vs opaque:** JWT thường xác thực local bằng chữ ký/claims; retry AS không phải một phần bắt buộc của mọi JWT request. Opaque token hay cần remote introspection.
- **Spring Security:** `OpaqueTokenIntrospector` nằm trong authentication pipeline, nhưng **không nên mặc định framework tự có retry policy đúng yêu cầu ứng dụng**.

## 2. Lưu đồ kiểm thử retry ở Resource Server

```mermaid
flowchart TD
    C["Client sends opaque Bearer token"] --> R["Resource Server"]
    R --> CA{"Fresh permitted introspection cache?"}
    CA -->|"valid HIT"| V["Check exp / aud / scope / tenant / proof"]
    CA -->|"MISS"| D["Start total deadline and attempt=1"]
    D --> AS["POST /introspect to trusted AS"]
    AS --> Q{"Result classification"}
    Q -->|"HTTP 200 active=true"| V
    Q -->|"HTTP 200 active=false"| I["Deny invalid token; no retry"]
    Q -->|"401/403 RS auth, bad request, malformed JSON"| P["Fail closed; no retry"]
    Q -->|"Transient timeout / 502 / 503 / 504 / 429 policy"| B{"Attempt budget + remaining deadline?"}
    B -->|"yes"| W["Bounded backoff / Retry-After / jitter"]
    W --> AS
    B -->|"no"| F["Fail closed; dependency failure"]
    V --> A{"Authorization + sender proof passes?"}
    A -->|"yes"| OK["Allow protected operation"]
    A -->|"no"| NO["Deny according to policy"]
```

### Test không được dừng ở HTTP response

Ví dụ một API trả `401` vẫn có thể **đã gửi token sai AS**, hoặc đã thử 8 lần thay vì 2 khiến AS gần sập. Một test đúng cần assert:

1. **AS call count:** chính xác số attempts ở từng trường hợp.
2. **AS destination:** đúng host, issuer, tenant và introspection endpoint đã allowlist.
3. **Authentication result:** không có `SecurityContext` success khi thiếu `active:true`.
4. **Duration/deadline:** không vượt budget đã cam kết đáng kể do timeout/queue/backoff.
5. **Headers/credentials:** không log raw token hoặc RS client secret; không thay introspection credential giữa attempts.
6. **Cache state:** timeout/HTTP 5xx không sinh negative marker; stale positive không được cấp quyền trái TTL.
7. **Protected side effects:** database/event/thanh toán không thực thi nếu authentication thất bại.

## 3. Vì sao `active:false` không phải transient failure?

Introspection response hợp lệ có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**HTTP 200** cho biết introspection request đã được AS xử lý thành công; **`active:false`** cho biết AS không công nhận token đang active trong ngữ cảnh bên hỏi. RFC 7662 **không bắt buộc công bố** token đã expired, revoked, unknown, chưa đến `nbf` hay caller không có quyền xem.

### Một test tối thiểu

```text
Given:
    AS stub returns HTTP 200 {"active":false}
    policy maxAttempts = 3

When:
    RS receives Bearer token A

Then:
    introspection endpoint invoked EXACTLY ONCE
    access denied (typically 401 invalid_token)
    no retry/backoff invoked
    no authenticated principal created
    no protected side effect
```

**Sai lầm thường gặp:** thư viện retry được cấu hình retry mọi `AuthenticationException`, bao gồm `BadOpaqueTokenException` từ `active:false`. Điều đó tạo 3 remote calls vô nghĩa, thậm chí attacker có thể lợi dụng token giả để khuếch đại tải AS.

### Không tự suy false thành expired

Một AS có thể trả inactive vì quyền introspection của RS không được xem token. **Không gửi lại credential đó sang AS tenant khác để tìm nơi trả active**. Test phải bắt **zero outbound calls tới issuer khác**, không chỉ assert cuối cùng RS trả 401.

## 4. Ma trận phân loại retry của kết quả introspection

| AS/transport outcome | Bằng chứng đã có | Retry? | Hành vi khi dừng |
|---|---|---|---|
| HTTP 200 + `active:true` đúng schema. | Có quyết định active tại AS. | **Không**. | Kiểm `aud`/`exp`/`scope`/tenant/object authorization, DPoP/mTLS nếu có. |
| HTTP 200 + `active:false` đúng schema. | AS quyết định inactive. | **Không**. | Từ chối credential; `401 invalid_token` thường phù hợp với Bearer API. |
| HTTP 200 + thiếu `active`. | Protocol error, chưa xác minh. | **Mặc định không**. | Fail closed, alert AS contract. |
| HTTP 200 + `"active":"false"` string. | Sai kiểu RFC 7662. | **Không**. | Fail closed; không parse truthiness. |
| HTTP 400 do introspection parameters sai. | RS code/config protocol sai. | **Không**. | Fail closed, sửa request. |
| HTTP 401/403 do RS introspection credential. | AS từ chối danh tính/quyền RS. | **Không**. | Fail closed, cảnh báo secret/permission/cert. |
| HTTP 404 do sai path endpoint. | Lỗi configuration/route. | **Không**. | Fail closed, không thử đường dẫn ngẫu nhiên. |
| HTTP 429 `Too Many Requests`. | AS báo throttling. | **Có điều kiện** khi AS contract, `Retry-After` và deadline cho phép. | Fail closed hoặc áp dụng backpressure; không retry vô hạn. |
| HTTP 500. | Có thể lỗi tạm hoặc lỗi code cố định. | **Có điều kiện**, chỉ khi AS policy cho phép và trong budget. | Fail closed khi hết retries. |
| HTTP 502/503/504. | Proxy/AS tạm không sẵn sàng hoặc timeout. | **Có điều kiện**, bounded, backoff/jitter. | Fail closed khi không có kết quả tin cậy. |
| DNS failure. | Không thiết lập được endpoint. | **Có điều kiện** nếu môi trường cho là transient; tránh DNS storm. | Fail closed. |
| TCP connect timeout/reset. | Kết nối hỏng/không hoàn tất. | **Có điều kiện**. | Fail closed, không tự chọn AS khác. |
| TLS certificate validation failure. | Không xác thực được server identity. | **Không** tự retry sang endpoint khác. | Fail closed + security alert. |
| TLS handshake timeout. | Không kết thúc handshake trong budget. | Có điều kiện nếu trusted endpoint, bounded. | Fail closed. |
| Read timeout/connection reset sau gửi POST. | Không biết AS đã xử lý tới đâu. | **Chỉ khi POST introspection contract an toàn để lặp**, trong budget. | Fail closed. |
| Pool acquisition timeout. | RS/HTTP client overload. | Thường **không retry ngay**; cần bulkhead/backpressure. | Fail closed, điều chỉnh capacity. |
| Local audience/issuer/scope policy denial sau `active:true`. | Token không được quyền ở RS/action. | **Không**. | Từ chối authorization, không thử introspection lại. |
| Cache unavailable. | Không có cache entry. | Có thể bỏ cache rồi introspect AS trong budget; không giả trạng thái token. | Fail closed nếu AS không thể xác minh. |

**Không có luật universal “mọi 5xx đều retry ba lần”.** Cần AS–RS contract và vận hành đo lường latency, rate limit, availability, failover consistency. Matrix trên là cơ sở **test policy**, không phải một hành vi mặc định của Spring Security.

## 5. Retry `POST /introspect` có an toàn như `GET`?

RFC 7662 định nghĩa một yêu cầu **HTTP POST** đến endpoint introspection. Về ý nghĩa, introspection thường là một truy vấn trạng thái token; tuy nhiên **POST không được HTTP chuẩn mặc định coi là idempotent**. Một AS triển khai có thể ghi audit, rate counters, anti-abuse state hoặc phục vụ trên hệ thống có replica lag.

### Điều kiện cần kiểm trước khi cho retry

1. **Hợp đồng AS** xác nhận xử lý cùng `token + RS caller` nhiều lần không tạo hiệu ứng nghiệp vụ không mong muốn.
2. **Không gửi lại POST sang issuer/trust domain khác** sau timeout.
3. **Giữ cùng token và RS credentials** cho attempts cùng request; tránh lấy tenant/AS URL từ input Client.
4. **Không bỏ qua authentication của RS tại AS**; credential hết hạn/401 không phải lỗi retryable.
5. **Có total deadline**, kể cả timeout từng attempt, queue, sleep/backoff, TLS, DNS và parse.
6. **Rate-limit/bulkhead** bảo vệ AS khỏi retry amplification.
7. Test cả trường hợp AS đã xử lý request nhưng **response bị mất**, để xác nhận retries không làm phát sinh state thay đổi nguy hiểm.

**Retry semantics là một hợp đồng giữa RS và AS**, không phải hệ quả chỉ từ việc `POST` về mặt ứng dụng “trông giống truy vấn”.

### Một ví dụ failure ambiguity

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    RS->>AS: POST /introspect token=A (attempt 1)
    AS->>AS: Process request; audit/rate counter update
    Note over AS,RS: Response lost after processing
    RS--xAS: Read timeout
    RS->>RS: Check total deadline and retry policy
    RS->>AS: POST /introspect token=A (attempt 2)
    AS-->>RS: active=true
    RS->>RS: Apply audience/scope/expiry
```

Với AS read-only đúng nghĩa, kết quả bảo mật có thể vẫn phù hợp; **audit counters/rate budgets** có thể tăng hai lần. Test phải xác nhận đây là điều AS contract chấp nhận và không dẫn đến ratelimit bùng nổ.

## 6. Phân biệt “số lần retry” và “số attempts”

Một sai lệch phổ biến làm test off-by-one:

```text
maxAttempts = 3

attempt 1: initial call
attempt 2: retry #1
attempt 3: retry #2

Total = 3 AS calls, NOT 4.
```

Nếu thư viện nhận `maxRetries=3`, tổng số attempts có thể là **4**, tùy API. Đặt tên và test một cách cụ thể:

| Cấu hình | Ý nghĩa dự kiến |
|---|---|
| `maxAttempts=1` | Không retry, tối đa một AS call. |
| `maxAttempts=2` | Một initial + tối đa một retry. |
| `maxAttempts=3` | Một initial + tối đa hai retries. |
| `maxRetries=2` | Cần đọc contract thư viện để xác nhận tổng calls = 3. |

**Không chỉ assert “retry xảy ra”**. Test nên assert **chính xác 2 hoặc 3 calls** và **zero calls sau khi terminal outcome đã nhận**.

## 7. Deadline tổng khác timeout mỗi lần gọi

Một policy có thể đặt:

```text
Total introspection budget:         800ms
Max attempts:                        3
Per-attempt HTTP timeout:          350ms
Backoff after 1st failure:         100ms
Backoff after 2nd failure:         200ms
```

**Không thể cam kết tổng 800ms** nếu code chỉ gọi `3 × 350ms + 100ms + 200ms = 1.350ms` không tính DNS/pool/TLS. Phải cap mỗi lần theo **remaining deadline**:

```text
remaining = overall_deadline - monotonic_now

if remaining <= 0:
    stop

attempt_timeout = min(configured_per_attempt_timeout, remaining)

after retryable failure:
    delay = min(calculated_backoff_with_jitter, retry_after_policy)
    if delay + minimum_usable_attempt_budget > remaining:
        stop instead of sleeping beyond deadline
```

### Ví dụ timeline đúng

```text
T+0ms:   attempt 1 starts, timeout <= 350ms
T+320ms: attempt 1 returns HTTP 503
T+320ms: backoff 100ms, remaining 480ms
T+420ms: attempt 2 starts, timeout <= 350ms
T+750ms: attempt 2 read timeout
T+750ms: remaining 50ms, next backoff >= 200ms
T+750ms: STOP, fail closed; do not enter attempt 3
```

**Một test deadline phải đo được tổng thời gian**, không chỉ timeout của socket. Tính cả chờ connection pool, Retry-After và sleeps. Với I/O thật, OS scheduling và network có sai số; test deterministic dùng fake clock, integration test dùng khoảng dung sai và watchdog.

### Budget từ Gateway/Client

Nếu Gateway timeout ở 700ms mà RS introspection có tổng deadline 1.500ms, RS có thể tiếp tục công việc vô ích khi Client đã rời đi. Thiết kế chain budget:

```text
Gateway deadline (request):    1500ms
RS available auth budget:       600ms
AS introspection total budget:  450ms
RS business work reserve:       700ms
Response margin:                150ms
```

Các số là **fixture**; cần đo p95/p99, cross-region RTT, AS SLO và business latency. Mọi tầng phải có cancellation/deadline propagation phù hợp; không tự coi `ReadTimeout` là một overall deadline.

## 8. Exponential backoff có jitter

Retry ngay lập tức hàng trăm RS instances có thể tạo **thundering herd** lên AS:

```text
1000 RS requests hit AS 503 at same instant
    each instantly retries twice
    -> up to 3000 AS requests for 1000 incoming calls
```

Một policy backoff ví dụ:

```text
baseDelay = 50ms
maxDelay  = 500ms

cap(attemptIndex) = min(maxDelay, baseDelay * 2^(attemptIndex-1))
actualDelay = Uniform(0, cap(attemptIndex))  // full jitter
```

**Không hardcode cùng delay** cho mọi node nếu AS overload trên diện rộng. Random jitter giảm đồng bộ retry bursts.

### Ví dụ hai delays, không phải lịch cố định

| Lần failure | Exponential cap | Jitter range |
|---|---:|---:|
| Sau attempt 1 | 50ms | 0–50ms |
| Sau attempt 2 | 100ms | 0–100ms |
| Sau attempt 3 | 200ms | 0–200ms |
| Sau attempt 4 | 400ms | 0–400ms |
| Sau attempt 5+ | 500ms | 0–500ms |

**Công thức chỉ là mẫu**, không phải trị số chuẩn của RFC 7662. Test nên inject **random source deterministic** để kiểm giá trị nằm trong range, không phụ thuộc seed/timing thực.

### Điều kiện quan trọng hơn jitter

Retry phải có:

- `maxAttempts` hữu hạn.
- `overallDeadline` hữu hạn.
- `perAttemptTimeout` hữu hạn và được cap theo remaining.
- `Retry-After` xử lý đúng nếu AS trả 429/503 theo contract.
- Total concurrency/queue bounded.
- Circuit breaker có điều kiện, không biến breaker open thành “accept token”.

Jitter **không** thay thế rate limiting hoặc circuit breaker.

## 9. `Retry-After` và HTTP 429/503

AS hoặc reverse proxy có thể trả:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/json

{"error":"rate_limited"}
```

`Retry-After` có thể là **delta-seconds** hoặc **HTTP-date** theo HTTP Semantics. Test phải xử lý:

1. Header hợp lệ dạng seconds hoặc date.
2. Không âm; parse invalid thì fallback theo policy, không sleep vô hạn.
3. Header rất lớn vượt total deadline ⇒ **không retry trong request hiện tại**.
4. Ưu tiên rate-limit policy của AS, không cố retry sớm hơn `Retry-After` nếu contract yêu cầu chờ.
5. Clock skew ảnh hưởng HTTP-date parsing, cần giới hạn/đo.
6. Khi 429 lặp lại, circuit/bulkhead có thể giảm mới inflight calls.

### Một test quyết định

```text
Given:
    total deadline = 800ms
    AS 429 Retry-After: 2 seconds

Then:
    no second attempt before deadline
    no 2-second blocking sleep in request thread
    protected API fails closed with dependency/rate-limit semantics
    total duration stays within budget + allowed scheduling tolerance
```

**Không trả AS `429` raw một cách tùy tiện cho Client** nếu nó chứa AS internal rate-limit details/credential context. Resource Server cần error mapping đã định nghĩa và bảo vệ thông tin nội bộ.

## 10. Circuit breaker, bulkhead và retry: thứ tự ảnh hưởng test

Retry có thể cùng tồn tại với circuit breaker và bulkhead, nhưng nếu ghép sai sẽ nhân tải:

```text
Incoming request
  -> rate limit
  -> bounded introspection concurrency (bulkhead)
  -> circuit breaker policy
  -> retry with attempts/deadline/backoff
  -> trusted AS HTTP client
```

Tùy cách bọc, circuit breaker có thể ghi **một logical invocation** hoặc **mỗi HTTP attempt** là một event; **test phải xác nhận metric semantics** và đường đi thực tế của thư viện.

### Bốn failure modes cần mô phỏng

| Failure | Test phải xác nhận |
|---|---|
| AS down, circuit OPEN. | Không tạo HTTP attempts mới khi breaker đã OPEN; **không cấp quyền** khi không có verified cache hợp lệ. |
| Bulkhead full. | Request mới bị từ chối nhanh hoặc queue bounded; **không retry vòng lặp** khi không có slot. |
| AS 503 transient, còn budget. | Tối đa `maxAttempts` và backoff đúng; circuit metrics không đếm lệch. |
| AS 200 `active:false`. | Không tính là **dependency failure** để mở circuit một cách sai lệch; không retry. |

### Circuit open không phải một token decision

```text
Wrong:
    circuit open -> "assume previously active"
    -> allow request

Correct:
    circuit open -> no new trusted introspection result
    -> use only permitted unexpired positive cache if policy allows
    -> otherwise fail closed
```

Một cache positive cũ nhưng hết TTL không thành hợp lệ chỉ vì circuit open. Không dùng `stale-if-error` cho authentication nếu không có một **security-approved freshness contract** giới hạn rõ ràng.

## 11. Single-flight: coalesce nhiều request dùng cùng token

Giả sử 200 requests cùng gửi một opaque token chưa có cache:

```text
Without coalescing:
    200 requests × 3 attempts = up to 600 AS calls

With per-key single-flight and correct sharing:
    1 in-flight logical introspection
    up to 3 HTTP attempts
    200 waiters receive categorized result
```

**Một retry policy tốt vẫn có thể gây DoS nếu không coalesce cache misses**. Với single-flight, key cần ràng buộc:

```text
HMAC(cache_key_secret, trusted_AS_id || RS_caller_id ||
     tenant/audience/policy_namespace || raw_token)
```

Không dùng raw token làm key logs/metrics; không share kết quả của RS có **quyền introspection khác nhau**. Một token active có scope chung không có nghĩa object authorization của mọi request giống nhau.

### Test đồng thời

- 100 requests, cùng token/context, đến trong lúc response AS bị giữ ở test latch.
- Có **một logical in-flight operation** và số AS calls ≤ `maxAttempts`.
- Waiters có deadline riêng; một waiter timeout không buộc leader chấp nhận token.
- Leader kết thúc `active:false`: tất cả deny, không retry lại cùng false.
- Leader timeout: không ghi negative cache, không tạo principal, release in-flight entry.
- Token khác/tenant khác: không bị coalescing sai identity.
- Khi thành công, từng request vẫn kiểm **DPoP proof, tenant/owner và quyền đối tượng** riêng.

**Không sử dụng một global lock cho mọi token**: nó biến toàn bộ requests thành hàng đợi và tạo noisy-neighbor giữa tenants.

## 12. Caching, revocation và retry phải kiểm chung

Các thử nghiệm retry thường bỏ qua cache, nhưng trong production cache có thể quyết định **có gọi AS hay không**.

### Những tình huống khác nhau

| Cache state | AS state | Kỳ vọng |
|---|---|---|
| Fresh positive cache, caching được phép. | AS chưa được gọi. | Kiểm exp/audience/scope/tenant và proof theo freshness; không retry AS nếu không cần. |
| Positive cache expired. | AS HTTP 503. | Retry có điều kiện; nếu hết budget thì fail closed, không dùng expired cache. |
| Fresh negative marker từ AS strict inactive. | Không gọi AS. | Deny token theo TTL ngắn và cache contract; không biến thành `active:true`. |
| Negative cache TTL expired. | AS trả `active:true`. | Introspect lại, chấp nhận nếu policy đạt; false marker không được giữ mãi. |
| Cache read timeout. | AS khỏe. | Có thể bypass cache và introspect AS trong deadline; không giả token active. |
| Cache write failure sau `active:false`. | AS kết luận inactive. | Deny token; cache chỉ là optimization. |
| AS response `Cache-Control: no-store`. | Bất kỳ active state. | Không lưu response/derived marker trái policy. |
| AS revoked token khi positive cache còn. | Cache chưa được invalidate. | Test revocation propagation và max stale window theo SLA; không kéo dài TTL do retry. |

### Sai lầm kép: cache timeout như `active:false`

```text
Attempt 1: AS timeout
Attempt 2: AS timeout
Retry handler catches Exception
  -> writes negative cache(token) for 10 min
  -> throws invalid_token

AS recovers after 200ms
Client still gets 401 for 10 min
```

**Sai:** chưa có quyết định AS rằng token inactive. Lỗi hạ tầng không được biến thành negative cache entry. Test cần assert **negative cache insert count = 0** và **reason = dependency_error**, không phải expired/revoked.

## 13. Đặt retry ở lớp đủ thông tin HTTP, không bắt chung mọi exception

Trong **Spring Security Servlet Resource Server**, luồng điển hình:

```text
BearerTokenAuthenticationFilter
    -> OpaqueTokenAuthenticationProvider
        -> OpaqueTokenIntrospector
            -> HTTP introspection adapter (AS client)
                -> HTTPS POST /introspect
```

Để retry đúng, cần phân biệt:

1. **Kết quả AS hợp lệ:** `active:true` hoặc `active:false`, không retry.
2. **Lỗi xác thực introspection caller:** AS HTTP 401/403, không retry.
3. **Lỗi giao thức:** body thiếu `active`/sai kiểu, không retry mặc định.
4. **Transient HTTP/transport:** chỉ retry khi AS/RS policy cho phép.
5. **Local policy denial:** audience, tenant, scope, `exp` hoặc DPoP/mTLS proof không khớp, không retry introspection.

### Anti-pattern

```java
// KHÔNG dùng: exception này có thể do token thực sự inactive
// hoặc một lớp kiểm audience/tenant tự ném.
try {
    return delegate.introspect(token);
}
catch (Exception any) {
    return delegate.introspect(token); // Retry every failure blindly.
}
```

Mẫu trên **retry ngay cả `active:false`** và có thể retry lỗi TLS, invalid credentials hoặc policy denial. Nó cũng không có timeout/backoff và có nguy cơ AS traffic amplification.

### Thiết kế được đề xuất

```text
Trusted HTTP transport:
  200 + JSON active:true  -> VerifiedActive(metadata)
  200 + JSON active:false -> VerifiedInactive
  transient error         -> RetryableDependencyFailure
  permanent/protocol      -> NonRetryableDependencyFailure

Retry policy:
  retries ONLY RetryableDependencyFailure
  bounded attempts + total deadline + allowed backoff

OpaqueTokenIntrospector:
  VerifiedActive -> principal -> authorization
  VerifiedInactive -> BadOpaqueTokenException
  dependency error -> fail closed, separate operational classification
```

**Tại sao retry không nên nằm ngoài toàn bộ `OpaqueTokenIntrospector` chain?** Một decorator sau AS có thể từ chối token `active:true` vì sai `aud`/tenant/role và ném security exception. Lớp retry bọc bên ngoài không phân biệt được đó là **local authorization denial**, nên dễ gửi token lên AS vô ích hoặc cache sai trạng thái.

## 14. Mẫu mô hình Java: phân loại outcome của một attempt

Để kiểm **thuật toán retry** độc lập HTTP framework, ví dụ dùng một transport interface với outcome tường minh. Mã Java sau đây đặt các types **lồng nhau trong một class**, để dùng như một source `IntrospectionRetryEngine.java`.

```java
import java.time.Duration;
import java.util.Objects;
import java.util.function.LongSupplier;
import java.util.function.LongUnaryOperator;

public final class IntrospectionRetryEngine {

    // Chỉ là minh họa retry outcome; production cần verified
    // OAuth2AuthenticatedPrincipal + metadata, không chỉ enum.
    public enum VerifiedStatus {
        ACTIVE, INACTIVE
    }

    @FunctionalInterface
    public interface AttemptClient {
        VerifiedStatus call(String rawToken, Duration attemptTimeout);
    }

    @FunctionalInterface
    public interface Sleeper {
        void pause(Duration duration);
    }

    public static final class RetryableFailure extends RuntimeException {
        private final Duration retryAfter;

        public RetryableFailure(String category, Duration retryAfter) {
            super(category);
            this.retryAfter = retryAfter;
        }

        // Null means AS did not set Retry-After.
        public Duration retryAfter() {
            return retryAfter;
        }
    }

    public static final class NonRetryableFailure extends RuntimeException {
        public NonRetryableFailure(String category) {
            super(category);
        }
    }

    public static final class AttemptsExhausted extends RuntimeException {
        public AttemptsExhausted(String reason, Throwable cause) {
            super(reason, cause);
        }
    }

    private final AttemptClient client;
    private final Sleeper sleeper;
    private final LongSupplier monotonicNanoTime;
    private final LongUnaryOperator jitterNanos;
    private final int maxAttempts;
    private final long totalBudgetNanos;
    private final long perAttemptNanos;
    private final long minAttemptNanos;
    private final long baseDelayNanos;
    private final long maxDelayNanos;

    public IntrospectionRetryEngine(
            AttemptClient client,
            Sleeper sleeper,
            LongSupplier monotonicNanoTime,
            LongUnaryOperator jitterNanos,
            int maxAttempts,
            Duration totalBudget,
            Duration perAttemptTimeout,
            Duration minUsableAttempt,
            Duration baseDelay,
            Duration maxDelay) {

        this.client = Objects.requireNonNull(client);
        this.sleeper = Objects.requireNonNull(sleeper);
        this.monotonicNanoTime =
                Objects.requireNonNull(monotonicNanoTime);
        this.jitterNanos = Objects.requireNonNull(jitterNanos);
        this.maxAttempts = maxAttempts;
        this.totalBudgetNanos = positive(totalBudget, "totalBudget");
        this.perAttemptNanos =
                positive(perAttemptTimeout, "perAttemptTimeout");
        this.minAttemptNanos =
                positive(minUsableAttempt, "minUsableAttempt");
        this.baseDelayNanos = positive(baseDelay, "baseDelay");
        this.maxDelayNanos = positive(maxDelay, "maxDelay");

        if (maxAttempts < 1
                || maxDelayNanos < baseDelayNanos
                || minAttemptNanos > perAttemptNanos) {
            throw new IllegalArgumentException("Invalid retry policy");
        }
    }

    public VerifiedStatus inspect(String rawToken) {
        if (rawToken == null || rawToken.isBlank()) {
            throw new NonRetryableFailure("missing_token");
        }
        long started = monotonicNanoTime.getAsLong();
        RetryableFailure lastFailure = null;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = totalBudgetNanos
                    - elapsed(started, monotonicNanoTime.getAsLong());

            if (remaining < minAttemptNanos) {
                throw new AttemptsExhausted(
                    "overall_deadline_exhausted", lastFailure);
            }

            Duration timeout = Duration.ofNanos(
                    Math.min(perAttemptNanos, remaining));

            try {
                // Client MUST enforce this timeout and return typed outcome.
                return Objects.requireNonNull(
                        client.call(rawToken, timeout));
            }
            catch (NonRetryableFailure terminal) {
                throw terminal; // Never retry AS 401 or protocol errors.
            }
            catch (RetryableFailure transientError) {
                lastFailure = transientError;
                if (attempt == maxAttempts) {
                    throw new AttemptsExhausted(
                        "max_attempts_exhausted", transientError);
                }

                long cap = exponentialCap(attempt);
                long jittered = jitterNanos.applyAsLong(cap);
                if (jittered < 0 || jittered > cap) {
                    throw new IllegalStateException("Invalid jitter source");
                }

                long retryAfter = 0L;
                if (transientError.retryAfter() != null) {
                    Duration header = transientError.retryAfter();
                    if (header.isNegative()) {
                        throw new NonRetryableFailure(
                            "invalid_retry_after_contract");
                    }
                    retryAfter = header.toNanos();
                }

                // Retry-After represents a MINIMUM wait, not a maximum.
                long waitNanos = Math.max(jittered, retryAfter);
                remaining = totalBudgetNanos
                    - elapsed(started, monotonicNanoTime.getAsLong());

                if (remaining < minAttemptNanos
                        || waitNanos > remaining - minAttemptNanos) {
                    throw new AttemptsExhausted(
                        "insufficient_deadline_for_retry", transientError);
                }
                sleeper.pause(Duration.ofNanos(waitNanos));
            }
        }
        throw new AttemptsExhausted(
                "unreachable_exhaustion", lastFailure);
    }

    private long exponentialCap(int failedAttempt) {
        long cap = baseDelayNanos;
        for (int i = 1; i < failedAttempt; i++) {
            if (cap >= maxDelayNanos / 2) {
                return maxDelayNanos;
            }
            cap *= 2;
        }
        return Math.min(cap, maxDelayNanos);
    }

    private static long elapsed(long start, long now) {
        // nanoTime is monotonic for elapsed intervals; budgets are short.
        return Math.max(0L, now - start);
    }

    private static long positive(Duration duration, String name) {
        if (duration == null || duration.isZero()
                || duration.isNegative()) {
            throw new IllegalArgumentException(name + " must be positive");
        }
        return duration.toNanos();
    }
}
```

### Những giả định phải hiểu trước khi dùng

- `VerifiedStatus.ACTIVE` trong **demo thuật toán** **không được dùng trực tiếp để cấp quyền**. Production cần trả **principal/metadata đã được AS kiểm**, gồm scope, issuer, audience, expiration, và còn phải authorization theo request.
- `AttemptClient` chỉ được trả `ACTIVE`/`INACTIVE` khi đã nhận **HTTP 200 với strict Boolean `active`** từ AS đáng tin. Nó phải phân loại **HTTP status/transport/protocol** đúng, không catch mọi exception thành `INACTIVE`.
- `Sleeper` là injection để test không thật sự sleep; với Servlet thread, blocking backoff có thể chiếm thread. Đối với high throughput, đánh giá asynchronous/nonblocking client, queue/bulkhead và cancellation.
- `Duration.toNanos()` có thể overflow với giá trị cấu hình cực lớn; cấu hình production nên **validate upper bounds thực tế** (ví dụ tổng budget tính bằng giây, không phải nhiều ngày) trước khi khởi tạo.
- `System.nanoTime()` chỉ đo elapsed time, không dùng để suy `exp` epoch seconds. Timeouts phải được HTTP adapter **thực sự áp dụng**, không chỉ truyền con số.
- `retryAfter` sau khi parse header HTTP-date/seconds phải được cap theo deadline và policy; đây chưa phải bộ parser `Retry-After`.
- Ví dụ không có circuit breaker, bulkhead, single-flight, tracing hoặc retry budget toàn cluster: phải tích hợp và test riêng.

## 15. Cấu hình engine cho test bằng fake monotonic clock

Thử nghiệm deterministic không cần `Thread.sleep` thật. Cho fake clock tăng khi transport “tiêu thời gian” và khi sleeper “chờ”:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nanos = new AtomicLong();

IntrospectionRetryEngine.Sleeper fakeSleeper =
        duration -> nanos.addAndGet(duration.toNanos());

IntrospectionRetryEngine.AttemptClient fakeClient =
        (token, timeout) -> {
            nanos.addAndGet(Duration.ofMillis(30).toNanos());
            return IntrospectionRetryEngine.VerifiedStatus.INACTIVE;
        };

IntrospectionRetryEngine engine = new IntrospectionRetryEngine(
    fakeClient,
    fakeSleeper,
    nanos::get,
    cap -> cap,                      // deterministic max-cap jitter
    3,                               // maxAttempts
    Duration.ofMillis(800),          // totalBudget
    Duration.ofMillis(300),          // perAttemptTimeout
    Duration.ofMillis(30),           // minimum useful attempt
    Duration.ofMillis(100),          // baseDelay
    Duration.ofMillis(400));         // maxDelay
```

**`cap -> cap` chỉ dùng cho test**, giúp kiểm chính xác delay: sau failure đầu chờ 100ms, sau failure thứ hai chờ 200ms. Production cần random source đủ tốt và jitter theo policy để tránh đồng bộ tải.

### Vì sao fake clock chưa đủ?

Khi test với **HTTP client thật**, timeout và cancellation vẫn phụ thuộc network/socket/OS scheduler. Vì vậy cần **hai nhóm test**:

1. **Pure unit tests** với fake clock/transport để kiểm attempt counts và backoff/deadline, không flaky.
2. **HTTP integration tests** với WireMock/MockWebServer, kiểm request đã ra mạng, headers, status/JSON, timeout và Spring Security authentication/authorization.

Không dùng một unit test mock để tuyên bố đã xác minh TLS, AS client credentials hoặc real network retry.

## 16. JUnit: `active:false` phải dừng ngay

Đây là test quan trọng nhất để tránh retry token invalid thành AS flood:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class IntrospectionRetryEngineTest {

    private IntrospectionRetryEngine build(
            IntrospectionRetryEngine.AttemptClient client,
            AtomicLong time,
            int maxAttempts,
            Duration totalBudget) {

        return new IntrospectionRetryEngine(
            client,
            d -> time.addAndGet(d.toNanos()),
            time::get,
            cap -> cap,
            maxAttempts,
            totalBudget,
            Duration.ofMillis(300),
            Duration.ofMillis(20),
            Duration.ofMillis(100),
            Duration.ofMillis(400));
    }

    @Test
    void inactiveResponseIsTerminalAndNeverRetried() {
        AtomicInteger calls = new AtomicInteger();
        AtomicLong time = new AtomicLong();

        var engine = build((token, timeout) -> {
            calls.incrementAndGet();
            time.addAndGet(Duration.ofMillis(30).toNanos());
            return IntrospectionRetryEngine.VerifiedStatus.INACTIVE;
        }, time, 3, Duration.ofMillis(800));

        assertEquals(IntrospectionRetryEngine.VerifiedStatus.INACTIVE,
                engine.inspect("OPAQUE_TEST_TOKEN"));
        assertEquals(1, calls.get());
        assertEquals(Duration.ofMillis(30).toNanos(), time.get());
    }
}
```

**Test này chỉ kiểm retry engine**. Một test riêng của `OpaqueTokenIntrospector`/Spring Security filter phải chứng minh `INACTIVE` trở thành **invalid credential (401)** chứ không tạo principal. Số `calls=1` là assert bắt buộc.

## 17. JUnit: một lỗi 503 rồi AS hồi phục

Thêm method sau vào cùng test class `IntrospectionRetryEngineTest`:

```java
@Test
void transientFailureThenActiveUsesExactlyTwoAttempts() {
    AtomicInteger calls = new AtomicInteger();
    AtomicLong time = new AtomicLong();

    var engine = build((token, timeout) -> {
        time.addAndGet(Duration.ofMillis(40).toNanos());
        if (calls.incrementAndGet() == 1) {
            throw new IntrospectionRetryEngine.RetryableFailure(
                    "as_http_503", null);
        }
        return IntrospectionRetryEngine.VerifiedStatus.ACTIVE;
    }, time, 3, Duration.ofMillis(800));

    assertEquals(IntrospectionRetryEngine.VerifiedStatus.ACTIVE,
            engine.inspect("OPAQUE_TEST_TOKEN"));
    assertEquals(2, calls.get());

    // 40ms attempt1 + 100ms retry backoff + 40ms attempt2
    assertEquals(Duration.ofMillis(180).toNanos(), time.get());
}
```

**Kỳ vọng:** có đúng hai AS attempts, không phát sinh attempt 3 sau khi AS trả `active:true`. Kết quả ACTIVE này chỉ là **fixture retry engine**, chưa thay kiểm audience/scope/expiration/tenant hoặc sender binding.

### Trường hợp 503 rồi inactive

Đổi attempt thứ hai thành `INACTIVE`:

```java
return IntrospectionRetryEngine.VerifiedStatus.INACTIVE;
```

Kỳ vọng engine trả `INACTIVE` và dừng, **không có retry thứ ba**; Spring adapter phải từ chối token. Đây là test để bắt bug “503 rồi active:false ⇒ tiếp tục retry để tìm active:true”.

## 18. JUnit: ba attempts đều transient failure

```java
@Test
void retryStopsAtExactMaxAttemptCount() {
    AtomicInteger calls = new AtomicInteger();
    AtomicLong time = new AtomicLong();

    var engine = build((token, timeout) -> {
        calls.incrementAndGet();
        time.addAndGet(Duration.ofMillis(20).toNanos());
        throw new IntrospectionRetryEngine.RetryableFailure(
                "as_http_503", null);
    }, time, 3, Duration.ofMillis(800));

    assertThrows(IntrospectionRetryEngine.AttemptsExhausted.class,
            () -> engine.inspect("OPAQUE_TEST_TOKEN"));

    assertEquals(3, calls.get());

    // 3 x 20ms attempts, 100ms + 200ms backoffs
    assertEquals(Duration.ofMillis(360).toNanos(), time.get());
}
```

Không được tạo 4 calls do nhầm `maxAttempts` với `maxRetries`. `AttemptsExhausted` ở đây phải được tầng ứng dụng **map thành dependency failure/fail closed**, không cấp principal và không gắn nhãn token “expired”.

### Một test không retry AS HTTP 401

```java
@Test
void rsClientAuthenticationFailureIsNotRetried() {
    AtomicInteger calls = new AtomicInteger();
    AtomicLong time = new AtomicLong();

    var engine = build((token, timeout) -> {
        calls.incrementAndGet();
        throw new IntrospectionRetryEngine.NonRetryableFailure(
                "as_rejected_rs_client");
    }, time, 3, Duration.ofMillis(800));

    assertThrows(IntrospectionRetryEngine.NonRetryableFailure.class,
            () -> engine.inspect("OPAQUE_TEST_TOKEN"));
    assertEquals(1, calls.get());
}
```

**Tại sao không retry AS HTTP 401?** Credential RS→AS sai hoặc hết hạn cần cấu hình/rotation, không thể giải quyết bằng việc gửi cùng secret thêm ba lần. Không được phản ánh lỗi này ra Client thành một thông điệp “access token expired”.

## 19. JUnit: total deadline thắng max attempts

Nếu attempt 1 mất 320ms, backoff đầu 100ms, attempt 2 mất 330ms, tổng đã 750ms. Với deadline 800ms, backoff tiếp theo 200ms **không còn chỗ**.

```java
@Test
void totalDeadlinePreventsThirdAttempt() {
    AtomicInteger calls = new AtomicInteger();
    AtomicLong time = new AtomicLong();

    var engine = build((token, timeout) -> {
        int nth = calls.incrementAndGet();
        time.addAndGet(Duration.ofMillis(
                nth == 1 ? 320 : 330).toNanos());
        throw new IntrospectionRetryEngine.RetryableFailure(
                "transient_timeout", null);
    }, time, 3, Duration.ofMillis(800));

    assertThrows(IntrospectionRetryEngine.AttemptsExhausted.class,
            () -> engine.inspect("OPAQUE_TEST_TOKEN"));
    assertEquals(2, calls.get());
    assertEquals(Duration.ofMillis(750).toNanos(), time.get());
}
```

**Lưu ý rất quan trọng:** Test fake transport ở đây đã giả lập một attempt thứ hai tiêu **330ms**, mặc dù engine truyền `attemptTimeout` tối đa 300ms. Một HTTP adapter production đúng phải **enforce per-attempt timeout**; fake này cố ý mô phỏng **transport không tuân deadline nội bộ** để kiểm engine **không đi tiếp attempt 3**. Nó **không chứng minh** total deadline cứng được giữ khi transport có thể chặn vượt timeout. Vì vậy cần thêm integration test timeout/cancellation để bắt lỗi adapter.

### Test transport tôn trọng `attemptTimeout`

```java
@Test
void attemptTimeoutIsCappedByRemainingBudget() {
    AtomicLong time = new AtomicLong();
    AtomicInteger calls = new AtomicInteger();

    var engine = build((token, timeout) -> {
        int nth = calls.incrementAndGet();
        assertTrue(timeout.toNanos() > 0);
        assertTrue(timeout.compareTo(Duration.ofMillis(300)) <= 0);

        if (nth == 1) {
            time.addAndGet(Duration.ofMillis(280).toNanos());
            throw new IntrospectionRetryEngine.RetryableFailure(
                    "as_http_503", null);
        }
        return IntrospectionRetryEngine.VerifiedStatus.INACTIVE;
    }, time, 3, Duration.ofMillis(500));

    assertEquals(IntrospectionRetryEngine.VerifiedStatus.INACTIVE,
            engine.inspect("OPAQUE_TEST_TOKEN"));
    assertEquals(2, calls.get());
}
```

Ở đây attempt 1 280ms + backoff 100ms, remaining 120ms trước attempt 2; test có thể mở rộng để **capture timeout đúng 120ms**, không chỉ ≤300ms.

## 20. JUnit: `Retry-After` dài hơn budget phải dừng

```java
@Test
void retryAfterBeyondDeadlineStopsWithoutSleeping() {
    AtomicInteger calls = new AtomicInteger();
    AtomicLong time = new AtomicLong();

    var engine = build((token, timeout) -> {
        calls.incrementAndGet();
        time.addAndGet(Duration.ofMillis(30).toNanos());
        throw new IntrospectionRetryEngine.RetryableFailure(
                "as_http_429", Duration.ofSeconds(2));
    }, time, 3, Duration.ofMillis(800));

    assertThrows(IntrospectionRetryEngine.AttemptsExhausted.class,
            () -> engine.inspect("OPAQUE_TEST_TOKEN"));
    assertEquals(1, calls.get());
    assertEquals(Duration.ofMillis(30).toNanos(), time.get());
}
```

**Không** sleep hai giây trong request có deadline 800ms. Trong production, `Retry-After` từ AS cần parse theo **delta-seconds hoặc HTTP-date**, validate, giới hạn upper bound và chỉ retry nếu vẫn có đủ thời gian để làm một attempt hữu ích.

### Test tính tối thiểu của `Retry-After`

```text
AS: 429 Retry-After: 0.25 seconds   // ví dụ này KHÔNG phải delta-seconds chuẩn!

Correct HTTP Retry-After:
    "1" (integer seconds) OR RFC HTTP-date

Application contract can use other headers for milliseconds.
Do not silently parse fractional delta-seconds as standard Retry-After.
```

**Đây là một test schema quan trọng**: một library parser không được tự coi `0.25` là HTTP `Retry-After` delta-seconds hợp lệ theo chuẩn rồi ngủ 250ms; nếu AS có extension tính millisecond, cần định nghĩa header riêng và parse riêng.

## 21. Kiểm retryable response từ AS bằng mock HTTP, không chỉ fake exception

`IntrospectionRetryEngine` unit tests kiểm flow control, nhưng một HTTP transport thật còn phải:

- Gửi **POST** với `Content-Type: application/x-www-form-urlencoded` và tham số `token`.
- Xác thực tới đúng AS bằng RS credential (`client_secret_basic`, mTLS hoặc `private_key_jwt` theo contract).
- Phân biệt **AS HTTP 200 body** với HTTP errors; strict JSON Boolean `active`.
- Kiểm `Cache-Control` khi cache metadata, không tự sinh marker từ HTTP errors.
- Phân loại **AS HTTP 401/403** là permanent/config, không retry cùng credential.
- Phân loại **AS HTTP 429/502/503/504** theo policy là transient candidate, có `Retry-After` khi phù hợp.
- Ràng buộc **per attempt timeout**, max response size, redirect policy, TLS hostname/certificate validation và total deadline.
- Không follow redirect sang arbitrary host, không gửi raw token/secret tới AS thứ hai.

### Ví dụ HTTP 503 rồi 200 active

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 0
Content-Type: application/json

{"error":"temporarily_unavailable"}
```

Retry sau khi policy cho phép:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

**`Retry-After: 0`** là delta-seconds hợp lệ; điều đó **không bắt buộc client retry ngay** nếu local backoff/jitter hay circuit policy muốn chờ lâu hơn. `Cache-Control: no-store` yêu cầu không cache response/derived principal trái policy.

### Không dùng mỗi AS 200 để xác thực request

```text
HTTP 200 + {"active":false} -> credential rejected
HTTP 200 + {"active":true}  -> validate aud, scope, exp, tenant, proof
HTTP 503                     -> dependency failure; maybe retry
```

**Không bao giờ có nhánh `HTTP 503 ⇒ active:true`**, kể cả khi system đang chịu áp lực availability.

## 22. WireMock: sequence responses để test HTTP attempt count

Với WireMock 3.x và JUnit 5, một AS stub có thể **trả 503 ở attempt đầu, 200 ở lần tiếp**. Đây là test cho **HTTP adapter đã được bọc retry**, không phải chỉ dùng `SpringOpaqueTokenIntrospector` mặc định rồi mặc định nó tự retry.

### Dependency tham khảo

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.wiremock:wiremock:3.9.2") // example version; align your BOM
}
```

Version chỉ minh họa cú pháp. Dự án thực tế cần chọn version đã được kiểm tương thích với JDK/Spring Boot BOM, không xem số phiên bản trên là bản mới nhất.

### Stub state machine

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.stubbing.Scenario.STARTED;

// WireMockServer as = new WireMockServer(options().dynamicPort());
// as.start();  // Test fixture setup only.

as.stubFor(post(urlEqualTo("/introspect"))
    .inScenario("503-then-active")
    .whenScenarioStateIs(STARTED)
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"error\":\"temporarily_unavailable\"}"))
    .willSetStateTo("recovered"));

as.stubFor(post(urlEqualTo("/introspect"))
    .inScenario("503-then-active")
    .whenScenarioStateIs("recovered")
    .willReturn(okJson("""
        {
          "active": true,
          "aud": ["api://orders"],
          "scope": "orders:read"
        }
        """)));
```

### Assert outbound HTTP calls

```java
// Arrange a REAL retry-enabled HTTP introspection adapter targeting as.baseUrl()
// and invoke the Resource Server protected route or that adapter.

as.verify(2, postRequestedFor(urlEqualTo("/introspect"))
    .withHeader("Content-Type",
        containing("application/x-www-form-urlencoded")));
```

**Điều quan trọng:** đoạn trên là **fixture + assertion fragment**. Nó **không tự tạo retry layer**, không thể chứng minh retry hoạt động nếu chỉ chạy `SpringOpaqueTokenIntrospector` mặc định. Cần inject adapter thật có retry vào Spring Security hoặc gọi adapter từ test, sau đó assert **2 calls, final principal/401 semantics, deadline, target URI và no secrets in logs**.

### Không đặt state toàn test suite thành shared mutable

Reset WireMock scenario state trước từng test. Nếu chạy parallel tests cùng một `WireMockServer`/scenario name, có thể gây flakiness; dùng test-scoped server hoặc scenario IDs tách biệt, verify đúng request ID/token test (không dùng token production).

## 23. Test HTTP 503 rồi inactive: không retry đến khi có active

AS response sequence:

```text
Attempt #1: HTTP 503
Attempt #2: HTTP 200 {"active":false}

Expected:
    exactly 2 HTTP calls
    no attempt #3
    OAuth Resource Server rejects credential
    no valid Authentication / principal in SecurityContext
    HTTP response typically 401 Bearer invalid_token
    no protected Controller/Service side effect
```

**Mục tiêu:** Một engine sai có thể coi `active:false` là “chưa tìm thấy token” và tiếp tục gọi AS cho đến khi nhận `active:true`. Test này phải bảo đảm **đã nhận một decision của AS thì dừng ngay**, bất kể `maxAttempts` còn bao nhiêu.

### Test HTTP 401 từ AS

```text
Attempt #1: AS HTTP 401 (RS introspection credential invalid)
Expected:
    exactly 1 introspection request
    no refresh of user token by RS
    no client principal
    operational classification: AS caller auth/config failure
    do not claim "user token expired"
```

### Test response thiếu `active`

```json
{"scope":"orders:read"}
```

Kỳ vọng: **protocol failure**, không mặc định `active:true` hoặc `active:false`, không retry nếu AS contract không cho retry lỗi JSON/schema. Lỗi này có thể là bug rollout, cần alert.

## 24. Test HTTP timeout, response lost và cancellation

### Một AS giả cố tình chậm

WireMock/MockWebServer có thể trì hoãn phản hồi sau khi nhận POST:

```java
as.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("{\"active\":true}")
        .withFixedDelay(1_500)));
```

Với `perAttemptTimeout=300ms` và `overallDeadline=800ms`, kỳ vọng **không chờ 1.500ms** để nhận response. Một số HTTP libraries có timeout tách biệt connect/read; một fixed delay từ AS giúp kiểm read timeout, nhưng chưa chứng minh **DNS/pool/TLS/body streaming** được tính vào overall deadline.

### Những failure injections cần có

| Injection | Điều test xác nhận |
|---|---|
| AS delay response headers 1.500ms. | Read/response timeout bounded, không accept token. |
| AS gửi headers rồi stream body từng byte rất chậm. | Total deadline/response-size guard, không chỉ first-byte timeout. |
| TCP connection refused. | Connect failure được phân loại transient candidate, không lộ secret. |
| TCP reset trước gửi request. | Retry có điều kiện, bounded, không đổi AS endpoint. |
| TCP reset sau AS đã xử lý POST. | Repeat an toàn theo AS contract, không làm side effects nghiệp vụ. |
| TLS untrusted certificate. | Không retry sang insecure host hoặc bỏ certificate verification. |
| DNS không phân giải. | Timeout/cancellation và bounded retry, không loop. |
| Pool acquire blocked. | Queue budget/bulkhead limit, không vượt total deadline. |
| Gateway đóng kết nối Client. | RS cancel hoặc release resources theo policy; không tạo unbounded background retries. |

### Điều cần đo trên test thật

```text
max wall time = total introspection budget + small test tolerance
AS request count <= maxAttempts
active principal returned ONLY after trusted active:true
negative-cache inserts on timeout = 0
protected business side effects on timeout = 0
```

**Số `max wall time` không được suy từ một fake clock** nếu socket hoặc thread thực có thể block vô hạn. Dùng integration test có watchdog/timeouts và monitor threads/connection pools. Không chạy traffic chaos vượt khả năng môi trường production; thực hiện trên test/staging có quota.

## 25. Spring Security: ánh xạ retry outcome về `OpaqueTokenIntrospector`

Trong Spring Security Resource Server, `OpaqueTokenIntrospector.introspect(rawToken)` phải trả một **`OAuth2AuthenticatedPrincipal` đã được AS xác minh** hoặc từ chối khi token không hợp lệ.

### Tách transport và authentication adapter

Một kiến trúc testable:

```text
Spring OpaqueTokenAuthenticationProvider
        |
        v
ApplicationOpaqueTokenIntrospector
        |
        v
TrustedRetryingIntrospectionTransport
        |  * typed HTTP response mapping
        |  * bounded retry / total deadline
        |  * AS credentials / TLS
        |  * no-store/freshness metadata
        v
Authorization Server
```

Phần quan trọng là **transport có thể trả phân loại đáng tin**, không buộc introspector đoán exception:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

// Các type dưới đây là user-defined, không phải Spring built-ins.
sealed interface VerifiedAsOutcome permits VerifiedActive, VerifiedInactive {}

record VerifiedActive(OAuth2AuthenticatedPrincipal principal)
        implements VerifiedAsOutcome {}
record VerifiedInactive() implements VerifiedAsOutcome {}

interface TrustedRetryingIntrospectionTransport {
    VerifiedAsOutcome verify(String rawToken);
}

public final class ApplicationOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {
    private final TrustedRetryingIntrospectionTransport transport;

    public ApplicationOpaqueTokenIntrospector(
            TrustedRetryingIntrospectionTransport transport) {
        this.transport = transport;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        VerifiedAsOutcome result = transport.verify(rawToken);

        if (result instanceof VerifiedActive accepted) {
            return accepted.principal();
        }
        if (result instanceof VerifiedInactive) {
            throw new BadOpaqueTokenException(
                "Token is inactive");
        }
        throw new IllegalStateException(
            "Unknown verified introspection outcome");
    }
}
```

**Đây là architectural example.** Java `public` top-level class `ApplicationOpaqueTokenIntrospector` cần tệp nguồn phù hợp; các non-public types có thể ở cùng package/file nếu dự án cho phép. `TrustedRetryingIntrospectionTransport` phải được ứng dụng triển khai bằng HTTP client có **status/schema classification rõ ràng và deadline thực**. `VerifiedActive` chỉ được tạo sau **AS HTTP 200 + strict `active:true` và metadata đủ để xây principal**, không được dựng từ `return true` của retry engine minh họa ở mục 14.

### Xử lý dependency error

`TrustedRetryingIntrospectionTransport.verify(...)` có thể ném exception ứng dụng chứa **category an toàn** như `as_timeout`/`as_http_503`/`protocol_error`, không chứa raw token. Lớp filter/security error handling cần **fail closed** và, nếu API contract muốn, mapping **503 dependency unavailable** riêng với `401 Bearer invalid_token`. Mapping cụ thể phải được test theo Spring Security version, không giả định mọi exception đều tự thành 503.

**Không catch dependency exception rồi trả một principal với `isAuthenticated=true`**. Cũng không tạo `BadOpaqueTokenException` cho mọi timeout rồi cache “token đã hết hạn”.

## 26. Cấu hình Spring Boot và HTTP client: không mặc định retry

Ứng dụng đơn giản có thể cấu hình:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${INTROSPECTION_URI}
          client-id: ${INTROSPECTION_RS_CLIENT_ID}
          client-secret: ${INTROSPECTION_RS_CLIENT_SECRET}

app:
  introspection:
    retry:
      enabled: false
      max-attempts: 2
      total-timeout: 800ms
      per-attempt-timeout: 300ms
      base-backoff: 50ms
      max-backoff: 200ms
```

**Phân biệt:** `spring.security.oauth2.resourceserver.opaquetoken.*` là nhóm Spring Boot properties cho opaque Resource Server. `app.introspection.retry.*` là **properties tự định nghĩa**, Spring Security **không tự bật retry** từ những fields đó. Khi chưa có AS contract và tests, `enabled: false` là default dễ kiểm soát.

### Chỗ cần cấu hình HTTP client

Nếu dùng `SpringOpaqueTokenIntrospector`, phiên bản có thể cho cung cấp `RestOperations`/`RestClient` qua builder để đặt:

- `connection/request/read timeout` phù hợp transport thực tế;
- TLS hostname/cert verification và trusted proxy;
- connection pooling, pool acquire timeout và max in-flight;
- max response size, non-follow redirects hoặc strict redirect allowlist;
- Retry policy **chỉ trên errors đã được phân loại**.

**Chỉ đặt timeout trong `RestTemplate` hoặc `RestClient` không đồng nghĩa đã thiết kế retry**. Ngược lại, gắn một interceptor retry tự động vào HTTP client dùng chung có thể làm **mọi POST khác** cũng retry không an toàn.

### Tuyệt đối không dùng redirect làm failover tùy tiện

Nếu AS trả `302 Location: https://new-host/...`, HTTP client có thể theo redirect tùy cấu hình. Với introspection chứa **raw bearer token và RS credentials**, phải có **AS redirect contract và host trust policy**; mặc định không tự follow sang host khác. Integration test nên ghi lại **Host/Authorization/token body** trên server giả thứ hai và assert **zero unexpected egress**.

## 27. Test lỗi tương tác giữa retry và Spring authentication

HTTP introspection xảy ra **trước Controller**, tại authentication filter. Do vậy `@ControllerAdvice` không nhất thiết bắt được các lỗi này. Bộ test cần xác nhận:

| Tình huống fake AS | Introspection layer | Spring Security/API |
|---|---|---|
| `active:true`, đúng aud/scope. | Một call, verified principal. | Route có thể thành công sau object authorization. |
| `active:false`. | Một call, typed inactive. | 401 `invalid_token` thường phù hợp Bearer. |
| HTTP 503 → `active:true`. | Hai calls trong deadline, principal được xây từ response sau. | Có thể thành công, không bỏ qua scope/aud. |
| HTTP 503 → `active:false`. | Hai calls, dừng ngay sau false. | 401 invalid_token, không có principal/side effect. |
| HTTP 503 lặp đến hết maxAttempts. | Dependency error. | Fail closed, status theo custom contract; không cho success. |
| AS HTTP 401 (RS Basic sai). | Một call, permanent error. | Fail closed, không hứa user token expired. |
| HTTP 200 + `"active":"true"`. | Protocol error, một call. | No principal, no protected operation. |
| Timeout + stale positive cache. | Không có kết quả còn hạn. | Fail closed, không “tiếp tục session” vì availability. |

### Kịch bản kiểm không có side effects

```text
Arrange:
    Payment API method with a database counter or command spy
    Fake AS returns HTTP 503 for all attempts

Act:
    POST /payments/{id}/refund with Bearer A

Assert:
    response not successful (fail closed)
    no refund ledger entry
    no outbox event
    no payment gateway call
    AS attempts <= configured maximum
    elapsed <= total budget + tolerance
```

**Một API chỉ trả 503 đúng nhưng đã chạy refund trước khi xác thực vẫn có lỗi bảo mật nghiêm trọng**. Đặt authentication và domain authorization trước các side effects.

## 28. Test Retry-After bằng fake clock và real HTTP

`Retry-After` theo RFC 9110 có hai dạng:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
```

Hoặc:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

**Một HTTP-date đã ở quá khứ** so với clock tại lúc test sẽ có delay bằng 0 hoặc xử lý theo policy; dùng **fake Clock** để test không phụ thuộc ngày hiện tại.

### Test table

| Header | Remaining deadline | Kết quả |
|---|---:|---|
| `Retry-After: 0` | 500ms | Có thể retry theo local backoff nếu đủ budget. |
| `Retry-After: 1` | 2.000ms | Có thể retry sau ≥1s nếu AS contract cho phép và còn attempt budget. |
| `Retry-After: 2` | 800ms | **Không retry** trong request hiện tại. |
| `Retry-After: -1` | 800ms | Sai schema; parser fallback/error theo policy, không ngủ âm. |
| `Retry-After: 0.25` | 800ms | Không phải `delay-seconds` nguyên theo HTTP grammar; không lén coi là 250ms. |
| HTTP-date đã qua | 800ms | Xử lý delay ≤0 theo policy, tránh vòng retry tức thì không giới hạn. |
| HTTP-date tương lai xa | 800ms | Không sleep qua deadline. |
| Header cực dài/overflow | 800ms | Bound parser, fail closed. |

### Giá trị đúng khi AS trả `429`

Lưu ý `Retry-After` biểu thị **khoảng chờ tối thiểu do AS yêu cầu**. Nếu local jitter 100ms nhưng AS yêu cầu 2s, không dùng `min(100ms, 2s)` để retry sớm hơn. Với total deadline không đủ, **dừng và trả lỗi hạ tầng/throttling**.

## 29. Test isolation khi nhiều Resource Server hoặc nhiều tenants

Một backend có thể introspect qua các AS/tenant khác nhau:

```text
Orders RS (tenant A) -> AS A, RS credential orders-rs-A
Orders RS (tenant B) -> AS B, RS credential orders-rs-B
Payments RS          -> AS P, RS credential payments-rs
```

### Những invariants của retry

1. **Mỗi logical retry operation gắn với một trusted AS/issuer cố định**.
2. Không thử gửi token sang **AS B** chỉ vì AS A trả 503/timeout/`active:false`.
3. Không thay **client secret/certificate** sang credential của RS/tenant khác ở attempt #2.
4. `Retry-After` của AS A không ép toàn bộ RS B dừng nếu khác rate-limit domain, trừ khi có shared infrastructure policy rõ.
5. Cache/single-flight key có **AS ID, RS introspection identity, tenant/audience context và policy version** khi ảnh hưởng kết quả.
6. Per-tenant bulkhead hoặc quota ngăn tenant A spam retry khiến B không còn connections.

### Test AS egress

```text
Given:
    AS A stub returns 503 then 503
    AS B stub returns active=true for SAME test token (trap)

When:
    Client calls /tenant-a/orders with token A

Then:
    only AS A receives introspection POSTs
    AS B receives ZERO requests
    protected API fails closed after bounded retry
```

Test này bắt lỗi “retry with issuer discovery fallback”: **không được tìm AS trả `active:true` bằng cách phát tán raw token**.

## 30. Retry và DPoP/mTLS token binding

Introspection retry có thể thành công với token **sender-constrained**, nhưng RS còn phải kiểm:

- **DPoP** (RFC 9449): signature, key binding `cnf.jkt`, `htm`, `htu`, `ath`, `iat`/`jti` và nonce/replay policy.
- **mTLS-bound access token** (RFC 8705): kiểm certificate thumbprint `cnf["x5t#S256"]` và TLS client identity.
- **Audience/tenant/expiration**: active chưa đủ.

### Kịch bản quan trọng

```text
Attempt #1: AS 503
Attempt #2: AS active=true, cnf.jkt=K
Incoming API request: DPoP proof signed by key J != K

Expected:
    introspection retries stop after active result
    DPoP validation rejects request
    no protected operation
    do NOT repeat AS introspection to seek a token matching proof J
```

### Không cache proof validation thay cho retry

Một `active:true` đã được introspect có thể được cache theo AS policy, nhưng **DPoP proof là bằng chứng theo từng HTTP request**. Không cache “proof hợp lệ ở lần request đầu” rồi bỏ kiểm `jti`/`htu` cho request tiếp theo. Replay-protection và idempotency có **key/TTL riêng** với introspection cache.

### mTLS RS→AS khác Client→RS

RSA/Client certificate dùng cho **RS authenticate với AS introspection** không chứng minh **Client sở hữu certificate ràng buộc access token**. Test cả hai connections riêng; một lỗi TLS của RS→AS không được đổi thành `active:false` rồi cho rằng Client token đã hết hạn.

## 31. Ba tầng retry chồng nhau và retry amplification

Một request có thể đi qua:

```text
Client retries API up to 3 times
    -> Gateway retries upstream up to 2 times
        -> RS retries introspection up to 3 attempts

Worst naive upper bound:
    3 × 2 × 3 = 18 AS introspection attempts
    for one originally intended client operation
```

Đây là **ví dụ upper bound lý thuyết** nếu các tầng retry độc lập, mọi attempt đều đến AS và không được coalesce/cache. Thực tế còn phụ thuộc HTTP outcomes, timeouts và canceled calls; test phải đo thật.

### Thiết kế retry budget toàn chain

- Client **không retry vô hạn** khi 401 `invalid_token`; nếu có refresh, phải xin token mới theo grant policy, không thử lại cùng token cũ mãi.
- Gateway hạn chế retry protected APIs, nhất là **POST/PUT/PATCH** có side effects.
- RS giới hạn introspection retries trong **remaining request deadline**, có bulkhead/rate limit.
- Khi AS 429/503, các tầng không cùng gây burst retry nhờ backoff/jitter và propagated budget.
- HTTP interceptors mặc định có retry tự động cần được **audit**; số AS calls thực có thể vượt cấu hình của application retry layer.

### Test “request multiplication”

```text
Given:
    1 Client logical request
    Gateway configured max 2 upstream attempts
    RS introspection maxAttempts = 3
    AS always 503

Assert:
    expected total AS attempts according to the documented layering
    no unexpected auto-retry inside HTTP client or load balancer
    all attempts within user-visible deadline chain
    no protected business side effects
```

**Giải pháp tốt thường là giảm số tầng retry**, hoặc đặt retry tại một tầng sở hữu đủ thông tin về request semantics và budget, thay vì để tất cả các tầng tự retry tối đa.

## 32. Retry của OAuth Client và refresh token không giống introspection retry

Khi RS trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Client có thể thử **refresh access token** nếu đang giữ refresh token hợp lệ và grant cho phép. Đây là **token endpoint call**, không phải RS retry `POST /introspect`.

### Một client behavior test

```text
Client sends A -> RS 401 invalid_token
Client refreshes once -> AS returns new access token B
Client retries safe GET with B -> success

Expected:
    GET first sent A
    one refresh grant with valid Client authentication
    GET retry sent B (not A)
    refresh token rotation persisted atomically
    no raw tokens in logs or browser URL
```

### Những tình huống không tự refresh

| API/AS response | Client nên làm gì? |
|---|---|
| `401 Bearer invalid_token`. | Có thể refresh một lần theo grant/session policy. |
| `403 Bearer insufficient_scope`. | Không retry/refresh mù quáng để “cấp lại cùng quyền”; cần authorization khác. |
| AS introspection 503 được RS map thành dependency error. | Không tự suy credential expired; có backoff/UI retry phù hợp. |
| Refresh endpoint `invalid_grant`. | Dừng vòng refresh, re-authorize theo policy; không lặp refresh token cũ. |
| Refresh endpoint 429. | Theo Retry-After/rate-limit/grant policy, không overload AS. |
| POST payment ambiguous timeout/401. | Không replay vô điều kiện; áp dụng Idempotency-Key/business contract. |

### Refresh token rotation race

Nếu 50 API requests cùng nhận 401 và mỗi request tự refresh, AS có thể coi reuse token đã rotate là replay. Test phải có **per-session single-flight refresh** và storage update atomic, không dùng một global lock cho mọi user.

**Không chuyển refresh token vào `Authorization: Bearer` của Resource Server.** Refresh token có audience và vòng đời khác access token.

## 33. Metrics: đo retry đúng mà không rò token

Các metric gợi ý (tên do ứng dụng định nghĩa, không phải Spring Security mặc định):

| Metric | Ý nghĩa |
|---|---|
| `introspection_attempt_total` | Số HTTP attempts, bao gồm retries. |
| `introspection_logical_call_total` | Số logical introspection requests ở RS. |
| `introspection_retry_total` | Số attempts xảy ra sau initial attempt. |
| `introspection_retry_exhausted_total` | Số logical calls hết attempts/deadline. |
| `introspection_attempt_duration_seconds` | Latency mỗi HTTP attempt. |
| `introspection_total_duration_seconds` | Latency toàn logical introspection (backoff + attempts). |
| `introspection_retry_backoff_seconds` | Thời gian trì hoãn thực tế. |
| `introspection_outcome_total` | `active, inactive, as_http_401, as_http_429, as_http_503, timeout, protocol_error`. |
| `introspection_circuit_state` | Circuit state theo AS trust domain/RS workload. |
| `introspection_bulkhead_rejected_total` | Số calls bị chặn vì concurrency quota. |
| `introspection_inflight` | Số operations chờ network hiện tại. |
| `introspection_cache_hit_total` | Cache hits theo positive/negative policy. |

### Phân biệt attempts và logical calls

```text
1 logical introspection
   1st attempt: 503
   2nd attempt: 503
   3rd attempt: active=true

logical_call_total += 1
attempt_total += 3
retry_total += 2
logical_outcome = active
```

Nếu chỉ đo HTTP success rate theo attempts, AS phục hồi ở attempt 3 có thể trông tốt hơn thực tế dù latency đã gần vượt SLO. Cần đo **tổng latency và tỷ lệ phải retry**, không chỉ thành công cuối cùng.

### Labels có cardinality thấp

```text
resource_server = {orders, payments, profile}
as_cluster = {auth-primary, auth-failover-same-issuer}
error_class = {timeout, 429, 503, protocol, caller_auth}
attempt_bucket = {1, 2, 3plus}
```

**Không dùng raw bearer token, refresh token, `sub`, username/email, HMAC key hoặc token digest làm metric label.** Những giá trị này gây PII leakage và cardinality explosion. Có thể dùng request ID ngẫu nhiên trong audit có quyền, retention và redaction.

### Alert cần có

- `retry_total / logical_calls` tăng đột ngột.
- p95/p99 `introspection_total_duration` gần hoặc vượt budget.
- AS `429`/`503`/timeouts tăng, circuit breaker mở thường xuyên.
- Bulkhead rejections và pool acquire timeout tăng.
- 401 `invalid_token` tăng sau AS outage: nghi có mapping timeout thành token inactive.
- Cache negative inserts tăng cùng AS 5xx: nghi cache sai lỗi hạ tầng.
- AS outbound calls tới endpoint không thuộc allowlist: nguy cơ token egress/misrouting.

## 34. Kiểm thử chaos và tải trong môi trường staging

Unit tests cần thiết nhưng chưa mô phỏng đủ tình trạng production. Chuẩn bị test AS/throttle proxy có **giới hạn và môi trường riêng**, không dùng token/secret production.

### Các phép thử chaos an toàn

| Fault injection | Điều theo dõi |
|---|---|
| AS 503 liên tục trong 60 giây. | Retries bounded, circuit open, RS không fail-open, recovery sau khi AS khỏe. |
| AS p99 latency tăng từ 80ms lên 700ms. | Deadline behavior, pool saturation, backoff, API p99 latency. |
| AS trả 429 với Retry-After lớn. | Không retry qua deadline hoặc tăng tải AS. |
| 1% TCP reset sau khi AS xử lý POST. | Retry semantics theo contract; không tăng side effects ngoài audit/rate counters. |
| AS mTLS certificate hết hạn/không tin cậy. | Fail closed và alert; **không tắt TLS verification**. |
| AS cluster một replica lag issuance/revocation. | Consistency/freshness, không negative-cache quá lâu, không accept revoked token vượt SLA. |
| Caffeine/Redis cache unavailable. | AS load tăng có kiểm soát, không sinh principal giả hoặc OOM. |
| 1000 token giả khác nhau/giây. | Rate limit, bulkhead, cache cardinality, retry suppression for inactive. |
| 1000 requests đồng thời cùng token. | Single-flight giảm duplicate AS calls, waiters timeout đúng. |
| Gateway upstream retry bật thêm. | Tổng attempts trên chain, không nhân vô hạn. |

**Không chạy chaos làm gián đoạn AS production** nếu chưa có thẩm quyền và giới hạn tải được duyệt. Mock/staging test cho phép đo bất biến bảo mật mà không đe dọa người dùng thật.

### Fault injection reproducibility

Mỗi test nên ghi:

- AS stub state/scenario transitions;
- seed của jitter random;
- fixed/fake clocks hoặc thời gian thực có tolerance;
- HTTP client version và connector;
- maxAttempts, deadline, per-attempt budget;
- AS host/issuer route được phép;
- cache state lúc đầu và lúc cuối;
- expected number of calls, final auth result và side effects.

Không yêu cầu “chạy thử 100 lần cho chắc” thay cho deterministic fake-clock unit tests; hãy dùng deterministic tests cho logic và chaos/load cho tương tác hệ thống.

## 35. Ma trận kiểm thử retry của opaque-token introspection

Ma trận sau chia thành **giao thức**, **transport/deadline**, **caching/concurrency**, **phân quyền/trust boundary** và **vận hành/client**. Với mỗi test, phải đặt **AS call count** và **kết quả xác thực** làm assertions chính; các assertions phụ thường gồm elapsed time, cache inserts, log redaction và business side effects.

### Nhóm A — Giao thức và phân loại kết quả

| ID | Tình huống | Số AS attempts kỳ vọng | Điều kiện an toàn |
|---|---|---:|---|
| **T01** | HTTP 200 `active:true` hợp lệ. | 1 | Không retry, có verified metadata. |
| **T02** | HTTP 200 `active:false`. | 1 | Không retry, không cấp principal. |
| **T03** | HTTP 200 body thiếu `active`. | 1 | Protocol error, fail closed. |
| **T04** | HTTP 200 `"active":"false"` string. | 1 | Không chấp nhận truthiness, không retry. |
| **T05** | HTTP 200 JSON hỏng/cắt ngang. | 1 mặc định | Không tạo principal; chỉ retry nếu contract rõ. |
| **T06** | AS HTTP 400 do form sai. | 1 | Không retry code/config bug. |
| **T07** | AS HTTP 401 vì credential RS sai. | 1 | Không nói Client access token expired. |
| **T08** | AS HTTP 403 do thiếu quyền introspection. | 1 | Alert permission; fail closed. |
| **T09** | AS HTTP 404 do URI sai. | 1 | Không thử endpoint tùy tiện. |
| **T10** | AS HTTP 429 `Retry-After` hợp lệ, còn budget. | ≤ maxAttempts | Backoff đúng và không retry sớm hơn policy. |
| **T11** | AS HTTP 500 transient được policy cho retry. | ≤ maxAttempts | Bounded; không mặc định mọi 500 retry. |
| **T12** | AS HTTP 502/503/504. | ≤ maxAttempts | Backoff/jitter/deadline. |
| **T13** | HTTP 503 rồi HTTP 200 `active:true`. | 2 | Dừng ở active, kiểm aud/scope. |
| **T14** | HTTP 503 rồi HTTP 200 `active:false`. | 2 | Dừng ở inactive, deny. |
| **T15** | HTTP 503 liên tiếp với `maxAttempts=3`. | 3 | Exhausted dependency error, không accept. |
| **T16** | `active:true` nhưng local audience validator deny. | 1 | Không retry policy denial. |
| **T17** | `active:true` nhưng thiếu scope. | 1 | 403/policy denial, không retry AS. |
| **T18** | `active:true` nhưng tenant/issuer sai. | 1 | Fail closed, không gọi AS khác. |

### Nhóm B — Transport, time budget và HTTP semantics

| ID | Tình huống | Số AS attempts kỳ vọng | Điều kiện an toàn |
|---|---|---:|---|
| **T19** | TCP connect timeout. | ≤ maxAttempts | Per-attempt và total budget. |
| **T20** | Read timeout sau khi AS nhận POST. | ≤ maxAttempts | Retry chỉ khi AS contract cho phép lặp. |
| **T21** | Response body slow-stream. | ≤ maxAttempts | Total deadline không bị phá bởi chunked stream. |
| **T22** | DNS failure transient. | ≤ maxAttempts | Không DNS busy loop, bounded. |
| **T23** | TLS certificate mismatch. | 1 | Không bỏ TLS verification hoặc fallback sang HTTP. |
| **T24** | Pool acquire timeout/bulkhead full. | Thường 0/1 | Không retry ngay khi không có capacity. |
| **T25** | Deadline còn 50ms, next backoff 200ms. | Dừng | Không sleep vượt deadline. |
| **T26** | Retry-After 2s, total budget 800ms. | 1 | Dừng, không chờ 2s. |
| **T27** | Retry-After `0.25` không chuẩn. | Theo policy parse | Không hiểu ngầm là 250ms. |
| **T28** | Retry-After HTTP-date ở quá khứ. | ≤ maxAttempts | Delay ≤0 được xử lý bounded. |
| **T29** | Retry-After HTTP-date rất xa. | 1 | Không sleep vô hạn. |
| **T30** | Retry-After header overflow/malformed. | Theo policy parse | Không overflow integer hoặc exception lộ token. |
| **T31** | `maxAttempts=1`. | 1 | Không retry dù AS 503. |
| **T32** | `maxAttempts=3`/`maxRetries=2`. | 3 tối đa | Không off-by-one. |
| **T33** | Retry delay jitter deterministic in unit test. | Theo fixture | Kiểm range và expected fake elapsed time. |
| **T34** | HTTP library tự retry ngoài app retry. | Không vượt budget | Bắt duplicate hidden attempts. |
| **T35** | AS 302 redirect sang host lạ. | 1 tại allowlisted AS | Không gửi token/secret sang redirect host. |
| **T36** | Caller hủy request giữa retry. | Bounded/cancelled | Release resources, không background retry vô hạn. |

### Nhóm C — Cache, đồng thời và khả năng chịu lỗi

| ID | Tình huống | Số AS attempts kỳ vọng | Điều kiện an toàn |
|---|---|---:|---|
| **T37** | Fresh valid positive cache hit. | 0 | Cache còn hạn và scope/aud/proof vẫn được kiểm. |
| **T38** | Positive cache đã hết TTL, AS 503. | ≤ maxAttempts | Không dùng cache stale để cho phép. |
| **T39** | AS trả `no-store` và `active:true`. | 1 | Không cache derived metadata trái policy. |
| **T40** | AS 503/timeout, retry exhausted. | ≤ maxAttempts | Negative-cache insert count = 0. |
| **T41** | AS `active:false` và được phép negative-cache ngắn. | 1 | Chỉ strict false; không suy expired. |
| **T42** | Negative cache expired, AS sau đó `active:true`. | 1 revalidation | Không stale false denial. |
| **T43** | Cache Redis down nhưng AS khỏe. | Theo cache bypass policy | Vẫn xác minh AS, không tạo principal giả. |
| **T44** | 100 requests cùng token, single-flight enabled. | ≤ maxAttempts cho một in-flight | Không 100 × retries, tất cả waiters bounded. |
| **T45** | 100 token ngẫu nhiên khác nhau. | Bounded by rate/bulkhead | Không cache-exhaustion hoặc retry amplification. |
| **T46** | Circuit breaker đã OPEN. | 0 mới qua breaker | Không accept token nếu thiếu fresh cache được phép. |
| **T47** | AS trả `active:false` nhiều lần. | Mỗi miss 1 | Không tính như dependency failure mở circuit. |
| **T48** | Retry succeeded nhưng issuer/tenant sai. | Theo policy, thường 1–2 | Không cấp quyền; không gọi issuer khác. |

### Nhóm D — Trust boundary, Client và vận hành

| ID | Tình huống | Số AS attempts kỳ vọng | Điều kiện an toàn |
|---|---|---:|---|
| **T49** | AS A 503, AS B stub `active:true` (trap). | Chỉ calls tới AS A | Không token fishing/cross-issuer egress. |
| **T50** | Retry lần 2 đổi nhầm RS client secret. | 1 lỗi/fixture | Test phát hiện credential mix-up, không lộ secret. |
| **T51** | Tenant A high load, tenant B healthy. | Per-tenant quota | Bulkhead isolation, B không bị chặn sai. |
| **T52** | Token DPoP-bound active sau retry, proof sai. | ≤ maxAttempts | Proof failure vẫn deny. |
| **T53** | mTLS-bound active sau retry, cert sai. | ≤ maxAttempts | Deny, không downgrade bearer. |
| **T54** | Gateway retry 2 × RS retry 3. | Bounded by chain policy | Test actual calls, không nhân vô hạn. |
| **T55** | Client nhận 401 invalid_token. | Không phải introspection retry | Client refresh có điều kiện, không retry same token vô hạn. |
| **T56** | Client nhận 403 insufficient_scope. | Không retry introspection | Không blind refresh. |
| **T57** | Client refresh token rotation race. | Theo session single-flight | Không 20 refresh grants cùng refresh token cũ. |
| **T58** | POST payment retry sau ambiguous timeout. | Theo idempotency contract | Không double side effects. |
| **T59** | Log chứa raw bearer/refresh token hoặc RS secret. | Test security fail | Redaction, không log headers/form body. |
| **T60** | AS 503 đã hồi phục, circuit half-open. | Bounded probes | Recovery an toàn, không flood hoặc fail-open. |
| **T61** | AS HTTP 401 bị map thành API 401 `invalid_token`. | 1 | Test phát hiện sai operational vs credential semantics. |
| **T62** | AS `active:false` bị retry rồi chuyển sang active sau lag. | 1 trong logical call | Không biến kết quả false thành tìm “success”. |
| **T63** | HMAC/single-flight cache key thiếu audience/RS. | Theo test isolation | Bắt cross-resource cache confusion. |
| **T64** | Retry timeout test nhưng business code vẫn chạy. | Theo retry budget | Fail security test nếu có side effects. |

**Không phải tất cả 64 tests đều cần chạy mỗi lần developer save file.** Tách smoke/CI/contract/chaos suites theo chi phí. Song những invariants quyết định bảo mật phải nằm trong **CI mặc định**, ít nhất: **T02, T07, T13–T18, T23–T26, T31–T32, T38–T40, T44, T46, T49, T52–T55, T59, T61 và T64**.

## 36. Runbook khi introspection retries tăng đột biến

### Triệu chứng

- p99 API latency tăng trong khi business SQL bình thường.
- `introspection_attempt_total / introspection_logical_call_total` tăng.
- AS 429/503, socket timeouts hoặc circuit OPEN xuất hiện.
- Client bắt đầu nhận nhiều 401 do tầng gateway/RS có thể map dependency errors sai.
- Pods tăng threads, connection pool pending, CPU cho TLS hoặc Redis/cache tải cao.

### Bước 1: Xác định outcome gốc

```text
API request denied / timed out
    |
    +-- AS returned active:false?        -> terminal token decision
    +-- AS returned HTTP 401/403?        -> RS credential/permission issue
    +-- AS returned 429/503?             -> AS throttling/unavailable
    +-- TCP connect/read timeout?        -> transport/deadline issue
    +-- Circuit OPEN / bulkhead full?    -> capacity/protection
    +-- Cached active expired?           -> stale cache bug
    +-- Wrong issuer/tenant endpoint?    -> trust routing bug
```

**Không dùng riêng API HTTP 401 để kết luận AS trả `active:false`.** Một custom handler có thể đang che lỗi timeout như expired token, gây Client refresh/login loops.

### Bước 2: Kiểm giới hạn thực tế

- App `maxAttempts` là bao nhiêu? HTTP client có tự retry thêm không?
- `overallDeadline` thực tế tính cả backoff, connect, pool wait và body read không?
- `Retry-After` có bị parse thành zero hoặc truncated không?
- AS có thay đổi rate-limit per introspection caller không?
- Circuit breaker đánh dấu `active:false` là success hay dependency failure?
- Có cache stampede khi positive cache hết TTL đồng loạt không?
- Có 1000 token guessing khác nhau làm single-flight vô tác dụng không?
- Gateway/Client có đang retry cùng lúc với RS không?

### Bước 3: Khắc phục mà không fail-open

1. **Giảm retry amplification**: tắt duplicate retry layer, giảm `maxAttempts` theo budget, giảm burst và thêm jitter.
2. **Giới hạn concurrency và queue** per AS/RS, bảo vệ AS capacity; dùng `Retry-After`/rate limit đúng contract.
3. **Xác minh transport timeouts** thật và cancel blocked calls khi vượt deadline.
4. Nếu AS credential sai: **sửa/rotate đúng RS credential**, không retry cùng secret liên tục.
5. Nếu AS outage: dùng trusted same-issuer failover theo contract hoặc fresh positive cache được AS cho phép; **không chấp nhận token chưa xác minh**.
6. Nếu negative cache bị polluted bởi AS failures: invalidate scoped cache namespace, tắt insertion sai, sửa typed error classification.
7. Nếu wrong-AS routing: chặn token egress, kiểm incident/credential exposure, sửa allowlist/registry.
8. Nếu revoked-token stale positive cache: sửa freshness/invalidation, không tăng TTL vì availability.

### Bước 4: Kiểm sau khi phục hồi

- `active:false` chỉ một attempt.
- AS 503 một lần rồi khỏe → success từ response active đúng, ≤deadline.
- AS down lâu → protected request fail closed, không có side effects.
- Retry ratio/latency/pool saturation giảm về ngưỡng SLO.
- Không có token/secret trong logs, traces và AS redirect targets ngoài allowlist.
- Token revoked/expired không được dùng lại thông qua cache cũ.

### Bước 5: Postmortem

Lưu:

- Sự cố bắt đầu khi nào, AS/RS nào bị ảnh hưởng, số attempts/logical call;
- Alert nào phát hiện sớm hoặc bị nhiễu vì thiếu phân biệt inactive và transient;
- Có unauthorized access hay chỉ availability degradation?
- Có cross-AS egress, TLS downgrade hoặc raw token leak không?
- Có test case nào trong ma trận T01–T64 chưa được tự động hóa?
- Có nên đổi AS rate-limit capacity, token cache policy, deadline chain hoặc retry ownership?

**Không in raw tokens để “trace dễ hơn” trong postmortem.** Dùng request IDs và audit data có quyền, retention phù hợp.

## 37. Anti-pattern và cách sửa

| Anti-pattern | Vì sao nguy hiểm | Cách kiểm và sửa |
|---|---|---|
| Retry mọi `Exception` từ `OpaqueTokenIntrospector`. | Retry cả `active:false`, audience denial, lỗi TLS. | Typed transport classification, test T02/T07/T16. |
| Retry HTTP 200 `active:false`. | AS load, token guessing DoS, sai semantics. | Exactly-one-call test. |
| Retry sai `maxRetries` thành `maxAttempts+1`. | Nhiều AS calls hơn budget. | Assert count và off-by-one. |
| Per-attempt timeout nhưng không có total deadline. | Latency tổng không giới hạn. | Fake-clock + HTTP watchdog tests. |
| `Retry-After` lớn nhưng vẫn sleep. | Giữ request threads quá lâu. | Test budget 800ms/Retry-After 2s. |
| Retry AS HTTP 401 bằng secret cũ. | Credential/config error không tự sửa. | Không retry permanent errors. |
| Retry TLS cert validation bằng cách tắt TLS. | MITM, raw token/secret leak. | Fail closed + security alert. |
| HTTP client follow redirect tới host bất kỳ. | Token exfiltration sang attacker. | Deny external redirects; egress test. |
| Thử AS khác sau timeout/`active:false`. | Confused deputy, cross-tenant token disclosure. | Trusted AS routing + zero wrong-host calls. |
| Timeout → `active:true` mặc định. | Fail-open authentication. | Outcome invariants. |
| Timeout → `active:false` rồi negative-cache dài. | False denial sau AS recover. | No negative-cache on dependency error. |
| Cache positive `expireAfterAccess` vô hạn. | Stale token sau `exp`/revoke. | Absolute freshness/exp bounds. |
| Single-flight key chỉ token, bỏ AS/RS/audience. | Chia sẻ kết quả sai trust context. | Namespaced HMAC key. |
| Không có maximumSize/queue limits. | Memory/connection pool DoS. | Bounded cache/bulkhead. |
| Circuit OPEN ⇒ bỏ xác thực. | Fail open ở peak AS outage. | Fresh verified cache only, else deny. |
| `active:false` bị tính là circuit dependency failure. | Bot token guessing làm breaker mở. | Separate AS decision from network failure. |
| Retry Spring HTTP interceptor dùng chung mọi POST. | Retry thao tác nghiệp vụ không idempotent. | Giới hạn riêng introspection client/transport. |
| Fake-clock unit test được coi là TLS/network test. | Bỏ sót socket blocking/redirect. | WireMock/chaos bổ sung. |
| WireMock 503→200 test nhưng không inject retry adapter. | Test fail/misleading, không có cơ chế retry. | Instantiate actual retrier/wiring, verify 2 calls. |
| Chỉ assert HTTP 401/503, bỏ AS call count. | Có thể leak token hoặc nhân attempts dù status đúng. | Verify outbound URLs/headers/count. |
| Client retry 401 cùng token vô hạn. | Request storm không có token mới. | Refresh controlled, one retry with new token. |
| Gateway retry POST payment mù quáng. | Double charge. | Idempotency and end-to-end budget. |
| DPoP proof từng request bị bỏ sau cache hit. | Replay sender-constrained token. | Revalidate proof and replay store. |
| Log `Authorization` hoặc AS form `token=...`. | Credential leak. | Sanitized telemetry. |

## 38. Checklist triển khai kiểm thử retry

Trước khi bật retry cho opaque-token introspection:

1. **Xác định đúng layer:** RS→AS introspection, không nhầm Client refresh hoặc Gateway API retry.
2. **AS contract:** `POST /introspect` có thể retry an toàn ở lỗi transport/5xx được chỉ định; kiểm rate-limit/audit side effects.
3. **Phân loại nghiêm ngặt:** HTTP 200 `active:true/false` là terminal outcomes; AS HTTP 401/403/400/protocol errors không retry mặc định.
4. **Tập retryable rõ:** timeout/connection reset/502/503/504/429 (và một số 500 khi policy cho phép), không “catch all”.
5. **Total deadline hữu hạn** tính cả queue, DNS, TLS, network, reads, backoff và parse; không chỉ timeout mỗi attempt.
6. **Max attempts rõ** và test off-by-one.
7. **Backoff có jitter** và `Retry-After` xử lý minimum delay trong deadline.
8. **Không follow AS redirects ra host lạ**, giữ đúng AS/issuer, RS credentials và TLS trust.
9. **Circuit breaker/bulkhead/rate limit** bounded theo AS/RS/tenant, không fail open khi circuit open.
10. **Single-flight** theo cache key có issuer/RS/audience namespace; waiters deadlines và cleanup khi lỗi.
11. **Positive cache** phải còn hạn/được AS cho phép, bị cap theo `exp`/revoke SLA/no-store.
12. **Negative cache** chỉ từ `active:false` đáng tin được phép cache, không từ timeout/5xx hoặc local policy denial.
13. **Spring adapter** chỉ build principal từ AS `active:true` đã kiểm, không từ enum/trạng thái retry engine giả.
14. **AuthZ sau retry** vẫn kiểm scope/audience/tenant/owner và sender proof.
15. **Unit tests deterministic:** fake clock, fixed jitter, 503→active, 503→inactive, max attempts, deadline, Retry-After, permanent errors.
16. **HTTP adapter tests:** WireMock/MockWebServer xác minh POST form, AS Basic/mTLS authentication, response schema, status, timeout, redirects và AS call count.
17. **Security filter tests:** authentication 401 vs dependency errors, không có Controller/DB/event side effects khi fail.
18. **Concurrency tests:** 100 requests same token/unique tokens, limiter/single-flight, cache keys isolation.
19. **End-to-end tests:** Client refresh/rotation, Gateway retries, POST idempotency, CORS/challenge, chain deadline.
20. **Observability:** logical calls vs attempts, retry histogram, AS error categories, no raw token/secret labels.
21. **Chaos/staging tests:** AS outage, high latency, partial responses, DNS/TLS failure, token guessing với capacity cap.
22. **Kill switch:** có thể tắt retry mà giữ verification/fail-closed, không restart toàn hệ thống nếu architecture hỗ trợ.

### Câu hỏi ôn tập

**1. AS trả `active:false` thì có retry để biết token có thể active trở lại không?**  
Không trong cùng một logical introspection call. `active:false` là kết quả hợp lệ của AS, cần từ chối credential. Một request tương lai có thể introspect lại khi policy/cache cho phép, nhưng không token fishing/retry false để tìm success.

**2. Vì sao `POST /introspect` không mặc nhiên được retry như GET?**  
HTTP POST không mặc định idempotent; AS có thể ghi audit/rate counters hoặc xử lý trên replicas. Cần contract xác nhận replay request trong phạm vi lỗi transient là an toàn.

**3. `maxAttempts=3` nghĩa là ba lần retry?**  
Không. Có một call đầu và tối đa **hai retries**, tổng ba AS calls. Cần kiểm API thư viện vì `maxRetries=3` có thể là tổng bốn attempts.

**4. Nếu AS trả HTTP 401 do RS client secret sai thì có retry không?**  
Không. Đó là lỗi danh tính/quyền RS→AS, cần sửa credential/config. Nó không chứng minh Client access token expired.

**5. Nếu AS trả 503 rồi 200 `active:false` thì số calls là bao nhiêu?**  
Hai calls nếu retry 503 được phép và còn deadline; **dừng ngay ở false**, từ chối token, không gọi attempt thứ ba.

**6. Vì sao per-attempt 300ms không đủ bảo đảm tổng 800ms?**  
Nhiều attempts + backoffs + pool/TLS/DNS/read có thể vượt 800ms. Phải có **overall deadline**, cap attempt time theo remaining và dừng khi không còn budget.

**7. AS trả `Retry-After: 2` khi deadline còn 800ms thì sao?**  
Không retry trong request đó. `Retry-After` là thời gian chờ tối thiểu; không sleep 2 giây để vượt deadline.

**8. Một token active sau retry có được dùng để gọi mọi API không?**  
Không. Cần kiểm audience, scope, expiration, tenant/owner và sender binding phù hợp; `active:true` chỉ là điều kiện xác thực ban đầu.

**9. Vì sao cache miss concurrent cần single-flight?**  
100 requests cùng token có thể tạo tới 300 AS calls nếu mỗi request retry ba lần. Single-flight giảm duplication khi context giống nhau, nhưng vẫn phải kiểm authorization mỗi request.

**10. AS down thì circuit breaker có thể trả `active:true` từ “last known good” không?**  
Không, nếu cache đã hết freshness/expiration budget. Dùng chỉ entry đã được xác minh và còn hạn theo AS policy; nếu không, **fail closed**.

**11. Unit test fake clock có chứng minh HTTP read timeout hoạt động không?**  
Không. Nó chỉ kiểm policy/logic. Cần test socket/HTTP adapter thực với delayed body, cancellation và total deadline.

**12. Tại sao test phải assert AS endpoint và request count chứ không chỉ HTTP 401/503?**  
Vì RS có thể trả status đúng **sau khi đã gửi raw token sai issuer** hoặc gọi AS quá nhiều lần. Correctness bao gồm **không làm lộ credential và không khuếch đại tải**.

**13. Retry AS introspection có giống refresh token của OAuth Client không?**  
Không. RS retry cùng request kiểm trạng thái token khi AS tạm lỗi; Client refresh là grant xin token mới, có rotation/`invalid_grant` và yêu cầu credentials/session khác.

**14. Test DPoP token sau khi retry AS thành công cần kiểm gì?**  
Ngoài `active:true`, phải verify proof signature, key binding, `ath`/`htm`/`htu`, freshness/nonce/`jti` và replay protection cho **request hiện tại**.

**Ghi nhớ cốt lõi:** **Retry là cơ chế chịu lỗi có giới hạn của đường RS→AS, không phải nguồn thẩm quyền xác thực mới.** Khi kiểm thử opaque token, hãy chứng minh **AS `active:true/false` là terminal**, **lỗi transient chỉ retry trong max attempts/total deadline**, **Retry-After/jitter/circuit/bulkhead không gây request storm**, **AS credential/TLS/issuer không bị bypass**, và **cache hoặc timeout không bao giờ làm token không được xác minh trở thành hợp lệ**. Một bộ test đáng tin kết hợp **fake-clock unit tests, HTTP fake AS, Spring Security integration, concurrency, Gateway và chaos tests** với assertions về **AS call count, elapsed time, principal, cache, token egress và side effects**.

### Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — BearerTokenAuthenticationEntryPoint](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html)
- [Spring Security — MockMvc OAuth2 Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [WireMock — Stubbing and Scenarios](https://wiremock.org/docs/stateful-behaviour/)
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/)
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry)
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)



