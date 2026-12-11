# Phối hợp làm mới token khi nhiều request cùng hết hạn

Một HTTP client tích hợp dịch vụ đối tác dùng OAuth 2.0 Bearer access token. Vào 10:00:00, token hết hạn đúng lúc 200 request đồng thời được gửi đi. Nếu mỗi request tự gọi endpoint `/token` để làm mới, hệ thống có thể tạo **200 refresh requests** cho cùng một credential. Nếu authorization server thực hiện **refresh-token rotation**, request đầu có thể đổi refresh token cũ thành token mới; những request còn lại dùng refresh token cũ và nhận `invalid_grant`. Hệ quả là client vừa quá tải token endpoint, vừa có nguy cơ ghi đè hoặc đánh mất thông tin xác thực mới.

Giải pháp không phải đặt `synchronized` quanh mọi HTTP request, mà là phối hợp quá trình làm mới theo nguyên tắc **single-flight**: cùng một principal/tenant/client/scope được phép có **một refresh đang chạy** trong một phạm vi điều phối; các request khác chờ **cùng kết quả** hoặc dùng access token vừa được refresh. Khi cần mở rộng nhiều instance, phải giải quyết thêm **distributed coordination** và lưu refresh token xoay vòng an toàn.

Bài thuộc chương **Xác thực** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Chủ đề gắn với mục tiêu xây HTTP client tin cậy từ URI, header, method và response tới authentication, timeout, retry, connection pooling, quan sát và kiểm thử các tình huống mạng bất thường bằng Java, JDK HttpClient, Spring RestClient/WebClient và các transport khác. Ví dụ dùng **Java 17**, OAuth 2.0 và JUnit 5; những API/luồng xác thực của authorization server phải đối chiếu hợp đồng và phiên bản thực tế.

## 1. Phạm vi: access token, refresh token và credential identity

Trong tích hợp OAuth 2.0 dùng refresh token, phân biệt:

| Khái niệm | Vai trò | Không nên làm |
| --- | --- | --- |
| **Access token** | Gắn vào request resource bằng `Authorization: Bearer ...` | Lưu trong URL/query, log, metric labels |
| **Refresh token** | Credential dùng để xin access token mới qua token endpoint, nếu authorization server hỗ trợ | Gửi đến resource API hoặc dùng như Bearer access token |
| **`expires_in` / expiry** | Thời gian access token được dự kiến còn hiệu lực | Đợi đến đúng giây cuối rồi cho mọi request tự refresh |
| **Token scope/audience/resource** | Quyền và đích mà access token áp dụng | Dùng một token cho mọi origin/tenant |
| **Token endpoint** | Endpoint của authorization server cấp/đổi token | Gọi lại thông qua chính HTTP interceptor yêu cầu access token đó, tạo vòng đệ quy |
| **Resource server** | API kiểm tra Bearer token | Coi mọi `401` hoặc `403` là do token hết hạn |

### 1.1. Không phải mọi grant đều có refresh token

OAuth 2.0 **authorization code flow** (hoặc flow được server hỗ trợ) có thể cấp refresh token cho client. Ngược lại, trong **client credentials grant**, refresh token thường không được cấp/không cần thiết: ứng dụng lấy access token mới bằng client authentication và `grant_type=client_credentials`. Single-flight vẫn hữu ích để điều phối **việc lấy token mới**, nhưng không nên gọi thao tác này là refresh-token grant khi thực tế chỉ đang cấp lại token.

Các ví dụ bên dưới lấy tình huống **authorization server cấp refresh token và có thể rotation** làm chính. Với client credentials, thay `RefreshOperation` bằng thao tác xin access token mới; vẫn giữ nguyên nguyên tắc đồng bộ, timeout, cache và phân chia khóa.

### 1.2. Bảo mật bắt đầu từ việc chọn đúng khóa cache

Một khóa cache token cần đủ thông tin để **không trộn quyền của hai người dùng hoặc hai đối tác**. Tùy kiến trúc, thành phần có thể bao gồm:

- Authorization server/issuer và client registration ID.
- Tenant hoặc user/principal/account mà credential đại diện.
- Resource/audience, scope hoặc tập quyền liên quan đến access token.
- Loại grant và môi trường (production/staging), nếu cache được chia sẻ.

Không dùng raw access token/refresh token làm **tên metric label, Redis key lộ thiên hoặc log tag**. Có thể dùng một credential identifier không nhạy cảm, hoặc hash/key nội bộ có bảo vệ để phân biệt các entry. Không giả định token chỉ có một entry cho toàn ứng dụng nếu request của nhiều tenant có quyền khác nhau.

## 2. Sự cố “refresh storm” và race với token rotation

Một chuỗi lỗi phổ biến:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant P as Token provider sai
    participant AS as Authorization server
    A->>P: Token T0 đã hết hạn
    B->>P: Token T0 đã hết hạn
    C->>P: Token T0 đã hết hạn
    par Refresh riêng lẻ
        P->>AS: refresh_token=R0 (A)
        AS-->>P: access T1, refresh R1
    and
        P->>AS: refresh_token=R0 (B)
        AS-->>P: invalid_grant
    and
        P->>AS: refresh_token=R0 (C)
        AS-->>P: invalid_grant
    end
    Note over P: Nhiều request lỗi và có thể<br/>ghi đè credential nếu cập nhật sai
```

Nếu authorization server có **reuse detection**, việc dùng lại refresh token đã bị xoay vòng có thể khiến cả một token family/session bị thu hồi, tùy chính sách của server. Không coi `invalid_grant` trong cuộc đua là một tín hiệu để **thử lại cùng refresh token cũ liên tục**.

### 2.1. Kết quả mong muốn với single-flight

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant P as Single-flight token provider
    participant AS as Authorization server
    A->>P: getToken()
    P->>P: T0 gần hết hạn<br/>tạo inFlight refresh
    P->>AS: 1 lần refresh R0
    B->>P: getToken()
    P-->>B: Chờ cùng inFlight
    C->>P: getToken()
    P-->>C: Chờ cùng inFlight
    AS-->>P: T1 + R1
    P->>P: Lưu token set mới;<br/>complete shared result
    P-->>A: T1
    P-->>B: T1
    P-->>C: T1
    Note over P: Một lần refresh,<br/>ba request nhận kết quả
```

**Single-flight giới hạn số refresh đang chạy cho một key**, không giới hạn tổng HTTP requests đến resource server. Sau khi token mới được cấp, 200 resource requests vẫn có thể chạy đồng thời và cần connection pool, bulkhead/rate limit, deadline riêng.

## 3. Ba kiểu lỗi dễ bị trộn

| Tình huống | Ý nghĩa thường gặp | Hành động |
| --- | --- | --- |
| Access token gần `expiresAt` | Dự kiến sắp mất hiệu lực | Chủ động refresh sớm, coalesce cùng key |
| Resource server trả `401` + Bearer challenge `invalid_token` | Token bị từ chối; có thể do hết hạn, thu hồi hoặc signature/claim | Theo hợp đồng, cân nhắc refresh **một lần** rồi thử lại request an toàn |
| Resource server trả `403` / `insufficient_scope` | Thiếu quyền, không chỉ token cũ | Không refresh vô hạn; kiểm tra scope, authorization |
| Token endpoint trả OAuth `invalid_grant` | Refresh token không hợp lệ/hết hạn/đã bị thu hồi hoặc reuse/rotation conflict | Ngừng retry refresh token cũ; đánh giá cần reauthentication |
| Token endpoint trả `invalid_client` | Client authentication không hợp lệ | Sửa cấu hình/credential, không thác refresh |
| Token endpoint trả `429`, `502`, `503` | Quota/outage tạm thời | Backoff có jitter, `Retry-After`, retry budget và cooldown chung |
| Token endpoint bị connect/read timeout | Không có HTTP response đầy đủ | Outcome refresh có thể chưa xác định; không gửi lại refresh token rotation mù quáng |
| Resource API trả `200` nhưng JSON hỏng | Lỗi dữ liệu/decoder, không phải auth | Không refresh token chỉ vì parse body thất bại |
| User/logout/admin revoke credential | Token set không còn được phép dùng | Invalidate cache đúng key, chặn request sau revoke |

Phân biệt **`401` từ resource server** với **HTTP `400` và JSON `invalid_grant` từ token endpoint**. Chúng đi qua **hai HTTP calls khác nhau**; việc refresh thất bại là lỗi xác thực của client, không thể được che thành “resource trả 404” hoặc “không có dữ liệu”.

### 3.1. Bearer challenge có ngữ nghĩa riêng

Resource server có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

