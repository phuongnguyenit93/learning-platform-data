# Correlating Routing Tables, Interface Metrics, and Source Address Selection

## Learning Objectives

In the **Windows Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module, operators may encounter symptoms such as “Wi-Fi reaches the Internet, yet VPN cannot reach the internal network”, “both adapters have gateways, yet the app sends traffic over a different path”, “the firewall sees an unexpected source IP”, or “IPv4 works while IPv6 times out”. Accurate diagnosis requires distinguishing **the destination IP chosen by DNS/application**, **the route to that destination**, **route and interface metrics**, **source address**, and **the actual connection path**.

Windows can simultaneously run Ethernet, Wi-Fi, VPN, Hyper-V/WSL virtual interfaces, IPv4, and IPv6. Looking only at the lowest-metric row or a single IP on an adapter is **not enough** to determine the source/path a socket uses. This lesson guides targeted observation using `Get-NetRoute`, `Get-NetIPInterface`, `Get-NetIPAddress`, `Find-NetRoute`, `Test-NetConnection`, `route print`, and logs/packet captures to isolate faults **without editing configurations by guesswork**.

After this lesson, you will be able to:

1. Explain **longest-prefix match**, default routes, host/subnet routes, next hops, and on-link routes.
2. Combine `RouteMetric` with `InterfaceMetric` when evaluating candidate routes of the same specificity.
3. Read IPv4/IPv6 addresses, interface indexes, `AutomaticMetric`, `SkipAsSource`, and address states.
4. Use `Find-NetRoute -RemoteIPAddress` to verify expected route and source address, while understanding its limits.
5. Compare `Test-NetConnection` and `Get-NetTCPConnection` against the route table to separate predicted routes from real TCP flows.
6. Analyze VPN split/full tunnels, Wi-Fi/Ethernet, IPv6 default routes, DNS A/AAAA, and network compartments/virtualization.
7. Separate routing issues from DNS, TCP, TLS, HTTP/gRPC, and firewall/NAT issues.
8. Write a report with UTC timestamps, actual source/destination IPs, interface/metrics, and hypotheses needing further verification.

> **Principle:** **routes matching a longer prefix take precedence before normal metric comparison**. A small `RouteMetric` does not guarantee winning over a more specific route; a low-metric IPv4 default route does not by itself force an application to choose IPv4 over IPv6.

## 1. Five Distinct Decisions in a Single Connection

Suppose a Windows client calls `https://api.example.test/health`:

~~~text
Application needs to reach hostname
               |
               v
DNS/cache returns A/AAAA, client picks destination IP
               |
               v
IP route lookup -> route/prefix/ifIndex/next hop
               |
               v
Source address selection -> suitable local IP
               |
               v
TCP connection -> local IP:port / remote IP:443
               |
               v
TLS/SNI/certificate -> HTTP response or error
~~~

| Stage | Question | Evidence |
| --- | --- | --- |
| DNS | Which IP does the hostname return? | `Resolve-DnsName` and app logs |
| Path | Which route matches the destination? | `Get-NetRoute`, `Find-NetRoute` |
| Interface | Which adapter/index does the route use? | `Get-NetIPInterface`, `Get-NetAdapter` |
| Source | Which local IP is chosen? | `Find-NetRoute`, `Get-NetIPAddress`, socket |
| Connection | Which actual remote/local IPs does TCP use? | `Test-NetConnection`, `Get-NetTCPConnection` |
| Application | Did TLS/HTTP actually succeed? | cURL/TLS/HTTP logs and request ID |

DNS query output **may not match the browser's resolver/cache**. A browser may run Happy Eyeballs, reuse TCP connections, or use a proxy, making the actual remote address differ from the IP just printed in PowerShell.

## 2. Reading Route Table Fields

**Illustrative** route example:

~~~text
DestinationPrefix: 198.51.100.0/24
NextHop:           192.0.2.1
InterfaceIndex:    12
InterfaceAlias:    Ethernet
RouteMetric:       10
PolicyStore:       ActiveStore
~~~

- **DestinationPrefix**: destination network/host covered by the route.
- **PrefixLength**: number of prefix bits; IPv4 `/32` targets a single host, `/24` a subnet, and `/0` is the default route.
- **NextHop**: next router IP, or the corresponding representation for an on-link route without an L3 gateway.
- **InterfaceIndex** (`ifIndex`): key linking the route to adapter settings and source IPs.
- **InterfaceAlias**: human-readable name; can change if an adapter is recreated.
- **RouteMetric**: weight of the route entry itself.
- **InterfaceMetric**: weight of the IP interface, which must be read from `Get-NetIPInterface`.
- **PolicyStore**: configuration/route store scope; does not directly tell you which hops packets traversed.

### 2.1. Prefixes to recognize immediately

| Prefix | Role |
| --- | --- |
| `0.0.0.0/0` | IPv4 default route |
| `::/0` | IPv6 default route |
| `192.0.2.0/24` | IPv4 subnet/on-link depending on route |
| `198.51.100.20/32` | IPv4 host route |
| `2001:db8:20::/64` | IPv6 subnet route |
| `2001:db8:20::10/128` | IPv6 host route |

If a tool displays `NextHop` as `0.0.0.0` or `::` on an on-link route, that is **not a router IP `0.0.0.0`/`::` to ping**. Read its meaning as “on-link” along with the attached interface.

### 2.2. Active routes vs. persistent routes

Routes created by VPN, DHCP, Router Advertisements, or static config may **only be active while the interface is Up**. A persistent route is not guaranteed to be active; an active route can disappear when VPN disconnects. Record timestamp/`PolicyStore` before comparing.

~~~powershell
# Read-only, do not add or delete routes.
Get-NetRoute -PolicyStore ActiveStore
route print -4
route print -6
~~~

Do not inspect a route table hours after an incident and assert that exact state existed when the request failed.

## 3. Longest-Prefix Match: The First Precedence Rule

Suppose Windows has these simultaneously valid IPv4 routes:

| Prefix | Interface | Next hop | Hypothetical total metric |
| --- | --- | --- | ---: |
| `0.0.0.0/0` | Wi-Fi | `192.0.2.1` | 10 |
| `198.51.100.0/24` | VPN | `10.8.0.1` | 70 |
| `198.51.100.20/32` | Ethernet | `192.0.2.254` | 100 |

