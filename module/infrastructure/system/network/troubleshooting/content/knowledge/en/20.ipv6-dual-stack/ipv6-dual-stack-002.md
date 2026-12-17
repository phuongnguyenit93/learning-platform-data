# Inspecting Link-Local Addresses, Global Addresses, and Interface Scope

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **IPv6 link-local addresses**, **Global Unicast Addresses (GUA)**, and **Unique Local Addresses (ULA)** by prefix, scope meaning, and routability.
- Explain why `fe80::/10` requires **interface/zone** context, why `fe80::1%eth0` and `fe80::1%wlan0` can be two different destinations, and why the `%...` suffix is not transmitted as part of the IPv6 address on the wire.
- Read IPv6 addresses, prefix lengths, `tentative`, `preferred`, `deprecated`, and `dadfailed` states, and address lifetimes to identify which addresses can be used as a source.
- Understand the role of **Router Advertisement (RA)**, **Neighbor Discovery (ND)**, **SLAAC**, and **DHCPv6**, and why an IPv6 default route has a **router's link-local address** as its next hop.
- Properly verify source IP, interface, route, neighbor state, and application outcome when a dual-stack host has both A and AAAA records.
- Use `ip -6`, `ping -6`, `tcpdump`, `curl -6`, PowerShell, and proxy/firewall logs to isolate root causes instead of making configuration changes by guesswork.

This lesson is in the **IPv6 and Dual-Stack** chapter of the **NETWORK_TROUBLESHOOTING** module. The module trains a workflow of defining symptoms and impact scope, then checking DNS, IP, routing, TCP, TLS, and HTTP using measurements, packet captures, and logs. In IPv6, identifying the **exact address and interface scope** is essential before concluding "IPv6 is broken," "DNS AAAA is wrong," or "the firewall is blocking."

> Names like `api.example.test`, `client-vpn-07`, `server-v6` and addresses in `2001:db8::/32` are used **for illustration only**, not as public Internet resources. Only run tests against sources and destinations you are authorized to access.

## 1. Distinguishing Three Common Address Types

### 1.1. Core Comparison Table

| Type | Prefix / Example | Usage Scope | Key Diagnostic Points |
| --- | --- | --- | --- |
| **Link-local unicast** | `fe80::/10`, e.g., `fe80::a1b2:3c4d:5e6f:7a8b` | **Meaningful only on a single link**; normal IPv6 routers do not forward packets with link-local source or destination across links | When a host has multiple interfaces, specify zone/interface; do not use it to reach a server on another subnet via a router. |
| **Global Unicast Address (GUA)** | Many public IPv6 addresses within `2000::/3`; doc example `2001:db8:10::17` | Has **global scope** as an address type; actual Internet reachability still depends on allocation/route/firewall/policy | Having a GUA on a NIC does not guarantee a default route, return path, or allowing policy; `2001:db8::/32` is reserved for documentation and not Internet-routed. |
| **Unique Local Address (ULA)** | `fc00::/7`, commonly `fdxx:...`; e.g., `fd42:100:20::17` | Used in internal networks or intentionally routed between sites; not used as public Internet GUA | ULA is **not** link-local; it can cross internal routers if routes/policies permit. |
| **Loopback** | `::1/128` | Current host only | Reaching `::1` does not prove Ethernet/VPN interfaces work. |
| **Unspecified** | `::/128` | Indicates no assigned address; not a normal unicast destination | May appear as source in configuration/ND messages like DAD; never configure as a service target IP. |
| **Multicast** | `ff00::/8`, e.g., `ff02::1` | Depends on multicast scope field; `ff02` is link-local multicast | Used in Neighbor Discovery/Router Discovery; do not confuse with global unicast. |

Two meanings of "global" must be separated:

1. **Address scope**: a GUA has global unicast address scope; on Linux, the `scope global` label also commonly appears on **ULA** addresses because they are not link-local.
2. **Actual connectivity**: requires routes, neighbor resolution, policy, listener, and return path. An address that looks like a GUA does not prove Internet connectivity.

### 1.2. `fe80::/10` and `fe80::/64` Do Not Contradict Each Other

The block reserved for link-local unicast is **`fe80::/10`**. In standard link-local addressing, interfaces typically use a **`fe80::/64`** prefix with a 64-bit interface identifier. Do not conflate "the reserved link-local range" with "the prefix length displayed on a single interface" as values that must always match.

On an OS, you may see:

```text
inet6 fe80::a1b2:3c4d:5e6f:7a8b/64 scope link
```

This line shows a **link-local address on a specific interface**. Seeing another `fe80::...` on a different interface does not mean both addresses share the same broadcast domain/VLAN. IPv6 link-local addresses are meaningful only within the link attached to that interface.

### 1.3. ULA Is Not "Same-VLAN Only"

Suppose an internal network has these prefixes:

```text
Site A: fd42:100:10::/64
Site B: fd42:100:20::/64

Router/VPN has routes between both sites:
  fd42:100:10::17 --> fd42:100:20::30  can connect if policy allows
```

A ULA can be forwarded by routers between internal segments. Conversely, link-local `fe80::abcd` at Site A **cannot be forwarded by ordinary IPv6 routers to Site B**. If an application at Site A tries to connect to the link-local address of a server at Site B, that is the wrong address type/path, not simply a missing TCP/443 rule.

## 2. What Is Interface Scope (Scope Zone)?

### 2.1. A Host with Multiple Independent Links

Suppose a laptop has two interfaces:

```text
                          Laptop
                 +-------------------+
                 | eth0        wlan0 |
                 +---+-----------+---+
                     |           |
                 VLAN 10       Wi-Fi/LAN 20
                     |           |
          Router A: fe80::1   Router B: fe80::1
```

Both routers **are permitted to share `fe80::1`**, because they belong to different links. If the laptop runs:

```bash
ping -6 fe80::1
```

many environments will require **specifying the interface** or fail to determine scope. The 128-bit address `fe80::1` alone does not distinguish Router A from Router B.

A scoped link-local address requires a **zone identifier** on the host side, for example:

```text
fe80::1%eth0     -> link-local router on eth0
fe80::1%wlan0    -> link-local router on wlan0
fe80::1%12       -> OS-local scope/zone by index, e.g., Windows
```

The `%eth0`, `%wlan0`, or `%12` part is **interface/zone selection context on the sending machine**, not part of the 128-bit IPv6 address transmitted in the packet. Index numbers are **local to one host** and can change as adapters are added or removed; **never copy a server's index to another client**.

### 2.2. Zone ID, Interface Name, and Interface Index

