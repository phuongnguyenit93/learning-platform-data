# Rate limit introspection: bảo vệ Authorization Server và Resource Server khi xác minh opaque token

Trong OAuth 2.0, **opaque access token** thường là chuỗi bí mật không chứa claims mà Resource Server (RS) có thể tự xác minh. Để biết token còn hiệu lực, chưa hết hạn hoặc bị thu hồi, có scope và audience phù hợp, RS thường gọi **Authorization Server (AS)** qua **token introspection** theo RFC 7662. Mỗi lượt gọi từ client vào API vì thế có thể phát sinh **một lượt gọi mạng thứ hai từ RS tới AS**. Nếu không kiểm soát, một đợt tăng traffic, bot gửi token ngẫu nhiên, retry storm hoặc AS chậm sẽ biến introspection thành **điểm nghẽn và điểm bị tấn công DoS**.

**Rate limit introspection** là việc giới hạn số lượt, tốc độ, burst và số lượng lời gọi introspection đồng thời, ở **cả phía RS và AS**, theo đối tượng đáng tin cậy và ngân sách vận hành. Đây không chỉ là việc trả HTTP `429`: hệ thống còn cần admission control, timeout, bounded queue, backpressure, retry budget, circuit breaker, phân bổ quota công bằng, cache có kiểm soát và hành vi **fail closed**.

Bài **“Rate limit introspection”** thuộc chương **Remote call resilience** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun tìm hiểu opaque access token, đối chiếu JWT, kiểm tra hiệu lực qua introspection và thiết kế an toàn cho scope, audience, expiration, revocation, caching và khả năng chịu lỗi. Bài này đi sâu vào cách bảo vệ **đường gọi introspection**, giữ tính chính xác của xác thực token trong lúc giới hạn tải.

> **Nguyên tắc không thương lượng:** Khi hạn mức đã cạn hoặc AS không phản hồi, RS **không có bằng chứng mới rằng token active**. Tuyệt đối không chuyển lỗi quá tải thành `active:true`, không cấp principal giả, không dùng cache positive quá hạn và không tự cho request vào API nhạy cảm. **HTTP 429 của AS khác với `200 {"active":false}`**.

**Phạm vi triển khai:** Ví dụ công nghệ chủ yếu là **Spring Boot 3.x / Spring Security 6.5+**, Java 17, Resource Server Servlet; Spring Security 7.x/WebFlux cần đối chiếu API và đặc tính non-blocking của phiên bản dự án. Những con số quota, latency và TTL trong bài là **giả định để học cách tính**, không phải thông số bắt buộc của OAuth 2.0 hay Spring Security. Tên miền `example.test` và mọi credential minh họa đều không dùng cho production.

## 1. Introspection trong kiến trúc OAuth 2.0

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant R as Orders Resource Server
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant T as Token / Grant Store
    C->>G: GET /api/orders/123 + Bearer AT1
    G->>G: Ingress rate limit / abuse controls
    G->>R: Forward authorized HTTP request
    R->>I: introspect(AT1)
    I->>I: Cache lookup, local budget, bulkhead
    I->>A: POST /introspect + RS client credential
    A->>A: Authenticate RS + caller quota
    A->>T: Check token, exp, revoked, grant, client
    T-->>A: Token metadata / state
    A-->>I: HTTP 200 active=true + metadata
    I-->>R: Verified principal
    R->>R: Check audience, scope, tenant, object
    R-->>C: Response nếu được phép
```

Introspection là **giao thức xác minh**, không phải API public để attacker hỏi tự do trạng thái token. AS phải xác thực/ủy quyền **RS caller** và giới hạn những gì caller được biết về token; RS chỉ đưa bearer token đến endpoint AS cấu hình cố định, qua kết nối TLS được xác minh.

### 1.1. Khi có 1.000 HTTP requests/s thì AS nhận bao nhiêu lượt?

Không nhất thiết là 1.000/s. Tải phụ thuộc:

```text
R = lượng request có Bearer token tới RS, requests/second
H = tỉ lệ cache hit của kết quả introspection hợp lệ (0..1)
M = số lượt introspection origin cho một request cache miss
A = số attempts trung bình trên mỗi origin call do retry

Lượng AS calls/s ≈ R × (1 - H) × M × A
```

`M` gần 1 nếu **single-flight/coalescing** hoạt động với những request đồng thời cùng token; lớn hơn nếu nhiều request cùng token đều gọi AS trong khi chưa cache kết quả. `A` lớn hơn 1 khi có retry. Đây là **mô hình ước lượng**, không thay đo metrics.

Ví dụ 10.000 Bearer requests/s, cache hit 95%, không duplicate calls, không retry:

```text
10,000 × (1 - 0.95) × 1 × 1 = 500 introspections/s
```

Nếu 5% request bị cache miss nhưng do lỗi timeout trung bình retry 2 lần:

```text
10,000 × 0.05 × 1 × 2 = 1,000 AS HTTP attempts/s
```

**Retry có thể làm AS quá tải gấp đôi chính lúc AS đang yếu nhất.** Vì vậy giới hạn tổng số attempts, không chỉ số logical requests ban đầu.

## 2. Rate limit khác concurrency limit, timeout và circuit breaker

| Cơ chế | Giới hạn thứ gì? | Ví dụ | Không tự giải quyết |
|---|---|---|---|
| **Rate limiter** | Lượt yêu cầu theo đơn vị thời gian | 300 introspections/s/RS instance | Số HTTP calls đang treo khi AS rất chậm |
| **Burst limiter** | Đợt tăng nhanh ngắn hạn | Token bucket dung lượng 120 | Tải dài hạn vượt khả năng AS |
| **Concurrency limiter / bulkhead** | Số introspection đang thực thi | 40 outbound calls đang xử lý | Traffic tích tụ sau khi calls kết thúc |
| **Bounded queue** | Số calls chờ nhận slot | 60 tasks tối đa | Tính hợp lệ token/authorization |
| **Timeout/deadline** | Thời gian chờ mỗi HTTP hop và tổng request | Read timeout 150 ms theo SLO | Retry storm nếu không giới hạn retry |
| **Retry budget** | Số nỗ lực lặp bổ sung | 0 hoặc tối đa 1 retry khi được phép | Overload kéo dài nếu nhiều nguồn vẫn retry |
| **Circuit breaker** | Tạm chặn calls đến dependency bị lỗi | Open sau ngưỡng lỗi có đo | Không tự cho phép token hợp lệ |
| **Cache introspection** | Loại bớt origin calls khi metadata còn đáng tin | 3 s positive TTL | Revocation nhất quán tức thì |
| **Single-flight** | Gộp những request đồng thời cùng lookup key | 20 requests AT1 → 1 call AS | Bot gửi 20 token giả khác nhau |
| **Ingress API rate limit** | Requests đi vào RS trước auth | Theo IP/connection/workload | Phân bổ quota AS cho nhiều RS |

**Một limiter đơn lẻ không đủ.** Token bucket cho phép tối đa số calls/s nhưng nếu AS treo 30 giây, số lượng calls đang chờ có thể tăng rất cao. Ngược lại, semaphore giới hạn đồng thời nhưng nếu AS phản hồi trong 1 ms thì vẫn có thể tạo hàng chục nghìn calls/s.

### 2.1. Deadline tổng quan

```text
Client request total deadline:
  gateway filtering
  + acquiring limiter/bulkhead slot
  + outbound AS connection/TLS
  + HTTP read and response validation
  + API authorization and business processing
  <= server request budget
```

Khi không còn đủ thời gian để retry mà vẫn trả kết quả đúng, **không retry**; trả lỗi dependency phù hợp và bảo vệ phần capacity còn lại.

## 3. Threat model: introspection là bề mặt DoS

### 3.1. Các nguồn gây quá tải

1. **Token spraying:** attacker gửi hàng nghìn chuỗi `Bearer random`; mỗi chuỗi là cache miss, làm RS gọi AS.
2. **Traffic spike hợp lệ:** đợt sale/marketing khiến nhiều client hợp lệ gọi API cùng lúc.
3. **Cache stampede:** 100 requests cùng token đến ngay trước/đúng lúc TTL hết, đều gọi AS.
4. **AS outage/slowdown:** các call treo, pool threads/sockets đầy, client retry cùng lúc.
5. **Bug client refresh:** client tự động gọi lại private API ngay khi thấy 401/429.
6. **Multi-region convergence:** nhiều RS replicas khởi động đồng thời, cache cold-start.
7. **Credential rotation sự cố:** AS từ chối RS client credential (401), nhưng ứng dụng retry mọi request.
8. **Cross-tenant starvation:** một tenant/RS client chiếm hết quota chung, ảnh hưởng tenant khác.
9. **Malicious introspection caller:** một RS credential bị lộ có thể spam endpoint trực tiếp.
10. **Oversized bearer credential:** client gửi token rất dài nhằm tiêu thụ CPU/memory/HTTP bandwidth.

### 3.2. Tài sản cần bảo vệ

| Tài sản | Rủi ro nếu rate limit sai |
|---|---|
| **Authorization Server** | CPU/DB/Redis exhaustion, queue saturation |
| **Resource Server** | Thread/connection pool exhaustion, latency tăng, OOM |
| **Token store** | Read amplification, hot key, replica lag |
| **User hợp lệ** | Bị từ chối vì bị bot chiếm quota |
| **Security state** | Fail-open hoặc dùng stale `active:true` làm token revoked được chấp nhận |
| **Privacy** | Raw token xuất hiện trong rate-limit keys, logs, dashboards |
| **Incident response** | 429, 401, 5xx bị gộp thành một lỗi “invalid_token” |

**Bảo vệ trước khi introspect và tại endpoint introspection đều cần thiết.** AS limiter không thể hoàn toàn bảo vệ thread pool của RS khỏi 100.000 requests gửi vào; RS limiter không thể bảo vệ AS trước những RS khác hoặc credential bị lộ.

## 4. Hai cấp giới hạn: RS egress và AS ingress

```mermaid
flowchart LR
    C[Clients & Bots] --> G[Gateway inbound limiter]
    G --> R[RS Bearer filter]
    R --> K{Validated introspection cache?}
    K -->|Hit, within TTL| V[Authorization policy]
    K -->|Miss| L{RS egress budget + bulkhead}
    L -->|No| F[Fail closed - dependency busy]
    L -->|Yes| A[AS introspection endpoint]
    A --> Q{Authenticated caller quota}
    Q -->|429| F
    Q -->|Allowed| T[Token / grant store]
    T --> S{active and policy data}
    S -->|true| V
    S -->|false| X[Invalid token, no principal]
