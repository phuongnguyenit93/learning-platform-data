# Latency xác thực request với OAuth 2.0 opaque access token

**Chương:** Performance  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Một API có thể trả dữ liệu từ database trong 8 ms nhưng lại cần 80–200 ms, thậm chí lâu hơn, để trả toàn bộ request. Nguyên nhân không nhất thiết nằm trong business logic: khi dùng **OAuth 2.0 opaque access token**, Resource Server (RS) thường phải gửi một HTTP **token introspection** đến Authorization Server (AS) để biết credential còn `active` hay không, được cấp cho audience nào, có scope gì và đã hết hạn/thu hồi hay chưa. **Độ trễ của bước xác thực nằm trên critical path** nếu business request phải chờ kết quả introspection trước khi truy cập dữ liệu.

Vấn đề không đơn giản là “opaque chậm hơn JWT” hoặc “cache sẽ làm hết latency”. Độ trễ thực phụ thuộc topology AS–RS, connection pooling/TLS, AS token-store lookup, số hop Gateway, cache hit rate, queueing dưới tải, timeout, retry, authorization, số lượng token khác nhau và **security freshness requirement**. Một thay đổi giúp p50 đẹp hơn vẫn có thể làm **p99** tệ hơn hoặc kéo dài thời gian token đã bị revoke tiếp tục được chấp nhận.

**Bài này** tập trung vào việc hiểu, đo, mô hình hóa và tối ưu **latency xác thực của một HTTP request** sử dụng opaque access token, đặt trong kiến trúc Spring Security và OAuth 2.0. Người học sẽ biết lập latency budget, đọc histogram/p50/p95/p99, tính tải AS với cache hit ratio và Little's Law, thiết kế timeout/deadline/circuit breaker, và kiểm thử hiệu năng **không đánh đổi nguyên tắc fail-closed**.

> **Giả định:** Spring Security Servlet Resource Server, OAuth 2.0 Token Introspection theo **RFC 7662**, Java 17+ và các ví dụ Spring Boot/Spring Security có phiên bản tương thích. Mọi số ms/RPS/TTL bên dưới được gắn nhãn **giả định minh họa**, không phải giá trị thực đo hoặc mặc định của chuẩn. `active:true` từ AS chỉ là điều kiện xác thực; RS vẫn cần kiểm `aud`, `scope`, `iss`/tenant, thời hạn và quyền đối tượng theo profile ứng dụng.

## 1. Latency xác thực request là gì?

Một request protected API có thể chia thành các giai đoạn:

1. **Client/Gateway routing:** TLS, ingress, forward request, rate limit ở Edge.
2. **Bearer extraction:** Spring Security tìm `Authorization: Bearer`, kiểm syntax.
3. **Token verification:** introspection HTTP đến AS hoặc cache lookup được phép.
4. **Principal mapping:** chuyển introspection response thành `OAuth2AuthenticatedPrincipal`/authorities.
5. **Resource authorization:** kiểm scope/audience/issuer/tenant/owner, phương thức HTTP.
6. **Business processing:** database, domain logic, gọi downstream APIs.
7. **Response transfer:** serialize, network return, Gateway/Client.

**Authentication latency** là phần thời gian bỏ ra để quyết định identity/credential hợp lệ. **Authorization latency** là phần kiểm quyền sau khi authenticated. **End-to-end request latency** bao gồm cả hai cùng business và network.

### Tách ba loại SLO

| SLO | Bắt đầu/điểm kết thúc | Ý nghĩa |
|---|---|---|
| **AS introspection latency** | Trước HTTP `POST /introspect` → nhận/parse response. | Chi phí remote token verification. |
| **RS authentication latency** | Bearer extraction → tạo authentication hoặc từ chối. | Bao gồm introspection/cache và principal conversion. |
| **User-visible API latency** | Client bắt đầu request → nhận response theo phép đo. | Gồm Gateway, security, business, serialization, network; phụ thuộc vantage point. |

Không dùng một histogram `/introspect` để kết luận **toàn bộ API** nhanh/chậm, và cũng không quy mọi chậm trễ API cho OAuth.

## 2. Luồng critical path của opaque-token authentication

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant R as Spring Resource Server
    participant A as Authorization Server
    participant D as Orders Database
    C->>G: GET /orders/42 + Bearer A
    G->>R: Forward protected request
    R->>R: BearerTokenAuthenticationFilter parses header
    R->>A: POST /introspect token=A + RS credential
    Note over R,A: Network + queue + AS token lookup on critical path
    A-->>R: HTTP 200 active=true + scope/aud/exp
    R->>R: Map principal and validate policy
    R->>D: SELECT order WHERE tenant and owner match
    D-->>R: Authorized row
    R-->>G: HTTP 200
    G-->>C: Response
```

Một AS response bị delay sẽ **giữ request trong giai đoạn authentication**, chưa được truy cập protected Controller. Điều này là **đúng về bảo mật**, nhưng làm chi phí AS ảnh hưởng trực tiếp đến API user experience.

### Hai đường xử lý cần đo riêng

```text
Cold / cache miss:
    HTTP request
      -> Bearer parsing
      -> remote AS introspection
      -> principal / authorization
      -> business
      -> response

Warm / permitted positive cache hit:
    HTTP request
      -> Bearer parsing
      -> cache lookup
      -> verify cache freshness + security policy
      -> principal / authorization
      -> business
      -> response
```

Một API không bật cache sẽ **thường introspect mỗi bearer request** theo Spring Security mặc định thông dụng. **Không tự giả định `opaqueToken()` có positive cache**; nếu cache nằm ở custom introspector, Gateway hoặc AS, đo đúng tầng đó.

## 3. Mô hình cộng các thành phần latency

Trong request được xử lý tuần tự, dùng một mô hình minh họa:

\[
L_{\text{request}} =
L_{\text{gateway}} +
L_{\text{bearer}} +
L_{\text{authn}} +
L_{\text{authz}} +
L_{\text{business}} +
L_{\text{response}}
\]

Nếu authentication dùng remote introspection:

\[
L_{\text{authn}} =
L_{\text{cache lookup}} +
I_{\text{miss}}\cdot L_{\text{introspect}} +
L_{\text{principal mapping}}
\]

Trong đó:

- \(I_{\text{miss}}\) là chỉ thị 1 khi cache miss và cần remote introspection, 0 khi cache hit được phép.
- \(L_{\text{introspect}}\) bao gồm request scheduling, pool acquisition, DNS khi cần, connect/TLS khi cần, write/read, AS processing và response parse.
- Các đại lượng trên là **latencies cho một request cụ thể**, không phải cộng các p99 thống kê.

### Cẩn thận với concurrency

Nếu ứng dụng chạy song song các tác vụ độc lập **sau khi authentication đã thành công**, latency của phần song song có thể gần `max(L1,L2)` chứ không phải tổng. Nhưng **không chạy protected business operation song song trước khi có authentication/authorization đáng tin** chỉ để giảm latency.

### Tại sao không cộng p99 từng thành phần?

`p99(A+B)` nói chung **không bằng** `p99(A)+p99(B)`. Correlation, request mix và tails của từng thành phần khiến phép cộng phân vị không hợp lệ.

**Đúng:** dùng trace per-request hoặc thống kê distribution tổng thực, rồi tính phân vị từ samples toàn pipeline. Bảng “latency budget theo chặng” là **engineering allocation**, không phải một công thức xác suất đúng cho tổng p99.

## 4. Ví dụ latency budget cho một Orders API

Giả định một request **cold path** bình thường được quan sát theo trace:

| Chặng | Thời gian giả định |
|---|---:|
| Gateway xử lý request | 5 ms |
| Parse Bearer/header | 1 ms |
| Pool acquire + HTTP introspection đến AS | 48 ms |
| Map principal, kiểm issuer/audience/scope | 2 ms |
| Domain/owner authorization | 4 ms |
| Database + business | 16 ms |
| Response serialization/network tới gateway | 5 ms |
| **Tổng trace minh họa** | **81 ms** |

Nếu AS call tăng từ 48 ms lên 300 ms, cùng trace đơn giản trở thành **333 ms**, dù database không đổi.

### Đặt SLO

Ví dụ sản phẩm đặt **p95 API latency ≤200 ms** ở Gateway. Không thể chỉ yêu cầu AS p95 200 ms vì API còn business và network. Có thể đặt **target authn budget** 60 ms trên cold path và deadline 100 ms cho introspection, nhưng:

- Đây là **mục tiêu/giới hạn minh họa**, phải đo p95/p99 thực.
- Tùy topology, cross-region RTT có thể khiến mục tiêu bất khả thi.
- Một 100 ms hard timeout sẽ gây false denial khi AS p99 vượt 100 ms.
- Kéo timeout quá dài làm RS threads/connection pools bị chiếm khi AS chậm.

**Tối ưu là bài toán cân bằng latency, availability, capacity và token revocation freshness**, không phải giảm mọi timeout xuống 5 ms.

## 5. P50, p95, p99 và tail latency

Nếu thu 100.000 request latencies trong một khoảng đo:

- **p50 = 20 ms**: khoảng 50% requests có latency ≤20 ms.
- **p95 = 120 ms**: khoảng 95% requests có latency ≤120 ms.
- **p99 = 420 ms**: khoảng 99% requests có latency ≤420 ms.
- **p99.9 = 900 ms**: khoảng 99,9% requests có latency ≤900 ms.

Các con số này chỉ là **ví dụ distribution**, không phải benchmark của OAuth hoặc Spring Security.

### Vì sao p99 thường quan trọng hơn average?

Xác thực phụ thuộc thêm một service từ xa. Một số requests gặp:

- Connection acquisition queueing;
- AS replica quá tải;
- TLS/DNS refresh hoặc network retransmissions;
- Cache miss đúng lúc burst traffic;
- GC stop-the-world, DB lock tại AS;
- Retry/backoff khiến authn latency gấp nhiều lần bình thường.

Mean 30 ms vẫn có thể đi cùng p99 700 ms, khiến một nhóm người dùng thấy API “thi thoảng đứng”.

### Tại sao không tối ưu chỉ p50?

Positive cache có thể làm 90% requests giảm từ 50 ms xuống 1 ms, trong khi 10% cache miss vẫn mất 500 ms khi AS quá tải. p50 đẹp hơn nhiều nhưng p99 **không cải thiện**, đôi khi còn tệ vì burst cache refresh.

**Bắt buộc đo phân vị của nhóm cache hit/miss, active/inactive, issuer/tenant và request toàn bộ**, không chỉ một average toàn cầu.

## 6. Phân vị hỗn hợp khi cache hit và miss

Giả sử một request có hai latency distributions:

```text
Cache hit:
    latency around 2 ms

Cache miss + introspection:
    latency around 120 ms

Traffic:
    94% cache hit
    6% cache miss
