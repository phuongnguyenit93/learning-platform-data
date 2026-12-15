# Preserving the Hostname in HTTPS Connections to Preserve Host, SNI, and Certificate Verification

## 1. Scenario: The Resolver Returns an IP, Yet HTTPS Needs a Domain Name

Suppose a service is called at:

~~~text
https://service.example.test:8443/health
~~~

The application uses a custom resolver, or a test DNS record, to map `service.example.test` to `127.0.0.1`. This IP address identifies the **TCP connection target**. It **does not replace the HTTPS identity** that the application intends to reach.

If a developer rewrites the URI to `https://127.0.0.1:8443/health` after name resolution, three critical signals can change:

- **HTTP `Host`** (in HTTP/1.1), or **HTTP/2 `:authority`**, typically switches to the IP.
- **TLS Server Name Indication (SNI)** may no longer send the intended domain name.
- **TLS certificate hostname verification** will check against the IP in the URI instead of the original domain name.

The result may be a refused connection, routing to the wrong virtual host, or certificate verification failure. Trying to "fix" it with a manual HTTP `Host` header does not solve TLS, because the TLS handshake happens **before** the HTTP request is sent.

Central rule of this lesson: **keep the hostname intact in the HTTPS URI and in the TLS peer host identity; let the resolver decide only the target IP address**.

This is a practical verification scenario in the Java 18 module: since Java 18, `InetAddressResolverProvider` can participate in `InetAddress` address resolution. When testing a resolver on modern JDKs, observe both the network target and the HTTPS identity together, rather than checking only `InetAddress.getByName(...)`.

## 2. Distinguishing Four Values in a Connection

Consider a request to `https://service.example.test:8443/health`, where the resolver maps the domain name to loopback for a lab environment:

| Property | Desired Value | Purpose |
| --- | --- | --- |
| **Logical hostname** | `service.example.test` | Identity of the service the application intends to reach. |
| **Target IP** | `127.0.0.1` | Address used to open the TCP connection in the test. |
| **TLS SNI** | `service.example.test` | Hint for the server to choose the right TLS config/certificate by hostname. |
| **TLS reference identity** | `service.example.test` | Name verified against the server's certificate. |
| **HTTP/1.1 Host** | `service.example.test:8443` | Authority requested by HTTP; includes non-default port. |
| **HTTP/2 `:authority`** | `service.example.test:8443` | Equivalent authority in HTTP/2. |

Here, the hostname excludes the port, whereas the HTTP authority may include the port. SNI **carries no port number** either. The server certificate must match the DNS name in its Subject Alternative Name (SAN). Having a trusted signing CA is separate from SAN matching; a certificate with a valid trust chain can still have the **wrong hostname**.

SNI is merely routing/configuration information sent to the server in the TLS ClientHello; **SNI itself does not authenticate the server**. Certificate verification is what checks whether the server actually presents a valid certificate for the requested hostname.

~~~mermaid
flowchart TD
    A["URI: https://service.example.test:8443/health"] --> B["Resolver: service.example.test → 127.0.0.1"]
    B --> C["Open TCP connection to 127.0.0.1:8443"]
    A --> D["Logical name: service.example.test"]
    D --> E["TLS SNI: service.example.test"]
    D --> F["Verify certificate for service.example.test"]
    C --> G["TLS handshake"]
    E --> G
    F --> G
    G --> H{"TLS valid?"}
    H -->|Yes| I["Send HTTP Host or :authority = service.example.test:8443"]
    H -->|No| J["Abort connection, report verification error"]
~~~

The diagram illustrates a direct connection. When a proxy is present, the path and the party performing name resolution may differ; the application must still preserve the target's HTTPS identity.

## 3. Why Must You Not Replace the URI Hostname with an IP?

The following code illustrates a common design mistake:

~~~java
import java.net.InetAddress;
import java.net.URI;

