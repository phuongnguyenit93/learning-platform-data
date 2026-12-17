# Verifying AAAA Records Against Actual Routing Reachability

An operator runs `dig AAAA api.example.com` and gets a valid IPv6 address. The DNS dashboard confirms the record is published; yet users still hit timeouts when calling the service. Concluding "IPv6 DNS is right, so the IPv6 network must work" is **unfounded**. DNS only returns a target address for a query and resolver context. Actual connectivity still requires a **usable source IPv6 address, forward path, return path, Neighbor Discovery (ND), Router Advertisement (RA)/default route, firewall policy, service listener, and TLS/HTTP**.

The opposite also happens: a browser loads a page normally because it **switches to IPv4** in a dual-stack environment, while the IPv6 path is completely broken. `curl` or an app pinned to IPv6 fails, whereas the browser still returns a 200 page. To make sense of the results, we must identify **which address was actually used**, when fallback occurred, and which layer failed.

This lesson belongs to the **IPv6 and Dual-Stack** chapter of the **NETWORK_TROUBLESHOOTING** module. The methodology is ordered troubleshooting from symptoms and impact scope through DNS, IP/routing, TCP, and TLS up to HTTP/gRPC—measuring at the right vantage points and reading logs/packets to isolate root causes rather than guessing configuration changes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain that **AAAA is a DNS record mapping a name to an IPv6 address**, not proof of end-to-end IPv6 connectivity.
2. Distinguish responses from **authoritative DNS, recursive resolvers, caches/DoH, and split-horizon DNS** from the address the application actually uses.
3. Inspect source IPv6 addresses, scopes, address states, default routes, policy routing, and IPv6 source-address selection.
4. Understand the roles of **Router Advertisement (RA), Neighbor Discovery (ND), ICMPv6, and PMTUD** and their common failure symptoms.
5. Use `dig`/`nslookup`, `getent`/`resolvectl`, `ip -6`, `ping -6`, `tracepath`/`traceroute`, `curl -4/-6`, PowerShell, and packet captures in a controlled manner.
6. Distinguish **broken IPv6 masked by successful IPv4 fallback** from DNS, TLS, HTTP, proxy, CDN, or backend faults; understand the limits of the Happy Eyeballs algorithm.
7. Recognize **DNS64/NAT64/464XLAT** architectures and the rule against assuming every AAAA address is a native IPv6 endpoint.
8. Construct timelines by destination and source address, compare forward/return paths, write evidence-based conclusions, and design safe changes and rollbacks.

Hostnames `api.example.com`, `www.example.com`, `v6.example.com` and prefixes `2001:db8::/32`, `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` are **illustrative data** and do not represent real endpoints. `fe80::/10` is link-local, `fc00::/7` is unique local (ULA), and `::1` is loopback; never treat them as global Internet service addresses. Test only authorized systems.

## 2. What Does an AAAA Record Prove — and What Does It Not Prove?

### 2.1. Comparing A with AAAA

| Record | Content | What Can Be Asserted | What Cannot Be Asserted |
| --- | --- | --- | --- |
| `A` | Name → IPv4 address | Resolver provides one or more IPv4s for the name | That IPv4 routing/port/backend definitely works |
| `AAAA` | Name → IPv6 address | Resolver provides one or more IPv6s for the name | That the client has a usable IPv6 path, the server listens on IPv6, or TLS/HTTP works |
| `CNAME` | Alias to another canonical name | An alias exists in the resolution chain | That the CNAME target has a usable AAAA or actual traffic passes through that endpoint |
| `HTTPS`/`SVCB` (if supported by app) | Service metadata such as endpoint/protocol hints | Client may use hints for service discovery | Hints/addresses do not guarantee routing; verify what the client actually selects |

Example:

~~~text
api.example.com. 300 IN A     192.0.2.30
api.example.com. 300 IN AAAA  2001:db8:10::30
~~~

DNS does not send ICMP Echo Requests, TCP SYNs, TLS ClientHellos, or HTTP requests to those two addresses. A published record proves only that the **DNS control plane holds that data**, without verifying the dataplane.

### 2.2. Four Separate Conditions

~~~mermaid
flowchart LR
    D["DNS: which AAAA did the client receive?"] --> S["Source: is there a usable IPv6 address?"]
    S --> R["Routing: forward and return paths to target IPv6?"]
    R --> T["Transport: TCP/UDP, firewall, ND/PMTU"]
    T --> A["TLS + HTTP/gRPC + application"]
~~~

A failure can surface at an earlier step without ever reaching later ones:

- Has AAAA, yet host has only `fe80::` and no IPv6 Internet route: **source/routing**.
- Has global IPv6 and default route, yet routers fail to forward to destination: **route/ISP/transit**.
- Full routing exists, yet security group allows only IPv4: **policy**.
- IPv6 TCP/443 succeeds, yet certificate does not match hostname: **TLS**.
- TLS succeeds, yet IPv6 virtual host backend returns 404: **HTTP routing**.

When reporting incidents, distinguish "AAAA is present" from "end-to-end IPv6 is verified."

## 3. Distinguishing DNS Publish, DNS Resolution, and Actual Endpoint

### 3.1. Inspect Each DNS Layer

~~~bash
# Query from the default resolver configured for dig.
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME

# Concise answers; initial check only, not a replacement for full diagnostics.
dig +short api.example.com AAAA

# Inspect TTL, flags, response code, authority/answer with full details.
dig api.example.com AAAA +noall +answer +comments
~~~

Read carefully: `NOERROR` can accompany an **empty answer** (NODATA), distinct from `NXDOMAIN` (name does not exist). `SERVFAIL` may involve resolver, DNSSEC validation, or upstream failures; do not reflexively blame IPv6 routing. `dig +short` omits TTL, response code, and needed details, making it insufficient for an incident report.

### 3.2. Different Resolvers Can Return Different Addresses

In environments with split-horizon DNS, geo-routing/CDN, round-robin DNS, or resolver policies:

~~~text
Client A / internal DNS: api.example.com -> 2001:db8:10::30
Client B / public DNS:   api.example.com -> 2001:db8:20::30
Client C / stale cache:  api.example.com -> 2001:db8:10::20
~~~

One `dig` on an admin laptop does not prove a container, browser, mobile client, or application saw the same AAAA. Record **client vantage, resolver server, UTC timestamp, TTL, and response**. Browsers may use DNS-over-HTTPS (DoH) or separate caches; runtimes may use `getaddrinfo()`/system resolver; apps may even cache addresses longer than TTL due to pool/cache policies.

### 3.3. Inspect the CNAME Chain

Example:

~~~text
api.example.com CNAME edge.example.net
edge.example.net AAAA 2001:db8:10::30
~~~

Check both the alias and the canonical name when applicable. If a CDN sits in front of the backend, AAAA points only to the **edge IPv6**; do not infer the origin backend natively supports IPv6. An edge can legitimately accept IPv6 client-facing traffic and call an **IPv4-only** origin.

### 3.4. Authoritative, Recursive, and Cache Have Different Roles

Distinguish:

1. **Authoritative DNS**: manages the zone's records.
2. **Recursive resolver**: queries and caches per TTL/validation policy.
3. **Stub resolver/application**: receives answers via APIs and selects addresses.
4. **Connection layer**: connects to the real IP, potentially via a proxy.

If authoritative AAAA was updated yet a client still uses the old IP, that may be **cache/stale resolution**, not packet routing to the new IP. Conversely, if a resolver returns the right new AAAA yet the client lacks an IPv6 route, it will still fail despite flawless DNS.

### 3.5. Negative Answers and DNS64 Can Change Semantics

On a DNS64 network, the resolver can synthesize an AAAA record from an A record for IPv6-only apps using the network's NAT64 prefix. Thus seeing an AAAA from a resolver **does not prove the authoritative zone published a native AAAA**. Check whether DNS64/NAT64 is configured on that network and inspect the real resolver; do not fabricate claims of synthesis from an incomplete `dig`.

## 4. Source IPv6 Address: Having a Destination AAAA Still Needs a Usable Source

### 4.1. Relevant Address Classifications

