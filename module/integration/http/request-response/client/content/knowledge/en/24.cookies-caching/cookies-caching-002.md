# CookieManager, CookieStore, or CookieJar by Library

## 1. Goal: stateful cookie management in HTTP clients

In the **Cookies and Caching** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the goal is to design reliable HTTP clients: building URIs, headers, methods, and responses; handling authentication, timeouts, retries, connections, and observing network errors. A key question is **whether cookies sent by an upstream in a response are saved and automatically attached to subsequent requests**.

For example, a partner system logs in using a session cookie:

~~~http
POST /session/login HTTP/1.1
Host: portal.partner.example
Content-Type: application/json

{"account":"integration-user","password":"<fake-password>"}
~~~

~~~http
HTTP/1.1 200 OK
Set-Cookie: SESSION_ID=example-session-not-real; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"state":"authenticated"}
~~~

The next call needs to send the cookie if the session is valid and the endpoint requires it:

~~~http
GET /v1/reports/17 HTTP/1.1
Host: portal.partner.example
Cookie: SESSION_ID=example-session-not-real
Accept: application/json
~~~

All values in the examples are **synthetic**. Never use real cookies/tokens in code, documentation, screenshots, or logs.

The problem: libraries do not share the same cookie mechanisms and defaults. `java.net.CookieManager` manages state for JDK HttpClient when explicitly attached; Apache HttpClient 5 has `CookieStore` and execution context; OkHttp uses `CookieJar`; Spring RestClient/WebClient depend on the underlying transport or manually attached cookies.

### 1.1. After this lesson, what will you be able to do?

1. Properly read `Set-Cookie` and understand the conditions for sending the `Cookie` header.
2. Distinguish cookie stores, cookie acceptance policies, cookie selection, and HTTP response caches.
3. Configure JDK HttpClient with `CookieManager/CookieStore/CookiePolicy`.
4. Use Apache HttpClient 5 `BasicCookieStore` per client or per execution context.
5. Use OkHttp `CookieJar` and implement an in-memory store with clear rules.
6. Understand how Spring RestClient/WebClient interact with cookies and the underlying connector.
7. Decide when to disable cookies when integrating stateless APIs.
8. Isolate cookies by account, tenant, environment, and origin; handle redirects, retries, logout, and rotation.
9. Test expiry, Domain/Path/Secure, 401/403, and session leakage scenarios.

Examples use Java 17+, JDK HttpClient, Spring Framework 6.1+, Apache HttpClient 5, and OkHttp 4.x/5.x with notes on version differences.

## 2. How do cookies work over HTTP?

Cookies are created/updated by the server via the **response header `Set-Cookie`**, while the client sends matching cookies in the **request header `Cookie`**.

~~~mermaid
sequenceDiagram
    participant App as Integration adapter
    participant Jar as Cookie store / policy
    participant Client as HTTP transport
    participant Server as Upstream
    App->>Client: POST /session/login
    Client->>Server: Login request
    Server-->>Client: 200 Set-Cookie: SESSION_ID=...
    Client->>Jar: Parse, validate, save cookie
    App->>Client: GET /reports/17
    Client->>Jar: Select cookies for scheme/host/path
    Jar-->>Client: SESSION_ID cookie
    Client->>Server: GET with Cookie header
    Server-->>Client: 200 report
~~~

You must distinguish **the two header types**:

~~~http
# Response: server sets a cookie and attributes.
Set-Cookie: SESSION_ID=abc123; Path=/; Secure; HttpOnly
~~~

~~~http
# Request: client sends name=value of matching cookies.
Cookie: SESSION_ID=abc123
~~~

The `Path`, `Secure`, `HttpOnly`, and `SameSite` attributes are **not** sent back as cookie pairs in the request header. A response can contain multiple `Set-Cookie` fields; never join multiple fields with a comma like a regular list-based header, because attributes like `Expires` contain commas in the date string.

### 2.1. Is a cookie authentication?

A cookie itself is an HTTP state storage mechanism. A cookie's value can be:

- A session identifier used to access an authenticated session.
- A language or pagination preference cookie.
- A CSRF token/double-submit token under a custom protocol.
- A tracking identifier or telemetry value.
- A feature flag or customization data.

If `SESSION_ID` is a bearer session identifier, anyone knowing that value can hijack access until the session expires or is revoked. Treat **session cookies as secrets**, similar to Bearer tokens.

### 2.2. A cookie is not an HTTP cache

A cookie store saves `name/value` bound to domain, path, expiry, and other attributes; an HTTP cache stores **representations/responses** alongside metadata such as `ETag`, `Last-Modified`, `Cache-Control`, and `Vary`. They are different features even though both appear in the Cookies and Caching chapter.

## 3. Cookie attributes you must understand before using libraries

~~~http
Set-Cookie: SESSION_ID=example; Path=/v1; Secure; HttpOnly; SameSite=Strict; Max-Age=1800
~~~

| Attribute | Purpose | Important note for Java HTTP clients |
| --- | --- | --- |
| Name/Value | Cookie identifier and content | May be a credential; do not log |
| Domain | Applicable hostname/domain scope | Do not allow an arbitrary origin to set cookies for unrelated domains |
| Path | Filters applicable URL paths | **Not a tenant isolation or authorization mechanism** |
| Secure | Send cookie only over secure connections per client semantics | Use HTTPS/TLS and do not downgrade |
| HttpOnly | Restricts JavaScript access in browsers | **Does not hide cookies from Java code or loggers** |
| SameSite | Mitigates certain cross-site requests by browsers | Do not assume native HTTP clients enforce browser policies |
| Max-Age | Lifetime in seconds; <=0 usually deletes | Must check expiry/eviction |
| Expires | Expiration timestamp as an HTTP date | Max-Age takes precedence per browser specs when both are present |
| No Max-Age/Expires | Session cookie | In-memory jars may lose state when the process terminates |
| Partitioned | Site-partitioned cookies in certain browsers | Do not assume Java libraries support CHIPS |
| `__Host-`/`__Secure-` prefixes | Constraints per browser rules | Verify whether your library enforces these policies |

**Important:** Cookie standards and the actual behavior of Java HTTP clients do not completely match browsers. Some libraries implement RFC 6265 cookie matching without simulating *site context* and SameSite. The rest must be designed by the application, especially if the HTTP client acts on behalf of users instead of a browser.

### 3.1. Host-only vs. Domain cookies

~~~http
# Without Domain: cookie is bound to the origin host that created it.
Set-Cookie: SID=host-only; Path=/; Secure
~~~

~~~http
# With Domain: may apply to matching subdomains.
Set-Cookie: SID=domain-wide; Domain=partner.example; Path=/; Secure
~~~

The two types have different scopes. If a sibling subdomain is compromised, a broad Domain cookie can create cookie injection or session confusion risks. For separate integrations, prefer host-only when supported by the upstream and isolate jars per upstream.

### 3.2. Path filters requests, not identities

`Path=/finance` may cause the cookie to be attached to `/finance/reports` but not `/public`, depending on the matching algorithm. **Path is not a security isolation mechanism**: the same host can serve multiple applications and Java code can inspect cookie values without going through a browser.

### 3.3. Secure and TLS

`Secure` helps restrict sending cookies over insecure HTTP, but does not replace TLS validation. Never disable hostname verification, never carry a session cookie across an HTTPS-to-HTTP redirect, and never manually attach cookies to every request "for convenience."

### 3.4. HttpOnly and SameSite are not native client auth policies

- `HttpOnly` controls access from browser JavaScript; it does **not** protect cookies from logging interceptors in server-side Java.
- `SameSite=Lax/Strict/None` defines site/cross-site semantics in browsers. A batch client may have no concept of top-level site, navigation, or initiator; never assume it enforces SameSite like a browser.
- `SameSite` does not replace CSRF tokens or authorization checks.
- Cookies must be scope-checked on the server and bound to a session/principal; clients should not rely on cookie values alone to determine an internal user's permissions.

## 4. Quick comparison: CookieManager, CookieStore, CookieJar

