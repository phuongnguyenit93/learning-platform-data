# Subnet Masks and CIDR

## Learning Objectives

After this lesson, learners will be able to:

- Explain how an IPv4 address consists of **network** and **host** portions, along with the role of the subnet mask.
- Convert between **dotted-decimal subnet masks** and **CIDR prefixes** (for example, `255.255.255.192` corresponds to `/26`).
- Determine the network address, broadcast address, address range, and usable host count in typical IPv4 subnets.
- Divide subnets using FLSM/VLSM, verify prefix alignment, summarize networks, and understand the **longest prefix match** principle in routing.
- Apply CIDR with the right scope when designing network segmentation, firewalls, VPNs, IDS/IPS, cloud policies, and trust-zone protections.
- Recognize key differences between IPv6 prefixes and IPv4 subnets.

## 1. Where Do Subnet Masks and CIDR Fit in TCP/IP?

In the TCP/IP architecture, the **Internet** layer handles addressing and forwarding IP packets between networks. For a router to know where to send a packet, the system must understand both the **IP address** and the **network range** of that address.

An **IPv4** address is **32 bits** long, usually written as four decimal octets, such as `192.168.10.130`. A standalone address does not indicate network boundaries; a **subnet mask** or **prefix** length is also required.

- **Subnet mask**: a 32-bit string where contiguous leading `1` bits indicate the network portion and the remaining `0` bits indicate the host portion, e.g., `255.255.255.0`.
- **CIDR** (*Classless Inter-Domain Routing*): represents a network using an address and prefix length `/n`, where `n` is the number of leading bits belonging to the network portion, e.g., `192.168.10.0/24`.
- **Subnet**: a portion of IP address space defined by a prefix; it can be used to assign addresses to a subnetwork, configure routes, or describe source/destination sets in security policies.
- **Route**: a forwarding rule to a destination prefix; naming a subnet in an ACL/firewall does not mean the router already has a path to that subnet.

CIDR enables flexible network division based on actual bit counts rather than being constrained by historical classes A, B, and C. Common prefixes like `/8`, `/16`, and `/24` **do not mean** you should infer a subnet mask from the first octet. Today, you must rely on the assigned or configured prefix.

**Example:** `192.168.10.130/26` is notation for a **host address with prefix**. The subnet containing this host is `192.168.10.128/26`. The two strings do not mean the same thing: one identifies a host/interface inside the network, while the other is the canonical network address of the entire subnet.

## 2. From Binary Bits to Subnet Masks

### 2.1. IPv4 Has 32 Bits

One octet has eight bits, ranging from 0 to 255. Each bit position carries a weight:

```text
Position:    7   6   5   4   3   2   1   0
Weight:    128  64  32  16   8   4   2   1

192 = 128 + 64              = 11000000
168 = 128 + 32 + 8          = 10101000
 10 = 8 + 2                 = 00001010
130 = 128 + 2               = 10000010
```

Address `192.168.10.130` in binary:

```text
11000000.10101000.00001010.10000010
```

A valid CIDR subnet mask uses **contiguous `1` bits from left to right**, followed only by `0` bits. A mask like `255.0.255.0` has non-contiguous `1` bits and is not a standard CIDR subnet mask.

### 2.2. Converting Mask ↔ Prefix

For example, `/26` means 26 network bits and `32 - 26 = 6` host bits.

```text
Prefix:  /26
Mask:    11111111.11111111.11111111.11000000
Decimal:      255.     255.     255.     192
```

Quick conversion table:

| Prefix | Subnet Mask | Total Addresses in Block | Typically Usable IPv4 Hosts* |
| --- | --- | ---: | ---: |
| `/8` | `255.0.0.0` | 16,777,216 | 16,777,214 |
| `/16` | `255.255.0.0` | 65,536 | 65,534 |
| `/20` | `255.255.240.0` | 4,096 | 4,094 |
| `/24` | `255.255.255.0` | 256 | 254 |
| `/25` | `255.255.255.128` | 128 | 126 |
| `/26` | `255.255.255.192` | 64 | 62 |
| `/27` | `255.255.255.224` | 32 | 30 |
| `/28` | `255.255.255.240` | 16 | 14 |
| `/29` | `255.255.255.248` | 8 | 6 |
| `/30` | `255.255.255.252` | 4 | 2 |
| `/31` | `255.255.255.254` | 2 | Special case: 2 on supported point-to-point links |
| `/32` | `255.255.255.255` | 1 | A single address, commonly used for host routes |