| Type | Example | Purpose / Limits |
| --- | --- | --- |
| **Loopback** | `::1/128` | Same host only, never routed onto the network |
| **Unspecified** | `::/128` | Not used as a normal service destination address |
| **Link-local** | `fe80::/10` | Single-link scope, needs scope/interface; typically ND/RA |
| **Unique local (ULA)** | `fc00::/7` | Internal network by architecture; not expected to route on public Internet |
| **Global unicast** | Commonly in `2000::/3`; e.g., `2001:db8:10::2` | Routable per configuration/advertisements; does not guarantee Internet reachability |
| **Temporary/privacy address** | Global/ULA created for outbound traffic per OS policy | May be preferred as source for new connections and rotates over time |
| **Deprecated/tentative** | State on a configured address | May be skipped or not yet usable; check state/lifetime |

`2001:db8::/32` is reserved for documentation and **is not routed on the real Internet**; commands using it demonstrate syntax only and must not be used to claim an ISP fault.

### 4.2. Reading Addresses on Linux

~~~bash
# Replace eth0 with the actual interface on the client/namespace.
ip -6 address show
ip -6 address show dev eth0

# Show only global-scope addresses on the selected interface.
ip -6 -o addr show dev eth0 scope global
~~~

Check **scope**, `tentative`/`dadfailed`/`deprecated` state, `valid_lft`, and `preferred_lft` where shown. Having only `fe80::` on an interface is insufficient to reach the global IPv6 Internet. Having a global IPv6 with the wrong prefix, duplicate address, or missing route also prevents connectivity.

### 4.3. SLAAC, Router Advertisement, and DHCPv6

On an IPv6 LAN, routers send **Router Advertisements (RA)** for default routers and prefix/flag info; clients can use **SLAAC** to derive addresses from Prefix Information Options. DHCPv6 can supply addresses/config per model, but **DHCPv6 is not the standard mechanism for provisioning a default gateway like DHCPv4**; default routers normally arrive via RAs.

Common errors:

- Client receives a prefix and destination AAAA, yet **receives no RA with a default router**.
- RAs are blocked by overly broad RA Guard policies/switches, or the router is not sending RAs.
- Prefix lifetime expires or addresses become deprecated/tentative.
- Multiple routers advertise inconsistent RAs, and one default router loses its upstream route.
- Client inside a container/VM uses a separate namespace and routing table differing from the admin host.
- Network relies on DHCPv6 without providing a suitable default route.

Do not "quick-fix" by disabling RA Guard VLAN-wide: it protects against rogue RAs; identify the legitimate port/router and specific policy.

## 5. IPv6 Routing Must Be Checked in Both Forward and Return Directions

### 5.1. Default Route and Destination Route

~~~bash
ip -6 route show
ip -6 route show default

# Inspect kernel route choice; substitute verified real source/destination.
ip -6 route get 2001:db8:10::30

# When forcing source is needed in an authorized environment.
ip -6 route get 2001:db8:10::30 from 2001:db8:100::4
~~~

`ip -6 route get` reports the **routing lookup prediction in the invoking host/namespace**, showing `via`, `dev`, and `src`; it sends no packets to confirm the next router or the Internet has a path. A line like `default via fe80::1 dev eth0` is normal: the router next hop uses link-local and needs the interface for scope.

A present default route can still fail if next-hop ND fails. An `unreachable`/`prohibit` route or a different `from`/`fwmark`/VRF rule can alter the outcome for the app.

### 5.2. Policy Routing, VRF, and Source Selection

~~~bash
ip -6 rule show
ip -6 route show table all
~~~

Actual routing can depend on source prefix, network namespace, VRF, mark, tunnel, or container policy. An `ip -6 route get` from the host shell does not substitute for checking inside the real pod. Capture the **source IPv6 actually used by the socket**, rather than picking an arbitrary address from the interface.

IPv6 source-address selection (per OS implementation rules, commonly influenced by RFC 6724 and policy tables) may select a different temporary/global/ULA address than expected. Two IPv6 sources on the same host can be filtered and routed differently; do not assume every address on an interface shares the same return path.

### 5.3. Return Path Is Part of the Connection

~~~text
Client IPv6 2001:db8:100::4
        SYN -------> routers / firewalls -------> Server 2001:db8:10::30
        <------ SYN-ACK via return path (?) <----
~~~

If the server receives SYN yet the client never sees SYN-ACK, inspect **server egress routes, prefix advertisements, filtering, asymmetric routing, and return paths**. A stateful firewall on one path may drop return traffic for lack of original state. Never open the entire IPv6 firewall just because a client timed out.

### 5.4. IPv6 Lacks Default NAT Unlike Many IPv4 Networks

Many IPv6 architectures assign global addresses to endpoints and do not depend on NAT44 for outbound access; that **does not mean IPv6 has no firewall**. Some networks intentionally use NPTv6, NAT66, or NAT64 with different semantics. Do not assume "IPv4 goes through NAT, so IPv6 probably uses the same path/egress IP." Trace each real path individually.

## 6. Neighbor Discovery and ICMPv6: An Unskippable Link

### 6.1. ND Replaces ARP for IPv6

Neighbor Discovery uses ICMPv6 to resolve L2 addresses of neighbors/routers, track reachability, handle Router Solicitation/Advertisement, and perform Duplicate Address Detection. Key messages include:

- **Router Solicitation (RS)** and **Router Advertisement (RA)**;
- **Neighbor Solicitation (NS)** and **Neighbor Advertisement (NA)**;
- **Duplicate Address Detection (DAD)** using NS;
- Essential ICMPv6 errors for network operation, such as Packet Too Big.

An interface with a global IPv6 address that cannot resolve the default router's MAC will fail to put packets onto the link, even when `ip -6 route show default` shows the next hop.

### 6.2. Inspecting the Neighbor Cache

~~~bash
ip -6 neigh show
ip -6 neigh show dev eth0
~~~

States like `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `INCOMPLETE`, and `FAILED` carry distinct meanings. **`STALE` is not an error by default**: the neighbor will be re-verified when traffic resumes. `INCOMPLETE`/`FAILED` on the right next hop during the incident window points to ND/L2/policy to investigate.

In switches/overlays/cloud networks, L2/ND can be handled by proxies or control-plane mechanisms; not seeing NS/NA in a host capture does not automatically prove ND is absent on the dataplane.

### 6.3. ICMPv6 Is Not Just for Ping

A firewall blocking all ICMPv6 can break RA/ND or Path MTU Discovery. For instance, ICMPv6 Packet Too Big (type 2) is critical when packets exceed a path's MTU. The result can be **small pings succeed while large TLS/HTTP responses hang**.

Do not respond by "allowing all ICMPv6 from everywhere." Review essential message types, appropriate sources/destinations/zones, and secure design, then test within authorized boundaries. Conversely, **ping failure alone does not prove TCP/443 fails** because ICMP Echo may be filtered independently.

## 7. Comparing IPv4 and IPv6 with Independent Control Tests

### 7.1. Separating the Two Address Families with cURL

~~~bash
# IPv4-only to isolate the A record path.
curl -4 --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'family=IPv4 code=%{http_code} ip=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.example.com/health

# IPv6-only forces AAAA/IPv6 path, with no IPv4 fallback.
curl -6 --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'family=IPv6 code=%{http_code} ip=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.example.com/health
~~~

Notes:

1. Both tests must use the **same URL/method/path/headers** close together in time.
2. Check `curl_exit`/stderr alongside `http_code`; `000` usually means no HTTP status was received, and does not pinpoint the cause on its own.
3. `remote_ip` is the remote peer cURL connected to, which may be a **proxy/CDN/VIP** rather than the origin backend.
4. When cURL uses a forward proxy, `-4`/`-6` may affect only communication with the **proxy**, not how the proxy resolves/connects to the origin. Inspect logs and verbose cURL output to avoid misinterpretation.
5. `time_connect` and `time_appconnect` are cumulative timestamps from transfer start per cURL semantics, not additive independent durations.
6. Never add `-k` to "make TLS pass": it hides certificate verification errors that may differ between IPv4 and IPv6.

**Sample finding:** `curl -4` returns 200 in 120 ms, yet `curl -6` immediately fails with "Network is unreachable." This proves an IPv6 route/source problem on the client/vantage, **not an HTTP server outage**. If `curl -6` receives HTTP 503, TCP/TLS reached an HTTP responder; inspect L7/edge/IPv6 backend rather than claiming "IPv6 cannot route at all."

### 7.2. Testing a Specific AAAA Address While Keeping TLS Hostname

If a name returns multiple AAAA records, test each address individually while **preserving Host/SNI/certificate hostname**:

~~~bash
# Documentation address example; not Internet-routed.
curl --resolve 'api.example.com:443:[2001:db8:10::30]' \
  -6 --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  -w 'ip=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://api.example.com/health
~~~

Literal IPv6 syntax inside `--resolve` uses square brackets so IPv6 colons are not confused with hostname/port separators. Because the URL remains a hostname, direct connections preserve **SNI and certificate hostname verification**. Verify behavior against your actual cURL build and forward proxy setup. Never call `https://[IPv6]/` and ignore SNI/Host differences on virtual-hosted services.

