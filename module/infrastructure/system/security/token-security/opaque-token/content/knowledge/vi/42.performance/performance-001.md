# Chi phí remote introspection trong OAuth 2.0 opaque token: độ trễ, tải hệ thống và tối ưu an toàn

> **Chương:** Performance  
> **Bài học:** Chi phí remote introspection  
> **Phạm vi:** OAuth 2.0 opaque access token, Resource Server (RS), Authorization Server (AS), RFC 7662 Token Introspection, Spring Security Resource Server, HTTP/TLS, caching, resilience, capacity planning và quan sát hiệu năng.  
> **Mục tiêu:** Lượng hóa được remote introspection ảnh hưởng đến **latency, throughput, concurrency, tail latency, tải Authorization Server và chi phí vận hành**; biết thiết kế thử nghiệm đo lường; áp dụng connection pooling, timeout, bounded retry và cache theo `exp`/revocation/tenant context mà **không đánh đổi thành xác thực fail-open**.

## 1. Remote introspection đắt ở chỗ nào?

Opaque access token thường là chuỗi mà Resource Server **không tự suy ra trạng thái hợp lệ và quyền truy cập chỉ bằng cách đọc nội dung token**. Khi cần ra quyết định, RS gửi token đến AS để lấy trạng thái qua giao thức introspection.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders Resource Server
    participant N as Network/TLS
    participant A as Authorization Server
    participant D as Token state store

    C->>R: GET /orders with Bearer T
    R->>N: POST /introspect (T, RS credentials)
    N->>A: HTTP request
    A->>D: Lookup/validate token and policy
    D-->>A: Token state, scopes, audience, expiry
    A-->>N: 200 active true/false
    N-->>R: Introspection response
    R->>R: Check audience, scope, tenant and ACL
    R-->>C: Authorized data or denial
```

Một request nghiệp vụ tưởng như chỉ cần **truy vấn một database cục bộ** có thể phải đợi thêm một cuộc gọi HTTP, kết nối/TLS, queue trên AS, truy vấn token store, JSON serialization và response qua mạng.

Chi phí không chỉ là **CPU**. Nó gồm **thời gian chờ**, **connection pools/threads**, **network egress**, **AS capacity**, **hạ tầng cache** và **rủi ro phụ thuộc một dịch vụ khác trên critical path**.

## 2. Chính xác RFC 7662 quy định điều gì?

[RFC 7662 `2.1](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1) mô tả RS gửi introspection HTTP **POST** dạng `application/x-www-form-urlencoded`, chứa trường `token` và có thể có `token_type_hint`.

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <introspection-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"],
  "exp": 1893499200
}
```

**Không được suy HTTP 200 là token active**: AS cũng có thể trả HTTP 200 `{"active":false}`. Không nên retry khi token inactive chỉ vì mục tiêu cải thiện success rate.

AS xác thực **introspection caller** của RS; AS HTTP 401 do caller credential sai khác với `active:false`. TLS server validation, caller credentials và privacy của response vẫn bắt buộc khi tối ưu performance.

## 3. Mô hình chi phí của một API request

Một mô hình gần đúng:

\[
L_{\text{API}} \approx L_{\text{edge}} +
L_{\text{authn}} +
L_{\text{authorization}} +
L_{\text{business}} +
L_{\text{response}}
\]

Trong đó, nếu RS thực hiện introspection đồng bộ trên critical path:

\[
L_{\text{authn}} =
L_{\text{pool-wait}} + L_{\text{connect}} + L_{\text{TLS}} +
L_{\text{network}} + L_{\text{AS-queue}} +
L_{\text{AS-validate}} + L_{\text{parse}}
\]

Đây là **mô hình định tính để tìm bottleneck**, không phải công thức cho mọi HTTP client. Với keep-alive, `L_connect` và `L_TLS` trên mỗi request có thể rất nhỏ; với cache hit, phần remote path có thể được bỏ qua; một số giai đoạn song song sẽ không cộng tuyến tính.

Cần đo từng phần bằng timestamps/tracing. Chỉ lấy một con số `p95 latency` của API rồi suy tất cả do AS là kết luận không có cơ sở.

## 4. Vì sao opaque token thường tạo network hop?

Opaque token không nhất thiết là mã ngẫu nhiên duy nhất hoặc luôn lưu trong một bảng SQL: hình thức token và cách AS xử lý là **chi tiết implementation**. Tuy nhiên RS không nên tự giải mã token không có hợp đồng tự xác thực; nó dùng AS như nguồn tin về `active`, `scope`, `aud`, `exp` và metadata liên quan.

Trong cấu hình Spring Security Resource Server sử dụng `OpaqueTokenIntrospector`, nếu **không có cache/decorator được tự triển khai**, việc xác minh Bearer token thường phải gọi introspection cho **mỗi request cần authentication**. Tài liệu Spring Security nêu mô hình kiểm trạng thái với AS ngay mỗi request và cho phép tùy biến introspector; đừng ngầm mặc định Boot tạo cache token cho bạn.

Điều này làm độ trễ AS nằm trên đường xử lý request, và mọi RS pods cùng chia sẻ tải đến AS. Nếu AS gặp sự cố, RS không có nguồn xác minh mới, trừ khi có một entry đã xác minh còn hợp lệ theo cache/security policy.

## 5. Ví dụ độ trễ: không cache và có cache

Giả sử một endpoint Orders trong môi trường test có các con số **minh họa**, không phải benchmark thực tế:

| Thành phần | Không cache | Cache hit |
| --- | ---: | ---: |
| Gateway + routing | 4 ms | 4 ms |
| Remote introspection + parse | 42 ms | 0 ms |
| Local cache lookup/parse | 0 ms | 0,4 ms |
| Domain authorization | 5 ms | 5 ms |
| DB/business work | 25 ms | 25 ms |
| Response serialization | 3 ms | 3 ms |
| **Tổng xấp xỉ** | **79 ms** | **37,4 ms** |

Một cache hit giảm từ khoảng 79 xuống 37,4 ms trong giả định này. Nhưng không thể nói “mọi request nhanh gấp 2” nếu cache hit rate thấp, AS tail latency tăng, cache remote Redis mất 5–10 ms hoặc đường business không đồng nhất.

Và **latency trung bình không nói hết tail latency**: các request xảy ra khi AS/connection pool đang quá tải có thể chậm hơn hàng chục lần.

## 6. Đừng cộng trực tiếp p95 của nhiều tầng

Một sai lầm đo lường:

```text
p95 authn = 80ms
p95 DB = 60ms
=> p95 API = 140ms
```

Điều này **không đúng như một phép biến đổi percentiles**. Percentile của tổng biến ngẫu nhiên phụ thuộc tương quan và phân bố của các thành phần. Với chuỗi đồng bộ, latency từng request có thể cộng; nhưng `p95(X+Y)` không bằng `p95(X)+p95(Y)` nói chung.

Cách làm đúng:

- Trace từng end-to-end request.
- Record duration theo tầng cho **cùng một correlation ID**.
- Tính lại distribution từ các tổng thực.
- Đo `p50`, `p90`, `p95`, `p99`, `max` có đủ samples.
- Phân loại cache hit/miss, AS response type, endpoint, region.
- Phân biệt cold-start handshake và keep-alive warm pool.
- Theo dõi queue wait khi saturation.

SLO phải dựa trên **end-user observable latency**, không chỉ AS service time.

## 7. Chi phí upstream QPS: mô hình nền tảng

Gọi:

- `λ_api`: request rate cần OAuth authentication (RPS).
- `h`: xác suất introspection cache hit **có thể reuse an toàn**.
- `n`: số điểm introspection trên mỗi logical request, nếu nhiều RS hops.
- `a`: số HTTP introspection attempts trung bình **trên một miss**, gồm retries.

Một xấp xỉ khi các hops độc lập, cùng rate/cache policy:

\[
\lambda_{\text{AS}} \approx \lambda_{\text{api}} \times n \times (1-h) \times a
\]

Nếu chỉ có một RS, không cache, không retry: `h=0,n=1,a=1` nên `λ_AS ≈ λ_api`.

**Đây là mô hình capacity, không phải định luật chính xác**: các tenants, cache hit rate, AS retries, gateway authentication và fan-out có thể không giống nhau; một vài requests có 0 hoặc nhiều token checks. Phải dùng metric thực để hiệu chỉnh `n`, `h` và `a`.

## 8. Ví dụ 5.000 RPS và cache hit rate

Giả định `λ_api=5.000 RPS`, một RS cần introspection mỗi request, không retry:

| Cache hit rate | AS requests/s | Phần tải AS so với không cache |
| --- | ---: | ---: |
| 0% | 5.000 | 100% |
| 50% | 2.500 | 50% |
| 90% | 500 | 10% |
| 95% | 250 | 5% |
| 99% | 50 | 1% |
| 99,9% | 5 | 0,1% |

Đây chỉ là phép tính tải **trong trường hợp request distribution cho phép reuse**. Hệ thống có 5.000 RPS nhưng mỗi request dùng **một access token mới**, cache có thể gần như không hit. Ngược lại, một mobile client tái sử dụng token trong vài phút có thể tạo nhiều hits.

Đừng hứa 99% cache hit trước khi đo **token reuse distribution, TTL, số issuers, RS caller projection và request patterns**.

## 9. Nhiều Resource Servers tạo nhiều introspection calls

Kiến trúc:

```text
Client -> Gateway -> Orders -> Billing -> Shipping
```

Nếu mỗi service nhận/kiểm cùng bearer token bằng remote introspection, và mỗi hop yêu cầu AS riêng, một logical request có thể tạo nhiều calls.

Giả định mỗi service remote check mất 35 ms và các calls **nối tiếp trên critical path**:

```text
Gateway introspection     +35ms
Orders introspection      +35ms
Billing introspection     +35ms
Shipping introspection    +35ms
-------------------------------
Remote authn portion     ~140ms
```

Nếu 3 services thực hiện song song, latency sẽ khác. Không thể bỏ xác minh ở downstream chỉ vì gateway đã kiểm: điều đó đòi hỏi **rõ trust boundary, authenticated workload identity, audience/delegation semantics và khả năng chống spoofed identity headers**.

Không nên chuyển cùng raw bearer token qua mọi backend khi chưa xác định token audiences, least privilege và threat model. Đừng tối ưu performance bằng cách bỏ bảo vệ của downstream.

## 10. Vì sao tail latency và jitter tăng mạnh?

AS có thể có `p50=12ms` nhưng `p99=300ms` vì:

- Network congestion và cross-region latency.
- TLS handshake khi connection churn.
- Connection pool cạn, queueing.
- AS thread/event-loop/CPU saturation.
- Token store/query cache miss, DB locks hoặc replication lag.
- HSM/KMS/token cryptography khi cần.
- GC pauses, autoscaling/cold start.
- Per-client AS rate limiting.
- Retry/backoff của RS hoặc gateway.
- Request bursts đồng thời khi cache entry hết hạn.

Một API có business p99 100 ms có thể vượt SLO khi một remote introspection p99 lớn hơn 200 ms nằm trên critical path.

Hãy đo **histograms** và concurrency thay vì chỉ `avg`; một số “tối ưu nhanh nhất ở trung bình” vẫn làm tail xấu hơn vì mở quá nhiều connections hoặc retry đồng loạt.

## 11. Little’s Law và số requests đang chờ

Ở trạng thái ổn định, mô hình hàng đợi thỏa:

\[
N \approx \lambda \times W
\]

với:

- `N`: số request/introspection operations trung bình **đang trong hệ thống**.
- `λ`: throughput ổn định, đơn vị operations/s.
- `W`: thời gian một operation ở trong hệ thống, đơn vị giây.

Ví dụ `λ_AS=2.000 requests/s`, latency trung bình `W=45ms=0,045s`:

\[
N \approx 2.000 \times 0{,}045 = 90
\]

Tức trung bình khoảng **90 introspection operations in-flight**, gồm queue/processing theo phạm vi đo. Nếu response time tăng lên 200 ms ở cùng throughput, con số trở thành **400 in-flight operations**.

**Little’s Law không khuyên tạo 400 threads**. Đây là công cụ lý giải áp lực connections, queue, memory và saturation. Phải đo queue capacity, backpressure, AS processing concurrency và client connection pool thật.

## 12. Connection pool không phải toàn bộ concurrency budget

Một hệ thống có:

```text
AS capacity ≈ 2.000 RPS ở p95 target
RS pods = 20
HTTP pool per pod = 100
Max potential connections = 2.000
```

Nếu tất cả pods đồng thời gửi tối đa 100 requests, AS có thể bị overwhelm dù mỗi pod nghĩ pool 100 là hợp lý.

Nên tính **global budget**:

- Tổng concurrent in-flight từ mọi RS pods.
- AS max active requests và database connections.
- Các tenants/issuers sử dụng chung AS.
- Gateway retries và autoscaling có thể nhân demand.
- Cache miss rate khi deploy/restart/TTL rollover.
- Mức tải của token endpoint, revocation và login **cùng AS**.
- Headroom cho sự cố một AZ/region.
- Emergency revoke/failover traffic.

Giới hạn pool tại client là **một thành phần**; cần bulkhead/rate budget tổng thể theo AS và monitoring.

## 13. Chi phí tài nguyên ở Resource Server

Trong thời gian chờ AS response, RS giữ hoặc sử dụng:

- Thread và thread stack với synchronous Servlet HTTP client (tùy implementation).
- Socket/connection trong HTTP pool.
- Request/response buffers.
- Pending futures hoặc Reactor subscribers với reactive client.
- Context, trace span, correlation metadata.
- Timeout scheduling và retry state.
- Memory cho cached principals và TTL metadata.
- Domain request holding open connection tới client.

Đổi từ blocking sang nonblocking có thể giảm **thread-per-wait** nhưng **không xóa remote latency, AS throughput limit hay token validation cost**. Với app MVC, dùng reactive client không tự làm toàn bộ controller pipeline nonblocking.

Đo heap, thread count, pool wait time, event-loop utilization (nếu WebFlux), request queue length và GC.

## 14. Chi phí bên Authorization Server

Một request introspection có thể cần:

```text
Authenticate RS caller
  -> Rate limit / policy check
  -> Parse form and validate token type
  -> Lookup token reference/state or decrypt/verify structure
  -> Verify issuer, exp, nbf, grant/session/revocation
  -> Apply caller/resource-specific visibility
  -> Load scopes/audience/subject metadata
  -> Serialize response
