# Distinguishing Name Lookup, TCP Connection, TLS Verification, and Service Reachability

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. The focus is on understanding precisely what each network check proves in Java, especially when using `InetAddress`, `Socket`, and `java.net.http.HttpClient`. The main APIs and examples below run from **JDK 18** onward and remain useful on modern JDKs.

A common diagnostic mistake is seeing `InetAddress.getByName("api.example.com")` succeed and concluding "the service is up". That result only indicates that **the name resolved to an IP address**. Between an IP address and a successful API call lie several independent steps: connecting to the **right port**, completing **TLS and server authentication** (if using HTTPS), sending the **HTTP** request, and checking the **response against the business contract**.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish with practical examples the four levels of checks: **DNS/hostname → TCP → TLS → HTTP service**.
2. Explain accurately what `InetAddress.getAllByName` and `InetAddress.isReachable` do *not* prove.
3. Use `Socket.connect(SocketAddress, timeout)` to test a **TCP port** and recognize the limits of the connect timeout.
4. Understand the difference between the **TLS handshake**, **certificate trust chain validation**, and **hostname verification**; avoid disabling certificate verification to "fix" errors.
5. Use the JDK's `HttpClient` to probe an HTTP(S) URL with timeouts, observe HTTP status codes, handle errors, and define criteria for when a service is "ready".

## 2. Which Layers Does an HTTPS Request Traverse?

Suppose a program calls `https://api.example.com:443/health` over a **direct** path (not through a proxy):

```mermaid
flowchart TD
    A["URL: https://api.example.com:443/health"] --> B["1. Resolver: hostname → one or more IP addresses"]
    B --> C["2. TCP: connect to IP:443"]
    C --> D["3. TLS: handshake, certificate trust, hostname match"]
    D --> E["4. HTTP: GET /health and receive response"]
    E --> F["5. Evaluate status, body, and readiness conditions"]
    B -. "May fail with UnknownHostException" .-> G["Stops at hostname layer"]
    C -. "Connection refused / timeout / route" .-> H["Stops at TCP layer"]
    D -. "Handshake / certificate / hostname error" .-> I["Stops at TLS layer"]
    E -. "HTTP 404, 401, 503, data error..." .-> J["Service does not meet requirements"]
```

Each arrow requires **its own evidence**. Success at an earlier step **does not guarantee** success at a later step.

| Level | Question tested | Java 18+ tool/API | What success proves | What it does not prove |
|---|---|---|---|---|
| **1. Hostname** | Does the hostname map to an IP? | `InetAddress.getAllByName(host)` | The JVM's resolver can return IPs at that moment | TCP port is open, service is running, name has a valid certificate |
| **2. TCP** | Can a connection be established to the IP and port? | `Socket.connect(endpoint, timeout)` | TCP connection to that endpoint succeeded | Target supports TLS, TLS authenticates, target speaks HTTP |
| **3. TLS** | Does the secure channel negotiate and authenticate the server properly? | `SSLSocket.startHandshake()` with endpoint identification, or default HTTPS `HttpClient` | Valid TLS channel per trust configuration and target name | HTTP endpoint exists, returns expected data |
| **4. Application** | Right URL, method, permissions, and expected response? | `HttpClient.send` + status/body check | The specific request was handled at the observed level | Entire system is healthy, all dependencies are ready |

**Note on real-world paths:** HTTP(S) proxies, gateways, reverse proxies, TLS termination, service meshes, and load balancers can change where DNS is queried, where TCP/TLS terminates, and which system returns the response. With `HttpClient`, **do not assume** a single `InetAddress.getAllByName(host)` call always reflects the exact final address the client will connect to.

## 3. Hostname Layer: InetAddress Resolving ≠ Service Reachable

### 3.1. Forward Lookup Only Returns Addresses

`InetAddress.getAllByName(host)` uses the JVM's resolver. The built-in resolver may rely on the hosts file, network configuration, and OS name resolution services; starting in Java 18, a custom `InetAddressResolverProvider` may be present. Success means at least one address was returned; no TCP or TLS handshake is performed by this method alone.

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

