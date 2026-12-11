# Phân tách dữ liệu giữa người dùng, tenant và phiên xác thực

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Bảo mật đầu ra** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module tập trung thiết kế HTTP client tin cậy: URI, header, HTTP method và phản hồi, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các bất thường mạng.

Trong ứng dụng nhiều người dùng và nhiều tenant, một HTTP request đúng về kỹ thuật vẫn có thể là **sự cố bảo mật nghiêm trọng** nếu gửi nhầm access token, tenant ID, cookie hoặc dữ liệu đã cache của người khác. Ví dụ:

- Nhân viên Alice thuộc tenant A đang xem đơn hàng A-123.
- Bob thuộc tenant B đồng thời xem đơn hàng B-456.
- Cả hai lời gọi đi qua **cùng một instance** của Order Service và **cùng một HTTP client có connection pool**.
- Một interceptor lưu `Authorization` vào biến toàn cục, hoặc một cache chỉ dùng `orderId` làm khóa.
- Kết quả: request của Bob có thể mang access token của Alice hoặc trả dữ liệu của tenant A.

Vấn đề không được giải quyết chỉ bằng HTTPS. TLS bảo vệ đường truyền, không tự đảm bảo **ngữ cảnh của request X không bị trộn sang request Y**.

Sau bài học, bạn có thể:

1. Phân biệt danh tính **người dùng**, **tenant**, **phiên xác thực**, **service principal** và **ngữ cảnh một outbound request**.
2. Xây quy tắc authorize ở ingress và propagate đúng danh tính/quyền tới downstream.
3. Tránh rò dữ liệu qua `RestClient`, `WebClient`, Feign, HTTP headers, cookie jar, token manager và cache.
4. Phân biệt connection pooling an toàn với trạng thái xác thực gắn vào connection hoặc cookie store.
5. Thiết kế ngữ cảnh bất biến cho blocking threads, executor và Reactor Context.
6. Cô lập token, cache, retry, redirect, logging, tracing và idempotency theo đúng phạm vi.
7. Viết kiểm thử đồng thời để phát hiện cross-user, cross-tenant, cross-session leakage.

**Giả định:** Java 17+, Spring Framework 6.x / Spring Boot 3.x và OAuth2/JWT hoặc cơ chế xác thực tương đương. Các đoạn mã trình bày ranh giới thiết kế và cần được kết nối với cơ chế authentication/authorization thật của hệ thống; không tạo bảo mật chỉ bằng việc thêm một header.

## 2. Bốn lớp danh tính không được đánh đồng

Một request có thể có nhiều danh tính liên quan:

| Khái niệm | Ví dụ | Câu hỏi trả lời |
|---|---|---|
| **User / subject** | `user-17` | Ai là người dùng được xác thực? |
| **Tenant / organization** | `tenant-A` | Dữ liệu được yêu cầu thuộc vùng tổ chức nào? |
| **Authentication session** | `session-9` | Phiên đăng nhập/ủy quyền nào đang được sử dụng và còn hợp lệ không? |
| **Client / service principal** | `order-service` | Ứng dụng nào đang gọi upstream? |
| **Operation / request** | `request-abc` | Lời gọi HTTP cụ thể nào đang diễn ra? |
| **Token audience / scope** | `orders-api`, `orders.read` | Credential có hiệu lực ở resource server và quyền nào? |

**User không đồng nghĩa tenant.** Một user có thể thuộc nhiều tenant và có role khác nhau trong mỗi tenant. **Tenant không đồng nghĩa session.** Một user có thể đăng nhập từ nhiều thiết bị, mỗi session có thời hạn/refresh token/revocation riêng.

**Session không đồng nghĩa HTTP TCP connection.** Một connection có thể phục vụ requests từ nhiều user/tenant, nhất là HTTP keep-alive và HTTP/2 multiplexing. Session phải được phân tách ở tầng security/application, không gắn mặc định với socket.

### 2.1. Ví dụ user đổi tenant đang hoạt động

Alice có quyền trong tenant A và B:

```text
Alice / session S1 / active tenant A
    -> GET /orders/101
    -> downstream chỉ được đọc đơn hàng của A

Alice / session S1 / active tenant B
    -> GET /orders/101
    -> downstream chỉ được đọc đơn hàng của B
```

Dù cùng `userId`, cùng `sessionId` và cùng `orderId`, kết quả không được cache hoặc authorize như cùng một resource. Tenant selection là **phạm vi hoạt động của một lời gọi**, không phải trường toàn cục có thể bị thay đổi bởi request khác.

### 2.2. Ví dụ user đăng nhập hai phiên

```text
Alice / session S1 / tenant A / token generation 4
Alice / session S2 / tenant A / token generation 1
```

Nếu S1 bị logout hoặc refresh token bị thu hồi, không vì S2 vẫn hợp lệ mà tự dùng credential của S2 cho các request S1. Session isolation đặc biệt quan trọng với delegated OAuth, session revocation, step-up authentication và token rotation.

## 3. Mô hình đe dọa: dữ liệu lẫn nhau qua những vị trí nào?

```mermaid
flowchart LR
    A[Browser Alice / Tenant A] --> I[Ingress Authentication]
    B[Browser Bob / Tenant B] --> I
    I --> Z[Validated request scope]
    Z --> G[Shared Order Service]
    G --> C[HTTP Client]
    G --> T[Token Cache]
    G --> D[Business Cache]
    C --> P[Connection Pool]
    P --> U[Upstream API]
    T --> C
    D --> G
```

Những nguồn rò phổ biến:

- **Header mặc định dùng chung:** đặt Bearer token của user A vào `RestClient.Builder.defaultHeader` hoặc cấu hình Feign global rồi tái sử dụng cho B.
- **Mutable singleton:** bean có field `currentTenant` hoặc `currentUserToken` bị nhiều threads ghi/đọc đồng thời.
- **Token cache key không đủ:** khóa theo `clientId` nhưng bỏ `principal`, `tenant`, `session`, `scope` hoặc `audience` khi các chiều này quan trọng.
- **Business cache thiếu tenant:** cache order theo `orderId` mà bỏ tenant và authorization scope.
- **Shared cookie store:** HTTP client tự lưu session cookie của A rồi đính vào request B.
- **ThreadLocal không cleanup:** worker thread tái sử dụng còn giữ security context của request trước.
- **Reactive context truyền sai:** dùng biến mutable/global hoặc `ThreadLocal` trong WebFlux thay vì Reactor Context; retry/subscription rơi mất ngữ cảnh.
- **Redirect/SSRF:** request mang credentials bị chuyển sang host không tin cậy.
- **Async work sau logout:** job giữ token hoặc auth session đã bị thu hồi mà không kiểm tra lại.
- **Logging/tracing:** ghi Authorization, Cookie, user data, token hoặc tenant data vào nơi ai cũng đọc được.

Mục tiêu là xây **invariant**: mỗi outbound request chỉ dùng identity, tenant, session và credential đã được xác minh cho **chính operation đó**.

## 4. Xây ranh giới tin cậy tại ingress

HTTP client không thể tự quyết định tenant nào thuộc user nếu ingress chỉ nhận một header không đáng tin rồi forward. Phải xác thực và authorize trước khi tạo outbound scope.

Một quy trình điển hình:

1. Xác thực token/cookie của caller bằng cơ chế chuẩn (issuer, audience, signature hoặc introspection, expiry, revocation theo policy).
2. Xác định `subjectId`, phiên hiện tại và các tenant mà subject được phép truy cập.
3. Nhận tenant selection từ route/header/body **chỉ như một yêu cầu chọn phạm vi**.
4. Kiểm tra user thực sự được quyền thao tác với tenant đó và action/resource cụ thể.
5. Tạo **validated, immutable outbound scope** cho một operation.
6. Truyền scope tới gateway/HTTP client; downstream phải xác minh token và tenant authorization của chính nó.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Order API
    participant P as Authorization Policy
    participant G as Outbound Gateway
    participant R as Resource Server
    U->>A: GET /tenants/A/orders/101 + login credential
    A->>A: Authenticate user và session
    A->>P: User có quyền đọc order 101 của tenant A?
    P-->>A: Allow / Deny
    alt Allow
        A->>G: VerifiedScope(user, tenant A, session)
        G->>R: Token đúng audience + tenant context
        R->>R: Verify token + enforce tenant/data ownership
        R-->>G: Chỉ dữ liệu thuộc tenant A
    else Deny
        A-->>U: 403, không gọi downstream
    end
```

**Không coi `X-Tenant-ID`, `X-User-ID` hoặc `X-Session-ID` do client gửi là danh tính đã được xác thực.** Chúng có thể hữu ích cho định tuyến/quan sát, nhưng không được tự thay thế token verification và policy. Nếu service mesh/gateway gắn trusted identity headers, backend chỉ tin chúng khi có ranh giới mạng và cơ chế chống giả mạo rõ ràng; header cùng tên do Internet gửi phải bị loại/ghi đè ở ingress.

### 4.1. Confused deputy: service có quyền mạnh hơn user

Order Service có thể dùng client credentials token với quyền đọc toàn bộ orders. Alice chỉ được xem tenant A, nhưng nếu Order Service dùng token service rộng và lấy tenant B từ query của Alice, nó trở thành **confused deputy**: dùng quyền của service để làm hành động mà user không được phép.

Giải pháp:

- Authorize user + tenant + action **trước** khi dùng token service.
- Scope downstream request theo tenant đã xác minh.
- Resource server vẫn enforce tenant/resource ownership độc lập.
- Dùng token delegation / OAuth token exchange / on-behalf-of flow khi kiến trúc cho phép; không tự giả lập user delegation bằng header `X-User-ID`.
- Thu hẹp scope và audience của service token theo least privilege.

## 5. Ngữ cảnh outbound bất biến: đưa dữ liệu nào đi cùng request?

Một value object chứa định danh **đã được xác minh**, không chứa raw HTTP input:

```java
package com.example.integration.security;

import java.util.Objects;

public record VerifiedScope(
        String subjectId,
        String tenantId,
        String sessionRef
) {
    public VerifiedScope {
        Objects.requireNonNull(subjectId, "subjectId");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(sessionRef, "sessionRef");
        if (subjectId.isBlank() || tenantId.isBlank()
                || sessionRef.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing authenticated scope");
        }
    }
}
```

**Điều kiện tiên quyết:** `VerifiedScope` chỉ được khởi tạo sau bước authenticate + authorize ở ranh giới tin cậy. Constructor kiểm tra nonblank **không chứng minh scope hợp lệ**. Không cho controller tạo `new VerifiedScope(userHeader, tenantHeader, sessionHeader)` rồi coi như đã an toàn.

Giữ token trong provider/credential store theo scope thay vì nhét token vào record này, để tránh record `toString()` vô tình in secret. `sessionRef` là handle/định danh đã nội bộ hóa, không phải cookie value gốc; không log raw session ID.

**Bất biến** nghĩa là một request đang chạy không thể đột nhiên chuyển sang tenant khác khi user mở tab mới hoặc tác vụ khác đổi tenant đang hoạt động.

### 5.1. Kiểm tra quyền ở những thời điểm nào?

- **Ingress:** xác thực caller/session và user membership tenant.
- **Trước outbound call:** scope thuộc operation còn hợp lệ; target/audience có trong allowlist.
- **Tại resource server:** verify credential và enforce authorization đến resource thật.
- **Sau thời gian chờ/retry dài:** cân nhắc re-check session revocation/permission nếu policy yêu cầu. Không dùng một request context cũ mãi mãi chỉ vì đã được xác minh lúc submit.
- **Trước ghi/cache:** kết quả và cache entry gắn đúng tenant/owner.

Dữ liệu đi qua nhiều service cần checks tại mỗi security boundary. Đừng đặt toàn bộ trách nhiệm bảo mật vào một header của HTTP client.

## 6. RestClient đồng bộ: header theo từng request, không theo singleton

Spring `RestClient` có thể là bean dùng chung. Điều đó **không có nghĩa Authorization và tenant ID phải là trạng thái dùng chung**. Mỗi request cần lấy credential theo `VerifiedScope` hiện tại.

Ví dụ HTTP gateway:

```java
package com.example.integration.orders;