hoặc:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
```

`WWW-Authenticate` có thể chứa nhiều challenge và tham số theo cú pháp HTTP; **không dựa vào `body.contains("expired")`** hoặc một phép `String.contains` không kiểm soát để quyết định logic bảo mật. Khi cần parse chuẩn, dùng parser theo RFC 6750/RFC 9110 hoặc helper đã được kiểm thử trên các biến thể của đối tác. Nếu provider không phát challenge chuẩn, làm rõ contract của riêng đối tác thay vì refresh cho mọi `401`.

## 4. Làm mới trước hạn: expiry, leeway và jitter

Chờ đúng `expiresAt` mới refresh tạo ra một đợt request lỗi vào cùng thời điểm. Thông thường nên tính **refresh leeway**:

\[
\text{refreshIf}\quad now + \Delta \ge expiresAt
\]

Trong đó `\Delta` là khoảng đệm để bù độ trễ mạng, clock skew và thời gian request vẫn đang chạy. Ví dụ token TTL 10 phút, khoảng đệm 30 giây: khi token còn dưới 30 giây, những request mới ưu tiên lấy token mới qua single-flight.

| Tham số | Ví dụ | Giới hạn |
| --- | --- | --- |
| Token lifetime | 10 phút | Server có thể thu hồi trước hạn |
| Refresh leeway | 30 giây | Không được lớn hơn TTL hiệu dụng tới mức refresh liên tục |
| Refresh request timeout | 3 giây | Không thay deadline của caller |
| Failure cooldown | 1–5 giây theo loại lỗi | Không retry bão khi token server đang outage |
| Jitter | Vài giây trên mỗi credential entry | Giảm nhiều instance refresh cùng thời điểm |

**Không coi expiry trong JWT tự decode là nguồn xác thực duy nhất.** Client có thể dùng `expires_in`/metadata tin cậy từ authorization server để lên lịch; resource server mới có trách nhiệm kiểm tra chữ ký, issuer, audience, scope và trạng thái thu hồi. Client cũng phải dùng TLS, xác minh hostname và bảo vệ credential ở trạng thái lưu trữ.

### 4.1. Proactive refresh và lazy refresh

- **Lazy/on-demand:** khi request đến và token gần hết hạn thì một caller tạo refresh, các caller khác chờ. Không cần thêm scheduler riêng.
- **Proactive/scheduled:** token provider làm mới trước thời hạn ngay cả lúc không có request; hữu ích với latency nhạy cảm, nhưng cần **một scheduler shared**, jitter và stop-on-shutdown.
- **Hybrid:** background refresh khi gần hạn, request cũng có đường single-flight và fallback hợp lý nếu background chưa xong.

Không tạo `ScheduledExecutorService` mới trên mỗi request chỉ để “nhắc refresh sau 30 giây”, và không schedule cùng một credential lặp qua mỗi lần gọi method. Với ít traffic, lazy refresh thường đơn giản hơn.

## 5. Các bất biến của token coordinator tin cậy

Một coordinator quản lý **một credential key** cần duy trì:

1. Có tối đa **một refresh in flight** trong phạm vi process/coordinator.
2. Nếu token còn “fresh” đủ thời gian, dùng cache; không gọi token endpoint.
3. Nhiều callers đợi **cùng một công việc refresh**, nhưng mỗi caller có **future phụ thuộc riêng** để hủy một waiter không hủy refresh của tất cả.
4. Không giữ `synchronized` lock trong khi gửi HTTP, chờ I/O, parse JSON hoặc chạy callback của caller.
5. Trên thành công: kiểm tra token set mới, cập nhật cache **nguyên tử**, sau đó hoàn tất các waiters.
6. Trên lỗi: hoàn tất các waiters exceptionally, giải phóng trạng thái `inFlight`, áp cooldown/backoff; không giữ một future hỏng vĩnh viễn.
7. Khi nhận `401`: nếu request dùng token **cũ** nhưng cache đã có token **mới**, dùng token mới; không refresh lần thứ hai.
8. Không dùng access token đã hết hạn khi refresh lỗi, trừ hợp đồng có cơ chế riêng cho trường hợp đó.
9. Refresh-token rotation phải được cập nhật/persist **trước khi công bố token mới** cho request khác, theo durability cần thiết của hệ thống.
10. Một coordinator không làm thay distributed lock và compare-and-swap của nhiều processes.

```mermaid
flowchart TD
    A["Request cần access token"] --> B{"Cache còn fresh<br/>cho key này?"}
    B -->|Có| C["Trả cached access token"]
    B -->|Không| D{"Có inFlight refresh?"}
    D -->|Có| E["Chờ shared refresh<br/>qua dependent future riêng"]
    D -->|Không| F{"Đang cooldown<br/>hoặc cần reauth?"}
    F -->|Có| G["Fail fast có phân loại"]
    F -->|Không| H["Đăng ký một inFlight<br/>trong critical section"]
    H --> I["Gọi token endpoint<br/>ngoài lock"]
    I --> J{"Refresh thành công?"}
    J -->|Có| K["Validate, lưu rotated token,<br/>atomic cache update"]
    J -->|Không| L["Ghi failure/cooldown,<br/>không dùng stale token"]
    K --> M["Complete inFlight;<br/>đánh thức các waiters"]
    L --> M
    E --> M
```

## 6. Phản mẫu: refresh trong interceptor mà không phối hợp

```java
// PHẢN MẪU (sơ lược): mỗi request tự refresh khi thấy hết hạn.
String tokenForRequest() {
    if (cachedToken.isExpiringSoon()) {
        TokenSet fresh = tokenEndpoint.refresh(cachedToken.refreshToken());
        cachedToken = fresh;
    }
    return cachedToken.accessToken();
}
```

Nhiều threads đều có thể vượt qua `isExpiringSoon()` trước khi thread nào ghi `cachedToken`, rồi đồng thời dùng refresh token cũ. `volatile cachedToken` chỉ giúp visibility và atomic reference assignment; **không biến chuỗi “check → refresh → update” thành một thao tác nguyên tử**.

Một phản mẫu khác:

```java
// Cũng không nên: giữ lock xuyên HTTP network call.
synchronized String tokenForRequest() {
    if (expiring()) {
        cachedToken = httpRefreshBlocking(); // Có thể chờ nhiều giây.
    }
    return cachedToken.accessToken();
}
```

Đoạn này có thể tránh trùng refresh **trong một process**, nhưng mọi caller bị block trên monitor cả thời gian token endpoint chậm. Với event-loop hoặc callback thread, có thể tạo thread starvation; với refresh callback cố truy cập cùng state, còn có nguy cơ deadlock do thiết kế. Tách **quyết định ai refresh dưới lock ngắn** khỏi **I/O bất đồng bộ ngoài lock**.

## 7. Java 17: single-flight token provider bất đồng bộ

Ví dụ sau triển khai **coordinator của một credential key trong một JVM**, có:

- Cache access token và refresh token trong một snapshot bất biến.
- Refresh sớm khi sắp hết hạn.
- Một `CompletableFuture<TokenState>` nội bộ đóng vai trò single-flight.
- Các callers nhận **dependent future chỉ chứa access token**, không được cầm refresh token.
- `recoverAfterInvalidToken(...)` giúp chống nhiều request đồng loạt refresh lần thứ hai sau `401`.
- Cooldown ngắn khi refresh thất bại, tránh thác request tới token endpoint.

**Giới hạn:** ví dụ là **in-memory** và không tự bảo đảm durability của refresh-token rotation khi có nhiều pods hoặc restart. Phần lưu trữ có khóa phiên bản cần đặt trong `RefreshOperation`/repository chuyên dụng trước khi complete success.

### 7.1. Snapshot bất biến

```java
import java.time.Instant;
import java.util.Objects;

public record TokenState(
        String accessToken,
        String refreshToken,
        Instant expiresAt) {

    public TokenState {
        if (accessToken == null || accessToken.isBlank()
                || refreshToken == null || refreshToken.isBlank()) {
            throw new IllegalArgumentException(
                "Token credentials must be present");
        }
        Objects.requireNonNull(expiresAt, "expiresAt");
    }
}
```

Tập hợp **access token + refresh token + expiry** được thay cùng một lần dưới lock; không cập nhật ba mutable fields độc lập làm request nhìn thấy access token mới nhưng refresh token cũ. Với authorization server **không gửi refresh token mới** trong một lần đổi hợp lệ, `RefreshOperation` phải áp chính sách của server: giữ token cũ chỉ khi contract cho phép; nếu server có rotation thì **phải cập nhật giá trị mới**.

### 7.2. Coordinator hoàn chỉnh về đồng bộ trong một process

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;

public final class SingleFlightTokenProvider {
    @FunctionalInterface
    public interface RefreshOperation {
        // Phải trả token set hợp lệ, và persist rotation
        // theo chính sách durability TRƯỚC khi hoàn tất thành công.
        CompletionStage<TokenState> exchange(TokenState previous);
    }

    private final Object monitor = new Object();
    private final RefreshOperation refresh;
    private final Clock clock;
    private final Duration leeway;
    private final Duration failureCooldown;

    private TokenState current;
    private CompletableFuture<TokenState> inFlight;
    private Throwable lastFailure;
    private Instant retryNotBefore = Instant.MIN;

    public SingleFlightTokenProvider(
            TokenState initial,
            RefreshOperation refresh,
            Clock clock,
            Duration leeway,
            Duration failureCooldown) {
        this.current = Objects.requireNonNull(initial);
        this.refresh = Objects.requireNonNull(refresh);
        this.clock = Objects.requireNonNull(clock);
        this.leeway = Objects.requireNonNull(leeway);
        this.failureCooldown =
            Objects.requireNonNull(failureCooldown);
        if (leeway.isNegative()
                || failureCooldown.isNegative()) {
            throw new IllegalArgumentException("Negative durations");
        }
    }

    /** Dùng trước khi gửi request tới resource server. */
    public CompletableFuture<String> accessToken() {
        return obtain(false, null);
    }

    /** Dùng sau khi resource server từ chối token cũ. */
    public CompletableFuture<String> recoverAfterInvalidToken(
            String rejectedAccessToken) {
        Objects.requireNonNull(rejectedAccessToken);
        return obtain(true, rejectedAccessToken);
    }

    private CompletableFuture<String> obtain(
            boolean after401, String rejectedToken) {
        CompletableFuture<TokenState> shared;
        TokenState basis;

        synchronized (monitor) {
            TokenState snapshot = current;
            Instant now = clock.instant();

            if (after401) {
                // Nếu thread khác đã đổi T0 -> T1, tận dụng T1.
                if (!snapshot.accessToken().equals(rejectedToken)
                        && snapshot.expiresAt().isAfter(now)) {
                    return CompletableFuture.completedFuture(
                        snapshot.accessToken());
                }
            } else if (snapshot.expiresAt()
                    .isAfter(now.plus(leeway))) {
                return CompletableFuture.completedFuture(
                    snapshot.accessToken());
            }

            if (inFlight != null) {
                // Cancel future của MỘT caller không cancel shared work.
                return inFlight.thenApply(TokenState::accessToken);
            }

            if (now.isBefore(retryNotBefore)) {
                return CompletableFuture.failedFuture(
                    new IllegalStateException(
                        "Token refresh is in cooldown",
                        lastFailure));
            }

            shared = new CompletableFuture<>();
            inFlight = shared;
            basis = snapshot;
        }

        // Không gọi token endpoint khi đang giữ monitor.
        try {
            CompletionStage<TokenState> remote =
                Objects.requireNonNull(refresh.exchange(basis));
            remote.whenComplete((fresh, failure) ->
                finishRefresh(shared, fresh, failure));
        } catch (RuntimeException failure) {
            finishRefresh(shared, null, failure);
        }
        return shared.thenApply(TokenState::accessToken);
    }

    private void finishRefresh(
            CompletableFuture<TokenState> shared,
            TokenState fresh,
            Throwable failure) {
        Throwable cause = unwrap(failure);
        if (cause == null &&
                (fresh == null || !fresh.expiresAt()
                    .isAfter(clock.instant().plus(leeway)))) {
            cause = new IllegalStateException(
                "Token response has insufficient lifetime");
        }

        synchronized (monitor) {
            if (cause == null) {
                current = fresh;
                lastFailure = null;
                retryNotBefore = Instant.MIN;
            } else {
                lastFailure = cause;
                retryNotBefore = clock.instant().plus(failureCooldown);
            }
            if (inFlight == shared) {
                inFlight = null;
            }
        }

        // Complete NGOÀI monitor: caller callbacks có thể chạy ngay.
        if (cause == null) {
            shared.complete(fresh);
        } else {
            shared.completeExceptionally(cause);
        }
    }

    private static Throwable unwrap(Throwable failure) {
        Throwable current = failure;
        while (current instanceof CompletionException
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}
```

**Điểm chính về concurrency:** một thread đăng ký `inFlight` dưới monitor; các thread khác vào cùng monitor và nhận dependent future. Request refresh chạy **sau khi rời critical section**. Khi thành công, snapshot được cập nhật trước khi shared future hoàn tất; caller nhận access token mới. Vì callers không nhận `inFlight` trực tiếp, việc hủy `tokenFuture.cancel(true)` của một request **không tự hủy refresh phục vụ request khác**.

### 7.3. Ranh giới chưa được thay bằng sample code

