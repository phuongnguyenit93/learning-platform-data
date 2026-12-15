# CookieManager and Separating Acceptance Policy from Storage in Java

## 1. Why Separate Policy from Cookie Storage?

HTTP is fundamentally a request/response communication protocol. To maintain a session, language preference, shopping cart, or lightweight state across calls, a server can send a **`Set-Cookie`** header; the client decides whether to accept that cookie, stores it if accepted, and sends back a **`Cookie`** header on matching requests.

In Java, `java.net.CookieManager` is a `CookieHandler` implementation that manages this workflow. Its standout design is **separating two independent responsibilities**:

- **`CookiePolicy`** decides *whether a cookie from a response should be accepted for storage*.
- **`CookieStore`** decides *where accepted cookies are stored, how they are looked up, when they expire, and how they are deleted*.

CookieManager coordinates these two responsibilities, while `HttpCookie` models each individual cookie.

The lesson **“CookieManager and Separating Acceptance Policy from Storage”** belongs to **Cookies and Networking**. After studying it, you will be able to:

1. Describe the flow `Set-Cookie` → `CookieManager.put` → `CookiePolicy.shouldAccept` → `CookieStore.add`.
2. Describe the flow `CookieManager.get` → `CookieStore.get` → send-condition checks → `Cookie` request header.
3. Understand the three policies `ACCEPT_ALL`, `ACCEPT_NONE`, and `ACCEPT_ORIGINAL_SERVER`, including the actual defaults.
4. Write a custom CookiePolicy **without having to implement your own storage**.
5. Inject a custom CookieStore for observability/persistence/quotas if truly needed, without turning the store into the place that decides all security rules.
6. Explain why changing `setCookiePolicy` **does not delete** cookies that were previously accepted.
7. Point out that calling `CookieStore.add` directly **bypasses** CookieManager's acceptance policy.
8. Organize a **separate cookie jar per `HttpClient` / session / tenant**, avoiding sharing data through a global CookieHandler.
9. Properly interpret `Domain`, `Path`, `Secure`, `HttpOnly`, `Max-Age`, `Expires`, and the limits of `SameSite` support in the JDK.
10. Practice with a Java 17+ program and **46 runnable checks**, including both a loopback HTTP server and two independent HTTP clients.

**Knowledge Scope:** The APIs `java.net.CookieManager`, `CookiePolicy`, `CookieStore`, and `HttpCookie` remain documented in Java SE 26, module `java.base`. `java.net.http.HttpClient.Builder.cookieHandler` remains supported in module `java.net.http`. This lesson uses code compiled with `--release 17`, running successfully on OpenJDK 24. It neither assumes Java CookieManager is a full-featured modern browser nor uses deprecated APIs as new solutions.

## 2. Architectural Model

```text
             HTTP response
     Set-Cookie: session=abc; Secure; ...
                     |
                     v
           CookieHandler.put(...)
                     |
                     v
              CookieManager
                     |
                     +---> CookiePolicy.shouldAccept(uri, cookie)
                     |             |
                     |     ACCEPT / REJECT
                     |             |
                     +---- ACCEPT -+
                     |             |
                     v             v
                  CookieStore.add(uri, cookie)
                             |
                             v
                   CookieStore (cookie jar)
                             |
       Request URI           |
             |               |
             v               v
         CookieManager.get(uri, requestHeaders)
                     |
                     +---> CookieStore.get(uri)
                     +---> match expiry, scheme, domain,
                           path, port/other supported attrs
                     |
                     v
          Cookie: session=abc
                     |
                     v
                  HTTP request
```

The diagram above describes the separation of responsibilities; it does **not** guarantee that CookieManager includes every rule of modern browsers.

### 2.1. Four Data Blocks and Interfaces

| Component | Primary Role | Commonly Used APIs |
| --- | --- | --- |
| `CookieHandler` | Abstraction for HTTP state-management callbacks | `get(URI,headers)`, `put(URI,headers)`, `getDefault()`, `setDefault()` |
| `CookieManager` | Coordinates policy, store, and creates request headers | `CookieManager(...)`, `setCookiePolicy(...)`, `getCookieStore()` |
| `CookiePolicy` | Decides accept/reject for incoming cookies | `shouldAccept(URI,HttpCookie)` |
| `CookieStore` | Stores/looks up, expires, and removes cookies | `add`, `get`, `getCookies`, `getURIs`, `remove`, `removeAll` |
| `HttpCookie` | Value and attributes of a single cookie | `getName`, `getDomain`, `getPath`, `getSecure`, `isHttpOnly`, `getMaxAge` |

**A CookieManager has one active policy and one referenced store.** At the time a new cookie is received, `put` consults the policy and then stores only permitted cookies. When sending a request, `get` uses the store and cookie attribute conditions, and **does not re-invoke the custom acceptance policy as a general outbound cookie authorization gate**.

## 3. Choosing a Constructor and Understanding Defaults

### 3.1. Minimal Approach

```java
CookieManager manager = new CookieManager();
```

This creates:
- The JDK's internal **in-memory** cookie store.
- The default cookie acceptance policy **`CookiePolicy.ACCEPT_ORIGINAL_SERVER`**.

The constructor `new CookieManager(null, null)` has the equivalent meaning:

```java
CookieManager manager = new CookieManager(null, null);
```

Two null arguments **do not mean cookies are not stored**, nor **do they mean every cookie is accepted**:
- `store == null` → creates the default in-memory CookieStore.
- `policy == null` → uses `ACCEPT_ORIGINAL_SERVER`.

These defaults are stated in the Java SE 26 Javadoc and have been verified in the hands-on program.

### 3.2. Injecting a Policy While Keeping the Default Store

```java
CookieManager rejectNewCookies =
        new CookieManager(null, CookiePolicy.ACCEPT_NONE);
```

This snippet still has an in-memory store, but will not accept cookies from responses processed through `CookieManager.put`. Use it when an HTTP client must not store HTTP cookie state in the corresponding context.

### 3.3. Injecting a Custom Store and Policy

```java
CookieStore store = new CookieManager().getCookieStore();

CookiePolicy policy = (uri, cookie) -> {
    return "https".equalsIgnoreCase(uri.getScheme())
            && "service.example".equalsIgnoreCase(uri.getHost())
            && "session".equals(cookie.getName())
            && cookie.getSecure()
            && cookie.isHttpOnly();
};

CookieManager manager = new CookieManager(store, policy);
```

This is a **method-level snippet** requiring imports `java.net.CookieStore`, `CookiePolicy`, `CookieManager`. It illustrates responsibilities: the policy checks the origin/cookie type, while the store holds state. Reusing the store from another CookieManager is only for demo convenience; production code should manage dependencies/lifecycles explicitly.

**Important:** This is an illustrative business policy, **not a comprehensive cookie security implementation**; it does not yet enforce public suffix checks, strict domain rules, SameSite, maximum cookie counts, or browser rules.

## 4. `CookiePolicy`: Conditions for Accepting Incoming Cookies

The `java.net.CookiePolicy` interface has only one abstract method:

```java
boolean shouldAccept(URI uri, HttpCookie cookie);
```

The `uri` parameter is the response source setting the cookie; `cookie` contains the parsed attributes. The callback decides whether to accept **this cookie**.

### 4.1. Three Predefined Policies

