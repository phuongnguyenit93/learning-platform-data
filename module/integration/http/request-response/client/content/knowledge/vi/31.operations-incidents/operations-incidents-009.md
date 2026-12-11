# 401 lặp lại, token refresh đồng thời và sai thông tin xác thực

## 1. Vì sao HTTP 401 lặp lại là một sự cố vận hành nguy hiểm?

Trong chương **Vận hành và sự cố** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client phải gọi các dịch vụ bên ngoài bằng URI, method, headers và credentials chính xác; quản lý timeout, retry, connection và phản hồi mạng bất thường. Một lỗi xác thực nhỏ có thể biến thành sự cố diện rộng nếu client refresh token sai cách hoặc retry không có giới hạn.

Một triệu chứng thường thấy:

~~~text
10:15:00.100  request A -> Catalog API -> 401
10:15:00.110  request B -> Catalog API -> 401
10:15:00.115  request C -> Catalog API -> 401
10:15:00.120  A refreshes access token
10:15:00.125  B refreshes access token
10:15:00.130  C refreshes access token
10:15:00.300  refresh A succeeds, rotates refresh token R1 -> R2
10:15:00.310  refresh B uses R1 -> invalid_grant
10:15:00.315  refresh C uses R1 -> invalid_grant
10:15:00.400  A retries request with new access token -> 200
10:15:00.410  B/C continue using stale credentials -> 401
~~~

Ba request cùng gặp 401 đã kích hoạt ba refresh attempts. Nếu authorization server dùng refresh-token rotation, chỉ một request có thể thành công; những requests còn lại dùng refresh token cũ và bị từ chối. Ứng dụng sau đó có thể tạo thêm retries, khiến lỗi lan rộng sang nhiều endpoints.

401 lặp lại cũng có thể do token hết hạn, sai audience, issuer, scope, clock skew, signing key rotation, credentials sai, token bị revoke, refresh token hết hạn hoặc request gửi thiếu/sai Authorization header. **Không phải mọi 401 đều có thể sửa bằng refresh.**

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt HTTP 401, 403 và lỗi transport trước khi có response.
2. Đọc `WWW-Authenticate` và phân loại challenge/error theo authentication scheme.
3. Hiểu access token, refresh token, expiry, audience, issuer và scope.
4. Thiết kế token cache theo security boundary, không chia token giữa tenant/audience khác nhau.
5. Xây dựng single-flight refresh để nhiều requests cùng chờ một lần refresh.
6. Xử lý refresh-token rotation, invalid_grant và refresh timeout/unknown outcome.
7. Ngăn refresh loops và replay request không an toàn.
8. Xử lý clock skew, concurrent 401 cũ và token versioning.
9. Quan sát sự cố mà không log token/secret.
10. Thực hiện runbook và phục hồi credentials có kiểm soát.

### 1.2. Phạm vi

Bài học tập trung vào HTTP client gọi API được bảo vệ bằng access token, thường là Bearer token. OAuth 2.0 refresh token là một ví dụ phổ biến; nếu hệ thống dùng mTLS, API keys, signed requests hoặc session cookies, áp dụng cùng nguyên tắc phân loại lỗi và quản lý credential lifecycle theo cơ chế tương ứng.

Các ví dụ dùng token giả và endpoint minh họa. Không đưa credentials thật vào source code, logs, fixtures hoặc test reports.

## 2. Phân biệt 401, 403 và lỗi kết nối

| Tình huống | Ý nghĩa | Có HTTP response? | Hướng xử lý ban đầu |
| --- | --- | --- | --- |
| 401 Unauthorized | Request thiếu hoặc không có credentials hợp lệ theo resource server | Có | Phân tích challenge/token; refresh chỉ khi policy cho phép |
| 403 Forbidden | Server hiểu request nhưng từ chối quyền truy cập | Có | Kiểm scope/role/tenant/policy; không refresh mù |
| 407 Proxy Authentication Required | Proxy yêu cầu authentication | Có | Xử lý proxy credentials riêng |
| DNS/connect/TLS failure | Chưa có HTTP response từ origin | Không | Điều tra transport, không gọi token refresh vì lỗi mạng |
| 429 Too Many Requests | Rate limit | Có | Tuân Retry-After/deadline; không mặc định refresh |
| 5xx | Server/gateway failure | Có | Dependency retry policy riêng, có giới hạn |

HTTP 401 và 403 không thể thay thế cho nhau. Một token hợp lệ nhưng thiếu quyền có thể dẫn tới 403; refresh cùng một token có cùng scope không tự cấp thêm quyền.

### 2.1. HTTP 401 không đồng nghĩa token hết hạn

Các nguyên nhân có thể gồm:

- Không có `Authorization` header.
- Scheme sai, ví dụ `Basic` thay vì `Bearer`.
- Token malformed, chữ ký sai hoặc algorithm không được chấp nhận.
- Token hết hạn (`exp`), chưa có hiệu lực (`nbf`) hoặc clock skew.
- `iss` không khớp issuer mong đợi.
- `aud` không chứa resource server.
- Scope/claims không phù hợp policy; server có thể dùng 403 hoặc 401 tùy contract.
- Token bị revoke hoặc session bị vô hiệu.
- Resource server chưa nhận signing key mới sau key rotation.
- Token bị cắt, URL-encoded hoặc thêm whitespace khi truyền.
- Authorization header bị proxy/gateway strip.

### 2.2. Kiểm WWW-Authenticate

Một Bearer challenge có thể giống:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="catalog", error="invalid_token"
Content-Type: application/problem+json
~~~

Theo RFC 6750, Bearer token error có thể dùng các giá trị như `invalid_request`, `invalid_token`, `insufficient_scope`. Không nên parse header bằng substring tùy tiện; header có grammar và có thể có nhiều challenges/parameters, quoted strings và dấu phẩy. Dùng HTTP authentication parser hoặc implementation đã được kiểm thử.

| Challenge/error | Cách hiểu | Hành động |
| --- | --- | --- |
| Không có challenge | Thiếu thông tin để kết luận | Theo API contract, ghi status và điều tra |
| `invalid_token` | Token không được chấp nhận | Kiểm token metadata; refresh một lần nếu loại token có refresh policy |
| `insufficient_scope` | Token thiếu scope | Không lặp refresh cùng scope; sửa grant/config |
| `invalid_request` | Request authentication malformed | Sửa header/request construction |
| `invalid_client` ở token endpoint | Client authentication không hợp lệ | Kiểm client ID/secret/assertion/mTLS |
| `invalid_grant` ở token endpoint | Refresh grant không còn hợp lệ | Re-authentication/recovery theo policy |

### 2.3. Một 401 từ proxy khác 401 từ origin

Nếu proxy yêu cầu authentication, 407 là status chuyên biệt; gateway cũng có thể trả 401 cho chính gateway. Quan sát `Via`, gateway-specific headers và traces nếu được phép để xác định bên phát response. Không gửi token của origin tới proxy hoặc ngược lại.

## 3. Access token và refresh token có vòng đời khác nhau

