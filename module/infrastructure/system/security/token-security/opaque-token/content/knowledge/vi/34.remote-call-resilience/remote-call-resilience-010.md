# Kiểm thử resilience khi Resource Server gọi OAuth 2.0 Token Introspection

> **Chương:** Remote call resilience  
> **Bài học:** Kiểm thử resilience  
> **Phạm vi:** Spring Boot/Spring Security Resource Server sử dụng **opaque access token** và RFC 7662 introspection qua HTTP; xác thực token, scope, audience, lifetime, revocation, caching và khả năng chịu lỗi khi Authorization Server (AS) chậm, quá tải hoặc không sẵn sàng.  
> **Mục tiêu:** Xây bộ kiểm thử chứng minh các cơ chế timeout, total deadline, retry có chọn lọc, circuit breaker, bulkhead, rate limiting, cache hợp lệ, failover, metrics, degradation và security fail-closed hoạt động đúng trong điều kiện mạng thật, đồng thời không vô tình chấp nhận token chưa được xác minh.

## 1. Resilience trong introspection là gì?

**Resilience** là khả năng hệ thống tiếp tục ứng xử **đúng hợp đồng bảo mật và vận hành** khi một dependency gặp lỗi. Với opaque access token, Resource Server (RS) thường phải gửi token nhận được từ OAuth client đến **Authorization Server** qua introspection endpoint để biết nó còn hoạt động không.

Ví dụ:

```http
GET /api/orders/A-101 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token-T>
```

RS gọi AS:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token-T>
```

Nếu AS chậm, RS không nên treo vô hạn; nếu AS không trả lời, RS **không được tự nhận token hợp lệ**. Một hệ thống resilient có thể từ chối có kiểm soát, báo metric chính xác, giữ tài nguyên không bị cạn kiệt, và phục hồi khi AS trở lại.

**Resilience không có nghĩa “mọi request vẫn được cho qua khi AS down”.** Đối với authentication, tính đúng đắn và an toàn quan trọng hơn việc trả nội dung được bảo vệ bằng một credential chưa kiểm chứng.

## 2. Vì sao opaque token tạo phụ thuộc từ xa?

Một opaque token thường là chuỗi reference/ngẫu nhiên; RS không tự suy ra `sub`, `scope` hoặc trạng thái `revoked` bằng cách đọc token. Nếu dùng cơ chế introspection:

```mermaid
flowchart TD
    C[OAuth client] -->|Bearer T| RS[Orders Resource Server]
    RS --> FILTER[BearerTokenAuthenticationFilter]
    FILTER --> AM[AuthenticationManager]
    AM --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> I[OpaqueTokenIntrospector]
    I --> RES[Timeout / retry / circuit breaker / bulkhead]
    RES --> AS[Authorization Server /introspect]
    AS -->|active=true + claims| PROVIDER
    AS -->|active=false| INVALID[Không tạo authenticated principal]
    RES -->|AS unavailable| FAIL[Fail closed / lỗi hạ tầng]
    PROVIDER --> AUTHZ[Scope / audience / tenant / owner authorization]
```

Hệ quả:

- Latency của một request API có thể bao gồm latency introspection.
- QPS tới AS có thể gần với QPS API nếu không có cache.
- Khi AS chậm, thread/connection pools ở RS có thể cạn kiệt.
- Khi AS quá tải, retry mù quáng có thể khuếch đại sự cố.
- Khi cache giữ `active:true`, revocation có thể được nhìn thấy muộn.
- Khi một AS hoặc vùng mạng lỗi, việc gọi sang issuer khác có thể làm rò token/credential.

Bài học tập trung vào **cách kiểm thử** các đặc tính này, chứ không chỉ giới thiệu mẫu thiết kế resilience.

## 3. Định nghĩa thành công: an toàn, đúng và có giới hạn

Một test resilience phải chứng minh nhiều bất biến đồng thời:

| Nhóm | Bất biến bắt buộc |
| --- | --- |
| **Security** | Không tạo `Authentication` thành công cho token chưa được xác minh hoặc bị AS xác nhận inactive |
| **Correctness** | `active:false`, caller credential 401, 429, 5xx, timeout là các trạng thái **khác nhau** |
| **Bounded latency** | Request có timeout/deadline rõ; không chờ vô hạn |
| **Bounded resource** | Kết nối, hàng đợi, số retry và request đồng thời có giới hạn |
| **No amplification** | Retry và cache miss không dồn hàng nghìn request vào AS khi nó đang yếu |
| **Recovery** | AS phục hồi → breaker/rate limiter hoạt động trở lại theo policy |
| **Revocation** | Cache không giữ token active ngoài cửa sổ stale đã phê duyệt |
| **Isolation** | Token/metadata không trộn giữa issuer, Resource Server, tenant |
| **Privacy** | Không log raw bearer token, AS client secret hay introspection response nhạy cảm |
| **Observability** | Metrics phân biệt inactive token với AS/network outage |

Một hệ thống có p99 rất thấp nhưng **fail open** khi AS mất kết nối không đạt yêu cầu. Một hệ thống chặn mọi request an toàn nhưng làm sập toàn bộ server vì thread exhaustion cũng chưa resilience.

## 4. Đọc RFC 7662 đúng trước khi thiết kế test

RFC 7662 định nghĩa trường `active` là **Boolean bắt buộc** trong introspection response.

**Token đang usable:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

**Token inactive hoặc caller không được phép biết token cụ thể:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**Credential mà RS dùng để xác thực tại AS sai:**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

Các kết quả này **không tương đương**:

- `200 active:true`: token có thể được xác thực nếu đáp ứng thêm contract RS.
- `200 active:false`: token bị từ chối; **không retry chỉ vì inactive**.
- `401 từ AS`: lỗi quyền/credential của caller RS, **không** chứng minh user token bị revoke.
- `429/5xx/timeout`: dependency gặp vấn đề; không suy `active:true` hoặc `active:false`.

RFC 7662 cho phép caching với đánh đổi độ tươi dữ liệu. Mọi test retry/cache phải bắt đầu từ phân biệt này.

## 5. Phân loại lỗi trước khi chọn kỹ thuật resilience

| Kết quả quan sát | Nhóm | Retry? | Circuit breaker? | Authentication |
| --- | --- | --- | --- | --- |
| `200 {"active":true}`, metadata đúng | Success | Không | Ghi nhận thành công | Có thể tiếp tục authorization |
| `200 {"active":false}` | Token invalid/inactive | **Không** | Không xem AS failure | Không xác thực |
| `200 {"active":"true"}` | Protocol/schema invalid | Thường không retry mù quáng | Theo policy lỗi contract | Không xác thực |
| `401` AS caller credential sai | Configuration/security failure | Không retry với cùng credential | Alert/khóa đường lỗi | Không xác thực |
| `403` caller thiếu quyền | Configuration/security failure | Không retry mù quáng | Alert | Không xác thực |
| `429` rate limit AS | Capacity/rate-limit failure | Có điều kiện, nếu budget cho phép | Tùy policy | Không xác thực nếu không có kết quả |
| `500/502/503/504` | Transient/server failure có thể xảy ra | Chỉ theo budget | Có thể ghi nhận failure | Không xác thực nếu không có kết quả |
| Connect/read timeout | Network/AS unavailable | Có điều kiện | Có thể ghi nhận failure | Không xác thực nếu không có kết quả |
| TLS chain/hostname invalid | Trust failure | **Không bypass TLS** | Ghi nhận/alert | Không xác thực |
| DNS sai host/redirect lạ | Routing/security failure | Không chuyển credential tùy tiện | Ghi nhận/alert | Không xác thực |
| Circuit breaker OPEN | Local load protection | Không gọi AS | Trạng thái chính breaker | Fail closed hoặc cache hợp lệ |
| Bulkhead full | Local capacity protection | Không dồn queue vô hạn | Không tự coi token invalid | Fail closed hoặc cache hợp lệ |

**Một ngoại lệ Java không đủ cho quyết định retry.** Cùng `OAuth2IntrospectionException` có thể đại diện những nguyên nhân khác nhau theo implementation. Cần phân loại ở HTTP/client boundary hoặc adapter có cơ sở, rồi mới gắn retry policy.

## 6. Mô hình trạng thái cần test: ba nhóm chính

```text
VALIDATED
  AS trả active=true
  + metadata/issuer/audience đáp ứng RS
  => tạo OAuth2AuthenticatedPrincipal.

REJECTED
  AS trả active=false
  hoặc metadata không đạt policy
  => không tạo principal.

UNVERIFIABLE
  AS không phản hồi, credential RS sai,
  429/5xx, TLS trust lỗi, malformed protocol
  => không tạo principal; báo dependency failure thích hợp.
