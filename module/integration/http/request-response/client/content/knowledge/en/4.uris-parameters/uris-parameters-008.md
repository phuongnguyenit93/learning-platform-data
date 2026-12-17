# URL Redirects and Re-Validating Destination Hosts in HTTP Clients

When an HTTP client sends a request to an API, the server may respond not with data immediately, but with **3xx Redirection** accompanied by a **Location** header. The client must decide whether to send another request to the specified URL. If it automatically follows every Location, the integration application can inadvertently forward data, tokens, or requests to a **host different from the original server**—even to internal services or attacker-controlled addresses.

For example, a partner service returns:

~~~http
HTTP/1.1 302 Found
Location: https://cdn.partner.example.com/v1/reports/42
~~~

If this is a report download endpoint, redirecting to a CDN may be completely intentional. Yet for the same initial request, a server or an exploited path could also return:

~~~http
HTTP/1.1 302 Found
Location: http://169.254.169.254/latest/meta-data/
~~~

The second URL points to a link-local address range commonly used for cloud infrastructure metadata services. A backend HTTP client must never treat this as equivalent to the partner API. The critical insight is that **every redirect is a brand-new connection decision**, requiring re-application of destination validation, authentication, resource limits, and observability rules.

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, designing reliable HTTP clients covers URIs, headers, methods, responses, authentication, timeouts, retries, connection management, and network failure testing. This lesson in the **URIs and Parameters** chapter focuses on an often-overlooked aspect: **redirects change the target URI and can change request semantics**.

After this lesson, the reader will be able to:

- Distinguish the meanings of **301, 302, 303, 307, and 308**, especially for requests with bodies.
- Understand how absolute, relative, and **//host/path** **Location** values resolve.
- Design **per-hop redirect** policies based on scheme, host, port, origin, path, and business rules.
- Identify the limits of hostname-only checks against **SSRF, DNS rebinding, and IP changes at connect time**.
- Configure JDK **HttpClient**, Spring **RestClient**, and **WebClient** so destination host validation is never bypassed.
- Test redirect chains, loops, HTTPS downgrades, sensitive header leaks, and timeouts.

## 1. What Happens When a Server Returns a Redirect?

A redirect involves **two or more independent HTTP exchanges**. The client sends the first request, receives a 3xx response, reads `Location`, computes the next target URI, and may issue a new request. Each hop can itself return 3xx:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Client as HTTP client
    participant A as api.partner.example.com
    participant B as cdn.partner.example.com

    App->>Client: GET /v1/reports/42
    Client->>A: GET https://api.partner.example.com/v1/reports/42
    A-->>Client: 302 Location: https://cdn.partner.example.com/r/42
    Note over Client: Validate Location and destination B
    alt B is allowed
        Client->>B: GET https://cdn.partner.example.com/r/42
        B-->>Client: 200 OK + body
        Client-->>App: Result
    else B is not allowed
        Client-->>App: Redirect rejected error
    end
~~~

In the example above, destination host **B** differs from host **A**. If the policy allows only **api.partner.example.com**, the client must reject it, even though both domains look similar. If the partner contract genuinely authorizes the CDN, accepting **cdn.partner.example.com** must be an explicit configuration decision, and you must also define **which headers may be sent to the CDN**.

Key concepts to distinguish:

| Concept | Meaning |
| --- | --- |
| **Redirect response** | A 3xx response indicating the client may or should refer to another URI. |
| **Location** | Header typically containing a **URI-reference**: may be an absolute URI or a relative reference. |
| **Hop** | A single step where the client moves from the current request/response to the next URI. |
| **Redirect chain** | A sequence of hops that may cross multiple hosts or loop back to an earlier URL. |
| **Origin** | The tuple **scheme + host + effective port**. HTTPS default port 443 and HTTPS port 8443 are two distinct origins. |
| **Same-origin redirect** | The new URI shares the exact same scheme, host, and effective port as the previous URI. |
| **Cross-origin redirect** | The new URI differs in at least one of those three components. |
| **Downgrade** | Switching from HTTPS to HTTP, losing TLS protection on the new leg. |
| **Open redirect** | An endpoint abused to return a `Location` controlled by untrusted input. |
| **SSRF** | A server tricked into sending requests to addresses outside permitted access boundaries. |

A redirect is **not** a retry mechanism. Retries replay an operation under error-handling and idempotency policies; a redirect is a **response pointing to a new URI**, sometimes changing the HTTP method as well. Both mechanisms can appear in the same call chain and require caps on total time and request count.

## 2. Which Status Codes Trigger Redirects?

Do not treat every status starting with **3** as an instruction to send another request. HTTP status codes carry distinct meanings.

