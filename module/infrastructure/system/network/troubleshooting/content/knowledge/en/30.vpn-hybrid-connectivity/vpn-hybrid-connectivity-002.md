# Checking Pushed Routes, Split Tunneling, and Default Routes

A user reports: **“VPN is Connected, internal sites don’t load, yet the Internet still works.”** The operator sees the VPN connection name in the operating system and assumes routes were installed. However, the client host itself selected the Wi-Fi default route for the internal server address; or a VPN route exists, yet a LAN route with a **more specific** overlapping CIDR prevents packets from entering the tunnel. Conversely, a user might reach the intranet fine while all Internet services are slow or failing because the VPN applied a **full tunnel** to non-corporate traffic as well.

These cases cannot be resolved by restarting the VPN repeatedly or changing the default gateway by guesswork. You must know **what routes the VPN server advertises/specifies**, **which routes the client actually installed**, **which route the kernel selects for a specific destination IP**, **whether packets enter the right tunnel**, and **whether the return path from the internal network works**.

This lesson belongs to the **VPN and Hybrid Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is practicing the diagnostic workflow from symptom and blast radius through DNS, IP, routing, TCP, TLS, HTTP/gRPC, tunnels, and logs; confirming the cause through measurement rather than changing configs by guesswork.

**Example scope:** internal office network **10.40.0.0/16**, application server **10.40.12.20**, home subnet **192.168.1.0/24**, VPN client address **10.250.0.6**, LAN gateway **192.168.1.1** are illustrative. Addresses **198.51.100.10**, **203.0.113.80**, and domain **corp.example.test** are used for documentation examples, not live servers. Production changes to routes, DNS, VPN security policies, or client profiles must be authorized and have a rollback.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **VPN Connected**, **routes provided by the VPN side**, **routes accepted/installed by the client**, and **routes selected by the kernel for a specific packet**.
2. Explain **split tunnel**, **full tunnel**, **default route**, and how the default route is split into **0.0.0.0/1 + 128.0.0.0/1** in some clients.
3. Use **longest-prefix match**, **metric**, **source address**, **policy routing**, and **IP family** to read routing tables, rather than looking only at the default line.
4. Distinguish **route-based VPN**, **policy-based IPsec**, **OpenVPN route push**, **WireGuard AllowedIPs**, and **BGP route propagation** in hybrid networks.
5. Read actual status and routes on **Windows, Linux, and macOS** using safe commands.
6. Separate routing faults from **split DNS, proxy/PAC, NAT, firewalls, security groups, IPsec traffic selectors, MTU**, and asymmetric return paths.
7. Build a test matrix for before/after VPN, IPv4/IPv6, and client/server; write an evidence-based conclusion, approved remediation, and verification.

## 2. Reference Model: A VPN Client Is Not the Whole Hybrid Network

~~~mermaid
flowchart LR
    APP["Client laptop / application"] --> RT["Kernel route lookup"]
    RT -->|LAN / Internet| WIFI["Wi-Fi gateway / ISP"]
    RT -->|Tunnel route| TUN["VPN interface / tunnel"]
    TUN --> GW["VPN gateway / concentrator"]
    GW --> HUB["Transit / on-prem / cloud routing"]
    HUB --> SVC["Server 10.40.12.20:443"]
    SVC -->|Response path| HUB
    HUB --> GW
    GW --> TUN
~~~

This is a logical diagram. The VPN may use **IPsec/IKEv2, SSL/TLS, WireGuard, OpenVPN**, or SD-WAN; it may terminate on a firewall, cloud VPN gateway, appliance, or endpoint agent. A VPN client **establishing a secure tunnel** does not prove the internal network has **return routes, firewall permits, or DNS** to every subnet.

### Five Layers to Measure Separately

| Layer | Question | Appropriate evidence |
| --- | --- | --- |
| **Control/session** | Has the VPN authenticated, and are the IKE/TLS session and tunnel active? | Client/gateway logs, handshake, SA status |
| **Route provisioning** | Which prefixes/default routes are configured or pushed to the client? | VPN profile/server push, BGP advertisements/config |
| **Effective route** | Which interface/next hop/source IP does the client select for the **exact destination IP**? | Route lookup, policy rules, route table |
| **Dataplane** | Do real packets enter the tunnel, reach the peer/server, and get a reply? | Counters, TCP SYN/SYN-ACK, two-sided captures |
| **Application** | Are DNS, TLS SNI, HTTP Host, gRPC, or proxy settings right? | Resolver/client/proxy/application logs |

**If route provisioning is right but the effective route is wrong, do not blame the server yet. If the effective route is right but packets do not return, check both the tunnel and the return path.**

## 3. Terms Frequently Conflated

| Term | Short definition | Common trap |
| --- | --- | --- |
| **Tunnel up** | Channel/association established according to client/gateway | Does not prove individual subnets are reachable |
| **Pushed route** | Route or routing intent supplied by the VPN mechanism/profile | Client may ignore it, fail to install it, or install it in the wrong table |
| **Installed route** | Route appearing in a routing table | Does not prove it is selected for every packet |
| **Effective route** | Route and egress interface the kernel selects for a lookup context | May differ due to policy routing, source, or IP family |
| **Split tunnel** | Only a subset of traffic is routed via VPN; the rest goes local/other path | Splitting may be by prefix, domain, app, or identity |
| **Full tunnel** | Most/all in-scope traffic is sent through the VPN | Does not necessarily mean every IPv4/IPv6/app/proxy flow enters the tunnel |
| **Default route** | Fallback route IPv4 **0.0.0.0/0** or IPv6 **::/0** | A more specific route still wins |
| **VPN gateway** | Peer/hop receiving the tunnel or forwarding to other networks | Not always shown as an IP next hop in the client |
| **Return route** | Path from the server/destination network back to the client source address | Correct forward path with wrong return path still times out |

There is no universal rule that **every VPN automatically “pushes routes”**. For example, OpenVPN has a push mechanism; WireGuard typically relies on **AllowedIPs/client orchestration**; site-to-site may use **BGP dynamic routes** or **static routes**. Vendor names such as “route injection”, “split tunneling”, “exclude routes”, and “secure routes” vary. Inspect the **actual mechanism in the specific VPN session**.

## 4. Prefix-Based Split Tunnel: Only Internal Networks via VPN

Example client configuration:

~~~text
LAN IPv4:       192.168.1.25/24 on Wi-Fi
LAN gateway:    192.168.1.1
VPN IPv4:       10.250.0.6 on tun0
VPN route:      10.40.0.0/16 → tun0
Default route:  0.0.0.0/0 → 192.168.1.1 via Wi-Fi
~~~

Expected behavior:

- **10.40.12.20:443** falls inside 10.40.0.0/16 and therefore goes through the tunnel.
- **203.0.113.80:443** is outside 10.40.0.0/16 and therefore takes the default route over Wi-Fi if no other policy applies.
- **192.168.1.1** is reached via the LAN connected `/24` route; no tunnel is needed.

Split tunneling can reduce latency/cost and support local Internet access, yet it also creates **security policy considerations for two distinct egress paths**. Do not enable split tunneling just to improve speed if the organization mandates full-tunnel inspection.

## 5. Full Tunnel: Default Route Replaced or “Split in Half”

In an IPv4 full tunnel, you may see:

~~~text
0.0.0.0/0      via 10.250.0.1 dev tun0
or
0.0.0.0/1      dev tun0
128.0.0.0/1    dev tun0
0.0.0.0/0      via 192.168.1.1 dev Wi-Fi (still present)
~~~

**0.0.0.0/1 and 128.0.0.0/1 cover the entire IPv4 space**; each `/1` route is **more specific than `/0`**, so most public IPs go through the tunnel even though the `/0` default line still points to Wi-Fi. Some VPN clients use this style, equivalent to **redirect-gateway def1** behavior in OpenVPN. **Do not conclude it is a split tunnel just because the route table still shows `0.0.0.0/0` via Wi-Fi.**

A full tunnel may still keep **exception routes to the VPN gateway public IP**, the LAN subnet, captive portals, or policy-permitted services. Without keeping an underlay path to the **VPN gateway public IP**, the client could send outer tunnel packets back into the tunnel and break connectivity; how the route is preserved depends on implementation.

## 6. A Default Route Does Not Guarantee All Traffic Enters the VPN

Full tunnels require checking:

1. **IPv4 default** and **IPv6 default** separately.
2. More specific routes to LAN, DNS, VPN gateway, cloud services, or excluded CIDRs.
3. Policy routing by UID/app/interface/mark/namespace/VRF.
4. PAC/HTTP proxy, application-level tunnels, and leak protection (kill switch).
5. Traffic originating on the **client host** versus containers, VMs, WSL, or mobile per-app VPNs.
6. IKE/IPsec traffic selectors or AllowedIPs, which can restrict protected flows despite broad routing.
7. Firewall/egress policy blocking the flow instead of falling back to the local network.

From a single route print, **you cannot conclude “all traffic”** without checking source, family, policy, and request path. Some VPNs intentionally allow **local LAN access**, while some “block local LAN” features apply firewall rules outside the route table.

## 7. Route Lookup: Longest-Prefix Match Matters More Than Metric

In standard routing tables and lookup contexts, the kernel prefers the route **with the most specific prefix**. Example:

~~~text
Destination prefix  Next hop/interface  Metric
10.0.0.0/8          VPN tun0            10
10.40.0.0/16        VPN tun0            50
10.40.12.0/24       Wi-Fi LAN           100
0.0.0.0/0           Wi-Fi LAN            5
~~~

Address **10.40.12.20** matches `/8`, `/16`, `/24`, and `/0`; in the evaluated table, **10.40.12.0/24** is more specific and can be selected **even though metric 100 is higher than metric 10**. This is a **LAN/VPN CIDR overlap** pattern.

Within the same table and eligible route set, **metric is typically evaluated after prefix length** to tie-break routes of equal specificity. However, **policy routing** can select another table first, and ECMP/route scope/source also affect selection; do not treat one prefix/metric formula as describing every OS, VRF, or VPN client.

## 8. A Lower Metric Cannot Fix a More Specific Route

If the home network is **10.40.12.0/24** while the VPN provides only **10.40.0.0/16**, lowering the metric of `/16` to 1 **will usually not make `/16` beat `/24` in the same table**. Verify:

- Does the real target exist on the LAN with the same CIDR, or does the client have a wrong on-link route?
- Does the organization have a plan to **change the LAN subnet**, use non-overlapping addressing, NAT/tunnel mapping, or designed policy routing?
- Does the VPN client have special rules/routing tables for private prefixes?
- Is a `/32` host route properly installed and permitted by policy?

**Do not arbitrarily add `/32` routes** to “override” the LAN when there is a risk of cutting off home devices or sending sensitive traffic down the wrong path. The long-term fix for hybrid connectivity is usually **non-overlapping IP design** or intentional NAT/policy mechanisms.

## 9. Both Routing Directions Must Be Verified Independently

~~~text
Client VPN virtual IP: 10.250.0.6
Target internal:        10.40.12.20:443

