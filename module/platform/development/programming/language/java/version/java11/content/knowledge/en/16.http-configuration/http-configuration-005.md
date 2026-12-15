# Java 11+ — HTTP Configuration: `ProxySelector` and Proxy Selection

## 1. Objectives and operating model

When a Java application sends an HTTP request, the connection may go **directly to the destination server** or **through a proxy** according to network policy. A proxy is an intermediary that can help an organization manage egress traffic, enforce access control, log access, or apply infrastructure rules. Not every connection is permitted to use the same proxy, and some internal destinations must be connected to directly.

Starting in **Java 11**, the standard `java.net.http.HttpClient` supports proxy configuration via `java.net.ProxySelector`:

```java
HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.example.com", 8080)))
        .build();
```

The snippet above illustrates configuration and **does not send a request by itself**. It requires imports for `java.net.http.HttpClient`, `java.net.ProxySelector`, and `java.net.InetSocketAddress`. The host `proxy.example.com` is only a placeholder name and must be replaced with an actually authorized proxy at deployment time.

Fundamental mechanism:

1. The application builds an `HttpClient`, optionally supplying a `ProxySelector` via `HttpClient.Builder.proxy(...)`.
2. Before establishing an appropriate connection, the client uses the proxy policy to determine the route to the target URI.
3. `ProxySelector.select(URI)` returns a list of candidate `Proxy` objects in preference order; the element `Proxy.NO_PROXY` represents a **direct connection**.
4. HttpClient proceeds to connect within its capabilities and implementation rules. Selecting a proxy does not mean the proxy is definitely reachable or that the request succeeded.
5. When a connection to a proxy cannot be established, `connectFailed(...)` is the callback notifying the selector of the failure so the policy can adjust its candidate list.

**`ProxySelector` selects connection routes; it is not an HTTP response handler, HTTP authenticator, DNS resolver, or proxy server.** Creating a `ProxySelector` does not start a proxy server, does not forward bytes anywhere until a client uses it, and does not guarantee an HTTP request will succeed.

## 2. Common ways to configure proxies in Java 11+

| `HttpClient` configuration | Intended behavior | When suitable |
| --- | --- | --- |
| Do not call `Builder.proxy(...)` | Client uses the **default proxy selector** per environment/JDK configuration and API contract. | Application wants to honor the environment's general proxy settings. |
| `.proxy(ProxySelector.of(address))` | A **fixed HTTP proxy** used for `http` and `https` URIs per the factory. | Service has one authorized egress proxy and needs no destination-based routing. |
| `.proxy(HttpClient.Builder.NO_PROXY)` | **Do not use a proxy**; connect directly. | Application explicitly requires bypassing the default proxy configuration. |
| `.proxy(customSelector)` | Selection rules based on URI/hostname/scheme/application policy. | Need to distinguish internal destinations, proxied destinations, and dedicated routes. |

### 2.1. Default proxy configuration

```java
HttpClient client = HttpClient.newHttpClient();
ProxySelector systemSelector = ProxySelector.getDefault();
```

`ProxySelector.getDefault()` returns the JVM-wide registered selector, which can be influenced by **system properties** and environment settings. If the application does not specify a proxy on the builder, HttpClient uses the default selector per the API specification. In practice, environment variables and OS settings differ; never assume the application always uses a proxy or always connects directly.

**Important pitfall:** `client.proxy()` can return `Optional.empty()` when **no selector was explicitly specified on the builder**, even though the client may still use an **unexposed** default selector. Therefore:

```java
boolean explicit = client.proxy().isPresent();
```

`explicit == false` only means "no selector was explicitly configured on the builder", **not** proof that requests bypass proxies. To actually disable proxying, provide `HttpClient.Builder.NO_PROXY`.

Avoid calling `ProxySelector.setDefault(...)` everywhere just to change a single client; that is a **JVM-wide** change that easily affects other libraries and subsequently created clients. Prefer local configuration on the builder.

### 2.2. Fixed proxy with `ProxySelector.of`

```java
InetSocketAddress proxyAddress =
        new InetSocketAddress("proxy.example.com", 8080);

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(proxyAddress))
        .build();
```

`ProxySelector.of(InetSocketAddress)` has existed since **Java 9** and continues to work cleanly in Java 11 and later. Per the Java API, the factory returns a selector using the given proxy for `http` and `https` requests. `InetSocketAddress` holds only the **proxy's** host and port, not the target server's URL and not a string like `"http://user:password@proxy:port"`.

