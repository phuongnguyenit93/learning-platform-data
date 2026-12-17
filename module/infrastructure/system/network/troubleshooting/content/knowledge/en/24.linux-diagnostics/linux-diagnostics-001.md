# Checking Addresses, Interface States, and Statistics with ip

A Linux host reports "cannot access the Internet" after a cable is replugged. The operator sees `UP` in the `ip link` output and assumes the network card is fine; a colleague sees an IPv4 address in `ip addr` and concludes DNS is broken. Neither has sufficient evidence: **the administrative UP flag does not guarantee the physical link has a carrier**, and **having an IP address does not guarantee a working outbound route, return path, or functioning next-hop device**. Conversely, an increasing `RX dropped` counter does not automatically mean packets are being lost on the Internet.

This lesson belongs to the **Linux Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to read verifiable facts from the **iproute2 `ip`** toolset: addresses, link-layer state, MTU, virtual interfaces, receive/transmit statistics, and their relationship to routing and source addresses. You will build a workflow of **observe → compare → isolate → verify with the right tool**, without rushing to change addresses, routes, or firewall rules based on guesswork.

> **Scope and safety:** The observation commands in this lesson do not require modifying configuration; some detailed read operations may require elevated privileges depending on the environment. The addresses `10.20.30.40`, `192.0.2.20`, `198.51.100.20`, and `2001:db8:100::20` are illustrative examples, where `192.0.2.0/24`, `198.51.100.0/24`, and `2001:db8::/32` are reserved for documentation. Do not copy those values as real gateway addresses. Only inspect hosts and networks you are authorized to administer; do not run `ip link set`, `ip addr add/del`, `ip route replace`, or `ip neigh flush` while gathering evidence.

## 1. Learning Objectives and the First Three Questions

After this lesson, you will be able to:

1. Find the exact interface used by an application, even when the host has Ethernet, Wi-Fi, VLANs, VPNs, containers, and multiple routes.
2. Read **IPv4/IPv6 addresses, prefixes, scopes, lifetimes, and address state flags** using `ip address`.
3. Distinguish **administrative state**, **carrier/lower-layer state**, and **operational state** using `ip link`.
4. Understand the structure of `ip -s link`, and inspect RX/TX bytes, packets, errors, dropped, and extended counters.
5. Calculate **counter deltas over a time interval**, avoiding confusing cumulative counters with current throughput or end-to-end packet loss rates.
6. Correlate address/interface facts with **actual routing, source address, and ARP/Neighbor Discovery** to explain why a connection fails.
7. Choose the next measurement step such as `ping`, `ss`, `tcpdump`, or device logs **only after knowing what `ip` has already proven**.

The first three questions are always:

- **Which interface will the host send traffic through, and which source address will it use?**
- **Is that interface merely administratively enabled, or does it actually have a link to the lower layer?**
- **How do counters change at the exact moment the incident occurs?**

~~~mermaid
flowchart TD
    A["Symptom: no connectivity / slow connection"] --> B["ip -br link\nFind interface, UP/LOWER_UP, MTU"]
    B --> C["ip -br addr / ip addr show\nRead IPv4/IPv6 and scope"]
    C --> D["ip route get / ip -6 route get\nDetermine dev and src"]
    D --> E["ip -s link at two timestamps\nCompare RX/TX/drop/error"]
    E --> F{"Where does the evidence point?"}
    F --> G["Link/driver/VLAN/neighbor"]
    F --> H["Address/route/source/policy"]
    F --> I["Transport/DNS/TLS/HTTP"]
    G --> J["Verify with captures, logs, and narrow tests"]
    H --> J
    I --> J
~~~

**Following the diagram top-down does not mean the root cause is always at a lower layer.** For example, a DNS failure can happen when link and routing are healthy; the purpose of `ip` is to **rule out or strengthen each hypothesis with evidence**.

## 2. The ip Command Suite: What to Check First, What Later?

`ip` is part of **iproute2** on most Linux systems. It interacts with network stack information in the **network namespace where the command runs**, and does not automatically peer inside other containers, VMs, routers, or VPN gateways.

| Need | Preferred Read Command | Commonly Observed Data |
| --- | --- | --- |
| Compact interface list | `ip -br link show` | Interface name, flags, operational state, MAC |
| Addresses on all interfaces | `ip -br address show` | IPv4/IPv6 with prefix and state |
| IPv4 only on one interface | `ip -4 address show dev enp1s0` | `inet`, prefix, scope, lifetime |
| IPv6 only on one interface | `ip -6 address show dev enp1s0` | `inet6`, scope, flags, lifetime |
| Link configuration and MTU | `ip link show dev enp1s0` | `UP`, `LOWER_UP`, `NO-CARRIER`, `mtu`, `state` |
| Link type details | `ip -d link show dev enp1s0` | VLAN, veth, bond, bridge/tunnel info if applicable |
| RX/TX statistics | `ip -s link show dev enp1s0` | Bytes, packets, errors, dropped, and basic counters |
| Extended statistics | `ip -s -s link show dev enp1s0` | Additional fields depending on kernel/driver |
| Kernel route chosen to dest IP | `ip route get 198.51.100.20` | `dev`, `src`, gateway, and related route info |
| Route for IPv6 | `ip -6 route get 2001:db8:100::20` | IPv6 dev, source, next hop |
| Neighbors on a link | `ip neigh show dev enp1s0` | ARP/ND and NUD state |

Examples use the interface name **`enp1s0`** purely for illustration. Your host may use `ens160`, `eth0`, `wlan0`, `br0`, `bond0`, `veth...`, `wg0`, or `tun0`; **do not guess interface names from documentation**. `ip -br` displays a brief format; when detailed evidence is needed, switch to the full output.

### Recognizing Command Structure

~~~bash
# Brief and detailed inspection options:
ip -br link show
ip -br address show
ip address show dev enp1s0
ip link show dev enp1s0
ip -s link show dev enp1s0

# -j outputs JSON for structured processing; -p makes it more readable:
ip -j -p address show dev enp1s0
ip -j -p -s link show dev enp1s0

# -o prints one address per line, useful for manual cross-checking:
ip -o address show dev enp1s0
~~~

**JSON does not make facts more accurate**; it only reduces text-parsing errors when using compatible tool versions. Field types and output completeness can vary by iproute2/kernel version, so automated scripts must validate versions and missing fields. Certain `linkinfo` structures appear only with `-d` or on matching interface types.

## 3. Start with the Actual Interface, Not DNS

A host with multiple interfaces makes it easy to measure the wrong path:

~~~text
Hypothetical example of: ip -br link show

lo         UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
enp1s0     UP             02:11:22:33:44:55 <BROADCAST,MULTICAST,UP,LOWER_UP>
enp2s0     DOWN           02:11:22:33:44:66 <NO-CARRIER,BROADCAST,MULTICAST,UP>
wg0        UNKNOWN        <POINTOPOINT,NOARP,UP,LOWER_UP>
br-app     UP             02:aa:bb:cc:dd:ee <BROADCAST,MULTICAST,UP,LOWER_UP>
~~~

This is a **condensed illustration** and does not guarantee exact column or flag ordering across all iproute2 versions. Key points to read:

- **`lo`** is loopback. `state UNKNOWN` on loopback **does not mean loopback is broken**.
- **`enp1s0`** has `UP` and `LOWER_UP`: it is administratively enabled and the lower layer reports carrier/active according to the semantics of that interface.
- **`enp2s0`** has `UP` but also `NO-CARRIER` and `state DOWN`: the NIC is enabled, but **no carrier is reported**.
- **`wg0`** is an illustrative WireGuard tunnel interface: `state UNKNOWN` can be normal; link status does not prove tunnel handshake or peer reachability.
- **`br-app`** is a bridge; `UP` on a bridge does not mean all member ports are forwarding or free of VLAN/STP blocks.

### Filtering by Interface Is Not an Application's Route

If you only inspect `enp1s0` because it has an IP, you might miss that **the route to the service goes through VPN `wg0`**. Determine the interface selected by the kernel:

~~~bash
# Replace destination address with the actual endpoint in an authorized session:
ip route get 198.51.100.20
ip -6 route get 2001:db8:100::20
~~~

A route lookup is valid only at the **time and in the namespace being queried**. Policy routing, VRF, marks, source, port, tunnels, or containers can cause a process to choose a different path than a default `ip route get`; these cases require additional parameters plus socket/packet evidence.

## 4. Reading ip address Fully: Address, Prefix, Scope, and Lifetime

Commands:

~~~bash
ip address show dev enp1s0
ip -4 address show dev enp1s0
ip -6 address show dev enp1s0
~~~

A hypothetical IPv4 example:

~~~text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP group default qlen 1000
    link/ether 02:11:22:33:44:55 brd ff:ff:ff:ff:ff:ff
    inet 10.20.30.40/24 brd 10.20.30.255 scope global dynamic enp1s0
       valid_lft 3200sec preferred_lft 3200sec
~~~

Explanation:

| Component | Accurate Meaning | Diagnostic Question |
| --- | --- | --- |
| `inet 10.20.30.40/24` | Assigned IPv4 address with a 24-bit prefix | Does it match the designed subnet/gateway? |
| `brd 10.20.30.255` | Configured IPv4 broadcast on the link | Is there an unusual prefix/broadcast configuration? |
| `scope global` | Kernel address scope; **does not mean this IP is public on the Internet** | In what scope is this address usable? |
| `dynamic` | Indicates the address is dynamically managed rather than static by that mechanism | Are there DHCP/lease/network manager change events? |
| `valid_lft 3200sec` | Remaining valid lifetime per the system | Is the address about to expire? |
| `preferred_lft 3200sec` | Duration the address remains preferred for source selection | Could source address change due to a deprecated address? |

The address `10.20.30.40` is a **private IPv4** address, yet the kernel still shows `scope global` because Linux scope **does not mean Internet-public**. An interface can hold **multiple IPv4 addresses**; do not assume an application uses the first address listed in `ip addr`.

### Prefix Does Not Mean Default Route

With `10.20.30.40/24`, the on-subnet network in the example is `10.20.30.0/24`. However, **the default gateway is not in the `inet` line**; read it using:

~~~bash
ip -4 route show
ip -4 route get 198.51.100.20
~~~

A valid IP address does not prove the gateway is right, ARP works, the firewall allows traffic, or the Internet is reachable. Likewise, **having no IPv4 on a physical interface** is not necessarily wrong: the IP may live on a **bridge, VLAN subinterface, bond, PPP/VPN**, or inside another namespace/container.

### Common Scopes

| Scope | Example | Key Point to Understand |
| --- | --- | --- |
| `host` | `127.0.0.1/8` or loopback | Local host only |
| `link` | IPv4 link-local `169.254.0.0/16`, IPv6 `fe80::/10` | Link-local scope; requires the specific interface for IPv6 link-local |
| `global` | `10.20.30.40/24` or an IPv6 GUA/ULA depending on context | Kernel scope; does not guarantee WAN routing |

On IPv4, `169.254.x.x` can appear when link-local autoconfiguration is used; **do not automatically assume DHCP failed** if the system is designed to use link-local. You need to know the network design and service state.

## 5. IPv6: Multiple Addresses on One Interface Is Normal

A Linux interface can simultaneously hold an IPv6 **link-local**, **Global Unicast Address (GUA)**, **Unique Local Address (ULA)**, and **temporary/privacy addresses**. Each address has its own scope, state, and lifetime; seeing an `inet6` entry is not enough to conclude IPv6 Internet works.

~~~bash
ip -6 address show dev enp1s0
ip -br -6 address show dev enp1s0
ip -6 route get 2001:db8:100::20
~~~

Hypothetical example:

~~~text
inet6 2001:db8:100::40/64 scope global dynamic mngtmpaddr
   valid_lft 7200sec preferred_lft 3600sec
inet6 2001:db8:100::f00d/64 scope global temporary dynamic
   valid_lft 5000sec preferred_lft 1800sec
inet6 fe80::211:22ff:fe33:4455/64 scope link
   valid_lft forever preferred_lft forever
~~~

Key meanings:

- **`scope link`** on IPv6 `fe80::/10`: link-local address, typically used for Neighbor Discovery and the default router on the same link. Reaching a specific target usually requires specifying the interface/zone.
- **`scope global`** can apply to a GUA or ULA depending on type/origin; do not treat the word "global" alone as proof of Internet routability.
- **`temporary`**: temporary address used for privacy per OS policy; not necessarily chosen by every application. Source selection also depends on routes, policy, and socket options.
- **`mngtmpaddr`**: flag managing temporary addresses on certain configurations/kernels; it does **not** indicate which address active traffic uses.
- **`valid_lft`**: after expiration, the address is no longer valid under address management.
- **`preferred_lft`**: when 0, the address can become **deprecated** and is less preferred for new connections; existing connections may continue using it per stack semantics.

### Tentative, dadfailed, deprecated

| State/Flag | Practical Meaning | Next Measurement |
| --- | --- | --- |
| `tentative` | Address is undergoing **Duplicate Address Detection (DAD)**; not ready for normal use | Check IPv6 Neighbor Solicitation, network management events, and status after a moment |
| `dadfailed` | DAD detected a duplicate/conflict or failed to complete as kernel reports | Check IPv6/ND logs, addresses, and devices on the same link |
| `deprecated` | Address is no longer preferred, though it may still be valid | Check selected source via `ip -6 route get` and socket logs |
| `temporary` | Privacy address generated per policy | Check whether services/ACLs depend on a stable IPv6 source |
| `dynamic` | Address assigned/distributed dynamically per context | Cross-check RA/SLAAC/DHCPv6 and network manager |

If `ip -6 addr` shows a GUA but `ip -6 route get` reports unreachable, investigate **routes/default router, RA, and policy routes**, not TLS errors at the destination. If a route exists but next-hop `fe80::1` does not resolve, check **Neighbor Discovery (NS/NA), VLAN/L2, and ICMPv6 policy**.

**Do not delete IPv6 just because a host "has too many addresses."** Having multiple addresses is normal IPv6 behavior; what matters is which address is selected as source, whether a matching route exists, and whether replies arrive.

## 6. ip link: How UP, LOWER_UP, NO-CARRIER, and state Differ

A typical line:

~~~text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP mode DEFAULT group default qlen 1000
    link/ether 02:11:22:33:44:55 brd ff:ff:ff:ff:ff:ff
