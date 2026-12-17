# HTTP Proxies, HTTPS Tunneling, and ProxySelector

A Java application calls `https://api.partner.example/v1/orders` from a corporate network. Egress policy mandates all Internet traffic route through `proxy.corp.example:3128`, whereas `*.svc.cluster.local` must go directly inside the cluster. The GET request succeeds in development, yet in production hits `407 Proxy Authentication Required`, `SSLHandshakeException`, `502 Bad Gateway`, or a timeout while opening the tunnel. Some try "quick fixes" like disabling certificate verification, dropping the proxy, or sending `Proxy-Authorization` to every host—all three introduce security vulnerabilities.

This lesson clarifies **HTTP forward proxies**, **HTTPS via HTTP CONNECT tunnels**, **proxies using TLS to the proxy itself**, and how Java selects routes with **`java.net.ProxySelector`**. From there, you will be able to configure JDK `HttpClient`, Spring `RestClient`/`WebClient`, OkHttp, and Apache HttpClient 5 across proper connection, authentication, truststore, timeout, retry, and resource boundaries.

This lesson belongs to the **TLS and Proxies** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable HTTP clients from URIs, headers, methods, responses, and authentication to timeouts, retries, connection pooling, observability, and testing anomalous network conditions. Examples prefer **Java 17** and use synthetic hosts/credentials. For proxy options, authentication, TLS-to-proxy, and request factories, **verify APIs and behavior against your exact transport version**; never assume every library supports the same proxy modes automatically.

## 1. Four Things Commonly Lumped Together as "Proxy"

| Component | Role | Key distinction |
| --- | --- | --- |
| **Forward HTTP proxy** | Client intentionally sends requests through a client/company-configured intermediary | Client knows the proxy and may authenticate to it |
| **Reverse proxy / API gateway** | Sits in front of the API server, acting as the origin endpoint | Client is usually unaware of backends behind the reverse proxy |
| **HTTP CONNECT tunnel** | Asks the forward proxy to open a TCP connection to `host:port` and relay bytes bidirectionally | Typically carries **HTTPS** through an HTTP proxy |
| **HTTPS proxy** | The **client → proxy** link itself is protected by TLS before sending proxy commands | Distinct from an HTTPS origin reached over a plain HTTP CONNECT proxy |

Saying "calling HTTPS through a proxy" often means **HTTPS to the origin over an HTTP proxy**—it does **not mean** the client → proxy link is encrypted. Conversely, "HTTPS proxy" refers to a proxy endpoint to which the client establishes TLS; inside that session, it can still open a CONNECT tunnel to an HTTPS origin.

### 1.1. Diagram of Three Paths

```mermaid
flowchart LR
    subgraph A["A. HTTP via forward proxy"]
        C1["HTTP client"] -->|"TCP, HTTP absolute-form"| P1["HTTP proxy"]
        P1 -->|"HTTP to origin"| O1["HTTP origin :80"]
    end
    subgraph B["B. HTTPS via HTTP CONNECT"]
        C2["HTTPS client"] -->|"TCP + CONNECT"| P2["HTTP proxy"]
        P2 -->|"TCP tunnel"| O2["HTTPS origin :443"]
        C2 -. "End-to-end TLS inside tunnel" .-> O2
    end
    subgraph C["C. HTTPS proxy then CONNECT"]
        C3["HTTPS client"] -->|"TLS to proxy + CONNECT"| P3["HTTPS proxy"]
        P3 -->|"TCP tunnel"| O3["HTTPS origin :443"]
        C3 -. "Separate TLS to origin" .-> O3
    end
```

Path C applies only when the **client transport genuinely supports TLS to the proxy**; `Proxy.Type.HTTP` in Java **does not express** an HTTPS-proxy URL and does not imply TLS between client and proxy.

### 1.2. Security View Hop by Hop

| Path | Client → proxy hop | Proxy → origin hop | Can the proxy see request contents? |
| --- | --- | --- | --- |
| HTTP via HTTP proxy | Plaintext HTTP | Plaintext HTTP | Can read method, URI, headers, body |
| HTTPS origin via HTTP CONNECT | Plaintext CONNECT, then TLS bytes | TLS bytes to origin | Sees CONNECT `host:port` and metadata; **cannot** see HTTPS payload unless TLS is intercepted |
| HTTPS origin via HTTPS proxy + CONNECT | TLS to proxy; TLS to origin inside tunnel | TLS bytes to origin | Sees tunnel setup inside proxy TLS; cannot decrypt standard origin TLS |
| HTTPS under proxy inspection/MITM | Typically CONNECT plus TLS sessions terminated/re-originated by proxy | Separate TLS from proxy to origin | **Can inspect** decrypted HTTPS contents |

Never conclude end-to-end TLS is intact merely because the port is `443`. When an enterprise installs an interception CA, the client may trust proxy-minted certificates on behalf of the origin; that creates a **different trust boundary** requiring dedicated policy and auditing.

## 2. HTTP Over Forward Proxy: Absolute-Form Request-Target

When an HTTP client calls `http://api.partner.example/v1/orders?limit=10` via an HTTP proxy, the request sent to the proxy usually uses **absolute-form** rather than a relative path:

```http
GET http://api.partner.example/v1/orders?limit=10 HTTP/1.1
Host: api.partner.example
Accept: application/json
```

The proxy uses the URI's authority to know where to forward; when talking directly to the origin, the request typically looks like:

```http
GET /v1/orders?limit=10 HTTP/1.1
Host: api.partner.example
Accept: application/json
```

**Absolute-form is not a URL redirect.** It is the HTTP/1.1 representation of the request-target on the client → HTTP proxy hop. Do not manually force absolute-form inside `HttpRequest.Builder`; let the HTTP transport emit it when configured with a proxy.

### 2.1. Why Not Send Sensitive Data Over Plain HTTP?

Over unencrypted HTTP, proxies and network observers can read or modify traffic. If a request carries Bearer tokens, API keys, session cookies, or PII, **prefer HTTPS to the origin** and protect the link to the proxy per policy. Never use `http://` for sensitive production APIs just to "make proxy testing easier."

### 2.2. Which Headers Belong to Origin vs. Proxy?

| Header | Sent to whom | Meaning |
| --- | --- | --- |
| `Authorization: Bearer ...` | **Origin/resource server** | API access via OAuth/Bearer |
| `Proxy-Authorization: ...` | **Proxy** | Authentication with intermediary |
| `WWW-Authenticate` | Origin sends when origin auth is needed | Accompanies `401` responses |
| `Proxy-Authenticate` | Proxy sends when proxy auth is needed | Accompanies `407` responses |
| `Host` / `:authority` | Identifies the HTTP request's origin | Never confuse with proxy hostname |

Never reuse `Authorization` as a proxy auth header, and never put `Proxy-Authorization` in a default-header interceptor sent to every origin. Configure proxy credentials in the **transport's proxy authenticator** so they cannot leak upstream or across redirects.

## 3. HTTPS Over HTTP Proxy: CONNECT and TLS Handshake

For `https://api.partner.example/v1/orders`, a standard client does not send a plaintext HTTP `GET` to the proxy. It requests a tunnel:

```http
CONNECT api.partner.example:443 HTTP/1.1
Host: api.partner.example:443
Proxy-Authorization: <proxy-credential-if-needed>
```

The proxy responds:

```http
HTTP/1.1 200 Connection Established
```

Then the client performs the **TLS handshake with the HTTPS origin through the tunnel** before sending the HTTP request inside the TLS session:

```text
Client                      HTTP proxy                   HTTPS origin
  |----- TCP to proxy --------->|                              |
  |----- CONNECT host:443 ----->|                              |
  |<---- 200 Established -------|------ TCP to host:443 ------>|
  |============= TLS handshake to origin through tunnel =======>|
  |============= encrypted GET /v1/orders =====================>|
  |<============ encrypted HTTP response ======================|
```

### 3.1. CONNECT Means the Proxy Accepted the Target, Not That HTTPS Succeeded

`HTTP/1.1 200 Connection Established` from the proxy confirms only that **the tunnel was established per proxy protocol**. Subsequent failures can still occur at:

1. Proxy → origin TCP connection.
2. TLS handshake, SNI, ALPN, or TLS policy.
3. Untrusted origin certificate / hostname mismatch.
4. Origin requiring mTLS client certificate that the client lacks.
5. Response timeout or body streaming error after TLS finishes.

Thus "CONNECT 200" **does not mean** the app received HTTP `200` from the origin API. Those two `200` codes belong to different protocol layers.

### 3.2. What Can the Proxy See?

