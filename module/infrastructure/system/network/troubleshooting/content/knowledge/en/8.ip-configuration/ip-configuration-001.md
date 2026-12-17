# Checking IP Address, Prefix, Subnet Mask, and Gateway on the Active Interface

## Lesson Objectives

In the **IP Configuration** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson trains you to inspect address configuration at the exact point where traffic actually passes. Learners must determine the **source IP, prefix/subnet mask, gateway, interface, and effective route** before moving on to checking DNS, ARP, TCP, TLS, or HTTP. The goal is to isolate faults through repeatable observations and tests rather than changing configuration by guesswork.

After this lesson, you will be able to:

- Read and verify IPv4, subnet mask, CIDR prefix, network address, and on-link network boundaries.
- Distinguish between the **configured default gateway** and the **next hop actually selected by the routing table for a specific destination**.
- Identify the exact network interface (Ethernet, Wi-Fi, VLAN, VPN, virtual interface, or namespace/container) and source IP used in a connection.
- Use commands on Linux, Windows, and macOS to gather evidence on addresses, prefixes, routes, gateways, and interface states.
- Recognize misconfigurations such as mismatched IP/prefix, missing gateway, wrong route priority, multiple default routes, unwanted DHCP leases, or VPN route preemption.
- Verify with ARP/neighbor, destination tests, and logs before concluding that the network layer is the cause of failure.

## 1. Why Having an IP Address Does Not Guarantee Good Network Connectivity

The report "the machine has an IP address but cannot reach the service" is very common. An IP address is only **one component** of network configuration. To send a packet to a destination, the operating system must also decide:

1. Which **interface / network namespace / routing table** does the packet leave from?
2. Which **source IP** is selected? Does this IP match the subnet and access policy?
3. Is the destination IP **on-link** (on a directly attached network per the route) or must it go through a **next hop/gateway**?
4. If a next hop is required, is there a path to the gateway and can link-layer address resolution (ARP on IPv4 Ethernet, Neighbor Discovery for IPv6) succeed?
5. After leaving the machine, do VLAN, ACL, NAT, VPN, firewall policies, and the return path allow packets to reach the service?

For example, a computer has both Ethernet and VPN active:

```text
                       Laptop
          +-------------------------------+
          | Ethernet: 192.0.2.10/24       |
          | Gateway: 192.0.2.1            |
          | VPN: 10.40.8.23/32            |
          | Route: 10.80.0.0/16 -> VPN    |
          | Default route -> Ethernet     |
          +-------------------------------+
                 |                 |
             Ethernet           VPN Tunnel
                 |                 |
          192.0.2.1             VPN gateway
                 |                 |
            Internet          10.80.0.0/16
```

Packets to `198.51.100.20` can go over Ethernet; packets to `10.80.5.20` can go over VPN. Simply seeing "Ethernet connected" or "VPN connected" does not tell you **which branch the failing connection is actually taking**. That is why every diagnostic case must verify the **specific destination**, rather than just taking a screenshot of a single default gateway line.

## 2. Four Concepts to Read Together

| Concept | Meaning | Example | Diagnostic Question |
|---|---|---|---|
| **IP address** | Network address assigned to an interface; an interface may have multiple addresses | `192.0.2.130` | Is the application using this source address or another one? |
| **Prefix length** | Number of leading bits belonging to the network portion in CIDR | `/26` | Which IPs fall within this configuration's on-link prefix? |
| **Subnet mask** | IPv4 representation of network bits using contiguous 1 bits | `255.255.255.192` | Does the mask match the network design? |
| **Gateway / next hop** | The next router used by a route to forward packets off the direct link | `192.0.2.129` | Which gateway and interface does the route to the exact destination select? |

There are two points that are easily confused:

- **A gateway is not a DNS server.** DNS resolves names to addresses; a gateway is an IP forwarding node. It is possible for DNS queries to succeed without reaching the intended gateway, or vice versa.
- **The default gateway is not always the next hop for every packet.** Routes to on-link networks, more specific static routes, VPN-created routes, and policy routing can take higher precedence than the default route.

### 2.1. Subnet Mask and Prefix Are Two Ways of Writing the Same IPv4 Range

An IPv4 address has 32 bits. With a `/26` prefix, the first 26 bits are the network portion; the remaining 6 bits are used for addresses within the prefix. The corresponding subnet mask is `255.255.255.192`:

```text
Example IP:        192.0.2.130/26
Last octet:        130 = 10000010 (binary)
Last mask octet:   192 = 11000000 (binary)
Bitwise AND:             10000000 = 128
Network:           192.0.2.128/26
Address range:     192.0.2.128 to 192.0.2.191
Usable hosts:      192.0.2.129 to 192.0.2.190
Broadcast:         192.0.2.191
Example gateway:   192.0.2.129 (by design, not a mandatory fixed address)
```

If the assigned gateway is `192.0.2.1` while the host has `192.0.2.130/26`, the gateway **lies outside this on-link prefix**. In a typical Ethernet configuration, such a mismatch is a sign that requires inspection. Some networks use `onlink` routes, proxy ARP, point-to-point links, or special designs that allow a gateway outside the host's subnet; you must read the actual route before concluding it is a misconfiguration.

### 2.2. Common IPv4 Prefix Conversion Table

| Prefix | Mask | Addresses in Prefix | Example Range Containing IP `192.0.2.130` |
|---|---|---:|---|
| `/23` | `255.255.254.0` | 512 | `192.0.2.0–192.0.3.255` |
| `/24` | `255.255.255.0` | 256 | `192.0.2.0–192.0.2.255` |
| `/25` | `255.255.255.128` | 128 | `192.0.2.128–192.0.2.255` |
| `/26` | `255.255.255.192` | 64 | `192.0.2.128–192.0.2.191` |
| `/27` | `255.255.255.224` | 32 | `192.0.2.128–192.0.2.159` |
| `/30` | `255.255.255.252` | 4 | `192.0.2.128–192.0.2.131` |

For a traditional Ethernet IPv4 subnet with prefixes from `/0` to `/30` in common deployments, the network address and broadcast address are not used as ordinary host addresses. However, **do not mechanically subtract 2** in every case: `/31` is used for certain point-to-point links per RFC 3021, while `/32` represents a single host address and commonly appears on loopbacks or tunnels.

Layer 3 networks may not use traditional Ethernet broadcast; always check against the actual design before identifying a configuration as an error.

## 3. An Interface Being "UP" Differs from the Interface "Used for the Destination"

A machine can simultaneously have:

- **Ethernet** connected to a physical switch, with VLANs or trunks.
- **Wi-Fi** with its own SSID and gateway.
- **VPN** in full-tunnel or split-tunnel mode.
- **Virtual interfaces** from hypervisors, bridges, Docker/Kubernetes, WireGuard, Tailscale, etc.
- **Loopback**, point-to-point links, bonded NICs, and multiple routing tables via VRF or policy.

Looking at the interface list only tells you **which paths can exist**. To choose a path for **destination X**, the operating system typically looks up routes using the **longest prefix match** rule, then uses attributes such as metric, policy, source, routing domain, and route state to decide. In complex environments, rules/VRFs/namespaces can completely change the outcome.

### 3.1. Longest Prefix Match First, Metric Second

Suppose the routing table contains:

```text
10.80.0.0/16    via 10.40.8.1    dev tun0
10.80.5.0/24    via 192.0.2.1   dev enp1s0
0.0.0.0/0       via 192.0.2.1   dev enp1s0
```

Packets to `10.80.5.20` prefer the `10.80.5.0/24` route because `/24` is more specific than `/16` and `/0`. You cannot assume "the VPN is on, so all `10.80.x.x` networks must go through the VPN."

**Metric** helps choose among matching routes in the same context when other precedence rules do not break the tie. An interface having the lowest metric does not mean it is used for **every** destination. On Windows, route preference can involve both route metric and interface metric. On Linux, policy routing and multiple tables can produce a different selection than a simple main table.

### 3.2. Distinguishing On-Link Routes from Gateway Routes

Example host `192.0.2.130/26`:

```text
To 192.0.2.140:
  Route: 192.0.2.128/26 dev enp1s0
  Link-layer next hop: 192.0.2.140 (ARP for the destination IP)

To 198.51.100.20:
  Route: default via 192.0.2.129 dev enp1s0
  Link-layer next hop: 192.0.2.129 (ARP for the gateway)
  Destination IP on the packet remains 198.51.100.20
```

This is an important point when troubleshooting ARP: if an application outside the LAN fails, do not immediately look for a neighbor entry for the Internet server's IP; usually you need to check the **neighbor entry for the gateway selected by the route**.

## 4. Standard Diagnostic Workflow Before Changing Configuration

Follow these steps in order so that each step eliminates a group of hypotheses.

