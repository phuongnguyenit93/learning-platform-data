# Diagnosing DNS When Connecting or Disconnecting VPN

An employee opens `https://portal.corp.example` while connected to the VPN: the page loads normally. After disconnecting the VPN, the page still resolves to the internal address `10.80.12.45` in one application, yet another browser reports `DNS_PROBE_FINISHED_NXDOMAIN`. The next day, when the VPN reconnects, the workstation keeps returning the old public address or repeatedly reports DNS timeouts even though the VPN UI shows **Connected**. Operators are tempted to change DNS to `8.8.8.8` or flush the cache immediately; both can mask the cause, leak internal domain names, and fail to fix routing to the corporate resolver.

This lesson belongs to the **VPN and Hybrid Connectivity** chapter of the `NETWORK_TROUBLESHOOTING` module. The goal is diagnosing faults by separating **DNS name → resolver/view → DNS answer → IP route → TCP/TLS/HTTP**, measuring from the exact host and application, and recording evidence across three states: **before connecting / connected / after disconnecting VPN**. Practice covers Windows, Linux, macOS, VMs/containers, and hybrid DNS; domain names and IPs in examples are hypothetical. Do not alter DNS, VPN policy, firewalls, routes, or production caches to “test” without authorization.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **VPN tunnel up** from **working DNS**, **reachable target IP**, and **application completing TLS/HTTP**.
- Explain **split-tunnel/full-tunnel**, **split DNS/split-horizon**, **per-domain conditional forwarding**, DNS search suffixes, and interface-bound resolvers.
- Understand how DNS selection by namespace/suffix/interface works on Windows (including NRPT), Linux `systemd-resolved`/NetworkManager, and macOS scoped/supplemental resolvers without assuming every OS picks “DNS server #1”.
- Compare DNS A/AAAA/CNAME, actual resolver, IP routes, caches, and answers **before, during, and after** VPN; identify DNS leaks or fail-open behavior.
- Distinguish **DNS server unreachable**, **NXDOMAIN**, **SERVFAIL**, **REFUSED**, timeout, stale cache/negative cache, DNSSEC/time, TCP/UDP 53, and DoH/DoT.
- Use Windows PowerShell, Linux, and macOS to gather read-only configs, comparing default queries against targeted resolver queries while understanding the difference between the two checks.
- Separate VPN DNS from **proxy/PAC, browser DoH, containers/WSL2, Kubernetes CoreDNS/NodeLocal**, and hybrid DNS forwarders.
- Prove causes with **DNS query/response captures, route lookups, VPN logs, and resolver logs** instead of inferring from a single `nslookup` or `ping`.
- Write a runbook, test matrix, and minimal remediation proposal with change approval, rollback, and negative security tests.

## 2. What Is a VPN DNS Failure, and What Is Not?

A **VPN-related DNS failure** is an unintended discrepancy in **which name is queried against which resolver, what answer is returned, and whether that answer is usable**, when VPN connects or disconnects. Typical cases:

| Signal | Likely DNS/VPN relevance | Not yet concluded |
| --- | --- | --- |
| VPN Connected, `portal.corp.example` returns NXDOMAIN | Missing private DNS view/conditional forwarding, wrong resolver | Web server is down |
| VPN Connected, private A record right yet TCP times out | DNS already returned an answer; route/ACL/VPN/firewall/app may be wrong | DNS is “broken” just because the app timed out |
| VPN Connected, querying `@corporate-DNS` answers, app fails to resolve | Default resolver/NRPT/system cache/app DNS path differs | Corporate DNS server is definitely broken |
| VPN disconnected, private hostname still returns private IP | DNS cache still within TTL, hosts file, or resolver remains reachable | VPN tunnel is still active |
| VPN disconnected, private name returns NXDOMAIN or fails | May be **intended security posture** if internal-only via VPN | Must be fixed to resolve publicly |
| VPN disconnected, public hostname also times out | Lingering resolver/search/route/proxy, DNS lock-down, captive portal | Public Internet DNS is down globally |
| Only browser fails, `getent`/`Resolve-DnsName` works | Browser DoH/cache/proxy differs from OS | Entire OS DNS client is broken |
| DNS returns right IP, TLS verify fails | Host/SNI/certificate/clock/proxy inspection | DNS needs to change to public |

### 2.1. Four Checkpoints in One Request

~~~text
App needs https://portal.corp.example/
  (1) Does the app actually use the OS resolver? DNS proxy / DoH / cache?
  (2) Was the selected resolver 10.60.0.53 or 192.168.1.1?
  (3) Was the actual DNS answer 10.80.12.45, a public IP, or NXDOMAIN?
  (4) Does the route to the returned IP enter the right VPN? Do TCP/TLS/HTTP PASS?
~~~

**Successful DNS resolution does not prove the service is reachable.** Conversely, a successful TCP request via an **HTTP proxy** does not prove the client machine resolved the origin hostname, because the proxy may perform DNS resolution.

## 3. Model of VPN Client, DNS Resolvers, and Internal Services

~~~mermaid
flowchart LR
    A["Client laptop<br/>Wi-Fi/LAN + VPN virtual interface"] -->|"internal FQDN"| SPLIT{"DNS routing / policy<br/>suffix, interface, NRPT"}
    SPLIT -->|"corp.example"| VPN["VPN tunnel<br/>10.200.0.0/.."]
    VPN --> DNSIN["Corporate DNS<br/>10.60.0.53"]
    DNSIN --> PRIVATE["Private DNS view<br/>portal.corp.example=10.80.12.45"]
    SPLIT -->|"public names"| HOME["Home/ISP resolver<br/>192.168.1.1"]
    HOME --> PUBLIC["Public DNS view<br/>www.example.org"]
    A -->|"TCP to 10.80.12.45 if DNS returned IP"| DEST["VPN route/firewall<br/>internal service"]
    VPN --> DEST
~~~

This illustrates **split DNS + split tunnel**. With a **full tunnel**, public DNS and Internet traffic can also traverse the tunnel depending on policy. With **per-app VPN/Zero Trust Network Access (ZTNA)**, only specific apps/hostnames may use the tunnel/proxy; host network interfaces/routes do not reflect all application behavior.

### 3.1. Three Mandatory Measurement States

| State | Expected resolver for `portal.corp.example` | Returned IP / TCP path | Notes |
| --- | --- | --- | --- |
| **T0 — Before VPN** | Public/local resolver, or policy blocks private query | Likely NXDOMAIN/no private answer | May be proper security, no public fallback required |
| **T1 — VPN Connected** | Corporate resolver `10.60.0.53` via tunnel or trusted forwarding | Private IP `10.80.12.45`, routed via VPN | DNS server must be reachable; check both A/AAAA and TCP |
| **T2 — Just Disconnected** | Resolver/public policy returns to off-VPN design | Private answer may linger in cache until TTL | Watch stale route/DNS settings, kill switch, negative cache |

Another case is **split tunnel sending only suffix-matched DNS queries over VPN**, while the Internet default route stays on Wi-Fi. **Do not** conclude the VPN is wrong because `traceroute 1.1.1.1` bypasses the tunnel.

## 4. Three Concepts Frequently Conflated

### 4.1. Split Tunneling

**Split tunneling** defines **which IP traffic goes through the tunnel**, e.g., routes to `10.60.0.0/16` and `10.80.0.0/16` via VPN while `0.0.0.0/0` uses the Wi-Fi gateway. It does not by itself decide which domain queries which DNS server.

### 4.2. Split DNS and Split-Horizon DNS

- **Client-side split DNS**: OS/VPN agent selects the DNS server by **domain suffix** (e.g., `corp.example` to `10.60.0.53`, public names to ISP resolver) or equivalent policy.
- **Server-side split-horizon DNS**: the same FQDN yields **different answers** based on resolver/view/request source, e.g., corporate returns `10.80.12.45`, public returns NXDOMAIN.
- **Conditional forwarding**: a DNS forwarder receives queries for a given suffix and forwards them to a chosen resolver; common in hybrid on-prem ↔ cloud setups.

These three features can combine yet are **not synonymous**. A VPN enabling split tunneling without distributing the right DNS suffix/resolver will not automatically resolve internal hostnames.

### 4.3. Full-Tunnel DNS and DNS Leaks

**Full tunnel** is usually designed to route most Internet traffic through the VPN, yet how DNS is enforced **depends on VPN client, OS, and enterprise config**. A DNS leak occurs when queries meant for trusted corporate DNS go directly to a local/public resolver, potentially exposing internal names. Do not treat `nslookup` against public DNS as a “trick to fix corporate DNS” if it violates policy.

## 5. Defining a Complete DNS Flow

Do not start with “which DNS is fastest”. Record the **DNS request 5-tuple** and resolution layer:

~~~text
UTC timestamp / network state: VPN connected at 2026-12-08T04:00:00Z
Client app/process: browser, curl, system resolver, proxy, SDK...
Query FQDN: portal.corp.example.
Query type: A or AAAA (and CNAME chain if any)
OS/client resolver: 10.60.0.53
Actual server IP/port/protocol: 10.60.0.53:53 UDP/TCP
Source IP/interface: assigned VPN IP / vpn0, tun0, wgp0...
Response: RCODE=NOERROR, answer A=10.80.12.45, TTL=300 s
Application destination: 10.80.12.45:443, route via VPN
Outcome: TCP connect, TLS verify, HTTP status and request ID
~~~

Hostname `portal.corp.example` is only an example in the `example` documentation domain. Do not scan or query internal domains outside authorized scope. DNS can use **UDP/53, TCP/53, DoT/TCP853, DoH/HTTPS443**, or custom proxy mechanisms; identify the actual transport before interpreting captures.

### 5.1. “Current DNS Server” Can Have Multiple Values

| Scope | Can hold DNS config | What to read |
| --- | --- | --- |
| OS global/network interfaces | DHCP, DHCPv6, RA/RDNSS, static, VPN-pushed DNS | Server list, priority/metric, search suffix, per-link domains |
| OS resolver policy | Windows NRPT, systemd-resolved domains, macOS supplemental resolvers | Matching domain, scoped interface, default-route behavior |
| Application | Browser DoH, library resolver, application cache | Actual DNS route, DoH endpoint, cache TTL/negative TTL |
| Proxy/secure gateway | HTTP CONNECT proxy, SOCKS remote DNS, enterprise SWG | Who resolves the **origin** hostname? |
| Container/VM | `/etc/resolv.conf`, WSL2 stub, Kubernetes CoreDNS/NodeLocal | Forwarding mechanism, namespace, VPN host integration |

**`dig @10.60.0.53 portal.corp.example` succeeding proves only that server answers the test query; it does not prove the app or default OS resolver selected it.**

