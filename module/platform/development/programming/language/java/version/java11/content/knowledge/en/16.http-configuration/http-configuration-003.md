# CookieHandler, CookieManager, and Session Scope in the Java 11 HTTP Client

## Lesson Objectives

HTTP is fundamentally a stateless protocol across requests. Many applications still need to maintain login state, shopping carts, preferences, or a working session across multiple requests. The server can send a **`Set-Cookie`** header; the client decides whether to accept, store, and send back cookies via the **`Cookie`** header on appropriate subsequent requests.

In Java 11, the standard HTTP Client in **`java.net.http`** integrates cookie handling via **`HttpClient.Builder.cookieHandler(CookieHandler)`**. A common choice is **`java.net.CookieManager`**, coordinating **`CookiePolicy`**, **`CookieStore`**, and **`HttpCookie`**.

After this lesson, you will be able to:

1. Distinguish the roles of **`CookieHandler`**, **`CookieManager`**, **`CookiePolicy`**, **`CookieStore`**, **`HttpCookie`**, and `HttpClient` configuration.
2. Maintain session cookies across multiple requests without accidentally sharing sessions between different users or business entities.
3. Understand cookie-sending limits by **host/domain, path, Secure scheme**, **Max-Age/Expires** lifetime, and the meaning of **HttpOnly**.
4. Distinguish a **session cookie** from a **server session**, **`CookieManager` lifetime** from **`HttpClient` lifetime**, and an in-memory cookie store from persistent storage.
5. Know why **`CookieHandler.setDefault(...)`** for the system-wide handler mechanism does not replace explicit configuration on Java 11 `HttpClient.newBuilder().cookieHandler(...)`.
6. Use cookies in Java 11 in a modern, application-safe way; do not assume Java `CookieManager` implements every modern web browser policy, especially regarding **SameSite**.
7. Run and extend a local HTTP test suite demonstrating cookie receipt, cookie return, path scoping, store sharing/isolation, Secure, Max-Age=0, ACCEPT_NONE, and session clearing.

**Special Note on Currency:** the APIs in this lesson remain supported in modern JDKs. The content does not rely on the pre-Java 11 incubator HTTP Client, does not choose legacy technologies as the default approach, and does not treat the RFC 2965 rules in Java's Javadoc as a complete description of modern browser cookies.

## 1. How do cookies travel over HTTP?

### 1.1. Minimal login lifecycle

Suppose a server processes a valid login and creates a session with a random, hard-to-guess identifier. A request can lead to this response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-session-id; Path=/account; Secure; HttpOnly
Content-Type: text/plain; charset=UTF-8

logged-in
~~~

In the example, `sid` is the cookie name, while `opaque-session-id` is an **illustrative placeholder value**, not a production session identifier. Subsequent accesses matching the cookie's scope may attach:

~~~http
GET /account/profile HTTP/1.1
Host: example.com
Cookie: sid=opaque-session-id
~~~

The server checks the session ID against server-side state to authenticate the request. Cookies **do not create security by themselves**, and a Java client does not verify a user merely by the presence of a cookie name.

Flow diagram:

~~~text
Java HttpClient                              HTTP server
      |                                            |
      |---- GET /login --------------------------->|
      |<--- Set-Cookie: sid=...; Path=/account -----|
      |                                            |
      | CookieHandler.put(response headers)        |
      | CookiePolicy -> CookieStore.add(...)        |
      |                                            |
      | CookieHandler.get(request URI/headers)      |
      |---- GET /account/profile ----------------->|
      |     Cookie: sid=...                         |
      |<--- HTTP response --------------------------|
~~~

`CookieHandler.put(...)` receives cookies from the response; `CookieHandler.get(...)` supplies appropriate cookie headers for the request. `CookieManager` already implements both parts, invoking `CookiePolicy` when accepting cookies and using `CookieStore` to store/retrieve them. You **do not** need to manually copy `Set-Cookie` strings into `Cookie` on every request once the handler is properly configured.

### 1.2. Components with distinct responsibilities

| Component | Java 11 API | Responsibility |
| --- | --- | --- |
| HTTP Client | `java.net.http.HttpClient` | Sends requests, receives responses, uses the cookie handler if configured. |
| Cookie abstraction | `java.net.CookieHandler` | Abstract interface for `get(uri, requestHeaders)` and `put(uri, responseHeaders)` callbacks. |
| Cookie implementation | `java.net.CookieManager` | Combines policy and cookie store. |
| Acceptance policy | `java.net.CookiePolicy` | Decides whether a cookie received from the server should be stored. |
| Storage | `java.net.CookieStore` | Stores, retrieves, evicts expired cookies, and deletes cookies. |
| Cookie metadata | `java.net.HttpCookie` | Name, value, domain, path, max-age, secure, HttpOnly, etc. |
| Server session | Managed by the server application | Authenticates and stores state by session ID, handles expiration, revokes access. |