```

Trong cả `REJECTED` và `UNVERIFIABLE`, endpoint bảo vệ không được trả business data. Tuy nhiên:

- `REJECTED` thường thể hiện cho client bằng `401 invalid_token` theo Bearer handling.
- `UNVERIFIABLE` không phải bằng chứng token invalid; HTTP trả về có thể là `503`/`5xx` hoặc status khác tùy Spring Security và error mapping.
- Scope thiếu **sau authentication thành công** thường là `403 insufficient_scope`.

Vì vậy **đừng assert mọi sự cố đều là HTTP 401**. Cần test cả **lý do từ chối, không có authenticated principal, không có dữ liệu và không có side effect**.

## 7. Test pyramid cho remote call resilience

```mermaid
flowchart BT
    UNIT[Unit: classifier, retry decision, cache TTL, fake clock]
    UNIT --> ADAPTER[Component: OpaqueTokenIntrospector decorator]
    ADAPTER --> HTTP[HTTP stub: WireMock / MockWebServer AS]
    HTTP --> APP[Integration: MockMvc + real Bearer filter]
    APP --> CHAOS[Staging chaos: proxy faults, AS outage, multi replica]
    CHAOS --> LOAD[Load/SLO: p95/p99, saturation, recovery]
```

| Mức kiểm | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Unit thuần | Nhanh, ổn định, test mọi nhánh | Không test HTTP/socket thực |
| Wrapper + fake delegate | Kiểm retry/breaker/cache theo contract | Không chứng minh status HTTP được phân loại đúng |
| HTTP stub AS | Kiểm `POST`, Basic credential, JSON và delay | Không mô phỏng toàn bộ hạ tầng prod |
| MockMvc + filter chain | Kiểm request Bearer đến provider/introspector | Có thể chỉ mock AS tùy cấu hình |
| Fault proxy + staging | Phát hiện TCP reset, TLS, DNS, connection pool, multi-replica | Chậm/phức tạp, cần cô lập |
| Load/soak | Chứng minh capacity/SLO và phục hồi | Cần dữ liệu đo và workload đúng |

**Spring Security Test `opaqueToken()` tạo sẵn Authentication**, không gọi HTTP introspection. Nó hữu ích cho controller authorization nhưng **không phải test remote resilience**. Phải có test đi qua `Authorization: Bearer T` và introspector thực hoặc HTTP stub.

## 8. Chọn tiêu chí chấp nhận trước khi đo

Ví dụ **mục tiêu giả định của Orders API**, không phải chuẩn chung:

```text
Normal:
  API p99 latency budget: 400 ms.
  Introspection p95 <= 100 ms (observed baseline).
  Protected request success only with verified token.

Degraded:
  AS slow or unreachable.
  Per-request total introspection budget <= 300 ms.
  At most 2 attempts, if first failure is retryable.
  No unbounded queue.
  No successful authentication without trusted result.

Revocation:
  Maximum accepted stale-positive cache window <= 5 seconds.
  High-risk delete route may require fresh introspection.

Recovery:
  Once AS recovers, breaker/probes must permit recovery.
  Metrics must distinguish AS down vs inactive tokens.
```

Các con số cần điều chỉnh theo SLA/SLO thật. Test không nên so sánh chính xác từng mili giây trên CI không ổn định; dùng **virtual time cho logic** và **ngưỡng latency có headroom** cho integration load tests.

Đừng kiểm p99 trên vài request đơn lẻ: percentiles cần cỡ mẫu và workload có ý nghĩa.

## 9. Timeout có những lớp nào?

Cần tách:

- **DNS resolution timeout**: tên AS không phân giải được.
- **Connection timeout**: không thiết lập TCP connection được.
- **TLS handshake timeout**: không hoàn tất bắt tay bảo mật.
- **Connection pool acquire timeout**: không lấy được connection rảnh.
- **Response/read timeout**: socket đã kết nối nhưng AS không gửi phản hồi đủ nhanh.
- **Total deadline**: giới hạn thời gian cho toàn bộ operation introspection, gồm queue, retries, backoff và overhead.

Một test “AS sleep 10 giây” có thể chỉ kiểm **read timeout**, không kiểm connection timeout hay pool acquire timeout.

**Quan trọng:** Cấu hình `connect-timeout=200ms` không tự bảo đảm toàn operation xong trong 200ms. Nếu client cần retry, DNS hoặc TLS chậm, tổng latency có thể lớn hơn nhiều.

## 10. Total deadline: cộng toàn bộ chi phí

Ví dụ policy giả định:

```text
Attempt 1: connect <= 100ms, read <= 180ms
Backoff: <= 50ms
Attempt 2: connect <= 100ms, read <= 180ms
Other overhead: >= 0ms

Worst-case upper bound sơ bộ:
  100 + 180 + 50 + 100 + 180 = 610ms + overhead
```

Nếu request API chỉ có 500ms budget, cấu hình trên **không đáp ứng**.

Một total deadline lý tưởng:

```text
remaining = deadline - monotonicNow()

before each attempt:
  if remaining <= 0 -> fail closed
  connect_timeout = min(configConnect, remaining)
  read_timeout    = min(configRead, remaining)
  retry only if remaining covers wait + next attempt budget
```

Đây là **pseudocode chính sách**. Implementation thực cần HTTP client/time limiter có hỗ trợ và xử lý cancellation; một Java blocking socket call có thể không dừng ngay khi thread bị interrupt. **Đừng khẳng định `TimeLimiter` một mình bảo đảm hủy I/O** nếu transport không hỗ trợ cancel.

Test deadline bằng một đồng hồ đơn điệu như `System.nanoTime()` cho đo elapsed; không dùng wall-clock `Instant.now()` để so duration vì NTP/clock adjustments.

## 11. Test timeout theo lớp, không chỉ một test “network down”

| Fault inject | Nơi inject | Assertion chính |
| --- | --- | --- |
| DNS NXDOMAIN | Resolver/test network | Không gửi credential sang host khác; fail bounded |
| TCP connect refused | Fault proxy/closed port | Fail closed và không loop retry vô hạn |
| TCP SYN drop | Network proxy/firewall test | Connect timeout có tác dụng |
| TLS handshake stall | Test TLS proxy | Handshake/deadline bounded |
| Cert expired/wrong hostname | Test HTTPS AS | Không dùng trust-all fallback |
| AS delay response headers | HTTP stub | Read timeout có tác dụng |
| AS gửi headers rồi body cực chậm | HTTP stub | Read/total deadline vẫn bảo vệ |
| Connection pool exhausted | Limited pool + concurrent calls | Acquire timeout/queue limit |
| HTTP 503 | AS stub | Retry chọn lọc, breaker metrics |
| HTTP 429 | AS stub | Rate/backoff policy, không thundering herd |
| Partial JSON then close | AS stub/proxy | Parser error fail closed |
| Redirect sang domain lạ | AS stub | Không forward token/RS secret |

Một bộ test chỉ trả `500` tức thời sẽ bỏ sót phần lớn rủi ro socket/pool/latency.

## 12. Retry: chỉ cho lỗi có cơ sở tạm thời

**Retry không thể làm token inactive trở thành active** theo cách được phép. Một token bị revoke hoặc không tồn tại nên bị từ chối; gọi AS thêm lần nữa chỉ tăng tải và có thể tạo tín hiệu sai.

Chính sách ví dụ:

| Tình huống | Retry |
| --- | --- |
| `active:false` | Không |
| Wrong issuer/audience/scope | Không |
| RS credential 401/403 | Không, phải sửa credential/policy |
| TLS certificate verify failure | Không |
| HTTP 400 malformed request | Không |
| HTTP 429 | Chỉ khi `Retry-After`/budget phù hợp và AS contract cho phép |
| HTTP 503, connection reset, transient timeout | Có thể retry số lần hữu hạn |
| HTTP 500 bất thường kéo dài | Có thể retry ít, cần circuit breaker |
| Unknown exception | Mặc định **không retry** cho tới khi phân loại |
| Circuit breaker OPEN | Không tạo vòng retry liên tục vào breaker |
| Bulkhead full | Load shedding, không tự biến thành hàng đợi vô hạn |

HTTP `POST` introspection là operation truy vấn trạng thái, nhưng AS có thể ghi audit, rate limit và gọi database. Không vì đây là “read-like” mà cho retry vô hạn.

**Max attempts** trong Resilience4j Retry tính **cả lần gọi đầu**, ví dụ `maxAttempts=2` nghĩa là tối đa hai lần tổng cộng, không phải hai lần retry sau lần đầu.

## 13. Retry amplification và thundering herd

Giả sử:

```text
Orders API instances = 20
Each instance receives 1000 protected requests/second
No cache, each request introspects once:
  AS receives ~20,000 introspection calls/second

If 3 attempts per request during outage:
  AS may see up to ~60,000 calls/second
```

Các con số chỉ minh họa phép nhân, không phải số đo hệ thống thật.

Test load cần đếm **logical requests**, **actual AS attempts** và **retry ratio**:

```text
retry_amplification =
  total_actual_introspection_attempts /
  total_logical_introspection_operations
