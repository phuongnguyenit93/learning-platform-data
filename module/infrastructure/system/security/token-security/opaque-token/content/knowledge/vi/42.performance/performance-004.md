# Connection pooling cho OAuth 2.0 opaque-token introspection

**Chương:** Performance  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Một **Resource Server (RS)** dùng OAuth 2.0 **opaque access token** thường phải gửi HTTP `POST` tới **Authorization Server (AS)** qua **token introspection** (RFC 7662) để xác định token còn `active` hay không. Nếu ứng dụng tạo một TCP/TLS connection mới mỗi khi xác thực, chi phí connect, TLS handshake, DNS khi cần, socket allocation và CPU có thể tăng mạnh. Nhưng nếu đặt **connection pool** sai, những request đang chờ xác thực có thể xếp hàng dài, một tenant chiếm hết kết nối, kết nối idle bị load balancer đóng hoặc credential/certificate bị dùng sai AS.

**Connection pooling** là kỹ thuật giữ và phân phối **những kết nối HTTP/TCP/TLS có thể tái sử dụng** giữa nhiều yêu cầu mạng, thay vì tạo mới liên tục. Với opaque token, mục tiêu cụ thể là giảm chi phí của **RS → AS introspection** mà vẫn duy trì chính xác **issuer, audience, scope, expiration, revocation, tenant, OAuth client authentication và sender binding**.

> **Điểm an toàn:** Pool kết nối **không phải cache token validation**. Việc có kết nối HTTP tới AS đang mở **không chứng minh access token còn hiệu lực**. Nếu AS không trả kết quả đáng tin, RS phải **fail closed**; tuyệt đối không tự bỏ introspection, tắt TLS hay gửi raw token sang host khác chỉ để tránh chờ pool.

Ví dụ chủ yếu dựa trên **Spring Boot 3.x / Spring Security 6.5.x Servlet Resource Server**, Java 17+ và **Apache HttpClient 5 classic/blocking**. Những version khác, đặc biệt Spring Boot 4 / Spring Security 7.x, có API và mặc định khác; luôn kiểm BOM, Javadoc và test thực tế. Tất cả URI, token, client secret và số ms/connections/RPS trong bài đều là **fixture hoặc giả định minh họa**, không phải thông số tiêu chuẩn.

## 1. Học xong bài này cần hiểu gì?

Sau bài này, người học có thể:

1. Giải thích **HTTP persistent connection / keep-alive**, pool lease/release, idle/TTL và phạm vi một `route`.
2. Phân biệt **pool connections**, **authentication cache**, **thread pool**, **token issuance/refresh** và **request retry**.
3. Vẽ critical path **Bearer filter → opaque introspector → HTTP pool → AS → authorization**.
4. Đọc các metric **leased, available, pending, pool-acquire wait, connect/TLS/read latency, timeout**.
5. Ước lượng connection demand theo **Little's Law** và hiểu khi nào tăng pool làm AS quá tải.
6. Cấu hình HTTP client dùng chung có **total/per-route limits**, connection TTL/idle eviction, request timeouts và TLS validation.
7. Wire một **pooled `RestOperations`** vào `SpringOpaqueTokenIntrospector` đúng cách trong Spring Security 6.x.
8. Kiểm tra **HTTP Basic hoặc mTLS RS credentials** không bị gửi nhầm issuer/proxy/tenant.
9. Kiểm thử **pool exhaustion**, stale idle connection, AS failover, rolling restart, credential rotation và timeout.
10. Tối ưu p95/p99 mà không làm giảm tiêu chuẩn **active/audience/scope/exp/revoke/fail-closed**.

## 2. Chỗ nào trong luồng xác thực thực sự dùng pool?

Một request điển hình:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant POOL as RS HTTP Connection Pool
    participant AS as Authorization Server
    C->>RS: GET /orders/42 + Bearer A
    RS->>RS: BearerTokenAuthenticationFilter
    RS->>POOL: Lease connection for trusted AS route
    alt Idle reusable connection exists
        POOL-->>RS: Existing authenticated transport connection
    else New connection allowed under pool limit
        POOL->>AS: DNS/TCP/TLS setup
        AS-->>POOL: Established connection
        POOL-->>RS: New connection
    else Pool saturated
        Note over RS,POOL: Wait bounded by pool lease timeout
    end
    RS->>AS: POST /introspect token=A; RS caller credentials
    AS-->>RS: HTTP 200 {"active":true,...}
    RS->>POOL: Release reusable connection
    RS->>RS: Validate aud/scope/exp/tenant/owner
    RS-->>C: 200 / 401 / 403 by security policy
```

**Trách nhiệm của từng tầng**:

| Tầng | Làm gì? | Không được làm gì? |
|---|---|---|
| OAuth Client | Gửi Bearer access token tới protected API. | Không chọn AS introspection URL tùy ý cho RS. |
| Spring Security filter/provider | Tạo hoặc từ chối Authentication theo token. | Không cho phép khi AS timeout vì “đã có connection”. |
| `OpaqueTokenIntrospector` | Nhận kết quả active/metadata từ AS. | Không suy `active:true` từ HTTP 200 mà bỏ field `active`. |
| HTTP client + pool | Lease/reuse kết nối tới **trusted AS route**, áp timeout/TLS/proxy. | Không cache quyền token hoặc đổi AS/credential bừa bãi. |
| Authorization Server | Xác thực RS caller, xác minh token và trả `active`. | Không nên tiết lộ metadata cho RS không có quyền introspection. |
| Domain authorization | Kiểm audience/scope/tenant/object theo policy. | Không tin rằng `active:true` đồng nghĩa được đọc mọi dữ liệu. |

### Pool không nằm ở chỗ nào?

- `SecurityContextHolder` không phải HTTP connection pool.
- Cache `OAuth2AuthenticatedPrincipal` không phải pool socket.
- Database connection pool (HikariCP) là dependency khác với HTTP pool tới AS.
- Token cache trong AS là state-lookup cache, không giống pool RS→AS.
- **Refresh token grant** thuộc OAuth Client→AS, không do Resource Server tự làm.

## 3. Không có pooling: từng request dựng TCP/TLS mới

Với một HTTP client tạo kết nối mới cho mỗi `POST /introspect`:

```text
Request #1
  -> DNS if needed -> TCP connect -> TLS handshake -> POST -> AS -> close

Request #2
  -> DNS if needed -> TCP connect -> TLS handshake -> POST -> AS -> close

Request #3
  -> DNS if needed -> TCP connect -> TLS handshake -> POST -> AS -> close
```

Chi phí thường bao gồm:

- **TCP handshake**, RTT, socket setup và kernel resources.
- **TLS handshake**/certificate verification, CPU và network RTT; TLS 1.3/session resumption có thể thay chi phí nhưng không bằng zero.
- **mTLS client certificate/key operations**, nếu introspection caller dùng mTLS.
- **DNS resolution** khi cache DNS không còn, không phải bắt buộc trong mọi request.
- **Connection cleanup**, ephemeral ports và TIME_WAIT khi tạo/đóng nhiều connections.
- **AS/Load balancer accept rate**, SYN queues, TLS termination capacity.

**Đừng mặc định mỗi request luôn DNS lookup**: HTTP clients và OS có caching DNS; đo tầng DNS thật trong môi trường.

### Mô hình latency minh họa

| Thành phần | Mỗi request không pooling | Pool hit (giả định) |
|---|---:|---:|
| Pool lookup/lease | Không đáng kể | 0,2 ms |
| TCP connect | 8 ms | 0 ms |
| TLS handshake | 18 ms | 0 ms |
| HTTP request/AS/response | 30 ms | 30 ms |
| Release/cleanup | 2 ms | 0,2 ms |
| **Tổng minh họa** | **58 ms** | **30,4 ms** |

Số liệu chỉ là **trace giả định**, không phải benchmark. Nếu AS ở vùng xa, RTT cao; nếu connection idle bị đóng, pool “hit” nhưng lần reuse thất bại và phải reconnect. Nếu AS đang queue 300ms thì tiết kiệm 26ms handshake không giải quyết bottleneck chính.

## 4. HTTP keep-alive và pool không giống nhau hoàn toàn

**HTTP persistent connection / keep-alive** nghĩa là một kết nối có thể dùng cho nhiều request theo protocol và server/client policy. **Pool** quản lý **tập kết nối** đang chờ hoặc đang dùng:

```text
Trusted AS route: https://auth.example.test:443

Pool slots:
    C1: leased to request A
    C2: leased to request B
    C3: idle / available
    C4: expired (to be discarded)

Request C:
    -> lease C3 (reuse)
    -> POST /introspect
    -> consume/close response body
    -> release C3 to pool
```

### Các trạng thái quan trọng

| Trạng thái | Nghĩa | Metric |
|---|---|---|
| **Leased/active** | Connection đang được một logical operation sử dụng. | `leased` |
| **Available/idle** | Connection đã trả lại pool, có thể lease nếu còn healthy. | `available` |
| **Pending/waiters** | Request đang chờ connection slot. | `pending` |
| **Max total** | Trần connections ở connection manager. | `maxTotal` |
| **Max per route** | Trần connections cho một route cụ thể. | `defaultMaxPerRoute` hoặc route override. |
| **Expired/stale** | Không còn được tái sử dụng theo TTL/idle/health. | Evicted/stale counts nếu instrumentation có. |

**Connections ≠ concurrent requests trong mọi HTTP version**: với **HTTP/1.1 classic** thường một in-flight request trên một leased connection; với **HTTP/2 multiplexing**, nhiều streams có thể chia sẻ một connection, nên giới hạn concurrency cần xét **max streams và HTTP client capabilities**. Không áp dụng phép tính HTTP/1.1 y nguyên cho HTTP/2.

## 5. Lifecycle: tạo, lease, sử dụng, release và evict

```mermaid
flowchart TD
    Q["New introspection request"] --> P{"Available trusted route connection?"}
    P -->|"yes"| V["Validate reusable / lease"]
    P -->|"no"| C{"Below per-route and total caps?"}
    C -->|"yes"| N["Open TCP + TLS to trusted AS"]
    C -->|"no"| W["Pending lease queue"]
    W --> T{"Lease timeout or cancellation?"}
    T -->|"yes"| F["Fail closed; capacity/dependency error"]
    T -->|"no, slot available"| V
    N --> X["POST token introspection"]
    V --> X
    X --> Y{"Transport response completed?"}
    Y -->|"yes, fully consumed"| R["Release reusable connection"]
    Y -->|"broken/timeout/closed"| D["Discard connection"]
    R --> E{"TTL/idle/keep-alive still allows reuse?"}
    E -->|"yes"| ID["Available for next request"]
    E -->|"no"| D
```

**Hành vi thực tế do client library quyết định**. Lúc lease, một connection đã bị AS/LB đóng từ trước có thể phát hiện lỗi; response body không được consume/close có thể khiến connection không về pool, làm `leased` tăng mãi.

### Vai trò của response lifecycle

Với HTTP client tự quản lý `ClientHttpResponse` hoặc streaming:

- Đọc body/parse đúng schema.
- Đóng response đúng cách kể cả exception.
- Không giữ InputStream mở sau khi request kết thúc.
- Không tiêu thụ body không giới hạn nếu AS trả JSON quá lớn.
- Test pool `leased` trở về baseline sau success, 401/503, malformed body và timeout.

Spring `RestTemplate` thường quản lý response theo contract của nó, nhưng **custom interceptor/request callback** vẫn có thể làm lộ resource nếu thao tác sai.

## 6. HTTP/1.1 so với HTTP/2 multiplexing

| Khía cạnh | HTTP/1.1 pooled connections | HTTP/2-capable client/AS |
|---|---|---|
| Đồng thời request trên một connection | Thông thường một request đang xử lý/connection. | Nhiều streams có thể đồng thời. |
| Overhead TCP/TLS | Giảm bằng reuse nhiều connections. | Có thể giảm số connections nhờ multiplexing. |
| Giới hạn concurrency | Per-route/total pool slots. | Streams/connection + client/server limits + pool policy. |
| Head-of-line | Mỗi connection gắn một request; chờ pool khi hết slots. | Có thể gặp TCP-level HOL hoặc stream scheduling; không phải hết head-of-line ở mọi tầng. |
| Tuning | Leased/pending/connect/reuse. | Active streams, max concurrent streams, flow control, reconnect. |
| Java implementation | Apache HttpClient 5 classic `PoolingHttpClientConnectionManager`. | Cần HTTP/2-capable async client/stack đã được thử tương thích. |

**Không tự tuyên bố `RestTemplate + HttpComponentsClientHttpRequestFactory` sẽ multiplex HTTP/2** chỉ vì server hỗ trợ HTTP/2. Kiểm HTTP client implementation/ALPN/negotiated protocol thực tế.

### Khi nào HTTP/2 có thể giúp?

Một AS regional endpoint có nhiều requests nhỏ cùng lúc có thể hưởng lợi từ multiplexing nếu client/server đủ hỗ trợ; nhưng các giới hạn AS processing, rate-limit và client certificate vẫn tồn tại. Benchmark cold/warm và dưới tải, không chuyển protocol với giả định mọi p99 sẽ giảm.

## 7. Route trong Apache HttpClient là gì?

**Per-route** không nhất thiết tương đương mỗi tenant, mỗi URI path hoặc mỗi hostname ứng dụng. Một `HttpRoute` có thể gồm **target host + scheme/port + proxy/local route/tunnel characteristics**.

```text
https://auth.example.test:443/oauth2/introspect
https://auth.example.test:443/realm/acme/introspect
https://auth.example.test:443/realm/globex/introspect