```

### 4.1. RS ingress limiter

Giới hạn request đến gateway/RS **trước khi** tạo Bearer authentication call khi có thể. Chỉ dùng những thuộc tính đáng tin ở thời điểm này:

- Source network/IP có thể giúp chống bot, nhưng nhiều user sau NAT có thể bị ảnh hưởng.
- Workload identity được xác minh ở mTLS/service mesh, nếu có.
- Route/path template và HTTP method.
- Connection/account/session identifier nếu đã được **xác thực trước đó** bởi cơ chế khác.

**Không lấy `sub`, `client_id`, `tenant_id` trực tiếp từ opaque token chưa introspect**, vì token chưa có claims được xác minh. Không tin `X-User-Id` hoặc `X-Tenant` do client tự gửi làm cơ sở cấp quota.

### 4.2. RS egress limiter

Giới hạn **thật sự những lời gọi outbound introspection** đến AS, không chỉ request vào API. Sau cache hit, không dùng quota egress. Nếu có retry, **mỗi retry phải tiêu tốn quota**, để retry không đi vòng qua limiter.

### 4.3. AS ingress limiter

Tại AS, trước khi truy vấn token store:

1. Xác minh TLS và caller authentication của RS (Basic, mTLS hoặc profile tương ứng).
2. Phân loại caller `introspection_client_id` / service identity đáng tin.
3. Áp quota caller + global protection + concurrency.
4. Chỉ thực hiện token lookup nếu được phép.
5. Trả `429` khi caller vượt policy, có thể kèm `Retry-After`.
6. Giữ response error ngắn và không tiết lộ metadata token.

**Quota cho RS caller không thay token authorization.** Ngay cả caller đang trong hạn mức vẫn không được introspect tùy ý token của tenant/audience khác nếu AS policy không cho phép.

## 5. Chọn khóa quota: biết thông tin nào trước xác thực?

| Vị trí | Khóa phù hợp | Khóa không nên tin |
|---|---|---|
| Gateway trước auth | Source IP/ASN, route, connection, verified mesh identity | `sub`/scope do raw token hoặc header tự khai |
| RS trước introspection | API instance, upstream identity đáng tin, issuer/AS cấu hình, route | `client_id` hoặc `aud` parse từ raw opaque AT |
| RS sau validated cache hit | Verified subject/client/tenant theo hạn cache | Stale claims ngoài TTL |
| AS sau caller auth | Introspection client ID/cert identity, global budget, token-store partition | Raw IP duy nhất của shared NAT làm quota tuyệt đối |
| AS sau xác minh token | Verified token family/grant/tenant nếu cần thống kê | Token random string làm mỗi request có bucket riêng |

### 5.1. Tránh unbounded per-token rate-limit keys

Nếu attacker gửi 1 triệu token giả và hệ thống tạo **một Redis key cho mỗi raw token**, kẻ tấn công có thể gây memory explosion ngay cả khi các token không hợp lệ.

Nguyên tắc:

- **Giới hạn global/caller trước** khi tạo per-token state.
- Chỉ dùng per-token limiter/cache với **HMAC fingerprint** khi có lý do, key TTL, cardinality cap và key management.
- Không dùng raw bearer token trong Redis key, metric labels, traces hoặc HTTP access logs.
- Không biến token fingerprint thành identity đáng tin khi chưa verify.

### 5.2. Fairness theo tenant/consumer

Nếu một AS dùng chung cho Orders, Payments và Inventory, một quota global 1.000/s có thể bị Orders chiếm hết. Có thể phân bổ:

```text
AS safe global budget:     1,000 introspections/s
Orders reserved:             300/s
Payments reserved:           300/s
Inventory reserved:          200/s
Shared spare capacity:       200/s
```

**Đây là số ví dụ**. Trong production, chính sách có thể dùng weighted fair queueing, hierarchical token bucket và quyền mượn phần capacity chưa dùng, nhưng cần đảm bảo tenant/client bị lỗi không gây starvation cho các dịch vụ quan trọng.

## 6. HTTP status: 200 active:false khác 429 Too Many Requests

### 6.1. Token không hợp lệ, introspection vẫn xử lý thành công

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

Đây là phản hồi hợp lệ của RFC 7662 cho token không được xác nhận active; RS không được tạo authenticated principal.

### 6.2. AS từ chối lượt introspection vì quota

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 2
Cache-Control: no-store

{"error":"rate_limited"}
```

**429 không phải token invalid**. AS chưa hoàn tất xác minh token trong lượt gọi này; RS không được trả `OAuth2AuthenticatedPrincipal` cũng không mặc định coi token đã revoked.

### 6.3. RS bị quá tải và không thể xác minh token

Ví dụ về **API contract do hệ thống thiết kế**, không phải default chung của Spring Security:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 1
Cache-Control: no-store

{"code":"AUTH_DEPENDENCY_BUSY","request_id":"req-123"}
```

HTTP `503` có thể phù hợp khi **backend introspection dependency bị quá tải**; HTTP `429` tại **client-facing gateway** phù hợp khi chính client đã vượt hạn mức request API. Không truyền nguyên trạng quota AS của một shared RS caller ra mọi client vì nó dễ gây hiểu nhầm hoặc tiết lộ thông tin hạ tầng.

### 6.4. Bảng phân loại lỗi

| Kết quả AS | Nghĩa | RS cần làm |
|---|---|---|
| `200 {"active":true,...}` | Token active theo AS | Kiểm tra `aud`, `scope`, `exp`, domain permissions |
| `200 {"active":false}` | Token không được xác minh active | Reject authentication, thường 401 |
| `401` từ AS | Credential của **RS caller** sai/không được phép | Fail closed; cảnh báo vận hành, không đổ lỗi cho user AT |
| `403` từ AS | Caller không đủ quyền introspect | Fail closed; kiểm tra policy |
| `429` từ AS | Caller/token-store vượt hạn mức | Không tạo principal; bounded retry hoặc trả service error |
| `500/503` từ AS | AS lỗi/hạ tầng quá tải | Fail closed, circuit breaker phù hợp |
| TCP/TLS/timeout | Không có xác minh đáng tin | Fail closed |
| JSON schema lỗi | Response không tin cậy | Fail closed, không tự tạo metadata |

**Không catch mọi exception rồi ném `BadOpaqueTokenException("invalid_token")`.** Việc đó làm 429/timeout bị báo sai thành token của user hết hạn, gây re-login storm và che giấu nguyên nhân lỗi AS.

## 7. Hiểu đúng `Retry-After`

HTTP `429` thuộc **RFC 6585**. Server **có thể** gửi `Retry-After` để nói caller nên chờ bao lâu. Theo **RFC 9110**, giá trị là:

```http
Retry-After: 3
```

hoặc một **HTTP-date**, ví dụ:

```http
Retry-After: Fri, 01 Jan 2027 00:00:00 GMT
```

Đừng chỉ parse `Retry-After` bằng `Integer.parseInt` mà bỏ qua dạng HTTP-date. Trong thực tế:

1. Parse **`delay-seconds` là số nguyên không âm**, hoặc parse HTTP-date theo chuẩn.
2. Giới hạn mức chờ tối đa theo chính sách và remaining deadline.
3. Không dùng giá trị quá lớn để giữ thread request chờ nhiều phút.
4. Khi thiếu header, dùng fallback backoff có giới hạn/đo được hoặc trả lỗi nếu không còn budget.
5. Với HTTP-date, xét clock skew và không chờ thời điểm đã qua.
6. Không để tất cả RS replicas retry vào **cùng một giây**: thêm jitter và quota attempts.

**`Retry-After` chỉ là tín hiệu điều phối**, không phải bằng chứng rằng token sau thời gian chờ sẽ active. Request retry phải xác minh lại, không reuse authenticated principal chưa được chứng thực.

## 8. Token bucket: giới hạn rate và cho phép burst hợp lý

**Token bucket** gồm dung lượng `B` (burst) và tốc độ nạp `r` tokens/s. Mỗi lượt introspection phải lấy 1 quota token:

```text
available = min(B, old_tokens + elapsed_seconds × r)

if available >= 1:
    available -= 1
    ALLOW outbound introspection
else:
    REJECT / WAIT ONLY IF remaining deadline permits
```

Ví dụ bucket capacity = 100, refill = 40 tokens/s:

- Sau thời gian nhàn rỗi, RS có thể gửi tối đa **100 calls nhanh liên tiếp**, nếu không bị concurrency/global limiter chặn.
- Sau khi bucket cạn, trung bình chỉ nạp lại **40 permits/s**.
- Khoảng burst 100 calls không có nghĩa AS chịu được 100 calls đồng thời; cần bulkhead.

### 8.1. Những thuật toán khác

| Thuật toán | Ưu điểm | Nhược điểm |
|---|---|---|
| **Fixed window counter** | Dễ triển khai trong Redis | Có thể burst gấp đôi ngay ranh giới hai cửa sổ |
| **Sliding log** | Chính xác thời điểm từng request | Tốn memory/CPU nếu lưu từng event |
| **Sliding window counter** | Cân bằng chi phí và độ mượt | Tính gần đúng, cần đồng bộ counter |
| **Token bucket** | Phù hợp lưu lượng có burst ngắn | Cần refill state và monotonic time |
| **Leaky bucket / paced queue** | Làm phẳng outbound traffic | Tăng độ trễ, cần bounded queue và deadline |
| **Concurrency semaphore** | Chống calls đang treo | Không tự giới hạn calls/s |

Không có thuật toán nào loại bỏ nhu cầu **circuit breaker, TTL cache, fair quota và bảo vệ đa lớp**.

## 9. Ước lượng năng lực AS trước khi đặt quota

### 9.1. Công thức cơ bản

Đặt:

```text
R_total  = tổng Bearer requests/s vào tất cả RS
H        = validated positive/negative cache hit ratio thực tế
C        = số token-miss coalesced calls trung bình mỗi request miss
A        = expected attempts per AS logical call (>= 1)
Q_AS     = introspection HTTP attempts/s

Q_AS ≈ R_total × (1 - H) × C × A
```

`C` gần 1 nếu không có duplicate amplification; **không được giả định `C<1` cho mọi traffic**, vì bot có thể gửi token duy nhất để mọi request miss. Đo riêng **valid requests**, **invalid distinct tokens**, **cold-cache traffic** và **retries**.

### 9.2. Little's Law cho concurrency

Ở trạng thái ổn định:

```text
L ≈ λ × W

L = số introspection calls đang thực thi trung bình
λ = AS calls/second
W = thời gian một call, tính bằng giây
```

Ví dụ 800/s × 0,050 s = **40 concurrent calls trung bình**. Nếu AS chậm lên 0,500 s, cùng tải cần **400 concurrent calls**. Đây là lý do có semaphore/bulkhead và timeout.

Đừng dùng chỉ trung bình để đặt giới hạn; cần dựa trên **latency p95/p99, connection pool capacity và headroom**, đo tải burst và sự khác nhau giữa các AZ/regions.

### 9.3. Tránh cộng quota per instance vượt AS global budget

Nếu AS chỉ chịu được 1.200/s và có 12 RS instances, cấu hình mỗi instance 300/s có thể tạo:

```text
12 × 300 = 3,600 calls/s  (vượt AS budget 3 lần)
```

Cần phân bổ per-instance theo autoscaling hoặc dùng **distributed quota** có kiểm soát:

```text
global AS budget = 1,200/s
12 instances × 80/s = 960/s
headroom 240/s cho burst/service khác
```

Đây là ví dụ tính toán. Autoscaling làm số instances thay đổi, nên một static per-pod quota có thể gây tổng tải vượt khả năng AS. Theo dõi `global AS outbound attempts` và có limiter phía AS làm hàng rào cuối.

## 10. Spring Security: giới hạn outbound ngay tại `OpaqueTokenIntrospector`

Spring Security sử dụng giao diện:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Đây là chữ ký rút gọn để giải thích. Một implementation chuẩn, ví dụ `SpringOpaqueTokenIntrospector`, gửi token đến AS rồi trả `OAuth2AuthenticatedPrincipal` **khi token được xác minh hợp lệ**. Tùy biến an toàn nhất để thêm rate limit là **decorator**: kiểm tra admission trước khi delegate.

**Không tự tạo `DefaultOAuth2AuthenticatedPrincipal` khi limiter từ chối.** Trả principal là cách báo cho provider rằng token đã được xác minh và có thể trở thành Authentication; đây sẽ là lỗi fail-open nghiêm trọng.

### 10.1. Ví dụ Java 17: token bucket + semaphore, không queue

Đây là một **sample class hoàn chỉnh cho logic admission cục bộ**. Nó có limiter theo số calls/s và maximum concurrency, hoạt động fail-closed. Nó **không** tự cấu hình HTTP timeout, retry, cache hay chuyển lỗi thành 503; những phần đó phải bổ sung ở tầng tích hợp.

```java
package com.example.orders.security;

