# Inspecting Proxy, Bind Address, and IPv4 or IPv6 Selection on the JVM

A Java service running on Kubernetes calls `https://api.partner.example/health` and repeatedly throws `java.net.ConnectException`. Inside the same container, `curl -I` to the URL succeeds. The operations team concludes "the network is healthy, Java must have a bug." However, `curl` itself may be using `HTTPS_PROXY`, whereas the Java library does not necessarily read that environment variable. As a result, `curl` connects to **the forward proxy**, while Java attempts to go directly to the destination IP and is blocked by egress policy. The two tests share a hostname yet take **different network paths**.

Another team observes `ss -ltn` printing `127.0.0.1:8080` inside a Pod. The Kubernetes Service points to the right Pod IP and `targetPort` 8080, and DNS resolves accurately, yet requests from outside the Pod always receive connection refused. The reason: the JVM only **bound loopback** inside the Pod's network namespace; the Service cannot deliver packets into the application's `127.0.0.1`. A third scenario occurs on dual-stack networks: the service name returns A and AAAA records; the JVM/HTTP client tries IPv6 to an address with no valid path while `curl -4` passes. All three errors share TCP-level symptoms yet have distinct causes and boundaries.

This lesson belongs to the **Java Applications** chapter of module `NETWORK_TROUBLESHOOTING`. The module's overarching goal is to move from symptoms and impact scope to DNS, IP, routing, TCP, TLS, and HTTP—using measurement commands, logs, and packets to isolate causes rather than editing configs by guesswork. The direct focus here is **proxy settings, bind addresses, and JVM IPv4/IPv6 selection**.

> **Safety boundaries:** All IPs, hostnames, Services, Pods, and commands in this lesson are illustrative examples; documentation ranges `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` represent hypothetical public addresses. Investigate only authorized applications, Pods, and proxies. `jcmd`, thread dumps, system properties, environment variables, and debug logs can expose passwords, proxy credentials, tokens, or private endpoints. Never post raw output in public tickets. Do not alter `NO_PROXY`, disable mandatory proxies, enable `--insecure`, skip TLS validation, change bind addresses, or force JVM IPv4/IPv6 in production without an owner, change plan, and rollback. Even `curl`/`nc` generate live traffic; limit endpoints and frequency per granted permissions.

---

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish proxying at the **application/JVM**, **HTTP library**, OS, service-mesh/egress, and direct network path levels.
2. Compare `http.proxyHost`, `https.proxyHost`, `http.nonProxyHosts`, `java.net.useSystemProxies`, and SOCKS against `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`.
3. Explain why `curl` succeeding does not prove a Java HTTP client uses the same proxy, DNS, truststore, or IP family.
4. Inspect `ProxySelector` proxy decisions and explain the limits of testing a `ProxySelector` when a client uses its own configuration.
5. Distinguish a server's **listen/bind address** from a client's **remote address/route** and from HTTP/TLS Host/SNI.
6. Identify differences among `127.0.0.1`, `0.0.0.0`, `::1`, `::`, Pod IP, node IP, and an IP address absent from the network namespace.
7. Investigate bind configuration in Java `ServerSocket`, Spring Boot/Tomcat/Netty, and other server frameworks using **effective** configuration.
8. Explain JVM properties `java.net.preferIPv4Stack` and `java.net.preferIPv6Addresses`; distinguish address preference from IPv6 routability.
9. Observe A/AAAA records, application DNS caching, connection pooling, and the actual remote IP decision of **a real connection**.
10. Use read-only JVM, Linux/Kubernetes, and Windows diagnostics to compare listen sockets, DNS, routing, proxies, and TCP errors.
11. Classify `UnknownHostException`, `ConnectException`, `SocketTimeoutException`, `BindException`, `SSLHandshakeException`, and HTTP proxy 407/CONNECT 403 errors.
12. Build a comparison matrix matched by **exact Pod/process/JVM/client library**, IPv4-vs-IPv6, and proxy-vs-direct; draw falsifiable evidence-based conclusions.
13. Separate JVM-level failures from DNS, CNI/NetworkPolicy, firewalls, TLS, HTTP, and backend readiness.
14. Write an incident report and post-change verification plan without destroying evidence or weakening security.

## 2. Four Decisions Before a Java Request Reaches Its Destination

A Java application may make four decisions:

```text
App: GET https://api.partner.example:443/health
    |
    v
[1] HTTP client / ProxySelector
    |
    +-- DIRECT? ---------> DNS/connect to origin
    |
    +-- HTTP proxy? -----> DNS/connect to PROXY
    |                        |
    |                        +-> CONNECT origin:443 (for HTTPS tunnel)
    |                              |
    |                              +-> TLS/SNI to origin
    |
    +-- SOCKS proxy? ----> SOCKS handshake / name resolution
    |
    v
[2] DNS result/lookup (A, AAAA, local cache, proxy-side DNS)
    |
    v
[3] Address-family choice (IPv4/IPv6, library strategy)
    |
    v
[4] Socket bind/source interface, TCP route and firewall
    |
    v
TLS / HTTP / application response
```

For a **Java server**, the flow runs in reverse:

```text
Client remote IP -> Kubernetes Service/LB/Ingress/Node
                                     |
                                     v
                           Pod IP:targetPort
                                     |
                                     v
                      JVM server socket bind address:port
                                     |
                                     v
                         TLS listener / HTTP handler
```

Never use a single `ping api.partner.example` to substitute for all four decisions. Ping can pick a different IP family, ignores HTTP forward proxies, performs no TLS, and does not check server binds.

## 3. Pinning Down the Failing Flow Before Inspecting the JVM

Record at minimum:

| Attribute | Question |
|---|---|
| Process | PID, Java version/vendor, image/tag, Pod UID/namespace/node |
| HTTP client stack | JDK `HttpURLConnection`, JDK `HttpClient`, Apache HttpClient, OkHttp, Netty, gRPC, or another framework? |
| URL | Scheme, hostname, port, path, request time/ID |
| Proxy | Direct or HTTP/SOCKS proxy? What is the first-hop proxy address? |
| DNS | Who resolves hostname: JVM, native library, or proxy? A/AAAA? |
| Socket | Actual local IP:ephemeral port and **remote IP:port** |
| Failure | DNS, connect, proxy CONNECT, TLS handshake, HTTP status, or read timeout |
| Server | Listen IP:port, namespace/network mode, Service `targetPort` |
| Scope | One Pod/node, one JVM version, one destination, IPv4 or IPv6, one HTTP client? |
| Security | TLS Host/SNI, certificate trust, mTLS/AuthorizationPolicy, egress policy |

Example of **two different network paths for the same URL**:

```text
curl environment:
  HTTPS_PROXY=http://proxy.corp.example:3128
  TCP remote=192.0.2.10:3128
  CONNECT api.partner.example:443 -> 200
  TLS to api.partner.example -> OK

Java process:
  https.proxyHost unset
  HTTP client uses DIRECT
  TCP remote=203.0.113.25:443
  egress firewall -> timeout
```

Here, `curl` passing does not refute the hypothesis that the JVM direct path is blocked.

## 4. Where Proxy Selection Can Be Determined

| Layer | Example | Automatically affects all Java clients? |
|---|---|---|
| JVM system properties | `-Dhttps.proxyHost=...`, `-Dhttp.nonProxyHosts=...` | No; the client/library must honor those properties |
| Default `ProxySelector` | Picks DIRECT/HTTP/SOCKS from Java config | Only clients using the matching selector |
| Client instance | `HttpClient.Builder.proxy(...)`, Apache route planner | Does not necessarily use JVM defaults |
| Environment | `HTTPS_PROXY`, `NO_PROXY` | Many CLIs read them; **Java standard libraries do not apply all env proxies by default** |
| OS system proxy/PAC | Windows/macOS/Linux desktop settings | Depends on `java.net.useSystemProxies`, library support, and version |
| SOCKS proxy | `socksProxyHost` or per-socket `Proxy` | DNS semantics and protocol differ from HTTP CONNECT |
| Kubernetes/sidecar/egress | Envoy, iptables redirect, gateway | Can intercept **after** the JVM; app is unaware |
| Transparent corporate proxy | Network interception | Not identical to an explicit HTTP proxy |
| Load balancer/API gateway | Destination accessed by client | Not a client-side forward proxy |

**Verification method:** identify the Java client implementation and proxy decision at request time, then check the actual socket. Checking only `env | grep -i proxy` or one `-D` flag is insufficient.

## 5. Basic JVM Proxy System Properties

Common properties in Java networking:

| Property | Common purpose | Caution |
|---|---|---|
| `http.proxyHost` | HTTP forward proxy host | Used by clients honoring JVM proxy config |
| `http.proxyPort` | HTTP proxy port | Not the origin port |
| `https.proxyHost` | Proxy for HTTPS URLs | Typically goes through a CONNECT tunnel |
| `https.proxyPort` | HTTPS proxy port | Transport to proxy may be HTTP even for HTTPS origins |
| `http.nonProxyHosts` | Patterns for hosts accessed directly | Not arbitrary CIDR/regex |
| `socksProxyHost` | SOCKS proxy host | Check per-socket/client behavior |
| `socksProxyPort` | SOCKS proxy port | Default/behavior varies by JDK |
| `java.net.useSystemProxies` | Consult OS proxy settings | Support varies by OS/JDK; usually must be set at startup |

Startup pattern **for reading comprehension, not blind application in production**:

```bash
java \
  -Dhttp.proxyHost=proxy.corp.example \
  -Dhttp.proxyPort=3128 \
  -Dhttps.proxyHost=proxy.corp.example \
  -Dhttps.proxyPort=3128 \
  '-Dhttp.nonProxyHosts=localhost|127.*|*.svc.cluster.local' \
  -jar service.jar
```

Never put credentials on the command line; `ps`, thread dumps/logs, or management systems can expose them. For proxy auth, use library/policy-compliant auth mechanisms and a secret manager. These properties can be **ignored** when an HTTP client is explicitly set to `DIRECT`, uses a custom `ProxySelector`, or uses a library that ignores JVM defaults.

### 5.1. An HTTP Proxy for HTTPS Does Not Disable TLS

When a client opens HTTPS through a typical HTTP proxy:

```text
JVM --TCP--> proxy.corp.example:3128
     CONNECT api.partner.example:443 HTTP/1.1
     <-- HTTP/1.1 200 Connection Established
     [tunnel bytes]
     TLS handshake with api.partner.example using SNI and trust
     HTTP request to origin over TLS tunnel
```

