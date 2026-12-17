# Analyzing Client-Side Address Selection Order and Happy Eyeballs

## Learning Objectives

In the **IPv6 and Dual-Stack** chapter of the **NETWORK_TROUBLESHOOTING** module, a hostname commonly has both **AAAA (IPv6)** and **A (IPv4)** records. Users may experience fast website loads even when IPv6 is broken, or only certain applications hang when accessing the same hostname. Two hosts on the same network may pick different destination addresses; a single client may even try IPv6 first and then complete the connection over IPv4.

Accurate analysis requires separating **DNS resolution**, **policy-processed address order**, **source/route selection**, **connection initiation order**, and **which connection the application ends up using**. **Happy Eyeballs** is a mechanism enabling supporting clients to discover and race addresses across both IP families in a controlled manner to minimize delay when one path is degraded; it does not fix broken DNS, routing, firewalls, or TLS in the infrastructure.

This lesson follows the **NETWORK_TROUBLESHOOTING** module workflow: define symptoms and scope, then use logs, measurement tools, and packet captures to isolate root causes across DNS, IP, TCP, TLS, and HTTP, **without changing configuration by guesswork**.

After completing this lesson, you will be able to:

1. Distinguish **DNS A/AAAA answers returned**, **the address list provided by the OS/API**, **destination addresses attempted**, and **the address that actually connected**.
2. Explain the purpose of **RFC 6724** source address selection and destination address sorting rules along with OS-specific policy limitations.
3. Describe how Happy Eyeballs (especially the mechanism specified in **RFC 8305**) coordinates DNS A/AAAA results with staggered IPv6/IPv4 connection attempts.
4. Read timelines of IPv6 SYN, IPv4 SYN, and SYN-ACK to identify the "winning path" when attempts overlap; avoid confusing DNS query order with connection order.
5. Use read-only tools on **Linux, Windows, and macOS**, plus `curl -4/-6`, cURL timings, TCP captures, and application logs for controlled comparisons.
6. Separate IPv6 routing/Neighbor Discovery, firewall, PMTU, DNS64/NAT64, proxy, and TLS errors from client-side fallback behavior.
7. Write evidence-backed conclusions noting limitations when an OS, browser, or runtime uses custom algorithms or caches.

> **Principle:** "AAAA appears before A" **does not prove** the client will use IPv6; "the client sent an IPv6 SYN first" **does not prove** IPv6 wins; "the site still opens" **does not prove** IPv6 is healthy if the client fell back to IPv4.

## 1. One Hostname Can Lead to Multiple Connection Paths

Suppose hostname `api.example.test` has illustrative DNS records:

~~~text
api.example.test.  60 IN AAAA 2001:db8:20::10
api.example.test.  60 IN AAAA 2001:db8:20::11
api.example.test.  60 IN A    192.0.2.20
api.example.test.  60 IN A    192.0.2.21
~~~

These are **documentation-reserved addresses**, not servers to probe. An application may:

- Receive all or a subset of addresses from the DNS resolver/cache.
- Receive a list **sorted by destination-selection policy** applied by the API/runtime.
- Check **IPv6/IPv4 source address** availability and routes toward each target.
- Try connecting to `2001:db8:20::10`, then `192.0.2.20`, or stagger attempts per Happy Eyeballs.
- Win with IPv4 even though the IPv6 SYN went out first.
- Proceed with TLS/HTTP on the winning connection or try further targets per library logic.

### 1.1. Five Concepts to Track Separately

| Concept | Example | Does Not Prove on Its Own |
| --- | --- | --- |
| **DNS answers** | AAAA and A both present | That the host has a usable IPv6 route |
| **Address order** | AAAA returned before A by API | That the app uses only the first address without Happy Eyeballs |
| **Connection attempt** | Client sends SYN to IPv6 | That SYN-ACK will arrive or IPv6 will win |
| **Connection selected** | TCP/443 connects to `192.0.2.20` | That the IPv6 server does not exist |
| **Request outcome** | HTTP 200 over IPv4 | That the same request would succeed over IPv6 |

**DNS response order on the wire** does not necessarily equal **API address order**, nor does it equal **SYN order on the network**. This is the single most important distinction to avoid misdiagnosis.

### 1.2. Milestones in a Real Request

~~~text
T0   App requests https://api.example.test/health
T1   Resolver returns/supplies A and AAAA to the app
T2   Client builds list and picks initial target address
T3   Starts one or more TCP connection attempts
T4   One TCP connection completes and is selected
T5   TLS handshake (SNI, certificate, ALPN) completes or fails
T6   HTTP request is sent
T7   HTTP response is received/completed
~~~

A Happy Eyeballs client mainly operates during **connection discovery and attempt racing**. If the TLS certificate fails at T5, do not assume the algorithm automatically continues trying IPv4 and hides the TLS fault; behavior varies by library and policy, and Happy Eyeballs **is not a TLS verification workaround**.

## 2. Dual-Stack Does Not Mean IPv6 Always Wins Priority

A **dual-stack** machine can speak both IPv4 and IPv6. Yet real reachability to a destination depends on:

- Does the interface have IPv6 **global unicast**, ULA, or only link-local?
- Does the IPv6 default route work and route packets symmetrically?
- Which IPv6 source address will be chosen, and can that source traverse the target network?
- What do DNS AAAA/A return, and which resolver does the machine use?
- Does the client/browser/runtime implement Happy Eyeballs, and what are its delays and scheduling policy?
- Are VPNs, policy routing, proxies, NAT64/DNS64, service meshes, or egress firewalls in the path?
- Does the AAAA endpoint share the same listener/TLS/SNI/certificate as the A endpoint?

### 2.1. Link-Local IPv6 Is Not a Default Path to the Internet

A host can have an `fe80::` link-local address on its interface alongside IPv4 Internet, yet **lack an IPv6 default route or global source**. Seeing an IPv6 address in `ip -6 addr` or `ipconfig /all` **is insufficient** to claim IPv6 Internet capability.

Link-local has **interface scope**. Commands targeting `fe80::...` generally require specifying the scope/zone interface per OS syntax. Never use an example host's link-local as a public Internet destination.

### 2.2. Global, ULA, Temporary, and Deprecated Addresses

| IPv6 Type | Situation | What to Check |
| --- | --- | --- |
| Global unicast | IPv6 Internet access per route/policy | Source, gateway, firewall, return route |
| ULA `fc00::/7` | Private internal network | Scope/policy; does a route to the service exist? |
| Link-local `fe80::/10` | Neighbor Discovery, local link | Zone/interface required in many commands |
| Temporary/privacy source | Client picks an IPv6 source rotating over time | Log exact source chosen at failure time |
| Deprecated source | Address still exists yet is avoided for new connections | Preferred lifetime, source selection, RA |
| Tentative/DAD | Address has not completed Duplicate Address Detection | Not yet usable as a normal source |

If for the same AAAA target one client picks a temporary source and another picks a stable source, source firewalls/ACLs or routing may treat them differently. Always record the **actual source IP** of the connection, not merely the host's address inventory.

## 3. DNS A and AAAA: Results, Cache, and Timing

**A** records hold IPv4; **AAAA** records hold IPv6. Resolvers may query both concurrently or sequentially, serve from cache, share results per app/OS, or receive responses over DoH/DoT rather than plain UDP/53.

### 3.1. DNS States That Must Be Distinguished

