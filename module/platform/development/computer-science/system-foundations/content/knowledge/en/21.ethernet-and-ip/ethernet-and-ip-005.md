# Subnetting, Address Calculation, and Determining Whether Two Hosts Are on the Same Network

An IP address identifies a network interface at the network layer. However, looking at an IP address alone is not enough to know whether a machine will send a packet directly to another machine or must forward it through a router. Devices need to know which part of the address represents the **network prefix** and which part is reserved for hosts. That information is expressed by a subnet mask or CIDR prefix length.

**Subnetting** divides a large IP network into smaller subnetworks. Subnetting organizes addresses; in Ethernet networks, subnets are commonly paired with VLANs and routers to partition broadcast domains, isolate network zones, and apply routing or security policies. To compute accurately, you must identify the prefix, find the network address, broadcast address, and host range, and check whether two addresses share the same network prefix.

## 1. IPv4 Addresses and CIDR Prefixes

IPv4 is 32 bits long, typically written as four decimal octets, each with a value from 0 to 255.

Example:

```text
192.168.10.70
11000000.10101000.00001010.01000110
```

The address is split into two logical parts:

- **Network prefix:** identifies the network or subnet.
- **Host portion:** identifies an interface within that subnet.

The boundary between the two parts is indicated by the **prefix length**. CIDR notation writes the prefix after a slash, for example `192.168.10.70/26`. The number `26` means the first 26 bits are network bits and the remaining 6 bits are host bits.

IPv4 has 32 bits, so the number of host bits is:

\[
h = 32 - p
\]

where `p` is the prefix length. The corresponding subnet mask has `p` consecutive 1 bits from left to right, followed by 0 bits.

## 2. Subnet Masks and Reading Prefixes

A subnet mask has the same 32-bit length as an IPv4 address. The 1 bits mark the network portion; the 0 bits mark the host portion.

| Prefix | Subnet mask | Host bits | Total addresses |
| ---: | --- | ---: | ---: |
| `/24` | `255.255.255.0` | 8 | 256 |
| `/25` | `255.255.255.128` | 7 | 128 |
| `/26` | `255.255.255.192` | 6 | 64 |
| `/27` | `255.255.255.224` | 5 | 32 |
| `/28` | `255.255.255.240` | 4 | 16 |
| `/29` | `255.255.255.248` | 3 | 8 |
| `/30` | `255.255.255.252` | 2 | 4 |

For example, `/26` in binary is:

```text
11111111.11111111.11111111.11000000
   255      255      255      192
```

The first two bits of the last octet belong to the network prefix; the remaining six bits belong to the host portion.

A prefix can start or end in the middle of an octet. Do not assume subnets always divide cleanly on `.` boundaries. Prefixes like `/20`, `/23`, and `/27` are all valid and common in network design.

## 3. Computing the Network Address via Bitwise AND

To find the network address, perform a bitwise AND between the IP address and the subnet mask:

\[
\text{Network address} = \text{IP address} \;\text{AND}\; \text{Subnet mask}
\]

AND yields 1 only when both corresponding bits are 1. Because the host bits of the mask are 0, AND clears the host portion and preserves the prefix.

Example `192.168.10.70/26`:

```text
IP:    11000000.10101000.00001010.01000110
Mask:  11111111.11111111.11111111.11000000
       ----------------------------------- AND
Net:   11000000.10101000.00001010.01000000

       192.168.10.64
```

Thus, the network address is `192.168.10.64/26`.

## 4. Broadcast Address and IPv4 Host Range

In an ordinary IPv4 subnet with a prefix from `/1` to `/30`, two addresses have special meaning:

- **Network address:** all host bits equal 0, representing the subnet.
- **Directed broadcast address:** all host bits equal 1, representing a broadcast to the subnet.

The broadcast address can be calculated by setting all host bits to 1. An equivalent formula is:

\[
\text{Broadcast} = \text{Network} \;\text{OR}\; \text{Wildcard mask}
\]

The wildcard mask is the bitwise inversion of the 32-bit subnet mask.

