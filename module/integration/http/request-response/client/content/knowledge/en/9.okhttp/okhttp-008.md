# CookieJar, Cache, Redirects, and Connection Recovery Behavior

## 1. Why Does an HTTP Client Need to Manage State and Follow-Up Requests?

In the **OkHttp** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, an HTTP call involves more than URI, method, headers, and body. The client may receive `Set-Cookie` and send cookies on subsequent requests, serve responses from a cache without touching the network, follow a `Location` header on redirects, or try another connection/IP address when an old socket breaks. These behaviors improve speed and reliability, yet they change what actually happens over the wire.

Consider a document-portal integration calling `GET /documents/catalog`:

1. The server returns `200 OK`, `Cache-Control: private, max-age=60`, and `Set-Cookie: SESSION=...`.
2. Within the next minute, the client can serve the catalog from its disk cache if configured and permitted by cache policy; that response **requires no new network request**.
3. When accessing a moved path, the client can follow redirects automatically and surface only the final status to the application.
4. After idle periods, the client can pull a pooled connection whose socket the peer already closed; OkHttp may retry on another connection when allowed.
5. If one client serves multiple accounts while sharing a cookie jar or sensitive cache, session data can bleed between accounts.

These behaviors belong to distinct responsibilities:

| Component | Manages | Where State Lives | Risks to Watch For |
| --- | --- | --- | --- |
| `CookieJar` | Cookies received from responses and sent on later requests | Memory or store provided by app | Session bleed across users/tenants; expired cookies |
| HTTP `Cache` | Stored responses eligible for reuse | Configurable disk cache | Stale data, sensitive data exposure, storage limits |
| Redirect policy | Follow-up requests to new URLs | Within a single `Call` | Method changes, origin/scheme shifts, sensitive headers |
| Connection recovery | Recovery from certain connection errors | Connection pool, route selection, internal retries | Multiple wire attempts, uncertain business side effects |
| `ResponseBody` | Streamed response payload | Associated socket/buffer | Leaving body open blocks connection reuse |

**Lesson goal:** understand OkHttp's default behaviors, configure them accurately, measure actual network requests, and decide when to disable or constrain automatic behaviors to fit your integration contract.

## 2. One Call Can Span Multiple Network Exchanges

With OkHttp, the application builds a `Request` and invokes `client.newCall(request)`. One `Call` represents **one logical operation** to the caller, yet internally multiple exchanges can occur due to redirects, authentication, cache validation, or recovery.

~~~mermaid
flowchart TD
    A["Application: OkHttpClient.newCall(request)"] --> B["Application interceptors"]
    B --> C{"Valid cached response?"}
    C -- "Fresh / cache-only" --> D["Response from cache"]
    C -- "No or needs revalidation" --> E["Network exchange"]
    E --> F["Select route, DNS, connection pool, TLS"]
    F --> G["Send request / receive response"]
    G --> H{"Redirect, auth challenge, recoverable failure?"}
    H -- "Follow-up permitted" --> E
    H -- "No" --> I["Final response or IOException"]
    D --> J["Application receives result"]
    I --> J
    J --> K["Read and close ResponseBody"]
~~~

Application interceptors see the overall logical operation, whereas network interceptors observe individual wire exchanges. For responses served purely from cache, network interceptors may not run. For redirects, network interceptors may run multiple times within one `Call`.

### 2.1. Important Defaults

Across common JVM OkHttp releases (verify against your exact version):

- `cookieJar` defaults to `CookieJar.NO_COOKIES`: no automatic session cookie persistence.
- **Response caching is off by default:** you must supply a `Cache` to the builder.
- `followRedirects(true)` is the default; OkHttp follows eligible redirects.
- `followSslRedirects(true)` is the default; permits follow-ups switching scheme between HTTP and HTTPS when redirect policy allows.
- `retryOnConnectionFailure(true)` is the default; can automatically recover from certain connection failures.
- `OkHttpClient` should be **shared** to reuse its connection pool, dispatcher, configuration, and cache.

Defaults do not guarantee every request carries cookies, is cached, always follows redirects, or always retries. Actual behavior depends on responses, methods, request bodies, policies, and specific errors.

## 3. CookieJar: Saving Set-Cookie and Selecting Cookies for Later Requests

HTTP cookies carry state attached by servers via `Set-Cookie`. On subsequent requests, the client sends matching cookies in the `Cookie` header while they remain valid and match the target URL.

~~~http
HTTP/1.1 200 OK
Set-Cookie: SESSION=sess_abc; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

{"loggedIn":true}
~~~

A subsequent request to a matching URL may include:

~~~http
GET /account HTTP/1.1
Host: api.example.com
Cookie: SESSION=sess_abc
~~~

This illustrates the wire exchange; the server must still enforce real session validation and authorization. Cookies are not proof the application holds permissions, and OkHttp does not manage authentication workflows solely because it receives `Set-Cookie`.

### 3.1. The CookieJar Interface

`okhttp3.CookieJar` defines two core methods:

~~~java
void saveFromResponse(HttpUrl url, List<Cookie> cookies);
List<Cookie> loadForRequest(HttpUrl url);
~~~

- `saveFromResponse(...)` receives cookies parsed by OkHttp from a response.
- `loadForRequest(...)` returns cookies the client wants attached to the outgoing request URL.
- An implementation must enforce expiration, name, domain, path, `Secure`, and replacement rules.
- Because a client runs concurrent calls, the cookie store must be **thread-safe**.
- Storage is the application's responsibility; OkHttp provides no built-in persistent cookie jar across JVM platforms.

If an API uses only bearer tokens and needs no session cookies, a clean and safe setup is:

~~~java
OkHttpClient client = new OkHttpClient.Builder()
        .cookieJar(CookieJar.NO_COOKIES)
        .build();
~~~

For a client shared across multiple users, a single global cookie jar can send user A's cookies on user B's requests. Scope cookie jars to a **single session/auth context**, or avoid cookie sessions altogether in server-to-server integrations.

### 3.2. Cookie Attributes and Matching Rules

| Attribute | Role | Integration Notes |
| --- | --- | --- |
| `Domain` or host-only | Defines which hostnames receive the cookie | Domain cookies must not mean "every Internet host receives them" |
| `Path` | Limits matching URL paths | Not a security boundary replacing server authorization |
| `Secure` | Send only over secure transport | Never send `Secure` cookies over plain HTTP |
| `HttpOnly` | Blocks browser JavaScript access | Does not stop a Java server client from reading cookies |
| `Expires` / `Max-Age` | Expiration or deletion time | Jar must prune expired cookies; system clock skew matters |
| `SameSite` | Browser rules for cross-site cookies | **Do not assume OkHttp enforces browser CSRF policies** |
| `name`/`value` | Name and value sent in header | Values are often session secrets; never log them |

Because OkHttp is an HTTP client rather than a browser, `SameSite=Lax` does not turn OkHttp into a browser-equivalent CSRF defense. If the application acts on behalf of users for sensitive actions, enforce auth/CSRF controls in API design.

### 3.3. Session Cookies vs. Persistent Cookies

- **Session cookies** have no server-specified persistent lifetime; an in-memory jar clears when the process exits.
- **Persistent cookies** specify an explicit lifetime; surviving restarts requires custom persistent storage.
- On logout, clear the user's session cookies and related credentials. Clearing client cookies alone **does not terminate the server-side session** unless the server handles logout/revocation.
- Persisting cookies to disk requires file permissions, encryption where appropriate, max retention, and reliable deletion.

Never attach a single shared `CookieJar` on a server serving thousands of users without explicit session/tenant isolation.

## 4. Synchronized In-Memory CookieJar Example

The Java example below fits **a single login context**. It stores cookies in memory, removes expired entries, replaces cookies sharing name/domain/path, and returns only URL-matching cookies. For multi-user systems, allocate separate jars per session or use a different auth model.

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import okhttp3.Cookie;
import okhttp3.CookieJar;
import okhttp3.HttpUrl;

public final class SessionCookieJar implements CookieJar {
    private final List<Cookie> stored = new ArrayList<>();

    @Override
    public synchronized void saveFromResponse(
            HttpUrl url, List<Cookie> newCookies) {
        long now = System.currentTimeMillis();
        removeExpired(now);

        for (Cookie incoming : newCookies) {
            // New cookie replaces older cookie with the same identity.
            stored.removeIf(old ->
                    old.name().equals(incoming.name())
                    && old.domain().equals(incoming.domain())
                    && old.path().equals(incoming.path()));

            // Cookies with Max-Age=0 are used to delete old entries.
            if (incoming.expiresAt() > now) {
                stored.add(incoming);
            }
        }
    }

    @Override
    public synchronized List<Cookie> loadForRequest(HttpUrl url) {
        long now = System.currentTimeMillis();
        removeExpired(now);
        List<Cookie> matching = new ArrayList<>();
        for (Cookie cookie : stored) {
            if (cookie.matches(url)) {
                matching.add(cookie);
            }
        }
        return matching;
    }

    public synchronized void clearSession() {
        stored.clear();
    }

    private void removeExpired(long now) {
        Iterator<Cookie> it = stored.iterator();
        while (it.hasNext()) {
            if (it.next().expiresAt() <= now) {
                it.remove();
            }
        }
    }
}
~~~

Using this jar with OkHttp:

~~~java
SessionCookieJar jar = new SessionCookieJar();

OkHttpClient client = new OkHttpClient.Builder()
        .cookieJar(jar)
        .build();

// ... log in and call endpoints within the same session ...

jar.clearSession(); // Clear local cookies on logout.
~~~

Key details:

1. `cookie.matches(url)` evaluates host, path, scheme, and cookie eligibility per OkHttp rules.
2. `synchronized` prevents concurrent modification while overlapping requests/redirects run.
3. Removing matching keys before adding lets the server update or clear cookies cleanly.
4. This example does not persist cookies; restarts drop the local session.
5. This example does not provide multi-tenant security, replace server-side logout, or cap cookie count/size. Production stores need size caps, auditing, and secure persistence.