String hostname = "service.example.test";
InetAddress resolved = InetAddress.getByName(hostname);

// Wrong idea: using the resolved IP to construct a new HTTPS identity.
URI target = URI.create(
        "https://" + resolved.getHostAddress() + ":8443/health");
~~~

If the resolver returns `127.0.0.1`, then `target.getHost()` is `127.0.0.1`. A standard HTTP client will treat **the IP as the URI host**. Common consequences include:

1. HTTP/1.1 `Host` or HTTP/2 `:authority` may carry the IP instead of `service.example.test`.
2. With an IP literal, clients typically omit the original hostname from SNI; the SNI hostname is not automatically recovered from the resolved address.
3. With hostname verification properly enabled, the client validates the certificate against the IP. A certificate having only DNS SAN `service.example.test` will **not match** the IP literal `127.0.0.1`.

Manually adding an HTTP `Host: service.example.test:8443` header also cannot fix the TLS peer identity. Even `java.net.http.HttpClient` restricts client-managed headers; applications should not rely on overriding `Host` to steer connections. Disabling hostname verification to bypass the error is unsafe and hides the very cause needing verification.

The right approach is to leave it unchanged:

~~~java
URI target = URI.create(
        "https://service.example.test:8443/health");
~~~

The resolver determines the destination IP at the network layer. The URI retains the logical hostname so the HTTP client performs server authentication and builds the proper HTTP authority.

## 4. Using Modern HttpClient with a Hostname-Bearing URI

`java.net.http.HttpClient`, available since Java 11, remains the appropriate API on modern JDKs. For standard use cases, simply keep the hostname in the URI and use default TLS verification.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class HttpsHostnameCheck {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create(
                "https://service.example.test:8443/health");

        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding());

        System.out.println("URI hostname: " + uri.getHost());
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("HTTP version: " + response.version());
    }
}
~~~

**Preconditions for this example to succeed:** the hostname must resolve to a real HTTPS endpoint in the test environment; the server must present a certificate matching `service.example.test`, and the certificate chain must be trusted by the JVM. Because `.test` is reserved for testing, this example does not imply that name exists on the public Internet. If using an internal lab CA, configure a truststore trusting **the test CA** rather than disabling certificate verification.

What to observe:

- `uri.getHost()` remains `service.example.test`.
- The client connects to the resolved address under real runtime conditions.
- HTTP/1.1 sends `Host`, and HTTP/2 sends `:authority`, matching the URI's authority.
- TLS continues to use the requested hostname for certificate verification when endpoint identification is enabled.

`followRedirects(NEVER)` keeps the initial check focused on the original target. If redirects are enabled, the client can move to a URI with a new hostname; in that case, SNI, HTTP authority, and hostname verification are evaluated against the **post-redirect** URI.

**You cannot conclude from HTTP status 200 alone that all conditions were verified.** Inspect TLS configuration, server logs, and the connected address. For example, a client configured to skip hostname verification can still receive HTTP 200 while failing the security requirement.

## 5. Custom Resolvers Should Change Addresses, Not Identities

The `java.net.spi.InetAddressResolverProvider` SPI, introduced in Java 18, allows supplying a JVM-wide resolver for `InetAddress`. For name-mapping tasks in test environments, resolver setup happens at the address resolution layer; HTTPS calling code still builds requests from the logical hostname.

Data flow model:

~~~text
Application code:
  URI = https://service.example.test:8443/health
                   |
                   v
Resolver:
  service.example.test -> 127.0.0.1
                   |
                   v
TCP:
  127.0.0.1:8443
                   |
                   v
TLS:
  SNI / peer hostname = service.example.test
                   |
                   v
HTTP:
  Host or :authority = service.example.test:8443
~~~