| Form | Common Environment | Notes |
| --- | --- | --- |
| `fe80::abcd%eth0` | Linux and many tools supporting interface names | Name must match the actual interface on the host running the command. |
| `fe80::abcd%ens160` | Linux VMs using predictable NIC names | `eth0` in examples is illustrative; do not assume real hosts have this name. |
| `fe80::abcd%12` | Windows and tools using interface/zone index | Index must be retrieved on the local host; differs across machines. |
| `-I <interface>` or `-S <source>` flags | `ping`/socket tools on some OSes | Syntax and behavior vary by version; consult tool documentation. |

For global-scope addresses, adding `%interface` to an IPv6 literal is normally unnecessary; **route selection** picks the appropriate interface automatically. Even so, when diagnosing multi-NIC hosts, still record the **selected interface and source address** to understand the flow, even for global destinations.

### 2.3. Link-Local in URLs and Application Configuration

IPv6 literals in URLs require square brackets, e.g.:

```text
https://[2001:db8:20::30]:8443/health
```

If an application must use a **link-local literal in a URI**, zone notation in URLs follows specific encoding rules (such as encoding `%` as `%25` under URI zone-identifier syntax). However, **browsers, HTTP clients, and proxies do not uniformly support** link-local scoped URIs. Do not assume copying `fe80::abcd%eth0` directly into a URL is valid; many libraries reject it or require separate socket APIs.

**Operational recommendation:** HTTPS/RPC services across subnets should have an FQDN, GUA or ULA address, and clear routing/authorization. Link-local is suited for checking same-link devices, next hops, and Neighbor Discovery, not for delivering services across routed networks.

## 3. How Are IPv6 Addresses Assigned to an Interface?

### 3.1. Common Configuration Sources

An interface can simultaneously hold **multiple IPv6 addresses**:

```text
ens160
  fe80::a1b2:.../64            link-local
  2001:db8:10:20::17/64        global-scope address
  2001:db8:10:20:xxxx:.../64   temporary/privacy address
  fd42:100:20::17/64           unique-local address
```

Sources of assignment:

- **Auto-generated link-local** when IPv6 is enabled and an appropriate interface comes up, or configured manually; subject to Duplicate Address Detection (DAD).
- **SLAAC** based on IPv6 Router Advertisements and Prefix Information Options with appropriate flags, combined with the OS's stable/privacy interface identifier generation.
- **Stateful DHCPv6** can assign addresses and other configuration where deployment requires it. DHCPv6 is not the typical mechanism for setting a **default gateway**; default routers are normally learned from RAs.
- **Static configuration** via host/network manager/cloud-init/VM platform.
- **Temporary/privacy addresses** reduce the ability to correlate connections to a fixed interface identifier; lifecycle and source selection depend on OS and policy.

RAs can advertise prefixes, default-router lifetime, link MTU, and DNS via appropriate options/implementations; DHCPv6 and RA are not mutually exclusive mechanisms. Do not assume the `Managed flag` or `OtherConfig flag` in an RA **alone** guarantees an actual DHCPv6 server is handing out addresses on that link.

### 3.2. Address States Critical for Intermittent Failures

| State / Attribute | Diagnostic Meaning | What to Check |
| --- | --- | --- |
| `tentative` | Address is undergoing DAD and is not yet ready for normal source use. | DAD duration, ND traffic, state after interface comes up. |
| `dadfailed` | DAD failed; indicates address collision/duplication or abnormal ND behavior. | Link/VLAN, neighbor cache, duplicate config, RA, hypervisor/bridge. |
| `preferred` | Address is valid and preferred for **new connections** per source selection policy. | Routing and firewalls still need verification. |
| `deprecated` | Address is not necessarily invalid yet, but no longer preferred for new connections. | `preferred_lft`, prefix transition/renumbering, apps binding old source. |
| `valid_lft` | Remaining time the address is considered valid per address management. | Expiring values, RA/DHCPv6 renewal, or static config. |
| `preferred_lft` | Remaining time the address is preferred as a source for new connections. | Not identical to `valid_lft`. |
| `temporary` / privacy | Address generated for source privacy. | Source may rotate over time, affecting IP-specific allowlists. |
| `mngtmpaddr` or OS flags | Hints at temporary address generation policy. | Not every environment displays the same flags. |

An address **still present on the interface** but `deprecated` may not be selected for new TCP connections; yet an application that already bound the source or holds existing sockets may keep using it while valid. Do not treat the count of `inet6` lines as proof that all addresses are usable.

### 3.3. Prefix Length and Host Routes

A GUA often appears as `2001:db8:10:20::17/64` on a SLAAC LAN, but not every IPv6 interface must be `/64`. You may see `/128` for loopbacks/service addresses, point-to-point models, prefixes routed to a host/tunnel, or specialized configs.

Do not turn "SLAAC typically uses /64" into "every /128 IPv6 is wrong." Inspect **address, on-link prefix information, route, gateway, and interface type** against the actual design.

## 4. An IPv6 Default Route Via a Link-Local Address Is Normal

### 4.1. Example Valid Routing Table

On a Linux host with GUA `2001:db8:10:20::17/64`, the routing table may show:

```text
2001:db8:10:20::/64 dev ens160 proto ra metric 100
fe80::/64 dev ens160 proto kernel metric 256
default via fe80::1 dev ens160 proto ra metric 100
```

Meaning:

- The GUA is used as the **source** of a connection to a global server when chosen by source selection.
- The on-link router is identified via **link-local `fe80::1`**.
- IPv6 packets sent to a global server still retain **destination = server's IPv6**, not replaced by `fe80::1` in the IP header.
- The host uses Neighbor Discovery to resolve the link-layer address corresponding to `fe80::1` on `ens160`, then forwards the packet to the next hop.
- `dev ens160` resolves the scope of the link-local next hop. The next hop does not need to be a GUA to route externally.

**Do not change a `fe80::...` default gateway to a global address just because it looks "internal."** This is standard IPv6 Router Discovery design.

### 4.2. Router Advertisement and Default Router

RAs are normally transmitted by a router with a **link-local IPv6 source**, sent to the all-nodes link-local multicast `ff02::1` or unicast depending on context. Hosts process RAs to learn default routers and on-link/prefix information per policy. Router Solicitations (RS) can be sent to `ff02::2`.

For Neighbor Discovery, useful ICMPv6 types include:

| ICMPv6 type | Name | Used to Observe |
| ---: | --- | --- |
| 133 | Router Solicitation (RS) | Host discovering routers on the link. |
| 134 | Router Advertisement (RA) | Router advertising default-router/prefix and related info. |
| 135 | Neighbor Solicitation (NS) | Resolving MAC/checking neighbor, running DAD, and other ND tasks. |
| 136 | Neighbor Advertisement (NA) | Replying to or updating neighbor information. |
| 2 | Packet Too Big | Feedback on IPv6 Path MTU limits, critical when large payloads fail. |

