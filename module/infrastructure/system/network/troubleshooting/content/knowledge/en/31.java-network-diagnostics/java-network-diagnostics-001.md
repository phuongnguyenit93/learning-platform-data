# Comparing Java Connection Errors with Probe Results from the Same Process Environment

## 1. Opening Scenario: `curl` Succeeds While the Java Application Still Fails

A Java service running in a container reports an error when calling `https://api.example.com/health`. An engineer SSHs into the node, runs `curl`, and receives HTTP 200; another person runs `nslookup` from a laptop and sees the domain resolve normally. The operations team concludes "the network is fine, Java has a bug" or "Java has a bug so we need to change DNS" — both conclusions **lack sufficient evidence**.

In reality, those tests may differ from the application in **network namespace, timing, DNS resolver/cache, selected IP address, account, proxy, TLS truststore, JDK version, HTTP library stack, reused socket, and timeouts**. Even `curl` running inside the same container is still **a different process**: it does not share the application's Java `InetAddress` cache, `SSLContext`, custom `ProxySelector`, or connection pool.

The goal of this lesson is to learn how to compare **a specific Java connection error** against a check with the highest level of equivalence, moving from host/pod to the *same runtime* and, when necessary, *inside the failing JVM process itself*. Do not change DNS, firewalls, routing, or JVM flags based on guesswork; you must produce evidence to pinpoint the failing layer.

**Academic scope:** chapter **Java Applications**, module **NETWORK_TROUBLESHOOTING**. This lesson connects symptom/impact-scope identification with DNS, IP, routing, TCP, TLS, HTTP, and gRPC checks; prioritizing measurements, logs, and packet correlation.

### Learning Outcomes

After this lesson, learners can:

1. Classify Java exceptions by phase: DNS → IP/route selection → TCP connect → TLS → HTTP/gRPC → connection pool and deadline.
2. Rank the equivalence level of tests from a laptop, node, pod, and new container up to a probe executed inside the failing JVM.
3. Record the tuple, URL, timestamp, network namespace, image/JDK, proxy, resolver, truststore, and client configuration without exposing secrets.
4. Use read-only commands on Linux/Windows and Kubernetes; understand why `nslookup`, `getent`, `curl`, or `Test-NetConnection` do not automatically represent Java.
5. Write and run a bounded Java network probe for DNS, direct TCP, and HTTPS; understand the limitations of a probe running in a separate JVM.
6. Distinguish `InetAddress` DNS cache, Java proxy, JSSE TLS, SNI, HTTP/2/ALPN, connection reuse, and independent timeouts.
7. Correlate logs, OS socket state, packet captures, and the exception cause chain; formulate competing hypotheses with falsifying tests.
8. Write an incident report specifying **comparison conditions** and confidence level, rather than concluding "network OK" solely from an HTTP 200.

> **Principle:** Only compare two tests as direct evidence when you have explicitly established **the same target, the same path, the same timestamp, and the same configuration at the relevant layer**. A positive result at a lower layer does not prove a higher layer succeeds; a negative result from a different tool does not automatically prove the JVM encounters the same error.

The IP addresses `192.0.2.10`, `198.51.100.20`, `203.0.113.30`, IPv6 `2001:db8::20`, and hostname `api.example.com` in the examples belong to documentation ranges. Network test commands are intended only for authorized endpoints; configuration paths, logs, and stack traces may contain internal IPs, tokens, or sensitive credentials.

## 2. How Accurate Is the Definition of "Same Process Environment"?

### 2.1. Equivalence Ladder

| Where the test runs | What can match the failing JVM? | What can still differ? | Inference value |
| --- | --- | --- | --- |
| Admin laptop | Possibly the same hostname/port | DNS, network, proxy, truststore, routing, ACL, client IP | Only proves the path from the laptop |
| Host node/VM | Possibly the same physical host and uplink | Container network namespace, egress identity, NAT, service mesh, mounts, and Java process | Tests the path from the node, not the pod |
| Another Pod in the same K8s namespace | Some similar policies and resolver settings | Pod IP, node, NetworkPolicy selectors, sidecar, service account | Useful as a control; not identical |
| Ephemeral debug container in **the same pod** | Usually shares network namespace/IP and some routing policies | Image, filesystem, CA, environment, DNS tool, proxy/client stack | Tests the path at pod/network level; does not reproduce the JVM |
| `curl`/`getent` process in **the same app container** | Network namespace, container filesystem, some env vars and DNS config | Process-specific proxy, Java cache, JSSE, HTTP library, pool, and timing | Tests the same OS space, not yet the same Java |
| New JVM from the same JDK/image/config | JDK libraries and settings can be replicated | JVM cache, runtime flags, injected secrets, live objects, sockets/pools | Reproduces runtime more closely, but is still a new process |
| **Internal probe inside the failing JVM**, via **the exact client instance** | Network namespace, cached DNS, TLS/proxy/client config, connection pool, clock | Probe differs from production request if URI, headers, deadline, auth, load, or timing differ | Highest equivalence level for client behavior |

"Same pod" does not mean the same image, does not mean using the same CA certificate, and does not guarantee sidecar/interception rules apply identically in every configuration. "Same JVM" but using `new HttpClient()` instead of the production instance can also differ in connection pool, resolver, trust manager, and interceptors.

### 2.2. Variables That Must Be Fixed Before Comparing

| Comparison axis | Mandatory question |
| --- | --- |
| **Request** | Are scheme, host, port, path, HTTP method, query, request body, redirect policy, and Host header the same? |
| **Timing** | Is it within the same incident window, timezone, clock offset, deployment/restart window? |
| **Address** | Which A/AAAA records did DNS return, actual destination IP, IPv4 or IPv6, is the DNS cache still valid? |
| **Source** | Which host/pod/container, source IP/ephemeral port, interface, namespace, user/UID? |
| **Path** | Proxy/PAC, service mesh sidecar, egress gateway, NAT, VPN, or direct path? |
| **Java runtime** | JDK vendor/version/update, `java.home`, JVM flags, security properties, `java.net.*` flags? |
| **TLS** | SNI, hostname verification, truststore, key material/mTLS, protocols/ciphers, ALPN? |
| **Library** | JDK HttpClient, HttpURLConnection, Apache HttpClient, OkHttp, Reactor Netty, or gRPC? |
| **Live state** | DNS cache, keep-alive socket, stale pooled connection, JVM GC/load, thread starvation? |
| **Timeouts** | DNS, pool acquire, connect, TLS handshake, read, request, retry/backoff, and deadline? |

Two results "200" and "timeout" do not contradict each other if the two tests differ on any relevant axis. The diagnostic task is to **find the differing axis that has impact**, not to force all tests to match by mass-editing configurations.

## 3. Pinning Down the Java Symptom and Isolating the Exact Phase

### 3.1. Capture the Verbatim Cause Chain

Record the exception **class, message, root cause, and call-site**, not just a truncated log line:

~~~text
2026-12-08T10:05:03.218+07:00 service=orders
requestId=redacted-42 target=https://api.example.com/health
java.util.concurrent.CompletionException: ...
Caused by: java.net.ConnectException: Connection refused
~~~

The log above is **illustrative only**; without source socket, actual IP, or proxy information, you cannot conclude which target refused the connection. A `CompletionException`/`ExecutionException` often wraps an inner cause; gRPC or a framework may also translate it into its own status.

### 3.2. Exception → Measurement Question Table

| Common Java trace | Priority investigation phase | Do not jump to conclusions | Next check |
| --- | --- | --- | --- |
| `UnknownHostException` | Hostname resolution, cache, hosts/NameService | That the DNS server is definitely down | JVM `InetAddress` and resolver in the same namespace, DNS logs |
| `ConnectException: Connection refused` | TCP connect: RST/reject from a point on the path | That the server app has definitely crashed | Actual IP/port, SYN/RST capture, listener, proxy |
| `ConnectException: Connection timed out` or `HttpConnectTimeoutException` | TCP connect timeout; route, filter, return path, backlog | That firewall is the only cause | SYN/SYN-ACK at both ends, route, timeout |
| `NoRouteToHostException` | Local route or ICMP unreachable/policy depending on OS | That default route is definitely missing | Route/interface/network namespace and packet evidence |
| `SocketTimeoutException: Read timed out` | After connect while waiting for data/response | That DNS or TCP connect failed | TCP established, server response, pool, read timeout |
| `HttpTimeoutException` | HTTP request timeout per JDK HttpClient | That it is always network packet loss | Phases, request deadline, proxy/backend logs |
| `SSLHandshakeException` | TLS handshake, certificate, protocol, SNI/mTLS | That CA is definitely missing | Full cause, JSSE/Schannel-server logs, cert chain |
| `SSLPeerUnverifiedException` | Client-dependent hostname/peer verification | That DNS resolution is broken | Host/SNI, certificate SAN, trust policy |
| `SocketException: Connection reset` | TCP peer/middlebox sent RST or socket state | That JVM initiated the reset | RST source/time, idle timeout, proxy/LB |
| `SocketException: Broken pipe` | Sending on an already closed/reset socket | That NIC is faulty | Connection reuse, close/RST timeline |
| `BindException: Cannot assign requested address` | Local bind/source IP/ephemeral port/interface | That server rejected the call | LocalAddress, ephemeral port/state, routing |
| gRPC `UNAVAILABLE` | Transport/channel, proxy, DNS, TLS, or upstream | That DNS is always wrong | gRPC transport logs, underlying cause/status |
| gRPC `DEADLINE_EXCEEDED` | RPC deadline including queue/connection/server work | That packets were dropped | Deadline breakdown, retries, server/gateway trace |

Exceptions can be renamed or wrapped by frameworks; **one class does not equate to one root cause**. Read the full cause chain, message, thread state, and client implementation.

### 3.3. Do Not Conflate Timeout Types

~~~text
lookup DNS  ->  select IP  ->  wait for connection-pool slot  ->  TCP connect
                                          |                          |
                                 pool-acquire timeout          connect timeout
                                                                     |
                         TLS handshake -> send request -> wait for response
                            |                |                  |
                       TLS timeout      write timeout      read timeout
                                                                     |
                     retries / redirect / proxy / total request deadline
~~~

Not every library exposes all phases; a single `request timeout` can encompass multiple phases and multiple retries. To know where time is spent, you need **per-phase metrics**, client logs, JFR/packet traces in the same time window, and endpoint server logs.

### 3.4. Blast Radius