A lesser-known detail: `ProxySelector.of(null)` is a valid factory call to **disable proxying**, though in HttpClient code `HttpClient.Builder.NO_PROXY` expresses direct-connection intent more clearly:

```java
ProxySelector directSelector = ProxySelector.of(null);
HttpClient directClient = HttpClient.newBuilder()
        .proxy(HttpClient.Builder.NO_PROXY)
        .build();
```

Do not pass `null` to mean "no proxy" arbitrarily across APIs: `ProxySelector.of(null)` has its own contract, distinct from passing `null` to other methods.

## 3. Understanding `ProxySelector.select(URI)` and its return value

Core API:

```java
public abstract List<Proxy> select(URI uri);
```

The `uri` parameter is the **URI of the target resource**, such as `http://service.example.invalid/report` or `https://api.example.invalid/v1/items`. It is **not** the URI of the proxy server.

A custom selector can return:

```java
return List.of(new Proxy(
        Proxy.Type.HTTP, new InetSocketAddress("proxy.example.com", 8080)));
```

Or return a direct connection:

```java
return List.of(Proxy.NO_PROXY);
```

These snippets are illustrative method bodies and do not run standalone. They require `java.net.Proxy`, `java.net.InetSocketAddress`, and `java.util.List`.

Per the `ProxySelector` contract, the list represents **route choices in preference order**. When no proxy is desired, return a list containing **`Proxy.NO_PROXY`**, not `null` or an empty list. A selector may return multiple proxies so the client can try alternatives as appropriate; **do not** infer that every `HttpClient` must try every item in the list according to a fixed algorithm you assume, as fallback behavior depends on protocol and implementation.

Java's `Proxy.Type` values include `DIRECT`, `HTTP`, and `SOCKS`. `Proxy.NO_PROXY` is the standard direct choice. For Java `HttpClient`, the most clearly documented case is an **HTTP proxy** used with `http` and `https`. Do not assume a custom selector returning `Proxy.Type.SOCKS` is guaranteed to work with `HttpClient` in every case; verify the actual JDK, protocol, and environment if your network requires SOCKS.

### What should selection be based on?

- **Scheme:** `http` or `https`; do not assume other schemes are supported by `HttpClient`.
- **Hostname:** internal/loopback targets, corporate domain groups, targets required to traverse an egress gateway.
- **Port:** if policy distinguishes targets by port; `uri.getPort()` may be `-1` if the URI omits an explicit port.
- **Security specifics:** destinations required to go through a proxy must not automatically bypass it on proxy failure unless policy permits.

When comparing hostnames, normalize case (DNS hosts are case-insensitive), define subdomain matching clearly, and avoid `String.contains("example.com")` for allow/deny decisions. The string `"evil-example.com"` contains `"example.com"` but is not a subdomain of `example.com`.

## 4. Custom selector: `select` and `connectFailed`

To choose proxies per URI, extend `ProxySelector` and implement **both** abstract methods:

```java
@Override
public List<Proxy> select(URI uri) {
    // Return list of Proxy, possibly containing Proxy.NO_PROXY.
}

@Override
public void connectFailed(URI uri, SocketAddress address, IOException error) {
    // Record proxy connection failure (do not log credentials).
}
```

The lines above are an illustrative skeleton, not a complete class. Section 6 contains a standalone runnable example.

`connectFailed(URI uri, SocketAddress sa, IOException ioe)` **is not a callback for failed HTTP status codes**. It signals that a **connection to a proxy** (or proxy/SOCKS depending on API and caller) could not be established. HTTP `404`/`422` from the target application or HTTP `407 Proxy Authentication Required` after connecting to the proxy are separate situations handled through protocol, status, authentication, or error logic.

A custom selector can use `connectFailed` to record metrics, temporarily mark a proxy unhealthy, and adjust priority. This callback should not automatically drop the proxy and send sensitive requests **directly** to the Internet if corporate rules require going through a proxy.

**Concurrency:** a single `HttpClient` is shared across many requests, so a selector with mutable state must be thread-safe. Do not use an unsynchronized mutable `ArrayList` or `HashMap` to update proxy health across callbacks. `AtomicInteger`, concurrent collections, or immutable state are appropriate choices depending on need.

## 5. Logic flow during proxy selection