## 6. DNS Search Suffixes, Short Names, and FQDNs

Short name `portal` may automatically get search suffixes appended:

~~~text
VPN pushed DNS search suffixes:
  corp.example
  dept.corp.example

Client asks "portal" (depending on resolver/search policy):
  portal.corp.example
  portal.dept.corp.example
  or other name / local LLMNR/mDNS per config

Client asks "portal.corp.example." (FQDN with trailing dot):
  portal.corp.example. — absolute name query
~~~

If `portal` worked before VPN but fails after VPN, the corporate A record did not necessarily change. Search suffix order, `ndots`, or DNS client policy may expand the short name differently. Check:

- Full FQDN (with trailing dot in tools that support it) before blaming suffix errors.
- Search domain list before/during/after VPN; routing-only domains vs. search domains.
- Local names colliding with private short names, mDNS/LLMNR/NetBIOS, or `/etc/hosts`?
- Was a DNS suffix pushed one-way by VPN and **not cleanly removed on disconnect**?

**Diagnostic recommendation:** Prefer exact FQDNs to separate DNS search from resolution answers. Do not change machine-wide search order in production as a harmless test.

## 7. CNAME, A/AAAA, and Split-Horizon Answers

~~~text
When VPN Connected:
  portal.corp.example.  CNAME  portal-blue.services.corp.example.
  portal-blue.services.corp.example. A  10.80.12.45
  TTL 300

When VPN Disconnected:
  public resolver returns NXDOMAIN for portal.corp.example.
  or has a policy-defined public record (not assumed by default).
~~~

When checking DNS, record **the CNAME chain, A, and AAAA separately**, not just the final line of `nslookup`. Failures can occur solely on AAAA: apps prefer IPv6 first and IPv6 connections fail even when IPv4 A + VPN routing work. For dual-stack, check:

1. Does the FQDN return `A` and/or `AAAA` with VPN enabled?
2. Does the VPN have an **IPv6 route** to the private AAAA address, or IPv4 only?
3. Does resolver policy differ for IPv4 vs. IPv6 queries?
4. Does the app use Happy Eyeballs/fallback or pin an address family?
5. Can IPv6 escape via physical LAN/ISP while policy requires the tunnel? This can be **DNS/IP leakage**.

Do not use IPv4 success to assert the IPv6 path works; nor conclude DNS is broken because an IPv6-only app cannot connect when DNS returns a valid AAAA.

## 8. DNS RCODEs and Network Errors Must Be Interpreted Separately

| Query result | Typical DNS meaning | Next step |
| --- | --- | --- |
| **NOERROR + A/AAAA** | Resolver returned records | Compare private/public IP against view and route to IP |
| **NOERROR + empty answer (NODATA)** | Domain exists but lacks requested record type | Test A vs. AAAA, zone owner, CNAME, DNS policy |
| **NXDOMAIN** | Resolver states name does not exist in queried view | Check suffix/view/forwarding and negative cache; do not tweak routes |
| **SERVFAIL** | Resolver could not complete; possible upstream/DNSSEC/forwarder/loop fault | Resolver logs, forwarders, trust/time, recursion |
| **REFUSED** | Resolver denied query per ACL/policy | Client/source IP, VPN-assigned subnet, DNS server ACL |
| **Timeout** | No answer seen within deadline | Route to DNS server, UDP/TCP 53, ACL, resolver health/capture |
| **Truncated response (TC)** | UDP response needs TCP fallback/adjustment | TCP/53, EDNS UDP size, firewall, and MTU |
| **Returns public IP** | May be right public view or wrong private view | Check actual DNS server, private record, conditional suffix |
| **Returns stale private IP** | Cache/TTL/record out of sync | Compare authoritative source, cache, and current endpoint IP |

**NXDOMAIN is not timeout:** NXDOMAIN is a **structured DNS response**, whereas timeout requires locating where the query went and why no reply arrived. A `SERVFAIL` after VPN connect may be a DNS forwarder loop or DNSSEC/trust issue, not a URL blocked at HTTP.

### 8.1. DNS Negative Cache

NXDOMAIN/NODATA can be cached per negative TTL/resolver logic (tied to SOA and implementation), causing queries to keep failing **even after VPN connects and the DNS record becomes valid again**. Conversely, a private A record cached while on VPN can persist on the client after disconnecting. Therefore record:

- **First failure time** and VPN transition times.
- Cache entries/TTL if exposed by the OS, and whether queries actually hit the network.
- Result of **querying the corporate resolver directly** (when authorized) vs. default application resolution.
- Separate caches in browsers/JVM/processes and `systemd-resolved`/Windows DNS Client.

**Do not treat flushing cache as “fixing DNS”.** It is a state-altering action that can cause a query burst; obtain authorization first and measure before/after.

## 9. Resolver Selection Order Is Not Just a List

**A list of DNS servers on an interface does not determine query order on every OS.** Mechanisms can include:

- DNS suffix routing: matching a **more specific domain** or routing-only domain.
- Windows NRPT/enterprise VPN DNS policy and interface DNS servers.
- Linux `systemd-resolved` per-link DNS, search domains, `~corp.example`, and `~.`.
- macOS resolver scoping/supplemental resolvers.
- Interface/link state, metrics, resolver reachability, caching, smarts, and concurrency.
- App runtime/DoH/proxies that **bypass** the OS resolver path.

### 9.1. The “Public DNS Is Faster So It Wins” Failure

If `192.168.1.1` quickly returns NXDOMAIN for `portal.corp.example` while corporate resolver `10.60.0.53` has the private A record yet was not chosen, the problem is **policy/suffix resolver selection**, not something fixed by raising DNS timeouts. Some clients send parallel queries or fall back per policy; do not cite “DNS server #1 always wins”, which is false across many systems.

### 9.2. Resolver Selection and IP Routing Are Two Separate Decisions

~~~text
DNS routing:
  Query portal.corp.example → 10.60.0.53

IP routing:
  Packet to DNS 10.60.0.53 → tun0? route/ACL for UDP/TCP53?

Result routing:
  DNS returns 10.80.12.45
  Packet HTTPS to 10.80.12.45 → tun0? route/firewall for TCP443?
~~~

Verify the **route to the DNS server** and the **route to the service IP** separately. DNS queries over VPN can succeed while HTTPS to a remote subnet fails due to a missing split-tunnel prefix, or the DNS server IP itself might fall outside VPN-pushed prefixes.

## 10. Windows: Collecting DNS/Route State Before, During, and After VPN

The commands below prioritize **read-only** inspection in Windows PowerShell/Terminal on the **failing host**. Do not start with `ipconfig /flushdns`, editing adapter DNS, or `route add/delete`.

~~~powershell
# Record timestamps and interface status.
Get-Date -Format o
Get-NetAdapter |
  Select-Object Name,InterfaceDescription,Status,InterfaceIndex
Get-NetIPInterface |
  Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,Dhcp,InterfaceMetric,ConnectionState

# Per-interface DNS lists, not always the actual query order.
Get-DnsClientServerAddress |
  Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,ServerAddresses
Get-DnsClientGlobalSetting
Get-DnsClient

# Windows DNS Client policy such as NRPT when configured.
Get-DnsClientNrptPolicy

# Routes and IP interface settings.
Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric
Get-NetRoute -AddressFamily IPv6
ipconfig /all
~~~

Some commands like `Get-DnsClientNrptPolicy` depend on modules/OS versions and permissions; **no policy entries** does not prove a third-party VPN client is not steering DNS differently. Native Windows VPN may appear in `Get-VpnConnection`, whereas Cisco/GlobalProtect/FortiClient/Always On VPN/third-party clients have their own telemetry; record **client product and version** rather than guessing from interface aliases.

### 10.1. Windows NRPT — Name Resolution Policy Table

**NRPT** can route DNS queries for a specific namespace to designated DNS servers and apply DNSSEC or enterprise policy requirements. **Model example**, not default output:

~~~text
Namespace/policy: .corp.example
DNS servers:      10.60.0.53, 10.60.0.54

Query portal.corp.example:
  Windows DNS client uses corresponding policy if configured/applied.

Query www.example.org:
  May follow normal resolver (per network/enterprise policy).
~~~

If the VPN reports Connected yet Windows NRPT never received `.corp.example` or the policy's DNS servers are unreachable, private names still fail. **Record effective policy before concluding**; Windows multi-homed behavior, Group Policy, and VPN clients can be more complex than “adapter #1 DNS”.

### 10.2. Windows: Default Queries vs. Specified Server

~~~powershell
# Pass 1: query via the active DNS Client resolution path.
Resolve-DnsName -Name portal.corp.example -Type A -DnsOnly
Resolve-DnsName -Name portal.corp.example -Type AAAA -DnsOnly

# Pass 2: query internal server directly only if test is authorized:
Resolve-DnsName -Name portal.corp.example -Server 10.60.0.53 -Type A

# Inspect OS cache (do not clear):
Get-DnsClientCache |
  Where-Object { $_.Entry -like '*corp.example*' }

# Route to DNS server and returned internal IP:
Test-NetConnection -ComputerName 10.60.0.53 -Port 53 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.80.12.45 -Port 443 -InformationLevel Detailed
~~~

**Important limitation:** `Test-NetConnection -Port 53` tests **TCP/53**, not directly **UDP/53**, so **TCP/53 PASS does not guarantee UDP DNS queries PASS**. `Resolve-DnsName -Server` tests that resolver directly and does not prove Windows NRPT/default app resolution selects it. Testing service IP/port confirms only network reachability, not TLS/HTTP.

## 11. Windows: Key Differences When VPN Connects/Disconnects

### 11.1. One Name Can Be Queried Across Multiple Interfaces

A Windows host can simultaneously have Ethernet, Wi-Fi, VPN tunnel, Hyper-V/WSL2/Docker virtual adapters, DHCP DNS servers, and corporate DNS policies. Windows DNS Client behavior depends on **NRPT, interface state, suffixes, cache, policy, and OS version**. Therefore:

- **Do not assume** “the first DNS in `ipconfig /all` is the only DNS queried”.
- Do not assume “lower interface metric always picks the DNS resolver” — IP routing and DNS client policy do not use the same algorithm.
- Do not assume `nslookup` uses the exact same policy as **every app using Windows DNS Client**; it is a **DNS query tool** that may query a different server.
- Do not assume `Resolve-DnsName -Server` proves NRPT when you are **forcing the server directly**.
- If only a service running under another Windows account fails, check **proxy, per-process DNS cache, VPN client integration, and security agents** for that service.

### 11.2. `Get-DnsClientNrptPolicy` and Group Policies

After gathering NRPT:

1. Record whether the namespace/suffix matches **`portal.corp.example`**.
2. Record the assigned DNS servers and **route/tunnel reachability** to each server.
3. Compare policy **with VPN on and after disconnect**: are there stale or unremoved policies?
4. If Always On VPN uses a **device tunnel** and **user tunnel**, check policy scope and the process's actual network; do not assume user-tunnel DNS applies to system services.
5. Inspect GPO/MDM/VPN profiles and third-party endpoint agents within your assigned scope. Do not modify local group policy for a “quick test”.

### 11.3. Native Windows VPN vs. Third-Party Clients

~~~powershell
# If using built-in Windows VPN profile and authorized to view:
Get-VpnConnection

# Some profiles belong to all-user scope, depending on permissions/policy.
Get-VpnConnection -AllUserConnection

# Which adapters/tunnels are actually active?
Get-NetAdapter | Sort-Object Name
route print -4
route print -6
~~~

`Get-VpnConnection` **does not reliably list every third-party-managed VPN**. With ZTNA/per-app VPN, an application can be routed by an intermediary service without a Windows default VPN route; use organization-approved VPN/ZTNA client logs/configs.

### 11.4. When Disconnecting Breaks External Networking

~~~text
Before VPN:
  Wi-Fi DNS 192.168.1.1 → www.example.org resolved

On VPN:
  corp.example → 10.60.0.53
  public queries → DNS per enterprise policy

Right after disconnect:
  NRPT retains stale entry "corp.example"
  or Wi-Fi DNS was overwritten with 10.60.0.53
  yet the route to 10.60.0.53 is gone.
  => public DNS can fail if all queries are forced to an unreachable DNS.
~~~

Do not rush to add `8.8.8.8` on the interface. That can leak internal names to public resolvers or violate managed DNS protection. Gather before/during/after state, inspect VPN client cleanup logs and pushed DNS configs, then propose profile/policy fixes.

## 12. Linux: `systemd-resolved` and Per-Link DNS

On many Linux desktops/servers, **`systemd-resolved`** manages DNS per interface and routing domain; some distros use NetworkManager, `resolvconf`, or another resolver. Always identify the active system before interpreting `/etc/resolv.conf`.

### 12.1. Preferred Read-Only Commands

~~~bash
# Inspect network interfaces, VPN tunnel if present, and actual routes.
ip -br address
ip -4 route
ip -6 route
ip -4 rule
ip -6 rule

# If systemd-resolved is used.
resolvectl status
resolvectl dns
resolvectl domain
resolvectl query portal.corp.example

# Check resolver config file: may point to stub.
cat /etc/resolv.conf
readlink -f /etc/resolv.conf
~~~

If `/etc/resolv.conf` contains `nameserver 127.0.0.53`, that is the common **`systemd-resolved` local stub**, **not the real corporate DNS address**. Use `resolvectl status` to see which link holds DNS `10.60.0.53`, routing-only domain `~corp.example`, and the DNS default-route flag. On systems without resolved, the tool may not exist or the service may be inactive.

### 12.2. Search Domains and Routing-Only Domains Differ

~~~text
Link Wi-Fi:
  DNS Servers: 192.168.1.1
  Domains: home
  DefaultRoute for DNS: yes

Link tun0 (VPN):
  DNS Servers: 10.60.0.53
  Domains: ~corp.example
  DefaultRoute for DNS: no (example)

Query portal.corp.example:
  Matches routing-only domain ~corp.example → VPN DNS.

Query www.example.org:
  Does not match corp.example → default resolver per policy.
~~~

In `systemd-resolved`, `~corp.example` is a **routing-only domain**, steering DNS queries with this suffix to the corresponding link without **turning it into a search suffix** for short names. A domain `corp.example` without `~` can participate in both domain routing and search expansion. `~.` is a **routing-only root domain** that prioritizes a link for names not matching a more specific suffix — often critical in full-tunnel DNS designs. If multiple links match domains of equal specificity, queries may go to multiple DNS servers depending on settings; do not assume a simplistic single order.

### 12.3. Linux NetworkManager When Used

~~~bash
# Active connections; view permissions depend on system.
nmcli connection show --active
nmcli device status
nmcli device show

# If the actual VPN interface such as tun0 is known:
nmcli device show tun0
~~~

NetworkManager may manage `ipv4.dns`, `ipv4.dns-search`, priorities, and link-specific settings, yet **reading `nmcli` directly may not show the final effective policy** if `systemd-resolved` or a VPN agent updates DNS via another path. Cross-check `nmcli` with `resolvectl status` and app queries.

### 12.4. OS Query vs. Direct Resolver Query

~~~bash
# Apps using standard libc/NSS typically follow the system resolver path.
getent ahostsv4 portal.corp.example
getent ahostsv6 portal.corp.example

# Query via systemd-resolved if present.
resolvectl query portal.corp.example

# Query corporate DNS directly, only when authorized.
dig @10.60.0.53 portal.corp.example A
dig @10.60.0.53 portal.corp.example AAAA

# Direct query with TCP flag to test fallback/ACL, only within incident scope.
dig +tcp @10.60.0.53 portal.corp.example A
~~~

`getent` can traverse NSS `files`, mDNS, and caches; `dig` queries the specified DNS server directly. Differences between them **may be the very clue to investigate**, insufficient by themselves to declare one side broken. When `dig` defaults to stub `127.0.0.53`, it also does not replicate app-specific DoH/proxies.

### 12.5. DNS Server Route and Service Route Differ

~~~bash
# Route to corporate DNS IP (query path).
ip -4 route get 10.60.0.53

# Route to internal IP returned by DNS (application path).
ip -4 route get 10.80.12.45

# If DNS/destination has IPv6, substitute exact addresses and use -6:
ip -6 route
~~~

If route lookup for the DNS server selects `wlan0` instead of `tun0`, DNS queries over VPN can time out even while `tun0` has an IP. If the DNS server route is right yet the route to `10.80.12.45` goes over Wi-Fi default, private DNS answers cleanly while HTTP times out — **that is a routing/split-tunnel prefix bug**, not something needing an A record change.

## 13. macOS: Scoped Resolvers and Per-VPN-Interface DNS

macOS structures DNS resolvers by scopes/supplemental domains. `/etc/resolv.conf` **does not reflect the full** DNS configuration when multiple services/VPNs exist. Compare:

~~~bash
# Read-only on an authorized Mac:
scutil --dns
scutil --nwi

# List network services first; service names can contain spaces.
networksetup -listallnetworkservices
networksetup -getdnsservers "Wi-Fi"

# Lookup via system path (if command is available).
dscacheutil -q host -a name portal.corp.example

# IP route to DNS and service; pick exact addresses for the incident.
route -n get 10.60.0.53
route -n get 10.80.12.45
~~~

These commands reflect different layers: `scutil --dns` gives DNS scopes/domains/resolvers, `networksetup` reads DNS on a network service, and `dscacheutil` tests system lookup; `dig` or `nslookup` may **not follow the same supplemental resolver selection** as apps using the macOS system resolver. **Do not judge macOS VPN DNS solely from `cat /etc/resolv.conf`.**

### 13.1. How to Read `scutil --dns`

Record:

- Which resolver has `domain: corp.example` or the appropriate supplemental match domain?
- Does `if_index` correspond to VPN `utunN` or a physical interface? Does the VPN create multiple `utun`s?
- Which resolver `nameserver` is listed and via which path is it reachable?
- Does domain search order / scoped resolution change when VPN goes up/down?
- Is there a split-DNS policy from a profile/MDM/per-app VPN, or app DoH/secure DNS?

**Avoid concluding “`utun2` = corporate VPN”** merely because the interface is named `utun`; macOS can have multiple tunnels from other apps. Record identity, interface, and VPN client logs.

## 14. DNS Query Path, IP Tunnel Path, and Application: Three Paths to Compare

A VPN client can configure **private DNS** to query over the tunnel while routing to the private service goes outside the tunnel, or vice versa. Example:

~~~text
VPN pushed:
  DNS: 10.60.0.53
  Search/routing domain: corp.example
  Route: 10.60.0.0/16 via tun0

Service private IP: 10.80.12.45
Missing route: 10.80.0.0/16

Diagnosis:
  dig @10.60.0.53 portal.corp.example → 10.80.12.45 (PASS)
  ip route get 10.80.12.45 → via Wi-Fi gateway (WRONG)
  curl portal.corp.example → timeout (likely taking wrong path)
~~~

**Evidence-based action:** Network/VPN team verifies remote prefixes/route advertisements/split-tunnel policy and adds/fixes prefixes with change approval if required by design. **Do not modify DNS** to mask a missing route, and do not change the machine-wide default route for one prefix.

### 14.1. Full Tunnel Does Not Automatically Guarantee Corporate DNS

~~~text
VPN route:
  0.0.0.0/0 via tun0 (may be split /1 routes in implementation)

Wi-Fi DNS:
  192.168.1.1

VPN DNS:
  10.60.0.53

If actual DNS resolver remains 192.168.1.1 or app DoH:
  Private hostname queries can go to public DNS view,
  even while most TCP traffic tunnels through the VPN.
~~~

Therefore always inspect **DNS selection**, not just `route print`. Some VPN clients have **DNS leak protection/kill switches** blocking queries outside the tunnel; if that policy misreads VPN state after disconnect, public DNS can time out **as designed by security** or due to a cleanup bug. Do not disable the kill switch just to “get Internet back” without approval.

## 15. Checking VPN Route to Resolver: UDP/TCP 53 and DNSSEC

Standard DNS usually tries **UDP/53 first** for ordinary queries; TCP/53 is used in cases such as large/truncated (`TC`) responses, DNSSEC data, and relevant transfer mechanisms. **UDP/53 PASS with TCP/53 FAIL** can produce **intermittent failures by name, record type, or answer size**, hard to catch with a single simple query.

### 15.1. Transport Matrix

| Check | What it determines | Caveats |
| --- | --- | --- |
| Default `Resolve-DnsName`/`resolvectl query` | Resolution via OS path matching the tool | Cache and resolver policy may participate |
| `dig @10.60.0.53 name A` | Direct DNS query (usually UDP) | Does not prove OS/app uses that server |
| `dig +tcp @10.60.0.53 name A` | DNS TCP/53 to specified server | Does not prove UDP/53 succeeds |
| `Test-NetConnection 10.60.0.53 -Port 53` | TCP/53 handshake | Not a UDP DNS check |
| Packet capture UDP/53 | Do query/reply cross the right interface? | Sensitive FQDN data; capture may drop packets |
| DNS response `TC=1` | Client may need TCP fallback | Check TCP 53 firewall, EDNS buffer, PMTU/tunnel |

### 15.2. DNSSEC, Clocks, and TLS-Based DNS