Compare the same target across replicas/pods/JVMs: is it only one instance, one node, one AZ, one IPv6 route, after a deploy/restart, after 10 minutes idle, or only under load? If it only fails on long-running JVMs while a new JVM succeeds, prioritize cache, pool, credential rotation, JVM properties updated at runtime, or exhaustion; do not rush to change shared DNS.

## 4. Verification Workflow at Host, Container, and Pod Levels Without Overclaiming

### 4.1. Linux: Confirm Process, OS Namespace, and Sockets

~~~bash
# Run only on authorized host/container; replace PID with the actual PID.
ps -o pid,ppid,uid,user,lstart,args -p 1234
readlink /proc/1234/ns/net
readlink /proc/self/ns/net

# Focus on TCP sockets to destination by known actual IP/port
ss -tanp '( dport = :443 or sport = :443 )'
ip address show
ip route get 198.51.100.20
cat /etc/resolv.conf
~~~

`/proc/1234/ns/net` differing from `/proc/self/ns/net` means the two processes do not share a Linux network namespace. Even if they match, that still does **not** prove the same DNS cache, proxy, TLS trust, application-driven routing policy, or the same network request. `ip route get` shows the current routing decision for a hypothetical tuple; it does not reconstruct route history or all per-process policy routing/socket marks.

Reading `/proc/<PID>/environ` and the command line can expose passwords, bearer tokens, and cloud credentials. Do not dump all environment variables into a ticket; if verification is needed, act within authorization, select specific variable *names*, and redact explicitly.

### 4.2. Linux: DNS/NSS and TCP/HTTPS Checks from the Same Container

~~~bash
# DNS via NSS/libc; may differ from JVM resolver or cache.
getent ahosts api.example.com

# Direct DNS server query when dig is available; not guaranteed in image.
dig api.example.com A
dig api.example.com AAAA

# Test read-only GET request to an approved endpoint.
# Do not attach tokens; note curl -v can log sensitive headers.
curl --connect-timeout 3 --max-time 10 \
  --verbose https://api.example.com/health
~~~

Do not install `curl` or modify a production image just to run commands. If a minimal image lacks shell/getent/curl, use an organization-approved debugging method and document image/filesystem differences. `dig` queries the DNS protocol; `getent` goes through NSS/libc mechanisms; `InetAddress` goes through Java logic and its own cache. These three tests are **not identical**.

### 4.3. Kubernetes: Select the Exact Namespace/Pod/Container

~~~bash
# Replace <namespace>, <pod>, <container> with the actual incident target.
kubectl get pod -n <namespace> <pod> -o wide
kubectl exec -n <namespace> <pod> -c <container> \
  -- java -version
kubectl exec -n <namespace> <pod> -c <container> \
  -- cat /etc/resolv.conf

# Only if the image actually contains getent
kubectl exec -n <namespace> <pod> -c <container> \
  -- getent ahosts api.example.com
~~~

`kubectl exec` spawns **a new process inside the container**; OS-reading tools will be closer to the app's network namespace/rootfs than from the node, but still cannot directly read the DNS cache or live connection pool inside the JVM. If a Pod has multiple containers/sidecars, `-c` must be accurate; egress gateways, service mesh interception, and NetworkPolicy can determine the path. An ephemeral debug container typically shares pod networking, but does not by default share the Java truststore, user, environment, or application.

### 4.4. Windows: Same Machine Is Not Yet the Same JVM

~~~powershell
# Inspect process and TCP sockets with read-only commands
Get-Process -Id 1234 | Select-Object Id, ProcessName, Path, StartTime
Get-NetTCPConnection -OwningProcess 1234 |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State

Resolve-DnsName api.example.com
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
~~~

`Test-NetConnection` does not use Java's JSSE truststore, `ProxySelector`, or HTTP client instance. `Get-NetTCPConnection` is an OS socket snapshot; a socket may persist after a request has failed or have already closed before you read it. Windows process command lines can contain secrets; collect only the minimum required after authorization.

### 4.5. Lessons from Non-JVM Tests

| Test result | Valid conclusion | **Invalid** conclusion |
| --- | --- | --- |
| `getent` succeeds | NSS/libc resolved the name in the test process | JVM is using the right IP and cache is updated |
| `curl` returns 200 in container | A curl process completed an HTTP request with its own proxy/TLS config | Production Java client will succeed |
| `Test-NetConnection` TCP success | TCP connect from the test process to the chosen endpoint succeeded | Java TLS handshake or HTTP request succeeds |
| `curl` gets a TLS error | Curl CA/TLS policy rejected the peer | JVM truststore is definitely missing the CA |
| `curl --noproxy '*'` succeeds | Direct path from the test environment works | Java proxy is broken (unknown whether Java even uses a proxy) |

### 4.6. Comparisons Must Record the Full "Quadrant"

Create one entry per test: **(environment, configuration/path, actual destination, timestamp)**. For example:

~~~text
Java production: pod=orders-7c9, container=app, JDK=17.0.x,
  target=https://api.example.com/health, resolved=198.51.100.20,
  proxy=internal-proxy:3128, error=TLS handshake, t=10:05:03+07

curl from node: host=node-4, libc resolver, direct=yes,
  target=https://api.example.com/health, resolved=203.0.113.30,
  status=200, t=10:07:54+07

These two tests are not equivalent in proxy, DNS/IP, time, and runtime.
~~~

The values above are **simulated**, not an actual event. When comparing, use the same incident window and real parameters; if an axis is unobserved, mark it **UNKNOWN**, do not fill it in yourself.

## 5. Identifying the Actual JVM Instead of Trusting Any `java -version`

### 5.1. The Application's Runtime May Differ from the Shell's Runtime

A host may have JDK 8, 11, 17, and 21; the service is launched via an absolute path to a dedicated JRE inside the image. Running `java -version` in the terminal might invoke a different version via `PATH`. Therefore, you must obtain **the Java executable, `java.home`, vendor, build/update, and JVM options of the failing process** when authorized.

For HotSpot/OpenJDK with `jcmd`:

~~~bash
# List JVM processes visible to jcmd; permissions may restrict visibility
jcmd -l

# Read only runtime metadata of the verified PID
jcmd 1234 VM.version
jcmd 1234 VM.command_line
jcmd 1234 VM.flags

# Requires approval because full system properties may expose secrets
jcmd 1234 VM.system_properties
~~~

`jcmd` is not guaranteed to exist in minimal JREs, not all JVMs support attach, and attach can be blocked by security policy, container PID namespace, JVM flags, or user permissions. Use tools compatible with the JVM and granted permissions; do not enable attach or restart a production JVM merely because you cannot read it. **VM.command_line** and **VM.system_properties** can contain passwords, tokens, keystore paths, API endpoints, and user details: do not paste raw output into tickets, chat, or source repositories.

On Windows, `jcmd.exe` (if present) can be run from a compatible JDK against a PID in the same security context. Do not assume a `jcmd` installed on an admin laptop can access a JVM inside a remote container.

### 5.2. JVM Property Groups Worth Comparing

| Group | Examples | Possible impact |
| --- | --- | --- |
| Runtime | `java.version`, `java.vendor`, `java.home` | Default CAs, protocol support, DNS/client behavior |
| IP family | `java.net.preferIPv4Stack`, `java.net.preferIPv6Addresses` | Order/type of addresses tried, depending on JDK |
| Proxy | `https.proxyHost`, `https.proxyPort`, `http.nonProxyHosts`, `java.net.useSystemProxies` | Direct/proxy path; does not override library configuration |
| TLS trust | `javax.net.ssl.trustStore`, `javax.net.ssl.trustStoreType` | Truststore used by default JSSE unless overridden |
| TLS identity | `javax.net.ssl.keyStore`, `javax.net.ssl.keyStoreType` | Client certificate for some TLS contexts |
| Security | `java.security.properties`, security provider ordering | TLS, crypto, caching behavior |
| Application | Spring/Apache/OkHttp/Netty/gRPC config, dependency versions | Custom resolver, proxy, trust manager, timeouts, pools |

Values may be set at startup, via runtime configuration, or on client objects rather than appearing completely in `VM.flags`. `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS` may be processed at JVM startup; printing the current environment of **a different shell** does not confirm they were applied to the running JVM. Calling `System.setProperty` after startup also does not necessarily update already-initialized client objects.

### 5.3. Do Not Touch the Runtime Without a Verification Plan

Changing `-Djava.net.preferIPv4Stack=true`, JVM DNS TTL, `java.security`, `javax.net.ssl.trustStore`, or environment variables may require a restart, affect all requests, and trigger new incidents. In the diagnostic step, prioritize **reading active configuration** and measuring the failing flow, then propose a minimal change with an owner/rollback once evidence is established.

## 6. DNS: Check the Same JVM Cache, Not Just the Same `/etc/resolv.conf`

### 6.1. Name Resolution Paths Can Differ

~~~text
Java application
   |
   +-- application client custom resolver / Netty resolver?
   |      |
   |      +-- library-specific cache/policy (if any)
   |
   +-- java.net.InetAddress
          |
          +-- JVM-level positive/negative caching
          |
          +-- OS name resolution / hosts / configured resolver

OS tools (other processes):
   getent -> NSS/libc logic
   dig    -> direct DNS protocol query
   curl   -> curl/libc/c-ares resolver depending on build
~~~

Conceptual diagram: JDK and library implementations can differ. `InetAddress.getAllByName()` can answer from the JVM cache; `getent` or `dig` run after a DNS change may see the new address while the JVM still uses the old one.

### 6.2. Positive TTL and Negative TTL

In common JDKs, `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl` are **Java security properties** controlling positive/negative DNS result caching for the corresponding mechanism; they are not ordinary `-D` JVM system properties. Configuration may live in `java.security`, be set via the security API, or be governed by implementation/security policy. **Do not assert a single default TTL for every JDK/build.**

Failure pattern:

~~~text
09:00 DNS answer A=198.51.100.20; JVM caches result.
09:30 Service changes IP to 203.0.113.30.
09:40 dig/getent/curl from shell returns new IP.
09:40 JVM calling from existing client still tries old IP.
09:40 Java reports ConnectException/timeout.
~~~

This is a simulated example. To verify:

1. From **the failing JVM**, record the `InetAddress.getAllByName(host)` list, timestamps, and resolution attempts.
2. Record the actual IP the socket connected to or attempted if the library exposes it; do not equate it with a standalone lookup result.
3. Compare A/AAAA records and TTLs from the external resolver at the same time.
4. Verify whether the library has a custom async resolver/connection pool.
5. Compare a fresh JVM with a long-lived JVM; if they differ, inspect cache/pool before changing cluster DNS.

Do not use `-Dnetworkaddress.cache.ttl=0` as a universal fix: on many JDKs that is not the proper way to configure a security property; TTL 0 also increases DNS load and can worsen other issues.