```text
HTTP request URI
         |
         v
Does HttpClient have a ProxySelector?
         |
         +-- Explicit selector -------------+
         |                                  |
         +-- Unconfigured: default ---------+
                                            |
                                            v
                                 ProxySelector.select(URI)
                                            |
                        +-------------------+------------------+
                        |                                      |
                   Proxy.NO_PROXY                          Proxy.Type.HTTP
                        |                                      |
                        v                                      v
                 Direct connection                    Connect to proxy
                        |                                      |
                        +-------------------+------------------+
                                            |
                                    HTTP/TLS exchange
                                            |
                                            v
                            HttpResponse or I/O error
```

This is a conceptual diagram, not a guarantee that every client calls `select` exactly once per request. Redirects, connection reuse, proxy fallback, HTTP versions, and system settings can make the actual flow more complex.

For `HTTP` over an HTTP proxy, the HTTP request may be sent to the proxy using target-URI framing. For `HTTPS` over an HTTP proxy, the protocol typically uses a **`CONNECT` tunnel** before performing TLS with the destination server. Having the selector pick an HTTP proxy for an `https` URI **does not** prove the tunnel, TLS certificate, or proxy authentication succeeded. Therefore, the example below **sends HTTP only** to a stub proxy; HTTPS selection is verified at the policy-selection level only without making an HTTPS connection.

## 6. Standalone Java 11+ example: proxy for remote target, direct for loopback

The program uses two `HttpServer` instances provided by the JDK `jdk.httpserver` module:

- `origin` simulates the destination server on `127.0.0.1`, returning `via-origin`.
- `proxy` simulates an HTTP proxy on `127.0.0.1`, returning `via-proxy`. The stub proxy **does not forward requests** to the final server; its goal is to prove `HttpClient` connected to the selected proxy.
- `RoutingPolicy` chooses `Proxy.Type.HTTP` when the URI hostname is `service.example.invalid`, and `Proxy.NO_PROXY` when the URI points to `127.0.0.1` or `localhost`. For other hosts, this demo policy returns direct; **production must replace that branch according to the organization's security requirements**.
- `client.send(...)` sends a request to the sample hostname `service.example.invalid`: because the proxy is available on loopback, the program **needs no DNS or Internet access to the sample hostname**. Another request to `127.0.0.1` goes directly to `origin`.
- Also checks the selector with an HTTPS URI **at the route-selection level only**, plus the `ProxySelector.of(null)` factory and `HttpClient.Builder.NO_PROXY`.