import java.util.Objects;
import java.util.concurrent.Semaphore;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class RateLimitedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Semaphore inFlight;
    private final TokenBucket bucket;

    public RateLimitedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            int maxConcurrentCalls,
            double callsPerSecond,
            int burstCapacity) {
        this.delegate = Objects.requireNonNull(delegate);
        if (maxConcurrentCalls <= 0) {
            throw new IllegalArgumentException("maxConcurrentCalls must be > 0");
        }
        this.inFlight = new Semaphore(maxConcurrentCalls);
        this.bucket = new TokenBucket(callsPerSecond, burstCapacity);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Không block request thread khi không có concurrency slot.
        if (!inFlight.tryAcquire()) {
            throw new OAuth2IntrospectionException(
                "INTROSPECTION_CONCURRENCY_LIMIT");
        }
        try {
            // Quota tính cho lần gọi ra AS, bao gồm attempts sau retry.
            if (!bucket.tryAcquire()) {
                throw new OAuth2IntrospectionException(
                    "INTROSPECTION_RATE_LIMIT");
            }

            // Chỉ delegate tin cậy mới được trả verified principal.
            return delegate.introspect(token);
        } finally {
            inFlight.release();
        }
    }

    private static final class TokenBucket {
        private final double ratePerSecond;
        private final double capacity;
        private double tokens;
        private long lastRefillNanos;

        private TokenBucket(double ratePerSecond, int burstCapacity) {
            if (!Double.isFinite(ratePerSecond) || ratePerSecond <= 0) {
                throw new IllegalArgumentException("Invalid refill rate");
            }
            if (burstCapacity <= 0) {
                throw new IllegalArgumentException("Invalid burst capacity");
            }
            this.ratePerSecond = ratePerSecond;
            this.capacity = burstCapacity;
            this.tokens = burstCapacity;
            this.lastRefillNanos = System.nanoTime();
        }

        private synchronized boolean tryAcquire() {
            long now = System.nanoTime();
            double seconds = Math.max(
                0.0, (now - lastRefillNanos) / 1_000_000_000.0);
            tokens = Math.min(
                capacity, tokens + seconds * ratePerSecond);
            lastRefillNanos = now;

            if (tokens < 1.0) {
                return false;
            }
            tokens -= 1.0;
            return true;
        }
    }
}
```

### 10.2. Đọc đúng semantics của ví dụ

- `Semaphore.tryAcquire()` không queue và không đợi, tránh tích tụ threads khi AS chậm.
- `TokenBucket` dùng **`System.nanoTime()` đo khoảng thời gian**, không dùng wall clock có thể đổi do NTP.
- Cả kiểm tra số tokens và giảm tokens nằm trong `synchronized` để atomic **trên một JVM**.
- Limiter từ chối bằng `OAuth2IntrospectionException`, **không return principal**, không gọi AS.
- `finally` trả semaphore kể cả khi AS timeout/ném exception.
- `burstCapacity` là số attempts có thể chạy nhanh, không phải lời hứa về số calls đồng thời.
- Token bucket được **khởi tạo đầy bucket**; lúc nhiều pod vừa start có thể sinh aggregate cold-start burst.
- Đây là **local limiter**: nếu có 20 pod, mỗi pod có bucket riêng, tổng outbound có thể gấp 20 lần.

### 10.3. Cần bổ sung gì trước khi chạy production?

1. Giới hạn **kích thước token** sớm ở Bearer parser/gateway, không để chuỗi dài bất thường tới AS.
2. Dùng **bounded outbound HTTP connection pool** và timeouts phù hợp.
3. Với multi-pod, triển khai quota toàn cụm hoặc đảm bảo per-pod quota **đã tính autoscaling**.
4. Cấu hình **metrics riêng** cho `RATE_LIMIT` vs `CONCURRENCY_LIMIT`.
5. Nếu bổ sung retries, mỗi attempt vẫn phải qua admission limiter.
6. Phân loại exception tại **security filter layer** để không nhầm overload với invalid bearer; kiểm tra HTTP status thực tế.
7. Cho phép rate/burst được cập nhật qua config được kiểm soát, có rollout/canary.
8. Tránh tạo một limiter instance mới **cho từng request/token**: phải dùng chung component trong vòng đời RS process.

**Không tuyên bố code trên tự trả HTTP 503.** `OAuth2IntrospectionException` có thể được authentication provider/filter phiên bản đang dùng xử lý thành lỗi khác; API contract cần được cài đặt và kiểm thử ở đúng lớp.

## 11. Đăng ký decorator vào Spring Boot Resource Server

Ví dụ cho **Spring Security 6.5+**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}

app:
  introspection:
    local-rate-per-second: 80
    local-burst: 120
    max-in-flight: 32
```

Ví dụ bean:

```java
package com.example.orders.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${app.introspection.local-rate-per-second}")
            double callsPerSecond,
            @Value("${app.introspection.local-burst}")
            int burst,
            @Value("${app.introspection.max-in-flight}")
            int maxConcurrent) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new RateLimitedOpaqueTokenIntrospector(
            delegate, maxConcurrent, callsPerSecond, burst);
    }
}
```

Khi khai báo `OpaqueTokenIntrospector` bean, Spring Boot có thể **back off auto-configuration bean mặc định** và dùng bean tùy chỉnh. Vì vậy `delegate` **phải thật sự xác minh với AS**, không chỉ tạo principal từ chuỗi token. Trong filter chain tùy chỉnh:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
}
```

Đây là **cấu hình authentication tối thiểu**; production cần audience/scope/object authorization. Nếu đã có custom `OpaqueTokenIntrospector` kiểm tra `aud` và `exp`, nên **chain các decorators** theo một thứ tự rõ ràng thay vì tạo nhiều bean cùng kiểu gây ambiguity:

```text
Bearer request
  -> validated cache (nếu policy cho phép)
  -> single-flight (nếu có)
  -> RS egress admission limiter + bulkhead
  -> trusted HTTP introspector
  -> verified audience/scope/expiration/tenant policy
  -> Authentication
```

**Một bẫy thứ tự:** Nếu cache chứa principal **chưa được kiểm tra audience** và cache dùng chung giữa Orders/Payments, RS có thể chấp nhận token sai resource. Hãy xác minh resource policy trước khi cấp quyền và thiết kế cache key theo issuer/resource/policy version.

### 11.1. Spring Security version

`SpringOpaqueTokenIntrospector.withIntrospectionUri(...).clientId(...).clientSecret(...).build()` là builder được tài liệu Spring Security 6.5 ghi nhận. Nếu dùng Spring Security 6.0–6.4, không sao chép API 6.5 rồi nghĩ lỗi compile là do YAML; dùng API của phiên bản tương ứng. Boot 4/Security 7 có thể đổi package/starter; kiểm tra dependency BOM.

### 11.2. WebFlux cần giải pháp không blocking

`OpaqueTokenIntrospector` là API đồng bộ cho Servlet. Với **WebFlux**, dùng `ReactiveOpaqueTokenIntrospector` và limiter/concurrency non-blocking với Reactor operators/transport client phù hợp. Không nhét `Semaphore.tryAcquire` chặn thread rồi gọi `RestTemplate` trên event loop hoặc dùng `Thread.sleep` trong reactive pipeline.

## 12. Redis quota phân tán cho nhiều RS instances

Nếu RS có hàng chục replicas, một limiter chỉ sống trong JVM **không tạo quota toàn cụm**. Redis có thể lưu counter/token bucket chung, nhưng phải đảm bảo thao tác **atomic** và có chiến lược Redis outage.

### 12.1. Fixed-window demo với Lua

Ví dụ này là **một primitive giới hạn theo cửa sổ**, không phải giải pháp cuối cùng cho mọi traffic pattern. `KEYS[1]` do caller tạo theo **issuer + authenticated RS identity + epoch window** sau khi chọn key namespace an toàn.

```lua
-- KEYS[1] = rate-limit key, ví dụ rl:introspection:orders-rs:20270101000001
-- ARGV[1] = max requests per window
-- ARGV[2] = key TTL in seconds
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not limit or limit < 1 or not ttl or ttl < 1 then
    return redis.error_reply("invalid limiter configuration")
end
local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
if count <= limit then
    return {1, count}
else
    return {0, count}
end
```

**Ưu điểm:** `INCR` và `EXPIRE` nằm trong một Lua script atomic đối với key. **Giới hạn:** fixed window có burst ở ranh giới; key phải có TTL; source epoch-window có thể bị clock skew; script không giới hạn số HTTP calls đang treo; Redis cluster/sharding và caller key design phải được review.

**Không dùng raw AT làm `KEYS[1]`.** Với AS, nên giới hạn theo verified **introspection caller identity** và global budget; với RS trước introspection, dùng configured issuer/RS instance/service ID hoặc trusted upstream identity.

### 12.2. Phân phối quota an toàn

| Thiết kế | Ưu điểm | Rủi ro |
|---|---|---|
| Local per-JVM token buckets | Nhanh, không thêm dependency | Tổng quota tăng khi autoscale, burst khi cold start |
| Redis global counter/token bucket | Giới hạn toàn cụm | Thêm RTT, Redis outage/hot key, false sharing |
| AS-side per-client throttling | Quyền kiểm soát cuối ở AS | RS đã tốn thread/network trước khi bị 429 |
| Hierarchical quota (local + global) | Có bảo vệ nhanh tại RS và trần cuối ở AS | Phức tạp trong đồng bộ/chỉnh quota |
| Service mesh/gateway quota | Có chính sách dùng chung nhiều API | Không được bỏ OAuth caller/client auth và token policy |

**Không để sự cố Redis limiter dẫn tới mở giới hạn vô hạn.** Một policy có thể chọn:

- Fail-closed đối với đường rất nhạy cảm: không có quota decision đáng tin thì không gọi AS.
- Fallback tới **local quota rất bảo thủ**, có giới hạn rõ, nếu risk policy cho phép và AS cũng có limiter riêng.
- Không được “Redis down → permit all” khiến đúng lúc outage AS bị đánh sập.

### 12.3. Quota theo nhiều cấp

```text
AS request is allowed only if:
  authenticatedRSClientBucket has permit
  AND globalASBucket has permit
  AND AS concurrency bulkhead has slot
```

Khi cần **all-or-nothing** admission nhiều buckets, implement atomic check-and-decrement hoặc rollback chính xác. Nếu check bucket A rồi bucket B thất bại nhưng vẫn tiêu A, đó là chính sách **có thể được chọn** nhưng cần hiểu tradeoff; không quảng cáo là một phép cấp quyền quota atomic hoàn hảo.

## 13. Single-flight: ngăn cache stampede trên cùng token

Giả sử 60 request cùng mang AT1 đến 1 RS instance ngay lúc positive cache hết hạn. Nếu mỗi request đều gọi AS:

```text
60 inbound requests for AT1
    -> 60 introspection POSTs
```

Một cơ chế **single-flight/coalescing** có thể gộp:

```text
60 inbound requests for AT1
    -> 1 in-flight introspection
    -> 60 waiting requests share verified result, if still valid
