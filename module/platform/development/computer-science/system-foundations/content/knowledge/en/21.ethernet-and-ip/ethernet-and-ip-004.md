# IPv4, IPv6, Network Prefixes, and CIDR Notation

For computers to communicate over an IP network, each network interface needs an IP address compatible with the network it joins. An IP address contains a network prefix identifying the network or route, along with the remaining bits reserved for interface addressing within that scope. CIDR notation such as `192.168.10.77/26` specifies both the IPv4 address and the prefix length; from this, we can determine the subnet mask, network address, broadcast address, and the range of assignable addresses.

IPv4 uses 32-bit addresses, whereas IPv6 uses 128-bit addresses. Both use a prefix length to express the boundary between the network portion and the rest, though notation, addressing rules, and certain operational behaviors differ. Understanding prefixes and CIDR is fundamental for subnetting, address planning, interface configuration, and reading routing tables.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects Ethernet and IP with routing, network interfaces, operating systems, and distributed systems. We will move from binary representation to subnet calculations, then apply them to IPv4, IPv6, VLSM, route aggregation, and practical inspection tools.

## 1. IP Addresses and Network Prefixes

An IP address is a logical identifier assigned to a network interface or endpoint in IP architecture. A computer can have multiple interfaces, and an interface can have multiple IP addresses. An IP address does not necessarily uniquely identify a single physical machine in all situations: NAT, anycast, shared addresses, and multi-interface configurations make the relationship between addresses and devices more complex.

An IP address together with a prefix length can be divided into:

- **Network prefix:** the leading bits identifying the network or routed address block.
- **Remaining portion:** the bits after the prefix, used according to the address type and subnet rules to identify an interface or host address.

For example, `192.168.10.77/26` has a 26-bit prefix. Since IPv4 has 32 bits, 6 bits remain after the prefix. In an ordinary IPv4 subnet, these bits identify addresses inside the subnet; the all-zeros pattern represents the network address and the all-ones pattern represents the broadcast address.

```text
IPv4: 32 bits
+--------------------------+------+
|      Network prefix      | Host |
+--------------------------+------+
          26 bits           6 bits

IPv6: 128 bits
+--------------------------+-----------------------------+
|      Network prefix      | Remaining part of address   |
+--------------------------+-----------------------------+
          /64                         64 bits
```

Prefix boundaries do not have to fall on an octet or hextet boundary. CIDR allows prefixes of any valid length within the address's bit range.

## 2. IPv4: 32-Bit Representation

IPv4 is 32 bits long, typically written as four decimal octets, each from 0 to 255, separated by dots:

```text
192.168.10.77
```

Each octet corresponds to 8 bits. Example:

```text
192       . 168       . 10        . 77
11000000  . 10101000  . 00001010  . 01001101
```

There are 4 × 8 = 32 bits in total. Computers perform bitwise AND, OR, and bit shifts on the binary form; dotted-decimal notation just makes it easier for humans to read.

### Subnet mask

An IPv4 subnet mask has consecutive leading 1 bits representing the network prefix, followed by 0 bits for the host portion. Example:

```text
/24
11111111.11111111.11111111.00000000
255.255.255.0
```

With `/24`, the first 24 bits are the network prefix and the last 8 bits are the host portion. The network address is computed by bitwise AND between the IP address and the subnet mask:

\[
Network = IP \; AND \; Mask
\]

The host mask is the bitwise inversion of the subnet mask within 32 bits. The broadcast address of an ordinary IPv4 subnet is computed by bitwise OR of the network address and host mask:

\[
Broadcast = Network \; OR \; HostMask
\]

## 3. CIDR: Expressing Prefix Length

CIDR (Classless Inter-Domain Routing) expresses an address or network using an IP address followed by a slash and the number of prefix bits:

```text
192.168.10.77/26
10.20.0.0/16
2001:db8:1234:5600::/56
```

The number after `/` is the count of leading bits belonging to the network prefix. For IPv4, values range from 0 to 32; for IPv6, from 0 to 128.