Save as **`ProxySelectorDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;

public final class ProxySelectorDemo {
    static final class RoutingPolicy extends ProxySelector {
        private final Proxy httpProxy;
        private final AtomicInteger failures = new AtomicInteger();

        RoutingPolicy(InetSocketAddress proxyAddress) {
            this.httpProxy = new Proxy(Proxy.Type.HTTP, proxyAddress);
        }

        @Override
        public List<Proxy> select(URI uri) {
            Objects.requireNonNull(uri, "uri");
            String scheme = uri.getScheme();
            String host = uri.getHost();
            if (scheme == null || host == null) {
                throw new IllegalArgumentException("Absolute URI with host required");
            }
            if (!"http".equalsIgnoreCase(scheme) && !"https".equalsIgnoreCase(scheme)) {
                return List.of(Proxy.NO_PROXY);
            }
            String normalizedHost = host.toLowerCase(Locale.ROOT);
            if ("127.0.0.1".equals(normalizedHost) || "localhost".equals(normalizedHost)) {
                return List.of(Proxy.NO_PROXY);
            }
            if ("service.example.invalid".equals(normalizedHost)) {
                return List.of(httpProxy);
            }
            return List.of(Proxy.NO_PROXY);
        }

        @Override
        public void connectFailed(URI uri, SocketAddress address, IOException error) {
            Objects.requireNonNull(uri, "uri");
            Objects.requireNonNull(address, "address");
            Objects.requireNonNull(error, "error");
            failures.incrementAndGet();
        }
    }

    static void reply(HttpExchange exchange, String text) throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "text/plain; charset=UTF-8");
        exchange.sendResponseHeaders(200, data.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(data);
        }
    }

    static HttpRequest request(URI uri) {
        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");
        HttpServer origin = HttpServer.create(new InetSocketAddress(loopback, 0), 0);
        HttpServer proxy = HttpServer.create(new InetSocketAddress(loopback, 0), 0);
        origin.createContext("/", exchange -> reply(exchange, "via-origin"));
        proxy.createContext("/", exchange -> reply(exchange, "via-proxy"));
        origin.start();
        proxy.start();
        try {
            RoutingPolicy policy = new RoutingPolicy(
                    new InetSocketAddress(loopback, proxy.getAddress().getPort()));
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .proxy(policy)
                    .build();

            URI remote = URI.create("http://service.example.invalid/report");
            URI local = URI.create(
                    "http://127.0.0.1:" + origin.getAddress().getPort() + "/direct");
            URI secureRemote = URI.create("https://service.example.invalid/secure");

            System.out.println("remote-is-http-proxy=" +
                    (policy.select(remote).get(0).type() == Proxy.Type.HTTP));
            System.out.println("https-is-http-proxy=" +
                    (policy.select(secureRemote).get(0).type() == Proxy.Type.HTTP));
            System.out.println("local-is-direct=" +
                    (policy.select(local).get(0) == Proxy.NO_PROXY));
            System.out.println("client-explicit-selector=" + client.proxy().isPresent());

            HttpResponse<String> proxied = client.send(request(remote),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            System.out.println("proxied-status=" + proxied.statusCode());
            System.out.println("proxied-body=" + proxied.body());

            HttpResponse<String> direct = client.send(request(local),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            System.out.println("direct-status=" + direct.statusCode());
            System.out.println("direct-body=" + direct.body());

            System.out.println("factory-null-direct=" +
                    (ProxySelector.of(null).select(remote).get(0) == Proxy.NO_PROXY));
            System.out.println("builder-no-proxy=" +
                    (HttpClient.Builder.NO_PROXY.select(remote).get(0) == Proxy.NO_PROXY));
            System.out.println("connection-failures=" + policy.failures.get());
        } finally {
            origin.stop(0);
            proxy.stop(0);
        }
    }
}
```

Compile with **JDK 11 or later**; `--release 11` verifies the example uses no post-Java 11 APIs:

```bash
javac -encoding UTF-8 --release 11 --add-modules jdk.httpserver ProxySelectorDemo.java
java --add-modules jdk.httpserver ProxySelectorDemo
```

**Verified stdout:**

```text
remote-is-http-proxy=true
https-is-http-proxy=true
local-is-direct=true
client-explicit-selector=true
proxied-status=200
proxied-body=via-proxy
direct-status=200
direct-body=via-origin
factory-null-direct=true
builder-no-proxy=true
connection-failures=0
```

Explanation of results:

1. `remote-is-http-proxy=true`: the policy selects an HTTP proxy for `http://service.example.invalid/report`.
2. `https-is-http-proxy=true`: the policy **also selects an HTTP proxy** for the HTTPS URI. This checks only the selection list, **not** sending HTTPS or verifying CONNECT/tunnel.
3. `local-is-direct=true`: the loopback URI uses `Proxy.NO_PROXY`, so the request does not go through the stub proxy.
4. `client-explicit-selector=true`: the client was built with `.proxy(policy)`, so `HttpClient.proxy()` has an `Optional` containing the supplied selector.
5. `proxied-status=200` and `proxied-body=via-proxy`: the client connected to the loopback stub proxy for the sample URI; the stub proxy returned a result **without forwarding**.
6. `direct-status=200` and `direct-body=via-origin`: the same client called the loopback origin HTTP server directly.
7. `factory-null-direct=true` and `builder-no-proxy=true` verify two ways of obtaining a direct selector.
8. `connection-failures=0`: both connections in the example succeeded, so no proxy connection failure was recorded. **Do not** treat this 0 as a guarantee that `connectFailed` is always called for every error type; this is simply a succeeding fixture.
9. `finally` stops both servers to avoid leaving background services running. Ports are chosen by the OS rather than hard-coded.

A sandboxed environment disallowing loopback sockets may refuse to run the server. Even then, `RoutingPolicy.select(URI)` can be unit-tested without networking, followed by HTTP integration tests where the environment permits.

## 7. System configuration and selector scope

`ProxySelector.getDefault()` reflects the JVM's default selector; JDK proxy configuration can draw from several networking system properties. At deployment time, consult the `java.net` documentation for your JDK version:

- `http.proxyHost` / `http.proxyPort` for HTTP when the corresponding system policy is active.
- `https.proxyHost` / `https.proxyPort` for HTTPS when applicable.
- `http.nonProxyHosts` is documented as the bypass host list per property rules; do not guess similar property names for every scheme.
- `java.net.useSystemProxies` applies per the JDK's startup system-proxy policy; it is not automatically handled identically by every HTTP library.

This is **environment-dependent configuration**, with no guarantee that OS, JVM, container, CI, and application all share a uniform selector. When supplying a **custom selector** via `Builder.proxy(custom)`, do not assume it automatically honors the default selector's bypass properties: you must implement the policy yourself or delegate to the default selector when needed.

**When changes take effect:** `HttpClient` is built with per-client configuration and typically reuses connections. Do not change the system proxy after building a client and expect existing connections to immediately reroute. If egress policy or proxy settings change, plan to build a new client or refresh resources per runtime requirements.

**`HttpClient.proxy()` observes explicit configuration, not actual traffic paths.** To verify traffic traverses a proxy, test through an observable proxy in a controlled environment or inspect authorized network logs/metrics.

## 8. Proxy authentication and HTTPS CONNECT

### 8.1. Proxy requiring authentication

A corporate proxy may return `407 Proxy Authentication Required`. This is an **HTTP status from the proxy**, distinct from HTTP `401 Unauthorized` from the destination resource. You can configure an `Authenticator` on the client:

```java
// Conceptual snippet requiring an application-implemented Authenticator.
// The Authenticator must supply credentials matching the proxy's requirements.
HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(proxyAddress))
        .authenticator(proxyAuthenticator)
        .build();
```

Here `proxyAddress` and `proxyAuthenticator` must be initialized by the application environment; do not put `"username:password"` in target URLs or print credentials to logs. Proxy authentication mechanisms and restrictions for HTTPS tunnels depend on the JDK/implementation; for instance, proxy Basic authentication can be restricted by JDK security policies on CONNECT. Inspect the proxy server, TLS, and authentication configuration transparently instead of disabling safeguards just to make tests pass.

`Authenticator` can distinguish whether the requestor is a proxy or a server via the authentication request type. Never send internal credentials to unknown hosts or unauthorized proxies. Pull secrets from secure config/secrets managers; never hard-code passwords.

### 8.2. HTTPS proxy/tunnel

For HTTPS through an **HTTP proxy**, the client typically establishes a `CONNECT` tunnel and then performs a TLS handshake with the **HTTPS target**, rather than turning HTTPS traffic into plaintext for the proxy merely because a proxy was selected. A corporate proxy performing TLS inspection is a separate security setup requiring an appropriate client trust store and certificate rules.

Notes:

- `ProxySelector.select(httpsUri)` returning `Proxy.Type.HTTP` only reflects **proxy selection policy**, not that TLS succeeded.
- The proxy or network may block `CONNECT`, require authentication, or restrict ports.
- HTTP/2 can be constrained by proxies and the client may use HTTP/1.1 depending on environment/implementation. Do not infer the actual protocol solely from `client.version()` or the builder preference.
- Never disable certificate hostname checks or trust arbitrary certificates to "fix proxy errors". Establish the proper TLS/tunnel configuration per organizational policy.

## 9. Common errors when connecting via a proxy

| Symptom | Possible cause category | What to check |
| --- | --- | --- |
| `ConnectException`/`IOException` contacting proxy | Wrong proxy host/port, TCP unreachable, firewall/network. | Check proxy address, DNS, network permissions, controlled logs, and timeouts. |
| HTTP `407` | Proxy requires auth, wrong credentials, or auth scheme restricted. | Check `Authenticator` and proxy/JDK policy; do not confuse with `401` from origin. |
| HTTP `502`/`504` via proxy | Proxy/gateway cannot reach target or upstream timed out. | Distinguish connecting to the proxy from the proxy connecting to the origin. |
| Internal host should be direct yet goes via proxy | Selector lacks bypass rule, custom selector ignores default nonProxyHosts, wrong hostname normalization. | Unit-test `select(uri)` for local/internal targets. |
| Host must go via proxy yet goes direct | Selector returns `NO_PROXY` in wrong branch, unsafe fallback, or different client config. | Check fail-closed policy, actual environment, and client instance. |
| `client.proxy().isEmpty()`, yet requests still go via proxy | Client has no explicit selector and uses the default selector. | Check `ProxySelector.getDefault()` and runtime behavior; do not treat Optional.empty as "direct". |
| HTTPS proxy selected, yet TLS fails | CONNECT, certificate/trust store, hostname validation, auth, or protocol limitation. | Separate selection, proxy connection, tunnel, and TLS steps. |
| Changed `ProxySelector.setDefault`, yet requests keep same route | Client/connections already created, per-client config, or connection reuse. | Review client lifecycle and recreate per policy if needed. |
| Tests accidentally hit a real proxy | Tests inherit the machine/CI default selector. | Use an explicit selector (`NO_PROXY` or local fixture) in tests. |