For ordinary subnets `/1` through `/30`:

\[
\text{Usable host addresses} = 2^{32-p} - 2
\]

The two subtracted addresses are the network address and the broadcast address. The commonly used host range starts at `network + 1` and ends at `broadcast - 1`.

### Complete example: `192.168.10.70/26`

We already calculated the network address as `192.168.10.64`. A `/26` prefix has 6 host bits, giving \(2^6 = 64\) total addresses. This subnet spans from `.64` to `.127`:

| Property | Value |
| --- | --- |
| Given address | `192.168.10.70/26` |
| Subnet mask | `255.255.255.192` |
| Network address | `192.168.10.64` |
| Broadcast address | `192.168.10.127` |
| First host | `192.168.10.65` |
| Last host | `192.168.10.126` |
| Total addresses | 64 |
| Usable standard IPv4 hosts | 62 |

```text
192.168.10.64                              192.168.10.127
       |-------------------------------------------|
       Network     Host addresses        Broadcast
       .64         .65 ... .126           .127
```

The address `192.168.10.70` is a valid host in this subnet because it lies between `.65` and `.126`.

## 5. Fast Calculation Using Block Size

When a prefix does not end on an octet boundary, you can compute quickly using the **block size**.

1. Write the subnet mask in dotted decimal.
2. Find the first octet whose value is neither 255 nor 0.
3. Calculate the block size of that octet: `256 - mask value in that octet`.
4. Divide the IP's octet value by the block size; take the highest multiple not exceeding that value to find the subnet start.
5. The broadcast lies at the end of the block: block start plus block size minus 1, with subsequent octets set to 255.

Example `172.16.35.123/20`:

- `/20` corresponds to mask `255.255.240.0`.
- The third octet has mask `240`, so the block size is `256 - 240 = 16`.
- Blocks in the third octet are `0–15`, `16–31`, `32–47`, `48–63`, and so on.
- Value `35` falls in block `32–47`.

Result:

| Property | Value |
| --- | --- |
| Address | `172.16.35.123/20` |
| Subnet mask | `255.255.240.0` |
| Network address | `172.16.32.0` |
| Broadcast address | `172.16.47.255` |
| First host | `172.16.32.1` |
| Last host | `172.16.47.254` |
| Total addresses | 4096 |
| Usable standard IPv4 hosts | 4094 |

Block size applies directly only to the octet containing the prefix boundary. If the prefix ends on an octet boundary, any trailing host octets run from 0 to 255.

## 6. Dividing a Network into Multiple Subnets

Subnetting typically takes some initial host bits to extend the network prefix. The extra bits taken are called **borrowed bits**.

If a `/p` network is divided into `/q` subnets, with `q > p`:

\[
\text{Number of subnets} = 2^{q-p}
\]

Each subnet has:

\[
\text{Addresses per subnet} = 2^{32-q}
\]

For ordinary IPv4 subnets `/1` through `/30`, usable hosts usually equal addresses per subnet minus 2.

### Example: dividing `192.168.10.0/24` into four `/26` subnets

The original `/24` network has 8 host bits. Changing to `/26` means borrowing 2 bits to number the subnets:

- Number of subnets: \(2^2 = 4\).
- Each subnet has \(2^6 = 64\) addresses.
- Each subnet has 62 usable standard IPv4 host addresses.

| Subnet | Network address | Usable host range | Broadcast |
| --- | --- | --- | --- |
| 1 | `192.168.10.0/26` | `.1 – .62` | `.63` |
| 2 | `192.168.10.64/26` | `.65 – .126` | `.127` |
| 3 | `192.168.10.128/26` | `.129 – .190` | `.191` |
| 4 | `192.168.10.192/26` | `.193 – .254` | `.255` |

The subnets do not overlap and cover the entire address range of the original `/24` network.

### General formulas

If `b` host bits are borrowed to create subnets:

\[
\text{Number of subnets} = 2^b
\]

\[
\text{Remaining host bits} = h-b
\]