| Policy | Behavior | When to Consider |
| --- | --- | --- |
| `CookiePolicy.ACCEPT_ALL` | Accepts all cookies per the acceptance policy | Only for evaluated test/trusted environments; not a security guarantee |
| `CookiePolicy.ACCEPT_NONE` | Rejects all new cookies through CookieManager | Stateless client, privacy/test scenario |
| `CookiePolicy.ACCEPT_ORIGINAL_SERVER` | Accepts cookies belonging to the original server | Sensible default to start with, but **not** a complete anti-CSRF/SameSite policy |

Example of a custom policy:

```java
CookiePolicy onlySecureSession = (uri, cookie) ->
        "https".equalsIgnoreCase(uri.getScheme())
        && "session".equals(cookie.getName())
        && cookie.getSecure();

CookieManager manager =
        new CookieManager(null, onlySecureSession);
```

It only evaluates incoming cookies. Do not explain `shouldAccept` as checking every request before sending, or as a firewall blocking all SSRF/XSS/CSRF. It does not decide which requests an HTTP client is allowed to send, and does not validate server identity/TLS certificates on behalf of the TLS stack.

### 4.2. Why Direct `ACCEPT_ORIGINAL_SERVER` Can Reject a New Cookie Without a Domain?

When called directly:

```java
URI uri = URI.create("https://service.example/path");
HttpCookie c = new HttpCookie("a", "1");

boolean direct = CookiePolicy.ACCEPT_ORIGINAL_SERVER
        .shouldAccept(uri, c);
```

In the tested JDK, `direct` is `false` because the newly constructed cookie **does not have a Domain set yet**. After `c.setDomain("service.example")`, this callback returns `true`.

In the standard HTTP flow of `CookieManager.put`, the manager has the source URI and can assign the source domain to a cookie parsed from `Set-Cookie` before checking the policy. Therefore, the demo also proves that `CookieManager(null,null)` accepts host-only cookies from the same server.

**Takeaway:** Do not write a unit test calling `shouldAccept` directly with a manually constructed `HttpCookie` missing attributes that CookieManager would infer from the response source, and conclude that the default manager rejects same-origin cookies. Test the **actual `put` flow** as well.

### 4.3. Policy Is Not Retroactive

This is an easy mistake to make:

```java
CookieManager manager =
        new CookieManager(null, CookiePolicy.ACCEPT_ALL);

manager.put(uri, responseHeaders); // Cookie has been stored.
manager.setCookiePolicy(CookiePolicy.ACCEPT_NONE);

// Previous cookies do NOT disappear automatically.
```

`setCookiePolicy` changes decisions for **new cookies**; it does not call `getCookieStore().removeAll()`. On subsequent requests, old cookies can still be sent if the URI and cookie attributes match. This behavior has been verified with an actual test.

If you want to **revoke already-accepted sessions/cookies**, you must explicitly remove them:
- `manager.getCookieStore().remove(uri, cookie)`; or
- `manager.getCookieStore().removeAll()`; or
- Replace the entire CookieManager with a new isolated jar for the new session.

Do not use `ACCEPT_NONE` as a “delete old cookies button”.

### 4.4. The Store Can Be Mutated Outside the Manager

`CookieManager.getCookieStore()` returns the current store. Code holding a reference to the store can call:

```java
store.add(origin, new HttpCookie("manual", "value"));
```

This call **does not go through `CookieManager.put`**, so it **does not trigger `CookiePolicy.shouldAccept`**. If an application shares the store with untrusted modules, they can inject cookies directly and bypass the acceptance policy on the input path you thought was protected.

To preserve trust boundaries:
- Do not expose a mutable CookieStore to components that are not authorized to modify state.
- If invariants must be enforced across all write paths, a custom store must enforce the relevant limits/rules itself or restrict callers of `add`.
- Do not assume injecting a custom CookiePolicy controls all access paths into the store.
- Clear/rotate the jar when the session boundary changes.

## 5. `CookieStore`: Storage and Lifecycle

The `java.net.CookieStore` interface has six methods:

```java
void add(URI uri, HttpCookie cookie);
List<HttpCookie> get(URI uri);
List<HttpCookie> getCookies();
List<URI> getURIs();
boolean remove(URI uri, HttpCookie cookie);
boolean removeAll();
```

These methods are not the HTTP layer; a custom store may use RAM, a database, or encrypted persistence depending on architecture, but **it must preserve the semantics**.

### 5.1. `add` and `get`

`add(uri,cookie)` saves a cookie to the store; `uri` can be used as the association source if the cookie has no Domain/Path. `get(uri)` retrieves cookies applicable to the URI or domain and must not return expired cookies. Java SE 26 `CookieStore` documents that `CookieManager` uses `add` for incoming responses and `get` for outgoing requests.

Other store methods:
- `getCookies()`: list of unexpired cookies in the store.
- `getURIs()`: URIs that have associated cookies.
- `remove(uri,cookie)`: removes one cookie.
- `removeAll()`: clears the entire jar; returns `true` if the store changed.

When writing your own CookieStore, you must handle:
1. Duplicate cookie identity according to name/domain/path semantics.
2. Expiration/Max-Age, never returning expired cookies.
3. Proper URI association and domain matching.
4. Thread safety when multiple requests share the client/jar.
5. Cookie count, size, TTL quotas, and eviction policy.
6. Persistence/encryption/permissions if you truly want to persist across runs.
7. Never logging raw authentication cookies.
8. `get`/`getCookies` must return data that does not let callers arbitrarily break invariants; the Javadoc states the returned lists are immutable.

**Do not place** a backing HashMap mutated concurrently by multiple threads without synchronization or a concurrency-safe design.

### 5.2. The Default Cookie Store Is In-Memory

`new CookieManager()` uses an internal JDK implementation stored in RAM. **It does not automatically write cookies to disk to survive process restarts.** If an application requires persistence (for example, a desktop HTTP client with a “remember session” option), you must implement or choose a CookieStore with sufficiently secure persistence.

Conversely, for backend services or isolated requests, a RAM-only cookie jar can be an advantage: it avoids accidentally persisting credentials across deploys/restarts. You still need to clear state promptly and bound lifetimes.

### 5.3. Expiration and Cleanup

`HttpCookie.setMaxAge` uses **seconds**:
- `>0`: lifetime measured from when the cookie is created/parsed, not an absolute timestamp.
- `0`: the cookie should be discarded immediately.
- `<0`: represents a session cookie under cookie semantics; in a Java app there is no browser shutdown event like in a web browser.

`CookieStore` is responsible for removing expired cookies. The fixture uses `new HttpCookie("expired","old"); expired.setMaxAge(0)`, adds it to the store, and checks that it is no longer in the list of valid cookies.

**Do not** expect `getMaxAge()` to count down every second: the Java class models the lifetime defined at creation/parse time, unlike dynamic “remaining time”. To check expiration, use `hasExpired()` or store rules.

### 5.4. Changing Policy and Clearing Everything

```java
manager.setCookiePolicy(CookiePolicy.ACCEPT_NONE);
manager.getCookieStore().removeAll();
```

This is the explicit way to stop accepting **new** cookies and remove **stored** ones. In a multi-tenant system, you must clear the specific tenant's jar; do not call `removeAll` on a shared global jar if you want to avoid affecting other sessions.

## 6. `HttpCookie`: Attributes Affecting Transmission

`HttpCookie` is the class holding a cookie's state. Parser example:

```java
HttpCookie session = HttpCookie.parse(
        "Set-Cookie: session=ok; Path=/api; Max-Age=3600; "
        + "Secure; HttpOnly"
).get(0);
```