```

Trong mô hình **giá trị cố định chỉ để dễ tính**: 94% requests ~2ms, 6% ~120ms. Do đó:

- p50 ~2ms, vì đa số rất nhanh;
- p95 ~120ms, vì 5% tail đã chạm nhóm miss;
- p99 ~120ms.

Nếu hit rate 99,5%, phân vị p99 có thể nằm trong nhóm hit **theo mô hình lý tưởng** nhưng p99.9 vẫn thuộc nhóm miss.

### Bẫy thống kê

Không lấy:

\[
p99_{\text{total}} \stackrel{\text{wrong}}{=}
h\cdot p99_{\text{hit}}+(1-h)\cdot p99_{\text{miss}}
\]

Phân vị của **mixture distribution** cần được tính từ CDF/histogram hoặc samples:

\[
F_{\text{mix}}(t)=hF_{\text{hit}}(t)+(1-h)F_{\text{miss}}(t)
\]

với \(h\) là tỷ lệ hit. **Phân vị là giá trị t nhỏ nhất với `F_mix(t) ≥ q`**, không phải trung bình trọng số của phân vị hai nhóm.

### Vì sao tách histogram?

Nếu một API nhìn chung nhanh nhưng requests của token ít reuse luôn chậm, chỉ báo toàn cục sẽ che **fairness** giữa user classes. Đo cache hit/miss, AS cluster và route class bằng labels cardinality thấp để xác định đúng nguồn tail.

## 7. Opaque token và JWT: latency khác nhau ở đâu?

| Yếu tố | Opaque + remote introspection | JWT tự verify local |
|---|---|---|
| Đường xác thực điển hình | RS→AS HTTP call hoặc fresh cache. | Parse token, verify signature/key, validate claims tại RS. |
| Chi phí mạng runtime | Có trên cache miss; AS có thể thành bottleneck. | Thường không cần mỗi request nếu JWK đã cache, nhưng JWKS refresh/miss vẫn có network. |
| Revocation freshness | Có thể tra AS thường xuyên, nhưng cache/replica lag vẫn tạo delay. | Thường khó revoke tức thời nếu chỉ local verify; cần state/revocation layer bổ sung. |
| CPU tại RS | Parse principal, HTTP stack/cache, policy. | Cryptographic verification + claim checks. |
| Privacy/metadata | Token string không tự tiết lộ claims; introspection response vẫn có PII cần bảo vệ. | JWT payload thường đọc được nếu có token; encrypted JWT là profile khác. |
| Failure dependency | AS introspection availability ảnh hưởng auth mỗi miss. | JWKS/key management và local clock/policy vẫn có failure modes. |

**Không coi JWT mặc định nhanh và opaque mặc định chậm.** Nếu opaque token có positive cache hit 99% nhưng JWT verify dùng thuật toán/tài nguyên yếu, so sánh phụ thuộc workload. Và một hệ thống có thể gửi **JWT-format access token qua introspection**, nên định dạng token không hoàn toàn quyết định verification strategy.

### Benchmark công bằng

So sánh ở cùng:

- Traffic RPS và concurrency;
- API routes/authorization policies;
- Client token reuse distribution;
- AS/JWK warm state và key rotation;
- TLS và network location;
- Revocation consistency requirement;
- Hệ thống dưới cùng mức CPU/GC/memory/AS load.

Không benchmark JWT local cold-start vs opaque cache-warm rồi kết luận format nào tốt hơn.

## 8. Ước lượng tải introspection và AS QPS

Với một workload ổn định, nếu không coalescing/retries và mỗi request cache miss gọi AS một lần:

\[
QPS_{\text{AS}} \approx RPS_{\text{RS}}\cdot(1-h)
\]

Trong đó \(h\) là **cache hit ratio theo requests**, không phải theo unique tokens.

### Ví dụ giả định

```text
Incoming traffic RPS = 8,000 requests/second

No cache (hit=0%):
    AS introspection QPS ~ 8,000

Hit 90%:
    AS introspection QPS ~ 800

Hit 98%:
    AS introspection QPS ~ 160
```

### Nếu có retries

Một công thức engineering xấp xỉ:

\[
QPS_{\text{AS attempts}}
\approx RPS_{\text{RS}}\cdot(1-h)
\cdot E[N_{\text{attempts per miss}}]
\]

Ví dụ hit 90%, 8.000 RPS và trung bình 1,15 attempts cho mỗi miss ⇒ **920 AS attempts/s**. Đây là **ước lượng từ kỳ vọng**; traffic có thể burst, deadline/circuit có thể ngăn retries, một AS call có thể được share nhờ single-flight. Đo attempts thật.

### Hiểu giới hạn của công thức

- Mỗi request có thể gọi nhiều AS nếu triển khai sai, điều này phải bị loại bỏ.
- Một số requests không có bearer: bị từ chối trước AS, không thuộc nhóm cần introspect.
- Token cache hit ratio khác nhau theo route/user/tenant.
- Cache TTL có thể đồng loạt hết dẫn tới **thundering herd**; average QPS không mô tả peak.
- AS có thể rate-limit theo RS credentials hoặc tenant chứ không theo tổng QPS.

**Một thay đổi hit rate từ 90% lên 98% giảm QPS lý thuyết từ 800 xuống 160**, nhưng chỉ an toàn nếu cache freshness/revocation policy cho phép. Không tăng TTL vô hạn chỉ để đạt số đẹp.

## 9. Little's Law và số HTTP calls đang chờ

**Little's Law** trong hệ thống ổn định:

\[
L = \lambda W
\]

với:

- \(L\): số operations trung bình đang ở hệ thống/đang chờ;
- \(\lambda\): throughput trung bình operations/s;
- \(W\): thời gian trung bình một operation tồn tại (giây).

### Ví dụ AS connection concurrency

Giả sử AS có **800 introspection calls/s** và mỗi call mất **80ms** trung bình:

\[
L \approx 800 \times 0.08 = 64
\]

Khoảng **64 in-flight calls** trung bình trên đường đo này. Nếu latency AS tăng lên **300ms** trong khi throughput chưa giảm:

\[
L \approx 800 \times 0.30 = 240
\]

RS có thể phải duy trì ~240 concurrent calls, trong khi connection pool chỉ có 100 slots: thêm **queueing** và p99 bùng lên.

### Cẩn thận với phạm vi đo

Nếu \(W\) đã tính queue time, \(L\) là số trong **cả hệ thống đo** (queued + executing), không phải chỉ active network sockets. Nếu chỉ tính service time AS, \(L\) gần số in-flight AS calls; cần xác định đúng boundary trước khi sizing pool.

**Không lấy `L=λW` làm lý do đặt pool size đúng bằng 64**. Sizing còn headroom cho bursts/p99, tenant isolation, CPU/network/AS capacity và phương án backpressure. Pool càng lớn không có nghĩa nhanh hơn nếu AS đã quá tải.

## 10. Tail amplification khi có nhiều remote dependencies

Giả định sau khi xác thực, API còn gọi ba services khác. Nếu mỗi hop độc lập có xác suất “chậm bất thường” 1%, xác suất **ít nhất một hop chậm** trong bốn remote calls xấp xỉ:

\[
P(\text{at least one slow})
=1-(1-0.01)^4
\approx 3.94\%
\]

Đây là phép tính minh họa **với giả định độc lập và cùng xác suất 1%**. Correlated outages, shared network và shared AS/caches có thể làm rủi ro lớn hơn hoặc khác đi.

### Ý nghĩa với opaque token

Introspection là **một remote dependency nữa trên critical path**, có thể khiến p95/p99 tổng API xấu đi đáng kể. Khi thêm Service-to-Service call hoặc Gateway với introspection riêng, phải đo xem token được xác thực:

- Một lần ở Gateway rồi backend nhận trusted proof đúng contract?
- Mỗi RS độc lập introspect mỗi incoming bearer?
- Downstream RS lại introspect token đã forward?
- Có token exchange cho audience khác?

**Không bỏ kiểm token ở downstream chỉ để giảm hop** nếu chưa có authenticated gateway assertion, đúng audience/issuer/tenant và object authorization. Tối ưu kiến trúc cần bảo toàn trust boundary.

## 11. Điểm cân bằng của caching theo RFC 7662

**RFC 7662, Section 4** cho phép Resource Server cân nhắc **cache introspection response** để giảm tải và tăng hiệu năng, nhưng cảnh báo rằng thông tin token có thể bị **stale** khi revoked/invalidated. Nếu response có `exp`, không được cache vượt timestamp đó.

### Quyết định quan trọng

```text
Short/no caching:
    + token state fresher
    + revocation observed sooner
    - AS QPS higher
    - per-request network latency higher

Longer caching:
    + AS QPS lower
    + warm path faster
    - token revoked may remain accepted until cache expiry
    - principal metadata may become stale
    - cache invalidation/tenant isolation harder
```

### Không nhầm “token active” với “quyền được duyệt vĩnh viễn”

Ngay cả response `active:true` có `scope`/`aud`/`sub` đầy đủ vẫn chỉ là một **snapshot** của AS tại thời điểm introspection. AS có thể revoke, user có thể bị suspended, tenant có thể bị disabled hoặc policy object-level thay đổi.

**Không nên cache authorization decision của từng object theo cùng TTL introspection** nếu quyền domain thay đổi nhanh hơn và không có invalidation contract.

## 12. TTL dương phải bị giới hạn bởi `exp` và revoke SLA

Một policy cache positive minh họa:

\[
TTL_{\text{positive}} =
\min(
TTL_{\text{configured}},
TTL_{\text{AS allowed}},
T_{\text{exp}}-T_{\text{now}}-\delta,
W_{\text{revocation}}
)
\]

Ở đây:

- `TTL_configured`: trần cache của RS theo lớp dữ liệu, ví dụ 10 giây.
- `TTL_AS allowed`: giới hạn được AS/introspection endpoint cho phép (theo response directives/hợp đồng).
- `exp-now`: thời gian còn lại của token nếu `exp` có mặt.
- `δ`: safety margin cho clock skew/scheduling theo policy.
- `W_revocation`: giới hạn độ trễ quan sát revoke mà hệ thống có thể chấp nhận.

Nếu có `Cache-Control: no-store` hoặc caching không được AS cho phép, **không cache response/derived principal trái policy**. Nếu `exp` thiếu nhưng application profile yêu cầu expiration, **fail closed**; nếu hợp đồng AS khác cho phép positive cache không có `exp` thì phải có freshness/TTL contract riêng, không tự gán `exp=now+3600`.

### Ví dụ tính TTL

```text
Local TTL cap:                   20 s
AS permitted cap:               30 s
Token expires in:               15 s
Safety margin:                   2 s
Revocation freshness budget:    5 s

TTL = min(20,30,15-2,5) = 5 s
```

Với token chỉ còn **3 giây** thời hạn và safety margin 2 giây, giới hạn theo expiration còn 1 giây. Không được dùng cache TTL 20 giây chỉ vì định cấu hình `Caffeine.expireAfterWrite(20s)`.

### TTL nhỏ không tự bảo đảm revoke SLA

Nếu AS replicas đồng bộ revocation chậm 4 giây và RS cache TTL 5 giây, revoke có thể được nhìn thấy **muộn hơn 5 giây** tùy timeline và replica behavior. Phải tính **end-to-end revoke→deny** gồm:

```text
AS revoke commit
  + AS replica propagation
  + RS positive-cache freshness window
  + delayed in-flight introspection responses / invalidation races
  + downstream authorization/session caches