* The "typically usable" host formula applies to standard IPv4 subnets with prefixes **from `/1` to `/30`**. For `/31` and `/32`, see exceptions below; actual cloud allocations may reserve additional addresses.

**No need to memorize the entire table:** remember the last-octet bit boundary values `128, 192, 224, 240, 248, 252, 254, 255`; each time the prefix increases by 1, the number of addresses in the block halves.

### 2.3. Finding the Network Address with Bitwise AND

The **network address** of a host is the bitwise AND between the IP and the subnet mask:

```text
IPv4 host:    192.168.10.130
CIDR:         /26
Mask:         255.255.255.192

Last octet:
IP:           10000010   (130)
Mask:         11000000   (192)
AND:          10000000   (128)

Network:      192.168.10.128/26
```

In a typical IPv4 subnet:

- **Network address**: all host bits = 0.
- **Broadcast address**: all host bits = 1.
- **Host address range**: between the network address and broadcast address, excluding both endpoints.

For `192.168.10.130/26`:

| Property | Value |
| --- | --- |
| Prefix | `/26` |
| Mask | `255.255.255.192` |
| Network | `192.168.10.128` |
| Broadcast | `192.168.10.191` |
| Typical host range | `192.168.10.129` to `192.168.10.190` |
| Total addresses | `2^(32-26) = 64` |
| Typical host count | `64 - 2 = 62` |

**Note:** network and broadcast are described here per traditional IPv4 broadcast addressing. `/31` addresses on point-to-point links can use both addresses under RFC 3021; `/32` denotes a single address and has no "first host" or "last broadcast" in standard subnet counting. Prefix `0.0.0.0/0` covers the entire IPv4 space and typically serves as the **default route** or an "any address" policy target; it should not be interpreted as a LAN with an actually allocated set of hosts.

## 3. Fast Subnet Calculation Without Converting All 32 Bits

For a prefix not aligned on an octet boundary, find the **octet containing the last network bit** and calculate:

```text
Block size = 256 - corresponding mask octet value
Network octet = floor(IP octet / block size) × block size
Broadcast octet = Network octet + block size - 1
```

Octets before this octet keep their network values; octets after it take `0` in the network address and `255` in the broadcast address.

**Example A — `10.20.30.77/27`**

- Prefix `/27` → mask `255.255.255.224`.
- Last octet block size `256 - 224 = 32`.
- Subnet boundaries: `.0`, `.32`, `.64`, `.96`, `.128`, `.160`, `.192`, `.224`.
- `77` falls in the range `64..95`.

Result: network `10.20.30.64/27`, broadcast `10.20.30.95`, typical hosts from `.65` to `.94` (30 hosts).

**Example B — `10.12.19.7/20`**

- Mask `255.255.240.0`: the **third** octet has block size `16`.
- The third octet is `19`, which falls in `16..31`.
- Network `10.12.16.0/20`; broadcast `10.12.31.255`; typical host range `10.12.16.1` to `10.12.31.254`.

**Common mistake:** calculating only in the fourth octet. With `/20` or `/13`, the subnet boundary lies in an earlier octet; all octets to the right still participate in defining the address range.

## 4. Dividing Subnets: FLSM and VLSM

### 4.1. Equal-Sized Subnets (FLSM)

Suppose you have `192.168.10.0/24` and want to divide it into **4 equal subnets**. You need to borrow `2` bits from the host portion since `2^2 = 4`, so the new prefix is `/26`.

```text
192.168.10.0/24
├── 192.168.10.0/26      [0..63]
├── 192.168.10.64/26     [64..127]
├── 192.168.10.128/26    [128..191]
└── 192.168.10.192/26    [192..255]
```

| Subnet | Network | Typical Hosts | Broadcast |
| --- | --- | --- | --- |
| 1 | `192.168.10.0/26` | `.1` – `.62` | `.63` |
| 2 | `192.168.10.64/26` | `.65` – `.126` | `.127` |
| 3 | `192.168.10.128/26` | `.129` – `.190` | `.191` |
| 4 | `192.168.10.192/26` | `.193` – `.254` | `.255` |