In a standard CONNECT tunnel with end-to-end TLS, the proxy normally sees the `CONNECT` authority, proxy/origin IPs, traffic timing, and byte sizes; certain TLS handshake details may be visible depending on protocol and privacy extensions. **It cannot decrypt the JSON, Bearer token, or path inside the HTTPS request** unless it terminates origin TLS.

If a proxy performs TLS interception using a client-trusted CA, it can inspect and modify HTTPS traffic; that must be a controlled security decision, never a side effect of importing an unfamiliar cert into the JVM truststore.

### 3.3. Can HTTP/2 Run Through CONNECT?

Once the tunnel is open, client ↔ origin TLS can negotiate **ALPN `h2`** and speak HTTP/2 inside, if supported by the JDK/client, origin, and proxy. An HTTP/1.1 proxy does not need to parse encrypted HTTP/2 bytes inside the tunnel. Still, a proxy may reject `CONNECT`, kill idle tunnels, block non-standard ports, or time out long streams; behavior must be tested.

Never assume every proxy supports **HTTP/2 `CONNECT`** on the client → proxy hop. That is a different mechanism from classic HTTP/1.1 `CONNECT`.

## 4. HTTPS Proxy Is Not HTTPS Tunneling

Some environments provide a proxy endpoint like `https://proxy.corp.example:8443`: the client must establish **TLS to the proxy itself**, verify the proxy's certificate, and then send HTTP requests or `CONNECT` inside that TLS session. For an HTTPS origin via CONNECT, **two independent TLS sessions** then exist:

- **TLS client → proxy:** protects the connection to the proxy and authenticates the proxy server.
- **TLS client → origin inside tunnel:** protects resource API content and authenticates the origin.

Never instantiate `new Proxy(Proxy.Type.HTTP, address)` in the JDK and assume the client supports "HTTPS proxy." Java's `ProxySelector` represents **routes/endpoints** with `Proxy.Type.HTTP`, `SOCKS`, or `DIRECT`; it carries no universal flag telling transports to wrap TLS around the proxy leg. TLS-to-proxy support must be verified for the exact OkHttp/Apache/Reactor/JDK version in use.

### 4.1. When a Corporate Proxy Intercepts SSL for Inspection

When the app receives a certificate whose issuer is a corporate inspection CA instead of the origin's CA, **never call `trustAll` or disable hostname verification**. Adding a corporate CA to trust config alters the **trust model**: the proxy can impersonate origins and read request contents. Deploy only under organizational policy, checking CA constraints, auditing, and risks to sensitive data/mTLS.

Certificate pinning (when used) can conflict with TLS interception; never strip pinning arbitrarily simply because a proxy triggers an error.

## 5. Java ProxySelector: Responsibilities and Lifecycle

`java.net.ProxySelector` is the abstraction choosing proxy candidate lists for a URI. Two core methods:

```java
import java.io.IOException;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.util.List;

public abstract class ProxySelectorSketch extends ProxySelector {
    @Override
    public List<Proxy> select(URI uri) {
        // Return proxy options or Proxy.NO_PROXY.
        throw new UnsupportedOperationException("illustration");
    }

    @Override
    public void connectFailed(
            URI uri, SocketAddress address, IOException error) {
        // Signals a proxy connection failure per contract.
    }
}
```

This is a sketch class, **not** a production selector. Key rules:

- `select(uri)` is called when the HTTP stack decides routing; it returns a list of `java.net.Proxy` (not hostname Strings).
- `Proxy.NO_PROXY` means **go direct**, not "a proxy needing no auth."
- `Proxy.Type.HTTP` is typically used for HTTP forward proxies and CONNECT tunnels for HTTPS origins.
- `Proxy.Type.SOCKS` denotes SOCKS proxies, with client-dependent semantics and support; it is not interchangeable with HTTP proxies.
- `connectFailed(uri, address, error)` is **not** a callback for every `401`/`407`/`503` or TLS failure. Whether a transport invokes it depends on the implementation.
- Returning **multiple proxy candidates** does not guarantee every HTTP client tries them in identical order; test failover behavior and security policy.

### 5.1. Selector Is Not Authorization or SSRF Filtering

`ProxySelector` chooses **which route to take**, not whether a user is authorized to reach a destination. If URIs come from untrusted input, enforce scheme/host/port allowlists, DNS rebinding guards, and internal IP blocking at the adapter/egress policy layer. Specifically:

- `Proxy.NO_PROXY` for internal hosts must reflect explicit policy, never a default fallback when a proxy errors.
- Bypass suffixes need **hostname boundaries**: `host.endsWith(".corp.example")` is safer than `host.endsWith("corp.example")`, which would match `evilcorp.example`.
- Compare hosts case-insensitively and normalize IDN, IPv6, trailing dots, and empty hosts per policy before granting access.
- A proxy may perform its own DNS resolution; internal DNS seen from the client and from the proxy can differ. Never rely on a single local DNS check as complete SSRF protection.

## 6. JDK HttpClient: Configuring a Fixed HTTP Proxy

In Java 17, `java.net.http.HttpClient.Builder.proxy(ProxySelector)` configures proxy selection for that client. Basic example:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

ProxySelector selector = ProxySelector.of(
    InetSocketAddress.createUnresolved(
        "proxy.corp.example", 3128));

HttpClient http = HttpClient.newBuilder()
    .proxy(selector)
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/orders"))
    .timeout(Duration.ofSeconds(7))
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> response = http.send(
    request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IllegalStateException(
        "Partner HTTP " + response.statusCode());
}
```

This runs in a method declaring `throws IOException, InterruptedException` or proper exception handling. `ProxySelector.of(...)` creates a fixed-proxy selector suitable when every call goes through the same proxy **with no bypass needed**. For `https://...` URIs, the transport typically performs `CONNECT` over an HTTP proxy. Never generate `CONNECT` manually via `HttpRequest.newBuilder`.

**Avoid:** creating `HttpClient.newBuilder().proxy(...)` inside a per-request loop, mutating the JVM default proxy inside callbacks, or setting `System.setProperty("https.proxyHost",...)` after multiple clients have started. Build the HTTP client once per configuration/partner and reuse it so pools and transports maintain a stable lifecycle.

### 6.1. Timeouts When Proxying

`connectTimeout` bounds connection setup per the HTTP client's semantics; do not assume it **always** covers `CONNECT`, TLS handshake, pool acquisition, header reads, and body reads. `HttpRequest.timeout` sets a per-request cap, while systems still need an overall business deadline across retries/fan-out.

If a proxy accepts TCP fast yet stalls responding to `CONNECT`, looking only at `connectTimeout=3s` does not guarantee the request exits in 3 seconds. Test stalled `CONNECT` with a proxy stub and enforce finite request deadlines.

## 7. Custom ProxySelector: Proxy External Traffic, Go Direct Internally

Suppose policy states: all Internet HTTP/HTTPS traffic uses `proxy.corp.example:3128`, whereas `localhost`, `127.0.0.1`, and subdomains of `svc.cluster.local` go direct.

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class PartnerProxySelector extends ProxySelector {
    private final SocketAddress proxyAddress =
        InetSocketAddress.createUnresolved(
            "proxy.corp.example", 3128);

    @Override
    public List<Proxy> select(URI uri) {
        Objects.requireNonNull(uri, "uri");
        String scheme = uri.getScheme();
        String host = uri.getHost();
        if (scheme == null || host == null) {
            throw new IllegalArgumentException(
                "Absolute URI with host required");
        }

        if (!scheme.equalsIgnoreCase("http")
                && !"https".equalsIgnoreCase(scheme)) {
            throw new IllegalArgumentException(
                "Only http and https are supported");
        }

        String normalized = host.toLowerCase(Locale.ROOT);
        boolean direct = normalized.equals("localhost")
            || normalized.equals("127.0.0.1")
            || normalized.endsWith(".svc.cluster.local");

        if (direct) {
            return List.of(Proxy.NO_PROXY);
        }
        return List.of(
            new Proxy(Proxy.Type.HTTP, proxyAddress));
    }

    @Override
    public void connectFailed(
            URI uri, SocketAddress address, IOException error) {
        // Record metric only with allowlisted host/route template.
        // NEVER switch to DIRECT automatically when proxy fails.
    }
}
```

Usage:

```java
HttpClient client = HttpClient.newBuilder()
    .proxy(new PartnerProxySelector())
    .followRedirects(HttpClient.Redirect.NEVER)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
