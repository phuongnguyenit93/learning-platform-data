# Cookies and Networking: CookieHandler and Integration with the Modern HTTP Client

## Learning Objectives

HTTP is a per-request/response protocol; the protocol itself does not automatically turn two requests into a **login session**. When a server needs to maintain state such as a session, language preference, shopping cart, or authentication state, it can send **`Set-Cookie`** in the response. On a matching subsequent request, the client sends **`Cookie`** so the server recognizes that state.

In Java, the **`java.net.CookieHandler`**, **`CookieManager`**, **`CookieStore`**, **`CookiePolicy`**, and **`HttpCookie`** APIs remain supported. With the modern HTTP client **`java.net.http.HttpClient`** (available since Java 11), cookie integration is configured **explicitly via `HttpClient.newBuilder().cookieHandler(...)`**, without manually concatenating Cookie headers and without relying on a JVM-wide configuration variable.

This lesson focuses on **cookie management mechanics, HttpClient integration, state isolation, cookie sending scope, session lifecycle, security, and current limitations**. After completing it, you will be able to:

1. Distinguish the **`Set-Cookie`** response header from the **`Cookie`** request header.
2. Explain the role of `CookieHandler.get(...)` and `CookieHandler.put(...)`: retrieving cookies for a URI and recording cookies from a response.
3. Understand how `CookieManager` combines **`CookieStore`** (storage) and **`CookiePolicy`** (acceptance/rejection rules).
4. Use **`CookiePolicy.ACCEPT_ORIGINAL_SERVER`** and `ACCEPT_NONE`, and know when not to choose `ACCEPT_ALL`.
5. Create **an HttpClient with dedicated cookie state** via its builder; do not confuse it with `CookieHandler.setDefault()`.
6. Share state **intentionally** when two `HttpClient` instances share one CookieManager; isolate state across different users/tenants.
7. Inspect `HttpCookie.getName/getPath/isHttpOnly/getSecure/getMaxAge/hasExpired` and clear state via `CookieStore.remove/removeAll`.
8. Understand **Domain, Path, Max-Age, Expires, Secure, HttpOnly, SameSite**, and know which attributes are **not guaranteed to be handled like a browser by Java CookieManager**.
9. Avoid relying on a fixed raw `Cookie` string representation across JDKs/providers—fields such as `$Version`, `$Path`, and `$Domain` may appear.
10. Run a **Java 17+** example using a self-hosted loopback server and multiple HttpClients to verify login, path scope, shared manager, no-cookie client, accept-none, and logout.
11. Avoid leaking session cookies through logs, uncontrolled redirects, mistaking cookies for authorization, or sharing a session store across users.
12. Design tests for cookie expiration, cleanup, TLS, concurrency, redirects, and CSRF/cross-site semantics.

**Version Scope:** This lesson uses current APIs in `java.base`, `java.net.http`, and `jdk.httpserver`; the program was **compiled with `javac --release 17` and run on OpenJDK 24.0.2**. Where behavior can vary across JDKs, the lesson explicitly states what to test instead of extrapolating from one runtime to all runtimes. It does not rely on legacy protocols or APIs as implementation guidance.

---

## 1. What Is a Cookie and What Must an HTTP Client Do?

A simple exchange example:

~~~http
GET /login HTTP/1.1
Host: example.test
~~~

The server can respond:

~~~http
HTTP/1.1 200 OK
Set-Cookie: SID=opaque-session-id; Path=/api; Max-Age=600; Secure; HttpOnly; SameSite=Lax
Content-Type: text/plain; charset=UTF-8

login-ok
~~~

When sending a subsequent request to a URL matching scheme, host/domain, path, and other conditions, the client can add:

~~~http
GET /api/profile HTTP/1.1
Host: example.test
Cookie: SID=opaque-session-id
~~~

**The example above illustrates HTTP with a Secure cookie; to actually transmit a Secure cookie, the request URI must use HTTPS.** The `SID=...` header is just one modern formatting example: a Java implementation may add other cookie-protocol-style fields depending on cookie version and provider. **Do not compare the raw Cookie header verbatim** when business logic only needs to verify that the session was sent within the right scope.

### 1.1. Distinguishing `Set-Cookie` and `Cookie`

| Header | Sender | Role |
| --- | --- | --- |
| **`Set-Cookie`** | Server → client | Instructs the client to store/replace/delete a cookie with attributes |
| **`Cookie`** | Client → server | Sends cookie name/value pairs applicable to the request |
| `Authorization` | Client → server | A different authentication mechanism, not synonymous with cookies |
| Multiple `Set-Cookie` headers | Server → client | Can set multiple distinct cookies |
| `Cookie` on a request | Client → server | Can carry multiple cookies |

**`Set-Cookie` is not a header for the client to echo verbatim on requests.** Attributes such as `Path`, `HttpOnly`, `Secure`, and `Max-Age` are storage/sending metadata, not simple session value pairs normally sent back as-is.

### 1.2. A Cookie Value Does Not Prove Identity by Itself

A session cookie normally holds **an opaque token**, mapped to a session authenticated and managed by the server. The server must:

- Verify that the token is valid, unexpired, and unrevoked.
- Map the token to the appropriate user/tenant/session.
- Check resource access permissions on every request.
- Protect the session against fixation, hijacking, replay, and CSRF per the application model.
- Never treat the mere presence of `Cookie: SID=...` from a client as absolute proof that the client is authorized to perform every action.

Cookies are only a state transport mechanism; **authentication and authorization remain the server's security responsibility**.

---

## 2. Java Architecture: `CookieHandler` → `CookieManager` → `CookieStore/Policy`

~~~text
                    HttpClient
           (java.net.http, Java 11+)
                         │
       Builder.cookieHandler(handler)
                         │
                         ▼
                CookieHandler
                  get() / put()
                         ▲
                         │ extends
                         │
                   CookieManager
                    │        │
                    ▼        ▼
               CookieStore  CookiePolicy
                   │          │
                   ▼          ▼
               HttpCookie   ACCEPT_ORIGINAL_SERVER
               + URI          ACCEPT_NONE
               + expiry       ACCEPT_ALL
                              custom policy
~~~

### 2.1. `CookieHandler` Is a Behavioral Contract via an Abstract Class

~~~java
import java.net.CookieHandler;
~~~