When going from prefix `/p` to `/q` with `q > p`:

```text
Number of equal-sized subnets = 2^(q-p)
Addresses per subnet = 2^(32-q)
```

The formula does not automatically determine which addresses are usable for hosts in every scenario; `/31`, `/32`, and platform-reserved addresses must still be considered.

### 4.2. Dividing by Host Requirements (VLSM)

**Variable Length Subnet Masking (VLSM)** allows using different prefixes within the same larger block to avoid wasting addresses. For example, an organization has block `192.168.50.0/24` with projected needs:

- Guest Wi-Fi: 100 hosts.
- Application zone: 45 hosts.
- Data zone: 20 hosts.
- Management zone: 10 hosts.

Allocate from largest to smallest:

| Zone | CIDR | Total IPs | Typical IPv4 Hosts | Address Range |
| --- | --- | ---: | ---: | --- |
| Guest Wi-Fi | `192.168.50.0/25` | 128 | 126 | `.0` to `.127` |
| Application | `192.168.50.128/26` | 64 | 62 | `.128` to `.191` |
| Database | `192.168.50.192/27` | 32 | 30 | `.192` to `.223` |
| Management | `192.168.50.224/28` | 16 | 14 | `.224` to `.239` |
| Reserve | `192.168.50.240/28` | 16 | 14 | `.240` to `.255` |

Each subnet has its network and broadcast address per standard IPv4 rules; the "Address Range" column is the **entire block**, not the total number of IPs assignable to devices.

Diagram:

```mermaid
flowchart TB
    P["192.168.50.0/24 — 256 IPs"]
    P --> G["Guest: 192.168.50.0/25 — 128 IPs"]
    P --> O["192.168.50.128/25 — 128 IPs"]
    O --> A["App: 192.168.50.128/26 — 64 IPs"]
    O --> R["192.168.50.192/26 — 64 IPs"]
    R --> D["DB: 192.168.50.192/27 — 32 IPs"]
    R --> Q["192.168.50.224/27 — 32 IPs"]
    Q --> M["Mgmt: 192.168.50.224/28 — 16 IPs"]
    Q --> S["Reserve: 192.168.50.240/28 — 16 IPs"]
```

Principles for validating a plan:

1. **No overlap** of addresses between zones that must remain separate.
2. **Proper block alignment**: a `/26` network starts at last octet `0, 64, 128, 192`; `192.168.50.150/26` is a host belonging to `192.168.50.128/26`, not the network address of a new subnet.
3. **Leave room for growth** and platform-reserved addresses; do not size solely for current device counts. For example, cloud services may reserve several IPs in each subnet.
4. **Address partitioning alone is not enough for isolation**. Routes, firewalls, ACLs, security groups, or equivalent mechanisms are needed to enforce inter-zone communication policy.

## 5. Summarizing Subnets with CIDR (Route Summarization)

CIDR also supports **route summarization**: replacing multiple smaller prefixes with a larger prefix when addresses are **contiguous and properly aligned**, and routing policy permits.

Example of two subnets:

```text
10.8.0.0/24  →  10.8.0.0   to 10.8.0.255
10.8.1.0/24  →  10.8.1.0   to 10.8.1.255
```

They can be summarized into `10.8.0.0/23`, covering `10.8.0.0` to `10.8.1.255` because the two /24 networks are contiguous, share the same path, and form a properly aligned /23 pair.

```text
10.8.0.0/24 + 10.8.1.0/24 = 10.8.0.0/23
```

You **cannot** summarize `10.8.1.0/24` and `10.8.2.0/24` exactly into a single `/23`: a /23 block must start on an **even** third octet. The smallest prefix covering both networks is `10.8.0.0/22`, but it also includes `10.8.0.0/24` and `10.8.3.0/24` — ranges outside the original two networks.

The benefit of route summarization is reducing routing table entries and simplifying route advertisements. The risk is that a summarized prefix may encompass addresses not actually served via the same path or sharing the same access rights. **Never arbitrarily summarize firewall allowlists** just to reduce rule counts if doing so opens access to more hosts than intended.