\[
\text{Addresses per subnet} = 2^{h-b}
\]

In modern practice, all subnet bit combinations are used. Legacy rules excluding the all-zeros and all-ones subnets no longer apply in modern CIDR.

## 7. VLSM: Subnetting with Variable Sizes

**VLSM (Variable Length Subnet Mask)** allows dividing the same network into subnets with different prefixes. This avoids assigning a large subnet to a group needing only a few addresses.

Suppose network `192.168.50.0/24` needs to be allocated to three groups:

- Group A needs about 100 hosts.
- Group B needs about 50 hosts.
- Group C needs about 20 hosts.

Select the smallest subnet that satisfies each requirement, accounting for ordinary IPv4 network and broadcast addresses:

- 100 hosts need `/25`: 128 addresses, 126 usable hosts.
- 50 hosts need `/26`: 64 addresses, 62 usable hosts.
- 20 hosts need `/27`: 32 addresses, 30 usable hosts.

Allocate from largest subnet first:

| Group | Allocated subnet | Usable host range | Broadcast | Host capacity |
| --- | --- | --- | --- | ---: |
| A | `192.168.50.0/25` | `.1 – .126` | `.127` | 126 |
| B | `192.168.50.128/26` | `.129 – .190` | `.191` | 62 |
| C | `192.168.50.192/27` | `.193 – .222` | `.223` | 30 |

The remaining `192.168.50.224/27` is unallocated in this example. When designing VLSM, ensure every network address satisfies its prefix boundary and subnets do not overlap.

## 8. Determining Whether Two Hosts Are on the Same Subnet

If two machines use the same subnet mask/prefix, compute each machine's network address and compare:

\[
N_1 = IP_1 \;\text{AND}\; Mask
\]

\[
N_2 = IP_2 \;\text{AND}\; Mask
\]

The two addresses belong to the same subnet when:

\[
N_1 = N_2
\]

### Example 1: same `/26` network

Host A: `192.168.10.70/26`  
Host B: `192.168.10.120/26`

Both have network address `192.168.10.64/26`, so they belong to the same subnet.

### Example 2: different `/26` networks

Host A: `192.168.10.70/26`  
Host C: `192.168.10.130/26`

- Host A belongs to `192.168.10.64/26`.
- Host C belongs to `192.168.10.128/26`.

The two network addresses differ, so the two machines are not on the same `/26` subnet.

### When the two machines have different subnet masks

You cannot simply compare IP addresses and conclude. Each machine decides whether a destination is on the local link based on its own prefix and routing table. Inconsistent mask settings can cause one machine to send directly via ARP while the other sends through its default gateway.

Example:

- Host A: `192.168.10.70/24`.
- Host B: `192.168.10.130/26`.

Host A computes its local network as `192.168.10.0/24`, so it considers B's address directly reachable on-link. Host B computes its local network as `192.168.10.128/26`; A's address lies outside that subnet, so B considers A a destination requiring a router. This is an inconsistent configuration and can cause asymmetric connectivity or communication failures.

In exercises, use the same prefix if the problem asks whether two hosts share a subnet. In real systems, inspect each interface's mask and routing table.

## 9. Same Subnet Uses ARP; Different Subnet Sends to Gateway

On IPv4 Ethernet, a host typically uses its subnet mask to decide how to send a packet:

1. The host takes the destination address and applies the outgoing interface's mask.
2. If the destination belongs to the local subnet, the host must find the destination host's MAC using ARP (if not already in the ARP cache), then send the frame directly.
3. If the destination lies outside the subnet, the host selects a next hop from the routing table, usually the default gateway.
4. The host uses ARP to find the gateway's MAC on the local link and sends the frame to the gateway. The destination IP inside the packet remains the remote machine's address.

```mermaid
flowchart TD
    A[Application needs to send IPv4 packet] --> B[Check destination address against interface prefix]
    B --> C{Destination in local subnet?}
    C -->|Yes| D[ARP to find destination host's MAC]
    C -->|No| E[Consult routing table / select gateway]
    E --> F[ARP to find next-hop gateway's MAC]
    D --> G[Build Ethernet frame and send directly]
    F --> H[Build Ethernet frame and send to router]
```

