# Separating Data Across Users, Tenants, and Authentication Sessions

## 1. Objective and Context

This lesson belongs to the **Outbound Security** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients: URIs, headers, HTTP methods and responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing.

In multi-user and multi-tenant applications, a technically valid HTTP request can still become a **severe security incident** if it sends another party's access token, tenant ID, cookie, or cached data. For example:

- Employee Alice in tenant A views order A-123.
- Bob in tenant B simultaneously views order B-456.
- Both calls pass through the **same instance** of Order Service and the **same pooled HTTP client**.
- An interceptor stores `Authorization` in a global field, or a cache keys solely by `orderId`.
- Result: Bob's request may carry Alice's access token or return tenant A's data.

HTTPS alone does not solve this. TLS protects the wire; it does not ensure **request X's context never bleeds into request Y**.

After this lesson, you will be able to:

1. Distinguish **user**, **tenant**, **authentication session**, **service principal**, and **single outbound request context** identities.
2. Build ingress authorization rules and propagate accurate identities/permissions downstream.
3. Prevent data leaks across `RestClient`, `WebClient`, Feign, HTTP headers, cookie jars, token managers, and caches.
4. Separate safe connection pooling from auth state attached to connections or cookie stores.
5. Design immutable contexts for blocking threads, executors, and Reactor Context.
6. Isolate tokens, caches, retries, redirects, logging, tracing, and idempotency within proper scopes.
7. Write concurrency tests that detect cross-user, cross-tenant, and cross-session leakage.

**Assumptions:** Java 17+, Spring Framework 6.x / Spring Boot 3.x, and OAuth2/JWT or equivalent auth mechanisms. Code snippets depict design boundaries and must connect to real system authentication/authorization; never create security merely by adding a header.

## 2. Four Identity Layers That Must Not Be Conflated

A single request involves several related identities:

| Concept | Example | Question Answered |
|---|---|---|
| **User / subject** | `user-17` | Who is the authenticated user? |
| **Tenant / organization** | `tenant-A` | Which organizational boundary does the requested data belong to? |
| **Authentication session** | `session-9` | Which login/authorization session is active and still valid? |
| **Client / service principal** | `order-service` | Which application is calling upstream? |
| **Operation / request** | `request-abc` | Which specific HTTP call is executing? |
| **Token audience / scope** | `orders-api`, `orders.read` | At which resource server and with what permissions is the credential valid? |

**User does not equal tenant.** One user can belong to multiple tenants with different roles in each. **Tenant does not equal session.** One user can sign in from multiple devices, each session carrying its own lifetime, refresh token, and revocation state.

**Session does not equal HTTP TCP connection.** A single connection can serve requests from multiple users/tenants, especially under HTTP keep-alive and HTTP/2 multiplexing. Sessions must be isolated at the security/application layer, never bound by default to a socket.

### 2.1. Example: User Switches Active Tenant

Alice has permissions in both tenant A and tenant B:

```text
Alice / session S1 / active tenant A
    -> GET /orders/101
    -> downstream may read only A's order

Alice / session S1 / active tenant B
    -> GET /orders/101
    -> downstream may read only B's order
```

Despite identical `userId`, `sessionId`, and `orderId`, results must never be cached or authorized as the same resource. Tenant selection is **scoped to one call**, not a global field mutable by another request.

### 2.2. Example: User Logged Into Two Sessions

```text
Alice / session S1 / tenant A / token generation 4
Alice / session S2 / tenant A / token generation 1
```

If S1 logs out or its refresh token is revoked, S2 remaining valid must never allow S1 requests to borrow S2's credentials. Session isolation is vital for delegated OAuth, session revocation, step-up authentication, and token rotation.

## 3. Threat Model: Where Can Data Mix Between Requests?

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

Common leak sources:

- **Shared default headers:** placing user A's Bearer token on `RestClient.Builder.defaultHeader` or global Feign config and reusing it for B.
- **Mutable singletons:** beans holding `currentTenant` or `currentUserToken` fields read/written concurrently across threads.
- **Insufficient token cache keys:** keying by `clientId` while omitting `principal`, `tenant`, `session`, `scope`, or `audience` where those dimensions matter.
- **Tenant-missing business caches:** caching orders by `orderId` without tenant and authorization scope.
- **Shared cookie stores:** HTTP client automatically saving A's session cookie and attaching it to B's request.
- **Uncleaned `ThreadLocal`:** reused worker threads retaining the previous request's security context.
- **Mispropagated reactive context:** using mutable/global fields or `ThreadLocal` in WebFlux instead of Reactor Context; losing context across retries/subscriptions.
- **Redirects/SSRF:** credential-bearing requests redirected to untrusted hosts.
- **Async work post-logout:** jobs holding revoked tokens or sessions without rechecking.
- **Logging/tracing:** writing `Authorization`, `Cookie`, user data, tokens, or tenant data into broadly readable sinks.

