# Throughput Resource Server với OAuth 2.0 opaque token: đo đúng, lập capacity và tối ưu an toàn

> **Chương:** Performance  
> **Bài học:** Throughput resource server  
> **Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` — hiểu opaque access token so với JWT, cách Resource Server xác minh token qua OAuth 2.0 introspection, kiểm scope/audience/thời hạn/thu hồi, caching và khả năng chịu lỗi.  
> **Mục tiêu:** Tự đo và giải thích được **sustainable throughput của Resource Server (RS)** khi xử lý Bearer opaque access token; thiết kế benchmark có ý nghĩa, tìm bottleneck trên CPU/JVM/HTTP pools/AS/DB và đưa ra quyết định tối ưu **không bỏ xác thực, không vi phạm audience/scope/tenant/ACL, không fail open khi AS lỗi**.

## 1. “Throughput Resource Server” là gì?

**Throughput** là số công việc Resource Server xử lý trong một đơn vị thời gian. Với REST API, thường đo bằng requests/second (RPS), nhưng định nghĩa phải rõ:

- **Offered load**: số requests/s mà hệ thống tạo tải thực sự *gửi vào*.
- **Received RPS**: số requests/s đi đến listener sau gateway/WAF/rate limit.
- **Completed RPS**: số responses/s RS trả trong khoảng đo, gồm 2xx/4xx/5xx.
- **Authorized successful RPS**: số operations được xác thực, ủy quyền và xử lý thành công theo hợp đồng API.
- **Useful business throughput**: số nghiệp vụ hoàn thành, ví dụ orders created/s, có thể khác RPS do retries, polling, caching, batch.
- **Sustainable throughput**: tải có thể duy trì sau warm-up **mà không để latency, lỗi, queue và tài nguyên tăng không kiểm soát**.

Một API trả `401` cho 100.000 tokens rác mỗi giây có thể có **HTTP throughput cao** nhưng **useful business throughput bằng 0**. Ngược lại, một hệ thống 6.000 successful RPS và p99 80ms có thể tốt hơn hệ thống “đạt 9.000 RPS” nhưng 40% request timeout.

Mục tiêu phải gắn với **workload, success definition, SLO và security invariants**.

## 2. Pipeline tiêu tốn tài nguyên của một Bearer request

```mermaid
flowchart LR
    C[OAuth client] --> E[Gateway/LB]
    E --> F[Spring Security filter]
    F --> B[Bearer token resolver]
    B --> AM[Authentication manager]
    AM --> CACHE{Valid cached token fact?}
    CACHE -->|Miss| AS[AS RFC 7662 introspection]
    CACHE -->|Fresh hit| P[Verified principal]
    AS -->|active=true| P
    AS -->|active=false| DENY[401 deny]
    AS -->|unavailable| FAIL[Fail closed]
    P --> A[Audience / scope / tenant / ACL]
    A -->|Deny| FORBID[403/404]
    A -->|Allow| DB[DB / business code]
    DB --> OUT[2xx response]
```

Mỗi request có thể dùng CPU để parse headers, serialize JSON, cryptographic metadata checks, lưu SecurityContext, gọi HTTP AS, kiểm authorities, gọi DB và tạo response. **Opaque token không mặc định là JWT được tự decode tại RS**; Spring Security thường sử dụng `OpaqueTokenIntrospector` để gọi AS nếu không có cache/custom mechanism.

Các tầng trong pipeline có **resource pools và throughput ceilings khác nhau**. Khi một tầng bão hòa, throughput end-to-end không tăng dù scale một tầng khác.

## 3. Throughput và concurrency không giống nhau

Cần phân biệt ba khái niệm:

| Đại lượng | Ký hiệu | Đơn vị | Câu hỏi |
| --- | --- | --- | --- |
| Arrival/offered rate | `λ_in` | requests/s | Bao nhiêu request đến mỗi giây? |
| Completion rate | `λ_out` | responses/s | Bao nhiêu request xử lý xong mỗi giây? |
| Concurrency/in-flight | `N` | operations | Có bao nhiêu request đang chờ/đang xử lý? |
| Response time | `W` | giây | Một request trải qua bao lâu? |
| Saturation | `U` | tỉ lệ | Resource nào đã gần giới hạn? |

Có thể tăng concurrent clients từ 100 lên 1.000 mà **throughput không tăng**, nếu AS hoặc database đã bão hòa. Khi đó requests chỉ xếp hàng lâu hơn, p99 tăng, timeout phát sinh.

Một phép thử tải “đạt 10.000 virtual users” chưa chứng minh đạt 10.000 RPS. Phải đo **completed requests/s, status mix, latency distribution và backend work**.

## 4. Maximum throughput khác maximum *sustainable* throughput

Đường cong thường thấy khi tăng tải:

```text
Offered RPS     Achieved RPS     p99 latency      Error rate
  500              500              35 ms             0.0%