import com.example.integration.security.VerifiedScope;
import org.springframework.web.client.RestClient;

public final class OrderGateway {

    public record OrderSummary(String id, String state) {}

    public interface ScopedTokenProvider {
        String tokenFor(VerifiedScope scope, String audience);
    }

    private final RestClient client;
    private final ScopedTokenProvider tokenProvider;

    public OrderGateway(
            RestClient client, ScopedTokenProvider tokenProvider) {
        this.client = client;
        this.tokenProvider = tokenProvider;
    }

    public OrderSummary getOrder(
            VerifiedScope scope, String orderId) {

        String accessToken =
                tokenProvider.tokenFor(scope, "orders-api");

        return client.get()
                .uri("/api/orders/{id}", orderId)
                .headers(headers -> {
                    headers.setBearerAuth(accessToken);
                    headers.set("X-Tenant-ID", scope.tenantId());
                })
                .retrieve()
                .body(OrderSummary.class);
    }
}
```

Điều kiện bảo mật của ví dụ:

- `client` được tạo với base URL cố định thuộc upstream tin cậy, HTTPS và cấu hình TLS đúng.
- `scope` đã được authenticate/authorize, không lấy tenant ID trực tiếp từ untrusted request body.
- `tokenProvider.tokenFor` chỉ trả token hợp lệ cho **đúng subject/tenant/session và audience**. Đây là abstraction phải được triển khai đúng, không tự động an toàn chỉ vì có interface.
- Downstream chỉ xem `X-Tenant-ID` là context/hint; phải xác minh nó phù hợp với credential và resource ownership.
- Không ghi giá trị `accessToken` vào log, exception, metric hoặc tracing.
- HTTP 404/403 từ upstream phải được phân loại theo hợp đồng; không fallback sang một tenant khác.

`RestClient` và HTTP connection pool có thể được chia sẻ khi request-scoped headers và token state được tách biệt đúng. Không cần tạo một `RestClient` mới theo user chỉ để tránh header leakage; điều này còn gây tốn kết nối và TLS handshakes.

### 6.1. Anti-pattern: mutable singleton giữ token hiện hành

```java
// KHÔNG dùng kiểu này trong singleton bean.
public class UnsafeGateway {
    private String currentBearerToken;
    private String currentTenant;

    void setCurrentUser(String token, String tenant) {
        currentBearerToken = token;
        currentTenant = tenant;
    }

    // Một thread khác có thể đã thay token/tenant
    // trước khi request được thực thi.
}
```

Nếu request Alice đặt token A rồi bị scheduler pause, request Bob đặt token B, sau đó Alice tiếp tục gửi, request Alice có thể mang token B. Đồng bộ hóa một vài getter/setter cũng không giải quyết đầy đủ nếu trạng thái được thay giữa các pha. **Mỗi request giữ scope riêng** thay vì thay đổi singleton theo user.

### 6.2. Feign và RequestInterceptor

Feign `RequestInterceptor` thường dùng để gắn header cho outgoing request. Interceptor có thể là bean dùng chung: không nên giữ field `currentUserToken` hoặc `currentTenant` thay đổi theo request.

Nếu Feign đồng bộ chạy trong Spring MVC, có thể lấy authenticated context theo cơ chế framework ở đúng boundary rồi tạo request-specific headers. Nhưng code chạy trong `@Async`/executor có thể mất `SecurityContextHolder` hoặc reuse thread sai. Thiết kế tốt là **truyền ngữ cảnh đã xác minh tường minh** hoặc dùng context propagation được cấu hình và kiểm thử kỹ, không mặc nhiên dựa vào ThreadLocal.

## 7. WebClient/Reactor: truyền scope qua Reactor Context

Trong Spring WebFlux, cùng event-loop có thể xử lý nhiều request. `ThreadLocal` không phải kênh đáng tin để giữ user/tenant trong toàn bộ async pipeline. Reactor Context gắn dữ liệu theo **subscription**.

Ví dụ gateway reactive:

```java
package com.example.integration.orders;

import com.example.integration.security.VerifiedScope;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveOrderGateway {

    public record OrderSummary(String id, String state) {}

    public interface ReactiveTokenProvider {
        Mono<String> tokenFor(VerifiedScope scope, String audience);
    }

    private final WebClient webClient;
    private final ReactiveTokenProvider tokens;

    public ReactiveOrderGateway(
            WebClient webClient, ReactiveTokenProvider tokens) {
        this.webClient = webClient;
        this.tokens = tokens;
    }

    public Mono<OrderSummary> getOrder(String orderId) {
        return Mono.deferContextual(context -> {
            VerifiedScope scope = context.get(VerifiedScope.class);

            return tokens.tokenFor(scope, "orders-api")
                    .flatMap(accessToken -> webClient.get()
                            .uri("/api/orders/{id}", orderId)
                            .headers(headers -> {
                                headers.setBearerAuth(accessToken);
                                headers.set("X-Tenant-ID",
                                        scope.tenantId());
                            })
                            .retrieve()
                            .bodyToMono(OrderSummary.class));
        });
    }
}
```

Tầng ingress sau khi authenticate + authorize cần gắn `VerifiedScope` vào Reactor Context:

```java
return orderGateway.getOrder(orderId)
        .contextWrite(context ->
                context.put(VerifiedScope.class, verifiedScope));