The objective is establishing an **invariant**: every outbound request uses only the identity, tenant, session, and credentials verified for **that exact operation**.

## 4. Establish the Trust Boundary at Ingress

An HTTP client cannot tell which tenant a user belongs to if ingress merely forwards an untrusted header. Authenticate and authorize before building any outbound scope.

Typical workflow:

1. Authenticate caller's token/cookie via standard checks (issuer, audience, signature or introspection, expiry, revocation per policy).
2. Determine `subjectId`, current session, and tenants the subject may access.
3. Treat tenant selection from route/header/body **strictly as a scope-selection request**.
4. Verify the user is genuinely authorized for that tenant and specific action/resource.
5. Construct a **validated, immutable outbound scope** for one operation.
6. Pass the scope to the gateway/HTTP client; downstream must still independently verify token and tenant authorization.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Order API
    participant P as Authorization Policy
    participant G as Outbound Gateway
    participant R as Resource Server
    U->>A: GET /tenants/A/orders/101 + login credential
    A->>A: Authenticate user and session
    A->>P: Is user allowed to read order 101 of tenant A?
    P-->>A: Allow / Deny
    alt Allow
        A->>G: VerifiedScope(user, tenant A, session)
        G->>R: Right audience token + tenant context
        R->>R: Verify token + enforce tenant/data ownership
        R-->>G: Tenant A data only
    else Deny
        A-->>U: 403, no downstream call
    end
```

**Never treat client-supplied `X-Tenant-ID`, `X-User-ID`, or `X-Session-ID` as verified identity.** They may help routing/observability, yet never replace token verification and policy. When a service mesh/gateway injects trusted identity headers, the backend may trust them only across clear network boundaries with anti-spoofing guarantees; same-named headers from the Internet must be stripped/overwritten at ingress.

### 4.1. Confused Deputy: Service Holds Broader Privileges Than the User

Order Service might hold a client-credentials token permitted to read all orders. Alice is allowed only tenant A, yet if Order Service uses its broad service token while reading tenant B from Alice's query, it becomes a **confused deputy**: using the service's privileges to perform actions forbidden to the user.

Mitigations:

- Authorize user + tenant + action **before** using any service token.
- Scope downstream requests to the verified tenant.
- Keep independent tenant/resource-ownership enforcement at the resource server.
- Use token delegation / OAuth token exchange / on-behalf-of flows where architecture permits rather than faking user delegation via `X-User-ID`.
- Narrow service-token scopes and audiences under least privilege.

## 5. Immutable Outbound Context: What Travels with the Request?

A value object holding **verified** identifiers, never raw HTTP inputs:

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

**Prerequisite:** `VerifiedScope` must be instantiated only after authentication + authorization at a trust boundary. A non-blank constructor check **does not prove validity**. Never let a controller construct `new VerifiedScope(userHeader, tenantHeader, sessionHeader)` and assume safety.

Keep tokens inside providers/credential stores keyed by scope rather than embedding tokens in this record, preventing `toString()` from accidentally printing secrets. `sessionRef` is an internal handle/identifier, not a raw cookie value; never log raw session IDs.

**Immutability** guarantees an in-flight request cannot suddenly flip to another tenant when a user opens a new tab or another task switches their active tenant.

### 5.1. At Which Moments Must Permissions Be Checked?

- **Ingress:** authenticate caller/session and verify user's tenant membership.
- **Before outbound call:** operation scope still valid; target/audience allowlisted.
- **At resource server:** verify credentials and enforce authorization on actual resources.
- **After long waits/retries:** consider re-checking session revocation/permissions if policy demands. Never trust a stale request context forever just because it passed at submission time.
- **Before writing/caching:** tag results and cache entries with exact tenant/owner.

Multi-hop data flows require checks at every security boundary. Never push full security responsibility onto a single HTTP client header.

## 6. Synchronous `RestClient`: Per-Request Headers, Never Singleton State

Spring `RestClient` can live as a shared singleton bean. That **does not mean `Authorization` and tenant ID may be shared state**. Each request must acquire credentials for its current `VerifiedScope`.

Example HTTP gateway:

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

Security preconditions of this example:

- `client` uses a fixed base URL pointing to a trusted upstream with HTTPS and proper TLS config.
- `scope` is already authenticated/authorized rather than taking `tenantId` straight from untrusted request bodies.
- `tokenProvider.tokenFor` returns a token valid strictly for the **matching subject/tenant/session and audience**. This abstraction must be properly implemented; an interface alone grants zero safety.
- Downstream treats `X-Tenant-ID` only as context/hint, verifying it matches the credential and resource ownership.
- Never write `accessToken` to logs, exceptions, metrics, or traces.
- Classify upstream HTTP 404/403 per contract; never fall back to another tenant.

`RestClient` and its HTTP connection pool can safely be shared once request-scoped headers and token states are properly isolated. There is no need to allocate a new `RestClient` per user to avoid header leaks—doing so wastes connections and TLS handshakes.

### 6.1. Anti-Pattern: Mutable Singleton Holding Current Token

```java
// NEVER use this pattern in a singleton bean.
public class UnsafeGateway {
    private String currentBearerToken;
    private String currentTenant;