| Observation | Possible Meaning | Next Check |
| --- | --- | --- |
| Both A and AAAA present | Hostname has two address families | Route/source, selection order, attempt timeline |
| A present, AAAA absent | Target published over IPv4 or resolver filters AAAA | DNS response RCODE, resolver policy |
| AAAA present, A absent | IPv6-only target or DNS64/other policy | IPv6 capability, NAT64, endpoint design |
| AAAA query times out, A succeeds | DNS query path or resolver behaves differently by type | DNS timing, retries/cache, client wait policy |
| AAAA returns NODATA | Name exists, lacks that record type | Not equivalent to NXDOMAIN for the whole name |
| NXDOMAIN | Resolver reports name does not exist per current data/policy | DNS caching/search domains/split horizon |
| SERVFAIL | Resolver could not answer successfully | DNSSEC/upstream/resolver logs |
| AAAA points to broken IPv6 backend | DNS has record, service unreachable | IPv6 SYN/TLS/backend at that specific IP |

Do not lump **NXDOMAIN**, **NODATA**, **SERVFAIL**, and **timeout** together as "DNS didn't return AAAA." Effects on application resolvers, caching, and fallback differ.

### 3.2. Display Order Is Not Necessarily Usage Order

A DNS tool may print AAAA before A due to how it queries or formats output. An API like `getaddrinfo()` can return a list already sorted by address-selection policies. Browsers maintain **separate DNS caches and connection pools**; proxies resolve names **at the proxy**, not on the client.

**`dig AAAA` does not prove the browser used that result.** To investigate a request, record the app, actual resolver, selected address, and connection remote address.

### 3.3. DNS Response Timing and Happy Eyeballs

A client can avoid waiting too long for AAAA before acting on A, though **exact A/AAAA querying and attempt delays** depend on the RFC/implementation. Some resolvers return cached AAAA immediately and A slowly, or vice versa. If measuring DNS with a different tool than the app uses, do not assume app query timing matches.

To isolate "slow DNS" from "slow IPv6 connect," separate:

~~~text
DNS query sent  -> DNS answer received
Address list built / sorted
First TCP SYN   -> SYN-ACK / connect error / timeout
Second TCP SYN  -> SYN-ACK / connect error / timeout
TLS handshake   -> completed or error
HTTP response   -> completed or error
~~~

If a request spends 300 ms before the first SYN leaves, that may be resolver/cache/scheduling; do not blame IPv6 TCP timeout by default.

## 4. RFC 6724: Source Selection and Destination Sorting

**RFC 6724** defines default algorithms for **IPv6 Default Address Selection**, covering **source address selection** and **destination address selection**. Operating systems often apply custom policies/adjustments, and many runtimes layer Happy Eyeballs on top of the resulting list.

### 4.1. Source Address Selection Is Not Trivial

Before connecting to an IPv6 address, the host normally needs a valid **source address** for that route/interface. If only link-local exists or no compatible-scope source is available, trying the AAAA can fail immediately inside the local stack.

Illustrative example:

~~~text
Host:
  eth0: 192.0.2.40/24
  eth0: 2001:db8:10::40/64
  wg0 : 2001:db8:90::40/64
Routes:
  IPv4 default via 192.0.2.1
  IPv6 default via 2001:db8:10::1
  IPv6 2001:db8:50::/48 via wg0

Destination: 2001:db8:50::20
=> Source/interface may be chosen per wg0 route/policy,
   not defaulted to eth0's 2001:db8:10::40.
~~~

This is a logical illustration; exact behavior depends on network config, source-selection rules, and policy routing. **Never assume the source comes from the first listed interface.**

### 4.2. Destination Selection: Conditional Ordering

Key operational principles:

- Avoid destination addresses that are unusable due to **scope or lack of a matching source**.
- Prefer destination addresses with suitable **scope/label/precedence** in the policy table.
- Selection is influenced by the **source address** chosen for each candidate destination.
- Default sorting typically ranks global IPv6 destinations ahead of IPv4-mapped representations, yet **there is no universal rule "IPv6 always first in every scenario."**
- IPv6 prefix policies can be **customized by OS/admins**; app APIs may also pass flags (e.g., omitting families without matching local interface addresses).

### 4.3. Precedence/Label: Not a Universal Priority Table Across All Hosts

RFC 6724 uses a **policy table** with prefixes, precedence, and labels. Illustrative RFC defaults for common prefixes:

| Policy Prefix | Illustrative RFC Default Precedence | Role |
| --- | ---: | --- |
| `::1/128` | 50 | Loopback |
| `::/0` | 40 | General IPv6 |
| `::ffff:0:0/96` | 35 | IPv4-mapped representation |
| `2002::/16` | 30 | 6to4 (historical) |
| `fc00::/7` | 3 | ULA |

**This table shows only part of the RFC's default policy, not verified output for every OS.** Modern systems customize it, especially prefix policies or transition mechanisms. Precedence does not mean "pick the biggest number and stop"; the algorithm evaluates source/destination matching rules, scope, and labels.

### 4.4. Why Does `getaddrinfo` Differ from `dig`?

- `dig` shows DNS answers for a raw query and does not simulate RFC 6724.
- `getaddrinfo()` on many systems returns a list shaped by resolver/OS policies.
- **Browsers/runtimes** can maintain custom DNS engines, caches, sorting, network-change detection, and connection racing.
- API flags like `AI_ADDRCONFIG` affect returned families based on interface configuration; **exact behavior depends on library and OS**.

Never run `getent ahosts` once and assume Chromium, cURL, Java, and .NET share the same candidate list and order. Inspect the actual application.

## 5. What Problem Does Happy Eyeballs Solve?

**Happy Eyeballs** describes a client strategy of attempting **IPv6 and IPv4** connections on a staggered/racing schedule so users do not wait for a broken family to time out completely when the other family works. Version 1 was specified in RFC 6555; **RFC 8305** defines Happy Eyeballs Version 2 with improvements to resolution and attempt scheduling.

### 5.1. Why Not "Try IPv6 Until Timeout, Then Try IPv4"?

When AAAA exists yet the IPv6 route/firewall causes a **silent drop**, a TCP connect waits through multiple SYN retransmissions. Waiting out a full TCP connect timeout before trying A makes page loads painfully slow.

~~~text
Naive sequential attempt:
IPv6 SYN ------- retry ------- retry ----- timeout (several seconds)
IPv4 SYN ---------------------------------------- SYN-ACK OK
Large total delay even though IPv4 is healthy.

Happy Eyeballs (illustrative):
IPv6 SYN ----- waiting...
       intentional stagger delay
IPv4 SYN ----- SYN-ACK OK
=> IPv4 connection selected; no need to wait out long IPv6 timeout.
~~~

### 5.2. Success Means Connecting, Not "IPv6 Must Win"

The goal is **low connection latency and high connectivity**, not forcing IPv6 to win. When IPv6 works and responds promptly, the client picks IPv6. When IPv6 is blackholed and IPv4 is fast, the client picks IPv4. Evaluate both **user experience** and **IPv6 path health independently**, since Happy Eyeballs can hide infrastructure breakage from users.

### 5.3. Not Every Application Runs the Same Algorithm

- Browsers have their own connection pools, HTTP/2, HTTP/3, and racing logic.
- cURL/libcurl implements Happy Eyeballs for applicable transports; timing/config depends on version and build.
- Custom socket apps may simply call `connect()` on the first address from `getaddrinfo()` and block until timeout.
- Some runtimes implement IPv4/IPv6 racing in their own connectors with varying concurrency and delays.
- DoH, proxies, or caching can make network-level DNS observations diverge from internal app behavior.