Forward: Client → tun0 → VPN gateway → core/cloud router → server
Return:  Server → core/cloud router → VPN gateway → client 10.250.0.6
~~~

The client having a route for **10.40.0.0/16 via VPN** confirms only the decision at the **client end**. If the server/destination network **lacks a route back to 10.250.0.0/24**, or a firewall policy blocks the source pool, the client can still time out.

In hybrid connectivity, the return route can also depend on **BGP advertisements, static routes, transit gateway route table association/propagation, VNet UDRs, VPC routing, SD-WAN policies**, NAT, and appliance state. **A route “pushed” to the client is not automatically advertised back to the on-prem/cloud network.**

## 10. A “Connected” Client Proves Very Little About the Application

| Evidence | Valid conclusion | Not yet proven |
| --- | --- | --- |
| VPN GUI Connected | Client completed certain connection/check steps per client | All routes, DNS, traffic selectors, return path |
| IKE SA/TLS session established | Control channel/security association exists | Child SA/selector or TCP payload reaching destination |
| Route table contains 10.40.0.0/16 | Route is installed | Route is selected for actual source/destination |
| Route lookup chooses VPN interface | Kernel intends to send packet into VPN | Packet reached gateway and server |
| VPN egress counters increase | Traffic passed on interface/tunnel | Right flow/right server responded |
| TCP SYN seen at server | Forward path to server is working relatively well | App listening; return path to client |
| SYN-ACK seen at client | Minimal TCP return works | TLS/HTTP/gRPC succeeds |
| HTTP 200 from one source | One request was served | All subnets/clients/users/applications work |

The diagnostic target is the **specific IP and port at the time of failure**, not the green color of a VPN icon.

## 11. Distinguishing Provisioned, Installed, and Selected Routes

An investigation requires **three snapshots**:

~~~text
P: VPN config/server intent:
   advertise / push / configure 10.40.0.0/16 via tunnel

I: Client OS installed routes:
   10.40.0.0/16 dev tun0 (yes/no?)
   0.0.0.0/0 via LAN or VPN?

E: Effective lookup for 10.40.12.20:
   source IP=?, egress interface=?, next hop=?, selected table/rule=?
~~~

**P=true, I=absent:** the client may have rejected pushed routes, lacked permissions to configure routes, hit a network manager plugin failure, encountered invalid/conflicting routes, split-tunnel profile policy, or not synced yet. **I=present, E=LAN:** a more specific route, policy routing/metric/IP family may win. **E=VPN, traffic fails:** move to packet dataplane and return path; stop insisting “the route wasn’t pushed”.

Do not treat a **route configured in a portal** as a route that reached the client. If the client has a route in its table while the tunnel is not active, the OS may drop/mark the route unreachable; conversely, cached or persistent routes may linger after VPN drops. Compare state and timestamps.

## 12. Comparing IPv4 and IPv6: Two Independent Route Sets

~~~text
IPv4:
  0.0.0.0/0       → VPN
  10.40.0.0/16    → VPN
IPv6:
  ::/0            → local Wi-Fi router
  fd42:40::/48    → no route
~~~

This is an **IPv4 full tunnel, yet IPv6 is not necessarily full-tunneled**. A SaaS service with both A and AAAA records may be accessed over IPv6 directly via the ISP per policy or blocked by a kill switch. Depending on VPN client and organizational policy, that can be intentional design or a missing configuration.

Like the trick of splitting the IPv4 default into two `/1` routes, IPv6 can also use **`::/1` and `8000::/1`** to prefer the tunnel over `::/0`. Inspect the **IPv6 route table** and effective lookup, not just Windows IPv4 `route print` or Linux `ip -4 route`.

**IPv4 and IPv6 security rules differ**; do not delete AAAA records, disable IPv6, or block all ICMPv6 as a way to “fix routing”. ICMPv6 Packet Too Big and Neighbor Discovery play essential roles depending on topology.

## 13. Windows: Viewing Interfaces, Route Tables, and Routes to Target IP

In Windows PowerShell with appropriate read permissions:

~~~powershell
Get-NetAdapter |
  Format-Table Name, InterfaceIndex, Status, InterfaceDescription

Get-NetIPInterface -AddressFamily IPv4 |
  Format-Table InterfaceAlias, InterfaceIndex, InterfaceMetric, ConnectionState

Get-NetRoute -AddressFamily IPv4 |
  Sort-Object DestinationPrefix, RouteMetric |
  Format-Table DestinationPrefix, NextHop, InterfaceIndex, RouteMetric, PolicyStore

route print -4
route print -6
~~~

**A single `RouteMetric` column is not always enough to determine path selection**: interface metric, prefix length, route policy, and client constraints also apply. The **Persistent Routes** section of `route print` does not tell which route the kernel is currently using for a specific packet; cross-check **Active Routes** and effective lookup.

Test route lookup for the exact IP:

~~~powershell
Find-NetRoute -RemoteIPAddress 10.40.12.20
Test-NetConnection -ComputerName 10.40.12.20 -Port 443 -InformationLevel Detailed
~~~

**Find-NetRoute** is available in supported Windows/NetTCPIP module versions, with output varying by OS; if unavailable, use the route table and a live test. **Test-NetConnection** both measures TCP reachability to the port and provides network information in some versions, yet **`TcpTestSucceeded=False` does not indicate routing as the sole cause**.

### Viewing VPN Profile Routes on Windows

When using a suitable built-in Windows VPN profile:

~~~powershell
Get-VpnConnection
Get-VpnConnectionRoute -ConnectionName "CorpVPN"
~~~

**CorpVPN is an illustrative name**. An all-user connection may require the **-AllUserConnection** parameter variant; VPNs managed by third-party agents may **not appear** in these cmdlets. **Get-VpnConnectionRoute** describes routes attached to the VPN profile and **does not replace `Get-NetRoute`/`Find-NetRoute`** for determining the effective route once connected.

**Do not use `Set-VpnConnection`, `Add-VpnConnectionRoute`, `route add/change/delete`, or `netsh set`** during observational troubleshooting.

## 14. Windows: Default Routes, Metrics, and Split Tunneling

Metrics and fields to record:

| Observation | Careful interpretation |
| --- | --- |
| VPN profile **SplitTunneling=True** | Profile has split mode per Windows API; still must read actual routes |
| VPN profile **SplitTunneling=False** | Full tunnel may be expected, yet effective route/IPv6/policy must be verified |
| **0.0.0.0/0** via VPN | VPN default for IPv4 in the corresponding lookup context |
| **0.0.0.0/1 + 128.0.0.0/1** via VPN | Most IPv4 Internet traffic prioritized into tunnel even while LAN default remains |
| **10.40.0.0/16** via VPN | An internal prefix is installed, though a more specific route can win |
| Low **InterfaceMetric** on VPN | Can influence tie-breaking among equal-specificity routes; `/16` will not beat `/24` |

Example route table:

~~~text
DestinationPrefix   NextHop       Interface       Metric (illustrative)
0.0.0.0/0           192.168.1.1   Wi-Fi           25
10.40.0.0/16        0.0.0.0       CorpVPN         15
192.168.1.0/24      0.0.0.0       Wi-Fi          281
~~~

**`NextHop=0.0.0.0` on a VPN interface route** can indicate **on-link/direct interface**, not that a real gateway IP `0.0.0.0` exists. Check InterfaceIndex/Alias. Do not change the metric of the entire Wi-Fi adapter when only one prefix is wrong; that can affect all traffic and leak paths.

If there are multiple tunnels/virtual adapters, read the **actual interface index** rather than the VPN GUI name. An adapter name changing after reconnect is not necessarily a logically new connection.

## 15. Windows: Distinguishing Split DNS from Split Tunnel

Split tunnel **governs IP routing**; split DNS **governs resolvers/namespaces** for FQDNs. The two configurations can be related yet **are not automatically equivalent**.

~~~powershell
Get-DnsClientServerAddress
Get-DnsClientNrptPolicy
Resolve-DnsName app.corp.example.test
Resolve-DnsName app.corp.example.test -Type AAAA
~~~

**NRPT (Name Resolution Policy Table)** can route DNS queries for a suffix to designated DNS servers in Windows depending on client/policy. A hostname **app.corp.example.test** returning **10.40.12.20** on VPN while returning NXDOMAIN off VPN is normal when using a private zone. When DNS returns `10.40.12.20` correctly and TCP times out, switch to checking **route/return/firewall** instead of continuing to change DNS servers by guesswork.

Browsers/apps can use **DoH, proxies, or custom resolvers**, so `Resolve-DnsName` output and application results may differ. Know the **actual FQDN/IP the application uses** and whether it goes through PAC/proxy.

## 16. Linux: Viewing All Tables and Policy Rules

On a Linux host or the authorized network namespace:

~~~bash
ip -br addr
ip -4 route show
ip -6 route show
ip -4 route show table all
ip -6 route show table all
ip rule show
ip -4 route get 10.40.12.20
ip -4 route get 203.0.113.80
~~~

**`ip route get`** simulates/queries the route decision for a destination in the command's context, typically returning **dev, via, src**. If the app runs in a container/namespace/VRF or has **fwmark/UID-based policy**, `route get` from the default host shell may **not match the real application's lookup**.

Example:

~~~text
$ ip -4 route get 10.40.12.20
10.40.12.20 dev tun0 src 10.250.0.6 uid 1000

$ ip -4 route get 203.0.113.80
203.0.113.80 via 192.168.1.1 dev wlan0 src 192.168.1.25
~~~

This illustrates an **IPv4 split tunnel** in the sample lookup context. The `uid` field may appear depending on iproute2 version; do not use it to assume all applications run under the same UID/rule.

## 17. Linux: NetworkManager, systemd-resolved, and VPN DNS

If the host uses NetworkManager:

~~~bash
nmcli -f GENERAL,IP4,IP6 device show
nmcli connection show --active
~~~

If using systemd-resolved:

~~~bash
resolvectl status
resolvectl domain
resolvectl dns
~~~

Entries like **`~corp.example.test`** in systemd-resolved routing domains indicate a domain used to **route DNS queries** to the interface's configured resolver, and do not create an **IP route** to the corporate network. **`~.` ** can act as a catch-all DNS routing domain; that is a **DNS rule**, not a kernel `0.0.0.0/0` route.

**`/etc/resolv.conf`** may point to stub `127.0.0.53` or be dynamically managed; do not edit it directly before knowing the owner (NetworkManager, systemd-resolved, VPN agent). A private DNS IP configured without a kernel route to that DNS server causes resolution failures due to **network reachability to the resolver**, not necessarily a wrong DNS record.

## 18. macOS: Viewing Actual Routes and Scoped Resolvers

In macOS Terminal:

~~~bash
netstat -rn -f inet
netstat -rn -f inet6
route -n get 10.40.12.20
route -n get 203.0.113.80
ifconfig
scutil --dns
~~~

VPN interfaces typically use names like **`utunN`**; the number `N` can change across connections. **`route -n get`** shows interface/gateway/flags for a destination, though output depends on route context and OS version. **`scutil --dns`** shows DNS resolvers and scoped/supplemental domains; **route tables and scoped DNS** remain two independent sources.