`CONNECT 200` only proves the proxy accepted/established a tunnel per proxy semantics; it is **not HTTP 200 from the origin**. Certificate failures after `CONNECT` still belong to origin TLS or TLS interception/trust (if an authorized corporate proxy inspects traffic). Never skip SSL validation to "test the proxy."

## 6. Environment Variables Differ from Java System Properties

Inside a shell/container, you may see:

```bash
# Print only variable names to avoid exposing URLs with user:password
env | cut -d= -f1 | grep -i proxy

# Java invocation may use separate -D properties
# Never paste java command lines containing secrets into tickets.
```

Example:

```text
HTTPS_PROXY=http://proxy.corp.example:3128
NO_PROXY=localhost,127.0.0.1,.svc.cluster.local
JVM properties:
  https.proxyHost = (unset)
  http.nonProxyHosts = (unset)
```

Never conclude Java automatically reads `HTTPS_PROXY` simply because it exists. **Default Java `URLConnection`/`ProxySelector` does not follow a single uniform rule matching `curl`'s environment variables**; third-party HTTP client frameworks may support env vars, PAC, credentials, or overrides differently. Always verify the library and actual socket.

### 6.1. Case Sensitivity Can Differ

CLIs, OSes, and runtimes treat `HTTP_PROXY`, `http_proxy`, `HTTPS_PROXY`, and `https_proxy` differently (often for security reasons). Handling of `NO_PROXY` is also inconsistent: leading dots, wildcards, ports, CIDRs, and IPv6 literals are supported differently across libraries.

**Lesson:** never copy `NO_PROXY=a,b,c` directly into `http.nonProxyHosts` without converting and testing semantics—and vice versa.

## 7. `http.nonProxyHosts`: Bypass Patterns, Not a CIDR Allowlist

Example Java config:

```text
http.nonProxyHosts=localhost|127.*|*.svc.cluster.local|db.internal.example
```

Typically these are **hostname patterns** preventing proxy usage for matching hosts, separated by pipe `|`, supporting `*` wildcards per Java networking rules. CIDRs like `10.0.0.0/8`, arbitrary regexes, and `curl`'s `NO_PROXY` matching are not supported by default. For HTTPS across common Java networking stacks, `http.nonProxyHosts` is commonly used as well; verify for the exact JDK/client library.

Failure examples:

- Internal FQDN `orders.shop.svc.cluster.local` matches `*.svc.cluster.local` → client goes **DIRECT**.
- If the Pod lacks an egress route/DNS to the real Service, the request fails; or a proxy may be mandatory for another destination.
- Host `orders.shop.svc.cluster.local.` with a trailing dot may match differently depending on library; record the actual compared hostname.
- IP literal `10.20.4.25` does not match a domain-name pattern; do not assume identical behavior.
- `https.proxyHost` is set yet the host is excluded → request goes direct; grepping for `proxyHost` alone is insufficient.

**Safety:** Bypassing a proxy may violate egress or audit policy. Only modify exclusions with owner/security review and verify destinations individually.

## 8. HTTP CONNECT, Proxy Auth, and HTTP Statuses

Common symptoms:

| Observation | Suspect boundary | What to distinguish |
|---|---|---|
| TCP timeout to **proxy IP:port** | Client→proxy route/firewall | Does not prove origin failed |
| `407 Proxy Authentication Required` | Proxy auth | Credential/mechanism; not origin 401 |
| `403 CONNECT forbidden` | Proxy policy | Not origin app 403 |
| `CONNECT 200` then TLS fail | Origin TLS or TLS inspection/trust | Not a CONNECT error |
| Proxy returns `502/503/504` | Upstream connect/policy/timing | Does not prove origin sent that response |
| Direct TCP to origin fails | Direct route/network policy | If proxy is mandatory, deny may be expected |
| Origin returns HTTP `403` | App/WAF/origin authz | Need proxy/access logs to confirm source |
| HTTPS fails only via proxy | CONNECT, auth, TLS interception, destination allowlist | Compare both paths **only if direct test is authorized** |

The JVM may throw exceptions hiding HTTP status or surface status inside a nested cause; collect request IDs, proxy logs, and sanitized stack traces. Never conclude who generated an HTTP status code without provenance info.

## 9. `ProxySelector`: Default Logic and Per-Client Logic

In Java, `java.net.ProxySelector` is one mechanism that chooses a proxy for a URI. The default selector can read JVM proxy properties or system proxy settings when supported. However, per-client `ProxySelector` behavior can differ:

```java
// Illustrative example in a test environment: do not print tokens/headers.
URI uri = URI.create("https://api.partner.example/health");
ProxySelector selector = ProxySelector.getDefault();
if (selector != null) {
    System.out.println(selector.select(uri));
}
```

Output like `[DIRECT]` or `[HTTP @ proxy.corp.example/<unresolved>:3128]` only tells you what **the current default selector** thinks, not that all HTTP clients use it. A library with a custom client builder, route planner, connection manager, hardcoded `Proxy.NO_PROXY`, or transparent service-mesh egress can behave differently.

### 9.1. Java APIs Can Choose Proxies Per Client/Request

```java
// JDK 11+ HttpClient example in an authorized test/lab with proxy.
HttpClient client = HttpClient.newBuilder()
    .proxy(ProxySelector.of(
        new InetSocketAddress("proxy.corp.example", 3128)))
    .connectTimeout(Duration.ofSeconds(5))
    .build();
```

Compiling requires imports from `java.net`, `java.net.http`, and `java.time`. Never run in production in a way that sends requests to unauthorized origins. The constructed `HttpClient` instance itself governs policy: JVM-wide or OS-wide proxy settings may not be the final authority.

### 9.2. System Proxy/PAC Behavior Is Not Uniform Across OSes

`-Djava.net.useSystemProxies=true` can instruct Java to consult supported OS proxy settings; capabilities, PAC/WPAD handling, caching, and override precedence depend on JDK/OS/client. It is usually evaluated at JVM startup and **does not** turn every Java library into a browser. Verify via `ProxySelector` in the exact JVM/client and the real remote socket; never infer from "the browser reaches the URL too."

## 10. SOCKS Proxies and Name Resolution Differ from HTTP Proxies

SOCKS proxies can be configured via `socksProxyHost`/`socksProxyPort` or `new Proxy(Proxy.Type.SOCKS, ...)` for supporting Java networking paths. They differ from HTTP forward proxies:

- No HTTP `CONNECT host:443` handshake like an explicit HTTP proxy.
- The SOCKS client or server may resolve the hostname depending on SOCKS version/API and whether the address is already resolved.
- Java `InetSocketAddress.createUnresolved(host, port)` can keep a hostname unresolved for supporting protocols/clients; do not rely on it as a guarantee that every SOCKS stack resolves at the proxy.
- An `UnknownHostException` in the JVM can occur before connecting to SOCKS if the client resolves the origin locally.
- A successful SOCKS TCP connection does not prove origin TLS/HTTP succeeds.

Do not treat `socksProxyHost`, `https.proxyHost`, and `HTTPS_PROXY` as three ways to write the same setting.

## 11. Framework HTTP Clients Have Their Own Proxy Sources

| Client / Framework | Config sources to inspect | Good comparison check |
|---|---|---|
| `HttpURLConnection` | JVM network properties, per-call Proxy/`ProxySelector` | Connection remote proxy/origin; `nonProxy` decision |
| JDK 11+ `java.net.http.HttpClient` | Builder proxy/selector, client config | `client.proxy()` and connection behavior |
| Apache HttpClient | Route planner, `HttpHost` proxy, system-properties mode/config | Effective route planner and remote socket |
| OkHttp | `Proxy`, `ProxySelector`, `Dns`, connection pool | Request event listener/route info if enabled |
| Netty/Reactor Netty | `ProxyProvider`, event loops, resolver/transport | Channel connect target, address resolver, `remoteAddress` |
| gRPC Java | Channel transport, proxy detection/config, name resolver | Channel target/resolved addresses/CONNECT path |
| Spring Boot | Server address + underlying HTTP client builder/framework | Effective binder/client bean, not just env vars |
| Service mesh transparent proxy | Sidecar/CNI/netns redirect | Actual OS path, telemetry, and proxy policy |

API names and default modes depend on **version**. Avoid writing "Spring reads all `HTTPS_PROXY`" or "OkHttp always follows `-Dhttps.proxyHost`." First identify the exact dependency/client bean handling the request.

## 12. Java Diagnostic Snippet: Print Decisions Without Making Network Requests

Illustrative snippet for **lab/staging** or an authorized internal diagnostic tool; it opens no connections to the origin. Never add a JVM property-dump endpoint to a public production API:

```java
import java.net.*;
import java.util.*;

public final class ProxyDnsInspector {
    public static void main(String[] args) throws Exception {
        String host = "api.partner.example";
        URI uri = URI.create("https://" + host + "/health");

        // Read only non-secret flags; never dump System.getProperties().
        String[] keys = {
            "java.net.useSystemProxies",
            "java.net.preferIPv4Stack",
            "java.net.preferIPv6Addresses",
            "http.proxyHost",
            "http.proxyPort",
            "https.proxyHost",
            "https.proxyPort",
            "http.nonProxyHosts"
        };
        for (String key : keys) {
            String value = System.getProperty(key);
            System.out.println(key + " = " + (value == null ? "(unset)" : value));
        }

        ProxySelector selector = ProxySelector.getDefault();
        System.out.println("Default ProxySelector: " +
            (selector == null ? "(null)" : selector.select(uri)));

        for (InetAddress a : InetAddress.getAllByName(host)) {
            System.out.println("DNS candidate: " +
                a.getClass().getSimpleName() + " " + a.getHostAddress());
        }
    }
}
```

**Important limitations:**

- Running this class in a **fresh** JVM can produce different results from the running app JVM: flags, env vars, network namespace, DNS cache, libraries, and per-client proxy selectors differ.
- Java's default `ProxySelector` is not necessarily the selector used by `Apache HttpClient`/`OkHttp`/`Netty` in the app.
- `InetAddress.getAllByName` only shows **candidate addresses** (ordered by resolver/flags), not which IP a socket actually chose.
- Proxy hostnames can be internal infrastructure details; do not share output without control.
- Some Java clients use custom DNS resolvers or proxy-side remote DNS; `InetAddress` does not represent every request.
- Never print full `System.getenv()`/`System.getProperties()`: easily leaks proxy credentials, DB passwords, or tokens.

## 13. A Server's "Bind Address" Is a Local Address, Not a Destination

When Java creates a server socket, it must bind to a **local IP address + port** inside the process's network namespace. That address determines which interfaces/addresses the kernel can accept connections on:

| Bind value | Typical interpretation | Reachability scope |
|---|---|---|
| `127.0.0.1:8080` | IPv4 loopback | Only processes sharing the network namespace |
| `0.0.0.0:8080` | IPv4 wildcard | All local IPv4 addresses permitted by firewalls |
| `192.168.10.15:8080` | Specific local IPv4 | Only that local interface/address |
| `[::1]:8080` | IPv6 loopback | IPv6 loopback in the same namespace |
| `[::]:8080` | IPv6 wildcard | Local IPv6 addresses; IPv4-mapped acceptance depends on socket/OS |
| `10.42.1.27:8080` | Specific Pod IP | Only if that IP exists in the namespace, plus route/policy |

**Wildcard does not mean "reachable from the Internet."** If a process binds `0.0.0.0:8080` while a cloud security group, NetworkPolicy, or ingress blocks traffic, external clients still fail. Conversely, binding loopback is a **local socket restriction** that external routes or DNS cannot fix.

### 13.1. Source Bind Differs from Server Bind

A client TCP socket can set a **local source address** before connecting, e.g., pinning an ENI/source IP on a multi-homed host. Server bind is an inbound listener; client bind sets the source IP/port of an outbound connection. `java.net.BindException: Cannot assign requested address` on an outbound call can occur when a client tries to bind a source IP absent from the host—unrelated to which port a server listens on.

### 13.2. Bind Is Not HTTP Host or TLS SNI

A server can bind `0.0.0.0:8443` for TCP, yet TLS only accepts a certain SNI/certificate or HTTP virtual host. TCP connect passing does not prove TLS/HTTP will pass. Conversely, a clean DNS hostname cannot make a `127.0.0.1` listener behave like `0.0.0.0`.

## 14. Java `ServerSocket` Example: Loopback and Wildcard

An example **strictly for lab/staging** to illustrate binding:

```java
import java.net.*;

public final class BindDemo {
    public static void main(String[] args) throws Exception {
        // Test "127.0.0.1" then "0.0.0.0" in lab; never run two copies
        // on the same port simultaneously or on a production server.
        String bindIp = args.length == 0 ? "127.0.0.1" : args[0];

        try (ServerSocket server = new ServerSocket()) {
            server.bind(new InetSocketAddress(
                InetAddress.getByName(bindIp), 8080));
            System.out.println("Listening at " + server.getLocalSocketAddress());
            try (Socket client = server.accept()) {
                client.getOutputStream().write("OK\n".getBytes(
                    java.nio.charset.StandardCharsets.US_ASCII));
            }
        }
    }
}
```

When bound to `127.0.0.1`, a client in the same namespace can connect via loopback; a client on another Pod connecting to the Pod IP normally cannot reach that listener. When bound to `0.0.0.0`, the listener accepts IPv4 across local addresses, still subject to routing/firewalls.

**Never run an example listener on port 8080 in production**, as it occupies ports, exposes endpoints, or conflicts with the live service. During production investigations, **inspect existing listeners** via OS tools and server config.

### 14.1. Binding to an Unconfigured IP

Suppose a JVM attempts to bind `10.10.99.99:8080`, while the namespace only has `10.42.1.27` and loopback. Unless controlled nonlocal-bind mechanisms apply, the kernel normally rejects it:

```text
java.net.BindException: Cannot assign requested address
```

This differs from:

```text
java.net.BindException: Address already in use
```

The second error usually indicates a collision on local address/port (or other socket constraints) with an existing listener; inspect `ss -ltnp` and port ownership—never kill the listening process arbitrarily.

## 15. Framework Server Config: Spring Boot, Tomcat, Netty

In Spring Boot embedded web servers, common configuration keys:

```yaml
# Lab configuration illustration; modify only via service-owner-approved pipeline.
server:
  address: 0.0.0.0
  port: 8080
```

Some environments set `SERVER_ADDRESS` or JVM/system properties, command-line args, config profiles, or ConfigMaps. **Effective configuration** follows framework/version precedence; do not conclude from a single YAML file when run profiles or env vars may override it.

| Technology | What to verify | Pitfall |
|---|---|---|
| Spring Boot embedded Tomcat | `server.address`, `server.port`, actual connector | Management listener may be separate |
| Spring Boot WebFlux/Reactor Netty | Web server bind config, Netty server channel | Netty HTTP client proxy config is independent |
| Standalone Servlet container Tomcat | Connector `address`/`port` in server config | `localhost` may resolve differently between IPv4/IPv6 |
| Jetty/Undertow | Connector/listener host/port | An HTTP connector and HTTPS connector can bind differently |
| gRPC Java server | Netty builder/`SocketAddress`, TLS server port | gRPC channel/client target is not server bind |
| Java RMI/JMX | Bind/listen socket and advertised hostname/port | Stub address can point to the wrong network |
| Micrometer/Actuator | Management endpoint/listener | Health PASS does not prove main app port |

For instance, if the management server runs on a separate port:

```yaml
management:
  server:
    port: 9090
    address: 127.0.0.1
```

`curl http://localhost:9090/actuator/health` passing inside the container only proves the **management listener** responds, not that the main app on 8080 is reachable via Pod IP/Service. Valid `management.server.address`/port combinations also depend on Spring Boot version/config.

### 15.1. "Advertised Address" Can Differ from Bind

In RMI/JMX and some distributed protocols, a service may **listen on one address** while advertising another hostname/IP to clients for follow-up connections. `java.rmi.server.hostname` typically relates to the advertised address for remote references, not a setting binding all listeners. If initial calls pass and callbacks/secondary connections time out, inspect advertised address/port, NAT, DNS, and firewalls instead of blindly changing server binds.

## 16. Which Network Namespace Does the Socket Live In?

In Kubernetes:

```text
Node host namespace:
    node IP 192.0.2.50, kubelet, host network processes

Pod checkout namespace:
    lo = 127.0.0.1
    eth0 = 10.42.1.27
    Java process binds 127.0.0.1:8080
    Sidecar (if present) in same Pod netns can call localhost:8080

Other caller Pod:
    eth0 = 10.42.2.31
    TCP to 10.42.1.27:8080 -> cannot reach loopback-only listener
```

With standard container networking, `127.0.0.1` inside a Pod is **not** the node's loopback nor another Pod's loopback. Containers **within the same Pod** typically share a network namespace; a sidecar or health probe hitting localhost can make the server look healthy even when external clients cannot reach it.

### 16.1. Docker Host Port Publishing Does Not Fix Loopback Bind Inside

Example container bridge network:

```text
Host 0.0.0.0:18080 -> Docker published port -> container IP:8080
Java in container binds 127.0.0.1:8080
```

When port forwarding targets the container IP, a listener bound only to container loopback cannot serve traffic as expected. Do not infer from `docker ps` showing `0.0.0.0:18080->8080/tcp` that the app is listening on `0.0.0.0:8080` **inside** the container.

### 16.2. Do Not Rush to Change Bind When a Same-Pod Proxy Exists

Some architectures intentionally bind the app to `127.0.0.1` while a sidecar/ingress container in the **same network namespace** receives external traffic and forwards to localhost. In that setup, loopback binding is an **intentional security design**, not a bug. Map the gateway/sidecar path and check proxy listeners/routes before proposing a wildcard bind.

## 17. Verifying Listeners in the Real Linux Namespace

Read-only observation commands on the authorized host/container/Pod:

```bash
# TCP LISTEN, numeric ports, PID/process if authorized
ss -ltnp

# Filter to example port 8080 without altering sockets
ss -ltnp '( sport = :8080 )'

# Local addresses/interfaces
ip -br addr
ip -4 addr show
ip -6 addr show

# Check route to hypothetical client/source when return path check is needed
ip route get 10.42.2.31
ip -6 route get 2001:db8:abcd::31
```

If you see:

```text
LISTEN ... 127.0.0.1:8080
```

=> Listener is on IPv4 loopback in the **measured namespace**. If:

```text
LISTEN ... 0.0.0.0:8080
```

=> IPv4 wildcard listener, though this does not prove firewall/Kubernetes Service/TLS health.

If:

```text
LISTEN ... [::]:8080
```

=> IPv6 wildcard listener. **Do not assume it accepts IPv4 too**: dual-stack behavior depends on socket options, `IPV6_V6ONLY`, OS, and JVM runtime. Verify both address families separately from the exact source.

### 17.1. Read the Exact Process, Not a Helper Container

When running `kubectl exec` on a multi-container Pod, the default container may not be the Java app. Running `ss` in a sidecar container sees the same network namespace, yet PID namespace/capabilities differ, so process names/PIDs may be missing. Record the container, Pod UID, node, and netns context explicitly.

### 17.2. Linux May Display `tcp6` for Dual-Stack Sockets

`netstat -ltn` or `ss -ltn` displaying `tcp6 :::8080` does not automatically mean IPv4 is unavailable. Test sockets **to explicit IPv4 and IPv6 addresses** and inspect syscalls/options if needed, rather than relying solely on the `tcp6` string.

## 18. On Windows: Listeners, Addresses, and Routes

PowerShell commands to inspect network state:

```powershell
# Local addresses and TCP listening sockets
Get-NetIPAddress
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -eq 8080 } |
    Select-Object LocalAddress,LocalPort,OwningProcess

# Map PID and process, per permissions
Get-Process -Id 12345

# DNS records and network path to target
Resolve-DnsName api.partner.example -Type A
Resolve-DnsName api.partner.example -Type AAAA
Test-NetConnection api.partner.example -Port 443
```

`Test-NetConnection` does not automatically use a Java HTTP client's proxy settings and does not prove HTTPS/mTLS. On Windows, firewall profile/endpoint rules, IPv4/IPv6 routes, and service account permissions can still differ from the Java app. Do not alter `netsh interface ipv6` or Windows Firewall to test before comparing routes and actual remote IPs.

## 19. Kubernetes Service, Bind, and Endpoint Readiness

A Kubernetes Service routes to Pods via EndpointSlice/Service port translation. Basic requirements:

1. Service selector matches the right Pods (or endpoints are properly managed).
2. EndpointSlice includes the Pod address/`targetRef` with appropriate readiness.
3. `port`/`targetPort` match where the app actually listens.
4. JVM binds Pod IP or wildcard/valid sidecar proxy path.
5. CNI/NetworkPolicy, service mesh, and node dataplane permit the flow.
6. Application handles TLS/HTTP/gRPC for the right endpoint/Host/SNI.

Read-only commands:

```bash
kubectl get service checkout -n shop -o yaml
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=checkout -o yaml

kubectl get pod checkout-7d9 -n shop -o wide
kubectl get pod checkout-7d9 -n shop -o yaml

# If namespace/policy read access is authorized:
kubectl get networkpolicy -n shop
```