CIDR replaced the old IPv4 classful addressing scheme with variable-length prefixes. You cannot infer a subnet mask solely from the first octet as in legacy Class A/B/C rules; you must read the prefix length.

Some examples:

| CIDR | IPv4 subnet mask | Host bits |
|---|---|---:|
| `/8` | `255.0.0.0` | 24 |
| `/16` | `255.255.0.0` | 16 |
| `/24` | `255.255.255.0` | 8 |
| `/25` | `255.255.255.128` | 7 |
| `/26` | `255.255.255.192` | 6 |
| `/27` | `255.255.255.224` | 5 |
| `/28` | `255.255.255.240` | 4 |
| `/29` | `255.255.255.248` | 3 |
| `/30` | `255.255.255.252` | 2 |
| `/31` | `255.255.255.254` | 1 |
| `/32` | `255.255.255.255` | 0 |

For IPv4, the number of host bits equals `32 - prefix_length`. In an ordinary subnet with dedicated network and broadcast addresses, the number of assignable host addresses is typically:

\[
UsableHosts = 2^{(32-prefix)} - 2
\]

The subtract-2 formula applies to ordinary IPv4 subnets that have a network address and directed broadcast. Important exceptions exist: `/31` is used on point-to-point links per RFC 3021, where both addresses can serve as endpoints; `/32` represents a single address, commonly used for host routes or interface addresses. Do not apply the subtract-2 formula mechanically to these cases.

## 4. Computing Network, Broadcast, and Host Range with Bits

Consider the address `192.168.10.77/26`.

**Step 1: determine the number of host bits.**

\[
32 - 26 = 6\text{ host bits}
\]

**Step 2: determine the subnet mask.**

The first 26 bits are 1:

```text
11111111.11111111.11111111.11000000
255.255.255.192
```

**Step 3: find the network address.**

The last octet of the IP is 77 (`01001101`); the last octet of the mask is 192 (`11000000`):

```text
01001101   77
11000000   AND 192
--------
01000000   64
```

Thus, the network address is `192.168.10.64`.

**Step 4: find the broadcast address.**

The 6 host bits are set to 1, giving a host mask value of 63. Therefore, the broadcast address is `192.168.10.64 + 63 = 192.168.10.127`.

**Step 5: determine the ordinary host address range.**

- Network: `192.168.10.64`
- First host: `192.168.10.65`
- Last host: `192.168.10.126`
- Broadcast: `192.168.10.127`
- Assignable hosts: \(2^6 - 2 = 62\)

The address `192.168.10.77` belongs to this subnet because it falls between the network and broadcast addresses.

## 5. Fast Subnet Calculation Using Block Size

With an IPv4 subnet mask, you can calculate the block size in the incomplete octet using:

\[
BlockSize = 256 - MaskOctet
\]

For `/26`, the mask is `255.255.255.192`; the last octet is 192:

\[
256 - 192 = 64
\]

Subnets inside `192.168.10.0/24` when divided into `/26` start at multiples of 64:

| Subnet | Usable host range | Broadcast |
|---|---|---|
| `192.168.10.0/26` | `.1` – `.62` | `.63` |
| `192.168.10.64/26` | `.65` – `.126` | `.127` |
| `192.168.10.128/26` | `.129` – `.190` | `.191` |
| `192.168.10.192/26` | `.193` – `.254` | `.255` |

Each subnet has 64 addresses, of which 62 are usable host addresses under standard subnet rules. Together, the four `/26` subnets cover the exact range of the original `/24` network.

### Example where the prefix is not in the last octet

Consider `10.20.30.40/20`:

- `/20` covers all 16 bits of the first two octets and the first 4 bits of the third octet.
- The subnet mask is `255.255.240.0`.
- The block size in the third octet is `256 - 240 = 16`.
- The IP's third octet is 30; the containing subnet starts at the nearest lower multiple of 16, which is 16.

Result:

- Network: `10.20.16.0/20`
- Broadcast: `10.20.31.255`
- Ordinary hosts: `10.20.16.1` through `10.20.31.254`
- Assignable hosts: \(2^{12} - 2 = 4094\)

## 6. Subnetting and VLSM

Subnetting divides a large network into smaller networks by increasing the prefix length. Each bit borrowed from the host portion doubles the number of subnets that can be created while reducing the host bits per subnet.

For example, splitting `192.168.50.0/24` into four equal subnets:

- Need 4 subnets, so borrow 2 bits because \(2^2=4\).
- New prefix is `/26`.
- Each subnet has \(2^{6}=64\) addresses, 62 ordinary hosts.

```text
192.168.50.0/24
        |
        +-- 192.168.50.0/26
        +-- 192.168.50.64/26
        +-- 192.168.50.128/26
        +-- 192.168.50.192/26
```

**VLSM (Variable Length Subnet Mask)** allows using different prefix lengths within the same address space. As a result, a large network can be partitioned according to each group's needs rather than assigning the same size to every subnet.

For example, from `10.10.0.0/24`, an organization needs:

- One subnet for about 100 hosts.
- One subnet for about 50 hosts.
- One subnet for about 20 hosts.
- One point-to-point link.

You can allocate from largest subnet to smallest:

| Requirement | Prefix | Usable host capacity | Example range |
|---|---:|---:|---|
| About 100 hosts | `/25` | 126 | `10.10.0.0/25` |
| About 50 hosts | `/26` | 62 | `10.10.0.128/26` |
| About 20 hosts | `/27` | 30 | `10.10.0.192/27` |
| Point-to-point | `/31` | 2 endpoints per RFC 3021 | `10.10.0.224/31` |

These ranges do not overlap and fit within `10.10.0.0/24`. The `/31` subnet suits point-to-point links supporting RFC 3021; if devices or the environment do not support it, choose another suitable addressing scheme, typically `/30`.

VLSM planning principles:

1. List address requirements and growth headroom.
2. Sort requirements from largest to smallest.
3. Choose the smallest prefix that provides enough addresses under the applicable rules.
4. Allocate blocks on proper prefix alignment boundaries.
5. Verify no overlaps and sufficient remaining space for future subnets.

## 7. Special IPv4 Addresses and Private Address Space

Not every IPv4 address can be arbitrarily assigned to a public interface. Certain ranges have special meanings:

| Range | Meaning |
|---|---|
| `0.0.0.0/0` | Prefix for the default route, matching all destination addresses when no more specific route exists; this is a routing entry, not an address range assigned to an interface |
| `0.0.0.0/8` | "This network" range, appearing in certain initialization/configuration scenarios; not used as an ordinary host address |
| `10.0.0.0/8` | Private-use per RFC 1918 |
| `172.16.0.0/12` | Private-use per RFC 1918 |
| `192.168.0.0/16` | Private-use per RFC 1918 |
| `127.0.0.0/8` | Loopback; `127.0.0.1` is typically localhost |
| `169.254.0.0/16` | IPv4 link-local; commonly used when no suitable address configuration is obtained from another source |
| `224.0.0.0/4` | IPv4 multicast |
| `255.255.255.255` | Limited broadcast on the local link |

RFC 1918 private addresses can be used in internal networks and are typically not globally routed on the public Internet. To reach the Internet, networks usually employ NAT or an appropriate gateway/proxy mechanism. NAT changes how addresses and ports are mapped; it does not turn a private address into a globally allocated public address.

## 8. Routing and Longest Prefix Match

Routers forward packets based on the destination IP address and routing table. A table may contain multiple routes matching the same address. The common rule is **longest prefix match**: select the route with the longest prefix, i.e., the most specific route among matching entries.

Example routing table:

| Prefix | Next hop / interface |
|---|---|
| `0.0.0.0/0` | Default gateway |
| `10.0.0.0/8` | Router A |
| `10.20.0.0/16` | Router B |
| `10.20.30.0/24` | LAN C interface |