```

Không mặc định một DB lookup đơn giản là đủ: AS implementation có thể gọi cache, DB, entitlement service, revocation store hoặc signing/HSM integration. Một “opaque” token cũng không bắt AS luôn đọc một DB row; nội bộ AS có thể dùng cấu trúc tự xác thực.

AS load test cần tách:

- `active:true` tokens (state/metadata returned).
- `active:false` unknown/revoked tokens.
- Caller credential failures.
- Cache hits/misses của AS token state store.
- Long/short token values và parse limits.
- Nhiều issuers/clients/tenants/regions.
- Thao tác revoke/rotate khi traffic cao.

**`active:false` thường là kết quả protocol thành công**, không phải service failure cần retry.

## 15. Authn cost, authz cost và business cost là ba mục riêng

Không gán mọi chậm do security vào remote introspection.

| Tầng | Công việc | Cách đo |
| --- | --- | --- |
| Bearer parsing | Trích token, validate transport | Filter timer |
| Remote authn | AS HTTP introspection + parse | HTTP client timer + custom introspection timer |
| Token validation | Audience/issuer/exp/nbf/sender binding | Validator timer |
| Authorization | Scope/tenant/membership/ACL | Policy/DB instrumentation |
| Business | Query + aggregation + external service | Domain spans |
| Response | JSON serialization, egress | Server span |

Cắt bỏ domain owner/ACL để “giảm security overhead” là thay đổi quyền nghiêm trọng; phải đo và tối ưu nguồn dữ liệu/chiến lược phân quyền đúng cách.

## 16. Remote introspection và JWT local verification: đánh đổi nào?

| Khía cạnh | Opaque token + remote introspection | JWT đã ký + local verification |
| --- | --- | --- |
| Validation network call | Thường có nếu không cache | Thường không ở mỗi request, sau khi có keys |
| AS/token store liveness | Có thể kiểm hiện trạng tại request | Phụ thuộc exp/key, khó revoke tức thì nếu không có state check |
| p50 latency | Thêm RTT/AS time | CPU cryptography và local validation |
| AS capacity | Gần với protected request load khi không cache | Thường thấp hơn ở đường request |
| Data exposure | AS kiểm metadata trả theo caller | JWT claims đọc được bởi người giữ token nếu không mã hóa |
| Revocation | Có thể phản ánh mới khi introspect | Có độ trễ tới exp hoặc dùng revocation channel |
| Availability | RS phụ thuộc AS nếu cache miss | RS có thể tiếp tục khi AS down nếu key/claims còn valid |
| Complexity | HTTP client, pool, timeout, AS caller secrets, cache | JWKS/key rotation, signature/issuer/audience, claims trust |

Không có đáp án “JWT luôn tốt hơn”: tổ chức có thể **chủ đích chọn opaque introspection** vì revoke, privacy, policy trung tâm hoặc compliance. Nếu JWT cũng bị bắt buộc introspect cho mỗi request, chi phí remote vẫn tồn tại.

Đây là **so sánh kiến trúc**, không phải đề nghị tự ý chuyển token format để giải quyết latency.

## 17. Khi nào remote introspection là lựa chọn đúng?

Nó có thể hợp lý khi:

- Business cần revoke-to-deny nhỏ và được đo.
- AS cần kiểm trạng thái grant, session hoặc device.
- AS muốn giới hạn per-resource metadata.
- Người dùng/tenant có lifecycle thay đổi thường xuyên.
- Resource Server không được giải mã token internals.
- Audiences/scope mapping dựa trên chính sách trung tâm.
- Token/PII không cần phân phối claims qua nhiều services.
- Hệ thống đã có AS capacity, topology và SLO đủ mạnh.

Vấn đề không phải “loại bỏ mọi remote call”, mà là **đạt mục tiêu bảo mật trong giới hạn latency và availability có thể kiểm chứng**.

## 18. Các câu hỏi cần trả lời trước khi tối ưu

1. Mỗi request hiện gọi introspection bao nhiêu lần?
2. Có cache nào trong app/gateway/AS mà nhóm chưa biết?
3. AS và RS nằm cùng vùng/region không?
4. p50/p95/p99 introspection breakdown là bao nhiêu?
5. AS caller credentials/connection pool đang dùng gì?
6. Token được reuse bao nhiêu requests trong TTL dự kiến?
7. Issuer/RS/caller/tenant nào có projection khác?
8. Revoke-to-deny budget và token `exp` được quy định thế nào?
9. AS outage xử lý fail closed, cache fresh và expired ra sao?
10. Chi phí có tăng khi replicas autoscale hoặc cold start không?
11. AS rate limit áp cho caller hay từng client?
12. Các endpoint nhạy cảm nào yêu cầu fresh checks?
13. Có scope/tenant/owner check sau introspection không?
14. Có metric về cache miss, queue wait và client retries không?
15. Có kiểm bảo mật sender-constrained tokens theo request không?

Một tối ưu “giảm 30ms” mà làm mất revoke, audience hoặc tenant isolation không phải là cải tiến hợp lệ.

## 19. Chẩn đoán từ trace: phải thấy remote call riêng

Một distributed trace nên phân rã:

```text
GET /api/orders/101 (server span)
  parse Authorization header
  opaque-token introspection (authn span)
    POST https://auth.example.test/oauth/introspect (client span)
  check SCOPE_orders:read
  check tenant membership / owner
  SELECT orders where tenant_id = ? (DB span)
  serialize response
