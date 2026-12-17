# Verifying SLAAC or DHCPv6 Configuration Against the Deployment Model

A host on a dual-stack network has IPv4 and browses the web normally, yet applications are slow, IPv6 connections fail, or certain devices fail to obtain an IPv6 address. An administrator sees the DHCPv6 server running and concludes "IPv6 is being assigned properly." However, **IPv6 addresses, the IPv6 default route, and IPv6 DNS information do not necessarily come from the same protocol**. One host may receive an address via **SLAAC**, learn its default router from **Router Advertisement (RA)**, and learn DNS from **RDNSS in RAs** or DHCPv6; another host may require DHCPv6 for address assignment. If a network deploys only DHCPv6 without sending appropriate RAs, clients may still **lack a default gateway**, causing off-subnet connections to fail.

This lesson belongs to the **IPv6 and Dual-Stack** chapter of **NETWORK_TROUBLESHOOTING**. The focus is **verifying SLAAC or DHCPv6 configuration against the deployment model**: from the intended network model, ICMPv6 RA/RS and DHCPv6 packets, addresses and prefixes, default router, and DNS, all the way to actual TCP/TLS/HTTP connectivity. The method is to gather evidence at each layer—DNS, IP, routing, and transport—using measurement tools, packet captures, and logs before proposing scoped changes.

> **Conventions:** `2001:db8::/32` is an IPv6 prefix reserved for documentation and is not routed on the public Internet. `2001:db8:100:10::/64`, `2001:db8:100:20::/64`, `fd12:3456:789a::/48`, `192.0.2.10`, and `198.51.100.20` are used purely as examples/lab values; `api.demo.example` is an illustrative name. Do not attempt to reach documentation addresses on the Internet. Only inspect/capture/test on authorized networks and devices; DUIDs, DNS queries, MACs, temporary addresses, lease logs, and pcaps may contain sensitive metadata.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **IPv6 link-local, GUA, ULA, stable/temporary SLAAC addresses, DHCPv6 IA_NA, and DHCPv6-PD**; recognize when an address exists while routing/DNS is not yet ready.
2. Explain **ICMPv6 Router Solicitation (RS), Router Advertisement (RA)**, Prefix Information Option (PIO), prefix **A/L** flags, RA **M/O** flags, Router Lifetime, RDNSS/DNSSL, and the role of DHCPv6.
3. Choose the appropriate model: **SLAAC + RA DNS**, **SLAAC + stateless DHCPv6**, **stateful DHCPv6 + RA**, **hybrid**, **router receiving a delegated prefix and advertising RAs down to LANs**, and **dual-stack**.
4. Verify that a client has an address with the **right scope/prefix/lifetime**, a **default route** to a valid link-local router, DNS servers/search domains, and neighbor reachability.
5. Read **RA/RS, DHCPv6 UDP 546/547, Neighbor Solicitation/Advertisement, and ICMPv6 Packet Too Big** packets and correlate client, router, and DHCPv6 server/relay logs.
6. Use Linux and Windows commands to verify IPv6 addresses, routes, DNS, configuration, and connectivity, then distinguish real v6 failures from applications falling back to IPv4 via Happy Eyeballs.
7. Produce diagnostic reports stating evidence boundaries and run safe verification tests, **without enabling/disabling IPv6, modifying RA/DHCPv6, or deleting addresses in production without approval**.

## 2. Mental Model: Four Independent Pieces

For an IPv6 host to communicate off-link, it typically needs:

| Piece | Common Information Source | If Missing or Wrong |
| --- | --- | --- |
| **IPv6 address** | Auto-generated link-local; GUA/ULA from SLAAC, DHCPv6 IA_NA, or static config | No suitable global/ULA address, or DAD fails |
| **On-link prefix** | RA PIO with L flag; or configured on-link route | Host misidentifies which targets are on the same link and misuses NDP/routing |
| **Default router** | Typically from an **RA with Router Lifetime > 0**; or static config | Has a global address but lacks an IPv6 default route |
| **DNS resolver/search domain** | RA RDNSS/DNSSL, DHCPv6 options, static/system config; dual-stack also has IPv4 DNS | Cannot resolve names or picks a DNS server differing from design |

**DHCPv6 has no standard equivalent to the DHCPv4 Router Option for provisioning an IPv6 default gateway to hosts**; hosts normally learn default routers from RAs. DHCPv6 can provide addresses and DNS, but **does not replace RA for default-router/on-link discovery**.

### 2.1. Illustrating Distribution Paths in a VLAN

```mermaid
flowchart LR
    H["Dual-stack client<br/>link-local fe80::..."] --> S["L2 switch / VLAN 10"]
    R["Router / L3 SVI<br/>fe80::1"] -->|"RA: PIO, M/O, lifetime, RDNSS"| S
    S -->|"RS/RA, ND"| H
    D["DHCPv6 server / relay<br/>UDP 547"] -->|"IA_NA / DNS / IA_PD per role"| S
    H -. "DHCPv6 UDP 546 → 547 if client participates" .-> D
    R --> U["IPv6 upstream"]
```

In this topology, the **L3 router itself may be the DHCPv6 server** or a relay forwarding to a DHCPv6 server on another network. DHCPv6 packets use link-local multicast/relay and **do not cross routers as arbitrary unicast**. Layer 2 must forward RA/RS, Neighbor Discovery, and DHCPv6 properly; firewalls/RA Guard/DHCPv6 Guard can affect them.

## 3. Reading IPv6 Addresses Before Concluding Provisioning Failed

| Group | Example | Purpose and Limits |
| --- | --- | --- |
| **Link-local** `fe80::/10` | `fe80::12ab:34ff:fe56:7890%eth0` | Communication on the same link, RA/RS, and neighbor discovery; needs zone/interface when targeting link-local from multi-interface hosts |
| **Global Unicast Address (GUA)** | `2001:db8:100:10::42` (doc example) | Address for off-link IPv6 routing if the real prefix is allocated and routes/policies are right |
| **Unique Local Address (ULA)** `fc00::/7` | `fd12:3456:789a:10::42` | Internal use by design; typically has no direct route to the Internet |
| **Loopback** | `::1/128` | Local host only |
| **Unspecified** | `::` | Not a stable application source address; may appear during DAD before confirming an address |
| **Multicast** `ff00::/8` | `ff02::1`, `ff02::2` | Group delivery; IPv6 **does not use broadcast** like IPv4 |

A host **having a link-local IPv6 address** does not mean it has a SLAAC GUA or DHCPv6 address. Check **scope**, `tentative`/`dadfailed` state, **preferred/valid lifetime**, prefix length, and **default route**. Having a GUA also **does not prove IPv6 Internet works**, since upstream routers or firewalls might not route that prefix.

### 3.1. SLAAC Addresses Are No Longer Derived from MAC by Default

SLAAC generates an Interface Identifier (IID) according to the OS/policy mechanism, which can use stable opaque/stable-privacy addresses and/or temporary addresses for outbound connections. **Do not assume the last 64 bits of a SLAAC address are the EUI-64 MAC**; many modern OSes avoid exposing MACs by using non-MAC stable IIDs and privacy extensions.

An interface can simultaneously hold:

- Link-local for RS/RA/ND.
- A stable SLAAC GUA.
- One or more temporary privacy addresses used for outbound traffic.
- A separate DHCPv6 IA_NA address, if supported by client and network.
- A ULA or GUA from another prefix during renumbering.

Having more than one address **is not an error by itself**. Check which address the OS actually chooses as the **source** for the connection under investigation.

## 4. How Does SLAAC Work?

**Stateless Address Autoconfiguration (SLAAC)** lets a host derive its own address from a prefix advertised by a router via **ICMPv6 Router Advertisement** with **PIO A=1** (Autonomous address-configuration flag) and appropriate prefix parameters.

```mermaid
sequenceDiagram
    participant C as IPv6 Client
    participant R as Router fe80::1
    participant N as On-link Neighbor
    C->>C: Generate link-local, run DAD
    C->>R: Router Solicitation (RS, Type 133)
    R-->>C: Router Advertisement (RA, Type 134)
    Note over C: PIO A=1 /64 prefix, valid/preferred lifetimes
    C->>C: Form SLAAC GUA + select IID
    C->>N: DAD Neighbor Solicitation for new address
    Note over C: If no duplicate, address becomes usable
    C->>R: Outbound traffic via default route learned from RA
```

These steps may involve multiple RAs and prefixes; RAs are sent periodically as well as in response to RS. Actual DAD uses multicast, with probe counts and timing depending on OS; do not conclude "never saw an NS, so DAD didn't run" if the capture started late.

### 4.1. SLAAC Address and Default Router Are Two Independent Decisions

An RA can contain a PIO for `2001:db8:100:10::/64` with A=1, yet have **Router Lifetime = 0**. The host may still configure a SLAAC address from the PIO, **but will not treat that RA's sender as a default router** from that RA. Conversely, an RA with a positive Router Lifetime and no PIO A=1 can supply a default router while **creating no new SLAAC global address**.

Concluding "the client sees RAs, so it has full IPv6" is inaccurate. Read **PIO, A/L flags, Router Lifetime, routing table, and actual addresses**.

### 4.2. PIO and Prefix Length Conditions

On standard Ethernet links with 64-bit Interface Identifiers, SLAAC GUAs are normally formed from a **`/64` PIO** with **A=1**. If a network advertises `/80` or `/120` in a standard `/64` SLAAC context, hosts may **fail to autoconfigure an address from that prefix**, even though an on-link route might still be learned if L=1. Do not claim every IPv6 link type worldwide uses the same IID length; verify the mechanism and designed prefix for the actual interface.

**Do not modify prefix lengths by guesswork**: changing `/64` affects on-link determination, neighbor discovery, ACLs, router advertisements, and downstream routing.

## 5. RA Flags M/O Differ from Prefix Flags A/L

This is the most common source of confusion when troubleshooting SLAAC/DHCPv6. There are **two independent layers of flags**:

| Location | Flag | Name / Meaning | What NOT to Infer |
| --- | --- | --- | --- |
| **RA header** | **M** | Managed Address Configuration: directs hosts to use DHCPv6 for address assignment | M=1 does not guarantee every host supports it or received a lease |
| **RA header** | **O** | Other Configuration: directs hosts to use DHCPv6 for other info like DNS | O=1 does not mean DHCPv6 assigns addresses |
| **PIO inside RA** | **A** | Autonomous: prefix can be used to form SLAAC addresses | A=1 does not say the default router is active |
| **PIO inside RA** | **L** | On-link: prefix is treated as on-link for its lifetime | L=1 does not create a global address if A=0 |