OAuth 2.0 access token được gửi tới resource server; refresh token được gửi tới authorization server token endpoint để lấy access token mới. Hai loại credentials có audience, storage và handling khác nhau.

~~~text
Application / secure token store
  | access token AT1
  v
Resource server (Catalog API)
  | 401 invalid_token
  v
Token manager
  | refresh token RT1
  v
Authorization server / token endpoint
  | access token AT2 + refresh token RT2 (rotation)
  v
Secure token store atomically updates AT2/RT2
~~~

### 3.1. Access token

- Dùng trong `Authorization: Bearer ...` khi gọi resource server.
- Thường có thời hạn ngắn hơn refresh token.
- Có thể là JWT hoặc opaque token.
- Có thể bị revoke trước `exp`.
- Claims `iss`, `aud`, `exp`, `nbf`, `scope`/`scp` có semantics theo issuer/resource server.

Không tự decode JWT rồi tin payload như bằng chứng token hợp lệ; client không phải resource server. Có thể đọc metadata để quyết định refresh sớm, nhưng xác minh chữ ký/claims thuộc authorization server/resource server.

### 3.2. Refresh token

- Chỉ gửi tới token endpoint được cấu hình tin cậy.
- Không gửi cho Catalog/Billing resource APIs.
- Có thể opaque, one-time-use hoặc rotate mỗi lần refresh.
- Có thể bị revoke, expire hoặc ràng buộc client/device/session.
- Cần lưu trữ bảo vệ; không log, không ghi plain text vào local config hoặc trace.

### 3.3. Không có refresh token không có nghĩa cứ gọi lại token endpoint

Client credentials grant có thể lấy access token mới bằng client authentication thay vì refresh token. Authorization Code + PKCE thường có refresh token nếu issuer cấp. Device/user sessions có thể cần người dùng đăng nhập lại. Chọn flow theo authorization contract; không tự đổi grant type khi nhận 401.

### 3.4. Token thuộc security context nào?

Một token cache key có thể cần gồm:

~~~text
issuer
client_id / credential identity
tenant or organization
resource audience
normalized scopes
subject / user session (if delegated)
token binding / certificate identity (if applicable)
~~~

Nếu cache chỉ theo `client_id`, token của tenant A hoặc audience Catalog có thể bị dùng cho tenant B hoặc Billing. Đây là lỗi bảo mật và cũng là nguyên nhân 401/403 khó hiểu.

## 4. Token cache: scope, expiry và version

Token manager thường lưu một immutable snapshot:

~~~java
public record TokenSnapshot(
        String accessToken,
        String refreshToken,
        Instant expiresAt,
        Set<String> scopes,
        String audience,
        long version) {}
~~~

Đây là kiểu dữ liệu minh họa. Trong production, tránh để `toString()` hoặc debugger tự in secret fields; có thể dùng wrapper/secret type với redacted representation và storage encryption.

### 4.1. Cache key phải phân biệt context

~~~java
public record TokenKey(
        String issuer,
        String clientId,
        String tenantId,
        String audience,
        Set<String> scopes,
        String subjectId) {}
~~~

Normalize scopes (ví dụ sort/dedupe) trước khi tạo key. Với delegated tokens, `subjectId`/session identity phải nằm trong key hoặc partition riêng. Không dùng raw bearer token làm cache key/log label.

### 4.2. Expiry và early refresh

Nếu token có `expiresAt`, có thể refresh trước expiry với skew:

\[
refreshAt = expiresAt - safetyWindow
\]

Safety window có thể gồm clock skew và network latency. Không chọn một giá trị cứng cho mọi issuer; dùng `expires_in`, issuer metadata và observed latency. Randomized jitter có thể tránh nhiều instances refresh cùng lúc, nhưng không thay single-flight trong một process và không thay distributed coordination nếu token rotation dùng chung.

### 4.3. Opaque tokens

Nếu access token opaque và không có expiry metadata từ token endpoint, dùng response `expires_in` hoặc introspection/issuer metadata theo contract. Không decode token như JWT chỉ vì nó trông giống ba đoạn base64.

### 4.4. Clock skew

Máy client và authorization server có thể lệch giờ. Dùng đồng hồ đồng bộ của hạ tầng và safety margin; ghi lại `token_age`/remaining lifetime đã bucket, không log token. Nếu `exp` trong tương lai nhưng server vẫn báo invalid_token, kiểm issuer/audience/revocation/key rotation thay vì tăng skew vô hạn.

## 5. Vì sao refresh đồng thời gây race condition?

Giả sử 100 inbound requests cùng dùng một token đã hết hạn. Mỗi request nhận 401 và tự gọi token endpoint. Hệ thống tạo 100 refresh calls trong vài milliseconds.

Hậu quả có thể gồm:

- Token endpoint rate limit hoặc bảo vệ bot.
- Refresh token rotation: chỉ lần đầu dùng RT1 thành công, các lần sau dùng RT1 đã bị vô hiệu.
- Các refresh responses về sai thứ tự, token mới bị ghi đè bởi response cũ.
- Client lưu access token mới nhưng refresh token cũ, hoặc ngược lại.
- Một số requests retry với token stale.
- 401 tiếp tục kích refresh loop và làm tăng tải upstream.

### 5.1. Race timeline khi không có single-flight

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant R as Token endpoint
    A->>R: Refresh with RT1
    B->>R: Refresh with RT1
    C->>R: Refresh with RT1
    R-->>A: AT2 + RT2
    R-->>B: invalid_grant (RT1 consumed)
    R-->>C: invalid_grant (RT1 consumed)
    A->>A: Store AT2 + RT2
    B->>B: Mark credentials invalid
    C->>C: Mark credentials invalid
~~~

Nếu token endpoint không rotate refresh token, refresh calls vẫn lãng phí, có thể rate limit và tạo last-write-wins races. Single-flight vẫn hữu ích.

## 6. Single-flight refresh: một refresh cho nhiều requests

**Single-flight** nghĩa là các requests cùng cần refresh một token context sẽ cùng chờ một refresh operation đang chạy. Request đầu tiên trở thành leader; các requests còn lại dùng chung kết quả.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant M as Token manager
    participant AS as Authorization server
    A->>M: get valid token / receives 401
    B->>M: receives 401
    C->>M: receives 401
    A->>M: start refresh for TokenKey K
    B->>M: join in-flight refresh K
    C->>M: join in-flight refresh K
    M->>AS: one refresh request with RT1
    AS-->>M: AT2 + RT2
    M->>M: atomically publish version 2
    M-->>A: AT2
    M-->>B: AT2
    M-->>C: AT2
~~~

### 6.1. Single-flight key phải là TokenKey

Không dùng một global `refreshFuture` cho mọi credentials. Hai tenants, subjects, audiences hoặc scope sets khác nhau không được cùng chờ rồi nhận một token của nhau. Key của in-flight refresh phải giống security partition của token cache.

### 6.2. Java CompletableFuture pattern minh họa

