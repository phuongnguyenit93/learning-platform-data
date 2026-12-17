# Distinguishing Loopback, Link-Local, Private, and Public Addresses in Tests

"Pinging `127.0.0.1` succeeds, yet another machine cannot call the API," "the machine receives `169.254.x.x`," "the server has a `10.x.x.x` IP and cannot be reached from home," or "the machine has Internet access but cannot connect to a public service port" are very different symptoms. The exact same network testing tool produces misleading results if you do not understand the **scope of use** of the IP address under test.

This lesson belongs to the **IP Configuration** chapter of the `NETWORK_TROUBLESHOOTING` module. We will classify IPv4/IPv6 addresses by scope, choose tests matching the **source process, network interface, route, and destination address**, and then use DNS, routing tables, TCP, TLS, HTTP, and logs to verify each hop. The goal is to **isolate faults through observation**, not change configurations by guesswork.

## 1. Learning Objectives

After this lesson, you will be able to:

- Recognize loopback, link-local, private IPv4 (RFC 1918), IPv6 Unique Local Address (ULA), and globally routable public addresses.
- Understand why pinging an IP applies only to the tested **destination, protocol, and scope**, and does not automatically prove another service works.
- Determine when to inspect the interface, subnet, ARP/Neighbor Discovery, gateway, route, NAT, firewall, or backend.
- Run safe read-only commands on Linux and Windows, accurately recording source/destination IPs, DNS-selected addresses, and the process's network namespace.
- Distinguish issues like "service only binds loopback," "DHCP failure producing IPv4 link-local," "missing route to private network," and "blocked path to public IP."

## 2. Quick Identification of Address Groups

| Group | IPv4 | IPv6 | Scope of Use / Key Properties |
| --- | --- | --- | --- |
| **Loopback** | `127.0.0.0/8`, commonly `127.0.0.1` | `::1/128` | Communication **inside the same network stack/namespace**; never goes onto the wire |
| **Link-local** | `169.254.0.0/16` (IPv4LL/APIPA) | `fe80::/10` | Communication on **a single link**; normal routers do not forward across links |
| **Private / internal** | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | ULA `fc00::/7`, commonly seen in practice as `fdxx:...` | Used in internal administrative networks, sites, VPNs; routable **across internal subnets** if routes exist |
| **Public / global** | E.g., `8.8.8.8` (real Internet address) | E.g., `2606:4700:4700::1111` (real Internet address) | Routable on the Internet according to actual policy; **does not mean every port is reachable** |

Here, "private" refers to RFC 1918 blocks for IPv4; IPv6 typically uses the **ULA** concept rather than a direct copy of IPv4 NAT. "Public" addresses must also be interpreted carefully: an IP outside private ranges is **not necessarily** allocated for Internet routing, and a valid global IP **does not guarantee** a path or firewall permits reaching the service.

### Easily Confused Ranges Outside the Four Groups Above

| Range | Meaning | Why It Matters in Diagnostics |
| --- | --- | --- |
| `100.64.0.0/10` | **Shared Address Space**, commonly used for CGNAT | Neither RFC 1918 nor ordinary public Internet IP; may appear on a customer router's WAN |
| `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` | IPv4 reserved for documentation (TEST-NET) | For illustration only; **never** use as targets for real Internet connectivity tests |
| `2001:db8::/32` | IPv6 reserved for documentation | Sample addresses in diagrams/labs, not usable Internet destinations |
| `0.0.0.0`, `::` | Unspecified address | Common in **listeners binding all addresses**, not a remote host's target IP |
| `224.0.0.0/4`, `ff00::/8` | Multicast | Sending/receiving mechanics differ from unicast; do not classify as a normal server IP |
| `255.255.255.255` | IPv4 limited broadcast | Not meaningful as a server IP for remote TCP connections |

**Classification examples:**

- `127.12.3.4` is still **loopback** because it lies in `127.0.0.0/8`, even though learners often only remember `127.0.0.1`.
- `172.20.5.10` is **private IPv4**; `172.32.5.10` **does not belong to private block `172.16.0.0/12`**. Do not assume every address starting with `172.` is private.
- `169.254.50.9` is **IPv4 link-local**, not a private address like `192.168.x.x`.
- `fe80::abcd` is **IPv6 link-local**; `fd12:3456:789a::5` is **IPv6 ULA**; `::1` is **IPv6 loopback**.
- `203.0.113.25` looks like a public IPv4 address but belongs to a **documentation range**; never use a timeout testing this address to diagnose the Internet.

