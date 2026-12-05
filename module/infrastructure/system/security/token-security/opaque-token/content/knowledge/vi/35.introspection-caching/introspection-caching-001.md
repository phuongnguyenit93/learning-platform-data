# Vì sao cần cache

## 1. Vấn đề cốt lõi: xác minh opaque token có thể cần một lượt gọi mạng

Trong OAuth 2.0, **opaque access token** là chuỗi mà Resource Server (RS) không cần — và thường không thể — tự giải mã để biết token còn hạn, đã bị thu hồi, dành cho API nào hoặc được cấp scope nào. Để xác minh, RS thường gọi **Authorization Server (AS)** qua endpoint **token introspection** theo **RFC 7662**.

Một request điển hình:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
~~~

Ở phía sau, RS gửi đến AS bằng danh tính của chính RS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <authenticated-rs-client-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

AS có thể trả:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Nếu **mỗi request** đều lặp lại lời hỏi này, hiệu năng và khả dụng của Orders API bắt đầu phụ thuộc chặt vào round-trip RS → AS. Một trang web có thể tải hàng chục API calls trong vài giây; nhiều calls cùng mang **một access token**. Hỏi AS nhiều lần cho cùng token trong một khoảng thời gian rất ngắn thường tạo chi phí lặp lại.

**Introspection cache** lưu một **kết quả xác minh đã được chấp nhận và có thời hạn**, để RS dùng lại trong giới hạn chính sách thay vì gửi mọi request đến AS. Mục tiêu không phải làm token có hiệu lực lâu hơn, mà là giảm công việc xác minh **được lặp lại** với một ranh giới an toàn đã thống nhất.