1. **Identify the failing session**: source application, destination IP/hostname, TCP/UDP port, timestamp, VPN on/off state, affected users/groups.
2. **Identify where the application runs**: host OS, VM, container, namespace, pod, service network, or proxy. Results on an admin laptop may differ from those inside the failing container.
3. **Check interfaces**: is the link up, is Wi-Fi connected to the right network, and does it have valid IPv4/IPv6 addresses?
4. **Compare IP/prefix against design**: do the subnet, mask, and gateway make sense; is there a DHCP lease, stale static IP, or unexpected IPv4 link-local address?
5. **Look up the route to the exact destination IP**: record the selected **next hop, interface, and source IP**; check specific routes, VPN, metrics, and policy if needed.
6. **Check the next hop**: for IPv4 Ethernet, check ARP/neighbor for the next hop; for IPv6, check Neighbor Discovery. Verify L2/VLAN before blaming the remote network.
7. **Test the actual protocol**: DNS, TCP port, TLS, and HTTP. `ping` or `traceroute` are only supplementary measurements; they do not prove an HTTPS service is working.
8. **Compare with the other end and logs**: reference machine, firewall, VPN, load balancer, DHCP, network infrastructure, and application logs.
9. **Only modify when backed by evidence**: record before/after states, make one controlled change at a time, and run a verification test under the same conditions.

### An Example of a Sufficient Symptom Description

> On machine A using office Wi-Fi and split-tunnel VPN, calling `https://api.example.com:443` from the application container times out. The host resolves the name to `10.80.5.20`. Need to check the route to `10.80.5.20` **from the container's network namespace** and compare it with the host route, while also recording the actual source IP before changing DNS or firewall rules.

This example asks the right question: **"where does the actual application flow originate and which path does it take?"** rather than assuming the entire host has a single route.

## 5. Linux: Systematically Reading Interfaces, IPs, Prefixes, and Routes

The examples below run on Linux with the `ip` command suite (iproute2). Replace interface names and documentation IPs with the real targets you are authorized to inspect.

### 5.1. Check Link and Effective Addresses

```bash
# Overview of link states: UP, DOWN, LOWER_UP...
ip -br link

# IPv4 addresses and prefixes across all interfaces.
ip -br -4 address

# View IPv4 details for the suspected interface.
ip -4 address show dev enp1s0

# If the application uses IPv6, also inspect IPv6 and address scopes.
ip -6 address show dev enp1s0

# Read IPv4 routes in the main table.
ip -4 route show
```

Example (hypothetical):

```text
$ ip -br link
lo               UNKNOWN
enp1s0           UP
wlp2s0           DOWN
tun0             UNKNOWN

$ ip -br -4 address
lo               UNKNOWN 127.0.0.1/8
enp1s0           UP      192.0.2.130/26
tun0             UNKNOWN 10.40.8.23/32

$ ip -4 route show
default via 192.0.2.129 dev enp1s0 metric 100
192.0.2.128/26 dev enp1s0 proto kernel scope link src 192.0.2.130
10.80.0.0/16 via 10.40.8.1 dev tun0
```

Reading from top to bottom:

- `enp1s0` has `192.0.2.130/26`, which lies within `192.0.2.128/26`.
- The default route uses `192.0.2.129` via `enp1s0`.
- Destination `10.80.5.20` matches route `10.80.0.0/16`, expected to go via VPN `tun0`.
- `tun0` having `/32` can be normal for a tunnel; do not automatically flag it as a subnet mask error.
- The `UP` column does not prove the external network path works; it only reflects the interface state observed by the OS.

**Note:** An interface can have multiple IPs (secondary addresses, IPv4 + IPv6). The `src` value appearing in a route is a source hint when that route is used; to know the source address for a specific destination, use the route lookup command below.

### 5.2. Look Up Route, Source IP, and Next Hop for the Exact Destination

```bash
# To an off-subnet IP.
ip -4 route get 198.51.100.20

# To an IP expected to use the VPN.
ip -4 route get 10.80.5.20

# To a host in the on-link subnet.
ip -4 route get 192.0.2.140
```

Example output (hypothetical):

```text
$ ip -4 route get 198.51.100.20
198.51.100.20 via 192.0.2.129 dev enp1s0 src 192.0.2.130

$ ip -4 route get 10.80.5.20
10.80.5.20 via 10.40.8.1 dev tun0 src 10.40.8.23

$ ip -4 route get 192.0.2.140
192.0.2.140 dev enp1s0 src 192.0.2.130
```

In the output lines:

- **`via`** is the next hop if the route requires a gateway.
- **`dev`** is the interface selected by the kernel.
- **`src`** is the source address the kernel expects to use for that lookup context.
- If there is no `via` and the route is on-link, the host typically needs to resolve the MAC address for the **destination directly** when sending over Ethernet.

`ip route get` queries the OS's routing decision at the time of inspection; **it does not confirm that packets have left the interface or reached the destination host**. Policy routing, marks, VRFs, source routing, container namespaces, and application settings can alter the actual result. When multiple conditions apply, repeat the lookup in the appropriate context.

### 5.3. When Multiple Routing Tables, Multiple Sources, or a VPN Are Present

```bash
# View IPv4 routing policy rules.
ip -4 rule show

# View routes from all readable tables.
ip -4 route show table all

# Look up a route with a specific source address if comparison is needed.
ip -4 route get 10.80.5.20 from 192.0.2.130

# View neighbors on the Ethernet interface or for the next hop.
ip -4 neigh show dev enp1s0
```

An `ip route get ... from ...` lookup may fail or choose a different path if that source is unsuitable; that is data for investigation. For an application running in a **network namespace**, run `ip` inside the application's namespace (with appropriate permissions) instead of only reading the host's routing table. Similarly, in a VM or Kubernetes pod, the source IP seen by the application may differ from the IP after NAT on the host/node.

If you need to determine whether the configuration came from DHCP or static setup, inspect the active network manager (NetworkManager, systemd-networkd, DHCP client, or cloud management system) and the corresponding leases/logs. The `dynamic` flag on an address or `proto dhcp` on a route are useful indicators, but insufficient to deduce the entire provisioning process.

### 5.4. IPv6 and Default Routes Using Link-Local Addresses

```bash
ip -6 address show dev enp1s0
ip -6 route show
ip -6 route get 2001:db8:20::10
ip -6 neigh show dev enp1s0
```

An IPv6 example might look like:

```text
2001:db8:10:1::42/64 dev enp1s0
default via fe80::1 dev enp1s0
```

A **link-local** IPv6 gateway `fe80::1` is normal; it must be bound to the correct interface/zone because link-local addresses are not unique across links. IPv6 typically uses a `/64` prefix on LANs; it uses **Neighbor Discovery (ICMPv6)**, not ARP. If an application prefers AAAA/IPv6, checking only IPv4 may miss the exact branch causing the failure.

## 6. Windows: Checking Adapters, Prefixes, and Selected Routes

Windows can simultaneously connect via Ethernet, Wi-Fi, VPN, Hyper-V, and virtual adapters. Use PowerShell to read both **InterfaceAlias** and **InterfaceIndex**, because the same destination hostname might be routed through different interfaces depending on the routing table.

### 6.1. Gathering IP Configuration

```powershell
# List adapters and status, including virtual adapters.
Get-NetAdapter

# Summary of IP, gateway, and DNS per interface.
Get-NetIPConfiguration

# IPv4 addresses, prefix length, origin, and address state.
Get-NetIPAddress -AddressFamily IPv4 |
  Format-Table InterfaceAlias, InterfaceIndex, IPAddress, PrefixLength, PrefixOrigin, AddressState -AutoSize

# View full configuration using the traditional tool.
ipconfig /all
```

Example (hypothetical):

```text
InterfaceAlias : Ethernet
IPv4Address    : 192.0.2.130
PrefixLength   : 26
DefaultGateway : 192.0.2.129

InterfaceAlias : VPN
IPv4Address    : 10.40.8.23
PrefixLength   : 32
```

An address appearing on an adapter **does not mean** every connection will use that adapter. You must look up the route to the destination IP.

### 6.2. Reading the Routing Table, Metrics, and Source IP

```powershell
# All IPv4 routes.
Get-NetRoute -AddressFamily IPv4 |
  Format-Table InterfaceAlias, DestinationPrefix, NextHop, RouteMetric -AutoSize

# IPv4 default routes; there may be multiple rows.
Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0'

# Interface metric for each IP interface.
Get-NetIPInterface -AddressFamily IPv4 |
  Format-Table InterfaceAlias, InterfaceIndex, ConnectionState, InterfaceMetric -AutoSize

# Display routes using the traditional tool.
route print -4

# Supported Windows versions provide this cmdlet to find the best route to a destination.
Find-NetRoute -RemoteIPAddress 198.51.100.20
```