## 3. Address Scope Determines Which Segment You Are Testing

The logical diagram below illustrates the four scopes from an application. TEST-NET addresses are for documentation only:

~~~mermaid
flowchart LR
    P["Process on Machine A"] --> L["Loopback<br/>127.0.0.1 / ::1<br/>same network namespace"]
    P --> N["Current NIC / link"]
    N --> LL["Link-local<br/>169.254/16 or fe80::/10<br/>same link"]
    N --> G["Gateway / VPN / router"]
    G --> PRI["Other private networks<br/>10/8, 172.16/12, 192.168/16, ULA"]
    G --> PUB["Internet / global IP<br/>if route and policy exist"]
~~~

Crucially, **IP scope differs from configuration correctness**:

1. **Loopback** tests processes and protocols in the same network namespace. Packets do not prove Wi-Fi, Ethernet, gateway, or DNS from another machine work.
2. **Link-local** tests communication with a device **on the same link**. Do not expect a gateway to reach link-local on a remote network; IPv6 requires knowing the exact interface/scope.
3. **Private/ULA** may traverse **multiple internal hops**, such as VPNs or routers between VLANs. Both being private does not mean same subnet; routing and return paths are needed.
4. **Public/global** may traverse gateway, NAT, ISP, VPN, firewalls, and load balancers. Having a route is not enough; TCP, TLS, and HTTP have their own failure points.

A test is only meaningful when you specify **where it ran from, to which IP, which protocol/port, and when**, along with the process's network context. `ping 127.0.0.1` succeeding cannot conclude "Internet is good"; `ping 8.8.8.8` failing cannot conclude "HTTP is broken" if ICMP is blocked.

## 4. Read Actual IPs and Routes Before Testing

### 4.1. Linux: Source, Mask/Prefix, Selected Address

~~~bash
# List IPv4 and IPv6 addresses across interfaces
ip -br address
ip -4 address show
ip -6 address show

# Default route and specific routes
ip -4 route show
ip -6 route show

# Route and source IP the kernel expects to select for destination
ip route get 10.20.0.15
ip route get 8.8.8.8

# If real global IPv6 exists in the environment, check IPv6 route separately
ip -6 route get 2606:4700:4700::1111
~~~

Illustrative example:

~~~text
$ ip -4 address show dev eth0
inet 192.168.40.25/24 brd 192.168.40.255 scope global eth0

$ ip route get 10.20.0.15
10.20.0.15 via 192.168.40.1 dev eth0 src 192.168.40.25
~~~

`scope global` in **Linux output** means the address is not host- or link-scoped in the kernel's scope classification; it **does not** prove `192.168.40.25` is a public IP. This is an easy pitfall: **scope in OS tools** and **RFC 1918 address blocks** are two different concepts.

`ip route get` predicts route selection on the host/namespace where the command runs; it does not guarantee packets reach the destination or that a return route exists. With policy routing, multiple routing tables, VPNs, socket source binding, or containers, results can vary by context. Measure inside the **exact namespace or container** of the failing process whenever possible.

### 4.2. Windows: IPs, Interfaces, and Paths

~~~powershell
# Addresses, prefixes, and states
Get-NetIPAddress |
    Select-Object InterfaceAlias, AddressFamily, IPAddress, PrefixLength, AddressState |
    Format-Table -AutoSize

# Detailed configuration, DHCP, gateway, and DNS
ipconfig /all

# IPv4/IPv6 routing tables
route print

# Check route selection to the same destination IP
Test-NetConnection -ComputerName 10.20.0.15 -DiagnoseRouting -InformationLevel Detailed
~~~

Routing diagnostics can output `SelectedSourceAddress`, `OutgoingInterfaceIndex`, and `SelectedNetRoute`. It is **not a TCP test**. To test a port, run separately:

~~~powershell
Test-NetConnection -ComputerName 10.20.0.15 -Port 443 -InformationLevel Detailed
~~~

`-Port` and `-DiagnoseRouting` are two distinct modes and cannot be combined in the same command. When diagnosing by hostname, record the `RemoteAddress` the TCP test actually chose because DNS may return multiple IPs (A/AAAA).