| Attribute/API | Meaning | Risk if Misunderstood |
| --- | --- | --- |
| `getName()`, `getValue()` | Cookie name/value | Cookies can hold sessions/tokens; do not log carelessly |
| `getDomain()` | Domain allowed to receive the cookie | Do not treat an invalid Domain as trusted; avoid cross-tenant leaks |
| `getPath()` | Declared path scope | Path is **not** an authorization/security isolation boundary |
| `getSecure()` | Send only over a secure protocol such as HTTPS | Does not mean the server has mitigated all TLS vulnerabilities |
| `isHttpOnly()` | Has the HttpOnly attribute | A Java networking client is **not a browser JS sandbox** |
| `getMaxAge()` | Lifetime in seconds | Do not confuse seconds with milliseconds |
| `hasExpired()` | Whether the cookie has expired | Do not rely solely on stale list size |
| `getVersion()` | Version in Java's cookie model | Versioned headers may be quoted or include `$Version` |
| `getPortlist()` | Optional port-list constraint | Behavior may differ from modern browsers |
| `getDiscard()` | Discard/session policy | Do not replace manual lifecycle handling when using a custom store |

### 6.1. `Secure` Does Not Replace the HTTPS Requirement

With a `Secure` cookie, CookieManager should not send it over a plain `http:` URI. The fixture verifies:
- `https://service.example/api/items`: receives the stored secure cookie.
- `http://service.example/api/items`: the secure cookie is **not** sent.

However:
- If an application **uses only plaintext HTTP**, do not rely on CookieManager to make the connection secure.
- Cookies carrying secrets must be transmitted over valid HTTPS, and certificate verification must never be disabled.
- On local loopback, the fixture uses a cookie **without Secure** solely to demonstrate HTTP storage/sending mechanics. Do not copy this loopback configuration into a production login flow.

### 6.2. `HttpOnly` in a Java Client Differs from a Browser

In a browser, `HttpOnly` is defined to restrict cookie access from webpage JavaScript. However, `java.net.HttpCookie` is an object owned by **Java code**; a Java program can still read `cookie.getValue()` or `CookieStore.getCookies()`.

Therefore, **do not treat `isHttpOnly()==true` as a mechanism to hide tokens from all Java code**. It only represents an HTTP protocol cookie attribute. Process ownership, secrets management, logging, and code access must still be controlled.

### 6.3. `SameSite`: An Important Difference from Modern Browsers

**Java SE 26 `java.net.HttpCookie` has no standard `SameSite` getter/setter** in its documented public API. The class provides only **partial RFC 6265 support** and still carries many attributes from older cookie RFCs.

This means:
- You cannot assume `CookieManager` provides browser-grade behavior for `SameSite=Lax/Strict/None`.
- Do not treat `CookiePolicy.ACCEPT_ORIGINAL_SERVER` as a substitute for SameSite/CSRF protection.
- Do not invent `cookie.getSameSite()` in code targeting Java 17/26.
- If a product requires strict RFC 6265bis/modern browser semantics, evaluate an appropriate specialized library/policy layer and test against the actual target JDK/provider.

Similarly, the JDK API is not a full browser cookie jar with a public suffix list, cross-site partitioning, or all `__Host-` / `__Secure-` prefix rules. These are requirements to address if designing an HTTP client that interacts with untrusted content and multiple origins/tenants.

### 6.4. `Path` Does Not Replace Authorization

A cookie with `Path=/api` specifies a sending scope by URI path. It **does not** prevent another handler in the same origin from reading backend state, and does not protect data if the server has XSS/CSRF vulnerabilities. Path restriction helps reduce cookie exposure surface, not create an automatic security boundary between microservices/tenants.

## 7. Two Key Callback Methods: `put` and `get`

### 7.1. Receiving `Set-Cookie` via `put`

```java
CookieManager manager = new CookieManager();

URI responseOrigin =
        URI.create("https://app.example/auth/login");

Map<String, List<String>> responseHeaders = Map.of(
        "Set-Cookie",
        List.of("sid=abc; Path=/; Secure; HttpOnly; Max-Age=300")
);

manager.put(responseOrigin, responseHeaders);
```

Here:
- The URI reflects **the server that returned the response**.
- The Map reflects **the response headers**.
- The Manager parses each `Set-Cookie` and invokes the policy.
- Only accepted cookies enter the store.

This is a **snippet**, requiring `java.net.*` and `java.util.*` imports. An HTTPS URI here is just a data object; this code does not establish a TLS connection itself—certificate verification belongs to the HTTP/TLS client layer sending real requests.

### 7.2. Generating the `Cookie` Request Header via `get`

```java
Map<String, List<String>> nextHeaders = manager.get(
        URI.create("https://app.example/account"),
        Map.of()
);

List<String> cookieValues =
        nextHeaders.getOrDefault("Cookie", List.of());
```

The output header map may contain `Cookie` and/or `Cookie2` depending on implementation/versions. The Javadoc describes it as an immutable result map. **Never** send `Set-Cookie` as a request header: `Set-Cookie` is a response header, while `Cookie` is a request header.

In an integration test using `HttpClient.Builder.cookieHandler(manager)`, the HTTP client invokes the handler at the appropriate times. You **do not need** to call `put/get` manually for every HTTP request.

### 7.3. The Cookie Header Can Differ from Plain Text Format

The default CookieManager has a mechanism for representing versioned cookies. With the tested JDK, the header can contain:

```http
Cookie: $Version="1"; session="ok";$Path="/api";$Domain="service.example"
```

Do not hardcode that the header **always** contains `session=ok` (unquoted). In unit tests, you can inspect the cookie name/value in the model or accept both quoted and unquoted forms. A test failure caused by header formatting is not a sign that the cookie was rejected.

A `Set-Cookie` cookie may carry `Expires`, `Max-Age`, `Domain`, `Path`, `Secure`, `HttpOnly` attributes; this does not mean all of those attributes are echoed back in every `Cookie` request header under the same names.

## 8. `CookieHandler.setDefault` or `HttpClient.Builder.cookieHandler`?

### 8.1. Global Handler for `HttpURLConnection`

`CookieHandler.setDefault(...)` registers a system-wide cookie handler for HTTP URL stream handlers such as `HttpURLConnection`.

```java
CookieHandler.setDefault(
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER)
);
```

This is **global mutable state** in the JVM. A single change can affect many places sharing URLConnection, causing:
- Cross-service/tenant cookie leakage.
- Tests interfering with each other.
- Difficulty determining who is allowed to clear cookies or change policy.
- Loss of user session isolation.

Do not swap the global handler per request. If an application must use a global handler, configure it once at startup with a managed lifecycle.

### 8.2. Per-Client Cookie Manager for Java 11+ `HttpClient`

A cleaner approach with the modern HTTP client:

```java
CookieManager sessionCookies = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(sessionCookies)
        .connectTimeout(Duration.ofSeconds(5))
        .build();
```

`HttpClient.Builder.cookieHandler(CookieHandler)` selects a handler **for the constructed client**; there is no need to modify `CookieHandler.getDefault()`. Each tenant or logical session can have its own CookieManager to avoid sharing state.

**Important:** Not every HTTP client automatically uses the global `CookieHandler.setDefault`. For `java.net.http.HttpClient`, configure it via the builder if cookies are needed; do not assume a URLConnection global setting automatically applies to all clients.

### 8.3. Two Clients Against the Same Host with Different Cookie Jars