For destination `198.51.100.20`, the `/32` route is the most specific match and is normally preferred **even though metric 100 is higher than 10**. For destination `198.51.100.21`, the `/32` does not match, so the `/24` takes precedence over the `/0` default.

**There is no rule saying “the lowest-metric interface gets all traffic”.** Compare metrics **only after narrowing down matching candidate routes of competing prefix lengths**.

### 3.1. When prefix lengths match, total metric matters

Suppose two routes both cover `203.0.113.0/24`:

| Route | RouteMetric | InterfaceMetric | Reference total |
| --- | ---: | ---: | ---: |
| Ethernet | 10 | 20 | 30 |
| VPN | 5 | 45 | 50 |

In standard Windows routing behavior, **RouteMetric + InterfaceMetric** breaks ties among routes with the same prefix; Ethernet wins in this example because total 30 is lower than 50. Looking only at VPN's `RouteMetric` 5 while ignoring `InterfaceMetric` 45 leads to the wrong conclusion.

This is a **simplified model**. In practice, route state, interface state, policies, routing compartments, source constraints, and multipath/ECMP mechanisms also apply. When results look surprising, run `Find-NetRoute` for the **specific** destination rather than picking a route row by eye.

### 3.2. IPv4 and IPv6 metrics are not compared directly against each other

IPv4 `0.0.0.0/0` and IPv6 `::/0` belong to **two separate address families**. Whether a client tries A or AAAA first depends on DNS, source/destination address selection, and application Happy Eyeballs. Never conclude “IPv4 is used because its default metric 10 is lower than IPv6 metric 25”.

## 4. Distinguishing RouteMetric, InterfaceMetric, and AutomaticMetric

On Windows, `RouteMetric` is a property of the route itself; `InterfaceMetric` is a property of the interface for that address family. When `AutomaticMetric` is enabled, Windows can auto-calculate the interface metric from link/driver attributes and policy, **which does not guarantee it reflects actual measured WAN throughput**.

~~~powershell
# Interfaces and metrics per family.
Get-NetIPInterface |
    Select-Object InterfaceIndex, InterfaceAlias, AddressFamily, ConnectionState, AutomaticMetric, InterfaceMetric, NlMtu

# Default routes.
Get-NetRoute -AddressFamily IPv4 -DestinationPrefix "0.0.0.0/0"
Get-NetRoute -AddressFamily IPv6 -DestinationPrefix "::/0"

# Active route tables by family.
Get-NetRoute -AddressFamily IPv4 -PolicyStore ActiveStore
Get-NetRoute -AddressFamily IPv6 -PolicyStore ActiveStore
~~~

### 4.1. Metrics are not latency or packet loss

`InterfaceMetric=20` does not mean 20 ms RTT, 20 Mbps, or 20% packet loss. It is a route-selection weight. Virtual/VPN adapters can report link speeds vastly different from real tunnel bandwidth, so **automatic metrics are not a link-quality measurement**.

### 4.2. Be careful with the Metric column in route print

`route print` shows a `Metric` column in traditional table style, which may already reflect the combined path metric. `Get-NetRoute` displays `RouteMetric` separately, while `Get-NetIPInterface` displays `InterfaceMetric`. **Do not add `InterfaceMetric` a second time to a `Metric` figure already combined by the tool** as if computing the effective metric.

When reporting, always state **which command produced the metric**, and if summing, explicitly list both components.

### 4.3. Do not alter metrics just “to see if the app works”

`Set-NetIPInterface`, `Set-NetRoute`, and `route add/delete/change` can alter paths for VPN, RDP, SMB, DNS, HTTP, and other apps, risking loss of management access or egress policy violations. The first step must be **read-only inspection, preserving a baseline, and forming hypotheses**. Make changes only with owner sign-off, approval, canary testing, and rollback.

## 5. Verifying the Right Interface and ifIndex

~~~powershell
# Existing adapters, potentially including Wi-Fi, Ethernet, VPN.
Get-NetAdapter |
    Select-Object Name, InterfaceDescription, ifIndex, Status, LinkSpeed, MacAddress

# Virtual/hidden interfaces if needed and authorized to inspect.
Get-NetAdapter -IncludeHidden |
    Select-Object Name, ifIndex, Status, InterfaceDescription

# IP interface index and metric.
Get-NetIPInterface |
    Select-Object InterfaceIndex, InterfaceAlias, AddressFamily, ConnectionState, InterfaceMetric, AutomaticMetric, NlMtu
~~~

`InterfaceIndex` lets you correlate routes, IP interfaces, and addresses. **Aliases may look identical across displays, while `ifIndex` can change** after a VPN reconnect, driver update, or adapter recreation; never save an `ifIndex` for months and assume it still refers to the same interface.

### 5.1. Ethernet, Wi-Fi, VPN, vEthernet, and WSL

- Physical adapters carry LAN link speed, driver, IP, and gateway.
- VPNs may be tunnel interfaces with routes solely to internal prefixes (split tunnel) or a default route (full tunnel).
- Hyper-V `vEthernet` and WSL2/containers typically have on-link routes to virtual networks without automatically capturing all Internet traffic.
- Loopback `127.0.0.1`/`::1` is strictly local scope.
- An adapter with `Status=Up` does not mean your target destination will use it; a matching route must exist.

### 5.2. Network profile is a secondary signal, not route proof

~~~powershell
Get-NetConnectionProfile |
    Select-Object InterfaceIndex, InterfaceAlias, NetworkCategory, IPv4Connectivity, IPv6Connectivity
~~~

Network category can affect the firewall profile; `IPv4Connectivity`/`IPv6Connectivity` is the OS's connectivity assessment, **not proof that a specific TCP port is reachable** and not a substitute for `Find-NetRoute`.

## 6. Get-NetIPAddress: Available Source Addresses

~~~powershell
# IPv4 addresses and source-relevant attributes.
Get-NetIPAddress -AddressFamily IPv4 |
    Select-Object InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength, AddressState, SkipAsSource, PrefixOrigin, SuffixOrigin

# IPv6 may contain multiple temporary, deprecated, or link-local addresses.
Get-NetIPAddress -AddressFamily IPv6 |
    Select-Object InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength, AddressState, SkipAsSource, PrefixOrigin, SuffixOrigin, PreferredLifetime, ValidLifetime
~~~

An interface having multiple IPs does not mean the OS treats all of them equally for source selection. Inspect `AddressState`, scope, source selection policy, `SkipAsSource`, routes, and socket behavior.