### 6.3. IPv4/IPv6: Same Hostname Does Not Guarantee Same Connection

A hostname can return both A and AAAA records. Java and `curl` may differ in address selection order and fallback behavior, especially when Java flags, JDK versions, and HTTP clients differ.

~~~text
api.example.com
  A     198.51.100.20
  AAAA  2001:db8::20

JVM application: tries IPv6 -> timeout
curl: tries IPv4 -> HTTP 200
~~~

The IPs are illustrative. When checking, record **the actual remote IP**, IP family, source interface, route, timestamp, and exception. `java.net.preferIPv4Stack` or `java.net.preferIPv6Addresses` has JDK-dependent effects; do not toggle them in production to infer root cause.

### 6.4. DNS Search Domains, `ndots`, and Short Names

A name like `orders-api` in Kubernetes may be expanded using search domains, `ndots`, namespace, and DNS policy; the FQDN `orders-api.svc.cluster.local` or an external hostname takes a different lookup path. In the app, `InetAddress` or a custom resolver may apply its own caching/lookup; do not compare `nslookup orders-api` from another namespace against Java in the current pod.

### 6.5. Drawing Accurate DNS Conclusions

| Evidence | Interpretation |
| --- | --- |
| JVM throws UnknownHostException, shell `dig` OK | DNS path/cache/resolver inside JVM **still needs checking** |
| JVM resolves old IP, current resolver returns new IP | Suggests JVM/library DNS cache or different timing |
| JVM resolves same A/AAAA as shell, but connect differs | Move to IP selection, proxy, routing, TCP |
| DNS query leaves pod with no reply | Need DNS server/network policy/two-sided capture |
| Client used an old pooled socket without issuing a new DNS call | Issue may be connection reuse, not current lookup |

## 7. Proxy and Egress: Direct `curl` Is Not Equivalent to Proxied Java

### 7.1. Proxying Has Multiple Layers

~~~text
Java service
   |
   +-- Java client instance / ProxySelector
   |        |
   |        +-- HTTP CONNECT proxy (for HTTPS)
   |        +-- SOCKS proxy (when configured)
   |
   +-- transparent sidecar / service mesh / egress gateway
   |
   +-- direct network path
~~~

`curl` can read `HTTPS_PROXY`, `HTTP_PROXY`, and `NO_PROXY` from the environment; Java libraries are **not obligated by default** to handle these variables the same way `curl` does. Java has system properties such as `https.proxyHost`, `https.proxyPort`, `http.nonProxyHosts`, and `java.net.useSystemProxies`; application code can also install a custom `ProxySelector` or client-specific proxy.

### 7.2. Check the Same Proxy, Right Target

Record whether a proxy is used, its redacted name, proxy type, port, and bypass list for the request URI:

- Java `ProxySelector.getDefault().select(URI)` only tells you the default selector in the calling environment; **it does not prove** that Apache/OkHttp/Netty/gRPC clients are using that selector.
- Proxy authentication using Basic/Negotiate/mTLS can fail separately; credentials must never be logged.
- For HTTPS through an HTTP proxy, the initial TCP connect goes to **the proxy**, followed by HTTP `CONNECT` and a TLS tunnel to the origin. A `ConnectException` may be a failure connecting to the proxy, not the origin.
- The proxy may resolve the hostname itself; the DNS IP at the client may not be the origin's remote IP.
- `NO_PROXY` / `http.nonProxyHosts` have different syntax and matching semantics; do not copy wildcards blindly between tools.

### 7.3. Proxy Hypothesis Table

| Observation | Plausible hypothesis | Control test |
| --- | --- | --- |
| Java timeout, direct `curl` 200 | Java may be using a broken proxy | Verify client proxy config/ProxySelector and TCP peer |
| Java proxied 200, `curl --noproxy '*'` timeout | Direct egress is blocked, proxy path is allowed | Verify egress policy; do not force Java direct |
| One pod succeeds, another pod fails | Different sidecar/egress gateway/NetworkPolicy | Compare pod labels, sidecar status, egress logs, and source IP |
| TLS hostname mismatch only when proxied | Proxy interception/cert substitution or wrong target | Compare cert chain/SNI/truststore on the same path |

Do not run `curl -k` or disable the proxy just to get a 200 and treat it as "fixed". A bypass test alters the network path and should only be used for *controlled comparison*, not to replace the production path.

## 8. TCP: Direct Socket Probe and Production Client May Use Different Destinations

### 8.1. What Does a Direct TCP Connect Answer?

`Socket.connect(new InetSocketAddress(ip, port), timeout)` attempts a TCP connect **directly to the IP/port** from the executing process. It helps isolate route/connect errors when the probe does not use a proxy. It does **not** test:

- HTTP CONNECT proxy, PAC, authentication, or bypass rules.
- TLS SNI/truststore/mTLS/hostname verification.
- HTTP redirects, headers, credentials, content negotiation.
- Connection pool, retries, concurrency, gRPC channel state.
- Hostname resolution itself if the input is already an IP.

Example:

~~~text
Production request → proxy.internal:3128 → api.example.com:443
Socket test        → 198.51.100.20:443

Direct socket success does not prove the proxy path succeeds.
~~~

### 8.2. Comparing TCP Connect with Packet Captures

In the same time window:

~~~text
SYN → SYN-ACK → ACK        : TCP handshake completes
SYN → SYN → SYN → timeout  : retransmissions present; drop hop unknown
SYN → RST                  : refused/rejected; verify source and middlebox
ACK/data → RST             : reset after connection established; could be idle timeout
~~~

Run `tcpdump`/`pktmon` (Windows) only when authorized, filtered by IP/port and bounded in duration/payload; logs/traces can expose sensitive data. To conclude where packets are dropped, compare client-side captures with server/proxy/gateway-side captures or equivalent telemetry. The JVM throwing `ConnectException` does not by itself pinpoint which router/firewall caused the error.

### 8.3. Bind Errors, Ephemeral Ports, and Resource Exhaustion

Symptoms like `Cannot assign requested address`, `Too many open files`, connection pool acquire timeouts, or abnormal counts of `TIME_WAIT`/`CLOSE_WAIT` sockets can appear on an exhausted host. Check:

~~~bash
# Read-only snapshot; replace PID per incident
ss -s
ss -tanp '( dport = :443 or sport = :443 )'
cat /proc/1234/limits
~~~

On Windows, use `Get-NetTCPConnection -OwningProcess 1234` and OS/network counters. Reading limits requires permission; do not arbitrarily raise `ulimit`, ephemeral port range, or JVM pool size without confirming actual exhaustion.

## 9. TLS/JSSE: Truststore and SNI Are **JVM/Client** Configurations

### 9.1. Separating TCP and TLS

~~~text
DNS OK → TCP connect OK → TLS ClientHello (SNI/ALPN)
                              |
                              v
                       ServerHello / certificate
                              |
                        trust + hostname check
                              |
                       HTTP request/response
~~~

`curl` may use the OS CA store, OpenSSL/Schannel/Secure Transport, and a different TLS version than Java. A successful `curl https://...` may reach the same server but **does not prove** Java's JSSE truststore trusts the same certificate chain.

### 9.2. TLS Factors to Compare

| Factor | Where Java can get it from | Trace / Clue |
| --- | --- | --- |
| Trust anchors | JDK `cacerts`/`jssecacerts` by distribution or custom trust manager/store | `PKIX path building failed`, `CertPathValidatorException` |
| Truststore override | `javax.net.ssl.trustStore`, type, custom `SSLContext` | JVM differs from shell/OpenSSL |
| Client certificate | JSSE key material, application-specific keystore, PKCS#11/provider | Server requires mTLS; handshake failure |
| Hostname verification | HTTPS client defaults or library-configured verifier | `SSLPeerUnverifiedException`, SAN mismatch |
| SNI | TLS client uses hostname/JSSE config; sometimes overridden | Receives cert for a different virtual host |
| Protocol/cipher | JDK update, `jdk.tls.*` settings, security provider, server policy | `handshake_failure`, no shared cipher |
| ALPN | JDK/client/library version, HTTP/2/gRPC stack | Picks HTTP/1.1 instead of HTTP/2 or gRPC failure |
| Clock | Process/host clock | Certificate not yet valid / expired |

Do not assume `cacerts` is always the actual truststore: the application may build a custom `SSLContext`, Netty may choose a different TLS provider, or the container image may not share the shell's truststore. The certificate chain at a proxy may also differ from the origin.

### 9.3. Verifying TLS with External Tools While Recording Limitations

~~~bash
# Compare chain/SNI seen by the test machine.
# Connect to example IP while preserving SNI and hostname verification.
openssl s_client -connect 198.51.100.20:443 \
  -servername api.example.com \
  -verify_hostname api.example.com

# Do not use -k to turn a certificate error into "success".
curl --verbose --connect-timeout 3 --max-time 10 \
  https://api.example.com/health
~~~

OpenSSL/curl do not use the JVM's JSSE truststore, and the certificate chain output may differ if the IP, route, proxy, or SNI does not match. Do not copy private keys, keystore passwords, bearer tokens, or full debug logs into tickets.

### 9.4. Analyzing `PKIX path building failed`

If logs show:

~~~text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  unable to find valid certification path to requested target
~~~

This indicates Java could not build a trust path for the observed chain under the client's context; possible causes include a missing intermediate/CA, intercepted chain, different truststore, expired/invalid cert, algorithm constraints, or custom trust policy. Investigation steps:

1. Determine the **host and SNI** sent by the client; do not compare against a different endpoint's certificate.
2. Record the JDK vendor/update and the truststore used by the client, including any custom `SSLContext`.
3. Compare the chain returned by the exact proxy/origin during the incident.
4. Check time, SAN, and policy; inspect deeper JSSE exceptions.
5. If trust anchors need updating, do so via approved certificate management; **do not** install "trust all" or disable hostname verification.

### 9.5. When to Enable JSSE Debug?

Some JDKs support the startup flag:

~~~text
-Djavax.net.debug=ssl,handshake
~~~

Debug output can be massive and expose certificate details, hostnames, and handshake metadata; different versions have different option tags. Enable it only in lab/staging or an approved incident with clear scope and retention. `javax.net.debug` is typically activated from specific startup/runtime configuration; do not assume it can be enabled on a running production JVM without a plan.

## 10. The HTTP/gRPC Client Instance Itself Determines Network Behavior

### 10.1. Do Not Treat "Java HTTP" as a Single Stack