May share the same target route/transport pool.
The path does NOT automatically create a different pool.
```

Vì thế:

- `setMaxConnPerRoute(40)` thường giới hạn **trong phạm vi route**, không tự tách Acme/Globex nếu cùng host.
- Nếu hai tenants dùng cùng AS host nhưng mTLS certificates khác, **không thể chỉ dựa vào path** để cô lập kết nối.
- `MaxConnTotal` giới hạn toàn manager, có thể khiến một AS chiếm capacity của AS khác.
- Proxy có thể thay route key, ảnh hưởng reuse và TLS tunnel.

### Không để dữ liệu Client tự quyết route

Opaque token không mang issuer đọc được theo hợp đồng thông thường. **Không lấy AS URL từ `X-Issuer`, `iss` tự decode từ opaque string hoặc request query của Client** để gửi raw token sang một host tùy ý; đó có thể là SSRF/token exfiltration.

Chọn AS từ **trusted tenant/resource registry** và cố định cho một logical introspection request; nếu có failover, chỉ giữa endpoints cùng trust domain được duyệt.

## 8. Max total và max per-route

Hai giới hạn chính với Apache classic pooling:

```text
maxTotal = 120
defaultMaxPerRoute = 40

AS A route:
    <= 40 live pooled connections

AS B route:
    <= 40 live pooled connections

Across all routes:
    <= 120 pooled connections
```

Đây là **cấu hình giả định**. Nếu có bốn AS routes cùng cần 40 connections, tổng nhu cầu có thể là 160, nhưng `maxTotal=120` khiến một số requests phải đợi dù mỗi route chưa đạt giới hạn riêng.

### Đừng lấy MaxTotal = RPS

`RPS` là rate requests/second. `Connections` là số in-flight transports có thể cần. Hai đại lượng liên hệ qua **duration và concurrency**, không bằng nhau.

### Thay đổi con số có rủi ro

| Thay đổi | Có thể cải thiện | Có thể làm tệ hơn |
|---|---|---|
| Tăng per-route limit | Giảm pool waiting khi AS khỏe còn dư capacity. | AS overload/429, TLS CPU/FD usage cao. |
| Tăng maxTotal | Bớt cạnh tranh giữa routes. | Hết ephemeral ports/FD hoặc vượt AS capacity. |
| Giảm per-route limit | Bảo vệ AS trước burst/retry. | Pending queue cao/p99 API tăng nếu quá thấp. |
| Giảm maxTotal | Giảm resource footprint. | Noisy-neighbor, pool starvation đa routes. |

**Chọn pool dựa trên measured offered load, AS capacity, concurrency và tail latency**, không copy `maxConnTotal=200` trong ví dụ chính thức thành một “giá trị chuẩn”.

## 9. Little's Law để ước lượng connection demand

Với hệ thống ổn định, **Little's Law**:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số operations trung bình trong boundary đo.
- \(\lambda\): throughput operations/s.
- \(W\): thời gian trung bình một operation tồn tại trong boundary (giây).

### Ví dụ in-flight introspection

Giả sử một RS pod xử lý **600 introspection calls/s**, average remote service time **50ms**:

\[
L_{\mathrm{inflight}} \approx 600 \times 0.05 = 30
\]

Khoảng **30 in-flight calls trung bình**. Nếu AS tăng latency thành 200ms mà throughput vẫn 600/s:

\[
L_{\mathrm{inflight}} \approx 600 \times 0.2 = 120
\]

Nếu pool có 40 connections, requests sẽ **pending/queue** và throughput có thể không giữ được 600/s. Khi tính cả pool wait trong \(W\), \(L\) phải tính **leased + queued** tương ứng, không đồng nhất trực tiếp với open sockets.

### Headroom, peak và phân phối

Một pool size 30 đúng bằng average concurrent calls **thường thiếu headroom cho bursts và p99**. Nhưng đặt 300 cũng không tốt nếu AS chỉ chịu 50 active calls. Cần đo:

1. `leased`/`pending` p50/p95/p99 và peak theo từng route.
2. Connection acquisition latency.
3. AS p95/p99 latency và 429/503/timeout.
4. CPU, FD/memory, network, client thread count.
5. Traffic burst shape/token reuse/cache miss.
6. Rate-limit/quota theo RS introspection credential.

**Little's Law là phép ước lượng trung bình**, không phải thuật toán duy nhất để tính safe pool size.

## 10. Connection pooling so với authentication caching

Hai cơ chế thường bị gọi chung là “cache” nhưng có ý nghĩa hoàn toàn khác:

| Cơ chế | Cache/reuse thứ gì? | Có cần gửi AS request tiếp không? | Tác động revoke/exp |
|---|---|---|---|
| **Connection pool** | TCP/TLS transport connection. | **Có**, mỗi introspection vẫn phải gửi. | Không làm `active:true` stale; không thay quyết định AS. |
| **Positive introspection cache** | `active:true` và principal/metadata đã kiểm. | Có thể **không** trên cache hit được phép. | Có thể trì hoãn revoke; TTL ≤ `exp`, policy/no-store. |
| **Negative introspection cache** | Verified `active:false` marker nếu AS cho phép. | Có thể không trên cache hit. | Có thể false-deny nếu replication lag/TTL dài. |
| **AS token-store cache** | Backend lookup/status của AS. | RS vẫn gửi HTTP call. | Phụ thuộc consistency của AS. |
| **Client refresh token state** | Credential Client dùng xin access token mới. | Không thay RS introspection. | Grant rotation/revocation riêng. |

### Ví dụ quan trọng

```text
Persistent TCP/TLS connection reused 10,000 times:
    + saves repeated connection setup
    + each AS introspection still checks token state

Cached active result reused 10,000 times:
    + may avoid AS HTTP calls
    - token state freshness/revocation must be bounded
```

**Tối ưu pooling trước khi tăng TTL authentication cache** thường là một hướng ít đánh đổi security freshness hơn, vì vẫn hỏi AS cho mỗi request. Tuy nhiên pooling cũng có rủi ro credentials/issuer/TLS và capacity cần kiểm.

## 11. Idle timeout, connection TTL và token `exp` là ba thứ khác nhau

Ba khái niệm dễ bị trộn lẫn:

| Khái niệm | Đối tượng | Ví dụ | Quyết định |
|---|---|---|---|
| **Idle timeout** | Một TCP/TLS connection không được sử dụng. | Đóng connection sau 30s idle. | Pool có thể reuse connection idle không? |
| **Connection TTL** | Tuổi đời tối đa của một pooled connection. | Hủy sau 5 phút kể cả nhiều lần reuse. | Bao lâu trước khi phải reconnect/renegotiate? |
| **Access token `exp`** | Validity của OAuth credential. | Token hết hạn sau 10 phút. | RS có được cấp quyền theo credential không? |
| **Introspection cache TTL** | Tuổi kết quả `active:true` đã được AS kiểm. | Giới hạn 5s theo revoke SLA. | Có thể bỏ remote call khi cache hit không? |

**Không bao giờ dùng connection TTL làm thời gian hiệu lực của access token.** Một connection được reuse 30 phút không khiến token được gửi 30 phút trước vẫn active. Mỗi request introspection độc lập cần kết quả AS/verified cache còn hạn.

### Idle và lifetime hoạt động độc lập

```text
Connection C1 created at T0
T+10s: introspection A uses C1
T+20s: introspection B uses C1
T+30s: introspection C uses C1

Idle timeout = 15s
    -> no idle period exceeded; may remain alive

Absolute connection TTL = 25s
    -> C1 should not be reused at T+30s
    -> establish replacement connection
```

**Idle timeout** không thay **absolute TTL**: nếu traffic liên tục, idle timeout có thể không bao giờ trigger. Ngược lại, TTL quá ngắn gây reconnect/TLS churn dù connection đang khỏe.

## 12. Keep-Alive header, server idle timeout và load balancer

AS hoặc reverse proxy có thể đóng idle connection trước khi RS định reuse. Ví dụ:

```text
AS load balancer idle timeout:  20s
RS pool idle reuse limit:       60s

T+0:  connection C1 established
T+2:  response complete, C1 idle
T+22: LB closes C1
T+30: RS leases C1 thinking it is reusable
T+30: request may fail on stale connection
```

### Hệ quả

- TCP reset/`NoHttpResponseException` khi dùng connection đã chết.
- Tăng p99 do reconnect/retry.
- AS call count có thể tăng bất ngờ.
- Nếu HTTP request đã được AS xử lý nhưng response mất, kết quả không xác định và retry cần contract.

### Chiến lược

1. Biết **AS/LB idle timeout** nếu có contract đáng tin.
2. Đặt client idle expiry/eviction **ngắn hơn vừa phải** so với idle timeout upstream, có tính vùng mạng và tài nguyên.
3. Bật validation-after-inactivity/stale check khi client library hỗ trợ và đã đo chi phí.
4. Thu hồi kết nối hết TTL/idle; không tái sử dụng socket nghi ngờ hỏng.
5. Không tự retry mọi `POST` khi stale connection; xem RFC 7662 introspection repeatability contract.
6. Test idle gap lớn hơn AS/LB timeout bằng fault injection/real socket, không chỉ stub JSON.

**Không dựa vào `Connection: keep-alive` như một cam kết server sẽ giữ kết nối mãi**. HTTP/1.1 persistent connections có thể bị đóng bất kỳ lúc nào; pool phải xử lý trạng thái đóng và quay lại kết nối mới đúng policy.

## 13. Stale connection validation và chi phí kiểm tra

Một connection từng healthy có thể stale vì:

- AS rolling restart hoặc Load Balancer rebalancing.
- NAT/firewall idle cleanup.
- Idle timeout tại AS hoặc intermediary.
- Network half-open, TCP reset, route/proxy thay đổi.
- AS chủ động `Connection: close` sau response.

**Validation after inactivity** của HTTP client có thể giúp phát hiện socket đóng trước khi gửi request. Nhưng kiểm tra stale không luôn phát hiện mọi lỗi network ngay lập tức, và nó cũng có overhead.

### Quyết định cần đo

| Triệu chứng | Điều tra |
|---|---|
| Requests đầu sau 30–60s idle thường bị reset. | Idle eviction/validate-after-inactivity. |
| Mỗi request đều kết nối mới. | Pool lifecycle, keep-alive/server close. |
| Pool `leased` không giảm. | Response chưa đóng, streaming leak, cancellation. |
| Idle connections rất nhiều dù RPS thấp. | Idle eviction và max idle/capacity. |
| Kết nối sống lâu bị gửi tới AS node đã draining. | Connection TTL/DNS/LB behavior. |

### Khác timeout

`validateAfterInactivity` không phải **connectionRequestTimeout**, cũng không thay **connectTimeout**, **responseTimeout** hay **overall authentication deadline**. Cần đo từng lớp thời gian riêng.

## 14. DNS, IP rotation và “sticky connections”

Một AS hostname có thể trỏ tới nhiều IPs và thay đổi trong rollout:

```text
auth.example.test -> 10.0.1.10, 10.0.1.11 at T0
auth.example.test -> 10.0.2.10, 10.0.2.11 at T1
```

Pool có thể reuse TCP/TLS connection đã mở tới IP cũ, vì **DNS chỉ được dùng khi cần tạo connection mới**. Do đó:

- Giảm DNS TTL không tự đóng những connections đang sống.
- Không nên pin connection TTL vĩnh viễn nếu AS/LB cần rotation.
- Quá ngắn TTL làm TLS/connect churn; quá dài TTL có thể làm failover chậm.
- Một circuit breaker/routing policy cần xác định trusted **AS issuer/domain**, không đổi endpoint dựa trên opaque token của Client.

### Kiểm rolling restart

```text
Start:
    AS node 1 and node 2 healthy
    RS has 20 pooled connections