### 6.1. AddressState

States such as `Preferred`, `Deprecated`, `Tentative`, and `Duplicate` have distinct operational meanings. A `Tentative` or `Duplicate` address cannot yet be used normally; `Deprecated` is generally not preferred for new outbound connections where applicable.

### 6.2. SkipAsSource

`SkipAsSource=True` signals Windows not to auto-select that address as source in applicable cases, and also affects DNS registration behavior. Still, an app explicitly calling `bind()` on an IP, different routes/policies, or a proxy can produce a different outcome.

~~~text
Ethernet ifIndex 12:
  192.0.2.40/24   Preferred, SkipAsSource=False
  192.0.2.41/24   Preferred, SkipAsSource=True

Destination 198.51.100.20 via Ethernet:
  Windows can pick 192.0.2.40 for an unbound socket.
  Do not generalize to every app without measuring the real local IP.
~~~

### 6.3. Link-local does not prove an Internet route

IPv4 `169.254.0.0/16` is typically APIPA/link-local when no usable IPv4 DHCP exists; IPv6 `fe80::/10` operates within link/interface scope. **Having IPv6 link-local does not mean IPv6 Internet works**, which requires an appropriate route and global source.

## 7. Find-NetRoute: Answering “Where Does a Specific Destination Go and With What Source?”

~~~powershell
# Route/source lookup only; sends no TCP/UDP traffic to the endpoint.
Find-NetRoute -RemoteIPAddress "198.51.100.20"

# For an IPv6 destination.
Find-NetRoute -RemoteIPAddress "2001:db8:20::10"
~~~

`Find-NetRoute` returns the matching route and local source in the PowerShell kernel/current routing context, with output structure varying by Windows version. Record the exact **route, next hop, interface, and source address** reported by the cmdlet.

### 7.1. When output differs from expectation

Check in order:

1. What is the real destination IP after DNS?
2. Which active route has the longest matching prefix?
3. If prefixes match, what are `RouteMetric` and `InterfaceMetric`?
4. Are the interface/next hop Up and is a usable source present?
5. What are `SkipAsSource`, `AddressState`, and the IPv4/IPv6 family?
6. Do VPN/virtual routes, compartments, app source binding, or proxies alter the context?

### 7.2. Limitations of Find-NetRoute

It represents the **expected choice**, not confirmation that the app actually transmitted packets to the server. Results can differ from the real socket if the app explicitly binds a local IP, uses another policy/routing compartment, runs in a container/WSL, uses a proxy, or routes changed between checks. Correlate with the real flow's local/remote IPs whenever possible.

## 8. Test-NetConnection: Route Diagnostics vs. TCP Connect

### 8.1. TCP connectivity (generates a small amount of traffic)

~~~powershell
# Test only against authorized endpoints/ports.
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName "198.51.100.20" -Port 443 -InformationLevel Detailed
~~~

Output may include `RemoteAddress`, `SourceAddress`, `InterfaceAlias`, and `TcpTestSucceeded`. Exact fields vary by Windows/PowerShell version.

- TCP connect success **does not prove** TLS certificate validity or HTTP 200.
- `PingSucceeded=False` does not negate TCP because ICMP Echo may be blocked.
- TCP connect failure does not automatically mean the route is wrong: the server may not be listening, a firewall may deny it, or SYN-ACK may fail to return.

### 8.2. Route diagnosis mode (not an application load test)

~~~powershell
# Query routing choice to destination IP.
Test-NetConnection -ComputerName "198.51.100.20" -DiagnoseRouting -InformationLevel Detailed
~~~

Some builds support constraining source/interface during diagnosis, so check syntax via `Get-Help Test-NetConnection -Full` on that host; parameter sets may disallow combining `-Port` with `-DiagnoseRouting`. Do not mistake a cmdlet parameter-set syntax error for a network timeout.

## 9. route print and netsh: Read-Only Tools for Cross-Checking

~~~powershell
# Traditional IPv4/IPv6 tables, including persistent info where present.
route print -4
route print -6

# IP interface index and metric via traditional CLI.
netsh interface ipv4 show interfaces
netsh interface ipv6 show interfaces

# IPv6 prefix policy; read-only.
netsh interface ipv6 show prefixpolicies
~~~

**IPv6 prefix policy** governs **source/destination address selection**, not an IP route entry to compare directly against `RouteMetric`. Do not use precedence/label in the IPv6 policy table to claim which AAAA Windows connected to without knowing the real socket.

**Strictly avoid during read-only diagnosis:** `route add/delete/change`, `New-NetRoute`, `Set-NetRoute`, `Set-NetIPInterface`, `netsh interface ipv6 set prefixpolicy`.

## 10. IPv4 Source Selection: Picking an Address Matching the Route

One interface can hold multiple IPv4 addresses; the OS must pick a source address matching the route for an outbound socket (unless the app bound a specific address).

~~~text
IfIndex 12, Ethernet:
  192.0.2.40/24   SkipAsSource=False
  192.0.2.41/24   SkipAsSource=True

Route:
  198.51.100.0/24 via 192.0.2.1 (Ethernet)

Without explicit bind:
  Expected source may be 192.0.2.40.
With explicit bind 192.0.2.41:
  Actual source may differ, or connect may fail.
~~~

Source IP is not **NextHop**: `192.0.2.1` is the router, not the client's source IP. On a VPN, the inner source IP may be the tunnel IP while outer encrypted packets use the Wi-Fi/Ethernet address.

If a destination firewall sees a different source IP than the local Windows IP, investigate **NAT/SNAT/VPN egress/proxy** before concluding Windows chose the wrong local source.

## 11. IPv6 Source Selection, Scope, and Temporary Addresses

IPv6 has multiple address types: global unicast, ULA `fc00::/7`, link-local `fe80::/10`, temporary/privacy, deprecated, and tentative. Source selection depends on scope, routes, prefix policies, and address state.

~~~powershell
Get-NetIPAddress -AddressFamily IPv6 |
    Select-Object InterfaceAlias, InterfaceIndex, IPAddress, AddressState, PrefixOrigin, SuffixOrigin, SkipAsSource

Get-NetRoute -AddressFamily IPv6 -DestinationPrefix "::/0"
netsh interface ipv6 show prefixpolicies
Find-NetRoute -RemoteIPAddress "2001:db8:20::10"
~~~