A resolver with **DNSSEC validation** enabled can return SERVFAIL when the DS/DNSKEY/RRSIG chain is broken, DNSSEC records are unreachable, or clock/TTL is invalid. Do not assume every SERVFAIL is a VPN path drop. If **DoT/DoH** is used between client and DNS provider, TLS/HTTP certificates/time/proxy become extra layers; queries may travel over TCP/853 or HTTPS/443 instead of UDP/53.

**Observation:** DNS-over-TLS/HTTPS is governed differently across OSes/browsers/VPN clients. Do not disable DNSSEC or TLS validation just to get DNS “answering”. If DNS interception/enterprise filtering is intentional, verify approved policy and never try to bypass it.

## 16. Browser DoH, App Resolvers, and Proxies Cause Divergence from OS

Many browsers have **Secure DNS / DNS over HTTPS (DoH)** or their own caches/process resolvers, depending on management policy. An app may use:

- OS DNS resolver (Windows DNS Client, macOS resolver, Linux glibc/`systemd-resolved`).
- Browser/embedded library **DoH** over HTTPS to a separate resolver, possibly controlled by VPN/enterprise policy.
- Runtime custom DNS (Go resolver, Java DNS caches, JVM TTL, Python async resolver, Node DNS functions).
- HTTP proxy / PAC / SOCKS where the **proxy resolves hostnames itself**.
- Service mesh egress gateway or TLS inspection proxy resolving origins.

### 16.1. Example Divergence Between App and OS

~~~text
Windows:
  Resolve-DnsName portal.corp.example → 10.80.12.45 (private)

Browser:
  Secure DNS configured to external DoH endpoint
  Query portal.corp.example through DoH → NXDOMAIN (public view)

Other browser with enterprise policy enforcing OS DNS:
  portal.corp.example → 10.80.12.45
~~~

This is **one hypothesis**, not to be inferred solely from differing outputs. Inspect **browser managed policies, DoH mode, developer network logs**, process proxy settings, and actual DNS requests sent. **Do not switch private FQDNs onto an external DoH resolver to test** if that violates security policy; use corp-approved tests and resolver telemetry.

### 16.2. HTTP Proxy and Remote DNS

~~~text
Client app → proxy.corp.example:8080
  HTTP CONNECT portal.corp.example:443
  Proxy resolves portal.corp.example → 10.80.12.45
  Proxy uses its own VPN/enterprise route

Client OS resolver:
  may never query portal.corp.example
  only needs proxy.corp.example reachable.
~~~

Here the laptop's DNS query does not represent the app's request path. HTTP 200 through a proxy while VPN is off **does not prove** the laptop has private DNS or a VPN route; the proxy may sit on the corporate network. Conversely, proxy `407 Proxy Authentication Required` is not a DNS error. Record **DIRECT vs. PROXY** and where the hostname is resolved.

### 16.3. Reading Proxy Settings Without Exposing Secrets

~~~powershell
# Windows: WinHTTP system proxy (read-only), not automatically the app's proxy.
netsh winhttp show proxy

# Print only environment variable names configured for proxy, avoiding values with passwords.
Get-ChildItem Env: |
  Where-Object { $_.Name -match '^(HTTP_PROXY|HTTPS_PROXY|ALL_PROXY|NO_PROXY)$' } |
  Select-Object -ExpandProperty Name
~~~

~~~bash
# Linux/macOS: print variable names only, not username/password inside proxy URLs.
env | cut -d= -f1 | grep -Ei '^(http_proxy|https_proxy|all_proxy|no_proxy)$'
~~~

On Windows, WinINet (user proxy), WinHTTP (service/system proxy), PAC, and app-specific proxies can be out of sync. `NO_PROXY`/bypass rules vary by runtime; do not assume every app parses wildcards/suffixes identically.

## 17. Multi-Layer Caches: DNS Changing Does Not Mean the App Changes Immediately

### 17.1. Cache Chain Across VPN Changes

~~~mermaid
flowchart LR
  APP["App/SDK/JVM cache"] --> OS["OS resolver cache"]
  OS --> LOCAL["Local stub/forwarder<br/>resolved, NRPT, CoreDNS"]
  LOCAL --> VPN["VPN corporate resolver"]
  VPN --> AUTH["Authoritative private zone"]
~~~

Not all five layers are always present. Each layer has its own TTL/negative cache and invalidation, so after VPN connects:

- The corporate DNS server returns the new record, yet the app uses the old A record.
- OS cache retains NXDOMAIN from before VPN, even though the corporate resolver now has a private record.
- Browser cache and OS cache have different TTLs; restarting the app may change results due to cache, **not a root-cause fix**.
- Reusing an existing TCP/TLS connection pool can send requests to the old IP even after new DNS queries return the right IP.

### 17.2. Inspect Cache Before Clearing

~~~powershell
# Windows OS DNS cache, read-only:
Get-DnsClientCache |
  Where-Object { $_.Entry -like '*corp.example*' } |
  Select-Object Entry,RecordType,TimeToLive,Data
~~~

~~~bash
# systemd-resolved lacks a single universal command listing all cache entries
# cleanly across all versions. Collect status/config/query first:
resolvectl status
resolvectl query portal.corp.example
~~~

Actions that **clear caches or alter TTLs**, such as `Clear-DnsClientCache` or `resolvectl flush-caches`, are **not part of the default read-only workflow**: run only when authorized, after saving TTL/query evidence. Flushing DNS can trigger a spike of queries to corporate resolvers.

## 18. Disconnecting VPN: Expected Failure, Stale Config, and DNS Leaks

A service **restricted to employees on VPN** may be designed to behave as follows:

~~~text
VPN ON:
  portal.corp.example → 10.80.12.45
  10.80.12.45 reachable over VPN

VPN OFF:
  portal.corp.example → unresolvable via public view / NXDOMAIN
  and private IP is unreachable.
  This may be a security requirement, not an incident.
~~~

Disconnect issues typically fall into **one of four categories**:

1. **Stale resolver configuration:** VPN disconnects yet DNS servers/NRPT/suffixes keep pointing to unreachable corporate DNS, causing public names to time out too.
2. **Stale route/firewall/kill switch:** Wi-Fi DNS server is right yet UDP/TCP 53 is blocked or routed into a down VPN interface.
3. **Stale DNS/application cache:** internal IP stays cached or pre-VPN public IP remains cached; may update on TTL expiry.
4. **Security architecture mismatch:** app expects internal names off VPN while policy forbids it; this is an **unmet access requirement**, not necessarily DNS misconfiguration.

### 18.1. Inspect Before Flushing Cache

| Post-disconnect observation | How to read it |
| --- | --- |
| `www.example.org` returns right public A/AAAA | Basic public DNS recovered |
| `portal.corp.example` returns NXDOMAIN | May match private-only policy |
| `portal.corp.example` still returns `A=10.80.12.45` | Cache/hosts/forwarding remains; check TTL and live query |
| Both public and private names time out | DNS resolver still routed via unreachable VPN, route/firewall/kill switch |
| Private hostname still works through proxy | Proxy has corporate DNS/path; does not prove laptop VPN is still up |
| DNS OK yet internal HTTP times out | Expected with no private route off VPN; do not change DNS |

### 18.2. “Clean Disconnect” Does Not Mean “Every Name Resolves”

A cleanly disconnected VPN session may need to:

- Restore DNS resolvers/suffixes/policies to the non-VPN network.
- Remove or deactivate VPN-only routes without blackholing public traffic.
- Ensure private domains **do not leak** to public DNS if corporate policy forbids off-VPN queries.
- Block private services when VPN is off (consistent with zero trust), unless the app is authorized via a separate ZTNA/proxy.
- Prevent stale DNS caches from keeping unauthorized private connections alive.

If the organization requires internal DNS queries never to leave the VPN, do not run `dig @8.8.8.8 portal.corp.example` to “check for NXDOMAIN”; that action **can disclose internal names**. Use authorized test hosts or existing DNS logs.

## 19. DNS Leak Protection, Kill Switches, and Avoiding Fail-Open

Some VPN agents/endpoint security suites force DNS for internal domains strictly to trusted corporate resolvers using firewall rules, DNS proxies, NRPT/suffixes, or interface bindings. Such mechanisms may **intentionally reject queries** when VPN is disconnected to prevent DNS leaks or public fallback.

### 19.1. What Is Good Security Behavior?

- Corporate suffixes are queried only against corporate DNS or a trusted private forwarding path.
- Public FQDNs outside enterprise scope still work per policy even off VPN if design allows.
- When the DNS tunnel is unavailable, private queries **fail closed** instead of falling back to untrusted public DNS.
- Apps do not disable certificate verification, private endpoint ACLs, or proxies.
- Logs record domain/query metadata with proper RBAC and retention; do not collect full DNS payloads for all employees indiscriminately.

### 19.2. Do Not Do These to “Diagnose”

- Do not remove VPN domains from NRPT, edit `/etc/resolv.conf`, add public DNS fallbacks, or change DNS priority on a production client without authorization.
- Do not disable the VPN kill switch or endpoint protection to compare behavior.
- Do not send corporate FQDNs to public recursive DNS/DoH outside policy as a control check.
- Do not delete VPN-managed routes/firewall rules or restart adapters on a machine running critical transactions without a change plan.
- Do not capture packets containing internal FQDNs, user identifiers, or sensitive DNS queries and post them publicly.

## 20. Private DNS in Hybrid Cloud and Route to Corporate Resolver

The VPN client may not query a DNS server directly at headquarters; DNS can traverse:

~~~mermaid
flowchart LR
  C["Remote user VPN client"] --> T["VPN gateway / SASE tunnel"]
  T --> D["Corporate DNS forwarder"]
  D --> CH{"Suffix routing"}
  CH --> ON["On-prem authoritative/private DNS"]
  CH --> IN["Cloud inbound Resolver<br/>AWS/Azure/GCP"]
  IN --> Z["Private hosted zone / Private DNS zone"]
  Z --> PE["Private endpoint FQDN → private IP"]
~~~

This forwarding chain has multiple failure points:

| Boundary | Typical symptom | Needed evidence |
| --- | --- | --- |
| Client → VPN DNS | DNS timeout right after connect | VPN interface/routes, UDP/TCP 53, capture/loss |
| VPN gateway → forwarder | Only remote users fail, office users PASS | DNS server ACL for VPN address pool, gateway logs |
| Forwarder → cloud resolver | Cloud-only hostnames SERVFAIL | Conditional forwarding suffix, inbound resolver IP, VPN/ER/DX/Interconnect |
| Private zone association | VPC A resolves private, VPC B resolves public | Zone links/VPC association, resolver view |
| Zone record → endpoint | DNS returns stale private IP | Record/IPAM/resource lifecycle, TTL |
| Private DNS success → private TCP | App times out to endpoint IP | Cloud routing/security policies, NAT, return path |