    void setCurrentUser(String token, String tenant) {
        currentBearerToken = token;
        currentTenant = tenant;
    }

    // Another thread can overwrite token/tenant
    // before the request executes.
}
```

If Alice's request sets token A and gets preempted, Bob's request sets token B, and Alice resumes sending, Alice's request can carry token B. Synchronizing getters/setters will not fix state mutated across phases. **Every request must carry its own scope** rather than mutating a per-user singleton.

### 6.2. Feign and `RequestInterceptor`

Feign `RequestInterceptor` is commonly used to attach outgoing headers. Because interceptors are typically shared beans, never store per-request `currentUserToken` or `currentTenant` fields on them.

When synchronous Feign runs inside Spring MVC, authenticated context can be read via framework mechanisms at the right boundary to build request-specific headers. Yet code running inside `@Async`/executors can drop `SecurityContextHolder` or reuse polluted threads. Prefer **passing verified context explicitly** or using carefully configured and tested context propagation rather than blindly trusting `ThreadLocal`.

## 7. `WebClient`/Reactor: Propagate Scope via Reactor Context

In Spring WebFlux, a single event loop processes many concurrent requests. `ThreadLocal` is not a reliable channel to preserve user/tenant across an async pipeline. Reactor Context attaches data per **subscription**.

Reactive gateway example:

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

Trusted ingress attaches `VerifiedScope` to Reactor Context after authentication and authorization:

```java
return orderGateway.getOrder(orderId)
        .contextWrite(context ->
                context.put(VerifiedScope.class, verifiedScope));
```

This assumes trusted ingress rather than constructing `verifiedScope` from an unverified header. `Mono.deferContextual` reads the **active subscription's** scope rather than a mutable field overwritten by another request.

### 7.1. Context Is Per-Subscription Transport, Not Proof of Authorization

Reactor Context is strictly a **data-passing mechanism**. Who populates it, when verification happens, and who can overwrite it determine security. If an operator overwrites the Context tenant with client input, downstream can still make unauthorized calls.

- Populate Context only after authentication/authorization.
- Store only minimal fields; never store refresh tokens or raw session cookies in Context.
- Splitting a chain with manual `subscribe()` can drop context and cancellation propagation.
- On `retryWhen`, resubscriptions must keep the validated scope and idempotency key rather than reading "current user" from a singleton.
- Across `publishOn`/`subscribeOn`, Reactor Context flows per subscription; MDC/`ThreadLocal` bridges carry caveats and should never be treated as the source of truth.
- When scope is missing, **fail closed** rather than falling back to a default tenant or broad system token.

### 7.2. Testing Context Isolation Across Two Subscriptions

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

This is a **Context mechanism unit test**; it does not yet prove HTTP headers/tokens are wired right. Network integration tests must capture requests received by a mock upstream to prove zero cross-tenant leakage.

## 8. Async Executors, `ThreadLocal`, and `SecurityContextHolder`

In servlet Spring MVC, security context usually lives in `SecurityContextHolder`, often backed by thread-bound strategies. Because executor worker threads are reused across tasks, a custom `ThreadLocal` easily leaks stale context.

**Broken pattern:**

```java
private static final ThreadLocal<String> CURRENT_TENANT =
        new ThreadLocal<>();