1,000            1,000              40 ms             0.0%
2,000            2,000              55 ms             0.1%
3,000            2,950             105 ms             1.7%
4,000            3,020             400 ms            24.5%
6,000            3,000           1,200 ms            50.0%
```

Đây là **số giả định** để minh họa “knee”/điểm gãy. Peak completed RPS quanh 3.020 **không phải** capacity phù hợp cho SLO nếu p99 đã vượt ngưỡng.

Một định nghĩa đo được:

\[
T_{\mathrm{sustainable}}=
\max\{\lambda_{\mathrm{completed\ useful}}:
p99 \le L_{\mathrm{SLO}},
e \le e_{\mathrm{budget}},
\text{queues bounded, security invariants hold}\}
\]

Hàm này chỉ mang tính **định nghĩa vận hành**; điều kiện success rate, latency window, resource limits và đòi hỏi ổn định phải được nhóm chốt trước benchmark.

## 5. Quan sát “knee” thay vì chỉ tìm RPS lớn nhất

Khi tăng tải có hệ thống, ghi:

- Throughput thành công và mọi status separately.
- `p50/p90/p95/p99` theo endpoint, tenant-tier và cache hit/miss.
- Active threads, pool queue, HTTP AS connections, outbound requests.
- CPU saturation, container throttling, heap, GC pauses.
- DB pool utilization, slow queries/locks.
- AS 429/503, AS introspection latency và retry amplification.
- Memory growth, rate of uncompleted requests, resets/timeouts.
- Error proportions `401/403` (hợp lệ) vs unexpected `5xx`/client timeouts.

**Knee** là vùng tốc độ hoàn tất bắt đầu phẳng trong khi latency/saturation tăng nhanh. Chọn target throughput **thấp hơn knee với headroom và kiểm failure scenario**, không tuyên bố capacity bằng peak ngẫu nhiên trong 30 giây.

## 6. Little’s Law: liên hệ throughput với in-flight requests

Ở trạng thái ổn định:

\[
N \approx \lambda_{\mathrm{completed}}\times W
\]

Ví dụ RS phục vụ **2.500 requests/s**, thời gian response trung bình **80ms = 0,08s**:

\[
N \approx 2.500\times0{,}08=200
\]

Ước tính khoảng **200 requests in-flight trung bình** trong phạm vi hệ thống được đo. Nếu latency trung bình tăng đến 240ms ở cùng throughput, số in-flight gần **600**.

Little’s Law **không bảo rằng hãy đặt 200 server threads**: nó mô tả số việc đang ở trong hệ thống gồm chờ, processing và I/O. Synchronous Servlet có thể cần threads cho waiting requests tùy config; WebFlux có thể giữ nhiều in-flight operations bằng ít threads hơn nhưng vẫn chịu AS/DB/socket constraints.

## 7. Giới hạn chuỗi xử lý: bottleneck quyết định thông lượng

Một mô hình tối giản cho pipeline nối tiếp:

\[
T_{\mathrm{RS}}\lesssim
\min\left(
T_{\mathrm{edge}},
T_{\mathrm{authn}},
T_{\mathrm{authz}},
T_{\mathrm{business}},
T_{\mathrm{egress}}
\right)
\]

Giả định mỗi tầng capacity độc lập:

| Tầng | Capacity ước lượng |
| --- | ---: |
| Edge/gateway | 12.000 RPS |
| RS CPU/security filters | 9.000 RPS |
| AS introspection (sau hit rate) | 4.500 effective API RPS |
| Database/ACL queries | 6.000 RPS |
| Response egress | 10.000 RPS |

Tăng RS CPU từ 9.000 lên 15.000 RPS **không** giúp hệ thống vượt **4.500 effective RPS** nếu AS vẫn là bottleneck.

Công thức `min` là gần đúng khi không có feedback, retry, cache warm/cold và fan-out. Trong hệ thực, queueing, backpressure và trạng thái phụ thuộc nhau làm bottleneck phức tạp hơn. Cần load test để xác nhận.

## 8. Authn throughput khác authorization throughput

Hai giai đoạn:

1. **Authentication** kiểm Bearer token `active`, issuer, audience, thời hạn và token profile.
2. **Authorization** kiểm scope, tenant membership, owner/ACL, principal kind, business constraints.

Một cache introspection có thể giúp `T_authn`, nhưng nếu mỗi request vẫn phải đọc bảng quyền tenant/owner ở DB, `T_authz` có thể là bottleneck.

Không cắt domain authorization để nâng throughput. Có thể tối ưu query plan/index, batch entitlements, bounded authorization cache **đúng subject/tenant/resource/action/policy version** và invalidation budget.

Cached `active:true` **không** là quyền truy cập vĩnh viễn vào mọi endpoint.

## 9. Sự khác biệt giữa 401 throughput và 2xx throughput

Một attacker gửi token random không tồn tại có thể khiến AS trả `active:false` với HTTP 200, RS trả `401`. Tải này vẫn dùng:

- TCP/TLS ingress, header parsing.
- Bearer resolver/filter.
- Introspection HTTP client (nếu không reject sớm một cách an toàn).
- AS token lookup và caller auth.
- Logging, metrics và error serialization.

Trong benchmark, đo cả:

```text
total_completed_rps
authenticated_authorized_2xx_rps
legitimate_denial_401_403_rps
invalid_bearer_attack_rps
unexpected_5xx_rps
client_timeout_rps
```

Một `401` hợp lệ **không phải** lỗi service availability theo nghĩa tương tự `500`, nhưng quá nhiều `401` cũng tiêu tốn AS capacity và có thể DoS legitimate users. Cần rate-limiting, bounded per-caller cost và monitoring.

## 10. Throughput per pod và scale-out không hoàn toàn tuyến tính

Giả định 1 RS pod xử lý 1.500 successful RPS trong test với AS/DB dư capacity. Có thể kỳ vọng 4 pods ≈ 6.000 RPS. Nhưng:

- 4 pods cùng tranh AS client quota.
- 4 pods cùng tranh DB pool/row locks.
- L1 token cache không chia sẻ, làm AS calls tăng sau scale.
- Kubernetes CPU quotas làm throttling khác nhau.
- Load balancer distribution/sticky sessions không đều.
- Shared Redis/AS TCP connection pool gặp giới hạn.
- Requests có nhiều AS hops và upstream service calls.
- Global per-tenant rate limits giới hạn effective throughput.

Đo **scale efficiency**:

\[
E(n)=\frac{T(n)}{nT(1)}
\]

Ví dụ `T(1)=1.500`, `T(4)=4.800`:

\[
E(4)=\frac{4.800}{6.000}=0{,}8=80\%
\]

Không dùng 80% làm benchmark chuẩn chung. Cần so sánh **cùng load mix, AS/cache state, data size, hardware class, SLO**, không chỉ số replicas.

## 11. CPU-bound throughput: parsers, serialization, filters

Trong Java RS, CPU có thể nằm ở:

- TLS termination nếu không offload.
- JSON serialization/deserialization.
- Logging/tracing overhead.
- Audience/scope/tenant validation loops.
- Token fingerprint/HMAC tính liên tục.
- ACL mapping, database row transformations.
- Spring Security filter/method-security proxy overhead.
- Repeated creation of HTTP clients, Objects/Collections.
- Excessive exception creation/stacktrace formatting.
- Garbage collection do allocation rate cao.

Một test đơn giản **không network AS** có thể thiết lập baseline CPU/pipeline, nhưng cần phân biệt `opaqueToken()` principal injection của test với actual production authentication.

Profiling dưới tải bằng Java Flight Recorder, async-profiler hoặc công cụ APM phù hợp; không suy CPU bottleneck chỉ từ CPU tổng 70% nếu một core bị nóng, cgroup throttling hoặc GC pauses là giới hạn thực.

## 12. I/O-bound throughput: threads chờ AS và DB

Một Servlet RS dùng synchronous HTTP client có thể giữ request thread trong lúc đợi introspection. Khi AS chậm, số waiting threads tăng dù CPU RS thấp.

```text
AS average round trip = 60 ms
RS protected traffic = 3.000 RPS
Assume one remote introspection per request
Average concurrent AS operations ≈ 3.000*0.060=180
```

Nếu HTTP client pool chỉ cho 50 active AS requests và không có bounded queue, phần còn lại phải đợi, gây p99 tăng. Nhưng không nên lập tức đặt 180 connections: **AS có thể không chịu được lượng đồng thời đó**, và HTTP/2 multiplexing thay đổi quan hệ socket ↔ in-flight request.

Điều cần đo:

- Pool acquire wait.
- Active in-flight introspection.
- AS processing capacity.
- Server busy threads và queue.
- Deadline/timeouts.
- RS CPU khi wait tăng.
- End-to-end useful RPS.

## 13. AS quota trở thành ceiling của RS throughput

Gọi:

- `T_AS`: capacity AS xử lý introspection attempts/s ở SLO.
- `h`: tỷ lệ fresh cache hit theo kiểm tra.
- `n`: số introspection points trên mỗi logical API request.
- `a`: số AS HTTP attempts trung bình trên một miss, gồm retries.

Với điều kiện cùng traffic mix và không có bottleneck khác:

\[
T_{\mathrm{RS,AS-limited}}\approx
\frac{T_{\mathrm{AS}}}{n(1-h)a}
\]

Ví dụ AS chấp nhận an toàn **800 calls/s**, một RS check/request, hit rate 80%, average attempts/miss 1,05:

\[
T_{\mathrm{RS,AS-limited}}\approx
\frac{800}{1\times0{,}20\times1{,}05}
\approx3.810\ \mathrm{RPS}
\]

**Không cam kết 3.810 RPS**: còn edge, JVM, DB và p99; hit rate trong burst/cold-start có thể giảm mạnh.

## 14. Bảng sensitivity: cùng AS capacity, các hit rates khác

Giả định `T_AS=1.000 calls/s`, `n=1`, `a=1` và requests cần authn:

| Fresh hit rate | AS calls / API request | AS-limited useful API RPS (lý thuyết) |
| --- | ---: | ---: |
| 0% | 1,00 | 1.000 |
| 50% | 0,50 | 2.000 |
| 80% | 0,20 | 5.000 |
| 90% | 0,10 | 10.000 |
| 95% | 0,05 | 20.000 |
| 99% | 0,01 | 100.000 |

Bảng **không** nói cache 99% làm RS thật đạt 100.000 RPS: nó chỉ là **trần AS-limited** trong mô hình bỏ qua mọi bottleneck khác, và cache hit rate phải hợp lệ theo security policy.

Nếu source token mới mỗi request thì hit rate rất thấp. Nếu AS projection phụ thuộc issuer/RS caller, không được gian lận bằng cache dùng chung không đúng trust context để có hit rate cao.

## 15. Công thức có số AS calls của gateway và downstream

Giả định logical request đi:

```text
Client -> Gateway -> Orders -> Billing
```

Gateway kiểm token một lần, Orders một lần, Billing một lần. Nếu cùng token đi qua cả ba nhưng có AS caller/audience projection riêng, `n≈3` trước cache.

Ví dụ 4.000 logical RPS, không cache:

\[
\lambda_{\mathrm{AS}}\approx4.000\times3=12.000\ \mathrm{calls/s}
\]

Nếu mỗi hop có `h=90%` và `a=1` (chỉ khi những cache hits hợp lệ), còn khoảng 1.200 AS calls/s.

Một optimization "gateway đã kiểm rồi, downstream bỏ kiểm" **có thể phá trust boundary**. Chỉ làm khi có thiết kế về workload identity, signed/trusted identity propagation, downstream audience/delegation và authorization độc lập; không chấp nhận raw spoofable headers.

## 16. Retry amplification làm trần throughput dịch chuyển

Giả sử normal `a=1`, nhưng AS overload nên mỗi miss được retry 2 lần (`a≈3` attempts). Với 4.000 RPS, hit rate 80%, một introspection point:

```text
Normal AS attempts = 4.000*0.20*1 = 800/s
Outage/retry storm  = 4.000*0.20*3 = 2.400/s
```

Tự retry càng nhiều khiến AS càng thiếu capacity, RS giữ connections lâu, error rate tăng. Cần bounded retries, jitter/backoff, circuit breaker, per-AS bulkhead và global retry budget.

**Không retry `active:false`**; nó là kết quả token inactive, không phải AS service failure. **Không tự map AS timeout thành `invalid_token`** vì client có thể refresh/login liên tục gây storm thứ hai.

## 17. Open-loop vs closed-loop load generation

**Closed-loop:** một virtual user gửi request, đợi response, think time, rồi gửi request tiếp. Khi server chậm, user gửi ít request hơn → arrival rate tự giảm.

**Open-loop/constant arrival rate:** tool cố tạo requests theo lịch RPS định trước, độc lập response time. Khi server chậm, concurrency tăng, làm lộ queue/saturation.

Ví dụ:

```text
Closed-loop 500 VUs -> server slows -> effective offered RPS falls.
Open-loop target 5.000 RPS -> arrival attempts persist -> queues grow.
```

Để tìm **sustainable throughput**, thử **constant arrival rate** có VUs đủ lớn và kiểm metric dropped iterations. Để mô phỏng 200 người dùng đồng thời với think time thực, closed-loop vẫn hữu ích, nhưng không dùng nó làm chứng cứ capacity peak khi offered load tụt dưới target.

## 18. Coordinated omission che tail latency

**Coordinated omission** xảy ra khi load generator chờ kết quả chậm rồi không gửi request mới đúng lịch, khiến giai đoạn server bị kẹt có ít mẫu latency hoặc mẫu latency “thiếu”.

Dấu hiệu:

- Tool báo 1.000 RPS target nhưng actual offered thấp khi p99 tăng.
- Threads/VUs không đủ tạo đủ arrivals.
- Dropped/scheduled iterations không được đưa vào báo cáo.
- Endpoint p99 có vẻ khá khi AS đã bão hòa.

Phải:

1. Định nghĩa planned vs actual arrival rate.
2. Đo request scheduling delay, dropped iterations.
3. Dùng load model phù hợp (ví dụ k6 constant-arrival-rate).
4. Ghi client errors/timeouts, không chỉ successful response durations.
5. Dùng latency histogram ở **server và load generator**, đối chiếu.
6. Không công bố capacity từ test bị generator bottleneck.

Benchmark trung thực phải nêu **tool có thực sự tạo đủ tải không**, không chỉ screenshot p99.

## 19. Percentiles p95/p99 và tail amplification

Một service có AS p50 15ms nhưng p99 250ms. Nếu endpoint Orders còn DB p99 150ms và gateway p99 50ms, end-to-end p99 có thể vượt budget đáng kể. **Không được tính p99 tổng bằng cộng đơn giản các p99 thành phần**; percentile của tổng phụ thuộc tương quan.

Đo end-to-end traces cùng request, gồm:

```text
api_request_total
  gateway_duration
  bearer_authn_duration
    AS_http_client_duration
    connection_pool_wait
    cache_lookup
  domain_authorization_duration
  business_db_duration
  response_serialization_duration