## 5. Loopback: Verifies Same-Host Services, Not External Network Paths

IPv4 loopback is `127.0.0.0/8`; IPv6 loopback is `::1/128`. The OS delivers loopback traffic inside the local network stack without sending Ethernet frames out the NIC. In container environments, each **network namespace** normally has its own loopback: `127.0.0.1` inside a container reaches processes only within that same namespace, not automatically the host or another container.

Suppose a server runs on Linux on HTTP port 8080. Read-only commands:

~~~bash
# Check which IP and port listeners are bound to
ss -lntp

# Test from the same namespace running the service
curl -v --connect-timeout 3 http://127.0.0.1:8080/health

# If the service supports IPv6 loopback:
curl -g -v --connect-timeout 3 'http://[::1]:8080/health'
~~~

On Windows:

~~~powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
Test-NetConnection -ComputerName 127.0.0.1 -Port 8080
~~~

Interpreting bind output:

| Listener | Common Meaning | Impact on Clients from Other Machines |
| --- | --- | --- |
| `127.0.0.1:8080` | Accepts TCP only on IPv4 loopback in that namespace | Other machines cannot connect to this machine's loopback IP |
| `[::1]:8080` | Accepts TCP only on IPv6 loopback | Does not expose listener to external network |
| `0.0.0.0:8080` | Binds all eligible local IPv4 addresses | **Can** receive via NIC IP, still subject to firewall/route/policy |
| `[::]:8080` | Binds unspecified IPv6 | Listens on eligible IPv6 interfaces; IPv4-mapped support depends on OS and socket options |
| `192.168.40.25:8080` | Binds one specific NIC IPv4 address | Only accepts connections targeting that matching address/interface, subject to network path |

**Isolation example:** `curl 127.0.0.1:8080` on the server returns HTTP 200, while calling `192.168.40.25:8080` from a laptop is refused. If `ss` shows the server only listens on `127.0.0.1:8080`, you have strong evidence the listener is not bound to the NIC IP. Only after confirming remote access is an actual deployment requirement should you propose adjusting the bind address and access controls. Do not infer a DNS or router fault from localhost succeeding.

**Reverse caveat:** localhost failing can mean the app isn't running, isn't listening on that port, wrong protocol, or local firewall; it does not itself prove a broken NIC or physical network.

## 6. Link-Local: Only Test Within the Exact Link

### 6.1. IPv4 Link-Local: `169.254.0.0/16` and DHCP Scenarios

On many systems, when DHCP fails to provide IPv4 configuration, the OS may self-select a `169.254.x.x` address using IPv4 Link-Local (often called APIPA on Windows). This provides link-scoped communication, not a substitute address for routing to the Internet. Not every device with `169.254.` indicates a DHCP error: some device/management networks intentionally use IPv4 link-local.

Example: a laptop expected to get `192.168.40.25/24` instead has `169.254.73.24/16`:

~~~powershell
ipconfig /all
Get-NetIPAddress -AddressFamily IPv4 |
    Select-Object InterfaceAlias, IPAddress, PrefixLength, PrefixOrigin, AddressState
Get-NetIPConfiguration
~~~

Diagnostic sequence:

1. Confirm which adapter holds `169.254.73.24`, whether it is UP/Connected, whether DHCP is enabled, and what configuration is expected for this network.
2. If the network **is designed for DHCP**, check DHCP client status, lease expiration time, switchport/VLAN, DHCP relay/server, and DHCP Discover/Offer/Request/Ack packets.
3. Observe ARP with devices on the same link; check for duplicate IP/ARP conflict and the peer's subnet. Two machines on `169.254/16` can communicate when on the same link and permitted by policy.
4. To reach outside networks, verify the machine receives a **suitable IP and default gateway** or another route. Never "fix" it by adding an arbitrary static route over `169.254.x.x`.

On Linux, check:

~~~bash
ip -4 address show
ip -4 route show
ip neigh show

# Observe ARP/DHCP on the right interface, e.g. eth0 (requires capture privileges)
sudo tcpdump -ni eth0 'arp or (udp port 67 or udp port 68)'
~~~