```

TTL là **một** tham số trong revocation SLA, không phải bằng chứng đủ.

## 13. Cache local và Redis: latency khác nhau thế nào?

| Mô hình | Hot-path overhead | Điểm mạnh | Rủi ro/đánh đổi |
|---|---|---|---|
| **Không cache** | Mỗi request có remote AS HTTP. | Fresh state; ít caching complexity. | AS load cao; p99 phụ thuộc mạng. |
| **In-memory per RS (Caffeine...)** | Lookup local thường rất nhanh. | Không thêm Redis network hop; đơn giản cho một node. | Cache phân mảnh theo replicas; mỗi node tự cold; memory constraints. |
| **Redis/shared cache** | Network + serialization + pool/queue. | Dùng chung across RS nodes theo policy; giảm cold misses. | Redis thành dependency; ACL/TTL/isolation; stale data/cross-tenant risk. |
| **Gateway-scoped cache** | Gateway hit tránh AS call ở Edge. | Giảm repeated auth tại ingress. | Downstream vẫn cần provenance/trust/authorization; gateway bypass risk. |
| **AS-side token-state cache** | RS vẫn gửi remote call, AS lookup nhanh hơn. | Giảm AS DB cost, không thay RS semantics. | RS→AS RTT không biến mất; AS replica/consistency issues. |

### Khi nào Redis có thể chậm hơn?

Với RS và AS cùng vùng mạng tốc độ cao, Redis network lookup có thể thêm vài ms nếu Redis cluster đang chậm, trong khi per-RS local cache chỉ mất microseconds theo benchmark giả định. Nhưng **không lấy số microseconds này làm cam kết**, phải đo.

### Cần đo thêm cache operation latency

```text
auth.cache.lookup.duration
auth.cache.hit.ratio
auth.cache.entry.size
auth.cache.evictions
auth.cache.write.errors
auth.cache.pool.acquire.wait
auth.cache.tenant.namespace
```

Các tên trên là **metric ví dụ do ứng dụng đặt**, không phải Spring/Micrometer metrics mặc định. Labels `tenant.namespace` cần bounded values, không chứa IDs có cardinality vô hạn.

## 14. Cache key đúng bảo mật mới thực sự giúp performance

Nếu RS cache principal bằng raw token:

```text
BAD cache key:
    "opa-secret-access-token-value"
```

Nó có thể lộ bearer credential qua Redis key dumps, trace/log hoặc dashboard. Ngoài ra, dùng key chỉ là token có nguy cơ dùng sai metadata cho AS/RS/audience khác.

### Khuyến nghị namespace

```text
HMAC-SHA256(
    internal_cache_key_secret,
    length_prefixed_encode(
        trusted_AS_id,
        issuer_id,
        tenant_policy_id,
        RS_introspection_client_id,
        expected_audience,
        validation_policy_version,
        raw_access_token
    )
)
```

**Không hash token bằng SHA-256 thuần rồi mặc định đủ** nếu threat model có rủi ro brute force token entropy thấp; HMAC còn giúp key lookup không công bố token digest có thể correlate trên nhiều hệ thống. **Không log key secret** và không đưa digest vào metric labels.

### Lợi ích performance

Namespace đúng giúp cache **hit hợp lệ** thay vì:

- Positive result từ issuer A bị RS B từ chối muộn;
- Negative result của AS A làm false denial ở tenant B;
- Metadata được xác minh bởi RS caller quyền cao bị dùng lại tại caller quyền thấp;
- Cache invalidation theo policy version làm vô hiệu chính xác vùng cần xóa.

**Một hit sai namespace không phải thành công tối ưu**: đó là potential authorization bug.

## 15. Negative cache: tiết kiệm QPS nhưng dễ tạo false denial

AS trả:

```json
{"active": false}
```

Một RS có thể cân nhắc negative cache ngắn để chống token guessing và repeated invalid requests, **chỉ nếu AS/policy cho phép**. Tuy nhiên:

- `active:false` có thể do token vừa phát chưa được AS replica đồng bộ;
- Có thể do RS caller thiếu quyền biết token;
- Có thể do revoke, expiry, unknown;
- Có thể khác nhau giữa issuers/RS identities.

### Không cache các lỗi sau thành `active:false`

```text
AS HTTP 401 (RS credentials wrong)
AS HTTP 429 (rate limited)
AS HTTP 503 / 504 (unavailable)
AS timeout / DNS / TLS failure
Malformed response or missing "active" Boolean
Local audience/tenant/owner authorization denial
```

**Dùng phân loại lỗi:** AS inactive khác dependency unavailable. Một AS outage bị ghi negative cache 60 giây có thể khiến user nhận 401 giả sau AS hồi phục, còn làm AS load tăng vì Client refresh/login storm.

### Token guessing làm tràn cache

Kẻ tấn công có thể gửi hàng triệu chuỗi token ngẫu nhiên không trùng nhau. Negative caching theo token trong trường hợp đó gần như **không có hit** nhưng tiêu RAM và HMAC/serialization. Đặt:

- Admission/rate limiting trước remote AS;
- Cache maximumSize/TTL;
- Per-client/tenant quota theo identity/trust đáng tin;
- Monitoring unique-token cardinality **không log raw token**;
- Không retry `active:false`.

## 16. Single-flight giảm request amplification trên cache miss

Giả sử cache vừa hết TTL cho một token được nhiều worker dùng đồng thời:

```text
At T=0:
    200 requests use token A
    no positive cache entry

Without coalescing:
    200 RS→AS POSTs for the same token/context

With single-flight:
    1 logical in-flight introspection for token A/context
    200 waiters reuse one verified result, then each authorizes its own request
```

### Những bất biến phải giữ

1. Coalesce theo **HMAC key chứa AS/issuer/RS/tenant/audience/policy context**.
2. Một kết quả AS `active:false` kết thúc group, không retry để “tìm active”.
3. Waiter có **deadline riêng** và có thể hủy chờ; leader lifecycle phải bounded.
4. Nếu AS timeout, **không tạo positive/negative fake result**.
5. Mỗi request vẫn kiểm **DPoP/mTLS sender proof, object authorization và client context** riêng.
6. In-flight entry phải được **evict/cleanup** cả khi exception/cancellation.
7. Không dùng một global lock cho mọi token làm toàn bộ RS xếp hàng.

### Benchmark cần làm

Đo cùng workload 200 requests/cùng token ở cache cold:

| Metric | Không single-flight | Có single-flight |
|---|---:|---:|
| AS HTTP calls | Có thể ~200 | Có thể ~1 |
| Per-request waiting | AS load / pool queue tăng | Waiters cùng chờ một leader |
| Security checks | 200 requests | Vẫn 200 request policies |
| Failure propagation | 200 errors tiềm năng | Một lỗi chung; tránh stampede retry |

**Các giá trị là trường hợp lý tưởng**, phụ thuộc distribution, thời gian đến requests, scale nhiều RS nodes và cache topology. Với nhiều instances, single-flight local **không coalesce giữa nodes**; đánh giá distributed coordination rất cẩn thận vì nó thêm complexity/dependency và có thể làm chậm hơn.

## 17. Connection reuse, TLS và HTTP pooling

Remote introspection latency thường tăng khi **mỗi request tạo TCP/TLS connection mới**:

```text
Cold connection:
    DNS resolution (when needed)
      + TCP connect
      + TLS handshake
      + HTTP write
      + AS work
      + HTTP read

Reused keep-alive connection:
    pool acquire
      + HTTP write
      + AS work
      + HTTP read
```

### Tối ưu an toàn

- Reuse HTTP client/connection pool thay vì tạo một instance mỗi `introspect(...)`.
- Enable keep-alive theo AS/load balancer contracts.
- Tune pool **max connections, per-route limits, max idle time, eviction, acquire timeout** từ số liệu thật.
- Dùng DNS TTL/service discovery hợp lý, tránh pin AS IP khi rolling update.
- Bảo đảm certificate/hostname validation và SNI đúng; **không tắt TLS vì thấy handshake chậm**.
- Nếu dùng mTLS RS→AS, tối ưu session reuse/certificate rotation lifecycle, không bỏ client authentication.

### Kết nối pool không giải quyết AS overload

Nếu AS xử lý tối đa 500 requests/s và RS gửi 5.000/s, tăng pool 100→2.000 có thể chỉ **đẩy queue sang AS** làm p99 xấu đi. Cần rate limit/backpressure, AS horizontal capacity, cache freshness được phép, không chỉ thêm sockets.

### Nhìn vào histogram

Đo riêng:

```text
introspection.http.pool_acquire_ms
introspection.http.connect_ms
introspection.http.tls_handshake_ms
introspection.http.time_to_first_byte_ms
introspection.http.read_body_ms
introspection.total_ms
```

Không phải HTTP client nào cũng tự xuất các span trên; dùng telemetry của transport/library hoặc bounded custom instrumentation. **Không log HTTP body chứa token** để lấy timing.

## 18. Timeout budget và deadline của authentication

Một request protected API **không thể chờ AS mãi**. Đặt:

- **Connection timeout:** giới hạn thiết lập TCP/TLS theo transport semantics.
- **Read/response timeout:** giới hạn chờ dữ liệu từ AS.
- **Pool acquisition timeout:** giới hạn chờ slot.
- **Total authentication deadline:** giới hạn toàn bộ operations, gồm queue/DNS/connect/TLS/read/retries/backoff.
- **Caller deadline:** giới hạn request do Gateway/Client cung cấp; RS phải dành thời gian còn lại cho business.

### Ví dụ budget minh họa

```text
Gateway request deadline:      1,500 ms
RS authn total budget:           350 ms
Per attempt HTTP cap:            250 ms
Optional retry backoff:          50 ms
Business processing reserve:    800 ms
Response/network margin:        350 ms
```

**Các budgets này là minh họa**, không nên sao chép máy móc. Một retry thứ hai cần `remainingDeadline` đủ cho backoff + HTTP call; nếu không, dừng và **fail closed**. Không cấu hình `3×250ms + 2×100ms` rồi tuyên bố total auth budget 350ms.

### Deadline thực sự phải được enforce

Một `RestTemplate` read timeout 250ms không tự kiểm:

- Bao lâu trước khi có connection từ pool;
- DNS resolve nếu bị chặn ngoài read timeout;
- Nhiều attempts cộng lại;
- Response body slow streaming có thể chặn mãi theo từng-read timeout;
- Thread scheduling/GC.

**Tổng deadline cần guard riêng** và HTTP adapter cancellation/timeout hợp lệ; đơn thuần đo `System.nanoTime()` sau khi call đã block không tạo hard deadline.

## 19. Retry: tăng availability hay khuếch đại tail latency?

Nếu AS trả transient 503, retry có thể thành công:

```text
Attempt 1:
    120ms -> AS 503
Backoff:
    80ms
Attempt 2:
    150ms -> active:true

Authentication latency ~350ms
```

**Đây là case minh họa**: retry tăng success ratio nhưng làm latency tăng hơn so với 120ms thất bại. Nếu AS đang quá tải, hàng nghìn RS cùng retry có thể **làm outage tệ hơn**.

### Không retry tất cả lỗi

| Kết quả | Retry introspection? | Lý do |
|---|---|---|
| HTTP 200 + `active:true` | Không. | Đã có AS decision. |
| HTTP 200 + `active:false` | Không. | AS đã quyết định inactive. |
| HTTP 401/403 của AS do RS credential | Không. | Auth/config error, cần sửa credential. |
| HTTP 400/malformed response | Không mặc định. | Protocol/config error, không phải transient thông thường. |
| HTTP 429, 502/503/504 | Có điều kiện, bounded. | Tham chiếu AS contract, deadline và `Retry-After`. |
| Network reset/timeout | Có điều kiện, bounded. | Lặp POST chỉ khi AS introspection contract cho phép. |
| TLS cert validation failure | Không bỏ verify/fallback host. | Rủi ro MITM/token leak. |
| Scope/audience/tenant denial | Không. | Local policy không được chữa bằng gọi AS nhiều lần. |

### Retry-After

`Retry-After` biểu thị **thời gian chờ tối thiểu** ở HTTP responses có header đó; có thể dạng số giây nguyên hoặc HTTP-date. Nếu AS nói chờ 2 giây mà request còn 300ms, **không retry** trong request này.

**Không gửi token sang issuer/AS khác để tăng “availability”** nếu không có trusted same-issuer failover contract; opaque string không chứng minh issuer và có nguy cơ exfiltration.

## 20. Circuit breaker, bulkhead và fail-closed khi AS chậm

Khi AS p99 vượt ngưỡng, RS cần bảo vệ capacity:

```mermaid
flowchart TD
    Q["Request + Bearer token"] --> C{"Fresh permitted cache hit?"}
    C -->|"yes"| AUTH["Validate exp/aud/scope/tenant/proof"]
    C -->|"no"| L["Rate limit / bulkhead / circuit"]
    L --> O{"Circuit closed and capacity?"}
    O -->|"yes"| AS["Bounded HTTP introspection"]
    O -->|"no"| DENY["Fail closed: dependency unavailable"]
    AS --> X{"AS decision"}
    X -->|"active=true"| AUTH
    X -->|"active=false"| INV["Reject token: invalid_token"]
    X -->|"timeout / 503 / protocol error"| DENY
    AUTH --> P{"Object authorization"}
    P -->|"allowed"| OK["Protected operation"]
    P -->|"denied"| DENY2["403 / privacy policy"]