```

Tên trên là **span logic minh họa**, không khẳng định Spring Boot phát sẵn tất cả.

Throttling CPU, waiting HTTP pool hoặc shared Redis ở một vài pods có thể gây **long tail** dù average throughput vẫn gần mục tiêu.

## 20. SLO throughput phải đi cùng correctness và security

Một câu SLO thiết kế có thể là:

> Với workload 70% GET Orders, 20% POST updates, 10% denied/malformed Bearer và 10.000 active tokens có reuse distribution giống production, hệ thống đạt **≥4.000 authenticated useful RPS trong 30 phút**, **p99 ≤180ms**, unexpected `5xx` ≤0,1%, không có unauthorized success, không queue/backlog tăng bền vững; giữ headroom khi mất một RS pod.

Toàn bộ số là **ví dụ**, cần chốt theo baseline thực.

**Đừng tuyên bố đạt** nếu chỉ đạt 4.000 total responses/s do trả 401/429/503 rất nhanh. Và **đừng tăng useful RPS bằng cách tắt kiểm token, audience, scope, tenant/owner hoặc chấp nhận expired cached principals**.

## 21. Lập baseline để biết đang nghẽn ở đâu

Một thiết kế benchmark nên có bốn chế độ **chỉ trong môi trường kiểm thử**:

| Chế độ | Authn | Domain/DB | Mục đích |
| --- | --- | --- | --- |
| `P0` Static test endpoint | Không truy cập dữ liệu nhạy cảm, route benchmark riêng | Không | Trần HTTP/JVM/serialization |
| `P1` Simulated Authentication | Spring Security Test/isolated test configuration | Mock data | Cost policy/scope/ACL |
| `P2` HTTP AS stub với Bearer thật | Filter + introspection protocol qua test AS | Controlled DB | Cost authn network/filter, concurrency |
| `P3` End-to-end gần production | AS test instance + realistic state | Real DB/gateway | Sustainable useful throughput |

**Cấm dùng P0/P1 để thay thế P3 trong báo cáo performance bảo mật.** Một test bypass authorization hoặc mock `active:true` có thể nhanh và hữu ích để định vị bottleneck, nhưng không chứng minh hệ thống production đạt thông lượng ấy.

Không đưa benchmark-only bypass filter vào production runtime. Dùng test-only configuration isolated và tests để ngăn route benchmark bị công khai.

## 22. Spring Security Resource Server cấu hình cơ bản

Một SecurityFilterChain Servlet:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
class OrdersSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

Spring Boot introspection properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth/introspect
          client-id: orders-resource-server
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

Cần Spring Security/Boot BOM và imports phù hợp. `securityMatcher("/api/**")` chỉ match routes này; phải có chain/fallback bảo vệ routes ngoài pattern. Không nên `permitAll` cho một API mới chỉ vì benchmark thấy authn chậm.

**Mục tiêu throughput** là tăng số requests đã xác minh và authorized, không thay `hasAuthority` bằng `permitAll` để báo cáo RPS cao.

## 23. Kiểm tra `BearerTokenAuthenticationFilter` thật sự được dùng

Một request với `Authorization: Bearer T` thường được Spring Security xử lý bằng `BearerTokenAuthenticationFilter`, `AuthenticationManager` và `OpaqueTokenAuthenticationProvider`, cuối cùng gọi `OpaqueTokenIntrospector`. Khi token active, introspection scopes thường được map thành `SCOPE_...` authorities.

Benchmark phải xác minh:

- Client gửi đúng một Bearer token trong header.
- Filter chain chạy trên protected route.
- AS stub nhận HTTP POST form, đúng Basic caller credential.
- `active:false` không trở thành successful principal.
- `active:true` đúng audience nhưng thiếu scope tạo `403`.
- Domain tenant/owner ACL vẫn chạy sau successful authentication.
- `WWW-Authenticate` giữ Bearer error semantics.
- Không có hidden filter chain bypass hoặc test custom principal injection.

Spring Security Test `.with(opaqueToken())` **bỏ qua remote introspection** vì tạo `Authentication` giả, chỉ dùng để đo phần authorization sau khi authenticated, không thể dùng làm end-to-end throughput cho opaque-token RS.

## 24. Kết nối HTTP introspection và pool được tái sử dụng

Spring Security reference mô tả `RestClientOpaqueTokenIntrospector` có thể dùng `RestClient`, còn `SpringOpaqueTokenIntrospector` hỗ trợ đường dùng `RestOperations` trong những phiên bản hỗ trợ.

Minh họa cấu trúc cho phiên bản có builder:

```java
@Bean
OpaqueTokenIntrospector introspector(
        @Value("${app.introspection.uri}") String uri,
        @Value("${app.introspection.client-id}") String clientId,
        @Value("${app.introspection.client-secret}") String secret) {
    return RestClientOpaqueTokenIntrospector.withIntrospectionUri(uri)
        .clientId(clientId)
        .clientSecret(secret)
        .build();
}
```

`app.introspection.*` là **custom configuration keys**, chỉ hoạt động nếu bind các properties ở ứng dụng. Để chỉnh pool/timeouts, cần dựng đúng `ClientHttpRequestFactory`/`RestClient` có connection manager được reuse và truyền vào constructor/builder phù hợp **Spring Security version hiện dùng**.

**Không tự tạo `new RestClient` trong `introspect()` trên từng request**, vì mất lợi ích keep-alive và dễ làm TLS handshake/port/connection churn. Nhưng một shared HTTP transport không tự chứng minh credentials/AS caller của tenants khác nhau được cô lập; phải test trên wire.

## 25. Sizing connection pool: bắt đầu bằng demand nhưng áp trần AS

Ví dụ ở steady state:

```text
RS pod receives authenticated: 1,000 RPS
Cache safe hit rate:            70%
AS miss rate:                  300 req/s
Average AS latency:            40 ms
Mean AS in-flight:             ~12
```

Theo Little’s Law, `300 × 0,04 ≈ 12` in-flight trung bình. Không có nghĩa đặt pool đúng 12: cần headroom cho burst/tail, nhưng cũng không nên đặt 1.000 nếu AS quota giới hạn 500 calls/s.

Một sizing checklist:

- Pool active maximum và max per AS route.
- Pool acquire queue size/timeout.
- AS max concurrent requests / rate limit.
- Number of RS replicas và shared AS users.
- HTTP/1.1 sockets vs HTTP/2 multiplexing.
- Timeout/response deadline, retries và failover behavior.
- AS `p99` latency, không chỉ `avg`.
- Connection idle lifetime và LB idle timeout.

Giữ **bounded queue**; không tăng pool vô hạn để che latency do AS bão hòa.

## 26. Servlet, WebFlux và virtual threads: không có “phép màu RPS”

Ba kiểu concurrency thường gặp:

| Mô hình | Đặc điểm | Cần đo |
| --- | --- | --- |
| Spring MVC Servlet với platform threads | Thường giữ thread trong blocking introspection/DB | Busy threads, blocking time, pool wait |
| Spring MVC với Java virtual threads (nếu config/runtime hỗ trợ) | Rẻ hơn cho nhiều I/O waits, nhưng downstream vẫn giới hạn | Pinning, memory, network pool, AS capacity |
| Spring WebFlux reactive | Non-blocking HTTP/DB path khi drivers thực sự nonblocking | Event-loop stalls, backpressure, subscriptions, AS/client pools |

Dùng WebFlux không tự giúp AS trả `active:true` nhanh hơn. Virtual threads không tăng `T_AS` hoặc DB throughput. Nếu code WebFlux gọi blocking `RestTemplate` trên event loop, throughput có thể còn tệ hơn.

**Bottleneck quyết định throughput, không phải tên mô hình concurrency.** So sánh bằng workload giống nhau, JVM/CPU quotas và AS topology giống nhau.

## 27. Cách đo JVM và container CPU giới hạn throughput

Đo các thông số:

- CPU usage theo pod/process và **CPU throttling** trong cgroups.
- JVM heap committed/used, allocation rate, GC pauses.
- Live threads, runnable vs waiting, lock contention.
- Connection pools, executor queues, event-loop delay.
- Java Flight Recorder CPU samples, allocation/GC/locks.
- Response serialization và request body sizes.
- Spring Security policy invocation time.
- Histogram of secured vs unsecured test endpoints.
- JIT warm-up và class-loading sau deploy.

Đừng thấy CPU pod 60% rồi kết luận còn 40% headroom: một core có thể saturated, container quotas có thể throttled, hoặc AS pool có thể là bottleneck khiến CPU rảnh nhưng RPS không tăng.

CPU tuning (JIT/GC/thread pool) phải dựa profile và *không* làm yếu security checks.

## 28. Memory/GC và allocation hot paths

Một API có throughput cao có thể cấp phát rất nhiều objects mỗi request: `Authentication`, `GrantedAuthority`, JSON tree/maps, HTTP bodies, trace attributes, log arguments, domain DTOs.

Symptoms:

```text
RPS grows -> allocation rate grows
Heap under pressure -> frequent GC
Stop-the-world pauses -> p99 latency spikes
Client timeouts -> retries -> more load
```

Tối ưu an toàn:

- Dùng HTTP client/object mapper instance được tái sử dụng.
- Chọn parser phù hợp, không giữ full introspection JSON nếu chỉ cần fields tối thiểu.
- Bounded cache memory; không cache raw token/PII vô thời hạn.
- Giảm stacktrace generation cho expected `active:false` trong metrics/logs, không bỏ audit cần thiết.
- Tránh per-request dynamic regex/expensive object creation nếu profiling chứng minh hot.
- Giữ token validation đúng type, scope, audience và expiry.
- Profile trước/sau bằng JFR và p99.

Đừng cache mutable Spring SecurityContext/Authentication như một global session cho mọi user để giảm allocation.

## 29. Database và authorization có thể là bottleneck sau khi cache authn

Giả sử AS RTT giảm từ 30ms xuống 1ms nhờ cache; giờ mỗi `GET /orders` vẫn gọi:

```sql
SELECT id, tenant_id, owner_subject, amount
FROM orders
WHERE tenant_id = :authorizedTenant
  AND id = :orderId
  AND owner_subject = :verifiedSubject;
```

Nếu bảng orders thiếu index phù hợp, queries có thể thành bottleneck. Tối ưu:

- Index theo tenant/resource/owner access path được query planner xác nhận.
- Bounded connection pool và per-request transaction scope.
- Tránh N+1 membership/owner queries.
- Phân trang/limit cho list endpoints.
- Tối ưu policy-store batch lookups mà không bỏ phép kiểm.
- Nếu dùng row-level security, test với DB engine/role thật.
- Không cho cùng object ID của tenant A cache hit trả order của tenant B.

Resource Server throughput phụ thuộc **đúng authorized data path**, không chỉ Bean `OpaqueTokenIntrospector`.

## 30. Opaque introspection cache giảm AS load, không tự tăng mọi trần

Theo [RFC 7662 `4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4), RS có thể cache response nhưng có tradeoff với revocation. Nếu response có `exp`, **không được cache qua thời điểm `exp`**.

Một cache hit giảm `AS HTTP calls` cho token đã xác minh, nhưng không xóa:

- Bearer header parser và filter overhead.
- Cache lookup/deserialize/HMAC cost.
- Audience/tenant-bound profile validation.
- Scope/method/owner authorization.
- Business DB/HTTP calls.
- Response serialization/bandwidth.
- DPoP proof/mTLS certificate checks cho request hiện tại.

Một cache tạo hit rate 99% có thể khiến AS không còn là bottleneck, nhưng DB/CPU/Redis sẽ trở thành trần mới. Phải đo lại sau mỗi thay đổi.

## 31. TTL và revocation budget là điều kiện cứng cho throughput

TTL thiết kế có thể bị giới hạn bởi:

\[
TTL_{\mathrm{effective}}\le\min(
TTL_{\mathrm{policy}},
T_{\mathrm{exp}}-T_{\mathrm{now}}-M,
B_{\mathrm{revoke}},
B_{\mathrm{claim-freshness}}
)
\]

với margin đồng hồ `M` và các budgets được policy owner phê duyệt. Nếu `TTL_effective ≤ 0`, không dùng positive cache entry.

**Đây là công thức thiết kế, không phải công thức RFC bắt buộc cho mọi AS.** RFC 7662 quy định hard `exp` cap nếu có và yêu cầu xem xét stale revocation.

Tăng TTL từ 2s lên 60s để “đạt 20.000 RPS” có thể là một thay đổi **quyền truy cập**: revoked token có thể tiếp tục active trong cache lâu hơn. Test revoke-to-deny dưới load và phân biệt AS propagation, revocation event, L1/L2 cache age.