When two interfaces have default routes, **do not simply pick the first line** of the printed table. Compare prefix, route metric, interface metric, and interface state; `Find-NetRoute` helps observe the selected route/source in the corresponding context. Even so, VPN/proxy settings and an application binding a specific source address can still influence the actual path.

### 6.3. Checking Subsequent Layers After Determining the Route

```powershell
# Check IPv4 neighbors on interfaces.
Get-NetNeighbor -AddressFamily IPv4

# Test a TCP port on an authorized destination.
Test-NetConnection -ComputerName 198.51.100.20 -Port 443 -InformationLevel Detailed

# View hops responding to path probes; missing hops do not automatically prove a broken hop.
tracert -d 198.51.100.20
```

`Test-NetConnection` returns TCP connection information; it **does not** verify TLS certificates or HTTP status codes. If the route is right and TCP times out, check the firewall, next hop, return path, and server side rather than arbitrarily changing the subnet mask.

## 7. macOS: Active Interfaces and Destination-Based Gateways

macOS typically uses interfaces like `en0`, `en1`, and `utunX`; VPN interfaces may be created and destroyed per session. Using Terminal:

```bash
# List hardware ports mapped to interface names.
networksetup -listallhardwareports

# View interface addresses and status.
ifconfig en0

# View the IPv4 routing table.
netstat -rn -f inet

# Route selected for the exact IPv4 destination.
route -n get 198.51.100.20

# ARP table to cross-check the IPv4 next hop when using Ethernet/Wi-Fi.
arp -an
```

`route -n get` output typically shows the corresponding gateway and interface; field names and formatting depend on the macOS version. Also check service order and VPN if routes change after connecting. `ifconfig` shows the IP/netmask on an interface, but **does not prove applications will send from that interface**.

## 8. Which IP Addresses or Prefixes Are Abnormal?

### 8.1. Missing Expected IPv4 Address

If an interface is connected but lacks an IPv4 address in the organization's assigned subnet, the DHCP lease may have failed, the client may be on the wrong VLAN/SSID, the DHCP relay may be failing, or the static configuration may be wrong.

A machine receiving an IPv4 address in `169.254.0.0/16` (IPv4 link-local) may be self-assigning an address when it fails to get a suitable DHCP address, though link-local addresses also have legitimate uses. Inspect the lease, DHCP Discover/Offer/Request/Ack (if available), network profile, and path to the DHCP server instead of concluding the router is broken.

For IPv6, a link-local address `fe80::/10` is normally present whenever the interface is up. Having only link-local without a global/ULA address or appropriate route may be insufficient to reach other networks.

### 8.2. Prefix Wider or Narrower Than Designed

Suppose VLAN A is designed for `192.0.2.128/26`, gateway `192.0.2.129`. A machine has IP `192.0.2.130`:

- With **`/26` matching the design**, only `192.0.2.128–191` is on-link under this prefix.
- If an administrator enters **`/24`**, the machine treats the entire `192.0.2.0–255` range as on-link. It may ARP directly for `192.0.2.20`, which is actually in another network, instead of sending via the router as designed. Connectivity to certain IPs will fail even though the gateway is working.
- If **`/27`** is entered, `192.0.2.130` is still within `192.0.2.128–159`, but the host may send traffic for `192.0.2.170` through the gateway instead of directly. Some environments accept such forwarding, while others cause failures or asymmetric routing.

A prefix error can break only **a subset of destinations**, so "the network works sometimes and fails other times" does not rule out a subnet mask mistake.

### 8.3. Mismatched or Unselected Gateway

Signs that require investigation:

- The assigned gateway address differs from the VLAN design.
- The machine uses a default route over an unwanted virtual adapter or Wi-Fi.
- Multiple default routes exist with metrics/policies causing packets to choose different paths.
- The gateway exists, but **lacks neighbor/ARP reachability** on the right interface.
- The gateway replies to ARP, yet off-LAN connectivity still fails due to downstream routes, NAT, ACLs, or the return path.

Do not change the gateway solely because **pinging the gateway fails**. Routers may block or rate-limit ICMP Echo; combine ARP/neighbor checks, destination tracing, TCP port checks, and logs.

### 8.4. Duplicate Addresses, Overlapping Subnets, and Wrong Source IP

One IP used by two machines can cause unstable ARP, random connection drops, or duplicate address warnings. However, MAC changes can also relate to HA/VRRP or VM migration. Cross-check DHCP/IPAM, ARP, the switch MAC table, and HA logs before concluding an IP conflict.