~~~

| Output Element | How to Read | Pitfall |
| --- | --- | --- |
| **Flag `UP`** | Interface is administratively enabled (`IFF_UP`) | Does not guarantee cable, Wi-Fi association, or next hop is healthy |
| **Flag `LOWER_UP`** | Lower link layer reports active (`IFF_LOWER_UP`) | Does not guarantee DHCP, IP, gateway, VLAN, DNS, or Internet |
| **`NO-CARRIER`** | Kernel/driver reports no carrier per interface semantics | Check cable, switch port, transceiver, Wi-Fi association, or link type |
| **`state UP/DOWN/DORMANT/UNKNOWN`** | Operational state per netdevice/kernel | `UNKNOWN` is normal on some virtual/loopback interfaces |
| **`mtu 1500`** | Configured IP MTU of the interface in common contexts | Does not equal **path MTU** over VPN/PPPoE/tunnel |
| **`qdisc fq_codel`** | Queueing discipline attached to the interface | Not a packet loss metric or current throughput |
| **`qlen 1000`** | Configured TX queue length in some contexts | Not the count of currently queued packets |
| **`link/ether`** | Layer 2 address at the observation point | Not the IP source or the Internet server's MAC |
| **`BROADCAST, MULTICAST`** | Link capabilities/properties | Does not verify broadcast/multicast actually passes across all VLANs |

### Four Frequently Confused States

~~~text
Case A — Enabled and has carrier:
  <UP,LOWER_UP> state UP

Case B — Enabled but no carrier:
  <NO-CARRIER,UP> state DOWN

Case C — Administratively disabled:
  <BROADCAST,MULTICAST> state DOWN
  (no UP flag)

Case D — Virtual/loopback interface:
  <LOOPBACK,UP,LOWER_UP> state UNKNOWN
  (UNKNOWN can be normal)
~~~

Do not apply the physical Ethernet model verbatim to **VPN tunnels, loopbacks, veths, bridges, bonds, and VLAN interfaces**. For instance, a tunnel showing `LOWER_UP` does not prove the VPN peer completed a handshake, and a bond showing `state UP` does not guarantee all slaves are healthy.

### Link UP Can Still Fail to Reach the Gateway

Possible reasons:

1. The NIC has carrier, but the **switch port is on the wrong VLAN**.
2. The host has an address, but the subnet/prefix or gateway is misconfigured.
3. Link-layer neighbor **ARP/ND does not resolve**, or security policy blocks it.
4. A firewall or route/policy routing sends packets down a different path than expected.
5. The return path differs, or a stateful NAT/firewall blocks the reply.

Therefore, inspect `ip route get`, `ip neigh`, and counters at the time of the failure rather than making decisions from `state UP` alone.

### Distinguishing Link Status from Speed, Duplex, and Physical Errors

`ip link` provides netdevice state, addresses, and MTU, **not** all PHY parameters. Verifying speed/duplex/FEC or driver-specific NIC counters on real hardware usually requires **`ethtool`, kernel logs, switch port telemetry**, or hardware tools; those are **follow-up checks**, not facts `ip link` proves on its own.

`NO-CARRIER` on an Ethernet NIC suggests checking L1/L2, but before swapping cables verify the port/namespace, administrative state, and switch link. Avoid bringing down/up an interface over remote SSH without an out-of-band management path.

## 7. ip -s link: How to Read RX and TX Statistics

`ip -s link show dev enp1s0` displays **cumulative counters reported by the network stack/driver** for the inspected interface. They are typically read from Linux interface statistics structures (such as `rtnl_link_stats64`), though the detailed semantics of specific counters depend on device type and driver.

~~~bash
ip -s link show dev enp1s0
ip -s -s link show dev enp1s0
~~~

Illustrative output:

~~~text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP
    link/ether 02:11:22:33:44:55 brd ff:ff:ff:ff:ff:ff
    RX: bytes       packets  errors  dropped  missed  mcast
        1250000000  850000   3       122      0       1200
    TX: bytes       packets  errors  dropped  carrier collsns
        625000000   570000   0       4        0       0
~~~

**RX** is the receive side of the interface; **TX** is the transmit side. The numbers here are **not a 1-second measurement**, but cumulative counters over the current statistics lifetime. Do not interpret `RX bytes 1,250,000,000` as a rate of `1.25 GB/s`, or `dropped 122` as meaning the network just dropped 122 packets of the investigated request.

| Counter | General Meaning | Inference to Avoid |
| --- | --- | --- |
| **RX bytes** | Total received bytes recorded at the netdevice accounting layer | Not total bytes received by the application or current rate |
| **RX packets** | Total RX packets counted by the interface/driver | Not automatically UDP messages, HTTP requests, or WAN packets |
| **RX errors** | Receive errors reported per kernel/driver definition | Not always caused by CRC or cabling |
| **RX dropped** | Packets dropped during receive steps per device/stack semantics | Not automatically end-to-end packet loss; some drops are not physical errors |
| **RX missed** | Packets missed by the device/driver where counter is supported | Can be 0/unreported even when another bottleneck exists |
| **RX multicast** | Recorded RX multicast packets | Rising multicast is not automatically an attack |
| **TX bytes/packets** | Recorded transmitted bytes/packets | Does not prove packets reached the destination or were TCP-ACKed |
| **TX errors** | Transmit errors reported by the netdevice | Some queue/policy drops are counted elsewhere |
| **TX dropped** | Packets dropped during transmit per counter semantics | Does not pinpoint exact location or reason from the total alone |
| **TX carrier/collisions** | Counters related to carrier state/collisions on certain devices | Can be meaningless/always 0 on full-duplex or virtual interfaces |

### Does Rising RX packets Mean Traffic Came from the Internet?

No. RX can include **broadcast, multicast, ARP/ND, network management, internal LAN traffic**, or unrelated flows. On `veth`, `br0`, `tun0`, or `lo`, RX/TX follow virtual device semantics. To prove a specific service received data, you must **filter packets by 5-tuple and analyze transport**, not just watch aggregate counters.

### RX dropped vs. RX errors

- **Errors** generally cover frame/packet processing errors reported by the netdevice under technical criteria, and may include sub-counters such as CRC, frame, length, or FIFO depending on the driver.
- **Dropped** can include packets received and then dropped before reaching the stack/appropriate handlers, or device-specific behaviors; **it does not always represent physical link errors**.
- A device may report counters from the software path and **not fully reflect hardware offload** or drops occurring in a switch/router upstream of the host.

When counters increase, the next step is not necessarily swapping cables. Identify **which counter increases, on which interface, and alongside which traffic**, then combine driver-specific counters (`ethtool -S` when authorized), `ip -s -s link`, kernel logs, and targeted captures at the right hop.

## 8. Measuring Deltas Over Time: From Cumulative Counters to Evidence

A single `ip -s link` snapshot **has no "per second" unit**. You need at least two samples on the same interface across a clearly recorded interval.

~~~text
T0 = 12:00:00
  RX bytes   = 10,000,000
  RX packets = 200,000
  RX errors  = 2
  RX dropped = 100
  TX packets = 150,000

T1 = 12:00:10 (10 seconds later)
  RX bytes   = 11,250,000
  RX packets = 200,500
  RX errors  = 5
  RX dropped = 104
  TX packets = 150,450