**Never conclude "Windows/Linux supports IPv6, so this app definitely has Happy Eyeballs."** It is behavior of a specific **client/application/network library** in context, not a single OS switch.

## 6. Happy Eyeballs Version 2: Modeling the Process

RFC 8305 describes ideas for **resolving A/AAAA without one family blocking the other**, interleaving address lists, and staggering connection attempts with appropriate delays. Exact details vary by implementation, OS, and version.

### 6.1. Conceptual Decision Flow

~~~text
App requests https://api.example.test
                  |
                  v
           Query DNS AAAA and A
           (concurrently or staggered)
                  |
                  v
    Build candidate address list
       + destination/source policy
       + per-family usability
                  |
                  v
     Start highest-priority attempt
                  |
                  +---- TCP connect succeeds -> keep winning connection
                  |
                  +---- Not connected after stagger delay
                  |       -> start next candidate attempt
                  |
                  +---- Prior attempts may continue briefly
                  |
                  v
         Pick first successful connection
                  |
                  v
           TLS / HTTP / gRPC separately
~~~

**"Racing" does not necessarily fire two SYNs simultaneously.** Typically an **intentional delay** precedes the next attempt to avoid duplicating connections whenever the preferred path works normally.

### 6.2. Commonly Cited Delays

RFC 8305 mentions recommended implementation values (such as a default **Connection Attempt Delay** around **250 ms** and a short **Resolution Delay** around **50 ms** where applicable). **These are not mandatory fixed constants for every client.**

An implementation may:

- Tune delays up or down based on historical RTT/connect performance.
- Interleave addresses across families based on sorted preference.
- Cache recently successful families for some duration per policy.
- Reuse DNS caches/connection pools instead of opening new TCP connections per HTTP request.
- Cap concurrent attempts to avoid unnecessary load.

**Do not see a 250 ms gap in a capture and declare with certainty it is RFC 8305.** Correlate with evidence of which addresses the client tried, their outcomes, and implementation version.

### 6.3. Hypothetical Timeline When IPv6 Suffers a Silent Drop

~~~text
Time (illustrative)  Client                         Infrastructure
T+0 ms               Resolver has A and AAAA
T+10 ms              SYN -> 2001:db8:20::10:443   (no SYN-ACK)
T+260 ms             SYN -> 192.0.2.20:443        <- SYN-ACK at 290ms
T+300 ms             Selects IPv4 connection
T+310..430 ms        IPv4 TLS handshake
T+450 ms             Sends HTTP request
T+500 ms             Receives HTTP 200

IPv6 SYN may retransmit or be aborted depending on implementation;
do not assume every attempt reaches TCP ESTABLISHED.
~~~

From this trace, we can say **the client tried IPv6 first and completed TCP over IPv4** in ~290 ms. We cannot tell from this trace alone whether the IPv6 blackhole is a firewall; routing, host/listener, return path, packet loss, and capture drops all remain candidates.

### 6.4. Timeline When IPv6 Wins

~~~text
T+0 ms    Has AAAA 2001:db8:20::10 and A 192.0.2.20
T+10 ms   Client sends IPv6 SYN
T+35 ms   IPv6 SYN-ACK arrives, TCP connected
T+40 ms   Client selects IPv6; no need to start IPv4 attempt
T+...     TLS/HTTP runs on IPv6 connection
~~~

This result does not mean the A record is useless; IPv4 remains a fallback when routes/policies/conditions change. Nor does it prove **every AAAA destination** is healthy if the hostname has multiple IPv6 addresses.

## 7. What Is "Address Selection Order" vs. "Connection Attempt Order"?

Separate three distinct sequences when reading traces:

~~~text
DNS answer sequence:
  AAAA 2001:db8:20::10, AAAA 2001:db8:20::11,
  A 192.0.2.20, A 192.0.2.21

Client/API candidate sequence (example):
  2001:db8:20::10, 192.0.2.20,
  2001:db8:20::11, 192.0.2.21

Wire attempt sequence (example):
  T10 IPv6 SYN -> 2001:db8:20::10
  T260 IPv4 SYN -> 192.0.2.20
  T510 IPv6 SYN -> 2001:db8:20::11
  T540 IPv4 SYN-ACK <- 192.0.2.20  (selected)
~~~

The second sequence need not match raw DNS output; the third sequence need not visit every address in the list because the client stops trying once a connection wins.

### 7.1. Multiple A/AAAA: Which Backend Gets Picked Matters

With two different AAAAs, one IPv6 address may be healthy while the other fails. Meanwhile, the A record might point to a different CDN edge altogether.

**Do not conclude "IPv6 for the entire hostname is broken"** from a single failed connect to `2001:db8:20::10` if `2001:db8:20::11` works. Record the exact remote IP from client logs/cURL, not only the hostname.

### 7.2. Paths Can Differ by Client Source

For the same hostname:

- Office client: AAAA via IPv6 ISP A.
- Home client: AAAA via IPv6 ISP B.
- VPN client: IPv4 through VPN, IPv6 directly over LAN or vice versa depending on route/policy.
- Mobile client: IPv6-only with DNS64/NAT64.
- Client behind HTTP proxy: TCP connection goes to the **proxy**, while the proxy resolves and chooses the upstream family.

Therefore, "works on my machine" is valid only when source network, addressing, and proxy match the failing user's host.

## 8. Linux: Observing DNS, Source, and Route per Family

These commands are **read-only** and use illustrative IPs/hostnames. Never change `gai.conf`, sysctls, routes, DNS, or IPv6 privacy settings to "test" in initial triage.

### 8.1. Timestamp, Addresses, Routes

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Current interface addresses; note global/link-local/temporary/deprecated.
ip -br addr
ip -6 addr show

# IPv6 and IPv4 routing.
ip -6 route show
ip -4 route show

# Check which route/source the kernel picks for specific destinations.
ip -6 route get 2001:db8:20::10
ip -4 route get 192.0.2.20

# Policy-based routing when multiple tables/VRFs exist.
ip -6 rule show
ip -4 rule show
~~~

**Limitation:** `ip route get` uses the shell's namespace/policy context. Apps inside containers, VPN namespaces, or using explicit source binding can take another route. For IPv6, route output shows `src`; if the app binds its own source, record the socket's actual source.

### 8.2. DNS A/AAAA and Resolvers

~~~bash
# If dig is installed; read-only query, bounded retries.
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA

# Check libc resolution (if getent is present).
getent ahosts api.example.test

# If systemd-resolved is available.
resolvectl query api.example.test
~~~

**Critical warning:** `getent ahosts` depends on `getaddrinfo()`/flags and interface configuration; on some systems it omits AAAA even though DNS AAAA exists. `dig` may use a different resolver/config than an app using DoH, container DNS, or a private cache. Never conclude a browser lacks AAAA from a single tool's output.

Record the DNS server queried, TTL, response code, CNAME chain, and returned IPs. If the same name returns different records via split-horizon/geo-DNS, record vantage and timestamp.

### 8.3. IPv4/IPv6 Reachability Is Not DNS

~~~bash
# Only when the endpoint is authorized to reply to Echo; bounded count.
ping -4 -c 2 -W 2 192.0.2.20
ping -6 -c 2 -W 2 2001:db8:20::10

# Neighbor Discovery on local segment (read-only).
ip -6 neigh show

# TCP socket states on current host.
ss -tan
~~~

Ping can be blocked or rate-limited, so **ping timeout does not prove TCP connect fails**. Failing Neighbor Discovery on a link prevents reaching the IPv6 next hop, yet an empty or `STALE` neighbor table entry alone does not prove IPv6 is broken. Always correlate TCP SYN/SYN-ACK and routes.