A machine with two interfaces in overlapping subnets may select a different route or source than expected. If the server-side firewall only allows one source range, a **wrong source IP** is enough for TCP to be blocked even when packets have an outbound route.

## 9. Practical Scenarios: From Symptom to Evidence

### Scenario A — IP Exists, Cannot Reach Gateway

**Symptom:** A Linux machine has `192.0.2.130` and configured gateway `192.0.2.1`; off-LAN connections time out.

**Checks:**

```bash
ip -br -4 address
ip -4 route
ip -4 route get 198.51.100.20
ip -4 neigh show
```

Suppose the output shows `192.0.2.130/26`, default `via 192.0.2.1`, and the gateway neighbor cannot be resolved.

**Analysis:** Under the `/26` prefix, `192.0.2.1` does not belong to `192.0.2.128/26`. This indicates a potentially conflicting configuration; compare against VLAN design, DHCP lease, static/`onlink` routes, and proxy ARP. Without a special mechanism, the gateway configuration is likely wrong or the prefix needs verification.

**Do not conclude:** "The gateway is dead" solely from receiving no ICMP or ARP at a single measurement point.

**Useful control check:** What IP/prefix/gateway does a working machine on the same VLAN have? Which VLAN is the failing machine's switch port assigned to? If two machines on the same VLAN have different configurations, the likelihood of a per-machine provisioning/configuration error increases.

### Scenario B — Device Reaches the Internet, One Internal Range Fails

**Symptom:** Internet IPs are reachable normally; reaching `10.80.5.20` fails after enabling the VPN.

**Hypothetical observation:**

```text
10.80.0.0/16  via 10.40.8.1 dev tun0
10.80.5.0/24  via 192.0.2.129 dev enp1s0
default       via 192.0.2.129 dev enp1s0
```

**Analysis:** The `10.80.5.0/24` route is more specific than `10.80.0.0/16`, so packets to `10.80.5.20` can take Ethernet. The issue lies in **route selection**—no need to suspect DNS or the server yet. Cross-check the VPN split-tunnel design, routes pushed by software/IT, policy routing, and changes after VPN connection. Re-measure from the actual application/namespace, not only from the host.

**Do not do on your own:** Delete routes or change metrics immediately on a production system. First confirm the intended route and record current routes so they can be restored.

### Scenario C — Two Default Gateways and Changing Source IP

**Symptom:** A Windows laptop is connected to both Ethernet and Wi-Fi. An internal API only permits IPs from the Ethernet range, yet connections sometimes succeed and sometimes time out.

**Investigation approach:**

```powershell
Get-NetIPConfiguration
Get-NetIPInterface -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0'
Find-NetRoute -RemoteIPAddress 198.51.100.20
```

Record **InterfaceAlias, InterfaceMetric, RouteMetric, NextHop, and selected source IP**, and compare when one adapter temporarily does not participate in the path within an authorized test scope. If the route/source varies with connection state, coordinate with network design to fix path-selection policy or address assignment; do not blame the application alone.

The machine might also go through a proxy or NAT so the server sees a **different** source address from the host's local address. When server policy depends on source IP, check firewall/NAT logs or server-side information.

### Scenario D — App in Container Fails, Host curl Succeeds

**Symptom:** `curl` from the Linux host to `api.example.com` succeeds; the same command inside a container times out.

**What to collect:**

1. IP/prefix, default gateway, and route to the destination IP **inside the container**.
2. IP/prefix, bridge/network, routes, and NAT/policy **on the host or node**.
3. DNS resolver and the IP actually resolved in both environments.
4. TCP tests to the IP/port in both environments, timestamps, and egress/firewall logs if needed.

**Analysis:** Containers usually have different network namespaces and routes; the container gateway may be a bridge or overlay. Host reachability **does not prove** the container's network is correct. A container may lack a default route, be blocked by policy, or use a different source IP/NAT even while the host works. Do not apply host network settings directly to the container without understanding the network model.

### Scenario E — IPv4 Works, IPv6 Fails

**Symptom:** Browsers are occasionally slow when accessing a hostname with both A and AAAA records; `curl -4` succeeds while `curl -6` fails from the same machine.

**Investigation:**

```bash
ip -6 address
ip -6 route
ip -6 route get 2001:db8:20::10
ip -6 neigh show
```

Compare the default IPv6 route, source address, Neighbor Discovery, ICMPv6 policy, and path to destination. IPv4 and IPv6 can use separate paths or devices. If IPv6 lacks a valid default route or only has link-local, investigate IPv6/Router Advertisement/DHCPv6 configuration per design rather than changing DNS system-wide.