During:
    Node 1 drained/shutdown
    DNS/LB removes node 1

Expected:
    Existing requests handled or fail within deadline
    Broken connections discarded
    New connections reach healthy trusted endpoints
    No unknown-host/HTTP downgrade/token leak
    Resource Server continues to enforce active/aud/scope
```

**Không tự retry AS B với khác issuer** để “đạt availability”; failover chỉ tới endpoint cùng trust domain với token-state consistency đã được duyệt.

## 15. Socket, file descriptor và ephemeral ports

Không có pool hoặc pool bị tạo quá nhiều sẽ tốn tài nguyên OS:

- **File descriptors/sockets** ở RS và AS.
- **TCP TIME_WAIT** sau nhiều kết nối ngắn; client ephemeral ports theo network tuple/OS behavior.
- **Memory của TLS sessions**, buffers và connection state.
- CPU cho TLS handshake/cert validation.
- SYN backlog/accept queues ở AS hoặc ingress.

### Dấu hiệu trong production

```text
connect errors increase
too many open files
ephemeral port exhaustion / cannot assign requested address
AS TLS handshake CPU spikes
short-lived connections >> actual introspection request count
```

### Không khắc phục chỉ bằng sysctl

Tăng FD/ephemeral port range có thể hữu ích theo capacity policy, nhưng trước tiên kiểm:

1. Có vô tình tạo `new RestTemplate/new HttpClient` mỗi request không?
2. Pool được chia sẻ/singleton đúng application lifecycle không?
3. Response body/HTTP client được close/release không?
4. Kết nối có bị `Connection: close` do AS/proxy hoặc request factory?
5. Idle eviction có khiến mọi connection bị đóng quá sớm?
6. Có retry storm tăng số attempts không?

Không tự sửa OS TCP settings để che ứng dụng rò connection.

## 16. Connection leasing queue và ba timeout khác nhau

Trong Apache HttpClient 5, cần phân biệt:

| Timeout | Tác dụng | Lỗi/triệu chứng khi vượt |
|---|---|---|
| **Connection request / lease timeout** | Thời gian tối đa **chờ một slot** từ connection manager. | Pool saturated, pending requests timeout. |
| **Connect timeout** | Thời gian kết nối tới remote transport endpoint, tùy HTTP client/TLS semantics. | Connect timeout, route/network issue. |
| **Response timeout** | Giới hạn chờ response theo HTTP client transport semantics. | AS slow/read timeout, không tự là deadline toàn operation. |
| **Total introspection deadline** | Giới hạn toàn bộ waiting + connect + TLS + HTTP + parsing + retries. | Logic bảo vệ authn budget của request. |

### Ví dụ

```text
T0:          request needs to introspect A
T0 + 120ms:  waited for pool lease
T0 + 140ms:  TCP established
T0 + 160ms:  TLS handshake finished
T0 + 400ms:  AS response received

Pool wait = 120ms
Connect/TLS = 40ms
Network/AS response = 240ms
Total authn remote path ~400ms
```

Nếu chỉ đo `time_to_first_byte`, phần **120ms pool wait** bị giấu; tăng AS CPU có thể không giải quyết. Nếu chỉ đo network span mà không có queue, số liệu dễ dẫn tới sai lựa chọn.

### Timeout của pool không phải fail-open

Khi lease hết thời gian, RS **chưa xác minh token**; không được coi token `active:true`. Phân loại là dependency/capacity failure, **fail closed**, và nếu API contract cho phép thì map 503 thay vì nói “token expired”.

## 17. Total deadline và retry không được kéo dài vô hạn

Một policy minh họa:

```text
Total authn budget:                  650ms
Pool acquisition timeout per try:   100ms
Connect timeout:                    150ms
Response timeout:                   350ms
Retry:                              at most 1 retry, only transient errors
Backoff:                            up to 50ms + jitter
```

Đừng cộng `100 + 150 + 350` rồi tự kết luận đủ: response read, DNS, TLS, parsing và retry có thể vượt budget. **Total deadline phải cap các attempts theo remaining time**, bao gồm chờ pool.

### Timeline

```text
T+0:   initial lease pending
T+80:  connection leased
T+280: response timeout
T+280: backoff request 50ms; remaining 370ms
T+330: second attempt starts
T+650: total deadline reached before valid AS result
Result: fail closed, no principal, no stale cache bypass
```

### Retryable vs terminal

| Outcome | Retry? | Vì sao? |
|---|---|---|
| HTTP 200 `active:true` | Không. | Có AS decision; kiểm local policy. |
| HTTP 200 `active:false` | Không. | Token không active theo AS, không thử để “tìm active”. |
| AS HTTP 401/403 RS credentials | Không. | Lỗi caller/config, không phải network transient. |
| HTTP 429/502/503/504 | Có điều kiện. | Retry-After, deadline, backoff, AS policy. |
| Connect/lease timeout | Có điều kiện. | Pool overload có thể cần **reject nhanh** hơn là retry ngay. |
| TLS certificate mismatch | Không. | Không được hạ TLS hoặc chọn host lạ. |
| Sai `aud`/tenant/scope | Không. | Local authorization/policy denial. |

**POST introspection không được HTTP mặc định xem là idempotent**. Chỉ retry lỗi network khi AS contract xác nhận repeatability phù hợp và đã đánh giá request có thể đã được xử lý trước khi response mất.

## 18. Retry amplification và pool exhaustion

Giả định **1.000 cache misses/s** tới AS, mỗi logical request thử tối đa 3 attempts khi AS 503. Ở worst case:

```text
1000 logical introspections
  × 3 HTTP attempts
  = up to 3000 HTTP requests to AS
```

Nếu pool size 50, những retries này lại cạnh tranh cùng connections với initial requests. **Đặt retry decorator bên ngoài HTTP client** nhưng không áp per-operation deadline có thể làm `pending` và Servlet threads tích lũy.

### Phòng chống

1. **Max attempts nhỏ và cố định**, rõ `maxAttempts` gồm initial call.
2. **Exponential backoff với jitter** theo AS contract.
3. **Retry-After** khi AS 429/503, nhưng không sleep vượt request deadline.
4. **Bulkhead/concurrency cap** cho AS introspection, queue bounded.
5. **Circuit breaker** không tính `active:false` như dependency failure.
6. **Disable hidden automatic retries** trong HTTP client nếu application đã quản lý retry policy.
7. **Single-flight** cho nhiều requests dùng cùng token/context trên cache miss, khi áp dụng và không vượt freshness policy.

**Một pool lớn hơn không giải quyết retry storm do code gửi request gấp ba lần.**

## 19. TLS session resumption, mTLS và hiệu năng

TLS có hai lớp chi phí chính:

- **Thiết lập kết nối mới**: TCP + TLS handshake/certificate validation.
- **Dùng lại kết nối sẵn có**: không phải handshake lại cho mỗi request nếu transport connection được giữ và healthy.

Session resumption có thể giảm chi phí của **handshake trên connection mới**, nhưng không tương đương giữ nguyên socket; tùy TLS version, server policy, certificate rotation và Java TLS provider.

### Khi dùng mTLS RS→AS

AS yêu cầu Resource Server trình client certificate để introspect. Pool phải được tạo với **TLS context/client identity đúng cho AS**:

```text
RS orders -> AS Orders, certificate orders-rs
RS payments -> AS Payments, certificate payments-rs

DO NOT share a TLS connection authenticated as orders-rs
for requests that require payments-rs identity.
```

**Không chỉ đổi Basic header rồi coi TLS client identity đổi theo**. Một pooled mTLS connection đã handshake bằng certificate cũ không trở thành certificate mới khi application secret/cert thay đổi.

### Certificate rotation

Khi thay mTLS certificate hoặc trust roots:

1. Load TLS context mới qua cấu hình đã xác thực.
2. Tạo new HTTP client/pool hoặc drain/close pool cũ theo rotation strategy.
3. Kiểm AS chấp nhận certificate mới và client identity tương ứng.
4. Kiểm không còn kết nối cũ tiếp tục mang identity không được phép.
5. Giám sát handshake errors và request failures, có rollback/dual trust window có thời hạn.

Không tự tắt hostname verification hoặc dùng trust-all SSL để “giảm latency”. Điều đó làm rò raw bearer token và RS credentials trước MITM.

## 20. HTTP Basic RS authentication và connection reuse

Introspection caller có thể dùng `client_secret_basic`; mỗi `POST` phải có authentication header phù hợp:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opa_SYNTHETIC_TEST_TOKEN&token_type_hint=access_token
```

### Kết nối dùng chung có bị “gắn” token trước?

Không. Một TCP/TLS connection là transport; `Authorization: Basic` và `token` form body thuộc **từng HTTP request**. Dùng cùng connection cho token A rồi B với **cùng RS identity/AS** có thể hoàn toàn hợp lệ, miễn client không dùng shared mutable request body/header hoặc cache sai principal.

### Hai kiểu identity không giống nhau

| Credential | Đường truyền | Vai trò |
|---|---|---|
| `Authorization: Bearer A` | OAuth Client → RS. | Access token đang được xác minh. |
| `Authorization: Basic <RS credential>` | RS → AS introspection. | RS caller được phép hỏi trạng thái token. |
| `cnf`/mTLS/DPoP proof của token | Client → RS theo profile. | Sender proof, không thay AS introspection caller auth. |

**Đừng forward Bearer A như Basic credentials của RS**. Cũng không log request body `token=A` hoặc Basic header khi bật debug HTTP client.

### Basic secret rotation

Khác mTLS certificate, Basic credentials được gửi **mỗi request**; khi rotation:

- Dùng secret provider/bean/interceptor được thiết kế cho rotation atomically.
- Không để request của tenant A dùng secret tenant B vì pooled connection shared.
- Nếu interceptor giữ immutable secret cũ, thay HTTP client hoặc tạo interceptor mới theo chính sách, không trông chờ pool tự cập nhật.
- Verify lại **AS HTTP 401** sau rotation; đây là RS client auth issue, không chứng minh access token expired.

## 21. Per-AS, per-issuer, per-tenant pool isolation

Một Resource Server nhiều tenants có thể gọi:

```text
Tenant Acme:
    endpoint: https://as-acme.example.test/introspect
    credential: acme-orders-rs

Tenant Globex:
    endpoint: https://as-globex.example.test/introspect
    credential: globex-orders-rs
```

Nếu cùng connection manager:

- Hai hosts có thể là hai routes khác nhau với per-route caps.
- Nhưng vẫn **chung maxTotal**, có thể làm noisy neighbor.
- Proxy và DNS routing có thể thay route semantics.
- mTLS client identity không tự tách theo tenant khi chỉ route theo URL path.

### Cách cô lập

| Topology | Cách tiếp cận |
|---|---|
| Một AS, một RS credential | Một singleton pooled HTTP client riêng cho introspection. |
| Nhiều AS hosts, cùng trust/identity policy | Một manager với per-route caps + global fairness, nếu security contract cho phép. |
| Nhiều AS, khác mTLS client cert | Separate TLS contexts và **separate pools/clients**, tránh reuse sai identity. |
| Nhiều tenants cùng AS host nhưng khác credentials/quotas | Phân tách client/interceptor và **logical bulkhead** per tenant; nếu cần strict transport isolation, separate pools. |
| AS A có 429/503, AS B healthy | Không cho A chiếm toàn bộ maxTotal/queue; per-AS circuit/backpressure. |

### Bảo vệ dữ liệu token

Chọn issuer/AS từ **trusted registry**, không từ token bytes hoặc header do Internet điều khiển. Cache nếu có phải namespace theo AS/tenant/RS caller/audience; **pool isolation và authentication-cache isolation là hai bài toán khác nhau**.

## 22. Spring Security opaque token mặc định kết nối thế nào?