### 7.3. Measure from the Failing Client, Not Only from an Admin Host

A healthy dual-stack bastion can reach an AAAA address even when an end user's laptop sits on an IPv4-only network. A pod with its own network namespace may lack an IPv6 route while the host has one. Every test must record:

~~~text
time_utc, client/vantage, interface/namespace,
resolver/AAAA result, chosen dst IPv6, chosen src IPv6,
route/next-hop, DNS/TCP/TLS/HTTP outcome, proxy path
~~~

Saying "`curl -6` passes from server A" **does not prove** user B has an equivalent IPv6 path.

## 8. Ping, Tracepath, and Traceroute: Helpful Yet Limited

~~~bash
# Run from an authorized source to a controlled target.
ping -6 -c 4 2001:db8:10::30

# If installed, inspect MTU signals and hop paths.
tracepath -6 2001:db8:10::30
traceroute -6 2001:db8:10::30
~~~

Commands against `2001:db8::/32` documentation addresses will fail because that range is not Internet-routed. Substitute real lab addresses.

Accurate interpretation:

- Ping succeeds → ICMP Echo travels both ways along a path; **does not guarantee TCP/443 or TLS**.
- Ping gets no reply → may be Echo policy filtering, rate-limiting, non-responding target, or routing failure; **do not assume IPv6 is down**.
- Traceroute prints some hops then `* * *` → many routers omit or rate-limit Time Exceeded; data-plane packets are not necessarily dropped at the first silent hop.
- Tracepath can suggest PMTU, yet does not replace TCP/QUIC diagnostics under large payloads.
- Fix source/destination IPv6 and interface if multiple addresses exist.

Note **protocol differences:** default traceroute may use UDP, ICMP, or TCP depending on tool/options, which may differ in path/policy from HTTPS TCP/443. Always report the traceroute probe method alongside its results.

## 9. Windows Tools and Resolver Differences Across Applications

### 9.1. Inspecting IPv6 on Windows

~~~powershell
# Read DNS answers and host DNS servers only.
Resolve-DnsName -Name api.example.com -Type AAAA
Resolve-DnsName -Name api.example.com -Type A
Get-DnsClientServerAddress

# Inspect interfaces, IPv6 addresses, and routes.
Get-NetIPAddress -AddressFamily IPv6
Get-NetIPInterface -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6 |
  Sort-Object RouteMetric, InterfaceMetric
Get-NetNeighbor -AddressFamily IPv6

# Check TCP to an IPv6 address; not TLS/HTTP yet.
Test-NetConnection -ComputerName "2001:db8:10::30" -Port 443 -InformationLevel Detailed

# ICMPv6 and routing table; ping failure is not necessarily TCP failure.
ping -6 -n 4 2001:db8:10::30
route print -6
~~~

`Test-NetConnection` to an IP literal checks TCP connect from that Windows host, but does not send TLS with hostname SNI, verify certificates, or make HTTP calls. When multiple NICs, VPNs, or virtual switches exist, record the right interface and source IPv6; results from an admin PowerShell prompt do not necessarily match an application using its own proxy.

### 9.2. Browsers, Containers, and Runtimes Can Resolve Differently from `dig`

- `dig` queries its configured recursive resolver, not necessarily matching how apps call system DNS APIs.
- `getent ahosts` on NSS systems or `resolvectl query` on `systemd-resolved` hosts reflects resolver/policy differences; they do not replace raw AAAA queries.
- Browsers may use DoH, private caches, and independent address-family selection.
- Pods/containers have separate `/etc/resolv.conf` and network namespaces and may receive only IPv4 routes despite node IPv6.
- Forward proxies may resolve origins on the client's behalf; `curl -6` here may force IPv6 only **to the proxy**, without ensuring the proxy uses IPv6 to the origin.
- SDKs/gRPC maintain connection pools and resolver caches; not every RPC triggers a fresh AAAA query.

~~~bash
# Depending on Linux distribution and active resolver service.
getent ahosts api.example.com
resolvectl query api.example.com
~~~

When results diverge, record **which resolver was queried, timestamp, hostname/CNAME, policy, and final socket IP**; do not immediately blame a tool for "wrong DNS" when they reflect two different data sources.

## 10. Happy Eyeballs: Browser Success Does Not Prove Healthy IPv6

### 10.1. Fallback in Dual-Stack

Many dual-stack clients implement a variant of **Happy Eyeballs**: they take IPv6/IPv4 addresses, schedule/race competing connections, and use whichever responds successfully. If IPv6 times out, IPv4 can succeed and users still see HTTP 200.

~~~mermaid
sequenceDiagram
    participant C as Dual-stack client
    participant D as DNS
    participant V6 as IPv6 Edge
    participant V4 as IPv4 Edge
    C->>D: Query A and AAAA
    D-->>C: A + AAAA
    C->>V6: IPv6 TCP SYN
    Note over C,V6: V6 route/filter drops response
    C->>V4: IPv4 connect per fallback logic
    V4-->>C: TCP connected
    C->>V4: TLS + HTTP GET
    V4-->>C: HTTP 200
    Note over C: HTTP succeeds over IPv4; IPv6 remains broken
~~~

This is an **illustrative diagram**, not a promise of "always try IPv6 first" or a fixed delay across every OS/browser/runtime. Some apps lack fallback, some launch multiple attempts, and some remember prior family outcomes. HTTP/3 also has its own UDP/QUIC selection logic.

### 10.2. Control Comparison Matrix

| Browser/App | `curl -4` | `curl -6` | Investigation Direction |
| --- | --- | --- | --- |
| Works fine | 200 | Timeout | IPv6 is broken and IPv4 fallback may be masking it |
| Works fine | Timeout | 200 | IPv6 works in this test; IPv4 has an issue |
| Works fine | 200 | 200 | Both families serve the current test |
| Browser fails | 200 | 200 | Browser DoH/proxy/cookie/HTTP3/auth may differ |
| Fails immediately | Not tried | Network unreachable | Host lacks a usable IPv6 route/source |
| HTTP 503 via v6 | 200 | 503 | Inspect IPv6 L7/edge/backend; an HTTP response arrived |

**Note:** When cURL uses a proxy or tests differ in payload/headers, the matrix is no longer a matched control. Always verify the actual remote family and app behavior.

### 10.3. Fallback Is Not a Fix

IPv6-only users, apps bound to IPv6 literals, services without A records, or SDKs lacking fallback can fail completely. Even when IPv4 eventually succeeds, a broken IPv6 path adds connect latency or blows short deadlines. Dashboards tracking only **final HTTP 200** easily miss failing IPv6 connection attempts.

### 10.4. Connection Reuse Prevents Requests from Switching IPs After DNS Changes

HTTP/2/gRPC connection pooling can keep an IPv4 socket opened before AAAA was published, so subsequent requests create no new connections. To test new AAAA records, use a **controlled new test session/connection**, without flushing every DNS cache or tearing down production connections en masse.

## 11. DNS64/NAT64 and 464XLAT: AAAA Is Not Necessarily Native IPv6

### 11.1. Why Synthesized AAAA Records Exist

On an IPv6-only network, DNS64 can synthesize an AAAA from an IPv4-only server's A record so clients connect to an address inside a NAT64 prefix. A NAT64 gateway translates IPv6 traffic to IPv4 toward the origin. 464XLAT (CLAT and PLAT) can let IPv4-using apps operate over certain IPv6-only access networks.

~~~mermaid
flowchart LR
    C["IPv6-only device"] -->|"Synthetic AAAA from DNS64"| R["DNS64 resolver"]
    C -->|"IPv6 packet into NAT64 prefix"| N["NAT64 gateway"]
    N -->|"IPv4 connection"| S["IPv4-only server"]
~~~

DNS64 returning an AAAA **does not mean the authoritative server published a native AAAA**, does not mean the origin has an IPv6 listener, and does not prove the NAT64 path works.

### 11.2. How to Identify by Evidence