**A and L are per-PIO flags**, so an RA with multiple PIOs can carry different values for each prefix. **M and O are Router Advertisement-level flags** and do not replace A/L. M/O are **signals guiding clients on whether to engage DHCPv6**; actual behavior still depends on OS, network manager, client policy, and DHCPv6 availability.

### 5.1. Common Scenario Matrix

| M | O | PIO A | PIO L | Expected Outcome in a Common Design |
| --- | --- | --- | --- | --- |
| 0 | 0 | 1 | 1 | SLAAC address + on-link; DNS from RA RDNSS or another source |
| 0 | 1 | 1 | 1 | SLAAC address; **stateless** DHCPv6 can provide DNS/search domain |
| 1 | 1 | 0 | 1 | **Stateful DHCPv6 IA_NA** assigns GUA; RA provides default router/on-link |
| 1 | 1 | 1 | 1 | SLAAC and DHCPv6 addresses can coexist; client picks source per policy |
| 0 | 0 | 0 | 1 | RA provides on-link prefix, **without** forming SLAAC addresses from this PIO |
| 0 | 0 | 1 | 0 | Host may autoconfigure address from A=1, but this PIO does not declare the prefix on-link |

These rows describe **design intent**, not a guarantee every device behaves identically. Some devices **do not support DHCPv6 IA_NA**, some OSes apply custom DHCPv6 policies, and RAs may simultaneously include **RDNSS**. When analyzing a client, capture both the RA packet and **actual client behavior**.

### 5.2. What About M=1, O=0?

Typically when DHCPv6 assigns addresses, clients can also receive other configuration options such as DNS within the same DHCPv6 exchange; do not read O=0 mechanically as "forbid receiving DNS." Deployments often set M=1/O=1 to clearly express intent, yet you must check how the actual client and server behave. With M=0/O=1, hosts typically send only an **Information-request** to obtain DNS, without requesting IA_NA.

## 6. On-Link, Default Route, and RA Router Lifetime

**On-link prefix** answers "are destinations within this prefix treated as same-link neighbors or sent through a router?" **Default route** answers "for destinations without a more specific route, which next hop is used?"

Example emitted RA:

```text
Source IPv6: fe80::1 (link-local router on VLAN 10)
RA Router Lifetime: 1800s (hypothetical value)
PIO prefix: 2001:db8:100:10::/64
  L=1, A=1
  Valid Lifetime: 86400s
  Preferred Lifetime: 3600s
RDNSS: 2001:db8:100:10::53
```

The host may record:

```text
2001:db8:100:10::/64 dev eth0 proto ra
default via fe80::1 dev eth0 proto ra
2001:db8:100:10::abcd/64 scope global dynamic
```

Values and syntax are illustrative; real output varies by OS. **Having a link-local next hop `fe80::1` as default is completely normal in IPv6.** Do not try to replace the gateway with a global address just because `fe80::` "looks internal."

### 6.1. Router Lifetime 0

When an RA has **Router Lifetime=0**, the sender must not be used as a default router based on that RA. PIO/RDNSS options keep their own semantics, so a host **can have a SLAAC address while lacking a default route**. Inspect the actual default route rather than counting global addresses.

### 6.2. What Does Prefix L=0 Mean?

L=0 means the PIO **does not assert that the prefix is on-link via that option**, not that the prefix is guaranteed off-link in every circumstance (the host may hold on-link/route info from another source). A=1 can still drive SLAAC per host rules. Do not equate "A=1" with "L=1" when reading packet captures.

## 7. DAD and Neighbor Discovery Are Prerequisites for Using an Address

Immediately after generating a link-local or new SLAAC/DHCPv6 address, a host typically performs **Duplicate Address Detection (DAD)** via Neighbor Solicitation. If a collision is detected, the address may become `dadfailed` or unusable. A host with valid RAs and a successful DHCPv6 lease can still fail to connect if its address is stuck in **tentative/DAD failed**.

ICMPv6 messages to distinguish:

| ICMPv6 | Type | Role |
| --- | ---: | --- |
| Router Solicitation | **133** | Host asks routers to send an RA |
| Router Advertisement | **134** | Router advertises prefixes, default route, flags, and options |
| Neighbor Solicitation | **135** | Resolves neighbor link-layer address; participates in DAD |
| Neighbor Advertisement | **136** | Replies to or asserts neighbor information |
| Redirect | **137** | Router may notify a better on-link next hop per policy |
| Packet Too Big | **2** | Reports path MTU to sender (not ND, but essential for IPv6 operation) |

IPv6 ND replaces IPv4 ARP; IPv6 does not send ARP broadcasts for GUAs. Neighbor cache states include `INCOMPLETE`, `REACHABLE`, `STALE`, `DELAY`, and `PROBE` depending on OS. **`STALE` does not automatically mean broken**; it usually means reachability has not been verified recently and will be probed when needed. Prolonged `INCOMPLETE` alongside unanswered NS packets signals the need to check L2/ND/ACLs.

### 7.1. RA/ND Must Not Be Blocked Blindly

RA/RS/ND use link-local ICMPv6. Valid Router Advertisements carry **Hop Limit=255** and a link-local source per protocol rules to prevent off-link routers from spoofing direct RAs. **RA Guard** on switches blocks unauthorized RAs from client ports; if misconfigured, it can also block legitimate router RAs.

Neither "open all ICMPv6 from the Internet" to solve internal ND nor "block all ICMPv6 for security": separate **on-link ND/RA** from **Packet Too Big and ICMPv6 errors required for PMTU**, choosing source/interface/type/code per the security model.

## 8. DHCPv6 Has Two Very Different Functions

**Stateful DHCPv6** assigns IPv6 addresses to clients using identity associations (typically **IA_NA** for host addresses). **Stateless DHCPv6** supplies extra information such as DNS resolvers and domain search lists, **without assigning global addresses** during a typical Information-request exchange.

| Function | Stateful DHCPv6 | Stateless DHCPv6 |
| --- | --- | --- |
| Assigns host addresses | Yes, typically IA_NA | No |
| Provides DNS/search domain | Possible, via options | Yes |
| Provisions host default gateway | **Not in DHCPv4 fashion**; still needs RA or static route | **No**; still needs RA/static route |
| Common packets | Solicit, Advertise, Request, Reply, Renew/Rebind | Information-request, Reply |
| Expected router RA M/O | Usually M=1, O=1 | Usually M=0, O=1 |
| Needs PIO A=1 for GUA? | No, if DHCPv6 IA_NA assigns the address successfully | Yes, if host relies on SLAAC for address creation |
| Which clients receive it? | Only clients implementing/allowing DHCPv6 addresses | Only clients implementing/allowing DHCPv6 information |

**RA flags cannot replace a DHCPv6 server/relay:** M=1 with no reachable server/relay yields no leases; O=1 does not guarantee clients receive DNS. Conversely, a healthy DHCPv6 server does not guarantee the VLAN emits valid RAs or that clients have a default route.

### 8.1. DHCPv6 Packets and UDP Ports

Typically a client uses **UDP source 546 → destination 547** toward DHCPv6 servers/relays (which may target multicast **`ff02::1:2`** on-link). Servers/relays reply **UDP source 547 → destination 546** on the client. On relay-to-server exchanges, both sides may use UDP/547 per relay mechanics; do not apply the client's 546/547 pair as a rule for every hop.

```mermaid
sequenceDiagram
    participant C as Client UDP 546
    participant R as DHCPv6 relay / router
    participant D as DHCPv6 server UDP 547
    C->>R: Solicit to ff02::1:2 / UDP 547
    R->>D: Relay-forward to server
    D-->>R: Relay-reply / Advertise
    R-->>C: Advertise to UDP 546
    C->>R: Request
    R->>D: Relay-forward Request
    D-->>R: Relay-reply / Reply (IA_NA, DNS)
    R-->>C: Reply to UDP 546
    Note over C: Address + lifetimes; default router still learned from RA
```

The diagram shows a standard four-message cycle, which can differ with **Rapid Commit**, server selection, retransmissions, or direct same-link exchanges. **Do not report "no Advertise means server down"** if Rapid Commit is enabled or the capture started late; confirm options and actual sequences.

### 8.2. DHCPv6 Client Identity

DHCPv6 typically uses a **DUID (DHCP Unique Identifier)** and **IAID** to bind a client's identity association to an address/lease. These differ from a plain MAC address and can be generated/persisted per OS/network manager; a DUID may stay stable across interface changes or reinstalls depending on the system.

Do not claim "the server doesn't see the MAC so DHCPv6 is broken." To correlate a lease to the right client, use DUID/IAID, link/relay metadata, subnet/prefix, timestamps, and status codes in authorized logs. **Do not post raw DUIDs, hostnames, client identifiers, or full user pcaps in public tickets.**

### 8.3. DHCPv6 DNS Options

Common DHCPv6 options:

- **OPTION_DNS_SERVERS (23)** supplies IPv6 addresses of recursive DNS servers.
- **OPTION_DOMAIN_LIST (24)** supplies the DNS search list.

The server having these options configured does not prove the client **received and applied** them: inspect the DHCPv6 Reply and effective client DNS configuration. DHCPv6 can return IPv6 DNS servers; in dual-stack, a host can also receive DNS from DHCPv4 or static configs, and the resolver picks per link policy.

## 9. RDNSS and DNSSL in Router Advertisements

RAs can carry:

- **RDNSS (Recursive DNS Server)**: list of IPv6 recursive DNS server addresses and lifetime.
- **DNSSL (DNS Search List)**: list of DNS search domains and lifetime.

In a **SLAAC-only model without DHCPv6**, RDNSS/DNSSL is the standard way to deliver DNS to hosts. Some operating systems accept RDNSS from RAs, while others depend on configuration/version or have different resolver priorities. Do not assume O=0 means "DNS cannot exist" when RAs carry RDNSS.

### 9.1. Missing DNS Differs from Missing IPv6 Connectivity

