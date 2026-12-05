# Parallel request trong OAuth 2.0 opaque access token: đồng thời, single-flight và giới hạn tải an toàn

## 1. Vấn đề cốt lõi: một token, hàng trăm request cùng lúc

Một trình duyệt mở trang tổng quan. Client thực hiện nhiều request song song tới các API:

```http
GET /api/profile HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_T
```

```http
GET /api/invoices HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_T
```

```http
GET /api/notifications HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_T
```

Cả ba request có thể tới cùng Resource Server (RS) trong một thời điểm. Một cụm có hàng nghìn người dùng, mỗi người mở trang tạo 10–20 requests song song, có thể làm bùng số request introspection tới Authorization Server (AS) nếu RS gọi `POST /introspect` cho từng request ngay cả khi token trùng.

Với **opaque access token**, RS thường không tự xác minh chữ ký và claims trong chuỗi token như JWT có chữ ký; RS hỏi AS qua **OAuth 2.0 Token Introspection, RFC 7662**, hoặc dùng verified snapshot còn hợp lệ theo cache policy. Việc xác minh cần giữ các điều kiện: `active`, token kind, issuer/trust boundary, intended audience, expiration, scope, tenant/policy, sender constraint khi có và revocation freshness.

Một optimization thường được đề xuất là **single-flight**: khi nhiều request cùng cần xác minh **cùng token và cùng verification context**, một request thực hiện remote introspection; các request còn lại cùng chờ kết quả verified. Nhưng nếu làm sai, single-flight có thể tạo lỗi nghiêm trọng:

- Chia sẻ kết quả `active=true` giữa các audience hoặc tenant không tương thích.
- Cache token đã bị revoke vì một kết quả remote cũ về sau invalidation.
- Giữ futures mãi trong map khi AS timeout.
- Để một waiter cancel làm hủy verification cho mọi request khác.
- Chờ vô hạn trong Servlet request thread, nghẽn cả pool.
- Bỏ qua DPoP proof/mTLS certificate ở từng request vì token state đã được chia sẻ.
- Lộ raw bearer token qua key trong map, Redis, logs, metrics hoặc traces.
- Tạo hiệu ứng thundering herd theo **nhiều token khác nhau**, dù same-token single-flight hoạt động tốt.

Bài thuộc chương **Performance**, đề mục **Parallel request** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Phạm vi module là OAuth 2.0 opaque token, khác JWT, RS verification bằng introspection, scope/audience/expiration/revocation/caching và resilience. **Parallel request** được tiếp cận vừa là bài toán performance, vừa là ranh giới bảo mật.

> **Nguyên tắc:** Gộp **công việc xác minh token** khi cùng trust context, không gộp quyền truy cập nghiệp vụ của các HTTP requests. Mỗi request vẫn phải qua authorization và mọi sender proof của chính request đó. Khi AS không thể xác minh, fail closed; không tự suy `active=true`.

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao burst requests song song tạo nhiều introspection calls.
2. Phân biệt fan-out, concurrency, throughput, latency, queuing và head-of-line blocking.
3. Phân biệt **per-token single-flight**, positive cache và distributed cache.
4. Xác định điều kiện coalescing an toàn theo issuer, audience, token kind và verification policy.
5. Thiết kế token-key derivation bằng HMAC server-side, tránh raw token trong metrics/cache.
6. Dùng `ConcurrentHashMap`/`CompletableFuture` hoặc cơ chế tương đương để gom các calls, dọn entry khi complete/exception.
7. Thiết kế bounded in-flight map, per-AS bulkhead, HTTP connection pool và global/per-tenant rate limits.
8. Dùng absolute deadline, timeout và retry budgets không khuếch đại tải.
9. Xử lý waiter cancellation, interruption, partial failures và Client disconnect.
10. Phân biệt single-flight kết quả active/inactive và AS 401/429/5xx/timeout.
11. Không cho response `active=true` cũ hồi sinh token bị revoke sau tombstone/version update.
12. Kiểm `exp`, audience/scope, tenant/object authorization trên mọi request.
13. Giữ DPoP proof hoặc mTLS sender-binding validation theo từng request.
14. Đo logical verification leaders, waiters, HTTP attempts, cache hits, queue wait và p95/p99.
15. Tạo concurrency tests, load tests, chaos tests và runbook cho hiện tượng stampede.

Các ví dụ dùng **Java 17+, Spring Boot 3.x và Spring Security 6.x Servlet** với `OpaqueTokenIntrospector`. API/framework versions cần được đối chiếu trong ứng dụng thật. Không coi code minh họa là implementation production hoàn chỉnh khi chưa kiểm thử race, AS profile, timeout, revoke, sender proof và tracing.

## 3. Mô hình các request song song

```mermaid
sequenceDiagram
    autonumber
    participant A as Request A - GET profile
    participant B as Request B - GET invoices
    participant C as Request C - GET notifications
    participant RS as RS Token Verification
    participant AS as Authorization Server

    par Request A
        A->>RS: Verify T
    and Request B
        B->>RS: Verify T
    and Request C
        C->>RS: Verify T
    end
    RS->>RS: One in-flight verification for same safe key
    RS->>AS: POST /introspect token=T once
    AS-->>RS: HTTP 200 active=true, metadata
    par Serve A
        RS-->>A: Verified principal; check profile authorization
    and Serve B
        RS-->>B: Verified principal; check invoices authorization
    and Serve C
        RS-->>C: Verified principal; check notifications authorization
    end
```

**Single-flight** giảm số remote *logical verifications* đồng thời cho cùng identity/context. Nó không quyết định rằng cả ba nghiệp vụ đều được phép: `profile:read`, `invoices:read` và `notifications:read` có thể khác nhau dù dùng cùng token.

### 3.1. Kết quả introspection không phải kết quả API

AS trả `active=true` chỉ là trạng thái token theo AS; mỗi RS/route vẫn phải kiểm resource audience, scope, tenant, object-level ACL và sender constraint nếu áp dụng.

### 3.2. Một token có nhiều requests là hành vi bình thường

OAuth access token Bearer có thể được dùng nhiều lần trong thời hạn của nó. **Không coi mọi repeated access token là replay attack**. Replay detection cần theo profile riêng: DPoP `jti` proof, refresh token rotation reuse hoặc policy cụ thể; chúng không đồng nghĩa mỗi lần dùng access token phải unique.

### 3.3. Bài toán khác: nhiều token unique cùng lúc

Nếu 100.000 requests đều có **100.000 opaque token khác nhau**, per-token single-flight gần như không gom được việc gì. Lúc này cần rate limit, bounded AS concurrency, queue management, cache admission, token-spray detection và AS capacity.

## 4. Ba mô hình tải thường gặp

| Workload | Token distribution | Điểm nghẽn thường gặp | Công cụ thích hợp |
|---|---|---|---|
| Fan-out trong một trang web | 5–30 requests cùng token trong burst | Duplicate introspection, per-token contention | Single-flight + short verified cache. |
| M2M Client gọi 1.000 API requests/s | Một/few stable tokens lặp nhiều | Shared cache hot key, lock contention | Verified cache, bounded single-flight, per-client admission. |
| Token spray hoặc high-cardinality users | Nhiều token unique/unknown | AS overload, in-flight map memory, negative-cache cardinality | AS bulkhead, rate limits, bounded admission, fail closed. |
| Cross-region multi-RS burst | Cùng token tới nhiều pods/regions | Per-pod duplicate introspection, cache invalidation lag | Local single-flight + verified distributed cache; coordinated revoke. |
| Critical admin route | Ít requests nhưng fresh-only | Remote AS p99 và availability | Dedicated AS budget/pool, no stale fallback. |
| Browser refresh storm | Access token expired trên nhiều requests | AS token endpoint refresh rotation race | Client single-flight refresh; khác RS introspection single-flight. |

### 4.1. Đừng gom hai loại single-flight

**RS introspection single-flight**: gộp việc **xác minh access token** tới AS.

**Client refresh single-flight**: gộp việc **dùng refresh token** ở OAuth Client để xin access token mới, tránh refresh token rotation reuse.

Chúng nằm ở hai điểm hệ thống khác nhau và có failure/caching policy riêng.

### 4.2. Concurrent M2M không mặc định an toàn hơn user traffic

Một service Client có thể tạo lượng lớn requests với cùng token, nhưng quyền của nó vẫn giới hạn bởi audience, scope, tenant/resource policy. Không bypass verification vì `client_id` thuộc allowlist tên đẹp.

## 5. Concurrency, parallelism và throughput khác nhau thế nào?

- **Concurrency:** nhiều requests ở trạng thái xử lý/chờ cùng lúc.
- **Parallelism:** nhiều công việc thực sự chạy đồng thời trên CPU/threads/IO.
- **Throughput:** số requests xử lý xong trong một đơn vị thời gian, thường RPS.
- **Latency:** thời gian một request mất từ một mốc bắt đầu đến kết thúc.
- **Queueing:** request chờ thread, semaphore, connection hoặc AS capacity.
- **Backpressure/load shedding:** hạn chế nhận thêm công việc khi tài nguyên có giới hạn.

Một Servlet server có 200 worker threads không có nghĩa có 200 connections tới AS hoặc 200 AS verification slots. Nhiều threads có thể **cùng block** ở connection pool, làm p99 tăng và đó là saturation, không phải AS xử lý chậm.

### 5.1. Fan-out làm tăng tail latency của user action

Một trang cần 12 API responses để hiển thị; thời gian hoàn thành thường phụ thuộc **response chậm nhất**, không phải latency trung bình của 12 API. Khi từng request có xác suất 1% chậm, xác suất có ít nhất một slow request trong 12 requests độc lập là:

\[
1-(1-0.01)^{12} \approx 11.36\%.
\]

Đây là **xấp xỉ nếu các sự kiện độc lập**; thực tế cùng AS/pool/caches thường có tương quan, nên tail có thể cùng xấu hơn khi AS outage.

### 5.2. Không dùng parallelism để bỏ policy

Chạy scope/tenant checks đồng thời với AS introspection có thể không an toàn nếu trước khi xác minh RS đã dùng untrusted subject/tenant identifiers. Có thể chạy những tác vụ không nhạy cảm song song, nhưng **không truy vấn/trả dữ liệu được bảo vệ trên một principal chưa xác minh**.

## 6. Từ serial introspection tới duplicate parallel calls

Một request authn path cơ bản:

```text
Bearer resolve -> cache lookup -> AS introspection
 -> validate token metadata -> create principal
 -> scope/tenant/object authorization -> handler
```

Khi N requests đồng thời cùng token:

```text
Without single-flight:
  Request A -> cache MISS -> AS call #1
  Request B -> cache MISS -> AS call #2
  Request C -> cache MISS -> AS call #3
  ...
  Request N -> cache MISS -> AS call #N
```

Nếu AS call trung bình 40 ms và 100 parallel requests đổ vào trước khi call đầu tiên hoàn tất, hệ thống có thể gửi 100 network calls cho **một token state**. Cache có thể chỉ được điền sau khi call đầu tiên trở về: mọi request đã miss trước lúc đó vẫn gọi AS.

### 6.1. Thundering herd do cache stampede

Cache stampede là hàng loạt requests cùng phát hiện missing/expired entry và cùng tính lại dữ liệu. Với opaque token, dữ liệu đó là **verified introspection result**. Chỉ có cache mà không có coordination vẫn có thể stampede.

### 6.2. TTL jitter có giúp không?

Jitter làm lệch expirations giữa keys/instances, hữu ích giảm **đồng loạt** expiry. Nhưng jitter không thay single-flight cho một hot key cùng hết TTL. **Không kéo dài TTL vượt absolute token expiry/revocation budget chỉ để tránh stampede.**

### 6.3. Burst có thể từ malicious traffic

Attacker không cần token hợp lệ để gửi hàng nghìn random Bearer strings. Per-token coalescing không giúp khi mỗi string khác nhau; cần admission controls tại gateway/RS/AS.

## 7. Single-flight là gì, khác cache thế nào?

**Single-flight** giữ một **in-flight promise/future** theo verification key cho tới khi operation hoàn tất. Các waiters cùng quan sát một outcome được verified.

**Cache** lưu một **completed, previously verified result** trong một khoảng thời gian được security policy cho phép.

| Thuộc tính | Single-flight | Positive introspection cache |
|---|---|---|
| Lưu gì? | Future của một operation đang diễn ra. | Snapshot verified active và metadata/context. |
| Khi nào tồn tại? | Chỉ trong lúc operation in-flight. | Sau khi operation hoàn tất, trong TTL. |
| Có tự gia hạn validity không? | Không. | Không được vượt absolute deadline. |
| Cùng-token requests đến sau khi leader hoàn tất? | Có thể tạo operation mới nếu không có cache. | Dùng snapshot còn đủ điều kiện. |
| Chia sẻ errors? | Các waiters nhận cùng failure. | Dependency errors không được cache như token inactive. |
| Giảm AS calls? | Giảm duplicate concurrent calls. | Giảm repeated calls theo thời gian. |
| Security risk | Cross-context coalescing, cancellation, stale future. | Stale active beyond exp/revoke, negative-cache sai. |

### 7.1. Single-flight không phải `synchronized` global

Một `synchronized` lock cho **mọi** tokens sẽ làm token A chờ token B dù hai việc độc lập. Nên coalesce theo **safe key** và chặn tổng remote work bằng bounded admission; không serialize tất cả tokens qua một lock.

### 7.2. Failures thường không được giữ trong in-flight map

Nếu một future lỗi và vẫn nằm trong map, token có thể bị “kẹt lỗi” mãi sau khi AS phục hồi. Xóa entry khi completed (với conditional remove để tránh xóa entry thay thế), đồng thời có retry/backoff/rate limits độc lập.

## 8. Xác định đơn vị đo trước khi tối ưu

Ví dụ 1.000 incoming protected requests:

```text
600 usable L1 cache hits
150 usable L2 cache hits
 50 bounded confirmed-inactive negative hits
 70 remote verification leaders
100 in-flight waiters joined leaders
 30 unavailable/rejected before new AS work
-------------------------------------------
1000 protected API requests
```

Giả sử 70 leaders tạo 82 outbound HTTP attempts vì 12 retries:

| Counter | Giá trị | Bài toán trả lời |
|---|---:|---|
| Incoming protected requests | 1.000 | User-facing throughput. |
| Remote logical verification leaders | 70 | Số công việc remote unique đang tạo. |
| In-flight waiters | 100 | Số requests được coalesce (không gọi AS riêng). |
| AS HTTP attempts | 82 | AS traffic thực, gồm retries. |
| Cache eligible hits | 750 | Số request dùng verified snapshot L1/L2. |
| Negative cached inactive | 50 | Các request bị deny từ confirmed inactive cache. |

**Không lấy 82 attempts chia 70 leaders rồi gọi đó là “AS calls per API request”.** Cần ghi rõ denominator. Metrics latency của một waiter gồm thời gian chờ, còn AS attempt timer thuộc leader.

### 8.1. Đo queue trước HTTP pool

