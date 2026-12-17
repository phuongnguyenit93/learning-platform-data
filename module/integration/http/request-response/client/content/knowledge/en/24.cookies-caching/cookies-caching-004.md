# Separating Cookies Between Users and Avoiding Accidental Session Sharing

A service integration application shares an `HttpClient` to call `https://orders.partner.example/v1/cart`. Alice logs into the partner and receives `Set-Cookie: SESSION=alice-session`. Bob logs in afterward and receives `SESSION=bob-session`, yet both requests go through **a single shared cookie store**. The next time Alice requests her cart, the client may send Bob's session. The HTTP request still succeeds, TLS remains valid, and the API can still return `200 OK` — only the **data and business identity are wrong**.

That is **cross-user session leakage**: the application accidentally uses one person's credentials while handling another person's request. The bug does not even require a race condition. Even when requests run sequentially, an unpartitioned cookie store can overwrite the earlier session.

This lesson belongs to the **Cookies and Caching** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, following the goal of designing reliable HTTP clients on **Java 21**, **Spring Framework 6.1/Spring Boot 3.3**, **JDK HttpClient**, **Spring RestClient**, **Spring WebClient/Reactor Netty**, and **Apache HttpClient 5**. We will distinguish transport/connection pools from cookie/session state, design partitioning by user/tenant, handle `Set-Cookie`, cache personalized data safely, and cover timeouts, retries, TLS/proxies, logging, concurrency, and testing.

**Principle:** You may reuse an HTTP transport or connection pool across requests when permitted by the library; **never automatically reuse login identities**. Session-carrying cookies must belong to the right principal, upstream, and lifecycle — or not be stored at all if the API contract does not require them.

## 1. What are cookies and why do they relate to identity?

HTTP does not retain application state across requests by default. A server may return `Set-Cookie` for the client to store and send back as `Cookie` on requests matching the scope.

Example:

```http
POST /v1/session HTTP/1.1
Host: orders.partner.example
Content-Type: application/json

{"username":"alice","password":"<redacted>"}
```

Response:

```http
HTTP/1.1 200 OK
Set-Cookie: SESSION=a1b2c3opaque; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"status":"authenticated"}
```

Subsequent request in **Alice's same session**:

```http
GET /v1/cart HTTP/1.1
Host: orders.partner.example
Cookie: SESSION=a1b2c3opaque
Accept: application/json
```

A session cookie is typically a **bearer credential**: anyone holding a valid value may be recognized by the server as that session. Never log it, attach it arbitrarily to requests, or let another caller reuse it.

### 1.1. Distinguishing four concepts

| Component | Responsibility | Shareable across multiple users? |
|---|---|---|
| HTTP client/transport | TCP/TLS, sending/receiving bytes, HTTP framing | **Yes**, when thread-safe and properly configured |
| Connection pool | Reusing connections for routes | **Yes**, within transport limits |
| Cookie jar/`CookieStore` | Storing cookies to auto-send by domain/path | **Never share across independent user sessions** |
| User session/identity | Principal, permissions, login session | Must match exact user/tenant/session |

**A TCP connection does not inherently carry Alice's or Bob's identity.** Even when HTTP/2 multiplexes multiple streams over one connection, headers and cookies must still be selected individually per exchange.

### 1.2. Multi-user backends differ from browsers

Browsers have profiles, sites, and storage contexts to manage cookies by context. Java backends commonly instantiate a singleton `HttpClient` serving thousands of callers.

If a singleton `CookieManager` receives Alice's and Bob's `Set-Cookie`, it only sees cookie attributes like name/domain/path/expiry — **no userId or tenantId** to pick the right session. By default, an HTTP CookieManager is not a multi-user session store.

## 2. How sessions leak through a shared cookie store

```mermaid
sequenceDiagram
    participant A as Alice
    participant B as Bob
    participant APP as IntegrationService
    participant J as Shared CookieStore
    participant P as Partner API
    A->>APP: Login Alice
    APP->>P: POST /session for Alice
    P-->>APP: Set-Cookie SESSION=alice
    APP->>J: Store SESSION=alice
    B->>APP: Login Bob
    APP->>P: POST /session for Bob
    P-->>APP: Set-Cookie SESSION=bob
    APP->>J: Store SESSION=bob same cookie scope
    A->>APP: GET /my-cart
    APP->>J: Read cookies for partner host
    J-->>APP: SESSION=bob
    APP->>P: GET /cart; Cookie SESSION=bob
    P-->>APP: HTTP 200 with Bob cart
    APP-->>A: Wrong user's data
```

Both sessions share the same scope:

```text
Name   = SESSION
Domain = orders.partner.example
Path   = /
Secure = true
```

Cookie matching relies on the URI and cookie attributes; there are no `Alice principal ID`, `Bob principal ID`, or `tenant ID` fields. When cookie name/domain/path collide, a shared jar overwrites/contends on the value.

**A synchronized or thread-safe cookie store will not fix this bug.** It only makes concurrent access technically consistent without adding identity partitioning.

### 2.1. A shared service-account session can be valid, but is not delegated identity

An application may log into a partner with a **service account** and share that session across requests. That is valid only when:

- The API contract actually uses the **service's** identity;
- The backend **enforces each caller's authorization itself**;
- All upstream resources are accessed under the service account per policy;
- The backend never treats `/me` or `/cart` responses as though the upstream knew Alice or Bob.

If business logic requires a **per-user** cart, a shared upstream service session is the wrong model even with zero race conditions.

## 3. Cookie attributes you must know

| Attribute | Primary role | Isolation relevance |
|---|---|---|
| Cookie name/value | Data sent back | Session values must be treated as secrets |
| `Domain` | Allowed target hostnames | Does not distinguish users on the same domain |
| No `Domain` | Host-only cookie | Does not auto-expand scope to sibling subdomains |
| `Path` | URI path scope | Not a security boundary isolating users |
| `Secure` | Send only over appropriate secure channels | Must never transfer credentials to plain HTTP |
| `HttpOnly` | Restricts browser JavaScript cookie reads | Does not prevent Java backend code from accessing cookies |
| `SameSite` | Cookie policy in browser cross-site contexts | Does not automatically protect Java server-to-server calls |
| `Expires` / `Max-Age` | Cookie retention/usage lifetime | Store must enforce expiry and Max-Age precedence |
| `Partitioned` | Partitioned in supporting browser contexts | Does not automatically create per-user jars in Java |
| Cookie deletion | Max-Age=0 or past expiry | Must delete only within matching partition and cookie scope |

### 3.1. Host-only and Domain

Response:

```http
Set-Cookie: SESSION=opaque-a; Path=/; Secure; HttpOnly
```

No `Domain`: the cookie belongs to the **exact host** that set it, such as `api.partner.example`. If the server sets:

```http
Set-Cookie: PREF=dark; Domain=partner.example; Path=/; Secure
```

The cookie may be sent to eligible subdomains per cookie rules. However, **you should not widen session credentials to sibling subdomains** unless intentionally required by the upstream.

A proper cookie implementation must handle host-only flags, domain matching, path matching, public suffixes, Secure, and expiry. Never treat `Domain=com` or any public suffix domain as a valid scope.

### 3.2. Set-Cookie vs. Cookie

A server may return **multiple fields**:

```http
Set-Cookie: SESSION=a1; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: lang=vi; Path=/; Max-Age=3600
```

The client sends back:

```http
Cookie: SESSION=a1; lang=vi
```

**Never send `Path`, `HttpOnly`, `Secure`, or `SameSite` as cookie names.** They are `Set-Cookie` attributes, not cookies inside the request header.

Never `split(",")` combined Set-Cookie headers: `Expires=Wed, 21 Oct 2030...` contains a comma. Also avoid splitting a cookie solely on semicolons and assuming full semantics, since you must retain Domain, Path, Expires, and duplicate names. Use a standards-compliant cookie parser/store.

### 3.3. HttpOnly and SameSite are not Java outbound isolation mechanisms

`HttpOnly` restricts browser script APIs. `SameSite` controls cookie sending in browser cross-site scenarios.

When a Java HTTP client explicitly attaches `Cookie`, those browser policies **do not automatically know whether this caller is Alice or Bob**. The backend itself must enforce authentication, authorization, and session isolation.

### 3.4. Expiry, rotation, and logout

A server may rotate:

```http
Set-Cookie: SESSION=new-value; Path=/; Secure; HttpOnly; Max-Age=900
```

Or request deletion:

```http
Set-Cookie: SESSION=; Path=/; Max-Age=0; Secure; HttpOnly
```

Deletion/rotation must execute inside the **exact user/tenant/upstream partition**. Never delete Bob's cookie when Alice logs out. One cookie name can have multiple variants by domain/path; never store just one system-wide `SESSION` string.

