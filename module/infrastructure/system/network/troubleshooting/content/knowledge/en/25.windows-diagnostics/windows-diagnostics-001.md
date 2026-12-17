# Inspecting Addresses, Gateways, DNS, and the Active Adapter

## Learning Objectives

After completing this lesson, learners will be able to:

- Identify **the adapter actually serving a specific connection** on Windows when Ethernet, Wi-Fi, VPN, Hyper-V, WSL, and virtual adapters are present simultaneously.
- Read IPv4/IPv6 addresses, prefix/subnet masks, DHCP/SLAAC/static assignment sources, default gateways, DNS servers, interface indexes, and address states.
- Explain how Windows selects routes using **longest-prefix match**, metrics, and interfaces, then verify the source address and next hop instead of guessing from an adapter being Up.
- Distinguish DNS configured on an adapter from **the actual DNS resolver** used by Windows, VPN, NRPT, a proxy, or an application.
- Use PowerShell, Command Prompt, packet captures, and logs to distinguish DNS errors, missing routes, gateway issues, TCP, TLS, and HTTP failures.
- Compile source–destination–protocol–port–timestamp evidence and propose the next diagnostic test **without resetting the network or modifying DNS/routes by guesswork**.

This lesson belongs to the **Windows Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module. Module scope: practice a structured workflow to find network root causes from symptoms/impact scope across DNS, IP, routing, TCP, TLS, and HTTP using measurements, packet captures, and logs.

> **Controlled examples:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation address blocks. `api.example.test` and `intranet.corp.example.test` are hypothetical FQDNs. When practicing, only use authorized real targets; do not probe documentation addresses as if they were live services.

## 1. Why You Cannot Just Ask “Is the Machine Using Wi-Fi or Ethernet?”

A Windows laptop may simultaneously display:

~~~text
Windows laptop
├── Ethernet              192.0.2.47/24     GW 192.0.2.1
├── Wi-Fi                 198.51.100.27/24  GW 198.51.100.1
├── VPN A                 10.80.7.12/32     Route 10.40.0.0/16
├── vEthernet (Hyper-V)   172.20.16.1/20    Virtual network
└── IPv6                  fe80::... + GUA/ULA on some NICs
~~~

Both Ethernet and Wi-Fi may be `Up`, yet connections to `203.0.113.20` can go over Ethernet while connections to `10.40.5.20` traverse the VPN. A browser using a proxy may only connect to the proxy, and the proxy sends TCP to the origin. Therefore, **a connected status or a configured IP address does not tell you the actual path an application took**.

You must answer four independent questions:

1. **Which adapters exist and still have link?** `Get-NetAdapter`.
2. **Which addresses, gateways, and DNS servers are attached to each adapter?** `Get-NetIPConfiguration`, `Get-NetIPAddress`, `Get-DnsClientServerAddress`.
3. **For a specific destination IP, which adapter/source/next hop is the route expected to select?** `Get-NetRoute`, `Find-NetRoute`, `Test-NetConnection`.
4. **Which local IP and remote IP did the actual socket/application select?** `Get-NetTCPConnection`, application/proxy logs, and packet captures when authorized.

~~~text
FQDN -> DNS policy/cache -> A/AAAA -> Destination IP chosen by app
                                           |
                                           v
                           Route + source IP + adapter
                                           |
                                           v
                          ARP/ND + gateway + TCP/UDP
                                           |
                                           v
                                    TLS / HTTP / gRPC
~~~

If DNS resolves correctly but TCP cannot route, changing DNS will not solve the problem. If TCP connects but HTTP returns 403, the IP/TCP layers have succeeded through at least several steps; shift focus to authentication, WAF, and the application.

## 2. Standardizing Symptoms and Scope Before Measuring

Instead of writing “VPN is broken” or “machine has no internet”, state clearly:

> “From 10:23–10:26 on a Windows laptop with Ethernet and VPN A enabled, `https://intranet.corp.example.test:443/health` hit a connect timeout. Need to verify DNS A/AAAA, route/source/interface, and TCP SYN to the real destination. Whether other machines on the same VPN work is not yet verified.”

| Information | Example value | Purpose |
| --- | --- | --- |
| Host and user context | `win-client-07` | Know the actual session/VPN profile. |
| Expected source | `10.80.7.12` or unverified | Do not infer source just because VPN is Up. |
| Destination name | `intranet.corp.example.test` | Check resolver/suffix/NRPT. |
| Destination IP | `10.40.5.20` | Check route to a specific IP. |
| Protocol and port | TCP/443 | Do not confuse HTTP with ICMP ping. |
| Timestamp | `2026-12-08T10:23:00+07:00` | Correlate VPN/Windows/server logs. |
| Error | Timeout, refused, DNS NXDOMAIN, TLS, HTTP 502... | Indicates which layer to analyze. |
| Scope | One host / one SSID / one VPN pool? | Isolate an individual endpoint issue vs. shared network issue. |

Also run **a contemporaneous control test to a known-good destination** when authorized. Do not use configuration screenshots taken after reconnecting as definitive proof of the pre-reconnect state.

**The commands in this lesson are primarily read-only.** Do not automatically run `ipconfig /release`, `ipconfig /renew`, `ipconfig /flushdns`, `netsh winsock reset`, `route add`, `Set-NetIPInterface`, or `Set-DnsClientServerAddress` as “standard steps”: they mutate state, can destroy evidence, or drop VPN/active sessions. If changes are needed, they require an owner, approval, a baseline, and a rollback plan.

## 3. Listing Adapters, Indexes, and Connection States

### 3.1. PowerShell: visible and hidden adapters

~~~powershell
Get-Date -Format o
Get-NetAdapter | Sort-Object ifIndex | Select-Object Name,InterfaceDescription,ifIndex,Status,LinkSpeed,MacAddress
~~~

Hypothetical example:

~~~text
Name                  ifIndex    Status    LinkSpeed
Ethernet                 7       Up        1 Gbps
Wi-Fi                   14       Up        866 Mbps
VPN A                   28       Up        1 Gbps (virtual)
vEthernet (Default)      36       Up        10 Gbps (virtual)
~~~

The `LinkSpeed` of a VPN or virtual adapter can be a driver-advertised value, **not the end-to-end VPN throughput**. `Status=Up` means the driver/interface is Up, not a guarantee of appropriate DNS/route/gateway configuration.

When you need to find interfaces omitted from the default list:

~~~powershell
Get-NetAdapter -IncludeHidden | Select-Object Name,InterfaceDescription,ifIndex,Status
~~~

Names like `Ethernet` or `Wi-Fi` are host-local aliases; they may differ across machines. `ifIndex` links route and IP data to an interface, but it is a **local identifier** that can change when an adapter is reinstalled. Never copy an index from another host.

### 3.2. Network connection profile

~~~powershell
Get-NetConnectionProfile | Select-Object InterfaceAlias,InterfaceIndex,NetworkCategory,IPv4Connectivity,IPv6Connectivity
~~~