Valid ND/RA/RS packets have protective checks such as **IPv6 Hop Limit 255** at the receiver in ND contexts, limiting off-link spoofing. Record the ICMPv6 type, source/destination IP, and interface; do not classify all ICMPv6 as "ping" and block all ICMPv6 in the firewall.

### 4.3. Neighbor Discovery Differs from IPv4 ARP

IPv6 uses **Neighbor Discovery** (ICMPv6), not ARP, to resolve IPv6 MAC addresses:

```text
Host: GUA 2001:db8:10:20::17
      default via fe80::1 dev ens160
        |
        | NS sent to corresponding solicited-node multicast
        v
On-link router: fe80::1
        |
        | NA / neighbor cache
        v
Host learns next-hop link-layer address
```

Neighbor cache entries can be in `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `FAILED`, or `INCOMPLETE` states depending on the OS. **`STALE` is not an error by itself**; it simply means there has been no recent reachability confirmation. Persistent `FAILED` or `INCOMPLETE` while the host needs to send packets suggests examining NS/NA, interface, VLAN/bridge, and ICMPv6 policy.

If two NICs both learn a router `fe80::1`, neighbor entries must be distinguished by **interface**. A MAC/neighbor on `eth0` must never be treated as evidence for `wlan0`.

## 5. IPv6 Source Address Selection When a Host Has Multiple Addresses

### 5.1. Source Address Selection Is Not "Pick the First Line"

A dual-stack or multi-prefix IPv6 host may have:

```text
Interface ens160:
  fe80::a1b2:.../64
  fd42:100:20::17/64
  2001:db8:10:20::17/64
  2001:db8:10:20:92a1:....../64 (temporary)
```

When connecting to `2001:db8:40::20`, the OS chooses a source address using **address selection policy** (standard rules such as RFC 6724 and OS/implementation adjustments), route, scope, preferred/deprecated status, label, prefix, and application binding options. Do not assume the source is the shortest GUA or the first line in `ip addr`.

Connections to **link-local** destinations normally use a **link-local source on the matching interface**. Using a link-local source for an off-link/routed destination is a scope violation. Connections to internal ULAs may select a ULA if policy/routes match; specific source selection rules must be verified on the actual host.

### 5.2. Real-World Failure Scenarios

- **Hardcoded IPv6 allowlist:** application picks a new temporary IPv6 address; firewall/service only allows the old address and starts denying.
- **Renumbering:** old prefix is still `valid` but `deprecated`; new connections select the new prefix; return routes/firewalls have not been updated yet.
- **Multiple interfaces/VPN:** a GUA source is chosen on an unexpected interface due to route/metric/policy.
- **Application binds a specific source:** `ip route get` does not reflect the app's source because the socket uses `bind()`, fwmark routing policy, namespace, or proxy.
- **DAD failure:** an address appears in listings but is `dadfailed` and cannot be used normally.

To distinguish these, record the **actual source IP** in socket/packet captures, **not merely configured IPs**.

## 6. Inspection Procedure on Linux

The commands below are for authorized environments and are **read-only observation**. Run them on the exact host/namespace of the failing process. A test from an admin laptop does not substitute for the behavior of the affected pod/service.

### Step 1 — Record Clock, Interfaces, and Addresses

```bash
date --iso-8601=seconds
ip -br link
ip -6 addr show
ip -6 addr show dev ens160
```

Hypothetical sample output:

```text
2: ens160: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500
    inet6 2001:db8:10:20::17/64 scope global dynamic
       valid_lft 7120sec preferred_lft 3520sec
    inet6 fd42:100:20::17/64 scope global
       valid_lft forever preferred_lft forever
    inet6 fe80::a1b2:3c4d:5e6f:7a8b/64 scope link
       valid_lft forever preferred_lft forever
```

This is a **content sample**; labels/flags vary by kernel and tools. Read:

- Interface `ens160` and `UP`/`LOWER_UP` state.
- Link-local IPv6 `scope link` bound to this interface.
- Both GUA and ULA can appear as `scope global` on Linux, even though ULA is not a public Internet address.
- `valid_lft`/`preferred_lft` can change via RA/DHCPv6 or policy.
- Any `temporary`, `deprecated`, `tentative`, or `dadfailed` flags if present must be recorded.

To read only link-local addresses, `ip` commonly supports scope filtering:

```bash
ip -6 addr show scope link
```

Do not run `ip -6 addr show scope global` and declare every listed address has Internet connectivity.

### Step 2 — Check Routes and Link-Local Next Hop

```bash
ip -6 route show
ip -6 route show default
ip -6 route get 2001:db8:40::20
ip -6 rule show
```

Example:

```text
2001:db8:40::20 via fe80::1 dev ens160 src 2001:db8:10:20::17 metric 100
```

Interpretation: the system intends to send to `2001:db8:40::20` from source `2001:db8:10:20::17`, via next hop `fe80::1` on `ens160`. This is a valid route, **not an indication that the source IP will become `fe80::1`**.

`route get` reflects lookup in the invoking shell's context, not proving that an application in another namespace, VRF, or with explicit source binding uses that same route. Compare against actual sockets and PCAPs when needed.

If the host lacks an IPv6 default route, it can still:

- Reach **on-link** IPv6 via link-local.
- Reach **on-link prefixes** or specific routes.
- Fail to reach an external GUA lacking a matching route.

**A successful link-local ping does not prove an external IPv6 default route exists.**

### Step 3 — Ping Link-Local with Exact Zone/Interface

If the on-link router uses `fe80::1` on `ens160`:

```bash
ping -6 -c 3 -W 2 'fe80::1%ens160'
```

On many Linux `iputils ping` builds, the interface can also be specified via the corresponding option:

```bash
ping -6 -I ens160 -c 3 -W 2 fe80::1
```

Zone syntax and `-I` support depend on version/tool. **Run only if you know the on-link router actually uses this address.** A successful ping indicates ICMPv6 Echo Request/Reply worked in that scope at test time; it does not prove TCP/443, HTTP, or router forwarding works.

If ping times out:

1. Check the actual interface, link state, and VLAN/bridge.
2. Inspect `ip -6 neigh` and capture NS/NA.
3. Check ICMPv6 Echo policy on router/host.
4. Verify whether the router actually uses **`fe80::1` on that interface**.
5. Do not conclude "IPv6 does not work" solely from blocked Echo Replies.

### Step 4 — Inspect Neighbor Cache per Interface

```bash
ip -6 neigh show
ip -6 neigh show dev ens160
```

Example:

```text
fe80::1 dev ens160 lladdr 02:00:5e:10:20:01 router REACHABLE
fe80::abcd dev ens160 INCOMPLETE
```

Know whether the target is a router or host; `REACHABLE` shows the neighbor was recently confirmed, while `INCOMPLETE` shows the link-layer address had not resolved at measurement time. Do not assume `STALE` is an error or that `REACHABLE` guarantees Internet path health. When neighbor resolution fails, check NS/NA and ingress/egress packets on the **exact interface**.

### Step 5 — Test a Global Destination and Confirm Actual Source

```bash
ping -6 -c 3 -W 2 2001:db8:40::20
```

This example uses a documentation address; in a lab, use a real reachable address. Record:

- Actual destination and looked-up route/source.
- ICMP Echo success/failure along with the **limitations of ping**.
- If ping fails while TCP/TLS succeeds, Echo may be filtered; do not treat ping as a prerequisite for HTTPS.

To check IPv6 TCP/TLS/HTTP against an authorized FQDN with AAAA, run:

```bash
curl -6 --connect-timeout 4 --max-time 12 -sS \
  -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} http=%{http_code} connect_s=%{time_connect} total_s=%{time_total}\n' \
  https://api.example.test/health