If a per-app VPN or **Network Extension** manages paths, a normal shell command may not share the policy of a managed application; check VPN profile/MDM owner and the exact app's behavior rather than concluding a single kernel route represents all traffic.

**Do not run `sudo route delete/change`, `networksetup -setdnsservers`, or alter VPN profiles** as an initial test step.

## 19. OpenVPN: Route Push and Redirect-Gateway Are Not Effective State

With OpenVPN, the server may configure **`push "route 10.40.0.0 255.255.0.0"`** or **`push "redirect-gateway def1"`** depending on deployment. The client may still have **local routes**, **`route-nopull`**, **`pull-filter`**, management-agent policy, OS permissions, and route conflicts.

~~~text
Server intent (illustrative):
  push "route 10.40.0.0 255.255.0.0"
  push "redirect-gateway def1"

Client observed:
  pushed options accepted?
  installed routes 10.40.0.0/16, 0/1 and 128/1?
  route get 10.40.12.20 → tun0?
  route get VPN public peer → underlay?
~~~

**This is an illustrative config snippet to read, not a request to run or modify a server.** The server configuring pushed routes **does not prove the client accepted them**. Read client logs after handshake, received options, route setup commands, and the OS table. **`route-nopull`** can make the client ignore many pushed options; do not remove it if managed by Endpoint Security/MDM policy.

If the server pushes a full tunnel yet the client only has the `/16` route and Wi-Fi default, determine whether pushing failed/was filtered before blaming the gateway for failing to NAT Internet traffic.

## 20. WireGuard: AllowedIPs Is Not OpenVPN Route Push

In WireGuard, **AllowedIPs** selects the peer receiving packets by destination address (cryptokey routing) and checks accepted peer source addresses. Management tools such as **`wg-quick`**, NetworkManager, or VPN apps may **create OS routes from AllowedIPs**, yet the **WireGuard protocol itself does not “push” routes the way an OpenVPN server pushes them**.

Example:

~~~ini
[Peer]
PublicKey = <illustrative-peer-public-key>
Endpoint = 198.51.100.10:51820
AllowedIPs = 10.40.0.0/16
~~~

This is syntax for illustration only; **do not use fake keys in real systems**. For a full-tunnel profile, AllowedIPs may be **`0.0.0.0/0, ::/0`**; actual OS routes depend on the client manager and installed policies/routing tables.

Read commands when authorized:

~~~bash
wg show
ip -4 route get 10.40.12.20
ip rule show
ip -4 route show table all
~~~

**A recent handshake does not prove IP routes are right or that the peer forwards internal networks**. `wg show` can show allowed IPs, endpoint, latest handshake, and transfer bytes; cross-check actual OS routes, traffic counters, and return paths. Do not run `wg set` or alter AllowedIPs before verifying the profile owner.

## 21. IKEv2/IPsec: Routing and Traffic Selectors Are Not the Same Thing

IPsec typically has an **IKE SA** managing security/negotiation and **Child SAs** protecting traffic per policies/traffic selectors. Depending on solution:

- **Policy-based IPsec** protects sets of **local/remote subnets (traffic selectors)**; OS routes or policies can steer packets into IPsec processing when matched.
- **Route-based IPsec** uses a virtual tunnel interface (VTI/XFRM/equivalent interface) or tunnel abstraction, then uses static/BGP/SD-WAN routing to steer packets through the tunnel.
- A configuration can layer both route-based routing and selector restrictions; **a route to the tunnel that is right while traffic selectors do not cover the destination** can still fail to pass traffic.
- On some devices, a tunnel/Child SA can show **Established** after negotiating selectors for a different network than the failing one.

Example:

~~~text
Client/server route:       10.40.0.0/16 → IPsec tunnel
Negotiated remote selector: 10.50.0.0/16
Destination attempted:     10.40.12.20
~~~

The route and selector **do not correspond**, so there is no basis to assert packets to `10.40.12.20` are protected by that SA. Read actual negotiated selectors, SA counters/drops, and platform logs; **do not change selectors or disable encryption** to test.

When failures occur only on one subnet, inspect **that exact subnet** in selectors/policy and routes rather than capturing only overall IKE tunnel status.

## 22. Site-to-Site VPN and BGP Route Propagation

~~~mermaid
flowchart LR
    ON["On-prem router / firewall"] <-->|IPsec tunnel + BGP| CGW["Cloud VPN/Transit gateway"]
    CGW --> RT["Cloud routing table / propagation"]
    RT --> SUB["Cloud subnet VM"]
    ON --> LAN["On-prem networks"]
~~~

**A BGP session Established does not prove all prefixes were advertised, accepted, installed in the FIB, or used**. Check on each device:

1. **Advertised routes:** which prefixes are on-prem and cloud actually announcing?
2. **Received routes:** which prefixes does the other side receive? Are there prefix-list/route-map/policy filters?
3. **Selected routes:** which best path does BGP choose when there are multiple peers/tunnels/AS paths?
4. **Installed routes/FIB:** did the route enter the actual forwarding table?
5. **Return prefixes:** does the tunnel advertise the VPN client pool such as **10.250.0.0/24** back to the server network?
6. **Security policies:** even with good BGP routes, cloud firewalls/SG/NACL or appliances can still block traffic.

**Site-to-site BGP routes are not OpenVPN pushed routes to a laptop**; these are two distinct control-plane mechanisms. A laptop receiving `10.40.0.0/16` via VPN while the cloud lacks the `10.250.0.0/24` pool via BGP can yield **forward OK, return fail**.

In some clouds, **route propagation must be enabled into the appropriate route table** (such as a transit attachment/associated route table), not just seeing the BGP prefix in VPN connection status. Inspect the **effective routes of the subnet hosting the server**.

## 23. Route-Based Split Tunnel of a VPN Client vs. Site-to-Site Routing

Two different problems:

| Characteristic | Remote-access VPN client | Site-to-site/hybrid VPN |
| --- | --- | --- |
| Source | User laptop/endpoint | Subnet, VPC/VNet, on-prem router |
| Route delivery | Client profile, push, AllowedIPs, MDM | Static routes/BGP/SD-WAN/transit policies |
| Source IP | LAN IP, virtual VPN pool IP, or NAT by design | On-prem/cloud subnet IP and corresponding NAT |
| Default route | Full/split tunnel on endpoint | Default/summary routes between routers/cloud |
| Return path | Server route back to VPN client pool or SNAT | Bidirectional routes to on-prem/cloud prefixes |
| Security identity | User/device cert/credentials/posture | Tunnel peer, network segment, workload policies |

A hybrid connection can involve **two sequential VPN tiers**: laptop → VPN gateway, then gateway → cloud over site-to-site. Route checks on the laptop cover only the first tier; you must draw **each hop** and examine post-NAT source/destination.

If the laptop source **10.250.0.6** is SNATed to **10.10.0.5** before reaching the cloud, the cloud return route may need to point to `10.10.0.5` rather than `10.250.0.6`. Do not assume the server-visible source address from the VPN pool without a PCAP/log.

## 24. VPN Tunnel and Route to the Public VPN Peer Must Be Separate

Suppose the client connects to VPN gateway **198.51.100.10:51820** while full-tunneling Internet traffic.

~~~text
Inner packet: client 10.250.0.6 → internal 10.40.12.20
Outer packet: client LAN/public egress → VPN peer 198.51.100.10:51820
~~~

Inner packets must route into the tunnel; **outer packets to the peer usually must traverse the Wi-Fi/ISP underlay**. A client may install a **host route `198.51.100.10/32`** via the LAN gateway or use sockets/fwmarks/policy to prevent route recursion. The mechanism depends on the VPN client; **do not treat the absence of a visible `/32` route as an automatic fault** if the implementation preserves the peer path another way.

If the tunnel connects and then drops as soon as the full tunnel applies, check the **route to the peer public IP**, VPN endpoint DNS, NAT keepalives, Wi-Fi gateway, default override, policy routing, and IP family. Do not fix it by forcing all Internet traffic onto Wi-Fi if full tunnel is mandatory.

## 25. Split Tunnel Is Not Only a CIDR List

Some endpoint agents support:

| Split type | Decision basis | What to verify |
| --- | --- | --- |
| **Prefix-based split** | CIDR/network prefix | Effective route by destination IP |
| **Include-only private networks** | Defined prefix set | Are new subnets missing or routes overlapping? |
| **Exclude route** | IP/CIDR excluded from VPN | Does policy prioritize the exclusion? |
| **Domain/FQDN-based split** | Resolved domain name and destination IP per policy | Changing CDN IPs, DNS cache, IPv4/IPv6 |
| **Application-based / per-app VPN** | Process, UID, app identity, or VPN profile | Does the same IP from another app take a different route? |
| **Proxy/PAC-based egress** | URL/scheme/domain and proxy rule | Which proxy does the app TCP-connect to instead of origin? |
| **Device compliance policy** | MDM/posture/EDR state | Is there a kill switch/required tunnel? |

**One `route get` from a shell does not prove the route of an app governed by per-app policy.** If only one browser fails while curl works, compare proxy/DoH/PAC, IPv6, process identity, and app tunnel policy before modifying machine-wide routes.

### FQDN-Based Policies Must Update with DNS

A domain can return multiple A/AAAA records that change over time/CDN/geo. When a VPN client manages split tunneling by FQDN, policy may add/remove IP routes on DNS events or handle them in another data plane. Record the **actual DNS answer at the time of failure** and the **effective route to each IP**, without assuming the domain always points to one address.

## 26. Split DNS Is a Separate Problem and Can Point to the Wrong Destination

~~~text
VPN disconnected:
  app.corp.example.test → NXDOMAIN
VPN connected:
  app.corp.example.test → 10.40.12.20

VPN connected with wrong DNS policy:
  app.corp.example.test → 203.0.113.80 (different public record)
~~~

`route get 10.40.12.20` may select the VPN correctly, yet the application attempts to reach **203.0.113.80** because of a different resolver; the user still sees failure. Correlate **FQDN → real IP → route lookup of that IP → TCP/TLS**.

Check:
- Is the client's resolver using **VPN DNS**, LAN/ISP DNS, stub cache, DoH, or corporate proxy?
- Do search domains and DNS suffixes expand short names into the **wrong zone**?
- Does the private DNS server at **10.x** have a route via VPN and DNS/UDP/TCP 53 firewall rules?
- Are DNS A/AAAA queries/responses hitting stale TTL/cache or split-horizon zones?
- Is the FQDN tied to **SNI/cert** under HTTPS; does testing by IP directly alter TLS hostname matching?

**Do not add a route to an IP returned by wrong DNS** and consider name resolution fixed. Fix the proper DNS policy/zone/config if a DNS fault is proven.

## 27. PAC, HTTP_PROXY, and Egress Gateways Can Invert Conclusions

Suppose the app calls **https://partner.example.test**, yet PAC directs it to proxy **10.40.5.10:3128**.