ARP resolves an IPv4 address to a MAC address on the local link. ARP does not look up the MAC of a machine on a remote network; in that case, the host resolves the MAC of the next hop.

Two machines in the same IP-configured subnet can typically communicate directly at the link layer if they are in the same broadcast domain and no policy blocks them. Conversely, two machines in different subnets typically require a router or Layer 3 device to forward traffic.

## 10. Network Address, Broadcast, and Special Prefixes

The subtract-2 rule applies to ordinary IPv4 subnets with at least two host bits, from `/1` to `/30`. Certain prefixes have special usage:

- **`/31`:** has exactly 2 addresses. Under RFC 3021, on an IPv4 point-to-point link, both addresses can be used as endpoints; neither is reserved as a network or broadcast address in the traditional multi-access subnet style.
- **`/32`:** only one address. Commonly used as a host route or loopback/single-host routing address; there is no multi-host range.
- **`/0`:** covers the entire IPv4 space and is typically used as the default route (`0.0.0.0/0`).

Do not apply `2^h - 2` mechanically to `/31` and `/32`. Interpretation depends on intended use and protocol rules.

Addresses like `127.0.0.0/8` for loopback, `169.254.0.0/16` for IPv4 link-local, and private ranges such as `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16` have designated purposes. Being in a private range does not define a specific subnet by itself; a configured prefix is still needed.

## 11. Subnetting in IPv6

IPv6 addresses are 128 bits long and use prefix lengths similar to CIDR, such as `2001:db8:1234:5600::10/64`. Prefix comparison still relies on the leading bits of the address.

Some differences from IPv4:

- IPv6 does not use broadcast; multicast handles many group-delivery functions.
- Do not apply the IPv4 subtract-network-and-broadcast rule to calculate IPv6 host counts.
- `/64` is very common on IPv6 LANs, especially with SLAAC, though not every type of IPv6 network strictly requires `/64`.
- Routers advertise prefixes via Router Advertisement (RA); hosts can generate addresses via SLAAC or use DHCPv6 depending on design.

For example, `2001:db8:abcd:1200::10/64` and `2001:db8:abcd:1200::20/64` share the same 64-bit prefix and therefore belong to the same `/64` subnet. `2001:db8:abcd:1201::10/64` belongs to a different prefix.

A `/56` prefix can be divided into \(2^{64-56}=256\) `/64` subnets. For instance, subnets of the form `2001:db8:1234:5600::/64` through `2001:db8:1234:56ff::/64`.

## 12. Inspecting Configuration on Operating Systems

### Linux

```bash
ip -4 addr show
ip route
ip route get 192.168.10.130
```

- `ip -4 addr show` displays IPv4 addresses and prefixes of interfaces.
- `ip route` displays the routing table and default route.
- `ip route get` shows which path and next hop the kernel picks for a specific destination.

If `ipcalc` is available, you can use it to calculate network, broadcast, and host ranges:

```bash
ipcalc 192.168.10.70/26
```

`ipcalc` is an optional utility and may not be preinstalled on the system.

### Windows

```powershell
ipconfig /all
route print
```

`ipconfig /all` displays the IPv4 address, subnet mask, and default gateway. `route print` displays the routing table to determine forwarding paths.

A successful or failed ping alone does not prove two machines are on the same or different subnets: firewalls, VLANs, routes, ACLs, and device state can all affect it. You must inspect addresses, prefixes, and the routing table.

## 13. Common Mistakes When Subnetting