Do not handle every failure with a `catch (IOException e) { useDirectConnection(); }` branch. For targets required to traverse a proxy for security controls, **direct fallback can violate egress policy or leak data**. When a proxy is mandatory, rejecting the connection and reporting a clear error is usually the right behavior.

## 10. Designing a safe proxy-selection policy

A good custom selector must reflect network rules, not just an example `if (host.startsWith(...))`:

1. **Categorize destinations:** an approved list of domains/hosts/ports for direct access, a list requiring a proxy, and disallowed destinations.
2. **Exact host matching:** normalize hostnames per application rules. If subdomains must be supported, compare `host.equals("example.com") || host.endsWith(".example.com")` rather than `host.contains("example.com")`.
3. **Watch DNS and internal addresses:** a hostname can resolve to a private IP, loopback, or another address after the selector decides. If the goal is SSRF prevention/egress control, hostname string checks alone **are not enough**; DNS, network, and redirect controls are also required.
4. **Fail closed when proxy is mandatory:** a proxy error does not automatically turn into `NO_PROXY` unless policy explicitly allows an alternate path.
5. **Do not invent/probe credentials:** proxy auth is independent of proxy selection; secrets must be centrally managed and narrowly scoped.
6. **Account for redirects:** post-redirect URIs may have different hosts/schemes. Do not assume an initial request policy protects every new destination.
7. **Thread-safety:** a selector may be used while multiple HTTP requests run concurrently. Use immutable state, atomics, or proper synchronization.
8. **Controlled observability:** metrics for selected routes, connection failures, 407s, and latency, without logging tokens, cookies, credentials, or full URIs containing sensitive queries.
9. **Periodic re-testing:** when upgrading JDKs or changing environment proxies, rerun unit/integration tests across URI groups, HTTPS, and error branches.

## 11. `ProxySelector` testing strategy

Split testing into two layers to avoid Internet dependencies:

### 11.1. Selector unit tests (no network)

Test `select(URI)` directly:

| Input URI | Example policy | Expected assertion |
| --- | --- | --- |
| `http://service.example.invalid/report` | Host mapped to HTTP proxy. | First element has `type() == Proxy.Type.HTTP` and exact address. |
| `https://service.example.invalid/secure` | Same host over HTTPS. | Also selects HTTP proxy **at policy level**; does not verify CONNECT. |
| `http://127.0.0.1:8080/health` | Loopback bypass. | `Proxy.NO_PROXY`. |
| `http://localhost:8080/health` | Loopback host bypass. | `Proxy.NO_PROXY`. |
| `http://other.example.invalid/resource` | Demo policy returns direct. | `Proxy.NO_PROXY`; production may need fail closed. |

Also test URIs without valid hostnames, unsupported schemes, mixed case, confusingly similar domains, non-default ports, bad proxy addresses, and bypass policies. Do not rely on `ProxySelector.getDefault()` in unit tests because JVM/CI state varies.

### 11.2. Integration tests with a stub proxy

Run a fake proxy on loopback to accept HTTP requests and return a sentinel string; a separate origin server returns a different string. Use a client with `.proxy(customSelector)` and send two requests:

- `remote` receives `via-proxy` from the stub proxy.
- `local` receives `via-origin` from the origin.

This verifies **the client uses the route** chosen by the selector, not just the return value of `select(URI)`. However, the fake proxy in section 6 does **not** test forwarding, 407 auth, or HTTPS CONNECT, so do not use those results to claim a production proxy supports HTTPS or authentication.

Test failure scenarios separately: proxy port closed, timeout, proxy returning 407, routes requiring direct, routes requiring proxy, and destination server returning HTTP errors. Those cases may require dedicated fixtures; do not conflate "connect failed" with HTTP status errors.

