# Header and Cookie Policy Across Multiple Destinations — Java 11+

## Objectives and scope

A Java HTTP Client application may call multiple endpoints: a primary API, an authentication service, a file-download CDN, external partners, or URLs returned in the `Location` header of an HTTP redirect. If you copy every header from destination A to destination B, the application can leak **bearer tokens, API keys, session cookies, and tenant-private data**. Conversely, if cookies are not managed properly, a shared client can send a session cookie to an endpoint the developer assumed was isolated.

Since Java 11, `java.net.http.HttpClient` is the standard API, configuring redirects via `HttpClient.Builder.followRedirects(...)` and cookies via `HttpClient.Builder.cookieHandler(...)`. These APIs remain current in modern Java. This lesson clarifies:

1. **Origin**: scheme, host, and port; a useful trust boundary when deciding whether credentials may be sent to a new URI.
2. **Cookie scope**: host/domain, path, secure, and related attributes; **not equivalent to origin**, specifically not isolated by TCP port.
3. **Header policy**: headers are specified **per `HttpRequest`**, without blindly carrying over `Authorization`, `Cookie`, or API keys when following redirects.
4. **Redirect policy**: distinguishing `NEVER`, `NORMAL`, and `ALWAYS`, and validating each hop when sensitive data is present.
5. **CookieManager/CookieStore**: accepting, storing, and sending cookies within the appropriate client and tenant scope.
6. Hands-on practice with **two loopback HTTP servers** on different ports, compilable and runnable on **Java 11**.

This falls under **HTTP Configuration**. The lesson does not use legacy HTTP libraries, does not assume the Java HTTP Client is a web browser, and does not attribute credential-protection guarantees to the API that its documentation does not promise.

## 1. Origin differs from cookie applicability scope

### 1.1. Same-origin: scheme + host + port

Two URIs share the same origin when they share the same protocol scheme, hostname, and effective port. Default ports are 80 for HTTP and 443 for HTTPS.

| URI A | URI B | Same origin? | Explanation |
| --- | --- | --- | --- |
| `https://api.example.com/a` | `https://api.example.com/b` | Yes | Same scheme, host, port 443 |
| `https://api.example.com/a` | `http://api.example.com/a` | No | HTTP differs from HTTPS |
| `https://api.example.com/a` | `https://api.example.com:8443/b` | No | Different port |
| `https://api.example.com/a` | `https://files.example.com/a` | No | Different host |
| `http://127.0.0.1:8001/a` | `http://127.0.0.1:8002/a` | No | Two different ports |

If a request carries credentials bound to API A, a strict security policy normally **does not automatically send credentials when the origin changes**. If credentials truly must go to multiple origins, enforce an **explicit allowlist** per credential/permission rather than broad rules like "same company" or "host starts with X".

**Never check hosts using `startsWith("api.example.com")`** on a raw URL string. A spoofed hostname such as `api.example.com.evil.test` passes a naive prefix check. Parse the `URI`, compare scheme/host/port, and enforce DNS/network egress controls if the URL is untrusted.

### 1.2. Cookie scope is not port-based like same-origin

HTTP cookies are scoped by host/domain and path, plus constraints such as `Secure` and expiration; **port is not a cookie separation boundary**. Thus a cookie set by `http://127.0.0.1:8001` can be sent to `http://127.0.0.1:8002` if the host matches and attributes allow.

This creates an important distinction:

- **Different origins** are not enough to conclude cookies are separated.
- A shared `CookieManager` can send the same session cookie to multiple services on **the same host, different ports**.
- `CookiePolicy.ACCEPT_ORIGINAL_SERVER` governs **accepting cookies from responses**, **not** restricting a cookie solely to the exact TCP port that set it.
- To isolate tenants/services, use **separate `CookieStore` instances**, proper host/domain boundaries, or an authentication mechanism that does not rely on a shared cookie store.

The example in section 5 will output `crossOriginBlocked=true` yet `other-cookie=true` across two different ports. This is **not a contradiction**: the two checks apply two different policies.

## 2. Redirect policy of the Java HttpClient

Creating a client:

```java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

This is an illustrative snippet requiring `import java.net.http.HttpClient`. Supported enum values since Java 11:

| Mode | Meaning | Risks and choice |
| --- | --- | --- |
| `Redirect.NEVER` | Do not follow redirects automatically; **default** when unconfigured | Suitable when validating `Location` and per-destination header/cookie policies |
| `Redirect.NORMAL` | Follow redirects, **except HTTPS → HTTP** | Prevents downgrades, **not** a same-origin policy |
| `Redirect.ALWAYS` | Allows automatic redirects including downgrades | Should not be the default for requests carrying tokens or sensitive data |

**Key note:** `NORMAL` does not mean "follow only within the same host" or "follow only within the same origin". If A and B are both HTTPS on different hosts, `NORMAL` **is not** a rule blocking redirection to B by origin. Neither `NORMAL` nor `ALWAYS` replaces an application-level allowlist.

During 3xx redirects, the HTTP method can change per status. JDK notes state `301` and `302` can turn `POST` into `GET`; `307` and `308` have semantics preserving the method. When the body is a stream or the action has side effects, determine **whether the method/body is replayable**, rather than assuming every redirect repeats the original request unchanged.

### Why do APIs with credentials typically choose `NEVER`?

If a partner- or user-influenced URL can return `Location: https://another.example.net/path`, following redirects automatically can move the request across **a different security boundary**. With `NEVER`, the application receives the `3xx` response first and then performs:

1. Check that the status is a supported redirect type.
2. Read and parse `Location`; use `previousUri.resolve(location)` for relative URLs.
3. Restrict HTTP/HTTPS schemes per policy, preferring HTTPS for sensitive data.
4. Check host, port, and allowlist (or same-origin).
5. Build a **new `HttpRequest`**, choosing headers/credentials specific to the destination.
6. Bound redirect hops, prevent loops, and enforce an overall timeout.
7. Verify body, method, and idempotency before replaying POST/PUT.

**Do not** rely on an unspecified assumption like "HttpClient will definitely strip Authorization whenever redirecting to any different host". A controllable, safe approach is to **disable auto-redirect** for sensitive requests and issue credentials only after approving the destination.

## 3. Which headers are carried when changing destinations?

Different header categories carry different implications:

| Category | Examples | Recommended policy |
| --- | --- | --- |
| General content | `Accept`, `Accept-Language` | Rebuild per target API; no need to copy blindly |
| Credentials | `Authorization`, `Cookie`, `X-API-Key` | Send only to authorized origins/destinations |
| Tenant/internal metadata | `X-Tenant-ID`, request context, internal tracing ID | Treat as sensitive; do not send externally arbitrarily |
| Body headers | `Content-Type`, checksum, content encoding | Must match the actual body and method of the new request |
| Transport/framing headers | `Host`, `Content-Length`, `Transfer-Encoding` | Do not copy manually; let HttpClient/BodyPublisher manage per protocol |

Example of two requests using the **same `HttpClient`** with different credentials:

```java
HttpRequest authorized = HttpRequest.newBuilder(apiUri)
        .header("Authorization", "Bearer demo-only")
        .header("Accept", "application/json")
        .GET()
        .build();

HttpRequest publicRead = HttpRequest.newBuilder(publicUri)
        .header("Accept", "application/json")
        .GET()
        .build();
```

This is an illustrative snippet with validated `URI apiUri` and `URI publicUri` and `HttpRequest` imported. Token `demo-only` is synthetic; production must load secrets from secure management. Never share a mutable `HttpRequest.Builder` across threads.

**Omitting `Authorization` on request B is still not enough if the `HttpClient` has a shared `CookieManager`**: the client can automatically attach matching cookies to B even though application code did not set a `Cookie` header. Review both **header policy** and **cookie policy**.

### Cookie and Authorization are not the same

An `Authorization` header set by code on a request typically requires a policy scoped by **origin/credential audience**. Cookies managed by `CookieManager` are selected by cookie scope, **not by origin port**. Therefore, avoid a blanket rule like "if the origin differs, all headers are automatically safe" while sharing one `CookieStore`.

Furthermore, a `Cookie` header explicitly added by the developer is a separate path. **Having no `CookieManager`** does not mean requests are guaranteed free of cookies added manually by code. Control both paths.

## 4. CookieManager, CookiePolicy, and CookieStore

Java 11 provides three main components:

- `java.net.CookieManager`: concrete `CookieHandler` coordinating receiving/sending cookies between HTTP requests and responses.
- `java.net.CookiePolicy`: policy deciding **whether to accept cookies returned by a server**.
- `java.net.CookieStore`: storage holding accepted cookies and serving matching cookies for subsequent requests.

Configuration:

```java
CookieManager manager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(manager)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

This snippet is illustrative and requires imports for `CookieManager`, `CookiePolicy`, and `HttpClient`. Passing `null` as the `CookieStore` uses `CookieManager`'s default in-memory store. If `cookieHandler(...)` is **not** configured, `client.cookieHandler()` can be `Optional.empty()`; never assume the Java HTTP Client maintains sessions automatically like a browser.

### Standard CookiePolicy options

| Policy | Meaning | Notes |
| --- | --- | --- |
| `CookiePolicy.ACCEPT_NONE` | Do not accept new cookies into the store | Suitable for stateless APIs needing no cookies |
| `CookiePolicy.ACCEPT_ORIGINAL_SERVER` | Only accept cookies sent by the matching original server | Default policy of CookieManager; does not split cookies by port |
| `CookiePolicy.ACCEPT_ALL` | Accept cookies from any server under this rule | Can retain unwanted cookies; evaluate carefully |

**Two steps to distinguish:** `CookiePolicy.shouldAccept(URI, HttpCookie)` runs when CookieManager **receives** a cookie, while `CookieManager.get(URI, headers)` selects cookies **to send** based on URI/attributes/store. Choosing `ACCEPT_ORIGINAL_SERVER` does not guarantee cookies are sent only to a single origin with the exact same port.

### Cookie attributes and practical caveats

- **`Domain`:** narrows or broadens host scope per cookie rules. Avoid setting an overly broad Domain when subdomains have different trust levels.
- **`Path`:** restricts URL paths, yet **is not an authorization mechanism** between two independent apps on the same host.
- **`Secure`:** requires sending the cookie only over appropriately secure connections, typically HTTPS. Production requires HTTPS for all sensitive sessions.
- **`HttpOnly`:** intended to block client-side scripts from reading cookies in browsers; **does not** stop the `Cookie` header from being sent in HTTP requests.
- **`Max-Age`/`Expires`:** governs cookie lifetime; handle session clearing/logout properly.
- **`SameSite`:** an important attribute in **modern browsers**. Do not assume Java 11's `java.net.CookieManager` enforces full SameSite semantics like Chrome/Firefox. Test against the real client and server.

Never rely on `HttpOnly=true` or `SameSite=Lax` to conclude "a Java server-side client will never send cookies to another destination". Design explicit cookie storage/sending boundaries in the application.

### Sharing a CookieManager across multiple users

An `HttpClient` can serve many requests; that enables connection reuse. However, if one `CookieManager` stores session cookies for users A and B and is shared across both, there is a risk of **session cross-contamination**.

Separate **`CookieStore`/`HttpClient` per tenant, user session, or trust zone** as required by the architecture. If you create two `HttpClient` instances that share **one `CookieManager` instance**, splitting the clients does not isolate cookies. If cookies are unnecessary, do not attach a default store "for convenience".

Setting JVM-wide `CookieHandler.setDefault(...)` is unnecessary for configuring a specific `HttpClient`. Use `HttpClient.newBuilder().cookieHandler(manager)` to keep scope explicit and avoid affecting other HTTP stacks.

## 5. Standalone example: two servers on the same host, different ports

**Test objective:** A returns HTTP 302 and simultaneously sets a cookie. Redirecting from A to B crosses **different origins** due to different ports; a same-origin check blocks forwarding credentials to B. However, the same `CookieManager` can still automatically send A's cookie to B because **cookies are not isolated by port**.

Two HTTP servers run on `127.0.0.1` on OS-assigned ports, using no Internet access or real tokens. Server B checks only for the **presence** of headers, without printing secret values.

**File `MultiDestinationPolicyDemo.java` — Java 11+**

```java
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
import java.util.Locale;