- **Confusing prefix bits with host bits:** `/26` has 26 network bits and 6 host bits, not the reverse.
- **Forgetting to convert the mask to binary:** this easily leads to errors when a prefix ends mid-octet.
- **Miscalculating block size:** use `256 - mask_octet` on the octet containing the prefix boundary, not arbitrarily on the last octet.
- **Treating the network address as a host:** in an ordinary IPv4 subnet, the address with all host bits 0 is the network address.
- **Treating the broadcast address as a host:** in an ordinary IPv4 subnet, the address with all host bits 1 is the broadcast address.
- **Subtracting 2 for every prefix:** `/31` and `/32` follow special usage rules.
- **Unaligned subnetting:** a subnet's network address must fall on an exact multiple of the block size.
- **Allocating VLSM out of size order:** can cause overlapping subnets or leave awkward fragmented gaps.
- **Comparing IPs while ignoring masks:** two nearby IPs can be in different subnets; two distant IPs can be in the same subnet if the prefix is short enough.
- **Assuming hosts in the same subnet can always ping:** VLANs, firewalls, ACLs, and link-layer issues can still block traffic.
- **Thinking ARP finds the MAC of a remote host:** ARP resolves IPv4 addresses only on the local link; hosts resolve the gateway's MAC when sending to another network.

## 14. Step-by-Step Procedure for Solving Subnet Problems

Given an IPv4 address and prefix, proceed in order:

1. Identify prefix `p` and compute host bits `h = 32 - p`.
2. Convert the prefix to a subnet mask.
3. Compute the network address by bitwise AND of the IP and mask.
4. Set all host bits to 1 to find the broadcast address (for ordinary `/1` to `/30` subnets).
5. Compute total addresses `2^h` and usable hosts `2^h - 2` if ordinary subnet rules apply.
6. Identify the first and last host.
7. When dividing subnets, compute borrowed bits, subnet count, and size per subnet.
8. When checking two hosts, apply the same mask to each address and compare network addresses.
9. In live configurations with differing prefixes, verify each host's local/remote decision and routing table.

## 15. Self-Check Exercises

### Exercise 1

Given `192.168.1.100/27`, find the subnet mask, network address, broadcast address, and usable host range.

**Solution:** `/27` has mask `255.255.255.224` and block size 32 in the last octet. The blocks are `0–31`, `32–63`, `64–95`, `96–127`, `128–159`... Address `.100` falls in block `96–127`.

- Network: `192.168.1.96`.
- Broadcast: `192.168.1.127`.
- Host range: `192.168.1.97 – 192.168.1.126`.
- Usable hosts: \(2^5 - 2 = 30\).

### Exercise 2

Are `10.20.4.10/23` and `10.20.5.200/23` on the same subnet?

**Solution:** `/23` has mask `255.255.254.0`, block size 2 in the third octet. Third-octet values 4 and 5 both fall in block `4–5`. Both have network address `10.20.4.0/23`, so they are on the same subnet.

### Exercise 3

Divide `192.168.8.0/24` into 8 equal subnets. What is the new prefix and how many standard hosts per subnet?

**Solution:** 3 subnet bits are needed since \(2^3=8\). The new prefix is `/27`. Each subnet has 5 host bits, meaning \(2^5=32\) addresses and 30 usable standard hosts.

## Key Takeaways

- A CIDR prefix specifies the number of network bits; a subnet mask is the 32-bit representation of an IPv4 prefix.
- The network address is calculated by `IP AND mask`; the broadcast address sets all host bits to 1 in an ordinary IPv4 subnet.
- For prefixes `/1` through `/30`, usable standard IPv4 hosts equal \(2^{32-p}-2\); `/31` and `/32` have special rules.
- Block size helps quickly find network and broadcast addresses when a prefix ends inside an octet.
- Dividing a `/p` network into `/q` subnets creates \(2^{q-p}\) subnets when all subnet bit combinations are used.
- VLSM assigns different prefixes by demand; allocate largest subnets first and align properly on boundaries.
- Two hosts share a subnet when their network addresses computed with the same mask match; if masks differ, inspect each host's routing decisions.
- On the same IPv4 subnet, hosts normally ARP directly for the destination MAC; across subnets, frames are sent to the next-hop gateway's MAC.
- IPv6 uses similar prefixes but has no broadcast and does not apply the IPv4 subtract-two rule.