**A private DNS resolver returning the right record does not prove TCP to the private endpoint takes the right path.** Perform two separate route lookups: **client → DNS server** and **client → DNS-returned IP**.

### 20.1. Avoiding Resolver Loops

For example, an on-prem forwarder has a rule sending `privatelink.example` to the cloud resolver; the cloud resolver forwards the same suffix back on-prem via another rule. The result is query **looping**, timeouts, or SERVFAIL, potentially spiking CPU/QPS. Check:

- Suffix forwarding order, authoritative zone scope vs. conditional forwarder.
- Query logs/resolver metrics; repeated transaction patterns, TTL/timeouts.
- DNSSEC/EDNS TCP fallback if not a loop.
- Tunnel routes in both directions to inbound resolver IPs.

Do not delete forwarding rules in bulk; fix **the single broken rule** per design after confirming with owners across teams.

## 21. Designing Consistent T0/T1/T2/T3 Tests

Avoid “it worked yesterday, broke today” without measurement conditions. Use **the same host, same user/process, same FQDN/record type**, recording exact VPN connect/disconnect times and a public control check. On machines running critical work, do not disconnect VPN to test; use existing baselines/logs or an authorized lab environment.

### 21.1. Mandatory Matrix for a VPN DNS Case

| State | `portal.corp.example` via OS resolver | Query directed to corporate DNS | Public `www.example.org` | Route to DNS and private service |
| --- | --- | --- | --- | --- |
| **T0 — before VPN** | Per design: typically no private answer | May be unreachable/disallowed | Succeeds if Internet available | No VPN route |
| **T1 — VPN Connected** | Right private A/AAAA | Should answer properly if DNS path permitted | Per split/full-tunnel policy | DNS IP and private service IP use right path |
| **T2 — just disconnected** | Per design: fail closed or public view | Usually unreachable from client | Should recover if policy permits | VPN-specific routes removed/disabled |
| **T3 — reconnected** | Right private A/AAAA after propagation/cache | Answers right view | Per active VPN policy | DNS and service routes restored |

**Do not replace the matrix with a `ping`**, because ICMP can be blocked; nor query corporate DNS directly when VPN is off if policy forbids it. Every **PASS/FAIL** entry must include timestamp, error code, and actual resolver/IP, not just a summary judgment.

### 21.2. Minimal Dataset

~~~text
Incident ID / UTC timestamps:
Authorized private FQDN hostname:
Public control hostname FQDN:
Record type A/AAAA/CNAME:
Client OS/version, VPN client/vendor/version/profile:
Source process/user and machine/network context:
VPN state ON/OFF/roaming/reconnect:
VPN assigned IP/interface, physical source IP/interface:
DNS servers / suffix routing / effective NRPT/resolved/scutil:
Default DNS lookup result: RCODE, answer, TTL, elapsed time:
Explicit authorized server lookup result: RCODE, answer, TTL, elapsed:
Route to corporate DNS IP and returned service IP:
Query/reply observed on right interface (if captured):
Proxy/DoH/DoT/SWG path and DNS-resolving actor:
TCP/TLS/HTTP status after DNS resolution:
Hypothesis, evidence for/against, uncertainty:
~~~

### 21.3. Do Not Run T2 Tests on Live Production Flows

Disconnecting VPN can drop SSH/RDP, database connections, VDI, conference calls, and security workflows. If a test requires toggling VPN, use a **lab or approved window**, notify stakeholders, and keep out-of-band management access if needed. On reconnect, verify application DNS and routes rather than trusting the VPN client saying “Connected”.

## 22. Packet Capture: Proving Which Resolver Received the Query

When default queries diverge from direct DNS-server queries, or DNS times out while `ping` works, packet capture clarifies: **did the DNS packet leave the client, on which interface, to which DNS server, and what was the response/RCODE?**

### 22.1. Bounded Linux Capture Example

~~~bash
# Only when authorized, on the real VPN interface (e.g., tun0).
# -c and -s bound packet count and bytes; FQDNs remain sensitive data.
sudo tcpdump -i tun0 -nn -tttt -s 160 -c 80 \
  'host 10.60.0.53 and (udp port 53 or tcp port 53)'

# On physical interface, only if needed to check DNS leak policy:
sudo tcpdump -i wlan0 -nn -tttt -s 160 -c 80 \
  '(udp port 53 or tcp port 53)'
~~~

Syntax is **illustrative**: interface might be `wg0`, `tun1`, `ppp0`, or another virtual device; a full-tunnel host may show **inner DNS packets on the tunnel** and **outer encrypted VPN traffic on Wi-Fi**, not plaintext DNS to the ISP. Capturing `wlan0` and seeing no plaintext DNS **does not prove DoH/DoT is not leaving**; DoH can use HTTPS/443, DoT TCP/853, and apps can use proxies.

### 22.2. Reading Capture Results Alongside Queries

~~~text
2026-12-08 04:00:01.100 10.200.4.22.52174 > 10.60.0.53.53:
  DNS query id 51520 A portal.corp.example
2026-12-08 04:00:01.143 10.60.0.53.53 > 10.200.4.22.52174:
  DNS response id 51520 NOERROR A 10.80.12.45
~~~

If query and reply share the transaction ID and match source/port/interface, you have **DNS transport and answer evidence** for that transaction. However:

- The client might **not use the answer** due to app cache/response validation/another resolver race.
- A packet on the VPN interface does not prove the app's connection to `10.80.12.45` goes via VPN; route/capture TCP separately.
- Absence in capture may mean the query was **cached**, wrong filter/interface, DoH/DoT, app proxy, capture drops, or encapsulated DNS traffic.
- DNS queries/replies contain internal hostnames and potentially organizational details; keep only minimal needed portions, redact contents, and follow retention rules.

### 22.3. Default DNS Query Absent on `tun0`

~~~text
Client OS lookup: NXDOMAIN
Capture tun0: 0 queries for A portal.corp.example in test window
Capture Wi-Fi: query A portal.corp.example → 192.168.1.1, NXDOMAIN
VPN DNS metadata: ~corp.example not configured in resolved
Direct query @10.60.0.53 via VPN: private A 10.80.12.45
~~~

**Supported conclusion:** fault in **DNS resolver selection/suffix routing**; corporate DNS has the record and the tunnel can reach the server, yet the OS query went over Wi-Fi. No need to edit private zone records without evidence the authoritative record is wrong. Security-wise, this is a **DNS leak** if policy prohibits querying corporate names against public resolvers.

### 22.4. Windows and macOS Capture

On Windows, tools like `pktmon`, `netsh trace`, or network monitors can **capture packets yet require starting a session/config**, can generate large ETL files, and affect the system — **do not treat them as read-only commands**. Run only under approved procedures with capture filters, stop/cleanup, and redaction. On macOS, `tcpdump` can be used on the right `utunN`/Wi-Fi when authorized; do not guess tunnel names.

In tightly managed environments, prefer **existing VPN/DNS resolver logs**, endpoint-security flow logs, or operator-controlled diagnostic bundles instead of starting packet captures yourself.

## 23. DNS Troubleshooting Across Application Layers: TCP/TLS/HTTP

Suppose VPN DNS returns the right private A record:

~~~text
portal.corp.example → 10.80.12.45
DNS UDP/53 response → PASS
Route to 10.80.12.45 → tun0
TCP SYN to 10.80.12.45:443 → SYN/ACK
TLS verify hostname portal.corp.example → PASS
GET /health → HTTP 503
~~~

**Do not call this a DNS error.** DNS, routing, TCP, and TLS already passed measurement; HTTP 503 requires investigating gateway/backend/service health by request ID. Another case has DNS PASS yet TCP SYN gets no SYN-ACK due to VPN route/ACL/return path — that is a **post-DNS** fault.

### 23.1. Checking HTTPS While Preserving Hostname/SNI

~~~bash
# Only against a managed endpoint authorized for testing, short timeout.
# For HTTPS services, preserve hostname to test certificate/SNI.
curl --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s http=%{http_code}\n' \
  https://portal.corp.example/health
~~~

If the app uses a proxy, `curl` may read `HTTPS_PROXY`/`NO_PROXY`; `remote_ip` output can be the **proxy IP**, not the origin. Use `--noproxy '*'` only when direct traffic is policy-permitted and you are reproducing direct app behavior. Never disable TLS verification with `-k` to “fix” SNI/trust errors.

### 23.2. Pinning IP to Isolate DNS — In Authorized Lab

~~~bash
# Use IP 10.80.12.45 returned by corporate DNS;
# preserve Host and SNI from URL, do not change URL to https://10.80.12.45.
curl --noproxy '*' \
  --resolve portal.corp.example:443:10.80.12.45 \
  --connect-timeout 5 --max-time 15 \
  https://portal.corp.example/health
~~~

If IP-pinning PASSES while the default app FAILS and the app is confirmed direct, suspect **resolver selection/cache/answer** over routing. If both FAIL at TCP, suspect **route/firewall/server listener** over DNS. If IP-pinning PASSES while the browser FAILS via proxy, compare proxy routing/DoH before blaming system DNS.

### 23.3. Measuring gRPC, WebSocket, and UDP Separately

A service might work on TCP/443 while gRPC reports `UNAVAILABLE`, WebSocket upgrades are blocked by a proxy, or QUIC/HTTP3 uses UDP/443 outside the VPN. **Identical DNS does not guarantee identical protocol paths.** Record HTTP version, ALPN, proxy, source process, flow state, and actual destination. Never open all UDP just because the browser uses HTTPS.

## 24. Ten Evidence-Based Diagnostic Scenarios

### Scenario A — VPN Connected, Corporate DNS Reachable, Yet OS Queries Wi-Fi DNS

**Context:** Linux laptop uses `systemd-resolved`. VPN `tun0` has DNS `10.60.0.53`, yet routing-only domain `~corp.example` was not pushed/applied. Wi-Fi DNS `192.168.1.1` is default.

**Observations:** `resolvectl query portal.corp.example` returns NXDOMAIN; `dig @10.60.0.53 portal.corp.example A` returns `10.80.12.45`; capture sees default query on Wi-Fi. `ip route get 10.60.0.53` still picks `tun0`.

**Conclusion:** **Missing DNS split-domain routing**, not a missing private record or broken IP tunnel. Solution is the VPN/NetworkManager team fixing profile push/domain selection and verifying zero query leakage.

### Scenario B — DNS Right, Route to Private Service Missing

**Context:** VPN pushes DNS `10.60.0.53` and route `10.60.0.0/16`, omitting `10.80.0.0/16`.

**Observations:** Corporate DNS returns `10.80.12.45`; route lookup to DNS uses `tun0`, yet lookup to the service IP uses Wi-Fi default; TCP/443 times out.