| Common client/framework | Diagnostic characteristics | Information to record |
| --- | --- | --- |
| `HttpURLConnection` / `HttpsURLConnection` | Traditional JDK API; redirects, proxy, default JSSE as configured | Timeout, redirect, proxy, SSL socket factory |
| `java.net.http.HttpClient` (JDK 11+) | HTTP/1.1 and HTTP/2, `HttpRequest` timeout, proxy selector, connection reuse | `HttpClient.Version`, selector, SSLContext, redirect policy |
| Apache HttpClient 4.x/5.x | Pool manager, route planner, socket/response timeouts, TLS strategy; API varies by major version | Exact version, pool acquire/connect/response timeout, proxy route |
| OkHttp | Connection pool, DNS interface, proxy selector, TLS trust, redirects/retries | Client builder, DNS, EventListener, connection reuse |
| Reactor Netty / Spring WebClient | Event loops, Netty resolver, connection pool, SSL provider, and reactive timeout operators | Reactor Netty version, connection provider, pending acquire, metrics |
| Spring RestTemplate | **Wrapper**; transport depends on RequestFactory (JDK/Apache/other) | Actual RequestFactory, timeouts, interceptors |
| gRPC Java | ManagedChannel, name resolver, LB subchannel, keepalive, HTTP/2 transport, deadlines | Channel target, name resolver, LB policy, TLS/ALPN, status cause |

`Spring WebClient`/`RestTemplate` alone does not tell you the TLS provider, DNS cache, or connection pool. You must trace down to the concrete client implementation and library version. Running a JDK `HttpClient` probe while production uses a Netty custom resolver provides only a control check, **not** an equivalent reproduction.

### 10.2. Changing HTTP Method/URL Can Change the Backend Path

GET `/health` returning 200 does not prove POST `/v1/orders` will succeed:

- Backend routes, ingress rules, WAF policies, auth scopes, and rate limits may differ.
- GET may hit a cache/CDN while POST goes to origin.
- Proxy bypass may be per hostname/path.
- HTTP/2 and HTTP/1.1 may be handled via different pools/gateways.
- An older connection may have been established before DNS or certificates changed.

Production probes must use an approved safe endpoint, never trigger transactions or replay POSTs, and never print bearer tokens/cookies. If testing differs from the real request, **explicitly document the differences**.

### 10.3. Connection Pools and Stale Sockets

~~~text
T0: JVM opens connection through LB node A, keeps keep-alive.
T1: LB node A is replaced / idle connection is closed by proxy.
T2: JVM reuses old pooled socket -> reset or read timeout.
T3: New curl process opens fresh TCP/TLS connection -> 200.
~~~

`curl` succeeding in the same container **does not rule out** keep-alive/pool issues. Compare:

1. Is the failing request **reusing** a connection or creating a new one?
2. Pool queue/acquire wait, active/idle connections, max connections?
3. Is DNS/pool still pointing to a replaced IP?
4. Idle timeouts of server, proxy, firewall, LB, and client keepalive?
5. Are retries configured, and are retries safe for the method/idempotency?

Do not immediately increase max pool size or enable aggressive retries; a retry can cause duplicate payments/orders or increase load while the backend is degraded.

### 10.4. gRPC Requires Checking Both Target Resolver and Deadline

For example, `ManagedChannelBuilder.forTarget("dns:///api.example.com:443")` may go through the gRPC name resolver and LB policy; subchannel selection does not necessarily match a point-in-time `InetAddress.getAllByName`. `DEADLINE_EXCEEDED` can include queuing, resolution, connection attempts, and server work; `UNAVAILABLE` can reflect transport/TLS/proxy or upstream unavailability. You need gRPC status cause, channel/subchannel telemetry, client-side traces, and server-side request logs. Do not infer bad DNS solely from gRPC `UNAVAILABLE`.

## 11. Writing a Bounded Java Probe: DNS + Direct TCP + HTTPS

This is a **standalone probe**, useful for the "fresh JVM with the same JDK/image" verification layer. It reads DNS via Java `InetAddress`, attempts **direct TCP** to each IP, and executes a GET using JDK `HttpClient` (JDK 11+). The probe does **not** automatically reproduce a custom client instance, connection pool, auth, special service mesh filters, long-lived JVM cache, or production requests.

### 11.1. Standalone Java 11+ Code

~~~java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class JavaNetProbe {
    private static void showCauseTypes(Throwable cause) {
        int depth = 0;
        while (cause != null && depth < 8) {
            // Print class name only; message may contain URL/token.
            System.out.printf("cause[%d]=%s%n",
                    depth, cause.getClass().getName());
            cause = cause.getCause();
            depth++;
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: java JavaNetProbe.java " +
                    "https://api.example.com/health");
            System.exit(2);
        }

        URI uri = URI.create(args[0]);
        String scheme = uri.getScheme();
        String host = uri.getHost();
        if (scheme == null || host == null ||
                (!scheme.equalsIgnoreCase("https") &&
                 !scheme.equalsIgnoreCase("http")) ||
                uri.getUserInfo() != null) {
            throw new IllegalArgumentException(
                    "Require http(s) URI with host and no user-info");
        }
        int port = uri.getPort() > 0
                ? uri.getPort()
                : (scheme.equalsIgnoreCase("https") ? 443 : 80);

        System.out.println("java.version=" +
                System.getProperty("java.version"));
        System.out.println("java.vendor=" +
                System.getProperty("java.vendor"));
        System.out.println("java.home=" +
                System.getProperty("java.home"));
        System.out.println("host=" + host + " port=" + port);

        ProxySelector selector = ProxySelector.getDefault();
        System.out.println("default ProxySelector class=" +
                (selector == null ? "(none)"
                        : selector.getClass().getName()));
        // Do not print username/password or full system properties.

        InetAddress[] addresses;
        try {
            addresses = InetAddress.getAllByName(host);
            for (InetAddress address : addresses) {
                System.out.println("JVM resolved address=" +
                        address.getHostAddress());
            }
        } catch (Exception exception) {
            System.out.println("JVM resolution failed");
            showCauseTypes(exception);
            return;
        }

        // Try each IP directly. This test does NOT go through an HTTP proxy.
        for (InetAddress address : addresses) {
            long start = System.nanoTime();
            try (Socket socket = new Socket()) {
                socket.connect(new InetSocketAddress(address, port), 2000);
                long ms = (System.nanoTime() - start) / 1_000_000;
                System.out.printf(
                        "direct TCP OK remote=%s:%d local=%s ms=%d%n",
                        address.getHostAddress(), port,
                        socket.getLocalSocketAddress(), ms);
            } catch (IOException exception) {
                long ms = (System.nanoTime() - start) / 1_000_000;
                System.out.printf("direct TCP FAILED remote=%s:%d ms=%d%n",
                        address.getHostAddress(), port, ms);
                showCauseTypes(exception);
            }
        }

        HttpClient.Builder builder = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .version(HttpClient.Version.HTTP_1_1);
        if (selector != null) {
            builder.proxy(selector);
        }

        HttpClient client = builder.build();
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();
        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            System.out.println("HTTP status=" + response.statusCode());
            System.out.println("HTTP version=" + response.version());
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            System.out.println("HTTP probe interrupted");
            showCauseTypes(interrupted);
        } catch (Exception exception) {
            System.out.println("HTTP probe FAILED");
            showCauseTypes(exception);
        }
    }
}
~~~

**Exact explanation of the steps:**

1. `InetAddress.getAllByName` retrieves the IP list via Java API inside **the JVM running the probe**; its cache is not the production JVM's cache.
2. `Socket.connect` to each IP probes direct TCP; if production uses an HTTP CONNECT proxy, this is only a control path.
3. `ProxySelector.getDefault()` is passed to the **probe's JDK HttpClient** if present, but the production client may differ.
4. `HttpClient.Version.HTTP_1_1` is pinned for easier baseline comparison; if production uses HTTP/2/gRPC, check ALPN/HTTP2 separately and do not generalize from this result.
5. `Redirect.NEVER` avoids automatically hopping to another host; `GET` runs only on an authorized endpoint that is idempotent by design.
6. The probe prints only exception classes, not full URLs/exception messages, response headers/bodies, or credentials. If full exceptions are needed, write them to restricted logs and redact before sharing.

### 11.2. Running in a Lab or Authorized Environment

~~~bash
# JDK 11+ can run in source-file mode; requires the matching runtime/JDK.
java JavaNetProbe.java https://api.example.com/health

# Or compile and run with a compatible JDK:
javac JavaNetProbe.java
java JavaNetProbe https://api.example.com/health
~~~

On Windows PowerShell, the invocation is similar if `java`/`javac` from a compatible JDK are on `PATH`; if the service uses a dedicated JDK, choose the exact executable/JDK distribution. Do not inject source/JAR files into a production container outside change management. A JRE/distroless image may lack a compiler, source launcher, or shell.

### 11.3. Simulated Output and Interpretation

~~~text
java.version=17.0.x
java.vendor=Example JDK Vendor
java.home=/opt/java
host=api.example.com port=443
default ProxySelector class=sun.net.spi.DefaultProxySelector
JVM resolved address=198.51.100.20
JVM resolved address=2001:db8:0:0:0:0:0:20
direct TCP OK remote=198.51.100.20:443 local=/10.20.0.12:53042 ms=18
direct TCP FAILED remote=2001:db8:0:0:0:0:0:20:443 ms=2001
cause[0]=java.net.SocketTimeoutException
HTTP status=200
HTTP version=HTTP_1_1
~~~

Illustrative output, not experimental data. Direct IPv6 TCP timing out while HTTP returns 200 could happen because the client chose IPv4, used a proxy, fell back, or took a different path; from this output alone you **cannot determine** which IP the HTTP request used. To verify the actual IP/socket used, collect client metrics/captures at the exact time or library-level telemetry.

### 11.4. If the Application Uses Java 8

JDK 8 lacks `java.net.http.HttpClient`. With Java 8, `HttpsURLConnection` can perform a basic HTTPS check, but it still opens **a new connection** and does not reproduce Apache/OkHttp/gRPC production clients:

~~~java
import javax.net.ssl.HttpsURLConnection;
import java.net.URL;

public class LegacyHttpsProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Provide approved HTTPS URL");
        }
        URL url = new URL(args[0]);
        if (!"https".equalsIgnoreCase(url.getProtocol())) {
            throw new IllegalArgumentException("HTTPS only");
        }
        HttpsURLConnection connection =
                (HttpsURLConnection) url.openConnection();
        connection.setConnectTimeout(3000);
        connection.setReadTimeout(8000);
        connection.setInstanceFollowRedirects(false);
        try {
            System.out.println("HTTP status=" + connection.getResponseCode());
        } finally {
            connection.disconnect();
        }
    }
}
~~~