| Client/transport | Configuration or interface | Default behavior when unconfigured | Storage scope |
| --- | --- | --- | --- |
| JDK `java.net.http.HttpClient` | `Builder.cookieHandler(CookieManager)` | No CookieHandler if unconfigured | Store belonging to the attached manager |
| JDK `CookieManager` | `CookieStore + CookiePolicy` | Default manager uses in-memory store + `ACCEPT_ORIGINAL_SERVER` | Manager/store instance |
| Apache HttpClient 5 classic | `CookieStore`, `BasicCookieStore`, `HttpClientContext` | Cookie management is typically enabled in classic clients | Client default store or per-context store |
| OkHttp | `CookieJar` | `CookieJar.NO_COOKIES` | Jar configured on the client |
| Spring `RestClient` | Underlying `ClientHttpRequestFactory` | Depends on JDK/HC5/Jetty/... and version/Boot settings | Transport/context |
| Spring `WebClient` | `defaultCookie`, `cookies(...)`, connector | No standard shared jar owned directly by `WebClient` | Manual or connector implementation |

**Do not confuse a singleton HTTP client with a session cookie jar safe for all users.** Multiple calls can share a TCP/TLS connection pool, yet must not share HTTP session state when identities differ.

### 4.1. Three distinct responsibilities

1. **Acceptance:** Should a cookie in the response be saved? Policy evaluates origin, domain, size, expiry, and risks.
2. **Storage:** Where is the cookie kept, and does it have TTL, replace/delete, locking, and persistence?
3. **Selection:** Which cookies match the request target and get placed into `Cookie`?

Not every library splits these three responsibilities into three interfaces. For example, OkHttp's `CookieJar` combines policy + persistence, whereas Java's `CookieManager` separates `CookiePolicy` and `CookieStore`.

## 5. First decision: do you even need cookies?

Not every API requires session state.

### 5.1. Stateless APIs: prefer **not storing cookies**

For a JSON API using OAuth2 Bearer tokens, API keys, or mTLS without requiring session cookies, consider **disabling cookie management**. Benefits:

- Avoids automatically learning new cookies from arbitrary responses.
- Prevents session "stickiness" across separate calls.
- Reduces data that can leak through redirects or logs.
- Makes parallel requests and load balancing easier.
- Reduces cleanup, persistence, and debugging overhead.

If the upstream uses cookies for load balancing, CSRF, or session affinity, review the contract before disabling. Some APIs may use tokens **and** cookies for separate purposes.

### 5.2. Stateful APIs: the cookie jar is a business dependency

When the upstream requires logging in and maintaining a session:

~~~mermaid
flowchart TD
    A["Create dedicated cookie context for principal"] --> B["POST login"]
    B --> C["Receive matching Set-Cookie"]
    C --> D["Save to jar / manager"]
    D --> E["GET/POST with Cookie header from jar"]
    E --> F{"Session valid?"}
    F -- "Yes" --> G["Continue within bounded lifetime"]
    F -- "401/403/expired" --> H["Mark session invalid"]
    H --> I["Clear jar and re-auth per policy"]
    F -- "Logout" --> J["Revoke server-side + clear local jar"]
~~~

Never create a global `CookieJar` if one HTTP service represents hundreds of independent users. When switching identities, session cookies must be isolated or cleared in a controlled manner.

## 6. JDK HttpClient: attaching CookieManager properly

JDK HttpClient provides `HttpClient.Builder.cookieHandler(CookieHandler)`. `CookieManager` implements `CookieHandler` and uses a `CookieStore` to retain accepted cookies.

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import java.time.Duration;

CookieManager sessionCookies = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(sessionCookies)
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

Passing `null` as the store argument creates the **default in-memory CookieStore**. `ACCEPT_ORIGINAL_SERVER` is a policy accepting cookies belonging to the original server; do not treat it as an SSRF sandbox or tenant control. Attach CookieManager on the builder rather than changing the global default.

### 6.1. Sending login and subsequent requests

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

URI loginUri = URI.create(
        "https://portal.partner.example/session/login");

HttpRequest login = HttpRequest.newBuilder(loginUri)
        .timeout(Duration.ofSeconds(8))
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                "{\"account\":\"demo\",\"password\":\"fake-password\"}"))
        .build();

HttpResponse<String> first = client.send(
        login, HttpResponse.BodyHandlers.ofString());

if (first.statusCode() != 200) {
    throw new IllegalStateException("Login rejected");
}

// Subsequent request on the same client uses the attached CookieManager.
HttpRequest next = HttpRequest.newBuilder(
        URI.create("https://portal.partner.example/v1/reports"))
        .timeout(Duration.ofSeconds(8))
        .GET()
        .build();

HttpResponse<String> second = client.send(
        next, HttpResponse.BodyHandlers.ofString());
~~~

Conditions: the upstream must actually return a `Set-Cookie` accepted by CookieManager; the next request must match the scope, the cookie must be unexpired, and the transport must not switch to a different origin. **A cookie is not guaranteed to be sent merely because both requests use the same HttpClient**: CookieManager policies and attributes decide.

### 6.2. What if it is not configured?

~~~java
HttpClient noCookies = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

// No CookieHandler attached to builder.
assert noCookies.cookieHandler().isEmpty();
~~~

For JDK HttpClient, when no cookie handler is attached, `cookieHandler()` returns `Optional.empty()`. There is no invisible manager capturing `Set-Cookie` and automatically replaying cookies. The caller can still attach a `Cookie` header manually, though that is a separate responsibility that may bypass matching policies.

### 6.3. Why not call CookieHandler.setDefault JVM-wide?

~~~java
// Not recommended in applications with multiple integration clients:
CookieHandler.setDefault(new CookieManager());
~~~

`CookieHandler.setDefault` sets a global handler for certain URLConnection handlers; it is **not** the way to give each JDK HttpClient its own session. Mutating JVM-wide state can affect other code and parallel tests. Attach managers via the builder so cookie storage scope remains explicit.

## 7. CookieStore in JDK: querying, deleting, and lifecycle

`java.net.CookieStore` is an interface with operations such as `add`, `get`, `getCookies`, `getURIs`, `remove`, and `removeAll`.

~~~java
import java.net.CookieStore;
import java.net.HttpCookie;
import java.net.URI;

CookieStore store = sessionCookies.getCookieStore();

for (HttpCookie cookie : store.getCookies()) {
    // Only use safe metadata; never print cookie.getValue().
    System.out.println(
            "cookieName=" + cookie.getName()
                    + ", secure=" + cookie.getSecure()
                    + ", expired=" + cookie.hasExpired());
}

boolean cleared = store.removeAll(); // Logout / local session reset.
~~~

**Operational note:** `getCookies()` returns the cookies in the store; do not print the entire `HttpCookie` object or raw header for debugging, because `toString()` may include sensitive names and values.

### 7.1. CookieStore is not a CredentialStore

CookieStore holds cookies rather than semantically storing usernames/passwords or OAuth tokens. Because a session cookie can act as a bearer credential, persistence must satisfy secret storage requirements: encryption at rest, ACLs, TTL, auditing, revocation, and cleanup.

### 7.2. Does an in-memory store survive restarts?

The JDK default CookieStore in `CookieManager(null, ...)` is in-memory and generally lives only as long as the manager/JVM. It is not automatically saved to a database or disk. If business needs require keeping sessions across process restarts, you must design a persistent CookieStore or re-login. Persistent session cookies raise credential exposure risks and require clear policies.

### 7.3. Never call removeAll on a jar shared by other users

If a shared manager holds cookies for both user A and B, calling `removeAll()` when A logs out will destroy B's session. This indicates the architecture has not isolated state properly. Better yet, manage jars per principal/session or maintain mappings with clear ownership; a principal may only clear its own store.

## 8. JDK CookiePolicy: do not use ACCEPT_ALL to "fix" errors

Three standard policies are provided:

| Policy | Purpose | Suitable for |
| --- | --- | --- |
| `CookiePolicy.ACCEPT_ALL` | Accepts all cookies passing internal processing | Controlled labs; generally unsuitable for production |
| `CookiePolicy.ACCEPT_NONE` | Rejects cookies from responses | Stateless integrations |
| `CookiePolicy.ACCEPT_ORIGINAL_SERVER` | Accepts only cookies belonging to the original server per JDK policy | Session integrations needing origin checks |