~~~text
Logical origin: partner.example.test:443 (Internet)
Actual TCP destination from app: 10.40.5.10:3128 (internal proxy)
Route to proxy: 10.40.0.0/16 via VPN
Proxy then opens a separate connection to the Internet origin
~~~

In this case, a route lookup for the partner's public IP **on the laptop** does not describe the TCP socket the app actually opens. If the proxy is misconfigured or unreachable, the browser reports an Internet error even though a non-proxied HTTP client might go direct (if policy allows testing).

**Do not disable proxy/PAC or change `NO_PROXY` arbitrarily in production**; doing so can bypass security inspection. Read effective proxy settings and the app's **actual destination socket**, comparing proxy logs/HTTP CONNECT and the route to the proxy. For HTTPS, the hostname may be resolved at the proxy rather than the client; verify this.

## 28. Route Is Correct, Yet Network Policy Drops the Packet

Client route lookup:

~~~text
10.40.12.20 dev tun0 src 10.250.0.6
~~~

This is only the **routing decision**. The packet can be:
- Blocked by endpoint firewall/EDR VPN kill switch before `tun`.
- Excluded for that destination or application by VPN client/agent policy.
- Unmatched by IPsec traffic selector/AllowedIPs.
- Blocked by VPN gateway firewall for the client pool or permission group.
- Blocked on the way to the server by on-prem/cloud firewall/SG/NACL/NetworkPolicy.
- Blocked inbound by guest firewall, or the server is not listening on IP:port.
- Missing return firewall/route/SNAT state.

**Do not use `tcpdump` on `tun0` alone to prove a packet reached the Internet or server.** Depending on VPN type, packets may have inner/outer headers, encrypted traffic, and traverse network namespaces or user-space daemons. Measure at appropriate receiving points and **do not break security policy to test**.

## 29. Route Collisions and Private IP Overlap in Hybrid Networks

Example:

~~~text
Home LAN:      10.40.12.0/24 on Wi-Fi
Corporate:     10.40.0.0/16 via VPN
Target app:    10.40.12.20
~~~

The kernel may choose Wi-Fi `/24` for `10.40.12.20`, triggering ARP toward a LAN device instead of sending into the VPN. Symptoms may be:
- **Ping** to an address that happens to exist on the LAN succeeds, but hits the **wrong host**.
- TCP to the corporate app times out or is refused by a home device.
- Switching Wi-Fi networks/mobile hotspot makes the VPN work, because the CIDR overlap disappears.
- The route table contains the corporate `/16`, so the operator thinks the VPN is fine, yet **route lookup for the destination IP picks the LAN `/24`**.

**The action is not lowering the metric** of the corporate `/16`. Evaluate non-overlapping subnets, NAT mapping, controlled host routes, or network virtualization with architecture/approval. Do not propagate routes to home LANs or attempt unauthorized access to local devices.

## 30. Firewalls and NAT in Cloud/On-Prem Affect the Return Path

~~~text
Laptop VPN pool 10.250.0.0/24
   → VPN concentrator
   → firewall/transit router
   → cloud subnet 10.40.12.0/24
   → server 10.40.12.20:443
~~~

Inspect **both directions** at every boundary. If source is preserved:

~~~text
Forward: src 10.250.0.6:53120 → dst 10.40.12.20:443
Return:  src 10.40.12.20:443 → dst 10.250.0.6:53120
~~~

With **SNAT at the VPN gateway**, the server may see a different source, such as **10.10.0.5:translatedPort**. An SG/ACL permitting pool `10.250.0.0/24` may **fail to match** traffic the server sees after SNAT; conversely, a missing route to the VPN pool may be masked by intentional SNAT. Measure the source tuple at the server or gateway instead of guessing.

AWS SGs are typically stateful while subnet NACLs are stateless; Azure NSGs are stateful yet subject to UDR/Firewall; Google Cloud VPC firewalls have multi-tier policies. These examples **do not substitute for verifying the actual platform and rules**. A valid tunnel route does not exempt security controls.

## 31. Signs the Tunnel Is Established, Yet Payload Does Not Pass

| Observation | May indicate | Not yet proven |
| --- | --- | --- |
| IKE SA Established, no Child SA | No SA for data traffic/selector | Definitely a route fault |
| Child SA up, byte counters stay flat on test | Packet misses selector, does not enter tunnel, different counter scope | Gateway failed to forward |
| Tx counters rise, Rx does not | Outbound traffic in scope, return not seen | Server definitely received SYN |
| Tcpdump at VPN gateway sees inner SYN | Forward reached gateway | On-prem/cloud route to server and return |
| Server sees SYN, no SYN-ACK | Guest firewall/listener/app or kernel policy | Return NACL is the cause |
| Server sends SYN-ACK, VPN gateway misses it | Return route/firewall/tunnel hop | Client route was wrong |
| VPN gateway sees return, client misses it | Tunnel transport, endpoint firewall, IPsec policy, or capture gap | DNS is broken |

**Counters must be tied to the right peer/Child SA/interface and time window**. A tunnel carrying multiple workloads can increment counters even when your test request never entered it. Packet absence in one capture is **evidence bounded by capture location/filter/capture drops**, not proof all packets were lost.

## 32. Traceroute Helps, but Does Not Confirm Every Hop

On Linux, if tools are installed and target permits:

~~~bash
traceroute -n 10.40.12.20
tracepath 10.40.12.20
~~~

On Windows:

~~~powershell
tracert -d 10.40.12.20
Test-NetConnection 10.40.12.20 -Port 443
~~~

In IPsec/VPN, routers may not return ICMP TTL Exceeded, inner TTL may pass across encapsulation, and cloud virtual routing often hides hops. **Asterisks on intermediate hops do not automatically prove packet loss at those hops**; if the destination responds cleanly over TCP, traceroute ICMP timeouts do not rule out reachability.

If traceroute shows a LAN hop right after the client, check route lookup/policy; if no hops appear after the tunnel, still check captures/routes/firewalls. UDP/ICMP/TCP probes can yield different results due to security policy; always record the probe protocol.

## 33. MTU and PMTUD: Route Right, Handshake Fine, Large Transfers Still Stall

A tunnel adds overhead for IPsec/ESP/UDP, WireGuard, TLS, or other encapsulation. **Effective Path MTU** can be smaller than Ethernet/Wi-Fi MTU. Typical symptoms:
- VPN **Connected**, DNS succeeds, and TCP three-way handshake completes.
- **Small GET `/health`** returns HTTP 200, while large file transfers, large TLS records, or gRPC streams stall.
- Sender repeatedly retransmits the same byte range.
- ICMP **Fragmentation Needed** (IPv4) or **Packet Too Big** (IPv6) is blocked along the path.

Distinguish **application body size** from **IP packet size**: TCP segmentation, MSS, TSO/GSO/GRO, and tunnel overhead make the two values non-identical. If tools are available:

~~~bash
ip link show
tracepath 10.40.12.20
sudo tcpdump -i tun0 -nn -s 160 -c 200 'host 10.40.12.20 and tcp port 443'
~~~

Commands are illustrative; **`tun0`** may not be the VPN interface, **`tracepath`** is not installed on every host, and **`tcpdump`** requires privileges and can expose data. Do not change interface MTU/MSS clamping or all-ICMP filtering to test; use two-sided captures and counters, making config changes only with approval.

**An MTU black hole can be mistaken for random route or VPN drops** even though routing and small packets still work. A good `route get` result does not prove there is no PMTUD error.

## 34. Kill Switch, Captive Portal, and Local LAN Exemptions

Many VPN clients use a **kill switch** to block traffic outside when the tunnel drops or policy forbids splitting. Therefore:

~~~text
VPN up, tunnel route right:   internal service works
VPN down or reconnecting:     Internet blocked, no Wi-Fi fallback
route print still shows Wi-Fi default
~~~

This **may be intentional security design**, not necessarily a broken kernel route. Some clients have controlled exceptions for the **VPN gateway public IP, DHCP, DNS bootstrap, captive portals, or local printers**; scope depends on profile/MDM. A route existing does not mean the firewall/EDR allows that traffic.

To investigate, read effective policy, tunnel status, application/control-plane logs, packet/flow counters, and DNS path. **Do not disable the kill switch/EDR, enable local LAN access, or remove VPN from the default route** just because a user lost Internet access; that can create traffic leaks when protection is doing its job.

## 35. Containers, WSL, VMs, and Network Namespaces Can Have Different Routes from the Host

Linux host `ip route get` or Windows PowerShell `Find-NetRoute` reflects only the inspected lookup context. An application may run in:
- A Docker container in a namespace with a default route to the **bridge/container gateway**.
- WSL2 or a virtual machine using its own NAT/virtual switch.
- A Kubernetes Pod with CNI overlay, service routing, and network policies.
- A VRF/multi-homed Linux host, per-app VPN, or dedicated network namespace.
- An enterprise proxy, remote desktop environment, or browser sandbox.

Then:

~~~text
Host route get 10.40.12.20 → VPN adapter
Container route get 10.40.12.20 → eth0/container gateway
Container gateway/host NAT → VPN or LAN (requires further measurement)
~~~

**Two outputs do not necessarily conflict**: the container may route to the host bridge, and the host then routes into the VPN. However, the VPN client might block forwarded/SNATed traffic from the guest while permitting traffic originating directly on the host.

Observe only within the authorized workload. **Do not run privileged containers, edit Docker/WSL NAT, or add host routes** to “test” without change approval. If the app fails while host `curl` succeeds, identify the app's network namespace, source NAT, and egress policy first.

## 36. Packet Capture: Distinguishing Inner Route and Outer Tunnel Transport

When authorized to capture minimal packets:

~~~text
A: App source TCP socket → inner src 10.250.0.6, dst 10.40.12.20:443
B: VPN virtual interface → inner packet after route lookup
C: Client physical NIC → outer VPN packet to gateway public endpoint
D: VPN gateway decrypted interface → inner packet to corporate network
E: Server NIC → SYN/ACK or application response
F: Return packet via server/gateway/client
~~~

Linux example with **hypothetical interface names**:

~~~bash
sudo tcpdump -i tun0 -nn -s 160 -c 150 'tcp and host 10.40.12.20 and port 443'
sudo tcpdump -i wlan0 -nn -s 160 -c 150 'udp and host 198.51.100.10 and port 51820'
~~~

The second line applies only if the **actual VPN outer transport is UDP/51820 to that peer**, not representing all IPsec/SSL VPNs. On WireGuard, outer UDP packets encrypt the payload, so you cannot read the inner TCP stream from a PCAP on the outer interface. VPNs using TCP/TLS/ESP/UDP 4500 need different filters.

**Compare the 5-tuple at the right hop**: inner TCP seq/ACK cannot be matched directly to outer VPN UDP sequences; NAT can change source IP:port; proxies open new TCP sessions. Record synchronized timestamps, interface, direction, filter, capture dropped count, and respect privacy limits. Absence of SYN in one PCAP alone does not prove where packets were dropped.

## 37. Test Matrix Before, During, and After VPN