### 5.1. Longest Prefix Match

Routers compare the destination address against destination networks in the routing table and normally choose the **longest matching prefix** (most specific route); other tie-breaking criteria are then applied among equally specific routes per system design.

| Destination Prefix | Next Hop |
| --- | --- |
| `0.0.0.0/0` | Default gateway |
| `10.0.0.0/8` | Router A |
| `10.8.0.0/16` | Router B |
| `10.8.2.0/24` | Router C |

A packet destined for `10.8.2.7` matches all four prefixes; route `10.8.2.0/24` wins because `/24` is longest. However, selecting a route does not prove the packet will be **permitted by the firewall** or that the destination will reply successfully.

In multi-subnet networks, overlapping routes may be intentional (specific paths, migrations) but become difficult to control if copied straight into ACLs. Both the routing path and bidirectional policies must be evaluated explicitly.

## 6. Subnet Masks, CIDR, and Secure Network Architecture

The **SECURITY_NETWORK_SECURITY** module covers segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks, cloud, and intrusion monitoring. Subnet masks/CIDR are the foundational language for describing address scopes across many security controls in these components.

### 6.1. CIDR in Network Segmentation and Firewalls

Using the VLSM plan from Section 4, design an initial policy:

| Source CIDR | Destination CIDR | Protocol / Port | Control Intent |
| --- | --- | --- | --- |
| Guest `192.168.50.0/25` | Internet via controlled gateway | HTTP/HTTPS and required services | Allow guests external service access per policy |
| Guest `192.168.50.0/25` | Internal App/DB/Mgmt | Any port | **Deny** |
| App `192.168.50.128/26` | DB `192.168.50.192/27` | TCP `5432` only for authorized workloads | Required business communication |
| DB `192.168.50.192/27` | Internet | Deny by default; controlled exceptions | Restrict anomalous outbound connections |
| Admin devices via trusted channel | Mgmt `192.168.50.224/28` | Specific admin ports | Administration with strong authentication |

This is an intent matrix; actual deployment also requires restricting **destinations by host or workload identity** rather than trusting every IP in the App subnet to access the entire DB tier. You must account for whether the firewall is **stateful**, where rules are enforced, rule evaluation order, ingress/egress direction, and supporting services such as DNS, NTP, logging, or health checks.

If you intend to allow only `192.168.50.192/27` but mistakenly write `192.168.50.0/24`, the policy expands from **32** to **256** source or destination addresses—an **8x** expansion of IP space. This could accidentally include Guest Wi-Fi and Management.

**Logical partitioning does not automatically create security isolation:** separating VLANs, subnets, or cloud VPC subnets organizes the network; routes and policies must ensure only intended flows cross boundaries.

### 6.2. CIDR in VPN and Remote Access

Suppose a VPN should grant access only to the management subnet `192.168.50.224/28`:

- Routes pushed to clients must match the intended destination range; misconfiguring a route for `192.168.50.0/24` may cause clients to send more internal traffic through the VPN.
- **Having a route via VPN does not mean access is authorized.** Firewalls and permissions based on user identity, device posture, and application are still required.
- If two sites both use `192.168.50.0/24`, **CIDR overlap** can cause routing or NAT issues between sites; check IP planning before establishing site-to-site connections.
- A VPN gateway is a perimeter boundary, but permissions to a DB or dashboard must still be enforced at the application layer and service accounts.

### 6.3. CIDR in IDS/IPS, Traffic Analysis, and DNS

IDS/IPS and SIEM systems commonly use CIDR to classify **internal sources**, **protected destinations**, **management ranges**, or groups requiring alerts. For instance, a TCP flow from Guest CIDR to DB CIDR may signal a segmentation violation even if the firewall blocked it.

When monitoring, examine:

- Source/destination IPs, ports, protocol, timestamp, connection direction, allow/deny action, and observation point.
- **East–west flows** between App/DB/Mgmt; this is where an attacker may attempt lateral movement after compromising a host.
- Address consistency after NAT, reverse proxies, or load balancers. Logs at different points may record different IPs for the same session; appropriate correlation IDs and metadata are needed.
- DNS queries/responses from subnets and whether workstations use designated resolvers. CIDR identifies the source range but does not guarantee DNS queries or target domains are safe.