```

Imports for using `client` include `java.net.http.HttpClient` and `java.time.Duration`; this code lives in configuration/bean setup. Ports, hosts, and suffixes are examples only. If the organization **forbids DIRECT traffic to the Internet**, the selector must never return `Proxy.NO_PROXY` as a fallback when the proxy fails.

### 7.1. Why Not Use `contains("internal")` or Arbitrary Suffixes?

Example:

| Host | `host.endsWith(".svc.cluster.local")` | Bypassed? |
| --- | --- | --- |
| `orders.svc.cluster.local` | True | Yes |
| `svc.cluster.local` | False | No, unless that exact apex is added |
| `evilorders.svc.cluster.local.attacker.example` | False | No |
| `orders.svc.cluster.local.` | False | No unless trailing dot is normalized |
| `127.0.0.1` | Not a suffix; exact match | Yes |
| `127.0.0.2` | Not an exact match | No, even though it is IPv4 loopback |
| `[::1]` | Verify IPv6 normalization behavior | Never allow by assumption |

In production, bypass policies often cover IPv4/IPv6 CIDR ranges, short hostnames, FQDNs, and cloud private endpoints. A string-based `ProxySelector` **does not implement safe CIDR filtering on its own**; combine egress allowlists, DNS policies, and targeted tests. Never rely on proxy bypass alone to block metadata endpoints or internal systems.

### 7.2. Should You Return Proxy Followed by DIRECT as a Fallback?

```java
// ANTI-PATTERN if policy requires all egress through proxy:
return List.of(
    new Proxy(Proxy.Type.HTTP, proxyAddress),
    Proxy.NO_PROXY);
```

If the client tries the second candidate when the first proxy fails, requests can **go straight out to the Internet**, bypassing firewalls/auditing/DLP and sending credentials over an unapproved path. Exact failover behavior depends on the transport, yet simply placing `DIRECT` in the candidate list weakens policy. When egress proxying is mandatory, **fail closed** or fail over to a managed backup proxy.

## 8. JVM ProxySelector: System Properties and Environment Variables

Some apps do not attach an explicit selector and use the default instead:

```java
ProxySelector systemSelector = ProxySelector.getDefault();
HttpClient client = HttpClient.newBuilder()
    .proxy(systemSelector)
    .build();
```

This is illustrative only; the default selector can be altered via `ProxySelector.setDefault(...)`, JVM flags, or OS policy. **Do not** assume it reads `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY` environment variables like cURL or Python. Behavior varies across JVMs, platforms, libraries, and app startup.

### 8.1. Common JVM Properties

```text
-Dhttp.proxyHost=proxy.corp.example
-Dhttp.proxyPort=3128
-Dhttps.proxyHost=proxy.corp.example
-Dhttps.proxyPort=3128
-Dhttp.nonProxyHosts=localhost|127.*|*.svc.cluster.local
```

In classic JDK networking, `http.nonProxyHosts` is typically used for HTTPS too; do not assume `https.nonProxyHosts` is honored by every Java stack. The `|` character must be **quoted/escaped properly in shells**; the block above lists properties individually, not a copy-pasteable shell command.

With `-Djava.net.useSystemProxies=true`, the JVM may consult OS proxy settings on supported platforms/implementations; such options normally must be set before networking initializes. **PAC/WPAD support is not guaranteed** merely because the app uses `ProxySelector`; a PAC-aware selector may be required.

### 8.2. Why Explicit Configuration Is Better

- Allows **pinning a route** per partner without relying on uncontrolled environment variables.
- Simplifies testing proxy/bypass behavior and prevents cross-tenant route shifts.
- Eliminates `System.setProperty` or `ProxySelector.setDefault` calls per HTTP request.
- Cleanly separates mandatory-proxy from direct-only endpoints.
- Makes credentials, certificates, and timeouts easy to audit per network boundary.

In containers/Kubernetes, inspect what the **JVM actually receives**; injecting `HTTPS_PROXY` in deployment manifests does not guarantee JDK `HttpClient` uses it without an explicit code/property bridge.

## 9. Proxy Authentication: 407 Is Not 401

A proxy requiring credentials can return:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-egress"
```

Conversely, a resource origin rejecting a Bearer token can return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

Never treat `407` as an expired partner access token. Refreshing an OAuth token when a proxy returns `407` does not fix missing **proxy credentials** and can trigger an unrelated refresh storm.

### 9.1. Scoping JDK HttpClient Authenticator Strictly to the Proxy

```java
import java.net.Authenticator;
import java.net.InetSocketAddress;
import java.net.PasswordAuthentication;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

String proxyHost = "proxy.corp.example";
int proxyPort = 3128;
String proxyUser = proxySecretProvider.username();
char[] proxyPassword = proxySecretProvider.passwordCopy();

Authenticator proxyOnly = new Authenticator() {
    @Override
    protected PasswordAuthentication getPasswordAuthentication() {
        if (getRequestorType() != RequestorType.PROXY) {
            return null;
        }
        if (!proxyHost.equalsIgnoreCase(getRequestingHost())
                || getRequestingPort() != proxyPort) {
            return null;
        }
        return new PasswordAuthentication(
            proxyUser, proxyPassword);
    }
};

HttpClient client = HttpClient.newBuilder()
    .proxy(ProxySelector.of(
        InetSocketAddress.createUnresolved(
            proxyHost, proxyPort)))
    .authenticator(proxyOnly)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
```

`proxySecretProvider` is an application-defined secret-retrieval abstraction, not a built-in JDK API. Place this code in configuration/bean setup and **never log** `proxyUser`, passwords, or `Proxy-Authorization`. Manage the lifecycle of the `char[]` secret via the app's secret manager rather than storing it in a global constant.

**Important limitations:**

1. `Authenticator` is invoked when the transport executes a supported auth mechanism; it does not guarantee every proxy challenge/scheme works automatically.
2. Many JDKs **disable Basic authentication during HTTPS `CONNECT` tunneling** by default via `jdk.http.auth.tunneling.disabledSchemes` (or version equivalents). When hitting `407` on `CONNECT`, check policy, supported proxy auth schemes, and JDK defaults first; **never blindly recommend disabling protections** or pushing Basic credentials over unprotected links.
3. Basic credentials sent to an **unencrypted HTTP proxy** can be observed on the client → proxy link; evaluate network trust/HTTPS proxy and corporate security rules.
4. Proxy auth must be scoped strictly to the **proxy host and port**; never answer arbitrary challenges or origins with proxy secrets.
5. SPNEGO/Negotiate, mTLS, or enterprise schemes may be required; Basic does not represent all deployments.

### 9.2. Never Manually Attach Proxy-Authorization to Origin Requests

```java
// ANTI-PATTERN: mixing proxy credentials into application data requests.
HttpRequest request = HttpRequest.newBuilder(originUri)
    .header("Proxy-Authorization", "Basic <redacted>")
    .GET()
    .build();
```

The JDK may even restrict this header in certain contexts, and adding it manually blurs direct calls, proxy routes, `CONNECT`, and redirects. Use the transport's proxy authentication facility; if custom behavior is unavoidable, write protocol-level integration tests proving **credentials go solely to the proxy**.

## 10. Spring RestClient and Apache HttpClient 5: Transport-Level Proxying

Spring `RestClient` is a blocking facade: calling `RestClient.builder().baseUrl(...).build()` does not guarantee the client has the right proxy or TLS configuration. Proxy routing is handled by the **`ClientHttpRequestFactory`/underlying HTTP client**. With Apache HttpClient 5, configure an HTTP proxy and shared pool as follows:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.impl.routing.DefaultProxyRoutePlanner;
import org.apache.hc.core5.http.HttpHost;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerProxyRestConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheClient() {
        PoolingHttpClientConnectionManager pool =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .build();

        HttpHost proxy = new HttpHost(
            "http", "proxy.corp.example", 3128);

        return HttpClients.custom()
            .setConnectionManager(pool)
            .setRoutePlanner(
                new DefaultProxyRoutePlanner(proxy))
            .build();
    }

    @Bean("partnerRestClient")
    RestClient partnerRestClient(
            RestClient.Builder builder,
            CloseableHttpClient partnerApacheClient) {
        return builder
            .baseUrl("https://api.partner.example")
            .requestFactory(
                new HttpComponentsClientHttpRequestFactory(
                    partnerApacheClient))
            .build();
    }
}
```

**What this demonstrates:** a single `CloseableHttpClient` and connection manager managed as beans and closed on application shutdown. Apache's route planner picks the proxy; for HTTPS destinations, the transport opens a `CONNECT` tunnel. Spring `RestClient` calls the API normally; there is **no need** to issue `CONNECT` in application code.

**What is still missing for production:** connect/response/connection-acquisition timeouts, proxy credentials, TLS/mTLS, bypass policies, retry strategies, pool eviction, Observation/metrics, and overall deadlines. `DefaultProxyRoutePlanner` enforces a fixed proxy and **does not apply the hostname bypasses from section 7**. If bypass is needed, use a selector-based or tested custom route planner rather than calling `Proxy.NO_PROXY` ad-hoc in service code.

### 10.1. Apache HC5 with SystemDefaultRoutePlanner

In compatible HC5 setups, you can pass a `ProxySelector` to the route planner:

```java
import org.apache.hc.client5.http.impl.routing.SystemDefaultRoutePlanner;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient client = HttpClients.custom()
    .setRoutePlanner(
        new SystemDefaultRoutePlanner(
            new PartnerProxySelector()))
    .build();