Having `::/0` does not prove an AAAA endpoint is reachable: you need a usable source, next-hop reachability, Neighbor Discovery, firewall allowance, and a return path. Windows may pick a temporary address as source, causing IPv6 source allowlists to behave unexpectedly.

**Never compare IPv4 default and IPv6 default metrics to guess which family wins.** Client DNS A/AAAA selection and Happy Eyeballs racing govern attempts; verify actual remote/local IPs and timestamps.

## 12. VPN Split Tunnel: Specific Prefixes Beat Default Routes

~~~text
Wi-Fi:
  0.0.0.0/0             via 192.0.2.1   total metric 15

Corporate VPN:
  10.20.0.0/16          via VPN         total metric 35
  198.51.100.0/24       via VPN         total metric 35

Destination 198.51.100.20 -> VPN /24
Destination 203.0.113.50  -> Wi-Fi default /0
~~~

Wi-Fi's metric 15 **does not override the VPN `/24` route** for that specific destination. A full-tunnel VPN may install an IPv4 default, IPv6 default, or both; a split-tunnel VPN injects only defined prefixes across the tunnel.

### 12.1. Cases to distinguish

- VPN has an IPv4 prefix route without a matching IPv6 route: A and AAAA can take two different paths.
- VPN changes DNS suffixes/resolvers: an internal hostname may resolve to a different destination IP than before VPN connected.
- VPN reconnects: routes and interface metrics change over time.
- Multiple default routes exist: not inherently an error; selection depends on prefixes and matching routes.
- VPN route exists yet the service port is closed or firewalled: correct route selection can still hit TCP timeouts.

Do not disconnect VPN or adjust metrics just “to test” without authorization, baseline, and assessment of enterprise access impact.

## 13. DNS A/AAAA: Confirm the Real Destination Address Before Checking Routes

A hostname can return multiple A and AAAA records, CNAMEs, or vary by resolver/VPN/CDN. When users report errors with a **hostname**, identify **which destination IP was actually attempted** before cross-checking routes.

~~~powershell
# Read-only DNS lookup via PowerShell's resolver.
Resolve-DnsName -Name "api.example.test" -Type A
Resolve-DnsName -Name "api.example.test" -Type AAAA

# Per-interface DNS servers, read-only.
Get-DnsClientServerAddress |
    Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, ServerAddresses

# Per-adapter DNS suffix when analyzing split DNS.
Get-DnsClient |
    Select-Object InterfaceAlias, InterfaceIndex, ConnectionSpecificSuffix
~~~

**Limitations:**

- `Resolve-DnsName` may not use the same cache, resolver, or DoH as a browser/app.
- A client may **try IPv6 then select IPv4** via Happy Eyeballs; DNS answer order is not SYN order.
- An app using a proxy may pass the hostname to the proxy so the **proxy resolves it**, not the client machine.
- CDNs return multiple addresses; one broken IPv6 backend does not prove every IPv6 backend is broken.
- If VPN changes the DNS resolver/suffix, a hostname can point to a **different IP**, shifting the route **without any metric change**.

### 13.1. Workflow for hostnames

1. Record hostname, URL, resolver used, A/AAAA, TTL, and UTC timestamp.
2. Record the **actual `RemoteAddress`** from TCP connections/app logs if available.
3. Run `Find-NetRoute` **for that remote IP**, rather than picking the first DNS IP arbitrarily.
4. If the remote IP differs from shell DNS output, check caching, split DNS policy, CDN, proxy, or connection reuse.

## 14. Get-NetTCPConnection: Confirming Real Socket Source and Remote IPs

`Find-NetRoute` shows expected selection; `Get-NetTCPConnection` inspects **live TCP sockets** in the TCP/IP stack queried by the cmdlet.

~~~powershell
# All established TCP connections (read-only).
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Narrow to flows with remote TCP port 443.
Get-NetTCPConnection -State Established |
    Where-Object { $_.RemotePort -eq 443 } |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

# PID learned from connection output; read process name only.
Get-Process -Id 2345 |
    Select-Object Id, ProcessName
~~~

Correlate the full flow 4-tuple (**source IP:port and destination IP:port**), process, and timestamp. Short-lived TCP connections may close between snapshots, so **not seeing a row does not prove a connection never occurred**.

### 14.1. Three sources about source IP mean different things

| Source | Answers | Does NOT answer |
| --- | --- | --- |
| `Get-NetIPAddress` | Which IPs exist on the host and their states | Which IP a socket used |
| `Find-NetRoute` | Expected path and source IP for a target | Whether the app binds or uses a proxy |
| `Get-NetTCPConnection` | Local IP of an existing TCP socket | Post-NAT source seen at an external firewall |
| Server/firewall log | Source IP actually observed at destination | Pre-NAT local source on the host |

For example, Windows shows local socket `192.0.2.40` while the partner firewall sees `203.0.113.80`. Check **SNAT/VPN egress/NAT gateway or proxy** before assuming Windows assigned `203.0.113.80` onto Ethernet.

### 14.2. An established socket can outlive route changes

VPN or interface states can change after a connection opens. A new route lookup after the event may not match the route taken by an earlier flow; the stack may retain state/cache and the app may need to reconnect. Timestamp both socket and route snapshots.

### 14.3. UDP and QUIC require different tools

~~~powershell
# UDP endpoints, read-only. No TCP State/handshake.
Get-NetUDPEndpoint |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

UDP endpoints do not show remote peers like normal TCP connections; QUIC/HTTP3 over UDP also uses connection IDs and its own congestion/retry handling. Do not search `Get-NetTCPConnection` for a QUIC connection and claim the browser is sending no traffic.

## 15. Proxies, Hyper-V, WSL, and Routing Compartments

### 15.1. HTTP proxies change the destination of the Windows connection

~~~text
Windows browser -- TCP to proxy:8080 --> Proxy P
                                            |
                                            v
                                  DNS + TCP to origin API:443
~~~

When an app uses an HTTP(S) proxy, **the destination Windows routes toward is the proxy IP**, not the origin's A/AAAA. The proxy resolves the hostname, picks IPv4/IPv6, and opens an independent connection.

If the browser receives HTTP 502/504, `Find-NetRoute` to the origin IP from the Windows client may be **unrelated to the failing flow**. Inspect proxy configuration, client→proxy TCP socket, proxy→upstream route, and request IDs in logs.

### 15.2. Hyper-V, WSL2, containers, and virtual switches