public class ResolveOnly {
    public static void main(String[] args) {
        String host = args.length > 0 ? args[0] : "localhost";
        if (host.isBlank()) {
            throw new IllegalArgumentException("Hostname must not be blank");
        }

        try {
            for (InetAddress address : InetAddress.getAllByName(host)) {
                System.out.println(address.getHostAddress());
            }
            System.out.println("Only confirmed name lookup succeeded.");
        } catch (UnknownHostException e) {
            System.err.println("Could not resolve hostname: " + host);
        }
    }
}
```

Try:

```text
java ResolveOnly.java localhost
java ResolveOnly.java example.com
```

Results depend on the resolver, network, VPN, JVM/OS cache, and IPv4/IPv6 policy. `getAllByName` may return **multiple IPs**; do not treat the first element as the service's sole or permanent address.

In particular, `InetAddress.getByName(null)` and `getByName("")` return the loopback address per the API contract. Applications need to **explicitly reject empty hostnames** to avoid mistakenly checking the local machine itself.

### 3.2. Why isReachable Is Not a "Health Check"

`InetAddress.isReachable(int timeout)` only performs a **best effort** network-layer check. Depending on privileges and platform, it may use ICMP Echo or attempt TCP to **port 7 (Echo)**; firewalls or host policies may block those mechanisms even when the application port is working.

```java
InetAddress address = InetAddress.getByName("example.com");
boolean reachable = address.isReachable(1_000);
System.out.println(reachable);
```

`false` **does not prove** the HTTPS service on port 443 is down; `true` also **does not prove** the API on port 443 is working. Use `isReachable` only when the goal is to observe best-effort address reachability, and interpret the result within that boundary.

### 3.3. Reverse DNS and Canonical Names Do Not Authenticate the Server

`getHostName()` may return a name remembered when the `InetAddress` was created; `getCanonicalHostName()` may perform a reverse lookup. Neither is proof that the server at that IP owns the expected hostname or holds a valid TLS certificate. HTTPS endpoint authentication must happen at the **TLS layer**.

## 4. TCP Layer: Opening a Port Still Does Not Reveal the Protocol

### 4.1. Using Socket.connect for the Right Purpose

Example probing the port of each address returned by the JVM, assuming the target server allows direct connections:

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.UnknownHostException;

public class TcpPortProbe {
    public static void main(String[] args) {
        if (args.length != 2 || args[0].isBlank()) {
            System.err.println("Usage: java TcpPortProbe.java <host> <port>");
            return;
        }

        String host = args[0];
        int port = Integer.parseInt(args[1]);
        if (port < 1 || port > 65_535) {
            throw new IllegalArgumentException("Port must be in [1, 65535]");
        }

        try {
            InetAddress[] addresses = InetAddress.getAllByName(host);
            for (InetAddress address : addresses) {
                try (Socket socket = new Socket()) {
                    // IP is already resolved; this timeout is for the TCP connect phase.
                    socket.connect(new InetSocketAddress(address, port), 2_000);
                    System.out.printf("TCP OK: %s:%d%n",
                            address.getHostAddress(), port);
                } catch (IOException e) {
                    System.out.printf("TCP FAIL: %s:%d (%s)%n",
                            address.getHostAddress(), port, e.getClass().getSimpleName());
                }
            }
        } catch (UnknownHostException e) {
            System.err.println("DNS/Resolver FAIL: " + host);
        }
    }
}
```

Example runs:

```text
java TcpPortProbe.java localhost 8000
java TcpPortProbe.java example.com 443
```

If the local machine has no process listening on port 8000, `localhost` resolving successfully while TCP reports connection refused is a **valid and meaningful result**.

| Situation | Correct interpretation |
|---|---|
| `UnknownHostException` | Could not obtain a suitable IP from the resolver; no conclusion about TCP yet. |
| `ConnectException: Connection refused` | Received a connection refusal from that endpoint, usually due to no listener or rejection policy. |
| `SocketTimeoutException` during `connect` | The TCP connect phase exceeded the allowed time limit; may be due to packet loss, firewall, or unresponsive target. |
| `NoRouteToHostException` / other network I/O error | No available route or a related network/policy error. |
| `socket.connect` completes | That exact **IP address/TCP port** accepted a connection at that moment; TLS/HTTP is not yet known. |

**Timeout boundary to remember:** The constructor `new InetSocketAddress(String host, int port)` *may resolve the name immediately* before calling `Socket.connect`. Therefore, `connect(endpoint, 2_000)` **is not a combined 2-second deadline for DNS + TCP**. In the example, `InetAddress.getAllByName` is called separately to make this explicit; the lookup itself can also block the thread and has no direct timeout parameter on `getAllByName`.