Explicit stateless example:

~~~java
CookieManager rejectCookies = new CookieManager(
        null, CookiePolicy.ACCEPT_NONE);

HttpClient clientWithoutAutoCookies =
        HttpClient.newBuilder()
                .cookieHandler(rejectCookies)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
~~~

If no handler is needed, you can simply **omit** CookieManager. Configuring `ACCEPT_NONE` is useful to explicitly declare policy at the JDK layer, though it **does not prevent** other code from manually adding raw `Cookie` headers.

### 8.1. Custom policy

You can define a `CookiePolicy` accepting cookies only from a single origin:

~~~java
import java.net.CookiePolicy;
import java.net.HttpCookie;
import java.net.URI;

CookiePolicy vendorOnly = (URI uri, HttpCookie cookie) ->
        "https".equalsIgnoreCase(uri.getScheme())
        && "portal.partner.example".equalsIgnoreCase(uri.getHost());

CookieManager manager = new CookieManager(null, vendorOnly);
~~~

This is merely an example of an **acceptance callback**. It does not replace checking cookie Domain/Path, request origin allowlists, TLS validation, redirect policies, or egress policies. CookiePolicy checks when **saving**, whereas **sending** safety still depends on CookieManager and the actual target.

### 8.2. Remaining risks

- An accepted cookie with overly broad Domain/Path may apply to unintended requests.
- Another client might share the same manager instance and view the same session.
- `ACCEPT_ORIGINAL_SERVER` has no awareness of application multi-tenant isolation rules.
- No single switch makes Java CookieManager enforce browser SameSite, Partitioned, or CSRF policies automatically.

## 9. JDK CookieStore: adding cookies manually for tests, not hand-crafting Cookie headers

In unit tests, you can instantiate `HttpCookie` and add it to the store:

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.HttpCookie;
import java.net.URI;

CookieManager manager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

URI origin = URI.create(
        "https://portal.partner.example/session");

HttpCookie fake = new HttpCookie(
        "SESSION_ID", "fake-cookie-for-test");
fake.setPath("/");
fake.setSecure(true);
fake.setHttpOnly(true);
fake.setMaxAge(300); // Seconds.

manager.getCookieStore().add(origin, fake);

// CookieManager should select cookies for the matching URI;
// never build headers with String concatenation.
~~~

The example above **only illustrates the CookieStore API**. A manually added cookie without a Domain has different semantics from one parsed from a response; thorough tests should emit `Set-Cookie` from a real HTTP test server and let `CookieManager.put` perform acceptance.

### 9.1. Why not copy raw Set-Cookie into Cookie?

Wrong:

~~~java
// Wrong: Request Cookie must not contain Path/Secure/HttpOnly,
// and must be filtered by target + expiry.
request.header("Cookie",
        response.headers()
                .firstValue("Set-Cookie")
                .orElse(""));
~~~

The `Cookie` request header must not carry the entire raw `Set-Cookie` string; moreover, raw values may spill across out-of-scope paths/hosts or contain sensitive attributes. Use a protocol-compliant cookie parser/store/library.

### 9.2. Duplicate cookie names can coexist

One `SID` cookie at `Path=/` and another `SID` cookie at `Path=/admin` can coexist with different paths; a request may include multiple cookies with the same name in an implementation-defined order. Do not use a `Map<String,String>` keyed solely by name as a shared store if you want full semantics. Deletion/replacement operations must check full cookie identity, typically name, domain, and path.

### 9.3. Deleting cookies properly

A server may revoke by sending:

~~~http
Set-Cookie: SESSION_ID=; Path=/; Max-Age=0; Secure; HttpOnly
~~~

However, the deletion path/domain must match the old cookie; if the server deletes with a different Path, another session cookie may survive. The client should also clear the local jar upon logout/re-auth/session revocation according to the defined lifecycle.

## 10. Apache HttpClient 5: CookieStore in the classic client

Apache HttpClient 5 has the interface `org.apache.hc.client5.http.cookie.CookieStore` and implementation `BasicCookieStore`. This is **not** JDK's `java.net.CookieStore` interface, despite sharing the name.

Typical imports:

~~~java
import org.apache.hc.client5.http.cookie.CookieStore;
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.classic.methods.HttpGet;
~~~

### 10.1. Default store attached to a client

~~~java
CookieStore cookies = new BasicCookieStore();

try (CloseableHttpClient client = HttpClients.custom()
        .setDefaultCookieStore(cookies)
        .disableRedirectHandling()
        .build()) {

    HttpGet request = new HttpGet(
            "https://portal.partner.example/v1/reports");

    Integer status = client.execute(
            request,
            response -> {
                // Response handler must consume/close entity
                // per the HttpClient version's API.
                return response.getCode();
            });
}
~~~

Note: with a response handler, Apache classic client manages the response lifecycle under the execution contract; if you need to read the entity, read it **inside the handler**. Never return the raw response for arbitrary use after the handler exits.

`setDefaultCookieStore` uses that store whenever the context does not provide its own store. If this client represents a single upstream service account, that can be a good fit. **Never share a single default store across multiple users or tenants.**

### 10.2. Disabling cookie management for stateless APIs

~~~java
CloseableHttpClient stateless = HttpClients.custom()
        .disableCookieManagement()
        .disableRedirectHandling()
        .build();
~~~

`disableCookieManagement()` turns off automatic cookie handling in the Apache HTTP execution chain. It does not stop application code from deliberately adding raw `Cookie` headers; code review policies must forbid doing so when out of contract.

### 10.3. Cookie specs/policies by version

Apache HC5 offers `StandardCookieSpec` and `RequestConfig` to configure cookie specs depending on version. Do not assume Apache HttpClient 4.x constants are compatible with HC5. For unusual provider cookies, check the spec/docs for your exact dependency version, test thoroughly, and avoid relaxing policies globally just to accept a response.

## 11. Apache HttpClientContext: separating CookieStore by logical session

An application can reuse **one HTTP transport** while selecting different cookie stores for each authenticated principal.

~~~java
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.cookie.CookieStore;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.protocol.HttpClientContext;

CookieStore sessionA = new BasicCookieStore();
CookieStore sessionB = new BasicCookieStore();

try (CloseableHttpClient client = HttpClients.custom()
        .disableRedirectHandling()
        .build()) {

    HttpClientContext ctxA = HttpClientContext.create();
    ctxA.setCookieStore(sessionA);

    HttpClientContext ctxB = HttpClientContext.create();
    ctxB.setCookieStore(sessionB);

    // For sequential requests, ctxA represents session A,
    // and ctxB represents session B.
    int aStatus = client.execute(
            new HttpGet(
                    "https://portal.partner.example/v1/overview"),
            ctxA,
            response -> response.getCode());

    int bStatus = client.execute(
            new HttpGet(
                    "https://portal.partner.example/v1/overview"),
            ctxB,
            response -> response.getCode());
}
~~~

Requests must actually log in / receive `Set-Cookie` before cookies appear in the store; the snippet above only demonstrates **context scoping**.

**Important for concurrency:** `HttpClientContext` holds mutable execution attributes and must not share the same context instance across concurrent exchanges. Create a **new context per exchange** and attach the session's `CookieStore` when running concurrent requests. `BasicCookieStore` has a thread-safe contract, yet login/logout/session refresh flows can still race and require per-principal coordination.

### 11.1. A session store is not a connection pool

- TCP/TLS connections can be reused if route, security settings, and pooling policies match.
- Cookies are chosen based on HTTP request context, not connection identity.
- Two users must never share cookie state, even when sharing a transport/pool.
- With differing mTLS principals/proxy policies, consider separating transports/connection pools as well.
- If the transport or auth scheme cache holds separate state, evaluate it carefully before sharing across identities.

### 11.2. Designing a provider per principal

~~~java
interface SessionStoreProvider {
    CookieStore forAuthorizedPrincipal(PrincipalId principal);
    void invalidate(PrincipalId principal);
}
~~~

