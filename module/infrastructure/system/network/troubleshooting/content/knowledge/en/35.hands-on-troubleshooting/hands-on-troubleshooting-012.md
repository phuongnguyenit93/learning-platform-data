# Comparing IPv6 Failures Against Client IPv4 Fallback

A service `https://api.lab.example/health` returns two DNS records: `A = 198.51.100.25` and `AAAA = 2001:db8:42::25`. From the same Pod, `curl -4` returns HTTP 200 in about 80 ms; `curl -6` reports `Network is unreachable` or times out; while plain `curl` sometimes returns HTTP 200 yet slowly takes 300–1000 ms. One operator sees “HTTP is still 200” and marks the network healthy. Another sees AAAA in logs and concludes “the app already uses IPv6.” Both conclusions can be wrong: the HTTP client may **attempt IPv6 and fall back to IPv4**, whereas another application tries IPv6 only or waits through a longer timeout, causing real user errors for one cohort.

Precisely, you need to answer: *Which addresses did the hostname return? Which address did the client actually try, in what order, and with what timing? Did IPv6 fail at DNS, route, TCP, TLS, or HTTP? When did IPv4 start and did it succeed? Is the client bound to a proxy, connection pool, HTTP/3, or custom address-selection behavior?* One passing `curl -4` proves **the IPv4 path in that test** works—not that IPv6 is healthy; and a final HTTP 200 does not erase the initial IPv6 attempt failure.

This lesson belongs to the **Hands-On Troubleshooting** chapter of the `NETWORK_TROUBLESHOOTING` module. This module trains you to analyze symptoms and impact scope, then verify DNS, IP, routing, TCP, TLS, and HTTP using measurement commands, packet captures, and logs to isolate causes rather than guessing configuration edits. This lesson ties those layers together in **a realistic dual-stack case**, covering *Happy Eyeballs* (coordinated IPv6/IPv4 connection attempts), client-specific fallback differences, and security constraints when pinning an address family.

> **Safety and scope:** All `198.51.100.0/24`, `203.0.113.0/24`, and IPv6 `2001:db8::/32` addresses are documentation ranges; the hostname `api.lab.example` used here is hypothetical. Never use these values to judge a real service's health. Run probes only against authorized targets, accounts, source networks, request counts, and time windows. Never bypass corporate proxies, disable TLS certificate verification (`-k`/`--insecure`), open firewalls broadly, disable IPv6 node/fleet-wide, alter DNS/routes/NetworkPolicies, enable full-payload captures, or trigger production failover just to test. Logs/captures can expose topology, credentials, tokens, or user data; stick to read-only metadata, bounded packet/time caps, and redaction. Configuration changes require an owner, change plan, rollback, and post-change verification.

---

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Distinguish **having an AAAA record**, **having a local IPv6 interface**, **having an IPv6 route**, **completing an IPv6 TCP connect**, and **completing HTTPS over IPv6**.
2. Explain differences between DNS/OS address sorting (RFC 6724 guidance), client connection strategies (Happy Eyeballs and variants), and application retry behavior.
3. Distinguish sequential IPv6→IPv4 fallback from staggered concurrent connection racing (*connection racing*), without assuming every client uses the same algorithm.
4. Cross-check A/AAAA records, source address selection, routing tables, firewall/NetworkPolicy, and actual TCP SYN/SYN-ACK per address family.
5. Explain why HTTP 200 after fallback never proves IPv6 is healthy and why an IPv6 timeout may not fail the final user request.
6. Understand why `curl -4/-6`, browsers, Java, Go, Node.js, Python, gRPC, and various HTTP libraries produce differing results.
7. Separate the effects of HTTP forward proxies, SOCKS, service meshes, VPNs, NAT64/DNS64, tunnels, and differing IPv6/IPv4 edges.
8. Verify TLS SNI, hostname/certificate SAN, truststore, and HTTP Host remain intact when pinning an IP for testing.
9. Identify missing IPv6 routes, firewall drops, TCP RSTs, differing TLS certs, backend HTTP errors, PMTU/ICMPv6 Packet Too Big, and QUIC fallback.
10. Read packet captures and event timestamps to correlate IPv6 attempts, IPv4 attempts, and final responses without mistaking a retry for a fresh request.
11. Build a source/destination/protocol test matrix, formulate falsifiable hypotheses, and preserve security boundaries and rollback capability.
12. Write scope-bounded conclusions, design post-change verification, and build per-family regression detectors.

## 2. Reference Practice Scenario and Network Diagram

Assume an authorized architecture with the following components:

```text
                 DNS resolver
                     |
                     |  api.lab.example
                     |  A    = 198.51.100.25
                     |  AAAA = 2001:db8:42::25
                     v
      Client Pod in zone-west (dual-stack name)
              10.42.1.27 / maybe IPv6
                   |
                   | OS route selection / egress policy
          +--------+-------------------------+
          |                                  |
       IPv4 TCP                             IPv6 TCP
  src 10.42.1.27:ephem                src [v6-client]:ephem
  dst 198.51.100.25:443              dst [2001:db8:42::25]:443
          |                                  |
     IPv4 gateway / NAT                  IPv6 gateway / ACL
          |                                  |
       Edge A                             Edge B
          +----------------+-----------------+
                           |
                    TLS (SNI, SAN)
                           |
                       HTTP /health
```

This is a *logical* diagram and does not guarantee every Pod has global IPv6 or that both IPs reach separate edges. A Pod receiving DNS AAAA may still have IPv4-only egress. A forward proxy can cause both branches at the **client** to connect to the proxy while the proxy chooses IPv4/IPv6 toward the origin. Draw the **observable** topology before reasoning.

### 2.1. Initial Problem Data (Simulated)

| Source | Result | Signal |
|---|---|---|
| DNS A | `198.51.100.25` | IPv4 candidate present |
| DNS AAAA | `2001:db8:42::25` | IPv6 candidate present |
| `curl -4`, same Pod, authorized direct | HTTP 200, ~80 ms | End-to-end IPv4 path works |
| `curl -6`, same Pod, authorized direct | Connect timeout or network unreachable | IPv6 path non-functional; isolate layer |
| Unforced `curl` | Occasional HTTP 200 ~350 ms | Possible IPv6 fail then IPv4 success, or other cause |
| Java application | Some requests ~3 s or timeout | Client behavior/connection pool differs; unknown |
| Client→proxy | Unknown | Must not overlook proxy decision |

Never assert the fallback mechanism from this summary table alone. Conclude only after observing actual connection attempts, timings, and remote `IP:port`.

## 3. Five Layers to Separate When Saying “IPv6 Is Broken”

| Layer | Minimum evidence | Valid conclusion | Not yet proven |
|---|---|---|---|
| DNS | AAAA returned / DNS error | Resolver returns/omits address | Whether IPv6 has a route or app chose it |
| Local interface/route | Local IPv6 addr, route lookup | Kernel has a candidate path | Firewall, return route, or live service |
| TCP/UDP transport | SYN/SYN-ACK/RST or QUIC transport telemetry | One flow to specific `IP:port` | TLS trust and HTTP |
| TLS/identity | SNI, cert chain, handshake outcome | Peer TLS verified | Business HTTP handler |
| HTTP/application | Status, body/contract, request ID | Endpoint/app meets contract | Whether other families/paths work |

Example: DNS AAAA is valid and IPv6 TCP connects cleanly, yet the leaf certificate on the IPv6 edge omits `api.lab.example` from SAN → **TLS configuration error at the IPv6 endpoint**, not IPv6 routing, even while IPv4 full HTTPS passes. Keep the exact layer and failure signature crisp throughout the investigation.

## 4. Exact Terminology: Address Selection, Fallback, Happy Eyeballs

- **Dual-stack name:** an FQDN publishing both A and AAAA, without guaranteeing every client has both IPv4/IPv6 connectivity.
- **Address-family selection:** logic ordering/prioritizing IPv4 and IPv6 addresses before or during connect.
- **Sequential fallback:** client tries the first address, waits for error or full timeout, then tries the next address. Total latency can become large if the first timeout is long.
- **Happy Eyeballs:** a family of connection algorithms reducing user delay when one family/address performs poorly by staggering or racing candidates; RFC 6555 is the predecessor and RFC 8305 describes v2. **Actual implementations and parameters vary by client and version**.
- **Connection racing:** attempts may overlap; whichever TCP connection succeeds wins, while the losing attempt is canceled or ignored.
- **Application retry:** a logical request retrying after HTTP/TLS/connect failure, possibly against a different IP/proxy; distinct from TCP family racing within a single connect.
- **Connection reuse/pool:** subsequent HTTP requests reuse an existing socket/TLS connection and **perform no new DNS lookup, TCP SYN, or family selection**.
- **Degraded IPv6 masked by fallback:** final HTTP succeeds via IPv4 while IPv6 route/TCP/TLS remains broken, causing other clients to fail.
- **Address candidate ≠ socket attempt:** DNS and `getaddrinfo` may return a long list, yet the client does not necessarily attempt every address.

### 4.1. There Is No Universal “Happy Eyeballs Switch” Across All Apps

Browsers, curl/libcurl, Java APIs, Netty, Node.js, Go's dialer, OS networking frameworks, and gRPC transports use different algorithms, timeouts, caches, and fallback rules. Some try IPv4 first; some try IPv6 first; some race; some require explicit IPv6-only without fallback. Identify the exact **process/client library/version/config** behind the failing requests rather than extrapolating from `curl` on the same host.

## 5. DNS A/AAAA Are Inputs, Not Connection Outcomes

Example:

```bash
# Read-only DNS queries. Replace hostname with authorized endpoint.
dig +time=2 +tries=1 A api.lab.example
dig +time=2 +tries=1 AAAA api.lab.example

# Fetch addresses via OS resolver stack where available.
getent ahostsv4 api.lab.example
getent ahostsv6 api.lab.example
```

Questions to answer:

1. Which resolver answered? Same namespace/source as the app?
2. Do search domains, split-horizon/private DNS, DNS64, or caches alter the answer?
3. What are the TTL and sample timestamp? Any negative caching or stale records?
4. Single or multiple A and AAAA records? Does ordering rotate per query/load balancing?
5. Any DNSSEC/validation errors, SERVFAIL, timeout, NXDOMAIN, or simply absent AAAA?
6. Does a forward proxy or SOCKS remote DNS prevent the app from resolving origin hostnames directly?
7. Does the app maintain a connection pool, custom DNS resolver, or hardcoded IPs?

**Note:** `dig` normally queries DNS directly by its own logic; `getent` consults OS NSS/`getaddrinfo`, which may filter via `AI_ADDRCONFIG` and local IPv6 interface state. Java's `InetAddress` or native client transports add their own caching/behavior. Thus `dig AAAA` returning a record does not prove the JVM received or prioritized it.

### 5.1. Present AAAA Does Not Mean IPv6 Is Ready

Even when a hostname returns AAAA, the source host may lack an appropriate global/ULA IPv6 source address, lack a route, suffer broken Neighbor Discovery, hit firewall blocks on ICMPv6/443, hit an unlistening IPv6 edge, or hit a TLS hostname mismatch. Layer the evidence per Section 3 before modifying DNS records or global IPv6 config.

## 6. RFC 6724 and Address Selection Policy

RFC 6724 specifies destination/source IPv6/IPv4 sorting rules using policy tables, scope, labels, precedence, matching source addresses, and other rules. On some OSes, `getaddrinfo` sorts results using this policy or variants; elsewhere, client libraries run independent resolvers/sorting.

**Three decisions never to conflate:**

1. **DNS answer order**: RRsets returned in the resolver's order.
2. **Address candidate order**: OS/client post-sorting order of connection candidates.
3. **Actual connection selection**: which IP an HTTP client actually attempts TCP/UDP against, on what schedule, and which socket it picks on completion.

An AAAA appearing first in `dig` does not prove IPv6 TCP SYN went out first, or that the final request used IPv6. Source address selection matters too: a route lookup may find a next hop yet lack a valid IPv6 source address under policy.

### 6.1. Never Edit Production Policy Tables to “Prove a Hypothesis”

Systems expose knobs for IPv4/IPv6 precedence (such as OS address-selection policies or JVM flags), yet edits impact DNS, databases, service meshes, VPNs, and every process on the host. Before proposing edits, capture OS/JDK/client version, active policy, real socket traces, rollback, and regressions across both families. Never apply fleet-wide policy overrides as a default cure for one broken endpoint.

## 7. Happy Eyeballs Is Not Simply “Wait for IPv6 Timeout Then Try IPv4”