1. Check the client's actual resolver, inspecting AAAA/A and CNAME for the same hostname.
2. Compare against authoritative records if permitted and zone evidence is available.
3. Verify whether DNS64/NAT64 is configured on that network; the NAT64 prefix is network-defined, never assume a fixed prefix.
4. Check NAT64 mapping/flow logs (client IPv6 tuple and translated IPv4 tuple) where authorized.
5. Run end-to-end TCP/TLS/HTTP tests rather than looking solely at synthesized addresses.

DNS64 and DNSSEC validation interact in ways requiring proper configuration; do not assume every validating client accepts synthesis. IPv4 literals in apps may require 464XLAT or another suitable solution.

### 11.3. Common Misconceptions

- "Client has AAAA, so origin supports IPv6" — could be DNS64 or a CDN IPv6 frontend.
- "Authoritative lacks AAAA, so IPv6-only clients cannot reach it" — DNS64/NAT64 can provide a path.
- "Address appears to embed IPv4, so it must be DNS64" — verify prefix/config rather than guessing by appearance.
- "NAT64 is present, so every IPv4-literal app works" — depends on 464XLAT and how the app uses network APIs.

## 12. IPv6 Firewalls and ICMPv6: Being Routable Does Not Mean Permitted

### 12.1. An IPv4 Allow Does Not Grant IPv6 Access

If the edge has A `192.0.2.30` and AAAA `2001:db8:10::30`, a cloud firewall might allow TCP/443 over IPv4 without an equivalent IPv6 allow rule:

~~~text
IPv4: 192.0.2.30:443 -> ALLOW -> HTTP 200
IPv6: 2001:db8:10::30:443 -> DROP -> timeout
~~~

Review IPv6 ingress/egress **separately** by source/destination/protocol/port/zone for the service; never disable firewalls or open all ports to `::/0` just to test. For public HTTPS, permitted sources may legitimately be broad per policy, yet must still restrict service ports and undergo security review.

### 12.2. Return Path and Stateful Inspection

SYN may reach the server while SYN-ACK returns via another path, causing a stateful firewall to drop it as out-of-state. Or a stateless NACL blocks the client's source port on return. Bidirectional captures and flow logs must match 5-tuples after NAT/translation rather than reading a single allow rule and declaring the network healthy.

### 12.3. ICMPv6 Is Not Optional Decoration

RA/NS/NA support the local link and ICMPv6 Packet Too Big supports Path MTU Discovery. Blocking all ICMPv6 can break next-hop ND or cause large transfers to hang even while small pings/TCP SYNs succeed. Review policies for **essential types/codes** within appropriate scopes rather than opening unconditionally.

### 12.4. Cloud, CNI, and Kubernetes

When a service runs inside a cluster, NetworkPolicy selectors, pod IP families, node routing, CNI dataplane, and cloud security groups may have different IPv4 and IPv6 semantics. A Service having an IPv6 ClusterIP does not prove pods have an IPv6 egress route or that both ingress and egress legs are permitted. Check the **exact namespace/pod and enforcement point**.

## 13. TLS, HTTP, and gRPC After Verifying IPv6 Transport

### 13.1. v4 and v6 Listeners Can Differ

A process may bind only IPv4 `0.0.0.0:443` or IPv6 `[::]:443`. `IPV6_V6ONLY` and OS behavior govern IPv4-mapped addresses; do not infer from `[::]` that every OS automatically serves IPv4.

~~~bash
# Run on an authorized backend host.
ss -lntp -4
ss -lntp -6
ss -tnp -6 state established
~~~

An AAAA pointing to a valid global IPv6 where the server is not listening on IPv6/443 can produce TCP RST if packets reach the host and the port is closed, or timeout if a firewall drops them. Use PCAPs/logs to tell them apart.

### 13.2. IPv6 Edge May Serve a Different Certificate or Virtual Host Than IPv4

An AAAA pointing to a newly added edge missing SNI config for `api.example.com` can complete the TCP handshake yet return a default certificate. That is a TLS identity error, not "DNS AAAA doesn't exist."

~~~bash
# Illustrative only with documentation address.
openssl s_client \
  -connect '[2001:db8:10::30]:443' \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -alpn h2,http/1.1 </dev/null
~~~

`-connect` syntax with IPv6 literals can depend on OpenSSL build/version. `openssl s_client` checks TLS and **does not send an HTTP request automatically**; ALPN negotiating `h2` also does not prove HTTP/2 or gRPC methods succeed.

### 13.3. Dual-Stack CDN with IPv4-Only Origin Is Valid

~~~mermaid
flowchart LR
    C["IPv6 Client"] -->|"IPv6/TLS frontend"| E["Dual-stack CDN / LB"]
    E -->|"IPv4/TLS or HTTP upstream"| O["IPv4-only Origin"]
~~~

The AAAA record points to the **edge**, not necessarily the origin. When the IPv6 edge returns HTTP 502/504 while the IPv4 edge returns 200, inspect edge routes/target groups/upstream pools/health instead of assuming IPv6 Internet routing is broken.

### 13.4. HTTP/gRPC Errors Are No Longer "Unroutable" Errors

If `curl -6` receives HTTP 404/503, it received a response from an HTTP responder. Check Host/`:authority`, path, method, body, proxy request ID, and selected upstream backend. For gRPC, HTTP/2 `:status 200` does not prove the RPC succeeded; check `grpc-status` in trailers. HTTP/3/QUIC uses UDP/443 and may fall back to HTTP/2/TCP; record the actual protocol used.

## 14. Packet Capture and Logs: Pinpointing Where IPv6 Packets Stop

### 14.1. Capture Using the Right Interface, Timestamp, and 5-Tuple

~~~bash
# On an authorized client or server/edge, substitute real IP and interface.
sudo tcpdump -ni eth0 -tttt \
  'ip6 and host 2001:db8:10::30 and tcp port 443'

# Observe ICMPv6 (RS/RA/NS/NA/Packet Too Big) on the right link.
sudo tcpdump -ni eth0 -tttt 'icmp6'
~~~

When HTTPS is encrypted, a PCAP without key material reveals TCP/TLS metadata yet **hides plaintext HTTP Host/path/body or gRPC method**. When capturing on tunnel interfaces, capture position determines whether you see the inner IPv6 packet or the encapsulated packet. Capture only authorized traffic and protect data/certificates/key material; do not decrypt indiscriminately.

### 14.2. Two-Point Evidence Table

| Client Capture | Edge/Server Capture | Next Hypothesis |
| --- | --- | --- |
| No v6 SYN during test window | No SYN seen | App didn't try v6, missing route/source, local firewall, or wrong capture |
| IPv6 SYN leaves client | No SYN seen | In transit: route/ISP/ACL/v6 firewall/translation |
| Server sees SYN, no SYN-ACK | Inbound SYN present | Listener, host firewall, backlog, or server route |
| Server sends SYN-ACK, client receives none | SYN and outbound SYN-ACK present | Return path, NAT state, asymmetric routing/filter |
| SYN/SYN-ACK/ACK succeed | TCP established | Move to TLS/HTTP/gRPC |
| TLS succeeds, HTTP 503 returned | HTTP responder/logs present | Edge route, backend, L7 health/dependency |

**Warning:** "Packet not seen" in a capture can result from the wrong interface, namespace, filter, packet sampling, offload, or mismatched UTC clocks. Use logs and captures from the **same attempt**; never splice packets from another request into the conclusion.

### 14.3. Reading ICMPv6, ND, and PMTU in Context

Useful indicators:

- Unfinished NS/NA for next hop and `ip -6 neigh` in `FAILED` when connecting → check L2/ND/RA Guard.
- ICMPv6 Packet Too Big blocked or not reaching sender, retransmissions spike on large payloads → check PMTUD, MTU/MSS, and tunnel routing.
- Router RAs changing or gateway lifetime expiring, default route disappearing and reappearing → intermittent failures tied to timing.
- ICMPv6 Destination Unreachable with a specific code → record exact type/code instead of lumping all ICMPv6 into "ping fail."

Never change MTUs or disable IPv6 broadly based on one retransmit log; correlate flow, packet sizes, and paths.

### 14.4. Log Fields Worth Collecting