`Socket.setSoTimeout` is the timeout for **reading data** on the socket, not the time limit for `connect`. A successful TCP connection also does not guarantee the server will send the first byte or respond fast enough.

### 4.2. Pitfalls of Testing Address by Address

A hostname may have both A and AAAA records, multiple IPs per family, or heterogeneous backends. Failure to connect to one IP does not prove **all IPs** fail. Conversely, a single IP succeeding is not enough to conclude all backends behind a load balancer are ready.

Avoid caching a static IP from a lookup and reusing it indefinitely. When an application uses HTTPS, if it connects directly via IP, it must still preserve the original hostname for certificate verification and proper SNI handling; simply editing the HTTP `Host` header does not restore TLS authentication.

## 5. TLS Layer: Encrypted Channel ≠ Authenticating the Right Server

TLS sits **after TCP** when making a direct HTTPS connection over TCP. The TLS handshake negotiates the protocol, cipher suite, session keys, and typically receives the server certificate. For a trusted HTTPS connection, the client must verify at least:

- **Certificate trust chain:** the certificate is signed by an appropriate trusted authority; validity conditions apply according to the JVM's trust configuration (such as validity period and algorithm constraints).
- **Endpoint identity:** the certificate is valid for the **hostname in the URL**. A trusted certificate issued for a different name must still be rejected.
- **TLS protocol and parameter agreement:** client and server share compatible protocols/ciphers and complete the handshake.

**SNI (Server Name Indication)** is an extension that sends the hostname during the TLS handshake so the server can select the right certificate/configuration when hosting multiple sites on one IP. SNI **does not authenticate** the hostname on its own; the client must still verify the certificate and target name.

Here you should use `java.net.http.HttpClient` with an `https://...` URL and the JDK's default TLS configuration: the client performs certificate and hostname verification. When using low-level `SSLSocket`, **be careful to enable endpoint identification** rather than only calling `startHandshake`.

### 5.1. SSLSocket Example with Hostname Verification

Code runnable on Java 18; illustrates how **not to omit hostname checking**:

```java
import java.net.InetSocketAddress;
import java.net.Socket;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

public class TlsEndpointProbe {
    public static void main(String[] args) throws Exception {
        String host = args.length > 0 ? args[0] : "example.com";
        int port = args.length > 1 ? Integer.parseInt(args[1]) : 443;
        if (host.isBlank() || port < 1 || port > 65_535) {
            throw new IllegalArgumentException("Invalid host/port");
        }

        try (Socket tcp = new Socket()) {
            tcp.connect(new InetSocketAddress(host, port), 3_000);

            SSLSocketFactory factory =
                    (SSLSocketFactory) SSLSocketFactory.getDefault();
            // Pass the original hostname so TLS has endpoint identification info.
            try (SSLSocket tls = (SSLSocket)
                    factory.createSocket(tcp, host, port, true)) {
                SSLParameters parameters = tls.getSSLParameters();
                parameters.setEndpointIdentificationAlgorithm("HTTPS");
                tls.setSSLParameters(parameters);
                tls.setSoTimeout(3_000); // Timeout for reading/receiving data from the socket
                tls.startHandshake();

                System.out.println("TLS OK: " + tls.getSession().getProtocol());
            }
        }
    }
}
```

```text
java TlsEndpointProbe.java example.com 443
```

If the hostname does not match, the certificate chain is untrusted, the certificate is expired, or the two sides cannot negotiate TLS, `startHandshake()` may throw `SSLHandshakeException` or a corresponding `SSLException`/`IOException`. The TCP connection may still have succeeded before the handshake failed.

`tls.setSoTimeout` limits the **wait time for read operations**, not an overall deadline for the entire handshake. `new InetSocketAddress(host, port)` can still spend time resolving the name outside the TCP timeout. When a system needs an overall time limit, design a deadline at the operation level and handle cancellation/resources accordingly.

**Do not resolve TLS failures by** accepting all certificates, disabling hostname verification, using a trust manager that always returns "valid", or ignoring handshake exceptions. When an error occurs, inspect the URL hostname, certificate SANs, trusted CA chain, system clock, and server/client TLS configuration.

