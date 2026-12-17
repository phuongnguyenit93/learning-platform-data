# Diagnosing IPv6 Path Failures Causing Slow Requests Before Falling Back to IPv4

An application calls `https://api.example.test/health`. DNS returns both IPv6 (AAAA) and IPv4 (A) records. The client machine has IPv6, yet the IPv6 path to the target is broken: TCP connections to IPv6 never receive SYN-ACK. Hundreds of milliseconds or several seconds later, the application tries IPv4 and gets HTTP `200`. Users notice pages loading slowly while server dashboards show high HTTP success rates; IPv4 `ping` also looks clean. Looking solely at HTTP status or the IPv4 path misses **the time wasted on an IPv6 address before the IPv4 connection wins**.

This lesson belongs to the **IPv6 and Dual-Stack** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to understand how clients pick destination addresses when both A and AAAA exist, why Happy Eyeballs can mask an IPv6 failure without eliminating all latency, and how to separate DNS slowness from routing, TCP, TLS, PMTU, or application delays. We will use Linux, Windows, browser tools, packet captures, and client–gateway–server logs to **isolate root causes rather than disabling IPv6 or guessing configuration changes**.

> **Illustrative data:** `api.example.test` and `edge.example.test` are example names; `2001:db8:100::20` belongs to documentation-reserved IPv6 range `2001:db8::/32`, and `192.0.2.20` belongs to a documentation-reserved IPv4 range. These addresses **are not real Internet endpoints** and table timings are **hypothetical**. Only send probes to authorized services; never paste tokens, cookies, or sensitive business data into shared logs.

## 1. Symptom: IPv4 Success Does Not Rule Out an IPv6 Failure

Suppose a request follows this timeline:

~~~text
T=0 ms      Client starts request to https://api.example.test/health
T=15 ms     DNS finishes, receiving AAAA=2001:db8:100::20 and A=192.0.2.20
T=20 ms     Client initiates TCP attempt to [2001:db8:100::20]:443
T=270 ms    Client initiates TCP attempt to 192.0.2.20:443
T=300 ms    IPv4 SYN-ACK returns; IPv4 TCP handshake completes
T=350 ms    TLS over IPv4 succeeds
T=380 ms    Server returns HTTP 200
T=...       IPv6 attempt gets no useful reply, canceled/times out
~~~

This timeline is a **simulated example** of a multi-address client. Not every browser, SDK, or OS uses a 250 ms stagger, tries IPv6 first, or starts IPv4 in this manner. **Address selection and racing behavior depend on the client, library, DNS, address policy, and network state.**

| What the Operator Sees | Common Hasty Misdiagnosis | Additional Data to Collect |
| --- | --- | --- |
| HTTP `200` yet high total request time | "Server took too long to process" | TCP/TLS attempts prior to winning connection, DNS, and chosen addresses |
| IPv4 ping and TCP/443 stable | "Network has no issues" | Check AAAA, IPv6 route/ND, and connectivity to IPv6 endpoint |
| `curl -4` fast, `curl -6` times out | "Must disable IPv6 network-wide" | Failure scope: client, VPN, gateway, firewall, single AAAA, or return path |
| Browser fast, CLI client slow | "Random glitch" | Browser uses Happy Eyeballs, CLI/SDK may be sequential, or DNS/cache/proxy differs |
| Server has no logs of failed IPv6 requests | "Client never even tried IPv6" | Did SYN reach the server? Did the failure happen before HTTP/TLS termination? |
| One network slow, another normal | "App fails by location" | Source IPv6, prefix, default route, RA/ND, IPv6 firewall, DNS view, VPN path |

### Layers That Must Be Separated

~~~mermaid
flowchart TD
    A["App calls hostname"] --> B["DNS: A and AAAA\ncache / split DNS / DoH"]
    B --> C["Source/destination selection\ncandidate order and Happy Eyeballs"]
    C --> D["Local IPv6 config\naddress, route, RA, Neighbor Discovery"]
    D --> E["IPv6 path: firewall, VPN, WAN,\nreturn route, ICMPv6/PMTU"]
    E --> F["TCP SYN/SYN-ACK or QUIC handshake"]
    F --> G["TLS SNI/CA/SAN/ALPN"]
    G --> H["HTTP/gRPC and application"]
    C -. "Alternative IPv4 candidate" .-> I["IPv4 route / TCP / TLS"]
    I --> H
~~~

**True diagnosis means finding the earliest incomplete layer** on the IPv6 attempt, not merely observing the final HTTP layer of the succeeding IPv4 connection.

## 2. DNS A/AAAA: Having an IPv6 Record Does Not Mean the Client Has a Good IPv6 Path

A dual-stack hostname can publish:

~~~text
api.example.test.    AAAA    2001:db8:100::20
api.example.test.    A       192.0.2.20
~~~

**AAAA** supplies an IPv6 address; **A** supplies an IPv4 address. They do not guarantee the IPv6 and IPv4 endpoints run the same app, sit on the same CDN node, or share equivalent paths. A server may publish AAAA while an IPv6 firewall blocks port 443; or IPv6 may be healthy while the client selects the wrong IPv6 source/route.

~~~bash
# Query each family separately; dig may use a different resolver than the real app.
dig api.example.test AAAA
dig api.example.test A

# On Linux: NSS mechanisms and system config can differ from dig.
getent ahosts api.example.test

# Check response from a specific authorized DNS resolver, if needed:
dig @10.0.0.53 api.example.test AAAA
dig @10.0.0.53 api.example.test A
~~~

`10.0.0.53` is an example DNS server only, not a real resolver. `dig` queries DNS directly per its own config, whereas apps can use **OS DNS cache, `/etc/hosts`, browser DoH, VPN split DNS, custom service discovery, or proxies**. Identify **the exact A/AAAA used by the failing client** at failure time rather than inferring from lookups on another admin workstation.

### DNS Causes of Slowness and How to Distinguish Them

| Issue | Symptom | Decisive Measurement |
| --- | --- | --- |
| AAAA returned accurately yet IPv6 path broken | DNS fast; IPv6 SYN unanswered; IPv4 later succeeds | DNS answer timeline, TCP SYN capture, and IPv6 routes |
| DNS AAAA query slow / times out | Resolution time spikes **before any connection attempt** | Resolver logs, DNS query/response timestamps, app lookup timing |
| AAAA points to wrong/stale endpoint | One specific IPv6 fails while IPv4 or other IPv6s work | Test each AAAA, TTL/cache, CDN/authoritative records, and endpoints |
| Split-horizon/VPN DNS | LAN receives a different AAAA than external Internet | Compare DNS views on the **same client** before/after VPN per design |
| Browser DoH differs from OS DNS | Browser and `dig` get different results | Check resolver/DoH, cache, and actual browser URL |
| DNS64 on IPv6-only network | AAAA may be synthesized from IPv4 service's A record | Identify DNS64/NAT64 path; do not assume synthesized AAAAs are native IPv6 servers |

**Do not conflate "slow AAAA query" with "slow IPv6 TCP SYN."** The first occurs in name resolution; the second occurs on the transport path once the address is known. A sound explanation provides timestamps or telemetry to distinguish them.