```

Đoạn này là ý tưởng tại trusted ingress, không phải hướng dẫn tạo `verifiedScope` từ một header chưa xác minh. `Mono.deferContextual` đọc scope của **subscription đang chạy**, không dùng một field mutable được thay bởi request khác.

### 7.1. Context là dữ liệu theo subscription, không phải chứng nhận quyền

Reactor Context chỉ là **cơ chế truyền dữ liệu**. Ai tạo nội dung, khi nào xác minh và ai được phép thay đổi mới quyết định bảo mật. Nếu một operator tự ghi đè tenant trong Context bằng input của client, downstream vẫn có thể gọi sai.

- Context cần được tạo sau khi xác thực/authorize.
- Chỉ đưa dữ liệu cần thiết, không nhét refresh token hoặc raw session cookie vào Context.
- Nếu chain bị tách bằng `subscribe()` thủ công, context và cancellation có thể không được propagate như mong đợi.
- Với `retryWhen`, re-subscribe phải giữ nguyên validated scope và idempotency key; không lấy “current user” mới từ một singleton.
- Với `publishOn`/`subscribeOn`, Reactor Context được truyền theo subscription; các tích hợp MDC/ThreadLocal có điều kiện riêng, không coi MDC là nguồn sự thật.
- Nếu thiếu scope, **fail closed** thay vì dùng tenant mặc định hoặc system token có quyền rộng.

### 7.2. Ví dụ test ngữ cảnh trên hai subscriptions

```java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<String> scopedTenant =
        Mono.deferContextual(context ->
                Mono.just(
                        context.get(VerifiedScope.class).tenantId()));

VerifiedScope alice =
        new VerifiedScope("alice", "tenant-A", "session-1");
VerifiedScope bob =
        new VerifiedScope("bob", "tenant-B", "session-2");

StepVerifier.create(scopedTenant.contextWrite(context ->
        context.put(VerifiedScope.class, alice)))
        .expectNext("tenant-A")
        .verifyComplete();

StepVerifier.create(scopedTenant.contextWrite(context ->
        context.put(VerifiedScope.class, bob)))
        .expectNext("tenant-B")
        .verifyComplete();
```

Đây là **unit test cơ chế Context**, chưa chứng minh HTTP header/token được gắn đúng. Network integration test phải capture requests thực nhận ở mock upstream để xác minh không có cross-tenant leakage.

## 8. Async executor, ThreadLocal và SecurityContextHolder

Trong mô hình servlet Spring MVC, security context thường được truy cập qua `SecurityContextHolder` và có thể dựa trên thread-bound strategy. Một worker thread trong executor được tái sử dụng cho nhiều tasks, nên một `ThreadLocal` tự tạo dễ giữ lại context cũ.

**Mẫu lỗi:**

```java
private static final ThreadLocal<String> CURRENT_TENANT =
        new ThreadLocal<>();

// Task A:
CURRENT_TENANT.set("tenant-A");
// Nếu exception khiến không remove(), worker thread có thể
// chạy task B và đọc nhầm tenant-A.
```

Nếu bắt buộc dùng ThreadLocal cho một đoạn code legacy, phải cleanup trong `finally`:

```java
try {
    CURRENT_TENANT.set(validatedScope.tenantId());
    doLegacyWork();
} finally {
    CURRENT_TENANT.remove();
}
```

Nhưng đây **không phải** lý do để dùng ThreadLocal làm API propagation chính. Cách đơn giản, dễ test nhất là **truyền `VerifiedScope` qua tham số method**. Khi cần security context propagation chính thức cho executor, dùng wrapper/`TaskDecorator`/`DelegatingSecurityContextExecutor` tương thích Spring Security theo đúng version, và test trường hợp thread reuse, cancellation, exception và logout.

**Không** bật `MODE_INHERITABLETHREADLOCAL` rồi giả định mọi thread pool sẽ dùng đúng user. Inherited context có thể được copy tại lúc tạo thread, không đúng với request được xử lý sau này.

## 9. Token và credential cache: cache key phải bao phủ security scope

Một token cache thiếu chiều phân vùng là nguồn rò quyền đặc biệt nguy hiểm.

**Sai:**

```text
key = clientRegistrationId
value = accessToken
```

Khi cùng client registration phục vụ nhiều user hoặc tenant, token của Alice có thể bị trả cho Bob.

**Đúng về nguyên tắc:**

```text
key = (
    issuer / client_registration,
    principal_id,
    tenant_id,
    session_or_authorized_grant_identity,
    requested_scopes,
    audience_or_resource
)
value = token_state + expiry + refresh_generation
```

Không phải hệ thống nào cũng cần tất cả trường; **cache key phải chứa mọi chiều có thể làm thay đổi danh tính và quyền**. Với client credentials thực sự là service identity không gắn user, có thể cache theo service registration + audience/scope thay vì chia per-user, nhưng không tự biến token đó thành “delegated user token”.

### 9.1. Spring OAuth2AuthorizedClientManager không tự giải quyết mọi khóa tenant

Trong Spring Security OAuth2 Client, authorized client thường được gắn với client registration và principal; provider/service/repository quyết định cách lưu. **Không tự giả định** authorized client store mặc định bao gồm tenant, session hoặc audience tùy biến.

Nếu cùng principal có nhiều tenant hoặc nhiều authorization sessions, kiến trúc cần thiết kế rõ khóa lưu/token broker hoặc phân biệt grant identity tương ứng. Chỉ nối chuỗi tùy tiện như `tenant + ":" + user` dễ gây collision, nhầm encoding và không giải quyết session isolation. Nên dùng typed composite key và data model rõ ràng.

Khi refresh token được rotate, cập nhật access token, refresh token, expiry và generation **nguyên tử** trong đúng record. Một user logout không được làm mất token của user khác, nhưng cũng không được vô tình dùng token của một session khác để che lỗi session đã bị revoke.

### 9.2. Kiểm tra sai audience, scope và principal

Trước khi gắn token vào outbound request:

- Token thuộc đúng issuer/trust domain.
- Token được cấp cho đúng audience/resource server.
- Scope/role phù hợp với action được phép.
- Principal/tenant/session tương ứng với `VerifiedScope`.
- Token chưa expired/revoked theo chính sách và còn đủ TTL cho lời gọi.
- Nếu phải token exchange/on-behalf-of, dùng chuẩn và flow được authorization server hỗ trợ; không tự giả danh user bằng header.

Mã minh họa `ScopedTokenProvider` không phải policy engine. Nó cần được triển khai bằng provider/authorized client manager có khả năng phân vùng và kiểm thử thực tế.

### 9.3. Token cache và stale permissions

User có thể vừa bị xóa khỏi tenant A trong lúc access token vẫn còn hạn. Tùy kiến trúc, authorization server/resource server dùng token ngắn hạn, introspection, event-driven revocation hoặc policy lookup để giảm cửa sổ quyền cũ. **Cache token hợp lệ về mặt chữ ký không chứng minh quyền tenant vẫn đang hợp lệ** nếu dữ liệu membership đã thay đổi.

## 10. Cookie và phiên xác thực: tránh shared cookie jar

Cookie là một nguồn trạng thái khác với Bearer token. Một số upstream dùng session cookie; nếu client HTTP dùng **CookieStore dùng chung**, request của user B có thể nhận cookie do upstream đặt khi phục vụ A.

```mermaid
sequenceDiagram
    participant A as Alice request
    participant C as Shared HTTP client + cookie store
    participant U as Partner API
    participant B as Bob request
    A->>C: API call cho Alice
    C->>U: Request Alice
    U-->>C: Set-Cookie: session=alice-session
    B->>C: API call cho Bob
    C->>U: Request với cookie alice-session (LỖI)
    U-->>B: Dữ liệu Alice bị rò