IPv4 link-local addresses are for communication **within a link**, and routers normally do not forward traffic sourced from or destined to this range onto other links. If the machine holds another IP simultaneously, do not assume every connection uses the link-local address; check `ip route get` and the actual source IP.

### 6.2. IPv6 Link-Local: `fe80::/10` and Interface/Scope ID

An IPv6 link-local address normally exists on any IPv6-enabled interface, **even without global IPv6 or DHCPv6**. It supports mechanisms like Neighbor Discovery and communicating with routers/peers on the same link. Seeing `fe80::...` **does not mean** the machine has received a global IPv6 address or has IPv6 Internet access.

Because the same link-local address can appear on different links, specify the **zone/interface** when targeting it:

~~~bash
# Linux: view IPv6 addresses per interface
ip -6 address show

# Example peer on the same Ethernet link; replace eth0 and IP with real values
ping -6 -I eth0 fe80::abcd
~~~

On Windows, the zone ID is the interface index:

~~~powershell
Get-NetIPInterface -AddressFamily IPv6 |
    Select-Object ifIndex, InterfaceAlias, ConnectionState

# 12 is only illustrative for the interface index on this machine
ping -6 fe80::abcd%12
~~~

Do not treat `fe80::abcd` as a destination IP reachable "from everywhere": a router on another link **does not route** link-local addresses across networks. In HTTPS URLs using IPv6 literals, bracket syntax and zone escaping have special rules; for real services prefer hostnames/DNS and tools supporting interface scopes properly.

**Analysis example:** a machine has `fe80::...` on both Wi-Fi and Ethernet. Pinging a link-local peer succeeds over Ethernet but fails over Wi-Fi. This only proves the peer is present on the tested Ethernet link; there is no basis to conclude global IPv6 on the machine is broken.

## 7. Private Addresses and ULA: Check Internal Routes, Do Not Equate with "Same LAN"

Private IPv4 per RFC 1918 comprises:

~~~text
10.0.0.0/8        10.0.0.0       - 10.255.255.255
172.16.0.0/12     172.16.0.0     - 172.31.255.255
192.168.0.0/16    192.168.0.0    - 192.168.255.255
~~~

For example, source `192.168.40.25/24` needs to call backend `10.20.0.15:443`. Both IPs are private, yet **in different subnets**; packets must traverse a next hop such as a corporate router or VPN tunnel. Check both **outbound route**, **return route**, and firewall policies; being private addresses does not create automatic connectivity.

~~~bash
# From source Linux machine
ip -4 address show
ip route get 10.20.0.15

# TCP to destination on exact port, in an authorized test environment
curl -v --connect-timeout 5 https://10.20.0.15/

# If the service has a hostname, use the real hostname to test TLS/SNI properly
curl -v --connect-timeout 5 https://api.internal.example.test/
~~~

Using `curl` against an IP literal is useful only for certain TCP/TLS checks; **service certificates are usually issued to hostnames**, so name mismatch errors can occur. Do not disable TLS verification to "fix" the error. `.test` here is an illustrative domain; replace it with a valid lab endpoint.

When testing specifically whether DNS returns the wrong IP while preserving the hostname for TLS and HTTP, `curl` supports:

~~~bash
# Only use a verified authorized target IP; this is illustrative syntax
curl -v --resolve api.internal.example.test:443:10.20.0.15 \
  https://api.internal.example.test/
~~~

`--resolve` forces `curl` to use the IP for that exact `hostname:port` pair during the test while keeping the hostname for SNI/Host and certificate checks. When a VPN/proxy alters connectivity, verify the actual proxy configuration: `curl`'s path may differ from the application's; commands to a proxy host do not directly measure the path to the target.

### How Does ULA in IPv6 Differ?

ULA `fc00::/7` provides IPv6 addresses intended for local site/organization use, typically generating prefixes under `fd00::/8`. Illustrative example: `fd12:3456:789a:1::25` on machine A and `fd12:3456:789a:2::15` on service B:

- Even though both are ULA, they can belong to **two different `/64` IPv6 subnets**, still requiring an IPv6 router between them.
- ULA is not routed like global addresses on the public Internet; within an organization, ULA connectivity can traverse routers or VPNs if routes exist.
- One interface can simultaneously hold **IPv6 link-local, ULA, and global unicast**. Do not pick a test solely because an `fe80::` address is present.
- IPv6 normally operates **without NAT**; firewalls and routing policies still control access.