`CookieHandler` is an **abstract class**; a provider must implement two methods:

~~~java
// ILLUSTRATIVE API SIGNATURES, not a standalone class.
Map<String, List<String>> get(
        URI uri,
        Map<String, List<String>> requestHeaders) throws IOException;

void put(
        URI uri,
        Map<String, List<String>> responseHeaders) throws IOException;
~~~

- **`get(uri, requestHeaders)`**: called when the client wants the cookie headers applicable to a URI.
- **`put(uri, responseHeaders)`**: called to process response headers such as `Set-Cookie` and update the cookie store.

An implementation must enforce rules for scope, expiration, header handling, and concurrency. In most applications, use `CookieManager` rather than writing a handler from scratch.

### 2.2. `CookieManager` Has Two Distinct Parts Not to Confuse

~~~java
CookieManager manager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
~~~

When `CookieStore` is `null`, `CookieManager` uses the JDK's **default in-memory store**. When `CookiePolicy` is `null`, the default is `ACCEPT_ORIGINAL_SERVER`.

**CookieStore stores accepted cookies. CookiePolicy decides whether to accept a cookie returned by the server.** Acceptance policy does not replace the conditions for selecting cookies when sending a request.

~~~java
CookieManager noCookies = new CookieManager(
        null, CookiePolicy.ACCEPT_NONE);
~~~

In the demo, `ACCEPT_NONE` lets us observe that responses still arrive, yet cookies are not saved for subsequent requests.

### 2.3. `CookiePolicy` and Trust Levels

| Policy | Meaning | When |
| --- | --- | --- |
| `ACCEPT_ORIGINAL_SERVER` | Accepts only cookies from the original server per JDK rules | Baseline choice; other security policies are still needed |
| `ACCEPT_NONE` | Rejects cookies | Stateless client or endpoints that do not need cookies |
| `ACCEPT_ALL` | Accepts every cookie per the policy hook | Requires strong privacy/security consideration; do not use by default |
| Custom CookiePolicy | Can inspect URI, domain, name, etc. | When there is a specific contract and thorough testing |

`ACCEPT_ORIGINAL_SERVER` **is not equivalent to a modern browser with full Public Suffix List, SameSite, cookie prefixes, and complete RFC 6265bis rules**. The JDK docs for `HttpCookie` note only **partial** RFC 6265 support. Do not treat it as a browser cookie engine enforcing all cross-site restrictions.

### 2.4. `CookieStore` Is Not Automatically a Persistent Database

~~~java
CookieStore store = manager.getCookieStore();
List<HttpCookie> entries = store.getCookies();
~~~

`getCookies()` returns **unexpired** cookies. The default store is **in-memory**; it does not save to files automatically, sync with browser profiles, or survive process restarts. If persistence is needed, provide a **custom CookieStore** with protection/serialization/expiry/locking and cleanup policies.

Operations:

~~~java
// ILLUSTRATIVE SNIPPET with an already created manager.
CookieStore store = manager.getCookieStore();
store.getCookies();  // Read list of unexpired cookies.
store.get(URI.create("https://api.example.test/orders"));
store.removeAll();   // Remove all cookies in this store.
~~~

**Do not directly mutate the list returned by `getCookies()`/`get(URI)`.** JDK 26 clarifies that lists from the in-memory store are immutable. To delete cookies, use `CookieStore.remove(uri, cookie)` or `removeAll()`. Even on other runtimes, use the mutation APIs rather than assuming a returned list view is modifiable.

### 2.5. `HttpCookie` Is a Cookie Object, Not a JWT/Session Validator

~~~java
// ILLUSTRATIVE SNIPPET.
HttpCookie cookie = new HttpCookie("SID", "opaque-token");
cookie.setPath("/api");
cookie.setSecure(true);
cookie.setHttpOnly(true);
cookie.setMaxAge(600);

String name = cookie.getName();
boolean secure = cookie.getSecure();
boolean httpOnly = cookie.isHttpOnly();
boolean expired = cookie.hasExpired();
~~~

`HttpCookie` provides APIs for **name, value, domain, path, secure, httpOnly, maxAge, discard, version**. It does not verify whether a cookie value is valid or whether the underlying token has been revoked.

---

## 3. Integrating with Modern `java.net.http.HttpClient`

### 3.1. Recommended Path: Per-Client Configuration

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

CookieManager cookieManager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookieManager)
        .build();
~~~

`HttpClient.Builder.cookieHandler(CookieHandler)` supplies a handler for that specific client. When the client handles a response, the cookie handler can store `Set-Cookie`; when sending another request, it can select matching cookies and add request cookie headers.

**Reuse the HttpClient** across requests within the same service/session scope rather than creating a new client per request, because HttpClient manages its own connection reuse and resources.

### 3.2. Is a Handler Configured?

~~~java
boolean configured = client.cookieHandler().isPresent();
~~~

`HttpClient.cookieHandler()` returns `Optional<CookieHandler>`. If the builder **did not call `.cookieHandler(...)`**, this optional is **empty**. A plain `HttpClient.newHttpClient()` does not automatically pick up a CookieManager you created in an arbitrary local variable.

This checks the client's cookie-state capability; it **does not prove a specific cookie was sent**. To verify actual cookie transmission, test a `Set-Cookie` response and subsequent request, or inspect safe server behavior.

### 3.3. Do Not Manually Attach a Raw Cookie Header When Expecting Manager Control

An easy mistake:

~~~java
// COUNTEREXAMPLE SNIPPET; do not use for normal session cookies.
HttpRequest request = HttpRequest.newBuilder(uri)
        .header("Cookie", "SID=hardcoded")
        .GET()
        .build();
~~~

Attaching raw headers manually easily leads to:

- Bypassing domain/path/secure/expiry rules.
- Mixing tenant A's session cookie into tenant B's request.
- Reusing an old token after logout.
- Sending cookies to an unintended redirect destination.
- Conflicting with the configured CookieManager.
- Logging or hardcoding secrets.

If protocol requirements truly demand a specific cookie, enforce a clear policy and test it; never treat `Cookie` as an arbitrary string you can copy across requests.

### 3.4. `HttpClient` Instances Can Share a CookieManager

~~~java
CookieManager shared = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient clientA = HttpClient.newBuilder()
        .cookieHandler(shared).build();