If the provider returns one or more `InetAddress` objects for `service.example.test`, the name used by the application in the URI **does not need to change**. The provider must satisfy the `InetAddressResolver` contracts, including `LookupPolicy` (IPv4/IPv6 addresses), `UnknownHostException`, and reverse lookup `lookupByAddress(...)`. To delegate to the default resolver, use `InetAddressResolverProvider.Configuration.builtinResolver()`; avoid calling back into `InetAddress.getByName(...)` from inside a custom resolver because it can re-enter the resolver itself.

Also remember: `InetAddress` discovers providers via `ServiceLoader` in the **system class loader** scope, selecting the provider when installing the shared resolver. Placing an implementation only in a plugin class loader, or changing only the thread context class loader, does not guarantee `InetAddress` will pick that provider. When testing provider changes, launch a fresh JVM.

Scope note: the SPI contract governs `InetAddress` resolution. Individual HTTP stacks, proxies, or networking libraries may have their own resolver mechanisms. For `HttpClient` in a specific runtime, verify the actual path using provider logs, server logs, or connection observation tools; do not extrapolate solely from standalone `InetAddress.getByName(...)` calls.

## 6. When You Must Connect to a Known IP: Separate TCP from TLS Identity

Sometimes a test must force a connection to a specific IP without changing JVM-wide DNS. Low-level TLS APIs can do that, provided the **logical hostname is still passed to the TLS layer**.

The example below uses `SSLSocket` and sends a minimal HTTP/1.1 request. It serves for layer-by-layer verification, not as a replacement for a standard HTTP client in application code.

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.List;
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

public final class DirectIpWithHostname {
    public static void main(String[] args) throws Exception {
        String logicalHost = "service.example.test";
        int port = 8443;
        InetAddress targetIp = InetAddress.getByName("127.0.0.1");

        SSLSocketFactory factory =
                (SSLSocketFactory) SSLSocketFactory.getDefault();

        try (Socket tcp = new Socket()) {
            tcp.connect(new InetSocketAddress(targetIp, port), 3_000);

            // Wrap the TCP socket, passing the LOGICAL hostname to TLS.
            try (SSLSocket tls = (SSLSocket)
                    factory.createSocket(tcp, logicalHost, port, false)) {

                SSLParameters parameters = tls.getSSLParameters();
                parameters.setServerNames(
                        List.of(new SNIHostName(logicalHost)));
                parameters.setEndpointIdentificationAlgorithm("HTTPS");
                tls.setSSLParameters(parameters);

                // Succeeds only when TLS handshake and server verification pass.
                tls.startHandshake();

                String request =
                        "GET /health HTTP/1.1\r\n"
                        + "Host: " + logicalHost + ":" + port + "\r\n"
                        + "Connection: close\r\n"
                        + "\r\n";

                tls.getOutputStream().write(
                        request.getBytes(StandardCharsets.US_ASCII));
                tls.getOutputStream().flush();

                BufferedReader input = new BufferedReader(
                        new InputStreamReader(
                                tls.getInputStream(),
                                StandardCharsets.US_ASCII));
                System.out.println(input.readLine());
            }
        }
    }
}
~~~

Three distinct actions in the example:

1. `tcp.connect(...)` selects the **target IP** and TCP port.
2. `createSocket(tcp, logicalHost, port, false)` associates the open TCP connection with the **logical hostname** used by TLS; `setServerNames(...)` specifies the SNI name. `setEndpointIdentificationAlgorithm("HTTPS")` enables HTTPS peer identity verification against that name.
3. The `Host: service.example.test:8443` line is sent **after** `tls.startHandshake()` completes.

The example applies only to valid DNS hostnames for constructing `SNIHostName` and test servers with JVM-trusted certificates for that name. For IDNs or special hostname formats, normalize properly before constructing SNI. IPs must not be used as DNS hostnames inside `SNIHostName`.

Distinguish two settings:

- `parameters.setServerNames(...)` configures only SNI; it is **not sufficient** to verify certificates.
- `parameters.setEndpointIdentificationAlgorithm("HTTPS")` enables server identity verification per HTTPS rules; it is **not** an HTTP `Host` writing operation.