| Source | Fields to Keep | Purpose |
| --- | --- | --- |
| Client | UTC, URL, remote IP/family, source IP, proxy, exit/error, timing | Confirm whether IPv6 was actually attempted |
| DNS/resolver | A/AAAA queries, resolver, TTL, CNAME, DNS64/policy, RCODE | Find exact records seen by client |
| Host/router | IPv6 addr, `route get`, RA/ND, next-hop, namespace | Prove source and routing |
| Firewall/flow | Source/destination v6, port, protocol, direction, verdict/rule ID | Locate filter point |
| Edge/LB | Frontend IPv6 VIP, SNI, ALPN, route, backend target, upstream status | Separate edge from origin |
| App/gRPC | Request ID, method/path, TLS/HTTP/gRPC status, dependency errors | Pinpoint L7 faults |
| Metrics | v6/v4 connect attempts, latency, fallback, p95, error rate | Spot failures masked by dual-stack |

Use **matching UTC/request IDs or 5-tuples** to correlate. IPv6 privacy addresses rotate, so avoid logging unnecessary identifying info and safeguard data per policy.

## 15. Eight-Step Fault Isolation Workflow

### Step 1 — Pin Down Symptoms

Record verbatim errors, client/OS/app, HTTP/gRPC version, hostname/URL, source network/VPN/proxy, UTC time, failure rate, and whether it followed AAAA publication or BGP/RA/firewall/CDN changes. Distinguish single-ISP/region issues from global outages.

### Step 2 — Check Real DNS at the Failing Client

Record A, AAAA, CNAME, response code, TTL, actual resolver, and cache/DoH/DNS64 if applicable. A `dig` from a bastion does not represent user resolvers; compare authoritative and recursive answers when needed.

### Step 3 — Verify IPv6 Source and Route

Inspect addresses on the exact interface/namespace, `ip -6 route get` to a **specific AAAA**, RA default router, chosen source, ND neighbor entry, and policy routing/VRF. If `Network unreachable` appears, there is no need to inspect the HTTP server yet.

### Step 4 — Compare IPv4 and IPv6 Independently

Run `curl -4`/`curl -6` against the same URL; record exit code, remote IP, connect time, TLS, and HTTP status. With multiple AAAA records, test each IP with `--resolve` preserving Host/SNI. Account for forward proxies changing test meaning.

### Step 5 — Check Forward and Return Paths

Use captures at client/edge/server, firewall flow logs, IPv6 routes, ND/RA, and ICMPv6 PMTU. Match SYN/SYN-ACK by 5-tuple and timestamp. Never treat ICMP Echo failure as a final verdict.

### Step 6 — Check TCP/TLS/L7

Once TCP passes, inspect IPv6 listeners, TLS SNI/SAN/trust/ALPN, HTTP Host/path/status, and gRPC trailers. If AAAA points to a CDN, verify the IPv6 frontend and note that upstream backends may use a different protocol/IP family.

### Step 7 — Detect Fallback

Was the browser's 200 achieved via IPv4 fallback? Record the real connection's address/protocol and failed v6 attempts. IPv6-only clients or short-deadline SDKs may not benefit from fallback.

### Step 8 — Narrow Fix and Acceptance Testing

Fix the proven layer: mispointed DNS AAAA, RA/default route, ND/ICMPv6, BGP/return path, v6 firewall, listener, TLS/CDN route, or DNS64/NAT64. Change one factor where feasible, with canary/rollback; re-test both IPv4 and IPv6 under comparable load.

## 16. Symptom-Based Diagnostic Matrix

| Outcome from Same Source | Probable Explanation | Additional Evidence |
| --- | --- | --- |
| AAAA exists, `curl -6` "Network unreachable" | Client lacks usable v6 source/route | `ip -6 addr/route get`, RA, namespace |
| Default route exists, next-hop neighbor FAILED | ND/L2/RA Guard/router | NS/NA, interface/neighbor logs |
| `curl -4` 200, `curl -6` timeout | IPv6 route/filter/listener/return path | Two-sided PCAP, per-AAAA, v6 firewall |
| IPv6 TCP receives RST | Route may reach host, port/service refuses | Listener/host REJECT and RST source |
| v6 TCP passes, TLS hostname mismatch | v6 edge/cert/SNI differs from IPv4 | OpenSSL, cert/SAN/trust |
| v6 TLS passes, HTTP 404 | Wrong IPv6 virtual host/route | Host/`:authority`, edge config |
| v6 TLS passes, HTTP 502/504 | Edge upstream/backend/L7 timeout | Request ID, target logs |
| Browser 200, cURL v6 timeout | IPv4 fallback masking IPv6 error | Browser network details, `-4`/`-6` |
| Only large transfers fail | PMTU/ICMPv6, HTTP limits, or TLS/flow | Packet Too Big, retransmits, proxy logs |
| Only one AAAA fails | Localized endpoint/zone/ISP/path | Per-IP `--resolve`, edge health |
| DNS64 returns AAAA absent authoritatively | Synthesized AAAA/NAT64 | DNS64 resolver and NAT64 flows |
| IPv6-only client fails to reach IPv4-only origin | DNS64/NAT64/464XLAT/app literal | Network architecture and flow logs |
| v6 gRPC fails, v6 GET /health 200 | Different ALPN/h2/gRPC route/method | `grpc-status`, trailers, backend logs |

## 17. Misconceptions to Refute

| Hasty Conclusion | Why Insufficient | How to Verify |
| --- | --- | --- |
| "`dig AAAA` returned an IP, so IPv6 works." | DNS does not test packet routes/sources. | Source, route, TCP/TLS/HTTP |
| "`ping -6` failed, so TCP/443 is blocked." | Echo may be filtered separately. | `curl -6`/TCP capture/flow logs |
| "Browser loads the page, so IPv6 is healthy." | Happy Eyeballs may have used IPv4. | Actual connection family |
| "Having global IPv6 means IPv6 Internet works." | Missing default/return route/ND/firewall. | `route get`, next-hop, pcap |
| "Having a default route is enough." | Next-hop ND or upstream transit may fail. | Neighbor state and bidirectional traces |
| "AAAA from resolver is a native record." | DNS64 may synthesize it from A. | Authoritative/recursive/NAT64 architecture |
| "Edge AAAA means origin supports IPv6." | CDN/LB may talk IPv4 to origin. | Upstream logs and network design |
| "IPv4 firewall allow also opens IPv6." | Both families usually have separate rules. | Effective IPv6 policy and drops |
| "No SYN at backend means client didn't try." | Dropped between points or wrong capture. | Captures at client, edge, server |
| "IPv6 traceroute `*` means link at that hop is dead." | Routers may omit TTL Exceeded. | TCP/TLS tests and multiple vantages |
| "TCP connect pass means HTTPS works." | TLS SNI/cert, HTTP/gRPC can still fail. | TLS and application responses |
| "One AAAA fails, so delete all AAAAs." | May be just one edge or local policy. | Per-IP tests, change scope |
| "Changing MTU fixes every large IPv6 error." | May be proxy limits/PMTU/HTTP framing. | ICMPv6/size-based evidence |
| "`curl -6` via proxy proves origin IPv6." | May force IPv6 only to the proxy. | Proxy origin-connect family |
| "Expiring AAAA TTL switches all connections immediately." | Apps use pooling/caches and long-lived sockets. | New connection IDs, resolver logs |
| "IPv6-only with NAT64 runs every app." | IPv4 literals/SDKs may need 464XLAT. | App APIs, DNS64/CLAT evidence |

## 18. Controlled Changes When AAAA Was Published Incorrectly

### 18.1. Do Not Globally Delete Records Without Grouping

If a new AAAA points to the wrong VIP or one ISP lacks a route, quick mitigation may be needed; however, deleting AAAA domain-wide hurts all IPv6-only users and clients holding stale caches while masking the real fault. Before editing:

1. Identify which **IP/edge/region/source prefix** fails and how many AAAAs exist.
2. Check whether IPv4 A, HTTP/3, TLS, and origin traffic still serve properly.
3. Assess how IPv6-only clients will behave if AAAA is withdrawn.
4. Account for TTL/cache/DoH and routing advertisement propagation; DNS edits do not close existing sockets.
5. Secure owner, canary/rollback, and negative/regression test plans.

### 18.2. Change Types and Expected Evidence

| Narrow Change | Previously Proven | Post-Fix Test |
| --- | --- | --- |
| Fix AAAA to right VIP | Record pointed to wrong address/edge | Accurate DNS answer and per-IP TCP/TLS/HTTP |
| Restore RA/default router | Source lacked route or default gateway | `route get`/ND and v6 TCP |
| Fix specific IPv6 ACL | Flow logs denied exact 5-tuple/rule | Permitted flow works; other flows still denied |
| Fix route/BGP/return path | One-way SYN or router lost prefix | Bidirectional packets, TCP/TLS |
| Fix PMTU/ICMPv6 policy | Evidence of blocked Packet Too Big | Large transfers succeed, no regression |
| Open IPv6 listener on right port | Host got SYN with no listener | v6 TCP and L7 health succeed |
| Fix cert/vhost on v6 edge | TCP passed, TLS/HTTP wrong on v6 edge only | v6 SNI/SAN/ALPN/HTTP valid |
| Fix DNS64/NAT64 prefix/route | Synthetic AAAA exists yet translation fails | DNS64/NAT64 flows and v6-only app |