Nếu chờ 300 ms lấy connection rồi AS HTTP xử lý 20 ms, chỉ báo AS HTTP p95 20 ms sẽ bỏ qua bottleneck queue. Đo logical authn latency **bao gồm queue**.

### 8.2. Đo success, inactive và timeout

AS HTTP 200 `active=false` là negative token state; AS HTTP 429/5xx/timeout không phải inactive. Các failures vẫn cần latency observations, nếu không dashboard p99 sẽ đẹp giả khi AS outage.

## 9. Little's Law và giới hạn concurrency

Với hệ thống ổn định, trung bình:

\[
L = \lambda W
\]

Trong đó `L` là số operations concurrent trung bình, `λ` throughput/s, `W` latency trung bình bằng giây. Nếu AS nhận 400 introspections/s, mỗi call trung bình 0,05 s, số AS operations in flight trung bình xấp xỉ 20.

### 9.1. Đừng dùng p99 thay mean trong Little's Law

`L=λ×p99` không phải quan hệ Little's Law chuẩn; cần mean và điều kiện ổn định. P99 giúp chọn buffer/deadline, không trực tiếp thay cho `W`.

### 9.2. Sizing cần headroom

Một AS client pool đúng bằng 20 slots cho tải trung bình 20 concurrent có thể overload khi burst, retries hoặc tail kéo dài. Cần headroom, bounded queue và backpressure. Tăng pool vô hạn có thể làm AS quá tải.

### 9.3. Rate limit và concurrency limit bổ sung nhau

Rate limit chặn requests/s; semaphore/bulkhead chặn số remote introspections cùng lúc. Một request có thời gian giữ slot 5 s có thể gây saturation dù RPS chưa cao; cần cả hai.

## 10. Những bất biến không được hy sinh khi gom request

1. **Issuer trust:** Token xác minh theo trusted AS; không lấy endpoint từ untrusted token/header.
2. **Audience:** Verified token phải đúng resource; không dùng kết quả Billing cho Documents.
3. **Token kind:** Chỉ OAuth access token đúng contract, không dùng refresh token/ID token làm Bearer RS.
4. **Expiry:** Không accept khi `now >= exp`; cache/future không kéo dài exp.
5. **Revocation:** Known revoke tombstone/epoch thắng kết quả active cũ.
6. **Scope:** Mỗi route cần đủ scopes; single-flight không chia sẻ authorization result.
7. **Tenant/object policy:** Mỗi request vẫn kiểm tenant membership, ownership và ACL.
8. **Sender binding:** DPoP proof/mTLS certificate thuộc **request hiện tại**, không tự được xác minh nhờ một future token active.
9. **Availability:** Timeout/AS 401 caller/429/5xx/protocol failure không được biến thành `active=true` hay `active=false` giả.
10. **Privacy:** Không log raw Bearer, AS Client secret, user/tenant IDs tùy ý trong metrics/traces.
11. **Resource bounds:** Không cho in-flight map/queue/pool grow không giới hạn vì Client-supplied token strings.
12. **Isolation:** Một cancellation, retry hoặc error của request này không được âm thầm phá outcome của request khác.

Một optimization chỉ được coi là **đạt** nếu đo giảm p95/p99/AS load **và** các bất biến trên vẫn được chứng minh bằng tests.

## 11. Thiết kế đường xử lý từ request tới AS

```mermaid
flowchart TD
    R[Incoming protected HTTP request] --> B[Bearer token resolver]
    B --> M{Valid Bearer request syntax?}
    M -->|No| X[400 invalid_request or 401 challenge]
    M -->|Yes| K[Trusted key and verification context]
    K --> C{Usable positive/negative snapshot?}
    C -->|Active verified| V[Revalidate expiry, audience, revoke and context]
    C -->|Confirmed inactive| N[Reject 401 invalid_token]
    C -->|No| IF{In-flight same safe key?}
    IF -->|Yes| W[Join waiter with own deadline]
    IF -->|No| CAP{Leader capacity available?}
    CAP -->|No| F[Fail closed / safe availability response]
    CAP -->|Yes| L[Register leader future]
    L --> H[AS HTTP pool, retries within deadline]
    H --> AS{Trusted introspection result}
    AS -->|active true| AV[Validate token metadata]
    AS -->|active false| N
    AS -->|Transport/protocol failure| F
    AV --> P[Publish verified result to same-key waiters]
    W --> P
    P --> V
    V --> A[Authorize scope, tenant, object and sender proof]
    A --> D{Allowed for this HTTP request?}
    D -->|Yes| OK[Business operation]
    D -->|No| DENY[403 or safe 404]
```

Các mũi tên diễn đạt logic, không phải một API Spring Security tự có. Nếu cached state được xử lý trước AS, phải có chính sách invalidation chính xác để không ưu tiên cache active cũ khi đã nhận authoritative inactive/revocation state.

### 11.1. Cache và single-flight đặt ở tầng nào?

Thường đặt bên trong/custom decorator của `OpaqueTokenIntrospector` hoặc một verification service, sao cho request header/filter vẫn xử lý bình thường. **Không** dùng kết quả application/controller trả về để chia sẻ cho mọi HTTP request trùng token, vì object authorization và response có thể khác.

### 11.2. Lúc nào dùng cache?

Một positive cache chỉ được dùng nếu snapshot đã validated, chưa `exp`, chưa vượt immutable `cacheNotAfter`, không có known revoke, đúng trust context và route tier cho phép cache. Negative cache chỉ cho AS-confirmed inactive, bounded TTL/admission.

### 11.3. Lúc nào single-flight?

Khi cache miss hoặc policy yêu cầu fresh verification mà nhiều request cùng đủ điều kiện chia sẻ **cùng verification call**. Các critical routes có fresh requirement có thể không được join với verification stale/cached theo policy; key/coalescing policy phải phản ánh điều này.

## 12. Single-flight key: không chỉ `token.hashCode()`

Không dùng:

```java
// PHẢN VÍ DỤ: hashCode không phải crypto và dễ collision.
String key = Integer.toHexString(rawToken.hashCode());
```

Không dùng:

```java
// PHẢN VÍ DỤ: raw token là bearer secret và có thể rò.
Map<String, CompletableFuture<?>> inFlightByRawToken;
```

Một verification key an toàn có thể gồm:

```text
HMAC-SHA256(server_secret, raw_access_token)
+ trusted AS alias
+ RS introspection-caller/authentication profile
+ required resource audience / token type
+ verification policy version / fresh-only mode
+ optional trusted tenant authority context
```

### 12.1. Phần HMAC và context có vai trò khác nhau

**HMAC** che raw token khỏi string keys trong map/metrics/cache. **Context fields** tách những operation không được coalesce với nhau. Tất cả context fields phải lấy từ cấu hình trusted/verified routing, không trực tiếp từ `X-Issuer` do Client gửi.

### 12.2. Vì sao `token.hashCode()` không đủ?

Java `hashCode()` có không gian nhỏ, dễ đụng độ và không bảo vệ confidentiality. Kẻ tấn công có thể cố tình tạo collision, làm các request khác token cùng chờ/dùng một future. Phải dùng cryptographic keyed digest và cấu trúc key không nhập nhằng.

### 12.3. Issuer và audience là ranh giới security

Token T introspected từ AS-A không tự có hiệu lực ở AS-B. Kết quả cho Billing không mặc nhiên dùng ở Documents. Nếu AS tailor introspection theo RS caller hoặc resource, key phải phân biệt những contexts đó.

### 12.4. `scope` theo HTTP route có cần nằm trong key không?

Nếu single-flight chỉ chia sẻ **AS token verification result độc lập với route**, scope của từng API không nhất thiết nằm trong key, vì mỗi request vẫn kiểm scope sau khi nhận principal. **Nhưng** nếu AS introspection request hoặc response được tùy biến theo resource/action, coalescing key bắt buộc phản ánh input đó; không tự giả định mọi AS trả cùng metadata cho mọi caller.

### 12.5. Tenant identity và user context

Đừng đưa arbitrary tenant ID từ untrusted header vào HMAC key rồi coi đó là quyền. Nếu hệ thống AS phân quyền introspection theo tenant, dùng trusted tenant/issuer context và một key namespace rõ ràng, đồng thời vẫn kiểm membership/ACL sau verification.

## 13. Ví dụ Java: tạo protected verification key

```java
package example.security.opaque;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TokenKeyFactory {
    private static final String ALGORITHM = "HmacSHA256";

    private final SecretKeySpec secretKey;
    private final String trustedNamespace;

    public TokenKeyFactory(
        byte[] secret,
        String trustedNamespace
    ) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException(
                "A secret with >=256 bits is required"
            );
        }
        this.secretKey =
            new SecretKeySpec(secret.clone(), ALGORITHM);
        this.trustedNamespace = trustedNamespace;
    }

    public String fromToken(String rawToken) {
        try {
            // Mac không thread-safe: tạo instance mới mỗi lần.
            Mac mac = Mac.getInstance(ALGORITHM);
            mac.init(secretKey);

            byte[] digest = mac.doFinal(
                rawToken.getBytes(StandardCharsets.UTF_8)
            );
            return trustedNamespace + ":" +
                HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(
                "Unable to derive protected token key", e
            );
        }
    }
}
```

**Đây là key factory minh họa** cho **một trusted verification namespace cố định**. Nếu app có nhiều AS/audiences, tạo namespace từ allowlisted structured values sao cho không có ambiguity, hoặc hash/HMAC một encoding có length-prefix cho toàn bộ tuple. Secret lấy từ protected secret manager và rotate theo policy; không log nó.

### 13.1. Local vs distributed key

Nếu single-flight chỉ nằm trong một JVM, một per-process secret được quản lý an toàn có thể đủ; nếu L2 distributed cache cần stable keys giữa nodes, phải dùng shared secret/rotation strategy. Không để key khác nhau sau rollout khiến silent cache misuse/cross-tenant leakage.

### 13.2. Không dùng digest làm metric label

Ngay cả keyed HMAC token digest cũng là stable per-token identifier và có cardinality lớn. Nó nên chỉ dùng nội bộ với quyền hạn kiểm soát, không public Prometheus/Grafana labels hoặc external tracing.

### 13.3. Không đặt trust namespace từ Client input

Một `X-AS-URL: https://attacker` không được dùng để chọn introspection endpoint hoặc cache namespace. Opaque token phải được đưa tới **trusted AS được cấu hình**, tránh SSRF và Bearer exfiltration.

## 14. Hai semaphore cần phân biệt: leader admission và HTTP attempts

Single-flight giải quyết duplicate calls cùng key, nhưng **không giới hạn** số key khác nhau. Có thể dùng:

- **Leader admission semaphore:** hạn chế số distinct in-flight verification leaders trong JVM/partition; ngăn map/futures grow không giới hạn.
- **AS HTTP concurrency bulkhead:** hạn chế số outbound AS calls active theo trusted endpoint; có thể nằm trong HTTP client/pool wrapper.
- **Bounded queue/deadline:** giới hạn bao lâu một leader/waiter được phép chờ.
- **Per-client/IP/admission rate limit:** ngăn token spray tạo vô hạn unique keys.
- **Resource-aware prioritization:** critical fresh-only paths có reserved budget theo security-approved policy.

### 14.1. Đừng chỉ cấu hình `maxConnections`

Một HTTP pool 20 connections có thể khiến 2.000 Servlet threads chờ pool, gây queue explosion. Semaphore/admission trước network giúp chặn overload sớm thay vì để tất cả threads block.

### 14.2. Càng nhiều semaphore càng cần lock ordering

Nếu một thread giữ semaphore A rồi chờ B, thread khác giữ B rồi chờ A, có nguy cơ deadlock. Thiết kế thứ tự acquisition cố định, ít layers nhất có thể, và luôn release trong `finally`.

### 14.3. AS rate limit vẫn cần

Concurrency limit không chặn 10.000 requests/s nếu mỗi request hoàn tất rất nhanh. Có thể cần token bucket rate limiter per trusted AS/Client profile; timeout và 429 phải có bounded retries.

## 15. Java: per-JVM single-flight decorator cho `OpaqueTokenIntrospector`

Mẫu sau giải quyết một vấn đề cụ thể: **gom các concurrent introspection operations có cùng trusted key**, giới hạn số leaders và chờ có timeout. Nó **không** làm distributed cache, revocation invalidation, full token validation, sender-binding hoặc HTTP client timeout thay bạn.

```java
package example.security.opaque;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.Function;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SingleFlightOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Function<String, String> protectedKey;
    private final ConcurrentHashMap<
        String,
        CompletableFuture<OAuth2AuthenticatedPrincipal>
    > inFlight = new ConcurrentHashMap<>();

    private final Semaphore leaderSlots;
    private final long waiterTimeoutMillis;

    public SingleFlightOpaqueTokenIntrospector(
        OpaqueTokenIntrospector delegate,
        Function<String, String> protectedKey,
        int maxLeaders,
        long waiterTimeoutMillis
    ) {
        if (maxLeaders <= 0 || waiterTimeoutMillis <= 0) {
            throw new IllegalArgumentException(
                "Limits must be positive"
            );
        }
        this.delegate = delegate;
        this.protectedKey = protectedKey;
        this.leaderSlots = new Semaphore(maxLeaders);
        this.waiterTimeoutMillis = waiterTimeoutMillis;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(
        String token
    ) {
        String key = protectedKey.apply(token);
        var existing = inFlight.get(key);

        if (existing != null) {
            return await(existing);
        }

        // Admission giới hạn số *leaders* (unique active keys).
        // Khi hết slot, kiểm tra lần nữa để join leader
        // vừa được đăng ký trước khi fail closed.
        if (!leaderSlots.tryAcquire()) {
            existing = inFlight.get(key);
            if (existing != null) {
                return await(existing);
            }
            throw new OAuth2IntrospectionException(
                "Verification capacity exhausted"
            );
        }

        var created =
            new CompletableFuture<OAuth2AuthenticatedPrincipal>();

        existing = inFlight.putIfAbsent(key, created);
        if (existing != null) {
            leaderSlots.release();
            return await(existing);
        }

        try {
            // Delegate phải có remote HTTP connect/read/deadline
            // và token validation phù hợp policy trước khi publish.
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            created.complete(principal);
            return principal;
        } catch (RuntimeException | Error e) {
            created.completeExceptionally(e);
            throw e;
        } finally {
            // Conditional removal: không xoá entry mới cùng key.
            inFlight.remove(key, created);
            leaderSlots.release();
        }
    }

    private OAuth2AuthenticatedPrincipal await(
        CompletableFuture<OAuth2AuthenticatedPrincipal> shared
    ) {
        try {
            return shared.get(
                waiterTimeoutMillis,
                TimeUnit.MILLISECONDS
            );
        } catch (TimeoutException e) {
            // Không cancel shared future: các waiters khác
            // vẫn cần outcome của leader.
            throw new OAuth2IntrospectionException(
                "Verification wait exceeded deadline", e
            );
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new OAuth2IntrospectionException(
                "Verification wait interrupted", e
            );
        } catch (ExecutionException e) {
            Throwable root = e.getCause();
            if (root instanceof RuntimeException exception) {
                throw exception;
            }
            if (root instanceof Error fatal) {
                throw fatal;
            }
            throw new OAuth2IntrospectionException(
                "Verification failed", root
            );
        }
    }
}
```