**Watch out during redirects:** when redirected to another host, cookie selection must still evaluate the target URL. Never write an interceptor that dumps all stored cookies onto every request; that breaks domain/path isolation and leaks sessions.

## 5. OkHttp HTTP Cache: Optional and Header-Driven

OkHttp supports an **HTTP response disk cache**. This stores responses eligible under HTTP caching semantics—it is neither a connection pool nor a cookie store.

Example configuring an application-owned disk cache:

~~~java
import java.io.File;
import java.util.concurrent.TimeUnit;
import okhttp3.Cache;
import okhttp3.CookieJar;
import okhttp3.OkHttpClient;

File cacheDir = new File("runtime/http-response-cache");
Cache diskCache = new Cache(cacheDir, 20L * 1024 * 1024);

OkHttpClient client = new OkHttpClient.Builder()
        .cache(diskCache)
        .cookieJar(CookieJar.NO_COOKIES)
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(8, TimeUnit.SECONDS)
        .callTimeout(15, TimeUnit.SECONDS)
        .build();
~~~

`20L * 1024 * 1024` is an illustrative 20 MiB cap. On Android, use the app's private cache directory; on servers, account for filesystem, permissions, quotas, process counts, and cleanup.

**Ownership matters:**

- Never let multiple independent `Cache` instances or multiple processes write concurrently to the same cache directory.
- Scope `OkHttpClient` and `Cache` to the application lifecycle instead of creating them per request.
- At shutdown, let in-flight cache-using calls finish, then close the cache from its owner. Never close the cache while a client is still reading or writing.
- `cache.evictAll()` clears all entries under application control; it wipes the **entire cache**, not a single user's entries.

Never store responses containing sensitive user data in a shared cache without explicit isolation and invalidation strategies.

### 5.1. How Cache-Control Affects Response Reuse

| Header / Directive | Typical Effect | Notes |
| --- | --- | --- |
| `Cache-Control: max-age=60` | Response can be fresh for 60 seconds per HTTP rules | Also depends on status, request/response directives |
| `Cache-Control: no-store` | Response must not be cached | Appropriate for data never meant for disk storage |
| `Cache-Control: no-cache` | May be stored, yet must revalidate with server before reuse | **Not synonymous with no-store** |
| `Cache-Control: private` | Disallows shared HTTP caches from reusing across users | A multi-user app's local cache must still isolate users |
| `Cache-Control: must-revalidate` | Stale responses must revalidate per cache rules | Must not serve stale arbitrarily |
| `ETag` | Validator for conditional requests | Paired with `If-None-Match` when applicable |
| `Last-Modified` | Timestamp validator | Can be paired with `If-Modified-Since` |
| `Vary` | Lists request headers that must match for reuse | E.g., `Accept-Language` or varying representations |

Configuring `Cache` alone does not cache every response. OkHttp applies HTTP cacheability rules covering method, status, headers, freshness, and validators. For state-changing POST operations, never expect response caching to substitute for business controls.

### 5.2. Fresh Cache Hit and Conditional Revalidation

Suppose an initial request fetches a resource:

~~~http
GET /catalog HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Server returns:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
ETag: "catalog-v7"
Content-Type: application/json

{"version":7}
~~~

- **While fresh:** if eligible, OkHttp returns the response from cache without touching the network.
- **Once stale:** if an `ETag` exists, the client can send `If-None-Match: "catalog-v7"`.
- **When server returns `304 Not Modified`:** OkHttp merges fresh metadata with the cached representation and returns a **response backed by the stored body**.
- **When server returns `200` with updated content:** the cache updates if the new response is cacheable.

A merged conditional response can show `response.code() == 200` while both `response.cacheResponse() != null` and `response.networkResponse() != null`. The nested network response may be `304`; never count network requests based solely on final status codes.

### 5.3. Inspecting Response Origin

~~~java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

static void readCatalog(OkHttpClient client) throws IOException {
    Request request = new Request.Builder()
            .url("https://api.example.com/catalog")
            .header("Accept", "application/json")
            .get()
            .build();

    try (Response response = client.newCall(request).execute()) {
        boolean fromCache = response.cacheResponse() != null;
        boolean usedNetwork = response.networkResponse() != null;

        System.out.println("status=" + response.code());
        System.out.println("cache=" + fromCache);
        System.out.println("network=" + usedNetwork);

        // Read body only if size/type match the contract.
        if (response.isSuccessful() && response.body() != null) {
            String body = response.body().string();
            // Validate payload in adapter rather than logging full body.
        }
    }
}
~~~

Interpreting the two flags:

| cacheResponse | networkResponse | Common Interpretation |
| --- | --- | --- |
| null | non-null | Response served from network |
| non-null | null | Served directly from local cache |
| non-null | non-null | Both cache and network involved, typically conditional validation |
| null | null | Special case such as cache-only miss; check response and status code |

Never read the body of nested responses returned by `cacheResponse()` or `networkResponse()`: those objects serve as source metadata, not primary readable bodies. Always read and close the **outermost response**.