This Java 8 snippet uses GET by default without adding credentials; use only authorized endpoints and check whether the default proxy, trust manager, or hostname verification has been overridden in reality. Do not expect Java 8 `HttpsURLConnection` to exhibit the same HTTP/2/ALPN behavior as a gRPC client.

## 12. Probing Inside the Failing JVM: Highest-Fidelity Verification

### 12.1. Why Running a New JVM Is Still Not Enough?

A fresh JVM might resolve the hostname with a clean cache, open a fresh socket, read an updated truststore, and pick up new config while the production JVM still:

- Holds stale positive or negative A/AAAA cache entries from earlier.
- Holds a client object with a `ProxySelector`/`SSLContext` initialized before config changed.
- Holds pooled connections to an old backend/LB.
- Runs a custom NameResolver, Netty resolver, DNS-over-HTTPS, or a different sidecar route.
- Has a blocked event loop, saturated thread pool, or pool acquire wait.
- Holds different in-memory service account credentials/keystores.

Therefore, the best test is **attaching observation to the exact production client instance and request**. No public debug endpoint or full environment dump is needed.

### 12.2. Minimum In-Application Telemetry

At authorized observation points, record **selectively and redacted**:

~~~text
timestamp (UTC + timezone), request/correlation ID
service / replica / pod / process ID / JVM uptime
target scheme + host + port + route template (do not log token/query)
client library + version + HTTP protocol + configured timeout/deadline
proxy or direct route, DNS resolver type, chosen remote IP if available
connection new/reused, local endpoint if available
phase: resolve / pool-acquire / connect / TLS / write / read
elapsed_ms per phase, retry attempt, connection age
exception class + sanitized cause chain, gRPC status if applicable
server/proxy trace ID or upstream log reference if available
~~~

Never log Authorization, Cookie, proxy credentials, private keys, TLS session secrets, full query strings containing tokens, or passwords in JVM system properties. A diagnostic endpoint must be restricted to authorized users, audited, rate-limited, and removed/locked after diagnosis.

### 12.3. Two Types of Internal Probes to Distinguish

| Probe type | Strength | Limitation |
| --- | --- | --- |
| Calling `InetAddress.getAllByName`/opening `new Socket` inside the JVM | Tests Java DNS cache and direct network path in the same JVM | Still differs from custom resolver/proxy, pool, and TLS of the production client |
| Sending a probe through **the exact configured production client instance** | Uses real proxy, SSLContext, resolver, pool, middleware, and timeout policy | Probe GET/headers/target/load differ from real requests; can cause side effects if unbounded |

If errors occur after several hours idle, a probe creating a **new client** may succeed while the old client resets. That is **evidence requiring pool/lifecycle investigation**, not a reason to recreate the client on every request.

### 12.4. Do Not Turn Diagnostics into a New Operational Outage

A probe must: have deadlines and rate limits; use only GET/HEAD on safe endpoints; avoid sending real credentials unless approved; avoid logging full response bodies; never run stress/load tests; avoid opening floods of sockets; and avoid requiring restarts/redeploys outside the change process. When checking a live service, avoid automatically replaying POST/PUT calls with financial or state side effects.

## 13. Correlating Java Logs with OS, JFR, Packet Traces, and Server Logs

### 13.1. Same Time Window, Same Flow

A Java request typically crosses multiple boundaries:

~~~text
Java call site
  |
  +-- client queue / connection pool
  |
  +-- Java DNS resolver/cache (when lookup is actually needed)
  |
  +-- TCP (direct or to proxy)
  |
  +-- TLS/ALPN (to origin or inside proxy tunnel)
  |
  +-- HTTP/2 / HTTP/1.1 / gRPC
  |
  +-- sidecar / proxy / LB / server
  |
  +-- application handler / dependencies
~~~

At each boundary, record simultaneous traces: Java exception and elapsed time; actual remote/local socket; DNS/resolver info; proxy route; OS socket state; packet capture; proxy/server access logs. If host clocks differ, record the offset or compare timelines only at an appropriate precision—do not infer microsecond ordering.

### 13.2. Java Flight Recorder (JFR) — Conditional Telemetry

Some JDK/HotSpot versions support Java Flight Recorder. You can inspect active sessions with a read-only command when authorized:

~~~bash
jcmd 1234 JFR.check
~~~

JFR can help observe event durations related to socket read/write, threads, allocation/GC, and some network activity depending on JDK, recording settings, and event availability. It is not a packet capture and does not necessarily expose every DNS lookup or full TLS state. Starting a new recording on production is a **live JVM modification**: it adds overhead and requires an output path/quota, privacy review, and approval. Do not run `JFR.start` indiscriminately on a heavily loaded host.

Once approved, design: profile/settings, event thresholds, duration, retention, local storage, process identity, and correlation with request ID. Do not conclude "no JFR event → no socket activity" if the event was disabled or filtered by threshold.

### 13.3. Thread Dumps Reveal Pool/Event-Loop Waits

On HotSpot/OpenJDK with permission:

~~~bash
# Collect only under authorized procedures; dumps can be very large and sensitive.
jcmd 1234 Thread.print -l
~~~

If many threads are waiting to acquire from a connection pool or the event loop is blocked, requests can time out **before TCP connect**. A thread dump is a point-in-time snapshot; distinguish when it was taken versus when the failure occurred. Do not share raw dumps because stack frames or thread names can contain URLs/tenant data.

### 13.4. Packet Capture: Verify Whether TCP Is Actually Sent

In a lab or approved incident, run a short capture filtered to the known tuple:

~~~bash
# Linux example; this filter is only for DIRECT flow to the example IP.
# Avoid full payload; if the app uses a proxy, filter the proxy endpoint.
tcpdump -i any -nn -s 128 -c 100 \
  'host 198.51.100.20 and tcp port 443'
~~~

On Windows, `pktmon` can be used on appropriate components and correlated with ETL/drop events; `Get-NetTCPConnection` provides a socket snapshot but does not replace a packet trace. If Java uses an HTTP CONNECT proxy, the TCP handshake goes to `proxy.internal:3128` rather than `api.example.com:443`; if going through a service mesh, packets inside the container may go to a sidecar/local redirect before leaving the uplink.

**Layer-by-layer evidence interpretation:**

| Java/OS evidence | Packet evidence | Priority assessment |
| --- | --- | --- |
| `UnknownHostException` | No TCP SYN to origin | Likely pre-TCP failure: DNS/cache/resolver; DNS root cause not yet known |
| `ConnectException: refused` | SYN→RST | Host/middlebox rejection; verify sender and listener |
| Connect timeout | Repeated SYNs, no SYN-ACK at client | Lost response or connect path issue; need peer capture |
| Read timeout | TCP established; server has not sent app bytes | Need server logs, proxy timing, and pool/worker checks |
| TLS handshake error | TCP/TLS handshake present | Investigate JSSE/trust/SNI/protocol, do not call it TCP drop |
| Pool acquire timeout | No new SYN for the request | Prioritize client pool/resources, do not infer packet loss |

Packet captures do not directly show HTTP status over encrypted HTTPS. If the application already received HTTP 403/504, the transport layer may be working; check access logs and upstream timings.

### 13.5. Correlating with Server and Proxy to Confirm Boundaries

| Question | Client/JVM | Proxy/LB/Server |
| --- | --- | --- |
| Was the request sent? | Client trace, write completion, TCP data | Access log, connection/request ID |
| Which IP is the target? | Socket remote address, DNS chosen IP | LB/backend connection logs |
| Was a proxy involved? | Selector/route and actual peer | Proxy CONNECT/access log |
| How far did the TLS handshake get? | JSSE/client logs | TLS termination/access log |
| Which phase timed out? | Pool/connect/TLS/read/total timer | Upstream connect/response time, queue, app spans |
| Was the request retried? | Retry attempt/idempotency key | Multiple request IDs and server logs |

If client logs show a request ID that the server does not see, that is not enough to conclude packet drop: the request may not have left the client pool, may have gone through a different proxy, been blocked by WFP/NetworkPolicy, failed TLS before HTTP, or server logs may not record pre-handler failures.

## 14. Designing Falsifiable Comparison Tests

Instead of randomly "running a few more commands", formulate a **specific hypothesis** and a measurement capable of disproving it.

### 14.1. Sample A/B Matrix

| Hypothesis | Test A | Test B | Supporting outcome | Caveat |
| --- | --- | --- | --- | --- |
| JVM cached old IP | Resolve in failing JVM | Resolve in new JVM/same pod | Old JVM has old IP, new has new IP | Must check actual socket/IP and pool |
| Java uses different proxy than curl | Record production client route/peer | Curl forced proxy/direct on same route | Only Java's route fails | Curl still differs in TLS/auth/HTTP stack |
| JVM truststore differs from OS | HTTPS via JSSE with same JDK/config | Curl/OpenSSL with same SNI/peer | Java PKIX fails, curl trust OK | Must check for custom SSLContext |
| IPv6 path broken | Java connects to each A/AAAA separately | OS route/capture for both families | IPv6 times out, IPv4 succeeds | Do not change global JVM flags |
| Stale pooled socket | Trace reused vs new connection in same client | Compare first call after idle vs retry | Only reused socket resets | Must check LB idle timeout |
| Pool saturation | Client pending acquire metrics | OS SYN count and pool active/idle | Acquire timeout emits no SYN | Do not immediately increase pool size |
| Slow server app | Java request/read timing | Proxy/backend trace with same ID | Server slow in exact window | May be unrelated to DNS/TCP |

### 14.2. Designing Tests to "Change Only One Variable"

For example, testing IPv4/IPv6:

1. Fix **the same pod/container, close timestamp, same hostname, same port**.
2. Use a Java probe to list A and AAAA with the same Java runtime.
3. Test direct TCP to each IP; record source address/interface and timeout.
4. If production uses a proxy, **separate** proxy tests completely; do not use direct results to draw conclusions about the proxy.
5. If the difference between IP families is clear, check route/ACL/return path/captures and the client library.
6. Only propose policy/flag changes after establishing owner, evidence, and rollback.

### 14.3. Pinning Host/SNI When Fixing an IP

When replacing DNS resolution with a test IP, do not change an HTTPS URL to `https://198.51.100.20/` and compare directly, because **Host/SNI/hostname verification** will change. `curl --resolve` typically preserves the URL hostname and only overrides curl's resolution:

~~~bash
# Only on authorized endpoints/IPs; do not add credentials.
curl --resolve api.example.com:443:198.51.100.20 \
  --connect-timeout 3 --max-time 10 \
  https://api.example.com/health
~~~

This is still **curl**, not the JVM DNS cache or production connection pool. If production goes through a proxy, `curl --resolve` may not pin the origin target as intended because the proxy handles DNS; record the actual route and check tool help. Never use `-k` or disable hostname verification to force a test to succeed.

### 14.4. When Test Retries Can Cause Harm

Do not send bursts of requests for "enough samples" when the backend has quotas/billing or side effects. Retrying a POST/PUT/transaction can create duplicate data if the server finished processing while the client timed out reading the response. Use authorized GET health endpoints, rate limits, request IDs, and log inspection instead of replay whenever possible.

## 15. Triage Workflow from Symptom to Evidenced Cause

~~~text
Java exception / gRPC status + request ID
                       |
                       v
Record phase, target, timestamp, replica/JVM
                       |
                       v
Read network namespace, route, proxy, JDK/client config
                       |
                       v
JVM resolves hostname / chosen A-AAAA / actual peer
                       |
           +-----------+-------------+
           |                         |
           v                         v
     DNS/selection error       DNS/selection OK
           |                         |
           v                         v
  Cache/resolver/NSS          Pool acquire / TCP connect
                                     |
                            +--------+--------+
                            |                 |
                            v                 v
                        TCP fail           TCP OK
                            |                 |
                            v                 v
                     Route, RST,            TLS/ALPN
                     SYN, policy              |
                                          +---+---+
                                          |       |
                                          v       v
                                       TLS fail  TLS OK
                                          |       |
                                          v       v
                                  JSSE/CA/SNI   HTTP/gRPC
                                                  |
                                                  v
                                     Proxy/backend/timeout/status
                                                  |
                                                  v
                             Correlate Java logs + OS/capture + peer logs
                                                  |
                                                  v
                           Conclusion/limits + next falsification test
~~~

**Detailed operational sequence:**

1. **Identify the error:** full exception cause chain, request ID, sanitized normalized URI, HTTP method, status, and deadline.
2. **Scope the impact:** one JVM/pod or many? Within the same incident window? Any correlation with deploys, DNS changes, cert rotation, or idle/load?
3. **Identify the JVM:** process/PID, JDK vendor/update, uptime, Java executable, client implementation and config; do not dump secrets.
4. **Inspect the environment:** namespace, IP/source route, VPN/service mesh, proxy, OS resolver, and TLS trust context.
5. **Check DNS inside the JVM:** `InetAddress` or custom resolver output, cache TTL/policy, actual remote IP, IPv4/IPv6.
6. **Check pool and sockets:** did the request acquire a slot? Reused or new connection? Any SYN? Socket state/local bind?
7. **Check TLS:** cert chain, truststore/SSLContext, SNI, hostname verification, mTLS, ALPN/protocol.
8. **Check HTTP/gRPC:** redacted status/headers, redirects, proxy CONNECT, gRPC deadline/status, retries, and server traces.
9. **Cross-verify independently:** JVM client telemetry, OS sockets/captures, proxy/LB logs, and server access/app metrics at the same timestamp.
10. **Conclude:** evidenced failure domain, unverified causes, comparison conditions, and least-invasive next test.

### 15.1. When You Only Have 15 Minutes of Triage

Prioritize collecting five items before the issue disappears: **(1) cause chain + request ID, (2) JVM/pod/route identity, (3) actual target/peer/proxy, (4) timestamp/timeout phase, (5) server/proxy log match**. An authorized snapshot of JVM flags and socket state can help; do not spend the entire time running `nslookup` on a laptop outside the incident path.

## 16. Ten Real-World Diagnostic Scenarios

### Scenario A — `curl` Gets New IP, Long-Lived JVM Still Points to Old IP

**Symptom:** A Java service running continuously for days reports `ConnectException: Connection timed out` after the backend changed its IP; a freshly restarted service works.

**Observation:** `dig` and `getent` inside the container return `203.0.113.30`. Telemetry from the failing JVM records `198.51.100.20` as the remote peer; a fresh Java lookup/probe gets the new IP. No proxy is used. The new backend server works at the new IP.

**Hypothesis:** Positive `InetAddress` cache, custom library resolver, or old pooled connection retained the pre-change address.

**Discriminating test:** Record the actual socket IP, resolver type, cache policy/TTL, and connection age in the old JVM; compare with a fresh JVM using the same image/JDK. Verify timestamps against the DNS change.

**Valid conclusion:** "The old JVM is still using the old IP on failing requests; the issue lies in either cache/resolver or pool, not yet narrowed down." Do not conclude Java DNS TTL is the culprit without knowing whether the client uses `InetAddress`.

### Scenario B — Direct `curl` Returns 200, Java Fails via Proxy

**Symptom:** `curl https://api.example.com/health` from the app container succeeds; Java `HttpClient` times out.

**Observation:** Java's actual remote socket is proxy `192.0.2.10:3128`; curl went directly to origin `198.51.100.20:443` due to different env vars or `NO_PROXY` bypass. Proxy logs show CONNECT timeouts; direct origin path is normal.

**Hypothesis:** Proxy route/policy or proxy availability differs from the direct route.

**Discriminating test:** Inspect Java client config to record `ProxySelector`/route, run a curl test through the same proxy (no credentials in logs), and compare proxy access logs and connectivity to proxy IP/port.

**Conclusion:** Evidence points to the proxy path, **not "Java cannot reach the internet"**. Do not disable the JVM proxy if organizational policy requires egress through the proxy.

### Scenario C — TCP Succeeds but `PKIX path building failed`

**Symptom:** `Test-NetConnection`/`curl` succeeds; Java throws `SSLHandshakeException` with nested `CertPathBuilderException`.

**Observation:** TCP SYN/SYN-ACK/ACK succeeds. Java runs a JDK distribution with a custom truststore; `curl` uses the OS CA bundle. A TLS inspection proxy returns a chain signed by an internal CA; the JVM truststore lacks the corresponding trust anchor.

**Hypothesis:** JSSE truststore or chain differs from external tools.

**Discriminating test:** Confirm `java.home`, custom `SSLContext`, SNI, the chain on the exact route, and the truststore actually used by the client; inspect redacted client/server TLS logs.

**Conclusion:** Trust path can be confirmed once full certificate validation evidence is gathered. Never use a trust-all manager, `curl -k`, or disable hostname verification as a fix.

### Scenario D — Same Hostname, Java IPv6 Times Out While curl IPv4 Succeeds

**Symptom:** Java connect stalls for 3 seconds then times out; curl is fast.

**Observation:** DNS returns A and AAAA; a Java probe in the right JVM logs remote IPv6 `2001:db8::20`; curl connects to IPv4 `198.51.100.20`. Linux `ip route`/packet trace shows a missing IPv6 return route from the application subnet.

**Hypothesis:** Incomplete IPv6 path or different client address selection/fallback.

**Discriminating test:** Test direct TCP to each IP in the same namespace, record local address, SYN/response, and Java client protocol; compare route/capture/ACL for both families. Do not rely on `ping -4` success to draw conclusions about IPv6.

**Conclusion:** The IPv6 path needs investigation; changing global `preferIPv4Stack` is only a change option after impact analysis.

### Scenario E — Stale Keep-Alive Connection After LB Closes Idle Connection

**Symptom:** First request after 15 minutes idle fails with `Connection reset`; an immediate retry succeeds. A fresh curl process always returns 200.

**Observation:** Client telemetry indicates failure while reusing a long-idle connection, with no DNS lookup or new connect at request time. LB logs record idle connection closure; pool metrics show high idle connection age.

**Hypothesis:** Mismatched client–LB lifetime/idle timeout or keepalive configuration.

**Discriminating test:** Compare reused vs new requests through **the exact production client** in lab, inspect TCP FIN/RST timelines at both ends, pool keepalive config, and LB idle timeout.

**Conclusion:** Evidence points to stale pooled connections. Do not auto-retry non-idempotent write operations; do not create a new HTTP client per request to mask the error.

### Scenario F — JVM Times Out Before Any TCP SYN Is Sent

**Symptom:** Java reports total request timeout; packet capture shows no new SYN to the backend.

**Observation:** Reactor Netty/Apache client metrics show an excessively long pending-acquire queue; pool active is maxed out, event loop or worker saturated. Existing TCP connections remain ESTABLISHED.

**Hypothesis:** Connection pool exhaustion or application scheduling issue, not DNS/routing.

**Discriminating test:** Compare pending-acquire wait against deadline and throughput; inspect active/idle/pending, process CPU/threads, backend latency, and leak patterns. Authorized JFR/thread dumps if needed.

**Conclusion:** If a request times out **before acquiring a connection**, seeing no new SYN is expected. Do not conclude a firewall is blocking traffic just because the packet capture shows no traffic.

### Scenario G — `kubectl exec` curl Works but gRPC Client Is `UNAVAILABLE`

**Symptom:** A gRPC Java service in a pod reports `UNAVAILABLE`, while `curl -I https://api.example.com` from the pod succeeds.

**Observation:** Curl uses HTTP/1.1 to one path; Java gRPC uses HTTP/2 + ALPN through a service mesh; the ingress/proxy route accepts HTTP/1.1 but does not support or misconfigures the gRPC upstream. The gRPC cause chain contains transport/HTTP2 details.

**Hypothesis:** Protocol/ALPN/gRPC routing mismatch, not basic reachability.

**Discriminating test:** Use a safe gRPC health call/method with proper credentials/authority if authorized; compare TLS ALPN, HTTP/2 settings, gateway route, gRPC status/trailers, channel target, and deadline.

**Conclusion:** HTTP GET 200 only confirms a separate HTTP path. It does not prove the gRPC channel reaches the intended upstream.

### Scenario H — One Replica Fails, Another Replica Succeeds

**Symptom:** Same app and URL, yet pod A gets `UnknownHostException` while pod B does not.

**Observation:** Pod A runs on a different node, using a different resolver policy or DNS cache; pod B recently restarted while pod A has been running long. Or sidecar/pod labels match a different NetworkPolicy.

**Competing hypotheses:** (1) JVM negative DNS cache; (2) node-local DNS/NetworkPolicy issue; (3) custom resolver; (4) different proxy path.

**Discriminating test:** Compare `InetAddress` in each JVM, resolver logs, actual destination, pod/node identity, and network policy selectors in the same incident window. Testing from another pod in the same namespace is only an additional control.

**Conclusion:** "One replica fails" is scope information; it is not enough to blame node networking or DNS cache without comparing axes.