```

**Không cần chia connection pool theo user nếu HTTP requests mang authentication riêng và connection không có auth state.** Nhưng cookie/session state được lưu ở client cần tách riêng.

Các phương án:

1. **Service-to-service stateless:** tắt cookie management nếu upstream không yêu cầu cookie; mỗi request dùng token đúng audience.
2. **Upstream bắt buộc session cookie:** partition CookieStore theo user/tenant/session và kiểm soát lifecycle; cân nhắc per-session client state nhưng có thể dùng connection manager chung nếu transport cho phép an toàn.
3. **Browser frontend:** không forward toàn bộ cookie inbound sang API đối tác; chỉ forward cookie được phép theo hợp đồng, đúng domain và secure policy.
4. **Session bị logout/revoked:** xóa cookie/token/cached state tương ứng; không xóa nhầm session khác.

Với Apache HttpClient 5 Classic cho service-to-service stateless, có thể cấu hình:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient apacheClient = HttpClients.custom()
        .disableCookieManagement()
        .disableRedirectHandling()
        .build();
```

Mẫu này bỏ qua quản lý cookie tự động của Apache và tắt redirect tự động để tránh phát tán credentials ngoài host dự định. Quản lý `CloseableHttpClient` như bean dài hạn với destroy lifecycle, cấu hình TLS/pool/timeout riêng.

Không suy ra mọi JDK HttpClient hoặc Reactor Netty mặc định lưu cookie như browser. Tùy transport có hoặc không có cookie jar; rủi ro xuất hiện **khi ứng dụng cấu hình state dùng chung hoặc tự đặt `Cookie` header sai scope**. Phải xác minh HTTP client thực tế đang dùng.

### 10.1. Connection reuse khác credential reuse

HTTP/1.1 giữ socket TCP/TLS để giảm handshake; HTTP/2 có thể multiplex nhiều streams trên cùng connection. Đây là **tái sử dụng transport**, không cho phép tái sử dụng Authorization hoặc session của request trước.

Một số kiểu xác thực legacy có trạng thái gắn với connection (ví dụ một số cơ chế NTLM/Negotiate tùy stack); khi đó sharing connection giữa users có thể không an toàn. Phải xác minh hợp đồng auth scheme và policy route, tách pool/connection context nếu cần. **Đừng tự áp giả định stateless Bearer token lên mọi cơ chế xác thực.**

## 11. Business cache và HTTP response cache phải phân vùng

Cache có thể trả dữ liệu mà không gọi upstream, nên kiểm tra HTTP headers đúng vẫn chưa đủ.

**Anti-pattern:**

```java
@Cacheable(cacheNames = "orders", key = "#orderId")
public OrderSummary loadOrder(
        VerifiedScope scope, String orderId) {
    return gateway.getOrder(scope, orderId);
}
```

Nếu `orderId` chỉ duy nhất bên trong từng tenant hoặc API trả dữ liệu phụ thuộc user/permission, cache theo orderId có thể đưa kết quả A cho B.

Một key đúng hơn về nguyên tắc:

```text
cache_key = (
    tenant_id,
    resource_type,
    resource_id,
    data_visibility_or_authorization_scope,
    locale_or_representation_if_relevant
)
```

Nếu hai user cùng tenant có quyền khác nhau, chỉ thêm tenant là **chưa đủ**. Dữ liệu cá nhân hóa có thể cần subject ID hoặc permission fingerprint, hoặc **không cache dùng chung**. Nếu permission/revocation thay đổi, phải có TTL/invalidation phù hợp; token hết hạn không đồng nghĩa cache entry tự hết quyền.

### 11.1. HTTP shared cache, Vary và Cache-Control

Với response có dữ liệu cá nhân/tenant nhạy cảm:

- Cân nhắc `Cache-Control: private` hoặc `no-store` theo yêu cầu dữ liệu.
- Không tự cache response có Authorization trong shared cache nếu không tuân thủ semantics HTTP caching và authorization.
- Nếu representation phụ thuộc tenant header, phải hiểu `Vary` nhưng **không coi `Vary: X-Tenant-ID` là cơ chế authorization**.
- Không cache error body chứa user data mà bỏ principal/tenant khỏi cache key.
- Phân vùng application cache rõ hơn ở tầng domain, không chỉ dựa vào HTTP cache mặc định.

### 11.2. ID trùng giữa tenant là test bắt buộc

Tạo cùng resource ID `order-42` trong tenant A và B, trả hai nội dung khác nhau. Nếu cache key chỉ có order ID, test phải thất bại. Sau khi sửa, test phải chứng minh A luôn nhận A, B luôn nhận B, kể cả khi request chạy đan xen và cache warm trước.

## 12. URI, redirect, proxy và SSRF: token phải đi đúng đích

Phân tách user/tenant sẽ vô nghĩa nếu credential được gửi tới host do attacker kiểm soát.

**Quy tắc outbound:**

- Base URL/allowed host nên được cấu hình tin cậy, không nối trực tiếp user-supplied URL rồi gắn Authorization.
- Validate scheme HTTPS, host, port và redirect policy khi endpoint/target có thể thay đổi.
- Không tự động chuyển tiếp Authorization, Cookie, API key hoặc session headers khi redirect sang host khác.
- Cẩn thận DNS rebinding/metadata IP/internal network nếu ứng dụng có chức năng fetch URL người dùng nhập; cần network egress controls, DNS/IP validation và allowlist hợp lý.
- Khi dùng proxy, hiểu hop nào thấy URI/headers; dùng HTTPS và TLS verification, không tắt hostname verification để vượt lỗi.
- Nếu dùng signed URL, không tái sử dụng URL đã ký của tenant A cho tenant B.

```mermaid
flowchart TD
    A[Validated request scope] --> B{Target host trong allowlist?}
    B -->|Không| X[Từ chối outbound request]
    B -->|Có| C{Token audience đúng target?}
    C -->|Không| Y[Không gắn token / lỗi policy]
    C -->|Có| D[Gắn credentials đúng phạm vi]
    D --> E[HTTPS request]
    E --> F{Redirect?}
    F -->|Không| G[Đọc response và validate data scope]
    F -->|Có| H[Kiểm tra host/scheme/credential forwarding]
    H -->|Không hợp lệ| X
    H -->|Hợp lệ và policy cho phép| E
```

Một HTTP client có thể tự xử lý redirect theo cấu hình; hành vi forwarding Authorization giữa các host khác nhau phụ thuộc implementation. **Không đoán** transport “chắc chắn sẽ bỏ header”. Khi gọi API nhạy cảm, cân nhắc tắt auto redirects và xử lý redirect minh bạch theo policy.

## 13. Retry, timeout và cancellation không được đổi danh tính

Retry có thể chạy trên thread khác, được scheduler kích hoạt sau backoff hoặc phát sinh sau khi access token refresh. Trong các trường hợp đó:

- **User + tenant + operation ID** phải tiếp tục là cùng một intent.
- Session phải còn được phép theo policy; nếu session đã logout/revoke, không tự đổi sang session khác.
- Access token có thể được làm mới nhưng phải thuộc **cùng authorized grant/principal/tenant/audience**.
- Nếu retry POST, giữ idempotency key cùng fingerprint trong phạm vi tenant; không tạo business effect mới chỉ vì session đổi.
- Hết deadline/caller cancel thì dừng attempts mới và cleanup response body/connection.
- Không dùng token service quyền rộng làm fallback khi user token refresh thất bại nếu policy không cho phép.

```mermaid
sequenceDiagram
    participant A as Request Alice / Tenant A
    participant G as Gateway
    participant T as Scoped token manager
    participant U as Upstream
    A->>G: GET /orders/42 với VerifiedScope A
    G->>T: Token cho Alice/tenant A/audience
    T-->>G: AT-A1
    G->>U: GET + AT-A1 + Tenant A
    U-->>G: 401 invalid_token
    G->>T: Refresh cùng scope A
    T-->>G: AT-A2
    G->>U: Retry GET + AT-A2 + Tenant A
    U-->>G: 200 Order A-42
```

Nếu trong khoảng backoff Alice đổi active tenant từ A sang B trong UI, retry đang xử lý request của A **không được âm thầm chuyển scope sang B**. Cần đóng gói scope immutable cho operation và reauthorization theo policy trước retry nếu cần.

### 13.1. 401/403 và fallback

- `401 invalid_token` có thể dẫn đến refresh rồi replay **một lần** khi request replayable và flow hỗ trợ.
- `403` hoặc `insufficient_scope` thường không được chữa bằng refresh; phải kiểm tra permissions.
- Không đổi `tenantId` để tìm tenant nào trả 200.
- Không dùng credential của user khác khi token manager không tìm thấy token.
- Không trả dữ liệu từ cache tenant khác như fallback khi upstream timeout.

## 14. Quan sát và audit: đủ truy vết nhưng không lộ dữ liệu

Các trường nên ghi một cách có kiểm soát:

| Thuộc tính | Mục đích | Chú ý |
|---|---|---|
| Correlation ID / trace ID | Nối các hops | Không dùng làm bằng chứng authorization. |
| Outbound target service | Xác định dependency | Không log raw URL chứa secret. |
| Auth principal reference đã pseudonymize | Điều tra sự cố | Không đưa raw user ID làm metric tag cardinality lớn. |
| Tenant reference có kiểm soát | Audit cross-tenant access | Giới hạn truy cập và retention; metric aggregation cần low cardinality. |
| Session generation / token version | Điều tra refresh, revoke | Không log raw session ID/token. |
| Action và resource type | Audit quyền | Không ghi payload nhạy cảm. |
| Auth decision / deny reason | Phát hiện sai tenant, wrong audience | Không tiết lộ nội bộ trong public response. |
| Retry attempt / HTTP outcome | Kiểm tra identity giữ nguyên qua retry | Không đưa Authorization vào trace attribute. |
| Cache hit và cache partition | Phát hiện sai cache key | Không log cache data. |