| Test | VPN down | VPN up | What to record |
| --- | --- | --- | --- |
| Reach VPN public gateway | Possible | Must remain for underlay | Public DNS/IP, local egress, outer UDP/TCP |
| Reach LAN gateway | Per LAN policy | Depends on local-LAN exception | Route, firewall, source address |
| Resolve internal FQDN | May be NXDOMAIN | Must match DNS policy | A/AAAA, resolver, suffix, time |
| Route to internal IP | May be LAN default | Via tunnel if designed split | Effective interface, table, source |
| TCP to internal IP:443 | Not expected if private | Live result | SYN, RST/timeout, TCP test |
| HTTPS to internal FQDN | No path or DNS | HTTP/TLS per contract | SNI/cert/Host, status |
| Route to public IP | LAN default | LAN or VPN per split/full | `0/0`, `/1`, source, policy |
| HTTPS to public service | Via ISP | Per split/full policy | Proxy, external egress IP, response |
| IPv6 route/public HTTPS | Per local IPv6 | May stay local or VPN | IPv6 `::/0`, `/1`, firewall |
| Private DNS server inside VPN | Unreachable or different | Must have suitable DNS path | DNS query timeout vs. NXDOMAIN |

Do not generate traffic against policy when VPN is down just to bypass controls. **Compare on the same client/app, same time, same FQDN or IP, method/path, and IP family**; if conditions cannot be held constant, document the differences clearly.

## 38. Minimal Command Set by Layer

### Linux, if tools exist on image/host

~~~bash
ip -4 route get 10.40.12.20
ip -4 route get 203.0.113.80
ip -6 route show
ip rule show
resolvectl status
curl -v --connect-timeout 5 --max-time 10 https://app.corp.example.test/health
~~~

### Windows PowerShell

~~~powershell
Get-NetRoute -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv4
Find-NetRoute -RemoteIPAddress 10.40.12.20
Get-DnsClientServerAddress
Resolve-DnsName app.corp.example.test
Test-NetConnection 10.40.12.20 -Port 443 -InformationLevel Detailed
~~~

### macOS

~~~bash
route -n get 10.40.12.20
netstat -rn -f inet6
scutil --dns
curl -v --connect-timeout 5 --max-time 10 https://app.corp.example.test/health
~~~

Commands are read-only or small test requests; **targets must be replaced with authorized resources**. If HTTPS uses a valid certificate for the hostname, you can test a specific target IP **while preserving the URL hostname/SNI** using `curl`'s resolve override on supported versions, for illustration:

~~~bash
curl -v --resolve 'app.corp.example.test:443:10.40.12.20' --connect-timeout 5 --max-time 10 https://app.corp.example.test/health
~~~

**Do not use `--insecure/-k` as a fix.** If `curl` uses `HTTP_PROXY`/`HTTPS_PROXY`, client-side address overrides may **not indicate a direct network path to the origin**; read proxy/CONNECT output and remote socket before concluding.

## 39. Scenario A — VPN Connected, Client Does Not Install Pushed Route

**Context:** OpenVPN gateway is configured to push **10.40.0.0/16**. GUI shows Connected, client received VPN IP `10.250.0.6`, yet **`route print`/`ip route`** lacks `10.40.0.0/16`. Lookup for `10.40.12.20` picks the Wi-Fi default.

**Hypotheses to test:** pushed options not received/filtered, profile has `route-nopull`, client lacks privilege to add routes, agent deletes routes, or route application fails after handshake. **Do not immediately blame the VPN gateway firewall** because packets may never enter the tunnel.

**Controls:** client route logs at the exact time, server intent config, installed table, effective route, and check from a working client with the same profile. Only after identifying the policy owner fix provisioning/permissions or client profile; do not add persistent routes without understanding their lifecycle.

## 40. Scenario B — Wi-Fi Default Remains, Yet Traffic Is Actually Full Tunnel

**Context:** Windows `route print` has:

~~~text
0.0.0.0/0      → Wi-Fi
0.0.0.0/1      → VPN
128.0.0.0/1    → VPN
~~~

The operator concludes Internet must use Wi-Fi because the **`0.0.0.0/0` default** line is still present. Users report slow Internet after enabling VPN.

**Mechanism:** Two `/1` routes beat `/0` in specificity; most public IPv4 traffic is steered into the VPN. If the VPN hub lacks Internet egress/SNAT or policy blocks certain targets, Internet errors still occur even while internal tunnel access works.

**Controls:** route lookup to several real public IPs; check egress proxy/NAT at the VPN hub per policy. Do not delete `/1` if full tunnel is a security requirement.

## 41. Scenario C — Home Wi-Fi Network Overlaps Corporate Range

**Context:** Laptop is on LAN `10.40.12.0/24`, VPN route is `10.40.0.0/16`, internal app is `10.40.12.20:443`. Route lookup selects **Wi-Fi `/24`**, not tunnel `/16`. VPN session remains Connected.

**Direct mechanism:** Longest-prefix match sends requests to the overlapping LAN. A local host that happens to sit at `.20` may return RST or unexpected HTTP; this is a wrong-device risk, not necessarily a corporate certificate bug.

**Controls:** inspect `route get` to the IP, interface, ARP/neighbor on the LAN within lawful scope, and test on an approved alternate network. **Do not lower the VPN metric to force `/16` over `/24`**; controlled non-overlapping IP/NAT/host-route design is the real solution.

## 42. Scenario D — Two VPNs Advertise the Same Prefix

**Context:** Laptop has a corporate VPN and a test-environment VPN, both installing **10.40.0.0/16**; route tools show two routes for the same prefix via two interfaces. Behavior changes after reconnects.

**Candidates:** metric/interface metric, policy routing, route scope, auto-metric, or the VPN agent replacing routes upon a newer connection. **Do not assume the most recently added route wins**; kernel/OS lookup decides by specific rules.

**Controls:** capture tables, metrics, interface indexes, and effective routes before/after reconnect; verify prefix ownership and profile precedence. If one profile is not supposed to route production networks, address config via the MDM/VPN owner rather than altering the whole host for one ping.

## 43. Scenario E — Full Tunnel Internal Access Works, Internet Fails

**Context:** Client reaches `app.corp.example.test` via `10.40.12.20`; public Internet HTTPS times out after enabling VPN. Route lookup for `203.0.113.80` goes to `tun0` due to two `/1` routes.

**Hypotheses:** VPN gateway or egress proxy is not SNATing/forwarding Internet traffic, upstream firewall disallows the VPN pool source, public DNS is blocked by policy, or the full-tunnel VPN design omits Internet egress for this user class.

**Tests:** client DNS, route to public IP, tunnel counters, gateway egress NAT/route/firewall, TCP SYN and response. **Do not call this a split-DNS bug** if public DNS already returned an IP and TCP timed out. Do not switch to Wi-Fi default to evade inspection if full tunnel is mandatory.

## 44. Scenario F — Loss of Underlay Path to VPN Public Peer

**Context:** Tunnel connects, yet once full-tunnel policy applies, the VPN session keeps dropping. Route lookup to public peer **198.51.100.10** also returns the tunnel interface, or the client loses the policy protecting the peer path.

**Candidate mechanisms:** outer VPN packets loop into the inner tunnel; or the host route/policy exemption to the peer was removed. Not every VPN shows a static `/32`; some use fwmarks/socket binding.

**Controls:** route lookup to peer in the same context, VPN client logs, physical NIC outer UDP/TCP capture, handshake counters, and route-change timestamps. Modify exemptions/routes only after confirming the client mechanism so you do not create bypasses or overly broad paths outside policy.

## 45. Scenario G — Route Is Right, Internal DNS Returns Wrong IP

**Context:** VPN route `10.40.0.0/16` via tunnel is verified; yet `app.corp.example.test` from a browser resolves to **203.0.113.80** due to DoH or DNS suffix/zone configuration. Testing `10.40.12.20` directly succeeds.

**Candidate mechanisms:** split DNS/DoH/proxy DNS differs from the corporate resolver. **A valid route to `10.40.12.20` does not explain a request the app is sending to `203.0.113.80`.**

**Controls:** actual DNS answer inside the application, OS resolver/NRPT/scutil/resolvectl, local cache, and proxy context. When verifying HTTPS by IP, preserve hostname/SNI/cert instead of disabling TLS verification.

## 46. Scenario H — Browser Uses PAC Proxy While Curl Goes Direct

**Context:** Browser accesses Internet HTTPS via corporate proxy **10.40.5.10:3128** and times out; `curl` from the same laptop to the public origin succeeds via the local split route. Operator suspects a wrong VPN route for the origin IP.

**Candidate mechanisms:** Browser actually connects to the **internal proxy IP**, not the public origin; route lookup for the origin does not represent the browser socket. The proxy server may be down, policy-blocked, or PAC may return an unreachable address.

**Controls:** effective PAC/proxy choice, browser/network logs, TCP destination, `route get 10.40.5.10`, and proxy logs. Do not disable PAC/`HTTP_PROXY` to fix production if it is a mandatory Internet inspection path.

## 47. Scenario I — IPv4 Full Tunnel, IPv6 Takes Another Path

**Context:** IPv4 routes have **0.0.0.0/1 and 128.0.0.0/1** via VPN; IPv6 **`::/0`** still uses LAN. A service with AAAA is accessed over IPv6 by the browser, causing an unexpected public egress IP or getting blocked by the kill switch.

**Mechanism:** IPv4 and IPv6 routing/security policies are independent; “IPv4 full tunnel” does not prove IPv6 goes through the tunnel. This may be intentional dual-stack split design, a policy omission, or app AAAA preference.

**Controls:** DNS A/AAAA, `-4`/`-6` routes for each IP, app address family, IPv6 VPN profile, endpoint firewall, and DLP policy. Do not disable IPv6 or delete DNS AAAA records to hide the issue; escalate to the owner to clarify security requirements.

## 48. Scenario J — IPsec Tunnel Up, Traffic Selector Excludes Destination Subnet

**Context:** Site-to-site IKE SA is Established, yet on-prem hosts cannot reach cloud subnet `10.40.12.0/24`. On-prem route table contains `10.40.0.0/16` via tunnel. Negotiated Child SA protects only cloud **10.50.0.0/16**.

**Strong candidate:** packets to `10.40.12.20` do not match the selector/policy, even though the route points to the right tunnel. On route-based deployments, check both interface/VTI/XFRM, Child SA selectors, and host policies.

**Controls:** negotiated selectors of the exact Child SA, encrypt/decrypt counters, packet logs/drops, IPsec gateway ACL, and routes. Do not open selectors to **`0.0.0.0/0`** in production to test, as it can pull out-of-scope traffic into the tunnel.

## 49. Scenario K — Client Forward Right, Server Lacks Return Route to VPN Pool

**Context:** Laptop routes `10.40.0.0/16` via VPN, gateway log sees inner SYN from `10.250.0.6` to server `10.40.12.20:443`. Server capture sees SYN and emits SYN-ACK to **10.250.0.6:53120**, yet the VPN gateway receives no return.

**Candidate mechanisms:** server subnet/cloud router lacks a route back to **10.250.0.0/24**, firewall/NVA blocks it, or wrong next hop is selected. **A pushed route on the laptop cannot create a return route on the server.**