**Do not equate CookieManager with server-side session management.** CookieManager holds cookies on the client; whether a session ID still grants access or has been revoked is determined on the server. Even if the client still holds a cookie, the server can return 401/403 if the session is no longer valid.

## 2. Configuring CookieManager for HttpClient in Java 11

### 2.1. Explicit configuration per usage scope

~~~java
// Illustration: place inside a class/method with corresponding imports.
CookieManager jar = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(jar)
        .connectTimeout(Duration.ofSeconds(5))
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();
~~~

- Passing **`store = null`** creates a default **in-memory** store.
- The **`CookiePolicy.ACCEPT_ORIGINAL_SERVER`** policy only accepts cookies from the origin server per Java's domain-matching check.
- `cookieHandler(jar)` attaches the handler to the **client being built**.
- Cookies will be sent back on subsequent requests if they match scope and lifetime.
- Once built, an `HttpClient` has immutable configuration and can be reused across many requests.

Shorthand form:

~~~java
CookieManager jar = new CookieManager();
HttpClient client = HttpClient.newBuilder()
        .cookieHandler(jar)
        .build();
~~~

Per the Javadoc, `new CookieManager()` also uses an in-memory store and the `ACCEPT_ORIGINAL_SERVER` policy by default. For multi-user applications, prefer **explicitly creating and managing one CookieManager per permitted identity scope**, rather than attaching a single global shared cookie jar.

### 2.2. A default client does not automatically have a cookie jar just from calling newBuilder

~~~java
HttpClient plainClient = HttpClient.newBuilder().build();

boolean hasHandler = plainClient.cookieHandler().isPresent();
// For a builder without cookieHandler(...): false.
~~~

The Javadoc for `HttpClient.cookieHandler()` returns `Optional<CookieHandler>`; if the builder did not supply a handler, the Optional is empty. Therefore **do not assume** `Set-Cookie` responses will be stored and replayed by `HttpClient.newHttpClient()` without cookie configuration.

**Distinguish from the global handler:**

~~~java
// Do not treat this as automatic configuration for every Java 11 HttpClient.
CookieHandler.setDefault(new CookieManager());
~~~

`CookieHandler.setDefault(...)` sets the system-wide handler consulted by URL stream APIs (such as `HttpURLConnection`) per its contract. For Java 11 `java.net.http.HttpClient`, **attach it directly** via the builder. Do not rely on mutating global state, as doing so easily causes parallel tests or other user sessions to interfere with one another.

### 2.3. Two clients with the same jar or different jars

~~~java
CookieManager aliceJar = new CookieManager();

HttpClient aliceApiClient = HttpClient.newBuilder()
        .cookieHandler(aliceJar).build();

HttpClient aliceUploadClient = HttpClient.newBuilder()
        .cookieHandler(aliceJar).build();

// Different HttpClient, same CookieManager: same cookie store.
HttpClient bobApiClient = HttpClient.newBuilder()
        .cookieHandler(new CookieManager()).build();

// Bob has his own store: does not use Alice's cookies.
~~~

**Session scope is determined by how you manage the jar**, not merely by the number of HttpClient objects. Two clients sharing a `CookieManager` can share cookies; two clients with separate jars keep their stores isolated. If the same HTTP Client instance is used to send requests on behalf of multiple users, the attached cookie jar risks being shared as well. Sending user A's cookies in user B's requests is a severe account-isolation bug.

In multi-tenant models, create a cookie jar per separate session/identity and manage its lifecycle, or use an authentication architecture that does not rely on automatic cookies when more appropriate. Separation by Java variable names alone creates no boundary: you must inspect the **actual reference relationship** to the CookieManager/CookieStore.

## 3. CookiePolicy: which cookies are allowed into the store?

Java 11 includes three built-in policies:

| `CookiePolicy` | Decision | When to consider |
| --- | --- | --- |
| `ACCEPT_ORIGINAL_SERVER` | Accepts cookies from the original server per policy checks. | Reasonable default for client examples that use cookies. |
| `ACCEPT_NONE` | Does not accept cookies received from responses. | Clients that do not need to maintain session cookies. |
| `ACCEPT_ALL` | Accepts cookies regardless of the default option's origin-policy restrictions. | Should not be enabled broadly without evaluating trust boundaries. |