```

OpenTelemetry định nghĩa HTTP client duration metric `http.client.request.duration` đơn vị giây; tên của custom authn spans/metrics phải được nhóm quy định. Không tự giả định có sẵn metric `oauth.introspection.duration` trong Spring.

Không đưa **raw Bearer token**, HTTP Basic secret, request form body `token=...` hoặc introspection JSON PII vào spans/traces/logs.

Phân biệt **remote HTTP network duration** và **end-to-end authn duration** để biết queue/parse/cache overhead.

## 20. Latency budget theo endpoint và business SLO

Ví dụ giả định `p95 end-to-end API ≤ 180ms`. Đặt budget:

| Tầng | Budget quan sát minh họa |
| --- | ---: |
| Edge/gateway | 15 ms |
| Authentication remote/cache path | 35 ms |
| Authorization tenant/owner | 20 ms |
| DB/business | 85 ms |
| Serialization + transit | 25 ms |
| **Tổng các budget** | **180 ms** |

Các số ở đây là **allocation** cho thiết kế, không chứng minh p95 toàn API là tổng p95 các tầng. Cần kiểm end-to-end distribution dưới load.

Đối với endpoint latency-sensitive 50ms, một AS cross-region 45ms có thể tiêu tốn gần hết budget. Đối với batch export 10s, remote 50ms không phải bottleneck lớn. Cần quyết định tối ưu theo **endpoint SLO và risk tier**, không áp một TTL/cache policy cho mọi API.

## 21. Tối ưu kết nối trước khi cache token

Một hướng tối ưu ít tác động tới revocation semantics là **tái sử dụng HTTP client và HTTPS connections** thay vì tạo client, socket, SSL context mới ở mỗi request.

Checklist:

- HTTP keep-alive/pooling đang bật không?
- HTTP client có pool cho đúng AS host/route không?
- Có giới hạn pool queue wait, active connections và idle timeout?
- Có thường xuyên DNS/TLS handshake vì connection churn?
- Load balancer đóng idle socket trước client không?
- TLS hostname validation và AS certificate chain còn đúng không?
- Có trộn Basic introspection caller credentials của các AS registrations không?
- HTTP/2 có lợi trong topology thực, hay request multiplexing chỉ chuyển bottleneck sang AS?
- Có metrics về connect time, pool wait, TLS errors?

Connection reuse giảm connection/TLS setup overhead, **không loại bỏ AS validation cost**. Chuyển sang reactive HTTP client có thể giảm blocked threads, nhưng **không tự làm latency của một remote round trip bằng 0**.

## 22. Cold connection, warm connection và phân phối độ trễ

```text
Cold HTTPS:
  DNS + TCP setup + TLS handshake + POST/AS processing + response

Warm pooled HTTPS:
  POST/AS processing + response
```

Phải đo riêng warm/cold:

- `p50`, `p95`, `p99` của AS HTTP client.
- Số lần connection created/closed mỗi giây.
- TLS handshakes/negotiation failures.
- Pool wait và in-flight queues.
- HTTP 5xx/429, connection resets, read timeouts.
- AS processing/query latency.
- Distribution theo AZ/region/RS caller identity.

Đừng so sánh local mock AS latency 1ms với production AS cross-region 40ms rồi kết luận cần cache cực dài. Benchmark phải dùng topology, payload, concurrency và nguồn token-state giống môi trường đích.

## 23. Timeout phải nằm trong deadline tổng API

Giả sử public API deadline **250ms**. Budget minh họa:

| Thành phần | Budget |
| --- | ---: |
| Edge/gateway | 10 ms |
| Remote introspection (mọi attempts) | 65 ms |
| Authorization tenant/owner | 20 ms |
| Business/DB | 120 ms |
| Serialization/network | 20 ms |
| Safety margin | 15 ms |
| **Tổng** | **250 ms** |

Không hợp lý nếu introspection read timeout 60 giây mà public API SLA chỉ 250ms. Cần giới hạn **tổng pool acquire + connect + read + retry delays**.

Các timeout là nhiều loại, không phải một knob:

```text
pool-acquire timeout
connect timeout
response/read timeout
total operation deadline
outer API deadline
```

Một connect timeout ngắn không bảo đảm tổng operation ngắn. Khi deadline hết: **fail closed**, không tạo authenticated principal.

## 24. Retry amplification khi AS quá tải

Ví dụ 1.000 introspection misses/s:

```text
One attempt per miss:                 1.000 AS calls/s
Two attempts when all first fail:     2.000 AS calls/s
Three attempts when all first fail:   3.000 AS calls/s
```

Retry bừa có thể khiến AS outage trầm trọng hơn.

Policy:

- Retry có chọn lọc cho transient 5xx/network failures khi deadline còn.
- Giới hạn attempts, backoff, jitter và global budget.
- **Không retry `active:false`**: đây là token rejected theo RFC 7662.
- AS 401/403 caller credential/policy thường cần sửa config, không retry cùng secret.
- AS 429 cần tôn trọng rate budget; không đồng nhất AS caller limit với API client rate limit.
- Không retry cả business POST không idempotent chỉ vì authn call bị lỗi.
- Không disable TLS certificate checking để giảm lỗi.

Theo dõi `attempts_per_miss`; chỉ số `remote introspection RPS` phải tính cả retries.

## 25. Bulkhead, circuit breaker và fail-closed response

**Bulkhead** chặn số introspection calls in-flight để AS down không chiếm hết connections/threads. **Circuit breaker** chặn requests mới khi dependency thực sự lỗi nhiều, tránh tạo queue dài.

Nhưng:

```text
HTTP 200 active:false -> token rejected, not AS outage.
HTTP 401 to introspection caller -> credential/config failure.
HTTP 429 -> AS caller rate limit.
HTTP 503 / timeout -> dependency unavailable.
```

Nếu breaker tính mọi invalid tokens là AS failures, attacker có thể bắn random tokens để làm breaker OPEN. Nếu breaker OPEN mà app trả default principal “cho nhanh”, đó là fail-open nghiêm trọng.

**AS unavailable + cache miss/expired = DENY/fail closed.** Mapping public HTTP như `503` là API policy cần triển khai ở filter boundary, không phải Spring Security tự bảo đảm.

## 26. Tính AS calls/ngày và chi phí vận hành

Ở `1.000 authenticated RPS` duy trì liên tục một ngày:

\[
N_{\mathrm{API/day}} = 1.000\times86.400 = 86.400.000
\]

Nếu mỗi request gọi AS một lần, không retry: 86,4 triệu introspection calls/ngày. Nếu cache hit 90% với cùng request distribution, còn khoảng **8,64 triệu calls/ngày**.

Mô hình chi phí tổng:

\[
C_{\mathrm{total}}\approx
N_{\mathrm{AS}}\cdot c_{\mathrm{AS-call}}
+ V_{\mathrm{egress}}\cdot c_{\mathrm{network}}
+ C_{\mathrm{cache}}
+ C_{\mathrm{operations}}
\]

Các giá trị `c`/`C` phải được cung cấp theo pricing và infra thực; không suy ra hóa đơn tiền từ RPS nếu thiếu dữ liệu.

Các loại chi phí gồm AS compute, token-state DB IOPS, bandwidth/TLS, storage logs/traces, Redis/Caffeine memory, SRE overhead và opportunity cost do p99 vượt SLO.

## 27. Cache giúp giảm remote calls nhưng tạo stale-authority window

[RFC 7662 `4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) cho phép cache introspection response nhưng yêu cầu cân nhắc **revocation liveness**. Đặc biệt: **nếu response chứa `exp`, không được cache quá `exp`**.

```mermaid
flowchart TD
    R[Bearer request] --> KEY[Scoped HMAC key]
    KEY --> L1{L1 local cache hit?}
    L1 -->|Valid| FRESH[Check absolute expiry and policy]
    L1 -->|Miss| L2{L2 Redis cache hit?}
    L2 -->|Valid| FRESH
    L2 -->|Miss| AS[POST /introspect]
    AS -->|active=true| V[Validate issuer/audience/tenant contract]
    V --> W[Store bounded positive entry]
    W --> ACL[Always check membership, scope, owner, ACL]
    FRESH --> ACL
    AS -->|active=false| DENY[DENY token]
    AS -->|timeout/error| ERR[Fail closed unless approved fresh cache]
```

Cache hit không phải quyết định “ALLOW mọi tài nguyên”. Token-state cache và authorization-decision/response cache cần security keys và TTL khác nhau.

## 28. TTL phải chịu cả `exp` và revoke budget

Một mô hình thiết kế:

\[
TTL_{\mathrm{effective}} = \max(0,\min(
TTL_{\mathrm{config}},\,
T_{\mathrm{exp}}-T_{\mathrm{now}}-M,\,
B_{\mathrm{revoke}},\,
B_{\mathrm{claim-freshness}}
))
\]