```

Điều kiện an toàn:

1. Chỉ gộp request **cùng trusted issuer, resource/policy context** và token fingerprint.
2. Dùng HMAC-based lookup key hoặc cache key có bảo vệ, không lưu raw token trong telemetry.
3. **Leader** vẫn qua limiter/bulkhead và AS.
4. Follower có **deadline**; không chờ vô hạn.
5. Nếu leader nhận `429`/`500`/timeout, **không tự biến thành `active:true`** cho followers.
6. Bảo đảm in-flight entry được xóa khi thành công/thất bại/cancellation.
7. Tránh giữ response chứa raw token/PII vượt lifetime của in-flight task.
8. Nếu kết quả có sender constraint, **mỗi HTTP request vẫn phải kiểm tra proof/cert** dù chung introspection metadata.

**Single-flight chỉ giúp cùng token.** Attacker dùng 1.000 token ngẫu nhiên khác nhau vẫn tạo 1.000 distinct keys, vì vậy global/caller rate limit vẫn bắt buộc.

## 14. Retry: tại sao mặc định ít hoặc không retry lại an toàn?

Introspection là operation tra cứu, thường có tính đọc, nhưng HTTP `POST` có thể sinh audit/quotas và không phải mọi AS đều bảo đảm mọi trường hợp retry vô tác dụng phụ. Cân nhắc retry **có điều kiện** cho transport/transient error:

| Kết quả | Có nên retry tự động? | Lý do |
|---|---|---|
| `200 active:true` | Không | Đã có kết quả |
| `200 active:false` | **Không** | AS đã đánh giá token inactive |
| `400` malformed request | **Không** | Sửa client config/request |
| `401/403` introspection caller | **Không** | Credential/policy không đúng; retry không sửa secret |
| `429` | Có thể, nhưng rất hạn chế | Tôn trọng `Retry-After` và deadline/budget |
| `500/502/503/504` | Có thể nếu có remaining budget | Lỗi tạm thời, chống retry amplification |
| Connect/read timeout | Có thể nếu policy cho phép | Không biết AS có xử lý request; hạn attempts |
| TLS cert/hostname invalid | **Không** | Vấn đề trust/security, không chữa bằng retry |
| JSON schema invalid | **Không** | Contract drift, retry thường vô ích |

### 14.1. Retry budget cấp request và cấp hệ thống

Ví dụ **chính sách minh họa**, không bắt buộc:

```text
per_request_max_attempts = 2   # 1 initial + 1 optional retry
retry_eligible_statuses  = {429, 502, 503, 504, connect_timeout}
retry_budget_global      = 5% of original successful admissions
retry_backoff            = capped exponential + full jitter
total_authn_deadline     = configured per API
```

Nếu đã hết deadline hoặc global retry budget, **không retry**. Đặc biệt **`Retry-After: 30` với 200 ms remaining deadline** không có nghĩa giữ request open 30 giây; trả error và để client thử lại theo chính sách.

### 14.2. Jitter tránh synchronized retries

Không nên:

```text
All 200 RS instances get 429 at 10:00:00.
Each sleeps exactly 1 second.
All retry at 10:00:01.
AS receives another 200-call spike.
```

Cần randomized backoff trong giới hạn deadline, **không cho tất cả instances cùng nhịp**. Với RPC nhanh, thường tốt hơn trả lỗi sau một retry có kiểm soát thay vì giữ toàn bộ request threads chờ.

### 14.3. Retry vẫn tính quota

Trong limiter ví dụ mục 10, nếu retry được triển khai **bên trong `delegate`** mà không quay qua outer `RateLimitedOpaqueTokenIntrospector`, quota chỉ tính 1 request nhưng phát 2 HTTP attempts. Do đó:

```text
WRONG:
    limiter.acquire(1)
    delegate.with_internal_retries(max=3)

BETTER:
    for each actual outbound attempt:
        retryBudget.check()
        limiter.acquire(1)
        bulkhead.acquire(1)
        HTTP POST /introspect
```

Ví dụ Java ở mục 10 cố tình **không retry**, nên không có vấn đề bypass quota. Khi bổ sung retries, cần thay đúng cấu trúc để **mỗi HTTP attempt đều bị giới hạn**.

## 15. Circuit breaker: bảo vệ AS nhưng không mở quyền

Circuit breaker theo dõi **lỗi hạ tầng** như timeout/5xx, không coi `200 active:false` là lỗi AS. Một mô hình:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Tỉ lệ transport errors vượt ngưỡng
    Open --> HalfOpen: Hết thời gian chờ đã định
    HalfOpen --> Closed: Probe thành công theo policy
    HalfOpen --> Open: Probe lỗi
```

| Trạng thái | Hành vi outbound | Hành vi authentication |
|---|---|---|
| **Closed** | Cho phép khi còn rate/concurrency budget | Introspect thật hoặc cache còn hạn |
| **Open** | Chặn calls mới trong thời gian ngắn | Fail closed khi không có verified cache |
| **Half-open** | Chỉ cho một số probe rất nhỏ | Không dùng probe failure làm bằng chứng token inactive |

**Không mở circuit chỉ vì có nhiều token giả trả `active:false`.** Đó là traffic/rate abuse, không phải AS outage. Nếu circuit breaker tính lỗi từ `BadOpaqueTokenException`, attacker có thể ép mở circuit để gây denial of service.

### 15.1. Probe có thể gây side effect/PII

Một health probe cho AS introspection cần credential test/monitoring đúng quyền và cách đánh giá endpoint phù hợp. Không lấy raw AT của user từ production logs để “thử xem AS khỏe chưa”. `/actuator/health` của RS trả 200 **không chứng minh AS introspection còn sẵn sàng**; có thể xây synthetic flow kiểm soát riêng.

## 16. Positive cache: giảm calls nhưng phải chấp nhận revocation window

RFC 7662 cho phép Resource Server cache introspection response để giảm tải AS, nhưng nhấn mạnh **đánh đổi giữa hiệu năng và độ mới của thông tin xác thực**. Trong mục 4 của RFC 7662, nếu response có `exp`, **không được cache vượt thời gian expiration đã công bố**.

### 16.1. Công thức TTL tối đa

```text
positive_ttl_seconds =
    min(configured_positive_cache_ttl,
        max(0, token_exp_epoch_seconds - now_epoch_seconds))
```

Giả sử policy cache = 5 giây:

| Token còn hạn | Cache TTL tối đa | Ghi chú |
|---|---|---|
| 120 giây | 5 giây | Được cache theo policy |
| 3 giây | 3 giây | Không vượt `exp` |
| 0 giây | 0 giây | Không dùng cache positive |
| `exp` thiếu | Tùy contract riêng | Không tự giả định token vô hạn |

Để ứng dụng quyền nhạy cảm, có thể yêu cầu `exp` bắt buộc, không cache hoặc đặt TTL cực ngắn. **Không lấy số 5 giây ví dụ làm chuẩn OAuth.**

### 16.2. Quá tải không cho phép “serve stale”

```text
t0    introspect AT1 -> active=true, exp t+120s
t1    cache positive trong 5s
t3    AS revoke AT1
t5    cache TTL hết
t5+   AS trả 429 hoặc timeout
```

**Không được cấp quyền dựa vào cache đã hết TTL vì AS đang quá tải.** Chỉ có thể sử dụng verified result **còn trong TTL hợp lệ**, với revocation window đã được tổ chức chấp nhận. Khi không có verified result còn hạn, request phải fail closed.

### 16.3. Cache theo principal hay theo auth decision?

Nếu cache chỉ lưu `active=true` mà không có `aud` và scope cần thiết, RS có thể tạo Authentication rồi bỏ lỡ authorization. Nếu cache lưu `OAuth2AuthenticatedPrincipal` đã được validate, cần ràng buộc **issuer, audience, client context và policy version**. Cả hai kiểu đều phải tôn trọng `exp`, revocation, changes to client/grant/user state và không chứa raw AT không cần thiết.

**Sender-constrained token:** cache metadata `cnf` không thay kiểm tra DPoP proof hoặc mTLS certificate của **mỗi request**. Một cached positive introspection result không biến PoP token thành bearer thuần.

### 16.4. Caching và limiter phải là một thiết kế thống nhất

```mermaid
flowchart TD
    R[Bearer request] --> P[Pre-auth abuse controls]
    P --> H{Valid cache hit within TTL?}
    H -->|Yes| A[Audience, scope, sender, domain checks]
    H -->|No| S{Single-flight leader?}
    S -->|Follower| W[Bounded wait for leader]
    S -->|Leader| L{Rate + concurrency permits?}
    L -->|No| D[Fail closed or conservative service error]
    L -->|Yes| I[Trusted AS introspection]
    I --> V{Verified active + metadata?}
    V -->|Yes| C[Cache only within expiry & policy]
    C --> A
    V -->|No / error| E[Reject or classify AS failure]
    W --> V
```

Follower không bypass validation; nó chỉ dùng **cùng verified result từ leader** khi kết quả và policy context thực sự giống nhau. Cần giới hạn số followers và thời gian chờ để tránh memory exhaustion.

## 17. Negative caching: rủi ro với token vừa phát hành

AS có thể trả `{"active":false}` vì token không tồn tại, đã revoke, expired hoặc do replica chưa thấy token vừa được cấp. **Cache negative** quá lâu có thể làm một AT hợp lệ vừa phát hành tiếp tục bị từ chối.

### 17.1. Tại sao `active:false` không nên cache như 429?

| Tình huống | Có phải kết quả token không active? | Chính sách |
|---|---|---|
| `200 active:false` | Có, trong phạm vi AS caller/context | Có thể negative-cache cực ngắn nếu replication policy cho phép |
| HTTP `429` | **Không** | Không lưu như negative token verdict |
| HTTP `401` từ AS | **Không** | Caller credential/config lỗi; không negative-cache token |
| HTTP `503`/timeout | **Không** | Chỉ biết không xác minh được |
| JSON parse failure | **Không** | Schema/transport error |

`429` **không được biến thành cache key `invalid_token`**; nếu không, một đợt AS quá tải có thể làm mọi AT hợp lệ bị gắn “đã thu hồi” cho tới khi negative cache hết.

### 17.2. Phòng chống token spray khi không negative-cache sâu

Không có negative cache có thể khiến bot spam unique invalid tokens. Hãy dùng:

1. Ingress quota/global RS quota.
2. Pre-auth length/format validation **không suy trạng thái token từ format**.
3. Verified caller quotas AS.
4. Rate limit invalid-token attempts theo source identity đã tin cậy.
5. Abuse detection tổng thể, thay vì Redis key cho từng random token.
6. Quota/lockout chỉ trên các mục tiêu phù hợp để không tạo denial of service lên user khác.

## 18. Một cache key an toàn cần ràng buộc những gì?

```text
cache namespace:
  trusted_AS_id
  resource_server_audience
  introspection_caller_context
  policy_version
  HMAC_k("introspection-cache:v1:" || raw_access_token)
```

Đây là **phác họa thiết kế**, không phải chuỗi raw token thực. HMAC key phải có secret management và domain separation; **không dùng SHA-256 raw token nếu token có entropy thấp hoặc có thể bị suy đoán**, và không dùng cả raw token trong logs.

### 18.1. Vì sao cùng token nhưng response có thể khác?

RFC 7662 cho phép AS trả metadata khác nhau tùy protected resource/caller được cấp quyền introspect. Ví dụ:

```text
Orders RS:
  AT1 -> active=true, aud=orders-api, scope=orders:read

Payments RS:
  AT1 -> active=false hoặc metadata bị giới hạn theo AS policy
```

**Không chia sẻ một cached principal giữa Orders và Payments chỉ vì access token string giống nhau.** AS caller identity, trust boundary và audience là một phần của cache context.

### 18.2. Chặn cache cardinality attack

Nếu attacker gửi hàng triệu chuỗi giả và Redis tạo record cho mọi chuỗi, cache có thể thành điểm DoS mới. Chỉ cache có chính sách, giới hạn tenant/global memory và TTL; có thể không cache token inactive, hoặc cache trong bộ nhớ có kích thước cố định nếu policy cho phép.

## 19. Bounded queue, load shedding và ưu tiên truy cập

### 19.1. Queue không được vô hạn

Một queue introspection không giới hạn sẽ chứa vô số request chờ, kéo dài latency, tăng memory và gây **queue collapse**. Nếu chọn dùng queue:

```text
max_in_flight = 32
max_waiting   = 64
queue_wait_budget = 20 ms

if no slot after 20 ms:
    reject / fail closed
```

Các số chỉ là ví dụ. Queue budget phải nằm trong tổng deadline. Với request HTTP đồng bộ, **fail-fast** có thể an toàn hơn giữ một hàng dài; với reactive stack dùng queue/backpressure không-blocking.