Ví dụ dưới đây thể hiện cơ chế coalesce calls trong **một process/JVM**. `TokenStore`, `TokenEndpoint` và exception là abstractions của ứng dụng; cần triển khai atomic persistence, secure storage và timeout thật.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class SingleFlightTokenManager {
    private final TokenStore store;
    private final TokenEndpoint endpoint;

    private final ConcurrentMap<
            TokenKey, CompletableFuture<TokenSnapshot>> inFlight =
            new ConcurrentHashMap<>();

    public SingleFlightTokenManager(
            TokenStore store, TokenEndpoint endpoint) {
        this.store = store;
        this.endpoint = endpoint;
    }

    public CompletableFuture<TokenSnapshot> refreshIfVersion(
            TokenKey key, long rejectedVersion) {

        TokenSnapshot current = store.read(key);

        // Một request khác có thể đã refresh xong trong lúc
        // request hiện tại đang nhận/đọc response 401 cũ.
        if (current != null && current.version() > rejectedVersion) {
            return CompletableFuture.completedFuture(current);
        }

        CompletableFuture<TokenSnapshot> mine =
                new CompletableFuture<>();

        CompletableFuture<TokenSnapshot> existing =
                inFlight.putIfAbsent(key, mine);

        if (existing != null) {
            // Caller hủy dependent future không hủy refresh dùng chung.
            return existing.thenApply(snapshot -> snapshot);
        }

        try {
            TokenSnapshot latest = store.read(key);

            if (latest != null && latest.version() > rejectedVersion) {
                mine.complete(latest);
                inFlight.remove(key, mine);
                return mine.thenApply(snapshot -> snapshot);
            }

            if (latest == null) {
                mine.completeExceptionally(
                        new MissingCredentialsException());
                inFlight.remove(key, mine);
                return mine.thenApply(snapshot -> snapshot);
            }

            endpoint.refresh(latest)
                    .whenComplete((tokens, error) -> {
                        try {
                            if (error != null) {
                                mine.completeExceptionally(error);
                                return;
                            }

                            TokenSnapshot replacement =
                                    tokens.withVersion(
                                            latest.version() + 1);

                            // Ghi AT mới và RT mới cùng một transaction/CAS.
                            boolean committed = store.replaceIfVersion(
                                    key, latest.version(), replacement);

                            if (!committed) {
                                TokenSnapshot winner = store.read(key);
                                if (winner == null ||
                                        winner.version() <= latest.version()) {
                                    throw new IllegalStateException(
                                            "Token snapshot CAS conflict");
                                }
                                mine.complete(winner);
                            } else {
                                mine.complete(replacement);
                            }
                        } catch (RuntimeException persistenceError) {
                            mine.completeExceptionally(persistenceError);
                        } finally {
                            inFlight.remove(key, mine);
                        }
                    });
        } catch (RuntimeException error) {
            mine.completeExceptionally(error);
            inFlight.remove(key, mine);
        }

        return mine.thenApply(snapshot -> snapshot);
    }
}
~~~

Đây là skeleton để giải thích synchronization, không phải implementation production đầy đủ. Trong code thật:

- `TokenSnapshot` phải tránh secret leakage qua `toString()`, debugger và exception messages.
- `replaceIfVersion` phải bảo đảm atomicity ở storage thực tế.
- Nếu CAS conflict, chỉ trả snapshot mới hơn đã commit; không trả tokens chưa được lưu.
- Nếu persistence thất bại sau khi authorization server đã rotate RT, kết quả có thể không khôi phục được; cần incident/re-auth policy.
- Bắt lỗi theo loại cần thiết; không nuốt `Error` hoặc biến mọi throwable thành một HTTP retry.
- Dùng bounded executor/scheduler cho token endpoint, không chạy blocking network call trên common ForkJoinPool.
- Thêm timeout/deadline, cancellation semantics và metrics.
- Không để caller cancel một future dùng chung làm hủy refresh của tất cả waiters; trả dependent view/copy hoặc tách cancellation của waiter khỏi leader operation.

### 6.3. Tránh race khi remove future

`inFlight.remove(key, mine)` dùng conditional remove để một refresh cũ không xóa một future mới cùng key. Luôn xóa entry cả khi success lẫn error; nếu giữ future thất bại vĩnh viễn, mọi requests sau sẽ nhận lại cùng exception và không thể phục hồi.

### 6.4. Một process khác vẫn có thể refresh đồng thời

`ConcurrentHashMap` chỉ điều phối trong một JVM. Nếu ứng dụng chạy 10 pods và tất cả pods dùng chung một refresh token rotation family, mỗi pod vẫn có thể trở thành leader. Cần chọn một trong các chiến lược:

- Token/session riêng cho từng pod hoặc workload identity nếu authorization server hỗ trợ.
- Distributed lock/lease có fencing/versioning theo token key.
- Shared token store có compare-and-swap và coordinator phù hợp.
- Một token broker/service sở hữu refresh token và phát access tokens cho workloads.
- Authorization server rotation/reuse policy được thiết kế rõ để hỗ trợ deployment topology.

Distributed lock không tự giải quyết lost response hoặc process crash sau khi server rotate token nhưng trước khi persist token mới. Fencing/version checks và recovery path vẫn cần thiết.

## 7. Version check: 401 cũ không được refresh token mới

Một race thường bị bỏ qua:

1. Request A gửi AT1.
2. Request B cũng gửi AT1.
3. A nhận 401, refresh thành AT2.
4. B nhận response 401 của AT1 **sau khi AT2 đã được lưu**.
5. Nếu B refresh mù, nó có thể rotate RT2 lần nữa hoặc nhận invalid_grant.

B phải so version token đã dùng với version hiện tại:

~~~text
request used token version = 1
current token store version = 2
response status = 401

=> Do not refresh version 2 because of a rejection for version 1.
=> Retry once with current version 2 if request is replay-safe.
~~~

### 7.1. Gắn token snapshot vào từng attempt

Không chỉ truyền raw string. Request execution context nên giữ token snapshot/version đã dùng (hoặc opaque version identifier), nhưng không log secret:

~~~java
public record AuthorizedAttempt(
        TokenKey tokenKey,
        long tokenVersion,
        String audience,
        String requestId) {}
~~~

### 7.2. Pseudocode cho 401 recovery

~~~java
TokenSnapshot used = tokenManager.current(key);

HttpResponse response = send(request, used.accessToken());

if (response.statusCode() != 401) {
    return map(response);
}

if (!bearerChallengeSaysInvalidToken(response.headers())) {
    throw mapUnauthorized(response);
}

TokenSnapshot current = tokenManager.current(key);

TokenSnapshot replacement;
if (current.version() > used.version()) {
    // Một request khác đã refresh token này.
    replacement = current;
} else {
    replacement = tokenManager
            .refreshIfVersion(key, used.version())
            .join();
}

if (!retryPolicy.mayReplay(request)) {
    throw new AuthenticationRecoveryRequired(
            "Request cannot be replayed safely");
}

return sendOnceWithToken(request, replacement.accessToken());
~~~