echo "curl_exit=$?"
```

`curl -6` forces IPv6 for the target connection in direct paths, though if a proxy is used, connection addresses and DNS lookup may differ from the origin. Record proxy configuration, `remote_ip`, `local_ip`, HTTP code, and exit code. If `http=000`, **no HTTP response was received**; do not call it "HTTP 000 returned by the server."

When pinning **a single IPv6 address** in a direct HTTPS test while keeping hostname for SNI and certificate validation:

```bash
curl -6 --noproxy '*' \
  --resolve 'api.example.test:443:[2001:db8:40::20]' \
  --connect-timeout 4 --max-time 12 \
  -sS -o /dev/null \
  https://api.example.test/health
```

Using `--resolve` **bypasses normal AAAA selection** for this test; success does not prove DNS AAAA is correct. `--noproxy '*'` intentionally tests a **direct** path, different from an application path using a proxy. Never use `-k` to disable TLS certificate verification.

### Step 6 — Inspect IPv6 Sockets and Bind Addresses

```bash
ss -6 -lntp
ss -6 -ntp
```

Check whether the service listens on:

- `[::]:443`: IPv6 wildcard within that network namespace, still subject to firewall/route/policy.
- `[2001:db8:10:20::17]:443`: bound to a specific GUA.
- `[fd42:100:20::17]:443`: bound to a specific ULA.
- `[::1]:443`: IPv6 loopback only.

Whether `[::]:443` accepts IPv4-mapped connections depends on `IPV6_V6ONLY` and OS/socket configuration; **never use `ss -6` to claim IPv4 is also served**.

If the service listens only on `::1`, remote machines cannot connect directly via the NIC using GUA/ULA even if the firewall permits it. If a service bound an old GUA that was renumbered, a new address appearing on the NIC will not automatically rebind the application.

## 7. Inspection Procedure on Windows

### 7.1. Read Addresses, State, and Interface Index

PowerShell in read-only mode:

```powershell
Get-Date -Format o

Get-NetAdapter |
  Select-Object Name, ifIndex, Status, LinkSpeed

Get-NetIPAddress -AddressFamily IPv6 |
  Select-Object InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength,
                AddressState, PrefixOrigin, SuffixOrigin,
                PreferredLifetime, ValidLifetime

Get-NetIPInterface -AddressFamily IPv6 |
  Select-Object InterfaceAlias, InterfaceIndex, ConnectionState, NlMtuBytes
```

Note the **InterfaceIndex** of the relevant adapter. Never assume zone number `%12` on Machine A means the same thing on Machine B.

`AddressState`, `PrefixOrigin`, `SuffixOrigin`, and lifetimes help distinguish static/SLAAC/DHCPv6, DAD, and preferred addresses; exact names/values depend on Windows version.

### 7.2. Read Routes, Routers, and Neighbors

```powershell
Get-NetRoute -AddressFamily IPv6 |
  Sort-Object InterfaceIndex, DestinationPrefix |
  Select-Object DestinationPrefix, NextHop, InterfaceIndex, RouteMetric

Get-NetNeighbor -AddressFamily IPv6 |
  Select-Object InterfaceIndex, IPAddress, LinkLayerAddress, State
```

A `::/0` default route with a `fe80::...` `NextHop` and a specific `InterfaceIndex` is **normal**. With multiple default routes or VPN adapters, compare metrics and route selection for the **actual destination**, rather than concluding from the first line.

Depending on Windows version, `Find-NetRoute` shows the chosen route/source for a real destination, e.g.:

```powershell
Find-NetRoute -RemoteIPAddress 2001:db8:40::20
```

This example uses a documentation address. With VPNs, containers, proxies, or source-bound processes, a route test in PowerShell may still differ from the real application flow; verify with sockets/packets.

### 7.3. Ping Link-Local with Scope ID

Suppose the router on interface index 12 uses `fe80::1`:

```powershell
ping -6 fe80::1%12
```

On Windows, `%12` is the zone/interface index in the command context. If ping fails, check `InterfaceIndex` and the router on the link; do not guess random zones until a reply happens to appear.

For TCP/443 to a global IPv6 address:

```powershell
Test-NetConnection -ComputerName 2001:db8:40::20 -Port 443 -InformationLevel Detailed
```

`TcpTestSucceeded: True` confirms only **TCP connect** to the IP/port in the test, not TLS certificate, SNI, or HTTP routing. `False` does not reliably distinguish timeout, refused, and other failures; inspect logs/captures for the actual flow.

If `curl.exe` is available:

```powershell
curl.exe -6 --connect-timeout 4 --max-time 12 -v https://api.example.test/health
```

`-v` may print sensitive headers/cookies/tokens when authentication is used; redact before pasting into tickets. `curl.exe` TLS backend and proxy behavior depend on build/Windows version.

## 8. Neighbor Discovery and Router Advertisement: Checking on the Right Link

### 8.1. Identifying Checkpoints

When a host has a GUA but cannot reach external IPv6, inspect in order:

```text
[1] Interface UP, link-state, and correct VLAN/SSID/VPN
         |
         v
[2] Usable link-local present on interface?
         |
         v
[3] Expected RA/default route/prefix present?
         |
         v
[4] Neighbor entry present for link-local next hop?
         |
         v
[5] NS/NA succeeding and frames reaching gateway?
         |
         v
[6] Router has onward route/policy and return path?
         |
         v