| Scenario | Symptom | Investigation |
| --- | --- | --- |
| Has GUA + default route, `ping -6` to IP works, hostname URL fails | Suspect DNS/name resolution or application/TLS | RDNSS/DHCPv6 DNS, per-link resolver, AAAA, query logs |
| Has IPv6 DNS server but no route to it | Resolver configured yet unreachable | Default/on-link router, ACL/ICMPv6, and DNS UDP/TCP |
| RA RDNSS correct yet client doesn't show it | OS may ignore RA option or override by policy | OS network manager, resolver status/logs |
| DHCPv6 server logs DNS issued yet host lacks it | Reply lost or client did not apply | UDP 546/547, relay, client logs, and DNS config |
| Dual-stack URL works while IPv6-only fails | IPv4 may be masking a v6 fault | Force `-6` tests and inspect actual route/DNS |

Do not arbitrarily substitute public DNS to "fix SLAAC" if the internal network uses split DNS, DNSSEC, policy, or DNS64; doing so can mask faults and change access scope. Verify the **DNS server designed for the VLAN/site**.

## 10. Deployment Model Matrix and What to Verify

No single set of RA/DHCPv6 flags fits every VLAN. Before diagnosing, record the **intended model confirmed by the network owner**:

| Model | Host Address | Default Route | DNS/Search | Sample RA | Key Conditions |
| --- | --- | --- | --- | --- | --- |
| **A. SLAAC + RDNSS** | PIO A=1, usually /64 | RA Router Lifetime > 0 | RA RDNSS/DNSSL | M=0, O=0; PIO A=1/L=1 | Client supports RDNSS; RA reaches right VLAN |
| **B. SLAAC + stateless DHCPv6** | PIO A=1 | RA | DHCPv6 Information-request/Reply | M=0, O=1; PIO A=1/L=1 | Client supports stateless DHCPv6; DHCPv6 server/relay reachable |
| **C. Stateful DHCPv6** | DHCPv6 IA_NA | RA | DHCPv6 options/RDNSS per policy | M=1, usually O=1; PIO A=0, L=1 to avoid SLAAC | Host supports IA_NA; RA still provides route/on-link |
| **D. Hybrid** | Both SLAAC and IA_NA possible | RA | DHCPv6 and/or RDNSS | M=1/O=1; PIO A=1/L=1 | Check address sources, source selection, lifetimes |
| **E. Router with DHCPv6-PD** | CPE gets IA_PD prefix, then LAN hosts use SLAAC/DHCPv6 | CPE learns upstream default separately; hosts learn RA from CPE | Depends on LAN RA/RDNSS/DHCPv6 | Upstream/downstream are **two distinct RA roles** | Prefix delegation, LAN /64, upstream route, and right RA |
| **F. Dual-stack IPv4+IPv6** | IPv4 DHCPv4/static; IPv6 per A/B/C/D | IPv4 router and IPv6 RA independent | DNS from IPv4/v6 per resolver policy | Per v6 design | IPv4 success is insufficient to validate v6 |

**Note for mixed devices:** Not every device supports DHCPv6 IA_NA for address assignment. For instance, many Android devices use **SLAAC rather than stateful DHCPv6 for IPv6 addressing**. Therefore, if a BYOD/mobile VLAN advertises only PIO **A=0** expecting every device to obtain IA_NA, some clients may end up without a GUA. Check actual OS types/versions and support policies rather than assuming all hosts behave identically.

### 10.1. Separating Design from Incident

If a VLAN is designed as **SLAAC-only**, the client **not sending DHCPv6 Solicit** is not a fault; inspect RAs and addresses. If a VLAN is designed as **stateful DHCPv6**, missing DHCPv6 traffic/leases on a host **expected** to participate warrants investigation. If the device is a CPE receiving IA_PD, a successful IA_PD lease **does not automatically prove** downstream LAN hosts received a `/64` and a default route.

### 10.2. Do Not Treat M/O and A/L as the Same Variable

Document the profile explicitly:

```text
VLAN 10 (BYOD): SLAAC + RDNSS
  RA from fe80::1; Router Lifetime > 0
  PIO 2001:db8:100:10::/64: A=1, L=1, valid/preferred > 0
  RA header: M=0, O=0
  RDNSS + DNSSL expected

VLAN 20 (managed server fleet supporting DHCPv6 IA_NA):
  RA from fe80::1; Router Lifetime > 0
  PIO 2001:db8:100:20::/64: A=0, L=1
  RA header: M=1, O=1
  DHCPv6 server/relay: IA_NA, DNS options 23/24
```

These are **two illustrative designs**, not mandatory configs or deployment commands. Every environment needs an IPv6 address/prefix plan, router redundancy, firewall/RA Guard, DNS, and client compatibility testing before rollout.

## 11. Model A — SLAAC and DNS from RA

**Best fit:** BYOD, Wi-Fi/campus/mobile networks where DHCPv6 IA_NA support varies; hosts autoconfigure GUAs from RA and DNS can be supplied via RDNSS.

### 11.1. Expected Conditions

1. Router L3 interface/VLAN has a valid **link-local** such as `fe80::1`.
2. Router emits **RA Type 134** on the link, with positive Router Lifetime if acting as default router.
3. PIO specifies the right **`/64` prefix**, **A=1**, normally **L=1**.
4. Reasonable prefix Preferred/Valid Lifetimes; addresses are not stuck in tentative/dadfailed.
5. **RDNSS** supplies a usable IPv6 DNS server (plus DNSSL per design).
6. Client obtains a SLAAC GUA, a default route via the router's link-local on the right interface, effective DNS applied, and can reach IPv6 endpoints.

### 11.2. A Persuasive Evidence Set

```text
RA at WLAN/VLAN10:
  src=fe80::1, Type=134, M=0, O=0
  Router Lifetime=1800
  PIO=2001:db8:100:10::/64, L=1, A=1
  RDNSS=2001:db8:100:10::53

Client:
  global 2001:db8:100:10::a1b2/64 (SLAAC, usable)
  default via fe80::1 dev wlan0
  DNS server 2001:db8:100:10::53 via wlan0
  TCP/TLS to permitted IPv6 test endpoint succeeds
```

No DHCPv6 server **participating** is normal in this model. If the client has an address and route yet hostname lookups fail, prioritize RDNSS/resolver/DNS reachability rather than guessing and enabling stateful DHCPv6.

### 11.3. Typical Symptoms

| Observation | Suspect | Checkpoints |
| --- | --- | --- |
| Only link-local, no GUA | RA not reaching client, missing PIO or A=0, DAD issue | RA pcap, prefix A, client logs |
| Has SLAAC GUA, no default route | Router Lifetime=0, RA not accepted, or route overridden | RA lifetime, `ip -6 route` |
| GUA+route good, DNS missing | RDNSS missing/expired, client ignores RDNSS | RA option/lifetime, resolver status |
| Only one SSID/VLAN fails | RA Guard/switch multicast/SSID isolation | Client vs. router RA capture, L2 policy |
| GUA in old prefix after renumber | Old prefix lifetime still active, route/DNS out of sync | Multiple PIOs in RA and address lifetimes |

## 12. Model B — SLAAC Address and Information-Only DHCPv6

**Best fit:** Hosts use SLAAC for addressing, while the organization uses DHCPv6 to distribute DNS/search domains or supported options per client policy.

### 12.1. Expected Flow

```mermaid
sequenceDiagram
    participant H as Host
    participant R as Router (RA)
    participant D as DHCPv6 server/relay
    R-->>H: RA M=0, O=1, PIO A=1/L=1, Router Lifetime>0
    H->>H: SLAAC /64 GUA + default route
    H->>D: Information-request UDP 546→547
    D-->>H: Reply DNS servers / domain search
    H->>H: Resolver applies DNS based on OS policy
```

**`Information-request` is not a `Solicit` for an IA_NA lease.** The client can receive DNS from DHCPv6 while its GUA still comes from SLAAC. If IA_NA appears in packets, check whether the client is running stateful/hybrid contrary to expectation.

### 12.2. Diagnostics

| Evidence | Interpretation |
| --- | --- |
| RA M=0/O=1, A=1, GUA and default route valid | SLAAC/address/route match design |
| Host sends Information-request, no Reply | Check relay, UDP/546/547, server scope/ACL/logs |
| Server sends DNS Reply, client keeps old DNS | Resolver policy/multiple interfaces, DNS client apply/logs |
| Host never sends Information-request | Client lacks/disables stateless DHCPv6 or RA O wasn't received |
| Android/BYOD device gets GUA, DNS fails | Check RA RDNSS or supported DNS mechanism instead of assuming DHCPv6 works |

**Never cite an "empty DHCPv6 lease table" as proof Model B is broken:** stateless DHCPv6 does not hand out address leases and shows no IA_NA bindings like stateful DHCPv6.

## 13. Model C — Stateful DHCPv6 Assigns Addresses, RA Supplies Default Router

**Best fit:** Server/managed host environments where clients support IA_NA, centralized lease management is desired, and the network team maintains consistent RA/default-route/DNS.

### 13.1. Prerequisites

1. Router advertises RAs with positive Router Lifetime, link-local source, valid hop limit, and on-link PIO L=1 when the subnet is declared on-link.
2. To ensure **only DHCPv6 assigns addresses**, do not advertise PIO A=1 for the managed prefix (set A=0), or apply policy per design.
3. RA header normally has M=1, O=1; hosts support DHCPv6 IA_NA and are configured to request leases.
4. DHCPv6 server/relay is reachable on the VLAN, scope/pool/prefix matches the link, and UDP 546/547 and relay transport work.
5. Client receives a successful Reply containing **IA_NA/IAADDR** and valid/preferred lifetimes, completes DAD, and gets a usable GUA.
6. Default route from RA works; DNS options are supplied or another DNS mechanism is defined in the model.

### 13.2. Case of "Has Lease But No Network Access"

```text
DHCPv6 server log:
  DUID/IAID matched, IA_NA 2001:db8:100:20::42 assigned

Client:
  2001:db8:100:20::42/128 (address present)
  no default IPv6 route

Router RA capture:
  Router Lifetime=0
```

Seeing `/128` on a client for a DHCPv6 address is normal display behavior on some OSes; **do not conclude it is a wrong subnet mask** just because it differs from SLAAC `/64`. The host still needs **on-link route info (RA PIO L or another route)** and a **default router from RA** to reach destinations. In this example, the RA supplies no default router because Router Lifetime=0; a DHCPv6 lease cannot fix that.

### 13.3. A DHCPv6 Address Does Not Automatically Mean "Permanent"