An app inside a VM/WSL2/container can have **its own route table** inside the guest/network namespace, while the Windows host sees `vEthernet`, vSwitches, and NAT. Host `Get-NetRoute` does not automatically reflect guest routes.

~~~text
Windows host
  Ethernet/Wi-Fi public route
  vEthernet virtual subnet
       |
       v
WSL2/VM/Container guest
  guest IP/source/routes
       |
       v
Host NAT, virtual switch, physical egress
~~~

To investigate, determine **whether the application process runs on the host or inside a guest**, inspect routes/sources in that context with the proper tools, and avoid confusing guest sources with host NAT egress.

### 15.3. Routing compartments and source constraints

Windows can maintain multiple **network compartments** for networking/virtualization. `Find-NetRoute` in the current shell does not always replicate the route table or source choice of a process in another compartment. If discrepancies appear, record host/guest/compartment, process ID, and actual connection tuple; avoid modifying the host default route when the fault lies inside a guest.

### 15.4. Full tunnel does not guarantee all traffic stays in one family

A VPN may set an IPv4 default route through the tunnel while IPv6 still goes over Wi-Fi, or vice versa. On dual-stack hostnames, browsers may pick the other family. Investigations must cover **DNS A/AAAA, IPv4/IPv6 defaults, source selection, and actual sockets**, not just VPN “Connected” status.

## 16. Multiple Default Gateways and Overlapping Specific Routes

Suppose Windows has:

~~~text
0.0.0.0/0   Ethernet   total metric 35
0.0.0.0/0   Wi-Fi      total metric 15
10.40.0.0/16 VPN       total metric 80
10.40.5.0/24 Ethernet  total metric 120
~~~

- Destination `8.8.8.8` (if only the two default routes match) may take Wi-Fi due to lower metric.
- Destination `10.40.7.10` may take VPN `/16`.
- Destination `10.40.5.20` may take Ethernet `/24` despite metric 120.

**These addresses illustrate routing logic only**, not an instruction to ping or access those IPs. Routes must be active and in the same context; real behavior also involves policies/caching/ECMP.

### 16.1. Equal metrics and ECMP

If multiple routes share identical prefix length and equivalent metrics, selection depends on how Windows handles equal-cost routes, flow hashing, interface state, and policies. **Never promise packets of a flow split evenly** across two NICs, and never treat print order as guaranteed route selection. Verify against the actual destination/connection.

### 16.2. On-link routes do not require a router gateway

An on-link subnet may show NextHop `0.0.0.0` or “On-link”. That denotes L3 forwarding **directly on the attached interface**, which still requires ARP (IPv4) or Neighbor Discovery (IPv6) to reach the next-hop or link-local peer.

If the route is right yet TCP times out, check neighbor resolution failures, VLAN/SSID isolation, switches, host firewalls, or missing server listeners.

### 16.3. Limited neighbor cache inspection

~~~powershell
# Neighbor cache on Windows; read-only.
Get-NetNeighbor -AddressFamily IPv4 |
    Select-Object InterfaceIndex, IPAddress, LinkLayerAddress, State

Get-NetNeighbor -AddressFamily IPv6 |
    Select-Object InterfaceIndex, IPAddress, LinkLayerAddress, State
~~~

A `Stale` entry does not automatically mean the link is down: neighbor caches cycle through normal states. Do not clear ARP/neighbor caches “to test” before recording a baseline; to observe actual ARP/ND on the wire, use an authorized packet capture.

## 17. Distinguishing Routing Faults from Firewall, TCP, TLS, and HTTP

| Symptom | Suspected layer | Distinguishing step |
| --- | --- | --- |
| `Find-NetRoute` finds no matching route | Routing/source | Active routes, gateway, interface Up |
| Destination matches VPN prefix, yet source is another interface | Route/source/compartment | Routes, `SkipAsSource`, binding, guest/proxy |
| Route right, TCP connect timeout | Firewall/network/listener/return path | `Test-NetConnection`, server listener, packet trace |
| TCP connect refused | Listener/RST/policy | Server port/process and RST origin |
| TCP connect succeeds, TLS verify failure | TLS | SNI, certificate, chain/trust store |
| TCP/TLS OK, HTTP 503/504 | Proxy/application | HTTP logs, request ID, upstream health |
| A works, AAAA times out | IPv6/DNS/route/ACL | Per-family route/source and IPv6 packet trace |
| DNS lookup returns different IP on VPN | Split DNS/resolver | A/AAAA, resolver, suffixes, routes to both IPs |
| Ping fails yet TCP OK | ICMP policy | Do not treat ping failure as TCP loss |
| API uses HTTP proxy | Client→proxy and proxy→origin | Route to proxy IP, upstream logs |

### 17.1. Ping is not TCP/HTTP proof

ICMP Echo may be blocked/rate-limited while TCP/443 works. Conversely, a successful ping to a router does not prove TLS/HTTP to the backend works. If active probing is needed, pick an authorized endpoint and bound duration/packet count.

### 17.2. TCP test success does not prove identical source in the application

`Test-NetConnection` creates a **PowerShell** test flow, which may differ from an application's bound source, VPN compartment, HTTP proxy, or browser Happy Eyeballs. Inspect the real app socket/logs instead of applying one tool's output to every client.

### 17.3. Route lookup does not check the return path

A valid outbound route to the server can still fail due to **return routing, asymmetric routing, NAT state, firewall rules, or MTU/PMTU**. If SYN leaves the client without a returning SYN-ACK, capture/inspect logs on both ends and evaluate capture health rather than immediately declaring “wrong metric”.

## 18. Eight-Step Read-First Diagnostic Workflow

### Step 1 — Record the original symptom

Document app, URL/hostname, port, source/destination IP if known, verbatim error code, UTC timestamp, client OS/PowerShell version, VPN state, affected user count, and proxy presence. HTTP 504 is completely different from “No route to host”.

### Step 2 — Record adapter states

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

Get-NetAdapter |
    Select-Object Name, ifIndex, Status, LinkSpeed

Get-NetIPInterface |
    Select-Object InterfaceIndex, InterfaceAlias, AddressFamily, AutomaticMetric, InterfaceMetric, ConnectionState
~~~

Goal is learning `ifIndex` and IP families; do not pick “the fastest card” from `LinkSpeed`.

### Step 3 — Record local IPs and source policies

~~~powershell
Get-NetIPAddress |
    Select-Object InterfaceIndex, InterfaceAlias, IPAddress, PrefixLength, AddressFamily, AddressState, SkipAsSource