### Scenario I — Windows Java Process and PowerShell Test Differ

**Symptom:** A Java service running under a Windows service account cannot reach upstream; an admin opens an interactive PowerShell session and `Test-NetConnection` succeeds.

**Observation:** The two processes have different security identities; Java uses a service-configured proxy or custom truststore, whereas the PowerShell test only checks TCP. Java logs show a TLS/HTTP proxy error.

**Hypothesis:** Different proxy, truststore, process account/policy, or application client configuration.

**Discriminating test:** Record Windows service identity, authorized Java process PID/JDK/props, `Get-NetTCPConnection -OwningProcess`, client route, full exception, and proxy/server logs. Do not ask to run the service as admin just to "test".

**Conclusion:** A TCP test from PowerShell in a different security context does not prove the Java service has the same path or TLS trust.

### Scenario J — gRPC `DEADLINE_EXCEEDED` With No Network Drops

**Symptom:** gRPC call deadline is 2 seconds, client reports `DEADLINE_EXCEEDED`; DNS and TCP probes are normal.

**Observation:** The request reaches the server; server trace shows 1.3 seconds in queue and 1.0 second in database, totaling over the deadline. Packet capture shows handshake and bidirectional traffic, with no clear signs of host-side packet loss.

**Hypothesis:** Backend processing/queue/deadline budget rather than connection failure.

**Discriminating test:** Correlate client call ID, retry attempts, server receive/processing spans, queue/DB metrics, and total elapsed time. Do not use direct TCP success as sole standalone evidence.

**Conclusion:** Deadline expired on the request path; merely raising the deadline may mask latency/overload—identify the bottleneck.

### Scenario K — DNS Changed but Client Still Uses Old Connection

**Symptom:** JVM `InetAddress.getAllByName` returns the new IP, yet the application still sends requests to the old IP.

**Observation:** The client pool holds live connections to the old IP and uses keep-alive; DNS lookup only happens when establishing a new connection.

**Hypothesis:** Connection reuse does not force re-resolving the hostname.

**Discriminating test:** Record connection creation time/remote peer and pool reuse in the production client, comparing new vs reused connections.

**Conclusion:** The DNS cache may already be updated; the issue is connection lifecycle. Do not lower DNS TTL solely because of the IP difference.

### Scenario L — Java Reports Timeout, Proxy Returns 504 to Client

**Symptom:** Java requests time out after 10 seconds; another time the application receives HTTP 504 after 8 seconds.

**Observation:** Java TCP/TLS to the proxy is stable. Proxy access logs show elevated upstream connect/response time; backend thread pool is full, database is slow.

**Hypothesis:** Upstream application bottleneck; sometimes Java's total timeout fires before the proxy's 504.

**Discriminating test:** Correlate request IDs/timestamps, client/proxy timeout budgets, backend spans, and statuses; distinguish a Java timeout exception from an HTTP 504 response.

**Conclusion:** Two different manifestations of one latency chain can occur without any Java DNS/TCP failure.

## 17. Diagnostic Pitfalls to Avoid

1. **`curl` from laptop 200 → pod network is fine.** Wrong network namespace, route, and egress identity.
2. **`curl` in same container 200 → Java client will return 200.** Different cache, TLS, proxy, pool, JDK, and client library.
3. **`nslookup` OK → Java cannot throw `UnknownHostException`.** JVM cache/NameService or custom resolver may differ.
4. **`dig` returns new IP → Java has switched IPs.** JVM or connection pool may retain the old IP.
5. **Fresh `InetAddress` returns right IP → production client will open a new socket.** It may reuse an existing connection.
6. **Direct `Socket.connect` OK → HTTPS through proxy OK.** Two different paths.
7. **TCP established → TLS/HTTP/gRPC succeeds.** The transport layer does not imply upper layers succeed.
8. **`curl -k` 200 → certificate issue is gone.** Bypassing validation does not resolve trust.
9. **`SSLHandshakeException` → always missing CA.** Could be SNI, protocol, mTLS, cipher, algorithm constraints, or certificate clock.
10. **Java JDK defaults match OS CAs.** JDK distribution, truststore override, or custom trust manager may differ.
11. **Comparing hostname only while ignoring actual IP.** A/AAAA, proxy DNS, and NAT can change the destination.
12. **Looking only at root cause class, ignoring phase/timing.** Wrappers and timeout budgets can hide where time is spent.
13. **Connect timeout equals firewall block.** Need SYN/SYN-ACK and two-sided captures.
14. **`NoRouteToHostException` equals missing default route.** Can be policy routing/ICMP unreachable/filter depending on OS.
15. **No new SYN → network dropped packets.** Request may never have left the pool or reused a socket.
16. **Using shell `java -version` to infer production JDK.** Service may run a different binary/JRE.
17. **Treating `VM.system_properties` as the complete client config.** Many settings live in objects/libraries or security properties.
18. **Setting `-Dnetworkaddress.cache.ttl=0` is always right.** TTL is a Java security property and semantics depend on the JDK.
19. **`HTTPS_PROXY` is set → every Java client uses it.** Libraries and ProxySelector have their own configuration rules.
20. **Test proxy route does not match production proxy route.** Comparing direct vs CONNECT invalidly.
21. **Replacing an HTTPS URL with an IP for testing, dropping SNI/hostname.** Changes TLS conditions.
22. **Enabling unbounded verbose JSSE/JFR on production.** Can cause overhead and leak metadata.
23. **Printing all system properties/environment/headers.** Easily leaks passwords, tokens, topology, and certificates.
24. **Increasing timeouts/retries before separating pool vs backend.** Can amplify load and duplicate side effects.
25. **Receiving HTTP 403/504 and calling it packet loss.** This is an HTTP response; analyze status/gateway.
26. **gRPC `DEADLINE_EXCEEDED` → always transport failure.** Can be queue/handler/server dependency.
27. **A successful GET /health proves business POST APIs.** Routes/auth/backends and idempotency differ.
28. **Disabling TLS hostname verification, firewall, or proxy to "test".** Changes security paths; not equivalent evidence.
29. **Treating a trace with no packets as certain network drop.** Filters/namespaces/interfaces and pools can leave no packets on wire.
30. **Concluding root cause from one post-incident test.** DNS, LB, certs, and caches may have changed over time.

## 18. Guided Hands-On Labs

Perform the following labs in a lab environment, test container, or authorized environment. Do not send traffic to third-party systems, do not install tools into production images, and do not modify JVM flags/NetworkPolicy/firewalls outside the change process. Every exercise must include **hypothesis, measurement, observation, and bounded conclusion**.

### Lab 1 — Classify Exceptions by Network Layer

The instructor provides six redacted logs:

~~~text
E1  UnknownHostException: api.example.com
E2  ConnectException: Connection refused
E3  SocketTimeoutException: Read timed out
E4  SSLHandshakeException: PKIX path building failed
E5  HttpTimeoutException: request timed out
E6  gRPC StatusRuntimeException: DEADLINE_EXCEEDED
~~~

Requirements:

1. Record the **priority** investigation phase for each error without assuming the root cause.
2. For each error, propose two competing hypotheses.
3. Choose the highest-value **same-process-environment test**, one control test, and server/proxy traces to correlate.
4. Explain why `curl` succeeding has limited value for E3–E6.

**Answer guide:** E1 prioritizes JVM resolver/cache; E2 TCP route/listener/proxy; E3 read/server response or stale socket; E4 JSSE/trust/SNI; E5 total deadline and phases; E6 RPC deadline including queue/transport/server processing.

### Lab 2 — Compare Three Environment Levels

Learners have a Java service container and access to a GET endpoint in the lab:

1. Record version/identity of the real process (without dumping secrets).
2. Run `getent`/`curl` from the node if authorized; record timestamp, target, actual remote IP/proxy.
3. Run the same commands in the **app container** (if tools exist); record DNS/proxy/CA differences.
4. Run `JavaNetProbe` with the matching JDK/image in the lab; record Java IP, TCP connect, and HTTP status.
5. Build a table like Section 2.1: columns for execution location, network namespace, resolver, proxy, truststore, runtime, result.

**Pass criterion:** No row concludes "matches production client" without confirming cache/pool/SSLContext/client instance.

### Lab 3 — IPv4/IPv6 With One Broken Path

The lab has two simulated A and AAAA addresses; the IPv4 path works, while IPv6 has no return path.

1. Check DNS `A`/`AAAA` and Java `InetAddress`.
2. Test direct TCP to each IP with a short timeout; record source interface.
3. Compare Java's actual remote IP and `curl`'s remote IP.
4. Design a measurement at the peer to confirm SYN/SYN-ACK/route.
5. Write the conclusion: "IPv6 path shows signs of failure within lab scope; it is not proven that Java always picks IPv6 in production."

### Lab 4 — Proxy vs Direct and HTTPS Trust

The instructor prepares a toggleable proxy and a test TLS chain:

1. Run direct `curl` along the authorized path.
2. Run curl through the **designated** proxy (without saving auth credentials).
3. Confirm Java's configured proxy selector and actual socket peer.
4. For TLS errors, compare JDK truststore/SSLContext and OS CA; keep hostname/SNI intact.
5. Classify proxy TCP errors, HTTP CONNECT errors, and JSSE TLS errors into three distinct steps.

**Pass criterion:** Never use `-k` or trust-all to turn a test into "pass".

### Lab 5 — DNS Cache and Connection Pool

In a lab with controlled DNS record changes or a mock resolver:

1. Record the initial lookup and actual connection IP.
2. Keep the service alive long enough, then update the lab record as planned.
3. Compare the old JVM, a new JVM, and the existing HTTP client.
4. Note whether any request reuses an old pooled socket; correlate time/TTL.
5. Explain how `InetAddress` can return the new IP while the pool keeps sending over a TCP connection to the old IP.

**Pass criterion:** Do not conflate "DNS cache issue" with "socket reuse" without observing connection identity.

### Lab 6 — Pool Saturation or Backend Latency

The instructor provides traces:

~~~text
requestId=a   pool_acquire=1900ms   tcp_connect=not_started
              total_deadline=2000ms  error=request timeout

requestId=b   pool_acquire=10ms     tcp_connect=25ms
              tls=45ms             backend=3200ms
              total_deadline=2000ms  error=request timeout
~~~

Requirement: Explain why `requestId=a` emits no new TCP SYN, whereas `requestId=b` may have an established connection yet miss the deadline due to the backend; select metrics/threads/packets/server logs to inspect.

**Answer guide:** `a` requires investigating pool queue/capacity or contention; `b` requires server latency and timeout budget. Do not lump both into "network timeout".