Trong đó:

- `TTL_config`: trần TTL local.
- `T_exp - T_now - M`: thời gian còn hợp lệ trừ margin đồng hồ `M`.
- `B_revoke`: stale-token budget theo security owner.
- `B_claim-freshness`: trần tuổi claims do AS policy.
- `max(0,...)`: nếu không còn thời gian thì không cache.

Đây là **công thức thiết kế, không phải định nghĩa của RFC**. RFC bắt buộc hard expiry nếu response có `exp`; không áp một TTL số giây cố định cho mọi hệ thống.

Nếu AS không trả `exp`, không được tự suy token sống vô hạn: chọn TTL ngắn theo contract hoặc không cache. Cần tính thêm AS replica lag và revocation-event propagation khi hứa SLO.

## 29. Ví dụ tính TTL và giới hạn stale

Giả định:

```text
Token exp còn             45 s
Clock safety margin        2 s
Configured cache TTL      20 s
Revocation freshness       5 s
AS claim freshness        12 s
--------------------------------
Effective positive TTL     5 s
```

Với dữ liệu nhạy cảm, 5 giây có thể vẫn quá dài. Nếu không có out-of-band revoke notification, token bị revoke ngay sau lúc cache insert có thể được RS coi active trong gần 5 giây.

**TTL 5s không tự chứng minh revoke-to-deny ≤5s** nếu AS propagation, network, clock skew, cache restore hoặc in-flight stale response chưa được kiểm.

Đừng lấy “cache hit rate tăng 4%” làm lý do phá giới hạn thu hồi đã cam kết.

## 30. Hard expiry và chống `expire-after-access`

Bug:

```text
At 12:00:00 AS says active:true, cache TTL=10s.
At 12:00:09 a hit resets TTL until 12:00:19.
At 12:00:18 another hit resets TTL until 12:00:28.
...
```

Một revoked token có thể tiếp tục được chấp nhận nếu cache hit đều.

Giải pháp: lưu `validatedAt` và **absolute `notAfter`**; cache hit không kéo dài thời hạn. Dùng `expire-after-write` hoặc custom expiry bounded và kiểm `now.isBefore(notAfter)` ngay lúc đọc, không chỉ tin background eviction.

**Cache miss khi AS down không được tự gia hạn TTL**. Nếu cho phép một grace period đặc biệt, đó là thay đổi security posture cần phê duyệt/định lượng, không phải “resilience mặc định”.

## 31. Hit rate phụ thuộc reuse distribution và cardinality

Cache 30 giây có thể không hiệu quả nếu mỗi request dùng một token mới. Cache 2 giây có thể hit rất tốt nếu một token được dùng hàng trăm lần.

Các yếu tố làm hit rate đổi:

- Number of distinct access tokens active.
- Requests per token per minute.
- Rotation/token minting cadence.
- Number of RS callers/audiences/issuers.
- Tenant-specific introspection projections.
- Pod restarts, autoscale, cold L1.
- Cache capacity, eviction, negative-token flood.
- Rate of revoke/policy updates.
- Single-flight coalescing and retry behavior.

Đo `L1_hits`, `L2_hits`, `AS_misses`, `evictions` và number of unique token indices **không log raw tokens hoặc tạo high-cardinality metrics**.

Đừng tăng TTL trước khi hiểu **miss causes**.

## 32. Cache tối thiểu nội dung cần thiết và đã xác minh

Giữ verified token facts:

```text
issuer/trust context
resourceServerId/introspectionCallerId
validatedAt
absoluteNotAfter
subject reference
audience and approved scopes/authorities
relevant token confirmation metadata
policy/config version
revocation generation if supported
```

Không cần lưu mọi claim PII của AS. Chỉ cache sau `active:true` và sau khi kiểm token được dùng đúng RS/audience/tenant-bound profile.

**Không cache một principal cấp quyền khi AS timeout/401/503.** Không bỏ domain owner/ACL/membership check sau cache hit. Token-state cache cũng không thay security evidence của request mTLS/DPoP.

## 33. Cache key phải thể hiện trust context

Mẫu minh họa:

```text
environment | issuer | resourceServer | introspectionCaller
  | trustedTenantPartition-if-response-context-dependent
  | policyVersion | HMAC-SHA256(K_cache, rawToken)
```

RFC 7662 cho phép AS trả projection khác tùy protected resource: cùng T, Orders có thể thấy `active:true` nhưng Billing thấy `active:false`. Cache chỉ keyed theo token là sai khi AS response phụ thuộc caller.

**Không bắt buộc tenant trong mọi token-state key** nếu AS projection tenant-independent trong cùng issuer/RS/caller; nhưng membership/decision/response cache cần tenant và visibility theo security contract.

Không đưa raw token vào cache key/log/metric. HMAC key phải bảo vệ/rotate. Trusted tenant partition không đồng nghĩa raw `X-Tenant-Id` chưa được xác thực là bằng chứng quyền.

## 34. Negative caching: tradeoff riêng

`active:false` có thể được cache ngắn nếu AS profile cho phép, nhưng:

- Caller A `active:false` không tự nghĩa caller B `active:false`.
- Token tương lai `nbf` có thể chuyển inactive → active.
- AS replication có thể chưa hội tụ.
- Random unique bad tokens làm negative cache có cardinality lớn.
- AS HTTP 503/timeout **không** là negative token result.
- Negative cache không được “biến” lỗi mạng thành một future active entry.

Nếu attacker gửi mỗi lần một random token, negative cache hit có thể gần bằng 0. Cần pre-auth rate limits, bounded admission, bulkhead và AS request budget.

## 35. L1 Caffeine và L2 Redis: so sánh chi phí

```text
RS Pod 1 -> Caffeine L1 -> Redis L2 -> AS
RS Pod 2 -> Caffeine L1 -> Redis L2 -> AS
```

**L1:** local lookup nhanh, nhưng per-pod duplicated state, invalidation khó hơn và memory của từng instance.

**L2:** share entries giữa pods, tăng hit rate sau autoscale, nhưng thêm Redis RTT, serialization, network/ACL/residency và một dependency nữa.

Cần test:

1. L2 entry còn 2s không được đẩy lên L1 với TTL 30s.
2. L1/L2 cùng issuer/RS/caller/tenant partition semantics.
3. Redis timeout không tự cấp `active:true`.
4. Stale positive cache bị deny sau `notAfter`.
5. Invalidation/epoch reaches all pods.
6. Cache values có PII được bảo vệ và retention theo policy.
7. Cold cache load spike không đánh sập AS.

**Cache thêm không đảm bảo rẻ hơn**: so sánh cache infrastructure cost + miss reduction + p99, không chỉ cache hit rate.

## 36. Single-flight chống stampede

Khi entry T hết hạn và 100 requests đồng thời miss:

```text
Without coalescing: ~100 introspection calls.
With per-context single-flight: ~1 call + 99 waiters.
```

Single-flight phải key theo **trusted scoped cache key**, không chỉ HMAC(T) nếu AS projection khác nhau.

Test:

- Same T/same context → bounded AS calls.
- Same T/different AS caller → independent results.
- AS active:false → all waiters denied.
- AS error → all waiters fail closed, future cleaned.
- Cancellation/timeouts → no stuck references.
- Revoke event arrives while AS response in-flight → stale response not inserted or used beyond policy.

Single-flight giảm burst, **không làm TTL dài hơn và không thay domain ACL**.

## 37. Jitter TTL chỉ được rút ngắn hard expiry

Nếu 100.000 entries cùng hết hạn vào một thời điểm, AS có thể bị burst. Có thể randomize TTL **nhỏ hơn hoặc bằng** trần:

```text
configured max TTL 5s
actual TTL random from 3 to 5s
hard expiry still min(exp, revocation budget, claim budget)
```

Không cho random kéo TTL thành 6–8s nếu budget 5s. Cũng không prefetch bằng cách đọc production tokens từ logs; token là credentials.

Traffic warm-up nên dựa trên readiness, pool prewarming, load shaping và AS scaling, không dựa trên tài khoản người dùng thật/tracing nhạy cảm.

## 38. Tại sao cache hit “đẹp” có thể là bug security?

Giả sử AS trả:

```text
Orders caller + T -> active=true, scope=orders:read
Billing caller + T -> active=false
```

Nếu shared Redis key chỉ `HMAC(T)`, Billing có thể hit Orders projection → AS call count giảm và cache hit rate tăng, nhưng authentication đã sai.

Test đúng:

1. AS stub có caller-specific responses.
2. Seed cache Orders.
3. Billing with same T must not hit Orders principal.
4. Verify Billing AS caller called hoặc fresh equivalent validated context.
5. Verify no Orders scopes/sub leaked.
6. Reverse request order, same deny behavior.

**Performance metrics không thể hợp pháp hóa việc reuse không đúng trust context.**

## 39. Revocation events, fences và độ phức tạp vận hành

Mô hình:

```text
AS token T revoked
  -> publish trusted event
  -> RS invalidate L1/L2
  -> current and future requests revalidate or deny
```

Rủi ro:

- Event lặp, mất, đến muộn hoặc đến sai thứ tự.
- Một pod disconnected vẫn giữ positive entry.
- Inflight AS response cũ `active:true` đến sau invalidation, ghi lại cache.
- Redis restore snapshot cũ.
- AS grant/session revoke semantics khác access-token revoke.
- Epoch/tombstone bị rollback.
- Event giả mạo gây DoS.

Thêm **revocation fence / monotonic generation** nếu hệ thống hỗ trợ, kiểm atomic check+cache write, và đo actual revoke-to-deny dưới concurrency. Epoch là thiết kế nội bộ, không phải RFC 7662 mandatory claim.