Spring Boot Resource Server có thể cấu hình:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}
```

Khi không cung cấp custom introspector bean, Spring Boot/Spring Security sẽ tạo opaque token introspection implementation theo autoconfiguration/DSL. Nhưng **cấu hình ba thuộc tính trên không mô tả rõ pool size, idle TTL, lease timeout hoặc AS-specific total deadline**.

**Không đoán framework có “tự pool đủ tốt”.** Cần kiểm:

- Spring Boot/Spring Security version và actual `ClientHttpRequestFactory`/HTTP transport;
- Có cung cấp custom `RestOperations` hay không;
- Request factory có dùng Apache HttpClient pooled manager, JDK HTTP client hoặc loại khác;
- Existing HTTP client đã bật auto retries/redirects/cookies hay chưa;
- Có connection pool cho cùng một AS/RS credential identity hay phân mảnh mỗi request;
- Observed connections/leasing metrics trong workload thật.

### Contract tích hợp

Ở **Spring Security 6.5**, `SpringOpaqueTokenIntrospector(String introspectionUri, RestOperations restOperations)` nhận một `RestOperations` do ứng dụng cung cấp. **HTTP client đó tự phải thực hiện client authentication** tới introspection endpoint; constructor này không tự lấy `clientId/clientSecret` từ arguments. Đây là extension point thích hợp để cấu hình pooling với Apache HttpClient 5.

### Điều không nên làm

```java
// Anti-pattern: mỗi lần introspect tạo một RestTemplate/HTTP client mới.
// Điều này phá reuse và lifecycle quản lý connection manager.
public OAuth2AuthenticatedPrincipal introspect(String token) {
    RestTemplate client = new RestTemplate();
    // ...
    throw new UnsupportedOperationException("illustrative only");
}
```

Tạo HTTP client/pool như **singleton bean được quản lý lifecycle**, không new ở hot path. Khi scale nhiều RS pods, mỗi pod có pool riêng; phải tính tổng connections toàn deployment.

## 23. Dependencies cho Spring Boot 3 + Apache HttpClient 5

Một build Gradle mẫu:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.apache.httpcomponents.client5:httpclient5")

    // Optional: metrics/monitoring.
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.wiremock:wiremock:3.9.2")
}
```

**Không có version hardcoded cho Apache HttpClient 5** để Gradle dùng BOM/dependency management của Spring Boot nếu có. Với dự án không dùng BOM, chọn bản tương thích đã được kiểm. WireMock version trên chỉ **minh họa**, không hàm ý phiên bản mới nhất.

### Vì sao chọn HttpClient 5 classic?

- Spring Framework 6.x `HttpComponentsClientHttpRequestFactory` hỗ trợ Apache HttpComponents 5.
- `PoolingHttpClientConnectionManager` hỗ trợ max total/per-route và connection lifetime/idle eviction.
- `CloseableHttpClient` có thể được quản lý như singleton Spring bean và đóng khi application shutdown.
- Request timeout/redirect/automatic retry policy có các extension points tương ứng.

**Không nhầm package Apache HttpClient 4 với HttpClient 5:** code dùng `org.apache.hc.client5.*` và `org.apache.hc.core5.*`, không dùng `org.apache.http.*` cũ.

## 24. Cấu hình ConnectionManager: capacity và lifetime

Ví dụ này dùng **một AS introspection trust domain** và các giá trị **giả định**; sản phẩm thực phải tune theo metrics/SLO:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class IntrospectionHttpPoolConfiguration {

    @Bean("introspectionConnectionManager")
    PoolingHttpClientConnectionManager introspectionPool() {
        ConnectionConfig connectionPolicy = ConnectionConfig.custom()
            .setConnectTimeout(Timeout.ofMilliseconds(150))
            .setSocketTimeout(Timeout.ofMilliseconds(500))
            .setTimeToLive(TimeValue.ofMinutes(5))
            .setValidateAfterInactivity(TimeValue.ofSeconds(15))
            .build();

        return PoolingHttpClientConnectionManagerBuilder.create()
            .setMaxConnTotal(80)
            .setMaxConnPerRoute(40)
            .setDefaultConnectionConfig(connectionPolicy)
            .build();
    }
}
```

### Giải thích các thông số

| Option | Giá trị ví dụ | Ý nghĩa |
|---|---:|---|
| `setMaxConnTotal` | 80 | Trần connections của cả manager. |
| `setMaxConnPerRoute` | 40 | Trần connections cho mỗi route. |
| `setConnectTimeout` | 150ms | Giới hạn thiết lập connection theo HC5 transport. |
| `setSocketTimeout` | 500ms | Baseline socket I/O timeout; response-specific timeout có thể override. |
| `setTimeToLive` | 5 phút | Tuổi đời tối đa để reuse pooled connection. |
| `setValidateAfterInactivity` | 15 giây | Sau một thời gian idle, kiểm kết nối có stale trước khi lease lại. |
| `evictIdleConnections` (mục 25) | 30 giây | Chủ động đóng idle connections cũ bằng evictor của HTTP client. |

**Một manager không tự tạo 80 connections ngay lúc startup**. Pool mở connections theo demand/capacity và giữ kết nối idle nếu được phép. Prewarming, nếu có, là cấu hình riêng và có thể tăng AS startup load.

### Không tự đặt TTL trùng token lifetime

`TimeToLive(5 phút)` trong code là **connection lifetime**, không phải access token TTL, và không buộc `active:true` được cache 5 phút.

### Version-specific API

`ConnectionConfig` và `PoolingHttpClientConnectionManagerBuilder` là Apache HttpClient 5 API; tên setters có thể thay đổi theo minor version. Đối chiếu Javadoc đúng dependency BOM trước khi copy. Không bỏ TLS verification chỉ vì test local HTTP thành công.

**Lưu ý phiên bản quan trọng:** `ConnectionConfig.Builder.setIdleTimeout(Timeout)` được bổ sung trong Apache HttpClient **5.6**. Ví dụ trên **không dùng API 5.6-only** mà dùng `setValidateAfterInactivity` cùng `HttpClients.evictIdleConnections` ở mục sau. Nếu thực sự dùng 5.6+, có thể cấu hình `setIdleTimeout(Timeout.ofSeconds(30))` thay thế/đồng bộ theo chính sách, nhưng phải tránh nhầm idle expiry với stale validation.

## 25. Cấu hình pooled `CloseableHttpClient` có timeout và redirect policy

Thêm bean vào chính class `IntrospectionHttpPoolConfiguration` ở mục trước:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean(name = "introspectionApacheClient", destroyMethod = "close")
CloseableHttpClient introspectionApacheClient(
        @Qualifier("introspectionConnectionManager")
        PoolingHttpClientConnectionManager pool) {

    RequestConfig requestPolicy = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(100))
        .setResponseTimeout(Timeout.ofMilliseconds(400))
        .build();

    return HttpClients.custom()
        .setConnectionManager(pool)
        .setDefaultRequestConfig(requestPolicy)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .disableCookieManagement()
        .evictExpiredConnections()
        .evictIdleConnections(TimeValue.ofSeconds(30))
        .build();
}
```

### Tại sao disable một số hành vi mặc định?

- **`disableAutomaticRetries()`**: tránh một lớp re-execution không được kiểm đè lên retry policy của OAuth introspection; nếu cần retry, quản lý tập lỗi, attempts, AS contract và deadline rõ.
- **`disableRedirectHandling()`**: tránh tự động gửi `token` form body hoặc RS credentials tới host khác qua redirect; endpoint introspection phải trusted/pinned.
- **`disableCookieManagement()`**: introspection machine-to-machine không nên có browser cookies/session state không cần thiết.
- **`evictExpiredConnections()`**: dọn kết nối hết hạn, giảm FD leaks/routing stale.
- **`evictIdleConnections(...)`**: chủ động dọn idle connections lâu; cần test overhead và LB idle contract.

### Background eviction lifecycle

Apache HC5 có thể tạo evictor/background resource tùy builder configuration. Spring bean `destroyMethod="close"` giúp shutdown HTTP client và resources theo lifecycle. **Không tạo một client mới cho mỗi HTTP request** hoặc bỏ qua shutdown khiến test suite/rolling deploy rò threads/connections.

### Không bảo đảm hard total deadline

`connectionRequestTimeout=100ms`, `connectTimeout=150ms`, `responseTimeout=400ms` là **các giới hạn từng tầng**, **không tự động hợp thành overall 650ms**. Nếu retry hoặc DNS/queue/body parse khác tham gia, cần một **request-scoped overall deadline/cancellation policy** riêng.

## 26. Tạo `RestOperations` với RS Basic authentication

Vẫn trong class configuration, thêm:

```java
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestOperations;
import org.springframework.web.client.RestTemplate;

@Bean("introspectionRestOperations")
RestOperations introspectionRestOperations(
        @Qualifier("introspectionApacheClient")
        CloseableHttpClient apacheClient,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String rsClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String rsClientSecret) {

    var factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);
    var restTemplate = new RestTemplate(factory);

    restTemplate.getInterceptors().add((request, body, execution) -> {
        request.getHeaders().setBasicAuth(
            rsClientId, rsClientSecret, StandardCharsets.UTF_8);
        return execution.execute(request, body);
    });

    return restTemplate;
}
```

### Đường đi của credential

`restTemplate` này **chỉ dùng cho introspection endpoint đã tin cậy**, không share cho các external arbitrary URLs. `setBasicAuth` đặt header trên từng request; pooling chỉ reuse transport.

**RFC 6749 Section 2.3.1** có yêu cầu mã hóa `client_id`/`client_secret` bằng form encoding trước khi tạo HTTP Basic credential trong OAuth. Với fixture ASCII đơn giản ví dụ trên, không có ký tự reserved; **nếu RS credentials chứa `:`, `+`, non-ASCII hoặc ký tự đặc biệt**, phải xác minh đúng OAuth Basic encoding/profile của AS. Đừng mặc định `setBasicAuth` tự làm OAuth client-secret form-encoding; dùng codec/interceptor đã được thử theo RFC/AS contract.

### Thời gian sống của Basic secret

Ví dụ cố ý nhận secret khi bean được tạo. Nếu secret rotate trong Secret Manager, ứng dụng cần **thay bean/client hoặc một credential provider atomic có khả năng refresh**; pool không tự làm mới `rsClientSecret`.

### Lỗi cần kiểm thử

```text
AS 200 active=true + correct RS Basic -> principal accepted subject to policy
AS 401 Basic wrong                    -> fail closed, no client token expired claim
AS 302 to unknown host                -> no follow to host, no token leak
AS TLS certificate invalid            -> reject, do not skip verification
```

## 27. Wire `SpringOpaqueTokenIntrospector` vào pooled transport

Spring Security 6.5.x có constructor nhận `RestOperations`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.web.client.RestOperations;

@Bean
OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Qualifier("introspectionRestOperations")
        RestOperations http,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String introspectionUri) {

    return new SpringOpaqueTokenIntrospector(introspectionUri, http);
}
```

### Vì sao constructor này phù hợp?

Theo Spring Security Javadoc:

```text
SpringOpaqueTokenIntrospector(String introspectionUri,
                              RestOperations restOperations)

The provided RestOperations should perform its own
client authentication against the introspection endpoint.
```

**Nghĩa là `RestOperations` phải tự đặt HTTP Basic/mTLS credentials**; không thêm `clientId/clientSecret` vào constructor này rồi trông chờ Spring cấu hình Basic.

### Security filter chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> {}));
    return http.build();
}
```

**Không khai báo hai `OpaqueTokenIntrospector` beans không qualifier** nếu app đã có một; phải xác minh chain thực sự sử dụng bean pooled. Với nhiều filter chains, test matcher/order/bean selection và catch-all deny policy. Những APIs khác có requirements khác; ví dụ chỉ minh họa GET Orders.

### Pooling không thay authorizations

Sau `introspect(rawToken)`, RS vẫn cần **exact issuer/audience, token expiration, scope/tenant và object ownership** theo application profile. Nếu bật cache principal, kiểm TTL/no-store/revocation riêng. Pool chỉ giảm TCP/TLS setup latency.

## 28. Spring Security 6.5 builder và 7.x: đừng trộn APIs

Cùng một ứng dụng có thể nhìn thấy tài liệu:

```java
// Spring Security 6.5+ convenience builder:
OpaqueTokenIntrospector simple =
    SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
        .clientId(clientId)
        .clientSecret(clientSecret)
        .build();
```

Convenience builder đủ cho demo khi chưa tùy chỉnh transport, nhưng **không khẳng định có pool size/idle TTL như example ở mục 24**. Nếu cần kiểm soát HTTP client rõ, constructor `(String, RestOperations)` với pooled HTTP transport là một đường phù hợp ở Spring Security 6.x.

### Spring Security 7.1+

Spring Security 7.1+ có `RestClientOpaqueTokenIntrospector` dùng Spring `RestClient`. **Không import class đó cho version 6.x hoặc giả định 7.0 đã có nó**. Khi chuyển:

- Revisit HTTP client/request factory pooling setup.
- Xác minh cách gắn HTTP Basic hoặc mTLS RS credentials.
- Xác minh timeout/redirect/retry semantics của `RestClient`.
- Kiểm security filter integration, `active:false` và metadata mapping.
- Chạy lại pool metrics/reuse/stale-connection tests.