**Additional evidence:** server effective route to `10.250.0.6`, cloud route table/peering/TGW association, ACL/SG, NAT state, and two-sided captures. Do not conclude “VPN broken” when the server already sent SYN-ACK down the wrong path. Fix return routing or SNAT per approved architecture.

## 50. Scenario L — BGP Received Prefix, Cloud Subnet Does Not Use It

**Context:** Cloud VPN BGP session is Established and the control plane reports receiving **10.250.0.0/24** from on-prem. Cloud servers cannot reply to the remote-access VPN pool.

**Explanation:** A prefix received at a BGP peer/hop does not mean **the subnet route table is associated** or the route was propagated/selected into the server's FIB. There may be competing summary routes, wrong route table associations, blackhole states, route filters, or cloud service constraints.

**Controls:** advertised/received/selected routes at each peer, effective route of the server's exact subnet/ENI, route table association/propagation, next hop, and packet captures. **Do not modify the BGP neighbor session** when evidence shows it is up and the issue is propagation/association.

## 51. Scenario M — Gateway SNAT Changes Source CIDR from What Firewall Expects

**Context:** VPN gateway SNATs client pool `10.250.0.0/24` to **10.10.0.5**, then sends to cloud app `10.40.12.20:443`. Cloud firewall only permits inbound from `10.250.0.0/24`, so the app never sees SYN.

**Mechanism:** server/cloud firewall evaluates **post-SNAT source `10.10.0.5`**, not virtual client IP `10.250.0.6`. A rule that looks “right for the VPN pool” can fail to match the actual flow.

**Controls:** source IP/port in cloud firewall/guest logs, NAT policy/state at the VPN gateway, and cloud security rule scopes. Do not remove SNAT or open all sources to test, because changing source identity affects auditing, return routing, and applications.

## 52. Scenario N — TLS and Small Data Fine, Large Transfers Stall Over VPN

**Context:** Internal DNS is OK, lookup for `10.40.12.20` picks the tunnel, TCP SYN/SYN-ACK and small HTTP `/health` succeed. A 20 MiB download repeatedly times out; packet capture shows prolonged retransmissions of the same TCP SEQ range.

**Hypotheses:** PMTU black hole, tunnel overhead/MSS mismatch, blocked ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big. However, **application rate limits, server overload, proxy timeouts, and ordinary loss** can also produce small-vs-large differences.

**Controls:** approved small/large payload tests against the same endpoint, TCP MSS, route MTU, ICMP PTB, tunnel ingress/egress captures, and app/proxy latency. Adjust MTU/MSS or ICMP filtering only after proving the mechanism and assessing blast radius.

## 53. Scenario O — Reconnect Causes Routes to Temporarily Disappear

**Context:** User switches from Wi-Fi to hotspot, VPN reconnects successfully, yet for **10–30 seconds** internal apps are unreachable. Then it recovers on its own without restarting the app.

**Possibilities:** VPN client installs routes/DNS after session establishment, slow route provisioning, interface index change, unrefreshed DNS cache, BGP/rekey/route convergence, or endpoint posture checks temporarily restricting traffic. **Not every Connected state ensures routes have converged immediately.**

**Controls:** continuous timestamps for session, interface up, route table/`route get`, DNS answer, counters, and request errors; inspect logs/Events across the reconnect window. If seamless roaming is needed, evaluate convergence and retry behavior against SLOs instead of increasing timeouts indefinitely.

## 54. Scenario P — Site-to-Site Failover Tunnel Up, Return Route Uses Old Peer

**Context:** Two HA IPsec tunnels connect on-prem and cloud. Primary drops; backup tunnel IKE/Child SA is Up. Cloud route prefers the backup peer, yet on-prem return routing still points to the primary peer or firewall state did not move cleanly.

**Candidate mechanisms:** **asymmetric routing and failover convergence**: forward/return do not follow paths with compatible state/SA. An HA tunnel reporting Up does not prove the prefix is used symmetrically in both directions.

**Controls:** BGP best path/RIB/FIB on each side, route advertisements/withdrawals, failover timers, SA counters on both tunnels, firewall/NAT state, and timestamped packet captures. Do not force failover or reset SAs broadly without maintenance approval.

## 55. Scenario Q — VPN Client Uses Private DNS Without Route to DNS Server

**Context:** VPN profile sets DNS resolver **10.50.0.53**, while routes only grant **10.40.0.0/16**. Client tries to resolve `app.corp.example.test` via `10.50.0.53` and DNS queries time out. Connecting directly to internal IP `10.40.12.20` can succeed.

**Candidate mechanisms:** route or firewall to the **DNS server at `10.50.0.53`** is missing; the DNS server is not necessarily down nor is the private record wrong. A VPN can push a DNS server without **pushing the prefix needed to reach that server**.

**Controls:** route lookup to `10.50.0.53`, DNS UDP/TCP 53 packet trace, effective NRPT/systemd-resolved/scutil DNS routing, and DNS server logs. Fix both routing and security policy for the DNS path with the owner, rather than switching the whole machine to a public resolver and losing private-zone behavior.

## 56. Scenario R — VPN Kill Switch Blocks Internet When Tunnel Drops

**Context:** Corporate device enforces **require VPN** policy. After the tunnel drops, the route table still has a default via Wi-Fi, yet browsers/`curl` cannot reach the Internet; as soon as VPN reconnects, they succeed.

**Likely intentional mechanism:** host firewall/EDR/kill switch **blocks cleartext egress** when VPN posture is not met; the machine is not “missing a default gateway”. Having a route present does not mean the flow is permitted by security controls.

**Controls:** agent status, effective security policy/logs, VPN reconnection/identity failure, and packet counters; escalate to owner if the tunnel fails to come up. **Do not disable the kill switch, add firewall exceptions, or edit default routes to circumvent policy**; restore the tunnel properly and re-measure per security requirements.

## 57. Misconceptions That Cause Fixing the Wrong Layer

| Hasty claim | What must be verified |
| --- | --- |
| “VPN Connected means routes were pushed successfully.” | Did the client receive/install the effective route? |
| “Server pushes `10.40/16` so the kernel will use it.” | OS route table, policy, and more specific prefixes |
| “The VPN route is in the table so packets must enter the tunnel.” | Effective route lookup and capture from the exact source |
| “Low `/16` metric beats Wi-Fi `/24`.” | Longest-prefix match in the relevant table/policy |
| “Wi-Fi default remains, so VPN is split tunnel.” | Are `0/1` and `128/1` routed via the tunnel? |
| “IPv4 full tunnel implies IPv6 full tunnel.” | `::/0`, `::/1 + 8000::/1`, and IPv6 policy |
| “Full tunnel means no routes use LAN.” | Peer public exception, LAN, DNS/captive policy |
| “Having internal routes means internal DNS works.” | Resolver, DNS route, NRPT/split zones, and UDP/TCP 53 |
| “DNS NXDOMAIN and TCP timeout are both routing bugs.” | DNS response vs. post-DNS TCP |
| “A route to an FQDN can be read like a route to an IP.” | Resolve actual A/AAAA and route-lookup each address |
| “WireGuard peers push AllowedIPs from server like OpenVPN.” | AllowedIPs is configured at peer/manager; OS routes are separate |
| “Recent WireGuard handshake proves internal network passes.” | Inner IP routes, peer forwarding, return route |
| “IPsec IKE up means every subnet has a Child SA.” | Negotiated traffic selectors/SA counters |
| “BGP Established means prefix is installed in cloud subnet.” | Advertised/received/selected/FIB and propagation |
| “Laptop has pushed route so server has return route.” | Reverse route to VPN pool or SNAT address |
| “Tunnel gateway Up means all firewalls allow traffic.” | ACL/SG/NSG, host firewall, app listener |
| “Default route via VPN ensures Internet works.” | VPN hub NAT/proxy/Internet egress policy |
| “A failing proxy request proves the route to origin is wrong.” | Route to the actual **proxy socket destination** |
| “Browsers use the same DNS as `nslookup`/`curl`.” | DoH, per-app DNS, proxy/PAC, and caches |
| “TCP ping to VPN gateway proves the cloud app is healthy.” | Inner data path, routing, app TCP, and return |
| “Traceroute hop not replying means packets drop there.” | ICMP filtering/encapsulation; test destination TCP |
| “SYN reaches server means return route is fine.” | Where SYN-ACK returns, NAT/firewall state |
| “SYN missing in one capture proves VPN dropped it.” | Filter/namespace/offload/capture point and drops |
| “Small ping OK means large HTTP bodies are fine.” | MTU/PMTUD, MSS, TCP retrans, L7 timeouts |
| “VPN blocking home LAN means broken routing.” | Kill switch/local LAN block may be policy |
| “Fixing host routes fixes containers.” | WSL/VMs/containers have separate routing namespaces/NAT |
| “Changing Wi-Fi metric always resolves overlap.” | Longer CIDR and route policy; prefer IP planning |
| “Accessing Internet while VPN is down is a harmless check.” | Can bypass policy; forbidden if against rules |
| “Disconnect/reconnect always fixes bugs.” | Can destroy evidence, restart tunnel, and alter state |
| “One HTTP 200 proves all VPN flows are healthy.” | Source, path, port, IP family, load, retries, and SLO |
| “Opening `0.0.0.0/0` fixes the VPN.” | Exposure, traffic selectors, and firewalls need approval |
| “UDP and TCP behave identically.” | VPN outer transport, app UDP/QUIC, and state differ |

## 58. Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A["User cannot access target with VPN on"] --> B["Record source, target FQDN/IP, TCP/UDP, time"]
    B --> C{"VPN session/control plane up?"}
    C -->|No| D["Auth/IKE/SSL, peer underlay, endpoint policy, logs"]
    C -->|Yes| E["Read pushed/configured routes and OS installed routes"]
    E --> F{"Expected route installed?"}
    F -->|No| G["Push/filter/manager/permissions/client profile"]
    F -->|Yes| H["Lookup actual target IP: source, table, interface, IPv4/v6"]
    H --> I{"Selected route uses right VPN/path?"}
    I -->|No| J["Longest prefix, overlap, /1, metric, policy routing"]
    I -->|Yes| K["Capture source/tunnel/gateway and TCP SYN"]
    K --> L{"SYN reaches expected server or peer?"}
    L -->|No| M["Selectors, AllowedIPs, CNI, VPN gateway, firewall, NAT"]
    L -->|Yes| N{"Response returns to client?"}
    N -->|No| O["Server listener, return route, BGP, SNAT, NVA"]
    N -->|Yes| P["Check TLS/HTTP/gRPC, proxy, PMTU, retries"]
    D --> Q["Synthesize evidence and mechanism"]
    G --> Q
    J --> Q
    M --> Q
    O --> Q
    P --> Q
    Q --> R["Change approval / rollback / verify per failing cohort"]
~~~

This tree classifies investigation points, **not an automated algorithm to determine root cause**. A timeout can involve multiple mechanisms at once. For site-to-site, “pushed route” can be replaced by **BGP/static-route propagation**; for policy-based IPsec, also inspect selectors/SAs alongside route tables.