1. **Mỗi instance provider chỉ chứa một credential key**. Dịch vụ nhiều users/tenants cần registry có phân vùng và TTL/eviction an toàn; không trộn hai refresh tokens trong một bean.
2. `failureCooldown` chỉ chặn tạm thời. Với `invalid_grant`, cần trạng thái **permanent reauthentication required** hoặc invalidate entry theo policy; không lặp lại cùng refresh token vĩnh viễn sau mỗi cooldown.
3. `refresh.exchange(...)` là abstraction phải thực thi HTTP token endpoint, parse JSON, xử lý retry/timeout và **lưu rotation nếu cần**. Nó không được log secret và không được gọi đệ quy qua authentication filter của resource client.
4. Example giả định token luôn có refresh token, không dành cho `client_credentials` thuần; với grant đó, dùng provider cấp access token riêng.
5. `Clock` giúp unit test bằng đồng hồ giả; việc so sánh thời gian và leeway vẫn cần xử lý clock skew/JWT TTL phù hợp authorization server.
6. Source refresh có thể tiếp tục chạy khi các request waiting đã timeout. Điều đó có thể hợp lý để phục vụ callers khác; tuy nhiên phải có **deadline/timeout riêng của refresh** để không giữ `inFlight` mãi.
7. Token endpoint có thể trả lại access token với cùng chuỗi ký tự (tùy server); resource request chỉ được retry **một lần** sau một refresh attempt, không dựa vào việc token string có thay đổi hay không.
8. Lưu snapshot trong bộ nhớ là **không đủ** cho refresh-token rotation khi có restart/nhiều pods; phải chọn ownership/persistence trước khi triển khai.

## 8. Endpoint refresh: HTTP riêng, body form-encoded và xử lý lỗi

Với OAuth 2.0 refresh token grant, request thường có dạng:

```http
POST /oauth2/token HTTP/1.1
Host: auth.partner.example
Authorization: Basic <client-credentials-redacted>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<url-encoded-secret>
```

**Chỉ gửi request qua HTTPS đã xác minh hostname và trust chain**. Không đưa refresh token vào URL query; không log header `Authorization` hoặc body form của token endpoint. Một authorization server có thể yêu cầu `client_secret_basic`, `private_key_jwt`, mTLS, public-client PKCE hoặc một hình thức client authentication khác — phải theo registration thực tế, không cố áp dụng Basic mọi nơi.

### 8.1. Ví dụ client refresh bằng JDK HttpClient