## 3. What Do Address Selection and Happy Eyeballs Actually Do?

When a hostname resolves to multiple addresses, the client must decide:

1. Which source and destination addresses match local interfaces, scopes, and OS policy?
2. How to rank IPv6/IPv4 candidates using address policies, such as **RFC 6724**-like rules where implemented?
3. Whether to try one connection and wait for error, or **race candidates** via Happy Eyeballs?
4. Which connection to hand to TLS/HTTP, which attempts to cancel, and how long to cache success/failure state?

**Happy Eyeballs** (such as principles described in RFC 8305) lets dual-stack apps mitigate a broken address family by initiating additional candidates, typically **without waiting out a full IPv6 TCP timeout** before trying IPv4. However:

- There is no rule requiring every client to wait **exactly 250 ms** before IPv4.
- Never assume **IPv6 is always tried first**; network state, policy, address order, and connection history all affect it.
- Some clients/SDKs **do not implement Happy Eyeballs**, or behave differently across versions. They may try sequentially, causing multi-second stalls.
- With **connection pooling**, clients reuse established sockets without running DNS or racing per request. Slowness appears mainly on new connections or stale pools.
- With an **HTTP proxy**, DNS and origin connections may be handled **by the proxy**; running `curl -6` from the client directly to the origin hostname may not reproduce the proxied path.
- HTTP/3 over QUIC/UDP has separate protocol/address candidates and fallback policies; isolate TCP HTTPS tests before blaming everything on IPv6.

~~~mermaid
sequenceDiagram
    participant C as Dual-stack client
    participant DNS as DNS
    participant V6 as IPv6 2001:db8:100::20
    participant V4 as IPv4 192.0.2.20
    C->>DNS: Query A + AAAA
    DNS-->>C: IPv4 and IPv6 candidates
    C->>V6: IPv6 TCP SYN
    Note over V6: SYN receives no useful SYN-ACK
    Note over C: Client follows its own attempt schedule
    C->>V4: IPv4 TCP SYN
    V4-->>C: IPv4 SYN-ACK
    C->>V4: TLS + HTTP
    V4-->>C: HTTP response
    Note over C: IPv4 connection wins;\nIPv6 attempt canceled or expires
~~~

### Reading Client Output Accurately

When `curl -v` or browser logs record `Trying [2001:db8:100::20]:443` and then `Trying 192.0.2.20:443`, that is **evidence the client attempted multiple addresses**. However, a `Trying` line alone does not prove SYN left the NIC; combine with captures, socket events, or network stack logs. Likewise, `Connected to api.example.test (192.0.2.20)` tells only the **winning address**, hiding prior attempts and lost time.

One fast page load does not refute an IPv6 failure: Happy Eyeballs may **mask** it by picking IPv4 early. Therefore measure **per-IPv6-address failure rates**, not merely final p95 latency across successful requests.

## 4. Having an IPv6 Address Does Not Guarantee a Working Route

A host can possess several IPv6 address types:

| Address Type | Example | Diagnostic Meaning |
| --- | --- | --- |
| **Link-local** | `fe80::1%eth0` | Valid only on that link/interface; IPv6 default gateways normally use link-local |
| **Global Unicast Address (GUA)** | `2001:db8:100::100` (doc example) | Globally routable address type; does not guarantee real network allows reaching targets |
| **Unique Local Address (ULA)** | `fd00:10:20::100` | Internal use; not routed on the public Internet by default |
| **Temporary/privacy address** | Source IPv6 rotated periodically per policy | Can affect source selection, firewall rules, and log correlation |
| **Loopback** | `::1` | Local host only; does not represent external service connectivity |

**Never cite the presence of a GUA on an interface as proof of IPv6 Internet access.** The host may lack a default route, receive bad Router Advertisements (RAs), suffer Neighbor Discovery failures, lack a return route, or hit firewall drops.

### What Roles Do SLAAC, RA, and DHCPv6 Play?

- **Router Advertisement (RA)** is a key Neighbor Discovery mechanism telling hosts about on-link routers, prefixes, and network parameters. It can drive **SLAAC** addressing and install default routers per OS policy.
- **DHCPv6** can assign addresses and other options per network design, yet **does not replace hosts learning default routers from RAs** in standard IPv6 deployments.
- **Neighbor Solicitation (NS) / Neighbor Advertisement (NA)** resolve IPv6 next hops to link-layer addresses and track neighbor reachability.
- If RAs/default routes or NS/NA are blocked by policy, a host may show an IPv6 address yet fail to send packets to its gateway.

~~~mermaid
flowchart TD
    A["App selects IPv6 destination"] --> B["OS looks up route and source IPv6"]
    B --> C{"Valid route/default gateway exists?"}
    C -- "No" --> D["Local error: Network unreachable\nor selects another route"]
    C -- "Yes" --> E["Neighbor Discovery for next hop\nNS/NA and neighbor cache"]
    E --> F{"Can packets be sent onto link?"}
    F -- "No" --> G["Suspect RA/ND, L2/VLAN, ICMPv6 ACL"]
    F -- "Yes" --> H["IPv6 firewall, VPN, WAN, and return path"]
    H --> I["TCP SYN/SYN-ACK or ICMPv6 error"]
~~~

### Routing and Neighbor Discovery Are Not the Same

Routing tells the host **which next hop to send packets to**; Neighbor Discovery gives the host the **next hop's link-layer address and reachability state**. When `ip -6 route get` returns a valid route while `ip -6 neigh` shows `FAILED` or `INCOMPLETE`, inspect ICMPv6 NS/NA, VLANs/bridges, RA Guard, ND inspection, and Layer 2 rather than simply running external `tracepath`.

Conversely, a `REACHABLE` default-router neighbor proves only **the immediate next hop** worked at that moment, not the IPv6 Internet or server return path.

## 5. Broken IPv6 Paths Can Produce Very Different Outcomes

| Where Failure Occurs | Client-Side Symptom | Measurements Needed to Clarify |
| --- | --- | --- |
| **No IPv6 route** | `Network is unreachable`, `No route to host`, or instant OS failure | Local IPv6 route/source selection, RA |
| **Neighbor Discovery fails** | SYN never leaves link or stalls awaiting NS/NA | Neighbor cache, ICMPv6 type 135/136, gateway ingress |
| **Firewall silently drops IPv6 SYN** | SYN retries, no SYN-ACK; fallback to IPv4 | Client/firewall/server captures by TCP tuple and timestamp |
| **Firewall returns ICMPv6 unreachable** | IPv6 connect can fail fast with explicit error | Exact ICMPv6 Type 1 code and quoted packet |
| **SYN reaches server, SYN-ACK lost on return** | Client retransmits SYN; server already replied | Two-sided captures, IPv6 return route, ACL/NAT64 policy |
| **IPv6 TCP completes, TLS fails** | TCP connected; TLS alert, hostname/cert mismatch, handshake timeout | SNI, certificate, TLS logs, and PMTU |
| **IPv6 TLS succeeds, HTTP slow** | Slow HTTP/TTFB; server logs show the request | HTTP proxy/backend, app, downstream; do not blame path by default |
| **PMTU/ICMPv6 Packet Too Big blocked** | Small packets pass, large TCP/TLS/HTTP stalls | IPv6 MTU, ICMPv6 Type 2, packet sizes, tunnel |
| **Only one AAAA/CDN node fails** | Some requests/ISPs/regions slow; other AAAAs fine | Test each AAAA with same hostname/SNI and client path |