If a Pod is Ready yet the Service gets no response, do not assume the bind is wrong: the readiness probe might check localhost or a separate management port, EndpointSlice may point elsewhere, NetworkPolicy may block traffic, TLS may fail, or the app may bind only v6.

### 19.1. Readiness Probes Can Create False Confidence

An `httpGet` probe targeting the Pod IP usually fails if the app binds only loopback; however, an `exec` probe inside the container calling `localhost`, or a sidecar forwarding traffic, can pass. Always **read the probe definition**—never assert all Kubernetes readiness probes hit localhost or Pod IP.

### 19.2. Server Address "Correct" Yet `targetPort` Wrong

If Java listens on `0.0.0.0:8080` while Service maps `port: 80` → `targetPort: 9090`, requests still fail with connection refused or timeout. Verification must match socket 8080 against actual EndpointSlice/`targetPort` before touching `server.address`.

## 20. IPv4, IPv6, and DNS A/AAAA Are Three Separate Layers

| Component | Example | What it proves |
|---|---|---|
| DNS A | `api.partner.example -> 203.0.113.25` | Hostname has an IPv4 address candidate |
| DNS AAAA | `api.partner.example -> 2001:db8:abcd::25` | Hostname has an IPv6 address candidate |
| JVM `InetAddress` | Candidate address list/order | What the JVM resolver saw at lookup time |
| Route `ip -4 route` | IPv4 next hop/interface | IPv4 route exists (firewall/return path still needed) |
| Route `ip -6 route` | IPv6 next hop/interface | IPv6 route exists (firewall/return path still needed) |
| Socket remote address | `[2001:db8:abcd::25]:443` | One connection chose IPv6 |
| TCP connect result | Connected, refused, timeout | One specific endpoint at TCP layer |
| TLS/HTTP result | SNI/cert, 200/403/503 | Higher layer after TCP; does not prove routing |

**Having an AAAA DNS record does not mean the network has an IPv6 route.** A dual-stack A+AAAA Pod may only have IPv4 egress; a Java client preferring AAAA without proper fallback will fail while `curl -4` succeeds.

### 20.1. IPv6 Literals and Square Brackets

In URIs/HTTP:

```text
https://[2001:db8:abcd::25]:443/health
```

`[]` brackets separate the IPv6 literal from the port. `https://2001:db8:abcd::25:443` is generally invalid URI host-port syntax. With real hostnames, keep the hostname in the URL for SNI/certificate validation; connecting directly to an IP literal can cause certificate or Host mismatches.

## 21. Two JVM Properties Affecting Address-Family Selection

### 21.1. `java.net.preferIPv4Stack`

Startup example:

```bash
java -Djava.net.preferIPv4Stack=true -jar service.jar
```

On many JDKs/platforms, this instructs the JVM to use an IPv4-only socket stack for applicable Java networking APIs, potentially avoiding creating/connecting IPv6 sockets via standard Java APIs. It **does not alter DNS zones, OS routes, or egress policies**. Verify JDK/version and client network implementation; native transports can behave differently.

### 21.2. `java.net.preferIPv6Addresses`

```bash
java -Djava.net.preferIPv6Addresses=true -jar service.jar
```

This can prioritize IPv6 over IPv4 ordering in `InetAddress` when both are available, depending on JDK/platform. It **does not guarantee** requests will use IPv6 if DNS/routing/socket clients lack support; a library may apply its own multi-address attempt algorithm.

Many JDKs default to preferring IPv4 when both A/AAAA exist; however, exact defaults, OS DNS ordering, and library behavior must be verified on the live JVM. **Never assume "DNS AAAA listed first = socket is definitely IPv6."**

### 21.3. Neither Flag Is a Network Repair Switch

| Observation | What NOT to do | Right check |
|---|---|---|
| Missing IPv6 route | Force `preferIPv4Stack=true` fleet-wide immediately | A/AAAA, v6 route, actual socket, and policy |
| Broken IPv4 | Force `preferIPv6Addresses=true` immediately | IPv6 availability, DNS/server AAAA, and port |
| Server only listens v4 | Set `preferIPv6Addresses=true` arbitrarily | Bind config/local addresses/socket state |
| Server only listens v6 | Disable IPv6 blindly | `IPV6_V6ONLY`/JVM socket options, v4/v6 probes |
| Stale DNS cache | Mass-restart JVMs | Cache TTL, app resolver, connection pool |

Changing JVM flags can affect **every network connection in the process**, including databases, DNS, management endpoints, client/server sockets, and service discovery. Change only with an owner, rollback, and compatibility tests.

## 22. Java DNS Cache: Record Changes While Process Keeps Old IP

`InetAddress` can cache both successful and failed resolution results. TTL depends on security properties, runtime/version, and environment:

- `networkaddress.cache.ttl`: positive lookup cache TTL in Java security networking.
- `networkaddress.cache.negative.ttl`: TTL for failed lookups (negative cache).
- Some vendors have implementation-specific aliases like `sun.net.inetaddr.ttl`; do not treat them as portable public APIs.
- The `networkaddress.cache.*` keys are **Java security properties**, not guaranteed to take effect via `-Dnetworkaddress.cache.ttl=...` as ordinary system properties.
- An HTTP client with a **connection pool** can keep using old sockets/IPs after TTL expiry; DNS cache expiration does not replace live connections.
- A client with its own DNS resolver (Netty, OkHttp custom `Dns`) may ignore `InetAddress` cache/TTL completely.

### 22.1. Separating Current Records from Selected Sockets

Example:

```text
10:00 DNS returns A=203.0.113.25, AAAA=2001:db8:abcd::25
10:01 Java connection pool established to 203.0.113.25
10:05 DNS changes A to 203.0.113.26
10:06 dig returns 203.0.113.26
10:06 Java pool may still reuse 203.0.113.25
```

Here, `dig` returning the new IP does not prove "the JVM is resolving wrong." Inspect actual remote socket IP, connection reuse/pool lifetime, and the library's DNS resolver/cache. Never restart all Pods to clear cache without evidence and a change plan.

## 23. How Does an HTTP Client Choose Between A/AAAA?

Some libraries try addresses in the order returned by the resolver; others implement retries/fallback or strategies akin to *Happy Eyeballs* (trying both address families to cut delay) depending on version/transport. Never assume **every Java client** implements RFC 8305 or that `InetAddress.getAllByName` determines the final remote socket.

Measurement workflow:

1. Identify the exact HTTP client/Netty transport and version.
2. Record DNS A/AAAA/TTL results and resolver runtime.
3. Read JVM IPv4/IPv6 preference flags and OS routes/interfaces.
4. Record the **remote address** on succeeding/failing connection attempts, not just the candidate list.
5. Inspect actual TCP SYNs (v4 or v6), fallback attempts, and timings.
6. Check proxy decisions: if proxied, the JVM may only connect to the **proxy's** IPv4/IPv6, not the origin's.
7. Verify TLS Host/SNI and HTTP outcome after TCP.

An HTTP client using SOCKS/forward proxies may hand the hostname to the proxy to resolve; in that case, origin DNS and **proxy→origin** IP family cannot be inferred from the client JVM's DNS lookup.

## 24. Testing IPv4 and IPv6 Independently

From the **exact network namespace** of the authorized workload:

```bash
# DNS candidates (OS resolver behavior may differ from JVM)
getent ahostsv4 api.partner.example
getent ahostsv6 api.partner.example

# Per-family route to a specific IP
ip -4 route get 203.0.113.25
ip -6 route get 2001:db8:abcd::25

# On an authorized endpoint, use curl to isolate address family.
curl -4 --verbose --connect-timeout 5 --max-time 15 \
  'https://api.partner.example/health'
curl -6 --verbose --connect-timeout 5 --max-time 15 \
  'https://api.partner.example/health'
```

**Crucial:** `curl -4/-6` primarily constrains the family of **the address `curl` directly connects to**. If an explicit proxy is used, `-4`/`-6` may apply to the **proxy hostname**, without testing which family the proxy uses to resolve the origin. Record proxy presence, actual remote TCP IP, and proxy logs. Never disable a mandatory proxy just to measure a direct path.

`getent`/`curl` also differ from the JVM in resolver/caching; their results are **OS/client controls**, not proof of Java's selection.

### 24.1. TCP Family Checks Do Not Replace TLS Checks

A TCP probe to `203.0.113.25:443` or `[2001:db8:abcd::25]:443` checks connectivity at TCP; when HTTPS requires hostname/SNI, preserve the URL hostname or use controlled resolution overrides. Never treat `curl -k` as a TLS pass.

## 25. Proxies and IPv4/IPv6 Must Be Evaluated Together

Four easily confused paths:

```text
A. JVM DIRECT via IPv4:     JVM -> 203.0.113.25:443
B. JVM DIRECT via IPv6:     JVM -> [2001:db8:abcd::25]:443
C. JVM HTTP proxy via v4:   JVM -> 192.0.2.10:3128 -> origin
D. JVM HTTP proxy via v6:   JVM -> [2001:db8:feed::10]:3128 -> origin
```

In C/D, the **client→proxy IP family** is independent of **proxy→origin**. A passing `curl -6` via an IPv6 proxy does not prove the origin is IPv6-reachable from the workload; the proxy may reach the origin over IPv4. Conversely, the client JVM may hit `Network is unreachable` trying IPv6 to the proxy even if the origin only has an A record.

Full measurement table:

| Test | Client remote socket | Proxy→origin | Maximum conclusion |
|---|---|---|---|
| Java direct v4 | `203.0.113.25:443` | None | JVM→origin v4 path |
| Java direct v6 | `[2001:db8:abcd::25]:443` | None | JVM→origin v6 path |
| Java via proxy v4 | `192.0.2.10:3128` | Yes, needs proxy logs | JVM→proxy v4 path |
| Java via proxy v6 | `[2001:db8:feed::10]:3128` | Yes, needs proxy logs | JVM→proxy v6 path |

Do not judge success or firewall blocking against the origin IP when **the client never opened a socket to the origin**.

## 26. Classifying Java Errors by Layer, Not by a Single Exception String