Destination `10.20.30.45` matches all four prefixes, but the router selects `10.20.30.0/24` because `/24` is longest. Destination `10.20.80.9` matches `/8` and `/16`, so it selects `/16`. Destination `8.8.8.8` matches only the default route `/0`.

### Route aggregation / summarization

Contiguous networks can be summarized into a larger prefix if they align properly on boundaries and do not include unintended networks. For example, four networks:

```text
192.168.10.0/24
192.168.11.0/24
192.168.12.0/24
192.168.13.0/24
```

The third-octet range from `10` to `13` is contiguous but does not align on a `/22` boundary, because a `/22` block must start at a multiple of 4 in the third octet. They can be accurately summarized into two prefixes: `192.168.10.0/23` covering 10–11 and `192.168.12.0/23` covering 12–13. Together, these two `/23` prefixes represent the exact four original networks.

Aggregation reduces the number of routes to advertise and store, but it is safe only when the summarized scope matches the network structure and does not misroute unintended addresses.

## 9. IPv6: 128-Bit Addresses

IPv6 uses 128-bit addresses written as eight groups (hextets), each containing up to four hexadecimal digits separated by colons:

```text
2001:0db8:0000:0000:0000:ff00:0042:8329
```

Each hextet is 16 bits; eight hextets form 128 bits. Hexadecimal letters are case-insensitive.

IPv6 has a vastly larger address space than IPv4 and supports hierarchical routing and multiple address types. IPv6 does not use broadcast; multicast is used for functions sending to groups of interfaces.

### IPv6 address compression rules

There are two main rules:

1. Leading zeros in each hextet may be omitted. For example, `0db8` becomes `db8`, and `0042` becomes `42`.
2. A single contiguous sequence of `0000` hextets can be replaced with `::` once per address, typically choosing the longest sequence. If multiple sequences have equal length, choose the first one.

Example:

```text
2001:0db8:0000:0000:0000:ff00:0042:8329
2001:db8::ff00:42:8329
```

`::` can be used only once because using it multiple times would make it ambiguous how many zero hextets belong in each position to reconstruct all eight groups.

### IPv6 prefixes

IPv6 CIDR uses the same prefix-length notation:

```text
2001:db8:1234:5600::/56
```

An IPv6 address has 128 bits. With `/56`, the first 56 bits are the prefix, leaving 72 bits afterward. In many IPv6 LANs, `/64` is the standard subnet length, reserving the final 64 bits for the interface identifier per the addressing scheme used. Certain link types or special configurations use different lengths, such as `/127` for point-to-point links or `/128` for a single address.

For example, `2001:db8:1234:5600::/56` can be divided into `/64` subnets. There are 8 bits for subnetting because \(64-56=8\), yielding \(2^8=256\) `/64` subnets within the `/56`. The subnets begin with the fourth hextet ranging from `5600` to `56ff`.

## 10. Types of IPv6 Addresses

IPv6 defines address types with distinct scopes and purposes:

| Type | Prefix / identifier | Purpose |
|---|---|---|
| Global Unicast | Typically within `2000::/3` in commonly allocated space | Globally routable addresses per network policy |
| Link-local Unicast | `fe80::/10` | Communication on the local link; routers do not forward link-local across links |
| Unique Local Address (ULA) | `fc00::/7` | Addresses for internal scope, not globally routed; locally assigned form typically starts with `fd` |
| Multicast | `ff00::/8` | Sends packets to a group of interfaces |
| Anycast | Uses a unicast address assigned to multiple interfaces | Routes to a suitable/nearest member according to routing policy |

Some special IPv6 addresses:

- `::` is the unspecified address, indicating no specific address yet; not used as a normal source address once an interface is configured.
- `::1` is loopback, analogous to `127.0.0.1` in IPv4.
- `fe80::/10` is link-local; an IPv6 interface typically has a link-local address.
- `ff02::1` is the all-nodes multicast group on the link.
- `ff02::2` is the all-routers multicast group on the link.