## 40. Đo hiệu quả tối ưu bằng cả security freshness

Trước/sau thay đổi không nên chỉ báo:

```text
p95 API latency: 150ms -> 70ms
AS request rate: 5.000/s -> 250/s
```

Còn phải báo:

- `p99` và error rate khi AS chậm.
- Cache age distribution và positive stale window.
- Measured revoke-to-deny p95/p99/max theo test.
- `exp` boundary compliance.
- Invalid token false accept = 0 trong negative tests.
- Tenant/issuer/RS cross-context cache reuse = 0.
- Fail-closed behavior khi AS/cache unavailable.
- Membership/owner ACL vẫn chạy.
- AS 429/503 rate, retry amplification và pool queue wait.
- Cost of cache/Redis/ops so với AS requests tiết kiệm.

Nếu latency giảm nhưng revoked tokens sống lâu ngoài policy, đó **không** phải tối ưu thành công.

## 41. Spring Security: xác định điểm remote call thật

Spring Security Resource Server kiểm Bearer token qua `BearerTokenAuthenticationFilter` và một `AuthenticationManager`. Với opaque token, `OpaqueTokenAuthenticationProvider` sử dụng `OpaqueTokenIntrospector` trả về `OAuth2AuthenticatedPrincipal` sau khi token đã được xác minh.

```mermaid
flowchart LR
    R[HTTP request] --> B[BearerTokenAuthenticationFilter]
    B --> M[AuthenticationManager]
    M --> P[OpaqueTokenAuthenticationProvider]
    P --> I[OpaqueTokenIntrospector]
    I --> A[AS HTTP POST /introspect]
    I -->|verified principal| C[SecurityContext]
    C --> AU[Scope/tenant/ACL]
```

Tài liệu Spring Security mô tả việc Resource Server gửi token để introspect trên mỗi request trong mô hình không cache. `OpaqueTokenIntrospector` là điểm mở rộng hợp lý để bọc observability/cache/validation, **không phải nơi cho phép bỏ domain ACL**.

Nếu app khai báo custom introspector bean, phải kiểm configuration Spring Boot default còn được dùng không. Đừng tăng TTL bằng một property không tồn tại rồi cho rằng đã bật cache.

## 42. Spring Boot cấu hình opaque token cơ bản

Một cấu hình single AS/RS:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth/introspect
          client-id: orders-rs
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

Điểm phải kiểm:

- `introspection-uri` đúng AS trust domain; HTTPS, hostname validation.
- `client-id/client-secret` là **RS introspection caller credentials**, không phải user access token.
- Secret lấy từ secret manager/env, không commit source.
- Có outbound connection/read/deadline config theo **HTTP client triển khai thực**.
- Spring Security/Boot BOM version quyết định API để tùy biến HTTP client.
- Đường custom `OpaqueTokenIntrospector` thực sự được Resource Server dùng.
- Không coi cấu hình trên tự thiết lập cache, bulkhead hoặc metrics custom.

Đặt đúng URI và secret giúp call AS thành công, **không tự tối ưu QPS**.

## 43. Tái sử dụng HTTP client với timeout: ý tưởng triển khai

Với một HTTP client cho introspection, phân biệt hai mức:

```text
One reusable HTTP client / connection pool
  used by introspection requests
    per-request Basic caller credential
    shared transport TLS settings
    bounded pool connections
    bounded acquire/response/total deadlines
```

Một số Spring Security versions cung cấp builder cho `SpringOpaqueTokenIntrospector`, hoặc cho phép cung cấp `RestClient`/`RestOperations` với HTTP request factory tùy chỉnh. Kiểm theo **Spring Security reference/Javadoc tương ứng BOM**, không sao chép API của version khác.

Mẫu dùng builder với client credentials:

```java
@Bean
OpaqueTokenIntrospector httpOpaqueTokenIntrospector(
        @Value("${app.security.introspection-uri}") String uri,
        @Value("${app.security.introspection-client-id}") String clientId,
        @Value("${app.security.introspection-client-secret}") String secret) {

    return SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
        .clientId(clientId)
        .clientSecret(secret)
        .build();
}
```

**Đây là ví dụ wiring**, cần imports và dependency phù hợp phiên bản. Để chỉnh timeout/pool, tạo request factory/client HTTP được tái sử dụng rồi truyền qua constructor/builder phù hợp implementation trong ứng dụng. `app.security.*` là custom properties, **không phải Boot auto-config keys**.

Cần test HTTP AS stub để xác minh thực sự có pool/timeouts và correct credentials; test `@ConfigurationProperties` không đủ.

## 44. Kiến trúc wrapper introspector có cache an toàn

Một chuỗi có trách nhiệm rõ:

```text
Trusted AS registration selected
  -> CachingIntrospector with context-scoped key
       -> cache hit? verify absolute notAfter
       -> miss: delegate.introspect(rawToken)
  -> validate audience/issuer/tenant-bound policy
  -> build Authentication
  -> perform current membership/resource owner checks
```

**Thứ tự validator và cache:** Nếu cache lưu kết quả chưa qua audience/tenant validation, mỗi cache hit phải chạy validation đầy đủ. Một thiết kế ít rủi ro hơn là decorator bao ngoài **introspector delegate đã gắn validator theo đúng RS registration**, chỉ cache facts đã xác minh cho đúng trust context.

Không cache `OAuth2AuthenticatedPrincipal` được tự dựng từ AS HTTP 503. Không lưu/serialize `rawToken` trong cache key. Không dùng cache hit để tự tăng authority.

## 45. Pseudocode cache `OpaqueTokenIntrospector` có hard expiry

Một mẫu Java **minh họa**, cố ý không bao gồm toàn bộ concurrency/revocation plumbing:

```java
record CacheEntry(
    OAuth2AuthenticatedPrincipal principal,
    Instant notAfter
) {}

final class BoundedCachingIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector validatedDelegate;
    private final Cache<String, CacheEntry> cache;
    private final Function<String, String> hmacIndex;
    private final Clock clock;
    private final Duration maxTtl;

    BoundedCachingIntrospector(
        OpaqueTokenIntrospector validatedDelegate,
        Cache<String, CacheEntry> cache,
        Function<String, String> hmacIndex,
        Clock clock,
        Duration maxTtl
    ) {
        this.validatedDelegate = validatedDelegate;
        this.cache = cache;
        this.hmacIndex = hmacIndex;
        this.clock = clock;
        this.maxTtl = maxTtl;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // This instance is bound to one trusted issuer/RS/caller profile.
        String key = hmacIndex.apply(token);
        Instant now = clock.instant();

        CacheEntry old = cache.getIfPresent(key);
        if (old != null && now.isBefore(old.notAfter())) {
            return old.principal();
        }

        OAuth2AuthenticatedPrincipal verified =
            validatedDelegate.introspect(token);

        // No successful delegate result => no cache entry.
        Object rawExp = verified.getAttribute("exp");
        if (!(rawExp instanceof Number seconds)) {
            return verified; // Policy: no positive cache without exp.
        }

        Instant expiresAt =
            Instant.ofEpochSecond(seconds.longValue());
        Instant notAfter = now.plus(maxTtl);

        if (expiresAt.isBefore(notAfter)) {
            notAfter = expiresAt;
        }
        if (now.isBefore(notAfter)) {
            cache.put(key, new CacheEntry(verified, notAfter));
        }

        return verified;
    }
}
```

**Bắt buộc hiểu giới hạn của mẫu:**

- `hmacIndex` phải là HMAC-SHA256 **thực sự dùng secret**, không hash token trần hoặc log raw token.
- Cache được tạo **riêng hoặc key-scoped** cho issuer/RS/caller/tenant profile có thể làm AS response khác.
- Delegate phải validate token/audience/tenant policy **trước khi** cache.
- `maxTtl` phải được validate là dương, có revoke budget và clock margin; mã minh họa chưa thể hiện các ràng buộc này.
- `exp` có thể không được AS trả; mẫu không cache positive nếu thiếu exp, **không tự coi token expired**.
- Cần xử lý `exp` overflow, invalid types, clock skew, cache capacity và concurrency trong production.
- Entry có thể tồn tại trong cache storage sau `notAfter` nhưng **lookup phải từ chối**; vẫn nên cấu hình eviction.
- Không có single-flight, revocation fence, L2/Redis hoặc event invalidation trong mẫu.
- Không dùng cache này cho membership/owner decisions thay authorization.
- `Instant.now()` sau delegate có thể cần lấy lại sau call để TTL thực chính xác; mã minh họa dùng `now` trước delegate và có thể khiến cache expire sớm hơn. Production nên lấy clock sau khi nhận verified result.

Đây **không phải production-ready cache**; bài học chính là lưu **absolute expiry** và fail closed thay vì dùng cache hit như quyền vô hạn.

## 46. Tại sao wrap `OAuth2AuthenticatedPrincipal` không đủ cho mọi security profile?

Một introspection result có thể có:

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "user-42",
  "aud": ["https://api.example.test/orders"],
  "cnf": {
    "jkt": "public-key-thumbprint"
  }
}
```

Cache token facts không thay các phép kiểm:

- Scope trên endpoint cụ thể.
- Audience/issuer restriction.
- Tenant-bound token/membership.
- Owner/ACL cho order hiện tại.
- DPoP proof cho **request hiện tại**, nếu token sender-bound.
- mTLS certificate binding cho **kết nối hiện tại**.
- Replay/nonce policy.
- Consent/grant/session state có freshness riêng.

Đặc biệt, một cached `active:true` với `cnf` không chứng minh DPoP signature/certificate của request sau; sender possession phải được verify theo từng request.

## 47. Observability qua Micrometer/OpenTelemetry

Tạo custom metrics với **low-cardinality tags**:

```text
oauth_introspection_duration_seconds
  tags: result=active|inactive|error
        issuer_group, resource_server, cache_level