## 6. Cache-Only, Offline Mode, and Stale Data Risks

OkHttp can serve data from disk cache when the caller requests cache-only behavior. Useful for offline reference info, yet dangerous for authoritative data.

Java example requesting cache-only with bounded staleness tolerance:

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.CacheControl;
import okhttp3.Request;

CacheControl offlinePolicy = new CacheControl.Builder()
        .onlyIfCached()
        .maxStale(1, TimeUnit.HOURS)
        .build();

Request offlineRequest = new Request.Builder()
        .url("https://api.example.com/catalog")
        .cacheControl(offlinePolicy)
        .build();
~~~

- `only-if-cached` restricts lookup to cache without hitting the network.
- `max-stale` permits stale entries within the threshold unless forbidden by other rules.
- If no matching entry exists, OkHttp returns a **client-synthesized `504 Unsatisfiable Request (only-if-cached)`**, not a response from an external gateway.
- `no-store` and other cache restrictions remain enforced; offline directives do not override security directives.

**Never treat cached balances, access permissions, live inventory, or payment decisions as current truth** when business rules prohibit stale data. For state-mutating transactions, verify directly with the server per contract.

### 6.1. Caching and Multi-User Sensitive Data

`Cache-Control: private` instructs shared HTTP proxies not to serve a response to multiple users; however, a multi-session server application still shares one local OkHttp disk cache. Never treat `private` as automatic access control between internal application accounts.

Practical policy:

1. For sensitive account-bound data, prefer `Cache-Control: no-store` on both server and client where allowed.
2. If authorized data must be cached, isolate caches per user/tenant or enforce proven identity keying and invalidation.
3. On logout or account switch, clear session cookies and affected cache entries. Remember `cache.evictAll()` wipes the **entire cache**, so only the cache owner should call it.
4. Test `Vary` headers, token-based personalization, redirects, and request headers in multi-session tests; never assume distinct URLs alone guarantee isolation.

An HTTP response cache is not a substitute for an application database/cache with explicit authorization keys and update rules.

## 7. Redirects: One Call Can Change URL and Method

A redirect is an HTTP response instructing the client to fetch a resource at another URL, typically via `Location`. With `followRedirects(true)`, OkHttp issues follow-up requests automatically and returns the **final response**, hiding intermediate `301/302/307/308` codes unless you inspect response history.

Example:

~~~http
HTTP/1.1 302 Found
Location: https://api.example.com/v2/orders/17
~~~

When following redirects, the caller can receive `200 OK` from the target URL even though two wire exchanges occurred. Thus latency measurements, attempt counts, and auth policies must account for follow-up chains inside one `Call`.

### 7.1. Redirect Codes and Method Behavior

| Status | Typical Meaning | Impact on Method / Body |
| --- | --- | --- |
| `301 Moved Permanently` | Resource moved permanently | Some clients convert POST to GET for legacy compatibility; test against contract |
| `302 Found` | Temporary URL move | POST may convert to GET under certain conditions/versions |
| `303 See Other` | Fetch result via another request | Follow-up usually uses GET, except methods like HEAD |
| `307 Temporary Redirect` | Temporary move preserving method semantics | Method and body should be preserved if replayable |
| `308 Permanent Redirect` | Permanent move preserving method semantics | Method and body should be preserved if replayable |

Never assume a redirect after POST always replays the exact same body: method and body handling depend on status code, OkHttp version, request body type, and **replayability**. With a one-shot `RequestBody`, redirects needing body replay may be rejected or fail to follow. For transactional APIs, always call canonical endpoints published by the partner to avoid unpredictable follow-ups.

### 7.2. Controlling Redirects in the Client

~~~java
OkHttpClient strictClient = new OkHttpClient.Builder()
        .followRedirects(false)
        .followSslRedirects(false)
        .build();
~~~

- `followRedirects(false)` returns redirect statuses to the caller so the adapter can inspect `Location` and decide explicitly.
- `followSslRedirects(false)` rejects redirects switching scheme between HTTP and HTTPS; it blocks **both directions**, not only HTTPS-to-HTTP downgrades. If only downgrades must be blocked, validate target scheme/host in application policy.
- If `followRedirects(true)` is used yet redirects outside an allowlist must be blocked, validate endpoints/`Location` or use a tested interceptor/policy rather than relying solely on defaults.

**Risk:** redirecting from `https://internal.example` to `http://attacker.example` can leak secrets if the client or custom interceptors broadcast credentials. For endpoints accepting external URLs, automatic `Location` following also introduces SSRF risk targeting internal networks or metadata endpoints.

### 7.3. Authorization, Cookies, and Cross-Origin Redirects

OkHttp strips certain authentication headers when redirects cross origins (different host, port, or scheme). Still, custom application interceptors attaching `Authorization` unconditionally on every request can defeat that protection.

Safe policy:

- Attach credentials only to **approved origins/endpoints**, never to every request regardless of hostname.
- Let `CookieJar` select cookies per target URL; never copy raw `Cookie` headers across hosts.
- Never allow HTTPS downgrades on requests carrying secrets.
- If cross-domain redirects with distinct authorization are required, follow an explicit contract and test host allowlists.
- Log route templates and redirect status; never log full URLs containing queries or tokens.

### 7.4. Inspecting Redirect / Follow-Up History

`Response.priorResponse()` exposes earlier responses in a redirect or auth follow-up chain. You can inspect status codes without re-reading old bodies:

~~~java
try (Response response = client.newCall(request).execute()) {
    int followUps = 0;
    for (Response previous = response.priorResponse();
            previous != null;
            previous = previous.priorResponse()) {
        followUps++;
        System.out.println("priorStatus=" + previous.code());
    }
    System.out.println("finalStatus=" + response.code());
    System.out.println("followUps=" + followUps);
}
~~~

`request` and `client` here are already initialized. Prior responses in the chain are metadata handled by OkHttp; never access or re-read their bodies. `priorResponse()` is not exclusively for redirects—it also includes auth challenges and other follow-ups, so do not name a metric `redirectCount` solely from node count without checking status codes.

## 8. Connection Recovery: retryOnConnectionFailure Is Not Business Retry

When `retryOnConnectionFailure(true)` is enabled, OkHttp can recover from certain connectivity faults:

- A hostname resolves to multiple IPs; if the first fails to connect, try another.
- A pooled socket grew stale and was closed by the peer, causing the request to fail.
- Multiple proxy routes are configured and one route is unusable.
- Other pipeline failures deemed recoverable by OkHttp's internal checks.

Enabling this option **does not** mean OkHttp automatically implements business retries for all `500`, `429`, or timeout errors. Certain HTTP follow-ups (such as `408`/`503` under specific conditions) may be handled depending on library version and policy; verify your exact version rather than assuming "it never resends automatically."

### 8.1. Distinguishing Recovery, Redirects, and Application Retries

| Type | Trigger | Can Trigger Extra Wire Requests? | Who Decides |
| --- | --- | --- | --- |
| **Connection recovery** | Connection fault deemed recoverable by OkHttp | Yes | `retryOnConnectionFailure` and internal logic |
| **Redirect follow-up** | 3xx response with allowed Location | Yes | `followRedirects`/`followSslRedirects` and method rules |
| **Authentication follow-up** | HTTP 401/407 with supporting authenticator | Yes | `Authenticator` and auth contract |
| **Conditional cache revalidation** | Stale cache entry with validator | Yes | HTTP cache policy + server |
| **Application retry** | Network or HTTP errors per business logic | Yes | Application retry policy, deadline, idempotency |

One `Call` can trigger multiple transport attempts while delivering only one final response to the caller. Therefore dashboards counting only `client.newCall(...)` undercount actual upstream traffic. Use `EventListener`/network interceptors, retry metrics, and correlation IDs for accurate visibility.

### 8.2. Request Body Governs Replayability

To resend after a connection failure or redirect, the client needs a replayable byte source. Bodies backed by `String` or `byte[]` are usually repeatable. A single-read stream from a device or dynamic source cannot be replayed.

OkHttp supports **one-shot** request bodies (via `RequestBody.isOneShot()` in supported versions). When a body is non-replayable, follow-up/recovery refuses to resend once the body has been consumed.

**Having a repeatable body does not make business retries safe.** Sending the same JSON POST twice creates two transactions if the server lacks idempotency. Separate the technical condition ("body repeatable") from the business condition ("side effect safe to repeat").

### 8.3. Deliberate Configuration Example

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

OkHttpClient integrationClient = new OkHttpClient.Builder()
        .retryOnConnectionFailure(true)
        .followRedirects(false)
        .followSslRedirects(false)
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(8, TimeUnit.SECONDS)
        .writeTimeout(8, TimeUnit.SECONDS)
        .callTimeout(15, TimeUnit.SECONDS)
        .build();
~~~

This configuration **illustrates** an adapter that disables automatic redirects while permitting OkHttp to recover eligible connections. For sensitive POST endpoints or strict send-count control, consider `retryOnConnectionFailure(false)` and manage retries explicitly at the application layer.

Do not toggle this mechanically by HTTP method alone: a poorly designed `GET` can mutate state, while a `POST` with an idempotency key may be safe to retry. The API contract is the final authority.

## 9. Timeouts, Cancellation, and Uncertain Remote State

| Setting / Control | Purpose | Does Not Guarantee |
| --- | --- | --- |
| `connectTimeout` | Bounds establishing new connection | Does not bound total body/response time |
| `readTimeout` | Bounds waits during read operations | Not a combined deadline across multiple requests |
| `writeTimeout` | Bounds data-sending operations | Does not prove server never received body on timeout |
| `callTimeout` | Bounds total Call lifecycle including valid follow-ups | Does not roll back side effects already committed |
| `Call.cancel()` | Requests aborting call and freeing active resources | Does not verify server never processed request |

A `POST /payments` call may finish writing the request body and then time out before receiving a response. Server-side state is **UNKNOWN** until proven otherwise. Automatic connection recovery or application retries after timeouts can multiply requests reaching the service; therefore:

1. For side-effecting operations, use `Idempotency-Key` when supported by the server, or transaction IDs for reconciliation.
2. Keep the exact same idempotency key across retries of one logical operation; never mint a new key per attempt.
3. Never rely on exception message strings to infer how many bytes reached the server.
4. Bound attempt counts, apply jittered backoff, and enforce an overall deadline.
5. When receiving `429/503`, read `Retry-After` per contract; never blindly retry all HTTP errors.
6. For single-send bodies, never spawn a new request without a stable byte source.

When cancelling an async call, the callback may receive an `IOException` or library cancellation outcome. Never use client cancellation as business-state reconciliation.

## 10. Closing ResponseBody to Keep the Connection Pool Healthy

Even with cookies, caching, and retries tuned well, forgetting to close response bodies pins connections or forces discards instead of reuse.

~~~java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://api.example.com/health")
        .build();

try (Response response = client.newCall(request).execute()) {
    int status = response.code();
    // Read body per contract, enforcing size limits if needed.
    System.out.println(status);
}
~~~

`client` above is the application's shared client. `Response` implements `close()`; `try-with-resources` closes the response body even on errors. `response.body().string()` consumes the body once; never read it a second time expecting the same content.

Branches requiring thorough cleanup:

- Error responses (`401/422/500`): still close the body even if skipping JSON parsing.
- Disabled redirects: application receives `3xx` and must close the body after reading `Location`.
- Cache hits: still close the response per API contract even without network traffic.
- Streaming downloads: read to EOF or close early within safety budgets.
- Async callbacks: the callback owns the received response and must close it even if the caller lost interest.

Never instantiate `new OkHttpClient()` after every call to "fix stale connection errors." Sharing a client leverages the dispatcher, pool, and cache; stale connections are handled by lifecycle/recovery, not by destroying reuse.

## 11. Observing CookieJar, Cache, Redirects, and Recovery

### 11.1. Why Logging Only the Final HTTP Status Is Insufficient

A final `200` status can result from:

1. A successful network request.
2. A completely offline cache hit.
3. A conditional GET receiving `304` and merging a cached body.
4. An initial redirect followed by `200` at the new URL.
5. A fault on the first IP/connection followed by OkHttp succeeding on another route.

Each path shares the same status yet differs in network round trips, latency, data freshness, and infrastructure load. Separate these metrics for troubleshooting.

| Group | Suggested Metrics / Logs | Stay Safe |
| --- | --- | --- |
| CookieJar | Selected cookie count, session presence boolean | Never log cookie values or `Set-Cookie` |
| Cache | Cache hits, network hits, conditional validations, size/hit counts | Never log response bodies or PII |
| Redirects | Follow-up count, 3xx status group, scheme/host changes | Never log full `Location` containing tokens |
| Recovery | Route/connection attempts, DNS/connect/TLS errors, recovered calls | Never turn full exception messages into metric labels |
| Request | Dependency, method, route template, total latency, call ID | Never log raw URLs with query strings |
| Business | Completed, pending, rejected, unknown | Never equate HTTP 2xx with business completion |

When using `EventListener` or network interceptors, remember:

- **Application interceptors** run per logical call and can see cache-merged responses.
- **Network interceptors** see real wire exchanges, skip cache-only hits, and can run multiple times on follow-ups.
- **`EventListener`** exposes phases like DNS, connect, connection acquired/released, response headers, and failures at API/version-specific granularity.
- Logging interceptors reading bodies can consume streams, spike RAM, and leak data. Log only filtered metadata; never log tokens, cookie values, or customer records.

### 11.2. Illustrative Structured Event

~~~json
{
  "dependency": "catalog-provider",
  "operation": "fetchCatalog",
  "method": "GET",
  "routeTemplate": "/catalog",
  "finalHttpStatus": 200,
  "cacheUsed": true,
  "networkUsed": true,
  "followUps": 0,
  "recoveryAttempts": 0,
  "elapsedMillis": 85,
  "businessOutcome": "completed"
}
~~~

These figures illustrate conditional cache revalidation. You cannot reliably infer exact recovery attempt counts from `priorResponse()` or `cacheResponse()` alone; instrument the network/transport layer directly where needed.

## 12. Testing with MockWebServer and Abnormal Networks

Test each behavior independently before combining scenarios. `MockWebServer` can emit `Set-Cookie`, cache headers, redirects, delayed responses, socket failures, and record actual incoming requests.

Version note: OkHttp 4.x tests typically import `okhttp3.mockwebserver.MockWebServer` and `MockResponse`; in OkHttp 5, MockWebServer modules/APIs changed (e.g., `mockwebserver3`). Match imports and dependencies to your exact project version.

### 12.1. CookieJar Matrix