## 59. 20-Step Incident Runbook

1. **Define the failure**: which application, from which source, which FQDN/IP, port/protocol, timestamp, timeout or RST/TLS/HTTP?
2. **Record client context**: Windows/Linux/macOS/agent version, VPN profile, LAN address, VPN virtual IP, IPv4/IPv6.
3. **Verify VPN session**: auth, peer gateway, IKE/TLS handshake, Child SA/traffic selector, and tunnel counters if relevant.
4. **Identify provisioned routes**: push options, VPN client include/exclude, WireGuard AllowedIPs, static/BGP prefixes.
5. **Read installed route tables**: IPv4, IPv6, route tables, interface indexes, gateways, metrics, route flags.
6. **Check effective route to destination IP**: source IP, interface/next hop, policy table/mark if any; do not check only `0/0`.
7. **Check route to public VPN peer**: outer underlay path must work without tunnel recursion.
8. **Check split/full behavior**: `0/0`, `0/1 + 128/1`, IPv6 `::/0` or two `/1`s, allow/exclude prefixes, and kill switch.
9. **Check overlapping CIDRs**: LAN, VPN, containers, cloud VPC/VNet, and duplicate prefixes.
10. **Check split DNS**: actual A/AAAA, resolver, search domain/NRPT/scutil/resolvectl, DNS server route.
11. **Check proxy/per-app behavior**: PAC, `HTTP_PROXY`, CONNECT, DoH, app identity/WSL/VM/container namespace.
12. **Test small TCP to exact IP/port**: from failing client; separate DNS NXDOMAIN, refused, timeout, and TLS errors.
13. **Gather source evidence**: route lookup and packets/counters on logical VPN interface, avoiding out-of-scope payload capture.
14. **Gather VPN gateway evidence**: inner packets pre/post decryption, policy/selector match, NAT/forwarding.
15. **Gather intermediate network evidence**: BGP advertised/received/selected, site-to-site route propagation, firewall/NVA.
16. **Gather server evidence**: effective route to source, guest firewall, app listener, and SYN/SYN-ACK.
17. **Check return path**: post-SNAT source IP, cloud subnet route, VPN client pool prefix, stateful NAT, and ACLs.
18. **Separate MTU and L7**: small/large payloads, ICMP PTB, TCP retrans, TLS SNI/cert, HTTP Host/gRPC deadline.
19. **Conclude only with evidence**: distinguish “route not installed”, “route not selected”, “packet blocked”, and “server did not reply”.
20. **Remediate/verify**: owner, least privilege, change approval, rollback, failing source cohort, IPv4/IPv6, and post-fix SLO.

**A verification sequence can stop early** once a clear mechanism is established, such as route lookup choosing LAN `/24` instead of VPN `/16`. There is no need to capture across the entire cloud path when packets clearly never leave the LAN. Conversely, when route lookup is right and requests still time out, stop “tuning metrics to look pretty” and move to dataplane and return path.

## 60. Reusable Route/VPN/Hybrid Incident Report Template

~~~text
Incident ID / UTC timestamp / timezone / accountable owner:
User-visible symptom, failure rate, start time, request ID:
Client host, OS/version, VPN vendor/profile, auth mode:
VPN tunnel session, peer endpoint/IP/port, IKE/Child SA status:
Local LAN IP/CIDR/gateway, VPN virtual IP/interface:
Application source process/namespace, proxy/PAC/DoH:
FQDN and actual DNS A/AAAA, resolver/split DNS policy:
Intended VPN route prefixes/include/exclude/default:
Server pushed/configured routes and client accept/deny logs:
Client installed IPv4 and IPv6 routes, metrics, interface indexes:
Policy routing table/rules/marks/VRF if present:
Effective lookup to each target IP and VPN public peer:
Split/full tunnel classification, /1 overrides, IPv6 treatment:
Overlapping LAN/cloud/container CIDRs:
DNS resolver reachability and DNS query results:
Source connection 5-tuple, protocol/port, TLS SNI/HTTP Host:
Client local/tun/outer capture locations, counters/drops:
VPN gateway decrypted ingress and egress, selector/NAT state:
BGP advertised, received, selected, installed routes at each side:
Cloud/on-prem forward route, reverse route toward VPN pool:
Firewall/SG/NACL/NVA policies match actual post-NAT source:
Server socket/app state, SYN/SYN-ACK/RST/HTTP/TLS response:
MTU/MSS, ICMP PTB, small-vs-large body comparison:
Clock synchronization, capture completeness and limitations:
Working cohort vs failing cohort; app vs shell; IPv4 vs IPv6:
Evidence that falsifies each leading hypothesis:
Direct mechanism proven vs root cause unconfirmed:
Owner, proposed minimum change, approval and rollback:
Verification of VPN security/kill switch and no policy bypass:
Post-fix request status, latency/SLO, recurrence monitoring:
~~~

### Example of Insufficient-Evidence Conclusion

> “The VPN client received IP `10.250.0.6` and route lookup to `10.40.12.20` selects the tunnel. TCP SYN was observed at the VPN interface, but no captures exist at the gateway or server. There is insufficient basis to blame BGP, SG, or the VPN concentrator. Selectors/counters at the gateway, routes/ACLs at the destination network, and the return path must be checked before altering routing.”

### Example of Route Not Selected

> “During the failure window, the client had `10.40.0.0/16` via VPN and `10.40.12.0/24` on-link Wi-Fi. Route lookup for app `10.40.12.20` selected Wi-Fi `/24`; LAN capture showed the client sending ARP instead of inner SYN over VPN. The direct mechanism is CIDR overlap/longest-prefix match, not the destination server refusing connections. An addressing or designed policy-route solution is needed rather than arbitrarily changing the `/16` metric.”

### Example of Route Correct but Return Path Missing

> “Client `10.250.0.6` is routed via VPN; both the VPN gateway and server see SYN to `10.40.12.20:443`. The server returns SYN-ACK toward `10.250.0.6`, but the effective route on the server subnet points default egress away from the VPN gateway; no SYN-ACK is seen at the gateway. The mechanism is isolated to cloud subnet return routing. BGP/route table association and firewalls must be verified before approving a reverse-route fix.”

## 61. Layer-Appropriate Remediation and Safe Verification

| Verified mechanism | Owner-guided action | Risk if fixed improperly |
| --- | --- | --- |
| VPN server provides insufficient prefixes | Fix include route/push profile, client policy | Advertising excess sensitive subnets |
| Client rejects pushed routes | Fix agent/profile/permissions via MDM | Breaking posture/kill switch |
| Longest-prefix overlap with LAN | Non-overlapping CIDR design, NAT mapping, or controlled route policy | Losing LAN device access or misrouting |
| Two VPNs share the same prefix | Establish route/policy precedence per owner | Traffic enters another tenant's tunnel |
| Full-tunnel default, VPN hub lacks egress | Fix egress NAT/proxy/route/firewall at hub | Creating non-compliant Internet breakout |
| Outer VPN peer hit by route recursion | Restore underlay peer exemption per client design | Leaking other traffic outside VPN |
| Split DNS returns wrong IP | Fix resolver/zone/NRPT/suffix/DoH policy | Exposing private DNS, app hits wrong endpoint |
| PAC proxy path unreachable | Fix proxy/route to proxy and auth policy | Bypassing web inspection |
| IPv6 route/policy out of sync | Align IPv6 tunnel routes/firewalls or intentional block | IPv6 leak or connectivity loss |
| IPsec selector misses subnet | Align traffic selectors and routes in right SA | Over-widening crypto domain |
| Cloud BGP received, not installed | Fix filter/propagation/route association | Affecting multiple VPCs/VNets/prefixes |
| Return route to VPN pool missing | Install accurate route or approved SNAT | Blackhole routing/asymmetric state |
| SNAT makes source mismatch firewall | Fix scope for actual source and NAT design | Losing source identity or over-permitting |
| PMTU black hole | Allow appropriate ICMP PTB, tune MTU/MSS per test | Lowering throughput/impacting many workloads |
| CNI/host firewall blocks forwarded app traffic | Fix minimal policy for exact namespace/identity | Lateral access, enforcement bypass |
| Kill switch blocks Internet when VPN drops | Fix session root cause; keep protection policy | VPN bypass/data leak |

### Actions That Are Not Default Diagnostic Checks

**Do not** run **`route add/delete/change`**, **`Set-VpnConnection`**, edit AllowedIPs/PeerAuthentication, weaken IPsec encryption, disable firewall/EDR/kill switch, flush IPsec SAs/NAT state, or restart VPN gateways or entire cloud routers without approval. These changes **can disconnect many users, open flows outside the VPN, destroy incident evidence, and alter topology**.

If VPN configs are managed via **MDM, IaC, GitOps, central firewall policy, or an SD-WAN controller**, the fix must go into the **source of truth** and be deployed through the proper process; editing a single endpoint directly can be overwritten on reconnect.

### Verification Acceptance Criteria

1. **Route provisioning:** prefixes/default routes match policy, are installed, and persist after reconnect.
2. **Effective route:** real internal IPs select the VPN interface; public IPs follow split/full policy; public peer takes underlay properly.
3. **IPv4 and IPv6:** each IP family has valid routes/policy; no policy-violating DNS/IPv6 leaks remain.
4. **DNS:** internal names resolve to right private IPs using split-DNS resolvers; DNS servers are routable.
5. **Forward and return:** SYN/SYN-ACK observed at required points, NAT/ACL/BGP return path consistent.
6. **Application:** TLS certificate/SNI, HTTP Host/gRPC status, small/large payloads, and latency meet SLO.
7. **Security:** kill switch, full-tunnel egress inspection, policy segmentation, and least privilege remain intact.
8. **Resilience:** roaming, tunnel rekey/failover, reconnect, and Pod/VM rollout do not reproduce the fault.
9. **User acceptance:** previously failing sources retry the exact FQDN/port, method, network, and real state.
10. **Rollback:** administrators have a path back to prior config if failure rates or side effects rise.

## 62. Self-Practice Exercises and Suggested Answers

### Exercise 1 — Does VPN Connected Guarantee Routes?

VPN GUI reports Connected, yet Windows `route print` lacks `10.40.0.0/16`, and lookup for `10.40.12.20` selects Wi-Fi. Is there sufficient basis to conclude the application server is dead?

**Hint:** No. First check **route provisioning/client accept/install**; packets may never enter the VPN. Read pushed options/profile logs, effective route, and client errors.

### Exercise 2 — Longest Prefix or Metric?

VPN route `10.40.0.0/16` metric 5; LAN connected `10.40.12.0/24` metric 100. Which route does destination `10.40.12.20` pick in the same table if both are valid?

**Hint:** Usually **LAN `/24`**, because its prefix is longer than `/16`. Do not fix it by lowering `/16` metric without resolving the overlap.

### Exercise 3 — What Do Two `/1` Routes Do?

The route table still has default `0.0.0.0/0` via Wi-Fi, plus `0.0.0.0/1` and `128.0.0.0/1` via VPN. Can you claim IPv4 Internet traffic uses Wi-Fi?