// Task A:
CURRENT_TENANT.set("tenant-A");
// If an exception skips remove(), the worker thread can
// run task B and read stale tenant-A.
```

If legacy code forces using a `ThreadLocal`, always clean up in `finally`:

```java
try {
    CURRENT_TENANT.set(validatedScope.tenantId());
    doLegacyWork();
} finally {
    CURRENT_TENANT.remove();
}
```

Still, that is **no reason** to make `ThreadLocal` your primary propagation API. The cleanest, most testable design is **passing `VerifiedScope` as a method parameter**. Where formal executor propagation is needed, use Spring Security wrappers/`TaskDecorator`/`DelegatingSecurityContextExecutor` matching your version, testing thread reuse, cancellation, exceptions, and logouts.

**Never** enable `MODE_INHERITABLETHREADLOCAL` assuming every thread pool will use the right user. Inherited contexts copy at thread creation time, diverging from requests handled later.

## 9. Token and Credential Caches: Cache Keys Must Cover Security Scope

A token cache missing partitioning dimensions is a critical privilege-leak bug.

**Wrong:**

```text
key = clientRegistrationId
value = accessToken
```

When one client registration serves multiple users or tenants, Alice's token can be handed to Bob.

**Right in principle:**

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

Not every system needs every field; the **cache key must include every dimension capable of changing identity or permissions**. For true service-level `client_credentials` with no user context, keying by service registration + audience/scope makes sense—never rebranding that token as a "delegated user token."

### 9.1. Spring `OAuth2AuthorizedClientManager` Does Not Automatically Partition Custom Tenant Keys

In Spring Security OAuth2 Client, authorized clients bind to client registration and principal; storage depends on the provider/service/repository. **Never assume** the default authorized-client store automatically distinguishes custom tenants, sessions, or audiences.

If one principal spans multiple tenants or authorization sessions, explicitly design storage keys/token brokers or separate grant identities. Naive string concatenation like `tenant + ":" + user` invites collisions and encoding bugs while still missing session isolation. Prefer typed composite keys and clean data models.

When rotating refresh tokens, update access token, refresh token, expiry, and generation **atomically** in the exact record. Logging out one user must never drop another user's token, nor silently fall back to another session's token to mask a revoked session.

### 9.2. Checking Wrong Audience, Scope, or Principal

Before attaching a token to an outbound request:

- Token belongs to the right issuer/trust domain.
- Token was issued for the right audience/resource server.
- Scope/roles authorize the requested action.
- Principal/tenant/session matches `VerifiedScope`.
- Token is neither expired nor revoked per policy, with sufficient TTL remaining for the call.
- When token exchange/on-behalf-of is needed, use authorization-server-supported standards rather than impersonating users via headers.

The sample `ScopedTokenProvider` is not a policy engine; back it with a properly partitioned provider/authorized-client manager and test it under real scenarios.

### 9.3. Token Caches and Stale Permissions

A user can be removed from tenant A while an access token remains unexpired. Depending on architecture, authorization/resource servers pair short-lived tokens with introspection, event-driven revocation, or policy lookups to shrink stale-permission windows. **A cryptographically valid cached token does not prove tenant membership is still active** if permissions changed.

## 10. Cookies and Authentication Sessions: Avoid Shared Cookie Jars

Cookies represent another form of state distinct from Bearer tokens. Some upstreams use session cookies; if an HTTP client holds a **shared `CookieStore`**, user B's request can transmit a cookie issued while serving A.

```mermaid
sequenceDiagram
    participant A as Alice request
    participant C as Shared HTTP client + cookie store
    participant U as Partner API
    participant B as Bob request
    A->>C: API call for Alice
    C->>U: Alice request
    U-->>C: Set-Cookie: session=alice-session
    B->>C: API call for Bob
    C->>U: Request carrying alice-session cookie (BUG)
    U-->>B: Alice's data leaked
```

**You do not need separate TCP connection pools per user when HTTP requests carry per-request auth and connections hold no auth state.** However, client-stored cookie/session state must be isolated.

Options:

1. **Stateless service-to-service:** disable cookie management when upstreams need no cookies; each request carries an audience-scoped token.
2. **Upstream requires session cookies:** partition `CookieStore` per user/tenant/session and manage lifecycle; isolate per-session client state while optionally sharing the underlying connection manager if transport permits safely.
3. **Browser frontends:** never forward all inbound cookies to partner APIs; forward only contract-permitted cookies matching domain and secure policies.
4. **Session logged out/revoked:** clear matching cookies/tokens/cached state without touching other sessions.

With Apache HttpClient 5 Classic for stateless service-to-service calls:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient apacheClient = HttpClients.custom()
        .disableCookieManagement()
        .disableRedirectHandling()
        .build();
```