**Metrics** nên dùng label có cardinality thấp: service, operation, status class, outcome category. Trace/log chuyên biệt có thể chứa subject/tenant reference được pseudonymize theo access policy. Không ghi Bearer token, cookie, refresh token, private key, Authorization header hoặc full response body nhạy cảm.

Bảo đảm tracing không vô tình propagate các headers nhạy cảm qua các vendor telemetry collectors. Bật redaction tại HTTP client logging, gateway, proxy và error handler.

## 15. Kiểm thử rò rỉ dữ liệu: concurrency là điều kiện bắt buộc

Một unit test “request của Alice có header đúng” chưa đủ. Nhiều lỗi chỉ xuất hiện khi requests **chạy đan xen** hoặc khi worker thread/session/token cache được tái sử dụng.

### 15.1. Test hai user, hai tenant, cùng HTTP client

Thiết lập:

- Scope A: `Alice / tenant-A / session-A / AT-A`.
- Scope B: `Bob / tenant-B / session-B / AT-B`.
- Shared `RestClient` hoặc `WebClient` dùng cùng HTTP connection pool.
- Mock upstream ghi lại headers và trả response có dấu hiệu tenant.

Test:

1. Gửi hàng trăm calls A và B đồng thời hoặc theo lịch đan xen.
2. Capture từng request ở upstream: `Authorization` và `X-Tenant-ID` phải khớp **cùng một scope**.
3. Không bao giờ có `AT-A + tenant-B` hoặc `AT-B + tenant-A`.
4. Mỗi response chỉ chứa dữ liệu tenant tương ứng.
5. Lặp lại khi 401/refresh, timeout, retry, cancellation và reuse connection.
6. Chạy thêm với HTTP/2 nếu connector được triển khai hỗ trợ.

Một HTTP test server thật (WireMock/MockWebServer/local server) tốt hơn mock gateway method vì nó kiểm tra chính headers mà transport thực sự gửi đi.

### 15.2. Test cùng user, hai tenant

Alice có quyền cả A lẫn B. Tạo order ID `42` ở hai tenant với dữ liệu khác nhau. Luân phiên gọi A/B, sau đó gọi đồng thời. Assert cache phân vùng và token manager chọn credential đúng tenant/audience.

Đây là test quan trọng vì một cache chỉ theo `userId` có thể vượt qua bài test hai user khác nhau, nhưng vẫn sai khi **một user thuộc nhiều tenant**.

### 15.3. Test cùng user, hai sessions

Alice có `S1` và `S2`; revoke S1, giữ S2:

- Request thuộc S1 phải thất bại theo policy, không tự mượn token của S2.
- Request thuộc S2 vẫn hoạt động nếu quyền còn hợp lệ.
- Token refresh của S2 không ghi đè token record của S1.
- Token cache không dùng một key `userId` duy nhất nếu session-level authorization khác nhau.
- Background retries của S1 không được tiếp tục bằng token của S2.

### 15.4. Test ThreadLocal và Reactive Context

- Tạo executor một worker để chạy task A rồi B; ép A ném exception. B không được đọc tenant A khi không có validated scope.
- Với Reactor, tạo hai subscriptions khác Context, dùng `publishOn`, `retryWhen` và timeout. Mỗi subscription phải giữ scope ban đầu.
- Với missing Context, gateway phải fail closed, không fallback về tenant default.
- Tránh dùng `Thread.sleep` làm điều kiện kiểm tra race; dùng `CountDownLatch`/`CyclicBarrier`, controlled mock server và StepVerifier.

### 15.5. Ma trận kiểm thử an ninh outbound

| Tình huống | Điều cần xác minh |
|---|---|
| Header tenant do attacker tự đặt | Ingress kiểm tra membership, không tin header thô. |
| User A thuộc tenant A nhưng gọi URL tenant B | 403 trước hoặc tại resource server; không trả data B. |
| User cùng lúc thuộc hai tenant | Token/cache key phân biệt A và B. |
| Hai sessions cùng user; revoke một session | Session còn lại không bị lẫn, session đã revoke không được dùng lại. |
| Client dùng chung pool, concurrent requests | Không trộn Authorization, Cookie, tenant headers. |
| Token refresh gần expiry | Authorized client/token store phân vùng đúng principal/tenant/session. |
| Feign interceptor singleton có mutable field | Test phát hiện lệch identity; sửa sang request-specific state. |
| Reactor Context bị mất qua async boundary | Fail closed, không tự dùng token toàn cục. |
| ThreadLocal còn dữ liệu sau exception | Cleanup đúng; request sau không đọc context cũ. |
| Shared cookie store nhận Set-Cookie từ upstream | Không forward cookie tenant A cho B. |
| Cache orderId trùng giữa hai tenants | Không có cache poisoning/cross-tenant response. |
| Redirect sang host không tin cậy | Không gửi Authorization/Cookie và không follow trái policy. |
| Base URL từ input người dùng | SSRF guard chặn internal/metadata endpoint không được phép. |
| Retry sau khi UI đổi active tenant | Retry giữ scope A cho operation A hoặc dừng theo auth policy. |
| Logout khi đang queue/backoff | Recheck session theo policy, không mượn session khác. |
| HTTP 403 từ upstream | Không đổi tenant hoặc đổi token khác để “thử” quyền. |
| Log/tracing bật debug | Token, cookie, session secret, PII được redacted. |
| HTTP/2 multiplex nhiều callers | Mỗi stream mang headers đúng request dù cùng connection. |

### 15.6. Kiểm thử cache và audit