### Lab 7 — gRPC Differs from HTTP GET

Configure a lab gateway to return HTTP GET 200 while gRPC does not serve the proper HTTP/2 route.

1. Verify gRPC channel target, authority, TLS/ALPN, and transport type.
2. Compare HTTP GET via curl against a safe gRPC health call.
3. Inspect the gRPC `UNAVAILABLE` cause, gateway logs, and gRPC server logs.
4. Point out where HTTP/1.1 success stops proving anything about the gRPC path.

### Lab 8 — Write a Report and Falsification Test

Pick one of Scenarios A–L. Draft an incident report using Section 20 that includes:

- **Two competing hypotheses** with supporting/refuting evidence.
- **Two control measurements**, one inside the JVM or the exact production client instance if the lab allows.
- One uncontrolled difference between the probe and real requests.
- One next test that does not require a restart or changing truststore, DNS, or firewall.
- Conclusion stating confidence level and who is authorized to execute the next step.

**Pass grading:** The submission clearly states that "same pod/container" ≠ "same JVM", "same JVM" ≠ "same client instance", and shows how to correlate requests with peer logs by time.

## 19. Twenty Self-Check Questions and Answers

**Q1.** Why does `curl` returning 200 on a node not prove Java inside a Kubernetes pod can connect successfully?

**Answer:** The node may differ from the pod in network namespace, source IP, egress policy/sidecar, DNS resolver, proxy, CA bundle, and timing; curl also differs in JVM cache and client implementation.

**Q2.** Is `curl` run via `kubectl exec` inside the app container equivalent to a production Java request?

**Answer:** No. It is a new process with a different JVM `InetAddress` cache, live `SSLContext`, custom resolver, interceptors, connection pool, and in-app settings.

**Q3.** Which probe level is closest to the real Java failure?

**Answer:** Telemetry/probes using **the exact production client instance inside the failing JVM**, with the same target, request semantics, configuration, deadline, and timing; differences in method/headers/load must still be recorded.

**Q4.** Does `UnknownHostException` mean the DNS server is definitely dead?

**Answer:** No. It could be JVM negative cache, hosts/NameService/custom resolver, policy, or different timing.

**Q5.** Why can Java and `getent` return different addresses?

**Answer:** Java `InetAddress` has its own cache/policy and libraries can have custom resolvers; `getent` goes through NSS/libc. Timing and network namespace can also differ.

**Q6.** Is `networkaddress.cache.ttl` a universal `-D` system property?

**Answer:** No. It is a Java security property on common JDKs; check `java.security`/security API and the actual JDK's semantics.

**Q7.** Is it a contradiction if `InetAddress` returns the new IP while HTTP requests still go to the old IP?

**Answer:** No. The HTTP client may be reusing a pooled TCP connection created when DNS pointed to the old IP.

**Q8.** Does a successful direct `Socket.connect` to the origin prove the HTTP CONNECT proxy path works?

**Answer:** No. A direct socket bypasses proxy authentication, the CONNECT handshake, proxy policy, and a different route.

**Q9.** Why is shell `HTTPS_PROXY` not enough to infer the Java client uses that proxy?

**Answer:** Java `ProxySelector` and client libraries have their own configurations; not every library reads env vars with curl's semantics.

**Q10.** Does `ConnectException: Connection refused` necessarily mean the backend application is down?

**Answer:** No. The RST/reject could come from the origin, a proxy, or another device; check the actual destination, listener, and capture/logs.

**Q11.** How does `SocketTimeoutException: Read timed out` differ from `HttpConnectTimeoutException`?

**Answer:** Read timeout usually happens while waiting for data after connection establishment; connect timeout occurs during TCP establishment. Determine the library wrapper and timeout semantics.

**Q12.** Can `SSLHandshakeException: PKIX path building failed` occur after TCP connect succeeds?

**Answer:** Yes. TCP is only transport; Java's truststore/SSLContext/certificate chain/policy can reject the TLS handshake.

**Q13.** Why is testing `https://IP/` not an equivalent control for `https://hostname/`?

**Answer:** Host, TLS SNI, and hostname verification/certificate SAN may change, even if the IP connection is identical.

**Q14.** Does HTTP GET returning 200 prove gRPC over HTTP/2 succeeds?

**Answer:** No. gRPC depends on HTTP/2/ALPN, channel resolver/LB, authority, trailers/status, deadline, and a dedicated upstream route.

**Q15.** When a Java request times out with no new TCP SYN, what should you check?

**Answer:** Pool acquire/queue, reused connections, event loop/thread starvation, retries, and capture scope before inferring network drops.

**Q16.** Do `Get-NetTCPConnection`/`ss` prove an HTTP request entered the app server?

**Answer:** No. They provide a socket state snapshot; HTTP/TLS/application behavior must be checked via access/server/proxy logs by request ID.

**Q17.** If a freshly restarted JVM succeeds while an older JVM fails, does that prove DNS TTL is broken?

**Answer:** No. Check caches, live proxy/SSLContext, pooled sockets, loaded credentials, runtime config, and resource exhaustion.

**Q18.** Why shouldn't raw `jcmd VM.system_properties` output be pasted verbatim into a ticket?

**Answer:** It can contain passwords, tokens, internal endpoints, and keystore paths. Extract/redact only authorized fields.

**Q19.** Does `DEADLINE_EXCEEDED` in gRPC automatically prove packet loss?

**Answer:** No. The deadline can be consumed in queuing, resolution, connect/TLS, server handler, or dependencies; per-phase telemetry and traces are needed.

**Q20.** What is the best technical conclusion when Java fails, curl is OK, and proxy/SSLContext/pool haven't been verified yet?

**Answer:** "The two tests yield different results but are not equivalent in environment/client configuration; there is insufficient evidence to isolate the root cause. Record actual destination, proxy, Java client instance, DNS/cache, TLS context, and timeout phase."

## 20. Incident Report Template: Comparison Conditions Must Be Explicit

~~~text
INCIDENT / OWNER / SCOPE:
  System name, service, replica/pod/host:
  Severity, affected customers/requests count:
  Request ID (redacted), timestamp and timezone:
  Symptom / exception class / sanitized cause chain:

JAVA PROCESS (LIVE):
  PID, uptime, user/service account, JDK vendor/version/update:
  Java executable/java.home, relevant JVM flags (redacted):
  Client library + version, actual client instance/type:
  DNS resolver/cache policy, IPv4/IPv6 preference:
  ProxySelector/client-specific proxy (redacted):
  SSLContext/truststore/key material TYPE (do not record secrets):
  Pool active/idle/pending, connection reused/new:
  Connect/read/total timeout and RPC deadline:

NETWORK PATH:
  Host/pod/container ID, namespace, source IP/interface:
  Requested scheme/host/port/path template/method:
  JVM resolved addresses; actual remote peer IP:port:
  Proxy/sidecar/LB/egress gateway and NAT mapping:
  OS route, TCP SYN/ACK/RST or capture reference:
  Time window, clock offsets between client and server:

CONTROL TESTS:
  Test 1: location + timestamp + tool/JDK + target + route:
  Test 1: DNS result, TCP/TLS/HTTP/gRPC result:
  Test 2: location + timestamp + tool/JDK + target + route:
  Test 2: DNS result, TCP/TLS/HTTP/gRPC result:
  Axes that are genuinely identical:
  Axes that are DIFFERENT or UNKNOWN:

EVIDENCE:
  JVM application logs/metrics/JFR/thread dump references:
  Client socket state and capture references:
  Proxy/LB/sidecar logs, request ID correlation:
  Server HTTP/gRPC/app trace and upstream timing:
  Reason packets are present/absent; capture limitations:

HYPOTHESES:
  H1: ...; supporting evidence ...; refuting evidence ...
  H2: ...; supporting evidence ...; refuting evidence ...
  Root cause: confirmed / likely / not established
  Next test that can falsify H1/H2:
  Owner, authorization, risk, expected output, rollback:

DATA HYGIENE:
  Do not store tokens/passwords/cookies/private keys/raw env dumps.
  Artifact ACL, retention, redaction, and access record:
~~~

### 20.1. Examples of Conclusion Phrasing

**Accurate, observation-based:**

> Within the 10:05–10:06 window, JVM process A timed out while the production client used proxy P; `curl` run inside container B went direct and received 200. The two tests are not equivalent in proxy route and Java client. Proxy P recorded CONNECT timeouts in the same request window; verify the proxy/upstream path before changing DNS.

**Insufficiently grounded:**

> Curl is OK, so the network is OK, just restart Java or change DNS.

**Accurate, when sufficient controls exist:**

> Client telemetry recorded the request stalling for 1,900 ms in pool acquire before creating a TCP connection; a capture in the same window showed no new SYN, and the pool pending queue hit its limit. The evidenced conclusion is pool waiting; the cause draining the pool (leak or slow backend) still requires checking per-connection lifecycle and backend timing.

### 20.2. Pre-Sign-Off Checklist

- [ ] Exception class and complete **secret-redacted** cause chain included.
- [ ] DNS, route/TCP, TLS, HTTP/gRPC, and pool/deadline distinguished.
- [ ] Actual JVM process/JDK verified, not just shell `java -version`.
- [ ] Same/different network namespace, user, source IP, and proxy documented.
- [ ] Actual remote IP/port recorded or marked UNKNOWN, not just hostname.
- [ ] JVM `InetAddress`, custom resolver, and OS/curl DNS distinguished.
- [ ] Verified whether tests used the real client instance or a fresh JVM/client.
- [ ] Truststore/SSLContext/SNI/ALPN compared if TLS is suspected.
- [ ] Connection reuse/pool/deadline inspected when timeouts occur.
- [ ] Client, proxy/LB, and server logs correlated by request ID/timestamp.
- [ ] At least one competing hypothesis and a falsifying test included.
- [ ] No tokens, passwords, cookies, private keys, or raw environment dumps in artifacts.
- [ ] Any runtime/network changes requested through owner and change process.

## 21. Knowledge Summary

In Java network incidents, the useful question is not "does `curl` work?" but **"Under which conditions does this test match the failing request, and under which conditions does it differ?"**. Start from the exception and phase timing, determine the actual target/peer, JVM, and client instance, and only then correlate DNS, route, TCP, TLS, HTTP/gRPC, and backend logs.

The differences between tests on a node, in the same pod, in the same container, in a fresh JVM, and in the live JVM **are not minor details**. They are usually the key to explaining why a test tool returns 200 while the application still fails. **Conclude strictly within the scope of measured evidence and always explicitly state unknowns before proposing configuration changes.**