`PrincipalId` is an object verified by the authentication/authorization layer, **not** a user/tenant string claimed by the caller. The store provider requires concurrency controls, TTL/eviction, quotas, and cleanup on logout. In multi-node apps, each instance may need to re-login or use a shared backend store, depending on the contract and secrets policy.

## 12. OkHttp: CookieJar owns policy and persistence

OkHttp defines the `okhttp3.CookieJar` interface:

~~~java
public interface CookieJar {
    void saveFromResponse(
            HttpUrl url, List<Cookie> cookies);

    List<Cookie> loadForRequest(HttpUrl url);
}
~~~

- `saveFromResponse` is invoked when OkHttp receives cookies from a response and lets the implementation decide what to store.
- `loadForRequest` returns unexpired cookies matching the request URL.
- OkHttp uses `Cookie.matches(HttpUrl)` to check domain, path, and secure scheme per the API.
- `CookieJar.NO_COOKIES` neither accepts nor stores cookies.

By default, OkHttp does not include a persistent browser-like cookie jar. Without configuring another jar, cookies are not stored automatically. Do not confuse OkHttp `Cache` (disk HTTP response cache) with `CookieJar`.

### 12.1. Disabling cookies explicitly

~~~java
import okhttp3.CookieJar;
import okhttp3.OkHttpClient;

OkHttpClient stateless = new OkHttpClient.Builder()
        .cookieJar(CookieJar.NO_COOKIES)
        .followRedirects(false)
        .build();
~~~

### 12.2. Attaching a jar for a dedicated session

~~~java
CookieJar sessionJar = new SessionMemoryCookieJar();

OkHttpClient sessionClient = new OkHttpClient.Builder()
        .cookieJar(sessionJar)
        .followRedirects(false)
        .build();
~~~

Do not create a jar per HTTP request if you need to maintain a session; keep the same jar across login and subsequent calls **for the same principal**. Never use an application-wide singleton jar when requests represent multiple tenants.

## 13. OkHttp: in-memory CookieJar example with expiry and matching checks

A minimal implementation must store cookies and replace older cookies sharing the same identity. Use OkHttp's `Cookie.matches(url)` rather than hand-writing hostname substring matching.

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import okhttp3.Cookie;
import okhttp3.CookieJar;
import okhttp3.HttpUrl;

public final class SessionMemoryCookieJar
        implements CookieJar {

    private final List<Cookie> stored =
            new ArrayList<>();

    @Override
    public synchronized void saveFromResponse(
            HttpUrl url,
            List<Cookie> incoming) {

        long now = System.currentTimeMillis();
        stored.removeIf(c -> c.expiresAt() <= now);

        for (Cookie cookie : incoming) {
            // Replace previous entry by name, domain, path.
            stored.removeIf(old ->
                    old.name().equals(cookie.name())
                    && old.domain().equals(cookie.domain())
                    && old.path().equals(cookie.path()));

            if (cookie.expiresAt() > now) {
                stored.add(cookie);
            }
        }
    }

    @Override
    public synchronized List<Cookie> loadForRequest(
            HttpUrl url) {

        long now = System.currentTimeMillis();
        stored.removeIf(c -> c.expiresAt() <= now);

        List<Cookie> result = new ArrayList<>();
        for (Cookie cookie : stored) {
            if (cookie.matches(url)) {
                result.add(cookie);
            }
        }
        return List.copyOf(result);
    }

    public synchronized void clear() {
        stored.clear();
    }
}
~~~

### 13.1. Why is this only a learning example?

- Uses `synchronized` to protect the mutable list against concurrent requests.
- Filters out expired entries before selecting cookies.
- Relies on OkHttp's `Cookie.matches(url)` for domain/path/secure matching.
- Never writes values to logs.
- Provides a `clear` method for logout/session reset.

Yet it is **not yet a complete production cookie store**:

1. Lacks cookie count limits, cookie size caps, per-domain quotas, and eviction policies.
2. Lacks persistence/whole-session TTL lifecycle and automatic re-authentication.
3. Does not filter by an upstream/tenant allowlist in `saveFromResponse`, beyond OkHttp's parser/policy.
4. Does not simulate browser SameSite/Partitioned rules.
5. Does not protect cookie state from another caller if the same jar is improperly shared.
6. Does not implement tracing/auditing/credential rotation.
7. A production implementation must verify host/domain changes, duplicate cookies, and proxy/redirect behavior for your exact dependency version.

With tens of thousands of cookies or high throughput, use a more structured collection/expiration strategy, while avoiding inventing an untested browser cookie spec.

### 13.2. Never use a Map keyed only by cookie name

Two cookies with the same name but different Domain/Path are still two distinct scoped cookies. A `Map<String, Cookie>` keyed by `name` will drop one cookie or return the wrong path. Identity in the example uses `name+domain+path`, while matching relies on the library API.

### 13.3. Logout

~~~java
// After sending logout/revoke to the server per contract:
sessionJar.clear();
~~~

Clearing the jar only deletes local state. If a session token has been compromised, **server-side revocation** is still required when supported by the upstream; clearing locally does not invalidate copies of the token held elsewhere.

## 14. Spring RestClient: cookie behavior comes from the request factory

`RestClient` is a Spring facade. It provides request builders and message conversion, while networking/cookie handling is performed by `ClientHttpRequestFactory`. Therefore, **there is no universal answer that "RestClient always stores cookies by default" across all transports**.

Example using JDK HttpClient with an explicit CookieManager:

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CookieManager cookies = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient jdk = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient partner = RestClient.builder()
        .baseUrl("https://portal.partner.example")
        .requestFactory(
                new JdkClientHttpRequestFactory(jdk))
        .build();
~~~

This is a session client dedicated to **one principal/identity**. Log in via `partner.post().uri("/session/login")...`, and subsequent requests through the same RestClient will use JDK transport's cookie handling if the upstream `Set-Cookie` is accepted.

### 14.1. RestClient with Apache HC5

You can build an Apache `CloseableHttpClient` with `setDefaultCookieStore(store)` or `disableCookieManagement()`, and pass it to `HttpComponentsClientHttpRequestFactory`. When Spring Boot auto-selects a request factory, classpath dependencies or Boot properties may change the transport. Always verify the **actual factory in production** rather than guessing from the RestClient API.

~~~java
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;

var store = new BasicCookieStore();
var apache = HttpClients.custom()
        .setDefaultCookieStore(store)
        .disableRedirectHandling()
        .build();

RestClient client = RestClient.builder()
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .baseUrl("https://portal.partner.example")
        .build();
~~~

The application layer is responsible for managing `apache`'s lifecycle alongside RestClient rather than closing the transport after every request. Never share `store` across multiple principals.

### 14.2. Do not treat `baseUrl` as an origin security boundary

An absolute URI passed in a method call can bypass the base URL. If a client carries session cookies, expose only internal APIs accepting resource IDs or defined routes, validate origins, and disable or tightly constrain redirects. Cookie matchers filter by domain, but are not SSRF defenses.

### 14.3. Spring Boot version-specific settings

Newer Spring Boot versions provide unified configuration properties for HTTP client cookie handling, but property names/semantics may differ from Boot 3.x. **Do not copy a property from Boot 4 docs into a Boot 3 app and assume cookies are disabled.** Use an explicit request factory/connector, or consult the reference for your **exact Boot minor version** and run integration tests.

## 15. Spring WebClient: defaultCookie is not a cookie jar

WebClient provides:

~~~java
WebClient client = WebClient.builder()
        .baseUrl("https://portal.partner.example")
        .defaultCookie("locale", "vi")
        .build();
~~~

`defaultCookie` adds a **fixed configured value** to requests if the request does not already have a cookie with that name; it does not mean WebClient reads `Set-Cookie` from responses and updates `defaultCookie`.

Per-request cookies:

~~~java
Mono<String> response = client.get()
        .uri("/v1/profile")
        .cookie("theme", "dark")
        .retrieve()
        .bodyToMono(String.class);
~~~