## 4. Define the identity model before choosing a cookie store

| Outbound identity | Use case | Session/cookie policy |
|---|---|---|
| Stateless service credentials | Inventory API using client-credentials token | No cookie jar needed if no stateful contract |
| Per-user delegated token | Alice/Bob OAuth | Attach right access token per request |
| Per-user upstream login | Partner supports only cookie-authenticated login | Partition by user session + tenant + partner |
| Per-tenant upstream account | Each business tenant has a partner account | Partition by tenant + upstream account |
| Global service account | One service login serving the backend | Use only when upstream identity is genuinely the service |
| Browser cookie forwarding | Inbound carries user cookies | Forward only under a verified contract/allowlist |
| Anonymous/public data | GET catalog | Send no unnecessary cookies |

**Never attach an `X-User-Id: alice` header while still sending Bob's session cookie expecting the upstream to switch identities.** On cookie-authenticated services, the cookie itself establishes the server-side principal.

### 4.1. Partition key reflecting real context

```java
public record UpstreamSessionKey(
        String tenantId,
        String principalId,
        String localSessionId,
        String upstreamServiceId) {}
```

Requirements:

- `tenantId` is verified through authorization, never pulled directly from an unvalidated query parameter.
- `principalId` comes from the authenticated principal.
- `localSessionId` distinguishes multiple logins/devices/rotations if required by contract.
- `upstreamServiceId` is an allowlisted logical service, not an arbitrary URL.
- When needed, the key must also distinguish upstream account/credential versions or auth scopes.
- Never use a **raw session cookie** as a cache key or metric label.

Partitioning solely by `userId` can still fail if the same user holds **multiple independent sessions** with different permissions and lifecycles.

## 5. Four ways to organize clients and sessions

### Option A — No cookie jar

If the API only uses tokens, never automatically accept/store `Set-Cookie`. A shared client with appropriate per-request `Authorization` is typically the simplest and least stateful approach.

### Option B — Shared transport + per-request cookies from a session vault

Create a shared HTTP client/connection pool, yet look up cookies from a **partitioned session vault** and attach `Cookie` strictly to the matching request; response `Set-Cookie` values are written back to that same partition.

Pros: pool reuse, clear identity, easy auditing. Cons: requires a standards-compliant cookie parser/serializer, encryption, expiry, host/path/Secure handling, and session concurrency policies.

### Option C — Per-session CookieManager and HttpClient

Each user session gets its own cookie manager/HTTP client. Simple to reason about, yet hundreds of thousands of sessions can spawn excessive clients, connection pools, and OS/network resources. Viable only when active sessions are bounded with TTL and cleanup.

### Option D — Per-request CookieStore in execution context

Some HTTP transports, like Apache HC5, allow supplying a CookieStore per execution context. You can reuse the transport while passing the session's cookie store on **each exchange** if supported by the API/adapter. Never read the user from a static field or leaky `ThreadLocal`.

| Approach | Isolates user sessions | Pool overhead | Risk |
|---|---|---|---|
| Singleton CookieManager across all users | **No** | Low | Cross-user leakage |
| Stateless auth, no cookie storage | Yes via per-request credentials | Low | Token scope must be accurate |
| Shared transport + partitioned vault | Yes if lookup/serialization are accurate | Low | Must manage cookie semantics yourself |
| Per-session HttpClient/CookieManager | Yes when lifetime is bounded | High at many sessions | Resource exhaustion |
| Per-request CookieStore via context | Yes when context propagates cleanly | Low/medium | Integration/context bugs |
| ThreadLocal cookies on singleton | **Unreliable** | Low | Context leaks and races |

**In multi-user backends, default to omitting cookie jars unless needed; when needed, isolate cookies/sessions by user, tenant, and upstream before reusing transports.**

## 6. JDK HttpClient (Java 21): a shared CookieManager is an anti-pattern

`HttpClient.Builder.cookieHandler(CookieHandler)` can attach a `CookieManager` to the client. From then on, the client automatically accepts `Set-Cookie` and sends `Cookie` for matching URIs.

### 6.1. Bad pattern: singleton CookieManager

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

CookieManager sharedJar = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient sharedClient = HttpClient.newBuilder()
        .cookieHandler(sharedJar)
        .build();

// Alice logs in: sharedJar stores SESSION=alice.
// Bob logs in:   sharedJar stores SESSION=bob.
// Alice GET:     may use SESSION=bob.
```

`CookiePolicy.ACCEPT_ORIGINAL_SERVER` does not partition by principal. It only applies cookie policies by domain/URI/server. **A thread-safe cookie manager can still leak sessions logically.**

### 6.2. Stateless APIs: leave cookieHandler unconfigured

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient serviceClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(500))
        .followRedirects(HttpClient.Redirect.NEVER)
        // Do not attach cookieHandler if the API doesn't need it.
        .build();
```

For APIs requiring access tokens, pass a token with the **exact audience, scope, and identity** per request:

```java
HttpRequest request = HttpRequest.newBuilder(trustedUri)
        .header("Authorization", "Bearer " + appropriateAccessToken)
        .header("Accept", "application/json")
        .GET()
        .build();
```

`appropriateAccessToken` must come from an authorized credential policy, never a global mutable token belonging to the last user. An HTTP client without `cookieHandler` could still have other code attaching `Cookie` manually; audit interceptors and request builders too.

### 6.3. Using a per-session CookieManager

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