~~~java
CookieManager noCookies = new CookieManager(
        null, CookiePolicy.ACCEPT_NONE);

HttpClient stateless = HttpClient.newBuilder()
        .cookieHandler(noCookies)
        .build();
~~~

If the server returns `Set-Cookie`, `ACCEPT_NONE` refuses to save cookies into the store. However, that **is not a filter for every way a cookie can be sent**: if application code manually inserts a `Cookie` header through another mechanism, or uses a custom client/handler, you still need to control those sources. `CookiePolicy` primarily governs **which cookies are accepted**, while `CookieManager.get`/`CookieStore` and cookie attributes govern **sending them back**.

`CookieManager.setCookiePolicy(CookiePolicy)` exists if you need to change the policy; in concurrent applications, configure the manager completely **before sharing it across requests** to avoid mid-flight behavioral changes.

**Do not use `ACCEPT_ALL` to work around every scope issue:** when cookies from inappropriate domains enter the same store, you increase leakage risks. First inspect `Set-Cookie`, host, domain, path, scheme, and server policy.

## 4. Cookie sending scope: Domain, Path, Secure, HttpOnly

### 4.1. Domain and host

A cookie without a `Domain` attribute is normally bound to the **host that sent it**. A cookie with `Domain` is scoped according to the corresponding domain rules; setting an overly broad domain can cause the cookie to reach unexpected subdomains. Java 11's `CookieManager` and `HttpCookie` have an implementation history tied to older HTTP cookie specifications (the Javadoc even references RFC 2965), so do not conclude that all restrictions match a modern browser following RFC 6265 and its updates.

**Different hosts:** two URIs with different hostnames do not by default share cookies. Distinguish host, domain attribute, scheme, port, and path.

**Port:** HTTP cookies are normally **not isolated solely by port number**. Two services on different ports of the same host can fall under the same cookie scope; do not rely on `localhost:8080` versus `localhost:9090` as a user boundary. Java's `HttpCookie` also has a legacy `Port` attribute for cases where ports are explicitly specified, but it **does not replace** application-level session separation.

### 4.2. Path restricts which requests receive the cookie

The cookie:

~~~http
Set-Cookie: sid=alpha; Path=/private; HttpOnly
~~~

will be considered for paths within the `/private` scope, for example:

~~~text
/private/check     -> matches
/private/account   -> matches
/public/check      -> does not match
~~~

The local Java example below directly verifies that `/private/check` carries the cookie while `/public/check` does not.

**Path is a cookie-sending rule, not an authorization barrier.** Do not rely on changing paths to protect sensitive operations: the server must check the session, user, role, and permissions on **every request**.

### 4.3. Secure

A cookie with the attribute:

~~~http
Set-Cookie: tlsOnly=beta; Path=/; Secure; HttpOnly
~~~

should only be sent over an appropriately secure protocol, typically HTTPS. In this Java example, the `Secure` cookie is **not sent over `http://127.0.0.1`**, even if the store received the info from an HTTP response.

For production applications with session authentication, transmit cookies over HTTPS, configure TLS properly, and never send session IDs over plain HTTP. **Do not infer that the `Secure` attribute encrypts the cookie value itself in memory or in the cookie store**: it restricts the context in which the cookie is sent; in-process data must still be protected.

### 4.4. HttpOnly

`HttpCookie.isHttpOnly()` indicates whether the cookie has the `HttpOnly` flag. In browsers, this attribute is intended to prevent JavaScript from reading the cookie via script APIs such as `document.cookie`; it **does not** prevent Java code with access to `CookieStore` from calling `cookie.getValue()`.

**Important realization:** Java `HttpClient` is not a browser with HTML documents, a top-level site, a script sandbox, and user interaction policies. `HttpOnly` cannot be treated as an access-control boundary inside a multi-tenant Java process. Never write session cookies directly into logs, analytics, exception messages, or debug output.

### 4.5. SameSite and modern browser rules

Modern servers commonly use:

~~~http
Set-Cookie: sid=...; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`SameSite` controls cross-site cases in a **browser context**, helping mitigate certain forms of CSRF. **Java 11 `HttpCookie` does not provide `getSameSite()` or `setSameSite()` in its public API.** Do not assume `CookieManager` emulates full SameSite algorithms, cookie prefixes, partitioned cookies, or modern third-party cookie policies like a browser.

For a **Java server issuing cookies to browsers**, apply current rules in your framework/HTTP layer and test on real browsers. For a **Java backend HTTP client**, do not use a server-issued `SameSite` flag as the sole protection against sending cross-site requests: the Java HTTP client architecture must enforce its own access permissions, URL sources, and credential policies.