Reading cookies returned by upstream via `ClientResponse.cookies()`:

~~~java
Mono<String> body = client.get()
        .uri("/session/status")
        .exchangeToMono(res -> {
            var cookies = res.cookies();
            // If needed, pass to a validated session management layer.
            // Never log raw ResponseCookie values.
            return res.bodyToMono(String.class);
        });
~~~

### 15.1. Does WebClient maintain session cookies automatically?

**Do not assume so.** WebClient does not define a common `CookieJar` that automatically saves and replays across every connector. With common default Reactor Netty setups, no browser-like persistent cookie jar is automatically created merely by calling `WebClient.builder()`.

To store cookies automatically, you have two options:

- Choose a connector/HTTP client that supports a cookie handler/store and configure it explicitly for your version.
- Build an identity-scoped session management layer with a tested cookie parser/matcher, explicitly attaching valid cookies to each request.

Never serialize `ResponseCookie.toString()` and stuff it into the request `Cookie` header. Request cookies must only contain matching name/value pairs; scope/expiry/security filters are required.

### 15.2. WebClient with JDK ClientHttpConnector

With Spring Framework's `JdkClientHttpConnector`, you can plug in a JDK HttpClient configured with a CookieManager:

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import org.springframework.http.client.reactive.JdkClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

CookieManager manager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient jdk = HttpClient.newBuilder()
        .cookieHandler(manager)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

WebClient webClient = WebClient.builder()
        .baseUrl("https://portal.partner.example")
        .clientConnector(
                new JdkClientHttpConnector(jdk))
        .build();
~~~

With that connector, cookie handling is delegated to JDK HttpClient. Test against your exact Spring/JDK versions and understand lifecycle/cancellation/redirects. If the application primarily uses Reactor Netty for non-blocking characteristics and Reactor integrations, switching connectors carries trade-offs.

### 15.3. Reactive concurrency and identity

Never use a singleton `WebClient.defaultCookie("SESSION_ID", keyAtStartup)` to store login cookies for multiple people. That value is static and may be sent on the wrong account. If a reactive service acts on behalf of multiple users, create session state per authorized principal and select cookies per subscription/operation; avoid `ThreadLocal` because a Reactor chain can hop threads.

## 16. Redirects, cookies, and origin isolation

An HTTP response may return:

~~~http
HTTP/1.1 302 Found
Location: https://other.example/path
Set-Cookie: SID=example; Path=/; Secure; HttpOnly
~~~

When automatic redirects are enabled, verify these behaviors:

1. Does the transport save `Set-Cookie` from the 302 response before following?
2. Are cookies attached matching the redirect target's scheme/host/path?
3. Are manually attached raw `Cookie` or Authorization headers mistakenly forwarded to the wrong origin?
4. Does the redirect change method/body (301/302/303/307/308)?
5. Is the redirect target host allowlisted and controlled by DNS/IP policies?
6. Is a user/session store used for a target in a different trust boundary?

For integrations carrying auth cookies, **prefer disabling auto-follow redirects**. If the contract requires redirects, handle each hop with an origin allowlist and cookie matching on the new hop. You may withhold Cookies from another target even if the Domain attribute appears to allow it, if app policy is stricter.

### 16.1. Cookie matching does not prevent SSRF

An attacker-controlled URL can trigger a request to an internal network even without a Cookie header. CookieJar only decides which state is sent; it does not authorize socket dialing. You need separate scheme/host/port, DNS-to-connect/egress, and redirect policy validation.

### 16.2. Avoid copying inbound Cookie to outbound

Wrong:

~~~java
// Never forward all browser/user cookies to another system!
outbound.headers(h ->
        h.set("Cookie", inbound.getHeader("Cookie")));
~~~

Inbound cookies belong to a different browser/webapp origin. Never pass them to a partner API unless a properly designed, authorized, and scoped delegation protocol exists.

## 17. Cookies, Bearer tokens, API keys, and session fixation

An HTTP client may concurrently send Bearer tokens, API keys, mTLS certificates, and cookies. These credentials have **different origins and scopes**.

| Form | What to protect |
| --- | --- |
| Session cookie | Jar isolation, expiry, CSRF/session fixation, revocation |
| Bearer token | Audience/scope, expiry, rotation, log redaction |
| API key | Header scope, secret store, per-upstream configuration |
| mTLS | Certificate/private key and transport identity |
| HMAC signing | Shared secret, canonical bytes, timestamp/nonce |
| Proxy credentials | Never forward to origin servers |

### 17.1. Session fixation and cookie injection

If an upstream fails to issue a new session ID after login or accepts overly broad cookies from an untrusted subdomain, session fixation/cookie tossing can occur. A client cannot fix this server bug alone, but it can:

- Reject cookies from unauthorized origins.
- Separate cookie jars per partner and per principal.
- Require session ID rotation after authentication per contract.
- Never pre-send a session cookie taken from user input.
- Verify the session belongs to the right principal after login.
- Logout/revoke and clear the local store when identity changes.

### 17.2. Never "try out" different cookies to bypass 401/403

401/403 may result from expired sessions, missing scopes, CSRF tokens, locked accounts, or upstream misconfigurations. Never retry endlessly and never use another tenant's cookie to "work around" an error. If a session is confirmed expired, use a single-flight, budgeted re-login without repeating non-idempotent side effects.

## 18. Cookie store vs. HTTP response cache

This is a vital distinction in the **Cookies and Caching** chapter: a cookie jar stores **state to attach to outgoing requests**, whereas an HTTP response cache stores **received representations** and metadata for reuse.

| Criterion | Cookie store | HTTP response cache |
| --- | --- | --- |
| Stored data | Cookie name/value, domain/path/expiry | Response status, headers/body, and cache metadata |
| Input | Response `Set-Cookie` | Cacheable HTTP responses |
| Usage | Generates request `Cookie` when scope matches | Returns cached representation or revalidates |
| Lifetime | Cookie `Max-Age` and `Expires` | `Cache-Control`, freshness, validators |
| Isolation | By origin and logical session/tenant | By request cache key, `Vary`, and private/shared rules |
| Risk | Session ID sent to wrong host/user | User A's content served to user B |

### 18.1. OkHttp's CookieJar is not OkHttp Cache

~~~java
OkHttpClient client = new OkHttpClient.Builder()
        .cookieJar(sessionCookieJar)
        // .cache(new Cache(directory, maxBytes)) is a separate feature.
        .build();
~~~

A working cookie jar does not create a disk cache, and enabling disk cache does not automatically create cookie sessions. JDK HttpClient `CookieManager` also does not add a general-purpose HTTP response cache. Apache HttpClient 5 has caching capabilities separate from `BasicCookieStore`. RestClient/WebClient inherit behavior from the transport, proxies, and caching layers configured by the application.

### 18.2. Warning on caching personalized responses

~~~http
GET /v1/profile HTTP/1.1
Host: portal.partner.example
Cookie: SID=fake-A
~~~

If a response containing A's data is served by a shared cache to B, that is an information leak even when A/B's cookie jars are isolated. For session-sensitive endpoints, require appropriate cache directives from the upstream, such as:

~~~http
Cache-Control: private, no-store
~~~

`Vary: Cookie` helps caches distinguish variants by the Cookie header, yet **does not replace access control** and is insufficient if a shared cache has a wrong key, bad policy, or highly sensitive content. Never assume a response with `Set-Cookie` is automatically uncacheable in all scenarios: evaluate actual HTTP caching semantics.

### 18.3. ETag and Last-Modified are not cookies

`ETag` and `If-None-Match` validate representations, whereas `Set-Cookie` and `Cookie` maintain HTTP state. A server may return both, but never treat an ETag as a session identifier or treat `304 Not Modified` as a login event.

## 19. Session lifecycle: login, refresh, logout, revoke