```text
HttpClient A --cookieHandler--> CookieManager A --> CookieStore A
       |                                       [sid=alpha]
       +------ GET /echo ------> same host

HttpClient B --cookieHandler--> CookieManager B --> CookieStore B
       |                                       [empty]
       +------ GET /echo ------> same host
```

If the server returns `Set-Cookie: sid=alpha` to Client A, **Client B does not have that cookie** when it has its own CookieManager. The hands-on demo verifies this using a loopback HTTP server and two real clients.

### 8.4. Redirects, Proxies, and Privacy

A cookie jar attached to a client can receive cookies from multiple hosts that the client visits (including redirects under the `followRedirects` policy). Do not let one jar act as a shared credential store across multiple customers on a multi-tenant backend. If a client accesses user-supplied URLs, you need SSRF prevention, TLS hostname validation, a redirect policy, and an origin allowlist **separate** from the cookie acceptance policy.

## 9. Building `CountingStore` to Clearly Observe the Boundary

An effective learning technique is to **wrap** the default store in a `CountingStore implements CookieStore` class and count:
- How many times the manager calls `add`.
- How many times the manager calls `get`.

Example:

```java
final class CountingStore implements CookieStore {
    private final CookieStore delegate =
            new CookieManager().getCookieStore();
    private final AtomicInteger additions = new AtomicInteger();

    @Override
    public void add(URI uri, HttpCookie cookie) {
        additions.incrementAndGet();
        delegate.add(uri, cookie);
    }

    // The get/getCookies/getURIs/remove/removeAll methods
    // must properly delegate the contract and appear in full
    // in the runnable program below.
}
```

The snippet above is **abbreviated and does not compile standalone** because it does not override all interface methods yet. The complete code is in the runnable demo file.

When `CookieManager.put` receives a cookie and the policy returns false, `CountingStore.add` is not called. When `CookieManager.get` builds outgoing headers, `CountingStore.get` is called. This lets us observe the **direction of control** directly rather than guessing from the final cookie count.

## 10. Java 17+ Demo with Real HTTP: 46 Checks

The `CookiePolicyStoreDemo.java` program executes two layers of checks:

**Layer A — Pure Java policy and store:**
- Default `CookieManager(null,null)` has an in-memory store and default original-server acceptance.
- `ACCEPT_ALL`, `ACCEPT_NONE`, and `ACCEPT_ORIGINAL_SERVER`.
- Custom policy accepting **only secure, HttpOnly, session cookies** from an expected HTTPS host.
- CountingStore tracking `add`/`get`.
- Stored cookies sent only to matching host/path/scheme; Secure cookies not sent over HTTP.
- Rejected cookies never reach `store.add`.
- Switching to `ACCEPT_NONE` does not purge old cookies and does not stop sending old cookies.
- Direct addition to the store can bypass the acceptance policy.
- Removing one cookie, removing all, and discarding `Max-Age=0` cookies.
- Observing that cookie headers may be quoted.

**Layer B — Loopback HTTP integration:**
- Java `HttpServer` opens a listener on loopback with an ephemeral port.
- `/login` endpoint returns `Set-Cookie`.
- `/echo` endpoint returns the raw `Cookie` request header or `(none)`.
- Two `HttpClient` instances with two separate `CookieManager` instances.
- A logs in, A automatically sends the cookie on the next request; B still has no cookie.
- Clear jar A; A's subsequent request has no cookie.
- `CookieHandler.getDefault()` remains unchanged with no global mutation.
- Finally, stop the HTTP server and shut down the executor.

**Fixture Security:** Plaintext HTTP runs only on **localhost** to test cookie state. No real passwords are used, no external network connections are made, and no cookies are saved to disk. The URIs `service.example/app.example/other.example` in the pure Java test layer **do not trigger real HTTP calls**. They serve only as inputs to `CookieManager.put/get`.

### 10.1. File `CookiePolicyStoreDemo.java`

Save all of the following code to a file named exactly `CookiePolicyStoreDemo.java`.