~~~bash
ip -6 address show
ip -6 route show

# Example only when ULA and appropriate routes exist in the lab network
ip -6 route get fd12:3456:789a:2::15
~~~

## 8. Public Addresses: Being Routable Does Not Mean Ports Are Open

For public IPv4, clients typically choose a default route through a gateway; if the client uses RFC 1918 addresses, edge devices may apply NAT/PAT to rewrite source IP/port before going to the Internet. Conversely, a server with a direct public IP can still have traffic blocked by a **host firewall, cloud security group, ACL, routing, or an app bound to loopback**.

~~~mermaid
flowchart LR
    C["Client<br/>192.168.40.25:53000"] --> R["Gateway/NAT<br/>maps source IP:port"]
    R --> I["Internet<br/>multiple routes/hops"]
    I --> S["Public target:443<br/>Firewall, TCP, TLS, HTTP"]
    S --> I
    I --> R
    R --> C
~~~

There is no guarantee packets to a global IP will be accepted. Reachability also depends on whether the destination listens on the port, whether DNS picks the right endpoint, ISP/firewall policies, NAT mappings, and the return path.

Safe measurements should use **hostnames/addresses of services you manage or are authorized to test**, instead of scanning random IPs:

~~~bash
# Using a real service hostname, observe DNS, TCP, TLS, HTTP, and chosen IP
curl -4 -v --connect-timeout 5 https://service.example.com/

# If the service has AAAA and the network supports IPv6, test IPv6 separately
curl -6 -v --connect-timeout 5 https://service.example.com/

# Observe IPv4 route to a known IP (e.g., common public DNS IP)
ip route get 8.8.8.8
~~~

`curl -4` and `curl -6` help detect IPv4/IPv6 differences, though if a forward proxy is used, route/source results must be interpreted from where the proxy connects. `ip route get 8.8.8.8` shows **local route selection**, not proof that you can ping or open TCP to every service on that IP.

If you need to know the **external** IP observed when passing through NAT, cross-reference **server logs or monitoring systems under your control** with the client's local source IP and the gateway's NAT/conntrack table. A "what is my IP" website reflects only the egress IP for connections to **that website** at that moment; VPNs, proxies, or split-tunneling can make it differ from the path to the target service.

### CGNAT: A Common Trap for Wrong Conclusions

If a router's WAN receives `100.64.x.x`, that is **Shared Address Space**, commonly used in CGNAT deployments. You can access the Internet **outbound**, but you do not have a direct public IPv4 address on the router. Accepting **inbound** IPv4 connections typically requires an ISP-supported mechanism (public IP, assigned mapping, relay/VPN, or an architecture-appropriate alternative).

Do not confuse `100.64/10` with RFC 1918, and do not use "web browsing works" as proof that port-forwarding from the Internet to your LAN works. Check the actual WAN IP, ISP-tier NAT, and test from **an external Internet source**.

## 9. Using the Right Protocol and Right Context

### 9.1. IP Reachability, TCP, TLS, and HTTP Answer Different Questions

| Test | Maximum Proven When Successful | Not Yet Proven |
| --- | --- | --- |
| `ping 127.0.0.1` | ICMP loopback on the current stack | External NIC/routes, service TCP |
| `ping 169.254.x.x` on same link | ICMP to link-local peer replied | Gateway, DNS, connectivity to other links |
| `ping 10.20.0.15` | ICMP to private IP replied over selected path | TCP/443 open, TLS/HTTP working |
| `ip route get <IP>` / `-DiagnoseRouting` | Which route/interface/source IP the stack plans to pick | That packets actually arrive or have a return route |
| `Test-NetConnection -Port 443` | TCP handshake to IP/port in the test succeeded | Certificate, HTTP status, business logic |
| `curl -v https://<hostname>/` | Shows `curl`'s DNS, TCP, TLS, and HTTP exchange | Another app process uses same route, proxy, auth, or timeout |
| Server/proxy logs with request ID | That endpoint/logging layer saw a request matching the ID | Every hop or every other backend is healthy |

**Ping failing does not mean HTTPS fails**, because ICMP may be blocked; conversely, ping succeeding does not prove a TCP port is open. A TCP test to an IP does not verify the domain name in the certificate; a hostname is required when investigating TLS/SNI.