IPv6 has no broadcast address. Functions that previously relied on broadcast are replaced by multicast or corresponding mechanisms.

## 11. SLAAC, DHCPv6, and IPv6 Address Configuration

An IPv6 interface can obtain addresses in several ways:

- **Static configuration:** an administrator configures the address and prefix.
- **SLAAC (Stateless Address Autoconfiguration):** the host uses a Router Advertisement (RA) to learn the prefix and configuration info, then self-generates an address using an appropriate mechanism.
- **DHCPv6:** a server assigns addresses or additional configuration information depending on mode.

SLAAC and DHCPv6 can coexist on the same network. A Router Advertisement carries a Prefix Information Option with the A flag permitting SLAAC address configuration; the M and O flags in the RA tell the host whether to use DHCPv6 for stateful addresses or other configuration info. Do not assume every IPv6 network uses DHCPv6 to assign addresses.

IPv6 Neighbor Discovery (ND) uses ICMPv6 to discover neighbors, resolve link-layer addresses, verify reachability, and support Router Discovery. ND replaces several functions that IPv4 performs with ARP and other mechanisms.

## 12. Comparing IPv4 and IPv6

| Feature | IPv4 | IPv6 |
|---|---|---|
| Address length | 32 bits | 128 bits |
| Notation | Four decimal octets | Eight hex hextets with compression rules |
| Prefixes | CIDR `/0` to `/32` | CIDR `/0` to `/128` |
| Broadcast | Has limited and directed broadcast | No broadcast; uses multicast |
| Neighbor resolution | ARP on IPv4 LAN | Neighbor Discovery via ICMPv6 |
| Autoconfiguration | DHCPv4, static config, link-local | SLAAC, DHCPv6, static config, link-local |
| Fragmentation | Handled per IPv4 rules; routers may fragment if permitted | Routers do not fragment in transit; source may fragment |
| IP header checksum | Has header checksum | No header checksum in IPv6 base header |

IPv4 and IPv6 can run simultaneously on one device in a dual-stack model. Having IPv6 does not automatically eliminate IPv4; the two protocols have separate address spaces and routing. NAT, which is pervasive in IPv4, is not mandatory in IPv6; IPv6 is designed with a large enough address space for global addressing, though firewalls are still required to control access.

## 13. Reading and Inspecting Addresses on Linux

The following commands show addresses and prefixes assigned to interfaces:

```bash
ip -br addr
ip addr show
ip route
ip -6 route
```

Sample output may include:

```text
inet 192.168.10.77/26 brd 192.168.10.127 scope global eth0
inet6 2001:db8:1234:5601::10/64 scope global
inet6 fe80::a00:27ff:fe12:3456/64 scope link
```

`inet` denotes IPv4; `inet6` denotes IPv6. `brd` is the configured IPv4 broadcast address for the interface. The `scope` field describes address scope by Linux convention.

Testing an IPv4 or IPv6 destination:

```bash
ip route get 192.0.2.10
ip -6 route get 2001:db8::10
```

These two commands show which route, interface, and next hop the kernel selects for the given destination in the current network namespace. `192.0.2.0/24` and `2001:db8::/32` are prefixes reserved for documentation; when testing a real connection, substitute a destination address suitable for your network.

### Using ipcalc to calculate IPv4 subnets

If `ipcalc` is installed:

```bash
ipcalc 192.168.10.77/26
ipcalc 10.20.30.40/20
```

The tool typically displays network, broadcast, netmask, host range, and address count. Understanding the underlying math is essential to verify results and recognize exceptions like `/31` or `/32`.

## 14. Inspecting Addresses on Windows

PowerShell and Windows utilities provide interface and route configuration details:

```powershell
ipconfig /all
Get-NetIPAddress
Get-NetRoute
Find-NetRoute -RemoteIPAddress 192.0.2.10
```

`ipconfig /all` displays IPv4/IPv6 addresses, subnet mask, gateway, and DNS servers. `Get-NetIPAddress` lists addresses bound to interfaces; `Get-NetRoute` views the routing table; `Find-NetRoute` identifies the selected route to a destination address.