**Hint:** No. The two `/1` routes cover IPv4 and are **more specific than `/0`**, so most public IPv4 traffic uses the VPN unless other routes/policies apply.

### Exercise 4 — IPv4 Full Tunnel and IPv6

The client has two IPv4 `/1` routes via VPN, while IPv6 `::/0` goes via Wi-Fi. Can you say all Internet traffic is encrypted by the tunnel?

**Hint:** No. IPv6 routes are independent; measure actual AAAA routing, kill switch, and IPv6 security policy.

### Exercise 5 — Windows Profile Route Differs from Effective Route

`Get-VpnConnectionRoute` displays the corporate route, yet `Find-NetRoute` to the corporate IP picks another interface. Which output should you trust when evaluating the current flow?

**Hint:** **Effective route lookup** for the real IP/source/context is the primary evidence of the forwarding decision. Profile routes are configuration/intent; explain why they diverge.

### Exercise 6 — Windows NextHop `0.0.0.0`

Windows `Get-NetRoute` shows the corporate prefix with `NextHop=0.0.0.0` and the VPN interface. Does this mean the client tries to send packets to gateway IP `0.0.0.0`?

**Hint:** No. In routing tables, next hop `0.0.0.0` can represent an **on-link/direct interface**; inspect the interface index/route context.

### Exercise 7 — Linux Policy Routing

`ip route show main` has the VPN `/16`, yet the app runs with an `fwmark` steered by `ip rule` through a separate table out Wi-Fi. Is the `main` table enough to prove the app uses the VPN?

**Hint:** No. Check **`ip rule show`, `route tables all`, and lookup by source/mark/context**; also inspect the actual app socket/flow.

### Exercise 8 — macOS `utun` Changes Numbers

After reconnect, the VPN interface changed from `utun3` to `utun5`, `route get` to the app still picks `utun5`, and TCP works fine. Should you conclude the VPN is misconfigured because the interface name changed?

**Hint:** No. `utun` numbers can change across lifecycles; what matters is effective route/identity and TCP outcome.

### Exercise 9 — OpenVPN Push Ineffective

OpenVPN server pushes `10.40.0.0/16`, yet the client is configured with `route-nopull` and does not install it. Is this a cloud CNI bug?

**Hint:** Not yet. Inspect **client routing policy/push acceptance** and owner; do not touch cloud CNI before packets are even routed into the tunnel.

### Exercise 10 — WireGuard AllowedIPs

WireGuard peer has `AllowedIPs=10.40.0.0/16` and a recent latest handshake. Is that enough to conclude the client reaches `10.40.12.20`?

**Hint:** No. Check **OS effective route**, peer cryptokey selection, gateway forwarding, return path, and firewall rather than treating handshake as app-level health.

### Exercise 11 — Policy-Based IPsec Selector

IPsec route to `10.40.12.20` goes via the tunnel, yet the negotiated remote selector is only `10.50.0.0/16`. What should you check?

**Hint:** Actual **Child SA traffic selectors/policy matching**; a right route does not prove packets are protected by IPsec.

### Exercise 12 — BGP Established

Cloud/on-prem BGP session is Established and received `10.250.0.0/24`, yet the cloud server subnet lacks a route to that pool. Is this a contradiction?

**Hint:** No. A received BGP prefix does not guarantee it was **selected/installed/propagated** into the appropriate route table; check FIB and association.

### Exercise 13 — Pushed Route Does Not Create a Return Route

The client has a VPN route to `10.40.12.20` and the server sees SYN, yet SYN-ACK leaves out a different Internet default gateway. Which direction is broken?

**Hint:** **Return route/routing asymmetry** at the server/cloud/on-prem side, which cannot be solved merely by adding routes on the client.

### Exercise 14 — Server Sees Different Source Than VPN Pool

Client `10.250.0.6` reaches the server, yet server logs show source `10.10.0.5`. Is the packet spoofed?

**Hint:** Not necessarily. It may be **SNAT at the VPN gateway/proxy**. Check pre/post-NAT source mappings and compare firewall policy against the actual tuple.

### Exercise 15 — VPN Public Peer Route Loop

After installing a full tunnel, the route to the public peer IP also gets directed into the tunnel and the session drops. Which hypothesis should you check?

**Hint:** Missing or broken **underlay peer route / socket fwmark exception**. Inspect the VPN client mechanism and route lookup/outer packet capture before editing.

### Exercise 16 — DNS Server Outside VPN Prefix

Split VPN has route `10.40.0.0/16`, while VPN DNS resolver is `10.50.0.53`. Internal app FQDN fails to resolve, while direct TCP to `10.40.12.20` works. Which leg do you suspect?

**Hint:** The path to **DNS resolver `10.50.0.53`**, including route, VPN policy, UDP/TCP 53, and server health. Do not switch to public DNS to mask private-zone errors.

### Exercise 17 — PAC Proxy Changes Destination

The browser calls `https://partner.example.test`, yet PAC uses proxy `10.40.5.10:3128`. When analyzing the browser's TCP socket, which address must you route-lookup first?

**Hint:** **`10.40.5.10`**, because that is the actual TCP destination the browser connects to; the public origin may be fetched by the proxy on its behalf.

### Exercise 18 — DoH Returns Different IP Than VPN DNS

Windows `Resolve-DnsName` from OS returns corporate app `10.40.12.20`, yet a browser with DoH enabled gets a public IP and TLS hostname mismatch. Can you call the VPN route broken?

**Hint:** Not yet. Compare **app DNS/proxy behavior, FQDN→IP**, and Host/SNI. A right VPN route to `10.40.12.20` does not prove the browser uses that IP.

### Exercise 19 — Split Tunnel Policy vs. Kill Switch

The VPN drops, the Wi-Fi default route remains, yet the Internet cannot be opened. Is this definitely an OS routing bug?

**Hint:** No. **Kill switch/EDR/device posture policy** may intentionally block egress; do not bypass policy to test.

### Exercise 20 — Traceroute Asterisks

Traceroute to `10.40.12.20` shows asterisks on two intermediate hops, yet the HTTPS endpoint completes. Do asterisks prove those two hops drop all traffic?

**Hint:** No. ICMP TTL/Time Exceeded can be filtered or hidden by VPN/cloud. Rely on TCP/app outcomes and path-specific logs.

### Exercise 21 — PMTU Black Hole

VPN route lookup is right, TCP handshake OK, small GET returns 200, yet large responses stall and TCP retransmits the same byte range. What should you suspect?

**Hint:** **PMTU/MSS/ICMP PTB or tunnel overhead** is a strong candidate; also rule out proxy timeouts/app bottlenecks. Do not edit DNS routes when already proven right.

### Exercise 22 — Pre/Post-NAT Source and Destination

The server sees post-VPN-gateway SNAT source `10.10.0.5`, yet the firewall only allows `10.250.0.0/24`. What rule might be missing?

**Hint:** The firewall evaluates **`10.10.0.5`** rather than the original pool; align policy/NAT ownership without opening all sources to test.

### Exercise 23 — Dual Tunnel Failover

Primary VPN tunnel is Down, secondary is Up, yet cloud forward selects secondary while on-prem return route points to primary. Some TCP sessions time out. Which mechanism do you suspect?

**Hint:** **Asymmetric routing / BGP convergence / stateful inspection** mismatch across both directions. Inspect FIB/SA counters/captures of both tunnels, not just GUI Up.

### Exercise 24 — Metric vs. Source Policy

Two `/16` routes for the same prefix go via VPN A and VPN B; an app has policy based on UID/mark. Can you use the route metric column in the main table to assert the app picks VPN A?

**Hint:** No. **Policy routing/source marks** may select another table first. Record the app context and appropriate route lookup.

### Exercise 25 — Container/WSL Differs from Host

Windows host `Test-NetConnection` to the internal app succeeds over VPN, yet WSL2 `curl` times out; WSL has a default route via a virtual gateway. Is there sufficient basis to say the VPN server did not push routes?

**Hint:** Not yet. The host already succeeded; investigate **WSL virtual networking, forwarded traffic/SNAT, VPN client policy, and routes from inside WSL's namespace** instead of changing the global Windows default route.

### Exercise 26 — One-Way Evidence

On the laptop, `tcpdump` on the tunnel sees TCP SYN to `10.40.12.20:443`, yet sees no SYN-ACK. Can you conclude the gateway dropped SYN?

**Hint:** Not yet. SYN may have reached the server; the return path may be broken, or the capture filter/point incomplete. Obtain gateway/server packet evidence and reverse routing.

### Exercise 27 — Full Tunnel Verification

After adjusting VPN gateway egress, internal apps and public HTTPS both succeed. Which two security checks must still be done?

**Hint:** Verify **policy-compliant IPv4/IPv6 egress** and **that kill switch/exceptions introduce no unauthorized bypass**; verify return path, private DNS, and previously failing sources, not just public test pages.

### Exercise 28 — Writing an Evidence-Bounded Conclusion

Client receives `10.40.0.0/16` via VPN, route lookup picks the tunnel, and VPN Tx byte counter increments when `curl 10.40.12.20:443` times out. There are no gateway/server captures, return route checks, or firewall logs yet. Write the conclusion.

**Hint:** “Route is installed and effective lookup selects the tunnel in the test context; Tx traffic appeared on the interface, yet **SYN reaching the server or responses returning is not yet proven**. There is insufficient basis to blame the server, BGP, SG, or IPsec. Cross-check gateway decrypted flows, peer selectors/counters, server SYN/SYN-ACK, reverse routing, and security policies before intervening.”

## 63. Key Takeaways

**VPN Connected does not imply every subnet is reachable.** Separate three states: **configured/pushed route**, **installed route**, and **effective route chosen by the kernel for the real IP/source/app**. In split tunneling, only defined prefixes traverse the VPN; in full tunneling, the IPv4 default can be shadowed by **`0.0.0.0/1 + 128.0.0.0/1`** even while the Wi-Fi `/0` default remains. **Longest-prefix match usually beats metric within the same routing table**, while policy routing, per-app rules, IP family, and proxies can make app behavior diverge from shell commands.

**Forward and return paths must be checked separately**: client routing, VPN gateway, IPsec traffic selectors, BGP/static route propagation, subnet/cloud routing, SNAT, firewall, and server route back to the VPN client pool. A **tunnel Established/BGP Established/route print containing the prefix** does not replace TCP SYN/SYN-ACK and packet evidence. If DNS returns the wrong IP or a browser uses a proxy, fix **DNS/PAC/actual destination** rather than adding guessed routes. If TCP connects yet TLS/HTTP/gRPC or large payloads fail, move to **SNI, certs, Host, application logs, PMTU/MSS**, and corresponding timeouts.

**Do not disable the kill switch, security inspection, IPv6 policy, IPsec selectors, or modify default routes to test.** Propose only minimal changes after verifying the mechanism, with the right owner, approval, rollback, and verification from **the exact source that originally failed** across the right FQDN/IP, IPv4/IPv6, transport, payload, and SLO.