**A TCP timeout is not proof that a router lacks a route.** The route may exist while a firewall drops packets or the return path diverges. Likewise, never cite **TLS hostname mismatch** as proof of an IPv6 network fault: that indicates a bad certificate on an IPv6 listener while IPv6 transport is working.

## 6. Linux: Measuring Local IPv6 Before Touching the Server

The initial goal is verifying the host actually has a usable IPv6 address, selects the right **IPv6 source and next hop**, resolves Neighbor Discovery to its gateway, and reaches the target IP. Examples below assume read access on a **Linux client**; no network configuration changes are needed.

~~~bash
# Read all IPv6 addresses and interfaces; note scope and tentative/deprecated:
ip -6 address show
ip -br -6 address

# IPv6 routes, default route, and policy rules if any:
ip -6 route show
ip -6 rule show

# Route and source IP the kernel selects for target IPv6 (doc example):
ip -6 route get 2001:db8:100::20

# IPv6 neighbor cache; check actual next hop on relevant interface:
ip -6 neigh show

# Test ICMPv6 to an authorized target address:
ping -6 -c 3 2001:db8:100::20

# If tracepath is installed and target allows ICMPv6:
tracepath -6 2001:db8:100::20
~~~

Read the outputs in order:

1. **`ip -6 address show`:** Is there an appropriate `scope global`/ULA address, or is it `tentative`, `dadfailed`, or `deprecated`? A GUA present in `tentative` may not yet be usable for connections. Privacy/temporary IPv6 addresses rotate over time.
2. **`ip -6 route show`:** Is there a `default via fe80::... dev ...` on the right link? A **link-local default gateway** is normal; it must pair with the right **interface/zone**. VPNs/VRFs/policy routing can alter expected routes.
3. **`ip -6 route get`:** Which source IPv6 and `dev` did the kernel pick? If a ULA source is picked to reach the Internet without a matching path, inspect source-selection policy, prefixes, and routing. Never assume the source IPv6 is the first address printed by `ip addr`.
4. **`ip -6 neigh`:** Is the gateway neighbor `REACHABLE`, `STALE`, `DELAY`, `PROBE`, or `FAILED`? `STALE` alone **is not an error**; it simply means the cache entry will be re-checked on next use. `FAILED`/`INCOMPLETE` alongside packet loss warrants inspecting NS/NA.
5. **`ping -6` / `tracepath -6`:** ICMPv6/UDP probes per tool behavior. Results depend on policy/rate limits and can differ from TCP/443. Never rely on ping alone to claim IPv6 HTTPS works.

### Case of Route Selecting the Wrong Source

Suppose the host has:

~~~text
Interface eth0:
    2001:db8:100::100/64  (illustrative address)
    fd00:10:20::100/64    (ULA)

Default route:
    default via fe80::1 dev eth0

ip -6 route get 2001:db8:100::20:
    2001:db8:100::20 via fe80::1 dev eth0 src fd00:10:20::100
~~~

This is a **hypothetical output** illustrating wrong source selection, not a claim that Linux always picks ULA here. If the actual source is ULA on a path accepting only GUA, SYN gets dropped at egress. Inspect **source-selection policies, routes, prefixes, app source binding, VPN, and firewall rules** instead of editing the service's AAAA record prematurely.

### Link-Local Addresses Require an Interface

If pinging a gateway at `fe80::1`:

~~~bash
# Link-local requires the right interface; syntax support varies by OS:
ping -6 -I eth0 -c 3 fe80::1
~~~

A responsive link-local gateway proves only **the nearest neighbor replies**, not the TCP path to a global server. If IPv6 RAs changed, a host might retain an old default router or unsuitable address. Inspect route/neighbor lifetimes and OS network events during the incident window.

## 7. `curl`: Comparing IPv6, IPv4, and Auto Mode

Run three separate tests on the **same machine and same network path**:

~~~bash
# Forced IPv6; fails if unable to connect over IPv6.
curl -6 -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health

# Forced IPv4; control test, not a "fix" for broken IPv6.
curl -4 -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health

# Let curl choose per current library/resolver behavior:
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

`-6` and `-4` constrain the address family **for the connection `curl` initiates**, yet if an **HTTP proxy** is configured, origin DNS and source addresses may be handled by the proxy. Inspect `-v` to confirm whether `curl` connects directly to the server or to a proxy. `--connect-timeout` bounds the connect phase per tool semantics; `--max-time` bounds total duration. They are **not** the timeouts configured inside real app SDKs.

### Collect Timing Checkpoints, Not Only HTTP Status

~~~bash
curl -sS -o /dev/null \
  --connect-timeout 5 --max-time 15 \
  -w 'ip=%{remote_ip} local=%{local_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  https://api.example.test/health
~~~

How to read these: `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative timestamps from request start per `curl` definitions**, **not** independent durations to add together. For example, `time_connect=0.300s` does not mean TCP handshake **alone** took 300 ms; it can include DNS lookup and prior failed connect attempts. `time_appconnect` marks TLS handshake completion, not app latency.

Hypothetical measurement example:

~~~text
On the same machine, same time, same hostname:

curl -6: no TCP connection after 5 s (timeout)
curl -4: tcp=0.040s tls=0.090s total=0.140s http=200
curl auto: ip=192.0.2.20 tcp=0.310s tls=0.350s total=0.400s http=200
~~~

This result **suggests** auto-mode spent extra time attempting IPv6 before falling back to IPv4. Still, looking at `tcp=0.310s` alone **does not prove the exact delay** of each attempt. Read timestamped verbose traces, network stack logs, or packet captures:

~~~bash
# -v with --trace-time prints timestamps for curl actions.
# Avoid --trace-ascii where sensitive tokens/payloads appear
# unless proper data protection controls exist.
curl --trace-time -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health -o /dev/null
~~~

Modern clients reuse open sockets, DNS caches, or Fast Open/HTTP pools, so the second request's timings can differ from the first. On initial measurements, record **cold vs. warm connection**, DNS cache state, and curl/TLS backend version. Avoid blasting thousands of requests at production just to compute an average delay.

### Pinning Individual AAAAs While Preserving TLS Hostname

If DNS returns multiple AAAAs and only one node fails, test the authorized IP cleanly:

~~~bash
# Specific IPv6 path while keeping URL hostname/SNI/TLS verification at api.example.test:
curl -6 -v \
  --resolve 'api.example.test:443:[2001:db8:100::20]' \
  --connect-timeout 5 --max-time 15 \
  https://api.example.test/health

# IPv4 control endpoint with identical hostname:
curl -4 -v \
  --resolve 'api.example.test:443:192.0.2.20' \
  --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

`--resolve` binds a temporary address for `hostname:port` in that run **without changing** SNI or the TLS verification hostname when the URL keeps the hostname. Unlike dialing `https://[2001:db8:100::20]/` directly: IP-literal URLs have different SAN requirements and trigger certificate errors unrelated to IPv6 routing. If a proxy is active, check `-v` before assuming the origin IP was actually pinned.