```

`CloseableHttpClient` and `PartnerProxySelector` come from earlier examples; this illustrates **delegating route selection to a selector**. Verify the route planner class and API in your project's exact HC5 version. Despite its name, `SystemDefaultRoutePlanner` accepts an explicit selector where supported, avoiding changes to the global JVM proxy selector.

### 10.2. Do Not Confuse Proxy Responses with Origin Responses

When a proxy fails to open a tunnel, the library may throw an exception during route establishment rather than returning a `ResponseEntity` with origin `502`. When an HTTP forward proxy generates a `502`, the app may see an HTTP status whose source is the proxy rather than the business API; use proxy logs/tracing/contracts to distinguish them rather than relying on status alone.

**Never blindly retry `502`/`504` or exceptions on `POST`:** if the tunnel opened and the request reached the origin before the connection dropped, the server-side outcome may be unknown.

## 11. Reusing JDK HttpClient as the Transport for RestClient

If the application already has a `java.net.http.HttpClient` with validated selectors, trust config, and timeouts, Spring Framework 6.1+ provides `JdkClientHttpRequestFactory` to plug it into `RestClient`:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkTransport = HttpClient.newBuilder()
    .proxy(ProxySelector.of(
        InetSocketAddress.createUnresolved(
            "proxy.corp.example", 3128)))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

RestClient rest = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .requestFactory(
        new JdkClientHttpRequestFactory(jdkTransport))
    .build();

String body = rest.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .body(String.class);
```

`RestClient` remains a **blocking facade** here; `JdkClientHttpRequestFactory` uses the supplied JDK transport and proxy policy. Do not assume HTTP calls become non-blocking merely because the underlying JDK client exposes `sendAsync`.

When Spring Boot auto-configures a builder, prefer injecting Boot's `RestClient.Builder` bean to retain Observation/interceptors/defaults instead of mixing hand-built factories with another bean and assuming all calls share the same proxy. Integration tests should verify requests travel the expected route.

## 12. OkHttp: ProxySelector or Fixed HTTP Proxy

OkHttp supports both explicit HTTP proxies and `java.net.ProxySelector`; initialize one client **once** and share its connection pool and dispatcher. Fixed-proxy example:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

Proxy proxy = new Proxy(
    Proxy.Type.HTTP,
    InetSocketAddress.createUnresolved(
        "proxy.corp.example", 3128));

OkHttpClient http = new OkHttpClient.Builder()
    .proxy(proxy)
    .connectTimeout(3, TimeUnit.SECONDS)
    .readTimeout(5, TimeUnit.SECONDS)
    .callTimeout(8, TimeUnit.SECONDS)
    .build();

Request request = new Request.Builder()
    .url("https://api.partner.example/v1/orders")
    .get()
    .build();

try (Response response = http.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
            "Unexpected HTTP " + response.code());
    }
    String json = response.body() == null
        ? "" : response.body().string();
    processJson(json);
}
```

`processJson` is a business method, and this snippet sits inside a method declaring/handling `IOException`. For HTTPS destinations, OkHttp handles tunneling over the HTTP proxy per transport capabilities.

For URI-based bypass policies:

```java
OkHttpClient http = new OkHttpClient.Builder()
    .proxySelector(new PartnerProxySelector())
    .build();
```

Never configure **both** `proxy(proxy)` and `proxySelector(selector)` assuming the selector will be consulted on every request; an explicit proxy takes precedence and bypasses the selector. Pick **one** route-policy owner and test the real configuration.

### 12.1. OkHttp Proxy Authenticator

`OkHttpClient.Builder.proxyAuthenticator(...)` handles challenges from the proxy separately from the origin's `authenticator(...)`. For Basic proxy auth, the app can produce credentials on proxy challenges, provided:

- It applies only to allowlisted proxies permitted to use Basic.
- Raw usernames/passwords never enter logs/traces.
- Retries stop after a bound when the proxy keeps returning `407`, preventing infinite auth loops.
- You recognize Basic over a plain HTTP proxy is unprotected on client → proxy.
- Tests verify `Proxy-Authorization` reaches only the proxy, never the origin.

On `407` for `CONNECT`, some proxies expect preemptive auth or distinct challenge flows; behavior varies by HTTP library and policy. Never write an interceptor blindly injecting `Proxy-Authorization` into every request as a generic workaround.

### 12.2. Pooling, CONNECT, and Timeouts

`OkHttpClient` maintains a connection pool; for HTTPS through a proxy, connections/tunnels are managed per route, TLS config, and destination. `ConnectionPool(maxIdleConnections, keepAliveDuration, ...)` caps **idle connections**, not maximum concurrent active HTTP calls. When a proxy is slow or failing, raising idle connections will not overcome `407` or TLS trust errors.

`callTimeout` bounds total call duration per OkHttp semantics, spanning connection/read steps and internal retries/redirects if any. For multi-call business SLAs, still enforce an **overall operation deadline** and external retry controls.

## 13. Reactor Netty and Spring WebClient: Proxy Config on the Connector

`WebClient` exposes only the reactive API. Proxies must be configured on the HTTP connector/transport, such as Reactor Netty `HttpClient`.

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import reactor.netty.transport.ProxyProvider;

ConnectionProvider pool = ConnectionProvider.builder(
        "partner-proxy-http")
    .maxConnections(80)
    .pendingAcquireMaxCount(160)
    .pendingAcquireTimeout(Duration.ofSeconds(2))
    .build();

HttpClient transport = HttpClient.create(pool)
    .proxy(proxy -> proxy
        .type(ProxyProvider.Proxy.HTTP)
        .host("proxy.corp.example")
        .port(3128)
        .nonProxyHosts(
            "localhost|127\\.0\\.0\\.1|.*\\.svc\\.cluster\\.local")
        .connectTimeoutMillis(3000))
    .responseTimeout(Duration.ofSeconds(5));

WebClient web = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .clientConnector(new ReactorClientHttpConnector(transport))
    .build();

Mono<String> result = web.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .bodyToMono(String.class);
```

This snippet lives in configuration with `import reactor.core.publisher.Mono;`. Check `nonProxyHosts` naming and regex syntax against your **Reactor Netty version**; the `|` separators inside this Java string are regex alternation branches, not the JVM `http.nonProxyHosts` syntax. Never paste `*.svc.cluster.local` from a Java system property here assuming identical semantics.

### 13.1. Configure Once, Dispose Once

`ConnectionProvider` here is a long-lived resource; register it as a bean with a destroy hook or a single clear owner. Never call `ConnectionProvider.builder(...).build()` per request or inside `retryWhen` callbacks; doing so leaks pools, defeats connection reuse, and complicates shutdown.

On application shutdown, wait for or cancel active resource calls per policy, then dispose only providers **owned by the application**. Never dispose global Reactor Netty resources from one HTTP adapter while other WebClients still rely on them.

### 13.2. Proxies Do Not Replace Backpressure

A proxied `WebClient` can still launch thousands of concurrent requests. Proxy connections, `CONNECT` tunnels, HTTP/2 streams to origins, pending pool acquisitions, and upstream quotas all have limits. Apply concurrency limits/bulkheads, timeouts, and retry budgets; **never** try to solve proxy overload by spawning a fresh `WebClient` or connection provider per request.

### 13.3. SOCKS Proxies Differ from HTTP CONNECT

Reactor Netty, OkHttp, and some other transports support SOCKS proxies depending on version/config. SOCKS uses a different handshake and routing protocol—not HTTP `CONNECT` or `407 Proxy Authentication Required`. Verify DNS resolution (remote vs. local), proxy auth, origin TLS, and allowlists for the SOCKS client specifically. Never switch `ProxyProvider.Proxy.HTTP` to SOCKS while keeping `CONNECT 407` diagnostics.

## 14. TLS, Truststore, SNI, and mTLS Along a Proxied Path