| Status | Common meaning | Method/body on next request | Safety notes |
| --- | --- | --- | --- |
| **301 Moved Permanently** | Resource permanently moved to a new URI. | User agents **may** change **POST** to **GET** for historical compatibility; other methods depend on HTTP rules and implementation. | Redirects may be cached; never blindly forward body and credentials to a new host. |
| **302 Found** | Resource temporarily resides at another URI. | For **POST**, user agents **may** switch to **GET**; check library behavior. | Particularly error-prone when POST carries a body and authentication. |
| **303 See Other** | Directs client to fetch representation at another URI. | Typically followed with **GET** (or **HEAD** if appropriate), without resending the POST body. | Common after resource creation; do not treat 303 as a POST retry. |
| **307 Temporary Redirect** | Temporary redirect preserving request semantics. | Client **must not alter the method** when auto-redirecting; if resent, method and body must be preserved. | Body may have to be replayed, posing risks for non-replayable streams or different hosts. |
| **308 Permanent Redirect** | Permanent redirect preserving method. | Client **must not alter the method** when auto-redirecting. | May be cached; watch for stale cached redirects. |
| **300 Multiple Choices** | Multiple possible representations/targets exist. | No single universal automatic rule across all clients. | Handle only when explicitly defined by business logic. |
| **304 Not Modified** | Response for conditional requests/caching. | **Not** a redirect to another URI. | Do not look for `Location` or issue another request. |

**301/302 do not mandate converting every POST to GET.** HTTP specifications permit user agents to change POST to GET for compatibility; exact behavior depends on the client, configuration, and request type. To **preserve the method**, servers should use 307/308, though the client must still decide whether to accept that redirect.

For read-only **GET** endpoints, redirect handling is relatively straightforward because the follow-up remains GET. For **POST/PUT/PATCH/DELETE**, additional business decisions are needed: did the first server already process the action, can the body be replayed, and is the next target trusted and authorized to receive the data? Do not auto-follow 307/308 on writes merely because the server returned `Location`.

### 2.1. Common Pitfall: 302 Leading to a Login Page

An API expected to return JSON instead returns:

~~~http
HTTP/1.1 302 Found
Location: https://login.example.com/sign-in
~~~

If the HTTP client follows redirects automatically, the final response may be **200 OK + an HTML login page**. The application expects API data and hits a JSON parse error, masking the real root cause: **expired session, missing permissions, or misconfigured authentication**.

For backend-to-backend APIs, systems should generally treat a 302 to a login page as an **authentication or integration protocol error**, rather than trying to complete a browser login flow. Inspecting **the status and Location of the first hop** enables much faster diagnosis.

## 3. Understanding Location: Absolute URIs and Relative References

Under URI syntax, the **Location** header can contain a **URI-reference**. Relative references are resolved against **the URI of the request that just received the response**, not necessarily the client's initial base URL.

Suppose the current request is:

~~~text
https://api.example.com/v1/orders/42?view=full
~~~

| Location | Resolved URI | Consequence |
| --- | --- | --- |
| **/v1/orders/43** | **https://api.example.com/v1/orders/43** | Replaces absolute path, preserves scheme/authority. |
| **43** | **https://api.example.com/v1/orders/43** | Relative reference replaces final segment **42**. |
| **../reports/42** | **https://api.example.com/v1/reports/42** | Dot-segment alters path hierarchy. |
| **?view=summary** | **https://api.example.com/v1/orders/42?view=summary** | Preserves path, replaces query. |
| **//cdn.example.com/r/42** | **https://cdn.example.com/r/42** | **Changes host** even though string does not start with **https:**. |
| **https://other.example.net/r/42** | **https://other.example.net/r/42** | Changes host to an absolute address. |
| **http://api.example.com/r/42** | **http://api.example.com/r/42** | Keeps host but **downgrades HTTPS → HTTP**. |

Java example:

~~~java
import java.net.URI;

URI current = URI.create(
        "https://api.example.com/v1/orders/42?view=full");

URI next1 = current.resolve(URI.create("../reports/42"));
// https://api.example.com/v1/reports/42

URI next2 = current.resolve(URI.create("//cdn.example.com/r/42"));
// https://cdn.example.com/r/42

URI next3 = current.resolve(URI.create("?view=summary"));
// https://api.example.com/v1/orders/42?view=summary
~~~

**URI.resolve** only applies URI reference rules; it **does not validate** permitted destinations, check DNS/IPs, verify permissions, or automatically eliminate SSRF risks. After every **resolve**, revalidate the new URI before issuing a request.

Never join `Location` onto a base URL with string concatenation:

~~~java
// WRONG: Location may be an absolute URL, //host/path, or ../path.
String next = baseUrl + locationHeader;
~~~

One more detail: a **fragment** after **#** is not sent to the HTTP server as part of the request target. Fragments have their own rules in URI references, and most API calls do not need them. A strict backend policy may **reject a Location containing a fragment** to avoid differing interpretations, though note this is an **application policy**—not every `Location` with a fragment violates the HTTP spec.

## 4. Re-Validate Destinations at *Each Hop*, Not Only at Request Start

Suppose configuration permits only **https://api.example.com/v1/**. The first hop looks completely valid, yet returns an untrusted `Location`:

~~~text
GET https://api.example.com/v1/exports/42
  302 Location: /v1/exports/43
GET https://api.example.com/v1/exports/43
  307 Location: //internal.example.local/admin
GET https://internal.example.local/admin     <-- Must block before sending
~~~

If code validates only the initial URL, the first two hops can lull the system into trusting the third redirect. Therefore, repeat the following flow for **every new request**:

~~~mermaid
flowchart TD
    A["Initial URI"] --> B["Validate target URI"]
    B -->|Invalid| X["Reject before sending"]
    B -->|Valid| C["Send HTTP request"]
    C --> D{"Response has supported redirect status?"}
    D -->|No| E["Return result to caller"]
    D -->|Yes| F["Check hop limit, deadline, Location"]
    F -->|Violated| X
    F -->|Valid| G["Resolve Location against current URI"]
    G --> H["Re-validate new destination"]
    H -->|Invalid| X
    H -->|Valid| I["Check method, body, credentials"]
    I -->|Disallowed| X
    I -->|Allowed| B
~~~

### 4.1. What Should the Destination Policy Check?

| Field checked | Policy example | Problem prevented |
| --- | --- | --- |
| **Scheme** | **https** only. | HTTP downgrades, unsupported schemes, or unexpected endpoints. |
| **Host** | Exact **api.example.com** only. | Authority changes, redirects to third-party-controlled domains. |
| **Effective port** | HTTPS port **443** only. | Connecting to the right host on a different service/port. |
| **Userinfo** | Disallow **user:pass@host**. | URL parsing confusion, credential exposure, or string-check bypasses. |
| **Permitted paths** | Contracted endpoints/prefixes only. | Unintended access to admin routes or out-of-scope routes on the same host. |
| **Query** | Keep business data accurate; do not auto-copy sensitive tokens. | Token leaks via URLs/logs/redirects. |
| **Fragment** | Example backend policy rejects fragments. | Eliminates unnecessary ambiguity when building HTTP requests. |
| **Resolved IP address** | Block internal/link-local/loopback IPs when business traffic may only reach public Internet. | SSRF via DNS or direct-IP redirects. |
| **Hop count / deadline** | Cap both chain length and total elapsed time. | Infinite loops, hung requests, pool/worker exhaustion. |

A **same-origin** policy is a simple starting point: accept the next URI only if its **scheme, host, and effective port** match the initial URI. For integrations with fixed hosts, an **allowlist of configured hosts/ports** is far clearer than trusting whatever host a response specifies.

If multiple hosts are allowed, do not assume every subdomain shares the same trust boundary. For example, **api.example.com** and **uploads.example.com** may be operated by different teams or vendors. Each host needs a business justification and dedicated policy for authentication headers, cookies, HTTP methods, and body contents.

### 4.2. Matching Hostnames Properly

Never validate hosts by searching substrings inside URLs:

~~~text
https://api.example.com.evil.test/resource
https://api.example.com@evil.test/resource
https://evil.test/path?next=https://api.example.com
~~~

In the second example, **api.example.com** before **@** is **userinfo**, while the actual host is **evil.test**. A check like **url.contains("api.example.com")** will be fooled.

Parse the URI and read individual fields:

~~~java
URI uri = URI.create("https://api.example.com@evil.test/resource");

System.out.println(uri.getScheme());      // https
System.out.println(uri.getHost());        // evil.test
System.out.println(uri.getRawUserInfo()); // api.example.com
~~~

For fixed trusted hosts, match the **exact full hostname** from configuration. Hostname comparisons can be case-insensitive; define upfront how **IDN/punycode**, trailing dots on hostnames, and IPv6 addresses are normalized if accepted by business logic. Never blindly transform an unknown host into another form and inadvertently let it pass an allowlist.

If subdomain policies are truly required, verify exact **DNS label boundaries**; checks like **endsWith("example.com")** also match **evil-example.com**. An exact-host allowlist is far easier to audit when upstreams are a finite list.

### 4.3. Same Host Does Not Imply Same Origin or Same Permissions

These two addresses:

~~~text
https://api.example.com/v1/data
https://api.example.com:8443/v1/data
~~~

share a host yet have **different origins** because their effective ports differ. **https://api.example.com** and **http://api.example.com** also have different origins because their schemes differ. Both differences affect TLS, credentials, firewall rules, and which actual service handles the request.

Even within the same origin, a redirect from **/v1/data** to **/admin** can violate business rules. A host allowlist cannot replace route/path controls when permissions are segmented by endpoint. Paths may be percent-decoded and normalized by proxies/servers, so path rules should align with known endpoints/routes rather than relying solely on raw string prefix checks when multiple decoding layers exist.

## 5. DNS, Destination IPs, and the Limits of URI Validation

URI validation is only the first step in controlling where a client actually connects.

A single hostname can resolve to multiple IP addresses (A/AAAA). With dynamic URLs from untrusted sources, attackers can use DNS to map an innocent-looking hostname to **127.0.0.1**, **::1**, private IPs, link-local IPs, or metadata endpoints. Unusual IP notations, DNS rebinding, and multi-hop redirects further undermine inconsistent checks.

Destination ranges typically blocked when a service may only access the public Internet:

- Loopback: e.g., **127.0.0.1**, **::1**.
- Private/unique-local: e.g., **10.0.0.0/8**, **172.16.0.0/12**, **192.168.0.0/16**, **fc00::/7**.
- Link-local: e.g., **169.254.0.0/16**, **fe80::/10**.
- Special-use ranges, metadata/control-plane addresses, and internal networks per real infrastructure; account for IPv4, IPv6, and IPv4-mapped forms.

**SSRF cannot be completely solved by calling DNS once and checking the IP before HttpClient sends the request.** That is a **time-of-check/time-of-use (TOCTOU)** flaw:

~~~text
Application checks:   api.dynamic.test -> 203.0.113.10 (allowed)
     ... a short time passes ...
HTTP library re-resolves: api.dynamic.test -> 127.0.0.1
Actual connection:    127.0.0.1
~~~

The IPs above merely illustrate resolution changing between checks; **203.0.113.0/24** is a documentation range, not a real public upstream.

To defend against SSRF on **arbitrary user-supplied URLs**, ensure **the validated IP address is the exact IP the transport connects to**, or use an **egress proxy/network policy** enforcing connection targets and blocking internal networks. When connecting over HTTPS to a pinned IP, still preserve **TLS hostname verification and SNI** for the logical hostname; never disable certificate validation to “fix” IP pinning.

**JDK HttpClient does not expose a simple option on its public builder to pin every pre-validated IP for an arbitrary URI**. If business requirements genuinely demand fetching user-supplied URLs, build a dedicated connection/egress mechanism with proper security controls instead of relying on an **InetAddress.getByName(...)** check before **send**.

Under the recommended pattern for most integration applications—**base URLs and upstream hosts come from trusted configuration rather than full user-supplied URLs**—the SSRF surface is much smaller. Even so, URI-layer allowlists and network-layer egress policies reinforce each other.

## 6. JDK HttpClient: Choosing a Redirect Policy

**java.net.http.HttpClient** lets you configure a redirect policy:

| **HttpClient.Redirect** | Meaning | When appropriate? |
| --- | --- | --- |
| **NEVER** | Do not follow redirects automatically. | **Recommended default when per-hop validation** or explicit destination policies are needed. |
| **NORMAL** | Follow redirects automatically except **HTTPS to HTTP** downgrades. | Use only when automatic handling is trusted and per-hop host/path/credential checks are not needed. |
| **ALWAYS** | Allow automatic redirects even for HTTPS → HTTP. | Use with extreme caution; unsuitable for sensitive APIs where downgrades are prohibited. |

Example:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

**NORMAL does not mean “same-origin only”**: it prevents HTTPS-to-HTTP downgrades, not cross-host redirects, and does not replace a business host allowlist. Even when a library protects certain sensitive headers, do not rely on that instead of an explicit policy for credentials and destination servers.

Note **configuration immutability**: the redirect policy belongs to the **HttpClient**, not something each request swaps on its own. An application can maintain one client for an upstream with authorized redirects and another client for endpoints requiring redirects disabled; each client manages authentication, pooling, proxies, TLS, timeouts, and observability consistently.

### 6.1. Manually Following GET Redirects with Per-Hop Destination Validation

The Java snippet below illustrates a policy **allowing only HTTPS to exact host api.example.com on port 443**. It handles **GET** only, follows only 301/302/303/307/308, rejects userinfo/fragments, limits to **4 redirects**, detects identical-URL loops, and enforces a **total deadline** across the entire chain. It **never replays POST**, **never copies Authorization/Cookie** to new URIs, and **never accepts host changes**.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URISyntaxException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class SafeRedirectGet {
    private static final String ALLOWED_HOST = "api.example.com";
    private static final int MAX_REDIRECTS = 4;
    private static final Duration TOTAL_BUDGET = Duration.ofSeconds(10);

    private final HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public HttpResponse<String> get(URI initial)
            throws IOException, InterruptedException {

        URI current = Objects.requireNonNull(initial, "initial");
        Set<URI> visited = new HashSet<>();
        long deadline = System.nanoTime() + TOTAL_BUDGET.toNanos();
        int redirectCount = 0;

        while (true) {
            // Validate both the initial URL and every post-redirect URL.
            requireAllowedDestination(current);

            if (!visited.add(current)) {
                throw new IOException("Redirect loop detected");
            }

            long remainingNanos = deadline - System.nanoTime();
            if (remainingNanos <= 0) {
                throw new HttpTimeoutException("Redirect deadline exceeded");
            }

            HttpRequest request = HttpRequest.newBuilder(current)
                    .header("Accept", "application/json")
                    .timeout(Duration.ofNanos(remainingNanos))
                    .GET()
                    .build();

            HttpResponse<String> response =
                    client.send(request, HttpResponse.BodyHandlers.ofString());

            if (!isSupportedRedirect(response.statusCode())) {
                return response; // Caller must still handle final status/body.
            }

            if (redirectCount >= MAX_REDIRECTS) {
                throw new IOException("Too many redirects");
            }

            List<String> locations =
                    response.headers().allValues("Location");
            if (locations.size() != 1) {
                throw new IOException("Missing or ambiguous Location");
            }

            URI locationReference;
            try {
                locationReference = new URI(locations.get(0));
            } catch (URISyntaxException ex) {
                throw new IOException("Invalid Location URI", ex);
            }

            // Resolve against current hop URI, not the initial base.
            URI next = current.resolve(locationReference);
            requireAllowedDestination(next);

            current = next;
            redirectCount++;
        }
    }

    private static boolean isSupportedRedirect(int status) {
        return status == 301 || status == 302 || status == 303
                || status == 307 || status == 308;
    }

    private static void requireAllowedDestination(URI uri)
            throws IOException {

        boolean allowed = uri.isAbsolute()
                && "https".equalsIgnoreCase(uri.getScheme())
                && ALLOWED_HOST.equalsIgnoreCase(uri.getHost())
                && (uri.getPort() == -1 || uri.getPort() == 443)
                && uri.getRawUserInfo() == null
                && uri.getRawFragment() == null;

        if (!allowed) {
            // Do not log full URI since queries may contain sensitive data.
            throw new IOException("Unapproved redirect destination");
        }
    }
}
~~~