## 5. Time scope: session cookies are not the same as server sessions

### 5.1. `HttpCookie.getMaxAge()`

The `HttpCookie` Javadoc describes `maxAge` in seconds:

| max-age value | Meaning |
| --- | --- |
| **`-1`** (default if unset) | A **session**-style cookie, not requested to be stored persistently; in browser contexts, typically lives until the browser session ends. |
| **`0`** | Requests that the cookie be discarded immediately. The server can send `Set-Cookie` with the same name/path and `Max-Age=0` to request deletion. |
| **`> 0`** | The cookie has the corresponding maximum lifetime, in seconds. |

The cookie:

~~~http
Set-Cookie: sid=alpha; Path=/private; HttpOnly
~~~

without `Max-Age` yields `HttpCookie.getMaxAge() == -1` in the Java 11 example. However, because `CookieManager` holds cookies **in RAM** by default, a Java backend has no "browser tab closed" event to automatically clear session-type cookies. The cookie can remain in the same `CookieStore` as long as you have not deleted/revoked it, it has not expired per the applicable rules, or the process has not terminated.

Do not call `HttpClient.newBuilder().build()` to create a new client and think the old session is terminated: if the new client **shares the same `CookieManager`**, it still receives the same cookies. Conversely, if another client uses a **separate store**, it does not automatically inherit the old client's cookies.

### 5.2. In-memory does not mean timeless

`new CookieManager()` uses an in-memory cookie store by default; **it does not automatically persist cookies to a file or database**. A cookie with `Max-Age=3600` can expire after that duration in the current store, yet having a 3600-second lifetime **does not make an in-memory store persistent across JVM restarts**. If an application genuinely needs to restore cookies after a restart, it needs a custom `CookieStore` with persistent storage plus expiration handling, secret protection, synchronization, and format versioning.

For login sessions, writing session IDs to disk typically increases account-compromise risk unless designed with proper security. Establish clear business requirements before choosing persistence.

### 5.3. Client-side sign-out vs. server-side session invalidation

There are at least two distinct actions:

**Deleting cookies on the client:**

~~~java
jar.getCookieStore().removeAll();
~~~

This removes **all cookies in the jar**; suitable when the jar belongs to a single session that may be wiped completely. If the jar spans multiple domains/applications, this can delete too broadly; use `remove(uri, cookie)` targeting the specific cookie or organize separate jars from the start.

**Invalidating the session on the server:** the server revokes the session ID/token, updates login state, and may return:

~~~http
Set-Cookie: sid=; Path=/private; Max-Age=0; HttpOnly
~~~

Scope attributes such as `Path`/`Domain` must match the cookie to be deleted. **Deleting only on the client does not prove the server has revoked the session**; if another copy of the session ID still exists elsewhere, the server might still accept it if not invalidated. In real applications, logout must be handled on both sides per the authentication contract.

## 6. Standalone Java 11 example: managing session cookies with a local HTTP server

To avoid Internet dependencies, this program uses a `127.0.0.1` loopback HTTP server on an OS-chosen port. The server exposes:

- `/login`: returns `Set-Cookie: sid=alpha; Path=/private; HttpOnly`.
- `/private/check`: echoes the received `Cookie` header to inspect cookie-sending behavior.
- `/public/check`: same hostname, but a path outside the `/private` cookie scope.
- `/secure`: returns a `Secure` cookie to verify it is not sent over HTTP.
- `/logout`: returns `Set-Cookie` with the same name/path and `Max-Age=0` for deletion.

**Note:** this server is a **test fixture**, not a real login template. Hard-coded `sid=alpha`, unencrypted HTTP, echoing cookies in responses, and having no actual user authentication are choices **used only on loopback for easy observation**. Never put this kind of login/cookie-echo pattern into production.

Create file **CookieSessionDemo.java**:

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

public class CookieSessionDemo {
    private static void check(boolean valid, String detail) {
        if (!valid) throw new AssertionError(detail);
    }