### 19.2. Chính sách ưu tiên

Trong cùng một AS, authentication cho payment confirmation có thể có SLO chặt hơn analytics:

| Làn | Ví dụ | Policy |
|---|---|---|
| Critical | Thanh toán, thay đổi quyền bảo mật | Quota riêng, cao ưu tiên nhưng vẫn fail closed |
| Interactive | Orders API user actions | Quota ổn định và fair share |
| Background | Batch/reporting có token | Quota thấp, có thể hoãn/schedule lại |
| Suspicious | Unique invalid tokens từ source có tín hiệu abuse | Rate limit rất chặt trước AS |

**Không ưu tiên bằng cách nhìn `scope` trong raw opaque token chưa được xác minh.** Dùng route/workload identity hoặc thuộc tính đã được chứng thực. Một source có thể giả route priority nếu router/method không được phân quyền; thiết kế lane theo trust.

### 19.3. Load shedding không được thay authentication

Để giải phóng tài nguyên, có thể từ chối một phần requests **trước introspection**. Nhưng từ chối phải thể hiện là error/busy chứ không cấp quyền tự động. Với các public endpoints không cần credential, có thể thiết kế filter chain riêng không gọi introspection, song **không nên bỏ filter của private API**.

## 20. Rate limit tại Authorization Server

Rate limiting **chỉ ở RS** sẽ không đủ nếu AS phục vụ nhiều RS hoặc có RS credential bị chiếm quyền.

### 20.1. Pipeline nội bộ AS đề nghị

```mermaid
sequenceDiagram
    autonumber
    participant R as Resource Server
    participant E as AS /introspect
    participant C as AS Caller Authentication
    participant L as AS Rate Limiter
    participant T as Token Store
    R->>E: POST token=AT1 + RS credential
    E->>C: Authenticate introspection caller
    C-->>E: caller=orders-rs
    E->>L: Global + per-caller admission
    alt Caller vượt quota
        L-->>E: DENY
        E-->>R: HTTP 429 + optional Retry-After
    else Còn quota
        L-->>E: ALLOW
        E->>T: Lookup AT1 / grant state
        T-->>E: Record + status
        E-->>R: HTTP 200 active=true/false
    end
```

**Thứ tự logic là xác thực caller trước khi gắn hạn mức cho caller đó.** Nếu cần lớp rate limit chống brute-force **trước caller authentication**, dùng network/global/IP limit độc lập, không dựa vào `client_id` body chưa được verify.

### 20.2. Các chính sách cần tách biệt

| Chính sách AS | Đối tượng |
|---|---|
| Pre-auth connection/request limit | Bất cứ caller nào tới endpoint |
| Caller authentication failures limit | Credential brute force, source network |
| Per-authenticated-RS quota | `orders-rs`, `payments-rs`... |
| Global AS ingress quota | Tổng calls trước DB/token store |
| Token store concurrency | DB/Redis resource exhaustion |
| Per-tenant fair share | Nếu caller/tenant context đã được xác minh đáng tin |
| Max token/body size | Parser/memory abuse |

### 20.3. 429 phải không tiết lộ metadata

Khi vượt quota, không trả `sub`, `scope`, `aud` hoặc xác nhận token có tồn tại hay không. Nên dùng lỗi chung, tránh khác nhau về timing theo token existence trước khi caller được xác thực. Việc AS trả `429` với quota caller không chứng minh token active/inactive.

### 20.4. Không cho phép caller tự tăng quota

Không chấp nhận `X-RateLimit-Tier: premium` hoặc `tenant_id` từ untrusted request để nâng quota. Các tier chỉ được quyết định bởi registry/config của AS, service identity đã xác thực hoặc contractual policy.

## 21. Opaque token và JWT khác nhau thế nào dưới áp lực rate limit?

| Khía cạnh | Opaque token qua introspection | JWT local validation |
|---|---|---|
| Chi phí xác minh mỗi cache miss | HTTP call AS + token lookup | Chữ ký/JWK/claims validation local |
| AS có thể chặn token revoked trước expiry? | Có qua introspection mới, giới hạn bởi cache consistency | Cần denylist/epoch/short TTL hoặc cơ chế state bổ sung |
| AS rate limit | Ảnh hưởng trực tiếp đến authentication availability | Chủ yếu ảnh hưởng JWKS refresh hoặc revocation/state checks |
| Scalability pressure | AS/Redis/DB shared bottleneck | CPU local/jwks/claims checks, có thể nhẹ AS hơn |
| Token exposure | Bearer secret có thể replay | Bearer JWT cũng có thể replay |
| Privacy | Claims có thể nằm ở AS thay vì client-visible token | JWT claims thường có thể đọc được nếu không mã hóa |

**Không đề xuất “khi AS trả 429 thì cứ decode opaque token như JWT”**. Nó không có nghĩa xác minh được và có thể tạo validation bypass. Nếu hệ thống muốn hybrid JWT/opaque, phải thiết kế rõ AS/RS trust, audience, key rotation, revocation và lựa chọn token profile **trước khi vận hành**, không làm fallback ngẫu nhiên lúc outage.

## 22. Availability, revocation và security là một bài toán nhiều mục tiêu

Càng ít gọi AS, throughput càng tốt nhưng **state càng có thể cũ**. Càng introspect thường xuyên, revoke nhanh hơn nhưng AS càng dễ thành điểm nghẽn.

### 22.1. Ba mục tiêu phải định nghĩa riêng

| Mục tiêu | Ví dụ câu hỏi |
|---|---|
| **Authentication availability SLO** | Có bao nhiêu request hợp lệ được xác minh thành công trong giờ cao điểm? |
| **Revocation-to-denial SLO** | Sau khi revoke AT1, RS từ chối trong bao lâu trên mọi node? |
| **AS protection SLO** | 429, queue, CPU/DB utilization, timeouts có trong ngưỡng không? |

Không tối ưu một chỉ số trong khi bỏ qua hai chỉ số còn lại. Ví dụ cache positive 60 giây có thể giảm AS load rất mạnh nhưng **kéo dài cửa sổ token đã revoke được dùng** nếu không có invalidation.

### 22.2. Cách chọn theo độ nhạy

| API | Chiến lược minh họa |
|---|---|
| Public catalog không cần auth | Không gửi Bearer, không gọi introspection |
| Orders read | Positive TTL rất ngắn theo policy, nếu được phép |
| Payments/privileged action | Ít hoặc không cache để rút revoke window, hạn công suất phù hợp |
| Batch analytics | Quota riêng/thấp; có thể schedule hoặc throttle từ nguồn |
| Sensitive account/security changes | Revalidate state gần request; không serve stale |

**Không có TTL hoặc quota chung phù hợp mọi API**. Tất cả phải gắn với threat model, AS capacity, độ trễ được phép và yêu cầu thu hồi.

## 23. Ví dụ thực tế 1: bot gửi 50.000 opaque token ngẫu nhiên

**Bối cảnh:** Orders API có `GET /api/orders` bảo vệ bằng `SCOPE_orders:read`. Attacker gửi 50.000 requests/s, mỗi request có một chuỗi `Authorization: Bearer ...` khác nhau.

### 23.1. Hệ thống chưa có bảo vệ

```text
Client/bot      50,000 requests/s
RS cache        0% hit vì tất cả token đều khác nhau
RS -> AS        ~50,000 introspection calls/s
AS token store  bị ép tra cứu ~50,000 keys/s
Result          AS/RS tăng latency, legit requests timeout
```

Với unique random tokens, **single-flight không có tác dụng** vì không có request nào chia sẻ cùng token. Negative caching cũng không giúp nếu mỗi token chỉ được gửi đúng một lần.

### 23.2. Phòng thủ nhiều lớp

1. **Gateway** giới hạn source/connection và malformed/oversized headers.
2. **RS local/global egress limiter** giới hạn tổng số calls đến AS.
3. **Bulkhead** giới hạn HTTP requests đang chờ AS, không giữ queue vô hạn.
4. **AS** xác thực introspection caller và áp per-client/global quota trước token-store lookup.
5. **Rate-limit telemetry** đo unique-token-miss ratio từ chỉ số không chứa raw AT.
6. **Fairness** bảo lưu capacity cho workload hợp lệ, không cho một source chiếm hết.
7. Khi hạn mức chạm trần, **reject** một phần requests, không tự chấp nhận token.

### 23.3. Điều không nên làm

Không tạo 50.000 Redis keys chứa raw Bearer strings để “đếm từng token”; không trả principal guest/ROLE_USER khi AS bị quá tải; không thêm 3 retries cho mỗi 429, vì có thể biến 50.000 calls/s thành 200.000 attempts/s.

## 24. Ví dụ thực tế 2: deploy 100 pod, tất cả cache đều cold

**Bối cảnh:** Một rollout cùng lúc làm toàn bộ Orders RS replicas khởi động, mỗi pod có cache in-memory trống.

```text
Before deploy: cache hit = 98%, AS load 200/s
After deploy:  cache hit = 0% briefly
Incoming:      10,000 Bearer requests/s
AS load peak:  10,000/s before coalescing, throttling
```

**Vấn đề:** Một deployment thay đổi topology/replicas có thể tạo *thundering herd* dù không có attacker.

### 24.1. Giải pháp

- **Rolling deployment/staggered startup**, không khởi động 100 pod đồng thời khi có thể.
- **Global AS budget** không phụ thuộc tổng số pod.
- **Single-flight** và optional distributed cache khi policy cho phép; chú ý revoke SLO.
- **Jitter** khi warm-up và ở retries.
- **Reserved capacity** cho API quan trọng, giới hạn background jobs.
- Load test thực tế với cold cache và progressive rollout.
- Dashboard AS calls/s **theo pod/version và tổng cluster**.

**Không prewarm cache bằng cách thu thập raw AT của user từ logs.** Nếu có prewarm, phải là cơ chế được phê duyệt và không rò token; trong nhiều hệ thống nên để cache tự ấm dần dưới quota.

## 25. Ví dụ thực tế 3: AS trả 429 và `Retry-After: 10`

Một RS nhận HTTP:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/json

{"error":"rate_limited"}
```

Tổng deadline của request còn **150 ms**. RS có thể làm gì?

| Hành động | Đánh giá |
|---|---|
| Chờ 10 giây ngay trong Servlet thread | **Không phù hợp** với deadline 150 ms |
| Retry lập tức bất chấp `Retry-After` | Làm AS quá tải hơn |
| Trả `200` vì request từng thành công trước đây | **Không được** nếu không có cache verified còn TTL |
| Ném `BadOpaqueTokenException` rồi bảo user login lại | Sai phân loại lỗi |
| Trả lỗi dependency busy theo policy, ví dụ 503 | Phù hợp nếu không có kết quả xác minh đáng tin |
| Để client chủ động retry có backoff/jitter | Có thể, nếu contract và rate limit API cho phép |

### 25.1. Phân biệt client-facing 429 và backend-facing 429

```text
Case A: Client exceeded public API quota
  Gateway -> Client: 429, Retry-After

Case B: RS credential exceeded AS introspection quota
  AS -> RS: 429, Retry-After
  RS -> Client: service error under configured policy, often 503