```

Cách giảm:

- Retry ≤ budget, chỉ với lỗi tạm thời.
- Exponential backoff + jitter có giới hạn.
- Circuit breaker chuyển OPEN khi AS lỗi/sụt chất lượng.
- Bulkhead giới hạn active calls, queue bounded hoặc queue=0.
- Cache hợp lệ và single-flight cho cùng key (nếu policy cho phép).
- Rate limit tại RS, không đẩy hết overload sang AS.
- Capacity planning giữa số RS replicas và AS throughput.

**Đừng dùng synchronized global lock** quanh mọi token để chống stampede; nó có thể biến một token chậm thành điểm nghẽn cho tất cả users.

## 14. Circuit breaker: trạng thái CLOSED, OPEN, HALF_OPEN

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call threshold
    OPEN --> HALF_OPEN: wait interval elapsed + probe permitted
    HALF_OPEN --> CLOSED: probes within success policy
    HALF_OPEN --> OPEN: failure threshold during probes
```

Định nghĩa:

- **CLOSED:** cho call đi qua và ghi nhận kết quả.
- **OPEN:** từ chối gọi AS trực tiếp, bảo vệ dependency và tài nguyên RS.
- **HALF_OPEN:** thử một số call được giới hạn để kiểm AS đã phục hồi.

Một breaker **không xác thực token**. Khi OPEN, nó phải trả lỗi không thể xác minh hoặc dùng cache đã được kiểm và **còn hạn theo policy**, không trả principal mặc định.

Test phải kiểm cả **mở** và **đóng lại**, không chỉ “bật breaker khi lỗi”. Nếu breaker kẹt OPEN mãi, hệ thống không tự phục hồi dù AS đã lên.

## 15. Phân loại outcome của breaker đúng với bảo mật

Một bẫy lớn: Resilience4j CircuitBreaker mặc định có thể đếm nhiều exceptions như failure nếu không cấu hình.

Nếu một client liên tục gửi token không hợp lệ, delegate có thể ném `BadOpaqueTokenException`. Đó là **kết quả xác thực hợp lệ của AS**, không phải outage. Nếu breaker đếm là infrastructure failure, attacker có thể cố tình làm breaker OPEN — một dạng denial-of-service.

Chính sách đề xuất:

- **Không tăng AS failure rate** cho `active:false`/`BadOpaqueTokenException` đại diện token bị từ chối.
- **Không retry** outcome này.
- Đếm AS timeout/5xx/connection failure là lỗi dependency có thể dùng để mở breaker.
- AS 401 do RS credentials sai cần alert tức thì; có thể không retry, circuit breaker behavior theo runbook.
- Metadata wrong audience là **policy rejection**, không chứng minh AS unavailable.
- Không vì “ignore exception ở breaker” mà nuốt exception: request vẫn phải **bị từ chối**.

Nếu config Resilience4j dùng `ignoreExceptions(BadOpaqueTokenException.class)`, nó chỉ thay cách breaker **tính số liệu**, không biến exception thành successful Authentication.

Test ít nhất:

```text
100 invalid tokens, AS reachable:
  100 authentication rejections
  0 successful protected responses
  breaker does NOT open solely because tokens invalid

100 AS timeouts:
  bounded attempts
  breaker may open per thresholds
  0 successful responses for unverified tokens
```

## 16. Test circuit breaker qua Clock/Scheduler kiểm soát

Tránh:

```java
Thread.sleep(10000);
```

trong một bộ test unit. Có thể dùng:

- Clock/scheduler điều khiển được trong component tự viết.
- Resilience4j test hooks/state transition phù hợp version.
- Mocked state machine cho unit integration của decorator.
- Vài integration tests thật để xác minh time-based transition hoạt động.

Các ca:

| State | Input | Expected |
| --- | --- | --- |
| CLOSED | AS trả active true | Principal đúng, breaker không mở |
| CLOSED | AS trả inactive | Reject token, không tăng infra failures |
| CLOSED | AS timeout nhiều lần | OPEN khi đạt threshold/minimum calls |
| OPEN | Request token mới | Không gọi AS, fail closed hoặc cache fresh theo policy |
| OPEN | Token cached hết hạn | Không cho qua |
| HALF_OPEN | AS phục hồi | Giới hạn probes, có thể chuyển CLOSED |
| HALF_OPEN | AS vẫn lỗi | Quay OPEN |
| CLOSED sau recovery | Token revoked | AS active false, không tái dùng principal cũ |

**Không giả định ngưỡng sẽ kích hoạt sau đúng N exceptions** nếu breaker có sliding-window minimum-number-of-calls/failure-rate config khác. Test theo cấu hình đã khai báo.

## 17. Retry và circuit breaker đặt thứ tự thế nào?

Một chuỗi khả thi:

```text
Request
  -> auth cache lookup
  -> optional bulkhead
  -> circuit breaker
  -> retry (transient only)
  -> HTTP introspection transport
  -> semantic validation (active, audience, issuer)
```

Nhưng có hai lựa chọn thiết kế cần hiểu:

- **Breaker bọc cả logical retry operation:** một operation gồm nhiều attempts được tính là một outcome ở breaker.
- **Breaker bọc từng transport attempt:** breaker thấy mọi attempt, có thể mở nhanh hơn và phải có metrics/tuning khác.

Không có thứ tự duy nhất đúng cho mọi SLO, nhưng **test phải chốt một mô hình và đo actual attempts**. Nếu cả service proxy và app đều có retry, số lần gọi thực có thể nhân nhau.

Đừng bọc `BadOpaqueTokenException` vào `TransientException` rồi retry. Validation sau HTTP response phải phân biệt semantic rejection với transient outage trước khi quyết định.

## 18. Ví dụ Resilience4j: policy chỉ retry lỗi đã phân loại

Đây là code cấu trúc, với `TransientIntrospectionFailure` là **exception riêng của ứng dụng** chỉ được tạo khi HTTP adapter nhận sự cố có thể thử lại:

```java
import java.time.Duration;
import java.util.function.Supplier;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class ResilientIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector remote;
    private final Retry retry;
    private final CircuitBreaker breaker;

    ResilientIntrospector(OpaqueTokenIntrospector remote) {
        this.remote = remote;

        this.retry = Retry.of("oauth-introspection",
            RetryConfig.custom()
                .maxAttempts(2) // Bao gồm lần đầu.
                .waitDuration(Duration.ofMillis(75))
                .retryOnException(ex ->
                    ex instanceof TransientIntrospectionFailure)
                .build());

        this.breaker = CircuitBreaker.of("oauth-introspection",
            CircuitBreakerConfig.custom()
                .failureRateThreshold(50f)
                .minimumNumberOfCalls(10)
                .slidingWindowSize(20)
                .ignoreExceptions(BadOpaqueTokenException.class)
                .build());
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Supplier<OAuth2AuthenticatedPrincipal> logicalCall =
            () -> retry.executeSupplier(() -> remote.introspect(token));

        return breaker.executeSupplier(logicalCall);
    }
}

// Class do ứng dụng định nghĩa, chỉ dùng cho lỗi remote tạm thời.
final class TransientIntrospectionFailure extends RuntimeException {
    TransientIntrospectionFailure(String reason, Throwable cause) {
        super(reason, cause);
    }
}
```

**Lưu ý quan trọng:** đây là ví dụ cơ chế, **chưa phải cấu hình production**. Nó không tự thiết lập connect/read timeout, không giới hạn bulkhead, không enforce total deadline, không triển khai metrics/log sanitization và **không tự phân loại exception từ Spring HTTP client**. Tất cả phải được cung cấp/test ở các lớp khác.

`CircuitBreakerConfig` có thể cần `recordException`/`ignoreException` predicate tùy phiên bản và chính sách. Không dùng mặc định “mọi exception là AS failure” nếu invalid tokens có thể làm breaker mở. Trong demo, một số failure không thuộc `BadOpaqueTokenException` vẫn được breaker đếm; production nên định nghĩa classifier chính xác hơn.

## 19. Unit test retry: bắt buộc đếm actual attempts

Với một fake delegate có counter:

```java
AtomicInteger calls = new AtomicInteger();

OpaqueTokenIntrospector remote = token -> {
    int n = calls.incrementAndGet();

    if (n == 1) {
        throw new TransientIntrospectionFailure(
            "Simulated transient timeout", null
        );
    }

    return testPrincipal("orders-user-42", "SCOPE_orders:read");
};

var resilient = new ResilientIntrospector(remote);

OAuth2AuthenticatedPrincipal principal =
    resilient.introspect("test-token");

assertEquals("orders-user-42", principal.getName());
assertEquals(2, calls.get());
```

`testPrincipal` là helper fixture giả định; không phải API Spring. Test tương phản:

```java
AtomicInteger calls = new AtomicInteger();
OpaqueTokenIntrospector remote = token -> {
    calls.incrementAndGet();
    throw new BadOpaqueTokenException("Inactive test token");
};

var resilient = new ResilientIntrospector(remote);

assertThrows(BadOpaqueTokenException.class,
    () -> resilient.introspect("revoked-token"));

assertEquals(1, calls.get()); // Không retry inactive token.
```