`NetworkCategory` (Public/Private/DomainAuthenticated...) can affect the firewall profile. `IPv4Connectivity`/`IPv6Connectivity` is Windows's own assessment and does not prove TLS/HTTP to a specific endpoint works. Windows's connectivity-check endpoint may be blocked by a firewall while internal services remain reachable.

### 3.3. Command Prompt: ipconfig /all

~~~cmd
ipconfig /all
~~~

Under **each adapter**, look for: Description, Physical Address, Media State, DHCP Enabled, IPv4/IPv6 Address, Subnet Mask, Prefix, Default Gateway, DNS Servers, Connection-specific DNS Suffix, DHCP Server, and Lease Obtained/Expires timestamps if present.

**Pitfall:** Output may include virtual, VPN, Bluetooth, or disconnected adapters. The first DNS server printed in the overall output is **not guaranteed** to be the DNS server Windows uses for the failing hostname. Always record the interface name alongside it and evaluate policy.

## 4. Inspecting IPv4/IPv6 Addresses and Prefixes

### 4.1. Get-NetIPConfiguration

~~~powershell
Get-NetIPConfiguration -All
Get-NetIPConfiguration -InterfaceAlias "Ethernet"
Get-NetIPConfiguration -InterfaceAlias "VPN A"
~~~

Pay attention to `IPv4Address`, `IPv6Address`, `IPv4DefaultGateway`, `IPv6DefaultGateway`, `DNSServer`, and `InterfaceAlias`/`InterfaceIndex`. A point-to-point VPN adapter may have a `/32` IP and not necessarily display a gateway like Ethernet; routes installed by the VPN client can still be valid.

### 4.2. Assignment source and address state details

~~~powershell
Get-NetIPAddress | Sort-Object InterfaceIndex,AddressFamily,IPAddress | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,IPAddress,PrefixLength,PrefixOrigin,SuffixOrigin,AddressState,ValidLifetime,PreferredLifetime
~~~

| Field | Interpretation |
| --- | --- |
| `IPAddress`, `PrefixLength` | IPv4/IPv6 address and prefix assigned to the interface. |
| `InterfaceAlias`, `InterfaceIndex` | Which adapter holds the address. |
| `PrefixOrigin`, `SuffixOrigin` | Source of prefix/identifier info: static, DHCP, RA... per OS. |
| `AddressState` | May be preferred/tentative/deprecated/duplicate depending on state. |
| `ValidLifetime` / `PreferredLifetime` | Remaining valid/preferred lifetime of the address, especially for IPv6. |

A machine can have multiple IPs on one adapter; a `Preferred` address **does not guarantee** an application selects it. Source IP selection also depends on destination, route, source address policy, socket binding, proxy, and compartment.

### 4.3. Prefixes determine on-link vs. routed

~~~text
Client:          192.0.2.47/24
Default GW:      192.0.2.1
Peer on /24:     192.0.2.80
Server off /24:  198.51.100.20
~~~

For `192.0.2.80` on the same prefix, the host can ARP to send directly; for `198.51.100.20`, an off-prefix route (default or specific route) is required. An incorrect prefix can cause Windows to treat an off-link server as on-link and ARP in the wrong direction. **Do not change the mask yourself** without checking the subnet/DHCP design.

### 4.4. IPv4 169.254 and DHCP

Example:

~~~text
Autoconfiguration IPv4 Address : 169.254.72.19
Subnet Mask                  : 255.255.0.0
Default Gateway              : (empty)
~~~

`169.254.0.0/16` is IPv4 link-local/APIPA. In many enterprise networks it suggests the host did not receive a DHCP lease when DHCP was expected; however, it can also be used **intentionally on a link**. You must check `DHCP Enabled`, lease history, DHCP server/relay, VLAN/SSID/link-state, logs, and compare against a host on the same segment. Do not assume “DHCP server is down” solely from a single APIPA address.

Do not rush to run `ipconfig /release` and `/renew`: they can clear the current IP, drop active sessions, and mask the previous failure state.

### 4.5. IPv6 link-local, ULA, GUA, and loopback

| Prefix | Meaning | When diagnosing |
| --- | --- | --- |
| `127.0.0.1` / `::1` | Loopback | Applies only to the local host itself. |
| `169.254.0.0/16` | IPv4 link-local | Not routed IPv4 via a normal gateway. |
| `fe80::/10` | IPv6 link-local | Link-scoped only; multi-NIC hosts require zone/interface. |
| `fc00::/7` (commonly `fd...`) | IPv6 ULA | Internally routable, not a public Internet address. |
| IPv6 GUA | Documentation example `2001:db8:10:20::47` | Having an address does not prove a default route/return path exists. |

IPv6 link-local can be auto-generated on an adapter, which does not mean outbound routed IPv6 is working. Some environments use IPv6 temporary/privacy addresses; the source IP of new connections can change as lifetimes/policies rotate.

## 5. Inspecting Gateways, Routes, and Metrics

### 5.1. Listing IPv4/IPv6 routes

~~~powershell
Get-NetRoute -AddressFamily IPv4 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
Get-NetRoute -AddressFamily IPv6 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
~~~

Command Prompt:

~~~cmd
route print -4
route print -6
~~~

Meaning:

- `DestinationPrefix=0.0.0.0/0` or `::/0` is the default route for that IP family.
- A specific route to a prefix can go through a VPN even when the default route uses Ethernet.
- `NextHop` is the router/gateway or OS representation of on-link.
- `InterfaceIndex`/`InterfaceAlias` identifies the associated adapter.
- `RouteMetric` is one input to path selection, not the sole number.

### 5.2. Longest-prefix match precedes default metric

Suppose:

~~~text
DestinationPrefix    NextHop         Adapter     RouteMetric
0.0.0.0/0            192.0.2.1       Ethernet       20
0.0.0.0/0            198.51.100.1    Wi-Fi          40
10.40.0.0/16         10.80.7.1       VPN A           5
10.40.5.20/32        10.80.7.2       VPN A          12
~~~

- To `203.0.113.20`: no specific route matches, so default routes are evaluated.
- To `10.40.8.10`: the `/16` route is more specific than the default route.
- To `10.40.5.20`: the `/32` route is more specific than `/16`.
- When routes of the same prefix length compete, Windows evaluates metrics and corresponding policy/availability.

**Do not conclude** Ethernet always wins just because its default route metric looks lower; if the destination falls within a VPN prefix, the VPN route is more specific.

### 5.3. Interface metric and automatic metric

~~~powershell
Get-NetIPInterface -AddressFamily IPv4 | Select-Object InterfaceAlias,InterfaceIndex,ConnectionState,AutomaticMetric,InterfaceMetric
Get-NetIPInterface -AddressFamily IPv6 | Select-Object InterfaceAlias,InterfaceIndex,ConnectionState,AutomaticMetric,InterfaceMetric
~~~

Windows can compute interface metrics automatically based on capability/speed. When comparing routes of the same prefix length, you must examine route metric, interface metric, and route policy. Do not look at a single line's `RouteMetric` and immediately alter `InterfaceMetric`; wrong metrics can break split tunneling, management network access, and DNS reachability.