Đây là bài **Vì sao cần cache** thuộc chương **Introspection caching** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`: học opaque token khác JWT, cách RS introspect, scope/audience/expiration/revocation, cache và khả năng chịu lỗi để thiết kế xác thực token an toàn.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **introspection mỗi request** tạo chi phí network, tải AS và tail latency.
2. Tính sơ bộ số lượt introspection được giảm bởi cache hit ratio mà **không nhầm** với tỷ lệ request thành công.
3. Phân biệt **caching quyết định xác minh** với cache HTTP/business data và cache JWT/JWKS.
4. Mô tả **đánh đổi hiệu năng ↔ độ mới trạng thái token ↔ nguy cơ token revoked còn được chấp nhận**.
5. Thiết kế positive TTL không vượt `exp`, cache key có issuer/RS caller/audience context và negative caching thận trọng.
6. Giải thích cache stampede, single-flight, local versus shared cache, outage và fail-closed.
7. Đánh giá khi nào **không được cache**, cần giảm TTL hoặc invalidation thời gian gần thực.
8. Đọc ví dụ Spring `OpaqueTokenIntrospector` caching decorator, test matrix và checklist production.

## 2. Không cache và có cache: hai luồng xử lý

### 2.1. Không cache

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/1 + Bearer T1
    RS->>AS: POST /introspect token=T1
    AS-->>RS: active=true + metadata
    RS-->>C: Response sau scope/ACL
    C->>RS: GET /orders/2 + Bearer T1
    RS->>AS: POST /introspect token=T1
    AS-->>RS: active=true + metadata
    RS-->>C: Response sau scope/ACL
    C->>RS: GET /orders/3 + Bearer T1
    RS->>AS: POST /introspect token=T1
    AS-->>RS: active=true + metadata
    RS-->>C: Response sau scope/ACL
~~~

Với ba requests cùng token, có thể có **ba introspection network calls**, dù quyền và trạng thái chưa hề thay đổi. Khi 10.000 clients có hành vi tương tự, AS phải xử lý lượng tra cứu rất lớn.

### 2.2. Cache kết quả đã xác minh

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant K as Bounded Introspection Cache
    participant AS as Authorization Server
    C->>RS: GET /orders/1 + Bearer T1
    RS->>K: Lookup fingerprint(T1), trusted context
    K-->>RS: MISS
    RS->>AS: Authenticated introspection T1
    AS-->>RS: active=true + verified metadata
    RS->>K: Store positive decision with hard TTL
    RS-->>C: Response sau scope/ACL
    C->>RS: GET /orders/2 + Bearer T1
    RS->>K: Same key, before hard expiry
    K-->>RS: HIT (validated principal)
    RS-->>C: Response sau scope/ACL
    C->>RS: GET /orders/3 + Bearer T1
    RS->>K: Same key, before hard expiry
    K-->>RS: HIT
    RS-->>C: Response sau scope/ACL
~~~

Sau **một miss**, các **hit** có thể tránh round-trip AS. Tuy nhiên RS vẫn phải kiểm tra quyền request/record, các điều kiện sender binding khi bắt buộc và các giới hạn chính sách không được cache hóa tùy tiện.

### 2.3. Cache tiết kiệm bước nào, không tiết kiệm bước nào?

| Bước | Có thể tránh bằng introspection cache? | Vì sao |
| --- | --- | --- |
| Trích token từ `Authorization` | Không | Mỗi request cần phân tích credential |
| Gọi HTTPS tới AS cho cùng token | **Có trên cache HIT** | Đã có decision hợp lệ trong hạn |
| Lookup token state/metadata tại AS | **Có trên cache HIT** | Giảm tải AS |
| Kiểm tra hard TTL, issuer/audience/context | **Không được bỏ** | Tránh dữ liệu quá hạn hoặc sai RS |
| Verify DPoP proof hoặc mTLS client cert per request | **Không** | Proof/certificate binding gắn với từng request |
| Kiểm tra `SCOPE_orders.read` | Vẫn cần | Mỗi endpoint yêu cầu quyền khác nhau |
| Kiểm tra order thuộc tenant/user nào | Vẫn cần | Dữ liệu/ACL thay đổi theo resource |
| Ghi audit hợp lệ và dọn SecurityContext | Vẫn cần | Không bị cache loại bỏ |

**Không cache “allow=true cho mọi request của user-42”**. Một token active có thể đủ scope đọc nhưng không đủ scope ghi; có quyền đọc order 1 không đồng nghĩa có quyền đọc order 2.

## 3. Lợi ích thứ nhất: giảm số lượt HTTP tới AS

Nếu cache hit ratio là `H` và tốc độ yêu cầu đến RS là `R` requests/giây, số introspection calls kỳ vọng ở mô hình đơn giản gần bằng:

\[
Q_{\mathrm{AS}} \approx R \times (1-H)
\]

Đây là **mô hình lý tưởng hóa**: bỏ qua expiry bursts, retries, multi-region cache isolation, prefetch, negative traffic và những requests không cần authentication.

### 3.1. Ví dụ 5.000 requests/giây

| Hit ratio H | AS introspection calls/giây (ước tính) | Giảm so với không cache |
| ---: | ---: | ---: |
| 0% | 5.000 | 0% |
| 25% | 3.750 | 25% |
| 50% | 2.500 | 50% |
| 80% | 1.000 | 80% |
| 90% | 500 | 90% |
| 95% | 250 | 95% |
| 99% | 50 | 99% |

Nếu mỗi introspection call cần AS thực hiện tra cứu token state và trả metadata, giảm từ 5.000 xuống 500 calls/giây có thể rất đáng kể đối với hệ thống AS dùng database, cryptographic checks, network hop hoặc policy service.

**Không suy ra** toàn hệ thống tăng throughput đúng 10 lần: API còn tốn controller, database, ACL, serialization, TLS, logging và những dependency khác. Đây là **mức giảm AS introspection calls**, không phải benchmark tốc độ toàn API.

### 3.2. Vì sao request count không giống unique token count?

Một ví dụ:

~~~text
1000 active users, mỗi user có 1 token.
Mỗi user gọi 6 API requests trong 10 giây.

No cache:
    khoảng 6000 calls introspection.

Cache TTL 10 giây, requests phân bổ thuận lợi và cache đủ lớn:
    khoảng 1000 calls introspection.
~~~

Cache chủ yếu có ích khi **một token được sử dụng lặp lại trong cửa sổ TTL**. Với hệ thống mà mỗi token được dùng đúng một lần (one-shot token), hit ratio có thể thấp dù cache rất lớn.

### 3.3. Hit ratio phải đo theo traffic thật

Không lấy số token active rồi mặc định tính được cache hit ratio. Các yếu tố ảnh hưởng:

- Token dùng nhiều lần hay một lần.
- TTL ngắn hay dài.
- Request phân phối qua bao nhiêu pods/regions.
- Load balancer có sticky routing hay random.
- Cache local hay shared.
- Token rotation/refresh có tạo nhiều token mới không.
- Tỷ lệ invalid/random tokens do attacker gửi.
- Cache eviction do bộ nhớ hạn chế.

Một cache 99% hit trong benchmark một token không chứng minh 99% hit dưới traffic nhiều users/tenants và token churn.

## 4. Lợi ích thứ hai: giảm latency trung bình và tail latency

Một HTTP introspection miss thường có các chi phí:

1. Chờ connection pool, DNS hoặc TLS handshake nếu chưa reuse connection.
2. Network RTT từ RS đến AS.
3. AS xác thực introspection caller, kiểm policy và lookup token.
4. AS xử lý status/revocation/metadata và gửi JSON.
5. RS parse response, tạo principal, ánh xạ scope/authorities.

Cache hit thường chỉ cần hash/key lookup và kiểm tra expiry trong memory hoặc một lượt gọi tới shared cache.

### 4.1. Một ví dụ latency giả định

Giả sử trong môi trường thử nghiệm:

| Thành phần | Giá trị minh họa |
| --- | ---: |
| Local cache lookup | 0,2 ms |
| AS network + introspection processing | 24 ms |
| Parse/normalize claims, policy validation | 1 ms |
| Logic API/DB/ACL không thuộc introspection | 15 ms |

Request không cache có thể tốn:

~~~text
15 ms API + 24 ms introspection + 1 ms parse = 40 ms
~~~

Request cache hit có thể tốn:

~~~text
15 ms API + 0,2 ms local lookup = 15,2 ms
~~~

Đây là **số liệu minh họa, không phải benchmark Spring hay cam kết SLO**. Shared Redis cache có thêm network latency; cache miss cũng có overhead lookup ngoài chi phí AS.

### 4.2. Công thức kỳ vọng

Giả sử `L_hit` là latency request khi cache hit, `L_miss` khi miss:

\[
E[L] \approx H \times L_{\mathrm{hit}}
       + (1-H) \times L_{\mathrm{miss}}
\]

Với hit ratio 80%, `L_hit=15,2 ms` và `L_miss=40,2 ms`:

\[
E[L] \approx 0.8 \times 15.2 + 0.2 \times 40.2 = 20.2\,ms
\]

So với 40 ms khi mọi request đều introspect, **chi phí trung bình giảm đáng kể**, nhưng đây chỉ là mô hình: không tính queueing, burstiness, cache eviction, AS slowdown hay những calls chạy song song.

### 4.3. Tail latency không thể suy từ trung bình

P95/P99 có thể bị tác động mạnh khi:

- Một số cache misses gặp AS timeout 500 ms.
- AS hoặc network có queueing khi spike.
- Cache hết hạn hàng loạt cùng thời điểm.
- Shared cache Redis bị chậm, gây thêm dependency.
- Thời điểm refresh token làm tăng misses đồng thời.

Ví dụ: 95% hits nhanh, nhưng 5% misses tốn 300 ms sẽ vẫn làm **P99 cao**. Để giảm tail latency, cache cần kèm **single-flight, TTL jitter, timeout và capacity planning**, không chỉ “bật cache”.

## 5. Lợi ích thứ ba: giảm tải AS và ngăn hiệu ứng khuếch đại

Authorization Server có thể phục vụ **nhiều Resource Servers**: Orders, Payments, Inventory, Reports, Gateway, Mobile Backend. Nếu mọi RS introspect mỗi request, AS trở thành **nút trung tâm gánh lưu lượng xác minh** của toàn bộ hệ thống.

~~~mermaid
flowchart TD
    CL[OAuth clients] --> GW[API Gateway]
    GW --> O[Orders RS]
    GW --> P[Payments RS]
    GW --> R[Reports RS]
    O --> AS[Authorization Server introspection]
    P --> AS
    R --> AS
    AS --> DB[(Token State Store)]
    AS --> PO[Policy/Directory dependency]
~~~

### 5.1. Công thức tải tổng

Nếu các Resource Servers có tốc độ `R_i` và hit ratio `H_i`:

\[
Q_{\mathrm{AS}} \approx \sum_{i=1}^{N} R_i(1-H_i)
\]

Ví dụ:

| RS | RPS | Hit ratio | AS calls/s gần đúng |
| --- | ---: | ---: | ---: |
| Orders | 4.000 | 90% | 400 |
| Payments | 800 | 0% (policy no-cache) | 800 |
| Reports | 1.200 | 75% | 300 |
| Inventory | 2.000 | 85% | 300 |
| **Tổng** | **8.000** | — | **1.800** |

Không cache: ~8.000 introspection calls/s. Theo bảng: ~1.800. **Không nên ép Payments cache chỉ để nâng hit ratio tổng** nếu charge/refund yêu cầu trạng thái revoke mới nhất.

### 5.2. Giảm tải giúp AS dành năng lực cho việc quan trọng khác

AS còn có thể phục vụ:

- Token issuance/refresh.
- Revocation endpoint.
- Authorization/code exchange.
- Client authentication.
- Consent/identity policy.
- Audit và các luồng bảo mật khác.

Một spike introspection có thể làm chậm cả token refresh/issuance nếu chúng chia sẻ compute, database hoặc connection pool. Cache ở RS giúp giảm áp lực, **nhưng không thay thế autoscaling, quota, HA và phân tách tài nguyên của AS**.

### 5.3. Mỗi cache hit còn tránh rủi ro phụ thuộc downstream

Một introspection call có thể làm AS phải hỏi database/permission service. Một cache hit hợp lệ ở RS **không chỉ tiết kiệm một HTTP request**, mà còn có thể tránh một chuỗi tra cứu nhiều tầng. Đây là lý do cache có thể cải thiện tính ổn định toàn hệ thống khi lượng request bùng phát.

**Cảnh báo:** nếu AS thay đổi roles/scopes theo thời gian thực, việc tránh lượt tra cứu đó đồng thời tạo **cửa sổ thông tin quyền bị cũ**. Nguồn tiết kiệm chính cũng chính là nguồn rủi ro security freshness.

## 6. Lợi ích thứ tư: giảm phụ thuộc mạng trên đường xử lý request

Không cache đồng nghĩa ngay cả một token mà RS vừa xác minh ở request trước cũng phải chịu latency và nguy cơ lỗi của **RS → AS** ở request kế tiếp. Một vài nguyên nhân:

- Network jitter hoặc packet loss.
- DNS/TLS handshake lỗi.
- AS region khác đang bị quá tải.
- Database token state ở AS có sự cố.
- AS đặt rate limit introspection quá thấp so với spike.
- RS credential rotation chưa đồng bộ với AS.

Với **positive cache entry còn hard TTL**, RS có thể tiếp tục xác minh một số requests mà không cần phụ thuộc tức thì vào AS. Đây là **một dạng giảm phụ thuộc ngắn hạn**, không phải cơ chế bỏ qua AS vĩnh viễn.

### 6.1. Ba tình huống availability

| Tình huống | Có nên chấp nhận token? | Giải thích |
| --- | --- | --- |
| Cache hit, entry còn hạn và đúng RS/issuer/audience | **Có thể**, nếu cache policy đã cho phép | Có quyết định AS được xác minh còn trong hard TTL |
| Cache miss, AS hoạt động | Chỉ sau introspection hợp lệ | Cache miss không phải bằng chứng token active |
| Cache miss, AS timeout/5xx | **Không** | Không có quyết định xác minh mới |
| Entry hết hard TTL, AS outage | **Không** | Không gia hạn quyền để che outage |
| AS HTTP 401 vì RS client secret sai | **Không dùng kết quả mới** | Đây là lỗi caller-auth, không phải token inactive |
| Token `exp` đã đến hoặc qua | **Không** | Cache không cho phép token sống quá hạn |

### 6.2. Caching không thay thế fail-closed

Anti-pattern:

~~~text
try:
    result = AS.introspect(token)
except ASUnavailable:
    return allow_everything()  # NGUY HIỂM
~~~

Hướng đúng:

~~~text
if valid_positive_cache_entry(token, trusted_context, now):
    return cached_verified_principal

result = authenticated_introspect_at_trusted_AS(token)

if AS_failed or token_inactive or policy_invalid:
    do_not_create_authenticated_principal()
~~~

Cache là **bằng chứng đã được xác minh trong thời hạn**, không phải cờ “bật khi AS hỏng”.

### 6.3. Không tuyên bố cache bảo đảm zero downtime

Trong outage kéo dài hơn TTL, cache entries cuối cùng hết hạn. Các tokens mới chưa có cache cũng không được xác thực. Cùng lúc, một cache Redis dùng chung có thể bị sự cố riêng.

Để hệ thống có HA thực sự còn cần AS instances/regions độc lập, timeout, retry có giới hạn, connection pool, monitoring, runbook credentials rotation và rollback an toàn.

## 7. Nhưng tại sao không cache tất cả mọi thứ?

**Lợi ích hiệu năng** phải được cân với **tính chính xác của authorization**. Cache giữ một kết quả đúng **tại thời điểm AS trả lời**, không chứng minh kết quả còn đúng suốt mọi thời điểm trong tương lai.

Ví dụ:

~~~text
10:00:00  AS nói T1 active=true, orders.write.
10:00:02  RS cache trong 60 giây.
10:00:05  User logout; AS revoke T1.
10:00:06  AS introspection mới sẽ trả active=false.
10:00:20  RS vẫn có entry active=true từ 10:00:00.
10:01:00  Cache entry hết hạn, RS mới hỏi AS lại.
~~~

Trong cửa sổ đó, một kẻ đã lấy được T1 có thể tiếp tục gửi request tới RS **nếu không có invalidation hoặc kiểm soát khác**. Đây là rủi ro thực tế được RFC 7662 nêu rõ.

### 7.1. Bốn loại thay đổi có thể làm cache sai

| Thay đổi sau khi cache | Cached value có thể bị cũ ở đâu? | Hậu quả |
| --- | --- | --- |
| Access token bị revoke | `active:true` | Chấp nhận token đã bị thu hồi |
| Token hết hạn | `exp` đã đến | Cho token sống quá hạn nếu TTL không bị chặn |
| Scope/role/tenant membership bị thu hồi | Cached attributes/authorities | Người dùng còn quyền từng có |
| AS thay đổi caller-scoped policy | Metadata đã cache không còn được phép cho RS caller | Rò metadata hoặc cross-resource authorization |

Ngoài ra, sender-constrained token (DPoP/mTLS) đòi bằng chứng **mỗi request**. Không được cache “proof đã từng hợp lệ” rồi bỏ kiểm tra proof mới.

### 7.2. Một token active không đồng nghĩa mọi request được phép

RS có thể cache:

~~~text
active=true
sub=user-42
aud=Orders
scope=orders.read
exp=...
~~~

nhưng **không cache** quyết định:

~~~text
user-42 được đọc tất cả order IDs mãi mãi
~~~

Business ACL/ABAC phụ thuộc order ID, tenant, data owner, version, time, state và những điều kiện khác. Nếu authorization decisions nghiệp vụ cũng được cache, đó là **một cache thứ hai** có key/freshness/invalidation policy riêng.

## 8. RFC 7662 cho phép cache, nhưng đặt giới hạn rõ

RFC 7662 mô tả introspection response có thể được RS cache để cải thiện hiệu năng và giảm tải AS. Tiêu chuẩn cũng cảnh báo rằng **cache lâu làm giảm độ mới của thông tin**, đặc biệt khi token bị revoke.

Điểm chuẩn tắc quan trọng:

> Nếu response chứa tham số `exp`, response **MUST NOT** được cache quá thời điểm `exp` đó.

Đây là diễn giải ngắn bằng tiếng Việt của yêu cầu tại **RFC 7662, Section 4**. Bài học sử dụng thêm giới hạn chặt hơn: không cache positive decision khi không đủ contract để kiểm soát expiry/issuer/audience; hard TTL phải ngắn theo độ nhạy cảm.

### 8.1. `active` là required Boolean; metadata còn lại tùy chọn

~~~json
{"active": false}
~~~

Là một response **hợp lệ** khi AS đã chấp nhận introspection call nhưng token inactive hoặc caller không được biết thêm trạng thái.

~~~json
{"active": true}
~~~

Là một response có thể phù hợp RFC về mặt cấu trúc, nhưng **chưa đủ cho mọi RS** nếu policy bắt buộc `iss/aud/exp/scope` hay AS không có bảo đảm tương đương.

Chính vì thế cache phải lưu **kết quả đã vượt qua validation policy của RS**, không chỉ lưu một raw JSON HTTP 200 rồi mặc định trusted.

### 8.2. Response `active:false` thường không chứa metadata khác

RFC 7662 khuyến nghị AS **không tiết lộ thêm dữ liệu** cho inactive token. Negative cache vì thế cũng không nên cố lưu lý do nội bộ như:

~~~text
inactive because employee terminated
revoked because suspected fraud
expired but belonged to user@example.com
~~~

Thông tin như vậy có thể làm endpoint/cache/log trở thành nơi dò trạng thái người dùng.

### 8.3. AS có thể trả khác theo introspection caller

Một AS có thể lọc scope hoặc trả `active:false` tùy **protected resource đang gọi**. Ví dụ:

~~~text
Orders RS introspects T1:
    active=true, aud=Orders, scope=orders.read

Payments RS introspects same T1:
    active=false (hoặc chỉ metadata được phép)
~~~

Nếu cache key chỉ chứa T1, Payments có thể đọc kết quả dành cho Orders. Vì vậy **cache được đánh giá và phân vùng theo trust context**, không chỉ token text.

## 9. TTL: đổi latency lấy độ mới theo một hợp đồng có thể đo

**TTL (time to live)** cho biết entry tồn tại tối đa trong bao lâu. Với introspection cache, TTL không chỉ là tuning hiệu năng; nó là một tham số **an ninh**.

Ví dụ ba chính sách:

| Chính sách | Positive TTL minh họa | Lợi ích | Rủi ro còn lại |
| --- | ---: | --- | --- |
| No-cache | 0 giây | Freshest introspection mỗi lần | Tải AS/call latency cao |
| Short cache | 5 giây | Giảm requests lặp, revoke lag do cache ngắn | Token revoked có thể dùng tối đa một cửa sổ ngắn |
| Moderate cache | 20 giây | Hit ratio tốt hơn khi token reuse | Revoke/role changes có thể trễ hơn |
| Long cache | 5 phút | Giảm AS calls mạnh với token reuse | Staleness lớn, thường không hợp API nhạy cảm |

**Các TTL chỉ là ví dụ để thấy trade-off, không phải khuyến nghị mặc định cho production.** Không có con số “an toàn cho mọi hệ thống”; cần dựa trên risk classification, revocation SLO, token lifetime, AS SLA và test traffic.

### 9.1. Hard TTL khác sliding TTL

Hard TTL:

~~~text
Entry created at 10:00:00, TTL=20s.
10:00:10 HIT -> still expires 10:00:20.
10:00:19 HIT -> still expires 10:00:20.
10:00:20 expired -> re-introspect.
~~~

Sliding TTL (nguy hiểm nếu dùng vô hạn):

~~~text
Entry created at 10:00:00.
10:00:10 HIT -> extend to 10:00:30.
10:00:25 HIT -> extend to 10:00:45.
...
Token could remain accepted indefinitely if no hard expiry.
~~~

Với introspection, positive cache nên có **hard absolute expiry**. Nếu một thư viện cache hỗ trợ `expireAfterAccess`, đừng dùng nó như giới hạn duy nhất.

### 9.2. Công thức TTL bị chặn bởi token expiry

Một chính sách bảo thủ:

\[
TTL_{\mathrm{cache}}
= \max(0,\min(TTL_{\mathrm{policy}}, exp-now-\delta))
\]

Trong đó:

- `TTL_policy`: tối đa được security team phê duyệt cho route/token class.
- `exp`: NumericDate của token đã được AS xác minh, chuyển thành thời điểm UTC.
- `now`: đồng hồ tin cậy tại RS.
- `δ`: safety margin hữu hạn cho clock skew/processing delay.

Ví dụ:

~~~text
now = 12:00:00
token exp = 12:00:09
TTL_policy = 30 seconds
delta = 2 seconds

effective TTL = max(0, min(30, 9-2)) = 7 seconds
~~~

Ngay cả khi hit ratio sẽ cao hơn với 30 giây, **không được giữ cached response quá token expiry**.

### 9.3. Negative TTL là câu chuyện riêng

Token chưa active, unknown hoặc revoked có thể tạo negative cache. Tuy nhiên TTL âm quá dài có thể từ chối token vừa cấp khi AS replicas chưa đồng bộ hoặc khi một issuer gắn lại trạng thái theo chính sách đặc thù.

**Chỉ cache negative response đã được AS trả hợp lệ**, không cache lỗi mạng/401 của introspection caller như `active:false`. Negative TTL cần nhỏ, bounded và được phê duyệt độc lập với positive TTL.

### 9.4. Không có `exp` thì sao?

RFC 7662 chỉ yêu cầu `active`, không bắt buộc trả `exp`. Hệ thống có thể có một **AS–RS contract** bảo đảm thời gian token còn hiệu lực hoặc AS introspection theo resource context.

Lựa chọn:

1. Yêu cầu AS trả `exp` với token type này.
2. Không positive-cache khi thiếu `exp`, vẫn introspect mỗi request.
3. Dùng thời hạn bảo đảm khác nếu AS–RS contract chính thức có mô tả và kiểm chứng.

**Không suy rằng “không có exp” là token sống mãi và cho cache vô hạn.**

## 10. Revocation window và SLO: cache nhanh hơn nhưng phải chấp nhận bao nhiêu trễ?

Một token bị revoke tại thời điểm `t_r`. Nếu RS đã cache positive entry trước đó, nó có thể tiếp tục chấp nhận token cho tới hard expiry.

Mô hình lý tưởng không có invalidation:

\[
0 \le \text{cache-caused revocation lag} \le TTL_{\mathrm{remaining}}
\]

Trong thực tế còn có **AS replication lag, propagation giữa RS/gateway, clock skew, policy caches và race conditions**.

### 10.1. Ví dụ với 20 giây TTL

~~~text
10:00:00  RS introspects T1 -> active=true, exp 10:30:00.
10:00:00  Cache entry hard-expiry 10:00:20.
10:00:02  Attacker steals T1.
10:00:03  Security team revokes T1 at AS.
10:00:04  AS fresh introspection returns active=false.
10:00:10  RS cache hit still says active=true.
10:00:20  Cache expires; RS rechecks -> inactive.
~~~

Với một action chỉ đọc public-ish data, một cửa sổ ngắn có thể được chấp nhận theo risk assessment. Với action hoàn tiền, thay mật khẩu, xuất dữ liệu nhạy cảm hoặc admin, có thể **không chấp nhận** một cửa sổ như vậy.

### 10.2. “Revoke ngay” và “RS thấy revoke ngay” khác nhau

RFC 7009 mô tả cơ chế AS revoke token; trong thực tế, việc revoke được nhìn thấy ở RS phụ thuộc mô hình token và đường xác minh. Một AS đã ghi token revoked **không tự xóa được mọi positive cache tại mọi pod**.

Vì vậy cần phân biệt:

- **AS revocation completion:** AS đã cập nhật authoritative state.
- **AS replica visibility:** tất cả introspection replicas đã trả inactive chưa?
- **RS cache visibility:** những pods/regions còn cached active đã invalidate/expire chưa?
- **Business authorization visibility:** role/tenant access đã cập nhật chưa?

Không báo “revocation tức thì toàn hệ thống” chỉ vì endpoint revoke trả HTTP 200.

### 10.3. Định nghĩa revocation SLO

Ví dụ định nghĩa:

~~~text
For class HIGH_RISK:
  99.9% of affected RS instances stop accepting revoked tokens
  within 2 seconds from authoritative revocation event.
~~~

Đây là **SLO minh họa**, không phải chuẩn OAuth bắt buộc. Nếu TTL dương 20 giây và không có invalidation, một SLO 2 giây gần như không thể được chứng minh theo worst case.

Một chính sách hợp lý phải khớp **TTL + invalidation + AS replication + kiểm thử** với SLO.

## 11. Không phải API nào cũng nên cache cùng một TTL

Chính sách cache phải dựa vào **tác động nếu dùng dữ liệu quyền cũ**, không chỉ đo HTTP latency.

| API/action | Thiệt hại nếu revoke trễ | Cách cân nhắc |
| --- | --- | --- |
| Đọc catalog không có dữ liệu riêng tư | Thấp | Cache ngắn-vừa có thể hợp lý |
| Đọc đơn hàng của chính user | Trung bình; lộ thông tin cá nhân | TTL ngắn, ACL mỗi order |
| Xuất báo cáo khách hàng | Cao; khối lượng dữ liệu lớn | TTL rất ngắn hoặc fresh validation |
| Hoàn tiền/chuyển tiền | Rất cao | Có thể không cache; kiểm tra revocation tức thời |
| Thay credential/MFA | Rất cao | Freshness/step-up riêng, không tin cache lâu |
| Internal telemetry | Phụ thuộc nội dung | TTL theo chính sách bảo vệ dữ liệu |

**Không có “TTL chuẩn 30 giây” cho mọi ứng dụng theo RFC 7662.** Các con số của bài là ví dụ tính toán, không phải khuyến nghị mặc định production.

### 11.1. Một token dùng chung cho nhiều endpoints

Giả sử T1 có scopes:

~~~text
orders.read orders.write orders.refund
~~~

Nếu toàn Orders RS dùng một `OpaqueTokenIntrospector` cache positive 60 giây, endpoint refund **cũng có thể được xử lý bằng entry 60 giây** dù route refund là high-risk. Đặt TTL “khác nhau ở controller” sau khi principal đã cache chưa đủ để bảo đảm fresh introspection.

Hướng cân nhắc:

- Chọn TTL tối đa ngắn cho toàn RS nếu có nhiều endpoints nhạy cảm.
- High-risk endpoint có **fresh verification policy rõ ràng** trước hành động.
- Tách high-risk APIs sang RS/chain/introspector có chính sách riêng, giữ đúng issuer/audience context.
- Thực hiện authorization/revocation check gần thời điểm action trong transaction.

**Không cache “fresh validation đã xảy ra một lần” thành bằng chứng đủ cho mọi lần refund sau đó.**

### 11.2. Bảng đánh đổi

| Chính sách | AS load | Revocation visibility | Availability khi AS outage |
| --- | --- | --- | --- |
| No-cache | Cao | Gần AS state (vẫn có replica lag) | Phụ thuộc AS mỗi request |
| Short hard TTL | Trung bình | Bounded theo TTL/invalidation | Một số cached requests còn dùng được |
| Long hard TTL | Thấp hơn | Cửa sổ stale dài | Hit lâu hơn nhưng rủi ro tăng |
| Short TTL + push invalidation | Trung bình | Tốt hơn nếu events được tin cậy | Cần event delivery và fencing |
| Stale-while-revalidate | Ít miss blocking | **Nguy hiểm** nếu stale used to allow | Không dùng tùy tiện cho security decisions |

Một thiết kế sản xuất cần đo đồng thời P95 API, AS QPS, memory, revoke SLO, max-staleness, outage behavior và mức thiệt hại khi token bị lộ.

## 12. Cache key: cùng token text nhưng khác trust context

Một cache key ngây thơ:

~~~java
cache.put(rawToken, principal);
~~~

có vấn đề:

1. Raw token là **Bearer credential**; lộ cache keys hoặc heap dump là nguy cơ token theft.
2. AS có thể trả response khác nhau theo RS caller/audience.
3. Nhiều issuers/tenants có thể dùng namespaces khác nhau, token text không đủ định danh trust context.
4. Policy version đổi nhưng cached authorities vẫn cũ.
5. Token loại DPoP/mTLS có thêm sender-binding contract.

### 12.1. Gợi ý cache key theo context

~~~text
cache_key = (
    trusted_issuer_id,
    authenticated_introspection_caller_id,
    expected_resource_audience,
    trusted_tenant_or_policy_partition,
    policy_generation,
    HMAC_SHA256(cache_fingerprint_key, opaque_access_token)
)
~~~

Issuer, caller ID, audience, tenant và policy version phải đến từ **cấu hình tin cậy/authorization context**, không nhận nguyên từ query/header của client.

### 12.2. Vì sao HMAC thay raw token?

HMAC với khóa riêng:

- Không đưa nguyên Bearer credential làm cache key.
- Giảm nguy cơ token candidate matching không được ủy quyền.
- Cho phép rotation fingerprint key theo policy.
- Có thể tránh việc cache key monitoring/logging vô tình công khai token.

**HMAC không tự làm cache values vô hại**: principal có thể chứa `sub/aud/scope/tenant/roles`. Cần IAM, encryption, TTL và metadata minimization. HMAC hash chỉ phục vụ tra cứu, **không xác minh token active**.

### 12.3. Không dùng AS client secret làm HMAC key

~~~text
AS introspection client secret:
    chứng minh RS được quyền hỏi AS.

Local cache HMAC key:
    tạo fingerprint riêng không lộ raw token.
~~~

Hai bí mật phải được tách vòng đời, quyền đọc và rotation. Không reuse AS secret, không đưa cả hai vào logs.

### 12.4. Cùng token, hai RS responses khác nhau

~~~text
Orders introspection caller:
    active=true, aud=Orders, scope=orders.read

Payments introspection caller:
    active=false hoặc metadata bị giới hạn
~~~

Nếu shared cache key chỉ có fingerprint(T1), Payments có thể đọc kết quả của Orders và cấp quyền sai. **Context partition** là một ranh giới an ninh.

### 12.5. Khi policy mapping thay đổi

~~~text
policy-v1:
    orders.read -> SCOPE_orders.read

policy-v2:
    orders.read + tenant-bound restriction
~~~

Nếu cache trả principal v1 cho code v2, thay đổi có thể chưa có hiệu lực. Có thể version cache key, invalidate hoặc map lại authorities từ claims đã xác minh, tùy chính sách freshness. Không để cache vô tình làm chậm việc sửa lỗ hổng phân quyền.

## 13. Positive, negative và exception cache: không được trộn

### 13.1. Positive cache

Một entry positive logic:

~~~json
{
  "kind": "POSITIVE",
  "issuer_id": "commerce-as",
  "audience": "orders",
  "principal_id": "user-42",
  "authorities": ["SCOPE_orders.read"],
  "verified_at": "2030-01-01T12:00:00Z",
  "hard_expires_at": "2030-01-01T12:00:08Z",
  "policy_version": "orders-auth-v4"
}
~~~

Đây là mô tả logic; cache thật phải bảo vệ metadata, không log nguyên entry. Positive cache chỉ tạo khi AS call được xác thực/ủy quyền, `active:true`, issuer/audience/time checks đạt và principal/authorities hợp policy.

### 13.2. Negative cache

AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Chỉ cân nhắc **short negative caching** với response đã được AS xác minh đúng. Rủi ro:

- Token mới cấp có thể chưa hiển thị tại replica khác.
- Random token flood tạo hàng triệu unique keys, hit ratio gần zero.
- `active:false` không tiết lộ lý do; có thể do RS caller không được biết token.
- Cache âm quá dài gây 401 kéo dài dù hệ thống đã phục hồi.

Không lưu thông tin người dùng/chi tiết lý do trong negative entry.

### 13.3. Không cache exception như inactive token

Anti-pattern:

~~~java
try {
    return remoteIntrospection(token);
} catch (Exception ex) {
    cache.put(token, INACTIVE);
    throw invalidToken();
}
~~~

Vì AS timeout, TLS failure hoặc HTTP 401 **do RS introspection credential sai** không chứng minh token bị revoked. Phải phân loại:

| Kết quả | Có thể cache? | Ý nghĩa |
| --- | --- | --- |
| `active:true` đã validate | Có, positive hard TTL bounded | Quyết định xác minh trong hạn |
| `active:false` từ introspection hợp lệ | Có thể, negative TTL rất ngắn | Token inactive theo AS context |
| AS HTTP 401/403 | Không cache là token inactive | RS caller không được xác thực/ủy quyền |
| AS 429/5xx/timeout | Không cache như inactive | AS dependency lỗi |
| Malformed JSON | Không cache là active | AS contract/error |
| Token active nhưng thiếu scope | Không cache "deny endpoint" như token invalid | Authentication khác authorization |

### 13.4. Negative caching không thay rate limiting

Attacker gửi:

~~~text
fake-1, fake-2, fake-3, ... fake-1000000
~~~

thì negative cache có thể chỉ làm tăng bộ nhớ và AS vẫn bị gọi từng lần. Cần rate limiting, bounded concurrency, circuit breaker và AS-side protection phù hợp. Từ chối vì hệ thống quá tải phải có error contract, không dán nhãn token revoked sai.

## 14. Local cache hay distributed cache?

Một Resource Server chạy nhiều pods/regions cần xác định phạm vi chia sẻ cache.

| Tiêu chí | Local in-memory cache | Shared cache (Redis hoặc tương đương) |
| --- | --- | --- |
| Lookup latency | Rất thấp, không thêm network | Có network hop, pool và TLS |
| Triển khai | Đơn giản hơn | Thêm IAM/HA/schema/failure handling |
| Hit ratio nhiều pods | Phụ thuộc token locality/pod count | Có thể tốt hơn nhờ chia sẻ |
| Exposure | Heap/process của mỗi pod | Thêm hệ thống giữ principal metadata |
| Invalidation | Broadcast tới từng pod | Có thể xóa shared state, nhưng local tiers còn riêng |
| AS outage | Cache local còn hạn vẫn hoạt động | Phụ thuộc cả AS và cache service |
| Multi-region | Mỗi region có state riêng | Cross-region latency/consistency |
| Memory | Dữ liệu bị nhân bản mỗi pod | Bộ nhớ tập trung |
| Use case | TTL ngắn, token reuse local, khởi đầu gọn | Tải lớn, nhiều pods, muốn share/invalidation |

### 14.1. Ví dụ 8 pods

Một người dùng gửi 10 requests cùng token trong 10 giây. Load balancer rải đều qua 8 pods, mỗi pod local cache miss lần đầu. Hệ thống có thể introspect ~8 lần thay vì 1, tùy thực tế.

Sticky routing có thể tăng local hit ratio nhưng tăng coupling với load balancing. Shared cache có thể giảm duplicate misses nhưng thêm network dependency và dữ liệu quyền nhạy cảm ở một nơi.

### 14.2. Local cache thường là điểm khởi đầu có thể đo

Ưu điểm:

- Không cần quản lý thêm một cache server chứa user metadata.
- Dễ giới hạn max size/TTL.
- Hit path chỉ là memory lookup.
- Không cần shared cache để trả request khi AS có sự cố ngắn trong hard TTL.

Giới hạn:

- Misses có thể trùng giữa pods.
- Không tự invalidation đồng loạt khi revoke.
- Mỗi pod có risk stale window khác nhau.
- New deployment/cold start tăng AS QPS tạm thời.

### 14.3. Two-level cache không được tăng TTL hiệu lực

~~~text
L1: per-pod memory, 5 seconds.
L2: shared Redis, 20 seconds.
AS: authoritative introspection.
~~~

Khi L2 trả entry còn 8 giây đến hard expiry, L1 **không được bắt đầu lại TTL 5 giây nếu nó kéo dài quá hard expiry của L2**. Hai tầng phải giữ **absolute verified expiry**, cache không tự refresh quyền từ cache khác.

Một stale entry L2 được đẩy vào L1 có thể nhân rộng rủi ro. Khi có push revocation, phải invalidation đúng cả hai tầng hoặc có generation fence.

### 14.4. Bảo vệ cache values

Principal cache có thể chứa `sub`, `client_id`, scopes, `aud`, tenant và roles. Cần:

- Namespace và read/write IAM theo RS.
- TLS/cache auth và encryption at rest theo policy.
- TTL/eviction rõ; không backup cache vô thời hạn.
- Hạn chế debug consoles, dumps và trace.
- Không dùng raw token làm key.
- Không lưu toàn bộ introspection JSON nếu RS chỉ cần scopes/sub/audience.
- Privacy/retention assessment và incident response khi cache bị lộ.

## 15. Cache stampede: nhiều misses cùng token có thể phá lợi ích

Một cache tự viết:

~~~text
if token_fingerprint not in cache:
    result = AS.introspect(token)
    cache.put(token_fingerprint, result)
~~~

có race khi nhiều requests cùng miss.

### 15.1. Ví dụ 1.000 requests đồng thời

~~~text
t0  Cache entry T1 expired.
t1  1000 requests T1 arrive in 10ms.
t2  Each sees MISS.
t3  Each calls AS.
t4  AS receives ~1000 introspections for the SAME token.
~~~

Đây là **cache stampede/thundering herd**. AS bị spike đúng lúc cache hết hạn, tăng 429/5xx/latency và retries.

### 15.2. Single-flight/request coalescing

Trong một process, đồng bộ các requests cùng key để **một loader thực hiện AS call**, các callers khác chờ cùng kết quả.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant K as Local cache/single-flight
    participant AS as Authorization Server
    A->>K: MISS T1
    K->>AS: Introspect T1 once
    B->>K: MISS T1 while loading
    Note over B,K: B awaits same in-flight loader
    AS-->>K: Validated active result
    K-->>A: Verified principal
    K-->>B: Same verified principal
~~~

Single-flight **trong một pod** không đảm bảo chỉ một AS call giữa hàng trăm pods. Distributed coalescing phức tạp, cần lock expiry/recovery và an toàn trước quá hạn. Có thể đủ dùng bounded concurrency/rate limits và TTL jitter.

### 15.3. TTL jitter để tránh expiry đồng loạt

Nếu một batch tokens cùng cache đúng 20 giây, rất nhiều entries có thể hết hạn cùng thời điểm. Chọn jitter giảm TTL:

~~~text
policy max positive TTL = 20s.
per-entry random effective TTL = 18..20s,
also bounded by exp-now-margin.
~~~

Jitter **chỉ được rút ngắn TTL**, không kéo dài quá policy max hoặc `exp`. Cửa sổ stale xấu nhất vẫn phải nằm trong SLO.

### 15.4. Retry/backoff đúng lỗi

Khi AS trả 401 do RS client secret sai, retry với cùng credentials không giúp phục hồi. Khi 429/5xx, bounded exponential backoff có jitter và tổng request budget. Tránh 5 retries từ mỗi RS x 1000 concurrent requests gây retry storm.

RS nên có queue/concurrency cap/circuit breaker bảo vệ AS. Khi không xác minh được, **fail closed**, không tạo principal từ token prefix hay stale entry đã hết hạn.

## 16. Invalidation và những cuộc đua có thể làm token revoked “sống lại”

TTL ngắn có thể đã đủ cho một số APIs. Nhưng khi cần revoke nhanh, có thể bổ sung **event-driven invalidation** từ AS/security event stream.

~~~mermaid
sequenceDiagram
    autonumber
    participant S as Security admin
    participant AS as Authorization Server
    participant B as Event bus
    participant RS as Resource Server
    participant K as Cache
    S->>AS: Revoke token T1
    AS->>AS: Commit authoritative revoked state
    AS->>B: Revocation event(token ID/generation)
    B->>RS: Authenticated event
    RS->>K: Invalidate T1 entry / advance generation
    RS-->>B: Ack processing
    Note over RS,K: Future request must introspect again
~~~

### 16.1. Event delivery không tự động là strong consistency

Các câu hỏi phải trả lời:

- Event được phát **sau khi AS commit** hay trước?
- Cơ chế event durable/retry/ordering/duplicate handling?
- Một pod bị offline có nhận lại event không?
- Token ID mapping từ AS đến cache fingerprint có thể làm an toàn không?
- Cache value có policy generation/version để nhận biết stale?
- Có thể quan sát lag từ AS đến từng RS instance/region?

Một hệ thống chỉ dùng pub/sub best-effort **không nên tuyên bố revocation tức thì** nếu consumer mất kết nối vẫn giữ cached decisions.

### 16.2. Race: load từ AS và invalidate đến lệch thứ tự

~~~text
1. RS bắt đầu introspect T1, AS lúc đó thấy active=true.
2. AS revoke T1 và gửi invalidation event.
3. RS xử lý event, xóa cached T1.
4. Introspection call cũ trả về active=true.
5. Loader ghi lại cached active=true SAU invalidation.
~~~

Đây là **stale resurrection**. Chỉ xóa entry khi nhận event **chưa đủ** nếu các loads đang chạy có thể chèn state cũ.

### 16.3. Generation fence

Một thiết kế có thể:

~~~text
before_load_generation = cache_generation(token)
response = AS.introspect(token)
after_load_generation = cache_generation(token)

if before_load_generation != after_load_generation:
    do_not_cache_response
    reject_or_revalidate_using_fresh_AS_state
else:
    store_only_if_not_past_hard_expiry
~~~

Trong production phải kiểm tra atomicity, event ordering, crash recovery và multi-node/region. Không dùng một volatile flag trong một pod rồi coi đã solved distributed invalidation.

### 16.4. AS consistency vẫn quan trọng

Ngay cả khi RS cache hết TTL, một AS replica chưa nhận revoke có thể trả `active:true`. Cache không tạo ra AS consensus. Nếu yêu cầu revoke gần tức thời, AS token state store và replication strategy phải thỏa consistency/SLO, đồng thời RS có thể cần route đến authoritative source phù hợp.

### 16.5. Không suy ra principal còn quyền khi policy version đã đổi

Một cached `OAuth2AuthenticatedPrincipal` chứa authorities suy ra từ roles/scope **ở phiên bản policy cũ**. Khi có security fix giảm quyền, cache có thể cần invalidate ngay bằng generation. Đừng giả định một lệnh deploy mới tự clear shared Redis cache hoặc cache trong những pods cũ.

## 17. Spring Security: cache nằm ở đâu trong luồng xử lý?

Trong Spring Security Servlet Resource Server, một Bearer request thường đi qua:

~~~text
BearerTokenAuthenticationFilter
  -> AuthenticationManager
    -> OpaqueTokenAuthenticationProvider
      -> OpaqueTokenIntrospector.introspect(rawToken)
        -> Remote Authorization Server (RFC 7662)
      -> OAuth2AuthenticatedPrincipal
    -> BearerTokenAuthentication
  -> AuthorizationFilter
    -> Business ACL
~~~

**Điểm mở rộng dễ quản lý:** một **caching decorator** bao quanh một `OpaqueTokenIntrospector` có validation đáng tin.

~~~text
BearerTokenAuthenticationFilter
  -> OpaqueTokenAuthenticationProvider
    -> CachingOpaqueTokenIntrospector
      -> HIT: return verified principal only within hard TTL
      -> MISS: ValidatingOpaqueTokenIntrospector
          -> AS introspection
          -> issuer/audience/exp/policy validation
          -> build verified principal
          -> cache bounded positive entry
    -> AuthorizationFilter
    -> Domain ACL
~~~

### 17.1. Tại sao không viết CacheAuthFilter đứng sau AuthorizationFilter?

Nếu cache chỉ được tra sau khi `AuthorizationFilter` đã quyết định, nó không giảm lượt gọi AS trong Bearer authentication. Tệ hơn, một filter “cứu” authentication đã thất bại bằng cached `allow=true` ở phía sau có thể phá trust boundary.

Cache cần tham gia **trong token verification decision**, với ranh giới:

- Cache key theo **token fingerprint + trusted context**.
- Cache value chỉ là **verified token principal** hoặc outcome đã xác minh.
- Positive hard TTL không vượt `exp`.
- Nếu lookup không thấy entry hợp lệ thì delegate phải introspect lại.
- Không tạo principal từ raw token prefix.
- Không dùng cache này thay business authorization/mTLS/DPoP proof checks.

### 17.2. Spring Boot properties không mặc nhiên bảo đảm cache policy

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Ba properties cấu hình AS endpoint/RS caller credentials. **Chúng không tự cho bạn một positive cache với TTL 10/20 giây như bảng ví dụ**. Muốn cache, phải xác định implementation đang dùng, custom decorator, gateway hoặc token-state cache đã được thiết kế/kiểm chứng.

### 17.3. Thứ tự wrappers

Ưu tiên:

~~~text
CachingDecorator(
    TokenPolicyValidatingIntrospector(
        RemoteSpringOpaqueTokenIntrospector(...)
    )
)
~~~

Lúc cache MISS, policy validation đã chạy trước khi entry được lưu. Lúc cache HIT, principal đã qua cùng policy đó. Nếu policy thay đổi cần invalidation/cache key version.

Không đặt một **caching wrapper chỉ quanh raw remote AS response** rồi bỏ issuer/audience/expiry checks ở cache HIT. Nếu buộc chia nhỏ wrappers, phải chứng minh được **mọi return path** (HIT và MISS) vẫn qua tất cả validators cần thiết.

## 18. Ví dụ Java: bounded positive cache quanh `OpaqueTokenIntrospector`

Đây là ví dụ **Servlet Spring Security, Java 17+, Caffeine 3.x**. Nó tập trung đúng mục tiêu bài: *tại sao và làm thế nào giảm repeated introspection* mà không kéo dài quyền quá `exp`.

**Giả định bảo mật bắt buộc:** `validatingDelegate` đã xử lý RFC 7662 `active`, kiểm issuer/audience và mọi token-level rule bắt buộc. Claim `exp` sau Spring normalization có kiểu `Instant`. Nếu implementation thực tế khác, sửa contract converter/validator trước khi dùng cache.

### 18.1. Dependency

Nếu dùng Gradle và Spring Boot dependency management:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    implementation 'com.github.ben-manes.caffeine:caffeine'
}
~~~

Chọn phiên bản Caffeine tương thích Java/runtime và project dependency management; **đừng lấy đoạn dependency làm bằng chứng đã có secure caching**.

### 18.2. Caching decorator có hard expiry per entry

~~~java
package example.security;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.Objects;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class BoundedCachingIntrospector
        implements OpaqueTokenIntrospector {

    // Trusted configuration context, never supplied by a request header.
    private record Key(
            String issuer,
            String rsCaller,
            String audience,
            String policyVersion,
            String tokenFingerprint) {}

    private record Entry(
            OAuth2AuthenticatedPrincipal principal,
            Instant hardExpiresAt) {}

    private final OpaqueTokenIntrospector validatingDelegate;
    private final Cache<Key, Entry> cache;
    private final Clock clock;
    private final byte[] hmacKey;
    private final String issuer, rsCaller, audience, policyVersion;
    private final Duration maxTtl, clockMargin;

    public BoundedCachingIntrospector(
            OpaqueTokenIntrospector validatingDelegate,
            Clock clock,
            byte[] hmacKey,
            String issuer,
            String rsCaller,
            String audience,
            String policyVersion,
            Duration maxTtl,
            Duration clockMargin) {

        this.validatingDelegate = Objects.requireNonNull(validatingDelegate);
        this.clock = Objects.requireNonNull(clock);
        this.hmacKey = Objects.requireNonNull(hmacKey).clone();
        if (this.hmacKey.length < 32) {
            throw new IllegalArgumentException("HMAC key too short");
        }
        this.issuer = Objects.requireNonNull(issuer);
        this.rsCaller = Objects.requireNonNull(rsCaller);
        this.audience = Objects.requireNonNull(audience);
        this.policyVersion = Objects.requireNonNull(policyVersion);
        this.maxTtl = Objects.requireNonNull(maxTtl);
        this.clockMargin = Objects.requireNonNull(clockMargin);

        if (maxTtl.isZero() || maxTtl.isNegative()
                || maxTtl.compareTo(Duration.ofMinutes(1)) > 0
                || clockMargin.isNegative()) {
            throw new IllegalArgumentException("Invalid cache TTL policy");
        }

        this.cache = Caffeine.newBuilder()
            .maximumSize(30_000)
            .expireAfter(new Expiry<Key, Entry>() {
                @Override
                public long expireAfterCreate(
                        Key k, Entry e, long currentTime) {
                    return nanosRemaining(e);
                }

                @Override
                public long expireAfterUpdate(
                        Key k, Entry e, long currentTime,
                        long currentDuration) {
                    return nanosRemaining(e);
                }

                @Override
                public long expireAfterRead(
                        Key k, Entry e, long currentTime,
                        long currentDuration) {
                    // Không gia hạn hard TTL khi có cache HIT.
                    return currentDuration;
                }
            })
            .build();
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Key key = new Key(issuer, rsCaller, audience,
            policyVersion, tokenFingerprint(token));

        // Caffeine Cache.get coalesces concurrent loads of this key locally.
        Entry entry = cache.get(key, ignored -> loadVerified(token));

        // Double-check wall-clock hard expiry on return.
        if (!clock.instant().isBefore(entry.hardExpiresAt())) {
            cache.invalidate(key);
            throw new BadOpaqueTokenException("Token cache validity expired");
        }
        return entry.principal();
    }

    private Entry loadVerified(String token) {
        OAuth2AuthenticatedPrincipal principal =
            validatingDelegate.introspect(token);  // Throws on invalid token.

        Object expiration = principal.getAttribute("exp");
        if (!(expiration instanceof Instant exp)) {
            throw new BadOpaqueTokenException("Required expiry is invalid");
        }

        Instant now = clock.instant();
        Instant tokenDeadline = exp.minus(clockMargin);
        Instant policyDeadline = now.plus(maxTtl);
        Instant hardDeadline = tokenDeadline.isBefore(policyDeadline)
            ? tokenDeadline : policyDeadline;

        if (!now.isBefore(hardDeadline)) {
            throw new BadOpaqueTokenException("Token expiry is too close");
        }

        return new Entry(principal, hardDeadline);
    }

    private long nanosRemaining(Entry entry) {
        Duration remaining =
            Duration.between(clock.instant(), entry.hardExpiresAt());
        return remaining.isNegative() || remaining.isZero()
            ? 0L : remaining.toNanos();
    }

    private String tokenFingerprint(String token) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
            byte[] fingerprint =
                mac.doFinal(token.getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(fingerprint);
        }
        catch (GeneralSecurityException ex) {
            // Không đưa token hoặc key vào exception/log.
            throw new IllegalStateException("Cache fingerprint failed");
        }
    }
}
~~~

### 18.3. Tại sao code này có ích?

| Thành phần | Vai trò |
| --- | --- |
| `validatingDelegate.introspect(token)` | Chỉ load principal từ nguồn token đã được xác minh |
| `Cache.get(key, loader)` | Có khả năng coalesce nhiều concurrent loads cùng key trong **một cache instance** |
| `Key(issuer,rsCaller,aud,policyVersion,fingerprint)` | Tránh reuse quyết định sang context/policy khác |
| HMAC fingerprint | Không dùng raw Bearer token làm cache key |
| `maximumSize(30_000)` | Giới hạn lượng entries ở memory, không ngăn mọi DoS |
| `expireAfterCreate/Update` | TTL riêng theo `hardExpiresAt` |
| `expireAfterRead` trả `currentDuration` | **Không sliding-extend** positive cache |
| So `clock.instant()` với `hardExpiresAt` | Chặn dùng entry sau absolute deadline |
| Không `catch` lỗi delegate để tạo principal | Không fail open khi AS lỗi |

Các giá trị `maxTtl`, `clockMargin` và max size phải được quyết định theo risk/SLO và capacity, không lấy các con số minh họa dùng ngay cho production.

### 18.4. Giới hạn quan trọng: không phải thư viện production-complete

Đoạn code **chưa có**:

- Revocation event consumer, generation fence và xử lý race in-flight load sau invalidation.
- Multi-region/shared cache behavior hoặc distributed coalescing.
- Explicit cache metrics, per-tenant quotas, key rotation rollover.
- Endpoint-specific freshness, DPoP/mTLS request proof verification.
- Timeout/backoff/circuit breaker HTTP client đến AS.
- Event-driven permission/role policy invalidation.
- Bảo đảm `validatingDelegate` thực sự đã kiểm `iss/aud/scope/exp`; đó là **precondition** rõ ràng.

**Không dùng code này cho payment/refund/high-risk chỉ vì nó compile**. Đây là ví dụ về cấu trúc caching decorator và hard TTL; cần implementation review, threat model và tests sản xuất.

### 18.5. Tại sao `exp` cần `Instant`?

Ở RFC 7662, `exp` là NumericDate theo **giây Unix**. Spring introspector có thể normalize timestamps thành `Instant`. Nếu delegate custom trả `Long`, code trên **fail closed** thay vì ép kiểu:

~~~java
long exp = (Long) principal.getAttribute("exp");
~~~

Một converter riêng có thể được viết khi AS contract yêu cầu NumericDate Number, nhưng cần range/overflow/type checks. Không tự tin số milliseconds thành seconds.

### 18.6. Bảo vệ HMAC key

`hmacKey` phải được sinh từ nguồn ngẫu nhiên đủ mạnh và quản lý như secret riêng. Không dùng giá trị literal như `"test-secret"` trong production. Key rotation sẽ thay fingerprints; có thể chấp nhận cache MISS lại sau rotation để giảm độ phức tạp, kèm AS capacity plan.

Không log HMAC key, raw access token hoặc cache keys trong log phân quyền rộng.

## 19. Đưa caching introspector vào Spring Boot Resource Server

### 19.1. Cấu hình properties

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

# Các thuộc tính sau là custom application config minh họa,
# KHÔNG phải Spring Security cache properties tự động.
security:
  introspection-cache:
    enabled: true
    max-ttl: 15s
    clock-margin: 2s
    policy-version: orders-token-policy-v4
~~~

**Quan trọng:** `security.introspection-cache.*` không tự có tác dụng nếu ứng dụng chưa khai báo binding và wiring trong code. Tài liệu không khẳng định Spring Boot tự cache với những properties này.

### 19.2. Bean wiring với lớp validation phía trong

Pseudocode Java theo API Spring Security có builder:

~~~java
@Bean
OpaqueTokenIntrospector introspector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
        @Value("${CACHE_HMAC_KEY_BASE64}") String hmacKeyBase64,
        Clock securityClock) {

    OpaqueTokenIntrospector remote =
        SpringOpaqueTokenIntrospector
            .withIntrospectionUri(introspectionUri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();

    // Validator này là API ỨNG DỤNG, cần hiện thực tương ứng.
    OpaqueTokenIntrospector validating =
        new OrdersTokenPolicyIntrospector(
            remote,
            "https://auth.example.com",
            "https://api.example.com/orders",
            securityClock);

    return new BoundedCachingIntrospector(
        validating,
        securityClock,
        Base64.getDecoder().decode(hmacKeyBase64),
        "commerce-as",
        rsClientId,
        "https://api.example.com/orders",
        "orders-token-policy-v4",
        Duration.ofSeconds(15),
        Duration.ofSeconds(2));
}
~~~

Đây là **wiring minh họa**: cần imports, `Clock` bean và implement `OrdersTokenPolicyIntrospector` có kiểm issuer/aud/exp để build/test project. Bean custom có thể thay Boot auto-created introspector; nếu DSL `oauth2ResourceServer().opaqueToken(...)` override trực tiếp bean, phải bảo đảm chain thực sự dùng caching decorator.

### 19.3. API SecurityFilterChain không thay đổi business authorization

~~~java
@Bean
SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/orders/**")
        .sessionManagement(s -> s.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(a -> a
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(o ->
            o.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Đoạn này chỉ là phần chính liên quan token; ứng dụng có thể cần CSRF/CORS/session/Actuator/fallback chain riêng theo threat model. **Thêm cache không chuyển route `POST` thành quyền của `GET`** và không cho user xem orders của tenant khác.

### 19.4. Không nhầm `client-id` của RS với OAuth client gốc

~~~text
Configured RS introspection client-id: orders-rs-introspection
Introspection response client_id:    shop-web
~~~

RS credential chỉ chứng minh **RS có quyền hỏi AS**. `client_id` trong response mô tả OAuth client được cấp token; token audience/scope/subject còn phải được kiểm tra. Cache key dùng **RS caller identity**, không lấy nhầm `shop-web` để định danh AS introspection caller.

### 19.5. Caching wrapper của Servlet khác Reactive WebFlux

| Spring MVC/Servlet | Reactive WebFlux |
| --- | --- |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `OAuth2AuthenticatedPrincipal introspect(String)` | `Mono<OAuth2AuthenticatedPrincipal> introspect(String)` |
| Caffeine synchronous cache có thể phù hợp | Non-blocking coalescing/reactive cache cần quản lý riêng |
| Servlet thread chờ AS ở cache MISS | Không block Reactor event-loop bằng remote call hoặc locks |

Trong WebFlux, tránh gọi `.block()` trong một `Mono.map`/reactive chain để reuse đoạn mã synchronous. Có thể dùng reactive `Mono.cache(Duration)` với scope lifecycle phù hợp hoặc asynchronous cache/provider, nhưng phải chứng minh **TTL, invalidation, cancellation, negative/error handling, context**; không mặc định mọi Reactor operator cho semantics security cache đúng.

## 20. Điều hành cache an toàn: metrics, health và capacity

Cache được tạo để cải thiện hiệu năng/khả dụng, vì vậy **phải đo** xem nó có thật sự giúp hay đang che giấu lỗi security freshness.

### 20.1. Các metrics cần quan sát

| Metric gợi ý | Dùng để trả lời |
| --- | --- |
| `introspection_cache_requests_total` | Bao nhiêu requests tìm cache? |
| `introspection_cache_hit_total` | Hit ratio theo RS/issuer/context có tăng? |
| `introspection_cache_miss_total` | Miss vì token mới, expiry, evict hay invalidation? |
| `introspection_cache_evictions_total` | Memory limit/size eviction gây tăng AS calls? |
| `introspection_cache_entry_ttl_seconds` | TTL effective có vượt policy/exp không? |
| `introspection_remote_calls_total` | AS QPS thực tế đã giảm bao nhiêu? |
| `introspection_remote_latency_seconds` | AS p50/p95/p99 cho miss paths? |
| `introspection_upstream_status_total` | AS 401/403/429/5xx và timeout phân biệt? |
| `introspection_singleflight_wait_total` | Có bao nhiêu requests đợi same-key loader? |
| `revocation_visibility_lag_seconds` | Token revoked còn được dùng đến khi nào? |
| `cache_invalidation_events_total` | Các invalidation đã nhận/thực hiện? |
| `cache_policy_generation_mismatch_total` | Cache có trả old policy state không? |

Các tên là **gợi ý**, không phải Spring/Caffeine tự tạo toàn bộ. Trong metrics labels **không dùng raw token, `sub`, email, `jti` hoặc HMAC fingerprint của từng token** để tránh privacy leak/cardinality explosion.

### 20.2. Không tối ưu chỉ dựa trên hit ratio

Một cache hit ratio 99,9% có thể:

- Cung cấp latency rất tốt.
- Nhưng vẫn chấp nhận token revoked trong 5 phút.
- Hoặc map nhầm audience do key thiếu RS context.
- Hoặc giữ roles cũ sau khi nhân viên bị thu hồi quyền.

Do đó success metrics phải gồm cả **revocation/authorization correctness**, không chỉ cache speed.

### 20.3. Đo AS calls đã giảm

Ví dụ baseline:

~~~text
Before cache:
  RS RPS                     = 4000
  AS introspection QPS       = 3990
  API p95 latency            = 90 ms
  token revocation stale lag = ~1s from AS replicas

After 10s cache:
  RS RPS                     = 4000
  AS introspection QPS       = 700
  API p95 latency            = 45 ms
  revocation stale lag       = up to ~10s (+ other delays)
~~~

Các số là **ví dụ phương pháp báo cáo**, không phải benchmark. Một thay đổi có ích về hiệu năng nhưng gây lỗi revocation SLO vẫn phải xem xét lại.

### 20.4. Hit ratio breakdown

Không chỉ đo global 90%; cần phân tích theo **nhóm không chứa PII**:

- RS/service và region.
- Cấu hình low/high-risk.
- Cache tier local/shared.
- Positive/negative outcomes.
- Eviction/expiry/invalidation miss.
- Số lượng unique tokens / token reuse pattern ở dạng aggregated.

Lưu ý metrics phân vùng theo tenant/user cụ thể có thể tạo nguy cơ tiết lộ lưu lượng hoặc high cardinality; dùng aggregate categories và access controls.

### 20.5. Sức chứa memory

Một cache lưu 30.000 principals, mỗi entry có token fingerprint/claims/authorities/Java object overhead. Không thể lấy số bytes từ raw JSON làm memory cost chính xác. Cần:

- Đo heap footprint bằng profiler/staging load test.
- Chọn maximumSize/weight hợp lý, tránh GC pauses.
- Không lưu sensitive custom claims thừa.
- Giới hạn cache key cardinality và rate random-token attacks.
- Load test cache cold start và rolling deployment.

### 20.6. Health và readiness

Một RS có thể **liveness OK** nhưng introspection credential sai, khiến mọi cache miss bị AS HTTP 401. Cache hits tạm thời che outage.

Nên theo dõi:

- Liveness: process vẫn chạy.
- Readiness/dependency: khả năng xác minh token mới/thiếu cache.
- AS caller authentication error rate.
- Expiry distribution: lượng cache entries sắp hết TTL.
- Circuit breaker state và backlog.

**Không dùng production user token thật trong health probe mỗi giây**; nó có thể bị ghi log/điều phối khác. Một AS health/integration contract an toàn với test credential và token giả có phạm vi riêng phù hợp hơn nếu cần.

## 21. Case study: Shop Web, Orders và Payments dùng chung AS

### 21.1. Bối cảnh

Giả sử:

- AS tại `https://auth.example.com` phát opaque access tokens.
- `shop-web` xin token cho user qua Authorization Code + PKCE.
- Orders RS phục vụ `https://api.example.com/orders`.
- Payments RS phục vụ `https://api.example.com/payments`.
- Orders dùng introspection identity `orders-rs-introspection`.
- Payments dùng introspection identity `payments-rs-introspection`.
- Các RS có cache local hard TTL, mỗi service có risk class riêng.
- AS có token store và revoke endpoint, nhưng events có thể đến trễ.