**Không thể suy ra pool tự tồn tại chỉ từ việc API là `RestClient` thay vì `RestTemplate`**. Quan trọng là transport factory + connection manager thực tế.

## 29. Chỉ bật HTTP pooling cho đúng dependency

Nếu ứng dụng có nhiều HTTP clients, tránh dùng một global pool/`RestTemplate` cho:

```text
Introspection AS client:
    fixed issuer endpoint
    RS Basic or mTLS credential
    no arbitrary redirect
    strict AS timeout/fail-closed

Payment provider client:
    different credential and retry semantics
    business idempotency

Public API scraper:
    untrusted outgoing URLs
    SSRF rules
```

### Nguy cơ khi share

- HTTP interceptor có thể gửi Basic RS credential tới payment/public URL.
- Automatic retries có thể replay POST thanh toán.
- Một service chậm giữ hết maxTotal gây introspection starvation.
- TLS trust/client cert của service A bị dùng cho B.
- Shared observability vô tình log introspection body/Authorization.

**Khuyến nghị:** tạo một named HTTP client/pool cho **trusted AS introspection dependency**. Với nhiều AS trust domains khác nhau, có thể cần separate clients/managers, hoặc ít nhất per-route/bulkhead + credential isolation đã được test.

## 30. Pool metrics của Apache HttpClient 5

Trong classic pooling, `PoolingHttpClientConnectionManager.getTotalStats()` cung cấp các trạng thái:

```java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.pool.PoolStats;

PoolStats stats = pool.getTotalStats();

int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
```

### Diễn giải

| Metric | Mức tăng cho thấy |
|---|---|
| **leased** | AS calls đang sử dụng connections; tăng theo load/AS latency. |
| **available** | Có idle sockets sẵn để reuse; quá cao có thể lãng phí FD. |
| **pending** | Requests đang đợi lease; nếu tăng lâu, pool/AS đang bottleneck. |
| **max** | Trần capacity ở cấp manager/route; không phải số đang mở thật. |

### Chiến lược alert

- `pending > 0` kéo dài khi `leased≈max` và AS p99 cao.
- Pool acquire p95/p99 vượt budget (ví dụ >50ms; threshold do đo thực).
- `leased` không trở lại baseline sau workload hoàn tất ⇒ nghi response leak.
- `available` giảm về 0, `connect`/TLS handshake rate tăng ⇒ reuse không tốt.
- FD/socket count tăng dù logical request rate không đổi ⇒ lifecycle/churn.
- AS 429/503 tăng sau khi tăng pool size ⇒ AS bị quá tải.

**Không nhìn một con số `available=0` rồi kết luận pool lỗi**: dưới tải cao tất cả connections có thể đang leased là bình thường. Cần xem **pending + latency + AS capacity**.

## 31. Xuất pool statistics qua Micrometer

Ví dụ bean đăng ký gauges từ `PoolingHttpClientConnectionManager` đã tạo:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean
Object introspectionPoolMeters(
        MeterRegistry registry,
        @Qualifier("introspectionConnectionManager")
        PoolingHttpClientConnectionManager pool) {

    registry.gauge(
        "oauth.introspection.pool.leased",
        pool,
        manager -> manager.getTotalStats().getLeased());

    registry.gauge(
        "oauth.introspection.pool.available",
        pool,
        manager -> manager.getTotalStats().getAvailable());

    registry.gauge(
        "oauth.introspection.pool.pending",
        pool,
        manager -> manager.getTotalStats().getPending());

    registry.gauge(
        "oauth.introspection.pool.max",
        pool,
        manager -> manager.getTotalStats().getMax());

    return new Object();
}
```

**Ví dụ bean instrumentation** nhằm minh họa API. Production nên dùng dedicated metrics binder với lifecycle rõ, tránh đăng ký gauges trùng khi context reload/test context caching và xác nhận registry được cấu hình. Một `Object` bean chỉ để khởi động side effect registration không phải pattern tối ưu cho dự án lớn.

### Metric naming

`oauth.introspection.pool.*` là **custom app metrics**, không phải mặc định Spring Security. Micrometer exporter có thể chuyển thành Prometheus tên khác như `oauth_introspection_pool_leased`; kiểm output thực từ Actuator/registry.

### Route-level metrics

Pool total có thể che AS A bão hòa trong khi AS B idle. Với `getStats(HttpRoute)`/route instrumentation, đo per-AS route **bằng alias có cardinality thấp**, không đưa full arbitrary URL, query hoặc bearer token vào label.

### Không đo pending rồi tự tăng pool

Một pool pending cao có thể vì AS response time tăng; tăng pool có thể làm AS càng chậm. Đo cùng:

```text
as.introspection.request.rate
as.introspection.remote.duration
as.introspection.outcome (active/inactive/429/503/timeout)
pool.leased / pool.available / pool.pending / pool.max
pool.lease.wait.duration
tcp.connect.duration
tls.handshake.duration
retry.attempts_per_logical_call
```

Nếu HTTP client không xuất pool lease histogram, cần instrumentation ở đúng điểm **lease acquisition**, hoặc tracing/debug instrumentation có giới hạn; đừng lấy full introspection duration rồi gọi đó là pool wait.

## 32. Prometheus: nhìn saturation và pool capacity

Các truy vấn minh họa, giả sử exporter tạo metric names tương ứng:

```promql
# Fraction of currently leased connections vs configured max
oauth_introspection_pool_leased
/
clamp_min(oauth_introspection_pool_max, 1)
```

```promql
# Pending lease requests. Alert only if sustained with slow AS/request latency.
oauth_introspection_pool_pending
```

Nếu ứng dụng export HTTP pool waiting histograms (custom):

```promql
histogram_quantile(
  0.95,
  sum by (le, as_cluster) (
    rate(oauth_introspection_pool_acquire_duration_seconds_bucket[5m])
  )
)
```

### Đọc biểu đồ đúng

- `leased/max≈100%` trong vài milliseconds lúc burst chưa chắc nguy hiểm.
- `pending>0` kéo dài + p99 authentication tăng ⇒ pool/capacity bottleneck.
- `available≈max` mà AS attempts vẫn connect mới ⇒ pool routing/lifecycle lỗi.
- `remote AS p99↑`, `leased↑` và `pending↑` ⇒ AS chậm làm pool cạn.
- `lease p99↑` nhưng remote AS p99 ổn ⇒ pool size, fairness, leak hoặc overhead trong RS cần điều tra.

**Không đưa `rawToken`, `sub`, tenant IDs không giới hạn hoặc credential digest vào metric labels.** Labels nên là alias `service`, `as_cluster`, `route_class`, `outcome` với tập giá trị được kiểm soát.

## 33. Tracing: tách pool lease, connect/TLS và AS processing

Một distributed trace gợi ý:

```text
HTTP GET /api/orders/42              310 ms
  security.authentication             260 ms
    opaque.introspection.logical      255 ms
      pool.acquire                     90 ms
      tcp.connect                      22 ms
      tls.handshake                    30 ms
      as.http.response                 110 ms
      json.parse/principal.map          3 ms
  security.authorization               10 ms
  orders.business                      30 ms
  http.response                        10 ms
```

**Đây là trace giả định**. Không phải transport nào cũng có tất cả spans; một keep-alive cache hit trên pool thường không có connect/TLS spans cho từng request.

### Những câu hỏi trace trả lời

1. AS thực xử lý token 110ms hay pool wait đã chiếm 90ms?
2. Có phải mỗi request cold-connect do pool bị tạo lại?
3. AS endpoint có đổi region/route sau deployment?
4. Retry đã nhân số HTTP calls trong một logical introspection?
5. Authorization DB/object policy chậm dù AS nhanh?

### Privacy của trace

Không export:

```text
Authorization: Bearer <raw_token>
Authorization: Basic <rs_secret>
POST body: token=<raw_token>
DPoP proof body or private key material
Opaque token as span name/attribute
```

Giữ `trace_id`, AS alias, outcome và times; sanitize HTTP instrumentation/exception messages. **Request trace context từ Internet không được tự cho mang PII/token baggage sang AS**.

## 34. Kiểm thử HTTP keep-alive thực sự được reuse

Một unit test gọi `introspect(...)` hai lần và đều trả principal chỉ chứng minh **functionality**, chưa chắc có reuse:

```text
Test:
    POST /introspect token=A -> HTTP 200 active=true
    POST /introspect token=B -> HTTP 200 active=true

Incorrect conclusion:
    "Two 200 responses prove TCP connection reuse."
```

### Điều cần quan sát

- AS/test server **accepted TCP connections count** hoặc TLS handshake count.
- RS HTTP client pool `available/leased/pending`.
- Same route/transport context, không bật `Connection: close` từ server.
- Đủ response body được consume/close và pool lifecycle singleton.
- No hidden redirects/proxies thay đường đi.

**WireMock request journal chỉ chứng minh HTTP requests được gửi, không tự chứng minh cùng socket/TLS connection được reuse**. Muốn chứng minh reuse, dùng server/proxy có **connection-level instrumentation** (accepted socket counter, TLS handshake metrics, packet capture trong staging) hoặc metric của HTTP client kết hợp test transport.

### Kịch bản reuse đơn luồng

```text
Given:
    Pool maxTotal=4, maxPerRoute=2
    Single trusted AS route with keep-alive
    No AS redirects, no caching of token decisions

When:
    Introspect 10 distinct synthetic tokens sequentially

Then:
    10 AS HTTP POSTs (if no cache)
    no unbounded connection creations
    observed accepted TCP connections materially < 10
    leased returns to zero after each operation
    all principal validations still run
```

**Không assert “exactly one TCP connection” trong mọi OS/test stack** nếu server tự close hoặc health policies đã evict. Ghi expected bounds và protocol/idle configuration, dùng deterministic transport fixture nếu muốn một số chính xác.

## 35. Kiểm thử pool exhaustion với AS response bị giữ

Đặt test pool cực nhỏ, AS fake cố tình delayed:

```text
Pool maxTotal = 2
Per-route max = 2
Lease timeout = 100ms
AS delay = 500ms
Concurrent protected requests = 10
```

Nếu không có token cache:

1. Hai requests đầu có thể lease connections.
2. Tám requests còn lại vào pending queue.
3. Những requests không lấy được slot trước 100ms sẽ fail closed với dependency/capacity error.
4. Không có protected business side effects khi authentication không hoàn tất.
5. Sau khi hai response hoàn tất và body đã consume, `leased` trở về 0; `pending` được giải phóng.

### HTTP fake AS snippet

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

// Part of a WireMockServer-backed integration fixture.
as.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("""
        {
          "active": true,
          "scope": "orders:read",
          "aud": ["api://orders"]
        }
        """).withFixedDelay(500)));
```

**Code chỉ là stub fragment**, không phải test hoàn chỉnh. Cần app random-port Spring Boot, custom pool bean trỏ về fake AS, HTTP clients concurrent, một CountDownLatch/Barrier để đồng bộ arrival, và assertions về status/pool stats/AS call count/no side effects.

### Tại sao không mặc định 8 failures?

Thread scheduling, response completion, retries và request arrival có thể làm số pending/failures khác nhau. Trước khi khẳng định **exactly 8** phải có **controlled synchronization** và server delay đủ lớn; nếu không, test nên assert bounds và `leased≤2` cùng fail-closed invariants.

### Test leak khi exceptions

Lặp requests với AS trả:

- HTTP 200 `active:false`.
- HTTP 200 malformed JSON.
- HTTP 401 vì RS secret sai.
- HTTP 503.
- Response read timeout và socket reset.

**Sau khi operations kết thúc, pool leased không được tăng mãi**. Dùng bounded eventual assertion thay vì `Thread.sleep` tùy ý.

## 36. JUnit: kiểm các bất biến capacity/lifecycle

Ví dụ unit test trực tiếp pool manager, không yêu cầu khởi chạy AS:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.junit.jupiter.api.Test;

class IntrospectionPoolCapacityTest {

    @Test
    void configuredLimitsAreExposedByPoolStats() {
        var pool = PoolingHttpClientConnectionManagerBuilder.create()
            .setMaxConnTotal(12)
            .setMaxConnPerRoute(4)
            .build();
        try {
            assertEquals(12, pool.getTotalStats().getMax());
            assertEquals(0, pool.getTotalStats().getLeased());
            assertEquals(0, pool.getTotalStats().getPending());
            assertEquals(0, pool.getTotalStats().getAvailable());
            assertEquals(4, pool.getDefaultMaxPerRoute());
        }
        finally {
            pool.close();
        }
    }
}
```

**Test này chứng minh configuration/initial pool state**, **không chứng minh socket reuse, TLS security hoặc timeout**. Đừng lấy test đơn giản đó làm bằng chứng đã tối ưu p99; cần HTTP integration/load tests.

### Test startup/shutdown lifecycle

```text
Start Spring ApplicationContext
    -> one CloseableHttpClient singleton
    -> one PoolingHttpClientConnectionManager