### 5.4. Asking Windows which route it will choose for an exact IP

~~~powershell
Find-NetRoute -RemoteIPAddress 203.0.113.20
~~~

On Windows versions supporting the NetTCPIP module, the output shows the expected route/source/interface. A routing-diagnostics variant on supported systems:

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
~~~

**Limitation:** Route lookup in a shell does not prove the real app uses the same route: the app may bind an IP, use a proxy, run in another compartment/container, or connect to a different destination IP. If a cmdlet/parameter is unavailable, record the Windows/tool version and use `route print` combined with socket checks.

### 5.5. Gateway ping does not have to succeed

~~~powershell
ping -4 192.0.2.1
~~~

ICMP Echo may be rate-limited or blocked by the gateway while the router still forwards TCP normally. If ping fails, check the on-link route, ARP/neighbor cache, and test an authorized service; do not infer “gateway is broken” solely from Echo timeout.

~~~powershell
Get-NetNeighbor -AddressFamily IPv4 | Select-Object InterfaceIndex,IPAddress,LinkLayerAddress,State
Get-NetNeighbor -AddressFamily IPv6 | Select-Object InterfaceIndex,IPAddress,LinkLayerAddress,State
~~~

`Stale` is not automatically an error; different states merely reflect neighbor cache state at sample time. Successful ARP/ND to the gateway also **does not guarantee** the gateway can forward every prefix or that a return route exists.

## 6. An IPv6 Link-Local Gateway Is Normal

Windows may have:

~~~text
Ethernet interface index 7
IPv6 source:  2001:db8:10:20::47/64
Default:      ::/0 via fe80::1 on interface 7
~~~

Next hop `fe80::1` on the same link has its MAC address resolved by Neighbor Discovery, while the destination IP inside the packet sent to the server remains `2001:db8:40::20`. **Do not replace an fe80 gateway with an arbitrary GUA** just because you see link-local.

Check the interface index:

~~~powershell
Get-NetAdapter | Select-Object Name,ifIndex,Status
~~~

Test the on-link router (assuming interface index 7):

~~~powershell
ping -6 fe80::1%7
~~~

`%7` is the zone/interface index **on the machine running the command**, not part of the IPv6 address on the wire. Two different adapters can both see a router `fe80::1` on two separate links. A successful link-local ping does not prove there is a `::/0` default route, an appropriate GUA, or outbound IPv6 TCP/TLS.

IPv6 addresses from SLAAC/DHCPv6/static and the default route from RA must be checked **separately**. DHCPv6 can assign an address, while the default router is typically learned from Router Advertisements. If a host has a GUA but no `::/0`, on-link peer access may work while off-subnet IPv6 fails.

## 7. DNS: Inspect Each Interface, Not Just the First Server

### 7.1. Listing DNS servers and suffixes

~~~powershell
Get-DnsClientServerAddress | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,ServerAddresses
Get-DnsClient
Get-DnsClientGlobalSetting
~~~

If you need a single adapter:

~~~powershell
Get-DnsClientServerAddress -InterfaceAlias "VPN A"
~~~

A machine with Ethernet, Wi-Fi, and VPN can have multiple IPv4/IPv6 DNS lists. Windows may use interface-specific policies, NRPT, caches, and resolver selection mechanisms depending on OS version/configuration. **Do not assume** the first DNS server printed in `ipconfig /all` answers every hostname.

### 7.2. Querying A and AAAA records

~~~powershell
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
~~~

Record the returned IP addresses, CNAME chain if any, TTL, and timestamp. An FQDN can have both A and AAAA records; dual-stack apps may try IPv6 and fall back to IPv4. **Having a DNS record does not prove TCP to that IP works**.

### 7.3. Specifying a DNS server is a different test from the default resolver

~~~powershell
Resolve-DnsName -Name api.example.test -Type A -Server 192.0.2.53
~~~

`-Server` tests the response of one specific resolver. It **does not prove** Windows or the application uses that server, because normal resolution paths may involve NRPT, VPN, cache, hosts, DoH, and policy. Compare against querying **without** `-Server`, and do not change system-wide DNS based on one targeted server query.

### 7.4. nslookup does not fully replicate the application name-resolution path

~~~cmd
nslookup api.example.test
ipconfig /displaydns
~~~

`nslookup` mainly queries a DNS server according to the tool's own behavior. Application results may differ due to:

- DNS Client cache / negative cache.
- Hosts file and suffix search list.
- VPN split DNS or Name Resolution Policy Table (NRPT).
- Browser/application DoH, or per-runtime DNS caches in JVM/.NET/etc.
- A proxy performing DNS on the client's behalf.
- A/AAAA selection and connecting to a different IP.

If `nslookup` returns an IP while the browser still fails, inspect the browser/app/proxy context rather than immediately changing DNS.

### 7.5. Split tunnel is different from split DNS

~~~text
Internal FQDN: intranet.corp.example.test

Split DNS/NRPT:
    Selects internal DNS to resolve name -> 10.40.5.20

Split tunnel:
    Selects route 10.40.0.0/16 via VPN A -> 10.40.5.20

Two independent configurations:
    DNS right, route wrong -> DNS passes, TCP times out.
    Route right, public DNS NXDOMAIN -> IP literal works, name fails to resolve.
~~~

Where Windows supports it and policy permits reading:

~~~powershell
Get-DnsClientNrptPolicy
~~~

NRPT output shows namespaces and applied resolver policies; actual behavior depends on VPN/MDM/GPO and OS. For short names like `intranet`, Windows or an app may append a DNS suffix per policy; test the full FQDN to separate suffix errors from actual missing records.

### 7.6. Do not flush DNS cache before capturing evidence

DNS cache can explain why `Resolve-DnsName` right now differs from the IP the app is connecting to. Record timestamps, TTLs, negative records, and app/proxy caches if applicable. `ipconfig /flushdns` mutates cache, so only use it after saving evidence and obtaining authorization, never as an initial read-state step.

## 8. Determining Route, Source IP, and Adapter for a Specific Destination

### 8.1. Querying the OS for a specific destination

~~~powershell
Find-NetRoute -RemoteIPAddress 203.0.113.20
~~~

Supported on Windows systems with the corresponding NetTCPIP module, showing route/source/interface selection for that IP. If it returns an unexpected adapter, read:

~~~powershell
Get-NetRoute -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv4
~~~

Cross-check longest-prefix, route metric, interface metric, route status, and routes created by the VPN client.

A route-diagnostics variant supported on many modern Windows versions:

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
~~~

**Limitation:** PowerShell route lookup runs in the command's network context. Browsers, JVMs, containers, WSL, or services running via a proxy/network compartment may use a different source IP, destination, or path. Do not claim “the app definitely uses Ethernet” solely from one route lookup in a user shell.

### 8.2. Testing TCP connect and inspecting source parameters

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
~~~

Typical output depending on OS may include `ComputerName`, `RemoteAddress`, `RemotePort`, `InterfaceAlias`, `SourceAddress`, `PingSucceeded`, `TcpTestSucceeded`. Interpret accurately:

- **`TcpTestSucceeded=True`:** TCP connect succeeded in this test to this IP/port; **does not verify** TLS certificate/SNI, HTTP routing, proxy, or authorization.
- **`TcpTestSucceeded=False`:** TCP was not confirmed to succeed; causes include timeout, refused, local policy, route, listener, and many others. Requires error/timestamp/packets/logs to distinguish.
- **`PingSucceeded=False`:** ICMP Echo received no reply in the test; TCP/443 may still work.
- **`InterfaceAlias/SourceAddress`:** selection details for this probe; do not assume another app uses the exact same values.

If testing by hostname:

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
~~~

Always check which `RemoteAddress` was chosen. Multiple A/AAAA records or CDN pools may pick a different IP than the one being analyzed; do not compare two tests to two different remote IPs and conclude they share the same path.

### 8.3. Test-NetConnection is not an HTTPS client

~~~text
Find-NetRoute:       selects expected route/source for an IP
Test-NetConnection:  tests IP/port via TCP connect (or diagnostics)
curl.exe:            sends HTTP(S) request using curl's DNS/proxy/SNI
Real application:    may use its own SDK, proxy, source binding, and cache
~~~

If TCP to an IP literal connects but FQDN fails, check DNS/AAAA/selection first. If TCP connects but TLS fails, check SAN, SNI, trust, and policy. If HTTPS returns HTTP 403/404, the connection reached the application layer—do not call it a “default gateway unpingable” fault.

### 8.4. Traceroute is not absolute truth

~~~cmd
tracert -4 203.0.113.20
tracert -6 2001:db8:40::20
~~~

Hops may show `*` because routers filter or rate-limit ICMP Time Exceeded or Echo; **a `*` does not by itself prove a drop point**. ECMP, proxies, tunnels, asymmetric routing, and specific TCP ports can follow a different path than traceroute probes. Document test conditions; do not change gateways or blame a firewall solely from traceroute.

## 9. Correlating with Real Application Sockets

### 9.1. Get-NetTCPConnection shows local/remote IPs

~~~powershell
Get-NetTCPConnection -State Established | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess,State
~~~

If you know the real application PID:

~~~powershell
Get-NetTCPConnection -OwningProcess 1234 | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State
Get-Process -Id 1234 | Select-Object Id,ProcessName,Path
~~~

`1234` is a hypothetical PID. Compare:

| Socket field | How to use |
| --- | --- |
| `LocalAddress` | Actual source IP of the TCP connection seen from the host; which adapter does it match? |
| `LocalPort` | Distinguish multiple TCP sessions to the same destination. |
| `RemoteAddress` | Is it the origin server, a proxy, an LB, or a different AAAA IP? |
| `RemotePort` | TCP/443 or a dedicated proxy/application port? |
| `OwningProcess` | Process owning the socket at sample time. |
| `State` | Established or Listen/Closing? Depends on cmdlet filter. |

**Limitations:** Sockets that fail quickly on connect timeout or already closed may no longer exist at sample time. PIDs can be reused; browsers run multiple processes; a local sidecar/proxy may own the socket. `Get-NetTCPConnection` does not automatically link a socket to an HTTP URL/request ID.

### 9.2. Proxies change the actual path

~~~text
Browser/App -- TCP 1 --> Proxy -- TCP 2 --> Origin service
          remote IP = proxy     new source/dest IP
~~~

Origin DNS resolution may be done by the proxy, not the client. Therefore:

- `Resolve-DnsName origin` on the client may succeed yet be irrelevant to the path the proxy uses.
- `Test-NetConnection origin:443` from the client tests direct-to-origin, not the proxy flow.
- HTTPS from an app via a proxy may return 502/504 due to proxy upstream connect/resolve failures.
- If `curl.exe --noproxy "*"` succeeds, it proves the **direct path** in that test, not that the proxy path is healthy.

When a proxy is suspected, record the valid user/process proxy config, access/upstream logs, socket remote IP, and error reason; avoid pasting tokens, proxy passwords, or cookies into tickets.

### 9.3. VPN split tunnel and application policies

A VPN profile may push a route for `10.40.0.0/16` without setting a default route. When an app accesses `10.40.5.20`, the tunnel matches; when accessing public `203.0.113.20`, Ethernet/Wi-Fi matches. Some clients use full tunnel or per-app routing rules, and Windows may have multiple routing compartments.

If expected route and actual socket mismatch, examine:

- Remote address after DNS and SNI/HTTP hostname.
- Process source address binding.
- Interface index and routing tables in the relevant context.
- VPN process, per-app tunnel rules, proxy/PAC/WPAD, or cloud security agent.
- Whether the process runs inside a VM/WSL/container.

Do not turn off VPN or adjust adapter metrics to “make the network faster” without knowing security policies and internal dependencies.

## 10. Testing Real HTTPS Without Breaking SNI/Hostname

### 10.1. Read-only curl.exe tests

Use `curl.exe` to avoid the `curl` alias for `Invoke-WebRequest` in some Windows PowerShell 5.1 versions:

~~~powershell
curl.exe --version
curl.exe --connect-timeout 4 --max-time 12 -sS -o NUL "https://api.example.test/health"
~~~

Note `-o NUL` on Windows directs the response body to the null device without saving a file. If an endpoint has side effects or returns huge payloads, do not probe it indiscriminately; choose an owner-approved health/read-only endpoint.

Check the exit code, HTTP status, and remote IP where supported, for example:

~~~powershell
curl.exe --connect-timeout 4 --max-time 12 -sS -o NUL -w "remote=%{remote_ip} local=%{local_ip} http=%{http_code} connect_s=%{time_connect} total_s=%{time_total}\n" "https://api.example.test/health"
$LASTEXITCODE
~~~

`http=000` means no valid HTTP response was read in the test, **not an HTTP 000 status returned by the server**. If curl goes through a proxy, `remote_ip` may be the peer/proxy rather than the origin. TCP connect success does not guarantee HTTP 200.

### 10.2. Pinning an IP while preserving FQDN, SNI, and TLS validation

To test directly against a specific IPv4 when supported by your curl build:

~~~powershell
curl.exe --noproxy "*" --resolve "api.example.test:443:203.0.113.20" --connect-timeout 4 --max-time 12 -sS -o NUL "https://api.example.test/health"
~~~

This command **bypasses DNS IP selection** for that host/port to test a specific server, while keeping the FQDN in the URL for SNI and certificate verification. `--noproxy "*"` forces a direct test; this is a **different path** if the application uses an HTTP proxy.

If you access `https://203.0.113.20/` and the certificate lacks the IP literal in SAN, hostname verification can fail even though the service works on its FQDN. Never use `-k`/`--insecure` to “fix” errors; document TLS trust/name issues and escalate to the certificate owner.

### 10.3. Testing IPv4 and IPv6 separately in dual-stack

~~~powershell
curl.exe -4 --connect-timeout 4 --max-time 12 -sS -o NUL "https://api.example.test/health"
curl.exe -6 --connect-timeout 4 --max-time 12 -sS -o NUL "https://api.example.test/health"
~~~