## 9. Windows: DNS, IPv6 Prefix Policies, and Routes

In PowerShell, use **observation** commands only—do not edit registry/netsh prefix policies or disable IPv6.

### 9.1. Inspecting DNS and Interfaces

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Inspect A and AAAA separately, including response type where available.
Resolve-DnsName -Name "api.example.test" -Type A
Resolve-DnsName -Name "api.example.test" -Type AAAA

# IPv4/IPv6 interfaces and metrics.
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, ConnectionState, InterfaceMetric, NlMtu

# IPv6 addresses: inspect PrefixOrigin, SuffixOrigin, AddressState.
Get-NetIPAddress -AddressFamily IPv6 |
  Select-Object InterfaceAlias, IPAddress, AddressState, PrefixOrigin, SuffixOrigin

# Routes for both families (may have many lines).
Get-NetRoute -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
~~~

Windows `Resolve-DnsName` reflects DNS under current host settings, whereas browsers/apps may hold separate caches or resolvers; do not treat it as proof the browser connected to the printed IP.

### 9.2. Prefix Policy Is Target Selection Config, Not Connection Proof

~~~powershell
# READ-ONLY inspection of Windows IPv6 prefix policies.
netsh interface ipv6 show prefixpolicies

# Check TCP connect for hostname or IP; does not prove TLS.
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed

# Illustrative IPv6 literal address:
Test-NetConnection -ComputerName "2001:db8:20::10" -Port 443 -InformationLevel Detailed
~~~

The prefix policy table influences Windows address sorting order, **not an application's SYN history**. `Test-NetConnection` has its own address-selection behavior; its results do not replace app logs/browser traces. If an app goes through a system proxy, it may not open a direct TCP connection to the locally resolved IP at all.

**Do not run** `netsh interface ipv6 set prefixpolicy`, disable IPv6 adapters, or alter interface metrics merely to test a hypothesis; that changes routing for every other application on the machine.

## 10. macOS: Inspecting Resolvers, Routes, and Interfaces

On macOS, multiple resolvers (VPN, split DNS, scoped resolvers) are common. Commands below are **read-only**:

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Resolver configuration, including scoped/supplemental resolvers if present.
scutil --dns

# Check IPv6 on the active interface (e.g., en0).
ifconfig en0

# Separate DNS queries for A and AAAA if dig is available.
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA

# Look up IPv6/IPv4 routes for illustrative IPs.
route -n get -inet6 2001:db8:20::10
route -n get 192.0.2.20
~~~

**Limitation:** `scutil --dns` may show domain/interface-scoped resolvers; `dig` does not always use the same **scoped resolver** as an app calling system APIs. A Mac with an active VPN may route over `utun` rather than `en0`. Check actual routes and the app connection's source IP.

Do not flush DNS caches or reorder network services on a user's machine to "test order" before saving a baseline; changing state may make the symptom vanish without proving the root cause.

## 11. cURL: Small Active Tests with IPv4, IPv6, and Auto Mode

cURL is helpful for keeping **URL, SNI, and HTTP Host** identical while varying the allowed address family. Yet `curl -4` succeeding and `curl -6` failing proves only **that test from the current host/cURL**; a browser may differ in proxy, TLS backend, DNS, or Happy Eyeballs policy.

### 11.1. Check Version/Build

~~~bash
curl --version

# Normal mode: let cURL pick address family per resolver/policy.
curl --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  --write-out 'family=auto remote_ip=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

Record `remote_ip` of the selected connection. If it is IPv4, **do not automatically assume** cURL tried IPv6 first; add verbose/trace/capture evidence. A request might reuse an existing connection, hit DNS cache, or go via a proxy without emitting a fresh SYN.

### 11.2. Comparing Isolated IPv4 and IPv6 While Preserving Hostname

~~~bash
# IPv4-only on the respective connection path.
curl -4 --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  --write-out 'family=v4 remote_ip=%{remote_ip} http=%{http_code} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.example.test/health'

# IPv6-only on the respective connection path.
curl -6 --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  --write-out 'family=v6 remote_ip=%{remote_ip} http=%{http_code} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

**Never treat `http_code=000` as an HTTP status**; cURL reports 000 when no HTTP response status arrived. Separate `curl exit code`, error text, and timing milestones. `time_namelookup`, `time_connect`, `time_appconnect`, and `time_total` are **cumulative checkpoints from the start of the transfer**, not durations to sum together.

If `curl -6` immediately fails with `Network is unreachable`, that differs from sending an IPv6 SYN and hitting a silent timeout. Check route/source, VPN, and packet traces. If IPv6 TCP connected yet TLS verification fails, the fault lies **after address selection**, not in Happy Eyeballs picking wrong.

### 11.3. Testing One Specific Backend IP with `--resolve`

When a hostname has multiple A/AAAA records, keeping the URL hostname while pinning the target IP in cURL is effective:

~~~bash
# Specific IPv4 backend; hostname/SNI remains api.example.test.
curl --resolve api.example.test:443:192.0.2.20 \
  --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/health'

# Specific IPv6 backend; wrap IPv6 literal in brackets.
curl --resolve 'api.example.test:443:[2001:db8:20::10]' \
  --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

**Warning:** `--resolve` overrides the IP inside cURL for the given `hostname:port` without altering system DNS. It keeps URL/SNI/`:authority` matching the hostname on direct connections. If an HTTP(S) proxy, gateway, or proxy-side DNS policy sits in between, the path semantics change; confirm actual proxy config/env.

**Never use `--insecure`** to skip certificate verification just to "prove IPv6 works"—that alters test conditions and masks real TLS errors.

### 11.4. `curl -v` Helps Observe Attempts, With Limitations

~~~bash
# Safe read-only GET request, brief verbose output.
curl -v --silent --show-error --output /dev/null \
  --connect-timeout 4 --max-time 12 --retry 0 \
  'https://api.example.test/health'
~~~

Some cURL builds print attempt lines like `Trying [IPv6]:443` followed by `Trying IPv4:443`, and the chosen connection. **Missing lines do not prove no attempt occurred** across different versions/builds/proxies/logging. Verbose logs can expose headers/cookies/tokens, so restrict sharing and redact sensitive metadata.

To prove exact stagger delays between attempts, use timestamped cURL traces where supported or **SYN packet captures**. Never guess exact millisecond delays from two un-timestamped verbose lines.

## 12. Packet Capture: Proving Which Family Was Tried and Which Connection Won

When DNS/routing and cURL leave ambiguity, take a **bounded capture** on the client or appropriate network vantage. Record interface, VPN, proxy, UTC timestamp, and NAT/CLAT if present.

### 12.1. `tcpdump` Filtered to Both Specific Addresses

~~~bash
# Run only when authorized. Replace doc IPs/interface with real values.
# Limit to 15 seconds or 180 packets; capture headers/timing.
sudo timeout 15 tcpdump -ni eth0 -c 180 -s 128 -tttt \
  '((host 192.0.2.20 or host 2001:db8:20::10) and tcp port 443) or icmp6'
~~~

From the pcap, ask:

- Was an **IPv6 SYN** sent to an AAAA, and at what exact time?
- Was an **IPv4 SYN** sent to an A, and at what exact time?
- Did SYN-ACK return for each family, with what RTT, and did the TCP handshake finish?
- Did the client send RST/FIN to the losing attempt, or let it time out?
- Which connection proceeded to **TLS application data/HTTP**?
- Were any related ICMPv6 **Destination Unreachable** or **Packet Too Big** messages seen?
- If a proxy is used, did the actual SYN target the **proxy IP** or the service IP?