When inspecting IPv6, distinguish `fe80::/10` link-local addresses from global unicast or ULA. A link-local address can appear on multiple interfaces; when used in commands or applications, specifying the scope/interface ID is often necessary.

## 15. Common Mistakes When Reading CIDR and Configuring IP

| Misconception | Accurate understanding |
|---|---|
| Thinking `/24` is always implied by addresses starting with `192` | CIDR uses explicit prefixes; the first octet does not dictate the subnet mask |
| Treating an IP address as a machine's physical address | IP is bound to an interface/logical endpoint; one machine can have many addresses |
| Applying \(2^h-2\) to every IPv4 subnet | `/31` point-to-point and `/32` host routes are special cases |
| Thinking `192.168.10.77/26` belongs to `192.168.10.0/26` | It belongs to `192.168.10.64/26`; calculate using block boundaries |
| Thinking IPv6 has broadcast | IPv6 uses multicast and defines no broadcast |
| Using `::` multiple times in one IPv6 address | `::` may appear only once so expanding back to eight hextets is unambiguous |
| Thinking destination MAC is always the final machine's MAC | Across routers, the frame's destination MAC is the next hop on the current link |
| Thinking private IPv4 can be routed publicly directly | RFC 1918 ranges are internal; an appropriate gateway/NAT/proxy mechanism is needed externally |
| Thinking IPv6 always requires DHCPv6 | SLAAC can self-configure addresses from Router Advertisements; DHCPv6 is an option or complement |

## 16. Practice Exercises

### Exercise 1: Identify an IPv4 subnet

Given the address `172.20.35.200/27`, compute:

1. Subnet mask.
2. Network address.
3. Broadcast address.
4. Ordinary host range.
5. Number of assignable hosts.

Hint: `/27` has 5 host bits, mask `255.255.255.224`, and a block size of 32 in the last octet. Boundaries in the last octet are 0, 32, 64, 96, 128, 160, 192, and 224. Address 200 falls in block 192–223.

Result:

- Network: `172.20.35.192/27`
- Broadcast: `172.20.35.223`
- Hosts: `172.20.35.193` to `172.20.35.222`
- Ordinary hosts: \(2^5-2=30\)

### Exercise 2: Subnetting by requirement

A `192.168.100.0/24` network needs two subnets for 60 hosts and 25 hosts. Use VLSM, allocate the larger subnet first, and verify there is no overlap.

One solution:

- 60 hosts: `192.168.100.0/26`, with 62 ordinary hosts.
- 25 hosts: `192.168.100.64/27`, with 30 ordinary hosts.

The blocks start on proper boundaries and do not overlap. The rest of the `/24` can be reserved for future subnets.

### Exercise 3: Compress and divide an IPv6 prefix

Compress the address:

```text
2001:0db8:0000:0000:0000:0000:0000:0042
```

Result:

```text
2001:db8::42
```

From prefix `2001:db8:abcd:1200::/56`, determine how many `/64` subnets can be created. There are 8 subnet ID bits, so \(2^8=256\) `/64` subnets.

## 17. Connecting to Ethernet, Routing, and Operating Systems

IP addresses and prefixes define the logical scope of an interface and help routers choose paths. When sending a packet to an address outside the subnet, a host typically sends the frame to the default gateway; the destination IP remains the final machine, while the frame's destination MAC is the next hop on the current link. Routers use routing tables and longest prefix match to select routes, then encapsulate packets in frames for the next link.

Both IPv4 and IPv6 use CIDR to describe prefixes, but they differ in address length, notation, broadcast/multicast, configuration, and certain packet-processing rules. Subnetting and VLSM allocate address space efficiently; route aggregation reduces route counts; longest prefix match picks the most specific route. When reading network configurations, identify the **interface address, prefix length, containing network/subnet, and route selected for the destination**. These factors bridge bit representation with real-world packet delivery across networks.