If IPv4 works while IPv6 times out:

1. Read AAAA records and the actual remote IPv6 address.
2. Check IPv6 `Get-NetIPAddress`, `Get-NetRoute`, and source/interface.
3. Confirm default `::/0`, link-local next-hop/ND, and policy.
4. Check IPv6 TCP listener, IPv6 firewall, and return path.
5. If TCP works but TLS/HTTP fails, inspect SAN/SNI/virtual host or L7 routing.

**Do not conclude** DNS AAAA is wrong solely because IPv6 fails; AAAA may be correct while IPv6 routing/ACL/listener is broken. If DNS returns both A and AAAA, client Happy Eyeballs/fallback can mask IPv6 failures, making responses succeed at the cost of higher tail latency.

## 11. 10-Step Windows Diagnostic Workflow from Least Invasive to Deep

**Step 1 — Define flow and scope.** Record source/host, user/VPN, target FQDN and IP, protocol/port, timestamp, error type, and a known-good control.

**Step 2 — Read adapters/links.** Use `Get-NetAdapter` and `Get-NetConnectionProfile`. Do not pick an adapter by guessing its name or trusting the “Connected” icon.

**Step 3 — Read IPs/prefixes/lifetimes.** Use `Get-NetIPConfiguration -All`, `Get-NetIPAddress`, `ipconfig /all`. Check APIPA/IPv6 link-local/ULA/GUA and DHCP/RA/static.

**Step 4 — Read gateways/routes and metrics.** Use `Get-NetRoute`, `Get-NetIPInterface`, and `route print`. For the target IP, prioritize longest-prefix, identify default routes and the right adapter's next hop.

**Step 5 — Check expected source/interface.** `Find-NetRoute -RemoteIPAddress` or corresponding route diagnostics. Note whether a VPN route is more specific than default.

**Step 6 — Read DNS per adapter and namespace.** `Get-DnsClientServerAddress`, `Get-DnsClientGlobalSetting`, NRPT if applicable, and `Resolve-DnsName` A/AAAA. Do not rely on `nslookup` alone to dismiss DNS client policy.

**Step 7 — Test TCP/port.** `Test-NetConnection -Port` to the real IP. Record `SourceAddress`/`InterfaceAlias` and whether TCP connects. Ping failure does not prove TCP failure.

**Step 8 — Test URL/application.** `curl.exe` or real app logs, recording hostname/SNI, proxy, local/remote IP, HTTP status, and exit code. Never disable TLS validation.

**Step 9 — Correlate sockets and multiple vantage points.** `Get-NetTCPConnection`, proxy/VPN/router/firewall logs, and captures when needed. If NAT applies, record mappings; if TCP SYN does not reach the server, verify capture completeness at both points before blaming a single device.

**Step 10 — Draw conditional conclusions.** Separate observed, hypothesis, and not proven; record impact, owner, next measurements, and rollback. Only alter configuration after root cause is evidenced and approved.

### Layer-by-Layer Correlation Table

| Layer | Measurement | What the result supports | What it does not prove |
| --- | --- | --- | --- |
| Adapter | `Get-NetAdapter` | Interface exists and is Up/Down | That it carries the app flow. |
| IP | `Get-NetIPAddress` | Address/prefix assigned to interface | Actual source used or gateway reachability. |
| Route | `Find-NetRoute` | Expected route/source for an IP | That another process uses the same path. |
| DNS | `Resolve-DnsName` | A/AAAA response in that probe | That the real app used that IP. |
| TCP | `Test-NetConnection -Port` | TCP connect works to tested IP/port | That TLS and HTTP are valid. |
| HTTP/TLS | `curl.exe` | HTTP(S) result under curl's config | That an app via proxy/SDK behaves identically. |
| Socket | `Get-NetTCPConnection` | Local/remote IP of an existing TCP socket | Past sockets or UDP flows. |
| PCAP | Two-point capture | Which packets appear at each point | Which device dropped packets if logs/path are missing. |

## 12. Why Ping and Traceroute Are Frequently Over-Interpreted

### 12.1. Gateway ping fails while TCP still works

A router may not reply to ICMP Echo due to policy or rate limiting; that does not stop it from forwarding TCP/443. If TCP to the server succeeds, ARP/ND/gateway performed the required forwarding steps for that flow during that test. A successful gateway ping also does not prove DNS or routes to a remote prefix are valid.

### 12.2. Traceroute with asterisks

~~~cmd
tracert -4 203.0.113.20
~~~

A hop showing `* * *` can occur because it does not emit ICMP TTL Exceeded or replies are filtered, even when subsequent hops still respond. Correlate with actual source/interface, routes, TCP connect, and router policy logs when authorized. Do not draw a firewall drop point solely from asterisks.

### 12.3. IP present but no listener

A backend IP may have a valid route and reply to ping, yet TCP/443 returns refused because the service is not listening or a host firewall rejects it. This is not “wrong DNS”. Conversely, TCP connect timeout can stem from ACL/path/return route or SYN backlog; distinguish using packets/logs. A successful TCP connection does not guarantee HTTP 200, valid certificates, or healthy gRPC status.

## 13. When Packet Captures or Windows Logs Are Needed

### 13.1. Why escalations require captures

If read-only commands show DNS is right and the route has a next hop, yet TCP/443 times out:

~~~text
Client capture:
  SYN leaves via expected interface/source
  No SYN-ACK returns

Possibilities:
  Server never received SYN
  Server received SYN but did not reply
  Reply lost in transit
  Firewall/NAT dropped packet
  Client capture used wrong interface/filter or dropped records
~~~

This is **not** proof that a specific firewall blocked the packet. When authorized, compare captures at client, VPN/gateway, and server using post-NAT 5-tuples, timestamps/clock offset, and drop stats. Keep captures short, filter by service, and protect sensitive data.

### 13.2. DNS/adapter/VPN Event Viewer

Windows keeps logs related to DNS Client, network profile, DHCP, WLAN, and VPN/RasClient depending on version/policy. Select the relevant **log provider and time window**, and never conclude from a single Event ID out of context. Use Event Viewer or controlled read-only commands; logging policies may be disabled or retention-limited.

If DHCP leases or adapter states changed, record `Lease Obtained`/`Lease Expires`, VPN reconnects, and network profile transitions, correlating with application failures. Never reset an adapter to “clean up” before preserving logs.

### 13.3. Capture tool limitations

Wireshark, pktmon, ETW, or other capture mechanisms may require admin rights/drivers depending on Windows version. Modifying capture configurations or installing drivers is not a read-only step; follow approved procedures. Host captures can reflect offloads (TSO/GSO/GRO/checksum) and an imprecise tap point, so do not cite checksum warnings or unusual packet sizes on a host as proof of wire-level loss without correlation.

## 14. Scenario A — Both Ethernet and Wi-Fi Up, App Uses Unexpected Adapter

**Hypothetical context:** A Windows laptop is plugged into corporate Ethernet while home Wi-Fi remains Up. The user assumes the app always uses Ethernet; when Wi-Fi is on, service access becomes slow.