For real HTTPS, you must also handle HTTP/2, redirects, timeouts, proxies, pooling, errors, connection closing, and other protocol requirements. `HttpClient` is preferred for production; the `SSLSocket` example clarifies the relationship between connection IP and TLS hostname.

## 7. Designing a Three-Layer Verification Test

Set up a test HTTPS endpoint with a certificate containing `DNS:service.example.test` in Subject Alternative Name, and a resolver (or controlled mapping) pointing that name to the test server's IP. Use an internal CA trusted in the test JVM, and ensure the server actually receives the request. You do not need to and should not disable certificate verification.

### Layer 1 — Verify Resolution and TCP Target

- Record the value returned by the resolver for `service.example.test`, e.g., `127.0.0.1`.
- Observe the IP and port of the network connection actually opened.
- Verify the mapping occurs before or when the client opens a connection; HTTP clients can reuse connections and cache DNS results.
- If using an SPI provider, verify the provider was discovered by the JVM; test in a fresh JVM process.

Calling `InetAddress.getAllByName("service.example.test")` proves the **`InetAddress` lookup path** at a given moment, yet alone does not prove the HTTPS request went through the provider or reached the right server.

### Layer 2 — Verify TLS SNI and Certificate

- Inspect the TLS server's SNI log (or TLS ClientHello observation tool in an authorized test environment).
- With a normal DNS hostname and proper TLS setup, expect SNI to be `service.example.test`.
- Ensure the certificate presented by the server has a SAN matching `service.example.test` and a valid trust chain.
- Add a negative test with a server/certificate **not matching the hostname**: the handshake must fail when hostname verification works properly.

SNI can depend on client/server capabilities and configuration; measure it in practice. Some cases such as IP literals will not carry a DNS SNI. SNI does not replace certificate SAN verification.

### Layer 3 — Verify HTTP Authority

- If the protocol is **HTTP/1.1**, the server records `Host: service.example.test:8443`.
- If **HTTP/2**, the server records `:authority = service.example.test:8443`.
- Avoid forcing HTTP/1.1 `Host` checks onto HTTP/2 while ignoring `:authority`.
- If using HTTPS's default port, the authority usually omits `:443`; with port `8443`, preserve the matching port in the URI/authority.

Checking the value at the **server** is more reliable than merely printing the URI on the client side: the URI reflects the application's intent, whereas server logs show which authority arrived at the endpoint.

## 8. Right/Wrong Test Matrix

Use a server with a trusted certificate for `service.example.test` and no IP SAN for `127.0.0.1`. The following predictions assume the HTTP client keeps default TLS verification and can reach the test server.

| Scenario | Application URI | Actual IP | Host / :authority | Expected TLS Check |
| --- | --- | --- | --- | --- |
| **A. Right** — hostname resolved to lab IP | `https://service.example.test:8443/health` | `127.0.0.1` | `service.example.test:8443` | Succeeds if cert SAN/CA are valid. |
| **B. Wrong** — resolved IP used to build new URI | `https://127.0.0.1:8443/health` | `127.0.0.1` | `127.0.0.1:8443` | Fails if cert lacks a matching IP SAN. |
| **C. Wrong** — attempting only to override HTTP Host | URI host is `127.0.0.1` | `127.0.0.1` | May try replacing with DNS name | Does not automatically restore SNI or TLS reference identity. |
| **D. Right when direct IP connection is required** — TCP by IP, TLS/HTTP by hostname | Low-level connection | `127.0.0.1` | `service.example.test:8443` | Succeeds if TLS peer host, SNI, and cert verification are all configured properly. |

In scenario B, certificate verification failure is the **expected behavior**, because the HTTPS identity was replaced with an IP not present in the certificate. If B still succeeds, first check whether the certificate has a valid IP SAN; then check whether the application accidentally disabled hostname verification or used a trust manager that skips identity checks.