Phần sau minh họa form encoding, client authentication Basic theo convention OAuth 2.0 và timeout. Token JSON cần được parse bằng JSON library, **không dùng regex trên raw body**.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class RefreshHttpTransport {
    private final HttpClient tokenHttpClient;
    private final URI tokenEndpoint;
    private final String clientId;
    private final String clientSecret;

    public RefreshHttpTransport(
            HttpClient tokenHttpClient, URI tokenEndpoint,
            String clientId, String clientSecret) {
        if (!"https".equalsIgnoreCase(tokenEndpoint.getScheme())) {
            throw new IllegalArgumentException(
                "Token endpoint must use HTTPS");
        }
        this.tokenHttpClient = tokenHttpClient;
        this.tokenEndpoint = tokenEndpoint;
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public CompletableFuture<HttpResponse<String>> exchange(
            String refreshToken) {
        String form = "grant_type=refresh_token&refresh_token="
            + encode(refreshToken);
        String basic = encode(clientId) + ":" + encode(clientSecret);
        String authorization = "Basic "
            + Base64.getEncoder().encodeToString(
                basic.getBytes(StandardCharsets.UTF_8));

        HttpRequest request = HttpRequest.newBuilder(tokenEndpoint)
            .timeout(Duration.ofSeconds(3))
            .header("Content-Type",
                "application/x-www-form-urlencoded")
            .header("Accept", "application/json")
            .header("Authorization", authorization)
            .POST(HttpRequest.BodyPublishers.ofString(form))
            .build();

        return tokenHttpClient.sendAsync(
            request, HttpResponse.BodyHandlers.ofString());
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
```

Trong ví dụ, `encode` cũng được áp dụng cho client ID/secret trước khi mã hóa Basic theo quy ước `client_secret_basic` của RFC 6749. Với một token endpoint yêu cầu hình thức xác thực khác, **không** dùng code này nguyên trạng. `HttpClient` dành cho token endpoint nên là instance được cấu hình/tái sử dụng và **không gắn lại chính interceptor đang gọi provider**, để tránh đệ quy vô hạn.

### 8.2. Xử lý token response và rotation

Response thành công minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<new-refresh-token-if-rotated>"
}
```

Parser/`RefreshOperation` cần:

1. Yêu cầu **status và Content-Type hợp lệ**; không coi mọi HTTP `200` là token JSON đúng.
2. Validate `access_token` nonblank, `token_type` phù hợp Bearer và `expires_in` theo hợp đồng; tính `expiresAt` dựa trên một thời điểm có kiểm soát và leeway.
3. Nếu `refresh_token` mới có mặt, **thay nguyên tử** refresh token cũ. Nếu không có, giữ token cũ **chỉ khi quy tắc server cho phép**.
4. Nếu có persistent store, mã hóa credential ở trạng thái lưu; ghi rotated token với version/fencing trước khi công bố success.
5. Trên HTTP `400` + `invalid_grant`, đánh dấu credential cần xử lý/reauthorize; không tự retry với `refresh_token` cũ vô hạn.
6. Trên `429`/`503`, dùng shared cooldown/backoff và `Retry-After` theo deadline; không cho 200 request khác tạo 200 retry.
7. Giới hạn kích thước response/error body, redaction và retention; ví dụ `BodyHandlers.ofString()` **chưa có size cap** nên production phải bổ sung.
8. Nếu bị timeout sau khi authorization server **đã rotate** nhưng trước khi client nhận token mới, client có thể **mất refresh token hợp lệ**. Đây là một trạng thái không xác định cần cơ chế khôi phục/reauthorization theo nhà cung cấp, không “cứ retry R0 đến khi thành công”.

**Lưu ý:** Access token và refresh token là **bí mật**; ngay cả sample response trên cũng dùng placeholder. Không bật `FULL` body logging của HTTP client trên token endpoint.

### 8.3. Parse token response có validation rõ

Ví dụ Jackson này minh họa đường **success response** sau khi transport đã xác nhận HTTP `200`, giới hạn body và `Content-Type` phù hợp. Khi authorization server cho phép reuse refresh token nếu response không có field mới, `retainOldRefreshToken` mới được bật; với server đòi rotation, phải yêu cầu field mới.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.time.Clock;
import java.time.Instant;

public final class OAuthTokenParser {
    private final ObjectMapper mapper = new ObjectMapper();

    public TokenState parseSuccess(
            String body, TokenState previous, Clock clock,
            boolean retainOldRefreshToken) throws IOException {
        // Caller phải áp size cap trước khi chuyển body vào đây.
        JsonNode root = mapper.readTree(body);
        if (root == null || !root.isObject()) {
            throw new IOException("Invalid token response shape");
        }

        JsonNode access = root.path("access_token");
        JsonNode type = root.path("token_type");
        JsonNode ttl = root.path("expires_in");
        if (!access.isTextual() || access.asText().isBlank()
                || !type.isTextual()
                || !"Bearer".equalsIgnoreCase(type.asText())
                || !ttl.isIntegralNumber()
                || !ttl.canConvertToLong()
                || ttl.longValue() <= 0) {
            throw new IOException(
                "Token response missing required fields");
        }

        JsonNode rotated = root.path("refresh_token");
        String refreshToken;
        if (rotated.isTextual() && !rotated.asText().isBlank()) {
            refreshToken = rotated.asText();
        } else if (retainOldRefreshToken) {
            refreshToken = previous.refreshToken();
        } else {
            throw new IOException(
                "Expected rotated refresh token but none returned");
        }

        Instant expiresAt = clock.instant()
            .plusSeconds(ttl.longValue());
        return new TokenState(
            access.asText(), refreshToken, expiresAt);
    }
}
```

`expires_in` theo OAuth là thời gian tồn tại tính bằng giây. Khi triển khai, nên đặt **trần TTL hợp lý** và xử lý giá trị không thể biểu diễn bằng `Instant`, tránh overflow hoặc độ lệch bất thường. Nếu hợp đồng chỉ cấp access token không có `expires_in`, phải dùng phương pháp xác định expiry khác đã được thỏa thuận; không giả định lifetime vô hạn.

Response lỗi của token endpoint phải đi vào parser **lỗi OAuth riêng**, không gọi `parseSuccess` rồi thông báo chung “JSON missing fields”. Đặc biệt `invalid_grant`, `invalid_client` khác `429/503` về khả năng phục hồi.

## 9. Khi hàng trăm resource requests cùng nhận 401

Proactive expiry giúp giảm lỗi nhưng không ngăn được hoàn toàn `401`. Token có thể bị thu hồi trước hạn hoặc resource server có clock/policy khác. Một kịch bản phổ biến:

1. Request A, B, C đều lấy access token `T0` từ cache, gửi resource GET.
2. Resource server trả `401 invalid_token` cho cả ba.
3. A vào `recoverAfterInvalidToken(T0)` và bắt đầu refresh.
4. B/C vào cùng lúc và chờ **inFlight**, không tạo refresh riêng.
5. Authorization server trả `T1`; A/B/C có thể retry đúng **một lần** (nếu GET/contract cho phép).
6. Request D đến muộn vẫn cầm `T0`, nhưng provider đã có `T1`: `recoverAfterInvalidToken(T0)` trả ngay `T1` mà **không refresh lần nữa**.

```mermaid
sequenceDiagram
    participant A as Request A (T0)
    participant B as Request B (T0)
    participant C as Request C (T0)
    participant P as Token provider
    participant AS as Authorization server
    A-->>P: 401 invalid_token cho T0
    P->>AS: Refresh R0 duy nhất
    B-->>P: 401 invalid_token cho T0
    Note over P: B đợi inFlight
    AS-->>P: Access T1 + Refresh R1
    P-->>A: T1
    P-->>B: T1
    C-->>P: 401 invalid_token cho T0 (đến muộn)
    P-->>C: T1 từ cache, không refresh
```

**Không refresh trên mọi `401` vô điều kiện.** Tùy hợp đồng, `401` có thể do thiếu header, token không đúng audience, signature không hợp lệ, client credential sai hoặc cách resource server tạo challenge. Refresh chỉ có ý nghĩa khi có căn cứ rằng token cũ cần được thay và request có thể retry an toàn.

### 9.1. Ví dụ JDK HttpClient retry một GET sau invalid_token

Adapter sau gửi tối đa **hai network attempts** đến resource endpoint: một GET ban đầu, và một GET sau refresh/reuse token mới nếu thấy challenge đã được hợp đồng định nghĩa.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class BearerGetGateway {
    private final HttpClient resourceHttp;
    private final SingleFlightTokenProvider provider;

    public BearerGetGateway(
            HttpClient resourceHttp,
            SingleFlightTokenProvider provider) {
        this.resourceHttp = resourceHttp;
        this.provider = provider;
    }

    public CompletableFuture<HttpResponse<String>> get(URI approvedUri) {
        return provider.accessToken().thenCompose(oldToken ->
            send(approvedUri, oldToken).thenCompose(first -> {
                if (!hasExpectedInvalidTokenChallenge(first)) {
                    return CompletableFuture.completedFuture(first);
                }
                // Retry đúng một lần; nếu lại 401 thì trả 401,
                // KHÔNG gọi lại get() hoặc recover đệ quy.
                return provider.recoverAfterInvalidToken(oldToken)
                    .thenCompose(newToken ->
                        send(approvedUri, newToken));
            }));
    }

    private CompletableFuture<HttpResponse<String>> send(
            URI uri, String accessToken) {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .header("Accept", "application/json")
            .GET()
            .build();
        return resourceHttp.sendAsync(
            request, HttpResponse.BodyHandlers.ofString());
    }

    private static boolean hasExpectedInvalidTokenChallenge(
            HttpResponse<?> response) {
        if (response.statusCode() != 401) {
            return false;
        }
        // Minh họa CONTRACT CỐ ĐỊNH của test:
        // RFC challenge thực có thể thêm realm/scope/parameters.
        return response.headers()
            .allValues("WWW-Authenticate").stream()
            .anyMatch(value -> value.trim().equalsIgnoreCase(
                "Bearer error=\"invalid_token\""));
    }
}
```

**Giới hạn và điều kiện áp dụng:**

- `hasExpectedInvalidTokenChallenge` chỉ nhận dạng **một dạng challenge chính xác để minh họa**. Production phải dùng parser Bearer challenge đầy đủ, có test nhiều attributes/challenges, hoặc một error contract đã xác minh. Không dùng `String.contains("expired")` trên error body.
- `resourceHttp` phải được cấu hình **không redirect tự động sang origin không tin cậy**, vì Bearer header không được chuyển sang host sai. Ví dụ khởi tạo `HttpClient.newBuilder().followRedirects(HttpClient.Redirect.NEVER).build()`.
- `approvedUri` phải đến từ base URL allowlist và URI builder an toàn; không chuyển Bearer token tới URI tùy ý từ user (SSRF/credential exfiltration).
- Body `ofString` chỉ dành cho response nhỏ; production cần giới hạn kích thước cả success/error body và kiểm tra JSON schema.
- Ví dụ chỉ retry **GET**, không cung cấp lại method POST/PATCH tùy ý. Với phương thức ghi có side effect, phải có idempotency và body replayability contract trước khi retry.
- HTTP `403`, `429`, `503` không bị coi là lời yêu cầu refresh token. Không tạo vòng “refresh → retry → refresh” vô hạn.
- Resource request và token refresh có timeout riêng; cần thêm **deadline tổng** để cả lượt refresh + retry không vượt SLA.

## 10. Nhiều pods/instances: single-flight trong JVM là chưa đủ

Mỗi Spring Boot pod có một `SingleFlightTokenProvider` in-memory. Nếu 10 pods cùng giữ refresh token `R0`, tất cả có thể cùng thấy token hết hạn và mỗi pod thực hiện **một refresh**, tổng **10 refresh requests**. Với token rotation, đây vẫn là race nguy hiểm.

```mermaid
flowchart TD
    A["Pod A: token near expiry"] --> L["Distributed coordinator<br/>lock/lease + fencing"]
    B["Pod B: token near expiry"] --> L
    C["Pod C: token near expiry"] --> L
    L --> D{"Ai giữ ownership hợp lệ?"}
    D -->|Một leader| E["Đọc token set + version<br/>từ authoritative store"]
    E --> F["Refresh token endpoint"]
    F --> G["Persist rotated token<br/>và tăng version nguyên tử"]
    G --> H["Các pod reload state mới"]
    D -->|Các pod còn lại| I["Đợi/đọc lại store<br/>theo deadline"]
    I --> H
```

### 10.1. Quy trình phối hợp distributed an toàn hơn

1. Xác định **credential key** theo tenant/client/audience/scope để khóa không chặn lẫn nhau giữa các identity khác.
2. Pod thấy token cần refresh sẽ kiểm tra lại shared cache/store có phiên bản mới chưa.
3. Pod xin **distributed lease/lock** với fencing token hoặc cơ chế compare-and-swap phù hợp.
4. Sau khi sở hữu lock, **đọc lại** token set + version: pod khác có thể đã refresh trước lúc lock được cấp.
5. Chỉ owner hợp lệ mới gửi refresh request với refresh token hiện tại.
6. Khi authorization server trả rotated refresh token, owner phải **persist encrypted new token + expiry + version atomically** rồi mới phát thông báo để pods dùng access token mới.
7. Pod khác chờ có giới hạn hoặc reload khi version tăng; không tự gửi refresh song song khi vẫn có owner hoạt động.
8. Khi lock owner chết hoặc timeout, dùng lease expiry/fencing và chính sách **outcome unknown** để quyết định bước phục hồi; không mù quáng dùng R0 lại.

### 10.2. CAS là cần thiết nhưng không đủ một mình

Ví dụ kho lưu trữ có optimistic version:

```sql
UPDATE oauth_credentials
SET access_token_ciphertext = :new_access,
    refresh_token_ciphertext = :new_refresh,
    expires_at = :new_expiry,
    version = version + 1
WHERE credential_key = :key
  AND version = :expected_version;
```

Nếu số rows updated là `0`, nghĩa là phiên bản đã thay đổi: actor không được ghi đè token set mới. Tuy nhiên, **CAS ở bước ghi không ngăn hai pods đã gửi `R0` đồng thời đến authorization server**. Lúc đó refresh token có thể đã bị rotate/revoked. Vì vậy cần kiểm soát **quyền gọi token endpoint trước khi gửi**, và CAS/fencing cho quyền ghi sau response.

### 10.3. Lease expiration và crash sau rotation là vấn đề khó

Một owner có thể:

- Gọi authorization server và server **đã rotate R0 → R1**.
- Bị timeout/crash **trước khi ghi R1** vào shared store.
- Pod khác nhận lease mới nhưng shared store vẫn chỉ có `R0`.

Không có local `synchronized`, Redis lock hay DB CAS nào tự đảo ngược việc authorization server đã rotate. Cần chuẩn bị **recovery contract**: provider có hỗ trợ overlap/grace period/idempotent refresh/refresh-token reuse detection handling không; có thể reauthorize, nhận lại credential mới hoặc tra cứu trạng thái phiên nếu được phép không.

**Không hứa “exactly once refresh across distributed system” chỉ bằng lock có TTL.** Network timeout có thể để lại trạng thái không xác định ở authorization server. Chọn timeout/lease renewal/fencing hợp lý, giám sát rotation failures và có quy trình khôi phục vận hành.

### 10.4. Cô lập tenant, mã hóa và persistence

- Refresh token lưu trong secret store/database được **mã hóa khi lưu (encryption at rest)**, hạn chế quyền truy cập và audit.
- Không dùng refresh token rõ dạng làm Redis key, log, error message, tracing span hoặc correlation ID.
- Định danh khóa cần có principal/tenant/client registration/issuer/audience/scope phù hợp.
- Không cache chung access token của admin với token user thường; không cho credential tenant A được đọc từ token registry của tenant B.
- Với user logout/revocation, phải **invalidate shared store và local caches**; TTL cũ không phải lý do tiếp tục gửi token đã bị thu hồi.
- Định nghĩa ownership khi scale down/rolling deploy và khi hai app versions xử lý token format khác nhau.

## 11. Refresh lỗi: cooldown, retry và “đừng đánh bão token endpoint”

Một authorization server bị quá tải có thể trả `429` hoặc `503`. Nếu mỗi caller lập tức thử refresh lại sau lỗi đầu tiên, single-flight chỉ coalesce **các cuộc gọi đang trùng thời gian**, chứ chưa chắc giảm được **chuỗi refresh liên tiếp**.

Ví dụ: refresh A thất bại sau 20 ms, `inFlight` bị xóa; 200 requests đợi xong cùng nhận lỗi rồi retry ngay tại service. Nếu không có cooldown, nhiều đợt refresh có thể bắt đầu liên tục.

### 11.1. Chính sách tối thiểu cho refresh owner

| Loại lỗi | Chính sách gợi ý |
| --- | --- |
| `invalid_grant` | Không retry cùng refresh token; đánh dấu cần reauthentication/đối soát |
| `invalid_client` | Chặn refresh cho credential sai, cảnh báo cấu hình/secret |
| HTTP `429` + `Retry-After` | Tôn trọng thời gian server yêu cầu, nếu quá deadline thì fail fast |
| HTTP `503` | Bounded retry với jitter/budget hoặc cooldown chia sẻ |
| Timeout chưa biết server có rotate token chưa | Thận trọng hơn retry GET thông thường; xem policy của authorization server |
| JSON token response sai schema | Lỗi hợp đồng/token parser; không retry liên tục |
| TLS certificate/hostname mismatch | Lỗi cấu hình; không bỏ TLS validation hoặc retry bão |
| Caller đã cancel | Không tạo resource retry mới; refresh shared có thể vẫn phục vụ callers khác |

Trong sample `SingleFlightTokenProvider`, `failureCooldown` là một mức chặn đơn giản dùng chung cho credential key. Production nên điều chỉnh theo loại lỗi, cho phép ghi nhận trạng thái **reauth required**, dùng exponential backoff có jitter, max attempts, token-endpoint rate limit và circuit breaker khi có nhiều credential keys.

### 11.2. Cẩn thận với Retry-After

`Retry-After` có thể chứa số giây hoặc HTTP-date:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 30 Nov 2035 12:00:00 GMT
```

Header trên là dữ liệu từ server cần validate, giới hạn thời gian và đồng hồ. Nếu refresh endpoint yêu cầu chờ 10 giây mà caller còn deadline 2 giây, **không** giảm delay thành 2 giây để gửi lại sớm; trả lỗi chờ/không có token hợp lệ, để ý định khác có thể khởi động lại theo policy sau.

Không đánh đồng HTTP `429` ở token endpoint với `429` ở resource API; chúng có quota và tác dụng khác nhau. Metric nên phân biệt rõ `dependency=authorization-server` và `dependency=orders-api`.

### 11.3. Đừng retry lồng nhau

Nếu token HTTP transport tự retry ba lần, `RefreshOperation` lại retry ba lần, outer service cũng gọi `provider.accessToken()` ba lần, một credential có thể tạo nhiều request refresh hơn dự kiến. Xác định **một owner retry cho việc refresh**, giới hạn attempts, total deadline và budget, đồng thời kiểm kê retry mặc định của SDK/Feign/OkHttp/gateway.

## 12. Spring WebClient: chèn Bearer token bằng filter không blocking

Trong Spring WebFlux, có thể inject `SingleFlightTokenProvider` vào `ExchangeFilterFunction` để mỗi request chờ access token hợp lệ qua `Mono.fromFuture(...)`. Đây là **chèn token trước request**, không phải automatic retry sau `401`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
public class PartnerWebClientAuthentication {
    @Bean("partnerResourceWebClient")
    WebClient partnerResourceWebClient(
            WebClient.Builder builder,
            SingleFlightTokenProvider provider) {

        ExchangeFilterFunction bearerFilter = (request, next) ->
            Mono.fromFuture(provider.accessToken())
                .flatMap(accessToken -> {
                    ClientRequest authenticated =
                        ClientRequest.from(request)
                            .headers(headers ->
                                headers.setBearerAuth(accessToken))
                            .build();
                    return next.exchange(authenticated);
                });

        return builder
            .baseUrl("https://api.partner.example")
            .filter(bearerFilter)
            .build();
    }
}
```

Ưu điểm: không gọi `block()` trên event-loop để chờ refresh; các callers có thể share in-flight work và chỉ request context của chúng nhận access token cần dùng. Cần chú ý:

1. Token endpoint **dùng transport/HTTP client khác, không đi qua bearerFilter này**. Nếu không, `refresh.exchange` có thể gọi lại filter rồi chờ chính nó, gây deadlock/recursion.
2. Không tự gắn default Authorization toàn cục chứa token có thể thay đổi. Filter đặt `Authorization` theo **request và credential key**.
3. Nếu có nhiều tenants, lookup provider đúng key từ authenticated caller context; ví dụ bean phía trên chỉ phù hợp **một credential key/partner**.
4. Không đặt `retryWhen` chung không filter sau `retrieve` rồi vô tình retry `401`/`403`/`invalid_grant` hoặc POST có side effect.
5. Nếu cần retry `401`, xử lý **trong adapter của operation replayable**: nhận challenge, release body/response đúng cách, gọi `recoverAfterInvalidToken`, gửi lại **tối đa một lần**, với deadline.
6. `Mono.fromFuture` có thể hủy future wrapper khi downstream cancel; code provider trả **dependent future** nên một caller không trực tiếp cancel single-flight refresh.

### 12.1. Tích hợp WebClient với refresh sau 401

Không phải mọi request có thể gửi lại: multipart upload từ stream một lần, POST thanh toán hoặc PATCH biến đổi trạng thái cần hợp đồng riêng. Dưới đây là **phác thảo logic cho GET**, không phải filter dùng chung mọi method:

```text
GET resource với token T0
    |
    +-- 200/4xx/5xx khác: phân loại response như bình thường
    |
    +-- 401 invalid_token theo contract:
          provider.recoverAfterInvalidToken(T0)
              |
              +-- dùng T1 (có thể từ cache do request khác đã refresh)
              +-- GET lại đúng một lần
              +-- 401 lần hai: trả lỗi, KHÔNG refresh đệ quy
```

Với `exchangeToMono` hoặc `ClientResponse` của WebClient, cần tiêu thụ hoặc release error body theo API trước khi bỏ response và phát request mới. Không giữ response/`DataBuffer` từ attempt cũ trong khi mở attempt thứ hai; xử lý leak và body limit.

## 13. RestClient và OpenFeign: caller blocking cũng cần single-flight

`RestClient`, `RestTemplate` và Feign sync dùng request processing trên threads blocking. Logic token cache vẫn phải **dùng chung giữa các request**; không tạo provider/lock mới trong interceptor mỗi lần, vì như vậy single-flight không có hiệu lực.

### 13.1. RestClient: lấy token rồi truyền qua per-request header

Trong một service imperative với thread/executor được quản lý:

```java
import java.util.concurrent.TimeUnit;

public OrderDto getOrderBlocking(String id) throws Exception {
    String token;
    try {
        token = tokenProvider.accessToken()
            .get(2, TimeUnit.SECONDS);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw ex;
    }

    return partnerRestClient.get()
        .uri("/v1/orders/{id}", id)
        .headers(headers -> headers.setBearerAuth(token))
        .retrieve()
        .body(OrderDto.class);
}
```

`tokenProvider` và `partnerRestClient` là beans dùng chung theo credential/partner; `OrderDto` là DTO của ứng dụng. Đây là method minh họa; exception handling cần thêm `TimeoutException`, `ExecutionException`, HTTP status mapping, overall deadline và cancellation policy. `get(2,SECONDS)` **chỉ giới hạn caller chờ future**, không bảo đảm I/O refresh đã dừng; refresh HTTP vẫn cần timeout riêng.

Không dùng cách gọi blocking này trên Reactor Netty event-loop. Với WebClient reactive, dùng `Mono.fromFuture(...)` như phần trước. Không sử dụng `RestClient.Builder` mutable để thay global `Authorization` trong lúc nhiều threads cùng gọi API.

### 13.2. OpenFeign: không refresh độc lập trong mỗi RequestInterceptor

Feign `RequestInterceptor` là vị trí thông dụng để thêm token, nhưng `apply(RequestTemplate)` là synchronous callback. Nếu mọi thread vào interceptor rồi cùng gọi `tokenEndpoint.refresh()`, sẽ sinh refresh storm. Nếu interceptor cần lấy token mới, gọi **shared coordinator**, không tạo HTTP client hay refresh token cache riêng.

Tuy nhiên:

- Chờ `CompletableFuture` trong interceptor là **blocking**, cần bounded worker/timeout và xử lý interruption phù hợp.
- `ErrorDecoder` phân loại `401`, `403`, `429` và `503` theo contract; **không** tự refresh + retry không giới hạn trong `decode(...)`.
- Feign `Retryer` và SDK/gateway có thể đã retry, cần kiểm kê tổng attempts.
- Sau `401`, chỉ replay request nếu method/body/idempotency cho phép và có cơ chế cập nhật Authorization chính xác.

### 13.3. Spring Security OAuth2AuthorizedClientManager

Trong ứng dụng Spring Security OAuth2 Client, `OAuth2AuthorizedClientManager` và các provider tích hợp có thể xử lý một phần vòng đời access token/refresh token theo authorized-client registration và principal. Khi dùng framework này, **ưu tiên kiểm tra hành vi và repository/service thật** thay vì viết lại toàn bộ token protocol.

**Không tự giả định framework bảo đảm single-flight toàn JVM hoặc nhiều pods.** Cần xác minh theo version, authorized-client storage và concurrency test: nhiều threads/pods cùng refresh một authorized client có dùng refresh token cũ song song không; refresh-token rotation có persist atomically không; khi `invalid_grant` thì authorized client có bị xóa/invalidate đúng không.

Nếu framework đã triển khai coordination đủ yêu cầu, không tạo một coordinator thứ hai với state khác nhau. Nếu chưa đủ, bổ sung đúng ranh giới storage/lock và test.

## 14. Deadline, cancellation và bao lâu một caller được phép chờ

Một caller cần token hợp lệ nhưng authorization server chậm. Có ba đồng hồ độc lập:

| Đồng hồ | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Token refresh HTTP timeout** | Một lần gọi token endpoint | 3 giây |
| **Caller wait timeout** | Một request chờ shared refresh | 1 giây |
| **Overall business deadline** | Lấy token + resource API + retry/backoff | 5 giây |

Một request có overall deadline 1 giây **không nên chờ refresh 3 giây** rồi mới gửi GET. Ngược lại, khi caller A hết deadline và hủy dependent future, caller B vẫn có thể cần refresh đang chạy; không để A **cancel shared inFlight** phục vụ B.

### 14.1. Ai sở hữu cancellation?

```mermaid
flowchart TD
    A["Caller A (deadline 1s)"] --> FA["Dependent future A"]
    B["Caller B (deadline 5s)"] --> FB["Dependent future B"]
    FA --> S["Shared refresh future<br/>owned by token provider"]
    FB --> S
    S --> H["Token HTTP exchange<br/>owned by provider"]
    A -. "Cancel A only" .-> FA
    C["Provider lifecycle/shutdown"] -. "Cancel/close according to policy" .-> H
```

Với `SingleFlightTokenProvider` ở phần 7, mỗi caller nhận future tạo từ `inFlight.thenApply(...)`. Cancel future của A **không tự cancel `inFlight`**. Tuy nhiên, cancellation này cũng không tự ngừng callback/HTTP request gốc; provider phải quản lý timeout, connection, lifecycle và recovery khi token endpoint đã rotate nhưng response mất.

### 14.2. Hạn chế queue chờ token

Single-flight có thể giảm refresh HTTP requests xuống một, nhưng nếu 100.000 resource requests cùng xếp hàng chờ token thì vẫn có thể giữ nhiều futures, request contexts, memory và open connections khác. Tầng admission cần:

- Giới hạn **in-flight logical operations** và request queue.
- Từ chối/throttle khi downstream auth server outage thay vì giữ hàng chờ vô hạn.
- Dừng chờ khi caller cancel/deadline hết; không gửi resource API khi không còn người cần.
- Không chờ token với `CompletableFuture.join()` trên event-loop thread.
- Tách token endpoint pool/timeout/limits khỏi resource endpoint khi cần isolation để tránh deadlock do pool bão hòa.

## 15. Refresh thành công không đồng nghĩa request cũ có thể retry an toàn

Ngay cả sau khi có token mới, **HTTP method/body và trạng thái nghiệp vụ** vẫn quyết định liệu request có thể gửi lại:

| Method/tình huống | Có nên gửi lại sau `401 invalid_token`? | Điều kiện |
| --- | --- | --- |
| GET thuần đọc | Thường có thể **một lần** | Đúng URI/authorization, còn deadline và quota |
| HEAD | Có thể một lần | Đối tác cho phép và có token mới |
| PUT với biểu diễn ổn định | Có thể theo contract | Giữ `If-Match`/ETag, không ghi đè dữ liệu mới |
| DELETE | Cần hợp đồng | Request trước đã xử lý/chưa xử lý? Không mặc định |
| POST tạo đơn/thanh toán | **Không mặc định** | Idempotency key do server hỗ trợ, hoặc đối soát |
| PATCH thay đổi số lượng kiểu increment | **Không mặc định** | Chống trùng và body replayable |
| Multipart upload từ stream một lần | Không thể replay mù quáng | Có nguồn bytes tái tạo đúng và contract |
| Caller cancel/deadline hết | Không | Không tạo resource attempt mới |

Với HTTP resource server chuẩn, `401` thường báo request không được phép thực hiện; tuy nhiên **đừng suy diễn một cách tuyệt đối rằng không có side effect**, đặc biệt qua proxy/gateway hoặc API không đúng contract. Nếu response của một POST bị mất trước khi caller nhận status, đó còn là **unknown remote outcome**, cần idempotency/đối soát.

### 15.1. Retry của access token khác retry của resource API

Hai retry budgets khác nhau:

- **Refresh budget:** tối đa bao nhiêu lần được phép gọi token endpoint, shared theo credential, không gửi lại refresh token cũ sau rotation conflict.
- **Resource retry budget:** tối đa bao nhiêu attempts được phép tới resource endpoint cho một logical operation, xét method/body/deadline.

Đừng đặt `Retryer` ở Feign, `retryWhen` ở WebClient và gateway retry 401 cùng lúc: một resource operation có thể chồng requests, đồng thời nhiều refresh attempts bị nhân lên. Chọn một tầng owner và đo network attempts ở cả token endpoint lẫn resource endpoint.

## 16. Các trạng thái lỗi nên được giữ tường minh

| Loại lỗi nội bộ | Dữ kiện quan trọng | Tác động |
| --- | --- | --- |
| `TOKEN_REFRESH_REQUIRED` | Access token gần hết hạn, chưa có lỗi | Bắt đầu/chờ single-flight |
| `TOKEN_REFRESH_RATE_LIMITED` | HTTP `429`, Retry-After từ token endpoint | Cooldown, không gửi thêm ngay |
| `TOKEN_REFRESH_UNAVAILABLE` | Token endpoint `502/503/504` hoặc transport failure | Backoff/budget và telemetry |
| `REAUTHENTICATION_REQUIRED` | `invalid_grant` đã được xác minh, credential bị revoke | Invalidate và yêu cầu hành động phù hợp |
| `CLIENT_AUTH_CONFIGURATION_ERROR` | `invalid_client`/TLS trust/cert | Sửa cấu hình, không retry storm |
| `RESOURCE_UNAUTHORIZED` | Resource `401`, challenge không cho phép refresh hoặc refresh đã thử rồi | Báo lỗi quyền/xác thực, không loop |
| `RESOURCE_FORBIDDEN` | Resource `403`/insufficient_scope | Không refresh chỉ để có “token mới” |
| `RESOURCE_RATE_LIMITED` | Resource `429` | Theo quota của resource server |
| `REMOTE_OUTCOME_UNKNOWN` | Mất response sau request có side effect | Idempotency/đối soát |
| `CALLER_CANCELLED` | Caller deadline/interrupt/cancel | Dừng tạo attempts mới |

Một `Throwable` từ shared refresh nên được chuẩn hóa thành exception đủ metadata an toàn (error code, dependency category, correlation ID), **không** chứa token, client secret, raw HTTP body hoặc token endpoint URL có query. Không cần biến mọi lỗi từ token endpoint thành `ResourceAccessException` chung, vì điều đó xóa mất ngữ cảnh auth.

## 17. Quan sát: đếm refresh per key thay vì chỉ xem 401 rate

Trong đợt token expiry, chỉ nhìn error rate ở resource API có thể thấy rất nhiều `401` nhưng không biết token endpoint bị bão. Cần đo riêng hai đường:

| Metric / tín hiệu | Ý nghĩa |
| --- | --- |
| `token_cache_hit_total` | Request dùng access token còn hợp lệ |
| `token_refresh_started_total` | Số refresh **thực sự khởi chạy**, không tính waiters |
| `token_refresh_joined_total` | Số callers chờ shared inFlight |
| `token_refresh_success_total` | Refresh thành công và token state được cập nhật |
| `token_refresh_failed_total{category}` | Phân loại invalid_grant, 429, 5xx, timeout, TLS |
| `token_refresh_duration_seconds` | Độ trễ refresh HTTP/parse/persist |
| `token_refresh_cooldown_denied_total` | Số callers bị chặn vì cooldown |
| `token_refresh_rotation_total` | Số lần nhận/lưu refresh token mới khi contract có rotation |
| `token_resource_401_total` | Số response `401` từ resource API |
| `token_401_recovered_total` | Resource request thành công sau một lần dùng token mới |
| `token_401_retry_exhausted_total` | Lần thử lại sau 401 vẫn bị từ chối |
| `token_wait_time_seconds` | Caller chờ lấy token, không bao gồm resource latency |
| `token_coordinator_inflight` | Số key đang refresh, không phải số HTTP resource calls |
| `distributed_lock_contention_total` | Xung đột ownership giữa pods |

Định danh credential entry có thể được gán một ID an toàn và tập giá trị hữu hạn; **không sử dụng raw access/refresh token, user ID tùy ý hoặc email làm metric label** vì rò bí mật và cardinality cao.

### 17.1. Ví dụ log an toàn

```text
dependency=authorization-server
client_registration=partner-orders
credential_scope=service-account
token_refresh_owner=pod-2
refresh_joined_waiters=73
refresh_result=success
refresh_token_rotated=true
refresh_duration_ms=184
resource_retry_after_401=1
trace_id=<trace-id>
```

Đây chỉ là định dạng ví dụ. Không điền các trường nếu chưa quan sát được; chẳng hạn `refresh_token_rotated=true` chỉ khi response/store thật sự xác nhận rotation. Không log `Authorization`, `Cookie`, `Set-Cookie`, refresh token, client secret, raw form body, token JSON hoặc giá trị `X-Api-Key`.

### 17.2. Hai chỉ số chẩn đoán nhanh

**Refresh amplification:**

\[
\text{refresh amplification}=
\frac{\text{số token refresh HTTP calls}}
{\text{số sự kiện credential thực sự cần thay token}}.
\]

Với single-flight đúng trong JVM, nhiều waiters cùng một credential expiry thường tạo **một refresh**. Tuy nhiên across pods hoặc sau timeout/retry, mẫu số cần xác định theo **credential key/version**, không lấy đơn giản tổng resource requests.

**401 recovery effectiveness:**

\[
\text{recovery effectiveness}=
\frac{\text{số logical GET thành công sau dùng token mới}}
{\text{số GET được phép thử lại vì invalid\_token}}.
\]

Nếu 401 recovery effectiveness thấp nhưng refresh attempts cao, có thể đang refresh sai trường hợp (scope/audience/token config lỗi) hoặc bị revoke liên tục. Không sửa bằng cách cho phép 5 lượt refresh thay vì 1.

## 18. Kiểm thử single-flight một cách deterministic bằng JUnit 5

Kiểm thử concurrency không nên dựa vào `Thread.sleep(100)` rồi hy vọng các threads trùng thời điểm. Dùng `CompletableFuture` chưa hoàn tất, `CountDownLatch` và đồng hồ `Clock.fixed(...)` để điều khiển **chính xác** lúc refresh bắt đầu/kết thúc.

### 18.1. Nhiều callers chung một refresh

Đoạn test dưới đây dùng `SingleFlightTokenProvider` và `TokenState` ở phần 7, không cần network. Nó giữ refresh future chưa complete trong khi nhiều request cùng chờ:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class SingleFlightTokenProviderTest {
    private final Instant now = Instant.parse("2030-01-01T00:00:00Z");
    private final Clock clock = Clock.fixed(now, ZoneOffset.UTC);

    private SingleFlightTokenProvider provider(
            TokenState initial,
            SingleFlightTokenProvider.RefreshOperation refresh) {
        return new SingleFlightTokenProvider(
            initial, refresh, clock,
            Duration.ofSeconds(30),
            Duration.ofSeconds(5));
    }

    @Test
    void oneRefreshServesManyOverlappingRequests() {
        TokenState old = new TokenState(
            "T0", "R0", now.minusSeconds(1));
        TokenState fresh = new TokenState(
            "T1", "R1", now.plusSeconds(600));

        AtomicInteger refreshCalls = new AtomicInteger();
        CompletableFuture<TokenState> pending =
            new CompletableFuture<>();
        SingleFlightTokenProvider tokens = provider(
            old, previous -> {
                refreshCalls.incrementAndGet();
                assertEquals("R0", previous.refreshToken());
                return pending;
            });

        List<CompletableFuture<String>> waiters =
            IntStream.range(0, 100)
                .mapToObj(i -> tokens.accessToken())
                .toList();

        assertEquals(1, refreshCalls.get());
        assertTrue(waiters.stream().noneMatch(
            CompletableFuture::isDone));

        pending.complete(fresh);
        for (CompletableFuture<String> waiter : waiters) {
            assertEquals("T1", waiter.join());
        }
        assertEquals("T1", tokens.accessToken().join());
        assertEquals(1, refreshCalls.get());
    }

    @Test
    void cancellingOneWaiterDoesNotCancelSharedRefresh() {
        TokenState old = new TokenState(
            "T0", "R0", now.minusSeconds(1));
        CompletableFuture<TokenState> pending =
            new CompletableFuture<>();
        SingleFlightTokenProvider tokens =
            provider(old, previous -> pending);

        CompletableFuture<String> first = tokens.accessToken();
        CompletableFuture<String> second = tokens.accessToken();
        assertTrue(first.cancel(true));

        pending.complete(new TokenState(
            "T1", "R1", now.plusSeconds(600)));

        assertTrue(first.isCancelled());
        assertEquals("T1", second.join());
        assertEquals("T1", tokens.accessToken().join());
    }

    @Test
    void late401WithOldTokenDoesNotRefreshAgain() {
        TokenState old = new TokenState(
            "T0", "R0", now.plusSeconds(600));
        TokenState fresh = new TokenState(
            "T1", "R1", now.plusSeconds(600));
        AtomicInteger refreshCalls = new AtomicInteger();
        CompletableFuture<TokenState> pending =
            new CompletableFuture<>();

        SingleFlightTokenProvider tokens = provider(
            old, previous -> {
                refreshCalls.incrementAndGet();
                return pending;
            });

        // Token T0 vẫn còn hạn theo đồng hồ client,
        // nhưng resource server từ chối T0.
        CompletableFuture<String> a =
            tokens.recoverAfterInvalidToken("T0");
        CompletableFuture<String> b =
            tokens.recoverAfterInvalidToken("T0");
        assertEquals(1, refreshCalls.get());

        pending.complete(fresh);
        assertEquals("T1", a.join());
        assertEquals("T1", b.join());

        // 401 cho T0 đến muộn, cache đã chứa T1.
        assertEquals("T1",
            tokens.recoverAfterInvalidToken("T0").join());
        assertEquals(1, refreshCalls.get());
    }
}
```

Test đầu xác minh **100 overlapping waiters** chỉ tạo một refresh khi future token endpoint còn pending. Test thứ hai xác minh caller hủy một dependent future không hủy công việc chung. Test thứ ba kiểm tra race khó: 401 của request cũ tới sau khi một request khác đã làm mới token.

Đây là unit tests deterministic **trong một process**. Chúng không chứng minh distributed lock, persistence hay việc authorization server có rotation thật; các điều đó cần integration test riêng.

### 18.2. Test concurrency bằng nhiều worker threads

Để kiểm tra thêm việc monitor được dùng đúng khi nhiều Java threads cùng truy cập:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class ConcurrentTokenAccessTest {
    @Test
    void concurrentThreadsStillStartOneRefresh() throws Exception {
        Instant now = Instant.parse("2030-01-01T00:00:00Z");
        AtomicInteger refreshCount = new AtomicInteger();
        CountDownLatch refreshStarted = new CountDownLatch(1);
        CountDownLatch start = new CountDownLatch(1);
        CompletableFuture<TokenState> pending =
            new CompletableFuture<>();

        SingleFlightTokenProvider tokens =
            new SingleFlightTokenProvider(
                new TokenState("T0", "R0", now.minusSeconds(5)),
                previous -> {
                    refreshCount.incrementAndGet();
                    refreshStarted.countDown();
                    return pending;
                },
                Clock.fixed(now, ZoneOffset.UTC),
                Duration.ofSeconds(30),
                Duration.ofSeconds(5));

        ExecutorService callers = Executors.newFixedThreadPool(12);
        try {
            List<CompletableFuture<String>> tasks =
                IntStream.range(0, 36)
                    .mapToObj(i -> CompletableFuture.supplyAsync(
                        () -> {
                            try {
                                start.await();
                                return tokens.accessToken().join();
                            } catch (InterruptedException ex) {
                                Thread.currentThread().interrupt();
                                throw new IllegalStateException(ex);
                            }
                        }, callers))
                    .toList();

            start.countDown();
            assertTrue(refreshStarted.await(
                2, TimeUnit.SECONDS));
            assertEquals(1, refreshCount.get());

            pending.complete(new TokenState(
                "T1", "R1", now.plusSeconds(600)));
            CompletableFuture.allOf(
                tasks.toArray(CompletableFuture[]::new))
                .get(3, TimeUnit.SECONDS);

            assertTrue(tasks.stream()
                .allMatch(task -> "T1".equals(task.join())));
            assertEquals(1, refreshCount.get());
        } finally {
            pending.completeExceptionally(
                new IllegalStateException("Test cleanup"));
            callers.shutdownNow();
        }
    }
}
```

Với 12 workers và 36 tasks, một số tasks đang chờ token, số khác còn ở queue; mọi task vẫn nhận T1 mà refresh chỉ khởi chạy một lần. Test dùng latch để biết refresh đã bắt đầu, không dựa vào sleep. Khi CI rất chậm, tăng các timeout chờ test hợp lý mà **không** thay đổi business timeout production.

### 18.3. Test lỗi refresh có cooldown

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class TokenRefreshCooldownTest {
    @Test
    void cooldownPreventsImmediateRefreshStorm() {
        Instant now = Instant.parse("2030-01-01T00:00:00Z");
        AtomicInteger starts = new AtomicInteger();
        SingleFlightTokenProvider tokens =
            new SingleFlightTokenProvider(
                new TokenState("T0", "R0", now.minusSeconds(1)),
                previous -> {
                    starts.incrementAndGet();
                    return CompletableFuture.failedFuture(
                        new IOException("token endpoint unavailable"));
                },
                Clock.fixed(now, ZoneOffset.UTC),
                Duration.ofSeconds(30),
                Duration.ofSeconds(5));

        assertThrows(CompletionException.class,
            () -> tokens.accessToken().join());
        assertThrows(CompletionException.class,
            () -> tokens.accessToken().join());
        assertEquals(1, starts.get());
    }
}
```

Test cho thấy lỗi đầu tiên không khiến caller thứ hai **lập tức** gửi refresh mới khi cooldown còn hiệu lực. Nhưng production không nên map mọi lỗi thành cùng cooldown: `invalid_grant` có thể yêu cầu reauthentication hẳn; `429` phải tôn trọng `Retry-After`; refresh token rotation timeout có thể khiến trạng thái lưu không chắc chắn.

## 19. Integration test: một GET 401 → refresh → GET 200

Sau unit tests, cần một test qua **HTTP client thật** để biết Authorization header có được gắn theo từng request và một `401` có làm phát sinh đúng một lần gửi lại GET hay không.

Ví dụ dùng JDK HttpClient và OkHttp MockWebServer làm **resource server giả**. Refresh operation là fake có đếm số lần gọi; việc parse OAuth token endpoint được kiểm tra riêng ở một integration test khác.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class BearerGetGatewayTest {
    @Test
    void refreshesOnceAfterKnownInvalidToken401()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(401)
            .addHeader("WWW-Authenticate",
                "Bearer error=\"invalid_token\"")
            .setBody("invalid"));
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"id\":\"order-42\"}"));
        server.start();

        try {
            Instant now = Instant.parse("2030-01-01T00:00:00Z");
            AtomicInteger refreshCalls = new AtomicInteger();
            SingleFlightTokenProvider tokens =
                new SingleFlightTokenProvider(
                    new TokenState(
                        "T0", "R0", now.plusSeconds(600)),
                    previous -> {
                        refreshCalls.incrementAndGet();
                        return CompletableFuture.completedFuture(
                            new TokenState(
                                "T1", "R1", now.plusSeconds(600)));
                    },
                    Clock.fixed(now, ZoneOffset.UTC),
                    Duration.ofSeconds(30),
                    Duration.ofSeconds(5));

            HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
            BearerGetGateway gateway =
                new BearerGetGateway(client, tokens);

            var response = gateway.get(
                server.url("/v1/orders/order-42").uri())
                .get(5, TimeUnit.SECONDS);

            assertEquals(200, response.statusCode());
            assertEquals(1, refreshCalls.get());
            assertEquals(2, server.getRequestCount());

            RecordedRequest first = server.takeRequest(
                2, TimeUnit.SECONDS);
            RecordedRequest second = server.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertEquals("Bearer T0",
                first.getHeader("Authorization"));
            assertEquals("Bearer T1",
                second.getHeader("Authorization"));
            assertEquals("GET", first.getMethod());
            assertEquals("GET", second.getMethod());
        } finally {
            server.shutdown();
        }
    }
}
```

Đoạn test dùng MockWebServer trên **loopback HTTP**, không phải lời khuyên dùng HTTP cleartext cho token/resource ở production. Trong môi trường thật, token endpoint phải sử dụng HTTPS và TLS validation đầy đủ.

### 19.1. Cần test thêm OAuth token endpoint thật

Một HTTP stub riêng cho authorization server nên xác minh:

- Request dùng đúng `POST`, `Content-Type: application/x-www-form-urlencoded`, form URL encoding và client authentication theo registration.
- Không có refresh token trong URL query hoặc các log được kích hoạt.
- JSON response `200` với `access_token`, `token_type`, `expires_in` và refresh token được parse đúng.
- Refresh-token rotation làm snapshot/persistent store **đổi cả access lẫn refresh token** trước khi callers được phép dùng token mới.
- `invalid_grant` không được retry vô hạn, đúng đường reauthentication.
- `429`/`503`/timeout áp cooldown, backoff và deadline; không tạo nhiều concurrent refresh requests.
- Body quá lớn, JSON hỏng, `Content-Type` sai hoặc token field thiếu làm refresh thất bại an toàn.
- Token endpoint không đi qua chính bearer filter của resource WebClient (không có đệ quy).

Nếu test bearer challenge đa dạng, kiểm tra các dạng `WWW-Authenticate` có `realm`, nhiều tham số, case/whitespace khác nhau và nhiều challenges. Helper `hasExpectedInvalidTokenChallenge` ở phần 9 chỉ nhận một biểu diễn cụ thể nên **không** phải parser HTTP authentication tổng quát.

### 19.2. Ma trận test race và lỗi bắt buộc

| Tình huống | Kỳ vọng |
| --- | --- |
| 100 callers cùng thấy token đã hết hạn trong một JVM | Một refresh HTTP call cho credential key |
| Caller A cancel khi B vẫn chờ | B vẫn nhận kết quả; shared refresh không bị cancel |
| Nhiều request cùng nhận `401 T0` | Một refresh, mọi callers có thể dùng T1 |
| `401 T0` tới sau lúc cache đã có `T1` | Không refresh lần hai |
| Token còn fresh | Không gọi token endpoint |
| Refresh trả token còn dưới leeway | Fail an toàn, không tạo vòng refresh liên tục |
| Refresh trả access mới và rotated refresh mới | Lưu snapshot nguyên tử/persist theo version |
| Token endpoint `invalid_grant` | Không thử R0 liên tục, báo cần reauth |
| Token endpoint `invalid_client` | Không refresh storm, báo cấu hình |
| Token endpoint `429 Retry-After: 30`, caller deadline 2 giây | Không thử lại trước mốc server yêu cầu |
| HTTP refresh timeout sau server rotate | Không tự coi R0 còn hiệu lực; recovery/reauth contract |
| Resource `401` challenge không hợp đồng | Không refresh tùy tiện |
| Resource `403 insufficient_scope` | Không refresh; báo quyền/scope |
| Resource `401` lần thứ hai sau T1 | Dừng, không vòng lặp vô hạn |
| Resource GET replay sau 401 | Tối đa 2 requests (theo policy ví dụ) |
| POST thanh toán sau timeout | Không gửi lặp nếu chưa có idempotency/đối soát |
| Hai credential keys độc lập | Không khóa nhau, không rò access token |
| Mười pods cùng expiry | Một distributed owner hợp lệ khi rotation |
| Owner chết sau token rotation nhưng trước persist | Theo trạng thái uncertain/recovery plan, không mù quáng replay |
| Token cache bị revoke/logout | Cache invalidated đúng key; chặn requests tiếp |
| Token body/headers có secret | Không xuất raw token/secret vào log/metrics |
| App shutdown trong lúc refresh | Drain/cancel theo owner, không giữ connection/executor vô hạn |

## 20. Quy trình xử lý sự cố nhiều request đồng loạt 401

**Tình huống:** sau khi rollout 12 pods, resource API trả 401 hàng loạt; authorization server ghi nhận 12–100 refresh attempts và nhiều `invalid_grant`.

1. **Xác định credential key thực tế.** Các pods có dùng chung refresh token/user/tenant hay đây là các credentials độc lập? Không gom những token khác scope/audience vào một khóa.
2. **Phân biệt nguồn lỗi.** `401` từ resource là gì, `invalid_grant` từ token endpoint là gì, có `403`/`insufficient_scope` không?
3. **Kiểm tra refresh-token rotation.** Token endpoint có đổi refresh token sau mỗi refresh và có reuse detection hay không? Rotation có persisted trước khi các pods sử dụng token mới không?
4. **Đếm calls thực.** Có bao nhiêu refresh calls **per key/version**, và có retry lồng giữa SDK/gateway/service không?
5. **Kiểm tra per-process single-flight.** Nhiều requests trong một pod có cùng provider/lock không? Có tạo `TokenProvider` mới trong interceptor mỗi request?
6. **Kiểm tra distributed ownership.** Pods có lock/fencing/compare-and-swap đúng key không? Có đọc lại state sau khi nhận lock không?
7. **Kiểm tra client clock/expiry.** Có leeway đủ hợp lý không, token TTL có ngắn hơn leeway không, có jitter/refresh đồng bộ khi startup không?
8. **Chặn retry storm an toàn.** Áp cooldown/rate limit/circuit breaker cho token endpoint, không retry `invalid_grant` với R0 vô hạn.
9. **Đánh giá an toàn của resource retries.** Chỉ replay GET/HEAD hoặc operations có idempotency; đếm attempts thực.
10. **Chạy lại trên stub và staging.** Test token rotation, race giữa 401 và refresh, timeout sau rotation, lock expiry, pod restart, logout/revoke và concurrent callers.
11. **Rollout có quan sát.** So sánh 401 recovery rate, refresh calls per expiry, latency, token endpoint quota, distributed lock contention và tỷ lệ cần reauthentication.

**Không sửa bằng cách vô hiệu hóa token expiration validation, kéo dài timeout vô hạn, tắt TLS verification hoặc log nguyên refresh token để debug.** Những cách này biến sự cố concurrency thành lỗi bảo mật nghiêm trọng.

## 21. Sai lầm phổ biến và hậu quả

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Mỗi request tự refresh khi hết hạn | Refresh storm, rotation race | Single-flight theo credential key |
| Dùng `volatile cachedToken` rồi nghĩ check-refresh-update đã atomic | Vẫn có nhiều threads cùng refresh | Critical section ngắn + shared future |
| Giữ `synchronized` lock xuyên HTTP refresh blocking | Các caller bị block, giảm throughput | Tạo inFlight dưới lock, I/O bên ngoài |
| Tạo provider/lock mới trong interceptor mỗi request | Không còn single-flight thật | Provider singleton theo key/lifecycle |
| Trả nguyên shared `CompletableFuture` cho caller | Một caller cancel có thể ảnh hưởng tất cả | Dependent future riêng cho caller |
| Không xóa inFlight khi refresh lỗi | Tất cả callers về sau nhận future hỏng cũ | Reset và áp cooldown/trạng thái lỗi |
| Không áp cooldown sau `503`/timeout | Refresh storm nối tiếp dù không overlap | Shared cooldown + budget/backoff |
| Retry `invalid_grant` bằng refresh token cũ | Rotation/reuse detection có thể revoke session | Reauth/recovery theo authorization server |
| Chỉ CAS sau khi hai pods đã refresh | Không ngăn cả hai sử dụng R0 | Distributed ownership **trước** HTTP call |
| Coi Redis lock TTL đủ cho exactly-once refresh | Crash/race làm mất rotated token | Lease/fencing/durability/recovery plan |
| Cache token toàn cục cho nhiều tenants | Lộ quyền và cross-tenant access | Key theo issuer/client/principal/audience/scope |
| Dùng token endpoint WebClient với bearer filter của resource | Recursion/deadlock | Transport riêng không qua auth filter |
| Refresh mọi `401` hoặc cả `403` | Vòng refresh vô hạn, che lỗi scope | Phân loại challenge/contract |
| Retry GET vô hạn sau `401` | Tăng tải khi token vẫn bị từ chối | Một retry có giới hạn, deadline |
| Retry POST sau timeout/401 không xét side effect | Giao dịch/đơn hàng trùng | Idempotency, body replayability, đối soát |
| Lưu rotated token chỉ trong RAM khi nhiều pods | Restart mất refresh token mới | Store mã hóa, version và ownership |
| Đặt token vào URI query hoặc log header | Lộ credential | TLS + headers bảo vệ, log metadata đã redact |
| Gửi token của API A đến redirect origin B | Credential exfiltration | Disable/allowlist redirect, scope theo origin |
| Dùng `CompletableFuture.join()` trên Netty event-loop | Block event loop, starvation | Mono/fromFuture hoặc async composition |
| Coi `get(timeout)` là refresh I/O đã bị hủy | Refresh tiếp tục và có thể rotate token | HTTP timeout/cancel và ownership rõ |
| Tạo mới executor/scheduler cho mỗi refresh | Thread/connection churn | Shared managed HTTP client và scheduler |

## 22. Bài tập tình huống

**Tình huống A.** 100 Java threads dùng cùng refresh token `R0`. Chúng đều thấy access token hết hạn. Có cần 100 lần gọi OAuth token endpoint để 100 requests có access token riêng?

**Đáp án:** Không. Nếu 100 requests có cùng credential key/scope, chúng có thể chờ **một single-flight refresh** và nhận cùng access token mới. Resource requests vẫn tách biệt và cần giới hạn concurrency.

**Tình huống B.** Thread A đã refresh `T0 → T1`. Request B gửi từ trước với `T0` vừa nhận 401. Nếu B lập tức refresh nữa thì sao?

**Đáp án:** Dư thừa. B nên so sánh token nó đã gửi với token hiện tại trong cache; nếu cache đã chứa `T1` hợp lệ, dùng `T1` cho retry được phép, **không** bắt đầu refresh mới.

**Tình huống C.** Server thực hiện refresh-token rotation. Pod A dùng R0 thành công và nhận R1; Pod B dùng R0 cùng lúc, nhận `invalid_grant`. Chỉ cần thêm DB CAS sau khi refresh có giải quyết không?

**Đáp án:** Không. CAS tránh overwrite ở storage nhưng **không ngăn hai pod gửi R0 cùng lúc**. Cần distributed coordination trước refresh, cập nhật store có version/fencing, và recovery khi rotation outcome không chắc chắn.

**Tình huống D.** `CompletableFuture<String> tokenA` của caller A bị cancel. Caller B vẫn chờ cùng refresh. Có nên gọi `tokenHttpCall.cancel()` ngay?

**Đáp án:** Không mặc định. A chỉ sở hữu nhu cầu chờ của A; B vẫn cần token. Trả dependent future riêng, còn provider sở hữu shared refresh và quyết định hủy theo lifecycle/timeout chung.

**Tình huống E.** Resource server trả `403 insufficient_scope` sau khi client gửi một access token chưa hết hạn. Có nên gọi refresh token rồi retry 5 lần?

**Đáp án:** Không. Cần scope/permission phù hợp hoặc authorization flow lại; refresh một token có cùng quyền cũ thường không giải quyết `403`. Không tạo refresh storm.

**Tình huống F.** Token endpoint trả `429 Retry-After: 20` trong khi caller chỉ còn 2 giây. Có nên đợi 2 giây rồi gửi lại?

**Đáp án:** Không. Đó là thử sớm hơn server yêu cầu. Fail fast/defer theo contract, giữ cooldown/budget và để caller kết thúc trong deadline.

**Tình huống G.** Authorization server có thể đã rotate R0 nhưng client timeout trước khi nhận R1. Có chắc retry với R0 là an toàn?

**Đáp án:** Không. Outcome của refresh chưa biết; reuse R0 có thể gây `invalid_grant` hoặc trigger reuse detection. Cần quy trình recovery hoặc reauthentication theo nhà cung cấp.

**Tình huống H.** 20 pods cùng chạy single-flight rất chuẩn trong JVM, nhưng token endpoint vẫn nhận 20 refresh calls khi token hết hạn. Vì sao?

**Đáp án:** Single-flight chỉ giới hạn **trong một process**. Cần shared token store, distributed lease/lock với fencing, version và validation sau nhận ownership nếu dùng cùng refresh token.

**Tình huống I.** Spring WebClient resource filter gọi `Mono.fromFuture(provider.accessToken())`; token endpoint client cũng được gắn chính filter đó. Có thể xảy ra gì?

**Đáp án:** Refresh cần HTTP request, request đó lại yêu cầu token qua chính provider đang refresh → vòng đệ quy/chờ nhau. Token endpoint client cần cấu hình riêng, không qua bearer filter của resource client.

**Tình huống J.** Lỗi `401` đã được giải quyết sau refresh, nhưng request cũ là POST thanh toán và server có thể đã xử lý một phần. Có nên luôn replay POST?

**Đáp án:** Không. Phải xác minh hợp đồng và idempotency key/đối soát. Token mới không làm một thao tác ghi tự nhiên trở nên an toàn để gửi lại.

## 23. Checklist triển khai production

### OAuth và credential security

- [ ] Đã xác định grant thật (refresh-token grant hay client credentials), issuer, client registration, principal/tenant, audience và scope.
- [ ] Cache/single-flight key cô lập đúng credential context; không trộn tokens giữa tenants hoặc origins.
- [ ] Access token chỉ gửi đến resource origin được allowlist qua HTTPS; không phát tán qua redirect hoặc query string.
- [ ] Refresh token, client secret, raw token body được bảo vệ khi lưu, khi truyền và trong log/trace.
- [ ] Token endpoint không sử dụng chính bearer filter của resource client.
- [ ] Đã xác minh token response `token_type`, expiry, refresh token rotation và JSON/body size.
- [ ] `invalid_grant`/`invalid_client` được phân loại và có policy khôi phục/reauthorization, không retry bão.

### Single-flight, distributed consistency và retry

- [ ] Một credential key có tối đa một refresh in-flight **trong phạm vi coordinator**.
- [ ] Refresh I/O không diễn ra dưới lock dài; shared result được complete ngoài monitor.
- [ ] Các callers có dependent future riêng, hủy một caller không hủy refresh của caller khác.
- [ ] Cache cập nhật nguyên tử access token + rotated refresh token + expiry.
- [ ] 401 dùng token cũ khi cache đã có token mới **không kích hoạt refresh dư**.
- [ ] Có expiry leeway hợp lý, jitter/proactive refresh nếu cần và failure cooldown.
- [ ] Multi-pod rotation có distributed ownership trước HTTP call, version/CAS/fencing và recovery cho crash sau rotation.
- [ ] Không coi một distributed lock là bảo đảm exactly-once khi outcome của token endpoint không xác định.
- [ ] Sau resource `401 invalid_token`, chỉ retry **một lần** khi method/body/deadline/idempotency cho phép.
- [ ] Không refresh `403 insufficient_scope` hoặc mọi `401` không có contract phù hợp.
- [ ] Refresh retry, resource retry, gateway/SDK retries được kiểm soát để không nhân attempts.
- [ ] Token refresh HTTP timeout, caller wait timeout và overall business deadline được xác định riêng.
- [ ] Không để pending refresh giữ vô hạn, không xếp hàng callers vượt giới hạn khi auth server outage.

### Test và vận hành

- [ ] Unit tests deterministic cho concurrent waiters, cancel một waiter, 401 đến muộn, cooldown và lỗi refresh.
- [ ] HTTP stub test GET T0 → 401 invalid_token → refresh T1 → GET 200, assert số calls và Authorization header.
- [ ] HTTP token endpoint stub xác minh form encoding, authentication, success parsing, invalid_grant/429/503/timeout.
- [ ] Distributed test với nhiều instances, lock contention, stale version, lease expiry, crash giữa rotation và persist.
- [ ] Test POST có side effect không được tự gửi lại khi outcome không chắc chắn.
- [ ] Đo refresh started/joined/success/failure, credential version, 401 recovery, quota và latency.
- [ ] Logs/metrics không lộ access token, refresh token, client secret, user ID/PII hoặc body nhạy cảm.
- [ ] Có playbook revoke/logout, reauthentication và khôi phục credential khi rotation thất bại.

**Ghi nhớ:** Khi nhiều HTTP requests cùng hết hạn access token, **đừng để mỗi request tự làm mới**. Dùng **single-flight theo credential key** để một refresh phục vụ nhiều callers; giữ **access token, refresh token đã rotate và expiry** nhất quán; nếu request cũ vừa nhận `401` nhưng cache đã có token mới thì **không refresh lần nữa**. Với nhiều pods phải thêm **distributed ownership, lưu trữ có version/fencing và quy trình khôi phục khi rotation không chắc chắn**. Token mới chỉ giải quyết xác thực: việc gửi lại một HTTP request vẫn phải dựa vào **method, idempotency, replayability, deadline và retry budget**.