**Never use `curl -k` or `--insecure` to "prove IPv6 connects fine"**: disabling TLS verification blinds you to wrong endpoints or spoofed certificates. If IPv6 TCP connects yet TLS reports a hostname mismatch, that is a **different error category** pointing to cert/SNI/ingress.

## 8. Windows: DNS, IPv6 Routes, Neighbors, and Controlled HTTP Checks

In Windows PowerShell:

~~~powershell
# Read AAAA and A separately; results may differ from browser DoH:
Resolve-DnsName -Name api.example.test -Type AAAA
Resolve-DnsName -Name api.example.test -Type A

# IPv6 addresses and interfaces; check state, prefix/scope:
Get-NetIPAddress -AddressFamily IPv6 |
  Select-Object InterfaceAlias,IPAddress,PrefixLength,AddressState,PrefixOrigin

# IPv6 routes; inspect default ::/0 and NextHop:
Get-NetRoute -AddressFamily IPv6 |
  Select-Object DestinationPrefix,InterfaceAlias,NextHop,RouteMetric

# IPv6 neighbor cache; if broken, inspect NS/NA and interface:
Get-NetNeighbor -AddressFamily IPv6 |
  Select-Object InterfaceAlias,IPAddress,LinkLayerAddress,State

# ICMPv6 probes; do not fully represent TCP/443:
ping -6 2001:db8:100::20
tracert -6 2001:db8:100::20

# Compare both families on the same FQDN if curl.exe is present:
curl.exe -6 -v --connect-timeout 5 --max-time 15 https://api.example.test/health
curl.exe -4 -v --connect-timeout 5 --max-time 15 https://api.example.test/health
~~~

In Windows PowerShell 5.1, `curl` is an alias for `Invoke-WebRequest`; invoke `curl.exe` explicitly to run the real curl binary and flags. `Get-NetRoute` lists routes without guaranteeing which route an **application picked** amidst VPNs, interface metrics, policies, or route flaps. Cross-check with network events/captures and Windows-version-appropriate route commands if needed.

`Test-NetConnection -ComputerName api.example.test -Port 443` is a TCP test that picks one address from DNS. Passing **does not prove both IPv4 and IPv6 work**. Record `RemoteAddress`, source address if shown, and `curl.exe -6/-4` outcomes. Never infer from **one** TCP test that slow IPv6 is caused by TLS or HTTP.

### Browser DevTools Can Hide Failed Attempts

DevTools Network typically shows the winning request along with its **winning remote address**, timings, connection reuse, and protocol. Internally, the browser may race IPv6/IPv4 without exposing every failed SYN on the request waterfall. When necessary, collect authorized **browser netlogs/network diagnostics** or brief client/edge packet captures. Never conclude "the browser never tried IPv6" simply because the request displays a remote IPv4 address.

Toggling VPN, DoH, HTTP/3, or browser proxies should only be an **authorized, controlled comparison**, changing one variable at a time. Do not edit permanent IPv6 preferences or disable IPv6 host-wide to "cure" delays before pinpointing the fault.

## 9. Packet Capture: Pinpointing Which Hop Drops the IPv6 Attempt

When troubleshooting TCP/443 HTTPS, capture only necessary packets at client, gateway, and server. Linux BPF filters for IPv6:

~~~bash
# Bounded packet count; replace eth0 and IP with real environment values.
sudo tcpdump -ni eth0 -s 160 -c 150 \
  '(ip6 and host 2001:db8:100::20) or icmp6'

# Briefly observe IPv6 TCP SYN/SYN-ACK and ICMPv6:
sudo tcpdump -ni eth0 -vv -s 160 -c 150 \
  '((ip6 and tcp port 443) or icmp6)'
~~~

In Wireshark:

~~~text
ipv6
ipv6.addr == 2001:db8:100::20
tcp.flags.syn == 1
tcp.analysis.retransmission
icmpv6
icmpv6.type == 1
icmpv6.type == 2
icmpv6.type == 133 || icmpv6.type == 134
icmpv6.type == 135 || icmpv6.type == 136
~~~

These are **multiple independent display filters**, not meant to run simultaneously. Reading them:

- **ICMPv6 Type 1:** Destination Unreachable; check specific code—not all Type 1s share the same cause.
- **ICMPv6 Type 2:** Packet Too Big (PTB), critical for IPv6 PMTUD.
- **Type 133/134:** Router Solicitation/Router Advertisement.
- **Type 135/136:** Neighbor Solicitation/Neighbor Advertisement.

Field names can vary slightly across Wireshark versions; check your build's field list. Capturing TCP/443 **misses** QUIC/HTTP/3 on UDP/443; if the app actually uses HTTP/3, inspect UDP/443 and protocol logs rather than applying TCP SYN expectations to QUIC.

### Correlating Client–Gateway–Server via Packets

| Observation Point | If Seen | Initial Conclusion |
| --- | --- | --- |
| Client has IPv6 SYN, gateway LAN ingress does not | Issue between client and gateway, or capture/filter/interface mismatch | Check ND, VLAN/L2, host firewall, source route |
| Gateway LAN ingress has SYN, WAN egress does not | Packet handled/dropped at gateway or took another egress path | Check IPv6 firewall, route, VPN tunnel, counters, offload |
| Server ingress has SYN, server egress has SYN-ACK | Server replied to TCP | Trace return path; does not prove client received it |
| Client receives SYN-ACK, ACK completes | IPv6 TCP established | Proceed to TLS/SNI/PMTU/HTTP if request still stalls |
| ICMPv6 Type 2 matches quoted packet yet blocked on return | Suspect PMTU black hole | Check tunnel MTU, ICMPv6 firewall, source packet sizing |
| No SYN in client capture | Cannot claim network blocked IPv6 | Check whether app picked AAAA/opened socket, source route, proxy, capture point |

For dual-stack, captures should span **both IPv6 SYN and IPv4 SYN in the same window** to prove fallback. If IPv6 SYN appears at T=0 and IPv4 SYN at T=250 ms, and IPv6 SYN-ACK arrives **after** IPv4 already won, the client may abort/ignore IPv6 due to timeout or racing strategy; investigate **RTT/response delay** rather than assuming a firewall drop.

Watch for NIC offload, VPN/tunnels, IPv6 flow labels, ECMP, and capture drops that prevent one interface from telling the whole story. A single capture missing a packet **is insufficient** to blame a router. Record timestamps, interfaces, IPv6 source/destination, TCP source port/sequence, direction, and gateway node.

## 10. ICMPv6 Is Not Just for Ping

IPv6 relies on ICMPv6 for **Neighbor Discovery, Router Discovery, routing errors, and Path MTU Discovery**. Therefore, "blocking all ICMP for security" is a configuration that can **make IPv6 flaky or completely broken**.