### A. Một token dùng lại 20 lần trên Orders trong 10 giây

Token T1:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Nếu thời điểm request trước `exp` và cache TTL đủ cho 10 giây:

~~~text
No cache:
  20 requests -> ~20 AS introspection calls.

Cache (single pod, no eviction, valid TTL):
  20 requests -> ~1 AS introspection call + 19 hits.
~~~

**Lợi ích:** giảm tải AS/latency. **Điều vẫn cần:** mỗi request vẫn phải kiểm `SCOPE_orders.read` và ACL tương ứng order ID.

### B. Token T1 tới Payments

T1 chỉ có `aud=Orders`. Payments không được dùng cache positive của Orders:

~~~text
Orders cache:
  Key=(commerce-as,orders-rs-introspection,Orders,HMAC(T1))
  Result=active/authorized for Orders context

Payments cache:
  Key=(commerce-as,payments-rs-introspection,Payments,HMAC(T1))
  Result=MISS -> AS/caller policy -> reject wrong audience
~~~

**Không dùng global cache key HMAC(T1) rồi share verified principal giữa hai RS**, vì AS có thể trả different introspection responses theo caller.

### C. User logout làm AS revoke T1

~~~text
10:00:00 Orders caches active T1 until 10:00:10.
10:00:03 User logout -> AS revoke T1.
10:00:04 AS fresh result inactive.
10:00:07 Orders cached hit may remain active.
10:00:10 Cache expires, new request rechecks -> inactive.
~~~