**Never infer IPv6 failed just because a pcap shows an IPv4 response**: IPv6 may never have been tried due to policy, missing DNS results, local errors, or the client preferring IPv4 first.

### 12.2. Wireshark Filters to Inspect Attempts

~~~text
dns.qry.type == 1
dns.qry.type == 28
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
ipv6.addr == 2001:db8:20::10
ip.addr == 192.0.2.20
icmpv6
tcp.analysis.retransmission
~~~

- DNS type **1** is A; type **28** is AAAA.
- SYN without ACK isolates connect attempts; SYN+ACK isolates replies.
- Filter by the **exact IPv6/IPv4 remote IPs**, not merely DNS hostnames.
- Retransmission analysis is a Wireshark heuristic; factor in capture loss, RTT, offload, and packet ordering.

**If DNS uses DoH/DoT or is already cached**, network pcaps may show no standard A/AAAA queries. Do not treat missing DNS packets as proof the app never resolved the hostname.

### 12.3. A Single-Sided Capture Can Mislead

Client capture shows outbound IPv6 SYN with no SYN-ACK. Possible reasons:

- SYN was dropped at outbound firewall, VPN/ISP/router.
- Server has no IPv6 listener or backend failed.
- SYN-ACK was sent, yet lost or routed differently on the return path.
- Route/Neighbor Discovery failed to progress.
- Capture missed packets due to filters/offload/SPAN drops.
- Server enforces family-specific source IP policy, rate limits, or anti-DDoS.

To distinguish these, collect server/edge logs/captures or time-correlated firewall counters rather than immediately deleting AAAA records or disabling IPv6.

## 13. Distinguishing DNS, Local IPv6, TCP Connect, TLS, and HTTP Faults

A Happy Eyeballs trace helps separate several failure classes:

| Observation | Stage | Investigation Direction |
| --- | --- | --- |
| AAAA query SERVFAIL/timeout, A succeeds | DNS | Resolver, DNSSEC, split DNS, query timeout |
| AAAA exists, yet `connect` immediately reports no route/ENETUNREACH | Local IP/routing | IPv6 source, default route, VPN, namespace |
| Repeated IPv6 SYN with no SYN-ACK | TCP/network | ACL, route, endpoint listener, return path |
| Fast IPv6 SYN-ACK; TLS verify fails | TLS | SNI, certificate chain/SAN, trust store, mTLS |
| IPv6 TCP/TLS OK, HTTP 503 | HTTP/application | LB/upstream health, policy, backend |
| IPv4 selected after slow IPv6 | Connection scheduling | Client Happy Eyeballs and why IPv6 itself is slow |
| Fast HTTP in browser, `curl -6` fails | Dual-stack masked failure | Browser likely fell back; inspect exact backend/proxy/OS |
| Both IPv4 and IPv6 TCP connected, slow response body | Transport/application | PMTU, TCP loss, proxy, HTTP/2 flow control |

### 13.1. Happy Eyeballs Does Not Guarantee Retries After TLS Failure

If both candidates have open TCP listeners, an app may adopt the first connection to complete TCP. Then the TLS certificate fails. Do not assume the client automatically retries all remaining addresses to "heal" a bad certificate. Retry behavior on TLS/HTTP errors depends on app, library, and policy. **An IPv6 listener with a wrong cert can break requests even when the IPv4 backend is valid**, even with TCP-level Happy Eyeballs active.

### 13.2. Happy Eyeballs Does Not Equal Optimal Load Balancing

Clients normally choose whichever connection completes quickly, **without evaluating** which backend has lower CPU, fewer HTTP 500s, or healthier gRPC responses. DNS load balancing, CDN health checks, and app retries are separate layers.

If AAAA points to a broken HTTP backend whose TCP accept is fast, Happy Eyeballs may pick IPv6 and deliver HTTP 503 to the app. Fix the **IPv6 endpoint/backend health**, not just connection-scheduling delays.

### 13.3. Happy Eyeballs Does Not Guarantee Identical Security Semantics

When comparing IPv4/IPv6, preserve **URL hostname, SNI, certificate verification, Authorization, HTTP method, and proxy policy**. Using an IP literal as the URL alters TLS hostname verification; the test is no longer an apples-to-apples comparison.

Never "fix" an IPv6 TLS certificate failure by disabling certificate checks or forcing cleartext HTTP in production. That weakens security rather than fixing address selection.

## 14. DNS64/NAT64, 464XLAT, and IPv6-Only Networks: Never Call Every IPv4 Connection Dual-Stack

On an **IPv6-only** network, clients can reach IPv4-only services via **DNS64/NAT64** or translation mechanisms like **464XLAT** depending on platform. These setups must be analyzed separately from hosts with real IPv4 and IPv6 routes.

### 14.1. DNS64 Can Produce Synthetic AAAAs

~~~text
IPv4-only service with A only:
  v4only.example.test -> 192.0.2.20

DNS64 resolver in NAT64 network (illustrative Pref64::/96):
  returns synthesized AAAA combining NAT64 prefix + IPv4

IPv6-only client:
  sends IPv6 packets to synthesized AAAA
NAT64 gateway:
  forwards as IPv4 to server per policy
~~~

The actual NAT64 prefix **is not a single universal constant**; check network config/discovery mechanisms. A synthesized AAAA has **no real AAAA record in authoritative DNS**, so comparing against public `dig AAAA` from another network easily misleads.

### 14.2. 464XLAT and IPv4-Only Applications

Some devices/networks run CLAT on the client side, allowing IPv4-only apps to traverse an IPv6-only access network toward NAT64/PLAT. Packet captures on the application interface vs. the cellular/Wi-Fi underlay will show **two different address families**.

**Do not conclude "Happy Eyeballs chose the IPv4 Internet"** merely because the app sends IPv4 into CLAT; external transport may still be IPv6-only. Identify CLAT/NAT64, source/destination at each hook, and proxies.

### 14.3. NAT64 Does Not Replace Testing Both Families of a Service

If a service actually publishes both A and AAAA, clients may connect natively over IPv6 to AAAA instead of using NAT64 to A. A broken real IPv6 endpoint and a broken NAT64 path are two distinct faults. Record the attempted target address and whether the AAAA is real or synthesized per the exact resolver.

## 15. VPNs, Proxies, CDNs, and Connection Pooling Can Mask Results

### 15.1. VPN Split Tunnel and Family Asymmetry

A VPN may:

- Route IPv4 through the VPN while sending IPv6 directly over Wi-Fi/LAN.
- Route IPv6 through the tunnel while DNS resolvers remain outside the VPN.
- Advertise only IPv4 routes; a local global IPv6 source still exists yet gets blocked by firewall/VPN policy.
- Change DNS suffixes/split-horizon and return different A/AAAA records than outside.
- Impose a different tunnel MTU/PMTU where IPv6 TCP connects fine yet large data hangs.

**Do not blame "OS prefers IPv6" as the root cause** before checking routes, sources, and tunnel traffic. Happy Eyeballs merely exposes or hides family asymmetry; it does not set VPN routing policy.

### 15.2. HTTP Proxies and CONNECT

When a client configures an HTTP(S) proxy:

~~~text
Client browser -> Proxy P (TCP/TLS)
Proxy P -> api.example.test (resolve/connect)
~~~

The client's TCP remote address is **Proxy P**, not the site's AAAA/A endpoint. Happy Eyeballs or DNS for the **upstream connection** is controlled by the proxy. Running `curl -4/-6` with an uninspected proxy environment does not force **proxy→origin** to use that family.