```

### Circuit breaker là protection của dependency

Nếu circuit OPEN:

- **Không** tự tạo `OAuth2AuthenticatedPrincipal` cho raw token.
- Có thể dùng **verified positive cache** chỉ khi AS/policy cho phép và entry còn hạn theo `exp`/TTL/revoke SLA.
- Nếu không có fresh evidence: **fail closed** và trả dependency error theo API contract.
- Không coi AS `active:false` là transport failure làm breaker mở do attacker spam invalid tokens.

### Bulkhead/concurrency cap

Ví dụ RS giới hạn 80 in-flight introspection calls và 100 pending operations theo workload. Con số cần đo, không phải best practice cố định. Khi full, tiếp tục queue vô hạn có thể tiêu hết request threads và memory; nên **reject/backpressure sớm** theo policy và cảnh báo.

### SLO không chỉ là status 200

Một RS trả 401 cho mọi token khi AS down có thể “nhanh” nhưng **availability của protected business function vẫn bằng 0**. Đo đồng thời:

- Auth decision success ratio của valid users;
- Dependency failures;
- Authn p95/p99;
- HTTP 401 invalid-token rate (AS explicit inactive);
- Authorization 403 rate;
- Queue/bulkhead/circuit metrics.

**Không tối ưu latency bằng cách vô tình map AS outage thành `active:false`**: Client refresh storms có thể phát sinh, làm AS còn tệ hơn.

## 21. Chi phí của Authorization Server không chỉ là database lookup

AS xử lý một introspection call có thể thực hiện:

```text
Incoming TLS/HTTP
  -> authenticate RS caller (Basic/mTLS/private_key_jwt)
  -> authorize RS introspection permission
  -> identify token/token type
  -> query token state / expiry / revocation / grant status
  -> join/lookup scopes, subject, client, audience, tenant
  -> filter claims based on RS privilege
  -> serialize minimal introspection response
  -> network response
```

**Không tự giả định AS chỉ làm một truy vấn O(1)** vì opaque token lookup thường phụ thuộc storage/index/schema, crypto key handling, IAM policies và downstream identity stores.

### Những chi phí thường tạo tail

| AS stage | Dấu hiệu | Hướng điều tra |
|---|---|---|
| RS authentication mTLS/private-key JWT | CPU cao/TLS handshake chậm | Pool/session reuse, key validation cost, certificate chain; không bỏ auth. |
| Token-state DB lookup | DB p99 cao/slow query | Index phù hợp trên token lookup digest/identifier, query plan, connection pool. |
| Revocation/grant check | Cross-region replication lag | Consistency contract/region affinity; không bỏ revocation. |
| Authorization of introspection caller | Privilege service chậm | Least-privilege data model, cached policy nếu còn hiệu lực, đo cache freshness. |
| Serialize quá nhiều claims | JSON bytes/GC cao | Data minimization theo RFC 7662 và RS needs, tránh PII thừa. |
| Rate limiting/audit pipeline | Queue/backpressure | Nonblocking/queued audit theo policy, nhưng không làm mất security audit. |
| Cluster load balancing | Một replica p99 tệ | Per-instance metrics, load distribution, health checks. |

### Tối ưu payload nhưng giữ quyết định đúng

Ví dụ Orders RS chỉ cần:

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "sub": "orders-user-17",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "tenant_id": "acme",
  "exp": 2000000600
}
```

AS không cần trả email, địa chỉ, số điện thoại hoặc mọi tenant memberships cho API này. Giảm payload có thể cải thiện parsing/GC và **privacy**, nhưng phải giữ đủ claims cho policy. `active` là Boolean bắt buộc trong RFC 7662; các field khác do hợp đồng AS–RS quyết định.

## 22. Network topology và locality của AS

Latency `POST /introspect` phụ thuộc đường mạng:

```text
Option A: RS and AS in same zone/region
    short RTT, low network variation

Option B: RS in Asia; AS in a distant region
    higher RTT and p99, cross-region dependency

Option C: RS selects AS via approved regional failover
    requires identical issuer/token-state visibility and trust contract
```

### Đừng “tối ưu” bằng đổi endpoint tùy ý

Nếu RS gặp AS A timeout, **không** gửi raw token tới arbitrary AS B hoặc theo `X-Issuer` do Client cung cấp để đoán nơi trả `active:true`. Phải định tuyến theo **trusted issuer/tenant registry**; AS failover chỉ hợp lệ khi cùng trust domain/protocol contract, giữ đúng RS credentials và revocation consistency.

### Các chỉ số nên so giữa regions

- RTT theo RS instance/zone → AS endpoint;
- TLS handshake time, keep-alive reuse ratio;
- AS p50/p99 processing time (server-side metric);
- End-to-end client-observed latency;
- Cross-region timeout/packet loss;
- Revocation propagation lag;
- Availability của mỗi AS trust domain.

**Một AS cache replica gần RS có thể giảm RTT** nhưng nếu nó không nhìn thấy revoke trong SLA thì đó không phải tối ưu chấp nhận được.

## 23. Multi-tenant và nhiều Resource Server: fairness của latency

Một SaaS có thể có:

```text
Tenant Acme -> AS Acme, 20ms median
Tenant Globex -> AS Globex, 120ms median

Same Orders RS cluster, shared HTTP/worker pools
```

Nếu mọi tenant dùng chung 100 threads/pool, Globex chậm có thể chiếm tài nguyên khiến Acme cũng bị queue.

### Cô lập đúng workload

1. Per-AS / per-tenant concurrency cap hoặc weighted fairness theo threat model.
2. Per-AS connection pools và circuit breaker nếu topology cho phép.
3. Per-AS retry budget; không để 503 của Globex nhân tải Acme.
4. Timeout theo AS SLO nhưng không mở rộng token validity.
5. Cache namespace theo issuer/tenant/audience/RS caller.
6. Tenant disabled/suspended phải bị deny ngay theo registry, kể cả positive cache local còn dữ liệu cũ khi policy yêu cầu.

### Metrics cardinality

Đừng gắn raw `tenant_id` nếu có hàng triệu tenants vào mọi histogram; có thể tạo overload telemetry backend. Dùng:

```text
as_cluster = {acme-eu, globex-apac, shared-east}
service = {orders, payments, profile}
route_class = {read, write}
cache_outcome = {hit, miss, bypass}
```

Nếu cần per-customer SLO, dùng controlled tenant grouping/top-N analytics hoặc audit có quyền, không tạo metric label không giới hạn.

## 24. Scope, audience và quyền dữ liệu có latency nhưng không thể bỏ

Một request `active:true` có thể vẫn cần:

```text
Validate expected issuer
Validate audience includes api://orders
Validate tenant is assigned to resource
Map scope "orders:read" -> SCOPE_orders:read
Validate method/endpoint policy
Validate requested order belongs to subject/tenant
Verify DPoP/mTLS proof if required
```

### Tối ưu authorization đúng chỗ

- Parse `scope` một lần khi tạo principal nếu contract hợp lệ, không regex lặp vô ích ở mọi code path.
- Dùng exact audience set membership, không substring.
- Nếu principal có nhiều attributes, chỉ giữ những gì RS dùng.
- Dùng database query có `tenant_id` và `owner_sub` predicates với index phù hợp.
- Tránh N+1 policy calls khi có nhiều orders, nhưng đừng bỏ object-level authorization.
- Cache role/membership nếu có **policy invalidation/freshness contract**; không dùng TTL của access token để tự kết luận quyền domain không đổi.

### “Nhanh” nhưng sai

```text
BAD:
    active=true -> skip aud/tenant/owner -> query by order_id only

GOOD:
    active=true
      -> verify aud/scope/tenant/subject
      -> query WHERE order_id=:id
                AND tenant_id=:verifiedTenant
                AND owner_sub=:verifiedSubject
```

**Một endpoint trả 200 sau 5 ms nhưng lộ order của tenant khác là lỗi bảo mật, không phải chiến thắng performance.**

## 25. Spring Security Servlet: nơi đặt instrumentation

Spring Security opaque authentication thường có đường:

```text
BearerTokenAuthenticationFilter
  -> AuthenticationManager / ProviderManager
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> HTTP introspection request to AS
  -> OAuth2AuthenticatedPrincipal
  -> SecurityContextHolder
  -> HTTP + method authorization
```

### Các lớp measurement

| Điểm đo | Bao gồm | Không bao gồm |
|---|---|---|
| **HTTP server observation** | Request qua Servlet server theo cấu hình instrumentation. | Không tự tách AS latency/cache miss. |
| **Timing around `OpaqueTokenIntrospector`** | Toàn bộ delegate `introspect` call. | Có thể gồm cache/decorator nếu wrapper đặt ngoài; không tự phân biệt network. |
| **HTTP client metric** | AS `POST /introspect` attempts. | Không luôn gồm chờ cache/local policy. |
| **Cache meter** | Lookup/write/hit/miss/evictions. | Không đo business authorization. |
| **Business/database span** | Repository processing. | Không đo AS verification. |

**Thứ tự decorator ảnh hưởng metric semantics**:

```text
TimedIntrospector(CachedIntrospector(RemoteAS))
    -> timing includes cache hits and misses

CachedIntrospector(TimedIntrospector(RemoteAS))
    -> timing around AS only for cache misses
```

Hai cách đo đều có giá trị nhưng **không được đặt cùng một metric name** rồi so trực tiếp. Nếu tích hợp cả hai, đặt metric riêng `authn.introspection.logical.duration` và `authn.introspection.remote.duration`.

## 26. Java: đo `OpaqueTokenIntrospector` bằng Micrometer

Ví dụ một decorator đo **thời gian logical introspection delegate**. Nó không đo toàn bộ HTTP request và **không truy cập raw token** ngoài việc chuyển cho delegate:

```java
import java.util.Objects;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TimedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;

    public TimedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate, MeterRegistry registry) {
        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        long started = System.nanoTime();
        String outcome = "verified";
        try {
            return delegate.introspect(rawToken);
        }
        catch (BadOpaqueTokenException invalid) {
            outcome = "rejected";
            throw invalid;
        }
        catch (RuntimeException dependencyOrOther) {
            outcome = "error";
            throw dependencyOrOther;
        }
        finally {
            long duration = Math.max(0L,
                System.nanoTime() - started);

            Timer.builder("oauth.introspection.logical.duration")
                .description("Opaque-token introspection delegate duration")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry)
                .record(duration, TimeUnit.NANOSECONDS);
        }
    }
}
```

### Những lưu ý để đo đúng

1. `outcome=verified` chỉ nói delegate **trả principal**, không tự chứng minh API object authorization được phép.
2. `outcome=rejected` bao gồm những `BadOpaqueTokenException` bên trong delegate, có thể là **local audience/tenant denial**; không mặc định AS `active:false`.
3. `outcome=error` chưa tách AS timeout/5xx vs bug; muốn phân loại sâu cần typed transport classification, không catch mọi exception thành inactive.
4. `System.nanoTime()` dùng cho **elapsed duration**, không dùng để kiểm `exp` epoch seconds.
5. Timer có histogram/retention cost; cấu hình SLO buckets/export bằng Micrometer/Prometheus pipeline thực tế.
6. Không thêm `rawToken`, `sub`, email, token hash hoặc dynamic request ID vào metric tags.