Nếu logout yêu cầu mọi RS chặn ngay hơn 10 giây, cache policy này **không đạt** nếu không có event invalidation hoặc fresh checks. Lợi ích hiệu năng phải được đánh giá cùng security requirement.

### D. Payments refund cần trạng thái mới hơn Orders GET

Payments xử lý hoàn tiền. Nếu một token bị chiếm đoạt, cho phép sử dụng thêm 20 giây có thể rất rủi ro. Đội security có thể chọn:

~~~text
Orders GET:
  policy allows bounded positive cache.

Payments REFUND:
  policy requires fresh introspection and recent authorization check.
~~~

Đây là **policy theo độ nhạy cảm**, không phải “Payments luôn tốt hơn Orders”. Lợi ích cache tại Orders vẫn giữ được dù Payments chấp nhận chi phí AS lớn hơn.

### E. AS timeout khi cache T1 còn hạn

Orders có một entry đã xác minh còn 4 giây TTL. Nếu policy cho phép cached decisions, request hit có thể thành công mà không gọi AS. Requests bằng token mới T2 không có cache → không xác minh được → fail closed.

**Không cho phép T2 chỉ vì T1 từng active.**

### F. AS timeout sau khi T1 hết hard TTL

Một request T1 đến sau expiry; AS không sẵn sàng. Không được lấy stale `active:true` từ cache để “cứu availability”. Trả dependency error theo contract, không tạo principal mới.