~~~

Illustrative calculations:

\[
\Delta RX_{\text{bytes}} = 11\,250\,000-10\,000\,000=1\,250\,000\ \text{B}
\]

\[
\text{Approximate RX throughput} =
\frac{1\,250\,000\times 8}{10}
=1\,000\,000\ \text{bit/s}=1\ \text{Mb/s}
\]

\[
\Delta RX_{\text{packets}}=500,\quad
\Delta RX_{\text{errors}}=3,\quad
\Delta RX_{\text{dropped}}=4,\quad
\Delta TX_{\text{packets}}=450
\]

**Correct interpretation:** over 10 seconds, the interface recorded increases of 1,250,000 RX bytes, 500 RX packets, 3 RX errors, and 4 RX drops. There are signs worth inspecting on RX during this window; **do not state "the application lost 4/500 packets."** The denominator of received and dropped counters depends on device semantics, counters can be tallied at different points, and the sample may mix traffic from multiple services.

### Simple Read-Only Sampling

~~~bash
# Record timestamps and counters twice without resetting counters.
date -Is
ip -s link show dev enp1s0

# Wait a clearly noted interval, e.g., 10 seconds, then read again:
sleep 10
date -Is
ip -s link show dev enp1s0
~~~

`sleep` here merely creates an observation window without modifying the network. If machine-readable data is needed, use `ip -j -s link show dev enp1s0` and a parser **verified against the schema** to compute deltas; do not write scripts that sweep the entire production fleet.

### Negative or Nonsensical Deltas

If a counter at T1 is **smaller than at T0**, do not assume the device "received negative packets." The interface may have been recreated, the driver reset counters, the host rebooted, a counter wrapped (rarer with 64-bit), an interface name was reused for a new device, or a parsing/clock error occurred. Check **boot time, link event logs, ifindex, net namespace, interface name**, and counter continuity. If an interface disappeared and was recreated, simple subtraction is invalid.

### Compare Counters at the Same Hop, Do Not Arbitrarily Subtract Across Interfaces

An IPv4 packet sent from `enp1s0` may traverse `br0`, `veth0`, `wg0`, or a router; a packet may be **encapsulated**, cloned, offloaded, or counted differently at each netdevice. Therefore, do not compute `RX_packets(enp1s0) − TX_packets(wg0)` to claim "packet loss inside the VPN" without understanding the packet path and counter semantics. Use **per-flow captures** and logs to correlate.

## 9. VLAN, Bridge, Bond, veth, VPN, and Network Namespace Interfaces

`ip link` does not list only physical Ethernet cards. On hosts running Docker/Kubernetes, VMs, or VPNs, a process's network path may pass through **multiple nested netdevices**. Inspecting the wrong interface shows rising counters that are unrelated to the flow under investigation.

~~~bash
# List links and interface type details:
ip -d link show
ip -d link show dev enp1s0

# View addresses on each interface, including bridge/bond/tunnel:
ip -br address show

# Check which master an interface is attached to in the output:
ip link show

# List network namespace names managed by ip netns (if any):
ip netns list
~~~

Not every namespace or container appears in `ip netns list`: the tool only lists namespaces named/managed via iproute2 conventions; namespaces held by container runtimes may not appear there. `ip addr` itself **reads only the current namespace**. Do not conclude "the container has no IP" after inspecting only the host namespace.

### Interface Types and Indicators in ip

| Interface Type | Common Indicators | Specific Checks Needed |
| --- | --- | --- |
| **VLAN subinterface** | `enp1s0.120@enp1s0`, `vlan id 120` in `ip -d link` | Parent interface, VLAN tag, switch trunk allowed list, whether address is on the right subinterface |
| **Bridge** | `br-app`, member ports show `master br-app` | IP is usually on the bridge; check member ports, forwarding/VLAN/STP |
| **Bond/team** | `bond0`, slave interfaces show `master bond0` | Link state of each slave, active slave/mode, switch LACP/port-channel |
| **veth pair** | `veth...@ifN`, peer in another namespace | Correct netns, veth peer, bridge master, pod/container interface |
| **VPN/tunnel** | `wg0`, `tun0`, `gre1`, `vxlan...` | Routes, peer/handshake, encapsulation MTU, tunnel return path |
| **Loopback** | `lo`, `127.0.0.1`, `::1` | Host/namespace-internal communication only |
| **VRF** | `vrf-blue` or separate VRF master/route table | Whether route lookup and socket bind to the matching VRF/policy |

### VLAN Reading Example

~~~text
Abbreviated example: ip -d link show dev enp1s0.120

5: enp1s0.120@enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP>
    mtu 1500 state UP
    link/ether 02:11:22:33:44:55
    vlan protocol 802.1Q id 120
~~~

If an application uses VLAN 120, `enp1s0` statistics are parent-interface counters at one layer, while `enp1s0.120` reflects the VLAN 120 path per device semantics. The difference between the two counters does not always equal packets on other VLANs due to hardware filtering, offload, and driver accounting. Proving a VLAN mismatch requires switch/router VLAN tables, packet captures, and per-port logs at the appropriate hop.

### Bridge Reading Example

~~~text
ip -br address show
  enp1s0   UP              (no IPv4 on physical interface)
  br-app   UP              10.20.30.40/24

ip link show dev enp1s0
  ... master br-app ...
~~~

This can be a **completely valid configuration**: the IP lives on the bridge and the physical NIC is a member port. Do not add an IPv4 address onto `enp1s0` simply because it lacks `inet`. Misguided address changes can cause duplicate IPs, ARP flux, or host networking outages.

### Reading an Authorized Network Namespace

On an authorized lab machine, if a namespace named `app-ns` exists:

~~~bash
# Read-only commands in an existing namespace:
ip -n app-ns -br address show
ip -n app-ns -br link show
ip -n app-ns route get 198.51.100.20
~~~

`-n app-ns` switches the **read context** to the named namespace; it does not automatically inspect all containers. In Kubernetes or multi-tenant hosts, accessing namespaces may require specific privileges and procedures; **do not inspect other tenants' namespaces** without authorization.

## 10. Connecting Address, Link, Route, and Source Address

To understand why a connection request fails, separate four facts:

1. **Address:** Which IPs are assigned to the interface/namespace?
2. **Link:** Is that interface enabled and does the lower layer show signs of being up?
3. **Route:** Which next hop/interface will the kernel send the packet to?
4. **Source selection:** Which source IP is chosen for the packet, and does the application bind a different address?

~~~bash
# Read all addresses:
ip -br address show

# Default routes and specific routes:
ip -4 route show
ip -6 route show

# Kernel route lookup result for a destination:
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20

# Policy routing rules, if the system does not use the main table alone:
ip rule show
ip -6 rule show

# Neighbor state on the relevant interface:
ip neigh show dev enp1s0
~~~

Hypothetical route lookup example:

~~~text
198.51.100.20 via 10.20.30.1 dev enp1s0 src 10.20.30.40
    cache
~~~

Interpretation:

- **Destination `198.51.100.20`**: the address we asked the kernel how to reach.
- **`via 10.20.30.1`**: IPv4 next-hop/gateway per the selected route.
- **`dev enp1s0`**: selected egress interface.
- **`src 10.20.30.40`**: source IP proposed by the kernel for this lookup.
- **`cache`** or auxiliary fields: varies by version/display; not a guarantee that DNS or Internet works.