```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.CookieHandler;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.CookieStore;
import java.net.HttpCookie;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public final class CookiePolicyStoreDemo {
    private static int passed;
    static void check(String title, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + title);
        System.out.println("PASS " + title);
        passed++;
    }

    static final class CountingStore implements CookieStore {
        final CookieStore delegate = new CookieManager().getCookieStore();
        final AtomicInteger additions = new AtomicInteger();
        final AtomicInteger lookups = new AtomicInteger();

        @Override public void add(URI uri, HttpCookie cookie) {
            additions.incrementAndGet();
            delegate.add(uri, cookie);
        }
        @Override public List<HttpCookie> get(URI uri) {
            lookups.incrementAndGet();
            return delegate.get(uri);
        }
        @Override public List<HttpCookie> getCookies() {
            return delegate.getCookies();
        }
        @Override public List<URI> getURIs() {
            return delegate.getURIs();
        }
        @Override public boolean remove(URI uri, HttpCookie cookie) {
            return delegate.remove(uri, cookie);
        }
        @Override public boolean removeAll() {
            return delegate.removeAll();
        }
    }

    static final class RecordingPolicy implements CookiePolicy {
        final AtomicInteger inspected = new AtomicInteger();
        @Override public boolean shouldAccept(URI uri, HttpCookie cookie) {
            inspected.incrementAndGet();
            return "https".equalsIgnoreCase(uri.getScheme())
                    && "service.example".equalsIgnoreCase(uri.getHost())
                    && "session".equals(cookie.getName())
                    && cookie.getSecure() && cookie.isHttpOnly();
        }
    }

    static String cookieHeader(CookieManager manager, URI uri)
            throws IOException {
        Map<String, List<String>> headers = manager.get(uri, Map.of());
        return String.join("; ", headers.getOrDefault("Cookie", List.of()));
    }

    static boolean hasCookie(CookieManager manager, URI uri,
                             String name, String value) throws IOException {
        String header = cookieHeader(manager, uri);
        return header.contains(name + "=" + value)
                || header.contains(name + "=\"" + value + "\"");
    }

    static void reply(HttpExchange ex, int status, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        try (ex) {
            ex.getResponseHeaders().set("Content-Type",
                    "text/plain; charset=utf-8");
            ex.sendResponseHeaders(status, bytes.length);
            try (OutputStream out = ex.getResponseBody()) {
                out.write(bytes);
            }
        }
    }

    static HttpResponse<String> get(HttpClient client, URI url)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder(url)
                .timeout(Duration.ofSeconds(5))
                .GET().build();
        return client.send(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        URI origin = URI.create("https://service.example/api/login");
        URI samePath = URI.create("https://service.example/api/items");
        URI plainHttp = URI.create("http://service.example/api/items");
        URI otherPath = URI.create("https://service.example/public");
        URI anotherHost = URI.create("https://other.example/api/items");

        CookieManager defaults = new CookieManager(null, null);
        check("default-memory-store-present",
                defaults.getCookieStore() != null);
        check("initial-default-store-empty",
                defaults.getCookieStore().getCookies().isEmpty());

        defaults.put(URI.create("https://app.example/login"),
                Map.of("Set-Cookie",
                        List.of("id=first; Path=/; Max-Age=3600")));
        check("default-original-server-accepts",
                defaults.getCookieStore().getCookies().size() == 1);

        defaults.put(URI.create("https://app.example/login"),
                Map.of("Set-Cookie", List.of(
                        "cross=bad; Domain=other.example; Path=/")));
        check("default-original-server-rejects-foreign-domain",
                defaults.getCookieStore().getCookies().size() == 1);

        check("builtin-accept-all",
                CookiePolicy.ACCEPT_ALL.shouldAccept(origin,
                        new HttpCookie("x", "1")));
        check("builtin-accept-none",
                !CookiePolicy.ACCEPT_NONE.shouldAccept(origin,
                        new HttpCookie("x", "1")));
        HttpCookie matching = new HttpCookie("x", "1");
        matching.setDomain("service.example");
        check("builtin-original-server-accepts-domain",
                CookiePolicy.ACCEPT_ORIGINAL_SERVER.shouldAccept(
                        origin, matching));
        HttpCookie foreign = new HttpCookie("x", "1");
        foreign.setDomain("other.example");
        check("builtin-original-server-rejects-foreign",
                !CookiePolicy.ACCEPT_ORIGINAL_SERVER
                        .shouldAccept(origin, foreign));

        CountingStore store = new CountingStore();
        RecordingPolicy policy = new RecordingPolicy();
        CookieManager manager = new CookieManager(store, policy);
        check("injected-store-is-used",
                manager.getCookieStore() == store);

        manager.put(origin, Map.of("Set-Cookie",
                List.of("session=ok; Path=/api; Max-Age=3600; "
                        + "Secure; HttpOnly")));
        check("custom-policy-invoked-for-put",
                policy.inspected.get() == 1);
        check("accepted-cookie-reaches-store",
                store.additions.get() == 1
                        && store.getCookies().size() == 1);
        HttpCookie accepted = store.getCookies().get(0);
        check("parsed-secure-attribute", accepted.getSecure());
        check("parsed-httponly-attribute", accepted.isHttpOnly());
        check("parsed-path-attribute",
                "/api".equals(accepted.getPath()));
        check("parsed-positive-max-age", accepted.getMaxAge() > 0);
        check("allowed-request-sends-cookie",
                hasCookie(manager, samePath, "session", "ok"));
        check("secure-cookie-not-on-http",
                !hasCookie(manager, plainHttp, "session", "ok"));
        check("path-restricts-cookie",
                !hasCookie(manager, otherPath, "session", "ok"));
        check("other-host-does-not-receive-cookie",
                !hasCookie(manager, anotherHost, "session", "ok"));
        check("store-get-used-by-manager",
                store.lookups.get() >= 4);

        manager.put(origin, Map.of("Set-Cookie",
                List.of("tracking=bad; Path=/api; Secure; HttpOnly")));
        check("custom-policy-rejects-tracking-cookie",
                policy.inspected.get() == 2
                        && store.additions.get() == 1);
        manager.put(URI.create("http://service.example/api/login"),
                Map.of("Set-Cookie",
                        List.of("session=plain; Path=/api")));
        check("custom-policy-rejects-insecure-origin",
                policy.inspected.get() == 3
                        && store.additions.get() == 1);

        manager.setCookiePolicy(CookiePolicy.ACCEPT_NONE);
        check("changed-policy-does-not-purge-old-store",
                store.getCookies().size() == 1);
        check("accepted-cookie-still-sent-after-policy-change",
                hasCookie(manager, samePath, "session", "ok"));
        manager.put(origin, Map.of("Set-Cookie",
                List.of("fresh=reject; Path=/api; Max-Age=3600")));
        check("accept-none-rejects-new-cookie",
                store.getCookies().size() == 1
                        && store.additions.get() == 1);

        HttpCookie manual = new HttpCookie("manual", "added");
        manual.setPath("/api");
        manual.setSecure(true);
        store.add(origin, manual);
        check("direct-store-add-bypasses-put-policy",
                store.getCookies().size() == 2);
        check("manually-added-cookie-sent-despite-accept-none",
                hasCookie(manager, samePath, "manual", "added"));
        check("store-remove-one",
                store.remove(origin, manual));
        check("manual-cookie-no-longer-sent",
                !hasCookie(manager, samePath, "manual", "added"));

        manager.setCookiePolicy(CookiePolicy.ACCEPT_ALL);
        manager.put(origin, Map.of("Set-Cookie",
                List.of("tracking=accepted; Path=/api; Max-Age=3600")));
        check("accept-all-admits-new-cookie",
                store.getCookies().size() == 2
                        && cookieHeader(manager, samePath)
                                .contains("tracking=\"accepted\""));

        HttpCookie expired = new HttpCookie("expired", "old");
        expired.setMaxAge(0);
        store.add(origin, expired);
        check("expired-cookie-not-retained",
                store.getCookies().stream().noneMatch(HttpCookie::hasExpired));
        check("stored-uri-list-available",
                !store.getURIs().isEmpty());
        check("remove-all-changes-store",
                store.removeAll());
        check("store-empty-after-clear",
                store.getCookies().isEmpty());
        check("clear-stops-cookie-header",
                !hasCookie(manager, samePath, "session", "ok"));

        CookieHandler priorGlobal = CookieHandler.getDefault();
        ExecutorService workers = Executors.newFixedThreadPool(3);
        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 0),
                8);
        server.setExecutor(workers);
        server.createContext("/login", ex -> {
            ex.getResponseHeaders().add("Set-Cookie",
                    "sid=local-value; Path=/; Max-Age=300; HttpOnly");
            reply(ex, 200, "logged-in");
        });
        server.createContext("/echo", ex -> {
            String cookie = ex.getRequestHeaders().getFirst("Cookie");
            reply(ex, 200, cookie == null ? "(none)" : cookie);
        });
        server.start();
        try {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort());
            CookieManager jarA = new CookieManager();
            CookieManager jarB = new CookieManager();
            HttpClient a = HttpClient.newBuilder()
                    .cookieHandler(jarA)
                    .connectTimeout(Duration.ofSeconds(5))
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();
            HttpClient b = HttpClient.newBuilder()
                    .cookieHandler(jarB)
                    .connectTimeout(Duration.ofSeconds(5))
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();

            check("client-a-no-cookie-before-login",
                    "(none)".equals(get(a, base.resolve("/echo")).body()));
            check("client-b-no-cookie-before-login",
                    "(none)".equals(get(b, base.resolve("/echo")).body()));
            check("login-sets-cookie",
                    get(a, base.resolve("/login")).statusCode() == 200);
            check("client-a-cookie-stored",
                    jarA.getCookieStore().getCookies().size() == 1);
            check("client-a-sends-cookie",
                    get(a, base.resolve("/echo")).body()
                            .contains("local-value"));
            check("client-b-still-isolated",
                    "(none)".equals(get(b, base.resolve("/echo")).body()));
            check("client-b-store-remains-empty",
                    jarB.getCookieStore().getCookies().isEmpty());
            check("per-client-builder-no-global-mutation",
                    CookieHandler.getDefault() == priorGlobal);
            check("client-a-remove-all",
                    jarA.getCookieStore().removeAll());
            check("client-a-after-clear-no-cookie",
                    "(none)".equals(get(a, base.resolve("/echo")).body()));
            check("real-http-loopback-only",
                    server.getAddress().getAddress().isLoopbackAddress());
        } finally {
            server.stop(1);
            workers.shutdownNow();
        }
        System.out.println("passed=" + passed);
    }
}
```

### 10.2. Compiling and Running

In the directory containing `CookiePolicyStoreDemo.java`, using JDK 17+:

```bash
javac --release 17 --add-modules jdk.httpserver -encoding UTF-8 CookiePolicyStoreDemo.java
java --add-modules jdk.httpserver CookiePolicyStoreDemo
```