~~~

Identify usable source IPs, IPv4 APIPA, IPv6 link-local, temporary addresses, and `SkipAsSource` flags.

### Step 4 — Confirm the exact destination

~~~powershell
Resolve-DnsName -Name "api.example.test" -Type A
Resolve-DnsName -Name "api.example.test" -Type AAAA
~~~

If the app uses its own proxy/DNS, rely on app logs/actual remote IP; never treat PowerShell DNS as the sole truth.

### Step 5 — Correlate routes + metrics

~~~powershell
Get-NetRoute -PolicyStore ActiveStore
Find-NetRoute -RemoteIPAddress "198.51.100.20"
~~~

Find the longest matching prefix, compare `RouteMetric` and `InterfaceMetric` when needed, and verify next hop and interface/source. Include `route print` when analyzing legacy Windows configs.

### Step 6 — Correlate real connections

~~~powershell
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
~~~

If only short-lived sockets occur and vanish, prefer logs or a **small, authorized** TCP connect probe. Never run mass port scans, throughput tests, or route edits to measure.

### Step 7 — Inspect upper layers and return path

If route/source match yet TCP times out, check firewalls, NAT, listeners, SYN/ACK, and return routing. If TCP works yet TLS/HTTP fails, check SNI/certificates/ALPN, proxies, and app logs. If only IPv6 fails, check IPv6 source/ND/PMTU/ACLs.

### Step 8 — Record verifiable conclusions

Separate **observations** (route + ifIndex + SourceAddress/RemoteAddress) from **hypotheses** (firewall drop, wrong app bind, tunnel policy). Only after approval propose route/metric changes with baseline, canary, and rollback.

## 19. Twelve Practice Scenarios with Solutions

### Scenario A — VPN /24 beats low-metric Wi-Fi default

~~~text
Wi-Fi:  0.0.0.0/0         total metric 10
VPN:    198.51.100.0/24  total metric 80
Dest:   198.51.100.20
~~~

**Answer/interpretation:** VPN `/24` is more specific than default `/0`, so it wins despite metric 80. Do not lower the VPN metric simply because 80 exceeds 10. Verify with `Find-NetRoute` and route state.

### Scenario B — Small RouteMetric yet large InterfaceMetric

~~~text
Same 203.0.113.0/24:
Ethernet RouteMetric=10, InterfaceMetric=20 => total 30
VPN      RouteMetric=5,  InterfaceMetric=45 => total 50
~~~

**Interpretation:** Ethernet wins in this tie of equal-prefix valid routes. Looking only at VPN `RouteMetric` 5 and concluding VPN wins is wrong. Record fields from each cmdlet.

### Scenario C — Two default gateways when Ethernet and Wi-Fi are connected

The host has `0.0.0.0/0` on both Ethernet and Wi-Fi; connections to a public IP shift paths when Ethernet is unplugged.

**Interpretation:** Interface states/route metrics can change, alongside source/routing context policies. Capture before/after snapshots, `Find-NetRoute`, real TCP local IPs, and app logs. Do not treat two default gateways as automatically broken.

### Scenario D — Unexpected source IP due to SkipAsSource

An Ethernet NIC has `192.0.2.40` (`SkipAsSource=False`) and `192.0.2.41` (`SkipAsSource=True`). A user insists all outbound traffic uses `.41` because `.41` was added last.

**Interpretation:** Addition order is not the source-selection rule. `SkipAsSource` guides unbound sockets to pick `.40`. Check `Find-NetRoute` and `Get-NetTCPConnection` for the real flow.

### Scenario E — Firewall sees a different IP than the Windows socket

Windows local socket shows `192.0.2.40`, while the destination firewall logs `203.0.113.80`.

**Interpretation:** SNAT/VPN/proxy egress sits in the middle. Do not conclude Windows bound the public IP. Correlate NAT mappings, egress logs, and routing paths.

### Scenario F — IPv6 has only link-local

The host has `fe80::` but no usable IPv6 default/global source. DNS AAAA exists and `Find-NetRoute` for the IPv6 target finds no suitable path.

**Interpretation:** Having IPv6 link-local does not mean IPv6 Internet works. Inspect RA/default routes, global/ULA addresses, and VPN/IPv6 policies; do not disable IPv6 automatically.

### Scenario G — IPv4 and IPv6 take different egresses

VPN pushes IPv4 routes while IPv6 `::/0` leaves over ISP/Wi-Fi. An API publishes both A/AAAA; only some browsers fail.

**Interpretation:** Identify which remote IP the browser tries/selects, inspect routes/sources **per family**, Happy Eyeballs, and firewall policies. Never compare IPv4 vs. IPv6 metrics directly to predict the winner.

### Scenario H — Host route /32 overrides VPN subnet

VPN pushes `198.51.100.0/24`, yet a host route `198.51.100.20/32` points to Ethernet. Only `.20` takes the wrong path while `.21`/`.22` traverse VPN.

**Interpretation:** Host route `/32` is more specific than `/24`. Verify the route owner, policy, and config history; do not delete it immediately in case it serves an intentional purpose.

### Scenario I — Route right, port 443 times out

`Find-NetRoute` selects the expected VPN interface and source, yet `Test-NetConnection -Port 443` fails.

**Interpretation:** Valid route lookup does not prove TCP connects. Check server listener, firewall/ACL, NAT state, SYN-ACK return path, VPN MTU, or endpoint availability. Do not alter metrics.

### Scenario J — TCP succeeds yet TLS reports certificate mismatch

The TCP socket establishes from the expected local source, yet cURL reports `certificate subject name mismatch`.

**Interpretation:** Shift investigation to TLS SNI/certificate SAN/chain/CDN routing. Do not modify source selection to fix a certificate error unless evidence shows a per-family endpoint IP/TLS mismatch.

### Scenario K — WSL2 uses a different address than the host

Windows host `Find-NetRoute` expects Wi-Fi source `192.0.2.40`, whereas the app inside WSL2 uses a guest source on the virtual subnet behind NAT.

**Interpretation:** Host route lookup does not replace guest routing/source, and public egress may be NATed. Inspect the right guest/container context, vEthernet/WSL integration, and remote logs.

### Scenario L — HTTP proxy changes the destination to look up

The browser uses proxy `proxy.example.test:8080`, while origin DNS A=`198.51.100.20`. An investigator runs route lookup to the origin and claims the browser uses VPN, whereas the TCP socket actually goes to the proxy IP on Ethernet.