This disables Apache automatic cookie management and automatic redirects so credentials cannot spread beyond intended hosts. Manage `CloseableHttpClient` as a long-lived bean with destroy lifecycle alongside explicit TLS/pool/timeout configuration.

Never assume every JDK `HttpClient` or Reactor Netty instance stores cookies like a browser by default. Cookie-jar presence varies by transport; risk arises **whenever applications enable shared state or manually inject scoped `Cookie` headers incorrectly**. Verify the exact HTTP client you use.

### 10.1. Connection Reuse Differs from Credential Reuse

HTTP/1.1 keeps TCP/TLS sockets open to avoid handshakes; HTTP/2 multiplexes streams on one connection. That is **transport reuse**, not permission to reuse `Authorization` or prior-request sessions.

Some legacy auth schemes bind state to the connection (such as certain NTLM/Negotiate setups depending on stack); in those cases sharing connections across users is unsafe. Verify auth scheme contracts and route policies, isolating pools/connections where needed. **Never project stateless Bearer assumptions onto every auth protocol.**

## 11. Business Caches and HTTP Response Caches Must Be Partitioned

Caches serve data without calling upstreams, so checking HTTP headers alone is never enough.

**Anti-pattern:**

```java
@Cacheable(cacheNames = "orders", key = "#orderId")
public OrderSummary loadOrder(
        VerifiedScope scope, String orderId) {
    return gateway.getOrder(scope, orderId);
}
```

If `orderId` is unique only within each tenant, or API data varies by user/permission, keying solely by `orderId` can hand A's response to B.

A sounder key structure:

```text
cache_key = (
    tenant_id,
    resource_type,
    resource_id,
    data_visibility_or_authorization_scope,
    locale_or_representation_if_relevant
)
```

If two users in the same tenant hold different permissions, adding tenant alone is **still insufficient**. Personalized data may require subject ID or permission fingerprints, or **no shared caching**. When permissions or revocations change, enforce matching TTLs/invalidations; an expired token does not automatically invalidate a cached entry.

### 11.1. HTTP Shared Caches, `Vary`, and `Cache-Control`

For responses holding sensitive personal or tenant data:

- Consider `Cache-Control: private` or `no-store` per data sensitivity.
- Never let shared caches store responses to `Authorization`-bearing requests unless adhering strictly to HTTP caching/auth semantics.
- When representations vary by tenant header, understand `Vary`, yet **never treat `Vary: X-Tenant-ID` as an authorization mechanism**.
- Never cache user-data-bearing error bodies without principal/tenant in the cache key.
- Partition application caches explicitly in the domain layer rather than leaning on implicit HTTP caches.

### 11.2. Colliding IDs Across Tenants Is a Mandatory Test

Create identical resource ID `order-42` in tenants A and B with distinct payloads. A cache keyed solely by order ID must fail this test. After fixing, prove A always receives A and B always receives B, even under interleaved concurrent requests with a pre-warmed cache.

## 12. URIs, Redirects, Proxies, and SSRF: Tokens Must Reach Only the Intended Target

User/tenant isolation collapses if credentials are transmitted to an attacker-controlled host.

**Outbound rules:**

- Configure base URLs/allowed hosts from trusted config; never concatenate user-supplied URLs and attach `Authorization`.
- Validate HTTPS scheme, host, port, and redirect policy when targets can vary.
- Never auto-forward `Authorization`, `Cookie`, API keys, or session headers across host redirects.
- Guard against DNS rebinding, metadata IPs, and internal networks whenever fetching user-supplied URLs via egress controls, DNS/IP validation, and strict allowlists.
- Through proxies, understand which hops see URIs/headers; use HTTPS with TLS verification and never disable hostname checks to work around errors.
- For signed URLs, never reuse tenant A's signed URL for tenant B.