Simplified model of connection racing:

```text
t=0 ms       Resolve candidates: AAAA v6, A v4
t=10 ms      Start IPv6 TCP connect attempt [2001:db8:42::25]:443
t=260 ms     IPv6 not yet connected; start IPv4 attempt 198.51.100.25:443
t=300 ms     IPv4 SYN/SYN-ACK complete; choose IPv4 connection
t=302 ms     Cancel/ignore losing IPv6 candidate according to client
t=360 ms     TLS verified; HTTP request begins
t=390 ms     HTTP 200 received
```

These timestamps are **purely instructional**, not mandatory RFC/client defaults. Different Happy Eyeballs implementations use differing candidate schedules, connection attempt delays, DNS resolution delays, race windows, or policies. Another client might initiate IPv4 immediately upon a fast IPv6 error, wait several seconds, or omit Happy Eyeballs altogether.

### 7.1. Connection Timeout and Family Delay Are Separate Parameters

- **Fallback/racing delay:** interval before launching an attempt for the other address family in racing algorithms.
- **Per-attempt TCP connect timeout:** how long a single attempt waits for SYN/SYN-ACK or failure.
- **Overall client connect/request deadline:** budget for the entire operation (DNS, connect attempts, TLS, HTTP) per library.
- **App retry backoff:** delay before retrying a logical request after connection or response failure.

A 5-second connect timeout **does not** mean the client waits 5 seconds before trying IPv4; Happy Eyeballs can start IPv4 while IPv6 is still pending. Conversely, a strictly sequential client may wait through the entire IPv6 timeout before attempting IPv4.

## 8. Three Timelines Sharing HTTP 200 Yet Carrying Different Meanings

**Scenario A — Only IPv4 attempted:**

```text
t=0    DNS client has v4 candidate, chooses IPv4
t=40   IPv4 TCP connected
t=90   HTTPS response 200
No evidence of IPv6 attempt in request.
```

**Scenario B — Fast IPv6 failure, IPv4 fallback:**

```text
t=0    IPv6 connect attempted
t=4    OS returns ENETUNREACH for v6
t=6    IPv4 connect attempted
t=50   IPv4 established
t=105  HTTPS response 200
IPv6 broken, but small user impact in this attempt.
```

**Scenario C — IPv6 blackhole, IPv4 started later:**

```text
t=0    IPv6 SYN sent; no SYN-ACK
t=250  IPv4 connect started while v6 pending
t=290  IPv4 established
t=350  HTTPS response 200
IPv6 broken with visible ~250 ms selection penalty.
```

**Explanation:** All three yield HTTP 200, yet only B and C show evidence of an IPv6 attempt, and C exposes a family-selection latency penalty. If a client logs only overall HTTP 200 or `time_total`, you cannot tell the three apart. You need per-connect attempts, selected remote IP, and timestamps/packet events.

## 9. When Can You Truly Call It a “Successful Fallback”?

An accurate conclusion requires at least:

1. The same logical operation (`request ID`/`attempt ID`) has both IPv6 and IPv4 candidates.
2. Evidence confirms the **client actually started** an IPv6 attempt (connect event/TCP SYN or connect error).
3. The IPv6 attempt failed under measured conditions, with its error class known.
4. The client started IPv4, and the final chosen/active socket is IPv4.
5. TLS/HTTP over IPv4 completed per contract—not merely TCP ACK.
6. Elapsed intervals are measured from one monotonic clock or synchronized timestamps, never by subtracting clocks across unsynced hosts.
7. Proxies, retries, or connection reuse did not distort v4/v6 roles or request identity.

If you only observe `curl -6 FAIL` and `curl -4 PASS` across **two separate commands**, you may state “the IPv6 path failed and IPv4 path passed in these two probes”; you have **not** proven the production client performs automatic fallback.

## 10. Preparing an Observation Log Before Running Commands

Capture template for every measurement:

| Field | Example |
|---|---|
| UTC time, timezone/clock source | `2026-12-08T03:00:00Z`, client wall UTC |
| Environment/source | `cluster-demo` / Pod UID / container / AZ |
| Process/client library | Observed `curl 8.x` / Java HTTP client version |
| Logical target | `https://api.lab.example/health` |
| Resolver | OS DNS server, A/AAAA records, TTL |
| Proxy | DIRECT / HTTP proxy / SOCKS / sidecar / UNKNOWN |
| Source socket | `IP:ephemeral port`, IPv4/IPv6 |
| Attempt destination | Actual remote `IP:port`, family, timestamp |
| Failure | `ENETUNREACH` / timeout / refused / TLS alert / HTTP status |
| Selected connection | IPv4/IPv6 socket actually used by client |
| TLS+HTTP | SNI, verification status, response/body contract |
| Correlation | Request ID, trace ID, connection ID / 5-tuple |
| Coverage | Packet drops, offloads, retries, sample count |
| Constraints | Permissions, rate limit, secrets excluded |

Distinguish **request-level duration** from **connect attempt duration**. One logical request may spawn multiple TCP attempts or retry after an HTTP error; never double-count attempt failures as user failures.

## 11. Defining “Same Environment” Rigorously

A comparison is valid only when variables outside the factor under test are controlled:

- Same Pod/network namespace, source subnet/egress identity, and node/AZ where possible.
- Same proxy configuration and security policy; never switch from proxied to direct arbitrarily.
- Same hostname/SNI, port, HTTP method, and auth/test tenant.
- Same resolver view and sufficiently close timing so caches/routes do not shift unintentionally.
- Same IPv4/IPv6 candidate set, client version/config, and timeout budget.
- Same release/backend/edge selection, or explicitly note differences.
- Same connection reuse state: fresh TCP/TLS vs warm pooled connection.
- Same output breakdown: DNS, route, connect, TLS, HTTP, and overall.
- Bounded attempt counts and rates; never overload the service.

If `curl` runs on the node host while the Java app runs inside a Pod with its own NetworkPolicy, the two tests **are not equivalent**. If `-4` routes `curl` via an IPv4 proxy while Java hits origin over direct IPv6, that is even less of a matched control test.

## 12. Inspecting Local Addresses, Source Selection, and Per-Family Routes

Read-only Linux inspection commands inside the **exact namespace**:

```bash
# Interface addresses: loopback/link-local/ULA/global.
ip -br addr
ip -4 addr show
ip -6 addr show

# IPv4 and IPv6 route tables/rules.
ip -4 route show
ip -6 route show
ip -4 rule show
ip -6 rule show

# Route lookup to documentation destination IPs in lab.
ip -4 route get 198.51.100.25
ip -6 route get 2001:db8:42::25
```

**How to interpret:**

- Lacking an applicable `ip -6 route`, `ip -6 route get` returns an error → connection can fail locally before sending SYN.
- Having link-local `fe80::/10` does not prove reachability to global IPv6 destinations; link-local also carries interface scope.
- Having a v6 default route does not guarantee firewalls, Neighbor Discovery, or the destination are reachable; TCP/packet evidence is still needed.
- With multiple source addresses, policy routing/VRF may pick an unintended source or create asymmetric paths.
- Post-incident kernel route snapshots do not reliably reconstruct historical routing state.
- Running commands in a different network namespace from the app can return completely different routes.

Never alter `sysctl`, Router Advertisements, `ip -6 route add`, or disable IPv6 on production without owner and change approval.

## 13. TCP, TLS, and HTTP: Three Separate Measurements

### 13.1. IPv6 TCP Connect Is Not an HTTPS Pass

```bash
# TCP probe to authorized v6 endpoint; nc flags vary by implementation.
nc -6 -vz -w 3 2001:db8:42::25 443

# IPv4 counterpart.
nc -4 -vz -w 3 198.51.100.25 443
```

`nc -6` or `nc -4` may not exist in every `nc` build; check version/help first. TCP PASS only proves listener/route connectivity to `IP:port`; it checks neither certificate/SNI nor application HTTP logic.

### 13.2. HTTPS by Hostname with Identical TLS Security Policy

```bash
# Both tests generate HTTPS traffic; target authorized endpoints only.
curl -4 --verbose --connect-timeout 5 --max-time 15 \
  'https://api.lab.example/health'

curl -6 --verbose --connect-timeout 5 --max-time 15 \
  'https://api.lab.example/health'
```

`-4`/`-6` constrains the address family **curl connects to** per tool support. Behind an **explicit HTTP proxy**, that may control the family to the proxy hostname rather than origin: verify remote sockets, CONNECT requests, and proxy logs. Never pass `--noproxy '*'` to dodge mandatory proxies or disable TLS validation just to get a green result.

### 13.3. HTTP Outcome Must Match the Service Contract

A connection succeeding at TCP and TLS can still yield HTTP 401/403/502/503, redirects, or invalid payloads. Pick GET/HEAD probes **according to the service contract**—do not substitute HEAD on endpoints supporting only GET or hit mutating write APIs. Capture the response origin (proxy/CDN/backend) and request ID, not only the final status code.

## 14. Curl Timing Breakdown: Reading Cumulative Milestones

Example against an authorized endpoint:

```bash
curl --silent --show-error --output /dev/null \
  --connect-timeout 5 --max-time 15 \
  --write-out 'ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total} code=%{http_code}\n' \
  'https://api.lab.example/health'
```

In `curl`, `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are typically **cumulative milestones from transfer start**, not additive per-stage durations. To approximate phases on a straightforward fresh direct connection, subtract consecutive milestones and document assumptions.

Example:

```text
ip=198.51.100.25
dns=0.010 tcp=0.315 tls=0.365 first=0.420 total=0.455 code=200

DNS approx:            10 ms
Until TCP connect:    315 ms from transfer start
TCP phase gross:      315-10=305 ms (may include family racing)
TLS incremental:      365-315=50 ms
TLS ready->first:     420-365=55 ms
Body drain:           455-420=35 ms
```

Do not automatically attribute the entire 305 ms to an IPv6 penalty without proving an IPv6 attempt and its timing. Proxies, DNS cache, connection reuse, and client connection strategy alter this decomposition.

## 15. Observing Curl's Connect Attempt Order Without Guessing from HTTP Status

In labs or authorized endpoints, `curl` timing logs compare DNS/trying/connect events:

```bash
# Avoid verbose when URLs, headers, cookies, or proxy auth carry secrets.
# Use only on unauthenticated health endpoints.
curl --verbose --trace-time \
  --connect-timeout 5 --max-time 15 \
  --output /dev/null \
  'https://api.lab.example/health'
```

Look for lines analogous to `Trying [2001:db8:42::25]:443...`, `Trying 198.51.100.25:443...`, `Connected to...`, and the HTTP outcome, depending on curl/libcurl version. Log wording changes across releases; never depend on fixed phrasing from one build. For TLS, `--verbose` prints connection details and request headers; omit it if bearer tokens or cookies are sent. Never enable full `--trace` in production just to inspect payloads.

### 15.1. Read Relative Order Without Assuming Packets Hit the Wire

`Trying IPv6` generally marks when the client initiated a connect attempt toward that candidate; it does not prove the NIC transmitted a SYN. If the kernel rejects locally with `ENETUNREACH`, zero TCP SYNs appear on the wire. Pair client connect logs with packet captures on the exact interface or OS socket traces, recording clock latency and source.

### 15.2. An IPv4 Success Might Involve Zero IPv6 Failure

A client may receive two DNS candidates, prioritize IPv4 first due to RFC 6724/source policy, succeed cleanly, and never try IPv6 at all. Claiming “IPv4 fallback fixed an IPv6 timeout” is wrong if **no IPv6 attempt occurred**. Never infer attempts solely from AAAA existence or nominal Happy Eyeballs support.

## 16. Pinning an IP While Preserving HTTPS Hostname, SNI, and Host

To compare two destination IPs for the **same hostname** without weakening TLS validation:

```bash
# IPv4 edge example, direct path only where authorized.
curl --resolve 'api.lab.example:443:198.51.100.25' \
  --connect-timeout 5 --max-time 15 \
  'https://api.lab.example/health'

# IPv6 edge example; bracket syntax varies by curl build.
curl --resolve 'api.lab.example:443:[2001:db8:42::25]' \
  --connect-timeout 5 --max-time 15 \
  'https://api.lab.example/health'