## 32. L1/L2 cache: throughput vs thêm dependency

```text
RS -> Caffeine L1 -> Redis L2 -> AS
```

| Hit/miss | Chi phí | Rủi ro |
| --- | --- | --- |
| L1 hit | Local lookup, HMAC/hash/clock check | Per-pod stale, memory và invalidation |
| L1 miss / L2 hit | Redis RTT/deserialize | Network/Redis saturation, ACL/namespace |
| L1/L2 miss | AS HTTP introspection | AS quota, latency, caller credentials |
| Redis unavailable | L1 fresh hoặc AS miss | Không fail open với stale entry |
| AS unavailable | Chỉ fresh approved state nếu có | Expired entry phải deny |

L2 entry còn 1 giây không được chuyển vào L1 với TTL mới 30 giây. Cache hit không reset absolute expiry (`expire-after-access` phải được ràng buộc).

**L2 chia sẻ giữa pods có thể giảm AS QPS nhưng tăng Redis network**, do đó phải benchmark cả Redis p99 và cache cost.

## 33. Cache key và AS caller projection trong multi-RS

RFC 7662 cho phép AS trả kết quả khác theo protected-resource caller. Một token T có thể được Orders introspect `active:true, scope=orders:read` nhưng Billing nhận `active:false`.

Cache key minh họa:

```text
environment|issuer|resource-server|introspection-caller
|tenant-partition-if-result-context-dependent|policy-version
|HMAC-SHA256(secret, raw-token)
```

**Đừng cache theo raw token một mình** nếu AS projection khác theo caller/resource/tenant context. **Đừng làm fingerprint token thành high-cardinality metric label.**

Nếu token-state fact thật sự tenant-independent trong cùng trust context, cache có thể reuse, nhưng **authorization decision/response cache vẫn phải gắn tenant/subject/resource/permissions**. Một performance test có hit rate cao vì cache trộn tenant **là lỗi security**, không phải tối ưu.

## 34. Negative cache: hiệu quả bị giới hạn khi token luôn mới

`active:false` có thể được cache ngắn và theo đúng caller context nếu AS contract cho phép, nhưng:

- Random unique invalid tokens → negative cache không tạo hits.
- Cache cardinality có thể tăng vô hạn nếu không có bounded admission.
- `active:false` đối với caller A không tự dùng cho caller B.
- `nbf`/AS state có thể đổi inactive sang active theo profile.
- HTTP 401 AS caller credential, 429/503/timeout **không phải** negative token result.
- Banned/revoked tokens cần chính sách TTL/expiry phù hợp.

Một attacker gửi 100.000 tokens random/s có thể tiêu tốn RS CPU và AS capacity; **rate limiting trước introspection** có thể là cần thiết nhưng phải có trusted client identity/IP/proxy policy và không để throttle sai tenants khác.

## 35. Single-flight: giảm stampede, nhưng không giảm authorization

Khi cache token T hết hạn, 100 concurrent requests cùng T có thể tạo 100 AS requests. Với **single-flight keyed by trusted context**, một request làm AS call, còn 99 chờ kết quả:

```text
100 same-token same-context cache misses
  -> 1 AS request + 99 coalesced waiters
```

Test:

- Same caller context gộp được.
- Khác issuer/RS caller **không** gộp sai.
- AS `active:false` → tất cả waiters deny.
- AS timeout → tất cả fail closed; future cleaned.
- Waiter count có giới hạn, total deadline giữ.
- Revocation event không bị delayed `active:true` resurrect cache.
- Cache fill không race với disabled tenant/policy version.

Single-flight giúp throughput khi nhiều requests reuse token đồng thời nhưng **không thay ACL mỗi request** và không được gộp false positives.

## 36. Backpressure và load shedding trong Spring RS

Khi RS nhận hơn năng lực xử lý, có ba lựa chọn:

1. Để queue vô hạn → latency/memory tăng và cuối cùng timeout.
2. Tăng threads/connections không giới hạn → làm downstream AS/DB overload.
3. **Load-shed có giới hạn** → từ chối/điều tiết sớm theo policy, bảo toàn hệ thống.

Một thiết kế đúng:

```text
Ingress rate limit (trusted tenant/client context if possible)
  -> Global and per-dependency in-flight limits
  -> Bounded HTTP AS pool
  -> Bounded DB pool/executors
  -> Fast fail with documented 429/503 as appropriate
```

`429` khi **client** vượt quota khác `429` từ **AS introspection caller**. Không forward upstream AS `429` một cách mù quáng. Không trả `401 invalid_token` khi AS chỉ chậm/503, vì clients có thể refresh đồng loạt.

Khi không có verified fresh token state, phải **fail closed**, dù điều đó làm useful throughput tạm thời giảm.

## 37. Rate limiting trước authn: an toàn và fairness

Pre-auth limiter có thể giới hạn burst theo IP/connection/proxy identity để bảo vệ AS khỏi random token flood. Nhưng:

- IP sau NAT có thể đại diện hàng nghìn người dùng.
- `X-Forwarded-For` do client tự gửi không đáng tin nếu thiếu trusted proxy config.
- Nếu token còn chưa xác minh, không nên dùng `sub` tự parse từ token như authority.
- Rate limit per verified client/tenant sau authentication chỉ dùng trusted claims.
- Client ID từ introspection và `client_id` trong request body có ý nghĩa khác.
- Premium tenant quota phải phân tách khỏi global AS capacity.
- Retry attempts từ chính RS cũng tiêu thụ AS quota.
- Limiter key phải bounded-cardinality, privacy-respecting.

Tách **admission control** khỏi **security authorization**. Limiter cho phép request đi tiếp không có nghĩa token active.

## 38. Multi-tenant throughput và noisy neighbor

SaaS có tenant A gửi 90% traffic, tenant B 10%. Nếu A gây cache miss hoặc AS 429, B có thể chậm mặc dù B under quota.

Một mô hình capacity công bằng:

- Global AS inflight budget.
- Per-tenant/token-profile local rate/concurrency budgets theo trusted context.
- Fair queue hoặc weighted admission theo tier.
- Per-tenant cache occupancy/eviction quotas nếu phù hợp.
- Database pool/shared queries isolation.
- Metrics bounded tenant-tier/region (tránh unbounded tenant-ID labels).
- Burst borrowing khi hệ thống rảnh, nhưng có hard global cap.
- Load test A flood + B legitimate traffic, đo B p99 và `success`.
- Không cho tenant selector chưa xác minh bypass trusted quotas.

**Fairness không đồng nghĩa mỗi tenant luôn có một pool riêng**; cần đo scheduler, contention và SLA. Với một AS chung, tenants vẫn tranh quota/DB bên dưới.

## 39. Logging, tracing và audit cũng có chi phí throughput

Ghi `Authorization: Bearer <token>` và toàn bộ introspection response vừa gây **lộ credential/PII**, vừa tốn CPU/IO/storage ở RPS cao.

Tối ưu an toàn:

- Không log raw tokens, AS Basic credentials, client secret hoặc `token=...` form body.
- Structured event với low-cardinality reason: `active`, `inactive`, `as_timeout`, `denied_scope`.
- Sampling traces có chủ đích nhưng audit security-critical events theo compliance.
- Tránh stacktrace cho mọi expected `active:false` nếu policy không cần.
- Log security failures đủ để điều tra, không xóa toàn bộ audit để tăng RPS.
- Async logging có bounded queue và backpressure/drop policy rõ.
- Guard sensitive headers ở APM/ingress/proxy collectors.
- Retention và RBAC cho traces/audit.

Nếu bật DEBUG network payload trong load test, phải xem lại privacy và benchmark result; nó làm overhead không đại diện production.

## 40. Response size và network egress cũng là throughput limit

Một endpoint trả 1KB JSON và endpoint trả 5MB JSON không có cùng RPS capacity.

Ví dụ lý thuyết băng thông **100 Mbps** (≈12,5 MB/s, chưa tính protocol overhead):

- Response 5KB → trần raw khoảng 2.500 responses/s.
- Response 100KB → trần raw khoảng 125 responses/s.
- Response 1MB → trần raw khoảng 12,5 responses/s.

Các con số **chỉ là phép chia bandwidth**; HTTP/TLS headers, network stack, compression, CPU, retransmits và uplink/downlink limits làm capacity thực khác.

Tối ưu: pagination, streaming theo authorization, giới hạn response size, cache nghiệp vụ **scoped theo tenant/user/ACL**, compression có cân nhắc CPU và các side-channel compression/security. Không đưa dữ liệu riêng tư vào public CDN cache với key chỉ `path`.

## 41. Quan sát throughput bằng Spring Boot Actuator/Micrometer

Spring Boot Actuator tự động instrument Spring MVC/WebFlux requests khi cấu hình metrics phù hợp; trong một số phiên bản/convention, tên metric Micrometer phổ biến là `http.server.requests`. **Tên xuất ra Prometheus/OpenTelemetry có thể khác do semantic convention, exporter và phiên bản**, không cứng hóa dashboard khi chưa nhìn series thực.

Cấu hình minh họa:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true

app:
  security:
    observability:
      record-introspection-timing: true
```

`app.security.*` là **custom property**, chưa có tác dụng nếu không có code đọc nó. `http.server.requests`/histogram config cần kiểm đúng Spring Boot + Micrometer version; nếu dùng OTel convention, metric name và config có thể khác.

Không public `/actuator/prometheus` ra Internet nếu không có authentication/network restriction phù hợp; metrics có thể lộ routes, topology và operational data.

## 42. OpenTelemetry HTTP server/client metrics chuẩn

Trong OpenTelemetry stable HTTP semantic conventions:

- `http.server.request.duration`: histogram duration của inbound HTTP requests, đơn vị **giây**.
- `http.client.request.duration`: histogram outbound HTTP requests, đơn vị **giây**.

Các attributes có thể có `http.request.method`, `http.response.status_code`, `http.route` và `server.address` theo context/semantic conventions.

Lưu ý:

1. **Metric từ Boot/Micrometer không nhất thiết có đúng tên OTel ngay trong registry**: tên còn tùy exporter/translation.
2. `http.route` nên là normalized route như `/api/orders/{id}`, **không** raw URL path chứa object ID.
3. Không gắn Bearer token, subject/email, full AS query hay tenant ID tùy ý thành labels.
4. Histogram buckets phải đủ phân giải vùng SLO, không chỉ 1s/10s.
5. Server spans và client spans nên share trace correlation khi có sampling.
6. Metrics không thay security audit; 401/403 categories cần phân loại đúng.

Nguồn: [OpenTelemetry HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/) và [Spring Boot Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).

## 43. Đo introspection riêng: Micrometer Timer wrapper

Một wrapper minh họa để đo thời gian **toàn bộ `introspect(token)` call**, gồm cache/delegate nếu wrapper đặt bên ngoài:

```java
final class TimedIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry meterRegistry;

    TimedIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry meterRegistry) {
        this.delegate = delegate;
        this.meterRegistry = meterRegistry;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Timer.Sample sample = Timer.start(meterRegistry);
        String outcome = "error";
        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            outcome = "accepted";
            return principal;
        } catch (BadOpaqueTokenException invalid) {
            outcome = "inactive";
            throw invalid;
        } finally {
            sample.stop(Timer.builder("oauth.introspection.duration")
                .description("Opaque token introspector duration")
                .tag("outcome", outcome)
                .register(meterRegistry));
        }
    }
}
```

Cần imports Spring Security, Micrometer và Java; `BadOpaqueTokenException` package tùy version. Đây là sample custom metric:

- `outcome=accepted/inactive/error` có cardinality thấp.
- Không ghi raw token hoặc PII.
- Nếu một AS network failure bị delegate wrap thành `BadOpaqueTokenException`, classification trên **không đủ**: phải có exception taxonomy rõ AS unavailable vs invalid token.
- Nếu `TimedIntrospector` bọc cache, `duration` đo hit+miss; muốn AS HTTP duration riêng, instrument HTTP client bên trong.
- `Timer` call không tự đảm bảo local JWT/opaque auth semantics.

Ví dụ trên không phải performance tuning bằng cách đo: **phải dùng kết quả để tìm bottleneck thực**.

## 44. Các custom counters/gauges nên thêm

Một taxonomy minh họa:

```text
rs_authn_requests_total
  result = accepted | inactive | malformed | as_unavailable