```mermaid
flowchart TD
    A[Validated request scope] --> B{Target host in allowlist?}
    B -->|No| X[Reject outbound request]
    B -->|Yes| C{Token audience matches target?}
    C -->|No| Y[Omit token / policy error]
    C -->|Yes| D[Attach scoped credentials]
    D --> E[HTTPS request]
    E --> F{Redirect?}
    F -->|No| G[Read response and validate data scope]
    F -->|Yes| H[Check host/scheme/credential forwarding]
    H -->|Invalid| X
    H -->|Valid and policy-permitted| E
```

HTTP clients may handle redirects automatically depending on config; whether `Authorization` strips on cross-host redirects varies by implementation. **Never guess** that the transport "definitely drops the header." On sensitive APIs, disable auto-redirects and handle redirects transparently under policy.

## 13. Retries, Timeouts, and Cancellation Must Never Switch Identities

Retries can execute on another thread, trigger via scheduler after backoff, or follow an access-token refresh. Across all of those:

- **User + tenant + operation ID** must preserve the original intent.
- The session must still be permitted under policy; if logged out or revoked, never switch to another session.
- Access tokens may refresh, yet only for the **exact same authorized grant/principal/tenant/audience**.
- When retrying POSTs, preserve the tenant-scoped idempotency key and fingerprint rather than creating new business effects across session changes.
- When deadline expires or caller cancels, stop new attempts and clean up response bodies/connections.
- Never fall back to a broad service token if user-token refresh fails unless policy explicitly authorizes it.

```mermaid
sequenceDiagram
    participant A as Alice / Tenant A Request
    participant G as Gateway
    participant T as Scoped token manager
    participant U as Upstream
    A->>G: GET /orders/42 with VerifiedScope A
    G->>T: Token for Alice/tenant A/audience
    T-->>G: AT-A1
    G->>U: GET + AT-A1 + Tenant A
    U-->>G: 401 invalid_token
    G->>T: Refresh same scope A
    T-->>G: AT-A2
    G->>U: Retry GET + AT-A2 + Tenant A
    U-->>G: 200 Order A-42
```

If during backoff Alice switches active tenant from A to B in the UI, the in-flight retry for A's request **must never silently change scope to B**. Package an immutable scope per operation and re-check authorization per policy before retrying if needed.

### 13.1. 401/403 and Fallbacks

- `401 invalid_token` may trigger a refresh and **single** replay when the request is replayable and the flow supports it.
- `403` or `insufficient_scope` is normally not fixed by refreshing; verify permissions.
- Never cycle through `tenantId`s hunting for one that returns 200.
- Never borrow another user's credential when the token manager finds no token.
- Never serve another tenant's cached data as a fallback on upstream timeout.

## 14. Observability and Auditing: Traceability Without Data Leakage

Fields to record in a controlled manner:

| Attribute | Purpose | Notes |
| --- | --- | --- |
| Correlation ID / trace ID | Link hops | Never treat as authorization proof. |
| Outbound target service | Identify dependency | Never log raw URLs containing secrets. |
| Pseudonymized auth principal ref | Incident investigation | Never put raw user IDs into high-cardinality metric tags. |
| Controlled tenant reference | Cross-tenant access audit | Restrict access and retention; keep metrics low-cardinality. |
| Session generation / token version | Debug refresh/revocation | Never log raw session IDs or tokens. |
| Action and resource type | Permission audit | Never record sensitive payloads. |
| Auth decision / deny reason | Catch wrong tenant or audience | Never expose internal details in public responses. |
| Retry attempt / HTTP outcome | Verify identity stayed constant across retries | Never put `Authorization` in trace attributes. |
| Cache hit and cache partition | Catch flawed cache keys | Never log cached data. |

**Metrics** need low-cardinality labels: service, operation, status class, outcome category. Specialized traces/logs can include pseudonymized subject/tenant references under access controls. Never log Bearer tokens, cookies, refresh tokens, private keys, `Authorization` headers, or sensitive full response bodies.

Ensure tracing exporters never accidentally propagate sensitive headers to external telemetry collectors. Enable redaction across HTTP client logging, gateways, proxies, and error handlers.

## 15. Testing for Data Leaks: Concurrency Is Mandatory

A single unit test asserting "Alice's request carries the right header" is insufficient. Many leaks surface only under **interleaved concurrency** or when worker threads, sessions, and token caches are reused.

### 15.1. Test: Two Users, Two Tenants, Shared HTTP Client

Setup:

- Scope A: `Alice / tenant-A / session-A / AT-A`.
- Scope B: `Bob / tenant-B / session-B / AT-B`.
- Shared `RestClient` or `WebClient` using one HTTP connection pool.
- Mock upstream recording headers and returning tenant-tagged responses.