Pseudocode cần có exception mapping, timeout và body lifecycle trong implementation thật. `sendOnceWithToken` không được tự động kích hoạt một chuỗi refresh/retry lồng nhau.

### 7.3. Retry 401 tối đa một lần cho một logical attempt

Sau khi đã gửi request với token mới mà vẫn nhận 401, dừng recovery. Ghi outcome `AUTH_REJECTED_AFTER_REFRESH` và điều tra issuer/audience/scope/credentials. Không refresh lần thứ hai vô điều kiện.

## 8. Refresh-token rotation: cập nhật như một giao dịch

Authorization server có thể trả access token mới cùng refresh token mới:

~~~json
{
  "access_token": "access-test-2",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "refresh-test-2",
  "scope": "catalog.read"
}
~~~

Trong OAuth 2.0, response có thể cấp refresh token mới; khi có, client phải thay refresh token cũ theo token endpoint contract. Với rotation, refresh token cũ có thể bị vô hiệu ngay khi token endpoint chấp nhận request.

### 8.1. Không ghi access và refresh token riêng rẽ

Sai:

~~~java
store.saveAccessToken(key, newAccessToken);
store.saveRefreshToken(key, newRefreshToken);
~~~

Nếu process crash giữa hai lệnh, store có thể chứa AT2 + RT1. Nếu server đã vô hiệu RT1, lần refresh kế tiếp thất bại.

Đúng hơn là một transaction/CAS trên snapshot:

~~~java
TokenSnapshot replacement = new TokenSnapshot(
        tokenResponse.accessToken(),
        tokenResponse.refreshToken(),
        clock.instant().plusSeconds(tokenResponse.expiresIn()),
        normalizedScopes(tokenResponse.scope()),
        expected.audience(),
        expected.version() + 1);

boolean committed = tokenStore.compareAndSet(
        key, expected.version(), replacement);
~~~

Nếu CAS fail, không ghi đè token mới hơn bằng response cũ. Đọc lại current snapshot và kiểm version. Atomicity cần được đảm bảo bởi database/secure store thực tế; synchronized block trong một JVM không bảo vệ multi-pod.

### 8.2. Token endpoint response không có refresh_token

OAuth provider có thể không trả refresh token mới trong mỗi response. Không tự ghi `null` rồi xóa refresh token hiện tại nếu contract nói token cũ vẫn có hiệu lực. Quy tắc là: khi response có refresh token mới, cập nhật nó; khi không có, xử lý theo provider contract và giữ snapshot nhất quán.

### 8.3. Rotation reuse detection

Một số authorization servers phát hiện refresh token cũ bị dùng lại và revoke cả token family. Vì vậy refresh race không chỉ làm một request thất bại mà có thể vô hiệu hóa toàn bộ phiên. Không retry refresh cũ khi đã nhận `invalid_grant`; chuyển sang recovery/re-auth flow theo policy.

## 9. Refresh timeout và unknown outcome

Một tình huống khó:

1. Client gửi RT1 tới token endpoint.
2. Authorization server xử lý thành công và rotate RT1 thành RT2.
3. Response chứa AT2/RT2 bị mất trên đường về.
4. Client chỉ thấy timeout/connection reset.

Client **không biết** server đã consume RT1 hay chưa. Đây là `UNKNOWN_REFRESH_OUTCOME`, không phải bằng chứng token endpoint chưa xử lý.

### 9.1. Không retry mù cùng refresh token

Nếu rotation đã xảy ra, retry RT1 có thể nhận invalid_grant hoặc trigger reuse detection. Không áp dụng retry policy HTTP GET cho refresh-token POST một cách mặc định.

### 9.2. Recovery choices

- Authorization server có grace/reuse-detection window và contract retry rõ: thực hiện đúng policy của provider.
- Token endpoint có operation ID/idempotency semantics được provider hỗ trợ: tra lại kết quả theo operation.
- Có secure shared state cho refresh in-flight: kiểm tra leader/persisted result.
- Không có recovery guarantee: đánh dấu credential state uncertain và yêu cầu re-authentication/re-consent theo product policy.

Không thể tạo exactly-once refresh chỉ bằng client-side retry hoặc distributed lock; server-side semantics và durable coordination mới quyết định.

### 9.3. Tách timeout của token endpoint

Token refresh là dependency riêng. Cần:

- Connect/TLS/response timeouts ngắn, bounded theo logical deadline.
- Dedicated connection/client pool nếu cần isolation.
- No recursive auth interceptor trên token endpoint.
- Bounded concurrency theo token key.
- Metrics riêng cho token endpoint, không trộn với resource API latency.
- Secret-safe error mapping và audit events.

## 10. Token endpoint không được tự gọi refresh interceptor

Một lỗi cấu hình nguy hiểm là dùng cùng authenticated WebClient/RestClient cho resource API và token endpoint. Khi token endpoint trả 401 `invalid_client`, interceptor có thể nghĩ “token hết hạn” rồi gọi token endpoint một lần nữa, tạo recursion.

~~~text
Resource client:
  Authorization: Bearer access-token
  401 invalid_token -> TokenManager

Token client:
  Client authentication (secret/private_key_jwt/mTLS)
  POST /oauth/token
  No resource-token refresh interceptor
~~~

Dùng client riêng hoặc marker/context rõ ràng để token endpoint không đi qua logic refresh. Client credentials/token endpoint phải dùng đúng client authentication method theo authorization server, không tự nhét client secret vào URL hoặc logs.

## 11. Phân loại lỗi token endpoint

Token endpoint thường trả OAuth error response; không phải mọi lỗi đều retryable.

| OAuth error | Ý nghĩa | Hành động vận hành |
| --- | --- | --- |
| `invalid_request` | Request thiếu/thừa/sai tham số | Sửa form/body/headers |
| `invalid_client` | Client authentication không hợp lệ | Kiểm client ID, secret, private key, mTLS và rotation |
| `invalid_grant` | Refresh grant/token không còn hợp lệ | Kiểm revoke/expiry/rotation; re-auth theo policy |
| `unauthorized_client` | Client không được phép dùng grant | Sửa authorization-server client configuration |
| `unsupported_grant_type` | Grant type không được hỗ trợ | Dùng đúng flow đã đăng ký |
| `invalid_scope` | Scope yêu cầu không hợp lệ | Sửa scope configuration; không retry y nguyên |
| HTTP 429 | Token endpoint rate limit | Theo provider Retry-After và deadline; không retry token cũ nếu outcome chưa rõ |
| HTTP 5xx | Authorization server lỗi | Chỉ retry khi provider semantics cho biết refresh request chưa consume grant hoặc có idempotency/recovery guarantee |
| DNS/TLS/connect failure | Chưa xác định server đã nhận request hay chưa | Phân biệt pre-send failure với unknown outcome |

OAuth token error thường có body JSON với trường `error` và có thể có `error_description`/`error_uri`. Không log nguyên văn error_description nếu nó có thể chứa identifiers hoặc dữ liệu nội bộ; map sang error code nội bộ đã whitelist.

### 11.1. invalid_client không phải invalid_token