### Wiring bean trong Spring Boot

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class TimedIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector introspector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
                String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
                String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
                String secret,
            MeterRegistry registry) {

        OpaqueTokenIntrospector remote =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(secret)
                .build();

        return new TimedOpaqueTokenIntrospector(remote, registry);
    }
}
```

**Yêu cầu phiên bản:** builder `SpringOpaqueTokenIntrospector.withIntrospectionUri` có từ Spring Security **6.5**; kiểm BOM đang dùng. Ví dụ cần Micrometer registry đã được cấu hình (ví dụ Actuator + registry exporter). Khi định nghĩa `OpaqueTokenIntrospector` bean thủ công, cần kiểm Spring Security thật sự dùng bean này thay vì chain override khác. Không tạo hai `@Bean OpaqueTokenIntrospector` cùng loại không qualifier rồi kỳ vọng auto-selection đúng.

## 27. Spring Boot configuration và HTTP timeouts

Baseline opaque Resource Server:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${INTROSPECTION_URI}
          client-id: ${INTROSPECTION_RS_CLIENT_ID}
          client-secret: ${INTROSPECTION_RS_CLIENT_SECRET}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

`/actuator/prometheus` nếu được expose cần **network/security controls**; không công khai các admin/metric endpoints tùy tiện. Một số version có actuator endpoint behavior khác; kiểm đúng Spring Boot BOM.

### Ví dụ cấu hình custom RestTemplate HTTP client ở Spring Security 6.x

Spring Security `SpringOpaqueTokenIntrospector(String, RestOperations)` nhận một HTTP client đã được cấu hình **client authentication** riêng. Với Spring Boot 3.x:

```java
import java.time.Duration;

import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.web.client.RestTemplate;

@Bean
OpaqueTokenIntrospector introspectorWithTimeouts(
    RestTemplateBuilder builder,
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
    @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String secret) {

    RestTemplate http = builder
        .basicAuthentication(clientId, secret)
        .setConnectTimeout(Duration.ofMillis(150))
        .setReadTimeout(Duration.ofMillis(300))
        .build();

    return new SpringOpaqueTokenIntrospector(uri, http);
}
```

**Điều cần kiểm:**

- `RestTemplateBuilder.basicAuthentication(...)` đặt Basic credential RS→AS cho introspection; không phải credential của OAuth Client gửi token.
- Method names và request factory timeout semantics thuộc **Spring Boot 3.x**; các version khác có API khác, đặc biệt khi dùng Spring Boot 4.
- `SpringOpaqueTokenIntrospector(uri, RestOperations)` yêu cầu HTTP client **tự thực hiện authentication** đối với AS.
- `setReadTimeout` không phải bảo đảm tổng deadline nếu DNS, pool wait, retries, body streaming.
- Mẫu `RestTemplate` đơn giản không tự cấu hình connection pooling hiện đại; production nên chọn request factory/HTTP client đã có pooling, mTLS/cert trust/timeout/metrics phù hợp và test cụ thể.

### Spring Security 7.1+ dùng `RestClientOpaqueTokenIntrospector`

Theo API Spring Security **7.1+**, có implementation `RestClientOpaqueTokenIntrospector` dùng `RestClient`. Không dùng class này cho 6.x nếu version không chứa nó. Có thể cấu hình HTTP client đã set Basic auth và timeouts:

```java
// Illustrative Spring Security 7.1+ and compatible Spring HTTP APIs.
SimpleClientHttpRequestFactory factory =
    new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(Duration.ofMillis(150));
factory.setReadTimeout(Duration.ofMillis(300));

RestClient http = RestClient.builder()
    .requestFactory(factory)
    .defaultHeaders(headers ->
        headers.setBasicAuth(rsClientId, rsClientSecret))
    .build();

OpaqueTokenIntrospector remote =
    new RestClientOpaqueTokenIntrospector(introspectionUri, http);
```

Imports tương ứng `org.springframework.http.client.SimpleClientHttpRequestFactory`, `org.springframework.web.client.RestClient` và `org.springframework.security.oauth2.server.resource.introspection.RestClientOpaqueTokenIntrospector`. Với Java 17/Spring Security 6.x, dùng sample tương thích 6.x phía trên.

**Không thêm retry tự động vào HTTP client dùng chung cho các POST nghiệp vụ**. Nếu AS retry cần thiết, giữ retry policy riêng với endpoint introspection, max attempts/deadline và typed error classification.

## 28. OpenTelemetry tracing: cách phân rã authn latency

Một trace minh họa (không phải thứ tự span bắt buộc của framework):

```text
http.server GET /api/orders/{id}         180ms
  security.authentication                 115ms
    cache.lookup                            2ms
    as.introspection                     110ms
      http.client POST /introspect       108ms
        network + AS processing          ...
    principal.mapping                      3ms
  security.authorization                   5ms
  orders.service                          40ms
    database.query                        27ms
  response.serialize+write                20ms
```

**Không đưa raw token vào span attributes**, headers, exception.message hoặc trace baggage. Dùng `as_cluster` alias đã allowlist và `auth.outcome` cardinality thấp.

### Correlation giữa Client, RS và AS

Tracing giúp phân biệt AS thực sự mất 80ms processing hay RS mất 80ms chờ pool/network. Nhưng khi propagate trace across OAuth AS boundary, phải tuân thủ **privacy/trust contract**: không gửi arbitrary Client-supplied trace baggage chứa PII/token sang AS.

### Xử lý sampling

- Full traces có thể tốn storage; dùng head/tail sampling phù hợp SLO.
- Tail sampling có thể giữ slow traces, nhưng **đừng chỉ đo phân vị từ traces đã sampling thiên lệch**.
- Latency percentiles cần histogram được thu từ **toàn bộ traffic** hoặc phép đo representative có trọng số, không chỉ vài traces chọn lọc.

## 29. Prometheus/Micrometer metrics và đọc đúng p95/p99

Nếu Micrometer histogram xuất một `oauth_introspection_logical_duration_seconds_bucket` theo cấu hình thực:

```promql
# Illustrative PromQL: p95 measured from histogram buckets.
histogram_quantile(
  0.95,
  sum by (le, outcome) (
    rate(oauth_introspection_logical_duration_seconds_bucket[5m])
  )
)
```

### Remote AS latency phải có metric riêng

```promql
# Illustrative metric name, not a Spring built-in promise.
histogram_quantile(
  0.99,
  sum by (le, as_cluster) (
    rate(oauth_introspection_remote_duration_seconds_bucket[5m])
  )
)
```

### Tỷ lệ cache hit

```promql
# If app exposes cache lookups with outcome=hit/miss.
sum(rate(oauth_introspection_cache_lookup_total{outcome="hit"}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookup_total[5m])),
  1
)
```

**PromQL trên dùng metric names minh họa**, không mặc định tồn tại. Trong Prometheus, tên cuối cùng phụ thuộc Micrometer naming conventions, registry/version và timer histogram config; xác nhận tên từ `/actuator/prometheus` của ứng dụng thực.

### Không dùng Summary percentiles để aggregate nhiều nodes

Nếu mỗi RS instance tự xuất p99 như một gauge/summary, **trung bình các p99** không cho p99 toàn cluster. Dùng **histogram buckets aggregate theo `le`** rồi `histogram_quantile`, có lưu ý bucket precision và traffic skew.

### Cảnh giác average che cache misses

Đặt dashboard side-by-side:

```text
API request p95/p99
Authentication logical p95/p99
Remote introspection p95/p99
Cache lookup hit rate
AS attempts and retry count
AS 429/503/timeout rate
RS HTTP client pool wait
Resource authorization p95/p99
AS error/revocation freshness
```

**Không đưa bất kỳ bearer credential hoặc HMAC key nào vào metrics**. Với distributed tracing, áp redaction cho HTTP `Authorization` và form `token` body.

## 30. Thiết kế benchmark: đừng đo sai workload

Một benchmark “gửi 10.000 requests dùng cùng access token” có thể chỉ đo **warm cache**. Traffic thật có thể có:

- 90% requests từ 1.000 tokens có reuse cao;
- 10% requests từ token dùng một lần;
- Burst login/token issuance tạo cold cache;
- Background jobs dùng service tokens;
- Aged tokens gần `exp` và cache invalidation;
- Attack traffic với token sai;
- AS timeout/503 theo region.

### Các nhóm workload nên tách

| Workload | Token reuse | Cần quan sát |
|---|---|---|
| **Baseline no-cache** | Bất kỳ. | Mỗi valid request gọi AS; AS capacity và RTT. |
| **Warm fixed-token** | Rất cao. | Local/Redis cache hit performance; **không đại diện toàn hệ thống**. |
| **Realistic token mix** | Theo production distribution đã anonymized. | Overall cache hit/miss, p95/p99, fairness. |
| **Cold-start burst** | Nhiều token mới. | Stampede, single-flight, pool queue, AS protection. |
| **Expiring-token wave** | TTL gần hết. | Synchronized cache eviction và refresh storms. |
| **Invalid-token flood** | Unique invalid tokens. | Rate limit, negative-cache bounded, circuit false positives. |
| **AS degraded** | 429/503/slow. | Deadline/retry/backoff/bulkhead, fail-closed response latency. |
| **Multi-tenant mix** | AS khác RTT/capacity. | Noisy-neighbor isolation. |

### Phân biệt closed-loop vs open-loop load generation

- **Closed-loop:** fixed number of virtual users; mỗi VU chờ response rồi mới gửi tiếp. Khi API chậm, actual arrival rate giảm, dễ che overload.
- **Open-loop/constant arrival rate:** cố duy trì RPS đầu vào, dễ phát hiện queue buildup/tail; nếu load generator không đủ capacity, kết quả vẫn sai.

Trong benchmark cần ghi **offered load, achieved RPS, dropped iterations và VU saturation**. Chỉ báo p99 mà không ghi số request thực không đủ.

## 31. Ví dụ k6 đo HTTP end-to-end với token test

Ví dụ JavaScript này dành cho **staging/test realm** đã cho phép load testing, không dùng access token người thật:

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    steady_requests: {
      executor: 'constant-arrival-rate',
      rate: 300,               // offered requests per second
      timeUnit: '1s',
      duration: '3m',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<200', 'p(99)<500'],
    http_req_failed: ['rate<0.01'],
  },
};

const baseUrl = __ENV.TARGET_BASE_URL;      // staging only
const token = __ENV.TEST_ACCESS_TOKEN;       // synthetic test credential

export default function () {
  if (!baseUrl || !token) {
    throw new Error('Missing staging URL or synthetic token');
  }

  const res = http.get(
    baseUrl + '/api/orders/42',
    {
      headers: { Authorization: 'Bearer ' + token },
      tags: { api_route: 'orders.read' },
      timeout: '2s',
    }
  );

  check(res, {
    'protected read succeeded': (r) => r.status === 200,
  });
}
```

### Vì sao ví dụ cần được giới hạn?

Đây là **benchmark happy path** với một token có khả năng reuse cao, **không phản ánh** cold token distribution. Nếu dùng đúng một token mà RS bật cache, AS load sẽ thấp hơn production thực; test cần thêm scenario **pool token giả có số lượng định trước**, không sinh token random nhưng chưa từng được AS cấp rồi kỳ vọng 200.

### Cách benchmark cache-miss

```text
Test AS issues synthetic tokens A1...A10000.
Configure AS to return active=true and correct scope/audience.
Load generator chooses token IDs by predefined distribution.
AS request journal counts introspection calls.
RS metrics measure cache hit/miss and authorization duration.
```