| ICMPv6 Group | Type | Diagnostic Role |
| --- | ---: | --- |
| Destination Unreachable | **1** | Indicates unreachable target; specific code matters |
| Packet Too Big | **2** | Signals path MTU cannot carry current packet |
| Time Exceeded | **3** | TTL/Hop Limit exhausted; common in traceroute |
| Parameter Problem | **4** | IPv6 header/next-header/option problem |
| Echo Request / Echo Reply | **128 / 129** | Reachability probe; may be policy-restricted |
| Router Solicitation / Advertisement | **133 / 134** | Discovering/learning routers, prefixes, and link params |
| Neighbor Solicitation / Advertisement | **135 / 136** | Resolving next hop and neighbor reachability |

**Different types need different policies.** Blocking Echo Request breaks `ping -6` while leaving TCP fine; blocking **NS/NA or PTB** causes serious protocol breakage. Firewall policies must align with security design and IPv6 standards—**neither allowing all ICMPv6 unconditionally**, nor mechanically blocking every type.

### IPv6 Packet Too Big and Large Payloads

IPv6 routers **never fragment packets in transit**. When an IPv6 packet exceeds the next hop's MTU, the router drops it and normally emits **ICMPv6 Packet Too Big Type 2**. If that message is lost or ignored, TCP/TLS/HTTP may succeed on tiny packets yet hang when carrying larger data/packets.

~~~text
IPv6 Client -> Tunnel gateway:
  1500 B IPv6 packet
Tunnel outer path permits only 1400 B, cannot forward per policy
Gateway -> Client:
  ICMPv6 Packet Too Big, MTU=1400 (hypothetical)

If PTB arrives and is processed:
  Sender shrinks packets to match PMTU

If PTB is blocked:
  Sender keeps transmitting oversized packets, retransmitting/timing out
~~~

A client where `curl -6` connects TCP yet hangs downloading a large HTTP body **is not a classic initial-SYN failure**. It points to **IPv6 PMTU, TLS stream sizing, TCP retransmissions, or server stalls** after TCP is established. Never conflate this with the "IPv6 SYN blackhole then IPv4 fallback" pattern; the two failures occur in **different phases**.

## 11. Seven Real-World Diagnostic Scenarios

### Case A — IPv6 SYN Blocked, Final HTTP Still Returns 200 via IPv4

**Hypothetical symptom:** Legacy Java app calling `https://api.example.test` stalls 3–5 seconds on new connections; modern browsers on the same host take only hundreds of ms or feel instant. `curl -4` returns HTTP 200 in 100 ms; `curl -6` times out connecting.

**Evidence chain:** DNS returns A and AAAA in 20 ms. On the client, IPv6 SYN repeats to `2001:db8:100::20:443` while the gateway firewall logs a drop policy; no SYN-ACK. The SDK falls back to IPv4 only after sequential timeout, whereas browsers launch IPv4 early via Happy Eyeballs. Server logs see requests only from IPv4.

**Isolation:** **Pre-TCP-established IPv6 path failure**, with user delay governed by client fallback behavior. Inspect IPv6 listener, port 443 firewall, return route, RA/ND, and target IP. Fix the IPv6 endpoint or policy at the right hop under approval. **Do not default to deleting AAAA or disabling IPv6** without assessing IPv6-only clients and other paths.

### Case B — Stale AAAA on One CDN Node

**Hypothetical symptom:** Hostname has three AAAAs. On one ISP, roughly 1/3 of cold connections stall before switching to IPv4, whereas corporate LAN works cleanly.

**Evidence chain:** DNS returns different AAAAs by resolver/location. Using `curl -6 --resolve` with matching hostname/SNI, two IPv6 endpoints respond fast while one gets no TCP SYN-ACK. The provider confirms an old node remained published or has a BGP/path outage.

**Isolation:** **One specific AAAA/IPv6 endpoint** is the suspect, not all IPv6. Save records/TTL, target IPv6, source ISP, timestamps, and node IDs. Fix publication, routing/health checks, and rollout in CDN/DNS with the owner rather than changing settings on user laptops.

### Case C — GUA Present, Default Router Wrong or Expired

**Hypothetical symptom:** A laptop receives an IPv6 global address yet `curl -6` reports `Network is unreachable` or stalls. DHCP IPv4 works fine.

**Evidence chain:** `ip -6 address` shows a GUA, yet `ip -6 route` lacks a valid default route, or default points to `fe80::1` on a stale VPN interface. Neighbor Discovery fails on that interface. Disconnecting VPN updates routes/RAs and restores IPv6.

**Isolation:** **Local IPv6 route/RA/neighbor state**, not origin TLS. Check router advertisements, RA Guard, default-route lifetime, interface metrics, and VPN split tunneling. Do not alter service AAAA records when the client cannot even route a SYN.

### Case D — IPv6 SYN Reaches Server, SYN-ACK Blocked on Return

**Hypothetical symptom:** Client `curl -6` retransmits SYN and times out. Client-side firewall allows egress to the IPv6 server; server TCP stack logs/captures confirm SYN arrived.

**Evidence chain:** Server pcap captures SYN from the client's IPv6 source and outbound SYN-ACK, yet a return-path firewall drops SYN-ACK due to rules, prefix mismatch, or asymmetric routing. The client never sees SYN-ACK.

**Isolation:** **IPv6 return path** fault—never claim the server lacks a listener or the client failed to send. Check return BGP/routes/ACLs, privacy/ULA source IPs, stateful firewall state, and NAT64/proxies if present. Fixing only ingress while leaving egress/return broken leaves the symptom intact.

### Case E — IPv6 TCP Connects, Wrong TLS Certificate on IPv6 Virtual Host

**Hypothetical symptom:** `curl -4` connects and passes TLS verification. `curl -6` reports `SSL certificate problem: certificate subject name does not match` almost immediately after TCP completes.

**Evidence chain:** IPv6 SYN/SYN-ACK/ACK complete, server sends TLS handshake, and leaf certificate contains only `DNS:edge.example.test`, while the URL uses `api.example.test`. IPv4 ingress serves a cert covering the right hostname.

**Isolation:** **SNI/certificate binding on the IPv6 endpoint**, not an IPv6 blackhole or missing IPv6 route. Compare URL hostname with SAN, CA chain, and TLS termination on that exact IP. Never skip verification, and do not assume every slow IPv6 failure triggers Happy Eyeballs: post-TCP TLS errors follow app-specific retry rules.

### Case F — IPv6 PMTU/ICMPv6 PTB Blocked Inside a Tunnel

**Hypothetical symptom:** IPv6 TCP/443 handshakes fast; small GETs return HTTP 200, yet large response downloads hang. `curl -4` works. The client's IPv6 path crosses a tunnel with extra encapsulation overhead lowering MTU.

**Evidence chain:** Server sends large packets; tunnel gateway detects MTU exceeded and emits ICMPv6 PTB, yet firewall policy drops PTB before it reaches the sender. TCP retransmissions climb as the sender fails to shrink packets. Another tiny HTTP request still passes.