[7] TCP/TLS/HTTP to actual service succeeding?
```

If step [2] fails, do not jump to conclusions from DNS AAAA. If [2]–[5] are correct but [6] lacks a return route, packets can still time out. If [7] returns HTTP `403`, link-local/RA/ND are no longer the primary suspects since TCP completed; move to the application layer.

### 8.2. Bounded ICMPv6 Capture

On an authorized Linux host/interface:

```bash
date --iso-8601=seconds
sudo tcpdump -i ens160 -nn -tttt -vv -c 80 'icmp6'
```

Key packets:

```text
Host -> ff02::2                   Router Solicitation (RS)
Router fe80::1 -> ff02::1         Router Advertisement (RA)
Host -> solicited-node multicast  Neighbor Solicitation (NS)
Router/Host -> peer               Neighbor Advertisement (NA)
Router -> sender                  Packet Too Big (if PMTU issue occurs)
```

Only some messages are multicast as shown; RA/NA may also be unicast depending on context. During DAD, NS may use source `::`. Never treat `::` as an application's source IP opening TCP to a server.

**Warning:** ICMPv6 captures can contain MAC addresses, internal prefixes, and routing information; store with appropriate permissions, bounded duration, and filters. Never disable RA Guard or ND inspection in an enterprise network solely to test without confirming policy and owner approval.

### 8.3. Missing RAs and Why DHCPv6 Cannot Replace the Gateway

A host may receive a GUA from DHCPv6 or static configuration, yet **have no IPv6 default route** if RA/router configuration is missing or blocked. In that case:

- `ip -6 addr` still shows the GUA.
- Pinging link-local to an on-link peer may succeed.
- Global GUA destinations outside the on-link prefix return `Network is unreachable` or no route, depending on OS/tool.
- Changing DNS servers or reinstalling TLS certificates will not fix a missing default route.

Check RS/RA, router lifetime, default-router state, link/VLAN, RA Guard/ACL, and network manager policy, then restore per approved design. Do not flip `accept_ra`, forwarding, or add static default routes in production without understanding the interface's host/router role.

### 8.4. DAD and Duplicate Address Errors

If `tentative` persists or `dadfailed` appears, inspect NS/NA messages for that **exact address and interface**. A host sends NS for its tentative address and discovers another node already uses it. However, DAD failure can also involve bridge/hypervisor/ND proxy/security-device misbehavior.

Preserve evidence: MAC/port/interface, VLAN, candidate IPv6, timestamp, NS/NA. Never clear neighbor caches or bulk-reassign IPv6 addresses across VMs before finding the duplicate source.

## 9. Dual-Stack: AAAA Does Not Mean IPv6 Is Being Used Successfully

### 9.1. The Same Hostname Can Have Both A and AAAA

Lab DNS example:

```text
api.example.test.  A     192.0.2.20
api.example.test.  AAAA  2001:db8:40::20
```

A dual-stack application may try IPv6, IPv4, or run **Happy Eyeballs** (a strategy coordinating/racing address families to reduce delay when one family connects poorly). Exact order, delay, and fallback behavior depend on client/library/policy. Do not infer from "DNS returned AAAA" that requests definitely travel over IPv6.

If IPv6 routing fails while IPv4 works, users may:

- See no errors because the client quickly falls back to IPv4.
- Notice increased latency before IPv4 is used.
- Time out if the application lacks proper fallback or is IPv6-bound.
- Have proxy/SDK logs showing a failed IPv6 attempt followed by a final HTTP 200 over IPv4.

**A final HTTP 200 does not prove IPv6 is healthy.** Distinguish remote IP, IP family, and individual attempt outcomes.

### 9.2. Comparing Isolated IPv4 and IPv6 Measurements

On Linux from the same host and authorized URL:

```bash
getent ahosts api.example.test

curl -4 --connect-timeout 4 --max-time 12 -sS -o /dev/null \
  -w 'family=IPv4 remote=%{remote_ip} local=%{local_ip} http=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health

curl -6 --connect-timeout 4 --max-time 12 -sS -o /dev/null \
  -w 'family=IPv6 remote=%{remote_ip} local=%{local_ip} http=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health
```

`getent ahosts` does not necessarily present all AAAA records uniformly across every NSS/OS; when inspecting raw DNS records, use an appropriate DNS tool and source resolver, e.g.:

```bash
dig api.example.test A
dig api.example.test AAAA
```

If `curl -4` succeeds and `curl -6` fails, prioritizing investigation of IPv6 path/source/route/firewall/listener/TLS **still does not prove** it is a network fault: AAAA might point to the wrong server, the service might bind IPv4-only, or the IPv6 certificate/HTTP route might differ. Inspect exit code, remote IP, connect/TLS timings, and server logs.

### 9.3. `curl` Through a Proxy Requires Different Interpretation

When an application uses an HTTP(S) proxy, client TCP may connect to the **proxy** over IPv4 while the **proxy** resolves AAAA and connects to the origin over IPv6:

```text
Client -- TCP IPv4 --> HTTP proxy -- TCP IPv6 --> Origin
         Flow A                        Flow B
```

An IPv6 error on **Flow B** may surface as HTTP `502/504` on Flow A. `curl -6` on the client may not test Flow B at all. Identify who performs the DNS lookup, chooses AAAA, and enforces IPv6 source policy; collect proxy access/upstream logs and test along the actual application path.

Do not use a passing `--noproxy '*'` test to claim the proxied application is healthy: that is **a different network path**.

## 10. Do Not Confuse Link-Local Addresses with Other Failures

| Symptom | Primary Interpretation | Next Evidence |
| --- | --- | --- |
| `ping -6 fe80::1` reports missing scope or cannot pick interface. | Missing zone/context for link-local on a multi-NIC host. | Identify actual interface; use `fe80::1%ens160` or matching zone index. |
| `fe80::1%eth0` replies, `fe80::1%wlan0` times out. | Two different zones; do not assume the same router. | Interface link state, router per link, NS/NA, Echo policy. |
| Has `fe80::...` but no GUA/ULA. | Link-local alone does not provide routed connectivity; RA/DHCPv6/static prefix may be missing. | RA/RS, IP config, prefix flags, DHCPv6 logs, routes. |
| Has GUA but `ip -6 route` lacks default; off-link destinations fail. | Routing/RA missing or misconfigured, not TLS/HTTP yet. | Router RA lifetime, default route, and network manager. |
| Default route via `fe80::1 dev ens160`. | **Normally valid**, not a wrong gateway just because it is link-local. | Neighbor entry/ND and onward routes. |
| `ip -6 neigh` shows `STALE`. | Neighbor entry exists without recent reachability confirmation. | Test controlled flow; observe transition to REACHABLE/PROBE/FAILED. |
| `dadfailed` on GUA. | Address cannot be used normally due to DAD failure. | NS/NA, MAC, duplicate check, bridge/VLAN. |
| GUA configured, Internet ping times out. | ICMP Echo may be blocked, or route/firewall/return path fails. | `route get`, TCP/HTTP tests, PCAP, and firewall. |
| `curl -4` succeeds, `curl -6` times out. | IPv6 branch AAAA/route/source/listener/policy needs inspection. | Remote AAAA, source, route, TCP handshake, TLS logs. |
| Old IPv6 allowlisted, new connections use different temporary source. | Source-address selection/privacy rotated address. | Actual packet capture/logs, privacy/lifetime, allowlist policy. |
| HTTP `403` after TLS succeeds over IPv6. | Network path to HTTP endpoint works; likely authorization/WAF. | Request ID, L7 policy; do not assume ND is blocked. |
| HTTPS to `[2001:db8:...]` reports wrong certificate. | TLS hostname verification against IP literal differs from hostname/SAN. | Keep hostname and SNI accurate; check SAN/trust. |

## 11. Packet Capture and Two-Point Correlation

### 11.1. Use Exact IPv6 and Interface Filters

On an authorized Linux client:

```bash
date --iso-8601=seconds
sudo tcpdump -i ens160 -nn -tttt -vv -c 80 \
  'icmp6 or (ip6 and tcp port 443)'
