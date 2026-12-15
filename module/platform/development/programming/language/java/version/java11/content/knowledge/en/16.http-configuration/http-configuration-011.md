# Testing Proxies, Redirects, and Session Isolation with the Java HTTP Client (Java 11+)

## 1. Lesson goal: verifying HTTP configuration with real evidence

An `HttpClient` can route through a proxy, follow HTTP redirects automatically, and manage cookies/sessions if the application supplies a `CookieHandler`. These behaviors sit at the boundary between **client configuration**, **request routing**, **server responses**, and **application-owned state**. Reading `HttpClient.Builder` alone is not enough to tell which proxy a program actually traversed, how many redirects it followed, or whether it accidentally shared another account's cookies.

This lesson uses **Java 11 `java.net.http` APIs**, still supported in current JDKs, to address three testing problems:

1. **Proxy** — prove requests use the configured proxy route or go direct under `NO_PROXY`, rather than merely inferring from calling `proxy(...)` on the builder.
2. **Redirect** — distinguish `NEVER`/`NORMAL`/`ALWAYS` policies, inspect HTTP 3xx codes, `Location`, final URI, `previousResponse()`, and potential effects on methods/credentials.
3. **Session isolation** — prove each client/user group has its own `CookieManager` when required, and that a session cookie created in client A **never appears** in client B's requests.

Understand that **session** here means **login state / HTTP cookies managed by the application**, not a special session protocol invented by `HttpClient`. Connection pooling, TLS sessions, cookie jars, request headers, and application tokens are distinct concepts. Never treat "instantiating two `HttpClient` objects" as a guarantee that all related state is isolated if mutable configuration objects are still shared.

### Observable outcomes

~~~text
            HTTP Client A               HTTP Client B
             |      |                        |
             |      +---- CookieManager A    +---- CookieManager B
             |                               |
             +-- proxy / redirect policy     +-- separate proxy / redirect policy
                          |
                       HTTP request
                          |
                 +--------+--------+
                 |                 |
             proxy server      origin server
                 |                 |
          log/receive req    302, Set-Cookie, echo Cookie
                 |                 |
                 +--------+--------+
                          |
                 HttpResponse<T>
               status / headers / uri / body
                          |
                 Assert against expectations
~~~

In good tests, **servers and proxies are test-controlled fixtures**, traffic stays on loopback, and responses are deterministic. This avoids relying on the Internet, corporate proxies, browsers, wall-clock timing, or third-party services.

## 2. Distinguishing client, request, and response configuration

### `HttpClient`: configuration reused across many requests

~~~java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .followRedirects(HttpClient.Redirect.NORMAL)
        .proxy(HttpClient.Builder.NO_PROXY)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

**Illustrative code**, requiring `HttpClient` and `Duration` imports inside a class/method. These settings belong to one **client instance**. An `HttpClient` created via the builder has immutable configuration after `build()` and can be reused many times. The builder itself is mutable and **not thread-safe** under concurrent modification.

Inspectable properties:

~~~java
client.followRedirects();          // Redirect.NORMAL in the example
client.proxy().isPresent();        // true because an explicit selector was passed
client.version();                  // Preferred HTTP version
client.cookieHandler().isPresent();// false if no CookieHandler was configured
~~~

**Illustrative code**: calling `client.proxy().isPresent()` only confirms a `ProxySelector` was **explicitly supplied**; it **does not verify requests actually went through a proxy**, and `Optional.empty()` **does not guarantee no default proxy is used**. To force direct connections in a test, pass `HttpClient.Builder.NO_PROXY` rather than relying on the host machine's network setup.

### `HttpRequest`: describes an individual call

~~~java
HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/items"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

This request is an **illustrative configuration snippet** and sends nothing to the Internet. URI, method, headers, and request timeout live on `HttpRequest`. It **does not carry its own cookie jar**; cookies, if any, come from the client's `CookieHandler` and cookie domain/path/secure rules.

### `HttpResponse<T>`: evidence on the receiving side

After `send(...)` or `sendAsync(...)`:

| Property | Meaning in tests |
| --- | --- |
| `response.statusCode()` | Actual response code: 200, 302, 404, 407, etc. |
| `response.headers()` | Inspect `Location`, `Set-Cookie`, or fixture-set headers |
| `response.uri()` | Response URI; may be the final target URI after redirects |
| `response.request()` | Request corresponding to this response; after redirects, may be the **redirected** request rather than the initial one |
| `response.previousResponse()` | May hold intermediate responses from redirects/authentication |
| `response.body()` | Data produced by the chosen `BodyHandler<T>` |
| `response.version()` | Actual HTTP version used |