**Isolation:** **Post-TCP-established IPv6 PMTU black hole**, not IPv6-before-IPv4 selection. Inspect ICMPv6 Type 2, inner/outer MTU, TCP sizing, tunnel policy, and bidirectional captures. Never block all ICMPv6; apply a policy-compliant fix instead of merely bumping HTTP timeouts.

### Case G — Browser Fast, Sequential IPv6 SDK Hits Deadline

**Hypothetical symptom:** Browser returns fast over IPv4 on the same URL. A backend service uses a different client SDK; requests try IPv6 until timing out before trying IPv4, blowing a 2-second deadline with `DEADLINE_EXCEEDED` or connect timeout.

**Evidence chain:** Browser netlog/capture shows IPv4 SYN started early while the IPv6 attempt was still pending. SDK logs show IPv4 opens only after IPv6 fails completely; the deadline expires before IPv4 can handshake. DNS, hostname, and identical target IPs match.

**Isolation:** **Two distinct factors**: the broken IPv6 path is an infrastructure fault, while the SDK's **address-selection/fallback/deadline policy** determines blast radius. Fix the path and evaluate upgrading the TLS/HTTP client library or enabling supported Happy Eyeballs / connect-timeout tuning. Never raise deadlines infinitely or strip IPv6 server-wide before checking other clients.

## 12. Analyzing Slowness Using an Evidence-Backed Timeline

When users report "first page load stalls 2 seconds, second load is fast," gather a **full multi-stage timeline**. Example:

~~~text
T=00 ms    Client initiates URL request
T=12 ms    DNS A/AAAA ready
T=18 ms    Client kernel sends IPv6 SYN (source 2001:db8:200::100)
T=19 ms    Gateway receives IPv6 SYN, drops per IPv6 ACL
T=268 ms   Client sends IPv4 SYN (source 192.0.2.100)
T=289 ms   Receives IPv4 SYN-ACK, sends ACK
T=335 ms   IPv4 TLS finishes; cert valid
T=353 ms   HTTP GET arrives at origin
T=371 ms   HTTP 200 reaches client
~~~

To turn an illustrative table into an evidence-backed conclusion:

- **DNS timestamps:** from resolver/client instrumentation, noting DNS cache hits vs. live queries.
- **TCP attempts:** packet captures or socket/network events at client and gateway, including source IP/port, destination IP/port, SYN, and SYN-ACK.
- **TLS layer:** client TLS start/completion times and real endpoint name; verify cert/ALPN validity.
- **HTTP/application:** request ID, server receipt timestamp, TTFB, and handler duration.
- **Fallback:** identify which client component launched IPv4 and when; never subtract timestamps from unsynchronized hosts without checking NTP/skew.

### Useful Calculations

~~~text
Elapsed time from IPv6 SYN start to IPv4 SYN:
    268 - 18 = 250 ms   (hypothetical)

Elapsed time from IPv4 SYN to HTTP 200:
    371 - 268 = 103 ms  (hypothetical)

Total from request start to HTTP 200:
    371 ms
~~~

From **this specific measurement**, there is at least a delay before launching the IPv4 attempt; yet **you cannot attribute the entire 250 ms to a specific router timer**. DNS latency, client fallback scheduling, CPU scheduling, and measurement overhead can all contribute. To blame an IPv6 firewall, you also need **drop logs/captures at that exact gateway and control tests**.

### Comparing Cold vs. Warm Connections and Across Regions

| Variable | Why Record It |
| --- | --- |
| **Cold connection** | May incur DNS + multiple address attempts + TCP + TLS |
| **Warm/pooled connection** | May reuse an existing IPv4 socket, skipping IPv6 selection per request |
| **IPv6 source prefix/ISP/VPN** | Changes return routes/ACLs, RA/ND, and NAT64 |
| **IPv6 destination AAAA/CDN node** | A single broken node can hide when clients land on other nodes |
| **HTTP protocol h1/h2/h3** | H3 uses QUIC/UDP, not TCP SYN; protocol fallback differs from address fallback |
| **Client library/version** | Happy Eyeballs, address selection, and retry/deadlines vary |
| **Proxy/split DNS/DoH** | Changes who resolves DNS, the route, and the endpoint address |

Never read an HTTP `200` on the server and blame handler latency for the total user time: IPv6 attempts that **never reached the HTTP server** leave zero entries in origin access logs. True time attribution requires **client-side observability**.

## 13. Distinguishing Non-Pure Dual-Stack Topologies

### IPv6-Only + DNS64/NAT64

An IPv6-only client can reach an IPv4-only service via **DNS64** synthesized AAAAs and **NAT64** translation from IPv6 to IPv4. In that setup:

- The synthesized AAAA **does not represent** a native IPv6 origin listener; packets traverse the NAT64 gateway.
- `curl -4` on the IPv6-only client fails because **no IPv4 path exists**, even while the URL works via IPv6/NAT64. Do not call the network broken just because IPv4 cannot be forced.
- If a synthesized AAAA exists yet NAT64 translation/routing/firewalls fail, check the NAT64 prefix, DNS64 view, translator state, and IPv4 path behind the translator.
- Systems with **464XLAT** let IPv4-only apps run on IPv6-only access networks, adding another translation hop; do not apply a naive IPv6-vs-native-IPv4 Happy Eyeballs model.

### Dual-Stack Over Split-Tunnel VPN

A VPN may tunnel IPv4 while sending IPv6 straight out to the Internet, or tunnel both families over separate routes. When DNS returns AAAA, apps may send **IPv6 outside the VPN** while IPv4 goes inside, hitting wrong policies or unauthorized source IPs. Conversely, a VPN may route IPv6 to an internal gateway lacking IPv6 egress. Record the **actual route with IPv6 source**; never infer IPv6 paths from IPv4 routes.

### Proxies and Service Meshes

An HTTP proxy can run DNS/Happy Eyeballs **at the proxy**. Clients establish TCP only to the proxy, so `curl -6` on the client measures **IPv6 to the proxy**, not to the origin. In a service mesh, sidecars open separate **TCP/TLS connections** upstream with their own address selection. When origin logs show only IPv4 while clients see delays, distinguish where address racing happens: browser, system proxy, ingress, or service-mesh sidecar.

### HTTP/3 and Protocol Fallback

Browsers can try HTTP/3/QUIC on UDP/443 and fall back to HTTP/2/TCP per policy, while HTTP/3 also runs IPv6/IPv4 address selection. **HTTP/3→HTTP/2 fallback** and **IPv6→IPv4 fallback** are **two different decisions**. Test with `curl --http1.1 -4/-6` or `--http2` where supported to isolate TCP/IPv6 paths first, then test QUIC separately if needed. Never claim IPv6 TCP SYN drops in a transaction actually running HTTP/3/UDP.

## 14. Decision Tree for Isolating Pre-IPv4 Latency