**Conclusion:** **Missing split-tunnel route prefix**, not wrong DNS. VPN/network team inspects route advertisements and ACLs; do not edit A records or DNS priority.

### Scenario C — Windows NRPT Still Points to VPN DNS After Disconnect

**Context:** Windows VPN client has policy for `.corp.example` via `10.60.0.53`. After disconnect, apps calling public names also time out under specific resolver policy.

**Observations:** `Get-DnsClientNrptPolicy`/interface DNS and routes recorded before/during/after; DNS server still points to unreachable private address or firewall kill switch retains blocking rules; public control `www.example.org` FAILS.

**Provisional conclusion:** **Cleanup of DNS policy/route/security agent after disconnect** is suspected. Do not delete NRPT or disable protection immediately; need VPN client logs and policy owner to confirm expected state.

### Scenario D — DNS NXDOMAIN Cached Before Enabling VPN

**Context:** Employee opens `portal.corp.example` off VPN; public resolver returns NXDOMAIN. Right after VPN turns on, browser keeps reporting NXDOMAIN, while direct query to corporate DNS gets the private record.

**Observations:** `Get-DnsClientCache`/browser diagnostics hold negative cache; default lookup emits no new DNS packet or hits cache. Once TTL/cache expires via permitted mechanism, query reaches the corporate view properly.

**Conclusion:** **Stale negative DNS cache** across the VPN transition, possibly compounded by app cache. No need to edit authoritative zones if the corporate server record is right; VPN client design may need to handle cache transitions per policy.

### Scenario E — Browser DoH Differs from System

**Context:** Windows OS resolver uses corporate DNS and NRPT correctly; browser A uses a differently configured managed DoH; browser B uses OS resolver.

**Observations:** `Resolve-DnsName` returns private IP, browser B PASSES, browser A gets NXDOMAIN or public IP; browser policy/logs show DNS resolution via unmanaged DoH for the private suffix.

**Conclusion:** **Application DNS path** diverges from OS, risking private name leaks. Do not force public DoH to resolve internal FQDNs to test; browser/endpoint policy team fixes trust/split-DNS integration.

### Scenario F — Only Certain DNS Responses Fail Because TCP/53 Is Blocked

**Context:** DNS UDP/53 over tunnel works for small A records; larger/EDNS/DNSSEC queries truncate and require TCP fallback.

**Observations:** Small `A` queries PASS, large queries SERVFAIL/time out; capture shows DNS response `TC=1`; `dig +tcp @10.60.0.53` fails, firewall/VPN DNS ACL permits only UDP/53.

**Conclusion:** **Blocked DNS TCP/53 fallback path**, not total DNS unreachability. Inspect scoped ACLs, MTU/EDNS, and resolver logs before changing rules.

### Scenario G — On-Prem DNS Forwarder to Cloud Resolver Loops

**Context:** Remote VPN users query `service.privatelink.example` via corporate DNS. On-prem forwarder sends to cloud inbound resolver, yet cloud rule for that suffix forwards back on-prem.

**Observations:** Rising SERVFAIL/timeouts, forwarder logs repeating suffix, direct query to authoritative private view works; tunnel/VPN DNS routes reachable.

**Conclusion:** **Conditional forwarding loop** in hybrid DNS. Do not raise timeouts or open all DNS; fix forwarding ownership and authoritative zone boundaries with cloud/DNS teams.

### Scenario H — VPN Off Yet Internal Site Still Works via Proxy

**Context:** Laptop is off VPN and corporate private IP is unroutable, yet browser opening portal still gets HTTP 200.

**Observations:** Browser connects to enterprise secure web gateway/HTTP proxy, and the proxy resolves and reaches the origin over the corporate network; `route get <private IP>` on the laptop has no VPN path.

**Conclusion:** **Authorized proxy/ZTNA access**, not proof the VPN tunnel is still active or host DNS became private. During off-VPN acceptance testing, separate intended access policy from unintended bypass.

### Scenario I — IPv6 AAAA Takes Path Outside VPN

**Context:** Corporate resolver returns private A `10.80.12.45` and ULA AAAA `fd20:80::45`; VPN has IPv4 routes only, while laptop has IPv6 default via ISP.

**Observations:** IPv4 test PASSES, app picks IPv6 and TCP/443 times out; IPv6 route to `fd20:80::45` lacks VPN path or is blackholed. Both DNS A/AAAA records are accurate, yet IPv6 reachability fails.

**Conclusion:** **IPv6 tunnel routing/dual-stack policy mismatch**, not a wrong DNS A record. Review dual-stack design rather than disabling IPv6 or deleting corporate AAAA records by guesswork.

### Scenario J — DNS Server ACL Rejects New VPN Address Pool

**Context:** VPN client upgrade allocates client range `10.201.0.0/16` instead of `10.200.0.0/16`; corporate DNS server has recursion ACLs by source CIDR.

**Observations:** Network route/UDP 53 to `10.60.0.53` carries request/reply, yet DNS returns `REFUSED` or forwarder logs record unauthorized client; on-prem machines still resolve PASS.

**Conclusion:** **Resolver access policy not updated for new VPN IP pool**, not a missing route/tunnel; update ACL for the exact CIDR while ensuring public recursion stays closed.

## 25. Simulated Lab: Private DNS Before, During, and After VPN

This lab uses **hypothetical output** and does not require modifying real DNS/VPN. Simulated network:

~~~text
Client laptop:
  Wi-Fi: 192.168.1.24/24
  Wi-Fi gateway/DNS: 192.168.1.1

Corporate VPN when enabled:
  tun0: 10.200.4.22/32
  Corporate DNS: 10.60.0.53
  Split DNS routing-only domain: ~corp.example
  VPN routes: 10.60.0.0/16, 10.80.0.0/16

Private service:
  FQDN: portal.corp.example
  A record: 10.80.12.45, TTL=300
  HTTPS: TCP 443, TLS SNI=portal.corp.example

Public control:
  FQDN: www.example.org
  DNS view: public record (exact IP unimportant in lab)

T0 VPN OFF:
  corp.example query on home DNS -> NXDOMAIN
  www.example.org -> public A / working
  no VPN routes to 10.60.0.53 or 10.80.12.45

T1 VPN ON:
  resolved: tun0 DNS 10.60.0.53; domain ~corp.example
  portal.corp.example -> 10.80.12.45
  ip route get 10.60.0.53 -> tun0
  ip route get 10.80.12.45 -> tun0
  HTTPS /health -> 200

T2 VPN OFF:
  NRPT/resolved/adapter DNS restored to public design
  home DNS responds for public names
  corporate FQDN may still be cached for residual TTL

T3 VPN ON again:
  expected private DNS view and routes restored
~~~

### 25.1. Foundational Questions and Answers

**Question 1.** At T1, what proves split DNS is being applied to suffix `corp.example`?

*Answer:* Resolver policy `~corp.example` on `tun0` and default query `portal.corp.example` using corporate DNS `10.60.0.53`, receiving private A; confirmed by captures/query logs when needed. Reading only the DNS server list on `tun0` is insufficient.

**Question 2.** If at T1 `dig @10.60.0.53 portal.corp.example` PASSES yet `resolvectl query` returns NXDOMAIN, what is the strongest hypothesis?

*Answer:* **Resolver selection/suffix routing, cache, or different view**. First compare `resolvectl status`, query logs, cache, and source interface; the corporate server has the record, yet the OS/app may not be using it.

**Question 3.** If at T1 default DNS returns `10.80.12.45` yet HTTPS times out, should you change DNS?

*Answer:* Not based on current evidence. Check route to `10.80.12.45`, VPN ACLs, firewalls, TCP SYN/SYN-ACK, server listener, MTU, proxies, and return path.

**Question 4.** Why must routes to DNS IP `10.60.0.53` and portal IP `10.80.12.45` be checked separately?

*Answer:* One VPN prefix may be pushed while the other is not. DNS queries can PASS while HTTPS leaves over Wi-Fi and fails.

**Question 5.** At T0, private name returns NXDOMAIN — is that necessarily an incident?

*Answer:* No. It can reflect **intended private-only policy**, avoiding leaking internal addresses to off-VPN clients.

**Question 6.** At T2, private `A 10.80.12.45` still appearing in cache means the tunnel is still active?

*Answer:* No. Caches keep records up to TTL/lifecycle; routes to private IPs may already be removed. Distinguish **cached answers** from **live DNS queries/routes**.

**Question 7.** At T3, VPN is Connected yet only the browser still reports NXDOMAIN while the OS resolver returns private A. What to investigate?

*Answer:* Browser DoH/secure DNS, browser cache, DNS prefetch, HTTP proxy/PAC, and process-specific resolution, before editing authoritative DNS zones.

**Question 8.** When disconnecting VPN, public `www.example.org` also times out. What data should be collected?

*Answer:* Adapter DNS servers, NRPT/resolved/scutil policy, routes to public/corporate resolvers, kill switch/firewall, DNS query captures, and VPN client cleanup logs. Do not immediately add `8.8.8.8`.

### 25.2. Advanced Questions on DNS Transport and Routing

**Question 9.** Does Windows `Test-NetConnection 10.60.0.53 -Port 53` PASS prove UDP DNS PASSES?

*Answer:* No. That command tests **TCP/53**; use corresponding DNS queries/UDP captures or resolver logs.

**Question 10.** If a UDP DNS response has `TC=1` yet `dig +tcp` times out, what causes deserve investigation?

*Answer:* DNS TCP/53 blocked by firewall/route/ACL, or resolver TCP service failure; check EDNS/MTU and logs rather than concluding the record does not exist.

**Question 11.** `resolvectl status` shows `nameserver 127.0.0.53` in `/etc/resolv.conf`. Is that the corporate resolver?

*Answer:* No. `127.0.0.53` is typically the `systemd-resolved` **local stub**; check actual per-link DNS servers/domains via `resolvectl status`.

**Question 12.** With `~corp.example` and `~.` on `tun0`, what is the main difference?

*Answer:* `~corp.example` routes DNS for a specific domain/suffix; `~.` is the root routing-only domain, which can steer many other name queries onto the VPN link if no more specific match exists, per policy.

**Question 13.** On Mac, `cat /etc/resolv.conf` lacks corporate DNS yet `scutil --dns` has a supplemental resolver. Can you immediately call VPN DNS broken?

*Answer:* No. macOS uses **scoped/supplemental resolvers**; `/etc/resolv.conf` does not show the full configuration. Test system resolution and the right interface.

**Question 14.** Only short hostname `portal` fails while FQDN `portal.corp.example` PASSES. What should you inspect?

*Answer:* DNS search suffixes, `ndots`, domain order, mDNS/LLMNR/hosts/NetBIOS, and app resolvers, without modifying authoritative A records.