public class MultiDestinationPolicyDemo {
    private static void reply(HttpExchange exchange, String message)
            throws IOException {
        byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(200, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    private static int effectivePort(URI uri) {
        if (uri.getPort() != -1) {
            return uri.getPort();
        }
        if ("https".equalsIgnoreCase(uri.getScheme())) {
            return 443;
        }
        if ("http".equalsIgnoreCase(uri.getScheme())) {
            return 80;
        }
        return -1;
    }

    private static boolean sameOrigin(URI left, URI right) {
        return left.getScheme() != null
                && right.getScheme() != null
                && left.getHost() != null
                && right.getHost() != null
                && left.getScheme().equalsIgnoreCase(right.getScheme())
                && left.getHost().toLowerCase(Locale.ROOT)
                        .equals(right.getHost().toLowerCase(Locale.ROOT))
                && effectivePort(left) == effectivePort(right);
    }

    private static HttpRequest get(URI uri) {
        return HttpRequest.newBuilder(uri).GET().build();
    }

    public static void main(String[] args) throws Exception {
        HttpServer a = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        HttpServer b = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        try {
            String aBase = "http://127.0.0.1:" + a.getAddress().getPort();
            String bBase = "http://127.0.0.1:" + b.getAddress().getPort();

            a.createContext("/start", exchange -> {
                exchange.getResponseHeaders().set(
                        "Location", bBase + "/inspect");
                exchange.getResponseHeaders().add(
                        "Set-Cookie", "session=demo; Path=/; HttpOnly");
                exchange.sendResponseHeaders(302, -1);
                exchange.close();
            });
            a.createContext("/inspect", exchange ->
                    reply(exchange, "source-cookie="
                            + (exchange.getRequestHeaders()
                                    .getFirst("Cookie") != null)));
            b.createContext("/inspect", exchange -> {
                boolean gotCookie = exchange.getRequestHeaders()
                        .getFirst("Cookie") != null;
                boolean gotAuthorization = exchange.getRequestHeaders()
                        .getFirst("Authorization") != null;
                reply(exchange, "other-cookie=" + gotCookie
                        + ", other-authorization=" + gotAuthorization);
            });
            a.start();
            b.start();

            CookieManager cookies = new CookieManager(
                    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            HttpClient client = HttpClient.newBuilder()
                    .cookieHandler(cookies)
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            URI source = URI.create(aBase + "/start");
            HttpRequest first = HttpRequest.newBuilder(source)
                    .header("Authorization", "Bearer demo-only")
                    .GET()
                    .build();
            HttpResponse<Void> initial = client.send(
                    first, HttpResponse.BodyHandlers.discarding());

            URI next = source.resolve(initial.headers()
                    .firstValue("Location").orElseThrow(
                            () -> new IllegalStateException("Missing Location")));
            System.out.println("status=" + initial.statusCode());
            System.out.println("crossOriginBlocked=" + !sameOrigin(source, next));

            // Two separate GET requests; NOT following the redirect.
            HttpResponse<String> fromA = client.send(
                    get(URI.create(aBase + "/inspect")),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            HttpResponse<String> fromB = client.send(
                    get(URI.create(bBase + "/inspect")),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            System.out.println(fromA.body());
            System.out.println(fromB.body());
        } finally {
            a.stop(0);
            b.stop(0);
        }
    }
}
```

**Compile and run commands:**

```bash
javac -encoding UTF-8 MultiDestinationPolicyDemo.java
java MultiDestinationPolicyDemo
```

To verify no post-Java 11 APIs are used:

```bash
javac --release 11 -encoding UTF-8 MultiDestinationPolicyDemo.java
java MultiDestinationPolicyDemo
```

**Stdout verified by compilation and actual execution:**

```text
status=302
crossOriginBlocked=true
source-cookie=true
other-cookie=true, other-authorization=false
```

`HttpServer` belongs to the JDK module `jdk.httpserver`, included in standard JDKs. This code is strictly for demonstration, **not a production system handling sensitive data**.

### Exact analysis of results

1. `initial` receives status **302**, because the client uses `Redirect.NEVER`. A returns `Location` pointing to B along with `Set-Cookie`.
2. `sameOrigin(source, next)` returns `false` due to **different ports**. The `crossOriginBlocked=true` line reflects the application policy **not automatically forwarding the token to Location**.
3. A sets a cookie named `session`, host `127.0.0.1`, and `Path=/`. A subsequent request to A's `/inspect` receives `source-cookie=true`.
4. The program **intentionally sends another request** to B without Authorization, using the same `CookieManager`. B reports `other-cookie=true` because cookies with matching host and path **are not isolated by port**.
5. B reports `other-authorization=false` because the inspection request to B was **newly constructed without Authorization**, not because Java guarantees every automatic redirect strips that header. The demo **does not** auto-follow the redirect to B.

**Biggest takeaway:** an origin check can block an application-level redirect while still not stopping `CookieManager` from sending cookies to another request on the same host at a different port. In production, do not run probe requests like this with real cookies; test with synthetic cookies and isolate stores/hosts as needed.

### Limitations of the `sameOrigin` helper

The helper in the example suffices to illustrate scheme/host/port. For **untrusted targets**, also validate legal HTTP/HTTPS schemes, `URI.getUserInfo()`, host/port allowlists, DNS, internal IP ranges, proxies, redirect hops, and egress networking. **Do not treat this helper as a complete SSRF firewall.** If the application runs through proxies or mutable DNS, infrastructure policies and egress controls are also required.

## 6. Designing a manual redirect policy

Upon receiving `Location` from the server, do not merely do:

```java
URI next = previous.resolve(location);
HttpRequest request = HttpRequest.newBuilder(next).GET().build();
```

This is an **illustrative snippet** assuming `URI previous` and `String location`. It has not decided whether **`next`** is authorized to be contacted or receive credentials.

A practical workflow should include:

1. **Status**: handle only redirect types supported by the API; `304 Not Modified` is not an instruction to move to a new target URI.
2. **Location**: parse with `URI`, resolve relative URIs, reject invalid URIs.
3. **Scheme/host/port**: validate against an allowlist. With credentials, typically require HTTPS and forbid downgrading from HTTPS to HTTP.
4. **Same-origin or allowlist**: redirecting to a new host must be explicitly authorized. "Same root domain" does not automatically mean same trust level.
5. **Headers**: choose a header allowlist for the new destination; **do not copy tokens/cookies/API keys** out of habit.
6. **Cookies**: select the client and `CookieStore` belonging to the right session/tenant, accounting for cookies that may attach automatically.
7. **Method/body**: define policies for 301/302/303/307/308; for non-replayable bodies or side-effecting POSTs, follow the business contract.
8. **Limits**: timeouts, maximum hops, visited URI/loop detection, response body size caps, and concurrency limits.
9. **Outcome**: declare success only upon receiving the final response and verifying business logic.
10. **Observability**: record metrics for redirect count, rejected targets, and statuses; mask URL queries/headers containing secrets.

Example check before building the request:

```java
URI source = URI.create("https://api.example.com/start");
URI next = source.resolve("/next");

if (!sameOrigin(source, next)) {
    throw new SecurityException("Redirect origin not allowed");
}
HttpRequest nextRequest = HttpRequest.newBuilder(next)
        .header("Accept", "application/json")
        .GET()
        .build();
```

This illustrative snippet uses the `sameOrigin` helper defined in the main example and imports `URI` and `HttpRequest`. It **does not** automatically follow redirects; production requires full SSRF checks, allowlists, and body-replay handling.

### Do not overlook SSRF

For backends accepting URLs from user input or redirects from external systems, targets can point to `localhost`, private IPs, metadata services, or internal networks. Attackers can exploit redirects or DNS rebinding to make your server contact unauthorized locations.

Therefore, enforce **destination allowlists**, restrict schemes, block/control private IP addresses per policy, handle DNS/proxies, and enforce egress controls. Never disable TLS hostname/certificate verification just to make redirects succeed. A string prefix check like `startsWith("https://api")` is not SSRF defense.

## 7. Sample policies by service type

| Scenario | Redirect | Sensitive headers | Cookies |
| --- | --- | --- | --- |
| Calling an internal API with a bearer token | `NEVER` + allowlist or tested policy | Send token only to authorized audience/origin | Usually no cookies needed if stateless |
| Downloading files via CDN | Validate CDN Location/allowlist | Do not carry API bearer tokens to CDN | Do not carry session cookies across domains unless permitted |
| A web session needing cookies | Per application contract; prevent downgrades | Do not forward Authorization indiscriminately | Dedicated CookieManager/store per session |
| Multiple tenants calling one hostname | Tenant-scoped redirect policy | Tenant-specific credentials | Separate store per tenant/user |
| User-supplied URLs | Avoid blind auto-follow | Attach no internal secrets | Do not use a CookieManager holding internal sessions |
| POST/PUT uploads | Control method/Location/redirect hops | Issue only authorized credentials | Mind idempotency and body replay |

When sharing a client, consider **cookie handler, proxy, authenticator, TLS config, and data permissions**, not just connection-pooling benefits. Two clients sharing a `CookieManager` still share cookies. A single `CookieManager` has no built-in per-user/tenant authorization policy.

### Minimal cookie policy

A stateless application needing no cookies can omit `CookieHandler`, or use:

```java
CookieManager cookies = new CookieManager(
        null, CookiePolicy.ACCEPT_NONE);
HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

This illustrative snippet sends no requests itself. You must still avoid **manually adding a `Cookie` header** if the policy is to send no sessions. Do not rely on `CookiePolicy.ACCEPT_NONE` to strip `Cookie` headers added manually by application code.

## 8. Redirects with POST, uploads, and HTTP methods

Safe policy does not stop at headers. If the request is a `POST` creating an order, uploading a file, or issuing a state update:

- HTTP `301`/`302` can turn `POST` into `GET` depending on semantics/implementation.
- `303` typically directs the client to use `GET` to retrieve a result resource per protocol.
- `307`/`308` require attention to method preservation and **replaying the body**.
- `BodyPublishers.ofInputStream(supplier)` may need to open a fresh stream for replay; a one-time-read source cannot be replayed.
- If the server **already processed** the request before a redirect or response was lost, unconditional retries can cause duplicate side effects. Design idempotency keys, upload sessions, or status checks.

Never copy `Content-Length`, `Content-Type`, or `Content-Encoding` blindly from an earlier request when method or body has changed. Let `HttpClient` and `BodyPublisher` manage framing accurately for the actual payload sent.

## 9. Common mistakes

| Mistake | Why is it dangerous? | Fix |
| --- | --- | --- |
| Using `Redirect.ALWAYS` with tokens and untrusted URLs | Can redirect to unauthorized hosts/protocols | `NEVER` and validate each hop |
| Thinking `Redirect.NORMAL` follows same-origin only | NORMAL only blocks HTTPS→HTTP, not host changes | Enforce separate same-origin/allowlist checks |
| Copying all headers after a 302 | Leaks bearer tokens, Cookies, API keys, or tenant IDs | Build a fresh request per destination policy |
| Assuming HTTP Client always strips Authorization on redirect | Depends on state/API/implementation; not an app policy | Disable auto-follow when controlling secrets |
| Comparing URIs by string prefix | Vulnerable to spoofed/prefix-matching hostnames | Parse URI and compare scheme/host/port |
| Thinking cookies are separated by port | Services on different ports of the same host can receive cookies | Separate stores/hosts; test empirically |
| Interpreting `ACCEPT_ORIGINAL_SERVER` as accepting and sending only on the same TCP port | Acceptance policy, not an origin sandbox | Distinguish accept scope from send scope |
| Sharing one CookieManager across multiple tenants | Can mix session cookies | Dedicated CookieStore per tenant |
| Thinking HttpOnly stops Java from sending Cookie | HttpOnly relates to browser scripts | Remember cookies are still sent on matching requests |
| Assuming Java CookieManager applies SameSite like browsers | Behavior can differ from browsers | Test required policies on your actual runtime |
| Using `ACCEPT_ALL` without need | Accepts unnecessary cookies | `ACCEPT_NONE`/`ORIGINAL_SERVER` or custom |
| Following redirects to private IPs/localhost from public URLs | SSRF exposure | Allowlist + egress/DNS controls |
| Redirecting POST without checking method/replay | Can switch method or duplicate side effects | Check status, idempotency, body publisher |
| Not bounding hop count | Infinite loops or long redirect chains | Max hops, timeout, visited set |
| Logging raw Cookie/Authorization | Credential leakage | Mask and restrict logging |
| Setting `Host`/`Content-Length` manually without matching new target | Broken HTTP framing | Let HttpClient manage them |
| Separating HttpClients while sharing one CookieManager | Session state remains shared | Separate CookieStore/handler |

## 10. Self-check exercises

**Exercise 1.** Are `https://api.example.com/a` and `https://api.example.com:8443/b` same-origin? **No**, different ports.

**Exercise 2.** Can a cookie from `http://127.0.0.1:9001` be sent to `http://127.0.0.1:9002`? **Yes**, if host/path and attributes match. Cookies are not isolated by port.

**Exercise 3.** Does `Redirect.NORMAL` automatically block redirecting from `https://api.example.com` to `https://other.example.net`? **No**, `NORMAL` is not equivalent to same-origin.

**Exercise 4.** Should `Authorization: Bearer xyz` be carried to `https://cdn.example.net` returned in `Location`? **Only if that credential is authorized for the CDN destination**; do not copy by default.

**Exercise 5.** Two tenants share one `CookieManager` but use two different `HttpClient` instances. Are cookies isolated? **No**, because the store/handler is still shared.

**Exercise 6.** Does `CookiePolicy.ACCEPT_NONE` automatically strip a `Cookie` header you manually added to an `HttpRequest`? **Do not assume so**; govern manual headers separately.

**Exercise 7.** Change `Path=/` in the example to `Path=/restricted`, then call `/inspect`. The cookie disappears because the **request path does not match**. Verify on the actual runtime.

**Exercise 8.** Try changing the demo from `Redirect.NEVER` to `Redirect.NORMAL`. Notice the client can follow the 302 to B automatically, making the `sameOrigin` check in code execute **after** the client already sent the request. Therefore, never use that pattern for real credentials without pre-redirect controls.

**Exercise 9.** Should a backend immediately follow `Location: http://127.0.0.1:8080/admin` returned by an Internet page? **No**; verify network permissions, allowlists, and SSRF policy first.

**Exercise 10.** Name three items never to log verbatim: bearer tokens, session cookies, API keys; URI queries containing secrets must also be masked.

### Production checklist

1. Are **origin** boundaries and **cookie domain/path** scope clearly distinguished?
2. Are Authorization/API-key headers issued strictly to the **authorized destination**?
3. Do redirects enforce a scheme/host/port allowlist and hop limits?
4. Are automatic HTTPS→HTTP downgrades and sending credentials to wrong targets prevented?
5. Are `CookieManager`/`CookieStore` instances isolated per tenant/session/trust zone?
6. Have you checked whether services on the same host with different ports could share cookies?
7. Have you avoided assuming server-side Java's SameSite/HttpOnly matches browsers identically?
8. Are SSRF, DNS rebinding, and egress controls enforced for untrusted URLs?
9. Are method/body/idempotency handled for POST/PUT redirects?
10. Have tests run against the exact **JDK/HTTP client/proxy** with zero secrets written to logs?

## Official references

- [Oracle Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): client configuration, default redirects, and cookie handler.
- [Oracle Java SE 11 — HttpClient.Redirect](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html): `NEVER`, `NORMAL`, `ALWAYS`.
- [Oracle Java SE 25 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `followRedirects`, `cookieHandler`, and current settings.
- [Oracle Java SE 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): URI, headers, method, body, and timeout.
- [Oracle Java SE 11 — CookieManager](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/CookieManager.html): `CookieHandler`, `CookieStore`, and `CookiePolicy`.
- [Oracle Java SE 25 — CookieManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/CookieManager.html): cookie management still applicable in modern Java.
- [Oracle Java SE 25 — CookiePolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/CookiePolicy.html): `ACCEPT_ALL`, `ACCEPT_NONE`, `ACCEPT_ORIGINAL_SERVER`.
- [Oracle Java SE 25 — HttpCookie](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/HttpCookie.html): cookie attributes.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): redirects and the Location header.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie domain/path and non-port-based cookie scoping.

**Conclusion:** `Redirect.NORMAL` is **not** a same-origin policy. `CookiePolicy.ACCEPT_ORIGINAL_SERVER` does **not** isolate cookies by port. When a Java 11 application traverses multiple HTTP destinations, **validate redirects before sending credentials, build headers per destination, and isolate cookie stores per session/tenant**, while using HTTPS and SSRF defenses for untrusted URLs.