oauth_introspection_attempts_total
  tags: outcome=success|timeout|as_401|as_429|as_5xx

oauth_token_cache_requests_total
  tags: result=l1_hit|l2_hit|miss|stale_rejected

oauth_introspection_inflight
  tags: caller_group

oauth_introspection_retry_attempts_total
  tags: reason=timeout|transient_5xx
```

Các tên trên là **application custom metrics**, không phải mặc định Spring. Với HTTP client metrics, OpenTelemetry có tên chuẩn `http.client.request.duration`. Kiểm version semantic conventions nếu dùng SDK/collector cũ.

Không dùng `sub`, user email, raw bearer token, token fingerprint, IP hoặc tenant ID cardinality rất lớn làm metric labels. Với tenant SLA, có thể dùng **bounded tenant tier/region group** và trace/audit có kiểm quyền.

## 48. Phân biệt hit rate với miss latency

Một dashboard chỉ có:

```text
cache hit rate = 95%
```

không cho biết:

- L1 vs L2 hit rate.
- Latency khi hit ở Redis.
- AS p99 latency trên misses.
- Tần suất stampede.
- Tenant/issuer nào bị cache miss.
- Redis CPU/network cost.
- Số request dùng cached metadata sau revoke.
- Có cache-key collision làm “hit rate tốt” giả.
- AS error-induced retries và false negative.

Với 95% hits và 5% misses, `p99 end-to-end` vẫn có thể nằm trong nhóm **remote misses**; tối ưu `p50` có thể rất tốt nhưng `p99` không đạt SLO. Cần xem distribution tách theo hit/miss, endpoint và giờ cao điểm.

## 49. Capacity planning theo burst, không chỉ trung bình

Giả định:

```text
Steady API request rate: 4.000 RPS
Expected cache hit: 95%
Steady AS calls:      200 RPS (no retries)

After L1/L2 flush, before cache warms:
Possible AS calls:   up to 4.000 RPS
```

**20 lần** steady AS QPS có thể xuất hiện tạm thời. Nếu AS chỉ chịu 500 RPS, cold-start burst có thể kích hoạt rate limits, retry amplification và circuit breaker.

Thiết kế cần:

- Giảm đồng thời cache expiry/cold start.
- Single-flight per scoped token.
- Bounded global AS concurrency and retry.
- Progressive traffic ramp-up, pod readiness.
- Separate AS capacity for login/token endpoint vs introspection.
- AS resource scaling, queue/pool metrics.
- Chaos test “flush cache under peak traffic”.
- Không tăng TTL vượt revoke budget để che bottleneck.

## 50. Cost khi một AZ/region bị sự cố

Ví dụ topology:

```text
Region East:  AS endpoint healthy
Region West:  RS pods fail over into East
Redis West:   cache unavailable
```

Dù steady state có cache hit cao, failover có thể làm:

- Tất cả cache L1 West trở thành cold.
- Cross-region RTT tăng.
- AS East nhận gấp nhiều lần traffic.
- TLS/client pools mở mới đồng loạt.
- Shared Redis East tăng load.
- Các protected APIs bị queueing.
- Authn 503 cùng lúc nhiều tenant.

Test DR scenario gồm error budget, cache rewarming policy, AS traffic shaping và fail closed. Không định nghĩa failover “đọc cached active forever” trừ khi đó là một security posture đặc biệt đã được phê duyệt — và khi đó phải tài liệu hóa rủi ro revoked token.

## 51. Benchmark đúng: xác định workload và baseline

Một benchmark có ý nghĩa cần mô tả:

- API endpoint/method, số RS hops.
- AS caller credentials/issuers/tenants.
- RPS/concurrency và request arrival pattern.
- Token cardinality và reuse frequency.
- Cache warm/cold, hit/miss distribution.
- HTTP keep-alive/pool/TLS settings.
- AS token-store state (hot/cold, valid/invalid tokens).
- Token payload/claim sizes và scope count.
- Business DB load.
- Read/write ratio và data amount.
- Region/zone, RTT, network impairment.
- Duration ramp-up, steady, cool-down.
- Error/retry/idempotency policy.
- Revoke events và AS outage phases.

Không thể so sánh test A 100 RPS localhost với test B 5.000 RPS cross-region rồi kết luận thư viện nào nhanh hơn.

## 52. Benchmark stages: cold, warm, spike, fail

```text
Stage 1: Baseline
  cache disabled, stable AS, moderate RPS

Stage 2: Warm cache
  same token distribution, cache enabled

Stage 3: Cold start / deploy
  empty L1/L2, steady high RPS

Stage 4: Token churn
  one unique token per request

Stage 5: Spike traffic
  3x steady RPS, bounded burst duration

Stage 6: AS slow / 429 / 503
  injected latency + transient failure

Stage 7: Revocation
  active token revoked while cached

Stage 8: Recovery/failover
  AS returns, caches rewarm, retries stabilize
```

Mỗi stage ghi p50/p95/p99, RPS, errors, AS calls/attempts, cache hit/miss, in-flight, pool wait, CPU/memory, revoke-to-deny lag và no unauthorized success.

Tránh chạy test có high traffic lên production AS nếu chưa có phê duyệt và traffic limit; dùng môi trường tải có trust config tương đương.

## 53. HTTP AS stub và fault injection trong integration tests

Với WireMock/MockWebServer, có thể giả lập:

```http
POST /oauth/introspect
Authorization: Basic <test-only-client-secret>
Content-Type: application/x-www-form-urlencoded

token=it-valid-T
```

Các responses:

```json
{"active":true,"scope":"orders:read","exp":1893499200}
```

```json
{"active":false}
```

```text
HTTP 401 (RS caller credentials wrong)
HTTP 429
HTTP 503
Connect/read timeout
Malformed JSON
```

Tests phải kiểm:
- RS gửi **POST form**, đúng caller credentials.
- `active:false` không retry và không tạo principal.
- AS 401/503/timeout fail closed, không gắn nhãn user-token revoked một cách mù quáng.
- Total duration/attempts bounded.
- Cache-hit request không gọi AS nếu fresh.
- Cache-miss request gọi AS đúng một hoặc số attempts theo retry policy.
- Không dùng `MockMvc.with(opaqueToken())` để giả vờ đã test network: helper đó tạo Authentication trực tiếp.

## 54. Load test với traffic token reuse có cấu trúc

Một synthetic workload nên có:

```text
60% requests reuse 100 hot tokens
25% requests reuse 2,000 warm tokens
10% requests use 10,000 cold tokens
 5% requests use unique token every time
```

Tỷ lệ **minh họa**, cần điều chỉnh theo production distribution.

Chạy từng workload với cache disabled, TTL=2s, TTL=5s, TTL=10s (chỉ nếu mọi TTL nằm trong approved security budget). Đừng chọn TTL chỉ vì throughput tăng; so sánh revoke-to-deny lag và false-positive access tests.

Một workload chỉ dùng **một token duy nhất trong 30 phút** sẽ tạo cache-hit rate phi thực tế và che cardinality issues.

## 55. Chi phí revalidation và token revocation churn

Khi token được revoke thường xuyên hoặc user membership thay đổi, số cache misses/invalidation tăng.

```text
Authentication state:
  token T active at AS / expires at T_exp / revoked at T_revoke

Authorization state:
  Alice member tenant A until M_revoke
  Role changed at R_change
  Order owner changed at O_change