IP addresses and CIDR **are not absolute trusted identities**: DHCP changes IPs, proxies/NAT mask original addresses, VPNs assign dynamic IPs, cloud workloads churn rapidly, and some sources can spoof IP packets where network conditions allow. For sensitive data, combine identity, certificates/mTLS, application permissions, and logging.

### 6.4. CIDR in Wi-Fi and Cloud

For Wi-Fi, separate **guest** networks from employee device and server networks using appropriate VLANs/subnets, control inter-zone routing, configure WPA2/WPA3-Enterprise or WPA3 where supported, and enforce access authentication. Two separate SSIDs sharing the same subnet and permissions do not provide the required isolation.

In the cloud, CIDR appears when defining VPCs/VNets, subnets, route tables, network ACLs, security groups, or firewall policies. When designing, check:

1. Whether cloud ranges **overlap** with on-premises or peered/transit/VPN-connected VPCs/VNets.
2. Required IP counts and how many IPs the provider **reserves per subnet**; `2^h - 2` is not necessarily the number of addresses available to workloads.
3. Which components enforce policy by **subnet CIDR**, **IP**, **security group**, **NIC**, **Pod**, or **service identity**; these concepts are not interchangeable.
4. Routes to Internet/NAT/Private Endpoints, public-private separation, egress restrictions, and where network flow logs are stored.
5. Whether any management paths or cloud services bypass the intended firewall.

**Threat modeling example:** if a DB sits in a private subnet but its security group accepts TCP `5432` from `0.0.0.0/0`, an overly broad policy still exists. Actual exposure depends on routing reachability to the DB and other layers, yet the policy must be narrowed immediately to legitimate sources.

## 7. Distinguishing IPv4 and IPv6 Prefixes

**IPv6** uses **128-bit** addresses written in colon-separated hexadecimal, such as `2001:db8:1234:5600::1`. IPv6 also uses CIDR prefixes such as `/64`, `/56`, `/128`, but does not use IPv4 dotted-decimal masks like `255.255.255.0`.

- `2001:db8:1234:5600::/64` is an IPv6 subnet with a 64-bit prefix.
- A `2001:db8:1234:5600::/56` block contains **256** `/64` subnets, with the fourth hextet ranging from `5600` to `56ff`.
- `/128` specifies a single IPv6 address; `/127` is commonly used on point-to-point links under appropriate designs.
- **IPv6 has no broadcast address** like IPv4; multicast/anycast fulfill other mechanisms. Do not use the IPv4 host formula `2^(32-p)-2` to calculate usable IPv6 addresses.
- IPv6 still requires firewalls, segmentation, context-appropriate Neighbor Discovery/Router Advertisement controls, authentication, and logging. A huge subnet address space does not make it inherently secure.

A **dual-stack** architecture must verify policies for **both IPv4 and IPv6**. Blocking the IPv4 path while leaving the IPv6 path unfiltered can create an unintended bypass.

## 8. Verifying Subnets with Tools and Testing

When handling an address or CIDR, verify both mentally and with standard libraries to avoid boundary errors. Python example using only the standard library `ipaddress`:

```python
import ipaddress

interface = ipaddress.ip_interface("192.168.10.130/26")
network = interface.network

print(network)                   # 192.168.10.128/26
print(network.netmask)           # 255.255.255.192
print(network.network_address)   # 192.168.10.128
print(network.broadcast_address) # 192.168.10.191
print(network.num_addresses)     # 64

# Check whether an IP belongs to the subnet.
print(ipaddress.ip_address("192.168.10.190") in network)  # True
print(ipaddress.ip_address("192.168.10.192") in network)  # False

# strict=True (default) requires a canonical network address.
# For a host/prefix address, use strict=False to normalize.
print(ipaddress.ip_network("192.168.10.130/26", strict=False))
# 192.168.10.128/26
```

**Never use an "IP in CIDR" check alone as user authentication**. It is merely a connection address condition, not proof of permission to view data.

In real environments, verify further using routing tables, active firewall/network policies, and **allow + deny** tests from both sides of the network. For example, packets from the App subnet to the permitted DB port should succeed; packets from the Guest subnet to the same port must be blocked and generate corresponding telemetry. If tests fail, check rule order, actual routes, post-NAT sources, and both host and cloud policies.