For an HTTPS origin through HTTP `CONNECT`, separate the layers:

```mermaid
flowchart TD
    A["Client wants https://api.partner.example"] --> B["TCP to HTTP proxy"]
    B --> C["CONNECT api.partner.example:443"]
    C --> D{"Proxy accepts?"}
    D -->|407/403/502/timeout| E["Proxy/tunnel error, no HTTPS response yet"]
    D -->|200 Established| F["TLS handshake to origin through tunnel"]
    F --> G{"Certificate/hostname/<br/>mTLS/ALPN valid?"}
    G -->|No| H["TLS failure, DO NOT disable verification"]
    G -->|Yes| I["Encrypted HTTPS request to origin"]
    I --> J["HTTP status + body"]
```

### 14.1. Three Hostnames That Can Differ

| Name | When used | What to verify |
| --- | --- | --- |
| **Proxy hostname** `proxy.corp.example` | TCP/TLS to proxy, proxy auth scope | DNS/proxy IP, proxy cert if HTTPS proxy |
| **CONNECT target authority** `api.partner.example:443` | Proxy decides whether to open tunnel | Host/port egress policy; never from untrusted input |
| **TLS origin hostname/SNI** `api.partner.example` | TLS handshake and origin cert verification | SAN/hostname match, trust chain, mTLS if needed |

With a non-TLS HTTP proxy on client → proxy, origin certificate verification still occurs **after `CONNECT`**. On `SSLHandshakeException`, determine whether TLS failed at **proxy TLS** or **origin TLS**, as each requires fixing a different truststore.

### 14.2. Truststores Are Not Where You Silence Errors

Errors to distinguish:

- `PKIX path building failed`: trust chain failed against the active truststore; may be missing origin CA, corporate interception CA, or incomplete server chain.
- `No subject alternative DNS name matching ...`: certificate hostname mismatches origin; never disable hostname verification.
- `certificate_expired`: expired certificate or clock skew; never retry HTTP blindly.
- `handshake_failure`: may stem from TLS protocols/ciphers, SNI, mTLS, proxy inspection, or other config errors.
- `unknown_ca`/`bad_certificate` on server: can involve the client certificate in mTLS; check key material, chain, and permissions.

**Never use a `TrustManager` that accepts all certificates** or a `HostnameVerifier` returning `true` merely because traffic passes through a proxy. Such shortcuts allow unauthorized proxies or attackers to spoof the API, capture Bearer tokens, or tamper with payloads.

### 14.3. mTLS Through CONNECT

When a partner mandates mTLS, the client must supply its client certificate and private-key proof **in the TLS handshake to the origin**. A standard HTTP CONNECT proxy relays bytes and never needs the client's private key. If a corporate proxy performs **TLS interception**, end-to-end mTLS may be incompatible: the proxy terminates TLS and cannot impersonate the origin's client certificate without explicit authorization.

The fix is an approved trust/egress policy (such as bypassing TLS inspection for mTLS partners), never handing private keys to the proxy or disabling validation without security review.

### 14.4. Redirects Can Break Security Boundaries

If an API returns `302 Location: https://other.example/...`, an HTTP client with redirects enabled can jump to a different origin. Never forward Bearer tokens, cookies, proxy credentials, or client cert contexts to unauthorized origins. Verify:

- Host/scheme/port on redirects, especially HTTPS → HTTP (downgrade).
- Authorization propagation across origin changes.
- Whether bypass/`ProxySelector` re-evaluates the route for the new URI.
- Whether redirecting a `POST` alters method/body and remains replay-safe.

For sensitive server-to-server integrations, defaulting to `HttpClient.Redirect.NEVER` and handling redirects via an allowlist is a safe baseline.

## 15. Phased Timeouts, Retries, and Deadlines Through a Proxy

A proxied request adds a network hop and potentially an extra handshake:

```text
Queue/Executor
  -> acquire connection/pool slot
  -> DNS + TCP connect to proxy
  -> [TLS to proxy if using HTTPS proxy]
  -> CONNECT authority (for HTTPS origin)
  -> proxy TCP to origin
  -> TLS to origin
  -> send request, wait for response headers
  -> read/decode response body
  -> close response / return connection to pool
```

Not every HTTP library exposes independent timers for every step. Still, configuration and observability should distinguish:

| Timeout | Target | Key caveat |
| --- | --- | --- |
| Executor/queue wait | Work waiting for a worker | Does not stop I/O once a worker starts |
| Pool acquire | Waiting for a connection/stream slot | Proxy pools and per-route caps can stall here |
| TCP connect | Client → proxy | Does not necessarily bound waiting for `CONNECT` response |
| Proxy handshake/CONNECT | Proxy returns `200`/`407`/`502` | Needs a finite request/handshake timeout |
| TLS handshake | TLS to proxy and/or origin | Never drop verification to "reduce timeout" |
| Response/read | Waiting for headers/body | Proxies can idle-close or abort streams |
| Total request/call | Single network call as defined by the library | Can differ from overall business deadline |
| Overall deadline | Entire logical operation across retries/backoff/fan-out | Stop issuing new attempts once expired |

### 15.1. Do Not Retry Every CONNECT Failure

A `CONNECT` failure occurring before HTTPS application bytes are sent may be safe to retry **if error classification confirms it**; however, many exceptions do not prove whether bytes went through the tunnel. Once TLS succeeds and a request is dispatched, a socket reset leaves an **unknown remote outcome**.

| Case | Retryable? | Conditions |
| --- | --- | --- |
| Transient proxy TCP connect failure | Possibly | Retry budget, backup proxy, deadline, no unauthorized DIRECT fallback |
| Proxy returns `407` | Do not retry blindly | Fix/select proxy auth matching challenge |
| Proxy returns `403` from egress policy | No | Request proper policy/allowlist |
| Proxy returns `502`/`504` during tunnel setup | Conditionally | Determine how far it got, method/replayability |
| Origin TLS cert/hostname wrong | No | Fix trust/certificate/SNI; do not disable TLS |
| `GET` through tunnel reset | Possibly | Safe/replayable request, bounded attempts and deadline |
| Payment `POST` reset after sending body | Not by default | Idempotency key or outcome reconciliation |
| HTTP `429`/`503` with `Retry-After` | Possibly | Honor server hint; distinguish response source |
| Caller cancels request | No | Stop new attempts, clean up transport |

If retries exist in a proxy/service mesh, inside Apache/OkHttp transport, and in Spring/Resilience4j, attempts **multiply**. Designate one application-level retry owner, audit transport recovery, and measure real requests. Never switch a failing proxy to `Proxy.NO_PROXY` just to boost local success rates.

### 15.2. Never Rewrite 407/502 into 401/503 "For Convenience"

`407` demands proxy auth; `401` demands origin auth. Similarly, a proxy-generated `502` reflects an infrastructure hop—it cannot assert the origin returned HTTP `502`. If the HTTP client throws an `IOException` before an origin response arrives, record outcome `failed_transport`/`failed_proxy_tunnel`; **never invent an origin HTTP status**. With Spring, log the redacted cause chain and route metadata.

## 16. Observing a Proxied Path Without Exposing Secrets

Useful telemetry:

| Metric | What does it ask? |
| --- | --- |
| `http_client_requests_total{partner,route,outcome}` | How many logical resource calls occurred? |
| `proxy_connect_attempts_total{proxy,outcome}` | How many tunnel setup attempts ran? |
| `proxy_connect_duration_seconds` | How long did tunnel/`CONNECT` take? |
| `proxy_auth_challenge_total` | Is the proxy frequently returning `407`? |
| `proxy_route_selected_total{route_policy}` | Via proxy, bypass, or backup proxy? |
| `tls_handshake_failures_total{peer,category}` | Origin TLS or proxy TLS failure? |
| `http_pool_leased/pending/idle` | Is the pool/connection saturated? |
| `http_attempts_total` | Are hidden retries or failover multiplying load? |
| `request_deadline_exceeded_total` | Did the logical request miss its SLA? |
| `connection_reuse_ratio` (where measurable) | Are connections/tunnels reused effectively? |

These are **illustrative metric names**, not guaranteed defaults across every client. If a transport does not expose `CONNECT duration` directly, use network tracing, proxy logs, or controlled instrumentation rather than guessing numbers.

### 16.1. Sample Log for an HTTPS Call via CONNECT

```text
partner=orders
method=GET
route=/v1/orders/{id}
target_scheme=https
proxy_policy=mandatory
proxy_name=corp-egress
route_selected=http_proxy
connect_tunnel=attempted
connect_tunnel_result=established
tls_peer=origin
origin_http_status=503
request_outcome=http_error
retry_attempt=1
trace_id=<trace-id>
```