**Facts:**

~~~text
Ethernet  ifIndex 7:    192.0.2.47/24, gateway 192.0.2.1
Wi-Fi     ifIndex 14:   198.51.100.27/24, gateway 198.51.100.1
Destination:           203.0.113.20:443
~~~

**Workflow:**

1. `Get-NetAdapter` confirms both interfaces are Up.
2. `Get-NetRoute` shows two default routes; `Get-NetIPInterface` shows route/interface metrics.
3. `Find-NetRoute -RemoteIPAddress 203.0.113.20` expects Wi-Fi due to metric/policy at measurement time.
4. `Test-NetConnection` records `SourceAddress`/`InterfaceAlias` for the probe.
5. `Get-NetTCPConnection` and application logs verify whether real connections use Wi-Fi.
6. If needed, compare QoS/RTT and the real endpoint over the same time window.

**Conclusion:** Having two adapters Up is normal; the host picks one via routes/metrics/policy, not “whichever cable was plugged in first”. Adjust metrics only per design and approval after proving that path caused the incident.

## 15. Scenario B — 169.254.x.x Present, No Gateway

**Context:** A host has only `169.254.72.19/16` on Ethernet and no IPv4 default gateway. The VLAN design requires DHCP to assign internal IPs.

**Possibilities:**

- DHCP Discover does not reach the server or relay.
- Wrong VLAN/switch port/SSID.
- Link is up, but L2/port security/802.1X has not yet permitted DHCP.
- DHCP scope exhausted or server not responding.
- Temporary driver/adapter issue or static IP policy mismatching design.

**Diagnostic practice:** Save `ipconfig /all`, lease state, adapter/link status, DHCP logs, and compare with a host on the same VLAN. If authorized, capture DHCP Discover/Offer on the right interface. Do not blame the DHCP server solely because of APIPA; do not run release/renew before saving the baseline and getting permission.

**Conclusion:** Prioritize **address assignment or DHCP segment access** issues in a DHCP-required design; until an appropriate IP/gateway exists, do not troubleshoot TLS/HTTP from that host as if routed connectivity were ready.

## 16. Scenario C — Split DNS Returns Correctly, Internal Route Is Wrong

**Context:** With VPN A enabled:

~~~text
Resolve-DnsName intranet.corp.example.test A -> 10.40.5.20
VPN IP: 10.80.7.12
Expected route: 10.40.0.0/16 via VPN A
Actual: route 10.40.0.0/16 is missing or inactive
~~~

**Symptoms:** DNS succeeds, yet `Test-NetConnection 10.40.5.20:443` times out; the app gets “network unreachable” or connect timeout. On-call wants to change DNS to 8.8.8.8.

**Analysis:**

1. The A record for the internal FQDN already matches the verified design.
2. `Get-NetRoute`/`Find-NetRoute` shows the route to `10.40.5.20` takes the wrong interface or is absent.
3. Inspect VPN profile, route injection, tunnel state, VPN policy, return route, and firewall via logs.
4. Do not switch to public DNS to fix routing.

**Conclusion:** Split DNS and split tunnel are separate configurations. Correct DNS does not guarantee IP flows enter the VPN. Remediation must rely on route design and the VPN owner.

## 17. Scenario D — Default Route via fe80::1 Misunderstood

**Context:** Windows has GUA `2001:db8:10:20::47/64` and route `::/0` via `fe80::1` on Ethernet ifIndex 7. A colleague demands changing the gateway to a global IPv6 address, claiming link-local is invalid.

**Analysis:**

1. An IPv6 default gateway using a link-local router address is **normal**.
2. `Get-NetRoute -AddressFamily IPv6` shows the route and interface.
3. `ping -6 fe80::1%7`, if permitted and the router owns that address, checks on-link reachability.
4. Check `Get-NetNeighbor -AddressFamily IPv6` and RA/ND if needed.
5. Verify source GUA, route to the server, and real TCP/443—not just gateway ping.

**Conclusion:** `fe80::1` is not an error by itself; verify **zone, neighbor, router forwarding, ACL, and return path** before proposing a route change.

## 18. Scenario E — IPv4 Works, Failing IPv6 Makes App Slow

**Context:** `api.example.test` has A and AAAA records. `curl.exe -4` finishes quickly; `curl.exe -6` times out. The browser still succeeds after a wait due to fallback.

**Actions to take:**

1. Record the actual A/AAAA records and remote IP used in each probe.
2. Check IPv6 address state, default route, source/zone, neighbor, TCP listener, and policy.
3. Measure timing of each attempt/fallback if client/SDK logs expose it.
4. Verify whether AAAA points to the right LB/backend and certificates/SNI match.
5. If a proxy is present, check whether the proxy itself resolves and connects to the origin over IPv6.

**Conclusion:** A final HTTP 200 does not prove IPv6 is healthy; tail latency can be reduced by fixing the actual IPv6 path, AAAA record, listener, or policy **at the root cause**. Never reflexively delete AAAA across the whole domain.

## 19. Scenario F — nslookup Succeeds, Application Fails to Resolve

**Context:** `nslookup intranet.corp.example.test` sees an A record from a specified DNS server. The real app under the user's VPN still reports name resolution failure.

**Hypotheses:**

- The application uses its own DNS/DoH or internal cache.
- NRPT/split DNS applies only to a specific namespace or user/adapter.
- Suffix search queries a different name than the intended FQDN.
- DNS Client negative cache retains an earlier failure after a recent record update.
- A proxy performs DNS on the client's behalf and hits an upstream error.
- Different IPv6 AAAA record or per-interface resolver timeouts.

**Verification:** Compare `Resolve-DnsName` with/without `-Server`, `Get-DnsClientNrptPolicy`, suffix lists, caches, app logs, and the actual socket IP. Do not change system-wide resolvers before knowing **who** resolves and **which name** is queried.

## 20. Scenario G — TCP/443 Connects, TLS or HTTP Fails

**Context:** `Test-NetConnection -Port 443` yields `TcpTestSucceeded=True`. Visiting `https://203.0.113.20/` triggers a certificate name mismatch, while `https://api.example.test/` returns HTTP 403.

**Analysis:**

- TCP connect succeeded in the probe, which does not verify hostname/SNI.
- HTTPS via an IP literal may not match certificate SANs or virtual host routing.
- HTTPS via FQDN returning 403 is an **HTTP response**; examine authentication/authorization/WAF and request ID rather than calling it a “DNS error” just because status is not 200.
- To test one specific IP while keeping hostname/SNI, use `curl.exe --resolve` with the HTTPS FQDN and keep certificate validation enabled.
- If production uses a proxy, explicitly note that direct curl takes a different path.

**Conclusion:** Stop diagnosing at the right layer: DNS → route → TCP → TLS → HTTP. Do not keep adjusting gateways once TCP connects and the current error is certificate or L7 policy.

## 21. Scenario H — VPN Reconnect Changes Source and Routes

**Context:** After a VPN reconnect, `ifIndex`, VPN IP, or route metrics change; an app holding an old connection/socket continues failing until it opens a new connection.