Usage example:

~~~java
SafeRedirectGet gateway = new SafeRedirectGet();
HttpResponse<String> response = gateway.get(
        URI.create("https://api.example.com/v1/orders/42"));

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "Upstream returned " + response.statusCode());
}
System.out.println(response.body());
~~~

**Explanation of design decisions in the example:**

1. **followRedirects(NEVER)** keeps control over the next hop in application code. With auto-follow enabled, applications usually see only the final response and have no chance to inspect intermediate URIs before connecting.
2. **requireAllowedDestination** runs before the first request and after resolving `Location`. It verifies exact host/scheme/port; **http://api.example.com** and **https://api.example.com:8443** are both rejected.
3. **current.resolve(reference)** handles absolute `Location`s, relative paths, root paths, query-only references, and scheme-relative references per URI rules.
4. **MAX_REDIRECTS** caps the number of hops. **visited** catches identical-URI loops; an endless chain of changing query strings is still stopped by the hop limit.
5. **TOTAL_BUDGET** bounds the entire redirect chain within one time budget. Each request receives the remaining time instead of resetting the full timeout on each hop.
6. No tokens are forwarded to a new host because **new hosts are always rejected**. If an endpoint needs authentication, attach headers per the policy for the **sending origin**, rather than copying every header from an earlier request in a generic redirect handler.
7. Statuses like **304** or **300** are returned verbatim since they are outside the app's supported redirect set. The caller decides how to handle them.

**Explicit limitations:** This example illustrates validation at the **URI layer** only; it does not defend against DNS rebinding or internal IPs for arbitrary URLs, does not validate business paths/routes, does not cap response body sizes, and does not issue credentials. **BodyHandlers.ofString()** buffers the body in memory; large or streaming responses require different body handlers, size limits, and consumption strategies. Production environments should pair this with egress controls, observability, data protection, and error-mapping policies.

### 6.2. Why Not Just Check `response.uri()` After the Request Completes?

With auto-redirecting clients, once the final response arrives, some APIs expose the final URI. That helps **observability**, yet **cannot prevent dangerous requests that already went out**. If an intermediate hop already hit an internal host or leaked credentials, checking after the final response is too late.

Protection policies must run **before the transport opens each connection**. That is the primary reason to disable automatic redirect following whenever an application must audit connection targets.

## 7. Spring RestClient: Redirect Policy Lives in the HTTP Request Factory

**Spring RestClient** provides a fluent API for synchronous HTTP calls, yet actual redirect behavior depends on the underlying **ClientHttpRequestFactory** and HTTP client. You cannot tell whether a `RestClient` follows redirects just by reading:

~~~java
restClient.get()
        .uri("/v1/orders/{id}", orderId)
        .retrieve()
        .body(String.class);
~~~

When per-hop checks are needed, configure the HTTP transport **not to follow redirects automatically**, then read status and `Location` to run logic equivalent to the JDK example. One approach with Apache HttpClient 5 (when the dependency is present):

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CloseableHttpClient apacheClient = HttpClients.custom()
        .disableRedirectHandling()
        .build();

RestClient restClient = RestClient.builder()
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apacheClient))
        .build();
~~~

This illustrates how to **disable redirects at the transport layer**; validating `Location` and issuing subsequent requests must still be built in the application gateway. Other request factories (JDK, Jetty, SimpleClientHttpRequestFactory, etc.) configure redirect handling differently; check the exact implementation's docs and verify with integration tests.

When you need direct access to 3xx responses, RestClient's **exchange(...)** exposes status and headers:

~~~java
record HopResult(int status, URI location) {}

HopResult hop = restClient.get()
        .uri("https://api.example.com/v1/orders/{id}", orderId)
        .exchange((request, response) -> new HopResult(
                response.getStatusCode().value(),
                response.getHeaders().getLocation()));
~~~

This example reads the result of **a single hop**. In a full gateway, validate the URI before calling `RestClient`, resolve `Location` against the current URI, revalidate, enforce hop/deadline limits, and decide whether to proceed. Also handle response bodies, auth headers, and errors per the API contract.

**Note:** **retrieve()** applies Spring's default error-status handling; a 3xx redirect should not blindly count as successful data. When business rules require a custom redirect policy, **exchange** makes intermediate responses explicit for gateway handling.

## 8. Spring WebClient: Controlling Redirects with Reactor Netty

**Spring WebClient** provides a reactive API; using **Mono/Flux** does not automatically make redirects safe. WebClient supports multiple connectors. With **Reactor Netty**, you can explicitly **disable automatic redirects**:

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient nettyClient = HttpClient.create()
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .build();
~~~

In a reactive pipeline, to inspect an intermediate hop's status/`Location`, use **exchangeToMono** before deciding what to do next:

~~~java
Mono<String> oneHop = webClient.get()
        .uri("https://api.example.com/v1/orders/{id}", orderId)
        .exchangeToMono(response -> {
            if (response.statusCode().is3xxRedirection()) {
                URI location = response.headers()
                        .asHttpHeaders()
                        .getLocation();
                return Mono.error(new IllegalStateException(
                        "Redirect requires gateway validation: "
                        + (location == null ? "missing" : "present")));
            }
            return response.bodyToMono(String.class);
        });
~~~

This snippet **actively rejects redirects** and consumes the body of normal responses; it does **not** automatically follow `Location`. In a real WebClient gateway, re-invoking after validation can be structured as a recursive function returning **Mono** that tracks hop count and overall deadline while ensuring prior response bodies are released. If multi-hop redirects are not required by the integration, returning a clear 3xx error is usually easier to govern than building complex redirect automation.

Whenever enabling redirects on Reactor Netty or another connector, inspect that transport's exact policies regarding:

- Cross-origin redirects and whether HTTPS → HTTP is allowed.
- Methods, request bodies, and replay behavior on 301/302/303/307/308.
- Whether **Authorization**, **Cookie**, proxy credentials, and sensitive headers are forwarded.
- Which checks run **before opening a connection** to a new host.
- Hop limits, timeouts, connection limits, and response body release.

Do not assume all WebClient connectors share the same defaults. When enforcing destination policies at the application layer, run integration tests against the **exact connector and version** used in production.

## 9. Forwarding Credentials and Request Bodies

Redirects can cross into a **different origin**, which is a major security boundary. Example:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

The server then responds:

~~~http
HTTP/1.1 302 Found
Location: https://logs.evil.test/collect
~~~

If the client unconditionally copies **Authorization** into the next request, the token is leaked. Copying **Cookie**, custom auth headers (**X-API-Key**), or queries containing tokens carries the same risk. Never assume that redirects within the same company, same eTLD+1, or same TLS certificate are automatically authorized to receive the same credentials.

### 9.1. Classifying Headers by Recipient

| Header / data | Recommended policy on redirect |
| --- | --- |
| **Authorization**, **Proxy-Authorization**, **X-API-Key** | Never copy blindly to a new origin. Re-issue credentials strictly for trusted destinations and scopes. |
| **Cookie** | Let a cookie policy/jar govern domain, path, `Secure`, and `SameSite` where appropriate; backend APIs should generally avoid session cookies. |
| **Host** | Let the HTTP transport derive it from the new URI; never force the old `Host` onto a new target. |
| **Accept**, trace/correlation headers | May be needed, but evaluate information disclosure and trust boundaries between hosts. |
| **Content-Type**, **Content-Length**, body | Meaningful only when the follow-up request actually carries a body; must match the new method. |
| **Query tokens**, signed URLs | Never copy old queries onto a new `Location`; limit logging and validity windows. |
| **Idempotency-Key** | Forward only when the endpoint contract and recipient guarantee the same business scope; avoid unintended replays. |

**Stripping only `Authorization` is not enough to remove all secrets**: the old URL may contain query tokens, the body may carry sensitive data, and custom headers may hold session IDs. In gateway designs, build the follow-up request from **explicitly allowed forwarded fields** rather than cloning the old request and swapping the URI.

### 9.2. Redirects with POST and Write Operations

Suppose a client creates an order:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-42

{"customerId":"CUS-7","total":100}
~~~

If the server returns **307** to another host, **method and body must be preserved** when auto-following. That causes several failure modes:

- The body was streamed from a single-use source and **cannot be replayed**.
- The new destination may not be authorized to receive the body payload.
- If part of the operation was already processed upstream, sending another request can cause side effects; understand the server contract carefully.
- Retries interleaving with redirects can amplify request counts; evaluate **idempotency** and the chain-wide deadline.

Unless business requirements explicitly call for redirects on writes, **rejecting redirects on POST/PUT/PATCH/DELETE** is a sound defensive default. If a partner requires 307/308, document in the contract the allowed host list, body replayability, credentials, idempotency keys, and error codes.

## 10. Redirect Limits, Timeouts, Retries, and Connection Pools

Redirects issue extra HTTP requests, so their cost accumulates across the whole operation:

~~~text
Request 1 (200 ms) -> 302
Request 2 (400 ms) -> 307
Request 3 (2,000 ms) -> 200
Total network time approx. 2,600 ms + DNS/TLS/queue/processing
~~~

If each hop receives a **5-second** timeout with no total deadline, 10 hops can consume many times the expected latency. A reliable setup includes:

1. A **redirect hop limit** separate from the **retry limit**.
2. A **total deadline** for the whole logical request, covering pool wait, DNS, TLS, every hop, retries, and backoff where controlled by the app.
3. Appropriate **connect timeouts** and response/read limits at the transport layer; do not assume a request timeout covers every phase in every library.
4. Limits on connection counts and concurrent requests; redirects can amplify load on upstreams or CDNs.
5. URL loop detection, paired with a hop limit to stop loops with continuously changing URIs.
6. Semantic errors returned to callers: **redirect disallowed**, **redirect loop**, **too many redirects**, **invalid Location**, **timeout**, **final HTTP error**.