Emit each field only from observed facts. If `CONNECT` gets `407`, **never** log `origin_http_status=407`. Never log `Proxy-Authorization`, `Authorization`, client secrets, Bearer tokens, cookies, raw query strings, or HTTP bodies to debug handshakes. Use route templates and internal proxy aliases rather than URLs with sensitive data.

### 16.2. Signals to Watch During Incidents

- Spiking `407`s right after proxy credential rotation: check proxy auth scope, secret deployment, and client library policy.
- `CONNECT 200` accompanied by rising TLS failures: check origin SNI, trust, certificate chain, mTLS, or TLS inspection.
- A single hostname returning tunnel `403`/`502`: check proxy egress ACL, DNS from the proxy, and port policy.
- `HTTP 503` after TLS succeeds: separate origin/gateway; likely real load/health.
- Growing pool pending alongside tunnel creation latency: inspect connection/route limits, idle reuse, HTTP/2, and proxy capacity.
- Unexpected rise in direct bypasses: selector or `NO_PROXY` parsing may have changed or broken.

In production, **correlating client traces with proxy access logs** beats guessing the phase from an exception message alone.

## 17. Testing an HTTP Forward Proxy with JUnit 5 and MockWebServer

For a non-TLS HTTP origin, `MockWebServer` can act as a **proxy stub**: it receives the request from the Java client and responds directly without forwarding to a real origin. This verifies `ProxySelector` and **absolute-form request-target** without Internet access.

### 17.1. Testing Real HTTP Requests Reaching the Proxy

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkHttpForwardProxyTest {
    @Test
    void sendsAbsoluteFormRequestToHttpProxy() throws Exception {
        MockWebServer proxy = new MockWebServer();
        proxy.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("from-proxy-stub"));
        proxy.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                .proxy(ProxySelector.of(
                    new InetSocketAddress(
                        "127.0.0.1", proxy.getPort())))
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(
                        "http://origin.example.test/v1/items?limit=2"))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertEquals("from-proxy-stub", response.body());

            RecordedRequest recorded = proxy.takeRequest(
                3, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertTrue(recorded.getRequestLine().startsWith(
                "GET http://origin.example.test/v1/items?limit=2 "));
            assertEquals(1, proxy.getRequestCount());
        } finally {
            proxy.shutdown();
        }
    }
}
```

**What this test proves:** the HTTP request reaches the proxy stub, and the request-line uses absolute-form for the target URI. Because the proxy stub replies `200` directly, **it does not prove** the proxy opened a connection to an origin, does not verify HTTPS TLS, and does not model real DLP/firewall logic.

`origin.example.test` is synthetic and **needs no DNS resolution on the test machine** when the HTTP client routes the request to the HTTP proxy properly. If the test hits an origin DNS error before the proxy receives the request, inspect the client/proxy selector or transport behavior rather than editing your machine's hosts file.

### 17.2. Testing Exact Bypass and External Proxying

A `ProxySelector` can also be unit-tested in JUnit without opening sockets. Example using the selector from section 7:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.Proxy;
import java.net.URI;
import org.junit.jupiter.api.Test;

class PartnerProxySelectorTest {
    private final PartnerProxySelector selector =
        new PartnerProxySelector();

    @Test
    void bypassesOnlyExplicitInternalHosts() {
        assertEquals(
            Proxy.NO_PROXY,
            selector.select(
                URI.create("https://orders.svc.cluster.local/api"))
                .get(0));
        assertEquals(
            Proxy.NO_PROXY,
            selector.select(
                URI.create("http://localhost:8080/health"))
                .get(0));

        assertEquals(
            Proxy.Type.HTTP,
            selector.select(
                URI.create("https://api.partner.example/orders"))
                .get(0).type());
        assertEquals(
            Proxy.Type.HTTP,
            selector.select(
                URI.create(
                    "https://svc.cluster.local.attacker.example/"))
                .get(0).type());
    }

    @Test
    void neverAddsDirectAsFallbackForExternalHost() {
        var routes = selector.select(
            URI.create("https://api.partner.example/"));
        assertEquals(1, routes.size());
        assertNotEquals(Proxy.NO_PROXY, routes.get(0));
    }
}
```

This tests **route selection**, not whether the network transport executes tunneling properly. Add network tests with both a proxy stub and a fake direct server counting requests when bypass rules are complex.

### 17.3. Integration Test for Direct and Proxied Traffic in One Client

This example uses a standalone selector strictly for policy testing: `127.0.0.1` goes `DIRECT`; a synthetic external URI routes through the proxy.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class ProxyBypassIntegrationTest {
    @Test
    void routesLocalDirectAndExternalThroughProxy() throws Exception {
        MockWebServer directServer = new MockWebServer();
        MockWebServer proxyServer = new MockWebServer();
        directServer.enqueue(new MockResponse()
            .setResponseCode(200).setBody("DIRECT"));
        proxyServer.enqueue(new MockResponse()
            .setResponseCode(200).setBody("PROXY"));
        directServer.start();
        proxyServer.start();

        try {
            SocketAddress proxyAddress = new InetSocketAddress(
                "127.0.0.1", proxyServer.getPort());
            ProxySelector selector = new ProxySelector() {
                @Override
                public List<Proxy> select(URI uri) {
                    if ("127.0.0.1".equals(uri.getHost())) {
                        return List.of(Proxy.NO_PROXY);
                    }
                    return List.of(
                        new Proxy(Proxy.Type.HTTP, proxyAddress));
                }

                @Override
                public void connectFailed(
                        URI uri, SocketAddress addr,
                        IOException error) {
                    // Test has no DIRECT fallback.
                }
            };

            HttpClient http = HttpClient.newBuilder()
                .proxy(selector)
                .version(HttpClient.Version.HTTP_1_1)
                .build();

            var direct = http.send(
                HttpRequest.newBuilder(
                        URI.create("http://127.0.0.1:"
                            + directServer.getPort() + "/inside"))
                    .GET().build(),
                HttpResponse.BodyHandlers.ofString());
            var proxied = http.send(
                HttpRequest.newBuilder(
                        URI.create(
                            "http://origin.example.test/outside"))
                    .GET().build(),
                HttpResponse.BodyHandlers.ofString());

            assertEquals("DIRECT", direct.body());
            assertEquals("PROXY", proxied.body());
            assertEquals(1, directServer.getRequestCount());
            assertEquals(1, proxyServer.getRequestCount());
        } finally {
            directServer.shutdown();
            proxyServer.shutdown();
        }
    }
}
```

This proves **the same JDK `HttpClient`** can route `DIRECT` or proxied per URI without creating a new client per call. It does not prove proxy failover, SOCKS behavior, or HTTPS trust.

## 18. Testing HTTPS CONNECT: Distinguishing Envelope from End-to-End TLS

To test HTTPS over an HTTP proxy realistically, there are two levels:

1. **Handshake envelope test:** a proxy stub receives `CONNECT host:443` and returns `407`/`403` or stays silent. Verifies the JDK sent the right `CONNECT` target and honors failure deadlines without needing a real HTTPS origin.
2. **Full tunnel + TLS test:** a test proxy accepts `CONNECT` and relays bytes bidirectionally to an HTTPS test origin; the origin presents a test-CA certificate—or an invalid cert—to verify validation. Only this verifies the full `CONNECT → TLS → encrypted HTTP` path.

### 18.1. Test Recording CONNECT When the Proxy Rejects

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class HttpsConnectProbeTest {
    @Test
    void httpsRequestStartsWithConnectToOriginAuthority()
            throws Exception {
        MockWebServer proxy = new MockWebServer();
        proxy.enqueue(new MockResponse()
            .setResponseCode(407)
            .addHeader("Proxy-Authenticate",
                "Basic realm=\"test-proxy\"")
            .setBody("auth required"));
        proxy.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                .proxy(ProxySelector.of(
                    new InetSocketAddress(
                        "127.0.0.1", proxy.getPort())))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(
                        "https://secure.partner.example/v1/orders"))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            try {
                // When CONNECT is rejected, some JDKs/transports
                // throw IOException instead of returning HttpResponse 407.
                client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            } catch (IOException expectedForRejectedTunnel) {
                // Verify the signal on the proxy rather than forcing one error type.
            }

            RecordedRequest probe = proxy.takeRequest(
                3, TimeUnit.SECONDS);
            assertNotNull(probe);
            assertTrue(probe.getRequestLine().startsWith(
                "CONNECT secure.partner.example:443 "));
        } finally {
            proxy.shutdown();
        }
    }
}
```