| Scenario | Expectation |
| --- | --- |
| No jar configured | Subsequent requests do not automatically attach earlier cookies |
| Server returns cookie matching Path/domain | Jar selects cookie for matching URLs |
| Different domain/path URL | Cookie not sent outside scope |
| `Secure` cookie over plain HTTP | Not sent per matching rules |
| Expired cookie or `Max-Age=0` | Old cookie evicted, not re-sent |
| Concurrent requests updating cookies | Jar avoids concurrent modification errors |
| Misconfigured shared jar across two users | Test detects session bleed; fixed via session isolation |
| Logout | Jar cleared and server session revoked per flow |

### 12.2. Cache Matrix

| Scenario | Expectation |
| --- | --- |
| No Cache configured | Two separate GETs both require network calls |
| Eligible `max-age=60` response | Second GET within freshness window served from cache |
| `no-store` response | Not cached per HTTP policy |
| Stale response with `ETag` | Sends `If-None-Match`, handles `304` properly |
| Response with `Vary: Accept-Language` | Changing language misses cached entry |
| `only-if-cached` on cache miss | No network traffic; returns cache-only 504 |
| `only-if-cached` with forbidden stale entry | Does not bypass `no-store`/`must-revalidate` |
| User A and User B on same URL | Never exposes A's personal data to B |
| Cache closed on shutdown | No leaked file handles or journal resources |

### 12.3. Redirect Matrix

| Scenario | Expectation |
| --- | --- |
| Same-host `302` with follow enabled | Receives target response; follow-up chain traceable |
| `303` after POST | Verify follow-up method conforms to HTTP semantics |
| `307/308` with repeatable body | Method/body preserved when following is permitted |
| `307/308` with one-shot body | Does not assume replay; verify failure/follow-up per implementation |
| Cross-host redirect | Custom code does not leak Authorization to new host |
| HTTPS-to-HTTP redirect | Blocked by security policy |
| Redirect loop | Call terminates at follow-up limit without hanging forever |
| Redirect to private IP / metadata endpoint | Enforces allowlist/SSRF boundaries per design |

### 12.4. Connection Recovery Matrix

| Scenario | Test Setup | Expectation |
| --- | --- | --- |
| DNS returns multiple IPs, one broken | Controlled resolver/test network | Client tries alternate route per policy |
| Idle socket closed by server | Server closes connection before next request | Conditional recovery; observe exchange count |
| Unreachable proxy | Fake proxy / route selector | Error classified; no infinite loop |
| Timeout reading response | Server holds socket and delays body | Call/read timeouts fire and uncertain outcome recorded |
| POST body sent, response lost | Server commits side effect then cuts socket | No duplicate side effect thanks to idempotency/reconciliation |
| One-shot request body | Single-read publisher/body | Does not resend unreplayable data |
| Repeated HTTP 503 | Server returns 503 + Retry-After | No infinite business retries; deadline/attempt cap enforced |

**Valuable testing tip:** assert the `RecordedRequest`s received by the server—method, path, headers, and test body—rather than asserting only `finalStatus=200`. Especially with redirects, cached responses, and recovery, one logical call does not equal one wire attempt.

## 13. Designing a Service-Integrating Adapter

A production adapter should separate three kinds of decisions:

~~~mermaid
flowchart TD
    A["Caller requests operation"] --> B["Select client by identity, policy, endpoint"]
    B --> C["Configure CookieJar/Cache/Redirect/Recovery"]
    C --> D["Send Call within deadline"]
    D --> E{"Response or IOException?"}
    E -- "Response" --> F["Inspect cache/network origin, status, final URL"]
    E -- "Exception" --> G["Classify DNS/connect/TLS/timeout/I/O"]
    F --> H["Validate JSON/HTTP/domain contract"]
    G --> I["Reconcile when side effects are unknown"]
    H --> J["Completed / Pending / Rejected / Contract error"]
    I --> K["Bounded retry if safe"]
    K --> D
    J --> L["Return structured outcome"]
~~~

Recommended structure:

- **One shared client per compatible configuration profile:** DNS/proxy/TLS, connection pool, dispatcher, timeouts, cookie jar, and cache managed by lifecycle. Separate cookie/cache policies whenever identities differ.
- **Endpoint repository/adapter:** governs URL, method, authorization, response contract, business states, and HTTP errors.
- **Retry orchestration:** evaluates method, body replayability, idempotency, `Retry-After`, backoff, max attempts, and total deadline. Never hide unbounded retries inside custom interceptors.
- **Telemetry:** logs logical operations at the application layer and wire exchanges at the transport layer with protected correlation IDs.
- **Shutdown:** stop issuing new Calls, cancel unneeded Calls, close response bodies, and release disk caches and app-owned executors/pools.

Never build one "catch-all" interceptor that injects cookies/auth, caches everything, and retries every exception; those concerns carry distinct security boundaries and semantics.

## 14. Comprehensive Scenario: Contract Management Application

A contract-management system uses OkHttp for these endpoints:

- `POST /login` returns a per-user session cookie.
- `GET /catalog` returns `ETag` and `Cache-Control: max-age=120`.
- `GET /documents/{id}` occasionally returns `302` pointing to a storage URL.
- `POST /documents/import` starts an import job and can time out after the server receives the file.