~~~mermaid
flowchart TD
    A["Dual-stack FQDN request slow or failing"] --> B["Measure DNS answers and lookup time"]
    B --> C{"Both A and AAAA exist and visible to client?"}
    C -- "No" --> D["Check resolver, cache, split DNS, DNS64/DoH"]
    C -- "Yes" --> E["Compare curl -6, curl -4, curl auto\nsame endpoint and path"]
    E --> F{"Does IPv6 TCP SYN leave client?"}
    F -- "No" --> G["Check address selection, local route, source, RA/ND, proxy"]
    F -- "Yes" --> H{"Does IPv6 SYN-ACK return to client?"}
    H -- "No" --> I["Capture client/gateway/server, firewall, IPv6 return route"]
    H -- "Yes" --> J{"Do IPv6 TLS and HTTP complete?"}
    J -- "No" --> K["Check cert/SNI/ALPN, ICMPv6 PTB, TCP retransmissions"]
    J -- "Yes" --> L["Compare IPv6 TTFB and app/server logs, resource/CDN node"]
    G --> M["Inspect IPv4 fallback timeline and client policy"]
    I --> M
    K --> M
    L --> M
    D --> M
    M --> N["Remediate per evidence; re-verify each address family"]
~~~

Operational steps:

1. **Define success:** exact hostname, protocol HTTPS/h2/h3, URL/method, delay duration, and client/network scope.
2. **Record actual client A/AAAA:** resolver, cache, TTL, DoH/VPN/split DNS; if DNS is slow, fix DNS instead of blaming IPv6 transport.
3. **Measure modes concurrently:** forced IPv6, forced IPv4, and auto selection; record tool/version, proxy, remote IP, timings, and verbatim errors.
4. **Check local IPv6:** addresses, routes, source, RA/default router, and neighbor cache; never rely solely on ping.
5. **Follow TCP SYN hop by hop:** leaves client, crosses gateway, reaches server, SYN-ACK returns? If not, find the first missing hop.
6. **If IPv6 TCP succeeds:** inspect TLS/SNI/cert, IPv6 PMTU/PTB, and HTTP/app rather than lumping everything under "IPv6 won't connect."
7. **Measure fallback on the real client:** when did IPv4 start, was it Happy Eyeballs or sequential timeout, and how do deadlines/retries/pools interact?
8. **Isolate by source/destination:** single AAAA, single CDN POP, single ISP/VPN/prefix, single client SDK, or entire IPv6 path.
9. **Apply approved change:** fix route/ACL/RA/ND, listener, CDN record, ICMPv6, MTU, or client address-selection policy at the exact cause, with rollback.
10. **Re-verify:** every real IPv6 endpoint works, IPv4 stays unaffected, cold/warm request latencies and TLS/HTTP statuses match, and fallback delays vanish.

**Analytical rule:** "`curl -4` fast, `curl -6` slow" is **evidence of an address-family divergence**, not a license to disable IPv6. Pinpoint the broken IPv6 hop and fix it or apply an evaluated temporary mitigation.

## 15. Inspecting Server, Ingress, and Monitoring Systems

Once IPv6 SYN is confirmed reaching the server, inspect the listener actually receiving IPv6 and logs at the **exact TLS termination point**. On an authorized Linux server:

~~~bash
# View TCP listeners, bind addresses, and processes if privileged:
ss -ltnp

# Focus on IPv6 sockets listening for TCP:
ss -ltn -6

# IPv6 addresses and return route to hypothetical client source:
ip -br -6 address
ip -6 route get 2001:db8:200::100

# Inspect neighbor cache if source is on the same link:
ip -6 neigh show

# System setting partially affecting dual-stack socket binds:
sysctl net.ipv6.bindv6only
~~~

`2001:db8:200::100` is an **illustrative client source address**. Seeing `:::443` or `[::]:443` listening on IPv6 **does not prove** virtual hosts, TLS certificates, or HTTP routes are configured properly on IPv6. Depending on OS, app, `IPV6_V6ONLY`, and socket options, a wildcard IPv6 socket may or may not accept IPv4-mapped addresses. `net.ipv6.bindv6only` is only one factor; inspect the **actual socket** instead of claiming "`:::443` always serves both IPv4 and IPv6."

| Server-Side Observation | Valid Inference | What to Check Next |
| --- | --- | --- |
| No IPv6 listener on real endpoint | IPv6 TCP may RST or time out depending on firewall | Bind address, LB, published node/port |
| Server ingress sees SYN, server emits SYN-ACK | TCP stack replied on IPv6 | Return route, firewall, and packet delivery to client |
| IPv6 TCP established yet TLS handshake fails | Not a pure SYN blackhole anymore | TLS logs, SNI, cert/SAN, queues, PMTU |
| Cert on IPv6 listener lacks hostname in SAN | IPv6 TLS endpoint identity error | Per-node TLS termination/SNI/cert binding |
| Server HTTP logs show request and slow handler | IPv6 HTTP reached the server | Backend, upstream, DB, resources, TTFB |
| IPv4 and IPv6 hit different backends | Same FQDN yet divergent processing paths | Per-node readiness, config, rollout, and health checks |

**Passing IPv4 health checks do not guarantee IPv6 readiness.** A dual-stack ingress must validate that every published AAAA has matching listener/TLS/HTTP behavior. Passing IPv6 loopback `::1` tests never substitutes for authorized external-network tests.

### Collecting Per-Address-Family Metrics

- **DNS:** A/AAAA lookup latency, cache, resolver/DoH, TTL, and error rates.
- **IPv6 attempts:** TCP/QUIC attempt counts, success/timeout/unreachable, source prefix/ISP, and destination AAAA.
- **IPv4 attempts:** outcomes and start times when requests have multiple candidates.
- **Fallback:** time to winning candidate, rate of clients falling back to IPv4 after IPv6, and SDK versions.
- **TLS/HTTP:** TLS latency, SNI/cert errors, HTTP status, TTFB, total latency, connection reuse.
- **Network:** ICMPv6 1/2, Router/Neighbor Discovery failures, IPv6 ACL drops, return path, and PMTU issues.

A dashboard showing only `http_success_rate=99.99%` can **mask a broken IPv6 path** because requests still finish over IPv4. Tracking **IPv6 connect success rate**, **IPv4 fallback rate**, and cold connection latency exposes the real cause. Restrict client IP retention and handle data per security/privacy policy.

## 16. Self-Assessment Exercises with Answers