**Interpretation:** With a proxy, client-side routing uses the **proxy destination**, not the origin. Check proxy config/connections and upstream routing/logs to explain HTTP 502/504.

## 20. Sample Lab Exercise: Collecting Evidence Without Modifying Routes

Suppose a user reports: “Only when VPN is on, `api.example.test` is slow/times out.”

**Ordered observation sequence:**

~~~powershell
# 1) Timestamp.
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# 2) Interface states/metrics.
Get-NetIPInterface |
    Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, AutomaticMetric, InterfaceMetric, ConnectionState

# 3) Local IPs with source flags.
Get-NetIPAddress |
    Select-Object InterfaceIndex, IPAddress, AddressFamily, PrefixLength, AddressState, SkipAsSource

# 4) DNS answers (may differ from app resolver).
Resolve-DnsName -Name "api.example.test" -Type A
Resolve-DnsName -Name "api.example.test" -Type AAAA

# 5) Active routes.
Get-NetRoute -PolicyStore ActiveStore

# 6) Route/source lookup for the actual IP from app or DNS.
Find-NetRoute -RemoteIPAddress "198.51.100.20"

# 7) Existing TCP sockets.
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
~~~

You do not need to run every step if an earlier step answers enough; the aim is comparing **before/after VPN** or **failing client vs. healthy client** without disconnecting VPN on a production host unless authorized.

### 20.1. Small TCP probe after capturing a sufficient baseline

~~~powershell
# Only after authorized to probe the exact endpoint.
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed
~~~

Compare `RemoteAddress` and `SourceAddress` against `Find-NetRoute`, and note `TcpTestSucceeded`. If TCP succeeds yet users still get HTTP errors, inspect request/TLS logs rather than tweaking routing.

### 20.2. cURL to distinguish IP families and HTTP when available

Windows PowerShell 5.1 aliases `curl` to `Invoke-WebRequest`; call `curl.exe` when real cURL is needed and verify the binary with `curl.exe --version`.

~~~powershell
# Read-only/GET on an authorized URL with strict timeouts.
curl.exe -4 --silent --show-error --output NUL --connect-timeout 4 --max-time 10 --write-out "family=v4 local=%{local_ip} remote=%{remote_ip} http=%{http_code} total=%{time_total}\n" "https://api.example.test/health"

curl.exe -6 --silent --show-error --output NUL --connect-timeout 4 --max-time 10 --write-out "family=v6 local=%{local_ip} remote=%{remote_ip} http=%{http_code} total=%{time_total}\n" "https://api.example.test/health"
~~~

**Warning:** Hostname examples are for documentation; replace with authorized URLs/endpoints. `curl -4/-6` measures cURL's path, not identical browser behavior. If an HTTP proxy is configured, TCP source/remote IPs may reflect the proxy. Never pass `-k`/`--insecure` to skip TLS certificate validation, as it weakens security and hides certificate defects.

### 20.3. If packet capture is still required

Capture only when needed to confirm **SYN/SYN-ACK, ICMP, Neighbor Discovery, TCP RST, or return path** on a specific interface. Use organization-approved tools like Wireshark/Npcap or Windows tracing per procedure, bounding duration/filters/size and protecting secrets. **A PCAP missing packets does not prove the packets never existed** if the NIC/collector dropped them; record capture health.

## 21. Route/Source Investigation Report Template

~~~text
Incident ID / investigator:
UTC timestamp and failure window:
Client Windows version, PowerShell version:
Application, URL/RPC, verbatim error, request ID:
VPN state, proxy state, WSL/VM/container context:
Returned DNS A/AAAA, resolver, TTL/cache if known:
Actual destination IP app connected/attempted:
Address family IPv4/IPv6:
Interface alias/index, adapter state/link speed:
Matching active routes (prefix, NextHop, RouteMetric):
Corresponding InterfaceMetric and AutomaticMetric:
Longest matching prefix route:
Equal-prefix routes and total metric if applicable:
Find-NetRoute selected route/source:
Get-NetIPAddress local IP, state, SkipAsSource:
Get-NetTCPConnection local/remote 4-tuple:
Explicit app source bind or proxy if any:
Source IP observed by server/firewall after SNAT:
Test-NetConnection TCP result and SourceAddress:
TLS/HTTP/gRPC result and timing:
Network compartment/NAT/VPN mapping:
Neighbor resolution, firewall/route/packet counters:
Snapshots T0/T1 and variables that changed between them:
Observations E1/E2/E3 with timestamps and sources:
Competing hypotheses H1/H2:
Safe read-only test separating hypotheses:
Proposed change (if needed), owner/canary/rollback:
Evidence-based conclusion and what remains unproven:
~~~

### 21.1. Example of an evidence-based conclusion

> During 02:10–02:13 UTC, Windows client C had an IPv4 default route via Wi-Fi with total metric 15 and a `198.51.100.0/24` route via VPN with total metric 35. The API destination is `198.51.100.20`, so `Find-NetRoute` selects VPN `/24` because its prefix is more specific. The expected source belongs to the VPN; the TCP probe to :443 failed to complete within the timeout. These facts **show route selection was not overridden by the Wi-Fi default**, yet do not determine the cause of the TCP timeout. Next step is inspecting VPN firewall, return route, and endpoint listener/capture without guessing metric edits.

The report **does not claim “VPN broke TCP”** based only on a route lookup and connect timeout; additional evidence is needed for the failing hop.

## 22. Self-Assessment Exercises with Answers

### Exercise 1 — Does a low metric beat a longer prefix?

Wi-Fi default `0.0.0.0/0` has metric 10; VPN `198.51.100.0/24` has metric 80. Which route takes precedence for destination `198.51.100.20`?

**Answer:** VPN `/24` because it is more specific than default `/0`, assuming the route is valid and in the same routing context.

### Exercise 2 — Two routes with the same prefix

For `203.0.113.0/24`, Ethernet has RouteMetric 10 + InterfaceMetric 20; VPN has RouteMetric 5 + InterfaceMetric 45. Which route typically takes precedence?

**Answer:** Ethernet, total metric 30 vs. 50 in the normal model when both are valid.

### Exercise 3 — RouteMetric and the Metric column in route print

Should you take Metric printed by `route print` and add `InterfaceMetric` a second time?