Never run "disable IPv6 network-wide" or "allow any/any v6" once a specific rule, route, or endpoint has been isolated.

### 18.3. Acceptance Testing Is Not Just One HTTP 200

Adequate validation requires:

- Same source, URL, method/path, and test data as during the failure;
- **No IPv4 regression** after IPv6 changes;
- Verified IPv6 source/destination/route and real flows;
- Valid TCP/TLS/HTTP or gRPC on every in-scope AAAA;
- Reduced Happy Eyeballs fallback latency if failures were previously masked;
- Negative controls (unauthorized sources/ports) still obeying policy;
- Measurement over a long enough window to span recurrence intervals, including peak hours if relevant.

## 19. Scenario A — AAAA Points to a VIP Without an IPv6 Listener

**Hypothetical context:** Operations adds `AAAA api.example.com → 2001:db8:10::30` after confirming IPv4 VIP `192.0.2.30` works. IPv4 keeps returning HTTP 200, while IPv6-forced clients get TCP RST or timeout.

**Evidence:**

~~~text
dig AAAA api.example.com -> 2001:db8:10::30
curl -4 https://api.example.com/health -> HTTP 200
curl -6 https://api.example.com/health -> connection refused
LB listener table: IPv4:443 active; IPv6:443 missing
Edge packet capture: IPv6 SYN reaches VIP
~~~

**Analysis:** AAAA is published and IPv6 packets reach the edge, yet no matching listener exists. `Connection refused` suggests RST/REJECT at transport; confirm the RST source rather than blaming the app for every RST. DNS is not the only layer to inspect: confirm whether this VIP is meant to serve IPv6 or whether AAAA points to the wrong target.

**Controlled change:** Deploy the IPv6 listener with matching TLS/vhost/policy per design, or point AAAA to a ready v6 edge. Include canary, rollback, and evaluation of IPv6-only clients before withdrawing records.

**Verification:** Every advertised AAAA completes TCP/TLS/HTTP cleanly; IPv4 remains 200, with no errors on other routes/vhosts or user groups.

## 20. Scenario B — Global IPv6 Present, Default Route Missing Due to Lost RAs

**Hypothetical context:** Workstations in VLAN 20 previously had working IPv6. After a switch/RA Guard policy change, `ip -6 addr` still shows global IPv6, yet several hosts lack a default route. DNS AAAA still resolves accurately.

~~~text
Client A:
  ip -6 addr: 2001:db8:100::24/64 (global)
  ip -6 route show default: [empty]
  ip -6 route get 2001:db8:10::30: Network is unreachable
  curl -4: HTTP 200
  curl -6: network unreachable

Client B (another VLAN):
  default via fe80::1 dev eth0
  curl -6: HTTP 200
~~~

**Analysis:** A global source address on an interface does not prove a default route exists. Router RAs may not reach the VLAN, router lifetime expired, or RA Guard blocked the wrong port. There is no point changing backend TCP/443 when the client cannot pick a route.

**Check:** RA/RS captures, neighbor cache, switch port/trust policy, and routing table on the right interface. If adjusting RA Guard, trust only the valid router port without disabling protection VLAN-wide.

**Verification:** Client acquires a valid default route, next-hop ND becomes reachable, `curl -6` completes; no rogue RAs or other network regressions.

## 21. Scenario C — Firewall Allows IPv4 But Drops IPv6/443

**Hypothetical context:** Edge has A and AAAA; IPv4 TCP/443 is allowed inbound. IPv6 security group/firewall lacks the corresponding rule. Browsers still open the site via IPv4 fallback, while IPv6-only monitors report timeouts.

**Evidence:**

~~~text
Client -> IPv6 AAAA: TCP SYN retransmitted
Firewall IPv6 flow log: DENY dst=2001:db8:10::30 proto=tcp dport=443
Edge capture: no matching SYN seen
Client -> IPv4 A: TLS + HTTP 200
~~~

**Analysis:** This proves a specific IPv6 policy drop, not "IPv6 Internet is always broken." Identify ingress/egress/source range/zone and policy revision; never copy IPv4 `0.0.0.0/0` blindly into IPv6 `::/0` across all ports.

**Change:** If public HTTPS is approved, narrowly allow IPv6 TCP/443 within the app's source/destination/zone boundaries while preserving other denies. Verify negative controls against admin ports/other VIPs.

**Verification:** Matching ALLOW rule hits for the tuple, IPv6 TCP/TLS/HTTP passes, IPv4 shows no regression, and out-of-scope traffic remains denied.

## 22. Scenario D — One AAAA Out of Multiple Fails Locally

**Hypothetical context:** DNS returns two AAAAs for two regional edges:

~~~text
api.example.com AAAA 2001:db8:10::30  # edge A
api.example.com AAAA 2001:db8:20::30  # edge B

curl -6 --resolve api.example.com:443:[2001:db8:10::30] -> HTTP 200
curl -6 --resolve api.example.com:443:[2001:db8:20::30] -> timeout
~~~

**Analysis:** Records exist, yet one endpoint/prefix/ISP path is broken. Some clients get the other IP, hold cache, or use Happy Eyeballs, making error rates intermittent. Do not conclude IPv6 overall is unusable.

**Investigation:** Each edge's route/ACL/TLS listener/BGP/health, packet captures from the same source and multiple regions, and edge B's return path. Record address order, resolver/TTL, client source, and selected IP.

**Remediation:** Fix edge B's route/policy/listener or temporarily withdraw **only AAAA B** via change control if mitigation is needed; factor in cache TTL and IPv6-only clients. Do not delete all AAAAs while edge A works.

**Verification:** Every remaining published address passes; stale DNS caches expire and regional SLOs recover.

## 23. Scenario E — Happy Eyeballs Masks an Incident for Days

**Hypothetical context:** HTTP 200 dashboard stays steady at 99.95% after publishing AAAA, yet IPv6-only network users report errors; dual-stack users occasionally notice ~1s delay on new connections.

**Evidence:**

~~~text
Dual-stack browser: final HTTP 200 over IPv4
Client trace: IPv6 connect attempt times out, then IPv4 connect succeeds
curl -4: HTTP 200, 120 ms
curl -6: TCP timeout
IPv6-only synthetic: request failure
DNS AAAA: remains continuously published
~~~

**Conclusion:** Final HTTP success hides IPv6 degradation. Delay magnitude is not a constant of Happy Eyeballs; it depends on client, socket pool, and timeouts. A gRPC SDK holding a long-lived IPv4 connection might hide the fault while fresh clients fail.

**Change:** Locate the broken IPv6 hop via source/route/captures instead of blindly altering DNS; if DNS mitigation is necessary, evaluate IPv6-only clients. Add `-4/-6` synthetics and per-family attempt metrics.

**Verification:** Both dual-stack and IPv6-only clients connect cleanly, fallback delays drop, and IPv4 paths remain unaffected.

## 24. Scenario F — DNS64 Returns AAAA, NAT64 Lacks a Route

**Hypothetical context:** An IPv6-only test network uses DNS64/NAT64 to reach an IPv4-only server. Client sees a synthesized AAAA for `legacy.example.com`, yet `curl -6` times out. A dual-stack host on another network uses A and accesses it fine.

**Illustrative data:**

~~~text
Authoritative: legacy.example.com A 192.0.2.77; no native AAAA
Client DNS64 resolver: returns AAAA under the lab's NAT64 prefix
Client IPv6 route: has route to NAT64 prefix
NAT64 gateway: no flow seen or missing IPv4 return path
TLS/HTTP: no response received
~~~

**Analysis:** A synthetic AAAA is only name resolution; it cannot establish connectivity if the NAT64 gateway/firewall/translation/return route is broken. Measure at the client, NAT64 IPv6 side, NAT64 IPv4 side, and backend along that flow.

**Investigation:** Chosen DNS64 resolver, actual NAT64 prefix, translator flow/session table, ACL/NAT mappings, and IPv4 forward/return routes to the origin. If the app uses IPv4 literals, check whether 464XLAT is needed.