Do not force a passing test by trusting all certificates or setting the endpoint identification algorithm to empty. Doing so strips the verification test of its ability to catch security bugs.

## 9. Factors That Commonly Cause Test Results to Be Misread

| Observation | Interpretation to Check |
| --- | --- |
| `InetAddress` returns the right IP yet HTTP requests do not reach that IP | Client uses a proxy, custom resolver, connection pool, cache, or redirect. |
| Provider logs are missing on the second call | Connection or resolution result was cached; use a fresh JVM and observe the first request. |
| Server receives right `Host` yet certificate still fails | HTTP authority and hostname verification are independent steps; verify TLS peer host and SAN. |
| SNI is right yet server returns another virtual host's response | Check server config and HTTP `Host`/`:authority`; SNI hints TLS selection, not HTTP routing. |
| Calling URL by IP still gets certificate accepted | Certificate may include a matching IP SAN; do not assume hostname verification is off. |
| Test passes on HTTP/1.1 yet behaves differently on HTTP/2 | Check `:authority`, ALPN, connection pooling, and framework logging. |
| Fails only in proxied environments | Check `CONNECT`/tunnel rules and which party resolves names; differs from direct connections. |
| Test fails trust with self-signed or internal CA | Import test CA into truststore properly; keep hostname verification enabled. |

One additional note: HTTPS can reuse a connection across multiple valid requests per client/protocol rules. Consequently, a later request may trigger neither a new DNS lookup nor a new TLS handshake. When verifying a resolver change, use an isolated client/process and record the exact first request that opens a new connection.

## 10. Pre-Deployment Code Review Checklist

- [ ] HTTPS URIs in business code contain the service's logical hostname, never a resolved IP substituting for the hostname.
- [ ] The resolver supplies network addresses only; it does not rewrite request hostnames.
- [ ] TLS is configured for hostname verification and valid certificate chain checks; no `trust all` or disabled endpoint identification exists.
- [ ] When using low-level sockets, the name passed for TLS peer host and SNI matches the logical hostname.
- [ ] HTTP authority checks match the HTTP version in use: HTTP/1.1 `Host` or HTTP/2 `:authority`.
- [ ] When testing on a non-443 port, both authority and connection target use the proper port.
- [ ] Negative tests exist for mismatched-hostname certificates; the application must reject them.
- [ ] Actual target IP, TLS handshake, and server-received request are cross-checked.
- [ ] Tests run in a fresh JVM when switching SPI providers or resolver config; caching, connection reuse, and proxies are accounted for.

## 11. Self-Check Questions

1. The resolver returns IP `127.0.0.1` for `service.example.test`. Which values may change, and which values must remain intact to preserve HTTPS identity?
2. Why can an HTTP `Host` header not fix a TLS handshake that already used the wrong SNI?
3. If the server's certificate contains `DNS:service.example.test` without `IP:127.0.0.1`, why can a URI using the IP fail even after TCP connects successfully?
4. How do `SSLParameters.setServerNames(...)` and `setEndpointIdentificationAlgorithm("HTTPS")` solve two different problems?
5. Why is checking `InetAddress.getAllByName(...)` insufficient to conclude that an HTTP client actually used the provider?
6. When switching from HTTP/1.1 to HTTP/2, which request field should you inspect to verify authority?
7. When the first test shows resolver logs yet the second does not, how do you determine whether caching, pooling, proxy, or redirect is responsible?

## 12. Conclusion

**DNS/resolver answers "which IP to connect to"; HTTPS answers "which hostname are we securely connecting to".** The two pieces of information are related yet must never be conflated. When verifying Java 18's resolver on modern JDKs, keep the original hostname in the URI and TLS verification inputs; let the resolver determine the IP; and verify HTTP `Host` or `:authority`, TLS SNI, and certificates through real tests, including mismatched-name certificate tests.