Before comparing, record `HTTPS_PROXY`/`HTTP_PROXY`/`NO_PROXY` where appropriate while safeguarding credentials; check app/system proxy policy. Never bypass corporate proxies during testing unless policy permits.

### 15.3. HTTP/2 Pooling and Connection Coalescing

Browsers reuse existing HTTP/2 connections across requests and may apply connection coalescing when origin/certificate/policy permits. A fast page load **does not imply a new DNS query or SYN occurred**. To analyze Happy Eyeballs, observe an **actual connection establishment**, avoiding taking socket-reuse timelines to infer fallback delays.

Do not flush all browser caches/cookies or disrupt user sessions just to trigger a SYN; prefer approved client debug/netlogs, a clean lab profile, or standalone cURL tests.

### 15.4. QUIC/HTTP/3 Uses UDP—Do Not Apply TCP SYN Timelines Mechanically

Happy Eyeballs in RFC 8305 focuses on connection attempts, especially TCP; **QUIC/HTTP/3 over UDP** uses client/library-specific probing, address-family selection, and protocol racing. There is no TCP SYN in QUIC/UDP.

If a browser prefers HTTP/3 to an endpoint, comparing it against TCP-only HTTP/2 cURL can diverge due to **blocked UDP/443, QUIC path/PMTU, 0-RTT/caching, or protocol negotiation**, not simply IPv6 selection.

## 16. Low-Impact Test Matrix to Isolate Faults

| Test | Checks | Does NOT Prove |
| --- | --- | --- |
| `dig A`, `dig AAAA` | DNS answers from active resolver/method | That the browser connected to a specific IP |
| `ip -6 route get IPv6` | Local route/source selected in context | That IPv6 TCP to the endpoint works |
| `ping -6 -c 2` | Small ICMPv6 Echo reachability | That HTTP/TLS or a TCP listener is alive |
| `curl -4 URL` | cURL forced IPv4 in matching path/scope | That all apps use IPv4 like cURL |
| `curl -6 URL` | cURL forced IPv6 in matching path/scope | That other AAAAs on that hostname are healthy |
| `curl --resolve host:port:IP URL` | One IP endpoint with fixed URL hostname | That other CDN/backends in that family are healthy |
| Normal cURL + `remote_ip` | Family/IP of the connection cURL used | That the other family was attempted |
| Client SYN capture | Real attempts to IP:port and timing | Whether the backend saw SYN or why it dropped |
| Server SYN capture | Whether the endpoint saw that attempt | Whether the client received SYN-ACK in time |
| HTTP/TLS logs | Post-TCP-connect results | Happy Eyeballs selection logic directly |

### 16.1. Recommended Sequence for a Real Incident

1. **Record original symptoms:** app name, verbatim error, UTC timestamp, latency/timeout, blast radius, and network type.
2. **Record real endpoints:** hostname, A/AAAA returned by active resolver, TTL/cache, source/remote IP of the request.
3. **Check local readiness:** IPv4/IPv6 addresses, default/specific routes, source selection, VPN/proxy.
4. **Compare per-family connectivity:** `curl -4/-6` with identical URL/credentials if authorized; keep TLS verification on.
5. **Observe actual attempts:** client logs or bounded SYN captures to see when IPv6/IPv4 were tried.
6. **Separate DNS/connect/TLS/HTTP timings:** do not blame Happy Eyeballs for TTFB or TLS errors once connect finished.
7. **Verify endpoint and return path:** routes/ACLs/server listeners on the specific IPv6/IPv4 target before guessing "bad AAAA."
8. **Propose changes only with evidence**, including canary/rollback and verification across both families.

## 17. Ten Practical Scenarios

### Scenario A — AAAA Exists, IPv6 SYN Times Out, IPv4 Finishes Fast

**Illustrative facts:**

~~~text
DNS AAAA: 2001:db8:20::10
DNS A:    192.0.2.20

T+10ms   IPv6 SYN to 2001:db8:20::10
T+260ms  IPv4 SYN to 192.0.2.20
T+290ms  IPv4 SYN-ACK
T+310ms  TLS begins on IPv4
T+450ms  HTTP 200 from IPv4
IPv6 SYN retransmitted; no SYN-ACK seen at client.
~~~

**Interpretation:** Consistent with the client trying IPv6 first and picking IPv4 after IPv6 failed to complete. This demonstrates how Happy Eyeballs can **hide an IPv6 failure from users**. **Insufficient to claim a firewall dropped IPv6**; inspect server/edge logs, routes, Neighbor Discovery, return paths, or two-sided captures.

### Scenario B — Sequential API Waits for IPv6 Before Trying IPv4

A custom app calls `getaddrinfo()`, picks the first AAAA, calls `connect()`, and waits out a 12-second timeout before trying A. A browser on the same machine opens the website in a few hundred ms.

**Explanation:** Evidence suggests the custom app **lacks effective connection racing** or uses sequential logic, whereas the browser likely uses Happy Eyeballs. Do not conclude the browser's IPv6 route is healthy just because it is fast; fix the app with a racing/timeout-capable connector while also investigating the broken IPv6 path.

### Scenario C — IPv6 TCP Connects, HTTPS Certificate Fails

`curl -6` connects to AAAA, TCP handshake succeeds, TLS verify reports hostname mismatch. `curl -4` completes TCP/TLS to A and returns HTTP 200.

**Explanation:** This is a **TLS/certificate or vhost difference on the IPv6 endpoint**, not an IPv6 TCP blackhole. Happy Eyeballs does not mean clients will automatically fall back once IPv6 TCP wins and TLS fails. Inspect SNI, SAN, certificate chain, endpoint config, and CDN edge; never use `--insecure` as a fix.

### Scenario D — AAAA Present, Host Has Only IPv6 Link-Local

Linux host `ip -6 addr` shows `fe80::...` with no usable global IPv6 route, and `ip -6 route get 2001:db8:20::10` reports unreachable. IPv4 default route works.

**Explanation:** Having IPv6 link-local **does not mean** having IPv6 Internet. Clients may skip AAAA, fail early with no route, or try IPv4 per policy. Check RA, default route, global addresses, and interface/VPN settings as authorized rather than disabling IPv6.

### Scenario E — AAAA DNS Query Slow, A Answer Fast

Resolver A query completes in 20 ms while AAAA query takes 2 seconds due to DNSSEC/upstream issues; one library waits for both before connecting, while another handles A promptly per its strategy.

**Explanation:** The delay is in **DNS resolution/wait policy**, not IPv6 TCP timeout. Inspect DNS query/answer timings, caches, and first SYN timestamps; check resolvers/DNS sources before tweaking Happy Eyeballs connect delays.

### Scenario F — Only One AAAA Backend Fails

Hostname has AAAA `2001:db8:20::10` and `2001:db8:20::11`; the first fails TCP while the second and IPv4 A are healthy. Browsers sometimes land on IPv4 and sometimes IPv6 depending on cache/attempt order.

**Explanation:** No basis to declare all IPv6 for the service broken. Measure **each AAAA**, check load-balancer health logs and DNS rotation, and troubleshoot `::10` specifically before changing global policies.

### Scenario G — VPN Sends IPv6 Direct While Tunneling IPv4

With VPN active, IPv4 goes through corporate egress and succeeds; IPv6 default route still exits the local ISP, getting restricted by destination source firewalls. Turning VPN off alters the symptom.