## 6. HTTP Layer and Service Readiness

After DNS/TCP/TLS, the application must send the **right request** to know whether the server satisfies business requirements. `GET /`, `GET /health`, `GET /ready`, or an actual API query may mean different things; choose the endpoint your service publishes.

| Observation | What can be asserted | What cannot yet be asserted |
|---|---|---|
| HTTP `200 OK` on `/health` | The endpoint returned 200 for the observed request | Database, queues, and all features are healthy if the endpoint does not check them |
| HTTP `204 No Content` | Server processed the request and returned no content, if permitted by contract | Correct business payload |
| HTTP `301` / `302` / `307` / `308` | There is an HTTP redirect response | The original URL served the right final resource |
| HTTP `401` / `403` | Received an HTTP response, but authentication is required or permission was denied | The endpoint or business operation works for the desired account |
| HTTP `404 Not Found` | HTTP server responded; path/resource not found for the request | The target API is ready |
| HTTP `500` / `503` | Received an HTTP response, but server error or not ready | The system is healthy enough to accept traffic |
| HTTP `2xx` but body has wrong schema or missing data | Succeeded at the HTTP level | The business contract is satisfied |

Do not treat every `2xx` status as a business success if the API requires a specific code and specific content. Conversely, a protected endpoint may return `401` even though TCP/TLS and the HTTP server are all working.

### 6.1. HttpClient Example: Probing HTTP(S) with Timeouts