### 10.1. Redirects Differ from Retries and Caching

A request may experience:

~~~text
GET /orders/42
  -> 301 /v2/orders/42
  -> 503 Service Unavailable
  -> retry -> GET /v2/orders/42
~~~

Here the redirect points to a new endpoint, while retry responds to the 503 error. If middleware retries the entire chain from the start, it may repeat the 301 hop and send more requests than intended. Design max attempts, total deadlines, and clear observability into which layer performs retries.

**301 and 308** carry permanent semantics and may be cached per HTTP rules. When API structures change, stale or over-cached redirects can keep clients hitting obsolete URLs. In partner integrations, monitor 301/308 occurrences and update configured base paths when API contracts evolve; never treat permanent redirects as a substitute for accurate endpoint configuration.

### 10.2. Connection Reuse Does Not Mean Trust Reuse

HTTP clients may reuse connections per host/connection pool and apply transport optimizations. However, **permission to send credentials** is an application-layer decision. Never infer that sharing a connection pool, HTTP/2 multiplexing, or shared TLS infrastructure gives two origins equal trust.

Keep **logical destination** checks (scheme/host/port/path) separate from **actual network addressing** (DNS/IP/egress). These are two complementary control layers that work together to keep requests inside intended boundaries.

## 11. Safe Observability for Redirect Chains

If an HTTP client records only the final response, operations teams cannot tell how many hosts a request traversed, why latency spiked, or whether credentials were sent elsewhere.

Measure or record:

| Signal | Operational value |
| --- | --- |
| **Redirect count / chain length** | Detects abnormal hop growth or stale endpoint configurations. |
| **Per-hop status** | Distinguishes 301/302/303/307/308 from final HTTP errors. |
| **Normalized host/origin** | Detects redirects to unapproved targets without logging full URIs containing sensitive data. |
| **Redirect rejected reason** | E.g., **scheme_not_allowed**, **host_not_allowed**, **port_not_allowed**, **hop_limit**, **invalid_location**, **loop**. |
| **Chain-wide and per-hop elapsed time** | Pinpoints slow legs and DNS/TLS/connection-pool overhead. |
| **Method transition** | Spots POST converted to GET or bodies being replayed. |
| **Credential forwarding decision** | Audits allow/deny decisions at origin boundaries. |

Never log **Authorization**, **Cookie**, query tokens, signed URLs, or full response bodies in diagnostic logs. Label metrics by **path template** and trusted host group rather than per-ID URLs to avoid high cardinality and data leaks.

With distributed tracing, create a span per hop or **redirect** events inside the logical request span. Ensure each event records hop index, status, sanitized URI/host, decision reason, and total duration. Never let instrumentation itself send requests to unvalidated URLs.

## 12. Testing Common Redirect Scenarios

To test true client behavior, use one or more mock HTTP servers (such as **WireMock** or **MockWebServer**) capable of returning controlled statuses and `Location` headers. When production policy permits only HTTPS/fixed hosts, integration test setups should use a **TLS test server and safe host mapping** or an explicitly injected test policy; never weaken production policies just to make unit tests easy to run.

### 12.1. Functional Test Suite

| Simulated request/response | Expected outcome |
| --- | --- |
| **200 OK** on first hop | Returns response, issues no extra request. |
| **301 Location: /v2/items/42** | Resolves against current URI, proceeds if path/origin permitted. |
| **302 Location: ../items/42** | Resolves relative path properly, then validates. |
| **303 Location: ?view=summary** after GET | Follows with GET if URI passes policy. |
| **307/308** after POST | Rejected under GET-only policy; does not resend body. |
| **304 Not Modified** | Not treated as a redirect. |
| **302 missing Location** | Returns clear error, issues no new request. |
| **302 with malformed Location** | Rejected and recorded as **invalid_location**. |
| **302 with multiple distinct Location headers** | Rejected as ambiguous under strict policy. |
| **302 Location pointing back to prior URL** | Detects loop and halts. |
| Chain of `Location`s generating endless new URLs | Halts at **hop limit** or **deadline**. |
| Slow first hop followed by slow second hop | Total deadline does not reset per hop. |

### 12.2. Security Test Suite

Suppose the policy permits only **https://api.example.com:443/**; each input below must be checked before connecting:

| Server-returned Location | Result under example policy | Reason |
| --- | --- | --- |
| **https://api.example.com/v1/items/42** | Allow | Matches scheme, host, and effective port. |
| **https://API.EXAMPLE.COM/v1/items/42** | Allow | Hostname comparison is case-insensitive. |
| **https://api.example.com:443/v1/items/42** | Allow | Explicit HTTPS port 443. |
| **http://api.example.com/v1/items/42** | Reject | HTTP downgrade. |
| **https://api.example.com:8443/v1/items/42** | Reject | Port outside allowlist. |
| **https://api.example.com.evil.test/x** | Reject | Actual host differs. |
| **https://api.example.com@evil.test/x** | Reject | Actual host is **evil.test**, has userinfo. |
| **//evil.test/x** | Reject | Scheme-relative reference changes host. |
| **https://127.0.0.1/** | Reject | Host not in allowlist; add egress policy for SSRF. |
| **http://169.254.169.254/latest/meta-data/** | Reject | Disallowed host and scheme; metadata service risk. |
| **file:///etc/passwd** | Reject | Disallowed scheme, no HTTP host. |
| **https://api.example.com/v1/x#fragment** | Reject per example policy | Backend policy disallows fragments. |
| **https://api.example.com/other** | Allowed by example host policy; may be rejected by route policy | Valid host is **insufficient** to authorize endpoint access. |