Ngoài kiểm số lần gọi, cần assert **không có authorities/principal thành công** sau lỗi. Không sử dụng token production trong test.

## 20. Tại sao exception classifier phải được kiểm riêng?

Một class `TransientIntrospectionFailure` chỉ hữu ích nếu HTTP adapter phân loại đúng:

```text
HTTP 200 active=false
  -> BadOpaqueTokenException
  -> no retry, count auth rejection

AS 503 / connect timeout
  -> TransientIntrospectionFailure
  -> bounded retry, count AS failure

AS 401 invalid RS credential
  -> InfrastructureConfigurationFailure
  -> no retry with same credentials, alert

TLS certificate mismatch
  -> TrustConfigurationFailure
  -> no unsafe retry/SSL bypass

HTTP 200 malformed JSON
  -> ProtocolFailure
  -> fail closed, alert contract drift
```

Những exception names ở đây ngoài `BadOpaqueTokenException` là **loại do ứng dụng định nghĩa trong thiết kế**, không phải các class sẵn có của Spring Security.

Nếu delegate `SpringOpaqueTokenIntrospector` hoặc `RestClientOpaqueTokenIntrospector` ném exception có cấu trúc khác nhau theo version, không nên ép mọi `OAuth2IntrospectionException` thành “retryable 503”. Phải có unit/HTTP contract tests cho từng status và root cause.

## 21. Bulkhead: bảo vệ thread pool và connection pool

Bulkhead giới hạn số request introspection được chạy đồng thời, không để AS chậm giữ toàn bộ threads của RS.

Ví dụ giới hạn:

```text
max concurrent introspection calls = 40
max waiting calls = 20
max wait for slot = 30ms
otherwise shed load / fail closed
```

Đây là **giá trị minh họa**.

Test cần tạo nhiều requests đồng thời hơn capacity rồi assert:

- Số in-flight calls ≤ cấu hình.
- Queue không tăng vô hạn.
- Request bị từ chối bởi bulkhead không thành authenticated principal.
- Hệ thống không deadlock khi slot được giải phóng.
- Bulkhead không giữ token raw trong queue logs.
- Bộ nhớ, threads và connection pools trở lại trạng thái bình thường sau fault.
- Nếu có traffic từ nhiều tenants, một tenant không chiếm toàn bộ capacity quá lâu.

**Circuit breaker và bulkhead khác nhau:** breaker quyết định có gọi dependency dựa lịch sử thất bại; bulkhead giới hạn mức đồng thời. Breaker CLOSED không đồng nghĩa AS có đủ connections.

## 22. Rate limiting và load shedding cho điểm nóng introspection

Khi AS đã quá tải, RS nên giảm số lời gọi mới thay vì đẩy toàn bộ request vào dependency.

Test với 429:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
```

Các câu hỏi phải trả lời:

- RS có hiểu `Retry-After` nếu contract dùng không?
- Nếu retry sau 2 giây nhưng API request chỉ có 300ms deadline, RS có **từ chối có kiểm soát** thay vì giữ request?
- Có jitter để hàng nghìn RS replicas không cùng retry tại một thời điểm?
- Một tenant có thể tạo lũ invalid tokens để chiếm tất cả introspection quota không?
- Retry count có bị nhân bởi proxy/SDK/service mesh?
- Khi limiter từ chối, security có **fail closed** không?

`429` không làm token inactive; đó là tín hiệu quota/capacity. Không biến nó thành `200 active:true` hoặc áp một fallback cho mọi token.

## 23. Cache: khi nào là resilience, khi nào là rủi ro?

RFC 7662 cho phép RS cache introspection response để cải thiện hiệu năng/giảm tải, nhưng trạng thái token có thể đổi khi AS revoke.

| Tình huống | Dùng cached principal? |
| --- | --- |
| Cache miss, AS active true | Sau xác minh và policy checks |
| Cache hit **còn hạn**, đúng issuer/RS/tenant/policy | Có thể, nếu đã phê duyệt TTL/revoke SLO |
| Cache hit đã hết TTL | **Không** |
| Token đã `exp` nhưng cache TTL chưa hết | **Không**, TTL phải bị chặn bởi `exp` |
| Cache hit từ issuer khác | **Không** |
| Cache hit Orders đem sang Billing | **Không** |
| Cache chứa scope cũ sau policy đổi | Invalidate/đánh version, không tự dùng |
| AS unavailable, cache miss | **Không** tạo principal |
| AS unavailable, cache còn hạn | Chỉ dùng nếu **explicit policy cho phép** |
| AS unavailable, cache expired | **Fail closed** |
| Cache đọc bị lỗi/corrupt | Fail closed, không giả định `active:true` |

**Resilience không được đồng nghĩa “stale-while-revalidate không thời hạn”.** Token revoked có thể được lợi dụng trong cửa sổ cache còn active.

## 24. Cache fallback test với đồng hồ giả

Dùng `Clock` điều khiển được thay vì `Thread.sleep`:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2030-01-01T10:00:00Z"),
    ZoneOffset.UTC
);
```

Mô hình test:

```text
T0:  AS active=true, exp=T0+60s.
     RS cache ttl=5s.

T0+1s: AS outage.
         cache hit T còn hạn, policy cho phép -> có thể accept.

T0+5s: cache hết hạn.
         AS vẫn outage -> reject; no authenticated principal.

T0+6s: AS phục hồi, T revoked.
         introspection active=false -> reject.

T0+7s: Client dùng token mới T2.
         AS active=true, correct scope/aud -> accept if authorized.
```

Test phải đếm delegate calls và xác minh không có fallback tự động dùng expired `active:true`. Đừng lấy `expiresAt` từ token text do client điều khiển; metadata expiry phải được AS xác nhận.

Nếu AS không trả `exp`, cache TTL vẫn cần giới hạn explicit; không tự gán “never expires”.

## 25. Revocation visibility SLO là một phần bài resilience

Opaque access token có thể bị AS thu hồi trước `exp`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders RS
    participant K as Introspection Cache
    participant AS as Authorization Server

    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>K: Cache T (TTL bounded)
    AS->>AS: Revoke T
    C->>RS: Bearer T after revoke
    RS->>K: Lookup
    K-->>RS: active=true if stale entry still valid
    Note over RS,AS: Visibility lag must fit revocation SLO
    RS->>AS: Re-introspect on expiry/invalidation
    AS-->>RS: active=false
    RS-->>C: Deny
```

Test cần phân biệt:

- **Tác dụng revoke ở AS:** AS lưu `revoked` và trả `active:false`.
- **Tác dụng revoke tại RS:** phụ thuộc thời gian cache/invalidation và replica.
- **Request đang chạy:** đã qua authentication trước lúc revoke có thể tiếp tục theo policy/transaction; không phải mọi request được hủy tức thì.

Với endpoint rủi ro cao (chuyển tiền, xóa dữ liệu), có thể không dùng cached positive result, hoặc áp bước xác nhận quyền bổ sung. Cần thể hiện khác biệt đó trong policy và test; không dùng một TTL dài mặc định cho mọi API.

## 26. Positive cache, negative cache và token chưa tới `nbf`

Negative caching `active:false` có thể giảm tải với token rác, nhưng cũng có bẫy:

- AS có thể trả false vì token chưa tới `nbf`.
- AS replication có thể chưa thấy token vừa phát hành.
- Một RS caller có thể không được phép xem token tại thời điểm hiện tại.
- Sau sửa cấu hình/scope, trạng thái hiển thị có thể thay đổi.
- Negative cache của issuer/tenant này không được tái sử dụng cho caller khác.

Test:

```text
At T0: token is inactive/not visible.
At T0+1s: token becomes active under AS contract.
If negative cache TTL=60s:
  RS could deny legitimate token for 59s longer.
```

Đây có thể là acceptable hoặc không tùy contract, nhưng phải **được quyết định và đo**, không suy mọi `active:false` đều vĩnh viễn.

Không dùng negative-cache “sai token” như bằng chứng để cấp quyền khi không thể liên lạc AS. Negative cache chỉ có thể **từ chối**, không cấp quyền.

## 27. Cache isolation và token privacy

Một key sai:

```text
cache[raw_token] = principal_for_orders_rs
```

Rủi ro:

- Raw token lộ qua key dumps, instrumentation, metrics hoặc logs.
- Billing RS dùng lại principal/metadata của Orders.
- Tenant A/B chia sẻ một key nhưng AS projection khác nhau.
- Policy audience/scope thay đổi mà cached entry không bị invalidate.

Key tham khảo:

```text
issuer_id | resource_server_id | trusted_tenant_id | policy_version
    | HMAC-SHA256(K_cache, raw_access_token)