```

What to read:

- Neighbor Solicitation/Advertisement and Router Solicitation/Advertisement when resolving the next hop.
- **Actual IPv6 source and destination**, not only DNS names.
- TCP SYN/SYN-ACK/RST to the remote IPv6 GUA/ULA, or ICMPv6 Packet Too Big.
- Actual interface, VLAN/tunnel if visible, timestamps, and retransmission counts.

When troubleshooting between two hosts across routers, capture on source and destination or on intermediate routers/firewalls as permitted. If the client sends SYN and the server never sees it, examine intermediate ingress/egress and return paths; do not blame a specific ACL solely from a client capture.

### 11.2. Understanding Packet Scope on the Wire

```text
Host command: ping -6 fe80::1%ens160

On the wire:
  IPv6 source      = fe80::a1b2:...
  IPv6 destination = fe80::1
  Egress interface = ens160

There is no "%ens160" string inside the 128-bit IPv6 address.
```

If you capture on `wlan0`, a command run with `%ens160` **will not appear on `wlan0`** just because the IPv6 destination string `fe80::1` matches. Measure at the right interface; do not conclude packets were dropped when the filter or zone was wrong.

### 11.3. RA/ND and ICMPv6 Policy

Some network policies block or rate-limit RA/ND in the wrong places. Consequences:

- Failure to learn default route/prefix.
- Failure to resolve the next-hop MAC.
- DAD failures or undetected address collisions.
- Failure to receive Packet Too Big when large payloads cross smaller MTUs.

However, RA Guard or ND inspection may be **intentional security controls**. Never disable them blindly; verify trunk/access ports, authorized routers, VLANs, profiles, and policies, then coordinate with the owner to remediate within proper scope.

### 11.4. Distinguishing ND Symptoms from TCP/443 Firewalls

If a client cannot resolve neighbor `fe80::1`, TCP SYN might never even leave the link as a frame toward the router. Opening port 443 on a remote firewall will not help. If the neighbor is reachable, SYN reaches the server, and SYN-ACK is lost, investigate IPv6 routes, return ACL/security policy, and backend. If SYN/SYN-ACK completes, move to TLS/SNI/HTTP instead of dwelling on ND.

## 12. Scenario A — Pinging a Link-Local Router Without Zone

**Hypothetical context:** A Linux host has `ens160` on VLAN A and `wlan0` on WLAN B. Both routers use link-local `fe80::1`. An operator runs `ping -6 fe80::1`, the command fails to select a zone, and the operator concludes the IPv6 router is broken.

**Analysis:**

1. Check `ip -br link` and `ip -6 addr show` to confirm both interfaces are UP.
2. Check `ip -6 route show default` to see which interface `fe80::1` is associated with.
3. Test independently with `ping -6 -c 3 'fe80::1%ens160'` and `ping -6 -c 3 'fe80::1%wlan0'`.
4. Inspect `ip -6 neigh show dev ...` and NS/NA on each interface.
5. If one test fails, analyze VLAN/link/ND/ICMP policy for **that zone**; do not conflate the two routers.

**Lesson:** Identical link-local addresses on two separate links **are not a network-wide IP conflict**, and the zone ID disambiguates the destination from the sender's perspective.

## 13. Scenario B — Having a GUA But Missing an IPv6 Default Route

**Hypothetical context:** A VM has GUA `2001:db8:10:20::17/64` and link-local `fe80::abcd` on `ens160`; accessing same-prefix peers works, while `curl -6` to a server on another prefix reports no route. `ip -6 route` has no `default`.

**Evidence to inspect:**

- Are interface/link/VLAN correct?
- Is the router sending valid RAs with active router lifetime?
- Does the host receive and accept RAs per its role/configuration?
- Was a static/DHCPv6 address assigned while RA/default-router info was missing?
- Is there a specific route to the destination? Does the host have multiple routing tables/VRFs?

**Conclusion:** Having a GUA **does not prove** a default route exists. DHCPv6 can assign addresses, whereas the IPv6 default gateway is normally learned from RA. Do not alter DNS/TLS or open TCP/443 firewalls to fix a missing route. Restore RA/routing only through the owner and approved change control.

## 14. Scenario C — Dual-Stack Working via IPv4 Fallback

**Hypothetical context:** `api.example.test` has A and AAAA records. Users see HTTP 200 but 2-second slow responses in one region. The client SDK tries IPv6 to `2001:db8:40::20`, times out, then succeeds over IPv4 `192.0.2.20`.

**Analysis:**

1. An HTTP 200 response **does not prove IPv6 is healthy**.
2. Log every attempt/family, DNS A/AAAA, IPv6 route/source IP, TCP connection timings, and fallback delay.
3. On the affected source, compare `curl -4` and `curl -6` for the same hostname/path close together in time.
4. Check whether AAAA points to the right IPv6 listener, cloud security policy, and return path.
5. If IPv6 fails only on one LB node/region, test the specific remote IP/SNI; do not strip AAAA domain-wide on guesswork.

**Lesson:** Happy Eyeballs or fallback can hide IPv6 failures in final HTTP status metrics while still inflating tail latency.

## 15. Scenario D — Rotating Temporary IPv6 Source Misses Allowlist

**Hypothetical context:** A client host has one stable GUA and one temporary GUA in the same prefix. An internal service allowlists only the stable IPv6 address in policy, but the client prefers the temporary address for new connections.

**Analysis:**

- Inspect `ip -6 addr show` and flags/lifetimes; compare `ip -6 route get` against the **actual source in packet captures**.
- Identify which rule matches source IPv6, and whether a proxy/NAT or identity-based policy exists.
- Temporary address rotation over time is normal privacy behavior, not necessarily an IPv6 misconfiguration.
- Agree with the owner on a sound design: stable identity/prefix policy, managed source binding, or appropriate allowlist distribution. Do not disable privacy across all hosts or open `::/0` for a single test.

**Lesson:** "Having an allowlisted IPv6 address" does not mean the application **is using that exact address** as its source.

## 16. Scenario E — Valid Link-Local Next Hop, Neighbor Resolution Fails

**Hypothetical context:** The default route is configured as:

```text
default via fe80::1 dev ens160 metric 100
```

However, `ip -6 neigh show dev ens160` shows `fe80::1 INCOMPLETE` or `FAILED` while the client tries to transmit, and captures show NS without NA.

**Investigation direction:**

1. Check link state, VLAN/bridge/overlay, switch port, router address, and zone.
2. Verify NS leaves on the right interface/solicited-node multicast.
3. Check whether the router receives NS and emits NA, or whether ND/RA policy or a security device blocks it.
4. If the router emits NA but the client never receives it, investigate the **return direction on the link**.
5. Do not replace the default route with an arbitrary GUA just because `fe80::1` has a neighbor failure.

**Lesson:** A default route with a link-local next hop is valid; the fault lies in **neighbor reachability on that specific link**, not the nature of link-local addressing.

## 17. Quick Decision Matrix

| Evidence | Preferred Hypothesis | What NOT to Do Yet |
| --- | --- | --- |
| Only `fe80::/64`, no GUA/ULA, no default route. | Routed IPv6 not configured yet; RA/DHCPv6/static incomplete. | Disable IPv6 or change DNS servers immediately. |
| Scoped link-local ping works; off-link GUA fails. | Forward/return routing, default route, or policy needs checking. | Conclude all IPv6 is healthy. |
| Default route via `fe80::1 dev ens160`. | Usually a valid configuration. | Change gateway to global just because `fe80` appears. |
| `dadfailed` on GUA address. | DAD/duplicate/ND/bridge issue. | Force the app to bind that address. |
| Neighbor `STALE`, app works fine. | Normal cache state. | Flush the entire neighbor table reflexively. |
| Neighbor `FAILED` and only outbound NS, no NA. | Link/L2/VLAN, router reply, or ICMPv6 policy. | Open TCP firewall on a remote server. |
| `curl -4` succeeds, `curl -6` times out. | IPv6 branch DNS AAAA/route/source/ACL/listener. | Claim DNS AAAA is the cause without flow evidence. |
| Client final 200, SDK logs IPv6 connect fail then IPv4 OK. | Fallback is masking an IPv6 failure. | Stop investigating because of HTTP 200. |
| `scope global` and IPv6 starts with `fd...`. | Likely a ULA, not a public GUA. | Expect it to reach the Internet without routed translation/design. |
| IPv6 TCP/TLS succeeds, HTTP 403. | L7 authorization/WAF/policy. | Conclude a link-local/ND failure. |
| IPv6 TCP to proxy works, proxy → origin IPv6 fails. | Separate upstream flow needs its own source/route/ACL check. | Modify client firewall without inspecting the proxy. |

## 18. IPv6 and Interface Scope Investigation Report Template

The YAML sample below uses **hypothetical data** solely to illustrate recording evidence with timestamps, interfaces, and flows:

```yaml
incident_id: NET-IPV6-20261208-002
topic: "Check link-local, global address, and interface scope"
status: "investigating"
impact: "A group of VPN A clients sees slow HTTPS or timeouts over IPv6"
window:
  from: "2026-12-08T10:20:00+07:00"
  to: "2026-12-08T10:25:00+07:00"
  clock_sync: "unverified between client and router"