IA_NA addresses have **preferred/valid lifetimes** and undergo Renew/Rebind/Reconfigure per policy. If inventory-pinned addresses/reservations are required, check DUID/IAID and server reservation logic; a lease granted today is not guaranteed to survive client replacement, DUID reset, pool changes, or server failover.

### 13.4. Do Not Enforce Stateful-Only on Every Client

A device that does not support DHCPv6 address assignment will not obtain a GUA from IA_NA even when RA M=1. When PIO A=0, it also will not form a SLAAC GUA from that prefix and may remain link-local only. Therefore, a **stateful-only** profile must be selected only for **verified client fleets**, rather than blindly demanding "every client must log a lease."

## 14. Model D — Hybrid: SLAAC and DHCPv6 Coexisting

A VLAN can advertise RA **M=1/O=1, PIO A=1/L=1**, allowing hosts to both self-generate SLAAC addresses and obtain a DHCPv6 IA_NA address. This is not an error in itself, but requires watching for:

- **Hosts may hold multiple GUAs:** stable SLAAC, temporary privacy, and DHCPv6 IA_NA.
- **Source address selection** may pick the temporary SLAAC address instead of the reserved DHCPv6 address for outbound connections; seeing a different IP in server logs than in DHCPv6 inventory is not necessarily spoofing.
- Firewalls/IP allowlists targeting **only the DHCPv6 address** may fail to match if outbound flows use the temporary SLAAC address.
- DNS may be supplied simultaneously by **RDNSS and DHCPv6**, plus IPv4 DHCPv4 in dual-stack; effective choice follows per-link resolver policy.
- During prefix renumbering, SLAAC and IA_NA preferred/valid lifetimes may update out of sync; old addresses can become deprecated while still valid.

### 14.1. How to Determine the Actual Source Address

On the client, do not just run `ip -6 addr` and pick the first address. Check the **routing decision for the destination address**, socket/local IP logs, and packet captures. Linux example:

```bash
# Predict source IPv6 for a documentation destination under current routes
ip -6 route get 2001:db8:200::80

# List all IPv6 addresses and lifetimes on the interface
ip -6 addr show dev eth0
```

**This is an illustrative check that sends no packets to documentation addresses.** On real systems, choose an authorized test IP in the routing domain. Specifying a fixed source for an application is an operational/design decision; do not hastily disable privacy extensions solely to make logs match DHCPv6 leases.

## 15. Model E — Router Receiving DHCPv6 Prefix Delegation (IA_PD)

**DHCPv6-PD** differs from DHCPv6 IA_NA. A CPE/router can act as a **DHCPv6-PD client** on its uplink, receive a delegated prefix from an ISP/upstream, carve `/64` subnets for each LAN, and **send RAs to LAN hosts**. The IA_PD lease itself **does not directly assign GUAs to individual LAN clients**.

```mermaid
flowchart TD
    U["ISP / upstream IPv6<br/>DHCPv6-PD server + RA"] -->|"IA_PD: delegated 2001:db8:100::/56"| C["CPE / edge router"]
    C -->|"RA PIO A=1: 2001:db8:100:10::/64"| V1["VLAN 10 hosts<br/>SLAAC + RDNSS"]
    C -->|"RA PIO A=1: 2001:db8:100:20::/64"| V2["VLAN 20 hosts<br/>SLAAC or DHCPv6 IA_NA"]
    C -. "Upstream default route learned via RA" .-> U
```

### 15.1. Distinguish Two Groups of RAs

1. **Upstream RA to CPE**: may supply the CPE's default route on the WAN.
2. **Downstream RA from CPE to hosts**: supplies prefixes/default router/DNS for LAN VLANs.

The CPE may have a valid delegated `/56` and working WAN routing yet **fail to emit RAs on VLAN 20**, leaving VLAN 20 hosts link-local only. Conversely, the CPE may continue advertising an **old prefix** after the ISP changes the PD; hosts keep deprecated/invalid GUAs or a source prefix no longer routed upstream.

### 15.2. Verification Table After DHCPv6-PD Renewal or Failover

| Check | Evidence |
| --- | --- |
| CPE receives IA_PD from right DHCPv6 server/relay | PD lease, delegated prefix, valid/preferred lifetimes, DUID/IAID |
| CPE has upstream IPv6 default route | Upstream RA Router Lifetime/next-hop; CPE routing table |
| CPE allocates `/64` per VLAN properly | Interface prefix allocation/routing, no overlapping `/64`s |
| LAN RA advertises new prefix | PIO A/L and lifetimes in packets on client VLAN |
| LAN RA does not advertise stale old prefix too long | Multiple PIOs, preferred/valid lifetimes/renumbering policy |
| Firewall/return route for delegated prefix | Upstream/downstream routes, ICMPv6 ND/PTB, and policy |
| Clients hold new GUA, route, and DNS | Address lifetimes, default route, DNS resolver |
| TCP/TLS/HTTP actually runs over IPv6 | Authorized test endpoint, source IP, and logs |

**Warning:** Many devices handle RA and DHCPv6-PD on separate interfaces; never conclude "WAN RA is fine → LAN SLAAC is fine." Measure on the actual downstream VLAN.

## 16. Dual-Stack Situations That Easily Mask IPv6 Faults

**Dual-stack** means a host can use both IPv4 and IPv6, not that every app prefers IPv6 or that both work properly.

| Result | Possible Interpretation | Discriminating Test |
| --- | --- | --- |
| `curl` to hostname succeeds, `curl -6` fails | Client may be using IPv4 fallback | IPv6 route, AAAA, RA, firewall |
| `ping -6` to same-VLAN IPv6 works, IPv6 Internet fails | ND/on-link OK, default route/upstream broken | `ip -6 route`, RA lifetime, router WAN |
| IPv6 literal works, hostname fails | DNS/AAAA or resolution policy | Resolver + AAAA query, DNS server reachability |
| IPv4 DNS from DHCPv4 while IPv6 network has GUA | Can resolve AAAA over IPv4 DNS | Resolver transport vs. record family |
| Browser fast, IPv6 app times out | Happy Eyeballs/fallback masking v6 | Force `-6`/app test, log selected destination |
| Host has GUA, yet uses ULA/other temporary source | Source selection or multiple prefixes | Route lookup, socket/packet source IP |

**DNS transport and DNS record family are two separate axes.** A client can query AAAA via an **IPv4** DNS server and receive valid IPv6 records; likewise, it can query A via an IPv6 DNS server. Thus "the DNS server has no IPv6 address" will not necessarily break AAAA lookups, though it may fail an **IPv6-only** network requirement.

### 16.1. Happy Eyeballs and Test Limitations

Clients may attempt IPv6 and IPv4 closely together and pick whichever succeeds fastest (exact behavior varies by app). Users seeing pages load **is not enough to prove IPv6 works**. Inspect peer/socket/capture IPs or use family-forcing tools **within authorized scope** to verify the v6 path.

**Do not disable IPv4 host-wide** or alter DNS order to "force IPv6" in production. Prefer local `curl -6` tests or an IPv6-only lab endpoint with dedicated logging.

## 17. Observing RAs in the Right Place: Source, Hop Limit, Flags, and Options

To confirm **which RA** a client receives, inspect actual packets on that VLAN/SSID:

| RA Field | Example | Investigation Question |
| --- | --- | --- |
| Source IPv6 | `fe80::1` | Which router is advertising; is there a rogue router? |
| Destination | `ff02::1` or client unicast | Multicast periodic RA or direct reply to RS? |
| ICMPv6 Type | **134** | Is this actually an RA? |
| IPv6 Hop Limit | **255** | Valid on-link RA, or routed/spoofed packet? |
| RA M/O | M=0/O=1 | Is the client directed to use DHCPv6? |
| Router Lifetime | 1800 s | Should this router be treated as default router? |
| PIO prefix/length | `2001:db8:100:10::/64` | Right VLAN, prefix, and A/L flags? |
| PIO valid/preferred lifetime | 86400/3600 s | Usable address, or deprecating prematurely? |
| RDNSS/DNSSL | DNS servers/domain list | Are resolvers supplied via RA and unexpired? |
| MTU option | e.g., 1500 | Does it affect IPv6 path/ND? |
| Router preference/RIO | Design-dependent | Are multiple default routes or specific routes skewing paths? |

**An RA can traverse a switch yet fail to reach a specific client** due to RA Guard, multicast filtering, SSID isolation, VLAN mismatch, or incomplete capture. Capture at both router egress and client ingress when missing RAs are suspected. When two routers advertise, inspect **each router** and the selected default route rather than stopping at seeing "one good RA."

### 17.1. Do Not Reconfigure Based on a Single RA Packet

RAs arrive periodically, lifetimes change during route withdrawal or renumbering, and an RA with Router Lifetime=0 **can actively withdraw default-router status**. Record **timestamp, source link-local, router preference, PIO, and lifetimes** across multiple packets before and during failure to reach stable conclusions.

## 18. Observing DHCPv6 Server/Relay: How Far Does It Get and Where Does It Fail?

### 18.1. DHCPv6 Packets and State Transitions

| Message | Role | Signs to Check |
| --- | --- | --- |
| **Solicit** | Client searches for a server for address/prefix assignment | DUID/IAID, IA_NA/IA_PD, Requested Options |
| **Advertise** | Server offers initial selection | Server Identifier, offer/options, status |
| **Request** | Client requests bindings from chosen server | Server ID, client ID, IA contents |
| **Reply** | Server finalizes info/lease | IAADDR/IA_PD, lifetimes, status codes, DNS |
| **Renew/Rebind** | Client extends lease at T1/T2 | Timers and resulting status |
| **Information-request** | Fetches options without typical stateful address | DNS/search options and Reply |
| **Relay-forward/Relay-reply** | Relay forwards DHCPv6 between client link and server | `link-address`/`interface-id`, matching pool per VLAN |

Seeing a **Reply** does not prove the client received and applied it; verify client capture and IP configuration. Seeing an **Advertise** does not prove a lease was granted: the server might miss Request or return an error Reply. With Rapid Commit, you may see Solicit→Reply directly without Advertise/Request.

### 18.2. DHCPv6-PD, IA_NA, and Relay Scope Differ

- **IA_NA:** typically used for host interface addresses.
- **IA_PD:** delegates prefixes to routers for allocation on downstream links.
- **IA_TA:** DHCPv6 temporary address mechanism in some specs/implementations, distinct from SLAAC privacy; do not rely on it to identify all temporary IPv6 addresses.
- **Relay `link-address`/`interface-id`:** lets the server pick the right client network scope when multiple VLANs share one server.