Run 50 introspection calls
    -> pool active/idle within configured limits

Close ApplicationContext
    -> HTTP client closed
    -> sockets/eviction workers cleaned up
    -> no "too many open files" after repeated context start/stop
```

Đặc biệt khi CI chạy hàng trăm `@SpringBootTest` contexts, rò HTTP client/evictor có thể khiến test suite mất ổn định dù từng test riêng lẻ pass.

## 37. Kiểm thử idle eviction và stale socket

Mục tiêu: AS/LB đóng connection trong lúc idle nhưng RS vẫn còn pool entry.

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant POOL as HTTP Connection Pool
    participant AS as Fake AS / LB
    RS->>POOL: Lease C1
    POOL->>AS: POST introspect(A)
    AS-->>POOL: HTTP 200 active=true, keep-alive
    POOL-->>RS: Verified response
    RS->>POOL: Release C1 idle
    Note over AS: Close idle socket at T+20s
    RS->>POOL: Next request at T+30s
    alt C1 detected stale
        POOL->>AS: Open new TCP/TLS C2
        AS-->>POOL: Trusted connected route
    else Stale C1 incorrectly reused
        POOL--xAS: Connection reset / no response
    end
```

### Các test cases

| Điều chỉnh | Kỳ vọng |
|---|---|
| RS idle expiry 15s, LB idle 20s. | RS không reuse C1 sau >15s, tránh stale reuse thường gặp. |
| RS idle expiry 60s, LB idle 20s. | Có thể gặp stale connection; adapter fail closed và discard. |
| AS gửi `Connection: close`. | Không return connection như idle reusable. |
| AS rolling restart giữa requests. | Connection cũ bị loại; trusted connection mới theo policy. |
| DNS records thay đổi, còn connection cũ. | Không assume DNS TTL tự đóng TCP; verify rotation behavior. |
| TLS certificate đổi. | Connection mới phải xác thực cert theo trust policy; không reuse untrusted cert state tùy tiện. |

**Không dùng raw token production trong fault injection**. Staging nên sử dụng synthetic access token/caller credentials và AS test realm; network capture cần redaction/scope.

## 38. Connection pool fairness khi nhiều issuers/tenants

Một shared pool có thể có:

```text
maxTotal=100
maxPerRoute=80

AS A: 80 leased, 30 pending
AS B: 10 leased, 0 pending
AS C: 10 leased, 20 pending
```

Ngay cả khi AS C còn dưới per-route limit, **total đang full**, nên C bị queue. Nếu AS A đang chậm hoặc 503, nó có thể trở thành noisy neighbor làm người dùng C chậm.

### Hướng xử lý

- Per-AS rate limit/bulkhead, **fair scheduling** nếu cần.
- Separate pool với capacity riêng cho AS business-critical/mTLS identity khác.
- Circuit breaker AS A để không để A giữ slots mãi trong outage.
- Priority/isolation theo workload được phép, không lấy tenant string do Client tự khai làm authority.
- Quotas cùng deadline, tránh pending queue vô hạn.

### Tác động của separate pools

**Ưu:** cô lập AS identity, cert, max connections, latency và failure domain.  
**Nhược:** nhiều idle sockets và resources hơn, khó global utilization, configuration overhead.

Không tạo một pool **cho mỗi user/token**; số pools sẽ tăng vô hạn và mất lợi ích reuse. Pool theo **trust domain/HTTP client identity**, không theo credential Bearer riêng lẻ.

## 39. Benchmark tác động pooling với workload thực tế

Một benchmark tối thiểu cần so sánh:

| Biến thể | Setup | Điều đo |
|---|---|---|
| **A — No persistent reuse** | Client closes connections theo kiểm thử có chủ đích. | Connect/TLS overhead, FD/TIME_WAIT, request p95/p99. |
| **B — Pool 10/10** | Một AS, total/per-route=10. | Pool pending, AS QPS, p99. |
| **C — Pool 50/50** | Cùng workload, chỉ đổi pool size. | Saturation/latency, AS capacity. |
| **D — Pool 200/200** | Cùng workload, higher concurrent AS calls. | Có cải thiện hay làm 429/503 tăng? |
| **E — Pool 50/50 + eviction** | Idle timeout < AS LB idle close. | Reuse reliability, stale/reset rate. |
| **F — Multi-AS isolated pools** | Per-AS caps và same traffic mix. | Noisy-neighbor fairness và credential separation. |

### Các điều kiện phải giống nhau

1. Same RS pods/CPU/memory/GC limits.
2. Same AS test cluster, token verification logic và DB state.
3. Same RPS/token distribution/AS active vs inactive ratio.
4. Same HTTPS/mTLS settings; không bỏ TLS ở candidate.
5. Same TTL/no-store/revocation freshness policy.
6. Same HTTP client retry and overall timeout.
7. Same Gateway route/network region.
8. Same warm-up/cold-start measurement protocol.

**Đừng benchmark pooling với đồng thời bật cache positive lâu hơn** rồi quy toàn bộ p99 improvement cho pooling.

## 40. Ví dụ k6 benchmark API dưới tải ổn định

Để đo ảnh hưởng pooling tới **user-visible request latency**, dùng load generator hướng tới **API của RS**, không gọi trực tiếp introspection endpoint. Ví dụ k6 cho **staging/test realm**:

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    pooled_as_introspection: {
      executor: 'constant-arrival-rate',
      rate: 250,            // offered HTTP requests per second
      timeUnit: '1s',
      duration: '2m',
      preAllocatedVUs: 80,
      maxVUs: 300,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<200', 'p(99)<500'],
    http_req_failed: ['rate<0.01'],
  },
};

const apiUrl = __ENV.STAGING_ORDERS_URL;
const accessToken = __ENV.SYNTHETIC_ACCESS_TOKEN;

export default function () {
  if (!apiUrl || !accessToken) {
    throw new Error('Missing staging-only test configuration');
  }

  const response = http.get(apiUrl + '/api/orders/42', {
    headers: { Authorization: 'Bearer ' + accessToken },
    tags: { route_class: 'orders-read' },
    timeout: '2s',
  });

  check(response, {
    'authorized GET succeeded': (r) => r.status === 200,
  });
}
```

### Giới hạn của kịch bản trên

- Một token có reuse cao có thể gây **auth cache hit**, khiến pool introspection ít hoạt động. Khi benchmark pooling, **tắt auth cache có chủ đích trong staging** hoặc dùng token pool được AS thật/test AS cấp để tạo cache misses có kiểm soát.
- Không gửi token thật qua command-line history/log; dùng secrets test được quản lý.
- Threshold p95/p99 là **giả định cho test**, không phải SLO Spring/OAuth.
- **Constant arrival rate** khác closed-loop VU: nếu load generator thiếu VUs thì actual RPS sẽ giảm. Theo dõi `dropped_iterations` và achieved RPS.
- Không benchmark issuer production/AS production khi chưa có thẩm quyền tải.

### Thu kết quả từ cả hai phía

```text
k6:
    offered RPS, achieved RPS, http p50/p95/p99, errors

Resource Server:
    oauth.introspection.pool.{leased,available,pending,max}
    pool acquire duration
    HTTP remote introspection p95/p99
    AS attempts and retries
    security outcomes 200/401/403/503

Authorization Server:
    introspection RPS, AS p95/p99, CPU, DB pool, 429/503
    TLS handshakes/accepted connections if available