`invalid_client` nói về client authentication tại token endpoint. Refresh lại bằng cùng secret/certificate không sửa được cấu hình sai. Kiểm client ID, secret version, certificate expiry, private_key_jwt clock/claims, mTLS trust và client registration.

### 11.2. invalid_grant có nhiều nguyên nhân

`invalid_grant` có thể do refresh token expired/revoked, token đã bị rotate/consume, token thuộc client/session khác hoặc grant không còn được phép. Không kết luận mọi invalid_grant đều là “user nhập sai password”.

### 11.3. Không xóa toàn bộ token cache khi một context fail

Nếu Catalog audience token bị invalid, không xóa token của Billing hoặc tenant khác. Xóa/mark invalid đúng TokenKey và credential version. Re-authentication có thể chỉ cần cho một subject/session.

## 12. Refresh policy: khi nào refresh, khi nào dừng?

Một policy rõ ràng ngăn mọi 401 kích hoạt token endpoint:

~~~text
resource response
  |
  +-- 2xx / expected business response -> map result
  |
  +-- 403 -> authorization denied; no refresh
  |
  +-- 401
        |
        +-- challenge not understood -> report unauthorized; no blind refresh
        |
        +-- invalid_request -> fix request construction
        |
        +-- invalid_token
              |
              +-- current token version > used version
              |     -> retry once with current token if replay-safe
              |
              +-- no newer version
                    -> single-flight refresh once
                          |
                          +-- success -> retry once if replay-safe
                          +-- invalid_grant -> re-auth/recovery
                          +-- invalid_client -> configuration incident
                          +-- timeout/connection loss -> unknown outcome policy
                          +-- second 401 -> stop and investigate
~~~

### 12.1. Không refresh cho mọi endpoint/status

Không chạy refresh logic cho:

- Token endpoint requests.
- 403 insufficient_scope/authorization denial.
- 400 malformed request.
- 407 proxy authentication.
- DNS/connect/TLS failures không có HTTP 401 response.
- Một 401 generic nếu provider contract không xác định refresh được phép.
- Một request đã retry với token mới.

### 12.2. Refresh sớm và reactive refresh có thể cùng tồn tại

Preemptive refresh trước expiry giúp giảm 401 bursts, nhưng vẫn cần reactive path vì token có thể bị revoke hoặc signing key thay đổi. Cả hai phải dùng cùng TokenKey, single-flight và version/CAS logic. Không tạo hai independent refresh mechanisms.

### 12.3. Deadline của caller vẫn được tôn trọng

Nếu inbound request chỉ còn 100 ms trong deadline mà refresh thường mất 300 ms, không nên refresh/retry rồi trả kết quả muộn. Dừng với typed deadline/auth recovery outcome; background refresh chỉ phù hợp nếu lifecycle và credential ownership cho phép độc lập với caller.

## 13. Retry request sau refresh: replay safety là điều kiện bắt buộc

401 thường được trả trước khi resource server thực hiện business action, nhưng client không nên giả định điều đó với mọi gateway/proxy/custom server. Request body có thể đã được nhận, một proxy có thể trả 401 sau khi upstream đã xử lý hoặc side effects có thể đã xảy ra do implementation sai.

### 13.1. Phân loại replay

| Request | Sau 401 invalid_token | Điều kiện |
| --- | --- | --- |
| GET/HEAD | Thường có thể replay | Bodyless hoặc body replayable, policy cho phép |
| PUT/DELETE | Có thể idempotent theo semantics nhưng cần đánh giá | API contract, preconditions và body replayable |
| POST create/payment | Không replay mặc định | Idempotency key/contract và unknown-outcome handling |
| Streaming upload | Thường không replay tự động | Body source phải repeatable và remote semantics rõ |
| One-shot publisher/InputStream | Không replay nếu đã consume | Cần tạo lại body an toàn hoặc từ chối retry |

### 13.2. Request body phải repeatable

Một InputStream, file stream hoặc reactive publisher one-shot có thể đã bị consume khi attempt đầu chạy. Không gửi lại cùng object và giả định nó bắt đầu từ byte đầu. Tạo body publisher mới từ immutable command/file source hoặc mark request không retryable.

### 13.3. Không biến 401 recovery thành generic retry interceptor

Tách concerns:

- Authentication handler quyết định refresh và token version.
- Retry policy quyết định operation có replay-safe không.
- Deadline policy giới hạn tổng thời gian/attempts.
- HTTP adapter tạo lại request với token mới.
- Idempotency policy bảo vệ mutation.
- Error mapper phân loại response cuối cùng.

Một request chỉ được replay khi tất cả các policies cho phép.

## 14. Token cache persistence và multi-instance coordination

Nếu refresh token nằm trong memory của một pod, restart pod có thể mất state. Nếu nằm trong shared database, nhiều pods có thể cùng đọc một version và cùng refresh.

### 14.1. Compare-and-swap với version

Token record có thể lưu:

~~~text
token_key_hash
access_token_ciphertext
refresh_token_ciphertext
expires_at
scope_set_hash
audience
version
updated_at
credential_state
refresh_operation_id (if supported)
~~~

token_key_hash không chứa raw token; access/refresh tokens được encrypt bằng key management phù hợp. Database update có điều kiện WHERE version = expectedVersion để chỉ một writer commit snapshot kế tiếp.

### 14.2. Distributed lease cần fencing

Lease có thể hết hạn khi leader vẫn đang gọi token endpoint. Một leader mới có thể bắt đầu refresh trong khi leader cũ chưa dừng. Dùng monotonically increasing fencing/version token để storage từ chối stale writer; không chỉ dùng Redis lock có TTL rồi giả định exactly-once.

### 14.3. Không lưu refresh token ở shared cache thiếu bảo vệ

Refresh token thường có quyền dài hạn hơn access token. Hạn chế access theo service identity, encrypt at rest, audit reads/writes, rotate storage keys, backup/restore có kiểm soát và không export trong diagnostics.

### 14.4. Tenant/user isolation

Mỗi cache entry cần ràng buộc đúng tenant/subject/audience/scopes. Không đưa tenant ID hoặc subject raw vào metric labels; dùng controlled identifier/bucket trong telemetry. Authorization decision vẫn phải dựa trên identity chính xác ở request context.

## 15. Clock skew, token expiry và key rotation

### 15.1. Refresh trước expiry có safety margin

Ví dụ token có `expires_in=900` seconds. Nếu client dự kiến một operation có thể mất vài phút, nên refresh khi remaining lifetime nhỏ hơn safety window theo SLO và issuer behavior. Không refresh mọi request; dùng cached token khi còn đủ lifetime.

### 15.2. Jitter để tránh synchronized refresh

Nhiều pods khởi động cùng lúc hoặc nhận cùng token TTL có thể refresh đồng loạt. Thêm jitter vào early-refresh window, nhưng giữ deadline/token version semantics. Jitter không thay single-flight; nó chỉ phân tán thời điểm refresh chủ động.

### 15.3. JWT signing key rotation

Resource server có thể chưa nhận JWKS key mới hoặc cache key cũ. Nếu 401/invalid_token tăng ngay sau key rotation:

- Kiểm `kid` của token đã được phát và key set hiện tại theo metadata công khai.
- Kiểm issuer/JWKS cache refresh policy và propagation delay.
- Kiểm đồng hồ và certificate/trust chain nếu token validation phụ thuộc TLS.
- So sánh nhiều instances/regions để phát hiện rollout không đồng nhất.
- Không tự hạ validation hoặc chấp nhận `alg=none` để khắc phục.

Client không nên tự quyết định token chữ ký hợp lệ; xác minh là trách nhiệm resource server. Client quan sát error rate/claims metadata an toàn và chuyển evidence tới đội identity platform.

### 15.4. Certificate/client secret rotation

Với mTLS hoặc `private_key_jwt`, credentials của client cũng có vòng đời. Một deployment có thể có pods dùng certificate cũ và pods dùng cert mới. Ghi `credential_version`/key identifier đã whitelist, không log private key/secret; rollout overlap theo policy của authorization server.

## 16. Observability: đo đúng sự cố mà không lộ token

Một dashboard 401 tốt cần phân biệt resource API và token endpoint.

### 16.1. Metrics hữu ích

| Metric | Ý nghĩa |
| --- | --- |
| `outbound_auth_401_total` | Resource responses 401 |
| `outbound_auth_403_total` | Resource responses 403 |
| `token_refresh_attempts_total` | Số refresh leader attempts |
| `token_refresh_waiters_total` | Số callers join in-flight refresh |
| `token_refresh_success_total` | Refresh thành công |
| `token_refresh_failure_total` | Refresh failure theo bounded error class |
| `token_refresh_unknown_outcome_total` | Timeout/reset với kết quả refresh chưa biết |
| `token_refresh_duration_seconds` | Thời gian token endpoint exchange |
| `token_cache_hit_total` | Token cache hit |
| `token_early_refresh_total` | Refresh do expiry window |
| `auth_retry_total` | Resource request replay sau refresh |
| `auth_retry_exhausted_total` | Vẫn 401 sau refresh/retry |

Metrics phải dùng labels cardinality thấp như dependency, grant type, outcome class, client application alias và region. Không dùng token, user ID, tenant ID raw, email, subject hoặc full URL làm labels.

### 16.2. Log event an toàn

~~~json
{
  "event": "outbound_auth_recovery",
  "dependency": "catalog",
  "route": "/v1/items/{id}",
  "token_key_alias": "catalog-service-account",
  "token_version_used": 7,
  "token_version_current": 8,
  "http_status": 401,
  "challenge_error": "invalid_token",
  "action": "reuse_newer_token",
  "attempt": 2,
  "outcome": "success"
}
~~~

`token_key_alias` phải là alias không tiết lộ tenant/subject. Không log Authorization, Cookie, access token, refresh token, client secret, private key, raw token response body hoặc full exception message chưa sanitize.

### 16.3. Trace spans

~~~text
CatalogHttpAdapter.getItem
  ├─ resource.http.attempt (401)
  ├─ token_manager.singleflight_wait
  ├─ authorization_server.token_refresh
  └─ resource.http.attempt (200)
~~~

Không tạo span riêng cho mỗi waiter thành một token endpoint call giả. Waiters có thể có span singleflight_wait liên kết tới refresh leader span; chỉ leader thực hiện token endpoint exchange. Trace attributes không chứa credentials.

### 16.4. Alert nên đo cả tỉ lệ và volume

Một tỷ lệ 401 cao trên một route ít traffic có thể chỉ là test token hết hạn; một số lượng refresh failures tăng đột ngột trên tất cả dependencies có thể là identity platform outage. Dùng ratio + absolute count + affected dependency/region, và alert invalid_client/invalid_grant/unknown outcome riêng.

## 17. Runbook: điều tra 401 lặp lại

Khi alert xuất hiện, làm theo thứ tự để khoanh vùng.

### 17.1. Xác định phạm vi

- Một dependency hay mọi upstream?
- Một tenant/subject hay tất cả callers?
- Một pod/region hay toàn deployment?
- Chỉ sau deploy/credential rotation/key rotation hay không?
- 401 từ resource server hay token endpoint?
- 403 có tăng cùng lúc không?
- Có request nào thành công với cùng token version ở pod khác không?

### 17.2. Kiểm resource request

- Authorization header có được gắn không?
- Scheme là Bearer hay scheme theo contract?
- Header có bị proxy/gateway strip không?
- Token được phát cho đúng audience/issuer không?
- Scope/role/tenant đúng không?
- Token version/expiry có nhất quán giữa pods không?
- WWW-Authenticate có invalid_token, insufficient_scope hay challenge khác?

Không lấy raw token từ logs để kiểm; dùng safe metadata hoặc công cụ identity provider đã được phê duyệt.

### 17.3. Kiểm refresh operation

- Có bao nhiêu refresh leaders và waiters cho một token key?
- Có refresh requests trùng cùng một refresh token version không?
- Token endpoint trả invalid_grant, invalid_client, 429 hay 5xx?
- Refresh token có bị rotate/revoke/expire?
- AT và RT có được commit atomically?
- Có pod stale ghi đè snapshot mới không?
- Có timeout/connection reset tạo unknown outcome không?
- Client có recursive refresh interceptor hoặc retry loop không?

### 17.4. Hành động phục hồi

- invalid_client: rollback/fix client credentials/certificate registration; không xóa user sessions.
- invalid_grant: theo dõi token family/session bị revoke; re-auth đúng user/service identity, không replay RT cũ.
- insufficient_scope/403: sửa grant/policy, không refresh cùng scope.
- Audience/issuer mismatch: sửa token request/resource configuration.
- Signing key propagation: phối hợp identity/resource-server rollout và JWKS cache policy.
- Unknown refresh outcome: dùng recovery contract hoặc yêu cầu re-auth; không thử RT cũ liên tục.
- Token store CAS/persistence failure: bảo vệ snapshot, dừng refresh storm và khôi phục từ authoritative secure source.

### 17.5. Sau phục hồi

Theo dõi 401/403 ratio, refresh leaders, invalid_grant, token endpoint latency, auth retries, affected tenants và resource API success. Đảm bảo một token key chỉ có một refresh leader ở scope coordination đã chọn. Xác nhận không có credentials xuất hiện trong logs/traces.

## 18. Ba tình huống sự cố thường gặp

### 18.1. Token endpoint rotate RT nhưng response timeout

**Triệu chứng:** resource API trả 401; client gửi refresh request; token endpoint không trả response trong deadline; lần thử lại với refresh token cũ nhận invalid_grant.

**Giả thuyết:** authorization server đã consume refresh token cũ và rotate sang token mới, nhưng response bị mất trên đường về. Client không biết kết quả server-side.

**Điều tra:** kiểm token endpoint logs/traces bằng operation correlation ID đã sanitize; xác định server có ghi nhận refresh success không; kiểm rotation/reuse policy, grace window và recovery API; kiểm client có tự retry POST refresh sau socket reset hay không; kiểm token store có snapshot mới được persist không.