```

Over direct HTTPS, the URL hostname continues driving SNI, HTTP `Host`, and certificate verification, while `--resolve` overrides curl's address lookup for `host:port`. Behind an explicit HTTP forward proxy, **the proxy may perform its own DNS/CONNECT to origin**, so client-side mapping may not pin the origin edge. Inspect actual sockets and proxy logs; never use `--noproxy` to bypass policy.

### 16.1. Never Test a Hostname via an IP-Literal URL and Suppress Verification

`https://[2001:db8:42::25]/health` places an IPv6 literal in the URI. Certificates are usually issued for `api.lab.example` without the IP literal in SAN, causing verification failure even on a healthy server. Use the hostname URL with supported resolution overrides, or test TLS via `-servername` and hostname verification; **never** pass `curl -k` to hide family differences.

## 17. Impact of Curl's Happy Eyeballs Parameter Choices

Some libcurl builds provide options such as `--happy-eyeballs-timeout-ms` to tune the head start before initiating the opposite-family connection where supported:

```bash
# Staging example with approval; verify curl version first.
curl --help all | grep -i happy
curl --happy-eyeballs-timeout-ms 250 \
  --connect-timeout 5 --max-time 15 \
  'https://api.lab.example/health'
```

**Do not** assume every version shares identical defaults, semantics, or interactions with proxies/QUIC; check `curl --version` and exact build documentation before interpreting results. Shortening the delay can mask IPv6 failures by starting IPv4 sooner without fixing IPv6 routing, listeners, or TLS. Test flags only in approved staging/experiments with recorded baselines and durations; never tune flags production-wide “to diagnose.”

### 17.1. A Flag Controls One Tool, Not Every App's Algorithm

`curl -4`, `curl -6`, and `--happy-eyeballs-timeout-ms` govern **curl** alone—not Java `HttpClient`, Apache HttpClient, OkHttp, Chromium, Go `net.Dialer`, or gRPC socket creation. Curl runs serve as controlled baselines, not direct measurements of the production application.

## 18. Explicit HTTP Proxies Change Where the Client Connects

When HTTPS requires a forward proxy:

```text
Logical URL: https://api.lab.example:443/health

Client -> proxy.corp.example:3128   (TCP v4 or v6 to PROXY)
          |
          | HTTP CONNECT api.lab.example:443
          v
Proxy -> 198.51.100.25:443 OR [2001:db8:42::25]:443
         origin DNS/address selection may happen at proxy
          |
          v
      Origin TLS (SNI api.lab.example) -> HTTP
```

A passing `curl -6` may mean only “client connected over IPv6 to **the proxy**,” while the proxy reached origin via IPv4. A failing `curl -4` can happen because the proxy itself publishes only AAAA even while origin IPv4 is healthy. Record **both legs** independently.

| Measurement | Leg: client→proxy | Leg: proxy→origin |
|---|---|---|
| DNS | Proxy FQDN A/AAAA at client | Origin resolution per proxy policy |
| Family | Actual TCP socket to proxy | Actual TCP socket to origin |
| TCP | Proxy port reachability | Origin TCP/edge reachability |
| TLS | Possible TLS to proxy in HTTPS-proxy setups | Origin TLS inside CONNECT, or proxy-terminated TLS |
| HTTP status | CONNECT response (407/403/200) | Origin HTTP status through tunnel |
| Logs | Client/proxy access logs | Proxy egress/upstream/edge logs |

`CONNECT 200` is not origin HTTP 200. `407 Proxy Authentication Required` happens before origin; never mistake proxy 407 for an origin TLS cert failure. Never bypass required proxies or log `Proxy-Authorization` headers during checks.

### 18.1. Transparent Proxies/Service Meshes Also Alter the Path

With Envoy sidecars, iptables/eBPF redirection, service meshes, or cloud egress gateways, the app believes it connects to a remote origin IP while OS traffic actually traverses a local listener/proxy first. Log namespaces, socket IP/ports, proxy downstream/upstream logs, post-NAT source addresses, and selected family per leg. If app callbacks succeed thanks to proxy IPv4 fallback, do not claim the original app implements Happy Eyeballs.

## 19. SOCKS, Remote DNS, and IPv4/IPv6 Semantics

SOCKS4/5 differs from HTTP CONNECT. Clients may pass the hostname for proxy-side resolution (*remote DNS*) or resolve locally and hand the IP to the proxy. Behavior depends on SOCKS version/API/config.

- Absence of client DNS AAAA lookups may occur because the proxy resolves origin.
- `UnknownHostException` fires before any SOCKS handshake if the library resolves locally.
- Client→SOCKS proxy may use IPv4 while proxy→origin uses IPv6.
- Cases where the proxy lacks IPv6 routing while the client has IPv6 require probing at the failing leg.
- An established SOCKS tunnel does not prove origin TLS/HTTP succeeded.

Never conflate SOCKS proxies, HTTP forward proxies, transparent egress meshes, and application retries.

## 20. IPv6 TCP Succeeds Yet IPv6 HTTPS Fails

Consider:

```text
Client -> [2001:db8:42::25]:443
IPv6 SYN, SYN-ACK, ACK = PASS
TLS ClientHello with SNI api.lab.example sent
Peer certificate SAN = api-v6.lab.example only
TLS hostname verification = FAIL
IPv4 endpoint 198.51.100.25:443 cert SAN includes api.lab.example
IPv4 HTTPS = PASS
```

Root cause sits in **the IPv6-facing edge's TLS configuration**, not IPv6 routing. TCP Happy Eyeballs may pick IPv6 cleanly, and many HTTP clients **do not fall back to IPv4 after a TLS certificate validation error** because it is a security/semantic failure rather than TCP unreachability. Never assume “Happy Eyeballs automatically falls back to v4 on TLS errors.”

### 20.1. SNI, SAN, and CA Form One Verification Set

Testing via an IP literal without sending the right SNI can cause the edge to serve a default certificate and mislead diagnosis. Verify using:

```bash
# Fresh TLS handshake to exact IPv6 endpoint with SNI and hostname verification.
openssl s_client \
  -connect '[2001:db8:42::25]:443' \
  -servername api.lab.example \
  -verify_hostname api.lab.example \
  -verify_return_error </dev/null
```

Bracketed IPv6 syntax for `s_client -connect` varies across OpenSSL builds/versions; if unsupported, bind via authorized host mapping/tooling. The OpenSSL truststore on a test box may differ from a JVM or browser; never assume every client passes/fails identically to OpenSSL.

## 21. HTTP/2/gRPC Connection Reuse Can Mask Newly Broken IPv6

A gRPC channel opened over IPv4 TCP/TLS at 09:00 can serve thousands of streams through 10:00 without re-querying DNS; HTTP calls at 10:02 keep passing even after IPv6 routing breaks. Meanwhile, a freshly started Pod opens new connections, attempts DNS/IPv6, and stalls.

```text
09:00  Pod A creates HTTPS/H2 connection via IPv4 -> PASS
09:30  IPv6 route to edge B breaks
10:00  Pod A reuses IPv4 connection -> HTTP/gRPC PASS
10:01  Pod B opens new connection -> tries IPv6 -> stalls -> IPv4 PASS
10:02  Client C is IPv6-only -> FAIL
```

**Checks:** compare fresh vs pooled connections, connection age/remote IP, client/Pod revisions, and callback/attempt timings without killing pools or rolling production just to sample. An `ss -tnp` snapshot of open sockets does not break down HTTP/2 streams or logical RPCs; use trace/gRPC request IDs.

### 21.1. gRPC Status vs TCP Success

HTTP/2 status 200 can carry failing `grpc-status` values in trailers; streams can fail with `DEADLINE_EXCEEDED`/`UNAVAILABLE` after TCP connects cleanly. Inspect per-RPC status, retries, channel resolution/balancer policies, and endpoints. Never declare gRPC healthy from a TCP connect PASS.

## 22. HTTP/3/QUIC and Address-Family Switching

QUIC normally runs over UDP/443 with TLS 1.3 integrated at transport, connection IDs, and path validation/migration depending on client/server. A browser may attempt HTTP/3 over IPv6 and fall back to HTTP/2 over IPv4 TCP, or migrate between IPv4/IPv6 mid-connection—combining **protocol fallback + family switching**, beyond pure TCP Happy Eyeballs.

Factors to separate:

- DNS A/AAAA alongside `HTTPS`/`SVCB`/`Alt-Svc` hints guide protocol/endpoint selection per client.
- UDP reachability to IPv6 origin/edge differs from TCP/443 and lacks SYN/SYN-ACK.
- HTTP 200 over TCP never guarantees UDP/443 QUIC is healthy.
- UDP `connect()` has no handshake proving the remote service answers.
- Encrypted QUIC payloads/packet numbers hinder passive stream correlation; rely on authorized endpoint transport metrics/logs.
- Silent browser fallback from H3 to H2 can mask broken UDP/IPv6 service while pages still load.

Never run TCP-only filters and claim “zero traffic” when clients speak QUIC/UDP. Never disable QUIC/IPv6 fleet-wide without evidence and change approval.

## 23. ICMPv6 Packet Too Big and IPv6 Path MTU

**Not every IPv6 failure happens at TCP connect.** A path can complete TCP handshake and TLS ClientHello yet stall once large payloads cross a smaller-MTU VPN/overlay. IPv6 routers do not fragment packets in transit like IPv4; the sending node depends on Path MTU messages (such as ICMPv6 *Packet Too Big*) to shrink segment sizes.

Diagram:

```text
Client sends IPv6 TCP segments / large TLS records
      |
      +-- Tunnel/edge with smaller effective MTU
               |
               +-- ICMPv6 Packet Too Big should inform source
               +-- If filtered/lost: retransmissions/stall on larger data
      |
IPv4 path with different PMTU behavior may continue working
```

Symptoms:
- `curl -6` to tiny endpoints passes while larger uploads/downloads stall.
- TCP SYN/SYN-ACK pass; larger data segments retransmit repeatedly.
- Large IPv4 payloads succeed due to differing paths/MTU/encapsulation—not different HTTP app code.
- VPN encapsulation shrinks effective IPv6 MTU directly.
- Essential ICMPv6 types support Neighbor Discovery/PMTU; blocking all ICMPv6 blindly is hazardous.

### 23.1. Bounded Verification

```bash
# Read-only interface MTU and IPv6 route. Do not modify MTU mid-diagnosis.
ip -br link
ip -6 route get 2001:db8:42::25

# When permitted, bounded metadata capture of TCP + ICMPv6.
sudo tcpdump -ni eth0 -s 128 -c 120 \
  'icmp6 or (ip6 and tcp port 443)'
```

If ICMPv6 Packet Too Big and matching retransmissions appear, inspect PMTU/MSS clamping/tunnel paths. Missing ICMPv6 in captures may reflect wrong interfaces/tunnel hooks, firewalls, or capture drops; absence of PTB alone does not prove firewall blocking. **Never** force MTU 1280 on nodes, block ICMPv6, or toggle offloads in production as a diagnostic experiment.

## 24. Neighbor Discovery, Router Advertisement, and IPv6 Reachability

An interface holding an IPv6 address does not guarantee Router Advertisements, Neighbor Discovery, prefix lifetimes, and policy rules are healthy:

- Link-local `fe80::` addresses never route globally like ULA/global addresses.
- Router Advertisements (RA) advertise default routers/prefixes where configured; VMs/Pods/CNIs may program static control-plane routes instead.
- Neighbor Solicitation/Advertisement (NS/NA) handles on-link resolution; firewall/ND drops make peers unreachable.
- DAD (Duplicate Address Detection), preferred/valid lifetimes, and deprecated addresses alter source selection.
- Interpret IPv6 hop limits and ICMPv6 errors accurately without assuming `ping6` failure equals universal TCP failure.
- Containers/overlays may hide node-level RA/ND mechanics behind CNI abstractions.

**Observations:** check `ip -6 addr`, `ip -6 route`, neighbor tables, and node/CNI logs per permissions. Even with healthy local ND, verify return paths, firewalls, and remote listeners.

### 24.1. Ping6 Does Not Substitute for HTTPS

ICMP Echo may be policy-blocked or rate-limited while TCP/443 passes, or vice versa. Ping6 RTT validates neither TLS nor HTTP status nor proxy CONNECT. Whenever using `ping -6` in labs, document exact hostname/IP family, source interface, and authorization; never treat its PASS/FAIL as equivalent to application transport tests.

## 25. Firewalls, NetworkPolicies, and IPv4/IPv6 Must Be Checked Separately

A rule described as “allow TCP/443” might apply only to an IPv4 CIDR while IPv6 sources/destinations sit outside the rule, or cloud SGs/NACLs support both families yet only IPv4 was provisioned. In dual-stack Pods, CNI plugins and NetworkPolicies vary in family support and semantics.