**Facts to gather:**

- Timestamps of VPN disconnect/reconnect and adapter state changes.
- Before/after `Get-NetIPConfiguration`, `Get-NetRoute`, `Get-NetIPInterface` if historical telemetry exists.
- Local IP of old vs. new connections via `Get-NetTCPConnection` or app logs.
- Destination A/AAAA, TTL, DNS cache, and socket reconnect behavior.
- VPN/EDR/MDM policies and split-tunnel expected routes.

**Conclusion:** Changing routes/addresses after a reconnect can invalidate old flows; a full “TCP/IP reset” is rarely needed. Verify whether the app refreshes connections and DNS lookups as expected, then adjust policy or app retry behavior if approved.

## 22. Quick Decision Matrix

| Evidence | Investigation priority | Do not conclude yet |
| --- | --- | --- |
| Adapter Up, missing valid IPv4/gateway per design | DHCP, static config, VLAN/link/policy | Public DNS server is broken. |
| IPv4 `169.254.x.x` with DHCP Enabled | DHCP path/relay/scope, APIPA | DHCP server is definitely down. |
| IP address correct, no route to destination | Routes, VPN route injection, interface policy | TLS certificate is the cause. |
| Specific route `10.40.0.0/16` via VPN, default Ethernet | Valid split tunnel | VPN is not being used. |
| Internal DNS A correct, TCP times out | Route/source/ACL/listener/return path | DNS A record is wrong. |
| `Resolve-DnsName -Server` works, app fails | DNS client policy, cache, NRPT, proxy/DoH | App is using the specified server. |
| IPv6 `::/0` via `fe80::1` | Normal if interface/link matches | IPv6 gateway is invalid. |
| Gateway `ping` fails, TCP to destination works | Echo policy or rate limiting | Router is not forwarding. |
| `TcpTestSucceeded=True`, TLS name mismatch | SAN/SNI/hostname/trust | TCP/route is blocked. |
| HTTP 403 after TLS | Application auth/WAF/policy | Adapter needs reset. |
| `curl.exe -4` good, `-6` fails | AAAA/IPv6 route/source/ACL/listener | Must disable all IPv6. |
| Client socket remote is proxy | Proxy hop, upstream DNS/route | Client connects directly to origin. |
| Error started after VPN reconnect | Stale route/IP/adapter/source/socket | DNS cache is the sole cause. |
| Tracert shows asterisks but later hop replies | ICMP behavior | The `*` hop drops application TCP. |

## 23. Investigation Report Template for Addresses, Gateways, DNS, and Adapters

The template below uses **hypothetical data** for learners to record evidence, not output from a real Windows machine:

~~~yaml
incident_id: NET-WIN-20261208-001
lesson: "Inspecting Addresses, Gateways, DNS, and the Active Adapter"
status: investigating
incident:
  symptom: "Intranet HTTPS timeout when VPN A is enabled"
  first_reported_at: "2026-12-08T10:23:00+07:00"
  current_window: "2026-12-08T10:23:00+07:00/10:26:00+07:00"
  user_scope: "win-client-07; other machines under verification"
  clock_sync: "not yet compared between client and VPN gateway"
source:
  host: "win-client-07"
  os_version: "read from real system"
  process_and_user_context: "unverified"
  adapters:
    - name: "Ethernet"
      if_index: 7
      link_state: "Up (assumed)"
      ipv4: "192.0.2.47/24"
      gateway_v4: "192.0.2.1"
      dns_v4: ["192.0.2.53"]
    - name: "VPN A"
      if_index: 28
      link_state: "Up (assumed)"
      ipv4: "10.80.7.12/32"
      expected_route: "10.40.0.0/16"
      nrpt_or_dns_policy: "unverified"
destination:
  fqdn: "intranet.corp.example.test"
  dns_a_result: "10.40.5.20"
  dns_aaaa_result: "unverified"
  protocol: "TCP"
  port: 443
network_path:
  route_lookup: "need Find-NetRoute to 10.40.5.20"
  source_address_selected: "unverified"
  interface_selected: "unverified"
  next_hop: "unverified"
  effective_route_metric: "unverified"
  vpn_proxy_mode: "split tunnel; need policy verification"
tests:
  resolve_name: "A record per assumption; insufficient to prove app used this IP"
  tcp_connect: "timeout per symptom report; needs test/log"
  http_tls: "not yet evidenced at HTTP layer"
  ping_gateway: "not treated as mandatory criterion"
socket:
  local_ip: "not yet read from app connection"
  remote_ip: "not yet read from app connection"
  owning_process: "unverified"
evidence:
  - "Get-NetAdapter, Get-NetIPConfiguration -All"
  - "Get-NetIPAddress, Get-NetRoute, Get-NetIPInterface"
  - "Get-DnsClientServerAddress, Resolve-DnsName, NRPT if present"
  - "Find-NetRoute, Test-NetConnection, and app/VPN logs"
observed:
  - "Timeout symptom present on one client while VPN is enabled"
hypotheses:
  - "Route to 10.40.5.20 is not injected into the host"
  - "VPN firewall/return path may be blocking TCP"
not_proven:
  - "Adapter/source IP of failing flow not yet identified"
  - "Not yet concluded whether DNS, router, or firewall caused the failure"
  - "No two-point capture correlation yet"
next_actions:
  - "Measure source/route for IP 10.40.5.20 while reproducing error"
  - "Read VPN policy and proxy behavior for the exact user/process"
  - "Classify TCP timeout/refused, then inspect gateway/backend logs"
changes_made: "No release/renew, flush DNS, network reset, or metric changes"
security: "Do not include tokens, cookies, or VPN credentials in the ticket"
owner: "network/VPN together with Windows endpoint and intranet service teams"
~~~

A real report must record adapter names and indexes **at the exact time of measurement**, tool/version, request IDs, authorized real IPs, pre-change state snapshots, and log sources. Separate *observed*, *hypothesis*, and *not proven* to avoid jumping to conclusions.

## 24. Practice Exercises with Guided Answers

### Exercise A — Selecting adapter by destination

**Prompt:** Ethernet has a low-metric default `0.0.0.0/0`, and VPN has route `10.40.0.0/16`. When connecting to `10.40.5.20:443`, which route is typically preferred?

**Answer:** Route `10.40.0.0/16` via VPN is more specific than default `/0`. Verify with `Find-NetRoute` and actual interface/source; do not assume Ethernet wins just because the default metric is lower.

### Exercise B — Adapter Up but no route

**Prompt:** Windows reports “VPN Connected”, yet `Find-NetRoute 10.40.5.20` does not show the expected VPN route. Can you confirm the VPN data path is healthy?

**Answer:** No. Tunnel Up status does not guarantee route injection, ACLs, or return path. Check VPN policy, routes, source, and TCP/443.

### Exercise C — IPv4 APIPA

**Prompt:** An adapter requiring DHCP only has `169.254.72.19/16` and an empty gateway. What is the reasonable initial conclusion?