```

Hai hạn mức có **chủ thể khác nhau**. Không đổ lỗi cho một người dùng vì toàn bộ RS share cùng introspection client ID. Cũng không truyền AS caller quota details/remaining limits ra Internet theo mặc định.

### 25.2. Cảnh báo Retry-After từ AS

Nếu AS báo `Retry-After: 10` nhưng một proxy trung gian rewrite thành date, parser phải hiểu đúng RFC 9110. Không tin một header Retry-After vô hạn hoặc chưa được kiểm tra format để block thread nhiều phút. Dùng max-delay và request deadline làm rào chắn.

## 26. Ví dụ thực tế 4: rotation của RS introspection secret làm AS trả 401

**Sự cố:** AS đã rotate `orders-rs` client-secret, nhưng một nửa RS pods chưa nhận secret mới. Những pods cũ gửi HTTP Basic credential sai, AS trả `401`.

**Sai lầm thường thấy:** Custom introspector catch mọi non-200 → `invalid_token`; frontend tự refresh AT/relogin. Bởi vậy traffic đến AS tăng ngay lúc cấu hình đang sai.

### 26.1. Xử lý đúng

1. **Không retry hàng loạt** khi caller auth `401`; đây không phải transient rate limit.
2. Bảo đảm **fail closed**, không bypass introspection.
3. Alert theo `AS_CALLER_UNAUTHORIZED` và phân tách metrics theo RS deployment version.
4. Kiểm tra secret version/rolling rollout trong secret manager **mà không in secret**.
5. Rotate có thời gian overlap/canary nếu AS policy hỗ trợ.
6. Sau sửa, kiểm tra AS `200 active:true/false` và API authorization bình thường.
7. Nếu AS đã phát hành/revoke token trong sự cố, không xóa/khởi tạo lại trạng thái user chỉ vì lỗi RS credential.

**Rate limit không sửa sai credential.** Retries chỉ che giấu lỗi và làm tiêu quota.

## 27. Ví dụ thực tế 5: AS chậm 10 lần và circuit breaker mở

AS latency p95 tăng từ 50 ms lên 500 ms vì Redis failover.

```text
Before:  600 introspections/s × 0.05 s = ~30 in flight
After:   600 introspections/s × 0.50 s = ~300 in flight
Bulkhead configured max = 50
```

Nếu không giới hạn concurrency, RS có thể cạn thread pool. Với bulkhead 50 và timeout budget, các request mới bị admission reject khi không có slot; circuit breaker có thể mở sau ngưỡng lỗi hạ tầng.

### 27.1. Chuỗi ứng phó mong muốn

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource Server
    participant L as Limiter / Bulkhead
    participant A as Authorization Server
    C->>R: GET /api/orders + AT1
    R->>L: Acquire outbound permit
    alt Đã đầy
        L-->>R: REJECT_ADMISSION
        R-->>C: Service busy, no auth bypass
    else Còn slot
        L-->>R: ALLOW
        R->>A: POST /introspect (bounded deadline)
        A--xR: Timeout / transient failure
        R->>L: Release slot
        R-->>C: Fail closed, dependency error
    end
```

### 27.2. Điều cần đo

- `in_flight_introspection` có luôn nhỏ hơn/bằng max concurrent không?
- `outbound_connect_timeout` và `read_timeout` có phân biệt được không?
- Có bị **retry storm** sau circuit transition Open → HalfOpen không?
- Positive cache còn hiệu lực có được dùng đúng policy và **không vượt `exp`** không?
- Revoked token sau incident có bị cache cũ cho qua không?
- Có request nào được cấp `Authentication` khi AS chưa trả verified `active:true` không? **Kỳ vọng: không.**

## 28. Ví dụ thực tế 6: revoke AT1 trong lúc quota đã cạn

```text
09:00:00  AS trả active=true cho AT1, RS cache verified result 3s
09:00:01  AS revoke AT1
09:00:02  RS có thể còn cached active=true (trong TTL và policy)
09:00:03  Cache hết hạn, RS muốn introspect lại
09:00:03  AS trả 429 / RS limiter từ chối
```

**Không được làm:** `"AS busy, dùng cached active=true thêm 60s"`. Điều này biến quota incident thành cửa sổ lợi dụng token đã thu hồi.

**Điều được phép tùy policy:** dùng cache **chỉ trong khoảng TTL đã phê duyệt**, không quá `exp`, và nếu muốn revoke-to-denial nhanh hơn phải có invalidation/event/epoch đáng tin. Khi TTL hết và không xác minh lại được thì **fail closed**. Đo revocation-to-denial SLO độc lập với tỷ lệ 429.

## 29. Unit test cho limiter trước khi ghép HTTP

Test local limiter riêng để chắc chắn **không gọi delegate khi hết quota** và không tự trả principal giả.

### 29.1. JUnit 5: burst bị giới hạn

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class RateLimitedOpaqueTokenIntrospectorTest {

    @Test
    void noOriginCallWhenBurstBudgetExhausted() {
        AtomicInteger originCalls = new AtomicInteger();

        // UNIT-TEST stub: không dùng trong production.
        OpaqueTokenIntrospector fakeVerified = token -> {
            originCalls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "test-user",
                Map.of("sub", "test-user"),
                List.of());
        };

        var guarded = new RateLimitedOpaqueTokenIntrospector(
            fakeVerified,
            1,       // max concurrent
            0.001,   // refill rất thấp để test burst
            2);      // 2 calls có sẵn

        guarded.introspect("FAKE_TEST_1");
        guarded.introspect("FAKE_TEST_2");

        assertThrows(OAuth2IntrospectionException.class,
            () -> guarded.introspect("FAKE_TEST_3"));
        assertEquals(2, originCalls.get());
    }
}
```

**Lưu ý:** Test dùng fake verified principal nên chỉ kiểm tra admission, không xác minh RFC 7662. Tốc độ refill rất thấp khiến test gần như chắc chắn chưa nạp lại quota trước call thứ ba; để **test chính xác refill theo thời gian** mà không flaky, phiên bản production/test nâng cao nên inject một monotonic ticker/fake clock vào token bucket.

### 29.2. Kiểm thử concurrency khi AS bị treo

Mẫu test logic:

```text
Given:
  maxConcurrentCalls = 2
  delegate blocks on CountDownLatch (test only)

When:
  start 2 introspection calls, both enter delegate
  start a 3rd introspection call

Assert:
  third call is rejected immediately
  delegate calls = 2
  no authenticated principal returned for third call

Release:
  release latch
  first two calls finish
  permits are released by finally
  a later call can acquire (if rate bucket still has permits)
```

Thêm test delegate ném exception để xác nhận **semaphore permit không bị rò**. Đừng làm test concurrency bằng sleep tùy tiện; dùng latch/barrier và timeout chặt để tránh flaky/hanging CI.

### 29.3. Giới hạn của unit tests

Unit test trên **không chứng minh** AS credential, HTTP timeout, Retry-After, JSON response, issuer/audience hay HTTP status bên ngoài. Nó chỉ xác minh Java admission component. Cần integration tests độc lập.

## 30. HTTP integration test: xác minh lỗi 429 mà không fail-open

Sử dụng một **AS HTTP stub** như WireMock/MockWebServer, giữ nguyên Spring Security Resource Server filter/provider/introspector thực tế. Đặt `application-test.yml` trỏ tới endpoint test trên loopback/test network và cấp client credentials giả chỉ dùng cho CI.

```mermaid
sequenceDiagram
    autonumber
    participant T as Test HTTP Client
    participant R as Spring Boot RS
    participant L as Outbound Admission
    participant I as Real HTTP Introspector
    participant A as Mock Authorization Server
    T->>R: Bearer FAKE_AT
    R->>L: Acquire permit
    L-->>R: ALLOW
    R->>I: introspect(FAKE_AT)
    I->>A: POST /introspect + RS test credential
    A-->>I: 429 + Retry-After: 2
    I-->>R: Introspection error, NOT valid principal
    R-->>T: Fail closed, service error per tested contract
```

### 30.1. Những case tối thiểu cần stub

| AS response / lỗi | Kỳ vọng |
|---|---|
| `200 {"active":true,...}` | Tạo principal khi audience/scope/expiry đạt |
| `200 {"active":false}` | Authentication denied, không retry |
| `429 Retry-After: 1` | Không tạo principal, đếm 429, retry chỉ khi budget cho phép |
| `429 Retry-After: 120` | Không giữ request thread 120s nếu deadline ngắn |
| `429 Retry-After: HTTP-date` | Parse đúng dạng ngày HTTP hoặc trả lỗi an toàn nếu parser chưa hỗ trợ |
| `429` không có `Retry-After` | Bounded backoff/fail closed; không retry storm |
| `401` caller credential | Không coi là user invalid token |
| `403` introspection caller | Không retry mù quáng |
| `500/503` | Bounded retry/circuit breaker theo policy, không fail-open |
| Connect timeout | Release bulkhead slot, không tạo principal |
| Read timeout | Release bulkhead slot, không duplicate unbounded |
| Malformed JSON | Không tạo verified principal |
| TLS hostname mismatch | Không bỏ verify TLS để “sửa” |

### 30.2. Tách origin attempts khỏi request rate

Nếu một test client gửi 10 HTTP requests, phải assert **số HTTP introspection attempts thực nhận ở mock AS**, không chỉ đếm số lần `OpaqueTokenIntrospector.introspect()` được gọi. Với cache hit, retries và single-flight, ba số này **khác nhau**:

```text
client_http_requests = 10
introspector_calls = 7       # giả sử có cache hit
origin_http_attempts = 4      # giả sử single-flight gộp
origin_retry_attempts = 1     # retry tính trong 4 attempts
```

Số trên chỉ minh họa cơ chế đo. Quan trọng là định nghĩa metric và test **phần nào thực sự gây tải AS**.

### 30.3. Kiểm thử HTTP status outward thực tế

Một custom `OpaqueTokenIntrospector` ném `OAuth2IntrospectionException` không tự bảo đảm Spring sẽ trả 503. Authentication provider/filter, security exception translation và entry point có thể xử lý thành status khác tùy version/cấu hình. Vì vậy:

1. Gửi HTTP request thật qua Spring Security filter chain.
2. Stub AS trả `429`.
3. Assert **không vào controller**, không có authenticated `SecurityContext` cho request.
4. Assert outward status/`WWW-Authenticate`/`Retry-After` theo contract do ứng dụng cài đặt.
5. Đảm bảo `AuthenticationEntryPoint` hoặc filter-level failure handling không đánh nhầm caller credential 429 thành `invalid_token`.
6. Assert response/log không chứa raw Bearer AT/RS Basic credentials.

**Không chỉ viết `@RestControllerAdvice` để bắt lỗi introspection.** Nó có thể xảy ra trong filter chain **trước controller**.

### 30.4. Test `opaqueToken()` không chứng minh remote rate limiting

`spring-security-test` có `opaqueToken()` request post-processor để giả lập authenticated principal trong MockMvc. Đây là test authorization hữu ích, nhưng **bỏ qua outbound introspection**. Vì vậy `.with(opaqueToken())` không đo được 429, retries, RateLimiter admission hoặc AS connection pool.

## 31. Load test: cần đo công suất chứ không chỉ HTTP 200

Tạo ít nhất bốn loại workload:

1. **Valid repeated token:** nhiều requests dùng cùng token, đánh giá cache/single-flight.
2. **Valid unique tokens:** nhiều AT hợp lệ khác nhau, đánh giá AS calls thực.
3. **Invalid unique tokens:** mô phỏng token spray, đánh giá ingress/global limiter.
4. **AS degraded:** response p99 tăng, 429/5xx/timeout ngẫu nhiên, đánh giá bulkhead/retry budget.

### 31.1. Profile load minh họa

| Giai đoạn | Traffic | Mục tiêu đo |
|---|---|---|
| Baseline | 200 RPS, AS healthy | Latency, cache hit, retries bình thường |
| Burst | Tăng lên 2.000 RPS trong 5 giây | Burst token bucket, 429/503, queue bounds |
| Sustained | 1.000 RPS trong 10 phút | Quota ổn định, fairness, memory |
| Token spray | 2.000 RPS với random invalid AT | Chặn AS amplification, không cấp principal |
| AS 429 | 30% introspection attempts nhận 429 | Retry budget/Retry-After, fail closed |
| AS latency spike | p95 tăng 50 → 500 ms | Bulkhead, timeouts, circuit transitions |
| Cold cache | Restart cache/rollout RS pods | Thundering herd, aggregate quota |
| Revoke | AT active bị revoke trong khi cache có TTL | Revocation-to-denial thực tế |
| AS recovery | AS từ outage sang healthy | Jitter và half-open probes không dồn tải |

**Các RPS/durations là ví dụ test plan**; điều chỉnh phù hợp capacity và staging isolation. Không tạo synthetic load bằng raw production user tokens hoặc đánh vào AS production ngoài quy trình phê duyệt.

### 31.2. Metrics tối thiểu

| Metric | Ý nghĩa |
|---|---|
| `inbound_bearer_requests_total` | Số request mang Bearer vào RS |
| `introspection_logical_calls_total` | Số logical introspections |
| `introspection_http_attempts_total` | **Số attempts thực tế** tới AS |
| `introspection_cache_hit_ratio` | Tỷ lệ verified cache hit |
| `introspection_singleflight_coalesced_total` | Số requests được gộp |
| `introspection_limiter_allowed_total` | Lượt qua admission |
| `introspection_limiter_rejected_total` | Lượt hết quota |
| `introspection_inflight` | Số outbound calls đang thực thi |
| `introspection_queue_depth` | Số đang chờ nếu có bounded queue |
| `introspection_429_from_as_total` | AS từ chối quota |
| `introspection_401_from_as_total` | RS caller credential/policy lỗi |
| `introspection_transport_errors_total` | Timeout, TLS, network |
| `introspection_active_false_total` | Token inactive, **không phải AS error** |
| `introspection_retry_attempts_total` | Attempts do retry |
| `introspection_latency_p95_p99` | AS call latency |
| `authentication_dependency_unavailable_total` | Lỗi không xác minh được token vì dependency |
| `authentication_invalid_token_total` | Token bị AS xác định inactive |
| `authorization_scope_denied_total` | Token verified nhưng thiếu scope |
| `revocation_to_denial_seconds` | Cửa sổ thực tế revoke |
| `limiter_storage_unavailable_total` | Redis/global quota backend lỗi |

**Label nên thuộc allowlist có cardinality thấp:** `resource_server`, `issuer_alias`, `route_template`, `reason_code`, `region` và `deployment_version`. Không dùng raw bearer AT, `sub`, email hoặc token fingerprint làm Prometheus labels.

### 31.3. Dấu hiệu cấu hình nguy hiểm

```text
introspection_http_attempts_total / introspection_logical_calls_total > 1
    -> cần kiểm tra retries/amplification