Bật cache trong integration test, gọi `tenant A / order 42` rồi `tenant B / order 42`; assert response khác nhau đúng theo nguồn. Tiếp tục thay role của Alice trong tenant A và xác minh policy invalidation/TTL. Kiểm tra audit record có subject/tenant/action/outcome đúng, nhưng không chứa token.

## 16. Bài thực hành: thiết kế PartnerOrderGateway đa tenant

**Bối cảnh:** Order Service phục vụ hai tenant A/B, mỗi tenant có hàng nghìn user. Mỗi user có thể có nhiều phiên đăng nhập. Service gọi Partner Orders API qua Spring `RestClient` hoặc `WebClient` dùng chung connection pool. Partner có Bearer token theo user hoặc service token với tenant authorization riêng. Có token refresh, retry 401, cache kết quả và tính năng download.

**Nhiệm vụ:**

1. Định nghĩa `VerifiedScope` bất biến gồm subject, tenant và session reference; tạo scope chỉ sau authenticate/authorize.
2. Thiết kế outbound token provider phân vùng theo registration, principal, tenant, session/grant và audience/scope; không để token xuất hiện trong log.
3. Dùng shared HTTP client nhưng gắn Authorization/tenant vào **từng request**. Không có biến singleton `currentTenant` hoặc `currentToken`.
4. Với WebClient, dùng `Mono.deferContextual` và `contextWrite` tại trusted ingress; test context qua hai subscriptions.
5. Phân tách response cache theo tenant và visibility/permission; dùng cùng order ID giữa hai tenant để chứng minh không lẫn.
6. Nếu Partner dùng cookies, tắt shared cookie management hoặc partition CookieStore theo session; chứng minh request Bob không nhận cookie Alice.
7. Kiểm tra redirect host/scheme và token audience trước khi gửi; ngăn SSRF và credential leakage.
8. Khi access token hết hạn, refresh có coordination đúng token identity; chỉ replay một request an toàn, không chuyển scope sau logout/switch tenant.
9. Cài deadline, retry và connection pool; xác nhận các cơ chế đó không làm mất context hoặc reuse session khác.
10. Kiểm thử 100 requests xen kẽ A/B, cùng user hai tenant, cùng user hai sessions, one-session revoke, 401 refresh, 403, redirect và HTTP/2 multiplex.
11. Thiết kế audit/tracing không tiết lộ token và giữ metric cardinality thấp.

**Tiêu chí đạt:** Mỗi request gửi đúng credential và tenant; downstream verify authorization độc lập; token, cookie, cache và retries không làm lẫn user/tenant/session; không có endpoint nào nhận credentials sai audience; concurrency tests và security tests bắt được anti-pattern.

## 17. Sai lầm thường gặp và tổng kết

- **“Dùng HTTPS rồi nên không thể rò tenant.”** TLS bảo vệ transport, không phân biệt người dùng ở logic ứng dụng.
- **“Mỗi tenant phải có TCP connection pool riêng.”** Không bắt buộc với stateless Bearer auth; cần tách credential, cookie và auth state, không nhầm với socket.
- **“Có `X-Tenant-ID` là đủ authorization.”** Header do caller gửi có thể giả mạo, downstream phải kiểm tra policy/token.
- **“Cache theo `userId` đã an toàn.”** Một user có thể thuộc nhiều tenant và nhiều sessions; cache còn phụ thuộc quyền/audience.
- **“Cache theo order ID là đủ vì ID là duy nhất.”** ID có thể trùng giữa tenant; response còn có thể phụ thuộc visibility.
- **“Dùng `defaultHeader(Authorization)` với token người dùng hiện tại.”** Shared client có thể làm rò token qua các requests khác.
- **“Singleton giữ `currentTenant` giúp giảm truyền tham số.”** Mutable shared state có race.
- **“ThreadLocal truyền ngữ cảnh tự động qua mọi async.”** Executor và Reactor có semantics khác nhau; cần propagation/cleanup đúng.
- **“Reactor Context tự xác thực người dùng.”** Context chỉ truyền dữ liệu, không thay authorization.
- **“Token cache keyed by client registration là đủ.”** Delegated tokens còn phụ thuộc principal, tenant, session và resource.
- **“User logout, cứ dùng token của một session khác.”** Session boundary phải được bảo vệ.
- **“CookieStore dùng chung là vô hại vì HTTP client có TLS.”** Cookie session của A có thể được gửi sang B.
- **“401/403 thì đổi tenant/token để thử cho thành công.”** Có thể trở thành privilege escalation/confused deputy.
- **“Retry sau khi đổi tenant dùng context mới nhất.”** Một operation phải giữ scope đã xác minh hoặc dừng.
- **“HTTP/2 multiplex đồng nghĩa phải dùng chung auth.”** Mỗi stream vẫn cần headers và authorization đúng request.
- **“Chỉ test một user thì đủ.”** Lỗi leakage thường chỉ lộ ra dưới concurrency, multi-tenant, multi-session và retry.

**Ghi nhớ:** Phân tách dữ liệu đầu ra phải được bảo đảm qua **nhiều ranh giới**: ingress authentication, tenant authorization, immutable request scope, credential/token store, per-request headers, cookie state, response cache, retry/cancellation, resource server enforcement và audit. Shared HTTP client/connection pool có thể an toàn nếu request-level state được cô lập đúng; ngược lại, tạo client mới cho mỗi request không chữa được cache key hay authorization sai.

**Tự kiểm tra:** Vì sao `userId` không đủ để định nghĩa một outbound security scope? Nếu hai tenants có cùng order ID, cache key phải bổ sung gì? Vì sao `SecurityContextHolder`/ThreadLocal không tự an toàn trên một executor? Nếu user đổi tenant khi retry đang backoff, request tiếp theo nên dùng tenant nào? Khi một shared CookieStore chứa session cookie của Alice, điều gì có thể xảy ra ở request của Bob? Khi Order Service có service token quyền rộng, cần kiểm tra gì trước khi đọc dữ liệu tenant B theo yêu cầu từ user A?