### 9.2. Containers, VMs, VPNs, and DNS Can Change the Actual Target

Situations that frequently cause false conclusions:

- Running `curl 127.0.0.1` **on the host** and claiming a service **inside a container** works: the container may use a different namespace and its own loopback listener.
- Using `localhost` instead of `127.0.0.1`: `localhost` can resolve to `::1` and `127.0.0.1`; results depend on whether the app supports IPv6 or IPv4.
- Running commands from an admin laptop instead of the failing pod/client: source IP, routes, DNS, proxy, and firewall policies may differ.
- Checking DNS A and IPv4 routes while the application actually chooses an AAAA/IPv6 record.
- Seeing a private IP on the NIC and concluding there is no Internet: NAT/VPN may provide outbound access.
- Seeing a global IP on the NIC and concluding external clients can connect: you must verify listeners, firewalls, return paths, and TCP/TLS/HTTP.

To measure HTTP by hostname on Linux:

~~~bash
# Check DNS addresses returned by the system (if the app uses the system resolver)
getent ahosts service.example.com

# View full details of curl's actual connection, including remote IP
curl -sS -v -o /dev/null \
  -w 'remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s http=%{http_code} total=%{time_total}s\n' \
  https://service.example.com/
~~~

`curl`'s timings are cumulative from the start of the test; connection reuse, proxies, and HTTP behaviors can alter interpretation. `http_code=000` means `curl` did not receive an HTTP response code from the server, not an HTTP status code 000.

## 10. Four Evidence-Based Diagnostic Scenarios

### A. Service Listens Only on Loopback

**Symptom:** the server calls `http://127.0.0.1:8080/health` successfully; a laptop cannot call `192.168.40.25:8080`.

**Evidence:** `ss -lntp` shows `127.0.0.1:8080`, with no listener on the LAN IP or wildcard IPv4. **Permitted conclusion:** loopback-only binding limit identified; verify requirements for exposing the service remotely, bind configuration, and firewall, then re-test from the laptop. Do not conclude the router is broken simply because localhost works.

### B. Laptop Only Has IPv4 Link-Local After Switching VLANs

**Symptom:** previously the machine got `192.168.40.25/24` and a gateway; after switching switchports it receives `169.254.73.24/16` and cannot reach internal APIs.

**Evidence:** `ipconfig /all` shows the expected adapter uses DHCP without an active lease; a DHCP capture on the laptop shows repeated Discover with no Offer returning. **Hypothesis:** the path to the DHCP server/relay, VLAN, or DHCP service has an issue. **Discriminating test:** check switch VLAN/trunk, DHCP relay/server logs, and captures on both ends. There is no evidence yet that DNS or the backend API is broken.

### C. Private Address Requires Routing Over VPN

**Symptom:** machine A `192.168.40.25` cannot reach backend `10.20.0.15:443`, while pinging the Wi-Fi gateway succeeds.

**Evidence:** with VPN off, `ip route get 10.20.0.15` picks the default gateway to the public network; after connecting VPN, an internal route and different source IP appear. **Interim conclusion:** the path to the backend depends on the route/VPN; check ACLs, SYN/SYN-ACK, and the return route to identify where packets are lost. Pinging the gateway does not prove connectivity to `10.20.0.15`.

### D. Outbound Internet Works, Inbound Access to Home Server Fails

**Symptom:** a LAN server uses `192.168.1.20`, router WAN shows `100.85.10.20`, users browse the web fine, yet external partners cannot connect to the public endpoint.

**Evidence:** router WAN IP lies in `100.64.0.0/10`; this indicates **likely CGNAT**, requiring verification with the ISP and comparison against the source address seen by Internet services. **Interim conclusion:** merely opening a port on the LAN router may not suffice because carrier-grade NAT sits upstream; confirm the NAT topology and select an appropriate inbound connectivity design rather than assuming the server firewall is at fault.

## 11. Investigation Workflow and Incident Report