### G. Một region giữ secret introspection cũ

AS rotate credential của `orders-rs-introspection`. Region A được S2, B vẫn dùng S1; B có cache HIT nên dường như vẫn khỏe. Khi cache hết TTL, B bắt đầu gặp AS HTTP 401.

**Cần monitor AS caller auth riêng và kiểm tra mỗi region**, không chỉ đo cache hit ratio/HTTP success.

### H. Rolling deployment làm cache cold

Trước rollout, 90% hits. Khi thay 50 pods cùng lúc, caches mới đều empty. AS phải xử lý một **cold-start introspection burst**. Deploy từng đợt, AS capacity plan, bounded concurrency và warmup có kiểm soát giúp giảm nguy cơ outage.

**Không warmup bằng cách tải hàng nghìn production raw tokens từ log hoặc DB sang một dịch vụ không được phép**.

### I. Attacker gửi một triệu random tokens

Negative cache cho mỗi token:

~~~text
fake-1, fake-2, ..., fake-1000000
~~~

Các tokens không lặp nên hit ratio gần zero; cache tiêu bộ nhớ. Cần rate limiting và AS-side abuse protections, không dựa hoàn toàn vào negative cache.

### J. Cache stampede ở đầu giờ

10.000 requests cùng token T1 đến khi entry vừa hết hạn. Không có single-flight, rất nhiều AS calls trùng. Single-flight per instance giảm storm; còn multi-pod bursts cần capacity plan.