Practice steps:

1. Build a thread-safe `CookieJar` for a single session, test domain/path/expiry, and clear on logout.
2. Configure a disk `Cache` with an explicit byte budget; test cache hits, stale conditional `304`, and offline cache misses.
3. Define redirect policy: allowlist storage URLs, strip credentials across hosts, and verify scheme plus `302/307` handling.
4. Toggle `retryOnConnectionFailure` in stale-socket and multi-IP tests, recording wire attempt counts.
5. Configure `callTimeout` and design idempotency/operation IDs for import POST; simulate server save followed by connection drop before response.
6. Use try-with-resources to close every `Response`; verify pool leases are never held after errors/redirects.
7. Separate metrics for cache hits, network exchanges, redirect follow-ups, transport failures, and business outcomes.
8. Run a two-session test against the same endpoint and confirm zero leakage of cookies or personal responses.

**Acceptance criteria:** the client reuses connections effectively, scopes cookies accurately, obeys cache policies, follows redirects safely, and recovers within limits—while the application distinguishes network errors, HTTP errors, business states, and unknown outcomes.

## 15. Operational Checklist and Common Pitfalls

| Mistake | Impact | Fix |
| --- | --- | --- |
| One global CookieJar shared across users | Session mix-ups, wrong session cookies sent | Isolate per session/tenant or use `NO_COOKIES` |
| Treating `HttpOnly`/`SameSite` as Java client auth checks | Confuses browser security model with API security | Enforce auth/CSRF/authorization per contract |
| Expecting offline GETs without configuring `Cache` | Every call still hits the network | Configure disk cache and verify cache headers |
| Treating `no-cache` as "do not store" | Responses can still be stored and revalidated | Use `no-store` when storage is forbidden |
| Caching private multi-user documents in one shared store | Risk of cross-session data exposure | Avoid caching sensitive data or isolate/invalidate properly |
| Seeing `200` and assuming a network call happened | May be a cache hit or redirect | Inspect `cacheResponse`/`networkResponse` and EventListener |
| Assuming redirects always preserve POST bodies | Method may change or body fail to replay | Test each status code and body type |
| Interceptor attaching Authorization to all URLs | Leaks secrets across cross-host redirects | Bind credentials strictly to an origin allowlist |
| Allowing HTTPS-to-HTTP downgrades | Data exposure over weakened transport | Enforce scheme/redirect policies |
| Treating `retryOnConnectionFailure` as business retry | Duplicate writes or missing backoff | Separate policy driven by idempotency and deadlines |
| Leaving ResponseBody unclosed | Leaks connections, exhausts pool | Use `try-with-resources` and bounded reads |
| Relying solely on readTimeout for large requests | Lacks an overall deadline | Combine connect/write/read/call timeouts |
| Logging `Set-Cookie` or raw URLs | Leaks secrets/PII | Log allowlisted metadata and route templates |
| Not counting wire attempts | Hidden retries and redirects go unseen | Use network interceptors/EventListener and mock server |

## 16. References

- [OkHttp — Official Source and Documentation](https://github.com/square/okhttp): APIs, configuration guides, and release notes.
- [OkHttp — Caching Guide](https://github.com/square/okhttp/blob/master/docs/features/caching.md): HTTP cache, conditional requests, and cache directives.
- [OkHttp — Calls Guide](https://github.com/square/okhttp/blob/master/docs/features/calls.md): requests, follow-ups, connection recovery, and lifecycle.
- [OkHttp — Interceptors Guide](https://github.com/square/okhttp/blob/master/docs/features/interceptors.md): distinguishing application and network interceptors.
- [HTTP Caching — RFC 9111](https://www.rfc-editor.org/rfc/rfc9111): formal rules for freshness, validation, and cacheability.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): redirect statuses, caching, and HTTP semantics.
- [HTTP State Management — RFC 6265](https://www.rfc-editor.org/rfc/rfc6265): Cookie, Set-Cookie, domain/path, and expiration.

## 17. Key Takeaways

1. **CookieJar** is an application-supplied session state store; OkHttp stores no cookies by default. Isolate by identity and never log cookie values.
2. **HTTP Cache** is an optional disk response cache respecting cache headers, `ETag`, `Vary`, and security boundaries. Cache hits do not require network requests.
3. **Redirects** generate follow-up requests, altering URL, method, and headers. Guard cross-origin boundaries, schemes, and body replayability.
4. **retryOnConnectionFailure** recovers select route/socket faults, not business logic. One call can span multiple network exchanges.
5. **Timeouts and cancellation** never prove the server skipped processing a request. For side-effecting calls, enforce idempotency or reconciliation before retrying.
6. **ResponseBody must be closed** on every branch; proper resource release is essential for stable connection pool reuse.
7. **Observe at the right layer:** separate logical calls, cache hits, conditional revalidations, redirect follow-ups, connection recovery, and business outcomes.

Understanding OkHttp's automatic behaviors lets service-integrating applications balance performance, correctness, and security—while diagnosing abnormal network behavior that checking only final HTTP status codes misses.