**Verification:** IPv6-only client reaches the right app via NAT64, TLS/HTTP is valid, translation logs and negative controls match—not merely seeing an AAAA.

## 25. Scenario G — Default Router ND Fails While Route Still Displays

**Hypothetical context:** A laptop still shows `default via fe80::1 dev wlan0`, yet `ip -6 neigh show` displays next hop `fe80::1` persistently `FAILED`. `curl -6` times out; IPv4 stays normal.

**Analysis:** Route lookup selects the next hop, yet neighbor resolution/L2 delivery fails to complete. Causes include Wi-Fi isolation, router outage, switch multicast/ND snooping, RA Guard/ND policy, or interface changes.

**Control check:** Capture NS/NA on the right interface; check MAC/neighbor state, router VLAN/subnet, and RAs. A single `STALE` neighbor is not an error; focus on repeated `FAILED`/`INCOMPLETE` aligned with connection attempts.

**Change:** Fix the L2/ND/router policy on the link with evidence; do not open system-wide firewalls or delete the app's AAAA.

**Verification:** Next-hop ND completes, forward/return routing stabilizes, v6 TCP/TLS/HTTP passes from affected clients, and valid RA/ND security policies remain intact.

## 26. Scenario H — TCP/TLS Succeeds, HTTP/2/gRPC Over IPv6 Fails

**Hypothetical context:** `curl -6 https://api.example.com/health` returns HTTP 200 on the IPv6 edge, yet gRPC `Inventory/Get` on the same hostname reports `UNAVAILABLE`. IPv4 gRPC works. The IPv6 gateway enabled HTTPS, yet upstream gRPC routing/ALPN `h2` was misconfigured.

**Required evidence:**

- IPv6 TCP connect and TLS SNI/certificate pass;
- Negotiated ALPN protocol on the IPv6 edge;
- Request `/package.Inventory/Get`, `:authority`, deadline, and gRPC status/trailers;
- IPv6 edge selected upstream cluster, reset reason, backend logs;
- Compare the same gRPC method/metadata from IPv4 and IPv6 clients.

**Analysis:** AAAA and IPv6 transport can be completely healthy while L7 routing or `h2`/gRPC upstream fails. An HTTP GET health check on the edge does not exercise every RPC method. HTTP/2 status 200 is not sufficient for gRPC success if `grpc-status` is non-zero or the stream resets.

**Action:** Fix routing/protocol/ALPN or backend health on the **IPv6 edge branch** per logs and verify mTLS/trust at the right hop; do not withdraw all AAAAs or disable IPv6 when the fault is gateway config.

**Verification:** Real RPC returns status 0 and valid payload over IPv6, HTTP GET still passes, IPv4 has no regression, and streaming/timeouts/negative tests match contract.

## 27. Self-Check Exercises and Answers

### Exercise 1 — DNS AAAA and Routing

`dig AAAA api.example.com` returns `2001:db8:10::30`. Can you conclude users connect to HTTPS over IPv6 successfully?

**Answer:** No. AAAA is only a DNS answer. You still need valid source IPv6, forward/return routes, ND/ICMPv6, firewalls, TCP listener, TLS, and HTTP. Observe from a real client.

### Exercise 2 — Only Link-Local Address Present

A client has only `fe80::12` on Wi-Fi, while its resolver returns a website's global AAAA. Why might the client fail to use IPv6 Internet?

**Answer:** Link-local is scoped to a single link and cannot substitute for a global source/route to the Internet. Check assigned addresses/prefixes, RA/default route, and policy; do not blame the website just because AAAA is published.

### Exercise 3 — Global IPv6 Present, No Default Route

`ip -6 addr` shows a global address, yet `ip -6 route get <AAAA>` returns `Network is unreachable`. Next step?

**Answer:** Check default route, RAs, router advertisement lifetime, policy routing, namespace/VRF, and interface. There is no basis to troubleshoot the HTTPS endpoint while the host cannot select a route.

### Exercise 4 — Next-Hop Neighbor FAILED

Client has `default via fe80::1 dev eth0`, yet `ip -6 neigh` shows `fe80::1 FAILED`. What could this involve?

**Answer:** Neighbor Discovery/L2 failed to resolve the next hop; check NS/NA, router, switch/RA Guard/ND policy, and interface. A normal `STALE` neighbor is not synonymous with `FAILED`.

### Exercise 5 — Different Outcomes Across Families

Same URL: `curl -4` returns 200, `curl -6` hits TCP timeout. Can we assert DNS AAAA is wrong?

**Answer:** Not yet. AAAA may be right while IPv6 route/firewall/listener/return path is broken. Check remote IP, per-AAAA, bidirectional captures, and IPv6 policy; also check whether the client uses a proxy.

### Exercise 6 — Happy Eyeballs Masking a Fault

Browser returns HTTP 200; trace shows IPv6 attempt timed out and IPv4 connect succeeded. Can we report "IPv6 is healthy"?

**Answer:** No. Final HTTP succeeded over IPv4 via fallback while IPv6 failed. Monitor connect attempts by family and use IPv6-only synthetics.

### Exercise 7 — Traceroute Asterisks

`traceroute -6` shows `* * *` at hop 5, yet `curl -6` gets HTTP 200. Is hop 5 definitely broken?

**Answer:** No. Routers may not emit ICMP Time Exceeded or may rate-limit it. Traceroute is a secondary tool and never replaces end-to-end TCP/TLS/HTTP evidence.

### Exercise 8 — Ping and Policy

`ping -6` to the server gets no reply, while `curl -6` HTTPS succeeds. Is there a contradiction?

**Answer:** No. ICMP Echo may be filtered separately while TCP/443 is permitted. Separate Echo from ND/Packet Too Big and service health.

### Exercise 9 — AAAA Points to CDN

AAAA points to an IPv6 CDN, while the origin backend has only IPv4. Is this misconfigured?

**Answer:** Not automatically. A CDN can validly serve an IPv6 frontend and connect via IPv4 to the origin. Inspect gateway/backend routes/health hop-by-hop if errors occur.

### Exercise 10 — DNS64 Synthesis

An IPv6-only resolver returns AAAA for a name that only has A authoritatively. Does the server necessarily use native IPv6?

**Answer:** No. DNS64 may synthesize an AAAA in a NAT64 prefix, and NAT64 translates to IPv4. Check resolver, NAT64 flows, and application path.

### Exercise 11 — IPv4 Literal on IPv6-Only

An app hardcodes an IPv4 literal on an IPv6-only network with DNS64/NAT64 and fails. What reasons should be considered?

**Answer:** DNS64 affects only name queries; an app using an IPv4 literal bypasses synthetic AAAA generation. Check 464XLAT or IPv4-socket support in the network architecture rather than assuming NAT64 alone covers everything.

### Exercise 12 — IPv6 Listener

A service listens only on `0.0.0.0:443`, while AAAA points to the host's global IPv6. What needs verification?

**Answer:** Whether an IPv6/443 listener exists, `ss -lntp -6`, firewall, and TCP RST/timeout. Binding IPv4 wildcard does not guarantee IPv6, while `[::]` depends on `IPV6_V6ONLY`/OS.

### Exercise 13 — TCP Passes, TLS Fails

IPv6 TCP connect succeeds yet TLS reports a certificate hostname mismatch; IPv4 TLS is valid. Must the root cause be IPv6 routing?

**Answer:** No. Routing/TCP reached the peer; inspect the IPv6 edge/vhost SNI, certificate SAN/trust, and selected endpoint.

### Exercise 14 — IPv6 HTTPS 503

`curl -6` receives HTTP 503 at the edge, while `curl -4` gets 200. Does this mean IPv6 cannot reach the server?

**Answer:** It reached an HTTP responder via the IPv6 leg; the error is likely L7 gateway/backend/health. Correlate request ID, Host, selected upstream, and logs.

### Exercise 15 — Dual-Family Firewalls

A security group allows IPv4 TCP/443 but has no IPv6 allow rule, while DNS returns both A/AAAA. What behavior can occur?

**Answer:** IPv4 connects cleanly; IPv6 gets denied/times out. Check effective IPv6 policy, sources/destinations, and exact ports; never disable the entire firewall.

### Exercise 16 — Return Path

Client sends IPv6 SYN, server sees SYN and sends SYN-ACK, yet client sees no reply. What should be checked?