### K. Invalidation đến trước response cũ

AS revoke T1 khi một lượt introspection cũ đang in-flight. Invalidation event đã được xử lý, nhưng response cũ `active:true` về sau và ghi lại cache. Đây là stale resurrection; dùng policy generation/fencing hoặc revalidation mới trước khi cache.

### L. Policy mapping đổi để giảm quyền

RS đổi rule: `orders.export` cần thêm role `DATA_EXPORTER`. Shared cache chứa principal với authority cũ `PERMISSION_EXPORT`. Nếu không invalidate/route through new mapping, các requests vẫn có thể dùng quyền cũ tới expiry.

**Không chỉ deploy code mới rồi giả định shared cache tự hiểu policy mới.**

### M. Một AS replica chưa nhận revoke

Cache hết hạn nhưng RS query một AS replica stale trả `active:true`. Re-cache state cũ theo TTL, khiến revoke lag kéo dài hơn dự kiến. Cần AS consistency/replication tests và possibly authoritative reads cho high-risk.

### N. DPoP-bound token được cache nhưng không kiểm request proof

AS response:

~~~json
{
  "active": true,
  "cnf": {"jkt": "key-thumbprint"}
}
~~~

Nếu RS cache `active:true` và bỏ qua DPoP proof cho các requests sau, token bound bị hạ xuống Bearer thông thường. Cần verify signature, method/URI, proof freshness/replay, binding với `cnf.jkt` **mỗi request**, kể cả cache HIT.