**Phục hồi:** dừng retry refresh token cũ. Dùng provider-supported recovery nếu có; nếu không, mark credential uncertain và yêu cầu re-auth/re-consent đúng session. Sau sự cố, thêm single-flight, durable operation state hoặc token broker nếu deployment dùng chung refresh-token family.

### 18.2. invalid_client sau credential rotation

**Triệu chứng:** resource calls dần nhận 401; token endpoint trả invalid_client; một số pods vẫn hoạt động nhưng pods mới fail.

**Giả thuyết:** secret/certificate rotation không đồng bộ; pods mới dùng credential version chưa được đăng ký hoặc pods cũ dùng key đã hết hạn.

**Điều tra:** so credential version alias và pod rollout time; kiểm client registration, certificate chain/expiry, mTLS trust, private_key_jwt claims/clock; kiểm authorization server đã nhận cả old/new credentials trong overlap window chưa; phân biệt invalid_client với invalid_grant.

**Phục hồi:** rollback/fix client credential configuration theo change procedure. Dùng overlap window nếu provider hỗ trợ; không đưa secret mới vào logs. Không xóa user refresh tokens vì invalid_client là lỗi client authentication, không nhất thiết user grant bị revoke.

### 18.3. 401 chỉ trên một audience hoặc tenant

**Triệu chứng:** Catalog calls thành công, Billing calls trả 401/403, cùng token cache đang phục vụ cả hai.

**Giả thuyết:** token Catalog được gửi tới Billing hoặc token cache key thiếu audience/tenant/scope.

**Điều tra:** so requested resource/audience và token metadata đã được phát; kiểm adapter nào gắn Authorization; kiểm token cache key và qualifiers; kiểm scope/subject/tenant context không bị trộn.

**Phục hồi:** tách token keys theo issuer/client/tenant/audience/scopes/subject. Gắn credential provider riêng cho từng upstream security boundary. Xóa/reissue chỉ entry sai context, không xóa toàn bộ cache.

## 19. Bảo mật token và log trong lúc điều tra

### 19.1. Không ghi secrets vào logs/traces

Tuyệt đối không log access token, refresh token, Authorization/Proxy-Authorization headers, client secret, private key, signed client assertion, cookies/session identifiers, raw token endpoint body, full exception message chưa sanitize hoặc URL query chứa credentials/sensitive user data.

Log safe aliases, token version, expiry bucket, audience alias, challenge error code và operation outcome.

### 19.2. Không gửi refresh token tới resource server

Refresh token chỉ được gửi tới token endpoint tin cậy qua TLS. Resource client không được copy toàn bộ credential store thành default headers. Không forward refresh token qua redirect, proxy không tin cậy hoặc arbitrary URI.

### 19.3. Token storage

- Encrypt at rest với KMS/HSM/key management phù hợp.
- Hạn chế access theo service identity, audit reads/writes.
- Rotate storage keys, backup/restore có kiểm soát.
- Không export tokens trong diagnostics.
- Khi credential bị revoke, mark invalid đúng key/version và xóa an toàn theo policy.
- Restore snapshot refresh token cũ có thể không dùng được sau rotation; cần recovery procedure.

### 19.4. Sender-constrained tokens và mTLS

Nếu authorization server hỗ trợ sender-constrained tokens (ví dụ certificate-bound hoặc DPoP-bound), token chỉ dùng được cùng proof/key tương ứng. Cache key và request context phải bao gồm token binding identity. Không copy token giữa workloads có key khác nhau; 401 có thể do proof/key mismatch chứ không phải expiry.

## 20. Kiểm thử 401 và refresh concurrency

Fake server giúp tái tạo races và error responses mà không cần authorization server production.

### 20.1. Test single-flight

Dùng barrier/latch để đồng thời cho N requests nhận 401 cùng token version. Fake token endpoint trả một token mới sau delay có kiểm soát. Assert:

- Chỉ một refresh leader cho một TokenKey trong một process.
- Các waiters nhận cùng token snapshot/version.
- Một TokenKey khác không join future.
- Future của waiter bị cancel không cancel refresh leader.
- Request cũ trả 401 sau refresh sẽ dùng token version mới, không refresh lần nữa.
- Refresh failure được fan-out cho waiters và in-flight entry được remove để recovery sau đó có thể thử lại theo policy.

### 20.2. Test rotation atomicity

Stub token endpoint trả AT2 + RT2. Assert token store commit cả hai trong một version update. Cố tình làm CAS fail hoặc storage fail trong test riêng; client không được publish snapshot chưa persist hoặc ghi đè version mới hơn.

### 20.3. Test OAuth errors

- invalid_grant: không retry cùng refresh token vô hạn; chuyển sang re-auth/recovery.
- invalid_client: không refresh lặp lại; phát configuration incident.
- insufficient_scope/403: không gọi token endpoint.
- invalid_token: chỉ một refresh/retry theo policy.
- 401 sau token mới: dừng và báo AUTH_REJECTED_AFTER_REFRESH.

### 20.4. Test timeout unknown outcome

Dùng fake token server ghi nhận request đã tới và commit token rotation nhưng cố tình đóng socket trước khi trả response. Assert client ghi UNKNOWN_REFRESH_OUTCOME, không gửi lại refresh token cũ trừ khi provider contract hỗ trợ idempotent recovery.

### 20.5. Test multi-pod coordination

Một unit test ConcurrentHashMap không chứng minh distributed coordination. Nếu refresh token được chia sẻ giữa pods, cần integration tests với shared store/lease/fencing hoặc token broker; mô phỏng hai leaders đọc cùng version và chỉ một CAS được commit. Test cả leader pause quá lease TTL và stale writer quay lại.

## 21. Quy trình phục hồi credentials và giao tiếp với người dùng

| Nguyên nhân | Recovery phù hợp |
| --- | --- |
| Access token expired, refresh hợp lệ | Single-flight refresh |
| Refresh token expired/revoked | Re-auth/re-consent theo session |
| invalid_client | Sửa service credentials/certificate |
| insufficient_scope | Thay grant/permission qua quy trình authorization |
| Wrong audience/issuer | Sửa token/resource configuration |
| JWKS propagation/key rotation | Sửa rollout/cache ở resource server |
| Unknown refresh outcome | Provider recovery hoặc mark uncertain/re-auth |
| Tenant context mismatch | Khôi phục tenant binding, không dùng token tenant khác |
| Clock skew | Đồng bộ time service và chỉnh safety margin |

Service-to-service client credentials flow thường phục hồi bằng client credentials mới; delegated user refresh token có thể yêu cầu user consent/login. Không hiển thị “Please login again” cho mọi service account lỗi invalid_client; đây là sự cố vận hành của ứng dụng.

Credential states có thể gồm:

~~~text
ACTIVE
REFRESH_IN_PROGRESS
UNKNOWN_REFRESH_OUTCOME
REAUTH_REQUIRED
CLIENT_CONFIGURATION_ERROR
REVOKED
~~~