## 9. Common Mistakes

| Mistake | Consequence / Fix |
| --- | --- |
| "An IP starting with 10 is definitely a /8 network." | `10.0.0.0/8` is a common private block; the actual subnet may be `10.12.16.0/20`, `10.8.2.0/24`, etc. Always read the specific prefix. |
| Treating `192.168.10.130/26` as a network address | This is a host/prefix address; the canonical network is `192.168.10.128/26`. |
| Applying `2^(32-p)-2` to every prefix | Incorrect for `/31`, `/32`, and when confusing "total addresses" with "cloud-assignable IPs." |
| Writing misaligned CIDR, e.g. `192.168.50.32/26` | `/26` aligns on multiples of 64; that address belongs to `192.168.50.0/26`. |
| Summarizing unaligned CIDR ranges | Can expand route/firewall targets to include unintended networks. |
| Assuming splitting subnets secures inter-zone traffic | Without routes/policies, subnets may still communicate freely. |
| Writing only IPv4 deny rules | Dual-stack workloads can continue communicating over IPv6. |
| Using source subnet instead of authentication | NAT, dynamic IPs, or compromised workloads can still match the CIDR; check identity and permissions. |
| Skipping real traffic testing | Wrong routes, ACLs, labels, or rule order can cause policy behavior to differ from design. |

## 10. Practice Exercises with Answers

### Exercise 1 — Subnet Calculation

Given host `172.16.5.77/28`, find the mask, network, broadcast, typical IPv4 host count, and first/last host addresses.

**Answer 1**

Mask `255.255.255.240`, block size `16` in the last octet. `77` falls in `64..79`. Network `172.16.5.64/28`; broadcast `172.16.5.79`; `16 - 2 = 14` typical hosts, from `172.16.5.65` to `172.16.5.78`.


### Exercise 2 — Dividing Subnets by Size

From network `10.4.8.0/23`, divide into `/25` subnets. How many subnets are there, what are the network addresses, and how many IPv4 addresses are in each subnet?

**Answer 2**

Number of subnets: `2^(25-23) = 4`. The four networks are `10.4.8.0/25`, `10.4.8.128/25`, `10.4.9.0/25`, `10.4.9.128/25`. Each subnet has `128` addresses, typically providing `126` usable hosts on a standard IPv4 LAN.


### Exercise 3 — Route Summarization and Selection

Can `10.8.1.0/24` and `10.8.2.0/24` be summarized **exactly** into one `/23`? If the routing table contains `10.0.0.0/8`, `10.8.0.0/16`, and `10.8.2.0/24`, which route is chosen for destination `10.8.2.7`?

**Answer 3**

They cannot be summarized exactly into one `/23` because they do not form an aligned `/23` block. For destination `10.8.2.7`, `10.8.2.0/24` is selected due to longest prefix match.


### Exercise 4 — Security Policy Review

The Guest zone is `192.168.50.0/25`; DB is `192.168.50.192/27`. A rule allowing DB access is written as `source=192.168.50.0/24, destination=192.168.50.192/27, TCP/5432`. Identify the issue and propose a fix.

**Suggested Answer 4**

`192.168.50.0/24` covers Guest, App, DB, and Mgmt, making the rule broader than required; moreover, the design intent is that **Guest must not access DB**. Remove access for Guest, restrict the source to only the required App workloads (using CIDR `192.168.50.128/26` as a preliminary scope), enforce TCP/5432 and DB permissions, then test allowed connections from App and blocked connections from Guest.


## Takeaways

- **Masks** and **CIDR prefixes** represent the same network/host bit boundary in IPv4.
- For `/p`, a subnet has `2^(32-p)` IPv4 addresses; account for exceptions and reserved addresses before calculating actually assignable host counts.
- Subnetting must be **properly aligned and non-overlapping**, balancing current needs and growth.
- Route summarization is safe only when address ranges, forwarding paths, and policies align; routers prefer the longest matching destination prefix.
- CIDR is a tool for **describing network scopes**, while real protection requires firewalls/ACLs, routing, segmentation, authentication, authorization, and operational monitoring.