**A VLAN receiving addresses from the wrong prefix** can stem from relay choosing the wrong link/interface, mismatched pool/scope config, or router PIOs diverging from the DHCPv6 pool. Compare **client packets, relay-forward, server assignment, and route prefixes** rather than just checking "server replied."

### 18.3. DHCPv6 and SLAAC Lifetimes Are Not the Same

DHCPv6 IAADDR has **preferred/valid lifetimes**; an IA can have T1/T2 for renew/rebind. SLAAC PIOs also carry Preferred/Valid Lifetimes, while RA Router Lifetime governs the **default router**. These are **different timers**. For example:

```text
DHCPv6 IA_NA valid lifetime: 7200s
DHCPv6 IA_NA preferred lifetime: 3600s
RA Router Lifetime: 0
```

Here the host keeps a usable DHCPv6 address yet **lacks a default route**; extending DHCPv6 lease duration **will not fix** Router Lifetime=0. Conversely, an active router lifetime paired with expired address valid lifetimes leaves the host with no usable IPv6 source address.

### 18.4. Preferred vs. Deprecated Addresses

When an address exceeds its **preferred lifetime** while still within **valid lifetime**, it becomes **deprecated**: normally avoided as source for new connections when better choices exist, though existing connections may continue using it depending on OS. Once **valid lifetime** expires, the address is no longer valid. Thus "old connections survive while new ones pick another prefix" can be normal renumbering/lifetime behavior, **not necessarily a DHCPv6 server outage**.

## 19. Linux Client: Inspecting Exact Effective Addresses, Routes, and DNS

Run on an authorized host using the right interface/namespace (e.g., `eth0`/`wlan0`). These commands are **read-only** and do not toggle interfaces or change configuration.

### 19.1. IPv6 Addresses and Lifetimes

```bash
# List all IPv6 addresses, flags, preferred/valid lifetimes
ip -6 addr show
ip -6 addr show dev eth0

# Concise interface and address family summary
ip -br addr

# IPv6 neighbor cache, DAD/neighbor reachability
ip -6 neigh show dev eth0
```

Read labels such as `scope link`, `scope global`, `dynamic`, `temporary`, `tentative`, `dadfailed`, `deprecated`, and `valid_lft/preferred_lft` (flags vary by kernel/network manager). `scope global` in Linux output **does not automatically mean Internet-routable**: ULAs appear as `scope global` under Linux's address-scope classification.

### 19.2. Default Route, On-Link Prefix, and Source Selection

```bash
ip -6 route show
ip -6 rule show

# Route lookup: sends no traffic
ip -6 route get 2001:db8:200::80

# Inspect routes on the specific interface
ip -6 route show dev eth0
```

A valid default route typically looks like:

```text
default via fe80::1 dev eth0 proto ra metric 1024 expires 1520sec
2001:db8:100:10::/64 dev eth0 proto ra metric 1024
```

**Do not treat next hop `fe80::1` as an error.** A valid link-local router address must pair with the right interface; if a client has both Wi-Fi and Ethernet, **multiple default routes** and different source selections can exist. `ip -6 route get` reflects only route lookup at measurement time, not whether firewalls allow the packets.

### 19.3. Actual DNS Resolver

```bash
# With systemd-resolved if the system uses it
resolvectl status
resolvectl dns
resolvectl domain

# With NetworkManager if installed
nmcli device status
nmcli device show eth0
nmcli -f GENERAL,IP6 device show eth0

# Check DNS A/AAAA if dig is installed
dig api.demo.example AAAA
dig api.demo.example A
```

`resolvectl` may be absent if the system does not use systemd-resolved, and `nmcli` is absent on servers using systemd-networkd or other clients. **Do not assume RDNSS is missing solely from seeing one line in `/etc/resolv.conf`**: that file may point to a local stub resolver while real DNS servers live in per-link config.

### 19.4. Reading Linux Client Parameters Without Modifying

```bash
# Knobs used by kernel/network manager; names may vary
sysctl net.ipv6.conf.eth0.accept_ra
sysctl net.ipv6.conf.eth0.autoconf
sysctl net.ipv6.conf.eth0.use_tempaddr
sysctl net.ipv6.conf.eth0.disable_ipv6
sysctl net.ipv6.conf.all.forwarding
```

**Caution:** on Linux, RA reception can be affected when IPv6 forwarding is enabled (host acting as router); some configurations set `accept_ra=2` to allow RAs even while forwarding, depending on kernel/manager. Do not read a single sysctl and claim RAs are handled: inspect **network manager config, effective kernel state, RA capture, and actual routes/addresses**.

### 19.5. NetworkManager or systemd-networkd Logs

```bash
# Read-only service logs if the service is present
journalctl -u NetworkManager --since "today"
journalctl -u systemd-networkd --since "today"
```

Logs may show RA receipt/loss, DHCPv6 Information-request/Solicit/Reply, DAD, prefix renewals, and DNS updates. Not every distribution logs verbosely at default log levels; **absence of a log entry alone does not prove a packet never arrived**.

## 20. Windows Client: Verifying IPv6 Addresses and Default Router

Windows supports multiple IPv6 models, depending on policy/version/system configuration; SLAAC, temporary, and DHCPv6 addresses can coexist.

### 20.1. Checking Addresses/Routes/Neighbors

```powershell
Get-NetIPAddress -AddressFamily IPv6 |
  Select-Object InterfaceAlias,IPAddress,PrefixLength,AddressState,PrefixOrigin,SuffixOrigin,PreferredLifetime,ValidLifetime

Get-NetRoute -AddressFamily IPv6 |
  Select-Object InterfaceAlias,DestinationPrefix,NextHop,RouteMetric,Protocol

Get-NetIPInterface -AddressFamily IPv6 |
  Select-Object InterfaceAlias,InterfaceIndex,ConnectionState,RouterDiscovery,ManagedAddressConfiguration,OtherStatefulConfiguration

Get-NetNeighbor -AddressFamily IPv6 |
  Select-Object InterfaceAlias,IPAddress,LinkLayerAddress,State

ipconfig /all
```

Displayed properties depend on PowerShell/Windows version and drivers; if a property is missing, inspect raw output and OS logs. `ipconfig /all` may display DHCPv6 IAID/DUID and DNS, yet a DHCPv6 entry does not prove that address is the one apps pick as source. IPv6 default next hops are normally **link-local**.

### 20.2. DNS, Routes, and Applications

```powershell
Get-DnsClientServerAddress -AddressFamily IPv6
Resolve-DnsName api.demo.example -Type AAAA
Resolve-DnsName api.demo.example -Type A

# Use an authorized real test endpoint; addresses below are illustrative
ping -6 2001:db8:100:10::1
tracert -6 2001:db8:200::80
Test-NetConnection api.demo.example -Port 443 -InformationLevel Detailed

# curl.exe avoids the curl alias in older PowerShell versions
curl.exe -6 -sS -o NUL --connect-timeout 3 --max-time 12 -w 'peer=%{remote_ip} http=%{http_code} total=%{time_total}s\n' 'https://api.demo.example/health'
```

**Do not run ping/tracert against TEST-NET addresses on the Internet**; substitute real lab routers/hosts. `Test-NetConnection` does not automatically force IPv6 just because a hostname has AAAA; check the remote address in output and routes. `curl.exe -6` forces IPv6 for the test; it can fail when DNS AAAA is missing even while IPv4 works.

### 20.3. Do Not Rely Solely on UI "IPv6 Internet" Status

Network status labels in Windows or smartphones rely on connectivity probes to external endpoints, DNS/proxy policies, VPNs, and timing. Record **address, default route, effective DNS, neighbor reachability, chosen source/destination, and protocol result** to determine root cause rather than relying on a UI icon.

## 21. Packet Capture for RA, ND, and DHCPv6

A capture from the **client side on the failing VLAN** is critical evidence because router/DHCP server configuration does not prove packets reached the host. For example:

```bash
# Observe RA/RS, NS/NA, and DHCPv6; run only where authorized
sudo tcpdump -i eth0 -nn -vv -s 0 -w ipv6-autoconfig.pcap \
  'icmp6 or (udp and (port 546 or port 547))'

# View DHCPv6 only to reduce volume; DUID/hostname may be sensitive
sudo tcpdump -i eth0 -nn -vv \
  'udp and (port 546 or port 547)'

# Observe all ICMPv6 in window (RA, ND, Packet Too Big...)
sudo tcpdump -i eth0 -nn -vv 'icmp6'
```

With VLAN tagging, Wi-Fi, containers/veth, or bridges, pick the **exact interface** receiving RAs; capturing at the DHCPv6 server **may show only `Relay-forward`**, not packets on the client link. When a relay sits in between, compare **client↔relay** and **relay↔server**. On multi-device networks, bound duration/file size/permissions and avoid sharing raw DUIDs/MACs/IPv6 addresses unnecessarily.

### 21.1. Wireshark Display Filters

```text
# Use each line as a separate display filter
icmpv6.type == 133
icmpv6.type == 134
icmpv6.type == 135
icmpv6.type == 136
icmpv6.type == 2
dhcpv6
udp.port == 546 || udp.port == 547
ipv6
```

These are sample display filters; sub-field names for PIO A/L, RA M/O, RDNSS, and DHCPv6 options can vary by Wireshark version. Use **Packet Details** to read exact fields instead of guessing unavailable filter names. Never apply `icmpv6.type == 134` and claim the DHCPv6 server didn't reply: DHCPv6 runs on **UDP 546/547**, not RA.

### 21.2. Reading DAD and RA in the Same Capture

A sequence you may observe:

```text
1. Host: link-local address tentative, DAD NS (Type 135)
2. Host: RS Type 133 toward ff02::2
3. Router: RA Type 134 from fe80::1, PIO A=1/L=1
4. Host: SLAAC GUA tentative, DAD NS
5. Host: SLAAC GUA preferred/valid
6. If O=1: DHCPv6 Information-request UDP 546→547
7. DHCPv6 Reply DNS options, client resolver update
```

Timing and order can vary: periodic multicast RAs may arrive before RS, DAD may run across multiple addresses, and DHCPv6 may use stateful Solicit instead of Information-request. **Do not treat an illustrative sequence as a rigid rule**; interpret each packet according to the chosen model and real evidence.