**Question 15.** An FQDN returns right private A and right ULA AAAA, yet the app selects IPv6 and times out. Is this a wrong DNS answer?

*Answer:* Not necessarily. AAAA may be accurate DNS-wise; check **IPv6 VPN routes/policy/return path**, Happy Eyeballs, and client address-family handling.

**Question 16.** On Windows, is Wi-Fi's first DNS server forced to be the resolver for all hostnames?

*Answer:* No. NRPT, interface/suffix policies, client cache, multi-homed behavior, and VPN/security agents can decide by domain/context.

**Question 17.** Is querying a public DNS server directly for `portal.corp.example` a good control check in a corporate private-only environment?

*Answer:* No unless authorized; it can create a **DNS leak**. Use corporate-approved labs/logs/policies to confirm split DNS.

**Question 18.** Why does an HTTPS request through an HTTP proxy PASSING while VPN is off not prove the laptop has a private route?

*Answer:* The laptop's TCP peer is the proxy; the **proxy** may resolve and connect to the portal over the corporate network via its own path.

### 25.3. Synthesis Questions

**Question 19.** Corporate DNS returns `REFUSED` for new VPN clients in `10.201.0.0/16`, while on-prem still PASSES. What to investigate?

*Answer:* Resolver ACL/recursion policy by **source VPN address pool**, VPN gateway SNAT, authentication, and policy logs. `REFUSED` is a response, distinct from timeout.

**Question 20.** On-prem and cloud DNS forwarders continuously return `SERVFAIL` for a private zone while packets reach each other normally. What evidence proves a loop?

*Answer:* Bidirectional conditional forwarding rules, authoritative zone ownership, repeating resolver query logs, transaction patterns/TTL, and timeouts. Do not increase retries indefinitely.

**Question 21.** After VPN turns on, the old A record inside a JVM stays in use even though OS `resolvectl query` is right. Conclusion?

*Answer:* Likely **application/runtime DNS caching** or connection pooling, not a wrong corporate resolver; read TTL/cache/process lifecycle with authorization.

**Question 22.** When VPN reconnects, public names work yet private names fail for only one user profile. Where to investigate?

*Answer:* Per-user VPN profile, NRPT/GPO/MDM scope, app proxy/DoH/cache, identity/per-app policy; compare on the same host with an authorized user profile and corresponding logs.

**Question 23.** Corporate DNS returns the private IP, yet `curl` uses `HTTPS_PROXY` and `curl -w remote_ip` prints the proxy IP. What can you infer?

*Answer:* The client connected to the **proxy**. Origin DNS/path behind the proxy is still unknown; collect proxy logs and actual request correlation.

**Question 24.** Why does `ping portal.corp.example` returning “Request timed out” not prove VPN DNS is broken?

*Answer:* If the hostname resolved to an IP, DNS may be fine; ICMP echo may be blocked, route/firewall/server may drop it, or ping picked an unreachable IPv6 family.

**Question 25.** After fixing split DNS routing, positive tests PASS yet the private hostname is still queried against public DNS in parallel. Is the fix complete?

*Answer:* No. Run **negative security tests**: corporate domains must go only to trusted DNS per policy, with no leaks/fail-open; meanwhile public DNS and IPv4/IPv6 operate as designed.

**Question 26.** When is it acceptable to change production DNS, VPN routes, or firewalls?

*Answer:* Once the boundary is established via time-aligned configs/queries/routes/logs, with an owner, change approval, backup/rollback, and a positive/negative test matrix; never based solely on one `nslookup` or browser error.

## 26. Common Pitfalls When Diagnosing VPN DNS

| Wrong inference | Why insufficient | Alternative evidence |
| --- | --- | --- |
| VPN Connected means internal DNS definitely works | Tunnel/session ≠ resolver policy/reachability | DNS policy + route to DNS IP + query/reply |
| `dig @corp-DNS` PASS ⇒ OS DNS is right | Tests only **one server**, not resolver selection | OS lookup + policy + packet path |
| `nslookup` FAIL ⇒ internal server is down | May query wrong server, cache/suffix, ACL | Target exact server when authorized + route/log |
| Private DNS A right ⇒ HTTP must work | Route to service IP/firewall/TLS/app are independent | TCP handshake + TLS verify + HTTP |
| Wi-Fi adapter DNS #1 always beats VPN DNS | NRPT/scoped/suffix policies are nuanced | Effective policy/actual DNS packets |
| Public DNS fallback is always a safe fix | Can leak private FQDNs and bypass security | Accurate split DNS, fail closed |
| NXDOMAIN when VPN off is always a bug | May match private-only policy | Expected access/security matrix |
| A record remaining after disconnect ⇒ VPN still active | Cache/TTL persists until expiry | Route/link state + live packets |
| Clearing DNS cache fixes root cause | Alters state temporarily, loses evidence | Cache/TTL and root cause in policy/forwarder |
| TCP/53 PASS means UDP/53 also PASSES | Different transports | DNS UDP probe/log and TCP fallback test |
| Incomplete VPN traceroute hops mean DNS is broken | Tunnels/firewalls may suppress ICMP | Route tables + traffic counters + resolver logs |
| Browser fails means OS DNS is broken | Browsers have DoH/cache/proxies | Browser policy/netlog + OS DNS results |
| Editing hosts file fixes DNS thoroughly | Overrides one host only; breaks TLS/TTL/security | Authoritative source record/forwarding |
| Full tunnel guarantees no DNS leaks | App DoH/secure DNS or endpoint agents can differ | Actual DNS/proxy flow and security policy |
| One healthy DNS server means whole pool is healthy | Multiple IPs/servers/AZs, per-client selection | Test authorized servers, query logs |

## 27. DNS Decision Tree When VPN Connects or Disconnects

~~~mermaid
flowchart TD
    A["App cannot reach hostname"] --> B["Record VPN state, UTC, source process, FQDN, query type"]
    B --> C{"App uses OS DNS<br/>or proxy/DoH/custom resolver?"}
    C -->|"Proxy / DoH / custom"| D["Check actual resolving actor and policy"]
    C -->|"OS DNS"| E["Collect NRPT / resolved / scutil and per-interface DNS"]
    D --> F{"DNS answer matches private/public view?"}
    E --> F
    F -->|"NXDOMAIN / NODATA"| G["Check suffix, authoritative zone, negative cache, resolver view"]
    F -->|"SERVFAIL / REFUSED"| H["Forwarding/DNSSEC, resolver ACL, client pool"]
    F -->|"Timeout"| I["Route to DNS server, UDP/TCP53, tunnel, firewall, capture"]
    F -->|"Unexpected IP"| J["Split view, CNAME/AAAA, DoH/proxy, cache/TTL"]
    F -->|"Right IP"| K{"Route to service IP<br/>uses right VPN path?"}
    K -->|"No"| L["VPN route/prefix, PBR, IPv6, CIDR overlap, ACL"]
    K -->|"Yes"| M{"TCP/TLS/HTTP outcome?"}
    M -->|"TCP fail"| N["Firewall, VPN data path, server/return route, MTU"]
    M -->|"TLS fail"| O["SNI/SAN/CA, clock, proxy inspection"]
    M -->|"HTTP fail"| P["App/auth/upstream status and request ID"]
    M -->|"PASS"| Q["Verify T0/T1/T2/T3 and negative tests"]
    G --> R["Correlate query logs + route/flow evidence"]
    H --> R
    I --> R
    J --> R
    L --> R
    N --> R
    O --> R
    P --> R
    R --> S["Narrow-scope change only, with owner and rollback"]
    S --> Q
~~~

**Always ask: “Which DNS server was the real query sent to?”** Until known, editing A records, routes, or clearing DNS caches may not affect the application's actual queries.

### 27.1. Decision Boundaries of Each Tool

| Tool/source | Can prove | Does not prove by itself |
| --- | --- | --- |
| `Get-DnsClientServerAddress` | DNS servers assigned per Windows interface | App actually uses one of them |
| `Get-DnsClientNrptPolicy` | Reported NRPT rules | DNS query traversed VPN |
| `resolvectl status` | `systemd-resolved` DNS servers/domains per link | Browser DoH/proxy uses it |
| `scutil --dns` | macOS resolver scopes/supplemental domains | A DNS packet reached the right server |
| `dig @resolver` | Queried resolver returned answer/RCODE | OS/app picks that resolver by default |
| `ip route get DNS-IP` | Route lookup in current namespace/context | Remote VPN gateway/firewall definitely allows it |
| `Test-NetConnection DNS-IP -Port 53` | TCP/53 connect can complete | UDP/53 or private record exists |
| `tcpdump` | Packet appeared in chosen interface/filter/time window | Absent packet = packet never sent |
| VPN/DNS logs | A transaction or rule within log scope | HTTP app request succeeded |
| `curl https://FQDN` | HTTP outcome per client/proxy settings | Direct private path when app uses proxy |

### 27.2. How to Write Bounded Conclusions

- “Corporate DNS `10.60.0.53` returned `10.80.12.45` **when queried directly via VPN**”: does not prove the OS selected this server.
- “OS query at T1 traversed `tun0` and received private A in capture for the same transaction”: strong evidence for DNS path, not proof of HTTPS path.
- “Route to service IP picked `tun0`, TCP SYN/SYN-ACK/ACK recorded”: supports transport, does not prove TLS/HTTP.
- “TLS verify and HTTP 200 from the right identity”: proves the tested operation, does not prove all users/regions/IPv6.
- “T2 private name fails closed, public names work”: matches design when policy requires it.

## 28. 16-Step Field Runbook