`jdk.httpserver` serves only the **loopback test endpoints** in the integration section; the CookieManager/CookiePolicy/CookieStore/HttpCookie classes are in `java.base`, and `HttpClient` is in `java.net.http`. For a JPMS project with a named module and code using all three groups, `module-info.java` needs:

```java
module example.cookies {
    requires jdk.httpserver;
    requires java.net.http;
}
```

This is a **module declaration snippet**, not another program. The main example file does not declare a package/module so it can run simply on the classpath; if moving to a named module, place the class in a package and build according to the module layout.

### 10.3. Verified Stdout on OpenJDK 24

```text
PASS default-memory-store-present
PASS initial-default-store-empty
PASS default-original-server-accepts
PASS default-original-server-rejects-foreign-domain
PASS builtin-accept-all
PASS builtin-accept-none
PASS builtin-original-server-accepts-domain
PASS builtin-original-server-rejects-foreign
PASS injected-store-is-used
PASS custom-policy-invoked-for-put
PASS accepted-cookie-reaches-store
PASS parsed-secure-attribute
PASS parsed-httponly-attribute
PASS parsed-path-attribute
PASS parsed-positive-max-age
PASS allowed-request-sends-cookie
PASS secure-cookie-not-on-http
PASS path-restricts-cookie
PASS other-host-does-not-receive-cookie
PASS store-get-used-by-manager
PASS custom-policy-rejects-tracking-cookie
PASS custom-policy-rejects-insecure-origin
PASS changed-policy-does-not-purge-old-store
PASS accepted-cookie-still-sent-after-policy-change
PASS accept-none-rejects-new-cookie
PASS direct-store-add-bypasses-put-policy
PASS manually-added-cookie-sent-despite-accept-none
PASS store-remove-one
PASS manual-cookie-no-longer-sent
PASS accept-all-admits-new-cookie
PASS expired-cookie-not-retained
PASS stored-uri-list-available
PASS remove-all-changes-store
PASS store-empty-after-clear
PASS clear-stops-cookie-header
PASS client-a-no-cookie-before-login
PASS client-b-no-cookie-before-login
PASS login-sets-cookie
PASS client-a-cookie-stored
PASS client-a-sends-cookie
PASS client-b-still-isolated
PASS client-b-store-remains-empty
PASS per-client-builder-no-global-mutation
PASS client-a-remove-all
PASS client-a-after-clear-no-cookie
PASS real-http-loopback-only
passed=46
```

**Actual Results:** Compiled with `javac --release 17 --add-modules jdk.httpserver` on OpenJDK 24: PASS. Executed with `java --add-modules jdk.httpserver`: **46/46 checks PASS**. The tests use fixed names and do not print random ports or timestamps so the output stays deterministic.

### 10.4. Explaining the 46 Results by Group

| Group | Representative Assertions | Meaning |
| --- | --- | --- |
| Defaults | `default-memory-store-present`, `default-original-server-accepts` | CookieManager needs no custom store; default policy accepts only matching origin |
| Domain rejection | `default-original-server-rejects-foreign-domain` | Does not store cookies with Domain from another host when using original-server |
| Built-ins | `builtin-accept-*` | Acceptance/rejection policies are separate from storage |
| Custom policy | `custom-policy-invoked-for-put` | Callback is invoked when processing `Set-Cookie` |
| Store delegation | `accepted-cookie-reaches-store`, `store-get-used-by-manager` | Store saves only accepted cookies and participates in outgoing lookups |
| Cookie attributes | `parsed-secure-attribute`, `parsed-httponly-attribute`, `parsed-path-attribute` | Parser populates attributes into HttpCookie |
| Outbound | `allowed-request-sends-cookie`, `secure-cookie-not-on-http` | Cookie sending depends on URI/protocol |
| Scoping | `path-restricts-cookie`, `other-host-does-not-receive-cookie` | Does not send cookies indiscriminately to any host/path |
| Rejection | `custom-policy-rejects-*` | Cookies failing policy do not enter the store |
| Policy change | `changed-policy-does-not-purge-old-store` | Changing policy does not remove existing cookies |
| Stored-cookie replay | `accepted-cookie-still-sent-after-policy-change` | Old cookies continue to be sent if still valid |
| Direct store bypass | `direct-store-add-bypasses-put-policy` | A mutable store must have ownership/trust boundaries |
| Cleanup | `store-remove-one`, `remove-all-changes-store` | Clear state explicitly |
| Expiration | `expired-cookie-not-retained` | Max-Age=0 is not kept in the active list |
| HTTP integration | `login-sets-cookie`, `client-a-sends-cookie` | CookieHandler is invoked automatically by HttpClient |
| Jar isolation | `client-b-still-isolated`, `client-b-store-remains-empty` | Two clients do not share sessions |
| Global scope | `per-client-builder-no-global-mutation` | No need to mutate the process-wide CookieHandler |
| Resource management | `real-http-loopback-only` | HTTP test is not exposed to the Internet; server stopped in `finally` |

**A testing nuance:** `CookiePolicy.ACCEPT_ORIGINAL_SERVER.shouldAccept(uri, cookie)` when called directly with an `HttpCookie` lacking a Domain can return false; when testing the `CookieManager.put` flow with a host-only `Set-Cookie` from the right source, the manager accepts it. This is why we do not draw false assertions about the default policy from an incomplete cookie object.

## 11. Choosing Policies for Application Use Cases

### 11.1. Stateless API Client

If an application uses `Authorization: Bearer ...` tokens or explicit per-request authentication and does not need cookies:

```java
CookieManager noCookieJar =
        new CookieManager(null, CookiePolicy.ACCEPT_NONE);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(noCookieJar)
        .build();
```

Or omit configuring a cookie handler on the client when the protocol needs no cookies. `ACCEPT_NONE` makes clear the intent not to store new cookies; if the jar previously held data, you must still clear state.

### 11.2. Client Dedicated to One HTTPS Partner

A custom `CookiePolicy` can restrict:
- HTTPS scheme.
- Validated exact/allowlisted host.
- Allowed cookie names.
- Required attributes such as `Secure`, `HttpOnly`.
- Application-appropriate path.

However, you must **keep policy and request routing separate**: a cookie acceptance policy is not a way to block a client from sending HTTP requests to an unknown host. Use expected endpoint configuration, hostname validation, SSRF protection, redirect policy, and TLS certificate validation at the HTTP layer.

### 11.3. Multi-Tenant Backend

Do not use **one** singleton CookieManager for all users of a service if cookies hold user sessions. Instead:
- One jar per logical session, tenant, or authenticated context, depending on the model.
- Clear lifecycle scope and clean up on logout/session expiry.
- Do not log raw cookie values, even in HTTP client DEBUG logs.
- Do not retry/replay requests with cookies from another user.
- Measure cookie counts/total bytes/expiry and enforce quotas.
- Separate staging/production and host allowlists.

### 11.4. Desktop Client Needing Persistence

You may need a custom CookieStore that persists to disk, but do not write naive persistence:
- Encrypt at rest if cookies contain bearer tokens, keeping secrets outside the file.
- Set restrictive file permissions.
- Handle corruption and version migration.
- Respect domain/path/secure/maxAge/expiry semantics when reloading.
- Use bounded retention and user-initiated clear.
- Synchronize access when the app runs multiple concurrent HTTP requests.
- Do not load cookies without origin/trust context from untrusted files.