### 21.3. When RA Packets "Disappear"

If router egress logs/captures show RAs yet the client sees none:

- Check VLAN membership, 802.1Q tags, SSID/AP bridging, multicast filtering, and RA Guard on L2 switches.
- Verify the client is actually capturing on the right interface/Wi-Fi; link-local next hop has the matching zone/interface.
- Verify the router's source MAC/port is trusted by RA Guard per design, and whether a rogue RA comes from a client port.
- Check for capture packet drops, overly narrow filters, or offload.
- Check host firewall rules on RA/ND or whether IPv6 is disabled by policy.

**Never disable RA Guard across the entire switch to "test"**: it can expose the network to rogue router advertisements. Network engineers should fix the port role/rule once the legitimate RA source is proven.

## 22. End-to-End Testing After Autoconfig: IP, DNS, TCP, TLS, HTTP

Separate IPv6 testing by layer rather than assuming "has an address, so IPv6 Internet works":

| Step | Test | Evidence Collected | If Failed, Prioritize |
| --- | --- | --- | --- |
| 1. Address | `ip -6 addr` / `Get-NetIPAddress` | GUA/ULA, scope, lifetime, DAD | RA PIO/DHCPv6 lease, DAD |
| 2. Local link | `ip -6 neigh`, scoped link-local router ping | ND router reachable on right interface | L2, RA/ND, switch/firewall |
| 3. Default route | `ip -6 route` / `Get-NetRoute` | Default via link-local router | RA Router Lifetime, accept policy |
| 4. Route/source | `ip -6 route get <IPv6_test>` | Source address/egress interface | Multiple prefixes, PBR, routes |
| 5. DNS | AAAA lookup, configured resolvers, actual resolver logs | AAAA record and DNS transport | RA RDNSS, DHCPv6 DNS, split DNS |
| 6. IP connectivity | `ping -6` to authorized test IPv6 | ICMPv6 echo/reply when unfiltered | Routing, ACL, remote response policy |
| 7. Transport | `curl -6` TCP/443 or app-specific UDP | Chosen IPv6 peer, connection result | Firewall, proxy, PMTU, server listener |
| 8. TLS | `curl -v -6` to authorized endpoint | SNI, certificate validation, ALPN | TLS terminator, cert, clock, proxy |
| 9. HTTP/gRPC | HTTP status/body or `grpc-status`/trailers | App response, latency, request ID | App/gateway/auth, not RA alone |

If ICMPv6 Echo is blocked by policy, **ping failure does not prove TCP failure**; check TCP/HTTPS to an authorized endpoint and packet/flow logs. Conversely, TCP connect success does not prove TLS/app health.

### 22.1. Controlled Application Tests on Linux

```bash
# Use the link-local IPv6 router of this exact interface in a lab only
ping -6 -I eth0 fe80::1

# Route lookup; sends no packets to documentation addresses
ip -6 route get 2001:db8:200::80

# When testing an authorized real lab IPv6 host, substitute real IP/URL
curl -6 -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} http=%{http_code} version=%{http_version} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.demo.example/health'

# IPv4 control test from the same client (without modifying system state)
curl -4 -sS -o /dev/null -w 'peer=%{remote_ip} http=%{http_code}\n' \
  'https://api.demo.example/health'
```

`ping -6 -I eth0 fe80::1` depends on the right link/interface/router; hostnames and documentation IPs in other commands are examples only—**do not use them to measure real Internet connectivity**. `time_connect`, `time_appconnect`, and `time_total` are cumulative timestamps. With `curl -6`, if AAAA or an IPv6 route is missing, it may fail before TCP; check exit code and stderr rather than inventing an HTTP status.

### 22.2. IPv6 Literal URLs and Zone Identifiers

In URLs, an ordinary IPv6 literal is placed inside **square brackets**, e.g. `https://[2001:db8:100:10::42]/health` (illustrative only). For **link-local**, a **zone identifier/interface** may be needed to select the link; zone representation syntax in URLs and CLIs varies by tool/OS, and link-local is never used to call remote Internet endpoints. When seeing `Network is unreachable` with `fe80::`, check zone/interface before claiming RA/DHCPv6 is broken.

## 23. Fault Isolation Workflow by Deployment Model

```mermaid
flowchart TD
    A["Host cannot use IPv6"] --> B{"Link-local present on right interface?"}
    B -->|No| C["IPv6 enabled, link, DAD, host config"]
    B -->|Yes| D{"Host receives RA from right VLAN router?"}
    D -->|No| E["Router RA, VLAN/SSID, RA Guard, multicast"]
    D -->|Yes| F{"Design uses SLAAC or DHCPv6 IA_NA?"}
    F -->|SLAAC| G{"PIO A=1, prefix, and lifetimes valid?"}
    G -->|No| H["RA PIO, autoconf policy, DAD"]
    G -->|Yes| I["Verify SLAAC GUA and DAD"]
    F -->|Stateful DHCPv6| J{"IA_NA Reply and usable address present?"}
    J -->|No| K["Client capability, M flag, relay, UDP 546/547, scope"]
    J -->|Yes| I
    I --> L{"IPv6 default route present?"}
    L -->|No| M["Router Lifetime, accept_ra, route policy"]
    L -->|Yes| N{"DNS and IPv6 TCP/TLS/HTTP working?"}
    N -->|No| O["RDNSS/DHCPv6 options, DNS, source, route, ACL, PMTU"]
    N -->|Yes| P["Verify app/source IP; compare with IPv4"]
```

Start from the **intended model for the exact VLAN and client type**. "No DHCPv6 lease" is normal in SLAAC-only; "no SLAAC address" is normal in stateful-only on supported clients as long as IA_NA is usable. Never change M/O, A/L, DNS, and firewalls simultaneously: you lose the ability to identify the cause.

| Boundary | Question | Evidence to Collect |
| --- | --- | --- |
| Router → L2 VLAN | Did the RA actually leave the interface? | Router egress capture, RA source/PIO |
| VLAN → client | Did the client receive the right RA? | Client Type 134 pcap, switch/RA Guard |
| Client autoconfig | Did the host form a SLAAC address? | PIO A, /64, DAD, lifetimes, OS logs |
| Client → relay | Does DHCPv6 traffic appear per model? | Information-request or Solicit UDP 546/547 |
| Relay → server | Do packets reach the server in the right scope? | Relay-forward/link-address, server logs |
| Server → client | Does the host receive Reply/IA_NA/DNS? | Relay-reply, DHCPv6 Reply, client config |
| RA → route | Is default via link-local router right? | Router Lifetime, routing table, interface |
| DNS → app | Do IPv6 literal and hostname behave differently? | RDNSS, DNS AAAA response, TCP/TLS status |

**An absent log entry** does not prove a request/packet never arrived: the capture may have started late, the server may not log Information-request, the client may be in another namespace, or the DHCPv6 relay may log under another name. Correlate multiple points in the same time window.

## 24. Scenario A — Router Emits RA, Host Remains Link-Local Only

**Hypothetical data:** VLAN 10 router logs sending RA Type 134 for `2001:db8:100:10::/64`. Client has only `fe80::`. Router egress capture shows RAs, client capture does not; switch RA Guard has the router port set to untrusted.

**Conclusion:** Lack of evidence that RAs reach the host; suspect L2 RA Guard/VLAN/SSID path. This is not yet a DHCPv6 server outage. Verify trusted source MAC/port, Hop Limit 255, VLAN tag, multicast forwarding, and two-sided pcaps. **Do not disable RA Guard switch-wide.**

**Verification after approved fix:** Client receives RA from authorized router, PIO has proper A/L, forms SLAAC GUA, gets default route/DNS, and reaches the IPv6 test endpoint.

## 25. Scenario B — PIO A=0 in a SLAAC-Only Design

**Hypothetical data:** BYOD SSID is designed for SLAAC + RDNSS. RA has M=0/O=0, positive Router Lifetime, PIO `2001:db8:100:10::/64 L=1/A=0`. Host has link-local and default route, but no GUA.

**Conclusion:** That prefix is not permitted for SLAAC address creation because **A=0**. In this profile there is also no fallback DHCPv6 IA_NA; the host lacks a global address. **L=1 only indicates on-link**, without granting an address.

**Verification:** Network team confirms the profile and sets PIO A per design; verify actual RAs at the client, DAD, and usable address—not just router config. If the VLAN is actually designed for stateful DHCPv6, do not turn on A=1 merely to hide a lease failure.

## 26. Scenario C — DHCPv6 Solicit Sent, No Reply

**Hypothetical data:** Managed Windows host receives RA M=1/O=1, PIO A=0/L=1, has default route, lacks IA_NA address. Client shows **Solicit UDP 546→547**; relay receives it, yet DHCPv6 server sees no Relay-forward because a firewall blocks UDP/547 on the relay-server path.

**Conclusion:** The host properly initiated stateful DHCPv6; the fault is isolated to the relay→server path (assuming sufficient capture coverage). Do not blame SLAAC or missing client IPv6 capability.

**Verification:** Check bidirectional relay policies/ports, relay `link-address`/`interface-id`, server scope, and handle DUID/IAID safely. After approved fix, verify IA_NA Reply, valid/preferred lifetimes, DAD, default route, and DNS.

## 27. Scenario D — DHCPv6 Address Present, No Default IPv6 Route

**Hypothetical data:** Server assigned `2001:db8:100:20::42` via IA_NA; client shows a valid address. RA on the VLAN has **Router Lifetime=0** and the routing table has no default.

**Conclusion:** DHCPv6 assigned the address, **not a default gateway**. Missing default route is an RA/router-acceptance or route-design issue, not a missing DHCPv6 lease. Increasing IA_NA lifetimes will not resolve Router Lifetime=0.

**Verification:** Check which router is intended as default, RA sources/lifetimes, host `accept_ra`, and routing table; after approved fix, verify default via right link-local next hop and off-link reachability.

## 28. Scenario E — IPv6 Literal Works, Hostname Fails

**Hypothetical data:** SLAAC host has GUA + default route; `curl -6` to a specific IPv6 test endpoint succeeds. RA has M=0/O=0 **with no RDNSS**, and the host has no other resolver for this network; DNS lookups fail.

**Conclusion:** The network has IPv6 routing for that test, yet DNS discovery/resolver configuration does not match the SLAAC-only model. Check RDNSS/DNSSL in RAs and OS resolver; if design uses stateless DHCPv6, check O=1/Information-request/Reply instead of expecting SLAAC alone to supply DNS.