1. **Lock symptom:** process/app, private FQDN, record type A/AAAA, URL/port, UTC timestamp, DNS/TCP/TLS/HTTP error, and request ID.
2. **Classify VPN:** client/vendor/profile/version, split/full tunnel, per-app/ZTNA, DNS security/kill switch, Wi-Fi/LAN/cellular, dual-stack.
3. **Collect T0/T1/T2/T3 states** from logs or authorized lab; do not disconnect production VPN to verify.
4. **Collect interface/resolver configs:** Windows DNS servers/suffixes/NRPT, Linux resolvectl/NetworkManager, macOS scutil, and app-specific proxy/DoH.
5. **Identify resolving actor:** OS resolver, browser DoH, runtime cache, HTTP proxy, container/WSL2/CoreDNS; do not assume `nslookup` represents the app.
6. **Check private FQDN:** A/AAAA/CNAME, TTL, RCODE, public/private answer; compare with corporate authoritative record and expected split view.
7. **Check public control hostname:** same source/time, separating general DNS failure from internal-suffix failure; use valid test names.
8. **If DNS fails:** route/ACL to resolver, UDP/TCP 53 or DoH/DoT, server ACL, forwarder/suffix, DNSSEC, cache/negative TTL.
9. **If DNS returns right IP:** route lookup to **service IP**, VPN prefixes, source/PBR, IPv4/IPv6, CIDR overlap.
10. **Check TCP on exact flow:** SYN/SYN-ACK/RST/timeout, VPN gateway/firewall, NAT/return path; not just ping.
11. **Check TLS/HTTP:** preserve hostname/SNI and verify; read app/proxy/gateway HTTP status and request ID, ruling out post-DNS bugs.
12. **Gather time-aligned evidence:** DNS queries/captures on right interface, VPN client/gateway logs, forwarder/resolver logs, host security events.
13. **Evaluate transitions:** clean policy removal after disconnect, cache, DNS leak protection, public DNS recovery, intentional ZTNA exceptions.
14. **Isolate root cause:** identify the **first** boundary deviating from expected design, certainty level, and untested hypotheses.
15. **Propose minimal fix:** VPN DNS suffix/NRPT, route to DNS/service IP, resolver ACL/forwarding, cache policy, or app proxy; change approval and rollback.
16. **Verify:** same process/FQDN T1/T2/T3, A/AAAA, DNS flow, TCP/TLS/HTTP, public control, negative leak/fail-open tests, and monitoring.

### 28.1. Pre-Change Checklist

~~~text
Does the app actually use OS DNS, DoH, or proxy?
Are actual DNS server and interface at T1 confirmed?
Does corporate DNS return the right record via trusted path?
Does VPN pushed suffix/domain match FQDN?
Are route to DNS IP and UDP/TCP53 query/reply on the right tunnel?
Is the separate route to private service IP on the right tunnel?
Are IPv6/AAAA, search suffixes, PBR, or CIDR overlap impacting it?
Is there browser/JVM/system negative cache or TCP connection pool?
Which T2 failure is expected security posture vs. cleanup bug?
Is there a DNS leak/public fallback violating policy?
Which users/profiles/regions/tenants does the change affect?
Are owner, baseline, change approval, rollback, and negative tests in place?
~~~

### 28.2. Evidence Priority Order

1. **Actual app error** at DNS/TCP/TLS/HTTP phase, exact request/time.
2. **Effective resolver policy** of the user/process/interface.
3. **Live query/response** on exact server, interface, and time window.
4. **Route/ACL** to corporate DNS IP and destination private service IP.
5. **Authoritative/forwarder/VPN gateway logs** and endpoint security telemetry.
6. **Controlled differential test** across T0/T1/T2/T3.

A reliable conclusion correlates relevant points, **without necessarily having packet captures everywhere**. If capture permissions are missing, state the evidence limitation clearly and ask DNS/network teams for authorized telemetry.

## 29. Safe Remediation and Security Acceptance

The options below are **design change categories**, not commands to run immediately in production:

| Evidence-backed cause | Remediation for owner/approval consideration | Verification |
| --- | --- | --- |
| VPN fails to push private routing suffix | Fix VPN profile/NRPT/routing-only domain for exact domain | OS queries trusted corporate DNS, no Wi-Fi leak |
| Corporate resolver returns REFUSED for new VPN pool | Update recursion ACL for assigned VPN pool/subnet | Valid pool NOERROR, unauthorized sources still denied |
| Missing VPN route to corporate DNS | Fix prefix/route policy to DNS IP | UDP/TCP 53 queries/replies traverse tunnel |
| DNS right yet private service route missing | Fix routes/allowed prefixes per design | TCP/TLS/HTTP follow right path, public route intact |
| DNS forwarder loop/SERVFAIL | Fix conditional forwarding and authoritative zone ownership | Queries stop looping, SERVFAIL drops, other zones stay healthy |
| Public DNS selected for internal suffix | Fix NRPT/resolved/scutil/browser managed DoH policy | Private FQDNs never hit public resolver |
| Stale VPN DNS/routes remain at T2 | Fix VPN client cleanup/profile lifecycle | Public DNS recovers cleanly after disconnect |
| Negative cache too long across VPN transition | Design owner-approved bounded cache invalidation/TTL | Reconnect works post-propagation without DNS storms |
| App uses HTTP proxy with wrong DNS view | Fix proxy DNS/egress policy or approved exception | Actual app peer and origin resolution right |
| Only AAAA route fails | Complete IPv6 VPN routing/ACL or DNS design | A/AAAA and IPv4/IPv6 follow supported topology |

### 29.1. Positive Tests

- **VPN ON:** private FQDN goes via valid corporate resolver, returns right A/AAAA/CNAME, emits no queries to public resolvers against policy.
- Routes to **DNS server** and **service IP** pick the right tunnel/next hop; UDP/TCP DNS and app TCP/TLS/HTTP PASS.
- Public control names work per full/split-tunnel DNS design without triggering captive portal/resolver loops.
- **VPN OFF:** public DNS recovers per policy; private-only services are inaccessible off VPN except via approved ZTNA/proxy paths.
- **VPN reconnect:** DNS policy/routes re-establish; apps do not stay stuck on stale caches/connection pools past TTL/expected behavior.
- HA check: valid DNS servers/VPN gateways/source device cohorts/OS variants are all observed, not just one passing laptop.

### 29.2. Negative Security Tests

- Internal FQDNs are **never sent to external public resolvers/DoH** against rules; verify via trusted DNS telemetry or authorized lab rather than intentionally querying public resolvers.
- When VPN is OFF, private-only services **cannot be reached directly**; proxy/ZTNA exceptions require policy and audit.
- Unauthorized users/devices **cannot use corporate DNS recursion/private zones** out of scope.
- When corporate resolvers are unavailable, policy must **fail closed** for protected suffixes, without falling back to public if forbidden.
- Never disable kill switch, endpoint security, TLS verification, or VPN access controls during diagnostics.

### 29.3. Backup, Rollback, and Monitoring

1. Identify config sources: VPN profile, GPO/MDM, per-link DNS, DNS forwarder, cloud private zone/Resolver rules, host security policy.
2. Snapshot effective baseline configs and monitoring per permissions; identify owners and blast radius across OS/profiles/sites.
3. Define rollback triggers: rising public DNS timeouts, internal name leaks, unexpected SERVFAIL/NXDOMAIN, overloaded resolver QPS, reconnect failures.
4. Post-change, monitor DNS latency/RCODE distribution, VPN connection/reconnect errors, TCP/TLS/HTTP SLOs, and packet/flow security telemetry.
5. Compare against unaffected cohorts; do not let overall success rates hide failing IPv6, Windows/macOS, or remote-site groups.

## 30. VPN DNS Incident Report Template

~~~text
Incident ID, owner, UTC window, timezone/clock offset:
Client OS/version, VPN vendor/client/version/profile:
Source device/user/process identity (redacted), hostname FQDN:
Wi-Fi/LAN/cellular interface, local address/gateway, VPN interface/IP:
VPN T0/T1/T2/T3 states and connect/disconnect timestamps:
DNS servers per interface, search suffix and domain-routing/NRPT policy:
Windows Get-DnsClientNrptPolicy / Linux resolvectl / macOS scutil:
DNS resolving actor: OS, browser DoH, SDK, HTTP proxy, container/WSL2:
DNS query A/AAAA/CNAME, default resolver result/RCODE/TTL:
Explicit authorized corporate resolver result/RCODE/TTL:
DNS authoritative/private view, forwarder, conditional zone:
Negative/positive caches and connection pooling context:
DNS query source IP:port, server IP:port, UDP/TCP/DoH/DoT transport:
Route to DNS IP and route to service IP, IPv4/IPv6:
VPN gateway/policy ACL/forwarder logs, post-NAT source address:
Packet capture interface/filter/snaplen/time/packet drops (if allowed):
Evidence of DNS leak or fail-closed handling after disconnect:
Application proxy/PAC/SOCKS/HTTPS_PROXY/NO_PROXY actual peer:
TCP SYN/SYN-ACK/RST, TLS validation/SNI, HTTP status/request ID:
Hypotheses supported/refuted, evidence gaps and confidence:
First failure boundary, root cause and contributing factors:
Minimum change proposal, owner, affected users/sites/security impact:
Change approval, baseline/backup, rollback plan:
T0/T1/T2/T3 positive tests, negative security tests, monitoring:
~~~

### 30.1. Example Evidence-Based Conclusion

> **Symptom:** Linux laptop using VPN `tun0` cannot open `https://portal.corp.example` after connecting; browser reports name not found, while office machines access it normally.
>
> **DNS evidence:** Corporate resolver `10.60.0.53` returns `A=10.80.12.45` when queried directly via tunnel; source route to resolver picks `tun0`. `resolvectl status` shows `tun0` has DNS `10.60.0.53` yet **lacks `~corp.example`**; by default the OS sends queries to Wi-Fi DNS `192.168.1.1` and gets NXDOMAIN. Time-aligned DNS resolver/packet logs confirm the query path.
>
> **Route evidence:** Route to private service `10.80.12.45` already picks `tun0`. No successful HTTP attempt from the app yet because default OS lookup has not returned the right IP; no evidence of backend service failure.
>
> **Conclusion:** **Missing DNS routing-only domain in the VPN profile** causes corporate FQDNs to be queried via the local resolver; the private authoritative record and tunnel route to the DNS server are proven working. This may also constitute a **DNS leak** under corporate policy.
>
> **Action:** VPN/profile team configures suffix `corp.example` to trusted DNS for the affected client cohort under change approval; keep security policies intact and add no public fallback. Verify OS query, negative DNS leak test, TCP/TLS/HTTP, public control, and VPN disconnect/reconnect cleanup.

## 31. Key Takeaways

**DNS on VPN connect/disconnect is a problem of selecting the right resolver in the right state, not just “which DNS server the machine lists”.** Split tunneling governs IP routes; split DNS/NRPT/`systemd-resolved`/macOS scoped resolvers govern which server handles a hostname; split-horizon/conditional forwarding governs private vs. public answers. **DoH/proxies, multi-layer caches, and IPv6** can make applications differ from `dig` or `nslookup`.

An effective troubleshooting sequence is: **lock T0/T1/T2/T3 and actual app resolver → read DNS servers/suffixes/NRPT/link policies → compare default lookup against trusted corporate resolver → check RCODE/A/AAAA/CNAME/TTL → check route and UDP/TCP 53 to DNS server → check separate route to service IP → verify TCP/TLS/HTTP/proxy path → collect logs/captures at the right hop → isolate first boundary diverging from design → apply minimal approved fix with rollback → verify both valid access and zero DNS leakage when VPN is off**. Never “quick fix” with public DNS, mass cache flushes, disabling kill switches, or opening firewalls by guesswork.