**Answer:** Not automatically. Understand how the tool's column is aggregated; `Get-NetRoute` uses `RouteMetric` separately, and `Get-NetIPInterface` reports `InterfaceMetric`.

### Exercise 4 — First IP in Get-NetIPAddress

A host has `192.0.2.40` and `192.0.2.41`; can you tell the outbound source from display order alone?

**Answer:** No. Check `AddressState`, `SkipAsSource`, route/source selection, and real sockets/app binds.

### Exercise 5 — Does Find-NetRoute send a TCP SYN?

Does `Find-NetRoute -RemoteIPAddress 198.51.100.20` prove TCP/443 to the target is open?

**Answer:** No. It performs a route/source lookup in context and does not test TCP listeners.

### Exercise 6 — TCP test succeeds yet HTTPS fails

`TcpTestSucceeded=True` while cURL reports a certificate mismatch. Should you adjust route metrics immediately?

**Answer:** No. TCP connected; investigate TLS SNI/certificates/endpoint config.

### Exercise 7 — Source IP after NAT

Windows local socket source is `192.0.2.40`, while the partner firewall sees `203.0.113.80`. Did Windows change the NIC's source IP by itself?

**Answer:** No evidence of that. NAT/SNAT, VPN egress, or an intervening proxy may translate the source.

### Exercise 8 — Is IPv6 fe80 enough to reach the Internet?

A host has `fe80::` but no usable global IPv6 route. Can you say it has IPv6 Internet?

**Answer:** No. Link-local differs from global routing; an appropriate source/route/ND is needed.

### Exercise 9 — Comparing metrics across two default routes of different families

IPv4 default metric is 10, IPv6 default metric is 25. Will the browser definitely use IPv4 when both A and AAAA exist?

**Answer:** No. Client address selection, Happy Eyeballs, DNS/cache, and source suitability determine attempts and winners.

### Exercise 10 — VPN split tunnel

Wi-Fi has default route metric 5, VPN has subnet `10.20.0.0/16` metric 70. Which route does destination `10.20.3.4` take?

**Answer:** VPN `/16` because it is more specific, assuming active/valid.

### Exercise 11 — Host route override

VPN has `198.51.100.0/24`, yet Ethernet has `198.51.100.20/32`. Why does only `.20` take a different path?

**Answer:** Host route `/32` beats `/24` specifically for `.20`.

### Exercise 12 — App uses an HTTP proxy

The browser opens TCP to a proxy rather than directly to the origin. Which IP should you look up for client-side routing?

**Answer:** The proxy IP the client actually connects to. Proxy→origin routing must be inspected on the proxy or corresponding infrastructure logs.

### Exercise 13 — WSL2 and host

A WSL2 app shows a different source than host `Find-NetRoute` suggests. Is the Windows host definitely picking the wrong route?

**Answer:** No. Guest network namespaces/virtual interfaces/NAT have a separate context; observe where the app actually runs.

### Exercise 14 — Route right yet TCP times out

`Find-NetRoute` selects the right VPN, yet TCP/443 times out. Have you proven the metric is wrong?

**Answer:** Not yet. Check listeners, ACLs/firewalls, SYN/SYN-ACK packets, NAT/return routes, and the endpoint.

### Exercise 15 — Neighbor state Stale

`Get-NetNeighbor` shows State `Stale`. Can you call the link down?

**Answer:** No. `Stale` can be a normal cache state; inspect link/ARP/ND traffic and connectivity evidence.

### Exercise 16 — Choosing the least disruptive approach

When a user reports a wrong VPN route, should you prefer (a) deleting the default route and retrying; or (b) saving `Get-NetRoute`, `Get-NetIPInterface`, `Find-NetRoute`, source IPs, and logs?

**Answer:** (b). Read-only commands preserve the baseline and separate hypotheses without dropping connections or disrupting traffic.

## 23. Checklist Before Modifying Routes or Interface Metrics

- [ ] Recorded symptom, URL/IP, port, verbatim error, and UTC timestamp.
- [ ] Identified which host/VM/container/compartment runs the application.
- [ ] Recorded A/AAAA and actual remote IP rather than guessing the first DNS IP.
- [ ] Separated the IPv4 route table from the IPv6 route table.
- [ ] Found the **longest matching prefix** before comparing metrics.
- [ ] Separated `RouteMetric`, `InterfaceMetric`, and checked whether `AutomaticMetric` is enabled.
- [ ] Avoided double-counting metrics when reading `route print`.
- [ ] Matched interface aliases with `ifIndex` at the exact time of measurement.
- [ ] Verified active/virtual/VPN interfaces and usable source IPs.
- [ ] Checked `AddressState`, `SkipAsSource`, and multiple IPv4/IPv6 addresses.
- [ ] Did not treat IPv6 link-local as proof of IPv6 Internet.
- [ ] Used `Find-NetRoute` for the exact destination IP.
- [ ] Accounted for route-lookup limits if the app uses custom source binding, proxies, or compartments.
- [ ] Compared local/remote IPs of real TCP sockets where possible.
- [ ] Did not equate `TcpTestSucceeded=True` with TLS/HTTP success.
- [ ] Considered VPN split/full tunnels, pushed routes, and split-horizon DNS.
- [ ] Considered vEthernet/WSL/NAT and guest routing contexts.
- [ ] Checked on-link ARP/ND, firewalls/ACLs, return paths, and server listeners when TCP fails.
- [ ] Did not claim router packet drops solely from a PCAP missing packets; checked capture health.
- [ ] Did not run `Set-NetIPInterface`, `New-NetRoute`, `route delete`, stack resets, or disable IPv6 to test.
- [ ] Obtained owner/approval/baseline/canary/rollback if changes are proposed.
- [ ] Conclusion explicitly documents route, metric, interface, source IP, destination, timestamp, and unproven items.

**Lesson conclusion:** When **correlating routing tables, interface metrics, and source address selection** on Windows, start with the **real destination IP**, locate the **longest-prefix matching route**, and only then weigh `RouteMetric` plus `InterfaceMetric` among equivalent paths. Source IPs are also governed by usable address state, `SkipAsSource`, IPv4/IPv6 policies, and application bindings; VPNs, proxies, NAT, and Hyper-V/WSL introduce additional routing contexts. A reliable conclusion pairs `Get-NetRoute`, `Get-NetIPInterface`, `Get-NetIPAddress`, and `Find-NetRoute` with **real TCP flows/logs**, and never changes routes or metrics before proving the failing hop.