**Explanation:** Likely **family-dependent routing/source selection**. Happy Eyeballs may pick IPv4 over VPN because IPv6 fails, yet root cause requires checking VPN split-tunnel policies, source IPs, and return routes. Do not alter prefix precedence to hide asymmetric egress.

### Scenario H — Browser Fast, Plain cURL Slow

Browser reuses an open IPv4 HTTP/2 connection; cURL opens a fresh connection, tries IPv6 SYN, then IPv4. Users ask why both hit the same URL with different timings.

**Explanation:** **Connection reuse and client implementation** differentiate the tests. Compare remote IPs, socket reuse, DNS resolvers/proxies, and actual SYN attempts; never use a browser page-load time to measure Happy Eyeballs unless a fresh connect occurs.

### Scenario I — IPv6-Only Mobile Uses DNS64/NAT64

A mobile network has IPv6 only; an IPv4-only server has A and no authoritative AAAA. DNS64 synthesizes an AAAA; the mobile device connects over IPv6 to NAT64 and reaches the server.

**Explanation:** This is **not** a native IPv4-vs-IPv6 dual-stack race; the IPv4 server is reached via NAT64. Inspect DNS64 prefix, NAT64 gateway, CLAT if present, and real addresses at each hop. Never mistake a synthesized AAAA for a hijacked DNS record.

### Scenario J — IPv6 TCP Fast, HTTP 503 While IPv4 Returns HTTP 200

IPv6 SYN-ACK arrives faster than IPv4; client picks IPv6, TLS succeeds, yet the IPv6 backend returns HTTP 503. IPv4 endpoint returns HTTP 200.

**Explanation:** Happy Eyeballs picked a working TCP connection; HTTP 503 is an **application/backend health error on the IPv6 endpoint**, not a scheduling failure. Investigate IPv6 load balancer routes/upstreams/policies rather than increasing Connection Attempt Delay by guesswork.

## 18. Common Reasoning Fallacies

### 18.1. "DNS Returned AAAA First, So the Client Definitely Uses IPv6"

False. DNS answer order, API sorting, source policy, and connection attempt scheduling are separate steps. Check actual remote IP and SYN timelines.

### 18.2. "Having Link-Local IPv6 Means Having IPv6 Internet"

False. Link-local operates only within the local link and does not prove a global IPv6 route/source. Check addresses and `ip -6 route get` in the exact network namespace.

### 18.3. "Client Trying IPv4 Means IPv6 Is Broken"

Not necessarily. The client may stagger attempts normally under Happy Eyeballs and pick IPv4 on a faster SYN-ACK, or local policy/routing lacked an IPv6 candidate. Check IPv6 attempt outcomes and logs.

### 18.4. "Browser Opens Fast, Proving IPv6 Has No Errors"

False. The browser may fall back to IPv4, reuse a connection, or go through a proxy. Measure the IPv6 path independently.

### 18.5. "Just Raise IPv4 Precedence to Fix It"

Altering prefix policies hides IPv6 outages, shifts paths for other apps, and degrades IPv6 usage. Investigate the AAAA endpoint, routing, firewall, PMTU, DNS resolver, and client-specific behavior first.

### 18.6. "Happy Eyeballs Automatically Fixes Bad TLS Certificates"

False. It is primarily a connection-establishment strategy. If IPv6 TCP connects yet the TLS certificate is wrong, fallback after TLS errors depends on app logic and cannot be assumed.

### 18.7. "`curl -6` Timeout Proves DNS AAAA Is Wrong"

Not necessarily. AAAA may be completely accurate while source routes, firewalls, upstream listeners, PMTU, or proxy paths break connect. Correlate DNS answers with routes and SYN/ACK.

### 18.8. "Seeing Two SYNs Means the Client Created Two Active Sessions"

False. Happy Eyeballs overlaps attempts where only one wins. The losing attempt may never finish TCP; never equate a TCP SYN with an active application session.

### 18.9. "Wireshark Shows No DNS AAAA, So There Is No AAAA"

False if DNS was cached or the app used DoH/DoT. Check resolver/app logs; capture filter/scope could also be wrong.

### 18.10. "Two Machines on the Same Wi-Fi Have Identical Address Selection"

Not guaranteed. OS prefix policy, VPNs, IPv6 source/privacy state, resolvers, caches, proxies, app builds, and routes can differ.

### 18.11. "IPv6 Ping Passes, So IPv6 HTTPS Is Healthy"

False. ICMP Echo does not test TCP ports, TLS certificates, SNI, or HTTP backends. Conversely, ICMP Echo may be blocked while TCP/443 works.

### 18.12. "RFC 8305 Mandates a 250 ms Delay on Every Client"

False. It is a recommended/design value, not a universal constant. Implementations adapt it, and connection pooling skips new attempts altogether.

## 19. Address Selection and Happy Eyeballs Investigation Log Template

~~~text
Incident ID / investigator:
UTC time and failure window; log timezones:
User/client OS/version, app/browser/runtime and version:
Hostname, URL/RPC, port, protocol TCP/QUIC:
Proxy/VPN/DNS-over-HTTPS / DoT / split DNS present?:
App's actual resolver, DNS server (if known):
A answers + TTL + RCODE + timestamp:
AAAA answers + TTL + RCODE + timestamp:
CNAME/DNS64 synthesized AAAA if relevant:
Address list returned to API (if traced):
RFC6724 prefix policy/route/source selection:
IPv4 local/source, route, interface:
IPv6 local/source, preferred/deprecated/tentative, route:
Client Happy Eyeballs implementation/version/config if known:
DNS query start/end; first IPv6 SYN time:
First IPv4 SYN time; SYN-ACK per family:
TCP connect error/timeout per IP:port:
Remote IP:port of selected connection:
Aborted/closed attempts; was connection reused?:
TLS SNI/certificate verify/ALPN, HTTP status and outcome:
gRPC status/deadline if RPC:
TCP retransmissions, ICMPv6 errors/PTB, firewall counters:
Proxy->upstream address selection if proxied:
Capture interface/namespace/filter/dropped packets:
Observations E1/E2/E3, sources, and timestamps:
Hypotheses H1/H2 and falsifiable tests:
Safe read-only tests, bounded duration:
Old config/policy if proposing changes, rollback:
Conclusion scoped to exact endpoint/flow/client:
~~~

**Sample evidence-backed conclusion:**

> Between 02:10–02:12 UTC, client C resolved `api.example.test` to AAAA `2001:db8:20::10` and A `192.0.2.20`. Captures on C show IPv6 SYN to AAAA at T+10 ms, IPv4 SYN to A at T+260 ms, and IPv4 SYN-ACK at T+290 ms. cURL reported `remote_ip=192.0.2.20` and HTTP 200. Evidence matches the client trying both families on a staggered schedule and selecting IPv4; **not yet determined** why IPv6 SYN got no SYN-ACK at C. Next step is inspecting server/firewall IPv6 ingress and return path without altering DNS or prefix policies prematurely.

This conclusion covers **one client, two IPs, and one window**; do not extrapolate it to "company-wide IPv6 is broken."

## 20. Self-Assessment Exercises with Answers

### Exercise 1 — Does Having AAAA First Force IPv6 to Win?

A DNS tool prints AAAA then A. The client emits IPv6 SYN at T10, IPv4 SYN at T260, and receives IPv4 SYN-ACK at T290. Which connection is used if the app picks the first attempt to complete?

**Answer:** IPv4 can be chosen. DNS order does not force either family to win; verify the real remote IP and active connection.

### Exercise 2 — DNS Order, API Order, and SYN Order