### O. Cache key không chứa tenant context

AS/RS dùng roles khác theo tenant A/B, nhưng cache key chỉ gồm token. Một kết quả giàu quyền của tenant A bị áp cho tenant B. Cần partition theo trusted context/policy hoặc không cache authorization decision tenant-specific trong introspection cache.

### 21.2. Tổng hợp case study

| Vấn đề | Cache có giúp? | Security requirement |
| --- | --- | --- |
| Nhiều requests cùng token | Có | Positive TTL ngắn, đúng scope/ACL |
| API latency bị AS RTT chi phối | Có | Context checks trên cả HIT/MISS |
| AS QPS quá cao | Có | AS HA/rate limits vẫn cần |
| AS outage vài giây | Một phần | Chỉ valid cached results trong TTL |
| Revocation cần dưới 2 giây | Cache dài làm khó | Short/no-cache, invalidation và AS consistency |
| Payment refund nhạy cảm | Có thể không nên cache | Fresh validation/transaction ACL |
| Cross-RS token reuse | Không được cache bừa | Context-separated keys |
| Random token flood | Negative cache ít giúp | Rate limiting, bounded memory |
| Role/tenant changes | Cache dễ stale | Policy generation/invalidation |

## 22. Unit và integration tests cho cache introspection

### 22.1. Tách test logic khỏi AS thật

Đối với class `BoundedCachingIntrospector` phần 18, có thể tạo fake delegate:

~~~java
AtomicInteger calls = new AtomicInteger();

OpaqueTokenIntrospector delegate = token -> {
    calls.incrementAndGet();

    return new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "iss", "https://auth.example.com",
            "aud", List.of("https://api.example.com/orders"),
            "exp", now.plusSeconds(60)
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
    );
};
~~~

Đây chỉ là **stub trả principal đã được giả định là hợp lệ** để cô lập cache behavior, không kiểm RFC 7662 `active:false`. Integration test phải dùng mock AS trả HTTP thật.

### 22.2. Test một token được dùng lặp

~~~text
Given:
  clock = 2030-01-01T12:00:00Z
  maxTtl = 10 seconds
  exp = now + 60 seconds
  same trusted issuer, audience, caller and policy version

When:
  introspect("synthetic-T1") 3 times before hard TTL

Then:
  delegate call count = 1
  each call returns trusted principal with SCOPE_orders.read
  no raw token logged
~~~

Không giả định việc gọi `principal.getName()` chứng minh authorization trên mọi order; chỉ test authentication-cache.

### 22.3. Test hard expiry

~~~text
Given:
  maxTtl=10s
  exp=now+60s

When:
  first introspect T1 at t0
  advance controllable clock to t0+11s
  introspect T1 again

Then:
  cache must not return stale entry
  delegate called again or test fails closed if AS unavailable
~~~

Với Caffeine, library expiry dùng ticker nội bộ dựa trên monotonic nanoseconds. Nếu test chỉ advance `Clock` của app nhưng không advance Caffeine `Ticker`, bạn có thể nhận một entry chưa bị evict theo ticker; ví dụ decorator có **additional wall-clock hard-expiry check** để bảo vệ. Test tốt nhất điều khiển **cả Clock và Ticker** khi cần chứng minh eviction, thay vì dùng `Thread.sleep` gây flaky tests.

### 22.4. Test giới hạn bởi `exp`

~~~text
Given:
  maxTtl=30s
  token exp = now+8s
  margin=2s

Expected:
  entry hard expiry <= now+6s
  introspect after now+6s must not return old principal
  token must never be accepted at or after actual exp
~~~

### 22.5. Test inactive và AS errors

~~~text
Mock AS responses:
  T_ACTIVE  -> HTTP 200 {"active": true, "exp": future, ...}
  T_REVOKED -> HTTP 200 {"active": false}
  AS_AUTH   -> HTTP 401 (bad RS introspection credential)
  AS_ERROR  -> HTTP 503
  AS_TIMEOUT -> network timeout

Assertions:
  T_ACTIVE: can cache verified principal
  T_REVOKED: no positive cache, no Authentication
  AS_AUTH: error category remains upstream caller failure
  AS_ERROR/TIMEOUT: no cache entry converted to active or inactive
  No raw token/basic secret in logs
~~~

### 22.6. Test cache context separation

~~~text
Same token text T1

Orders context:
  issuer=AS, caller=orders-rs, audience=Orders

Payments context:
  issuer=AS, caller=payments-rs, audience=Payments

Expected:
  cache key differs
  Orders active principal cannot authorize Payments
~~~

### 22.7. Test concurrency/single-flight

~~~text
Given:
  100 threads request T1 on cold local cache
  delegate uses controlled latch and counts invocations

When:
  release the latch after all load attempts start

Then:
  one delegate load per key in a single Caffeine cache instance
  all callers get same validated result
  no exception is cached as active
~~~

**Không suy** test một JVM chứng minh across 100 pods chỉ có một AS call. Muốn test distributed behavior phải có multi-instance/integration harness.

### 22.8. Test revoke và invalidation race

~~~text
1. Start AS introspection T1, response active=true pending.
2. Commit revoke T1 at AS.
3. Send authenticated invalidation event to RS.
4. Release old active=true response.
5. Verify it does NOT repopulate positive cache.
6. Verify new request is rejected after authoritative recheck.
~~~

Đây là một **test thiết kế production**. Wrapper Java phần 18 **chưa triển khai generation fence**, nên test này sẽ cần logic bổ sung. Không quảng cáo mẫu code có hỗ trợ instant revocation khi chưa test được case này.

### 22.9. Test security side effects

Với POST refund/export khi token sai/expired/revoked:

- Controller không được thực hiện action được bảo vệ.
- Không tạo DB mutation hoặc queue event.
- Không trả dữ liệu nhạy cảm trong error body.
- Không log token/AS Basic credential.
- Error category phản ánh đúng token-invalid, insufficient scope hay dependency outage.

HTTP 401/403 đúng nhưng **business side effect đã xảy ra** vẫn là lỗi nghiêm trọng.

## 23. Ma trận kiểm thử: hiệu năng và bảo mật phải cùng PASS

| Ca kiểm thử | Đầu vào / điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Cold cache | T1 chưa từng được cache | Gọi validating delegate/AS |
| Warm cache | T1 lặp lại trước TTL | Cache HIT, không gọi AS lần hai |
| Same token many requests | 100 concurrent requests T1 | Có single-flight trong 1 instance |
| Unique tokens | 100 unique tokens | Không nhầm principal, bounded capacity |
| 0% hit scenario | Token sử dụng một lần | Không giả định có performance gain |
| AS RTT cao | AS 100 ms nhưng cache hit | Hit path không phụ thuộc AS RTT |
| AS QPS mục tiêu | RS RPS và target hit ratio | Q_AS gần đo được, không vượt AS capacity |
| P95/P99 latency | Load realistic mix | Đo miss tail latency, không suy từ average |
| Max entries | >30k token keys | Eviction bounded, không OOM |
| Token fingerprint | Inspect cache key | Không chứa raw opaque token |
| Short HMAC key | HMAC key thiếu entropy | Reject startup/config |
| HMAC rotation | Đổi fingerprint key | Cache MISS an toàn, không reuse raw token |
| HMAC key leakage | Secret manager/access/logs | Alert/rotate theo incident policy |
| Per-context key | Orders vs Payments | Keys không colliding/reuse |
| Per-issuer key | AS-A/AS-B cùng token text | Không share active principal |
| Per-tenant key | Tenant-bound introspection response | Không reuse tenant khác |
| Policy generation | v1 → v2 | Stale authorities bị invalidated/recomputed |
| Positive cache | active=true, policy PASS | Cache verified principal trong hard TTL |
| Inactive token | active=false | Không cache positive principal |
| Malformed active | `"active":"true"` | Contract test phát hiện sai Boolean |
| AS HTTP 200 malformed JSON | Không parse được | No principal, no positive cache |
| AS HTTP 401 | RS caller credentials sai | Không cache là inactive token |
| AS HTTP 403 | Caller không có introspection rights | Fail closed |
| AS HTTP 429 | Rate limited | Backoff/rate limit, không fail open |
| AS HTTP 500 | Upstream error | Không cache negative state |
| AS timeout | No valid cache | Fail closed, availability error |
| AS timeout | Valid positive hit | Chỉ dùng trong policy/hard TTL |
| Hard TTL | Hit ngay trước TTL rồi sau TTL | Không sliding-extend |
| Token exp close | exp-now < configured TTL | Effective TTL không vượt exp-margin |
| Token exp passed | now >= exp | Từ chối dù cache vẫn có bytes |
| Exp field missing | Contract yêu cầu exp | Reject/no positive cache |
| Exp wrong type | String hoặc number khi delegate contract `Instant` | Fail closed, không cast tùy tiện |
| Clock skew | Clock advance/backwards | Hard expiry check đúng policy |
| TTL zero policy | High-risk no-cache | Không tạo positive cache |
| Jitter | Nhiều entries tạo đồng thời | Jitter chỉ giảm TTL không kéo dài |
| Cache refresh race | Token revoked while load pending | Không hồi sinh stale entry sau invalidation |
| Duplicate invalidation events | Same revoke event repeated | Idempotent, không cấp quyền |
| Missing event | Offline pod reconnect | Event replay/fallback expiry theo SLO |
| Event reordered | Old active event after revoke | Generation/sequence prevents resurrection |
| AS replica stale | AS A inactive, B active | Fail/revalidation theo consistency design |
| Revocation SLO | Revoke at AS, requests across pods | Đo lag và không vượt mục tiêu |
| Role removed | Cached principal contains role | Permission invalidation/reevaluation đúng |
| Scope changed | Old granted scope still cached | Cache state/policy contract đúng |
| DPoP token cache hit | No valid per-request proof | Deny, không reuse old proof |
| mTLS token cache hit | TLS cert mismatch | Deny |
| Wrong audience | Payments token at Orders | Deny dù cached active |
| Wrong issuer | Untrusted issuer with same token text | Deny |
| Missing ACL | User-42 requests order of user-99 | Deny, cache không bypass ACL |
| Cross-RS shared cache | Shared Redis value context mismatch | Deny |
| Redis unavailable | Local L1 miss, shared cache outage | Delegate AS hoặc fail closed theo policy |
| Local cache unavailable | Cache implementation error | Không cấp Authentication giả |
| Cold deploy burst | New pods all MISS | Bounded AS QPS, controlled rollout |
| Invalid token flood | Million unique fake tokens | Memory/rate bounded; no false active |
| Secret rotation | RS secret old vs AS | Monitoring detects caller-auth failure |
| No token leakage | Logs/metrics/HTTP error | Không chứa raw token, credentials |
| Stale principal in heap dump | Cache memory inspection | Access/retention restrictions |
| Cache policy disabled | Payment API risk policy | Fresh validation every request |
| Security fix rollout | Policy generation advanced | Old decision never grants rights post fence |
| Business side effect | Failed token to POST export | No DB/job/payment mutation |