**Verification:** Effective resolver matches design, AAAA queries work, hostname TCP/TLS/HTTP succeeds; do not switch to public DNS when internal split-horizon DNS exists.

## 29. Scenario F — Stateless DHCPv6 Server Has No Lease Table

**Hypothetical data:** VLAN uses SLAAC + DHCPv6 Information-request for DNS. Client has SLAAC GUA and default route; server logs show no IA_NA leases, yet client receives DHCPv6 Replies containing DNS servers/domain list.

**Conclusion:** That is **normal operation for stateless DHCPv6**. Do not demand IA_NA bindings when the server only serves options. To verify DNS, check whether the client applied the resolver from the Reply and whether AAAA queries succeed.

**Fault variant:** If RA O=0 and clients never send Information-request despite design expectations, inspect RA M/O and client DHCPv6 information policy. Do not open an IA_NA pool just to "populate leases."

## 30. Scenario G — BYOD Phones Fail to Obtain a Global Address

**Hypothetical data:** Wi-Fi VLAN uses stateful IA_NA only, RA M=1/O=1, PIO A=0. Managed laptops support DHCPv6 and obtain addresses; some Android clients have only link-local.

**Conclusion:** Likely caused by clients not supporting DHCPv6 IA_NA for IPv6 address assignment. This is an **addressing-model incompatibility with part of the device fleet**, not necessarily a DHCPv6 server outage or phones failing to receive RAs.

**Verification:** Check OS types/versions, RAs reaching clients, and DHCPv6 capability; network owners can then select SLAAC A=1/RDNSS if appropriate for BYOD, and verify GUAs, routes, DNS, and services per client group. Never assume every phone behaves identically.

## 31. Scenario H — DAD Failed or Neighbor Discovery Blocked

**Hypothetical data:** Host receives valid RA PIO A=1 and forms a GUA, yet enters `dadfailed` after DAD NS/NA reports a collision for the target address. On another host, GUA is valid yet the router neighbor stays `INCOMPLETE` and NS gets no NA.

**Conclusion:** Two distinct issues. **DAD duplicate** requires verifying duplicate addresses, IID/static config, MAC/source, and target in NS/NA; **unresolved ND** requires checking L2 multicast/ACL/RA Guard/neighbor reachability. Do not disable DAD or "open all ICMPv6" in production.

**Verification:** DAD completes cleanly for the new address, `ip -6 neigh` for the router transitions to reachable as needed, packets to next hop/target receive replies, and the source address works.

## 32. Scenario I — Router Gets New PD Lease, LAN Still Uses Old Prefix

**Hypothetical data:** CPE obtains a new IA_PD `2001:db8:101::/56` on its uplink; VLAN 10 still receives RA PIO `2001:db8:100:10::/64` (old). Hosts have addresses and default route, yet upstream stopped routing the old prefix, breaking IPv6 Internet while IPv4 continues working.

**Conclusion:** Fault between **DHCPv6 Prefix Delegation on the router** and **RA/prefix allocation on downstream VLANs**, not host DHCPv6 IA_NA. A valid PD lease on the router is not enough; the router must allocate `/64`s from the delegated `/56` and advertise proper RAs/lifetimes per VLAN alongside upstream routing.

**Verification:** Check PD lease, IA_PD lifetimes, old/new RA sources, preferred/valid address lifetimes, actual host source address, routing, and firewall; after remediation, hosts use the routed prefix and IPv6 HTTPS works.

## 33. Scenario J — Two RA Sources Cause Default Route Flapping

**Hypothetical data:** Host receives RAs from legitimate router `fe80::1` and an unknown source `fe80::dead`, both with positive Router Lifetime. Some IPv6 apps time out because the default route occasionally picks the source lacking upstream routing.

**Conclusion:** Distinguish a **rogue RA** from **legitimate multi-router redundancy**. Check MAC/physical switch port, RA source, router preference/lifetime, route metrics, RA Guard, and change timestamps. Do not blame DHCPv6 for assigning wrong addresses just because two default routes exist.

**Verification:** Network owner verifies inventory and RA Guard policy for router ports; after remediation, clients pick the valid next hop, unauthorized RAs disappear, and IPv6 paths stabilize.

## 34. Scenario K — Hybrid Assigns Multiple Addresses; Source Misses Allowlist

**Hypothetical data:** Client obtains a reserved DHCPv6 IA_NA address plus two SLAAC addresses, one temporary. When calling an API, the OS picks the temporary address as source; the server firewall allowlists only the reserved IA_NA address. IPv6 connections fail while DHCPv6 server logs show a healthy lease.

**Conclusion:** Likely **source address selection and IP allowlist policy in a hybrid model**, not broken SLAAC/DHCPv6. Check `ip -6 route get`, actual socket source, packet captures, server firewall, and identity control goals.

**Verification:** Security/network teams align on a valid identity model, allowlist scope, or application outbound source binding per design; avoid disabling privacy extensions fleet-wide merely because inventory lists one DHCPv6 IP.

## 35. Scenario L — SLAAC Valid, Large HTTPS Hangs Due to PMTU

**Hypothetical data:** Host has SLAAC GUA, default route, DNS AAAA, and initial TCP SYN/SYN-ACK and TLS work. Small responses succeed; large responses across a tunnel hang. The router sends **ICMPv6 Packet Too Big (Type 2/Code 0)**, which a firewall drops.

**Conclusion:** Suspect **Path MTU Discovery black hole**, not SLAAC/DHCPv6 provisioning. IPv6 routers **do not fragment packets while forwarding** as IPv4 sometimes does; the sender must resize packets per PTB, and IPv6 requires links to meet minimum MTU per protocol rules.

**Verification:** Compare TCP MSS, packet sizes, reported MTU, ICMPv6 quoted packets, tunnel overhead, SYN/ACK, and bidirectional captures. Only the network team should modify MTU/MSS/ICMPv6 policy; never alter prefix A/L/M/O flags to fix large responses.

## 36. IPv6-Only, DNS64, and NAT64: Distinct from IPv6 Provisioning

An **IPv6-only** LAN can use DNS64/NAT64 to reach IPv4-only services. **DNS64** synthesizes AAAA from A per policy, and **NAT64** translates connections to IPv4 servers at a gateway. Neither is **SLAAC or DHCPv6**, and neither replaces the host's need for valid addresses, routes, and DNS.

If an IPv6-only client has a GUA/default route yet fails to reach an IPv4-only application, check:

- Is the effective DNS server an intended **DNS64** resolver, and are AAAA answers synthesized properly?
- Are the NAT64 prefix, translation gateway, routing, and firewalls working?
- Does the app hardcode IPv4 literals or use protocols incompatible with translation?
- Is there a real AAAA record for the service, making the fault at the remote IPv6 endpoint instead of NAT64?
- Is the host truly IPv6-only, or does IPv4 fallback activate when testing in a browser?

**DNS transport differs from DNS record type.** An IPv4 DNS server can still return AAAA; an IPv6 DNS server can still return A. Therefore, never use O=0 or missing DHCPv6 DNS alone to blame DNS64; check the actual resolver used and the client's DNS queries/answers.

### 36.1. Safety Boundaries When Testing RA and DHCPv6

Emitting **spoofed RAs**, flipping M/O/A/L flags, altering DHCPv6 server IDs, advertising extra prefixes, disabling RA Guard, or exhausting DHCPv6 pools can disrupt an entire VLAN. Such actions are not safe routine troubleshooting in production. Prefer **captures and read-only logs**; any change requires owner sign-off, impact assessment, and rollback.

## 37. Exercises with Answers

The following exercises assume an isolated lab or authorized network. The goal is to interpret **expectations by model and actual evidence**, not to break RA/DHCPv6 in production.

### Exercise 1 — Does SLAAC Require DHCPv6 IA_NA?

RA `M=0/O=0`, PIO `/64` A=1/L=1, positive Router Lifetime, valid RDNSS. Host has GUA/default route/DNS, while the DHCPv6 server shows no leases.

**Answer:** SLAAC + RDNSS can be completely valid; no IA_NA lease is needed. Verify DAD, route/source, and end-to-end IPv6 service.

### Exercise 2 — Does L=1 Assign an Address?

RA PIO `A=0/L=1`, host does not run DHCPv6 IA_NA. Host has only link-local.

**Answer:** L=1 indicates an on-link prefix, not SLAAC addressing. SLAAC requires A=1 and compatible host/prefix rules, or stateful DHCPv6 with supporting clients.

### Exercise 3 — Does RA M=1 Mean Every Host Gets a Lease?

RA M=1/O=1 and DHCPv6 server is up; phones lack global addresses.

**Answer:** No. DHCPv6 IA_NA support varies by client; many Android clients use SLAAC for addressing. Check client capability and PIO A, not just server uptime.

### Exercise 4 — IA_NA Present, No Default Route

Client holds `2001:db8:100:20::42` from DHCPv6; RA Router Lifetime=0.

**Answer:** DHCPv6 does not replace RA default routers; check Router Lifetime, route policy, and valid RA sources. Do not try fixing it by changing DHCPv6 DNS.

### Exercise 5 — Does O=1 Mean DHCPv6 Assigns GUAs?

RA M=0/O=1, PIO A=1/L=1; client sends Information-request and receives a DNS Reply.

**Answer:** No. Addresses come from SLAAC; stateless DHCPv6 supplies other info such as DNS. An IA_NA lease is not required.

### Exercise 6 — Reading PIO Flags

Router sends `M=0/O=0`, PIO `A=1/L=0`. Evaluate.

**Answer:** Host can form a SLAAC address from A=1 under protocol rules, yet the PIO **does not declare the prefix on-link** due to L=0. Default route depends separately on Router Lifetime; do not conflate these three decisions.

### Exercise 7 — Client Has GUA, Only LAN Ping Works

Has `/64` GUA, router next hop does not appear in default route; pinging a same-VLAN link-local peer works.

**Answer:** Local neighbor reachability does not guarantee off-link routing. Check RA Router Lifetime, accept policy, and routing table; a DHCPv6 address will not fix a missing default route.

### Exercise 8 — DHCPv6 Client Sends Solicit, Server Does Not Reply

Client packet capture shows Solicit, relay sees it, yet server sees no Relay-forward.