Name three distinct lists/sequences when a client makes a dual-stack connection.

**Answer:** **DNS answers**, **ordered address candidates after API/source/destination policy**, and **actual connection attempts on the wire**. They need not share the same order.

### Exercise 3 — Why Is the Browser Fast While a Custom Client Is Slow?

Browser is fast via IPv4 fallback, while a custom client tries only AAAA and waits a 12-second TCP timeout before trying A.

**Answer:** The custom app likely lacks Happy Eyeballs or proper connection racing/delays, whereas the browser uses Happy Eyeballs. Still investigate why the IPv6 attempt fails to complete.

### Exercise 4 — Is IPv6 Link-Local Enough for Internet Access?

A host has `fe80::...` without a global IPv6 default route; the hostname has AAAA. Can we conclude the host is IPv6-ready?

**Answer:** No. Link-local does not prove a usable IPv6 Internet route/source. Check global/ULA scope, RA/default route, interface/VPN, and local errors.

### Exercise 5 — Does RFC 6724 Have Only One Rule "Always Prefer IPv6"?

**Answer:** No. It evaluates source/destination scope, matching labels, precedence, route/source suitability, and policy tables; OSes/runtimes can customize it. Happy Eyeballs also applies separate scheduling afterward.

### Exercise 6 — IPv6 TCP Succeeds, TLS Fails

IPv6 TCP SYN-ACK returns quickly, client picks IPv6, and certificate SAN does not match hostname; IPv4 HTTPS works. Will Happy Eyeballs definitely fall back to IPv4 on TLS failure?

**Answer:** No. Happy Eyeballs primarily governs connection establishment; retries after TLS failure depend on the application. Fix the IPv6 certificate/vhost or TLS policy instead of disabling verification.

### Exercise 7 — `getent ahosts` Omits AAAA While `dig AAAA` Shows It

Can we conclude the machine has a broken DNS cache?

**Answer:** Not yet. `getent ahosts` depends on libc/`AI_ADDRCONFIG`/config and source address availability; `dig` is an independent DNS query. Compare resolvers, flags, interfaces, caches, and apps.

### Exercise 8 — What Is Stronger Evidence of Happy Eyeballs Fallback?

Pick the stronger observation: (a) DNS has A/AAAA, (b) client capture shows IPv6 SYN first, IPv4 SYN later, and the IPv4 connection gets used.

**Answer:** (b) is stronger evidence of client attempt scheduling/fallback. Even that alone does not yet prove why IPv6 failed.

### Exercise 9 — Is 250 ms Mandatory?

A trace shows IPv4 SYN 180 ms after IPv6 SYN. Can we conclude the client does not use Happy Eyeballs because it isn't 250 ms?

**Answer:** No. Delays depend on implementation, network, and policy; 250 ms is a reference/recommended value, not a rigid constant.

### Exercise 10 — Why Does `curl -6` Fail While `curl` Auto Returns HTTP 200?

**Answer:** Normal `curl` can attempt/select IPv4, whereas `-6` forces the IPv6 path. Read the specific IPv6 error (no route, TCP timeout, TLS, HTTP), remote IP, and proxy settings.

### Exercise 11 — Is DNS64/NAT64 Standard Dual-Stack A/AAAA?

An IPv6-only network creates a synthesized AAAA for an IPv4-only server via DNS64/NAT64. Which family does the client actually use on the access network?

**Answer:** The client uses **IPv6** toward the NAT64 prefix, even though the final target is an IPv4 server. Do not call this a native IPv4-vs-IPv6 Internet dual-stack race.

### Exercise 12 — Host Routes IPv4 and IPv6 Over Different Paths

A VPN tunnels IPv4 only; IPv6 goes out the local ISP. IPv6 HTTPS times out, IPv4 HTTPS succeeds. Where to check?

**Answer:** Source address/route, VPN split tunnel, egress policy, IPv6 firewall, and return path. Do not alter prefix policy or disable IPv6 before identifying the failing hop.

### Exercise 13 — Why Does SYN Success Not Prove Healthy HTTP?

IPv6 TCP/TLS finishes quickly yet the backend returns HTTP 503, while the IPv4 backend returns HTTP 200.

**Answer:** Happy Eyeballs selects a connection, without checking application health; investigate the IPv6 backend/LB/proxy route and HTTP logs.

### Exercise 14 — What Measurement Error Does Connection Reuse Cause?

The browser already held an IPv4 HTTP/2 connection before you started capturing a pcap and opened another tab. No new SYN appears. Can you measure Happy Eyeballs scheduling for the new tab?

**Answer:** Not yet. The tab may reuse the existing connection without triggering a new address race. Observe an actual new connection establishment with appropriate logging/lab setup.

## 21. Pre-Policy-Change Diagnostic Checklist

- [ ] Recorded **app, OS/runtime/version, hostname, URL/RPC, UTC time, verbatim error**.
- [ ] Separated A and AAAA, DNS RCODE, TTL/cache, split DNS, DoH/DoT, and DNS64 if present.
- [ ] Did not treat DNS tool output order as `getaddrinfo()` order or SYN order.
- [ ] Recorded **actual remote IP used** and source address of each attempt.
- [ ] Checked IPv6 link-local/global/ULA/temporary/deprecated state and matching routes.
- [ ] Inspected OS prefix/address selection policies without assuming IPv6 always wins priority.
- [ ] Distinguished **RFC 6724 address selection** from **Happy Eyeballs connection racing**.
- [ ] Identified whether the app uses Happy Eyeballs or sequential tries; did not assume browser and CLI behave alike.
- [ ] Did not treat 250 ms as a mandatory delay across every implementation.
- [ ] Measured DNS timings, IPv6/IPv4 SYN, SYN-ACK, connect errors, TLS, and HTTP separately.
- [ ] Compared `curl -4` and `curl -6` with **identical URL/SNI/TLS verification** when permitted.
- [ ] With multiple A/AAAA records, isolated the exact failing endpoint IP rather than lumping the whole family.
- [ ] With proxy/CDN/VPN, confirmed **who actually resolves/connects** and which connections are reused.
- [ ] For IPv6-only, accounted for DNS64/NAT64/464XLAT before concluding dual-stack behavior.
- [ ] When IPv6 TCP succeeded yet TLS/HTTP failed, avoided blaming RFC 6724/Happy Eyeballs.
- [ ] When pcap lacked DNS packets, checked cache/DoH/DoT/filters before claiming no query occurred.
- [ ] When IPv6 SYN got no reply, checked route, firewall, listener, return path, and capture quality.
- [ ] Did not delete AAAA, disable IPv6, alter prefix precedence, disable TLS verification, or edit production DNS on guesswork.
- [ ] If infra/app policy edits are needed, secured owner, baseline, canary, dual-family metrics, and rollback.
- [ ] Conclusion states **which addresses were returned, tried, won, where delay/error occurred, and what remains unproven**.

**Lesson conclusion:** Analyzing **client-side address selection order and Happy Eyeballs** requires separating **DNS A/AAAA**, **RFC 6724 source/destination address selection**, **actual routing/source**, **the application's connection attempt schedule**, and **TCP/TLS/HTTP outcomes**. Happy Eyeballs helps clients cut latency when one IP family is slow, yet it can mask IPv6 incidents from users and never fixes DNS, TLS, or backend faults. By correlating chosen IPs, IPv6/IPv4 SYN timelines, per-family cURL, route/conntrack/proxy logs, and bounded packet captures, you can deliver evidence-backed conclusions without disabling IPv6 or changing policies by guesswork.