When `response.previousResponse().isPresent()`, the **body of an intermediate response returned by `previousResponse()` is `null`** per the `HttpResponse` contract. Do not attempt to parse those intermediate bodies as application payloads.

## 3. Proxy testing: test the traffic path, not just the builder

### Configuring an explicit HTTP proxy

~~~java
ProxySelector selector = ProxySelector.of(
        new InetSocketAddress("127.0.0.1", 8888));

HttpClient client = HttpClient.newBuilder()
        .proxy(selector)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

This is **illustrative code** requiring imports for `java.net.ProxySelector`/`InetSocketAddress` and `HttpClient`/`Duration`. Port `8888` is valid only if a proxy is listening there; do not hard-code that number without a fixture.

`ProxySelector.of(address)` creates a fixed proxy selector. In more complex environments, a custom `ProxySelector` can select a proxy or direct connection by `URI`, hostname, and scheme. `HttpClient.Builder.NO_PROXY` is a convenience selector that always returns `Proxy.NO_PROXY` to request direct connections.

**Do not set global proxy properties in a unit test sharing a JVM**, such as `System.setProperty("http.proxyHost", ...)` or `ProxySelector.setDefault(...)`, when the test only intends to configure one client. Global mutations affect parallel tests and create hard-to-reproduce environmental coupling.

### Distinguishing plain HTTP proxying from HTTPS CONNECT

For plain **HTTP** requests through a forward proxy, the client can send the request target in **absolute-form**, such as:

~~~http
GET http://example.invalid/demo HTTP/1.1
Host: example.invalid
~~~

This is a **protocol illustration**, not Java code. The proxy receives the target URI and may forward the request. In Java 11, a simple HTTP server fixture can act as a **stub proxy**: receiving requests and returning a deterministic sentinel response **without forwarding** to an origin. That suffices to prove "the request went to the proxy" without needing external networking.

For **HTTPS** through an HTTP proxy, a `CONNECT` step normally opens a tunnel to the target server before TLS runs inside the tunnel. A fixture that merely answers GET cannot fully verify HTTPS proxying, TLS trust, certificates, or hostname verification. When testing HTTPS proxies, use a proxy fixture supporting `CONNECT` and a TLS test server with test-valid certificates; **never disable certificate validation** just to "make tests pass".

### Pass criteria for proxy tests

- The proxy fixture actually **received** the request targeting a synthetic URI, rather than merely checking `client.proxy().isPresent() == true`.
- The proxy response carries a status/body/header sentinel the origin could not produce.
- When the client uses `NO_PROXY`, requests hit the origin fixture directly without inadvertently depending on system proxies.
- Tests bind OS ephemeral port `0` to avoid colliding on ports like 8080/8888.
- When the proxy rejects or refuses connections, the code observes the appropriate error/status rather than assuming every `IOException` is a "proxy timeout".

**Status `407 Proxy Authentication Required`** comes from the proxy, unlike `401 Unauthorized` from the destination server. When testing authentication, isolate proxy credentials from server credentials and never log usernames/passwords.

## 4. Redirect testing: `NEVER`, `NORMAL`, and `ALWAYS`

Java 11 provides the enum:

~~~java
HttpClient.Redirect.NEVER
HttpClient.Redirect.NORMAL
HttpClient.Redirect.ALWAYS
~~~

Policy is set on `HttpClient.Builder.followRedirects(policy)`:

| Policy | Meaning | When appropriate |
| --- | --- | --- |
| `NEVER` | Do not follow redirects automatically | When inspecting 3xx/`Location` manually and controlling targets |
| `NORMAL` | Follow redirects automatically, **except HTTPS to HTTP** | When standard redirects are desired without downgrading HTTPS to HTTP |
| `ALWAYS` | Allow following redirects including HTTPS to HTTP per policy | Only with explicit justification and controlled downgrade risk |

**The default of `HttpClient` is `Redirect.NEVER`** if no policy is set on the builder. Application code wishing to follow redirects must configure it explicitly.

### Deterministic testing for 302

Origin fixture provides:

~~~text
GET /redirect
    -> HTTP 302
    -> Location: /final

GET /final
    -> HTTP 200
    -> body: final-body
~~~

Under `NEVER`, the test expects `statusCode() == 302` and `headers().firstValue("Location")` to be `/final`; `/final` should not be contacted. Under `NORMAL`, the test expects HTTP 200, `response.uri().getPath().equals("/final")`, and `previousResponse().get().statusCode() == 302`.

Inspecting the intermediate step:

~~~java
HttpResponse<String> followed = client.send(
        request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

int finalStatus = followed.statusCode();
URI finalUri = followed.uri();
int originalRedirectStatus =
        followed.previousResponse().orElseThrow().statusCode();
~~~

**Illustrative code**: assumes a client configured with `Redirect.NORMAL`, a request to the redirect fixture, and checked exception handling. `previousResponse()` can be `Optional.empty()` when no redirect/authentication happened; never call `get()` blindly in general code.

### Redirects can change the HTTP method

Do not assume the HTTP method stays unchanged across redirects. Per Java 11 `HttpClient.Redirect` documentation, **301/302 can convert POST to GET**; `303` likewise has semantics switching to fetching another resource. By contrast, `307/308` are designed to preserve method and body per HTTP semantics, though body replay still depends on the `BodyPublisher`. Therefore, when testing important POST APIs, **verify both method and body at the target origin** rather than checking only the final 200 status.

If a server creates a redirect loop, long chain, or invalid Location, the client can stop following and return a status/error per contract/implementation; tests should set timeouts and **never assume `ALWAYS` means infinite following**.

### Redirect security

- **Cross-origin redirects:** moving from host A to host B changes who receives the request. Inspect `response.uri()` and enforce host/scheme allowlists if URLs can be untrusted.
- **HTTPS → HTTP:** `NORMAL` does not auto-follow downgrades; `ALWAYS` can permit them, which is unsafe for confidential data on the wire.
- **Credentials:** do not assume every implementation strips or preserves `Authorization`, `Cookie` headers, or custom tokens the way your app requires. Test that credentials do not leak across host redirects.
- **SSRF:** if the application fetches externally supplied URLs, redirects can point to internal resources. Validate **every redirected destination**, not only the initial URI.
- **Open redirects:** even a trusted endpoint may return a `Location` to an untrusted host; auto-redirect policies do not replace security rules.
- **Body size:** a misbehaving server may return huge bodies on 3xx/4xx; select bounded body handlers and size limits.

## 5. What does "session isolation" mean when using `HttpClient`?

HTTP itself does not require clients to carry a "login session object". A server may identify clients using `Set-Cookie`/`Cookie`, bearer tokens, mTLS, or custom schemes. `HttpClient` **does not automatically provide an application login session**.

To test isolated cookie sessions, Java provides:

~~~java
CookieManager cookieJarA = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
CookieManager cookieJarB = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient clientA = HttpClient.newBuilder()
        .cookieHandler(cookieJarA)
        .proxy(HttpClient.Builder.NO_PROXY)
        .build();

HttpClient clientB = HttpClient.newBuilder()
        .cookieHandler(cookieJarB)
        .proxy(HttpClient.Builder.NO_PROXY)
        .build();
~~~

**Illustrative code snippet**, requiring imports for `java.net.CookieManager`/`CookiePolicy` and `HttpClient`.

Here there are **two independent `CookieManager` instances**. Because `CookieManager(null, policy)` creates an in-memory `CookieStore` when store is `null`, cookies from A's responses are stored in jar A without **automatically appearing in jar B**. `ACCEPT_ORIGINAL_SERVER` accepts cookies only per server-origin rules, which is more appropriate than `ACCEPT_ALL` in most cases.

### Testing cookies over real HTTP

Fixture provides:

~~~text
Client A: GET /login
Server:   Set-Cookie: SID=alpha; Path=/; HttpOnly

Client A: GET /whoami
Server:   echo Cookie header
Expected: SID=alpha

Client B: GET /whoami
Server:   echo Cookie header
Expected: none
~~~

This test is stronger than merely inspecting `cookieJarA.getCookieStore().getCookies()`, because it proves **the cookie is actually sent in requests** to the matching origin/path. `Secure` cookies require HTTPS; the example in section 7 runs over loopback HTTP and therefore intentionally **omits** `Secure` solely to test logic—not as a production cookie configuration.

### Common causes of session cross-contamination

| Situation | Are sessions isolated? |
| --- | --- |
| Each `HttpClient` receives its **own `CookieManager`** | Cookie jars are isolated if no other shared state exists |
| Two `HttpClient` instances share **one `CookieManager`** | **Not** isolated; both reference the same jar |
| Separate jars per client, yet sharing a token from a global variable | **Not** isolated for tokens |
| No `cookieHandler` set, yet manually adding the same `Cookie` header to every request | **Not** isolated manually |
| Creating two distinct `HttpRequest` objects sent via one client sharing a jar | Requests can share the jar's session |
| Sharing a mutable `Authenticator` holding changing credentials | Risks mixing identities unless carefully synchronized/designed |
| Sharing a proxy while each client has its own jar | Sharing a proxy **does not automatically** share jars; yet proxies/servers may maintain separate logs/state |
| Shared DNS/IP/HTTP connection pool with separate cookies | Do not infer a cookie leak solely from shared host/IP; inspect actual sent cookies/tokens |

**The isolation boundary spans the entire identity context**, not just client variable names. In multi-tenant/multi-user systems, enforce separate ownership for cookie jars, token providers, authentication, request headers, and logging. Never reuse a `CookieManager` or HTTP client holding user A's credentials for user B.

### Independent sessions do not mean completely separate connections

An `HttpClient` may manage and reuse connections internally as an HTTP transport optimization. Two new `HttpClient` instances have independent configurations, though exact pooling/resource scope depends on the implementation. A **cookie session** is a different layer: it is defined by cookies/headers and server state, not one socket per session.

Do not rely on ephemeral ports, TCP connection IDs, or IP addresses to verify two users have separate sessions. **Observing the actual HTTP headers sent and server state** is the proper test target.

### More thorough cookie testing

Beyond a simple login example, real systems require testing `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, expiry, logout, and `CookieHandler` policies against application requirements. Do not assume Java `HttpClient` mirrors every modern browser cookie rule; session-bearing servers must be tested with the exact client/runtime in use.

Never log real cookie/session ID values, send real tokens to stub proxies, or embed userinfo in URLs to "simulate" credentials in logs.

## 6. Preparing test fixtures: origin server and stub proxy

A clean test design uses two servers on `127.0.0.1` and **ephemeral ports**:

| Fixture | Endpoint | Fixed behavior |
| --- | --- | --- |
| Origin | `/redirect` | Returns 302 and `Location: /final` |
| Origin | `/final` | Returns 200, body `final-body` |
| Origin | `/login` | Returns `Set-Cookie: SID=alpha; Path=/; HttpOnly` |
| Origin | `/whoami` | Echoes request `Cookie` if present; otherwise returns `none` |
| Proxy stub | `/` | Receives absolute-form requests and returns a sentinel; **does not forward** to origin |

Clarify the exact nature of the proxy stub:

- It is **not a complete forward proxy**; it serves only to prove `HttpClient` sends requests to the proxy address when configured.
- Real HTTP proxy tests typically verify **absolute-form request targets** for HTTP, and HTTPS tests must handle `CONNECT`/TLS.
- Do not use a real Internet hostname as the proxy stub's target. For example, use `test-target.invalid` in the `.invalid` TLD, and have the proxy stub reply locally. The demo has no reason to contact the Internet.
- Results do not depend on multi-threaded request ordering because the baseline checks run sequential `client.send` calls rather than racing parallel requests to the same endpoint.

**Never start servers in tests without calling `stop(0)` in `finally`.** Failing to clean up fixtures leaves sockets open, leaking resources or hanging CI runs.

## 7. Complete Java 11 example: testing all three behaviors

This program uses **no external libraries**, only the Java SE HTTP Client and the `jdk.httpserver` module included in standard JDKs. It tests `NEVER`/`NORMAL` redirects, two isolated cookie jars, and an HTTP stub proxy. `SID=alpha` is strictly a synthetic loopback demo value.

Create file **HttpConfigIsolationDemo.java**:

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class HttpConfigIsolationDemo {
    public static void main(String[] args) throws Exception {
        HttpServer origin = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        HttpServer proxy = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        origin.createContext("/redirect", exchange -> {
            exchange.getResponseHeaders().set("Location", "/final");
            exchange.sendResponseHeaders(302, -1);
            exchange.close();
        });
        origin.createContext("/final",
                exchange -> reply(exchange, 200, "final-body"));
        origin.createContext("/login", exchange -> {
            exchange.getResponseHeaders().set(
                    "Set-Cookie", "SID=alpha; Path=/; HttpOnly");
            reply(exchange, 200, "logged-in");
        });
        origin.createContext("/whoami", exchange -> {
            String cookie = exchange.getRequestHeaders().getFirst("Cookie");
            reply(exchange, 200, cookie == null ? "none" : cookie);
        });
        proxy.createContext("/", exchange -> {
            boolean absoluteForm = exchange.getRequestURI().isAbsolute();
            reply(exchange, 200, absoluteForm
                    ? "proxy-received-absolute-uri" : "proxy-received-relative-uri");
        });

        origin.start();
        proxy.start();
        try {
            URI base = URI.create("http://127.0.0.1:"
                    + origin.getAddress().getPort() + "/");
            HttpClient noRedirect = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .proxy(HttpClient.Builder.NO_PROXY)
                    .build();
            HttpClient followRedirect = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .followRedirects(HttpClient.Redirect.NORMAL)
                    .proxy(HttpClient.Builder.NO_PROXY)
                    .build();

            HttpRequest redirect = get(base.resolve("redirect"));
            HttpResponse<String> raw = noRedirect.send(redirect,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            HttpResponse<String> followed = followRedirect.send(redirect,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            System.out.println("neverStatus=" + raw.statusCode());
            System.out.println("neverLocation=" +
                    raw.headers().firstValue("Location").orElse("missing"));
            System.out.println("normalStatus=" + followed.statusCode());
            System.out.println("normalPath=" + followed.uri().getPath());
            System.out.println("previousStatus=" +
                    followed.previousResponse().orElseThrow().statusCode());
            System.out.println("previousBodyIsNull=" +
                    (followed.previousResponse().orElseThrow().body() == null));

            CookieManager jarA = new CookieManager(
                    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            CookieManager jarB = new CookieManager(
                    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            HttpClient sessionA = HttpClient.newBuilder()
                    .proxy(HttpClient.Builder.NO_PROXY)
                    .cookieHandler(jarA).build();
            HttpClient sessionB = HttpClient.newBuilder()
                    .proxy(HttpClient.Builder.NO_PROXY)
                    .cookieHandler(jarB).build();

            sessionA.send(get(base.resolve("login")),
                    HttpResponse.BodyHandlers.discarding());
            String cookieA = sessionA.send(get(base.resolve("whoami")),
                    HttpResponse.BodyHandlers.ofString()).body();
            String cookieB = sessionB.send(get(base.resolve("whoami")),
                    HttpResponse.BodyHandlers.ofString()).body();
            System.out.println("sessionACookie=" + cookieA);
            System.out.println("sessionBCookie=" + cookieB);
            System.out.println("jarsDistinct=" + (jarA != jarB));

            HttpClient viaProxy = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .proxy(ProxySelector.of(
                            new InetSocketAddress("127.0.0.1",
                                    proxy.getAddress().getPort())))
                    .build();
            HttpResponse<String> proxyReply = viaProxy.send(
                    get(URI.create("http://test-target.invalid/probe")),
                    HttpResponse.BodyHandlers.ofString());
            System.out.println("proxyStatus=" + proxyReply.statusCode());
            System.out.println("proxyBody=" + proxyReply.body());
            System.out.println("proxyConfigured=" + viaProxy.proxy().isPresent());
        } finally {
            origin.stop(0);
            proxy.stop(0);
        }
    }

    private static HttpRequest get(URI uri) {
        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5)).GET().build();
    }

    private static void reply(HttpExchange exchange, int status,
                              String text) throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        try {
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(status, bytes.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(bytes);
            }
        } finally {
            exchange.close();
        }
    }
}
~~~

Compile and run on a JDK with the `jdk.httpserver` module. `--release 11` enforces using only Java 11 APIs/syntax even when running on newer JDKs:

~~~bash
javac --release 11 --add-modules jdk.httpserver HttpConfigIsolationDemo.java
java --add-modules jdk.httpserver HttpConfigIsolationDemo
~~~

**Verified stdout** (JDK 24, compiled with `--release 11`):

~~~text
neverStatus=302
neverLocation=/final
normalStatus=200
normalPath=/final
previousStatus=302
previousBodyIsNull=true
sessionACookie=SID=alpha
sessionBCookie=none
jarsDistinct=true
proxyStatus=200
proxyBody=proxy-received-absolute-uri
proxyConfigured=true
~~~

### Explanation of each result group

**Redirect group:**

- `neverStatus=302` and `neverLocation=/final` prove that the `NEVER` policy returns the redirect response to the caller without sending a follow-up GET to `/final`.
- `normalStatus=200`, `normalPath=/final` prove that the `NORMAL` client automatically requested the target URI and received the final response.
- `previousStatus=302` and `previousBodyIsNull=true` confirm the client recorded the intermediate response; `previousResponse()`'s body is not retained per the API contract.

**Session isolation group:**

- `sessionACookie=SID=alpha`: `/login` returned `Set-Cookie`, `CookieManager A` stored the cookie, and A's GET `/whoami` sent the matching `Cookie` header.
- `sessionBCookie=none`: client B uses an unauthenticated `CookieManager B`; the server received a request without `Cookie`. This is the **HTTP-layer isolation** condition tests must verify.
- `jarsDistinct=true`: the two clients are configured with two distinct jar instances. Reference identity alone is insufficient, yet combined with server-observed headers it provides strong evidence.

**Proxy group:**

- `proxyStatus=200` and `proxyBody=proxy-received-absolute-uri` confirm the loopback stub proxy received an HTTP request with an absolute URI.
- `proxyConfigured=true` confirms client `viaProxy` has an explicit selector. **Combining both checks** verifies routing behavior; `isPresent()` alone is insufficient.
- Host `test-target.invalid` has no real server. **The stub proxy does not forward** to it; therefore output proves only HTTP proxy routing and absolute request-target formatting—not CONNECT, proxy authentication, or forwarding HTTP to a real destination.

The program always stops both HTTP servers in `finally`. The clients use the Java 11 JDK HTTP Client without `try-with-resources`, since `HttpClient` in Java 11 does not implement `AutoCloseable`; newer Java versions add lifecycle management APIs. In larger applications, manage client lifetimes, threads/executors, body streams, and resource ownership through shutdown cleanly.

## 8. From stdout demos to automated tests with assertions

When using JUnit or another test framework, replace `System.out.println` with assertions on **received values and fixture observations** rather than inspecting text logs. Example:

~~~java
if (raw.statusCode() != 302) {
    throw new AssertionError("NEVER must expose 302");
}
if (followed.statusCode() != 200
        || !"/final".equals(followed.uri().getPath())) {
    throw new AssertionError("NORMAL must reach /final");
}
if (!"SID=alpha".equals(cookieA) || !"none".equals(cookieB)) {
    throw new AssertionError("Cookie jars are not isolated");
}
if (!"proxy-received-absolute-uri".equals(proxyReply.body())) {
    throw new AssertionError("Proxy was not used");
}
~~~

This is **illustrative code meant to follow the variables in the complete program**; it is not standalone and does not create new fixtures. Strengthen tests by counting requests at each server/endpoint:

- `NEVER`: the `/final` fixture is never hit by this redirect.
- `NORMAL`: the `/final` fixture receives the expected redirect request.
- `NO_PROXY`: the origin receives the request directly; the proxy receives nothing from that client.
- `viaProxy`: the proxy receives an absolute-URI request. If using a real forwarding proxy, the origin must also receive the forwarded request; the demo stub intentionally does not forward.
- Sessions A and B: `/whoami` requests carry or omit cookies matching each client's identity. Never check only whether a `Cookie` exists in `CookieStore`.

### A baseline test matrix

| Test case | Setup | Expected |
| --- | --- | --- |
| Redirect off | `Redirect.NEVER`, origin returns 302 + Location | Response preserves 302; caller sees `Location` |
| Redirect on | `Redirect.NORMAL`, /redirect → /final | Response 200, final URI is /final, previous response 302 |
| Redirect HTTPS downgrade | HTTPS URL redirects to HTTP | `NORMAL` does not auto-follow downgrade |
| Redirect loop | A → B → A | Does not loop forever; test bounded timeouts and app policy |
| POST 302 | Origin returns 302 | Verify target method/body per Java 11 Redirect semantics; do not assume POST remains |
| Proxy off | `HttpClient.Builder.NO_PROXY` | Origin receives directly; stub proxy receives nothing |
| Proxy on | `ProxySelector.of(localProxyAddress)` | Stub receives absolute-form HTTP request |
| Proxy unavailable | Proxy intentionally refuses/closes connections | Appropriate transport error; do not always assume timeout |
| Proxy 407 | Stub returns 407 | Verify status and proxy authentication handling policy |
| Session A logged in | A receives Set-Cookie from /login | A sends matching SID on /whoami |
| Session B fresh | B has separate CookieManager | B does not send A's SID |
| Shared-jar negative test | A and B configured with one shared CookieManager | Demonstrates shared-state risk |
| Cookie path/domain | Set-Cookie restricted to specific path/host | Only matching requests carry cookie |
| Cross-origin redirect | Redirects to a different host | No Authorization/token leakage outside policy |
| Concurrency | Multiple concurrent tenants/requests | No state cross-contamination across identity contexts |

This matrix is an **extended test plan**, not a claim that the short program in section 7 executes every case. Some cases require HTTPS test certificates, a CONNECT-capable stub proxy, multiple origin fixtures, or dedicated automation.

## 9. Advanced testing: scenarios that uncover real bugs

### 9.1 Redirects across hostnames / schemes

A same-origin 302 redirect is straightforward. Security bugs usually appear when crossing origins, downgrading HTTPS → HTTP, or redirecting to internal network resources.

When testing cross-origin redirects, spin up **two origin servers** (or appropriately mapped local hostnames). Fixture A returns `Location` pointing to B. Fixture B records:

- Request method and arrived URL.
- Whether sensitive headers like `Authorization`/`Cookie` were sent; **record booleans/synthetic values only**, never log real tokens.
- Hosts/schemes along the path, not just the final HTTP status.

Applications may need a policy blocking redirects outside an allowlist. If using `Redirect.NEVER` and following manually in code, enforce hop limits, schemes, domains/IPs, localhost checks, and method/body rules when building new requests. Only test `https://` with valid TLS servers/certificates—never disable hostname verification.

### 9.2 Redirects with non-replayable request bodies

A `BodyPublisher` backed by a one-shot `InputStream` may not support replay during redirects or authentication challenges. When testing POSTs with bodies, do not rely solely on the final 200 status: the target origin must confirm both the payload content and the method match the contract.

Tests should be grounded in **HTTP method/status semantics** and published Java HTTP Client behavior rather than expecting 301/302/307/308 to behave identically. For APIs with side effects, auto-redirects/retries also risk repeating server-side mutations; consider `Redirect.NEVER` or stricter rules.

### 9.3 Authenticated HTTP proxies

A real proxy may require `Proxy-Authorization` or return 407; the target server may return 401. `HttpClient.Builder.authenticator(...)` is where `Authenticator` is supplied, yet avoid mixing server and proxy credentials carelessly. Test:

1. Proxy rejects unauthenticated requests.
2. Proxy accepts valid test credentials.
3. Origin credentials never appear in requests to unintended hosts.
4. Failed authentication does not trigger infinite retry loops.
5. Secrets are never logged.

Never hard-code production passwords in source/test fixtures; use synthetic values or inject via controlled test environments.

### 9.4 Shared cookie jars break isolation

A very informative negative test:

~~~java
CookieManager shared = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient first = HttpClient.newBuilder()
        .cookieHandler(shared).build();

HttpClient second = HttpClient.newBuilder()
        .cookieHandler(shared).build();
~~~

**Illustrative code**, requiring imports and real HTTP endpoints to test. The two clients here are separate objects, yet both point to the **same `CookieManager`**. A cookie stored by `first` can be sent by `second` if the URI/path/domain match cookie rules. Hence, **`HttpClient` object identity is not a session-isolation mechanism**. In multi-tenant systems, also audit where token providers, copied headers, bearer credentials, and cookie stores live.

### 9.5 Expired/logged-out cookies and server-side sessions

Client cookies are only half of a session. When the server logs out or invalidates a session, the client may still hold the old cookie even though the server no longer accepts it. Conversely, clearing `CookieStore` does not substitute for server-side invalidation when security requires it.

Tests should verify end-to-end: login, cookie is sent, server recognizes user; logout, new/delete cookie is processed; next request is no longer authorized. Never equate "cookie was sent" with "successfully logged in" in all systems.

### 9.6 Concurrent multi-client testing

When running hundreds of parallel requests, never verify sessions via a static mutable `currentCookie` or `activeUser` variable. Every request must carry its own identity context and all callbacks must be thread-safe. `sendAsync(...)` helps generate concurrent test load, provided you await **all futures to complete** and verify each response belongs to the right client/tenant.

When testing changes to a proxy selector or cookie store while requests run, understand the implementation's thread safety. To test immutable client configs, build a new client with the new selector/jar rather than mutating a global and expecting already-built clients to pick it up.

## 10. Signs of weak tests and how to fix them

| Weak sign | Why it is insufficient | Better test |
| --- | --- | --- |
| Calling only `client.proxy().isPresent()` | Does not verify actual request path | Stub proxy records actual requests |
| Relying on `ProxySelector.setDefault` | Environment-dependent, leaks across tests | Give each client an explicit selector |
| Using public/production proxies in tests | Network/service flakiness and potential data leaks | Loopback proxy fixture |
| Redirecting to real Internet URLs | Non-deterministic | Origin fixture returning 302 with fixed Location |
| Asserting only final status 200 | Doesn't prove a redirect occurred | Check final URI, previous response, and request counts |
| Assuming all 3xx are followed | Depends on policy, method, and Location | Assert per response status/URI and policy |
| Sharing a CookieManager and calling it "two sessions" | Shared cookie state | Create separate jars and check HTTP Cookie headers |
| Asserting only `jarA != jarB` | Doesn't verify cookies are sent properly | Server echoes Cookie per client |
| Separate cookie jars while copying a shared token | Identity context still mixed | Check tokens, Authenticator, and headers too |
| Using `previousResponse().body()` | Intermediate bodies return null | Check status/headers/URI instead |
| Calling a stub proxy expecting the origin received it | Stub does not forward | State scope clearly or use a real forwarding proxy |
| Using `Redirect.ALWAYS` for arbitrary URLs | Risk of downgrade/SSRF | Enforce policy/allowlist and validate targets |
| Disabling TLS verification when testing HTTPS | Masks critical certificate bugs | Local CA / valid test certificates |
| Hard-coding ports | CI ports may already be bound | `InetSocketAddress("127.0.0.1", 0)` |
| Forgetting to stop servers | Socket leaks, hanging test suites | `try/finally` with `stop(0)` |
| Printing real cookies/tokens in logs | Information disclosure | Use synthetic values, assert filtered booleans/IDs |
| Assuming any `IOException` is a proxy timeout | Many distinct network errors exist | Classify exceptions/statuses per API |
| Testing on only one JDK | Provider/policy differences exist | Test against Java 11+ targets and deployment JDK |

## 11. Project test implementation checklist

### Setup

- [ ] Use **Java 11+** with `java.net.http`; avoid the old incubator HTTP Client.
- [ ] Start origin/proxy fixtures on `127.0.0.1` and port `0` for OS-assigned ports.
- [ ] Set finite test timeouts via `HttpRequest.Builder.timeout(Duration)` so failures do not hang forever.
- [ ] Configure `HttpClient.Builder.NO_PROXY` for direct tests rather than relying on dev/CI machine proxies.
- [ ] Use only synthetic URLs/domains and synthetic cookies/tokens in tests; never hit production environments.

### Proxy

- [ ] With an HTTP stub proxy, verify **the proxy actually received** the absolute-form request.
- [ ] For HTTPS via proxy, use a test fixture supporting CONNECT/TLS instead of assuming an HTTP stub suffices.
- [ ] Test status 407 / proxy unavailable and error reporting.
- [ ] When proxies require credentials, never mix origin and proxy secrets.

### Redirect

- [ ] Verify `NEVER` receives 302/`Location`.
- [ ] Verify `NORMAL` receives final status/URI and `previousResponse()`.
- [ ] When following redirects automatically, also verify method/body and hop limits per contract.
- [ ] Test cross-origin and HTTPS downgrades in appropriate environments.
- [ ] Prevent redirects from expanding internal access outside allowlists.

### Session

- [ ] Separate `CookieManager`/`CookieStore` instances for isolated identity contexts.
- [ ] Test A logged in, B unauthenticated; verify the server receives `Cookie` only from A.
- [ ] Never share mutable token providers, Auth headers, or mis-scoped `Authenticator` instances.
- [ ] Test cookie domain/path/secure/expiry/logout against a stateful server fixture.
- [ ] Never print real cookies in stdout/logs.

### Cleanup and observation

- [ ] Verify response bodies are consumed/closed per the chosen handler.
- [ ] Stop all HTTP servers/test proxies in `finally`.
- [ ] When running multiple async requests, await results and clean up all futures/streams.
- [ ] Track results by request ID/test case; never confuse direct origin requests with proxied requests.
- [ ] Treat QA as PASS only when backed by **assertions on observable network behavior**, not merely inspecting configured objects.

**Remember:** `HttpClient` proxy, redirect, and cookie configurations must be tested on the **actual HTTP path**. Use loopback origin/proxy fixtures, verify status/`Location`/final URI, and use isolated cookie jars to prevent session cross-contamination. These APIs are **standard Java 11 and remain current**.

## Official references

- [Oracle Java SE 11 — `HttpClient`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): per-instance client configuration, `proxy()`, `cookieHandler()`, `followRedirects()`, default redirect.
- [Oracle Java SE 11 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `proxy(ProxySelector)`, `NO_PROXY`, `cookieHandler(CookieHandler)`, `followRedirects(Redirect)`.
- [Oracle Java SE 11 — `HttpClient.Redirect`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html): `NEVER`/`NORMAL`/`ALWAYS`, downgrades, and method changes on redirect.
- [Oracle Java SE 11 — `HttpResponse<T>`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `uri()`, `request()`, `previousResponse()`, intermediate response body.
- [Oracle Java SE 11 — `ProxySelector`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/ProxySelector.html): `of(InetSocketAddress)`, proxy selection, and default selector.
- [Oracle Java SE 11 — `CookieManager`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/CookieManager.html): CookieHandler, CookieStore, and cookie acceptance policies.
- [Oracle Java SE 11 — `CookiePolicy`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/CookiePolicy.html): `ACCEPT_ORIGINAL_SERVER` and cookie policies.
- [Oracle Java SE 11 — `jdk.httpserver` module](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/module-summary.html): `HttpServer` fixture for dependency-free integration tests.
- [Oracle Java SE 25 — `HttpClient`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP Client APIs remain supported, with lifecycle management additions in newer JDKs.
- [Oracle Java SE 25 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): current proxy, redirect, and cookie configuration.

This lesson uses only APIs supported from Java 11 onward. It does not use `jdk.incubator.httpclient` or legacy techniques, does not claim the stub proxy is a complete HTTPS proxy, and does not assume creating two `HttpClient` objects suffices to isolate all credentials.