rs_token_cache_access_total
  layer = l1 | l2 | as
  result = hit | miss | expired

rs_introspection_attempts_total
  result = active | inactive | as_401 | as_429 | as_5xx | timeout

rs_authn_inflight
rs_introspection_pool_pending
rs_business_success_total
rs_admission_rejected_total
rs_authz_denied_total
```

Không cần mọi metrics này ở mọi app; tránh double-count và đảm bảo định nghĩa:

- `rs_authn_requests_total` đếm **logical authn attempts**, hay HTTP requests?
- `rs_introspection_attempts_total` đếm **actual AS HTTP calls**, gồm retries.
- `rs_business_success_total` đếm **business completions**, không tất cả HTTP 200.
- `rs_admission_rejected_total` phân biệt 429 local quota và 503 local overload.
- `rs_token_cache_access_total` phân biệt L1 hit, L2 hit, AS miss, không cộng chồng như tỷ lệ độc lập.

Metrics tags theo issuer-group/region/tier được whitelist, **không** token hash hoặc unbounded tenant IDs.

## 45. Phép tính dashboard: RPS, success và error budget

Nếu sử dụng custom counters theo contract:

\[
RPS_{\mathrm{received}} =
\frac{\Delta N_{\mathrm{requests}}}{\Delta t}
\]

\[
RPS_{\mathrm{useful}} =
\frac{\Delta N_{\mathrm{authorized\ success}}}{\Delta t}
\]

\[
\text{Unexpected error fraction} =
\frac{N_{\mathrm{unexpected\ 5xx}}+N_{\mathrm{client\ timeouts}}}
{N_{\mathrm{relevant\ requests}}}
\]

Cần quyết định `429` và `503` do có chủ đích load shedding tính vào availability SLO thế nào — không “giấu” chúng bằng cách loại khỏi denominator nếu user-facing service vẫn thất bại.

Cũng cần so offered RPS từ load generator với server received RPS: request bị gateway reject trước RS không xuất hiện trong RS timer nhưng vẫn ảnh hưởng khách hàng.

## 46. PromQL histogram: ví dụ với tên metric custom

Giả sử ứng dụng export **custom histogram** tên `rs_api_duration_seconds_bucket` cùng labels `route`, `result` và dùng Prometheus:

```promql
# Useful RPS from a separately defined counter:
sum(rate(rs_business_success_total[5m]))

# p99 across selected route using pre-aggregated histogram buckets:
histogram_quantile(
  0.99,
  sum by (le) (
    rate(rs_api_duration_seconds_bucket{
      route="/api/orders/{id}"
    }[5m])
  )
)

# AS attempts per logical request:
sum(rate(rs_introspection_attempts_total[5m]))
/
clamp_min(sum(rate(rs_authn_requests_total[5m])), 1)
```

**Chú ý:** Đây là *schema minh họa*, không phải metrics mặc định của Boot. Một số exporters/versions dùng tên histogram khác, native histograms hoặc labels khác. Thay tên theo `/actuator/prometheus`/metrics pipeline thực tế. Đừng áp `histogram_quantile` lên một counter không có `_bucket/le`.

Muốn p99 **successful requests** phải filter theo result/status policy và không bỏ qua các timeout không có response duration, vì nó có thể làm percentile “đẹp” giả.

## 47. Distributed tracing giúp quy trách nhiệm throughput

Ví dụ logical span tree:

```text
HTTP GET /api/orders/{id} [server]
  oauth.bearer.resolve
  oauth.opaque.introspect
    cache.lookup [L1 miss]
    redis.get [L2 miss]
    POST /oauth/introspect [HTTP client]
  authz.scope
  authz.tenant-membership
  db.orders.select
  response.serialize
```

Tạo custom `oauth.*` spans nếu cần, nhưng bảo đảm:

- AS client URL không chứa `token` trên query.
- Không record Authorization/Basic headers hoặc form body.
- No introspection response PII ở span events.
- Trace IDs không trở thành public authorization tokens.
- Sampling strategy giữ slow traces/error traces mà không tăng quá tải.
- Theo dõi p99 và service saturation từ metrics, **không chỉ một trace mẫu**.
- Trace status/latency phân biệt AS 200 `active:false` (token rejection) với AS 503 (dependency error).

Tracing chi tiết có overhead CPU/memory/network; so sánh throughput với production-like sampling.

## 48. Kịch bản k6 constant-arrival-rate: chuẩn bị

Ví dụ benchmark **chỉ dành cho test/staging**:

```text
BASE_URL = https://rs-staging.example.test
TOKEN = synthetic opaque token known to test AS
ROUTE = /api/orders/101
TARGET_RPS = 500
DURATION = 2m
```

Requirements:

- Token thực sự `active:true` tại test AS và có đúng scope/audience.
- Route và database fixture có resource 101 cho đúng tenant/owner.
- Test AS credentials và user token chỉ ở test environment.
- Không log/commit `TOKEN`.
- Không gọi endpoint làm write/charge ngoài sandbox.
- Client machine có CPU/network đủ phát load.
- Tách warm-up, steady-state và recovery windows.
- Không tự coi `401/403` là successful useful operations.

Benchmark phải xác minh authn mỗi request hoặc cache reuse theo config đang test; nếu token simulator luôn được inject bằng `opaqueToken()`, đó **không** phải wire performance.

## 49. k6 JavaScript: gửi request theo lịch và assert protected success

Một script `k6` đơn giản:

```javascript
import http from "k6/http";
import { check } from "k6";
import { Counter } from "k6/metrics";

const useful = new Counter("useful_business_responses");
const authDenied = new Counter("auth_denied_responses");