### 15.1. Vì sao không gọi remote AS trong `computeIfAbsent`?

`ConcurrentHashMap.computeIfAbsent` mapping function có những ràng buộc về blocking/recursive updates và có thể giữ synchronization trong quá trình tính. **Không nên đặt HTTP request blocking kéo dài bên trong mapping function.** `putIfAbsent` một future rất nhanh rồi gọi delegate **bên ngoài map atomic operation** dễ kiểm soát hơn.

### 15.2. Những giả định của ví dụ

- `protectedKey` được derive từ token bằng HMAC và trusted verification context, không phải `String.hashCode()`.
- Delegate đã implement strict validation (active/aud/issuer/kind/expiry/context), không trả principal nếu policy chưa đạt.
- Caller sử dụng checked HTTP timeouts/deadline; việc `get(waiterTimeout)` **không** giới hạn thời gian chạy của **leader**.
- Một future trong map chỉ đại diện cho công việc chưa hoàn tất. Completed futures bị xóa; không có positive cache trong snippet.
- Capacity rejection là **dependency overload/unavailable**, không phải confirmed `active=false`; external HTTP mapping cần xử lý riêng.
- Trong demo, leaderSlots giới hạn in-flight logical leaders, **không** tự bảo đảm AS attempt concurrency nếu delegate chạy nhiều retries/parallel AS requests bên trong.

### 15.3. In-flight key có thể cần version/revoke fencing

Một AS response `active=true` bắt đầu trước revoke nhưng hoàn tất sau tombstone có thể stale; production cần check authoritative revocation epoch/version và cache write fencing **trước khi phát verified principal**. Mẫu chỉ tập trung single-flight cơ bản, chưa giải quyết revocation race.

### 15.4. Error from leader được chia sẻ, không biến thành invalid token

Nếu delegate ném `BadOpaqueTokenException` cho AS-confirmed inactive, waiters nhận cùng exception. Nếu delegate ném `OAuth2IntrospectionException` vì AS timeout, waiters cũng nhận failure; không convert mọi lỗi thành revoked/active=false.

## 16. Phân tích chi tiết tính đúng của `putIfAbsent`

Hai threads A/B cùng xác minh key K:

```text
A: inFlight.get(K) -> absent
B: inFlight.get(K) -> absent

A: acquire leader slot
B: acquire leader slot (tạm thời)

A: putIfAbsent(K, futureA) -> absent; A is leader
B: putIfAbsent(K, futureB) -> futureA; B releases slot

A: delegate.introspect(T) -> verified result
A: complete futureA -> wakes B
A: remove(K, futureA)
A: release leader slot

B: await(futureA) -> same verified result
```

### 16.1. Tại sao B tạm giữ một slot?

B đã acquire trước khi biết A đăng ký future; sau khi `putIfAbsent` thua, B release ngay và chuyển thành waiter. Dù có chút admission overhead, pattern tránh map chứa không giới hạn leaders.

### 16.2. Khi hết permit đúng lúc key được tạo

Nếu `leaderSlots.tryAcquire()` fail, code check `inFlight.get(key)` lần nữa. Có thể xảy ra race A sắp put key nhưng chưa kịp; B sẽ fail-closed nhanh, không tự chờ vô hạn. Đây là **conservative availability trade-off**, không phải authentication bypass.

### 16.3. Double completion?

Chỉ leader sở hữu `created` và complete nó. Waiters không complete/cancel shared future. `remove(key, created)` conditional đảm bảo không xóa một future thay thế nếu race/retry.

### 16.4. Visibility/happens-before

`ConcurrentHashMap` và `CompletableFuture` cung cấp concurrency primitives cho safe publication trong điều kiện object được coi là immutable/read-only. **Không mutate principal authorities/attributes sau khi publish**; nếu implementation dùng mutable maps/lists, copy thành immutable snapshot trước khi chia sẻ.

## 17. Cancellation và interruption: waiter không sở hữu leader

Một Client đóng browser tab giữa lúc chờ AS. Nếu request waiter tự gọi:

```java
sharedFuture.cancel(true); // PHẢN VÍ DỤ
```

nó có thể khiến những request khác cùng token bị hủy vì cùng future. Đúng là waiter kết thúc phần chờ của **mình**, release request resources, để shared operation tiếp tục nếu có các waiters khác hoặc leader cần kết quả.

### 17.1. Timeout của waiter

`CompletableFuture.get(timeout)` chỉ giới hạn thời gian **chờ**. Sau timeout, waiter bị từ chối theo policy, future của leader có thể vẫn hoàn tất để phục vụ các request khác; không tự gia hạn access token TTL.

### 17.2. Timeout của leader

Leader có thể block trong network call nếu không cấu hình connect/read/overall deadline. Cần HTTP client timeout và queue deadline riêng; single-flight không tự chặn AS call đang treo.

### 17.3. Servlet thread pool

Với synchronous `OpaqueTokenIntrospector`, mỗi waiter block một Servlet worker thread. Nếu có 1.000 waiters cùng token, AS calls giảm nhưng thread starvation vẫn có thể xảy ra. Giới hạn waiters/admission và cân nhắc async/reactive architecture có instrumentation/timing chính xác.

### 17.4. Leader bị interrupt

Một leader bị interrupted cần complete future exceptionally, release semaphore và remove map entry trong `finally`. Các exception paths có chứa checked/interruption của underlying HTTP client; phải test chúng, không chỉ success.

## 18. Coalescing result phải immutable và scoped

`OAuth2AuthenticatedPrincipal` có attributes/authorities từ introspection. Khi trả cùng object reference cho nhiều waiters, tránh code downstream mutate:

```java
// PHẢN VÍ DỤ: request A sửa shared attributes,
// request B có thể thấy authority/tenant bị thay đổi.
principal.getAttributes().put(
    "tenant_id",
    clientSuppliedTenant
);
```

Không phải mọi implementation của `getAttributes()` đều mutable; code trên có thể ném exception, nhưng quan trọng là **không thiết kế mutation shared state**.

### 18.1. Clone/copy khi cần

Sử dụng immutable verified snapshot cho shared state, và tạo request-specific security context/authentication objects theo framework. Không đưa request-scoped audit fields/DPoP proof vào shared principal.

### 18.2. Per-request policy không được skip

Nếu A GET profile, B POST payments, C DELETE account, cùng một token active không tự cấp mọi quyền; sau single-flight mỗi request vẫn authorize theo method/resource/object.

### 18.3. Context mismatch phải reject

Không dùng cùng future nếu AS introspection request context khác: RS caller permission khác, audience khác, trusted AS khác hoặc token type/tenant binding khác theo contract.

## 19. Không dùng global synchronized lock cho introspection

```java
// PHẢN VÍ DỤ: mọi token phải xếp hàng toàn cục.
public synchronized OAuth2AuthenticatedPrincipal introspect(
    String token
) {
    return delegate.introspect(token);
}
```

Nếu 100 unique tokens, each AS call 40 ms, global lock có thể tạo hàng đợi 4 giây trước cả khi xét pool/AS capacity. Nó giảm đồng thời thành 1, nhưng phá throughput và p99.

### 19.1. Per-key coalescing khác bulkhead

Per-key future coalescing giúp các requests cùng token chia sẻ work. Bulkhead giúp toàn hệ thống không phát quá nhiều remote calls concurrently. Hai công cụ giải quyết hai vấn đề **khác nhau**.

### 19.2. Per-key lock cleanup

Nếu dùng map locks riêng theo token, lock objects cần cleanup đúng; không giữ locks vô hạn theo Client-supplied raw token. Trong practice, future-based single-flight thường dễ biểu diễn kết quả/exception cho waiters hơn map lock thủ công.

## 20. Positive cache kết hợp single-flight

Pipeline thực tế thường:

```text
request T
  -> validate Bearer syntax
  -> lookup verified cache snapshot
      -> usable active: validate current request policy
      -> confirmed inactive: deny
      -> absent/expired: join/start in-flight verification
  -> leader calls trusted AS
      -> active=true: validate strict context; maybe cache fixed-TTL snapshot
      -> active=false: deny; maybe cache short negative
      -> AS error: fail closed; do not negative-cache as inactive
  -> release waiters
  -> per-request authorization (scope/tenant/object/sender)
```

### 20.1. Cache admission chỉ sau validation

Không cache `active=true` trực tiếp từ HTTP status 200. AS response `{"active":false}` cũng HTTP 200. Parse strict Boolean, resource audience/type/issuer/exp contract và revocation policy trước khi phát verified snapshot.

### 20.2. `exp` và cache deadline

Positive cache usable khi `now < cacheNotAfter` và `now < exp` (nếu trusted `exp` được yêu cầu), không có known revoke. TTL phải kẹp security-approved revoke freshness budget; nếu AS không cung cấp exp, không tự cache vô hạn.

### 20.3. Caching và “parallel” có thể tạo race

Leader A bắt đầu trước revoke, leader B có thể được tạo sau khi A timeout; nếu B nhận inactive trước nhưng A active về sau, old active response không được ghi đè revoke tombstone. Cần fencing/epoch.

## 21. Revocation race trong parallel request: active cũ không được hồi sinh

Một race có thể xảy ra ngay cả khi key và single-flight logic đúng:

```mermaid
sequenceDiagram
    autonumber
    participant R as RS
    participant AS as Authorization Server
    participant C as Cache with tombstone

    R->>AS: Introspect T (started at revocation epoch 11)
    Note over AS: In-flight read sees active=true
    AS->>AS: Commit revocation T at epoch 12
    AS-->>C: Trusted revoke/invalidation event epoch 12
    C->>C: Tombstone(T, 12)
    AS-->>R: Old response active=true, epoch 11
    R->>C: Try store active snapshot epoch 11
    C-->>R: Reject stale write (11 < 12)
    R-->>R: Deny according to fresh revoke state
```

Nếu code chỉ có `cache.put(key, active)` và bỏ qua version/tombstone, token đã thu hồi có thể được **hồi sinh**.

### 21.1. Phân biệt issuance/AS epoch và cache version

Version/fencing token state cần đến từ nguồn đáng tin hoặc cơ chế monotonic epoch với contract rõ. Không tự giả AS luôn trả `revocation_epoch` theo RFC 7662; đây là **extension/architecture-specific**.

### 21.2. Compare-and-set, tombstone và fencing

Một cache write chỉ được phép nếu phiên bản mới không cũ hơn authoritative revoked epoch. Nếu AS không cung cấp sequence/version, cần giải pháp nhất quán khác: epoch từ revocation log, active snapshot fixed TTL phù hợp SLO, invalidate+no stale admission hoặc fresh introspection. Không thể bảo đảm instantaneous revoke chỉ bằng single-flight.

### 21.3. Leader có nhiều waiters

Một leader active response stale không được complete nhiều waiters thành authenticated principals sau khi RS đã biết revoke. Cần kiểm valid/revocation state **trước khi publish** kết quả cho future và có thể recheck trước per-request authorization nếu race boundary yêu cầu.

### 21.4. SLO đo trên mọi RS nodes

AS revoke HTTP 200 không tự chứng minh mọi RS deny cùng lúc. Dùng synthetic token, measure `AS authoritative commit → last serving RS deny` và polling resolution. Không dùng raw token trong logs/metrics.

## 22. Expiration trong khi nhiều requests đang chờ

Một token exp lúc 12:00:00Z:

```text
11:59:59.950  A starts introspection
11:59:59.970  B joins A's future
12:00:00.010  AS responds active=true with exp=12:00:00Z
12:00:00.012  A/B receive completion
```

Đến khi A/B nhận kết quả, `now >= exp`. Nếu RS chỉ kiểm exp lúc bắt đầu và không check lúc publish/authorize, token expired có thể được chấp nhận.

### 22.1. Deadline của cache không phải deadline của HTTP request

`cacheNotAfter` dùng cho verified snapshot eligibility; `requestDeadline` dùng để giới hạn request latency; `tokenExp` là validity cutoff. Không tự xem chúng là một timestamp hay reset exp khi AS phản hồi chậm.

### 22.2. AS có thể không trả exp

RFC 7662 không bắt buộc mọi introspection response có `exp`. Nếu RS yêu cầu bound để cache hoặc high-assurance operation, cần AS contract/trusted alternative; không tự tạo “token expires in 60s” từ request start mà bảo là AS-authoritative.

### 22.3. Waiter trả principal sau exp

Test bằng fake Clock để đưa thời gian tới `now == exp` lúc future complete. Expected: reject theo policy (không có authenticated access) ngay cả khi AS response đã chứa `active=true` trước đó.

## 23. Phân loại AS errors đúng khi có concurrent waiters

Các waiters cần biết operation **không xác minh được** hay **AS xác nhận inactive**. Tách:

| AS response/tình huống | Outcome leader | Waiters nhận | Cache policy |
|---|---|---|---|
| `HTTP 200 {"active":true}` + required metadata valid | Verified active | Verified result scoped | Positive cache nếu đủ TTL/freshness. |
| `HTTP 200 {"active":false}` | Confirmed inactive | Authentication reject | Negative bounded cache tùy policy. |
| AS HTTP 401 RS caller secret | Caller-auth/config failure | Dependency failure, no principal | **Không** negative-cache token. |
| AS HTTP 403 caller permission | Permission/config failure | Dependency failure | Không negative-cache. |
| AS HTTP 429 | Rate-limited/unavailable | Dependency failure | Không negative-cache active/inactive. |
| AS HTTP 500/502/503 | Transport/server unavailable | Dependency failure | Không fabricate `active=false`. |
| Timeout/circuit OPEN | Unavailable | Deadline failure | Không fabricate token state. |
| TLS mismatch/untrusted redirect | Trust/integrity failure | Fail closed, security alert | Không fallback to untrusted AS. |
| `active` string/null/missing | Protocol error | Fail closed | Không coerce Boolean. |
| Active but aud/type mismatch | Resource credential rejected | No authenticated principal | Reject, no widening audience. |
| Active with insufficient route scope | Token verified, authz denied | Per-request 403 | Không negative-cache token globally. |

### 23.1. HTTP response đối với OAuth Client

RFC 6750 định nghĩa `invalid_request`/400, `invalid_token`/401, `insufficient_scope`/403 trong appropriate contexts. AS dependency unavailable không có Bearer error code chuẩn riêng; API có thể dùng safe 503 theo custom mapping, nhưng Spring Security exception default cần integration test. Không biến mọi unavailable thành public `invalid_token` để “dễ cho Client”.

### 23.2. Một leader failure có thể khuếch tán ra nhiều requests

Single-flight giảm remote AS calls nhưng một single AS outage có thể khiến 100 waiters cùng fail. Metrics nên ghi **một remote failure** và **100 failed protected requests**, theo hai populations khác nhau; không báo “AS failed 100 times”.

### 23.3. Inactive result không cần retry