This **does not prove** router `10.20.30.1` is reachable, ARP succeeds, the firewall accepts the flow, or the server has a return route. A route lookup is a **local egress decision**, which must be correlated with actual packets and application errors.

### Hosts with Multiple IPv4/IPv6 Sources

If a host has multiple addresses on one interface or multiple NICs, the actual source IP may differ from expectations because:

- The destination route and source address are chosen by kernel policy.
- The application **binds a source IP/interface** before connecting.
- Policy routing, VRF, marks, cgroup/net namespaces, VPNs, or container NAT apply.
- IPv6 temporary addresses, preferred/deprecated lifetimes, and source-selection policies apply.

When authorized, you can check the route for an explicit source:

~~~bash
# Compare route when specifying a concrete source in the lookup:
ip route get 198.51.100.20 from 10.20.30.40

# Similarly for IPv6 (source address here is illustrative):
ip -6 route get 2001:db8:100::20 from 2001:db8:100::40
~~~

The result may not be meaningful if the source does not belong to the host or if complex policies apply. The `src` field in a route lookup **does not guarantee** a process actually used that source; verify via socket endpoints (e.g., `ss`) or packet capture.

### ip neigh: Link Has Carrier, but Next Hop Is Unreachable

~~~bash
ip neigh show dev enp1s0
ip -6 neigh show dev enp1s0
~~~

Example:

~~~text
10.20.30.1 dev enp1s0 lladdr 02:aa:bb:cc:dd:ee REACHABLE
10.20.30.99 dev enp1s0 INCOMPLETE
~~~