**Không cho load generator gửi credential test ra URL khác** hoặc in token trong stdout. Nếu test trong CI, lưu secrets ở secret store và redaction; WireMock/test AS tuyệt đối không dùng production client credentials.

### Ngưỡng không phải chứng minh security

`p(95)<200` chỉ là ngưỡng minh họa. Một API có thể đạt p95 nhưng vẫn sai về audience hoặc fail-open khi AS down. Các test HTTP status/AS authorization/expiry/revocation phải chạy độc lập.

### Kết quả đo cần ghi

```text
offered_rps=300
achieved_rps=<measured>
dropped_iterations=<measured>
http_p50_ms=<measured>
http_p95_ms=<measured>
http_p99_ms=<measured>
introspection_remote_p95_ms=<measured>
cache_hit_rate=<measured>
as_qps=<measured>
errors_401_403_503=<measured>
```

Không tự điền các giá trị đo bằng phép suy luận; công thức QPS chỉ là dự báo, còn benchmark phải ghi **metrics thực tế**.

## 32. JUnit và WireMock: đo AS delay đúng tầng

Một HTTP integration test có thể dùng **WireMock** giả AS, điều khiển delay và xác minh RS có gọi introspection:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

// Test fixture: WireMockServer as starts on a random local port.
as.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("""
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """).withFixedDelay(120)));

// Issue GET /api/orders/42 with synthetic Bearer via real HTTP.
// Assert HTTP 200, exactly one AS POST, correct RS credential.
as.verify(1, postRequestedFor(urlEqualTo("/introspect")));
```

**Đây là stub/verification fragment**, không phải một JUnit test hoàn chỉnh. Cần Spring Boot random-port app, WireMock dynamic port, Spring Resource Server configuration trỏ về AS giả, data fixture/authorization policy và HTTP client assertions.

### Test nên xác minh

1. Cache OFF: một valid Bearer request tạo **một** AS POST khi chưa có custom retry.
2. AS delay 120ms: measured authn logical duration phản ánh delay + overhead.
3. Cache ON/fresh hit: request sau có AS call count theo policy, không giả định 0 nếu cache bị bypass.
4. AS `active:false`: 401, không retry, không principal, không protected side effect.
5. AS 503/timeout: **fail closed**, không cache negative marker và latency bounded.
6. Một response đến chậm sau cache invalidation: không overwrite revoked state nếu có version/invalidation contract.
7. Response có `Cache-Control: no-store`: không lưu derived principal trái policy.

**Không dùng một `Thread.sleep(120)` trong unit tests** để xác nhận budget chính xác: OS scheduling/CI ảnh hưởng kết quả. Với fake clock/test ticker, dùng deterministic tests cho expiration/TTL; với real HTTP delay, đo với tolerance và không cố assert đúng từng millisecond.

## 33. Test caching và expiration bằng fake `Clock` / ticker

Thời hạn token và TTL là **hai clock semantics**:

| Đại lượng | Dùng clock nào? |
|---|---|
| `exp`, `nbf`, `iat` từ AS | **Wall clock UTC/Instant** đáng tin (epoch seconds). |
| Elapsed HTTP timeout/deadline | **Monotonic clock** (ví dụ `System.nanoTime()`). |
| In-memory TTL | Monotonic ticker hoặc cache library time source. |
| Revocation audit timestamp | Đồng hồ chuẩn của AS/RS; đối chiếu clock skew/consistency. |

### Unit policy example

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class PositiveTtlPolicy {
    private PositiveTtlPolicy() {}

    public static Duration allowedTtl(
            Instant expiresAt,
            Instant now,
            Duration localMaxTtl,
            Duration revocationBudget,
            Duration safetyMargin) {

        if (expiresAt == null
                || localMaxTtl == null
                || revocationBudget == null
                || safetyMargin == null) {
            return Duration.ZERO;
        }
        Duration untilExpiry =
            Duration.between(now, expiresAt).minus(safetyMargin);

        if (untilExpiry.isNegative() || untilExpiry.isZero()
                || localMaxTtl.isNegative() || localMaxTtl.isZero()
                || revocationBudget.isNegative() || revocationBudget.isZero()) {
            return Duration.ZERO;
        }
        return min(untilExpiry, min(localMaxTtl, revocationBudget));
    }

    private static Duration min(Duration a, Duration b) {
        return a.compareTo(b) <= 0 ? a : b;
    }
}
```

### JUnit boundary tests

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class PositiveTtlPolicyTest {

    @Test
    void ttlNeverExceedsExpirationOrRevokeBudget() {
        Instant now = Instant.parse("2030-01-01T00:00:00Z");
        Instant exp = now.plusSeconds(9);

        Duration ttl = PositiveTtlPolicy.allowedTtl(
            exp,
            now,
            Duration.ofSeconds(20),
            Duration.ofSeconds(5),
            Duration.ofSeconds(2));

        assertEquals(Duration.ofSeconds(5), ttl);
    }

    @Test
    void alreadyExpiredTokenCannotBeCachedAsPositive() {
        Instant now = Instant.parse("2030-01-01T00:00:00Z");

        Duration ttl = PositiveTtlPolicy.allowedTtl(
            now.minusSeconds(1),
            now,
            Duration.ofSeconds(20),
            Duration.ofSeconds(5),
            Duration.ofSeconds(2));

        assertEquals(Duration.ZERO, ttl);
    }
}
```

**Đây là thuật toán minh họa, chưa đọc AS `Cache-Control: no-store`, AS maximum age hay scope/issuer policy**; layer gọi phải enforce thêm các giới hạn đó. Với caching library có TTL dynamic per entry, test **đúng moment eviction**, không dùng `expireAfterAccess` reset vĩnh viễn.

### Type conversion

Spring `OAuth2AuthenticatedPrincipal` có thể trả `exp` đã được adapter chuyển kiểu thành `Instant`; một AS profile khác trả epoch seconds `Number`. Test đúng claim type cho Spring version thực; không cast `(Long)principal.getAttribute("exp")` mà không kiểm.

## 34. Khi AS chậm, điều gì xảy ra với thread pool của Servlet?

Với Servlet stack và blocking HTTP introspection:

```text
Incoming servlet worker
    -> waits for AS response
    -> thread remains occupied during remote blocking call
    -> cannot process another request on that thread
```

Giả sử **2.000 requests/s** cùng cần introspection và trung bình call mất **100ms** (không cache):

\[
L \approx 2000 \times 0.1 = 200
\]

Khoảng 200 concurrent authn operations **trung bình**; khi AS p99 800ms, bursts có thể khiến số threads/queued requests lớn hơn mức trung bình. Nếu Servlet max threads ≈200, hệ thống có thể bị head-of-line blocking trước cả business logic.

### Có nên tăng thread count lên 2.000?

Không tự động. Mỗi thread có stack/context switching và tiêu memory; nhiều threads chỉ làm AS nhận nhiều concurrent calls hơn, có thể tăng queueing và p99. Trước tiên:

1. Đo AS call p95/p99, in-flight/pool acquisition wait.
2. Xác nhận request arrival rate và token mix.
3. Xem xét local permitted caching/single-flight và AS capacity.
4. Đặt bulkhead/backpressure, deadline.
5. Cân nhắc async/non-blocking HTTP stack nếu toàn pipeline hỗ trợ và đội ngũ có khả năng vận hành.

**Chuyển sang WebFlux không tự làm AS nhanh hơn**. Nonblocking giúp tối ưu số threads đang chờ I/O, nhưng AS latency, invalidation và security policies không thay đổi. Với WebFlux phải dùng **ReactiveOpaqueTokenIntrospector** và reactive security APIs, không copy Servlet code.

## 35. Throughput tối đa và capacity planning

Đặt một bài toán sizing giả định:

```text
Peak API traffic:                 12,000 RPS
Protected bearer requests:        80% = 9,600 RPS
Positive cache hit rate:          95%
AS attempts per miss (average):   1.02
Average AS remote duration:       90ms
AS sustainable QPS budget:        800/s
```

Số AS attempts dự kiến:

\[
9600 \cdot (1-0.95) \cdot 1.02
=489.6\ \text{attempts/s}
\]

In-flight trung bình xấp xỉ:

\[
489.6 \times 0.09 =44.064
\]

Trong điều kiện **workload ổn định**, khoảng 490 calls/s và ~44 in-flight remote calls trung bình, dưới AS sustainable QPS budget 800/s.

### Nếu hit rate giảm xuống 85%

\[
9600 \cdot (1-0.85) \cdot 1.02
=1468.8\ \text{attempts/s}
\]

Vượt AS budget 800/s giả định, khiến throttling/queue/retry và p99 có thể tăng mạnh. **Giảm hit ratio chỉ 10 điểm phần trăm làm tải AS gấp ~3** trong ví dụ.

### Tránh ngộ nhận

- Hit rate 95% toàn cầu có thể che tenant A 99% nhưng tenant B 20%.
- AS QPS 490/s dưới capacity 800/s **không chứng minh p99 đạt SLO**.
- Little's Law trung bình không thay peak concurrence và burst headroom.
- Cache hit rate được phép chỉ tính với chính sách TTL đáp ứng security.
- Không dùng load test toàn token giả random rồi cố làm AS rate limit cao hơn để “đạt” target, nếu policy ngăn token guessing.

### Capacity plan phải có

```text
RPS peak / sustained
valid vs invalid bearer ratio
cache hit/miss distribution
unique token churn
AS calls per miss, retry multiplier
AS sustainable QPS per RS identity/tenant
AS latency p50/p95/p99, pool wait
RS concurrency/bulkhead/pool size
timeout/retry deadline and dependency error budget
revoke freshness SLA
```

## 36. Runbook: p99 authentication latency tăng đột biến

### Bước 1: xác định tầng chậm

```text
API p99 slow
  |
  +-- authn p99 slow?
  |       |
  |       +-- cache hit latency high -> cache pool/GC/lock?
  |       +-- cache miss rate high -> token churn/TTL/eviction?
  |       +-- remote AS p99 high -> network/AS DB/rate limit?
  |       +-- pool acquisition high -> RS saturation?
  |       +-- retries high -> AS transient failures?
  |       +-- circuit/bulkhead reject -> dependency overload?
  |
  +-- authn p99 normal?
          -> check authz DB, business downstream, response write/Gateway
```

**Đừng tối ưu AS nếu trace cho thấy phần chậm nằm ở DB object authorization**. Ngược lại, đừng thêm database indexes cho Orders khi 80% request latency đang nằm ở introspection HTTP pool.

### Bước 2: phân loại traffic

- Tăng legit user traffic, hay nhiều invalid/guessed tokens?
- Tỷ lệ **fresh unique tokens** tăng do Client refresh quá thường xuyên?
- Có deployment làm mất local cache ở mọi pods cùng lúc?
- AS/client secret rotation gây AS 401?
- AS 429/503 do quota chung nhiều RS?
- Có Gateway retry thêm sau khi RS introspection đã retry?
- Có multi-tenant vùng xa làm p99 toàn cluster tăng?

### Bước 3: kiểm security effects

- `active:false` có bị retry hoặc negative cache quá lâu không?
- Có AS HTTP timeout bị map `invalid_token` khiến Client refresh storm?
- Có cached positive entry quá `exp` hoặc revocation SLA?
- Circuit OPEN có tạo principal “last-known-good” đã stale?
- Có token/RS secret xuất hiện trong logs khi bật DEBUG?
- Có issuer fallback gửi token sang AS khác để “giảm timeout”?

**Nếu có một trong các dấu hiệu này, coi đó là rủi ro security, không chỉ performance.**

### Bước 4: các hành động an toàn

1. Giảm **duplicate retries** tại Gateway/HTTP client/RS.
2. Cấu hình bounded connect/read/pool-acquire và overall deadlines.
3. Tune keep-alive/pool từ số liệu, không chỉ tăng threads.
4. Kiểm AS indexes/DB pool/replica health, autoscaling và rate limits.
5. Bật single-flight hoặc điều chỉnh cache *trong freshness policy đã duyệt*.
6. Tránh đồng loạt expire cache bằng jittered cache refresh nếu AS contract cho phép, không kéo `exp`.
7. Cô lập noisy tenants/AS regions bằng bulkhead và fair quotas.
8. Đảm bảo fail closed và thông điệp dependency đúng khi AS down.
9. Dùng load test mix tương tự production để xác nhận p95/p99, AS QPS và revoke SLA sau chỉnh sửa.

### Bước 5: xác minh hồi phục

```text
authn p95/p99 back under measured SLO?
introspection AS p95/p99 normalized?
HTTP pool wait and circuit OPEN rate reduced?
AS attempts per logical call bounded?
cache hit/miss distribution stable?
expired/revoked tokens rejected within contract?
no new 401 refresh storm / credential leak?
```

## 37. SLO, error budget và phương pháp so sánh trước/sau

Một mục tiêu engineering ví dụ:

```text
Protected API:
    p95 total request latency <= 200ms
    p99 total request latency <= 500ms