| Observation | Possibility | Falsifying check |
|---|---|---|
| IPv6 SYN leaves A, absent at B | IPv6 egress ACL, route, tunnel | Hop counters/captures, exact v6 address |
| IPv6 SYN reaches B, no SYN-ACK | LB listener/firewall, B kernel | B listener/capture, ICMPv6 |
| B emits SYN-ACK, A never sees it | Return route/stateful firewall, NAT | B TX, transit drops, A RX |
| IPv6 TCP established, TLS fails | SNI/chain/CA/ALPN/mTLS | TLS peer cert/alerts |
| TLS PASS, HTTP 503 | Backend/route selection/app | Proxy upstream target and request ID |
| IPv4 PASS, IPv6 FAIL | Differing family/path/edge/policy | Identical source/proxy, per-family traces |

**Safety:** never open `::/0` on all ports, delete NetworkPolicies, or turn off IPv6 protection globally just to force HTTP 200. Owners must write least-privilege rules specifying source/destination/protocol/port with security regression checks and rollback.

## 26. NAT64/DNS64 and IPv6-Only Environments

Inside IPv6-only networks, DNS64 can synthesize AAAA records from A records of IPv4-only targets, while NAT64 translates traffic between IPv6 and IPv4. Conversely, IPv4-only clients may use proxies/translators depending on design. Consequently:

- An AAAA seen at one source **may be synthetic** via DNS64 rather than authoritative from DNS.
- A successful IPv6 connect can traverse NAT64 to an **IPv4 origin**.
- An IPv6-only client has no native direct IPv4 socket to “fall back” to even if origin publishes an A record.
- Mixing DNS64 with DNSSEC, DoH, or custom app resolvers can create unexpected mismatches.
- 464XLAT provides another translation model on supported environments; never assume every mobile/edge network runs identical stacks.
- Proxies/egress gateways may translate address families at an intermediate hop.

When synthetic AAAA appears, document the resolver view, owner-provided NAT64 prefix/translator, and actual source/destination on both sides rather than assuming an “IPv6-native origin” from a single AAAA lookup.

## 27. Fallback Depends on the Runtime/HTTP Client Stack, Not Only the OS

| Runtime/client | Config/telemetry to inspect | What never to assume |
|---|---|---|
| Curl/libcurl | Version, `-4/-6`, proxy, Happy Eyeballs flags, remote IP | Every curl build shares identical delays |
| Browser | DNS resolver/DoH, connection racing, H3/H2 fallback, cache | Browser HTTP 200 proves IPv6 works |
| Java `HttpURLConnection` | JVM properties, resolver, socket attempts, proxy | Matches curl's exact algorithm |
| Java `HttpClient` (JDK 11+) | Client instance, proxy, HTTP/2 pool, connect timeout | Automatically falls back to IPv4 after TLS cert failure |
| Apache HttpClient/OkHttp | DNS/address iterator, route planner, connection pool | Honors every JVM `-D` proxy/family property |
| Netty/Reactor/gRPC | Native resolver/transport, address policy, event loop, channel | RFC 8305 enabled by default in all versions |
| Go `net.Dialer` | Dual-stack config, address list, fallback/race behavior per Go release | Custom dialers behave identically to `net/http` defaults |
| Node.js | Node version, DNS lookup ordering, family autoselection options | All Node versions try both families alike |
| Python `socket`/`asyncio` | `getaddrinfo`, socket family, async connect options | Raw sockets implement Happy Eyeballs automatically |
| SOCKS/HTTP proxy clients | Client→proxy vs proxy→origin selection | `-4/-6` always probes the origin directly |

**Conclusion standard:** only state “the client fell back” when per-attempt logs/captures exist or exact runtime behavior is verified in controlled tests. Custom dialers frequently disable fallback even when the base runtime offers it.

## 28. Java: JVM IPv4/IPv6 Properties and Candidate Verification

Relevant JVM networking properties:
- `java.net.preferIPv4Stack`: on many JDKs/platforms, restricts Java sockets to IPv4-only when enabled; broad process impact.
- `java.net.preferIPv6Addresses`: adjusts resolver ordering priority for IPv6 addresses per JDK/platform; **does not** create IPv6 routes.
- Positive/negative DNS cache TTLs, custom resolvers, and proxy selectors can make Java diverge from `dig`/`curl`.
- `-Dhttps.proxyHost`, `ProxySelector`, or transport-specific proxies determine whether **the socket connects to a proxy or origin**.
- `java.net.http.HttpClient`, Netty, and Apache differ in address iteration and connection pooling; never assume full RFC 8305 across all JDK APIs/versions.

Snippet printing candidates **without opening TCP connections**, for labs or authorized diagnostics:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

public final class AddressCandidates {
    public static void main(String[] args) throws UnknownHostException {
        String hostname = "api.lab.example";
        for (InetAddress address : InetAddress.getAllByName(hostname)) {
            System.out.printf("%s %s%n",
                address.getClass().getSimpleName(),
                address.getHostAddress());
        }
    }
}
```

This can trigger **DNS queries** (not zero network traffic). Running a standalone class in a separate JVM differs in properties, cache, network namespace, and vendor/version from production; it reflects *that test JVM's candidate lookup*, not production's final socket choice. Never dump full `System.getenv()` or `System.getProperties()` in runbooks since they may expose secrets.

### 28.1. JVM Flags Are Not Risk-Free IPv6 Fixes

Forcing `-Djava.net.preferIPv4Stack=true` breaks services needing IPv6-only backends while leaving broken IPv6 paths unresolved. Changing `java.net.preferIPv6Addresses` affects every listener, client, and dependency inside that process. Apply changes only via owners with staging verification, narrow scope, and rollback—and prioritize fixing the actual broken route, firewall, listener, or TLS identity.

## 29. Node.js, Go, Python: Version-Specific Control Checks

- **Node.js:** DNS result ordering and family auto-selection options vary across Node versions and HTTP client adapters. `dns.lookup` returning AAAA does not guarantee TLS sockets pick IPv6; check runtime `connectionAttempt` events where supported, `socket.remoteFamily`, and `remoteAddress`.
- **Go:** `net.Dialer` and `net/http.Transport` support dual-stack/fallback yet are altered by custom dialers, proxies, deadlines, and DNS resolver policies; record Go release, `RemoteAddr`, transport proxy settings, and per-address connect attempts when instrumented.
- **Python:** raw `socket.socket(AF_INET6)` explicitly uses IPv6 without automatic v4 fallback. `asyncio` supports Happy Eyeballs options on supported APIs/versions, though not every HTTP library enables them by default. Record `socket.getaddrinfo` candidates, client library, and actual peer.
- **Browsers:** DoH/DNS caches, speculative connects, HTTP/3/QUIC, and Happy Eyeballs diverge from CLI tools; use authorized browser net-export/diagnostics with redaction, never posting raw session tokens.

**Note:** Never extrapolate one test snippet across all releases; OS, network namespaces, proxies, and HTTP client stacks shape the final behavior.

## 30. Windows and macOS: Verifying the Exact Address Family

On Windows PowerShell, inspect IPv4/IPv6 state cleanly:

```powershell
# Read-only; does not change DNS/routing.
Get-NetIPAddress
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

# Per-family DNS queries; does not prove which address apps pick.
Resolve-DnsName api.lab.example -Type A
Resolve-DnsName api.lab.example -Type AAAA

# Using actual curl.exe if present; replace with authorized target.
curl.exe -4 --connect-timeout 5 --max-time 15 https://api.lab.example/health
curl.exe -6 --connect-timeout 5 --max-time 15 https://api.lab.example/health
```

`Test-NetConnection` against an IP/port measures TCP reachability without replacing HTTPS/TLS or simulating dual-stack clients. Across PowerShell builds, `curl` may be aliased to `Invoke-WebRequest`; invoke `curl.exe` explicitly for libcurl semantics. Never tweak system IPv6 preferences or disable adapters machine-wide “just to prove it.”

On macOS, inspect interfaces/routes with native OS tools and run `curl -4/-6`. Socket policies, VPN/network extensions, and browser/proxy rules differ from Linux; tests from a laptop outside VPN never represent production Pods.

### 30.1. Align Clocks and Timezones Across Hosts

When comparing client and server captures, record UTC/timezone, clock offsets, and timestamp origins; never subtract raw unsynchronized timestamps between two machines and label the difference one-way delay. Measure durations within **one process** via monotonic elapsed time, and correlate events across hosts using wall UTC with stated uncertainty.

## 31. Kubernetes Dual-Stack Pods/Services: Measurements That Mislead Operators

Kubernetes supports IPv4/IPv6 dual-stack depending on cluster/CNI and Service policy. Never infer a cluster is dual-stack simply because `kube-dns` returns AAAA for an external FQDN. Inspect accurately:

- Pod IPs: actual IPv4/IPv6 assigned at runtime.
- Service `ipFamilies`, `clusterIPs`, and EndpointSlice `addressType`.
- CNI routing for Pod→node→egress and NetworkPolicy support across both families.
- Node cloud SG/NACL, egress gateways/proxies, and NAT64 if present.
- Pod/sidecar network namespace, actual source and remote sockets.
- App DNS cache, CoreDNS, node-local DNS cache, or remote proxy resolvers.
- IPv6 return paths and neighbor/RA behavior on nodes/CNIs.
- Whether the backend listener binds the exact IPv6/IPv4 addresses.

Read-only commands on an authorized cluster:

```bash
kubectl config current-context
kubectl get pod client-pod -n demo -o wide
kubectl get pod client-pod -n demo -o yaml

kubectl get service api -n demo -o yaml
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api -o yaml
kubectl get networkpolicy -n demo
```

Pod status `Running/Ready` does not guarantee global IPv6 egress, TLS/HTTP health, or readiness of the **IPv6-facing endpoint**. Running `kubectl exec` in a sidecar differs in environment, resolver, and HTTP library from the app container despite sharing a netns. Never treat a debug Pod in another namespace as an equivalent control if NetworkPolicies/identities differ.

### 31.1. ClusterIP Services vs External DNS Are Different Tests

An in-cluster API may have dual-stack ClusterIPs while external hostnames hit distinct v4/v6 ingress endpoints. External FQDNs hitting public edges involve completely different DNS, certs, and network policies from ClusterIPs. Identify whether failing requests use internal Service DNS or external DNS, exact ports, and LBs/proxies before choosing capture points.

## 32. Load Balancers, CDNs, and Per-Family Routing

A service may attach IPv4 to Edge A and IPv6 to Edge B, or route an anycast VIP to different PoPs per ISP/AZ. IPv6 can reach a **different endpoint** under the exact same URL:

- IPv6/443 listener not enabled on Edge B.
- Certificate/CA bundle on B differs from A.
- IPv6 WAF policy or rate limits differ from IPv4.
- Origin pool on B targets a newer unready backend revision, returning HTTP 503.
- IPv6 egress addresses missing from allowlists even when IPv4 NAT egress is allowlisted.
- CDN IPv6 edge config/cache propagation lag.
- Proxy egress has only IPv4 to origin while clients connect over IPv6 to the proxy.
- Geo-routing/anycast sends DNS and selected edges differently by client ISP.

Do not lump every `curl -6 FAIL` into “IPv6 Internet is broken.” Isolate the exact endpoint/edge/boundary and compare a **matched cohort** (same hostname/path/identity/source, differing only in family) without stripping TLS verification.

### 32.1. BGP/Anycast Can Shift Edges Without Changing VIPs

Under anycast, the same IPv6 VIP can be announced by multiple PoPs over BGP. When route selection or convergence shifts, two requests targeting identical `AAAA=2001:db8:42::25` can land on **two physically distinct edges** with different listeners, certs, WAF rules, and backend pools. Unchanged DNS does not rule out a route shift; conversely, an `Established` BGP neighbor does not guarantee IPv6 flows hit the right PoP or have healthy return paths. Correlate source ASN/zone, FIB/routes, verifiable edge identity headers, TCP/TLS peers, and request IDs—never reset BGP/tunnels in production just to reproduce.

## 33. Bounded Packet Captures to Verify Family and Timing

In labs or authorized hosts/namespaces:

```bash
# Header metadata only, capped at 150 packets.
sudo tcpdump -ni eth0 -tttt -s 128 -c 150 \
  '(ip or ip6) and (tcp port 443 or udp port 443 or icmp6)'

# Single IPv6 TCP flow:
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'ip6 and host 2001:db8:42::25 and tcp port 443'