~~~mermaid
stateDiagram-v2
    [*] --> UNAUTHENTICATED
    UNAUTHENTICATED --> LOGGING_IN: Start login
    LOGGING_IN --> ACTIVE: Set-Cookie accepted + verified
    LOGGING_IN --> FAILED: Login rejected
    ACTIVE --> ACTIVE: Subsequent valid requests
    ACTIVE --> EXPIRED: Cookie expired / session invalid
    ACTIVE --> LOGGING_OUT: Logout requested
    EXPIRED --> LOGGING_IN: Re-auth within budget
    LOGGING_OUT --> CLOSED: Server revoke + local clear
    FAILED --> UNAUTHENTICATED: Policy-controlled retry
    CLOSED --> [*]
~~~

CookieStore does not automatically know if the server revoked a session. It only holds received cookies and deletes them on expiry or caller calls. A proper re-login/logout flow must tie into business state.

| Event | Local jar/store | Next behavior |
| --- | --- | --- |
| Login succeeded | Store valid cookie | Available for requests of the same principal |
| Upstream refreshes cookie | Update by cookie identity | New requests use new state |
| Cookie expired | Do not select expired cookie | Re-auth if permitted |
| HTTP 401 due to expired session | Invalidate state for that principal | Bounded single-flight re-auth |
| HTTP 403 due to missing scope | Do not automatically treat as expired | Report authz error |
| Logout | Clear store for that principal | Revoke server-side if supported |
| Credential compromised | Local clear is insufficient | Server revoke/rotate, investigate |
| Process restart | In-memory jar lost | Re-login or secure restore |
| Tenant changes account | Do not reuse old jar | Create matching context/store |

### 19.1. When multiple concurrent requests hit login

If 20 requests simultaneously receive 401 and all independently log in, the upstream may issue 20 session cookies, each overwriting the last. Use **single-flight refresh per principal** or a synchronized state machine. If the upstream permits only one concurrent session per account, explicit coordination is essential.

### 19.2. A new cookie does not make retrying POST safe

A POST already processed by the server whose response was lost has an **UNKNOWN** remote outcome. Re-logging in and immediately retrying with a new session cookie can still duplicate actions/transactions. Retries must depend on idempotency, reconciliation, deadlines, and the nature of the HTTP method.

## 20. Concurrency, memory bounds, and jar persistence

CookieStore/CookieJar is mutable state, so issues can arise:

- Concurrent request A selects a cookie right as B receives an updating Set-Cookie.
- Logout occurs while a request is mid-flight sending a body.
- A late-arriving response overwrites a newer login's cookie.
- Multiple sessions share a singleton `currentCookie` field.
- Store grows unbounded when upstream sets a new cookie on every response.
- Cookies persist across restarts even after server session policy changes.

### 20.1. Separating thread safety from session correctness

| Layer | What to verify |
| --- | --- |
| Apache HC5 `BasicCookieStore` | Documented thread-safe; still unaware of business identity |
| Custom `CookieJar` | Synchronization, replacement, expiry, and matching |
| `HttpClientContext` | Never reuse one mutable execution context for concurrent calls |
| Session registry | Principal -> store, TTL/eviction/access checks |
| Login refresh | Locking/single-flight to avoid concurrent login storms |
| Logout | Invalidate right principal and handle in-flight calls |
| Persistent store | Atomic updates, encryption, permissions, and backup policy |

### 20.2. Resource budgets

Do not accept unlimited cookies/bytes simply because an upstream returned them. Enforce explicit bounds:

1. Max cookies per session/origin; max name/value/header lengths.
2. Session TTL and idle expiry.
3. Expired-cookie cleanup and per-principal eviction.
4. Active session quotas per tenant.
5. Do not blindly persist every `Set-Cookie` from errors/redirects.
6. Prevent `Cookie` request headers from growing large enough to trigger 431 or gateway rejections.
7. Metrics must use only metadata and low-cardinality labels.

### 20.3. Persistent cookies are secrets at rest

If sessions must survive restarts, enforce encryption at rest, ACLs, encryption key rotation, auditing, and cross-replica revocation. Avoid serializing raw cookies into config snapshots, crash dumps, tickets, or logs. For service-to-service APIs, re-logging in after a restart is usually simpler and safer than unnecessarily persisting a bearer session ID.

## 21. Edge cases for Domain, Path, expiry, and redirects

### 21.1. Host-only and Domain

A cookie received from `api.partner.example` without Domain is host-only and will not automatically go to sibling host `files.partner.example`. A cookie with `Domain=partner.example` may apply to subdomains if accepted. Applications can enforce a **stricter origin allowlist** than default matching to curb cookie injection or session leaks.

### 21.2. Path is not arbitrary startsWith

A cookie with `Path=/reports` matches `/reports/17` but does not match `/reports-old`. Never replace the library's matching algorithm with a naive string prefix check.

### 21.3. Case, IDN, and IPv6

DNS hostnames are case-insensitive; cookie values are typically case-sensitive. When dealing with IDN/punycode, IPv6 literals, trailing dots, or differing hostname normalization, test the actual parser/transport. Never blindly lowercase cookie values or trust raw hostname substrings.

### 21.4. Expires and Max-Age

`Max-Age=0` typically deletes a cookie. A cookie without `Max-Age/Expires` is a session cookie under modern semantics, though native jars may keep it until process exit. When both Max-Age and Expires are present, browsers prefer Max-Age; **JDK/Apache/OkHttp parsers vary by version**, so test against your exact dependencies/upstreams. Never manipulate system clocks in production to "fix" expiry.

### 21.5. Redirects and Secure

When downgrading from HTTPS to HTTP, `Secure` cookies must not be sent. However, if an application copies raw `Cookie` headers manually, it may bypass matching. Disable auto-redirects when upstreams carry session credentials, or validate every hop, host, and scheme and avoid forwarding out-of-scope cookies.

## 22. Error classification and cookie retry policy

| Situation | Category | Action |
| --- | --- | --- |
| HTTP 401 | AUTHENTICATION | Verify invalid session per contract; bounded re-auth |
| HTTP 403 | AUTHORIZATION / CSRF | Do not retry endlessly; check permissions/tokens |
| HTTP 302 to login page | Possible SESSION_EXPIRED | Do not auto-follow outside allowlist |
| HTTP 429 | RATE_LIMIT | Retry-After, quotas, and deadlines |
| HTTP 503 | UPSTREAM_ERROR | Bounded backoff retries |
| DNS/TCP/TLS error | TRANSPORT | No HTTP status received; do not misclassify as fake 401 |
| POST timeout after body | UNKNOWN_REMOTE_OUTCOME | Idempotency/reconciliation |
| Set-Cookie deleting cookie | SESSION_UPDATE | Update right jar even on error responses |
| Cookie expired on client | LOCAL_SESSION_EXPIRED | Re-login per policy |
| User logged out | CANCEL/LOGOUT | Clear jar; do not retry with old credentials |

The cookie store may be updated between attempts. If the transport retries underneath while the application runs a separate re-auth workflow, track which attempt used which cookie; one logical operation can emit multiple network exchanges. Log **non-secret** session versions/states for diagnostics without logging values.

## 23. JDK CookieManager/CookieStore unit tests

A test can simulate `Set-Cookie` and query which cookies the manager selects for a URI. Use synthetic cookies, never real sessions.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class JdkCookieManagerTest {
    @Test
    void storesAndSelectsCookie() throws Exception {
        CookieManager manager = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        URI login = URI.create(
                "https://portal.partner.example/session/login");

        manager.put(login, Map.of(
                "Set-Cookie",
                List.of("SID=fake; Path=/; Secure; HttpOnly")));

        assertTrue(manager.getCookieStore()
                .getCookies().stream()
                .anyMatch(c -> "SID".equals(c.getName())));

        var requestCookies = manager.get(
                URI.create(
                        "https://portal.partner.example/reports"),
                Map.of());

        assertTrue(requestCookies.values().stream()
                .flatMap(List::stream)
                .anyMatch(v -> v.contains("SID=fake")));
    }

    @Test
    void acceptNoneRejectsSetCookie() throws Exception {
        CookieManager manager = new CookieManager(
                null, CookiePolicy.ACCEPT_NONE);

        manager.put(
                URI.create("https://portal.partner.example/login"),
                Map.of("Set-Cookie",
                        List.of("SID=fake; Path=/; Secure")));

        assertTrue(manager.getCookieStore()
                .getCookies().isEmpty());
    }
}
~~~