```

**Một p99 API thấp không đủ** nếu nhiều protected requests đã fail-open hoặc scope/audience validation bị tắt. Chạy negative auth tests song song ở khối lượng kiểm soát.

## 41. Ma trận kiểm thử connection pooling và bảo mật

Ma trận gồm các nhóm **lifecycle/reuse**, **capacity/timeout**, **routing/credentials**, **security & resilience** và **observability/rollout**. Những trường hợp cần HTTP socket/TLS, hãy chạy staging/test AS có instrument transport; chỉ dùng WireMock response body không đủ chứng minh reuse.

### Nhóm A — Lifecycle, keep-alive và idle state

| ID | Điều kiện | Kỳ vọng |
|---|---|---|
| **C01** | Khởi động Spring context với pool bean singleton. | Một manager/HttpClient theo cấu hình, không tạo mỗi request. |
| **C02** | Mười introspection tuần tự, AS keep-alive. | Reuse có bằng chứng connection-level; AS requests vẫn 10 nếu không auth cache. |
| **C03** | AS trả `Connection: close`. | Pool không reuse connection đã đóng. |
| **C04** | AS giữ connection idle khỏe. | Connection được reuse theo idle/TTL policy. |
| **C05** | AS/LB đóng idle socket trước RS. | Stale bị discard hoặc bounded transient failure, fail closed. |
| **C06** | Connection vượt absolute TTL dù liên tục được dùng. | Không reuse quá TTL; token validity không phụ thuộc TTL transport. |
| **C07** | Connection vượt idle eviction threshold. | Idle connection được đóng, không tạo FD leak. |
| **C08** | Validation-after-inactivity enabled. | Detect stale khi có thể; không bị giả định kiểm được mọi network break. |
| **C09** | HTTP response body không được close trong custom code. | Test phát hiện `leased` tăng/leak. |
| **C10** | AS HTTP 200 body hợp lệ và đã consume. | `leased` trở về baseline; `available` có thể tăng. |
| **C11** | AS HTTP 200 malformed JSON. | Client giải phóng connection, không principal. |
| **C12** | AS HTTP 401/503. | Client giải phóng/đóng connection đúng, không credential leak. |
| **C13** | Socket read timeout/connection reset. | Broken connection discarded, không reuse bừa. |
| **C14** | Spring application shutdown/restart. | Pool và evictor threads được close, không FD leak. |
| **C15** | Nhiều ApplicationContexts trong CI. | Không tích lũy pooled clients sau context close. |

### Nhóm B — Capacity, fairness và deadline

| ID | Điều kiện | Kỳ vọng |
|---|---|---|
| **C16** | Pool total=10, perRoute=4. | Config/stats phản ánh limits đúng. |
| **C17** | 12 concurrent AS calls, perRoute=4. | Không vượt 4 leased cho route; pending bounded. |
| **C18** | Lease timeout 100ms, AS giữ 500ms. | Pending request fail closed đúng budget; không tạo principal. |
| **C19** | Pool có slots nhưng AS 503 liên tục. | Không tăng pool/retry vô hạn; circuit/backpressure. |
| **C20** | MaxTotal đầy bởi AS A, AS B cần slot. | Fairness/noisy-neighbor metrics phát hiện starve. |
| **C21** | Separate pools cho AS A/B. | A outage không chiếm B transport capacity. |
| **C22** | Pool size tăng 20→100, AS capacity thấp. | Test phát hiện p99/429/503 có thể xấu đi. |
| **C23** | Pool size giảm quá nhỏ. | `pending`/lease p99 tăng, không tự tạo requests không giới hạn. |
| **C24** | Pool pending queue không bound. | Test phải phát hiện/khắc phục bằng deadline/bulkhead. |
| **C25** | Có đủ slots nhưng p99 AS tăng. | Không nhầm bottleneck AS với pool. |
| **C26** | Connect timeout tại trusted AS. | Connection không treo vô hạn; fail closed. |
| **C27** | TLS handshake treo hoặc cert invalid. | Timeout/validation đúng; không disable TLS. |
| **C28** | Slow response headers. | Read/response timeout theo adapter policy. |
| **C29** | Slow-streamed response body. | Overall deadline/cancellation thực tế, không treo mãi. |
| **C30** | Pool wait+connect+read vượt authn budget. | Stop/fail closed, không chỉ cộng các per-stage caps. |
| **C31** | Backoff retry sau pool timeout. | Attempts/deadline bounded; không nhân queue. |
| **C32** | AS `Retry-After: 2`, remaining deadline 300ms. | Không retry trước 2s hoặc sleep quá 300ms; dừng. |

### Nhóm C — Routing, DNS, mTLS và RS credentials

| ID | Điều kiện | Kỳ vọng |
|---|---|---|
| **C33** | AS DNS đổi IP sau deploy. | Trusted new connections theo DNS/route policy; không pin mãi dead socket. |
| **C34** | AS rolling restart một replica. | Stale connections discard, bounded reconnect; no fail-open. |
| **C35** | Same hostname, khác URI paths cho tenants. | Không mặc định per-route limits tách tenants theo path. |
| **C36** | Introspection URL lấy từ untrusted `X-Issuer`. | Không gửi token sang user-supplied host; SSRF test fail. |
| **C37** | AS trả 302 sang attacker host. | Redirect không được follow; 0 token/Basic leak. |
| **C38** | Proxy thay route/tunnel. | Route accounting/cert identity đúng theo topology. |
| **C39** | TLS cert của AS không trusted. | Fail closed, không dùng trust-all. |
| **C40** | mTLS RS client certificate A bị dùng tới AS B. | Strict identity separation; request bị chặn. |
| **C41** | Rotate RS client mTLS certificate. | Drain/replace affected old pooled TLS sessions. |
| **C42** | Rotate HTTP Basic RS secret. | Request mới dùng secret mới atomically; không lẫn tenants. |
| **C43** | AS từ chối Basic HTTP 401. | Fail closed; không báo user access token expired. |
| **C44** | Credentials chứa dấu `:`, `+` hoặc Unicode. | Test OAuth client-secret Basic encoding theo AS contract. |
| **C45** | RS dùng chung RestTemplate với external untrusted URL. | Detect/prevent RS Basic credential egress. |
| **C46** | AS A 503, AS B khác issuer trả `active:true`. | Không token fishing/cross-issuer fallback. |
| **C47** | Một route dùng DPoP/mTLS-bound access token. | Sender proof vẫn kiểm mỗi protected request, pool không bypass. |
| **C48** | Gateway client header spoof `X-Client-Cert`. | Không coi header Internet là mTLS proof. |

### Nhóm D — Token semantics, cache và retry

| ID | Điều kiện | Kỳ vọng |
|---|---|---|
| **C49** | AS HTTP 200 `active:true`. | Principal chỉ được cấp sau aud/scope/exp/tenant validation. |
| **C50** | AS HTTP 200 `active:false`. | 401 invalid_token; không retry, không principal. |
| **C51** | AS HTTP 200 thiếu `active`. | Protocol error, fail closed. |
| **C52** | AS HTTP 503/timeout. | Không cache false hay chấp nhận last-known-good đã stale. |
| **C53** | Pool connection reused cho token A rồi B. | Hai separate introspection requests; không reuse A principal cho B. |
| **C54** | Positive cache hit. | Nếu cache được phép, AS call có thể bằng 0 nhưng policy/expiry vẫn kiểm. |
| **C55** | Cached active sau `exp`. | Deny, connection pool TTL không cứu token. |
| **C56** | AS revoke token khi positive cache còn. | Revoke-to-deny trong freshness SLA; không tăng TTL vì pool. |
| **C57** | AS `Cache-Control: no-store`. | Không cache introspection principal trái policy. |
| **C58** | Cache key không có issuer/RS identity. | Test bắt cross-tenant/resource contamination. |
| **C59** | HTTP client auto retries bị bật vô ý. | Detect duplicate POSTs/attempts beyond budget. |
| **C60** | Lặp POST sau response lost. | Chỉ khi AS idempotency/repeatability contract cho phép; bounded. |
| **C61** | AS HTTP 401 thuộc RS credentials. | Không map thành `active:false`/expired. |
| **C62** | AS healthy nhưng client pool hoàn toàn saturated. | Capacity error, không mở authentication bypass. |

### Nhóm E — Observability, benchmark và rollout

| ID | Điều kiện | Kỳ vọng |
|---|---|---|
| **C63** | Cache-warm benchmark chỉ dùng một token. | Báo giới hạn benchmark, không quy sai p99 cho pooling. |
| **C64** | Cold burst nhiều token mới. | Pool pending/AS QPS/retry metrics trong budget. |
| **C65** | Closed-loop load generator khi API chậm. | So với constant arrival rate, ghi offered/achieved load. |
| **C66** | HTTP client đo chỉ remote response time. | Có metric riêng pool lease wait/connect/TLS. |
| **C67** | Traces gắn raw Bearer/Basic vào spans. | Privacy/security test fail, redaction. |
| **C68** | Metrics gắn `sub`/raw token làm label. | Cardinality/security test fail. |
| **C69** | Metrics pool gauges đăng ký trùng qua context reload. | Correct binder lifecycle, không double metrics. |
| **C70** | Canary tăng pool size 2×. | So p95/p99, AS 429/503, FD/GC/revoke SLA, rollback nếu xấu. |
| **C71** | AS L7 load balancer idle timeout đổi sau deploy. | Kiểm stale/reset rate, tune eviction có cơ sở. |
| **C72** | HTTP/1.1 client chuyển HTTP/2. | Benchmark streams vs connections; authn security contract không đổi. |
| **C73** | AS outage kéo dài 60s. | Circuit/bulkhead, fail closed, không exhausted threads/FDs. |
| **C74** | Concurrent requests với response body lỗi. | All connections returned/discarded; no permanent leased leak. |
| **C75** | RS horizontal scale 1→10 pods. | Tổng potential AS connections/QPS được capacity planned. |
| **C76** | Một route dùng mTLS identity khác trên cùng manager. | Pool separation/route identity tests fail nếu mix. |

**Không cần chạy đủ 76 cases trong mọi PR**. Security-critical smoke nên gồm **C01–C03, C09–C14, C16–C18, C26–C30, C36–C47, C49–C53, C55–C62, C67–C68, C73–C76**. Các bài load/chaos/network failover cần staging có hạn mức và synthetic credentials.

### Ba mức assertion

1. **Functional:** AS HTTP 200/active→401/403/200 đúng; object policy không bypass.
2. **Transport:** AS target đúng, no redirect, request count, pool leased/pending và accepted sockets.
3. **Operational:** p95/p99, AS QPS, FD count, LB resets, retry amplification, no credentials in logs.

Một test chỉ có HTTP 200 nhưng **không đo pool reuse/egress** chưa chứng minh connection pooling an toàn hoặc hiệu quả.

## 42. Runbook: p99 authentication tăng vì connection pool

Một sự cố thường bắt đầu:

```text
Before deployment:
    authn p99: 140ms
    pool pending: mostly zero
    AS 503 rate: near zero

After deployment:
    authn p99: 900ms
    pool leased: reaches max
    pool pending: sustained high
    AS 503 / reset: increasing
```

**Các con số chỉ là ví dụ.** Đừng kết luận “pool quá nhỏ” trước khi xem AS latency và retries, vì **AS chậm có thể là nguyên nhân khiến pool bị giữ lâu** chứ không phải vấn đề pool capacity đơn thuần.

### Bước 1 — Nhìn đúng chặng thời gian

```mermaid
flowchart TD
    A["Authentication p99 high"] --> B{"Pool acquire p99 high?"}
    B -->|"yes"| C{"Leased near max?"}
    C -->|"yes"| D["Check AS response time, retry ratio, pool leaks"]
    C -->|"no"| E["Check route fairness, manager scheduling, metrics"]
    B -->|"no"| F{"Connect/TLS p99 high?"}
    F -->|"yes"| G["Check churn, keep-alive, DNS, cert, LB"]
    F -->|"no"| H{"AS response p99 high?"}
    H -->|"yes"| I["AS DB/quota/CPU/revoke store"]
    H -->|"no"| J["Principal mapping, authorization DB, request mix"]
```

Ưu tiên kiểm **pool acquire**, **connect/TLS**, **AS response** và **business/authorization** bằng tracing/histograms, không chỉ server HTTP p99.

### Bước 2 — Kiểm tỷ lệ mở kết nối mới

- Có HTTP client singleton hay bị tạo mới mỗi request?
- `available` có nhiều nhưng `connect` counter vẫn tăng? Có sai route/proxy, keep-alive bị AS đóng?
- Idle eviction có đặt 1s trong khi request intervals 2s?
- LB idle timeout có nhỏ hơn client idle policy?
- DNS/IP change làm connections cũ reset?
- Có mTLS/TLS session resumption/hostname verification errors không?

**Không disable TLS** để sửa lỗi connect latency; xác thực certificate là điều kiện bảo mật.

### Bước 3 — Kiểm pool saturation và AS

- Pool `leased/max` và `pending` theo từng AS/route?
- RPS/unique token churn/cold-cache misses vừa tăng?
- AS p95/p99 và 429/503 có tăng cùng thời điểm?
- HTTP client auto retry có nhân AS calls không?
- Có response body stream leak khiến leased không giảm?
- AS A có chiếm maxTotal khiến AS B starving?
- RS scale pods làm tổng connections tới AS vượt rate/capacity?

### Bước 4 — Khắc phục theo nguyên nhân

| Root cause | Hành động phù hợp |
|---|---|
| Tạo HTTP client mỗi request. | Dùng singleton pooled client, lifecycle Spring bean đúng. |
| Pool quá nhỏ nhưng AS còn dư capacity. | Tăng per-route/total có kiểm soát, đo p99 và AS load. |
| AS đã quá tải. | Giảm retry, rate limit/bulkhead, xử lý AS bottleneck; không chỉ tăng pool. |
| Idle sockets chết sau LB timeout. | Điều chỉnh idle eviction/validate-after-inactivity theo LB contract. |
| DNS/IP rotation không vào pool. | Giới hạn TTL connections có cơ sở, drain/rebuild pool theo rollout. |
| mTLS cert rotate mà connections cũ vẫn reused. | Thay TLS context + drain pool cũ và kiểm AS accept identity mới. |
| Pending queue vô hạn. | Lease timeout + total deadline + bounded queue/bulkhead, fail closed. |
| Wrong-issuer egress. | Chặn route, kiểm incident token exposure, sửa trusted issuer registry. |
| AS HTTP 401 do RS secret sai. | Rotate/correct credential, không retry cùng secret hoặc báo Client expired. |
| Connection response leak. | Close/consume response, inspect cancellation paths, add resource tests. |

### Bước 5 — Xác minh sau chỉnh sửa

```text
Leased returns to baseline after load
Pending and lease acquisition p99 are controlled
AS 429/503/timeout rate does not increase
TCP connections reused within trust boundary
No unexpected redirects/issuer-host egress
Active/expired/revoked token policy unchanged
Pool/HTTP client evictor closed on shutdown
No raw Bearer token or RS secret in logs
```

**Rollback** nếu p99 đẹp lên nhưng security regressions xuất hiện, ví dụ mTLS identity bị chia sẻ hoặc token revoked được chấp nhận vì custom cache/tùy biến introspector sai.

## 43. Anti-pattern khi cấu hình connection pooling

| Anti-pattern | Hậu quả | Cách làm đúng |
|---|---|---|
| `new RestTemplate`/`HttpClient` trong mỗi `introspect`. | Không reuse, TLS churn, FD/TIME_WAIT. | Singleton pooled client có lifecycle. |
| Gọi `PoolingHttpClientConnectionManager` rồi nghĩ tự có pool ở Spring. | Bean không được inject vào actual transport. | Verify `RestOperations` → factory → HttpClient chain. |
| Đặt perRoute=5 với AS 500 RPS, chỉ xem HTTP 200. | Pool wait p99 cao, throughput bị chặn. | Little's Law và load tests theo AS capacity. |
| Đặt maxTotal=10.000 để “luôn đủ”. | AS overload, FD/memory/CPU tăng. | Total/per-route caps + rate limit/bulkhead. |
| Dùng một global HTTP client cho AS và external APIs. | Leak Basic/mTLS identity; retry semantics sai. | Dedicated introspection client/pool. |
| Dùng per-route limits để tự phân biệt tenants cùng host/path. | Shared capacity/credential confused deputy. | Per-tenant credential context/bulkhead; pools riêng khi cần. |
| Cache token validation bằng connection lifetime. | Token `active:false` được “sống lại” hoặc authority stale. | Pool transport riêng; token validation/introspection/cache policy riêng. |
| Dùng `exp` của token để close pooled socket. | Kết nối bị đóng dù token sau vẫn dùng AS. | Token expiry chỉ áp credential/cache, không áp socket chung. |
| Dùng `Connection: keep-alive` làm bảo đảm không stale. | LB đóng idle socket, reset p99. | TTL/idle eviction/stale validation. |
| Không đóng HTTP response body. | Leased connections không release, pool cạn. | Close/consume response ở mọi path. |
| Không close HttpClient khi shutdown. | Rò connections/background eviction threads. | Spring bean `destroyMethod="close"`. |
| Retry tất cả exceptions từ introspector. | Retry `active:false`/audience denial, load AS. | Typed retryable errors, total deadline. |
| Bật Apache auto retries và application retries cùng lúc. | Hidden duplicate HTTP POSTs. | Một retry owner, test attempts. |
| Chỉ đặt response timeout, bỏ lease timeout. | Requests chờ pool vô hạn. | Bounded pool acquisition + overall authn deadline. |
| Dùng per-attempt timeout như total timeout. | Retry/backoff/queue vượt SLO. | Overall deadline và cancellation. |
| Tăng pool khi AS 429/503. | Làm overload tệ hơn. | Backpressure/circuit/rate limit và AS fixes. |
| Follow 302 từ introspection sang URL bất kỳ. | Token + RS credentials bị exfiltrate. | Disable redirect, trusted allowlist. |
| Bỏ hostname/certificate verification vì TLS chậm. | MITM, bearer credential leak. | Reuse connections/session, giữ TLS security. |
| Dùng chung mTLS pool cho clients có cert khác. | Sai caller identity trên reused TLS connection. | Separate TLS contexts/pools và rotate. |
| Thay Basic secret nhưng interceptor giữ giá trị cũ. | AS 401 sau rotation, outage. | Atomic credential refresh hoặc replace client. |
| Đặt connection TTL vĩnh viễn khi AS rolling update. | Kết nối cũ không drain, reset/stale. | TTL/rebuild pool theo LB/DNS contracts. |
| Đặt idle eviction quá ngắn. | Thường xuyên reconnect và handshake. | Benchmark keep-alive/idle gaps. |
| Chỉ assert WireMock nhận 10 calls rồi kết luận reuse. | Không đo sockets/TLS. | Connection-level instrumentation. |
| Benchmark với một token cache-warm. | Che AS workload/pool pressure. | Token mix, cold burst, no-cache path. |
| Dùng mỗi average latency. | p99 pool wait bị che. | Histograms và per-route pending/leased metrics. |
| Đưa token/`sub`/RS secret vào metrics labels. | PII leak và cardinality explosion. | Alias bounded labels, redaction. |
| Bỏ audience/scope/owner khi pool saturated. | Fail-open hoặc cross-tenant read. | Fail closed, giảm tải theo policy. |

### Một phản ví dụ

```text
Before:
    pool maxTotal = 80
    AS response p95 = 70ms
    API p99 = 180ms