client:
  host: "client-vpn-07"
  interface: "ens160"
  interface_index: "record from actual host"
  ipv6_addresses:
    link_local: "fe80::a1b2:3c4d:5e6f:7a8b"
    global: "2001:db8:10:20::17"
    ula: "fd42:100:20::17"
  address_state: "preferred; read lifetimes from actual system"
  source_used_for_failed_flow: "unverified from socket/pcap"
  vpn_or_proxy: "VPN A; HTTP proxy unverified"
destination:
  fqdn: "api.example.test"
  a_record: "192.0.2.20"
  aaaa_record: "2001:db8:40::20"
  protocol: "TCP"
  port: 443
  request: "GET /health (read-only)"
ipv6_routing:
  default_route: "via fe80::1 dev ens160"
  next_hop_zone: "ens160"
  selected_source: "unverified"
  return_route: "unverified"
neighbor_discovery:
  router_link_local: "fe80::1"
  neighbor_state: "INCOMPLETE in one hypothetical check"
  ns_seen: true
  na_seen: false
  ra_seen: "unverified"
application_result:
  ipv4: "HTTP 200 in illustrative test"
  ipv6: "connect timeout in illustrative test"
  client_fallback: "unverified per attempt"
evidence:
  - "ip -6 addr show and flags/lifetimes on ens160"
  - "ip -6 route get to destination IPv6"
  - "ip -6 neigh and tcpdump ICMPv6/TCP on right interface"
observed:
  - "Link-local, GUA, and route with link-local next-hop exist"
  - "Neighbor resolution to next-hop needs verification"
hypotheses:
  - "ND response lost or router not replying on the link"
  - "Policy/route for IPv6 may differ from IPv4"
not_proven:
  - "Not yet proven a specific firewall dropped IPv6"
  - "Unknown whether IPv6 backend received TCP SYN"
  - "Not proven all clients fail identically"
next_actions:
  - "Inspect Router Advertisement and NS/NA on both host and router"
  - "Compare IPv6 route/source and forward/return firewall policy"
  - "Test request with -4/-6 from the exact affected client"