Depending on JDK and cookie versions, header serialization may include differing quoting/version metadata; tests should prioritize semantics and verify with an HTTP test server rather than strictly asserting raw strings. Also test logout `removeAll()`, Secure cookies withheld over HTTP, host/path matching, and state isolation between two managers.

## 24. Testing OkHttp CookieJar and Apache CookieStore

### 24.1. OkHttp: checking Domain/Path/Secure with Cookie.matches

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import okhttp3.Cookie;
import okhttp3.HttpUrl;
import org.junit.jupiter.api.Test;

@Test
void cookieJarRespectsScope() {
    SessionMemoryCookieJar jar =
            new SessionMemoryCookieJar();

    HttpUrl origin = HttpUrl.get(
            "https://portal.partner.example/login");

    Cookie cookie = Cookie.parse(origin,
            "SID=fake; Path=/reports; Secure; HttpOnly");
    assertNotNull(cookie);

    jar.saveFromResponse(origin, List.of(cookie));

    assertEquals(1, jar.loadForRequest(HttpUrl.get(
            "https://portal.partner.example/reports/17")).size());

    assertTrue(jar.loadForRequest(HttpUrl.get(
            "https://portal.partner.example/other")).isEmpty());

    assertTrue(jar.loadForRequest(HttpUrl.get(
            "http://portal.partner.example/reports/17")).isEmpty());

    assertTrue(jar.loadForRequest(HttpUrl.get(
            "https://unrelated.example/reports/17")).isEmpty());

    jar.clear();
    assertTrue(jar.loadForRequest(origin).isEmpty());
}
~~~

This uses OkHttp's Java API in versions supporting `HttpUrl.get(String)` and `Cookie.parse(HttpUrl,String)`. Verify APIs for your dependency version, especially when migrating from OkHttp 4 to OkHttp 5/Kotlin. Add tests for Max-Age=0, same name on different paths, concurrent save/load, and exceeding cookie quotas.

### 24.2. Apache HC5: verifying context A/B separation

A reliable integration test:

1. Create `BasicCookieStore A` and `BasicCookieStore B`.
2. Create `HttpClientContext A/B`, attaching the matching store to each.
3. Share a single `CloseableHttpClient`/connection pool.
4. Login request A receives `Set-Cookie: SID=A` from the test server.
5. Login request B receives `Set-Cookie: SID=B` from the test server.
6. A calls `/whoami` sending SID=A; B sends SID=B.
7. Logging out A clears A; B still retains SID=B.
8. Run concurrent tests with a **dedicated context per exchange**, never sharing a mutable context object across threads.

### 24.3. Testing only the store API is insufficient

Testing `store.getCookies()` proves data entered the store; it does not prove the transport attaches request `Cookie` at the right moment or handles `Set-Cookie` on 302. Use a local HTTP server and real connectors to assert outbound request headers, especially if your project uses Spring request factories or proxies.

## 25. Anti-cookie-leakage integration test matrix

| Group | Case | Expected outcome |
| --- | --- | --- |
| JDK HttpClient | No CookieHandler attached | No auto-replay of cookies |
| JDK HttpClient | CookieManager + response Set-Cookie | Subsequent request in same session receives cookie |
| JDK | `CookiePolicy.ACCEPT_NONE` | Response cookies are not saved |
| JDK | `CookieStore.removeAll()` | New request no longer sends old session |
| Apache HC5 | `setDefaultCookieStore` | Stateful calls when permitted |
| Apache HC5 | `disableCookieManagement` | No auto cookies |
| Apache HC5 | Context A/B | SIDs are never swapped |
| OkHttp | `NO_COOKIES` | Set-Cookie not retained automatically |
| OkHttp | `SessionMemoryCookieJar` | Cookie matching respects URL |
| Spring RestClient | JDK request factory with manager | Cookie behavior matches underlying JDK |
| Spring RestClient | Apache request factory | Store behavior follows HC5 |
| Spring WebClient | `defaultCookie` | Configured cookie; not auto-updated from responses |
| Spring WebClient | JDK connector with handler | Cookie behavior matches JDK |
| Domain | Host-only cookie | Not sent to sibling hosts |
| Domain | Valid Domain cookie | Only sent to targets within policy |
| Path | `/reports` vs `/reports-old` | Does not match via incorrect substring |
| Secure | HTTPS -> HTTP | Secure cookie not sent |
| Expiry | Max-Age=0 or expired cookie | Expired cookies not sent |
| Duplicate name | Two cookies on different paths | Neither cookie lost due to name-keyed map |
| Redirect | 302 to another host | No cookie/Authorization leak |
| Redirect | 302 with Set-Cookie | Cookie handling follows contract |
| Concurrency | Login 2 accounts on shared transport | Separate stores/principals |
| Re-auth | 20 calls hitting 401 simultaneously | Single-flight; no login storm |
| Logout | Clear A without affecting B | Per-principal isolation |
| Storage | Thousands of large cookies | Store quota/eviction enforced |
| Logging | HTTP debug headers | Cookie/Set-Cookie redacted |
| Caching | Personalized responses A/B | Never serve A's response to B |
| Restart | Process restart | In-memory state cleared/re-login |
| Retry | POST timeout | Never blindly replay side effects |

### 25.1. Two HTTP servers for testing redirects

Spin up server A returning 302 Location to server B. Have A set a session cookie; verify that when auto-redirect is off, B receives no request. If following manually, validate origin/hop/cookie scope and ensure no wrongful Cookie/Authorization forwarding. Only use local test servers or controlled test environments.

### 25.2. Concurrency tests must not run sequentially

A singleton `currentSessionId` may pass sequential tests yet fail when A and B log in concurrently. Stress test with distinct fake credentials, synchronize with barriers to trigger races, and verify SID A/B never mix. Running requests over a shared connection pool is fine; HTTP session state must stay isolated.

## 26. Logging, metrics, and tracing without leaking session cookies

A safe structured event:

~~~json
{
  "event": "outbound_session_request",
  "dependency": "portal-partner",
  "operation": "listReports",
  "cookieHandling": "APACHE_COOKIE_STORE",
  "sessionState": "ACTIVE",
  "httpStatus": 200,
  "attempt": 1,
  "durationMillis": 83,
  "refreshTriggered": false
}
~~~

Contains no cookie values, raw Cookie/Set-Cookie, full request/response headers, or tokenized URI queries.

### 26.1. Headers to redact

~~~text
Cookie
Set-Cookie
Authorization
Proxy-Authorization
X-API-Key
X-Session-Token
~~~

Audit Feign FULL/HEADERS, Apache wire logs, OkHttp logging interceptors, Spring client filters, reverse proxies, APM/tracing, and test reports. Do not rely on default masking when debug logging is turned on in production.

### 26.2. Useful metrics

- `outbound_session_logins_total` by dependency/outcome.
- `outbound_session_expirations_total` by dependency.
- `outbound_session_refresh_attempts_total` by result/reason.
- `outbound_session_active` by dependency.
- `outbound_cookie_store_entries` by client class/trust boundary.
- `outbound_cookie_rejections_total` by policy reason.
- `outbound_auth_errors_total` by status/dependency.
- `outbound_redirect_blocks_total` by reason.

Never use raw cookie values, high-cardinality user IDs/tenant IDs, or raw session IDs as metric labels. If correlation is needed, generate an opaque internal trace ID with proper access/retention controls, never substrings/hashes of secrets as public identifiers.

## 27. Synthesis exercise: three upstreams, three cookie policies

An integration application calls:

- **Catalog:** stateless JSON API using Bearer tokens, no cookies needed.
- **Portal:** each tenant must log in and receive `SESSION_ID` via Set-Cookie.
- **Billing:** mTLS + API key; the server may emit cookies for browser UIs, which the integration does not need.

Design:

1. Catalog uses JDK HttpClient without CookieManager or Apache `disableCookieManagement()`.
2. Portal uses one cookie store per authorized tenant/principal.
3. Billing neither accepts/stores cookies nor sends Portal's Cookie headers.
4. Portal logs in via a fixed origin and stores cookies through the library handler, never copying raw Set-Cookie.
5. Both A and B can share a connection pool, while keeping session cookies isolated.
6. Test Domain/Path/Secure, 302 responses, Max-Age=0, and session expiry.
7. When A logs out, clear A and revoke server-side per contract; B remains unaffected.
8. When multiple calls receive 401, re-auth once per principal with a retry budget.
9. HTTP 403 due to missing permissions must not turn into an infinite login loop.
10. POST timeouts after sending the body require idempotency/reconciliation before retrying.
11. Portal response caching must never serve tenant A's data to tenant B.
12. Never use production credentials in unit/integration tests.
13. Cookie/Set-Cookie must be redacted across application, client, proxy, CI, and APM.
14. If persistent stores are needed, design encryption, TTL, auditing, and multi-replica revocation.
15. Write runbooks for "session expired," "cookie mismatch," "cookie leak," and "re-auth storm."

**Success criteria:** Correct cookies attached to the right requests/identities; stateless clients never unintentionally learn cookies; logout/expiry work properly; redirects and caching leak no data; session state is observable without exposing credentials.

## 28. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming JDK HttpClient always has a cookie jar | Sessions are not maintained | Attach `cookieHandler(manager)` when needed |
| Using JVM-wide `CookieHandler.setDefault` | State affects unrelated clients | Handler per HTTP client |
| Using `ACCEPT_ALL` when cookies are rejected | Broadens scope unnecessarily | Review origin, domain, policy |
| Using `ACCEPT_NONE` while manually adding Cookie | Policy bypassed in app code | No raw Cookies on stateless clients |
| Sharing CookieManager across tenants | Cross-user leakage | Per-principal store |
| Using one Apache default store for all users | Cookies get mixed | HttpClientContext/store per session |
| Reusing mutable HttpClientContext concurrently | Execution state races | Dedicated context per exchange |
| Confusing Apache CookieStore and `java.net.CookieStore` | Wrong imports/semantics | Use the right library type |
| Assuming OkHttp persists cookies automatically | Sessions lost unexpectedly | Owned CookieJar |
| Storing cookies in a Map keyed only by name | Loses domain/path/expiry | Full cookie identity |
| Thinking WebClient.defaultCookie is a session jar | Fails to learn Set-Cookie | Connector or dedicated session layer |
| Treating Spring baseUrl as a security allowlist | Absolute URIs/redirects hit wrong origin | Fixed API + origin policy |
| Copying raw Set-Cookie to Cookie | Malformed header/credential leak | Parser/store |
| Arbitrary auto-redirects | SSRF or cookies leaked to rogue hosts | Disable/validate per hop |
| Treating HttpOnly or SameSite as Java auth | Missing authorization/CSRF policies | Server-side security |
| Clearing local cookies without revoking | Leaked session stays valid | Server logout/revoke |
| Enabling unisolated shared HTTP cache | A's response served to B | No-store/private, cache rules |
| Logging Cookie/Set-Cookie | Session secrets exposed | Redact and use structured logging |
| No cookie quotas | Memory/DoS | Count/size/TTL/eviction |
| Retrying POST after timeout without checking | Duplicate side effects | Idempotency and reconciliation |

## 29. Pre-production checklist

1. Does the upstream truly require session cookies, or are stateless Bearer/mTLS/API keys sufficient?
2. Have you verified whether you are actually using JDK, Apache, OkHttp, or which Spring connector?
3. For JDK, is CookieManager attached to the right HttpClient with the right acceptance policy?
4. For Apache HC5, are stores/contexts scoped to the proper principal?
5. For OkHttp, does CookieJar implement expiry, matching, clear, quotas, and concurrency?
6. For WebClient, are you avoiding mistaking defaultCookie for an auto-managed jar?
7. Is cookie state separated across users, tenants, upstreams, and environments?
8. Are scheme/host/port/path, redirects, and SSRF policies restricted?
9. Are cookie Secure/HttpOnly/expiry flags handled per library semantics?
10. Is it clear that native clients do not enforce all browser SameSite/CSRF rules?
11. Are multiple Set-Cookie headers, duplicate cookie names/paths, and Max-Age=0 handled?
12. Does the store enforce TTL/eviction/capacity limits?
13. On logout, is the right session cleared and server-side revocation called if supported?
14. Does login refresh have concurrency controls to prevent auth storms?
15. Do HTTP 401/403 retries and timeouts have budgets/idempotency?
16. Is it clear that sharing a connection pool does not mean sharing a session jar?
17. Does HTTP caching prevent cross-user response leakage and honor Cache-Control/Vary?
18. Do debug logs, proxies, tests, and tracing redact Cookie/Set-Cookie?
19. Are there integration tests for Domain/Path/Secure/expiry/redirects/two-user concurrency?
20. Are there runbooks for cookie compromise, session expiry, and persistence outages?

## 30. Official documentation and standards

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): Set-Cookie, Cookie, Domain, Path, Expires, Max-Age, Secure, HttpOnly, and matching.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): headers, redirects, and authentication semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, Vary, shared/private caches.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, renewal, expiry, cookie attributes, and logout.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): SameSite and CSRF defenses.
- [Java 21 — CookieManager](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieManager.html): CookiePolicy and CookieStore.
- [Java 21 — CookieStore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieStore.html): interface for storing cookies.
- [Java 21 — HttpCookie](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/HttpCookie.html): cookie attributes and expiry.
- [Java 21 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `cookieHandler` and redirects.
- [Apache HC5 — Getting Started](https://hc.apache.org/httpcomponents-client-5.7.x/getting-started.html): execution context and cookie stores.
- [Apache HC5 — BasicCookieStore](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/cookie/BasicCookieStore.html): store and threading.
- [Apache HC5 — HttpClientBuilder](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html): setDefaultCookieStore/disableCookieManagement.
- [OkHttp — CookieJar Javadoc](https://javadoc.io/static/com.squareup.okhttp3/okhttp/3.12.13/okhttp3/CookieJar.html): saveFromResponse/loadForRequest/NO_COOKIES.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient/request factories.
- [Spring WebFlux — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): defaultCookie and connectors.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): transport defaults and version-specific settings.

Check documentation for your **exact dependency versions**. Cookie parsers, newer attributes like SameSite/Partitioned, and defaults across JDK/Apache/OkHttp/connectors/browsers can differ; avoid relying on an example without testing your project's actual transport.

## 31. Key takeaways

1. **Set-Cookie is a response header; Cookie is a request header.** Never copy Set-Cookie verbatim into Cookie.
2. **CookieManager = CookiePolicy + CookieStore**, while OkHttp `CookieJar` combines selection/storage/policy.
3. **JDK HttpClient requires attaching a CookieHandler** to maintain sessions automatically.
4. **Apache HC5 uses default stores or context stores** to pick the right session while reusing transports.
5. **OkHttp does not store cookies in a dedicated CookieJar by default**; configure it explicitly when needed.
6. **Spring RestClient/WebClient depend on the request factory/connector**; `defaultCookie` is not an auto-updating jar.
7. **Cookie scope and expiry must be honored**, yet do not replace TLS, authorization, redirect, or SSRF protections.
8. **Sharing a connection pool does not mean sharing a cookie jar:** isolate state by principal/tenant/upstream.
9. **HttpOnly/SameSite do not automatically enforce browser security policies on native Java clients.**
10. **A cookie store is different from an HTTP response cache**; personalized responses must never be served across tenants.
11. **Logout requires clearing state and possibly revoking server-side**; POST retries require idempotency.
12. **Test both store APIs and real HTTP requests** covering Domain/Path/Secure, redirects, concurrency, and redaction.

Proper cookie management is more than retaining `SESSION_ID` to send back. A reliable HTTP client must **select the right cookie for the right request, keep sessions within strict identity boundaries, distinguish cookies from HTTP response caches, and manage the full login–logout lifecycle**. When CookieManager, CookieStore, or CookieJar is chosen and configured cleanly for the library, the application can reuse connections without compromising user session security.