In particular, a previously persisted cookie may no longer be valid after a user logs out or rotates credentials. Persistence does not mean permanent session validity.

## 12. Current Security Considerations

### 12.1. Session Cookies Can Leak Even with HttpOnly=true in the Model

`HttpOnly` helps browsers prevent JavaScript from reading a cookie, but in Java client code, any component holding `CookieManager.getCookieStore()` can still read its value. Therefore:
- Control access to the cookie jar.
- Avoid logging raw HTTP `Cookie`/`Set-Cookie` headers.
- Do not include cookie values in exception messages or telemetry.
- Use HTTPS and proper endpoint trust.
- Do not treat a cookie as sole proof for request authorization unless the server session verifies it.

### 12.2. CookiePolicy Is Not a SameSite/CSRF Engine

Browser `SameSite` serves cross-site navigation/request contexts. `CookiePolicy.shouldAccept` inspects only the response URI and `HttpCookie`; it is not a comprehensive browser-origin security model.

For web apps needing CSRF protection, you still need:
- CSRF tokens / Origin validation or an equivalent appropriate mechanism.
- Server/browser-layer SameSite cookies according to policy.
- XSS prevention and secure session handling.
- Do not assume CORS replaces CSRF protection in all scenarios.

If a Java HTTP client acts in place of a browser, you must define the needed security policy yourself; do not assume the Java cookie jar handles every case like Chrome/Firefox.

### 12.3. Domain and Public Suffixes

A modern client must avoid accepting cookies set for a public suffix or a domain not owned by the issuer. `ACCEPT_ORIGINAL_SERVER` checks cookie-to-origin/domain association at the Java API level, but you should not assume it enforces the full Public Suffix List and browser-grade RFC 6265bis rules.

For a system with multiple organizations/hosts:
- Connect only to hosts on allowed destinations.
- Do not accept arbitrary custom Domains from untrusted sources.
- Do not take a hostname from untrusted input and use it to broaden cookie acceptance permissions.
- Check DNS rebinding/redirects/URL parsing if the client fetches user-submitted URLs.
- Bind cookie jars to the tenant/request context; do not use a shared singleton.

### 12.4. Cookie Prefixes in the Web Ecosystem

Web cookies have conventions such as `__Host-` and `__Secure-`, along with Secure/Path/Domain requirements in browsers and servers. JDK `HttpCookie` has no dedicated API enforcing all prefix rules, so custom Java clients must test or enforce the rules themselves when the protocol relies on them.

Do not assume that because a cookie is named `__Host-session`, Java automatically proves it was issued by a valid HTTPS origin.

### 12.5. Header Injection and Invalid Cookies

Do not concatenate `Cookie: ` + raw user input, do not use `Set-Cookie` values as raw log fields, and do not permit newline/header injection across network boundaries. Use `HttpCookie.parse` and `CookieManager`, while still testing malformed inputs, header counts, sizes, and error handling. `HttpCookie.parse` can throw `IllegalArgumentException` on syntactically invalid cookies.

### 12.6. Changing Policy and Concurrent Requests

`setCookiePolicy` is not a transaction capable of rolling back in-flight requests. If an application is sending requests concurrently:
- A response may already have reached `put` before the policy was changed.
- CookieStore may be read/written by multiple threads.
- Clearing the store may race with a request whose headers were already constructed.
- Logout requires invalidating the **server-side session**, not only clearing client cookies.

Therefore, dynamic policy changes need proper lifecycle/synchronization; it is better to create a **new client with a new CookieManager** for a new session/boundary.

## 13. Designing a Custom CookieStore with Proper Responsibilities

If you need a custom implementation, note the interface:

```java
public interface CookieStore {
    void add(URI uri, HttpCookie cookie);
    List<HttpCookie> get(URI uri);
    List<HttpCookie> getCookies();
    List<URI> getURIs();
    boolean remove(URI uri, HttpCookie cookie);
    boolean removeAll();
}
```

This is a summary of the **API signature**, not an executable class. Beyond implementing every method:

**Stored Data**
- Cookie keys must be consistent by domain/path/name (according to the store's rules).
- Persist creation/expiry metadata accurately.
- Avoid serialization bugs that unintentionally make session cookies persistent.
- Do not treat URI association as the only way to determine domain/host matching.

**Concurrency**
- Ensure thread safety across `add/get/remove/removeAll`.
- Do not return a mutable live list that lets callers modify state outside the API.
- If returning mutable `HttpCookie` objects, consider defensive copies so shared mutation cannot alter policy/data.
- Enforce quotas, cleanup, and backend storage protection in case an untrusted host sends many `Set-Cookie` headers.

**Observability**
- Count accepted/rejected cookie **names/counts** rather than logging values.
- Log policy version, tenant scope, and callback duration.
- Do not log session IDs.
- Test with path/host/secure/expiry and malformed attributes.

**Access Control**
- Only trusted components should hold a direct reference to a mutable CookieStore.
- Policy is a layer **before storage**; if the store is called directly, nothing automatically invokes the policy unless the store implements it itself.

## 14. Common Mistakes to Avoid

**1. Assuming CookiePolicy governs every outbound cookie send.**  
False: `CookieManager.put` uses the policy to accept incoming cookies; `get` reads the store and applies cookie attributes.

**2. Calling `setCookiePolicy(ACCEPT_NONE)` to log out.**  
It does not delete existing cookies. Use `removeAll` and invalidate the server-side session.

**3. Using `ACCEPT_ALL` indiscriminately across all internet sources.**  
Overly permissive policy; requires trust-boundary/domain/HTTPS rules and quotas.

**4. Thinking `new CookieManager(null, null)` stores nothing.**  
It uses an in-memory store and the default original-server policy.

**5. Adding a cookie directly via `getCookieStore().add` and expecting the acceptance policy to run.**  
No. Direct store writes bypass `CookieManager.put`.

**6. Sharing one global CookieManager across user sessions.**  
Risk of cross-user cookie leakage.

**7. Assuming `CookieHandler.setDefault` automatically applies to every Java HTTP client.**  
`HttpClient` has its own `cookieHandler` builder option; configure it explicitly when needed.

**8. Assuming every HttpClient has a persistent cookie jar by default.**  
Without a configured cookie handler, do not assume the client retains cookies like a browser.

**9. Copying cookie names/values from `Set-Cookie` and sending that header back verbatim.**  
Responses use `Set-Cookie` and requests use `Cookie`; let the handler manage the protocol properly.

**10. Matching literal `session=abc` in a versioned header.**  
It may be quoted as `session="abc"` alongside `$Version`/`$Path`.

**11. Thinking a `Secure` cookie automatically upgrades HTTP to HTTPS.**  
No. The Secure flag governs cookie sending; TLS remains the HTTP connection's responsibility.

**12. Thinking `HttpOnly` hides the value from Java code.**  
No. Java code holding the cookie jar can still call `HttpCookie.getValue()`.

**13. Using `Path` as an access-control boundary.**  
Path scope does not replace server-side authorization.

**14. Expecting `HttpCookie.getSameSite()` to exist in Java 17/26.**  
There is no such public method in the current API.

**15. Treating CookieManager as a browser-grade RFC 6265bis SameSite/PSL/partitioned cookie engine.**  
The JDK docs state `HttpCookie` supports RFC 6265 partially; add custom policy layers if required.

**16. Failing to manage Max-Age/Expires/expiry.**  
Expired cookies must not be returned; custom stores must implement this properly.

**17. Confusing `Max-Age` seconds with milliseconds.**  
Causes sessions to live far too long or expire prematurely.

**18. Saving cookies to a plaintext file.**  
Session tokens can be bearer credentials; encryption/permissions/retention matter.

**19. Returning a mutable backing List directly from CookieStore.**  
Violates the contract and enables data races or unauthorized state mutation.

**20. Using an unsynchronized HashMap with a multi-threaded HttpClient.**  
Can drop cookies, corrupt state, or leak data.

**21. Putting multiple tenants in one jar and trying to separate them only by cookie Path.**  
Path is not a tenant identity; use separate jars.

**22. Allowing redirects to untrusted hosts while keeping broad cookies.**  
Separate HTTP redirect/origin policies are required.

**23. Not testing host/path/scheme when verifying cookies.**  
Checking store size alone is not enough to prove cookies are not sent to the wrong target.

**24. Not testing policy changes between two requests.**  
It is easy to mistakenly believe changing policy clears old cookies.

**25. Not testing logout/clearing the cookie store.**  
Stale credentials may continue to be sent.

**26. Only mocking CookieManager without testing HTTP integration.**  
Easy to miss automatic handling between `Set-Cookie` and `Cookie`.

**27. Calling `shouldAccept` directly with an HttpCookie missing Domain and concluding `put` behaves identically.**  
CookieManager supplies URI context and parses the cookie header.

**28. Testing Java cookies as if running JavaScript in a browser.**  
Different security model and SameSite/HttpOnly boundaries.

**29. Logging all request headers when `Cookie`/`Authorization` are present.**  
Easily leaks sessions or access tokens.

**30. Assuming `ACCEPT_ORIGINAL_SERVER` alone provides CSRF/XSS protection.**  
No. It is an acceptance rule, not a browser security engine.

## 15. Project Adoption Checklist

- [ ] Determine whether cookies are needed; omit the cookie handler if stateless.
- [ ] Create a separate CookieManager per authenticated session/tenant when needed.
- [ ] Choose an explicit CookiePolicy; do not use `ACCEPT_ALL` merely for convenience.
- [ ] Validate HTTPS/host/name/attributes in custom acceptance policies.
- [ ] Do not treat policy as an outbound firewall.
- [ ] Store in-memory unless persistence is genuinely required.
- [ ] If using a custom store, implement expiration, matching, quotas, and thread safety.
- [ ] Do not expose a direct mutable store to untrusted code.
- [ ] Use `HttpClient.Builder.cookieHandler(...)` to isolate clients.
- [ ] Do not change `CookieHandler.setDefault` per user/request.
- [ ] Attach separate request timeout/redirect/SSRF and TLS policies.
- [ ] Use `remove/removeAll` and invalidate the server session on logout.
- [ ] Test that `Secure` cookies are not sent over HTTP and verify Path/Domain restrictions.
- [ ] Test `Set-Cookie` and `Cookie` end-to-end on loopback.
- [ ] Test that cookie jar A is not visible to client B.
- [ ] Test that switching policy to `ACCEPT_NONE` does not purge existing state.
- [ ] Understand that Java `HttpCookie` does not provide full browser `SameSite` policy.
- [ ] Do not log raw `Cookie`/`Set-Cookie` headers or cookie values.
- [ ] When upgrading the JDK, run integration tests against the actual production runtime/provider.

## 16. Self-Check Questions

**1. What responsibilities does `CookieManager` separate?**  
`CookiePolicy` decides whether to accept cookies; `CookieStore` stores, looks up, and removes cookies.

**2. On which side of communication is the CookiePolicy callback invoked?**  
Typically when `CookieManager.put` processes `Set-Cookie` received from a **response**.

**3. What happens if the policy returns false?**  
The cookie is not passed by `CookieManager` to `CookieStore.add` during the `put` flow.

**4. What does `CookieManager.get` do?**  
Generates outgoing cookie-related request headers based on the store and matching URI.

**5. What are the defaults of `new CookieManager()`?**  
An in-memory CookieStore and `ACCEPT_ORIGINAL_SERVER`.

**6. Does `new CookieManager(null,null)` mean “store nothing”?**  
No; it is equivalent to the default manager.

**7. Does `setCookiePolicy(ACCEPT_NONE)` delete old cookies?**  
No.

**8. What should you call to delete all old cookies?**  
`manager.getCookieStore().removeAll()`; for logout, you must also invalidate the server session.

**9. Does calling `store.add` directly check CookiePolicy?**  
Not automatically.

**10. Why shouldn't you compare raw `Cookie` headers against a single fixed string?**  
Versioned cookies can include quotes or metadata such as `$Version`.

**11. Should a `Secure` cookie be sent over an `http` URI?**  
Under secure-transport policy it must not; the fixture verifies it is not sent in tests.

**12. Does `HttpOnly` prevent Java code from reading the cookie value?**  
No.

**13. Does `SameSite` have a public getter/setter on current `java.net.HttpCookie`?**  
No.

**14. What is used to configure cookies on the modern Java HttpClient?**  
`HttpClient.newBuilder().cookieHandler(manager)`.

**15. Should one CookieManager be shared across all tenants?**  
No, if cookies carry session/identity; isolation is required.

**16. Should `CookieStore.getCookies()` return expired cookies?**  
No. The contract specifies the list of unexpired cookies.

**17. Does a strict CookiePolicy replace TLS hostname verification?**  
No; they are two completely different layers of protection.

**18. Does a cookie `Path` replace authorization?**  
No.

**19. If you want cookies to persist across JVM restarts, is the built-in memory store enough?**  
No. A store supporting persistence and security is required.

**20. Why is testing with a real `HttpClient` and `HttpServer` valuable?**  
It verifies the automatic flow `Set-Cookie` → jar A → next request `Cookie`, along with jar B isolation.

**21. Does 46/46 PASS prove all browser cookie semantics?**  
No; it tests JDK 24 on the selected inputs. Applications must still manage security and modern cookie rules separately.

## 17. Current Java SE 26 Documentation

- [Java SE 26 — `CookieManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieManager.html): separating CookiePolicy and CookieStore, constructors, `get`/`put`, default policy.
- [Java SE 26 — `CookiePolicy`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookiePolicy.html): `shouldAccept`, `ACCEPT_ALL`, `ACCEPT_NONE`, `ACCEPT_ORIGINAL_SERVER`.
- [Java SE 26 — `CookieStore`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieStore.html): storing/looking up/removing, expired cookie handling, contract for custom stores.
- [Java SE 26 — `HttpCookie`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/HttpCookie.html): domain/path/secure/HttpOnly/maxAge/version, partial RFC 6265 support.
- [Java SE 26 — `CookieHandler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieHandler.html): get/put callbacks and global default for URL protocol handlers.
- [Java SE 26 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): per-client `cookieHandler(CookieHandler)`.
- [Java SE 26 — `HttpServer`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): loopback integration test server.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): the cookie specification that Java `HttpCookie` documents as only partially supported.

**Summary:** In Java, **`CookieManager` connects two distinct concepts**: `CookiePolicy` decides **whether a cookie is accepted during `put`**, while `CookieStore` stores and supplies cookies for subsequent requests. **Changing the policy does not delete old cookies**, and **writing directly to the store bypasses the policy**. Use a separate cookie jar for each HTTP client/session, apply separate TLS and host policies, manage cleanup/expiry, and do not confuse the Java networking cookie model with browser-grade SameSite/CSRF security.