### 23.1. Đo kết quả test theo mục tiêu, không chỉ “pass HTTP 200”

Một báo cáo thử nghiệm tốt nêu:

~~~text
AS QPS before/after
RS latency p50/p95/p99
cache hit/miss/evictions
token reuse distribution
revocation propagation p95/p99/max
AS caller-auth error rate
cache stale incidents
memory footprint/GC impact
wrong-audience/issuer rejections
negative security tests
~~~

**Không kiểm thử bằng raw production tokens trong log/HAR files**. Dùng mock AS/test tokens hoặc sandbox AS có registration riêng, scrub Basic header và form body.

## 24. Checklist production: vì sao cần cache và khi nào không nên bật

### 24.1. Giải thích được giá trị kinh tế/kỹ thuật

1. **AS QPS:** Có đo introspection calls/giây trước khi cache?
2. **Token reuse:** Có chứng cứ nhiều requests lặp cùng token trong TTL?
3. **Hit ratio:** Có ước tính realistic theo pods/regions, không chỉ một token benchmark?
4. **Latency:** Có xác định AS RTT nằm trên critical path?
5. **Tail latency:** Có đo p95/p99 trong burst/miss/outage?
6. **AS capacity:** Có đánh giá AS token store/DB/policy dependency?
7. **Cost:** Có so memory/cache ops với network/AS calls tiết kiệm được?
8. **Alternatives:** Đã cân nhắc tối ưu AS, connection pool, token lifespan, không cache hoặc kiến trúc JWT phù hợp?

### 24.2. Policy TTL và token validity

9. **Positive only after validation:** Cache chỉ lưu principal đã xác minh `active:true`?
10. **Issuer:** Expected issuer lấy từ trusted config, không từ request?
11. **Audience:** Token được giới hạn đúng RS/resource?
12. **Scope:** Cache không bỏ check `SCOPE_*` theo endpoint?
13. **Hard TTL:** Không dùng sliding-extend vô hạn?
14. **Token exp:** TTL tuyệt đối không vượt `exp` (RFC 7662)?
15. **Missing exp:** Có field contract hoặc không cache?
16. **Clock:** NumericDate/Instant được hiểu đúng và có clock margin?
17. **Risk:** High-risk endpoints có freshness policy đủ chặt/no-cache nếu cần?
18. **Negative caching:** Nếu bật, TTL/size/rate có giới hạn?
19. **Error category:** AS HTTP 401/5xx/timeout không bị cache thành token inactive?

### 24.3. Key/value security

20. **Raw token:** Không dùng token text làm Redis/cache/log key?
21. **HMAC:** Fingerprint dùng secret riêng không reuse AS introspection client secret?
22. **Context:** Key có issuer, RS caller, expected audience và tenant/policy khi phù hợp?
23. **Value minimization:** Principal metadata chỉ chứa dữ liệu cần thiết?
24. **Privacy:** Retention, backup, heap dumps, access controls được xem xét?
25. **Encryption:** Cache data-in-transit/at-rest theo policy?
26. **Multi-AS:** Không reuse principal giữa issuers và namespaces?
27. **Multi-RS:** Không reuse Orders metadata ở Payments?
28. **Policy generation:** Có invalidation/versioning khi authority mapping thay đổi?
29. **Cache integrity:** Không cho process không tin cậy ghi positive decisions?

### 24.4. Revocation và invalidation

30. **Revocation SLO:** Có mục tiêu định lượng và đo bằng tests đa region?
31. **AS consistency:** AS replicas có cập nhật revoke kịp?
32. **Push invalidation:** Events được authenticated, durable, ordered/idempotent?
33. **In-flight race:** Có generation fence chống stale resurrection nếu dùng push events?
34. **Role changes:** Thu hồi role/tenant membership có invalidation kế hoạch?
35. **TTL max:** Không vượt risk window khi invalidation event bị mất?
36. **Token lifetime:** Không làm token sống lại sau exp/revoke?
37. **Proof-of-possession:** DPoP/mTLS proofs được xác minh mỗi request kể cả cache HIT?
38. **Business ACL:** Cache authentication không bỏ qua resource/tenant ownership?

### 24.5. Reliability và concurrency

39. **Max cache size:** Có bounded memory và eviction monitoring?
40. **Single-flight:** Concurrent same-key misses không tự nhân AS QPS ngoài khả năng chịu tải?
41. **Cold start:** Deployment nhiều pods có load storm plan?
42. **TTL jitter:** Nếu dùng, jitter chỉ rút ngắn TTL không phá security bound?
43. **AS timeout:** Có finite deadline và connection pool?
44. **Retries:** Retry bounded theo lỗi và không retry vô hạn AS HTTP 401?
45. **Rate limiting:** Có ngăn random-token abuse?
46. **Cache outage:** Redis/local failure không biến thành allow-all?
47. **No stale rescue:** Entry quá hard TTL không được dùng khi AS outage?
48. **Observability:** Metrics hit/miss/AS status/revocation lag tách biệt?
49. **Runbook:** Có phương án disable cache có kiểm soát nếu phát hiện permission leakage?
50. **Change control:** TTL, policy, key rotation, invalidation và Spring Security upgrade có regression tests?

## 25. Quy trình quyết định có bật introspection cache hay không

Một decision tree có thể dùng trước khi triển khai:

~~~mermaid
flowchart TD
    START["Resource Server dùng introspection?"] -->|Không| N["Không cần introspection cache"]
    START -->|Có| NEED{"AS calls/latency là vấn đề đã đo?"}
    NEED -->|Không| WATCH["Đo baseline, chưa tối ưu quá sớm"]
    NEED -->|Có| RISK{"Action/token có yêu cầu revoke gần tức thì?"}
    RISK -->|Có| SEC["No-cache hoặc very-short TTL + proven invalidation"]
    RISK -->|Không| CONTRACT{"Có exp/issuer/audience contract đáng tin?"}
    CONTRACT -->|Không| FIX["Sửa AS-RS contract trước khi positive cache"]
    CONTRACT -->|Có| PILOT["Pilot local bounded positive cache"]
    PILOT --> TEST["Đo AS QPS, P95, revoke lag, negative tests"]
    TEST --> PASS{"Hiệu năng đạt & security SLO đạt?"}
    PASS -->|Có| PROD["Rollout canary + observability"]
    PASS -->|Không| REVISE["Giảm TTL, invalidate, tăng AS capacity hoặc tắt cache"]
~~~

### 25.1. Bảng so sánh thay thế

| Lựa chọn | Ưu điểm | Trade-off |
| --- | --- | --- |
| **Introspect every request** | Trạng thái gần AS nhất, đơn giản freshness | Tốn network/AS QPS, phụ thuộc AS |
| **Introspection positive cache** | Giảm calls/latency, hấp thụ outage ngắn | Revoke/role changes có cửa sổ stale |
| **JWT access token tự xác minh** | Không cần gọi AS cho mỗi request nếu đúng signature/claims | Revocation tức thì khó, key/claim validation phức tạp |
| **Short-lived token** | Giới hạn thời gian bị lạm dụng | Token refresh/issuance tăng và không thay revoke |
| **Push revoke invalidation** | Giảm lag nếu events được đảm bảo | Event integrity/order/reliability/race phức tạp |
| **AS capacity/HA nâng cấp** | Tăng khả năng introspect fresh mỗi request | Chi phí hạ tầng và phụ thuộc hệ thống |

**Opaque và JWT là định dạng/semantics xác minh, còn caching là lựa chọn bổ sung.** Có thể introspect JWT theo RFC 7662, và một JWT offline flow có thể cache JWKS/verification artifacts; những cache đó **không giống** positive introspection decision cache.

### 25.2. Câu hỏi kiểm tra thiết kế trước review

> Nếu người dùng bị thu hồi quyền ngay lúc này, chính xác khi nào và bằng cơ chế nào mọi Resource Server ngừng chấp nhận token của họ?

Nếu câu trả lời chỉ là “chúng tôi cache 5 phút cho nhanh”, security policy chưa đủ. Cần nói được TTL max, event propagation, AS replication, error behavior, tests và giới hạn còn lại.

## 26. Kết luận: cache để giảm việc xác minh lặp lại, không để kéo dài quyền

**Vì sao cần cache introspection?** Vì cùng một opaque access token có thể được RS xác minh hàng chục, hàng trăm lần trong một thời gian ngắn. Nếu không cache, mọi request có thể tốn một lượt mạng tới AS, tăng latency, AS QPS, database load và phụ thuộc vào đường kết nối. **Một positive cache có giới hạn** giúp reuse một quyết định token đã được xác minh trong khoảng thời gian được phép.

Nhưng cache cũng là một phần của **hệ thống kiểm soát quyền**. Nó có thể giữ `active:true` khi token đã revoked, giữ roles/scopes cũ, nhầm context giữa Resource Servers hoặc làm token sống quá `exp` nếu thiết kế sai.

Các điểm cần nhớ:

1. **Giảm tải có thể tính:** `AS QPS ≈ RPS × (1 − hit ratio)` là cách ước lượng ban đầu, không phải benchmark và không chứng minh bảo mật.
2. **Đo cả tail latency:** Hits nhanh có thể giảm average, nhưng misses và outage vẫn quyết định p95/p99; cần single-flight và bounded retries.
3. **Hard TTL là giới hạn an ninh:** RFC 7662 không cho cache response vượt `exp`; không sliding-extend quyền vô hạn.
4. **Cache đúng context:** issuer, authenticated RS caller, audience, tenant/policy generation và HMAC token fingerprint; không lưu raw Bearer token làm key.
5. **Phân biệt kết quả:** Verified positive, legitimate inactive negative, AS 401/5xx/timeout là các đường khác nhau, không cache exception thành decision.
6. **Revocation cần SLO:** cache stale có thể chấp nhận ở một số endpoints nhưng không đủ cho refund/admin; event invalidation phải chống race/stale resurrection.
7. **Không thay authorization:** Cache principal không bỏ qua scope, DPoP/mTLS proof, tenant/record ACL hoặc policy động.
8. **Fail closed:** Không có kết quả xác minh còn hợp lệ thì không cấp Authentication, dù AS không sẵn sàng.

Đường đi an toàn:

~~~text
Incoming opaque Bearer token
   -> Trusted context + HMAC fingerprint
   -> Positive cache HIT and hard TTL/exp/context valid?
        YES: verified principal
        NO: trusted AS introspection + token policy validation
              -> optionally cache positive with bounded hard TTL
   -> Per-request sender proof checks if bound
   -> Scope/route authorization
   -> Tenant/resource/business ACL
   -> Allow or deny with sanitized audit
~~~

**Cache nên được bật vì những lợi ích đã đo được, với rủi ro stale đã được chấp nhận và kiểm thử**, chứ không bật chỉ vì latency nhìn có vẻ cao. Trong một thiết kế an toàn, mỗi request được phép phải có **bằng chứng xác minh còn trong hạn và thuộc đúng resource context**.

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Section 2 response và Section 4 phân tích performance/security trade-off khi caching; **MUST NOT** cache quá `exp`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation, propagation delay và security context.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh token, OAuth roles, client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport, invalid token/insufficient scope challenges.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound token validation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): request proof validation và replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token theft, security trade-offs và defense-in-depth.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, default auth flow và custom introspector.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface contract.
- [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector`, WebFlux.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): runtime configuration và quản lý secret.
- [Caffeine — Javadoc, Expiry and Caffeine builder](https://javadoc.io/doc/com.github.ben-manes.caffeine/caffeine): `Expiry` API, variable expiration, `maximumSize`, synchronous cache.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): token authentication cache không thay business object authorization.