Nếu trusted AS đã trả `active=false`, retry ngay cùng token thường chỉ thêm load và có thể tạo token oracle. Không dùng AS `active=false` để kích hoạt automatic retry to another AS.

## 24. Retry amplification và deadline budget

Nếu một incoming request có thể retry introspection 3 lần, và 100 parallel requests cùng token đều gọi AS riêng, worst case có thể lên tới **300 HTTP attempts**. Single-flight có thể giảm xuống 3 attempts cho cùng key, nhưng nếu có 100 unique keys, vẫn 300 attempts. Vì vậy phải có **global/per-AS retry budget**.

```text
Request authentication deadline:   250 ms
Queue wait already used:            40 ms
Attempt 1 timeout:                 100 ms
Remaining budget:                  110 ms
Retry backoff:                      20 ms
Attempt 2 allowed max:             90 ms
=> Stop at deadline if not verified; fail closed.
```

### 24.1. Retry loại lỗi nào?

- Transient network/AS 502/503/429 có thể retry giới hạn theo idempotent semantics, `Retry-After` và policy.
- AS-confirmed `active=false` **không** retry để tìm active.
- AS HTTP 401 caller credentials sai cần config/secret rotation, không spam retry.
- TLS trust failure cần security/config fix, không disable cert validation.
- Protocol error malformed JSON cần alert/deploy fix, không coi token revoked.

### 24.2. Exponential backoff và jitter

Jitter giúp nhiều leaders không retry cùng lúc. Backoff phải nằm trong overall deadline; không giữ Servlet threads ngủ quá lâu. Nếu AS gửi `Retry-After` vượt deadline, request có thể fail closed thay vì chờ.

### 24.3. Positive cache fallback

Nếu AS outage, chỉ dùng previously verified snapshot còn **absolute TTL/exp/revoke/route policy** cho phép; không tạo new active từ failure, không kéo dài TTL. High-risk routes có thể cấm fallback.

### 24.4. Request đã bị Client cancel

Không mặc định tiếp tục N retries khi không còn waiters và leader cũng không cần kết quả; cancellation policy phải bảo đảm cleanup, không gây shared future leak hoặc AS call cascade.

## 25. Bounded admission: ưu tiên fail-closed hơn queue không giới hạn

Một setup nhiều tầng:

```text
Incoming API request
  -> Gateway rate limit / WAF
  -> Bearer resolver / header size guard
  -> L1 and L2 verified cache
  -> per-key in-flight lookup
  -> bounded leader admission (no unbounded map)
  -> bounded AS concurrency + connection pool
  -> bounded deadline/retry budget
  -> verified outcome or fail-closed failure
```

### 25.1. Admission fail có thể trả gì?

Khi RS hết capacity xác minh, request chưa có credential đã verified. Không trả authenticated 200 hoặc tự `active=false`. Với application-specific error translation có thể dùng safe 503/429 theo profile/admission policy; không mặc định Spring sẽ chọn đúng mã đó nếu chỉ throw exception.

### 25.2. Per-AS bulkhead

Nếu hệ thống tin nhiều AS/issuers, một AS-B chậm không nên chiếm hết slots của AS-A. Dùng bounded per-trusted-AS resources và trusted tenant/issuer routing; không cho Client thêm AS endpoint tùy ý.

### 25.3. Queue length và timeouts

Một queue 10.000 chỗ có thể khiến hàng nghìn Servlet threads block quá lâu, tạo tail latency và memory pressure. Queue phải bounded và có **time budget**, reject sớm khi không có khả năng hoàn tất.

### 25.4. Fairness giữa Clients/tenants

Một hot Client không nên làm mọi Client khác không verify được. Có thể dùng per-client quotas/weighted fair scheduling theo **trusted authenticated/contextual identity**; không dựa hoàn toàn vào header giả mạo trước authentication. Admission theo IP ở gateway là guardrail chống spray, không thay chính sách OAuth.

## 26. Connection pool: số threads không đồng nghĩa số AS connections

Giả sử:

```text
Servlet worker threads:            200
AS HTTP max connections:            20
Max concurrent remote leaders:     100
Average AS attempt duration:        50 ms
```

Có thể có 80 leaders chờ connection pool ngay cả khi chỉ 20 active AS calls. Tăng max leaders từ 100 lên 200 không nhất thiết cải thiện throughput: nó có thể chỉ tăng queue và request timeout.

### 26.1. Đo pool wait riêng

Micrometer/HTTP client instrumentation nên phân biệt:
- `as_http_attempt_duration`.
- `as_pool_wait_duration`.
- `as_leaders_inflight`.
- `as_pool_pending` và `pool_in_use`.
- `verification_waiters`.
- `authn_end_to_end_duration`.

Một AS server handler p95 15 ms có thể đi kèm RS authn p99 500 ms do pool wait; không đổ lỗi sai.

### 26.2. Đừng khởi tạo HTTP client trên từng request

HTTP connection pooling, keep-alive, TLS session reuse và bounded timeouts cần một client được quản lý đúng lifecycle. New client/TLS handshake mỗi introspection tạo performance/capacity chi phí lớn.

### 26.3. HTTP/2 multiplexing không xóa mọi giới hạn

Một HTTP/2 connection có thể multiplex streams, nhưng vẫn có max concurrent streams, per-server rate limits, flow control và AS capacity. Không coi “HTTP/2” là phép thay thế bulkhead/backpressure.

## 27. Spring Security Resource Server: tích hợp đúng tầng

Cấu hình nền tảng (Spring Boot 3.x):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Một `SecurityFilterChain` Servlet:

```java
@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(
        HttpSecurity http
    ) throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s
                .sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(a -> a
                .requestMatchers(
                    HttpMethod.GET, "/api/documents/**"
                ).hasAuthority("SCOPE_documents:read")
                .requestMatchers(
                    HttpMethod.POST, "/api/documents"
                ).hasAuthority("SCOPE_documents:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Lưu ý:** Snippet rút gọn imports; Java production cần imports tương ứng và route/method tests. Tắt CSRF chỉ thích hợp cho API stateless dùng Bearer header, không tự áp dụng với browser cookie auth/BFF.

### 27.1. Không thay Bearer filter bằng custom permissive middleware

`BearerTokenAuthenticationFilter` và `OpaqueTokenAuthenticationProvider` đảm nhận authentication path. Tối ưu bằng decorator `OpaqueTokenIntrospector`/verification service để giữ filter/entry point semantics, không đọc header thủ công rồi `permitAll`.

### 27.2. Không thiếu Audience validator

Nhiều AS introspection responses có metadata `aud`/`scope`/`exp` tùy AS contract. Spring auto-config opaque resource server không tự kiểm tất cả custom audience/tenant constraints. Viết validation decorator và test actual bean.

### 27.3. Client credentials và AS HTTP client

Cấu hình RS introspection Client secret qua secret manager; không log key/token. Pool/timeout/retry config của HTTP client phụ thuộc Spring Security version và builder/RestOperations support; cần xác minh exact API.

## 28. Bean wiring: thứ tự validation và single-flight

Một Spring bean minh họa:

```java
@Configuration
class OpaqueVerificationConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
        TokenKeyFactory tokenKeyFactory
    ) {
        // Constructor/example valid for Spring Security versions
        // that expose NimbusOpaqueTokenIntrospector(String,String,String).
        OpaqueTokenIntrospector remote =
            new NimbusOpaqueTokenIntrospector(
                uri, clientId, clientSecret
            );

        OpaqueTokenIntrospector validated =
            raw -> validateForThisResource(
                remote.introspect(raw)
            );

        return new SingleFlightOpaqueTokenIntrospector(
            validated,
            tokenKeyFactory::fromToken,
            64,
            250
        );
    }

    private static OAuth2AuthenticatedPrincipal
        validateForThisResource(
            OAuth2AuthenticatedPrincipal p
        ) {
        // Actual implementation must enforce trusted issuer,
        // token kind, exact audience, exp/revoke version, etc.
        return p;
    }
}
```

**Bài học về decorator order:** AS remote call, strict metadata validation và resource-context checks phải hoàn thành trước khi future được publish cho waiters. `validateForThisResource` ở đây là **placeholder**, không phải security validator production. Nếu application thực có multi-resource verification context, cần key đầy đủ và per-request checks.

### 28.1. Custom bean và Boot auto-config

Khi application tự khai báo `OpaqueTokenIntrospector`, Boot auto-configuration có thể back off; bảo đảm bean wiring nhận đúng dependency trong `SecurityFilterChain`. Test raw Bearer gọi đúng bean, không chỉ `with(opaqueToken())`.

### 28.2. Cryptographic key configuration

`TokenKeyFactory` dùng server secret ≥256 bits, được bảo vệ và injected an toàn. Không tự sinh random secret mỗi lần HTTP request. Thay đổi secret giữa rollouts có thể mất shared cache hits; không ảnh hưởng tính hợp lệ token nếu verification vẫn kiểm AS, nhưng cần migration policy.

### 28.3. Caching tầng nào?

Nếu thêm cache, có thể bọc ngoài single-flight để request hit cache không vào map; bên trong leader vẫn cần validate before publish. Nhưng thứ tự còn phụ thuộc revocation and policy, tránh serving stale cache khi revoke tombstone đã biết.

### 28.4. Spring API version note

Một số `NimbusOpaqueTokenIntrospector` constructors hoặc HTTP client extension points có thể deprecated/thay đổi; xem Spring Security reference/Javadocs đúng version khi triển khai. **Không chạy Gradle/build trong STEP 4**, nên snippets mang tính minh họa.

## 29. Client-side fan-out: cùng access token không bắt buộc xin token mới

Một Browser SPA dùng access token T có thể thực hiện:

```javascript
const [profile, invoices, notifications] = await Promise.all([
  fetch("/api/profile", {
    headers: { Authorization: "Bearer " + token }
  }),
  fetch("/api/invoices", {
    headers: { Authorization: "Bearer " + token }
  }),
  fetch("/api/notifications", {
    headers: { Authorization: "Bearer " + token }
  })
]);
```

**Ví dụ không có error handling**; trong ứng dụng thật cần kiểm status, JSON parsing, cancellation, refresh/retry policy và không nhúng token vào URLs/logs. Một token được dùng nhiều requests là bình thường nếu AS/RS policy cho phép.

### 29.1. Khi T hết hạn, refresh storm

Nếu cả ba requests nhận `401 invalid_token`, Client không nên gọi token endpoint 3 lần song song bằng cùng refresh token rotated. Client-side single-flight refresh per session/grant và bounded one retry tránh refresh token reuse detection. Đó là bài toán **khác** single-flight introspection trong RS.

### 29.2. Không tự động retry POST khi không có idempotency

Request đầu có thể đã ghi dữ liệu nhưng response bị mất. Retry sau refresh cần idempotency/transaction design, không lấy `Idempotency-Key` làm authentication proof.

### 29.3. Chia batch requests thay vì fan-out?

Một backend-for-frontend có thể giảm HTTP requests từ Browser bằng aggregation, nhưng backend vẫn phải kiểm scope/audience/object authorization cho các dữ liệu được trả về. Batch endpoint dùng token T không tự cho phép mọi subresource.

## 30. Servlet blocking, async và reactive khác nhau thế nào?

### 30.1. Spring MVC + blocking introspector

`OpaqueTokenIntrospector.introspect(String)` là synchronous contract. Một leader block trong AS call; waiters dùng `future.get` cũng block request threads. Single-flight giảm **remote AS calls**, không nhất thiết giảm số threads occupied.

### 30.2. Servlet async request processing

Có thể dùng Servlet async primitives và nonblocking HTTP client để giảm thread occupancy trong thời gian chờ, nhưng cần tích hợp Spring Security context, cancellation, deadline, error translation và after-completion hooks đúng. Không gọi `@Async` rồi cho rằng tất cả tự nonblocking.

### 30.3. Spring WebFlux/ReactiveOpaqueTokenIntrospector

Reactive Resource Server có model khác, có thể dùng `Mono.cache`/in-flight sharing theo policy. **Không copy** Servlet `CompletableFuture.get` blocking vào Reactor event-loop; phải hiểu cancellation, replay of cached signals, bounded lifetime, context propagation và memory bounds.

### 30.4. Virtual threads

Java virtual threads có thể giảm chi phí thread blocking cho một số operations, nhưng không tăng AS capacity hay connection pool số lượng vô hạn. Một workload 100.000 unique tokens vẫn có thể làm AS quá tải; bulkhead và rate limits vẫn cần.

### 30.5. Không nhập nhằng timeout semantics

HTTP client connect/read timeout, waiter timeout, leader overall deadline và upstream Client timeout là các điểm khác nhau. Chúng phải phối hợp để không tạo orphan requests và không vượt security-relevant freshness budget.

## 31. Nhiều RS instances: local single-flight không tự trở thành distributed single-flight

Nếu có 20 RS pods, một token T được request đồng thời ở mỗi pod:

```text
pod-1: single-flight leader for T -> 1 AS call
pod-2: single-flight leader for T -> 1 AS call
...
pod-20: single-flight leader for T -> 1 AS call

Total AS calls for T ≈20, not 1.
```

Local single-flight chỉ gom **within JVM/pod**. Để giảm cross-pod duplicate work, có thể dùng L2 verified introspection cache, nhưng distributed locking để tạo đúng một call trên toàn cluster thường có chi phí/failure modes riêng.

### 31.1. Distributed cache + local single-flight

Pattern thường thực dụng:

```text
L1 memory verified cache
 -> L2 Redis verified cache
 -> per-JVM in-flight map
 -> bounded AS introspection