| Java exception / response | Priority indicator | What to verify |
|---|---|---|
| `UnknownHostException` | Host did not resolve on current resolver path | FQDN, DNS server/cache, proxy DNS location |
| `UnresolvedAddressException` | Socket API received an improperly unresolved address | Client resolver/proxy type and remote target |
| `ConnectException: Connection refused` | TCP SYN received RST/reject or endpoint not listening | Remote IP:port, backend listener, firewall reject |
| `ConnectException: Connection timed out` or `SocketTimeoutException` on connect | SYN did not complete within timeout | v4/v6 route, firewall, proxy/target IP, SYN captures |
| `NoRouteToHostException` | Route/host unreachable or ICMP reject on path | IPv4/v6 route, CNI, gateway, local policy |
| `SocketException: Network is unreachable` | No route/matching family capability | `ip -4/-6 route`, actual selected address |
| `BindException: Cannot assign requested address` | Source/server bind IP absent or nonlocal bind disallowed | Local addresses, source bind config, netns |
| `BindException: Address already in use` | Local port/address collision | Existing LISTEN sockets, PID |
| `SocketTimeoutException: Read timed out` | Connect may have succeeded; data wait expired | Proxy/origin response, TCP bytes, app latency |
| `SSLHandshakeException` | TLS cert/SNI/ALPN/protocol/auth issue | Certificate chain, TLS logs, proxy interception |
| HTTP `407` | Forward proxy auth | Proxy credentials/mechanism, status provenance |
| HTTP `403` | Could be proxy CONNECT deny or origin/WAF deny | HTTP stage, CONNECT vs app response |
| HTTP `502/503/504` | Proxy/gateway/backend | Response flags, origin health, request ID |

**Caution:** how exceptions wrap inside `ExecutionException`, `CompletionException`, Reactor/Netty errors, or gRPC statuses depends on the library. Never just regex for `timeout` to declare root cause. Inspect **the root cause chain**, remote IP:port, timestamp, phase (DNS/connect/TLS/read), and packets/logs.

### 26.1. "Connection Refused" Does Not Mean Java Bound Wrong

When Java acts **as client** and is refused, the remote listener may be closed, Service `targetPort` wrong, firewall set to REJECT, or proxy refusing TCP. When Java acts **as server** and `BindException` occurs, *that* is a local listener/socket bind failure. Separate client vs server roles before changing configuration.

### 26.2. Fast/Slow IPv6 Failure Falling Back to IPv4 Looks Like High Latency

If AAAA is tried first and IPv6 times out for several seconds before the HTTP client falls back to A, total connect latency climbs even when the final HTTP status is 200. Another client with Happy-Eyeballs-style racing may avoid that delay. Measure **each attempt and selected address**, rather than inferring from final HTTP status.

## 27. Inspecting Running JVMs: Version, PID, and Flags

Read-only commands on **the exact host/container/Pod**:

```bash
# JVM version if java binary exists in container
java -version

# Java processes if JDK tools exist and permissions allow
jcmd -l

# JVM startup arguments. MAY CONTAIN SECRETS on command line.
jcmd 12345 VM.command_line

# System properties. MAY CONTAIN PASSWORDS/TOKENS.
# Never dump full output into shared tickets/logs.
jcmd 12345 VM.system_properties
```

**Do not** run property/command-line dumps in sensitive environments without authorization and source-side filtering/redaction. Instead of posting full output, extract **only relevant safe names and values** per runbook, e.g., `java.net.preferIPv4Stack` and `java.net.preferIPv6Addresses`, and verify whether runtime changes occurred.

Uncertainties:

- `jcmd` requires matching user/permissions; slim JRE/JDK containers may omit it.
- PIDs seen from the host differ from PIDs inside a container; match the exact namespace.
- Absence of `-Dhttps.proxyHost` on the command line **does not prove** `System.setProperty(...)` never ran or the library has no separate proxy config.
- Shell `java -version` may differ from the binary running the app; prioritize process-specific executable/version/image.
- `jcmd VM.system_properties` is a snapshot at inspection time, not proof of the proxy decision on a request 20 minutes ago.
- Dynamic property updates may not alter native/OS proxy selectors or address-family behavior latched at startup.

### 27.1. JFR, Thread Dumps, and Debug Logging

Java Flight Recorder (JFR) can help observe socket reads/writes, TLS handshakes, and thread activity depending on JDK/config. JDK HTTP clients or frameworks expose their own metrics/logs/event listeners. However, enabling recordings or verbose debugging adds overhead and can expose endpoints/headers/credentials.

If observability is not already enabled, prioritize **app request IDs, client route metrics, OS socket states, and proxy logs**. Avoid turning on `javax.net.debug=all` or logging HTTP headers/secrets across production without security approval.

## 28. OS Socket Exists While JVM Logs a Different URL: Do Not Equate Them

Example:

```text
JVM process PID 1:
  listener 0.0.0.0:8080
  outbound client via HTTP proxy 192.0.2.10:3128

App logs:
  HTTP request https://api.partner.example failed

ss -ntp (same Pod):
  ESTAB 10.42.1.27:51872 -> 192.0.2.10:3128
```

That socket is **client→proxy**, not a direct connection to origin `203.0.113.25:443`. Investigators must correlate PID/connection time with proxy CONNECT/request ID. An `ESTABLISHED` socket could also be a keep-alive connection from another request; never conclude from an untimestamped snapshot.

### 28.1. Read-Only Socket Evidence Examples

```bash
# TCP socket snapshot on the exact host/netns
ss -tnp

# Dedicated listener on port 8080
ss -ltnp '( sport = :8080 )'

# If authorized, inspect connections to proxy port 3128
ss -tnp '( dport = :3128 )'
```

`ss` output may omit PIDs without privileges, and very short-lived connections may vanish before snapshot capture. In those cases, use app/client metrics or bounded packet captures rather than high-frequency polling loops.

## 29. Bounded Packet Capture to Distinguish Client→Proxy vs Client→Origin

On an authorized host/Pod and exact interface:

```bash
# TCP to explicit proxy (proxy IP is illustrative)
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'host 192.0.2.10 and tcp port 3128'

# TCP to IPv4 origin if designed direct:
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'host 203.0.113.25 and tcp port 443'

# IPv6 TCP to origin if designed direct:
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'ip6 and host 2001:db8:abcd::25 and tcp port 443'
```

Never capture full HTTPS payloads or headers containing tokens; configure privacy-safe BPF filters at the right point and bound the capture. TCP SYN/ACK/RST reveal network boundaries; captures inside a Pod with a sidecar/eBPF proxy may show only the app→proxy leg or a different node path.

### 29.1. How to Read SYN/RST/Timeout

| Packet observation | Suspect direction | Next evidence needed |
|---|---|---|
| No SYN at client | DNS/proxy choice/app never connected/wrong capture filter | Socket/event logs, right interface |
| SYN to proxy, proxy returns RST | Proxy port/listener/firewall reject | Proxy logs and policy |
| SYN to v6 origin, no SYN-ACK | IPv6 route/security/remote listener | v6 route, server capture/counters |
| SYN to v4 origin, receives SYN-ACK | IPv4 TCP path works | TLS/HTTP or app data reading |
| Client gets immediate RST | Remote host/proxy/firewall reject | Identify RST origin |
| TCP connect succeeds, TLS alert | TLS/inspection/SNI/cert | TLS logs, peer handshake |
| HTTP 407 after TCP | Proxy auth | Proxy status/error logs |

Seeing no SYN does not prove Java never opened a socket if capture missed the netns/interface/offload or traffic traversed a UNIX domain socket/sidecar redirection.

## 30. Tools Changing the Path Break Control Comparisons

The tests below are **not equivalent**:

```text
A. curl URL (env HTTPS_PROXY present)
B. curl -4 URL (proxy may be contacted via IPv4)
C. curl -6 URL (proxy may be contacted via IPv6)
D. Java HttpURLConnection with https.proxyHost
E. Java JDK HttpClient with per-client ProxySelector
F. Java Netty HTTP client with custom resolver/proxy
G. Java application calling localhost management endpoint
H. Java application calling external Service via Kubernetes DNS
```

If A passes while D fails, you still do not know whether the difference lies in HTTP library, TLS truststore, or proxy auth. Build a **condition matrix** holding other variables constant:

| Test | Client/Process | Proxy chosen | Remote socket | DNS/IP family | TLS/HTTP |
|---|---|---|---|---|---|
| A | curl (same Pod) | Env proxy | Proxy IPv4 | Proxy A | CONNECT 200 + origin 200 |
| B | Java app | DIRECT | Origin IPv6 | AAAA | TCP timeout |
| C | Java app after config validation | Approved proxy | Proxy IPv4 | Proxy A | Pending |
| D | Java app second Pod | Approved proxy | Proxy IPv4 | Proxy A | PASS |

Mark `PASS` only when actually measured. Never push a config edit for C into production merely to fill a test row.

## 31. Distinguishing "Bind Succeeded" from "Service Is Reachable"

A Java server can:

- Bind `0.0.0.0:8080` while cloud SG/NetworkPolicy blocks inbound traffic.
- Bind `127.0.0.1:8080` and receive traffic cleanly via a **localhost sidecar proxy** by design.
- Bind `[::]:8080` supporting both v4/v6 on one Linux/JDK, yet only v6 on another environment.
- Bind the right Pod IP while Service `targetPort` points to another port.
- Bind the right listener while rejecting client mTLS certificates.
- Bind and pass TLS while the backend app returns HTTP 503.
- Start only management listener 9090 while main server 8080 failed to start.
- Return healthy on localhost while the Service EndpointSlice is not Ready.

Therefore, verify **listener address → Service EndpointSlice/`targetPort` → TCP path → TLS/HTTP**; never declare "bind is fine" from a single server log line `Started on port 8080`.

## 32. Partial Bind Failure After Changing to IPv6 Address

Example startup config:

```text
server.address=::1
server.port=8080
Service target IP=10.42.1.27 (IPv4 Pod)
Readiness probe from same Pod uses localhost
```

The server listens only on IPv6 loopback `::1`; clients hitting the IPv4 Pod IP cannot reach it. `localhost` may resolve A/AAAA and choose different families across JVM/OS, allowing one `curl localhost` to pass while other callers fail.

**Proper check:** inspect `ss -ltnp` and `ip -4/-6 addr` inside the Pod, and probe `127.0.0.1:8080`, `[::1]:8080`, and Pod IPv4/IPv6 separately on authorized endpoints. Never toggle JVM flags to force IPv4 before knowing what the app actually bound.

## 33. Dual-Stack Containers: Addresses May Exist Without Routes

A Pod having both IPv4+IPv6 addresses or `ip -6 addr` showing a link-local address does not mean it has an IPv6 route to the Internet or partners:

- Pod has only link-local IPv6, no global/default route.
- CNI supports dual-stack Services while IPv6 egress is blocked by policy.
- NAT64/DNS64 in the network routes traffic through a translator; architecture must be known.
- Cloud egress gateway has IPv4 only, while the JVM attempts external AAAA records.
- Proxy hostname has an AAAA record, yet the proxy's IPv6 listener is disabled.
- Mesh sidecar intercepts only certain protocols/ports in its implementation.
- DNS returns an AAAA with an internal address unreachable from that namespace.

**Do not enable IPv6 on nodes or reconfigure CNI** based on a single Java exception; involve the network/platform owner and evaluate security/route coverage.

## 34. IPv4-Mapped IPv6 Addresses and `bindv6only` Errors

On dual-stack systems, IPv4 can appear in some socket paths as IPv4-mapped IPv6 addresses like `::ffff:192.0.2.25`. This does not turn an IPv4 origin into a "true IPv6 service." OSes expose the `IPV6_V6ONLY` socket option; Linux also has `net.ipv6.bindv6only`, while Java/socket libraries can configure per-socket options depending on platform.

**Operational rule:** never alter node sysctls to fix a single Java listener; inspect socket states, test v4/v6 separately from the exact namespace, and verify Java flags and framework bind config. Correlate actual TCP SYNs before concluding wildcard `[::]` "covers everything."

## 35. Proxy Bypass Can Violate Security Policy, Not Optimize Connectivity

An organization may mandate outbound HTTP(S) through a proxy for destination control and logging. When a Java client's direct path times out while proxied `curl` passes, the two paths have **different policies**. Suggesting editing `NO_PROXY` or `http.nonProxyHosts` to bypass the proxy can break a security boundary.

Direct tests are permitted only with explicit approval, safe endpoints, and no token/PII exposure. Usually, sufficient verification requires confirming:

1. Java runtime/client config resolves to `DIRECT`.
2. Actual connection attempts target the origin IP:443.
3. Corporate egress policy mandates the proxy and logs/routes confirm direct traffic is denied.
4. Reaching the **proxy endpoint** (per authorized test) has a working TCP/TLS path.

The owner then fixes the Java HTTP client proxy config/secrets/auth properly—never widen default egress to permit bypasses.

## 36. Sixteen-Step Consolidated Workflow

1. **Pin down the request:** app/Pod/PID, URL, actual failure exception, timestamp, client library/version.
2. **Verify the exact process:** Java executable/JDK version, Pod network namespace, image/env/config sources.
3. **Separate client-side vs server-side:** Outbound connect failing or inbound bind/listener failing?
4. **Document proxy design:** Direct allowed or mandatory proxy, PAC/OS settings, sidecar/egress gateway.
5. **Read effective proxy config:** JVM `-D`, client builder/route planner, env vars, `nonProxy` semantics.
6. **Record proxy choice for the real URI:** `ProxySelector`/client logs + actual remote socket IP:port.
7. **If server-side:** read listener IP:port, actual Pod IP, `targetPort`, EndpointSlice, and readiness.
8. **Read JVM IPv4/IPv6 preferences:** startup flags, address resolver/client strategy.
9. **Capture DNS candidates:** A/AAAA, search domains, TTL, cache; note proxy-side remote DNS.
10. **Inspect per-family interfaces/routes:** `ip -4/-6 addr/route`, netns, and CNI policy.
11. **Trace actual TCP attempts:** SYN to proxy/origin, IPv4/IPv6, refused/timeout.
12. **Check proxy CONNECT/auth:** proxy 407/403, CONNECT 200, proxy logs, and origin response.
13. **Verify TLS/HTTP separately:** SNI/cert/truststore, mTLS/HTTP status, backend request ID.
14. **Run controlled comparison tests:** same Pod, same user, no policy changes, record all differences.
15. **Write falsifiable hypotheses:** what proves/disproves wrong proxy, bind, family, and alternative causes?
16. **Hand off to owner and post-verify:** config change via pipeline, rollback, test IPv4/IPv6, proxy path, TLS/HTTP, and other workloads.

**Prefer read-only tests; never restart apps arbitrarily** to "clear cache" or flip proxy/bind/IPv4 before knowing the exact root cause.

## 37. Hypothesis → Falsification Matrix

| Hypothesis | Prediction | Falsifying evidence |
|---|---|---|
| JVM skips required proxy | Java remote socket hits origin; curl hits proxy | Java client selects proxy properly and CONNECT completes |
| `http.nonProxyHosts` accidentally excludes host | URI hostname matches DIRECT pattern | Effective client route goes to proxy |
| JVM proxy auth fails | Proxy 407 / app exception | Proxy auth succeeds and failure comes from origin |
| HTTPS CONNECT denied by policy | Proxy 403 CONNECT | CONNECT 200 + TLS handshake proceeds |
| Server binds loopback | `ss` shows `127.0.0.1:port`, Pod IP fails | Socket binds wildcard/Pod IP and inbound SYN reaches app |
| Service `targetPort` mismatch | `targetPort` differs from listener | Service/EndpointSlice `targetPort` matches |
| Missing IPv6 route | Java picks AAAA, v6 route absent, SYN fails | Java connects over IPv4 or v6 TCP establishes |
| `preferIPv4Stack` breaks v6-only target | Java runtime is v4-only, origin only has AAAA | Client successfully opens a v6 TCP socket |
| Stale DNS cache | Java keeps old remote IP while DNS has new IP | App new connections use the new IP |
| Proxy resolves origin DNS | Client connects to proxy; proxy logs origin lookup | Java opens direct origin socket using local resolver |
| RMI/JMX advertises wrong IP | Initial TCP passes, callback hits wrong IP | Stub/client points to reachable address |
| Bind right, NetworkPolicy blocks | Listener wildcard, source SYN blocked | Source packet reaches listener and TCP establishes |
| Wrong TLS truststore | TCP/CONNECT pass, `SSLHandshakeException` | TLS establishes and app returns HTTP error |
| "curl PASS proves Java OK" | Both clients share path/TLS/resolver | Proxy/client/family differ, so not equivalent |

For every hypothesis, record **source IP, remote socket IP, protocol family, and timestamp**. Where observations are missing, mark `unverified` rather than guessing.

## 38. Practice Case A — curl Passes via Proxy, JVM Fails Going Direct

**Symptom:** Inside the same Pod, `curl https://api.partner.example/health` receives HTTP 200, while Java `HttpURLConnection` hits connect timeout.

**Simulated data:**

```text
Pod env: HTTPS_PROXY=http://proxy.corp.example:3128
curl remote: 192.0.2.10:3128, CONNECT 200, origin HTTP 200
Java properties: https.proxyHost unset
Java socket remote: 203.0.113.25:443, TCP SYN retries
Egress design: external HTTPS must use corporate proxy
```

**Analysis:** The two clients take different paths. Java's standard client does not automatically apply `curl`'s `HTTPS_PROXY`, so direct egress being denied by policy may be expected behavior.

**Check:** Inspect effective Java client `ProxySelector`/route, socket 5-tuple, egress firewall logs, and proxy policy; never open direct egress. The owner configures the proxy on the Java library per approved design, preserving TLS verification and auth.

## 39. Practice Case B — JVM Has `https.proxyHost` Yet Client Still Goes Direct

**Symptom:** Startup flags include `-Dhttps.proxyHost=proxy.corp.example`; network trace shows Java connecting straight to the origin.

**Possibilities:** The client uses `Proxy.NO_PROXY`/a custom route planner, its own `ProxySelector`, or a separate Netty connector; or the hostname matches `http.nonProxyHosts`. Presence of `https.proxyHost` **does not force every client** through the proxy.

**Check:** Identify HTTP library + instance config, per-request proxy choice, pattern matcher, and actual socket. Do not disable firewalls or restart to "reapply `-D`" before verifying whether the client reads that flag.

## 40. Practice Case C — `nonProxyHosts` Unintentionally Skips the Proxy

**Context:** `http.nonProxyHosts=localhost|*.internal.example`, yet `api.internal.example` must go through an inspection proxy. JVM matches direct; no egress route to the private address exists.

**Analysis:** The wildcard hostname directly instructs Java to skip the proxy per client mechanics. Alternatively, the target might be meant to go direct under another architecture; confirm the owner's requirement.

**Check:** Record input URI, matching pattern, selected `ProxySelector`, actual remote socket, and security allowlist. Never clear `NO_PROXY=` or force direct/proxy fleet-wide during investigation.

## 41. Practice Case D — CONNECT 407 Due to Proxy Authentication

**Data:** TCP to proxy `192.0.2.10:3128` establishes; HTTPS request receives `407 Proxy Authentication Required`, with no TLS handshake to origin.

**Analysis:** Failure occurs during forward-proxy authentication, **before reaching origin**. Credentials, token, proxy auth scheme, or identity policy may be wrong; do not blame the origin's TLS certificate.

**Check:** Proxy access logs by client/request ID, auth mechanism, and approved credential rotation. Never paste `Proxy-Authorization` headers into logs/tickets, and never bypass the proxy to test without authorization.

## 42. Practice Case E — CONNECT 200 Yet TLS Fails

**Data:** Proxy returns HTTP 200 for CONNECT, then Java throws `SSLHandshakeException: PKIX path building failed`. `curl` uses OS CA trust and passes.

**Analysis:** TCP/CONNECT succeeded; the difference may be **Java truststore**, certificate chain, corporate CA TLS inspection, or hostname validation. `curl` and the JVM use separate stores.

**Check:** Verify peer cert/issuer/SAN, JVM truststore/CA policy, library TLS config, and SNI. Never use a trust-all `SSLContext` or disable hostname verification.

## 43. Practice Case F — Spring Boot Binds Loopback Inside a Pod

**Symptom:** `kubectl exec` into Pod, `curl localhost:8080` passes; Service `checkout.shop:80` times out/refused.

**Evidence:**

```text
Spring effective server.address=127.0.0.1
ss -ltnp: 127.0.0.1:8080 LISTEN
Pod IP: 10.42.1.27
Service targetPort: 8080
No intermediate sidecar loopback forwarding intended
```

**Analysis:** The listener accepts only loopback inside the Pod; Service traffic arriving at the Pod IP cannot reach it. Still inspect EndpointSlice and packet paths to rule out other service dataplane issues.

**Check:** Read-only bind/Pod addr/Service spec and bounded TCP probe. Owner updates server bind to approved Pod IP/wildcard through the release pipeline with security review and rollback.

## 44. Practice Case G — Sidecar Makes Loopback Binding the Intended Design

**Context:** App binds only `127.0.0.1:8080`, while an Envoy sidecar in the same Pod accepts inbound traffic on another listener and forwards to `localhost:8080`. Calls via the Service through the proxy succeed.