changes_made: "Did not alter routes, disable IPv6, or change firewall"
owner: "network/VPN team coordinating with endpoint and API owners"
```

In field use, record only **actual addresses/interfaces authorized for sharing** and essential details; avoid putting API tokens, cookies, sensitive internal documents, or full PCAPs into public tickets. Clearly separate *observed*, *hypothesis*, and *not proven* so a firewall guess is never presented as fact.

## 19. Practice Exercises and Guided Answers

### Exercise A — Two Routers Sharing `fe80::1`

**Prompt:** A laptop has `eth0` and `wlan0`, each connected to a network whose router uses link-local `fe80::1`. Why is `ping -6 fe80::1` insufficient? How do you distinguish the two routers?

**Answer:** Link-local has link scope. Specify zone/interface such as `fe80::1%eth0` and `fe80::1%wlan0` (or the appropriate interface index); inspect `ip -6 neigh` per device and capture on each interface. The zone suffix is not part of the IPv6 address on the wire.

### Exercise B — GUA Present, No Default Route

**Prompt:** A host has `2001:db8:10:20::17/64` and `fe80::17/64`, pings same-subnet peers fine, yet `ip -6 route` has no `default`. Why can it not reach an off-subnet GUA?

**Answer:** Having a GUA does not mean having a route. Check RA/default-router lifetime, specific routes, network manager, and VLAN/VRF; DHCPv6 assigning an address does not guarantee a default route. Do not modify DNS/TLS before checking routing.

### Exercise C — Default Gateway Is `fe80::1`

**Prompt:** The routing table shows `default via fe80::1 dev ens160`. A colleague claims the router must have a GUA as the next hop.

**Answer:** A link-local next hop on a specified interface is standard IPv6 practice. The router is identified via zone `ens160`, ND resolves its MAC, and the packet's global destination IP stays unchanged. Inspect neighbor/RA/forwarding rather than replacing the gateway without basis.

### Exercise D — `STALE` in Neighbor Cache

**Prompt:** `ip -6 neigh` shows `fe80::1 ... STALE`, yet HTTPS over IPv6 continues working.

**Answer:** `STALE` is not an error by itself. When sending traffic, the neighbor state machine re-confirms reachability and updates state. Investigate only if `FAILED/INCOMPLETE`, abnormal NS/NA, or application impact appears.

### Exercise E — `dadfailed` After Cloning a VM

**Prompt:** Two cloned VMs share the same static IPv6 configuration on one VLAN. One VM reports `dadfailed` and the service cannot bind.

**Answer:** Likely Duplicate Address Detection caught an address collision or abnormal ND/bridge behavior. Collect IPv6, MAC, NS/NA, and port/VLAN, inspect address provisioning, and change the duplicate address under change control. Do not disable DAD globally to work around it.

### Exercise F — `curl -4` OK, `curl -6` Fails

**Prompt:** For the same FQDN, `curl -4` returns 200 but `curl -6` times out. The on-call engineer plans to delete the AAAA record immediately.

**Answer:** Not enough evidence. Compare AAAA remote IP, source IPv6/route, interface/neighbor, TCP SYN/SYN-ACK, cloud firewall, IPv6 listener, and TLS. If AAAA points to a broken backend, updating DNS may be appropriate, but only with evidence and impact assessment—not blind deletion.

### Exercise G — ULA Shown as `scope global`

**Prompt:** Linux shows `fd42:100:20::17/64 scope global`. Can we conclude this is a public IPv6 address reaching the Internet?

**Answer:** No. `fd...` is a ULA in `fc00::/7`; Linux's `scope global` label simply means not `scope link`/host, not that it is a publicly routed GUA. ULAs can be routed across internal networks.

### Exercise H — Temporary Source and Firewall Allowlist

**Prompt:** A client has stable GUA `2001:db8:10:20::17`, but captures show outbound TCP SYN using temporary `2001:db8:10:20:abcd:...`. The server allows only the stable IP.

**Answer:** Source selection/privacy can prefer temporary IPv6 for new connections. Confirm the actual source, lifetimes, routes, and policies, then coordinate with the owner to adjust allowlists/identity or suitable source binding. Do not open `::/0` or disable privacy host-wide.

### Exercise I — Link-Local Ping Works, IPv6 Internet Fails

**Prompt:** `ping -6 'fe80::1%ens160'` replies, while all external GUAs fail to connect.

**Answer:** Link-local Echo proves only on-link communication at that moment. Check default route, valid/preferred GUA, source selection, router forwarding, forward/return ACLs/routes, and DNS AAAA if using hostnames. Do not infer Internet forwarding from a link-local ping.

### Exercise J — HTTP 200 Via IPv4 Fallback

**Prompt:** SDK logs record IPv6 connect timeout followed by IPv4 success, final response 200. Dashboards show only 200. Is IPv6 still worth checking?

**Answer:** Yes. Retries/fallback can mask IPv6 failures and add latency. Collect attempts per IP family, remote IP, timing, route, and IPv6 firewall; compare `curl -4` and `curl -6` on the same endpoint. Do not cite a final 200 as proof every path is healthy.

### Exercise K — Link-Local Across Different Subnets

**Prompt:** An app at Site B tries to connect to `fe80::abcd%eth0` on a server at Site A across a VPN router. Should TCP/443 be opened on the VPN ACL?

**Answer:** Link-local addresses are not forwarded by IPv6 routers across links; `%eth0` at Site B selects the local link **at Site B**, not the server's interface at Site A. Use an FQDN/GUA/ULA with proper routes and policies rather than creating a VPN rule for `fe80::/10`.

## Checklist for Inspecting IPv6 Addresses and Scope

1. Have you recorded the exact **source, destination, IPv4/IPv6, port, timestamp, interface, and network namespace** of the failing application?
2. Have you classified the address as **link-local `fe80::/10`**, **GUA**, **ULA `fc00::/7`**, loopback, or multicast?
3. Have you distinguished **Linux `scope global`** from "public Internet address"?
4. When testing link-local, did you specify the **zone/interface** or Windows interface index without copying indexes across machines?
5. Have you checked **`tentative`, `dadfailed`, `deprecated`, `temporary`, `valid_lft`, and `preferred_lft`** state on every address?
6. Have you verified the **`::/0` default route** and link-local next hop on the right interface instead of treating `fe80::` as a bad gateway?
7. Have you distinguished expected route lookup from the **actual source IPv6** seen in sockets/PCAPs?
8. When unable to reach the router, did you inspect **ND NS/NA and neighbor state** on the exact link?
9. When missing GUA/default route, did you inspect **RA/RS, prefix lifetimes, DHCPv6, and the network manager** appropriately?
10. Have you verified IPv6 ICMPv6 policy (ND, RA, Packet Too Big) without confusing it with ICMP Echo?
11. For dual-stack, did you compare **A/AAAA, `curl -4`, `curl -6`, Happy Eyeballs/fallback**, and actual remote IP?
12. If a proxy/LB/VPN is involved, did you separate **each flow**, source/destination, zone, and policy per hop?
13. If IPv6 TCP connects yet errors persist, did you pivot to **TLS/SNI, HTTP/gRPC/WAF** at the appropriate layer?
14. If changing addresses, routes, or policies is needed, do you have **owner, approval, baseline, narrow scope, rollback, and re-verification from a real client**?

## Key Takeaways

**Link-local addresses `fe80::/10` are meaningful only on a single link and require the right interface/zone when used from a multi-NIC host.** GUAs provide globally scoped addressing, while ULAs `fc00::/7` can be routed internally without being public GUAs. **An IPv6 default route via a `fe80::...` next hop is normal** when the on-link router is identified by interface and Neighbor Discovery. When troubleshooting dual-stack, do not rely solely on a configured address or a final HTTP 200: check address state, actual source IP, RA/ND, routing, A/AAAA records, and separate IPv4/IPv6 tests. Use logs and packet captures to pinpoint the failing layer before changing routing, firewalls, or addresses by guesswork.