**Do not assert that every JDK returns the exact same exception class/status when `CONNECT` fails.** The goal is proving **the proxy received `CONNECT`** for the right authority and the client did not send a plaintext `GET` to the HTTPS origin. To test timeouts deterministically, have a controlled proxy delay its response with a generous CI-safe deadline rather than fragile sleeps.

### 18.2. Full HTTPS Tunnel Test in a Controlled Environment

A thorough integration/fault-injection test requires:

- **HTTPS test origin** with a server certificate signed by a test CA (never use production certificates in tests).
- **HTTP proxy stub** supporting `CONNECT` and bidirectional byte tunneling without terminating origin TLS.
- JDK/OkHttp/Apache test client trusting only the **test CA issued for the suite**, never trust-all.
- `GET` through the tunnel receives JSON from the origin; the origin sees the expected `Host`/path/`Bearer` header.
- Proxy logs record `CONNECT host:port`, yet **never** see the path, Bearer token, or JSON inside end-to-end HTTPS.
- With a **wrong-hostname or untrusted** certificate, the client rejects the handshake with zero success responses.
- If the proxy abruptly closes the tunnel after the origin received the request, the client classifies a transport failure and does not auto-retry a side-effecting `POST`.

For a true HTTPS proxy, add a **client → proxy** TLS handshake verifying the proxy certificate separately before testing the tunnel TLS to the origin. Never infer HTTPS-proxy support from the `CONNECT 407` test in section 18.1.

### 18.3. Real-World Proxy/TLS Failure Test Matrix

| Test case | Expected outcome |
| --- | --- |
| HTTP URL + HTTP proxy | Absolute-form request-line; proxy receives one request |
| HTTPS URL + HTTP proxy | `CONNECT` targets right `host:port` before TLS |
| Proxy `407` | Proxy auth or proxy failure; never refreshes OAuth resource token |
| Proxy `403` | Egress policy rejection; no `DIRECT` bypass |
| Proxy `502` before tunnel | Proxy/tunnel failure classified separately |
| Proxy accepts TCP but stalls `CONNECT` | Finite request deadline; never hangs indefinitely |
| Proxy TCP connection refused | Connect failure; bounded proxy retry per policy |
| Backup proxy available | Fail over only among approved proxies; never add `DIRECT` |
| HTTPS origin cert hostname mismatch | TLS failure; verification never bypassed |
| HTTPS origin cert untrusted | TLS failure; test-truststore-scoped |
| HTTPS origin mTLS requirement | Accepted only with right client certificate |
| Untrusted TLS inspection CA | Client rejects spoofed origin |
| Origin returns `401` after `CONNECT` succeeds | Resource auth error, not proxy `407` |
| Origin returns `429`/`503` | Preserve status/`Retry-After`; budgeted safe retry |
| Proxy drops idle tunnel | Client recovers per policy; tracks stale connections |
| `POST` body sent then tunnel resets | Outcome unknown; idempotency/reconciliation |
| Internal host bypass | `DIRECT` only for allowlisted hostnames/IPs |
| Cross-host redirect | Never sends token/proxy credentials to foreign origin |
| User-supplied URI | SSRF allowlist before route selection |
| `NO_PROXY`/`http.nonProxyHosts` differs by transport | Test the actual Java library; do not assume cURL behavior |
| HTTP/2 via `CONNECT` | ALPN/stream behavior measured, not inferred from socket count |
| Thousands of concurrent `GET`s through proxy | Bounded pool acquire/queue, RPS/quota, and latency |

## 19. Enterprise Incident Playbook

Suppose `https://api.partner.example/v1/orders` works directly from a developer laptop yet fails from the production cluster. Follow in order:

### Step 1. Verify Which Proxy the Application Actually Uses

Identify the active HTTP client implementation and request factory: JDK `HttpClient`, Apache HC5, OkHttp, WebClient/Reactor Netty, or an internal SDK. Confirm the selector/policy **was wired into the live instance** rather than reading an unused bean definition.

Distinguish:

- Explicit `ProxySelector.of(...)` and custom selectors.
- JVM `-Dhttps.proxyHost`, `-Dhttp.nonProxyHosts`, and `ProxySelector.getDefault()`.
- Container environment `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`—does the Java transport actually read them?
- Gateways/sidecars/service meshes transparently routing outbound traffic.

### Step 2. Determine Whether Failure Occurred Before or After CONNECT

If no TCP connection reaches the proxy, check proxy DNS/hostname, firewall, and connect timeout. If the proxy returns `407` or `403`, that is auth/policy. If `CONNECT 200` succeeded yet the SSL handshake failed, inspect **origin TLS or TLS interception**. If TLS succeeded and the origin returned `503`, check downstream health/routing/retries.

Never read a generic `SSLHandshakeException` and immediately dump every certificate into the global truststore; identify **which peer** is untrusted and why.

### Step 3. Check Host, Port, and DNS at the Right Place

With `CONNECT`, the proxy may resolve the origin hostname itself. DNS inside the pod and DNS on the proxy can differ. Proxies may also block ports like `8443` even while allowing `443`. Verify egress ACLs and the **`CONNECT` target `host:port`** rather than merely pinging the origin from another machine.

### Step 4. Check Credentials at the Right Layer

- `407` → proxy auth scheme, proxy credential scope, JDK tunneling policy.
- `401` from API after TLS → origin authentication, Bearer token.
- `403` from API → origin authorization/scope.
- `403` from proxy on `CONNECT` → proxy egress ACL.

Because `403`/`502` can originate at multiple hops, examine headers, logs, traces, and route phase; a status code alone does not identify who generated the response.

### Step 5. Reproduce Controlled Faults Before Changing Production Config

Test HTTP forward-proxy absolute-form, `CONNECT 407`, stalled tunnel, invalid origin certificate, cross-origin redirects, and proxy outages against stubs. Keep **TLS verification** and network boundaries intact. If truststore or mTLS policy changes are needed, apply them within the authorized adapter scope via change management.

### Step 6. Re-observe After Remediation

Compare:

- Requests routed via proxy vs. direct, and `CONNECT` attempts.
- `407`/`502` rates, TLS failures, and phased timeouts.
- p95/p99 connect/tunnel/overall request latency.
- Pool pending/in-flight connections, executor queues, and retry amplification.
- Shutdown/reuse behavior when the proxy drops idle connections.

**Avoid "fixing" issues by enabling `DIRECT` fallback or disabling certificate checks.** Those changes may make requests pass while violating egress and security policies.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing HTTP forward proxy with reverse proxy | Debugs wrong config point | Identify who picks the route and who is the origin |
| Treating HTTPS over `CONNECT` as an HTTPS proxy | Assumes TLS to proxy when none exists | Separate TLS-to-proxy from TLS-to-origin |
| Sending plaintext `GET https://...` to proxy instead of `CONNECT` | Breaks protocol and exposes data | Let the HTTP transport open the tunnel |
| Treating `CONNECT 200` as origin HTTP `200` | Overlooks downstream TLS/HTTP errors | Observe every phase |
| Adding `Proxy-Authorization` to every request manually | Leaks credentials; wrong scope | Use transport proxy authenticator at the right layer |
| Refreshing OAuth token on `407` | Pointless calls to token endpoint | Authenticate to the proxy, not the resource |
| Changing proxy password on `401` | Does not fix origin auth | Separate `WWW-Authenticate` and `Proxy-Authenticate` |
| Assuming JDK always reads `HTTP_PROXY`/`NO_PROXY` | Wrong routing upon deploy | Verify effective selector/system properties |
| Mutating `System.setProperty` inside request handlers | Racy global state affecting other tenants | Immutable per-client/selector config |
| Using `contains("internal")` for bypass | Matches malicious hosts | Exact/suffix boundary + allowlist |
| Adding `Proxy.NO_PROXY` after proxy as fallback | Bypasses egress controls | Fail closed or use approved backup proxy |
| Disabling TLS cert/hostname verification | MITM, token and data exposure | Fix trust/chain/SNI at source |
| Importing arbitrary corporate CAs unreviewed | Expands trust boundary | Review interception policy; scope trust |
| Using `connectTimeout` as overall deadline | `CONNECT`/TLS/body can hang longer | Layered timeouts + total deadline |
| Retrying every `CONNECT` error or reset | May replay a committed `POST` | Safe/idempotent policy and reconciliation |
| Building new HTTP client/proxy pool in every loop | Socket/thread churn, loses reuse | Shared client/pool per partner |
| Closing shared connection pool after one failed call | Breaks concurrent calls | Per-call response/stream cleanup |
| Treating `ConnectionPool.maxIdle` as max in-flight | Unpredictable saturation | Measure active/pending/HTTP/2 streams |
| Logging raw proxy creds, Bearer, queries, or bodies | Exposes secrets and PII | Redact, use route templates and trace IDs |
| Mocking service methods without testing proxy routing | Misses broken selector/wire format | `MockWebServer` proxy + full tunnel TLS tests |