**Analysis:** Not every loopback bind is a mistake. Inspect network namespace, sidecar traffic redirection, proxy listeners, EndpointSlice, and request flow. Switching the app to `0.0.0.0` could unnecessarily expand exposure.

**Check:** Proxy access logs + app listener/flow; keep the architecture if policy dictates the app must not accept direct network traffic.

## 45. Practice Case H — Server Listens Only on IPv6 Loopback

**Data:** `ss -ltnp` shows `[::1]:8080`. Inside the Pod, `curl http://[::1]:8080` passes; `curl http://127.0.0.1:8080` fails, and calling the Pod IPv4 fails too.

**Analysis:** This is an IPv6 loopback bind, not a wildcard. The JVM/framework may have resolved `localhost` to `::1` per mode/config. Check `server.address`/`SocketAddress`/flags before changing. Do not assume having IPv6 automatically maps IPv4.

## 46. Practice Case I — `tcp6` Wildcard Yet IPv4 Still Passes

**Data:** `ss -ltn` displays `tcp6 :::8080`. A technician claims the app "only supports IPv6," yet probes to `127.0.0.1:8080` and Pod IPv4:8080 succeed.

**Analysis:** Socket `[::]` can be dual-stack depending on OS/socket option/JDK. The label `tcp6` is insufficient to declare IPv4 unavailable. Capture **v4/v6 probe results** and socket config as evidence; do not change `preferIPv4Stack` on a healthy system.

## 47. Practice Case J — JVM Picks AAAA, IPv6 Route Is Missing

**Symptom:** Java hits connect timeout / `Network is unreachable` to `[2001:db8:abcd::25]:443`; from the same Pod, `curl -4` to the API passes.

**Evidence:** DNS has A and AAAA; JVM/client logs show remote IPv6; `ip -6 route get` shows no valid route or NetworkPolicy blocks v6; v4 route works.

**Analysis:** Family choice/route mismatch. Do not call it a "Java DNS bug" or recommend deleting AAAA records domain-wide. Network owner confirms v6 support/egress design; app owner reviews client fallback and JVM flags per change policy.

## 48. Practice Case K — `curl -6` Through Proxy Does Not Prove Origin IPv6

**Context:** `curl -6 https://api.partner.example` passes, so the team concludes the origin is reachable over IPv6. Yet `HTTPS_PROXY` is enabled; `curl`'s remote TCP is proxy IPv6 `[2001:db8:feed::10]:3128`, and the proxy connects to the origin over IPv4.

**Analysis:** `-6` may only force IPv6 **to the proxy**, never touching origin IPv6. You need proxy logs/remote origin IP to confirm the second leg—do not infer from client-side DNS AAAA.

## 49. Practice Case L — `preferIPv4Stack=true` Against an IPv6-Only Origin

**Data:** Hostname has only AAAA/v6 endpoint; JVM starts with `java.net.preferIPv4Stack=true`; standard Java socket paths fail to connect. A native v6 CLI on the same host passes.

**Analysis:** The flag can restrict the JVM's ability to use IPv6 while the OS still supports it. Before removing the flag, verify the app/network/libraries truly support IPv6, check IPv4 dependencies, and scope the change.

## 50. Practice Case M — DNS Changes IP, Java Connection Pool Keeps Old Destination

**Data:** `dig` returns new A `203.0.113.26`; Java app still holds an established socket to `203.0.113.25`, failing once the old backend stops accepting requests.

**Analysis:** Could be connection pool reuse, `InetAddress` cache TTL, custom resolver, or application caching the old IP. Testing new DNS from a shell does not prove the JVM still resolves the old IP on new requests.

**Check:** Inspect remote socket/IP, pool connection lifetime/idle metrics, and app resolver config against DNS TTL. Do not run mass rolling restarts before the owner assesses risk.

## 51. Practice Case N — Management Health Passes While Main Listener Fails

**Context:** Actuator on `127.0.0.1:9090` returns 200; the main REST app port `8080` is missing from `ss -ltnp` due to an initialization failure.

**Analysis:** "Health PASS" applies only to that separate endpoint. Inspect effective main server config, startup/error logs, listen sockets, and Kubernetes probe kind/port. Never alter network policy just because the health dashboard is green.

## 52. Practice Case O — Wrong Pod IP Bind After Network Change

**Data:** Java server attempts to bind `10.42.1.27:8080`, yet the new Pod has IP `10.42.2.31`; startup throws `BindException: Cannot assign requested address`.

**Analysis:** App hardcoded an IP absent from the current netns. This is a **local bind error**, not DNS/peering. Resolution requires owner approval to bind wildcard/hostname matching architecture or inject Pod IP cleanly—never hack iptables.

## 53. Practice Case P — Port 8080 Already Occupied by Another Process

**Data:** JVM starts listener `0.0.0.0:8080` and throws `BindException: Address already in use`. `ss -ltnp` shows a PID/sidecar or old app process already listening on the same socket.

**Analysis:** Port collision inside the namespace, not an IPv4 routing error. Verify ownership/container lifecycle, reuse semantics, and deployed config. Never `kill -9` a production process just to "free the port" without owner approval.

## 54. Practice Case Q — Java Client Uses Proxy While `NoProxy` Matcher Diverges

**Context:** Internal zone sets `NO_PROXY=.svc.cluster.local,10.0.0.0/8` for curl; Java client configures `http.nonProxyHosts=*.svc.cluster.local`, so requests to IP literal `10.40.8.15` still hit the proxy.

**Analysis:** Hostname patterns are not CIDRs, and hostnames differ from IP literals; custom framework matchers may also apply their own rules. Verify the URI host passed in, active rules, selected proxy, and security intent. Never copy `NO_PROXY` lists into the JVM assuming equivalence.

## 55. Practice Case R — Java Socket Binds Right Yet NetworkPolicy Blocks Inbound

**Data:** JVM listens on `0.0.0.0:8080`, EndpointSlice is Ready pointing to the right Pod IP, yet a caller Pod in another namespace hits SYN timeout; a default-deny ingress policy permits only certain labels.

**Analysis:** Binding is proper, while Kubernetes NetworkPolicy/CNI is the failing boundary. Inspect exact source/dest labels, policy selectors, namespace, port, direction, and flow logs. Only the owner adds a scoped allow rule—never open all namespaces/ports.

## 56. Self-Check Exercises With Answers

### Exercise 1 — `HTTPS_PROXY` Exists: Does Java Definitely Use the Proxy?

**Answer:** No. Java networking APIs and HTTP libraries have no universal rule automatically reading `HTTPS_PROXY` like curl. Verify client library, JVM properties, `ProxySelector`/client proxy config, and actual remote socket.

### Exercise 2 — `https.proxyHost` Is Set Yet Java Goes Direct: What to Check?

**Answer:** Per-client proxy overrides, custom route planners, `http.nonProxyHosts`, active `ProxySelector`, and request URI host. A `-D` flag does not compel every library to follow it.

### Exercise 3 — Can `http.nonProxyHosts` Be Written Identically to `NO_PROXY`?

**Answer:** Not by default. Java commonly uses `|`-delimited patterns; `NO_PROXY` typically uses commas with tool-specific CIDR/leading-dot/port semantics. Test with the exact client and hostname.

### Exercise 4 — Does `http.nonProxyHosts=10.0.0.0/8` Guarantee Proxy Bypass for `10.20.4.25`?

**Answer:** No. `http.nonProxyHosts` matches host patterns, not a portable CIDR parser. Inspect the effective selector, exact URI, and network policy; do not arbitrarily open or bypass proxies.

### Exercise 5 — Does `CONNECT 200` Mean the Origin Returned HTTP 200?

**Answer:** No. `CONNECT 200` means the proxy agreed to tunnel to the origin; TLS handshake and origin HTTP request/response happen afterward. Distinguish the two statuses via proxy/HTTP logs.

### Exercise 6 — How Does Proxy HTTP 407 Differ from Origin 401?

**Answer:** 407 is typically a proxy authentication challenge. 401 is typically HTTP authentication/authorization from the origin (or upstream gateway). Identify which stage/host generated the status and request ID rather than rotating app tokens for missing proxy credentials.

### Exercise 7 — Does `curl` HTTPS Passing Prove the JVM Truststore Is Correct?

**Answer:** No. `curl` can use the OS CA store while Java uses its own JSSE truststore/client config, and the two tools may take different proxy paths. Verify TLS peer cert/SNI/CA and client route.

### Exercise 8 — Can Binding `127.0.0.1:8080` Receive Requests via Pod IP?

**Answer:** Not under normal socket delivery. Loopback only receives within the same netns. A sidecar proxy might intentionally accept external traffic and forward to localhost; map the path before changing bind settings.

### Exercise 9 — Does Binding `0.0.0.0:8080` Mean Public Internet Reachability?

**Answer:** No. Wildcard covers local IPv4 addresses the socket can receive on; cloud SGs, firewalls, NetworkPolicy, Service/Ingress, routing, and authn/TLS still govern access.

### Exercise 10 — Does Binding `[::]:8080` Guarantee IPv4 Support?

**Answer:** No. Depends on JVM, OS socket options/`IPV6_V6ONLY`. `ss` `tcp6` is insufficient; test IPv4 and IPv6 separately inside the exact namespace.

### Exercise 11 — `BindException: Address already in use` vs `Cannot assign requested address`?

**Answer:** `Address already in use` indicates a local address/port socket collision; `Cannot assign requested address` indicates binding an IP missing from interfaces/netns or a source-address constraint. Inspect `ss -ltnp` and `ip addr`.

### Exercise 12 — Spring Boot Health Localhost Passes Yet Service Fails: Conclusion?

**Answer:** Insufficient data. Health may run on a separate management port or via an `exec` probe; check the main port listener, effective `server.address`/port, Pod IP, Service `targetPort`, EndpointSlice, and CNI policy.

### Exercise 13 — Does Deployment YAML Having the Right `server.address` Prove the Pod Listens Properly?

**Answer:** No. Active profiles/env/config overrides, Pod revisions, bind errors, or startup failures can differ. Inspect the **effective** process config and OS `LISTEN` sockets.

### Exercise 14 — Does `java.net.preferIPv4Stack=true` Change Linux IPv6 Routes?

**Answer:** No. It affects Java's socket stack per JVM/runtime path, not kernel IPv6 routing or DNS. It has broad impact across app dependencies; do not toggle without verification.

### Exercise 15 — Does `java.net.preferIPv6Addresses=true` Guarantee Java Uses IPv6?

**Answer:** No. It influences candidate address ordering, while DNS AAAA, network routing, firewalls, library fallback/proxies, and actual remote sockets determine the outcome.