```

Tối ưu token introspection cache **không tự tối ưu membership/ACL**. Các facts thay đổi ở nguồn khác nên có TTL/epoch/invalidation riêng.

Nếu một request nhạy cảm cần **fresh membership DB lookup** mỗi lần, AS cache hit có thể giúp nhưng tổng authz latency vẫn cao. Phải đo và tối ưu policy store một cách độc lập.

## 56. Bảng dự toán capacity có thể áp dụng

Một mẫu worksheet để đội kỹ thuật điền số thực:

| Biến | Đơn vị | Ví dụ giả định | Cách xác minh |
| --- | --- | ---: | --- |
| `λ_api` peak | request/s | 6.000 | API load balancer |
| Authenticated request fraction | % | 95% | Route/server metrics |
| Average introspection points/request | điểm | 1,2 | Distributed trace |
| Safe cache hit rate per point | % | 90% | Cache metrics |
| Attempts per miss incl retry | lần | 1,05 | HTTP client attempts |
| AS average latency | ms | 40 | AS/client histograms |
| AS p99 latency | ms | 180 | AS/client histograms |
| Target AS headroom | % | 30% | Capacity policy |
| Max revoke freshness | s | 5 | Security policy |
| Max exp-aware cache TTL | s | ≤5 | Cache config/Clock tests |

Ước tính:

\[
\lambda_{\mathrm{AS}} =
6.000 \times 0{,}95 \times 1{,}2 \times (1-0{,}90)\times1{,}05
= 718{,}2\ \text{calls/s}
\]

Trong điều kiện ổn định, AS cần phục vụ khoảng **718 calls/s** theo mô hình. Với latency trung bình 40ms:

\[
N_{\mathrm{AS,inflight}}\approx718{,}2\times0{,}040\approx28{,}7
\]

Khoảng 29 operations in-flight **trung bình**, không phải pool config được đề nghị. Với 30% headroom tính trên capacity danh định:

\[
\mathrm{AS\ capacity\ target}\ge
\frac{718{,}2}{1-0{,}30}
\approx1.026\ \text{calls/s}
\]

Đây chỉ là **dự toán steady-state**; burst/cold-cache/retry storm có thể cao hơn nhiều. Xác thực capacity bằng load test, AS database headroom và failure scenario.

## 57. “Chi phí” của các loại lỗi khác nhau

Cùng một HTTP response từ AS có các diễn giải performance rất khác:

| AS observation | Ý nghĩa | Retry/caching |
| --- | --- | --- |
| HTTP 200 `active:true` | Token usable theo AS caller, cần local policy | Có thể positive cache bounded nếu profile cho phép |
| HTTP 200 `active:false` | Token không usable cho caller | Không retry; negative TTL rất thận trọng nếu cho phép |
| HTTP 401 caller credential | RS–AS authentication/config issue | Không retry cùng secret; alert, fail closed |
| HTTP 403 caller policy | AS không cho caller inspect | Không giả token inactive; fail closed |
| HTTP 429 | AS caller bị rate limited | Bounded retry/backoff nếu hợp đồng cho phép |
| HTTP 500/503 | AS transient failure | Bounded retries; không tạo principal |
| TLS/timeout | AS trust/network unavailable | Fail closed, alert/limited retries |
| Malformed `active`/claims | AS response protocol invalid | Không tạo principal nếu không được validate |
| Circuit breaker open | Không có xác minh mới | Cache fresh theo policy hoặc fail closed |

Nếu hệ thống biến AS timeout thành `active:false` rồi cache 10 phút, vừa tạo availability issue vừa che AS outage. Nếu timeout làm app default `active:true`, đó là **security failure**.

Đo riêng **business denied requests** và **authentication dependency failures**; không trộn vào cùng một metric lỗi “token_invalid”.

## 58. Case study 1: cache cải thiện p50 nhưng p99 vẫn vượt SLO

Giả định:

```text
API target p99 < 120 ms
Business/edge steady latency: 30 ms
Introspection hits (95%): ~0.5 ms local
Introspection misses (5%): ~170 ms at AS p99
```

Kết quả định tính:

- `p50` API rất nhanh vì đa số requests cache hit.
- `p95` API có thể nằm gần ranh giới hit/miss distribution.
- `p99` có khả năng vẫn bao gồm remote misses, vượt 120 ms.
- Mean latency đẹp không bảo đảm tail-user experience.
- Tăng TTL có thể tăng hit rate nhưng kéo dài stale revocation window.
- Retry miss trong thời gian AS chậm làm p99 tệ hơn.

Phương án điều tra:

1. Trace đúng `p99` requests, gắn flag `l1_hit/l2_hit/as_miss`.
2. Đo pool wait và AS p99 tách biệt.
3. Kiểm AS cross-region RTT, token store locks, cold connections.
4. Tăng AS capacity/connection reuse, coalesce duplicate misses.
5. Nếu mở rộng cache TTL, phải được security owner phê duyệt theo revocation budget.
6. Regression test token revoked và `exp`.
7. Đo p99 lại với cùng token distribution/traffic shape.

Bài học: **p50 tốt không đồng nghĩa remote introspection đã rời critical path ở p99**.

## 59. Case study 2: retry storm khi AS rate limited

Giả định AS phục vụ được 1.500 introspection calls/s ở mục tiêu latency nhưng RS đang gửi 2.000 misses/s. AS trả 429/503 cho một phần requests.

Sai lầm:

```text
2.000 misses/s -> 429/503
Every failure retried 3x without jitter
Actual AS offered load grows far above 2.000/s
Pool wait increases -> timeout -> more retries
Circuit breaker misclassifies active:false as failure
All clients refresh tokens due public 401 invalid_token
```

Các lớp thất bại:

- Availability: clients không nhận được protected data.
- Performance: p99 tăng, threads/pools đầy.
- Security: nếu “cứu” bằng default allow, token chưa xác minh được cấp quyền.
- Correctness: AS caller 429/503 bị gắn sai thành token invalid.
- Cost: AS/DB CPU và egress tăng trong lúc traffic hữu ích giảm.

Khắc phục/test:

1. Bounded AS concurrency và global retry budget.
2. Response timeout + total deadline rõ.
3. Classify `active:false` là token rejection, không breaker failure.
4. Chỉ retry transient cases, backoff+jitter; respect quota.
5. Không cho client SDK refresh token vì dependency 503.
6. Thử burst/cold-cache bằng AS stub và load harness.
7. Fail closed khi không có verified fresh state.
8. Đo `attempts_per_miss`, AS offered load, queue depth và time-to-recovery.

**Khả năng chịu lỗi không đồng nghĩa “thử lại càng nhiều càng tốt”.**

## 60. Ma trận 64 ca kiểm thử chi phí remote introspection

| # | Điều kiện | Kết quả/metric phải chứng minh |
| --- | --- | --- |
| 1 | Cache disabled, 1 RS, 1 request | 1 introspection call nếu request cần authn |
| 2 | 1.000 RPS no cache | AS QPS phù hợp request arrival, không nhân ẩn |
| 3 | 90% safe cache hit | AS miss rate giảm tương ứng khi token reuse phù hợp |
| 4 | Cache hit rate rất cao nhưng p99 xấu | Traces phân biệt miss vs hit tail |
| 5 | L1 Caffeine warm | No HTTP AS on fresh hit |
| 6 | L1 miss, L2 Redis hit | No AS call, L2 latency đo được |
| 7 | L1/L2 miss | Correct AS caller and form request |
| 8 | Distinct token every request | Cache effectiveness giảm, không bịa hit |
| 9 | Hot token reused liên tục | No extra AS call khi TTL còn |
| 10 | Cache entry hard notAfter passed | Must revalidate or deny |
| 11 | Repeated hits near expiry | Không reset TTL |
| 12 | Cached `exp` trước local TTL | Không accept/cache quá exp |
| 13 | AS không trả `exp` | No infinite cache assumption |
| 14 | Negative `active:false` | Deny, no unnecessary retry |
| 15 | Negative cache key caller A vs B | Không reuse sai projection |
| 16 | Token-state cache issuer A vs B | Không cross-issuer positive reuse |
| 17 | Token-state cache Orders vs Billing | Không cross-RS scope/subject mix |
| 18 | Token-bound A presented at B | DENY, cache không nâng quyền |
| 19 | Global token membership B revoked | DENY theo membership freshness |
| 20 | Same raw T different AS caller | Correct per-caller introspection |
| 21 | HMAC index generated | No raw token in Redis key/log |
| 22 | Cache HMAC key rotated | Old entries không kéo dài expiry |
| 23 | L2->L1 copy with 2s left | Max 2s additional cached validity |
| 24 | Redis failure with L1 fresh | Reuse chỉ nếu policy cho phép |
| 25 | Redis failure with L1 expired | Fail closed on AS miss/outage |
| 26 | AS outage with cache disabled | Fail closed, no principal |
| 27 | AS outage with positive cache expired | Fail closed, no stale allow |
| 28 | AS outage with approved fresh cache | Enforce absolute expiry and ACL |
| 29 | AS HTTP 200 `active:false` | Token rejected; not dependency outage |
| 30 | AS HTTP 401 caller secret wrong | Not mistaken for expired user token |
| 31 | AS HTTP 429 | Retry budget bounded |
| 32 | AS HTTP 503 | No fail-open, classify unavailable |
| 33 | AS read timeout | Total deadline bounded |
| 34 | AS connect timeout | Total deadline bounded |
| 35 | AS TLS trust failure | Không disable certificate checks |
| 36 | Pool exhausted | Bounded acquire queue/wait |
| 37 | 20 pods each pool 100 | Global in-flight capacity budget observed |
| 38 | HTTP client recreated each request | Test/instrumentation catches connection churn |
| 39 | Warm connection pool | Handshake rate giảm so cold baseline |
| 40 | Mixed AS hosts/credentials | Correct caller isolation; no secret mix |
| 41 | Token with long scope/claims | Parse cost/memory bounded |
| 42 | AS token store cold | Record AS DB read latency |
| 43 | 100 concurrent misses same T | Single-flight avoids huge duplicate calls |
| 44 | 100 misses with different trust contexts | No cross-context coalescing |
| 45 | AS returns active:false to all waiters | All denied |
| 46 | AS timeout in single-flight | All waiters fail closed, futures cleaned |
| 47 | Cache entries expire simultaneously | Bounded AS spike/jitter within hard TTL |
| 48 | AS revoke during inflight active result | No cache resurrection beyond fence policy |
| 49 | Revocation event lost/delayed | Revoke visibility SLO measured |
| 50 | Redis restored old snapshot | No revoked/expired entry resurrection |
| 51 | AS outage at same time as cold cache | Graceful denial, no allow fallback |
| 52 | New pods autoscale rapidly | No uncontrolled AS connection surge |
| 53 | One AZ fails over to other region | Cross-region RTT/AS saturation measured |
| 54 | Two RS hops serially introspect | Logical request AS calls measured |
| 55 | Gateway validates token then downstream | Downstream trust boundary still valid |
| 56 | Local scope check after token cache hit | No bypass of authorization |
| 57 | Tenant owner/ACL check after hit | No cross-tenant/business data leak |
| 58 | DPoP cached token, proof invalid | DENY despite cached active |
| 59 | mTLS cached token, cert wrong | DENY despite cached active |
| 60 | Metrics labels include raw bearer | Privacy test fails |
| 61 | APM includes AS Basic secret/form body | Privacy test fails |
| 62 | AS p99 slow while API p50 good | End-to-end p99 identifies bottleneck |
| 63 | Retry attempts increase during AS 503 | Alert on amplification, bounded |
| 64 | Valid token, healthy AS, correct resource | Authenticated positive path works |

**Test design:** các hàng performance cần benchmark với workload và baseline rõ; các hàng security cần negative assertion trên **không có principal/data/side effects**; các hàng cache cần fake Clock và có thể Redis multi-pod integration. Không chọn cách “mock AS luôn trả active:true” rồi tuyên bố toàn bộ cache/resilience đã đúng.

## 61. Checklist triển khai performance an toàn

### Đo và dự toán

- [ ] Đã đo RPS authenticated thực, fan-out và AS attempts/miss.
- [ ] AS p50/p95/p99, client pool-wait/connection metrics và API p99 rõ.
- [ ] Có phân loại L1/L2 hit, miss, AS active/inactive và AS errors.
- [ ] Phân biệt mean latency vs percentile của tổng.
- [ ] Little's Law chỉ dùng để hiểu in-flight/queue, không tự đặt thread count.
- [ ] Có capacity budget cho AS, token store, DB, login/token endpoint.
- [ ] Test cold-cache, autoscale, failover, retry storm và token churn.
- [ ] Đã ước tính AS calls/day, compute, egress, cache/ops costs dựa số thật.

### Kết nối, timeout, retry

- [ ] Reuse HTTPS client/connection pool; validate TLS.
- [ ] Đo connect, read, pool acquire và total operation deadline.
- [ ] Total authn budget phù hợp API deadline.
- [ ] Không tạo unlimited threads, pending calls hoặc queue.
- [ ] Retry có cap/backoff/jitter, không retry `active:false`.
- [ ] AS 401 caller credential được alert, không gắn nhãn user revoked.
- [ ] AS 429/503/timeout phân biệt và fail closed.
- [ ] Circuit breaker không coi invalid token là AS outage.
- [ ] Không có default authenticated principal khi dependency down.

### Cache và độ tươi

- [ ] Positive cache dùng verified token facts, không raw token.
- [ ] `exp` là hard cap nếu response có; missing exp không thành infinite TTL.
- [ ] TTL còn ràng buộc revoke/claim freshness và clock margin.
- [ ] Cache hit không gia hạn positive TTL.
- [ ] Cache key gồm issuer/RS/caller/tenant profile khi result phụ thuộc.
- [ ] Membership/decision/response cache dùng tenant/owner scope riêng.
- [ ] Negative cache có TTL/admission/caller context phù hợp.
- [ ] L1/L2 giữ cùng absolute notAfter, không reset TTL khi copy.
- [ ] Single-flight coalescing đúng trust-context key.
- [ ] Invalidation/epoch fence chống delayed response resurrect.
- [ ] Redis restore/cold start/evictions không fail open.
- [ ] DPoP/mTLS proof và ACL vẫn được kiểm khi cached state hit.

### Spring/observability và QA

- [ ] Spring Security bean thực tế wired `OpaqueTokenIntrospector` đúng.
- [ ] Không mặc định Boot config tự có cache/timeout/metrics custom.
- [ ] Có WireMock/MockWebServer HTTP AS contract tests.
- [ ] `opaqueToken()` helper không được dùng để kết luận đã test remote call.
- [ ] Có test scope/audience/tenant và wrong-caller projection.
- [ ] Có dashboard p99, AS errors, retry amplification, pool queue và cache age.
- [ ] Metric tags bounded; không raw token/sub/email/PII.
- [ ] Benchmark so sánh cùng token distribution/topology/load.
- [ ] Test AS outage + expired cache và revoke-to-deny.
- [ ] Security owner phê duyệt mọi thay đổi TTL/revocation semantics.
- [ ] Release gate chạy tests sẽ fail nếu cache bỏ context hoặc chấp nhận expired T.

## 62. Câu hỏi tự kiểm tra

**1. Remote introspection tăng latency vì đâu?**  
Thêm AS HTTP round trip, TLS/pool wait, AS processing/token-store lookup và parsing trên critical path.

**2. Opaque token có bắt buộc RS call AS mỗi request không?**  
Nếu cần xác minh và không có cache/alternative security contract, thường có; có thể dùng cache theo RFC 7662 với đánh đổi freshness.

**3. AS HTTP 200 `active:false` là service failure không?**  
Không. Đó là introspection response hợp lệ cho token unusable với caller hiện tại.

**4. Vì sao không suy `p95 API = p95 AS + p95 DB`?**  
Percentile của tổng phụ thuộc distribution và correlation; phải đo end-to-end.

**5. 2.000 calls/s và latency trung bình 45ms tương ứng bao nhiêu in-flight theo Little’s Law?**  
Khoảng 90 operations.

**6. 5.000 API RPS, 95% safe hit, một AS check/request, không retry → AS RPS bao nhiêu?**  
Khoảng 250 calls/s trong mô hình đơn giản.

**7. Cache hit 99% có bảo đảm p99 API tốt không?**  
Không. Nhóm 1% misses có thể quyết định p99 và dễ bị AS tail latency.

**8. RFC 7662 yêu cầu gì nếu AS response có `exp`?**  
Không được cache response quá thời điểm exp.

**9. Cache TTL dài có rủi ro nào?**  
Kéo dài trạng thái cũ khi revoke, claim/membership/policy thay đổi.

**10. Vì sao expire-after-access nguy hiểm cho positive token cache?**  
Request liên tục có thể reset expiry và kéo dài quyền đã revoke.

**11. Vì sao không dùng raw token làm Redis key?**  
Bearer token là credential; cache dumps/logs có thể làm lộ và bị replay.

**12. Cache key chỉ theo HMAC(T) có đủ không?**  
Không khi AS response phụ thuộc issuer, RS caller, resource hoặc tenant trust context.

**13. Khi AS down và cache đã expired thì sao?**  
Fail closed, không tự tạo principal.

**14. Single-flight giảm chi phí thế nào?**  
Gộp nhiều misses đồng thời cho cùng token/trust context thành một call in-flight.

**15. Có nên retry `active:false` để cải thiện availability?**  
Không. Nó là token rejection, retry chỉ tăng load.

**16. Circuit breaker có nên tính mỗi invalid token là AS error không?**  
Không; nếu vậy attacker có thể gây breaker OPEN bằng random bad tokens.

**17. Đổi Servlet client thành reactive có loại bỏ AS latency không?**  
Không; có thể giảm blocked threads nhưng không xóa network hop hoặc AS capacity limit.

**18. Vì sao benchmark chỉ dùng một hot token không đáng tin?**  
Nó làm cache hit rate phi thực tế, che cache-cardinality và cold-token misses.

**19. Điều kiện nào cho phép một tối ưu cache được xem là thành công?**  
Giảm latency/calls/cost trong khi vẫn đáp ứng `exp`, revoke-to-deny, audience/tenant/ACL, fail closed và privacy.

**20. Kết luận cốt lõi?**  
**Đo cost end-to-end; giảm remote calls và queue/handshake/retries có kiểm soát; tuyệt đối không biến một cache hit hay AS outage thành quyền truy cập chưa được xác minh.**

## 63. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS–AS introspection protocol và các cân nhắc cache.
- [RFC 7662 `2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): HTTP POST, form-urlencoded token, token_type_hint.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active, caller-specific projection và caching.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): revoke liveness, stale cache, hard `exp`.
- [RFC 7662 `5 — Privacy Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-5): hạn chế lộ PII trong introspection results.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token/grant revocation semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer request/challenge; không để token bị leak.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): replay prevention/audience/sender restriction.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource-specific audience.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender binding và request proof không được cache thành blanket permission.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, default AS check, customization.
- [Spring Security — Servlet Resource Server Architecture](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): authentication filter/provider pipeline.
- [Spring Security — MockMvc OAuth 2.0 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` mock Authentication và giới hạn test.
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive AS introspection pipeline.
- [OpenTelemetry — HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): `http.client.request.duration` và network/client metrics.
- [OpenTelemetry — HTTP Spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP client spans, retries/redirects.
- [Caffeine — Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction): expire-after-write, expire-after-access và cache policies.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): server-side key TTL.
- [WireMock — Fault Simulation](https://wiremock.org/docs/simulating-faults/): latency, network faults và AS HTTP stubs.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default và per-resource authorization.
- [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): trust-bound tenant context và cache/data isolation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): không log token, secret hoặc PII.
- [Little’s Law — Queueing Theory Reference (Wikipedia overview)](https://en.wikipedia.org/wiki/Little%27s_law): `N=λW` cho stable systems, hiểu concurrency/queueing.

> **Ghi nhớ:** **Chi phí remote introspection không chỉ là một HTTP RTT**; nó làm tăng AS QPS, network/TLS/connection-pool wait, concurrency, token-store IOPS và tail latency, đặc biệt khi nhiều RS hops, retry hoặc cache cold start. **Đo trước khi tối ưu** bằng AS attempts/miss, p50/p95/p99 end-to-end, `http.client.request.duration`, pool queue, cache hit/miss và AS error categories. Connection reuse, deadlines, bounded retries, single-flight và L1/L2 cache có thể giảm chi phí, nhưng RFC 7662 yêu cầu không cache quá `exp`, còn security policy phải kiểm stale revoke, issuer/RS caller/tenant contexts, ACL và sender proof. **Khi AS không xác minh được token và không có verified fresh cache entry, Resource Server phải fail closed; latency thấp không bao giờ được mua bằng quyền truy cập trái phép.**