# Single IPv4 TCP flow:
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'ip and host 198.51.100.25 and tcp port 443'
```

**Key limitations:** `-c 150` caps packet count without bounding wall-clock time on low traffic; enforce runbook time limits in practice. `-s 128` may still capture SNI/headers/tokens in packets; enforce privacy/security approvals. `-tttt` prints local host timezone and does not sync clocks between hosts. Captures can also drop packets, miss offloaded/encapsulated outer/inner packets, or tap the wrong interface.

### 33.1. Fields to Correlate

For TCP:
- 5-tuple: source/destination IP/port + protocol, family.
- TCP flags (`SYN`/`SYN-ACK`/`ACK`/`RST`/`FIN`), seq/ack, payload length.
- Timestamp and clock/capture interface origin.
- Source egress/NAT translation, proxy downstream/upstream legs.
- TCP retransmits, SYN retry counts, expected vs actual return direction.
- Client/proxy TLS `ClientHello`/handshake events if logged.
- App/HTTP client request ID/connection ID.
- IP family actually **selected** for the final request.

Seeing an IPv6 TCP SYN and IPv4 TCP SYN close in time in `tcpdump` **does not prove** they belong to the same request: concurrent processes generate traffic too. Correlate PID/socket/time/ports. Behind a proxy, origin packets never appear at the Pod directly because sockets target the proxy.

### 33.2. Missing IPv6 SYN Has Multiple Explanations

| Observation | Priority hypothesis | Verification |
|---|---|---|
| Resolver omits AAAA | Name/IP family, DNS view | Exact resolver/QTYPE/TTL |
| Client picks IPv4 immediately | Candidate policy/sorting | Connection attempt events |
| IPv6 connect returns `ENETUNREACH` | Missing local route/source | `ip -6 route get`, zero wire SYNs |
| Proxy intercepts path | Socket targets proxy instead of origin | Proxy/sidecar logs |
| Capture on wrong interface/netns | Packet traverses tunnel/other iface | Routes, devices, capture source |
| Capture started late | Traffic already passed window | App timestamps/request ID |
| Offload/capture drops | Incomplete capture coverage | Capture drop stats/NIC counters |
| QUIC uses UDP | TCP-only BPF missed it | UDP/443 and QUIC telemetry |

**Never** infer “IPv6 wasn't tried” purely from an empty `ip and tcp port 443` filter or missing permissions.

## 34. Interpreting Connect Timelines and Latency Gaps

Suppose per-connect client logs show:

```text
UTC event time (one host)
03:00:00.100  resolver returns [AAAA=2001:db8:42::25,A=198.51.100.25]
03:00:00.102  attempt-v6 starts (family=IPv6, port=443)
03:00:00.106  v6 SYN leaves software TX capture
03:00:00.352  attempt-v4 starts while v6 pending
03:00:00.358  v4 SYN leaves software TX capture
03:00:00.378  v4 SYN-ACK received
03:00:00.379  selected socket IPv4=198.51.100.25:443
03:00:00.380  v6 attempt canceled by client
03:00:00.431  TLS established (SNI api.lab.example, verified)
03:00:00.456  HTTP 200 /health complete
```

Calculated:
- Interval from v6 attempt start to v4 attempt start = `250 ms`.
- v4 connect ≈ `27 ms` (`03:00:00.352→03:00:00.379`), noting capture points differ when mixing app vs kernel timestamps.
- Overall elapsed time from resolver response to complete ≈ `356 ms`.
- Client picked IPv4; the IPv6 attempt had not connected before cancellation.
- Never claim “IPv6 is completely unreachable” from an attempt canceled after 250 ms; run a controlled `curl -6`/route/peer capture test to learn why it had not completed.

### 34.1. Cross-Host Timestamps Require Clock Offset Calibration

If client TX logs IPv6 SYN at `03:00:00.106` while server RX logs it at `03:00:00.104`, raw one-way delay = `−2 ms` **cannot be physical time**. Measure clock offsets, timezones, software/hardware timestamp biases, and packet identity. When uncertainty is unknown, rely on same-host v6 SYN→SYN-ACK RTT and monotonic app connect durations rather than publishing false one-way latencies.

## 35. OS and Application Failure Matrix: Where Fallback Stops

| Symptom | Possible layer/cause | Fallback behavior to verify |
|---|---|---|
| DNS `NXDOMAIN` | Hostname absent in resolver view | Neither A nor AAAA available |
| DNS returns A only | No AAAA candidate in view | Direct IPv4; not fallback from v6 |
| DNS AAAA present, `ENETUNREACH` | Kernel lacks v6 route/capability | Some clients try IPv4 immediately |
| IPv6 `EHOSTUNREACH` / ICMPv6 unreachable | Neighbor/route/firewall path | Does client iterate to next address? |
| IPv6 SYN timeout | Drop, return path, unresponsive LB | Racing v4 or waiting full timeout? |
| IPv6 RST/refused | Remote listener/firewall reject | Does iterator try A record? |
| IPv6 TCP connected, TLS SAN fail | TLS identity, SNI, CA/trust | Many clients abort on security error without v4 fallback |
| IPv6 TLS PASS, HTTP 503 | Backend/edge routing/app | Do retries change IP or family? |
| Large IPv6 HTTPS stalls | PMTU/ICMPv6 PTB/flow control | v4 may work while v6 TCP connect passes |
| gRPC `UNAVAILABLE` | Transport/proxy/backend, multi-cause | Tie status to exact connection/attempt |
| QUIC UDP timeout/TCP fallback | UDP/IPv6 policy or QUIC path | Separate protocol + family switching |
| Java `ConnectException` | TCP/route/refused, nested cause | Never assume Java uses Happy Eyeballs |
| HTTP overall timeout | Pool/DNS/TCP/TLS/HTTP/retry | Trace per-phase; do not blame v6 blindly |

**Rule:** exception classes indicate the layer under suspicion yet may wrap lower-layer causes. Inspect nested causes, remote IP/family, and packet/log events before proposing fixes.

## 36. Hypothesis and Falsification Matrix

| Hypothesis | Prediction if true | Falsifying evidence |
|---|---|---|
| DNS omits AAAA for app | App resolver sees only A | App logs record AAAA candidate |
| OS lacks v6 route | `ip -6 route get` fails, `ENETUNREACH`, zero SYNs | v6 SYN reaches peer and SYN-ACK returns |
| v6 firewall drops | v6 SYN sent, zero inbound reply, drop logs/counters | v6 TCP establishes in same cohort |
| v6 server not listening | v6 SYN reaches peer, RST or no SYN-ACK | v6 listener active and TCP establishes |
| Wrong v6 TLS cert | v6 TCP connects, TLS verify/SAN fails | Peer TLS verified, HTTP 503 |
| v6 PMTU blackhole | Small transfers pass, large TLS/bodies stall | Large transfers pass on same path |
| Client sequential fallback | IPv4 starts only after v6 fails/times out | Overlapping v4/v6 SYN attempts |
| Client Happy Eyeballs racing | v4 starts while v6 still pending | Only one attempt after timeout |
| Client never tries IPv6 | Only v4 socket created | v6 connect event/TCP SYN in same request |
| Proxy originates IPv4 itself | Client socket hits proxy; proxy→origin is v4 | Direct v6 origin socket observed at app |
| Java vs curl DNS/cache/policy differ | Differing remote sockets/attempts | Matched client path/config/selected IP |
| Final 200 masks v6 loss | v6 fails, v4 picked, HTTP 200 | v6 selected and TLS/HTTP verified |
| IPv6-only client falls back to IPv4 | Requires IPv4 interface/translator/path | Zero v4 sockets or translators exist |
| DNS AAAA change is root cause | Failures track new record/edge on failing client | Sockets still target old IP ignoring AAAA |

Multiple hypotheses can hold true simultaneously (e.g., an IPv6 firewall drop *plus* client v4 fallback); your runbook must separate the **failure mechanism** from the **masking mechanism** instead of picking only one.

## 37. Safely Runnable Lab: Model and Conditions

Lab goal: reproduce *a server/service where IPv4 works and IPv6 intentionally fails to answer*, document how each client responds, and re-verify once the network owner repairs it—without ever disabling IPv6 or editing production routes.

**Minimum prerequisites:**

- A dedicated staging/lab environment with a valid hostname and trusted test certificate.
- DNS A/AAAA managed by the lab owner; never point real endpoints at documentation ranges.
- Permission to inspect network namespaces, routes, and packet metadata on the prober.
- A side-effect-free `GET` health endpoint with bounded timeouts and request rates.
- An active IPv4 path/port plus **one lab-owner preconfigured IPv6 fault scenario** (missing route, mock TCP drop, disabled listener, or TLS SAN error); never inject faults on shared infrastructure.
- Explicit proxy policy: direct allowed or mandatory corporate proxy (with permission to read both legs' logs if proxied).
- Recorded client library/version: curl, Java, and an actual app HTTP client.
- All placeholder times/addresses replaced by live inventory before starting.

### 37.1. Parameter Sheet Preparation

```text
Lab name: dual-stack-fallback-staging
FQDN: api.<approved-lab-domain>
A: <approved-v4>
AAAA: <approved-v6>
Source: <client-pod-uid / node / namespace / source-zone>
Proxy: DIRECT_ALLOWED or MANDATORY_PROXY
Security: TLS hostname verification ON; test identity only
IPv6 fault: preconfigured, recorded, lab-only
IPv4 behavior: expected PASS
Request: GET /health (idempotent)
Threshold: max 1 request per run per family, bounded timeout
Owner: <network-lab-owner>
Stop: unexpected production target, auth required, unapproved route
Capture: metadata only, packet/time cap and retention policy
```

**Never** fill `<approved-...>` with arbitrary customer addresses; the lab owner supplies endpoints and permissions. Commands below assume a cleared parameter sheet.

## 38. 14-Step Lab Workflow with Checkpoints

1. **Verify authorization:** staging namespace, app identity, approved proxy, and destination.
2. **Record clock/version:** client runtime/version, UTC timestamp, source netns/Pod UID, TLS trust.
3. **Read DNS:** A, AAAA, TTL, and client resolver; do not guess which candidate the client chooses.
4. **Inspect IPv4/IPv6 interfaces/routes:** source IPs, scope, policy rules, next hops.
5. **Check socket/proxy path:** whether process connects direct or proxied; actual remote IP.
6. **Run IPv4-only control:** one bounded `curl -4` or equivalent app client; log TCP/TLS/HTTP.
7. **Run IPv6-only control:** one bounded `curl -6` (watching proxy leg); log exact failing stage.
8. **Run unforced dual-stack client:** same target runtime; log per-address attempts and chosen family.
9. **Capture packet metadata:** bounded BPF/packet count started before probe on exact interface.
10. **Correlate event logs/captures:** v6 vs v4 TCP SYN/replies, timestamps, connection ID/request ID.
11. **Inspect TLS/HTTP:** SNI/SAN, verification outcome, app contract—not only TCP connect.
12. **Compare another client:** do Java/Go/Node/gRPC apps follow a different policy from curl?
13. **Write falsifiable conclusions:** separate IPv6 failure mechanism from client fallback behavior.
14. **Verify after lab-owner fix:** v6-only PASS, v4-only still PASS, default client behavior and security regressions PASS.

### 38.1. Result Recording Sheet Template

| Check | Family / next hop | Expected | Observed | Verdict |
|---|---|---|---|---|
| DNS A/AAAA | Client's resolver | Two candidates | Not run | UNKNOWN |
| IPv4 route | Source→IPv4 endpoint | Valid route | Not run | UNKNOWN |
| IPv6 route | Source→IPv6 endpoint | Per lab fault design | Not run | UNKNOWN |
| IPv4 TCP/TLS/HTTP | Actual IPv4 socket | HTTP 200 | Not run | UNKNOWN |
| IPv6 TCP/TLS/HTTP | Actual IPv6 socket | Classify failure | Not run | UNKNOWN |
| Dual-stack client | Connect attempts | Record v6/v4 timings | Not run | UNKNOWN |
| Proxied test (if any) | Client→proxy, proxy→origin | Two separate legs | Not run | UNKNOWN |
| Post-fix v6 | IPv6 TLS+HTTP | PASS | Not run | UNKNOWN |
| Post-fix v4 | IPv4 TLS+HTTP | PASS | Not run | UNKNOWN |

Never turn `UNKNOWN` into `PASS` without executing the lab. If inspecting a proxy is prohibited or an endpoint is absent, record the blocker with owner rather than editing infrastructure yourself to proceed.

## 39. Practice Case A — AAAA Present Yet Host Lacks Default IPv6 Route

**Symptom:** `dig AAAA api.lab.example` returns `2001:db8:42::25`; `curl -6` immediately reports `Network is unreachable`. `curl -4` returns HTTP 200. Normal browsers still load quickly.

**Evidence:** `ip -6 route get 2001:db8:42::25` finds no route; source packet capture records zero IPv6 TCP SYNs. Browser/client logs show the IPv6 attempt failing locally fast, followed by (or ordered with) IPv4 selection.

**Analysis:** DNS AAAA only supplies a candidate; it creates no IPv6 route. Either the client is intentionally IPv4-only, or production dual-stack egress routing is missing. Never cite final HTTP 200 as proof IPv6 works.

**Falsifying test:** if the exact same request shows an outbound IPv6 TCP SYN and returning SYN-ACK, “no route” fails to explain it. Verify exact netns and client policy before reporting.

**Safe action:** platform/network owner confirms intended IPv6 capability for the source rather than manually adding default routes or deleting AAAA.

## 40. Practice Case B — IPv6 Firewall Silently Drops SYN, IPv4 Wins Race

**Symptom:** Browser or `curl` returns HTTP 200 yet connect takes ~300 ms; IPv4-only takes 50 ms; IPv6-only connect times out.

**Data:**

```text
t=0    DNS A + AAAA
t=8    IPv6 SYN -> edge-B
t=258  IPv4 SYN -> edge-A while IPv6 pending
t=281  IPv4 SYN-ACK
t=330  TLS verified / HTTP 200
t=331  Client cancels IPv6 attempt
```

**Analysis:** Evidence supports connection racing and IPv4 selection. Unanswered IPv6 SYN can stem from firewalls, routes, or listeners; do not single out a firewall without peer/transit capture.

**Falsifying test:** IPv6 SYN-ACK actually arrived at the host yet the client ignored it due to another process policy; correlate sockets/captures. Network owner inspects IPv6/return-path rules and counters rather than opening `::/0` broadly.

## 41. Practice Case C — Immediate IPv6 RST, IPv4 Works

**Symptom:** IPv6-only receives connection refused; IPv4-only passes; default client passes with negligible delay.

**Evidence:** IPv6 SYN hits edge B and receives RST/ACK; `ss -ltnp` or LB listener config on B shows no IPv6/443 listener, or a firewall actively emits REJECT/RST.

**Analysis:** RST may come from the kernel listener or a middlebox rather than server application code. Clients often try IPv4 immediately upon v6 refusal; users notice little delay while IPv6 acceptance fails.

**Falsifier:** IPv6 TCP completes and TLS `ClientHello` appears → not refused on that same flow. Check logs where the RST originates and fix listener/policy via the service owner.

## 42. Practice Case D — Healthy IPv6 TCP Yet Wrong Certificate SAN

**Symptom:** `nc -6 -vz` passes; `curl -6 https://api.lab.example/health` reports certificate hostname mismatch; `curl -4` returns HTTP 200.