Change:
    pool maxTotal = 800

After:
    AS response p95 = 600ms
    AS 503 rate increases
    API p99 = 1300ms

Diagnosis:
    Pool increase overwhelmed AS; p99 became worse.
```

**Đây là số liệu giả định**, dùng để nhấn mạnh rằng **connection concurrency phải khớp khả năng xử lý của AS**, không phải càng lớn càng tốt.

## 44. Checklist production cho RS→AS connection pooling

Trước khi đưa kết nối pooled introspection vào production:

1. **Đúng scope:** Pool chỉ phục vụ trusted AS introspection; không share transport mang RS Basic/mTLS credentials với arbitrary outbound HTTP.
2. **Đúng Spring wiring:** `OpaqueTokenIntrospector` thật dùng pooled `RestOperations`/HTTP client, không bị một filter chain khác override.
3. **Đúng issuer/tenant routing:** AS endpoint fixed/trusted, không lấy URL từ input Client hoặc thử nhiều AS khi `active:false`.
4. **Đúng client authentication:** RS Basic/mTLS credentials được cấp đúng AS/tenant; không lẫn với Bearer access token của Client.
5. **Đúng certificate/TLS:** Validate hostname/cert/CA, không trust-all; có rotation/drain strategy cho mTLS.
6. **Pool singleton và lifecycle:** Được Spring quản lý, close khi app shutdown và cleanup eviction resources.
7. **Max total/per-route:** Tính từ workload/p95/p99/AS capacity, test under load và multi-AS fairness.
8. **Pool acquisition timeout:** Hữu hạn, không chờ vô hạn khi hết slots.
9. **Connect/response/socket timeouts:** Hữu hạn, đo đúng semantics của transport.
10. **Overall authn deadline:** Bao gồm lease, DNS/connect/TLS, HTTP read, parse, retries/backoff.
11. **Idle eviction và absolute connection TTL:** Khớp AS/LB idle/rollout behavior, tránh stale và handshake churn.
12. **Stale validation:** Được bật theo workload/library version, không ảo tưởng phát hiện mọi half-open.
13. **Response lifecycle:** Body được consume/close, `leased` trở baseline sau success/error/cancel.
14. **Redirect policy:** Không auto-follow AS redirects sang untrusted hosts; kiểm trap-AS egress.
15. **Retry ownership:** Không có duplicate automatic retries; chỉ retry transient khi AS contract cho phép, trong deadline.
16. **Bulkhead/rate limit/circuit:** Giới hạn concurrent load/queue/retries, không fail-open khi AS down.
17. **HTTP/1.1 vs HTTP/2:** Xác định actual negotiated protocol và max streams, không dùng cùng công thức connection concurrency máy móc.
18. **Authentication-cache isolation:** Nếu có cache, giới hạn `exp`/revocation/no-store và namespace; pool không phải cache token.
19. **Noisy-neighbor isolation:** Multi-tenant/multi-AS service có quotas/pools phù hợp, không lẫn mTLS identities.
20. **Security invariants:** `active:false` deny, `active:true` vẫn kiểm aud/scope/exp/tenant/owner/DPoP/mTLS proof.
21. **Pool observability:** `leased, available, pending, max`, per-route/AS wait histograms và AS HTTP attempts/retries.
22. **Privacy:** Không log raw bearer token, RS secret, full introspection form body hoặc PII.
23. **Load testing:** Có cache-miss/cold-start/invalid token mix, AS delayed/503 và repeatable connection-level instrumentation.
24. **Chaos/failover:** Test LB idle close, DNS rotation, AS rolling restart, cert rotate, pool exhaustion và partial response.
25. **Canary/rollback:** So p95/p99, AS capacity/429/503, resource FD/CPU, security tests/revoke SLA trước mở rộng rollout.
26. **Version verification:** Đối chiếu Spring Security/Apache HC5/Boot Javadocs, không dùng 5.6-only setters trong dependency cũ.

## 45. Câu hỏi ôn tập và kết luận

### Câu hỏi tự kiểm tra

**1. Vì sao connection pooling có thể giảm độ trễ opaque-token introspection?**  
Vì RS có thể reuse persistent TCP/TLS connections đã thiết lập tới AS, tránh một phần chi phí connect/handshake/socket setup cho những `POST /introspect` tiếp theo.

**2. Reuse một connection có nghĩa access token vẫn `active` không?**  
Không. Connection là transport; token validity đến từ AS introspection hoặc verified cache còn hạn được phép.

**3. `maxTotal=100` và `maxPerRoute=20` khác nhau thế nào?**  
Một manager có tối đa 100 pooled connections tổng, mỗi route bị giới hạn 20. Nếu nhiều AS routes chung manager, total limit có thể tạo cạnh tranh và pending queues.

**4. Vì sao cần cả connection request timeout và response timeout?**  
Connection request timeout chặn việc chờ lấy slot từ pool quá lâu; response timeout chặn việc chờ AS reply theo transport semantics. Cả hai vẫn không thay overall authn deadline.

**5. HTTP pool size có thể suy từ 1.000 RPS không?**  
Không chỉ từ RPS. Cần ước lượng **concurrency = throughput × duration** theo Little's Law, cộng headroom và giới hạn AS capacity.

**6. Pooling và introspection response caching khác nhau thế nào?**  
Pooling vẫn gửi AS request nhưng reuse connection; caching có thể bỏ AS request khi verified entry còn hạn, đổi lại phải quản lý revocation freshness/`exp`/`no-store`.

**7. Vì sao idle timeout không thay connection TTL?**  
Một connection liên tục được dùng có thể không bao giờ idle đủ lâu nhưng vẫn đã sống rất lâu. TTL đặt trần tuổi connection bất kể reuse.

**8. Vì sao AS Load Balancer đóng idle connection gây p99 spike?**  
RS có thể lease một stale socket và gặp reset, phải reconnect/retry trong deadline. Tune idle eviction/validation từ AS/LB contract để giảm xác suất lỗi.

**9. Spring Security có tự cấu hình Apache pool size đúng theo AS không?**  
Không nên giả định. Kiểm `RestOperations`/request factory/`HttpClient` thực tế, và cung cấp pooled manager theo workload nếu cần.

**10. Vì sao constructor `SpringOpaqueTokenIntrospector(uri, RestOperations)` cần chú ý Basic auth?**  
Vì `RestOperations` được cung cấp phải **tự xác thực RS caller** tới AS. Constructor đó không nhận client secret để tự đặt Basic header.

**11. Tại sao không dùng một pooled RestTemplate với Basic interceptor cho mọi external API?**  
Nó có thể gửi RS secret tới host không đáng tin, dùng sai retry/proxy/TLS policies và tạo noisy-neighbor trên pool.

**12. Có thể share mTLS connection giữa hai RS identities khác nhau không?**  
Không nếu kết nối được xác thực bằng certificate của identity này mà request kia đòi identity khác. Tách TLS contexts/pools hoặc có protocol isolation được chứng minh.

**13. `pending` tăng, có nên tăng pool ngay không?**  
Chưa. Kiểm AS p99/429/503, retry storms, response leaks và maxTotal fairness. Tăng pool khi AS đã quá tải có thể làm tình hình tệ hơn.

**14. AS `active:false` có đáng retry trên same connection không?**  
Không. Đây là terminal token decision, không phải lỗi network. RS nên từ chối credential và không retry để “tìm active”.

**15. Khi AS 503 hoặc pool lease timeout, RS nên làm gì?**  
Fail closed, có thể dùng verified positive cache còn fresh nếu được AS/policy cho phép. Không tạo principal giả hoặc coi dependency error chắc chắn là token expired.

**16. Vì sao không thể kiểm chứng reuse bằng WireMock request count?**  
Request count chỉ đo HTTP calls, không xác định bao nhiêu TCP/TLS connections đã được mở. Cần connection-level metrics/socket instrumentation.

**17. HTTP/2 có nghĩa một connection chỉ phục vụ một request không?**  
Không. HTTP/2 có multiplexed streams khi client/AS hỗ trợ, nên phải tính max streams, connection limits và negotiated protocol. Apache classic HTTP/1.1 code ví dụ không tự bật HTTP/2.

**18. DNS TTL giảm có làm pooled connections cũ mất hiệu lực ngay?**  
Không. Existing established sockets có thể tiếp tục dùng địa chỉ cũ; cần connection TTL/eviction/drain phù hợp rollout.

**19. Nếu Basic client secret rotate, một TCP connection đang mở có tự dùng secret mới không?**  
Basic header được đặt từng request nhưng interceptor/provider có thể giữ giá trị cũ; phải update credential source/client atomic. Với mTLS cert rotation, cần cả thay TLS context và drain các connections đã handshake bằng cert cũ.

**20. Một tối ưu pooling thành công được chứng minh bằng gì?**  
Giảm connect/TLS churn và pool wait, giữ/giảm AS QPS không gây overload, cải thiện p95/p99 theo workload đại diện, không leak credential, không fail-open, vẫn tuân `active/audience/scope/tenant/exp/revocation`.

**Ghi nhớ cốt lõi:** **Connection pooling tối ưu hóa đường truyền RS→AS, không thay thế quyết định xác thực token.** Dùng **pooled HTTP client singleton** với total/per-route limits, idle/TTL/stale management, bounded lease/connect/response timeouts và overall deadline. Đo **leased/available/pending**, AS latency và user-visible p95/p99; kiểm kết nối reused thật, credentials và issuer isolation, mTLS rotation và errors. **Không tăng pool bằng mọi giá hoặc bỏ qua introspection khi AS chậm**: hệ thống an toàn phải giữ **fail-closed và đúng phạm vi quyền** trong cả happy path lẫn overload/outage.

### Tài liệu tham khảo chính thức

- [RFC 7662 — OAuth 2.0 Token Introspection (Section 4: security, caching tradeoffs)](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — OAuth 2.0 Authorization Framework (client authentication)](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [Apache HttpComponents Client 5 — Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html)
- [Apache HttpClient 5 — PoolingHttpClientConnectionManagerBuilder Javadoc](https://hc.apache.org/components/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html)
- [Apache HttpClient 5 — ConnectionConfig.Builder Javadoc](https://hc.apache.org/components/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.Builder.html)
- [Apache HttpClient 5 — RequestConfig.Builder Javadoc](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html)
- [Spring Framework — HttpComponentsClientHttpRequestFactory API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/HttpComponentsClientHttpRequestFactory.html)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security 6.5 — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security — Servlet OAuth2 Resource Server Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [OpenTelemetry — Distributed Tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
- [Grafana k6 — Constant Arrival Rate executor](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/)