Test steps:

1. Fire hundreds of concurrent or interleaved A and B calls.
2. Inspect every recorded request at the upstream: `Authorization` and `X-Tenant-ID` must always match the **same scope**.
3. Never observe `AT-A + tenant-B` or `AT-B + tenant-A`.
4. Assert each response returns only matching tenant data.
5. Repeat under 401/refresh, timeouts, retries, cancellation, and connection reuse.
6. Also run under HTTP/2 if supported by the deployed connector.

A real HTTP test server (WireMock/MockWebServer/local server) beats mocking the gateway method because it inspects the exact headers transmitted by the transport.

### 15.2. Test: Same User, Two Tenants

Alice has permissions in both A and B. Create order ID `42` in both tenants with distinct content. Alternate calling A/B, then call concurrently. Assert cache partitioning and that the token manager selects credentials for the matching tenant/audience.

This test is critical because a cache keyed solely by `userId` passes two-user tests while failing when **one user belongs to multiple tenants**.

### 15.3. Test: Same User, Two Sessions

Alice holds `S1` and `S2`; revoke S1 while keeping S2:

- Requests for S1 must fail per policy without borrowing S2's token.
- Requests for S2 must continue succeeding while permissions remain valid.
- Token refresh on S2 must not overwrite S1's token record.
- Token cache must not use a single `userId` key when session-level authorization differs.
- Background retries for S1 must never resume using S2's token.

### 15.4. Test `ThreadLocal` and Reactive Context

- Create a single-worker executor running task A then B; force A to throw an exception. B must not read tenant A without a validated scope.
- In Reactor, launch two subscriptions with distinct Contexts using `publishOn`, `retryWhen`, and timeouts. Each subscription must preserve its initial scope.
- When Context is missing, the gateway must fail closed rather than defaulting to a fallback tenant.
- Avoid `Thread.sleep` to coordinate race tests; use `CountDownLatch`/`CyclicBarrier`, controlled mock servers, and `StepVerifier`.

### 15.5. Outbound Security Test Matrix

| Scenario | What to Verify |
|---|---|
| Attacker-forged tenant header | Ingress validates membership rather than trusting raw headers. |
| User A in tenant A calls tenant B URL | 403 before or at resource server; zero B data returned. |
| User belonging to two tenants simultaneously | Token/cache keys distinguish A and B. |
| Same user, two sessions; revoke one | Remaining session unaffected; revoked session never reused. |
| Shared-pool client, concurrent requests | Zero mixing of `Authorization`, `Cookie`, or tenant headers. |
| Token refresh near expiry | Authorized client/token store partitioned by principal/tenant/session. |
| Feign singleton interceptor with mutable field | Test catches identity drift; fixed to request-specific state. |
| Reactor Context lost across async boundary | Fails closed rather than falling back to global token. |
| Stale `ThreadLocal` data after exception | Proper cleanup; next request never reads old context. |
| Shared cookie store receives `Set-Cookie` | Tenant A's cookie never forwarded for B. |
| Identical `orderId` across two tenants in cache | Zero cache poisoning or cross-tenant responses. |
| Redirect to untrusted host | No `Authorization`/Cookie sent and no out-of-policy follow. |
| Base URL overridden by user input | SSRF guard blocks unapproved internal/metadata endpoints. |
| Retry after UI switches active tenant | Retry keeps scope A for operation A or stops per auth policy. |
| Logout while queued/backing off | Re-checks session per policy; never borrows another session. |
| Upstream HTTP 403 | Never switches tenants or tries alternate tokens to "probe" access. |
| Debug logging/tracing enabled | Tokens, cookies, session secrets, and PII redacted. |
| HTTP/2 multiplexing multiple callers | Each stream carries per-request headers despite shared connection. |

### 15.6. Testing Caches and Audits

Enable caching in an integration test, call `tenant A / order 42` then `tenant B / order 42`, and assert distinct responses from their respective sources. Next change Alice's role in tenant A and verify policy invalidation/TTL. Inspect audit records to ensure accurate subject/tenant/action/outcome without any tokens.

## 16. Practical Exercise: Design a Multi-Tenant `PartnerOrderGateway`

**Context:** Order Service serves two tenants A and B, each with thousands of users. Each user can maintain multiple login sessions. The service calls Partner Orders API via Spring `RestClient` or `WebClient` sharing one connection pool. The partner uses per-user Bearer tokens or service tokens with distinct tenant authorization. Requirements include token refresh, 401 retries, result caching, and downloads.