### Exercise 16 — DNS Returns A and AAAA: Where Do You Check IPv6 Failures?

**Answer:** Inspect exact JVM client attempts/selected IP, `ip -6 addr/route get`, CNI/firewall, v6 SYN/SYN-ACK, and server v6 listeners. If proxied, determine whether IPv6 is used for client→proxy or proxy→origin.

### Exercise 17 — Does `curl -6` Passing Through a Proxy Prove Origin AAAA Is Healthy?

**Answer:** No. `curl` may connect to the proxy over IPv6 while the proxy resolves and connects to the origin over IPv4. Check proxy logs/target connections to verify the origin family.

### Exercise 18 — `InetAddress.getAllByName` Lists AAAA First: Does That Prove the HTTP Socket Uses v6?

**Answer:** No. The library may select another address, fall back, reuse a connection, or rely on proxy-side DNS. Check actual remote IP and attempt traces.

### Exercise 19 — DNS Record Updated, Java Still Uses Old IP: Possibilities?

**Answer:** `InetAddress` positive cache, custom resolver cache, connection pool reuse, hardcoded address, or stale logs/sockets. Check TTL, client version/pool, remote socket, and timestamps before restarting.

### Exercise 20 — Why Might `-Dnetworkaddress.cache.ttl=0` Fail to Behave as Expected?

**Answer:** `networkaddress.cache.ttl` is a Java security property rather than a standard `-D` system property; runtimes/versions and custom resolvers also differ. Do not alter fleet TTL over a single DNS mismatch.

### Exercise 21 — A Java Socket Is Connected to `192.0.2.10:3128` While Logs Say `origin:443` Failed: Meaning?

**Answer:** The client socket connects to a proxy. Inspect CONNECT/proxy upstream connections and logs; do not infer the JVM connected directly to the origin.

### Exercise 22 — Can Proxy Auth 407 and TLS Certificate Mismatch Share the Same Fix?

**Answer:** No. 407 happens at proxy authentication; TLS mismatch after CONNECT involves peer cert/SNI/trust (potentially TLS interception). Locate the stage before proposing changes.

### Exercise 23 — Should Raw `jcmd VM.system_properties` Be Pasted Into Tickets?

**Answer:** No. It can contain passwords/tokens/proxy credentials/internal topology. Access under RBAC and extract/redact only needed fields at the source, avoiding command lines with secrets.

### Exercise 24 — NetworkPolicy Denies Traffic While Server Binds Wildcard: Is This a Java Bug?

**Answer:** Not established. If the listener works and packets are dropped by CNI/NetworkPolicy, check source/dest labels, policy, and flow logs. Never change binds to circumvent firewalls.

### Exercise 25 — When Do You Have Enough Evidence to Blame JVM Proxy/Bind/Address-Family?

**Answer:** When you have verified the exact process/library/namespace, security intent, effective settings, actual remote/local sockets, and A/AAAA; have matching TCP/proxy/Service path evidence explaining the errors/timings; and have ruled out plausible routing/firewall/TLS/HTTP causes. After an owner-approved change, re-test end-to-end and regress both IPv4/IPv6, direct/proxy, and client/server flows.

## 57. Java Network Investigation Report Template

```text
Incident: Java checkout HTTPS failure while curl in same Pod succeeds
Window: 2026-12-08T10:40:00+07:00 -> 11:00:00+07:00
Environment:
  Cluster/context=staging-01, namespace=shop
  Pod UID/name=checkout-7d9, node=node-a, container=app
  Java vendor/version=observed process version
  PID and actual runtime network namespace recorded
Request:
  URL=https://api.partner.example/health
  HTTP client=JDK HttpURLConnection (example; verify actual dependency)
  Timestamp/request ID and root exception recorded
  DNS server, A/AAAA, TTL and cache/source info:
Required network design:
  Outbound HTTPS via proxy.corp.example:3128
  Direct Internet egress disallowed by policy
  Security owner has confirmed intended path
JVM/client evidence:
  Runtime https.proxyHost/port and nonProxyHosts:
  Client route planner/ProxySelector decision:
  java.net.useSystemProxies / preferIPv4Stack / preferIPv6Addresses:
  Proxy credentials intentionally excluded from report
Other client evidence:
  curl used HTTPS_PROXY, remote=192.0.2.10:3128
  CONNECT result and TLS/HTTP result:
Application socket:
  Local IP:ephemeral port:
  Actual remote IP:port:
  Address family: IPv4 or IPv6
  Connection stage: DNS/connect/CONNECT/TLS/HTTP
Server listener (if inbound incident):
  Effective server.address/port:
  ss LISTEN local address:
  Pod IP, Service port/targetPort, EndpointSlice ready:
Network:
  IPv4 route/ACL, IPv6 route/ACL, NetworkPolicy/CNI:
  Proxy logs, bounded SYN/SYN-ACK/response evidence:
Assessment:
  Observed:
  Strongest hypothesis:
  Falsifying observation and alternative causes:
  Unverified / evidence gaps:
Safety:
  No proxy bypass, TLS disable, forced JVM family change,
  app restart or firewall expansion during diagnosis
Owner/change:
  Application / network / security / platform owner
  Approved change, rollback and post-change test:
Post-change:
  Verify Java app (not only curl) from same workload context
  Verify proxy authentication and CONNECT or approved direct path
  Verify local bind, Service endpoint and IPv4/IPv6 when applicable
  Verify TLS certificate/SNI and full HTTP response/request ID
  Regression test for internal and external services
```

**Template for instructional use only.** Never fill in `client uses DIRECT` just from seeing `https.proxyHost` unset if a library custom proxy is active; never write `IPv6 failed` merely because DNS returned AAAA. State exact observed measurements, timestamps, and boundaries. If lacking permissions to inspect live JVM properties or proxy logs, mark **unverified** rather than filling in PASS.

### 57.1. Scoped Conclusion Phrasing Example

> "In the checkout Pod, the HTTP client was confirmed sending TCP SYNs directly to the origin IPv4 rather than the mandatory proxy. Concurrently, `curl` used `HTTPS_PROXY` and received CONNECT 200 and origin HTTP 200. Egress firewall logs show direct origin TCP/443 was denied by policy. Data supports a proxy-selection misconfiguration in the Java client rather than origin DNS or backend listener failure. No production config was changed; the app owner will inspect the client route planner, apply the security-approved proxy config, and re-verify TLS/HTTP post-change."

This statement identifies **who measured what**, explains why the two paths diverged, and avoids implying fixing network security via bypass.

## 58. Pre-Conclusion and Handoff Checklist

- [ ] Verified exact JVM process, vendor/version, HTTP library, container/Pod UID, and network namespace.
- [ ] Recorded request URL, scheme/hostname/port, timestamp, and root exception—not just dashboard status.
- [ ] Distinguished outbound Java HTTP client from inbound Java server bind.
- [ ] Verified whether design requires direct, HTTP proxy, SOCKS, PAC/OS proxy, or transparent egress mesh.
- [ ] Inspected `http.proxyHost`/`https.proxyHost`/ports, `http.nonProxyHosts`, and `java.net.useSystemProxies` within authorization.
- [ ] Did not equate `curl`'s `HTTPS_PROXY`/`NO_PROXY` with JVM system properties.
- [ ] Verified default `ProxySelector` and **actual client instance/proxy route planner**, rather than inferring from one flag.
- [ ] Checked URI host against `nonProxy` patterns; avoided treating CIDR/regex as portable syntax.
- [ ] If proxied, recorded client→proxy IP:port and separated the proxy→origin leg.
- [ ] Distinguished proxy 407/CONNECT 403/CONNECT 200, TLS failures, and origin HTTP status.
- [ ] Did not share raw env vars, JVM property dumps, proxy credentials, TLS secrets, or HTTP auth headers.
- [ ] For servers, read `127.0.0.1`/`0.0.0.0`/`[::1]`/`[::]` listeners and ports in the exact namespace.
- [ ] Did not treat an `ss tcp6` line as proof of IPv6-only; tested IPv4/IPv6 separately.
- [ ] Inspected Spring/Tomcat/Netty effective bind config, override precedence, and management port.
- [ ] For containers/Kubernetes, correlated Pod IP, Service `targetPort`, EndpointSlice, readiness, and sidecar path.
- [ ] Did not blindly alter loopback bind if the app is designed for a localhost-forwarding sidecar.
- [ ] Treated `BindException` as local bind error; distinguished occupied port from non-existent local IP.
- [ ] Recorded A/AAAA, JVM address-family preference flags, custom DNS resolvers, and cache semantics.
- [ ] Verified whether the actual remote socket chose IPv4 or IPv6 instead of inferring from DNS candidate order.
- [ ] Checked DNS TTL and connection pool reuse before blaming cached stale IPs.
- [ ] For `curl -4/-6`, determined whether the family applied to the **proxy** or the actual origin.
- [ ] Inspected routes/ACLs/NetworkPolicy for both IPv4/IPv6 and exact source interface.
- [ ] Collected bounded SYN/SYN-ACK/RST or app/proxy logs when locating packet-loss boundaries.
- [ ] Separated DNS/connect/proxy auth/TLS/HTTP via stack traces/traces/logs.
- [ ] Did not equate a debug Pod/CLI with the production JVM when config, identity, resolver, or namespace differs.
- [ ] Did not bypass proxy/egress controls, disable TLS verification, force JVM IPv4/IPv6, or restart without approval.
- [ ] Report distinguishes evidence, hypotheses, alternative causes, and falsifying tests.
- [ ] Only authorized owner changes client config/bind/Java flags with change plan and rollback.
- [ ] Post-verified from the **real Java client**, matching proxy/local bind/IPv4-vs-IPv6 and full TLS/HTTP.
- [ ] Regression-tested internal/external destinations, Service endpoints, and security policies.

**Conclusion:** For Java applications, "DNS is right" and "`curl` works" do not prove **the JVM uses the same proxy, binds the same interface, or selects the same IP address family**. A request's path can diverge at `ProxySelector`/HTTP client framework, proxy CONNECT, DNS cache, IPv4/IPv6 address selection, OS routing, server bind, or sidecar/CNI. Proper diagnosis locks down the exact **JVM process + client library + URI + proxy decision + local/remote sockets + network namespace + timestamp**, then verifies TCP, TLS, and HTTP. Only once we know which boundary packets traverse and which test falsifies each hypothesis can we apply the right approved configuration fix without guessing JVM flags, opening firewalls, or bypassing proxies. That is the discipline of the `NETWORK_TROUBLESHOOTING` module.