Neighbor Unreachability Detection (NUD) states can include `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `INCOMPLETE`, `FAILED`, or `PERMANENT`. **`STALE` is not automatically an error**: the entry may simply require reachability re-verification on next use. `INCOMPLETE/FAILED` accompanied by packets failing to reach the next hop suggests an ARP/ND, VLAN/L2, ACL, or gateway issue; check ARP/ICMPv6 captures and switch logs.

**Do not flush the neighbor cache** to "test" in production without approval; doing so forces other flows to re-resolve and can cause disruption.

## 11. Monitoring Interface Changes During an Incident

An `ip link` snapshot taken after an incident may show `state UP` even if the link flapped repeatedly earlier. When an incident is reproducible and you are authorized, you can observe **new events** with `ip monitor`:

~~~bash
# Watch new link/address/route events over a window up to 20 seconds:
# This is a read-only command; it does not modify links or routes.
timeout 20s ip monitor link address route
~~~

If GNU `timeout` is unavailable, run `ip monitor link address route` in a monitoring terminal and stop it manually after the agreed window. `ip monitor` typically uses netlink to receive **events from the moment monitoring starts**, **not a historical log**. Seeing no events during a 20-second window does not rule out link flaps outside that time.

Events to correlate by timestamp:

| Observed Event | Hypothesis to Check | Cross-Check |
| --- | --- | --- |
| Interface transitions `LOWER_UP → NO-CARRIER` | Carrier lost; cable/Wi-Fi/switch/driver or link type issue | Switch port logs, journal/kernel messages, physical path |
| IPv4 address lost/reassigned | DHCP/NetworkManager/systemd-networkd/config change | Lease events, service logs, route lookup after event |
| IPv6 address becomes deprecated/dadfailed | IPv6 RA/DAD/lifetime/source-selection issue | ICMPv6 NS/NA, router events, `ip -6 route get` |
| Route switches to VPN/alternate NIC | Policy route, VPN reconnect, metric changes | `ip route get` at incident time, socket/source, packet capture |
| veth/tunnel interface disappears/recreated | Container restart, VPN lifecycle, or netns move | Orchestrator/service logs, ifindex, and connection timestamps |
| RX/TX counters reset | Interface/driver lifecycle, reboot, or statistics reset | Boot time, ifindex, logs, sample clock |

Temporal correlation alone does not prove causality. For example, an interface bounce right when a service times out **suggests** checking the link, yet a container restart could also be a consequence of an app crash. Use **control-plane logs and packet events** to verify the causal chain.

## 12. From ip Statistics to the Next Diagnostic Tool

`ip` is great for **observable host configuration and counters**, but it does not directly read:

- TCP retransmission sequences, congestion window, TLS handshake, or the HTTP status of a request.
- Every switch/router/firewall drop along the Internet path.
- Detailed speed/duplex/CRC stats of every NIC if the driver omits them from generic stats.
- The actual DNS server an app uses, HTTP proxy, gRPC deadline, or handler logs.

Evidence-driven next tool choices:

| Fact from `ip` | Next Question | Potential Follow-Up Tool/Source |
| --- | --- | --- |
| `NO-CARRIER`/link flap | Cable/switch/PHY/driver or Wi-Fi association? | `ethtool`, kernel `journalctl`, switch counters, wireless telemetry |
| `UP, LOWER_UP`; has IP, but gateway `FAILED` | Do ARP/ND packets to the gateway traverse the link? | `tcpdump` ARP/ICMPv6, switch VLAN/port logs |
| Right link/IP, but `route get` picks unexpected path | Which policy route, VPN/VRF/source decides? | `ip rule`, routing tables/VRF, application socket metadata |
| RX errors rising | Are receive errors in PHY/driver, queue, or offload? | `ethtool -S`, switch physical error counters, kernel logs |
| RX dropped rising | Do drops align in time/traffic with app errors? | Driver/queue counters, interface capture, kernel drops, app metrics |
| Link stats healthy, but DNS lookup times out | Are DNS queries/responses actually sent/received? | `resolvectl`/resolver logs, `dig`, DNS pcap |
| Link/counters healthy, TCP slow | SYN/SYN-ACK, retransmits, recv window? | `ss -ti`, `tcpdump`/Wireshark, server/network logs |
| TCP/TLS establish fine, API slow | How long do server/proxy/backend take to process? | TLS/HTTP traces, app/proxy logs, request ID |

**Do not infer from "zero error counters" that the end-to-end path is healthy.** A host can transmit packets out a NIC (`TX packets` rises) while the gateway drops them, the route is skewed, a remote firewall blocks them, or the server never responds. Conversely, RX drops on a NIC can coexist with a healthy service; observe **at the exact time and for the exact flow**.

## 13. Eight Diagnostic Scenarios Using the ip Command

### Case A — Interface Has UP Flag, but Cable/Switch Port Lacks Carrier

**Hypothetical symptom:** After moving a server to a new switch, SSH access over `enp2s0` drops while processes keep running. The on-call engineer sees `UP` and says the NIC has no fault.

~~~text
ip link show dev enp2s0:
    <NO-CARRIER,BROADCAST,MULTICAST,UP> mtu 1500 state DOWN

ip -4 address show dev enp2s0:
    inet 10.20.40.20/24 scope global enp2s0
~~~

**Correct reading:** `UP` is only the administrative state; `NO-CARRIER` and `state DOWN` show that the lower layer **reports no carrier** at the time of reading. Retaining the IP address is normal and does not indicate a working physical link.

**Next step:** Identify the physical NIC/corresponding switch port, inspect cable/transceiver, switch port state, kernel logs, and driver/PHY as authorized. Do not change DNS, delete the IP, or bounce the interface over SSH if it is the sole management path.

**What is not yet proven:** That the cable is faulty; `NO-CARRIER` could relate to a disabled switch port, virtual interface, driver, or adjacent device.

### Case B — Link Is Active and IPv4 Address Exists, but Gateway Fails ARP

**Symptom:** Application connections to another subnet time out. `ip -br link` shows `enp1s0 UP`, and `ip -4 addr` has `10.20.30.40/24`.

~~~text
ip -4 route get 198.51.100.20:
    198.51.100.20 via 10.20.30.1 dev enp1s0 src 10.20.30.40

ip neigh show dev enp1s0:
    10.20.30.1 dev enp1s0 FAILED
~~~

**Assessment:** Link-level carrier is reported healthy, but the IPv4 next hop **failed reachability resolution** in the neighbor cache. Check ARP requests/replies, VLAN tags/bridges, gateway IP, switch port ACLs, and gateway health. An old cache entry may also show `FAILED` right after a route change; check actual ARP packets and timestamps.

**What not to do:** Add a static ARP entry or change the default route just to "try," without knowing which VLAN/gateway is correct. Such changes impact all traffic.

### Case C — DHCP Renewal Causes Address or Route to Disappear for Seconds

**Symptom:** Every few hours, TCP services experience a brief `No route to host` window and then recover. A post-incident snapshot shows `UP, LOWER_UP` and a valid IP.

**Useful measurement:** Run `ip monitor link address route` during the failure window, capturing address deleted/added events and default route changes. Correlate timestamps with NetworkManager/systemd-networkd/DHCP lease logs and socket errors.

**Assessment:** Investigate **address/route lifecycle** rather than blaming a loose cable from a single client timeout. If `ip monitor` records no link flap but shows the address disappearing and reappearing, the facts match an IP management event. However, the event alone does not prove the DHCP server is at fault; inspect renewal logs and network behavior.

### Case D — Multi-NIC Host Selects a Source IP Unexpected by Firewall

**Symptom:** From the same host, an internal API succeeds when binding source `10.20.30.40` but fails when the app lets source selection happen automatically. The host has `enp1s0` and `wg0`.

~~~text
ip -br addr show:
    enp1s0   UP       10.20.30.40/24
    wg0      UNKNOWN  10.60.0.20/32

ip route get 198.51.100.20:
    198.51.100.20 dev wg0 src 10.60.0.20
~~~

**Assessment:** The route lookup suggests traffic goes over VPN and uses source `10.60.0.20`, differing from what the on-call engineer assumed from `enp1s0`. Check policy routing, VPN requirements, source-based firewall allowlists, proxies, and actual sockets. With stateful firewalls on the return path, the return route must match as well.

**Do not conclude:** That `wg0 state UNKNOWN` is a fault. Tunnels normally report `UNKNOWN`; verify peer/session/routing using VPN tools and authorized captures.

### Case E — Host Lacks IPv4 on Physical NIC Because IP Lives on Bridge

**Symptom:** After enabling a VM environment, a custom health check hardcoded to check `enp1s0` reports "IP missing." Yet applications on the host still reach the network.

~~~text
ip -br address show:
    enp1s0    UP
    br-app    UP       10.20.30.40/24

ip link show dev enp1s0:
    ... master br-app ...
~~~

**Assessment:** This can be a **valid bridge architecture**, not a lost IP. Read route lookups, master relationships, bridge VLAN/port state, and the application's actual namespace. Fix the health check to inspect the **logical egress interface** rather than requiring every physical NIC to carry an IP.

**Risk of careless edits:** Assigning the same IPv4 onto `enp1s0` can cause duplicate addresses and unpredictable ARP behavior.

### Case F — RX dropped Increases, Only One App Reports Slowness

**Symptom:** Over 60 seconds, `RX dropped` increases by 200 and `RX packets` by 300,000; `RX errors` does not rise. One API reports occasional timeouts.

**Assessment:** The interface shows an RX drop indicator worth investigating, **but this does not prove 200 API packets were lost**. The counter may reflect other traffic, or drops in software/driver steps. Compare deltas during API errors vs. baseline, interface/queue counters, NIC load, CPU softirq, and TCP retransmissions for **that exact flow**.

**Stronger evidence:** A capture near the sender showing packets sent, a corresponding receiver capture missing them, and intermediate hop counters/drop logs matching the flow and time. Do not call `200 / 300,000` the true application packet loss rate.

### Case G — TX errors and Carrier Counters Rise Alongside Link Flaps

**Symptom:** The application suffers tens-of-seconds outages; `ip -s link` shows TX errors and carrier-related counters rising around that time; `ip monitor` records `NO-CARRIER` then `LOWER_UP`.

**Assessment:** Evidence supports prioritizing **NIC/driver/physical link/switch port**. Inspect `ip -s -s link`, driver counters, and switch errors to separate TX queue failures, carrier transitions, optics/cabling, and negotiation. Fields like `carrier/collsns` may not be informative on full-duplex or virtual interfaces; do not read `0` as absolute proof of a healthy PHY.

**Verified remediation:** After addressing hardware per procedure, re-observe link event frequency, TX error deltas, and transport error rates. Do not rush to raise TCP timeouts before checking the link.

### Case H — IPv6 Has a GUA, but Address Is Unusable or Deprecated

**Symptom:** Hostname returns AAAA and A; IPv4 connects quickly while IPv6 fails or unexpectedly changes source IP. `ip -6 address` shows an IPv6 GUA as `tentative`, `dadfailed`, or `preferred_lft 0sec`.

**Assessment:** Read each address's exact status; a GUA **still in DAD** or **no longer preferred** should not be treated as fully ready IPv6. Check `ip -6 route get` and the chosen source address, Neighbor Discovery, RA, and network manager logs. Another GUA may still work, so **do not conclude all IPv6 is broken** simply because one address is deprecated.

**Next step:** Verify which source an actual IPv6 TCP SYN uses and whether SYN-ACK returns; distinguish address/route errors from server IPv6 firewalls, ICMPv6 PMTU, and TLS.

## 14. Decision Tree from ip Results to Fault Isolation

~~~mermaid
flowchart TD
    A["Network error on Linux"] --> B["ip -br link + ip -br addr"]
    B --> C{"Link administratively enabled?"}
    C -- "No" --> D["Check config intent, service/network manager\nDo not run ip link set unprompted"]
    C -- "Yes" --> E{"LOWER_UP/carrier matches link type?"}
    E -- "No" --> F["Check L1/L2/VLAN/tunnel/driver and logs"]
    E -- "Yes" --> G{"Appropriate address on right interface/namespace?"}
    G -- "No" --> H["Check DHCP/SLAAC/RA/bridge/VLAN/netns"]
    G -- "Yes" --> I["ip route get dest + src + ip neigh"]
    I --> J{"Route/source/next hop appropriate?"}
    J -- "No" --> K["Policy route, VPN, VRF, ARP/ND"]
    J -- "Yes" --> L["Take ip -s link at T0/T1"]
    L --> M{"Errors/drops/link events rise during fault?"}
    M -- "Yes" --> N["Check driver/queue/link/per-flow capture"]
    M -- "No" --> O["Check TCP/DNS/TLS/HTTP/return path"]
    D --> P["Correlate packets/logs and apply approved change"]
    F --> P
    H --> P
    K --> P
    N --> P
    O --> P
~~~

**Branches are not mutually exclusive.** A host can simultaneously have a wrong default route and RX drops; an application incident can coincide with link flaps. Use a shared timeline and **single-variable** tests to determine which mechanism actually causes the symptom.

### 10-Step Investigation Workflow

1. **Define the failure:** FQDN/IP, protocol, port, timestamp, affected hosts/apps; record the verbatim error message instead of just saying "network down."
2. **Identify context:** Host/container namespace, logical/physical interface, VLAN/bridge/bond/VPN, read permissions, and path type.
3. **Snapshot link:** `ip -br link`, `ip link show dev ...`; separate `UP`, `LOWER_UP`, `NO-CARRIER`, and `state`.
4. **Snapshot address:** `ip -br address`, `ip -4/-6 address show dev ...`; prefix/scope, valid/preferred lifetimes, tentative/deprecated.
5. **Determine route/source:** `ip route get` and `ip -6 route get` to the real destination; if needed, check `ip rule`, VRF/namespace, and source bind.
6. **Check next hop:** `ip neigh` per interface, ARP/ND, and return route if stateful.
7. **Take two counter snapshots:** `ip -s link show dev ...` at two timestamps during the symptom window; compute delta/rate, noting resets/interface recreation.
8. **Monitor events:** `ip monitor` during a reproduction window; correlate with DHCP/RA, link flaps, VPN/NetworkManager, and application logs.
9. **Supplement evidence:** When needed, capture the exact flow on client/gateway/server and inspect TCP, DNS, TLS, and HTTP; do not rely solely on aggregate counters.
10. **Report and verify:** Modify configuration only for the isolated cause, with rollback, and re-verify link/address/route/counters **under the same conditions** afterward.

## 15. Read-Only Practice: Building a Technical Snapshot

This exercise is for an **authorized lab host or system**. Root is not needed to view most link/route info; depending on distro, network namespaces or certain parameters may require privileges. Replace `enp1s0` with the real interface identified in step 1.

~~~bash
# Phase 1 — identify context and interfaces
date -Is
ip -br link show
ip -br address show

# Phase 2 — inspect a relevant interface
ip link show dev enp1s0
ip -d link show dev enp1s0
ip -4 address show dev enp1s0
ip -6 address show dev enp1s0

# Phase 3 — route, source address, and neighbor
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20
ip neigh show dev enp1s0

# Phase 4 — record stats twice to compute deltas
date -Is
ip -s link show dev enp1s0
sleep 10
date -Is
ip -s link show dev enp1s0
~~~

Running `route get` with documentation addresses shows the **host's routing decision for those addresses**, not that the endpoint actually exists. If the host lacks a route to the example range, substitute an **authorized destination** relevant to the incident rather than adding a new route for the documentation range.

### Recording Results Without Mixing In Assumptions

| Observed Fact | Accurate Description | Insufficient Inference |
| --- | --- | --- |
| `<UP,LOWER_UP> state UP` | Kernel reports interface enabled and lower layer up at snapshot time | "Internet is fine" |
| `inet 10.20.30.40/24` | Host has an IPv4 address with a /24 prefix | "DHCP/gateway/DNS are all right" |
| `ip route get` has `dev enp1s0 src 10.20.30.40` | Kernel selects that egress/source for this lookup | "Real packets reached server and got replies" |
| `ip neigh ... STALE` | Neighbor cache entry is not fresh, but exists | "Gateway is definitely broken" |
| Δ RX dropped = 4 in 10 s | RX dropped counter increased by 4 during measurement window | "Application lost exactly 4 packets" |
| `state UNKNOWN` on tunnel | Kernel does not provide an Ethernet-style operstate | "VPN is broken" |

### Verifying Measurements Do Not Disturb the Incident

If the network is very busy, take periodic snapshots on key interfaces instead of hammering `ip -s` at high frequency; record **timestamps and ifindex** if possible. Never use a read-only diagnostic tool as a pretext to alter MTU, addresses, or reset drivers. For one-off incidents, post-facto outputs must explicitly note **the fault state may not be reproduced**; avoid making claims from a healthy snapshot taken after recovery.

## 16. Self-Assessment Exercises and Answers

| Scenario / Question | Answer and Reasoning |
| --- | --- |
| `ip link` shows `UP` but `NO-CARRIER`, `state DOWN` | Interface is **administratively enabled, but lower layer reports no carrier**; check link type and L1/L2 |
| `ip -br link` shows `lo UNKNOWN` | **Not automatically an error**; loopback/virtual interfaces normally have operstate `UNKNOWN` |
| `ip addr` has `10.20.30.40/24 scope global` | `global` is **Linux kernel scope**, not proof this IPv4 is Internet-public |
| IP is only on `br-app`; physical `enp1s0` has no `inet` | Can be **valid bridge design**; check `master` and route, do not add another IP |
| Has `inet 10.20.30.40/24`, no `default` route in main | Has an IP, but **may not reach external networks**; check policy routes/VPN/source |
| `ip route get` selects `dev wg0 src 10.60.0.20` | Kernel lookup selects **VPN and source 10.60.0.20**, not necessarily `enp1s0` |
| `ip neigh` returns `STALE` for gateway | `STALE` can be normal; entry can be re-verified when reused |
| `ip neigh` returns `FAILED` when outbound fails | Suspect **ARP/ND/next hop/L2**, but verify with captures/routes |
| IPv6 `fe80::... scope link` | Link-local IPv6; not an Internet-routable destination address; usually requires interface |
| IPv6 GUA has `tentative` | Address is undergoing **DAD**, should not be assumed fully ready |
| IPv6 has `preferred_lft 0sec` | Likely **deprecated**; check source selection, not necessarily invalid |
| `LOWER_UP` but DNS query times out | Link is reported active; **DNS can still fail** at resolver/route/firewall |
| `mtu 1500` on Ethernet | Interface MTU **does not equal Path MTU** over PPPoE/VPN/Internet |
| `RX bytes` = 1,000,000,000 | **Cumulative** byte counter, not 1 GB/s throughput |
| Δ RX bytes = 1,250,000 in 10 seconds | RX throughput is approximately **1 Mb/s** per that counter and interval |
| `RX errors` up 3, `RX dropped` up 4 | Two **different statistic types**; do not sum them and claim "7 HTTP packets lost" |
| `TX packets` rises while API times out | Host recorded TX packets, **does not prove server received/ACKed** |
| RX dropped = 0 during WAN packet loss | Entirely possible; drops **occurred off-host**, not necessarily in host counters |
| Counter T1 smaller than T0 | Check reset/reboot/recreate/netns/ifindex/wrap before computing delta |
| `ip monitor` sees no events for 20 seconds | Only says **no events during observation window**, does not rule out earlier events |
| `ip netns list` empty on container host | Does not prove host has no container network namespaces |
| `state UP` on bridge or bond | Does not guarantee all member ports/slaves operate properly |
| `RX multicast` rises rapidly | Not necessarily an attack or error; understand baseline traffic and multicast policy |
| `ip -d link` shows `vlan id 120` | Observing a VLAN subinterface; check parent interface, switch trunk, and routing |
| `ip route get` succeeds for a target IP | Proves only a **local route lookup result**, does not test TCP/TLS/HTTP |

### Exercise A — Classifying UP, LOWER_UP, and UNKNOWN

**Prompt:** A host has three interfaces:

~~~text
enp1s0  <UP,LOWER_UP>    state UP
enp2s0  <UP,NO-CARRIER>  state DOWN
lo      <UP,LOWER_UP>    state UNKNOWN
~~~

Identify which interface shows signs that the lower layer is not active and whether `lo` can be declared broken.

**Answer:** `enp2s0` is administratively enabled, yet **the kernel reports no carrier**, so check the link/driver/switch. `enp1s0` reports carrier, though the gateway is not yet verified. `lo` with `state UNKNOWN` can be completely normal. Do not infer from these three lines whether routes or services are healthy or broken.

### Exercise B — Computing Deltas Without Guessing a "Packet Loss Rate"

**Prompt:** Two samples on the exact same ifindex, **20 seconds** apart:

~~~text
                   T0             T1
RX bytes           50,000,000     55,000,000
RX packets         40,000         44,000
RX errors          0              1
RX dropped         9              15
TX bytes           20,000,000     22,500,000
~~~

Compute the deltas and approximate RX/TX byte throughput. Can we conclude the application lost 6 packets?

**Solution:**

\[
\Delta RX_\text{bytes}=5\,000\,000\ \text{B}
\quad\Rightarrow\quad
\frac{5\,000\,000\times8}{20}=2\,000\,000\ \text{bit/s}\approx2\ \text{Mb/s}
\]

\[
\Delta TX_\text{bytes}=2\,500\,000\ \text{B}
\quad\Rightarrow\quad
\frac{2\,500\,000\times8}{20}=1\,000\,000\ \text{bit/s}\approx1\ \text{Mb/s}
\]

Δ RX packets = **4,000**; Δ RX errors = **1**; Δ RX dropped = **6**. **No**, we cannot conclude the application lost exactly 6 packets: that is an interface counter, it does not identify flows, and drop semantics depend on driver/counting point. Next steps are checking detailed counters, captures, and logs when the issue reproduces.

### Exercise C — Choosing the Right Source Address

**Prompt:** A host has:

~~~text
enp1s0: 10.20.30.40/24
wg0:    10.60.0.20/32

ip route get 198.51.100.20:
  198.51.100.20 dev wg0 src 10.60.0.20
~~~

Outbound app calls fail because the destination firewall allows only source `10.20.30.40`. Does `ip -br addr` showing `enp1s0 UP` prove the app uses that source?

**Solution:** **No**. Route lookup points to egress `wg0` and source `10.60.0.20`; the app might also bind another source. Confirm the actual socket/packet, policy routes/VPN, and allowlist design. Do not delete the VPN route just to bypass the firewall if VPN routing is a required security control.

### Exercise D — IPv6 in tentative State

**Prompt:** `ip -6 addr show` shows `2001:db8:100::40/64 scope global tentative`, plus another temporary IPv6 with `preferred_lft 1800sec`. Calling an IPv6 destination fails. Is there enough evidence to declare IPv6 completely broken?

**Solution:** **Not yet**. The first address is undergoing DAD, while the second may still be usable. Read `ip -6 route get` to check the chosen source, DAD/neighbor states, default route/RA, and real TCP/ICMPv6 packets. Do not use a single tentative GUA to dismiss all IPv6 paths.

### Exercise E — Reading Bridge and veth Counters Properly

**Prompt:** A pod/container accesses an API via `eth0` inside its namespace → veth peer → `br-app` → `enp1s0`. `RX packets(br-app)` increases by 10,000 in 30 seconds, while `TX packets(enp1s0)` increases by 8,000. An engineer reports "2,000 packets dropped on the bridge." Correct?

**Solution:** **No**. The two counters belong to **different netdevices and processing stages**, and may include traffic to other hosts/ports, offloads, packet clones/broadcasts, or multiple flows. Identify the path/flow/addresses/ports over the same window, compare captures at appropriate points, inspect bridge/driver counters, and only then form a loss hypothesis.

### Exercise F — A Healthy Post-Incident Snapshot

**Prompt:** A service timed out at 09:00:10. At 09:00:30 `ip link` is run and shows `UP,LOWER_UP`, `RX errors=0`. Can link flapping at 09:00:10 be ruled out?

**Solution:** **No**. A post-incident snapshot records no history. Check journal/NetworkManager/switch logs, `ip monitor` during reproduction, NIC counters/lifecycle, and request timings. Healthy results 20 seconds later may reflect **a network that has already recovered**.

## 17. Interface Diagnostic Report Template Using ip

~~~text
Timestamp, timezone, operator, and access scope:
User symptom, hostname/IP, protocol, port:
Host, OS/kernel/iproute2 version if needed to verify fields:
Network namespace/container/VRF, VPN, logical/physical interface:
Target interface, ifindex, master, link kind, MTU:
ip -br link: administrative UP? LOWER_UP? NO-CARRIER? operstate:
ip -br addr: IPv4/IPv6, prefix, scope, and source candidates:
IPv4/IPv6 valid_lft/preferred_lft, dynamic/tentative/deprecated:
ip route get to real destination, dev, src, next hop:
Related policy rules/VRF/source bindings if any:
ip neigh on interface/next hop (ARP/ND state):
Snapshot T0: RX/TX bytes, packets, errors, dropped:
Snapshot T1: same interface/ifindex, timestamp, counters:
Counter deltas and estimated rates; any counter reset?:
ip monitor link/address/route events during fault window:
VLAN/bridge/bond/veth/tunnel topology and traffic direction:
Driver/kernel/network-manager/switch/tunnel logs:
Packet capture/ss/resolver/TLS/HTTP evidence if needed:
What ip proved (without over-inferring):
Hypotheses and falsification checks:
Next measurement choice, impact, and authorization scope:
Approved change (if any), rollback:
Post-fix verification with the same app, flow, latency, and counters:
~~~

## 18. Key Takeaways

**`ip address` answers which addresses, prefixes/scopes, and address states the host has; `ip link` answers how the interface is enabled and what the lower layer reports; `ip -s link` answers how many RX/TX counters have accumulated.** No single command proves DNS, TCP, TLS, HTTP, or end-to-end Internet connectivity works.

Distinguish **administrative `UP`** from **`LOWER_UP` carrier** and **`state UP/DOWN/UNKNOWN`** by interface type; `UNKNOWN` on loopback/VPN is not automatically an error. Having IPv4/IPv6 does not guarantee the right route or source; verify with `ip route get`, `ip -6 route get`, and ARP/ND neighbors—especially on multi-NIC hosts, VLANs/bridges, containers, or VPNs.

For statistics, record **two timestamps on the same interface**, compute **deltas**, and check whether errors/drops rise **at the time of the incident**. Cumulative counters are not throughput, `RX dropped` is not the application packet loss rate, and rising `TX packets` does not prove the server received traffic. When `ip` facts are insufficient, add captures, driver/switch logs, and application tracing at the proper hop. Maintain the discipline of **observe → verify → isolate → approved change → re-measure**, strictly avoiding changing addresses, routes, or interface states by guesswork.