**Evidence:** IPv6 SYN/SYN-ACK/ACK succeeds, then during TLS handshake the peer presents a certificate lacking SAN `api.lab.example`; the IPv4 edge serves a valid cert.

**Analysis:** Fault lies in TLS identity at the IPv6 endpoint, not IPv6 transport. Happy Eyeballs may pick IPv6 because TCP succeeds, and **will not fall back to IPv4 after a security verification failure**, breaking user-facing requests.

**Falsifier:** under accurate SNI and client trust, the IPv6 cert passes and HTTP 503 appears post-TLS; investigate the backend instead. **Never pass `-k`** to manufacture a pass.

## 43. Practice Case E — Small IPv6 Payloads Pass, Large Bodies Stall Due to PMTU

**Symptom:** IPv6-only `GET /health` (~100 B) returns HTTP 200, yet downloading an 8 MiB file stalls over the same path; large IPv4 transfers pass.

**Evidence:** IPv6 TCP connect and TLS succeed, large TCP segments retransmit, tunnel MTU is smaller, and ICMPv6 Packet Too Big appears dropped/missing before reaching the source or failing to update the PMTU cache.

**Analysis:** Consistent with an IPv6 PMTU black hole, though app/proxy buffering or receive window limits can mimic it. Correlate segment sizes, seq/ACK patterns, tunnel paths, MTU, and ICMPv6 counters rather than reading `total` duration alone.

**Falsifier:** the IPv6 path delivers and ACKs the full payload cleanly while the app callback hangs decoding; PMTU does not explain it. Owners permit necessary ICMPv6 types per policy rather than disabling IPv6.

## 44. Practice Case F — Invalid IPv4/IPv6 Comparison Due to HTTPS Forward Proxy

**Symptom:** `curl -6` returns HTTP 200, leading an operator to conclude origin IPv6 works. In reality, proxy env vars are active; the client's TCP peer is an IPv6 proxy `[2001:db8:feed::10]:3128`, while proxy→origin connects over IPv4 `198.51.100.25:443`.

**Analysis:** `-6` controls only the client→proxy family, proving nothing about proxy→origin IPv6. Inspect proxy DNS/upstream socket logs/metrics while honoring allowlists/identity; never pass `--noproxy '*'` to bypass policy.

**Falsifier:** an authorized direct client socket to the IPv6 origin (without forward proxy) completes TLS/HTTP cleanly; that supplies IPv6 origin evidence from the actual source leg rather than proxied tests.

## 45. Practice Case G — Java Is Slow While Curl Is Fast for the Same Hostname

**Symptom:** Inside the same Pod, dual-stack `curl` finishes over IPv4 in ~250 ms, whereas Java `HttpURLConnection` hits a 3-second timeout or multi-second stalls. DNS A/AAAA are identical.

**Hypothesis:** Java's client stack/version, proxy config, IPv4/IPv6 preferences, DNS cache, or connection pool differ from `curl`. Never assume Java shares `curl`'s Happy Eyeballs timer.

**Tests:** inspect the exact Java process, JVM flags, HTTP library/client instance, DNS candidates, actual remote sockets, and per-connect attempt/exception causes under identical netns/proxy/URL/identity. One Java client might use a different HTTP proxy or attempt IPv6 only.

**Falsifier:** Java actually connected IPv4 rapidly and spent the delay inside TLS/HTTP/backend; then “Java waited for IPv6 timeout” fails. Never apply `-Djava.net.preferIPv4Stack=true` fleet-wide as a quick fix.

## 46. Practice Case H — IPv6 TLS Passes Yet HTTP 503 Occurs on Only One Edge

**Symptom:** `curl -6` TLS handshake/hostname verification passes, yet `/checkout` returns HTTP 503 while `curl -4` returns 200. IPv6 `/health` may still return 200.

**Evidence:** IPv6 Edge B routes upstream to an unready Pod revision or empty target pool; HTTP 503 comes from proxy/app rather than TCP family failure.

**Analysis:** “IPv6 fails” describes user symptoms accurately, yet the proximate mechanism is **per-edge/per-family backend selection**. TCP Happy Eyeballs will not rescue HTTP 503 after IPv6 TCP/TLS succeeds; HTTP retries to IPv4 depend on application retry policy.

**Falsifier:** IPv6 connect never finishes or throws a TLS alert before HTTP → reclassify accordingly. Platform/app owner repairs the upstream target/config rather than editing IPv6 DNS blindly.

## 47. Practice Case I — A/AAAA Exist Yet Client Only Tries IPv4

**Data:** `dig` sees both records; `curl --verbose` records only IPv4 attempts and IPv4 remote IP; client instrumentation shows zero IPv6 connect events.

**Analysis:** OS RFC 6724 policy/source scope, `AI_ADDRCONFIG`, client config, proxies, or DNS cache prevented selecting IPv6. **Never call this IPv6→IPv4 fallback** when evidence of an IPv6 attempt is absent.

**Checks:** compare `getent ahostsv6`, OS IPv6 routes/sources, client address lists vs socket attempts, proxies, and `-4` defaults. If the app actually tried v6 yet the capture tapped the wrong interface, fix instrumentation before concluding “never attempted.”

## 48. Practice Case J — Warm HTTP/2 Connections Hide Newly Broken IPv6

**Symptom:** A Java Pod running all day returns HTTP 200 consistently while a newly deployed Pod stalls on connect. Old Pod logs show zero recent DNS lookups or TCP SYNs.

**Evidence:** The old Pod reuses an earlier IPv4 HTTP/2 TCP/TLS socket; the new Pod resolves AAAA, stalls trying IPv6, and falls back; `curl -6` inside the new Pod fails.

**Analysis:** Request-level success on the old Pod does not prove IPv6 works today. Distinguish request start from new connection attempts; compare connection IDs, ages, remote addresses, DNS caches, and TLS sessions.

**Falsifier:** both old and new Pods open fresh connections on the identical family and latency lies inside the app handler post-headers; network fallback does not explain it. Never rolling-restart Pods in production merely to trigger the fault.

## 49. Practice Case K — IPv6-Only Client Has No IPv4 to Fall Back To

**Symptom:** A mobile client or Pod on an IPv6-only network fails against AAAA origin; an IPv4-only laptop elsewhere gets HTTP 200. An operator suggests “the client will fail over to IPv4.”

**Analysis:** An IPv6-only source **has no direct native IPv4 connectivity**; v4 fallback is impossible absent specific translators/proxies/464XLAT. With DNS64/NAT64, a client uses synthetic AAAA to reach an IPv4 origin via a translator—not native IPv4 TCP on the client.

**Checks:** record source IP families, routes, DNS64 synthesized AAAA, NAT64 paths, client protocol, and original targets. Never claim automatic fallback without a usable client v4 endpoint/path.

## 50. Practice Case L — DNS64 Synthesizes AAAA, Operator Assumes Native IPv6 Origin

**Context:** Authoritative DNS publishes only A records while an IPv6-only cluster's resolver synthesizes AAAA. `dig AAAA` inside the cluster returns a record, yet external DNS sees none.

**Analysis:** Two DNS views differ by design; IPv6 clients connect to the NAT64 prefix and the translator converts to the IPv4 origin. When the NAT64 translator overloads or fails, IPv6 clients time out even while external IPv4 clients stay healthy.

**Falsifier:** authoritative DNS actually serves AAAA in the service's own prefix and clients establish real TCP to an IPv6-native origin; revise the DNS64 hypothesis. Network owners inspect DNS64/NAT64 mappings/counters rather than editing public zones over an internal query.

## 51. Practice Case M — IPv6 QUIC Fails, Browser Falls Back to IPv4 HTTP/2

**Symptom:** Web pages eventually load, yet latency rises and HTTP/3 share drops. Client captures show IPv6 UDP/443 timeouts followed by passing IPv4 TCP/H2 SYNs.

**Analysis:** This combines **protocol fallback** (QUIC→TCP) with family selection—beyond pure TCP RFC 8305. Monitoring only final HTTP 200 misses the UDP/IPv6 degradation.

**Checks:** negotiated ALPN/protocol, QUIC transport timers, UDP/443 policy, v6 routes/edges, and HTTP/2 telemetry. Never disable HTTP/3 fleet-wide or open UDP/443 blindly without security review.

## 52. Practice Case N — IPv6 Source Address Selection Breaks Return Path

**Context:** Client carries multiple IPv6 addresses/prefixes. Default route lookup finds a next hop, yet TCP SYNs leave with a source address omitted from upstream return routing or ACLs. Target B observes SYNs yet replies never return.

**Analysis:** An outbound route does not guarantee a return route; source address selection and policy rules matter equally. Inspect exact 5-tuples, `ip -6 route get` inside the exact netns, captures at A and B, and firewall rules.

**Falsifier:** SYN-ACK reaches the client, TCP establishes, and TLS fails on cert → return-path hypothesis drops. Network owners fix prefix/route/least-privilege ACLs rather than disabling IPv6 on nodes.

## 53. Practice Case O — IPv4 Firewall Opened Yet IPv6 CIDR Missing

**Context:** Security group egress allows TCP/443 to `198.51.100.25/32`. Destination hostname also publishes AAAA `2001:db8:42::25`, yet IPv6 egress is denied for lack of a matching policy rule.

**Analysis:** Each address family maintains distinct CIDR rules and stateful tracking per provider. Default browsers fall back to v4 and pass; IPv6-only probes fail. Never cite a passing IPv4 SG as proof of IPv6 reachability.

**Checks:** exact IPv6 source/destination, effective SG/NACL/CNI/NetworkPolicy rules, and matched v6 attempt logs. Network/security owners add explicit least-privilege IPv6 CIDR/port allows if architecture requires it—never unrestricted `::/0`.