HttpClient clientB = HttpClient.newBuilder()
        .cookieHandler(shared).build();
~~~

**The two clients above share the same cookie store.** If client A logs in, client B can send the shared stored session cookie to matching URIs. This can be used intentionally for two HTTP clients belonging to **the same session/account**, but is a **critical security vulnerability** if client A and B belong to different users or tenants.

### 3.5. Isolating Sessions by User/Tenant

~~~java
// ILLUSTRATIVE SNIPPET: each tenant/identity has its own manager.
CookieManager tenantAManager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
CookieManager tenantBManager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient tenantA = HttpClient.newBuilder()
        .cookieHandler(tenantAManager).build();
HttpClient tenantB = HttpClient.newBuilder()
        .cookieHandler(tenantBManager).build();
~~~

**Do not share a global CookieManager across multiple users** merely to save connections. In a multi-tenant backend, a shared pool/HttpClient with a global cookie manager can **mix session state**. If stateless service-to-service auth is needed, avoid cookies altogether and use explicitly scoped auth tokens per request, per architecture.

### 3.6. `CookieHandler.setDefault()` vs. `.cookieHandler(manager)`

~~~java
// ILLUSTRATIVE SNIPPET of JVM-wide API:
CookieHandler.setDefault(manager);
CookieHandler current = CookieHandler.getDefault();
~~~

`setDefault()` sets the **process-wide default CookieHandler**, documented in Java for HTTP URL stream protocol handlers such as `HttpURLConnection`. It is **not the recommended way to attach cookies to every `java.net.http.HttpClient`**.

With `java.net.http.HttpClient`, **configure it explicitly via the builder**. Do not mutate the process-wide default inside a library, parallel test suite, or multi-tenant application: it can silently affect other components you are unaware of.

---

## 4. Cookie Sending Scope: Domain, Path, Secure, and Lifetime

### 4.1. `Path` Restricts Which URLs Receive a Cookie

A server may return:

~~~http
Set-Cookie: SID=opaque-value; Path=/api; Max-Age=600; HttpOnly
~~~

Requests to the same origin:

| Request Path | Can Cookie `Path=/api` Be Sent? |
| --- | --- |
| `/api/orders` | **Yes** |
| `/api/profile` | **Yes** |
| `/api` | **Yes** |
| `/outside` | **No** |
| `/apiother` | **No** under expected path-matching semantics |
| `/` | **No** |

JDK `CookieManager` uses its implementation's path/cookie semantics. For edge cases and strict browser-compatibility requirements, test the actual runtime/protocol. **Path is not a security boundary isolating data between endpoints of the same origin**: cookies are still sent on matching paths and the server must enforce proper authentication/authorization.

### 4.2. Domain/Host and the Risk of Misdelivery

When `Domain` is omitted, a cookie normally binds to the setting host. When `Domain` is present, behavior depends on domain-matching rules and policy. Do not allow a third-party origin to freely set Domain and assume browser policies will constrain it if the Java library lacks full support.

**Cookie scope does not rely on TCP port for session isolation.** Two services on different ports of the same hostname can share cookie domain/path rules. Therefore:

~~~text
http://127.0.0.1:9001/api
http://127.0.0.1:9002/api

Do not infer "different port => cookies are never shared".
~~~

If two services must isolate sessions, use **separate cookie managers**, intentional names/paths/domains, and server-side session policies; do not rely on ports.

### 4.3. `Secure` and HTTP/HTTPS

~~~http
Set-Cookie: SID=opaque; Path=/; Secure; HttpOnly
~~~

`Secure` means the cookie should be sent only over a secure protocol such as HTTPS. In Java, `HttpCookie.getSecure()` lets you inspect this flag. **Do not create a `Secure` test cookie and expect it to be sent over HTTP loopback.** The main example uses plain HTTP localhost for simplicity and therefore intentionally **omits `Secure`**; that is an exception strictly for the demo.

Real systems must use HTTPS, proper redirect/TLS policies, avoid sending session cookies over plain HTTP, and never place credentials in URLs or logs.

### 4.4. `HttpOnly` Does Not Block Java Code from Reading the Store

`HttpOnly` is an attribute directed at user agents/browsers: **blocking scripting engines such as JavaScript from accessing the cookie**. Java `HttpCookie.isHttpOnly()` lets you inspect the flag, yet Java code with access to `CookieStore` can still read `HttpCookie.getValue()`.

Therefore, **do not treat HttpOnly as a boundary isolating secrets inside the JVM**. If untrusted Java code runs in the same process, sharing a CookieManager can still leak sessions. Do not log/serialize cookie values or expose CookieStore in public diagnostics.

### 4.5. `SameSite` Is a Browser/Cross-Site Policy, Not Automatically Enforced by JDK CookieManager

In browsers, `SameSite=Strict/Lax/None` restricts sending cookies in cross-site contexts. However, **`java.net.HttpCookie` supports RFC 6265 only partially**, and the standard public API does not provide a browser-equivalent **SameSite/navigation-context** checker.

`java.net.http.HttpClient` is a programmatic HTTP client lacking full concepts of top-level browser navigation, initiator site, and browser-origin context. Therefore, **do not rely on Java CookieManager to enforce SameSite/CSRF semantics equivalent to Chrome/Firefox**.

If a Java backend handles cross-origin-sensitive flows, explicitly define cookie-sending policies and redirect allowlists, and **the server must enforce appropriate CSRF protections** for browser clients. `SameSite` also does not replace authn/authz.

### 4.6. `Max-Age`, `Expires`, and Logout

~~~http
Set-Cookie: SID=opaque; Path=/api; Max-Age=600
~~~

`Max-Age=600` allows the cookie to live up to roughly 600 seconds according to clock/lifetime rules. `Max-Age=0` is typically used to delete a cookie:

~~~http
Set-Cookie: SID=; Path=/api; Max-Age=0
~~~

**To delete the right cookie, the server must match the exact name, Path, and Domain scope.** A logout response can cause the cookie store to drop the entry, yet the server must still **revoke the session/token on the backend**: client-side deletion is insufficient to invalidate a stolen token.

**JDK 26 fixed handling when a cookie includes both `Max-Age` and `Expires`: `Max-Age` must take precedence per RFC 6265.** If multiple JDKs must be supported, test behavior on the deployed runtime and avoid conflicting attributes. The demo uses only Max-Age so it does not depend on pre/post-change behavior.