**Answer:** Check UDP 547 relay→server, routing/ACL/firewall, relay config, and `link-address`/`interface-id`; do not claim the server pool is exhausted if the server never got the request.

### Exercise 9 — Stateful DHCPv6 Reply Shows `/128` Address

Host displays DHCPv6 GUA `/128` and an on-link `/64` route from RA.

**Answer:** Displaying `/128` for a DHCPv6 address on some OSes **is not an error by itself**. Verify on-link route, usable IA_NA, DAD, default router, and connectivity.

### Exercise 10 — DHCPv6 Server Shows No Leases in Stateless Mode

Client has SLAAC GUA; server only returns DNS via Information-request/Reply.

**Answer:** No IA_NA lease needs to exist. Verify DHCPv6 Reply options 23/24 and effective resolver instead of forcing the server to hand out IA_NA.

### Exercise 11 — Is Having Multiple Global Addresses Wrong?

Host holds stable SLAAC, temporary SLAAC, and DHCPv6 IA_NA addresses.

**Answer:** That can be a valid **hybrid model**. Check lifetimes, DAD, source selection, and intended policy. Do not call distinct addresses redundant or duplicated.

### Exercise 12 — DNS AAAA Works, App Uses IPv4

Default `curl` succeeds, `curl -6` times out, and `curl -4` succeeds.

**Answer:** IPv4 fallback/Happy Eyeballs may be masking an IPv6 fault; check client-chosen destination, IPv6 route/firewall/PMTU, and TCP/TLS/HTTP along the v6 path separately.

### Exercise 13 — RA Does Not Reach Client

Router egress pcap has RA Type 134, client capture on the same VLAN does not, and switch RA Guard trusts the wrong port.

**Answer:** Suspect L2 RA Guard/VLAN forwarding. Capture at both points, fix port trust per inventory/approval, and never disable RA Guard network-wide.

### Exercise 14 — How Do DAD and Neighbor Reachability Differ?

Host shows `dadfailed` after NS/NA reports an address collision; another device has a preferred GUA yet its router neighbor sits at `INCOMPLETE`.

**Answer:** The first case points to a **duplicate address**, while the second points to **neighbor resolution/ND path**. Inspect NS/NA targets and logs rather than applying a single generic action.

### Exercise 15 — New PD Lease, Old LAN RA Prefix

CPE gets a new IA_PD `/56`, while LAN hosts still use old-prefix GUAs.

**Answer:** Check PD-to-LAN `/64` allocation, old/new RA PIOs, preferred/valid lifetimes, upstream routing, and source addresses. An IA_PD assigned to a router does not autoconfigure hosts directly.

### Exercise 16 — Small IPv6 Works, Large Packets Hang

Small SYN/TLS passes, large HTTP responses fail; IPv6 PTB Type 2 is blocked by a firewall.

**Answer:** Suspect PMTUD/ICMPv6 return policy, not SLAAC/DHCPv6. Verify MTU/tunnel overhead, ICMP quoted packets, TCP MSS, and packet captures.

### Exercise 17 — Is a Link-Local Default Next Hop Wrong?

Route shows `default via fe80::1 dev eth0`.

**Answer:** No. IPv6 default routers are typically learned from RAs using their **link-local** address on that interface; verify the right zone/interface and router reachability.

### Exercise 18 — In Dual-Stack, Must DNS Use IPv6 to Resolve AAAA?

Client uses an IPv4 DNS server yet receives AAAA for a hostname.

**Answer:** No. The IP family used to reach the DNS resolver and the A/AAAA record type are independent. If the goal is IPv6-only, the resolver must be reachable via the mechanisms specified by design.

## 38. Comprehensive Lab Exercise: Three Different VLANs

**Lab prompt:** A campus has VLAN 10 BYOD (SLAAC + RDNSS), VLAN 20 managed servers (DHCPv6 IA_NA + RA), and VLAN 30 guest Wi-Fi (SLAAC + stateless DHCPv6). Each VLAN has its own `/64`. You have read-only access to clients, routers, DHCPv6 relay/server logs, and packet captures. You are not permitted to modify RAs, DHCPv6 scopes, or switch policies.

Expected table:

| VLAN | RA M/O | PIO A/L | Client DHCPv6 | Expected DNS |
| --- | --- | --- | --- | --- |
| **10** BYOD | 0/0 | 1/1 | Not required | RA RDNSS |
| **20** managed | 1/1 | 0/1 | Solicit/Request/Reply IA_NA | DHCPv6 DNS options or defined policy |
| **30** guest | 0/1 | 1/1 | Information-request/Reply if client supports | DHCPv6 DNS, or fallback RDNSS if designed |

**Requirements:** For each VLAN, capture one RA from the right router, identify PIO prefix, M/O/A/L, Router Lifetime, and RDNSS/DNSSL; verify at least one client has link-local, usable address, default route, and effective DNS; observe DHCPv6 if required by profile; run an authorized IPv6 TCP/TLS/HTTP test and an IPv4 control test if dual-stack.

**Hypothetical incident data:**

1. VLAN 10: RA has PIO A=1 yet Router Lifetime=0. Host has GUA, no default IPv6 route.
2. VLAN 20: Router RA is valid, client sends Solicit, Relay-forward never reaches server; host lacks IA_NA.
3. VLAN 30: Client has SLAAC GUA/default route; DHCPv6 Reply returns DNS yet the OS does not use that resolver.

**Sample solution:** VLAN 10's fault is **default router/lifetime**, not SLAAC addressing; VLAN 20 isolates to the **DHCPv6 relay-server path**, not missing RAs; VLAN 30 requires checking **resolver policy/client application** and DHCPv6 option handling, not missing IPv6 GUAs. In all three cases, capture packets/logs at the suspected boundary before the owner applies changes.

## 39. SLAAC/DHCPv6 Investigation Report Template

```text
Incident ID / ISO 8601 timestamp + timezone:
Site/VLAN/SSID/interface/VRF/segment:
Client OS/version, IPv6 capability, dual-stack or IPv6-only:
Approved model: SLAAC/RDNSS, SLAAC/stateless DHCPv6,
  DHCPv6 IA_NA, hybrid, downstream DHCPv6-PD:
Router RA source IPv6/MAC, ingress interface, Hop Limit:
RA M/O, Router Lifetime, preference:
PIO prefix/length A/L, preferred/valid lifetimes:
RDNSS/DNSSL options/lifetimes:
Client link-local and DAD state:
Client GUA/ULA/temporary/DHCPv6 addresses and lifetimes:
Client on-link route/default via link-local next hop:
Router neighbor cache/ND NS/NA and L2/RA Guard:
Client DHCPv6 Information-request or Solicit/Request:
DHCPv6 UDP 546/547, relay-forward/reply, server scope:
Redacted DUID/IAID fingerprint, IA_NA/IA_PD statuses:
Server Reply IAADDR/prefix preferred/valid lifetimes:
Effective DNS server/search, AAAA query answer:
IPv4 address/route/DNS if dual-stack; v4 fallback result:
Selected IPv6 route, source/destination/test peer:
TCP/QUIC/TLS/HTTP or gRPC result, request ID, and timing:
PMTU/ICMPv6 Type 2 if response-size issue exists:
Capture point/filter, clock offset, log coverage:
Last boundary confirmed traversed by packets:
Supported hypotheses and data limitations:
Router/DHCPv6/OS/firewall owners, change permissions:
Rollback and re-test on the exact VLAN/client/protocol:
```

**Good conclusion:**

> "VLAN 20 client receives RA Type 134 from `fe80::1`, Router Lifetime 1800s, PIO `2001:db8:100:20::/64` A=0/L=1, M=1/O=1. The Windows client has link-local/default route and sends Solicit UDP 546→547; the DHCPv6 relay receives it, while server-side captures show no Relay-forward in the inspected window. Therefore there is no basis to blame DAD or SLAAC; prioritize inspecting relay→server UDP/547 and ACLs/routes. After approved remediation, verify IA_NA Reply and confirm actual IPv6 TCP/TLS/HTTP succeeds."

**Insufficiently grounded conclusion:** "Cannot reach IPv6 because DHCPv6 didn't assign a gateway; turn on all RA/DHCPv6 flags and disable IPv4." This misstates default-router mechanics and alters multiple variables at once without evidence.

## 40. Completion Checklist and Conclusion

An investigation of **SLAAC or DHCPv6 against the deployment model** is ready for handover when:

1. **Model confirmed** for the exact VLAN, OS, and host/router role: SLAAC, stateless/stateful DHCPv6, hybrid, or PD.
2. **Actual RAs inspected at the client:** link-local source, Hop Limit, Router Lifetime, header M/O, and every PIO A/L/prefix/lifetime.
3. **Usable addresses verified:** link-local, GUA/ULA, DHCPv6 IA_NA/SLAAC, DAD, preferred/valid lifetimes, and source selection.
4. **On-link/default route checked** independently of address assignment; link-local next hop on the right interface, not expecting DHCPv6 to assign gateways like DHCPv4.
5. **Actual DNS verified:** RDNSS/DNSSL, DHCPv6 options, per-link resolver, DNS A/AAAA, and appropriate transport.
6. **DHCPv6 path traced where applicable:** client UDP 546, relay/server UDP 547, protected transaction/IAID/DUID, Reply/options/lease status.
7. **L2/ICMPv6 checked:** RA Guard, ND/DAD, NS/NA, multicast, and ICMPv6 Packet Too Big when relevant.
8. **IPv6 separated from IPv4 fallback:** IPv6-only probe or `curl -6`, actual socket/peer, route, TLS/HTTP/gRPC outcome.
9. **Boundaries and limits stated:** last observed packet, insufficient measurement points, clock skew, missing logs, clients lacking IA_NA support.
10. **Safe post-change verification completed after authorized fix:** matching VLAN/OS, expected RA and DHCPv6 state, address/default route/DNS, and successful application transactions, with owner and rollback.

**Key message:** SLAAC and DHCPv6 cannot be evaluated from a single flag or a single lease. **RA governs router/prefix information and can provide SLAAC/DNS; DHCPv6 can provide addresses, DNS, or prefix delegation depending on its role, but does not automatically provision a host default router like DHCPv4.** In **NETWORK_TROUBLESHOOTING**, inspect each piece at the right client, VLAN, and boundary, correlate packet captures/logs/routes with TCP/TLS/HTTP tests, and only then conclude and adjust configurations based on evidence.