Resource authentication:
    p95 authn latency <= 80ms
    dependency error ratio <= 0.2%

Security:
    revoke-to-deny <= 5s when revocation contract applies
    zero known fail-open cases
```

**Tất cả là mục tiêu ví dụ**, không phải SLO mặc định của OAuth, Spring Security hoặc một hệ thống cụ thể. Từng API/tenant có thể có mục tiêu khác và tradeoff khác.

### So sánh có kiểm soát

| Yếu tố | Baseline | Candidate |
|---|---|---|
| API RPS/traffic mix | Giữ cố định | Giữ cố định |
| Token reuse/expiry/revoke | Cùng fixture | Cùng fixture |
| AS region/availability | Cùng endpoint | Cùng endpoint |
| Cache hit ratio | Đo | Đo |
| p50/p95/p99 API latency | Đo | Đo |
| AS attempt QPS / retries | Đo | Đo |
| CPU/GC/memory/DB | Đo | Đo |
| Revocation freshness / no-store | Test | Test |
| Cross-tenant/issuer isolation | Test | Test |

### Đừng tuyên bố tăng hiệu năng từ một số

Một candidate giảm p50 từ 80ms xuống 10ms nhưng tăng p99 từ 300ms lên 900ms chưa chắc là cải tiến. Và giảm authn p99 nhờ **chấp nhận token sau revoke** hoàn toàn không chấp nhận được dù mọi latency metric đều đẹp.

**Ưu tiên xác minh: correctness/security invariant → under-load SLO → cost/capacity → rollout**. Không đảo thứ tự thành “latency trước, xác thực sau”.

## 38. Ma trận kiểm thử hiệu năng xác thực request

| ID | Kịch bản | Đo gì? | Bất biến bảo mật |
|---|---|---|---|
| **P01** | No-cache, AS khỏe. | Remote p95/p99, AS QPS. | Chỉ cho qua `active:true` đúng context. |
| **P02** | Warm local positive cache. | Hit latency, hit rate, AS call count. | TTL không vượt `exp`. |
| **P03** | Warm Redis cache. | Redis network/pool p95/p99. | ACL/no-store/tenant isolation. |
| **P04** | Cold cache sau rollout. | AS burst QPS, pool wait. | Không fail open khi AS queue. |
| **P05** | 200 requests cùng token/cache miss. | AS duplicate calls, single-flight efficiency. | Mỗi request vẫn kiểm owner/proof. |
| **P06** | 200 distinct valid tokens. | AS calls, latency distribution. | Không share principal sai token. |
| **P07** | 200 distinct invalid tokens. | Rate limit/negative cache admission. | Không retry AS inactive. |
| **P08** | Cache hit ratio từ 95% giảm 85%. | AS QPS, queue growth. | Không tự kéo dài TTL để chữa. |
| **P09** | AS delay response headers. | Read timeout/deadline. | Không cấp quyền khi chưa active. |
| **P10** | AS slow body streaming. | Total deadline, thread occupancy. | No fail-open. |
| **P11** | AS HTTP 503 → 200 active. | Attempts, backoff, total latency. | Scope/aud/exp vẫn kiểm. |
| **P12** | AS 503 liên tiếp. | Circuit/bulkhead, dependency errors. | Không principal giả. |
| **P13** | AS 429 `Retry-After` > deadline. | Calls, waiting time. | Dừng, không retry sớm. |
| **P14** | AS HTTP 401 do RS secret sai. | One call, alert latency. | Không gọi Client token expired. |
| **P15** | AS `active:false`. | One call, auth denial latency. | Không retry inactive. |
| **P16** | Positive cache TTL > `exp` (fault injection). | Unauthorized acceptance detector. | Test phải fail. |
| **P17** | Revocation xảy ra giữa hai cache hits. | Revoke→deny delay. | Không vượt freshness SLA. |
| **P18** | AS `Cache-Control: no-store`. | AS calls after repeated token. | Không cache trái directive. |
| **P19** | AS replicas lag issuance. | Negative cache false-denial window. | Không giữ inactive quá lâu. |
| **P20** | AS replicas lag revocation. | Stale active window. | Đo thực, có mitigation. |
| **P21** | RS HTTP client không reuse connection. | Connect/TLS share latency. | TLS validation vẫn bật. |
| **P22** | RS pool size quá nhỏ. | Acquire waits/p99. | Bounded queue, no fail-open. |
| **P23** | RS pool size quá lớn. | AS p99/429/concurrency. | Không làm AS quá tải. |
| **P24** | Same-issuer regional failover. | Latency during failover. | Exact issuer/credentials, state consistency. |
| **P25** | Wrong-issuer fallback trap. | Unexpected AS request count. | 0 token egress sang AS lạ. |
| **P26** | Tenant A noisy, B bình thường. | Per-tenant p99/fairness. | Không dùng chung quyền/cache tenant. |
| **P27** | Scope/owner DB query chậm. | Authz vs authn timing. | Không bỏ object-level policy. |
| **P28** | Token active nhưng sai audience. | Policy validation latency. | Deny dù AS active. |
| **P29** | DPoP-bound token, cache hit. | Sender proof CPU latency. | Per-request proof/replay verification. |
| **P30** | mTLS-bound token. | TLS/cert validation latency. | Không downgrade thành Bearer. |
| **P31** | Gateway + RS cùng retry. | AS request amplification. | Total attempts bounded. |
| **P32** | Load generator closed-loop vs arrival-rate. | Offered/achieved RPS, dropped iterations. | Không mất negative tests. |
| **P33** | Trace sampling thay đổi. | Histogram vs sampled traces. | Không log credential/PII. |
| **P34** | AS outage, cache expired. | Time-to-fail/availability. | Fail closed. |
| **P35** | Cache Redis unavailable. | Fallback AS load. | Không dùng stale principal trái policy. |
| **P36** | Client refresh storm. | New token churn, AS workload. | Không lạm dụng refresh token. |
| **P37** | Unknown route/Bearer absent. | Auth filter overhead, AS calls. | 0 introspection nếu không có token. |
| **P38** | 1% TLS handshake failures. | Authn dependency error p99. | Không tắt TLS validation. |
| **P39** | Service-to-service chain dài. | Number AS calls, critical path. | Downstream audience đúng. |
| **P40** | Canary cache/timeout change. | p95/p99 vs baseline + revoke SLA. | Rollback nếu security invariant fail. |

### Chọn test CI và load-test suite

**Unit/deterministic CI:** P14–P18, P25, P28–P30, P37.  
**HTTP integration:** P01–P05, P09–P13, P19–P22, P34–P35.  
**Staging/load/chaos:** P04–P08, P20–P24, P26–P27, P31–P33, P36, P38–P40.

Việc phân nhóm chỉ là gợi ý. Nếu sản phẩm nhạy cảm với immediate revocation, những tests revoke→deny phải chạy **thường xuyên hơn**, không đợi weekly chaos.

## 39. Anti-pattern khi tối ưu latency xác thực

| Anti-pattern | Tại sao có thể “nhanh nhưng sai” | Cách thay thế |
|---|---|---|
| **AS timeout → tạm cho token qua**. | Fail-open authentication, attacker có thể khai thác outage. | Fail closed; chỉ dùng verified cache entry còn hạn theo contract. |
| **Cache `active:true` vô hạn**. | Token revoked/expired vẫn được chấp nhận. | Absolute TTL bounded bởi `exp`, AS directives và revoke SLA. |
| **Dùng `expireAfterAccess` làm duy nhất giới hạn**. | Requests liên tục kéo dài auth cache vượt validity. | Expiry theo absolute deadline/ticker không reset quyền. |
| **Bỏ qua `Cache-Control: no-store`**. | Trái AS privacy/freshness policy. | Không cache response/derived principal bị cấm lưu. |
| **Tăng TTL để đạt 99.9% hit bất kể SLA**. | Revoked token có cửa sổ dùng lại dài. | Ưu tiên revoke freshness, rồi optimize local/network paths. |
| **Cache `active:false` 10 phút không phân loại**. | AS replica lag/permission gây false denial kéo dài. | Negative caching rất ngắn/zero theo contract. |
| **Cache AS 503 thành inactive**. | User hợp lệ bị 401 sau AS hồi phục, refresh storm. | Tách AS dependency error khỏi token decision. |
| **Cache key chỉ `sub`/tenant**. | Hai tokens khác scope/issuer/RS bị dùng chung principal. | Namespace theo trusted AS/RS/audience/token/policy; HMAC token lookup. |
| **Key Redis là raw bearer token**. | Credential leak từ cache dumps/telemetry. | Keyed HMAC, ACL/TLS, TTL và no token logging. |
| **Tăng pool size vô hạn**. | Thêm AS concurrency overload, p99 tệ hơn. | Little's Law + capacity headroom, bulkhead/queue bounds. |
| **Tạo HTTP client mới mỗi request**. | Kết nối/TLS lặp, GC tăng. | Reuse pooled client với eviction/trust. |
| **Tắt TLS cert validation**. | MITM và raw token/RS secret exfiltration. | Keep TLS verification; tune reuse/AS proximity. |
| **Giữ Basic RS secret chung mọi tenants**. | Lẫn trust/privileges, blast radius rộng. | Per-AS/RS credential theo hợp đồng, secret rotation. |
| **Thử AS khác khi AS hiện tại chậm**. | Token fishing, leaked bearer tokens. | Trusted same-issuer failover hoặc fail closed. |
| **Retry mọi exception từ introspector**. | Retry `active:false`/audience denial, tăng AS load. | Typed transport errors, bounded retryable set. |
| **Per-attempt timeout thay cho total deadline**. | Nhiều attempts/backoff làm vượt API SLO. | Overall authn budget, cap từng attempt. |
| **Bỏ scope/audience/owner checks**. | Credential active nhưng sai API/tenant vẫn đọc data. | Authn và AuthZ là hai lớp độc lập. |
| **Chạy protected DB work trước khi authn kết thúc**. | Side effects có thể xảy ra khi token invalid. | Authentication/authorization trước business side effects. |
| **Coi một metric p50 là đủ**. | p99 cache miss và AS outages bị che. | p50/p95/p99 theo hit/miss/AS/route. |
| **Cộng p99 các services để dự báo p99 toàn API**. | Phân vị không có tính cộng như số đo cùng trace. | Đo end-to-end samples/histograms và traces per request. |
| **Trung bình p99 của các RS nodes**. | Sai phân vị toàn fleet. | Aggregate histogram buckets, xác nhận traffic weights. |
| **Đo bằng một token cache-warm rồi suy ra production**. | Che unique-token churn/AS peak. | Benchmark realistic token distribution/cold starts. |
| **Chỉ dùng closed-loop load test**. | RPS giảm khi API chậm, che overload. | Có constant arrival rate, ghi offered/achieved/drops. |
| **Thêm token ID/`sub` vào metrics labels**. | PII leakage, cardinality explosion. | Bounded safe labels, audit riêng có retention. |
| **Không test revoked token sau cache optimization**. | SLO đẹp nhưng quyền bị kéo dài. | Revoke→deny test và release gate. |
| **Thay toàn bộ Servlet bằng reactive để hết latency**. | AS vẫn chậm, chỉ đổi model concurrency. | Đo bottleneck, chọn stack theo workload/team capacity. |
| **Bỏ auth ở backend vì Gateway đã kiểm**. | Gateway bypass, forged headers, wrong audience. | Trusted assertions/mTLS, backend resource policy. |
| **DPoP proof chỉ kiểm ở cache miss**. | Cache hit bỏ per-request key possession/replay. | Verify sender proof trên mỗi HTTP request. |
| **Không phân biệt AS 401 và API 401**. | RS secret sai bị hiểu user expired. | Error taxonomy/operational alert, không biến thành invalid token cache. |

### Một ví dụ tradeoff không nên chấp nhận

```text
Before:
    p95 API latency = 150ms
    revocation observed within 3s