### 4.7. Session Cookies Do Not Automatically Persist Across Restarts

`HttpCookie.getMaxAge() < 0` typically represents a cookie with no specified lifetime, meaning a session cookie. With the default in-memory CookieManager, however, **the entire store** is lost when the process exits, even for cookies with a long `Max-Age`.

Do not confuse **cookie expiry** with **persistence**:
- Expiry answers “is the cookie still valid according to the clock?”
- Persistence answers “does the store survive an application restart?”
- Server session validity answers “is this token still accepted by the server?”

These are three independent questions.

---

## 5. Complete Java 17+ Demo: `HttpClient` and `CookieManager`

### 5.1. Test Scenario

The **`CookieHandlerModernClientDemo.java`** program:

1. Creates a **loopback `HttpServer`** on `127.0.0.1`, port `0` so the OS picks a free port.
2. `/login` returns `Set-Cookie: SID=local-demo-123; Path=/api; Max-Age=600; HttpOnly`.
3. `/api/echo` and `/outside` check whether the request includes the demo cookie and return `cookieSeen=true/false`.
4. `/api/logout` sets `SID=; Path=/api; Max-Age=0` to delete the cookie.
5. Creates a `CookieManager` with **`ACCEPT_ORIGINAL_SERVER`** and two `HttpClient` instances sharing this manager.
6. Creates `HttpClient.newHttpClient()` **without a configured cookieHandler**, and another client with a manager using **`ACCEPT_NONE`**.
7. Sends requests sequentially to prove cookies are stored, Path-scoped, intentionally shared via a shared manager, not sent by a handler-less client, not stored under reject policy, and removed on logout.
8. Prints **19 deterministic lines**; never prints raw session cookie values or assumes a fixed raw Cookie header format.
9. Closes `HttpExchange`, stops the server, shuts down the executor, and clears demo cookie stores.

**Safety Warning:** The demo uses a fixed cookie value and plaintext HTTP only because it runs on loopback in a test—not a real session ID or authentication. The `echoCookie` method only checks whether the dummy token appeared in the header, **not a secure authentication method**. In production, the server must parse/validate cookies properly and verify sessions against a trusted session store.