    private static void reply(HttpExchange exchange, int status, String content)
            throws IOException {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=UTF-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    private static void login(HttpExchange exchange) throws IOException {
        exchange.getResponseHeaders().add(
                "Set-Cookie", "sid=alpha; Path=/private; HttpOnly");
        reply(exchange, 200, "logged-in");
    }

    private static void destroy(HttpExchange exchange) throws IOException {
        exchange.getResponseHeaders().add(
                "Set-Cookie", "sid=expired; Path=/private; Max-Age=0; HttpOnly");
        reply(exchange, 200, "signed-out");
    }

    private static void secure(HttpExchange exchange) throws IOException {
        exchange.getResponseHeaders().add(
                "Set-Cookie", "tlsOnly=beta; Path=/; Secure; HttpOnly");
        reply(exchange, 200, "secure-cookie-set");
    }

    private static void echo(HttpExchange exchange) throws IOException {
        List<String> cookies = exchange.getRequestHeaders().get("Cookie");
        String header = cookies == null ? "" : String.join("; ", cookies);
        reply(exchange, 200, header);
    }

    private static HttpResponse<String> get(HttpClient client, URI root,
                                            String endpoint) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(root.resolve(endpoint))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
        return client.send(request, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));
    }

    private static HttpClient client(CookieManager manager) {
        return HttpClient.newBuilder()
                .cookieHandler(manager)
                .connectTimeout(Duration.ofSeconds(3))
                .version(HttpClient.Version.HTTP_1_1)
                .build();
    }

    private static boolean contains(HttpResponse<String> result, String item) {
        return result.body().contains(item);
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService threads = Executors.newFixedThreadPool(2);
        server.setExecutor(threads);
        server.createContext("/login", CookieSessionDemo::login);
        server.createContext("/logout", CookieSessionDemo::destroy);
        server.createContext("/secure", CookieSessionDemo::secure);
        server.createContext("/private/check", CookieSessionDemo::echo);
        server.createContext("/public/check", CookieSessionDemo::echo);
        server.start();

        try {
            URI root = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");
            CookieManager aliceJar = new CookieManager(
                    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            HttpClient alice = client(aliceJar);
            HttpClient anonymous = HttpClient.newBuilder().build();
            HttpClient bob = client(new CookieManager(
                    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER));

            check(anonymous.cookieHandler().isEmpty(),
                    "new builder has no cookie handler by default");
            check(!contains(get(anonymous, root, "/private/check"), "sid="),
                    "anonymous must not send cookie");
            check(get(alice, root, "/login").statusCode() == 200,
                    "login response");
            check(contains(get(alice, root, "/private/check"), "sid=alpha"),
                    "same cookie manager should send session cookie");
            System.out.println("PASS configured CookieManager and login");

            check(!contains(get(alice, root, "/public/check"), "sid="),
                    "Path=/private cookie cannot go to /public");
            check(!contains(get(bob, root, "/private/check"), "sid="),
                    "separate CookieManager isolates users");
            check(!contains(get(anonymous, root, "/private/check"), "sid="),
                    "client without handler remains anonymous");
            System.out.println("PASS path and session isolation");

            List<HttpCookie> all = aliceJar.getCookieStore().getCookies();
            HttpCookie sid = all.stream()
                    .filter(c -> "sid".equals(c.getName()))
                    .findFirst()
                    .orElseThrow(() -> new AssertionError("sid not stored"));
            check(sid.getMaxAge() == -1, "missing Max-Age is session cookie");
            check(sid.isHttpOnly(), "HttpOnly attribute parsed");
            check("/private".equals(sid.getPath()), "Path attribute parsed");
            check(!sid.hasExpired(), "new session cookie not expired");
            System.out.println("PASS session cookie attributes");

            HttpClient shared = client(aliceJar);
            check(contains(get(shared, root, "/private/check"), "sid=alpha"),
                    "different client can share cookie manager explicitly");
            System.out.println("PASS explicit store sharing");

            check(get(alice, root, "/secure").statusCode() == 200,
                    "secure cookie response");
            check(!contains(get(alice, root, "/private/check"), "tlsOnly="),
                    "Secure cookie must not be sent over HTTP");
            System.out.println("PASS Secure excluded from HTTP");

            check(get(alice, root, "/logout").statusCode() == 200,
                    "logout response");
            check(!contains(get(alice, root, "/private/check"), "sid="),
                    "Max-Age=0 must remove session cookie");
            System.out.println("PASS Max-Age zero deletes cookie");

            CookieManager reject = new CookieManager(
                    null, CookiePolicy.ACCEPT_NONE);
            HttpClient denied = client(reject);
            check(get(denied, root, "/login").statusCode() == 200,
                    "login endpoint status for reject policy");
            check(reject.getCookieStore().getCookies().isEmpty(),
                    "ACCEPT_NONE must not store response cookies");
            check(!contains(get(denied, root, "/private/check"), "sid="),
                    "reject policy never sends session cookie");
            System.out.println("PASS ACCEPT_NONE policy");

            CookieManager clearJar = new CookieManager(
                    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            HttpClient clearClient = client(clearJar);
            get(clearClient, root, "/login");
            check(contains(get(clearClient, root, "/private/check"), "sid="),
                    "initial cookie before clear");
            clearJar.getCookieStore().removeAll();
            check(!contains(get(clearClient, root, "/private/check"), "sid="),
                    "clear store must remove session");
            System.out.println("PASS explicit session clearing");

            System.out.println("ALL COOKIE SESSION TESTS PASSED");
        } finally {
            server.stop(0);
            threads.shutdownNow();
        }
    }
}
~~~

### Compiling and running

Use JDK 11 (or a newer JDK capable of compiling targeting Java 11). `jdk.httpserver` is used only to run the test server on loopback, not as a third-party HTTP Client library:

~~~bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 CookieSessionDemo.java
java --add-modules jdk.httpserver -cp . CookieSessionDemo
~~~

Exact stdout when all assertions pass:

~~~text
PASS configured CookieManager and login
PASS path and session isolation
PASS session cookie attributes
PASS explicit store sharing
PASS Secure excluded from HTTP
PASS Max-Age zero deletes cookie
PASS ACCEPT_NONE policy
PASS explicit session clearing
ALL COOKIE SESSION TESTS PASSED
~~~

The program deliberately uses a server on a dynamic port, simple cookie values, GET requests, and `BodyHandlers.ofString(UTF_8)`. No APIs newer than Java 11 are needed: `HttpClient.cookieHandler()` returns `Optional`, `CookieManager.getCookieStore()` accesses the store, and `HttpCookie.getMaxAge/isHttpOnly/getPath` read attributes; all are in JDK 11.

What each case tests individually:

| Case | Evidence |
| --- | --- |
| CookieManager configured | Cookie `sid` is issued by the server and the `HttpClient` attached to the jar sends it back on matching requests. |
| Path scope | `/private/check` sees `sid` while `/public/check` does not. |
| Isolation | Bob's separate jar and the handlerless client do not have Alice's cookie. |
| Session attributes | `getMaxAge() == -1`, `isHttpOnly() == true`, `getPath() == "/private"`. |
| Explicit sharing | Another client using the **same `aliceJar`** receives the same cookie. |
| Secure | The `Secure` cookie is not emitted over loopback HTTP. |
| Max-Age=0 | Deletion header with matching name/path makes `sid` disappear on subsequent requests. |
| ACCEPT_NONE | The store does not accept the cookie and subsequent requests send no cookie. |
| Manual clearing | `CookieStore.removeAll()` clears the session state of the designated store. |

In this example, `anonymous.cookieHandler().isEmpty()` directly verifies that a client without a CookieHandler attached has none. Merely instantiating `CookieManager` and **forgetting to pass it to the builder** will not produce the same effect.

When running on a newer JDK, compiling with `--release 11` ensures the source uses only public Java 11 APIs and declared modules. For Java 11 deployment confidence, you should also run this same test on an **actual Java 11 runtime** in CI.

## 7. Testing session scope in production

The test above illustrates only one host and a few paths. A real service may involve multiple hostnames, subdomains, proxies, redirects, tenants, JVMs, and environments. Organize the following tests.

### 7.1. Scope test matrix

| Scenario | Expected verification |
| --- | --- |
| Login A, second request with client A sharing the jar | Valid cookie is sent back. |
| Login A, request with client B having a separate jar | Cookie A is not seen. |
| Create new client C explicitly reusing jar A | Cookie A is seen if scope matches. |
| Path `/private` vs. `/public` | `Path=/private` cookie does not leave its allowed path. |
| `Secure` cookie, request over HTTP | `Secure` cookie is not sent over plain HTTP. |
| Expired cookie or `Max-Age=0` | Expired/deleted cookie is not sent. |
| `ACCEPT_NONE` | Rejects new cookies from responses. |
| Different hostname | Cookie is only sent if host/domain rules match. |
| Same hostname, different port | Do not assume port is a boundary; test against actual client/server rules. |
| Redirect to a different host | Cookie must not leak to out-of-scope hosts; test redirect policy too. |
| Reusing client after jar is cleared | Deleted cookies are not reused. |
| Runtime/server restart | Do not assume an in-memory store still exists or the server still accepts old session IDs. |

**Security note:** never run session tests using real login cookies and write them to output files. Use test accounts, synthetic session IDs, internal/localhost endpoints, and clean up data after runs.

### 7.2. HTTPS testing is needed at the integration layer

The demo uses loopback HTTP to prove that a `Secure` cookie **is not sent** without TLS. It does **not** prove that a production system has TLS configured properly, is free from downgrades, handles certificate chains safely, or matches full browser cookie policies.

Real systems require integration tests over HTTPS with valid test certificates, proper domains, redirect policies, proxies, and credentials. Never disable TLS verification just to make cookie tests pass.

### 7.3. Inspecting CookieStore when debugging

~~~java
CookieStore store = jar.getCookieStore();
List<HttpCookie> cookies = store.getCookies();

for (HttpCookie cookie : cookies) {
    System.out.println(cookie.getName()
            + " path=" + cookie.getPath()
            + " secure=" + cookie.getSecure()
            + " httpOnly=" + cookie.isHttpOnly());
}
~~~

This is an **illustrative snippet** meant only for test data; it prints **metadata**, not `cookie.getValue()`. In production, never log sensitive tokens/cookies even at debug level, because logs are often retained for a long time and readable by many people/systems.

`CookieStore.getCookies()` returns the list of non-expired cookies; to view cookies for a specific URI, you can use `store.get(uri)`. However, `CookieManager.get(uri, headers)` also applies rules such as path/secure when building headers, so **being listed in the store does not mean every cookie is sent to every URL**.

## 8. Common mistakes and misconceptions

1. **Assuming Java 11 `HttpClient` stores cookies by default.** You must explicitly configure `.cookieHandler(...)` if you want cookie management.
2. **Calling `CookieHandler.setDefault` and assuming every built HttpClient will use the new handler.** Use the builder explicitly and avoid relying on global state.
3. **Using a single shared cookie jar for all backend users.** User A's session cookie can appear in user B's requests; separate jars by identity and manage their lifecycle.
4. **Thinking session cookies expire when an HttpClient instance is closed.** Cookies live in the `CookieStore`; the same store can still be used by another client.
5. **Thinking `getMaxAge() == -1` means the cookie must be deleted immediately.** That is a session cookie, not `Max-Age=0`.
6. **Thinking `Max-Age=3600` causes cookies to be written to disk by default.** The in-memory store still has no persistence across JVM restarts.
7. **Treating `Path` as server authorization.** Path only restricts cookie sending; the server must check permissions separately.
8. **Treating hostname + port as a session boundary.** Normal cookies are not isolated by port alone; avoid sharing a host with sensitive cookies across untrusted environments.
9. **Thinking `HttpOnly` protects cookies from Java backend code with store access.** It targets browser scripting contexts; Java code can still read the value from `HttpCookie`.
10. **Thinking `Secure` proves the session ID is encrypted in RAM or logs.** `Secure` restricts the sending transport; you still need TLS, secret protection, and restricted logging.
11. **Assuming `CookieManager` enforces full SameSite and modern browser policies.** Java 11 `HttpCookie` has no SameSite getter/setter in its public API; do not use it to emulate the browser security model.
12. **Enabling `ACCEPT_ALL` to fix domain/path errors.** Broadens cookie acceptance; inspect `Set-Cookie`, policy, and host first.
13. **Deleting client cookies only and treating logout as completely secure.** The server must invalidate the session/token per policy; an exposed cookie can still be used if the server accepts it.
14. **Manually setting the `Cookie` header on every request with concatenated strings.** Easy to send to the wrong hostname/path, ignore expiration, and leak secrets; use a configured and tested handler/store.
15. **Logging full `Set-Cookie` or `Cookie` headers.** Can expose session identifiers; log only low-sensitivity metadata.
16. **Not checking HTTP status after login.** The server may return 401/403/500 with missing or invalid cookies; verify business state before assuming login succeeded.
17. **Forgetting to check redirects.** When the client follows redirects across hosts/protocols, ensure cookies are only sent within the intended scope and selected policy.
18. **Writing a persistent CookieStore without a security policy.** Requires proper encryption, access control, expiration handling, thread synchronization, corruption protection, and avoiding keeping session data beyond its lifetime.
19. **Thinking SameSite replaces CSRF protection for a Java backend.** SameSite applies in browser contexts; backend APIs must authenticate/authorize and verify request origin under their own model.

## 9. Self-assessment questions

**1.** Is `CookieManager` an HTTP client?

**Answer:** No. It is a concrete **`CookieHandler`** managing policy + store. `java.net.http.HttpClient` is the object that sends requests; pass the manager into `HttpClient.Builder.cookieHandler(...)`.

**2.** Can two different `HttpClient` instances share the same session cookie?

**Answer:** Yes, if configured to use a **shared `CookieManager`/CookieStore** and the URL matches scope. Two clients with different jars do not automatically share cookies.

**3.** Is calling `CookieHandler.setDefault(new CookieManager())` the recommended way to configure cookies for a Java 11 HttpClient?

**Answer:** Do not rely on it. Use `HttpClient.newBuilder().cookieHandler(manager)` to explicitly specify that client's handler.

**4.** Does a `Path=/private` cookie accompany a `/public/check` request?

**Answer:** Not according to Java 11 `CookieManager` testing; it is only sent within matching path scope. Even so, path is not an authorization mechanism.

**5.** Is a `Secure` cookie sent over plain HTTP?

**Answer:** No; the example verifies that Java `CookieManager` excludes that cookie from requests to `http://127.0.0.1`. In production, use HTTPS properly.

**6.** Does `HttpOnly` prevent `jar.getCookieStore().getCookies()` from reading the cookie?

**Answer:** No. `HttpOnly` is a restriction on browser scripting, not a Java access-control system within the same process.

**7.** What does `HttpCookie.getMaxAge() == -1` mean? Is it deleted immediately?

**Answer:** A session cookie, not designed for persistent storage; **it is not deleted immediately**. Distinguish it from `Max-Age=0`.

**8.** If the server returns `Max-Age=3600`, will the cookie survive a JVM restart?

**Answer:** Not guaranteed when using the default `CookieManager`, because the store is in-memory. Persistence requires a custom design, which also carries security risks.

**9.** If an application needs to clear all cookies of an isolated session, which method works?

**Answer:** `jar.getCookieStore().removeAll()` deletes all cookies **in that jar**. Use it only when the jar belongs to a scope safe to wipe, and combine with server-side invalidation on logout.

**10.** Does `CookiePolicy.ACCEPT_NONE` mean requests will never contain a `Cookie` header from any source?

**Answer:** No. It rejects **storing cookies delivered by responses** through the manager. Do not generalize this to headers added manually by other code; audit the full request-building path.

**11.** A server needs to protect endpoints by role. Can it rely solely on cookie Path or HttpOnly?

**Answer:** No. The server must authenticate the session and check authorization on every request. Domain/Path/Secure/HttpOnly are cookie transport/storage attributes and do not replace authorization.

**12.** Why should you not assume Java `CookieManager` behaves like Chrome/Safari regarding SameSite?

**Answer:** Java 11 `HttpCookie` has no dedicated SameSite API; browsers have site contexts, scripts, navigation, third-party policies, and dedicated rules. A Java backend HTTP client does not represent that entire context.

## 10. Project application checklist

- [ ] Understand the exact flow `Set-Cookie` → `CookieHandler.put` → `CookieStore` → `CookieHandler.get` → `Cookie`.
- [ ] Configure `HttpClient.Builder.cookieHandler(manager)` explicitly without relying on global state.
- [ ] Choose `CookiePolicy.ACCEPT_ORIGINAL_SERVER` or an appropriate policy and avoid indiscriminate `ACCEPT_ALL`.
- [ ] Separate CookieManagers across sessions/identities that must not share cookies.
- [ ] Verify host/domain/path/port, `Secure`, `HttpOnly`, `Max-Age`, and redirects with real tests.
- [ ] Distinguish session cookies, in-memory CookieStore, client lifetime, and server session expiration.
- [ ] Clear cookies within the proper scope on logout while also revoking the session on the server.
- [ ] Never log cookie values/session IDs, and use HTTPS for real sessions.
- [ ] Do not treat Java CookieManager as a browser SameSite/CSRF engine.
- [ ] Successfully run `CookieSessionDemo.java` with `javac --release 11 --add-modules jdk.httpserver`.
- [ ] Have HTTPS integration tests and per-user/tenant isolation tests before deploying to multi-user environments.

## Official documentation and security references

1. [Java SE 11 — `HttpClient.Builder.cookieHandler(CookieHandler)`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
2. [Java SE 11 — `HttpClient.cookieHandler()` and client configuration](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
3. [Java SE 11 — `CookieHandler`: `get`/`put` and system-wide default](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/CookieHandler.html)
4. [Java SE 11 — `CookieManager`: CookiePolicy + CookieStore](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/CookieManager.html)
5. [Java SE 11 — `CookiePolicy`: ACCEPT_ALL, ACCEPT_NONE, ACCEPT_ORIGINAL_SERVER](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/CookiePolicy.html)
6. [Java SE 11 — `CookieStore`: get/add/remove/removeAll](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/CookieStore.html)
7. [Java SE 11 — `HttpCookie`: Max-Age, Domain, Path, Secure, HttpOnly](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/HttpCookie.html)
8. [Java SE 26 — `CookieManager`: cross-reference for API continuing to be supported](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/CookieManager.html)
9. [MDN HTTP Cookies — domain, path, SameSite, Secure, and HttpOnly in modern browsers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies)