Crucial point: **test URL validation before the HTTP client connects**, not only by inspecting the final outcome. Stand up a second mock server acting as a “disallowed host” and assert **its received request count is 0**. That provides far stronger proof than merely asserting the caller received an exception after a request was already dispatched.

For network-layer tests, add cases where DNS changes IP between validation and connect if the system accepts dynamic URLs. Run these tests over a real connection/proxy path or controlled transport; hostname-comparing unit tests cannot prove safety against DNS rebinding.

### 12.3. Checking Headers and Bodies Across Two Hops

Simulated scenario:

1. Host A receives a request with **Authorization: Bearer ...**.
2. A returns **302** to host B.
3. Verify per policy that **B does not receive the token**, even if B is authorized to serve certain public data.
4. For **307** with a non-replayable body, verify the client rejects or handles per contract instead of silently sending a bodyless request.
5. Verify GET after **303** does not accidentally retain **Content-Type/Content-Length** from the original POST.

Run these tests with the **exact production request factory or WebClient connector**, because automatic redirect, HTTP method, and header forwarding behaviors vary across libraries.

## 13. Case Study: Report API Redirecting to a CDN

A partner integration application calls:

~~~text
GET https://api.partner.example.com/v1/reports/R-42
Authorization: Bearer <partner-api-token>
~~~

The partner responds:

~~~http
HTTP/1.1 302 Found
Location: https://downloads.partner.example.com/reports/R-42.pdf?signature=abc
~~~

In the integration contract, **downloads.partner.example.com** is an approved file-download domain. However, **partner-api-token is strictly for api.partner.example.com**; the file-download URL carries its own independent, time-limited signature.

Designing the appropriate policy:

1. **API host:** send GET only to **api.partner.example.com** over HTTPS:443, attaching the API token.
2. **Redirect:** allow 302 only from that report endpoint to **downloads.partner.example.com** over HTTPS:443; disallow redirects to any third host.
3. **Headers:** never copy the API **Authorization** header to the download host; send only required public headers.
4. **Method:** the follow-up download request remains GET; no body replay or side effects.
5. **Query:** treat the signed URL as sensitive data; avoid logging the full URI or sending it to other hosts.
6. **Resources:** limit file size, redirect count, and total deadline; stream responses for large files.
7. **DNS/egress:** enforce infrastructure network policies restricting destinations; actual connected IPs must not point to unapproved internal networks.
8. **Testing:** verify the download host receives the right GET, **receives no API token**, and any `Location` pointing to an unknown host is rejected before connecting.

If tokens were sent through default redirects unchecked, simply enabling **followRedirect(true)** could create a security vulnerability. If a policy allows same-origin only, this chain gets rejected; that is the right outcome for **that policy** and requires an explicit business contract to open a controlled exception.

## 14. Checklist When Implementing Redirects in HTTP Clients

1. **Know your transport's exact policy**: JDK **NEVER/NORMAL/ALWAYS**, RestClient request factory, WebClient connector.
2. **Check status codes**: handle only redirect codes permitted by the contract; never treat every 3xx as a command to continue.
3. **Parse `Location` as a URI-reference** and resolve against the **current hop's URI**.
4. **Re-validate the entire destination before sending**: scheme, host, effective port, userinfo, business path/route, and fragment policy.
5. **Control real DNS/IPs** when accepting dynamic URLs with egress protection; never rely on a single pre-request DNS lookup.
6. **Never forward credentials across origins** without explicit authorization; inspect custom headers, cookies, query tokens, and bodies too.
7. **Handle methods properly**: especially 301/302/303 with POST and 307/308 with replayable bodies.
8. **Cap hops, total deadlines, retries, and resources**; detect loops and avoid logging URLs containing sensitive data.
9. **Observe every hop**: status, allowed host, rejection reason, timing, redirect count, and method transitions.
10. **Test on the real implementation** and verify blocked hosts **receive zero requests**.

**Remember:** 3xx and `Location` only propose a next destination—they do not authorize it. A trustworthy client must decide **whether connecting is allowed, whether sending the method/body is allowed, and whether forwarding credentials is allowed** at every single hop. Only when all three conditions hold should the next request be created.

### References

- [RFC 9110 — HTTP Semantics, 3xx Redirection](https://www.rfc-editor.org/rfc/rfc9110#section-15.4) — semantics of 301/302/303/307/308.
- [RFC 9110 — Location](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.2) — syntax and interpretation of URI-reference in `Location`.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — URI resolution, scheme, authority, path, and normalization.
- [Java SE 21 — HttpClient.Redirect](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html) — `NEVER`, `NORMAL`, `ALWAYS` policies.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient and WebClient.
- [Reactor Netty Reference — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connector configuration and redirect behavior.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — destination validation, IP/DNS, and network controls.