**Answer:** Return route, outbound filtering/firewall, asymmetry, stateful session tracking, and translation if any; capture both sides with matching tuples and UTC.

### Exercise 17 — Only Large Payloads Fail

IPv6 GET with small bodies works, large responses hang, and ICMPv6 Packet Too Big is blocked. How to remediate?

**Answer:** Verify PMTUD and ICMPv6 Type 2 policy for appropriate sources/destinations/zones, MTU/MSS, and path; fix the exact policy cleanly without blindly allowing all ICMPv6 or guessing MTUs.

### Exercise 18 — Multiple AAAAs

Resolver returns two AAAAs; one returns HTTP 200 and the other times out. Should all AAAAs for the domain be deleted?

**Answer:** Not by default. Isolate the specific endpoint/path, account for TTL/cache/IPv6-only clients; fix or canary-withdraw only the failing IP per approval while keeping healthy v6 targets.

### Exercise 19 — Testing IPv6 Through a Forward Proxy

`curl -6 https://api.example.com` from a client using a forward proxy succeeds. Does that prove the origin was reached over IPv6?

**Answer:** Not yet. `-6` may only pin the family to the proxy; the proxy might use IPv4 to the origin. Inspect proxy origin-connect logs or test appropriately via that endpoint.

### Exercise 20 — TTL and Long-Lived Connections

AAAA was updated 5 minutes ago, yet browsers still use old IPv4 connections and get 200. Did the DNS change fail to take effect?

**Answer:** Not yet. HTTP/2 pooling and DNS caches/DoH can keep old connections/addresses; test with a **new connection** using a verified resolver/IP without flushing/closing all production sessions.

### Exercise 21 — gRPC Status

IPv6 client reaches the edge, HTTP/2 status is 200, yet `grpc-status: 14`. Is it successful at the gRPC layer?

**Answer:** No. HTTP/2 headers indicate an edge/stream response, yet the RPC reports `UNAVAILABLE`. Check method/trailers/backend route/dependencies and ALPN `h2` at each hop.

### Exercise 22 — Temporary Address Changing the Source

A host has two global IPv6s—one stable, one temporary. An egress rule allows only one source IP. Why are failures intermittent?

**Answer:** Source-address selection may pick the temporary address for new connections, which is outside the allowlisted IP. Confirm actual source via sockets/captures and design rules around managed prefixes/identities rather than opening any/any.

## 28. IPv6 and Dual-Stack Investigation Report Template

~~~text
INCIDENT:
Ticket, UTC timestamp, window/traffic volume:
Hostname, URL/path/method, client/OS/SDK:
Verbatim error (DNS/TCP/TLS/HTTP/gRPC), rate/latency:
Source network, VPN, proxy, IPv6-only or dual-stack:
Any recent changes to DNS AAAA, RA, routers, BGP, firewalls, CDN?

DNS EVIDENCE:
Actual resolver (server / DoH / cache), vantage:
A, AAAA, CNAME chain, TTL, RCODE:
Authoritative vs. recursive differences?
Is DNS64/NAT64 used? Prefix/flow mapping:
Actual target IPs tested and socket-selected IPs:

CLIENT IPv6 EVIDENCE:
Interface/namespace, source IPv6 and scope/state/lifetime:
Default route, route get to each AAAA, policy rules:
RA/default-router lifetime, link-local next-hop:
ND neighbor entry, RS/RA/NS/NA where relevant:
Source-address selection (temporary/stable/ULA):
IPv4 route and control test from the same source:

TRANSPORT:
curl -4 exit/status/remote IP/timing:
curl -6 exit/status/remote IP/timing:
Per-AAAA --resolve test, preserving hostname/SNI:
PCAP at client/edge/server, tuple and timestamp:
SYN/SYN-ACK/ACK, ICMPv6 errors/PMTU, RST/timeouts:
IPv6 firewall rules/flow verdict, forward and return routes:
Forward proxy excluded or proxy origin family confirmed?

TLS / L7:
Frontend IPv6 VIP/listener, TLS SNI/SAN/trust:
ALPN, HTTP version, Host/:authority, route:
HTTP status/body or grpc-status/trailers:
CDN/edge selected backend/upstream, trace/request ID:
Is origin IPv4-only or dual-stack by architecture:
Application/dependency errors if network passed:

FALLBACK AND IMPACT:
Did the browser actually connect via IPv4 or IPv6?
Did IPv6 attempts fail followed by IPv4 fallback?
Are IPv6-only clients impacted separately?
How do ISPs/regions/zones/AAAAs differ?
Did connection pooling/caching prevent tests from opening new flows?

CONCLUSION / CHANGE:
First failing layer with direct evidence:
What remains unproven, remaining hypotheses:
Narrow change, owner, canary, and rollback:
Post-change IPv4 + IPv6 results and negative controls:
HTTP/gRPC business validation, p95/p99, fallback metrics:
Were sufficient source IPs/ISPs/peak hours/failure cycles verified?
~~~

**Sample satisfactory conclusion:** "Between 09:00–09:15 UTC, user resolvers on network X returned AAAA `2001:db8:10::30` and A `192.0.2.30`. Clients hold valid source IPv6 addresses yet lack a default route because Router Advertisements do not reach VLAN 20; `ip -6 route get` returns `Network is unreachable`. `curl -4` to the same URL returns HTTP 200, `curl -6` fails before TCP, and browsers fall back to IPv4 so many users still load the page. Available evidence isolates the fault to source-network/RA delivery, not the origin or DNS AAAA. After approved RA Guard adjustment on the valid router port, the default route appeared, next-hop ND stabilized, and `curl -6` returned HTTP 200 with no IPv4 regression."

## 29. Acceptance Checklist

- [ ] Read the exact lesson goal: diagnosing from DNS to application and separating control plane from dataplane.
- [ ] Confirmed A/AAAA/CNAME/TTL/RCODE using the resolver the client actually uses, not just a `dig` from a bastion.
- [ ] Checked differences across authoritative/recursive/cache/DoH/split DNS and DNS64 if applicable.
- [ ] Collected evidence of suitable source IPv6, scope/state, default route, and source-address selection on the right interface/namespace.
- [ ] Inspected Router Advertisement, ND neighbor/next-hop, and policy routing when route or L2 faults appeared.
- [ ] Checked both forward and return paths, NAT64/translation if present, without inferring end-to-end delivery from a route lookup.
- [ ] Ran `curl -4` and `curl -6` on the same URL, recording exit code, remote IP, TCP/TLS/HTTP outcome, source, and timing.
- [ ] For multiple AAAAs, tested each IP using a method preserving Host/SNI and TLS hostname verification.
- [ ] Did not treat browser HTTP 200 as proof of healthy IPv6 without knowing the real family or Happy Eyeballs fallback.
- [ ] Verified forward proxy/CDN/LB origin family rather than equating edge AAAA with origin IPv6.
- [ ] Checked IPv6 TCP listeners, IPv6 firewalls/ACLs, and protocol/port policies where needed.
- [ ] Did not rely on ping/traceroute alone; inspected ND/ICMPv6/PMTU when relevant.
- [ ] When capturing, used the right interface/namespace, 5-tuple, UTC, and at least two vantages to isolate packet loss.
- [ ] Did not decrypt TLS or log sensitive payloads outside authorization; limited PII in logs/traces.
- [ ] After TCP passed, evaluated SNI/SAN/cert, ALPN, HTTP Host/route, `grpc-status`, and backend logs.
- [ ] Segmented metrics by address family, AAAA IP, client ISP/region, IPv6-only/dual-stack, source prefix, and load.
- [ ] Separated mitigation (withdrawing/adjusting AAAA or failover) from root fix (route/RA/firewall/TLS/backend).
- [ ] Ensured all changes have owner, narrow scope, canary/rollback, and never disable IPv6 protections network-wide.
- [ ] Verified post-change end-to-end IPv6, zero IPv4 regression, passing negative controls, and reduced fallback metrics.
- [ ] Report clearly separates evidence-backed conclusions, unknowns, and observation over full failure cycles.

**Core principle:** **An AAAA record is a DNS address hint, not a certification of IPv6 routability.** To conclude an IPv6 path is truly usable, compare **the client's real resolver/AAAA, source address, RA/default route, Neighbor Discovery, forward/return paths, firewalls, TCP/TLS, and HTTP/gRPC**. Always test IPv4 and IPv6 independently on the same application, spot Happy Eyeballs effects, and record the real IP selected by the client. That way you fix the exact failing hop with evidence instead of guessing DNS record changes.