~~~mermaid
flowchart TD
    A["Connection error to an IP / URL"] --> B["Record source, destination, port, timestamp, namespace"]
    B --> C{"Which IP category?"}
    C -->|"Loopback"| D["Check listener and same namespace"]
    C -->|"Link-local"| E["Check exact interface, same link, ARP/ND"]
    C -->|"Private / ULA"| F["Check prefix, internal routes, VPN, and return path"]
    C -->|"Global"| G["Check route, NAT, firewall, and endpoint"]
    C -->|"Other special address"| H["Classify exact range before testing"]
    D --> I["Choose meaningful TCP/TLS/HTTP tests"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["Correlate packets / logs at the failure boundary"]
    J --> K["Evidence-based conclusion and next test proposal"]
~~~

### Quick Note Template

~~~text
Time / timezone:
Source host or container, namespace, and interface:
URL, hostname, actual selected IP, port, and protocol:
IP group (loopback/link-local/private-ULA/global/special):
Source IP, prefix/subnet, route, gateway/VPN/proxy:
DNS A/AAAA results, resolver name if known:
ARP/ND, ICMP, TCP, TLS, HTTP results (list each test explicitly):
Captures/logs from source and intermediate points, request ID:
Last segment proven working:
First segment without evidence of success:
Hypotheses, discriminating tests, results:
Proposed remediation and verification criteria:
~~~

Recording by **address type** avoids two common mistakes: running a test that cannot possibly reach the target (such as pinging `fe80::` across a router without specifying an interface), or using too narrow a test to make claims about the whole system (such as pinging loopback and declaring the API accessible from the Internet).

## 12. Self-Check Exercises

**Question 1.** Which group does `127.5.6.7` belong to? If pinging it on the server succeeds, does it prove the Ethernet cable works?

*Answer:* Belongs to loopback `127.0.0.0/8`. No; loopback traffic does not traverse the physical NIC.

**Question 2.** Do `172.31.255.10` and `172.32.0.10` both belong to RFC 1918?

*Answer:* `172.31.255.10` belongs to `172.16.0.0/12`; `172.32.0.10` does not belong to that block. Check other special-purpose ranges before calling the second address public.

**Question 3.** Two machines use `169.254.10.3` and `169.254.10.4`. To test direct communication, what must be verified before adding a default gateway?

*Answer:* That they are on the same valid link/interface, and ARP and policies permit communication. IPv4LL is normally not routed across routers; adding a gateway is not the standard fix.

**Question 4.** A Windows machine has `fe80::abcd` on two adapters. Why does pinging an IPv6 link-local address usually require `%ifIndex`?

*Answer:* Link-local scope is valid only within each link, so the zone/interface specifies the path to the peer.

**Question 5.** IPs `10.1.1.10` and `10.2.2.20` are both private. Are they automatically on the same LAN and able to communicate?

*Answer:* No. Prefix/subnet, routes between networks, ACLs/VPN, and return routes decide. A single RFC 1918 range can span many subnets and sites.

**Question 6.** Router WAN displays `100.72.10.5`, clients browse the web, outsiders cannot reach a port-forward. What should be checked?

*Answer:* `100.72.10.5` is in `100.64.0.0/10` (shared/CGNAT), not a direct public IPv4 address. Verify ISP NAT, actual egress IP, and choose a suitable way to provide inbound connectivity.

**Question 7.** `Test-NetConnection` to IP/443 succeeds, while `curl https://hostname` reports a certificate name error. Does this prove a routing error?

*Answer:* No. TCP to the IP/port already succeeded; investigate TLS hostname/SNI, certificate, DNS endpoint, or proxy. Do not disable certificate verification as a permanent fix.

## Takeaways

- **Loopback:** tests only the network stack/processes inside the same namespace, e.g. `127.0.0.1` and `::1`.
- **Link-local:** valid only on the same link; IPv4 `169.254/16`, IPv6 `fe80::/10` (usually requiring an explicit interface for IPv6).
- **Private / ULA:** used in organizational networks and traversable via routers/VPNs when routes exist, e.g. `10/8`, `172.16/12`, `192.168/16`, `fc00::/7`.
- **Public / global:** globally routable per policy, yet still dependent on NAT, firewall, listener, TLS, and HTTP; never confuse with CGNAT or documentation ranges.

**Classify the IP first, then measure the right segment:** actual name and address → source IP/interface/prefix → ARP/ND or route → TCP → TLS → HTTP/logs. Only conclude a cause when evidence pinpoints the boundary where requests stop progressing; that is the foundation of verifiable network diagnostics.