## 54. Practice Case P — Happy Eyeballs Races Yet Cancels IPv6 Before Reply Arrives

**Data:**

```text
v6 SYN at 03:00:00.008, no SYN-ACK before 03:00:00.260
v4 SYN at 03:00:00.260
v4 SYN-ACK at 03:00:00.279
v4 chosen at 03:00:00.280, v6 candidate canceled
v6 packet may have reached peer with delayed response later
```

**Analysis:** Accurate to state “the client attempted IPv6 and chose IPv4 because IPv4 completed first.” **Inaccurate to claim “IPv6 is unreachable”**: the v6 candidate might succeed with a longer wait. Run bounded v6-only tests, peer captures/RTT checks, and loss counters to separate high-latency IPv6 from an IPv6 blackhole.

**Verification:** track connect-time distributions per family rather than staring solely at chosen-family shares; a 0% v6 win rate can simply mean slower v6 rather than total unreachability.

## 55. Practice Case Q — A/AAAA Changed Yet App Keeps Calling Stale IP

**Symptom:** Current DNS returns updated IPv4 and IPv6 addresses; shell probes to the new IPs pass. The Java app still times out to the old IPv6 while pooled/cached lookups remain unrefreshed.

**Analysis:** DNS TTL/caching and connection pooling differ; a post-incident `dig` cannot reconstruct historical candidate lists. Capture request timestamps, DNS cache events, remote socket IPs, and retry targets.

**Falsifier:** app sockets already hit the new IPs and receive HTTP 503; stale cache does not explain it. Never reboot the fleet or slash TTLs indiscriminately in ways that wipe evidence.

## 56. Practice Case R — One Source Network Passes on IPv4, Another Fails IPv6-Only

**Context:** An office laptop on dual-stack VPN using a mandatory proxy returns HTTP 200; a production Pod in an IPv6-only subnet lacks a working route/translator to the service. The team declares “service healthy” from the laptop test.

**Analysis:** Sources differ in IP families, proxies, routes, identities, and DNS views; the test is non-representative. Test from the **exact failing subnet/namespace** with authorized identity, inspecting DNS64/routes/NAT64 or native v6 endpoints across TCP/TLS/HTTP.

**Takeaway:** Never conclude “service healthy globally” from a single source/capability check. Report bounded scope: `IPv4 from office PASS; IPv6-only production source FAIL at connect; root cause pending route/translator evidence`.

## 57. Self-Study Exercises with Answers

### Exercise 1 — Does Having AAAA Prove the Client Connected Over IPv6?

**Answer:** No. AAAA is merely a DNS candidate; OS/app may lack an IPv6 route/source, rank IPv4 first by policy, use a proxy, reuse an old connection, or skip that address. Inspect actual IPv6 connect attempts/TCP SYNs and selected remote socket IPs/families.

### Exercise 2 — Do Passing `curl -4` and Failing `curl -6` Prove Unforced Curl Falls Back to IPv4?

**Answer:** No. Those are two separate family-pinned tests proving only that the two paths diverge in outcome. To know what unforced `curl` actually does, check verbose/connect timestamps and packet captures of a **single request** with identical proxy/source and client build.

### Exercise 3 — Does IPv6 `Network is unreachable` Usually Happen Before or After TLS?

**Answer:** Usually at route/socket connect time, locally before TLS when the OS lacks an IPv6 route or source capability. Check `ip -6 route get`, addresses/netns, and actual SYNs. If TLS `ClientHello` reached the peer before a cert failure, it was not `ENETUNREACH` in that same attempt.

### Exercise 4 — Why Are IPv6 SYN Timeout and IPv6 TCP Refused Different?

**Answer:** Timeout indicates SYN received neither SYN-ACK nor RST within budget (possible drop/return path); refused involves an RST or immediate local reject (suggesting listener/policy). Clients apply different fallback timings to each; inspect packets and peer logs rather than reflexively blaming firewalls.

### Exercise 5 — v6 Starts at 0 ms, v4 Starts at 250 ms, v4 Finishes at 278 ms: Did It Wait for a 250 ms v6 Timeout?

**Answer:** No. v4 launched while v6 was **still pending** (racing). There is a 250 ms stagger delay between starts, yet the v6 attempt had not timed out; never declare v6 unreachable without v6-only or peer evidence.

### Exercise 6 — IPv4-Only Takes 65 ms, Dual-Stack Takes 315 ms: Is the IPv6 Penalty Guaranteed to Be 250 ms?

**Answer:** The difference between those two requests is 250 ms, yet sample variance, connection reuse, proxies, or load could differ. Attributing fallback penalty requires **per-attempt timestamps** from the exact client/version/cohort across repeated samples—never subtracting two standalone HTTP totals and asserting root cause.

### Exercise 7 — Can an HTTP 200 Log Entry Conceal a Failed IPv6 Attempt?

**Answer:** Yes. The client can fail TCP v6, launch v4, and complete TLS/HTTP cleanly. Log attempts per family, selected socket IP, and final HTTP status; other apps may time out instead of falling back.

### Exercise 8 — `dig AAAA` Returns a Record Yet `getent ahostsv6` Is Empty: What Follows?

**Answer:** The DNS server serves AAAA, yet OS NSS/`getaddrinfo` flags such as `AI_ADDRCONFIG`, local IPv6 interface state, or differing resolver views/caches filter what `getent` outputs. Check host/source capability, OS resolver rules, and app resolver rather than assuming DNS records are broken.

### Exercise 9 — How Do RFC 6724 and Happy Eyeballs Differ?

**Answer:** RFC 6724 defines destination/source address selection and sorting by policy/scope/label/precedence; Happy Eyeballs governs connection attempt scheduling to cut user latency when one family lags. DNS answer order, candidate order, and chosen socket are three distinct layers.

### Exercise 10 — Why Doesn't Passing `curl -6` via an HTTP Proxy Prove Origin IPv6?

**Answer:** `-6` may apply solely to the client→proxy TCP socket while the proxy reaches origin over IPv4. Inspect proxy DNS/upstream origin socket logs or run an authorized direct v6 test if policy allows. Never bypass corporate proxies mid-incident.

### Exercise 11 — IPv6 TCP Established Yet TLS SAN Mismatch: Does Happy Eyeballs Always Fall Back to v4?

**Answer:** No. Once TCP v6 succeeds, the Happy Eyeballs connect phase is complete. TLS hostname mismatch is a later security failure; many clients intentionally abort without trying another family. Fix certificate/SNI alignment at the edge while preserving TLS validation.

### Exercise 12 — `curl https://[IPv6-literal]/` Reports Mismatch: Is the IPv6 Cert Definitely Broken?

**Answer:** No. An IP-literal URL asks for IP identity validation, whereas server certs normally cover hostnames. Test via hostname URL plus `--resolve` or TLS `-servername` with hostname verification to preserve SNI/SAN properly—never add `-k`.

### Exercise 13 — Small IPv6 GET Passes While Large Body Stalls: What to Check?

**Answer:** Initial TCP/TLS success rules out hard connect blocks; inspect PMTU/ICMPv6 PTB, VPN encapsulation, retransmissions, TCP windows/flow control, proxy buffering, and server large-transfer handling. Never label every large-transfer hang PMTU without packet/counter evidence.

### Exercise 14 — Why Can Blocking All ICMPv6 Break HTTPS Over IPv6?

**Answer:** ICMPv6 carries critical control messages for Path MTU Discovery, Neighbor Discovery, and routing errors. Dropping Packet Too Big triggers large-segment blackholes even when TCP SYN works. Firewall policies must permit required ICMPv6 types per architecture/security review.

### Exercise 15 — A Host Has `fe80::` and a Default IPv4 Route: Does That Prove External IPv6 Works?

**Answer:** No. Link-local IPv6 is strictly link-scoped and grants no global/default IPv6 routing. You need a valid source IPv6 prefix, routes/policies, neighbor/router state, and end-to-end TCP/TLS/HTTP over IPv6.

### Exercise 16 — Old HTTP/2 Pod Passes, New Pod Stalls: Could Connection Reuse Explain It?

**Answer:** Yes. The old Pod keeps an IPv4 TCP/TLS socket opened before IPv6 routing degraded, performing zero new DNS lookups or family choices; the new Pod must dial fresh and hits IPv6 first. Correlate connection IDs/ages, remote IPs, attempt timings, and request IDs.

### Exercise 17 — QUIC/HTTP3 UDP Times Out Then Browser IPv4 HTTP/2 Passes: Call It Pure TCP Happy Eyeballs?

**Answer:** No. That combines **protocol fallback** (QUIC→H2/TCP) with family switching. Inspect ALPN/QUIC telemetry, UDP and TCP captures, and selected IP family; TCP SYNs alone cannot tell whether QUIC was tried.

### Exercise 18 — How Can an IPv6-Only Pod “Fall Back” to Native IPv4?

**Answer:** If truly IPv6-only with zero IPv4 socket capability/routes, native v4 fallback is impossible. It relies instead on NAT64/DNS64, proxies, or 464XLAT where supported; even then, “IPv4 origin reachable via translator” does not mean the client emits IPv4 packets.

### Exercise 19 — DNS64 Synthesizes AAAA: Where Must You Measure to Prove Origin Is IPv4-Only?

**Answer:** Compare authoritative DNS A/AAAA against the resolver view inside the IPv6-only client, plus owner-provided NAT64 prefixes/translator mappings. Never call an origin IPv6-native solely from AAAA seen via a DNS64 resolver.

### Exercise 20 — IPv6 SYN Reaches Server, Server Sends SYN-ACK, Client Never Sees It: What to Check?

**Answer:** Return routes, source address selection, stateful firewalls/NetworkPolicies, tunnels/VRFs/ECMP, middlebox/NAT state, and client capture drops. An outbound route never guarantees symmetrical reply delivery. Do not touch certificates before TCP completes.

### Exercise 21 — Why Don't IPv4 Security Group Rules Apply Automatically to IPv6?

**Answer:** Address families carry separate CIDRs and policy semantics per cloud provider/CNI. IPv4 allow `198.51.100.25/32` cannot match `2001:db8:42::25`. Inspect IPv6-specific source/dest/port rules rather than opening `::/0` unconditionally.

### Exercise 22 — If an IPv6 Candidate Is Canceled After IPv4 Wins, Can We Claim IPv6 Is Unreachable?

**Answer:** No. Evidence proves only that v6 was attempted and **had not connected before cancellation**. It may simply be slower or suffer delayed replies. Proving unreachability needs bounded v6-only tests/peer captures with sufficient timeouts and synchronized clocks rather than assuming a blackhole.

### Exercise 23 — How Does Logical Request Failure Rate Differ from Attempt Failure Rate?

**Answer:** Suppose 100 logical requests generate 130 connection attempts; 20 IPv6 attempts time out, 19 are rescued by IPv4, leaving only 1 failed logical request. IPv6 timeout attempts = 20; logical user failure rate = 1/100 = 1%. Never present 20/100 as user-facing error rate or 20/130 as v6 failure rate without knowing total v6 attempts.

### Exercise 24 — Why Doesn't an Empty v4 Packet Capture Prove the Client Sent Nothing?

**Answer:** The client may have sent IPv6 or QUIC UDP, routed through a proxy/sidecar, exited another interface, run in another namespace, missed a tight BPF filter, or fired before capture began. Check actual sockets/protocols/families, capture interfaces, and drop counters.

### Exercise 25 — Minimum Evidence to Conclude “IPv6 Is Blocked Yet Client Successfully Fell Back to IPv4”?

**Answer:** DNS candidates/source context; client address-selection attempts and timestamps proving IPv6 connect started; IPv6 non-completion with error/capture/counter evidence at a defined layer; IPv4 connect started within the same logical operation; selected IPv4 socket; TLS/HTTP completed per contract; and compliance with proxy/security policies. Claiming **“blocked”** further requires matching firewall/ACL/drop logs or two-point packet evidence; otherwise report “IPv6 connect timeout, cause unconfirmed.” Verify both families post-fix and note client/version, retries, clocks, and limitations.

## 58. Report Template, Runbook, and Closing Checklist

### 58.1. Correlatable Dual-Stack Incident Report Template