AS_429 rises AND RS retries rises
    -> nguy cơ retry storm

RS pod count rises AND AS attempt count rises proportionally
    -> local quota không được ràng buộc global

cache hit rises AND revocation-to-denial worsens
    -> tradeoff an ninh đã bị đánh đổi
```

Các biểu thức là **chỉ dấu cần điều tra**, không phải điều kiện alert chuẩn cho mọi hệ thống.

## 32. Ma trận kiểm thử bảo mật và khả năng chịu lỗi

| Ca | Điều kiện | Kỳ vọng |
|---|---|---|
| Không có Bearer | Public route không credential | Không gọi introspection |
| Private không Bearer | Route yêu cầu authentication | 401/challenge, không gọi AS |
| Valid AT đủ scope/aud | AS `active:true` | Qua authentication rồi xét domain permission |
| Invalid AT | AS `active:false` | Deny, không retry như AS outage |
| Token sai aud | `active:true` nhưng aud khác | Reject dù còn quota |
| Token thiếu scope | `active:true` nhưng thiếu quyền | 403 theo authorization |
| Token đã revoke | AS trả inactive | Không dùng stale cache ngoài policy |
| AT expired | `exp ≤ now` | Không cache positive vượt `exp` |
| Cache entry còn TTL | Verified principal với aud/exp hợp lệ | Dùng theo policy, không gọi AS nếu allowed |
| Cache entry hết TTL | AS lại trả 429 | Không serve stale |
| AS 429 | Không có cache hợp lệ | Fail closed, phân loại dependency busy |
| AS 429 không `Retry-After` | Retry policy giới hạn | Không retry vô hạn |
| `Retry-After: 2` | Request còn 100 ms | Không chờ 2 giây trong request |
| `Retry-After` HTTP-date | Header hợp lệ | Parse/giới hạn theo RFC 9110 hoặc fail an toàn |
| `Retry-After` malformed | Chuỗi không parse được | Bounded fallback, không treo vô hạn |
| AS HTTP 401 | RS client secret sai | Không báo token user invalid |
| AS HTTP 403 | Caller không đủ quyền | Không retry mù quáng |
| AS HTTP 5xx | Bên dependency lỗi | Fail closed, bounded retry nếu cho phép |
| TLS failure | Invalid cert/hostname | Không tắt cert validation |
| Timeout | AS không phản hồi | Release concurrency permit |
| Bulkhead full | maxInFlight đã đạt | Reject admission, không gọi delegate |
| Bucket cạn | Rate limit đã đạt | Reject admission, không gọi AS |
| Bucket refill | Fake monotonic clock tăng | Permits được nạp lại theo rate |
| Burst | 100 requests trong thời gian ngắn | Không vượt capacity/burst policy |
| Sustained | 1.000 RPS lâu dài | Outbound ổn định theo quota |
| Fixed-window boundary | Burst hai phía cửa sổ | Test rủi ro double burst |
| 20 concurrent requests cùng AT | Cache expired | Single-flight tối đa 1 AS leader nếu được cấu hình |
| 20 concurrent random tokens | Distinct cache keys | Global quota vẫn chặn |
| Single-flight leader lỗi | AS 429 | Followers không nhận principal giả |
| Redis quota service down | Cluster limiter unavailable | Conservative fallback hoặc fail closed theo policy |
| Redis shared key nóng | Nhiều RS instances | Tải store giới hạn, không hot-key DoS |
| Autoscale 5 → 50 pods | Local quota mỗi pod | Global AS budget không bị vượt |
| Rollout cold cache | 0% cache hit tạm | AS vẫn được giới hạn |
| AS circuit breaker Open | Transport errors vượt ngưỡng | Không gửi call mới, không fail-open |
| AS trả active:false hàng loạt | Attacker token spray | Không coi là AS circuit failure |
| Half-open | Cho probe có giới hạn | Không dồn hàng nghìn retries cùng lúc |
| Retry 429 | Còn deadline và retry budget | Mỗi HTTP attempt tiêu quota |
| Retry 200 active:false | Token inactive | Không retry |
| Retry credential 401 | Secret sai | Không retry |
| Multi-AS | AS A và AS B khác quota | Không dùng nhầm buckets/cache |
| Multi-tenant | Một tenant spam | Không chiếm hết reserved capacity của tenant khác |
| Token length 1 MB | Oversized Bearer | Bị giới hạn trước AS |
| Raw token trong Redis key | Token fingerprint design | Không lưu raw AT nếu có thể tránh |
| Raw token trong APM/log | HTTP client error | Redaction bắt buộc |
| Retry storm | 100 pods cùng `Retry-After` | Jitter và budget hạn tổng attempts |
| DPoP proof mismatch | Token sender-bound | Không bypass proof vì cached introspection |
| mTLS cert mismatch | Token active nhưng cert khác | Không cấp quyền |
| Controller advice only | Error từ security filter | Test error handler filter-layer |
| Metrics cardinality | Unique token spray | Không dùng token/subject làm label |
| Public AS metadata | 429/error body | Không lộ scope/sub/user existence |

### 32.1. Không làm mất nhánh từ chối khi tối ưu

Test phải khẳng định:

```text
no_verified_active_result:
    authenticated_principal_returned = false
    protected_controller_invoked = false
    privileged_action_performed = false

AS_429:
    token_marked_as_revoked = false
    token_marked_as_active = false
    dependency_error_recorded = true

AS_active_false:
    invalid_token_recorded = true
    AS_outage_metric_incremented = false