## 21. Scenario Exercises

**Case 1.** A Java client calls `http://api.example.test/a?b=1` via an HTTP proxy. What request-line form does the proxy see?

**Answer:** With an HTTP/1.1 forward proxy, typically `GET http://api.example.test/a?b=1 HTTP/1.1` (absolute-form). When calling the origin directly, the request-target is normally `/a?b=1` (origin-form).

**Case 2.** A client calls `https://orders.example.test` through an HTTP proxy. The proxy returns `200 Connection Established`. Does that mean the client received the API's JSON success response?

**Answer:** Not yet. The proxy has only established the tunnel; the TLS handshake, certificate verification, and HTTP request/response inside TLS still follow.

**Case 3.** Policy requires all Internet egress through a proxy. A custom selector returns `[proxy, Proxy.NO_PROXY]` to "increase success rate." What is the risk?

**Answer:** The client can try `DIRECT` when the proxy fails, bypassing auditing, egress restrictions, or DLP. A mandatory-proxy policy must fail closed or fail over only across approved proxy candidates.

**Case 4.** Java receives `407 Proxy Authentication Required`, and the app refreshes the origin's OAuth Bearer token before retrying. Is that right?

**Answer:** No. `407` is proxy authentication; the origin OAuth token will not fix it. Inspect proxy credentials/auth scheme, JDK tunneling policy, and proxy host/port scope.

**Case 5.** Client connects to the HTTP proxy, `CONNECT` returns `200`, and then `SSLHandshakeException: PKIX path building failed` is thrown. Should you disable the trust manager?

**Answer:** No. Identify the TLS peer's certificate chain behind the tunnel—origin or intercepting proxy—and fix the truststore/certificate chain within the proper scope under valid trust policy. Never use trust-all.

**Case 6.** Kubernetes sets `HTTPS_PROXY` and `NO_PROXY`, yet JDK `HttpClient` goes `DIRECT`. Why?

**Answer:** Not every JDK/HTTP stack reads those environment variables like cURL. Check the effective `ProxySelector`, `http/https.proxyHost`, default selector/system policy, and how the HTTP client was built.

**Case 7.** A team configures OkHttp `ConnectionPool(10, 45, SECONDS)` via a proxy and assumes at most 10 concurrent HTTP calls can run. Accurate?

**Answer:** No. That is the cap on **idle** retained connections, not active in-flight calls. Use dispatchers/limiters/pool metrics per transport, and account for HTTP/2 multiplexing.

**Case 8.** A proxy returns `403` when the client sends `CONNECT api.example.test:8443`, while `:443` works. Why?

**Answer:** The proxy egress ACL likely permits `CONNECT` only to specific ports or authorities. Inspect proxy policy, target `host:port`, and logs; never switch ports or bypass directly without authorization.

**Case 9.** The proxy closes the tunnel after the server received a payment `POST`, and the client sees only a socket reset. Can you immediately retry with a fresh idempotency key?

**Answer:** No. The server-side outcome is uncertain; it may already have committed. Keep a stable idempotency key for the same intent and query/reconcile per contract before replaying.

**Case 10.** Corporate proxy TLS inspection breaks origin mTLS. What is the valid fix?

**Answer:** Work with security/network teams to configure a non-intercepted TLS route for the mTLS origin, or an authorized contract-compatible delegation model. Never hand out private keys carelessly, drop pinning, or disable certificate verification just to make requests pass.

**Case 11.** A `ProxySelector` uses `host.endsWith("corp.example")` for bypass. Can `evilcorp.example` go direct?

**Answer:** Yes. Use exact root-host matching or a dot-bounded suffix like `host.endsWith(".corp.example")` after normalizing/validating the hostname, paired with egress policies since suffix matching alone is insufficient.

**Case 12.** The app defines a `RestClient` with an Apache HC5 proxy, yet another piece of code calls `RestClient.create()`. Why do only some requests go through the proxy?

**Answer:** Different instances use different `ClientHttpRequestFactory` backends. Inject the configured bean, inspect the real HTTP transport, and assert request counts at the proxy rather than trusting declared config alone.

## 22. Production Implementation Checklist

### Routing and Proxy Separation

- [ ] Correctly identified **HTTP forward proxy**, **HTTPS over HTTP CONNECT**, **HTTPS proxy**, or SOCKS per actual architecture.
- [ ] Route policies per partner have an owner; proxy host/port, bypass/direct, and failover are approved.
- [ ] Custom `ProxySelector` returns the right proxy for HTTP/HTTPS and bypasses only permitted hosts/IPs.
- [ ] No `Proxy.NO_PROXY` fallback for Internet destinations when proxying is mandatory.
- [ ] `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`, JVM properties, and effective selectors are tested per transport.
- [ ] Never call `ProxySelector.setDefault`/`System.setProperty` inside request handlers causing JVM-wide races.
- [ ] URIs enforce scheme/host/port allowlists; redirects and DNS/bypasses cannot open SSRF.

### TLS, Credentials, and Security

- [ ] HTTPS origin has valid trust chain, hostname validation, SNI/ALPN, and mTLS per contract.
- [ ] If using an HTTPS proxy, verify **TLS to proxy** and **TLS to origin** with proper peers/versions.
- [ ] No trust-all or always-true hostname verifier; any corporate interception is approved.
- [ ] Distinguish `407 Proxy-Authenticate` from `401 WWW-Authenticate` and `403` by originating layer.
- [ ] Proxy credentials are sent only to valid proxy host/port; origin Bearer tokens never leak across redirects/other origins.
- [ ] Client secrets, proxy passwords, access tokens, cookies, sensitive queries, and bodies never appear in logs.
- [ ] Never disable JDK Basic tunneling protections or TLS checks without a security review.

### Timeouts, Load, and Retries

- [ ] Finite timeouts for connect, `CONNECT`/tunnel, TLS/read, and overall logical operation.
- [ ] HTTP clients, connection pools, executors, and proxy selectors are reused per ownership.
- [ ] Caps exist for in-flight HTTP calls, pool pending/acquire, rates, and retry budgets.
- [ ] Retry only on transient errors and safe/idempotent/replayable operations.
- [ ] Never retry side-effecting `POST`s after tunnel resets without keys/reconciliation.
- [ ] Proxy outages never trigger `DIRECT` bypasses; fail over only to approved backup proxies.
- [ ] Response bodies/streams are closed, connections returned to pools, and I/O cancelled per transport when callers cancel.

### Testing and Observability

- [ ] Unit tests for `ProxySelector.select` covering HTTP, HTTPS, bypass, suffix tricks, and no-`DIRECT` fallback.
- [ ] Real HTTP forward proxy stub tests asserting absolute-form request-line.
- [ ] HTTPS `CONNECT` envelope tests covering proxy `407`/`403` and timeouts.
- [ ] Full HTTPS tunnel tests with real origin TLS, test-scoped truststore, certificate mismatch, and mTLS.
- [ ] Tests proving proxy auth does not leak `Proxy-Authorization` to the origin.
- [ ] Tests for timeout/reset/stale tunnels, redirects, resource `401`/`429`/`503`, and `POST` unknown outcomes.
- [ ] Tests exercising the **actual client/factory bean injected by the app**, not just unit tests on builders.
- [ ] Metrics covering proxy routes, `CONNECT` duration, auth challenges, TLS errors, pool pending, and retry attempts.
- [ ] Load/fault tests verifying clean shutdown, resource reuse, and absence of connection/retry storms when the proxy fails.

**Key Takeaway:** An **HTTP proxy** routes requests, whereas **HTTPS over a proxy** typically opens a **`CONNECT` tunnel** and performs **end-to-end TLS to the origin**. An **HTTPS proxy** involves TLS on the **client → proxy** leg and must never be conflated with an HTTPS origin over an HTTP proxy. In Java, `ProxySelector` decides **proxy vs. `DIRECT`**, without replacing URI, certificate, or authorization checks. Configure proxies on the actual transport, keep `407` and `401` separate, protect credentials, enforce finite deadlines, never fall back to `DIRECT` against policy, and test both **HTTP request-lines** and **`CONNECT`/TLS behavior** before going to production.