## 12. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Not calling `Builder.proxy` guarantees going direct." | The client may use the **default ProxySelector**. |
| "`client.proxy() == Optional.empty()` means proxy is disabled." | It only means no explicit selector was set; the default selector may still be used. |
| "`ProxySelector.of` works only for HTTP, not HTTPS." | The factory is documented for **HTTP and HTTPS** using an HTTP proxy. |
| "`ProxySelector.of(null)` throws an error for null." | This API uses `null` to **disable proxying** per the factory contract. |
| "`Proxy.NO_PROXY` is an unauthenticated proxy server." | It is a **direct connection** directive; there is no proxy server. |
| "`select(URI)` receives the proxy's URL." | It receives the **target URI being accessed** and returns the appropriate routes. |
| "The `connectFailed` callback is called for every HTTP 4xx/5xx." | It is a **proxy connection failure** notification, not a status handler. |
| "Returning `List.of()` represents direct." | Return a list containing `Proxy.NO_PROXY`. |
| "Selecting an HTTP proxy means HTTPS is guaranteed to work." | CONNECT, TLS/certificates, and auth must still succeed. |
| "A SOCKS selector is guaranteed to work with every HttpClient." | Do not assume SOCKS support without verifying the JDK and implementation. |
| "A custom selector automatically applies `http.nonProxyHosts`." | Only if you code or delegate it; your selector owns the policy. |
| "If the proxy fails, just send direct to keep the service up." | Can violate security requirements; fail closed when proxy is mandatory. |
| "Changing `setDefault` switches proxies immediately for all running clients." | Client lifetimes, built configurations, and reusable connections apply. |
| "Matching hosts with `contains("example.com")` is safe enough." | Easily matches wrong domains; exact policies plus DNS/network controls are needed. |

## 13. Java 11+ implementation checklist

1. **Choose a strategy:** use the default selector if the environment is trusted; use `ProxySelector.of(proxyAddress)` for a single fixed HTTP proxy; use a custom selector when URI-based routing is needed.
2. **If direct connection is strictly required:** configure `.proxy(HttpClient.Builder.NO_PROXY)`; do not infer from `client.proxy().isEmpty()`.
3. **Use the right proxy address:** `InetSocketAddress(host, port)`; do not mix destination host with proxy host, and do not embed credentials in URIs.
4. **Implement custom selectors to contract:** `select(URI)` returns a non-empty list of proxies in priority order; direct uses `Proxy.NO_PROXY`; implement `connectFailed(...)` to record connection errors if needed.
5. **Control routing:** check hostname/scheme/port, bypass internal hosts accurately, define policy for unknown targets and mandatory proxies.
6. **Handle HTTPS independently:** selection does not guarantee CONNECT/TLS/auth; test end-to-end in a controlled environment.
7. **Protect credentials:** manage `Authenticator` and secrets separately; never log passwords, tokens, or sensitive queries.
8. **Distinguish errors:** I/O to proxy, 407 from proxy, 401 from origin, 5xx, timeouts, and TLS errors have different handling paths.
9. **Never automatically fall back to direct against policy:** mandatory proxies must fail closed if no approved route exists.
10. **Reuse clients by lifecycle:** configure `HttpClient` once and reuse across requests; when proxy policy changes, manage lifecycle explicitly.
11. **Test both policy and traffic:** unit-test `select(URI)`, integration-test with loopback proxy/origin, and test auth/TLS separately.
12. **Use only still-applicable knowledge:** standard Java 11 `HttpClient`, `ProxySelector`, `ProxySelector.of`, `HttpClient.Builder.NO_PROXY`, and official APIs remain supported in modern JDKs.

### Official documentation

- [Oracle Java SE 11 — `HttpClient.Builder.proxy(ProxySelector)` and `NO_PROXY`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Oracle Java SE 11 — `HttpClient.proxy()` and default client proxy](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Oracle Java SE 11 — `ProxySelector`, `of`, `getDefault`, `select`, and `connectFailed`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/ProxySelector.html)
- [Oracle Java SE 11 — `Proxy`, `Proxy.Type`, and `Proxy.NO_PROXY`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/Proxy.html)
- [Oracle Java SE 25 — `HttpClient.Builder`: proxy API still present](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Oracle Java SE 25 — `ProxySelector`: current contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/ProxySelector.html)
- [Oracle Java SE 11 — Java networking system properties](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/doc-files/net-properties.html)