```text
Incident ID: INC-DUALSTACK-EXAMPLE
Time window: 2026-12-08T03:00:00Z to 03:20:00Z
Service: https://api.lab.example/health (teaching example)
Source:
  cluster=staging, namespace=demo, Pod UID=<approved-pod>
  container=<app>, node/AZ=<source-zone>
  client library/version=<observed>, OS/JDK/version=<observed>
  source interface, IPv4/IPv6 addresses, network namespace recorded
Security/route:
  approved proxy mode=DIRECT_ALLOWED or MANDATORY_PROXY
  TLS hostname verification=true; mTLS/test identity if required
  direct-origin probing prohibited when proxy mandatory

DNS:
  client resolver=<resolver identity>
  A=198.51.100.25, TTL=<observed>
  AAAA=2001:db8:42::25, TTL=<observed>
  client candidate order and DNS cache information=<observed/UNKNOWN>

IPv6:
  route lookup=<observed route or ENETUNREACH>
  source IPv6 address=<actual or UNKNOWN>
  attempt ID=c1-v6; remote=[2001:db8:42::25]:443
  attempted=YES; start=03:00:00.102Z
  TCP SYN observed at source TX=03:00:00.106Z (software capture)
  SYN-ACK at source RX=not observed in bounded window
  attempt result=canceled while pending / timeout (specify one)
  firewall/transit drop evidence=UNKNOWN (do not guess)

IPv4:
  attempt ID=c1-v4; remote=198.51.100.25:443
  attempted=YES; start=03:00:00.352Z
  TCP SYN at source=03:00:00.358Z
  TCP SYN-ACK at source=03:00:00.378Z
  selected socket=IPv4, 198.51.100.25:443
  TLS SNI api.lab.example, hostname verification=PASS
  HTTP response=/health 200 and expected contract at 03:00:00.456Z

Connection strategy:
  v6-to-v4 attempt start gap=250ms
  overlapping attempts observed=YES
  client canceled v6 after IPv4 connected=YES
  algorithm/version=record actual; avoid assuming universal default
  selected IP family=IPv4
  logical request ID=demo-req-01
  retries=0 at application request level (if observed)

Capture/correlation:
  source interface=eth0, snaplen=128, packet count bounded
  packet matching=5-tuple, flags, timing, process/socket ID
  capture drops and NIC offloads=<observed/UNKNOWN>
  timestamp source=kernel software, not physical wire timestamp
  log event-time vs ingestion-time recorded; clock offset stated

Assessment:
  Confirmed: client attempted IPv6, IPv4 connection chosen and HTTPS PASS.
  Observed: no v6 SYN-ACK within capture interval.
  Not confirmed: which middlebox/edge caused v6 non-completion.
  Alternative causes: route, firewall, return path, listener, loss,
    slow v6 candidate, wrong capture interface, client cancellation.
  Hypothesis falsifier: v6 TCP established with same source/path
    and HTTPS PASS in a bounded IPv6-only authorized test.
  Impact: degraded connection setup delay; other clients may FAIL.
  Risk: fallback masks IPv6 regression in HTTP success metrics.

Owner/action:
  Network owner -> inspect v6 route/policy/return path and evidence.
  Platform/app owner -> verify real HTTP client address policy.
  PKI/edge owner -> if TCP v6 PASS but TLS validation differs.
  No unapproved route/firewall/JVM/TLS/proxy modifications.
  Change ID, rollback trigger and regression validation defined.

Post-fix acceptance:
  IPv6-only from original source verifies TCP, TLS and HTTP contract.
  IPv4-only from same source still verifies TCP, TLS and HTTP.
  Default client request/attempt telemetry no longer shows v6 stalls.
  If proxy mandatory, both legs and intended origin family are validated.
  HTTP/2 pooled and fresh connections covered as appropriate.
  QUIC/H3 path covered if required; no silent protocol degradation.
  Security negatives (invalid cert, forbidden egress) still DENY.
  Monitoring alerts can identify v6 failure even when v4 fallback PASS.
```

**Reporting discipline:** marking fields `UNKNOWN` is honest engineering whenever evidence is missing. Never fill `IPv6 firewall DROP` merely from an absent SYN-ACK, or merge an IPv4 TCP SYN into a request without client request/socket correlation. Reporting one-way cross-host latency requires correcting clock offsets/capture biases; stick here to intervals on the source or monotonic client events.

### 58.2. Decision Workflow When Seeing “IPv6 Slow Yet HTTP 200”

```text
START: user sees HTTPS slow/occasionally FAIL; DNS has A+AAAA
   |
   +-- Validate source/identity/proxy and client library first
   |
   +-- Does the real client attempt an IPv6 socket?
   |      |
   |      +-- NO  -> candidate sorting / OS policy / cache / proxy
   |      |          Not proof of failed IPv6 fallback
   |      |
   |      +-- YES -> Is IPv6 route/source available?
   |                  |
   |                  +-- NO -> local route/capability / ENETUNREACH
   |                  |
   |                  +-- YES -> Does IPv6 SYN complete TCP?
   |                               |
   |                               +-- NO -> route/firewall/return/
   |                               |          listener/drop/capture
   |                               |
   |                               +-- YES -> TLS verified with
   |                                            correct SNI/SAN/trust?
   |                                            |
   |                                            +-- NO -> TLS/CA/mTLS/
   |                                            |          IPv6 edge
   |                                            |
   |                                            +-- YES -> HTTP contract?
   |                                                        |
   |                                                        +-- FAIL ->
   |                                                        |  proxy/app
   |                                                        |
   |                                                        +-- PASS ->
   |                                                           test large
   |                                                           payload/PMTU
   |
   +-- Is there a confirmed IPv4 attempt in same logical operation?
           |
           +-- NO -> no proven v4 fallback (even if -4 probe passes)
           |
           +-- YES -> Did IPv4 win and complete TLS+HTTP?
                        |
                        +-- YES -> IPv6 issue may be masked by v4.
                        |          Record delay and impact/cohort.
                        |
                        +-- NO -> dual-stack service may be unavailable.
                                   Escalate by observed failure stage.
```

### 58.3. Trustworthy Criteria for “v6 Error + v4 Fallback” Diagnosis

| Question | Acceptable evidence | Insufficient |
|---|---|---|
| Is IPv6 in DNS? | AAAA from exact client resolver view | Public resolver from a laptop only |
| Did client attempt v6? | Per-connect event/IPv6 SYN tied to client | Seeing AAAA in DNS |
| Where did IPv6 fail? | `ENETUNREACH`, TCP packets, peer/proxy logs, TLS/HTTP stage | Only `curl -6 FAIL` |
| Did client attempt v4? | Same-operation attempt/socket, timestamp | Separate `curl -4` passing |
| Was IPv4 actually chosen? | Actual selected remote IP and connection ID | HTTP 200 lacking remote metadata |
| How much delay did fallback add? | Same-process monotonic events, repeated samples | Subtracting two curl totals at different times |
| Was origin v6 tested? | Authorized direct path or proxy→origin logs | `-6` connecting only to proxy |
| Was security preserved? | TLS verify, proxy/mTLS policy, and negative controls | Passing `-k` or bypassing policy |
| Did the fix take effect? | V6-only + V4-only + default client + app semantics PASS | DNS AAAA still exists |

### 58.4. Per-Address-Family Regression Detector

A synthetic monitor calling a URL normally may return HTTP 200 indefinitely via IPv4 fallback, hiding an IPv6 blackhole. Minimum design:

1. **DNS check:** verify expected A/AAAA from client/source DNS views (exempt intentional single-stack endpoints).
2. **IPv6-only TCP/TLS/HTTP synthetic:** from a representative zone/netns/proxy policy, bounded GET/health with TLS cert verification, clearly tracking which leg uses which family.
3. **IPv4-only control:** identical hostname/SNI/contract/identity without accidentally bypassing proxies.
4. **Default dual-stack client metrics:** per-address connect attempts, chosen family, connect latency, failure classes, and request-level outcomes.
5. **Proxy/translation legs:** for HTTP proxies or DNS64/NAT64, monitor both client→proxy and proxy→origin/translator.
6. **Application real-user SLI:** error/latency by cohort without ignoring failed attempts rescued by retries.
7. **No-data detector:** stale DNS target lists or stopped probers must alert `UNKNOWN` rather than showing green.
8. **Security regressions:** invalid certs continue failing, and mTLS/egress policies remain enforced.
9. **Change correlation:** overlay route/DNS/edge changes and canary rollouts onto alerts.
10. **Owner/runbook:** structured `failure_class` and probe origin linked to triage steps.

An HTTP 200 cannot serve as an **IPv6 availability SLI** if clients can fall back to IPv4 and probes omit the selected family. Separate labels/outcomes per family with explicit denominators, and test failure alerts safely in staging/labs rather than breaking production IPv6 routes to watch alarms fire.

### 58.5. Pre-Closure Lab Checklist

- [ ] Verified exact source Pod/VM, network namespace, proxy identity, runtime/version.
- [ ] Matched hostname/port, SNI, HTTP method, and test tenant to the service contract.
- [ ] Read DNS A/AAAA from the exact resolver view with TTL/cache context.
- [ ] Refrained from treating AAAA presence as proof of IPv6 connection.
- [ ] Inspected IPv4/v6 interfaces, source addresses, policy rules, and next-hop routes.
- [ ] Did not mistake link-local `fe80::` for a global v6 route.
- [ ] Identified how the client orders address candidates and runs connect attempts.
- [ ] Separated RFC 6724 sorting from Happy Eyeballs/racing/fallback.
- [ ] Refrained from assuming one fixed delay across all browsers, curl, and JVM builds.
- [ ] Logged connection start, remote socket, family, and chosen winner.
- [ ] Did not use standalone `curl -4 PASS` to claim default client fallback.
- [ ] Separated local `ENETUNREACH`, SYN timeout, RST, TLS, and HTTP.
- [ ] For IPv6 SYN timeouts, gathered return-path/firewall/peer evidence before naming cause.
- [ ] Did not treat IPv6 TCP PASS as TLS/HTTP PASS.
- [ ] Kept URL hostname/SNI/SAN and full TLS trust verification enabled.
- [ ] Avoided `-k` or trust-all workarounds to manufacture green checks.
- [ ] With forward proxies/SOCKS, recorded client→proxy and proxy→origin families separately.
- [ ] Avoided bypassing corporate proxies or egress NetworkPolicies while testing.
- [ ] With DNS64/NAT64, identified the translator path instead of calling origin IPv6-native.
- [ ] With HTTP/2/gRPC, accounted for warm pooled sockets and per-RPC status.
- [ ] With QUIC/H3, separated UDP/443 from TCP/H2 fallback.
- [ ] With large-body stalls, checked IPv6 PMTU/ICMPv6 Packet Too Big plus proxy/flow control.
- [ ] Bounded packet captures with exact family BPF, 5-tuple, interface, caps, and privacy guards.
- [ ] Correlated packets/connections rigorously instead of matching by nearest timestamp.
- [ ] Recorded clock/timestamp origins and capture loss without subtracting unsynced cross-host clocks.
- [ ] Formulated a failure-mechanism hypothesis and at least one falsifying test.
- [ ] Separated observations, interpretations, unknowns, and owners in the report.
- [ ] Made zero unapproved IPv4/IPv6 policy, JVM flag, route, SG, or CNI changes.
- [ ] Verified post-fix IPv6-only, IPv4-only, default client, and full TLS/HTTP contract.
- [ ] Implemented per-family detection catching IPv6 FAIL **even when IPv4 fallback rescues the request**.
- [ ] Documented rollback triggers, negative security controls, and no-data monitoring alerts.

### 58.6. Capstone Practical Conclusion

The contrast between one client getting HTTP 200 and another timing out cannot be explained solely by noticing both A and AAAA exist. You must trace **DNS view → source/address selection → actual IPv6/IPv4 connect attempts → route and TCP/UDP → TLS identity → HTTP/gRPC result**, while accounting for proxies, NAT64, connection pooling, and client fallback strategy. Happy Eyeballs lets IPv4 rescue a slow or unreachable IPv6 attempt, yet **never guarantees** identical algorithms, timeouts, or automatic fallback after TLS/app errors across all applications. A green IPv4 result neither validates the IPv6 path nor does an unselected IPv6 candidate prove IPv6 is broken.

Sound diagnostics tie every connect attempt to the exact process, source, timestamp, remote IP, and protocol—separating “IPv6 failed,” “IPv6 canceled before completion,” “IPv6 never attempted,” and “IPv6 TCP succeeded yet TLS/HTTP failed.” Once infrastructure owners repair the fault, verify both IPv6 and IPv4 along authorized paths with intact TLS/mTLS and egress security, adding per-family and app-level detectors so future regressions are never hidden behind HTTP 200. That is how you **compare IPv6 failures against client IPv4 fallback** using tests, packets, and logs in the spirit of `NETWORK_TROUBLESHOOTING`.