`java.net.http.HttpClient` has been available since Java 11 and works on **Java 18**; it is preferable to implementing HTTP manually over `Socket`. The following example checks a user-supplied URL without automatically following redirects so learners can observe the exact status at the initial URL:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public class HttpServiceProbe {
    public static void main(String[] args) {
        String target = args.length > 0 ? args[0] : "https://example.com/";
        URI uri = URI.create(target);
        String scheme = uri.getScheme();

        if (uri.getHost() == null ||
                (!"http".equalsIgnoreCase(scheme)
                 && !"https".equalsIgnoreCase(scheme))) {
            throw new IllegalArgumentException("Need a valid http:// or https:// URL");
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();

        try {
            HttpResponse<Void> response =
                    client.send(request, HttpResponse.BodyHandlers.discarding());

            int status = response.statusCode();
            System.out.println("URL: " + uri);
            System.out.println("HTTP status: " + status);
            System.out.println("Has TLS session: " + response.sslSession().isPresent());

            if (status == 200) {
                System.out.println("HTTP 200; further endpoint contract verification needed.");
            } else {
                System.out.println("Endpoint did not meet status == 200 criterion.");
            }
        } catch (HttpConnectTimeoutException e) {
            System.err.println("Timed out establishing connection: " + e);
        } catch (HttpTimeoutException e) {
            System.err.println("HTTP request timed out: " + e);
        } catch (SSLHandshakeException e) {
            System.err.println("Could not complete/verify TLS: " + e);
        } catch (IOException e) {
            System.err.println("I/O, hostname, connection, or protocol error: " + e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request was interrupted.");
        }
    }
}
```

Run:

```text
java HttpServiceProbe.java https://example.com/
java HttpServiceProbe.java http://localhost:8000/
```

With an `https://...` URL, `HttpClient` uses TLS and the default certificate/hostname verification mechanism; with `http://...`, there is **no TLS**, so `response.sslSession().isPresent()` is typically `false`. The program may still use the JVM/environment's default proxy, and results depend on the live network. `HttpResponse.sslSession()` indicates whether an SSL/TLS session is associated with the response; it does not replace evaluating business data.

**Two different timeouts:**

- `HttpClient.Builder.connectTimeout(Duration)` applies when a **new connection needs to be established**. If an existing connection is reused, the connect phase does not run again; thus this timeout does not bound the entire request. In the JDK implementation, the connection setup timeout also covers the TLS handshake.
- `HttpRequest.Builder.timeout(Duration)` sets a limit for executing the request. When exceeded, `HttpTimeoutException` is thrown; `HttpConnectTimeoutException` is a specialized case. In the JDK implementation, this duration covers until completion of the response body, if any.

Do not infer that each exception type maps uniquely to a single layer; DNS, proxy, handshake, or network errors can be wrapped inside an `IOException` or an inner cause of the exception. Inspect the **exception class, cause, and logs** before concluding.

### 6.2. How Should Body and Business Contracts Be Verified?

`BodyHandlers.discarding()` drops the content and is therefore only sufficient for observing HTTP status. For a real endpoint:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/ready"))
        .timeout(Duration.ofSeconds(8))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

boolean statusOk = response.statusCode() == 200;
boolean payloadOk = response.body().contains("\"ready\":true");
// Illustrative only: real systems should parse JSON/schema properly.
boolean ready = statusOk && payloadOk;
```

This snippet is an **extension** of the example in section 6.1 (reusing the `client` variable); `contains` merely illustrates a simple evaluation form and is **not suitable for verifying JSON in production**. Real applications should parse structured JSON, check schemas, access permissions, business error codes, and agreed dependency conditions. If an endpoint requires a token, provide proper authentication; `401` does not mean the server is "dead".

For health checks, distinguish between:

- **Liveness:** is the process running and still responsive?
- **Readiness:** is the instance ready to serve traffic (e.g., configuration loaded and required dependencies connected)?
- **End-to-end:** does a specific business flow succeed from the user/client perspective?

These three definitions are determined by the system contract. An endpoint may report liveness success while readiness fails; do not use a single HTTP result to declare every feature healthy.

## 7. Scenario Table: Pinpointing Where Failure Stops

| Scenario | DNS | TCP | TLS | HTTP/Service | Reasonable conclusion |
|---|---|---|---|---|---|
| Wrong hostname, no mapping | ❌ | Not tried | Not tried | Not tried | Check input, resolver, DNS/VPN, negative cache. |
| Valid hostname, port 443 closed | ✅ | ❌ | Not tried | Not tried | Check listener, port, routing, firewall; DNS is not the direct cause. |
| TCP open, server speaks plain HTTP on port 443 | ✅ | ✅ | ❌ | No valid HTTPS | Check scheme, port, and TLS configuration; TCP open does not mean HTTPS. |
| TCP open, certificate for a different hostname | ✅ | ✅ | ❌ name verification | No valid HTTPS request sent | Fix URL name/certificate/SNI; do not disable hostname checking. |
| Valid TLS, GET `/health` returns 404 | ✅ | ✅ | ✅ | ❌ path | Check route and endpoint contract; no need to assume DNS is broken. |
| Valid TLS, GET `/ready` returns 503 | ✅ | ✅ | ✅ | ❌ readiness | HTTP layer works, but instance reports not ready. |
| Valid TLS, API returns 401 due to missing token | ✅ | ✅ | ✅ | Auth rejected | Check authentication mechanism; do not conclude network failure. |
| HTTP 200, wrong payload | ✅ | ✅ | ✅ | ❌ business logic | Needs schema and data testing; HTTP 200 is not enough. |

The ✅ symbol in the table only describes **hypothetical observed scenarios**; it does not imply a single request necessarily repeats every step (a client may reuse connections or DNS cache).

## 8. Practical Diagnostic Workflow

When a user reports "Java API call failed":

1. **Lock down the actual target:** record the normalized URL, hostname, scheme, port, path, runtime environment, and whether a proxy is used. Do not print tokens, passwords, or sensitive data into logs.
2. **Isolate hostname resolution:** if needed, call `InetAddress.getAllByName` from the **same JVM/network** as the application. Record the IPs and timestamp; compare with DNS, VPN, container, and custom resolver configuration. Remember the JVM cache can change results over time.
3. **Isolate TCP:** try `Socket.connect` to the exact port with a timeout; if the hostname has multiple IPs, check each IP when the connection path is direct. If using a proxy, test the path **through the proxy** the application actually uses.
4. **Isolate TLS:** if HTTPS, verify the certificate trust chain, SAN/hostname, SNI, machine clock, and TLS policy. Read the handshake error to see which phase was rejected.
5. **Isolate HTTP:** send the exact method, URL, headers, and auth mechanism; observe status, redirects, and body. For `401`, `404`, `503`, read the API contract to pinpoint the cause.
6. **Evaluate service state:** confirm whether the endpoint measures **liveness**, **readiness**, or a business requirement. Determine success based on the **contract**, avoiding generic criteria like "has an IP" or "has an HTTP status".

With `HttpClient`, pooled and reused connections, redirects, proxies, and load balancing can cause two measurements from two independent tools to take different network paths. When comparing, record the configuration, timestamp, and measurement point.

## 9. Safety When Probing Services

- **Do not use DNS/reverse DNS as identity:** a hostname resolving or returning a plausible reverse name does not replace TLS certificate checks. DNS can change IPs and is easily affected by network configuration.
- **Do not disable TLS verification** to bypass certificate errors; fix the truststore, hostname, certificate, or server side. With plain HTTP connections, there is no TLS authentication protecting the data.
- **Do not blindly trust externally supplied URLs:** systems checking input URLs must validate scheme, hostname, and the **actual resolved address** to avoid unintended access to internal resources (SSRF/DNS rebinding); for redirects, re-validate the redirect target.
- **Do not probe using operations with side effects:** prefer dedicated, authorized monitoring endpoints. Do not send data-mutating requests just to test if a service is "alive".
- **Do not treat a timeout as a root cause:** a timeout is a symptom that a wait phase exceeded a threshold; it may be caused by network, proxy, slow backend, or resource exhaustion. Related logs and metrics are needed to distinguish them.

## 10. Exercises and Self-Check Questions

### Exercise 1 — Observing the Difference Between DNS and TCP

On JDK 18 or later, run `ResolveOnly.java` with `localhost`. Then run `TcpPortProbe.java localhost 8000` when you have **not started** a local server on port 8000. Explain why one check succeeds while the other can report connection refused.

If the JDK's `jwebserver` tool (Simple Web Server introduced in Java 18) is available, open another terminal and run:

```text
jwebserver -b 127.0.0.1 -p 8000
```

Continue testing:

```text
java TcpPortProbe.java 127.0.0.1 8000
java HttpServiceProbe.java http://127.0.0.1:8000/
```

Expectation: TCP connects and HTTP typically returns a response for the root URL; **there is no TLS** because `http://` is used. To avoid over-inferring, the specific status depends on the documents/files served and the local machine's configuration. Stop the server with `Ctrl+C`.

### Exercise 2 — TCP Succeeds but TLS Can Fail

Run `TlsEndpointProbe.java example.com 443` on a network that can reach that domain. Then test against a hostname/port you **are permitted to probe** that does not provide valid TLS as required. Record: how can `TcpPortProbe` give a different result from `TlsEndpointProbe`?

### Exercise 3 — Distinguishing HTTP Statuses

Using a test service you own, configure these endpoints:

| Endpoint | Illustrative expectation | Meaning |
|---|---|---|
| `GET /ready` | `200` when conditions are met, `503` when not ready | Readiness |
| `GET /not-found` | `404` | Path does not exist |
| `GET /private` without token | `401` | Missing authentication credentials |
| `GET /data` | `200` but payload has wrong schema | Business contract violation |

Use `HttpServiceProbe` to observe the status. Answer: in which scenarios do **DNS/TCP/TLS still succeed** even though the business request fails?

### Self-Check

1. Why does `InetAddress.isReachable(1000) == false` not mean `https://host:443` is broken?
2. Why does `Socket.connect(..., 2000)` not guarantee **DNS + TCP** always finishes within 2 seconds?
3. A TLS certificate has a valid trust chain, but the name in SAN differs from the URL hostname. Should the HTTPS connection be considered successful?
4. How does HTTP `401` differ from a DNS error, a TCP error, and a TLS error?
5. Why might HTTP `200` still not be enough to conclude readiness or a successful business transaction?

**Mastery criterion:** You can identify the **exact layer that succeeded/failed** in an incident report and choose a check matching the criterion that needs to be proven.

## 11. Authoritative References

- [`InetAddress` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): forward/reverse resolution and limitations of `isReachable`.
- [`InetSocketAddress` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetSocketAddress.html): constructors that can resolve hostnames and the unresolved state.
- [`Socket` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/Socket.html): `connect(endpoint, timeout)` and `setSoTimeout`.
- [`SSLParameters` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setEndpointIdentificationAlgorithm("HTTPS")`.
- [`HttpClient.Builder` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `connectTimeout` and TLS context.
- [`HttpRequest.Builder` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request timeout.
- [JSSE Reference Guide — Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): certificate validation, TLS handshake, and JSSE configuration.
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): ability to replace the resolver since Java 18; how to implement a resolver is covered in the preceding lesson in this chapter.