```

HMAC key phải được giữ bí mật, có rotation/retention policy. Không dùng hash/fingerprint làm high-cardinality metric label.

Test phải chứng minh RS/tenant khác **không hit** entry của context trước, kể cả khi raw token chuỗi giống nhau. Nếu AS per-RS trả privacy projection khác, cache isolation là **yêu cầu bảo mật**, không chỉ tối ưu kiến trúc.

## 28. Kỹ thuật single-flight chống cache stampede

Khi hàng trăm requests cùng dùng T, cache miss có thể tạo nhiều calls đến AS.

**Single-flight** là gộp các request cùng cache key trong cùng thời điểm thành một phép introspection đang chạy.

Mô hình:

```text
100 concurrent requests for token T
   -> first request acquires per-key flight
   -> delegate.introspect(T) once
   -> other requests await same result within bounded deadline
   -> all see same active/invalid/unavailable outcome
```

Test:

- 100 requests cùng token → delegate calls giảm theo policy.
- Hai token khác nhau → không bị lock chung toàn cục.
- Kết quả active:false → mọi waiter nhận failure, không có principal giả.
- Kết quả timeout → mọi waiter không bị treo mãi; flight được dọn.
- Một waiter hủy request không làm hỏng tất cả requests khác nếu design không yêu cầu.
- Không giữ raw token trong static maps/lifecycle quá lâu.
- Miss sau revoke phải đi tới AS/cached invalidation đúng.
- Shared cache qua nhiều replicas có thể vẫn stampede; in-JVM single-flight không đủ để giải quyết cả cluster.

**Đừng dùng một mutex toàn hệ thống** chỉ để giảm introspection traffic: nó tạo head-of-line blocking cho mọi users.

## 29. HTTP stub AS: kiểm wire contract thực sự

Dùng **WireMock**, **MockWebServer** hoặc tương đương để RS gọi một AS giả trong test environment.

Với Spring Security Servlet, nên dùng `SpringOpaqueTokenIntrospector` hoặc `RestClientOpaqueTokenIntrospector` phù hợp BOM, và một endpoint local:

```http
POST /oauth/introspect HTTP/1.1
Host: 127.0.0.1:<test-port>
Authorization: Basic <test-only-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=token-orders-read
```

Test phải verify:

- `POST` chứ không tự chuyển token vào query URL.
- `Content-Type` form-urlencoded.
- Credential AS caller do RS dùng, không phải user Bearer token.
- Token trong body được encode đúng.
- Timeout/HTTP error thực sự đi qua **HTTP client production dùng**.
- Không log `Authorization`/body nhạy cảm.
- Khi AS response `active:false`, không tạo Authentication.
- Khi AS 503, retry policy được áp đúng số lần.

**HTTP loopback không có TLS có thể chấp nhận cho test cô lập**; staging/prod phải kiểm TLS/hostname/trust riêng.

## 30. Ví dụ WireMock test `active:false` không retry

Pseudo-test dùng WireMock 3/JUnit 5 và API phù hợp dự án:

```java
@Test
void inactiveTokenIsNotRetried() {
    as.stubFor(post(urlEqualTo("/oauth/introspect"))
        .withRequestBody(containing("token=revoked-token"))
        .willReturn(okJson("{\"active\":false}")));

    assertThrows(BadOpaqueTokenException.class,
        () -> introspector.introspect("revoked-token"));

    as.verify(1,
        postRequestedFor(urlEqualTo("/oauth/introspect"))
            .withRequestBody(containing("token=revoked-token")));
}
```

Các biến `as` và `introspector` là test fixture đã được cấu hình: `as` là `WireMockServer` trên random local port, `introspector` là production-like HTTP delegate + resilience wrapper.

Lưu ý:

- Kiểm exception type cụ thể có thể cần điều chỉnh theo Spring Security version/adapter.
- Quan trọng là **không có principal** và **chỉ một attempt** đối với inactive token.
- `BadOpaqueTokenException` bị đưa vào breaker ignore set không có nghĩa request được phép.
- Không cần dùng raw production token để test.

Nếu test chỉ dùng `when(mock.introspect(...)).thenThrow(...)`, nó không chứng minh wire parser `active:false` hoạt động. Nên có cả unit và HTTP contract test.

## 31. Ví dụ WireMock với AS 503 rồi hồi phục

AS stub có thể mô phỏng:

```text
Attempt 1 -> HTTP 503
Attempt 2 -> HTTP 200 {"active":true,"scope":"orders:read",...}
```

Test assertions:

1. Retry chỉ xảy ra nếu classifier coi 503 là transient.
2. Tổng attempts không vượt `maxAttempts`.
3. Backoff/deadline cho phép attempt thứ hai.
4. Khi nhận `active:true`, vẫn kiểm issuer/audience/scope/tenant.
5. Nếu AS tiếp tục 503, **không** có principal sau exhaustion.
6. Retry loop không log T hoặc credentials.
7. Circuit breaker counters theo logical operation/attempt model đã chọn.

WireMock Scenarios hoặc một fake response sequence đều được. Test cần tự động reset scenario/count giữa test cases, không dựa vào thứ tự chạy của JUnit.

**Đừng viết test “eventually 200” rồi bỏ qua số attempts.** Một implementation retry vô hạn cũng có thể pass khi AS trả 200 sau vài lần và vẫn nguy hiểm trong production outage.

## 32. HTTP faults: delay, reset, truncation và slow body

Một HTTP 503 tức thì khác rất xa với socket bị treo. Khi test layer HTTP:

| Fault | Cách mô phỏng | Cần đo |
| --- | --- | --- |
| Response header delay | HTTP stub delayed response | Read/total timeout |
| Fixed 503 | HTTP stub status | Retry classifier, breaker |
| Empty response | Stub reset/EOF | Parser/connection failure |
| Body truncation | Close after partial JSON | Fail closed |
| Malformed JSON | Trả `{"active":` | Reject, no principal |
| Slow streaming body | Chunked delay | Total deadline |
| Connection refused | Port không có server | Connect failure |
| Half-open connection | Fault proxy | Cancellation/deadline |
| TLS mismatch | Test HTTPS endpoint wrong cert | Trust validation, no bypass |
| Redirect 302 | Stub redirect to different host | Không forward token/secret |

Trong WireMock có nhiều cách đưa delay/fault; cần kiểm API của phiên bản test dependency. **Không khẳng định một stub đơn giản có thể mô phỏng chính xác TCP SYN drop, TLS handshake stall hoặc DNS split** — dùng network fault proxy phù hợp cho các trường hợp đó.

## 33. MockMvc kiểm toàn bộ Bearer authentication pipeline

Unit test `OpaqueTokenIntrospector` không chứng minh Spring Security filter chain đã dùng đúng bean.

Với Spring MVC:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersResilienceIT {

    @Autowired
    MockMvc mvc;

    @Test
    void unavailableIntrospectionNeverOpensProtectedEndpoint()
            throws Exception {

        // Test AS stub trả 503/timeout.
        // Bean introspector thật phải trỏ vào AS stub.

        mvc.perform(get("/api/orders/A-101")
                .header("Authorization", "Bearer test-token"))
            .andExpect(result -> {
                int status = result.getResponse().getStatus();
                assertTrue(status >= 400);
            });

        // Bổ sung assert không có protected payload/DB side effect.
        // Verify AS stub ghi đúng attempts trong retry budget.
    }
}
```

**Ví dụ chỉ là skeleton**, cần test AS server, controller, fixture và policy error handler thật. Assertion `status >= 400` chưa đủ nếu app trả `404` do sai route; phải thêm checks xác minh request đi qua introspector và kiểm protected data.

Không dùng `.with(opaqueToken())` cho test remote outage: helper đó tạo Authentication giả và **bỏ qua HTTP introspection**. Nên có một test riêng với Bearer header thật và mock/stub AS.

## 34. Mocking đúng ranh giới để test không “xanh giả”

| Test setup | Kiểm được | Không kiểm được |
| --- | --- | --- |
| `opaqueToken()` Spring Security Test | HTTP/method authorization sau khi Authentication có sẵn | AS resilience, HTTP token validation |
| `@MockitoBean OpaqueTokenIntrospector` | Filter/provider gọi đúng bean, lỗi propagation | Actual HTTP requests, parser, TLS |
| Decorator + fake delegate | Retry/breaker/cache policy | HTTP status-to-exception classifier thực |
| Real introspector + WireMock | HTTP form/auth, active/status errors | AS thật, distributed network/caches |
| Real AS staging + network proxy | TLS/registration/outage/revoke, load behavior | Mọi production failure nếu môi trường không tương đương |

Với `@MockitoBean` của Spring Framework 6.2+ (hoặc `@MockBean` ở Boot release cũ), cần `verify(introspector).introspect(T)` để biết mock được dùng thật. Nếu request trả 200 mà mock không được gọi, có thể có một chain/bean khác hoặc endpoint `permitAll`.

Từ Spring Security 7.1, tài liệu cũng giới thiệu `RestClientOpaqueTokenIntrospector`; ở các phiên bản khác có `SpringOpaqueTokenIntrospector`. **Chọn HTTP delegate theo Spring Security BOM thực tế**, không copy constructor/builder của release khác.

## 35. Bảo vệ HTTP 401 và 403 trong degradation

Resilience tests nên phân biệt **authentication** với **authorization**.

| Tình huống | Kết quả |
| --- | --- |
| Không có Bearer token, endpoint cần auth | Thường 401 |
| AS trả `active:false` | Thường 401 invalid token |
| Token active, chỉ `orders:read` gọi POST cần `orders:write` | Thường 403 insufficient_scope |
| Token active, đúng scope, sai owner/tenant | 403 hoặc 404 theo policy |
| AS 503/timeout | No protected data; status tùy mapping |
| Circuit OPEN, token chưa kiểm | No protected data; status tùy mapping |
| Cache hit còn hạn theo policy, đúng scope/tenant | Có thể tiếp tục authorization |
| Cached principal active nhưng request sai owner | Phải 403/404 dù cache hit |

Một lỗi thường gặp: fallback principal có `SCOPE_read` khi AS down. Điều đó vẫn cấp quyền đọc trái phép. **Không tạo scope nào khi token chưa được xác minh**, kể cả scope chỉ đọc.

## 36. Capacity test: QPS, concurrency, Little's Law

Một quan hệ hữu ích trong trạng thái ổn định:

\[
L \approx \lambda W
\]

Trong đó:

- \(L\): số calls introspection đồng thời trung bình.
- \(\lambda\): số lời gọi mỗi giây.
- \(W\): thời gian mỗi lời gọi tính bằng giây.

Ví dụ:

```text
Introspection throughput: 1,000 calls/s
Mean latency: 0.1s
Estimated concurrent in-flight: ~100

If AS slows to 1s:
Estimated in-flight: ~1,000 (10x)
```

Đây là phép tính capacity xấp xỉ theo Little's Law, **không phải dự báo chính xác** cho bursty traffic, queue overflow và retry.

Test load cần đo:

- AS attempts/s và logical API requests/s.
- In-flight introspections.
- Connection pool active/idle/pending.
- Thread pool saturation và rejected tasks.
- Queue length và time in queue.
- Introspection latency p50/p95/p99.
- API latency và protected response error rate.
- Retry amplification.
- Cache hit/miss/stale window.
- Recovery time sau khi dependency khỏe lại.

**Nếu latency AS tăng 10 lần, cùng throughput có thể cần 10 lần concurrency**; bulkhead/limiter phải chặn tăng trưởng vô giới hạn thay vì chờ JVM cạn threads.

## 37. Soak test và leak sau fault

Một test 30 giây có thể không phát hiện leak connection/heap/thread. Soak test dài hơn dưới workload hợp pháp có thể tìm:

- HTTP client không close response body/socket sau timeout.
- Bulkhead permit không được release khi exception.
- Circuit breaker transitions làm mất requests hoặc deadlock.
- Cache giữ token/claims lâu hơn TTL.
- Single-flight entries không được xóa sau timeout/cancel.
- Executor queues phình theo thời gian.
- Micrometer metrics high cardinality theo token/sub.
- Error logs chứa raw HTTP form body mỗi lần fault.
- Retry scheduler giữ futures sau request đã bị hủy.

**Không dùng token thật hoặc user PII** trong load/soak environments. Nếu test AS staging, dùng credential, tenant và dữ liệu giả được phê duyệt, tránh phát sinh chi phí hoặc ảnh hưởng người dùng thật.

## 38. Chaos testing: không chỉ gọi AS giả 500

Fault injection có thể thực hiện bằng **Toxiproxy**, service mesh fault rules, network emulator hoặc AS staging test controls.

Các kịch bản:

1. Đứt kết nối RS → AS hoàn toàn.
2. AS trả timeout ngẫu nhiên 10–30% requests.
3. AS tăng latency p99 gấp 10 lần.
4. AS trả 429/503 từng đợt.
5. DNS đổi địa chỉ hoặc resolver trả sai.
6. TLS certificate rotation sai chain/hostname.
7. Một AS replica trả `active:false` nhưng replica khác trả trạng thái cũ.
8. Cache tier unavailable trong khi AS khỏe.
9. Một tenant gửi lượng token invalid lớn.
10. RS rolling restart trong lúc AS outage.
11. RS deploy mới với retry config khác version cũ.
12. AS credential rotation giữa nhiều RS replicas.

Mỗi thử nghiệm cần có **fault start/end**, workload, expected security outcomes, SLO, metrics và recovery assertions. Chaos test không được chạy tùy tiện trên production nếu không có phê duyệt, blast-radius control và rollback.

## 39. Fault injection và kết luận đúng từ phép đo

Một test “AS outage nhưng API vẫn 200” **không nhất thiết là sai** nếu token đã được introspect thành công trước đó và cache **còn trong TTL được phép**. Ngược lại, “AS outage nhưng API trả 401” cũng chưa chắc là test đúng nếu implementation chỉ gán nhầm AS lỗi thành user token invalid.

Cần chứng minh:

```text
Which token?
  newly presented or previously verified?

Was cache entry valid?
  expiry? policy version? issuer/RS/tenant?

Which AS error?
  active:false or network/credential failure?

Was authorization evaluated?
  scope, audience, owner/tenant?

What was returned?
  protected data? status? error category?

How many actual AS calls?
  retries/attempts/queued calls?
```

**Một test resilience tốt giải thích lý do của outcome, không chỉ chấp nhận một status HTTP bất kỳ.**

## 40. Multi-region và failover giữa Authorization Servers

Hệ thống có thể có AS active-active hoặc nhiều replicas. Nhưng:

```text
auth-us.example.com
auth-eu.example.com
```

không có nghĩa mọi replica có thể thay nhau xác minh mọi token với trạng thái tức thì.

Trước khi failover, cần contract:

- Hai endpoints cùng **logical issuer/trust domain**?
- Caller credential của RS có quyền ở cả hai?
- Token state và revocation được replicate trong thời gian nào?
- Replicas có trả cùng audience/scope/tenant projection?
- TLS trust và routing đã được cấu hình trước, không lấy từ user token?
- Cache/AS failover có làm stale active kéo dài không?
- Failover có gửi raw token sang một origin chưa được phê duyệt không?

Test kịch bản **revoked token chỉ có ở replica A, replica B chưa đồng bộ**. Nếu failover sang B trả active, đó là **revocation consistency risk**, không chỉ một networking success.

**Không “thử AS nào trả active trước thì dùng”** với các issuers không liên quan; đó là token leakage, token confusion và có thể thành confused-deputy vulnerability.

## 41. Secret rotation của Resource Server introspection client

AS xác thực RS bằng client secret, private key, mTLS certificate hoặc cơ chế khác. Credential hết hạn/rotate có thể khiến AS trả 401.

Test:

- Credential mới được deploy và có quyền introspect token.
- Credential cũ bị thu hồi theo cửa sổ transition đã định.
- Các RS replicas không kéo dài dùng secret cũ ngoài rollout policy.
- AS 401 không bị retry vô hạn với cùng secret.
- Không log raw Basic header, secret hoặc private key.
- Cơ chế refresh config/secret được test; restart/rollout đúng khi cần.
- Readiness/alert phát hiện caller auth failure nhưng không đưa AS credential vào health response.
- Khi AS credentials sai, RS không chấp nhận bearer tokens để “giảm downtime”.

Phân biệt **RS client secret** với **access token T** của OAuth client: hai credential có lifecycle khác nhau. Nếu bearer T hết hạn, client có thể xin token mới; nếu RS secret sai, người dùng tự refresh token **không sửa được** lỗi.

## 42. TLS và redirect tests có liên quan trực tiếp tới token leakage

Introspection request gửi **hai bí mật** tới AS: raw user access token trong body và credential RS trong authentication header.

Nên kiểm:

- TLS certificate chain và hostname verification.
- Không bật global `trustAllCertificates` chỉ để dev test pass.
- Chỉ loopback test mới dùng HTTP theo ngoại lệ cô lập.
- Outbound HTTP client không follow redirect sang origin khác với token/secret.
- Proxy/service mesh không log `Authorization` hay form body.
- Không ghi access token vào URL query string.
- DNS/egress allowlist trỏ đúng AS.
- Khi alternate endpoint down, không đổi sang một origin attacker kiểm soát.
- Khi connection pool retry, credentials không bị giữ trong error payload.

Một lỗi failover có thể nguy hiểm hơn outage thuần túy nếu nó **rò credential**. Vì vậy test resilience cần bao gồm security/privacy assertions.

## 43. Observability: metric nào đáng đo?

Ví dụ metric taxonomy do ứng dụng tự thiết kế:

```text
oauth_introspection_requests_total{outcome="active"}
oauth_introspection_requests_total{outcome="inactive"}
oauth_introspection_requests_total{outcome="as_auth_failure"}
oauth_introspection_requests_total{outcome="timeout"}
oauth_introspection_requests_total{outcome="http_5xx"}
oauth_introspection_attempts_total{reason="retry"}
oauth_introspection_breaker_state{state="open"}
oauth_introspection_bulkhead_inflight
oauth_introspection_bulkhead_rejected_total
oauth_introspection_cache_requests_total{result="hit"}
oauth_introspection_cache_requests_total{result="miss"}
oauth_introspection_duration_seconds_bucket
oauth_revocation_visibility_lag_seconds
```

Đây là **ví dụ đặt tên metrics**, không khẳng định Spring tự phát toàn bộ.

Các số đo đáng alert:

- Introspection success/latency thay đổi đáng kể.
- AS 401 caller credential spike sau rotation.
- AS 429/503 spike.
- Circuit breaker OPEN kéo dài.
- Bulkhead rejections cao.
- Retry amplification tăng.
- Cache hit bất thường hoặc TTL vượt policy.
- Revocation stale window vượt SLO.
- Tỷ lệ API được phép sau AS outage khi không có cache hợp lệ **phải bằng 0**.

Không gắn raw token, `sub`, email hay AS client secret làm metric labels; cardinality cao và privacy leakage có thể làm hệ thống observability trở thành sự cố thứ hai.

## 44. Logging, tracing và status mapping không rò dữ liệu

Log nên chứa sự kiện rút gọn:

```json
{
  "event": "oauth_introspection_failure",
  "service": "orders-api",
  "result_category": "dependency_timeout",
  "introspection_attempts": 2,
  "elapsed_ms": 288,
  "breaker_state": "closed",
  "request_correlation_id": "req-7a3c"
}
```

Không nên chứa:

```text
Authorization: Bearer <raw token>
Authorization: Basic <RS secret>
token=<form token>
principal.getAttributes() full map
introspection HTTP response with PII
```

Traces có thể ghi latency của AS client span, nhưng **không** đưa raw token thành span attribute hoặc URL query. Nếu cần correlation giữa request và introspection, dùng correlation ID ngẫu nhiên hoặc HMAC fingerprint được kiểm soát, với retention và RBAC thích hợp.

HTTP public error nên có thông tin vừa đủ để client xử lý, còn loại lỗi `timeout`/`as_auth_failure`/`inactive` nên rõ trong telemetry nội bộ.

## 45. Kiểm quyền sau khi resilience layer trả principal

Ngay cả khi custom cache/retry/breaker trả `OAuth2AuthenticatedPrincipal` hợp lệ, authorization vẫn phải chạy:

```text
Opaque T -> active=true (remote or permitted fresh cache)
  -> issuer/audience validated
  -> scope: orders:read
  -> principal: alice tenant-A
  -> GET /api/orders/A-101
  -> owner/tenant ACL check
  -> business data access
```

Không được dùng cached principal để bỏ qua kiểm owner/tenant. Trong thời gian AS outage, business entitlements có thể đã thay đổi; nếu quyền nghiệp vụ được kiểm ở database thì phải tiếp tục dùng dữ liệu/tính nhất quán phù hợp.

Một API nhận token active của Billing không được truy cập Orders chỉ vì cache còn hit. Audience isolation vẫn là điều kiện bắt buộc.

**Authentication resilience không phải authorization shortcut.**

## 46. WebFlux và reactive timeout/cancellation khác Servlet

Spring Security có hai stacks:

| Servlet/MVC | WebFlux/Reactive |
| --- | --- |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSecurity` | `ServerHttpSecurity` |
| Blocking HTTP client | Reactive `WebClient`/connector |
| `MockMvc` | `WebTestClient` |
| Thread pool saturation | Event loop/non-blocking backpressure, connection pool saturation |

Reactive resilience cần test:

- `Mono.timeout(...)` theo deadline phù hợp.
- Cancellation cleanup và không reuse future/connection sai.
- Bounded retryWhen/backoff/jitter cho transient failures.
- Circuit breaker reactive adapter theo version.
- `onErrorResume` không biến timeout thành principal active.
- Không block event loop bằng blocking introspector/HTTP client.
- Reactor security context không leak giữa subscribers.

Ví dụ **anti-pattern**:

```java
onErrorResume(error -> Mono.just(
    authenticatedPrincipalForAnyToken()
))
```

Tương tự Servlet fail-open, đây là security bypass. Cần `Mono.error` hoặc cache còn hợp lệ theo policy, không tạo principal.

## 47. Ma trận kiểm thử resilience cho opaque-token introspection

| # | Fault/điều kiện | Assertion bắt buộc |
| --- | --- | --- |
| 1 | AS `200 active:true` đúng metadata | Principal đúng, quyền vẫn được kiểm |
| 2 | AS `200 active:false` | Reject, không retry |
| 3 | AS `200 {"active":"true"}` | Reject malformed |
| 4 | AS `200 {}` | Không tạo principal |
| 5 | AS 401 RS credential | Alert caller auth failure, không retry mù quáng |
| 6 | AS 403 RS caller | Không fail open |
| 7 | AS 429 với Retry-After dài hơn deadline | Không giữ request vượt budget |
| 8 | AS 429 retry ngắn trong budget | Số attempts hữu hạn |
| 9 | AS 500 | Không fail open |
| 10 | AS 503 rồi 200 | Retry có kiểm soát, metadata đủ điều kiện |
| 11 | AS 503 liên tục | Breaker/timeout bounded, deny |
| 12 | Connect refused | Bounded failure |
| 13 | TCP connect blackhole | Connect timeout |
| 14 | DNS NXDOMAIN | Bounded failure, không route AS khác bừa bãi |
| 15 | TLS cert expired | Reject trust, không trust-all |
| 16 | TLS hostname mismatch | Reject trust |
| 17 | TLS handshake stall | Bounded deadline |
| 18 | Slow response headers | Read timeout |
| 19 | Slow response body | Total deadline |
| 20 | Partial JSON/connection reset | No principal |
| 21 | HTTP redirect to other origin | Không forward token/secret |
| 22 | Retry trên `active:false` | **0** extra attempts |
| 23 | Retry trên wrong audience | **0** extra attempts |
| 24 | Retry trên transient timeout | ≤ max attempts |
| 25 | Retry amplification during outage | Trong AS capacity budget |
| 26 | Circuit CLOSED, healthy AS | Normal |
| 27 | Circuit CLOSED, many timeouts | Opens per configured thresholds |
| 28 | Circuit OPEN, new unverified T | Fail closed, no remote call |
| 29 | Circuit OPEN, fresh cached T | Chỉ policy-approved cache |
| 30 | Circuit OPEN, expired cache T | Reject |
| 31 | Circuit HALF_OPEN, AS healthy | Bounded probes, closes |
| 32 | Circuit HALF_OPEN, AS still broken | Re-opens |
| 33 | Many invalid tokens | Không mở breaker chỉ do invalid token |
| 34 | Bulkhead concurrency > configured | Shed, no unbounded queue |
| 35 | Bulkhead calls finish/error | Permits released |
| 36 | Connection pool exhausted | Bounded acquire wait |
| 37 | 100 concurrent same-token cache miss | No unlimited stampede |
| 38 | 100 concurrent different tokens | No global lock bottleneck |
| 39 | Positive cache before expiry | Có thể hit theo policy |
| 40 | Positive cache after expiry | Reject/refetch |
| 41 | Cache hit after revoked but within TTL | Stale window nằm trong SLO |
| 42 | Cache after revocation notification | Invalidate |
| 43 | AS down and cache expired | Fail closed |
| 44 | Negative cached token becoming active | Theo negative-cache policy |
| 45 | Cache cross issuer | Không dùng lẫn |
| 46 | Cache cross Resource Server | Không dùng lẫn |
| 47 | Cache cross tenant | Không dùng lẫn |
| 48 | Scope changed on AS | Policy/cache invalidation đúng |
| 49 | Token `exp` earlier than cache TTL | TTL capped |
| 50 | Network fault during secret rotation | No credential disclosure, fail closed |
| 51 | Two AS replicas disagree on revoke | Visibility lag được phát hiện |
| 52 | Multi-region fallback | Only approved same trust domain |
| 53 | Multiple RS pods during AS outage | Bounded total AS attempts |
| 54 | Pod rolling restart during fault | No accept-all fallback |
| 55 | Wrong audience despite AS active | Reject |
| 56 | Missing required `sub`/tenant | Reject for user-only route |
| 57 | Token valid but scope missing | 403 when authorization requires scope |
| 58 | Scope valid but wrong owner | 403/404, no data leak |
| 59 | MockMvc only `opaqueToken()` | Không ghi nhãn remote resilience tested |
| 60 | MockMvc Bearer + AS stub | Filter/provider/introspector path used |
| 61 | Logs contain Authorization/raw token | Test fail/redaction |
| 62 | Metrics label contains token/sub | Test fail |
| 63 | Tracing spans store form body | Test fail |
| 64 | Soak test under intermittent 503 | No thread/socket/heap leaks |
| 65 | Reactive cancellation | No principal fallback/cancellation leak |
| 66 | AS recovers after sustained outage | Breaker recovers, legitimate requests work |
| 67 | AS 401 vs token inactive | Correct telemetry/error categories |
| 68 | Retry mesh + app both enabled | Combined attempts within global budget |

**Không cần mọi dự án chạy cả 68 test trên mỗi commit.** Một bộ tối thiểu trong CI nên có các case security và resilience chính, còn chaos/load/multi-region có thể chạy theo lịch hoặc trước release; tất cả đều phải có owner và tiêu chí PASS/FAIL.

## 48. Checklist production: kiểm thử trước khi release

### Failure classification và security

- [ ] AS `active:false` bị từ chối, không retry.
- [ ] AS caller 401/403, 429/5xx và timeout được phân loại đúng.
- [ ] Không có code path tạo principal khi token chưa xác minh.
- [ ] Wrong issuer/audience/tenant/scope bị từ chối theo contract.
- [ ] 401/403 ở RS phân biệt authentication và authorization; lỗi AS không bị gắn nhãn sai.
- [ ] RS credentials và raw tokens không xuất hiện trong logs/traces/query URLs.
- [ ] Token sender-constrained được kiểm proof/cert nếu ứng dụng hỗ trợ.

### Latency và capacity

- [ ] Connect, read, TLS/pool-acquire và total deadlines có giới hạn.
- [ ] Retry chỉ với transient errors và tính cả initial attempt.
- [ ] Backoff/jitter và retry budget được kiểm bằng AS attempt count.
- [ ] Circuit breaker tính AS failures, không bị invalid tokens mở sai.
- [ ] Breaker HALF_OPEN phục hồi khi AS khỏe.
- [ ] Bulkhead/connection pool/queue có capacity limit.
- [ ] AS 429 không gây synchronized retry storm.
- [ ] Load tests đo p95/p99, saturation, retry amplification, recovery.
- [ ] Không có resource leak sau timeout/cancellation.

### Cache, revocation và integrity

- [ ] Fresh cache chỉ dùng trong TTL/expiry/revoke SLO.
- [ ] Expired cache và AS outage luôn fail closed.
- [ ] Cache phân vùng issuer/RS/tenant/policy version.
- [ ] Không cache raw token hoặc full attributes thiếu policy.
- [ ] Negative cache không làm token hợp lệ bị chặn ngoài contract.
- [ ] Revocation propagation và split-brain AS replicas được kiểm.
- [ ] Single-flight không giữ stale principal/lock toàn cục.
- [ ] Mọi endpoint vẫn kiểm scope và owner/tenant sau authentication.

### Testing và operations

- [ ] Unit tests của classifier/retry/cache/breaker.
- [ ] HTTP stub tests cho `active:false`/503/429/timeout/malformed.
- [ ] MockMvc raw Bearer header kiểm filter/provider.
- [ ] Không nhầm `opaqueToken()` với test HTTP introspection.
- [ ] Staging chaos/AS outage load test có blast-radius guard.
- [ ] Credential rotation/recovery runbook được diễn tập.
- [ ] Metrics/alerts tách token invalid, dependency outage và policy deny.
- [ ] Product, security và SRE thống nhất chính sách degrade/cache cho API nhạy cảm.

## 49. Câu hỏi tự kiểm tra

**1. Resilience có nghĩa phải trả 200 khi AS không sẵn sàng không?**  
Không. Với authentication, phải bảo vệ dữ liệu và fail closed nếu không có kết quả tin cậy.

**2. AS trả HTTP 200 với `active:false` có cần retry không?**  
Không. Đây là kết quả hợp lệ của introspection cho token không usable.

**3. AS trả 401 vì credential RS sai có đồng nghĩa token người dùng revoked không?**  
Không. Đó là lỗi RS–AS caller authentication.

**4. Lỗi nào có thể được retry?**  
Chỉ lỗi tạm thời đã phân loại, ví dụ một số timeout/503, trong budget; không retry token inactive/wrong audience.

**5. `maxAttempts=2` của Resilience4j nghĩa là gì?**  
Tối đa hai attempts **tính cả lần đầu**.

**6. Vì sao chỉ có connect timeout chưa đủ?**  
DNS, TLS, pool queue, read delay, retry và backoff còn tiêu tốn thời gian; cần total deadline.

**7. Circuit breaker OPEN phải làm gì với token mới chưa xác minh?**  
Không gọi AS khi OPEN và không tạo principal; trả lỗi hoặc chỉ dùng cache còn hạn theo policy.

**8. Vì sao invalid tokens không nên được tính là AS failures?**  
AS vẫn hoạt động đúng; tính như infra errors có thể khiến attacker mở breaker bằng token rác.

**9. Bulkhead khác circuit breaker thế nào?**  
Bulkhead giới hạn calls đồng thời; breaker chặn calls dựa chất lượng/history dependency.

**10. AS timeout và stale cache còn TTL có thể cho phép dùng token không?**  
Chỉ nếu cache đã được xác minh trước và policy, expiry, issuer, RS, tenant, revoke SLA đều cho phép.

**11. Cache hết TTL nhưng AS down có thể dùng “tạm” một lúc nữa không?**  
Không nếu không có một chính sách riêng được phê duyệt; mặc định phải fail closed.

**12. Opaque token bị revoke thì RS nhận biết tức thì không?**  
Không chắc nếu RS có positive cache; cần đo revocation visibility lag.

**13. Negative cache có thể gây lỗi gì?**  
Chặn lâu một token sau đó trở thành active (ví dụ sau `nbf` hoặc khi AS replication bắt kịp).

**14. Single-flight có bảo đảm không có stampede ở multi-region không?**  
Không. Single-flight trong một JVM không tự gộp requests giữa các instances/regions.

**15. Vì sao cần kiểm HTTP POST body và Basic credential?**  
Để chứng minh introspector gọi đúng AS contract và không gửi secret/token qua URL/host khác.

**16. `opaqueToken()` trong MockMvc có test remote AS timeout không?**  
Không. Nó inject Authentication và bỏ qua introspection.

**17. AS replica B trả active trong khi replica A đã revoke, có an toàn không?**  
Không nhất thiết; đó là consistency risk phải giới hạn bằng revocation SLO và replication design.

**18. Vì sao nên đo retry amplification?**  
Để biết một request logic tạo bao nhiêu AS calls và ngăn retry storm khi AS yếu.

**19. Metric có nên gắn raw token hoặc `sub` làm label không?**  
Không. Có nguy cơ lộ credential/PII và high cardinality.

**20. Bằng chứng mạnh nhất của resilience trong opaque introspection là gì?**  
**Trong mọi lỗi dependency, hệ thống có latency/capacity bounded, phục hồi có kiểm soát và không bao giờ cấp Authentication thành công cho token không có bằng chứng hợp lệ đúng trust context.**

## 50. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, AS caller authentication, errors và caching tradeoffs.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, authorities, custom introspector, HTTP client.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface và success/error contract.
- [Spring Security — SpringOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): implementation HTTP ở các releases phù hợp.
- [Spring Security — RestClientOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/RestClientOpaqueTokenIntrospector.html): implementation dùng `RestClient`, có từ Spring Security 7.1.
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` giả lập principal, không gọi AS.
- [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` và WebFlux.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): env/secret/config data và property precedence.
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker): CLOSED/OPEN/HALF_OPEN, failure-rate, ignored exceptions.
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry): maxAttempts, backoff, retry predicates và exception policies.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead): capacity isolation.
- [Resilience4j — TimeLimiter](https://resilience4j.readme.io/docs/timeout): time limiting và asynchronous boundaries.
- [WireMock — Faults and Delays](https://wiremock.org/docs/simulating-faults/): HTTP delays, resets, malformed responses trong integration tests.
- [Toxiproxy — Network Fault Injection](https://github.com/Shopify/toxiproxy): kiểm lỗi mạng ở integration/staging.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): HTTP Bearer transport, 401/403 challenges.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): lifecycle và revocation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): audience, replay và token protection.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender binding khi token không chỉ là bearer.
- [RFC 8705 — OAuth mTLS](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS certificate-bound access tokens.
- [OWASP API Security 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/): authentication/authorization và resource exhaustion risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): credential redaction và privacy.

> **Ghi nhớ:** **Kiểm thử resilience của opaque token introspection phải đồng thời chứng minh an toàn và khả năng chịu lỗi.** AS trả `active:false` là **token bị từ chối**, không phải outage; AS 401 caller credential, timeout, 429/5xx là **dependency failures** phải phân loại đúng. Giới hạn connect/read/total deadlines, retry chỉ lỗi tạm thời, breaker không mở vì token rác, bulkhead/queue không quá tải, cache còn hạn và đúng issuer/RS/tenant mới có thể được sử dụng theo revocation SLO. Dùng unit/fake-clock, HTTP AS stub, MockMvc Bearer header, fault proxy, chaos/load/soak tests; kiểm actual attempts, protected data, side effects, metrics và recovery. **Khi không thể chứng minh token đang hợp lệ đúng trust context, Resource Server không được tạo principal có quyền — kể cả khi Authorization Server đang gặp sự cố.**