After cache TTL changed to 5 minutes:
    p95 API latency = 25ms
    revoked token may be accepted for up to minutes

Business requirement:
    revoke-to-deny must be <= 5s

Decision:
    REJECT candidate optimization despite faster p95.
```

Các số trên là **tình huống minh họa**, không khẳng định AS hay Redis thật sẽ có kết quả đó. **Security correctness là hard constraint**, performance là mục tiêu tối ưu bên trong constraint ấy.

## 40. Checklist production và câu hỏi tự kiểm tra

### Checklist trước khi tối ưu latency

1. **Định nghĩa rõ SLO:** endpoint, vùng đo Client/Gateway/RS, p50/p95/p99 và authn budget; không cộng p99 tùy ý.
2. **Đo đường thật:** Bearer parse → introspection/cache → principal mapping → scope/issuer/audience/tenant/owner → business response.
3. **Tách cache hit và miss metrics**; phân biệt logical introspection vs remote AS HTTP attempts.
4. **Ghi nhận AS QPS** và số attempts per cache miss; đo open-loop offered load, achieved RPS, dropped iterations.
5. **Dùng Little's Law đúng boundary** để ước lượng in-flight/queue; không sizing pool từ average đơn lẻ.
6. **Lập security freshness contract:** AS active/inactive semantics, `exp`, revocation SLA, `Cache-Control: no-store`.
7. **Bound positive TTL** theo `exp` và AS permission; không để sliding cache gia hạn quyền.
8. **Chỉ negative-cache strict inactive** khi hợp đồng cho phép; không cache dependency 401/429/503/timeout.
9. **Cấu hình trusted cache key** theo issuer/AS/tenant/audience/RS identity/policy và token HMAC; không lộ bearer token trong keys/logs.
10. **Bảo vệ trước token guessing**: rate limiting, quota/maximumSize và no retry `active:false`.
11. **Cân nhắc single-flight** để tránh cache stampede, nhưng giữ per-request object authorization và DPoP/mTLS proof.
12. **Reuse HTTP connections**, bật TLS/hostname verification, đo connect/TLS/pool acquisition/read breakdown.
13. **Dùng overall deadline hữu hạn**, không chỉ connect/read timeout từng attempt; kiểm cancellation.
14. **Retry có điều kiện và bounded** theo AS contract với backoff/jitter/Retry-After, không retry terminal token decisions.
15. **Có bulkhead/circuit/rate limit** để giữ RS/AS availability mà không fail-open.
16. **Tách multi-AS/multi-tenant dependencies**, tránh một AS noisy làm toàn cluster RS queue, không token fishing.
17. **Tối ưu AS token-store lookup** bằng indexes/replica consistency/data minimization; không bỏ RS caller permissions.
18. **Không giảm authorization**: `active:true` vẫn phải kiểm aud/scope/exp/issuer/tenant/owner và sender proof.
19. **Thiết lập Micrometer/OpenTelemetry telemetry** với safe bounded labels, không chứa tokens/subjects/secrets.
20. **Benchmark realistic workloads**: token reuse mix, cold starts, unique invalid tokens, AS degraded, region diversity.
21. **Kiểm revocation end-to-end** với cache, AS replicas, Gateway/Redis và downstream RS; không chỉ đo TTL local.
22. **Test 401/403/503 semantics**: AS outage không tự bị coi là token expired, fail closed đúng policy.
23. **Canary/rollback** theo cả latency/SLO và security invariants, không đợi production incident mới phát hiện cache stale.
24. **Ghi lại các giới hạn còn thiếu**: DNS/TLS handshake per-attempt metrics, AS server-side latency, consistency lag hoặc Client refresh behavior nếu chưa có telemetry.

### Câu hỏi ôn tập

**1. Vì sao opaque token authentication có thể tăng latency request?**  
Vì RS thường phải gọi AS introspection qua mạng trước khi có quyết định token active, trừ khi có một kết quả cache còn hạn được policy cho phép. Chi phí thêm gồm network RTT, HTTP client queue/TLS, AS lookup và parse metadata.

**2. Latency authentication có phải toàn bộ API latency không?**  
Không. API còn Gateway, authorization, database, business, serialization và mạng tới Client. Cần đo từng span và tổng request thực.

**3. Có thể tính p99 tổng bằng cộng p99 cache + p99 AS + p99 DB không?**  
Không có đẳng thức đó nói chung. Phân vị của tổng phụ thuộc joint distribution/correlation. Đo whole-request histogram hoặc traces per request.

**4. Hit rate 95% nghĩa là p99 luôn nhanh?**  
Không. Trong một mixture, 5% cache miss có thể quyết định p99, nhất là khi AS chậm hoặc AS bị rate-limit. Đo p99 của từng nhóm và toàn API.

**5. Với 8.000 RPS và hit rate 90%, AS phải nhận khoảng bao nhiêu calls/s?**  
Theo giả định mọi protected request đều cần token và mỗi miss một call: **800 calls/s**, trước retries/coalescing và các hiệu ứng topology.

**6. Little's Law có ích gì khi sizing AS connection pool?**  
Ước lượng số operations trung bình đang tồn tại bằng throughput × elapsed duration, giúp nhận diện nguy cơ pool queueing khi latency AS tăng. Nó không tự quyết định pool size tối ưu.

**7. Vì sao không tăng cache TTL tùy ý để đạt p95 thấp?**  
Vì một token đã revoked có thể vẫn được RS chấp nhận đến khi cache hết hạn, vi phạm revocation freshness SLA. RFC 7662 yêu cầu cân nhắc tradeoff, và không cache vượt `exp` khi metadata có field đó.

**8. `Cache-Control: no-store` ảnh hưởng thế nào?**  
Không được lưu response/derived principal trái directive/hợp đồng AS, dù điều đó làm cache hit rate thấp hơn.

**9. AS HTTP 503 có được cache như `active:false` không?**  
Không. 503 là dependency failure, không phải AS decision về token. Negative-cache như inactive sẽ gây false denial và Client refresh storm.

**10. Single-flight làm giảm latency hay chỉ giảm AS QPS?**  
Chủ yếu giảm duplicate AS calls và queue pressure trên cache miss đồng thời, nhờ đó có thể giảm p99. Waiters vẫn phải chờ kết quả leader và thực hiện per-request authorization, nên không bảo đảm mọi request nhanh hơn.

**11. Vì sao tăng HTTP pool size có thể làm p99 AS xấu đi?**  
Nếu AS đã gần capacity, tăng pool đẩy nhiều concurrent calls đến AS hơn, tăng queue/throttling. Cần bulkhead/backpressure và sizing theo AS SLO.

**12. Nếu AS down, có được dùng “last known good principal” đã hết TTL để giữ availability?**  
Không, trừ khi có **security-approved contract riêng** thật sự cho phép sự gia hạn freshness đó; mặc định không dùng stale positive. Khi thiếu bằng chứng còn hiệu lực, fail closed.

**13. Timeout 300ms cho mỗi AS call có bảo đảm authn không quá 300ms không?**  
Không nếu có connection pool wait, DNS/TLS, retries/backoff hoặc body stream. Cần overall authn deadline và HTTP client enforcement.

**14. Spring `OpaqueTokenIntrospector` có tự tạo cache và retry tối ưu không?**  
Không được giả định. Spring Security cung cấp verification pipeline, còn custom cache/retry/timeouts/metrics phụ thuộc cấu hình, implementation/version và policy AS. Cần kiểm wiring và test AS call count.

**15. Có thể bỏ audience/owner validation để giảm 3–5ms không?**  
Không. Token active không đồng nghĩa có quyền với API/object cụ thể. Tối ưu lookup/index/precomputed policy nhưng giữ security invariants.

**16. So opaque token với JWT thế nào để công bằng?**  
Dùng cùng request workload, cache/warm state, key/issuer setup, authorization policy, revocation requirement và tài nguyên. Đo user-visible latency cùng freshness/availability, không chỉ CPU signature verification hoặc AS RTT.

**17. Tại sao không gắn `sub`, token digest hoặc tenant ID không giới hạn vào Prometheus labels?**  
Vì rò PII/credential correlation và tạo cardinality explosion, làm telemetry chậm hoặc mất ổn định. Dùng bounded safe labels; dữ liệu audit cần kho có quyền/retention riêng.

**18. Khi authn p99 tăng, bước điều tra đầu tiên là gì?**  
Phân tách cache hit/miss, remote AS p99, pool acquire wait, retries, AS errors và authorization DB latency. Dựa trên traces/metrics để tìm stage chậm, không đoán từ một con số API p99.

**19. Vì sao nên test cả AS outage và revoke sau tối ưu caching?**  
Vì một optimization có thể đạt latency SLO bằng cách vô tình nhận token khi thiếu AS response hoặc dùng cached principal quá hạn. Tests phải chứng minh fail-closed và revoke-to-deny freshness.

**20. Chỉ số quyết định thay đổi hiệu năng có thành công là gì?**  
Không chỉ p95/p99. Cần cả throughput/AS QPS/in-flight, error classification, cache freshness, revocation SLA, authorization correctness, zero token leakage và không có fail-open.

**Ghi nhớ cốt lõi:** **Latency xác thực request với opaque token là chi phí của một quyết định bảo mật thường phụ thuộc Authorization Server từ xa**. Hãy đo đúng critical path và p95/p99; dùng cache **chỉ trong thời hạn/permission cho phép**, single-flight/pooling để giảm duplicate network work, deadline và backpressure để bảo vệ capacity, đồng thời giữ **active, expiration, revocation, audience, scope, tenant và object-level authorization**. Một tối ưu performance chỉ thực sự đạt khi **request nhanh hơn mà mức bảo vệ token không suy giảm**.

### Tài liệu tham khảo chính thức

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection (đặc biệt Section 4: Security Considerations)](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics (timeouts, Retry-After)](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security — SpringOpaqueTokenIntrospector API (builder từ 6.5)](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security — RestClientOpaqueTokenIntrospector API (từ 7.1)](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/RestClientOpaqueTokenIntrospector.html)
- [Spring Security — Resource Server Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile)
- [OpenTelemetry — Distributed Tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
- [Grafana k6 — Constant Arrival Rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/)