```

Nếu tất cả pods cùng L2 miss, vẫn có duplicate AS calls, nhưng mỗi pod bị giới hạn. Đánh đổi này có thể tốt hơn distributed lock phức tạp với stale-owner/fencing vấn đề.

### 31.2. Nếu dùng distributed lock

Phải có lease expiry, owner fencing, deadline, error handling khi lock holder chết và AS response stale. Một Redis `SET NX PX` đơn lẻ không bảo đảm revoke-atomic update; không dùng lock sở hữu hết TTL như chứng cứ token còn active.

### 31.3. Cross-region cache

Mỗi region có RTT, AS replica consistency và revocation lag khác nhau. Một snapshot active được phát ở region A không mặc nhiên có thể dùng ở B nếu issuer/audience/tenant context không tương thích hoặc revoke budget đã hết.

### 31.4. Disaster recovery

Khi L2 Redis/AS chính unavailable, fail closed nếu không có eligible verified snapshot; không tự lập distributed lock mới ở untrusted store hoặc tắt audience validation để tăng throughput.

## 32. DPoP/mTLS: token state được chia sẻ, sender proof không

Với sender-constrained access token, `active=true` từ introspection chỉ cho biết token state, **không tự chứng minh người gửi HTTP request hiện tại sở hữu key/certificate**.

### 32.1. DPoP (RFC 9449)

Một request DPoP có proof JWT riêng với `htm`, `htu`, `iat`, `jti`, `ath` và key binding. `jti` proof replay protection phải kiểm theo request/profile.

**Có thể** chia sẻ token introspection state cho T trong context cho phép; **không** chia sẻ một Boolean `dpop_proof_valid=true` giữa request A/B khác `jti`, method hoặc URL.

### 32.2. mTLS certificate-bound token (RFC 8705)

RS phải kiểm verified client certificate binding ở request hiện tại. Một token active theo AS nhưng certificate mismatch phải reject. Không tin `X-Client-Cert` do Internet Client tự điền; gateway phải strip/attest certificate context.

### 32.3. Performance trade-off

DPoP proof verification có CPU và replay-store overhead; sender proof cache nếu có cần per-proof semantics và nonce/jti validity, không coalesce như token-state introspection. Không bỏ sender proof để giảm p99.

### 32.4. Mixed Bearer và sender-bound clients

Giới hạn theo profile; không downgrade một DPoP-bound token về ordinary Bearer khi proof/header thiếu. Cần tests cho scheme mismatch và scope/audience.

## 33. Cross-tenant và multi-AS isolation khi request song song

Ví dụ token issued bởi AS-A với `tenant_id=alpha`, audience Documents, scope `documents:read`. Nhiều requests cùng token tới:

```http
GET /api/tenants/alpha/documents/1
Authorization: Bearer opq_SYNTHETIC_T
```

```http
GET /api/tenants/beta/documents/2
Authorization: Bearer opq_SYNTHETIC_T
```

Cả hai có thể **join cùng verified token introspection** nếu AS response không route-specific. Nhưng request Beta vẫn phải bị deny bởi tenant/ACL. Không lấy token-state active và kết luận `tenantAllowed=true` cho mọi resource.

### 33.1. Tách verification cache và authorization cache

Verification result là “T active và có trusted metadata”. Authorization decision là “request A được đọc object X hiện tại”. Nếu cache authorization, key cần subject/tenant/action/object/permission version và freshness phù hợp; thường nhạy cảm hơn cache token state.

### 33.2. Multi-AS routing

Không introspect T đồng thời trên nhiều AS ngẫu nhiên rồi chọn nơi trả `active=true` đầu tiên. Điều này có thể leak raw token và RS Client credentials, cũng như cho attacker token confusion. Routing dựa trên trusted configuration/issuance context.

### 33.3. Issuer-specific capacity

Một AS tenant group có thể bị quá tải; bounded per-AS pools/semaphores để không ảnh hưởng các AS khác. Chỉ tag metrics theo allowlisted AS alias, không raw issuer URI từ Client.

### 33.4. Membership changes

Nếu một user bị gỡ khỏi Beta trong khi token active, per-request membership check/epoch cần cập nhật theo policy; single-flight token verification không được cache một authorization decision cũ vô thời hạn.

## 34. Priority, fairness và starvation

Không phải mọi requests giống nhau:

- User-facing read có thể dùng verified short cache.
- Standard write yêu cầu scope và object policy.
- Admin role mutation có thể fresh-only.
- System health public không cần Bearer introspection.
- Token spray cần bị throttled trước khi chiếm tất cả AS slots.

### 34.1. Đừng ưu tiên theo header không trusted

Trước khi token được xác minh, `X-Client-Priority: admin` hoặc `X-Tenant: vip` từ Internet không phải chứng cứ. Có thể ưu tiên theo protected route tier kết hợp gateway policy/trusted identity sau verification.

### 34.2. Bounded queues giúp bảo vệ critical work

Nếu remote leader slots đầy do low-priority tasks, một request critical có thể cần reserved capacity/isolated pool. Nhưng giữ nguyên fresh-only security policy; không biến critical route thành cached-anything.

### 34.3. Starvation do hot token

Một token cực hot có thể tạo 10.000 waiters; dù một leader, waiting threads và HTTP responses vẫn có chi phí lớn. Giới hạn waiters, in-flight requests và upstream rate per route/client.

### 34.4. Cancellation fairness

Khi một waiter timeout, giải phóng tài nguyên ngay; không giữ một entry pending trong registry/metrics vô hạn. Nhưng cũng không hủy shared leader khi các waiters khác đang cần.

## 35. Performance metrics: phân biệt các populations

| Meter đề xuất | Population | Labels bounded |
|---|---|---|
| `oauth.opaque.authn.duration` | Mỗi protected HTTP request authn outcome | `path`, `result`, `route_tier`. |
| `oauth.opaque.verification.leaders` | Một unique verification leader được nhận | `as_alias`, `result`. |
| `oauth.opaque.verification.waiters` | Request join in-flight future | `as_alias`, `outcome`. |
| `oauth.opaque.verification.wait.duration` | Thời gian waiter chờ future | `result`. |
| `oauth.opaque.as.http.attempts` | Mỗi outbound HTTP introspection attempt | `as_alias`, `status_class`. |
| `oauth.opaque.as.attempt.duration` | Một AS HTTP attempt | `as_alias`, `outcome`. |
| `oauth.opaque.as.pool.wait.duration` | Một pool acquire operation | `as_alias`, `result`. |
| `oauth.opaque.inflight.leaders` | Số leaders hiện tại | `as_alias`. |
| `oauth.opaque.inflight.waiters` | Số waiters hiện tại | `as_alias`. |
| `oauth.opaque.cache.lookup.duration` | Mỗi L1/L2 lookup | `layer`, `result`. |
| `oauth.opaque.admission.rejections` | Request không có capacity verification | `stage`, `route_tier`. |

**Đây là schema application-defined**, không phải metrics có sẵn mặc định của Spring Security. Các counters/timers phải được record cả successful và failed outcomes, không ẩn AS timeout.

### 35.1. Logical leaders vs attempts

Một leader có thể có 2 retries → 3 AS attempts. Một waiter không tạo attempt. `attempts / leaders` phản ánh retry amplification, còn `attempts / incoming API requests` phản ánh AS load intensity sau cache/coalescing.

### 35.2. Route p99 và caching path p99

Nếu 99,5% requests cache-hit, overall p99 có thể bỏ qua remote tail do misses <1%. Hiển thị `path=remote` p95/p99 riêng, kèm volume và miss share.

### 35.3. Không average pod p99

Aggregate classic Prometheus histogram buckets trước khi dùng `histogram_quantile`. Percentiles không thể tính đúng bằng average các pod p99.

### 35.4. Privacy labels

Không metric-tag raw Bearer token, HMAC token fingerprint, subject, email, arbitrary tenant IDs hoặc request URI chứa resource IDs; dùng bounded `route_tier`, `as_alias`, `path` và `result` enums.

## 36. Prometheus/Micrometer: ví dụ metrics và PromQL

Spring Boot với Micrometer `Timer` có thể export Prometheus duration histogram (sau khi enable buckets):

```text
oauth_opaque_authn_duration_seconds_bucket{le="0.01",path="remote"} 128
oauth_opaque_authn_duration_seconds_bucket{le="0.05",path="remote"} 300
oauth_opaque_authn_duration_seconds_bucket{le="+Inf",path="remote"} 350
oauth_opaque_authn_duration_seconds_count{path="remote"} 350
oauth_opaque_authn_duration_seconds_sum{path="remote"} 11.4
```

Đây là **giá trị minh họa**; tên/tags thực phụ thuộc meter names và exporter config. Để tính p99 theo path:

```promql
histogram_quantile(
  0.99,
  sum by (le, path) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

Remote leader RPS:

```promql
sum(rate(oauth_opaque_verification_leaders_total[5m]))
```

AS attempts per remote leader:

```promql
sum(rate(oauth_opaque_as_http_attempts_total[5m]))
/
clamp_min(
  sum(rate(oauth_opaque_verification_leaders_total[5m])),
  1e-9
)
```

Waiters per leader:

```promql
sum(rate(oauth_opaque_verification_waiters_total[5m]))
/
clamp_min(
  sum(rate(oauth_opaque_verification_leaders_total[5m])),
  1e-9
)
```

### 36.1. `rate` trước `sum`

Prometheus counters reset per pod; `sum(rate(...))` giữ counter-reset semantics tốt hơn `rate(sum(...))`. Classic histogram `histogram_quantile` cần giữ `le` label.

### 36.2. Bucket 50ms và SLO

Nếu SLO 99% authn ≤50 ms, phải có bucket `le="0.05"` và tính good fraction từ bucket over count. Một p99 histogram nội suy chỉ là approximation, không thay exact threshold ratio.

### 36.3. No traffic/no data

Không coi `0 attempts` hoặc absent `_bucket` là hệ thống khỏe. Cần scrape-health, no-data alerts và traffic minimum gate, nhất là metric leaders/waiters có lúc bằng 0 là bình thường.

## 37. Load test cho parallel requests: cố định workload, không chỉ RPS

Một benchmark cần mô tả:

| Yếu tố | Câu hỏi phải trả lời |
|---|---|
| Access token cardinality | Bao nhiêu token unique trên mỗi 1.000 requests? |
| Reuse distribution | Một token hot có chiếm 80% traffic không? |
| Arrival pattern | Open-loop rate, bursts hay closed-loop virtual users? |
| Concurrent fan-out | Mỗi user action tạo bao nhiêu requests? |
| Token states | Active/inactive/expired/revoked tỷ lệ bao nhiêu? |
| AS behavior | p50/p99, 429/5xx/timeout, auth caller failures? |
| Cache state | Cold/warm, positive/negative hit rates, TTL? |
| Route tiers | Standard read, write, critical fresh-only? |
| Pool/bulkhead | Max leaders, HTTP connections/streams, queue deadlines? |
| Clusters | Một JVM, nhiều pods, multi-region? |
| Error handling | Fail closed, retry budget, no fabricated inactive? |
| Security | Exp/revoke/audience/scope/sender constraints enforced? |

### 37.1. Đừng benchmark chỉ với một token hot

Single-flight có thể cho AS calls ~1 khi 10.000 requests cùng token, nhưng hệ thống thật có hàng nghìn unique tokens. Phải benchmark cả uniform-unique, skewed/Zipf-like và mixed token distributions.

### 37.2. Không bỏ failed requests khỏi thống kê latency

AS timeout 500 ms phải được record ở logical duration outcome; nếu chỉ đo completed successes, p99 có thể giảm giả tạo khi system overloaded.

### 37.3. Coordinated omission

Closed-loop load generator gửi request kế tiếp chỉ khi request trước complete có thể giảm actual arrival rate lúc server chậm, che queueing tail. Với workload arrivals độc lập, dùng open-loop scheduled arrivals và đo generator lag/rejections.

### 37.4. Benchmark trước/sau phải giữ security tương đương

Một cấu hình nhanh hơn vì bypass audience/expiry/revocation checks không phải optimization hợp lệ. Dùng synthetic revoke/wrong-audience probes trong cùng performance test suite.

## 38. Một mô hình định lượng đơn giản cho single-flight

Giả sử trong cửa sổ 40 ms có `N` requests cho cùng token T, cache miss, và không có request nào rời đi trước leader complete:

- Không single-flight: tối đa khoảng `N` remote introspection logical calls.
- Có per-JVM single-flight: lý tưởng 1 remote logical call + `N−1` waiters.
- Nếu có `K` independent RS pods không shared in-flight: lý tưởng tối đa `K` remote calls cùng T khi mỗi pod có request đồng thời.
- Nếu mỗi leader có `R` retries, outbound AS attempts có thể tới `K×(R+1)`.

Đây là mô hình **upper/lower bounds lý tưởng**, không bảo đảm số thực vì timing, cache, AS errors, waiting deadlines, load distribution và requests ngoài window.

### 38.1. Remote cost reduction

Nếu `N=100` cùng một pod, coalescing ratio 100:1 là rất tốt cho AS. Nhưng RS vẫn cần authenticate/authorize **100 HTTP requests**, mỗi request có memory/CPU/threads/network overhead.

### 38.2. Không đồng nhất “leader=1” với “waiter latency=0”

Các waiters vẫn chờ leader ~40 ms; single-flight giảm AS load, có thể giảm tail gián tiếp do tránh overload, nhưng không nhất thiết làm một cache-miss request đầu tiên nhanh hơn.

### 38.3. Hệ quả capacity

Giảm 100 AS calls thành 1 có thể giảm AS saturation và p99 chung cho cluster. Tuy nhiên nếu tất cả token unique, leader cap/circuit breaker quyết định throughput; single-flight không phải magic scaling.

## 39. Đánh giá optimization bằng hai trục

| Thay đổi | Hiệu năng có thể cải thiện | Rủi ro cần kiểm |
|---|---|---|
| Thêm per-JVM single-flight | Giảm duplicate concurrent AS calls | Future leaks, cancellation, cross-context key. |
| Thêm L1 short cache | Giảm latency/calls cho hot token | Stale exp/revoke snapshot. |
| Thêm L2 distributed cache | Chia sẻ verified snapshots cross-pod | Consistency, HMAC keys, tenancy isolation, Redis outages. |
| Tăng HTTP pool size | Giảm pool wait nếu AS đủ capacity | AS overload, socket/memory exhaustion. |
| Tăng max leaders | Tăng concurrency unique token verifications | Queue/AS saturation. |
| Giảm timeout | Giảm fail-closed duration | Unavailable rate tăng, UX xấu. |
| Tăng retry count | Tăng success trong transient errors | Retry amplification, tail latency, AS overload. |
| Tăng cache TTL | Giảm p99 và AS work | Revocation freshness SLO vi phạm. |
| Thêm rate limiter | Ngăn token spray | Legitimate requests bị shed, fairness. |
| Chuyển blocking sang reactive | Giảm occupied request threads | Cancellation/lifetime bugs, không tăng AS capacity. |

### 39.1. Pareto frontier

Đánh giá các cấu hình theo `authn p99`, `AS HTTP attempts/request`, unavailable rate, memory/threads và **revocation effective delay**. Chỉ so sánh các cấu hình **đạt security constraints** rồi mới chọn performance trade-off.

### 39.2. Critical fresh-only route

Có thể p99 của admin critical cao hơn standard read do fresh AS checks. Không tự cho phép cached stale evidence để “đẹp dashboard”.

## 40. Test concurrency có tính xác định: barriers, fake AS và fake clock

Thay vì `Thread.sleep` rồi hy vọng hai threads overlap:

```text
1. Create CountDownLatch leaderEntered(1).
2. Create CountDownLatch releaseLeader(1).
3. Fake AS/delegate:
       leaderEntered.countDown()
       releaseLeader.await()
       return verified principal
4. Submit request A; wait until leaderEntered.
5. Submit requests B..Z with exactly same safe key.
6. Verify AS delegate still has only one active call.
7. releaseLeader.countDown()
8. Verify all requests complete with their own authz outcomes.
9. Verify inFlight map removes key and semaphore released.
```

### 40.1. Unit tests cho single-flight class

Có thể dùng `ExecutorService`/`CountDownLatch` với fake introspector; assert one leader call, no deadlock, no leaked future, waiters get same verified result/error. Không dùng production bearer tokens.

### 40.2. MockMvc raw header integration test

Gửi `Authorization: Bearer synthetic-token` qua full `SecurityFilterChain` với mocked `OpaqueTokenIntrospector`; nếu muốn test actual single-flight decorator, **đừng mock chính decorator**. Dùng fake underlying AS client/delegate và verify same-key fan-out. `with(opaqueToken())` inject principal và có thể bypass introspection; nó phù hợp authz tests, không chứng minh coalescing.

### 40.3. Multi-pod end-to-end test

Một JVM test không chứng minh Redis L2, cross-pod invalidation hay AS per-region capacity. Dùng synthetic tokens và traffic load qua ingress vào nhiều RS pods; verify AS attempts, critical fresh-only semantics, revocation SLO.

### 40.4. Test timeouts và interruptions

Block fake leader, cho waiter timeout, assert shared future vẫn tồn tại cho waiter khác, còn fail-closed request không tạo principal. Release leader rồi verify map cleanup.

## 41. Ma trận kiểm thử Parallel request: 100 tình huống

Ma trận là bộ yêu cầu kiểm thử gợi ý, không phải một script chạy tự động. Mỗi trường hợp nên xác định **trusted verification context**, số leaders/waiters, số AS HTTP attempts, public response, security outcome, cache state và side effects. Chia test layers: unit concurrency, Spring raw-Bearer integration, fake AS/Redis, load/chaos và multi-region E2E.

| # | Nhóm | Tình huống | Bất biến/kỳ vọng |
|---|---|---|---|
| 1 | Single-flight | 20 requests cùng T, cùng trusted context, cache miss. | Một leader, 19 waiters nếu overlap thực sự. |
| 2 | Single-flight | 20 requests dùng 20 tokens khác nhau. | Không nhập nhằng kết quả giữa keys. |
| 3 | Single-flight | Hai threads đồng thời `putIfAbsent`. | Một winner, loser release slot. |
| 4 | Single-flight | Leader hoàn tất trước khi waiter tìm future. | Future cleanup, next request có thể dùng cache/new call. |
| 5 | Single-flight | Leader ném `BadOpaqueTokenException`. | Waiters nhận inactive reject, không permit. |
| 6 | Single-flight | Leader AS timeout. | Waiters fail closed, không false inactive. |
| 7 | Single-flight | Leader bị RuntimeException. | Future exceptional, map/permit cleanup. |
| 8 | Single-flight | Leader bị Error/fatal exception. | Cleanup, không để future pending vô hạn. |
| 9 | Single-flight | Waiter timeout trước leader complete. | Waiter fail, không cancel shared future. |
| 10 | Single-flight | Waiter bị InterruptedException. | Restore interrupt flag, fail closed. |
| 11 | Single-flight | Một waiter gọi `cancel(true)` lên shared future. | Test phát hiện thiết kế sai; không được hủy leader chung. |
| 12 | Single-flight | Future hoàn tất, entry vẫn ở map. | Test phát hiện memory leak/stale outcome. |
| 13 | Single-flight | Conditional remove khác future identity. | Không xóa future mới cùng key. |
| 14 | Single-flight | Leader capacity cạn. | Bounded rejection, không tạo principal. |
| 15 | Single-flight | Key đã có future khi capacity cạn. | Vẫn có thể join existing key theo policy. |
| 16 | Single-flight | Capacity fail rồi future mới xuất hiện đúng race. | Conservative deny an toàn, no bypass. |
| 17 | Single-flight | 10.000 waiters cùng hot token. | Waiter/thread limits, no unbounded memory. |
| 18 | Single-flight | Principal mutable bị thay trong request A. | B không bị đổi authorities/tenant. |
| 19 | Single-flight | AS response active=true nhưng validation chưa xong. | Không publish principal sớm. |
| 20 | Single-flight | Two trust contexts share same raw token string. | No cross-context coalescing. |
| 21 | Key | Raw token được dùng làm `Map` key. | Privacy regression detected. |
| 22 | Key | `String.hashCode()` collisions. | Không dùng làm security identity. |
| 23 | Key | HMAC-SHA256 secret protected. | Stable key/namespace theo policy. |
| 24 | Key | HMAC output bị đưa vào metric label. | Cardinality/privacy test rejects. |
| 25 | Key | Issuer AS-A vs AS-B. | Two separate verification namespaces. |
| 26 | Key | Billing audience vs Documents audience. | Không dùng future khác aud. |
| 27 | Key | RS introspection caller profile khác nhau. | Không trộn metadata/permissions. |
| 28 | Key | Client tự gửi `X-Issuer: attacker`. | Không route token tới attacker AS. |
| 29 | Key | AS response tùy tenant introspection context. | Key chứa trusted tenant/AS context. |
| 30 | Key | Security policy version được bump. | Old context snapshot không silently reused. |
| 31 | Cache | L1 positive hit. | Không tạo remote leader nếu eligible. |
| 32 | Cache | L2 positive hit. | Dùng đúng fixed deadline, scope/aud validation. |
| 33 | Cache | L1/L2 miss cùng T. | Coalescing path được gọi. |
| 34 | Cache | Negative confirmed inactive hit. | 401, không authenticated principal. |
| 35 | Cache | AS HTTP 401 caller bị negative-cache. | Regression detects invalid classification. |
| 36 | Cache | AS HTTP 429/5xx bị negative-cache. | Must fail test. |
| 37 | Cache | AS 200 `active=false` sau cached active. | Invalidate/tombstone, deny. |
| 38 | Cache | `now == exp`. | Reject even if cache entry exists. |
| 39 | Cache | `now == cacheNotAfter`. | Snapshot không eligible. |
| 40 | Cache | L2→L1 promotion kéo dài TTL. | Deadline invariant test fails. |
| 41 | Cache | Old active write arrives after revoke. | Fencing/tombstone blocks resurrection. |
| 42 | Cache | Cache snapshot thiếu required aud metadata. | Do not allow by default. |
| 43 | Cache | Cache positive under wrong issuer. | Reject; trust partition. |
| 44 | Cache | Redis unavailable, L1 cache miss. | Fail closed or approved policy, no fake active. |
| 45 | Cache | Random token spray fills negative cache. | Bounded admission/TTL/eviction. |
| 46 | AS | HTTP 200 active=true. | Strict metadata validation before share. |
| 47 | AS | HTTP 200 active=false. | Confirmed inactive, no retry for active. |
| 48 | AS | HTTP 401 RS Client secret wrong. | Dependency/config failure, not token revoked. |
| 49 | AS | HTTP 403 RS caller unauthorized. | Fail closed, no negative token cache. |
| 50 | AS | HTTP 429 with `Retry-After`. | Deadline-aware backoff/retry cap. |
| 51 | AS | HTTP 503 transient error. | Bounded retry, no fail-open. |
| 52 | AS | Connect timeout. | Leader deadline respected and map cleaned. |
| 53 | AS | Read timeout. | Elapsed recorded, no ghost leader. |
| 54 | AS | TLS cert hostname mismatch. | No trust-all/fallback to untrusted. |
| 55 | AS | HTTP 307 redirect to attacker. | No token/secret forwarded. |
| 56 | AS | Malformed `active:"true"` string. | Protocol failure, not Boolean coercion. |
| 57 | AS | Oversized introspection JSON. | Size limits, no memory exhaustion. |
| 58 | AS | 2 HTTP attempts for one leader. | Attempts counter=2, leader=1. |
| 59 | AS | Retry backoff beyond overall deadline. | Fail at bounded deadline. |
| 60 | AS | Two AS aliases, one is slow. | Bulkhead isolates healthy AS. |
| 61 | Security | Token active, wrong audience. | 401 invalid credential for resource. |
| 62 | Security | Token active, wrong issuer. | Reject trust boundary mismatch. |
| 63 | Security | Refresh token submitted to RS. | Reject token-kind substitution. |
| 64 | Security | Token active, scope read but route write. | 403 insufficient_scope, no mutation. |
| 65 | Security | Token Alpha requests Beta document. | Tenant/object authorization denies. |
| 66 | Security | Token authorized for A but not B. | Shared token verify, independent policy decisions. |
| 67 | Security | DPoP-bound token missing proof. | Deny despite shared active token state. |
| 68 | Security | DPoP proof `jti` replay. | Reject proof, no global false revoke. |
| 69 | Security | mTLS-bound token cert mismatch. | Deny, no ordinary Bearer downgrade. |
| 70 | Security | Critical fresh-only route shares stale cache result. | Regression/security gate fails. |
| 71 | Security | AS unavailable, no verified snapshot. | Fail closed, no principal. |
| 72 | Security | Waiter result arrives after `exp`. | Deny at authorization boundary. |
| 73 | Security | Revocation commit before leader complete. | No stale active publish. |
| 74 | Security | User membership revoked during wait. | Current tenant policy denies. |
| 75 | Security | Client spoofs priority header. | Does not get privileged verification. |
| 76 | Capacity | 200 Servlet threads, AS pool 20. | Pool wait measured, bounded queue. |
| 77 | Capacity | 100 unique tokens burst, max leaders 64. | Leader count ≤64, other requests bounded deny/wait. |
| 78 | Capacity | One hot token with 1.000 waiters. | AS calls low, request threads still bounded. |
| 79 | Capacity | Pool saturation causes p99 1s. | Queue vs AS handler isolated in metrics. |
| 80 | Capacity | AS circuit breaker OPEN. | Fast fail closed, availability metric red. |
| 81 | Capacity | L1 cache cold after rolling deploy. | AS attempts spike measured; no revoke relaxation. |
| 82 | Capacity | AS handles only 100 RPS, Client sends 1.000 RPS. | Backpressure protects AS, no infinite queue. |
| 83 | Capacity | Unique invalid token flood. | Rate limit, bounded map, no raw-token logs. |
| 84 | Capacity | Multi-pod same token burst. | Per-pod leaders documented, not falsely global. |
| 85 | Capacity | L2 distributed cache stale after revoke. | Invalidation/expiry prevents unsafe accept. |
| 86 | Metrics | Leaders vs waiters mislabeled. | Correct populations and counters. |
| 87 | Metrics | HTTP attempts includes retries. | Attempts/leader identifies amplification. |
| 88 | Metrics | p99 averaged across pods. | Correct histogram aggregate with `le`. |
| 89 | Metrics | Timeout not recorded in Timer. | Detect missing slow samples. |
| 90 | Metrics | Raw token/tenant in time-series labels. | Privacy/cardinality regression. |
| 91 | Client | Parallel 401 triggers parallel refresh calls. | Single-flight refresh per grant. |
| 92 | Client | Refresh token rotation reuse. | Atomic update; avoid stale refresh replay. |
| 93 | Client | Retry POST after lost response. | No duplicate without idempotency design. |
| 94 | Client | Client cancels one of 3 API requests. | No unnecessary shared leader cancellation. |
| 95 | Client | Client sends token in URL query. | Refuse unsafe transport per policy, prevent leaks. |
| 96 | Test | Test uses `with(opaqueToken())` only. | Cannot claim raw introspection exercised. |
| 97 | Test | Fake AS blocked by latch, 20 waiters. | Exactly expected coalescing, no deadlock. |
| 98 | Test | Warm cache benchmark vs cold baseline. | Comparison labeled/controlled. |
| 99 | E2E | Issue→verify→revoke→all pods deny. | Revoke SLO and no old active resurrection. |
| 100 | E2E | AS outage→recovery under burst. | No fail-open, no sticky false negative cache. |

### 41.1. Những assertions tối thiểu

- Số logical leaders và AS HTTP attempts đúng.
- Số waiters đúng theo actual overlap; tất cả kết thúc trước deadline hoặc fail closed.
- In-flight map sạch sau success, inactive, timeout, interruption và fatal failure.
- Không có token/secret/PII trong logs/metrics/cache keys.
- Mỗi HTTP request có scope/tenant/object/sender validation riêng, không có unauthorized side effect.
- Khi AS timeout không có principal; khi AS `active=false` không fallback cached active.
- Cache TTL, `exp` và revocation epoch/tombstone không bị phá.
- Độ trễ p95/p99, pool wait, capacity rejection và timeout rate được đo cùng traffic profile.

### 41.2. Không dùng `Thread.sleep` như chứng cứ concurrency

Để chắc chắn các requests overlap, dùng `CountDownLatch` hoặc barriers; chặn delegate cho tới khi waiters đã join (có thể dùng internal metrics/test hooks), sau đó release. Test sleeps có thể flaky do CI scheduling.

### 41.3. Assertions của test phải có cả correctness lẫn throughput

Một test `AS calls=1` có thể PASS dù authorization trả 200 cho token sai tenant. Tối ưu tốt phải vừa giảm remote calls, vừa giữ đầy đủ security policies và no side effects.

## 42. Case study A — Mở dashboard tạo 500 duplicate introspections

### 42.1. Bối cảnh

Một portal mở 25 widgets, mỗi widget gọi 2 APIs. Gateway định tuyến đồng thời 50 requests từ một session tới cùng RS pod. Mỗi request có opaque access token T và cache vừa expired.

```text
Without single-flight:
  50 cache misses
  50 AS HTTP introspections
  AS pool max connections = 10
  40 calls queue; authn p99 = 900ms
```

### 42.2. Cách tối ưu

- Cache lookup trước single-flight.
- Per-safe-key future leader; 49 waiters join.
- Bounded leader admission, pool/queue/deadlines.
- Strict token validation trước khi complete future.
- Per-request scope/tenant/object policy sau verification.
- Metrics tách leaders=1, waiters=49, AS attempts=1 và p99 waiters.

### 42.3. Kết quả phải kiểm thực tế

AS HTTP attempts có thể giảm đáng kể và pool wait giảm. **Nhưng** cả 50 HTTP requests vẫn cần được xử lý, mọi waiter có latency ~leader verification, và nếu AS inactive chúng phải 401, không trả 200.

### 42.4. Bài học

**Gộp remote verification là tiết kiệm công việc trùng, không phải gộp permissions hoặc responses của các HTTP requests.**

## 43. Case study B — Single-flight key chỉ dùng token prefix làm rò tenant

### 43.1. Bối cảnh

Developer đặt key:

```java
String key = rawToken.substring(0, 8);
```

Trong hệ thống nhiều AS/tenants, hai tokens khác nhau vô tình cùng prefix. Một operation active cho tenant Alpha bị chia sẻ với request của Beta, tạo principal sai.

### 43.2. Nguyên nhân

- Prefix không phải cryptographic identity.
- Raw token vẫn bị đưa vào memory key/logging contexts.
- Trust dimensions (issuer/audience/AS caller profile) không có trong key.
- Code dùng same principal mà không revalidate tenant/object policy.

### 43.3. Sửa

Dùng HMAC-SHA256(secret, full raw access token) với trusted verification context đầy đủ và collision-resistant serialization. Bảo vệ secret, không dùng digest làm public metric label. Test two tokens cùng prefix, two issuers và two audiences; assert không coalesce/cross-authorize.

### 43.4. Bài học

**Single-flight key chính là ranh giới bảo mật; một collision hay context-mix có thể nghiêm trọng hơn vài AS calls thừa.**

## 44. Case study C — Future AS timeout nằm mãi trong map

### 44.1. Bối cảnh

Một custom introspector:

```java
inFlight.computeIfAbsent(key, k ->
    CompletableFuture.supplyAsync(
        () -> delegate.introspect(token)
    )
);
```

Không có cleanup sau success/failure, không leader timeout, dùng common pool không có bulkhead. AS outage khiến futures hoàn tất lỗi hoặc treo; sau recovery, mọi request cùng token vẫn join failed/pending future cũ.

### 44.2. Tác động

App nhớ trạng thái lỗi không có AS evidence, gây persistent unavailable; in-flight map không giới hạn theo token cardinality → memory pressure và có thể OOM.

### 44.3. Sửa

- Map chỉ chứa in-flight operations.
- Remove conditional `remove(key, future)` trong cleanup.
- Bounded leader count, AS client timeouts và waiters deadlines.
- Không dùng unbounded `supplyAsync` trên shared executor cho blocking IO.
- Test AS timeout → cleanup → AS recovery cho cùng T.
- Không negative-cache transport failure như token revoked.

### 44.4. Bài học

**Một future không được trở thành cache vô hạn cho AS errors hoặc deadlock.**

## 45. Case study D — Leader active cũ ghi đè revoked tombstone

### 45.1. Bối cảnh

A bắt đầu introspect T trước khi AS commit revoke. B ở một RS khác nhận invalidation và ghi tombstone. A trả active=true trễ, ghi positive cache mới mà không check version.

### 45.2. Tác động

Token revoked có thể được sử dụng thêm, vi phạm revocation freshness SLO. Dashboard p99 và cache hit ratio đẹp nhưng security correctness hỏng.

### 45.3. Sửa

- Versioned active snapshots và trusted revoke epoch/tombstone.
- Atomic compare-and-set/fencing ngăn stale writers.
- Recheck known revoke trước khi complete future và trước request authorization theo policy.
- Clamp exp/TTL vào revocation budget.
- E2E synthetic revoke probes mọi RS, gồm cross-region.

### 45.4. Bài học

**Concurrency correctness không chỉ là “không bị duplicate calls”; nó phải ngăn quyền truy cập cũ hồi sinh sau revoke.**

## 46. Case study E — Chỉ tăng HTTP pool làm AS overload

### 46.1. Bối cảnh

AS p99 tăng, đội vận hành thấy 1.000 Servlet threads đợi pool 20 connections. Họ tăng pool lên 1.000 connections và max leaders lên 2.000, không rate limit/bulkhead.

### 46.2. Tác động

Queue ở RS giảm tạm thời nhưng AS bắt đầu nhận stampede, HTTP 429/503 tăng, retries khuếch đại tải, connection/memory resources quá cao. p99 user không cải thiện bền vững.

### 46.3. Sửa

- Đo AS capacity, pool wait, remote attempt p99 và leaders.
- Per-token single-flight, verified cache và bounded leader admission.
- Connection pool phù hợp AS concurrency, backpressure và overall deadlines.
- Retry budgets có jitter, không retry confirmed inactive.
- Load test mixed hot/unique tokens thay vì chỉ hot token.
- Không làm token validation fail-open trong outage.

### 46.4. Bài học

**Tăng concurrency vượt capacity downstream có thể làm hệ thống chậm hơn và thiếu ổn định hơn.**

## 47. Case study F — Một waiter cancel làm 99 requests thất bại

### 47.1. Bối cảnh

100 requests cùng T join một `CompletableFuture`. Request A đóng kết nối; cancellation handler của A gọi `sharedFuture.cancel(true)`. Cả 99 waiters khác nhận cancellation dù leader AS vẫn có thể trả active=true.

### 47.2. Nguyên nhân

Request A không sở hữu shared verification future. Cancellations của một waiter được lan ra toàn bộ group.

### 47.3. Sửa

- Future ownership chỉ ở leader/verification coordinator.
- Waiters dùng own wait deadline, không cancel shared future.
- Leader cancellation policy cần biết số waiters/need for result và tránh inconsistent ownership.
- Test một waiter timeout/cancel, những waiters khác vẫn nhận verified outcome.
- Dọn metrics/in-flight waiter counts kể cả cancellation.

### 47.4. Bài học

**Shared verification work phải có lifecycle độc lập với một HTTP Client cụ thể.**

## 48. Case study G — Parallel refresh token rotation reuse ở Client

### 48.1. Bối cảnh

Trang SPA gọi 20 APIs song song với expired access token. Mỗi API nhận `401 invalid_token` và HTTP interceptor đều gọi AS token endpoint với cùng refresh token family. AS sử dụng refresh token rotation; một số calls dùng old refresh token đã bị rotate.

### 48.2. Tác động

AS có thể phát hiện reuse/replay theo policy, invalidate refresh family, buộc login lại; Client báo “session expired” trong khi nguyên nhân là refresh storm. RS introspection single-flight **không** sửa vấn đề này vì lỗi xảy ra ở Client token refresh.

### 48.3. Sửa

- Client-side per-session/grant **single-flight refresh**.
- Atomic update new access/refresh token pair và giới hạn one retry.
- Không chia sẻ refresh token giữa multiple insecure origins.
- Không retry business POST không idempotent chỉ vì token refresh.
- Test 20 parallel 401 nhưng AS refresh request count chỉ 1.

### 48.4. Bài học

**Client refresh coalescing và RS introspection coalescing là hai biện pháp riêng, cùng cần thiết cho parallel request.**

## 49. Case study H — Token active được share nhưng DPoP proof bị bỏ

### 49.1. Bối cảnh

AS phát DPoP-bound token. RS developer cache một Boolean `authenticated=true` sau introspection `active=true` rồi dùng kết quả cho mọi request cùng token, không kiểm proof JWT mới.

### 49.2. Rủi ro

Attacker giữ được raw access token nhưng không có DPoP key vẫn có thể gửi request và được RS cho phép, khiến sender constraint vô hiệu.

### 49.3. Sửa

- Shared future chỉ chứa verified token-state metadata/context.
- DPoP proof `htm/htu/iat/jti/ath`, nonce và signature kiểm theo **mỗi HTTP request**.
- `cnf` key thumbprint binding phải match proof key.
- mTLS token binding cũng kiểm từng request qua verified TLS/cert context.
- Test missing/wrong/replayed proofs trong requests cùng token có single-flight.

### 49.4. Bài học

**Single-flight không cấp phép bypass proof-of-possession, audience, scope, tenant hoặc object-level authorization.**

## 50. Runbook khi parallel introspection làm RS/AS quá tải

### Bước 1 — Xác định population bị ảnh hưởng

Xem protected API RPS, authn p50/p95/p99, remote leaders/s, waiters/s, AS HTTP attempts/s và unavailable rate. Phân biệt user-facing requests, remote logical operations và individual AS HTTP attempts.

### Bước 2 — Kiểm Bearer token distribution

Có một hot token tạo 10.000 concurrent requests hay 10.000 unique tokens từ nhiều Clients? Dùng aggregate cardinality estimates/privacy-safe counters, **không** in raw token/hashes vào logs hoặc metrics labels.

### Bước 3 — Xác minh `single-flight` có chạy

Xem ratio waiters/leaders và AS calls per leader; nếu cùng-token burst nhưng AS calls vẫn tương đương incoming RPS, xem key derivation/context, cache miss race, bean wiring và hidden retries.

### Bước 4 — Kiểm cache eligibility

L1/L2 hit ratio, cache misses, fixed TTL, `exp`, tombstones, invalidation lag và negative-cache entries. Không tăng TTL vượt revocation SLO chỉ để giảm calls.

### Bước 5 — Tách pool waiting khỏi AS server duration

Kiểm HTTP pool pending/in-use, acquire p95/p99, connection errors, TLS/DNS handshake, AS server handler latency. Pool wait lớn không đồng nghĩa AS application handler chậm.

### Bước 6 — Đo unique leaders và bulkhead saturation

Nếu maxLeaders=64 và 64 slots bận, admission rejects tăng là expected overload defense. Xem số waiters, queue depth và kết quả fail-closed; không tăng max không kiểm AS capacity.

### Bước 7 — Kiểm outbound attempts và retries

Một leader có bao nhiêu retries, backoff, timeout? AS 429/503 có đang kích hoạt retry storm không? Cài overall deadline và jitter; không retry `active=false` hoặc AS HTTP 401 caller config.

### Bước 8 — Xem AS caller credentials/trust errors

AS HTTP 401 trên introspection có thể do RS Client secret rotation, không phải user access token invalid. TLS mismatch là trust failure; không disable certificate verification hoặc gọi AS URL từ Client.

### Bước 9 — Kiểm Servlet thread starvation

Nếu nhiều waiters block `CompletableFuture.get`, threads có thể cạn dù AS calls ít. Giới hạn in-flight waiters, request admission và per-request deadlines; cân nhắc architecture async/reactive chỉ khi có implementation/test phù hợp.

### Bước 10 — Kiểm timeouts và cleanup

Chạy/sờ trace có waiters timeout, leader cancellation và failed futures; đảm bảo semaphore permits được release, map entries removed, timers/gauges decremented kể cả exceptions. Không giữ failed future vô thời hạn.

### Bước 11 — Đánh giá attacker token spray

Nhiều random strings có thể làm unique key cardinality tăng và single-flight không giúp. Rate limit, header limits, reject malformed Bearer trước AS, bounded negative cache và AS capacity budget.

### Bước 12 — Kiểm security isolation

Một future có vô tình phục vụ hai AS/issuers/audiences/tenant context khác nhau? HMAC namespace, trusted routing và metadata validation phải đúng. Test wrong-audience/wrong-tenant không thành 200.

### Bước 13 — Kiểm sender proof

DPoP/mTLS-bound tokens vẫn phải kiểm proof/certificate ở từng request. Nếu sau tối ưu token-state cache mà DPoP proof disabled, rollback ngay.

### Bước 14 — Kiểm revoke/expiry race

Probe token revoked trước khi in-flight AS response active cũ về; verify tombstone/version fencing. Dùng fake Clock kiểm waiter completion sau token `exp`. Unauthorized acceptance là security incident, ưu tiên cao hơn p99.

### Bước 15 — Mitigate có giới hạn

Có thể giảm retries, tighten deadlines, thêm single-flight, cache đúng contract, pool connection reuse, backpressure, AS capacity, staged rollout. Không đổi `anyRequest().permitAll()`, bỏ scope/audience hoặc kéo dài TTL trái security policy.

### Bước 16 — Xác minh trước/sau bằng cùng workload

Benchmark mixed hot/unique token distributions, same route tiers, same request rate, AS latency/error profiles, cold/warm caches. So sánh p99, AS calls, queue, timeout/503, memory và revocation SLO.

### Bước 17 — Kiểm recovery

Khi AS trở lại, các same-token requests phải verify lại; không dính failed future hoặc negative cache do AS 401/timeout. Recovery không được tạo AS reconnection stampede.

### Bước 18 — Postmortem

Ghi nguyên nhân từ evidence, số user-actions/regions bị ảnh hưởng, security correctness, leader/waiter counts, actual HTTP attempts, error semantics, cache TTL, fix/tests và owner. Chuyển những race đã thấy thành deterministic concurrency tests.

## 51. Checklist thiết kế và review Parallel request

### 51.1. Đúng ranh giới security

1. Đã xác định rõ verification context cho mỗi opaque token?
2. Single-flight không trộn trusted AS/issuer namespaces?
3. Key không trộn audience hoặc RS caller profile khác nhau?
4. Key dùng server-keyed HMAC, không dùng raw token/substring/`hashCode()`?
5. HMAC secret được quản lý và rotate an toàn?
6. Không lấy AS introspection URL từ untrusted Client input?
7. Không chia sẻ business authorization decisions giữa requests trùng token?
8. Mỗi route vẫn kiểm exact required scopes?
9. Mỗi request vẫn kiểm tenant membership/object ACL?
10. Wrong audience/issuer/type vẫn reject dù AS `active=true`?
11. Token `exp` được kiểm tại completion/use boundary?
12. Known revoked tombstone thắng active snapshot?
13. In-flight active response cũ có thể bị fencing/reject?
14. DPoP proof/mTLS certificate được kiểm per request?
15. Critical fresh-only policy không bị cache/join stale result bypass?

### 51.2. Concurrency primitives và lifecycle

16. `putIfAbsent`/future owner logic có một leader cho cùng safe key?
17. Không blocking AS call trong `computeIfAbsent` mapping function?
18. Losing threads release temporary leader permits?
19. Map conditional remove dùng `remove(key, expectedFuture)`?
20. Mỗi future hoàn tất success/exception đúng một lần?
21. Failure/timeout/interruption luôn cleanup map/semaphore?
22. Waiter timeout không cancel shared future của các waiters khác?
23. Leader có actual remote HTTP timeout/overall deadline riêng?
24. Không có indefinite futures sau AS outage?
25. Shared principal/metadata được coi immutable, không mutate giữa requests?
26. Có concurrency tests với barriers, không dựa solely `sleep`?
27. Có bounded max in-flight unique leaders?
28. Có bounded waiters/threads/requests và queue deadline?
29. Có backpressure/load shedding khi AS capacity hết?
30. Có fair isolation per trusted AS/resource tier?

### 51.3. HTTP introspection, cache và resilience

31. AS `HTTP 200 {"active":false}` được reject đúng?
32. AS HTTP 401 caller error không bị coi là token revoked?
33. AS HTTP 429/5xx/timeout không ghi negative inactive cache?
34. AS malformed JSON không bị coerce `active=true`?
35. AS response được strict-validate trước khi publish to future?
36. Positive cache có immutable `cacheNotAfter`?
37. L1/L2 promotion không extend token validity?
38. Cache TTL kẹp token exp/revoke budget?
39. Negative cache chỉ lưu trusted confirmed inactive, TTL/size bounded?
40. AS HTTP client pool/retries/deadlines được cấu hình và đo?
41. AS 429/Retry-After không tạo retry storm?
42. No fallback tới untrusted AS/HTTP redirect?
43. Distributed cache có issuer/audience/tenant isolation?
44. Cross-region invalidate/revoke SLO được test?
45. AS outage cache miss phải fail closed?

### 51.4. Đo lường, test và vận hành

46. Metrics phân biệt protected requests, leaders, waiters, attempts?
47. Có đo L1/L2 hit/miss, negative hits, single-flight wait duration?
48. Có đo AS pool acquire wait riêng nếu có thể?
49. Có đo logical authn p95/p99 cả failures/timeouts?
50. Không average pod p99 sai; dùng histogram buckets?
51. Không tag raw Bearer/HMAC digest/user/tenant arbitrary vào metrics?
52. Test hot-token burst có chứng minh AS call reduction?
53. Test unique-token burst có chứng minh bounded memory/AS admission?
54. Test waiter timeout/leader failure cleanup không leak?
55. Test AS 401/429/5xx, malformed và TLS trust errors?
56. Test expiry/revocation race trong in-flight completion?
57. Test mixed scope/tenant routes với cùng active token?
58. Test DPoP/mTLS sender proof dưới parallel requests?
59. Có multi-pod/revocation E2E và open-loop load tests?
60. Rollout/rollback gates bao gồm latency, availability **và security correctness**?

### 51.5. Tiêu chí PASS

Một optimization được xem là PASS khi:
- **Có bằng chứng performance:** cùng workload, p95/p99/AS calls/queue/memory cải thiện hoặc đạt target.
- **Có bằng chứng concurrency:** đúng số leaders/waiters, no deadlock/future leak, bounded admission và deadline.
- **Có bằng chứng security:** không accept inactive/expired/revoked/wrong-audience token, không bỏ scope/tenant/object/sender proof, AS outage fail closed.
- **Có bằng chứng privacy:** không log raw access token, client secret hoặc stable token key trên telemetry public.

## 52. Câu hỏi tự kiểm tra và đáp án

**1. Vì sao một trang web có thể gây 50 AS introspections cho một token?**  
Vì nhiều HTTP requests đến song song trước khi cache có verified entry; nếu không có single-flight, mỗi cache miss có thể khởi tạo AS call riêng.

**2. Single-flight và positive cache khác nhau ở đâu?**  
Single-flight chia sẻ **in-flight verification work** trong một khoảng ngắn; positive cache chia sẻ **verified completed state** tới fixed deadline. Một cái không tự thay cái kia.

**3. Một token được dùng lặp lại có tự là replay attack không?**  
Không. Bearer access token thường dùng nhiều requests; DPoP proof `jti` replay và refresh token rotation reuse là vấn đề riêng.

**4. Có thể dùng raw token string làm key trong `ConcurrentHashMap` không?**  
Không nên; raw bearer credential là secret có nguy cơ lộ qua debug/log/dumps. Dùng keyed HMAC và trusted context.

**5. Java `String.hashCode()` có đủ làm verification identity không?**  
Không, dễ collision và không bảo mật.

**6. Vì sao single-flight key cần audience/issuer/AS caller context?**  
Để không chia sẻ metadata/permission cho những trust contexts khác nhau.

**7. Token cùng AS và cùng aud nhưng request READ/WRITE có thể join không?**  
Nếu AS verification result độc lập route/action, có thể join token verification; sau đó từng request phải kiểm scope riêng. Nếu AS introspection response tùy input/action, key phải phân biệt context.

**8. Single-flight có làm AS HTTP pool capacity vô hạn không?**  
Không. Nó giảm duplicate same-key calls; unique tokens vẫn cần global/per-AS bulkhead và rate limit.

**9. Vì sao không đặt blocking HTTP introspection trong `computeIfAbsent`?**  
Mapping function không phù hợp công việc blocking dài, có thể giữ synchronization và phức tạp concurrency; nên publish future bằng atomic `putIfAbsent` rồi chạy AS bên ngoài.

**10. Hai threads cùng `putIfAbsent`, ai được phép gọi AS?**  
Chỉ winner là leader; loser release slot và join existing future.

**11. Tại sao `remove(key, expectedFuture)` tốt hơn `remove(key)`?**  
Nó không vô tình xóa future mới được đặt cho cùng key trong một race.

**12. Nếu AS timeout, có thể trả `active=false` cho waiters không?**  
Không. Timeout là unavailable, chưa có token-state result; phải fail closed và không negative-cache như inactive.

**13. Nếu AS HTTP 200 `{"active":false}` thì sao?**  
Đó là confirmed inactive từ trusted introspection, RS phải reject credential, thường 401 `invalid_token` theo RFC 6750.

**14. AS HTTP 401 trên introspection có phải user token expired không?**  
Không. Có thể RS caller secret/permission sai. Không coi là token revoked.

**15. Vì sao waiter timeout không nên `cancel(true)` shared future?**  
Waiter không sở hữu work; hủy future có thể ảnh hưởng các requests khác cùng token.

**16. Waiter timeout có tự giới hạn thời gian leader AS call không?**  
Không. Leader cần HTTP connect/read/overall deadline độc lập.

**17. Single-flight có ngăn 100.000 unique-token spray không?**  
Không hiệu quả khi mỗi token unique; cần bounded leaders, AS concurrency, rate limit, admission và negative-cache capacity.

**18. Có thể tăng pool từ 20 lên 2.000 để giải quyết 429 không?**  
Không mặc định. Nó có thể khuếch đại AS overload; phải xem AS capacity, queue, retries và bounded concurrency.

**19. Cache hit có thể bỏ `exp`/revoke checks không?**  
Không. Snapshot phải eligible theo absolute deadline, exp, revocation/tombstones và trust policy.

**20. Một AS active response cũ về sau revoke tombstone thì xử lý gì?**  
Dùng epoch/version fencing hoặc consistency policy tương đương, không cho stale active snapshot hồi sinh token.

**21. DPoP token active có cho mọi requests dùng cùng token mà không proof mới không?**  
Không. DPoP proof/`jti`/`ath`/method/URL kiểm theo request riêng; mTLS cũng gắn current certificate.

**22. Spring MVC waiter dùng `CompletableFuture.get` có chi phí gì?**  
Nó block Servlet worker thread; AS calls giảm nhưng có thể thread starvation. Bounded waiters/deadlines và architecture phù hợp vẫn cần.

**23. Virtual threads có giải quyết AS overload không?**  
Không. Chúng có thể giảm chi phí chờ thread, nhưng không thay AS capacity/connection pool/bulkhead.

**24. Một per-JVM single-flight có giảm mọi pod thành một AS call không?**  
Không. Mỗi pod có map riêng; cần L2 verified cache hoặc distributed coordination với rủi ro consistency riêng.

**25. Vì sao p99 authn có thể tăng khi AS handler p99 không đổi?**  
RS-side connection pool wait, cache contention, retries, DNS/TLS, queue và thread starvation có thể chiếm latency.

**26. Vì sao không average p99 của các pods?**  
Percentiles không aggregate bằng trung bình; nên gộp histogram buckets rồi tính quantile.

**27. Chỉ dùng `with(opaqueToken())` có test được remote single-flight không?**  
Không. Test helper inject authenticated principal, có thể bypass actual introspection. Cần raw Bearer filter/integration test với actual single-flight decorator và fake AS.

**28. AS retries nên được giới hạn bằng gì?**  
Per-attempt timeout, overall deadline, bounded retry count/budget, backoff jitter, per-AS concurrency và AS Retry-After khi thích hợp.

**29. Cấu hình cache TTL giảm p99 nhưng vi phạm revoke SLO có được deploy không?**  
Không. Security correctness/freshness là gate; chọn trong các cấu hình đạt revoke budget.

**30. Nguyên tắc nền tảng của parallel opaque request là gì?**  
**Chỉ chia sẻ verified token work đúng trust context; mọi HTTP request vẫn tự chứng minh scope, audience, tenant, object và sender policy; mọi failure/timeout đều fail closed với tài nguyên bounded.**

## 53. Bài thực hành

### 53.1. Lab A — So sánh naive và single-flight

Tạo fake `OpaqueTokenIntrospector` chậm 100 ms, dùng barrier cho 20 threads cùng T. Trước single-flight kiểm AS delegate calls≈20; sau decorator kiểm leader calls=1, waiters=19 nếu requests overlap đúng.

**Đầu ra:** Benchmark đúng workload, no-token leakage, mọi requests có per-route authz checks.

### 53.2. Lab B — Key collision và trust context

Thử hai opaque tokens có cùng prefix, nhiều audience/issuers; với key `substring` test tạo collision nguy hiểm. Thay bằng HMAC+trusted namespace, assert không coalesce khác token/context.

**Đầu ra:** Unit tests chứng minh key partitioning và không raw token trong diagnostic strings.

### 53.3. Lab C — Waiter timeout và cancellation

Block leader bằng `CountDownLatch`, cho một waiter timeout 50 ms và một waiter khác chờ 250 ms; release leader sau 100 ms. Assert waiter đầu fail closed không cancel shared future, waiter sau nhận verified result.

**Đầu ra:** Concurrency test deterministic, no leaked futures/permits.

### 53.4. Lab D — AS 401 caller ≠ token inactive

Fake AS trả `HTTP 200 {"active":false}` cho T-invalid; với RS Client secret sai trả HTTP 401. Đo leaders/waiters/AS attempts, assert chỉ trusted inactive được negative-cache.

**Đầu ra:** HTTP contract test phân loại lỗi và client-facing challenge phù hợp.

### 53.5. Lab E — Bulkhead và unique token spray

Tạo 1.000 different synthetic tokens cùng lúc, max leaders 64. Assert in-flight leaders ≤64, rejected requests fail closed, AS pool không tạo 1.000 connections, memory bounded.

**Đầu ra:** Capacity test có counts/timers của admission reject và AS attempts.

### 53.6. Lab F — Connection pool wait

AS handler mock 20 ms nhưng HTTP pool chỉ 2 slots và 30 unique leaders. Đo AS handler duration, pool acquire wait và logical authn p99. Tăng pool có kiểm soát và quan sát queue vs AS 429.

**Đầu ra:** Phân tích có ranh giới đo, không đánh đồng AS latency với RS-side queue.

### 53.7. Lab G — TTL, expiry và completion race

Token `exp` tại T0+50 ms; leader returns `active=true` tại T0+60 ms sau khi waiter bắt đầu. Dùng fake Clock, assert không principal nếu `now>=exp`, không positive-cache token expired.

**Đầu ra:** Boundary tests cho request start, leader complete và cache reuse.

### 53.8. Lab H — Revocation tombstone fencing

In-flight AS response active version 11, commit revoke version 12, rồi active old response arrives. Test compare-and-set/tombstone blocks stale positive write và không complete waiter thành authenticated principal khi known revoke.

**Đầu ra:** Security regression test với deterministic event ordering.

### 53.9. Lab I — Multi-tenant authorization trên cùng token

Cùng T có scope `documents:read` tenant Alpha, 20 GET Alpha và 20 GET Beta song song. Cho phép coalesce token-state verification đúng context nhưng Alpha routes có thể 200, Beta phải deny; assert no unauthorized DB reads.

**Đầu ra:** Bằng chứng single-flight không cache route authorization.

### 53.10. Lab J — DPoP/mTLS under concurrent requests

Dùng sender-bound synthetic token; nhiều requests cùng token nhưng mỗi DPoP proof `jti` khác nhau. Inject missing/replayed proof vào một request, assert request đó bị deny dù AS token state shared active và requests khác hợp lệ.

**Đầu ra:** Tests tách token state và sender proof.

### 53.11. Lab K — Spring Security raw Bearer + concurrency

Dùng `@SpringBootTest`, `@AutoConfigureMockMvc`, actual single-flight bean và fake underlying introspector/AS. Gửi raw `Authorization: Bearer synthetic-token` qua filter chain từ nhiều threads; kiểm provider gọi decorator, AS leader count, 401/403 và cleanup.

**Đầu ra:** Không chỉ dùng `with(opaqueToken())`; kiểm đúng authentication filter path.

### 53.12. Lab L — Open-loop load + chaos game day

Mô phỏng 80% hot-token reuse, 20% unique tokens, AS p99 100 ms, 429 spikes và region failover. So sánh p99, AS attempts, waiters, bulkhead rejection, memory, revoke-to-last-RS-deny. Thực hiện runbook 18 bước.

**Đầu ra:** Báo cáo performance **cùng** security correctness/availability, rollback nếu stale token được chấp nhận.

## 54. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection `active`, AS metadata, caller authentication và caching considerations.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token, `WWW-Authenticate`, `invalid_token`/`insufficient_scope` semantics.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Clients, AS/RS, scope, grant và access token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation lifecycle và propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource constraints.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security, refresh rotation and token leakage.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens/client authentication.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): per-request sender proof, replay and binding.
- [Spring Security Reference — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector` và resource server config.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain`/`BearerTokenAuthenticationFilter`.
- [Spring Security Reference — Testing OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc `opaqueToken()` và giới hạn của mock principal.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer/Prometheus instrumentation.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): elapsed time sampling.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): p95/p99 distribution reporting.
- [Prometheus Documentation — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): correct cross-instance quantile aggregation.
- [OpenTelemetry Documentation — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): tracing spans và context propagation.
- [Java SE — ConcurrentHashMap API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic operations, concurrent map semantics.
- [Java SE — CompletableFuture API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): completion, cancellation, exception handling.
- [Java SE — Semaphore API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html): bounded admission và permits.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege/default deny và object authorization.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh logging bearer secrets/PII.

Các Java snippets là **mô hình minh họa**, chưa compile/chạy test trên repository này. Hiệu quả của single-flight/cache, constructor của introspector, Micrometer meters và deadline handling tùy Spring/AS/HTTP client version. Các giới hạn `maxLeaders=64`, timeout `250ms` và TTLs chỉ là thông số ví dụ, **không phải mức chuẩn RFC**. Trước production phải kiểm AS profile, trusted routing, authentication behavior, HMAC key lifecycle, revocation consistency, privacy, load capacity và security tests.

## 55. Kết luận: song song an toàn không chỉ là ít AS calls

Trong OAuth 2.0 opaque access token, **Parallel request** là bài toán hai chiều: tối ưu nhiều HTTP requests đồng thời và bảo đảm **mỗi request vẫn được xác minh, phân quyền đúng**.

1. **Phân biệt đúng hai loại công việc:** RS single-flight cho token introspection, Client single-flight cho refresh token rotation; đừng nhầm.
2. **Gom đúng trust context:** dùng per-token cryptographic HMAC key + trusted AS/issuer/audience/type/policy namespace; không dùng raw token/prefix/hashCode.
3. **Chia sẻ verified token state, không chia sẻ API quyền:** scope, audience, tenant/object authorization và DPoP/mTLS sender proof vẫn kiểm theo từng request.
4. **Bounded concurrency:** leader admission, AS pool/bulkhead, per-client rate limits, waiters deadlines và AS HTTP timeouts; single-flight không giải quyết unique-token spray.
5. **Race/cancellation safety:** `putIfAbsent` future ownership, cleanup `remove(key,future)`, release permits, không để một waiter cancel ảnh hưởng tất cả requests.
6. **Không hồi sinh token:** cache fixed deadlines ≤exp/revoke budget, tombstone/epoch fencing trước khi phát active result, fresh-only routes không dùng stale fallback.
7. **Giữ error semantics:** `active=false` ≠ AS HTTP 401 caller/429/5xx/timeout; không fabricate token state, fail closed khi không có verified evidence.
8. **Đo đúng performance:** incoming requests, leaders, waiters, attempts/retries, pool wait và p95/p99 theo path; không bỏ failed operations hoặc tính average pod p99.
9. **Kiểm bằng workload thực:** hot-token và unique-token bursts, multiple pods, cache cold starts, token spray, AS 429/timeout, open-loop load và revoke-to-deny SLO.

**Một hệ thống song song tốt không chỉ đưa 100 requests cùng token xuống còn một introspection call; nó còn bảo đảm cả 100 requests được phân quyền độc lập, đúng thời hạn và không thể sử dụng token đã hết hiệu lực hoặc bị thu hồi.**