State transitions phải có owner, timestamp/version và recovery path. Không để UNKNOWN_REFRESH_OUTCOME trở thành vòng refresh vô hạn; cần operator/user action hoặc provider reconciliation. Thông báo người dùng nên nói phiên đăng nhập cần được xác thực lại hoặc thao tác chưa thể hoàn tất; không đưa raw OAuth errors, token endpoint URLs nội bộ hay token fragments vào UI.

## 22. Anti-pattern thường gây 401 storm

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mỗi 401 tự gọi refresh | N refresh calls cùng token | Single-flight theo TokenKey |
| Một global refresh future cho mọi users | Token cross-user/tenant leak | Key theo security context |
| Không version-check 401 cũ | Refresh token mới lần nữa | So version đã dùng/current |
| Retry refresh token cũ sau timeout | invalid_grant/reuse detection | Unknown outcome recovery |
| Ghi AT và RT riêng rẽ | Snapshot không nhất quán | Atomic transaction/CAS |
| Stale pod ghi đè token mới | Credential rollback | Version/fencing |
| Refresh mọi 401 | Refresh loop, sai grant | Parse challenge/policy |
| Refresh 403 insufficient_scope | Không thay đổi permission | Sửa scope/grant |
| Dùng resource client cho token endpoint | Recursive interceptor | Token client riêng |
| Retry POST sau auth failure mù | Duplicate side effects | Replay safety/idempotency |
| Cache token chỉ theo client ID | Sai tenant/audience | TokenKey đầy đủ |
| Log Authorization/token body | Credential compromise | Redaction/secret-safe telemetry |
| Tắt TLS verification để sửa token endpoint | MITM exposure | Sửa trust/cert thật |
| Refresh đồng loạt khi pod start | Token endpoint burst | Jitter + single-flight/distributed coordination |
| Chỉ dùng in-memory lock cho multi-pod | Pods vẫn refresh đồng thời | Shared coordinator/token broker |
| Xóa toàn bộ cache khi một audience fail | Outage lan rộng | Invalidate đúng TokenKey |
| Retry invalid_client/invalid_grant | Tăng tải, không tự phục hồi | Phân loại permanent vs transient |
| Cancel waiter làm cancel shared future | Requests khác cùng fail | Dependent future per waiter |

## 23. Checklist production

1. HTTP 401, 403, 407 và transport failures có được phân biệt không?
2. Resource API 401 có được kiểm WWW-Authenticate/provider contract không?
3. Chỉ invalid_token hoặc case đã được xác nhận mới kích refresh?
4. 403 insufficient_scope có dừng refresh và chuyển authorization handling không?
5. Token cache key có issuer/client/tenant/audience/scopes/subject/binding cần thiết không?
6. Access token và refresh token có được lưu bảo vệ, không log không?
7. Early refresh có safety margin và jitter phù hợp không?
8. Single-flight có coalesce requests cùng TokenKey trong một JVM không?
9. Waiter cancellation có tách khỏi leader refresh không?
10. 401 response cũ có version-check để dùng token mới hơn không?
11. Một logical request có giới hạn refresh/retry tối đa không?
12. Retry chỉ xảy ra khi request body replayable và operation replay-safe không?
13. POST mutation có idempotency contract/key ổn định không?
14. Refresh-token rotation có atomic snapshot update/CAS không?
15. Multi-pod topology có distributed coordination/token broker/fencing phù hợp không?
16. Token endpoint client có tách khỏi resource auth interceptor không?
17. Refresh timeout/connection loss có outcome UNKNOWN riêng không?
18. Client có tránh retry mù refresh token cũ sau unknown outcome không?
19. invalid_client, invalid_grant, invalid_scope và 429/5xx có mapping khác nhau không?
20. Token endpoint deadline/concurrency/pool có giới hạn không?
21. Clock skew, issuer/audience/scope/JWKS rotation có được quan sát không?
22. Metrics phân biệt resource 401, token refresh leaders/waiters/success/failure không?
23. Labels/traces/logs có redaction và cardinality thấp không?
24. Runbook phân biệt credential config incident với user re-auth không?
25. Tests có cover concurrent 401, stale response, token rotation và unknown outcome không?
26. CI tests không dùng production tokens/client secrets/certificates không?
27. Re-authentication/credential recovery có giữ đúng tenant/subject context không?

## 24. Tài liệu chuẩn và API chính thức

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status 401/403/407 và HTTP authentication semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer, WWW-Authenticate và invalid_token/insufficient_scope.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, token endpoint và error responses.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): refresh token rotation, replay detection và sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-bound access tokens.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): ID token, issuer, audience và authentication context.
- [OAuth 2.0 Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662): kiểm tra trạng thái opaque/reference tokens khi provider hỗ trợ.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): authorized client, token acquisition và client integrations.
- [Spring Security — Reactive OAuth2 Client](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/index.html): reactive client/token management.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storage, rotation và access controls.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): secret redaction và safe logging.

Áp dụng đúng authorization server/provider contract và version thư viện đang dùng. Refresh token rotation, grace window, invalid_grant semantics và retry guarantees không giống nhau ở mọi nhà cung cấp; không giả định provider hỗ trợ idempotent refresh nếu tài liệu/contract không nói rõ.

## 25. Ghi nhớ

1. **401 không đồng nghĩa mọi lúc token hết hạn**; phân tích challenge, issuer, audience, scope và credential path.
2. **403 thường là authorization denial**, không giải quyết bằng refresh cùng quyền.
3. **Một token key là một security context** gồm tenant/audience/scope/subject và binding cần thiết.
4. **Single-flight** ngăn nhiều requests cùng refresh một token trong cùng coordination scope.
5. **Version check** ngăn 401 cũ kích hoạt refresh lần nữa sau khi token mới đã được lưu.
6. **Refresh-token rotation cần atomic update** của access token và refresh token.
7. **Timeout khi refresh có thể là unknown outcome**; không retry mù token cũ.
8. **Single-flight trong một JVM không đủ cho multi-pod** dùng chung refresh token.
9. **Token endpoint phải tách khỏi resource refresh interceptor** để tránh recursion.
10. **Request replay cần idempotency/repeatable body/deadline**, không chỉ thấy 401.
11. **invalid_client, invalid_grant, insufficient_scope và invalid_token là các failure classes khác nhau**.
12. **Quan sát token version và outcome, không quan sát token value**; logs/traces không được chứa credentials.
13. **Recovery đúng phụ thuộc credential owner**: sửa service config, sửa grant, reconcile provider hoặc yêu cầu user re-auth.
14. **Test concurrency, rotation, cancellation và unknown outcome** trước khi đưa refresh manager vào production.

401 lặp lại thường là dấu hiệu cho thấy token lifecycle, request identity hoặc coordination giữa các callers chưa được quản lý đúng. Khi client phân loại challenge, dùng token cache theo security context, phối hợp refresh bằng single-flight/versioning và xử lý rotation như một giao dịch, hệ thống có thể phục hồi có kiểm soát mà không tạo refresh storm, làm hỏng token family hoặc rò rỉ credentials.