### 5.2. Single File: `CookieHandlerModernClientDemo.java`

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.HttpCookie;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class CookieHandlerModernClientDemo {
    private static final String DEMO_COOKIE = "SID=local-demo-123";

    private static void respond(HttpExchange exchange, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        try (exchange) {
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, bytes.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(bytes);
            }
        }
    }

    private static void echoCookie(HttpExchange exchange) throws IOException {
        String cookie = exchange.getRequestHeaders().getFirst("Cookie");
        // Demo assertion only, NOT a production session-authentication method.
        boolean seen = cookie != null
                && cookie.contains("SID")
                && cookie.contains("local-demo-123");
        respond(exchange, "cookieSeen=" + seen);
    }

    private static String get(HttpClient client, String base, String path)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(base + path))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();
        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
        if (response.statusCode() != 200) {
            throw new AssertionError("Unexpected status "
                    + response.statusCode());
        }
        return response.body();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        server.setExecutor(executor);
        try {
            server.createContext("/login", exchange -> {
                exchange.getResponseHeaders().add("Set-Cookie",
                        DEMO_COOKIE + "; Path=/api; Max-Age=600; HttpOnly");
                respond(exchange, "login-ok");
            });
            server.createContext("/api/echo",
                    CookieHandlerModernClientDemo::echoCookie);
            server.createContext("/outside",
                    CookieHandlerModernClientDemo::echoCookie);
            server.createContext("/api/logout", exchange -> {
                exchange.getResponseHeaders().add("Set-Cookie",
                        "SID=; Path=/api; Max-Age=0; HttpOnly");
                respond(exchange, "logout-ok");
            });
            server.start();

            String base = "http://127.0.0.1:" + server.getAddress().getPort();
            CookieManager store = new CookieManager(
                    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            CookieManager rejectStore = new CookieManager(
                    null, CookiePolicy.ACCEPT_NONE);
            HttpClient client = HttpClient.newBuilder()
                    .cookieHandler(store)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
            HttpClient shared = HttpClient.newBuilder()
                    .cookieHandler(store).build();
            HttpClient noCookies = HttpClient.newHttpClient();
            HttpClient rejected = HttpClient.newBuilder()
                    .cookieHandler(rejectStore).build();

            System.out.println("configuredHandler="
                    + client.cookieHandler().isPresent());
            System.out.println("unconfiguredHandler="
                    + noCookies.cookieHandler().isPresent());
            System.out.println("beforeLogin="
                    + get(client, base, "/api/echo"));
            System.out.println("login="
                    + get(client, base, "/login"));
            List<HttpCookie> cookies = store.getCookieStore().getCookies();
            System.out.println("storedCount=" + cookies.size());
            System.out.println("storedName=" + cookies.get(0).getName());
            System.out.println("storedPath=" + cookies.get(0).getPath());
            System.out.println("storedHttpOnly=" + cookies.get(0).isHttpOnly());
            System.out.println("withinPath="
                    + get(client, base, "/api/echo"));
            System.out.println("outsidePath="
                    + get(client, base, "/outside"));
            System.out.println("sharedManager="
                    + get(shared, base, "/api/echo"));
            System.out.println("noHandler="
                    + get(noCookies, base, "/api/echo"));
            System.out.println("rejectLogin="
                    + get(rejected, base, "/login"));
            System.out.println("rejectStoreCount="
                    + rejectStore.getCookieStore().getCookies().size());
            System.out.println("rejectRequest="
                    + get(rejected, base, "/api/echo"));
            System.out.println("logout="
                    + get(client, base, "/api/logout"));
            System.out.println("afterLogoutCount="
                    + store.getCookieStore().getCookies().size());
            System.out.println("afterLogout="
                    + get(shared, base, "/api/echo"));
            System.out.println("modifiedGlobalCookieHandler=false");
            store.getCookieStore().removeAll();
            rejectStore.getCookieStore().removeAll();
        } finally {
            server.stop(0);
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

### 5.3. Compiling and Running

Save the source as **`CookieHandlerModernClientDemo.java`**. Use JDK 17 or higher:

~~~bash
javac -encoding UTF-8 --release 17 --add-modules jdk.httpserver,java.net.http CookieHandlerModernClientDemo.java
java --add-modules jdk.httpserver,java.net.http CookieHandlerModernClientDemo
~~~

Both **`jdk.httpserver`** and **`java.net.http`** are modules bundled with the JDK; no Maven, Gradle, or external HTTP library is needed. All clients in the demo connect to **the same loopback server** with no internet access.

The program uses standard Java 17 APIs only, so it does not call `HttpClient.close()` in the source to preserve compilation on Java 17. On **Java 21+**, `HttpClient` supports `AutoCloseable`, `close`, `shutdown`, and `awaitTermination`; applications can actively manage client lifecycles on those runtimes. For responses using streaming body subscribers, consume/cancel/close the stream per contract so requests/connection resources are not held indefinitely.

### 5.4. Verified Exact Stdout

~~~text
configuredHandler=true
unconfiguredHandler=false
beforeLogin=cookieSeen=false
login=login-ok
storedCount=1
storedName=SID
storedPath=/api
storedHttpOnly=true
withinPath=cookieSeen=true
outsidePath=cookieSeen=false
sharedManager=cookieSeen=true
noHandler=cookieSeen=false
rejectLogin=login-ok
rejectStoreCount=0
rejectRequest=cookieSeen=false
logout=logout-ok
afterLogoutCount=0
afterLogout=cookieSeen=false
modifiedGlobalCookieHandler=false
~~~

**Compiled with `javac --release 17` and run successfully on OpenJDK 24.0.2, verifying all 19 stdout lines.** The random port does not appear in the output. Clients send requests sequentially so behavior is deterministic in the test environment.

### 5.5. Meaning of Each Output Group

**Before login:**
- `configuredHandler=true`: `HttpClient.Builder.cookieHandler(...)` attached a CookieManager.
- `unconfiguredHandler=false`: the client created via `newHttpClient()` has no handler.
- `beforeLogin=cookieSeen=false`: the manager is still empty, so no `SID` is sent.

**After login:**
- `storedCount=1`: CookieManager accepted `Set-Cookie` per policy.
- `storedName=SID` and `storedPath=/api`: the cookie was parsed into an HttpCookie preserving path scope.
- `storedHttpOnly=true`: the flag is recorded in HttpCookie's metadata.

**Sending subsequent requests:**
- `withinPath=cookieSeen=true`: `/api/echo` receives the cookie.
- `outsidePath=cookieSeen=false`: `/outside` does not receive the cookie because Path does not match.
- `sharedManager=cookieSeen=true`: another HttpClient using **the same manager** shares the cookie.
- `noHandler=cookieSeen=false`: the client without a configured CookieHandler does not pick up the other client's session.

**Policy and logout:**
- `rejectStoreCount=0` and `rejectRequest=cookieSeen=false`: `ACCEPT_NONE` rejects the cookie so it is not sent on API calls.
- `afterLogoutCount=0`: `Set-Cookie` with `Max-Age=0` deletes the matching cookie.
- `afterLogout=cookieSeen=false`: the shared client also stops sending that session.
- `modifiedGlobalCookieHandler=false`: the program used only the per-client builder; it never called `CookieHandler.setDefault`.

### 5.6. Why Not Print the Raw Cookie Header?

In an initial test run on OpenJDK 24.0.2, the JDK can serialize versioned-cookie headers with components such as:

~~~text
$Version="1"; SID="local-demo-123";$Path="/api";$Domain="127.0.0.1"
~~~

Another implementation or version may produce a different representation. Therefore, the demo prints `cookieSeen=true/false` instead of requiring the exact raw string `SID=local-demo-123`.

**Important:** A production server must still parse cookies per spec rather than using `contains("SID")` for authentication. The `echoCookie` helper is strictly for observing whether the dummy cookie was sent; it is not an example of safe session token parsing or validation.

---

## 6. `CookieHandler` Callbacks and Request Lifecycle

### 6.1. Round-Trip Mechanism

~~~text
Application builds HttpRequest for URI
          │
          ▼
HttpClient calls CookieHandler.get(uri, requestHeaders)
          │
          ▼
CookieManager queries CookieStore / scope / expiry
          │
          ▼
Request goes over the network (may carry Cookie)
          │
          ▼
Server returns response (may include Set-Cookie)
          │
          ▼
HttpClient calls CookieHandler.put(uri, responseHeaders)
          │
          ▼
CookieManager applies CookiePolicy and saves in CookieStore
          │
          ▼
Next request can use the updated state
~~~

This is a logical flow; callback timing and concurrency can differ when the client uses `sendAsync`, redirects, or multiple concurrent requests. Therefore, a custom CookieHandler/CookieStore needs **thread safety**, and must never assume all callbacks execute on a single thread.

### 6.2. `get()` Must Respect Request URI and Header Context

`CookieHandler.get(URI, headers)` receives the URI and request headers and returns an **immutable map** of cookie-related headers such as `Cookie`/`Cookie2`. The result must not leak cookies belonging to another host or path. If implementing `get` yourself, you must:

- Handle `http`/`https` schemes properly.
- Perform domain/host/path matching per contract.
- Enforce `Expires`/`Max-Age` and `Secure`.
- Never send secrets to an unauthorized URI.
- Return valid header structures without CRLF injection.
- Isolate sessions/tenants.
- Avoid unintended side effects across concurrent requests.

Unless custom behavior is truly required, use the tested CookieManager rather than writing a full cookie parser yourself.

### 6.3. `put()` Processes Responses from the Server

`CookieHandler.put(URI, responseHeaders)` is invoked with the response headers. CookieManager parses `Set-Cookie`, checks CookiePolicy, and adds matching cookies to the store. **Never assume every `Set-Cookie` is accepted.**

Watch out for multiple `Set-Cookie` headers, attribute casing, multiple cookies with the same name but different Domain/Path, and deletion via `Max-Age=0`. On logout, do not just clear client state—revoke the session server-side as well.

### 6.4. Thread Safety and Request Ordering

If two requests run concurrently:

~~~text
Request A: /login → Set-Cookie: SID=tokenA
Request B: /login → Set-Cookie: SID=tokenB
~~~

With the same CookieManager and cookie name/scope, the final state can depend on response callback ordering. **Never use one shared cookie store for multiple independent login sessions** expecting the library to tell users apart.

If one user logs out while another request has already sent the old cookie, design **server-side token revocation** and request consistency; clearing the client cookie store does not recall bytes that have already left the client.

---

## 7. Storage, Cleanup, and Session Lifecycle

### 7.1. `getCookies`, `get(URI)`, `remove`, `removeAll`

~~~java
// ILLUSTRATIVE SNIPPET with CookieManager manager.
CookieStore store = manager.getCookieStore();
List<HttpCookie> cookies = store.getCookies();

for (HttpCookie cookie : cookies) {
    System.out.println(cookie.getName()); // Do not print value.
}

store.removeAll(); // Clear all state belonging to this manager.
~~~

When logging out a single user, do not call `removeAll` on a manager shared by multiple users (which shouldn't be shared in the first place). To delete only one specific cookie:

~~~java
// ILLUSTRATIVE SNIPPET: uri is defined and cookie was found.
boolean removed = store.remove(uri, cookie);
~~~

`remove` requires the matching URI/cookie per the `CookieStore` implementation. Best practice is for the application to track the **owner and scope** of each store and clear the corresponding session jar.

### 7.2. Max-Age Does Not Guarantee the Server Session Is Still Valid

A cookie with `Max-Age=600` can:

- Be revoked by the server after 20 seconds.
- Be invalidated because the user changed their password.
- Be lost due to a process restart.
- Remain in the CookieStore while the server returns 401.
- Be overwritten by another login.
- Be sent on a request that started before logout.

Therefore, never treat `HttpCookie.hasExpired() == false` as proof that a session is authenticated or authorized. The server determines token validity.

### 7.3. Persistence Requires Encryption and Lifecycle Management

A custom persistent CookieStore can expose session tokens if written to plaintext files. If persistence is needed:

- Have a concrete business justification.
- Encrypt secrets at rest and restrict filesystem permissions.
- Separate cookie jars by tenant/user/profile.
- Do not indiscriminately sync cookies across machines.
- Respect expiry, session-only semantics, and logout.
- Write audit records without logging raw tokens.
- Enforce size/count quotas, eviction, and prevent unbounded growth.
- Design thread safety, atomic writes, and crash recovery.
- Have rotation/revocation procedures.

The default JDK in-memory store does not address these advanced persistent cookie jar requirements.

### 7.4. Resource Lifecycle of HttpClient

The default `CookieManager` has no `close` method because its in-memory CookieStore is JVM state garbage-collected when unreferenced. If a custom CookieStore opens files or database connections, manage those resources explicitly in the application lifecycle.

In Java 17, `HttpClient` does not yet expose `close()`/`shutdown()` as in Java 21+, so Java 17 code typically reuses the client and ensures response bodies are properly consumed/canceled. On Java 21+, try-with-resources can be used for bounded-scope clients:

~~~java
// ILLUSTRATIVE SNIPPET COMPILING ONLY ON JAVA 21+:
try (HttpClient client = HttpClient.newBuilder()
        .cookieHandler(manager)
        .build()) {
    // send requests and consume response bodies.
}
~~~

Do not put this Java 21+ snippet into demo files compiled with `--release 17`. When using `BodyHandlers.ofInputStream`/`ofPublisher`, leaving an unconsumed body open can hang or delay client shutdown and connection release. The main demo uses `BodyHandlers.ofString` to consume the full body.

---

## 8. Security: Cookies Are Not a Secure Black Box

### 8.1. Do Not Mix Sessions Across Tenants

**Anti-pattern:** `static CookieManager GLOBAL = new CookieManager()` configured for requests from many users. Every user may have a cookie named `SID` for the same domain/path, causing session overwrites, hijacking, or sending the wrong cookie.

**Alternative design:** one cookie jar per session/account/tenant, or no cookies if your service-to-service protocol uses per-request tokens. Always establish a clear **lifecycle: login → requests → logout → destroy state**.

### 8.2. `CookiePolicy.ACCEPT_ORIGINAL_SERVER` Is Only One Layer

Do not use `ACCEPT_ALL` just to “store whatever the server sends”. Even `ACCEPT_ORIGINAL_SERVER` lacks full browser security checks. If a client sends requests to arbitrary URLs:

- Validate/allowlist target hostnames and schemes.
- Block SSRF to local/private/link-local/metadata endpoints per threat model.
- Limit redirects and validate redirect destinations.
- Do not share managers across unrelated origins.
- Use HTTPS for session cookies.
- Perform login/logout and token rotation per policy.

**Domain/Path/Max-Age** are cookie protocol scopes, not substitutes for network allowlists or identity isolation.

### 8.3. `SameSite` Does Not Turn a Java Client into a Browser

Some servers rely on browser `SameSite` to mitigate CSRF. However, Java `HttpClient` is a non-browser client: it does not automatically carry full browser origin/site context. If a Java client receives and sends cookies to a destination outside a browser context, **do not assume browser cookie restrictions automatically protect that request**.

On the server side, if cookie-based auth is used in browser applications, use proper CSRF defenses (tokens, Origin/Referer validation per policy, Fetch Metadata headers where appropriate, SameSite cookie settings, and browser testing). On the Java client side, route allowlists and per-session state ownership are critical safeguards.

### 8.4. `HttpOnly` Does Not Bar Java Code from Reading Cookie Values

Cookies in `CookieStore` are in-process data. Any component holding a reference to the manager/store can call `HttpCookie.getValue()`; HttpOnly expresses only a browser scripting policy. Never expose the manager as a public singleton across unrelated modules or tenants.

### 8.5. `Secure` Does Not Replace TLS Verification

A `Secure` cookie requires a secure channel when sent, yet you **must still verify the certificate and hostname** of the HTTPS server per policy. Never disable hostname verification or trust validation to “fix connection errors” and assume Secure cookies still protect the token.

### 8.6. Do Not Log Cookies

Because session cookies can be bearer credentials, avoid:

~~~text
DEBUG raw request headers: Cookie: SID=...
DEBUG raw response headers: Set-Cookie: SID=...
DEBUG CookieStore.getCookies() value=...
~~~

Prefer logging non-sensitive metadata, such as cookie name/scope or the count of accepted cookies, per privacy policy. When auth auditing is needed, use a designed session ID hash or correlation ID—never log the raw token.

### 8.7. Token Rotation, Session Fixation, and Logout

After login or privilege elevation, the server should generate/rotate the session token and invalidate the old token per policy. On logout, the client deletes the cookie while the server revokes the session. In multi-device sessions, the server must manage active sessions properly.

If the HTTP client only calls `CookieStore.removeAll()` without server-side revocation, a stolen token can still be replayed during its remaining validity window.

---

## 9. Testing `CookieHandler` and Multi-Runtime Behavior

### 9.1. Functional Test Cases

| Case | How to Verify |
| --- | --- |
| Client without handler | `.cookieHandler().isEmpty()` |
| New CookieManager with no cookies | First request does not send SID |
| Receiving Set-Cookie per policy | `CookieStore.getCookies()` increases by expected count |
| Cookie name/path | `HttpCookie.getName/getPath` match |
| HttpOnly cookie | `HttpCookie.isHttpOnly()` reflects flag |
| Request within Path | Server sees session cookie |
| Request outside Path | Server sees no cookie |
| Two clients sharing manager | Share state when URI matches |
| Clients with different managers | Do not share state |
| `ACCEPT_NONE` policy | Does not store `Set-Cookie` |
| Cookie `Max-Age=0` | Deletes matching-scope cookie |
| Server-side revoked session | Server rejects old token |
| Secure cookie over HTTP | Cookie not sent per secure policy |
| Secure cookie over HTTPS | Transmitted when TLS/cert verified |
| Domain and subdomains | Verify policy; do not send to wrong hosts |
| Same host, different port | Do not assume cookie isolation by port alone |
| Redirect to different origin | Do not send session outside scope/allowlist |
| Same name, different Path | Sent accurately per path rules |
| Expired cookie | `hasExpired()`/store behavior matches |
| Multiple `Set-Cookie` | Stores all permitted cookies |
| Malformed cookie | Does not crash client; fails per policy |
| Concurrent login/logout | No cookie mixing across users |
| Unicode/UTF-8 body | Response body decoded accurately |
| Java 17/21/26 | API compatible; behavioral changes must be tested |
| Store cleanup | `removeAll()` and logout clear/revoke state |
| HttpClient streaming body | Consume/cancel/close cleanly across lifecycle |

### 9.2. Do Not Hardcode Raw Cookie Headers

Tests should verify **behavior**: whether the cookie was or was not sent for the matching URI. The exact header text can depend on `HttpCookie` version and provider, and may contain quotes or path/domain fragments. If HTTP wire compatibility with a partner is required, use an integration test on the exact JDK version and a standard server parser—**never use naive string comparisons for authentication**.

### 9.3. Test Current JDK Differences

JDK 26 introduced notable cookie-related changes: enforcing **`Max-Age` precedence over `Expires`** when both attributes appear, and returning **immutable lists** from certain in-memory `CookieStore` methods per the API contract. Do not rely on an older JDK accidentally returning a mutable list or resolving Max-Age/Expires conflicts differently.

This illustrates why you should:

- Target current API contracts.
- Test on the production runtime.
- Never control the store by mutating returned lists directly.
- Never emit conflicting `Set-Cookie` attributes.
- Maintain integration tests covering expired cookies, redirects, and secure flags.

### 9.4. Concurrency Tests

Send concurrent requests to the same manager and check:

- No crashes or races in the store implementation.
- Same cookie scope replaces accurately per policy.
- No credential leakage between users/tenants.
- Custom store `get`/`put` callbacks are thread-safe.
- No new CookieManager is created per request when session reuse is needed.
- `CookieStore` clear/remove behaves cleanly during concurrent logout.
- Server-side session revocation takes effect.

For stress tests, use synthetic data and a loopback server; never send production session tokens to test logs.

---

## 10. Common Pitfalls and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| Login 200 but next request has no cookie | Missing `.cookieHandler(manager)` | Attach manager to `HttpClient.Builder` |
| `.cookieHandler().isEmpty()` | Builder did not configure a handler | Build client with a `CookieHandler` |
| Store empty after `Set-Cookie` | Rejected by `CookiePolicy`, invalid header | Check policy, path/domain, `Set-Cookie` |
| Cookie stored but not sent to `/outside` | `Path=/api` | Often expected behavior |
| Secure cookie not sent over HTTP | Sent only on secure channels | Test over HTTPS per policy |
| Two clients unexpectedly share session | Sharing the same `CookieManager` | Separate managers per user/tenant |
| Session not shared for same user | Using two distinct managers | Intentionally share one manager |
| Changing `CookieHandler.setDefault` has no effect on HttpClient | HttpClient uses per-client builder config | Use `.cookieHandler(...)` |
| Logout yet session still accepted | Server did not revoke token | Revoke server-side, don't just delete cookie |
| Raw Cookie header differs from expected string | Version/quoting/serialization differences | Test semantics with a standard parser |
| SameSite doesn't block Java HTTP client | Java is not a browser engine | Server CSRF policy + explicit client allowlist |
| `HttpOnly` yet Java still reads value | HttpOnly only restricts browser scripts | Don't share stores or log tokens |
| CookieStore doesn't survive restart | Default store is in-memory | Custom persistent store if truly needed |
| Cookie in store yet server returns 401 | Token expired/revoked server-side | Re-login / renew token per contract |
| `Max-Age` conflicts with `Expires` | Attribute conflict/runtime version | Avoid conflicts; test target JDK |
| `getCookies()` list unmodifiable | JDK returns immutable list | Use `CookieStore.remove/removeAll` |
| Performance degrades creating client per request | Connections/sessions not reused | Reuse `HttpClient` per scope |
| Memory grows with cookies | Unbounded cookie count/size | Quotas, eviction, cleanup |
| Cookie sent to wrong host/redirect | Unsafe redirect/policy/destination | Origin/host allowlist, TLS, per-tenant store |
| Plaintext cookies in logs | Logging raw headers/store | Redact and encrypt logs if needed |
| Client shutdown hangs on JDK 21+ | Unconsumed/unclosed streaming body | Close/cancel response body; lifecycle tests |
| 403 despite valid cookie | Cookie is not authorization | Check permissions/resource policies |

---

## 11. Production Checklist

- [ ] Verify whether the client actually needs cookies or can use stateless authentication.
- [ ] Use `HttpClient.newBuilder().cookieHandler(manager)` instead of relying on the global default.
- [ ] Reuse `HttpClient` within the proper lifecycle instead of creating a new one per request unnecessarily.
- [ ] Configure `CookieManager` with an appropriate `CookiePolicy`; do not use `ACCEPT_ALL` blindly.
- [ ] Confirm the default in-memory `CookieStore` fits the session scope, or use a properly secured custom store.
- [ ] Define clear ownership for every `CookieManager`/session.
- [ ] Never share a cookie jar across independent users or tenants.
- [ ] Implement login/logout and server-side token revocation/rotation policies.
- [ ] Enforce rules for cookie Domain, Path, Secure, HttpOnly, Max-Age, and Expires.
- [ ] Never treat Path or port as a session security boundary.
- [ ] Perform accurate HTTPS/TLS verification before sending credential cookies.
- [ ] Do not confuse browser `HttpOnly` with Java memory isolation.
- [ ] Do not rely on Java `CookieManager` to enforce `SameSite`/browser CSRF policies.
- [ ] Maintain redirect/origin allowlists to prevent SSRF and cookie leakage.
- [ ] Never log `Cookie`/`Set-Cookie` header values or `HttpCookie.getValue`.
- [ ] Configure response timeouts and close resources for body subscribers.
- [ ] Ensure custom `CookieStore`/`CookiePolicy` implementations are thread-safe when used with concurrent `HttpClient`.
- [ ] Never mutate `getCookies()`/`get()` lists directly; use `remove`/`removeAll`.
- [ ] Enforce expiry, quotas, eviction, and cleanup policies.
- [ ] Never assume an unexpired `CookieStore` cookie equals a valid server session.
- [ ] Test multiple `Set-Cookie` headers, same-name different-Path cookies, and malformed headers.
- [ ] Test `Secure` over HTTPS and non-transmission over HTTP.
- [ ] Test path/domain behavior, different hosts, redirects, and concurrent login/logout.
- [ ] Test user/tenant isolation, even when using a shared pool client.
- [ ] Test on the actual target JDK runtime because `HttpCookie`'s RFC 6265 support is partial.
- [ ] Avoid process-wide `setDefault()` in libraries and multi-tenant servers.
- [ ] Use Java APIs actively maintained in currently supported JDKs.

## 12. Practice Exercises

1. Run the demo and explain the difference between `configuredHandler=true` and `unconfiguredHandler=false`.
2. Add a cookie `LANG=vi; Path=/`, and test requests inside and outside `/api`.
3. Change Path from `/api` to `/api/profile`, and observe the scope of `/api/echo`.
4. Create a third `CookieManager` to simulate tenant B; prove it does not receive tenant A's SID.
5. Share a `CookieManager` between two HttpClients and prove session state is shared.
6. Test `CookiePolicy.ACCEPT_NONE` and confirm the login endpoint still returns 200.
7. Change `Max-Age=600` to `Max-Age=0` and observe immediate cookie removal.
8. Add a `Secure` cookie, verify it is not sent over HTTP loopback, and design a separate HTTPS test.
9. Add `HttpOnly` and observe that Java can still read metadata/value in `CookieStore`—analyze the security implication.
10. Test re-login issuing a new SID with the same Path/Domain.
11. Add a `Set-Cookie` with `Expires` but no Max-Age; run on your target JDK.
12. Try a `Set-Cookie` with both `Max-Age` and `Expires`, comparing JDK 17 vs. JDK 26 in a sandbox.
13. Print the raw `Cookie` header in an internal test with a dummy token to observe versioned formatting, never using it as auth.
14. Create a custom `CookiePolicy` accepting only cookie name `SID` from an origin allowlist.
15. Implement a custom `CookieStore` bounding cookie count/bytes and test thread safety.
16. Verify `CookieStore.removeAll()` affects only its own manager.
17. Test JVM-wide `setDefault` in an isolated test; explain why it should not be used in a library.
18. Test `HttpURLConnection` with the default `CookieHandler` and compare its setup with `HttpClient`.
19. Add `HttpClient` redirects and verify cookies are not leaked to origins outside the allowlist.
20. Build dummy server-side session validation and prove clearing the client cookie does not revoke a stolen token.
21. Use `BodyHandlers.ofInputStream` and test closing the stream before terminating the client.
22. Add an endpoint using OAuth bearer auth instead of cookies and compare threat models.
23. Design a test suite for session fixation, replay, and cross-tenant cookie leakage.
24. Run parallel requests on a shared `CookieManager` and analyze response ordering.
25. Write a compatibility report comparing Java `CookieManager` against browser `SameSite` expectations.

## Conclusion

**`CookieHandler`** is the abstraction through which the HTTP stack asks **which cookies to send** and **which cookies to save**. **`CookieManager`** implements this mechanism using a **`CookieStore`** and a **`CookiePolicy`**. With **modern `java.net.http.HttpClient`**, the explicit configuration approach is **`.cookieHandler(cookieManager)` on each client's builder**, rather than mutating the process-wide CookieHandler and expecting every client to use it.

Cookies are stored and sent according to scopes like Domain/Path/Secure/expiry, yet **cookie scope does not replace authentication, authorization, or session isolation**. When two clients share a manager, they can share a session; across different users or tenants, cookie jars must be separated. `HttpOnly` restricts browser scripting and does not hide tokens from Java code; browser `SameSite` is not fully emulated automatically by Java CookieManager. The default store resides in memory and provides no persistence across restarts.

The Java 17+ example demonstrated accepting, storing, path-scoped sending, intentional sharing, rejection, and deletion across 19 verified lines of output. In production, add HTTPS, origin/redirect allowlists, session revocation, credential log avoidance, multi-JDK testing, and proper HttpClient resource management.

**Current References:**

- [CookieHandler — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieHandler.html)
- [CookieManager — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieManager.html)
- [CookieStore — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieStore.html)
- [HttpCookie — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/HttpCookie.html)
- [CookiePolicy — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookiePolicy.html)
- [HttpClient.Builder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [HttpClient — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)
- [HttpClient — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [HttpServer — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Oracle JDK 26 Release Notes — HttpCookie and CookieStore updates](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265)