```

Đây là **test contract minh họa**, không phải JSON phản hồi chuẩn của AS.

## 33. Runbook khi introspection bị rate limited

### 33.1. Phát hiện

Hệ thống cảnh báo:

```text
event_code: AS_INTROSPECTION_429_SURGE
resource_server: orders-api
issuer_alias: trusted-as
region: region-1
error_ratio: elevated
outbound_attempts_per_second: elevated
in_flight: near_limit
```

**Không gắn raw AT, refresh token, RS client secret, email hoặc subject ID vào alert**. Dùng `request_id`/`trace_id` được kiểm soát và reason code an toàn.

### 33.2. Chẩn đoán nguyên nhân

1. **Phân biệt nguyên nhân:** AS đang trả 429 hay RS local bucket đã cạn? Chúng là hai sources khác nhau.
2. So sánh `inbound_bearer_rps` và `outbound_as_attempts_rps`. Nếu attempts tăng nhanh hơn request hợp lệ, xem retries/cache misses/token spray.
3. Kiểm tra 401 của RS introspection credential, 429 của quota caller và 5xx/timeout của AS **riêng biệt**.
4. Kiểm tra số RS pods, deployment vừa rollout, cache hit drop và autoscaling events.
5. Xác minh AS token store latency/Redis failures hoặc dependency bottleneck.
6. Kiểm tra `Retry-After` hiện diện/giá trị, có bị HTTP proxy rewrite không.
7. Kiểm tra limiter/single-flight/circuit breaker đã bật đúng toàn bộ filter chains chưa.
8. Phân tích client lỗi: gắn Bearer token vào mọi public route, retry vô hạn, random invalid tokens.
9. Kiểm tra có dịch vụ hay tenant nào chiếm quota chung, có starvation workload quan trọng không.
10. Nếu sự cố an ninh có token leak, **revoke token/grant đúng scope**; rate limiting không phải token revocation.

### 33.3. Giảm tác động an toàn

- Bật/siết **ingress rate limiting** cho nguồn traffic đáng ngờ, không chặn toàn user hợp lệ bằng một rule NAT/IP quá rộng khi chưa có tín hiệu.
- Giảm retries hoặc chuyển sang fail-fast ở RS khi AS overload.
- Dùng **staggered deployments** để giảm cold-cache stampede.
- Tăng capacity AS/Redis/DB **nếu đo được bottleneck và còn đúng consistency model**.
- Có thể tăng quota cho caller quan trọng **sau khi kiểm tra tổng AS budget**, không tăng tùy tiện khiến AS sập.
- Dùng validated positive cache **chỉ trong TTL và revoke SLO đã phê duyệt**, không bật `serve-stale`.
- Thông báo degradation đúng bản chất, không ép user đăng nhập lại khi token có thể vẫn hợp lệ.
- Có rollback quota/config version nếu rollout làm giảm công suất vô ý.

### 33.4. Sau sự cố

1. Đo lượng false rejection của requests hợp lệ.
2. Đo `revocation-to-denial` trên mọi RS instances sau khi cache/AS phục hồi.
3. Xem lại reason taxonomy: 429 không bị tính thành 401 của bearer token.
4. Chạy test overload/cold cache/staging cho cấu hình được sửa.
5. Điều chỉnh token bucket rate/burst, concurrency, connection pool và retry budget **đồng thời**, không chỉ một con số.
6. Có postmortem, capacity model, dấu hiệu cảnh báo sớm và owner của quota.

## 34. Những hiểu lầm thường gặp

**“Rate limit introspection nghĩa là AS trả `active:false` khi quá tải.”** Sai. AS quá tải không xác minh được token; trả 429/5xx theo trường hợp, không bịa active state.

**“HTTP 429 chứng minh token của user bị revoke.”** Sai. 429 là giới hạn tốc độ với caller/request; token có thể vẫn hợp lệ.

**“AS trả 401 nghĩa bearer AT invalid.”** Không nhất thiết. Tại introspection endpoint, 401 thường là **RS caller credential lỗi**.

**“Không gọi AS khi quota cạn thì có thể cấp token giả tạm thời.”** Không. Không có verified result đáng tin thì phải fail closed.

**“`Retry-After` luôn là số giây.”** Sai. HTTP cho phép HTTP-date hoặc delay-seconds.

**“Có `Retry-After: 30` thì phải ngủ 30 giây trong HTTP thread.”** Không. Deadline và resource budget có thể khiến cần trả lỗi sớm.

**“Retry 429 tức thì sẽ giúp request thành công nhanh hơn.”** Thường làm overload nặng hơn, cần bounded backoff/jitter.

**“Chỉ cần một token bucket là đủ.”** Không. Cần concurrency bulkhead/timeouts, AS-side quota và protection trước auth.

**“Limit 100 calls/s mỗi pod là limit 100 calls/s toàn service.”** Sai. Với 50 pods, tổng có thể tới 5.000 calls/s.

**“Rate limit bằng raw token string sẽ công bằng nhất.”** Không. Attacker có thể gửi token ngẫu nhiên để tạo unbounded keys; raw credential có nguy cơ leak.

**“Có thể dùng `sub` lấy từ opaque token trước khi introspect làm quota identity.”** Không. Opaque token không thể tự cung cấp claims đáng tin.

**“Có bearer token nghĩa tất cả endpoints cần introspection.”** Không. Public routes không gửi credential có thể đi tiếp theo policy; đừng gọi AS với token rỗng.

**“Negative caching active:false lâu sẽ chống bot hoàn hảo.”** Không. Unique token spray không có hit; replica lag có thể làm AT mới bị từ chối.

**“Cache dương hết hạn có thể tiếp tục dùng khi AS 429.”** Không. Stale verified state có thể bỏ qua revocation.

**“Cache TTL có thể vượt `exp` vì AS sẽ chịu trách nhiệm revoke.”** Sai. RFC 7662 quy định không cache response vượt `exp` khi có trường này.

**“Single-flight giải quyết được mọi token spray.”** Không. Nó chỉ gộp calls cùng khóa/token/context.

**“Cache key chỉ cần hash raw bearer token.”** Thiếu. Phải bind issuer/resource/caller/policy context và quản lý privacy/keys.

**“`200 active:false` là AS failure, nên circuit breaker phải mở.”** Sai. Nó là verdict token inactive, AS có thể đang hoạt động tốt.

**“Circuit breaker mở thì cho qua authentication.”** Không. Circuit breaker bảo vệ dependency, không cấp quyền.

**“AS quota cao thì có thể không cần limiter ở RS.”** Không. RS vẫn có nguy cơ cạn threads/network pool trước khi AS trả 429.

**“Rate limit theo IP một mình là đủ.”** Không. NAT/proxy/shared gateways khiến nhiều legitimate users có cùng IP; attacker có thể phân tán nguồn.

**“Thêm Retry-After vào AS 429 là cơ chế retry hoàn chỉnh.”** Không. Client phải có bounded attempts, deadline, jitter và quota accounting.

**“Một retry sẽ không thay đổi quota vì chỉ là cùng request.”** Sai. Retry tạo HTTP attempt mới và tiêu tài nguyên AS.

**“Quotas có thể điều chỉnh chỉ bằng cách tăng số pod RS.”** Nguy hiểm. Nhiều pod có thể làm AS quá tải nhanh hơn.

**“Thời gian AS trung bình 50 ms đủ chọn in-flight=50.”** Không. Cần throughput mục tiêu, latency distribution, headroom và Little's Law.

**“AS limiter ở trước xác thực caller có thể dựa vào client_id body.”** Không. Danh tính chưa được kiểm chứng, có thể spoof.

**“HTTP 429 luôn được mọi Spring Security version chuyển thành 503.”** Không. Phải test provider/filter/entry point và tự xác định outbound API error contract.

**“`@ControllerAdvice` sẽ bắt mọi exception introspection.”** Không đảm bảo: authentication filter chạy trước controller.

**“`OpaqueTokenIntrospector` tự tạo Authentication.”** Sai. Introspector trả verified principal, provider/converter mới tạo Authentication.

**“Custom bean introspector vẫn được Boot tự bọc thêm default validation.”** Không mặc nhiên. Custom bean có thể thay default; phải delegate xác minh thật.

**“JWT và opaque khác nhau chỉ ở cú pháp string.”** Không. Source of trust, server state, revocation strategy và availability tradeoffs khác.

**“Rate limit chặn DPoP replay.”** Không thay proof verification và `jti` replay checks.

**“Rate limit là thay thế thu hồi token.”** Không. Token bị lộ vẫn có thể dùng tới khi hết hạn/revoke; cần incident response riêng.

**“Dùng IP/token/email làm Prometheus labels cho dễ debug.”** Rủi ro privacy và high cardinality; dùng allowlisted aggregates.

## 35. Checklist thiết kế và triển khai

1. **Xác định AS capacity** từ load test: RPS, latency p95/p99, DB/Redis throughput và concurrent call budget.
2. **Tính tổng outbound AS attempts**, không chỉ request từ một pod.
3. **Phân biệt Bearer requests, logical introspection calls và actual HTTP attempts** trong metrics.
4. **Áp ingress request rate limit** trước authentication cho các nguồn abuse khi hợp lý.
5. **Không tin client/user/tenant metadata từ opaque token chưa introspect** để quyết định quota.
6. **Có RS egress rate limit theo AS/issuer**, không tự gửi vô hạn khi cache miss.
7. **Có concurrency bulkhead**, giới hạn outbound connections và timeout theo deadline.
8. **Không tạo waiting queue vô hạn**; dùng bounded queue hoặc fail-fast.
9. **Áp AS-side caller authentication trước per-client quota**, cùng pre-auth global protection.
10. **Áp global AS budget** và per-caller quota để một RS không gây starvation cho RS khác.
11. **Phân bổ fair share/priority lanes** từ trusted identity và route policy.
12. **Tính cả autoscaling/cold cache** khi chọn per-pod rate và burst capacity.
13. **Dùng token bucket/sliding window phù hợp**, test boundary bursts.
14. **Đặt quota Redis atomic** và key TTL/limits, chuẩn bị Redis outage policy.
15. **Không dùng raw Bearer token làm quota/cache key**; sử dụng fingerprint/HMAC khi thực sự cần.
16. **Ngăn unbounded per-token key cardinality** do bot unique token spray.
17. **Single-flight** với cùng token+issuer+resource+policy context khi có ích.
18. **Không dùng single-flight để bỏ audience/tenant/sender validation**.
19. **Positive cache có TTL hữu hạn**, không vượt `exp` theo RFC 7662.
20. **Có revocation-to-denial SLO** và invalidation khi policy yêu cầu.
21. **Không serve-stale cache sau TTL** khi AS bị 429/timeout.
22. **Negative caching thận trọng**, tính tới issuance replica lag.
23. **Phân biệt `200 active:false` với HTTP 429/401/5xx** trong code và alerts.
24. **Có retry budget toàn hệ thống và theo request**, chống amplification.
25. **Chỉ retry transient errors phù hợp**, không retry active:false/AS caller 401.
26. **Đọc `Retry-After` cả delay-seconds và HTTP-date**, giới hạn mức chờ theo deadline.
27. **Dùng exponential backoff + jitter** nếu retry được phép.
28. **Mỗi outbound retry attempt đều phải qua quota/bulkhead**.
29. **Circuit breaker chỉ tính lỗi dependency**, không dùng active:false làm AS failure.
30. **Fail closed** khi không có verified principal còn hiệu lực; không tạo Authentication giả.
31. **Cấu hình OpaqueTokenIntrospector bean đúng version Spring**, delegate đến AS tin cậy.
32. **Bảo vệ TLS/client credentials** và disable logs của token/introspection body.
33. **Không để caller chọn `introspection-uri`** từ untrusted HTTP input (SSRF/trust confusion).
34. **Áp scope/audience/tenant/object authorization sau introspection**, không chỉ `active:true`.
35. **Nếu DPoP/mTLS token-bound**, kiểm tra proof/cert của từng request dù metadata được cache.
36. **Thiết kế API outward 429/503/401/403 đúng nghĩa**, test filter-layer response.
37. **Test local limiter bằng fake clock/latch**, bao gồm release permits khi exception.
38. **Test AS 429/Retry-After với HTTP stub**, không thay bằng `opaqueToken()` mock.
39. **Load test invalid unique tokens, cold-cache rollout, AS latency spike, AS recovery**.
40. **Theo dõi metrics với label cardinality thấp**, tránh PII/token fingerprint trong labels.
41. **Có runbook AS outage và secret rotation**, không ép user logout khi backend credential lỗi.
42. **Đối chiếu Boot/Spring Security BOM** trước khi copy builder/exception handlers.
43. **Đo đồng thời authentication availability, AS protection và revocation SLO**.
44. **Chỉ tăng quota sau khi đo capacity**, không dùng tăng quota làm phản ứng duy nhất khi 429.
45. **Rà soát lại config theo tăng trưởng user, số RS instances, regions và loại token**.

## 36. Kết luận

**Rate limit introspection** là một phần của **remote call resilience** và là kiểm soát bảo mật quan trọng khi Resource Server dùng opaque access token. Mỗi bearer request có thể kích hoạt HTTP call tới AS; nếu không bảo vệ, token spraying, cold-cache rollout, retry storm hay AS slowdown có thể làm cả RS lẫn AS quá tải. Thiết kế tốt cần **rate/burst limiting, giới hạn đồng thời, timeout/deadline, quota công bằng, single-flight, bounded retry/circuit breaker và AS-side admission**.

Tuy nhiên, **mục tiêu tăng availability không được phá tính đúng đắn của authentication**: `429` không phải `active:false`, 401 của introspection caller không phải token user invalid; khi không có verified metadata còn hạn, RS **fail closed**, không tạo principal giả và không chấp nhận cached `active:true` đã quá TTL/`exp`. Positive cache có thể giảm AS load nhưng phải chấp nhận/đo **revocation window**. Spring Security hỗ trợ điểm mở rộng `OpaqueTokenIntrospector` để trang trí limiter, nhưng custom implementation phải **delegate đến nguồn AS đáng tin** và kiểm thử error translation ở filter layer theo phiên bản thực tế.

**Thành công trong production** không được đo bằng số lượng request 200 riêng lẻ: cần chứng minh trong các bài test **AS 429, token spray, multi-pod autoscaling, circuit-open, timeout, Redis outage và token revocation** rằng hệ thống vẫn giới hạn calls thực, không làm lộ credential, không làm AS sập và **không có request không được xác thực nào vượt qua quyền bảo vệ**.

## 37. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html), đặc biệt mục 2 (Request/Response), mục 4 (Security Considerations: caching, token state) và mục 5 (Privacy Considerations).
- [RFC 6585 — Additional HTTP Status Codes, mục 4 (429 Too Many Requests)](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): 429 và `Retry-After` là tín hiệu rate limiting, không phải token verdict.
- [RFC 9110 — HTTP Semantics, mục 10.2.3 (Retry-After)](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): `delay-seconds` hoặc `HTTP-date`.
- [Spring Security 6.5 — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): default introspector, custom bean, HTTP connection configuration.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): `introspect(String)` trả verified `OAuth2AuthenticatedPrincipal`.
- [Spring Security — SpringOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP introspection và builder.
- [Spring Security — OAuth2IntrospectionException Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/OAuth2IntrospectionException.html): exception cho introspection layer.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): sử dụng `ReactiveOpaqueTokenIntrospector` trong WebFlux.
- RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7009 (Token Revocation); RFC 8705 (mTLS Certificate-Bound Token); RFC 9449 (DPoP); RFC 9700 (OAuth 2.0 Security Best Current Practice).