export const options = {
  scenarios: {
    steady: {
      executor: "constant-arrival-rate",
      rate: 500,
      timeUnit: "1s",
      duration: "2m",
      preAllocatedVUs: 200,
      maxVUs: 600,
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<150", "p(99)<250"],
    dropped_iterations: ["count==0"],
  },
};

export default function () {
  const response = http.get(
    __ENV.BASE_URL + "/api/orders/101",
    {
      headers: {
        Authorization: "Bearer " + __ENV.TOKEN,
        Accept: "application/json",
      },
      tags: { endpoint: "orders_read" },
      timeout: "3s",
    }
  );

  const ok = check(response, {
    "authorized success": (r) => r.status === 200,
  });

  if (ok) useful.add(1);
  if (response.status === 401 || response.status === 403) {
    authDenied.add(1);
  }
}
```

**Các ngưỡng là minh họa**. `http_req_failed` theo k6 default có thể phân loại `4xx`/`5xx` khác mong đợi và không thay business success counter. `preAllocatedVUs/maxVUs` phải đủ so latency/target rate; `dropped_iterations` có thể khác 0 khi load generator thiếu VUs.

Chạy với biến môi trường test token trong secret runner, **không đưa token lên command logs hoặc artifact**. Có thể dùng `k6 run -e BASE_URL=... -e TOKEN=... benchmark.js` khi thông tin test là synthetic, nhưng trong CI nên dùng secret injection có redaction.

## 50. K6 đo throughput thực, không dùng `rate` làm kết quả

`rate=500` chỉ là target arrivals; script có thể không phát đủ nếu VUs, CPU hoặc network thiếu.

So sánh:

| Quan sát | Ví dụ test | Kết luận |
| --- | ---: | --- |
| Target arrival | 500 RPS | Ý định tạo tải |
| Actual iterations started | 480/s | Generator thiếu tải 4% |
| HTTP responses completed | 470/s | Một phần vẫn in-flight/timeout |
| Authorized HTTP 200 | 455/s | Useful success |
| 401/403 responses | 10/s | Authn/authz denial, cần phân tích fixture |
| 5xx | 5/s | Unexpected/upstream failure |
| Dropped iterations | 20/s | Benchmark invalid để tuyên bố 500 sustainable RPS |

Ví dụ số không nhất thiết cân bằng đúng trên từng cửa sổ 1 giây vì in-flight requests có thể hoàn thành ở cửa sổ sau. Dùng windows đủ dài và trace generator errors.

**Không quảng bá target rate thành achieved rate**.

## 51. Workload mix thực tế thay vì một hot token

Một workload thử:

```text
70% GET /api/orders/{id}      - read, authenticated, owner ACL
20% POST /api/orders          - write, authenticated, idempotency key
 5% wrong-scope valid token   - 403 denial
 3% revoked/unknown token     - 401 denial
 2% AS failure injection      - fail-closed 5xx policy
```

Và token distribution:

```text
50% traffic uses 200 hot tokens
25% traffic uses 2,000 warm tokens
20% traffic uses 20,000 cold tokens
 5% traffic uses distinct new tokens per request
```

Đây là **tỷ lệ minh họa**. Cần lựa chọn theo traces/privacy-preserving distinct-token estimates. Một benchmark chỉ dùng một token `it-hot-A` luôn cache-hit sẽ **quá lạc quan** về AS quota và cardinality; một benchmark mỗi request token mới có thể quá bi quan cho ứng dụng tái sử dụng tokens.

Mỗi token phải có đúng AS fixture, audience, scope và tenant/owner; tránh đo 401 rate rồi gọi đó là useful RPS.

## 52. Kịch bản ramp tới knee/maximum sustainable throughput

Một protocol mẫu:

```text
Phase 0: JVM/DB warm-up and AS connection prewarming
Phase 1:  500 RPS for 5 min (baseline)
Phase 2: 1000 RPS for 5 min
Phase 3: 1500 RPS for 5 min
Phase 4: 2000 RPS for 5 min
Phase 5: 2500 RPS for 5 min
Phase 6: 3000 RPS for 5 min
Phase 7: recovery, observe queues and latency returning to normal
```

Phải chọn durations dựa system state; cache TTL, autoscaling, GC, token expiry và AS DB state có thể cần windows dài hơn. Không test trong môi trường production thiếu giới hạn an toàn/phê duyệt.

Ở mỗi phase ghi **offered / received / useful completed RPS**, p95/p99, queue, CPU/GC, AS QPS/error, DB pool, cache hit/miss, tenant fairness và security-negative outcomes. Stop khi vượt SLO/loại rủi ro, không cố “ép tới crash”.

## 53. Warm-up JIT, pool và cache phải được mô tả minh bạch

Benchmark dễ thiên lệch vì:

- JVM chưa JIT compile hot paths.
- TLS connections chưa warm.
- DB connection pool chưa open.
- AS/token store cache đang cold.
- L1 của pod mới chưa có entries.
- Redis L2 đã warm từ test trước.
- GC chưa bước vào steady pattern.
- Load generator chưa allocate đủ VUs.
- Kubernetes HPA vừa scale thêm pods.

Nên báo hai scenario riêng:

1. **Warm steady-state:** nêu cache hit rate và pods đã warm.
2. **Cold deploy/scale burst:** cache trống và pods mới, ghi khả năng hồi phục.

**Không làm warm-up bằng cách bơm production bearer tokens từ logs.** Dùng test AS và synthetic credentials; warm-up không cấp quyền vô thời hạn.

## 54. Kịch bản AS giảm capacity và failover

Fault injection:

```text
AS normal: latency 20ms, no errors
AS degraded: latency 200ms, 15% 503
AS rate limit: return 429 on excess
AS unavailable: timeouts
Recovery: normal after 2 min
```

Bảo đảm:

- RS **không cấp quyền cho token chưa xác minh**.
- Fresh cache entries chỉ được dùng theo approved TTL/`exp`/revocation policy.
- Expired cache + AS down fail closed.
- Rate limiter/bulkhead giữ queues bounded.
- Không retry `active:false`/AS caller 401 như transient 503.
- Public 503/504 nếu app policy hỗ trợ; không giả mọi AS timeout thành user `401 invalid_token`.
- Client SDK không tạo refresh storm/logouts.
- Đo time-to-recovery khi AS quay lại.
- Tenant B không chịu hết hậu quả của tenant A bơm random tokens nếu có fairness policy.

Fail-closed **có thể làm useful throughput giảm về 0 trên cache misses**. Đây là giới hạn availability có chủ đích, không phải lý do bật fail-open.

## 55. Kịch bản cache flush trong giờ cao điểm

Ví dụ:

```text
Steady 4.000 useful RPS
Safe cache hit rate = 95%
AS calls roughly 200/s (one check, no retries)

Redis L2 flush + pods restart
Safe hit rate temporarily = 0%
AS attempted calls can approach 4.000/s
```

Nếu AS chỉ chịu 800 calls/s, một cache flush làm AS overload nhanh chóng.

Tối ưu/test:

- Stagger deploy/restarts.
- L1/L2 admission và single-flight.
- Per-AS concurrency caps, bounded queues.
- AS autoscaling/resource headroom.
- TTL jitter **rút ngắn**, không vượt max security TTL.
- Load shedding/retry backoff đúng contract.
- Không tạo “active default” để giữ throughput.
- Quan sát cold-start AS QPS, 429/503, tenant p99 và recovery time.

**Sustainable throughput phải tính cold-state resilience**, không chỉ dashboard sau 30 phút cache warm.

## 56. Kịch bản nhiều RS pods và autoscaling

Test với `n=1,2,4,8` replicas cùng workload:

| Replicas | Useful RPS (giả định) | Scale efficiency so với 1 pod 1.000 RPS |
| --- | ---: | ---: |
| 1 | 1.000 | 100% |
| 2 | 1.900 | 95% |
| 4 | 3.300 | 82,5% |
| 8 | 4.200 | 52,5% |

Khi thêm pod không tạo throughput tuyến tính, điều tra AS quota, Redis, DB, gateway, CPU throttling và cache cold.

Đừng scale RS gấp đôi khi AS đã bão hòa và `h` thấp; điều đó có thể tăng AS offered load, làm latency/error tệ hơn. Kiểm HPA **scaling metric**: CPU không luôn phản ánh I/O-bound AS wait. Consider concurrency/queue/SLO driven scaling nếu được platform hỗ trợ và metric đáng tin.

## 57. Bảng báo cáo capacity nên có cả SLO và giới hạn

Một template:

| Chỉ số | Baseline | After optimization | Gate |
| --- | ---: | ---: | --- |
| Offered RPS | 2.000 | 2.000 | Equal workload |
| Useful completed RPS | 1.750 | 1.960 | ≥1.950 |
| p95 end-to-end | 180 ms | 110 ms | ≤130 ms |
| p99 end-to-end | 430 ms | 170 ms | ≤200 ms |
| Unexpected 5xx | 1,0% | 0,1% | ≤0,2% |
| AS attempts/s | 1.500 | 330 | Below AS budget |
| Cache safe hit rate | 20% | 85% | As approved |
| Expired cache accepts | 0 | 0 | **0 mandatory** |
| Wrong-tenant data leak | 0 | 0 | **0 mandatory** |
| Revocation visibility | 1s | 4s | ≤5s policy |
| DB pool pending | 40 | 9 | Stable/bounded |
| CPU throttling | high | low | Within capacity |

Tất cả số **ví dụ**, không phải số thực của hệ thống. Ghi workload IDs, source commit, image, JVM/Boot versions, AS config, TTL/revocation policy, test timestamp/topology, number of pods, input generator hardware và confidence sample size.

Không được “đánh đổi” hai hàng security mandatory lấy p99 tốt hơn.

## 58. Tiêu chí chấp nhận optimization

Một thay đổi gọi là cải thiện throughput khi:

1. **Useful RPS** tăng hoặc giữ ở load target.
2. `p95/p99` và error budget đạt.
3. AS/DB/Redis không bị overload trong steady/cold/partial outage.
4. Connection/threads/queues bounded.
5. Cache `exp` và revoke-to-deny SLO còn đúng.
6. Audience/scope/tenant/owner checks không bị bỏ.
7. AS caller trust/keys/DPoP/mTLS binding đúng.
8. Không có unauthorized success trong negative suites.
9. Logs/traces không chứa raw token/secret/PII.
10. Tài liệu vận hành và rollback/canary đã cập nhật.

**Một tăng throughput trong benchmark giả lập không đủ chứng minh ứng dụng an toàn và nhanh trên production.** Phải có error budget, release gates và regression benchmark.

## 59. Cost của security controls và lý do không “vô hiệu chúng cho nhanh”

Một số “optimization” sai:

```text
Remove Bearer filter on /api/**.
Skip audience verification on cache hits.
Share token cache across all AS callers.
Accept expired cached active if AS down.
Use client-supplied X-Tenant-Id as authorization proof.
Return 200 without owner/ACL to avoid DB query.
Retry AS 503 indefinitely.
Disable TLS hostname checks because introspection errors.
Disable all rate limits and logging.
```

Những thay đổi này có thể khiến benchmark đạt RPS đẹp vì **đã bỏ nghĩa vụ bảo mật hoặc bỏ xử lý đúng**. Tối ưu đúng cần **mua năng lực** bằng connection reuse, AS scaling, cache bounded, batching hợp lệ, query indexing, token-state partitioning, load shedding, code profiling và observability.

**Fast-but-unauthorized không phải throughput thành công.**

## 60. So sánh opaque introspection và JWT local validation từ góc RS throughput

| Trục | Opaque introspection | JWT local signature validation |
| --- | --- | --- |
| Remote AS call mỗi request | Thường có nếu chưa cache | Thường không, khi keys còn local |
| Local CPU | Filter/parsing/claims mapping; HMAC cache index | Cryptographic verification, claims parsing |
| AS quota dependency | Rõ khi cache miss | Thấp hơn trong hot verification path |
| Live revocation | Có thể phản ánh mới tùy AS/cache | Thường cần state check/event/short expiry |
| Failure when AS down | Misses fail closed | Có thể tiếp tục nếu keys/claims còn valid và policy cho phép |
| Claim privacy | AS có thể trả projection theo RS | Payload JWT không mã hóa thường đọc được |
| Local throughput ceiling | Có thể AS/HTTP pool/DB | Có thể CPU/crypto/DB |
| Ops complexity | HTTP clients, caller credentials, cache, retries | JWKS/key rotation, issuer/aud verification |

Không kết luận JWT luôn có useful throughput cao hơn: JWT vẫn phải kiểm audience, scopes, tenant ACL, signature và có thể cần revocation store. Một hệ thống dùng JWT **nhưng vẫn introspect mọi request** vẫn chịu remote call cost.

Token format là quyết định kiến trúc/bảo mật, không đổi chỉ để lấy một con số benchmark.

## 61. Bài toán capacity tổng hợp: RS 5.000 RPS có khả thi?

Một hệ thống mục tiêu:

```text
Target useful requests               5.000 RPS
Average introspection points         1,2 / API request
Safe fresh cache hit                  85%
AS HTTP attempts per miss            1,1
AS sustainable capacity              1.200 calls/s
Reserved AS headroom                 30%
RS end-to-end response mean          90ms
API p99 SLO                          200ms
```

AS attempts theo mô hình:

\[
\lambda_{\mathrm{AS}} =
5.000\times1{,}2\times(1-0{,}85)\times1{,}1
=990\ \mathrm{calls/s}
\]

Giới hạn sử dụng AS sau khi giữ 30% headroom:

\[
T_{\mathrm{AS,budget}}=1.200\times(1-0{,}30)=840\ \mathrm{calls/s}
\]

Với traffic mix/AS hit rate giữ nguyên, safe target tính từ AS budget:

\[
T_{\mathrm{API,AS-budget}} =
\frac{840}{1{,}2\times0{,}15\times1{,}1}
\approx4.242\ \mathrm{RPS}
\]

**Kết luận:** 5.000 RPS **vượt ngân sách AS 840 calls/s**, dù chưa vượt AS raw sustainable capacity 1.200 calls/s. Cần giảm số AS attempts hợp lệ (connection/cache/single-flight), tăng AS capacity, thay fan-out/trust architecture có kiểm soát hoặc điều chỉnh SLA/headroom với chủ sở hữu.

Little’s Law ở 4.242 RPS và 90ms mean end-to-end:

\[
N_{\mathrm{API}}\approx4.242\times0{,}09\approx382\ \mathrm{inflight}
\]

Đây là in-flight trung bình, **không** phải số threads cần đặt. Kết quả không khẳng định p99 sẽ đạt: cần benchmark end-to-end, AS/DB/pool queues và traffic spikes.

## 62. Case study: tăng replicas nhưng useful RPS không tăng

Một đội vận hành thấy:

```text
Pods:            2 -> 8
RS CPU average:  40% -> 25%
Completed RPS:   3.200 -> 3.350
AS 429:          0% -> 8%
AS pool wait:    5ms -> 110ms
API p99:         120ms -> 600ms
```

Đây là **dữ liệu tình huống giả định**, không phải benchmark thực.

Chẩn đoán:

1. CPU RS rảnh nhưng outbound AS pool wait/AS 429 tăng.
2. AS đang là shared bottleneck.
3. Scale RS tạo thêm AS callers/retries và L1 cold caches.
4. Retry có thể làm offered AS load tăng cao.
5. Tăng RS pods tiếp thường không giúp useful RPS.

Khắc phục:

- Bảo toàn AS caller credentials/tenant partitions.
- Bounded per-AS concurrency và giảm retries.
- Đo cache reuse distribution, single-flight và cold-start.
- Tăng AS capacity/hạ tầng token store nếu phù hợp.
- Dùng L2 cache scoped nếu security budget cho phép.
- Chạy lại load test ở cùng workload, thêm AS 429 và p99 gate.
- **Không bỏ xác minh token** để khiến RPS tăng.

Bài học: **thêm RS pods chỉ tăng throughput khi bottleneck là RS chứ không phải dependency dùng chung.**

## 63. Case study: cache tăng RPS nhưng vô tình vượt tenant boundary

Một system Orders/Billing dùng cùng AS. Trước optimization:

```text
Orders caller + T -> active:true, scope=orders:read
Billing caller + T -> active:false
```

Sau optimization, cache Redis dùng key chỉ `SHA256(T)`. Billing nhận Orders `active:true` từ cache, số AS calls giảm mạnh, dashboard báo throughput tăng 40%.

Lỗi:

- Cache key bỏ introspection caller/resource profile.
- Cached principal/authorities của Orders được Billing reuse.
- Wrong audience/tenant validation có thể bị bỏ ở hit path.
- Security data leak nhưng p50 và cache hit rate “đẹp”.

Bộ kiểm thử cần:

1. Stub AS cho cùng T với khác caller A/B.
2. Seed Orders result.
3. Billing request phải deny và không thấy `SCOPE_orders:read`.
4. Đảo thứ tự requests; kết quả không đổi.
5. Test cache hit vẫn kiểm audience, tenant/owner/ACL.
6. Cache key dùng HMAC với secret và scoped issuer/RS/caller.
7. Positive TTL bounded bởi `exp`, không cho stale result.
8. Audit/anomaly detection không ghi raw token.

**Giá trị throughput chỉ hợp lệ nếu tất cả security invariants vẫn đúng.**

## 64. Ma trận 80 tình huống kiểm thử throughput Resource Server

| # | Tình huống | Cần chứng minh |
| --- | --- | --- |
| 1 | Một client gửi 500 requests/s | Offered và completed RPS được phân biệt |
| 2 | 500 VUs closed-loop khi RS chậm | Offered RPS có thể giảm, không suy capacity |
| 3 | Constant-arrival-rate 500/s | Generator có đủ VUs và zero/đúng budget dropped iterations |
| 4 | Generator CPU saturated | Không công bố target rate là achieved rate |
| 5 | p50 nhanh, p99 vượt SLO | Sustainable throughput không được tuyên bố đạt |
| 6 | Peak responses/s gồm 70% 401 | Useful authorized throughput không bị thổi phồng |
| 7 | AS `active:false` thường xuyên | Authn deny có phân loại, không coi AS outage |
| 8 | Valid token, đúng scope/ACL | Có positive protected 2xx |
| 9 | Valid token thiếu scope | 403, không side effect |
| 10 | Wrong audience token | Deny, không tính business success |
| 11 | Wrong issuer token | Deny, không reuse cache sai issuer |
| 12 | Token expired | Deny, không cache hit quá `exp` |
| 13 | Token revoked khi L1 hit | Revoke visibility theo SLO |
| 14 | Cached token, user mất tenant membership | Current authorization phải deny |
| 15 | Cached token, owner changed | ACL đúng theo policy freshness |
| 16 | 1 RS pod baseline | RPS/CPU/AS/DB metrics rõ |
| 17 | 2 RS pods | Scale efficiency đo được |
| 18 | 4 RS pods | Shared AS/DB saturation được nhận diện |
| 19 | 8 RS pods, AS 429 tăng | Không kết luận RS scale tuyến tính |
| 20 | One pod removed | Headroom và p99 vẫn trong target nếu cam kết |
| 21 | HTTP client mới mỗi request | Connection/TLS churn được đo |
| 22 | Shared HTTP client | Reuse connections, correct AS Basic credentials |
| 23 | Pool maximum quá thấp | Queue wait/p99 tăng có thể quan sát |
| 24 | Pool maximum quá cao | AS overload được giới hạn bằng global budget |
| 25 | Connection acquire timeout | Bounded wait/fail closed |
| 26 | AS connect timeout | Bounded deadline, no principal |
| 27 | AS read timeout | Bounded deadline, no principal |
| 28 | AS HTTP 401 caller secret sai | Không user-token refresh storm |
| 29 | AS HTTP 429 | Bounded retry, không forward quota semantics mù |
| 30 | AS HTTP 503 | Fail closed, correct dependency error contract |
| 31 | AS `active:false` | Không retry như transient failure |
| 32 | AS circuit breaker OPEN | Không authenticated fallback |
| 33 | Global AS inflight saturated | RS backpressure/load shedding có giới hạn |
| 34 | Local per-client quota exceeded | Rate limit 429 đúng API policy |
| 35 | Tenant A high traffic, B normal | B success/p99 không bị noisy-neighbor phá ngoài SLO |
| 36 | Client-controlled `X-Tenant-Id` | Không bypass admission/security quotas |
| 37 | Random bearer token flood | AS load/rate limits bounded |
| 38 | Positive cache disabled | AS call rate tương ứng request/miss model |
| 39 | Safe L1 hit | Không tạo AS HTTP call |
| 40 | L1 miss, L2 hit | L2 RTT đo; no AS call |
| 41 | L1/L2 miss | AS request đúng token/AS caller |
| 42 | Cache hit rate tăng khi token reuse nhiều | AS attempts giảm đúng mô hình |
| 43 | Unique token mỗi request | Cache không được báo hit giả |
| 44 | Same token different AS callers | Không reuse wrong projection |
| 45 | Same token different tenants | Đúng tenant-bound/global policy |
| 46 | Same token Orders/Billing | Không cross-resource cached principal |
| 47 | Cached entry missing `exp` | Không cache vô hạn |
| 48 | Cached `exp` imminent | TTL còn lại không vượt `exp` |
| 49 | Cache hit liên tục | Không reset positive absolute expiry |
| 50 | L2 entry copied to L1 | Absolute `notAfter` được giữ |
| 51 | Redis outage + L1 fresh | Dùng chỉ khi security policy cho phép |
| 52 | Redis outage + expired L1 | Fail closed nếu AS unavailable |
| 53 | AS outage + all caches cold | No unauthorized success |
| 54 | 100 concurrent misses same token/context | Single-flight reduces AS fan-out |
| 55 | 100 misses different trust contexts | Không coalesce sai |
| 56 | Inflight AS active response after revoke | Không cache resurrection ngoài policy |
| 57 | Redis restore old snapshot | Expired/revoked state không tự được active |
| 58 | Caffeine L1 overflow | Bounded memory/eviction, no safety bypass |
| 59 | Redis p99 worsens | Cache benefit đánh giá trên total latency |
| 60 | JVM GC pause spike | JFR/GC metrics liên hệ p99 |
| 61 | Container CPU throttling | Resource limit và CPU run queue đo được |
| 62 | Servlet busy threads | Blocked AS/DB waits có metric |
| 63 | WebFlux event loop blocked | Có negative test/metrics |
| 64 | Virtual threads with AS bottleneck | RPS không tự tăng nếu AS quota giữ |
| 65 | DB pool exhausted | Authz/business queue, timeout bounded |
| 66 | Query thiếu tenant predicate | Security test fail dù nhanh hơn |
| 67 | Same resource ID A/B | No cross-tenant response cache |
| 68 | Response size tăng 100 lần | Egress/serialization ceiling đo được |
| 69 | Logs include Bearer token | Privacy gate fails |
| 70 | Tracing 100% vs production sampling | Observability overhead được tách |
| 71 | AS latency 200ms in fault test | RS p99 và in-flight/bulkhead được kiểm |
| 72 | AS 503 causes 3 retries | Retry amplification được cảnh báo |
| 73 | Cache flush at peak load | Cold-AS spike bounded or degraded safely |
| 74 | New RS pods cold-cache | Autoscale/cold start được đo |
| 75 | One AZ fails, AS cross-region | Failover headroom/p99/correctness |
| 76 | SecurityFilterChain bypass during benchmark | Test fail, không tính useful RPS |
| 77 | `opaqueToken()` MockMvc injection | Không coi đây là remote wire test |
| 78 | DPoP cached token without valid proof | Reject despite throughput temptation |
| 79 | mTLS token wrong certificate | Reject despite cached active |
| 80 | Sustained target RPS + p99 + success + all negative tests | Chính thức xác nhận sustainable throughput |

Ma trận là **kế hoạch bảo đảm chất lượng**, không phải 80 test methods chỉ assert `status().isOk()`. Mỗi hàng cần môi trường và oracle phù hợp: unit/MockMvc/WireMock, database/Redis integration, k6 open-loop, gateway E2E hoặc chaos. Số liệu performance phải gắn cùng workload/AS config/TTL/security policy.

## 65. Checklist production trước khi tăng throughput

### Định nghĩa và đo lường

- [ ] Đã phân biệt offered, received, completed, useful authorized và business throughput.
- [ ] Có SLO throughput **đi kèm** p95/p99, error budget, security gates.
- [ ] Có baseline chuẩn và benchmark đủ warm-up/steady/recovery.
- [ ] Generator đủ VUs, theo dõi dropped iterations và scheduling lag.
- [ ] Đã đo p99 ở client, RS, AS, Redis/DB và pool queues.
- [ ] Không cộng p99 từng tầng thành p99 end-to-end.
- [ ] Có authn/cache/AS attempts và business success metrics tách biệt.
- [ ] Trace/metrics labels không chứa Bearer token/secret/PII.
- [ ] Có stable reference hardware, JVM/Spring versions, DB size, workload mix.
- [ ] Có capacity headroom khi một pod/AZ mất và khi cache cold.

### Resource Server và downstream

- [ ] Đúng `SecurityFilterChain`, route matcher, Bearer authentication và method-security rules.
- [ ] HTTP client/connection pool được reuse, TLS server verification đầy đủ.
- [ ] Pool acquire/connect/read/total deadline bounded, phù hợp API SLO.
- [ ] Có per-AS in-flight limit, retry budget, circuit breaker theo error categories.
- [ ] Không retry `active:false`, AS caller 401 với cùng credential hoặc cứ retry vô hạn 503.
- [ ] Servlet threads/WebFlux event loops/virtual threads phù hợp drivers và workload.
- [ ] CPU/GC, cgroup throttling, heap, request queues được theo dõi.
- [ ] DB owner/tenant/ACL queries có index và không bị bỏ để tăng RPS.
- [ ] Bounded rate limiter/load shedding theo trusted identity context.
- [ ] Noisy neighbor tenants không phá shared capacity ngoài SLO.

### Cache và security posture

- [ ] Introspection `exp` là hard cap nếu có; thiếu exp không là infinite validity.
- [ ] Positive TTL bounded theo revoke/claim freshness và clock skew budget.
- [ ] Cache hit không gia hạn positive validity.
- [ ] L1/L2 giữ absolute `notAfter` và đúng issuer/RS caller projections.
- [ ] Cache key không chứa raw bearer token và không trộn trust contexts.
- [ ] Membership/decision/HTTP response caches có tenant/subject/resource/ACL scope.
- [ ] Single-flight có bounded waiters và context-scoped key.
- [ ] Revocation/invalidation không bị in-flight stale response hồi sinh.
- [ ] AS/cache outage không tạo default authenticated principal.
- [ ] DPoP/mTLS proof được kiểm **mỗi request** nếu profile dùng sender binding.
- [ ] `401/403` và AS errors được phân loại đúng theo RFC 6750/7662.

### Kiểm thử và rollout

- [ ] Có positive verified-token tests và negative expired/revoked/wrong-audience/tenant tests.
- [ ] Có AS HTTP stub test thực: Bearer filter → RFC7662 POST, không chỉ `opaqueToken()` mock.
- [ ] Có k6 open-loop/closed-loop với token distribution gần production.
- [ ] Có tests cold cache, AS 429/503, timeouts, Redis failure, burst, failover.
- [ ] Có regression gate tránh caching wrong AS projection/cross-tenant data.
- [ ] Security owner phê duyệt mọi thay đổi TTL/revoke window.
- [ ] Metrics/alerts phân biệt AS timeout và token inactive.
- [ ] Có canary, rollback, capacity worksheet và incident runbook.
- [ ] Không deploy benchmark-only auth bypass hoặc debug credential logs.
- [ ] Chỉ công bố capacity sau sustained load với p99, error, resource và correctness đạt.

## 66. Câu hỏi tự kiểm tra

**1. Throughput Resource Server là gì?**  
Số operations/requests hoàn thành trong một đơn vị thời gian, nhưng capacity cần phân biệt requests hợp lệ và hữu ích với mọi HTTP responses.

**2. 10.000 concurrent users có đồng nghĩa 10.000 RPS không?**  
Không; concurrency, request arrival rate và response time khác nhau.

**3. Little’s Law áp dụng thế nào?**  
Ở steady state, `N≈λ×W`; nó mô tả in-flight trung bình, không trực tiếp chỉ số thread nên đặt.

**4. Vì sao peak RPS không phải sustainable throughput?**  
Peak có thể đi cùng p99, error rate hoặc queues vượt SLO và không duy trì được.

**5. Vì sao 100.000 HTTP 401/s không chứng minh useful throughput 100.000 RPS?**  
401 là các request bị từ chối, không phải business operations thành công.

**6. Nếu AS quota 800 calls/s, hit 80%, 1 attempt/miss và 1 check/request thì ceiling AS-limited gần bao nhiêu?**  
Khoảng `800/0,20=4.000 RPS` nếu không bottleneck khác.

**7. Tăng RS pods có luôn làm throughput tuyến tính không?**  
Không, vì AS/DB/Redis/gateway dùng chung và cache cold/retry.

**8. Pool lớn hơn có luôn nhanh hơn không?**  
Không; nó có thể làm AS/DB bão hòa, tăng queue và tail latency.

**9. WebFlux hoặc virtual threads có xóa AS HTTP latency không?**  
Không; nó chủ yếu thay cơ chế chờ/tài nguyên thread.

**10. Closed-loop load test có thể khiến kết quả quá lạc quan thế nào?**  
Khi server chậm, clients chờ và tự giảm offered RPS, che overload.

**11. `dropped_iterations` của k6 có ý nghĩa gì?**  
Một số scheduled iterations không được khởi chạy; cần kiểm VU allocation/generator và SUT latency trước khi công bố target đạt.

**12. `http.server.request.duration` dùng đơn vị nào trong OpenTelemetry?**  
Giây (`s`), là histogram inbound HTTP server request durations.

**13. Cached token `active:true` có bỏ owner/ACL check được không?**  
Không, token state và domain authorization là facts khác nhau.

**14. RFC 7662 yêu cầu gì với introspection response có `exp`?**  
Không cache response quá thời điểm expiry.

**15. Cache key theo raw token hoặc HMAC(T) luôn đủ không?**  
Không, vì AS có thể trả projection khác theo issuer/RS caller/resource/tenant context.

**16. AS outage và cache đã hết hạn xử lý sao?**  
Fail closed, không tạo principal có quyền từ state cũ.

**17. Có retry AS `active:false` để tăng throughput không?**  
Không; đó là token rejected, retry tăng load vô ích.

**18. Kết quả p50 đẹp nhưng p99 xấu có thể do đâu?**  
AS misses, pool waits, GC pauses, Redis p99, DB locks, retries, CPU throttling hoặc cold connections.

**19. Có nên tăng TTL từ 5s lên 60s để đạt RPS target?**  
Chỉ khi security owner phê duyệt freshness/revocation budget và tests xác nhận; không làm tự động.

**20. Quy tắc cốt lõi?**  
**Chỉ tính throughput hữu ích khi request được xác thực/ủy quyền đúng; đo throughput cùng p99, error và tài nguyên; tối ưu bottleneck bằng phương pháp an toàn, không đổi lấy quyền truy cập trái phép.**

## 67. Runbook khi Resource Server giảm throughput đột ngột

1. **Khoanh vùng:** API route, version, region, tenant-tier, thời điểm deploy/rotation/scale và khoảng lỗi.
2. **Phân biệt:** offered RPS giảm, received RPS giảm, useful RPS giảm hay 401/429/503 tăng?
3. **Đối chiếu p99:** client, gateway, RS server span, outbound AS client span, DB/Redis.
4. **Kiểm generator/traffic:** thực sự có load tăng hay bot token-invalid flood? Không log raw token.
5. **AS trạng thái:** active/inactive ratio, 429/5xx, caller 401, CPU/database/quota, p99.
6. **RS pools:** HTTP AS pool pending, active connections, total deadlines, servlet threads/event loops.
7. **Cache:** hit/miss/evictions, cold start, L1/L2 outage, TTL/`exp`, wrong AS context hit.
8. **JVM/infra:** CPU throttling, heap/GC, thread lock contention, network/TLS errors, DB pool.
9. **Retries:** actual AS attempts per miss, circuit breaker/bulkhead state, SDK token-refresh storms.
10. **Tenant fairness:** một tenant có làm shared capacity bão hòa không? Chỉ dùng trusted identifiers.
11. **Mitigation:** giảm retry/burst, load shed đúng contract, rollback deployment, AS capacity/failover hoặc connection pooling theo kế hoạch.
12. **Không mitigation bằng fail-open:** không bỏ `active`/audience/tenant/ACL hoặc dùng expired cache để cứu p99.
13. **Xác minh phục hồi:** useful RPS và p99 đạt, 5xx/429 giảm, AS stable, security-negative tests pass.
14. **Post-incident:** bổ sung regression load/chaos, capacity headroom, AS/cache/RS SLO và caller-safe observability.

## 68. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS–AS introspection, `active` và cache/revocation tradeoff.
- [RFC 7662 `2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): POST form-token và AS caller authentication.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): `active:true/false`, per-RS caller projections.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): hard `exp` cache limit, revoke liveness.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer HTTP scheme, error challenges và credential handling.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoke semantics, token/grant considerations.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): resource/issuer restrictions, security practices.
- [RFC 8707 — OAuth 2.0 Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html): audience/resource targets.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens and per-request proofs.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): filter/authentication pipeline, introspector and scope mapping.
- [Spring Security — Servlet OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): authentication and Bearer token architecture.
- [Spring Security — MockMvc OAuth2 Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` injection, distinction from HTTP introspection.
- [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive introspection and resource server.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): HTTP server/client instrumentation, Micrometer/observations.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): observation registry and tracing integration.
- [OpenTelemetry — HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): `http.server.request.duration` and `http.client.request.duration` in seconds.
- [OpenTelemetry — HTTP Spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): server/client span semantics.
- [Grafana k6 — Constant Arrival Rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): open-model request scheduling.
- [Grafana k6 — Arrival-rate VU Allocation](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/arrival-rate-vu-allocation/): `preAllocatedVUs` and load-generator sizing.
- [Grafana k6 — Dropped Iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/): detect missing scheduled load.
- [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/): performance gates/CI.
- [Caffeine — Eviction Policies](https://github.com/ben-manes/caffeine/wiki/Eviction): expire-after-write/access and cache limits.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): bounded key lifetimes.
- [WireMock — HTTP Fault Simulation](https://wiremock.org/docs/simulating-faults/): AS latency/error injection.
- [Little’s Law — Queueing Theory](https://en.wikipedia.org/wiki/Little%27s_law): stable average in-flight operations, `N=λW`.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny-by-default and object ACL.
- [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): tenant separation and trustworthy context.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): token/secret/PII log redaction.

> **Ghi nhớ:** **Throughput Resource Server phải đo bằng useful authorized business operations/s trong một workload xác định, không bằng số VUs, target RPS hay số responses nhanh mà chủ yếu là 401/503.** Khi dùng opaque token, Spring Security thường phải introspect với AS nên useful throughput có thể bị giới hạn bởi **AS quota, remote latency, HTTP pool/concurrency, cache hit rate và số RS hops**, rồi chuyển sang CPU/DB/Redis khi AS được tối ưu. Định lượng bằng offered/completed RPS, Little’s Law, p95/p99, AS attempts/miss, cache age và security-negative tests; kiểm bằng k6 open-loop, WireMock, Actuator/OpenTelemetry và load scenarios cold/steady/burst/outage. **Không tăng throughput bằng cách bỏ Bearer validation, issuer/audience/scope/tenant/owner checks, chia sẻ sai cache hoặc chấp nhận token expired khi AS down. Sustainable throughput chỉ có giá trị khi correctness, revocation, privacy và fail-closed vẫn đúng.**