**Answer:** Suspect DHCP lease acquisition failed to complete or the segment is misconfigured. Inspect DHCP enabled status, link/VLAN/relay/server/lease, and compare with a host on the same network rather than declaring the DHCP server down.

### Exercise D — DNS answered by a specified server

**Prompt:** `Resolve-DnsName -Server 192.0.2.53` returns the right IP. Does this prove the application uses that DNS server?

**Answer:** No. `-Server` forces the tool to query a specific resolver. The app may use DNS Client policy/NRPT, cache, proxy, or DoH. Verify the actual resolver and process socket.

### Exercise E — DNS A correct but TCP times out

**Prompt:** `Resolve-DnsName` returns `10.40.5.20`, while `Test-NetConnection` TCP/443 times out. Should you edit the A record?

**Answer:** Not yet. Check routes, source, interface, VPN, firewall, listener, and return path. DNS passing does not prove L3/L4 passes.

### Exercise F — Gateway ping does not respond

**Prompt:** The IPv4 gateway does not answer ping, yet HTTPS through the gateway to a service works. May you log “gateway down”?

**Answer:** No. ICMP Echo can be filtered or rate-limited. Working TCP is evidence that the forwarding path for that flow worked; evaluate the gateway using routes, neighbor state, and appropriate logs.

### Exercise G — IPv6 link-local next hop

**Prompt:** `::/0` via `fe80::1` on interface 7. Is this an error that must be changed to a GUA gateway?

**Answer:** No. An IPv6 link-local gateway on the same interface is normal. Verify zone `%7`, Neighbor Discovery, RA, and off-link routing.

### Exercise H — ifIndex changes after VPN reconnect

**Prompt:** A script tests `fe80::1%28` after the VPN adapter reinstalled, but the current ifIndex is 31. Why is the old test unreliable?

**Answer:** Zone IDs / interface indexes are host-local and can change. Fetch the current index from `Get-NetAdapter`/`Get-NetIPInterface`; never copy it from another machine or earlier session.

### Exercise I — TCP succeeds but certificate fails

**Prompt:** `Test-NetConnection -Port 443` succeeds; opening `https://203.0.113.20/` reports a name mismatch. Are DNS or routes broken?

**Answer:** Not automatically. An IP literal may not be in the SAN and may hit a different SNI/virtual host. Use the proper FQDN or `curl.exe --resolve` to test an IP with hostname/SNI while keeping verification enabled.

### Exercise J — HTTP 403

**Prompt:** DNS and TCP/TLS succeed, and the server returns HTTP 403. Should you reset Winsock or change the gateway?

**Answer:** No. That is an HTTP response. Check authentication, authorization, WAF/policy, request ID, and upstream application logs.

### Exercise K — IPv6 masked by IPv4 fallback

**Prompt:** `curl.exe -4` is fast, `curl.exe -6` times out, and the browser eventually loads. Can you conclude both IPv4 and IPv6 are healthy?

**Answer:** No. The browser may be falling back; check AAAA, IPv6 routes/source/ACL/TCP listener, and timing of each attempt.

### Exercise L — Proxy changes remote IP

**Prompt:** `Get-NetTCPConnection` shows the app connecting to `198.51.100.10:8080` instead of origin `203.0.113.20:443`. Why?

**Answer:** The app may use an HTTP proxy. The client → proxy flow differs from the proxy → origin flow; examine proxy logs/DNS/upstream policy rather than assuming direct client-to-origin connections.

### Exercise M — Short name does not resolve

**Prompt:** `intranet.corp.example.test` resolves, but `intranet` does not. Does this prove the DNS server lost the record?

**Answer:** Not yet. Check connection-specific suffix, global search list, NRPT, and how the app resolves single-label names; test the FQDN in the proper context.

### Exercise N — Traceroute shows asterisks

**Prompt:** `tracert` prints `* * *` at hop 3 while hops 4 and 5 reply. Is hop 3 dropping application TCP?

**Answer:** There is no evidence of that. Hop 3 may simply not respond to ICMP probes. Use TCP/port tests, routes, and logs/captures along the real path.

### Exercise O — Two adapters, two DNS servers

**Prompt:** `ipconfig /all` lists Wi-Fi DNS first and VPN DNS afterward. Do all FQDNs definitely use Wi-Fi DNS?

**Answer:** No. Resolver selection depends on interface, VPN/NRPT policy, cache, and app; inspect the specific hostname, process context, and actual DNS path.

### Exercise P — Looking only at route lookup

**Prompt:** `Find-NetRoute` predicts Ethernet, yet the browser connects through a VPN proxy. Is there a contradiction?

**Answer:** No. A shell route lookup to the origin differs from the browser → proxy TCP flow. Identify the actual remote IP, source IP, and proxy DNS/routing.

## Pre-Conclusion Checklist

1. Have you recorded **source, destination, FQDN and resolved IP, protocol/port, timestamp, and exact error**?
2. Did you list adapters with `Get-NetAdapter` and identify the **current ifIndex/alias** without copying from another host?
3. Did you distinguish Ethernet, Wi-Fi, VPN, Hyper-V, WSL, and the application's network compartment?
4. Did you inspect IPv4/IPv6, prefix, DHCP, lifetimes, and `AddressState` on the right adapter?
5. If `169.254.x.x` is present, did you check DHCP/link/VLAN before blaming the server?
6. Did you check the gateway/default route, routes **more specific than `/0`**, and combined route/interface metrics?
7. Did you compare **expected** source IP/interface against `LocalAddress` on real sockets?
8. Do you recognize `fe80::` as IPv6 link-local and that a `fe80::...` gateway can be completely valid?
9. Did you verify DNS per interface/NRPT/suffix/cache and distinguish `-Server` from the normal resolver?
10. Did you compare A and AAAA, IPv4/IPv6 paths, source selection, and dual-stack fallback?
11. Did you separate ping, route lookup, TCP connect, TLS, and HTTP by layer instead of using one test to prove everything?
12. When using curl, did you preserve hostname/SNI/TLS verification and note whether traffic went through a proxy?
13. When suspecting firewall/drops, did you correlate routes, local/remote sockets, and multi-point logs/captures before blaming a rule?
14. Did you avoid `ipconfig /release /renew /flushdns`, network resets, and metric/DNS edits before preserving evidence?
15. Does the report contain **observed / hypothesis / not proven**, owner, approvals, and verification/rollback plans?

## Key Takeaway

**An adapter being Up, having an IP, having a gateway, or having DNS configured does not mean it is the adapter actually used by the application.** On Windows, trace from **destination FQDN/IP → resolver/DNS policy → specific route and metric → source IP/interface → TCP/UDP → TLS/HTTP**, while checking the real process's sockets and proxy settings. Use `Get-NetAdapter`, `Get-NetIPConfiguration`, `Get-NetIPAddress`, `Get-NetRoute`, `Find-NetRoute`, `Resolve-DnsName`, `Test-NetConnection`, and `Get-NetTCPConnection` within **the same failure window** to gather evidence. Do not alter DNS, gateways, VPN metrics, or reset the network stack until you have isolated the failing layer, measurement points, owner, and verification/rollback plan.