**Tasks:**

1. Define an immutable `VerifiedScope` with subject, tenant, and session reference; construct scopes strictly after authN/authZ.
2. Design an outbound token provider partitioned by registration, principal, tenant, session/grant, and audience/scope; keep tokens out of logs.
3. Use a shared HTTP client while attaching `Authorization`/tenant **per request**. Eliminate any `currentTenant` or `currentToken` singleton fields.
4. For `WebClient`, use `Mono.deferContextual` and `contextWrite` at trusted ingress; test context across two subscriptions.
5. Partition the response cache by tenant and visibility/permission; prove no bleed using identical order IDs across tenants.
6. If the Partner uses cookies, disable shared cookie management or partition `CookieStore` per session; prove Bob's request never receives Alice's cookie.
7. Check redirect host/scheme and token audience before sending; prevent SSRF and credential leaks.
8. When access tokens expire, coordinate refresh for the exact token identity; replay safely once without switching scopes after logout/tenant switch.
9. Configure deadlines, retries, and connection pools; verify none drop context or reuse another session's auth state.
10. Test 100 interleaved A/B calls, same user across two tenants, same user across two sessions, single-session revocation, 401 refresh, 403, redirects, and HTTP/2 multiplexing.
11. Design secret-free audit/tracing with low-cardinality metrics.

**Acceptance criteria:** every request carries the right credentials and tenant; downstream enforces authorization independently; tokens, cookies, caches, and retries never mix users/tenants/sessions; no endpoint receives wrong-audience credentials; concurrency and security tests catch anti-patterns.

## 17. Common Mistakes and Summary

- **"We use HTTPS, so tenants cannot leak."** TLS secures transport; it does not isolate users in application logic.
- **"Every tenant needs its own TCP connection pool."** Unnecessary for stateless Bearer auth; isolate credentials, cookies, and auth state rather than confusing them with sockets.
- **"`X-Tenant-ID` alone is sufficient authorization."** Caller-sent headers can be forged; downstreams must enforce policies and tokens.
- **"Caching by `userId` is already safe."** One user can span multiple tenants and sessions; caches also depend on permissions/audiences.
- **"Caching by order ID works because IDs are unique."** IDs can collide across tenants, and responses can depend on visibility.
- **"Use `defaultHeader(Authorization)` with the current user's token."** Shared clients leak that token onto other requests.
- **"A singleton holding `currentTenant` saves passing parameters."** Mutable shared state causes race conditions.
- **"`ThreadLocal` propagates automatically across all async code."** Executors and Reactor follow different semantics; implement explicit propagation and cleanup.
- **"Reactor Context authenticates users automatically."** Context only transports data; it never replaces authorization.
- **"Token cache keyed by client registration is enough."** Delegated tokens also depend on principal, tenant, session, and resource.
- **"User logged out—just borrow a token from another session."** Session boundaries must be respected.
- **"A shared `CookieStore` is harmless because the HTTP client uses TLS."** User A's session cookie can still be sent for B.
- **"On 401/403, try another tenant/token until it succeeds."** Escalates privileges / creates a confused deputy.
- **"Retries after a tenant switch should use the newest context."** An operation must preserve its verified scope or abort.
- **"HTTP/2 multiplexing means sharing auth."** Each stream still needs per-request headers and authorization.
- **"Testing one user is enough."** Leakage bugs typically show up only under concurrency, multi-tenancy, multi-session flows, and retries.

**Key Takeaway:** Outbound data isolation must be upheld across **multiple boundaries**: ingress authentication, tenant authorization, immutable request scopes, credential/token stores, per-request headers, cookie state, response caches, retries/cancellation, resource-server enforcement, and auditing. A shared HTTP client and connection pool are safe when request-level state is cleanly isolated; conversely, spinning up a new client per request cannot fix broken cache keys or authorization checks.

**Self-check:** Why is `userId` insufficient to define an outbound security scope? If two tenants share an order ID, what must be added to the cache key? Why are `SecurityContextHolder`/`ThreadLocal` not automatically safe on an executor? If a user switches tenants while a retry is backing off, which tenant must the next attempt use? When a shared `CookieStore` contains Alice's session cookie, what can happen on Bob's request? When Order Service holds a broad service token, what must be checked before reading tenant B's data at user A's request?