| Fact | Question | Answer |
| --- | --- | --- |
| DNS has A and AAAA; final HTTP 200 over IPv4 | Is IPv6 healthy? | **No**; client may have tried IPv6 first then fallen back |
| `curl -6` times out, `curl -4` fast | Should IPv6 be disabled system-wide? | **No**; find the failing hop and evaluate IPv6-only clients |
| Browser fast, legacy SDK slow by 5 seconds | Is this a contradiction? | No; Happy Eyeballs, retries, and pools differ |
| DNS AAAA fast, then IPv6 SYN times out | Is DNS causing the delay? | No evidence of that; check route/ND/TCP path |
| DNS lookup takes 2 seconds with no IPv6 SYN yet | What to inspect? | Resolver, A/AAAA queries, cache, DoH/split DNS |
| Host has IPv6 GUA yet lacks `::/0` default | Is IPv6 Internet guaranteed? | **No**; needs a valid route |
| Default IPv6 gateway is `fe80::1` | Is that wrong? | **No**; link-local next hop is very common |
| IPv6 neighbor state is `STALE` | Definitely broken? | **No**; this cache state can be completely normal |
| Neighbor `FAILED` and no SYN leaving link | What to inspect? | NS/NA, L2, RA, routes, and ICMPv6 filters |
| Server sees IPv6 SYN and sends SYN-ACK; client sees none | Is only the server listener at fault? | No; inspect the **return path** |
| IPv6 TCP connected, cert SAN wrong | Is this a SYN blackhole? | No; TLS hostname verification failure |
| IPv6 TCP stable, large HTTP download hangs | Is SYN failing? | No; check PMTU/PTB, loss, TCP/app |
| ICMPv6 Type 2 | Meaning? | Packet Too Big, supporting IPv6 PMTUD |
| ICMPv6 Type 135/136 | What are they? | Neighbor Solicitation/Advertisement |
| `curl --resolve` pins IPv6 while URL keeps FQDN | Which name does TLS check? | Normally the **hostname in the URL** |
| Client uses HTTP proxy | Does `curl -6` definitely test origin IPv6? | Not yet; check proxy/DNS/actual TCP target |
| Only one AAAA out of three fails | How to isolate? | By that specific **IPv6 node/route/publication** |
| Client on IPv6-only via DNS64/NAT64 | Why might `curl -4` fail to run? | No native IPv4 path; synthesized AAAA + NAT64 is the valid path |
| First request slow, next request fast | Definitely IPv6 fault? | Not yet; could be cache, DNS, TLS, connection reuse |
| HTTP/3 behaves differently from HTTP/2 | Definitely caused by IPv6? | No; QUIC/UDP and protocol fallback differ from TCP |

### Exercise A — Calculating Delay Between Two Attempts

**Prompt:** DNS A/AAAA ready at T=10 ms. Client emits IPv6 SYN at T=20 ms, receives no SYN-ACK; starts IPv4 SYN at T=320 ms. IPv4 establishes at T=345 ms, TLS finishes at T=390 ms, and HTTP 200 arrives at T=430 ms. What is the gap between attempts and what can be concluded?

**Answer:** `320 − 20 = 300 ms`. The client paused before initiating the IPv4 candidate, consistent with a fallback policy. To blame a gateway, you still need **IPv6 SYN/drop/route evidence at that exact hop**. Do not claim a router definitely has a 300 ms timer configured.

### Exercise B — Slow DNS vs. Broken IPv6 SYN

**Prompt:** SDK logs `DNS lookup = 1.8 s`, `IPv4 connect = 20 ms`, and captures show zero IPv6 SYNs. Can you conclude Happy Eyeballs waited 1.8 seconds on IPv6?

**Answer:** **No.** The evidence shows name resolution consumed the time. Inspect A/AAAA queries/responses, DNS retries/cache/DoH, thread scheduling, and socket events. Never blame IPv6 SYN when no attempt or log entry exists.

### Exercise C — SYN-ACK Never Returns

**Prompt:** Client sends IPv6 SYN; edge forwards to server; server emits SYN-ACK, yet client sees only SYN retransmissions. What should be measured first?

**Answer:** Capture along the **return path** server egress → firewall/LB → client ingress; check source IPv6 address, ACLs, stateful policies, routes/ECMP, VPNs, and RA/neighbor on relevant links. Do not change AAAA when the server already received traffic on the right IP.

### Exercise D — Deadlines Masking Infrastructure Failures

**Prompt:** A client SDK sets a 2-second connect timeout and a 1-second total RPC deadline. IPv6 SYN drops, so the client never opens IPv4 before deadline. Does bumping the deadline to 60 seconds fix the root cause?

**Answer:** **No.** It only alters symptoms while the broken IPv6 path remains. Investigate SYN/ACL/routing plus Happy Eyeballs and retry/timeout policies per library support. For RPCs with side effects, verify idempotency before retrying.

### Exercise E — PMTU Breaking After TCP Established

**Prompt:** IPv6 TCP handshake passes, small HTTP works, large responses retransmit. Gateway emits ICMPv6 PTB MTU=1400, yet a firewall drops PTB before it reaches the source server. Why doesn't adding an IPv4 A record fix the real issue?

**Answer:** The IPv6 path still has a **PMTU black hole**; dual-stack clients may switch to IPv4, yet IPv6-only clients still fail. Inspect the ICMPv6 PTB path, tunnel MTU, and proper packetization at that hop, then re-test TCP/HTTP over IPv6.

## 17. Dual-Stack Latency Investigation Report Template

~~~text
Timestamp, timezone, client/OS/SDK/version:
URL, FQDN, port, HTTP h1/h2/h3, proxy/VPN:
DNS resolver/DoH/cache, A and AAAA received by client, TTL:
Actual IPv4/IPv6 source, actual IPv4/IPv6 destination, interface:
IPv6 GUA/ULA/link-local, default route, RA, and neighbor state:
Observed Happy Eyeballs / address-selection policy:
Cold vs. warm connection, retry attempts, and deadlines:
DNS start/end; IPv6 attempt start, SYN/SYN-ACK/ACK:
IPv4 attempt start, SYN/SYN-ACK/ACK:
TLS SNI/cert/ALPN; HTTP request/TTFB/response:
Client, gateway, server pcaps/logs; first hop where packet disappears:
ICMPv6 Type 1/2/135/136, return route, and PMTU:
Winning remote IP, HTTP status, total elapsed:
One or multiple AAAAs/CDN nodes/ISPs/prefixes affected:
Verified evidence and remaining open hypotheses:
Approved change, rollback, post-fix verification:
~~~

## 18. Key Takeaways

**Proper dual-stack is more than DNS having A and AAAA.** Clients need a valid IPv6 source, routes/default router, Neighbor Discovery, forward/return paths, firewalls, transport, and working TLS/HTTP at the IPv6 endpoint. Happy Eyeballs can **cut latency when IPv6 fails** by trying IPv4, yet remaining delay depends on candidate scheduling, client SDKs, DNS, caching, proxies, and connection pooling.

**"`curl -4` fast, `curl -6` slow" is a signal to investigate, never a license to disable IPv6.** Trace **DNS answer → IPv6 source/route → hop-by-hop SYN and SYN-ACK → IPv4 attempt timestamp → TLS → HTTP**, separating DNS delays, SYN blackholes, TLS certificate mismatches, IPv6 PMTU/ICMPv6 faults, and application latency. Do not overlook DNS64/NAT64 or VPN/proxy paths when present in the architecture.

Once evidence is clear, fix **the exact broken component**: AAAA/node readiness, IPv6 listener/cert, route/RA/ND, IPv6 ACL, ICMPv6/PTB, tunnel MTU, or policy-compliant client fallback. Never disable IPv6 system-wide or stretch timeouts infinitely to mask faults; re-verify **IPv6/IPv4 connect rates, cold/warm latency, and business outcomes** across authorized network paths.