## 10. Verification Toolkit After Knowing Address and Route

Address/prefix/gateway are the **starting point**, not the final result of Network Troubleshooting. After confirming the right route, move to measuring subsequent layers:

| Layer / Question | Linux | Windows | How to Read |
|---|---|---|---|
| Does the interface have the expected IP? | `ip -br addr` | `Get-NetIPConfiguration` | Compare IP/prefix against design |
| What is the next hop for the destination? | `ip route get <IP>` | `Find-NetRoute -RemoteIPAddress <IP>` | Look at `via`, interface, and source; this is the expected route |
| Is the next hop's neighbor resolved? | `ip neigh` | `Get-NetNeighbor` | `FAILED` or `INCOMPLETE` requires investigating ARP/NDP and L2 |
| Which IP does DNS return? | `dig <hostname>` | `Resolve-DnsName <hostname>` | Correct DNS does not guarantee IP connectivity |
| Does TCP connect to the service port? | `nc -vz -w 3 <IP> 443` or `curl -v` | `Test-NetConnection <IP> -Port 443` | Timeout and refused differ; do not conclude TLS/HTTP yet |
| How do TLS and HTTP respond? | `curl -v https://<host>/` | `curl.exe -v https://<host>/` | Check certificate errors, handshake, and HTTP status |
| Are packets on the wire at the probe point? | `tcpdump` / Wireshark / tshark | Wireshark or appropriate capture | Look for ARP, SYN/SYN-ACK, ICMP, return packets; probe points have limits |

A single test does not prove the entire path. `ping` to a gateway may time out because ICMP is blocked, while TCP still succeeds. `traceroute` or `tracert` may show hops not answering probes; that is not automatically where the failure occurs. If connecting to the IP succeeds while the hostname fails, move to investigating DNS; if TCP succeeds while HTTPS fails, inspect TLS/HTTP and application logs.

### 10.1. Capturing Packets When Suspecting ARP or Gateway Issues

On Linux with capture privileges:

```bash
# Run on the interface actually selected by the route.
# Capture briefly and combine with neighbor observation.
sudo tcpdump -ni enp1s0 -e 'arp'
```

If the connection uses IPv6, ARP will not appear: observe ICMPv6 Neighbor Solicitation/Advertisement on the appropriate interface. Seeing repeated ARP Requests without receiving a Reply at the client provides evidence that **the client has not observed a response at that point**; check the gateway/switch/VLAN or the other end before blaming a specific device for dropping packets.

Captures may contain internal addresses, identifying data, or packet payloads; capture only authorized traffic and share within an appropriate scope. Store logs/PCAPs in controlled locations.

## 11. Common Mistakes That Mislead Diagnosis

- **Checking only the IP address and ignoring the prefix:** A machine with `192.0.2.130/26` behaves significantly differently from one with the same IP and `/24`; which destinations are treated as on-link also changes.
- **Checking the default gateway without looking up the route to the destination:** Static routes, VPN, policy routing, and metrics can alter the chosen path.
- **Using host results to draw conclusions about a container:** Network namespaces, bridges, NAT, VRFs, and application routes can differ.
- **Confusing local source IP with the IP seen by the server:** NAT, reverse proxies, and egress gateways can rewrite the address; verify against logs at the receiving point.
- **Equating interface UP with Internet reachability:** An active link does not mean ARP, routing, DNS, TCP, and the application are all healthy.
- **Treating every off-prefix gateway as an error:** Point-to-point designs, on-link routes, or proxy ARP may be valid; rely on design documentation and effective routes.
- **Deleting routes, changing masks, or restarting networking before recording evidence:** This destroys the failure state and can cause additional disruption. Record configuration, blast radius, and repeatable tests before making changes.
- **Ignoring IPv6:** A hostname with an AAAA record can cause applications to prefer an IPv6 path even when the operator only inspects the IPv4 routing table.

## 12. IP Configuration Incident Record Template

A concise record must separate **observed facts** from **hypotheses**. Hypothetical example:

```text
Symptom          : Cannot call HTTPS to 10.80.5.20:443 after enabling VPN
Timeframe        : 2026-12-08 09:30–09:35 ICT (UTC+07:00), illustrative example
Test source      : Linux machine A, application running on host (not container)
IP/interface     : enp1s0 192.0.2.130/26; tun0 10.40.8.23/32
Declared gateway : Ethernet 192.0.2.129; VPN next hop 10.40.8.1
Route to target  : 10.80.5.20 via 192.0.2.129, dev enp1s0
Expected src IP  : 192.0.2.130 (from ip route get)
Control check    : Non-VPN Internet IPs remain reachable
Extra evidence   : TCP 443 times out via currently selected path; timestamp/logs recorded
Hypothesis       : A more specific route is steering the VPN target onto Ethernet
Not yet verified : Actual failure at firewall, server, or return path beyond next hop
Next steps       : Compare against split-tunnel design and route/VPN logs;
                   compare output from a machine with working connectivity
Post-change      : Re-check route, test TCP/TLS/HTTP multiple times from same source
```

`192.0.2.0/24`, `198.51.100.0/24`, and `2001:db8::/32` in this lesson are used as documentation addresses; `10.80.5.20` here is also a hypothetical example. When recording a real incident, use **actual target addresses**, specify the timezone, describe where commands were run, and avoid including tokens or sensitive credentials in general reports.

## 13. Self-Check Exercises

### Exercise 1 — Network Calculation and Gateway Identification

Machine A is assigned `10.20.8.77/27`. The design specifies gateway `10.20.8.65`.

1. What is the subnet mask in decimal notation?
2. What are the network address, broadcast address, and typical usable host range?
3. Is `10.20.8.100` in the same on-link prefix as Machine A?
4. Is gateway `10.20.8.65` suitable in a typical IPv4 Ethernet network?

**Answer with explanation:** `/27` is `255.255.255.224`, block size 32 in the last octet. `10.20.8.77` belongs to `10.20.8.64/27`, broadcast `10.20.8.95`, typical hosts `10.20.8.65–10.20.8.94`. IP `10.20.8.100` lies outside this prefix. Gateway `10.20.8.65` lies within the host range; it is valid at the subnet level, though you must still verify that the device actually uses that IP and the route selects it.

### Exercise 2 — Why Does a Destination Take the Wrong Interface?

Routes on a machine with two interfaces:

```text
10.10.0.0/16 via 10.40.8.1 dev tun0 metric 50
10.10.4.0/24 via 192.0.2.129 dev enp1s0 metric 100
default via 192.0.2.129 dev enp1s0 metric 100
```

Which route does destination `10.10.4.18` use? Why does the route with metric 100 still win?

**Answer:** Unless special policy/VRF rules intervene, route `10.10.4.0/24` is more specific than `10.10.0.0/16`, so packets go out `enp1s0` via `192.0.2.129`. Metric comparison does not override the longest prefix match rule.

### Exercise 3 — Missing Default Route

A machine has `192.0.2.130/26` and on-link route `192.0.2.128/26`, but **no default route** and no specific route to `198.51.100.20`.

- Can the machine communicate with `192.0.2.140`?
- Can the machine send to `198.51.100.20` according to the stated routing table?
- Which command should be run to confirm before configuring a gateway?

**Answer:** An on-link IP path to `192.0.2.140` can exist, though ARP/L2 and destination host state must still be verified. There is no matching route to `198.51.100.20`, so the machine lacks an IP path to send according to the given routing table. Use `ip -4 route get 198.51.100.20` or `Find-NetRoute` accordingly and verify against the gateway assignment design.

### Exercise 4 — Comparing Host and Container

The Linux host calls HTTPS successfully; a container on the same machine times out. Name **at least five pieces of information** to collect from the exact place where the application runs before modifying the firewall.

**Hint:** Container IP/prefix; default gateway/route to destination IP; actual source IP and NAT path; interface/namespace/bridge; DNS resolver/resolved address; TCP 443 result, timestamp, and firewall/egress logs.

### Exercise 5 — Two Different Address Families

A machine has a valid IPv4 address and IPv4 `ping` to the gateway succeeds; connecting to a hostname with both A and AAAA records remains intermittent. State measurements that distinguish an IPv6 issue from a DNS or server issue.

**Hint:** Check `dig A`/`dig AAAA`, IPv6 route/source, link-local default gateway, and Neighbor Discovery; compare `curl -4` with `curl -6` to the same hostname, recording port, timestamp, and HTTP/TLS outcome. Ensure both tests actually hit the expected addresses/paths before concluding.

---

**Remember:** Effective IP diagnostics must always answer simultaneously: **"What are the interface's address and prefix? Which next hop and interface does the route select for the exact destination? Which source IP will be used? Do packet and service measurements confirm that path?"** When these four questions are answered with data, you can isolate IP/gateway misconfigurations without losing traces through guesswork network changes.