static HttpClient newClientForOneSession() {
    CookieManager perSessionCookies = new CookieManager(
            null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

    return HttpClient.newBuilder()
            .cookieHandler(perSessionCookies)
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
}
```

Each user session needs its own manager **and** a client bound to that manager. Never allocate a new client on every single HTTP request. On session expiry/logout, clear cookies and close the client per lifecycle; balance connection pools, memory, and threads.

**Separating transport and cookie state** with a session vault/per-request headers typically scales better under high session counts, though it shifts responsibility for enforcing cookie semantics onto the application.

## 7. Architecture: shared transport + partitioned cookie vault

At large session counts, prefer storing cookie/session state in a dedicated layer instead of allocating an entire HTTP client per user.

```mermaid
flowchart TB
    A["Request Alice"] --> V["Authenticated user/tenant context"]
    B["Request Bob"] --> V
    V --> S["UpstreamSessionVault"]
    S --> SA["Partition Alice / tenant / partner"]
    S --> SB["Partition Bob / tenant / partner"]
    SA --> HA["Cookie header Alice"]
    SB --> HB["Cookie header Bob"]
    HA --> H["Shared stateless HTTP transport / pool"]
    HB --> H
    H --> P["Partner API"]
    P --> SC["Response Set-Cookie"]
    SC --> S
```

Safety conditions:

1. Extract user/tenant/session from a **verified authentication and authorization context**.
2. The cookie vault partitions by exact principal, tenant, local session, and upstream identity.
3. Cookie lookup enforces host-only/Domain/Path/Secure/expiry before sending.
4. Each HTTP request attaches only cookies from its corresponding partition.
5. Response `Set-Cookie` headers update the **partition that issued the request**, never a mutable global "current user."
6. Cookie rotation, deletion, session logout, and revocation execute on the exact partition.
7. The vault uses secret storage, encryption at rest when required, least-privilege access, TTLs, and quotas.
8. The HTTP client has no **hidden** cookie store injecting extra cookies outside the vault.
9. Redirects and retries never lose identity or send cookies to foreign hosts.
10. Logs/metrics emit only safe metadata, zero cookie values.

### 7.1. Conceptual vault API

```java
import java.net.URI;
import java.util.List;
import java.util.Optional;

public record UpstreamSessionContext(
        String tenantId,
        String principalId,
        String localSessionId,
        String upstreamServiceId) {}

public interface UpstreamSessionVault {
    Optional<String> cookieHeaderFor(
            UpstreamSessionContext context,
            URI trustedTarget);

    void recordSetCookie(
            UpstreamSessionContext context,
            URI trustedResponseOrigin,
            List<String> setCookieFields);

    void revoke(UpstreamSessionContext context);
}
```

This is an **application-defined interface**, not built into JDK/Spring. Implementations must avoid:

```java
// WRONG: single app-wide cookie lacking user/tenant/scope.
static volatile String lastCookie;

// WRONG: grabs text before ; only,
// drops Domain/Path/expiry and fails full header parsing.
static String unsafeParse(String setCookie) {
    return setCookie.split(";")[0];
}
```

Instead, use a standards-compliant cookie parser/store, restricting accepted cookie names/domains and allowed contexts. The returned Cookie header value must contain only eligible name/value pairs **for the specific target URI**, not raw `Set-Cookie`.

### 7.2. Extracting the right identity from inbound context

Never treat a request parameter like `?userId=alice` as proof the user is Alice. Always:

- Verify the inbound JWT/session or security principal.
- Verify authorization to access the requested tenant.
- Resolve the logical partner endpoint from an allowlisted configuration.
- Build an immutable `UpstreamSessionContext` and pass it down to the gateway.
- Never rely on singleton fields or ThreadLocals that can mutate between requests.
- If the upstream session expires, refresh/login only for that partition.

In service-account mode, use an explicit `SERVICE` identity rather than spoofing a user identity.

## 8. JDK HttpClient: attaching Cookies per request

Example using a transport **without a CookieHandler**, fetching cookies from the vault.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PartnerCartGateway {
    private final HttpClient transport;
    private final UpstreamSessionVault vault;
    private final URI origin =
            URI.create("https://orders.partner.example/");

    public PartnerCartGateway(
            HttpClient transport,
            UpstreamSessionVault vault) {
        this.transport = transport;
        this.vault = vault;
    }

    public String getCartJson(UpstreamSessionContext context)
            throws IOException, InterruptedException {

        URI uri = origin.resolve("/v1/cart");

        HttpRequest.Builder builder = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET();

        vault.cookieHeaderFor(context, uri)
                .ifPresent(value -> builder.header("Cookie", value));

        HttpResponse<String> response = transport.send(
                builder.build(), HttpResponse.BodyHandlers.ofString());

        vault.recordSetCookie(
                context, uri,
                response.headers().allValues("Set-Cookie"));

        if (response.statusCode() != 200) {
            throw new IOException(
                    "Partner cart HTTP " + response.statusCode());
        }

        return response.body();
    }
}
```

**Non-negotiable assumptions:**

- `transport` is built **without a shared cookie manager**, and no other interceptor injects Cookie headers.
- `context` is the caller's verified identity, never constructed from unverified query input.
- `vault.cookieHeaderFor` validates full cookie scope and returns only valid Cookie header values with zero CR/LF injection.
- `vault.recordSetCookie` never trusts headers from non-allowlisted hosts and never accepts cookies from foreign redirect hosts.
- Depending on the contract, `Set-Cookie` on 401/403/5xx needs an explicit policy; never blindly accept every update.
- `ofString()` suits bounded small JSON responses; never use it for large files or unbounded bodies.
- Redirects should be disabled or strictly controlled; `HttpClient.Redirect.NEVER` can be set when building the transport.
- Errors/cancellations must never mutate another request's cookies.

### 8.1. HttpRequest.Builder must be scoped per request

Never share a mutable singleton `HttpRequest.Builder` and set Cookies for Alice and Bob on it. Two threads modifying headers on the same builder will race. Pass immutable session contexts and allocate a new request builder per call.

### 8.2. CookieHandler lacks a user parameter

`CookieHandler.get(URI, requestHeaders)` and `put(URI, responseHeaders)` take no `principalId`. Therefore, a standard `CookieManager` cannot automatically select a user's cookies from an authentication context. To share a transport while isolating cookies, use a vault with request-local cookie headers or a specifically designed transport extension.

## 9. Spring RestClient: never put user cookies in default headers

Spring `RestClient` can be reused after configuration; however, cookie state can originate from multiple places:

- `RestClient.Builder.defaultHeader(...)`.
- Custom `ClientHttpRequestInterceptor`.
- Underlying JDK HttpClient CookieHandler.
- Apache HC5 default CookieStore.
- Per-request `headers(...)`.
- A singleton field storing the current caller's session ID.

### 9.1. Bad pattern: Alice's cookie in a shared RestClient

```java
// WRONG in a multi-user service:
RestClient shared = RestClient.builder()
        .baseUrl("https://orders.partner.example")
        .defaultHeader("Cookie", "SESSION=" + aliceSession)
        .build();

// Bob reusing the shared client also carries Alice's session.
```

A singleton interceptor holding a mutable `currentSessionCookie` field is equally broken; concurrent requests interleave and hijack each other's sessions.

### 9.2. Better pattern: Cookie per request

```java
import java.net.URI;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

public final class PartnerCartRestGateway {
    private final RestClient client;
    private final UpstreamSessionVault vault;

    public PartnerCartRestGateway(
            RestClient client,
            UpstreamSessionVault vault) {
        this.client = client;
        this.vault = vault;
    }

    public CartDto getCart(UpstreamSessionContext context) {
        URI uri = URI.create(
                "https://orders.partner.example/v1/cart");

        return client.get()
                .uri(uri)
                .headers(headers -> vault.cookieHeaderFor(context, uri)
                        .ifPresent(cookie -> headers.set(
                                HttpHeaders.COOKIE, cookie)))
                .retrieve()
                .body(CartDto.class);
    }
}
```

`CartDto` is an application DTO, and `vault` is the interface described earlier. This example only attaches outbound cookies; to capture upstream-rotated `Set-Cookie` into the exact partition, handle response headers in `exchange(...)` or a context-aware interceptor.

**Per-request headers are insufficient if the request factory still uses a hidden shared cookie jar.** Audit the actual request factory, interceptors, and default headers.

### 9.3. Reading Set-Cookie with RestClient.exchange

```java
return client.get()
        .uri(uri)
        .headers(h -> vault.cookieHeaderFor(context, uri)
                .ifPresent(c -> h.set(HttpHeaders.COOKIE, c)))
        .exchange((request, response) -> {
            List<String> setCookies = response.getHeaders()
                    .get(HttpHeaders.SET_COOKIE);

            vault.recordSetCookie(
                    context,
                    uri,
                    setCookies == null ? List.of() : setCookies);

            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IOException(
                        "Partner HTTP " +
                        response.getStatusCode().value());
            }

            return objectMapper.readValue(
                    response.getBody(), CartDto.class);
        });
```

The example assumes `objectMapper` and imports for `List`, `IOException`, `HttpHeaders`, and `CartDto`. `exchange(...)` lets the caller inspect status/headers and the response body inside the callback. For small JSON APIs, decoding inline is fine, yet byte budgets/JSON limits are still required.

**Lifecycle:** Spring RestClient's `exchange(ExchangeFunction)` closes the response automatically after the callback exits. Never return `response.getBody()` for reading outside the callback. If using response interceptors, enforce identical context and resource cleanup.

### 9.4. @RequestHeader and declarative clients

With Spring HTTP Interfaces or OpenFeign, you can pass Cookie or session identity **as a method argument**, such as:

```java
@GetExchange("/v1/cart")
CartDto getCart(@RequestHeader(HttpHeaders.COOKIE) String cookie);
```

This illustrates a Spring HTTP Interface **request-local header**; ensure the header is generated from the vault for the exact principal rather than blindly forwarding an untrusted client's raw Cookie header. Also check the interceptor/configuration scope of each declarative client.

## 10. Spring WebClient/Reactor Netty: request-local cookies

Spring WebClient supports per-request cookie configuration:

```java
public Mono<CartDto> getCart(
        UpstreamSessionContext context,
        String sessionCookieValue) {

    return webClient.get()
            .uri("/v1/cart")
            .cookies(cookies ->
                    cookies.add("SESSION", sessionCookieValue))
            .retrieve()
            .bodyToMono(CartDto.class);
}
```

`sessionCookieValue` must come from the corresponding vault partition and be the **cookie value**, not the full `Set-Cookie` header. The snippet shows a single cookie, suitable only when the upstream contract specifies the exact cookie name to send. With multiple cookies and domain/path scopes, the vault must select and serialize properly.

### 10.1. Bad pattern: defaultCookie on a shared WebClient

```java
// WRONG if the client serves multiple user sessions:
WebClient shared = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .defaultCookie("SESSION", aliceSession)
        .build();

// Every user calling the shared client receives Alice's default cookie.
```

Just like `RestClient.defaultHeader`, WebClient `defaultCookie` is client-level configuration—it does not mean "keep the current caller's cookie."

### 10.2. Passing context explicitly in reactive pipelines

Reactive execution can switch threads. Never rely on `ThreadLocal<CurrentUser>` or mutable singleton fields to choose a user's cookie.

A sound structure:

```java
Mono<CartDto> getCart(UpstreamSessionContext context) {
    return Mono.defer(() -> {
        String value = sessionVault.sessionValueFor(
                context, partnerOrigin, "SESSION");

        return webClient.get()
                .uri("/v1/cart")
                .cookies(c -> c.add("SESSION", value))
                .retrieve()
                .bodyToMono(CartDto.class);
    });
}
```

`sessionValueFor` is an application helper; it must verify scope/expiry and origin. `Mono.defer` evaluates lookup at subscription time, yet does not replace identity verification: `context` must remain immutable and originate from a trusted authentication source.

If using Reactor Context or Micrometer context propagation for identity, test across `publishOn`, `flatMap`, retries, and cancellation. Never share a single reactive stream across multiple users where the previous user's cookie is captured in a closure.

### 10.3. Reading Set-Cookie in WebClient

Handle responses via `exchangeToMono(...)`:

```java
return webClient.get()
        .uri("/v1/cart")
        .cookies(c -> c.add("SESSION", sessionValue))
        .exchangeToMono(response -> {
            List<String> received = response.headers()
                    .asHttpHeaders().get(HttpHeaders.SET_COOKIE);

            sessionVault.recordSetCookie(
                    context, partnerOrigin,
                    received == null ? List.of() : received);

            if (response.statusCode().isError()) {
                return response.releaseBody().then(
                        Mono.error(new IllegalStateException(
                                "Partner HTTP " +
                                response.statusCode().value())));
            }

            return response.bodyToMono(CartDto.class);
        });
```

If status is non-2xx and non-4xx/5xx (e.g., 3xx), handle it per contract/redirect policy; the example shows extracting Set-Cookie and body. Never automatically trust `Set-Cookie` from a non-allowlisted redirect origin.

**Never assume WebClient/Reactor Netty always provides a browser-like cookie jar automatically saving/restoring cookies.** Behavior depends on the connector and configured handlers/customizations. Define an explicit policy for sending/receiving cookies.

## 11. Apache HttpClient 5: default CookieStore and context

Apache HttpClient 5 classic supports configuring a default CookieStore on the HTTP client. Dangerous pattern:

```java
CookieStore sharedStore = new BasicCookieStore();

CloseableHttpClient apache = HttpClients.custom()
        .setDefaultCookieStore(sharedStore)
        .build();

// Sharing apache across Alice/Bob:
// cookie jar remains shared, with no principal partition.
```

When Apache HTTP client runs behind Spring `HttpComponentsClientHttpRequestFactory`, the fact that the `RestClient` facade does not expose `CookieStore` directly **does not mean it isn't there**.

### 11.1. Request execution context can hold a separate cookie store

In Apache HC5, an `HttpClientContext` can be configured with a `CookieStore`:

```java
import org.apache.hc.client5.http.cookie.CookieStore;
import org.apache.hc.client5.http.protocol.HttpClientContext;

CookieStore aliceStore = ...; // Store belonging to Alice's session.
HttpClientContext context = HttpClientContext.create();
context.setCookieStore(aliceStore);

// Then pass context explicitly into the HTTP execution
// for Alice's exact request.
```

This snippet illustrates the extension point, not a complete execute call. Ensure the context applies to the right request, isn't overwritten by another interceptor, and Alice/Bob never share a store.

Spring `HttpComponentsClientHttpRequestFactory` supports creating per-request HTTP contexts in relevant versions, though you must verify how **per-exchange identity is passed** into the context factory. Never solve it by storing the user in a leaky `ThreadLocal`.

### 11.2. Sharing a connection pool does not mean sharing a cookie jar

Apache's connection manager can reuse connections for the same route. `CookieStore` belongs to request/session context. By separating them, the app benefits from pooling while safeguarding identity — provided request headers, auth credentials, and cache entries all match the exact user/tenant.

HTTP/TLS buffers or connection pooling must never be treated as business session storage.

## 12. Should browser cookies be forwarded upstream?

**Default: do not forward the entire inbound Cookie header to every outbound service.**

An inbound request can carry cookies meant strictly for your own website:

```http
GET /my-orders HTTP/1.1
Host: app.example.com
Cookie: APPSESSID=secret-app; preference=dark; csrf=token
```

If the backend copies it verbatim:

```java
// WRONG:
outboundHeaders.set(
        HttpHeaders.COOKIE,
        inboundRequest.getHeader(HttpHeaders.COOKIE));
```

Risks introduced:

- Sending `app.example.com` credentials to `orders.partner.example`.
- Leaking unrelated cookies or CSRF tokens.
- Downstream misinterpreting identical cookie names.
- Accidentally bypassing browser domain isolation: Java sends a header your own code built, with no browser to block it.
- Cookie policy depending on redirects/URIs and TLS inspection.
- No audit trail of which cookies are allowed to be forwarded.

### 12.1. When forwarding is allowed

Forward only when the upstream contract **explicitly requires delegated cookies** and the system enforces a trust/security model:

1. Cookie name is on an allowlist.
2. Origin HTTPS hostname/port/path is on an allowlist.
3. Principal and tenant are authenticated before forwarding.
4. The cookie is genuinely intended for the upstream, not an internal `APPSESSID`.
5. Never traverse redirects outside allowed origins.
6. Never log cookies; credentials have expirations and revocation.
7. Test cross-user, cross-tenant, proxy, and TLS scenarios.
8. Consider token exchange/OAuth delegation instead of forwarding browser cookies.

Even if a browser cookie carries `HttpOnly; SameSite=Strict`, your backend can still transmit it via an HTTP client. Browser attributes do not replace server-side security policies.

### 12.2. Cookie fixation and session rotation

If an upstream lets clients pick their own session ID or fails to rotate sessions on login, there is a **session fixation** risk. The backend should not accept raw user-submitted session cookies and treat them as upstream credentials without contract verification/normalization.

When an upstream rotates a session cookie after login or privilege elevation, update the right partition. When Bob logs out, never disrupt Alice's session; when Alice logs out, never leave her old cookie sitting in caches/connection logic.

## 13. Cross-user leakage through caches is even more dangerous than via cookies

Even when outbound `Cookie` headers are properly partitioned, personalized data can still leak via **wrong cache keys**.

Example:

```java
// WRONG: resourceId is identical across users,
// yet the response depends on the upstream session.
@Cacheable(cacheNames = "cart", key = "#cartId")
public CartDto getCart(String cartId, UpstreamSessionContext context) {
    return partnerGateway.getCart(cartId, context);
}
```

Alice requests `cartId=current`, and the cache stores Alice's `CartDto`. Bob requests `cartId=current`, hits the same cache key, and gets Alice's data **even though Bob's outbound cookie was right**.

### 13.1. Cache keys must reflect every authorization boundary

Illustrative key model:

```java
public record CartCacheKey(
        String tenantId,
        String principalId,
        String localSessionId,
        String upstreamServiceId,
        String resourceId,
        long authorizationVersion) {}
```

**Cache only when permitted by contract** and when the key truly incorporates every factor affecting the response. You may also need locale, query options, scope/role/permission version, data version, or upstream account identity.

Never store **raw Cookie headers, session tokens, or Authorization** inside cache keys exposed in logs/Redis diagnostics. Use opaque/pseudonymous identity partitions with proper access controls and lifecycles.

### 13.2. Cache-Control, private, no-store, and Vary

| HTTP directive/header | Caching meaning | Limitation |
|---|---|---|
| `Cache-Control: private` | Response intended for private caches; shared HTTP caches must not store per standard semantics | Does not force custom application caches to honor it automatically |
| `Cache-Control: no-store` | Compliant caches must not store the designated response/request | Does not automatically purge data already leaked into app caches |
| `Cache-Control: no-cache` | May store, but must revalidate before reuse per semantics | **Does not mean do not store** |
| `Vary: Cookie` | Cache distinguishes requests by Cookie header | Not an end-to-end authorization guarantee |
| `Vary: Authorization` | Cache key may depend on Authorization | Does not solve privacy in custom caches |
| `ETag`/`If-None-Match` | Conditional revalidation | Must revalidate only within the right user/tenant scope |
| `Set-Cookie` | Server updates cookie | **Does not automatically render a response uncacheable** in all cases |

**Distinguish HTTP caching from application caching.** Spring Cache, Redis, Caffeine, or custom Maps generally **do not enforce** HTTP `Cache-Control` directives automatically. The application itself must design scope, TTL, authorization checks, invalidate-on-logout, and versioning.

### 13.3. When should you not cache?

Consider `no-store` and skip application caching for:

- User profiles or sensitive data.
- Session establishment/refresh/logout.
- Carts or account balances with changing access permissions.
- In-flight payment/transaction outcomes.
- Responses containing session `Set-Cookie` or secrets.
- Content subject to compliance rules forbidding storage.

If caching is mandatory for optimization, enforce an identity model, keys, TTLs, permission invalidation, encryption, and auditing. Never use a path-only cache key like `GET /me` across all users.

## 14. TLS, proxy, redirect, and SSRF safety when using cookies

Cookies are credentials, so channel and routing security must be strict:

1. Send session cookies only over HTTPS if required by contract (`Secure`).
2. Keep certificate chain and hostname verification enabled; never use trust-all to "fix" PKIX.
3. Never let callers choose arbitrary outbound URLs (SSRF). Enforce scheme/host/port allowlists.
4. Never copy Cookie headers to a `Location` redirect pointing to a different host.
5. If a proxy performs TLS inspection, define the trust boundary and permitted data policies.
6. Never send `Proxy-Authorization` in place of origin Cookie/Authorization.
7. Separate origin cookies from corporate proxy auth credentials.
8. If a request changes hostname or HTTP->HTTPS, re-evaluate cookie scope; never pull blindly from the old host's vault.
9. Never log cookies in wire-level debug, HTTP interceptors, tracing baggage, or exception messages.
10. Never accept `Set-Cookie` from untrusted or out-of-contract error/redirect origins.

### 14.1. Cookies do not grant authorization

Even when Alice's exact cookie is attached to a request, your backend must still verify Alice is authorized to access the requested `cartId`/tenant. Never treat a "valid cookie" alone as proof of action permissions inside your application.

### 14.2. Proxy/origin differences do not erase identity

An HTTP proxy can multiplex or reuse TCP connections. That does not alter `Cookie` headers by itself. When investigating cross-user leakage, inspect cookie stores, request interceptors, proxy forwarding, and upstream/session logic; never blame keep-alive randomly.

If a proxy/gateway caches responses, inspect cache personalization and request headers, not just the Java-side cookie jar.

## 15. Concurrency: request context must not depend on the current thread

Even with a properly partitioned cookie vault, bugs occur if the gateway **picks the wrong partition when sending or receiving Set-Cookie**.

### 15.1. ThreadLocal in servlet thread pools

An error-prone approach:

```java
// ANTI-PATTERN: interceptor reads currentUser
// from a ThreadLocal set/cleared unreliably.
String principal = CURRENT_USER.get();
String cookie = cookiesByUser.get(principal);
request.getHeaders().set("Cookie", cookie);
```

Risks:

- Request threads are reused from pools; missing cleanup leaves stale context attached.
- Work dispatched to another executor may lack the ThreadLocal.
- Asynchronous code or `CompletableFuture` may run on a different worker.
- Exception paths missing `finally` can leave the wrong identity behind.
- A singleton interceptor mutated per user triggers races beyond ThreadLocal.

If your framework provides explicit security context propagation, you may use it, but **you must test it**. For multi-user HTTP gateways, the most auditable approach is **passing an immutable `UpstreamSessionContext` as a parameter**.

### 15.2. Java 21 virtual threads

Virtual thread-per-task avoids reusing the same platform thread for new tasks, yet **does not automatically know user identity** or magically propagate arbitrary ThreadLocals across executors. A shared cookie store remains shared even when calls run on separate virtual threads.

```java
try (var executor =
        java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {

    var alice = executor.submit(
            () -> cartGateway.getCartJson(aliceContext));

    var bob = executor.submit(
            () -> cartGateway.getCartJson(bobContext));

    String aliceBody = alice.get();
    String bobBody = bob.get();
}
```

Safety comes from passing `aliceContext` and `bobContext` explicitly + vault partitioning, **not from virtual threads magically isolating sessions**.

### 15.3. Reactive WebClient/Reactor Context

In Reactor, pipelines switch threads on `publishOn`, `subscribeOn`, or async operators. Never store `currentCookie` in a mutable singleton shared across subscriptions.

Keep immutable context at the method boundary:

```java
Mono<CartDto> loadCart(UpstreamSessionContext context) {
    return Mono.defer(() ->
            outboundGateway.fetchCartFor(context));
}
```

If using Reactor Context, ensure context attaches to the right subscription; test concurrent subscriptions, retries, timeouts, and cancellation. Never reuse a `Mono` that captured Alice's credentials to serve Bob.

### 15.4. Caches and async jobs must carry explicit context

A scheduled job has no inbound user principal. It must use a **separately configured service account identity** or an explicit authorized delegated identity, never "the last logged-in user."

When pushing tasks onto queues/background workers, pass session context per security contracts without serializing raw cookies into queue payloads; pass an opaque session reference with expiry and tenant checks, resolving via the vault at execution time.

## 16. Concurrent cookie updates: right identity is not enough

One user can fire multiple concurrent requests under the same upstream session.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant V as Alice cookie partition
    participant P as Partner API
    A->>V: Read SESSION=old
    B->>V: Read SESSION=old
    A->>P: GET /profile SESSION=old
    B->>P: Refresh session SESSION=old
    P-->>B: Set-Cookie SESSION=new
    B->>V: Save SESSION=new
    P-->>A: Late Set-Cookie SESSION=old
    A->>V: Potential stale overwrite
```

If an upstream rotates cookies and responses arrive out of request order, an older update can overwrite a newer one. This is a **lost update/stale rotation** within the **same partition**—distinct from cross-user leakage, yet still causing authentication failures.

Solutions depending on contract:

- Tag the session state's generation/version at attempt start.
- Use compare-and-set or conditional updates when responses return.
- Serialize login/refresh within a partition when required by the upstream.
- Never serialize all users behind one global lock.
- Check expiry/rotation semantics rather than blindly applying "last response wins."
- Never retain cookies from a revoked login session when a late response arrives.

### 16.1. Cookie deletion must match scope

A response:

```http
Set-Cookie: SESSION=; Path=/; Max-Age=0
```

does not mean deleting every cookie named `SESSION` across all domains/paths or users. Cookie matching/updates must evaluate partition, name, domain/host-only, and path per semantics. Never call `removeAll()` on a shared cookie store to log out one person.

### 16.2. Cookie name prefixes do not solve user isolation

Cookies named `__Host-SESSION` carry constraints enforced by modern browsers (e.g., Secure, Path=/, no Domain). The `__Secure-` prefix similarly enforces Secure. They help prevent cookie scoping/fixation issues, yet **do not create a userId partition** in the backend.

Never assume every Java cookie implementation validates all prefixes and modern attributes like a browser. If the contract uses these prefixes, test your specific client's parser/policy.

## 17. Upstream session lifecycle: create, rotate, expire, logout

A session vault needs a clear state machine:

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> ACTIVE: Upstream login succeeded
    ACTIVE --> ACTIVE: Scoped Set-Cookie update
    ACTIVE --> REFRESHING: Expiring / auth challenge
    REFRESHING --> ACTIVE: Verified new session cookie
    REFRESHING --> EXPIRED: Refresh failed or deadline
    ACTIVE --> REVOKED: User logout / admin revoke
    ACTIVE --> EXPIRED: Max-Age / expiry
    EXPIRED --> ACTIVE: Explicit reauthentication
    REVOKED --> [*]
```

Each event requires distinct handling:

| Event | Required action |
|---|---|
| Login succeeded | Create partition for exact principal/session and store valid Set-Cookie |
| Login failed | Do not store invalid credentials/out-of-policy Set-Cookie |
| Cookie rotated | Update exact partition, guarding against stale responses |
| Local session expired | Clear/stop issuing cookies for new requests |
| Upstream cookie expired | Stop sending expired cookies; refresh/re-login if permitted |
| User logged out | Revoke local partition and upstream session if upstream supports it |
| User switched tenant | Never reuse old tenant cookies |
| User switched account | Create fresh partition; never forward old credentials |
| Account permission revoked | Invalidate cached personalized responses and sessions per policy |
| Credential compromised | Revoke, rotate secrets, audit |
| Service shutdown | Close clients, clean up storage/queues, never log secrets |

**Local logout does not guarantee upstream session invalidation at the partner.** If the API provides a logout/revoke endpoint, call it and handle failures per contract. Otherwise, rely on expiration and strict credential storage controls while managing validity risk until TTL expiry.

### 17.1. Store cookies as secrets

- Encrypt at rest in persistent storage/Redis per threat model.
- Enforce RBAC/tenant boundaries on the vault.
- Apply TTL based on both cookie expiry and local session TTL, choosing the stricter bound when needed.
- Cap cookie count, per-cookie size, and total bytes to prevent storage exhaustion.
- Never print raw cookies in exceptions, traces, metrics, support tickets, or audit events.
- Never store cookies in URLs/query parameters.
- Maintain revocation/rotation procedures and anomaly monitoring.
- Use immutable session references in logs, avoiding identifiers from which secrets could be inferred.

### 17.2. Fail closed when context is unknown

If a request lacks a verified identity, has an expired session, or has a tenant mismatch, **never fall back to a shared CookieManager** or the last-known cookie. Return structured authentication/authorization/session-expired errors, or explicitly use **service identity** only when permitted by business policy.

**Safely having no cookie is almost always better than sending the wrong user's cookie.**

## 18. Timeouts, retries, and cookie rotation

An HTTP attempt can:

- Time out before the server processes it.
- Time out after the server logs in and emits `Set-Cookie`, losing the response.
- Receive `Set-Cookie` and fail during body decoding.
- Receive HTTP 302 with `Set-Cookie` on a redirect response.
- Receive 401/403 requiring refresh or session invalidation.
- Be cancelled by the caller while the network call is in flight.

### 18.1. Never treat timeouts as logout or login success

When a login POST times out on response, the upstream may have created a session whose cookie the caller never received. Never borrow a previous user's cookie. Use bounded login retries with proper credential scope and idempotency/single-flight when supported by the upstream.

### 18.2. Retries must preserve exact session context

If `GET /cart` hits 503:

1. Verify the operation is eligible for retry.
2. Close/consume the response before retrying.
3. Preserve the original request's `UpstreamSessionContext`.
4. Fetch the latest cookie from the **same partition** if rotation occurred, never from a global last-cookie.
5. Respect `maxAttempts`, backoff/jitter, `Retry-After`, rate limits, and business deadlines.
6. Avoid retrying POSTs with side effects when the remote outcome is unknown and no idempotency contract exists.

### 18.3. 401 needs its own policy, never another user's session

A 401 response may mean:

- Upstream cookie expired.
- User not logged in upstream.
- Cookie revoked.
- Login failed.
- Wrong identity/cookie leak.

**Never "fix" 401 by using a shared service admin cookie** when the operation demands delegated user identity. Refresh/re-login only for **that exact partition**, with attempt caps, returning an error if the user is no longer authorized.

### 18.4. Set-Cookie on redirects

Some login flows use HTTP 302/303 with `Set-Cookie` before redirecting. If the HTTP client auto-follows redirects, verify whether `Set-Cookie` from intermediate responses is properly stored. When handling manually, always validate `Location`, scheme/host allowlists, and cookie scope.

**Never forward Cookie headers to cross-origin redirects** via uncontrolled manual copying.

## 19. Caching with session cookies: three distinct layers

```mermaid
flowchart LR
    U["Alice / Bob"] --> A["Application in-memory/Redis cache"]
    A --> H["HTTP client / reverse proxy caches"]
    H --> C["CDN / gateway / origin"]
```

**Each cache layer can have different keys and policies.** Fixing the vault while leaving a URI-only Redis cache key still leaves a data-leak vulnerability.

### 19.1. Shared HTTP caches

If responses depend on session cookies, upstreams should emit appropriate cache policies, such as:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Vary: Cookie
Content-Type: application/json
```

`Cache-Control: private` restricts shared HTTP caches from storing responses, and `no-store` instructs compliant caches not to store them; using both can be redundant yet clearly signals intent to protect private data. `Vary: Cookie` distinguishes cache keys by request headers, yet **does not replace auth/authorization or no-store**.

Never assume the presence of `Set-Cookie` renders a response **uncacheable** in every circumstance. Choose `Cache-Control` explicitly.

### 19.2. Redis/Caffeine/Spring Cache

Custom application caches do not automatically read `Cache-Control`. Unsafe example:

```java
@Cacheable(cacheNames = "profile", key = "'/v1/me'")
public Profile profile(UpstreamSessionContext context) {
    return gateway.loadProfile(context);
}
```

Every user hits the same cache key. If caching is truly necessary, keys must include tenant/principal/session or sufficient scope/version so permissions never mix, along with TTLs and invalidation on logout/revocation.

A key data type can look like:

```java
public record PersonalizedCacheKey(
        String tenantId,
        String principalId,
        String sessionRef,
        String upstreamServiceId,
        String operation,
        String resourceId,
        long accessPolicyVersion) {}
```

Never place raw cookies/Authorization headers inside cache keys that might be logged or inspected outside authorized bounds. If permissions/resource visibility change without the key changing, stale authorized data can still be served. For highly sensitive data, **not caching** may be safer.

### 19.3. Browser caches are not backend caches

`SameSite` or `HttpOnly` cookies are browser controls; they do not govern server-side Redis caches. HTTP `Cache-Control` does not automatically purge old data already written into an application cache. Identity/cache protection must be designed separately for each layer.

## 20. Observability: proving right-session usage without logging credentials

Fields worth observing:

| Suggested field/metric | Example | Explanation |
|---|---|---|
| `downstream.service` | partner-orders | Logical upstream |
| `operation` | get-cart | URI template/use case |
| `request.identity.kind` | delegated-user/service | Distinguishes identity model |
| `session.partition.ref` | Opaque log-safe ID | Correlates exact partition |
| `tenant.ref` | Pseudonymized/controlled | Partition visibility if needed |
| `cookie.names` | Allowlisted names only | Detects wrong policy without storing values |
| `cookie.jar.mode` | none/per-request/per-session | Audits transport |
| `session.refresh.count` | 1 | Detects login storms |
| `session.rotation.count` | 2 | Observes new sessions |
| `http.status_code` | 200/401/503 | Actual HTTP status |
| `response.cache.hit` | true/false | Audits caching |
| `cache.partition.ref` | Controlled short ID | Detects cross-user cache hits |
| `retry.attempt` | 1,2,3 | Retry budget |
| `proxy.route` | approved-egress | Route, never credentials |

This is a suggested schema, not fields automatically emitted by Spring/Micrometer/OpenTelemetry. **Never log session cookie values, raw Set-Cookie, request Cookie headers, Authorization, Proxy-Authorization, passwords, or private keys.**

### 20.1. Investigating an incident where Alice saw Bob's data

Collect redacted evidence:

1. Did the incoming principal/tenant/session reference genuinely belong to Alice?
2. Which upstream session partition key was resolved?
3. Which cookie source did the outbound request use: explicit vault, default headers, or a hidden cookie jar?
4. Did response status/`Set-Cookie` update the wrong partition?
5. Which cache layer hit, and did the key include identity/version?
6. Did any redirect/proxy/gateway cache alter the request?
7. Did retries/async tasks use a stale context?
8. If a leak is confirmed, revoke affected sessions, invalidate caches, and execute incident response per policy.

Never extract real cookie values from logs to "reproduce" issues, as that propagates secrets further. Use controlled test credentials and request correlation.

## 21. Practical integration test: two CookieManagers do not share sessions

A simple test can use JDK `HttpServer` to simulate login and a `/me` endpoint. Each user creates a separate `CookieManager`; the test asserts the two `SID` values never cross. This tests **jar isolation**, not production authentication flows.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class CookieIsolationJdkTest {

    @Test
    void separateCookieJarsKeepAliceAndBobApart() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/login", exchange -> {
            // Test fixture only: query controlled by test.
            String query = exchange.getRequestURI().getRawQuery();
            String user = query.substring("user=".length());

            exchange.getResponseHeaders().add(
                    "Set-Cookie",
                    "SID=" + user + "; Path=/; HttpOnly");

            respond(exchange, "logged-in");
        });

        server.createContext("/me", exchange -> {
            String cookie = exchange.getRequestHeaders()
                    .getFirst("Cookie");
            respond(exchange, cookie == null ? "" : cookie);
        });

        server.start();

        URI base = URI.create(
                "http://127.0.0.1:" +
                server.getAddress().getPort());

        try (HttpClient alice = isolatedClient();
             HttpClient bob = isolatedClient()) {

            get(alice, base.resolve("/login?user=alice"));
            get(bob, base.resolve("/login?user=bob"));

            String aliceCookie = get(
                    alice, base.resolve("/me"));
            String bobCookie = get(
                    bob, base.resolve("/me"));

            assertTrue(aliceCookie.contains("SID=alice"));
            assertFalse(aliceCookie.contains("SID=bob"));

            assertTrue(bobCookie.contains("SID=bob"));
            assertFalse(bobCookie.contains("SID=alice"));

        } finally {
            server.stop(0);
        }
    }

    private static HttpClient isolatedClient() {
        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        return HttpClient.newBuilder()
                .cookieHandler(jar)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    private static String get(HttpClient client, URI uri)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET().build();

        return client.send(request,
                HttpResponse.BodyHandlers.ofString()).body();
    }

    private static void respond(
            HttpExchange exchange, String value)
            throws IOException {

        byte[] body = value.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(200, body.length);

        try (OutputStream output = exchange.getResponseBody()) {
            output.write(body);
        }
    }
}
```

The test uses **loopback HTTP** with fake cookies `SID=alice/bob` to verify JDK cookie store isolation; never use this setup to carry real sessions. Production requires HTTPS/TLS verification, Secure cookies, cookie expiry, proxy policies, and authorization.

**Key testing point:** separating `CookieManager` keeps Alice/Bob out of the same store. It does not prove a client-per-session strategy scales. For shared transport + vault architectures, replace this test with assertions verifying **the exact user context is attached to requests and Set-Cookies save to the right partition**.

### 21.1. Negative test with a shared CookieManager

To reproduce the risk in a dedicated test fixture, have Alice and Bob share a single client with one `CookieManager`, log in sequentially, and inspect the Cookie header sent on Alice's request. Sharing name/domain/path, the jar retains the latest session or wrong identity. Never write fixed response-order assertions as a concurrency guarantee; the goal is proving **there is no per-user partition** and catching mismatches.

Never run this test with production accounts: all session values must be locally generated test secrets.

### 21.2. Testing shared transport + vault

Under the vault model, configure the HTTP mock server to capture request headers in memory without **logging raw cookies to build logs**. The test inspects captured headers in memory and discards them. Assertions:

1. Alice's request carries Alice's exact token/cookie.
2. Bob's request carries Bob's exact token/cookie.
3. Alice's request **never** carries Bob's cookie.
4. Bob's request **never** carries Alice's cookie.
5. Alice's `Set-Cookie` response writes to Alice's partition.
6. Bob's `Set-Cookie` response writes to Bob's partition.
7. When Alice logs out, Bob's session continues normally.
8. When Alice switches tenant/session, old tenant/session values are never reused.
9. The shared HTTP client has no hidden extra cookie jar.
10. Custom Redis/Spring caches never serve Alice's response to Bob.

## 22. User isolation, cookie, and cache test matrix

| Scenario | Test setup | Expectation |
|---|---|---|
| Alice logs in then Bob logs in | Same partner origin/cookie name | No cross-user partition overwrite |
| Bob logs in then Alice GETs | Sequential | Alice retains Alice's cookie/identity |
| Alice and Bob GET concurrently | Barrier/latch | Request headers do not mix |
| 100 concurrent users | Bounded load test | Zero cross-user leakage |
| Same user, two devices | Two local session IDs | Not confused when contract requires two sessions |
| Same user, two tenants | Different tenantIds | Never reuse old tenant's cookie |
| Service account vs. user account | Two identity kinds | No fallback from delegated to service |
| Set-Cookie rotation | New response | Right partition updated; old cookie withheld |
| Late stale response | Race between refresh and GET | Does not overwrite newer session version |
| Set-Cookie Max-Age=0 | Upstream logout | Deletes only matching cookie scope/partition |
| Cookie expiry | Fake clock or controlled TTL | Expired cookie withheld |
| Duplicate names with different Paths | Partner returns multiple cookies | Selects per exact request path |
| Host-only cookie | Call sibling hostname | Not forwarded |
| Domain cookie | Valid subdomain matching test | Does not exceed scope |
| Secure cookie | Attempt HTTP target in test | Withheld over HTTP |
| Public suffix | Malformed Domain | Rejected per policy |
| Multi-line Set-Cookie response | Two separate fields | Parsed completely without comma joining |
| Expires containing comma | Valid timestamp | Header not split incorrectly |
| Excessive cookie size/count | Flood Set-Cookie | Bounded store/validation |
| Same-origin redirect | Permitted 302/303 | Cookie scope stays accurate |
| Foreign-origin redirect | Location to external host | Neither cookies nor tokens sent |
| Proxy CONNECT | HTTPS over proxy | Origin cookie scope preserved |
| Shared RestClient defaultHeader | Enable anti-pattern test | Policy/security test catches failure |
| Shared WebClient defaultCookie | Enable anti-pattern test | Policy/security test catches failure |
| Shared Apache HC5 default CookieStore | Shared client test | Detects missing partition |
| Reactor context switch | publishOn/subscribeOn | Cookie still matches right principal |
| Virtual threads | Concurrent per-task calls | No ThreadLocal dependency |
| URI-only cache key | `/me` or `/cart/current` | Detects cross-user cache hit |
| Identity-aware cache key | Distinct Alice/Bob | No entry reuse across users |
| Cache invalidation | Logout/revoke | Personalized entry no longer served |
| HTTP 401 + refresh | One user expires | Refreshes only that partition |
| HTTP 503 + retry | Backoff/attempt 2 | Preserves original session context |
| Login timeout | No Set-Cookie response | Never borrows another person's cookie |
| Failed transport response | IOException/timeout | Never randomly mutates sessions |
| Logging/tracing | Inspect log output | Zero Cookie/Set-Cookie secrets |

### 22.1. Tests must verify the right data, not just the right cookie header

An endpoint can return personalized data from an **API gateway cache** or application layer even when outbound `Cookie` is right. Include simulated `ownerId`/tenant in response bodies and assert:

```java
assertEquals("alice", aliceResponse.ownerId());
assertEquals("bob", bobResponse.ownerId());
```

Also assert that cache keys or lookup paths include identity. A test checking only HTTP 200 will **miss** the leak.

### 22.2. Deterministic concurrency tests

Use `CountDownLatch`, `CyclicBarrier`, or a mock server with request barriers so Alice/Bob log in and refresh concurrently, returning responses in **reverse order**. Verify the vault does not use a mutable `lastCookie` field for `Set-Cookie`.

Never rely on `Thread.sleep(100)` to manufacture races; such tests are flaky and hard to reproduce.

### 22.3. Testing cancellation and delayed responses

If Alice logs out while an outbound request for Alice is still running and the server subsequently returns a new `Set-Cookie`, the vault **must not resurrect** the revoked session. Enforce generation checks or revoked states.

Likewise, retries firing after a local session expired must stop/re-check permissions rather than holding onto cached cookies past logout.

## 23. Pre-implementation review checklist

- [ ] Identified outbound identity as service, per-user, or per-tenant.
- [ ] If cookies are unnecessary, did not enable a cookie jar simply because an example showed CookieManager.
- [ ] No singleton CookieManager/CookieStore holding cookies for multiple user sessions.
- [ ] Shared client/connection pool never silently attaches cookies from a hidden jar.
- [ ] Every cookie vault entry is partitioned by tenant/principal/session/upstream.
- [ ] Never pulls unauthenticated userId/tenantId from request parameters to look up cookies.
- [ ] No mutable currentUser/currentCookie field in singleton interceptors.
- [ ] Request-local Cookie headers/cookies fetched strictly from the right session partition.
- [ ] Properly handles Cookie vs. Set-Cookie, Domain, Path, Secure, expiry, and deletion.
- [ ] Never parses Set-Cookie via naive comma or semicolon splitting.
- [ ] Session tokens and raw cookies treated as secrets, absent from logs/traces.
- [ ] `HttpOnly`/`SameSite` not treated as server-to-server isolation.
- [ ] TLS certificate and hostname verification always enabled, proxy routes allowlisted.
- [ ] Cookie credentials never forwarded to unknown redirect hosts or insecure HTTP.
- [ ] Inbound browser cookie forwarding governed by explicit allowlist/contract.
- [ ] Never uses a shared service account session when business logic requires delegated user identity.
- [ ] Cookie rotation/expiry/logout and delayed responses handled with proper generation tracking.
- [ ] One user logging out never impacts another user's session.
- [ ] Once a local session is revoked, stale responses cannot recreate that session's cookie.
- [ ] Error/retry flows preserve context and never fall back to arbitrary cookies.
- [ ] Login POSTs and side-effecting operations have clear retry/idempotency policies.
- [ ] User data cache keys include proper identity, scope, and version.
- [ ] HTTP cache policies for personalized data are appropriate (`private/no-store` when needed).
- [ ] Redis/Caffeine/Spring Cache do not blindly skip key design expecting Cache-Control enforcement.
- [ ] Unit and integration tests cover Alice/Bob, tenants, expiry, and redirects.
- [ ] Load tests verify zero unbounded memory/session-store growth.
- [ ] Monitoring detects session leaks/401 storms/wrong-partition cache hits without logging credentials.

## 24. Common design mistakes

| Anti-pattern | Risk | Fix |
|---|---|---|
| One CookieManager for all users | Alice uses Bob's session | Partition by session/user |
| Assuming thread-safe CookieManager suffices | Wrong identity logic | Partition and test |
| Singleton interceptor with mutable `currentCookie` | Races, credential leaks | Request-local headers |
| New HttpClient per request | Resource overhead | Shared transport + vault, or bounded per-session |
| Partitioning solely by URI | Same partner host, multiple users | Identity/session key |
| Partitioning solely by userId | Devices/tenants get mixed | Include tenant/local session |
| Shared service account for `/me` | All users share one account | Delegated identity or separate contract |
| Forwarding full inbound Cookie header | Leaks APPSESSID to partner | Cookie allowlist + trusted origin |
| Sending raw Set-Cookie as Cookie | Malformed header, leaks attributes | Parse/serialize properly |
| Splitting Set-Cookie by comma | Breaks Expires | Field-aware parser |
| Ignoring Secure/Domain/Path | Sends credentials to wrong host/scheme | Validate cookie matching |
| Relying on HttpOnly/SameSite for backend isolation | No browser policy in Java | Explicit server-side checks |
| Alice's WebClient defaultCookie | Every caller carries Alice's cookie | Request-local cookies |
| Shared Apache HC5 default CookieStore | Cookie jar shared | Per-session context/store |
| ThreadLocal currentUser in reactive code | Context lost/hops threads | Explicit context/Reactor context |
| Locking only the CookieStore Map | Cross-user logic remains broken | Identity partitioning |
| Old response overwrites newer cookie | Session rollback | Generation/CAS or serialized refresh |
| Logout clears only UI session | Upstream cookie stays alive | Vault revoke and upstream logout |
| Retrying 401 with shared admin cookie | Privilege escalation | Refresh exact user partition |
| URI-only cache key | Serves Alice's data to Bob | Identity/scope-aware cache key or no-store |
| Assuming `Set-Cookie` prevents caching | Shared cache may still store | Explicit Cache-Control/app policy |
| Logging raw Cookie headers | Session hijacking | Redaction and opaque references |
| Testing only HTTP 200 status | Misses wrong-user data | Assert ownerId/tenant and cookies |
| Skipping concurrent login tests | Races go undetected | Barriers/fault injection |
| Unbounded session counts | Memory/connection exhaustion | TTL/quota/eviction policies |

## 25. Synthesis scenario: OrderService connecting to three upstreams

A multi-tenant Spring Boot 3.3 application integrates:

- **Partner Orders:** requires per-end-user login cookies.
- **Inventory:** uses stateless service tokens for stock reads.
- **Payment:** uses mTLS/service credentials and idempotency keys; no browser cookies.

Design:

```mermaid
flowchart TB
    A["Alice request tenant T1"] --> AUTH["Authentication + authorization"]
    B["Bob request tenant T1"] --> AUTH
    AUTH --> O["OrderService"]
    O --> C["PartnerCookieGateway"]
    O --> I["InventoryGateway"]
    O --> P["PaymentGateway"]
    C --> V["Partitioned Session Vault"]
    V --> T["Shared HTTP transport, request-local Cookie"]
    T --> PO["Partner Orders API"]
    I --> IT["Stateless service token + no cookie jar"]
    IT --> IA["Inventory API"]
    P --> PT["mTLS + idempotency key"]
    PT --> PA["Payment API"]
    O -.-> K["Per-user / per-tenant cache policy"]
```

### 25.1. Alice and Bob calling Partner Orders

1. Inbound security layer verifies user/tenant.
2. Gateway creates an immutable session context.
3. Vault fetches cookies for the exact principal and partner origin.
4. Outbound request attaches dedicated Cookies.
5. Response `Set-Cookie` updates the matching partition.
6. Personalized carts are cached by identity/scope or not cached at all.
7. Logout/revocation affects only the corresponding session.

### 25.2. Inventory needs no cookies

Use a properly scoped service token **without enabling CookieManager**. Shared responses are cached only if data truly does not depend on user/tenant or if the cache key reflects the policy. Never use Partner Orders' session to call Inventory.

### 25.3. Payment uses a separate identity

Payment mTLS verifies both server and client; the idempotency key binds to the payment intent. Never forward browser cookies or Partner Orders sessions to Payment. If a response times out after POST, the remote outcome may be UNKNOWN: use reconciliation/partner contracts rather than blindly retrying with a new operation ID.

### 25.4. Testing failure isolation

When Bob's login/refresh fails or his cookie expires:

- Alice continues using Partner Orders normally.
- Inventory continues using service credentials.
- Payment is unaffected by Partner Orders' session vault.
- Caching never serves Bob's cart to Alice.
- Metrics report errors under the right upstream/session partition without exposing secrets.

**Isolate identities first, optimize connection pooling second.** A shared HTTP connection can be safe; a shared user cookie jar is not.

## 26. Self-check questions

1. Which header does a server normally use to send an HTTP cookie, and which header does the client send back?
2. Why is a session cookie treated as a bearer credential?
3. Which attributes does a default CookieManager rely on to match cookies?
4. Why are Domain and Path insufficient to distinguish Alice and Bob?
5. Does a thread-safe CookieStore guarantee user identity isolation?
6. Does sharing a connection pool mean sharing session cookies?
7. What is cross-user session leakage?
8. Why can two sequential logins still leak sessions under a shared cookie jar?
9. When can a shared service-account cookie be valid?
10. Why is a service identity not equivalent to a delegated user identity?
11. Does browser `HttpOnly` prevent a Java backend from reading cookies?
12. Does `SameSite` automatically protect a Java HTTP client from sending the wrong Cookie?
13. How do host-only cookies and Domain cookies differ?
14. How must a `Secure` cookie be handled when the origin switches to HTTP?
15. Why must `Set-Cookie` headers never be split by comma?
16. Should `Set-Cookie` attributes be sent verbatim in the `Cookie` request header?
17. Why does a partition key sometimes require `tenantId`, `userId`, and `localSessionId`?
18. What strategies exist for separating `CookieStore` from a shared transport?
19. Why should you avoid creating a new `HttpClient` per request in multi-user systems?
20. Does `CookiePolicy.ACCEPT_ORIGINAL_SERVER` add per-user partitioning?
21. Is RestClient's `defaultHeader` Cookie for Alice safe when Bob calls it?
22. How do WebClient `defaultCookie` and request-local cookies differ?
23. Why are Spring RestClient per-request headers insufficient if Apache HC5 holds a shared CookieStore?
24. How can Apache HC5's `HttpClientContext.setCookieStore` help partition CookieStores?
25. Can a WebClient `Mono` lose `ThreadLocal` context across `publishOn`?
26. Do virtual threads automatically separate cookie jars per user?
27. Why must response `Set-Cookie` be saved back to the original request's partition?
28. What risk does an old response arriving late after a refresh create?
29. How do you prevent a post-logout late response from resurrecting a revoked session?
30. Which exact scope must cookie deletion via `Max-Age=0` target?
31. Why should the entire inbound browser `Cookie` header never be forwarded to partners?
32. How should 401 or refresh failures be handled without substituting an admin session for a user?
33. Does a timeout after a login POST prove the server did not create a session?
34. Do HTTP caches and application caches interpret `Cache-Control` identically?
35. Why is a URI-only cache key for `/me` unsafe?
36. Do `Vary: Cookie` replace authorization and `no-store`?
37. Should raw session cookies be used as Redis cache keys or metric labels?
38. Which test catches Alice's response containing Bob's `ownerId` despite HTTP 200?
39. What should concurrent login tests use to orchestrate races instead of `Thread.sleep`?
40. How does separating Orders, Inventory, and Payment prevent cross-service cookie leakage?

## 27. References

- **RFC 6265 — HTTP State Management Mechanism:** [RFC 6265](https://www.rfc-editor.org/rfc/rfc6265), Set-Cookie/Cookie formats, Domain, Path, expiry, and matching.
- **RFC 6265bis and browser cookie updates:** consult updated IETF HTTP State Management Mechanism drafts when testing SameSite, prefixes, and Partitioned semantics; never assume Java cookie APIs support every browser extension.
- **RFC 9110 — HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110), HTTP methods, status codes, Authorization, and caching-related semantics.
- **RFC 9111 — HTTP Caching:** [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111), Cache-Control, private/no-store, Vary, and shared caches.
- **Java SE 21:** [CookieManager](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieManager.html), [CookieStore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieStore.html), [CookieHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieHandler.html).
- **Java SE 21:** [HttpCookie](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/HttpCookie.html), [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html).
- **Spring Framework 6.1:** [REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), RestClient/WebClient, per-request headers, and response lifecycles.
- **Spring Framework:** [WebClient.Builder](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/reactive/function/client/WebClient.Builder.html), default cookies; [WebClient.RequestHeadersSpec](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/reactive/function/client/WebClient.RequestHeadersSpec.html), request-local cookies.
- **Apache HttpClient 5:** Apache HttpComponents HttpClient 5 CookieStore and HttpClientContext APIs; verify the exact HC5 version bundled with Spring Boot 3.3.
- **OWASP:** Session Management Cheat Sheet and Cross-Site Request Forgery Prevention Cheat Sheet, covering session IDs, cookie scope, and credential leakage risks.

Before copying code, verify Java 21/Spring 6.1/Apache HC5/Reactor Netty dependency versions, upstream cookie contracts, HTTP proxy/TLS routing, and session store security for your real system. This lesson completes the STEP 4 technical content authoring; specialized QA is handled separately in STEP 6.

**Remember:** **Shared HTTP transport does not mean shared user sessions.** By default, CookieManager/CookieStore only know URI/domain/path/expiry—**they know nothing about Alice, Bob, tenants, or local login sessions**. Never use a singleton cookie jar for independent user sessions; if an API needs no cookies, do not store cookies. When cookie auth is required, pass **explicit identity**, partition the cookie vault by principal/tenant/session/upstream, attach Cookies per request, and record Set-Cookies back to the exact partition. At the same time, control **TLS, redirects, browser-cookie forwarding, expiry, logout, rotation races, cache keys, retries, logging, and concurrency tests**. An HTTP 200 success is worthless if the response belongs to the wrong user.
